"""Every swappable head part: mouths, eyes, noses, facial hair, hair and headgear.

All are sculpted round one common head with its middle at (0, 0, 0), so any mix fits together. The game stretches the
finished head a little for each body (HEAD in bodies.py). A mouth brings the whole lower face; eyes bring the upper one."""
from sculpt import *

p = A
EYES = {".L": p(.054, -.150, .064), ".R": p(-.054, -.150, .060)}  # middle of each eyeball, the same for every set of eyes
JAW = p(0, .030, -.050)                                      # hinge of the jaw
BONES = {"skull": (p(0, 0, 0), None), "jaw": (JAW, "skull"),      # name -> (place, parent)
         "whiskers": (p(0, -.090, -.170), "jaw"), "mane": (p(0, .080, .040), "skull"),      # a beard lifts off the chest when they look down, long hair and a rain hat's brim off the shoulders when they look up
         **{b + s: (c + A(0, d, z), "skull") for s, c in EYES.items() for b, d, z in (("eye", 0, 0), ("lidU", 0, 0), ("brow", -.06, .066))},
         **{"lip" + s: (p(x, -.165, -.092), "skull") for s, x in ((".L", .085), (".R", -.085))}}


def skull(h=.003):
    """The bare head all parts sit on, with cheeks and ears. h: grid step."""
    L = Lump(p(-.28, -.30, -.29), p(.28, .26, .29), h)
    L.add(ball(p(0, .010, .020), (.172, .172, .200)), .02).add(ball(p(0, -.030, -.115), (.166, .150, .108)), .06)
    for s in (1, -1):
        L.add(ball(p(s * .110, -.128, -.030), (.062, .054, .050)), .030)
        L.add(ball(p(s * .185, .005, -.005), (.028, .046, .062)), .02).cut(ball(p(s * .212, -.012, -.002), (.016, .027, .040)), .012)
    return L


def seam(x, y, z):
    """Below 0 on the lower face. The join runs under the eyes and climbs above the ears."""
    return z + .022 - .100 / (1 + np.exp(-(np.abs(x) - .160) / .006)) - .100 / (1 + np.exp(-(y - .02) / .012))


def flush(v):
    """0 on the reddest part of a cheek or ear, 1 at its edge."""
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    return np.minimum(np.sqrt((x - .118) ** 2 + (y + .16) ** 2 + (z + .032) ** 2) / .062, np.sqrt((x - .205) ** 2 + y ** 2 + z ** 2) / .062)


# ---------------------------------------------------------------- mouths
def mouth(out, x0, w, h, z, top, arch, teeth, gold=(), tongue=(.056, .040, .022, -.160, -.119), lip=.0135, fold=1.0, chin=None, smile=6.6, under=False, out_lip=0.0, upper=.0115, back=.017):
    """A lower face. x0: how far the mouth sits off centre. w, h, z: half width, half height and middle of the opening.
    top, arch: height of the upper edge in the middle and how fast it climbs at the sides. teeth: (x, half width, half height, z, lean).
    gold: indexes of gold teeth. tongue: three radii, height and depth, or None. lip: lower lip thickness. fold: depth of the smile lines.
    chin: (y, z, radii) of an added chin. smile: how fast the lower lip climbs at the sides. under: every tooth stands in the lower jaw. out_lip: lower lip further forward. upper: upper lip thickness in its middle. back: how far the front of a tooth stands behind its lip.
    Every tooth stands behind the lip it grows from, never in front of it. fit.py measures that."""
    L = skull()
    if chin: L.add(ball(p(0, chin[0], chin[1]), chin[2]), .05)
    for s in (1, -1) if fold else ():
        q = [front(L, s * x, z) + A(0, y, 0) for x, y, z in ((.062, -.003, -.028), (.040 + .75 * w, -.003, -.074), (.056 + .75 * w, -.006, -.122))]          # a groove along the skin that fades out, not a hole
        for a, b in zip(q, q[1:]): L.cut(cone(a, b, .006 * fold, .005 * fold), .016)
    m, lo, hi = ball(p(x0, -.170, z), (w, .085, h))
    L.cut((lambda x, y, zz: np.maximum(m(x, y, zz), zz - (top + arch * (x - x0) ** 2)), lo, hi), .010)
    line = [p(x0 + x, -.164 - out_lip + 2.0 * x * x, z - h + smile * x * x) for x in np.linspace(-.75 * w, .75 * w, 11)]
    for a, b in zip(line, line[1:]): L.add(cone(a, b, lip), .010)
    edge = lambda x: top + arch * x * x                      # height of the upper lip, x metres from the middle of the mouth
    rim = [(front(L, x0 + u * w, edge(u * w) + .012) + A(0, .002 + .005 * u * u, -.012 + upper * .7), upper * (1 - .45 * u * u)) for u in np.linspace(-.9, .9, 13)] if upper else []          # thinner and further back towards the corners
    for (a, ra), (b, rb) in zip(rim, rim[1:]): L.add(cone(a, b, ra, rb), .013)
    solid(out, "face", L, "skin", 1.0, lambda x, y, z: .004 - seam(x, y, z), t=lambda v: np.minimum(flush(v), np.min([np.linalg.norm(v - q, axis=1) for q in line], axis=0) / (lip * 1.5) + .25))
    I = Lump(p(-.17, -.20, -.24), p(.17, 0, -.02), .003); I.add(ball(p(x0, -.118, z - .004), (w + .012, .034, h + .004)), .001); solid(out, "mouthin", I, "mouth")
    T, Q = (Lump(p(-.15, -.28, -.25), p(.15, -.06, -.02), .0020) for _ in range(2))
    for i, (x, tw, hh, tz, lean) in enumerate(teeth):
        y = (-.164 - out_lip + 2 * x * x - lip if under or tz < z - .03 else front(L, x0 + x, edge(x) + .010)[1]) + .010 + back          # the front of its lip, half a tooth, and a gap
        (Q if i in gold else T).add(box(p(x0 + x, y, tz + .8 * x * x), (tw, .010, hh), .0062, frame((lean, .12, 1), (x * -2.4, -1, 0))[[0, 2, 1]]), .001)
    if len(teeth) > len(gold): solid(out, "teeth", T, "teeth")
    if gold: solid(out, "gold", Q, "gold")
    if tongue:
        G = Lump(p(-.1, -.26, -.24), p(.1, -.04, -.08), .0026); G.add(ball(p(x0 + .008, tongue[4], tongue[3]), tongue[:3]), .01).cut(cone(p(x0 + .006, -.22, tongue[3] + .025), p(x0 + .006, -.10, tongue[3] + .027), .004), .010)
        solid(out, "tongue", G, "tongue")


