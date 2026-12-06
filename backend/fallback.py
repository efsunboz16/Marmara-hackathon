"""Level 0 (ARCHITECTURE §8.8): MediaPipe yüz ağı + ön fotoğraf dokusu → model.glb + meta.json + report.json.

FLAME hattı (pipeline.run_pipeline) hata verirse jobs.py bunu çalıştırır. FLAME'e bağımlı değildir.
Yalnız ön fotoğrafı kullanır. Sahip: Backend (Üye2).

Adımlar:
1. MediaPipe Face Landmarker ön fotoğrafta 478 nokta bulur (468 yüz + 10 iris).
2. Noktalar kanonik yüz modeline (cm, +X kişinin solu, +Y yukarı, +Z ileri) benzerlik dönüşümüyle
   hizalanır; ölçek iris çapından (11.7 mm) gelir.
3. Üçgenler `canonical_face_model.obj`'den (Apache-2.0); göz/ağız boşlukları kapatılır.
4. Doku: ön fotoğraf, noktaların görüntü konumu UV olarak (izdüşüm). GLB köşe sırası = topoloji sırası.
5. meta.json: §12.5 şeması, 12 araç MediaPipe köşe indeksleriyle.

CLI (API'siz deneme, backend klasöründe):
    python fallback.py --front foto.jpg --out out/
"""

from __future__ import annotations

import io
import json
import math
import threading
import time
from pathlib import Path
from typing import Callable

import numpy as np
import trimesh
from PIL import Image, ImageOps

MODELS = Path(__file__).resolve().parent / "models" / "mediapipe"
LANDMARKER_PATH = MODELS / "face_landmarker.task"
CANONICAL_PATH = MODELS / "canonical_face_model.obj"

IRIS_MM = 11.7
N_FACE = 468
TEX_MAX = 2048

# MediaPipe yüz ağı indeksleri (kanonik modelde doğrulandı; -X = kişinin sağı)
MP = {
    "glabella": 9, "nasion": 168, "rhinion": 197, "supratip": 5, "columella": 94,
    "subnasale": 2, "labrale_superius": 0,
    "alar_crease_l": 358, "alar_crease_r": 129,
    "eye_outer_r": 33, "eye_outer_l": 263, "eye_inner_r": 133, "eye_inner_l": 362,
}
TIP_CANDIDATES = [4, 1, 5, 19]          # pronasale: bunlardan en önde (+Z) olan
IRIS_R = (468, [469, 470, 471, 472])    # kişinin sağ irisi: merkez, çevre
IRIS_L = (473, [474, 475, 476, 477])

VIEWS = {
    "front": {"azimuth_deg": 0, "elevation_deg": 0},
    "right45": {"azimuth_deg": 45, "elevation_deg": 0},
    "right90": {"azimuth_deg": 90, "elevation_deg": 0},
    "left45": {"azimuth_deg": -45, "elevation_deg": 0},
    "left90": {"azimuth_deg": -90, "elevation_deg": 0},
    "bottom": {"azimuth_deg": 0, "elevation_deg": -65},
}


class NoFace(Exception):
    """Ön fotoğrafta yüz bulunamadı (API kodu NO_FACE)."""


# ---------------------------------------------------------------- kanonik model (bir kez yüklenir)
_canon: tuple[np.ndarray, np.ndarray, list[int]] | None = None
_canon_lock = threading.Lock()


def _boundary_loops(faces: np.ndarray) -> list[list[int]]:
    """Tek yüze ait kenarlardan kapalı sınır döngüleri."""
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    uniq, counts = np.unique(edges, axis=0, return_counts=True)
    nxt: dict[int, list[int]] = {}
    for a, b in uniq[counts == 1]:
        nxt.setdefault(int(a), []).append(int(b))
        nxt.setdefault(int(b), []).append(int(a))
    loops, seen = [], set()
    for start in nxt:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            cand = [n for n in nxt[cur] if n != prev and (n not in seen or (n == start and len(loop) > 2))]
            if not cand:
                break
            prev, cur = cur, cand[0]
            if cur == start:
                break
            loop.append(cur)
            seen.add(cur)
        loops.append(loop)
    return loops


