"""Turn AI-generated images into UV-space makeup layers.

Three AI entry points (all end up as a 1024 UV RGBA layer):

1. paint  – AI *edits* the official skin canvas (ai_canvas_<template>.png) and paints makeup on it.
            We extract only what changed (difference vs. the clean skin), un-blend the colour,
            and auto-correct global colour drift that image models often introduce.
2. stamp  – AI draws ONE motif/sticker (heart, star, flower, butterfly...) on a plain background.
            We key out the background and place the motif at face anchors (mirrored L/R).
3. texture – You already have a UV texture (Procreate / Photoshop / Substance).
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .common import SIZE, Template, empty_layer, load_rgb, load_rgba, srgb_to_lab
from .procedural import Part


# ------------------------------------------------------------------ PAINT

def _crisp_mask(img, base, dE, keep):
    """Opaque, clean-edged mask for graphic face paint / marks.

    Rejects 'skin-like' changes (AI re-shading the skin: brightness shifts with the same hue),
    removes specks, fills pin-holes and gives a 1px anti-aliased edge -> no halo / leaking outline."""
    lab_i, lab_b = srgb_to_lab(img), srgb_to_lab(base)
    dL = lab_i[..., 0] - lab_b[..., 0]
    dab = np.hypot(lab_i[..., 1] - lab_b[..., 1], lab_i[..., 2] - lab_b[..., 2])
    dab = ndi.median_filter(dab, 3)
    dL = ndi.median_filter(dL, 3)
    m = (dE > 9) & ((dab > 7) | (np.abs(dL) > 22)) & keep
    m = ndi.binary_opening(m, iterations=1)
    lab, n = ndi.label(m)
    if n:
        sizes = ndi.sum(np.ones_like(dE), lab, index=np.arange(1, n + 1))
        m = np.isin(lab, np.where(sizes >= 15)[0] + 1)
    holes = ndi.binary_fill_holes(m) & ~m
    hl, hn = ndi.label(holes)
    if hn:
        hs = ndi.sum(np.ones_like(dE), hl, index=np.arange(1, hn + 1))
        m |= np.isin(hl, np.where(hs < 80)[0] + 1)
    m = ndi.binary_closing(m, iterations=1)
    m = (ndi.gaussian_filter(m.astype(np.float32), 1.6) > 0.5) & keep  # round off jagged contours
    return m


def extract_paint(t: Template, edited_path, region: str, threshold: float = 7.0, full: float = 32.0,
                  match_colors: bool = True, finish: str = "satin", exclude=(), edge: str = "auto") -> Part:
    """edge: 'crisp' (graphic face paint / marks: opaque, clean outline), 'soft' (blush, eyeshadow fades),
    'auto' = crisp for the face region, soft for eyes/lips."""
    base = t.base
    img = load_rgb_square(edited_path)
    notes = []
    img, how = align_to_base(img, base)
    if how:
        notes.append(how)
    # (a) global colour drift correction using pixels far away from every region
    if match_colors:
        anyregion = t.masks["face"] | t.masks["eyes"] | t.masks["lips"]
        far = ~ndi.binary_dilation(anyregion, iterations=12)
        if far.sum() > 5000:
            gain = np.median(base[far], 0) / np.maximum(np.median(img[far], 0), 1e-3)
            gain = np.clip(gain, 0.75, 1.33)
            img = np.clip(img * gain, 0, 1)
            notes.append(f"colour drift corrected (gain {np.round(gain, 3).tolist()})")
    # (b) alpha from perceptual difference
    dE = np.linalg.norm(srgb_to_lab(img) - srgb_to_lab(base), axis=-1)
    dE = ndi.median_filter(dE, 3)  # suppress JPEG / diffusion noise
    hard = np.clip((dE - threshold) / max(full - threshold, 1e-3), 0, 1)
    # hysteresis: near confident strokes, accept much softer changes (keeps blush / shadow fades)
    near = ndi.binary_dilation(hard > 0.25, iterations=28)
    soft_t = max(2.5, threshold * 0.4)
    soft = np.clip((dE - soft_t) / max(full - soft_t, 1e-3), 0, 1)
    alpha = np.where(near, np.maximum(hard, soft), hard)
    alpha = ndi.gaussian_filter(alpha, 0.8)
    # (c) un-blend colour: img = base*(1-a) + c*a  ->  c = base + (img-base)/a
    a3 = np.maximum(alpha[..., None], 0.15)
    col = np.clip(base + (img - base) / a3, 0, 1)
    layer = empty_layer()
    layer[..., :3] = np.where(alpha[..., None] > 0, col, img)
    keep = t.masks[region].copy()
    for r in exclude:  # e.g. face layer from a full-face AI paint: leave eyes/lips to their own decals
        if r != region:
            keep &= ~(ndi.binary_dilation(t.masks[r], iterations=2) if r != "face" else t.masks[r])
    mode = edge if edge != "auto" else ("crisp" if region == "face" else "soft")
    if mode == "crisp":
        m = _crisp_mask(img, base, dE, keep)
        # edge pixels in the AI image are paint+skin blends (= the brownish 'leaking outline');
        # give them the colour of the nearest solid interior pixel instead
        interior = ndi.binary_erosion(m, iterations=2)
        if interior.any():
            idx = ndi.distance_transform_edt(~interior, return_distances=False, return_indices=True)
            col_fixed = img[tuple(idx)]
            ring = m & ~interior
            img2 = img.copy()
            img2[ring] = col_fixed[ring]
        else:
            img2 = img
        a = np.clip(ndi.gaussian_filter(m.astype(np.float32), 0.7) * 1.15, 0, 1) * keep
        layer[..., :3] = img2
        layer[..., 3] = a
        notes.append(f"crisp edges: {int(m.sum())} px solid paint (skin re-shading ignored)")
        return Part(layer, finish, notes=notes)
    layer[..., 3] = alpha * keep
    notes.append(f"changed area: {int((alpha > 0).sum())} px (dE threshold {threshold})")
    return Part(layer, finish, notes=notes)


def load_rgb_square(path):
    """Load an AI result; if it is not square (ChatGPT may answer 1024x1536), centre-crop to square first."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    if w != h:
        s = min(w, h)
        im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    return np.asarray(im.resize((SIZE, SIZE), Image.LANCZOS), np.float32) / 255


