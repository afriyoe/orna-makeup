# Outline-free painting in the realistic head UV (1024 canvas, painted at 2x). Every shape is a distance field around
# a curve, shaded by tone only (light/shadow), so no contour line is ever drawn. Image left = character RIGHT.
import numpy as np, cv2
from scipy.spatial import cKDTree
S = 2; W = 1024 * S

def hexc(h): return np.array([int(h[i:i+2], 16) / 255 for i in (1, 3, 5)], np.float32)
def ramp(t, stops):
    t = np.clip(t, 0, 1); xs = [s[0] for s in stops]; cs = np.stack([hexc(s[1]) for s in stops])
    return np.stack([np.interp(t, xs, cs[:, k]) for k in range(3)], -1).astype(np.float32)
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1); return t * t * (3 - 2 * t)

def bez(p0, p1, p2, p3, n=160):
    t = np.linspace(0, 1, n)[:, None]; p0, p1, p2, p3 = map(lambda p: np.array(p, float), (p0, p1, p2, p3))
    return (1-t)**3*p0 + 3*(1-t)**2*t*p1 + 3*(1-t)*t*t*p2 + t**3*p3
def spline(pts, n=40):
    P = np.array([pts[0]] + list(pts) + [pts[-1]], float); out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i-1:i+3]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    out.append(P[-1]); return np.array(out)
def curl(path, turn, r0, turns, shrink=.86):
    """continue a path into a smooth spiral"""
    p = path[-1].copy(); d = path[-1] - path[-4]; th = np.arctan2(d[1], d[0]); out = [p.copy()]; done = 0; tot = turns*2*np.pi
    while done < tot:
        k = 1 / (r0 * (1 - shrink*done/tot)); th += turn*k; done += k; p = p + [np.cos(th), np.sin(th)]; out.append(p.copy())
    return np.vstack([path, out[1:]])

class Canvas:
    def __init__(s): s.rgb = np.zeros((W, W, 3), np.float32); s.a = np.zeros((W, W), np.float32)
    def field(s, path, half):
        """returns bbox slices, s (0..1 along), v (-1..1 across), mask"""
        P = np.asarray(path, float) * S
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        q = np.linspace(0, L[-1], max(int(L[-1] / 1.5), 8)); P = np.stack([np.interp(q, L, P[:, k]) for k in (0, 1)], 1); u = q / L[-1]
        w = np.array([half(x) for x in u]) * S; m = w.max() + 4
        x0, y0 = np.maximum((P.min(0) - m).astype(int), 0); x1, y1 = np.minimum((P.max(0) + m).astype(int) + 1, W)
        yy, xx = np.mgrid[y0:y1, x0:x1]; pts = np.stack([xx.ravel(), yy.ravel()], 1)
        d, i = cKDTree(P).query(pts, distance_upper_bound=m)
        ok = np.isfinite(d); i = np.where(ok, i, 0); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
        r = pts - P[i]; side = np.sign(T[i, 0]*r[:, 1] - T[i, 1]*r[:, 0]); sh = xx.shape
        d = np.where(ok, d, 1e6); ww = w[i]
        return (slice(y0, y1), slice(x0, x1)), u[i].reshape(sh), (side*d/(ww+1e-6)).clip(-3, 3).reshape(sh), np.clip(ww - d + .5, 0, 1).reshape(sh).astype(np.float32)
    def shadow(s, sl, mask, blur=7, k=.45, off=(3, 5)):
        """soft shadow only on paint that is already there -> depth without lines"""
        pad = blur*4; y0 = max(sl[0].start-pad, 0); y1 = min(sl[0].stop+pad, W); x0 = max(sl[1].start-pad, 0); x1 = min(sl[1].stop+pad, W)
        m = np.zeros((y1-y0, x1-x0), np.float32); m[sl[0].start-y0:sl[0].stop-y0, sl[1].start-x0:sl[1].stop-x0] = mask
        m = cv2.warpAffine(cv2.GaussianBlur(m, (0, 0), blur), np.float32([[1, 0, off[0]], [0, 1, off[1]]]), (m.shape[1], m.shape[0]))
        s.rgb[y0:y1, x0:x1] *= (1 - k*m)[..., None]
    def put(s, sl, mask, col, sh=.45, blur=7):
        if sh: s.shadow(sl, mask, blur, sh)
        m = mask[..., None]; a0 = s.a[sl][..., None]; a = m + a0*(1-m)
        s.rgb[sl] = (col*m + s.rgb[sl]*a0*(1-m)) / np.maximum(a, 1e-6); s.a[sl] = a[..., 0]
    def glow(s, c, r, col, k=1.0):
        """additive light, clipped to the paint"""
        R = int(r*S*3); cx, cy = int(c[0]*S), int(c[1]*S); y0, y1, x0, x1 = max(cy-R, 0), min(cy+R, W), max(cx-R, 0), min(cx+R, W)
        yy, xx = np.mgrid[y0:y1, x0:x1]; g = np.exp(-((xx-c[0]*S)**2+(yy-c[1]*S)**2)/(2*(r*S)**2))[..., None]*k
        s.rgb[y0:y1, x0:x1] += (hexc(col) - s.rgb[y0:y1, x0:x1]) * np.clip(g, 0, 1)
    def save(s, path):
        rgb = s.rgb.clip(0, 1); a = cv2.resize(s.a, (1024, 1024), interpolation=cv2.INTER_AREA); p = cv2.resize(rgb*s.a[..., None], (1024, 1024), interpolation=cv2.INTER_AREA)
        n, l, st, _ = cv2.connectedComponentsWithStats((a > .04).astype(np.uint8), connectivity=8)  # one piece only: drop stray specks
        a = np.where(l == 1+int(np.argmax(st[1:, 4])), a, 0)
        p = p / np.maximum(a, 1e-4)[..., None]; out = np.dstack([p[..., ::-1].clip(0, 1), a]); cv2.imwrite(path, (out*255 + .5).astype(np.uint8))
