# Yellow lightning face mark drawn straight into the realistic head UV (character's RIGHT = image left).
import math, random, numpy as np, cairocffi as cairo
from PIL import Image
S = 2; W = 1024 * S
OUT = (0.45, 0.22, 0.0); YEL = (1.0, 0.84, 0.05); LIGHT = (1.0, 0.96, 0.55); WHITE = (1.0, 1.0, 0.95)

def zig(p0, p1, n, amp, seed):
    rnd = random.Random(seed); p0 = np.array(p0, float); p1 = np.array(p1, float)
    d = p1 - p0; L = np.linalg.norm(d); d /= L; nrm = np.array([-d[1], d[0]])
    pts = [p0]
    for i in range(1, n):
        t = i / n + rnd.uniform(-0.25, 0.25) / n
        side = 1 if i % 2 else -1
        pts.append(p0 + d * L * t + nrm * side * amp * rnd.uniform(0.6, 1.1))
    pts.append(p1); return pts

def bolt_poly(pts, w0):
    # sharp tapered ribbon (miter joints) so it looks like a cut lightning shape
    N = len(pts); L = [0.0]
    for i in range(1, N): L.append(L[-1] + np.linalg.norm(pts[i] - pts[i-1]))
    L = np.array(L) / L[-1]
    left, right = [], []
    for i, p in enumerate(pts):
        if i == 0: d = pts[1] - pts[0]
        elif i == N - 1: d = pts[-1] - pts[-2]
        else:
            a = pts[i] - pts[i-1]; b = pts[i+1] - pts[i]
            d = a / np.linalg.norm(a) + b / np.linalg.norm(b)
        d = d / (np.linalg.norm(d) + 1e-9); n = np.array([-d[1], d[0]])
        w = w0 * (1 - L[i]) ** 0.85 + 0.5
        left.append(p + n * w / 2); right.append(p - n * w / 2)
    return left + right[::-1]

def fill(ctx, poly, rgb, a=1.0):
    ctx.move_to(*(poly[0] * S))
    for p in poly[1:]: ctx.line_to(*(p * S))
    ctx.close_path(); ctx.set_source_rgba(*rgb, a)

def bolt(ctx, p0, p1, n, amp, w0, seed, branches=()):
    pts = zig(p0, p1, n, amp, seed)
    polys = [(pts, w0)]
    for (k, end, bn, bamp, bw, bs) in branches:   # branch from vertex k
        polys.append((zig(tuple(pts[k]), end, bn, bamp, bs), bw))
    for pp, w in polys:   # dark outline + glowless crisp body
        fill(ctx, bolt_poly(pp, w), YEL); ctx.fill_preserve()
        ctx.set_source_rgb(*OUT); ctx.set_line_width(2.2 * S); ctx.set_line_join(cairo.LINE_JOIN_MITER); ctx.stroke()
    for pp, w in polys:
        fill(ctx, bolt_poly(pp, w * 0.42), LIGHT); ctx.fill()
        fill(ctx, bolt_poly(pp, w * 0.16), WHITE); ctx.fill()

def spark(ctx, c, r, rot=0):
    ctx.save(); ctx.translate(c[0] * S, c[1] * S); ctx.rotate(math.radians(rot))
    for k in range(8):
        a = k * math.pi / 4; rr = r if k % 2 == 0 else r * 0.38
        ctx.line_to(rr * S * math.cos(a), rr * S * math.sin(a))
        b = a + math.pi / 8
        ctx.line_to(r * 0.16 * S * math.cos(b), r * 0.16 * S * math.sin(b))
    ctx.close_path(); ctx.restore()
    ctx.set_source_rgb(*YEL); ctx.fill_preserve(); ctx.set_source_rgb(*OUT); ctx.set_line_width(1.5 * S); ctx.stroke()


BOLT = np.array([(-0.08,-0.5),(0.36,-0.5),(0.10,-0.06),(0.34,-0.06),(-0.22,0.5),(-0.03,0.07),(-0.30,0.07)])
def zap(ctx, c, h, rot, lw=2.4):
    cen = BOLT.mean(0)
    def tf(P, k=1.0):
        P = (P - cen) * k + cen
        a = math.radians(rot); R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        return [np.array(c) + R @ (p * h) for p in P]
    fill(ctx, tf(BOLT), YEL); ctx.fill_preserve()
    ctx.set_source_rgb(*OUT); ctx.set_line_width(lw * S); ctx.set_line_join(cairo.LINE_JOIN_MITER); ctx.stroke()
    fill(ctx, tf(BOLT, 0.55), LIGHT); ctx.fill()
    fill(ctx, tf(BOLT, 0.25), WHITE); ctx.fill()

surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, W); ctx = cairo.Context(surf)
# crackle lines first (behind the big bolts)
bolt(ctx, (470, 232), (300, 262), 4, 9, 9, 2)
bolt(ctx, (215, 360), (205, 470), 3, 9, 8, 4)
bolt(ctx, (372, 575), (488, 500), 4, 9, 9, 8)
# big / medium / small bolts
zap(ctx, (372, 178), 150, 62)       # BIG forehead bolt lying across the forehead
zap(ctx, (500, 150), 62, -20)        # small, forehead centre
zap(ctx, (208, 300), 80, 18)         # medium at the temple
zap(ctx, (300, 540), 160, 8)       # BIG cheek bolt
zap(ctx, (462, 448), 58, 25)         # small, side of the nose
zap(ctx, (410, 618), 48, -50)        # small, low cheek (above the mouth)
for c, r, rot in [((548, 205), 20, 0), ((238, 205), 16, 20), ((178, 420), 15, 0), ((228, 635), 15, 15), ((505, 548), 13, 10)]:
    spark(ctx, c, r, rot)

surf.flush()
buf = np.frombuffer(surf.get_data(), np.uint8).reshape(W, W, 4)
b, g, r, a = [buf[..., i].astype(np.float32) for i in range(4)]
af = np.maximum(a, 1) / 255
rgba = np.dstack([r / af, g / af, b / af, a]).clip(0, 255).astype(np.uint8)
im = Image.fromarray(rgba, 'RGBA').resize((1024, 1024), Image.BOX)
im.save('/home/claude/orna-makeup/looks/yellow-lightning-mark/bolt_uv.png')
skin = Image.open('/home/claude/orna-makeup/templates/realistic/base_skin.png').convert('RGBA')
skin.alpha_composite(im); skin.convert('RGB').save('/tmp/bolt_uv_preview.png'); print('ok')
