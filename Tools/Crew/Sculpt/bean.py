"""The beanpole: all neck, nose and knees. Same tools as hero.py. python bean.py [part-group ...]"""
from hero import *

C = A(0, -.050, 1.715)                                       # middle of the head
q_ = lambda x, y, z: C + A(x, y, z)
LEGS = [(A(s * .092, 0, .93), A(s * .080, -.035, .56), A(s * .118, .005, .30)) for s in (1, -1)]    # hip, knee, boot top: a little knock-kneed


def body():
    L = Lump((-.36, -.34, .24), (.36, .30, 1.62), .0045)
    L.add(ball((0, 0, 1.00), (.160, .135, .14)), .06).add(ball((0, -.045, 1.10), (.135, .125, .125)), .08)      # small round belly
    L.add(ball((0, .012, 1.30), (.172, .122, .160)), .10)
    for s in (1, -1): L.add(ball((s * .150, .005, 1.385), .070), .06)
    return L.add(cone((0, .005, 1.42), (0, -.012, 1.56), .062, .054), .05)


def clothes(out):
    L = body(); skin = L.copy()
    L.keep(lambda x, y, z: np.maximum(z - 1.47, 1.02 - z) + 0 * x + 0 * y, .02); v, f = smooth(L, .8).mesh()
    out["sweater"] = (v, f, "knit", knit(v, v[:, 2].copy(), np.arctan2(v[:, 0], v[:, 1])))
    N = Lump((-.12, -.14, 1.40), (.12, .10, 1.62), .003); N.add(cone((0, .004, 1.42), (0, -.018, 1.585), .056, .050), .01)
    N.add(ball((0, -.066, 1.545), (.016, .016, .020)), .012); v, f = N.mesh(); out["neck"] = (v, f, "skin", dict(t=np.full(len(v), 3.0)))
    B = skin.copy(.015)
    for a, b, c in LEGS: B.add(cone(a, b, .100, .078), .04).add(cone(b, c, .078, .086), .03).add(ring(c + A(0, 0, .012), (0, -.05, 1), .070, .022, 1.0), .02)
    for s in (1, -1): B.cut(ball((s * .118, .005, .262), (.080, .080, .035)), .01)
    whole = B.copy()
    for s in (1, -1):
        crease(B, [(s * .015, .885), (s * .07, .90), (s * .14, .93)], .010, .025); crease(B, [(s * .02, .86), (s * .08, .855), (s * .15, .875)], .009, .022)
        crease(B, [(s * .03, .60), (s * .08, .585), (s * .13, .605)], .009, .022); crease(B, [(s * .03, .53), (s * .09, .515), (s * .14, .535)], .009, .022)
        crease(B, [(s * .06, .38), (s * .12, .365), (s * .17, .385)], .008, .020); crease(B, [(s * .09, 1.22), (s * .11, 1.16), (s * .14, 1.11)], .008, .022)
    top = lambda x, y, z: z - (1.075 + .215 / (1 + np.exp((np.abs(x) - .112) / .010)) / (1 + np.exp((y + .02) / .02)) + .07 / (1 + np.exp(-(y - .07) / .02)) / (1 + np.exp((np.abs(x) - .08) / .012)))
    hem = B.copy(.005); hem.keep(lambda x, y, z: np.abs(top(x, y, z) + .012) - .013, .006); B.keep(top, .012)
    v, f = smooth(B, 1.0).mesh(); out["bib"] = (v, f, "oil", {}); v, f = hem.mesh(); out["hem"] = (v, f, "oil2", {})
    P = whole.copy(.011); P.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(x) - .064, np.maximum(1.125 - z + .4 * np.abs(x) ** 1.5, z - 1.215)), y), .009)
    v, f = P.mesh(); out["pocket"] = (v, f, "oil2", {})
    out["pocket~thread"] = (*stitches([drape(P, [(-.054, 1.205), (-.056, 1.16), (-.053, 1.142)], 16), drape(P, [(-.050, 1.143), (0, 1.128), (.050, 1.143)], 30), drape(P, [(.054, 1.205), (.056, 1.16), (.053, 1.142)], 16)]), "thread", {})
    K = whole.copy(.007)                                     # one blue knee patch
    K.keep(lambda x, y, z: np.maximum(np.maximum(np.abs(x - .084 + .15 * (z - .56)) - .046, np.abs(z - .565 - .15 * (x - .084)) - .048), y), .010)
    v, f = K.mesh(); out["patches"] = (v, f, "patch", {}); c = [(-.036, -.037), (.036, -.037), (.036, .037), (-.036, .037), (-.036, -.037)]
    out["patches~thread"] = (*stitches([drape(K, [(.084 + a[0], .565 + a[1]), (.084 + b[0], .565 + b[1])], 14) for a, b in zip(c, c[1:])]), "thread", {})
    out["bib~thread"] = (*stitches([drape(whole, [(0, 1.06), (0, .98), (0, .90)], 40)]), "thread", {})
    S = skin.copy(.023)
    S.keep(lambda x, y, z: np.maximum(np.abs(np.abs(x) - .085 - .12 * np.clip(z - 1.27, 0, 1)) - .024, 1.225 + 9 * np.maximum(np.abs(np.abs(x) - .085) - .010, 0) ** 1.6 - z), .009)
    S.keep(lambda x, y, z: -(np.sqrt(x * x + (y + .0) ** 2) - .082), .01); v, f = S.mesh(); out["straps"] = (v, f, "strap", {})
    out["straps~thread"] = (*stitches([drape(S, [(s * (.085 + e), 1.255), (s * (.086 + e), 1.29), (s * (.092 + e), 1.34)], 24) for s in (1, -1) for e in (-.016, .016)]), "thread", {})
    M = Lump((-.15, -.30, 1.18), (.15, -.02, 1.32), .002)
    for s in (1, -1):
        a = front(S, s * .086, 1.258); n = unit((0, -1, .1)); M.add(ball(a, (.022, .022, .010), frame((0, .2, 1), n)), .003).add(ring(a + n * .007, n, .017, .004), .003).cut(ball(a + n * .013, (.010, .010, .006), frame((0, .2, 1), n)), .003)
    v, f = M.mesh(); out["buttons"] = (v, f, "metal", {})


