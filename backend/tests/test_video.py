"""Video → eksik açılar (video.py, views.add_video_frames; GOREVLER §9 görev 8). Gerçek yüz yok: kare örnekleme
ve açı ölçümü sahte (yaw sayıları), kareler küçük düz renkli görüntüler."""

import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

import main
import views
from errors import ApiError
from video import pick_bins, pick_missing

MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 16


def frame(t, yaw, pitch=0.0, sharp=100.0):
    return {"t": t, "rgb": np.full((8, 6, 3), 128, np.uint8), "sharp": sharp, "kind": "face",
            "yaw_deg": yaw, "pitch_deg": pitch, "roll_deg": 0.0, "side": None}


SWEEP = [frame(i * 0.25, y) for i, y in enumerate(range(-60, 66, 6))]      # −60…+60°, 21 kare


def measure_tag(path):
    """Fotoğraf dosyasındaki 'yaw=..' etiketinden açı; video karesinin açısı dosya içinden değil kayıttan."""
    raw = path.read_bytes()
    if raw.startswith(b"yaw="):
        return {"kind": "face", "yaw_deg": float(raw[4:]), "pitch_deg": 0.0, "roll_deg": 0.0, "side": None}
    return {"kind": "silhouette", "yaw_deg": None, "pitch_deg": None, "roll_deg": None, "side": None}


def setup(tmp_path, photos):
    inputs = {"video": tmp_path / "video"}
    inputs["video"].write_bytes(MP4)
    for i, yaw in enumerate(photos):
        k = f"p{i:02d}"
        (tmp_path / k).write_bytes(f"yaw={yaw}".encode())
        inputs[k] = tmp_path / k
    return inputs, {k: f"IMG_{k}.jpg" for k in inputs if k != "video"}


def test_pick_bins_gives_eight_plus_angles():
    got = pick_bins(SWEEP, pitch_max=25)
    assert len(got) >= 8
    assert [round(f["yaw_deg"] / 15) for f in got] == sorted({round(f["yaw_deg"] / 15) for f in got})


def test_pick_bins_skips_blurry_and_tilted():
    fr = [frame(0, 0, sharp=10), frame(1, 1, sharp=100), frame(2, 30, pitch=40)]
    got = pick_bins(fr, pitch_max=25)
    assert [f["t"] for f in got] == [1]


def test_pick_missing_only_requested_slots():
    got = pick_missing(SWEEP, ["left45"], lambda m: views.label(m, 1.0))
    assert list(got) == ["left45"] and abs(got["left45"]["yaw_deg"] + 45) == 3   # −45'e en yakın (−48/−42)


def test_full_photo_set_ignores_video(tmp_path):
    inputs, labels = setup(tmp_path, [0, 45, -45, 70, -70])
    out, lab, warn = views.add_video_frames(inputs, labels, measure_tag, sample=lambda p: SWEEP, right_sign=1.0)
    assert out == inputs and lab == labels
    assert warn[0]["code"] == "VIDEO_UNUSED"


def test_missing_45_filled_from_video(tmp_path):
    inputs, labels = setup(tmp_path, [0, 45])
    out, lab, warn = views.add_video_frames(inputs, labels, measure_tag, sample=lambda p: SWEEP, right_sign=1.0)
    new = sorted(set(out) - set(inputs))
    assert new == ["p02", "p03", "p04"]                       # left45 + iki profil (±60°)
    assert all(lab[k].startswith("video ") for k in new)
    assert warn[0]["code"] == "VIDEO_FRAMES"
    out2, vu, _ = views.resolve(out, lab, measure=lambda p: measure_tag(p) if p.name in inputs else
                                next(f for f in SWEEP if f"video {f['t']:.1f} sn" == lab[p.name]), right_sign=1.0)
    assert {v["slot"] for v in vu if v["used"]} >= {"front", "right45", "left45"}


