"""Aşama 5: burun inceltme (ARCHITECTURE §5.3 aşama 5, §8.1). Sahip: Efsun.

FLAME'in şekil uzayı burnu ancak ortalamaya yakın biçimlerde temsil eder. Burada FLAME fit'inin (profil
hizalaması dahil) üstüne, yalnız burun bölgesinde köşe başına serbest 3B ofset δ (mm) eklenir:

    V = V_fit + w ⊙ δ        w: burun noktalarından jeodezik Wendland ağırlığı (kenarda 0)

Kameralar ve FLAME parametreleri sabittir; yalnız δ optimize edilir. Kayıplar:
  (a) profil siluet kaybı (fit_profiles ile aynı; yalnız burun köşeleri oynar)
  (d) nokta izdüşüm hatası (burun noktaları ×3)
  (e) Laplacian düzgünlük (ofset alanı), (f) zayıf ayna simetrisi, büyüklük cezası
  (g) ters üçgen cezası (yüz normali eski normale göre dönerse)
(b) 45° kontur ve (c) DAViD normal kaybı DAViD gelince eklenecek.

Kabul testi (her işte): ters üçgen yok; nokta hatası ×max_lmk_worsen'den fazla kötüleşmiyor; profillerin burun
penceresindeki siluet hatası artmıyor; en büyük kayma ≤ max_disp_mm. real.py ayrıca 12 aracın uç değerlerinde
ters üçgen olmadığını denetler (lam_lap 0,5'te 2 kişide 1-2 ters üçgen vardı; 5,0'da 0). Saklı profilde genelleme ayrıca
`python -m pipeline.heldout` ile ölçülür (K4 kararı: 4 kişiden ≥ 3'ünde iyileşme yoksa bayrak kapalı).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NOSE_SOURCES = ("nasion", "rhinion", "supratip", "pronasale", "columella", "subnasale",
                "alar_lateral_l", "alar_lateral_r")


@dataclass
class NoseRefineResult:
    vertices: np.ndarray        # (V, 3) m, kabul edilmediyse girdi köşeleri
    accepted: bool
    reason: str
    region_size: int
    max_disp_mm: float
    lmk_err_px: dict            # görünüm → (önce, sonra) ortalama px
    nose_err_mm: dict           # profil → (önce, sonra) burun penceresi siluet hatası, mm
    flipped: int


def nose_region(P_mm: np.ndarray, faces: np.ndarray, L: dict, radius_mm: float = 7.5):
    """Burun noktalarından jeodezik uzaklık < radius_mm olan köşeler ve Wendland ağırlıkları (çekirdekte ~1).
    7,5 mm: saklı profil testiyle doğrulanan bölge (edge_graph 2× hatası düzelmeden önce "15 mm" yazıyordu)."""
    from .tools import edge_graph, geodesic, wendland

    src = [L[k] for k in NOSE_SOURCES if k in L]
    d = geodesic(edge_graph(P_mm, faces), src, limit=radius_mm)
    idx = np.flatnonzero(np.isfinite(d) & (d < radius_mm))
    return idx, wendland(d[idx] / radius_mm)


def nose_window(V: np.ndarray, chain: np.ndarray, L: dict) -> np.ndarray:
    """Profil zincirinde nasion ile subnasale arası (burun penceresi) köşelerin zincir içindeki sırası."""
    y = V[chain, 1]
    return np.flatnonzero((y <= V[L["nasion"], 1] + 1e-4) & (y >= V[L["subnasale"], 1] - 1e-4))


def refine_nose(V0: np.ndarray, faces: np.ndarray, emb, views, nose_mask: np.ndarray, res, prof, pvs,
                chain: np.ndarray, L: dict, mirror, iters: int = 200, radius_mm: float = 7.5,
                w_sil: float = 1.0, nose_weight: float = 3.0, lam_lap: float = 5.0, lam_sym: float = 0.05,
                lam_mag: float = 0.01, lam_flip: float = 10.0, lr_mm: float = 0.05, device: str = "cpu",
                max_lmk_worsen: float = 1.10, max_disp_mm: float = 4.0) -> NoseRefineResult:
    """V0: fit köşeleri (m, FLAME çerçevesi). res: FitResult (görünüm kameraları). prof: ProfileResult ya da None
    (profil kameraları). pvs: ProfileView listesi (prof.cams ile aynı sıra)."""
    import torch
    from scipy.sparse import coo_matrix

    from .fit import _project, _rodrigues
    from .profile import _Sil, chain_weights
    from .tools import count_flipped

    tt = lambda x, dt=torch.float32: torch.tensor(np.asarray(x), dtype=dt, device=device)  # noqa: E731
    F = np.asarray(faces)
    idx, w = nose_region(V0 * 1000.0, F, L, radius_mm)
    n = len(V0)
    V0_t = tt(V0)
    F_t = torch.as_tensor(F, device=device, dtype=torch.long)
    idx_t = torch.as_tensor(idx, device=device)
    w_t = tt(w)[:, None]
    delta = torch.zeros((len(idx), 3), device=device, requires_grad=True)       # mm

    def verts():
        D = torch.zeros((n, 3), device=device).index_put((idx_t,), w_t * delta)
        return V0_t + D / 1000.0, D

    # Laplacian (düzgün ağırlık), ayna eşleme, bölgeye değen yüzler
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    A.data[:] = 1.0
    A = A.multiply(1.0 / np.maximum(A.sum(1), 1)).tocoo()
    A_t = torch.sparse_coo_tensor(np.vstack([A.row, A.col]), A.data.astype(np.float32), (n, n), device=device)
    in_reg = np.zeros(n, bool)
    in_reg[idx] = True
    ring = np.flatnonzero(in_reg | (np.asarray(A.tocsr()[:, idx].sum(1)).ravel() > 0))
    ring_t = torch.as_tensor(ring, device=device)
    face_sel = np.flatnonzero(in_reg[F].any(1))
    Fr = F_t[torch.as_tensor(face_sel, device=device)]
    m = np.asarray(mirror) if mirror is not None else None
    m_idx = torch.as_tensor(m[idx], device=device) if m is not None else None
    S = tt([-1.0, 1.0, 1.0])

    def normals(V):
        a, b, c = V[Fr[:, 0]], V[Fr[:, 1]], V[Fr[:, 2]]
        return torch.linalg.cross(b - a, c - a)

    n0 = normals(V0_t).detach()

    # Nokta kaybı (kameralar sabit)
    rvec, tvec, focal = tt(res.rvecs), tt(res.tvecs), tt(res.focal_px)
    obs = [tt(v.pts2d) for v in views]
    wb = [tt(v.weights) for v in views]
    nose_t = torch.tensor(nose_mask, device=device)
    scl = [float(np.linalg.norm(np.ptp(v.pts2d[v.weights > 0], axis=0))) or 1.0 for v in views]

    def lmk_loss(V):
        P = emb.points(V[None], F_t)[0]
        tot = 0.0
        for i, v in enumerate(views):
            uv = _project(P, rvec[i], tvec[i], focal[i], v.width / 2, v.height / 2)
            wt = wb[i] * torch.where(nose_t, torch.as_tensor(nose_weight, device=device), torch.ones((), device=device))
            r = torch.linalg.norm(uv - obs[i], dim=-1) / scl[i]
            hub = torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="none")
            tot = tot + (wt * hub).sum() / wt.sum().clamp(min=1e-6)
        return tot / len(views)

    def lmk_err(V):
        with torch.no_grad():
            P = emb.points(V[None], F_t)[0]
            out = {}
            for i, v in enumerate(views):
                uv = _project(P, rvec[i], tvec[i], focal[i], v.width / 2, v.height / 2)
                d = torch.linalg.norm(uv - obs[i], dim=-1).cpu().numpy()
                out[v.name] = float(d[v.weights > 0].mean())
            return out

    # Profil siluetleri
    chain_t = torch.as_tensor(chain, device=device)
    win = nose_window(V0, chain, L)
    prn = V0[L["pronasale"]]
    sils, pcam = [], []
    if prof is not None:
        for c, pv in zip(prof.cams, pvs):
            s = _Sil(pv, device, chain_weights(V0[chain], prn))
            r_, t_ = tt(c["rvec"]), tt(c["tvec"])
            uv = _project(V0_t[chain_t], r_, t_, float(c["focal_px"]), pv.width / 2, pv.height / 2).cpu().numpy()
            s.set_band(uv[:, 1].min(), uv[:, 1].max())
            sils.append(s)
            pcam.append((r_, t_, float(c["focal_px"]), pv))

    def sil_uv(V, k):
        r_, t_, f, pv = pcam[k]
        return _project(V[chain_t], r_, t_, f, pv.width / 2, pv.height / 2)

    def nose_err_mm(V):
        out = {}
        with torch.no_grad():
            for k, s in enumerate(sils):
                r_, t_, f, pv = pcam[k]
                uv = sil_uv(V, k).cpu().numpy()
                z = float((V[chain_t].cpu().numpy() @ _rodrigues(r_).cpu().numpy().T + t_.cpu().numpy())[win, 2].mean())
                out[pv.name] = s.err_px(uv[win]) * z / f * 1000.0
        return out

    lm0, ne0 = lmk_err(V0_t), nose_err_mm(V0_t)
    with torch.no_grad():
        L0 = float(lmk_loss(V0_t))
        S0 = [float(s.loss(sil_uv(V0_t, k))) for k, s in enumerate(sils)]

    opt = torch.optim.Adam([delta], lr=lr_mm)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=iters, eta_min=0.0)
    for _ in range(iters):
        opt.zero_grad()
        V, D = verts()
        loss = lmk_loss(V) / max(L0, 1e-9)
        if sils:
            loss = loss + w_sil * sum(s.loss(sil_uv(V, k)) / max(S0[k], 1e-9) for k, s in enumerate(sils)) / len(sils)
        lap = (D - torch.sparse.mm(A_t, D))[ring_t]
        loss = loss + lam_lap * (lap ** 2).sum(1).mean()
        if m_idx is not None:
            loss = loss + lam_sym * ((D[idx_t] - D[m_idx] * S) ** 2).sum(1).mean()
        loss = loss + lam_mag * (delta ** 2).sum(1).mean()
        cos = torch.nn.functional.cosine_similarity(normals(V), n0, dim=1)
        loss = loss + lam_flip * torch.relu(0.3 - cos).mean()
        loss.backward()
        opt.step()
        sched.step()

    with torch.no_grad():
        V, D = verts()
        lm1, ne1 = lmk_err(V), nose_err_mm(V)
        V1 = V.cpu().numpy().astype(V0.dtype)
        dmax = float(torch.linalg.norm(D, dim=1).max())
    flipped = count_flipped(F, V0, V1)
    worse = max(lm1[k] / max(lm0[k], 1e-6) for k in lm0)
    accepted, reason = True, "ok"
    if flipped:
        accepted, reason = False, f"{flipped} ters üçgen"
    elif worse > max_lmk_worsen:
        accepted, reason = False, f"nokta hatası ×{worse:.2f} kötüleşti"
    elif ne0 and sum(ne1.values()) > sum(ne0.values()):
        accepted, reason = False, "burun siluet hatası düşmedi"
    elif dmax > max_disp_mm:
        accepted, reason = False, f"kayma {dmax:.1f} mm"
    return NoseRefineResult(V1 if accepted else V0, accepted, reason, len(idx), round(dmax, 2),
                            {k: (round(lm0[k], 2), round(lm1[k], 2)) for k in lm0},
                            {k: (round(ne0[k], 2), round(ne1[k], 2)) for k in ne0}, flipped)
