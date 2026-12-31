"""Score precomputed QR mask matrices in batches."""

from __future__ import annotations

import os
import struct
import subprocess
from collections.abc import Iterable, Sequence
from pathlib import Path

_MAX_BYTES = 16 * 1024 * 1024


class InvalidInput(RuntimeError):
    """An input record failed validation in the worker."""


def _engine() -> Path:
    path = os.getenv("RATTLE_QRMASK_BIN")

    if path:
        return Path(path).resolve()
    name = "_rattle_qrmask_data"
    binary = Path(__file__).with_name(name) / "worker"
    if not binary.is_file():
        from importlib.metadata import distribution

        binary = Path(distribution("rattle-qrmask").locate_file(name)) / "worker"
    return binary


def _send(request: bytearray) -> bytes:
    if not request:
        return b""
    binary = _engine()
    if not binary.is_file():
        raise FileNotFoundError("Install the wheel or set RATTLE_QRMASK_BIN")
    run = subprocess.run(
        [str(binary)], check=False, input=request, capture_output=True, timeout=120
    )
    if run.returncode == 2:
        raise InvalidInput("Rattle worker failed with exit code 2")
    if run.returncode:
        raise RuntimeError(f"Rattle worker failed with exit code {run.returncode}")
    return run.stdout


_QR_HEADER = struct.Struct("<IIII")


def _scores(request: bytearray, count: int) -> list[int]:
    try:
        raw = _send(request)
    except InvalidInput as exc:
        raise ValueError("Invalid record") from exc
    if len(raw) != count * 4:
        raise RuntimeError("Unexpected score count")
    return list(struct.unpack(f"<{count}I", raw))


def qr_penalties_batch(matrices: Iterable[Sequence[Sequence[int]]]) -> list[int]:
    """Score precomputed square QR masks, sides 1–177, using 0/1 or bool modules."""
    request = bytearray()
    count = 0
    for grid in matrices:
        n = len(grid)
        if not 1 <= n <= 177:
            raise ValueError("QR matrix sides must be in 1..177")
        # Pack four modules per little-endian word. The worker checks 0/1.
        words = (n * n + 3) // 4
        if len(request) + _QR_HEADER.size + 4 * words > _MAX_BYTES:
            raise ValueError("QR batch exceeds 16 MiB")
        request.extend(_QR_HEADER.pack(12, 1, words, n))
        for row in grid:
            if len(row) != n:
                raise ValueError("Expected a square matrix")
            encoded = bytes(row)
            if len(encoded) != n:
                raise ValueError("Expected one byte per QR module")
            request.extend(encoded)
        request.extend(bytes(4 * words - n * n))
        count += 1
    return _scores(request, count)


__all__ = ["qr_penalties_batch"]
