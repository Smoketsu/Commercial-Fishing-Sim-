"""The three bodies, their skeletons and the four outfits, each written once and measured onto every body.

Outfits are placed with the fisherman's measurements. Body.z() and Body.x() carry a height or a sideways place over to the
same spot on another body, so pockets, straps and folds land where they should while stitches and buttons keep their size."""
from sculpt import *

MARKS = ("ground", "boot", "crotch", "waist", "belt", "button", "shoulder", "neck", "top")        # heights every body shares, feet to neck


class Body:
    """One body. marks: heights for MARKS. wide: width against the fisherman's. legs: hip, knee and trouser end of the left leg with
    their thicknesses. boot: boots() measurements. arm: shoulder, elbow and wrist of the left arm. fat: sleeve thickness.
    hand: size and finger thickness. neck: bottom, top, thickness. face: middle of the head and the stretch of the shared head parts.
    swing: degrees the hanging part of a beard is lifted off the chest, and long hair off the shoulders, with the head level. Below 0 there is room to spare."""
    def __init__(s, name, marks, wide, legs, boot, arm, fat, hand, neck, face, swing, trunk):
        s.name, s.marks, s.wide, s.legs, s.boot, s.fat, s.hand, s.face, s.swing, s.shape = name, marks, wide, legs, boot, fat, hand, face, swing, trunk
        s.arm = [A(*q) for q in arm]; s.neck = neck
    def z(s, h): return np.interp(h, HERO_MARKS, s.marks)
    def x(s, w): return w * s.wide
    def back(s, z): return np.interp(z, s.marks, HERO_MARKS)       # a height on this body as the fisherman's
    def trunk(s): return s.shape()
    def trousers(s, L, grow=0.0, stop=None):
        """Add trouser legs to L. grow: metres fuller. stop: share of the leg covered, for shorts."""
        (a, b, c), (ra, rb, rc) = s.legs
        for m in (1, -1):
            u, v, w = (A(q[0] * m, *q[1:]) for q in (a, b, c)); L.add(cone(u, v, ra + grow, rb + grow), .05)
            if stop: continue
            L.add(cone(v, w, rb + grow, rc + grow), .04).add(ring(w + A(0, 0, .010), (m * .1, -.05, 1), rc * .76, rc * .28, .9), .03)
            L.cut(ball((w[0], w[1], w[2] - rc * .72), (rc * .80, rc * .80, rc * .5)), .01)
        if s.wide < .8 and not stop: L.cut(ball((0, 0, c[2] - .06), (.013, .3, b[2] - c[2] + .14)), .025)          # thin legs would grow together and tear on a step
        return L


HERO_MARKS = (0, .34, .50, .735, .845, 1.04, 1.10, 1.205, 1.30)


def barrel():
    L = Lump((-.42, -.40, .28), (.42, .36, 1.34), .0048)
    L.add(ball((0, -.04, .735), (.310, .290, .265)), .1).add(ball((0, .005, 1.0), (.245, .195, .215)), .13)
    for s in (1, -1): L.add(ball((s * .20, .005, 1.085), .098), .09)
    return L.add(cone((0, 0, 1.12), (0, -.01, 1.25), .10, .085), .06)


def pole():
    L = Lump((-.36, -.34, .24), (.36, .30, 1.62), .0045)
    L.add(ball((0, 0, 1.00), (.160, .135, .14)), .06).add(ball((0, -.045, 1.10), (.135, .125, .125)), .08).add(ball((0, .012, 1.30), (.172, .122, .160)), .10)
    for s in (1, -1): L.add(ball((s * .150, .005, 1.385), .070), .06)
    return L.add(cone((0, .005, 1.42), (0, -.012, 1.56), .062, .054), .05)


def block():
    L = Lump((-.42, -.38, .06), (.42, .34, .98), .0044)
    L.add(ball((0, -.015, .520), (.275, .240, .190)), .1).add(ball((0, .005, .660), (.245, .195, .150)), .10)
    for s in (1, -1): L.add(ball((s * .200, .005, .700), .090), .07)
    return L.add(cone((0, .005, .74), (0, -.01, .84), .110, .100), .05)


BODIES = {b.name: b for b in (
    Body("Fisherman", HERO_MARKS, 1.0, (((.125, 0, .56), (.140, 0, .455), (.158, 0, .345)), (.155, .148, .136)), dict(x0=.165, top=.34),
         ((.225, 0, 1.10), (.388, .012, .905), (.545, -.030, .725)), 1.0, (1.32, .0232), ((0, .002, 1.15), (0, -.020, 1.30), .085), ((0, -.03, 1.385), (1, 1, 1)), (30, -8), barrel),
    Body("Beanpole", (0, .30, .82, 1.02, 1.075, 1.258, 1.375, 1.455, 1.60), .66, (((.092, 0, .93), (.082, -.030, .58), (.132, .006, .30)), (.100, .086, .097)), dict(x0=.124, top=.33, size=.96, slim=.80, turn=26),
         ((.165, .005, 1.375), (.330, .022, 1.130), (.485, -.030, .900)), .70, (1.32, .0218), ((0, .004, 1.42), (0, -.018, 1.650), .054), ((0, -.050, 1.780), (.80, .88, 1.08)), (-3, -50), pole),
    Body("Nugget", (0, .20, .335, .52, .585, .672, .700, .790, .88), .98, (((.128, 0, .40), (.146, 0, .305), (.158, 0, .215)), (.150, .140, .128)), dict(x0=.160, top=.225, size=.98),
         ((.200, .005, .695), (.345, .014, .540), (.482, -.030, .400)), .92, (1.32, .0232), ((0, .004, .74), (0, -.020, .88), .100), ((0, -.035, .960), (1.17, 1.05, .94)), (36, -4), block))}


