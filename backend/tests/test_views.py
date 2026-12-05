"""pipeline.views: etiketsiz, sırasız fotoğrafların sınıflandırılması ve yuva adları (modelsiz, sahte dedektörlerle)."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import pipeline.landmarks as LM
from pipeline.views import classify

# dosya adı → (MediaPipe yaw ya da None, WHENet yaw)
POSES = {"on": (1.0, 0.0), "sag45": (42.0, 50.0), "sol45": (-45.0, -55.0), "sag90": (None, 91.0),
         "sol90": (None, -92.0), "arka": (None, 175.0), "arka_sag": (None, 135.0), "sag20": (20.0, 25.0)}


class FakeLmk:
    def detect(self, img):
        y = POSES[img.name][0]
        return None if y is None else SimpleNamespace(yaw_deg=y, pitch_deg=0.0)


class FakeSeg:
    def person_mask(self, img):
        return np.ones((4, 4), np.float32)


class FakeHP:
    def estimate(self, img, mask):
        return POSES[img.name][1], 0.0, 0.5


@pytest.fixture(autouse=True)
def fake_images(monkeypatch):
    monkeypatch.setattr(LM, "load_image", lambda p: (SimpleNamespace(name=Path(p).stem, shape=(8, 6, 3)), 26.0))


def run(inputs):
    photos, warnings = classify(inputs, FakeLmk(), FakeSeg(), FakeHP())
    return {Path(p.path).stem: (p.name, p.kind) for p in photos}, [w["code"] for w in warnings]


def test_unlabeled_shuffled_gets_slot_names():
    names, w = run({"photos": [Path(n) for n in ("sol90", "arka", "sag45", "on", "sol45", "sag90", "arka_sag")]})
    assert names["on"] == ("front", "face")
    assert names["sag45"] == ("right45", "face") and names["sol45"] == ("left45", "face")
    assert names["sag90"] == ("right90", "profile") and names["sol90"] == ("left90", "profile")
    assert names["arka"][1] == names["arka_sag"][1] == "silhouette"
    assert {names["arka"][0], names["arka_sag"][0]} == {"p01", "p02"}
    assert w == []


def test_legacy_slots_kept_and_extra_face_is_pnn():
    names, _ = run({"front": Path("on"), "right45": Path("sag45"), "left45": Path("sol45"), "photos": [Path("sag20")]})
    assert names["on"][0] == "front" and names["sag45"][0] == "right45" and names["sol45"][0] == "left45"
    assert names["sag20"] == ("p01", "face")


def test_swapped_profile_hint_corrected():
    names, w = run({"front": Path("on"), "right90": Path("sol90"), "left90": Path("sag90")})
    assert names["sol90"][0] == "left90" and names["sag90"][0] == "right90"
    assert "SWAPPED" in w


def test_no_front_uses_straightest_face():
    names, w = run({"photos": [Path("sag45"), Path("sol90"), Path("arka")]})
    assert names["sag45"] == ("front", "face")
    assert "NO_FRONT" in w


def test_no_face_at_all_raises():
    with pytest.raises(ValueError):
        run({"photos": [Path("arka"), Path("sag90")]})


def test_upside_down_photo_rotated_back(monkeypatch):
    """Yüz yalnız dik görüntüde bulunur (işaret pikseli sol üstte); 180° çevrilmiş ön fotoğraf düzeltilir."""
    up = np.zeros((8, 6, 3), np.uint8)
    up[0, 0] = 255
    imgs = {"on_ters": np.ascontiguousarray(np.rot90(up, 2)), "sag45": up.copy()}
    monkeypatch.setattr(LM, "load_image", lambda p: (imgs[Path(p).stem], 26.0))

    class Lmk:
        def detect(self, img):
            if img[0, 0, 0] != 255:
                return None
            return SimpleNamespace(yaw_deg=0.0 if img is not imgs["sag45"] else 42.0, pitch_deg=0.0, roll_deg=0.0)

    photos, warnings = classify({"photos": [Path("on_ters"), Path("sag45")]}, Lmk(), FakeSeg(), None)
    p = next(q for q in photos if Path(q.path).stem == "on_ters")
    assert p.kind == "face" and p.name == "front" and p.info["rotated_deg"] == 180
    assert p.img[0, 0, 0] == 255
    assert "PHOTO_ROTATED" in [w["code"] for w in warnings]
