"""Doku pişirme v2: fit edilmiş FLAME ağı + giriş fotoğrafları → UV atlası + doku görüntüsü.

Sözleşme (pipeline/real.py çağırır):
    bake_texture(V_mm, faces, images, res, paths=None) -> {"uv", "glb_to_topo", "glb_faces", "image"}
    V_mm   (V, 3) kafa çerçevesinde mm (+X kişinin solu, +Y yukarı, +Z ileri)
    faces  (F, 3) topo üçgenleri
    images {slot: (RGB uint8, f35)}: fit'te kullanılan (küçültülmüş) görüntüler
    res    pipeline.fit.FitResult: vertices (V, 3) model birimi; rvecs/tvecs/focal_px görünüm başına,
           görünüm sırası = FIT_SLOTS içinden images'ta olanlar (pipeline/real.py ile aynı kural)
    paths  {slot: dosya yolu} (main.py verir): renk tam çözünürlükten örneklenir
    profile_cams  isteğe bağlı, pipeline.profile.ProfileResult.cams (±90°: name, rvec, tvec, focal_px,
           width, height; res ile aynı model çerçevesi). Görüntüleri paths'ten okunur.

UV: yüz bölgesi tek parça (Tutte gömmesi, elips sınır; dikiş saç çizgisi/çene altında), kalan kafa
xatlas. Pişirme: texel → 3B nokta + normal → her görünüme izdüşüm, ressam algoritmasıyla görünürlük,
kişi maskesi (arka plan rengi alınmaz), açı ağırlığı → pozlama eşitleme → ağırlıklı ortalama →
görünmeyen / yalnız yatık görülen yerler ağ üzerinde harmonik dolgu (UV parçalarından bağımsız,
dikişsiz) → atlas boşlukları itme-çekme → JPEG (GLB içinde JPEG kalır).
"""

from __future__ import annotations

import io
import threading
from pathlib import Path

import numpy as np

FIT_SLOTS = ("front", "right45", "left45")
TEX_SIZE = 3072
PADDING = 4
FACE_U = 0.62           # atlasın sol FACE_U genişliği yüz parçası, sağı kalan kafa
COS_MIN = 0.15          # bundan dik açıyla görülen yüzey o görünümden boyanmaz
COS_POW = 3.0           # ağırlık = cos^p
FRONT_BOOST = 1.5       # ön fotoğraf yüzde baskın (göz altı/yanak geçişleri yumuşar)
DEPTH_TOL = 0.004       # görünürlük toleransı, model biriminde (FLAME: m → 4 mm)
VIS_SCALE = 0.5         # görünürlük haritası çözünürlüğü (küçük görüntüye göre)
PROFILE_WEIGHT = 0.5    # ±90° görünümler: kulak/kafa yanı için; yüzde ön ve 45° baskın kalsın
EXTRA_BACK_BOOST = 2.0  # ek görünümler (±90° ve pNN: arka, arka çapraz, üst; GOREVLER §9 görev 6) kulak hizasının
                        # arkasında bu kat: arka fotoğraf varsa kafa arkası tahmin/dolgu değil fotoğraf olur.
                        # Yüz ve yanak etkilenmez; ek görünüm yoksa (eski 3-5 yuva) doku birebir aynı.
FILL_WEIGHT = 0.02      # dolgu rengine ağırlık: cos^3 ≈ 0.02 (≈ 74°) altında görülen yer dolguya yaklaşır
KNOWN_WEIGHT = 0.05     # köşe rengi bundan güvenilir görülmüşse sabit, değilse harmonik dolgudan
EDGE_PX = 16            # kişi maskesi kenarına bu kadar yakın pikselin ağırlığı azalır (saç kenarı / duvar sızması)
NAPE_HAIR_MM = 10       # ense: kulak memesinin bu kadar altına kadar saç
NAPE_SKIN_MM = 35       # bu kadar altından itibaren ten; arası yumuşak geçiş
HAIR_LUM_RATIO = 0.75   # saç parlaklığı tenin bu oranından düşükse "saçlı" (kel kafaya saç çizilmez)
DETAIL_MAX = 60.0       # aktarılan saç ayrıntısının genliği (0-255)
CORE_MASKS = ("eye_region", "nose", "lips",    # yüz çekirdeği (göz + kaş, burun, dudak): yalnız ön fotoğraf
              "left_eyeball", "right_eyeball")  # göz küresi: kişi her fotoğrafta kameraya bakıyor, iris her
                                                # görünümde başka yerde; karışınca kayık/çift iris (yalnız ön)
CORE_RAMP = 12          # çekirdek kenarında yumuşak geçiş: ağ üzerinde komşu ortalaması adımı (~1 cm)
GRAZE_FILL = 0.08       # ön fotoğrafın iyi görmediği yerde (kafa arkası, kulak, çene altı) dolguya ek ağırlık:
                        # yatık açıdan gerilmiş örnekler (yatay şeritler) yumuşak dolguyla karışır
DETAIL_W = 0.15         # saç ayrıntısı bu ağırlığın altındaki (görülmeyen + yatık görülen) texellere karışır
EAR_DARK = 0.4          # kulakta ten parlaklığının bu oranından koyu örnek = kulağa düşmüş saç/arka plan, atılır
EAR_MASKS = ("left_ear", "right_ear")
EAR_RAMP = 6            # kulak tek görünümden; kenarından dışarı bu kadar komşu adımında öteki görünümlere geçiş
FACE_PARSE = Path(__file__).resolve().parents[1] / "models" / "face_parsing" / "model.onnx"
# jonathandinu/face-parsing (SegFormer-B5, CelebAMask-HQ; lisans: ticari olmayan araştırma/eğitim). Yoksa bant yedeği.
PARSE_EAR = (8, 9, 15)  # l_ear, r_ear, ear_r (küpe)
PARSE_DILATE_MM = 3.0   # fotoğraftaki kulak maskesi bu kadar genişletilir (etiket kenarı, bulanıklık)
EAR_RING_MM = 32.0      # kulak çevresi (önü ve boyun hariç): bu uzaklığa kadar fotoğraf dokusu yok, dolgu
EAR_RING_CORE_MM = 24.0 # bu uzaklığa kadar tamamen dolgu, EAR_RING_MM'e doğru fotoğrafa geçiş
EAR_RING_BACK = (0.0, 4.0, -16.0)   # bant kulağın bu kadar arkasına/üstüne kaydırılmış kopyasını da kapsar (mm):
                                    # fotoğraftaki kulak modelinkinden genelde geride (Muharrem: ~2 cm)
EAR_PAINT_MM = 1.5      # kulak boyası kulak köşelerinden bu uzaklıkta (mm) fotoğraf dokusuna geçer (geniş: hale)
EAR_TINT = (1.0, 0.95, 0.93)   # kulak teni = yanak teni × bu (kulak biraz daha pembe)
EAR_CAVITY_R = (5.0, 10.0)     # girinti ölçüsünün yarıçapları (mm)
CORE_FRONT_W = 0.05     # ön görünüm ağırlığı bunun altındaysa (ön iyi görmüyorsa) yan görünümler kalır
NOSE_FRONT_W = 0.008    # burunda eşik: ön fotoğraf yüzeyi gördüğü sürece (yatık da olsa) yalnız ön
                        # (45°'nin yerel ton farkı burun yanında keskin kenarlı açık yama basıyordu)