def skeleton(b, fingers):
    """Every bone of body b as name -> (start, end, parent). fingers: the joints glove() recorded."""
    (hip, _, _), _ = b.legs; S, E, W = b.arm; k = b.boot["x0"]; H = A(*b.face[0]); n = A(*b.neck[1]) - A(0, 0, .02); top = b.z(.56)
    out = dict(hips=(A(0, 0, top + .03), A(0, 0, b.z(.80)), None), spine=(A(0, 0, b.z(.80)), A(0, 0, b.z(.96)), "hips"), chest=(A(0, 0, b.z(.96)), A(0, 0, b.z(1.18)), "spine"), head=(n, n + A(0, 0, .2), "chest"))
    ankle = min(.12, b.boot["top"] * .5); knee = (top + ankle) / 2 + .01; turn = math.radians(b.boot.get("turn", 24))
    for m, t in ((1, ".L"), (-1, ".R")):
        f = lambda q: A(q[0] * m, *q[1:]); a = A(m * hip[0], 0, top); c = A(m * k, .01, ankle); u = (a + c) / 2; u[2] = knee; u[1] -= .02
        out.update({"thigh" + t: (a, u, "hips"), "shin" + t: (u, c, "thigh" + t), "foot" + t: (c, c + A(m * math.sin(turn), -math.cos(turn), -.2) * .15, "shin" + t),
                    "arm" + t: (f(S), f(E), "chest"), "forearm" + t: (f(E), f(W), "arm" + t), "hand" + t: (f(W), f(W + unit(W - E) * .1), "forearm" + t)})
    out.update(fingers); return out


# ---------------------------------------------------------------- pieces outfits share
def jumper(b, out, collar=True, low=.79, kind="knit"):
    """Sweater body, cut off at height low where something covers it, and a fat rolled collar."""
    L = b.trunk(); hi = b.z(1.225); L.keep(lambda x, y, z: np.maximum(z - hi, b.z(low) - z) + 0 * x + 0 * y, .02); wool(out, "sweater", L)
    if not collar: return
    r = b.neck[2]; c = A(*b.neck[0]) * A(1, 0, 0) + A(0, -.010, b.z(1.205)); N = Lump(c + A(-.21, -.21, -.10), c + A(.21, .21, .16), .0036)
    N.add(ring(c, (0, -.12, 1), r + .007, .036), .01).add(ring(c + A(0, .002, .038), (0, -.16, 1), r - .001, .030), .006); wool(out, "collar", N, t=PLAIN, s=0)


def reach(b, out, bones, kind="knit", **more):
    """Both sleeves, cuffs and gloves. more: passed on to sleeve()."""
    for m, t in ((1, ".L"), (-1, ".R")):
        s, e, w = (q * A(m, 1, 1) for q in b.arm); way = unit(w - e); sleeve(out, t, s, e, w, b.fat, .43, **more) if kind == "knit" else sleeve(out, t, s, e, w, b.fat, .43, kind, **more)
        glove(out, t, w, way, unit(np.cross(way, (0, 1, 0)) * -m), b.fat, *b.hand, bones)


def folds(b, B, rows, back=False):
    """Press mirrored creases into cloth B. rows: (points, depth, softness) with the fisherman's measurements. back: on the back."""
    for pts, r, k in rows:
        for s in (1, -1): crease(B, [(s * b.x(x), b.z(z)) for x, z in pts], r, k, back=back)


LEGS = (([(.02, .545), (.10, .575), (.20, .625)], .012, .035), ([(.02, .515), (.11, .515), (.23, .56)], .010, .030), ([(.06, .455), (.15, .430), (.25, .465)], .010, .030), ([(.05, .400), (.15, .375), (.24, .405)], .009, .025))


SEAT = (([(.03, .635), (.10, .600), (.21, .640)], .013, .034), ([(.02, .570), (.10, .560), (.20, .590)], .010, .030), ([(.07, .480), (.15, .455), (.25, .485)], .011, .028), ([(.06, .425), (.15, .400), (.24, .430)], .010, .025),
        ([(.06, .80), (.12, .745), (.22, .725)], .009, .034))   # the same behind: under the seat, behind the knees and below the waist


