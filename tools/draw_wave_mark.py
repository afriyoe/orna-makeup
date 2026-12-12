# Green wind-gust face mark drawn straight into the realistic head UV (character's RIGHT = image left).
import math, numpy as np, cairocffi as cairo
from PIL import Image
S = 2  # supersample
W = 1024 * S

def catmull(pts, n=24):
    P = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = map(np.array, P[i-1:i+3])
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2*p1) + (-p0+p2)*t + (2*p0-5*p1+4*p2-p3)*t*t + (-p0+3*p1-3*p2+p3)*t**3))
    out.append(np.array(pts[-1], float))
    return out

def with_spiral(path, turn=1, r0=None, turns=1.15):
    # seamless curl: keep walking from the tail while curvature grows (clothoid-like)
    p = np.array(path[-1], float); q = np.array(path[-2], float)
    th = math.atan2(p[1]-q[1], p[0]-q[0]); r0 = r0 or 28
    out = list(path); total = turns * 2 * math.pi; turned = 0.0; ds = 1.0
    while turned < total:
        k = 1.0 / (r0 * max(0.12, 1 - 0.85 * turned / total))
        th += turn * k * ds; turned += k * ds
        p = p + ds * np.array([math.cos(th), math.sin(th)])
        out.append(p.copy())
    return out[::1]

def _old_spiral(path, turn=1, r0=None, turns=1.15):
    p, q = path[-1], path[-2]
    d = (p - q) / (np.linalg.norm(p - q) + 1e-9)
    nrm = np.array([-d[1], d[0]]) * turn
    r0 = r0 or 28
    c = p + nrm * r0
    a0 = math.atan2(p[1]-c[1], p[0]-c[0])
    out = list(path)
    steps = 60
    for k in range(1, steps + 1):
        t = k / steps
        a = a0 + turn * t * turns * 2 * math.pi * (-1)
        r = r0 * (1 - 0.78 * t)
        out.append(c + r * np.array([math.cos(a), math.sin(a)]))
    return out

def ribbon(pts, wmax, head=0.25, tail=1.0, bias=0.0):
    pts = [np.array(p, float) for p in pts]
    L = [0.0]
    for i in range(1, len(pts)): L.append(L[-1] + np.linalg.norm(pts[i]-pts[i-1]))
    L = np.array(L) / L[-1]
    left, right = [], []
    for i, p in enumerate(pts):
        a = pts[max(i-1, 0)]; b = pts[min(i+1, len(pts)-1)]
        d = (b - a); d /= (np.linalg.norm(d) + 1e-9)
        n = np.array([-d[1], d[0]])
        s = L[i]
        # swell near `bias` position, taper both ends (sharp head, thin curl tail)
        w = wmax * (min(1, s / head) ** 0.7) * (((1 - s) / (1 - head)) ** 0.8 if s > head else 1) if True else 0
        w = max(w, 0.6)
        left.append(p + n * w / 2 * (1 + bias)); right.append(p - n * w / 2 * (1 - bias))
    return left + right[::-1]

def poly(ctx, pts):
    ctx.move_to(*(pts[0] * S))
    for p in pts[1:]: ctx.line_to(*(p * S))
    ctx.close_path()

DARK = (0.02, 0.16, 0.42); MID = (0.10, 0.42, 0.85); LIGHT = (0.55, 0.85, 1.0); WHITE = (0.95, 0.99, 1.0)

