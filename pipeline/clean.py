"""Auto-fix a makeup layer so it passes Roblox UGC validation.

Roblox rejects makeup that has *any* visible pixel outside the region bounds,
including faint, low-alpha specks (glitter brushes, AI noise, resampling halos).
This module removes those risks deterministically.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from .common import Template


def remove_outline(out: np.ndarray, edge_px: int = 7, sigma: float = 4.0) -> int:
    """Remove dark contours/bevels along the edge of every painted shape.

    Painted art often has a dark rim along its edge; under Roblox lighting that reads as an ugly outline.
    We estimate a smooth "interior colour" (normalised blur of the solid core) and, inside an edge band,
    replace any pixel that is DARKER than that interior colour with it. Bright edge highlights are kept,
    the silhouette and alpha are untouched, only dark rims disappear."""
    a = out[..., 3]
    solid = a > 0.5
    core = ndi.binary_erosion(solid, iterations=edge_px)
    if not core.any():
        return 0
    rgb = out[..., :3]
    w = ndi.gaussian_filter(core.astype(np.float32), sigma)
    fill = np.stack([ndi.gaussian_filter(rgb[..., c] * core, sigma) for c in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
    # thin parts far from any core: grow the fill outwards
    have = w > 0.02
    if have.any():
        idx = ndi.distance_transform_edt(~have, return_distances=False, return_indices=True)
        fill = fill[idx[0], idx[1]]
    # the whole rim gets the smooth interior colour (no darker contour, no lighter bevel line), blended in
    # gradually so the colour runs solid all the way to the cut
    d_in = ndi.distance_transform_edt(solid)
    band = (a > 0) & ~core
    t = np.clip(d_in / float(edge_px), 0, 1)[..., None]      # 0 at the cut -> 1 at the core
    keep = t * t  # stay close to the fill colour near the edge, return to original detail inside
    mixed = fill * (1 - keep) + rgb * keep
    rgb[band] = mixed[band]
    return int(band.sum())


def clean_layer(rgba: np.ndarray, t: Template, region: str, margin: int = 2, feather: float = 2.0,
                min_alpha: float = 10 / 255, min_island_px: int = 3, min_island_alpha_sum: float = 1.5,
                no_outline: bool = True, edge_px: int = 7, flatten: float = 0.0):
    """Return (clean_rgba, stats)."""
    out = rgba.copy()
    stats = {}
    if flatten > 0:
        # even out the colour of the whole design (removes painted bevels / inner lines entirely)
        w = out[..., 3] > 0.5
        wf = ndi.gaussian_filter(w.astype(np.float32), flatten)
        sm = np.stack([ndi.gaussian_filter(out[..., c] * w, flatten) for c in range(3)], -1) / np.maximum(wf, 1e-6)[..., None]
        m = (out[..., 3] > 0) & (wf > 1e-3)
        out[..., :3][m] = sm[m]
    if no_outline and flatten <= 0:
        stats["outline_px_repainted"] = remove_outline(out, edge_px=edge_px, sigma=max(4.0, edge_px * 0.4))
    if no_outline:
        # smooth the cut: blur the alpha, then threshold, so the contour is smooth (no staircase/dots)
        a0 = out[..., 3]
        a_s = ndi.gaussian_filter(a0, 0.9)
        # binary alpha: Roblox darkens semi-transparent edge pixels (they show as a dark fringe), so every
        # pixel is either fully opaque or fully empty. The blur before the threshold keeps the contour smooth.
        x = np.clip((a_s - 0.25) / 0.5, 0, 1)
        out[..., 3] = x * x * (3 - 2 * x)  # smooth anti-aliased contour (Marketplace makeup uses soft edges too)
    a = out[..., 3]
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
    # edge-colour halo: a 1-px ring just outside the shape keeps the design colour at alpha 12/255, so when
    # Roblox resamples the texture onto the head the edge never blends with black (no dark fringe)
    out[..., 3] = np.round(a * 255) / 255  # quantise exactly like the saved PNG
    stats["outside_px_after"] = int(((out[..., 3] > 0) & ~allowed).sum())
    stats["coverage_px"] = int((out[..., 3] > 0).sum())
    return out, stats
