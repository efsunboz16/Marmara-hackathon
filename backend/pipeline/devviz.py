"""Geliştirme görselleştirmesi: çıktı modelini giriş fotoğraflarının üstüne izdüşürür. Sahip: Efsun.
Çıktılar kişisel veridir: repo DIŞINDAKİ klasöre yazılır.

    python -m pipeline.devviz --out <çıktı klasörü> --front a.jpg --right45 b.jpg --left45 c.jpg
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .landmarks import load_image


def overlay(out_dir: Path, photos: dict[str, Path]) -> list[Path]:
    import cv2
    import trimesh

    meta = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))
    mesh = trimesh.load(out_dir / "model.glb", force="mesh", process=False)
    g2t = np.array(meta["topology"]["glb_to_topo"])
    V = np.zeros((meta["topology"]["n_vertices"], 3))
    V[g2t] = np.asarray(mesh.vertices) * 1000.0
    F = g2t[np.asarray(mesh.faces)]
    nose_ids = {v for t in meta["tools"] for v in t["vertices"]}
    written = []
    for cam in meta["input_cameras"]:
        if cam["slot"] not in photos:
            continue
        img, _ = load_image(photos[cam["slot"]])
        img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        R, t = np.array(cam["R"]), np.array(cam["t"])
        X = V @ R.T + t
        uv = np.stack([cam["fx"] * X[:, 0] / X[:, 2] + cam["cx"], cam["fy"] * X[:, 1] / X[:, 2] + cam["cy"]], -1)
        # Kameraya bakan yüzler (arka yüz çizilmez)
        n = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
        front = (n * X[F].mean(1)).sum(1) < 0
        lay = img.copy()
        for f in F[front]:
            pts = uv[f].astype(np.int32)
            col = (0, 0, 255) if f[0] in nose_ids else (255, 200, 0)
            cv2.polylines(lay, [pts], True, col, 1, cv2.LINE_AA)
        img = cv2.addWeighted(lay, 0.55, img, 0.45, 0)
        for name, lm in meta["landmarks"].items():
            p = uv[lm["v"]].astype(int)
            cv2.circle(img, tuple(p), 4, (0, 255, 0), -1)
        path = out_dir / f"overlay_{cam['slot']}.jpg"
        cv2.imwrite(str(path), img)
        written.append(path)
    return written


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    for s in ("front", "right45", "left45"):
        ap.add_argument(f"--{s}", type=Path)
    a = ap.parse_args()
    photos = {k: v for k, v in vars(a).items() if k != "out" and v}
    for p in overlay(a.out, photos):
        print(p)


if __name__ == "__main__":
    main()
