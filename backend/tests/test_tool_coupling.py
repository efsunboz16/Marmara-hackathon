"""Araçlar arası bağlantı (pipeline.tools COUPLING): FLAME ortalama kafada (shared/mock, yüz verisi yok)
her bağlantı doğru yönde ve beklenen büyüklükte; kaydırıcı değeri = ölçülen sözleşmesi korunuyor."""

import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
trimesh = pytest.importorskip("trimesh")

from pipeline.tools import apply_tools_np, make_tools  # noqa: E402

MOCK = Path(__file__).resolve().parents[2] / "shared" / "mock"


@pytest.fixture(scope="module")
def head():
    meta = json.loads((MOCK / "flame_mean_meta.json").read_text(encoding="utf-8"))
    mesh = trimesh.load(MOCK / "flame_mean_head.glb", force="mesh", process=False)
    g2t = np.asarray(meta["topology"]["glb_to_topo"])
    P = np.zeros((meta["topology"]["n_vertices"], 3))
    P[g2t] = np.asarray(mesh.vertices) * 1000.0
    F = g2t[np.asarray(mesh.faces)]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    L = {k: v["v"] for k, v in meta["landmarks"].items()}
    tools, _, _ = make_tools(P, F, L, mirror=meta["mirror"])
    return P, L, tools, meta["mirror"]


def _apply(head, tid, v):
    P, L, tools, mirror = head
    return apply_tools_np(P, tools, {tid: v}, mirror) - P


def _alar_width_change(head, D):
    P, L, _, _ = head
    a, b = L["alar_lateral_l"], L["alar_lateral_r"]
    return float(np.linalg.norm((P[a] + D[a]) - (P[b] + D[b])) - np.linalg.norm(P[a] - P[b]))


def test_deprojection_flares_alae(head):
    """Uç geri gelince kanatlar dışa açılır, öne çıkınca daralır (kanat boyu sabit)."""
    assert _alar_width_change(head, _apply(head, "tip_projection", -4)) == pytest.approx(2.0, abs=0.4)
    assert _alar_width_change(head, _apply(head, "tip_projection", 4)) == pytest.approx(-2.0, abs=0.4)


def test_projection_supratip_follows_partially(head):
    """Uç öne çıkınca supratip yarı oranda izler: supratip kırılması belirginleşir."""
    _, L, _, _ = head
    D = _apply(head, "tip_projection", 4)
    assert D[L["pronasale"], 2] == pytest.approx(4.0, abs=0.05)
    assert 1.2 < D[L["supratip"], 2] < 3.4


def test_tip_narrowing_adds_projection(head):
    """Uç daraltma (kubbe dikişleri) ucu biraz öne taşır."""
    _, L, _, _ = head
    assert 0.4 < _apply(head, "tip_width", -3)[L["pronasale"], 2] < 1.0


def test_alar_base_pulls_lobule(head):
    """Kanat tabanı daralınca kanat lobülü yaklaşık yarı oranda içe gelir."""
    w = _alar_width_change(head, _apply(head, "alar_base_width", -4))
    assert -2.6 < w < -1.4


def test_supratip_leaves_tip(head):
    """Supratip çukuru uç ucunu sürüklemez (eskiden 2 mm'de 1,4 mm)."""
    _, L, _, _ = head
    for v in (-2, 2):
        assert np.linalg.norm(_apply(head, "supratip_break", v)[L["pronasale"]]) < 0.5


def test_columella_moves_tip_less(head):
    """Kolumella göstermede uç kolumellanın ~%40'ını izler (eskiden ~%67)."""
    _, L, _, _ = head
    D = _apply(head, "columella_show", -3)
    assert D[L["columella"], 1] == pytest.approx(3.0, abs=0.05)
    assert 0.8 < D[L["pronasale"], 1] < 1.6


def test_dorsal_hump_brings_tip_back(head):
    """Kemer alınınca uç değerin ~%40'ı kadar geri gelir (sponsor referans videosu: oran −1,4…−7,35 mm boyunca
    sabit; septal açı ucun desteği, sırtla iner). Kök ve dudak yerinde; tepe tam değer kadar iner."""
    _, L, _, _ = head
    D = _apply(head, "dorsal_hump", -4)
    assert D[L["pronasale"], 2] == pytest.approx(-1.6, abs=0.15)
    assert np.linalg.norm(D[L["nasion"]]) < 0.05
    assert np.linalg.norm(D[L["labrale_superius"]]) < 0.05
    assert D[L["columella"], 2] < -1.0                       # uç lobülü bütün olarak geri gelir
    assert np.linalg.norm(D[L["subnasale"]]) < 0.6          # kolumella tabanı neredeyse sabit


def test_tip_base_rule_covers_rotation_and_length(head):
    """Uç ↔ kanat kuralı tüm uç araçlarında: uç yukarı dönünce / burun kısalınca (uç tabana yaklaşır) kanat açılır."""
    assert _alar_width_change(head, _apply(head, "tip_rotation", 15)) > 0.5
    assert _alar_width_change(head, _apply(head, "tip_rotation", -15)) < -0.5
    assert _alar_width_change(head, _apply(head, "nasal_length", -5)) > 0.4
    assert _alar_width_change(head, _apply(head, "nasal_length", 5)) < -0.4


def test_upper_third_tools_stay_independent(head):
    """Kök ve sırt genişliği (kemik) ucu ve kanadı oynatmaz: bağlı bölgeleri yok."""
    _, L, tools, _ = head
    for tid in ("radix", "dorsal_width"):
        t = next(x for x in tools if x["id"] == tid)
        assert not t.get("coupled"), tid
        D = _apply(head, tid, t["min"])
        assert np.linalg.norm(D[L["pronasale"]]) < 0.05 and abs(_alar_width_change(head, D)) < 0.05, tid


def test_rotation_keeps_supratip_partly(head):
    """Uç yukarı dönünce supratip uçtan az döner (septum açısı); sırta gömülme sınırlı."""
    _, L, _, _ = head
    D = _apply(head, "tip_rotation", 15)
    assert np.linalg.norm(D[L["supratip"]]) < 0.8 * np.linalg.norm(D[L["pronasale"]])
