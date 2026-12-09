"""Auto-fix a makeup layer so it passes Roblox UGC validation.

Roblox rejects makeup that has *any* visible pixel outside the region bounds,
including faint, low-alpha specks (glitter brushes, AI noise, resampling halos).
This module removes those risks deterministically.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from .common import Template


def clean_layer(rgba: np.ndarray, t: Template, region: str, margin: int = 2, feather: float = 2.0,
                min_alpha: float = 10 / 255, min_island_px: int = 3, min_island_alpha_sum: float = 1.5):
    """Return (clean_rgba, stats)."""
    out = rgba.copy()
    a = out[..., 3]
    stats = {}
    allowed = t.masks[region]
    stats["outside_px_before"] = int(((a > 0) & ~allowed).sum())

    # 1) hard clip to the region, keeping a safety margin + soft feather inside the edge
    dist = ndi.distance_transform_edt(allowed)
    ramp = np.clip((dist - margin) / max(feather, 1e-3), 0, 1)
    a = a * ramp

    # 2) kill faint pixels (the #1 cause of rejection)
    faint = (a > 0) & (a < min_alpha)
    stats["faint_px_removed"] = int(faint.sum())
    a[faint] = 0

    # 3) drop tiny isolated islands (noise specks)
    lab, n = ndi.label(a > 0)
    removed = 0
    if n:
        sizes = ndi.sum(np.ones_like(a), lab, index=np.arange(1, n + 1))
        asum = ndi.sum(a, lab, index=np.arange(1, n + 1))
        bad = np.where((sizes < min_island_px) | (asum < min_island_alpha_sum))[0] + 1
        if len(bad):
            kill = np.isin(lab, bad)
            removed = int(kill.sum())
            a[kill] = 0
    stats["island_px_removed"] = removed

    # 4) colour bleed into transparent pixels (prevents dark halos when mip-mapped)
    covered = a > 0
    if covered.any():
        idx = ndi.distance_transform_edt(~covered, return_distances=False, return_indices=True)
        out[..., :3] = out[..., :3][tuple(idx)]
    out[..., 3] = np.round(a * 255) / 255  # quantise exactly like the saved PNG
    stats["outside_px_after"] = int(((out[..., 3] > 0) & ~allowed).sum())
    stats["coverage_px"] = int((out[..., 3] > 0).sum())
    return out, stats