def _fill_inner_holes(V: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """En büyük döngü (yüzün dış sınırı) hariç tüm boşlukları (gözler, ağız) yelpaze üçgenlerle kapatır."""
    loops = sorted(_boundary_loops(faces), key=len)
    new = []
    for loop in loops[:-1]:
        for k in range(1, len(loop) - 1):
            tri = [loop[0], loop[k], loop[k + 1]]
            n = np.cross(V[tri[1]] - V[tri[0]], V[tri[2]] - V[tri[0]])
            new.append(tri if n[2] >= 0 else tri[::-1])     # ön yüze (+Z) baksın
    return np.vstack([faces, np.array(new, dtype=faces.dtype)]) if new else faces


def load_canonical() -> tuple[np.ndarray, np.ndarray, list[int]]:
    """(köşeler mm [468,3], üçgenler [F,3], ayna eşlemesi [468])."""
    global _canon
    with _canon_lock:
        if _canon is None:
            if not CANONICAL_PATH.exists():
                raise FileNotFoundError(f"{CANONICAL_PATH} yok; scripts/download_models.ps1 çalıştırın")
            V, F = [], []
            for line in CANONICAL_PATH.read_text().splitlines():
                p = line.split()
                if not p:
                    continue
                if p[0] == "v":
                    V.append([float(x) for x in p[1:4]])
                elif p[0] == "f":
                    F.append([int(x.split("/")[0]) - 1 for x in p[1:4]])
            V = np.array(V) * 10.0                       # cm → mm
            F = np.array(F, dtype=np.int64)
            tri = V[F]
            normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            if normals[:, 2].mean() < 0:                 # yüz +Z'ye baksın
                F = F[:, ::-1]
            F = _fill_inner_holes(V, F)
            mirrored = V * np.array([-1, 1, 1])
            mirror = [int(np.argmin(np.linalg.norm(V - m, axis=1))) for m in mirrored]
            _canon = (V, F, mirror)
        return _canon


# ---------------------------------------------------------------- tespit
_landmarker = None
_lm_lock = threading.Lock()


def detect_landmarks(rgb: np.ndarray) -> np.ndarray:
    """RGB görüntü → [478,3] piksel cinsinden (x, y, z·W). Yüz yoksa NoFace."""
    global _landmarker
    import mediapipe as mp  # noqa: PLC0415 — yavaş import, yalnız level 0'da

    with _lm_lock:
        if _landmarker is None:
            if not LANDMARKER_PATH.exists():
                raise FileNotFoundError(f"{LANDMARKER_PATH} yok; scripts/download_models.ps1 çalıştırın")
            opts = mp.tasks.vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(LANDMARKER_PATH)),
                running_mode=mp.tasks.vision.RunningMode.IMAGE,
                num_faces=1,
            )
            _landmarker = mp.tasks.vision.FaceLandmarker.create_from_options(opts)
        res = _landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    if not res.face_landmarks:
        raise NoFace("Ön fotoğrafta yüz bulunamadı.")
    h, w = rgb.shape[:2]
    return np.array([[p.x * w, p.y * h, p.z * w] for p in res.face_landmarks[0]], dtype=np.float64)


