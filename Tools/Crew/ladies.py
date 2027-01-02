"""The women who stand outside Madam Pearl's: one body, three dresses, and their own faces, hair and hats, in 1940s style.

    python ladies.py sculpt | low | bake SET | export          as build.py, which does the work. Everything goes to Art/Crew/Ladies

They are kept apart from the crew's wardrobe, so no player can pick their clothes, and the crew's own textures stay as they are.
Heads are sculpted round the crew's common head (see heads.py), and the body has the crew's bones, so CrewFigure moves them too."""
import pickle
import paint
import build, bodies, heads
from bodies import Body, skeleton
from sculpt import *

p = A
# ---------------------------------------------------------------- body
SHAPE = Body("Lady", (0, .10, .80, 1.00, 1.05, 1.17, 1.23, 1.34, 1.46), .62, (((.085, 0, .85), (.080, -.02, .48), (.078, .01, .12)), (.080, .055, .040)), dict(x0=.085, top=.24, turn=12),
             ((.150, .005, 1.285), (.255, .018, 1.050), (.350, -.030, .840)), .5, (.98, .0150), ((0, .004, 1.27), (0, -.012, 1.450), .043), ((0, -.030, 1.580), (.74, .78, .84)), (-3, -50), None)
WAIST, HEM, TRIM = 1.055, .385, .086                         # heights of the belt and of the skirt's edge, and how far the belt is from the middle of the waist, metres


def bodice():
    """Chest and shoulders down to the waist."""
    L = Lump((-.30, -.24, .96), (.30, .24, 1.44), .0036)
    L.add(ball((0, .002, 1.185), (.126, .094, .150)), .04).add(ball((0, -.028, 1.205), (.112, .080, .080)), .05).add(cone((0, 0, 1.09), (0, 0, 1.02), TRIM - .006, TRIM - .003), .045)
    for s in (1, -1): L.add(ball((s * .122, .005, 1.285), .050), .05)
    return L.add(cone((0, .004, 1.29), (0, -.004, 1.36), .060, .050), .05)


def flare(z, out=0.0):
    """Radius of the full skirt at height z. out: metres outside it."""
    return TRIM - .001 + .252 * np.clip((WAIST - .022 - z) / (WAIST - HEM), 0, 1.1) ** .62 + out          # below 1, the power rounds the hips. .022: below the belt


def skirt(low, high, out=0.0, folds=13, deep=.014, thick=.012):
    """A full skirt between two heights, hollow underneath. out: metres outside the usual one. folds: how many pleats. deep: of how many metres. thick: of the cloth."""
    L = Lump((-.42, -.42, low - .03), (.42, .42, high + .03), .0042); X, Y, Z = L.ax; r = np.sqrt(X * X + (Y / .94) ** 2); a = np.arctan2(X, -Y)
    fall = np.clip((WAIST - Z) / (WAIST - HEM), 0, 1); R = flare(Z, out) + deep * fall * (np.cos(folds * a + .6 * np.sin(2 * a)) + .35 * np.cos(2 * folds * a + 1))
    d = (r - R) * .86; L.d = np.maximum(d, -(d + thick)) if high < WAIST - .05 else np.where(Z < WAIST - .10, np.maximum(d, -(d + thick)), d)
    return L.keep(lambda x, y, z: np.maximum(low - z, z - high) + 0 * x + 0 * y, .006)


NONE = dict(t=-9.0, u=-9.0, cx=-9.0)                         # plain cloth for the kind "shirt": no petal, leaf or flower middle anywhere


def dotted(out, key, size, gap, seed):
    """Polka dots on part key. size: radius. gap: least distance between the middles of two. seed: which layout."""
    v, f, kind, _ = out[key]; c, _, _ = scatter(v, f, gap, seed); near = np.full(len(v), 9.0, np.float32)
    for q in c: near = np.minimum(near, np.linalg.norm(v - q, axis=1))
    out[key] = (v, f, kind, dict(NONE, t=(size - near) * 12)); out[key][3].update({k: np.full(len(v), q, np.float32) for k, q in out[key][3].items() if np.isscalar(q)})


