"""The fisherman, refined from the approved concept. Metres, Z up, facing -Y, his left is +X. python hero.py [part-group ...]

Every part is stored as (vertices, faces, paint kind, extra vertex values). A part named "bib~thread" is fine detail that
is only baked onto "bib"; it never becomes game triangles."""
import math, sys, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from sdf import *

WORK = os.environ.get("SCULPT", "/tmp/crew-sculpt")          # where sculpts, pictures and game files are written
os.makedirs(WORK, exist_ok=True)
H = A(0, -.03, 1.385)                                        # middle of the head
SH, EL, WR = A(.225, 0, 1.10), A(.460, -.02, 1.005), A(.540, -.085, 1.215)      # raised left arm: shoulder, elbow, wrist
SH2, EL2, WR2 = A(-.225, 0, 1.10), A(-.500, .045, .93), A(-.428, -.100, .805)    # right arm, fist on hip
p = lambda x, y, z: H + A(x, y, z)                                             # point measured from the middle of the head


def eye(out, c, r, look, key):
    """Eyeball. c, r: ball. look: gaze direction. key: part name. t: degrees away from the gaze, for painting the pupil."""
    L = Lump(A(*c) - r * 1.3, A(*c) + r * 1.3, r / 18)
    L.add(ball(c, r), 0.001)
    v, f = L.mesh()
    out[key] = (v, f, "eye", dict(t=np.degrees(np.arccos(np.clip(((v - A(*c)) / r) @ unit(look), -1, 1)))))


def lids(L, c, r, up, down, thick, tilt=0.0, k=.008):
    """Skin over an eyeball. up, down: opening edge height above and below the middle, as shares of r. thick: lid thickness. tilt: slope of the opening. k: how softly it joins the face."""
    c = A(*c)
    shell = ball(c, r + thick)
    f, lo, hi = shell
    def g(x, y, z):
        Z = z - c[2] - tilt * (x - c[0])
        gap = np.maximum(np.maximum(Z - up * r, down * r - Z), (y - c[1]) - r * .1)         # <0 inside the opening
        inner = r + .0006 - np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2)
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


def crease(L, xz, r, k, ridge=False):
    """Fold line on the cloth. r: thickness in the middle. ridge: raise instead of press in."""
    q = drape(L, xz, 12); w = np.sin(np.linspace(.12, math.pi - .12, len(q))) * r * .55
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


# ---------------------------------------------------------------- clothes
def trunk():
    L = Lump((-.42, -.40, .28), (.42, .36, 1.34), .0048)
    L.add(ball((0, -.04, .735), (.310, .290, .265)), .1).add(ball((0, .005, 1.0), (.245, .195, .215)), .13)
    for s in (1, -1):
        L.add(ball((s * .20, .005, 1.085), .098), .09); L.add(cone((s * .125, 0, .56), (s * .14, 0, .46), .155, .14), .07)
    return L.add(cone((0, 0, 1.12), (0, -.01, 1.25), .10, .085), .06)


