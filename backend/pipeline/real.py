"""Gerçek hat: fotoğraflar → FLAME fit → ölçek/çerçeve → GLB + meta + report. Sahip: Efsun.

Şu anki kapsam (level "refined"; burun inceltmesi kabul edilmezse "flame"):
  quality ✓  video ✓ (kareler hattan önce: views.prepare → video.py, #99)  david ✗  fit ✓  profile ✓ (±90° siluet)
  nose_refine ✓  scale ✓  texture ✓ (bake_texture verilirse)  export ✓
Eksik aşamalar on_stage ile işaretlenir ve atlanır; level düşüşü jobs.py'de (Muharrem).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .landmarks import Landmarker, load_image, load_mp_embedding, nose_mask_from_front, view_weights
from .output import build_meta, write_glb, write_json

ASSETS = Path(__file__).resolve().parent / "assets"
PHOTO_SLOTS = ("front", "right45", "left45", "right90", "left90")
FIT_SLOTS = ("front", "right45", "left45")
# Geliştirme setinde doğrulandı (4 kişi): right45 (kişinin SAĞ yanı görünür) → yaw pozitif (+37..+49°).
RIGHT_YAW_SIGN = 1.0

_CACHE: dict = {}


class PipelineError(Exception):
    def __init__(self, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.code, self.message, self.field = code, message, field


def _warn(code, message, severity="info"):
    return {"code": code, "severity": severity, "message": message}


def _models(device=None):
    """Isınma: ilk çağrıda yüklenir, sonra bellekte kalır."""
    if "flame" not in _CACHE:
        from .flame import FlameModel

        # Cihaz: CPU (FLAME_DEVICE=cuda ile GPU). Küçük problem (5023 köşe), GPU'da çekirdek ek yükü baskın.
        # Ölçüm, #33 hız düzeltmesinden sonra (demo makinesi, 16 iş parçacığı + RTX 5060, efsun_honor 5 foto,
        # doku hariç): CPU 10,1 / 8,8 sn (ilk / ısınmış), CUDA 17,8 / 14,5 sn. Efsun: CPU 13,5, CUDA 19,8 sn.
        # (#33 öncesi profil aşaması CPU'da 21-30 sn'ydi ve GPU kazanıyordu; artık kazanmıyor.)
        if device is None:
            import os

            device = os.getenv("FLAME_DEVICE") or "cpu"
        _CACHE["flame"] = FlameModel.load(device=device)
        _CACHE["emb"] = load_mp_embedding()
        _CACHE["landmarker"] = Landmarker()
    return _CACHE["flame"], _CACHE["emb"], _CACHE["landmarker"]


def _template_landmarks(n_vertices: int) -> dict | None:
    p = ASSETS / "landmarks.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("n_vertices") == n_vertices:
            return d
    return None


def warmup() -> dict:
    """Sunucu açılışında bir kez çağır (main.py lifespan): FLAME, MediaPipe ve segmenter yüklenir, PyTorch'un ilk
    çağrı maliyeti ödenir. Ölçüm: ilk iş ~3 sn kısalır. Hata fırlatmaz; ne yüklendiğini döndürür."""
    import torch

    out = {}
    try:
        flame, emb, lmk = _models()
        beta = torch.zeros((1, 100), device=flame.device, requires_grad=True)
        psi = torch.zeros((1, 20), device=flame.device, requires_grad=True)
        jaw = torch.zeros((1, 3), device=flame.device, requires_grad=True)
        opt = torch.optim.Adam([beta, psi, jaw], lr=1e-3)
        for _ in range(3):                                 # ilk ileri/geri yayılım ve Adam adımı
            opt.zero_grad()
            emb.points(flame(beta, psi, jaw), flame.faces).sum().backward()
            opt.step()
        lmk.detect(np.full((480, 640, 3), 128, np.uint8))  # MediaPipe çizgesinin ilk çalıştırması
        out["flame"] = True
    except Exception as exc:  # noqa: BLE001
        out["flame"] = f"{type(exc).__name__}: {exc}"
    try:
        from .profile import Segmenter

        if "segmenter" not in _CACHE:
            _CACHE["segmenter"] = Segmenter()
        out["segmenter"] = True
    except Exception as exc:  # noqa: BLE001
        out["segmenter"] = f"{type(exc).__name__}: {exc}"
    try:
        out["headpose"] = _headpose() is not None
    except Exception as exc:  # noqa: BLE001
        out["headpose"] = f"{type(exc).__name__}: {exc}"
    return out


def _segmenter():
    if "segmenter" not in _CACHE:
        from .profile import Segmenter

        _CACHE["segmenter"] = Segmenter()
    return _CACHE["segmenter"]


def _headpose():
    """WHENet (pipeline.headpose); model ya da ai-edge-litert yoksa None (yüzsüz görünümler önselsiz aranır)."""
    if "headpose" not in _CACHE:
        try:
            from .headpose import HeadPose

            _CACHE["headpose"] = HeadPose()
        except Exception:  # noqa: BLE001
            _CACHE["headpose"] = None
    return _CACHE["headpose"]


SIL_PRIOR = (10.0, 12.0)            # WHENet önseli σ (yaw, yükseklik; derece): WHENet yaw hatası ort. 6,2°
STEEP_PITCH = 30.0                  # |eğim| bundan büyük yüz fotoğrafı (üstten/alttan) şekil fit'ine ve saç kabuğuna
                                    # girmez: MediaPipe noktaları bu açıda güvenilmez (Talha alt: 6-7 px, ötekiler 3)
                                    # ve şekli bozuyordu (saç 15 → 6 mm, saklı arka IoU 0,955 → 0,93). Kamerası fit
                                    # sonrası PnP ile bulunur; siluet fit'ine ve dokuya girer.
HELDOUT_DEFAULT = __import__("os").getenv("PIPELINE_HELDOUT", "0") == "1"   # görev 9: report.heldout (pahalı)
HEADREFINE_DEFAULT = __import__("os").getenv("PIPELINE_HEADREFINE", "0") == "1"   # görev 5 (saklı testle karar)
SILFIT_DEFAULT = True               # görev 4: bütün görünümlerin silueti şekil fit'inde (options["silfit"])
SIL_MIN_IOU = 0.80                  # siluet pozu bundan kötüyse görünüm kullanılmaz
CONTOUR_DEFAULT = True              # ön foto çene/yanak konturu fit + profil aşamasında (options["contour"])
NOSE_REFINE_DEFAULT = True
HAIR_DEFAULT = True                 # saç kabuğu (pipeline/hair.py); options["hair"] = False ile kapanır          # K4 kararı: saklı profil testi (python -m pipeline.heldout)


def _nose_report(nr) -> dict | None:
    """report.json nose_profile_err_mm: fit'e giren profillerin burun penceresinde (saklı değil)."""
    if nr is None or not nr.nose_err_mm:
        return None
    before = float(np.mean([b for b, _ in nr.nose_err_mm.values()]))
    after = float(np.mean([a for _, a in nr.nose_err_mm.values()]))
    return {"flame_only": round(before, 2), "refined": round(after if nr.accepted else before, 2),
            "view": "+".join(nr.nose_err_mm), "held_out": False}


