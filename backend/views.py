"""Açısız fotoğraflar → görünümler (GOREVLER §9 görev 1, taslak sözleşme §9.1). Sahip: Backend (Üye2).

Kullanıcı 1-24 fotoğrafı açı etiketi olmadan yükler (`photos`). Her fotoğrafta:
  - yüz bulunursa MediaPipe ile yaw/pitch/roll → kind "face";
  - bulunmazsa kişi maskesinin baş bandında, başın orta çizgisinin iki yanındaki ten pikseli payı → profil
    yönü (yüz tarafı ten, kafa arkası saç) → kind "silhouette". Ten payı düşükse arka/üst fotoğrafı.
Bugünkü hat (pipeline/real.py) adlandırılmış yuvalar bekler (front, right45, left45, right90, left90): her yuvaya
hedef açıya en yakın fotoğraf atanır; elle verilen yuva her zaman önceliklidir. Yuvaya atanmayanlar
`inputs["photos"]` ile hatta gider (N görünümlü hat, pipeline/views.classify): atananlar yuva adıyla ipucu olur,
böylece hiçbir fotoğraf hatta iki kez girmez. Level 0 ve mock hat yalnız yuvaları kullanır.

Geliştirme seti (5 kişi + Talha'nın 10 açılı seti, 5 Ara): ön/45° 15/15 doğru yuva; profillerde yüz 11/12'de
bulunamıyor, ten payıyla profil yönü 12/12 doğru; gerçek 90° MediaPipe'ta 61° ölçülebiliyor (PROFILE_MIN).
Kural (AGENTS.md): right45/right90 = kişinin SAĞ tarafı görünür (kişi başını kendi soluna çevirmiş).
Görüntü saklanmaz, loglanmaz; yalnız açı sayıları iş durumunda döner.
"""

from __future__ import annotations

import re
import threading
from pathlib import Path

import numpy as np

from errors import ApiError
from quality import PHOTO_SLOTS

MAX_PHOTOS = 24
MAX_TOTAL_BYTES = 300 * 1024 * 1024   # bütün photos toplamı (bellek)
PHOTO_KEY = re.compile(r"^p\d{2}$")      # iş klasöründe photos[i] → p00, p01, …
FRONT_MAX = 20.0      # |yaw| ≤ bu → ön adayı
PROFILE_MIN = 58.0    # |yaw| ≥ bu → profil adayı (MediaPipe gerçek 90°'yi ~61° ölçebiliyor)
PITCH_MAX = 25.0      # |pitch| büyükse üst/alt fotoğrafı: bugünkü hatta yuvaya girmez
SKIN_MIN = 0.35       # yüzsüz fotoğrafta baş bandının en az bu kadarı ten değilse arka/üst
SIDE_MARGIN = 0.04    # ten payı 0,5 ± bu aralığındaysa profil yönü belirsiz
SIL_PROFILE_SCORE = 20.0   # yüzsüz profilin yuva puanı (derece cinsinden "90°'den uzaklık" karşılığı)

class BadPhoto(ValueError):
    """Fotoğraf çözülemedi (bozuk dosya / HEIC). Yalnız bu atlanır; model hatası işi PIPELINE_FAILED yapar."""


_SEG = None
_SEG_LOCK = threading.RLock()     # _segmenter() kilit içinden de çağrılır


def _segmenter():
    global _SEG
    with _SEG_LOCK:
        if _SEG is None:
            from pipeline.profile import Segmenter   # noqa: PLC0415 — MediaPipe yalnız gerekince

            _SEG = Segmenter()
        return _SEG


def headpose_available() -> bool:
    """WHENet baş pozu (pipeline.headpose) kullanılabilir mi: model dosyası + ai-edge-litert. Yüklemez, yalnız bakar.
    Yoksa hat yüzsüz fotoğrafları (arka, MediaPipe'ın bulamadığı profil) önselsiz siluetle konumlar; poz kayabilir."""
    import importlib.util  # noqa: PLC0415

    from pipeline.headpose import WHENET   # noqa: PLC0415 — yalnız numpy içe aktarır

    return WHENET.exists() and importlib.util.find_spec("ai_edge_litert") is not None