def bib(out):
    L = trunk(); skin = L.copy()
    L.keep(lambda x, y, z: np.maximum(z - 1.225, .79 - z) + 0 * x + 0 * y, .02); v, f = L.mesh()    # nothing under the bib to poke through
    out["sweater"] = (v, f, "knit", knit(v, v[:, 2].copy(), np.arctan2(v[:, 0], v[:, 1])))
    N = Lump((-.2, -.2, 1.10), (.2, .2, 1.36), .0036)        # fat rolled collar
    N.add(ring((0, -.012, 1.205), (0, -.12, 1), .092, .036, 1.0), .01).add(ring((0, -.010, 1.243), (0, -.16, 1), .084, .030, 1.0), .006)
    v, f = N.mesh(); out["collar"] = (v, f, "knit", knit(v, np.full(len(v), 10.02), np.arctan2(v[:, 0], v[:, 1])))
    edge = lambda x, y: .845 + .245 / (1 + np.exp((np.abs(x) - .165) / .012)) / (1 + np.exp((y + .02) / .02)) + .10 / (1 + np.exp(-(y - .1) / .02)) / (1 + np.exp((np.abs(x) - .11) / .015))
    B = skin.copy(.018)
    for s in (1, -1):                                        # wide legs bagging over the boots
        B.add(cone((s * .135, 0, .52), (s * .158, 0, .345), .160, .136), .05)
        B.add(ring((s * .160, 0, .350), (s * .1, -.05, 1), .104, .040, .9), .03).add(ring((s * .152, 0, .435), (-s * .14, .1, 1), .120, .030, .9), .035)
        B.cut(ball((s * .165, 0, .235), (.108, .108, .07)), .01)
    B.cut(cone((0, -.4, .28), (0, .4, .28), .035, .035), .06)
    whole = B.copy()                                         # before the folds: patches and thread follow this
    for s in (1, -1):                                        # cloth pulled from braces, hips and crotch
        crease(B, [(s * .105, 1.02), (s * .13, .95), (s * .20, .885)], .010, .030)
        crease(B, [(s * .02, .545), (s * .10, .575), (s * .20, .625)], .012, .035)
        crease(B, [(s * .02, .515), (s * .11, .515), (s * .23, .56)], .010, .030)
        crease(B, [(s * .06, .455), (s * .15, .430), (s * .25, .465)], .010, .030)
        crease(B, [(s * .245, .75), (s * .22, .70), (s * .15, .665)], .009, .035)
        crease(B, [(s * .05, .400), (s * .15, .375), (s * .24, .405)], .009, .025)
    crease(B, [(-.13, .905), (0, .885), (.12, .910)], .007, .030); crease(B, [(.02, .60), (.01, .53), (0, .47)], .008, .02)
    top = lambda x, y, z: z - edge(x, y)
    hem = B.copy(.0055); hem.keep(lambda x, y, z: np.abs(top(x, y, z) + .013) - .014, .006)
    B.keep(top, .014); v, f = smooth(B, 1.0).mesh(); out["bib"] = (v, f, "oil", {})
    v, f = hem.mesh(); out["hem"] = (v, f, "oil2", {})
    lines = [drape(whole, [(0, .84), (0, .76), (0, .66), (0, .56)], 60)]
    P = whole.copy(.012); P.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(x) - .088, np.maximum(.888 - z + .35 * np.abs(x) ** 1.5, z - 1.0)), y), .010)
    v, f = P.mesh(); out["pocket"] = (v, f, "oil", {})
    out["pocket~thread"] = (*stitches([drape(P, [(-.078, .985), (-.080, .92), (-.076, .908)], 20), drape(P, [(-.074, .909), (0, .885), (.074, .909)], 40), drape(P, [(.078, .985), (.080, .92), (.076, .908)], 20)]), "thread", {})
    F = whole.copy(.0165); F.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(x) - .096, np.maximum(z - 1.012, .972 + .22 * np.abs(x) - z)), y), .010)
    v, f = F.mesh(); out["flap"] = (v, f, "oil2", {})
    out["flap~thread"] = (*stitches([drape(F, [(-.085, 1.000), (.085, 1.000)], 40)]), "thread", {})
    K = whole.copy(.0075)                                    # knee patches
    def knee(x, y, z):
        a = np.abs(x) - .165; return np.maximum(np.maximum(np.abs(a + .10 * (z - .47)) - .062, np.abs(z - .475 - .12 * a) - .056), y)
    K.keep(knee, .012); v, f = K.mesh(); out["patches"] = (v, f, "patch", {})
    box_ = [(-.050, -.044), (.050, -.044), (.050, .044), (-.050, .044), (-.050, -.044)]; q = []
    for s in (1, -1):
        for a, b in zip(box_, box_[1:]): q.append(drape(K, [(s * (.165 + a[0]), .475 + a[1] + .12 * a[0]), (s * (.165 + b[0]), .475 + b[1] + .12 * b[0])], 16))
    out["patches~thread"] = (*stitches(q), "thread", {}); out["bib~thread"] = (*stitches(lines), "thread", {})
    S = skin.copy(.027)                                      # braces, rounded where they button
    S.keep(lambda x, y, z: np.maximum(np.abs(np.abs(x) - .125 - .10 * np.clip(z - 1.06, 0, 1)) - .030, 1.005 + 9 * np.maximum(np.abs(np.abs(x) - .125) - .012, 0) ** 1.6 - z), .010)
    S.keep(lambda x, y, z: -(np.sqrt(x * x + (y + .01) ** 2) - .105), .01)
    v, f = S.mesh(); out["straps"] = (v, f, "strap", {})
    q = [drape(S, [(s * (.125 + e), 1.035), (s * (.125 + e), 1.07), (s * (.131 + e), 1.13)], 30) for s in (1, -1) for e in (-.021, .021)]
    out["straps~thread"] = (*stitches(q), "thread", {})
    M = Lump((-.2, -.36, .98), (.2, -.05, 1.12), .0022)
    for s in (1, -1):
        a = front(S, s * .127, 1.040); n = unit((0, -1, .18))
        M.add(ball(a, (.027, .027, .012), frame((0, .2, 1), n)), .003).add(ring(a + n * .009, n, .021, .0045), .003).cut(ball(a + n * .016, (.012, .012, .007), frame((0, .2, 1), n)), .003)
    v, f = M.mesh(); out["buttons"] = (v, f, "metal", {})


