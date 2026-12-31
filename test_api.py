import struct
from random import Random

import pytest
import rattle_qrmask as api
from qrcode import QRCode
from qrcode.util import lost_point
from rattle_qrmask import InvalidInput, _send, qr_penalties_batch


def test_qr_patterns():
    rng = Random(43)
    grids = []
    for n in [1, 2, 4, 5, 6, 10, 11, 12, 18, 21, 25, 57, 177]:
        grids.extend([[[v] * n for _ in range(n)] for v in (0, 1)])
        grids.extend(
            (
                [[rng.random() < p for _ in range(n)] for _ in range(n)]
                for p in (0.1, 0.5, 0.85)
            )
        )
    for pattern in ["10111010000", "00001011101", "000010111010000"]:
        rows = [list(map(int, pattern))] * len(pattern)
        grids.extend([rows, list(zip(*rows))])
    assert qr_penalties_batch(iter(grids)) == [lost_point(g) for g in grids]


def test_qr_versions():
    grids = []
    for version in (1, 11, 40):
        for mask in range(8):
            qr = QRCode(version=version, border=0, mask_pattern=mask)
            qr.add_data("서울")
            qr.make(fit=False)
            grids.append(qr.get_matrix())
    assert qr_penalties_batch(grids) == [lost_point(g) for g in grids]


@pytest.mark.parametrize("bad", [[], [[1, 0]], [[2]], [[-1]], [[256]], [[1]] * 178])
def test_qr_invalid(bad):
    with pytest.raises(ValueError):
        qr_penalties_batch([bad])


@pytest.mark.parametrize(
    "words",
    [(11, 1, 0, 1114112), (12, 1, 0, 3), (12, 1, 1, 1, 257), (12, 1, 1, 2, 33620224)],
)
def test_invalid_records(words):
    with pytest.raises(InvalidInput):
        _send(bytearray(struct.pack(f"<{len(words)}I", *words)))


def test_batch_limits(monkeypatch):
    assert qr_penalties_batch([]) == []
    monkeypatch.setattr(api, "_MAX_BYTES", 15)
    with pytest.raises(ValueError):
        qr_penalties_batch([[[1]]])


def test_reject_foreign_operation():
    import struct

    import pytest
    import rattle_qrmask as local

    with pytest.raises(local.InvalidInput):
        local._send(bytearray(struct.pack("<III", 9999, 0, 0)))