def bow(L, c, size, tilt=0.0, k=.006):
    """Ribbon bow on solid L, facing ahead. c: its knot. size: half its width. tilt: how far its left end is up."""
    for s in (1, -1):
        x = unit((s, .10, s * tilt + .18)); q = c + x * size * .56
        L.add(ball(q, (size * .46, size * .17, size * .34), frame(x, (0, -1, 0))[[1, 2, 0]]), k).cut(ball(q - A(0, size * .17, 0) + x * size * .10, (size * .26, size * .09, size * .16), frame(x, (0, -1, 0))[[1, 2, 0]]), k)
    L.add(ball(c - A(0, size * .07, 0), (size * .15, size * .17, size * .18)), k * .5)


def neck(b, out):
    """Bare neck, without the crew's Adam's apple."""
    L = Lump(A(-.14, -.16, b.neck[0][2] - .06), A(.14, .14, b.neck[1][2] + .12), .003); L.add(cone(*b.neck[:2], b.neck[2]), .01); solid(out, "neck", L, "skin", t=3.0)


def limbs(out, bones):
    """Bare arms, stockings and heeled shoes."""
    for m, t in ((1, ".L"), (-1, ".R")):
        s, e, w = (q * A(m, 1, 1) for q in SHAPE.arm); way = unit(w - e); palm = unit(np.cross(way, (0, 1, 0)) * -m); S, r = SHAPE.hand
        G = Lump(np.minimum(s, w) - A(.10, .14, .20), np.maximum(s, w) + A(.10, .14, .0), .0027); G.add(cone(s + (e - s) * .35, e, .038, .034), .02).add(cone(e, w, .035, .0235), .03)
        hand(G, w + way * .006, way, palm, 1 if frame(way, palm)[0][1] < 0 else -1, S, r, bones, t); solid(out, "glove" + t, G, "skin", .8, t=3.0)
        x0 = SHAPE.boot["x0"]; a = math.radians(SHAPE.boot["turn"]) * m; fx, fy = math.sin(a), -math.cos(a); at = lambda u, z: (m * x0 + fx * u, .012 + fy * u, z)          # u: metres ahead of the ankle
        C = Lump((m * x0 - .11, -.24, .0), (m * x0 + .11, .12, .56), .0032); C.add(cone(at(0, .53), at(-.006, .36), .050, .049), .03).add(cone(at(-.006, .36), at(0, .125), .047, .027), .04).add(cone(at(0, .11), at(.105, .045), .028, .030), .03)
        solid(out, "stocking" + t, C, "shorts", .8)
        T = Lump((m * x0 - .12, -.26, -.01), (m * x0 + .12, .12, .18), .0026)          # a pump: toe, sides, heel and a strap round the ankle
        T.add(cone(at(-.008, .070), at(.110, .030), .036, .039), .02).add(ball(at(.135, .028), (.038, .044, .026)), .02); T.cut(cone(at(.0, .135), at(.092, .078), .030, .027), .012)
        T.add(cone(at(-.026, .062), at(-.026, .010), .022, .015), .012).add(ring(at(-.002, .128), (fx * .1, fy * .1, 1), .0325, .0075, 1.5), .004); T.keep(lambda x, y, z: .001 - z + 0 * x + 0 * y, .004)
        solid(out, "shoe" + t, T, "gloss", .6)


def puffs(out, kind, **extra):
    """Short gathered sleeves with a band. extra: values for the paint."""
    for m, t in ((1, ".L"), (-1, ".R")):
        s, e, _ = (q * A(m, 1, 1) for q in SHAPE.arm); d = unit(e - s); q = s + d * .165; side = unit(np.cross(d, (0, 1, 0)))
        L = Lump(np.minimum(s, e) - .12, np.maximum(s, e) + .12, .0032); L.add(cone(s * A(.62, 1, .985), s, .052, .060), .02).add(ball(s + d * .050, (.066, .066, .078), np.stack([side, np.cross(d, side), d])), .03).add(cone(s + d * .06, q, .062, .050), .03)
        X, Y, Z = L.ax; a = np.arctan2((X - s[0]) * side[0] + (Z - s[2]) * side[2], Y - s[1]); u = (X - s[0]) * d[0] + (Y - s[1]) * d[1] + (Z - s[2]) * d[2]
        L.d = L.d - .0042 * np.cos(11 * a) * np.clip(u / .05, 0, 1); L.keep(lambda x, y, z: (x - q[0]) * d[0] + (y - q[1]) * d[1] + (z - q[2]) * d[2], .006); solid(out, "sleeve" + t, L, kind, .8, **extra)
        B = Lump(q - .09, q + .09, .0028); B.add(ring(q, d, .043, .010, 1.5), .004); solid(out, "trim" + t, B, "white", .5)


