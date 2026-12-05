"""Açısız fotoğraflar (§9.1, backend/views.py): yuva ataması ve `photos` alanıyla iş. Gerçek yüz yok: açı ölçümü sahte,
fotoğraf baytlarına yazılmış "yaw=..;pitch=.." etiketinden okunur."""

import time
from functools import partial

import pytest
from fastapi.testclient import TestClient

import main
import views
from errors import ApiError
from views import assign_slots, merge_pipeline_views, resolve

JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 16


def face(name, yaw, pitch=0.0):
    return {"name": name, "kind": "face", "yaw_deg": yaw, "pitch_deg": pitch, "side": None}


def sil(name, side):
    return {"name": name, "kind": "silhouette", "yaw_deg": None, "pitch_deg": None, "side": side}


# ---------------------------------------------------------------- assign_slots
def test_assign_five_standard_views():
    v = [face("a", 44), face("b", -2), face("c", -47), sil("d", "right"), sil("e", "left")]
    assert assign_slots(v, set()) == {"front": "b", "right45": "a", "left45": "c", "right90": "d", "left90": "e"}


def test_assign_respects_right_sign():
    v = [face("a", 44), face("b", 0), face("c", -47)]
    assert assign_slots(v, set(), right_sign=-1.0) == {"front": "b", "right45": "c", "left45": "a"}


def test_assign_picks_closest_and_skips_tilted():
    v = [face("on", 1.5), face("on2", -13.8), face("r20", 22), face("r45", 43.5), face("alt", 0.2, -49.6),
         face("ust", -1.2, 41.0), face("r61", 61.0)]
    got = assign_slots(v, set())
    assert got == {"front": "on", "right45": "r45", "right90": "r61"}       # alt/üst yuvaya girmez


def test_assign_face_profile_vs_silhouette_profile():
    v = [face("f", 0), face("r61", 61.0), sil("rs", "right")]
    assert assign_slots(v, set())["right90"] == "rs"                         # yüzsüz profil daha yakın sayılır
    v = [face("f", 0), face("r80", 80.0), sil("rs", "right")]
    assert assign_slots(v, set())["right90"] == "r80"


def test_assign_explicit_slot_wins():
    v = [face("a", 44), face("b", 0)]
    assert assign_slots(v, {"front"}) == {"right45": "a"}


def test_assign_front_fallback_when_no_frontal():
    v = [face("a", 30), face("b", -52)]
    got = assign_slots(v, set())
    assert got == {"front": "a", "left45": "b"}                          # bütün yüzler yuvadaydı: en düzü öne taşınır
    v = [sil("arka", None), face("r", 44), sil("l90", "left")]
    assert assign_slots(v, set()) == {"front": "r", "left90": "l90"}     # tek yüz 45'teydi → ön (NO_FACE değil)
    v = [face("a", 30), face("b", 35)]
    assert assign_slots(v, set()) == {"right45": "b", "front": "a"}      # b 45'e daha yakın; kalan en düz ön
    v = [face("ust", 0, 41.0), face("r", 35)]
    assert assign_slots(v, set()) == {"right45": "r", "front": "ust"}    # dik fotoğraf yalnız başka yoksa ön
    v = [face("ust", 0, 41.0), face("r", 35), face("r2", 50)]
    assert assign_slots(v, set())["front"] == "r"                        # önce dik olmayanlar


def test_assign_unknown_silhouette_unused():
    assert assign_slots([face("f", 0), sil("back", None)], set()) == {"front": "f"}


# ---------------------------------------------------------------- resolve
def fake_measure(path):
    """Dosyadaki 'yaw=..;pitch=..' ya da 'side=..' etiketinden açı; etiket yoksa yüzsüz, yön belirsiz."""
    raw = path.read_bytes()[len(JPG):].decode()
    if raw == "bozuk":
        raise views.BadPhoto("çözülemedi")
    if raw == "model":
        raise RuntimeError("MediaPipe modeli yok")
    kv = dict(p.split("=") for p in raw.split(";") if "=" in p)
    if "yaw" in kv:
        return {"kind": "face", "yaw_deg": float(kv["yaw"]), "pitch_deg": float(kv.get("pitch", 0)),
                "roll_deg": 0.0, "side": None}
    return {"kind": "silhouette", "yaw_deg": None, "pitch_deg": None, "roll_deg": None, "side": kv.get("side")}


def photo(tag: str) -> bytes:
    return JPG + tag.encode()


def write(tmp_path, items):
    inputs = {}
    for k, data in items.items():
        (tmp_path / k).write_bytes(data)
        inputs[k] = tmp_path / k
    return inputs


