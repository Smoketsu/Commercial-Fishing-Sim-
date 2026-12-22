"""The nugget: short, square and delighted. Same tools as hero.py. python nug.py [part-group ...]"""
from hero import *

C = A(0, -.035, .960)                                        # middle of the head
q_ = lambda x, y, z: C + A(x, y, z)


def body():
    L = Lump((-.42, -.38, .06), (.42, .34, .98), .0044)
    L.add(ball((0, -.015, .520), (.275, .240, .190)), .1).add(ball((0, .005, .660), (.245, .195, .150)), .10)
    for s in (1, -1): L.add(ball((s * .200, .005, .700), .090), .07)
    return L.add(cone((0, .005, .74), (0, -.01, .84), .110, .100), .05)


def clothes(out):
    L = body(); skin = L.copy(); L.keep(lambda x, y, z: np.maximum(z - .800, .56 - z) + 0 * x + 0 * y, .02); v, f = smooth(L, .8).mesh()
    out["sweater"] = (v, f, "knit", knit(v, v[:, 2].copy(), np.arctan2(v[:, 0], v[:, 1])))
    N = Lump((-.2, -.2, .70), (.2, .2, .92), .0034); N.add(ring((0, -.008, .790), (0, -.10, 1), .112, .036, 1.0), .01); v, f = smooth(N, .8).mesh(); out["collar"] = (v, f, "knit", knit(v, np.full(len(v), 10.02), np.arctan2(v[:, 0], v[:, 1])))
    B = skin.copy(.015)                                      # baggy oilskin trousers
    for s in (1, -1):
        B.add(cone((s * .130, 0, .40), (s * .158, 0, .215), .150, .128), .05).add(ring((s * .160, 0, .205), (0, -.05, 1), .100, .036, .9), .03).add(ring((s * .150, 0, .285), (-s * .14, .1, 1), .116, .026, .9), .035)
        B.cut(ball((s * .160, 0, .120), (.108, .108, .055)), .01)
    B.cut(cone((0, -.4, .175), (0, .4, .175), .028, .028), .06)
    for s in (1, -1):
        crease(B, [(s * .02, .375), (s * .11, .39), (s * .21, .435)], .011, .032); crease(B, [(s * .02, .345), (s * .12, .335), (s * .24, .365)], .010, .028); crease(B, [(s * .06, .275), (s * .15, .255), (s * .25, .285)], .010, .026)
    B.keep(lambda x, y, z: z - .60 + 0 * x + 0 * y, .01); v, f = smooth(B, 1.0).mesh(); out["bib"] = (v, f, "oil", {})
    # Life vest: fat foam blocks with a gap down the front and round the arms.
    V_ = skin.copy(.050); smooth(V_, 2.0)
    V_.keep(lambda x, y, z: np.maximum(np.maximum(z - .765, .470 - z), .020 - np.where(y < 0, np.abs(x), 1)), .030)
    for s in (1, -1): V_.cut(ball((s * .285, .005, .700), (.100, .125, .125)), .025)
    V_.cut(cone((0, -.01, .70), (0, -.02, .95), .118, .150), .030)
    ys = lambda x, z, back: (front(V0, x, z, back))
    V0 = V_.copy()
    for z in (.570, .672):                                   # stitched channels between the blocks
        f_ = lambda x, y, zz, z=z, V0=V0: np.sqrt(V0.d ** 2 + (zz - z) ** 2) - .0075
        V_.d = np.maximum(V_.d, -(np.sqrt(V0.d ** 2 + (V0.ax[2] - z) ** 2) - .0095)); smooth(V_, .7)
    v, f = smooth(V_, 1.0).mesh(); out["vest"] = (v, f, "vest", {})
    for i, z in enumerate((.545, .648)):                     # black straps with a buckle each
        W = V0.copy(.006); W.keep(lambda x, y, zz, z=z: np.abs(zz - z) - .015 + 0 * x + 0 * y, .004); W.d = np.maximum(W.d, -(V0.d + .004))
        n = np.zeros(1); v, f = W.mesh(); out[f"vestband{i}"] = (v, f, "vestband", {})
        a = front(W, .026, z); K = Lump(a + A(-.08, -.05, -.06), a + A(.06, .06, .06), .0021); c = A(0, a[1] - .006, z)
        K.add(box(c, (.037, .024, .011), .006, frame((0, 0, 1), (0, -1, 0))), .002).cut(box(c + A(0, -.012, 0), (.022, .012, .007), .003, frame((0, 0, 1), (0, -1, 0))), .002).add(box(c + A(0, -.004, 0), (.005, .016, .008), .003, frame((0, 0, 1), (0, -1, 0))), .002)
        v, f = K.mesh(); out[f"buckle{i}"] = (v, f, "metal", {})


