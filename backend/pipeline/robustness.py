"""Sağlamlık testi (görev 10: Ramazan, Efsun destek). Rastgele açı alt kümeleri ve bozulmuş fotoğraflar API'den.

Her senaryo gerçek API yolundan geçer (FastAPI TestClient → POST /api/jobs → açı bulma → gerçek hat → gerekirse
level 0). Ölçülen: iş çöküyor mu (asılı kalma ya da beklenmeyen hata), hangi level'a düşüyor, uyarılar, süre.
Beklenen hata: yüz bulunan fotoğraf yoksa NO_FACE (çökme sayılmaz).

    python -m pipeline.robustness --photos <klasör> --out <repo DIŞI klasör> [--random 20] [--seed 0]

Senaryolar: sabit (önsüz, yalnız arka + yan, 2 fotoğraf, tek ön, ters çevrilmiş, 90° yatık, bulanık, karanlık,
aynalanmış, yalnız yüzsüz) + --random kadar rastgele alt küme (1-8 fotoğraf). Bozulmuş kopyalar --out altına yazılır.
Sonuç: <out>/robustness.json ve <out>/robustness.md (tablo, ramazan.md'ye yapıştırılabilir).
Fotoğraflar ve çıktılar yüz verisidir: --out repo dışında olmalı.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

POLL_S = 0.5
TIMEOUT_S = 900.0


def _variant(src: Path, out: Path, kind: str) -> Path:
    import cv2

    img = cv2.imread(str(src))
    if kind == "flip180":
        img = cv2.rotate(img, cv2.ROTATE_180)
    elif kind == "rot90":
        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    elif kind == "blur":
        img = cv2.GaussianBlur(img, (0, 0), 6.0)
    elif kind == "dark":
        img = (img * 0.3).astype(img.dtype)
    elif kind == "mirror":
        img = cv2.flip(img, 1)
    p = out / "variants" / f"{src.stem}_{kind}.jpg"
    p.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(p), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return p


def _find(photos: list[Path], *keys: str) -> list[Path]:
    """Dosya adında anahtar geçenler (değerlendirme için; hat adları kullanmaz)."""
    return [p for p in photos if any(k in p.stem.lower() for k in keys)]


def scenarios(photos: list[Path], out: Path, n_random: int, seed: int) -> list[tuple[str, list[Path]]]:
    front = _find(photos, "_on", "front")
    side = _find(photos, "45", "30", "20", "15")
    prof = _find(photos, "90")
    back = _find(photos, "arka", "back")
    top = _find(photos, "ust", "top", "alt", "bottom")
    noface = back                                 # üst/alt fotoğraflarda çoğunlukla yüz bulunur
    sc = []
    f0 = front[:1] or photos[:1]
    if len(photos) > 2:
        sc.append(("önsüz", [p for p in photos if p not in front]))
    if back and (side or prof):
        sc.append(("yalnız arka + yan", back + (prof or side)[:2]))
    if len(side) >= 2:
        sc.append(("2 fotoğraf (iki yan)", side[:2]))
    sc.append(("tek ön", f0))
    sc.append(("ters çevrilmiş ön + yanlar", [_variant(f0[0], out, "flip180")] + side[:2]))
    sc.append(("90° yatık ön + yanlar", [_variant(f0[0], out, "rot90")] + side[:2]))
    sc.append(("bulanık hepsi", [_variant(p, out, "blur") for p in (f0 + side[:2] + prof[:2])]))
    sc.append(("karanlık hepsi", [_variant(p, out, "dark") for p in (f0 + side[:2] + prof[:2])]))
    sc.append(("aynalanmış hepsi", [_variant(p, out, "mirror") for p in (f0 + side[:2] + prof[:2])]))
    if noface:
        sc.append(("yalnız yüzsüz (beklenen NO_FACE)", noface))
    sc.append(("hepsi", list(photos)))
    rng = random.Random(seed)
    for i in range(n_random):
        k = rng.randint(1, min(8, len(photos)))
        sc.append((f"rastgele {i + 1:02d}", sorted(rng.sample(photos, k))))
    return sc


def run_one(client, files: list[Path]) -> dict:
    t0 = time.perf_counter()
    up = [("photos", (p.name, p.read_bytes(), "image/jpeg")) for p in files]
    r = client.post("/api/jobs", files=up)
    if r.status_code != 202:
        body = r.json()
        return {"status": "rejected", "http": r.status_code, "error": (body.get("error") or {}).get("code"),
                "time_s": round(time.perf_counter() - t0, 1)}
    jid = r.json()["job_id"]
    st = {}
    while time.perf_counter() - t0 < TIMEOUT_S:
        st = client.get(f"/api/jobs/{jid}").json()
        if st["status"] in ("done", "error"):
            break
        time.sleep(POLL_S)
    else:
        return {"status": "timeout", "time_s": round(time.perf_counter() - t0, 1)}
    out = {"status": st["status"], "level": st.get("level"), "time_s": round(time.perf_counter() - t0, 1),
           "warnings": sorted({w["code"] for w in st.get("warnings") or []}),
           "error": (st.get("error") or {}).get("code"),
           "views": [f"{v.get('view') or v.get('name')}:{v.get('kind')}{'' if v.get('used', True) else '(✗)'}"
                     for v in st.get("views_used") or []]}
    client.delete(f"/api/jobs/{jid}")                 # yüz verisi: iş bitince sil
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--photos", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--random", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only", default=None, help="yalnız adında bu metinlerden biri geçen senaryolar (virgüllü)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    repo = Path(__file__).resolve().parents[2]
    if a.out.resolve().is_relative_to(repo):
        raise SystemExit("--out repo dışında olmalı (yüz verisi)")
    a.out.mkdir(parents=True, exist_ok=True)
    os.environ["PIPELINE_MODE"] = "real"
    os.environ["DATA_DIR"] = str(a.out / "data")
    from fastapi.testclient import TestClient

    import main as api

    photos = sorted(p for p in a.photos.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    rows = []
    with TestClient(api.app) as client:
        for name, files in scenarios(photos, a.out, a.random, a.seed):
            if a.only and not any(o in name for o in a.only.split(",")):
                continue
            r = {"scenario": name, "files": [p.name for p in files], **run_one(client, files)}
            expected_noface = "yüzsüz" in name
            r["crash"] = r["status"] in ("timeout",) or (r["status"] in ("error", "rejected")
                                                          and not (r.get("error") == "NO_FACE"))
            if expected_noface and r.get("error") != "NO_FACE":
                r["crash"] = r["status"] != "done"
            rows.append(r)
            print(json.dumps(r, ensure_ascii=False), flush=True)
    (a.out / "robustness.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["| senaryo | foto | durum | level | süre (sn) | uyarılar / hata |", "|---|---|---|---|---|---|"]
    for r in rows:
        note = r.get("error") or ", ".join(r.get("warnings") or []) or "—"
        lines.append(f"| {r['scenario']} | {len(r['files'])} | {'ÇÖKTÜ' if r['crash'] else r['status']} | "
                     f"{r.get('level') or '—'} | {r.get('time_s')} | {note} |")
    n_crash = sum(r["crash"] for r in rows)
    lines.append(f"\n{len(rows)} senaryo, {n_crash} çökme.")
    (a.out / "robustness.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