def _right_sign() -> float:
    from pipeline.real import RIGHT_YAW_SIGN   # noqa: PLC0415

    return float(RIGHT_YAW_SIGN)


def silhouette_side(rgb: np.ndarray) -> tuple[str | None, float, float | None]:
    """Yüzsüz fotoğraf → (yön, sağ yarıdaki ten payı, baş bandındaki ten oranı; kişi yoksa None).
    yön: "right" (kişinin sağ yanı görünür), "left", ya da None (arka/üst ya da belirsiz)."""
    import cv2   # noqa: PLC0415

    from pipeline.profile import largest_component   # noqa: PLC0415

    with _SEG_LOCK:
        conf = _segmenter().person_mask(rgb)
    m = largest_component(conf > 0.5)
    rows = np.flatnonzero(m.any(1))
    if len(rows) < 20:                                   # kişi yok: arka da sayılmaz
        return None, 0.5, None
    top = int(rows[0])
    widths = m.sum(1)
    w_head = float(np.median(widths[top + 5: top + max(10, int(0.15 * (rows[-1] - top)))]))
    h = 1.45 * w_head                                   # baş yüksekliği ≈ genişlik × 1,45
    y0, y1 = int(top + 0.25 * h), int(min(top + 0.75 * h, m.shape[0]))
    ycc = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb)
    skin = ((ycc[..., 1] >= 133) & (ycc[..., 1] <= 175) & (ycc[..., 2] >= 77) & (ycc[..., 2] <= 130)
            & (ycc[..., 0] > 40))
    r = l = 0
    for y in range(y0, y1):
        xs = np.flatnonzero(m[y])
        if len(xs) < 5:
            continue
        c = 0.5 * (xs.min() + xs.max())
        sk = skin[y, xs]
        r += int(sk[xs > c].sum())
        l += int(sk[xs < c].sum())
    band = int(m[y0:y1].sum())
    frac = (r + l) / max(band, 1)
    share = r / max(r + l, 1)
    if frac < SKIN_MIN or abs(share - 0.5) < SIDE_MARGIN:
        return None, round(share, 3), round(frac, 3)
    # Görüntüde yüz sağa bakıyorsa (ten sağ yarıda) kişinin sağ yanı görünür (devset: *_90_sag 5/5)
    return ("right" if share > 0.5 else "left"), round(share, 3), round(frac, 3)


def measure_photo(path: Path) -> dict:
    """Bir fotoğrafın açısı. Yüz yoksa siluetten profil yönü."""
    from pipeline.landmarks import load_image   # noqa: PLC0415
    from quality import _LMK_LOCK, _landmarker   # noqa: PLC0415

    try:
        rgb, _ = load_image(path)
    except Exception as exc:  # noqa: BLE001 — PIL/EXIF çözme hataları; model hatası buraya girmez
        raise BadPhoto(str(exc)) from exc
    with _LMK_LOCK:
        det = _landmarker().detect(rgb)
    if det is not None:
        return {"kind": "face", "yaw_deg": round(det.yaw_deg, 1), "pitch_deg": round(det.pitch_deg, 1),
                "roll_deg": round(det.roll_deg, 1), "side": None}
    side, _, frac = silhouette_side(rgb)
    return {"kind": "silhouette", "yaw_deg": None, "pitch_deg": None, "roll_deg": None, "side": side,
            "skin_frac": frac}


def label(m: dict, right_sign: float | None = None) -> str | None:
    """Ölçüm → en yakın adlandırılmış açı (§9.1): front, right45, left45, right90, left90, top, bottom, back;
    belirlenemezse None. Eşikler assign_slots ile aynı: etiket, işin seçeceği yuvayla tutarlı."""
    if m["kind"] == "face":
        if m["pitch_deg"] > PITCH_MAX:                   # + pitch: üstten çekim
            return "top"
        if m["pitch_deg"] < -PITCH_MAX:                  # − pitch: alttan (çene altı)
            return "bottom"
        s = m["yaw_deg"] * (_right_sign() if right_sign is None else right_sign)
        a, side = abs(s), ("right" if s > 0 else "left")
        return "front" if a <= FRONT_MAX else f"{side}45" if a < PROFILE_MIN else f"{side}90"
    if m.get("side") in ("right", "left"):
        return f"{m['side']}90"
    frac = m.get("skin_frac")
    return "back" if frac is not None and frac < SKIN_MIN else None    # ten az: arka/üst; çok ama yönsüz: belirsiz


