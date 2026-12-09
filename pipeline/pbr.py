"""PBR map generation for makeup layers.

Roblox makeup decals carry 4 maps, matching the official template naming:
  *_ALB.png  RGBA albedo (alpha = makeup coverage)
  *_MET.png  8-bit grayscale metalness
  *_RGH.png  8-bit grayscale roughness
  *_NOR.png  RGB tangent-space normal map, OpenGL convention (green = +V / up)
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from .common import SIZE

# finish -> (roughness, metalness, bump strength)
FINISHES = {
    "matte": (0.85, 0.0, 0.0),
    "satin": (0.55, 0.0, 0.0),
    "velvet": (0.95, 0.0, 0.0),
    "gloss": (0.15, 0.0, 0.6),
    "shimmer": (0.35, 0.35, 0.0),
    "glitter": (0.28, 0.75, 1.0),
    "metallic": (0.22, 0.9, 0.0),
    "chrome": (0.08, 1.0, 0.0),
}


def finish_maps(alpha: np.ndarray, finish: str, sparkle: np.ndarray | None = None, seed: int = 1):
    """Return (rough, metal, height) float maps for one part."""
    r, m, bump = FINISHES.get(finish, FINISHES["satin"])
    rough = np.full((SIZE, SIZE), r, np.float32)
    metal = np.full((SIZE, SIZE), m, np.float32)
    height = alpha.astype(np.float32) * 0.0
    if finish in ("glitter", "shimmer"):
        rng = np.random.default_rng(seed)
        noise = rng.random((SIZE, SIZE)).astype(np.float32)
        flakes = (noise > (0.93 if finish == "glitter" else 0.97)).astype(np.float32)
        if sparkle is not None:
            flakes = np.maximum(flakes, (sparkle > 0.3).astype(np.float32))
        metal = np.clip(metal + flakes * 0.25, 0, 1)
        rough = np.clip(rough - flakes * 0.2, 0, 1)
        height = flakes * 0.6 + ndi.gaussian_filter(noise, 0.7) * 0.15
    elif bump > 0:
        height = ndi.gaussian_filter(alpha.astype(np.float32), 2.0) * bump
    return rough, metal, height


def height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Height map -> OpenGL tangent-space normal (RGB 0..1)."""
    if not np.any(height):
        n = np.zeros((SIZE, SIZE, 3), np.float32)
        n[..., 0] = 0.5
        n[..., 1] = 0.5
        n[..., 2] = 1.0
        return n
    dx = ndi.sobel(height, axis=1) / 8.0
    dy = ndi.sobel(height, axis=0) / 8.0  # +row = down in image = -V
    nx = -dx * strength
    ny = dy * strength  # OpenGL: green points up (+V) -> invert row gradient
    nz = np.ones_like(nx)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / l, ny / l, nz / l], -1)
    return n * 0.5 + 0.5


def dilate_values(value: np.ndarray, alpha: np.ndarray, fill: float | None = None) -> np.ndarray:
    """Extend values from covered pixels into transparent ones (avoids edge artifacts)."""
    covered = alpha > 0.02
    if not covered.any():
        return np.full_like(value, fill if fill is not None else 0.0)
    idx = ndi.distance_transform_edt(~covered, return_distances=False, return_indices=True)
    return value[tuple(idx)]