def align_to_base(img, base):
    """Image models (esp. ChatGPT) often redraw the canvas slightly shifted/scaled.
    Register the AI image back onto the official canvas with an ECC affine fit
    (on blurred grayscale, so painted makeup barely influences it). Returns (img, note)."""
    try:
        import cv2
    except ImportError:
        return img, ""
    small = 256
    g = lambda a: cv2.GaussianBlur(cv2.cvtColor((cv2.resize(a, (small, small)) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY), (0, 0), 2).astype(np.float32) / 255
    gb, gi = g(base), g(img)
    before = float(np.corrcoef(gb.ravel(), gi.ravel())[0, 1])
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(gb, gi, warp, cv2.MOTION_AFFINE,
                                       (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), None, 5)
    except cv2.error:
        return img, ""
    sx, sy = np.linalg.norm(warp[:, 0]), np.linalg.norm(warp[:, 1])
    tx, ty = warp[0, 2] / small, warp[1, 2] / small
    if not (0.8 < sx < 1.25 and 0.8 < sy < 1.25 and abs(tx) < 0.15 and abs(ty) < 0.15):
        return img, "alignment skipped (transform too large)"
    full = warp.copy()
    full[:, 2] *= SIZE / small
    aligned = cv2.warpAffine(img, full, (SIZE, SIZE), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    after = float(np.corrcoef(gb.ravel(), g(aligned).ravel())[0, 1])
    if after <= before + 0.002:
        return img, ""
    return aligned, f"auto-aligned AI image (corr {before:.3f}→{after:.3f}, scale {sx:.3f}/{sy:.3f}, shift {tx*SIZE:.0f},{ty*SIZE:.0f}px)"


# ------------------------------------------------------------------ STAMP

def key_background(path, tolerance: float = 38.0, soft: float = 18.0) -> np.ndarray:
    """Remove a flat background (white / green / any border colour). Returns RGBA float."""
    im = Image.open(path).convert("RGBA")
    arr = np.asarray(im, np.float32) / 255
    if arr[..., 3].min() < 0.99:  # already transparent PNG
        rgba = arr
    else:
        rgb = arr[..., :3]
        border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
        bg = np.median(border, 0)
        d = np.linalg.norm(srgb_to_lab(rgb) - srgb_to_lab(bg[None, None, :]), axis=-1)
        a = np.clip((d - tolerance + soft) / (2 * soft), 0, 1)
        # keep only regions not connected to the border background
        filled = ndi.binary_fill_holes(a > 0.5)
        a = np.where(filled & (a <= 0.5), 1.0, a)  # white highlights inside the motif stay opaque
        a = np.clip(a, 0, 1)
        # despill: pull colour away from bg at semi-transparent edges
        a3 = np.maximum(a[..., None], 0.2)
        rgb = np.clip((rgb - bg * (1 - a3)) / a3, 0, 1)
        rgba = np.concatenate([rgb, a[..., None]], -1)
    # crop to content
    ys, xs = np.where(rgba[..., 3] > 0.05)
    if len(xs) == 0:
        raise ValueError(f"No motif found in {path} — use a plain background with one clear object.")
    return rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _paste(dst: np.ndarray, motif: np.ndarray, cx: float, cy: float, width_px: float, rot: float, flip: bool):
    h, w = motif.shape[:2]
    pm = np.concatenate([motif[..., :3] * motif[..., 3:4], motif[..., 3:4]], -1)
    im = Image.fromarray((pm * 255).astype(np.uint8), "RGBA")
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    scale = width_px / w
    im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    a = np.asarray(im, np.float32) / 255
    hh, ww = a.shape[:2]
    x0, y0 = int(round(cx - ww / 2)), int(round(cy - hh / 2))
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(SIZE, x0 + ww), min(SIZE, y0 + hh)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    src = a[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
    d = dst[dy0:dy1, dx0:dx1]
    sa = src[..., 3:4]
    d_pm = d[..., :3] * d[..., 3:4]
    out_a = sa + d[..., 3:4] * (1 - sa)
    out_pm = src[..., :3] + d_pm * (1 - sa)
    d[..., :3] = np.where(out_a > 1e-5, out_pm / np.maximum(out_a, 1e-5), 0)
    d[..., 3:4] = out_a


STAMP_ANCHORS = {
    "cheeks": ["cheek_L", "cheek_R"], "under_eye": ["under_eye_L", "under_eye_R"],
    "temples": ["temple_L", "temple_R"], "nose": ["nose"], "nose_bridge": ["nose_bridge"],
    "forehead": ["forehead"], "chin": ["chin"], "cheek_L": ["cheek_L"], "cheek_R": ["cheek_R"],
    "eyes": ["eye_L", "eye_R"], "lips": ["lips"],
}


def stamp(t: Template, motif_path, anchor: str = "cheeks", size: float = 0.35, rotate: float = 0.0,
          mirror: bool = True, offset=(0.0, 0.0), scatter: int = 0, scatter_spread: float = 0.5,
          seed: int = 5, opacity: float = 1.0, finish: str = "gloss") -> Part:
    """size = motif width relative to eye width. offset = (dx, dy) in eye widths."""
    motif = key_background(motif_path)
    a = t.anchors()
    ew = a["eye_w"]
    layer = empty_layer()
    rng = np.random.default_rng(seed)
    for key in STAMP_ANCHORS[anchor]:
        cx, cy = a[key]
        right_side = cx > a["center_x"]
        sgn = 1 if right_side else -1
        flip = mirror and not right_side
        ox, oy = offset[0] * ew * (sgn if mirror else 1), offset[1] * ew
        if scatter:
            for _ in range(scatter):
                s = size * rng.uniform(0.45, 1.0)
                _paste(layer, motif, cx + ox + rng.normal(0, scatter_spread * ew * 0.5),
                       cy + oy + rng.normal(0, scatter_spread * ew * 0.3), s * ew,
                       rotate * (sgn if mirror else 1) + rng.uniform(-25, 25), flip)
        else:
            _paste(layer, motif, cx + ox, cy + oy, size * ew, rotate * (sgn if mirror else 1), flip)
    layer[..., 3] *= opacity
    return Part(layer, finish)


# ------------------------------------------------------------------ PLACE (your own finished artwork)

def key_artwork(path, key: str = "auto") -> np.ndarray:
    """Cut out a finished artwork. key: auto | black (glow art on black, keeps soft glow) | white | none."""
    im = Image.open(path).convert("RGBA")
    arr = np.asarray(im, np.float32) / 255
    if key == "none" or arr[..., 3].min() < 0.99:
        return arr
    rgb = arr[..., :3]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(border, 0)
    if key == "auto":
        key = "black" if bg.max() < 0.12 else ("white" if bg.min() > 0.88 else "flat")
    if key == "black":   # un-screen: alpha = brightness, colour = rgb / alpha (keeps glow edges clean)
        a = np.clip((rgb.max(-1) - 0.06) / 0.94, 0, 1)
        a = np.where(a < 0.08, 0, a)
        col = np.clip(rgb / np.maximum(a[..., None], 1e-3), 0, 1)
        return np.concatenate([col, a[..., None]], -1)
    if key == "white":
        a = np.clip((1 - rgb.min(-1) - 0.06) / 0.94, 0, 1)
        a = np.where(a < 0.08, 0, a)
        col = np.clip(1 - (1 - rgb) / np.maximum(a[..., None], 1e-3), 0, 1)
        return np.concatenate([col, a[..., None]], -1)
    return key_background(path)


def eye_clear_mask(t: Template, margin: float = 14.0, feather: float = 5.0) -> np.ndarray:
    """1 everywhere except a clean zone around both eyes (eyelids + margin), soft edge."""
    if margin <= 0:
        return np.ones_like(t.base[..., 0])
    d = ndi.distance_transform_edt(~t.cores["eyes"])
    return np.clip((d - margin) / max(feather, 1e-3), 0, 1).astype(np.float32)


# Placement presets, relative to the template anchors so they fit blocky AND realistic heads.
# dx: horizontal offset from the face centre in eye-widths (+ = character's LEFT = image right),
# ty: 0 = forehead anchor .. 1 = chin anchor, w: artwork width in eye-widths.
# 'side_full' was tuned against 3D renders to match the classic "flame from temple to jaw" look.
PLACE_PRESETS = {
    "side_full":  {"dx": 1.00, "ty": 0.49, "w": 2.90, "clear_eyes": 10},   # dahi samping -> pipi -> rahang
    "cheek":      {"dx": 1.02, "ty": 0.57, "w": 1.60, "clear_eyes": 10},   # pipi
    "under_eye":  {"dx": 0.93, "ty": 0.42, "w": 1.30, "clear_eyes": 8},    # bawah mata
    "around_eye": {"dx": 0.93, "ty": 0.27, "w": 1.70, "clear_eyes": 0},    # mengelilingi mata
    "temple":     {"dx": 1.35, "ty": 0.22, "w": 1.20, "clear_eyes": 10},   # pelipis
    "forehead":   {"dx": 0.00, "ty": 0.10, "w": 2.40, "clear_eyes": 10},   # dahi tengah
    "nose":       {"dx": 0.00, "ty": 0.55, "w": 1.10, "clear_eyes": 10},   # hidung
    "chin":       {"dx": 0.00, "ty": 0.98, "w": 1.60, "clear_eyes": 0},    # dagu
}


def place_preset(t: Template, name: str, side: str = "left"):
    pr = PLACE_PRESETS[name]
    a = t.anchors()
    sgn = 1 if side == "left" else -1
    x = a["center_x"] + sgn * pr["dx"] * a["eye_w"]
    y = a["forehead"][1] + pr["ty"] * (a["chin"][1] - a["forehead"][1])
    return {"x": x, "y": y, "width": pr["w"] * a["eye_w"], "clear_eyes": pr["clear_eyes"], "flip": side == "right"}


def place(t: Template, image_path, x: float = None, y: float = None, width: float = None, rotate: float = 0.0,
          flip: bool = None, key: str = "auto", opacity: float = 1.0, finish: str = "satin",
          clear_eyes: float = None, at: str = None, side: str = "left") -> Part:
    """Paste YOUR artwork exactly as drawn. x/y = centre in the 1024 UV canvas, width = px, rotate = degrees.
    clear_eyes = px of clean skin kept around the eyes (0 = paint may touch the lids)."""
    pre = place_preset(t, at or "side_full", side)
    x = pre["x"] if x is None else x
    y = pre["y"] if y is None else y
    width = pre["width"] if width is None else width
    clear_eyes = pre["clear_eyes"] if clear_eyes is None else clear_eyes
    flip = pre["flip"] if flip is None else flip
    art = key_artwork(image_path, key)
    ys, xs = np.where(art[..., 3] > 0.02)
    if len(xs):
        art = art[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    layer = empty_layer()
    _paste(layer, art, x, y, width, -rotate, flip)
    layer[..., 3] *= opacity * eye_clear_mask(t, clear_eyes)
    return Part(layer, finish, notes=[f"placed artwork at ({x:.0f},{y:.0f}) w={width:.0f}px rot={rotate:.0f}° key={key}"])


# ------------------------------------------------------------------ TEXTURE

def from_texture(path, finish: str = "satin", alpha_from_black: bool = False) -> Part:
    layer = load_rgba(path)
    if alpha_from_black and layer[..., 3].min() > 0.99:
        lum = layer[..., :3].max(-1)
        layer[..., 3] = np.clip(lum * 1.5, 0, 1)
    return Part(layer, finish)
