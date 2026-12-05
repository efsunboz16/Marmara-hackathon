"""Bütün görünümlerin silueti şekil fit'inde (görev 4, jüri güncellemesi). Sahip: Efsun.

Nokta fit'i (+ profil hizalaması) yalnız yüzü sınırlar; kafatasının üstü ve arkası FLAME önselinden gelir. Her
fotoğrafın kişi maskesi iki kural verir:

  (1) İÇERİDE: modelin dış kenarı (kafa, boyun) hiçbir görünümde maskenin dışına taşamaz. Saç ve kıyafet yalnız
      ekler; kafatası sığmalı. Arka/üst fotoğraflar şekle böyle katkı verir (görsel kabuk).
  (2) KENARDA: yüzün dış kenarındaki köşeler (yanak, çene, burun-dudak profili; alın hariç: kâkül) maskenin kenarına
      oturur.

Kenar köşeleri (rim) model pozla değiştikçe RIM_EVERY iterasyonda bir yeniden bulunur (düşük çözünürlüklü
rasterleştirmenin dış konturu). Kayıp: nokta izdüşümü (fit ile aynı) + w_in·(1) + w_edge·(2) + zayıf düzenleme.
Kabul testi: nokta hatası ×max_lmk_worsen'den fazla kötüleşmez ve siluet kenar hatası düşer; yoksa giriş fit'i aynen
döner. Saklı görünümde genelleme `python -m pipeline.heldout_views` ile ölçülür.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

W_IN = 1.0
W_EDGE = 0.5
EDGE_TRUST = 0.03                         # kenar kuralı: maske kenarına < bu × baş boyu (px) olan yüz köşeleri
RIM_EVERY = 25
LOW = 2
MASK_T = 0.5


@dataclass
class SilCam:
    """Maskesi olan bir kamera. lmk: landmark görünümü sırası (kamerası nokta fit'iyle ortak) ya da None."""
    name: str
    conf: np.ndarray
    rvec: np.ndarray
    tvec: np.ndarray
    focal: float
    lmk: int | None = None


@dataclass
class SilFitResult:
    fit: object                       # FitResult
    cams: list                        # güncellenmiş SilCam'ler (aynı sıra)
    edge_px: dict                     # görünüm → (önce, sonra) yüz kenarı → maske kenarı ort. px
    out_px: dict                      # görünüm → (önce, sonra) maske dışına taşma ort. px
    accepted: bool
    reason: str
    info: dict = field(default_factory=dict)


def _regions(n: int):
    """→ (rim adayları, kenar köşeleri) bool. Göz küreleri ve boyun kesiği hariç; kenar = yüz − alın."""
    from .silpose import _masks

    m = _masks()
    cand = np.ones(n, bool)
    for k in ("left_eyeball", "right_eyeball", "boundary"):
        cand[np.asarray(m[k])] = False
    edge = np.zeros(n, bool)
    edge[np.asarray(m["face"])] = True
    for k in ("forehead", "left_eyeball", "right_eyeball", "left_ear", "right_ear"):
        edge[np.asarray(m[k])] = False
    return cand, edge


class _Mask:
    def __init__(self, conf: np.ndarray, device):
        import cv2
        import torch

        from .profile import largest_component

        m = largest_component(conf > MASK_T).astype(np.uint8)
        self.H, self.W = m.shape
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        img = np.full(m.shape, 255, np.uint8)
        cv2.polylines(img, [max(cs, key=len)], True, 0, 1)
        edge = cv2.distanceTransform(img, cv2.DIST_L2, 5).astype(np.float32)
        out = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5).astype(np.float32)   # maske dışında maskeye uzaklık
        self.edge = torch.tensor(edge, device=device)[None, None]
        self.out = torch.tensor(out, device=device)[None, None]


def _sample(img_t, uv, W, H):
    import torch

    g = torch.stack([2 * uv[:, 0] / (W - 1) - 1, 2 * uv[:, 1] / (H - 1) - 1], -1)[None, None]
    return torch.nn.functional.grid_sample(img_t, g, mode="bilinear", padding_mode="border", align_corners=True)[0, 0, 0]


