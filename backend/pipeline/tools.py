"""12 burun aracının bölge/ağırlık/yön/pivot/probe üreticisi (ARCHITECTURE §6, §12.5). Sahip: Efsun.

Girdi: kafa çerçevesinde (+X kişinin solu, +Y yukarı, +Z ileri) topo köşeleri (mm) ve üçgenler.
Ağırlık: kaynak köşelerden JEODEZİK mesafe (kenar grafiğinde Dijkstra) + Wendland C2 çekirdeği.
Aynı kod FLAME'de ve mock kafada çalışır; mock bunu shared/mock/make_mock.py'den çağırır.

Sözleşme (frontend/src/tools/noseTools.js ile): her aracın merkez köşesinde ağırlık 1 olmalı ki
"1,00 mm uygula → 1,00 mm ölç" tutsun (Vitest testi bunu doğrular).
"""

from __future__ import annotations

import math

import numpy as np

# ---------------------------------------------------------------- geometri yardımcıları


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def r3(v):
    return [round(float(a), 3) for a in v]


def edge_graph(P: np.ndarray, faces: np.ndarray):
    from scipy.sparse import coo_matrix

    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    e = e[e[:, 0] != e[:, 1]]
    # Her iç kenar iki üçgende geçer; coo → csr tekrarları TOPLAR. Tekilleştirilmezse uzunluk 2× sayılıyordu
    # (5 Aralık 22:00'ye kadar bütün jeodezik yarıçaplar gerçekte yarı boydaydı).
    e = np.unique(np.sort(e, axis=1), axis=0)
    w = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1)
    n = len(P)
    g = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    return g


def geodesic(graph, sources, limit: float) -> np.ndarray:
    """Kaynaklara en kısa kenar-yolu mesafesi (mm); limit ötesi inf."""
    from scipy.sparse.csgraph import dijkstra

    d = dijkstra(graph, directed=False, indices=list(sources), limit=limit)
    return np.atleast_2d(d).min(0)


def wendland(q):
    q = np.clip(q, 0, 1)
    return (1 - q) ** 4 * (4 * q + 1)


def mirror_map(P: np.ndarray) -> list[int]:
    """Her köşenin X'e göre ayna eşi. Optimal birebir eşleme (en yakın komşu değil): eşin eşi kendisi olur,
    böylece eğrilik düzeltme %100'de tam simetri verir. FLAME şablonunda 0,4 sn; büyük ağda en yakın komşu."""
    Q = P * np.array([-1, 1, 1])
    if len(P) > 12000:
        from scipy.spatial import cKDTree

        return [int(i) for i in cKDTree(P).query(Q)[1]]
    from scipy.optimize import linear_sum_assignment
    from scipy.spatial.distance import cdist

    r, c = linear_sum_assignment(cdist(P, Q, "sqeuclidean").astype(np.float32))
    m = np.empty(len(P), np.int64)
    m[r] = c
    return [int(i) for i in m]


def flame_mirror(n_vertices: int) -> list[int] | None:
    """FLAME topolojisinin ayna eşlemesi (şablondan bir kez, make_assets). Topoloji sabit olduğundan her kişide
    geçerli; asimetrik bir yüzde en yakın komşu yanlış eş bulurdu (eğri burun tam da budur)."""
    import json
    from pathlib import Path

    f = Path(__file__).resolve().parent / "assets" / "mirror_flame.json"
    if not f.exists():
        return None
    m = json.loads(f.read_text(encoding="utf-8"))
    return m if len(m) == n_vertices else None


# ---------------------------------------------------------------- landmark bulucu