def test_video_only_uses_bins(tmp_path):
    inputs, labels = setup(tmp_path, [])
    out, lab, warn = views.add_video_frames(inputs, labels, measure_tag, sample=lambda p: SWEEP, right_sign=1.0)
    assert len([k for k in out if k.startswith("p")]) >= 8
    assert (tmp_path / "p00").read_bytes()[:3] == b"\xff\xd8\xff"   # JPEG yazıldı


def test_video_only_without_face_is_no_face(tmp_path):
    inputs, labels = setup(tmp_path, [])
    with pytest.raises(ApiError) as e:
        views.add_video_frames(inputs, labels, measure_tag, sample=lambda p: [], right_sign=1.0)
    assert e.value.code == "NO_FACE" and e.value.field == "video"


def test_broken_video_keeps_photos(tmp_path):
    inputs, labels = setup(tmp_path, [0])

    def boom(p):
        raise RuntimeError("çözülemedi")
    out, _, warn = views.add_video_frames(inputs, labels, measure_tag, sample=boom, right_sign=1.0)
    assert out == inputs and warn[0]["code"] == "VIDEO_UNUSED"


# ---------------------------------------------------------------- API: yalnız video
client = TestClient(main.app)


def test_api_accepts_video_only(monkeypatch):
    def prep(inputs, labels):
        inputs, labels, w = views.add_video_frames(inputs, labels, measure_tag, sample=lambda p: SWEEP, right_sign=1.0)
        fake = {f"video {f['t']:.1f} sn": f for f in SWEEP}
        out, vu, w2 = views.resolve(inputs, labels, measure=lambda p: fake[labels[p.name]], right_sign=1.0)
        return out, vu, w2 + w

    monkeypatch.setattr(main.manager, "prepare", prep)
    monkeypatch.setenv("PIPELINE_MODE", "mock")
    monkeypatch.setenv("MOCK_STAGE_DELAY", "0")
    r = client.post("/api/jobs", files=[("video", ("v.mp4", MP4, "video/mp4"))])
    assert r.status_code == 202, r.json()
    t = time.time()
    while (body := client.get(f"/api/jobs/{r.json()['job_id']}").json())["status"] not in ("done", "error"):
        assert time.time() - t < 10
        time.sleep(0.05)
    assert body["status"] == "done", body
    assert len(body["views_used"]) >= 8 and all(v["file"].startswith("video ") for v in body["views_used"])
    assert any(w["code"] == "VIDEO_FRAMES" for w in body["warnings"])
    client.delete(f"/api/jobs/{body['job_id']}")


def test_api_without_photos_or_video_still_needs_slots():
    r = client.post("/api/jobs", files=[("front", ("a.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 16, "image/jpeg"))])
    assert r.json()["error"]["code"] == "MISSING_FILE"



def test_full_photo_set_does_not_decode_video(tmp_path):
    inputs, labels = setup(tmp_path, [0, 45, -45, 70, -70])

    calls = []
    out, _, warn = views.add_video_frames(inputs, labels, measure_tag, sample=lambda p: calls.append(p) or SWEEP,
                                          right_sign=1.0)
    assert calls == [] and out == inputs and warn[0]["code"] == "VIDEO_UNUSED"


def test_lens_f35_tele_and_unknown(tmp_path):
    from video import F35_TELE_MM, lens_f35
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(MP4 + b"\x00" * 100 + b"com.honor.lens.model" + b"\x00" * 8 + b"back_tele")
    b.write_bytes(MP4 + b"\x00" * 100)
    assert lens_f35(a) == F35_TELE_MM and lens_f35(b) is None


def test_frames_get_exif_focal(tmp_path):
    from pipeline.landmarks import load_image
    inputs, labels = setup(tmp_path, [])
    inputs["video"].write_bytes(MP4 + b"back_tele")
    out, _, warn = views.add_video_frames(inputs, labels, measure_tag, sample=lambda p: SWEEP, right_sign=1.0)
    assert load_image(out["p00"])[1] == 80.0 and "odak 80 mm" in warn[0]["message"]
