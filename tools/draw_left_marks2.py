# 8 more left-side motifs (character's LEFT). Same slot rhythm as left8.
import sys, math, os, numpy as np, cairocffi as cairo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drawlib as D, left8 as L
from drawlib import S
from left8 import rot2, grad_lin, outline, pal
from PIL import Image, ImageOps

def ellipse(ctx, c, rx, ry, rot=0):
    ctx.save(); ctx.translate(c[0]*S, c[1]*S); ctx.rotate(math.radians(rot)); ctx.scale(rx*S, ry*S)
    ctx.new_path(); ctx.arc(0, 0, 1, 0, 2*math.pi); ctx.restore()

def clover(ctx, c, s, rot):
    P = rot2(c, rot)
    for k in range(4):
        a = math.radians(rot + 45 + 90*k)
        hc = (c[0] + math.cos(a)*s*0.24, c[1] + math.sin(a)*s*0.24)
        # heart-shaped leaf = two circles + point to centre
        for d in (-1, 1):
            b = a + d*0.55
            ellipse(ctx, (hc[0] + math.cos(b)*s*0.09, hc[1] + math.sin(b)*s*0.09), s*0.15, s*0.15)
            ctx.set_source_rgb(*(D.MID if k % 2 else D.LIGHT)); ctx.fill_preserve(); outline(ctx, max(1.2, s*0.025))
    for k in range(4):
        a = math.radians(rot + 45 + 90*k)
        ctx.new_path(); ctx.move_to(c[0]*S, c[1]*S); ctx.line_to((c[0]+math.cos(a)*s*0.3)*S, (c[1]+math.sin(a)*s*0.3)*S)
        ctx.set_source_rgba(*D.WHITE, 0.8); ctx.set_line_width(max(1, s*0.02)*S); ctx.stroke()
    ctx.new_path(); ctx.move_to(*P(0, 0)); ctx.curve_to(*P(0.05*s, 0.25*s), *P(0.15*s, 0.4*s), *P(0.22*s, 0.5*s))
    ctx.set_source_rgb(*D.DARK); ctx.set_line_width(max(2, s*0.05)*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()

def paw(ctx, c, s, rot):
    P = rot2(c, rot); a = rot
    def blob(x, y, rx, ry, r2=0):
        ctx.save(); ctx.translate(*P(x, y)); ctx.rotate(math.radians(a + r2)); ctx.scale(rx*S, ry*S); ctx.new_path(); ctx.arc(0, 0, 1, 0, 2*math.pi); ctx.restore()
        g = cairo.RadialGradient(*P(x - rx*0.3, y - ry*0.3), 0, *P(x, y), max(rx, ry)*S)
        g.add_color_stop_rgb(0, *D.WHITE); g.add_color_stop_rgb(0.4, *D.LIGHT); g.add_color_stop_rgb(1, *D.MID)
        ctx.set_source(g); ctx.fill_preserve(); outline(ctx, max(1.3, s*0.03))
    blob(0, 0.12*s, 0.27*s, 0.22*s)
    for x, y, r2 in ((-0.30*s, -0.16*s, -25), (-0.11*s, -0.33*s, -8), (0.11*s, -0.33*s, 8), (0.30*s, -0.16*s, 25)):
        blob(x, y, 0.10*s, 0.13*s, r2)

def drop(ctx, c, s, rot):
    P = rot2(c, rot)
    ctx.new_path(); ctx.move_to(*P(0, -0.5*s)); ctx.curve_to(*P(0.12*s, -0.25*s), *P(0.32*s, -0.02*s), *P(0.32*s, 0.16*s))
    ctx.curve_to(*P(0.32*s, 0.36*s), *P(0.17*s, 0.5*s), *P(0, 0.5*s)); ctx.curve_to(*P(-0.17*s, 0.5*s), *P(-0.32*s, 0.36*s), *P(-0.32*s, 0.16*s))
    ctx.curve_to(*P(-0.32*s, -0.02*s), *P(-0.12*s, -0.25*s), *P(0, -0.5*s)); ctx.close_path()
    ctx.set_source(grad_lin(P(0, -0.5*s), P(0, 0.5*s), [(0, D.LIGHT), (0.6, D.MID), (1, D.DARK)])); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    ctx.new_path(); ctx.save(); ctx.translate(*P(-0.13*s, 0.18*s)); ctx.rotate(math.radians(rot)); ctx.scale(0.05*s*S, 0.12*s*S); ctx.arc(0, 0, 1, 0, 2*math.pi); ctx.restore()
    ctx.set_source_rgb(*D.WHITE); ctx.fill()

def skull(ctx, c, s, rot):
    P = rot2(c, rot)
    ctx.new_path(); ctx.arc(*P(0, -0.08*s), 0.36*s*S, math.radians(140), math.radians(40))
    ctx.line_to(*P(0.22*s, 0.30*s)); ctx.line_to(*P(-0.22*s, 0.30*s)); ctx.close_path()
    ctx.set_source(grad_lin(P(0, -0.45*s), P(0, 0.3*s), [(0, D.WHITE), (1, D.LIGHT)])); ctx.fill_preserve(); outline(ctx, max(1.6, s*0.035))
    for x in (-0.14, 0.14):
        ellipse(ctx, P(x*s, -0.02*s)[0:2] and ((c[0] + (P(x*s, -0.02*s)[0]/S - c[0])), (P(x*s, -0.02*s)[1]/S)), 0.10*s, 0.12*s, rot); ctx.set_source_rgb(*D.DARK); ctx.fill()
        ellipse(ctx, ((P(x*s - 0.03*s, -0.05*s)[0]/S), (P(x*s - 0.03*s, -0.05*s)[1]/S)), 0.03*s, 0.03*s); ctx.set_source_rgb(*D.WHITE); ctx.fill()
    ctx.new_path(); ctx.move_to(*P(0, 0.10*s)); ctx.line_to(*P(-0.04*s, 0.17*s)); ctx.line_to(*P(0.04*s, 0.17*s)); ctx.close_path(); ctx.set_source_rgb(*D.DARK); ctx.fill()
    for x in (-0.11, 0, 0.11):
        ctx.new_path(); ctx.move_to(*P(x*s, 0.22*s)); ctx.line_to(*P(x*s, 0.30*s)); ctx.set_source_rgb(*D.DARK); ctx.set_line_width(max(1, s*0.025)*S); ctx.stroke()
    if s > 30:  # little pink bow
        for d in (-1, 1):
            ctx.new_path(); ctx.move_to(*P(0.22*s, -0.38*s)); ctx.line_to(*P((0.22 + d*0.16)*s, (-0.38 - 0.09)*s)); ctx.line_to(*P((0.22 + d*0.16)*s, (-0.38 + 0.09)*s)); ctx.close_path()
            ctx.set_source_rgb(1.0, 0.45, 0.70); ctx.fill_preserve(); outline(ctx, 1.3)

def sun(ctx, c, s, rot):
    n = 12
    ctx.new_path()
    for k in range(n*2):
        a = math.radians(rot + 180*k/n); r = 0.5*s if k % 2 == 0 else 0.33*s
        ctx.line_to((c[0] + r*math.cos(a))*S, (c[1] + r*math.sin(a))*S)
    ctx.close_path(); ctx.set_source_rgb(*D.MID); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    ctx.new_path(); ctx.arc(c[0]*S, c[1]*S, 0.30*s*S, 0, 2*math.pi)
    g = cairo.RadialGradient(c[0]*S, c[1]*S, 0, c[0]*S, c[1]*S, 0.3*s*S); g.add_color_stop_rgb(0, *D.WHITE); g.add_color_stop_rgb(0.5, *D.LIGHT); g.add_color_stop_rgb(1, 1.0, 0.75, 0.15)
    ctx.set_source(g); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    if s > 30:  # cute face
        for x in (-0.09, 0.09): ellipse(ctx, (c[0] + x*s, c[1] - 0.03*s), 0.025*s, 0.04*s); ctx.set_source_rgb(*D.DARK); ctx.fill()
        ctx.new_path(); ctx.arc(c[0]*S, (c[1] + 0.04*s)*S, 0.08*s*S, 0.2, math.pi - 0.2); ctx.set_source_rgb(*D.DARK); ctx.set_line_width(max(1.2, s*0.02)*S); ctx.stroke()

def cloud(ctx, c, s, rot):
    P = rot2(c, rot)
    ctx.new_path()
    for x, y, r in ((-0.28, 0.06, 0.17), (-0.10, -0.10, 0.22), (0.14, -0.08, 0.20), (0.30, 0.07, 0.15)):
        ctx.new_sub_path(); ctx.arc(*P(x*s, y*s), r*s*S, 0, 2*math.pi)
    ctx.new_sub_path(); ctx.rectangle(0, 0, 0, 0)
    ctx.set_source_rgb(*D.LIGHT); ctx.fill()
    # outline the union: draw on a group with stroke under fill
    ctx.push_group()
    for x, y, r in ((-0.28, 0.06, 0.17), (-0.10, -0.10, 0.22), (0.14, -0.08, 0.20), (0.30, 0.07, 0.15)):
        ctx.new_path(); ctx.arc(*P(x*s, y*s), r*s*S + max(1.6, s*0.03)*S, 0, 2*math.pi); ctx.set_source_rgb(*D.DARK); ctx.fill()
    ctx.new_path(); ctx.rectangle(*P(-0.30*s, 0.02*s), 0.6*s*S, 0.2*s*S)
    for x, y, r in ((-0.28, 0.06, 0.17), (-0.10, -0.10, 0.22), (0.14, -0.08, 0.20), (0.30, 0.07, 0.15)):
        ctx.new_path(); ctx.arc(*P(x*s, y*s), r*s*S, 0, 2*math.pi)
        g = cairo.LinearGradient(*P(0, -0.3*s), *P(0, 0.2*s)); g.add_color_stop_rgb(0, *D.WHITE); g.add_color_stop_rgb(1, *D.LIGHT); ctx.set_source(g); ctx.fill()
    ctx.pop_group_to_source(); ctx.paint()

def cherry(ctx, c, s, rot):
    P = rot2(c, rot)
    ctx.new_path(); ctx.move_to(*P(-0.2*s, 0.2*s)); ctx.curve_to(*P(-0.15*s, -0.1*s), *P(0, -0.3*s), *P(0.05*s, -0.42*s))
    ctx.move_to(*P(0.22*s, 0.25*s)); ctx.curve_to(*P(0.2*s, -0.05*s), *P(0.1*s, -0.3*s), *P(0.05*s, -0.42*s))
    ctx.set_source_rgb(0.25, 0.45, 0.12); ctx.set_line_width(max(2, s*0.045)*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    for x, y in ((-0.2, 0.28), (0.22, 0.33)):
        cx, cy = P(x*s, y*s); r = 0.19*s
        g = cairo.RadialGradient(cx - r*0.35*S, cy - r*0.35*S, 0, cx, cy, r*S); g.add_color_stop_rgb(0, *D.WHITE); g.add_color_stop_rgb(0.25, *D.LIGHT); g.add_color_stop_rgb(1, *D.MID)
        ctx.new_path(); ctx.arc(cx, cy, r*S, 0, 2*math.pi); ctx.set_source(g); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    # leaf
    lx, ly = P(0.18*s, -0.42*s)
    ctx.save(); ctx.translate(lx, ly); ctx.rotate(math.radians(rot - 20)); ctx.scale(0.16*s*S, 0.07*s*S); ctx.new_path(); ctx.arc(0, 0, 1, 0, 2*math.pi); ctx.restore()
    ctx.set_source_rgb(0.35, 0.70, 0.20); ctx.fill_preserve(); outline(ctx, 1.2)

def candy(ctx, c, s, rot):
    P = rot2(c, rot)
    for d in (-1, 1):  # wrapper ends
        ctx.new_path(); ctx.move_to(*P(d*0.18*s, 0)); ctx.line_to(*P(d*0.48*s, -0.18*s)); ctx.line_to(*P(d*0.42*s, 0)); ctx.line_to(*P(d*0.48*s, 0.18*s)); ctx.close_path()
        ctx.set_source_rgb(*D.LIGHT); ctx.fill_preserve(); outline(ctx, max(1.3, s*0.028))
    cx, cy = P(0, 0); r = 0.22*s
    ctx.new_path(); ctx.arc(cx, cy, r*S, 0, 2*math.pi); ctx.set_source_rgb(*D.WHITE); ctx.fill_preserve(); outline(ctx, max(1.4, s*0.03))
    ctx.save(); ctx.new_path(); ctx.arc(cx, cy, r*S, 0, 2*math.pi); ctx.clip()
    for k in range(-3, 4):  # stripes
        ctx.new_path(); ctx.move_to(*P(k*0.09*s - 0.3*s, -0.3*s)); ctx.line_to(*P(k*0.09*s + 0.3*s, 0.3*s))
        ctx.set_source_rgb(*D.MID); ctx.set_line_width(0.035*s*S); ctx.stroke()
    ctx.restore()
    ctx.new_path(); ctx.arc(cx - r*0.35*S, cy - r*0.35*S, r*0.18*S, 0, 2*math.pi); ctx.set_source_rgba(1, 1, 1, 0.9); ctx.fill()

M2 = {
 "green-clover":  ("Green Clover Mark", clover, ((0.04, 0.26, 0.08), (0.18, 0.62, 0.22), (0.40, 0.82, 0.35), (0.90, 1.0, 0.85)), 1.15, ["clover", "semanggi", "lucky", "green"]),
 "pink-paw":      ("Pink Paw Print Mark", paw, ((0.42, 0.06, 0.22), (0.95, 0.40, 0.65), (1.0, 0.70, 0.84), (1.0, 0.95, 0.98)), 1.05, ["paw", "kucing", "cat", "pink", "cute"]),
 "blue-raindrop": ("Blue Raindrop Mark", drop, ((0.02, 0.14, 0.40), (0.12, 0.45, 0.90), (0.50, 0.78, 1.0), (1.0, 1.0, 1.0)), 0.95, ["raindrop", "tetes air", "tear", "blue"]),
 "cute-skull":    ("Cute Skull Mark", skull, ((0.10, 0.08, 0.14), (0.75, 0.72, 0.82), (0.88, 0.86, 0.92), (1.0, 1.0, 1.0)), 1.0, ["skull", "tengkorak", "goth", "cute", "white"]),
 "orange-sun":    ("Orange Sun Mark", sun, ((0.45, 0.16, 0.0), (1.0, 0.50, 0.05), (1.0, 0.85, 0.30), (1.0, 0.98, 0.80)), 1.05, ["sun", "matahari", "sunny", "orange"]),
 "mint-cloud":    ("Mint Cloud Mark", cloud, ((0.05, 0.35, 0.30), (0.40, 0.85, 0.72), (0.70, 0.96, 0.88), (1.0, 1.0, 1.0)), 1.15, ["cloud", "awan", "mint", "dreamy"]),
 "red-cherry":    ("Red Cherry Mark", cherry, ((0.32, 0.0, 0.04), (0.80, 0.04, 0.12), (1.0, 0.40, 0.45), (1.0, 0.92, 0.92)), 1.05, ["cherry", "ceri", "fruit", "red", "cute"]),
 "pastel-candy":  ("Pastel Candy Mark", candy, ((0.35, 0.10, 0.35), (1.0, 0.45, 0.70), (0.75, 0.88, 1.0), (1.0, 1.0, 1.0)), 1.05, ["candy", "permen", "sweet", "pastel"]),
}

def make(key):
    L.M[key] = M2[key]; L.make(key)

if __name__ == '__main__':
    for key in (sys.argv[1:] or M2): make(key)
    ims = [Image.open(f'/tmp/prev_{k}.png') for k in M2]
    c = Image.new('RGB', (2000, 1240)); [c.paste(im, ((i % 4) * 500, (i // 4) * 620)) for i, im in enumerate(ims)]
    c.save('/tmp/left8b.png'); print('ok')