def _head_cams(views, res, prof, Rf, o, s, sh, extra=()) -> list[dict]:
    """Giriş kameraları kafa çerçevesinde (mm): x_cam ∝ R_h X_head + t_h (örtüşme modu §12.5, saç kabuğu)."""
    import torch

    from .fit import _rodrigues as _rod

    cam_src = [(v.name, res.rvecs[i], res.tvecs[i], res.focal_px[i], v.width, v.height) for i, v in enumerate(views)]
    if prof is not None and prof.accepted:
        cam_src += [(c["name"], c["rvec"], c["tvec"], c["focal_px"], c["width"], c["height"]) for c in prof.cams]
    cam_src += [(c["name"], c["rvec"], c["tvec"], c["focal_px"], c["width"], c["height"]) for c in extra]
    cams = []
    for name, rv, tv, fpx, w, h in cam_src:
        Rc = _rod(torch.tensor(np.asarray(rv, np.float64).ravel(), dtype=torch.float64)).numpy()
        Rh = Rc @ Rf.T
        th = Rh @ sh + Rc @ o + 1000.0 * s * np.asarray(tv, np.float64).ravel()
        cams.append({"slot": name, "width": w, "height": h,
                     "fx": float(fpx), "fy": float(fpx),
                     "cx": w / 2, "cy": h / 2,
                     "R": [[round(float(a), 6) for a in row] for row in Rh], "t": [round(float(a), 3) for a in th],
                     "convention": "opencv: u = fx·x/z + cx, +y aşağı"})
    return cams


