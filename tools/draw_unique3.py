# Three one-piece face paintings: Phoenix Wing, Crimson Rose Vine, Galaxy Wave. Each runs forehead centre -> temple -> cheek
# -> side of the nose without touching brow or eye, so nothing has to be cut afterwards.
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
from fieldlib import *
OUT = os.path.join(os.path.dirname(__file__), '..', 'looks')

# ---------------------------------------------------------------- PHOENIX WING
def feather(c, p, w, stops, k=.42):
    prof = lambda u: w * (0.30 + .70*np.sin(np.pi*min(u/.62, 1)/2)) * (1 if u < .62 else np.cos((u-.62)/.38*np.pi/2)**.62) + .3
    sl, u, v, m = c.field(p, prof)
    col = ramp(u, stops)
    col *= (1 - .20*sstep(.05, 1, v) + .10*sstep(.0, .9, -v))[..., None]          # one lit vane, one shaded vane
    barb = .5 + .5*np.sin((u*len(p)*.55 + np.abs(v)*5.5)*2.0)
    col *= (1 + .07*(barb-.5)*sstep(.1, .5, np.abs(v)))[..., None]
    shaft = np.exp(-(v/.10)**2) * (1-sstep(.72, .95, u)); col += (hexc('#fff0b8') - col) * (.62*shaft)[..., None]
    c.put(sl, m, col, k)

def phoenix():
    c = Canvas()
    A = [(0, '#7d0a1e'), (.30, '#c4161f'), (.62, '#f2571a'), (.86, '#ffb02e'), (1, '#ffe07a')]
    B = [(0, '#8d0c20'), (.35, '#d9231d'), (.70, '#fb7a1e'), (1, '#ffcf52')]
    C = [(0, '#b3151f'), (.45, '#ee4d1b'), (1, '#ffc244')]
    # upper fan (forehead), outermost first
    up = [((168, 300), (150, 190), (210, 95), (318, 62), 17), ((172, 305), (160, 195), (240, 105), (390, 76), 19), ((178, 310), (172, 200), (270, 118), (455, 108), 20),
          ((184, 316), (184, 212), (296, 138), (505, 146), 20), ((190, 322), (198, 226), (312, 166), (508, 188), 18)]
    lo = [((166, 330), (130, 440), (150, 590), (232, 690), 18), ((170, 330), (146, 450), (190, 570), (300, 652), 20), ((176, 328), (164, 440), (226, 548), (362, 610), 20),
          ((182, 326), (182, 430), (258, 522), (412, 556), 20), ((188, 322), (202, 412), (284, 478), (432, 498), 18)]
    for a, b in zip(up, lo): feather(c, bez(*a[:4]), a[4], A); feather(c, bez(*b[:4]), b[4], A)
    # secondary coverts
    for q in [((170, 312), (160, 215), (222, 150), (318, 128), 16), ((180, 316), (178, 225), (244, 172), (352, 160), 16), ((190, 320), (200, 240), (262, 196), (366, 194), 14),
              ((168, 326), (150, 420), (178, 510), (246, 566), 16), ((178, 324), (170, 412), (212, 486), (298, 528), 16), ((188, 322), (196, 398), (246, 450), (344, 474), 14)]: feather(c, bez(*q[:4]), q[4], B)
    for q in [((176, 318), (168, 250), (206, 206), (262, 188), 14), ((190, 322), (194, 268), (222, 236), (268, 224), 12), ((174, 322), (162, 388), (184, 440), (232, 474), 14), ((190, 320), (194, 372), (222, 410), (274, 430), 12)]: feather(c, bez(*q[:4]), q[4], C, .38)
    # shoulder: three rows of short feathers fanning toward the face, like the crest of a wing
    D = [(0, '#c21a1f'), (.4, '#f05a1c'), (.8, '#ffb636'), (1, '#ffe68c')]
    for ln, w, n, sp in [(66, 13, 7, 78), (48, 12, 6, 66), (31, 10, 5, 58)]:
        for k in sorted(range(n), key=lambda k: -abs(k-(n-1)/2)):
            a = np.radians(-sp + 2*sp*k/(n-1)); b = np.array((160 + 4*np.cos(a), 323 + 20*np.sin(a)))
            d = np.array((np.cos(a), np.sin(a))); q = np.array((-d[1], d[0]))*np.sign(np.sin(a)+1e-9)*np.abs(np.sin(a))
            L = ln*(1 + .28*abs(np.sin(a))); feather(c, bez(b, b+d*L*.35-q*L*.05, b+d*L*.7, b+d*L+q*L*.16), w, D, .40)
    sl, u, v, m = c.field(np.array([(152, 300), (158, 323), (152, 346)]), lambda t: 13*np.sin(np.pi*(.1+.8*t))**.8)
    c.put(sl, m, ramp(.75-.45*v*np.sign(1)-.2*np.abs(u-.5), [(0, '#a81220'), (.5, '#f0601c'), (1, '#ffd873')]), .4, 5)
    c.glow((155, 318), 5, '#fff6d6', .8)
    return c