NOSTRIL_DARK = 0.22     # burun deliği dibi = burun teni × bu (ton korunur, koyu)

FLAME_MASKS = Path(__file__).resolve().parents[1] / "models" / "flame" / "FLAME_masks.pkl"
NOSTRIL_FILE = Path(__file__).with_name("nostril_flame.npz")   # scripts/make_nostril.py üretir

_lock = threading.Lock()
_cache: dict = {}


# ---------------------------------------------------------------- UV atlası
def _components(F: np.ndarray, n: int) -> np.ndarray:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    return connected_components(A, directed=False)[1]


def _boundary_loops(F: np.ndarray) -> list[list[int]]:
    from collections import Counter

    cnt = Counter()
    for a, b, c in F:
        for u, v in ((a, b), (b, c), (c, a)):
            cnt[(min(u, v), max(u, v))] += 1
    nxt = {}
    for a, b, c in F:
        for u, v in ((a, b), (b, c), (c, a)):
            if cnt[(min(u, v), max(u, v))] == 1:
                nxt[u] = v
    loops, seen = [], set()
    for s in list(nxt):
        if s in seen:
            continue
        loop, v = [], s
        while v not in seen and v in nxt:
            seen.add(v)
            loop.append(v)
            v = nxt[v]
        loops.append(loop)
    return loops


def _face_region(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    """Yüz üçgenleri (bool, F): ana bileşende, burun ucu merkezli elips içinde, kulakların önünde.
    En büyük bağlı parça alınır (tek disk)."""
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix

    comp = _components(F, len(V))
    main = np.bincount(comp).argmax()
    mid = (np.abs(V[:, 0]) < 15) & (comp == main)
    tip = V[np.flatnonzero(mid)[np.argmax(V[mid, 2])]]
    ell = np.sqrt((V[:, 0] / 78.0) ** 2 + ((V[:, 1] - tip[1] - 10.0) / 105.0) ** 2)
    keep_v = (ell < 1.0) & (V[:, 2] > tip[2] - 80.0) & (comp == main)
    keep = keep_v[F].all(1)
    # üçgen bağlılığı (kenar paylaşan) → en büyük parça
    idx = np.flatnonzero(keep)
    sub = F[idx]
    edges = {}
    for i, (a, b, c) in enumerate(sub):
        for u, v in ((a, b), (b, c), (c, a)):
            edges.setdefault((min(u, v), max(u, v)), []).append(i)
    r, c = [], []
    for lst in edges.values():
        if len(lst) == 2:
            r.append(lst[0]); c.append(lst[1])
    A = coo_matrix((np.ones(len(r)), (r, c)), shape=(len(sub), len(sub)))
    lab = connected_components(A, directed=False)[1]
    big = np.bincount(lab).argmax()
    out = np.zeros(len(F), bool)
    out[idx[lab == big]] = True
    return out


def _tutte_disk(V: np.ndarray, F: np.ndarray, aspect: float) -> tuple[np.ndarray, np.ndarray]:
    """Disk ağını elipse açar (Floater/Tutte, düzgün ağırlık; dışbükey sınır → katlanma yok).
    İç delikler (göz, ağız) geçici yelpaze ile kapatılır. → (köşeler, uv[0..1]²)."""
    from scipy.sparse import coo_matrix, csr_matrix
    from scipy.sparse.linalg import spsolve

    verts = np.unique(F)
    loc = -np.ones(V.shape[0], np.int64)
    loc[verts] = np.arange(len(verts))
    f = loc[F]
    loops = _boundary_loops(f)
    loops.sort(key=len, reverse=True)
    outer = np.array(loops[0])
    n = len(verts)
    extra = []
    for hole in loops[1:]:                                  # delik: merkez köşe + yelpaze
        cidx = n + len(extra)
        extra.append(cidx)
        h = np.array(hole)
        f = np.vstack([f, np.stack([h, np.roll(h, -1), np.full(len(h), cidx)], 1)])
    N = n + len(extra)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    e = np.unique(np.sort(e, 1), axis=0)
    A = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(N, N)).tocsr()
    # sınır: yay uzunluğuyla elips üzerine
    P = V[verts]
    seg = np.linalg.norm(P[outer] - P[np.roll(outer, -1)], axis=1)
    t = np.r_[0.0, np.cumsum(seg)[:-1]] / seg.sum() * 2 * np.pi
    bnd_uv = np.stack([0.5 + 0.5 * np.sin(t), 0.5 + 0.5 * np.cos(t)], 1)
    # orta hattın üstü yukarıda kalsın: sınırın en üst köşesi v=1'e (t döndürmesi)
    top = np.argmax(P[outer, 1])
    t = t - t[top]
    bnd_uv = np.stack([0.5 + 0.5 * np.sin(t), 0.5 + 0.5 * np.cos(t)], 1)
    # yön: kişinin solu (+X) sağda olsun
    right = np.argmax(P[outer, 0])
    if bnd_uv[right, 0] < 0.5:
        bnd_uv[:, 0] = 1.0 - bnd_uv[:, 0]
    is_b = np.zeros(N, bool)
    is_b[outer] = True
    inner = np.flatnonzero(~is_b)
    deg = np.asarray(A.sum(1)).ravel()
    L = csr_matrix((deg, (np.arange(N), np.arange(N))), shape=(N, N)) - A
    Lii = L[inner][:, inner].tocsc()
    Lib = L[inner][:, outer]
    uv = np.zeros((N, 2))
    uv[outer] = bnd_uv
    for k in range(2):
        uv[inner, k] = spsolve(Lii, -Lib @ bnd_uv[:, k])
    uv = uv[:n]
    uv[:, 1] = 0.5 + (uv[:, 1] - 0.5)                       # oran atlas yerleşiminde verilir
    return verts, uv


