"""Level 0 (fallback.py) ve jobs.py yedek düşüşü testleri. Gerçek yüz kullanılmaz:
noktalar kanonik yüz modelinin sahte bir görüntüye izdüşümüdür."""

import json
import time

import numpy as np
import pytest
from PIL import Image

import fallback as fb
from jobs import JobManager, verify_output

needs_models = pytest.mark.skipif(
    not (fb.CANONICAL_PATH.exists() and fb.LANDMARKER_PATH.exists()),
    reason="models/mediapipe yok; scripts/download_models.ps1 çalıştırın",
)


def synth_landmarks(yaw_deg=0.0, px_per_mm=3.0, iris_mm=fb.IRIS_MM):
    """Kanonik modeli döndürüp görüntüye izdüşürür; 468 yüz + 10 iris noktası (piksel)."""
    V, _, _ = fb.load_canonical()
    a = np.radians(yaw_deg)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    P = V @ R.T
    lm = np.stack([600 + px_per_mm * P[:, 0], 700 - px_per_mm * P[:, 1], -px_per_mm * P[:, 2]], 1)
    iris = []
    for outer, inner in ((33, 133), (263, 362)):
        c = (lm[outer] + lm[inner]) / 2
        r = iris_mm / 2 * px_per_mm
        iris += [c, c + [r, 0, 0], c + [0, -r, 0], c + [-r, 0, 0], c + [0, r, 0]]
    return np.vstack([lm, iris])


RGB = np.full((1400, 1200, 3), 128, np.uint8)


@needs_models
def test_canonical_mesh_closed_except_outline():
    V, F, mirror = fb.load_canonical()
    assert V.shape == (468, 3)
    assert len(fb._boundary_loops(F)) == 1                  # gözler ve ağız kapalı, yalnız dış sınır
    assert all(mirror[mirror[i]] == i for i in range(468))  # ayna eşlemesi kendi tersi


@needs_models
@pytest.mark.parametrize("yaw", [0.0, 12.0])
def test_build_level0_outputs_valid(tmp_path, yaw):
    info = fb.build_level0(RGB, synth_landmarks(yaw), tmp_path, "t")
    verify_output(tmp_path)                                  # GLB geri okunuyor, köşe sayısı tutuyor
    meta = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert meta["schema"] == "prosicht.meta/1" and meta["level"] == "fallback"
    assert len(meta["tools"]) == 12 and all(t["vertices"] for t in meta["tools"])
    assert info["scale"]["method"] == "iris" and abs(info["scale"]["factor"] - 1.0) < 0.02
    lm = meta["landmarks"]
    assert lm["pronasale"]["pos"][2] > lm["nasion"]["pos"][2]       # burun ucu önde (+Z)
    assert lm["nasion"]["pos"][1] > lm["subnasale"]["pos"][1]       # kök yukarıda (+Y)
    assert lm["alar_crease_l"]["pos"][0] > 0 > lm["alar_crease_r"]["pos"][0]  # +X kişinin solu
    assert 25 < meta["scale"]["checks"]["intercanthal_mm"] < 45


@needs_models
def test_iris_sets_scale(tmp_path):
    info = fb.build_level0(RGB, synth_landmarks(iris_mm=13.0), tmp_path, "t")
    assert abs(info["scale"]["factor"] - 11.7 / 13.0) < 0.01


def wait(manager, jid, timeout=20):
    t = time.time()
    while time.time() - t < timeout:
        job = manager.get(jid)
        if job.status in ("done", "error"):
            return job
        time.sleep(0.05)
    raise AssertionError("iş bitmedi")


def failing_runner(**_):
    raise NotImplementedError("ana hat yok")


def png_bytes():
    import io
    buf = io.BytesIO()
    Image.fromarray(RGB).save(buf, "PNG")
    return buf.getvalue()


@needs_models
def test_job_falls_back_to_level0(tmp_path, monkeypatch):
    monkeypatch.setattr(fb, "detect_landmarks", lambda rgb: synth_landmarks())
    m = JobManager(failing_runner, tmp_path, fallback=fb.run_level0, no_face_types=(fb.NoFace,))
    job = m.submit({"front": png_bytes(), "right45": b"x", "left45": b"x"}, {})
    job = wait(m, job.id)
    assert job.status == "done", job.error
    assert job.level == "fallback"
    assert job.warnings[0]["code"] == "PIPELINE_FALLBACK"
    assert (tmp_path / "outputs" / job.id / "model.glb").exists()
    assert not (tmp_path / "uploads" / job.id).exists()         # yüklemeler silindi


