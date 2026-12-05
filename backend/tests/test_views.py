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


def _random_camera_cases():
    """Deterministic, synthetic yaw subsets; no photos or biometric data are used."""
    rng = np.random.default_rng(20261206)
    cases = []

    for i in range(4):
        yaws = [0.0, *rng.uniform(-165, 165, size=int(rng.integers(2, 6)))]
        cases.append((f"mixed-{i + 1}", "mixed", yaws, np.asarray(yaws)))

    for i in range(4):
        face_yaws = rng.choice([-1.0, 1.0], size=2) * rng.uniform(28, 62, size=2)
        yaws = [*face_yaws, *rng.choice([-135.0, -90.0, 90.0, 135.0], size=2)]
        cases.append((f"frontless-{i + 1}", "frontless", yaws, np.asarray(yaws)))

    for i in range(4):
        yaws = [float(rng.uniform(-60, 60)), float(rng.choice([-135, -90, 90, 135]))]
        cases.append((f"two-photos-{i + 1}", "two-photos", yaws, np.asarray(yaws)))

    for i in range(4):
        magnitude = float(rng.uniform(38, 52))
        yaws = [magnitude, -magnitude, 0.0]
        # Simulate the reversed yaw sign reported for a horizontally mirrored input.
        cases.append((f"mirrored-yaw-{i + 1}", "mirrored-yaw", yaws, -np.asarray(yaws)))

    for i in range(2):
        yaws = [0.0, float(rng.uniform(32, 58)), float(rng.uniform(-58, -32))]
        noise = rng.uniform(-6, 6, size=len(yaws))
        cases.append((f"noisy-yaw-{i + 1}", "noisy-yaw", yaws, np.asarray(yaws) + noise))

    for i in range(2):
        yaws = [float(rng.choice([-1.0, 1.0]) * rng.uniform(78, 100)),
                float(rng.choice([-1.0, 1.0]) * rng.uniform(120, 175))]
        cases.append((f"rear-side-only-{i + 1}", "rear-side-only", yaws, np.full(len(yaws), np.nan)))

    return cases


@pytest.mark.parametrize("case_id,kind,camera_yaws,reported_yaws", _random_camera_cases(),
                         ids=[case[0] for case in _random_camera_cases()])
def test_random_camera_subsets_are_classified_or_rejected_cleanly(
    monkeypatch, case_id, kind, camera_yaws, reported_yaws
):
    """Exercise 20 view subsets with fake detectors, including expected no-face input errors."""
    samples = {}
    names = [f"{case_id}-view-{i}" for i in range(len(camera_yaws))]
    for name, true_yaw, detected_yaw in zip(names, camera_yaws, reported_yaws):
        detected_yaw = None if abs(true_yaw) > 65 else float(detected_yaw)
        samples[name] = (detected_yaw, float(true_yaw))

    monkeypatch.setattr(
        LM, "load_image",
        lambda p: (SimpleNamespace(name=Path(p).stem, shape=(8, 6, 3)), 26.0),
    )

    class SyntheticLandmarker:
        def detect(self, img):
            yaw, _ = samples[img.name]
            return None if yaw is None else SimpleNamespace(yaw_deg=yaw, pitch_deg=0.0)

    class SyntheticHeadPose:
        def estimate(self, img, mask):
            _, yaw = samples[img.name]
            return yaw, 0.0, 0.5

    inputs = {"photos": [Path(name) for name in names]}
    if kind == "rear-side-only":
        with pytest.raises(ValueError, match="NO_FACE"):
            classify(inputs, SyntheticLandmarker(), FakeSeg(), SyntheticHeadPose())
        return

    photos, warnings = classify(inputs, SyntheticLandmarker(), FakeSeg(), SyntheticHeadPose())
    assert len(photos) == len(camera_yaws), case_id
    assert all(p.name for p in photos), case_id
    assert len({p.name for p in photos}) == len(photos), case_id
    if kind == "frontless":
        assert "NO_FRONT" in {w["code"] for w in warnings}, case_id
        assert any(p.name == "front" for p in photos), case_id
    if kind == "mirrored-yaw":
        assert photos[0].name == "left45" and photos[1].name == "right45", case_id
