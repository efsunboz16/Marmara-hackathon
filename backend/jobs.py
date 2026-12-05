"""Tek işçili iş kuyruğu (ARCHITECTURE §5.3, §12.1, §12.4). Sahip: Backend (Üye2).

- İşler sırayla, tek arka plan iş parçacığında çalışır (GPU tek).
- Çıktı önce `outputs/{id}.tmp/` altına yazılır; GLB doğrulanınca klasör atomik olarak
  `outputs/{id}/` adını alır. Yarım dosya hiçbir zaman `done` olarak görünmez.
- Her işin iptal bayrağı var; işçi her aşama sınırında kontrol eder.
- Yüklenen dosyalar iş bitince silinir (kişisel veri, §8.12). Çıktılar (dokulu kafa = yüz verisi):
  istemci `DELETE` ile ("Yeni kişi"), en geç `ttl_s` sonra; açılışta da hiçbir işe bağlı olmayan eski
  klasörler silinir (yeniden başlatınca iş listesi bellekten düşer, o dosyalara API'den ulaşılamaz).
- prepare (isteğe bağlı): hattan önce, işçide çalışır; açısız fotoğrafları yuvalara atar (views.resolve, §9.1).
"""

from __future__ import annotations

import json
import queue
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from errors import ApiError
from views import merge_pipeline_views

STAGES = ["quality", "video", "david", "fit", "profile", "nose_refine", "scale", "texture", "export"]
OUTPUT_FILES = {"model.glb", "meta.json", "report.json", "model_obj.zip", "export.zip"}


class Cancelled(Exception):
    pass


def verify_output(out_dir: Path) -> None:
    """Yayından önce: GLB okunuyor mu, köşe sayısı meta.topology ile tutarlı mı (§18.4)."""
    import trimesh  # noqa: PLC0415 — ağır import, işçi iş parçacığında

    meta = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))
    topo = meta["topology"]
    g2t = topo["glb_to_topo"]
    mesh = trimesh.load(out_dir / "model.glb", force="mesh", process=False)
    if len(mesh.vertices) != len(g2t):
        raise RuntimeError(f"GLB köşe sayısı {len(mesh.vertices)} ≠ glb_to_topo {len(g2t)}")
    if g2t and (min(g2t) < 0 or max(g2t) >= topo["n_vertices"]):
        raise RuntimeError("glb_to_topo topoloji dışına taşıyor")
    if len(meta.get("tools") or []) == 0:
        raise RuntimeError("meta.json araç içermiyor")


@dataclass
class Job:
    id: str
    created_at: str
    options: dict
    status: str = "queued"
    stage: str | None = None
    progress: float = 0.0
    level: str | None = None
    timings: dict = field(default_factory=lambda: {f"{s}_s": None for s in STAGES} | {"total_s": None})
    warnings: list = field(default_factory=list)
    slots_used: dict = field(default_factory=dict)
    views_used: list = field(default_factory=list)
    labels: dict = field(default_factory=dict)      # p00 → istemcinin dosya adı (yalnız bellekte)
    error: dict | None = None
    cancel: threading.Event = field(default_factory=threading.Event)
    t0: float | None = None
    _stage_t: float | None = None
    finished: float | None = None                   # time.monotonic(): done/error anı (süre dolumu için)

    def public(self) -> dict:
        done = self.status == "done"
        base = f"/api/jobs/{self.id}"
        total = self.timings.get("total_s")
        if self.status == "running" and self.t0:
            total = round(time.perf_counter() - self.t0, 2)
        return {
            "job_id": self.id,
            "status": self.status,
            "stage": self.stage,
            "progress": round(self.progress, 3),
            "level": self.level,
            "timings": self.timings | {"total_s": total},
            "warnings": self.warnings,
            "slots_used": self.slots_used,
            "views_used": self.views_used,
            "result": {
                "glb_url": f"{base}/model.glb",
                "meta_url": f"{base}/meta.json",
                "report_url": f"{base}/report.json",
                "preview_glb_url": None,
            } if done else None,
            "error": self.error,
        }


Runner = Callable[..., dict]