@needs_models
def test_job_no_face_is_reported(tmp_path):
    m = JobManager(failing_runner, tmp_path, fallback=fb.run_level0, no_face_types=(fb.NoFace,))
    job = wait(m, m.submit({"front": png_bytes()}, {}).id)      # düz gri görüntü: yüz yok
    assert job.status == "error" and job.error["code"] == "NO_FACE"


def test_job_without_fallback_still_errors(tmp_path):
    m = JobManager(failing_runner, tmp_path)
    job = wait(m, m.submit({"front": b"x"}, {}).id)
    assert job.status == "error" and job.error["code"] == "PIPELINE_FAILED"


@needs_models
def test_verify_output_rejects_mismatch(tmp_path):
    fb.build_level0(RGB, synth_landmarks(), tmp_path, "t")
    meta = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    meta["topology"]["glb_to_topo"] = meta["topology"]["glb_to_topo"][:-1]
    (tmp_path / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(RuntimeError):
        verify_output(tmp_path)


def test_pipeline_no_face_skips_fallback(tmp_path):
    from pipeline.real import PipelineError

    def no_face_runner(**_):
        raise PipelineError("NO_FACE", "Ön fotoğrafta yüz bulamadık.", "front")

    called = []
    m = JobManager(no_face_runner, tmp_path, fallback=lambda **kw: called.append(1), no_face_types=(fb.NoFace,))
    job = wait(m, m.submit({"front": b"x"}, {}).id)
    assert job.status == "error" and job.error["code"] == "NO_FACE" and job.error["field"] == "front"
    assert job.error["message"] == "Ön fotoğrafta yüz bulamadık."
    assert not called                                           # yedek hat çalışmadı


# ---------------------------------------------------------------- #67: ön yoksa / önde yüz yoksa başka fotoğraf
def _fake_faces(monkeypatch, faces):
    """faces: dosya adı → burun kayıklığı (yüz) ya da None (yüz yok). İşaret pikseli sol üstte: dik görüntü."""
    from pathlib import Path

    imgs = {}
    for name, a in faces.items():
        img = np.zeros((6, 6, 3), np.uint8)
        img[0, 0] = (255, 255, 255) if a is not None else (0, 0, 0)
        img[0, 1, 0] = int(round((a or 0) * 100))
        imgs[name] = img
    upside = {n for n in faces if n.endswith("_ters")}
    for n in upside:
        imgs[n] = np.ascontiguousarray(imgs[n][::-1, ::-1])
    monkeypatch.setattr(fb, "load_rgb", lambda p: imgs[Path(p).name])

    def detect(rgb):
        if rgb[0, 0, 0] != 255:
            raise fb.NoFace("yok")
        lm = np.zeros((478, 3))
        a = rgb[0, 1, 0] / 100
        lm[234, 0], lm[454, 0], lm[1, 0] = 0.0, 100.0, 50.0 + 50.0 * a
        return lm

    monkeypatch.setattr(fb, "detect_landmarks", detect)


def test_pick_face_uses_front_when_it_has_a_face(monkeypatch):
    from pathlib import Path

    _fake_faces(monkeypatch, {"on": 0.0, "yan": 0.3})
    name, _, _, warn = fb._pick_face({"front": Path("on"), "photos": [Path("yan")]})
    assert name == "front" and warn == []


def test_pick_face_without_front_takes_most_frontal(monkeypatch):
    from pathlib import Path

    _fake_faces(monkeypatch, {"yan45": 0.5, "yan20": 0.2, "arka": None})
    name, _, _, warn = fb._pick_face({"photos": [Path("arka"), Path("yan45"), Path("yan20")]})
    assert name == "yan20" and warn[0]["code"] == "FALLBACK_FRONT_SWITCHED"


def test_pick_face_front_without_face_switches_and_handles_upside_down(monkeypatch):
    from pathlib import Path

    _fake_faces(monkeypatch, {"on": None, "on_ters": 0.05, "yan": 0.4})
    name, rgb, _, warn = fb._pick_face({"front": Path("on"), "right45": Path("yan"), "photos": [Path("on_ters")]})
    assert name == "on_ters" and rgb[0, 0, 0] == 255 and warn[0]["code"] == "FALLBACK_FRONT_SWITCHED"


def test_pick_face_no_face_anywhere(monkeypatch):
    from pathlib import Path

    _fake_faces(monkeypatch, {"on": None, "arka": None})
    with pytest.raises(fb.NoFace):
        fb._pick_face({"front": Path("on"), "photos": [Path("arka")]})
