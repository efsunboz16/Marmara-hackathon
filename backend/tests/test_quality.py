"""check-photo kuralları. Gerçek yüz kullanılmaz: yuva/açı mantığı doğrudan, yüz yoksa gri görüntü."""

import io

import pytest
from PIL import Image

import quality as q
from fallback import LANDMARKER_PATH

needs_models = pytest.mark.skipif(not LANDMARKER_PATH.exists(), reason="models/mediapipe yok")


@pytest.mark.parametrize("yaw,slot", [(0, "front"), (-14, "front"), (45, "right45"), (-40, "left45"),
                                      (31, "right45"), (68, "right90"), (-75, "left90")])
def test_detect_slot(yaw, slot):
    assert q.detect_slot(yaw) == slot                       # + yaw = kişinin sağ yanı (right45)


def codes(ws):
    return [w["code"] for w in ws]


def test_angle_rules():
    assert codes(q._angle_warnings("front", 3, "front")) == []
    assert codes(q._angle_warnings("front", 20, "right45")) == ["WRONG_ANGLE"]
    assert codes(q._angle_warnings("right45", 44, "right45")) == []
    assert codes(q._angle_warnings("right45", -44, "left45")) == ["SWAPPED"]     # sağ/sol karışmış
    assert codes(q._angle_warnings("left45", -20, "left45")) == ["WRONG_ANGLE"]   # fazla düz
    w = q._angle_warnings("right45", 22, "right45")[0]
    assert "sola" in w["message"]                           # sağ yanı göstermek için baş sola döner
    assert codes(q._angle_warnings("right90", 64, "right45")) == ["WRONG_ANGLE"]  # tam profil değil
    assert codes(q._angle_warnings("left90", -80, "left90")) == []


def jpg(size=(900, 1200), exif_f35=None):
    img = Image.new("RGB", size, (128, 128, 128))
    buf = io.BytesIO()
    if exif_f35:
        ex = Image.Exif()
        ex.get_ifd(0x8769)[0xA405] = exif_f35
        img.save(buf, "JPEG", exif=ex)
    else:
        img.save(buf, "JPEG")
    return buf.getvalue()


@needs_models
def test_no_face_blocks_front_but_not_profile():
    r = q.check_photo(jpg(), "front")
    assert r["ok"] is False and codes(r["warnings"])[-1] == "NO_FACE" and r["warnings"][-1]["severity"] == "block"
    r = q.check_photo(jpg(), "right90")
    assert r["ok"] is True and r["warnings"][-1]["severity"] == "info"   # profilde MediaPipe yüz bulmaz


@needs_models
def test_exif_and_resolution_warnings():
    assert "NO_EXIF" in codes(q.check_photo(jpg(), "left45")["warnings"])
    assert "NO_EXIF" not in codes(q.check_photo(jpg(exif_f35=26), "left45")["warnings"])
    assert "LOW_RES" in codes(q.check_photo(jpg((480, 640), 26), "left45")["warnings"])


# ---------------------------------------------------------------- §9.1: yuvasız (açısız) check-photo
import views  # noqa: E402


@pytest.mark.parametrize("m,want", [
    ({"kind": "face", "yaw_deg": 2, "pitch_deg": -3}, "front"),
    ({"kind": "face", "yaw_deg": 44, "pitch_deg": 0}, "right45"),
    ({"kind": "face", "yaw_deg": -30, "pitch_deg": 5}, "left45"),
    ({"kind": "face", "yaw_deg": 61, "pitch_deg": 0}, "right90"),       # gerçek 90° MediaPipe'ta ~61°
    ({"kind": "face", "yaw_deg": 0, "pitch_deg": 41}, "top"),           # + pitch: üstten
    ({"kind": "face", "yaw_deg": 0, "pitch_deg": -49}, "bottom"),       # − pitch: çene altı
    ({"kind": "silhouette", "side": "left", "skin_frac": 0.6}, "left90"),
    ({"kind": "silhouette", "side": None, "skin_frac": 0.1}, "back"),
    ({"kind": "silhouette", "side": None, "skin_frac": 0.6}, None),     # ten çok ama yön yok: belirsiz
    ({"kind": "silhouette", "side": None, "skin_frac": None}, None),    # kişi yok
])
def test_label(m, want):
    assert views.label(m, right_sign=1.0) == want