def dress(out, bones, kind="shirt", **extra):
    """What all three wear: bodice, full skirt, petticoat, belt and the rest. Returns the bodice. kind: of cloth. extra: values for its paint."""
    limbs(out, bones); puffs(out, kind, **extra); B = bodice(); top = B.copy()
    for s in (1, -1): crease(B, [(s * .035, 1.075), (s * .060, 1.12), (s * .075, 1.16)], .006, .018); crease(B, [(s * .03, 1.08), (s * .05, 1.15), (s * .06, 1.22)], .006, .018, back=True)          # darts
    n = SHAPE.neck[2]; B.keep(lambda x, y, z: np.maximum(z - 1.348, WAIST - .02 - z) + 0 * x + 0 * y, .006).cut(cone((0, -.002, 1.30), (0, -.010, 1.42), n + .004, n + .008), .006); solid(out, "bodice", B, kind, .8, **extra)
    solid(out, "skirt", skirt(HEM, WAIST + .005), kind, .6, **extra)
    solid(out, "petticoat", skirt(HEM - .035, HEM + .05, -.034, 26, .006, .009), "white", .5)
    W = Lump((-.16, -.15, WAIST - .05), (.16, .15, WAIST + .05), .0028); W.add(ring((0, 0, WAIST), (0, 0, 1), TRIM, .0085, 2.6), .003); solid(out, "belt", W, "gloss", .5)
    K = Lump((-.05, -.15, WAIST - .05), (.05, -.08, WAIST + .05), .0018); K.add(box((0, -TRIM - .009, WAIST), (.030, .006, .027), .005), .001).cut(box((0, -TRIM - .0145, WAIST), (.018, .010, .015), .003), .002); solid(out, "buckle", K, "metal")
    return top


def collar(out, top, shape, kind="white"):
    """A collar cut from the bodice. top: the bodice. shape: x, y, z -> below 0 where the cloth is."""
    F = top.copy(.008); n = SHAPE.neck[2]; X, Y, Z = F.ax; F.d = np.maximum(np.maximum(np.maximum(F.d, -(top.d + .002)), shape(X, Y, Z)), np.maximum(Z - 1.344, 1.14 - Z)); F.cut(cone((0, -.002, 1.30), (0, -.010, 1.42), n + .002, n + .006), .003); solid(out, "collar", F, kind, .6); return F


def dots(b, out, bones):
    """Red with white polka dots, a round collar and a row of buttons."""
    top = dress(out, bones, **NONE)
    for i, key in enumerate(("bodice", "skirt", "sleeve.L", "sleeve.R")): dotted(out, key, .0135 if key != "skirt" else .0165, .050 if key != "skirt" else .066, 3 + i)
    collar(out, top, lambda x, y, z: np.maximum(np.sqrt((np.abs(x) - .036) ** 2 + (y * .8) ** 2) - .082, np.where(y < 0, .006 - np.abs(x), -1)) * .8 + np.maximum(1.235 - z, 0) * 9)
    V = [front(top, 0, z) for z in np.linspace(1.255, 1.10, 4)]; M = Lump((-.03, -.16, 1.07), (.03, -.05, 1.30), .0016)
    for q in V: M.add(ball(q, (.0095, .006, .0095)), .001)
    solid(out, "buttons", M, "button")


def sailor(b, out, bones):
    """Navy blue with a square sailor's collar, white piping and a red neckerchief."""
    top = dress(out, bones, "coat")
    flap = lambda x, y, z: np.where(y > -.01, np.maximum(np.abs(x) - .118, 1.165 - z), np.maximum(np.abs(x) - .118, np.maximum(1.165 + .9 * np.abs(x) - z, .30 * (1.215 - z) + .0 - np.abs(x))))          # square behind, two long points in front
    F = collar(out, top, flap); edge = []
    for w in (.098, .106): edge += [drape(F, [(-w, 1.28), (-w, 1.175 + .118 - w), (-w, 1.175 + .118 - w), (-w, 1.175 + .118 - w), (0, 1.175 + .118 - w), (w, 1.175 + .118 - w), (w, 1.175 + .118 - w), (w, 1.175 + .118 - w), (w, 1.28)], 70, True)]
    out["collar~thread"] = (*stitches([q for q in edge if len(q) > 3], .016, .0005, .0026), "thread", {})
    c = front(top, 0, 1.205) - A(0, .014, 0); K = Lump(c - .12, c + .12, .0024); bow(K, c, .078)
    for s in (1, -1): K.add(cone(c, c + A(s * .022, -.006, -.040), .010, .016), .008).add(cone(c + A(s * .022, -.006, -.040), c + A(s * .034, -.004, -.085), .016, .009), .008)
    solid(out, "scarf", K, "oil", .6)
    for key in ("skirt",):                                   # two white bands above the hem
        for i, z in enumerate((HEM + .050, HEM + .085)): solid(out, f"band{i}", skirt(z, z + .016, .0035), "white", .4)