def scarf(out):
    L = Lump((-.24, -.30, 1.36), (.24, .20, 1.64), .0036)    # two loose loops
    L.add(ring((0, -.008, 1.452), (.10, -.16, 1), .092, .037, 1.05), .01).add(ring((0, -.016, 1.512), (-.14, -.10, 1), .080, .034, 1.05), .010)
    L.add(ball((.050, -.120, 1.462), (.040, .034, .042)), .010); L.dent(.004, .07, 5)
    v, f = smooth(L, 1.0).mesh(); out["scarf"] = (v, f, "knit", knit(v, np.full(len(v), 10.02), np.arctan2(v[:, 0], v[:, 1]) + (v[:, 2] - 1.45) * 0))
    T = Lump((-.10, -.36, 1.02), (.22, -.06, 1.50), .0032)
    for x, y, z1, lean, w in ((.030, -.158, 1.155, -.020, .034), (.078, -.150, 1.085, .035, .036)):
        c = curve([(.050, -.128, 1.462), (x, y - .020, 1.40), (x + lean * .5, y - .030, 1.28), (x + lean, y - .012, z1)], 12)
        for a, b in zip(c, c[1:]): f_ = unit(b - a); T.add(box((a + b) / 2, (w, np.linalg.norm(b - a) / 2 + .010, .011), .0095, frame(f_, (.25 if x > .05 else -.1, -1, .1))), .006)
        for k in np.linspace(-.8, .8, 5): T.add(cone(c[-1] + A(k * w, 0, 0), c[-1] + A(k * w * 1.25, -.004, -.040), .0068, .0050), .003)      # fringe
    v, f = smooth(T, .6).mesh(); out["scarftail"] = (v, f, "knit", knit(v, v[:, 2].copy(), (v[:, 0]) * 22))


def limbs(out):
    arms(out, (("L", (A(.165, .005, 1.375), A(.400, -.010, 1.215), A(.505, -.100, 1.455)), (.18, -.06, 1), (-.20, -1, .05), (-1, 0, 0), "wave"),
               ("R", (A(-.165, .005, 1.375), A(-.350, .040, 1.130), A(-.395, -.085, .900)), (-.10, -.22, -1), (.85, -.35, .05), (.2, -1, 0), "rest")), .70, 1.36, .0225, .40)


def feet(out): boots(out, .118, .33, 1.02, .80, 30)


