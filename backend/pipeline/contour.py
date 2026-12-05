"""Dinamik yüz konturu (ön fotoğraf): çene + yanak çizgisi FLAME oturtmasına katılır.

Neden: gömme (mediapipe_landmark_embedding) yalnız iç yüz noktalarını içerir (göz, kaş, burun, dudak);
çene, çene hattı ve yanak kenarı fotoğraftan kısıtlanmaz, FLAME ortalamasına çekilir. Ölçüm (5 Ara,
devset ön foto): model alt yüzü fotoğraftan elmacıkta %0-7, çene açısında %3-10, çeneye doğru %13-26
geniş ("yuvarlak / tombik" görünüm).

Yöntem: MediaPipe yüz ovalinin alt yarısı (234 → çene → 454) hedef. Her iterasyonda (gradyansız) her
hedef noktanın normal doğrultusundaki bantta, aday köşelerin (kulak, kafa derisi, boyun, göz küresi,
kulak arkası hariç) izdüşümleri arasından en dıştaki seçilir = modelin o yöndeki dış çizgisi. Kayıp
yalnız normal yönünde (nokta-doğru): kontur boyunca kayma serbest, birebir nokta eşleşmesi gerekmez.
"""

from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np

# MediaPipe FACE_OVAL alt yarısı, sırayla (kişinin solu 454 → çene 152 → kişinin sağı 234)
LOWER_OVAL = (454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
              148, 176, 149, 150, 136, 172, 58, 132, 93, 234)
NOSE_TIP = 1
FLAME_MASKS = Path(__file__).resolve().parents[1] / "models" / "flame" / "FLAME_masks.pkl"
EXCLUDE = ("left_ear", "right_ear", "scalp", "neck", "left_eyeball", "right_eyeball", "boundary")


def candidates(V_template: np.ndarray, masks_path: Path = FLAME_MASKS) -> np.ndarray | None:
    """Kontur adayı köşeler: maskeler hariç ve kulak önünde (FLAME +Z ileri). Maske yoksa None."""
    try:
        with open(masks_path, "rb") as fh:
            masks = pickle.load(fh, encoding="latin1")
    except Exception:  # noqa: BLE001 — maske dosyası isteğe bağlı; yoksa kontur terimi kapalı
        return None
    n = len(V_template)
    ex = np.zeros(n, bool)
    for k in EXCLUDE:
        idx = np.asarray(masks.get(k, []), np.int64)
        ex[idx[idx < n]] = True
    ears = np.r_[np.asarray(masks["left_ear"]), np.asarray(masks["right_ear"])]
    ok = ~ex & (V_template[:, 2] > np.median(V_template[ears, 2]))
    return np.flatnonzero(ok)


class Contour2D:
    """Bir görünümdeki (ön) hedef kontur: noktalar, dışa bakan normaller, teğetler (piksel)."""

    def __init__(self, pts478: np.ndarray, view_index: int, scale: float, band_frac: float = 0.04,
                 every: int = 5):
        P = np.asarray(pts478, np.float64)
        self.p = P[list(LOWER_OVAL)]
        tan = np.gradient(self.p, axis=0)
        tan /= np.linalg.norm(tan, axis=1, keepdims=True) + 1e-9
        nrm = np.stack([tan[:, 1], -tan[:, 0]], 1)
        flip = ((self.p - P[NOSE_TIP]) * nrm).sum(1) < 0              # normal yüz merkezinden dışarı
        nrm[flip] *= -1
        self.t, self.n = tan, nrm
        self.view = view_index
        self.scale = float(scale)
        self.band = band_frac * float(scale)
        self.every = max(int(every), 1)                               # eşleşme her `every` adımda yenilenir
        self._sel, self._it = None, 0

    def select(self, uv: np.ndarray) -> np.ndarray:
        """uv (C, 2) aday izdüşümleri → (K,) seçilen aday sırası, bantta aday yoksa −1."""
        d = uv[None, :, :] - self.p[:, None, :]                       # (K, C, 2)
        along = np.abs((d * self.t[:, None, :]).sum(-1))
        out = (d * self.n[:, None, :]).sum(-1)
        out = np.where(along < self.band, out, -np.inf)
        sel = np.argmax(out, 1)
        sel[~np.isfinite(out[np.arange(len(sel)), sel])] = -1
        return sel

    def loss(self, V, cand_t, rvec, tvec, f, cx, cy):
        """V (V, 3) torch → Huber(nokta-doğru uzaklığı / yüz ölçeği) ortalaması (torch skaler)."""
        import torch

        from .fit import _project

        if self._sel is None or self._it % self.every == 0:          # eşleşme: gradyansız, seyrek
            with torch.no_grad():
                self._sel = self.select(_project(V[cand_t], rvec, tvec, f, cx, cy).cpu().numpy())
        self._it += 1
        sel = self._sel
        k = np.flatnonzero(sel >= 0)
        if len(k) == 0:
            return V.sum() * 0.0
        q = _project(V[cand_t[torch.as_tensor(sel[k], device=V.device)]], rvec, tvec, f, cx, cy)
        p = torch.as_tensor(self.p[k], dtype=q.dtype, device=q.device)
        nn = torch.as_tensor(self.n[k], dtype=q.dtype, device=q.device)
        r = ((q - p) * nn).sum(-1) / self.scale
        return torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="mean")

    def widths_px(self, uv_cand: np.ndarray) -> np.ndarray:
        """Teşhis: her hedef için seçilen model noktasının normal yönündeki sapması (px, + = model dışarıda)."""
        sel = self.select(uv_cand)
        out = np.full(len(sel), np.nan)
        k = sel >= 0
        out[k] = ((uv_cand[sel[k]] - self.p[k]) * self.n[k]).sum(-1)
        return out
