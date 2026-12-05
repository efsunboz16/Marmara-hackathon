"""Aşama 6: metrik ölçek (iris) + kafa çerçevesi (Frankfort) (ARCHITECTURE §5.3, §8.2, §8.11). Sahip: Efsun.

Kafa çerçevesi: +X kişinin solu, +Y yukarı, +Z ileri; Frankfort düzlemi XZ'ye paralel;
orta sagital düzlem X=0; orijin iki tragion'un orta noktası.
"""

from __future__ import annotations

import numpy as np

IRIS_MM = 11.7


def iris_scale(iris_px: float, eye_depth_m: float, focal_px: float) -> tuple[float, float]:
    """Gözlenen iris çapından ölçek çarpanı. → (s, model_iris_mm). s ile çarpılan model metrik olur."""
    model_iris_mm = iris_px * eye_depth_m / focal_px * 1000.0
    return IRIS_MM / model_iris_mm, model_iris_mm


def head_frame(tragion_l, tragion_r, orbitale_l, orbitale_r, forward_hint=(0, 0, 1)):
    """→ (R, o): kafa çerçevesine geçiş x_head = R (x − o). Girdi model koordinatı (herhangi birim)."""
    tl, tr = np.asarray(tragion_l, float), np.asarray(tragion_r, float)
    ol, or_ = np.asarray(orbitale_l, float), np.asarray(orbitale_r, float)
    o = (tl + tr) / 2
    x = tl - tr                                   # sağdan sola → +X kişinin solu
    x /= np.linalg.norm(x)
    fwd = (ol + or_) / 2 - o                      # tragion'dan orbitale'ye: Frankfort düzleminde ileri
    fwd -= x * np.dot(fwd, x)
    z = fwd / np.linalg.norm(fwd)
    if np.dot(z, forward_hint) < 0:
        z = -z
    y = np.cross(z, x)                            # sağ el: x × y = z  ⇔  y = z × x
    R = np.stack([x, y, z])
    return R, o


def apply_frame(V: np.ndarray, R: np.ndarray, o: np.ndarray, s: float = 1.0) -> np.ndarray:
    return (s * (V - o)) @ R.T


def symmetrize_midplane(V: np.ndarray, mirror: list[int] | np.ndarray) -> float:
    """Orta sagital düzlemi X=0'a oturtan küçük X kayması (ayna çiftlerinin ortalaması)."""
    m = np.asarray(mirror)
    return float(np.mean((V[:, 0] + V[m, 0]) / 2))

