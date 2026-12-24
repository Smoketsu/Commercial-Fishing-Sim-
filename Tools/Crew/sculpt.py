"""Sculpting helpers shared by heads.py and bodies.py: eyes, hair locks, folds, thread, hands, sleeves and boots.

Metres, Z up, facing -Y, the character's left is +X. A sculpted part is stored as (vertices, faces, paint kind, extra
vertex values). A part named "bib~thread" is fine detail that is only baked onto "bib"; it never becomes game triangles."""
import math
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from sdf import *


def eye(out, c, r, look, key):
    """Eyeball. c, r: ball. look: gaze direction. key: part name. t: degrees away from the gaze, for painting the pupil."""
    L = Lump(A(*c) - r * 1.3, A(*c) + r * 1.3, r / 18)
    L.add(ball(c, r), 0.001)
    v, f = L.mesh()
    out[key] = (v, f, "eye", dict(t=np.degrees(np.arccos(np.clip(((v - A(*c)) / r) @ unit(look), -1, 1)))))


def lids(L, c, r, up, down, thick, tilt=0.0, k=.008):
    """Skin over an eyeball. up, down: opening edge height above and below the middle, as shares of r. thick: lid thickness. tilt: slope of the opening. k: how softly it joins the face."""
    c = A(*c)
    shell = ball(c, r + thick)                               # room for the blinking lid between this and the eyeball
    f, lo, hi = shell
    def g(x, y, z):
        Z = z - c[2] - tilt * (x - c[0])
        a, b = np.maximum(Z - up * r, down * r - Z), (y - c[1]) - r * .1; gap = np.maximum(a, b) + np.maximum(.024 - np.abs(a - b), 0) ** 2 / .096         # <0 inside the opening, which is rounded where the lids meet
        inner = r + .0060 - np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2)
        return np.maximum(np.maximum(f(x, y, z), -gap), inner)
    L.add((g, lo, hi), k)


def tube(pts, radii, n=8, sides=7):
    """Tapered bent tube as a mesh. pts: control points of a curve."""
    P = np.array(pts, np.float32); t = np.linspace(0, 1, n)
    m = len(P) - 1
    from math import comb
    C = sum(comb(m, i) * (t ** i * (1 - t) ** (m - i))[:, None] * P[i] for i in range(m + 1))
    R = np.interp(t, np.linspace(0, 1, len(radii)), radii)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    ref = A(.3, .9, .2); U = np.cross(T, ref); U /= np.linalg.norm(U, axis=1)[:, None]; W = np.cross(T, U)
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    v = (C[:, None] + R[:, None, None] * (np.cos(a)[None, :, None] * U[:, None] + np.sin(a)[None, :, None] * W[:, None])).reshape(-1, 3)
    f = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j) for i in range(n - 1) for j in range(sides)]
    f += [tuple(range(sides))[::-1], tuple((n - 1) * sides + j for j in range(sides))]
    return v, f


def merge(parts):
    V, F, n = [], [], 0
    for v, f in parts:
        V.append(v); F += [tuple(int(i) + n for i in q) for q in f]; n += len(v)
    return np.concatenate(V), F


def smooth(L, s):
    """Soften a solid. s: blur width in grid steps."""
    L.d = gaussian_filter(L.d, s); return L


def curve(pts, n):
    """n points along the Bezier curve that pts control."""
    P = np.array(pts, np.float32); t = np.linspace(0, 1, n); m = len(P) - 1
    return sum(math.comb(m, i) * (t ** i * (1 - t) ** (m - i))[:, None] * P[i] for i in range(m + 1))


def lock(L, pts, radii, k=.004, n=9, join=.006):
    """One thick lock of hair. radii: thickness along it. k: how softly it meets its neighbours."""
    C = curve(pts, n); R = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii)
    lo, hi = C.min(0) - max(radii), C.max(0) + max(radii)
    fs = [cone(C[i], C[i + 1], R[i], R[i + 1])[0] for i in range(n - 1)]
    L.add((lambda x, y, z: np.minimum.reduce([f(x, y, z) for f in fs]), lo, hi), k)


def front(L, x, z, back=False):
    """Point on the front (or back) of solid L at x, z."""
    ys = np.arange(L.lo[1], L.lo[1] + L.h * (L.n[1] - 1), L.h / 2)
    if back: ys = ys[::-1]
    q = np.stack([np.full_like(ys, (x - L.lo[0]) / L.h), (ys - L.lo[1]) / L.h, np.full_like(ys, (z - L.lo[2]) / L.h)])
    d = map_coordinates(L.d, q, order=1, mode="nearest"); i = np.argmax(d < 0)
    return A(x, ys[i], z) if d[i] < 0 else None


