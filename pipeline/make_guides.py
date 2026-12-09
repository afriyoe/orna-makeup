"""Generate dashboard assets: AI canvases, region guides and the preset gallery.

    python -m pipeline.make_guides
Writes into docs/assets/.
"""
from __future__ import annotations

import json

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from .common import ROOT, load_template
from .preview import SKIN_TONES, _font, face_crop_box, recolor_skin
from .procedural import PRESETS, run_preset

OUT = ROOT / "docs" / "assets"

PRESET_DEMO = {
    "blush_round": {"color": "#ff6f91"},
    "blush_gyaru": {"color": "#ff5c7a"},
    "blush_kawaii": {"color": "#ff6f91"},
    "nose_blush": {"color": "#ff7a8a"},
    "under_eye": {"color": "#5b3a55"},
    "freckles": {"color": "#8a4b2f"},
    "stickers": {"shape": "heart", "color": "#ff4d88"},
    "face_paint_stripes": {"color": "#1b1b1b"},
    "beauty_mark": {},
    "eyeshadow": {"color": "#d0679a", "color2": "#6a1b9a"},
    "smokey_eye": {},
    "eyeliner": {"color": "#111111"},
    "lower_liner": {},
    "eye_glitter": {},
    "lipstick": {"color": "#c2185b"},
    "lip_gloss": {"color": "#ff3d77"},
    "lip_ombre": {},
    "lip_liner": {},
}


def outline(mask, width=2):
    return mask & ~ndi.binary_erosion(mask, iterations=width)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    for name in ("blocky", "realistic"):
        t = load_template(name)
        base = (t.base * 255).astype(np.uint8)
        Image.fromarray(base).save(OUT / f"ai_canvas_{name}.png")  # give THIS to the image AI (paint mode)
        g = t.base.copy()
        colors = {"face": (60, 140, 255), "eyes": (255, 200, 0), "lips": (255, 40, 90)}
        for r, c in colors.items():
            m = t.masks[r]
            g[m] = g[m] * 0.82 + np.array(c) / 255 * 0.18
        im = Image.fromarray((g * 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        arr = np.asarray(im).copy()
        for r, c in colors.items():
            arr[outline(t.masks[r], 3)] = c
            arr[outline(t.cores[r], 2) & (r != "face")] = (255, 255, 255)
        im = Image.fromarray(arr)
        d = ImageDraw.Draw(im)
        a = t.anchors()
        f = _font(22)
        d.text((a["center_x"] - 40, t.meta["face"]["bbox"][1] + 30), "FACE", fill=(20, 60, 160), font=f)
        d.text((t.eye_boxes()[0]["x0"], t.eye_boxes()[0]["y0"] - 60), "EYES", fill=(120, 90, 0), font=f)
        d.text((t.lips_box()["x1"] + 30, t.lips_box()["cy"] - 10), "LIPS", fill=(150, 0, 40), font=f)
        for k in ("cheek_L", "cheek_R", "nose", "forehead", "chin", "under_eye_L", "under_eye_R", "temple_L", "temple_R"):
            x, y = a[k]
            d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(255, 255, 255), width=2)
            d.text((x + 8, y - 8), k, fill=(255, 255, 255), font=_font(13))
        im.save(OUT / f"guide_{name}.png")
        # transparent paint template for Procreate / Photoshop (outlines only)
        tpl = np.zeros((1024, 1024, 4), np.uint8)
        for r, c in colors.items():
            o = outline(t.masks[r], 2)
            tpl[o] = (*c, 255)
        Image.fromarray(tpl, "RGBA").save(OUT / f"paint_outlines_{name}.png")
        # preset gallery
        gal = {}
        base_m = recolor_skin(t, SKIN_TONES["medium"])
        for p in PRESETS:
            part = run_preset(t, p, **PRESET_DEMO.get(p, {}))
            L = part.rgba
            rgb = base_m * (1 - L[..., 3:4]) + L[..., :3] * L[..., 3:4]
            img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).crop(face_crop_box(t))
            img.thumbnail((300, 300))
            fn = f"preset_{name}_{p}.jpg"
            img.save(OUT / fn, quality=85)
            gal[p] = fn
        meta[name] = {"anchors": {k: [round(v[0], 1), round(v[1], 1)] if isinstance(v, tuple) else v for k, v in a.items()},
                      "gallery": gal}
    presets = {}
    import inspect
    for p, (region, fn) in PRESETS.items():
        sig = inspect.signature(fn)
        params = {k: v.default for k, v in sig.parameters.items() if k not in ("t", "_") and v.default is not inspect._empty}
        presets[p] = {"region": region, "params": params, "doc": (fn.__doc__ or "").strip().split("\n")[0]}
    (OUT / "presets.json").write_text(json.dumps({"presets": presets, "templates": meta}, indent=1))
    print("assets written to", OUT)


if __name__ == "__main__":
    main()