def uv_atlas(V: np.ndarray, F: np.ndarray, size: int = TEX_SIZE):
    """→ (glb_to_topo, glb_faces, uv). glb üçgen sırası = topo üçgen sırası."""
    import xatlas

    V = np.asarray(V, np.float64)
    F = np.asarray(F, np.int64)
    face_f = _face_region(V, F)
    key = (len(V), len(F), size, hash(np.packbits(face_f).tobytes()))
    with _lock:
        if key in _cache:
            return _cache[key]
    # 1) yüz: Tutte disk → sol şerit [m, FACE_U − m] × [m, 1 − m]
    fv, fuv = _tutte_disk(V, F[face_f], aspect=1.0)
    m = PADDING / size * 2
    fuv = np.stack([m + fuv[:, 0] * (FACE_U - 2 * m), m + fuv[:, 1] * (1 - 2 * m)], 1)
    floc = -np.ones(len(V), np.int64)
    floc[fv] = np.arange(len(fv))
    # 2) kalan kafa: xatlas → sağ şerit
    rest_f = np.flatnonzero(~face_f)
    rv = np.unique(F[rest_f])
    rloc = -np.ones(len(V), np.int64)
    rloc[rv] = np.arange(len(rv))
    atlas = xatlas.Atlas()
    atlas.add_mesh(V[rv].astype(np.float32), rloc[F[rest_f]].astype(np.uint32))
    pack = xatlas.PackOptions()
    pack.resolution = size
    pack.padding = PADDING
    pack.bilinear = True
    atlas.generate(pack_options=pack)
    vmap, ridx, ruv = atlas[0]
    vmap = np.asarray(vmap, np.int64)
    ridx = np.asarray(ridx, np.int64).reshape(-1, 3)
    ruv = np.asarray(ruv, np.float64)
    ruv = np.stack([FACE_U + ruv[:, 0] * (1 - FACE_U), ruv[:, 1]], 1)
    # birleştir: önce yüz köşeleri, sonra kalan
    g2t = np.r_[fv, rv[vmap]]
    uv = np.vstack([fuv, ruv])
    gf = np.zeros_like(F)
    gf[face_f] = floc[F[face_f]]
    gf[rest_f] = len(fv) + ridx
    out = (g2t, gf, uv)
    with _lock:
        _cache[key] = out
    return out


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
    """uint8 görüntüden çift doğrusal örnek (bütün görüntüyü float'a çevirmeden)."""
    H, W = img.shape[:2]
    x = np.clip(x, 0, W - 1.001)
    y = np.clip(y, 0, H - 1.001)
    x0, y0 = x.astype(np.int64), y.astype(np.int64)
    fx, fy = (x - x0)[:, None].astype(np.float32), (y - y0)[:, None].astype(np.float32)
    g = lambda yy, xx: img[yy, xx].astype(np.float32)  # noqa: E731
    return ((g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy)
            + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy)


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


def _vertex_fill(F: np.ndarray, n: int, t: np.ndarray, bary: np.ndarray, color: np.ndarray,
                 conf: np.ndarray, anchors=None) -> np.ndarray:
    """Texel renkleri → köşe renkleri (güven ağırlıklı); güvenilir görülmeyen köşeler ağ üzerinde
    harmonik (Laplace) dolgu: sınırdaki görülen renklerin yumuşak uzantısı. → (n, 3) köşe rengi.
    anchors: isteğe bağlı fn(vc, known) → (idx, renk): görülmeyen köşelere sabit renk (saç/ten çıpası)."""
    vc, known = _vertex_colors(F, n, t, bary, color, conf)
    if anchors is not None:
        idx, col = anchors(vc, known)
        idx, col = np.asarray(idx, np.int64), np.asarray(col, np.float64)
        keep = ~known[idx]                                      # görülmüş köşe kendi rengini korur
        idx, col = idx[keep], col[keep]
        if len(idx):
            vc[idx] = col
            known = known.copy()
            known[idx] = True
    return _harmonic(F, n, vc, known)


def _vertex_colors(F, n, t, bary, color, conf):
    tri = F[t]
    wsum = np.zeros(n, np.float64)
    bsum = np.zeros(n, np.float64)
    csum = np.zeros((n, 3), np.float64)
    for k in range(3):
        wb = bary[:, k] * conf
        wsum += np.bincount(tri[:, k], wb, n)
        bsum += np.bincount(tri[:, k], bary[:, k], n)
        for ch in range(3):
            csum[:, ch] += np.bincount(tri[:, k], wb * color[:, ch], n)
    known = (bsum > 0) & (wsum > KNOWN_WEIGHT * bsum)
    vc = np.zeros((n, 3), np.float64)
    vc[known] = csum[known] / wsum[known, None]
    return vc, known


def _harmonic(F, n, vc, known):
    import scipy.sparse as sp
    from scipy.sparse.linalg import spsolve

    vc = vc.copy()
    if known.all():
        return vc
    if not known.any():
        return vc + 128.0
    e = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    A = ((A + A.T) > 0).astype(np.float64)
    Lp = sp.diags(np.asarray(A.sum(1)).ravel()) - A
    u = np.flatnonzero(~known)
    k_ = np.flatnonzero(known)
    Luu = Lp[u][:, u].tocsc() + sp.eye(len(u)) * 1e-9          # bağlantısız parça varsa tekil olmasın
    vc[u] = np.column_stack([spsolve(Luu, -(Lp[u][:, k_] @ vc[k_, ch])) for ch in range(3)])
    comp = _components(F, n)                                    # hiç görülmeyen ayrık parça (ör. göz küresi)
    blind = ~np.isin(comp, np.unique(comp[known]))
    vc[blind] = np.median(vc[known], 0)
    return vc


_LUM = np.array([0.299, 0.587, 0.114])


def _flame_masks() -> dict:
    with _lock:
        if "flame_masks" not in _cache:
            import pickle

            with open(FLAME_MASKS, "rb") as fh:
                _cache["flame_masks"] = pickle.load(fh, encoding="latin1")
        return _cache["flame_masks"]


def _face_core(F: np.ndarray, n: int) -> np.ndarray | None:
    """Köşe başına yüz çekirdeği ağırlığı (0-1): CORE_MASKS içinde 1, dışına CORE_RAMP adımlık yumuşak geçiş.
    Neden: 45° görünümlerin fit hatası (4-5 px) çekirdekte kaş, göz ve burun kenarını iki kez basıyordu
    ("çift görüntü", Talha'nın notu). FLAME değilse / maske yoksa None."""
    try:
        masks = _flame_masks()
        idx = np.unique(np.concatenate([np.asarray(masks[k], np.int64) for k in CORE_MASKS]))
        if idx.max() >= n:
            return None
    except Exception:  # noqa: BLE001
        return None
    A = _neighbor_mean(F, n)
    s = np.zeros(n)
    s[idx] = 1.0
    for _ in range(CORE_RAMP):
        s = A @ s
        s[idx] = 1.0
    return np.clip(s, 0.0, 1.0)


def _ear_weights(F: np.ndarray, n: int) -> list[np.ndarray]:
    """Kulak başına köşe ağırlığı (0-1): kulakta 1, dışına EAR_RAMP adımlık yumuşak geçiş. FLAME değilse []."""
    try:
        masks = _flame_masks()
        idxs = [np.asarray(masks[k], np.int64) for k in EAR_MASKS]
        if max(i.max() for i in idxs) >= n:
            return []
    except Exception:  # noqa: BLE001
        return []
    A = _neighbor_mean(F, n)
    out = []
    for idx in idxs:
        s = np.zeros(n)
        s[idx] = 1.0
        for _ in range(EAR_RAMP):
            s = A @ s
            s[idx] = 1.0
        out.append(np.clip(s, 0.0, 1.0))
    return out