def drape(L, xz, n=24, back=False):
    """Curve through (x, z) control points laid on the surface."""
    c = curve([(x, 0, z) for x, z in xz], n)
    return [q for q in (front(L, a[0], a[2], back) for a in c) if q is not None]


def crease(L, xz, r, k, ridge=False, back=False):
    """Fold line on the cloth. r: thickness in the middle. ridge: raise instead of press in. back: on the back instead of the front."""
    q = drape(L, xz, 12, back); w = np.sin(np.linspace(.12, math.pi - .12, len(q))) * r * .55
    for a, b, u, v in zip(q, q[1:], w, w[1:]): (L.add if ridge else L.cut)(cone(a, b, max(u, .001), max(v, .001)), k)


def stitches(lines, long=.0095, gap=.0055, r=.0019):
    """Thread laid along lines of points."""
    parts = []
    for q in lines:
        q = np.array(q); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        at = lambda u: np.array([np.interp(u, s, q[:, i]) for i in range(3)], np.float32)
        for u in np.arange(gap, s[-1] - long, long + gap):
            parts.append(tube((at(u), at(u + long / 2), at(u + long)), (r * .6, r, r * .6), 5, 6))
    return merge(parts)


def knit(v, t, axis_angle):
    """Values the wool pattern needs. t: distance along the stripes. axis_angle: angle round the limb."""
    return dict(t=t, cx=np.cos(axis_angle), cy=np.sin(axis_angle))

def solid(out, key, L, kind, s=0.0, trim=None, **extra):
    """Store sculpted solid L as part key, painted as kind. s: softening in grid steps. trim: function of the points; only the surface
    where it is above 0 is kept, open at the edge. extra: values per vertex, or functions of the vertices."""
    v, f = (smooth(L, s) if s else L).mesh()
    if trim:
        f = f[(trim(*v.T) > 0)[f].all(1)]; used, f = np.unique(f, return_inverse=True); v, f = v[used], f.reshape(-1, 3)
    out[key] = (v, f, kind, {k: np.broadcast_to(np.asarray(q(v) if callable(q) else q, np.float32), len(v)) for k, q in extra.items()})


def thread(out, key, lines):
    """Stitches along lines, baked onto the part called key."""
    out[key + "~thread"] = (*stitches([q for q in lines if len(q) > 3]), "thread", {})


def wool(out, key, L, turn=lambda v: np.arctan2(v[:, 0], v[:, 1]), t=lambda v: v[:, 2], s=.8, kind="knit"):
    """Store L as knitted cloth. turn: angle round the limb. t: distance along the stripes, or above 5 for plain wool."""
    v, f = smooth(L, s).mesh(); a = turn(v)
    out[key] = (v, f, kind, dict(t=np.broadcast_to(np.float32(t(v) if callable(t) else t), len(v)), cx=np.cos(a), cy=np.sin(a)))


PLAIN = 10.02                                                # stripe position that means no stripes


def hand(L, w, f, n, flip, S, r, bones, tag):
    """Open, relaxed hand ready to be posed. w: wrist. f: wrist to knuckles. n: out of the palm. flip: which side the thumb is on.
    S: size. r: finger thickness. bones: gets each finger joint, named with tag."""
    ax, f, n = frame(f, n); ax = ax * flip
    L.add(ball(w + f * .068 * S, (.064 * S, .062 * S, .031 * S), np.stack([ax, f, n])), .03)
    for i, name in enumerate(("index", "middle", "ring", "pinky")):
        u = 1.5 - i; kn = w + S * (f * (.100 - .006 * u * u) + ax * u * .0365)
        L.add(cone(w + f * .03 + ax * u * .014, kn, .036, r * 1.05), .025)
        size = (.94, 1.0, .97, .84)[i]; d0 = unit(f + ax * u * .20); ang, q = 0, kn; path = [kn]
        for l, b, t in zip((.40, .32, .24), (5, 9, 9), (1, .98, .95)):
            ang += math.radians(b); d = d0 * math.cos(ang) + n * math.sin(ang); e = q + d * .118 * S / 1.32 * size * l
            L.add(cone(q, e, r * size * t, r * size * (t - .03)), .008); q = e; path.append(q)
        for j in range(3): bones[f"{name}{j + 1}{tag}"] = (path[j], path[j + 1], "hand" + tag if j == 0 else f"{name}{j}{tag}")
    a = w + S * (f * .030 + ax * .034 + n * .010); b = a + S * (f * .030 + ax * .042 + n * .016); c = b + S * (f * .044 + ax * .012 + n * .010)
    L.add(cone(a, b, r * 1.35, r * 1.15), .03).add(cone(b, c, r * 1.12, r * .98), .010); m = (b + c) / 2
    for j, (u, v) in enumerate(((a, b), (b, m), (m, c))): bones[f"thumb{j + 1}{tag}"] = (u, v, "hand" + tag if j == 0 else f"thumb{j}{tag}")


