# Purple moon & stars face mark, drawn in the realistic head UV (character's RIGHT = image left).
import math, numpy as np, cairocffi as cairo
from PIL import Image
S = 2; W = 1024 * S
OUT = (0.18, 0.03, 0.32); MID = (0.50, 0.18, 0.86); LIGHT = (0.74, 0.50, 0.98); WHITE = (0.98, 0.94, 1.0)

def outline(ctx, lw=2.2):
    ctx.set_source_rgb(*OUT); ctx.set_line_width(lw * S); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()

def crescent(ctx, c, r, ang, thick=0.42):
    cx, cy = c[0] * S, c[1] * S; R = r * S; lw = 2.6 * S
    a = math.radians(ang); off = R * thick
    ox, oy = cx + off * math.cos(a), cy + off * math.sin(a); Ri = R * 0.86
    ctx.push_group()
    ctx.new_path(); ctx.arc(cx, cy, R, 0, 2 * math.pi); ctx.set_source_rgb(*OUT); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_CLEAR); ctx.new_path(); ctx.arc(ox, oy, Ri - lw * 0.5, 0, 2 * math.pi); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.save(); ctx.new_path(); ctx.rectangle(0, 0, W, W); ctx.arc_negative(ox, oy, Ri + lw * 0.5, 2 * math.pi, 0)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); ctx.clip()
    g = cairo.LinearGradient(cx - R * math.cos(a), cy - R * math.sin(a), ox, oy)
    g.add_color_stop_rgb(0, *LIGHT); g.add_color_stop_rgb(0.5, *MID); g.add_color_stop_rgb(1, *(0.40, 0.14, 0.70))
    ctx.new_path(); ctx.arc(cx, cy, R - lw, 0, 2 * math.pi); ctx.set_source(g); ctx.fill()
    ctx.new_path(); ctx.arc(cx, cy, R * 0.80, a + math.pi - 0.85, a + math.pi + 0.85)
    ctx.set_source_rgba(*WHITE, 0.9); ctx.set_line_width(R * 0.07); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.restore()
    ctx.pop_group_to_source(); ctx.paint()

def star(ctx, c, r, rot=0, points=4, inner=0.30, lw=1.8):
    ctx.new_path()
    for k in range(points * 2):
        a = math.radians(rot) + k * math.pi / points - math.pi / 2
        rr = r if k % 2 == 0 else r * inner
        ctx.line_to((c[0] + rr * math.cos(a)) * S, (c[1] + rr * math.sin(a)) * S)
    ctx.close_path()
    g = cairo.RadialGradient(c[0] * S, c[1] * S, 0, c[0] * S, c[1] * S, r * S)
    g.add_color_stop_rgb(0, *WHITE); g.add_color_stop_rgb(0.18, *LIGHT); g.add_color_stop_rgb(0.55, *MID); g.add_color_stop_rgb(1, *(0.42, 0.14, 0.74))
    ctx.set_source(g); ctx.fill_preserve(); outline(ctx, lw)

def dot(ctx, c, r):
    ctx.new_path(); ctx.arc(c[0] * S, c[1] * S, r * S, 0, 2 * math.pi)
    ctx.set_source_rgb(*LIGHT); ctx.fill_preserve(); outline(ctx, 1.3)

def trail(ctx, pts, w=3.0):
    # thin dotted constellation line
    ctx.new_path(); ctx.move_to(pts[0][0] * S, pts[0][1] * S)
    for p in pts[1:]: ctx.line_to(p[0] * S, p[1] * S)
    ctx.set_source_rgba(*MID, 1.0); ctx.set_line_width(w * S); ctx.set_dash([2 * S, 9 * S]); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke(); ctx.set_dash([])

surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, W); ctx = cairo.Context(surf)
# constellation lines (behind)
trail(ctx, [(510, 150), (440, 192), (362, 218)])
trail(ctx, [(212, 352), (205, 430), (250, 500), (340, 530), (430, 500), (488, 468)])
# BIG crescent moon at the temple/forehead corner, opening toward the face
crescent(ctx, (300, 212), 66, 25)
# stars: big / medium / small rhythm along forehead, temple and cheek
star(ctx, (440, 192), 39, 0)                 # big, forehead
star(ctx, (510, 150), 21, 10)                # medium
star(ctx, (540, 240), 13, 0)                 # small, forehead centre
star(ctx, (340, 530), 44, 0)                 # BIG, cheek
star(ctx, (250, 500), 20, 15)                # medium
star(ctx, (430, 500), 23, -10)               # medium toward nose
star(ctx, (488, 468), 14, 0)                 # small, side of the nose
star(ctx, (205, 430), 13, 0)                 # small, temple
star(ctx, (300, 610), 26, 0, points=5, inner=0.45)   # 5-point star low on cheek (above mouth)
star(ctx, (205, 290), 16, 0, points=5, inner=0.45)
for c, r in [((372, 130), 4.5), ((450, 255), 4), ((190, 230), 4.5), ((390, 585), 4), ((230, 590), 3.5), ((510, 520), 3.5)]:
    dot(ctx, c, r)

surf.flush()
buf = np.frombuffer(surf.get_data(), np.uint8).reshape(W, W, 4)
b, g, r, a = [buf[..., i].astype(np.float32) for i in range(4)]
af = np.maximum(a, 1) / 255
rgba = np.dstack([r / af, g / af, b / af, a]).clip(0, 255).astype(np.uint8)
im = Image.fromarray(rgba, 'RGBA').resize((1024, 1024), Image.BOX)
im.save('/home/claude/orna-makeup/looks/purple-moon-mark/moon_uv.png')
skin = Image.open('/home/claude/orna-makeup/templates/realistic/base_skin.png').convert('RGBA')
skin.alpha_composite(im); skin.convert('RGB').save('/tmp/moon_uv_preview.png'); print('ok')