def boa(b, out, bones):
    """Sea green with a feather boa."""
    top = dress(out, bones, "coat"); rng = np.random.default_rng(4)
    collar(out, top, lambda x, y, z: np.sqrt(x * x + (y * .9) ** 2) - .066 + 0 * z)
    pts = [(.150, -.275, .700), (.140, -.225, .900), (.135, -.135, 1.100), (.160, -.100, 1.300), (.110, .100, 1.440), (0, .120, 1.350), (-.110, .100, 1.440), (-.160, -.100, 1.300), (-.135, -.135, 1.100), (-.135, -.205, .960)]          # one end longer than the other
    c = catmull(pts, 84); B = Lump((-.34, -.40, .58), (.34, .26, 1.52), .0042)
    for u, v in zip(c, c[1:]): B.add(cone(u, v, .024), .01)
    for i in range(1, len(c) - 1):                           # feathers stick out all round and droop a little
        way = unit(c[i + 1] - c[i - 1]); ax = frame(way, (.3, 1, .2)); turn = rng.uniform(0, 6.28)
        for j in range(8):
            a = turn + j * .785 + rng.uniform(-.25, .25); d = ax[0] * math.cos(a) + ax[2] * math.sin(a); l = rng.uniform(.040, .060)
            lock(B, (c[i], c[i] + d * l * .55 + way * rng.uniform(-.012, .012), c[i] + d * l + way * rng.uniform(-.022, .022) - A(0, 0, .012)), (.010, .0135, .0095), .003, 5)
    solid(out, "boa", B, "pom", .5)


def catmull(pts, n):
    """n points on a smooth curve that goes through every one of pts."""
    from scipy.interpolate import CubicSpline
    P = np.array(pts); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; return CubicSpline(s, P)(np.linspace(0, s[-1], n)).astype(np.float32)


# ---------------------------------------------------------------- faces
def skull(h=.003):
    """The crew's common head with a narrower jaw and smaller ears."""
    L = Lump(p(-.28, -.30, -.29), p(.28, .26, .29), h); L.add(ball(p(0, .010, .020), (.172, .172, .200)), .02).add(ball(p(0, -.040, -.105), (.132, .136, .104)), .09).add(ball(p(0, -.110, -.180), (.040, .040, .034)), .05)
    for s in (1, -1): L.add(ball(p(s * .098, -.118, -.030), (.056, .052, .046)), .04).add(ball(p(s * .176, .005, -.005), (.020, .034, .048)), .02).cut(ball(p(s * .196, -.012, -.002), (.010, .018, .028)), .01)
    return L


def look(out, left, right, brow, shade=0):
    """Eyes with long curled lashes. The arguments are those of heads.eyes()."""
    heads.eyes(out, left, right, brow)
    for s, t, (r, up, _, tilt, _) in ((1, ".L", left), (-1, ".R", right)):
        c = heads.EYES[t]; R = r + .0135; H = Lump(c - .14, c + .14, .0017); rim = []          # R: outside of the lid
        for x in np.linspace(-.82, .92, 15):                 # along the lid's edge, from the nose outwards
            X = s * x * r; z = min(up * r + tilt * X, r * .98); z = z * (1 - .42 * x ** 4); y = -math.sqrt(max(R * R - X * X - z * z, 1e-5)); rim.append(c + A(X, y, z))
        for i, (a, b) in enumerate(zip(rim, rim[1:])): H.add(cone(a, b, .0030 + .0022 * i / 14, .0030 + .0022 * (i + 1) / 14), .002)
        for i, x in enumerate(np.linspace(-.35, 1, 7)):      # seven lashes a side, the outer ones longest
            q = rim[round((x + .82) / 1.82 * 14)] if x < .92 else rim[-1]; l = .026 + .030 * i / 6; d = unit(A(s * (.15 + .95 * i / 6), -.75, .35)); lock(H, (q, q + d * l * .7, q + d * l + A(s * .004, 0, l * .55)), (.0046, .0040, .0012), .002, 7)
        solid(out, "lash" + t, H, "gloss", .4)


