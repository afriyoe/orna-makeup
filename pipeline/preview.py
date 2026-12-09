"""2D previews: UV composite, face crop and skin-tone grid (no Blender needed)."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .common import Template, composite_on

SKIN_TONES = {  # target mean skin colours (sRGB 0..1)
    "light": (0.96, 0.82, 0.72),
    "medium": (0.86, 0.64, 0.50),
    "tan": (0.70, 0.48, 0.34),
    "deep": (0.42, 0.27, 0.19),
}


def recolor_skin(t: Template, target):
    face = t.masks["face"]
    mean = t.base[face].mean(0)
    return np.clip(t.base * (np.array(target) / mean), 0, 1)


def face_crop_box(t: Template, pad: int = 30):
    x0, y0, x1, y1 = t.meta["face"]["bbox"]
    return max(0, x0 - pad), max(0, y0 - pad), min(1024, x1 + pad), min(1024, y1 + pad)


def to_img(rgb):
    return Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB")


def composite_all(base_rgb, layers):
    out = base_rgb.copy()
    for L in layers:
        out = composite_on(out, L)
    return out


def face_preview(t: Template, layers, size: int = 768, base=None):
    rgb = composite_all(t.base if base is None else base, layers)
    im = to_img(rgb).crop(face_crop_box(t))
    im.thumbnail((size, size), Image.LANCZOS)
    return im


def tone_grid(t: Template, layers, cell: int = 384):
    tiles = []
    for name, tone in SKIN_TONES.items():
        im = face_preview(t, layers, cell, recolor_skin(t, tone))
        canvas = Image.new("RGB", (cell, cell + 28), (24, 20, 28))
        canvas.paste(im, ((cell - im.width) // 2, 0))
        d = ImageDraw.Draw(canvas)
        d.text((10, cell + 7), name, fill=(240, 220, 235), font=_font(16))
        tiles.append(canvas)
    grid = Image.new("RGB", (cell * 4, cell + 28), (24, 20, 28))
    for i, tile in enumerate(tiles):
        grid.paste(tile, (i * cell, 0))
    return grid


def layer_thumb(t: Template, layer, size: int = 420):
    """Product-style thumbnail of a single layer on the medium skin tone."""
    return face_preview(t, [layer], size, recolor_skin(t, SKIN_TONES["medium"]))


def _font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            pass
    return ImageFont.load_default()
