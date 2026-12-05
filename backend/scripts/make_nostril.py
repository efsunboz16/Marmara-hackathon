"""Burun deliği içi köşe ağırlığı (FLAME topolojisi) → backend/texture/nostril_flame.npz.

Neden: doku pişirmede görünürlük toleransı (DEPTH_TOL 4 mm) burun deliği içini kanat kenarı ve kolumelladan
ayıramıyor; ön fotoğraf deliğin içine önündeki teni basıyor. Alttan görünümde (bottom, −65°) delikler açık
ten rengi görünüyordu. Delik içi köşeler geometriden bulunur: köşenin normal yarımküresindeki yönlerden ne kadarı
açık (ambient occlusion). FLAME şablonunda bir kez hesaplanır; köşe sırası herkes için aynı (3 kişide
şablonla açıklık korelasyonu 0,99, eşik 0,2'de Jaccard 0,94-0,97).

Çalıştır (backend klasöründe): .venv\\Scripts\\python.exe scripts\\make_nostril.py [models klasörü]
"""
import sys
from pathlib import Path

import cv2
import numpy as np

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from pipeline.flame import load_flame_dict  # noqa: E402
from texture import bake as B  # noqa: E402

OPEN_FULL = 0.10   # açıklık bunun altındaysa ağırlık 1 (deliğin dibi)
OPEN_NONE = 0.45   # bunun üstündeyse 0 (dış yüzey, kanat kenarı)


def _dirs(k: int) -> np.ndarray:
    i = np.arange(k) + 0.5
    phi = np.arccos(1 - 2 * i / k)
    th = np.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.sin(phi) * np.sin(th), np.cos(phi)], 1)


def openness(V: np.ndarray, F: np.ndarray, sel: np.ndarray, k: int = 240, px_mm: float = 0.25,
             tol_mm: float = 2.0) -> np.ndarray:
    """Dik izdüşümlü z-buffer ile k yönden bakılır; köşe, 3x3 komşuluğundaki en öndeki yüzeyden tol_mm'den
    fazla gerideyse o yönden kapalı. Sonuç: cos ağırlıklı açık pay (0 = tamamen kapalı, 1 = açık)."""
    N = B._vertex_normals(V, F)
    near = np.linalg.norm(V[F].mean(1) - V[sel].mean(0), axis=1) < 45
    Fn = F[near]
    acc = np.zeros(len(sel))
    wsum = np.zeros(len(sel))
    for dv in _dirs(k):
        a = np.cross(dv, [0, 1, 0] if abs(dv[1]) < 0.9 else [1, 0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(dv, a)
        P2 = np.stack([V @ a, V @ b], 1)
        z = V @ dv
        lo = P2[Fn].reshape(-1, 2).min(0) - 2
        uv = (P2 - lo) / px_mm
        wh = (uv[Fn].reshape(-1, 2).max(0) + 3).astype(int)
        zb = np.full((wh[1], wh[0]), -1e9, np.float32)
        zf = z[Fn].mean(1)
        for i in np.argsort(zf):
            cv2.fillPoly(zb, [np.round(uv[Fn[i]] * 4).astype(np.int32)], float(zf[i]), shift=2)
        x = np.clip(uv[sel, 0].astype(int), 0, wh[0] - 1)
        y = np.clip(uv[sel, 1].astype(int), 0, wh[1] - 1)
        top = np.max(np.stack([zb[np.clip(y + dy, 0, wh[1] - 1), np.clip(x + dx, 0, wh[0] - 1)]
                               for dy in (-1, 0, 1) for dx in (-1, 0, 1)]), 0)
        cw = np.clip(N[sel] @ dv, 0, None)
        acc += cw * (z[sel] >= top - tol_mm)
        wsum += cw
    return acc / np.maximum(wsum, 1e-9)


def main() -> None:
    models = Path(sys.argv[1]) if len(sys.argv) > 1 else BACKEND / "models"   # başka kopyanın models klasörü
    B.FLAME_MASKS = models / "flame" / "FLAME_masks.pkl"
    d = load_flame_dict(models / "flame" / "flame2023_Open.pkl")
    V = np.asarray(d["v_template"], np.float64) * 1000.0
    F = np.asarray(d["f"], np.int64)
    sel = np.asarray(B._flame_masks()["nose"], np.int64)
    o = openness(V, F, sel)
    w = np.clip((OPEN_NONE - o) / (OPEN_NONE - OPEN_FULL), 0, 1)
    keep = w > 0
    out = BACKEND / "texture" / "nostril_flame.npz"
    np.savez_compressed(out, idx=sel[keep].astype(np.int32), w=w[keep].astype(np.float32), n=np.int32(len(V)))
    print(f"{out.name}: {int(keep.sum())} köşe (w=1: {int((w >= 1).sum())})")


if __name__ == "__main__":
    main()