def rear(b, out, L, up):
    """Work the back of trousers L: two patch pockets, and the line of a sewn seam down the middle, which it returns. up: height the seam starts at."""
    w = max(b.wide, .72); lines = [drape(L, [(0, up), (0, b.z(.70)), (0, b.z(.57))], 50, True)]; pz, px = b.z(.715), .108 * b.wide + .010; h, q = .046 * w, .050 * w          # pz, px: middle of a pocket. h, q: half its height and width
    K = L.copy(.0075); K.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(np.abs(x) - px) - q, np.maximum(z - pz - h, pz - h + .30 * np.abs(np.abs(x) - px) - z)), -y), .010); solid(out, "rearpockets", K, "oil2")
    e = q - .010; thread(out, "rearpockets", [drape(K, [(s * px + a, pz + c), (s * px + d, pz + g)], 18, True) for s in (1, -1) for a, c, d, g in ((-e, h - .012, e, h - .012), (-e, h - .012, -e, .014 - h + .30 * e), (e, h - .012, e, .014 - h + .30 * e), (-e, .014 - h + .30 * e, 0, .012 - h), (e, .014 - h + .30 * e, 0, .012 - h))]); return lines


def slacks(b, out, top=.845, dye="oil", key="bib"):
    """Baggy oilskin trousers up to height top."""
    B = b.trousers(b.trunk().copy(.015)); folds(b, B, LEGS); folds(b, B, SEAT, True); hi = b.z(top)
    if top > .7: thread(out, key, [drape(B, [(0, hi - .02), (0, b.z(.66)), (0, b.z(.57))], 50, True)])          # seam behind; a long coat hides it
    B.keep(lambda x, y, z: z - hi + 0 * x + 0 * y, .01); solid(out, key, B, dye, 1.0)


def buttons(L, spots, r, up=(0, .2, 1)):
    """Round buttons with a raised rim. spots: (x, z) places on the front of L. r: radius."""
    M = Lump((-.22, -.42, min(z for _, z in spots) - .06), (.22, -.02, max(z for _, z in spots) + .06), .0022)
    for x, z in spots:
        a = front(L, x, z); n = unit((0, -1, .15))
        M.add(ball(a, (r, r, r * .45), frame(up, n)), .003).add(ring(a + n * r * .33, n, r * .78, r * .17), .003).cut(ball(a + n * r * .6, (r * .45, r * .45, r * .26), frame(up, n)), .003)
    return M


# ---------------------------------------------------------------- outfits
def oilskins(b, out, bones):
    """Bib and braces over a striped sweater, with boots."""
    jumper(b, out); reach(b, out, bones); boots(out, **b.boot); skin = b.trunk(); B = b.trousers(skin.copy(.018)); whole = B.copy(); w = b.wide
    folds(b, B, LEGS + (([(.105, 1.02), (.13, .95), (.20, .885)], .010, .030), ([(.245, .75), (.22, .70), (.15, .665)], .009, .035)))
    folds(b, B, SEAT, True); lo, hi, high = b.z(.845), b.z(1.095), b.z(.95)          # high: top edge at the back
    top = lambda x, y, z: z - (lo + (hi - lo) / (1 + np.exp((np.abs(x) - .165 * w) / .012)) / (1 + np.exp((y + .02) / .02)) + (high - lo) / (1 + np.exp(-(y - .1 * w) / .02)) / (1 + np.exp((np.abs(x) - .11 * w) / .015)))
    hem = B.copy(.0055); hem.keep(lambda x, y, z: np.abs(top(x, y, z) + .013) - .014, .006); B.keep(top, .014); solid(out, "bib", B, "oil", 1.0); solid(out, "hem", hem, "oil2")
    thread(out, "bib", [drape(whole, [(0, b.z(.84)), (0, b.z(.76)), (0, b.z(.66)), (0, b.z(.56))], 60), *rear(b, out, whole, high - .03)])
    c, h, pw = b.z(.945), max(.040, (b.z(1.0) - b.z(.888)) / 2), .088 * max(w, .76)          # chest pocket: middle, half height, half width
    P = whole.copy(.012); P.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(x) - pw, np.maximum(c - h - z + .35 * np.abs(x) ** 1.5, z - c - h)), y), .010); solid(out, "pocket", P, "oil")
    u = pw - .013; thread(out, "pocket", [drape(P, [(-u, c + h * .7), (-u, c - h + .022)], 20), drape(P, [(-u, c - h + .020), (0, c - h + .008), (u, c - h + .020)], 40), drape(P, [(u, c + h * .7), (u, c - h + .022)], 20)])
    F = whole.copy(.0165); F.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(x) - pw - .008, np.maximum(z - c - h - .012, c + h * .5 + .22 * np.abs(x) - z)), y), .010); solid(out, "flap", F, "oil2"); thread(out, "flap", [drape(F, [(-u, c + h), (u, c + h)], 40)])
    knee, side = b.legs[0][1], .056 * max(w, .8); K = whole.copy(.0075); kz = knee[2] + .02 if b.name != "Nugget" else knee[2]
    K.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(np.abs(x) - knee[0] - .018 + .10 * (z - kz)) - side, np.abs(z - kz - .12 * (np.abs(x) - knee[0])) - side * .9), y), .012); solid(out, "patches", K, "patch")
    q = side - .012; c4 = [(-q, -q * .9), (q, -q * .9), (q, q * .9), (-q, q * .9), (-q, -q * .9)]
    thread(out, "patches", [drape(K, [(s * (knee[0] + .018 + i[0]), kz + i[1] + .12 * i[0]), (s * (knee[0] + .018 + j[0]), kz + j[1] + .12 * j[0])], 16) for s in (1, -1) for i, j in zip(c4, c4[1:])])
    bx, bz, half = .127 * w, b.z(1.04), .030 * max(w, .8); S = skin.copy(.027); over = b.z(1.06)      # braces, rounded where they button
    S.keep(lambda x, y, z: np.maximum(np.abs(np.abs(x) - bx - .10 * np.clip(z - over, 0, 1)) - half, bz - .035 + 9 * np.maximum(np.abs(np.abs(x) - bx) - .012, 0) ** 1.6 - z), .010)
    r = b.neck[2] + .020; S.keep(lambda x, y, z: -(np.sqrt(x * x + (y + .01) ** 2) - r), .01); solid(out, "straps", S, "strap")
    thread(out, "straps", [drape(S, [(s * (bx + e), bz - .005), (s * (bx + e), bz + .03), (s * (bx + .006 + e), b.z(1.13))], 30) for s in (1, -1) for e in (-half + .009, half - .009)])
    solid(out, "buttons", buttons(S, [(s * bx, bz) for s in (1, -1)], .026 * max(w, .85)), "metal")