def grin(out): mouth(out, .004, .104, .078, -.108, -.088, 3.2, ((-.056, .015, .018, -.088, .10), (-.0215, .018, .027, -.094, -.05), (.0215, .019, .029, -.096, .05), (.060, .015, .018, -.086, -.12), (-.034, .012, .018, -.155, .10)), (3,))
def beam(out): mouth(out, 0, .116, .082, -.102, -.076, 1.5, ((-.080, .016, .017, -.080, .08), (-.052, .015, .021, -.086, .05), (-.020, .016, .030, -.092, -.04), (.020, .018, .032, -.094, .05), (.080, .015, .017, -.080, -.10), (.030, .013, .018, -.152, -.08)), (1,), (.066, .042, .022, -.157, -.114), smile=5.0)
def buck(out): mouth(out, .004, .066, .052, -.130, -.112, 3.0, ((-.019, .0175, .034, -.124, .05), (.019, .0185, .031, -.121, -.04)), (), (.036, .034, .017, -.166, -.130), .0125, .7, (-.085, -.215, (.066, .056, .046)), 8.0)
def grump(out): mouth(out, 0, .078, .024, -.138, -.120, -7.0, ((-.030, .0125, .017, -.139, .06), (.026, .0135, .020, -.136, -.05)), (), None, .0175, .8, (-.110, -.205, (.096, .062, .048)), -7.0, True, .016, back=.012)
def whistle(out):
    mouth(out, .012, .032, .034, -.128, -.080, 0, ((.000, .012, .014, -.112, .06),), (0,), None, .001, .6, (-.10, -.205, (.070, .050, .040)), 0, upper=0, back=.004)
    L = Lump(p(-.08, -.26, -.20), p(.10, -.10, -.06), .0024); L.add(ring(p(.012, -.178, -.128), (.06, -1, .12), .036, .0165, 1.35), .01); solid(out, "lips", L, "skin", 1.0, t=.35)      # puckered up
def blep(out):
    mouth(out, 0, .096, .056, -.112, -.096, 3.4, ((-.054, .014, .015, -.096, .06), (-.018, .017, .022, -.100, -.03), (.019, .017, .020, -.099, .05), (.055, .014, .015, -.094, -.06)), (), None, smile=6.0)
    G = Lump(p(-.08, -.32, -.27), p(.10, -.06, -.09), .0026); c = curve([p(.022, -.110, -.140), p(.022, -.232, -.110), p(.026, -.268, -.165), p(.028, -.285, -.206)], 19)          # c: middle line of the tongue hanging out, root to tip
    left = np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1)[::-1])[::-1]          # metres from the start of each piece to the tip
    for a, b, d in zip(c, c[1:], left): G.add(ball((a + b) / 2, (.036 * min(1, (d + .004) / .085) ** .6, .014, .015), frame(b - a, (0, -1, .4))), .012)          # half as wide, which narrows over the last 85 mm so its end still looks round when it points at you, half as long, half as thick
    for a, b, d in zip(c[4:], c[5:], left[4:]):
        if d > .030: G.cut(cone(a + unit(np.cross(b - a, (1, 0, 0))) * -.016, b + unit(np.cross(b - a, (1, 0, 0))) * -.016, .0035), .008)          # the groove down its middle, which stops short of the tip
    solid(out, "tongue", G, "tongue", .8)