def head(out):
    p = q_; L = Lump(p(-.27, -.32, -.36), p(.27, .24, .28), .0030)
    L.add(ball(p(0, .012, .055), (.128, .145, .165)), .02).add(ball(p(0, -.028, -.090), (.106, .112, .125)), .08).add(ball(p(0, -.085, -.200), (.060, .050, .048)), .05)        # long head, long chin
    for s in (1, -1):
        L.add(ball(p(s * .078, -.108, -.040), (.042, .036, .046)), .03)                  # high cheekbones
        ear = frame((s * .55, .25, 1), (s * .55, -1, .1))[[0, 2, 1]]
        L.add(ball(p(s * .165, .022, .000), (.052, .020, .066), ear), .016).cut(ball(p(s * .172, .000, .002), (.032, .016, .044), ear), .010)                                 # jug ears
        L.cut(cone(p(s * .058, -.150, -.062), p(s * .080, -.118, -.150), .0055, .004), .018)
        for dz in (.026, .008, -.010): L.cut(cone(p(s * .100, -.104, .062 + dz * .5), p(s * .122, -.064, .062 + dz * 1.8), .0036, .0014), .012)
    m, lo, hi = ball(p(.006, -.150, -.142), (.060, .070, .056)); L.cut((lambda x, y, z: np.maximum(m(x, y, z), z - (C[2] - .118 + 3.0 * (x - C[0]) ** 2)), lo, hi), .010)
    lip = [p(.006 + x, -.146 + 4.0 * x * x, -.196 + 8.5 * x * x) for x in np.linspace(-.050, .050, 9)]
    for a, b in zip(lip, lip[1:]): L.add(cone(a, b, .0115), .010)
    E1, E2, r1, r2 = p(.048, -.124, .078), p(-.047, -.126, .070), .052, .046
    lids(L, E1, r1, .84, -.74, .0095, .16), lids(L, E2, r2, .74, -.70, .0095, -.16)      # worried slope
    v, f = smooth(L, 1.0).mesh()
    red = np.minimum(np.linalg.norm(v - p(.085, -.125, -.040), axis=1), np.linalg.norm(v - p(-.085, -.125, -.040), axis=1)) / .050
    for s in (1, -1): red = np.minimum(red, np.linalg.norm(v - p(s * .178, .02, .01), axis=1) / .080)
    out["skin"] = (v, f, "skin", dict(t=np.minimum(red, np.min([np.linalg.norm(v - k, axis=1) for k in lip], axis=0) / .018 + .3)))
    N = Lump(p(-.08, -.38, -.13), p(.08, -.08, .10), .0024)  # long drooping nose
    N.add(cone(p(0, -.140, .052), p(.004, -.215, .000), .024, .031), .012).add(cone(p(.004, -.215, .000), p(.006, -.262, -.052), .031, .041), .020)
    for s in (1, -1): N.add(ball(p(.005 + s * .032, -.224, -.050), (.021, .026, .019)), .014)
    v, f = smooth(N, 1.0).mesh(); out["nose"] = (v, f, "nose", {})
    eye(out, E1, r1, (-.22, -1, -.06), "eye1"), eye(out, E2, r2, (.16, -1, .05), "eye2")
    I = Lump(p(-.10, -.18, -.24), p(.10, .0, -.07), .003); I.add(ball(p(.006, -.098, -.146), (.072, .034, .062)), .001); v, f = I.mesh(); out["mouthin"] = (v, f, "mouth", {})
    T = Lump(p(-.08, -.24, -.24), p(.08, -.06, -.07), .0020)
    for x, w, hh, z, tl in ((-.017, .015, .026, -.128, .06), (.017, .016, .022, -.124, -.05)): T.add(box(p(x + .006, -.158, z), (w, .0095, hh), .006, frame((tl, .12, 1), (0, -1, 0))[[0, 2, 1]]), .001)
    v, f = T.mesh(); out["teeth"] = (v, f, "teeth", {})
    G = Lump(p(-.07, -.20, -.23), p(.07, -.05, -.12), .0024); G.add(ball(p(.008, -.118, -.178), (.036, .034, .017)), .01); v, f = G.mesh(); out["tongue"] = (v, f, "tongue", {})


