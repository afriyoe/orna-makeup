"""Procedural makeup generators (no AI needed).

Every generator returns a Part: an RGBA layer in UV space plus PBR hints.
All geometry is derived from the official region masks, so the shapes follow the
template face automatically (works for both `blocky` and `realistic`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from .common import SIZE, Template, empty_layer, hex_to_rgb

SS = 4  # supersampling for vector shapes


@dataclass
class Part:
    rgba: np.ndarray
    finish: str = "satin"
    sparkle: np.ndarray | None = None  # optional 0..1 map for glitter normals/metal
    notes: list = field(default_factory=list)


# ---------------------------------------------------------------- utilities

def _grid():
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    return x, y


def radial(cx, cy, rx, ry=None, power=2.0, angle=0.0):
    """Soft radial falloff 1 at centre -> 0 at radius."""
    ry = ry or rx
    x, y = _grid()
    dx, dy = x - cx, y - cy
    if angle:
        ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        dx, dy = dx * ca + dy * sa, -dx * sa + dy * ca
    d = np.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    s = np.clip(1 - d, 0, 1)
    s = s * s * (3 - 2 * s)  # smoothstep
    return s ** (power / 2.0)


def smooth(m, sigma):
    return ndi.gaussian_filter(m.astype(np.float32), sigma) if sigma > 0 else m.astype(np.float32)


def colorize(alpha, color, color2=None, t=None):
    """Make an RGBA layer of `color` (optionally blended to color2 by map t)."""
    c1 = hex_to_rgb(color)
    out = empty_layer()
    if color2 is not None and t is not None:
        c2 = hex_to_rgb(color2)
        out[..., :3] = c1 * (1 - t[..., None]) + c2 * t[..., None]
    else:
        out[..., :3] = c1
    out[..., 3] = np.clip(alpha, 0, 1)
    return out


def canvas():
    im = Image.new("L", (SIZE * SS, SIZE * SS), 0)
    return im, ImageDraw.Draw(im)


def canvas_to_alpha(im, blur=0.6):
    a = np.asarray(im.resize((SIZE, SIZE), Image.LANCZOS), np.float32) / 255
    return smooth(a, blur) if blur else a


def shape_points(kind, cx, cy, r, rot=0.0):
    pts = []
    if kind == "star":
        for i in range(10):
            ang = math.radians(rot - 90 + i * 36)
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    elif kind == "sparkle":  # 4-point twinkle
        for i in range(8):
            ang = math.radians(rot - 90 + i * 45)
            rr = r if i % 2 == 0 else r * 0.22
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    elif kind == "heart":
        for i in range(60):
            t = 2 * math.pi * i / 60
            x = 16 * math.sin(t) ** 3
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            x, y = x * ca - y * sa, x * sa + y * ca
            pts.append((cx + x * r / 17, cy + y * r / 17))
    elif kind == "diamond":
        pts = [(cx, cy - r), (cx + r * 0.6, cy), (cx, cy + r), (cx - r * 0.6, cy)]
    return pts


def draw_shape(draw, kind, cx, cy, r, rot=0.0, fill=255):
    s = SS
    if kind in ("dot", "circle"):
        draw.ellipse([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s], fill=fill)
    elif kind == "moon":
        draw.ellipse([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s], fill=fill)
        o = r * 0.45
        draw.ellipse([(cx - r + o) * s, (cy - r - o * 0.3) * s, (cx + r + o) * s, (cy + r - o * 0.3) * s], fill=0)
    else:
        pts = shape_points(kind, cx, cy, r, rot)
        draw.polygon([(x * s, y * s) for x, y in pts], fill=fill)


def eye_edge(t: Template, side: int, which: str = "top"):
    """Edge of the eye opening (the eyes 'core' = where the eyeball shows), inner -> outer corner.

    which='top'    -> upper lash line (eyeliner / lid colour start here)
    which='bottom' -> lower lash line
    """
    comp = t.eye_boxes()[side]
    core = t.cores["eyes"]
    pts = []
    for x in range(comp["x0"], comp["x1"] + 1):
        col = np.where(core[comp["y0"]:comp["y1"] + 1, x])[0]
        if len(col):
            y = col.min() if which == "top" else col.max()
            pts.append((float(x), float(comp["y0"] + y)))
    centre = t.anchors()["center_x"]
    if abs(pts[0][0] - centre) > abs(pts[-1][0] - centre):
        pts = pts[::-1]
    ys = ndi.uniform_filter1d(np.array([p[1] for p in pts]), 9, mode="nearest")
    return [(p[0], float(y)) for p, y in zip(pts, ys)]


def lash_line(t: Template, side: int):
    """Upper lash line. Realistic heads: bottom edge of the eye core (core = eyelid);
    blocky heads: top edge (core = painted eye opening). Verified with 3D renders."""
    if t.meta.get("lash_lines"):  # measured lid rim (realistic template)
        L = sorted(t.meta["lash_lines"], key=lambda l: l["x0"])[side]
        xs = np.linspace(L["x0"], L["x1"], 60)
        ys = np.polyval(L["coef"], xs)
        pts = list(zip(xs.tolist(), ys.tolist()))
        centre = t.anchors()["center_x"]
        if abs(pts[0][0] - centre) > abs(pts[-1][0] - centre):
            pts = pts[::-1]
        return pts
    return eye_edge(t, side, t.meta.get("lash_edge", "top"))


def lash_y(t: Template, comp: dict) -> float:
    h = comp["y1"] - comp["y0"]
    return comp["y1"] - 0.08 * h if t.meta.get("lash_edge") == "bottom" else comp["y0"] + 0.35 * h


# ---------------------------------------------------------------- FACE

def blush_round(t, color="#ff7a9a", opacity=0.55, size=1.0, height=0.0, spread_x=1.25, **_):
    a = t.anchors()
    r = 0.55 * a["eye_w"] * size
    al = np.zeros((SIZE, SIZE), np.float32)
    for k in ("cheek_L", "cheek_R"):
        cx, cy = a[k]
        al = np.maximum(al, radial(cx, cy - height * r, r * spread_x, r, power=1.6))
    return Part(colorize(smooth(al, 3) * opacity, color), "satin")


def blush_gyaru(t, color="#ff5c7a", opacity=0.6, size=1.0, **_):
    """Wide band across cheeks + nose (Japanese gyaru / 'drunk' blush)."""
    a = t.anchors()
    cy = (a["cheek_L"][1] * 0.6 + a["under_eye_L"][1] * 0.4)
    half_w = (a["cheek_R"][0] - a["cheek_L"][0]) / 2 + 0.55 * a["eye_w"] * size
    al = radial(a["center_x"], cy, half_w, 0.32 * a["eye_w"] * size, power=1.4)
    al = np.maximum(al, blush_round(t, color, 1.0, size * 0.9).rgba[..., 3] * 0.85)
    return Part(colorize(smooth(al, 4) * opacity, color), "satin")


def blush_kawaii(t, color="#ff6f91", opacity=0.6, line_color="#ffffff", lines=3, size=1.0, **_):
    """Anime blush: soft oval + short diagonal shine strokes."""
    base = blush_round(t, color, opacity, size).rgba
    a = t.anchors()
    im, d = canvas()
    r = 0.55 * a["eye_w"] * size
    for k, sgn in (("cheek_L", 1), ("cheek_R", 1)):
        cx, cy = a[k]
        step = r * 0.32
        for i in range(lines):
            x = cx + (i - (lines - 1) / 2) * step
            d.line([((x + r * 0.10) * SS, (cy - r * 0.28) * SS), ((x - r * 0.10) * SS, (cy + r * 0.28) * SS)],
                   fill=255, width=int(max(2, r * 0.09) * SS))
    la = canvas_to_alpha(im, 0.8) * 0.9
    lines_layer = colorize(la, line_color)
    from .common import over
    return Part(over(base, lines_layer), "satin")


def under_eye(t, color="#5b3a55", opacity=0.45, size=1.0, **_):
    """Soft tired / emo under-eye shadow."""
    a = t.anchors()
    al = np.zeros((SIZE, SIZE), np.float32)
    for k in ("under_eye_L", "under_eye_R"):
        cx, cy = a[k]
        al = np.maximum(al, radial(cx, cy, 0.62 * a["eye_w"] * size, 0.22 * a["eye_w"] * size, power=1.3))
    return Part(colorize(smooth(al, 3) * opacity, color), "matte")


def freckles(t, color="#8a4b2f", opacity=0.75, count=70, size=1.0, seed=7, area="cheeks_nose", **_):
    a = t.anchors()
    rng = np.random.default_rng(seed)
    im, d = canvas()
    centres = []
    if area in ("cheeks_nose", "cheeks"):
        centres += [a["cheek_L"], a["cheek_R"]]
    if area in ("cheeks_nose", "nose"):
        centres += [a["nose_bridge"], a["nose"]]
    spread = 0.55 * a["eye_w"] * size
    n = 0
    while n < count:
        cx, cy = centres[rng.integers(len(centres))]
        x = cx + rng.normal(0, spread * 0.55)
        y = cy - spread * 0.25 + rng.normal(0, spread * 0.32)
        r = rng.uniform(1.4, 3.2) * size
        alpha = int(rng.uniform(140, 255))
        draw_shape(d, "dot", x, y, r, fill=alpha)
        n += 1
    al = canvas_to_alpha(im, 0.5) * opacity
    return Part(colorize(al, color), "matte")


def stickers(t, shape="heart", color="#ff4d88", opacity=0.95, anchor="cheeks", size=1.0, count=1,
             rotate=0, spread=0.0, seed=3, finish="gloss", **_):
    """Procedural stickers (heart / star / sparkle / moon / diamond / dot) at anchors."""
    a = t.anchors()
    rng = np.random.default_rng(seed)
    pos = {
        "cheeks": [a["cheek_L"], a["cheek_R"]],
        "under_eye": [a["under_eye_L"], a["under_eye_R"]],
        "temples": [a["temple_L"], a["temple_R"]],
        "nose": [a["nose"]], "forehead": [a["forehead"]], "chin": [a["chin"]],
        "cheek_L": [a["cheek_L"]], "cheek_R": [a["cheek_R"]],
    }[anchor]
    im, d = canvas()
    r = 0.16 * a["eye_w"] * size
    # one random layout, mirrored on the other side -> symmetric look
    layout = []
    for i in range(count):
        ox = rng.normal(0, spread * a["eye_w"]) if spread else 0
        oy = rng.normal(0, spread * a["eye_w"] * 0.6) if spread else 0
        layout.append((ox, oy, r * (rng.uniform(0.55, 1.0) if count > 1 else 1.0)))
    for (cx, cy) in pos:
        mirror = 1 if cx >= a["center_x"] else -1
        for ox, oy, rr in layout:
            draw_shape(d, shape, cx + ox * mirror, cy + oy, rr, rot=rotate * mirror)
    return Part(colorize(canvas_to_alpha(im, 0.6) * opacity, color), finish)


def face_paint_stripes(t, color="#1b1b1b", opacity=0.9, stripes=2, size=1.0, **_):
    """Warpaint stripes across the cheeks."""
    a = t.anchors()
    im, d = canvas()
    w = 0.10 * a["eye_w"] * size
    for k in ("cheek_L", "cheek_R"):
        cx, cy = a[k]
        sgn = -1 if cx < a["center_x"] else 1
        for i in range(stripes):
            y = cy - 0.25 * a["eye_w"] + i * w * 2.1
            x0 = cx - sgn * 0.45 * a["eye_w"]
            x1 = cx + sgn * 0.45 * a["eye_w"]
            d.line([(x0 * SS, y * SS), (x1 * SS, (y + 0.06 * a["eye_w"]) * SS)], fill=255, width=int(w * SS))
    return Part(colorize(canvas_to_alpha(im, 1.2) * opacity, color), "matte")


def beauty_mark(t, color="#3a2219", opacity=0.9, side="R", size=1.0, **_):
    a = t.anchors()
    cx, cy = a["lip_corner_" + side]
    sgn = -1 if side == "L" else 1
    im, d = canvas()
    draw_shape(d, "dot", cx + sgn * 0.12 * a["eye_w"], cy - 0.18 * a["eye_w"], 3.2 * size)
    return Part(colorize(canvas_to_alpha(im, 0.5) * opacity, color), "matte")


def nose_blush(t, color="#ff7a8a", opacity=0.5, size=1.0, **_):
    a = t.anchors()
    al = radial(a["nose"][0], a["nose"][1], 0.45 * a["eye_w"] * size, 0.18 * a["eye_w"] * size, power=1.5)
    return Part(colorize(smooth(al, 3) * opacity, color), "satin")


# ---------------------------------------------------------------- EYES

def _eye_zone(t, spread):
    """Distance-based falloff upward from the lash line, limited to the eyes mask."""
    core = t.cores["eyes"]
    grow = ndi.binary_dilation(core, iterations=max(1, int(spread)))
    d = ndi.distance_transform_edt(~core)
    fall = np.clip(1 - d / max(spread, 1), 0, 1)
    return np.where(grow | core, np.maximum(fall, core.astype(np.float32)), 0)


def eyeshadow(t, color="#c86b98", color2=None, opacity=0.75, spread=26, lift=0.35, lower=0.25, **_):
    """Gradient eyeshadow on the lid (above the eye opening), fading up to the brow bone.

    color  = lid colour (at the lash line); color2 = crease / outer colour (optional gradient).
    lower  = strength of the soft smudge under the eye (0 = none).
    """
    core = t.cores["eyes"]
    zone = _eye_zone(t, spread)
    yy = np.mgrid[0:SIZE, 0:SIZE][0].astype(np.float32)
    tmap = np.zeros_like(zone)
    weight = np.ones_like(zone)
    for side in (0, 1):
        comp = t.eye_boxes()[side]
        h = comp["y1"] - comp["y0"]
        sl = slice(max(0, comp["x0"] - spread), min(SIZE, comp["x1"] + spread))
        ly = lash_y(t, comp)
        tmap[:, sl] = np.clip((ly - yy[:, sl]) / max(1, spread + (ly - comp["y0"])), 0, 1)
        under = comp["y1"] if t.meta.get("lash_edge") == "bottom" else comp["y0"] + h * 0.5
        below = np.clip((yy[:, sl] - under) / max(1, h * 0.5 + spread * 0.5), 0, 1)
        weight[:, sl] = 1 - (1 - lower) * np.clip(below * 2.2, 0, 1)
    alpha = smooth(zone, 2.5) * (1 - lift * tmap) * weight
    alpha = np.where(core, np.maximum(alpha, 0.9), alpha)  # under the eyeball: solid, avoids gaps
    alpha = smooth(alpha, 1.5)
    return Part(colorize(alpha * opacity, color, color2, tmap if color2 else None), "satin")


def smokey_eye(t, color="#2b2230", color2="#6d4b6e", opacity=0.85, spread=34, **_):
    p = eyeshadow(t, color, color2, opacity, spread=spread, lift=0.15)
    p.finish = "matte"
    return p


def eyeliner(t, color="#111111", opacity=1.0, thickness=5.0, wing=0.35, wing_angle=22, drop=0.12, **_):
    """Upper lash-line liner with an optional flick (wing=0 disables). Thicker towards the outer corner."""
    im, d = canvas()
    for side in (0, 1):
        comp = t.eye_boxes()[side]
        dy = drop * (comp["y1"] - comp["y0"])  # tuck the liner onto the lashes a little
        realistic = t.meta.get("lash_edge") == "bottom"
        # Realistic heads: upper & lower lids meet on ONE line in UV (the bottom edge of the core).
        # Anything below that line lands on the lower lid, so the liner must stay strictly above it.
        if realistic:
            dy = -1.0
        pts = [(x, y + dy) for x, y in lash_line(t, side)]
        n = len(pts)
        poly_top, poly_bot = [], []
        for i, (x, y) in enumerate(pts):
            k = i / max(1, n - 1)
            w = thickness * (0.45 + 0.9 * k ** 1.3)
            poly_top.append((x, y - w * (1.0 if realistic else 0.85)))
            poly_bot.append((x, y if realistic else y + w * 0.25))
        if wing > 0:
            (xi, _), (xo, yo) = pts[0], pts[-1]
            sgn = 1 if xo > xi else -1
            length = abs(xo - xi) * wing
            ang = math.radians(wing_angle)
            tip = (xo + sgn * length * math.cos(ang), yo - thickness * 0.4 - length * math.sin(ang))
            poly = poly_top + [tip] + poly_bot[::-1]
        else:
            poly = poly_top + poly_bot[::-1]
        d.polygon([(x * SS, y * SS) for x, y in poly], fill=255)
    return Part(colorize(canvas_to_alpha(im, 0.6) * opacity, color), "gloss")


def lower_liner(t, color="#3b2a2a", opacity=0.6, thickness=2.5, **_):
    """Soft smudge along the lower lash line."""
    im, d = canvas()
    for side in (0, 1):
        comp = t.eye_boxes()[side]
        if t.meta.get("lash_edge") == "bottom":  # realistic: lower lid starts right below the shared lid line
            pts = [(x, y + thickness * 0.6 + 1) for x, y in lash_line(t, side)]
        else:
            pts = eye_edge(t, side, "bottom")
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            d.line([(x0 * SS, (y0 + 1) * SS), (x1 * SS, (y1 + 1) * SS)], fill=255, width=int(thickness * SS))
    return Part(colorize(canvas_to_alpha(im, 1.4) * opacity, color), "matte")


def eye_glitter(t, color="#fff4c2", opacity=0.9, density=0.012, seed=11, **_):
    rng = np.random.default_rng(seed)
    zone = (_eye_zone(t, 16) > 0.2) & (~t.cores["eyes"] if t.meta.get("lash_edge") != "bottom" else True)
    yy = np.mgrid[0:SIZE, 0:SIZE][0]
    for side in (0, 1):
        c = t.eye_boxes()[side]
        lim = lash_y(t, c)
        zone[:, c["x0"] - 20:c["x1"] + 20] &= yy[:, c["x0"] - 20:c["x1"] + 20] < lim
    ys, xs = np.where(zone)
    k = int(len(xs) * density)
    idx = rng.choice(len(xs), size=max(k, 1), replace=False)
    im, d = canvas()
    sp = np.zeros((SIZE, SIZE), np.float32)
    for i in idx:
        r = rng.uniform(0.9, 2.2)
        kind = "sparkle" if rng.random() < 0.25 else "dot"
        draw_shape(d, kind, xs[i], ys[i], r * (2.5 if kind == "sparkle" else 1), rot=rng.uniform(0, 45))
        sp[ys[i], xs[i]] = 1
    al = canvas_to_alpha(im, 0.3) * opacity
    return Part(colorize(al, color), "glitter", sparkle=al)


# ---------------------------------------------------------------- LIPS

def _lip_shape(t, overline=0):
    core = t.cores["lips"]
    if overline > 0:
        core = ndi.binary_dilation(core, iterations=int(overline)) & t.masks["lips"]
    elif overline < 0:
        core = ndi.binary_erosion(core, iterations=int(-overline))
    return core


def lipstick(t, color="#c2185b", opacity=0.92, overline=0, shade=0.25, feather=1.6, **_):
    core = _lip_shape(t, overline)
    dist = ndi.distance_transform_edt(core)
    depth = np.clip(dist / max(dist.max(), 1), 0, 1)
    alpha = smooth(core, feather) * opacity
    c = hex_to_rgb(color)
    layer = empty_layer()
    shade_map = (1 - depth) ** 2 * shade  # darker towards the edges
    layer[..., :3] = c * (1 - shade_map[..., None])
    layer[..., 3] = alpha
    return Part(layer, "satin")


def lip_gloss(t, color="#ff5c8a", opacity=0.85, highlight=0.55, **_):
    p = lipstick(t, color, opacity, shade=0.18)
    lp = t.lips_box()
    hl = radial(lp["cx"], lp["cy"] + 0.18 * (lp["y1"] - lp["y0"]), 0.18 * (lp["x1"] - lp["x0"]), 0.10 * (lp["y1"] - lp["y0"]), power=1.2)
    hl = smooth(hl, 2) * highlight * (p.rgba[..., 3] > 0.05)
    p.rgba[..., :3] = p.rgba[..., :3] * (1 - hl[..., None]) + hl[..., None]
    p.finish = "gloss"
    return p


def lip_ombre(t, color="#7b1030", color2="#ff6f91", opacity=0.92, **_):
    """Korean gradient lips: deep centre fading to a light edge (or vice versa)."""
    core = _lip_shape(t, 0)
    dist = ndi.distance_transform_edt(core)
    tmap = 1 - np.clip(dist / max(dist.max() * 0.85, 1), 0, 1)  # 0 centre -> 1 edge
    alpha = smooth(core, 1.6) * opacity * (1 - 0.35 * tmap)
    return Part(colorize(alpha, color, color2, tmap), "satin")


def lip_liner(t, color="#5a1e2c", opacity=0.9, thickness=2.0, **_):
    core = _lip_shape(t, 1)
    ring = core & ~ndi.binary_erosion(core, iterations=max(1, int(thickness)))
    return Part(colorize(smooth(ring, 0.8) * opacity, color), "matte")


PRESETS = {
    # face
    "blush_round": ("face", blush_round),
    "blush_gyaru": ("face", blush_gyaru),
    "blush_kawaii": ("face", blush_kawaii),
    "nose_blush": ("face", nose_blush),
    "under_eye": ("face", under_eye),
    "freckles": ("face", freckles),
    "stickers": ("face", stickers),
    "face_paint_stripes": ("face", face_paint_stripes),
    "beauty_mark": ("face", beauty_mark),
    # eyes
    "eyeshadow": ("eyes", eyeshadow),
    "smokey_eye": ("eyes", smokey_eye),
    "eyeliner": ("eyes", eyeliner),
    "lower_liner": ("eyes", lower_liner),
    "eye_glitter": ("eyes", eye_glitter),
    # lips
    "lipstick": ("lips", lipstick),
    "lip_gloss": ("lips", lip_gloss),
    "lip_ombre": ("lips", lip_ombre),
    "lip_liner": ("lips", lip_liner),
}


def run_preset(t: Template, name: str, **params) -> Part:
    if name not in PRESETS:
        raise ValueError(f"Unknown preset '{name}'. Available: {sorted(PRESETS)}")
    _, fn = PRESETS[name]
    return fn(t, **params)
