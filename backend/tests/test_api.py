"""API sözleşmesi testleri (ARCHITECTURE §12), mock hat ile. Gerçek yüz kullanılmaz."""

import time

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64          # içerik imzası yeterli
PHOTOS = {s: (f"{s}.jpg", JPG, "image/jpeg") for s in ("front", "right45", "left45")}


def wait_done(job_id, timeout=10):
    t = time.time()
    while time.time() - t < timeout:
        body = client.get(f"/api/jobs/{job_id}").json()
        if body["status"] in ("done", "error"):
            return body
        time.sleep(0.05)
    raise AssertionError("iş bitmedi")


def test_job_end_to_end():
    r = client.post("/api/jobs", files=PHOTOS)
    assert r.status_code == 202
    job_id = r.json()["job_id"]
    body = wait_done(job_id)
    assert body["status"] == "done", body
    assert body["level"] in ("refined", "flame", "fallback")
    assert body["result"]["glb_url"].endswith("/model.glb")
    assert body["timings"]["total_s"] is not None

    glb = client.get(f"/api/jobs/{job_id}/model.glb")
    assert glb.status_code == 200 and glb.content[:4] == b"glTF"
    meta = client.get(f"/api/jobs/{job_id}/meta.json").json()
    assert meta["schema"] == "prosicht.meta/1" and meta["job_id"] == job_id
    assert len(meta["tools"]) >= 6
    assert client.get(f"/api/jobs/{job_id}/report.json").status_code == 200

    obj = client.get(f"/api/jobs/{job_id}/model_obj.zip")                # ilk istekte GLB'den üretilir
    assert obj.status_code == 200 and obj.content[:2] == b"PK"
    import io
    import zipfile
    names = zipfile.ZipFile(io.BytesIO(obj.content)).namelist()
    assert {"model.obj", "model.mtl", "BENIOKU.txt"} <= set(names)
    assert client.get(f"/api/jobs/{job_id}/model_obj.zip").content == obj.content   # ikinci istek: aynı dosya

    exp = client.post(f"/api/jobs/{job_id}/export", json={"changes": {"subject": "kisi1", "final": []}})
    assert exp.status_code == 200
    assert client.get(exp.json()["zip_url"]).status_code == 200

    assert client.delete(f"/api/jobs/{job_id}").json() == {"deleted": True}
    assert client.get(f"/api/jobs/{job_id}").status_code == 404


def test_missing_photo_is_422():
    r = client.post("/api/jobs", files={k: v for k, v in PHOTOS.items() if k != "left45"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "MISSING_FILE"
    assert r.json()["error"]["field"] == "left45"


def test_bad_file_type_is_415():
    files = dict(PHOTOS, front=("front.jpg", b"not an image", "image/jpeg"))
    r = client.post("/api/jobs", files=files)
    assert r.status_code == 415
    assert r.json()["error"] == {"code": "BAD_FILE_TYPE", "message": r.json()["error"]["message"], "field": "front"}


def test_unknown_job_is_404():
    r = client.get("/api/jobs/yok")
    assert r.status_code == 404 and r.json()["error"]["code"] == "JOB_NOT_FOUND"


def _gray_jpg():
    import io

    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (900, 1200), (128, 128, 128)).save(buf, "JPEG")
    return buf.getvalue()


def test_check_photo_shape():
    r = client.post("/api/check-photo", files={"file": ("a.jpg", _gray_jpg(), "image/jpeg")}, data={"slot": "front"})
    assert r.status_code == 200
    body = r.json()
    assert {"slot", "ok", "detected_slot", "yaw_deg", "pitch_deg", "roll_deg", "blur", "brightness",
            "face_ratio", "neutral", "warnings"} <= body.keys()
    assert body["ok"] is False and body["warnings"][-1]["code"] == "NO_FACE"   # yüz yok: ön yuva engellenir


def test_check_photo_corrupt_jpg_is_415():
    r = client.post("/api/check-photo", files={"file": ("a.jpg", JPG, "image/jpeg")}, data={"slot": "front"})
    assert r.status_code == 415 and r.json()["error"]["code"] == "BAD_FILE_TYPE"


def test_check_photo_without_slot():
    """§9.1: yuva isteğe bağlı; yüzsüz fotoğraf engellenmez, siluet olarak döner."""
    r = client.post("/api/check-photo", files={"file": ("a.jpg", _gray_jpg(), "image/jpeg")})
    assert r.status_code == 200, r.json()
    body = r.json()
    assert body["slot"] is None and body["ok"] is True
    assert body["face_found"] is False and body["kind"] == "silhouette"
    assert all(w["severity"] != "block" for w in body["warnings"])


def test_check_photo_bad_slot_is_422():
    r = client.post("/api/check-photo", files={"file": ("a.jpg", _gray_jpg(), "image/jpeg")}, data={"slot": "back"})
    assert r.status_code == 422 and r.json()["error"]["field"] == "slot"