def doe(out): look(out, (.062, .80, -.74, -.04, (-.06, -1, .04)), (.062, .80, -.74, .04, (.06, -1, .04)), (.172, .170, -.010, .076, .0140))
def sly(out): look(out, (.061, .30, -.68, .02, (-.14, -1, .00)), (.061, .56, -.70, .00, (-.02, -1, .00)), (.150, .184, -.004, .080, .0145))          # one eyebrow up
def nose(out): heads.nose(out, [ball(p(0, -.192, -.004), (.024, .030, .022)), *heads.both(.017, -.182, -.010, (.014, .016, .012))], .016); v, f, _, _ = out["nose"]; out["nose"] = (v, f, "skin", dict(t=np.full(len(v), .75, np.float32)))          # powdered, not a fisherman's red one


def lips(out, w, h, z, top, arch, smile, teeth, gold=(), mole=False):
    """A mouth with painted lips. The first six are as in heads.mouth(). mole: a beauty spot beside it."""
    heads.mouth(out, 0, w, h, z, top, arch, teeth, gold, (w * .55, .034, .016, z - h * .62, -.116), .0125, 0, None, smile, upper=.0125)
    L = skull(); M = Lump(p(-.14, -.27, -.24), p(.14, -.06, -.02), .0019)
    low = [p(x, -.168 + 2.0 * x * x, z - h + smile * x * x) for x in np.linspace(-.80 * w, .80 * w, 15)]          # as heads.mouth() lays them, a little further out
    for i, (a, b) in enumerate(zip(low, low[1:])): r = .0150 * (1 - .45 * abs(i - 6.5) / 7); M.add(cone(a, b, r), .006)
    edge = lambda x: top + arch * x * x; high = []
    for u in np.linspace(-.97, .97, 21):
        x = u * w; q = front(L, x, edge(x) + .012); peak = .0070 * math.exp(-((abs(u) - .24) / .17) ** 2) - .0035 * math.exp(-(u / .09) ** 2); high.append((q + A(0, -.007, -.007 + peak), .0118 * (1 - .40 * u * u) + peak * .35))          # peak: the two points of a painted upper lip
    for (a, ra), (b, rb) in zip(high, high[1:]): M.add(cone(a, b, ra, rb), .006)
    for s in (0, -1): M.add(cone(high[s][0], low[s], .0055, .0065), .006)
    solid(out, "lipstick", M, "gloss", .8)
    if mole: q = front(L, .088, -.078); D = Lump(q - .02, q + .02, .0012); D.add(ball(q, (.0062, .004, .0062)), .001); solid(out, "mole", D, "gloss")


ROW = lambda w, n, hh, z: tuple((x, w / n * .93, hh, z, 0) for x in np.linspace(-w * (1 - 1 / n), w * (1 - 1 / n), n))          # n even teeth over 2 w
def smile(out): lips(out, .064, .030, -.112, -.098, 3.2, 7.0, ROW(.056, 6, .016, -.102))
def laugh(out): lips(out, .076, .048, -.118, -.096, 2.6, 7.0, ROW(.066, 6, .019, -.102), (4,), True)
def kiss(out):                                               # puckered up
    heads.mouth(out, 0, .018, .012, -.118, -.100, 0, (), (), None, .008, 0, None, 0, upper=.006); M = Lump(p(-.08, -.27, -.19), p(.08, -.10, -.05), .0019)
    for s in (1, -1): M.add(cone(p(s * .013, -.184, -.103), p(s * .030, -.170, -.113), .0155, .0080), .006)
    M.add(cone(p(-.014, -.184, -.127), p(.014, -.184, -.127), .0160), .008).add(cone(p(-.030, -.170, -.114), p(-.014, -.182, -.126), .0070, .0140), .008).add(cone(p(.030, -.170, -.114), p(.014, -.182, -.126), .0070, .0140), .008).cut(ball(p(0, -.200, -.115), (.016, .014, .0045)), .005); solid(out, "lipstick", M, "gloss", .8)


# ---------------------------------------------------------------- hair
def cap(B, off=.014):
    """Hair drawn back from the face, over the whole head. off: metres off the skin."""
    f, lo, hi = ball(p(0, .014, .022), (.172 + off, .174 + off, .200 + off)); c = B.copy(); c.d = np.ones_like(B.d); c.add((f, lo, hi), .001)
    c.cut(ball(p(0, -.200, -.020), (.152, .150, .212)), .012).keep(lambda x, y, z: -.085 - z - .9 * np.maximum(y, 0) + 0 * x, .01); B.d = np.minimum(B.d, c.d)


