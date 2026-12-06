"""Saç kabuğu: FLAME kafatası saç hacmi taşımaz (herkes kel görünüyordu). Sahip: Efsun (geometri; doku Muharrem).

Her giriş fotoğrafında kişi maskesi (MediaPipe selfie segmenter: saç dahil) var. Kafa derisinin o kamerada siluete
yakın köşelerinden (yüzey normali bakış yönüne dik) maskede normal yönünde ilerlenir; maskenin bittiği yer saçın dış
çizgisidir. Bu kalınlıklar (mm) köşe başına toplanır (medyan), sonra kafa derisi üzerinde düzgün bir alana yayılır:
saç dışı köşeler (yüz, alın, kulak, boyun) 0'da sabit, yani yüz ve burun hiç oynamaz; saç çizgisinde kalınlık 0'a iner.

    D = hair_shell(V_mm, faces, views)   → (V, 3) mm, kafa çerçevesinde; saç yoksa None
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

FLAME_MASKS = Path(__file__).resolve().parents[1] / "models" / "flame" / "FLAME_masks.pkl"
HAIR_MAX_MM = 45.0      # bundan kalın saç kabuğu yok (topuz/kabarık saç da makul kalsın)
MIN_HAIR_MM = 3.0       # gözlenen kalınlık medyanı bundan azsa kabuk yok (kel / çok kısa saç)
SIL_COS = 0.35          # |normal · bakış| bundan küçükse köşe o kamerada siluette sayılır
NAPE_MM = 10.0          # saç kulak memesinin bu kadar altına iner
DOWN_NY = -0.35         # normali bundan aşağı bakan köşe ölçülmez (boyun/omuz maskesine yürür)
SMOOTH = 0.5            # gözlem uyumu ↔ düzgünlük (Laplacian ağırlığı). 2,0 iken iki dolgu üst üste tepedeki
                        # kalınlığı ~%40 eziyordu: önde kabarık saç 35-45 mm görülüp 18-24 mm kalıyor, yandan kafa
                        # tepede arkaya yatmış görünüyordu (Muharrem 9 foto, yan görünüm tepe hatası 13,2 → 7,4 mm)
SMOOTH_REFILL = 0.25    # görsel kabuk kesiminden sonraki ikinci dolgu (yalnız kesik kenarları yumuşatır)
MASK_T = 0.5            # kişi olasılığı eşiği
HULL_VOTES = 2          # bir nokta ancak bu kadar kamerada maske dışındaysa kesilir (≥ 3 kamera varken)
HULL_TOL_MM = 2.0       # görsel kabuk toleransı (fit hatası, maske kenarı)


@dataclass
class HairView:
    name: str
    mask: np.ndarray        # (H, W) kişi olasılığı
    R: np.ndarray           # kafa çerçevesi → kamera (OpenCV)
    t: np.ndarray           # mm
    f: float
    cx: float
    cy: float
    info: dict = field(default_factory=dict)


def _masks() -> dict:
    import pickle

    with open(FLAME_MASKS, "rb") as fh:
        return pickle.load(fh, encoding="latin1")


def hair_region(V_mm: np.ndarray, masks: dict | None = None) -> np.ndarray:
    """Saç taşıyabilecek köşeler: FLAME kafa derisi, kulak memesinin NAPE_MM altına kadar; kulak hariç."""
    m = masks or _masks()
    ears = np.r_[np.asarray(m["left_ear"]), np.asarray(m["right_ear"])]
    sel = np.zeros(len(V_mm), bool)
    sel[np.asarray(m["scalp"])] = True
    sel[ears] = False
    sel &= V_mm[:, 1] > V_mm[ears, 1].min() - NAPE_MM
    return sel


def vertex_normals(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    n = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3):
        np.add.at(n, F[:, k], fn)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    if np.sum((n * (V - V.mean(0))).sum(1)) < 0:                # dışa baksın
        n = -n
    return n


def _observe(V: np.ndarray, N: np.ndarray, sel: np.ndarray, v: HairView) -> tuple[np.ndarray, np.ndarray]:
    """Bir kamerada siluetteki saç köşeleri için normal boyunca saç kalınlığı (mm). → (köşe, mm)."""
    H, W = v.mask.shape
    Xc = V @ v.R.T + v.t
    Nc = N @ v.R.T
    z = Xc[:, 2]
    cosv = np.abs((Nc * Xc).sum(1)) / np.linalg.norm(Xc, axis=1)
    d2 = Nc[:, :2]
    nxy = np.linalg.norm(d2, axis=1)
    cand = np.flatnonzero(sel & (z > 1) & (cosv < SIL_COS) & (nxy > 0.5) & (N[:, 1] > DOWN_NY))
    if len(cand) == 0:
        return cand, np.zeros(0)
    u = v.f * Xc[cand, 0] / z[cand] + v.cx
    w = v.f * Xc[cand, 1] / z[cand] + v.cy
    dirs = d2[cand] / nxy[cand, None]
    px_per_mm = v.f / z[cand]
    K = int(np.ceil(HAIR_MAX_MM * px_per_mm.max())) + 2
    k = np.arange(K, dtype=np.float64)
    su = np.rint(u[:, None] + dirs[:, :1] * k).astype(np.int64)
    sv = np.rint(w[:, None] + dirs[:, 1:] * k).astype(np.int64)
    inimg = (su >= 0) & (su < W) & (sv >= 0) & (sv < H)
    inside = np.zeros(su.shape, bool)
    inside[inimg] = v.mask[sv[inimg], su[inimg]] > MASK_T
    ok = inside[:, 0] & inimg.all(1)                             # köşe maskenin içinde ve ışın görüntüde
    first_out = np.where(inside.all(1), K, np.argmin(inside, axis=1))
    mm = first_out / px_per_mm / nxy[cand]
    ok &= first_out < K                                          # maske HAIR_MAX'ta bitmiyorsa (omuz/arka plan) güvenme
    return cand[ok], mm[ok]


def _fill(F: np.ndarray, n: int, sel: np.ndarray, idx: np.ndarray, obs: np.ndarray,
          smooth: float = SMOOTH) -> np.ndarray:
    """min Σ (x_i − o_i)² + smooth Σ_kenar (x_a − x_b)²; saç dışı köşeler 0'da sabit."""
    import scipy.sparse as sp
    from scipy.sparse.linalg import spsolve

    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    A = sp.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    Lap = sp.diags(np.asarray(A.sum(1)).ravel()) - A
    h = np.flatnonzero(sel)
    c = np.zeros(n)
    b = np.zeros(n)
    c[idx] = 1.0
    b[idx] = obs
    M = (smooth * Lap[h][:, h] + sp.diags(c[h])).tocsc()         # saç dışı x = 0 → sağ tarafa katkı yok
    x = np.zeros(n)
    x[h] = spsolve(M, b[h])
    return np.clip(x, 0.0, HAIR_MAX_MM)