def boots(out, x0=.165, top=.34, size=1.0, slim=1.0, turn=24):
    """x0: half the distance between the feet. top: height of the shaft. size: foot. slim: shaft thickness. turn: toes out, degrees."""
    T, U, C = (Lump((-.42, -.42, -.03), (.42, .2, hi), .0042) for hi in (top + .08, .14, top + .08)); g = size
    for s in (1, -1):
        a = math.radians(turn) * s; fx, fy = math.sin(a), -math.cos(a); d = A(fx, fy, 0)
        at = lambda u, z: (s * x0 + fx * u * g, .01 + fy * u * g, z)
        T.add(cone(at(0, top), at(0, .14), .104 * slim, .088 * slim), .03).add(cone(at(0, .10), at(.150, .090), .090 * g, .096 * g), .06).add(ball(at(.175, .090), (.108 * g, .108 * g, .084)), .035)
        for z, tw in ((.170, .25), (.205, -.18)): T.add(ring(at(0, z), (tw * fx, tw * fy + .1, 1), .086 * slim, .013), .024)     # ankle folds
        C.add(ring(at(0, top - .055), (0, 0, 1), .101 * slim, .013, 1.9), .004)                       # turned-down top
        C.add(ring(at(.172, .062), (0, 0, 1), .103 * g, .010, 2.4), .004)                    # rubber bumper round the toe
        U.add(cone(at(-.030, .018), at(.175, .018), .108 * g, .121 * g), .02); U.cut(box(at(.055, -.004), (.20, .020, .020), .004, frame(d, (0, 0, 1))), .004)
        for u in np.arange(.10, .27, .034): U.cut(box(at(u, -.006), (.20, .0065, .016), .003, frame(d, (0, 0, 1))), .003)
    T.keep(lambda x, y, z: .02 - z + 0 * x + 0 * y, .01); C.keep(lambda x, y, z: .035 - z + 0 * x + 0 * y, .004)
    U.keep(lambda x, y, z: np.maximum(.001 - z, z - .046) + 0 * x + 0 * y, .008)
    for k, L, c in (("boots", T, "boot"), ("bootband", C, "bootband"), ("soles", U, "sole")): v, f = smooth(L, .8 if k == "boots" else .4).mesh(); out[k] = (v, f, c, {})


def hand(L, w, f, n, flip, pose, S=1.32, r=.0245):
    """w: wrist. f: wrist to knuckles. n: out of the palm. flip: which side the thumb is on. S: size. r: finger thickness.
    pose: "wave" open and spread, "rest" loosely curled, "hip" wrapped round the hip."""
    ax, f, n = frame(f, n); ax = ax * flip; rest = pose != "wave"
    L.add(ball(w + f * .068 * S, (.064 * S, .062 * S, .031 * S), np.stack([ax, f, n])), .03)
    for i in range(4):
        u = 1.5 - i; kn = w + S * (f * (.100 - .006 * u * u) + ax * u * .0365)
        L.add(cone(w + f * .03 + ax * u * .014, kn, .036, r * 1.05), .025)
        size = (.94, 1.0, .97, .84)[i]; d0 = unit(f + ax * u * {"wave": .23, "rest": .10, "hip": .16}[pose]); ang, q = 0, kn
        for l, b, t in zip((.40, .32, .24), {"wave": (6 + 5 * i, 13, 15), "rest": (18 + 5 * i, 26, 22), "hip": (12, 18, 18)}[pose], (1, .98, .95)):
            ang += math.radians(b); d = d0 * math.cos(ang) + n * math.sin(ang); e = q + d * .118 * S / 1.32 * size * l
            L.add(cone(q, e, r * size * t, r * size * (t - .03)), .008); q = e
    a = w + S * (f * .030 + ax * .034 + n * .010); b = a + S * (f * .030 + ax * .046 + n * (.022 if rest else .012)); c = b + S * (f * .048 + ax * (.004 if rest else .020) + n * (.018 if rest else .004))
    L.add(cone(a, b, r * 1.35, r * 1.15), .03).add(cone(b, c, r * 1.12, r * .98), .010)