# ---------------------------------------------------------------- eyes
def eyes(out, left, right, brow):
    """An upper face. left, right: (eyeball radius, lid above, lid below, tilt, gaze) as in lids(). brow: (height left, height right, tilt, length, thickness)."""
    L = skull(); W = Lump(p(-.20, -.31, .04), p(.20, -.06, .24), .0024)
    for dz in (0, .024): L.cut(cone(p(-.06, -.172, .134 + dz), p(.06, -.172, .140 + dz), .004), .014)
    for s, tag, (r, up, down, tilt, gaze) in ((1, ".L", left), (-1, ".R", right)):
        c = EYES[tag]; lids(L, c, r, up, down, .0130, tilt)
        for dz in (.030, .012, -.004): L.cut(cone(p(s * .128, -.122, .046 + dz * .5), p(s * .158, -.076, .050 + dz * 1.7), .0040, .0016), .012)     # crow's feet
        E = {}; eye(E, c, r, gaze, "eye"); out["eye" + tag] = E["eye"]
        S = Lump(c - r * 1.35, c + r * 1.35, .0013); rise = math.asin(up) + math.radians(7)                          # blink: a shell that waits under the upper lid
        turn = lambda z, y, rise=rise: np.arctan2(z * math.cos(rise) - y * math.sin(rise), y * math.cos(rise) + z * math.sin(rise))
        def shell(x, y, z, c=c, r=r, turn=turn):
            q = np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2); a = turn(z - c[2], c[1] - y)                  # a: angle up from the resting edge
            return np.maximum(np.abs(q - r - .0030) - .0017, np.maximum(-a, a - math.radians(215)) * r)
        S.add((shell, c - r * 1.2, c + r * 1.2), .001); solid(out, "lidU" + tag, S, "skin", t=3.0)
    X, Y, Z = L.ax; L.d = L.d + .0006 * np.clip((.0035 - seam(X, Y, Z)) / .008, 0, 1)      # tucked in where the lower face overlaps
    solid(out, "face", L, "skin", 1.0, lambda x, y, z: seam(x, y, z) + .012, t=flush)
    hl, hr, tilt, long, thick = brow
    for s, tag, zz in ((1, ".L", hl), (-1, ".R", hr)):
        W = Lump(p(min(0, s * .2), -.31, .04), p(max(0, s * .2), -.06, .26), .0024)
        roots = [front(L, s * (.018 + long * u), zz + .012 * math.sin(math.pi * u) + tilt * (u - .5)) + A(0, -.015, 0) for u in np.linspace(0, 1, 6)]          # rests on the forehead
        for a, c in (*zip(roots, roots[1:]), *zip(roots[::-1], roots[-2::-1])): c[1] = min(c[1], a[1] + .012)          # spans the dip behind an eyelid in one piece
        for u, root in zip(np.linspace(0, 1, 6), roots):
            w = thick * (1 - .25 * u)
            lock(W, (root, root + A(s * .020, -.010, .013), root + A(s * .044, .010 + .008 * u, .010 - .016 * u + tilt * .3)), (w * .8, w, w * .3), .006, 6)
        solid(out, "brow" + tag, W, "brow", .9)


def wonky(out): eyes(out, (.060, .74, -.70, -.20, (-.12, -1, .08)), (.055, .50, -.66, .16, (.24, -1, .00)), (.140, .120, 0, .080, .0160))
def worried(out): eyes(out, (.060, .84, -.74, -.20, (-.18, -1, -.06)), (.054, .76, -.70, .20, (.14, -1, .05)), (.143, .137, -.028, .066, .0135))
def wide(out): eyes(out, (.066, .88, -.82, -.10, (-.08, -1, .10)), (.060, .86, -.80, .10, (.18, -1, .06)), (.142, .136, 0, .074, .0145))
def sleepy(out): eyes(out, (.060, .16, -.62, -.12, (-.10, -1, -.10)), (.058, .06, -.60, .12, (.06, -1, -.12)), (.126, .132, -.012, .080, .0170))
def fierce(out): eyes(out, (.056, .50, -.62, .42, (-.10, -1, .0)), (.060, .54, -.64, -.42, (.10, -1, .0)), (.122, .124, .046, .084, .0190))


# ---------------------------------------------------------------- noses
def nose(out, shapes, k=.014):
    """shapes: rounded shapes that melt into one nose. k: how softly."""
    N = Lump(p(-.12, -.39, -.14), p(.12, -.08, .11), .0024)
    for q in shapes: N.add(q, k)
    solid(out, "nose", N, "nose", .8)


def both(x, y, z, r): return [ball(p(s * x, y, z), r) for s in (1, -1)]
def bulb(out): nose(out, [ball(p(.002, -.232, -.004), (.060, .058, .051)), *both(.045, -.205, -.022, (.027, .030, .024))])
def droop(out): nose(out, [cone(p(0, -.165, .052), p(.004, -.240, .002), .025, .034), cone(p(.004, -.240, .002), p(.007, -.288, -.050), .034, .044), *both(.034, -.250, -.046, (.023, .028, .021))], .020)
def button(out): nose(out, [ball(p(0, -.200, -.012), (.032, .034, .028)), *both(.026, -.190, -.018, (.018, .020, .016))])
def hook(out): nose(out, [cone(p(0, -.158, .066), p(0, -.228, .044), .021, .025), cone(p(0, -.228, .044), p(0, -.258, -.024), .025, .021), *both(.026, -.212, -.018, (.021, .030, .018))], .018)
def spud(out): nose(out, [ball(p(0, -.200, .004), (.078, .044, .044)), ball(p(.012, -.226, .012), (.040, .034, .034)), *both(.062, -.198, -.014, (.030, .032, .027)), ball(p(-.036, -.236, .020), (.014, .012, .012))])


# ---------------------------------------------------------------- facial hair
def tache(B, wide=1.0, drop=1.0, size=1.0, curl=0.0):
    """Moustache sweeping out from under the nose. drop: how far the ends hang. curl: metres the ends turn up instead."""
    for s in (1, -1):
        if not curl: B.add(ball(p(s * .112 * wide, -.150, -.092), (.030, .034, .036)), .012)          # fills the hollow of the cheek behind it
        for dy, dz, th, end in ((0, 0, .0270, 1.0), (-.004, .015, .0215, 1.05), (.002, -.017, .0215, .86), (-.012, -.002, .0185, .70)):
            th *= size; tail = (p(s * .142 * wide * end, -.138 + dy, -.135 * drop + dz * .6), p(s * .132 * wide * end, -.134 + dy, -.205 * drop + dz))
            if curl and end < 1: tail = (p(s * .150 * end, -.200 + dy, -.082 + dz), p(s * .160 * end, -.186 + dy, -.080 + dz))
            elif curl: tail = (p(s * .185 * wide * end, -.190 + dy, -.075 + dz * .5), p(s * .175 * wide * end, -.186 + dy, -.066 + curl + dz * .5))
            lock(B, (p(s * .008, -.200 + dy, -.052 + dz), p(s * .070 * wide, -.210 + dy, -.066 + dz), p(s * (.138 if curl else .130) * wide * end, (-.186 if curl else -.164) + dy, -.078 + dz), *tail), (th * .75, th, th * .95, th * .75, th * .30), .009, 13)