def _rim(V: np.ndarray, F: np.ndarray, Fr: np.ndarray, R: np.ndarray, t: np.ndarray, f: float, W: int, H: int,
         cand: np.ndarray) -> np.ndarray:
    """Modelin bu kameradaki dış kenarındaki köşeler."""
    import cv2

    from .silpose import _raster

    X = V @ R.T + t
    z = np.maximum(X[:, 2], 1e-6)
    uv = np.stack([f * X[:, 0] / z + W / 2, f * X[:, 1] / z + H / 2], -1)
    low = _raster(uv[Fr] / LOW, H // LOW, W // LOW)
    cs, _ = cv2.findContours(low, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return np.zeros(0, np.int64)
    img = np.full(low.shape, 255, np.uint8)
    cv2.polylines(img, [max(cs, key=len)], True, 0, 1)
    dt = cv2.distanceTransform(img, cv2.DIST_L2, 3)
    q = np.clip(np.round(uv / LOW).astype(np.int64), 0, [low.shape[1] - 1, low.shape[0] - 1])
    return np.flatnonzero(cand & (dt[q[:, 1], q[:, 0]] <= 1.0))


def refine_with_silhouettes(model_fn, faces, emb, views, nose_mask: np.ndarray, res, cams: list[SilCam],
                            n_shape: int, n_expr: int = 0, use_jaw: bool = False, iters: int = 150,
                            nose_weight: float = 3.0, reg_beta: float = 1e-5, reg_psi: float = 1e-5,
                            device: str = "cpu", max_lmk_worsen: float = 1.15, profiles=(), chain=None,
                            w_chain: float = 1.0, max_chain_worsen: float = 1.10, contour=None,
                            contour_cand=None, w_contour: float = 0.5) -> SilFitResult:
    """profiles: [(kamera adı, ProfileView)] → fit_profiles'taki profil zinciri kaybı da korunur (yoksa yüz şekli
    değişirken burun profili kayıyordu: 0,25 → 0,59 mm). contour: ön görünüm çene konturu (pipeline.contour)."""
    import torch

    from .fit import FitResult, _project, _rodrigues

    tt = lambda x: torch.tensor(np.asarray(x), dtype=torch.float32, device=device)  # noqa: E731
    F_np = faces.cpu().numpy() if hasattr(faces, "cpu") else np.asarray(faces)
    F_np = np.asarray(F_np, np.int64)
    beta = tt(res.beta[None, :n_shape]).requires_grad_(True)
    psi = tt(res.psi[None, :max(n_expr, 0)]).requires_grad_(True)
    jaw = tt(res.jaw[None]).requires_grad_(True)
    rvec, tvec = tt(res.rvecs).requires_grad_(True), tt(res.tvecs).requires_grad_(True)
    focal = tt(res.focal_px)
    extra = [c for c in cams if c.lmk is None]
    xr = tt(np.array([np.asarray(c.rvec, np.float64).ravel() for c in extra]).reshape(-1, 3)).requires_grad_(True)
    xt = tt(np.array([np.asarray(c.tvec, np.float64).ravel() for c in extra]).reshape(-1, 3)).requires_grad_(True)
    xi = {id(c): k for k, c in enumerate(extra)}

    def verts():
        return model_fn(beta, psi if n_expr else None, jaw if use_jaw else None)

    def cam_rt(c):
        if c.lmk is not None:
            return rvec[c.lmk], tvec[c.lmk], focal[c.lmk]
        k = xi[id(c)]
        return xr[k], xt[k], torch.as_tensor(float(c.focal), device=device)

    masks = [_Mask(c.conf, device) for c in cams]
    with torch.no_grad():
        V0 = verts()[0].cpu().numpy().astype(np.float64)
    cand, edge = _regions(len(V0))
    Fr = F_np[cand[F_np].all(1)]
    edge_t = torch.tensor(edge, device=device)

    obs = [tt(v.pts2d) for v in views]
    wb = [tt(v.weights) for v in views]
    nose_t = torch.tensor(nose_mask, device=device)
    scl = [float(np.linalg.norm(np.ptp(v.pts2d[v.weights > 0], axis=0))) or 1.0 for v in views]

    def lmk_loss(P):
        tot = 0.0
        for i, v in enumerate(views):
            uv = _project(P, rvec[i], tvec[i], focal[i], v.width / 2, v.height / 2)
            w = wb[i] * torch.where(nose_t, torch.as_tensor(nose_weight, device=device), torch.ones((), device=device))
            r = torch.linalg.norm(uv - obs[i], dim=-1) / scl[i]
            hub = torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="none")
            tot = tot + (w * hub).sum() / w.sum().clamp(min=1e-6)
        return tot / max(len(views), 1)

    def lmk_err():
        with torch.no_grad():
            P = emb.points(verts(), faces)[0]
            out = {}
            for i, v in enumerate(views):
                uv = _project(P, rvec[i], tvec[i], focal[i], v.width / 2, v.height / 2)
                d = torch.linalg.norm(uv - obs[i], dim=-1).cpu().numpy()
                out[v.name] = float(d[v.weights > 0].mean())
            return out

    rims = [None] * len(cams)
    # profil zinciri (fit_profiles ile aynı kayıp)
    sils = []
    if chain is not None and profiles:
        from .profile import _Sil, chain_weights

        chain_t = torch.as_tensor(chain, device=device)
        prn = V0[chain[np.argmax(V0[chain, 2])]]
        byname = {c.name: c for c in cams}
        sils = [(byname[nm], _Sil(pv, device, chain_weights(V0[chain], prn)), pv) for nm, pv in profiles
                if nm in byname]

    def chain_uv(V, c, pv):
        r, t_, f = cam_rt(c)
        return _project(V[chain_t], r, t_, f, pv.width / 2, pv.height / 2)

    def set_bands():
        with torch.no_grad():
            V = verts()[0]
            for c, sl, pv in sils:
                uv = chain_uv(V, c, pv).cpu().numpy()
                sl.set_band(uv[:, 1].min(), uv[:, 1].max())

    def chain_err():
        with torch.no_grad():
            V = verts()[0]
            return {c.name: sl.err_px(chain_uv(V, c, pv).cpu().numpy()) for c, sl, pv in sils}

    use_c = contour is not None and contour_cand is not None and len(contour_cand) > 0
    cand_t = torch.as_tensor(contour_cand, device=device) if use_c else None

    def update_rims():
        with torch.no_grad():
            Vn = verts()[0].cpu().numpy().astype(np.float64)
            for k, c in enumerate(cams):
                r, t_, f = cam_rt(c)
                R = _rodrigues(r).cpu().numpy().astype(np.float64)
                rims[k] = torch.as_tensor(_rim(Vn, F_np, Fr, R, t_.cpu().numpy().astype(np.float64), float(f),
                                               masks[k].W, masks[k].H, cand), device=device)

    hub = lambda r: torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="none")  # noqa: E731

    def sil_terms(V, per_view=False):
        tot_in, tot_edge, rep = 0.0, 0.0, {}
        for k, c in enumerate(cams):
            idx = rims[k]
            if idx is None or len(idx) == 0:
                continue
            r, t_, f = cam_rt(c)
            mk = masks[k]
            uv = _project(V[idx], r, t_, f, mk.W / 2, mk.H / 2)
            X = V[idx] @ _rodrigues(r).T + t_
            h_px = (f * 0.22 / X[:, 2].mean().clamp(min=1e-3)).detach()
            dout = _sample(mk.out, uv, mk.W, mk.H)
            dedge = _sample(mk.edge, uv, mk.W, mk.H)
            # kenar kuralı yalnız maske kenarına zaten yakın yüz köşelerinde: derindekiler (üstten bakışta yüzün
            # arkasında gövde, 45°'nin yakın yanında saç/kulak) gerçek siluet kenarı değil
            e = edge_t[idx] & (dedge.detach() < EDGE_TRUST * h_px)
            li = hub(dout / h_px).mean()
            le = hub(dedge[e] / h_px).mean() if e.any() else torch.zeros((), device=device)
            tot_in = tot_in + li
            tot_edge = tot_edge + le
            if per_view:
                rep[c.name] = (float(dedge[e].mean()) if e.any() else None, float(dout.mean()))
        nv = max(len(cams), 1)
        return (tot_in / nv, tot_edge / nv, rep) if per_view else (tot_in / nv, tot_edge / nv)

    update_rims()
    set_bands()
    ch_before = chain_err()
    lm_before = lmk_err()
    with torch.no_grad():
        _, _, rep_before = sil_terms(verts()[0], per_view=True)

    opt = torch.optim.Adam([
        {"params": [beta], "lr": 2e-2}, {"params": [psi], "lr": 2e-2}, {"params": [jaw], "lr": 1e-3},
        {"params": [rvec, xr], "lr": 1e-3}, {"params": [tvec, xt], "lr": 5e-4}])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=iters, eta_min=0.0)
    for it in range(iters):
        if it and it % RIM_EVERY == 0:
            update_rims()
            set_bands()
        opt.zero_grad()
        V = verts()[0]
        li, le = sil_terms(V)
        loss = lmk_loss(emb.points(V[None], faces)[0]) + W_IN * li + W_EDGE * le
        if sils:
            loss = loss + w_chain * sum(sl.loss(chain_uv(V, c, pv)) for c, sl, pv in sils) / len(sils)
        if use_c:
            i_, v_ = contour.view, views[contour.view]
            loss = loss + w_contour * contour.loss(V, cand_t, rvec[i_], tvec[i_], focal[i_], v_.width / 2, v_.height / 2)
        loss = loss + reg_beta * (beta ** 2).mean() + (reg_psi * (psi ** 2).mean() if n_expr else 0.0)
        loss.backward()
        opt.step()
        sched.step()

    update_rims()
    set_bands()
    ch_after = chain_err()
    lm_after = lmk_err()
    with torch.no_grad():
        V = verts()[0]
        _, _, rep_after = sil_terms(V, per_view=True)
        Vn = V.cpu().numpy()
    edge_px = {k: (rep_before.get(k, (None, None))[0], rep_after.get(k, (None, None))[0]) for k in rep_after}
    out_px = {k: (rep_before.get(k, (None, None))[1], rep_after.get(k, (None, None))[1]) for k in rep_after}
    worse = max(lm_after[n_] / max(lm_before[n_], 1e-6) for n_ in lm_before) if lm_before else 1.0
    eb = [a for a, b in edge_px.values() if a is not None and b is not None]
    ea = [b for a, b in edge_px.values() if a is not None and b is not None]
    accepted, reason = True, "ok"
    if worse > max_lmk_worsen:
        accepted, reason = False, f"nokta hatası ×{worse:.2f} kötüleşti"
    elif eb and np.mean(ea) >= np.mean(eb):
        accepted, reason = False, "siluet kenar hatası düşmedi"
    elif ch_before and max(ch_after[k] / max(ch_before[k], 1e-6) for k in ch_before) > max_chain_worsen:
        accepted, reason = False, "profil zinciri hatası kötüleşti"
    new_cams = []
    for c in cams:
        if c.lmk is None:
            k = xi[id(c)]
            new_cams.append(SilCam(c.name, c.conf, xr[k].detach().cpu().numpy(), xt[k].detach().cpu().numpy(),
                                   c.focal, None))
        else:
            new_cams.append(SilCam(c.name, c.conf, rvec[c.lmk].detach().cpu().numpy(),
                                   tvec[c.lmk].detach().cpu().numpy(), float(focal[c.lmk]), c.lmk))
    fit = FitResult(beta=beta.detach().cpu().numpy()[0], psi=psi.detach().cpu().numpy()[0],
                    jaw=jaw.detach().cpu().numpy()[0], rvecs=rvec.detach().cpu().numpy(),
                    tvecs=tvec.detach().cpu().numpy(), focal_px=res.focal_px, vertices=Vn, err_px=lm_after,
                    err_px_nose=res.err_px_nose, history=res.history)
    info = {"lmk_worsen": round(float(worse), 3),
            "chain_px": {k: [round(ch_before[k], 2), round(ch_after[k], 2)] for k in ch_before},
            "edge_px": [round(float(np.mean(eb)), 2) if eb else None, round(float(np.mean(ea)), 2) if ea else None],
            "out_px": [round(float(np.mean([a for a, _ in out_px.values()])), 2),
                       round(float(np.mean([b for _, b in out_px.values()])), 2)] if out_px else None}
    return SilFitResult(fit if accepted else res, new_cams if accepted else cams, edge_px, out_px, accepted, reason,
                        info)
