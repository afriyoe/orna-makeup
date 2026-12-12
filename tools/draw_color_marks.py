import sys, math, numpy as np, cairocffi as cairo
sys.path.insert(0, __import__('os').path.dirname(__file__))
import drawlib as D
from drawlib import S
R = '/home/claude/orna-makeup/looks/'

def pal(dark, mid, light, white, mid2=None):
    D.DARK, D.MID, D.LIGHT, D.WHITE = dark, mid, light, white; D.MID2 = mid2 or mid

# ---------- NAVY: compass rose & navigation stars
def compass(ctx, c, r, rot=0):
    ctx.new_path(); ctx.arc(c[0]*S, c[1]*S, r*0.62*S, 0, 2*math.pi); ctx.set_source_rgb(*D.DARK); ctx.set_line_width(2.4*S); ctx.stroke()
    ctx.new_path(); ctx.arc(c[0]*S, c[1]*S, r*0.52*S, 0, 2*math.pi); ctx.set_source_rgb(*D.LIGHT); ctx.set_line_width(1.6*S); ctx.stroke()
    D.star(ctx, c, r*0.72, rot+45, 4, 0.22)
    D.star(ctx, c, r, rot, 4, 0.20, lw=2.2)
    D.dot(ctx, c, r*0.07, D.WHITE)

def navy():
    pal((0.02, 0.05, 0.20), (0.07, 0.16, 0.48), (0.38, 0.55, 0.92), (0.92, 0.95, 1.0))
    s, ctx = D.new()
    D.stream(ctx, [(470, 232), (400, 248), (330, 236)], 6, hi=False)
    D.stream(ctx, [(212, 330), (198, 410), (238, 478), (320, 500), (410, 488)], 6, hi=False)
    compass(ctx, (292, 200), 78, 0)
    D.star(ctx, (440, 175), 26, 0, 4, 0.25)
    D.star(ctx, (525, 232), 13, 0, 4, 0.25)
    D.star(ctx, (205, 300), 15, 0, 4, 0.25)
    compass(ctx, (318, 540), 66, 20)
    D.star(ctx, (440, 488), 22, 0, 4, 0.25)
    D.star(ctx, (495, 455), 12, 0, 4, 0.25)
    D.star(ctx, (215, 455), 13, 0, 4, 0.25)
    D.star(ctx, (400, 620), 16, 0, 5, 0.45)
    for c, r in [((370, 130), 4.5), ((480, 120), 3.5), ((180, 240), 4), ((250, 610), 4), ((470, 560), 3.5)]: D.dot(ctx, c, r)
    D.save(s, R + 'navy-compass-mark/navy_uv.png', '/tmp/navy_prev.png')