around = lambda a, w: A(math.sin(a) * w, -math.cos(a) * w * .93, 0)                       # point on a ring round the chin; a = 0 is straight ahead


def mane(B, wide, long, seed=7):
    """Beard round the jaw. wide: degrees to each side. long: length in the middle against the fisherman's."""
    rng = np.random.default_rng(seed)
    for a in np.linspace(-wide, wide, max(5, int(wide / 7))):    # solid middle so no gaps show between locks
        e = abs(a) / 104; t = math.radians(a); c = around(t, .140) + A(0, -.02, -.212 + .165 * e ** 2.3)
        B.add(cone(c, c + A(-.35 * c[0], 0, -.115 * long * (1 - .75 * e)), .034 - .008 * e, .026 - .008 * e), .03)
    for row, (n, w, z, ln, th) in enumerate(((13, .135, -.232, .185, .0290), (12, .148, -.208, .135, .0275), (13, .152, -.190, .080, .0230))):   # count, ring, root height, length, thickness
        n = max(4, round(n * wide / 104))
        for a in np.linspace(-wide * .96, wide * .96, n):
            a += rng.uniform(-4, 4); e = abs(a) / 104; t = math.radians(a); d = around(t, 1)
            root = around(t, w) + A(0, -.022, z + .165 * e ** 2.3); l = ln * long * (1 - .50 * e) * rng.uniform(.88, 1.12); sway = rng.uniform(-.022, .022); side = A(d[1], -d[0], 0); o = .030 + .010 * row
            lock(B, (root, root + d * (o + .012) + A(0, 0, -.25 * l) + side * sway, root + d * o + A(-.55 * d[0] * l * .6, 0, -.75 * l) - side * sway, root + d * (o - .010) + A(-.75 * d[0] * l * .8, -.008, -l) + side * sway * 1.6),
                 (th * .70, th, th * .90, th * .22), .0065)


def whiskers(out, make, low=-.50):
    B = Lump(p(-.30, -.34, low), p(.30, .26, .12), .0030); make(B); solid(out, "beard", B, "beard", .9)


def beard(out): whiskers(out, lambda B: (mane(B, 104, 1.0), tache(B)))
def walrus(out):                                             # a broom: three rows of locks that hang over the mouth
    def make(B):
        rng = np.random.default_rng(12)
        for s in (1, -1):
            B.add(cone(p(s * .010, -.212, -.056), p(s * .105, -.182, -.082), .028, .022), .02)      # solid middle so no gaps show
            for row, (n, dy, dz, ln, th) in enumerate(((8, .004, -.014, 1.00, .0215), (7, -.014, -.002, .84, .0205), (6, -.024, .012, .62, .0190))):      # locks, forward, up, length, thickness
                for u in np.linspace(.02, 1, n):
                    x = .010 + .118 * u; root = p(s * x, -.224 + .050 * u ** 1.6 + dy, -.054 - .030 * u ** 1.5 + dz); l = (.074 + .062 * u ** 1.5) * ln * rng.uniform(.90, 1.10); mid = 1 - min(1, max(0, (x - .035) / .055)); l -= .030 * mid * ln; o = .004 + .050 * u + .010 * mid      # l: how far it hangs. o: how far it leans out. mid: 1 over the front teeth, where they stay short and part
                    lock(B, (root, root + A(s * o * .5, -.022, -.10 * l), root + A(s * o, -.020, -.62 * l), root + A(s * o * .92, -.002, -l)), (th * .8, th, th * .85, th * .20), .006, 9)
    whiskers(out, make, -.38)
def handlebar(out): whiskers(out, lambda B: tache(B, 1.12, 1.0, .86, .085), -.20)
def goatee(out): whiskers(out, lambda B: (mane(B, 26, .92, 3), tache(B, .80, .92, .76)), -.50)
def chops(out):                                              # sideburns that forgot to stop
    (f1, _, _), (f2, _, _) = ball(p(0, .010, .020), (.172, .172, .200)), ball(p(0, -.030, -.115), (.166, .150, .108))          # the two halves of skull()
    mid, half = (lambda z: np.interp(z, (-.17, -.10, .00, .07), (-.098, -.088, -.058, -.050))), (lambda z: np.interp(z, (-.17, -.10, .00, .07), (.034, .050, .024, .014)))      # middle and half width of the whiskers at each height
    side = lambda y, z: max(.172 * math.sqrt(max(0, 1 - ((y - .010) / .172) ** 2 - ((z - .020) / .200) ** 2)), .166 * math.sqrt(max(0, 1 - ((y + .030) / .150) ** 2 - ((z + .115) / .108) ** 2)))      # x of the cheek
    def make(B):
        rng = np.random.default_rng(5)
        B.add((lambda x, y, z: np.maximum(np.minimum(f1(x, y, z), f2(x, y, z)) - .016, np.maximum(np.maximum(np.abs(y - mid(z)) - half(z), np.maximum(z - .068, -.165 - z)), .09 - np.abs(x)) * .8), p(-.24, -.24, -.20), p(.24, .06, .10)), .004)
        for s in (1, -1):
            for z in np.linspace(.055, -.150, 8):
                n = 1 if z > .03 else 2 if z > -.05 else 4; big = np.interp(z, (-.15, .055), (1, .45))
                for v in (np.linspace(-.8, .8, n) if n > 1 else (0,)):
                    y = mid(z) + v * half(z) + rng.uniform(-.004, .004); q = p(s * (side(y, z) + .012), y, z); l = .085 * big * rng.uniform(.85, 1.15); o = .034 * big
                    lock(B, (q + A(0, 0, .012), q + A(s * o * .9, -.004 + .010 * v, -.25 * l), q + A(s * o, .004 + .016 * v, -.70 * l), q + A(s * o * .75, .010 + .022 * v, -l)), (.013 + .006 * big, .015 + .007 * big, .015 * big + .004, .005), .0055, 8)
    whiskers(out, make, -.34)


