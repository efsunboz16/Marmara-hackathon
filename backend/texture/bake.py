"""Doku pişirme v1: fit edilmiş FLAME ağı + giriş fotoğrafları → UV atlası + doku görüntüsü.

Sözleşme (pipeline/real.py çağırır):
    bake_texture(V_mm, faces, images, res) -> {"uv", "glb_to_topo", "glb_faces", "image"}
    V_mm   (V, 3) kafa çerçevesinde mm (yalnız köşe sayısı/topoloji için)
    faces  (F, 3) topo üçgenleri
    images {slot: (RGB uint8, f35)}: fit'te kullanılan (küçültülmüş) görüntüler
    res    pipeline.fit.FitResult: vertices (V, 3) model birimi; rvecs/tvecs/focal_px görünüm başına,
           görünüm sırası = FIT_SLOTS içinden images'ta olanlar (pipeline/real.py ile aynı kural)

Adımlar: xatlas UV (topoloji başına bir kez) → her texel için 3B nokta + normal → her görünüme izdüşüm,
ressam algoritmasıyla görünürlük, açı ağırlığı → pozlama eşitleme → ağırlıklı ortalama → görünmeyen
yerler itme-çekme (pull-push) dolgusu → JPEG (GLB içinde JPEG kalır, boyut küçük).
"""

from __future__ import annotations

import io
import threading

import numpy as np

FIT_SLOTS = ("front", "right45", "left45")
TEX_SIZE = 2048
PADDING = 4
COS_MIN = 0.15          # bundan dik açıyla görülen yüzey o görünümden boyanmaz
COS_POW = 4.0           # ağırlık = cos^p: karşıdan görülen görünüm baskın
DEPTH_TOL = 0.004       # görünürlük toleransı, model biriminde (FLAME: m → 4 mm)
VIS_SCALE = 0.5         # görünürlük haritası çözünürlüğü (görüntüye göre)

_lock = threading.Lock()
_atlas_cache: dict = {}


# ---------------------------------------------------------------- UV atlası
def uv_atlas(V: np.ndarray, F: np.ndarray, size: int = TEX_SIZE):
    """→ (glb_to_topo, glb_faces, uv). Topoloji aynı kaldıkça önbellekten (ilk çağrı ~1-3 sn)."""
    import xatlas

    key = (len(V), len(F), int(np.asarray(F, np.int64).sum()), size)
    with _lock:
        if key not in _atlas_cache:
            atlas = xatlas.Atlas()
            atlas.add_mesh(np.ascontiguousarray(V, np.float32), np.ascontiguousarray(F, np.uint32))
            pack = xatlas.PackOptions()
            pack.resolution = size
            pack.padding = PADDING
            pack.bilinear = True
            atlas.generate(pack_options=pack)
            vmap, idx, uv = atlas[0] if hasattr(atlas, "__getitem__") else atlas.get_mesh(0)
            _atlas_cache[key] = (np.asarray(vmap, np.int64), np.asarray(idx, np.int64).reshape(-1, 3),
                                 np.asarray(uv, np.float64))
        return _atlas_cache[key]


def _vertex_normals(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])     # alan ağırlıklı
    n = np.zeros_like(V)
    for k in range(3):
        np.add.at(n, F[:, k], fn)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


# ---------------------------------------------------------------- texel → yüzey noktası
def _texel_samples(uv: np.ndarray, gf: np.ndarray, size: int):
    """UV uzayında üçgen kimliği rasterı → dolu texellerin (satır, sütun, üçgen, barisentrik)."""
    import cv2

    px = np.stack([uv[:, 0] * size - 0.5, (1.0 - uv[:, 1]) * size - 0.5], 1)   # trimesh: v yukarı
    tri_id = np.full((size, size), -1, np.int32)
    pts = np.round(px[gf] * 4).astype(np.int32)                                # 2 bit alt-piksel
    for i in range(len(gf)):
        cv2.fillPoly(tri_id, [pts[i]], int(i), lineType=cv2.LINE_8, shift=2)
    rr, cc = np.nonzero(tri_id >= 0)
    t = tri_id[rr, cc]
    a, b, c = px[gf[t, 0]], px[gf[t, 1]], px[gf[t, 2]]
    p = np.stack([cc, rr], 1).astype(np.float64)
    v0, v1, v2 = b - a, c - a, p - a
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    den[np.abs(den) < 1e-12] = 1e-12
    w1 = (d11 * d20 - d01 * d21) / den
    w2 = (d00 * d21 - d01 * d20) / den
    bary = np.clip(np.stack([1 - w1 - w2, w1, w2], 1), 0, 1)
    bary /= bary.sum(1, keepdims=True)
    return rr, cc, t, bary