def sleeve(out, tag, s, e, w, fat, start, kind="knit", grow=0.0, stop=None):
    """One sleeve. s, e, w: shoulder, elbow, wrist. fat: thickness. start: stripe position at the shoulder. grow: metres outside the
    usual sleeve, for a coat. stop: share of the arm covered by a short sleeve."""
    L = Lump(np.minimum(np.minimum(s, e), w) - .20, np.maximum(np.maximum(s, e), w) + .20, .0036)
    ln, d1 = unit(w - e), unit(e - s); bend = unit(np.cross(np.cross(d1, (0, 1, 0)), d1))
    L.add(cone(s * A(.55, 1, .97), s, .105 * fat + grow, .100 * fat + grow), .03).add(cone(s, e, .099 * fat + grow, .088 * fat + grow), .04).add(cone(e, w - ln * .03, .088 * fat + grow, .080 * fat + grow * 1.6), .045)
    for t, k, th in ((.36, -.5, .012), (.66, .6, .014), (.93, .8, .013)): L.add(ring(s + (e - s) * t, d1 + bend * k * .5, .086 * fat + grow, th), .030)
    for t, k in ((.24, -.7), (.54, .5)): L.add(ring(e + (w - e) * t, ln + bend * k * .5, .080 * fat + grow, .013), .030)
    end = lambda x, y, z: (x - w[0]) * ln[0] + (y - w[1]) * ln[1] + (z - w[2]) * ln[2] + .030
    if stop: q = s + d1 * stop; end = lambda x, y, z: (x - q[0]) * d1[0] + (y - q[1]) * d1[1] + (z - q[2]) * d1[2]
    elif kind != "knit": L.cut(ball(w - ln * .022, .068 * fat + grow), .008)               # open cuff
    L.keep(end, .01)
    l1 = np.linalg.norm(e - s); ref = unit(np.cross(d1, (0, 1, 0)))
    def along(v): m = 1 / (1 + np.exp(-((v - e) @ unit(d1 + ln)) / .014)); return ((v - s) @ d1) * (1 - m) + (l1 + (v - e) @ ln) * m + start
    if kind == "knit": wool(out, "sweater" + tag, L, lambda v: np.arctan2((v - s) @ ref, (v - s - np.outer((v - s) @ d1, d1)) @ np.cross(d1, ref)), along, 1.0)
    else: solid(out, "sleeve" + tag, L, kind, 1.0)


def glove(out, tag, w, way, palm, fat, S, r, bones):
    """Rubber glove and the ribbed cuff above it. w: wrist. way: where the hand points. palm: out of the palm. The thumb points forward."""
    way, palm = unit(way), unit(palm); g = max(fat, .84)
    cuff = Lump(w - .16, w + .16, .0034); cuff.add(ring(w - way * .050, way, .060 * g, .027), .01).add(ring(w - way * .014, way, .058 * g, .026), .014)
    ref = unit(np.cross(way, (0, 1, 0))); wool(out, "cuff" + tag, cuff, lambda v: np.arctan2((v - w) @ ref, (v - w) @ np.cross(way, ref)), PLAIN, 0)
    G = Lump(w + way * .07 - .24, w + way * .07 + .24, .0032); base = w + way * .038
    G.add(cone(w - way * .012, base, .060 * g, .047 * g), .02); hand(G, base, way, palm, 1 if frame(way, palm)[0][1] < 0 else -1, S, r, bones, tag)
    G.add(ring(w + way * .004, way, .058 * g, .011, 1.2), .006)                             # rolled rubber edge
    solid(out, "glove" + tag, G, "glove", .8)
    R = Lump(w - .16, w + .16, .0034); R.add(ring(w + way * .012, way, .066 * g, .012, 1.8), .004); solid(out, "grips" + tag, R, "grip", .5)     # handling gloves are on