def lifevest(b, out, bones):
    """Foam life vest over a striped sweater, oilskin trousers and flippers."""
    jumper(b, out, low=.74); reach(b, out, bones); slacks(b, out); skin = b.trunk(); w = b.wide; lo, hi, arm = b.z(.70), b.z(1.165), b.arm[0]
    V_ = skin.copy(.050); smooth(V_, 2.0); V_.keep(lambda x, y, z: np.maximum(np.maximum(z - hi, lo - z), .020 - np.where(y < 0, np.abs(x), 1)), .030)
    for s in (1, -1): V_.cut(ball((s * (arm[0] + .085), .005, arm[2] + .005), (.100, .125, .125 * max(.9, b.fat))), .025)
    n = b.neck[2] + .018; V_.cut(cone((0, -.01, b.z(1.10)), (0, -.02, b.z(1.30)), n, n + .032), .030); V0 = V_.copy(); step = (hi - lo) / 3.1
    for z in (lo + step, lo + 2.05 * step): V_.d = np.maximum(V_.d, -(np.sqrt(V0.d ** 2 + (V0.ax[2] - z) ** 2) - .0095)); smooth(V_, .7)      # channels between the blocks
    solid(out, "vest", V_, "vest", 1.0)
    for i, z in enumerate((lo + step * .72, lo + step * 1.75)):      # black straps with a buckle each
        W = V0.copy(.007); W.keep(lambda x, y, zz, z=z: np.abs(zz - z) - .015 + 0 * x + 0 * y, .004); W.d = np.maximum(W.d, -(V0.d + .004)); solid(out, f"vestband{i}", W, "vestband")
        a = front(W, .026, z); K = Lump(A(-.06, a[1] - .05, z - .06), A(.06, a[1] + .06, z + .06), .0021); c = A(0, a[1] - .006, z); f = frame((0, 0, 1), (0, -1, 0))
        K.add(box(A(0, a[1] + .012, z), (.030, .018, .004), .003, frame((0, 0, 1), (0, -1, 0))[[0, 2, 1]]), .002)                                # webbing across the gap
        K.add(box(c, (.037, .024, .011), .006, f), .002).cut(box(c + A(0, -.012, 0), (.022, .012, .007), .003, f), .002).add(box(c + A(0, -.004, 0), (.005, .016, .008), .003, f), .002); solid(out, f"buckle{i}", K, "metal")
    flippers(b, out)