def limbs(out):
    arms(out, (("L", (A(.200, .005, .690), A(.390, -.010, .600), A(.505, -.110, .790)), (.55, -.10, 1), (-.10, -1, .30), (-1, 0, .3), "wave"),
               ("R", (A(-.200, .005, .690), A(-.390, -.010, .590), A(-.510, -.115, .760)), (-.62, -.10, 1), (.10, -1, .30), (1, 0, .3), "wave")), .92, 1.36, .0255, .39)


def flippers(out):
    F, R, S = (Lump((-.48, -.62, -.02), (.48, .18, .26), .0042) for _ in range(3))
    for s in (1, -1):
        a = math.radians(30) * s; d = A(math.sin(a), -math.cos(a), 0); e = A(d[1], -d[0], 0) * -1; o = A(s * .160, .01, 0); at = lambda u, z, w=0: o + d * u + e * w + A(0, 0, z)
        F.add(cone(at(-.010, .075), at(.110, .060), .078, .070), .03).add(cone(at(0, .10), at(0, .165), .082, .080), .03)                      # foot pocket
        u = lambda x, y: (x - o[0]) * d[0] + (y - o[1]) * d[1]; w = lambda x, y: (x - o[0]) * e[0] + (y - o[1]) * e[1]
        lift = lambda x, y: .020 + .55 * np.clip(u(x, y) - .20, 0, 1) ** 2                                                                       # tips curl up
        def blade(x, y, z):
            U, W = u(x, y), w(x, y); half = .066 + .30 * np.clip(U, 0, .4); tip = .430 - .040 * np.cos(np.clip(np.abs(W) / np.maximum(half, .01), 0, 1) * 2 * math.pi) - 2.2 * np.maximum(np.abs(W) - .10, 0)
            return np.maximum(np.maximum(np.abs(W) - half, np.maximum(U - tip, .02 - U)) * .8, np.abs(z - lift(x, y)) - .011)
        box_ = (A(*np.minimum(at(0, 0), at(.45, 0))) - A(.2, .2, .02), A(*np.maximum(at(0, 0), at(.45, 0))) + A(.2, .2, .12)); F.add((blade, *box_), .016)
        for k in (-1, -.36, .36, 1):
            pts = [at(t, .020 + .55 * max(t - .20, 0) ** 2 + .011, k * (.058 + .30 * t)) for t in np.linspace(.12, .385, 9)]
            for i, (a_, b_) in enumerate(zip(pts, pts[1:])): R.add(cone(a_, b_, .0105 - .0008 * i, .0105 - .0008 * (i + 1)), .003)
        S.add(ring(at(0, .165), (0, 0, 1), .080, .012, 1.4), .004)
    F.keep(lambda x, y, z: .004 - z + 0 * x + 0 * y, .006)
    for k, L, c in (("flippers", F, "flipper"), ("ribs", R, "rib"), ("ankle", S, "rib")): v, f = smooth(L, .8).mesh(); out[k] = (v, f, c, {})


