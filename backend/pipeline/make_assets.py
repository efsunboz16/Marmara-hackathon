"""FLAME şablonu için sabit landmark dosyasını üretir: pipeline/assets/landmarks.json. Sahip: Efsun.

Bir kez çalışır (FLAME değişmedikçe). Gerçek hat (real.py) köşe indekslerini buradan okur; böylece
her kişide aynı köşe kullanılır. Çıktıyı gözle doğrulamak için --plot.

    python -m pipeline.make_assets [--plot out.png]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .flame import FlameArrays, load_flame_dict
from .tools import find_landmarks, mirror_map

ASSETS = Path(__file__).resolve().parent / "assets"


def frankfort_points(P: np.ndarray) -> dict[str, int]:
    """Tragion (kulak önü çentiği) ve orbitale (göz çukuru alt kenarı), FLAME ortalama kafasında, mm."""
    out = {}
    for side, s in (("l", 1), ("r", -1)):
        # Göz küresi: yüzün önünde, burnun yanında yoğun köşe kümesi; merkez ≈ en öndeki noktanın 12 mm gerisi.
        eye_zone = np.where((np.sign(P[:, 0]) == s) & (np.abs(P[:, 0]) > 20) & (np.abs(P[:, 0]) < 45)
                            & (P[:, 1] > 10) & (P[:, 1] < 35) & (P[:, 2] > 25))[0]
        cx, cy = np.median(P[eye_zone, 0]), np.median(P[eye_zone, 1])
        # Orbitale: göz merkezinin ~12 mm altında, deri yüzeyindeki (en öndeki) köşe.
        cand = np.where((np.abs(P[:, 0] - cx) < 4) & (np.abs(P[:, 1] - (cy - 12)) < 3))[0]
        out[f"orbitale_{side}"] = int(cand[np.argmax(P[cand, 2])])
        # Tragion: kulak bölgesinde (|x| en büyük dilim), göz merkezi yüksekliğine yakın, en öndeki köşe.
        ear = np.where((np.sign(P[:, 0]) == s) & (np.abs(P[:, 0]) > np.percentile(np.abs(P[:, 0]), 92))
                       & (np.abs(P[:, 1] - (cy - 20)) < 12))[0]
        out[f"tragion_{side}"] = int(ear[np.argmax(P[ear, 2])])
    return out


def profile_chain(P: np.ndarray, mirror: np.ndarray, L: dict[str, int]) -> list[int]:
    """Yandan bakışta yüz silueti = orta hattın dış profili (alın → burun → dudak → çene), yukarıdan aşağı.
    Orta hat: kendi aynası olan köşeler. İç köşeler (ağız yarığı) find_landmarks'taki vadi testiyle elenir.
    Üstte glabella + 40 mm (saç çizgisi altı), altta çenenin alt kıvrımından önce kesilir."""
    mid = np.where(mirror == np.arange(len(P)))[0]
    mid = mid[P[mid, 2] > np.percentile(P[:, 2], 60)]
    yy, zz = P[mid, 1], P[mid, 2]
    dy = yy[None, :] - yy[:, None]
    up = np.where((dy > 0) & (dy < 4.0), zz[None, :], -np.inf).max(1)
    down = np.where((dy < 0) & (dy > -4.0), zz[None, :], -np.inf).max(1)
    front = mid[~(zz < np.minimum(up, down) - 4.0)]
    prn_y = P[L["pronasale"], 1]
    chin = front[(P[front, 1] < prn_y - 45) & (P[front, 1] > prn_y - 90)]
    pog = chin[np.argmax(P[chin, 2])]                       # pogonion: çenenin en çıkık noktası
    keep = (P[front, 1] <= P[L["glabella"], 1] + 40) & (P[front, 1] >= P[pog, 1] - 12)
    front = front[keep]
    return [int(i) for i in front[np.argsort(-P[front, 1])]]


def main() -> None:
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--plot", type=Path)
    a = ap.parse_args()
    arr = FlameArrays.from_dict(load_flame_dict())
    P = arr.v_template.astype(float) * 1000
    L = find_landmarks(P, arr.faces) | frankfort_points(P)
    ASSETS.mkdir(exist_ok=True)
    data = {"topology": "flame2023_open", "n_vertices": int(len(P)),
            "note": "make_assets.py ile üretildi; FLAME ortalama kafasında doğrulandı", **L}
    (ASSETS / "landmarks.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    mirror = mirror_map(P)                       # optimal birebir eşleme; topoloji sabit → her kişide geçerli
    (ASSETS / "mirror_flame.json").write_text(json.dumps(mirror, separators=(",", ":")), encoding="utf-8")
    m = np.asarray(mirror)
    chain = profile_chain(P, m, L)
    (ASSETS / "profile_chain.json").write_text(json.dumps(chain), encoding="utf-8")
    print(f"profil zinciri: {len(chain)} köşe, y {P[chain[0], 1]:.0f} → {P[chain[-1], 1]:.0f} mm")
    print(f"ayna: eşin eşi kendisi {np.mean(m[m] == np.arange(len(m))):.3f}, orta hat {int(np.sum(m == np.arange(len(m))))} köşe")
    for k, v in L.items():
        print(f"{k:18s} v={v:5d} {P[v].round(1)}")
    if a.plot:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(1, 2, figsize=(14, 7))
        ax[0].scatter(P[:, 2], P[:, 1], s=0.2, c="#bbb")
        ax[1].scatter(P[:, 0], P[:, 1], s=0.2, c="#bbb")
        for k, v in L.items():
            for i, (x, y) in enumerate(((P[v, 2], P[v, 1]), (P[v, 0], P[v, 1]))):
                ax[i].scatter(x, y, c="r", s=20)
                ax[i].annotate(k, (x, y), fontsize=7)
        for i, ax_ in enumerate(ax):
            ax_.set_aspect("equal")
            ax_.set_ylim(-90, 70)
        ax[0].set_title("sağdan profil (z ileri →)")
        ax[1].set_title("önden (x kişinin solu →)")
        plt.tight_layout()
        plt.savefig(a.plot, dpi=85)


if __name__ == "__main__":
    main()