# ---------------------------------------------------------------- hair that shows under any hat
def scalp(a, up, off=0.0):
    """Point on the upper head. a: degrees round it, 0 straight ahead. up: degrees above its middle. off: metres off the skin."""
    a, e = math.radians(a), math.radians(up); d = A(math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)); return p(0, .010, .020) + d * (1 / math.sqrt(float(((d / A(.172, .172, .200)) ** 2).sum())) + off)


def hang(B, rng, a, up, l, flick, th):
    """One lock from the scalp at (a, up), falling l metres. flick: how far the end kicks out. th: thickness."""
    c = scalp(a, up, .004); d = unit((c - p(0, .010, .020)) * A(1, 1, 0)); w = A(-d[1], d[0], 0) * rng.uniform(-.022, .022)
    lock(B, (c, c + d * .034 + A(0, 0, -.12 * l), c + d * .018 + w * .6 + A(0, 0, -.68 * l), c + d * flick + w + A(0, 0, -l)), (th * .8, th, th * .82, th * .20), .0060)


def fringe(out):                                             # bald on top, wild round the sides: tufts over the ears, long at the back
    B = Lump(p(-.34, -.24, -.30), p(.34, .34, .20), .0030); rng = np.random.default_rng(15)
    for row, (up, ln, kick, th) in enumerate(((4, 1.0, .050, .0230), (15, .85, .060, .0225), (25, .62, .056, .0200))):      # height, length, flick, thickness
        for a in np.linspace(72 + 4 * row, 288 - 4 * row, 20 - row):
            over = math.exp(-((min(a, 360 - a) - 88) / 20) ** 2)          # 1 above an ear, 0 behind it
            hang(B, rng, a + rng.uniform(-3, 3), up + over * (24 - .45 * up), (.135 - .075 * over) * ln * rng.uniform(.88, 1.12), kick + .016 * over, th)
    solid(out, "hair", B, "beard", .9)


def shaggy(out):                                             # parted in the middle and never cut. Thin on top, so every hat still fits over it
    B = Lump(p(-.34, -.26, -.34), p(.34, .36, .28), .0032); rng = np.random.default_rng(17); f, lo, hi = ball(p(0, .010, .020), (.178, .178, .206))
    B.add((lambda x, y, z: np.maximum(f(x, y, z), .8 * (.110 + .085 * np.clip(-y / .09, 0, 1) - z)), lo, hi), .004)          # thin layer that hides the scalp between locks
    for s in (1, -1):
        for i, b in enumerate(np.linspace(30, 176, 14)):         # b: where the lock leaves the hat line, degrees round from the front
            back = -.095 + .19 * i / 13; top = p(s * .006, back, .020 + .200 * math.sqrt(max(0, 1 - ((back - .010) / .172) ** 2)) - .002)      # its root on the parting
            m1, m2 = scalp(s * (b - 6 + rng.uniform(-4, 4)), 54, .008), scalp(s * b, 26, .008); lock(B, (top, (4 * m1 - top - m2) / 2, m2), (.012, .0165, .0190), .0028, 10)
        for row, (n, up, ln, th) in enumerate(((10, 27, .82, .0250), (9, 14, 1.0, .0255))):      # locks, height, length, thickness
            for b in np.linspace(52 + 8 * row, 176, n):
                side = np.clip((100 - b) / 40, 0, 1); ear = math.exp(-((b - 88) / 22) ** 2); c = scalp(s * (b + rng.uniform(-4, 4)), up, .006 + .012 * ear)          # side: 1 at the temple. ear: 1 above an ear
                d = unit((c - p(0, .010, .020)) * A(1, 1, 0)); w = A(-d[1], d[0], 0); l = (.235 - .060 * side) * ln * rng.uniform(.80, 1.15); k = rng.uniform(.020, .034) * rng.choice((-1, 1)); o = .040 + .016 * ear          # l: length. k: how wavy. o: how far it stands off
                lock(B, (c, c + d * o + A(0, 0, -.15 * l), c + d * (o - .010) + w * k * 2 + A(0, 0, -.45 * l), c + d * (o - .024) - w * k * 2 + A(0, 0, -.75 * l), c + d * (o + .034) + w * k + A(0, 0, -l)), (th * .8, th, th, th * .85, th * .20), .0040, 13)
    solid(out, "hair", B, "beard", .8)