def _ear_band_mirror(Xh: np.ndarray, color: np.ndarray, g: np.ndarray, pts: np.ndarray, src_ok: np.ndarray,
                     y_mid: float):
    """Kulak bandına (g > 0) bandın dışındaki gerçek doku kaydırılarak kopyalanır: lob hizasında düz arkadan,
    yukarıda arka-üstten (yön yalnız yüksekliğe bağlı, düzgün alan: ışınsal çizgi yok). Kaydırma, kaynak
    noktası bandın dışına çıkana kadar büyür (kenar texeli tekrar tekrar kopyalanıp çizgi yapmasın).
    Harmonik dolgu bandı tek renk bulanık leke yapıyordu. → (bant indeksleri, renkler) ya da (None, None)."""
    from scipy.spatial import cKDTree

    band = np.flatnonzero(g > 1e-3)
    if not len(band):
        return None, None
    te = cKDTree(pts)
    X = Xh[band]
    up = np.clip((X[:, 1] - y_mid) / 25.0, 0, 1) * 0.7
    u = np.c_[np.zeros(len(X)), up, -np.ones(len(X))].astype(np.float32)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    d, _ = te.query(X)
    L = (EAR_RING_MM - d) + 4.0
    for _ in range(8):
        dS, _ = te.query(X + u * L[:, None], distance_upper_bound=EAR_RING_MM + 2.0)
        inside = np.isfinite(dS)
        if not inside.any():
            break
        L[inside] += 6.0
    S = X + u * L[:, None]
    dsrc, _ = te.query(Xh, distance_upper_bound=EAR_RING_MM + 90.0)
    src = np.flatnonzero(src_ok & np.isfinite(dsrc))
    if len(src) < 1000:
        return None, None
    dk, k = cKDTree(Xh[src]).query(S)
    out = color[band].copy()
    ok = dk < 12.0                                              # kafa yüzeyinden uzak düşen kaynak: dolgu kalır
    out[ok] = color[src[k[ok]]]
    return band, out


def _ear_paint(V_mm: np.ndarray, F: np.ndarray, zones: dict, Xh: np.ndarray, color: np.ndarray,
               Wsum: np.ndarray):
    """Kulak boyası: fotoğraftan kulağa doku basılmaz. Model kulağı fotoğraftaki kulağa oturmuyor, basılan kulak
    3B kulakla üst üste iki kulak gibi görünüyordu. Bunun yerine yanak teni (biraz pembe) basılır ve geometriden
    gölge eklenir: girinti (yakın komşular yüzeyin önündeyse koyu) ve önden-üstten bir ışık. Doku ışıksız
    gösterildiği için (Viewer.js unlit) kulağın şekli bu gölgeyle okunur.
    → (texel ağırlığı 0-1, köşe gölgesi, RGB) ya da None."""
    from scipy.spatial import cKDTree

    n = len(V_mm)
    cheek = ((np.abs(Xh[:, 0]) > 40) & (Xh[:, 1] > -30) & (Xh[:, 1] < 15) & (Xh[:, 2] > zones["ear_z"] + 35)
             & (Wsum > KNOWN_WEIGHT))                       # yanak: kulağın önünde, favori saçından uzak
    if cheek.sum() < 200:
        return None
    ear_c = np.median(color[cheek], 0) * np.asarray(EAR_TINT, np.float32)

    ear = zones["ear"]
    A = _neighbor_mean(F, n)
    N = _vertex_normals(V_mm, F)
    idx = np.flatnonzero(ear)
    tree = cKDTree(V_mm)
    occ = np.zeros(len(idx))
    for r in EAR_CAVITY_R:
        for k, (p, nv) in enumerate(zip(V_mm[idx], N[idx])):
            nb = tree.query_ball_point(p, r)
            d = V_mm[nb] - p
            ln = np.linalg.norm(d, axis=1)
            ok = ln > 1e-6
            if ok.any():
                occ[k] += np.clip((d[ok] @ nv) / ln[ok], 0, None).mean() / len(EAR_CAVITY_R)
    side = np.sign(V_mm[idx, 0])
    L = np.c_[0.55 * side, np.full(len(idx), 0.45), np.full(len(idx), 0.7)]
    L /= np.linalg.norm(L, axis=1, keepdims=True)
    lam = np.clip((N[idx] * L).sum(1), 0, 1)
    sh = np.ones(n)
    sh[idx] = np.clip(1.0 - 1.0 * occ, 0.55, 1.0) * (0.85 + 0.2 * lam)
    sh = 0.5 * sh + 0.5 * (A @ sh)                              # bir adım yumuşatma
    d, _ = cKDTree(V_mm[idx]).query(Xh, distance_upper_bound=EAR_PAINT_MM)
    t = np.clip(1.0 - np.nan_to_num(d, posinf=EAR_PAINT_MM) / EAR_PAINT_MM, 0, 1)
    a = (t * t * (3 - 2 * t)).astype(np.float32)                # texel başına: kulakta 1, 4 mm dışında 0
    return a, sh.astype(np.float32), ear_c.astype(np.float32)


def _single_view(ws: list, region: np.ndarray, boosts: list[float]) -> int | None:
    """Bölgeyi (texel ağırlığı 0-1) en iyi gören görünüm bölgede tek kalır: ötekilerin ağırlığı × (1 − bölge).
    Seçim bölgenin çekirdeğinde (ağırlık > 0,99) çarpansız toplam ağırlıkla: ±90° görünümün PROFILE_WEIGHT'i
    kulağı en dik gören görünümü elemesin. ws yerinde değişir. → seçilen indeks ya da None (kimse görmüyor)."""
    core = region > 0.99
    if not core.any():
        return None
    score = [float(w[core].sum()) / b for w, b in zip(ws, boosts)]
    best = int(np.argmax(score))
    if score[best] <= 0:
        return None
    on = region > 0
    keep = (1.0 - region[on]).astype(np.float32)
    for i, w in enumerate(ws):
        if i != best:
            w[on] = w[on] * keep
    return best