def flippers(b, out):
    x0 = b.boot["x0"]; hi = b.boot["top"]
    for s, t in ((1, ".L"), (-1, ".R")):
        F, R, S = (Lump((min(-.05, s * .52), -.62, -.02), (max(.05, s * .52), .18, hi + .06), .0042) for _ in range(3))
        a = math.radians(30) * s; d = A(math.sin(a), -math.cos(a), 0); e = A(-d[1], d[0], 0); o = A(s * x0, .01, 0); at = lambda u, z, w=0: o + d * u + e * w + A(0, 0, z)
        slim = b.boot.get("slim", 1); F.add(cone(at(-.010, .075), at(.110, .060), .078, .070), .03).add(cone(at(0, .10), at(0, hi - .045), .082 * max(slim, .9), .084 * slim), .03)
        u = lambda x, y: (x - o[0]) * d[0] + (y - o[1]) * d[1]; w = lambda x, y: (x - o[0]) * e[0] + (y - o[1]) * e[1]
        def blade(x, y, z):                                  # tips curl up
            U, W = u(x, y), w(x, y); half = .066 + .30 * np.clip(U, 0, .4); tip = .430 - .040 * np.cos(np.clip(np.abs(W) / np.maximum(half, .01), 0, 1) * 2 * math.pi) - 2.2 * np.maximum(np.abs(W) - .10, 0)
            return np.maximum(np.maximum(np.abs(W) - half, np.maximum(U - tip, .02 - U)) * .8, np.abs(z - .020 - .55 * np.clip(U - .20, 0, 1) ** 2) - .0140)
        F.add((blade, np.minimum(at(0, 0), at(.45, 0)) - A(.2, .2, .02), np.maximum(at(0, 0), at(.45, 0)) + A(.2, .2, .12)), .016)
        for k in (-1, -.36, .36, 1):
            pts = [at(q, .020 + .55 * max(q - .20, 0) ** 2 + .013, k * (.050 + .27 * q)) for q in np.linspace(.12, .385 - .080 * abs(k), 9)]          # the outer ribs stop short, as the blade does
            for i, (a_, b_) in enumerate(zip(pts, pts[1:])): R.add(cone(a_, b_, .0125 - .0006 * i, .0125 - .0006 * (i + 1)), .004)
        S.add(ring(at(0, hi - .045), (0, 0, 1), .084 * slim, .012, 1.4), .004); F.keep(lambda x, y, z: .004 - z + 0 * x + 0 * y, .006)
        solid(out, "flippers" + t, F, "flipper", 1.1); solid(out, "ribs" + t, R, "rib", .8); solid(out, "ankle" + t, S, "rib", .8)


def raincoat(b, out, bones):
    """Long slicker with a storm flap, done up with big buttons."""
    reach(b, out, bones, "coat", grow=.018); boots(out, **b.boot); slacks(b, out, .56); jumper(b, out, low=1.10); w = b.wide; (hip, _, _), (rh, _, _) = b.legs
    end = b.z(.43); C = b.trunk().copy(.030); C.add(cone((0, -.005, b.z(.66)), (0, -.005, end - .05), .235 * w + .01, .275 * w + .03), .08)
    for s in (1, -1): C.add(cone((s * hip[0], 0, b.z(.60)), (s * (hip[0] + .02), 0, end), rh + .045, rh + .050), .06)
    whole = C.copy()
    folds(b, C, (([(.10, .62), (.13, .54), (.14, .44)], .012, .035), ([(.20, .64), (.24, .55), (.25, .45)], .011, .035), ([(.24, .80), (.20, .74), (.12, .71)], .009, .032), ([(.10, 1.06), (.15, .98), (.22, .93)], .009, .030)))
    folds(b, C, (([(.07, .90), (.09, .70), (.10, .45)], .013, .040), ([(.17, .84), (.20, .64), (.21, .45)], .012, .036), ([(.03, .80), (.12, .775), (.22, .80)], .010, .030)), True)
    n = b.neck[2] + .014; hi = b.z(1.185)
    def shut(L):                                             # hollow skirt, open neck
        L.keep(lambda x, y, z: np.maximum(z - hi, end - z) + 0 * x + 0 * y, .012); L.cut(cone((0, -.01, b.z(1.13)), (0, -.02, b.z(1.30)), n, n + .02), .012); return L
    shut(C); C.cut(cone((0, 0, end - .10), (0, 0, end + .03), .20 * w + .03), .02); solid(out, "coat", C, "coat", 1.0)
    H = shut(whole.copy(.006)); H.keep(lambda x, y, z: np.abs(z - end - .020) - .013 + 0 * x + 0 * y, .005); H.d = np.maximum(H.d, -(whole.d + .006)); solid(out, "coathem", H, "coat2", .5)
    P = shut(whole.copy(.010)); P.keep(lambda x, y, z: np.maximum(np.abs(x) - .036, y), .006); solid(out, "placket", P, "coat2", .5)      # storm flap down the front
    thread(out, "placket", [drape(P, [(s * .028, b.z(1.10)), (s * .028, b.z(.80)), (s * .028, b.z(.47))], 90) for s in (1, -1)])
    solid(out, "buttons", buttons(P, [(0, z) for z in np.linspace(b.z(1.09), b.z(.52), 5)], .021), "button")
    Y_ = shut(whole.copy(.013)); low = b.z(.985); Y_.keep(lambda x, y, z: np.maximum(.012 - y, low + .30 * np.maximum(np.abs(x) - .02, 0) ** 1.4 - z), .009); solid(out, "yoke", Y_, "coat2", .8)          # rain cape across the shoulders
    thread(out, "yoke", [drape(Y_, [(s * .004, low + .016), (s * .09 * w, low + .018), (s * .19 * w, low + .034)], 40, True) for s in (1, -1)])
    K = whole.copy(.017); X, Y, Z = K.ax; r = np.sqrt(X * X + (Y + .012) ** 2); wide = .080 * max(w, .8)          # collar lying on the shoulders, open in front. wide: how far it reaches
    K.d = np.maximum(np.maximum(np.maximum(K.d, -(whole.d + .004)), np.maximum(n - .006 - r, r - n - wide)), np.maximum(np.where(Y < 0, .010 + .45 * np.maximum(r - n, 0) - np.abs(X), -1) * .9, Z - hi - .016)); K.d = np.maximum(K.d, b.z(1.02) - Z); solid(out, "coatcollar", K, "coat2", 1.0)
    zp = b.z(.70); Q = whole.copy(.012); px = .165 * w + .012; Q.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(np.abs(x) - px) - .056, np.abs(z - zp + .10 * (np.abs(x) - px)) - .022), y), .009); solid(out, "coatflaps", Q, "coat2", .6)      # hip pockets