def head(out):
    p = q_; L = Lump(p(-.33, -.32, -.27), p(.33, .28, .28), .0032)
    L.add(ball(p(0, .010, .045), (.205, .185, .185)), .02).add(ball(p(0, -.020, -.085), (.212, .175, .120)), .09)
    for s in (1, -1):
        L.add(ball(p(s * .130, -.128, -.035), (.066, .056, .054)), .035); L.add(ball(p(s * .222, .010, .000), (.030, .046, .058)), .02).cut(ball(p(s * .246, -.006, .003), (.015, .027, .037)), .012)
        q = [p(s * .070, -.200, -.030), p(s * .150, -.162, -.062), p(s * .172, -.118, -.115)]
        for a, b in zip(q, q[1:]): L.cut(cone(a, b, .006, .005), .016)
    L.add(ball(p(0, -.135, -.180), (.070, .050, .038)), .04)
    m, lo, hi = ball(p(0, -.175, -.092), (.134, .095, .082)); L.cut((lambda x, y, z: np.maximum(m(x, y, z), z - (C[2] - .070 + 2.6 * (x - C[0]) ** 2)), lo, hi), .010)     # enormous grin
    lip = [p(x, -.170 + 1.7 * x * x, -.174 + 5.0 * x * x) for x in np.linspace(-.108, .108, 11)]
    for a, b in zip(lip, lip[1:]): L.add(cone(a, b, .0135), .010)
    E1, E2, r1, r2 = p(.066, -.146, .070), p(-.066, -.146, .066), .066, .060
    lids(L, E1, r1, .86, -.80, .010, -.10), lids(L, E2, r2, .82, -.80, .010, .10)
    v, f = smooth(L, 1.0).mesh(); red = np.minimum(np.linalg.norm(v - p(.140, -.16, -.035), axis=1), np.linalg.norm(v - p(-.140, -.16, -.035), axis=1)) / .062
    out["skin"] = (v, f, "skin", dict(t=np.minimum(red, np.min([np.linalg.norm(v - k, axis=1) for k in lip], axis=0) / .020 + .1)))
    N = Lump(p(-.11, -.30, -.09), p(.11, -.1, .07), .0024); N.add(ball(p(0, -.212, -.014), (.050, .046, .037)), .01)
    for s in (1, -1): N.add(ball(p(s * .040, -.198, -.024), (.028, .028, .023)), .016)
    v, f = smooth(N, 1.0).mesh(); out["nose"] = (v, f, "nose", {})
    eye(out, E1, r1, (-.10, -1, .12), "eye1"), eye(out, E2, r2, (.20, -1, .06), "eye2")
    I = Lump(p(-.17, -.20, -.21), p(.17, .02, -.01), .003); I.add(ball(p(0, -.108, -.098), (.148, .036, .088)), .001); v, f = I.mesh(); out["mouthin"] = (v, f, "mouth", {})
    T, Q = (Lump(p(-.14, -.26, -.2), p(.14, -.06, -.02), .0020) for _ in range(2))
    for x, w, hh, z, tl in ((-.084, .016, .017, -.076, .08), (-.052, .015, .021, -.082, .05), (-.020, .016, .030, -.090, -.04), (.020, .018, .032, -.092, .05), (.086, .015, .017, -.076, -.10), (.030, .013, .015, -.146, -.08)):     # a gap where one is missing
        (Q if x == -.052 else T).add(box(p(x, -.190 + 1.9 * x * x + (.034 if z < -.13 else 0), z + .9 * x * x), (w, .010, hh), .0062, frame((tl, .12, 1), (x * -1.9, -1, 0))[[0, 2, 1]]), .001)
    v, f = T.mesh(); out["teeth"] = (v, f, "teeth", {}); v, f = Q.mesh(); out["gold"] = (v, f, "gold", {})
    G = Lump(p(-.10, -.24, -.2), p(.10, -.04, -.09), .0026); G.add(ball(p(-.008, -.130, -.148), (.068, .042, .022)), .01).cut(cone(p(-.008, -.22, -.124), p(-.008, -.09, -.122), .004), .010); v, f = G.mesh(); out["tongue"] = (v, f, "tongue", {})


def gear(out):
    p = q_; K = Lump(p(-.33, -.34, -.10), p(.33, .30, .33), .0036); K.add(ball(p(0, .010, .045), (.205, .185, .185)), .02).add(ball(p(0, -.020, -.085), (.212, .175, .120)), .09); skull = K.copy()
    P = skull.copy(.012); P.keep(lambda x, y, z: (C[2] + .118 + .12 * (y - C[1])) - z + 0 * x, .008); v, f = smooth(P, .8).mesh(); out["cap"] = (v, f, "cap", {})      # rubber swim cap
    S = skull.copy(.013); S.keep(lambda x, y, z: np.maximum(np.abs(z - C[2] - .068) - .019, C[1] - .105 - y) + 0 * x, .004); v, f = S.mesh(); out["gogglestrap"] = (v, f, "vestband", {})
    # Goggles: a rounded frame bent round the face, one opening per eye, no glass.
    c = p(0, -.168, .068)
    def frame_(x, y, z):
        X, Z = np.abs(x - c[0]), z - c[2]; Y = y - c[1] - 2.0 * X ** 2; rr = lambda a, b, w, h, r: np.sqrt(np.maximum(np.abs(a) - w + r, 0) ** 2 + np.maximum(np.abs(b) - h + r, 0) ** 2) + np.minimum(np.maximum(np.abs(a) - w + r, np.abs(b) - h + r), 0) - r
        outer, hole = rr(X, Z, .162, .086, .060), rr(X - .072, Z, .062, .066, .050); bridge = np.sqrt(X ** 2 + (Z + .105) ** 2) - .044; f2 = np.maximum(np.maximum(outer, -hole), -bridge)
        q = np.maximum(f2 + .009, 0), np.maximum(np.abs(Y) - .030 + .009, 0); return np.sqrt(q[0] ** 2 + q[1] ** 2) + np.minimum(np.maximum(f2 + .009, np.abs(Y) - .021), 0) - .009
    F = Lump(p(-.24, -.26, -.06), p(.24, -.02, .20), .0028); F.add((frame_, p(-.20, -.22, -.04), p(.20, -.06, .18)), .001); v, f = smooth(F, .7).mesh(); out["goggles"] = (v, f, "goggle", {})
    W = Lump(p(-.20, -.30, .12), p(.20, -.06, .28), .0024)
    for s, zz in ((1, .182), (-1, .170)):
        for u in np.linspace(0, 1, 5): c0 = p(s * (.026 + .070 * u), -.196 + .040 * u, zz + .012 * math.sin(math.pi * u)); lock(W, (c0, c0 + A(s * .018, -.008, .011), c0 + A(s * .040, .008, .002)), (.0125, .0150, .0042), .006, 6)
    v, f = smooth(W, .9).mesh(); out["brows"] = (v, f, "brow", {})