def test_resolve_builds_slots_and_views(tmp_path):
    inputs = write(tmp_path, {"p00": photo("yaw=44"), "p01": photo("yaw=0"), "p02": photo("yaw=-46"),
                              "p03": photo("side=left"), "p04": photo(""), "video": b"x"})
    out, vu, warns = resolve(inputs, {"p00": "a.jpg"}, measure=fake_measure, right_sign=1.0, headpose=lambda: True)
    assert out["front"].name == "p01" and out["right45"].name == "p00" and out["left90"].name == "p03"
    assert [p.name for p in out["photos"]] == ["p04"]          # yalnız yuvasızlar; atananlar yuva adıyla (çift girmez)
    assert "p00" not in out and out["video"].name == "video"
    assert len(vu) == 5 and vu[0]["file"] == "a.jpg" and vu[0]["slot"] == "right45" and vu[0]["used"]
    back = vu[4]
    assert back["used"] is False and back["kind"] == "silhouette" and back["reason"]
    assert warns == []


def test_resolve_no_face_raises(tmp_path):
    inputs = write(tmp_path, {"p00": photo("side=left"), "p01": photo("")})
    with pytest.raises(ApiError) as e:
        resolve(inputs, measure=fake_measure, right_sign=1.0)
    assert e.value.code == "NO_FACE" and e.value.field == "photos"


def test_resolve_warns_missing_45(tmp_path):
    inputs = write(tmp_path, {"p00": photo("yaw=0"), "p01": photo("yaw=40")})
    _, _, warns = resolve(inputs, measure=fake_measure, right_sign=1.0)
    assert [w["code"] for w in warns] == ["VIEW_MISSING"]


def test_resolve_warns_headpose_missing(tmp_path):
    inputs = write(tmp_path, {"p00": photo("yaw=0"), "p01": photo("yaw=44"), "p02": photo("yaw=-44"),
                              "p03": photo("side=left"), "p04": photo(""), "p05": photo("bozuk")})
    _, _, warns = resolve(inputs, measure=fake_measure, right_sign=1.0, headpose=lambda: False)
    (w,) = warns
    assert w["code"] == "HEADPOSE_MISSING" and "2 fotoğraf" in w["message"]   # açılamayan sayılmaz
    _, _, warns = resolve(inputs, measure=fake_measure, right_sign=1.0, headpose=lambda: True)
    assert warns == []


def test_resolve_headpose_not_needed_when_all_faces(tmp_path):
    inputs = write(tmp_path, {"p00": photo("yaw=0"), "p01": photo("yaw=44"), "p02": photo("yaw=-44")})
    _, _, warns = resolve(inputs, measure=fake_measure, right_sign=1.0, headpose=lambda: False)
    assert warns == []


def test_headpose_available_is_bool():
    from views import headpose_available

    assert isinstance(headpose_available(), bool)


def test_resolve_without_photos_is_identity(tmp_path):
    inputs = write(tmp_path, {"front": JPG, "right45": JPG, "left45": JPG})
    assert resolve(inputs, measure=fake_measure) == (inputs, [], [])


def test_resolve_unreadable_photo_is_skipped(tmp_path):
    inputs = write(tmp_path, {"p00": photo("yaw=0"), "p01": photo("bozuk")})
    out, vu, _ = resolve(inputs, measure=fake_measure, right_sign=1.0)
    assert out["front"].name == "p00" and vu[1]["used"] is False and vu[1]["reason"] == "Fotoğraf açılamadı."


def test_resolve_model_error_is_not_no_face(tmp_path):
    inputs = write(tmp_path, {"p00": photo("model")})
    with pytest.raises(RuntimeError):                                    # PIPELINE_FAILED olur, NO_FACE değil
        resolve(inputs, measure=fake_measure, right_sign=1.0)


def test_merge_pipeline_views():
    vu = [{"name": "p00", "used": True, "reason": None}, {"name": "p01", "used": False, "reason": "x"},
          {"name": "p02", "used": True, "reason": None}, {"name": "p03", "used": False, "reason": "y"}]
    pipe = [{"name": "front", "file": "p00", "used": True}, {"name": "p01", "file": "p01", "used": True},
            {"name": "right90", "file": "p02", "used": False}, {"name": "p02", "file": "p03"}]   # used yok: dokunma
    merge_pipeline_views(vu, pipe)
    assert [v["view"] for v in vu] == ["front", "p01", "right90", "p02"]
    assert [v["used"] for v in vu] == [True, True, False, False]
    assert vu[1]["reason"] is None and vu[2]["reason"] == "Hat bu fotoğrafı kullanamadı." and vu[3]["reason"] == "y"
    merge_pipeline_views(vu, None)                                       # mock / level 0: değişmez


