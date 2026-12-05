"""pipeline.tools: landmark bulucu + 12 araç üreticisi, mock kafa üzerinde."""

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")

from pipeline.tools import find_landmarks, make_tools, measurements  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "mock"))
import make_mock  # noqa: E402


@pytest.fixture(scope="module")
def head():
    P = make_mock.build_topo()
    return P, make_mock.topo_faces()


def test_landmarks_anatomical_order(head):
    P, faces = head
    L = find_landmarks(P, faces)
    y = {k: P[v, 1] for k, v in L.items()}
    assert y["glabella"] > y["nasion"] > y["rhinion"] > y["pronasale"] > y["subnasale"] > y["labrale_superius"]
    assert P[L["pronasale"], 2] == pytest.approx(P[:, 2].max(), abs=1.0)
    assert P[L["alar_crease_l"], 0] > 8 and P[L["alar_crease_r"], 0] < -8
    for k in ("nasion", "pronasale", "subnasale"):
        assert abs(P[L[k], 0]) < 1.5


def test_twelve_tools_with_unit_center_weight(head):
    P, faces = head
    L = find_landmarks(P, faces)
    tools, dorsum, sag = make_tools(P, faces, L)
    assert len(tools) == 12
    assert len({t["id"] for t in tools}) == 12
    for t in tools:
        assert t["vertices"], t["id"]
        assert max(t["weights"]) == pytest.approx(1.0), t["id"]
        assert len(t["weights"]) == len(t["vertices"])
        if t["type"] == "translate":
            assert len(t["directions"]) == len(t["vertices"])
    assert np.linalg.norm(dorsum) == pytest.approx(1.0)


def test_measurements_plausible(head):
    P, faces = head
    m = measurements(P, find_landmarks(P, faces))
    assert 100 < m["nasofrontal_deg"] < 180
    assert 30 < m["nasal_length_mm"] < 80