def mackerel(out):
    c0 = q_(.0, .010, .262); L = Lump(c0 + A(-.40, -.20, -.12), c0 + A(.44, .20, .24), .0036); Fn, Ey, Pu = (Lump(c0 + A(-.40, -.20, -.14), c0 + A(.44, .20, .26), .0032) for _ in range(3))
    ax = lambda u: c0 + A(u, .10 * u * u * 2 - .02, .55 * u * u - .014)                   # draped over the head like a hat: ends lift
    us = np.linspace(-.30, .27, 26); rad = np.interp(us, [-.30, -.25, -.17, -.05, .08, .20, .27], [.018, .040, .064, .074, .062, .032, .020])
    for a, b, r1, r2 in zip(us, us[1:], rad, rad[1:]): L.add(cone(ax(a), ax(b), r1, r2), .012)
    L.cut(cone(ax(-.315) + A(0, -.05, -.012), ax(-.245) + A(0, -.07, -.020), .004), .006); L.cut(cone(ax(-.315) + A(0, .05, -.012), ax(-.245) + A(0, .07, -.020), .004), .006)      # mouth
    gill = ax(-.165)
    for s in (1, -1): L.cut(ring(gill + A(.0, 0, 0), (1, 0, -.18), .066, .0035), .006)
    v, f = smooth(L, .9).mesh(); mid = np.stack([ax(u) for u in np.clip(v[:, 0] - c0[0], -.3, .27)]); rr = np.interp(v[:, 0] - c0[0], us, rad)
    out["fish"] = (v, f, "fish", dict(t=np.clip((v[:, 2] - mid[:, 2]) / rr * .5 + .5, 0, 1), u=v[:, 0] - c0[0]))
    def fin(a, b, c, th=.005, k=.004):                       # flat triangle with a soft edge
        a, b, c = map(lambda q: A(*q), (a, b, c)); n = unit(np.cross(b - a, c - a))
        def g(x, y, z):
            P = (x, y, z); dist = sum((P[i] - a[i]) * n[i] for i in range(3)); e = -9
            for i_, j_, k_ in ((a, b, c), (b, c, a), (c, a, b)):
                m = unit(np.cross(j_ - i_, n)); m = m if (k_ - i_) @ m < 0 else -m; e = np.maximum(e, sum((P[i] - i_[i]) * m[i] for i in range(3)))
            q = np.maximum(e, 0), np.maximum(np.abs(dist) - th * .3, 0); return np.sqrt(q[0] ** 2 + q[1] ** 2) + np.minimum(np.maximum(e, np.abs(dist) - th * .3), 0) - th * .7
        s_ = np.stack([a, b, c]); Fn.add((g, s_.min(0) - .01, s_.max(0) + .01), k)
    fin(ax(-.08) + A(0, 0, .055), ax(.03) + A(0, 0, .060), ax(.035) + A(.0, 0, .125)); fin(ax(.10) + A(0, 0, .040), ax(.17) + A(0, 0, .030), ax(.18) + A(.01, 0, .070))
    t = ax(.255); fin(t, t + A(.030, .008, -.006), t + A(.115, .016, .135)); fin(t, t + A(.028, .006, .020), t + A(.140, .010, -.030))
    for s in (1, -1): fin(ax(-.13) + A(0, s * .060, -.010), ax(-.10) + A(0, s * .066, -.028), ax(-.02) + A(0, s * .110, -.030))
    v, f = Fn.mesh(); out["fins"] = (v, f, "rib", {})
    for s in (1, -1): Ey.add(ball(ax(-.232) + A(0, s * .036, .012), .0200), .001)
    v, f = Ey.mesh(); c = np.where(v[:, 1:2] < ax(-.232)[1], ax(-.232) + A(0, -.036, .012), ax(-.232) + A(0, .036, .012)); d = (v - c) / .0200; side = np.sign(d[:, 1] + 1e-9) * 0 + np.where(v[:, 1] < ax(-.232)[1], -1, 1)
    out["fisheye"] = (v, f, "eye", dict(t=np.degrees(np.arccos(np.clip(d[:, 1] * side, -1, 1))) * .62))


GROUPS = dict(clothes=clothes, limbs=limbs, flippers=flippers, head=head, gear=gear, mackerel=mackerel)
if __name__ == "__main__": save("nug", GROUPS, sys.argv[1:])