def _neighbor_mean(F: np.ndarray, n: int):
    """Satırı normalize komşuluk matrisi: (A @ x)[v] = v'nin komşularının ortalaması."""
    from scipy.sparse import coo_matrix, diags

    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    A.data[:] = 1.0
    return diags(1.0 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A


def _nostril_weight(n: int) -> np.ndarray | None:
    """Köşe başına burun deliği içi ağırlığı (0-1, FLAME topolojisi). Dosya yoksa / FLAME değilse None."""
    with _lock:
        if "nostril" not in _cache:
            try:
                z = np.load(NOSTRIL_FILE)
                _cache["nostril"] = (np.asarray(z["idx"], np.int64), np.asarray(z["w"], np.float32), int(z["n"]))
            except (OSError, KeyError):
                _cache["nostril"] = None
        d = _cache["nostril"]
    if d is None or d[2] != n:
        return None
    s = np.zeros(n, np.float32)
    s[d[0]] = d[1]
    return s


def _head_zones(V_mm: np.ndarray) -> dict | None:
    """FLAME topolojisinde kafa bölgeleri (kafa çerçevesi, mm). FLAME değilse / maske yoksa None."""
    try:
        masks = _flame_masks()
        ears = np.r_[np.asarray(masks["left_ear"]), np.asarray(masks["right_ear"])]
        scalp = np.asarray(masks["scalp"])
        if max(ears.max(), scalp.max()) >= len(V_mm):
            return None
    except Exception:  # noqa: BLE001 — FLAME dışı ağ (test küresi) ya da maske yok
        return None
    ear = np.zeros(len(V_mm), bool)
    ear[ears] = True
    sc = np.zeros(len(V_mm), bool)
    sc[scalp] = True
    return {"ear": ear, "scalp": sc, "ear_z": float(np.median(V_mm[ears, 2])),
            "ear_bottom": float(V_mm[ears, 1].min()), "ear_top": float(V_mm[ears, 1].max()),
            "cx": float(np.median(V_mm[scalp, 0])), "cz": float(np.median(V_mm[scalp, 2]))}


def _hair_skin_anchors(V_mm: np.ndarray, z: dict, info: dict):
    """Görülmeyen köşeler için çıpa üreticisi: kafa derisi + ense üstü → saç rengi, ense altı → ten.
    Saç rengi = kulak üstü görülen kafa derisinin koyu yarısının medyanı; saç tenden belirgin koyu değilse
    (kel / çok açık saç) saç çıpası yok, harmonik dolgu kalır."""
    y, zz = V_mm[:, 1], V_mm[:, 2]
    behind = (zz < z["ear_z"]) & ~z["ear"]

    def fn(vc, known):
        lum = vc @ _LUM
        top = known & z["scalp"] & (y > z["ear_top"])
        neck = known & behind & (y < z["ear_bottom"] - NAPE_SKIN_MM)
        if top.sum() < 10:
            return np.zeros(0, np.int64), np.zeros((0, 3))
        dark = top & (lum <= np.median(lum[top]))
        hair = np.median(vc[dark], 0)
        skin_ref = np.median(vc[known & ~z["scalp"] & ~z["ear"]], 0)
        skin = np.median(vc[neck], 0) if neck.sum() >= 5 else skin_ref
        has_hair = hair @ _LUM < HAIR_LUM_RATIO * (skin_ref @ _LUM)
        info.update(has_hair=bool(has_hair), hair_rgb=[round(float(v)) for v in hair],
                    nape_skin_rgb=[round(float(v)) for v in skin])
        sk = np.flatnonzero(behind & (y < z["ear_bottom"] - NAPE_SKIN_MM))
        ek = known & z["ear"] & (lum > EAR_DARK * (skin_ref @ _LUM))
        ear_c = np.median(vc[ek], 0) if ek.sum() >= 10 else skin_ref
        ea = np.flatnonzero(z["ear"])                           # görülmeyen kulak (arkası): kulak teni, saç değil
        if not has_hair:
            return np.r_[sk, ea], np.vstack([np.repeat(skin[None], len(sk), 0), np.repeat(ear_c[None], len(ea), 0)])
        hr = np.flatnonzero((z["scalp"] | behind) & ~z["ear"] & (y > z["ear_bottom"] - NAPE_HAIR_MM))
        return np.r_[hr, sk, ea], np.vstack([np.repeat(hair[None], len(hr), 0), np.repeat(skin[None], len(sk), 0),
                                             np.repeat(ear_c[None], len(ea), 0)])

    return fn


def _hair_detail(Xh: np.ndarray, color: np.ndarray, fill: np.ndarray, Wsum: np.ndarray, z: dict):
    """Görülmeyen ya da yatık görülen arka kafa texellerine (saç bölgesi) iki yanda görülen saçın ayrıntısını
    (renk − dolgu) aynalayarak taşır: düz renk ve gerilmiş şerit yerine saç dokusu. Ortadaki şerit, görülen
    bandın içinde üçgen dalga ile yansıtılır (şerit ne kadar geniş olursa olsun kaynak hep görülen saç);
    orta hatta iki yan çapraz geçişle karışır. → (dst, ayrıntı (k, 3), karışım a (k,))."""
    from scipy.spatial import cKDTree

    zone = (Xh[:, 2] < z["ear_z"]) & (Xh[:, 1] > z["ear_bottom"] - NAPE_HAIR_MM)
    dst = np.flatnonzero(zone & (Wsum < DETAIL_W))
    src = np.flatnonzero(zone & (Wsum > 1.5 * DETAIL_W))
    empty = (np.zeros(0, np.int64), np.zeros((0, 3), np.float32), np.zeros(0, np.float32))
    if len(dst) == 0 or len(src) < 1000:
        return empty
    if len(src) > 60_000:                                      # hız: ayrıntı kaynağı için seyrek örnek yeter
        src = src[np.random.default_rng(0).choice(len(src), 60_000, replace=False)]
    dx, dz = Xh[:, 0] - z["cx"], -(Xh[:, 2] - z["cz"])
    phi = np.arctan2(dx, dz)                                   # 0 = tam arka, + kişinin solu
    tree = cKDTree(Xh[src])
    det_src = np.clip(color[src] - fill[src], -DETAIL_MAX, DETAIL_MAX)
    r = np.hypot(dx[dst], dz[dst])
    acc, wacc = np.zeros((len(dst), 3), np.float32), np.zeros(len(dst), np.float32)
    for side in (1.0, -1.0):
        s_phi = np.abs(phi[src][np.sign(phi[src]) == side])
        if len(s_phi) < 500:
            continue
        pb = float(np.percentile(s_phi, 5))                    # bu yanda görülen saçın arkaya en yakın açısı
        band = max(float(np.percentile(s_phi, 60)) - pb, 0.15)  # görülen saç bandının genişliği (rad)
        x = np.abs(pb - np.abs(phi[dst]))
        ps = side * (pb + band - np.abs(np.mod(x, 2 * band) - band))   # üçgen dalga: hep [pb, pb+band]
        q = np.stack([z["cx"] + r * np.sin(ps), Xh[dst, 1], z["cz"] - r * np.cos(ps)], 1)
        d, j = tree.query(q, eps=2.0, workers=-1)              # en yakın görülen saç (uzak olsa da saç dokusu)
        ok = np.isfinite(d)
        w = np.clip(0.5 + 0.5 * side * dx[dst] / 6.0, 0.0, 1.0).astype(np.float32) * ok   # orta hat ±6 mm
        acc[ok] += det_src[j[ok]] * w[ok, None]
        wacc += w
    a = (np.clip(1.0 - Wsum[dst] / DETAIL_W, 0, 1) * (wacc > 1e-6)).astype(np.float32)
    return dst, acc / np.maximum(wacc, 1e-6)[:, None], a


def _person_mask(img: np.ndarray) -> np.ndarray | None:
    """Kişi maskesi (pipeline.profile.Segmenter, MediaPipe selfie segmenter); model yoksa None."""
    import cv2

    try:
        with _lock:
            if "segmenter" not in _cache:
                from pipeline.profile import Segmenter

                _cache["segmenter"] = Segmenter()
            seg = _cache["segmenter"]
        m = (seg.person_mask(img) > 0.5).astype(np.uint8)
    except Exception:  # noqa: BLE001 — maske isteğe bağlı
        return None
    return cv2.erode(m, np.ones((5, 5), np.uint8)).astype(bool)     # kenardaki duvar pikselleri


def _parse_labels(img: np.ndarray, pts: np.ndarray) -> np.ndarray | None:
    """Yüz ayrıştırma etiketleri (H, W) uint8: kafa kutusu (pts = görünen texel izdüşümleri) kare kırpılıp 512'ye
    ölçeklenir (bütün fotoğrafı küçültünce 90° fotoğrafta kulak ~35 px kalıp kayboluyordu). Model yoksa None."""
    import cv2

    if not FACE_PARSE.exists() or len(pts) < 100:
        return None
    try:
        with _lock:
            if "parse" not in _cache:
                import onnxruntime as ort
                import torch  # noqa: F401 — CUDA DLL'leri yüklensin (yoksa onnxruntime CPU'ya düşüyor)

                _cache["parse"] = ort.InferenceSession(str(FACE_PARSE),
                                                       providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
            sess = _cache["parse"]
        H, W = img.shape[:2]
        (x0, y0), (x1, y1) = pts.min(0), pts.max(0)
        c, half = np.array([(x0 + x1) / 2, (y0 + y1) / 2]), 0.6 * max(x1 - x0, y1 - y0)
        bx0, by0 = int(round(c[0] - half)), int(round(c[1] - half))
        S = int(round(2 * half))
        crop = np.zeros((S, S, 3), np.uint8)
        sx0, sy0, sx1, sy1 = max(bx0, 0), max(by0, 0), min(bx0 + S, W), min(by0 + S, H)
        crop[sy0 - by0:sy1 - by0, sx0 - bx0:sx1 - bx0] = img[sy0:sy1, sx0:sx1]
        x = cv2.resize(crop, (512, 512), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        x = ((x - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])).transpose(2, 0, 1)[None]
        lg = sess.run(None, {sess.get_inputs()[0].name: x.astype(np.float32)})[0][0]
        lab = cv2.resize(np.argmax(lg, 0).astype(np.uint8), (S, S), interpolation=cv2.INTER_NEAREST)
        out = np.zeros((H, W), np.uint8)
        out[sy0:sy1, sx0:sx1] = lab[sy0 - by0:sy1 - by0, sx0 - bx0:sx1 - bx0]
        return out
    except Exception:  # noqa: BLE001 — isteğe bağlı
        return None


def _full_res(path, small: np.ndarray):
    """Tam çözünürlüklü görüntü + ölçek (küçük → büyük). Oran tutmazsa None."""
    try:
        from pipeline.landmarks import load_image

        big, _ = load_image(path, max_side=100000)
    except Exception:  # noqa: BLE001
        return None, 1.0
    kx, ky = big.shape[1] / small.shape[1], big.shape[0] / small.shape[0]
    if abs(kx - ky) > 0.01 * kx or kx < 1.0:
        return None, 1.0
    return big, kx


# ---------------------------------------------------------------- ana fonksiyon
def _cameras(images: dict, res, paths: dict | None, profile_cams: list | None) -> list[tuple]:
    """→ [(ad, küçük görüntü, R, t, f, ağırlık çarpanı)]: önce fit görünümleri, sonra ±90°."""
    names = [s for s in FIT_SLOTS if s in images]
    cams = [(names[i], images[names[i]][0], _rodrigues(res.rvecs[i]), np.asarray(res.tvecs[i], np.float64),
             float(res.focal_px[i]), FRONT_BOOST if names[i] == "front" else 1.0)
            for i in range(min(len(names), len(res.rvecs)))]
    for c in profile_cams or []:
        if not paths or c["name"] not in paths:
            continue
        try:
            from pipeline.landmarks import load_image

            img, _ = load_image(paths[c["name"]])               # fit ile aynı küçültme (MAX_SIDE)
        except Exception:  # noqa: BLE001 — profil isteğe bağlı
            continue
        if img.shape[1] != c["width"] or img.shape[0] != c["height"]:
            continue
        cams.append((c["name"], img, _rodrigues(c["rvec"]), np.asarray(c["tvec"], np.float64).ravel(),
                     float(c["focal_px"]), PROFILE_WEIGHT))
    return cams


def bake_texture(V_mm: np.ndarray, faces: np.ndarray, images: dict, res, paths: dict | None = None,
                 size: int = TEX_SIZE, stats: dict | None = None, profile_cams: list | None = None) -> dict:
    from PIL import Image

    F = np.asarray(faces, np.int64)
    g2t, gf, uv = uv_atlas(V_mm, F, size)
    rr, cc, t, bary = _texel_samples(uv, gf, size)

    P = np.asarray(res.vertices, np.float64)
    N = _vertex_normals(P, F)
    tri = F[t]                                              # glb üçgen sırası = topo üçgen sırası
    b32 = bary.astype(np.float32)[:, :, None]
    X = (P.astype(np.float32)[tri] * b32).sum(1)            # float32: 6-7 milyon texel, hız için
    Nx = (N.astype(np.float32)[tri] * b32).sum(1)
    Nx /= np.linalg.norm(Nx, axis=1, keepdims=True) + 1e-12

    cams = _cameras(images, res, paths, profile_cams)
    names = [c[0] for c in cams]
    n_cam = len(cams)
    zones = _head_zones(np.asarray(V_mm, np.float64)) if len(V_mm) == len(P) else None
    back_t = None                                           # kulak hizasının arkasındaki texeller (kafa arkası, ense)
    if zones is not None and any(n not in FIT_SLOTS and n not in ("right90", "left90") for n in names):
        zt = (np.asarray(V_mm, np.float32)[tri][:, :, 2] * b32[:, :, 0]).sum(1)
        back_t = zt < zones["ear_z"]
        del zt
    ear_tex = None                                          # model kulağının texelleri (fotoğraf kulağı buraya değil)
    if zones is not None:
        ear_tex = (zones["ear"].astype(np.float32)[tri] * b32[:, :, 0]).sum(1) > 0.5
    n_parsed = 0
    cols, ws, full = [], [], []
    for i, (name, img, R, tv, f, boost) in enumerate(cams):
        H, W = img.shape[:2]
        Pc = P @ R.T + tv
        uvp = np.stack([f * Pc[:, 0] / Pc[:, 2] + W / 2, f * Pc[:, 1] / Pc[:, 2] + H / 2], 1)
        R32, t32 = R.astype(np.float32), tv.astype(np.float32)
        Xc = X @ R32.T + t32
        q = np.stack([f * Xc[:, 0] / Xc[:, 2] + W / 2, f * Xc[:, 1] / Xc[:, 2] + H / 2], 1)
        cos = -np.einsum("ij,ij->i", Nx @ R32.T, Xc) / np.linalg.norm(Xc, axis=1)
        inside = (q[:, 0] >= 1) & (q[:, 0] < W - 2) & (q[:, 1] >= 1) & (q[:, 1] < H - 2)
        cand = inside & (cos > COS_MIN)
        pm = _person_mask(img)
        edge = None
        if pm is not None:
            qi = q[:, 1].astype(np.int64).clip(0, H - 1), q[:, 0].astype(np.int64).clip(0, W - 1)
            on = pm[qi]
            if (on & cand).sum() > 0.5 * cand.sum():        # segmenter yanılırsa (kafanın çoğu dışarıda) maske yok
                cand &= on
                import cv2

                dt = cv2.distanceTransform(pm.astype(np.uint8), cv2.DIST_L2, 3)
                edge = np.clip(dt[qi] / EDGE_PX, 0, 1).astype(np.float32)   # kenarda duvar/saç karışık piksel
        vis = np.zeros(len(X), bool)
        vis[cand] = _visible(Pc, F, uvp, W, H, q[cand], Xc[cand, 2], t[cand])
        w = np.where(vis, np.clip(cos, 0, 1) ** COS_POW, 0.0) * boost
        if edge is not None:
            w = w * edge
        if ear_tex is not None:
            # fotoğraftaki gerçek kulak model kulağına oturmuyor (~2 cm): kulak pikselleri kafaya ikinci kulak
            # basıyordu. Ayrıştırıcının kulak etiketine düşen kafa texeli bu görünümden boyanmaz.
            lab = _parse_labels(img, q[vis])
            if lab is not None:
                import cv2

                n_parsed += 1
                mmpp = float(np.median(Xc[vis, 2])) / f * (1000.0 if np.median(Xc[vis, 2]) < 10 else 1.0)
                k = 2 * int(round(PARSE_DILATE_MM / max(mmpp, 1e-3))) + 1
                ear_px = cv2.dilate(np.isin(lab, PARSE_EAR).astype(np.uint8), np.ones((k, k), np.uint8)) > 0
                qi2 = q[:, 1].astype(np.int64).clip(0, H - 1), q[:, 0].astype(np.int64).clip(0, W - 1)
                w = np.where(vis & ~ear_tex & ear_px[qi2], 0.0, w)
                del lab, ear_px, qi2
        if back_t is not None and name not in FIT_SLOTS:
            w = np.where(back_t, w * EXTRA_BACK_BOOST, w)
        src, k = (None, 1.0)
        if paths and name in paths:
            src, k = _full_res(paths[name], img)
        if src is None:
            src, k = img, 1.0
        full.append(k > 1.0)
        c = np.zeros((len(X), 3), np.float32)
        c[vis] = _bilinear(src, (q[vis, 0] + 0.5) * k - 0.5, (q[vis, 1] + 0.5) * k - 0.5)
        cols.append(c)
        ws.append(w)

    # pozlama eşitleme, kanal başına kazanç: fit görünümleri ön görünüme; ±90° görünümler ise o ana
    # kadarki birleşik renge (ön ile ortak alanları küçük, 45° ile büyük)
    def _gain(ref_c, ref_w, i):
        both = (ref_w > 0.05) & (ws[i] > 0.05)
        if both.sum() > 500:
            gain = np.median(ref_c[both], 0) / np.maximum(np.median(cols[i][both], 0), 1.0)
            cols[i] *= np.clip(gain, 0.7, 1.4).astype(np.float32)

    n_fit = sum(1 for n in names if n in FIT_SLOTS)
    if n_cam > 1 and names[0] == "front":
        for i in range(1, n_fit):
            _gain(cols[0], ws[0], i)
    if n_fit < n_cam:
        wf = np.sum(ws[:n_fit], 0)
        cf = np.sum([c * w[:, None] for c, w in zip(cols[:n_fit], ws[:n_fit])], 0) / np.maximum(wf, 1e-6)[:, None]
        for i in range(n_fit, n_cam):
            _gain(cf, wf, i)
        del cf

    # yüz çekirdeği: ön iyi görüyorsa yalnız ön (yan görünümler kaymış ikinci kopya basmasın)
    core = _face_core(F, len(P)) if n_cam > 1 and names[0] == "front" else None
    if core is not None:
        nv = np.zeros(len(P))                               # burun: 1, dışına 3 adım yumuşak geçiş
        nv[np.asarray(_flame_masks()["nose"], np.int64)] = 1.0
        A = _neighbor_mean(F, len(P))
        for _ in range(3):
            nv = np.maximum(nv, A @ nv)
        nt = (nv.astype(np.float32)[tri] * b32[:, :, 0]).sum(1)
        thr = CORE_FRONT_W + (NOSE_FRONT_W - CORE_FRONT_W) * nt
        sx = (core.astype(np.float32)[tri] * b32[:, :, 0]).sum(1) * np.clip(ws[0] / thr, 0, 1)
        del nv, A, nt, thr
        for i in range(1, n_cam):
            ws[i] = ws[i] * (1.0 - sx)
        del sx

    # kulak: her kulak onu en iyi gören TEK görünümden. Kulakta yüz noktası yok, model kulağı fotoğraftaki kulağa
    # birebir oturmuyor; 4-5 görünüm kulağı birkaç mm farklı yere basıyor, ortalamaları üst üste binmiş soluk
    # kulaklar veriyordu ("sahte kulak"; Muharrem 9 foto: kulak texellerinin %70'i ≥ 2 görünüm karışımı).
    ear_views = []
    if n_cam > 1:
        for ev in _ear_weights(F, len(P)):
            b = _single_view(ws, (ev.astype(np.float32)[tri] * b32[:, :, 0]).sum(1), [c[5] for c in cams])
            ear_views.append(None if b is None else names[b])

    # kulak: saç/arka plan rengi örnekleri atılır (model kulağı fotoğraftaki kulağa tam oturmayınca saç düşüyor)
    if zones is not None and names[0] == "front" and (ws[0] > 0.3).sum() > 1000:
        ear_t = (zones["ear"].astype(np.float32)[tri] * b32[:, :, 0]).sum(1) > 0.5
        skin_l = float(np.median(cols[0][ws[0] > 0.3] @ _LUM))
        for i in range(n_cam):
            dark = ear_t & (ws[i] > 0) & ((cols[i] @ _LUM) < EAR_DARK * skin_l)
            ws[i] = np.where(dark, 0.0, ws[i]).astype(ws[i].dtype)
        del ear_t

    # kulak çevresi: fotoğraftaki gerçek kulak model kulağına oturmuyor (Muharrem 9 foto: ~2 cm geride; görünüme göre
    # yeri değişiyor, otomatik bulunamadı), kafaya ikinci bir kulak basıyordu. Kulağın arkası/üstü/altı bandında
    # fotoğraf kullanılmaz, çevreden dolgu; kulağın kendisi aşağıda tek renk + gölgeyle boyanır (tek kulak).
    Xh_ear = ring_v = ring_g = ring_pts = ring_ear_t = None
    if zones is not None and names[0] == "front" and (ws[0] > 0.3).sum() > 1000:
        from scipy.spatial import cKDTree

        Vh = np.asarray(V_mm, np.float32)
        Xh_ear = (Vh[tri] * b32).sum(1)
        ear_v = np.flatnonzero(zones["ear"])
        ring_pts = np.r_[Vh[ear_v], Vh[ear_v] + np.asarray(EAR_RING_BACK, np.float32)]
        et = cKDTree(ring_pts)                                  # arkaya uzanan bant
        d_ear, _ = et.query(Xh_ear, distance_upper_bound=EAR_RING_MM)
        ear_t = (zones["ear"].astype(np.float32)[tri] * b32[:, :, 0]).sum(1) > 0.5
        front_z = float(np.percentile(Vh[ear_v, 2], 90))
        d = np.nan_to_num(d_ear, posinf=EAR_RING_MM)
        g = (np.clip((EAR_RING_MM - d) / (EAR_RING_MM - EAR_RING_CORE_MM), 0, 1)          # yumuşak kenarlı halka
             * np.clip((Xh_ear[:, 1] - (zones["ear_bottom"] - 28.0)) / 10.0, 0, 1)      # aşağısı boyun: değişmez
             * np.clip((front_z - Xh_ear[:, 2]) / 8.0, 0, 1)) * ~ear_t                  # kulağın önü yanak
        if n_parsed:                                            # ayrıştırıcı kulağı kaynağında kesti: bant yok
            g = np.zeros_like(g)
        for i in range(n_cam):                                  # yedek (ayrıştırıcı yok): bantta fotoğraf yok, dolgu
            ws[i] = (ws[i] * (1.0 - g)).astype(ws[i].dtype)
        ring_g = g.astype(np.float32)
        ring_ear_t = ear_t
        dv, _ = et.query(Vh)                    # köşe düzeyinde aynı bant: saç çıpası buraya basılmaz
        ring_v = np.zeros(0, np.int64) if n_parsed else np.flatnonzero((dv < EAR_RING_MM) & ~zones["ear"] & (Vh[:, 1] > zones["ear_bottom"] - 23.0)
                                & (Vh[:, 2] < front_z))
        del d_ear, d, g, dv, et

    Wsum = np.sum(ws, 0)
    seen = Wsum > 1e-4
    color = np.zeros((len(X), 3), np.float32)
    for c, w in zip(cols, ws):
        color += c * w[:, None]
    color[seen] /= Wsum[seen, None]

    # görünmeyen / yalnız yatık görülen yerler: ağ üzerinde harmonik dolgu, ağırlıkla yumuşak karışım
    info: dict = {}
    anchors = _hair_skin_anchors(np.asarray(V_mm, np.float64), zones, info) if zones else None
    if n_parsed and zones is not None:                        # kulak köşeleri dolguya renk vermez (boya üstüne gelir;
        ring_v = np.flatnonzero(zones["ear"])                   # fotoğraf rengi kayık kulaktan, çevresine hale yapıyordu)
    if anchors is not None and ring_v is not None and len(ring_v):
        base = anchors

        def anchors(vc, known, _base=base, _skip=ring_v):           # kulak bandı: çevresinden harmonik geçiş
            idx, col = _base(vc, known)
            keep = ~np.isin(idx, _skip)
            return np.asarray(idx)[keep], np.asarray(col)[keep]
    conf = np.where(ear_tex, 0.0, Wsum) if (n_parsed and ear_tex is not None) else Wsum
    vfill = _vertex_fill(F, len(P), t, bary, color, conf, anchors=anchors).astype(np.float32)
    del conf
    fill = (vfill[tri] * b32).sum(1)
    fw = np.full(len(X), FILL_WEIGHT, np.float32)
    if names[0] == "front":                                   # ön iyi görmüyorsa yatık örnek dolguyla karışır
        fw += GRAZE_FILL * (1.0 - np.clip(ws[0] / CORE_FRONT_W, 0, 1)).astype(np.float32)
    color = (color * Wsum[:, None] + fill * fw[:, None]) / (Wsum + fw)[:, None]
    del fw
    # burun deliği içi koyu: görünürlük toleransı (DEPTH_TOL) deliğin içini kanat kenarı/kolumelladan
    # ayıramıyor, ön fotoğraf içeriye önündeki teni basıyordu (alttan görünümde açık renkli delik)
    ns = _nostril_weight(len(P)) if len(V_mm) == len(P) and names[0] == "front" else None
    if ns is not None:
        st = (ns[tri] * b32[:, :, 0]).sum(1)
        on = st > 0.01
        nm = np.zeros(len(P), np.float32)
        nm[np.asarray(_flame_masks()["nose"], np.int64)] = 1.0
        ref_t = ((nm[tri] * b32[:, :, 0]).sum(1) > 0.5) & (ws[0] > 0.3) & ~on
        if on.any() and ref_t.sum() > 100:
            dark = np.median(cols[0][ref_t], 0).astype(np.float32) * NOSTRIL_DARK
            a = st[on, None]
            color[on] = color[on] * (1.0 - a) + dark * a
        del st, on, nm, ref_t
    if zones and info.get("has_hair"):                       # kafa arkasına saç dokusu (kel kafada yok)
        Xh = (np.asarray(V_mm, np.float32)[tri] * b32).sum(1)
        dst, det, a = _hair_detail(Xh, color, fill, Wsum, zones)
        if ring_g is not None:                                  # kulak bandında aktarılan ayrıntı yamalı benek yapıyordu
            a = a * (1.0 - ring_g[dst])
        color[dst] = color[dst] * (1 - a)[:, None] + (fill[dst] + det) * a[:, None]
        del Xh
    if ring_g is not None:                                      # bant: dışındaki fotoğraf dokusunun aynası
        band, mc = _ear_band_mirror(Xh_ear, color, ring_g, ring_pts,
                                    (Wsum > KNOWN_WEIGHT) & (ring_g < 1e-3) & ~ring_ear_t,
                                    float(np.median(np.asarray(V_mm)[zones["ear"], 1])))
        if band is not None:
            a = ring_g[band, None]
            color[band] = color[band] * (1 - a) + mc * a
        del band, mc
    if Xh_ear is not None:
        ear_paint = _ear_paint(np.asarray(V_mm, np.float64), F, zones, Xh_ear, color, Wsum)
        if ear_paint is not None:
            a, shade, ear_c = ear_paint
            a = np.maximum(a, (zones["ear"].astype(np.float32)[tri] * b32[:, :, 0]).sum(1))   # kulak üçgeninde tam
            st = (shade[tri] * b32[:, :, 0]).sum(1)
            on = a > 1e-3
            color[on] = color[on] * (1 - a[on, None]) + (ear_c[None] * st[on, None]) * a[on, None]
            info["ear_rgb"] = [round(float(v)) for v in ear_c]
            del a, st, on
        del Xh_ear

    tex = np.zeros((size, size, 3), np.float32)
    mask = np.zeros((size, size), np.float32)
    tex[rr, cc] = color
    mask[rr, cc] = 1.0
    tex = _pull_push(tex, mask)                             # yalnız atlas boşlukları (mip taşması için)
    img8 = np.clip(tex, 0, 255).astype(np.uint8)

    buf = io.BytesIO()
    Image.fromarray(img8).save(buf, "JPEG", quality=90)
    buf.seek(0)
    image = Image.open(buf)                                 # biçim JPEG kalır → GLB içinde JPEG

    if stats is not None:
        stats.update(info)
        stats.update(views=names, full_res=full, texels=int(len(X)), ear_views=ear_views,
                     seen_pct=round(100 * float(seen.mean()), 1),
                     confident_pct=round(100 * float((Wsum > KNOWN_WEIGHT).mean()), 1),
                     per_view_pct={names[i]: round(100 * float((ws[i] > 0).mean()), 1) for i in range(n_cam)},
                     _cols=cols, _ws=ws, _X=X)
    return {"uv": uv, "glb_to_topo": g2t, "glb_faces": gf, "image": image}