# ---------------------------------------------------------------- API: POST /api/jobs photos
client = TestClient(main.app)


@pytest.fixture(autouse=True)
def fake_prepare(monkeypatch):
    monkeypatch.setattr(main.manager, "prepare", partial(resolve, measure=fake_measure, right_sign=1.0))
    monkeypatch.setenv("PIPELINE_MODE", "mock")                          # demo makinesinde real olabilir
    monkeypatch.setenv("MOCK_STAGE_DELAY", "0")


def wait_done(job_id, timeout=10):
    t = time.time()
    while time.time() - t < timeout:
        body = client.get(f"/api/jobs/{job_id}").json()
        if body["status"] in ("done", "error"):
            return body
        time.sleep(0.05)
    raise AssertionError("iş bitmedi")


def test_job_with_photos_only():
    files = [("photos", (f"IMG_{i}.jpg", photo(t), "image/jpeg"))
             for i, t in enumerate(("yaw=45", "yaw=1", "yaw=-44", "", "side=right"))]
    r = client.post("/api/jobs", files=files)
    assert r.status_code == 202, r.json()
    body = wait_done(r.json()["job_id"])
    assert body["status"] == "done", body
    vu = body["views_used"]
    assert [v["file"] for v in vu] == [f"IMG_{i}.jpg" for i in range(5)]
    assert {v["slot"] for v in vu if v["used"]} == {"front", "right45", "left45", "right90"}
    assert set(body["slots_used"]) <= set(views.PHOTO_SLOTS)
    client.delete(f"/api/jobs/{body['job_id']}")


def test_job_photos_plus_explicit_slot():
    files = [("photos", ("a.jpg", photo("yaw=45"), "image/jpeg")), ("photos", ("b.jpg", photo("yaw=-45"), "image/jpeg")),
             ("front", ("on.jpg", photo("yaw=3"), "image/jpeg"))]
    body = wait_done(client.post("/api/jobs", files=files).json()["job_id"])
    assert body["status"] == "done", body
    assert {v["slot"] for v in body["views_used"]} == {"right45", "left45"}   # ön elle verildi
    client.delete(f"/api/jobs/{body['job_id']}")


def test_job_photos_all_faceless_is_no_face():
    files = [("photos", ("a.jpg", photo(""), "image/jpeg")), ("photos", ("b.jpg", photo("side=left"), "image/jpeg"))]
    body = wait_done(client.post("/api/jobs", files=files).json()["job_id"])
    assert body["status"] == "error" and body["error"]["code"] == "NO_FACE" and body["error"]["field"] == "photos"
    assert not (main.manager.uploads / body["job_id"]).exists()          # yüklemeler silindi (kişisel veri)


def test_empty_photo_part_is_skipped():
    files = [("photos", ("", b"", "application/octet-stream")), ("photos", ("a.jpg", photo("yaw=0"), "image/jpeg"))]
    r = client.post("/api/jobs", files=files)
    assert r.status_code == 202, r.json()
    body = wait_done(r.json()["job_id"])
    assert body["status"] == "done" and [v["file"] for v in body["views_used"]] == ["a.jpg"]
    client.delete(f"/api/jobs/{body['job_id']}")


def test_total_size_limit(monkeypatch):
    monkeypatch.setattr(main, "MAX_TOTAL_BYTES", 30)
    files = [("photos", (f"{i}.jpg", photo("yaw=0"), "image/jpeg")) for i in range(2)]
    r = client.post("/api/jobs", files=files)
    assert r.status_code == 413 and r.json()["error"]["field"] == "photos"


def test_too_many_photos_is_422():
    files = [("photos", (f"{i}.jpg", photo("yaw=0"), "image/jpeg")) for i in range(views.MAX_PHOTOS + 1)]
    r = client.post("/api/jobs", files=files)
    assert r.status_code == 422 and r.json()["error"]["code"] == "BAD_REQUEST"
    assert r.json()["error"]["field"] == "photos"


def test_bad_photo_type_is_415():
    files = [("photos", ("a.jpg", photo("yaw=0"), "image/jpeg")), ("photos", ("b.jpg", b"not an image", "image/jpeg"))]
    r = client.post("/api/jobs", files=files)
    assert r.status_code == 415 and r.json()["error"]["field"] == "photos"


def test_no_files_at_all_is_missing_front():
    r = client.post("/api/jobs", data={"subject_label": "x"})
    assert r.status_code == 422 and r.json()["error"] == {"code": "MISSING_FILE", "message": "Eksik alan: front",
                                                          "field": "front"}