def roll(B, c, axis, R, r, turns=1.7, wide=.05, n=34):
    """Hair rolled up into a spiral tube. c: middle. axis: through the roll. R: its radius. r: thickness of the strand. wide: length of the tube."""
    ax = frame(axis, (0, .2, 1)); pts = []
    for t in np.linspace(0, 1, n): a = t * turns * 2 * math.pi; q = R * (1 - .62 * t); pts.append(c + (ax[0] * math.cos(a) + ax[2] * math.sin(a)) * q + ax[1] * wide * (.5 - t * .25))
    for i, (u, v) in enumerate(zip(pts, pts[1:])): B.add(cone(u, v, r * (1 - .35 * i / n)), .004)
    B.add(cone(c - ax[1] * wide * .8, c + ax[1] * wide * .1, R * .92, R * .86), .01)


def done(out, B, drop=True):
    """Store hair B, with a pearl at each ear. drop: show the pearls."""
    solid(out, "hair", B, "beard", .8)
    if drop:
        E = Lump(p(-.24, -.06, -.13), p(.24, .06, .0), .0026)
        for s in (1, -1): E.add(ball(p(s * .193, -.012, -.072), .0165), .001)
        solid(out, "pearl", E, "button")


def rolls(out):                                              # two victory rolls in front, curls at the nape
    B = Lump(p(-.34, -.26, -.30), p(.34, .36, .40), .0032); cap(B); rng = np.random.default_rng(21)
    for s in (1, -1): roll(B, p(s * .092, -.070, .272), unit((s * .22, -1, .10)), .066, .024, wide=.09)
    for row, (z, n) in enumerate(((-.075, 9), (-.125, 7))):
        for a in np.linspace(-78, 78, n): d = A(math.sin(math.radians(a)), math.cos(math.radians(a)), 0); roll(B, p(0, .014, z) + d * (.165 - .012 * row) + A(0, 0, rng.uniform(-.006, .006)), unit((d[1], -d[0], 0)), .034, .015, 1.4, .04, 18)
    done(out, B)


def waves(out):                                              # long waves down to the shoulders, and a big curl over one eye
    B = Lump(p(-.40, -.30, -.40), p(.40, .38, .34), .0034); cap(B, .018); rng = np.random.default_rng(8)
    for row, (n, up, l, th) in enumerate(((9, 6, .25, .046), (8, 22, .24, .048), (7, 38, .20, .046))):      # locks, height on the head, length, thickness
        for b in np.linspace(-112 + 6 * row, 112 - 6 * row, n):
            a = 180 + b + rng.uniform(-3, 3); c = heads.scalp(a, up, .004); d = unit((c - p(0, .010, .020)) * A(1, 1, 0)); w = A(-d[1], d[0], 0); pts = []
            for t in np.linspace(0, 1, 14): h = c[2] - l * t; pts.append(A(0, .010, 0) + d * (.170 + .008 * row + .022 * math.sin(h * 46) + .050 * t ** 3) + w * (.014 * math.cos(h * 46) + rng.uniform(-.002, .002)) + A(0, 0, h))          # the waves of all locks lie side by side
            for i, (u, v) in enumerate(zip(pts, pts[1:])): B.add(cone(u, v, th * (1 - .5 * (i / 13) ** 3), th * (1 - .5 * ((i + 1) / 13) ** 3)), .012)
    lock(B, (p(-.05, -.100, .205), p(.06, -.205, .225), p(.165, -.170, .135), p(.185, -.120, .020), p(.215, -.090, -.060)), (.030, .044, .042, .032, .014), .006, 15); done(out, B, False)


def beehive(out):                                            # taller than it has any right to be
    B = Lump(p(-.34, -.30, -.16), p(.34, .36, .86), .0040); cap(B); z = .232
    for i, (R, r) in enumerate(((.128, .056), (.146, .062), (.146, .060), (.132, .057), (.112, .052), (.086, .047), (.054, .040))): B.add(ring(p(.012 * i * (1 if i < 4 else 1.25), .030 + .004 * i, z), (.10 * (-1) ** i, -.06, 1), R, r), .006).add(ball(p(.012 * i, .030, z), (R, R, r)), .01); z += r * 1.42
    roll(B, p(.080, .05, z + .015), unit((.2, -1, .2)), .040, .018, 1.5, .03)
    for s in (1, -1): lock(B, (p(s * .150, -.085, .075), p(s * .205, -.105, .010), p(s * .165, -.120, -.050), p(s * .200, -.112, -.110), p(s * .172, -.120, -.140)), (.012, .016, .015, .012, .005), .004, 15)          # a curl before each ear
    done(out, B)


