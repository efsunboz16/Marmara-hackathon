"""pipeline.contour: gerçek yüz yok. Sentetik daire konturu + dışa bakan normal + en dış aday seçimi."""

import numpy as np

from pipeline.contour import LOWER_OVAL, NOSE_TIP, Contour2D


def _pts(radius):
    pts = np.zeros((478, 2))
    ang = np.linspace(0, np.pi, len(LOWER_OVAL))                  # alt yarım daire (+y aşağı)
    pts[list(LOWER_OVAL)] = np.stack([500 + radius * np.cos(ang), 500 + radius * np.sin(ang)], 1)
    pts[NOSE_TIP] = (500, 500)
    return pts


def test_normals_point_outward_and_select_outermost():
    c = Contour2D(_pts(200), 0, scale=600.0)
    assert (((c.p - 500) * c.n).sum(1) > 0).all()                 # normaller merkezden dışarı
    ang = np.linspace(0, np.pi, 200)
    inner = np.stack([500 + 180 * np.cos(ang), 500 + 180 * np.sin(ang)], 1)
    outer = np.stack([500 + 210 * np.cos(ang), 500 + 210 * np.sin(ang)], 1)
    dev = c.widths_px(np.vstack([inner, outer]))
    assert np.nanmedian(dev) > 5                                  # en dış (210) seçilir: +10 px dışarıda


def test_loss_pulls_contour_inward():
    import torch

    c = Contour2D(_pts(200), 0, scale=600.0, every=1)
    ang = np.linspace(0, np.pi, 300)
    # kamera: x_cam = X (R = I), z = 1, f = 1 → uv = (x, y) + (cx, cy)
    V = torch.tensor(np.stack([230 * np.cos(ang), 230 * np.sin(ang), np.ones_like(ang)], 1), dtype=torch.float32,
                     requires_grad=True)
    cand = torch.arange(len(ang))
    loss = c.loss(V * torch.tensor([1.0, 1.0, 1.0]), cand, torch.zeros(3), torch.zeros(3), 1.0, 500.0, 500.0)
    loss.backward()
    radial = (V.grad[:, :2] * V.detach()[:, :2]).sum(1)
    assert loss.item() > 0 and radial[radial != 0].max() > 0      # gradyan dışarı → iniş içeri çeker