# ---------------------------------------------------------------- ROSE VINE
def leaf(c, p0, p1, bend, w, tone=0):
    p0, p1 = np.array(p0, float), np.array(p1, float); n = np.array([-(p1-p0)[1], (p1-p0)[0]])*bend
    p = bez(p0, p0*.6+p1*.4+n, p0*.25+p1*.75+n*.7, p1)
    sl, u, v, m = c.field(p, lambda t: w*np.sin(np.pi*min(max(t, 0), 1)**.80)**.85 + .4)
    a = [(0, '#0f5a3a'), (.5, '#1f8f55'), (1, '#7fd58a')] if tone == 0 else [(0, '#0c4a3c'), (.5, '#187a5a'), (1, '#5cc49a')]
    col = ramp(.25 + .5*u - .24*v, a); vein = np.exp(-(v/.11)**2)*(1-u)
    side = np.clip(np.sin((u*9 - np.abs(v)*1.5)*np.pi), 0, 1)**8 * (1-np.abs(v))
    col += (hexc('#c9f2bd')-col)*(.55*vein + .16*side)[..., None]; c.put(sl, m, col, .4, 6)

def blob(c, cen, r, f, col, sh=.45, blur=6):
    R = int(r*S*1.35)+3; cx, cy = cen[0]*S, cen[1]*S; y0, x0 = int(cy)-R, int(cx)-R; yy, xx = np.mgrid[y0:y0+2*R, x0:x0+2*R]
    dx, dy = (xx-cx)/(r*S), (yy-cy)/(r*S); rr = np.hypot(dx, dy); th = np.arctan2(dy, dx); e = f(th)
    m = np.clip((e-rr)*r*S+.5, 0, 1).astype(np.float32); c.put((slice(y0, y0+2*R), slice(x0, x0+2*R)), m, col(rr/e, th, dx, dy), sh, blur)

def rose(c, cen, R, rot=0., pal=('#5e0619', '#b80f2e', '#ee3a55', '#ff9aa6')):
    st = [(0, pal[0]), (.45, pal[1]), (.82, pal[2]), (1, pal[3])]
    layers = [(5, .56, .60, 0), (5, .40, .50, .62), (4, .26, .41, .2), (3, .14, .31, .9)]
    for n, dist, pr, ph in layers:
        for k in range(n):
            a = rot + ph + k*2*np.pi/n; pc = (cen[0]+R*dist*np.cos(a), cen[1]+R*dist*np.sin(a))
            f = lambda th, a=a: 1 + .07*np.cos(2*(th-a)) - .05*np.cos(3*(th-a)+.6)
            def col(q, th, dx, dy, a=a, pr=pr, dist=dist):
                out = (dx*np.cos(a)+dy*np.sin(a))*.5+.5; t = .12 + .80*np.clip(out, 0, 1)**1.25 + .10*(-dx-dy)*.5
                return ramp(t, st)
            blob(c, pc, R*pr, f, col, .50, max(int(R*.13), 3))
    p = np.array([(cen[0]+R*(.02+.17*t)*np.cos(rot+t*9.2), cen[1]+R*(.02+.17*t)*np.sin(rot+t*9.2)) for t in np.linspace(0, 1, 90)])
    blob(c, cen, R*.24, lambda th: 1+0*th, lambda q, th, dx, dy: ramp(.35+.35*q-.2*dy, st), .5, 4)
    sl, u, v, m = c.field(p, lambda t: R*.034*(1-.4*t)); c.put(sl, m*.8, ramp(.75+.2*u, st), .3, 3)