def scatter(v, f, gap, seed):
    """Spread flowers evenly over a mesh. gap: least distance between two. Returns the middle of each, its two directions on the cloth and its turn."""
    rng = np.random.default_rng(seed); n = np.zeros_like(v); w = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for i in range(3): np.add.at(n, f[:, i], w)              # n: which way the cloth faces at each point
    free, got = rng.permutation(len(v)), []
    while len(free): i = free[0]; got.append(i); free = free[np.linalg.norm(v[free] - v[i], axis=1) > gap]
    ax = [frame(np.cross(n[i], (.3, 1, .2)), n[i])[:2] for i in got]; return v[got], np.array(ax), rng.uniform(0, 6.28, len(got))


def print_on(v, flowers, size):
    """Aloha print at points v: how far inside a petal (t), a leaf (u) and the flower's middle (cx) each one is, below 0 outside. size: metres across half a flower."""
    c, ax, spin = flowers; best = dict(t=np.full(len(v), -9.0), u=np.full(len(v), -9.0), cx=np.full(len(v), -9.0))
    for c_, a_, s_ in zip(c, ax, spin):
        near = np.nonzero(np.abs(v - c_).max(1) < size * 2)[0]; d = v[near] - c_; r = np.linalg.norm(d, axis=1) / size; a = np.arctan2(d @ a_[1], d @ a_[0]) + s_
        for k, q in dict(t=.78 + .22 * np.cos(5 * a) - r, u=.78 + .60 * np.cos(2 * a + 1.2) - r, cx=.27 - r).items(): best[k][near] = np.maximum(best[k][near], q)
    return best


def boots(out, x0, top, size=1.0, slim=1.0, turn=24, cuff=.055):
    """Rubber boots. x0: half the distance between the feet. top: height of the shaft. size: foot. slim: shaft thickness. turn: toes out, degrees. cuff: how far the pale band sits below the top."""
    for s, tag in ((1, ".L"), (-1, ".R")):
        T, U, C = (Lump((min(0, s * .42), -.42, -.03), (max(0, s * .42), .2, hi), .0042) for hi in (top + .08, .14, top + .08)); g = size
        a = math.radians(turn) * s; fx, fy = math.sin(a), -math.cos(a); d = A(fx, fy, 0); ank = min(.14, top * .55)
        at = lambda u, z: (s * x0 + fx * u * g, .01 + fy * u * g, z)
        T.add(cone(at(0, top), at(0, ank), .104 * slim, .088 * slim), .03).add(cone(at(0, .10), at(.150, .090), .090 * g, .096 * g), .06).add(ball(at(.175, .090), (.108 * g, .108 * g, .084)), .035)
        for z, tw in ((ank + .030, .25), (ank + .065, -.18)): T.add(ring(at(0, z), (tw * fx, tw * fy + .1, 1), .086 * slim, .013), .024)     # ankle folds
        C.add(ring(at(0, top - cuff), (0, 0, 1), .101 * slim, .018, 1.6), .004)                       # turned-down top
        C.add(ring(at(.172, .062), (0, 0, 1), .103 * g, .015, 1.8), .004)                    # rubber bumper round the toe
        U.add(cone(at(-.030, .018), at(.175, .018), .108 * g, .121 * g), .02); U.cut(box(at(.055, -.004), (.20, .020, .020), .004, frame(d, (0, 0, 1))), .004)
        for u in np.arange(.10, .27, .034): U.cut(box(at(u, -.006), (.20, .0065, .016), .003, frame(d, (0, 0, 1))), .003)
        T.keep(lambda x, y, z: np.maximum(.02 - z, z - top) + 0 * x + 0 * y, .008); T.cut(ball(at(0, top + .01), (.092 * slim, .092 * slim, .045)), .006); C.keep(lambda x, y, z: .035 - z + 0 * x + 0 * y, .004)          # open at the top
        U.keep(lambda x, y, z: np.maximum(.001 - z, z - .046) + 0 * x + 0 * y, .008)
        solid(out, "boots" + tag, T, "boot", .8); solid(out, "bootband" + tag, C, "bootband", .4); solid(out, "soles" + tag, U, "sole", .4)


def check(out):
    """Every solid must face outwards, or the game draws its inside."""
    for k, (v, f, *_) in out.items():
        if isinstance(f, np.ndarray): assert np.einsum("ij,ij->", v[f[:, 0]] - v.mean(0), np.cross(v[f[:, 1]] - v.mean(0), v[f[:, 2]] - v.mean(0))) > 0, k + " is inside out"