def assign_slots(views: list[dict], taken: set[str], right_sign: float = 1.0) -> dict[str, str]:
    """views: [{name, kind, yaw_deg, pitch_deg, side}] → {yuva: görünüm adı}. Elle verilmiş (taken) yuvalar
    atlanır. Her fotoğraf en fazla bir yuvaya; aralıklar ayrık olduğundan sıra önemsiz, puan = hedefe uzaklık."""
    cands: dict[str, list[tuple[float, str]]] = {s: [] for s in PHOTO_SLOTS}
    for v in views:
        if v["kind"] == "face":
            if abs(v["pitch_deg"]) > PITCH_MAX:
                continue
            s = v["yaw_deg"] * right_sign                  # > 0: kişinin sağ yanı görünür
            a, side = abs(s), ("right" if s > 0 else "left")
            if a <= FRONT_MAX:
                cands["front"].append((a, v["name"]))
            elif a < PROFILE_MIN:
                cands[f"{side}45"].append((abs(a - 45.0), v["name"]))
            else:
                cands[f"{side}90"].append((max(90.0 - a, 0.0), v["name"]))
        elif v.get("side") in ("right", "left"):
            cands[f"{v['side']}90"].append((SIL_PROFILE_SCORE, v["name"]))
    out: dict[str, str] = {}
    used: set[str] = set()
    for slot in PHOTO_SLOTS:
        if slot in taken:
            continue
        for _, name in sorted(cands[slot]):
            if name not in used:
                out[slot] = name
                used.add(name)
                break
    if "front" not in out and "front" not in taken:     # ön yok: yüzü olan en düz fotoğraf (hat ön ister)
        def key(v):
            return (abs(v["pitch_deg"]) > PITCH_MAX, abs(v["yaw_deg"]) + abs(v["pitch_deg"]), v["name"])

        faces = sorted(key(v) for v in views if v["kind"] == "face" and v["name"] not in used)   # önce dik olmayanlar
        if not faces:
            # Bütün yüzler başka yuvada (ör. arka + sağ 45° + sol 90°): en düz yüz o yuvadan öne taşınır. Yoksa iş
            # yüzü olduğu halde NO_FACE ile düşüyordu (sağlamlık testi, görev 10; pipeline.views de böyle yapar).
            faces = sorted(key(v) for v in views if v["kind"] == "face")
            if faces:
                out = {k: n for k, n in out.items() if n != faces[0][2]}
        if faces:
            out["front"] = faces[0][2]
    return out


def _reason(v: dict, slot: str | None) -> str | None:
    if slot:
        return None
    if v["kind"] == "face" and abs(v["pitch_deg"]) > PITCH_MAX:
        return "Üstten/alttan çekim: yuvaya atanmadı, hatta ek görünüm olarak gider."
    if v["kind"] == "silhouette" and v.get("side") is None:
        return "Yüz görünmüyor (arka/üst): yuvaya atanmadı, hatta siluet görünümü olarak gider."
    return "Bu açı için daha uygun bir fotoğraf seçildi; hatta ek görünüm olarak gider."


def merge_pipeline_views(views_used: list[dict], pipeline_views: list[dict] | None) -> None:
    """İş bitince hattın kendi görünüm listesiyle (report views_used, pipeline.views.classify) birleştirir:
    `view` hattaki görünüm adı, `used` hattın gerçekten kullanıp kullanmadığı. Eşleşme dosya adıyla (diskte p00…)."""
    by_file = {p.get("file"): p for p in pipeline_views or [] if p.get("file")}
    for v in views_used:
        p = by_file.get(v["name"])
        if p is None:
            continue
        v["view"] = p.get("name")
        if "used" in p:
            v["used"] = bool(p["used"])
            v["reason"] = None if v["used"] else (v["reason"] or "Hat bu fotoğrafı kullanamadı.")