BARREL_ARMS = (("L", (SH, EL, WR), (.10, -.06, 1), (-.25, -1, .05), (-1, 0, 0), "wave"), ("R", (SH2, EL2, WR2), (.40, -.86, -.30), (.88, .42, -.10), (.2, -.2, 1), "hip"))


def arms(out, limbs=BARREL_ARMS, fat=1.0, S=1.32, r=.0245, start=.43):
    """limbs: side, (shoulder, elbow, wrist), where the hand points, where the palm faces, where the thumb goes, hand pose.
    fat: sleeve thickness. S, r: hand size and finger thickness. start: stripe position at the shoulder."""
    for tag, (s, e, w), way, palm, want, pose in limbs:
        L = Lump(np.minimum(np.minimum(s, e), w) - .20, np.maximum(np.maximum(s, e), w) + .20, .0036)
        ln, d1 = unit(w - e), unit(e - s); bend = unit(ln - d1)                           # bend: into the elbow's inside
        L.add(cone(s * A(.55, 1, .97), s, .105 * fat, .100 * fat), .03).add(cone(s, e, .099 * fat, .088 * fat), .04).add(cone(e, w - ln * .03, .088 * fat, .083 * fat), .045)
        for t, k, th in ((.30, -.5, .013), (.62, .6, .015), (.90, .9, .013)): L.add(ring(s + (e - s) * t, d1 + bend * k * .5, .086 * fat, th), .030)
        for t, k in ((.22, -.7), (.52, .5)): L.add(ring(e + (w - e) * t, ln + bend * k * .5, .080 * fat, .014), .030)
        cuff = Lump(w - .16, w + .16, .0034)                                             # ribbed cuff, its own piece
        g = max(fat, .84); cuff.add(ring(w - ln * .050, ln, .060 * g, .027, 1.0), .01).add(ring(w - ln * .014, ln, .058 * g, .026, 1.0), .014)
        L.keep(lambda x, y, z: (x - w[0]) * ln[0] + (y - w[1]) * ln[1] + (z - w[2]) * ln[2] + .030, .01)
        v, f = smooth(L, 1.0).mesh()
        l1 = np.linalg.norm(e - s); m = 1 / (1 + np.exp(-((v - e) @ unit(d1 + ln)) / .014))
        ref = unit(np.cross(d1, ln)); ang = lambda q, c, d: np.arctan2((q - c) @ ref, (q - c) @ np.cross(d, ref))
        t = ((v - s) @ d1) * (1 - m) + (l1 + (v - e) @ ln) * m + start
        a = np.where(m < .5, ang(v, e, d1), ang(v, e, ln)); out["sweater" + tag] = (v, f, "knit", knit(v, t, a))
        v, f = cuff.mesh(); out["cuff" + tag] = (v, f, "knit", knit(v, np.full(len(v), 10.02), ang(v, w, ln)))
        way, palm = unit(way), unit(palm); G = Lump(w + way * .07 - .24, w + way * .07 + .24, .0034); base = w + way * .038
        G.add(cone(w - ln * .012, base, .060 * g, .047 * g), .02); hand(G, base, way, palm, 1 if frame(way, palm)[0] @ A(*want) > 0 else -1, pose, S, r)
        G.add(ring(w + way * .004, way * .5 + ln * .5, .058 * g, .011, 1.2), .006)            # rolled rubber edge
        v, f = smooth(G, .8).mesh(); out["glove" + tag] = (v, f, "glove", {})