def test_label_matches_assign_slots():
    """Yükleme ekranındaki etiket, işin seçeceği yuvayla aynı olmalı."""
    for yaw in range(-89, 90, 3):
        v = {"name": "a", "kind": "face", "yaw_deg": float(yaw), "pitch_deg": 0.0, "side": None}
        got = views.assign_slots([v], set(), right_sign=1.0)
        # tek fotoğraf: önden değilse etiketi yan ama iş onu ön sayar (yoksa NO_FACE ile düşüyordu; FRONT_GUESSED)
        assert got.get(views.label(v, right_sign=1.0)) == "a" or got == {"front": "a"}, yaw
        two = views.assign_slots([v, {**v, "name": "b", "yaw_deg": 0.0}], set(), right_sign=1.0)
        assert two.get(views.label(v, right_sign=1.0)) == "a" or abs(yaw) <= views.FRONT_MAX, yaw


class FakeDet:
    def __init__(self, yaw, pitch=0.0, roll=0.0):
        self.yaw_deg, self.pitch_deg, self.roll_deg = yaw, pitch, roll


class FakeLmk:
    def __init__(self, det):
        self.det = det

    def detect(self, rgb):
        return self.det


MEASURE = {"blur": 150.0, "brightness": 128.0, "overexposed": 0.0, "face_ratio": 0.5, "cheeks": (120.0, 125.0),
           "dist_cm": 120.0, "smile": 0.0, "blink": 0.0, "jaw": 0.0}


@pytest.fixture
def fake_face(monkeypatch):
    monkeypatch.setattr("pipeline.real.RIGHT_YAW_SIGN", 1.0)
    monkeypatch.setattr(q, "_measure", lambda rgb, det, f35: MEASURE)

    def use(det):
        monkeypatch.setattr(q, "_landmarker", lambda: FakeLmk(det))
    return use


def test_no_slot_face(fake_face):
    fake_face(FakeDet(44.0))
    r = q.check_photo(jpg(exif_f35=26))
    assert r["slot"] is None and r["face_found"] is True and r["kind"] == "face"
    assert r["detected_slot"] == "right45" and r["ok"] is True and r["warnings"] == []


def test_no_slot_top_photo_is_not_tilt(fake_face):
    fake_face(FakeDet(0.0, pitch=41.0))
    r = q.check_photo(jpg(exif_f35=26))
    assert r["detected_slot"] == "top" and "TILT" not in codes(r["warnings"])
    assert "TILT" in codes(q.check_photo(jpg(exif_f35=26), "front")["warnings"])   # ön yuvasında hâlâ uyarır


def test_slot_mode_keeps_angle_rules(fake_face):
    fake_face(FakeDet(-44.0))
    r = q.check_photo(jpg(exif_f35=26), "right45")
    assert codes(r["warnings"]) == ["SWAPPED"] and r["detected_slot"] == "left45"


@pytest.mark.parametrize("sil,det,sev", [(("right", 0.8, 0.6), "right90", "info"), ((None, 0.5, 0.1), "back", "info"),
                                         ((None, 0.5, 0.7), None, "warn"), ((None, 0.5, None), None, "warn")])
def test_no_slot_no_face_is_silhouette_not_block(monkeypatch, sil, det, sev):
    monkeypatch.setattr(q, "_landmarker", lambda: FakeLmk(None))
    monkeypatch.setattr(views, "silhouette_side", lambda rgb: sil)
    r = q.check_photo(jpg(exif_f35=26))
    assert r["ok"] is True and r["face_found"] is False and r["kind"] == "silhouette"
    assert r["detected_slot"] == det and r["warnings"][-1]["code"] == "NO_FACE"
    assert r["warnings"][-1]["severity"] == sev


def test_front_slot_back_photo_still_blocks(monkeypatch):
    monkeypatch.setattr(q, "_landmarker", lambda: FakeLmk(None))
    monkeypatch.setattr(views, "silhouette_side", lambda rgb: (None, 0.5, 0.1))
    r = q.check_photo(jpg(exif_f35=26), "front")
    assert r["ok"] is False and r["warnings"][-1]["severity"] == "block" and r["detected_slot"] == "back"