# ---------------------------------------------------------------- hats
def scarf(out):
    """A spotted headscarf tied in a knot on top."""
    C = Lump(p(-.28, -.26, -.18), p(.28, .30, .40), .0030); n = unit((0, .86, .50)); c = p(0, .014, .022)
    def g(x, y, z):                                          # a band over the head: between two planes, 22 mm off the skin
        X, Y, Z = x, y - c[1], z - c[2]; d = np.sqrt((X / .172) ** 2 + (Y / .174) ** 2 + (Z / .200) ** 2); u = Y * n[1] + Z * n[2] - .065; return np.maximum(np.abs((d - 1) * .172 - .019) - .0075, np.abs(u) - .050 + .012 * np.cos(X * 60)) * .8
    C.add((g, p(-.24, -.24, -.16), p(.24, .26, .30)), .003); k = p(0, -.030, .284)
    C.add(ball(k, (.034, .030, .030)), .012)
    for s in (1, -1): lock(C, (k, k + A(s * .050, -.012, .030), k + A(s * .100, -.006, .085), k + A(s * .125, .010, .070)), (.020, .036, .034, .006), .008, 11)
    solid(out, "scarf", C, "shirt", .7, **NONE); dotted(out, "scarf", .0125, .046, 6)


def dixie(out):
    """A white sailor's hat with its brim turned up, worn on one side."""
    n = unit((-.24, -.06, 1)); c = p(-.020, -.004, .196); ax = frame((0, 1, 0), n); Q = lambda x, y, z: tuple((x - c[0]) * q[0] + (y - c[1]) * q[1] + (z - c[2]) * q[2] for q in ax)          # x, y, z seen from the hat
    H = Lump(p(-.30, -.28, .06), p(.28, .30, .40), .0032)
    def crown(x, y, z): X, Y, Z = Q(x, y, z); return np.maximum((np.sqrt((X / .168) ** 2 + (Y / .172) ** 2 + (np.maximum(Z, 0) / .125) ** 2) - 1) * .125, -Z)
    def brim(x, y, z): X, Y, Z = Q(x, y, z); r = np.sqrt(X * X + Y * Y); return np.maximum(np.abs(r - .186 - .20 * Z) - .0085, np.maximum(-.012 - Z, Z - .078)) * .9
    lo, hi = p(-.29, -.27, .07), p(.27, .29, .39); H.add((crown, lo, hi), .002).add((brim, lo, hi), .010); solid(out, "hat", H, "white", .8)
    for i, h in enumerate((.012, .030, .048, .066)):         # rows of stitching round the brim
        a = np.linspace(0, 2 * math.pi, 120); rim = [c + (ax[0] * math.cos(t) + ax[1] * math.sin(t)) * (.186 + .20 * h + .0085) + ax[2] * h for t in a]; out.setdefault("rows", []).append(rim)
    thread(out, "hat", out.pop("rows"))


def ribbon(out):
    """A big satin bow at the foot of the hair."""
    R = Lump(p(-.24, -.36, .06), p(.24, -.06, .36), .0028); bow(R, p(.070, -.200, .262), .125, .22); solid(out, "ribbon", R, "oil", .7)


# ---------------------------------------------------------------- put together
heads.skull, bodies.neck = skull, neck
heads.SLOTS = dict(eyes=dict(doe=doe, sly=sly), nose=dict(small=nose), mouth=dict(smile=smile, laugh=laugh, kiss=kiss), hair=dict(rolls=rolls, waves=waves, beehive=beehive), hat=dict(scarf=scarf, dixie=dixie, ribbon=ribbon))
heads.EYESETS, heads.NOSES, heads.MOUTHS, heads.HAIRS, heads.HATS = (heads.SLOTS[k] for k in ("eyes", "nose", "mouth", "hair", "hat")); heads.BEARDS = {}
bodies.BODIES = {"Lady": SHAPE}; bodies.OUTFITS = dict(dots=dots, sailor=sailor, boa=boa)
SHOES = {"shorts": "c99272", "white": "fbf4e6"}              # stockings and trimmings are the same for all three
bodies.DYES = {("Lady", "dots"): {**SHOES, "shirt": "d12a2e", "print1": "fff6e6", "gloss": "f4ecdc", "gloss shoe": "c4201f", "button": "fff6e6"},
               ("Lady", "sailor"): {**SHOES, "coat": "22427c", "oil": "d12a2e", "gloss": "d12a2e", "gloss shoe": "f4ecdc", "thread": "22427c"},
               ("Lady", "boa"): {**SHOES, "coat": "12837c", "pom": "ff6fa8", "gloss": "1b1820", "gloss shoe": "1b1820"}}