def hair(out):
    p = q_; rng = np.random.default_rng(3); B = Lump(p(-.20, -.32, -.34), p(.20, .24, .16), .0028)
    for s in (1, -1):                                        # walrus moustache hanging past the chin, joined to nothing below
        for dy, dz, th, end in ((0, 0, .0265, 1.0), (-.006, .016, .0205, 1.10), (.004, -.018, .0215, .84), (-.013, -.002, .0185, .66)):
            lock(B, (p(s * .006, -.206 + dy, -.082 + dz), p(s * .052, -.232 + dy, -.088 + dz), p(s * .098 * end, -.192 + dy, -.116 + dz), p(s * .108 * end, -.165 + dy, -.200 + dz * .6), p(s * .098 * end, -.162 + dy, -.290 + dz)), (th * .75, th, th, th * .75, th * .25), .008, 13)
        for i in range(7):                                   # sideburns
            u = i / 6; c = p(s * (.122 + .004 * u), -.055 + .012 * (i % 2), .045 - .115 * u); lock(B, (c, c + A(s * .014, -.010, -.022), c + A(s * .010, -.016, -.055)), (.014, .017, .004), .006, 6)
    for i, a in enumerate(np.linspace(118, 242, 13)):        # hair under the back of the hat
        t = math.radians(a); d = A(math.sin(t), -math.cos(t), 0); c = p(0, .012, .040) + d * A(.118, .132, 0); l = rng.uniform(.12, .17)
        lock(B, (c, c + d * .018 + A(0, 0, -.4 * l), c + d * .010 + A(rng.uniform(-.02, .02), 0, -.8 * l), c + d * .034 + A(rng.uniform(-.02, .02), 0, -l)), (.018, .022, .018, .004), .006)
    v, f = smooth(B, .9).mesh(); out["beard"] = (v, f, "beard", {})
    W = Lump(p(-.15, -.26, .08), p(.15, -.06, .24), .0024)
    for s, zz in ((1, .162), (-1, .150)):                    # brows tilted up in the middle
        for u in np.linspace(0, 1, 5):
            c = p(s * (.016 + .062 * u), -.176 + .036 * u, zz - .026 * u); lock(W, (c, c + A(s * .016, -.010, .009), c + A(s * .036, .004 + .006 * u, -.006)), (.0115, .0140, .0042), .006, 6)
    v, f = smooth(W, .9).mesh(); out["brows"] = (v, f, "brow", {})


def beanie(out):
    p = q_; at0 = p(0, .012, .125)
    def move(x, y, z):                                       # leans back and to one side as it rises
        X, Y, Z = x - at0[0], y - at0[1], z - at0[2]; k = np.clip(Z, 0, 1); return X - .9 * k ** 2, Y - 1.1 * k ** 2, Z - .16 * Y
    dome = (.148, .163, .235)
    L = Lump(p(-.24, -.28, .02), p(.30, .32, .46), .0038); L.add(warp(ball((0, 0, 0), dome), move, .14, at0), .01); L.keep(lambda x, y, z: -move(x, y, z)[2] - .004, .01)
    L.dent(.0045, .10, 9); v, f = smooth(L, 1.0).mesh(); X, Y, Z = move(*v.T); out["beanie"] = (v, f, "knit", knit(v, Z + .02, np.arctan2(X, Y)))
    M = Lump(p(-.24, -.28, .04), p(.24, .30, .30), .0036); M.add(warp(ring((0, 0, .018), (0, 0, 1), .146, .021, 1.9), lambda x, y, z: (lambda a, b, c: (a, b * .91, c))(*move(x, y, z)), .14, at0), .01)
    v, f = smooth(M, 1.0).mesh(); X, Y, Z = move(*v.T); out["beaniecuff"] = (v, f, "knit", knit(v, np.full(len(v), 10.02), np.arctan2(X, Y)))
    top = at0 + A(.9 * .225 ** 2 + .004, 1.1 * .225 ** 2 + .004, .245); R = Lump(top - .10, top + .10, .0032); g = np.random.default_rng(2); R.add(ball(top, .046), .01)
    for _ in range(70): d = unit(g.normal(size=3)); R.add(ball(top + d * .044, g.uniform(.011, .016)), .006)
    v, f = R.mesh(); out["pom"] = (v, f, "pom", {})


GROUPS = dict(clothes=clothes, scarf=scarf, limbs=limbs, feet=feet, head=head, hair=hair, beanie=beanie)
if __name__ == "__main__": save("bean", GROUPS, sys.argv[1:])