def _hull_limit(V: np.ndarray, N: np.ndarray, sel: np.ndarray, x: np.ndarray, views: list[HairView]) -> np.ndarray:
    """Görsel kabuk: saç her kameranın kişi maskesinin içinde olmalı. Her köşe için normal boyunca, bütün
    kameralarda maskede kalan en büyük kalınlık (0'dan kesintisiz). Arkaya dökülen uzun saç ya da omuz bir
    görünümde maskeyi uzatsa da öteki görünüm onu keser."""
    h = np.flatnonzero(sel & (x > 0))
    lim = x.copy()
    if len(h) == 0:
        return lim
    a = np.arange(0.0, HAIR_MAX_MM + 1.0, 1.0)
    bad = np.zeros((len(h), len(a)), np.int32)                     # kaç kamerada maskenin dışında
    for v in views:
        H, W = v.mask.shape
        P = V[h, None, :] + a[None, :, None] * N[h, None, :]
        Xc = P @ v.R.T + v.t
        z = Xc[..., 2]
        u = np.rint(v.f * Xc[..., 0] / np.maximum(z, 1) + v.cx).astype(np.int64)
        w = np.rint(v.f * Xc[..., 1] / np.maximum(z, 1) + v.cy).astype(np.int64)
        inimg = (z > 1) & (u >= 0) & (u < W) & (w >= 0) & (w < H)
        inside = np.ones(u.shape, bool)                           # görüntü dışı: bu kamera karar vermez
        inside[inimg] = v.mask[w[inimg], u[inimg]] > MASK_T
        bad += ~inside
    # Oylama: kamerası birkaç derece kaymış tek bir görünüm saçı kesmesin (10 fotoğrafta saç 13 → 5 mm'ye
    # iniyordu, saklı arka görünüm IoU'su düşüyordu). 3'ten az kamerada tek oy yeter (eski davranış).
    need = HULL_VOTES if len(views) >= 3 else 1
    ok = bad < need
    first_bad = np.where(ok.all(1), len(a), np.argmin(ok, axis=1))
    lim[h] = np.minimum(x[h], np.maximum(a[np.maximum(first_bad - 1, 0)] * (first_bad > 0), 0.0) + HULL_TOL_MM)
    return lim


def hair_shell(V_mm: np.ndarray, faces: np.ndarray, views: list[HairView]):
    """→ (D (V, 3) mm ya da None, bilgi). D yalnız saç bölgesinde sıfırdan farklı, normal yönünde."""
    F = np.asarray(faces, np.int64)
    masks = _masks()
    sel = hair_region(V_mm, masks)
    N = vertex_normals(V_mm, F)
    per: dict[int, list[float]] = {}
    for v in views:
        idx, mm = _observe(V_mm, N, sel, v)
        v.info = {"view": v.name, "n": int(len(idx)), "median_mm": round(float(np.median(mm)), 1) if len(mm) else None}
        for i, a in zip(idx.tolist(), mm.tolist()):
            per.setdefault(i, []).append(a)
    info = {"views": [v.info for v in views], "observed": len(per)}
    if len(per) < 20:
        return None, {**info, "applied": False, "reason": "siluette yeterli saç köşesi yok"}
    idx = np.fromiter(per.keys(), np.int64)
    obs = np.array([np.median(per[i]) for i in idx.tolist()])
    med = float(np.median(obs))
    info["observed_median_mm"] = round(med, 1)
    if med < MIN_HAIR_MM:
        return None, {**info, "applied": False, "reason": "saç ince/kısa"}
    x = _fill(F, len(V_mm), sel, idx, np.minimum(obs, HAIR_MAX_MM))
    lim = _hull_limit(V_mm, N, sel, x, views)                   # her kamerada maskenin içinde kal
    h = np.flatnonzero(sel)
    x = np.minimum(_fill(F, len(V_mm), sel, h, lim[h], SMOOTH_REFILL), lim)   # kesik kenarı yumuşat, sınırı aşma
    info.update(applied=True, max_mm=round(float(x.max()), 1), mean_mm=round(float(x[sel].mean()), 1))
    return x[:, None] * N, info