def _concavity(P: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Köşe başına içbükeylik (mm): komşu ortalamasına uzanan vektörün köşe normali üzerindeki izdüşümü (+ = oluk)."""
    from scipy.sparse import coo_matrix

    F = np.asarray(faces)
    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(len(P),) * 2).tocsr()
    lap = A @ P / np.maximum(np.asarray(A.sum(1)), 1) - P
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    vn = np.zeros_like(P, dtype=np.float64)
    for k in range(3):
        np.add.at(vn, F[:, k], fn)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    return (lap * vn).sum(1)


def find_landmarks(P: np.ndarray, faces: np.ndarray | None = None, mid_tol: float = 1.5) -> dict[str, int]:
    """Orta hat profilinden burun landmark'ları (kafa çerçevesi, mm). Şablonda BİR KEZ çalışır;
    FLAME'de sonuçlar elle doğrulanıp pipeline/assets/landmarks.json'a sabitlenir."""
    mid = np.where(np.abs(P[:, 0] - np.median(P[:, 0])) < mid_tol)[0]
    mid = mid[P[mid, 2] > np.percentile(P[:, 2], 60)]
    # Dış profil: iç köşeler (ağız yarığı, burun deliği) hem üstteki hem alttaki komşudan belirgin
    # gerideki "vadi" köşeleridir. Burnun altı gibi dik yüzeyler (yalnız bir taraf önde) korunur.
    yy, zz = P[mid, 1], P[mid, 2]
    dy = yy[None, :] - yy[:, None]
    up = np.where((dy > 0) & (dy < 4.0), zz[None, :], -np.inf).max(1)
    down = np.where((dy < 0) & (dy > -4.0), zz[None, :], -np.inf).max(1)
    front = mid[~(zz < np.minimum(up, down) - 4.0)]

    def pick(lo_y, hi_y, key, pool=front):
        c = pool[(P[pool, 1] >= lo_y) & (P[pool, 1] <= hi_y)]
        if len(c) == 0:
            raise ValueError(f"landmark aralığı boş: y∈[{lo_y:.1f}, {hi_y:.1f}]")
        return int(c[np.argmax(key(P[c]))])

    prn = int(front[np.argmax(P[front, 2])])
    y = P[prn, 1]

    def at_y(yy):
        return int(front[np.argmin(np.abs(P[front, 1] - yy))])

    def deepest(a, b):
        """a-b doğrusunun gerisinde (−Z yönünde) en derin profil noktası: içbükeylik."""
        pa, pb = P[a, 1:], P[b, 1:]                          # (y, z)
        lo, hi = sorted((pa[0], pb[0]))
        c = front[(P[front, 1] > lo) & (P[front, 1] < hi)]
        d = pb - pa
        n = np.array([d[1], -d[0]]) / np.linalg.norm(d)     # doğruya dik
        if n[1] > 0:
            n = -n                                            # gerisi = −Z tarafı
        return int(c[np.argmax((P[c, 1:] - pa) @ n)])

    nas = deepest(at_y(y + 65), prn)                                # alın ile uç arası en derin
    # glabella: kaşlar arası en çıkık nokta; nasion'ın 12-25 mm üstü. Alt sınır 5 mm iken FLAME'de alın
    # nasion'dan yukarı geriye yattığı için hep nasion'a yapışıyordu (alın-burun açısı ~8° fazla çıkıyordu).
    gla = pick(P[nas, 1] + 12, P[nas, 1] + 25, lambda q: q[:, 2])
    ls = pick(y - 40, y - 18, lambda q: q[:, 2])                    # üst dudak: uç altında en çıkık
    sn = deepest(prn, ls)                                           # uç ile üst dudak arası en derin
    # rhinion: nasion-pronasale doğrusundan en uzak sırt noktası değil, sırtın orta noktası
    ry = P[nas, 1] - 0.45 * (P[nas, 1] - y)
    rhi = int(front[np.argmin(np.abs(P[front, 1] - ry) + 10 * (P[front, 2] < P[prn, 2] - 25))])
    col = pick(P[sn, 1] + 2, y - 3, lambda q: q[:, 2] - 0.4 * np.abs(q[:, 1] - (P[sn, 1] + y) / 2))
    sty = y + 0.35 * (P[nas, 1] - y) * 0.5
    st = int(front[np.argmin(np.abs(P[front, 1] - sty) + 10 * (P[front, 2] < P[prn, 2] - 15))])

    # Alar kıvrım: tip-subnasale bandında, burun yakınındaki en geniş noktanın biraz arkası
    band = np.where((P[:, 1] > P[sn, 1] - 2) & (P[:, 1] < P[sn, 1] + 10) & (P[:, 2] > P[sn, 2] - 12)
                    & (np.linalg.norm(P - P[prn], axis=1) < 32))[0]
    left = band[P[band, 0] > 0]
    al = int(left[np.argmax(P[left, 0] - 0.15 * np.abs(P[left, 2] - P[sn, 2]))])
    from scipy.spatial import cKDTree

    tree = cKDTree(P)
    _, ar = tree.query(P[al] * np.array([-1, 1, 1]))                # sağ = solun ayna eşi
    # Kanat oluğu (alar-fasiyal oluk, "ac"): kanadın yanağa birleştiği içbükey çizginin kanat tabanı hizasındaki
    # en derin noktası. Yandaki nokta (al) kanadın dış yüzeyidir; oluk onun ~8 mm gerisindedir. Goode oranı ve
    # kanat tabanı aracı oluğu kullanır (Talha: eski noktayla Goode 0,44 çıkıyordu).
    crease = al
    if faces is not None:
        conc = _concavity(P, faces)
        c = np.flatnonzero((P[:, 1] > P[sn, 1] - 2) & (P[:, 1] < P[sn, 1] + 8) & (np.abs(P[:, 0] - P[al, 0]) < 4)
                           & (P[:, 2] < P[al, 2]) & (P[:, 2] > P[al, 2] - 14) & (conc > 0.3))
        if len(c):
            crease = int(c[np.argmax(conc[c] - 0.05 * (P[c, 2] - P[al, 2]))])   # içbükey ve geride
    _, cr = tree.query(P[crease] * np.array([-1, 1, 1]))
    out = {"alar_crease_l": int(crease), "alar_crease_r": int(cr), "alar_lateral_l": al, "alar_lateral_r": int(ar)}
    return {"glabella": gla, "nasion": nas, "rhinion": rhi, "supratip": st, "pronasale": prn,
            "columella": col, "subnasale": sn, "labrale_superius": ls, **out}


# ---------------------------------------------------------------- araçlar


def nearest(P, target, pool):
    return int(pool[np.argmin(np.linalg.norm(P[pool] - np.asarray(target), axis=1))])


# Jeodezik etki yarıçapı (mm). tip_rotation ve columella_show uç değerde üçgen ters çeviriyordu (mock ve FLAME);
# extreme_flips ile ayarlandı. Bölgeler burun maskesiyle sınırlı, dudağa/yanağa taşmaz.
DEV_SOURCES = ("nasion", "rhinion", "supratip", "pronasale", "columella", "subnasale", "alar_lateral_l", "alar_lateral_r")
DEV_CORE_MM, DEV_FALL_MM = 9.0, 14.0    # eğrilik düzeltme: plato yarıçapı ve kenar düşüşü (gerçek kafada kırılmasın)

# Plato şekilleri (çekirdek, düşüş) mm: RADII_MM'deki tek merkezli topun yerine geçer (araç keskinliği).
SHAPES_MM: dict[str, tuple[float, float]] = {"tip_projection": (6.0, 32.0), "radix": (5.0, 26.0)}
# Ağırlık alanını ağ üzerinde yumuşatma adımı (araç başına; make_tools.smooth). Dijkstra uzaklığı köşeden köşeye
# basamaklı: düşüş kuşağında tek kenarda ağırlık 0,2 atlayabiliyor (kırışık). Merkezler sonra yine tam 1.
# Yalnız kök ve supratip: 5 kafada en kötü 22,9 → 13,0° ve 15,7 → 10,1°. Genişlik araçlarında merkez ölçeklemesi
# (1'de kesme) yeni kırık açıyor; uç projeksiyonu/burun uzunluğu/kolumellada bölge burun deliğine giriyor: kapalı.
SMOOTH_ITERS: dict[str, int] = {"radix": 8, "supratip_break": 8}

# Araçlar arası bağlantı (klinik yumuşak doku davranışı). Her bağlantı ana aracın yer değiştirme alanına
# doğrusal olarak eklenir (değer × katsayı); kaydırıcı değeri = ölçülen sözleşmesi bozulmaz (ölçüm köşesi
# bağlantıdan etkilenmez). Gerekçe ve ölçümler: docs/progress/muharrem.md "araç bağlantıları".
COUPLING = {
    # Uç ↔ kanat (tüm araçlar; make_tools sonundaki kural): uç-kanat tabanı mesafesi 1 mm kısalınca her kanat
    # 0,33 mm dışa açılır (kanat boyu sabit). Uç çıkıklığı −4 mm'de mesafe −3,0 → kanat genişliği +2,0 mm.
    "tip_base_flare": 0.33,
    # Uç çıkıklığında supratip (septum açısı, uç kıkırdağı değil) ucu kısmen izler: uç öne çıkınca supratip
    # kırılması belirginleşir. 1 = tam izler (eski davranış 0,95).
    "projection_supratip": 0.5,
    # Uç daraltma (kubbe dikişleri) ucu biraz öne taşır: 1 mm daraltma → 0,25 mm çıkıklık.
    "width_projection": -0.25,
    # Kanat tabanı daralınca kanat lobülü de içe gelir (taban + lobül birlikte). Toplam takip ~0,25 → ~0,5.
    "base_lobule": 0.35,
    # Kolumella göstermede uç (pronasale) kolumellayı bu oranda izler (eski ~0,67).
    "columella_tip": 0.4,
    # Kemer → uç: sırt 1 mm inince uç 0,40 mm geri (sponsor referans videosu: oran −1,4…−7,35 mm boyunca sabit
    # 0,33 yatay sırt kayması = 0,40 × değer; septal açı ucun desteğidir, sırtla iner).
    "hump_tip": 0.40,
    # Supratip çukurunda uç ve altının izleme oranı (çukur septum açısında; eskiden uç ~0,7 oranında sürükleniyordu).
    "supratip_tip": 0.2,
}
ALAR_OWN = ("alar_base_width", "alar_flare", "deviation_correction")  # uç ↔ kanat kuralı dışı
HUMP_PEAK = 0.33     # kemer tepesinin kök→uç eksenindeki yeri (sponsor videosu 0,37; 0,33 profil farkı en az, kırık ≤ 10°)
LOBULE_MM = 22.0      # kanat lobülü bölgesi (alar_lateral çevresi, jeodezik)
SUPRATIP_RAMP = 2.0   # supratip rampasının boyu (uç→supratip yüksekliğinin katı)
TIP_LOBULE_MM = 16.0  # uç lobülü bölgesi (pronasale çevresi), kubbe dikişi bağlantısı için

RADII_MM = {
    # Araç keskinliği taraması (5 kafa: FLAME ortalama + 4 kişi; scripts/tool_sharpness.py ölçütü): yarıçap en büyük
    # yer değiştirmenin ~5-8 katı. Önceki değerler edge_graph 2× hatası yüzünden gerçekte yarı boydaydı.
    "dorsal_hump": 14, "tip_projection": 10, "tip_rotation": 36, "tip_width": 14, "alar_base_width": 20,
    "dorsal_width": 20, "radix": 12, "nasal_length": 40, "columella_show": 22, "alar_flare": 12,
    "deviation_correction": 30, "supratip_break": 26,
}


def dorsum_weights(P: np.ndarray, L: dict[str, int], sag_n: np.ndarray, lat_full: float = 4.0,
                   lat_zero_top: float = 12.0, lat_zero_bottom: float = 20.0, depth: float = 24.0,
                   peak: float | None = None):
    """Sırt kemeri bölgesi: top değil, sırt boyunca uzanan yumuşak şerit. → (köşeler, ağırlıklar, probe köşesi).

    Klinik hedef: kemer alma kökten uca düz, pürüzsüz sırt çizgisi; kesit oval kalır (ters-V olmaz).
    - Sırt boyunca: s = nasion→supratip ekseninde konum (0..1); sin²(π·u), uçlarda eğimi de 0.
    - Yanal: |x| ≤ lat_full tam, sonra cos² ile 0; sıfır sınırı kökte lat_zero_top, supratipte
      lat_zero_bottom (burun kökte dar; göz bölgesi korunur).
    - Derinlik: sırt çizgisinin depth/2 gerisine kadar tam, depth'te 0 (iç yüzey/yanak alınmaz).
    Ölçüm (scripts/tool_sharpness.py, gerçek kafa, −4 mm): komşu üçgen açısı artışı 41,5° → 11,5°,
    >10° kırılan kenar 32 → 5; göz bölgesi kayması 1,3 → 0,17 mm.
    """
    nas, st = P[L["nasion"]], P[L["supratip"]]
    axis = st - nas
    length = float(np.linalg.norm(axis))
    ax = axis / length
    s = ((P - nas) @ ax) / length
    line = nas + np.outer(np.clip(s, 0, 1) * length, ax)
    behind = (line - P) @ sag_n                                  # + : sırt çizgisinin gerisinde
    if peak is None:
        u = np.clip(s, 0, 1)                                     # nasion ve supratip sabit
        along = np.sin(np.pi * u) ** 2
    else:
        # Tepe kök→uç ekseninde `peak` konumunda (sponsor referansı: 0,37); kökte ve uçta 0, eğim de 0.
        prn = P[L["pronasale"]]
        sp = np.clip(((P - nas) @ (prn - nas)) / float((prn - nas) @ (prn - nas)), 0, 1)
        along = np.where(sp < peak, np.sin(0.5 * np.pi * sp / peak) ** 2,
                         np.cos(0.5 * np.pi * (sp - peak) / (1 - peak)) ** 2)
    x = np.abs(P[:, 0])
    zero = lat_zero_top + (lat_zero_bottom - lat_zero_top) * np.clip(s, 0, 1)
    q = np.clip((x - lat_full) / np.maximum(zero - lat_full, 1e-6), 0, 1)
    lat = np.cos(0.5 * np.pi * q) ** 2
    dz = np.clip(1 - (behind - 0.5 * depth) / (0.5 * depth), 0, 1)
    w = along * lat * dz * (P[:, 2] > nas[2] - 25)
    mid = np.flatnonzero((x < 2) & (w > 0))
    probe = int(mid[np.argmax(w[mid])]) if len(mid) else int(np.argmax(w))
    w = np.minimum(w / w[probe], 1.0)                            # sözleşme: probe köşesinde ağırlık 1
    idx = np.flatnonzero(w > 1e-3)
    return idx, w[idx], probe


def make_tools(P: np.ndarray, faces: np.ndarray, L: dict[str, int], radii: dict | None = None, mirror=None):
    """→ (tools, dorsum, sagittal_normal). P mm, kafa çerçevesi. mirror: ayna eşlemesi (yoksa mirror_map(P));
    sağ/sol ölçüm çiftleri ayna eşi seçilir (aynı yükseklik ve derinlik: genişlik değişimi = değer)."""
    R = RADII_MM | (radii or {})
    mirror = np.asarray(mirror if mirror is not None else mirror_map(P))
    g = edge_graph(P, faces)
    pos = lambda n: P[L[n]]  # noqa: E731
    lat = lambda side: P[L.get(f"alar_lateral_{side}", L[f"alar_crease_{side}"])]  # noqa: E731 — kanadın en yan noktası
    nas, prn, sn = pos("nasion"), pos("pronasale"), pos("subnasale")
    dorsum = unit(prn - nas)
    sag_n = unit(np.cross([1, 0, 0], dorsum))
    if sag_n[2] < 0:
        sag_n = -sag_n
    face_side = np.where(P[:, 2] > P[L["subnasale"], 2] - 25)[0]   # arka kafa aday değil
    tools = []

    n = len(P)
    ee = np.unique(np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1), axis=0)
    from scipy.sparse import coo_matrix

    adj = coo_matrix((np.ones(2 * len(ee)), (np.r_[ee[:, 0], ee[:, 1]], np.r_[ee[:, 1], ee[:, 0]])), shape=(n, n)).tocsr()
    deg = np.maximum(np.asarray(adj.sum(1)).ravel(), 1)

    def region(centers, r, min_count=12):
        """Jeodezik Wendland bölgesi. Seyrek ağda (FLAME burnu) yarıçap köşe sayısı yetene kadar büyür."""
        for _ in range(8):
            d = geodesic(g, centers, limit=r)
            w = wendland(d / r)
            idx = np.where(w > 1e-3)[0]
            if len(idx) >= min_count * len(centers):
                break
            r *= 1.25
        return idx, w[idx]

    def plateau(centers, tid):
        """Plato bölgesi: merkezlere jeodezik ≤ çekirdek tam 1 (rijit taşınır), sonraki düşüş kuşağında Wendland ile 0.
        Keskinlik ~ yer değiştirme / düşüş²: düşüş en büyük yer değiştirmenin birkaç katı tutulur (Muharrem'in ölçümü)."""
        core, fall = SHAPES_MM[tid]
        d = geodesic(g, centers, limit=core + fall)
        w = np.where(d <= core, 1.0, wendland((d - core) / fall))
        w[~np.isfinite(d)] = 0.0
        idx = np.where(w > 1e-3)[0]
        return idx, w[idx]

    def smooth(idx, w, centers, k):
        """Tembel Laplacian: w ← (w + komşu ortalaması)/2, k kez; bölge dışı 0 sabit. Sonra merkezler (ölçüm
        noktaları) yine tam 1 olacak biçimde ölçeklenir ve 1'de kesilir: kaydırıcı değeri = ölçülen korunur."""
        full = np.zeros(n)
        full[idx] = w
        inside = full > 0
        for _ in range(k):
            full = np.where(inside, 0.5 * (full + adj @ full / deg), 0.0)
        full = np.minimum(full / full[centers].min(), 1.0)
        keep = full[idx] > 1e-3
        return idx[keep], full[idx][keep]

    def reg(centers, tid):
        idx, w = plateau(centers, tid) if tid in SHAPES_MM else region(centers, R[tid])
        k = SMOOTH_ITERS.get(tid, 0)
        return smooth(idx, w, centers, k) if k else (idx, w)

    def add(tid, label, level, unit_, lo, hi, step, view, typ, idx, w, dirs=None,
            pivot=None, axis=None, probe=None):
        tools.append({
            "id": tid, "label": label, "level": level, "unit": unit_, "min": lo, "max": hi,
            "step": step, "view": view, "type": typ,
            "vertices": [int(i) for i in idx], "weights": [round(float(a), 4) for a in w],
            "directions": None if dirs is None else [r3(d) for d in dirs],
            "pivot": None if pivot is None else r3(pivot), "axis": axis, "probe": probe, "coupled": None,
        })

    lateral = lambda idx: [[0.5 * np.sign(P[i, 0]) if abs(P[i, 0]) > 1e-6 else 0.0, 0, 0] for i in idx]  # noqa: E731

    def ball(centers, r):
        """Tüm köşeler için jeodezik Wendland ağırlığı (n,)."""
        d = geodesic(g, centers, limit=r)
        w = wendland(d / r)
        w[~np.isfinite(d)] = 0.0
        return w

    def field(idx, w):
        out = np.zeros(n)
        out[idx] = w
        return out

    def compose(parts):
        """Yer değiştirme alanlarını topla: parts = [(ağırlık (n,), yön (n,3)|(3,), katsayı)].
        Ağırlık = parçaların en büyüğü (0-1, sözleşme), yön = toplam yer değiştirme / ağırlık."""
        D = np.zeros((n, 3))
        W = np.zeros(n)
        for w, d, c in parts:
            if not c:
                continue
            D += c * w[:, None] * np.broadcast_to(np.asarray(d, float), (n, 3))
            W = np.maximum(W, w)
        idx = np.flatnonzero((W > 1e-3) & (np.linalg.norm(D, axis=1) > 1e-6))
        return idx, W[idx], D[idx] / W[idx, None]

    def smoothstep(x):
        x = np.clip(x, 0, 1)
        return x * x * (3 - 2 * x)

    side = np.sign(P[:, 0])[:, None] * np.array([[1.0, 0, 0]])   # her köşe kendi yanına yanal birim
    lobule = ball([L.get("alar_lateral_l", L["alar_crease_l"]), L.get("alar_lateral_r", L["alar_crease_r"])],
                  LOBULE_MM)
    C = COUPLING

    # Supratip yükseklik rampası: uç hizasında 0, supratip hizasında ve üstünde 1 (uç altındaki köşeler 0).
    st_ramp = smoothstep((P[:, 1] - prn[1]) / max(SUPRATIP_RAMP * (P[L["supratip"], 1] - prn[1]), 1e-6))
    # Uç lobülü alanı (uç çıkıklığı aracı; kemer de ucu bununla taşır).
    idx, w = reg([L["pronasale"]], "tip_projection")
    wt = field(idx, w) * (1 - (1 - C["projection_supratip"]) * st_ramp)

    # Kemer: sırt şeridi (tepe kök→uç ekseninde HUMP_PEAK) + uç lobülü hump_tip oranında (sponsor referansı:
    # sırt inince septal açı, yani ucun desteği de iner; uç kemerin ~%40'ı kadar geri gelir). Ölçüm: tepe köşesinin
    # sırta dik mutlak inişi (eski "kök-uç doğrusuna uzaklık" uç oynayınca doğruyla birlikte kayıyordu).
    idx, w, hump = dorsum_weights(P, L, sag_n, peak=HUMP_PEAK)
    idx, w, dirs = compose([(field(idx, w), sag_n, 1.0), (wt, [0, 0, 1], C["hump_tip"])])
    k = int(np.flatnonzero(idx == hump)[0])
    dirs = dirs / float(w[k] * (dirs[k] @ sag_n))                 # tepe köşesinde sırta dik iniş = değer
    # Aralıklar brief'in "Burun araçları" tablosu (docs/council/00-brief.md; Vitest BRIEF_RANGES). Sponsor
    # sunumundaki kaydırıcı uçları (kemer −8,3, sırt genişliği ±3,7) brief'i aşıyor: kemer −8,3'te 3 kafada
    # 25-30° kırık, 54-71 kenar ("aralık sonunda bile anatomik olarak makul burun" kuralı). Görünümler sunumla aynı.
    add("dorsal_hump", "Burun sırtı kemeri", "temel", "mm", -4, 2, 0.1, "right90", "translate",
        idx, w, dirs,
        probe={"kind": "displacement_along", "vertex": hump, "direction": r3(sag_n)})

    idx = np.flatnonzero(wt > 1e-3)
    w = wt[idx]
    add("tip_projection", "Burun ucu çıkıklığı", "temel", "mm", -4, 4, 0.1, "right90", "translate",
        idx, w, [[0, 0, 1]] * len(idx),
        probe={"kind": "displacement_along", "vertex": L["pronasale"], "direction": [0, 0, 1]})

    pivot = (lat("l") + lat("r")) / 2
    pivot[1] = sn[1]
    idx, w = reg([L["pronasale"]], "tip_rotation")
    # Supratip (septum açısı) uç lobülüyle tam dönmez: uç çıkıklığındaki gibi kısmen izler (yoksa uç yukarı
    # dönünce supratip sırta ~4 mm gömülüyordu).
    wr = field(idx, w) * (1 - (1 - C["projection_supratip"]) * st_ramp)
    idx = np.flatnonzero(wr > 1e-3)
    w = wr[idx]
    add("tip_rotation", "Burun ucu kalkıklığı", "temel", "deg", -15, 15, 0.5, "right90", "rotate",
        idx, w, pivot=pivot, axis=[-1, 0, 0],
        probe={"kind": "angle_about_pivot", "vertex": L["pronasale"]})

    tw = 0.3 * abs(lat("l")[0] - lat("r")[0])
    tip_y = prn[1] - 0.15 * (prn[1] - sn[1])
    dl = nearest(P, [tw, tip_y, prn[2] - 4], face_side)
    dr = int(mirror[dl])
    def lateral_full(idx):
        d = np.zeros((n, 3))
        d[idx] = lateral(idx)
        return d

    idx, w = reg([dl, dr], "tip_width")
    idx, w, dirs = compose([(field(idx, w), lateral_full(idx), 1.0),
                            (ball([L["pronasale"]], TIP_LOBULE_MM), [0, 0, 1], C["width_projection"])])
    add("tip_width", "Burun ucu genişliği", "temel", "mm", -3, 1, 0.1, "bottom", "translate",
        idx, w, dirs, probe={"kind": "pair_distance", "vertices": [dl, dr]})

    al, ar = L["alar_crease_l"], L["alar_crease_r"]
    idx, w = reg([al, ar], "alar_base_width")
    wb = field(idx, w)
    # Lobül bağlantısı tabanın kendi ağırlığının tamamlayanıyla: oluk (ölçüm çifti, w = 1) bağlantıdan etkilenmez.
    idx, w, dirs = compose([(wb, lateral_full(idx), 1.0), (lobule * (1 - wb), 0.5 * side, C["base_lobule"])])
    add("alar_base_width", "Kanat tabanı genişliği", "temel", "mm", -4, 2, 0.1, "bottom", "translate",
        idx, w, dirs, probe={"kind": "pair_distance", "vertices": [al, ar]})

    rh = pos("rhinion")
    wl = nearest(P, [5, rh[1], rh[2] - 3], face_side)
    wr = int(mirror[wl])
    idx, w = reg([wl, wr], "dorsal_width")
    # Yanal itme burun orta hattından uzaklıkla doğrusal büyür (x ölçekleme; ARCHITECTURE §6: orta hat w≈0):
    # sabit ±0,5 iken orta hat köşeleri de 1,85 mm kayıyor, iki yan birbirine geçiyordu. Orta hat çiftin ortası
    # (gerçek yüz asimetrik, x=0 değil); ölçüm köşelerinde yön 0,5 kalır: ölçülen = değer. 3 kafada en büyük
    # açı artışı +2'de 7,5-8,7° → 6,6°, −2'de 12,0-13,1° → 11,2-12,4°; ±3,7'de kırık kenar 5-8 → 2.
    xm, xc = (P[wl, 0] + P[wr, 0]) / 2, max(abs(P[wl, 0] - P[wr, 0]) / 2, 1e-6)
    dw_dirs = [[0.5 * float(np.sign(P[i, 0] - xm)) * min(1.0, abs(P[i, 0] - xm) / xc), 0, 0] for i in idx]
    add("dorsal_width", "Burun sırtı genişliği", "temel", "mm", -2, 2, 0.1, "front", "translate",
        idx, w, dw_dirs, probe={"kind": "pair_distance", "vertices": [wl, wr]})

    idx, w = reg([L["nasion"]], "radix")
    add("radix", "Burun kökü", "ek", "mm", -3, 3, 0.1, "right90", "translate",
        idx, w, [[0, 0, 1]] * len(idx),
        probe={"kind": "displacement_along", "vertex": L["nasion"], "direction": [0, 0, 1]})

    idx, w = reg([L["pronasale"]], "nasal_length")
    add("nasal_length", "Burun uzunluğu", "ek", "mm", -5, 5, 0.1, "right90", "translate",
        idx, w, [dorsum] * len(idx),
        probe={"kind": "axis_length", "from": "nasion", "to": "pronasale"})

    col = L["columella"]
    idx, w = reg([col], "columella_show")
    wc = field(idx, w)
    d_ct = geodesic(g, [col], limit=60)[L["pronasale"]]
    if np.isfinite(d_ct) and wc[L["pronasale"]] > 1e-6:
        keep = min(1.0, C["columella_tip"] / wc[L["pronasale"]])     # uçta kalan oran
        wc *= 1 - (1 - keep) * ball([L["pronasale"]], 0.85 * d_ct)   # kolumellada (ölçüm) 0
    idx = np.flatnonzero(wc > 1e-3)
    w = wc[idx]
    add("columella_show", "Delikler arası köprü", "ek", "mm", -3, 3, 0.1, "right90", "translate",
        idx, w, [[0, -1, 0]] * len(idx),
        probe={"kind": "displacement_along", "vertex": col, "direction": [0, -1, 0]})

    a = lat("l")
    fl = nearest(P, [a[0] + 1, a[1] + 5, a[2] + 3], face_side)
    fr = int(mirror[fl])
    idx, w = reg([fl, fr], "alar_flare")
    add("alar_flare", "Kanat açıklığı", "ek", "mm", -2, 2, 0.1, "bottom", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [fl, fr]})

    # Plato: burun gövdesi (noktalara jeodezik ≤ DEV_CORE_MM) tam ağırlık 1, sonraki DEV_FALL_MM'de yumuşakça 0.
    # Tek merkezden Wendland iken yalnız 1 köşe tam ağırlıktaydı: %100'de asimetri yalnız %19 düzeliyordu (Talha).
    src = [L[k] for k in DEV_SOURCES if k in L]
    d = geodesic(g, src, limit=DEV_CORE_MM + DEV_FALL_MM)
    full = np.where(d <= DEV_CORE_MM, 1.0, wendland((d - DEV_CORE_MM) / DEV_FALL_MM))
    full[~np.isfinite(d)] = 0.0
    # Ağırlık ayna eşleriyle simetrik: p ve eşi aynı oranda hareket eder, %100'de tam simetri.
    full = (full + full[mirror]) / 2
    idx = np.where(full > 1e-3)[0]
    w = full[idx]
    add("deviation_correction", "Eğrilik düzeltme", "ek", "%", 0, 100, 1, "front", "symmetrize",
        idx, w, probe={"kind": "asymmetry"})

    st = L["supratip"]
    n_st = unit(sag_n + np.array([0, 0.2, 0]))
    idx, w = reg([st], "supratip_break")
    # Supratip çukuru septum açısında; uç (pronasale) ve altı yalnız supratip_tip oranında izler (eskiden ~0,7).
    ws = field(idx, w) * (C["supratip_tip"] + (1 - C["supratip_tip"]) * st_ramp)
    ws = np.minimum(ws / ws[st], 1.0)
    idx = np.flatnonzero(ws > 1e-3)
    w = ws[idx]
    add("supratip_break", "Uç üstü çukurluğu", "ek", "mm", -2, 2, 0.1, "right45", "translate",
        idx, w, [n_st] * len(idx),
        probe={"kind": "displacement_along", "vertex": st, "direction": r3(n_st)})

    # Uç ↔ kanat kuralı (tüm araçlar için tek fizik): kanat, uç lobülünü kanat tabanına bağlayan sabit boylu
    # kıkırdak/deri yayıdır. Bir araç uç ile kanat tabanı (oluk) arasındaki mesafeyi Δd kadar kısaltırsa kanat
    # yaya döner, dışa açılır; uzatırsa gerilir, daralır. Kanat lobülüne her yanda −k·Δd yanal kayma eklenir.
    # Kanadı kendisi tanımlayan araçlar (taban, açıklık, eğrilik) hariç. Doğrusal: dönme aracında da Δd'nin
    # aralık boyunca ortalama eğimi kullanılır (±15°'de iki yön farkı ~%15).
    crease_l, crease_r = L["alar_crease_l"], L["alar_crease_r"]

    def tip_base(Q):
        return 0.5 * (np.linalg.norm(Q[L["pronasale"]] - Q[crease_l]) + np.linalg.norm(Q[L["pronasale"]] - Q[crease_r]))

    d0 = tip_base(P)
    for t in tools:
        if t["id"] in ALAR_OWN:
            continue
        lo = tip_base(apply_tools_np(P, [t], {t["id"]: t["min"]}, mirror)) - d0
        hi = tip_base(apply_tools_np(P, [t], {t["id"]: t["max"]}, mirror)) - d0
        slope = (hi - lo) / (t["max"] - t["min"])                       # Δd / birim değer
        if max(abs(lo), abs(hi)) < 0.2:                                  # aralık boyunca 0,2 mm altı: etkisiz
            continue
        vec = -C["tip_base_flare"] * slope * lobule[:, None] * side
        keep = np.flatnonzero(np.abs(vec[:, 0]) > 1e-4)
        t["coupled"] = {"vertices": [int(i) for i in keep], "vectors": [r3(v) for v in vec[keep]],
                        "rule": "tip_base_flare", "per_unit_tip_base_mm": round(float(slope), 4)}
    return tools, dorsum, sag_n


# ---------------------------------------------------------------- ölçümler (measure.js ile aynı tanım)


def _angle(a, o, b):
    u, v = unit(a - o), unit(b - o)
    return math.degrees(math.acos(float(np.clip(np.dot(u, v), -1, 1))))


def measurements(P: np.ndarray, L: dict[str, int]) -> dict:
    p = lambda n: P[L[n]]  # noqa: E731
    al = (p("alar_crease_l") + p("alar_crease_r")) / 2
    return {
        # Alın-burun: glabella-nasion ile nasion-rhinion (sırt teğeti) arası (measure.js, ARCHITECTURE §8.7).
        "nasofrontal_deg": round(_angle(p("glabella"), p("nasion"), p("rhinion")), 1),
        "nasolabial_deg": round(_angle(p("columella"), p("subnasale"), p("labrale_superius")), 1),
        "goode_ratio": round(float((p("pronasale")[2] - al[2]) / np.linalg.norm(p("pronasale") - p("nasion"))), 3),
        "nasal_length_mm": round(float(np.linalg.norm(p("nasion") - p("subnasale"))), 1),
    }


# ---------------------------------------------------------------- doğrulama (noseTools.js ile aynı matematik)


def apply_tools_np(P: np.ndarray, tools: list[dict], values: dict, mirror=None) -> np.ndarray:
    """frontend/src/tools/noseTools.js applyTools'un numpy karşılığı (uç değer testleri için)."""
    out = P.astype(float).copy()
    for t in tools:
        v = float(np.clip(values.get(t["id"], 0.0), t["min"], t["max"]))
        if not v:
            continue
        idx, w = np.array(t["vertices"]), np.array(t["weights"])
        if t["type"] == "translate":
            out[idx] += v * w[:, None] * np.array(t["directions"])
        elif t["type"] == "rotate":
            k = unit(t["axis"])
            piv = np.array(t["pivot"])
            ang = np.radians(v * w)[:, None]
            p = P[idx] - piv
            kxp = np.cross(k, p)
            rot = p * np.cos(ang) + kxp * np.sin(ang) + k * (p @ k)[:, None] * (1 - np.cos(ang))
            out[idx] += rot - p
        elif t["type"] == "symmetrize" and mirror is not None:
            m = P[np.asarray(mirror)[idx]] * np.array([-1, 1, 1])
            out[idx] += (v / 100) * w[:, None] * (m - P[idx]) / 2
        cp = t.get("coupled")
        if cp:                                                           # bağlı bölge: değer × vektör (doğrusal)
            out[np.array(cp["vertices"])] += v * np.array(cp["vectors"])
    return out


def count_flipped(faces: np.ndarray, A: np.ndarray, B: np.ndarray) -> int:
    """Normali ters dönen üçgen sayısı (noseTools.js countFlippedTriangles ile aynı eşik)."""
    a0, a1, a2 = A[faces[:, 0]], A[faces[:, 1]], A[faces[:, 2]]
    n0 = np.cross(a1 - a0, a2 - a0)
    ok = np.linalg.norm(n0, axis=1) > 1e-6 * np.linalg.norm(a1 - a0, axis=1) * np.linalg.norm(a2 - a0, axis=1)
    b0, b1, b2 = B[faces[:, 0]], B[faces[:, 1]], B[faces[:, 2]]
    n1 = np.cross(b1 - b0, b2 - b0)
    return int(((n0 * n1).sum(1) <= 0)[ok].sum())


def extreme_flips(P: np.ndarray, faces: np.ndarray, tools: list[dict], mirror=None) -> dict:
    """Her araç tek başına min/max ve hepsi birlikte min/max: ters üçgen sayıları (yalnız > 0 olanlar)."""
    bad = {}
    for t in tools:
        for v in (t["min"], t["max"]):
            n = count_flipped(faces, P, apply_tools_np(P, tools, {t["id"]: v}, mirror))
            if n:
                bad[f"{t['id']}={v}"] = n
    for side in ("min", "max"):
        n = count_flipped(faces, P, apply_tools_np(P, tools, {t["id"]: t[side] for t in tools}, mirror))
        if n:
            bad[f"hepsi={side}"] = n
    return bad