def _rodrigues(r: np.ndarray) -> np.ndarray:
    import cv2

    return cv2.Rodrigues(np.asarray(r, np.float64).reshape(3, 1))[0]


def _visible(Xc: np.ndarray, F: np.ndarray, uvp: np.ndarray, W: int, H: int,
             q_uv: np.ndarray, q_z: np.ndarray, q_tri: np.ndarray) -> np.ndarray:
    """Ressam algoritması (uzaktan yakına) ile üçgen kimliği haritası; texel, o pikseldeki üçgenle
    aynı derinlikteyse (tolerans içinde) görünür."""
    import cv2

    s = VIS_SCALE
    w, h = max(int(W * s), 1), max(int(H * s), 1)
    zf = Xc[F, 2].mean(1)
    front = np.einsum("ij,ij->i", np.cross(Xc[F[:, 1]] - Xc[F[:, 0]], Xc[F[:, 2]] - Xc[F[:, 0]]),
                      Xc[F].mean(1)) < 0                                    # kameraya bakan üçgen
    order = np.argsort(-zf)
    order = order[front[order]]
    idmap = np.full((h, w), -1, np.int32)
    pts = np.round(uvp[F] * s * 4).astype(np.int32)
    for i in order:
        cv2.fillPoly(idmap, [pts[i]], int(i), lineType=cv2.LINE_8, shift=2)
    x = np.clip((q_uv[:, 0] * s).astype(np.int64), 0, w - 1)
    y = np.clip((q_uv[:, 1] * s).astype(np.int64), 0, h - 1)
    hit = idmap[y, x]
    ok = hit >= 0
    vis = np.zeros(len(q_z), bool)
    vis[ok] = (hit[ok] == q_tri[ok]) | (np.abs(zf[hit[ok]] - q_z[ok]) < DEPTH_TOL)
    return vis