def holiday(b, out, bones):
    """Aloha shirt and shorts, worn sensibly over striped long johns."""
    reach(b, out, bones); jumper(b, out, collar=False, low=1.0); boots(out, **b.boot, cuff=.014); w = b.wide; (hip, knee, _), (rh, rk, _) = b.legs; J = Lump((-.42, -.36, b.legs[0][2][2] - .06), (.42, .34, b.z(.80)), .0044)
    for m in (1, -1):                                        # long johns, loose in the boots
        u, v, e = (A(q[0] * m, *q[1:]) for q in b.legs[0]); J.add(cone(u, v, rh * .62, rk * .70), .04).add(cone(v, A(m * b.boot["x0"], .010, e[2] - .02), rk * .70, .078 * b.boot.get("slim", 1)), .03)
    hi = b.z(.70); J.keep(lambda x, y, z: z - hi + 0 * x + 0 * y, .02); wool(out, "johns", J, lambda v: np.arctan2(np.abs(v[:, 0]) - .14 * w, v[:, 1]))
    T = b.trousers(b.trunk().copy(.006), .022, stop=1); end = max(knee[2] - .045, b.boot["top"] + .045) if b.name != "Beanpole" else knee[2] + .06
    if b.name == "Beanpole":
        for m in (1, -1): T.add(cone((m * hip[0], 0, hip[2]), (m * knee[0] * 1.1, -.02, end), rh + .02, rk + .045), .04)
    else:
        for m in (1, -1): T.add(cone((m * knee[0], knee[1], knee[2]), (m * knee[0], knee[1], end - .02), rk + .020), .03)
    T.cut(ball((0, 0, end - .02), (.030 * w + .006, .5, hip[2] - rh * .55 - end + .02)), .02)      # two legs, not a skirt
    folds(b, T, LEGS[:2]); folds(b, T, SEAT[:2], True); up = b.z(.74); T.keep(lambda x, y, z: np.maximum(z - up, end - z) + 0 * x + 0 * y, .010)
    for m in (1, -1): T.cut(ball((m * (knee[0] + .012), knee[1], end - .01), (rk * .70 + .020, rk * .70 + .020, .05)), .006)
    solid(out, "shorts", T, "shorts", 1.0)
    S = b.trunk().copy(.030); foot = b.z(.63); S.add(cone((0, -.02, b.z(.74)), (0, -.015, foot), max(.29 * w, hip[0] + rh + .026), max(.30 * w + .012, hip[0] + rh + .038)), .06)          # always wider than the shorts
    for m in (1, -1): s, e, _ = (q * A(m, 1, 1) for q in b.arm); d = unit(e - s); S.add(cone(s * A(.6, 1, .98), s + d * .02, .112 * b.fat + .012), .03)
    whole = S.copy(); folds(b, S, (([(.24, .82), (.20, .76), (.12, .73)], .010, .032), ([(.05, .70), (.14, .68), (.24, .72)], .010, .030), ([(.10, 1.05), (.16, .98), (.22, .94)], .009, .030)))
    folds(b, S, (([(.045, 1.02), (.050, .85), (.055, .64)], .011, .028), ([(.02, 1.045), (.10, 1.040), (.20, 1.060)], .008, .012), ([(.12, .76), (.20, .79), (.27, .86)], .010, .032)), True)      # box pleat below a yoke seam
    n = b.neck[2] + .016; hi = b.z(1.19); cz = b.z(1.03)
    def tee(L):                                              # deep open neck
        L.keep(lambda x, y, z: np.maximum(np.maximum(z - hi, foot + .02 * np.cos(x * 9) - z), np.where(y < 0, (z - cz) * .55 * max(w, .72) - np.abs(x), -1)), .010); L.cut(cone((0, -.01, b.z(1.13)), (0, -.02, b.z(1.30)), n, n + .02), .010); return L
    tee(S); S.cut(cone((0, 0, foot - .10), (0, 0, foot + .02), .23 * w), .02); solid(out, "shirt", S, "shirt", 1.0)
    size = .046 * max(w, .85); blooms = scatter(*out["shirt"][:2], size * 2.15, 4); dye = lambda key, own=None: out[key][3].update(print_on(out[key][0], own or blooms, size)); dye("shirt")          # size: half a flower. blooms: where they are. own: a piece cut from other cloth
    P = tee(whole.copy(.007)); P.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(x) - .020, y), z - cz), .005); solid(out, "placket", P, "shirt", .5); dye("placket"); solid(out, "buttons", buttons(P, [(0, z) for z in np.linspace(cz - .035, foot + .06, 4)], .012), "button")
    F = whole.copy(.012); X, Y, Z = F.ax; r = np.sqrt(X * X + (Y + .01) ** 2); wing = np.where(Y < 0, np.abs(np.abs(X) - .055 * max(w, .8) - (Z - cz) * .42 * max(w, .72)) - .034 * max(w, .85), r - n - .050)            # collar points lying on the chest
    F.d = np.maximum(np.maximum(np.maximum(F.d, -(whole.d + .004)), np.maximum(wing, np.where(Y < 0, cz + .030 - Z, -1))), np.maximum(n - r, np.maximum(Z - hi - .012, b.z(1.0) - Z))); solid(out, "collar", F, "shirt", 1.0); dye("collar", scatter(*out["collar"][:2], size * 2.15, 9))
    for m, t in ((1, ".L"), (-1, ".R")): s, e, wr = (q * A(m, 1, 1) for q in b.arm); T_ = {}; sleeve(T_, t, s, e, wr, b.fat, 0, "shirt", .020, np.linalg.norm(e - s) * .72); out["short" + t] = T_["sleeve" + t]; dye("short" + t, scatter(*T_["sleeve" + t][:2], size * 2.15, 5 + m))