def bud(c, base, tip, w):
    leafw = w
    base, tip = np.array(base, float), np.array(tip, float); p = np.array([base*(1-t)+tip*t for t in np.linspace(0, 1, 30)])
    sl, u, v, m = c.field(p, lambda t: leafw*np.sin(np.pi*(.12+.88*t)**.72)**.7+.3)
    c.put(sl, m, ramp(.35+.5*u-.28*v, [(0, '#7a0a22'), (.5, '#d11f3f'), (1, '#ff8d9c')]), .35, 5)
    n = np.array([-(tip-base)[1], (tip-base)[0]])
    for sg in (-1, 1): leaf(c, base-(tip-base)*.10, base+(tip-base)*.62+n*.34*sg, .20*sg, w*.42)

def vine(c, pts, w, tail=.35):
    sl, u, v, m = c.field(spline(pts), lambda t: w*(1-(1-tail)*t)); c.put(sl, m, ramp(.5-.45*v, [(0, '#0d4a35'), (.5, '#1f7d4e'), (1, '#8ad88f')]), .35, 5)

def roses():
    c = Canvas()
    vine(c, [(186, 304), (204, 246), (262, 206), (340, 184), (420, 176), (486, 190)], 5.2)
    vine(c, [(186, 304), (178, 364), (192, 430), (238, 484), (310, 510), (384, 500), (436, 462)], 5.2)
    vine(c, [(236, 482), (232, 540), (262, 592), (318, 616)], 4.2)
    vine(c, [(300, 194), (322, 150), (372, 122)], 3.6)
    for a, b, bd, w, t in [((226, 232), (176, 206), .25, 17, 0), ((250, 212), (238, 150), -.2, 17, 1), ((420, 176), (440, 128), .22, 14, 0), ((388, 178), (414, 216), -.18, 11, 1), ((372, 124), (424, 98), -.2, 13, 1),
                           ((190, 380), (142, 400), -.22, 16, 1), ((192, 424), (240, 416), .2, 14, 0), ((206, 452), (158, 486), .2, 16, 0), ((318, 510), (340, 560), .22, 16, 0), ((352, 506), (366, 452), .2, 14, 1), ((398, 494), (424, 532), -.2, 13, 0),
                           ((234, 530), (188, 556), -.2, 15, 1), ((252, 578), (222, 624), .2, 14, 0), ((282, 604), (316, 570), -.2, 12, 1)]: leaf(c, a, b, bd, w, t)
    bud(c, (478, 188), (514, 196), 12); bud(c, (430, 466), (454, 438), 12); bud(c, (312, 614), (352, 628), 13); bud(c, (366, 124), (392, 104), 10) if False else None
    rose(c, (330, 178), 40, .3); rose(c, (184, 304), 43, 1.1); rose(c, (278, 502), 54, .7)
    for d in [(232, 214), (398, 170), (186, 404), (372, 500), (240, 556), (346, 164)]: c.glow(d, 2.2, '#fffbe6', .8)
    return c

# ---------------------------------------------------------------- GALAXY WAVE
def fbm(seed, base=5, oc=5):
    r = np.random.default_rng(seed); o = np.zeros((W, W), np.float32); a = 1; t = 0
    for i in range(oc):
        n = base*2**i; o += a*cv2.resize(r.random((n, n)).astype(np.float32), (W, W), interpolation=cv2.INTER_CUBIC); t += a; a *= .55
    o /= t; return np.clip((o-o.mean())/(o.std()*3.2)+.5, 0, 1)

