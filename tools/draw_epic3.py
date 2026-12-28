# Three dramatic one-piece face paintings with flame-like S-curves: Jade Dragon, Abyss Kraken, Nine Tail Kitsune.
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
from fieldlib import *
OUT = os.path.join(os.path.dirname(__file__), '..', 'looks')

def smooth_poly(pts, n=14, closed=True):
    P = np.array(pts, float); N = len(P); o = []
    for i in range(N):
        p0, p1, p2, p3 = P[i-1], P[i], P[(i+1) % N], P[(i+2) % N]
        for t in np.linspace(0, 1, n, endpoint=False): o.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    return np.array(o)
def puffy(c, pts, stops, depth=9, sh=.45, raw=False, bias=0., blur=6):
    """filled shape with soft rounded shading (light from top-left), no contour"""
    P = np.array(pts, float) if raw else smooth_poly(pts); P = P*S
    x0, y0 = (P.min(0)-6).astype(int); x1, y1 = (P.max(0)+7).astype(int); m = np.zeros((y1-y0, x1-x0), np.uint8)
    cv2.fillPoly(m, [np.round((P-[x0, y0])*16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    d = cv2.distanceTransform((m > 127).astype(np.uint8), cv2.DIST_L2, 5)/S; h = np.sqrt(np.clip(1-(1-np.clip(d/depth, 0, 1))**2, 0, 1))*depth
    h = cv2.GaussianBlur(h, (0, 0), 1.6*S); gy, gx = np.gradient(h*S/1.0/S*S); L = np.clip(.52 - .42*(gx*.6+gy*.8)*-1*-1, 0, 1)
    c.put((slice(y0, y1), slice(x0, x1)), m.astype(np.float32)/255, ramp(L+bias, stops), sh, blur)
def lick(c, base, tip, bend, w, stops, sh=.4, hook=.35, lines=True):
    """flame-like tongue: S-curved, fat at the root, needle tip"""
    b, t = np.array(base, float), np.array(tip, float); d = t-b; n = np.array([-d[1], d[0]])
    p = bez(b, b+d*.35+n*bend, b+d*.72+n*bend*.9, t-n*0) if hook == 0 else bez(b, b+d*.30-n*bend*hook, b+d*.62+n*bend, t)
    sl, u, v, m = c.field(p, lambda q: w*(1-q)**.72*(.72+.28*np.sin(np.pi*min(q/.35, 1)/2))+.25)
    col = ramp(u, stops)*(1.04-.26*sstep(-.1, 1, v))[..., None]
    if lines: col += (hexc('#ffffff')-col)*(.42*np.exp(-((v+.42)/.17)**2)*sstep(.02, .2, u)*(1-sstep(.6, .95, u)))[..., None]
    c.put(sl, m, col, sh, 6)
def at(path, f):
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; q = np.array([np.interp(f*L[-1], L, path[:, k]) for k in (0, 1)])
    r = np.array([np.interp(min(f+.004, 1)*L[-1], L, path[:, k]) - np.interp((f-.004)*L[-1], L, path[:, k]) for k in (0, 1)]); r /= np.linalg.norm(r)+1e-9
    return q, r, np.array([-r[1], r[0]])

# ------------------------------------------------------------------ JADE DRAGON
def dragon():
    c = Canvas()
    P = spline([(510, 184), (474, 212), (434, 206), (402, 174), (360, 168), (322, 196), (282, 212), (238, 194), (198, 214), (196, 268), (222, 312), (212, 358), (168, 384), (150, 430), (172, 484), (226, 500), (270, 478), (312, 466), (338, 486)], 40)
    W_ = lambda u: 3 + 25*sstep(0, .50, u)*(1-.26*sstep(.72, 1, u))
    G = [(0, '#e8781a'), (.45, '#ffb52e'), (1, '#fff0a0')]; T = [(0, '#0c7f86'), (.5, '#19c3b0'), (1, '#b8fff0')]
    # mane: flame-like licks all along the back (outer side of the coil)
    for i, f in enumerate(np.linspace(.035, .93, 33)):
        q, r, n = at(P, f); w = W_(f); k = 1 if i % 2 else .72
        L = (15 + 46*sstep(.05, .5, f))*k; o = q - (-n)*-1*w*.45 if False else q + n*(-1)*w*-.0
        for sg in (1,):
            nn = n*OUTER; b = q + nn*w*.55; lick(c, b + r*4, b + nn*L - r*L*.95, -.24*OUTER, 5+7*sstep(0, .5, f)*k, G, .34)
    # tail ends in a burst of fire-like tongues; big ones roll off the lower coil onto the cheek
    for a, b, bd, w in [((466, 212), (466, 150), -.22, 8), ((484, 206), (514, 146), -.24, 9), ((496, 198), (552, 176), .22, 9), ((490, 202), (532, 228), .24, 7)]: lick(c, a, b, bd, w, G, .3)
    for a, b, bd, w in [((164, 452), (136, 566), -.22, 14), ((180, 480), (178, 622), .20, 17), ((206, 494), (236, 640), -.22, 18), ((236, 492), (300, 620), .20, 17), ((262, 482), (350, 580), -.20, 14)]: lick(c, a, b, bd, w, G, .36)
    for a, b, bd, w in [((172, 474), (156, 586), .20, 9), ((194, 490), (208, 606), -.2, 10), ((222, 494), (266, 606), .2, 10), ((250, 488), (322, 582), -.2, 9)]: lick(c, a, b, bd, w, T, .36)
    # legs with claws, drawn like curling tongues
    for f, L, sg in [(.455, 60, -1), (.735, 62, -1)]:
        q, r, n = at(P, f); d = n*OUTER*sg; e = q + d*L + r*16; lick(c, q, e, .12, 13, [(0, '#0b6a66'), (1, '#22b795')], .4, 0, False)
        for a in (-.75, -.1, .55): dd = d*np.cos(a)+r*np.sin(a); lick(c, e-dd*3, e+dd*22, .22, 5.4, G, .3)
    sl, u, v, m = c.field(P, W_); vv = v*OUTER
    k = np.cumsum([0]); ln = np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); along = u*ln
    back = ramp(.60-.42*vv*0-.30*np.abs(vv)+.12*np.sin(u*20), [(0, '#06424a'), (.40, '#0d8a78'), (.72, '#28d39a'), (1, '#a8ffcf')])
    row = vv*3.1; cell = np.abs(((along/11 + .5*(np.floor(row) % 2)) % 1)-.5)*2; fr = row % 1
    sc = sstep(.55, 1.0, np.hypot(cell, fr*.95)); back *= (1-.34*sc*sstep(.10, .3, u))[..., None]; back += (hexc('#d9ffe6')-back)*(.30*np.exp(-((np.hypot(cell, fr-.25))/.35)**2)*sstep(.1, .3, u))[..., None]
    belly = ramp(.45+.5*(.5+.5*np.cos(along/8.5*2*np.pi))**.6-.25*sstep(-.75, -1, vv), [(0, '#b85a10'), (.5, '#f7a52a'), (1, '#ffe99a')])
    b = sstep(-.30, -.38, vv)[..., None]; col = back*(1-b)+belly*b; col *= (1-.22*sstep(.55, 1, np.abs(v)))[..., None]
    c.put(sl, m, col.astype(np.float32), .45, 8)
    # head, facing the nose
    o = np.array([322., 482.]); sc_ = 1.02; an = np.radians(-8); R = np.array([[np.cos(an), -np.sin(an)], [np.sin(an), np.cos(an)]])
    H = lambda pts: (np.array(pts, float)*sc_) @ R.T + o
    J = [(0, '#05383f'), (.35, '#0b7a6c'), (.62, '#22c893'), (1, '#c4ffd9')]
    for b_, t_, bd, w in [((2, 0), (-64, -22), .25, 13), ((0, 12), (-58, 10), -.22, 12), ((8, 20), (-34, 52), -.25, 12), ((20, 26), (-4, 66), -.22, 10), ((36, 28), (24, 64), -.2, 8)]: lick(c, H([b_])[0], H([t_])[0], bd, w, G, .42)
    puffy(c, H([(10, 8), (40, 6), (80, 0), (98, 4), (92, 18), (50, 24), (14, 26)]), [(0, '#4a0614'), (.5, '#9c1226'), (1, '#e2404a')], 9, .3)
    lick(c, H([(34, 17)])[0], H([(103, 6)])[0], .10, 5, [(0, '#e23a4a'), (1, '#ff98a0')], .2)
    puffy(c, H([(6, 14), (30, 19), (56, 21), (80, 20), (96, 13), (101, 20), (90, 30), (62, 35), (30, 34), (6, 28)]), J, 8, .4)
    for x, y, h in [(92, 16, -13), (78, 20, -9), (64, 21, -8)]: puffy(c, H([(x-4, y+2), (x+.5, y+h), (x+4, y+1)]), [(0, '#e8d9b0'), (.6, '#fff9e8'), (1, '#ffffff')], 3, .15, True)
    for x, y, h in [(100, 0, 15), (86, 1, 10), (72, 3, 9), (59, 5, 8)]: puffy(c, H([(x-4, y-3), (x+.5, y+h), (x+4, y-3)]), [(0, '#e8d9b0'), (.6, '#fff9e8'), (1, '#ffffff')], 3, .15, True)
    for b_, t_, bd, w in [((18, -20), (-56, -46), .22, 9), ((28, -24), (-26, -60), .20, 7.5)]: lick(c, H([b_])[0], H([t_])[0], bd, w, [(0, '#c9741c'), (.5, '#ffd36a'), (1, '#fffbe0')], .45, .1)
    puffy(c, H([(-6, 18), (-10, -8), (8, -24), (26, -31), (42, -27), (58, -17), (76, -17), (92, -25), (106, -21), (112, -8), (106, 1), (86, 2), (62, 5), (44, 11), (26, 19)]), J, 12, .45)
    puffy(c, H([(20, -18), (34, -27), (54, -20), (60, -11), (44, -14), (30, -11)]), [(0, '#0b7a6c'), (.5, '#36dca0'), (1, '#e6ffe9')], 5, .5)
    puffy(c, H([(35, -10), (45, -13.5), (55, -8), (46, -4.5)]), [(0, '#ff7a00'), (.5, '#ffd21f'), (1, '#fff9b0')], 3, .5)
    puffy(c, H([(45.5, -12), (48.3, -8.5), (46.5, -5), (44, -8.5)]), [(0, '#2a0500'), (1, '#4a1000')], 2, 0)
    puffy(c, H([(94, -15), (102, -16), (105, -10), (98, -9)]), [(0, '#03282e'), (1, '#07444a')], 3, 0)
    c.glow(H([(47.5, -10)])[0], 1.2, '#ffffff', .9)
    # whiskers
    for w0, w1, w2, w3 in [((100, -18), (124, -44), (128, -8), (158, -40)), ((96, 4), (124, 30), (92, 56), (128, 84))]:
        a = H([w0, w1, w2, w3]); sl, u, v, m = c.field(bez(*a), lambda q: 3.4*(1-q)**.6+.5); c.put(sl, m, ramp(.35+.6*u, G), .3, 4)
    return c
OUTER = 1

# ------------------------------------------------------------------ ABYSS KRAKEN
def kraken():
    c = Canvas(); K = [(0, '#1b1560'), (.35, '#3b2bb8'), (.65, '#8b3be0'), (1, '#ff6fd0')]
    def tent(path, w, side=1, tw=.13, sh=.5):
        prof = lambda u: w*(1-u)**.62*(1-tw)+w*tw; sl, u, v, m = c.field(path, prof); vv = v*side
        top = ramp(.12+.62*u+.24*np.clip(-vv, 0, 1), K); under = ramp(.2+.8*u, [(0, '#1fa7c9'), (.5, '#4fe3e0'), (1, '#d8fff6')])
        b = sstep(.22, .40, vv)[..., None]; col = top*(1-b)+under*b; col *= (1.05-.34*sstep(.45, 1, np.abs(v)))[..., None]
        col += (hexc('#e9d2ff')-col)*(.60*np.exp(-((vv+.48)/.15)**2)*(1-.4*u))[..., None]
        c.put(sl, m, col.astype(np.float32), sh, 8)
        L = np.linalg.norm(np.diff(path, axis=0), axis=1).sum(); s_ = 14.
        while s_ < L*.93:
            f = s_/L; ww = prof(f); q, r, n = at(path, f); p = q + n*side*ww*.60; rr = ww*.27
            if rr > 1.2:
                for k, h1, h2 in [(1., '#0e6f95', '#1a8cae'), (.80, '#c9fff4', '#ffffff'), (.42, '#17809f', '#22a0b8')]:
                    t = np.linspace(0, 2*np.pi, 26); puffy(c, p+np.c_[np.cos(t), np.sin(t)][:-1]*rr*k, [(0, h1), (1, h2)], rr, 0, True)
            s_ += max(ww*.70, 4.2)
    s = spline
    tent(curl(s([(176, 330), (140, 270), (150, 190), (206, 140), (262, 142), (300, 108), (348, 74)]), 1, 17, 1.1), 19, 1)
    tent(curl(s([(170, 330), (132, 396), (140, 480), (190, 540), (182, 602), (214, 652)]), -1, 19, 1.1), 19, -1)
    tent(curl(s([(166, 326), (122, 372), (116, 440), (150, 500), (136, 560), (158, 612)]), 1, 14, 1.1), 15, 1)
    tent(curl(s([(180, 340), (158, 420), (182, 496), (240, 534), (262, 586), (318, 622), (366, 612)]), -1, 17, 1.1), 21, -1)
    tent(curl(s([(186, 320), (176, 240), (216, 184), (282, 184), (330, 148), (392, 118), (440, 122)]), 1, 18, 1.15), 21, 1)
    tent(curl(s([(192, 330), (192, 410), (232, 462), (296, 470), (340, 512), (392, 540), (424, 520)]), -1, 17, 1.15), 23, -1)
    tent(curl(s([(192, 310), (206, 246), (260, 214), (330, 214), (380, 180), (440, 186), (486, 196)]), -1, 18, 1.15), 20, 1)
    tent(curl(s([(200, 334), (212, 396), (262, 424), (322, 424), (368, 452), (412, 456)]), -1, 16, 1.1), 17, -1)
    # mantle + eye at the temple
    puffy(c, [(150, 330), (140, 290), (156, 252), (188, 236), (218, 254), (232, 292), (230, 336), (212, 372), (180, 384), (156, 366)], [(0, '#1a1258'), (.38, '#4a2fc4'), (.62, '#a04af0'), (1, '#ffc2f0')], 30, .55, blur=9)
    r = np.random.default_rng(4)
    for x, y, q in [(166, 276, 5), (180, 258, 4), (198, 256, 5.5), (214, 276, 4), (160, 298, 3.4), (184, 274, 3), (202, 274, 2.6)]: c.glow((x, y), q*.55, '#6ff3ff', .85)
    puffy(c, [(166, 322), (182, 303), (206, 302), (222, 318), (208, 336), (182, 338)], [(0, '#0a0838'), (.6, '#1f1670'), (1, '#4030a8')], 6, .3)
    puffy(c, [(171, 321), (185, 307), (205, 306), (217, 318), (205, 331), (184, 333)], [(0, '#ff8a00'), (.5, '#ffd21f'), (1, '#fffbb8')], 8, .1)
    puffy(c, [(179, 319), (194, 315), (209, 318), (194, 324)], [(0, '#120428'), (1, '#2a0a48')], 3, 0); c.glow((187, 312), 1.8, '#ffffff', 1)
    puffy(c, [(162, 316), (178, 296), (204, 292), (226, 308), (206, 302), (182, 306)], [(0, '#3a27a8'), (.5, '#8a45e8'), (1, '#e9b0ff')], 6, .4)
    return c

# ------------------------------------------------------------------ NINE TAIL KITSUNE
def kitsune():
    c = Canvas(); rg = np.random.default_rng(2)
    def tail(pts, w, sh=.42):
        P = spline(pts, 40); ph = rg.uniform(0, 6)
        prof = lambda u: w*(.24+.76*sstep(0, .55, u))*(1 if u < .60 else np.cos((u-.60)/.40*np.pi/2)**.72)+.3
        sl, u, v, m = c.field(P, prof); wav = .05*np.sin(u*16+ph)
        t = u + .10*np.cos(v*9+ph)*.5 + .07*np.sin(v*17+ph*2)*.6 - .10*np.abs(v)
        col = ramp(t, [(0, '#c9b8d8'), (.16, '#f3eaf6'), (.50, '#ffffff'), (.60, '#ffd3cc'), (.68, '#ff5a4a'), (.82, '#d8142e'), (1, '#8d0726')])
        fur = sum(np.sin((v+wav)*k+u*7*(-1)**i+ph*i) for i, k in enumerate((13, 21, 31)))/3
        col *= (1+.075*fur-.24*sstep(-.1, 1, v)*(1-.35*sstep(.55, .7, u)))[..., None]
        col += (hexc('#fff7f0')-col)*(.45*np.exp(-((v+.45)/.18)**2)*sstep(.55, .72, u)*(1-sstep(.85, 1, u)))[..., None]
        c.put(sl, m, col.astype(np.float32), sh, 8)
        for f, sg, L in [(.50, 1, .9), (.58, -1, 1.), (.66, 1, 1.05), (.74, -1, .9)]:   # flicks of fur leaving the tail
            q, r, n = at(P, f); b = q + n*sg*prof(f)*.55; lick(c, b-r*5, b+n*sg*prof(f)*L*.85+r*w*1.25, -.22*sg, w*.32, [(0, '#ffffff' if f < .6 else '#e8283a'), (.5, '#ff7a68' if f < .6 else '#c81030'), (1, '#c20f2c' if f < .6 else '#8d0726')], .16)
    tail([(176, 316), (142, 250), (160, 170), (214, 128), (252, 84), (312, 66)], 17)
    tail([(172, 322), (124, 276), (122, 204), (160, 152), (170, 104), (214, 62)], 16)
    tail([(172, 330), (128, 400), (140, 486), (184, 540), (182, 610), (220, 672)], 18)
    tail([(180, 312), (158, 236), (206, 168), (272, 156), (318, 108), (394, 98)], 18)
    tail([(176, 334), (146, 420), (180, 500), (232, 544), (250, 608), (316, 650)], 19)
    tail([(186, 312), (180, 236), (240, 184), (314, 184), (368, 140), (446, 142)], 18)
    tail([(182, 336), (168, 416), (214, 478), (276, 502), (312, 560), (384, 586)], 20)
    tail([(192, 316), (206, 246), (274, 210), (352, 212), (416, 184), (502, 196)], 16)
    tail([(192, 336), (190, 402), (240, 446), (302, 446), (352, 494), (434, 506)], 18)
    # kitsune mask in the middle: front view, tilted a little toward the face
    o = np.array([188., 322.]); an = np.radians(10); R = np.array([[np.cos(an), -np.sin(an)], [np.sin(an), np.cos(an)]]); H = lambda p: (np.array(p, float)*1.02) @ R.T + o
    Wt = [(0, '#b9a6c6'), (.40, '#efe6f2'), (.6, '#ffffff'), (1, '#ffffff')]; Rd = [(0, '#8d0726'), (.5, '#d8182f'), (1, '#ff6a5c')]
    for g in (-1, 1):
        puffy(c, H([(g*8, -22), (g*22, -34), (g*36, -66), (g*42, -34), (g*36, -8)]), Wt, 9, .5); puffy(c, H([(g*20, -28), (g*28, -37), (g*35, -56), (g*36.5, -34), (g*31, -20)]), Rd, 6, .25)
    puffy(c, H([(0, -28), (20, -26), (37, -12), (36, 6), (22, 22), (11, 40), (0, 47), (-11, 40), (-22, 22), (-36, 6), (-37, -12), (-20, -26)]), Wt, 20, .55, blur=9)
    for g in (-1, 1):
        puffy(c, H([(g*7, 6), (g*17, -5), (g*31, -9), (g*24, 3), (g*14, 8)]), Rd, 4, .12); puffy(c, H([(g*10, 4.5), (g*18, -2), (g*26, -4.5), (g*20, 2.5), (g*14, 5)]), [(0, '#2a0612'), (1, '#4c0a1c')], 3, 0); c.glow(H([(g*18, 0)])[0], 1.5, '#ffd54a', 1)
        for y, L in [(12, 15), (18, 12)]: lick(c, H([(g*32, y-3)])[0], H([(g*(32-L), y+5)])[0], .1, 2.2, Rd, 0, .3, False)
    puffy(c, H([(0, -23), (5, -15), (0, -4), (-5, -15)]), Rd, 4, .1); puffy(c, H([(-5, 31), (0, 29.5), (5, 31), (0, 38)]), [(0, '#2a0612'), (1, '#5a1022')], 3, .1)
    return c

if __name__ == '__main__':
    for slug, fn, f in [('jade-dragon', dragon, 'dragon'), ('abyss-kraken', kraken, 'kraken'), ('nine-tail-kitsune', kitsune, 'kitsune')]:
        os.makedirs(f'{OUT}/{slug}', exist_ok=True); fn().save(f'{OUT}/{slug}/{f}_uv.png'); print(slug)