paint.DYES.update({"gloss lipstick": "c8142a", "gloss mole": "3a1c16", "shirt": "d12a2e", "print1": "fff6e6", "oil": "ff6fa8", "white": "fbf4e6", "freckles": .0, "thread": "b9c4cf"})          # colours on the head, and no freckles
build.LOOKS = ["Lady dots Peach doe small laugh none rolls Ginger scarf", "Lady sailor Olive doe small smile none waves Blond dixie", "Lady boa Brown sly small kiss none beehive Black ribbon"]          # the three women, in the order of LanternRow.Ladies
build.SIZE = dict(Skin=1024, Hair=1024, Gear=1024); build.CLEAN = ("Heads", "Lady"); build.OUT = build.OUT / "Ladies"; build.WORK = build.WORK / "ladies"; build.WORK.mkdir(parents=True, exist_ok=True)
build.BUDGET.update(glove=2600, stocking=500, shoe=900, bodice=1800, skirt=3000, petticoat=1400, belt=400, buckle=200, collar=900, trim=300, sleeve=900, scarf=1500, band0=900, band1=900, boa=10000, buttons=400, lash=700, lipstick=900, mole=60, hair=6000, pearl=300, ribbon=900, hat=1800)
ease = bodies.ease; head_weights, body_weights = heads.weights, bodies.weights


def on_head(piece, part, v):
    """heads.weights(), and lashes that close with the lid."""
    if part[:-2] == "lash": return {"lidU" + part[-2:]: np.ones(len(v), np.float32)}
    if part in ("pearl", "mole"): return {"skull": np.ones(len(v), np.float32)}
    out = head_weights(piece, part, v)
    if piece.startswith("mouth") and part not in ("teeth", "gold"):          # a lower lip that moves in one piece, or the paint on it is drawn out over the chin. A pout stays shut
        x, y, z = v.T; old = out["jaw"] + out["whiskers"]; jaw = dict(mouth_smile=1, mouth_laugh=1, mouth_kiss=0)[piece] * ease((-.108 - z) / (.022 + .040 * ease((np.abs(x) - .070) / .05))) * ease((.060 - y) / .09)
        out = {k: q / np.maximum(1 - old, 1e-6) * (1 - jaw) if k.startswith("lip") else q * 0 for k, q in out.items()}; out["jaw"] = jaw; out["skull"] = 1 - jaw - out["lip.L"] - out["lip.R"]
    return out


def on_body(b, bones, piece, part, v):
    """bodies.weights(), for a skirt that hangs from the hips, whole bare arms, and shoes."""
    side = part[-2:] if part[-2:] in (".L", ".R") else None; name = part[:-2] if side else part; x, y, z = v.T
    if name == "glove":                                      # fingers as on a glove, the rest as a sleeve
        out = body_weights(b, bones, piece, part, v); f = out.pop("forearm" + side); s = body_weights(b, bones, piece, "sweater" + side, v); out.update({k: q * f for k, q in s.items()}); return out
    if name == "trim": return body_weights(b, bones, piece, "sleeve" + side, v)
    if side and name == "stocking": a = bones["foot" + side][0]; f = ease((a[2] + .010 - z) / .05); return {"shin" + side: 1 - f, "foot" + side: f}
    if name == "shoe": return {"foot" + side: np.ones(len(v), np.float32)}
    if side or name == "neck": return body_weights(b, bones, piece, part, v)
    c, s = ease((z - bones["chest"][0][2]) / .10 + .5), ease((z - bones["spine"][0][2]) / .10 + .5)
    return {"chest": c, "spine": s * (1 - c), "hips": (1 - s) * (1 - c)}


heads.weights, bodies.weights = on_head, on_body
if __name__ == "__main__": build.main()
