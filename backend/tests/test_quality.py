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
