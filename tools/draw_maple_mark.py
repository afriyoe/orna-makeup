# Orange autumn maple-leaf face mark, drawn in the realistic head UV (character's RIGHT = image left).
import math, numpy as np, cairocffi as cairo
from PIL import Image
S = 2; W = 1024 * S
OUT = (0.42, 0.13, 0.02); DEEP = (0.86, 0.30, 0.04); MID = (1.0, 0.55, 0.08); LIGHT = (1.0, 0.80, 0.35)
R_HALF = [(0, -1.0), (0.10, -0.74), (0.25, -0.84), (0.21, -0.52), (0.50, -0.66), (0.47, -0.52), (0.80, -0.50),
          (0.64, -0.30), (0.72, -0.22), (0.42, -0.06), (0.48, 0.08), (0.14, 0.06), (0.05, 0.16)]
LEAF = np.array(R_HALF + [(-x, y) for x, y in R_HALF[::-1][:-1]])
TIPS = [(0, -1.0), (0.80, -0.50), (-0.80, -0.50), (0.48, 0.08), (-0.48, 0.08)]

def tf(P, c, s, rot):
    a = math.radians(rot); R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return [(np.array(c) + R @ (np.array(p) * s)) * S for p in P]

def leaf(ctx, c, s, rot, light=False):
    pts = tf(LEAF, c, s, rot)
    ctx.new_path(); ctx.move_to(*pts[0])
    for p in pts[1:]: ctx.line_to(*p)
    ctx.close_path()
    tip, base = tf([(0, -1.0), (0, 0.15)], c, s, rot)
    g = cairo.LinearGradient(tip[0], tip[1], base[0], base[1])
    if light: g.add_color_stop_rgb(0, *LIGHT); g.add_color_stop_rgb(1, *MID)
    else: g.add_color_stop_rgb(0, *MID); g.add_color_stop_rgb(0.6, *DEEP); g.add_color_stop_rgb(1, *(0.70, 0.20, 0.03))
    ctx.set_source(g); ctx.fill_preserve()
    ctx.set_source_rgb(*OUT); ctx.set_line_width(max(1.5, s * 0.035) * S); ctx.set_line_join(cairo.LINE_JOIN_MITER); ctx.stroke()
    # veins + stem
    b = tf([(0, 0.12)], c, s, rot)[0]
    for t in TIPS:
        e = tf([(t[0] * 0.72, 0.12 + (t[1] - 0.12) * 0.72)], c, s, rot)[0]
        ctx.move_to(*b); ctx.line_to(*e)
    ctx.set_source_rgba(*LIGHT, 0.95); ctx.set_line_width(max(1.0, s * 0.03) * S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    st = tf([(0, 0.12), (0.04, 0.42)], c, s, rot)
    ctx.move_to(*st[0]); ctx.line_to(*st[1]); ctx.set_source_rgb(*OUT); ctx.set_line_width(max(1.6, s * 0.05) * S); ctx.stroke()

def drift(ctx, pts):
    # faint dashed path showing the leaves falling
    ctx.new_path(); ctx.move_to(pts[0][0] * S, pts[0][1] * S)
    for i in range(1, len(pts) - 1, 2):
        ctx.curve_to(pts[i][0] * S, pts[i][1] * S, pts[i][0] * S, pts[i][1] * S, pts[i + 1][0] * S, pts[i + 1][1] * S)
    ctx.set_source_rgba(*MID, 0.9); ctx.set_line_width(2.2 * S); ctx.set_dash([7 * S, 8 * S]); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke(); ctx.set_dash([])

surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, W); ctx = cairo.Context(surf)
drift(ctx, [(500, 150), (430, 120), (370, 170)])
drift(ctx, [(205, 340), (180, 420), (240, 480), (330, 470), (420, 500)])
leaf(ctx, (290, 205), 80, -25)               # BIG leaf, forehead corner
leaf(ctx, (425, 185), 44, 20, light=True)    # medium, forehead
leaf(ctx, (520, 235), 21, -40)               # small, forehead centre
leaf(ctx, (200, 300), 25, 35, light=True)    # small, temple
leaf(ctx, (305, 545), 76, 15)                # BIG leaf, cheek
leaf(ctx, (430, 505), 34, -30, light=True)   # medium toward the nose
leaf(ctx, (490, 465), 17, 40)                # small, side of the nose
leaf(ctx, (215, 455), 20, -15)               # small, outer cheek
leaf(ctx, (395, 615), 25, 60, light=True)    # small, low cheek (above the mouth)

surf.flush()
buf = np.frombuffer(surf.get_data(), np.uint8).reshape(W, W, 4)
b, g, r, a = [buf[..., i].astype(np.float32) for i in range(4)]
af = np.maximum(a, 1) / 255
rgba = np.dstack([r / af, g / af, b / af, a]).clip(0, 255).astype(np.uint8)
im = Image.fromarray(rgba, 'RGBA').resize((1024, 1024), Image.BOX)
im.save('/home/claude/orna-makeup/looks/orange-maple-mark/maple_uv.png')
skin = Image.open('/home/claude/orna-makeup/templates/realistic/base_skin.png').convert('RGBA')
skin.alpha_composite(im); skin.convert('RGB').save('/tmp/maple_uv_preview.png'); print('ok')