def resolve(inputs: dict[str, Path], labels: dict[str, str] | None = None, measure=measure_photo,
            right_sign: float | None = None, headpose=headpose_available) -> tuple[dict, list[dict], list[dict]]:
    """İş girdileri (iş klasöründeki dosyalar) → (hatta gidecek girdiler, views_used, uyarılar).
    photos yoksa girdiler aynen döner. Hiçbir fotoğrafta yüz yoksa ve ön yuvası da yoksa NO_FACE.
    headpose(): WHENet kurulu mu; değilse ve yüzsüz fotoğraf varsa HEADPOSE_MISSING uyarısı."""
    photo_keys = sorted(k for k in inputs if PHOTO_KEY.match(k))
    if not photo_keys:
        return inputs, [], []
    labels = labels or {}
    views = []
    for k in photo_keys:
        try:
            m = measure(inputs[k])
        except BadPhoto:                                 # açılamayan fotoğraf işi düşürmez, kullanılmaz
            m = {"kind": "silhouette", "yaw_deg": None, "pitch_deg": None, "roll_deg": None, "side": None,
                 "error": True}
        views.append({"name": k, "file": labels.get(k)} | m)
    taken = {s for s in PHOTO_SLOTS if s in inputs}
    slots = assign_slots(views, taken, _right_sign() if right_sign is None else right_sign)
    if "front" not in taken and "front" not in slots:
        raise ApiError("NO_FACE", "Fotoğrafların hiçbirinde yüz bulamadık. En az bir fotoğraf yüzü göstermeli.",
                       "photos")
    warnings = []
    by_name = {n: s for s, n in slots.items()}
    out = {k: v for k, v in inputs.items() if not PHOTO_KEY.match(k)}
    out |= {slot: inputs[name] for slot, name in slots.items()}
    out["photos"] = [inputs[k] for k in photo_keys if k not in by_name]   # atananlar yuva adıyla zaten gidiyor
    views_used = []
    for v in views:
        slot = by_name.get(v["name"])
        views_used.append({"name": v["name"], "file": v["file"], "kind": v["kind"], "yaw_deg": v["yaw_deg"],
                           "pitch_deg": v["pitch_deg"], "side": v.get("side"), "slot": slot, "used": slot is not None,
                           "reason": "Fotoğraf açılamadı." if v.get("error") else _reason(v, slot)})
    front = next((v for v in views if v["name"] == slots.get("front")), None)
    if front is not None and abs(front["yaw_deg"]) > FRONT_MAX:
        warnings.append({"code": "FRONT_GUESSED", "severity": "warning",
                         "message": f"Önden çekilmiş fotoğraf bulunamadı; en düz olan ({front['yaw_deg']:.0f}°) ön sayıldı."})
    missing = [s for s in ("right45", "left45") if s not in taken and s not in slots]
    if missing:
        tr = {"right45": "sağ yanağın", "left45": "sol yanağın"}
        warnings.append({"code": "VIEW_MISSING", "severity": "warning",
                         "message": "45° fotoğraf eksik: " + ", ".join(tr[s] for s in missing)
                                    + " göründüğü bir fotoğraf ekleyin."})
    faceless = sum(1 for v in views if v["kind"] == "silhouette" and not v.get("error"))
    if faceless and not headpose():
        warnings.append({"code": "HEADPOSE_MISSING", "severity": "warning",
                         "message": f"Yüzün görünmediği {faceless} fotoğraf var ama baş pozu modeli (WHENet) kurulu "
                                    "değil; bu fotoğrafların açısı kabaca bulunur, profil ve arka hizası kayabilir. "
                                    "Kurulum: backend/scripts/download_models.ps1."})
    return out, views_used, warnings