def run_real(inputs: dict, out_dir: Path, options: dict, on_stage, david=None, bake_texture=None) -> dict:
    import torch

    from .fit import View, fit_multiview
    from .scale import apply_frame, head_frame, iris_scale, symmetrize_midplane
    from .tools import find_landmarks

    timings, warnings = {}, []
    t = time.perf_counter()

    def stage(name, p):
        nonlocal t
        now = time.perf_counter()
        on_stage(name, p)
        t = now

    def done(name):
        timings[f"{name}_s"] = round(time.perf_counter() - t, 3)

    # ---------------------------------------------------------------- 0 kalite + noktalar
    stage("quality", 0.0)
    flame, emb, lmk = _models()
    from .views import classify

    # Her açıdan, sırasız fotoğraf (jüri güncellemesi): yüz / profil / siluet sınıfları ve görünüm adları
    try:
        photos, w = classify(inputs, lmk, _segmenter(), _headpose())
    except ValueError:
        raise PipelineError("NO_FACE", "Hiçbir fotoğrafta yüz bulamadık.", "front") from None
    warnings += w
    images = {p.name: (p.img, p.f35) for p in photos if p.kind == "face"}
    dets = {p.name: p.det for p in photos if p.kind == "face"}
    profiles = {p.name: (p.img, p.f35) for p in photos if p.kind == "profile"}
    sil_photos = [p for p in photos if p.kind == "silhouette"]
    masks = {p.name: p.mask for p in photos if p.mask is not None}
    # döndürülmüş fotoğraf dokuya bellekteki (döndürülmüş) görüntüyle girer: tam çözünürlük dosyadan okunursa
    # 180°'de oran tutar ve doku ters fotoğraftan örneklenirdi
    paths = {p.name: p.path for p in photos if p.path is not None and not p.info.get("rotated_deg")}
    slots_used = {p.name: (p.hint or (p.path.name if p.path else p.name)) for p in photos}
    steep = {p.name for p in photos if p.kind == "face" and abs(p.pitch or 0.0) > STEEP_PITCH and p.name != "front"}
    done("quality")

    stage("video", 0.12)
    done("video")                                     # kareler hattan önce pNN fotoğrafı olarak geldi (views.prepare)
    stage("david", 0.18)
    done("david")                                     # TODO: DAViD maske + normal (profil/burun için)

    # ---------------------------------------------------------------- 3 FLAME fit
    stage("fit", 0.25)
    idx = emb.lmk_idx
    nose = nose_mask_from_front(dets["front"])[idx]
    views = []
    # Sıra: önce eski yuvalar (doku bu sırayı bekler), sonra ek yüz görünümleri (pNN)
    for slot in [s for s in FIT_SLOTS if s in dets] + sorted(n for n in dets if n not in FIT_SLOTS):
        if slot in dets:
            d = dets[slot]
            if slot in steep and slot != "front":            # üstten/alttan: şekil fit'ine girmez, kamerası PnP ile
                continue
            views.append(View(slot, d.pts2d[idx], view_weights(d)[idx], d.width, d.height, images[slot][1]))
    n_shape = min(int(options.get("n_shape", 300)), flame.n_shape)
    n_expr = min(int(options.get("n_expr", 20)), flame.n_expr)
    ck = {}                                           # çene/yanak konturu (pipeline/contour.py)
    # Kontur önden bakışı varsayar: ön fotoğraf yoksa (referans yan görünüm, NO_FRONT) kullanılmaz
    if options.get("contour", CONTOUR_DEFAULT) and "front" in dets and abs(dets["front"].yaw_deg) < 20:
        from .contour import Contour2D, candidates

        if "contour_cand" not in _CACHE:
            _CACHE["contour_cand"] = candidates(flame.a.v_template)
        if _CACHE["contour_cand"] is not None:
            fi0 = [v.name for v in views].index("front")
            v0 = views[fi0]
            scl = float(np.linalg.norm(np.ptp(v0.pts2d[v0.weights > 0], axis=0))) or 1.0
            ck = {"contour": Contour2D(dets["front"].pts2d, fi0, scl), "contour_cand": _CACHE["contour_cand"]}
    res = fit_multiview(flame, flame.faces, emb, views, nose, n_shape=n_shape, n_expr=n_expr,
                        use_jaw=True, device=flame.device, **ck,
                        on_iter=lambda tag, it: on_stage("fit", 0.25 + (0.1 if tag == "full" else 0.0)))
    done("fit")

    stage("profile", 0.45)
    from .profile import ProfileView, Segmenter, fit_profiles, load_chain

    prof, pvs = None, []
    chain = load_chain(flame.n_vertices)
    if profiles and options.get("profile", True):
        try:
            if chain is None:
                raise FileNotFoundError("assets/profile_chain.json yok (python -m pipeline.make_assets)")
            pvs = [ProfileView(slot, masks[slot] if slot in masks else _segmenter().person_mask(img), f35,
                               img.shape[1], img.shape[0])
                   for slot, (img, f35) in profiles.items()]
            prof = fit_profiles(flame, flame.faces, emb, views, nose, res, pvs, chain, n_shape=n_shape,
                                n_expr=n_expr, use_jaw=True, device=flame.device, **ck)
            if prof.accepted:
                res = prof.fit
            else:
                warnings.append(_warn("PROFILE_REJECTED", f"Profil hizalaması kullanılmadı ({prof.reason}).", "info"))
        except Exception as exc:  # noqa: BLE001 — profil isteğe bağlı; hat düşmez
            prof = None
            warnings.append(_warn("PROFILE_FAILED", f"Profil fotoğrafı kullanılamadı ({type(exc).__name__}: {exc}).", "warn"))

    # Kişi maskeleri: yüz görünümleri de (siluet fit'i, saç kabuğu)
    for v in views:
        if v.name not in masks:
            masks[v.name] = _segmenter().person_mask(images[v.name][0])
    use_prof_cams = prof.cams if prof is not None and prof.accepted else []

    # Yüzsüz görünümlerin pozu (arka, arka çapraz, üst): WHENet önseli + siluet (pipeline.silpose), FLAME
    # çerçevesinde. Saçlı model siluete daha iyi oturduğu için önce elimizdeki görünümlerle kaba saç kabuğu.
    sil_cams, sil_info = [], {}
    for p in photos:                                         # üstten/alttan yüz fotoğrafları: PnP (şekil sabit)
        if p.name not in steep:
            continue
        try:
            import torch

            from .fit import F35_DEFAULT_MM, focal_px_from_35mm, init_pose_pnp

            Hh, Ww = p.img.shape[:2]
            fpx = focal_px_from_35mm(p.f35 or F35_DEFAULT_MM, Ww, Hh)
            P3 = emb.points(torch.tensor(np.asarray(res.vertices)[None], dtype=torch.float32), flame.faces)[0]
            vw = View(p.name, p.det.pts2d[idx], view_weights(p.det)[idx], Ww, Hh, p.f35)
            rv, tv = init_pose_pnp(P3.cpu().numpy().astype(np.float64), vw, ~nose, fpx)
            masks[p.name] = masks.get(p.name) if p.name in masks else _segmenter().person_mask(p.img)
            sil_cams.append({"name": p.name, "rvec": rv, "tvec": tv, "focal_px": fpx, "width": Ww, "height": Hh})
            p.info.update(used=True, pose="pnp", fit="steep")
        except Exception as exc:  # noqa: BLE001
            p.info["used"] = False
            warnings.append(_warn("VIEW_UNUSED", f"{p.name} fotoğrafının kamerası bulunamadı ({type(exc).__name__}).", "info"))
    if sil_photos:
        t_sp = time.perf_counter()
        try:
            from .fit import F35_DEFAULT_MM, focal_px_from_35mm
            from .fit import _rodrigues as _rod_t
            from .silpose import find_pose

            Vf = np.asarray(res.vertices, np.float64)
            if options.get("hair", HAIR_DEFAULT):
                try:
                    import torch

                    from .hair import HairView, hair_shell

                    src = [(v.name, res.rvecs[i], res.tvecs[i], res.focal_px[i], v.width, v.height)
                           for i, v in enumerate(views)]
                    src += [(c["name"], c["rvec"], c["tvec"], c["focal_px"], c["width"], c["height"]) for c in use_prof_cams]
                    hv = [HairView(nm, masks[nm], _rod_t(torch.tensor(np.asarray(rv, np.float64).ravel())).numpy(),
                                   np.asarray(tv, np.float64).ravel() * 1000.0, float(fp), w_ / 2, h_ / 2)
                          for nm, rv, tv, fp, w_, h_ in src if nm in masks]
                    D0, _ = hair_shell(Vf * 1000.0, flame.a.faces, hv)
                    if D0 is not None:
                        Vf = Vf + D0 / 1000.0
                except Exception:  # noqa: BLE001
                    pass
            for p in sil_photos:
                Hh, Ww = p.img.shape[:2]
                fpx = focal_px_from_35mm(p.f35 or F35_DEFAULT_MM, Ww, Hh)
                prior = (p.yaw, 0.0, *SIL_PRIOR) if p.yaw is not None else None
                sp = find_pose(Vf, flame.a.faces, p.mask, fpx, None, prior=prior, device="cpu")   # uzaklık maskeden
                p.info.update(pose_yaw_deg=sp.yaw_deg, pose_elev_deg=sp.elev_deg, silhouette_iou=sp.iou,
                              edge_err_px=sp.err_px)
                if sp.iou < SIL_MIN_IOU:
                    p.info["used"] = False
                    warnings.append(_warn("VIEW_UNUSED", f"{p.name} fotoğrafının açısı bulunamadı (IoU {sp.iou:.2f}); "
                                                          "kullanılmadı.", "info"))
                    continue
                p.info["used"] = True
                masks[p.name] = p.mask
                sil_cams.append({"name": p.name, "rvec": sp.rvec, "tvec": sp.tvec, "focal_px": sp.focal_px,
                                 "width": Ww, "height": Hh})
        except Exception as exc:  # noqa: BLE001 — ek görünümler isteğe bağlı; hat düşmez
            warnings.append(_warn("VIEW_POSE_FAILED", f"Ek görünümlerin açısı bulunamadı ({type(exc).__name__}: {exc}).",
                                  "warn"))
        sil_info = {"views": len(sil_photos), "used": len(sil_cams), "time_s": round(time.perf_counter() - t_sp, 2)}

    # Görev 4: bütün görünümlerin silueti şekil fit'inde (kafatası her maskenin içinde, yüz kenarı maske kenarında)
    silfit_info = None
    if options.get("silfit", SILFIT_DEFAULT):
        try:
            from .silfit import SilCam, refine_with_silhouettes

            sc = [SilCam(v.name, masks[v.name], res.rvecs[i], res.tvecs[i], float(res.focal_px[i]), i)
                  for i, v in enumerate(views)]
            sc += [SilCam(c["name"], masks[c["name"]], c["rvec"], c["tvec"], float(c["focal_px"]))
                   for c in use_prof_cams + sil_cams if c["name"] in masks]
            pv_use = [(pv.name, pv) for pv in pvs] if use_prof_cams else []
            sf = refine_with_silhouettes(flame, flame.faces, emb, views, nose, res, sc, n_shape=n_shape,
                                         n_expr=n_expr, use_jaw=True, device=flame.device, profiles=pv_use,
                                         chain=chain, **ck)
            silfit_info = {"accepted": sf.accepted, "reason": sf.reason, **sf.info,
                           "views": {k: [None if a is None else round(a, 2), None if b is None else round(b, 2)]
                                     for k, (a, b) in sf.edge_px.items()}}
            if sf.accepted:
                res = sf.fit
                upd = {c.name: c for c in sf.cams if c.lmk is None}
                for c in use_prof_cams + sil_cams:              # profil ve siluet kameraları güncellendi
                    if c["name"] in upd:
                        c["rvec"], c["tvec"] = upd[c["name"]].rvec, upd[c["name"]].tvec
            else:
                warnings.append(_warn("SILFIT_REJECTED", f"Siluet fit'i kullanılmadı ({sf.reason}).", "info"))
        except Exception as exc:  # noqa: BLE001 — isteğe bağlı; hat düşmez
            silfit_info = {"accepted": False, "reason": f"{type(exc).__name__}: {exc}"}
            warnings.append(_warn("SILFIT_FAILED", f"Siluet fit'i çalışmadı ({type(exc).__name__}).", "warn"))
    done("profile")
    stage("nose_refine", 0.55)
    level, nr = "flame", None
    tl = _template_landmarks(flame.n_vertices)
    if options.get("nose_refine", NOSE_REFINE_DEFAULT) and tl and chain is not None:
        from dataclasses import replace

        from .nose_refine import refine_nose
        from .tools import flame_mirror

        try:
            use_prof = prof if prof is not None and prof.accepted else None
            nr = refine_nose(res.vertices, flame.a.faces, emb, views, nose, res, use_prof,
                             pvs if use_prof else [], chain, tl, flame_mirror(flame.n_vertices), device=flame.device)
            if nr.accepted:
                res_unrefined = res
                res = replace(res, vertices=nr.vertices)
                level = "refined"
            else:
                warnings.append(_warn("NOSE_REFINE_REJECTED", f"Burun inceltmesi kullanılmadı ({nr.reason}).", "info"))
        except Exception as exc:  # noqa: BLE001 — inceltme isteğe bağlı; hat düşmez (level flame)
            nr = None
            warnings.append(_warn("NOSE_REFINE_FAILED", f"Burun inceltmesi çalışmadı ({type(exc).__name__}: {exc}).", "warn"))
    done("nose_refine")

    # ---------------------------------------------------------------- 6 ölçek + çerçeve
    stage("scale", 0.7)
    V = res.vertices.astype(np.float64)               # FLAME birimi: m
    s, model_iris = 1.0, None
    fi = [v.name for v in views].index("front")
    det = dets["front"]
    with torch.no_grad():
        from .fit import _rodrigues

        R = _rodrigues(torch.tensor(res.rvecs[fi], dtype=torch.float64)).numpy()
    P_emb = (V[flame.a.faces[emb.face_idx]] * emb.bary[:, :, None]).sum(1)
    eye = [k for k, m in enumerate(idx) if m in (33, 133, 263, 362)]
    if eye:
        depth = float(np.mean((P_emb[eye] @ R.T + res.tvecs[fi])[:, 2]))
        s, model_iris = iris_scale(det.iris_diameter_px(), depth, float(res.focal_px[fi]))
        if not 0.85 < s < 1.15:
            warnings.append(_warn("SCALE_SUSPECT", f"İris ölçeği şüpheli (×{s:.2f}); FLAME ölçeği kullanıldı.", "warn"))
            s = 1.0
    V_mm = V * 1000.0 * s

    Rf, o = np.eye(3), np.zeros(3)                     # kafa çerçevesi: X_head = Rf (1000 s X − o) − sh
    if tl and all(k in tl for k in ("tragion_l", "tragion_r", "orbitale_l", "orbitale_r")):
        Rf, o = head_frame(*(V_mm[tl[k]] for k in ("tragion_l", "tragion_r", "orbitale_l", "orbitale_r")))
        V_mm = apply_frame(V_mm, Rf, o)
    else:
        warnings.append(_warn("FRAME_APPROX", "Frankfort noktaları tanımlı değil; FLAME çerçevesi kullanıldı."))
    from .tools import flame_mirror, mirror_map

    mirror = flame_mirror(len(V_mm)) or mirror_map(V_mm)
    sh = np.array([symmetrize_midplane(V_mm, mirror), 0.0, 0.0])
    V_mm = V_mm - sh
    faces = flame.a.faces
    L = {k: v for k, v in (tl or {}).items() if k in (
        "glabella", "nasion", "rhinion", "supratip", "pronasale", "columella", "subnasale",
        "labrale_superius", "alar_crease_l", "alar_crease_r", "alar_lateral_l", "alar_lateral_r")}
    if len(L) < 12:
        L = find_landmarks(V_mm, faces)
    if level == "refined":                            # kabul testinin son adımı: araçlar inceltilmiş burnu katlamasın
        from .tools import extreme_flips, make_tools

        bad = extreme_flips(V_mm, faces, make_tools(V_mm, faces, L, mirror=mirror)[0], mirror)
        if bad:
            res, level = res_unrefined, "flame"
            V_mm = apply_frame(res.vertices.astype(np.float64) * 1000.0 * s, Rf, o) - sh
            nr.accepted, nr.reason = False, f"araç uçlarında ters üçgen {bad}"
            warnings.append(_warn("NOSE_REFINE_REJECTED", f"Burun inceltmesi kullanılmadı ({nr.reason}).", "info"))
    want_hair = options.get("hair", HAIR_DEFAULT)

    def hair_pass(extra):
        from .hair import HairView, hair_shell

        hv = [HairView(c["slot"], masks[c["slot"]], np.asarray(c["R"]), np.asarray(c["t"]), c["fx"], c["cx"], c["cy"])
              for c in _head_cams(views, res, prof, Rf, o, s, sh, extra)
              if c["slot"] in masks and c["slot"] not in steep]          # üstten/alttan: segmenter güvenilmez
        return hair_shell(V_mm, faces, hv)

    # Saç kabuğu (ilerleme çubuğu sözleşmesi değişmesin diye "scale" aşamasının içinde): bütün görünümlerle
    hair_info, t_h = None, time.perf_counter()
    if want_hair:
        try:
            from dataclasses import replace as _replace

            D, hair_info = hair_pass(sil_cams)
            if D is not None:
                V_mm = V_mm + D
                res = _replace(res, vertices=res.vertices + (D @ Rf) / (1000.0 * s))   # doku FLAME çerçevesinden izdüşürür
        except Exception as exc:  # noqa: BLE001 — saç isteğe bağlı; hat düşmez
            hair_info = {"applied": False, "reason": f"{type(exc).__name__}: {exc}"}
            warnings.append(_warn("HAIR_FAILED", f"Saç kabuğu eklenemedi ({type(exc).__name__}).", "info"))
    if hair_info is not None:
        hair_info["time_s"] = round(time.perf_counter() - t_h, 2)   # scale_s içinde; ayrıca sayılmaz

    # Görev 5: bütün kafa inceltme (dış çizgi bütün maskelere; burun/göz/dudak sabit)
    head_info = None
    if options.get("headrefine", HEADREFINE_DEFAULT):
        t_hr = time.perf_counter()
        try:
            from dataclasses import replace as _replace

            from .headrefine import refine_head

            hc = [c for c in _head_cams(views, res, prof, Rf, o, s, sh, sil_cams) if c["slot"] not in steep]
            Dh, head_info = refine_head(V_mm, faces, hc, masks, device=flame.device)
            if Dh is not None:
                V_mm = V_mm + Dh
                res = _replace(res, vertices=res.vertices + (Dh @ Rf) / (1000.0 * s))
        except Exception as exc:  # noqa: BLE001 — isteğe bağlı; hat düşmez
            head_info = {"applied": False, "reason": f"{type(exc).__name__}: {exc}"}
            warnings.append(_warn("HEADREFINE_FAILED", f"Kafa inceltmesi çalışmadı ({type(exc).__name__}).", "info"))
        head_info["time_s"] = round(time.perf_counter() - t_hr, 2)
    done("scale")

    # ---------------------------------------------------------------- 7 doku
    stage("texture", 0.8)
    uv = glb_to_topo = glb_faces = texture = None
    if bake_texture is not None:
        try:
            # Eski yuvalar dışındaki kameralar (±90°, ek yüz görünümleri pNN, siluet pozlu görünümler) "profile_cams"
            # yoluyla verilir; görüntüleri paths'ten okunur.
            n_fit = len([n for n in FIT_SLOTS if n in images])
            extra_face = [{"name": v.name, "rvec": res.rvecs[i], "tvec": res.tvecs[i], "focal_px": float(res.focal_px[i]),
                           "width": v.width, "height": v.height} for i, v in enumerate(views) if i >= n_fit]
            pc = (prof.cams if prof is not None and prof.accepted else []) + extra_face + sil_cams
            tex = bake_texture(V_mm, faces, images, res, paths=paths, **({"profile_cams": pc} if pc else {}))
            uv, glb_to_topo, glb_faces, texture = tex["uv"], tex["glb_to_topo"], tex["glb_faces"], tex["image"]
        except Exception as exc:  # noqa: BLE001
            warnings.append(_warn("TEXTURE_FAILED", f"Doku üretilemedi ({type(exc).__name__}); düz renk.", "warn"))
    done("texture")

    # ---------------------------------------------------------------- 8 çıktı
    stage("export", 0.9)
    out_dir.mkdir(parents=True, exist_ok=True)
    g2t = write_glb(out_dir / "model.glb", V_mm, faces, uv, glb_to_topo, glb_faces, texture)
    # Giriş kameraları kafa çerçevesinde (mm): x_cam ∝ R_h X_head + t_h  (örtüşme modu, §12.5)
    cams = _head_cams(views, res, prof, Rf, o, s, sh, sil_cams)
    scale_info = {"method": "iris" if model_iris else "flame", "iris_mm": 11.7, "uncertainty_pct": 5.5,
                  "factor": round(s, 4), "model_iris_mm": round(model_iris, 2) if model_iris else None}
    job_id = out_dir.name.removesuffix(".tmp")
    meta = build_meta(job_id, level, V_mm, faces, L, g2t, scale_info, cams, {"total_s": round(sum(timings.values()), 2)},
                      mirror=mirror)
    write_json(out_dir / "meta.json", meta, compact=True)
    for p in photos:
        if p.kind == "face" and "used" not in p.info:
            p.info["used"] = True
        elif p.kind == "profile":
            p.info["used"] = bool(prof is not None and prof.accepted)
    report = {
        "level": level,
        "landmark_err_px": {k: round(v, 2) for k, v in res.err_px.items()},
        "landmark_err_px_nose": {k: (round(v, 2) if v is not None else None) for k, v in res.err_px_nose.items()},
        "silhouette_iou": prof.iou if prof else None,
        "profile_err_mm": prof.err_mm if prof else None,
        "profile_accepted": prof.accepted if prof else None,
        "nose_profile_err_mm": _nose_report(nr),
        "scale_uncertainty_pct": 5.5,
        "nose_refine_accepted": bool(nr and nr.accepted),
        "hair_shell": hair_info,
        "views_used": [p.summary() for p in photos],
        "extra_views": sil_info or None,
        "silhouette_fit": silfit_info,
        "head_refine": head_info,
    }
    # Görev 9: saklı görünüm testi (her fotoğraf için kafa onsuz kurulur, o fotoğrafta ölçülür). Pahalı:
    # fotoğraf başına bir dokusuz hat daha → seçenekle (options["heldout"] ya da PIPELINE_HELDOUT=1)
    if options.get("heldout", HELDOUT_DEFAULT):
        import shutil
        import tempfile

        from .heldout_views import heldout_report, heldout_summary

        t_h = time.perf_counter()
        tmp = Path(tempfile.mkdtemp(prefix="heldout_"))
        try:
            rows = heldout_report(photos, tmp, {k: v for k, v in options.items() if not k.startswith("_")},
                                  on_progress=lambda f: on_stage("export", 0.9 + 0.09 * f))
            report["heldout"] = rows
            report["heldout_summary"] = heldout_summary(rows)
        except Exception as exc:  # noqa: BLE001 — ölçüm isteğe bağlı; hat düşmez
            report["heldout"] = []
            warnings.append(_warn("HELDOUT_FAILED", f"Saklı görünüm testi çalışmadı ({type(exc).__name__}).", "info"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        timings["heldout_s"] = round(time.perf_counter() - t_h, 2)
    write_json(out_dir / "report.json", report)
    done("export")
    on_stage("export", 1.0)
    out = {"level": level, "glb": out_dir / "model.glb", "meta": out_dir / "meta.json",
           "report": out_dir / "report.json", "timings": timings, "warnings": warnings, "slots_used": slots_used,
           "views_used": [p.summary() for p in photos]}
    if options.get("_return_mesh"):                        # pipeline.heldout_views için (dışa açık değil)
        out["mesh"] = (V_mm, faces)
    return out