# ---------------------------------------------------------------- geometri
def umeyama(src: np.ndarray, dst: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    """dst ≈ s·R·src + t (benzerlik dönüşümü, en küçük kareler)."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    U, S, Vt = np.linalg.svd(xd.T @ xs / len(src))
    D = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    s = float(np.trace(np.diag(S) @ D) / (xs ** 2).sum(1).mean())
    return s, R, mu_d - s * R @ mu_s


def iris_diameter_px(lm: np.ndarray) -> float:
    ds = []
    for c, ring in (IRIS_R, IRIS_L):
        if len(lm) > max(ring):
            ds.append(2 * np.linalg.norm(lm[ring, :2] - lm[c, :2], axis=1).mean())
    return float(np.mean(ds)) if ds else float("nan")


def align_to_head_frame(lm_px: np.ndarray, canon: np.ndarray) -> tuple[np.ndarray, dict]:
    """Görüntü noktaları → kafa çerçevesinde mm (yalnız 468 yüz köşesi) + ölçek bilgisi."""
    P = lm_px[:N_FACE] * np.array([1.0, -1.0, -1.0])     # görüntü y aşağı, z kameraya doğru eksi
    s, R, t = umeyama(P, canon)
    aligned = (s * (R @ P.T)).T + t
    iris_px = iris_diameter_px(lm_px)
    k, method = 1.0, "canonical"
    if np.isfinite(iris_px) and iris_px > 0:
        k_raw = IRIS_MM / (iris_px * s)
        k = float(np.clip(k_raw, 0.8, 1.25))           # uç değerde kanonik ölçeğe yakın kal
        method = "iris" if k == k_raw else "iris_clipped"
    origin = canon.mean(0)
    aligned = origin + k * (aligned - origin)
    return aligned, {"method": method, "iris_mm": IRIS_MM, "iris_px": round(iris_px, 2),
                     "factor": round(k, 4)}


# ---------------------------------------------------------------- araçlar (§7, MediaPipe indeksleriyle)
def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _r3(v) -> list[float]:
    return [round(float(a), 3) for a in v]


def _wendland(q: np.ndarray) -> np.ndarray:
    q = np.clip(q, 0, 1)
    return (1 - q) ** 4 * (4 * q + 1)


def make_tools(P: np.ndarray, L: dict[str, int]) -> tuple[list[dict], np.ndarray, np.ndarray]:
    pos = lambda n: P[L[n]]  # noqa: E731
    nas, prn, sn = pos("nasion"), pos("pronasale"), pos("subnasale")
    al_l, al_r = pos("alar_crease_l"), pos("alar_crease_r")
    dorsum = _unit(prn - nas)
    sag_n = _unit(np.cross([1, 0, 0], dorsum))
    if sag_n[2] < 0:
        sag_n = -sag_n
    half = abs(al_l[0] - al_r[0]) / 2
    # Burun bölgesi: ağırlıklar dudağa ve yanağa taşmasın
    nose = ((P[:, 1] <= nas[1] + 4) & (P[:, 1] >= sn[1] - 2) & (np.abs(P[:, 0]) <= half + 6)).astype(float)
    nose_idx = np.where(nose > 0)[0]

    def nearest(x, y):
        d = (P[nose_idx, 0] - x) ** 2 + (P[nose_idx, 1] - y) ** 2
        return int(nose_idx[np.argmin(d)])

    def ball(centers, r):
        d = np.min([np.linalg.norm(P - P[c], axis=1) for c in centers], axis=0)
        w = _wendland(d / r) * nose
        idx = np.where(w > 1e-3)[0]
        return idx, w[idx]

    lateral = lambda idx: [[0.5 * float(np.sign(P[i, 0])), 0.0, 0.0] for i in idx]  # noqa: E731
    tools: list[dict] = []

    def add(tid, label, level, unit_, lo, hi, step, view, typ, idx, w, dirs=None,
            pivot=None, axis=None, probe=None):
        tools.append({
            "id": tid, "label": label, "level": level, "unit": unit_, "min": lo, "max": hi,
            "step": step, "view": view, "type": typ,
            "vertices": [int(i) for i in idx], "weights": [round(float(a), 4) for a in w],
            "directions": None if dirs is None else [_r3(d) for d in dirs],
            "pivot": None if pivot is None else _r3(pivot), "axis": axis, "probe": probe,
        })

    hump = L["rhinion"]
    idx, w = ball([hump], 14)
    add("dorsal_hump", "Burun sırtı kemeri", "temel", "mm", -4, 2, 0.1, "right90", "translate",
        idx, w, [sag_n] * len(idx),
        probe={"kind": "point_line_distance", "vertex": hump, "line": ["nasion", "pronasale"]})

    idx, w = ball([L["pronasale"]], 10)
    add("tip_projection", "Burun ucu çıkıklığı", "temel", "mm", -4, 4, 0.1, "right90", "translate",
        idx, w, [[0, 0, 1]] * len(idx),
        probe={"kind": "displacement_along", "vertex": L["pronasale"], "direction": [0, 0, 1]})

    pivot = (al_l + al_r) / 2
    pivot[1] = sn[1]
    # Uç lobülü + kolumellanın bir kısmı döner. Yalnız uç topu (12 mm) kolumellaya (uçtan ~18 mm) ulaşmıyordu:
    # burun-dudak açısı ±15°'de hiç değişmiyordu. Kolumella subnazaleye ~4,5 mm yakın: tam ağırlıkta açı −47/+36°
    # sıçrıyordu. 0,3 ağırlık + 14 mm uç topu: 3 kişide −16/+14-15° (FLAME hattı ±16°), ters üçgen 0 (önce 0-2).
    i_tip, w_tip = ball([L["pronasale"]], 14)
    i_col, w_col = ball([L["columella"]], 6)
    full = np.zeros(len(P))
    full[i_tip] = w_tip
    full[i_col] = np.maximum(full[i_col], 0.3 * w_col)
    idx = np.where(full > 1e-3)[0]
    w = full[idx]
    add("tip_rotation", "Burun ucu kalkıklığı", "temel", "deg", -15, 15, 0.5, "right90", "rotate",
        idx, w, pivot=pivot, axis=[-1, 0, 0],
        probe={"kind": "angle_about_pivot", "vertex": L["pronasale"]})

    dl, dr = nearest(0.35 * half, prn[1]), nearest(-0.35 * half, prn[1])
    idx, w = ball([dl, dr], 7)
    add("tip_width", "Burun ucu genişliği", "temel", "mm", -3, 1, 0.1, "bottom", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [dl, dr]})

    idx, w = ball([L["alar_crease_l"], L["alar_crease_r"]], 9)
    add("alar_base_width", "Kanat tabanı genişliği", "temel", "mm", -4, 2, 0.1, "bottom", "translate",
        idx, w, lateral(idx),
        probe={"kind": "pair_distance", "vertices": [L["alar_crease_l"], L["alar_crease_r"]]})

    ry = P[L["rhinion"], 1]
    wl, wr = nearest(0.3 * half, ry), nearest(-0.3 * half, ry)
    idx, w = ball([wl, wr], 8)
    add("dorsal_width", "Burun sırtı genişliği", "temel", "mm", -2, 2, 0.1, "front", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [wl, wr]})

    idx, w = ball([L["nasion"]], 12)
    add("radix", "Burun kökü", "ek", "mm", -3, 3, 0.1, "right90", "translate",
        idx, w, [[0, 0, 1]] * len(idx),
        probe={"kind": "displacement_along", "vertex": L["nasion"], "direction": [0, 0, 1]})

    idx, w = ball([L["pronasale"]], 14)
    add("nasal_length", "Burun uzunluğu", "ek", "mm", -5, 5, 0.1, "right90", "translate",
        idx, w, [dorsum] * len(idx),
        probe={"kind": "axis_length", "from": "nasion", "to": "pronasale"})

    col = L["columella"]
    idx, w = ball([col], 6)
    add("columella_show", "Delikler arası köprü", "ek", "mm", -3, 3, 0.1, "right90", "translate",
        idx, w, [[0, -1, 0]] * len(idx),
        probe={"kind": "displacement_along", "vertex": col, "direction": [0, -1, 0]})

    fy = (prn[1] + al_l[1]) / 2
    fl, fr = nearest(0.95 * half, fy), nearest(-0.95 * half, fy)
    idx, w = ball([fl, fr], 7)
    add("alar_flare", "Kanat açıklığı", "ek", "mm", -2, 2, 0.1, "bottom", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [fl, fr]})

    idx, w = ball([nearest(0, (nas[1] + prn[1]) / 2)], 30)
    add("deviation_correction", "Eğrilik düzeltme", "ek", "%", 0, 100, 1, "front", "symmetrize",
        idx, w, probe={"kind": "asymmetry"})

    st = L["supratip"]
    n_st = _unit(sag_n + np.array([0, 0.2, 0]))
    idx, w = ball([st], 6)
    add("supratip_break", "Uç üstü çukurluğu", "ek", "mm", -2, 2, 0.1, "right45", "translate",
        idx, w, [n_st] * len(idx),
        probe={"kind": "displacement_along", "vertex": st, "direction": _r3(n_st)})
    return tools, dorsum, sag_n


def _angle(a, o, b) -> float:
    u, v = _unit(a - o), _unit(b - o)
    return math.degrees(math.acos(float(np.clip(np.dot(u, v), -1, 1))))


def measurements(P: np.ndarray, L: dict[str, int]) -> dict:
    p = lambda n: P[L[n]]  # noqa: E731
    al = (p("alar_crease_l") + p("alar_crease_r")) / 2
    return {
        # Alın-burun: glabella-nasion ile nasion-rhinion (sırt teğeti); pipeline/tools.py ve measure.js ile aynı.
        "nasofrontal_deg": round(_angle(p("glabella"), p("nasion"), p("rhinion")), 1),
        "nasolabial_deg": round(_angle(p("columella"), p("subnasale"), p("labrale_superius")), 1),
        "goode_ratio": round(float((p("pronasale")[2] - al[2]) / np.linalg.norm(p("pronasale") - p("nasion"))), 3),
        "nasal_length_mm": round(float(np.linalg.norm(p("nasion") - p("subnasale"))), 1),
    }


# ---------------------------------------------------------------- doku + yazım
def load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(ImageOps.exif_transpose(im).convert("RGB"))


def project_texture(rgb: np.ndarray, lm_px: np.ndarray) -> tuple[Image.Image, np.ndarray]:
    """Yüz çevresini kırpar; UV = noktaların kırpılmış görüntüdeki konumu (v yukarı)."""
    h, w = rgb.shape[:2]
    xy = lm_px[:N_FACE, :2]
    lo, hi = xy.min(0), xy.max(0)
    pad = 0.08 * (hi - lo)
    x0, y0 = np.floor(np.maximum(lo - pad, 0)).astype(int)
    x1, y1 = np.ceil(np.minimum(hi + pad, [w, h])).astype(int)
    crop = Image.fromarray(rgb[y0:y1, x0:x1])
    cw, ch = crop.size
    sc = min(1.0, TEX_MAX / max(cw, ch))
    if sc < 1.0:
        crop = crop.resize((max(1, round(cw * sc)), max(1, round(ch * sc))), Image.LANCZOS)
    buf = io.BytesIO()                                   # GLB'ye JPEG gömülür (PNG'nin ~1/5'i)
    crop.save(buf, "JPEG", quality=90)
    buf.seek(0)
    u = (xy[:, 0] - x0) / (x1 - x0)
    v = 1.0 - (xy[:, 1] - y0) / (y1 - y0)
    return Image.open(buf), np.stack([u, v], 1)


def build_level0(rgb: np.ndarray, lm_px: np.ndarray, out_dir: Path, job_id: str = "") -> dict:
    """Tespit edilmiş noktalardan GLB + meta + report yazar. Dönüş: ek bilgiler."""
    canon, faces, mirror = load_canonical()
    P, scale = align_to_head_frame(lm_px, canon)
    tex, uv = project_texture(rgb, lm_px)

    V = P / 1000.0                                       # GLB metre
    mesh = trimesh.Trimesh(vertices=V, faces=faces,
                           visual=trimesh.visual.TextureVisuals(uv=uv, material=trimesh.visual.material.PBRMaterial(
                               baseColorTexture=tex, baseColorFactor=[255, 255, 255, 255],   # 0,4 değil
                               metallicFactor=0.0, roughnessFactor=1.0)), process=False)
    out_dir.mkdir(parents=True, exist_ok=True)
    glb = out_dir / "model.glb"
    glb.write_bytes(mesh.export(file_type="glb"))

    L = dict(MP)
    L["pronasale"] = max(TIP_CANDIDATES, key=lambda i: P[i, 2])
    L = {k: v for k, v in L.items() if not k.startswith("eye_")}
    tools, dorsum, sag_n = make_tools(P, L)

    ext = P.max(0) - P.min(0)
    center = (P.max(0) + P.min(0)) / 2
    distance = (ext[1] / 2 * 1.35) / math.tan(math.radians(7.5))
    ic = float(np.linalg.norm(P[MP["eye_inner_l"]] - P[MP["eye_inner_r"]]))
    oc = float(np.linalg.norm(P[MP["eye_outer_l"]] - P[MP["eye_outer_r"]]))
    meta = {
        "schema": "prosicht.meta/1",
        "job_id": job_id,
        "level": "fallback",
        "units": {"glb": "m", "meta": "mm"},
        "frame": {"axes": "+X kişinin solu, +Y yukarı, +Z ileri", "aligned_to": "mediapipe_canonical",
                  "origin": "mediapipe_canonical"},
        "scale": {"method": scale["method"], "iris_mm": IRIS_MM, "uncertainty_pct": 8.0,
                  "checks": {"intercanthal_mm": round(ic, 1), "outer_canthal_mm": round(oc, 1),
                             "iris_px": scale["iris_px"]}},
        "topology": {"name": "mediapipe_face_468", "n_vertices": N_FACE, "glb_to_topo": list(range(N_FACE))},
        "mirror": mirror,
        "landmarks": {k: {"v": int(v), "pos": _r3(P[v])} for k, v in L.items()},
        "nose_frame": {"x": [1, 0, 0], "dorsum": _r3(dorsum), "sagittal_normal": _r3(sag_n)},
        "midline_chain": [L[k] for k in ("glabella", "nasion", "rhinion", "pronasale", "subnasale",
                                         "labrale_superius")],
        "tools": tools,
        "views": VIEWS,
        "camera": {"fov_deg": 15, "target": _r3(center), "distance_mm": round(distance)},
        "input_cameras": [],
        "measurements_before": measurements(P, L),
        "timings": {},
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")),
                                       encoding="utf-8")
    report = {
        "level": "fallback",
        "landmark_err_px": None,
        "silhouette_iou": None,
        "nose_profile_err_mm": None,
        "scale_uncertainty_pct": 8.0,
        "nose_refine_accepted": False,
        "note": "Level 0: yalnız ön fotoğraf; profil ve kafa arkası yok.",
    }
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"scale": scale, "n_tools": len(tools)}


SKIP_KEYS = ("video", "video_frames")


def _candidates(inputs: dict) -> list[tuple[str, Path]]:
    """Ön dışındaki aday fotoğraflar: etiketsizler, 45'ler, kalan yuvalar; profiller en sonda."""
    out: list[tuple[str, Path]] = []
    for k, v in inputs.items():
        if k in SKIP_KEYS or k == "front" or v is None:
            continue
        if k == "photos":
            out += [(Path(p).name, Path(p)) for p in v]
        elif isinstance(v, (str, Path)):
            out.append((k, Path(v)))
    order = {"right45": 1, "left45": 1, "right90": 3, "left90": 3}
    return sorted(out, key=lambda kv: order.get(kv[0], 2))


def _asymmetry(lm: np.ndarray) -> float:
    """Yandan bakışın kaba ölçüsü: burun ucu (1) iki yanak kenarının (234, 454) ortasından ne kadar kayık."""
    xl, xr, xn = lm[234, 0], lm[454, 0], lm[1, 0]
    return abs((xn - xl) - (xr - xn)) / max(abs(xr - xl), 1e-6)


def _pick_face(inputs: dict) -> tuple[str, np.ndarray, np.ndarray, list[dict]]:
    """Level 0'ın kullanacağı yüz: önce `front`; o yoksa ya da orada yüz bulunamazsa öteki fotoğraflardan (180°
    çevrilmişler dahil) en önden olanı. Hiçbirinde yüz yoksa NoFace (#67: etiketsiz yüklemede ön fotoğrafta yüz
    bulunamayınca yedek hat da düşüyordu)."""
    if inputs.get("front") is not None:
        rgb = load_rgb(inputs["front"])
        try:
            return "front", rgb, detect_landmarks(rgb), []
        except NoFace:
            pass
    best = None
    for name, path in _candidates(inputs):
        try:
            rgb0 = load_rgb(path)
        except Exception:  # noqa: BLE001 — açılamayan dosya aday değil
            continue
        for rgb in (rgb0, np.ascontiguousarray(rgb0[::-1, ::-1])):
            try:
                lm = detect_landmarks(rgb)
            except NoFace:
                continue
            a = _asymmetry(lm)
            if best is None or a < best[0]:
                best = (a, name, rgb, lm)
            break
    if best is None:
        raise NoFace("Fotoğrafların hiçbirinde yüz bulunamadı.")
    msg = ("Ön fotoğraf yok." if inputs.get("front") is None else "Ön fotoğrafta yüz bulunamadı.")
    return best[1], best[2], best[3], [{"code": "FALLBACK_FRONT_SWITCHED", "severity": "info",
                                        "message": f"{msg} Basit model en önden görünen başka bir fotoğraftan kuruldu."}]


def run_level0(
    inputs: dict[str, Path],
    out_dir: Path,
    options: dict | None = None,
    on_stage: Callable[[str, float], None] = lambda s, p: None,
) -> dict:
    """run_pipeline ile aynı dönüş şekli. Yüz yoksa NoFace."""
    out_dir = Path(out_dir)
    t0 = time.perf_counter()
    on_stage("fallback", 0.5)
    used, rgb, lm, pick_warn = _pick_face(inputs)
    t_det = time.perf_counter()
    info = build_level0(rgb, lm, out_dir, job_id=out_dir.name.removesuffix(".tmp"))
    t_end = time.perf_counter()
    on_stage("fallback", 0.95)
    warnings = [{"code": "FALLBACK_LEVEL0", "severity": "warning",
                 "message": "Tam model üretilemedi; yalnız ön fotoğraftan basit yüz modeli gösteriliyor."}] + pick_warn
    if info["scale"]["method"] != "iris":
        warnings.append({"code": "SCALE_UNCERTAIN", "severity": "warning",
                         "message": "İris ölçeği güvenilir değil; mm değerleri yaklaşık."})
    return {
        "level": "fallback",
        "glb": out_dir / "model.glb",
        "meta": out_dir / "meta.json",
        "report": out_dir / "report.json",
        "timings": {"fallback_detect_s": round(t_det - t0, 3), "fallback_build_s": round(t_end - t_det, 3)},
        "warnings": warnings,
        "slots_used": {"front": used},
    }


def _cli() -> None:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(description="Level 0 modelini ön fotoğraftan üretir.")
    ap.add_argument("--front", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    t = time.perf_counter()
    res = run_level0({"front": a.front}, a.out, {}, lambda s, p: print(f"[{p:4.0%}] {s}"))
    print(json.dumps({k: str(v) if isinstance(v, Path) else v for k, v in res.items()}, ensure_ascii=False, indent=2))
    print(f"toplam {time.perf_counter() - t:.2f} sn")


if __name__ == "__main__":
    _cli()
