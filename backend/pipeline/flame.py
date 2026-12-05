"""FLAME 2023 Open yükleyici + doğrusal karışım (LBS). Sahip: Efsun.

Dosya: backend/models/flame/flame2023_Open.pkl (CC-BY-4.0; git dışı, ARCHITECTURE §10).
Birim: FLAME metre cinsindendir. Koordinat: FLAME kendi çerçevesi (+Y yukarı, +Z ileri, +X kişinin solu);
Frankfort hizalaması scale.py'de yapılır.

Kullanım:
    m = FlameModel.load()                      # varsayılan yol
    V = m(beta, psi, jaw)                      # (B, 5023, 3) torch
Küresel dönüş kamerada (fit.py) çözülür; burada global/neck/eye pozu 0 tutulur.
"""

from __future__ import annotations

import pickle
import sys
import types
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MODELS = Path(__file__).resolve().parents[1] / "models" / "flame"
DEFAULT_PKL = MODELS / "flame2023_Open.pkl"


# ---------------------------------------------------------------- pkl okuma
STUB_NAMES = ("chumpy", "chumpy.ch", "chumpy.ch_ops", "chumpy.reordering", "chumpy.utils", "chumpy.logic")


def _install_chumpy_stub() -> list[str]:
    """Eski FLAME pkl'leri chumpy nesnesi içerir; chumpy kurmadan okumak için GEÇİCİ sahte modül.
    Ch nesnesinin dizisi `x` alanındadır. Dönüş: eklenen modül adları (okuma bitince silinir)."""
    if "chumpy" in sys.modules:
        return []

    class Ch:  # noqa: D401 — yalnız unpickle için
        def __new__(cls, *a, **k):
            return object.__new__(cls)

        def __setstate__(self, state):
            self.__dict__.update(state if isinstance(state, dict) else {"x": state})

        def __array__(self, dtype=None, copy=None):
            return np.asarray(self.__dict__.get("x"), dtype=dtype)

    def _getattr(attr, _Ch=Ch):
        if attr.startswith("__"):          # inspect/torch modül sorgularına sahte sınıf dönmesin
            raise AttributeError(attr)
        return _Ch                         # bilinmeyen her chumpy sınıfı Ch olsun

    for name in STUB_NAMES:
        mod = types.ModuleType(name)
        mod.__dict__.update(Ch=Ch, Select=Ch, add=Ch, subtract=Ch, multiply=Ch, transpose=Ch, dot=Ch)
        mod.__getattr__ = _getattr
        sys.modules[name] = mod
    return list(STUB_NAMES)


def _dense(a) -> np.ndarray:
    if hasattr(a, "toarray"):  # scipy.sparse
        return a.toarray()
    return np.asarray(a)


def load_flame_dict(path: Path = DEFAULT_PKL) -> dict:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"FLAME bulunamadı: {path}. flame.is.tue.mpg.de → FLAME 2023 Open indirip bu klasöre koyun."
        )
    added = _install_chumpy_stub()
    try:
        with open(path, "rb") as fh:
            d = pickle.load(fh, encoding="latin1")
    finally:
        for name in added:
            sys.modules.pop(name, None)
    return {k: (_dense(v) if k != "kintree_table" else np.asarray(v)) for k, v in d.items()
            if not isinstance(v, (str, bytes))}


# ---------------------------------------------------------------- model
@dataclass
class FlameArrays:
    v_template: np.ndarray   # (V, 3)
    shapedirs: np.ndarray    # (V, 3, n_shape)
    exprdirs: np.ndarray     # (V, 3, n_expr)
    posedirs: np.ndarray     # (V*3, 36)
    J_regressor: np.ndarray  # (5, V)
    weights: np.ndarray      # (V, 5)
    parents: np.ndarray      # (5,)
    faces: np.ndarray        # (F, 3)

    @classmethod
    def from_dict(cls, d: dict, n_shape: int = 300) -> "FlameArrays":
        sd = d["shapedirs"].astype(np.float32)
        n_shape = min(n_shape, sd.shape[2])
        posedirs = d["posedirs"].astype(np.float32)
        posedirs = posedirs.reshape(-1, posedirs.shape[-1])  # (V*3, 36)
        parents = d["kintree_table"][0].astype(np.int64).copy()
        parents[0] = -1
        return cls(
            v_template=d["v_template"].astype(np.float32),
            shapedirs=sd[:, :, :n_shape],
            exprdirs=sd[:, :, 300:] if sd.shape[2] > 300 else sd[:, :, :0],
            posedirs=posedirs,
            J_regressor=d["J_regressor"].astype(np.float32),
            weights=d["weights"].astype(np.float32),
            parents=parents,
            faces=d["f"].astype(np.int64),
        )