OUTFITS = dict(oilskins=oilskins, lifevest=lifevest, raincoat=raincoat, holiday=holiday)
# Colours of each outfit on each body, as changes to DYES in paint.py.
DYES = {
    ("Fisherman", "oilskins"): {}, ("Beanpole", "oilskins"): dict(oil="ec5f1c", oil2="cf4a12", patch="2c5a8c", strap="3a4250", stripe="2b5a96", glove="2f9a5a", boot="5b4636", bootband="d9c9a4", period=.120),
    ("Nugget", "oilskins"): dict(oil="1f8a92", oil2="17707a", patch="e0a32c", strap="6a3b26", knit="f0bf2c", stripe="27345a", glove="e0452a", boot="e8b21a", bootband="f4ead0", period=.090),
    ("Fisherman", "lifevest"): dict(oil="2c4f7c", stripe="b8322a", glove="e8b21a", flipper="f0a51c", rib="b8720c", metal="c9ccd0"), ("Beanpole", "lifevest"): dict(vest="f2c01e", oil="7a3f7c", stripe="2f8f5c", glove="d8364a", flipper="e0452a", rib="98261a", period=.120, metal="c9ccd0"),
    ("Nugget", "lifevest"): dict(oil="1f8a92", knit="f0bf2c", stripe="27345a", glove="e0452a", metal="c9ccd0", period=.090),
    ("Fisherman", "raincoat"): dict(coat="c93a2c", coat2="9c2620", oil="34495a", glove="e8b21a"), ("Beanpole", "raincoat"): dict(coat="f0bc1c", coat2="cc9210", oil="2f4a66", glove="2f9a5a", boot="c8322a", bootband="f4ead0"),
    ("Nugget", "raincoat"): dict(coat="3f9a58", coat2="2a7440", oil="5a4634", glove="f0a51c", boot="2c3440", bootband="d8dce0", knit="f0bf2c"),
    ("Fisherman", "holiday"): dict(period=.085, shorts="d9bf8a", stripe="b8322a"), ("Beanpole", "holiday"): dict(shirt="1f7f9a", print1="ffd9a8", print2="e0452a", print3="0f4f66", shorts="e88a5c", stripe="2b5a96", glove="e8b21a", boot="5b4636", period=.120),
    ("Nugget", "holiday"): dict(shirt="f0a51c", print1="d8364a", print2="fff1dc", print3="2f8f5c", shorts="3a5a8c", stripe="7a3f7c", glove="1f8f8c", boot="3c4450", bootband="d8dce0", period=.080)}


def neck(b, out):
    L = Lump(A(-.14, -.16, b.neck[0][2] - .12), A(.14, .14, b.neck[1][2] + .14), .003); L.add(cone(*b.neck[:2], b.neck[2]), .01)
    if b.wide < .8: L.add(ball((0, b.neck[1][1] - b.neck[2] + .002, b.neck[1][2] - .040), (.016, .016, .020)), .012)
    solid(out, "neck", L, "skin", t=3.0)


ease = lambda q: (lambda t: t * t * (3 - 2 * t))(np.clip(q, 0, 1))