# ---------------------------------------------------------------- hat
def hat(out):
    hz, dome, rim = .140, (.198, .206, .200), (.292, .350, .017)
    def move(x, y, z):                                       # brim turns up in front, droops behind and at the sides
        X, Y, Z = x - H[0], y - H[1], z - H[2] - hz; fr, back = np.clip(-Y - .10, 0, 1), np.clip(Y, 0, 1)
        return X, Y, Z - .13 * X - .9 * fr ** 1.5 + .62 * back + 1.0 * np.maximum(np.abs(X) - .12, 0) ** 1.4
    at0 = H + A(0, 0, hz)
    L = Lump(H + A(-.36, -.40, -.16), H + A(.36, .46, .40), .0040)
    L.add(warp(ball((0, .01, 0), dome), move, .16, at0), .01); L.keep(lambda x, y, z: -move(x, y, z)[2] - .012, .012)
    L.add(warp(ball((0, .055, 0), rim), move, .2, at0), .030)
    def edge(x, y, z):                                       # wired edge of the brim
        X, Y, Z = move(x, y, z); q = np.sqrt((X / rim[0]) ** 2 + ((Y - .055) / rim[1]) ** 2)
        return np.sqrt(((q - .965) * .31) ** 2 + (Z / 1.1) ** 2) - .0125
    L.add((edge, H + A(-.36, -.40, -.16), H + A(.36, .46, .40)), .010)
    for a in (0, 60, 120):                                   # welted seams between the six panels
        d = A(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        def seam(x, y, z, d=d):
            X, Y, Z = move(x, y, z); q = np.sqrt((X / dome[0]) ** 2 + ((Y - .01) / dome[1]) ** 2 + (Z / dome[2]) ** 2)
            return np.sqrt((np.abs(q - 1) * .2) ** 2 + (X * d[0] + (Y - .01) * d[1]) ** 2 + np.minimum(Z - .02, 0) ** 2) - .0058
        L.add((seam, H - .3, H + A(.3, .3, .4)), .007)
    L.add(warp(ball((0, .01, dome[2]), (.022, .022, .012)), move, .16, at0), .006)        # button on top
    L.dent(.0060, .13, 41); v, f = smooth(L, .9).mesh(); X, Y, Z = move(*v.T); q = np.sqrt((X / rim[0]) ** 2 + ((Y - .055) / rim[1]) ** 2)
    out["hat"] = (v, f, "hat", dict(t=np.where(Z < .035, q, 0)))
    M = Lump(H + A(-.3, -.3, 0), H + A(.3, .34, .3), .0034); M.add(warp(ring((0, .01, .034), (0, 0, 1), dome[0] - .002, .009, 1.9), move, .16, at0), .005)
    v, f = M.mesh(); out["hatband"] = (v, f, "band", {})


# ---------------------------------------------------------------- head
def head(out):
    L = Lump(H - .30, H + .30, .0030)
    L.add(ball(p(0, .01, .02), (.172, .172, .20)), .02).add(ball(p(0, -.03, -.115), (.166, .150, .108)), .06)
    for s in (1, -1):
        L.add(ball(p(s * .110, -.128, -.030), (.062, .054, .050)), .030)                 # cheeks pushed up by the grin
        L.add(ball(p(s * .185, .005, -.005), (.028, .044, .060)), .02).cut(ball(p(s * .212, -.012, -.002), (.016, .026, .038)), .012)
        q = [p(s * .062, -.205, -.028), p(s * .118, -.170, -.074), p(s * .134, -.130, -.122)]
        for a, b in zip(q, q[1:]): L.cut(cone(a, b, .006, .005), .016)                   # smile fold
        for dz in (.030, .012, -.006): L.cut(cone(p(s * .126, -.122, .042 + dz * .5), p(s * .158, -.076, .042 + dz * 1.9), .0040, .0016), .012)
    for dz in (0, .024): L.cut(cone(p(-.06, -.172, .128 + dz), p(.06, -.172, .134 + dz), .004), .014)
    m, lo, hi = ball(p(.004, -.170, -.108), (.104, .085, .078))                          # grin: flat above, round below
    L.cut((lambda x, y, z: np.maximum(m(x, y, z), (z - H[2]) - (-.088 + 3.2 * (x - H[0]) ** 2)), lo, hi), .010)
    lip = [p(x, -.164 + 2.0 * x * x, -.186 + 6.6 * x * x) for x in np.linspace(-.075, .083, 9)]
    for a, b in zip(lip, lip[1:]): L.add(cone(a, b, .0135), .010)
    E1, E2, r1, r2 = p(.055, -.150, .064), p(-.053, -.152, .058), .060, .055
    lids(L, E1, r1, .74, -.70, .0105, -.20), lids(L, E2, r2, .50, -.66, .0105, .16)
    v, f = smooth(L, 1.0).mesh()
    red = np.minimum(np.linalg.norm(v - p(.118, -.16, -.032), axis=1), np.linalg.norm(v - p(-.118, -.16, -.032), axis=1)) / .062
    lipd = np.min([np.linalg.norm(v - q, axis=1) for q in lip], axis=0) / .020
    out["skin"] = (v, f, "skin", dict(t=np.minimum(red, lipd + .25)))
    N = Lump(p(-.11, -.34, -.10), p(.11, -.1, .08), .0024)
    N.add(ball(p(.002, -.232, -.004), (.060, .058, .051)), .01)
    for s in (1, -1): N.add(ball(p(.002 + s * .044, -.205, -.022), (.027, .030, .024)), .014)
    v, f = N.mesh(); out["nose"] = (v, f, "nose", {})
    eye(out, E1, r1, (-.12, -1, .08), "eye1"), eye(out, E2, r2, (.24, -1, .00), "eye2")
    I = Lump(p(-.14, -.20, -.22), p(.14, 0, -.03), .003); I.add(ball(p(.004, -.118, -.112), (.116, .034, .082)), .001); v, f = I.mesh(); out["mouthin"] = (v, f, "mouth", {})
    T, Q = (Lump(p(-.12, -.26, -.2), p(.12, -.06, -.04), .0020) for _ in range(2))       # teeth, one of them gold
    for x, w, hh, z, tl in ((-.056, .015, .018, -.088, .10), (-.0215, .018, .027, -.094, -.05), (.0215, .019, .029, -.096, .05), (.060, .015, .018, -.086, -.12), (-.034, .012, .016, -.158, .10)):
        y = -.196 + 2.4 * x * x + (.038 if z < -.15 else 0)
        (Q if x == .060 else T).add(box(p(x, y, z + .8 * x * x), (w, .010, hh), .0062, frame((tl, .12, 1), (x * -2.4, -1, 0))[[0, 2, 1]]), .001)
    v, f = T.mesh(); out["teeth"] = (v, f, "teeth", {}); v, f = Q.mesh(); out["gold"] = (v, f, "gold", {})
    G = Lump(p(-.1, -.26, -.22), p(.1, -.05, -.09), .0026); G.add(ball(p(.012, -.130, -.160), (.056, .040, .022)), .01).cut(cone(p(.008, -.22, -.135), p(.008, -.11, -.133), .004), .010)
    v, f = G.mesh(); out["tongue"] = (v, f, "tongue", {})


def tache(B, p, wide=1.0, drop=1.0, size=1.0):
    """Moustache that sweeps out from under the nose and runs down into beard B. p: point on this head."""
    for s in (1, -1):
        for dy, dz, th, end in ((0, 0, .0270, 1.0), (-.004, .015, .0215, 1.05), (.002, -.017, .0215, .86), (-.012, -.002, .0185, .70)):
            th *= size
            lock(B, (p(s * .008, -.228 + dy, -.052 + dz), p(s * .070 * wide, -.262 + dy, -.066 + dz), p(s * .138 * wide * end, -.222 + dy, -.078 + dz), p(s * .160 * wide * end, -.180 + dy, -.135 * drop + dz * .6), p(s * .150 * wide * end, -.172 + dy, -.205 * drop + dz)),
                 (th * .75, th, th * .95, th * .75, th * .30), .009, 13)


def hair(out):
    rng = np.random.default_rng(7)
    B = Lump(H + A(-.29, -.33, -.47), H + A(.29, .26, .12), .0030)
    ringp = lambda a, w: A(math.sin(a) * w, -math.cos(a) * w * .93, 0)
    for a in np.linspace(-104, 104, 15):                     # solid middle so no gaps show between locks
        e = abs(a) / 104; t = math.radians(a); c = H + ringp(t, .140) + A(0, -.02, -.212 + .205 * e ** 2.3)
        B.add(cone(c, c + A(-.35 * c[0], 0, -.115 * (1 - .75 * e)), .034 - .008 * e, .026 - .008 * e), .03)
    rows = ((13, .135, -.232, .185, .0290), (12, .148, -.208, .135, .0275), (13, .152, -.190, .080, .0230))   # count, ring, root height, length, thickness
    for row, (n, w, z, ln, th) in enumerate(rows):
        for i, a in enumerate(np.linspace(-100, 100, n)):
            a += rng.uniform(-4, 4); e = abs(a) / 104; t = math.radians(a); d = ringp(t, 1)
            root = H + ringp(t, w) + A(0, -.022, z + .205 * e ** 2.3); l = ln * (1 - .50 * e) * rng.uniform(.88, 1.12); sway = rng.uniform(-.022, .022); side = A(d[1], -d[0], 0)
            out_ = .030 + .010 * row
            lock(B, (root, root + d * (out_ + .012) + A(0, 0, -.25 * l) + side * sway, root + d * out_ + A(-.55 * d[0] * l * .6, 0, -.75 * l) - side * sway, root + d * (out_ - .010) + A(-.75 * d[0] * l * .8, -.008, -l) + side * sway * 1.6),
                 (th * .70, th, th * .90, th * .22), .0065)
    for i, a in enumerate(np.linspace(112, 248, 15)):        # fringe of hair under the back of the hat
        t = math.radians(a); d = A(math.sin(t), -math.cos(t), 0); c = p(0, .01, .055) + d * .165; l = rng.uniform(.13, .17)
        lock(B, (c, c + d * .022 + A(0, 0, -.35 * l), c + d * .012 + A(rng.uniform(-.02, .02), 0, -.75 * l), c + d * .040 + A(rng.uniform(-.02, .02), 0, -l)), (.022, .026, .021, .005), .0065)
    tache(B, p); smooth(B, .9); v, f = B.mesh(); out["beard"] = (v, f, "beard", {})
    W = Lump(p(-.18, -.30, .06), p(.18, -.08, .22), .0024)
    for s, zz in ((1, .138), (-1, .120)):                    # bushy brows, one of them up
        for i, u in enumerate(np.linspace(0, 1, 6)):
            root = p(s * (.018 + .080 * u), -.214 + .036 * u, zz + .012 * math.sin(math.pi * u) - (.010 if s < 0 else 0) * (1 - u)); w = .0160 * (1 - .25 * u)
            lock(W, (root, root + A(s * .020, -.012, .013), root + A(s * .044, .004 + .006 * u, .010 - .016 * u)), (w * .8, w, w * .3), .006, 6)
    v, f = smooth(W, .9).mesh(); out["brows"] = (v, f, "brow", {})


GROUPS = dict(bib=bib, boots=boots, arms=arms, hat=hat, head=head, hair=hair)


def check(out):
    """Every solid must face outwards, or the game draws its inside."""
    for k, (v, f, *_) in out.items():
        if isinstance(f, np.ndarray): assert np.einsum("ij,ij->", v[f[:, 0]] - v.mean(0), np.cross(v[f[:, 1]] - v.mean(0), v[f[:, 2]] - v.mean(0))) > 0, k + " is inside out"


def run(job):
    group, name = job; out = {}; group[name](out); check(out); return out


def save(who, group, only=()):
    """Sculpt the named parts (all by default) and store the character as WORK/<who>.npy."""
    path = f"{WORK}/{who}.npy"; out = np.load(path, allow_pickle=True)[0] if os.path.exists(path) and only else {}
    with ProcessPoolExecutor(4) as pool:
        for got in pool.map(run, [(group, k) for k in only or group]): out.update(got)
    np.save(path, np.array([out], dtype=object), allow_pickle=True); print(who, {k: len(v[0]) for k, v in out.items()})


if __name__ == "__main__": save("hero", GROUPS, sys.argv[1:])