# ---------- CHOCOLATE: melting drips + chocolate hearts
def heart(ctx, c, size, rot=0):
    pts = []
    for k in range(120):
        t = 2*math.pi*k/120
        x = 16*math.sin(t)**3; y = -(13*math.cos(t) - 5*math.cos(2*t) - 2*math.cos(3*t) - math.cos(4*t))
        a = math.radians(rot); xr, yr = x*math.cos(a)-y*math.sin(a), x*math.sin(a)+y*math.cos(a)
        pts.append((c[0] + xr*size/32, c[1] + yr*size/32))
    g = cairo.LinearGradient(c[0]*S, (c[1]-size/2)*S, c[0]*S, (c[1]+size/2)*S)
    g.add_color_stop_rgb(0, *D.LIGHT); g.add_color_stop_rgb(0.5, *D.MID); g.add_color_stop_rgb(1, *(0.13, 0.05, 0.015))
    D.path_fill(ctx, pts, g, 2.2)
    ctx.new_path(); ctx.arc((c[0]-size*0.22)*S, (c[1]-size*0.12)*S, size*0.16*S, math.pi*1.05, math.pi*1.6)
    ctx.set_source_rgba(*D.WHITE, 0.95); ctx.set_line_width(max(1.5, size*0.05)*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()

def drips(ctx, x0, x1, ytop, band, drops):
    # band of melted chocolate with hanging drops: drops = [(x, length, width)]
    ctx.new_path(); ctx.move_to(x0*S, ytop*S)
    # wavy top edge
    n = 12
    for i in range(1, n+1):
        x = x0 + (x1-x0)*i/n; ctx.line_to(x*S, (ytop + 4*math.sin(i*1.7))*S)
    # bottom edge right->left with drips
    xs = sorted(drops, key=lambda d: -d[0]); cur = x1
    ctx.line_to(x1*S, (ytop+band)*S)
    for (x, L, w) in xs:
        yb = ytop + band
        ctx.line_to((x+w/2+6)*S, yb*S)
        ctx.curve_to((x+w/2)*S, yb*S, (x+w/2)*S, (yb+L-w/2)*S, (x+w/2)*S, (yb+L-w/2)*S)
        ctx.arc(x*S, (yb+L-w/2)*S, (w/2)*S, 0, math.pi)
        ctx.curve_to((x-w/2)*S, yb*S, (x-w/2)*S, yb*S, (x-w/2-6)*S, yb*S)
    ctx.line_to(x0*S, (ytop+band)*S); ctx.close_path()
    g = cairo.LinearGradient(0, ytop*S, 0, (ytop+band+60)*S)
    g.add_color_stop_rgb(0, *D.MID); g.add_color_stop_rgb(1, *(0.13, 0.05, 0.015))
    ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgb(*D.DARK); ctx.set_line_width(2.2*S); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
    # glossy highlights on the drops
    for (x, L, w) in drops:
        ctx.new_path(); ctx.move_to((x-w*0.18)*S, (ytop+band+2)*S); ctx.line_to((x-w*0.18)*S, (ytop+band+L-w*0.7)*S)
        ctx.set_source_rgba(*D.WHITE, 0.9); ctx.set_line_width(max(1.6, w*0.16)*S); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()

def choco():
    pal((0.07, 0.03, 0.01), (0.22, 0.09, 0.03), (0.36, 0.17, 0.07), (0.85, 0.68, 0.50))
    s, ctx = D.new()
    drips(ctx, 205, 520, 140, 22, [(240, 60, 16), (300, 95, 22), (372, 52, 14), (430, 80, 18), (490, 42, 12)])
    heart(ctx, (205, 300), 30, -15)
    heart(ctx, (310, 540), 78, -12)
    heart(ctx, (430, 500), 38, 15)
    heart(ctx, (492, 458), 20, 20)
    heart(ctx, (215, 455), 22, -20)
    heart(ctx, (395, 615), 26, 10)
    for c, r in [((360, 470), 4), ((250, 600), 4.5), ((470, 570), 3.5), ((185, 380), 3.5)]: D.dot(ctx, c, r, D.LIGHT)
    D.save(s, R + 'chocolate-drip-mark/choco_uv.png', '/tmp/choco_prev.png')

# ---------- GOLD: royal filigree scrolls with gems
def gold():
    pal((0.36, 0.22, 0.02), (0.86, 0.62, 0.12), (1.0, 0.86, 0.42), (1.0, 0.97, 0.80), (0.95, 0.74, 0.20))
    s, ctx = D.new()
    D.stream(ctx, [(500, 220), (430, 190), (350, 188), (285, 212)], 26, spiral=dict(turn=-1, r0=22, turns=1.4))
    D.stream(ctx, [(455, 150), (395, 132), (340, 145)], 12, spiral=dict(turn=-1, r0=11, turns=1.2))
    D.stream(ctx, [(505, 440), (462, 475), (395, 498), (310, 500), (242, 468), (212, 400), (222, 328)], 26, spiral=dict(turn=1, r0=20, turns=1.4))
    D.stream(ctx, [(250, 585), (320, 596), (385, 580)], 12, spiral=dict(turn=1, r0=10, turns=1.2))
    D.stream(ctx, [(420, 196), (440, 230), (420, 262)], 10, spiral=dict(turn=1, r0=9, turns=1.2))
    D.stream(ctx, [(360, 192), (335, 160), (300, 150)], 9, spiral=dict(turn=-1, r0=8, turns=1.2))
    D.stream(ctx, [(300, 502), (285, 545), (305, 575)], 11, spiral=dict(turn=-1, r0=9, turns=1.2))
    D.stream(ctx, [(420, 492), (445, 455), (430, 425)], 9, spiral=dict(turn=-1, r0=8, turns=1.2))
    D.stream(ctx, [(214, 380), (175, 350), (168, 310)], 9, spiral=dict(turn=1, r0=8, turns=1.2))
    gc = (D.WHITE, D.LIGHT, D.MID)
    D.gem(ctx, (505, 205), 22, 32, 0, gc); D.gem(ctx, (330, 500), 26, 38, 0, gc); D.gem(ctx, (205, 300), 14, 20, 0, gc)
    for c, r in [((540, 230), 5), ((470, 255), 4), ((430, 520), 5), ((520, 470), 4), ((180, 430), 4.5), ((300, 630), 4), ((240, 250), 4)]:
        D.dot(ctx, c, r, D.LIGHT)
    D.save(s, R + 'gold-royal-mark/gold_uv.png', '/tmp/gold_prev.png')

# ---------- SILVER: diamond crystals & sparkles
def silver():
    pal((0.18, 0.20, 0.25), (0.62, 0.66, 0.74), (0.86, 0.89, 0.94), (1.0, 1.0, 1.0))
    s, ctx = D.new()
    gc = (D.WHITE, D.LIGHT, D.MID)
    D.gem(ctx, (300, 200), 70, 104, -20, gc)        # BIG diamond, forehead corner
    D.gem(ctx, (420, 178), 30, 44, 15, gc)
    D.gem(ctx, (515, 232), 16, 24, 0, gc)
    D.gem(ctx, (205, 305), 20, 30, 20, gc)
    D.gem(ctx, (318, 540), 66, 98, 15, gc)         # BIG diamond, cheek
    D.gem(ctx, (432, 500), 26, 38, -20, gc)
    D.gem(ctx, (215, 458), 16, 24, -10, gc)
    D.gem(ctx, (400, 615), 18, 26, 25, gc)
    for c, r in [((365, 130), 16), ((490, 450), 14), ((240, 590), 13), ((185, 230), 12), ((470, 280), 10)]:
        D.star(ctx, c, r, 0, 4, 0.22, cols=(D.WHITE, D.WHITE, D.LIGHT, D.DARK))
    for c, r in [((470, 140), 3.5), ((380, 260), 3.5), ((365, 470), 3.5), ((505, 545), 3.5)]: D.dot(ctx, c, r, D.WHITE)
    D.save(s, R + 'silver-crystal-mark/silver_uv.png', '/tmp/silver_prev.png')

if __name__ == '__main__':
    import os
    for d in ('navy-compass-mark', 'chocolate-drip-mark', 'gold-royal-mark', 'silver-crystal-mark'): os.makedirs(R + d, exist_ok=True)
    for f in sys.argv[1:] or ['navy', 'choco', 'gold', 'silver']: globals()[f]()
    from PIL import Image
    ims = [Image.open(f'/tmp/{n}_prev.png').crop((120, 80, 620, 700)) for n in ('navy', 'choco', 'gold', 'silver')]
    c = Image.new('RGB', (2000, 620)); [c.paste(im, (i * 500, 0)) for i, im in enumerate(ims)]; c.save('/tmp/four_prev.png'); print('ok')