def stream(ctx, waypoints, wmax, spiral=None, hi=True):
    path = catmull(waypoints)
    if spiral: path = with_spiral(path, **spiral)
    outline = ribbon(path, wmax)
    # gradient from start to end
    a, b = path[0] * S, path[len(path)//2] * S
    g = cairo.LinearGradient(a[0], a[1], b[0], b[1])
    g.add_color_stop_rgb(0, *MID); g.add_color_stop_rgb(1, *(0.20, 0.62, 0.95))
    poly(ctx, outline); ctx.set_source(g); ctx.fill_preserve()
    ctx.set_source_rgb(*DARK); ctx.set_line_width(2.2 * S); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
    if hi:  # inner highlight streak along one edge
        inner = ribbon(path, wmax * 0.34, bias=0.0)
        off = []
        n = len(inner) // 2
        for i, p in enumerate(path):
            a2 = path[max(i-1, 0)]; b2 = path[min(i+1, len(path)-1)]
            d = b2 - a2; d /= (np.linalg.norm(d) + 1e-9)
            off.append(np.array([-d[1], d[0]]))
        shift = [inner[i] + off[i] * wmax * 0.18 for i in range(n)] + [inner[n + i] + off[n - 1 - i] * wmax * 0.18 for i in range(n)]
        poly(ctx, shift); ctx.set_source_rgba(*LIGHT, 0.95); ctx.fill()
        thin = ribbon(path, wmax * 0.10)
        shift2 = [thin[i] + off[i] * wmax * 0.22 for i in range(n)] + [thin[n + i] + off[n - 1 - i] * wmax * 0.22 for i in range(n)]
        poly(ctx, shift2); ctx.set_source_rgba(*WHITE, 0.9); ctx.fill()

def swirl(ctx, c, r, turn=1, w=9, a0=0.0):
    pts = []
    for k in range(80):
        t = k / 79
        a = a0 + turn * t * 1.6 * 2 * math.pi
        rr = r * (1 - 0.85 * t)
        pts.append(np.array(c) + rr * np.array([math.cos(a), math.sin(a)]))
    outline = ribbon(pts, w, head=0.15)
    poly(ctx, outline); ctx.set_source_rgb(*MID); ctx.fill_preserve()
    ctx.set_source_rgb(*DARK); ctx.set_line_width(1.6 * S); ctx.stroke()

def leaf(ctx, c, size, ang):
    ctx.save(); ctx.translate(c[0] * S, c[1] * S); ctx.rotate(math.radians(ang)); ctx.scale(size * S, size * S)
    ctx.move_to(-1, 0); ctx.curve_to(-0.4, -0.65, 0.5, -0.55, 1, 0); ctx.curve_to(0.5, 0.55, -0.4, 0.65, -1, 0); ctx.close_path()
    ctx.restore()
    ctx.set_source_rgb(*(0.22, 0.80, 0.42)); ctx.fill_preserve(); ctx.set_source_rgb(*DARK); ctx.set_line_width(1.6 * S); ctx.stroke()
    ctx.save(); ctx.translate(c[0] * S, c[1] * S); ctx.rotate(math.radians(ang))
    ctx.move_to(-size * S * 0.85, 0); ctx.line_to(size * S * 0.8, 0); ctx.restore()
    ctx.set_source_rgb(*LIGHT); ctx.set_line_width(1.4 * S); ctx.stroke()


def drop(ctx, c, r):
    ctx.arc(c[0]*S, c[1]*S, r*S, 0, 2*math.pi); ctx.set_source_rgb(*LIGHT); ctx.fill_preserve()
    ctx.set_source_rgb(*DARK); ctx.set_line_width(1.4*S); ctx.stroke()

def claws(ctx, pts, size=14, turn=-1):
    # little foam fingers on a crest
    for (x, y, ang) in pts:
        a = math.radians(ang); d = np.array([math.cos(a), math.sin(a)])
        p0 = np.array([x, y]); p1 = p0 + d*size*0.6; p2 = p0 + d*size
        stream(ctx, [tuple(p0), tuple(p1), tuple(p2)], size*0.45, spiral=dict(turn=turn, r0=size*0.22, turns=0.8), hi=False)

surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, W); ctx = cairo.Context(surf)
# ---- FOREHEAD: a wave rolling from the centre out to the temple, big curling crest at the end
stream(ctx, [(505, 238), (440, 214), (360, 200), (285, 205)], 44, spiral=dict(turn=-1, r0=30, turns=1.3))
claws(ctx, [(258, 168, -150), (238, 190, -175), (276, 158, -125)], size=16, turn=-1)
stream(ctx, [(470, 158), (400, 142), (340, 150)], 18, spiral=dict(turn=-1, r0=14, turns=1.1))
stream(ctx, [(455, 272), (395, 258), (338, 262)], 13, spiral=dict(turn=-1, r0=10, turns=1.0))
# ---- TEMPLE swash connecting forehead and cheek (kept off the eye)
stream(ctx, [(196, 300), (186, 370), (198, 440)], 14, hi=False)
# ---- CHEEK: big wave rising from the jaw side and curling over toward the nose
stream(ctx, [(205, 598), (285, 590), (360, 560), (412, 515), (430, 478)], 46, spiral=dict(turn=-1, r0=28, turns=1.3))
claws(ctx, [(458, 470, -20), (452, 448, -55), (468, 492, 10)], size=15, turn=1)
stream(ctx, [(240, 528), (300, 520), (350, 498)], 20, spiral=dict(turn=-1, r0=14, turns=1.1))
stream(ctx, [(250, 636), (320, 630), (390, 612)], 14, spiral=dict(turn=-1, r0=10, turns=1.0))
# droplets / spray for rhythm
for c, r in [((520, 196), 6), ((535, 222), 3.5), ((222, 250), 5), ((490, 445), 5), ((505, 470), 3), ((170, 470), 4)]:
    drop(ctx, c, r)

surf.flush()
buf = np.frombuffer(surf.get_data(), np.uint8).reshape(W, W, 4)
b, g, r, a = [buf[..., i].astype(np.float32) for i in range(4)]
af = np.maximum(a, 1) / 255
rgba = np.dstack([r / af, g / af, b / af, a]).clip(0, 255).astype(np.uint8)
im = Image.fromarray(rgba, 'RGBA').resize((1024, 1024), Image.BOX)
im.save('/home/claude/orna-makeup/looks/blue-wave-mark/wave_uv.png')
skin = Image.open('/home/claude/orna-makeup/templates/realistic/base_skin.png').convert('RGBA')
skin.alpha_composite(im); skin.convert('RGB').save('/tmp/wave_uv_preview.png')
print('ok')
