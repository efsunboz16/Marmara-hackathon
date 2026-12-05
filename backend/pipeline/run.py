"""run_pipeline: fotoğraflar → model.glb + meta.json + report.json. Sahip: Efsun (AI).

Sözleşme (ARCHITECTURE §13.3) sabittir; içi adım adım gerçek hatla dolacak.
PIPELINE_MODE=mock (varsayılan) iken shared/mock dosyalarını aşama aşama "üretir";
böylece backend ve frontend gerçek model hazır olmadan uçtan uca çalışır.

CLI (API'siz deneme):
    python -m pipeline.run --front a.jpg --right45 b.jpg --left45 c.jpg --out out/
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import time
from pathlib import Path
from typing import Callable

MOCK_DIR = Path(__file__).resolve().parents[2] / "shared" / "mock"
STAGES = ["quality", "video", "david", "fit", "profile", "nose_refine", "scale", "texture", "export"]


def run_pipeline(
    inputs: dict[str, Path],
    out_dir: Path,
    options: dict | None = None,
    on_stage: Callable[[str, float], None] = lambda s, p: None,
    david: Callable | None = None,
    bake_texture: Callable | None = None,
) -> dict:
    """Dönüş: {"level", "glb", "meta", "report", "timings", "warnings", "slots_used"}.

    Kural: istisna fırlatırsa jobs.py level 0'ı çalıştırır. Aşama aralarında on_stage çağrılır;
    iptal edilen işte on_stage istisna fırlatır, yakalanmamalı.
    """
    options = options or {}
    mode = options.get("mode") or os.getenv("PIPELINE_MODE", "mock")
    if mode == "mock":
        return _run_mock(inputs, Path(out_dir), options, on_stage)
    from .real import run_real

    return run_real(inputs, Path(out_dir), options, on_stage, david=david, bake_texture=bake_texture)


def _run_mock(inputs, out_dir: Path, options: dict, on_stage) -> dict:
    delay = float(os.getenv("MOCK_STAGE_DELAY", "0.3"))
    timings = {}
    for i, stage in enumerate(STAGES):
        on_stage(stage, i / len(STAGES))
        t = time.perf_counter()
        if stage != "video" or "video" in inputs:
            time.sleep(delay)
        timings[f"{stage}_s"] = round(time.perf_counter() - t, 3)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(MOCK_DIR / "mock_head.glb", out_dir / "model.glb")
    shutil.copyfile(MOCK_DIR / "mock_report.json", out_dir / "report.json")
    meta = json.loads((MOCK_DIR / "mock_meta.json").read_text(encoding="utf-8"))
    meta["job_id"] = out_dir.name.removesuffix(".tmp")
    meta["timings"] = {"total_s": round(sum(timings.values()), 2)}
    (out_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    on_stage("export", 1.0)
    return {
        "level": "refined",
        "glb": out_dir / "model.glb",
        "meta": out_dir / "meta.json",
        "report": out_dir / "report.json",
        "timings": timings,
        "warnings": [{"code": "MOCK", "severity": "info",
                      "message": "Örnek model gösteriliyor (gerçek hat henüz bağlı değil)."}],
        "slots_used": {s: s for s in inputs},
    }


def _cli() -> None:
    import sys

    sys.stdout.reconfigure(encoding="utf-8")  # Windows konsolu (cp1252) Türkçe karakterde düşmesin
    ap = argparse.ArgumentParser(description="run_pipeline'ı API'siz çalıştırır.")
    for s in ("front", "right45", "left45"):
        ap.add_argument(f"--{s}", required=True, type=Path)
    for s in ("right90", "left90", "video"):
        ap.add_argument(f"--{s}", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--mode", default=None, help="mock | real")
    a = ap.parse_args()
    inputs = {k: v for k, v in vars(a).items() if k not in ("out", "mode") and v is not None}
    res = run_pipeline(inputs, a.out, {"mode": a.mode}, lambda s, p: print(f"[{p:4.0%}] {s}"))
    print(json.dumps({k: str(v) if isinstance(v, Path) else v for k, v in res.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    _cli()