def add_video_frames(inputs: dict[str, Path], labels: dict[str, str], measure=measure_photo, sample=None,
                     right_sign: float | None = None) -> tuple[dict, dict, list[dict]]:
    """İşte video varsa seçilen kareleri pNN fotoğrafı olarak ekler (video.py). → (girdiler, etiketler, uyarılar).
    Fotoğraf/yuva varsa yalnız onların kapsamadığı yuvalar doldurulur; yoksa her 15° yaw dilimine bir kare.
    Bozuk ya da yüzsüz video işi düşürmez (fotoğraf yoksa NO_FACE)."""
    vid = inputs.get("video")
    if vid is None:
        return inputs, labels, []
    from video import lens_f35, photo_f35, pick_bins, pick_missing, sample_frames, write_frame   # noqa: PLC0415

    rs = _right_sign() if right_sign is None else right_sign
    if sample is None:
        from quality import _LMK_LOCK, _landmarker   # noqa: PLC0415

        def detect(rgb):
            with _LMK_LOCK:
                return _landmarker().detect(rgb)

        def sample(p):
            return sample_frames(p, detect)
    photo_keys = sorted(k for k in inputs if PHOTO_KEY.match(k))
    given = [s for s in PHOTO_SLOTS if s in inputs]
    missing = None
    if photo_keys or given:
        covered = set(given)
        for k in photo_keys:
            try:
                covered.add(label(measure(inputs[k]), rs))
            except BadPhoto:
                pass
        missing = [s for s in PHOTO_SLOTS if s not in covered]
        if not missing:          # video çözülmez (4K'da ~10 sn): tam fotoğraf seti videoyla da aynı süre
            return inputs, labels, [{"code": "VIDEO_UNUSED", "severity": "info",
                                     "message": "Fotoğraflar bütün açıları kapsıyor; video kullanılmadı."}]
    try:
        frames = sample(vid)
    except Exception:  # noqa: BLE001 — çözülemeyen video: fotoğraflarla devam
        frames = []
    if missing is not None:
        chosen = list(pick_missing(frames, missing, lambda m: label(m, rs)).values())
        why = "Videoda eksik açılar için uygun kare bulunamadı."
    else:
        chosen = pick_bins(frames, PITCH_MAX)
        why = "Videoda yüz bulunamadı."
        if not chosen:
            raise ApiError("NO_FACE", "Videoda yüz bulamadık. Yüzün göründüğü bir video ya da fotoğraf yükleyin.",
                           "video")
    chosen = sorted(chosen, key=lambda f: f["t"])[: max(MAX_PHOTOS - len(photo_keys), 0)]
    if not chosen:
        return inputs, labels, [{"code": "VIDEO_UNUSED", "severity": "info", "message": why}]
    try:
        f35 = lens_f35(vid) or photo_f35([inputs[k] for k in [*photo_keys, *given]])
    except OSError:
        f35 = None
    inputs, labels = dict(inputs), dict(labels)
    nxt = max((int(k[1:]) for k in photo_keys), default=-1) + 1
    for f in chosen:
        key = f"p{nxt:02d}"
        nxt += 1
        path = Path(vid).parent / key
        write_frame(f["rgb"], path, f35)
        inputs[key] = path
        labels[key] = f"video {f['t']:.1f} sn"
    angles = ", ".join(f"{f['yaw_deg']:+.0f}°" for f in chosen)
    return inputs, labels, [{"code": "VIDEO_FRAMES", "severity": "info",
                             "message": f"Videodan {len(chosen)} kare eklendi (yaw {angles}; odak "
                                        + (f"{f35:.0f} mm)." if f35 else "varsayılan).")}]


def prepare(inputs: dict[str, Path], labels: dict[str, str]) -> tuple[dict, list[dict], list[dict]]:
    """İş hazırlığı (jobs.JobManager.prepare): video kareleri + açısız fotoğrafların yuvaları. Ölçüm önbellekli."""
    cache: dict[Path, dict] = {}

    def measure(p):
        if p not in cache:
            cache[p] = measure_photo(p)
        return cache[p]

    inputs, labels, w_video = add_video_frames(inputs, labels, measure)
    out, views_used, warnings = resolve(inputs, labels, measure=measure)
    return out, views_used, warnings + w_video
