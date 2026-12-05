"""pipeline.tools: landmark bulucu + 12 araç üreticisi, mock kafa üzerinde."""

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")

from pipeline.tools import extreme_flips, find_landmarks, make_tools, measurements, mirror_map  # noqa: E402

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


def test_no_flipped_triangles_at_extremes(head):
    """Her araç tek başına ve hepsi birlikte min/max'ta üçgen ters çevirmez (noseTools.test.js ile aynı ölçüt)."""
    P, faces = head
    tools, _, _ = make_tools(P, faces, find_landmarks(P, faces))
    assert extreme_flips(P, faces, tools, mirror_map(P)) == {}


def test_no_flipped_triangles_flame_template():
    import json

    from pipeline.flame import DEFAULT_PKL, FlameArrays, load_flame_dict

    if not DEFAULT_PKL.exists():
        pytest.skip("FLAME yok")
    a = FlameArrays.from_dict(load_flame_dict())
    P = a.v_template.astype(float) * 1000
    assets = Path(__file__).resolve().parents[1] / "pipeline" / "assets" / "landmarks.json"
    L = {k: v for k, v in json.loads(assets.read_text(encoding="utf-8")).items()
         if isinstance(v, int) and k != "n_vertices"}
    tools, _, _ = make_tools(P, a.faces, L)
    assert extreme_flips(P, a.faces, tools, mirror_map(P)) == {}


def test_flame_mirror_is_involution():
    """FLAME ayna eşlemesi birebir: eşin eşi kendisi (eğrilik düzeltme %100'de tam simetri için şart)."""
    from pipeline.tools import flame_mirror

    m = flame_mirror(5023)
    if m is None:
        pytest.skip("assets/mirror_flame.json yok")
    m = np.asarray(m)
    assert (m[m] == np.arange(5023)).all()