def galaxy():
    c = Canvas(); n1, n2, n3 = fbm(3), fbm(11), fbm(29, 9)
    neb = ramp(n1, [(0, '#1a1464'), (.35, '#3a2bb0'), (.60, '#8a35d6'), (.80, '#e04fc4'), (1, '#ffb0dc')])
    cy = ramp(n2, [(0, '#142a86'), (.5, '#2a7be0'), (1, '#7ff0ff')]); k = sstep(.50, .85, n2)[..., None]; neb = neb*(1-k*.85) + cy*k*.85
    neb *= (.80+.42*n3)[..., None]
    def rib(path, w, head=.18, tail=.75, sh=.42, tw=.20):
        prof = lambda u: w*(sstep(-.02, head, u)*.96+.04)*(1-(1-tw)*sstep(1-tail, 1, u))
        sl, u, v, m = c.field(path, prof); col = neb[sl].copy()
        col *= (1.05-.20*sstep(-.2, 1, v))[..., None]
        crest = np.exp(-((v+.52)/.17)**2)*sstep(.0, .2, u)*(1-.5*u); fine = np.exp(-((v-.18)/.10)**2)*sstep(.1, .4, u)*(1-sstep(.6, .95, u))
        flow = sum(np.exp(-((v-o-.10*np.sin(u*9+o*5))/.055)**2) for o in (-.12, .30, .62))*sstep(.05, .3, u)*(1-sstep(.55, .95, u))
        col += (hexc('#d8f6ff')-col)*np.clip(.50*crest+.26*fine+.24*flow, 0, 1)[..., None]
        rim = sstep(.66, 1, np.abs(v)); col += (hexc('#a98bff')-col)*(.42*rim)[..., None]
        c.put(sl, m, col, sh, 8)
    # small currents behind, then the three big waves
    rib(curl(spline([(176, 372), (166, 300), (190, 224), (250, 168), (322, 132)]), 1, 21, 1.15), 11)
    rib(curl(spline([(170, 330), (150, 420), (160, 520), (206, 600), (268, 640)]), -1, 24, 1.15), 13)
    rib(curl(spline([(186, 430), (206, 520), (262, 572), (330, 590)]), -1, 19, 1.1), 11)
    rib(curl(spline([(178, 420), (172, 330), (206, 246), (280, 200), (372, 178), (490, 160)]), 1, 26, 1.2), 26, .22, .62)
    rib(curl(spline([(186, 262), (170, 350), (192, 440), (252, 500), (330, 520), (396, 498)]), -1, 28, 1.2), 29, .22, .62)
    r = np.random.default_rng(8); ys, xs = np.nonzero(c.a > .99); ed = cv2.distanceTransform((c.a > .99).astype(np.uint8), cv2.DIST_L2, 5)
    good = ed[ys, xs] > 9; ys, xs = ys[good], xs[good]
    for i in r.choice(len(ys), 150, replace=False): c.glow((xs[i]/S, ys[i]/S), r.uniform(.55, 1.15), '#ffffff', r.uniform(.6, 1))
    big = ed[ys, xs] > 24; bx, by = xs[big], ys[big]; got = []
    while len(got) < 9:
        i = r.integers(len(bx)); q = np.array([bx[i], by[i]])/S
        if all(np.hypot(*(q-g)) > 42 for g in got): got.append(q)
    for q in got:
        L = r.uniform(7, 10)
        for d in ((L, 0), (0, L)):
            sl, u, v, m = c.field(np.array([q-np.array(d), q+np.array(d)]), lambda t: 1.5*np.sin(np.pi*t)**1.6+.05); m = m*(c.a[sl] > .99); c.put(sl, m, np.ones(m.shape+(3,), np.float32), 0)
        c.glow(q, 2.2, '#ffffff', .9)
    return c

if __name__ == '__main__':
    for slug, fn, fnm in [('phoenix-wing', phoenix, 'phoenix'), ('crimson-rose-vine', roses, 'roses'), ('galaxy-wave', galaxy, 'galaxy')]:
        os.makedirs(f'{OUT}/{slug}', exist_ok=True); fn().save(f'{OUT}/{slug}/{fnm}_uv.png'); print(slug)
