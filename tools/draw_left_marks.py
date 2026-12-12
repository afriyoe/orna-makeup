# 8 new motifs for the character's LEFT side. Drawn on image-left like the others, then mirrored to image-right.
import sys, math, os, numpy as np, cairocffi as cairo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drawlib as D, four as F
from drawlib import S
from PIL import Image, ImageOps
R = '/home/claude/orna-makeup/looks/'

def pal(dark, mid, light, white, mid2=None):
    D.DARK, D.MID, D.LIGHT, D.WHITE = dark, mid, light, white; D.MID2 = mid2 or mid

# placement rhythm (big / medium / small), image-left coordinates; eyes & chin kept clear
SLOTS = [((295, 205), 1.00, -20), ((432, 182), 0.52, 15), ((522, 236), 0.26, 0), ((203, 300), 0.30, 20),
         ((312, 540), 0.95, 10), ((434, 500), 0.46, -15), ((494, 460), 0.22, 25), ((212, 457), 0.25, -10), ((400, 616), 0.32, 30)]

def rot2(c, rot):
    a = math.radians(rot); R2 = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return lambda x, y: tuple((np.array(c) + R2 @ np.array([x, y])) * S)

def grad_lin(p0, p1, stops):
    g = cairo.LinearGradient(p0[0], p0[1], p1[0], p1[1])
    for o, c in stops: g.add_color_stop_rgb(o, *c)
    return g

def outline(ctx, lw=2.0):
    ctx.set_source_rgb(*D.DARK); ctx.set_line_width(lw * S); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()