def weights(b, bones, piece, part, v):
    """Bones that move each vertex: {bone: share}. piece: slot_item. part: name inside it."""
    side = part[-2:] if part[-2:] in (".L", ".R") else None; name = part[:-2] if side else part; n = len(v); one = np.ones(n, np.float32); x, y, z = v.T
    if name == "neck": h = ease((z - bones["head"][0][2] + .10) / .12); return {"chest": 1 - h, "head": h}
    if name in ("glove", "cuff", "grips"):                   # nearest finger bones, softly
        keys = [k for k in bones if k.endswith(side) and k[:-2].rstrip("123") in ("hand", "index", "middle", "ring", "pinky", "thumb")]; d = []
        for k in keys:
            p0, p1 = bones[k][:2]; ab = p1 - p0; t = np.clip((v - p0) @ ab / (ab @ ab), 0, 1); q = np.linalg.norm(v - p0 - t[:, None] * ab, axis=1); d.append(np.maximum(q - (.034 if k.startswith("hand") else 0), .001))
        w = np.maximum(np.array(d), .004) ** -5.0; w /= w.sum(0); w[w < .04] = 0; w /= w.sum(0); W = bones["hand" + side][0]; f = ease(.5 - ((v - W) @ unit(bones["hand" + side][1] - W)) / .05)
        return {**{k: q * (1 - f) for k, q in zip(keys, w)}, "forearm" + side: f}
    if side and name in ("sweater", "sleeve", "short"):
        S, E, W = (bones[k + side][0] for k in ("arm", "forearm", "hand")); d1, d2 = unit(E - S), unit(W - E); pit = unit(A(-np.sign(S[0]), 0, 0) - d1 * (d1 @ A(-np.sign(S[0]), 0, 0)))          # pit: out of the arm's underside, towards the ribs
        a = ease(((v - S) @ d1 + .10 - .9 * np.maximum((v - S) @ pit + .02, 0)) / .13); f = ease(((v - E) @ unit(d1 + d2) + .05) / .10); return {"chest": 1 - a, "arm" + side: a * (1 - f), "forearm" + side: a * f}
    if side:                                                 # boots and flippers; the toe follows the foot however high it stands, the shaft above it stays with the shin
        a = bones["foot" + side][0]; d = (bones["foot" + side][1] - a) * A(1, 1, 0); f = np.maximum(ease((a[2] + .035 - z) / .07), ease(((v - a) @ unit(d) - .055 - .080 * np.clip((z - .13) / .07, 0, 1)) / .06)); return {"shin" + side: 1 - f, "foot" + side: f}
    zc, zs = bones["chest"][0][2], bones["spine"][0][2]; tall = (b.z(1.1) - b.z(.5)) / .6
    c = ease((z - zc) / (.14 * tall) + .5); s = ease((z - zs) / (.14 * tall) + .5); narrow = .06 - .04 * ease((bones["shin.L"][0][2] + .10 - z) / .10); left = ease(x / narrow + .5)          # narrow: width of the strip both legs share, less below the knees
    hz = bones["thigh.L"][0][2]; kz = bones["shin.L"][0][2]; long = hz - kz; coat = name in ("coat", "coathem", "placket", "buttons", "coatflaps", "yoke", "coatcollar") and piece == "outfit_raincoat"
    if name == "shorts" or piece == "outfit_lifevest" and name in ("bib", "sweater"): s = ease((z - zs) / (.14 * tall) + (.6 if name == "bib" else .7))          # the belly folds with the shirt or the vest over it, or it comes through when they crouch
    if name == "johns": left = ease(x / .024 + .5)          # legs of their own from the crotch down
    if coat: left = ease(x / .26 + .5)                       # a skirt hangs between the legs in one piece
    leg = ease((hz + .02 - z) / (long * .8) + .35) * ease((np.abs(x) + .10) / .12 if name not in ("shirt",) else np.zeros(n))
    if name == "johns": leg = ease((hz + .06 - z) / .05)
    if coat: leg = ease((hz + .02 - z) / (long * .8) + .35) * .92 * (1 - .75 * ease((y + .07) / .17))     # its seat hangs from the hips, or the thighs would push it through the deck
    k = .60 * ease((kz - z) / (long * .9) + .8) * ease(y / .16 + .5) if coat else ease((kz - z) / (long * .7) + .5)          # a coat's back hem follows the shins a little, or it goes through the deck when they crouch
    if name in ("shorts", "johns") and b.wide > .8: k = ease((hz + .02 - z) / (long * .8))          # stubby thighs fold right up in a crouch, so shorts gather down on the boots they hang over
    if name == "patches" and hz < .5: k = 0 * one            # on Nugget they ride up with the thigh, under the fold of the belly
    if name in ("shorts", "johns") and b.wide > .8:          # seat: share that hangs from the hips instead, a third in front and most of it behind, or the leg holes gape when the shins tilt. Long johns do the same down to the hem, then keep to the boots
        seat = 1 - .65 * (1 - .65 * ease((y + .12) / .20)); leg = leg * (1 - seat * (1 if name == "shorts" else ease((z - kz + .08) / .08)))
    out = {"chest": c, "spine": s * (1 - c), "hips": (1 - s) * (1 - leg)}
    for t, q in ((".L", left), (".R", 1 - left)): out["thigh" + t] = (1 - s) * leg * q * (1 - k); out["shin" + t] = (1 - s) * leg * q * k
    return out