def _bilinear(img: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    H, W = img.shape[:2]
    x = np.clip(x, 0, W - 1.001)
    y = np.clip(y, 0, H - 1.001)
    x0, y0 = x.astype(np.int64), y.astype(np.int64)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    im = img.astype(np.float32)
    return ((im[y0, x0] * (1 - fx) + im[y0, x0 + 1] * fx) * (1 - fy)
            + (im[y0 + 1, x0] * (1 - fx) + im[y0 + 1, x0 + 1] * fx) * fy)


def _pull_push(img: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Boş pikselleri (mask=0) çevredeki dolu piksellerin yumuşak uzantısıyla doldurur."""
    import cv2

    levels = []
    c, m = img.astype(np.float32) * mask[..., None], mask.astype(np.float32)
    while min(m.shape) > 4:
        levels.append((c, m))
        c = cv2.resize(c, (c.shape[1] // 2, c.shape[0] // 2), interpolation=cv2.INTER_AREA)
        m = cv2.resize(m, (m.shape[1] // 2, m.shape[0] // 2), interpolation=cv2.INTER_AREA)
    filled = c / np.maximum(m, 1e-6)[..., None]
    for c, m in reversed(levels):
        up = cv2.resize(filled, (c.shape[1], c.shape[0]), interpolation=cv2.INTER_LINEAR)
        own = c / np.maximum(m, 1e-6)[..., None]
        a = np.clip(m, 0, 1)[..., None]
        filled = own * a + up * (1 - a)
    return filled


# ---------------------------------------------------------------- ana fonksiyon
def bake_texture(V_mm: np.ndarray, faces: np.ndarray, images: dict, res, size: int = TEX_SIZE,
                 stats: dict | None = None) -> dict:
    from PIL import Image

    F = np.asarray(faces, np.int64)
    g2t, gf, uv = uv_atlas(V_mm, F, size)
    gfaces_topo = g2t[gf]                                   # glb üçgenleri topo indisleriyle
    rr, cc, t, bary = _texel_samples(uv, gf, size)

    P = np.asarray(res.vertices, np.float64)
    N = _vertex_normals(P, F)
    tri = gfaces_topo[t]                                    # (n, 3) topo indisleri
    X = (P[tri] * bary[:, :, None]).sum(1)
    Nx = (N[tri] * bary[:, :, None]).sum(1)
    Nx /= np.linalg.norm(Nx, axis=1, keepdims=True) + 1e-12
    # texelin topo üçgeni (görünürlük için): glb üçgeni t → topo F'deki aynı üçgen
    topo_tri = t                                            # xatlas üçgen sırasını korur

    names = [s for s in FIT_SLOTS if s in images]
    n_cam = min(len(names), len(res.rvecs))
    cols, ws = [], []
    for i in range(n_cam):
        img = images[names[i]][0]
        H, W = img.shape[:2]
        R = _rodrigues(res.rvecs[i])
        Pc = P @ R.T + np.asarray(res.tvecs[i], np.float64)
        f = float(res.focal_px[i])
        uvp = np.stack([f * Pc[:, 0] / Pc[:, 2] + W / 2, f * Pc[:, 1] / Pc[:, 2] + H / 2], 1)
        Xc = X @ R.T + np.asarray(res.tvecs[i], np.float64)
        q = np.stack([f * Xc[:, 0] / Xc[:, 2] + W / 2, f * Xc[:, 1] / Xc[:, 2] + H / 2], 1)
        cos = -np.einsum("ij,ij->i", Nx @ R.T, Xc / np.linalg.norm(Xc, axis=1, keepdims=True))
        inside = (q[:, 0] >= 1) & (q[:, 0] < W - 2) & (q[:, 1] >= 1) & (q[:, 1] < H - 2)
        cand = inside & (cos > COS_MIN)
        vis = np.zeros(len(X), bool)
        vis[cand] = _visible(Pc, F, uvp, W, H, q[cand], Xc[cand, 2], topo_tri[cand])
        w = np.where(vis, np.clip(cos, 0, 1) ** COS_POW, 0.0)
        c = np.zeros((len(X), 3), np.float32)
        c[vis] = _bilinear(img, q[vis, 0], q[vis, 1])
        cols.append(c)
        ws.append(w)

    # pozlama eşitleme: her görünümü ön görünüme, ortak görülen texellerde kanal başına kazançla
    if n_cam > 1 and names[0] == "front":
        for i in range(1, n_cam):
            both = (ws[0] > 0.05) & (ws[i] > 0.05)
            if both.sum() > 500:
                gain = np.median(cols[0][both], 0) / np.maximum(np.median(cols[i][both], 0), 1.0)
                cols[i] *= np.clip(gain, 0.7, 1.4).astype(np.float32)

    Wsum = np.sum(ws, 0)
    seen = Wsum > 1e-4
    color = np.zeros((len(X), 3), np.float32)
    for c, w in zip(cols, ws):
        color += c * w[:, None]
    color[seen] /= Wsum[seen, None]

    tex = np.zeros((size, size, 3), np.float32)
    mask = np.zeros((size, size), np.float32)
    tex[rr[seen], cc[seen]] = color[seen]
    mask[rr[seen], cc[seen]] = 1.0
    tex = _pull_push(tex, mask)
    img8 = np.clip(tex, 0, 255).astype(np.uint8)

    buf = io.BytesIO()
    Image.fromarray(img8).save(buf, "JPEG", quality=90)
    buf.seek(0)
    image = Image.open(buf)                                 # biçim JPEG kalır → GLB içinde JPEG

    if stats is not None:
        stats.update(views=names[:n_cam], texels=int(len(X)), seen_pct=round(100 * float(seen.mean()), 1),
                     per_view_pct={names[i]: round(100 * float((ws[i] > 0).mean()), 1) for i in range(n_cam)},
                     _cols=cols, _ws=ws, _X=X)
    return {"uv": uv, "glb_to_topo": g2t, "glb_faces": gf, "image": image}