class JobManager:
    def __init__(self, runner: Runner, data_dir: Path, max_queue: int = 3,
                 fallback: Runner | None = None, no_face_types: tuple[type[Exception], ...] = (),
                 prepare: Callable[[dict, dict], tuple[dict, list, list]] | None = None,
                 ttl_s: float | None = None, purge_on_start: bool = True):
        """fallback: runner hata verirse çalışan level 0 hattı (§13.3). no_face_types: yedek hattın
        "yüz yok" istisnaları; iş bunlarla NO_FACE koduyla biter. prepare(inputs, labels) →
        (inputs, views_used, uyarılar): hattan önce bir kez (açısız fotoğraflar → yuvalar).
        ttl_s: biten iş bu kadar saniye sonra silinir (None = süresiz). purge_on_start: data_dir'deki
        eski iş klasörleri açılışta silinir (bu süreçte hiçbir işe ait değiller)."""
        self.runner = runner
        self.ttl_s = ttl_s
        self.prepare = prepare
        self.fallback = fallback
        self.no_face_types = no_face_types
        self.uploads = data_dir / "uploads"
        self.outputs = data_dir / "outputs"
        self.uploads.mkdir(parents=True, exist_ok=True)
        self.outputs.mkdir(parents=True, exist_ok=True)
        if purge_on_start:
            for d in (self.uploads, self.outputs):
                for p in d.iterdir():
                    if p.is_dir() and p.name.startswith("j_"):     # yalnız iş klasörleri
                        shutil.rmtree(p, ignore_errors=True)
        self.jobs: dict[str, Job] = {}
        self.q: queue.Queue[str] = queue.Queue()
        self.max_queue = max_queue
        self.lock = threading.Lock()
        self.worker = threading.Thread(target=self._loop, name="job-worker", daemon=True)
        self.worker.start()

    # ------------------------------------------------------------ API tarafı
    def submit(self, files: dict[str, bytes], options: dict, labels: dict[str, str] | None = None) -> Job:
        with self.lock:
            waiting = sum(1 for j in self.jobs.values() if j.status in ("queued", "running"))
            if waiting >= self.max_queue:
                raise ApiError("BUSY", "Sırada çok iş var. Biraz sonra tekrar deneyin.")
            now = datetime.now().astimezone()
            jid = f"j_{now:%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:4]}"
            job = Job(id=jid, created_at=now.isoformat(timespec="seconds"), options=options, labels=labels or {})
            d = self.uploads / jid
            d.mkdir(parents=True)
            for slot, data in files.items():
                (d / slot).write_bytes(data)       # istemci dosya adı kullanılmaz
            self.jobs[jid] = job
        self.q.put(jid)
        return job

    def get(self, jid: str) -> Job:
        job = self.jobs.get(jid)
        if job is None:
            raise ApiError("JOB_NOT_FOUND", "Bu iş bulunamadı.")
        return job

    def output_path(self, jid: str, name: str) -> Path:
        job = self.get(jid)
        if name not in OUTPUT_FILES:
            raise ApiError("FILE_NOT_FOUND", "Böyle bir çıktı yok.")
        if job.status != "done":
            raise ApiError("JOB_NOT_READY", "Model henüz hazır değil.")
        p = self.outputs / jid / name
        if not p.exists():
            raise ApiError("FILE_NOT_FOUND", "Bu çıktı üretilmedi.")
        return p

    def output_dir(self, jid: str) -> Path:
        job = self.get(jid)
        if job.status != "done":
            raise ApiError("JOB_NOT_READY", "Model henüz hazır değil.")
        return self.outputs / jid

    def delete(self, jid: str) -> None:
        job = self.get(jid)
        job.cancel.set()
        with self.lock:
            self.jobs.pop(jid, None)
        if job.status != "running":            # çalışan işi işçi kendisi temizler
            self._purge(jid)

    # ------------------------------------------------------------ işçi
    def _purge(self, jid: str) -> None:
        for p in (self.uploads / jid, self.outputs / jid, self.outputs / f"{jid}.tmp"):
            shutil.rmtree(p, ignore_errors=True)

    def _on_stage(self, job: Job):
        def cb(stage: str, progress: float) -> None:
            if job.cancel.is_set():
                raise Cancelled()
            now = time.perf_counter()
            if stage != job.stage:
                if job.stage and job._stage_t is not None:
                    job.timings[f"{job.stage}_s"] = round(now - job._stage_t, 3)
                job.stage, job._stage_t = stage, now
            job.progress = max(job.progress, min(1.0, progress))
        return cb

    def sweep(self, now: float | None = None) -> list[str]:
        """Süresi dolan (ttl_s) biten işleri siler; silinen iş kimliklerini döndürür."""
        if self.ttl_s is None:
            return []
        now = time.monotonic() if now is None else now
        with self.lock:
            old = [j.id for j in self.jobs.values()
                   if j.status in ("done", "error") and j.finished is not None and now - j.finished > self.ttl_s]
            for jid in old:
                self.jobs.pop(jid, None)
        for jid in old:
            self._purge(jid)
        return old

    def _loop(self) -> None:
        while True:
            try:
                jid = self.q.get(timeout=60)
            except queue.Empty:
                self.sweep()
                continue
            self.sweep()
            job = self.jobs.get(jid)
            if job is None or job.cancel.is_set():
                self._purge(jid)
                continue
            self._run(job)

    def _attempt(self, runner: Runner, job: Job, inputs: dict, tmp: Path, on_stage) -> dict:
        """Bir hattı çalıştırır ve çıktısını doğrular; sorun varsa istisna fırlatır."""
        res = runner(inputs=inputs, out_dir=tmp, options=job.options, on_stage=on_stage)
        if job.cancel.is_set():
            raise Cancelled()
        if not (tmp / "model.glb").exists():
            raise RuntimeError("hat model.glb üretmedi")
        verify_output(tmp)
        return res

    def _no_face(self, exc: Exception) -> dict | None:
        """Yüz bulunamadı hatası mı? Level 0'ın NoFace'i ya da code="NO_FACE" taşıyan hat hatası (pipeline.real)."""
        if isinstance(exc, self.no_face_types):
            return {"code": "NO_FACE", "message": "Ön fotoğrafta yüz bulunamadı.", "field": "front"}
        if getattr(exc, "code", None) == "NO_FACE":
            return {"code": "NO_FACE", "message": getattr(exc, "message", None) or str(exc),
                    "field": getattr(exc, "field", None) or "front"}
        return None

    def _run(self, job: Job) -> None:
        jid = job.id
        tmp = self.outputs / f"{jid}.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        inputs = {p.name: p for p in (self.uploads / jid).iterdir()}
        job.status, job.t0 = "running", time.perf_counter()
        on_stage = self._on_stage(job)
        try:
            if self.prepare is not None:
                on_stage("quality", 0.0)
                inputs, job.views_used, pre_warn = self.prepare(inputs, job.labels)
                job.warnings += pre_warn
            try:
                res = self._attempt(self.runner, job, inputs, tmp, on_stage)
            except Cancelled:
                raise
            except Exception as exc:  # noqa: BLE001 — ana hat düştü: level 0 (§13.3 kuralı)
                if self.fallback is None or self._no_face(exc):   # yüz yoksa level 0 da bulamaz
                    raise
                shutil.rmtree(tmp, ignore_errors=True)
                tmp.mkdir(parents=True)
                res = self._attempt(self.fallback, job, inputs, tmp, on_stage)
                res["warnings"] = [{"code": "PIPELINE_FALLBACK", "severity": "warning",
                                    "message": f"Ana hat hata verdi ({type(exc).__name__}); yedek model kullanıldı."}
                                   ] + list(res.get("warnings") or [])
            final = self.outputs / jid
            shutil.rmtree(final, ignore_errors=True)
            tmp.rename(final)                       # atomik yayın
            now = time.perf_counter()
            if job.stage and job._stage_t is not None:
                job.timings[f"{job.stage}_s"] = round(now - job._stage_t, 3)
            job.timings |= {k: v for k, v in (res.get("timings") or {}).items() if k.endswith("_s")}
            job.timings["total_s"] = round(now - job.t0, 2)
            job.level = res.get("level", "refined")
            job.warnings += res.get("warnings", [])
            slots = res.get("slots_used", {s: s for s in inputs})
            job.slots_used = {k: v for k, v in slots.items() if k not in ("photos", "video")}
            if job.views_used:
                merge_pipeline_views(job.views_used, res.get("views_used"))
            job.progress, job.stage, job.status = 1.0, None, "done"
        except Cancelled:
            self._purge(jid)
            return
        except Exception as exc:  # noqa: BLE001 — iş hiçbir koşulda asılı kalmaz
            shutil.rmtree(tmp, ignore_errors=True)
            job.status = "error"
            job.timings["total_s"] = round(time.perf_counter() - job.t0, 2)
            job.error = self._no_face(exc)
            if job.error is None:
                job.error = {"code": "PIPELINE_FAILED", "message": "Model üretilemedi.", "field": None,
                             "detail": type(exc).__name__}
        finally:
            job.finished = time.monotonic()
            shutil.rmtree(self.uploads / jid, ignore_errors=True)
            if job.cancel.is_set():
                self._purge(jid)