def _rodrigues(rvec):
    """(B, 3) eksen-açı → (B, 3, 3)."""
    import torch

    angle = torch.linalg.norm(rvec + 1e-12, dim=1, keepdim=True)
    k = rvec / angle
    c, s = torch.cos(angle)[:, :, None], torch.sin(angle)[:, :, None]
    K = torch.zeros(rvec.shape[0], 3, 3, dtype=rvec.dtype, device=rvec.device)
    K[:, 0, 1], K[:, 0, 2] = -k[:, 2], k[:, 1]
    K[:, 1, 0], K[:, 1, 2] = k[:, 2], -k[:, 0]
    K[:, 2, 0], K[:, 2, 1] = -k[:, 1], k[:, 0]
    eye = torch.eye(3, dtype=rvec.dtype, device=rvec.device)[None]
    return eye + s * K + (1 - c) * (K @ K)


class FlameModel:
    """Torch FLAME. Yalnız çene pozu açık (global/boyun/göz = 0, fit.py kamerayı çözer)."""

    JAW = 2

    def __init__(self, arrays: FlameArrays, device: str = "cpu"):
        import torch

        self.a = arrays
        self.device = device
        t = lambda x, dt=torch.float32: torch.as_tensor(x, dtype=dt, device=device)  # noqa: E731
        self.v_template = t(arrays.v_template)
        self.shapedirs = t(arrays.shapedirs)
        self.exprdirs = t(arrays.exprdirs)
        self.posedirs = t(arrays.posedirs)
        self.J_regressor = t(arrays.J_regressor)
        self.weights = t(arrays.weights)
        self.parents = arrays.parents
        self.faces = t(arrays.faces, torch.int64)
        self.n_shape = arrays.shapedirs.shape[2]
        self.n_expr = arrays.exprdirs.shape[2]

    @classmethod
    def load(cls, path: Path = DEFAULT_PKL, device: str | None = None, n_shape: int = 300) -> "FlameModel":
        import torch

        device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        return cls(FlameArrays.from_dict(load_flame_dict(path), n_shape), device)

    @property
    def n_vertices(self) -> int:
        return self.v_template.shape[0]

    def __call__(self, beta=None, psi=None, jaw=None):
        """beta (B, n_shape), psi (B, n_expr), jaw (B, 3) eksen-açı → (B, V, 3) metre."""
        import torch

        B = next((x.shape[0] for x in (beta, psi, jaw) if x is not None), 1)
        v = self.v_template[None].expand(B, -1, -1)
        if beta is not None:
            v = v + torch.einsum("vck,bk->bvc", self.shapedirs[:, :, : beta.shape[1]], beta)
        if psi is not None and self.n_expr:
            v = v + torch.einsum("vck,bk->bvc", self.exprdirs[:, :, : psi.shape[1]], psi)
        if jaw is None:
            return v

        # LBS: yalnız çene ekleminde dönüş; diğer eklemler birim.
        J = torch.einsum("jv,bvc->bjc", self.J_regressor, v)          # (B, 5, 3)
        nj = J.shape[1]
        rots = torch.eye(3, device=v.device)[None, None].repeat(B, nj, 1, 1)
        rots[:, self.JAW] = _rodrigues(jaw)
        pose_feat = (rots[:, 1:] - torch.eye(3, device=v.device)).reshape(B, -1)  # (B, 36)
        v = v + (pose_feat @ self.posedirs.T).reshape(B, -1, 3)

        G = []
        for j in range(nj):
            T = torch.eye(4, device=v.device)[None].repeat(B, 1, 1)
            T[:, :3, :3] = rots[:, j]
            p = self.parents[j]
            T[:, :3, 3] = J[:, j] - (J[:, p] if p >= 0 else 0)
            G.append(T if p < 0 else G[p] @ T)
        G = torch.stack(G, 1)                                           # (B, 5, 4, 4)
        # Eklem dinlenme konumunu çıkar.
        Jh = torch.cat([J, torch.zeros(B, nj, 1, device=v.device)], -1)[..., None]
        G = G - torch.cat([torch.zeros(B, nj, 4, 3, device=v.device), G @ Jh], -1)
        T = torch.einsum("vj,bjmn->bvmn", self.weights, G)
        vh = torch.cat([v, torch.ones(B, v.shape[1], 1, device=v.device)], -1)
        return torch.einsum("bvmn,bvn->bvm", T, vh)[..., :3]
