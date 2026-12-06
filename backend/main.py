"""FastAPI uygulaması: API sözleşmesi docs/ARCHITECTURE.md §12. Sahip: Backend (Üye2).

Çalıştırma (backend klasöründe): uvicorn main:app --reload --host 127.0.0.1
Demo: frontend'de `npm run build` → frontend/dist varsa aynı adresten (/) sunulur.
"""

from __future__ import annotations

import base64
import json
import os
import zipfile
from contextlib import asynccontextmanager
from functools import lru_cache, partial
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()
# PyTorch iş parçacığı: 32 çekirdekte varsayılan 16 iş parçacığı küçük problemlerde (5023 köşe, binlerce geri
# yayılım) birbirini bekliyor. Muharrem 9 foto aynı iş: 16 → 188 sn, 8 → 67, 4 → 62, 2 → 66 sn. OpenMP/MKL
# torch yüklenmeden ayarlanmalı (iş parçacığı sayısını işçi iş parçacığı da buradan alır); TORCH_THREADS ile değişir.
TORCH_THREADS = int(os.getenv("TORCH_THREADS", "4"))
for _k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, str(TORCH_THREADS))

from errors import ApiError  # noqa: E402 — iş parçacığı ayarı önce
from export.obj import write_obj_zip  # noqa: E402
from fallback import CANONICAL_PATH, LANDMARKER_PATH, NoFace, run_level0  # noqa: E402
from jobs import JobManager  # noqa: E402
from pipeline import run_pipeline  # noqa: E402
from quality import PHOTO_SLOTS, REQUIRED_SLOTS, check_photo, validate_photo, validate_video  # noqa: E402
from texture.bake import bake_texture  # noqa: E402
from views import MAX_PHOTOS, MAX_TOTAL_BYTES, headpose_available, prepare as prepare_views  # noqa: E402

VERSION = "0.1.0"
BASE = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE / "data"))
# Çıktılar yüz verisi: biten iş en geç JOB_TTL_HOURS sonra silinir (0 = süresiz). PURGE_ON_START=0:
# açılışta eski iş klasörlerine dokunma (önceden hazırlanmış çıktıyı elle incelemek için).
JOB_TTL_HOURS = float(os.getenv("JOB_TTL_HOURS", "6"))
PURGE_ON_START = os.getenv("PURGE_ON_START", "1") != "0"
FRONTEND_DIST = BASE.parent / "frontend" / "dist"

@asynccontextmanager
async def lifespan(_: FastAPI):
    """Gerçek hatta açılışta ısınma (pipeline.real.warmup): FLAME, MediaPipe, segmenter yüklenir,
    PyTorch'un ilk çağrı maliyeti ödenir → ilk iş ~5 sn kısalır. Hata vermez; mock modda atlanır."""
    if os.getenv("PIPELINE_MODE", "mock") == "real":
        from pipeline.real import warmup

        print("warmup:", warmup(), flush=True)
    yield


app = FastAPI(title="Pro Sicht burun simülasyonu API", version=VERSION, lifespan=lifespan)

origins = [
    o.strip()
    for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def _torch_threads() -> None:
    """İşçi iş parçacığında da TORCH_THREADS (torch yüklüyse; mock hatta torch yüklenmez)."""
    import sys

    if "torch" in sys.modules:
        sys.modules["torch"].set_num_threads(TORCH_THREADS)


def _runner(inputs, out_dir, options, on_stage):
    """Doku, iş başına yüklenen dosyaların tam çözünürlüğünden örneklenir (paths)."""
    _torch_threads()
    return run_pipeline(inputs=inputs, out_dir=out_dir, options=options, on_stage=on_stage,
                        bake_texture=partial(bake_texture, paths=inputs))


manager = JobManager(_runner, DATA_DIR, fallback=run_level0, no_face_types=(NoFace,), prepare=prepare_views,
                     ttl_s=JOB_TTL_HOURS * 3600 or None, purge_on_start=PURGE_ON_START)


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status, content=exc.body())


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    err = exc.errors()[0] if exc.errors() else {}
    field = str(err.get("loc", ["", ""])[-1]) or None
    code = "MISSING_FILE" if err.get("type") == "missing" else "BAD_REQUEST"
    msg = "Eksik alan: " + (field or "?") if code == "MISSING_FILE" else "İstek geçersiz."
    return JSONResponse(status_code=422, content={"error": {"code": code, "message": msg, "field": field}})


@lru_cache
def _gpu() -> bool:
    try:
        import torch  # noqa: PLC0415 — yavaş import, yalnız bir kez
        return bool(torch.cuda.is_available())
    except Exception:  # noqa: BLE001
        return False


@app.get("/health")
def health():
    models_loaded = LANDMARKER_PATH.exists() and CANONICAL_PATH.exists()   # level 0 için gerekenler
    return {"status": "ok", "gpu": _gpu(), "models_loaded": models_loaded, "version": VERSION,
            "pipeline_mode": os.getenv("PIPELINE_MODE", "mock"),
            "headpose": headpose_available()}   # WHENet: açısız yüklemede yüzsüz fotoğrafların pozu için