# ---------------- motifs ----------------
def butterfly(ctx, c, s, rot):
    P = rot2(c, rot)
    def wing(sx, top):
        ctx.new_path(); ctx.move_to(*P(0, -2))
        if top: ctx.curve_to(*P(sx*0.25*s, -0.75*s), *P(sx*0.95*s, -0.70*s), *P(sx*0.80*s, -0.12*s)); ctx.curve_to(*P(sx*0.70*s, 0.05*s), *P(sx*0.25*s, 0.05*s), *P(0, 0))
        else: ctx.curve_to(*P(sx*0.30*s, 0.05*s), *P(sx*0.70*s, 0.20*s), *P(sx*0.55*s, 0.55*s)); ctx.curve_to(*P(sx*0.40*s, 0.75*s), *P(sx*0.10*s, 0.45*s), *P(0, 2))
        ctx.close_path()
        ctx.set_source(grad_lin(P(0, 0), P(sx*0.8*s, -0.5*s if top else 0.5*s), [(0, D.MID), (0.6, D.LIGHT), (1, D.WHITE)])); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.035))
    for sx in (-1, 1): wing(sx, True); wing(sx, False)
    for sx in (-1, 1):  # wing spots
        ctx.new_path(); ctx.arc(*P(sx*0.55*s, -0.38*s), s*0.11*S, 0, 2*math.pi); ctx.set_source_rgb(*D.DARK); ctx.fill()
        ctx.new_path(); ctx.arc(*P(sx*0.55*s, -0.38*s), s*0.05*S, 0, 2*math.pi); ctx.set_source_rgb(*D.WHITE); ctx.fill()
    ctx.new_path(); ctx.move_to(*P(0, -0.30*s)); ctx.line_to(*P(0, 0.42*s)); ctx.set_source_rgb(*D.DARK); ctx.set_line_width(max(2, s*0.08)*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    for sx in (-1, 1):
        ctx.new_path(); ctx.move_to(*P(0, -0.28*s)); ctx.curve_to(*P(sx*0.08*s, -0.5*s), *P(sx*0.15*s, -0.55*s), *P(sx*0.22*s, -0.62*s))
        ctx.set_line_width(max(1.2, s*0.025)*S); ctx.stroke()

def snowflake(ctx, c, s, rot):
    P = rot2(c, rot)
    segs = []
    for k in range(6):
        a = math.radians(60*k); d = np.array([math.cos(a), math.sin(a)]); n = np.array([-d[1], d[0]])
        segs.append((np.zeros(2), d*0.5*s))
        for t, L in ((0.22, 0.16), (0.36, 0.11)):
            b = d*t*s
            for sg in (-1, 1): segs.append((b, b + (d*0.6 + n*sg*0.8)*L*s))
    for w, col in ((max(5, s*0.13), D.DARK), (max(2.6, s*0.075), D.LIGHT), (max(1.0, s*0.025), D.WHITE)):
        ctx.new_path()
        for a, b in segs: ctx.move_to(*P(*a)); ctx.line_to(*P(*b))
        ctx.set_source_rgb(*col); ctx.set_line_width(w*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.new_path(); ctx.arc(*P(0, 0), s*0.07*S, 0, 2*math.pi); ctx.set_source_rgb(*D.WHITE); ctx.fill_preserve(); outline(ctx, 1.2)

def feather(ctx, c, s, rot):
    P = rot2(c, rot)
    ctx.new_path(); ctx.move_to(*P(0, 0.6*s)); ctx.curve_to(*P(-0.34*s, 0.2*s), *P(-0.32*s, -0.45*s), *P(0, -0.62*s))
    ctx.curve_to(*P(0.32*s, -0.45*s), *P(0.34*s, 0.2*s), *P(0, 0.6*s)); ctx.close_path()
    ctx.set_source(grad_lin(P(0, 0.6*s), P(0, -0.6*s), [(0, D.DARK), (0.35, D.MID), (1, D.LIGHT)])); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    for i in range(1, 9):  # barbs
        y = 0.5*s - i*0.11*s
        for sx in (-1, 1):
            ctx.new_path(); ctx.move_to(*P(0, y)); ctx.line_to(*P(sx*0.22*s, y - 0.12*s))
            ctx.set_source_rgba(*D.WHITE, 0.55); ctx.set_line_width(max(0.8, s*0.012)*S); ctx.stroke()
    # peacock eye
    for r, col in ((0.17, (0.95, 0.75, 0.20)), (0.12, (0.08, 0.30, 0.65)), (0.06, (0.02, 0.06, 0.20))):
        ctx.new_path(); ctx.save(); ctx.translate(*P(0, -0.28*s)); ctx.rotate(math.radians(rot)); ctx.scale(1, 1.3)
        ctx.arc(0, 0, r*s*S, 0, 2*math.pi); ctx.restore(); ctx.set_source_rgb(*col); ctx.fill()
    ctx.new_path(); ctx.move_to(*P(0, 0.85*s)); ctx.line_to(*P(0, -0.1*s)); ctx.set_source_rgb(*D.WHITE); ctx.set_line_width(max(1.2, s*0.025)*S); ctx.stroke()

def tribal(ctx, c, s, rot):
    # a sharp curved blade with a hooked curl
    a = math.radians(rot)
    def pt(x, y): return (c[0] + x*math.cos(a) - y*math.sin(a), c[1] + x*math.sin(a) + y*math.cos(a))
    D.stream(ctx, [pt(0.55*s, 0.15*s), pt(0.15*s, -0.05*s), pt(-0.30*s, -0.05*s), pt(-0.55*s, 0.10*s)], max(6, 0.24*s), spiral=dict(turn=-1, r0=max(5, 0.13*s), turns=0.9), hi=False)
    if s > 30:
        D.stream(ctx, [pt(0.35*s, 0.30*s), pt(0.0, 0.22*s), pt(-0.32*s, 0.30*s)], max(4, 0.12*s), hi=False)

def bubble(ctx, c, s, rot):
    r = s*0.45; cx, cy = c[0]*S, c[1]*S
    g = cairo.RadialGradient(cx - r*0.3*S, cy - r*0.3*S, r*0.1*S, cx, cy, r*S)
    g.add_color_stop_rgba(0, *D.WHITE, 0.95); g.add_color_stop_rgba(0.45, *D.LIGHT, 0.55); g.add_color_stop_rgba(0.85, *D.MID, 0.75); g.add_color_stop_rgba(1, *D.MID, 1)
    ctx.new_path(); ctx.arc(cx, cy, r*S, 0, 2*math.pi); ctx.set_source(g); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.035))
    ctx.new_path(); ctx.arc(cx, cy, r*0.72*S, math.radians(200), math.radians(260)); ctx.set_source_rgb(*D.WHITE); ctx.set_line_width(max(1.6, r*0.12)*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.new_path(); ctx.arc(cx + r*0.4*S, cy + r*0.35*S, r*0.08*S, 0, 2*math.pi); ctx.set_source_rgb(*D.WHITE); ctx.fill()

def daisy(ctx, c, s, rot):
    P = rot2(c, rot); n = 12
    for k in range(n):
        a = math.radians(rot + 360*k/n)
        ctx.save(); ctx.translate(c[0]*S, c[1]*S); ctx.rotate(a); ctx.translate(s*0.28*S, 0); ctx.scale(s*0.24*S, s*0.085*S)
        ctx.new_path(); ctx.arc(0, 0, 1, 0, 2*math.pi); ctx.restore()
        ctx.set_source(grad_lin(P(0, 0), P(s*0.5, 0), [(0, D.MID), (1, D.LIGHT)])) if False else ctx.set_source_rgb(*(D.LIGHT if k % 2 else D.WHITE))
        ctx.fill_preserve(); outline(ctx, max(1.1, s*0.02))
    ctx.new_path(); ctx.arc(c[0]*S, c[1]*S, s*0.15*S, 0, 2*math.pi)
    g = cairo.RadialGradient(c[0]*S, c[1]*S, 0, c[0]*S, c[1]*S, s*0.15*S); g.add_color_stop_rgb(0, 1, 0.85, 0.3); g.add_color_stop_rgb(1, 0.92, 0.45, 0.05)
    ctx.set_source(g); ctx.fill_preserve(); outline(ctx, max(1.2, s*0.025))

RAINBOW = [(1.0, 0.25, 0.45), (1.0, 0.55, 0.10), (1.0, 0.85, 0.10), (0.25, 0.85, 0.35), (0.15, 0.65, 1.0), (0.60, 0.35, 1.0)]
_note_i = [0]
def note(ctx, c, s, rot):
    col = RAINBOW[_note_i[0] % len(RAINBOW)]; _note_i[0] += 1
    P = rot2(c, rot); double = s > 25 and _note_i[0] % 2 == 0
    heads = [(-0.22*s, 0.30*s), (0.28*s, 0.20*s)] if double else [(-0.05*s, 0.32*s)]
    for hx, hy in heads:
        ctx.save(); ctx.translate(*P(hx, hy)); ctx.rotate(math.radians(rot - 20)); ctx.scale(s*0.17*S, s*0.12*S)
        ctx.new_path(); ctx.arc(0, 0, 1, 0, 2*math.pi); ctx.restore(); ctx.set_source_rgb(*col); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    tops = [(hx + 0.15*s, hy - 0.62*s) for hx, hy in heads]
    ctx.new_path()
    for (hx, hy), (tx, ty) in zip(heads, tops): ctx.move_to(*P(hx + 0.15*s, hy)); ctx.line_to(*P(tx, ty))
    ctx.set_source_rgb(*D.DARK); ctx.set_line_width(max(3, s*0.07)*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    if double:
        ctx.new_path(); ctx.move_to(*P(*tops[0])); ctx.line_to(*P(*tops[1])); ctx.line_to(*P(tops[1][0], tops[1][1] + 0.14*s)); ctx.line_to(*P(tops[0][0], tops[0][1] + 0.14*s)); ctx.close_path()
        ctx.set_source_rgb(*col); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    else:
        tx, ty = tops[0]
        ctx.new_path(); ctx.move_to(*P(tx, ty)); ctx.curve_to(*P(tx + 0.25*s, ty + 0.12*s), *P(tx + 0.30*s, ty + 0.30*s), *P(tx + 0.12*s, ty + 0.46*s))
        ctx.set_source_rgb(*col); ctx.set_line_width(max(3, s*0.09)*S); ctx.stroke()

def love(ctx, c, s, rot):
    F.heart(ctx, c, s*0.9, rot)
    if s > 30:
        for dx, dy, r in ((0.55, -0.45, 0.16), (-0.5, 0.45, 0.11)):
            D.star(ctx, (c[0] + dx*s, c[1] + dy*s), r*s, 0, 4, 0.25)

M = {
 "purple-butterfly": ("Purple Butterfly Mark", butterfly, ((0.18, 0.02, 0.32), (0.42, 0.10, 0.78), (0.62, 0.34, 0.96), (0.84, 0.68, 1.0)), 1.15, ["butterfly", "kupu-kupu", "purple"]),
 "ice-snowflake":    ("Ice Snowflake Mark", snowflake, ((0.05, 0.18, 0.40), (0.30, 0.62, 0.95), (0.70, 0.90, 1.0), (1.0, 1.0, 1.0)), 1.10, ["snowflake", "salju", "ice", "winter"]),
 "peacock-feather":  ("Peacock Feather Mark", feather, ((0.02, 0.22, 0.24), (0.05, 0.60, 0.55), (0.45, 0.88, 0.72), (0.92, 1.0, 0.95)), 1.25, ["feather", "bulu merak", "peacock", "teal"]),
 "black-tribal":     ("Black Tribal Mark", tribal, ((0.0, 0.0, 0.0), (0.05, 0.05, 0.07), (0.20, 0.20, 0.24), (0.40, 0.40, 0.46)), 1.25, ["tribal", "tattoo", "black", "edgy"]),
 "aqua-bubble":      ("Aqua Bubble Mark", bubble, ((0.0, 0.30, 0.42), (0.10, 0.70, 0.85), (0.60, 0.95, 1.0), (1.0, 1.0, 1.0)), 1.05, ["bubble", "gelembung", "aqua", "cute"]),
 "yellow-daisy":     ("Yellow Daisy Mark", daisy, ((0.45, 0.30, 0.02), (0.98, 0.78, 0.10), (1.0, 0.92, 0.35), (1.0, 0.99, 0.85)), 1.05, ["daisy", "bunga", "flower", "yellow"]),
 "rainbow-music":    ("Rainbow Music Note Mark", note, ((0.10, 0.05, 0.18), (0.6, 0.3, 0.9), (0.9, 0.8, 1.0), (1, 1, 1)), 1.45, ["music", "not balok", "rainbow", "melody"]),
 "red-love":         ("Red Love Heart Mark", love, ((0.35, 0.0, 0.05), (0.85, 0.08, 0.18), (1.0, 0.45, 0.50), (1.0, 0.92, 0.92)), 1.0, ["love", "heart", "hati", "red", "cute"]),
}

def make(key):
    name, fn, P4, k, tags = M[key]
    pal(*P4); _note_i[0] = 0
    surf, ctx = D.new()
    BIG = 92 * k
    for (c, sc, rot) in SLOTS: fn(ctx, c, BIG * sc, rot)
    d = R + key + '-mark'; os.makedirs(d, exist_ok=True)
    tmp = '/tmp/_l.png'; D.save(surf, tmp, '/tmp/_lp.png')
    ImageOps.mirror(Image.open(tmp)).save(f'{d}/motif_uv.png')          # -> character's LEFT (image right)
    ImageOps.mirror(Image.open('/tmp/_lp.png')).crop((400, 80, 900, 700)).save(f'/tmp/prev_{key}.png')

if __name__ == '__main__':
    for key in (sys.argv[1:] or M): make(key)
    ims = [Image.open(f'/tmp/prev_{k}.png') for k in M]
    c = Image.new('RGB', (2000, 1240)); [c.paste(im, ((i % 4) * 500, (i // 4) * 620)) for i, im in enumerate(ims)]
    c.save('/tmp/left8.png'); print('ok')