# ---------------------------------------------------------------- headgear
def souwester(out):
    hz, dome, rim, mid = .149, (.212, .224, .200), (.300, .352, .017), .030          # mid: how far back the dome sits, to leave room for hair
    def move(x, y, z):                                       # brim turns up in front, droops behind and at the sides
        Z = z - hz; fr, back = np.clip(-y - .075, 0, 1), np.clip(y, 0, 1)
        return x, y, Z - .06 * x - 2.2 * fr ** 1.5 + .62 * back + .5 * np.maximum(np.abs(x) - .12, 0) ** 1.4
    at0 = A(0, 0, hz); lo, hi = A(-.36, -.40, -.32), A(.36, .46, .40)
    L = Lump(lo, hi, .0040)
    L.add(warp(ball((0, mid, 0), dome), move, .16, at0), .01); L.keep(lambda x, y, z: -move(x, y, z)[2] - .012, .012)
    L.add(warp(ball((0, .055, 0), rim), move, .2, at0), .030)
    q_ = lambda X, Y: np.sqrt((X / rim[0]) ** 2 + ((Y - .055) / rim[1]) ** 2)
    def edge(x, y, z): X, Y, Z = move(x, y, z); return np.sqrt(((q_(X, Y) - .965) * .31) ** 2 + (Z / 1.1) ** 2) - .0125           # wired edge of the brim
    L.add((edge, lo, hi), .010)
    for a in (0, 60, 120):                                   # welted seams between the six panels
        d = A(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        def welt(x, y, z, d=d):
            X, Y, Z = move(x, y, z); q = np.sqrt((X / dome[0]) ** 2 + ((Y - mid) / dome[1]) ** 2 + (Z / dome[2]) ** 2)
            return np.sqrt((np.abs(q - 1) * .2) ** 2 + (X * d[0] + (Y - mid) * d[1]) ** 2 + np.minimum(Z - .02, 0) ** 2) - .0058
        L.add((welt, A(-.3, -.3, -.3), A(.3, .3, .4)), .007)
    L.add(warp(ball((0, mid, dome[2]), (.022, .022, .012)), move, .16, at0), .006)        # button on top
    L.dent(.0060, .13, 41)
    def rows(v): X, Y, Z = move(*v.T); return np.where(Z < .035, q_(X, Y), 0)
    solid(out, "hat", L, "hat", .9, t=rows)
    M = L.copy(.0070); M.keep(lambda x, y, z: np.abs(move(x, y, z)[2] - .052) - .013, .004); M.d = np.maximum(M.d, -(L.d + .020)); solid(out, "hatband", M, "band", .6)


def beanie(out):
    at0 = p(0, .012, .118); dome = (.192, .200, .225)
    def move(x, y, z):                                       # leans back and to one side as it rises
        X, Y, Z = x - at0[0], y - at0[1], z - at0[2]; k = np.clip(Z, 0, 1); return X - .9 * k ** 2, Y - 1.1 * k ** 2, Z + .16 * Y + .26 * np.minimum(Y, 0) - .012       # higher in front, clear of raised eyebrows
    L = Lump(p(-.28, -.32, .00), p(.36, .38, .46), .0038); L.add(warp(ball((0, 0, 0), dome), move, .16, at0), .01); L.keep(lambda x, y, z: -move(x, y, z)[2] - .004, .01); L.dent(.0045, .10, 9)
    turn = lambda v: np.arctan2(*move(*v.T)[:2]); wool(out, "beanie", L, turn, lambda v: move(*v.T)[2] + .02, 1.0)
    M = Lump(p(-.28, -.32, .02), p(.28, .34, .30), .0036); M.add(warp(ring((0, 0, .018), (0, 0, 1), .189, .022, 1.9), lambda x, y, z: (lambda a, b, c: (a, b * .96, c))(*move(x, y, z)), .16, at0), .01); wool(out, "beaniecuff", M, turn, PLAIN, 1.0)
    top = at0 + A(.9 * .215 ** 2 + .004, 1.1 * .215 ** 2 + .004, .236); R = Lump(top - .10, top + .10, .0032); g = np.random.default_rng(2); R.add(ball(top, .050), .01)
    for _ in range(80): d = unit(g.normal(size=3)); R.add(ball(top + d * .048, g.uniform(.012, .017)), .006)
    solid(out, "pom", R, "pom")


def goggles(out):                                            # bathing cap, pulled down behind to meet the hair, with flying goggles pushed up on the forehead
    K = skull(.0036); P = K.copy(.030); P.keep(lambda x, y, z: .122 - .12 * y - .15 * np.maximum(y, 0) + .30 * np.maximum(-y, 0) - z + 0 * x, .008); solid(out, "cap", P, "cap", .8)
    n = lambda s: unit((s * .30, -1, 1.05)); c = {s: front(K.copy(.033), s * .066, .216) for s in (1, -1)}          # way each glass faces, and its middle
    S = K.copy(.037); line = lambda y: .210 - .34 * (y + .07); S.keep(lambda x, y, z: np.maximum(np.abs(z - line(y)) - .017, -.045 - y) + 0 * x, .004); solid(out, "strap", S, "strapband")
    F, G = Lump(p(-.20, -.26, .06), p(.20, .06, .34), .0028), Lump(p(-.20, -.26, .06), p(.20, .06, .34), .0026)
    for s in (1, -1):
        F.add(cone(c[s] - n(s) * .012, c[s] + n(s) * .010, .056), .010).cut(cone(c[s] + n(s) * .040, c[s] + n(s) * .075, .046), .003)          # cup, hollowed for the glass
        F.add(ring(c[s] + n(s) * .030, n(s), .053, .0125, 1.25), .006); side = unit(np.cross(n(s), (0, 0, 1))) * -s; F.add(box(c[s] + side * .066 + n(s) * .012, (.020, .017, .010), .006, frame((0, .5, .5), n(s))), .008)
        G.add(ball(c[s] + n(s) * .026, (.046, .046, .022), frame((0, .5, .5), n(s))), .001)
    F.add(cone(c[1] + n(1) * .020 - A(.050, 0, 0), c[-1] + n(-1) * .020 + A(.050, 0, 0), .0105), .012); solid(out, "goggles", F, "goggle", .8)
    solid(out, "glass", G, "glass", t=lambda v: np.where(v[:, 0] > 0, (v - c[1]) @ unit((.8, -.35, .75)), (v - c[-1]) @ unit((.8, -.35, .75))) / .046)


def captain(out):
    base = lambda x, y: .156 - .20 * y - .08 * np.minimum(y, 0) + .06 * x                 # lower edge of the cap: higher in front, clear of raised eyebrows, with a jaunty lean
    move = lambda x, y, z: (x, y - .010, z - base(x, y)); at0 = A(0, .010, .152); oval = lambda q: np.sqrt((q[0] / .160) ** 2 + (q[1] / .168) ** 2)
    def band(grow, low, high):                               # upright oval between two heights
        def g(x, y, z): q = move(x, y, z); return np.maximum((oval(q) - 1) * .164 - grow, np.maximum(low - q[2], q[2] - high))
        return g, A(-.20, -.20, .06), A(.20, .22, .28)
    lo, hi = p(-.28, -.28, .06), p(.28, .30, .36); B, C = Lump(lo, hi, .0034), Lump(lo, hi, .0036)
    B.add(band(0, 0, .072), .001); solid(out, "capband", B, "navy", 1.0)
    C.add(warp(ball((0, -.004, .104), (.214, .226, .040)), move, .08, at0), .01).add(band(-.004, .060, .100), .030)          # flat top on a short neck
    C.add(warp(ring((0, -.004, .102), (0, 0, 1), .200, .012), move, .08, at0), .012); C.dent(.0050, .11, 4); C.cut(band(.06, -.1, .058), .003); solid(out, "crown", C, "white", 1.0)
    V = Lump(p(-.24, -.40, .06), p(.24, -.04, .28), .0030)       # shiny peak, joined to the lower edge of the band
    def peak(x, y, z):
        X, Y, Z = move(x, y, z); q = np.sqrt((x / .158) ** 2 + ((y + .125) / .180) ** 2) - 1; return np.maximum(np.maximum(q * .16, y + .085), np.abs(Z - .006 + .16 * np.maximum(-.13 - y, 0) + 1.3 * x * x) - .0085) * .9
    V.add((peak, p(-.20, -.34, .08), p(.20, -.08, .26)), .004); solid(out, "peak", V, "gloss", 1.0)
    M = Lump(p(-.24, -.34, .08), p(.24, .02, .34), .0024); W = B.copy(.003)          # gold cord, and an anchor on the band
    c = [q for q in (front(W, x, base(x, -.13) + .017 + .10 * abs(x)) for x in np.linspace(-.150, .150, 34)) if q is not None]
    for a, b in zip(c, c[1:]): M.add(cone(a, b, .0072), .003)
    for q in (c[0], c[-1]): M.add(ball(q, .0125), .003)
    q = front(W, 0, base(0, -.158) + .046) - A(0, .002, 0); n = unit((0, -1, .05)); up = unit((.07, .05, 1)); r = unit(np.cross(up, n)); k = 1.15          # k: size of the anchor
    M.add(cone(q - up * .026 * k, q + up * .024 * k, .0070), .003).add(ring(q + up * .034 * k, n, .0105, .0050), .003).add(cone(q + up * .012 * k - r * .018 * k, q + up * .012 * k + r * .018 * k, .0056), .003)
    for s in (1, -1):
        a = curve([q - up * .028 * k, q - up * .030 * k + r * s * .028 * k, q + r * s * .036 * k - up * .002], 7)
        for u, v in zip(a, a[1:]): M.add(cone(u, v, .0066), .003)
    solid(out, "badge", M, "gold")


def mackerel(out):
    c0 = p(0, .010, .252); lo, hi = c0 + A(-.40, -.20, -.14), c0 + A(.44, .20, .26); L = Lump(lo, hi, .0036); Fn, Ey = (Lump(lo, hi, .0032) for _ in range(2))
    ax = lambda u: c0 + A(u, .20 * u * u - .02, .55 * u * u - .014)                          # draped over the head like a hat: ends lift
    us = np.linspace(-.30, .27, 26); rad = np.interp(us, [-.30, -.25, -.17, -.05, .08, .20, .27], [.018, .040, .064, .074, .062, .032, .020])
    for a, b, r1, r2 in zip(us, us[1:], rad, rad[1:]): L.add(cone(ax(a), ax(b), r1, r2), .012)
    for s in (1, -1): L.cut(cone(ax(-.315) + A(0, s * .05, -.012), ax(-.245) + A(0, s * .07, -.020), .004), .006)      # mouth
    L.cut(ring(ax(-.165), (1, 0, -.18), .066, .0035), .006)
    belly = lambda v: np.clip((v[:, 2] - np.stack([ax(u) for u in np.clip(v[:, 0] - c0[0], -.3, .27)])[:, 2]) / np.interp(v[:, 0] - c0[0], us, rad) * .5 + .5, 0, 1)
    solid(out, "fish", L, "fish", .9, t=belly, u=lambda v: v[:, 0] - c0[0])
    def fin(a, b, c, th=.005, k=.004):                       # flat triangle with a soft edge
        a, b, c = (A(*q) for q in (a, b, c)); n = unit(np.cross(b - a, c - a))
        def g(x, y, z):
            P = (x, y, z); dist = sum((P[i] - a[i]) * n[i] for i in range(3)); e = -9
            for i_, j_, k_ in ((a, b, c), (b, c, a), (c, a, b)):
                m = unit(np.cross(j_ - i_, n)); m = m if (k_ - i_) @ m < 0 else -m; e = np.maximum(e, sum((P[i] - i_[i]) * m[i] for i in range(3)))
            q = np.maximum(e, 0), np.maximum(np.abs(dist) - th * .3, 0); return np.sqrt(q[0] ** 2 + q[1] ** 2) + np.minimum(np.maximum(e, np.abs(dist) - th * .3), 0) - th * .7
        s_ = np.stack([a, b, c]); Fn.add((g, s_.min(0) - .01, s_.max(0) + .01), k)
    fin(ax(-.08) + A(0, 0, .055), ax(.03) + A(0, 0, .060), ax(.035) + A(.0, 0, .125)); fin(ax(.10) + A(0, 0, .040), ax(.17) + A(0, 0, .030), ax(.18) + A(.01, 0, .070))
    t = ax(.255); fin(t, t + A(.030, .008, -.006), t + A(.115, .016, .135)); fin(t, t + A(.028, .006, .020), t + A(.140, .010, -.030))
    for s in (1, -1): fin(ax(-.13) + A(0, s * .060, -.010), ax(-.10) + A(0, s * .066, -.028), ax(-.02) + A(0, s * .110, -.030))
    solid(out, "fins", Fn, "rib")
    e = [ax(-.232) + A(0, s * .036, .012) for s in (1, -1)]
    for q in e: Ey.add(ball(q, .0200), .001)
    solid(out, "fisheye", Ey, "eye", t=lambda v: np.degrees(np.arccos(np.clip(np.where(v[:, 1] > e[1][1] + .036, v[:, 1] - e[0][1], e[1][1] - v[:, 1]) / .0200, -1, 1))) * .62)


def duck(out):                                               # a bath duck, riding along
    c = p(0, .010, .268); D = Lump(c + A(-.17, -.20, -.09), c + A(.17, .22, .24), .0034)
    D.add(ball(c, (.112, .135, .070)), .01).add(ball(c + A(0, -.060, .110), .068), .022).add(cone(c + A(0, .100, .010), c + A(0, .165, .062), .042, .012), .04)
    for s in (1, -1): D.add(ball(c + A(s * .104, .020, .016), (.022, .070, .036)), .012)
    solid(out, "duck", D, "duck", 1.0)
    B = Lump(c + A(-.08, -.24, .04), c + A(.08, -.08, .16), .0024)
    for dz, s in ((.012, 1), (-.010, .82)): B.add(ball(c + A(0, -.138, .102 + dz), (.036 * s, .040 * s, .0125)), .004)
    solid(out, "beak", B, "beak", .6); e = [c + A(s * .040, -.108, .134) for s in (1, -1)]; E = Lump(c + A(-.08, -.15, .09), c + A(.08, -.06, .18), .0018)
    for q in e: E.add(ball(q, .0165), .001)
    solid(out, "duckeye", E, "eye", t=lambda v: np.degrees(np.arccos(np.clip(np.max([(v - q) @ unit((np.sign(q[0]) * .45, -1, .1)) for q in e], axis=0) / .0165, -1, 1))) * .8)


def ice(out):                                                # freezing spray: shown and hidden by the game
    L = Lump(p(-.20, -.32, -.24), p(.20, -.06, .20), .0028); g = np.random.default_rng(8); K = skull(.004)
    for x, z in [(x, .120) for x in np.linspace(-.12, .12, 9)] + [(x, -.060) for x in np.linspace(-.05, .05, 4)]:
        q = front(K, x, z); q = p(x, -.250, z) if z < 0 else q + A(0, -.016, 0); l = g.uniform(.035, .075); L.add(cone(q, q + A(0, -.004, -l), .010, .0015), .010)
    solid(out, "ice", L, "ice")


MOUTHS = dict(grin=grin, beam=beam, buck=buck, grump=grump, whistle=whistle, blep=blep)
EYESETS = dict(wonky=wonky, worried=worried, wide=wide, sleepy=sleepy, fierce=fierce)
NOSES = dict(bulb=bulb, droop=droop, button=button, hook=hook, spud=spud)
BEARDS = dict(beard=beard, walrus=walrus, handlebar=handlebar, goatee=goatee, chops=chops)
HAIRS = dict(fringe=fringe, shaggy=shaggy)
HATS = dict(souwester=souwester, beanie=beanie, goggles=goggles, captain=captain, mackerel=mackerel, duck=duck)
SLOTS = dict(eyes=EYESETS, nose=NOSES, mouth=MOUTHS, beard=BEARDS, hair=HAIRS, hat=HATS)


def weights(piece, part, v):
    """Bones that move each vertex: {bone: share}. piece: slot_item. part: name inside it."""
    n = len(v); one = np.ones(n, np.float32); x, y, z = v.T
    for bone in ("eye", "lidU", "brow"):
        if part[:-2] == bone: return {part: one}
    ease = lambda q: (lambda t: t * t * (3 - 2 * t))(np.clip(q, 0, 1))
    if piece.startswith("hair") or piece == "hat_souwester":
        loose = ease((.050 - z) / .14) * ease((y + .10) / .10) if piece.startswith("hair") else ease((.105 - z) / .10) * ease((y - .02) / .12)          # 1 where it hangs free at the back
        return {"mane": loose, "skull": 1 - loose}
    if piece.startswith(("nose", "hat", "eyes", "state")): return {"skull": one}
    jaw = ease((-.118 - z) / .055) * ease((.060 - y) / .09)
    if part in ("teeth", "gold"): jaw = dict(mouth_grump=1, mouth_buck=0, mouth_whistle=0).get(piece, z < -.130) * one          # each tooth moves in one piece: lower ones with the jaw, upper ones not at all
    corner = {s: .8 * np.exp(-(((x - BONES["lip" + s][0][0]) / .042) ** 2 + ((z + .092) / .040) ** 2)) * (y < -.05) * (part not in ("teeth", "gold")) for s in (".L", ".R")}
    loose = ease((-.170 - z) / (.10 if piece.startswith("beard") else .13)) * jaw if piece.startswith("beard") or (piece, part) == ("mouth_blep", "tongue") else 0 * one; jaw = jaw - loose          # loose: the part of a beard that hangs below the chin, and a tongue that lies on it
    left = 1 - jaw - loose; out = {"whiskers": loose, "jaw": jaw, "lip.L": corner[".L"] * left, "lip.R": corner[".R"] * left}; out["skull"] = one - sum(out.values())
    return out