@app.post("/api/check-photo")
async def api_check_photo(file: UploadFile = File(...), slot: str | None = Form(None)):
    slot = slot or None                                   # boş/yok = yuvasız (§9.1): açıyı sunucu bulur
    if slot is not None and slot not in PHOTO_SLOTS:
        raise ApiError("BAD_REQUEST", "Geçersiz yuva.", "slot")
    data = await file.read()
    return await run_in_threadpool(check_photo, data, slot)   # MediaPipe: toplu yüklemede olay döngüsü kilitlenmesin


@app.post("/api/jobs", status_code=202)
async def api_create_job(
    photos: list[UploadFile | str] | None = File(None),   # str: dosyası seçilmemiş boş alan
    front: UploadFile | None = File(None),
    right45: UploadFile | None = File(None),
    left45: UploadFile | None = File(None),
    right90: UploadFile | None = File(None),
    left90: UploadFile | None = File(None),
    video: UploadFile | None = File(None),
    known_ipd_mm: float | None = Form(None),
    subject_label: str | None = Form(None),
):
    """İki biçim (§9.1): açısız `photos` (tekrarlı, 1-24; açıyı sunucu bulur) ve/veya adlandırılmış yuvalar.
    photos ve video yoksa eski kural: front/right45/left45 zorunlu. İkisi birlikte gelirse yuva adı önceliklidir.
    video: eksik açılar (yalnız video gelirse bütün açılar) karelerinden seçilir (video.py, views.add_video_frames)."""
    files: dict[str, bytes] = {}
    labels: dict[str, str] = {}
    ups = [p for p in (photos or []) if not isinstance(p, str) and p is not None]
    if len(ups) > MAX_PHOTOS:
        raise ApiError("BAD_REQUEST", f"En fazla {MAX_PHOTOS} fotoğraf yüklenebilir.", "photos")
    total = 0
    for up in ups:
        data = await up.read()
        if not data:
            continue                                   # tarayıcı boş dosya alanı gönderebilir
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise ApiError("FILE_TOO_LARGE", f"Fotoğrafların toplamı {MAX_TOTAL_BYTES // 2**20} MB'tan büyük.", "photos")
        validate_photo(data, "photos")
        key = f"p{len(labels):02d}"
        files[key] = data
        labels[key] = Path(up.filename or "").name[:120] or key
    for slot, up in (("front", front), ("right45", right45), ("left45", left45),
                     ("right90", right90), ("left90", left90)):
        if up is None:
            continue
        data = await up.read()
        if not data:
            if slot in REQUIRED_SLOTS and not labels and video is None:
                raise ApiError("MISSING_FILE", f"{slot} fotoğrafı boş.", slot)
            continue
        validate_photo(data, slot)
        files[slot] = data
    if video is not None:
        data = await video.read()
        if data:
            validate_video(data)
            files["video"] = data
    if not labels and "video" not in files:
        for slot in REQUIRED_SLOTS:
            if slot not in files:
                raise ApiError("MISSING_FILE", f"Eksik alan: {slot}", slot)
    options = {"known_ipd_mm": known_ipd_mm, "subject_label": subject_label, "nose_refine": True}
    job = manager.submit(files, options, labels)
    return {"job_id": job.id, "status": job.status, "created_at": job.created_at}


@app.get("/api/jobs/{job_id}")
def api_get_job(job_id: str):
    return manager.get(job_id).public()


@app.get("/api/jobs/{job_id}/{name}")
def api_job_file(job_id: str, name: str):
    if name == "model_obj.zip":                            # ilk istekte GLB'den üretilir (export/obj.py)
        out = manager.output_dir(job_id)
        if not (out / name).exists():
            try:
                write_obj_zip(out / "model.glb", out / name)
            except Exception as exc:  # noqa: BLE001 — GLB okunamadı / trimesh hatası
                raise ApiError("PIPELINE_FAILED", f"OBJ üretilemedi ({type(exc).__name__}).") from None
    path = manager.output_path(job_id, name)
    media = {"glb": "model/gltf-binary", "json": "application/json", "zip": "application/zip"}[path.suffix[1:]]
    return FileResponse(path, media_type=media, headers={"Cache-Control": "no-store"})


@app.post("/api/jobs/{job_id}/export")
async def api_export(job_id: str, request: Request):
    out = manager.output_dir(job_id)
    body = await request.json()
    changes = body.get("changes")
    if not isinstance(changes, dict):
        raise ApiError("BAD_REQUEST", "changes alanı gerekli.", "changes")
    subject = "".join(c for c in str(changes.get("subject") or "kisi1") if c.isalnum() or c in "_-")[:32] or "kisi1"
    names = [f"{subject}_original.glb", f"{subject}_changes.json"]
    with zipfile.ZipFile(out / "export.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(out / "model.glb", names[0])
        z.writestr(names[1], json.dumps(changes, ensure_ascii=False, indent=2))
        if body.get("pafta_pdf_base64"):
            names.append(f"{subject}_pafta.pdf")
            z.writestr(names[2], base64.b64decode(body["pafta_pdf_base64"]))
    return {"zip_url": f"/api/jobs/{job_id}/export.zip", "files": names}


@app.delete("/api/jobs/{job_id}")
def api_delete_job(job_id: str):
    manager.delete(job_id)
    return {"deleted": True}


# Demo sürümü: derlenmiş arayüz aynı adresten (CORS gerekmez). API rotalarından SONRA bağlanır.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
