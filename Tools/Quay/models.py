# Every model on the Gull Inlet quay, one function each. The comment beside a name says where its origin is.
# InletArt.Quay.cs places them. Sizes agree with Quayside.Props, which holds the solid blocks people walk into.

DECK = dict(light=0xb0a28d, dark=0x5b4d40)                   # planks bleached by sun and salt
PILE = dict(light=0x85735f, dark=0x37291f)                   # tarred piles and wales
TEAL, OCHRE, WHITE, RED = 0x2b7a76, 0xdf982f, 0xe9e2cf, 0xb23a2a
DARK = 0x173c43                                              # sign boards


def planks(seed):
    """3.4 m of decking, 4.98 m wide. Origin: middle of the bay at the water, so tops are at .702."""
    rng = random.Random(seed)
    face, joist, nail = wood("x", **DECK), wood("z", **PILE), steel(None, .9, .8)
    pitch = 3.4 / 14
    for i in range(14):
        z = -1.7 + pitch * (i + .5)
        lift = rng.uniform(-.0045, .002)                     # boards cup and settle a little
        parts = [(-2.49, 2.49)]
        if i % 4 == seed % 4:                                # a butt joint over a joist
            cut = rng.choice((-1.24, 0, 1.24))
            parts = [(-2.49, cut - .003), (cut + .003, 2.49)]
        for a, b in parts:
            trim = rng.uniform(0, .012)
            box(face, (a + b) / 2, .674 + lift, z, b - a - trim, .052, pitch - rng.uniform(.007, .014), .005,
                (rng.uniform(-.1, .1), "x"))
        for x in (-2.42, -1.24, 0, 1.24, 2.42):
            for s in (-.06, .06):
                turned(nail, (x + rng.uniform(-.012, .012), .7 + lift, z + s), [(.0085, 0), (.007, .0016)], 6)
    for x in (-1.24, 0, 1.24):
        box(joist, x, .54, 0, .14, .21, 3.4, 0)


def QuayDeckA():
    planks(3)


def QuayDeckB():
    planks(10)


def QuayFace():
    """2.51 m of the quay's timber face. Origin: post line at the water, sea to +x."""
    rng = random.Random(5)
    timber, pile, iron = wood("z", wet=.12, **PILE), wood("y", wet=.12, **PILE), steel(None, .9, .8)
    rod(pile, (0, -1.6, 0), (0, .62, 0), .2, .192, 14)
    for y, h, x in ((.545, .235, .235), (.285, .225, .245), (.02, .215, .235)):
        box(timber, x, y, 0, .105, h, 2.5, .012)
        for s in (-1, 1):
            bolt(iron, x + .052, y + rng.uniform(-.02, .02), s * 1.13)
            bolt(iron, x + .052, y + rng.uniform(-.02, .02), s * .1)
    for i in range(9):                                       # sheet timbers behind the wales close off the dark under the deck
        box(pile, .1, -.35, -1.11 + i * .2775, .06, 1.95, .262, .006)
    box(timber, .06, .655, 0, .42, .06, 2.5, .01)            # cap plank at the deck's edge


def QuayPost():
    """Mooring post above the deck with rope round it. Origin: its middle at deck height. Solid: .4 x .7 x .4."""
    pile, iron = wood("y", **PILE), steel(None, .8, .9)
    turned(pile, (0, -.03, 0), [(.2, 0), (.203, .3), (.2, .6), (.185, .688), (.17, .705), (.04, .712), (0, .712)], 18)
    turned(iron, (0, .53, 0), [(.2, 0), (.209, .002), (.209, .05), (.2, .052)], 18)
    bolt(iron, .207, .555, 0, .016)
    line = cord(0xc7ab78)
    ring(line, (0, .2, 0), .222, .021, rise=.043, turns=4.6, n=22, m=6, wobble=.003)
    tube(line, [(-.09, .41, .205), (-.02, .36, .235), (.07, .27, .243), (.12, .14, .23), (.15, .03, .25), (.21, .022, .31),
                (.18, .022, .42), (.05, .022, .45), (-.04, .022, .38)], .021, 6)


def QuayTyre():
    """Truck tyre hung on chains as a fender. Origin: middle of the tyre, quay face to -x."""
    rubber, iron = plain(0x24262a, .82, 60, .001, .6), steel(None, .8, .9)
    profile = [(.29, -.075), (.255, -.09), (.25, -.105), (.3, -.125), (.42, -.135), (.475, -.115), (.495, -.085), (.497, 0),
               (.495, .085), (.475, .115), (.42, .135), (.3, .125), (.25, .105), (.255, .09), (.29, .075)]
    turned(rubber, (.135, 0, 0), profile, 40, "x")
    for i in range(40):                                      # tread blocks
        t = (i + .5) * math.tau / 40
        for s in (-1, 1):
            box(rubber, .135 + s * .062, .502 * math.cos(t), .502 * math.sin(t), .085, .024, .054, .004,
                (math.degrees(t), "x"))
    for s in (-1, 1):
        top = (.02, .55, s * .3)
        for i in range(9):                                   # chain links, turned a quarter each
            f = i / 8
            c = (top[0] + .1 * f, top[1] + (.36 - top[1]) * f, top[2] + (s * .2 - top[2]) * f)
            a, b = (.013, .03) if i % 2 else (.004, .03)
            pts = [(c[0] + a * math.cos(q * math.tau / 8) * (1 if i % 2 else 0), c[1] + b * math.sin(q * math.tau / 8) * 1.25,
                    c[2] + (0 if i % 2 else .016 * math.cos(q * math.tau / 8))) for q in range(8)]
            tube(iron, pts, .0055, 5, True)
        box(iron, .01, .56, s * .3, .02, .09, .07, .004)


def QuayFender():
    """Rubber D-fender on a timber backing. Origin: quay face at mid height. .28 deep, 1.28 high, .45 wide."""
    rubber, back, iron = plain(0x2a2c2f, .78, 50, .0012, .6), wood("y", wet=-.1, **PILE), steel(None, .8, .9)
    box(back, .035, 0, 0, .07, 1.28, .45, .012)
    n, pts, faces = 12, [], []
    outline = [(.07, -.17), (.13, -.17)] + [(.13 + .13 * math.cos(q), .17 * math.sin(q)) for q in
                                            [(-90 + 180 * i / 8) * math.pi / 180 for i in range(1, 8)]] + [(.13, .17), (.07, .17)]
    for y in (-.6, -.58, .58, .6):
        k = .93 if abs(y) == .6 else 1
        pts += [at(.07 + (x - .07) * k, y, z * k) for x, z in outline]
    m = len(outline)
    for j in range(3):
        faces += [(j * m + i, j * m + (i + 1) % m, j * m + m + (i + 1) % m, j * m + m + i) for i in range(m)]
    faces += [tuple(range(m)), tuple(range(3 * m, 4 * m))]
    d = mesh("fender", pts, faces, rubber, True)
    d.data.set_sharp_from_angle(angle=math.radians(38))
    for y in (-.42, 0, .42):
        box(iron, .085, y, 0, .024, .055, .43, .005)
        for s in (-1, 1):
            bolt(iron, .095, y, s * .195, .017)


def QuayBollard():
    """Cast iron bollard with a mooring line made fast. Origin: deck height under its middle."""
    iron, bare = steel(0x33383a, .5, .7, rough=.5), steel(None, .8, .9)
    cap = steel(0xd9a22e, .55, .7, name="bollard cap")
    box(iron, 0, .018, 0, .44, .036, .44, .008)
    for i in (-1, 1):
        for k in (-1, 1):
            turned(bare, (i * .17, .034, k * .17), [(.03, 0), (.03, .008), (.022, .009), (.022, .028), (.016, .031)], 6, "y", False)
    turned(iron, (0, .03, 0), [(.17, 0), (.15, .02), (.125, .06), (.112, .16), (.112, .28), (.122, .34), (.15, .385)], 24)
    turned(cap, (0, .41, 0), [(.15, 0), (.19, .012), (.198, .04), (.185, .07), (.14, .092), (.07, .104), (0, .106)], 24)
    line = cord(0xd6cbb0)
    ring(line, (0, .1, 0), .148, .024, rise=.05, turns=3.7, n=20, m=7, wobble=.004)
    tube(line, [(-.1, .29, .115), (.03, .28, .155), (.12, .23, .14), (.2, .12, .11), (.27, .045, .1), (.4, .02, .12)], .024, 7)


# ---------------------------------------------------------------- pack house. Origin of every wall: its middle, floor level, sea to +x.

LOW, WIDE, EAVE, RISE = 2.7, 9.3, 5.5, 9.3 * .31             # top of the lower wall, width, eaves, ridge above the eaves


def shingles(tint, low, high, half, holes=(), seed=1, top=None):
    """Cedar shingles from low to high. half: half width. holes: (z0, z1, y0, y1) left open. top: function z -> wall height there."""
    rng, skin = random.Random(seed), wood("y", light=tint, dark=0x4b4136, rough=.88)
    y = low
    while y < high - .02:
        z = -half - rng.uniform(0, .1)
        while z < half:
            w = rng.uniform(.13, .27)
            a, b = max(z, -half) + .002, min(z + w, half) - .002
            z += w
            if b - a < .02:
                continue
            h = min(.235, high - y)
            if top:
                h = min(h, min(top(a), top(b)) - y)
            if h < .03 or any(a < q[1] and b > q[0] and y < q[3] and y + h > q[2] for q in holes):
                keep = [(a, min(b, q[0])) for q in holes if a < q[0] - .02 and y < q[3] and y + h > q[2] and b > q[0]] + \
                       [(max(a, q[1]), b) for q in holes if b > q[1] + .02 and y < q[3] and y + h > q[2] and a < q[1]]
                if h < .03 or not keep:
                    continue
                a, b = keep[0]
            drop, thick = rng.uniform(-.012, .006), rng.uniform(.017, .024)
            c = [(thick, y + drop, a), (thick, y + drop, b), (.004, y + h, b), (.004, y + h, a), (0, y + drop, a), (0, y + drop, b)]
            mesh("shingle", [at(*q) for q in c], [(0, 1, 2, 3), (4, 5, 1, 0), (0, 3, 4), (1, 5, 2)], skin)
        y += .2


def boards(tint, low, high, half, holes=(), top=None):
    """Upright boards with battens over the joints."""
    skin = wood("y", light=tint, dark=0x55453a)
    n = round(half * 2 / .186)
    for i in range(n + 1):
        z = -half + i * half * 2 / n
        spans = [(low, min(high, top(z) if top else high))]
        for q in holes:
            if q[0] - .02 < z < q[1] + .02:
                spans = [p for a, b in spans for p in ((a, min(b, q[2])), (max(a, q[3]), b)) if p[1] - p[0] > .03]
        for a, b in spans:
            box(skin, .024, (a + b) / 2, z, .022, b - a, .042, .004)
            if i < n:
                box(skin, .006, (a + b) / 2, z + half / n, .014, b - a, half * 2 / n - .006, 0)


def window(y, z, wide=1.05, high=1.26, frame=WHITE, axis="x"):
    """Four-pane sash with a sill, on the wall. y, z: middle."""
    trim, sash = wood("z", paint=frame, worn=.42), wood("y", paint=frame, worn=.42)
    box(glass(), .012, y, z, .012, high, wide, 0)
    for s in (-1, 1):
        box(sash, .035, y, z + s * (wide / 2 + .05), .07, high + .2, .11)
        box(sash, .03, y, z + s * (wide / 2 - .02), .05, high, .045, .004)
    box(trim, .035, y + high / 2 + .055, z, .075, .12, wide + .28)
    box(trim, .055, y + high / 2 + .125, z, .12, .025, wide + .34, .004)
    box(trim, .06, y - high / 2 - .03, z, .13, .05, wide + .32)
    for q in (-high / 2 + .025, 0, high / 2 - .025):
        box(trim, .03 if q else .038, y + q, z, .045, .045, wide, .004)
    box(sash, .028, y, z, .032, high, .028, .003)


def shedlow(style, tint, seed):
    """Lower front of an outer shed: plank door under a small tin roof."""
    door = (-.86, .86, 0, 2.47)
    if style == "shingle":
        shingles(tint, .0, LOW, WIDE / 2 - .16, [door], seed)
    box(plain(0x2a241f, .9), -.04, LOW / 2, 0, .06, LOW, WIDE, 0)
    corner, rail = wood("y", paint=WHITE, worn=.5), wood("z", paint=WHITE, worn=.5)
    for s in (-1, 1):
        box(corner, .02, LOW / 2, s * (WIDE / 2 - .08), .1, LOW, .17)
        box(corner, .035, 1.2, s * .855, .09, 2.4, .14)
    box(rail, .035, 2.46, 0, .1, .15, 1.95)
    leaf = wood("y", paint=0x2f6d68, worn=.55)
    for i in range(8):
        box(leaf, .012, 1.2, -.686 + i * .196, .036, 2.36, .19, .005)
    brace, iron = wood("z", paint=0x2f6d68, worn=.62), steel(None, .8, .9)
    for y in (.35, 1.2, 2.05):
        box(brace, .045, y, 0, .032, .16, 1.5)
    for y, a in ((.78, 27), (1.63, -27)):
        box(brace, .042, y, 0, .028, .12, 1.52, .006, (a, "x"))
    for y in (.35, 2.05):
        box(iron, .066, y, -.42, .008, .055, .62, .002)
        for k in range(4):
            bolt(iron, .069, y, -.67 + k * .17, .009, out=.006)
        rod(iron, (.07, y - .06, -.77), (.07, y + .06, -.77), .016, n=8)
    box(iron, .066, 1.12, .58, .008, .24, .06, .002)
    tube(iron, [(.07, 1.04, .58), (.115, 1.06, .58), (.12, 1.12, .58), (.115, 1.18, .58), (.07, 1.2, .58)], .008, 6)
    box(wood("z", **DECK), .13, .035, 0, .34, .06, 1.75)     # worn doorstep
    canopy()


def canopy():
    """Small roof of corrugated steel on timber brackets over a shed door, 3.2 m wide and 1.85 m deep."""
    tin, wood_, beam = steel(0x2f7f7a, .5, .9, name="tin"), wood("z", paint=WHITE, worn=.6), wood("x", paint=WHITE, worn=.6)
    n, pts, faces = 84, [], []
    for i in range(n + 1):
        z = -1.6 + 3.2 * i / n
        wave = .011 * math.cos(i * math.pi / 2)
        pts += [at(.0, 2.715 + wave, z), at(1.88, 2.475 + wave, z)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]
    sheet = mesh("tin", pts, faces, tin, True)
    thick = sheet.modifiers.new("t", "SOLIDIFY")
    thick.thickness = .005
    box(wood_, 1.8, 2.435, 0, .05, .09, 3.12)
    for z in (-1.42, 0, 1.42):
        box(beam, .92, 2.56, z, 1.8, .07, .06, .006, (-7.3, "z"))
        if z:
            box(beam, .55, 2.2, z, 1.2, .07, .06, .006, (38, "z"))


def QuayWallSouth():
    """Lower front of the south shed, brown shingles."""
    shedlow("shingle", 0xa98d6e, 4)


def QuayWallNorth():
    """Lower front of the north shed, silver shingles."""
    shedlow("shingle", 0xaaa595, 9)


def QuayWallCold():
    """Lower front of the cold store: a loading door 4.8 m wide, open to a lit lobby behind plastic strips.
    The roller shutter is its own model, because the game raises it."""
    hole = (-2.56, 2.56, -1, 9)
    boards(0xa28a6b, 0, LOW, WIDE / 2 - .16, [hole])
    for s in (-1, 1):
        box(plain(0x2a241f, .9), -.04, LOW / 2, s * 3.62, .06, LOW, 2.04, 0)
    corner = wood("y", paint=WHITE, worn=.5)
    for s in (-1, 1):
        box(corner, .02, LOW / 2, s * (WIDE / 2 - .08), .1, LOW, .17)
        box(wood("y", light=0x6d5d4c, dark=0x33291f), -.05, LOW / 2, s * 4.74, .05, LOW, .3)   # closes the gap to the next shed


def QuayDoor():
    """Frame, lobby and strip curtain of the cold store's loading door. Origin as the walls. 5.1 wide, 3.9 high."""
    frame, iron = steel(0x2b5556, .45, .8), steel(None, .8, .9)
    panel, floor = plain(0xb9bcb2, .55, 30, .0006, .5), plain(0x77756c, .85, 20, .002, .4)
    guard = steel(0xd9a22e, .6, .7, name="guard")
    for s in (-1, 1):
        box(frame, .33, 1.65, s * 2.47, .5, 3.3, .16, .012)                 # shutter guides
        box(frame, .33, 1.65, s * 2.385, .09, 3.3, .02, .004)
        box(panel, -.55, 1.7, s * 2.42, 1.5, 3.4, .06, 0)
        turned(guard, (.86, 0, s * 2.44), [(.085, 0), (.085, .92), (.07, .975), (.03, .995), (0, 1)], 14)
        turned(iron, (.86, 0, s * 2.44), [(.15, 0), (.15, .014), (.085, .016)], 14)
    box(frame, .34, 3.52, 0, .56, .52, 5.1, .02)             # drum housing
    for k in range(6):
        box(frame, .625, 3.52, -2.3 + k * .92, .012, .47, .05, .004)
        for y in (3.33, 3.71):
            bolt(iron, .63, y, -2.3 + k * .92, .012, out=.01)
    box(panel, -1.3, 1.7, 0, .06, 3.4, 4.9, 0)
    box(panel, -.55, 3.42, 0, 1.5, .06, 4.9, 0)
    box(floor, -.35, .015, 0, 1.9, .03, 4.9, 0)
    strip = plain(0x5f7772, .25, 12, .0006, .35)
    rng = random.Random(8)
    for i in range(24):                                      # the curtain hangs well back, some strips pushed aside
        z = -2.28 + i * .2
        if i in (9, 10, 14):                                 # torn off long ago
            continue
        box(strip, -.35 + (i % 2) * .03, 1.75, z, .005, 3.3 - rng.uniform(0, .12), rng.uniform(.17, .21), 0, (rng.uniform(-2, 2), "z"))
    rod(iron, (-.35, 3.38, -2.4), (-.35, 3.38, 2.4), .025)
    for z in (-1.2, 1.2):                                    # tube lights in the lobby
        box(plain(0xf2efe2, .4, 10, .0002, .1), .02, 3.36, z, .09, .05, 1.2, .012)


def QuayShutter():
    """Roller shutter, 4.8 m wide and 3.23 m high. Origin: bottom middle, sea to +x."""
    slat, iron = steel(None, .35, .7, True), steel(None, .8, .9)
    pts, faces, n = [], [], 34
    for i in range(n):
        y = i * 3.23 / n
        for x, h in ((.02, 0), (.05, .018), (.055, .05), (.05, .078), (.02, .092)):
            pts += [at(x, y + h, -2.4), at(x, y + h, 2.4)]
    for i in range(n * 5 - 1):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    sheet = mesh("shutter", pts, faces, slat, True)
    sheet.data.set_sharp_from_angle(angle=math.radians(50))
    box(slat, .0, 1.61, 0, .02, 3.23, 4.8, 0)
    box(steel(0xd9a22e, .6, .7, name="guard"), .045, .05, 0, .07, .1, 4.8, .008)
    for s in (-1, 1):
        tube(iron, [(.08, .13, s * .7 - .09), (.12, .13, s * .7 - .07), (.12, .13, s * .7 + .07), (.08, .13, s * .7 + .09)], .01, 6)


def gable(z):
    """Height of the wall top under the roof, above the floor."""
    return EAVE + RISE * (1 - abs(z) / (WIDE / 2))


def shedhigh(style, tint, seed):
    """Upper front with two windows, white rakes and a hoist beam or vent in the gable."""
    wins = [(s * WIDE * .26 - .66, s * WIDE * .26 + .66, 2.7, 4.32) for s in (-1, 1)] if style == "shingle" else [(-2.5, 2.5, 0, 3.4)]
    top = lambda z: gable(z) - .02
    if style == "shingle":
        shingles(tint, LOW, EAVE + RISE, WIDE / 2 - .16, wins, seed, top)
    else:
        boards(tint, LOW, EAVE + RISE, WIDE / 2 - .16, wins, top)
    back = [at(-.02, LOW, -WIDE / 2), at(-.02, LOW, WIDE / 2), at(-.02, EAVE, WIDE / 2), at(-.02, EAVE + RISE, 0), at(-.02, EAVE, -WIDE / 2)]
    if style != "shingle":                                   # leave the door opening
        back[1:1] = [at(-.02, *q) for q in ((LOW, -2.5), (3.4, -2.5), (3.4, 2.5), (LOW, 2.5))]
    mesh("back", back, [tuple(range(len(back)))], plain(0x2a241f, .9), out=(1, 0, 0))
    for q in wins if style == "shingle" else ():             # the cold store has its loading door there instead
        window(3.52, (q[0] + q[1]) / 2)
    corner = wood("y", paint=WHITE, worn=.5)
    slope = math.degrees(math.atan2(RISE, WIDE / 2))
    for s in (-1, 1):
        box(corner, .02, (LOW + EAVE) / 2, s * (WIDE / 2 - .08), .1, EAVE - LOW, .17)
        long_ = math.hypot(WIDE / 2 + .2, RISE * (WIDE / 2 + .2) / (WIDE / 2))
        mid = (EAVE + RISE - RISE * (WIDE / 2 + .2) / WIDE - .04, s * (WIDE / 2 + .2) / 2)
        box(wood("z", paint=WHITE, worn=.45), .28, mid[0], mid[1], .045, .24, long_, .008, (s * slope, "x"))
        box(wood("z", light=0x8d7c66, dark=0x4a3c30), .13, mid[0] + .06, mid[1], .27, .03, long_, 0, (s * slope, "x"))
    if style == "shingle":                                   # louvred vent
        box(corner, .04, 6.95, 0, .06, .95, .9)
        for i in range(7):
            box(wood("z", paint=WHITE, worn=.6), .075, 6.6 + i * .115, 0, .06, .02, .74, .004, (-38, "z"))


def QuayGableSouth():
    """Upper front of the south shed."""
    shedhigh("shingle", 0xa98d6e, 14)


def QuayGableNorth():
    """Upper front of the north shed."""
    shedhigh("shingle", 0xaaa595, 19)


def QuayGableCold():
    """Upper front of the cold store."""
    shedhigh("board", 0xa28a6b, 24)
    for s in (-1, 1):
        box(wood("y", light=0x6d5d4c, dark=0x33291f), -.05, (LOW + EAVE) / 2 + .1, s * 4.74, .05, EAVE - LOW + .2, .3)   # closes the gap to the next shed


def QuayRoof():
    """Standing-seam roof of one shed, 12 m deep. Origin: middle of the front wall at floor level."""
    tin = steel(0x2f7f7a, .42, 1.0, name="roof")
    flue, cap = steel(None, .5, .9, True), steel(None, .8, .9)
    slope = math.degrees(math.atan2(RISE, WIDE / 2))
    reach = WIDE / 2 + .28
    fall = RISE * reach / (WIDE / 2)
    long_, x = math.hypot(reach, fall), -5.75
    for s in (-1, 1):
        box(tin, x, EAVE + RISE - fall / 2 + .09, s * reach / 2, 12.04, .05, long_, .01, (s * slope, "x"))
        for i in range(28):
            box(tin, x - 5.99 + i * .4437, EAVE + RISE - fall / 2 + .125, s * reach / 2, .03, .05, long_, 0, (s * slope, "x"))
        rod(steel(None, .5, .9, True), (.28, EAVE - .22, s * (WIDE / 2 + .3)), (-11.7, EAVE - .22, s * (WIDE / 2 + .3)), .06, n=8)
    for s in (-1, 1):
        box(tin, x, EAVE + RISE + .115, s * .12, 12.06, .03, .28, .005, (s * slope, "x"))
    y = EAVE + RISE
    turned(flue, (-8.7, y - .5, 1), [(.24, 0), (.24, 1.45), (.27, 1.46), (.27, 1.5), (.2, 1.52)], 16)
    turned(flue, (-8.7, y + 1.12, 1), [(.4, 0), (.38, .05), (.1, .22), (0, .24)], 16)
    for i in range(3):
        t = i * math.tau / 3
        rod(cap, (-8.7 + .22 * math.cos(t), y + .9, 1 + .22 * math.sin(t)), (-8.7 + .3 * math.cos(t), y + 1.14, 1 + .3 * math.sin(t)), .012, n=5)


def QuaySide():
    """End wall of the pack house, 11.5 m deep, shingled. Origin: its middle, floor level, outside to +x."""
    wins = [(k * 3.45 - .66, k * 3.45 + .66, 2.7, 4.32) for k in (-1, 0, 1)]
    skin = wood("y", light=0xa89a83, dark=0x4b4136, rough=.88)
    rng = random.Random(3)
    for r in range(28):                                      # wider shingles than the front, seen from farther off
        y, z = r * .2, -5.7
        while z < 5.7:
            w = rng.uniform(.3, .55)
            a, b = z, min(z + w, 5.7)
            z += w
            if any(a < q[1] and b > q[0] and y < q[3] and y + .2 > q[2] for q in wins):
                continue
            c = [(.022, y, a + .003), (.022, y, b - .003), (.004, min(y + .23, EAVE), b - .003), (.004, min(y + .23, EAVE), a + .003)]
            mesh("shingle", [at(*q) for q in c], [(0, 1, 2, 3)], skin, out=(1, 0, 0))
    box(plain(0x2a241f, .9), -.04, EAVE / 2, 0, .06, EAVE, 11.5, 0)
    for q in wins:
        window(3.52, (q[0] + q[1]) / 2)
    for s in (-1, 1):
        box(wood("y", paint=WHITE, worn=.5), .02, EAVE / 2, s * 5.67, .1, EAVE, .17)
    box(wood("z", paint=WHITE, worn=.5), .03, EAVE - .08, 0, .1, .2, 11.5)


# ---------------------------------------------------------------- signs. Origin: middle of the board's back, reading from +x.

def QuayNameBoard():
    """GULL INLET CO-OP, 12.6 m long."""
    back = wood("z", paint=0x23615f, worn=.3)
    planks_ = [box(back, .05, -.72 + i * .288, 0, .045, .282, 12.6, .006) for i in range(6)]
    edge = wood("z", paint=WHITE, worn=.35)
    for s in (-1, 1):
        box(edge, .075, s * .885, 0, .1, .075, 12.74)
        box(wood("y", paint=WHITE, worn=.35), .075, 0, s * 6.33, .1, 1.72, .08)
    words("GULL INLET CO-OP", 0xf1e8cf, planks_, 0, 0, .84, 1.12)
    lamp = steel(0x26393a, .4, .8, name="lamp")
    for z in (-5.2, -1.8, 1.8, 5.2):
        tube(lamp, [(.05, .93, z), (.2, 1.06, z), (.42, 1.1, z), (.56, 1.02, z), (.6, .95, z)], .017, 6)
        turned(lamp, (.62, .8, z), [(.12, 0), (.1, .06), (.045, .13), (.03, .17), (0, .18)], 14)


def board(text, posts=False):
    """Small hanging sign. The width follows the letters, as in InletArt.Sign."""
    wide = len(text) * 6 * .062 + .24
    back, edge = wood("z", paint=DARK, worn=.3), wood("z", paint=OCHRE, worn=.4)
    planks_ = [box(back, .03, -.215 + i * .215, 0, .04, .211, wide, .006) for i in range(3)]
    for s in (-1, 1):
        box(edge, .045, s * .33, 0, .06, .04, wide + .05, .005)
        box(wood("y", paint=OCHRE, worn=.4), .045, 0, s * (wide / 2 + .005), .06, .64, .035, .005)
        tube(steel(None, .8, .9), [(.03, .34, s * wide * .36), (.02, .42, s * wide * .36), (.0, .5, s * wide * .36)], .008, 5)
        if posts:                                            # stands beyond the end of the wall
            box(wood("y", light=0x9b856a, dark=0x4b3b2e), -.05, -.86, s * .7, .1, 2.42, .1)
        else:                                                # arm back to the wall
            rod(steel(None, .8, .9), (-1.02, .62, s * wide * .36), (.03, .5, s * wide * .36), .013, n=6)
            rod(steel(None, .8, .9), (-1.02, .3, s * wide * .36), (-.4, .55, s * wide * .36), .009, n=6)
    words(text, 0xf1e8cf, planks_, 0, 0, .36)


def QuaySignBuyer():
    board("BUYER")


def QuaySignOutfit():
    board("OUTFIT")


def QuaySignGear():
    board("GEAR", True)


def QuaySignBoats():
    board("BOATS")


# ---------------------------------------------------------------- working gear

def QuayLamp():
    """Gooseneck yard lamp. Origin: the bulb. The wall is .92 m behind it."""
    enamel, inside = steel(0x24534d, .4, .8, name="shade"), plain(0xe9e6d8, .35, 8, .0002, .3)
    iron = steel(None, .7, .8)
    tube(iron, [(-.92, .1, 0), (-.7, .12, 0), (-.42, .34, 0), (-.18, .42, 0), (-.04, .36, 0), (0, .24, 0)], .02, 8)
    turned(iron, (-.93, .1, 0), [(.075, 0), (.075, .012), (.03, .02)], 12, "x")
    turned(enamel, (0, .02, 0), [(.285, 0), (.29, .006), (.27, .03), (.19, .085), (.1, .135), (.07, .17), (.065, .235), (.03, .25)], 28)
    turned(inside, (0, .02, 0), [(.283, .002), (.262, .024), (.182, .078), (.06, .12)], 28)
    turned(plain(0xf6e3b8, .15, 5, .0001, .1), (0, -.04, 0), [(0, -.045), (.05, -.03), (.066, .01), (.05, .055), (.03, .09)], 14)
    for i in range(6):                                       # wire guard
        t = i * math.tau / 6
        c, s = math.cos(t), math.sin(t)
        tube(iron, [(.15 * c, .06, .15 * s), (.135 * c, -.04, .135 * s), (.08 * c, -.11, .08 * s), (0, -.13, 0)], .0035, 4)
    ring(iron, (0, -.02, 0), .142, .0035, n=18, m=4)


def QuayCrane():
    """Landing crane. Origin: deck under its post. Solid base: 1.38 x 1.5 x 1.6, .1 toward the wall from the post."""
    coat, dark = steel(0xd98f2b, .45, .75, name="crane"), steel(0x2c3436, .5, .7)
    iron, chrome, hose = steel(None, .75, .9), steel(None, .2, .3, True, name="ram"), plain(0x1d2022, .5, 30, .0004)
    box(steel(0x4c5557, .6, .9), -.1, .03, 0, 1.38, .06, 1.6, .01)
    house = box(coat, -.1, .74, 0, 1.18, 1.36, 1.36, .03)    # winch house
    for s in (-1, 1):
        box(coat, -.1, .73, s * .69, .9, 1.05, .02, .008)    # doors
        for i in range(5):
            box(dark, -.1, .95 + i * .07, s * .703, .5, .022, .012, .003)
    box(coat, -.1, 1.45, 0, 1.26, .05, 1.44, .015)
    for i in (-1, 1):
        for k in (-1, 1):
            turned(iron, (-.1 + i * .62, .06, k * .73), [(.04, 0), (.04, .01), (.028, .012), (.028, .04)], 6, "y", False)
    turned(coat, (0, 1.47, 0), [(.42, 0), (.42, .05), (.33, .06), (.33, .14), (.29, .16), (.225, 4.2), (.24, 4.22), (.24, 4.3), (0, 4.31)], 28)
    turned(dark, (0, 1.6, 0), [(.37, 0), (.385, .02), (.385, .07), (.37, .09)], 28)
    foot, tip = Vector((0, 4.3, 0)), Vector((2.03, 8.85, -4))
    way = (tip - foot).normalized()
    flat = Vector((way.z, 0, -way.x)).normalized()           # level, square to the boom
    over = way.cross(flat).normalized()
    if over.y < 0:
        over = -over

    def beam(m, a, b, w0, w1, h0, h1):
        """Tapered box from a to b. w: width, h: depth, at each end."""
        c = [p + flat * i * w + over * k * h for p, w, h in ((a, w0 / 2, h0 / 2), (b, w1 / 2, h1 / 2)) for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        thing = mesh("beam", [at(*q) for q in c], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
        e = thing.modifiers.new("edge", "BEVEL")
        e.width, e.segments = .012, 1

    join = foot + way * 3.35
    beam(coat, foot, join, .3, .25, .4, .3)
    beam(coat, join - way * .3, tip, .19, .15, .22, .16)
    beam(dark, join - way * .04, join + way * .03, .28, .28, .33, .33)
    pin = lambda c, r, m: rod(m, tuple(c - flat * .24), tuple(c + flat * .24), r, n=14)
    pin(foot, .09, iron)
    box(coat, *foot, .5, .34, .5, .02)
    low, grip = Vector((0, 1.95, 0)) + Vector((way.x, 0, way.z)).normalized() * .3, foot + way * 2.35 - over * .24
    box(coat, *(low - Vector((way.x, 0, way.z)).normalized() * .06), .34, .3, .34, .02)
    half = low + (grip - low) * .56
    rod(dark, tuple(low), tuple(half), .085, n=16)
    rod(chrome, tuple(half), tuple(grip), .048, n=14)
    turned_gland = low + (grip - low) * .54
    rod(iron, tuple(turned_gland), tuple(half), .1, n=16)
    pin(grip, .045, iron)
    pin(low, .05, iron)
    beam(coat, grip - over * .05 - way * .1, grip + over * .1 + way * .1, .26, .26, .16, .16)
    for s in (-1, 1):                                        # hoses up the post
        tube(hose, [tuple(Vector((-.26, 1.5, s * .1))), (-.31, 2.4, s * .1), (-.27, 3.8, s * .1), (-.12, 4.62, s * .1),
                    tuple(foot + way * .7 + over * .24 + flat * s * .07), tuple(join - way * .3 + over * .2 + flat * s * .07)], .018, 6)
    wire = steel(None, .3, .4, True, name="wire")
    head = Vector((2.03, 8.75, -4))
    for s in (-1, 1):
        beam(coat, tip + flat * s * .075 - way * .25, tip + flat * s * .075 + way * .1, .02, .02, .34, .24)
    c = at(*(tip - over * .06))                              # sheave at the tip
    rod(dark, tuple(tip - over * .06 - flat * .03), tuple(tip - over * .06 + flat * .03), .14, n=18)
    rod(iron, tuple(tip - over * .06 - flat * .1), tuple(tip - over * .06 + flat * .1), .03, n=8)
    tube(wire, [tuple(foot + over * .3), tuple(join + over * .24), tuple(tip + over * .09)], .009, 5)
    rod(wire, (2.03, 8.8, -4), (2.03, 6.2, -4), .009, n=5)
    rod(dark, tuple(foot + over * .3 - flat * .16), tuple(foot + over * .3 + flat * .16), .15, n=18)     # winch drum
    for s in (-1, 1):
        rod(iron, tuple(foot + over * .3 + flat * s * .16), tuple(foot + over * .3 + flat * s * .19), .21, n=18)
    turned(coat, (0, 4.28, 0), [(.07, 0), (.045, 1.6), (.06, 1.61), (.06, 1.66), (0, 1.67)], 12)       # mast for the pennant
    for i in range(3):                                       # levers beside the base
        rod(iron, (.5, 1.47, .3 + i * .12), (.56, 1.76, .3 + i * .12), .011, n=6)
        turned(plain(0xb23a2a if i == 1 else 0x1d2022, .4, 5), (.565, 1.76, .3 + i * .12), [(.012, 0), (.03, .02), (.03, .045), (0, .062)], 10)
    words("SWL 1.0 t", 0x20282a, [house], 1.12, 0, .17)


def dialface(base, y, z):
    """A copy of a surface with 24 tick marks painted flat round a dial that faces +x. base: the surface. y, z: middle of the dial."""
    p = Paint("dial ticks", base)
    slot = p.shader.inputs["Base Color"]
    up, side = p.z - y, p.y * -1.0 - z                       # metres from the middle
    r = (up * up + side * side).op("SQRT")
    turn = side.op("ARCTAN2", up) * (24 / math.tau) + 24.5   # one unit per mark, whole halfway between two
    off = (turn.op("FRACT") - .5).op("ABSOLUTE") * r * (math.tau / 24)                   # metres from the nearest mark's line
    long_ = ((turn.op("FLOOR") * (1 / 6)).op("FRACT")).op("LESS_THAN", .08)              # 1 at every sixth mark
    ink = off.op("LESS_THAN", .0026) * r.op("LESS_THAN", .156) * r.op("GREATER_THAN", .144 - long_ * .02)
    put(p.t, slot, p.mix(Value(p.t, slot.links[0].from_socket), hue(0x1c2224), ink))
    return p.m


def QuayScale():
    """Platform scale with a roller table and a dial post. Origin: deck under the platform's middle."""
    frame, zinc = steel(0x3f5558, .5, .8), steel(None, .35, .5, True)
    iron, white = steel(None, .75, .9), steel(0xdcd8c8, .4, .6, name="dial case")
    box(frame, 0, .19, 0, .8, .12, .95, .012)
    box(zinc, 0, .28, 0, .82, .05, .97, .01)
    for i in range(6):                                       # raised tread bars
        for k in range(7):
            box(zinc, -.33 + i * .13, .308, -.4 + k * .134, .07, .006, .012, .002, (45 if (i + k) % 2 else -45, "y"))
    for i in (-1, 1):
        for k in (-1, 1):
            turned(iron, (i * .34, .0, k * .42), [(.05, 0), (.05, .02), (.025, .03), (.025, .14)], 10)
    for s in (-1, 1):
        box(frame, .87, .245, s * .46, .82, .13, .035, .006)
        for x in (.52, 1.22):
            box(frame, x, .1, s * .46, .06, .2, .05, .004)
    for i in range(7):
        rod(zinc, (.525 + i * .115, .255, -.44), (.525 + i * .115, .255, .44), .042, n=12)
    post = (-.765, .69)
    turned(frame, (post[0], 0, post[1]), [(.12, 0), (.12, .02), (.042, .03), (.042, 1.12), (0, 1.13)], 14)
    box(white, -.765, 1.32, .69, .2, .42, .58, .03)
    turned(white, (-.68, 1.32, .69), [(.2, 0), (.2, .022), (.182, .024)], 28, "x")
    dial = turned(dialface(plain(0xf0ead7, .3, 8, .0002, .15), 1.32, .69), (-.655, 1.32, .69), [(.18, 0), (0, .003)], 28, "x")
    ink = plain(0x1c2224, .5, 20, .0002, .1, "ink")
    box(plain(0xb23a2a, .5, 10), -.647, 1.375, .725, .003, .15, .008, 0, (33, "x"))
    turned(ink, (-.65, 1.32, .69), [(.014, 0), (.014, .007), (0, .008)], 10, "x")
    words("KG", 0x1c2224, [dial], 1.265, .69, .03, worn=0)
    tube(plain(0x1d2022, .5, 30, .0004), [(-.72, .25, .69), (-.6, .06, .6), (-.45, .1, .5)], .012, 6)


def QuayIceChute():
    """Ice chute from the cold store wall. Origin: deck under its mouth. Rises 1.8 m going 1.69 m toward the wall."""
    zinc, iron, frame = steel(None, .4, .8, True), steel(None, .75, .9), steel(0x2b5556, .45, .8)
    a, b = Vector((-1.62, 2.74, 0)), Vector((.0, 1.06, 0))
    way = (b - a).normalized()
    up = Vector((-way.y, way.x, 0))
    if up.y < 0:
        up = -up
    pts, faces, n = [], [], 9
    for f in range(2):
        for i in range(n):                                   # open half-round trough
            t = math.pi * (1 + i / (n - 1))
            q = (a, b)[f] + up * (.27 * math.sin(t) + .1) + Vector((0, 0, .27 * math.cos(t)))
            pts.append(at(*q))
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    sheet = mesh("trough", pts, faces, zinc, True)
    sheet.modifiers.new("t", "SOLIDIFY").thickness = .008
    for s in (-1, 1):
        rod(zinc, tuple(a + up * .1 + Vector((0, 0, s * .27))), tuple(b + up * .1 + Vector((0, 0, s * .27))), .018, n=8)
    for f in (.12, .5, .88):                                 # stiffening bands
        c = a + (b - a) * f
        tube(frame, [tuple(c + up * (.283 * math.sin(math.pi * (1 + i / 8)) + .1) + Vector((0, 0, .283 * math.cos(math.pi * (1 + i / 8))))) for i in range(9)], .014, 5)
    box(frame, -1.66, 2.78, 0, .1, .82, .8, .015)
    for s in (-1, 1):
        for y in (2.45, 3.1):
            bolt(iron, -1.61, y, s * .34, .018)
        rod(frame, (-.32, .0, s * .3), (-.32, 1.42, s * .3), .024, n=8)
        turned(iron, (-.32, 0, s * .3), [(.06, 0), (.06, .012), (.024, .014)], 10)
    rod(frame, (-.32, .55, -.3), (-.32, .55, .3), .018, n=8)
    ice = plain(0xd8e6ea, .3, 24, .006, .25)
    rng = random.Random(6)
    for i in range(26):                                      # crushed ice left in the bottom
        f = rng.random()
        c = a + (b - a) * f + up * (-.145 + rng.uniform(0, .02)) + Vector((0, 0, rng.uniform(-.09, .09)))
        r = rng.uniform(.018, .04)
        box(ice, *c, r, r, r, 0, (rng.uniform(0, 90), "xyz"[i % 3]))


def QuayPallet():
    """Timber pallet, 1.88 x 1.36, part of QuayCratesFull."""
    slat, block = wood("z", light=0xb49a78, dark=0x6a5540), wood("x", light=0xa58b6b, dark=0x5b4736)
    nail = steel(None, .9, .8)
    for i in (-1, 0, 1):
        box(block, 0, .07, i * .5, 1.88, .1, .1)
        for k in (-1, 0, 1):
            box(slat, k * .85, .01, i * .0, .12, .02, 1.3, .004) if i == 0 else None
    for k in range(9):
        x = -.875 + k * .2188
        box(slat, x, .131, 0, .15, .022, 1.36, .004)
        for i in (-1, 0, 1):
            for s in (-.03, .03):
                turned(nail, (x + s, .1415, i * .5 + s * .4), [(.006, 0), (.005, .0014)], 5)


def QuayWallRope():
    """Coil of rope and two lobster buoys on an iron hook. Origin: the hook, wall to -x."""
    iron = steel(None, .75, .9)
    tube(iron, [(-.36, .02, 0), (.0, .0, 0), (.13, -.02, 0), (.175, .03, 0), (.17, .1, 0)], .022, 8)
    box(iron, -.355, .02, 0, .02, .2, .09, .005)
    line, rng = cord(0xa98f63), random.Random(2)
    for k in range(5):
        r = .58 + k * .025
        x = -.03 + k * .036
        pts = []
        for i in range(26):
            t = i * math.tau / 26
            sag = .3 + .06 * math.cos(t)
            pts.append((x + .018 * math.sin(3 * t + k), .015 - r * 1.12 + r * 1.12 * math.cos(t) + rng.uniform(-.006, .006),
                        sag * r / .62 * math.sin(t) * (1.05 + .1 * math.cos(t)) + .006 * math.sin(2 * t + k * 2)))
        tube(line, pts, .019, 7, True)
    ring(line, (.045, -.22, .0), .13, .018, "y", 16, 6, .55, rise=.035, turns=3)
    for k, colour in ((0, RED), (1, OCHRE)):
        z, y = .5 + .27 * k, -1.2 + .37 * k
        tube(cord(0xb9a883, .04), [(.03, .02, .01), (.05, -.03, .1), (.05, y + .42, z - .03), (.05, y + .22, z)], .009, 5)
        lobsterbuoy(.05, y, z, colour, WHITE)


def lobsterbuoy(x, y, z, top, low):
    """Painted foam buoy on a stick, .5 m long. y: its middle."""
    coat = [wood("y", light=0xc9bca4, paint=c, worn=.22, rough=.7) for c in (top, low)]
    turned(coat[1], (x, y - .2, z), [(.03, 0), (.075, .02), (.092, .07), (.095, .2)], 14)
    turned(coat[0], (x, y, z), [(.095, 0), (.094, .09), (.08, .15), (.045, .19), (.02, .2)], 14)
    rod(wood("y"), (x, y - .33, z), (x, y + .24, z), .016, n=8)


def QuayBuoyRow():
    """Five buoys on a rail against the wall. Origin: the middle one, deck level under it is -1.13 below."""
    rail = wood("z", light=0x9b8a73, dark=0x4d3f33)
    box(rail, -.11, .33, 0, .05, .12, 2.05)
    for s in (-1, 1):
        box(wood("y", light=0x9b8a73, dark=0x4d3f33), -.17, -.38, s * .9, .08, 1.64, .08)
    for i in range(5):
        z = (i - 2) * .39
        rod(steel(None, .75, .9), (-.1, .33, z), (.04, .36, z), .01, n=6)
        tube(cord(0xb9a883, .04), [(.03, .36, z), (.015, .3, z + .015), (.0, .22, z)], .008, 5)
        lobsterbuoy(0, 0, z, (RED, 0x2f6fa0, OCHRE, RED, 0x2f7f5a)[i], (WHITE, OCHRE, WHITE, 0x20282a, WHITE)[i])


def QuayRopeCoil():
    """Mooring line coiled on the deck. Origin: deck under its middle. 1 m across."""
    line, rng = cord(0xcdbf9d, .07), random.Random(5)
    for k in range(6):
        ring(line, (rng.uniform(-.02, .02), .03 + k * .046, rng.uniform(-.02, .02)), .41 - .012 * k + rng.uniform(-.02, .02), .027,
             n=30, m=7, squash=1.12, wobble=.008, start=k)
    ring(line, (.01, .03, 0), .3, .027, n=26, m=7, squash=1.1, wobble=.008)
    ring(line, (0, .03, .01), .21, .027, n=22, m=7, squash=1.1, wobble=.008)
    tube(line, [(.36, .3, .1), (.44, .2, .25), (.52, .06, .36), (.62, .028, .44), (.6, .028, .62), (.42, .028, .7)], .027, 7)


def QuayHose():
    """Wash-down hose on a wall bracket. Origin: the bracket, wall to -x."""
    iron, rubber = steel(None, .75, .9), plain(0x2d6a5b, .45, 30, .0004, .5)
    turned(iron, (-.3, 0, 0), [(.12, 0), (.12, .012), (.03, .014), (.03, .25), (.12, .252), (.12, .264)], 16, "x")
    rng = random.Random(4)
    for k in range(7):
        r = .36 + .02 * (k % 3)
        pts = [(-.25 + k * .035, .1 - r * 1.15 + r * 1.15 * math.cos(t) + rng.uniform(-.004, .004), r * .86 * math.sin(t))
               for t in (i * math.tau / 26 for i in range(26))]
        tube(rubber, pts, .0165, 7, True)
    tube(rubber, [(-.02, -.62, .2), (.0, -.75, .24), (.0, -.9, .25), (.01, -1.0, .24)], .0165, 7)
    turned(steel(0xb08a3c, .3, .3, name="brass"), (.01, -1.2, .24), [(.012, 0), (.016, .02), (.014, .1), (.024, .13), (.024, .21)], 12)


def counter(paint, wide):
    """Shop counter of vee boards with a thick plank top. Origin: deck under its middle, customer at +x."""
    skin, top = wood("y", paint=paint, worn=.2), wood("z", light=0xb99c74, dark=0x6b5038, rough=.6)
    trim = wood("z", paint=paint, worn=.3)
    n = round((wide - .1) / .13)
    step = (wide - .1) / n
    for i in range(n):
        box(skin, .285, .52, -wide / 2 + .05 + step * (i + .5), .024, .84, step - .004, .007)
    for s in (-1, 1):
        for i in range(4):
            box(skin, -.225 + i * .145, .52, s * (wide / 2 - .065), .14, .84, .024, .006)
        box(skin, .29, .52, s * (wide / 2 - .075), .05, .88, .07)
    box(trim, .3, .1, 0, .03, .14, wide - .23)
    box(trim, .3, .91, 0, .03, .08, wide - .23)
    for i in range(3):
        box(top, -.24 + i * .24, 1.0, 0, .237, .05, wide, .008)
    box(plain(0x241e19, .9), .0, .5, 0, .5, .8, wide - .16, 0)


def QuayBuyerCounter():
    """The buyer's counter with an open ledger, a cash box and a pencil jar."""
    counter(0x2f7672, 1.7)
    paper, ink = plain(0xe8e0c8, .8, 60, .0002, .25), plain(0x4f5560, .8, 20, .0001, .1)
    leather = plain(0x5b3524, .6, 60, .0006)
    box(leather, .08, 1.03, -.25, .36, .01, .5, .003)
    for s in (-1, 1):
        box(paper, .08, 1.044, -.25 + s * .117, .33, .02, .226, .004, (s * 3, "x"))
        for i in range(11):
            box(ink, -.05 + i * .025, 1.0555, -.25 + s * .117, .002, .002, .18, 0, (s * 3, "x"))
    tin = steel(0x33474a, .5, .6, name="cash box")
    box(tin, -.1, 1.11, .5, .25, .17, .33, .012)
    box(tin, -.1, 1.205, .5, .262, .03, .342, .01)
    tube(steel(None, .3, .4, True), [(-.1, 1.22, .43), (-.1, 1.25, .45), (-.1, 1.25, .55), (-.1, 1.22, .57)], .006, 6)
    box(steel(0xb08a3c, .3, .3, name="brass"), .03, 1.18, .5, .012, .05, .045, .003)
    turned(tin, (.1, 1.025, .22), [(.04, 0), (.042, .1), (.037, .1), (.037, .02)], 14)
    for i in range(3):
        rod(plain((OCHRE, RED, 0x2f6fa0)[i], .5, 9), (.1, 1.04, .22), (.1 + .03 * (i - 1), 1.2, .22 + .025 * (i % 2)), .004, n=6)


def QuayOutfitCounter():
    """The outfitter's counter with two pairs of boots, folded oilskins and gloves."""
    counter(0x7a5540, 2.2)
    for i, colour in ((0, 0x2f5d4c), (1, OCHRE)):
        rubber, sole = plain(colour, .32, 14, .0004, .55), plain(0x1d2022, .7, 40, .001)
        for s in (-1, 1):
            x, z = .02, -.45 + i * .62 + s * .085
            turned(rubber, (x - .045, 1.05, z), [(.05, 0), (.053, .06), (.056, .14), (.066, .28), (.069, .34), (.073, .342), (.073, .355), (.062, .355), (.055, .2)], 16)
            pts, faces, m = [], [], 12                       # foot
            for j, (dx, w, y) in enumerate(((-.095, .035, .03), (-.05, .05, .075), (.02, .05, .085), (.08, .05, .062), (.125, .043, .048), (.155, .02, .03))):
                for k in range(m):
                    t = k * math.tau / m
                    pts.append(at(x + dx, 1.05 + max(0, y * .5 + y * .62 * math.sin(t)), z + w * math.cos(t)))
            faces = [(j * m + k, j * m + (k + 1) % m, j * m + m + (k + 1) % m, j * m + m + k) for j in range(5) for k in range(m)]
            faces += [tuple(range(m)), tuple(range(5 * m, 6 * m))]
            mesh("foot", pts, faces, rubber, True)
            box(sole, x + .03, 1.035, z, .2, .02, .07, .01)
    for i, colour in enumerate((OCHRE, OCHRE, 0x2b6a67)):
        box(plain(colour, .38, 9, .003, .5), -.04, 1.05 + i * .046, .78, .34 - i * .015, .044, .3, .018, (i * 3 - 3, "y"))
    box(plain(0xd8622f, .7, 40, .001), .1, 1.2, .76, .09, .022, .19, .01, (12, "y"))


def QuayCoats():
    """Three oilskin jackets on pegs, .65 m apart. Origin: middle of the peg rail, wall to -x."""
    box(wood("z", light=0x9b8a73, dark=0x4d3f33), .02, .02, 0, .03, .12, 1.95)
    for i, colour in enumerate((OCHRE, RED, 0x2b6a67)):
        z0, cloth = (i - 1) * .65, plain(colour, .4, 7, .006, .6)
        rod(wood("x"), (.03, .03, z0), (.13, .05, z0), .013, n=8)
        rows = [(-.0, .05, .045), (-.05, .1, .06), (-.09, .19, .07), (-.2, .185, .085), (-.42, .19, .09), (-.62, .215, .1), (-.72, .225, .1)]
        pts, m = [], 20
        for y, w, d in rows:
            for k in range(m):
                t = k * math.tau / m
                fold = 1 + .1 * math.sin(5 * t + i) * min(1, -y * 2)
                pts.append(at(.1 + d * .8 * math.sin(t) * fold, y, z0 + w * math.cos(t) * fold))
        faces = [(j * m + k, j * m + (k + 1) % m, j * m + m + (k + 1) % m, j * m + m + k) for j in range(len(rows) - 1) for k in range(m)]
        mesh("coat", pts, faces, cloth, True).modifiers.new("t", "SOLIDIFY").thickness = .006
        for s in (-1, 1):
            tube(cloth, [(.1, -.11, z0 + s * .15), (.11, -.2, z0 + s * .235), (.12, -.4, z0 + s * .27), (.12, -.6, z0 + s * .265)], .055, 9)
        ring(cloth, (.1, -.02, z0), .062, .026, n=16, m=6)
        box(cloth, .182, -.4, z0, .012, .58, .045, .004)
        for k in range(4):
            turned(steel(None, .3, .4, True), (.187, -.18 - k * .14, z0), [(.009, 0), (.008, .004), (0, .005)], 8, "x")


def QuayGearStand():
    """Trestle with a net wound on a roller. Origin: deck under its middle. Solid: 2.6 x 1.2 x 1.1. The tub is a LineTub."""
    top, leg = wood("x", light=0xb49a78, dark=0x64503c), wood("y", light=0x9b856a, dark=0x4b3b2e)
    iron = steel(0x3f5558, .5, .8)
    for i in range(5):
        box(top, 0, .35, -.44 + i * .22, 2.6, .045, .214, .006)
    for s in (-1, 1):
        box(wood("z", light=0x9b856a, dark=0x4b3b2e), s * 1.1, .28, 0, .09, .09, 1.02)
        for k in (-1, 1):
            box(leg, s * 1.1, .14, k * .42, .09, .28, .09)
    for s in (-1, 1):
        box(iron, -.55 + s * .47, .62, 0, .035, .5, .22, .008)
        box(iron, -.55 + s * .47, .385, 0, .14, .02, .34, .004)
        turned(iron, (-.55 + s * .47, .75, 0), [(.06, -.03), (.06, .03)], 14, "x")
    rod(steel(None, .4, .6, True), (-1.15, .75, 0), (.05, .75, 0), .03)
    twine = netting(0x2f7d6c)
    prof = [(.03, -.42)] + [(.29 + .035 * math.sin(i * 2.1) + .012 * math.sin(i * 5.3), -.4 + i * .8 / 16) for i in range(17)] + [(.03, .42)]
    turned(twine, (-.55, .75, 0), prof, 26, "x")
    line = cord(0x2a5f86, .03)
    for i in range(4):
        ring(line, (-.86 + i * .2, .75, 0), .325 + .01 * (i % 2), .012, "x", 24, 5, wobble=.01)
    for i in range(7):                                       # corks along the head rope
        a = .5 + i * .32
        turned(plain(0xd97b2f, .7, 40, .001), (-.88 + i * .105, .75 + .345 * math.sin(a), .345 * math.cos(a) * -1),
               [(.016, -.045), (.036, -.03), (.04, 0), (.036, .03), (.016, .045)], 10, "x")


def netting(code):
    """Many layers of knotted twine, seen as a wound bundle."""
    p = Paint(f"net {code:x}")
    a, b = (p.x + p.z * .7 + p.y * .3) * 150, (p.x - p.z * .7 - p.y * .3) * 150
    bend = p.noise(9, detail=2) * 9
    mesh_ = (a + bend).op("SINE").high((b - bend).op("SINE")).ramp(.45, .95)
    colour = p.mix(p.gain(hue(code), .16), p.gain(hue(code), .75 + p.noise(5) * .7), mesh_)
    return p.done(p.mix(p.gain(colour, .4), colour, p.shade(.1).ramp(.1, .8)), .85, mesh_, .006)


def QuayBoatBoard():
    """Painted board with both boats for sale, drawn to one scale. Origin: deck under its middle, reading from +x."""
    face = wood("z", light=0xd8cfb9, paint=0xe9e2cf, worn=.28)
    post, frame = wood("y", light=0x9b856a, dark=0x4b3b2e), wood("z", paint=0x23615f, worn=.4)
    planks_ = [box(face, .015, .25 + i * .2145, 0, .03, .211, 2.36, .004) for i in range(8)]
    for s in (-1, 1):
        box(post, -.03, 1.01, s * 1.1, .09, 2.02, .1)
        box(wood("y", paint=0x23615f, worn=.4), .03, 1.0, s * 1.2, .06, 1.69, .06)
    for y in (.12, 1.88):
        box(frame, .03, y, 0, .06, .06, 2.46)
    zinc = steel(None, .3, .4, True)

    def drawing(code, low, size, heron):
        """One boat in cut and painted board. low: waterline. size: half length on the board."""
        hull = wood("z", paint=code, worn=.15)
        cut = [(-1, 0), (.96, 0), (1.16, .27 / size * 1), (.98, .2 / size), (.5, .165 / size), (-1, .155 / size)]
        n = len(cut)
        pts = [at(x, low + y * size, z * size) for x in (.028, .045) for z, y in cut]
        mesh("hull", pts, [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], hull)
        dark, white = plain(0x20282a, .6, 20, .0002, .2, "decal"), wood("z", paint=0xf4efe0, worn=.1)
        box(white, .037, low + .245, size * (.42 if heron else .25), .016, .18, size * .5, .003)
        box(dark, .039, low + .29, size * (.45 if heron else .28), .016, .06, size * .4, .002)
        box(white, .037, low + .175, 0, .02, .014, size * 1.9, .002)
        rod(dark, (.04, low + .33, size * .35), (.04, low + .33 + size * .42, size * .35), .008, n=6)
        rod(dark, (.04, low + .3 + size * .3, size * .35), (.04, low + .2, -size * .7), .005, n=5)
        rod(dark, (.04, low + .16, -size * .62), (.04, low + .32, -size * .62), .008, n=5)
        for k in range(9):
            box(wood("z", paint=0x2f6fa0, worn=.2), .034, low - .035 + .008 * (k % 2), -.96 + k * .24, .012, .022, .23, .003)
        for q in (-.7, .75):
            turned(zinc, (.045, low + .09, q * size), [(.007, 0), (0, .003)], 6, "x")
        words("BLUE HERON" if heron else "TIN MINNOW", 0x20282a, planks_, low - .115, 0, .075, worn=.1)
    drawing(0xb23a2a, 1.38, .5, False)
    drawing(0x2b7a9a, .52, .86, True)


def QuayLadder():
    """Rescue ladder up the quay's face. Origin: the water under it."""
    coat = steel(0xe0a02c, .4, .7, name="ladder")
    iron = steel(None, .8, .9)
    for s in (-1, 1):
        z = s * .24
        tube(coat, [(0, -1.1, z), (0, 1.35, z), (-.03, 1.52, z), (-.12, 1.61, z), (-.24, 1.6, z), (-.33, 1.5, z), (-.35, 1.34, z), (-.35, .72, z)], .028, 9)
        turned(iron, (-.35, .705, z), [(.07, 0), (.07, .012), (.028, .014)], 12)
        for y in (.05, .5):
            box(iron, -.06, y, z, .12, .05, .012, .003)
    for i in range(9):
        y = -.95 + i * .245
        rod(coat, (0, y, -.24), (0, y, .24), .02, n=8)


def QuayGangway():
    """.8 m of gangway, 2.7 m wide, with a yellow edge on one side. Origin: its middle at the water. Top at .75."""
    rng = random.Random(12)
    face, beam, nail = wood("z", **DECK), wood("x", wet=-.2, **PILE), steel(None, .9, .8)
    edge = wood("z", light=0xb0a28d, paint=OCHRE, worn=.55)
    for i in range(5):
        x = -.32 + i * .16
        lift = rng.uniform(-.003, .001)
        box(face, x, .722 + lift, .06, .151, .052, 2.58, .005, (rng.uniform(-.1, .1), "z"))
        box(edge, x, .7225 + lift, -1.29, .151, .053, .118, .005)
        for z in (-1.1, 0, 1.1):
            for s in (-.04, .04):
                turned(nail, (x + s, .7475 + lift, z), [(.0085, 0), (.007, .0016)], 6)
    for s in (-1, 1):
        box(beam, 0, .59, s * 1.1, .8, .21, .14, .01)


def QuayPile():
    """Pile under a gangway. Origin: the water line."""
    turned(wood("y", wet=.12, **PILE), (0, -1.6, 0), [(.13, 0), (.125, 2.1)], 14)
    turned(steel(None, .8, .9), (0, .3, 0), [(.128, 0), (.136, .002), (.136, .05), (.128, .052)], 14)


def QuayApron():
    """3.4 m of boards between the decking and the pack house wall, .97 m wide. Origin: its middle at the water."""
    face, nail, rng = wood("z", **DECK), steel(None, .9, .8), random.Random(21)
    for i in range(4):
        lift, cut = rng.uniform(-.003, .001), rng.uniform(-.9, .9)
        for a, b in ((-1.7, cut - .003), (cut + .003, 1.7)):
            box(face, -.364 + i * .2427, .674 + lift, (a + b) / 2, .234, .052, b - a - .004, .005)
            for z in (a + .06, (a + b) / 2, b - .06):
                for s in (-.07, .07):
                    turned(nail, (-.364 + i * .2427 + s, .7 + lift, z), [(.0085, 0), (.007, .0016)], 6)


def crate(x, y, z, turn, code):
    """Blue plastic fish box, .6 x .36 x .78 outside. x, y, z: middle of its base. turn: degrees."""
    skin, dark = plain(code, .5, 26, .0008, .55), plain(0x18384a, .7, 20, .0006, .6)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def put_(m, dx, dy, dz, w, h, d, r=.008):
        box(m, x + dx * c + dz * s, y + dy, z - dx * s + dz * c, w, h, d, r, (turn, "y"))
    put_(skin, 0, .02, 0, .5, .04, .68)
    for q in (-1, 1):
        put_(skin, q * .262, .18, 0, .022, .33, .72)
        put_(skin, 0, .18, q * .352, .52, .33, .022)
        put_(skin, q * .282, .335, 0, .05, .045, .79, .01)   # rolled rim
        put_(skin, 0, .335, q * .369, .5, .043, .05, .01)
        put_(skin, q * .276, .23, 0, .02, .02, .7, .004)     # ribs
        for k in (-.3, -.1, .1, .3):
            put_(skin, q * .277, .13, k, .018, .2, .022, .004)
        for k in (-.16, 0, .16):
            put_(skin, k, .13, q * .366, .022, .2, .018, .004)
        put_(dark, 0, .275, q * .365, .17, .035, .008, .003) # hand holes
    put_(plain(0xe3dfd0, .6, 30, .0003, .4), .289, .285, 0, .006, .055, .16, 0)                      # label


def QuayCrates():
    """Four empty fish boxes, nested upright. Origin: deck under the middle."""
    for i in range(4):
        crate((i * 7 % 3 - 1) * .006, i * .315, 0, (0, 1.6, -1.2, .9)[i], (0x2b7dac, 0x2673a0, 0x2f82ab, 0x2a789f)[i])


def QuayCratesFull():
    """Pallet with two stacks of full, iced boxes. Origin: deck under the middle."""
    QuayPallet()
    ice, rng = plain(0xdce8ea, .32, 24, .01, .3), random.Random(3)
    for k, high in ((-1, 5), (1, 4)):
        for i in range(high):
            crate(k * .38 - .05, .142 + i * .315, 0, rng.uniform(-1.8, 1.8), (0x2b7dac, 0x2673a0, 0x2f82ab)[(i + k) % 3])
        top = .142 + high * .315
        pts, n = [], 7
        for a in range(n):
            for b in range(n):
                edge = min(a, b, n - 1 - a, n - 1 - b)
                pts.append(at(k * .38 - .05 + (a / 6 - .5) * .5, top - .05 + (rng.uniform(.0, .05) + .02 if edge else -.02), (b / 6 - .5) * .68))
        mesh("ice", pts, [(a * n + b, a * n + b + 1, a * n + n + b + 1, a * n + n + b) for a in range(n - 1) for b in range(n - 1)], ice)


def QuayTrap():
    """Wooden lobster trap with a round top, light enough to stack. .56 wide, .92 long, .38 high. Origin: under its middle."""
    lath, sill = wood("z", light=0xb09b7d, dark=0x5b4a39), wood("x", light=0x9b866a, dark=0x4b3b2e)
    bow, twine = wood("x", light=0xa48f72, dark=0x54432f), netting(0x3a5f58)
    arch = [(.255 * math.cos(i * math.pi / 8), .1 + .265 * math.sin(i * math.pi / 8)) for i in range(9)]
    for z in (-.42, 0, .42):
        box(sill, 0, .03, z, .55, .045, .05)
        tube(bow, [(.255, .04, z)] + [(x, y, z) for x, y in arch] + [(-.255, .04, z)], .014, 5)
    for i in range(6):
        box(lath, -.23 + i * .092, .06, 0, .045, .014, .92, .003)
    for i in range(9):
        t = (i + .5) * math.pi / 9
        x, y = .272 * math.cos(t), .1 + .282 * math.sin(t)
        box(lath, x, y, 0, .013, .05, .92, .003, (math.degrees(t), "z"))
    for s in (-1, 1):
        box(lath, s * .272, .065, 0, .013, .045, .92, .003)
        n = [at(x * .97, y * .98, s * .41) for x, y in arch] + [at(-.25, .05, s * .41), at(.25, .05, s * .41), at(0, .2, s * .24)]
        mesh("head", n, [(i, (i + 1) % 11, 11) for i in range(11)], twine)
        ring(cord(0xc0aa7d, .03), (0, .2, s * .3), .075, .008, "z", 12, 5)
    box(plain(0xd5ccb5, .8, 40), .0, .3, .12, .16, .12, .1, .012)       # bait bag
    tube(cord(0xc7ab78, .04), [(.2, .33, -.3), (.1, .4, -.2), (-.05, .392, -.05), (-.12, .395, .15), (.02, .4, .27), (.13, .375, .18)], .009, 5)


def QuayHook():
    """Hook block hanging from the crane. Origin: the top of the weight. Hangs 2.9 m."""
    coat, iron = steel(0xd98f2b, .55, .8, name="crane"), steel(None, .7, .9)
    wire = steel(None, .3, .4, True, name="wire")
    turned(coat, (0, -.3, 0), [(.02, 0), (.09, .03), (.135, .1), (.135, .17), (.09, .24), (.03, .28), (.03, .32), (0, .33)], 20)
    rod(wire, (0, -.28, 0), (0, -2.45, 0), .009, n=5)
    turned(iron, (0, -2.55, 0), [(.018, 0), (.03, .02), (.03, .08), (.014, .11)], 10)
    tube(iron, [(0, -2.54, 0), (0, -2.62, .01), (0, -2.68, .05), (0, -2.76, .06), (0, -2.83, .01), (0, -2.82, -.06), (0, -2.75, -.085)], .018, 8)
    line = cord(0xd98f2b, .05)
    tube(line, [(0, -2.8, -.01), (.01, -2.95, -.09), (0, -3.05, -.03), (0, -3.05, .06), (-.01, -2.95, .1), (0, -2.8, .01)], .014, 6)


# ---------------------------------------------------------------- around the quay

def striped(base, code, bands):
    """A copy of a finished surface with level bands painted flat into its colour. It adds no geometry.

    base: the surface. code: paint colour. bands: (low, high) heights in metres above the origin of the whole model, for a box() too.
    """
    name = f"{base.name} striped {code:x} {bands}"[:60]
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name, base)
    slot = p.shader.inputs["Base Color"]
    under = Value(p.t, slot.links[0].from_socket)
    colour = p.gain(hue(code), .8 + p.noise(5, own=False, detail=6) * .34)
    height = p.z + (p.noise(30, own=False) - .5) * .004      # brushed edge
    worn = p.noise(9, own=False, detail=9).ramp(.70, .64)    # 1 where the paint still holds
    on = under
    for low, high in bands:
        on = p.mix(on, colour, height.op("GREATER_THAN", low) * height.op("LESS_THAN", high) * worn)
    put(p.t, slot, on)
    Paint.made[name] = p.m
    return p.m


def marker(coat, band):
    """Moored can buoy at a corner of the berth. Origin: the water. Lamp at 1.65."""
    skin, iron = steel(coat, .32, .8, rough=.5, name="marker"), steel(None, .75, .9)
    turned(striped(skin, band, ((.8, 1.04),)), (0, -.72, 0), [(.3, 0), (.37, .05), (.385, .12), (.385, 1.0), (.37, 1.02), (.37, 1.05), (.385, 1.07), (.385, 1.76)], 28)
    turned(skin, (0, 1.04, 0), [(.385, 0), (.385, .3), (.36, .35), (.2, .38), (0, .385)], 28)
    turned(plain(0x3c4425, .9, 50, .004), (0, -.03, 0), [(.386, 0), (.394, .03), (.392, .1), (.386, .14)], 28)     # weed at the water line
    for i in range(3):                                       # cage round the lamp
        t = i * math.tau / 3
        c, s = math.cos(t), math.sin(t)
        tube(iron, [(.2 * c, 1.41, .2 * s), (.17 * c, 1.62, .17 * s), (.08 * c, 1.79, .08 * s), (0, 1.81, 0)], .012, 6)
    turned(iron, (0, 1.42, 0), [(.12, 0), (.12, .05), (.09, .07)], 16)
    turned(plain(0xffdf9a, .15, 5, .0001, .1), (0, 1.49, 0), [(.075, 0), (.085, .06), (.08, .14), (.05, .2), (0, .215)], 16)
    for s in (-1, 1):                                        # lifting eyes
        tube(iron, [(s * .26, 1.4, -.05), (s * .27, 1.48, -.035), (s * .27, 1.5, 0), (s * .27, 1.48, .035), (s * .26, 1.4, .05)], .014, 6)


def BerthMarkerRed():
    marker(0xc23a2a, 0xe9e2cf)


def BerthMarkerGreen():
    marker(0x1d7d62, 0xe9e2cf)


def MossBoat():
    """Moss, the wooden seiner beside the quay. 10 m long. Origin: water line amidships, bow to +z."""
    rng = random.Random(31)

    def rib(z, y):
        """Point on the starboard side. y: height between keel and rail, 0 to 1 by strake."""
        bow, stern = max(0, (z - .6) / 4.42), max(0, (-z - 3) / 1.98)
        beam = 1.95 - .21 * stern ** 2 - 1.89 * bow ** 2.8   # half width at this station, full enough to hold the wheelhouse corners
        lift = .61 * bow ** 2 + .092 * stern                 # sheer
        fill = .68 + .33 * min(1, max(0, (y + 1) / 1.9)) ** .6
        return beam * fill, y + max(0, y) * lift

    def band(material, low, high, rows, out=0.0, way=1):
        """Skin both sides between two heights with overlapping strakes. out: metres proud of the hull. way: 1 seen from outside, -1 from the deck."""
        for r in range(rows):
            a, b = low + (high - low) * r / rows, low + (high - low) * (r + 1) / rows
            for side in (-1, 1):
                pts, n = [], 41
                for j in range(n):
                    z = -4.98 + j * .25
                    for y, o in ((a, .014 + out), (b, .002 + out)):
                        x, h = rib(z, y)
                        pts.append(at(side * (x + o), h, z))
                mesh("strake", pts, [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) for j in range(n - 1)], material, True, (side * way, 0, 0))
        for z, end in ((-4.98, -1), (5.02, 1)):              # close the stern and the narrow bow. end: way it faces
            (x0, y0), (x1, y1) = rib(z, low), rib(z, high)
            x0, x1, z = x0 + out, x1 + out, z + end * out
            mesh("end", [at(-x0, y0, z), at(x0, y0, z), at(x1, y1, z), at(-x1, y1, z)], [(0, 1, 2, 3)], material, out=(0, 0, end * way))
    band(wood("z", paint=0x4a2620, worn=.35), -1, .02, 3)
    band(wood("z", paint=0x20584d, worn=.22), .02, .84, 5)
    band(wood("z", paint=WHITE, worn=.3), .84, .94, 1)
    band(wood("z", paint=0x2a6a5c, worn=.3), .94, 1.225, 2)
    band(wood("z", paint=WHITE, worn=.35), .5, 1.225, 3, -.05, -1)               # inside of the bulwark
    cap, deck = wood("z", light=0xb58f62, dark=0x5f452e, rough=.6), wood("z", **DECK)
    guard = wood("z", **PILE)
    for side in (-1, 1):
        for y, r, m in ((.89, .045, guard), (1.235, .05, cap)):
            tube(m, [(side * (rib(-4.98 + k * .5, y)[0] + (.02 if m is guard else -.03)), rib(-4.98 + k * .5, y)[1], -4.98 + k * .5) for k in range(21)], r, 6)
    box(cap, 0, 1.36, -4.96, 3.45, .06, .12)
    for i in range(17):                                      # deck planks, narrower toward the bow
        x, w = -1.72 + i * .215, .207
        far = max(q for q in [-4.9 + k * .1 for k in range(100)] if rib(q, .9)[0] - .06 > abs(x) + w / 2) if abs(x) < 1.75 else 1
        box(deck, x, .9, (-4.93 + far) / 2, w, .04, far + 4.93, 0)
    house, trim = wood("y", paint=0xece5d3, worn=.22), wood("z", paint=0x2b7a76, worn=.3)
    sides = []                                               # boards that carry the name
    for s in (-1, 1):                                        # wheelhouse, z -.55 to 2.67
        sides += [box(house, s * 1.6, 1.45, -.44 + i * .19, .04, 1.1, .186, .005) for i in range(17)]
        for i in range(16):
            box(house, -1.5 + i * .2, 1.45, 1.06 + s * 1.6, .196, 1.1, .04, .005)
        for i in range(4):
            box(house, s * 1.6, 2.55, -.5 + i * 1.04, .06, 1.15, .13)
            box(house, -1.55 + i * 1.033, 2.55, 1.06 + s * 1.6, .13, 1.15, .06)
        for i in range(3):
            box(glass(), s * 1.6, 2.5, .02 + i * 1.04, .02, .98, .93, 0)
            box(glass(), -1.033 + i * 1.033, 2.5, 1.06 + s * 1.6, .92, .98, .02, 0)
        box(trim, s * 1.62, 2.0, 1.06, .07, .08, 3.3)
        box(wood("x", paint=0x2b7a76, worn=.3), 0, 2.0, 1.06 + s * 1.62, 3.3, .08, .07)
        box(house, s * 1.6, 3.05, 1.06, .07, .18, 3.28)
        box(house, 0, 3.05, 1.06 + s * 1.6, 3.28, .18, .07)
    box(steel(0x2b7a76, .4, .8, name="house top"), 0, 3.2, 1.06, 3.6, .12, 3.85, .03)
    box(wood("y", paint=0x2b7a76, worn=.35), .8, 1.75, -.57, .75, 1.7, .05)     # door aft
    turned(steel(0xb08a3c, .3, .3, name="brass"), (1.08, 1.7, -.6), [(.03, -.02), (.04, 0), (.03, .02)], 10, "z")
    iron, zinc, white = steel(None, .7, .9), steel(None, .35, .6, True), plain(0xe6e3d8, .35, 12, .0003, .4)
    turned(white, (-.83, 3.27, 1.3), [(.12, 0), (.1, .3), (.3, .33), (.33, .4), (.33, .58), (.28, .64), (0, .67)], 24)             # radar
    turned(white, (.85, 3.5, .5), [(.02, -.42), (.24, -.4), (.26, 0), (.24, .4), (.02, .42)], 18, "z")                           # life raft
    for z in (.25, .75):
        box(iron, .85, 3.36, z, .5, .2, .05, .004)
    mast = wood("y", light=0xb58f62, dark=0x5f452e, rough=.6)
    turned(mast, (0, 3.2, 1), [(.11, 0), (.055, 4.6), (0, 4.62)], 14)
    rod(wood("x", light=0xb58f62, dark=0x5f452e), (-1.71, 6, 1), (1.71, 6, 1), .05, n=10)
    turned(white, (0, 7.8, 1), [(.06, 0), (.08, .05), (.08, .2), (0, .25)], 12)
    wire = steel(None, .3, .4, True, name="wire")
    for s in (-1, 1):
        for a, b in (((0, 6.9, 1), (s * 1.56, 6, 1)), ((s * 1.56, 6, 1), (s * 1.85, 1.3, -3.65)), ((0, 7.28, 1), (1.7 * s, 1.3, -4.83)),
                     ((0, 7, 1), (s * 1.7, 3.27, .2))):
            rod(wire, a, b, .011, n=5)
        lamp = steel(0x2b2f31, .4, .6, name="side light")
        box(lamp, s * 1.66, 3.42, 2.58, .16, .26, .3)
        box(plain(0x1f8f5f if s > 0 else 0xc2362a, .2, 6, .0002, .1), s * 1.745, 3.42, 2.62, .03, .16, .18, .02)
        tube(zinc, [(s * (rib(z, 1.2)[0] - .08), rib(z, 1.2)[1] + .5, z) for z in [2.9 + k * .3 for k in range(8)]], .02, 6)     # bow rail
        for k in range(0, 8, 2):
            z = 2.9 + k * .3
            x, y = rib(z, 1.2)
            rod(zinc, (s * (x - .08), y, z), (s * (x - .08), y + .5, z), .016, n=6)
        for i in range(3):                                   # fenders on lanyards
            z = -1.3 + .6 * i
            rod(cord(0xc7ab78), (s * 2.03, 1.27, z), (s * 2.06, .98, z), .011, n=5)
            turned(plain((0xd8622f, 0xe4dfcf, 0xe4dfcf)[i], .4, 14, .0008), (s * 2.1, .38, z), [(.02, 0), (.1, .06), (.13, .16), (.13, .44), (.1, .54), (.035, .6), (.03, .64), (0, .65)], 14)
        rod(cord(0xc7ab78), (-1.85, 1.28, s * 4), (-2.4, 1.38, s * 5.8), .02, n=7)
    rod(wire, (0, 7.25, 1), (0, 1.95, 4.95), .011, n=5)
    gantry = steel(0xd98f2b, .45, .75, name="crane")
    for s in (-1, 1):                                        # stern gantry
        rod(gantry, (s * 1.53, .9, -2.6), (s * 1.53, 4.55, -2.6), .07, n=12)
    rod(gantry, (-1.6, 4.55, -2.6), (1.6, 4.55, -2.6), .07, n=12)
    box(cap, 0, 1.02, -1.55, 1.3, .24, 1.1)                  # fish hatch
    for i in range(6):
        box(deck, -.55 + i * .22, 1.16, -1.55, .212, .05, 1.14)
    twine = netting(0x3a7a55)
    for i in range(9):                                       # seine flaked down at the stern
        turned(twine, (rng.uniform(-.75, .75), .9, rng.uniform(-4.3, -3.6)),
               [(rng.uniform(.4, .55), 0), (.5, .1), (.36, rng.uniform(.2, .32)), (.12, .38), (0, .4)], 14)
    for i in range(12):
        t = i * .5
        turned(plain(0xd97b2f, .7, 40, .001), (.95 * math.cos(t), 1.12 + .1 * math.sin(i * 2), -3.95 + .5 * math.sin(t)),
               [(.016, -.05), (.05, -.03), (.055, 0), (.05, .03), (.016, .05)], 9, "x")
    for text, y, h in (("MOSS", 1.76, .27), ("GULL INLET", 1.5, .12)):          # name on both sides, and under it her port
        words(text, 0x20282a, sides, y, 1.06, h, worn=.1, both=True)


def MossSling():
    """Six fish boxes on a cargo board, hanging under the gantry. Origin: water line amidships of Moss."""
    line = cord(0xb9a883, .04)
    for i in range(7):
        box(wood("x", light=0xb49a78, dark=0x6a5540), 0, 1.2, -2.94 + i * .115, 2.1, .04, .108, .004)
    for i in range(3):
        for j in range(2):
            crate(-.66 + i * .66, 1.225 + j * .315, -2.6, (i - 1) * 1.5, (0x2b7dac, 0x2673a0, 0x2f82ab)[(i + j) % 3])
    for s in (-1, 1):
        for k in (-1, 1):
            rod(line, (0, 2.85, -2.6), (s * 1.0, 1.23, -2.6 + k * .34), .014, n=6)
    rod(steel(None, .3, .4, True, name="wire"), (0, 2.85, -2.6), (0, 4.5, -2.6), .011, n=5)
    turned(steel(None, .7, .9), (0, 2.78, -2.6), [(.03, 0), (.06, .04), (.06, .12), (.03, .16)], 10)


def laps(name, code, pitch, worn=.3, tab=.6, deep=.012, under=0x8d8373):
    """Siding, roof shingles or brick in level courses, drawn in the texture so a whole wall stays one face.

    code: colour. pitch: height of one course in metres. worn: how much colour is gone, 0 to 1.
    tab: patches of tone per metre along a course. deep: metres the lower edge of a course stands out. under: colour below the coat.
    """
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    step = (p.z * (1 / pitch)).op("FRACT")                   # 0 at a course's lower edge, 1 at its top
    tone = p.noise(tab, tab, 1 / pitch, detail=2, own=False)
    cloud = p.noise(.5, own=False, detail=7)
    run = p.noise(7, 7, .35, own=False, detail=5)            # rain streaks
    lost = p.noise(5, 5, 22, own=False, detail=6) * .6 + cloud * .4
    gone = lost.ramp(.80 - worn * .5, .86 - worn * .5)
    colour = p.gain(hue(code), .66 + tone * .42 + cloud * .26)
    colour = p.mix(colour, p.gain(hue(under), .6 + tone * .8), gone * .8)
    colour = p.gain(colour, 1 - run.ramp(.5, .8) * .22)
    colour = p.gain(colour, .42 + step.ramp(1, .74) * .58)   # shadow under the course above
    colour = p.mix(p.gain(colour, .5), colour, p.shade(.3).ramp(.2, .8))
    return p.done(colour, .82 - (1 - gone) * .12, 1 - step + tone * .15, deep)


def sash(x, y, z, wide, high, depth, turn=0):
    """Framed window with two sashes standing depth metres out from a wall. x, y, z: middle, on the wall.
    turn: degrees the wall is turned from facing +x."""
    trim, c, s = plain(0xe8e1cf, .8, 20, .001, .4, "trim"), math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def bar(m, out, up, along, thick, h, w):
        """out, up, along: from the window's middle. thick, h, w: size the same way."""
        box(m, x + c * out - s * along, y + up, z + s * out + c * along,
            thick if c * c > .5 else w, h, w if c * c > .5 else thick, 0)
    bar(glass(), depth * .3, 0, 0, depth * .6, high, wide)
    for k in (-1, 1):
        bar(trim, depth / 2, 0, k * (wide / 2 + .06), depth, high, .13)
        bar(trim, depth / 2, k * (high / 2 + .06), 0, depth + (.1 if k < 0 else .04), .13, wide + (.42 if k < 0 else .32))
    bar(trim, depth * .34, 0, 0, depth * .68, .06, wide)
    bar(trim, depth * .33, 0, 0, depth * .66, high, .035)


def house(coat, roof, tall, porch=None, worn=.48):
    """Village house 8 wide (north), 9 deep (east), front to +x. Origin: floor, middle. The game stretches it to each plot.

    coat, roof: colours. tall: 7.2 m to the eaves with dormers for some, else 5.5. porch: canopy colour or None.
    The windows' heights and spacing match the lit panes InletArt.Village puts in front of them.
    """
    w, d, h = 8.0, 9.0, 7.2 if tall else 5.5                 # width, depth, height to the eaves
    r = w * .31                                              # rise of the gable
    wall, trim = laps(f"wall {coat:x}", coat, .17, worn), plain(0xe8e1cf, .8, 20, .001, .4, "trim")
    top = laps(f"roof {roof:x}", roof, .13, .12, 3, .01, 0x6d6a60)
    iron = steel(0x2b3236, .4, .7, name="gutter")
    for s in (-1, 1):
        x = s * d / 2
        mesh("gable", [at(x, 0, -w / 2), at(x, 0, w / 2), at(x, h, w / 2), at(x, h + r, 0), at(x, h, -w / 2)], [(0, 1, 2, 3, 4)], wall, out=(s, 0, 0))
        mesh("side", [at(-d / 2, 0, s * w / 2), at(d / 2, 0, s * w / 2), at(d / 2, h, s * w / 2), at(-d / 2, h, s * w / 2)], [(0, 1, 2, 3)], wall, out=(0, 0, s))
        for k in (-1, 1):                                    # corner boards
            box(trim, x, h / 2, k * w / 2, .2, h, .2, 0)
    slope, out = math.degrees(math.atan2(r, w / 2)), .32     # out: how far the eaves reach
    long_ = math.hypot(w / 2 + out, r * (w / 2 + out) / (w / 2))
    fall = r * (w / 2 + out) / (w / 2)
    for s in (-1, 1):
        mid = (h + r - fall / 2 + .07, s * (w / 2 + out) / 2)
        box(top, 0, mid[0], mid[1], d + .6, .1, long_, 0, (s * slope, "x"))
        for x in (-1, 1):                                    # barge boards
            box(trim, x * (d / 2 + .29), mid[0] - .13, mid[1], .06, .26, long_, 0, (s * slope, "x"))
        rod(iron, (-d / 2 - .3, h - .2, s * (w / 2 + out + .05)), (d / 2 + .3, h - .2, s * (w / 2 + out + .05)), .07, n=6)
        tube(iron, [(d / 2 - .25, h - .22, s * (w / 2 + out)), (d / 2 - .25, h - .5, s * (w / 2 + .1)), (d / 2 - .25, .1, s * (w / 2 + .1))], .045, 6)
    box(top, 0, h + r + .13, 0, d + .62, .06, .34, 0)
    brick = laps("brick", 0x9a5140, .075, .25, 8, .006, 0xb9ab98)
    box(brick, -d * .26, h + r, 1, .74, 2, .74, 0)
    box(brick, -d * .26, h + r + .93, 1, .9, .16, .9, 0)
    for k in (-.17, .17):
        turned(plain(0xa8603f, .8, 20), (-d * .26 + k, h + r + 1, 1), [(.12, 0), (.1, .32), (.13, .34), (.09, .35)], 10)
    for y in (h * .24, h * .64):
        for s in (-1, 1):
            sash(d / 2, y, s * w * .26, 1.02, 1.24, .22)
            for i in (-1, 0, 1):
                sash(i * d * .3, y, s * w / 2, 1.0, 1.24, .12, s * 90)
    sash(d / 2, h + .65, 0, .8, .95, .16)
    door = wood("y", paint={0x2b7a76: 0xa8402e}.get(porch, 0x2b6662), worn=.25)
    box(trim, d / 2 + .05, 1.16, 0, .12, 2.36, 1.42, 0)
    box(door, d / 2 + .1, 1.08, 0, .06, 2.12, 1.06, 0)
    for y, t in ((.55, .7), (1.05, .1)):
        box(door, d / 2 + .14, y, 0, .03, t, .8, 0)
    box(glass(), d / 2 + .135, 1.6, 0, .02, .74, .74, 0)
    turned(steel(0xb08a3c, .3, .3, name="brass"), (d / 2 + .14, 1.05, .43), [(.03, 0), (.045, .04), (0, .07)], 8, "x")
    if porch is None:
        box(wood("z", **DECK), d / 2 + .4, .1, 0, .8, .2, 1.9, 0)
    else:
        reach = 1.75                                         # depth of the porch
        for i in range(9):
            box(wood("z", **DECK), d / 2 + .1 + i * .2, .1, 0, .19, .2, w * .91, 0)
        box(steel(porch, .4, .9, name="canopy"), d / 2 + 1, 2.66, 0, 2.04, .07, w * .93, 0, (-9.5, "z"))
        for i in range(18):                                  # standing seams
            box(steel(porch, .4, .9, name="canopy"), d / 2 + 1, 2.71, (i - 8.5) * w * .0545, 2.04, .05, .03, 0, (-9.5, "z"))
        box(trim, d / 2 + reach - .1, 2.44, 0, .1, .16, w * .91, 0)
        for i in (-2, -1, 1, 2):
            z = i * w * .216
            box(trim, d / 2 + reach - .1, 1.22, z, .12, 2.42, .12, 0)
            box(trim, d / 2 + reach - .32, 2.2, z, .5, .06, .06, 0, (40, "z"))
        for s in (-1, 1):
            box(trim, d / 2 + reach - .1, 1.0, s * w * .324, .09, .07, w * .216, 0)
            box(trim, d / 2 + reach - .1, .34, s * w * .324, .06, .06, w * .216, 0)
            for i in range(9):
                box(trim, d / 2 + reach - .1, .67, s * w * (.24 + i * .021), .035, .62, .035, 0)
    if tall and porch == 0x2b7a76:                           # dormers on the north slope, where the plain houses have them
        for s in (-1, 1):
            x, y, z = s * d * .25, h + .76, w * .28
            box(wall, x, y, z, 1.75, 1.82, 1.85, 0)
            sash(x, y + .1, z + .925, .9, 1.12, .12, 90)
            box(top, x, h + 1.74, z, 2.12, .12, 2.25, 0)
            box(trim, x, h + 1.65, z, 1.95, .08, 2.05, 0)


CEDAR, SLATE, REDS = 0x85796a, 0x5f7078, 0x97483a            # siding colours, the same in InletArt.Village.Homes


def HouseLowRed():
    house(REDS, 0x465358, False, 0x2b7a76)


def HouseLowCedar():
    house(CEDAR, 0x334349, False, None, .7)


def HouseLowSlate():
    house(SLATE, 0x7f4433, False, 0x933f2e)


def HouseLowPale():
    house(0xb39b6c, 0x465358, False, 0x2b7a76)


def HouseTallRed():
    house(REDS, 0x465358, True, 0x2b7a76)


def HouseTallCedar():
    house(CEDAR, 0x334349, True, None, .7)


def HouseTallSlate():
    house(SLATE, 0x7f4433, True, 0x933f2e)


def HouseTallPale():
    house(0xdcd5bf, 0x465358, True, 0x2b7a76)


def Lighthouse():
    """Needle Point light. Origin: the water under its middle. Tower from 2 to 12 m, lantern lit at 13.2 by the game."""
    white, iron = steel(0xe9e4d6, .2, .55, rough=.6, name="tower"), steel(0x2b3236, .35, .7, name="iron")
    stone = laps("stone", 0x8f897c, .32, .1, 1.6, .02)
    wide = lambda y: 2.1 - .74 * (y - 2) / 10                # radius of the tower at height y
    turned(stone, (0, 0, 0), [(2.45, 1.6), (2.45, 2.42), (2.3, 2.5), (0, 2.5)], 32)
    turned(white, (0, 0, 0), [(wide(2.4), 2.4)] + [q for y in (4.4, 6.4, 8.4, 10.4) for q in ((wide(y), y - .03), (wide(y) + .03, y - .02), (wide(y) + .03, y + .02), (wide(y), y + .03))]
           + [(wide(11.6), 11.6)], 36)
    turned(iron, (0, 0, 0), [(1.4, 11.55), (1.5, 11.75), (1.9, 12.05), (2.0, 12.08), (2.0, 12.2), (0, 12.2)], 32)
    for i in range(16):                                      # brackets, gallery posts
        t = i * math.tau / 16
        c, s = math.cos(t), math.sin(t)
        rod(iron, (1.4 * c, 11.3, 1.4 * s), (1.86 * c, 12.06, 1.86 * s), .045, n=5)
        rod(iron, (1.9 * c, 12.2, 1.9 * s), (1.9 * c, 13.2, 1.9 * s), .03, n=6)
    for y in (12.55, 12.88, 13.2):
        tube(iron, [(1.9 * math.cos(i * math.tau / 32), y, 1.9 * math.sin(i * math.tau / 32)) for i in range(32)], .026 if y < 13 else .04, 6, True)
    turned(iron, (0, 0, 0), [(1.2, 12.2), (1.2, 12.72), (0, 12.72)], 24)
    turned(glass(), (0, 0, 0), [(1.1, 12.7), (1.1, 13.86)], 24)
    for i in range(12):
        t = i * math.tau / 12
        c, s = math.cos(t), math.sin(t)
        rod(iron, (1.19 * c, 12.7, 1.19 * s), (1.19 * c, 13.86, 1.19 * s), .028, n=5)
    turned(iron, (0, 0, 0), [(1.2, 13.8), (1.5, 13.84), (1.5, 13.92), (1.1, 14.3), (.45, 14.68), (.2, 14.74), (.22, 14.9), (.14, 15.02), (0, 15.05)], 28)
    rod(iron, (0, 15, 0), (0, 15.8, 0), .025, n=6)
    for k in range(4):                                       # windows up the tower
        t = k * math.tau / 4
        for y in (5, 7.4, 9.8):
            if k == 0 and y == 5:
                continue                                     # the door is under this one
            sash(math.cos(t) * (wide(y) - .1), y, math.sin(t) * (wide(y) - .1), .46, .82, .24, k * 90)
    box(white, 2.0, 3.65, 0, .5, 2.3, 1.36, .02)             # door, facing the harbour
    leaf = wood("y", paint=0xa8402e, worn=.3)
    for i in range(5):
        box(leaf, 2.27, 3.55, (i - 2) * .19, .05, 1.96, .185, .004)
    for y in (2.95, 4.1):
        box(steel(None, .7, .8), 2.305, y, -.1, .012, .06, .7, 0)
    for i in range(3):
        box(stone, 2.55 + i * .28, 2.4 - i * .16, 0, .3, .32, 1.5, .01)


def LightStore():
    """Keeper's store beside the light, 5.3 wide, 7 deep, 3.3 to the eaves, front to +x. Origin: floor, middle."""
    wall, trim = laps("wall store", 0xa8392c, .17, .3), plain(0xe8e1cf, .8, 20, .001, .4, "trim")
    top, w, d, h = laps("roof store", 0x7c3a2e, .13, .15, 3, .01, 0x6d6a60), 5.3, 7.0, 3.3
    r = w * .31                                              # rise of the gable
    for s in (-1, 1):
        x = s * d / 2
        mesh("gable", [at(x, 0, -w / 2), at(x, 0, w / 2), at(x, h, w / 2), at(x, h + r, 0), at(x, h, -w / 2)], [(0, 1, 2, 3, 4)], wall, out=(s, 0, 0))
        mesh("side", [at(-d / 2, 0, s * w / 2), at(d / 2, 0, s * w / 2), at(d / 2, h, s * w / 2), at(-d / 2, h, s * w / 2)], [(0, 1, 2, 3)], wall, out=(0, 0, s))
        for k in (-1, 1):
            box(trim, x, h / 2, k * w / 2, .17, h, .17, 0)
        fall, slope = r * (w / 2 + .25) / (w / 2), math.degrees(math.atan2(r, w / 2))
        box(top, 0, h + r - fall / 2 + .07, s * (w / 2 + .25) / 2, d + .5, .1, math.hypot(w / 2 + .25, fall), 0, (s * slope, "x"))
        for x in (-1, 1):
            box(trim, x * (d / 2 + .24), h + r - fall / 2 - .06, s * (w / 2 + .25) / 2, .05, .22, math.hypot(w / 2 + .25, fall), 0, (s * slope, "x"))
        sash(d / 2, 2.0, s * w * .3, .72, .95, .12)
        for i in (-1, 1):
            sash(i * d * .25, 1.9, s * w / 2, .9, 1.0, .12, s * 90)
    box(top, 0, h + r + .13, 0, d + .52, .06, .3, 0)
    box(trim, d / 2 + .04, 1.18, 0, .1, 2.4, 1.56, 0)
    for i in range(7):
        box(wood("y", paint=0x2b6662, worn=.35), d / 2 + .09, 1.12, (i - 3) * .19, .05, 2.2, .185, 0)
    box(laps("brick", 0x9a5140, .075, .25, 8, .006, 0xb9ab98), -d * .26, h + r, 1, .6, 1.6, .6, 0)


# ---------------------------------------------------------------- the Blue Heron's deck. x to starboard, z to the bow, as in her own bundle.
# HeronFit.cs places these and leaves out the plain shapes they replace. Fish slide .95 to 1.0 m up, so work surfaces stay there.

NAVY, SAFETY = 0x183d59, 0xe0a02c                            # her machinery's blue, and the yellow on edges and guards


def stainless():
    """Brushed, scuffed stainless sheet that has a little tea-coloured staining."""
    if "stainless" in Paint.made:
        return Paint.made["stainless"]
    p = Paint("stainless")
    brush, cloud, scuff = p.noise(4, 4, 150, detail=3), p.noise(3.2, detail=7), p.noise(60, 9, 60, detail=4)
    stain = p.noise(9, 9, 1.4, own=False, detail=5).ramp(.54, .74) * (1.1 - p.shade(.08) * .7)
    colour = p.gain(hue(0xaab2b4), .7 + cloud * .38 + brush * .14)
    colour = p.mix(colour, hue(0x7d5a3a), stain * .55)
    colour = p.mix(p.gain(colour, .4), colour, p.shade(.08).ramp(.15, .8))
    return p.done(colour, .3 + cloud * .16 + scuff * .1 + stain * .2, brush * .3 + scuff * .3, .0006, .85)


def foot(x, z, high, s=.05):
    """Square leg of sheet steel from the deck to high, on a screwed foot."""
    box(stainless(), x, (high + .07) / 2, z, s, high - .07, s, .005)
    turned(steel(None, .4, .6, True), (x, 0, z), [(.05, 0), (.05, .012), (.018, .022), (.018, .08)], 12)


def stop(x, y, z):
    """Yellow box with a red stop button on top."""
    box(steel(SAFETY, .3, .4, name="stop box"), x, y + .035, z, .1, .07, .1, .008)
    turned(plain(0xc0301f, .35, 20, .0002, .3), (x, y + .07, z), [(.018, 0), (.018, .015), (.034, .018), (.036, .032), (.028, .042), (0, .046)], 16)


def HeronLine():
    """Sorting rollers, gutting machine and ice hopper in a row, 4.4 m long. Origin: deck, .47 m in from the outboard edge, middle station.
    Crew stand to +x. The fish pass along the lane at x .1 to .5."""
    tin, rubber, iron = stainless(), plain(0x23292a, .8, 90, .0012, .4), steel(None, .5, .7)
    navy, zinc = steel(NAVY, .42, .9, name="navy"), steel(None, .35, .5, True)
    white, dark = plain(0xdcdccf, .5, 14, .0006, .5), plain(0x14191b, .4, 20, .0003, .3)
    aprons = []                                              # sheets that carry the stations' names
    for k in (-1.5, 0, 1.5):
        for x in (-.42, .4):
            for z in (-.66, .66):
                foot(x, k + z, .8)
        for z in (-.66, .66):
            rod(tin, (-.42, .17, k + z), (.4, .17, k + z), .017, n=8)
        box(tin, -.02, .2, k, .84, .025, 1.34, .004)         # lower shelf
        box(tin, -.02, .845, k, .92, .09, 1.44, .006)        # top
        box(tin, -.462, .99, k, .025, .2, 1.44, .006)        # splashback
        box(tin, .425, .69, k, .02, .24, 1.3, .006)
        for z in (-.6, .6):
            bolt(iron, .435, .78, k + z, .012, "x", .008)
        box(tin, .56, .75, k, .2, .018, 1.42, .003)          # trough for the belt
        box(tin, .468, .85, k, .012, .22, 1.42, .003)
        aprons.append(box(tin, .652, .85, k, .012, .22, 1.42, .003))
        rod(tin, (.652, .965, k - .71), (.652, .965, k + .71), .013, n=8)
        box(rubber, .56, .925, k, .165, .022, 1.42, .006)
        for i in range(12):                                  # cleats across the belt
            box(rubber, .56, .941, k - .65 + i * .118, .15, .012, .014, .003)
        for z in (-.5, .5):
            tube(tin, [(.42, .6, k + z), (.56, .62, k + z), (.56, .74, k + z)], .014, 6)
    rod(rubber, (.56, .9, -2.215), (.56, .9, -2.225), .05, n=16)
    # Sorting: rollers, side rails, a spray arm and baskets underneath.
    k = -1.5
    for x in (-.4, .4):
        box(tin, x, .925, k, .014, .09, 1.3, .004)
    for i in range(13):
        z = k - .6 + i * .1
        rod(zinc, (-.385, .93, z), (.385, .93, z), .036, n=14)
        rod(iron, (-.415, .93, z), (.415, .93, z), .01, n=6)
    for z in (-.69, .69):
        tube(zinc, [(-.43, .9, k + z), (-.43, 1.1, k + z), (-.38, 1.14, k + z), (.32, 1.14, k + z), (.37, 1.1, k + z), (.37, .9, k + z)], .016, 8)
    tube(zinc, [(-.55, .05, k + .02), (-.55, 1.34, k + .02), (-.5, 1.4, k + .02), (-.26, 1.4, k + .02), (-.2, 1.36, k + .02), (-.19, 1.3, k + .02)], .016, 8)
    turned(steel(0xb08a3c, .3, .3, name="brass"), (-.19, 1.2, k + .02), [(.034, 0), (.03, .03), (.016, .06), (.016, .11)], 14)
    crate(-.02, .22, k - .02, 90, 0x2b7dac)
    # Gutting: a rounded hood behind the lane, with a slot for the fish, its motor and hoses under the top.
    c = [(-.42, .89), (.08, .89), (.08, 1.2), (.03, 1.33), (-.08, 1.41), (-.22, 1.43), (-.42, 1.4)]
    n = len(c)
    mesh("hood", [at(x, y, z) for z in (-.5, .5) for x, y in c], [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], navy)
    for z in (-.505, 0, .505):
        tube(tin, [(x, y, z) for x, y in c[1:]], .012, 6)
    box(dark, .082, .99, 0, .012, .13, .84, .003)
    box(steel(SAFETY, .3, .4, name="stop box"), .09, 1.075, 0, .022, .03, .9, .004)
    for i in range(19):                                      # rubber strips over the slot
        box(rubber, .093, .99, -.405 + i * .045, .006, .13, .036, .002, (3 if i % 2 else -2, "z"))
    box(tin, .083, 1.165, -.24, .012, .1, .3, .004)          # rating plate and window
    box(glass(), .083, 1.165, .2, .014, .1, .38, .004)
    for z in (-.32, .32):
        turned(iron, (-.2, 1.42, z), [(.03, 0), (.03, .02), (.012, .025), (.012, .06)], 10)
        ring(iron, (-.2, 1.49, z), .06, .009, n=20, m=6)
        rod(iron, (-.26, 1.49, z), (-.14, 1.49, z), .007, n=6)
    turned(navy, (-.1, .42, -.38), [(.13, 0), (.14, .02), (.14, .38), (.11, .42), (.06, .43)], 22, "z")          # motor
    for i in range(9):
        t = i * math.tau / 9
        box(navy, -.1 + .145 * math.cos(t), .42 + .145 * math.sin(t), -.17, .02, .014, .3, 0, (math.degrees(t), "z"))
    box(navy, -.1, .42, .16, .26, .3, .2, .02)
    box(iron, -.1, .245, -.1, .3, .06, .56, .006)
    for z in (.12, .2):
        tube(rubber, [(0, .5, z), (.12, .56, z + .02), (.16, .66, z + .1), (.1, .8, z + .14)], .014, 7)
    stop(.4, .89, -.62)
    # Ice: insulated hopper behind the lane with a sliding hatch, ice at its lip, a tray for boxes at the end.
    k = 1.5
    c = [(-.42, .89), (.05, .89), (.1, 1.0), (.1, 1.3), (.04, 1.4), (-.42, 1.46)]
    n = len(c)
    mesh("hopper", [at(x, y, k + z) for z in (-.52, .52) for x, y in c], [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], white)
    for z in (-.525, .525):
        tube(tin, [(x, y, k + z) for x, y in c[1:]] + [(-.42, .9, k + z)], .013, 6)
    box(white, -.19, 1.465, k, .42, .05, .9, .015, (7, "z"))                    # lid
    box(tin, .02, 1.46, k, .03, .02, .24, .004)
    for z in (-.3, .3):
        box(iron, -.4, 1.47, k + z, .06, .03, .08, .004)
        box(tin, .108, 1.11, k + z, .02, .32, .03, .004)     # hatch guides
    box(tin, .108, 1.17, k, .012, .2, .58, .004)
    tube(iron, [(.112, 1.23, k - .08), (.15, 1.23, k - .07), (.15, 1.23, k + .07), (.112, 1.23, k + .08)], .008, 6)
    ice, rng = plain(0xdce8ea, .32, 24, .01, .3), random.Random(5)
    for i in range(16):
        x, z = rng.uniform(.12, .3), k + rng.uniform(-.27, .27)
        r = rng.uniform(.025, .05) * (1.3 - x)
        turned(ice, (x, .888, z), [(r * 1.3, 0), (r, r * .6), (0, r * .9)], 6, "y", False)
    box(tin, .74, .91, k + .1, .16, .018, .7, .004)
    for z in (-.23, .43):
        box(tin, .74, .87, k + z, .16, .06, .012, .003)
    stop(.4, .89, k - .62)
    crate(-.02, .22, k, 90, 0x2f82ab)
    for thing, text, z in zip(aprons, ("SORT", "GUT", "ICE"), (-1.5, 0, 1.03)):  # ICE clear of the tray
        words(text, 0x1d3d57, [thing], .85, z, .125, worn=.25)


def HeronCanopy():
    """Lean-to roof over the line, 5.5 m long. Origin: deck, the middle post is .89 m to port. Lamps and pipes under it stay hers."""
    navy, zinc, iron = steel(NAVY, .42, .9, name="navy"), steel(None, .35, .5, True), steel(None, .6, .8)
    roof = steel(0x8fa0a2, .3, .9, name="roof")
    for z in (-2.61, 0, 2.61):
        box(navy, -.89, 1.17, z, .1, 2.34, .1, .012)
        box(navy, -.89, .012, z, .24, .024, .24, .004)
        for a in (-1, 1):
            for b in (-1, 1):
                bolt(iron, -.89 + a * .085, .022, z + b * .085, .013, "y", .014)
            box(navy, -.89 + a * .075, .075, z, .05, .11, .012, .003)
        box(navy, .05, 2.335, z, 1.9, .075, .06, .006)       # rafter
        for y in (2.295, 2.375):
            box(navy, .05, y, z, 1.9, .012, .1, .003)
        rod(navy, (-.85, 1.86, z), (-.3, 2.31, z), .026, n=10)
        box(navy, -.84, 1.86, z, .02, .16, .09, .004)
    for x in (-.8, .93):
        box(zinc, x, 2.4, 0, .05, .04, 5.44, .004)
    points, n = [], 137                                      # corrugated sheet, ridges running across the boat
    for i in range(n):
        z = -2.72 + 5.44 * i / (n - 1)
        for x, y in ((-.86, 2.455), (1.0, 2.425)):
            points.append(at(x, y + .014 * math.cos(i * math.pi / 2), z))
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n - 1)]
    mesh("sheet", points, faces, roof, True, (0, 1, 0))
    mesh("under", [p - at(0, .004, 0) for p in points], faces, roof, True, (0, -1, 0))
    for z in (-2.61, -1.3, 0, 1.3, 2.61):
        for x in (-.75, .1, .88):
            turned(iron, (x, 2.442 - .016 * x, z), [(.018, 0), (.014, .012), (0, .016)], 6)
    box(navy, 1.0, 2.42, 0, .03, .12, 5.5, .008)             # edge toward the crew
    for z in (-2.735, 2.735):
        box(navy, .07, 2.42, z, 1.86, .1, .02, .005)
    turned(zinc, (-.92, 2.41, 0), [(.045, -2.74), (.045, 2.74)], 10, "z")       # gutter pipe
    tube(zinc, [(-.92, 2.38, 2.45), (-.96, 2.2, 2.45), (-.96, .3, 2.45), (-1.0, .2, 2.45)], .022, 8)
    for z in (-2.57, .035, 2.65):                            # bulkhead lamps on the rafters' ends
        box(iron, .53, 2.27, z, .1, .025, .22, .01)
        box(plain(0xf2dfae, .2, 5, .0002, .2), .53, 2.25, z, .07, .03, .18, .012)
    box(navy, -1.12, 1.11, -1.49, .24, .74, .4, .02)         # switch cabinet at the rail
    box(navy, -.995, 1.11, -1.49, .016, .68, .35, .008)
    box(iron, -.98, 1.11, -1.62, .02, .09, .025, .004)
    for y in (.88, 1.34):
        rod(iron, (-.99, y - .04, -1.31), (-.99, y + .04, -1.31), .012, n=8)
    box(plain(0xe5b32c, .5, 20, .0003, .3), -.984, 1.32, -1.49, .004, .1, .11, 0)
    rod(iron, (-1.1, 1.48, -1.49), (-1.1, 2.4, -1.49), .015, n=8)


def HeronControls():
    """The net drum's lever stand. Origin: deck under its middle. Its front is toward +x, the drum is at -x."""
    navy, tin, iron = steel(NAVY, .42, .9, name="navy"), stainless(), steel(None, .6, .8)
    rubber = plain(0x1c2122, .8, 60, .0008, .4)
    box(navy, 0, .54, 0, .28, .98, .82, .016)
    box(navy, 0, .03, 0, .36, .06, .9, .01)
    for a in (-1, 1):
        for z in (-.36, 0, .36):
            bolt(iron, a * .162, .058, z, .012, "y", .012)
    door = box(navy, .143, .6, 0, .016, .7, .68, .008)
    for y in (.36, .84):
        rod(iron, (.15, y - .04, -.345), (.15, y + .04, -.345), .011, n=8)
    box(iron, .158, .62, .28, .018, .09, .026, .004)
    for i in range(5):                                       # louvres
        box(navy, .154, .33 + i * .035, 0, .012, .01, .36, .002, (30, "z"))
    box(tin, 0, 1.06, 0, .34, .05, 1.0, .012, (-8, "z"))
    tops = [plain(0x15191b, .3, 10, .0002, .2), plain(0x15191b, .3, 10, .0002, .2), plain(0xb93020, .3, 10, .0002, .2), plain(0x15191b, .3, 10, .0002, .2)]
    for i, z in enumerate((-.36, -.2, -.04, .12)):
        lean = (-.02, .015, -.01, .02)[i]
        lever(.01, 1.082, z, lean, tops[i])
        box(rubber, .1, 1.077, z, .05, .008, .1, .002, (-8, "z"))
    turned(steel(None, .3, .4, True), (-.07, 1.09, .3), [(.055, 0), (.055, .05), (.062, .055), (.062, .07), (.05, .072)], 20)       # gauge
    turned(plain(0xece6d2, .3, 8, .0002, .2), (-.07, 1.16, .3), [(.049, 0), (0, .002)], 20)
    stop(.05, 1.07, .4)
    for i, z in enumerate((-.3, -.18, -.06, .06, .18)):      # hoses to the drum's motor
        tube(rubber, [(-.13, .3 + i * .03, z), (-.22, .28 + i * .03, z), (-.27, .16, z + .02), (-.28, .02, z + .05)], .014, 6)
    words("NET WINCH", 0xe6dfca, [door], .9, 0, .075, worn=.15)


def HeronPackTable():
    """Two cutting tables and the box bench before the lift, 2.4 m long. Origin: deck under the middle. Crew stand to -x."""
    tin, iron, zinc = stainless(), steel(None, .55, .7), steel(None, .35, .5, True)
    board = plain(0xe4e2d6, .55, 30, .0008, .35)
    grip = plain(0x1f5f8a, .5, 30, .0003, .3)
    for k in (-.8, 0):
        for x in (-.33, .33):
            for z in (-.33, .33):
                foot(x, k + z, .82)
            rod(tin, (x, .2, k - .33), (x, .2, k + .33), .016, n=8)
        for z in (-.33, .33):
            rod(tin, (-.33, .2, k + z), (.33, .2, k + z), .016, n=8)
        for i in range(7):                                   # slatted shelf
            box(tin, -.27 + i * .09, .222, k, .05, .012, .7, .003)
        box(tin, 0, .855, k, .78, .07, .785, .008)
        box(tin, .383, .96, k, .02, .18, .785, .005)         # upstand at the rail
        box(board, -.03, .9, k, .56, .03, .6, .008)
        crate(-.02, .23, k, 90, 0x2b7dac if k else 0x2f82ab)
    rod(tin, (.35, 1.02, -1.14), (.35, 1.02, .34), .008, n=6)                  # knife rail
    for z, long_ in ((-.98, .2), (-.9, .16), (-.2, .22)):
        box(tin, .345, .95, z, .003, .11, .03, 0)
        box(grip, .345, 1.045, z, .02, .1, .026, .006)
    box(tin, -.27, .918, -.52, .035, .003, .2, .001, (20, "y"))                # knife left on the board
    box(grip, -.215, .922, -.37, .026, .02, .12, .006, (20, "y"))
    # Bench where a box is iced and pushed to the lift.
    k = .8
    for x in (-.35, .35):
        for z in (-.35, .35):
            foot(x, k + z, .74)
    box(steel(NAVY, .42, .9, name="navy"), 0, .42, k, .72, .56, .7, .012)
    for i in range(6):                                       # vents in the cabinet
        box(iron, -.363, .5 + i * .03, k - .12, .008, .012, .3, .002)
    box(iron, -.366, .4, k + .26, .02, .1, .03, .004)
    box(tin, 0, .755, k, .78, .05, .78, .008)
    for z in (-.375, .375):
        box(tin, 0, .8, k + z, .76, .07, .014, .004)
    for i in range(7):
        rod(zinc, (-.36, .795, k - .3 + i * .1), (.36, .795, k - .3 + i * .1), .024, n=12)


def HeronLiftCase():
    """Outside of the box lift's casing above the deck: ribbed sides, back and rim. Origin: deck under the shaft's middle. Crew to -x."""
    navy, iron = steel(NAVY, .42, .9, name="navy"), steel(None, .6, .8)
    edge = steel(SAFETY, .35, .5, name="stop box")
    for s in (-1, 1):
        z = s * .548
        box(navy, .02, .72, z, .75, 1.44, .012, .003)
        for x in (-.33, -.1, .13, .37):                      # upright ribs
            box(navy, x, .72, z + s * .02, .04, 1.4, .03, .004)
        for y in (.03, .72, 1.38):
            box(navy, .02, y, z + s * .018, .75, .05, .026, .004)
        for x in (-.215, .015, .25):
            for y in (.1, .66, .78, 1.32):
                turned(iron, (x, y, z + s * .005), [(.012, 0), (.009, s * .008), (0, s * .009)], 6, "z")
        box(edge, .02, 1.45, z, .77, .03, .05, .006)
    box(navy, .392, .72, 0, .012, 1.44, 1.1, .003)
    for z in (-.36, 0, .36):
        box(navy, .405, .72, z, .024, 1.4, .04, .004)
    box(edge, .392, 1.45, 0, .05, .03, 1.14, .006)


def HeronMark():
    """Striped marker for the top of a deck post, .22 high. Origin: its underside, on the post's centre."""
    turned(steel(None, .4, .6, True), (0, -.05, 0), [(.036, 0), (.036, .05), (.05, .055)], 14)
    turned(striped(plain(0xdf5a24, .4, 16, .0004, .3), 0xe9e5d6, ((.07, .14),)), (0, 0, 0), [(.055, 0), (.058, .004), (.058, .206), (.055, .21)], 22)
    turned(steel(None, .4, .6, True), (0, .21, 0), [(.06, 0), (.06, .008), (.03, .02), (0, .022)], 22)


def fender(code, tip=0x1b3f5c):
    """Round inflated fender on a short lanyard, .46 wide. Origin: its underside. code: vinyl colour. tip: colour of the eye."""
    skin = plain(code, .38, 9, .0012, .45, f"vinyl {code:x}")
    turned(skin, (0, 0, 0), [(0, 0), (.035, .002), (.1, .02), (.165, .062), (.21, .125), (.229, .2), (.222, .285), (.185, .37), (.125, .435), (.07, .48), (.05, .505)], 26)
    turned(plain(tip, .5, 20, .0004, .4), (0, .5, 0), [(.052, 0), (.056, .015), (.05, .05), (.044, .085), (.03, .098), (0, .1)], 16)
    ring(plain(tip, .5, 20, .0004, .4), (0, .6, 0), .028, .013, "x", 14, 6)
    tube(cord(0xc7ab78, .03), [(0, .61, .024), (.004, .66, .01), (0, .72, 0)], .009, 5)


def HeronFenderOrange():
    fender(0xd9501f)


def HeronFenderYellow():
    fender(0xe2a63c)


# ---------------------------------------------------------------- the net's floats, and the Northbound's working deck

def netfloat(code):
    """Moulded foam float threaded on the net's top rope, .24 long. Origin: its middle. The rope runs north. code: foam colour."""
    turned(plain(code, .7, 60, .0012, .5, f"foam {code:x}"), (0, 0, -.12),
           [(.03, 0), (.052, .002), (.07, .014), (.083, .045), (.089, .09), (.089, .15), (.083, .195), (.07, .226), (.052, .238), (.03, .24)], 10, "z")


def NetFloat():
    netfloat(0xd9561f)


def NetFloatYellow():
    netfloat(0xe0a52e)


HAUL, STOP = 0xd98a2a, 0xb0301f                              # the pot gear's amber, and the red of parts that stop or move


def hazard():
    """Amber enamel with slanting dark warning stripes, .23 m apart, along east."""
    if "hazard" in Paint.made:
        return Paint.made["hazard"]
    p = Paint("hazard", steel(HAUL, .42, .8, name="haul"))
    coat = p.shader.inputs["Base Color"]
    under = Value(p.t, coat.links[0].from_socket)            # worn amber
    stripe = ((p.x - p.z * .4) * (1 / .23)).op("FRACT").op("GREATER_THAN", .6) * p.noise(7, own=False, detail=8).ramp(.68, .6)
    put(p.t, coat, p.mix(under, hue(0x1c2225), stripe))
    Paint.made["hazard"] = p.m
    return p.m


def PotTable():
    """Tilting roller table for crab pots. Origin: its hinge at the rail, which is also the rollers' top. It reaches 2.9 m to -x."""
    amber, coat, red = steel(HAUL, .42, .8, name="haul"), hazard(), steel(STOP, .4, .8, name="stop red")
    iron, zinc, dark = steel(None, .6, .8), steel(None, .4, .7, True), steel(0x26343b, .5, .8, name="slate")
    for s in (-1, 1):
        z = s * 1.13
        box(coat, -1.445, -.13, z + s * .045, 2.93, .235, .02, .004)                       # web of the side channel, stripes outboard
        for y in (-.02, -.24):
            box(amber, -1.445, y, z - s * .005, 2.93, .016, .12, .004)                     # its flanges
        for i in range(14):                                  # bearing of each roller
            x = -.08 - .208 * i
            box(dark, x, -.078, z + s * .003, .11, .09, .03, .006)
            bolt(iron, x, -.078, z + s * .055, .014, "z", s * .012)
        box(red, -2.71, .06, s * .97, .012, .24, .012, .003)
        turned(iron, (0, -.13, z - .07), [(.05, 0), (.062, .004), (.062, .136), (.05, .14)], 14, "z")                # hinge boss
        box(dark, -2.36, -.2, z - s * .02, .2, .14, .09, .008)                             # lug for the ram
        turned(iron, (-2.36, -.14, z - .075), [(.03, 0), (.03, .15)], 12, "z")
    for i in range(14):
        x = -.08 - .208 * i
        roll = zinc if i % 2 else steel(None, .55, .8, True, name="roller")
        turned(roll, (x, -.078, -1.08), [(.022, 0), (.022, .02), (.07, .02), (.078, .03), (.078, 2.13), (.07, 2.14), (.022, 2.14), (.022, 2.16)], 14, "z")
    for x in (-.5, -1.5, -2.5):                              # ties under the rollers
        box(dark, x, -.215, 0, .08, .05, 2.2, .005)
    box(red, -2.69, .06, 0, .02, .3, 2.25, .004)             # end plate that the pot rests against
    box(red, -2.715, .205, 0, .07, .018, 2.25, .005)
    box(red, -2.715, -.085, 0, .07, .018, 2.25, .005)
    for z in (-1.05, -.7, -.35, 0, .35, .7, 1.05):
        box(red, -2.72, .06, z, .05, .28, .014, .003)
    for z in (-.85, 0, .85):                                 # rubber pads on its face
        box(plain(0x1b2022, .85, 40, .001), -2.672, .06, z, .018, .2, .3, .006)


def PotTableBed():
    """What the pot table stands on: rails, end posts and the marker buoy's cradle. Origin: deck, middle of the table, on the hull's centre line."""
    slate, red, iron = steel(0x26343b, .5, .9, name="slate"), steel(STOP, .4, .8, name="stop red"), steel(None, .6, .8)
    for s in (-1, 1):
        z = s * 1.13
        for y in (.02, .27):
            box(slate, 3.14, y, z, 2.75, .02, .175, .004)    # I-beam along the deck
        box(slate, 3.14, .145, z, 2.75, .24, .024, .003)
        for i in range(6):
            x = 1.9 + i * .5
            box(slate, x, .145, z, .014, .23, .16, .002)
            for k in (-.062, .062):
                bolt(iron, x + .08, .03, z + k, .014, "y", .014)
        for k in (-.055, .055):                              # ears that hold the foot of the ram
            box(slate, 2.95, .33, z + k, .2, .16, .018, .006)
        turned(iron, (2.95, .3, z - .075), [(.028, 0), (.028, .15)], 12, "z")
        box(striped(red, 0xe6dfc9, ((.215, .285), (.565, .635))), 4.49, .46, z, .15, .92, .17, .012)          # end post
        box(red, 4.49, .925, z, .19, .02, .21, .006)
        box(iron, 4.49, .01, z, .3, .02, .32, .004)
        for i in (-.115, .115):
            for k in (-.125, .125):
                bolt(iron, 4.49 + i, .02, z + k, .015, "y", .014)
        for k in (-.09, .09):                                # guide in which the table's hinge rides up 21 cm as it tilts
            box(red, 4.61, .83, z + k, .05, .5, .024, .004)
            for y in (.64, .84):
                bolt(iron, 4.635, y, z + k, .009, "x", .01)
        box(iron, 4.572, .8, z, .012, .4, .15, .002)         # wear plate behind it
        for y in (.59, 1.07):
            box(red, 4.61, y, z, .05, .024, .204, .004)
    for x in (2.0, 3.9):
        box(slate, x, .1, 0, .12, .12, 2.1, .006)
    z = 1.55                                                 # cradle for the marker buoy
    rod(slate, (4.47, 0, z), (4.47, .9, z), .055, n=16)
    turned(iron, (4.47, 0, z), [(.13, 0), (.13, .016), (.06, .02), (.06, .05)], 16)
    for i in range(4):
        t = i * math.tau / 4 + .4
        bolt(iron, 4.47 + .1 * math.cos(t), .016, z + .1 * math.sin(t), .012, "y", .012)
    turned(slate, (4.5, .88, z), [(.03, 0), (.13, .02), (.17, .07), (.175, .1), (.16, .1), (.12, .05), (0, .04)], 20)


def PotStop():
    """Pawl that keeps the pot on the table until it is tipped. Origin: its middle, .23 high. The pot is to -x."""
    amber, iron = steel(HAUL, .42, .8, name="haul"), steel(None, .6, .8)
    for k in (-.055, .055):
        box(amber, .01, -.04, k, .085, .15, .014, .004)
    box(amber, -.018, .02, 0, .03, .19, .09, .006, (8, "z"))
    box(plain(0x1b2022, .85, 40, .001), -.04, .055, 0, .014, .1, .085, .004, (8, "z"))
    turned(iron, (.018, -.05, -.074), [(.017, 0), (.017, .148)], 10, "z")
    turned(iron, (.018, .02, -.06), [(.01, 0), (.01, .12)], 8, "z")


def PotRam():
    """Barrel of the table's hydraulic ram, .51 long. Origin: its lower pin. The rod leaves at the top, and the game draws it."""
    red, iron, hose = steel(STOP, .4, .8, name="stop red"), steel(None, .6, .8), plain(0x1d2022, .5, 30, .0004)
    turned(iron, (0, 0, -.045), [(.05, 0), (.055, .004), (.055, .086), (.05, .09)], 16, "z")
    turned(red, (0, .04, 0), [(.05, 0), (.075, .02), (.082, .03), (.082, .06), (.072, .065), (.072, .39), (.086, .395), (.086, .455), (.07, .465), (.05, .47)], 20)
    for y in (.15, .38):
        turned(iron, (.06, y, 0), [(.018, 0), (.018, .03), (.024, .032), (.024, .055), (0, .056)], 10, "x")
    tube(hose, [(.105, .38, 0), (.13, .34, .01), (.135, .26, .015), (.13, .19, .01), (.105, .15, 0)], .013, 7)


def buoyant(r, half):
    """Inflated red pot float with a white band and a rope eye at each end. r: radius. half: half its height. Returns the float."""
    skin = striped(plain(0xc6321d, .4, 8, .0012, .45, "vinyl red"), 0xe9e5d6, ((-half * .17, half * .17),))
    shape = [(math.sin(t) ** .85, -math.cos(t)) for t in (i * math.pi / 16 for i in range(17))]
    body = turned(skin, (0, 0, 0), [(max(.0, r * a), half * .88 * b) for a, b in shape], 28)
    for s in (-1, 1):
        cap = plain(0x1b3f5c, .5, 20, .0004, .4)
        turned(cap, (0, s * half * .84, 0), [(r * .28, 0), (r * .3, s * .02), (r * .2, s * half * .12), (.02, s * half * .16)], 16)
        ring(cap, (0, s * half * 1.0, 0), .03, .013, "x", 14, 6)
    return body


def PotMarker():
    """Marker float of one pot, .42 wide and .72 high, with its rope tail. Origin: its middle."""
    buoyant(.21, .33)
    tube(cord(0xc9a24a, .04), [(0, -.36, 0), (.015, -.4, .02), (0, -.44, .0), (-.015, -.4, -.02), (0, -.34, -.01)], .011, 6)


def PotBuoy():
    """Buoy over a pot on the sea bed: float, staff and flag. Origin: the float's middle, a little under the water line. The flag is at 1.36 to 1.64."""
    buoyant(.25, .36)
    staff = plain(0xd8d2bd, .5, 30, .0004, .4)
    rod(staff, (.0, -.95, 0), (0, 1.68, 0), .017, .012, 10)  # bamboo-like pole right through the float
    for y in (-.4, .4):
        ring(cord(0x23292a, .02), (0, y, 0), .024, .008, n=12, m=5, rise=.012, turns=4)
    turned(steel(None, .8, .9), (0, -1.0, 0), [(.03, 0), (.045, .01), (.045, .2), (.03, .21)], 14)      # weight that keeps it upright
    rows, cols = 5, 9                                        # the flag, with a slack wave
    cloth = plain(0xe0711f, .85, 90, .0008, .3, "flag")
    grid = [at(.012 + .42 * i / (cols - 1), 1.36 + .28 * j / (rows - 1) - .03 * (i / (cols - 1)) ** 2, .03 * math.sin(i * .95 + j * .25) * i / (cols - 1))
            for j in range(rows) for i in range(cols)]
    faces = [(j * cols + i, j * cols + i + 1, (j + 1) * cols + i + 1, (j + 1) * cols + i) for j in range(rows - 1) for i in range(cols - 1)]
    for side in (-1, 1):
        mesh("flag", [q + Vector((0, side * .0015, 0)) for q in grid], faces, cloth, True, (0, 0, -side))
    turned(plain(0xe9e5d6, .3, 5, .0002, .2), (0, 1.67, 0), [(.012, 0), (.022, .008), (.022, .05), (0, .06)], 12)


def HookBlock():
    """Hauling block that carries the pot's bridle. Origin: its middle. .3 wide, .4 high without its hook."""
    amber, iron = steel(HAUL, .42, .8, name="haul"), steel(None, .6, .8)
    for s in (-1, 1):                                        # cheek plates
        turned(amber, (0, .02, s * .075), [(.15, 0), (.156, s * .004), (.156, s * .018), (.15, s * .022), (.05, s * .022)], 24, "z")
        box(amber, 0, .15, s * .086, .1, .16, .02, .005)
        turned(iron, (0, .02, s * .097), [(.05, 0), (.05, s * .014), (.028, s * .018), (0, s * .02)], 14, "z")
        for t in (.8, 2.34, 3.93, 5.5):
            turned(iron, (.12 * math.cos(t), .02 + .12 * math.sin(t), s * .097), [(.013, 0), (.013, s * .01), (0, s * .011)], 6, "z", False)
    turned(steel(None, .35, .5, True), (0, .02, -.06), [(.14, 0), (.14, .012), (.1, .045), (.1, .075), (.14, .108), (.14, .12)], 28, "z")   # sheave
    box(iron, 0, .22, 0, .07, .05, .2, .008)
    ring(iron, (0, .27, 0), .042, .016, "x", 16, 7)
    turned(iron, (0, -.2, 0), [(.02, 0), (.045, .012), (.045, .05), (.03, .06)], 14)
    tube(iron, [(0, -.2, 0), (0, -.25, .015), (0, -.3, .05), (0, -.36, .055), (0, -.41, .015), (0, -.405, -.045), (0, -.35, -.07)], .019, 9)


def SignalLamp():
    """Post for a signal lamp. Origin: the middle of its lens, 1.02 above the post's foot. The game adds the coloured lens, .1 high."""
    slate, iron = steel(0x26343b, .5, .9, name="slate"), steel(None, .6, .8)
    turned(iron, (0, -1.02, 0), [(.075, 0), (.075, .012), (.03, .016), (.03, .04)], 14)
    rod(slate, (0, -1.0, 0), (0, -.09, 0), .022, n=12)
    turned(slate, (0, -.1, 0), [(.024, 0), (.05, .012), (.058, .02), (.058, .046), (.04, .05)], 18)
    turned(plain(0x14191b, .15, 5, .0001, .1), (0, -.056, 0), [(.036, 0), (.036, .108)], 14)                     # unlit lens
    turned(slate, (0, .05, 0), [(.04, 0), (.06, .004), (.056, .016), (.02, .03), (0, .032)], 18)
    for i in range(4):
        t = i * math.tau / 4 + .4
        c, s = .055 * math.cos(t), .055 * math.sin(t)
        rod(iron, (c, -.058, s), (c, .056, s), .004, n=6)
    for y in (-.02, .02):
        ring(iron, (0, y, 0), .055, .003, n=18, m=5)


def CrabBasket():
    """Welded basket for live crab, .62 square and .33 high. Origin: its underside, in the middle."""
    zinc, rim = steel(None, .5, .8, True), steel(HAUL, .42, .8, name="haul")
    for y, r in ((.02, .011), (.17, .008), (.31, .012)):
        m = rim if y > .3 else zinc
        for s in (-1, 1):
            rod(m, (-.3, y, s * .3), (.3, y, s * .3), r, n=8)
            rod(m, (s * .3, y, -.3), (s * .3, y, .3), r, n=8)
    for i in range(9):
        q = -.3 + i * .075
        for s in (-1, 1):
            rod(zinc, (q, .02, s * .3), (q, .31, s * .3), .004, n=5, caps=False)
            rod(zinc, (s * .3, .02, q), (s * .3, .31, q), .004, n=5, caps=False)
        rod(zinc, (q, .02, -.3), (q, .02, .3), .005, n=5, caps=False)
        rod(zinc, (-.3, .03, q), (.3, .03, q), .005, n=5, caps=False)
    for y in (.095, .24):
        for s in (-1, 1):
            rod(zinc, (-.3, y, s * .3), (.3, y, s * .3), .004, n=5, caps=False)
            rod(zinc, (s * .3, y, -.3), (s * .3, y, .3), .004, n=5, caps=False)
    for x in (-.3, .3):
        for z in (-.3, .3):
            rod(zinc, (x, 0, z), (x, .325, z), .013, n=8)
    line = cord(0x2f6f8a, .03)
    for s in (-1, 1):                                        # rope handles, fallen outward
        tube(line, [(s * .3, .3, -.11), (s * .335, .32, -.105), (s * .36, .29, -.07), (s * .368, .27, 0), (s * .36, .29, .07), (s * .335, .32, .105), (s * .3, .3, .11)], .011, 6)
        for k in (-.11, .11):
            ring(line, (s * .3, .31, k), .018, .008, "z", 10, 5)


def WellLatch():
    """Bar across a live well that holds the basket down, .75 long. Origin: its middle."""
    amber, iron = steel(HAUL, .42, .8, name="haul"), steel(None, .6, .8)
    box(amber, 0, 0, 0, .75, .014, .08, .004)
    for s in (-1, 1):
        box(amber, 0, -.014, s * .036, .75, .034, .008, .002)
        box(iron, s * .345, .012, 0, .05, .012, .1, .003)
        bolt(iron, s * .345, .016, 0, .012, "y", .012)
    turned(iron, (0, .006, 0), [(.026, 0), (.026, .008), (.016, .01), (.016, .02)], 14)
    tube(iron, [(-.045, .012, 0), (-.045, .035, 0), (-.03, .048, 0), (.03, .048, 0), (.045, .035, 0), (.045, .012, 0)], .007, 7)


def ReturnHandle():
    """Lever on the return pipe's valve, .42 long, along north while the valve is open. Origin: its spindle."""
    red, iron = steel(STOP, .4, .8, name="stop red"), steel(None, .6, .8)
    turned(iron, (0, -.045, 0), [(.022, 0), (.022, .03), (.034, .032), (.034, .06), (.02, .062), (.02, .078), (0, .08)], 14)
    for s in (-1, 1):
        box(red, 0, 0, s * .1, .034, .012, .17, .004)
        turned(plain(0x9c2a1c, .55, 60, .0006, .4), (0, .0, s * .115), [(.017, 0), (.021, s * .006), (.021, s * .086), (.017, s * .094), (0, s * .096)], 12, "z")


# ---------------------------------------------------------------- Ice Strait's harbour, in winter

GREY = dict(light=0x9a9084, dark=0x453b33)                  # weathered timber of the pier's gear


def snow():
    """Packed snow, wind-crusted, bluer where it lies in shade."""
    if "snow" in Paint.made:
        return Paint.made["snow"]
    p = Paint("snow")
    crust = p.noise(7, own=False, detail=8, rough=.62)
    colour = p.mix(hue(0xc3d0da), hue(0xeff3f5), p.shade(.35).ramp(.25, .9) * .6 + crust * .45)
    return p.done(colour, .78 - crust.ramp(.55, .8) * .2, crust * .8 + p.noise(90, own=False, detail=3) * .2, .012)


def lump(x, z, seed):
    """Smooth unevenness from -1 to 1 at a point in metres. seed: which pattern."""
    return (math.sin(x * 3.1 + seed) * math.cos(z * 3.7 - seed * 1.3) + .6 * math.sin(x * 7.3 - z * 5.1 + seed * 2.1)
            + .35 * math.cos(x * 12.7 + z * 11.3 + seed * .7)) / 1.95


def dome(material, x, y, z, rx, rz, high, seed=1, n=22, rows=6, full=.55, rough=.12, sink=.03, ground=None):
    """Rounded heap on a level surface. rx, rz: half sizes. full: 1 is a cone, less is flatter on top. rough: unevenness.
    sink: how far its rim reaches below y. ground: function of (x, z) for the height it lies on, instead of a level y."""
    ground = ground or (lambda *_: y)
    points, faces = [at(x, ground(x, z) + high * (1 + rough * lump(x, z, seed)), z)], []
    for j in range(1, rows + 1):
        q = j / rows                                         # 0 on top, 1 at the rim
        for i in range(n):
            t = i * math.tau / n
            r = q * (1 + rough * .9 * lump(math.cos(t) * 1.4, math.sin(t) * 1.4, seed + 3))
            px, pz = x + rx * r * math.cos(t), z + rz * r * math.sin(t)
            h = high * (1 - q ** (1 / full)) ** .62 * (1 + rough * lump(px * 1.7, pz * 1.7, seed)) - (sink if j == rows else 0)
            points.append(at(px, ground(px, pz) + h, pz))
    faces += [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for j in range(rows - 1):
        a, b = 1 + j * n, 1 + j * n + n
        faces += [(a + i, a + (i + 1) % n, b + (i + 1) % n, b + i) for i in range(n)]
    return mesh("dome", points, faces, material, True, (0, 1, 0))


def cap(x, y, z, w, d, high, seed=1, turn=0, nx=8, nz=8, over=.02):
    """Snow lying on a flat top. x, y, z: middle of that top. w, d: its size east and north. turn: degrees. over: how far it hangs out."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    points = []
    for i in range(nx + 1):
        for j in range(nz + 1):
            u, v = 2 * i / nx - 1, 2 * j / nz - 1
            rim = max(abs(u), abs(v))
            a = u * (w / 2 + over + .012 * lump(v * 2, u, seed)) * (1 - .06 * v * v * (rim > .99))
            b = v * (d / 2 + over + .012 * lump(u * 2, v, seed + 2)) * (1 - .06 * u * u * (rim > .99))
            h = -.02 - .012 * lump(a * 5, b * 5, seed) if rim > .99 else high * (1 - max(0, rim) ** 5 * .75) * (1 + .3 * lump(a * 2.2, b * 2.2, seed))
            points.append(at(x + a * c + b * s, y + h, z - a * s + b * c))
    m = nz + 1
    return mesh("cap", points, [(i * m + j, i * m + j + 1, i * m + m + j + 1, i * m + m + j) for i in range(nx) for j in range(nz)], snow(), True, (0, 1, 0))


def ridge(points, wide, high, seed=1):
    """Snow along the top of a rail or pole. points: Unity points on top of it. wide: full width. high: depth."""
    n, verts = 7, []
    line = [Vector(q) for q in points]
    for i, q in enumerate(line):
        way = line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]
        side = Vector((way.z, 0, -way.x)).normalized()
        end = {0: .12, 1: .8}.get(min(i, len(line) - 1 - i), 1)    # closes to a blunt tip
        fat = (1 + .28 * lump(i * .53, seed, seed)) * end
        for k in range(n):
            t = math.pi * k / (n - 1)
            c = q + side * math.cos(t) * wide / 2 * fat
            verts.append(at(c.x, c.y + math.sin(t) ** .7 * high * fat - (.018 if k in (0, n - 1) else 0), c.z))
    return mesh("ridge", verts, [(i * n + k, i * n + k + 1, i * n + n + k + 1, i * n + n + k) for i in range(len(line) - 1) for k in range(n - 1)],
                snow(), True, (0, 1, 0))


def shell(material, grid, thick=.02):
    """Closed cloth or net. grid: rows of Unity points. thick: distance between its two faces."""
    a, b = len(grid), len(grid[0])
    front, back = [], []
    for i in range(a):
        for j in range(b):
            q = Vector(grid[i][j])
            u = Vector(grid[min(i + 1, a - 1)][j]) - Vector(grid[max(i - 1, 0)][j])
            v = Vector(grid[i][min(j + 1, b - 1)]) - Vector(grid[i][max(j - 1, 0)])
            out = u.cross(v).normalized() * thick / 2
            front.append(at(*(q + out)))
            back.append(at(*(q - out)))
    f = [(i * b + j, i * b + j + 1, i * b + b + j + 1, i * b + b + j) for i in range(a - 1) for j in range(b - 1)]
    k = a * b
    rim = [i * b for i in range(a)] + [(a - 1) * b + j for j in range(1, b)] + [i * b + b - 1 for i in range(a - 2, -1, -1)] + [j for j in range(b - 2, 0, -1)]
    faces = f + [tuple(k + q for q in face[::-1]) for face in f] + [(rim[i], rim[(i + 1) % len(rim)], k + rim[(i + 1) % len(rim)], k + rim[i]) for i in range(len(rim))]
    return mesh("shell", front + back, faces, material, True)


def bend(points, n=5):
    """More points along a soft curve through the given Unity points, for rope and hose. n: pieces between two of them."""
    q = [Vector(p) for p in points]
    q = [2 * q[0] - q[1]] + q + [2 * q[-1] - q[-2]]
    out = []
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        for i in range(n):
            t = i / n
            out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out + [tuple(points[-1])]


def corks(points, code, count, r=.055, first=.5):
    """Net floats strung along a rope through Unity points. code: colours in turn. r: radius."""
    line = [Vector(q) for q in points]
    lengths = [0]
    for a, b in zip(line, line[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    for i in range(count):
        want = (i + first) / count * lengths[-1]
        k = next(j for j in range(1, len(line)) if lengths[j] >= want - 1e-6)
        way = (line[k] - line[k - 1]).normalized()
        c = line[k - 1] + way * (want - lengths[k - 1])
        m = plain(code[i % len(code)], .65, 60, .0012, .5, f"foam {code[i % len(code)]:x}")
        h = r * 1.15
        for a, b, p, q in ((-h, -h * .55, .4, .92), (-h * .55, h * .55, .92, .92), (h * .55, h, .92, .4)):
            rod(m, tuple(c + way * a), tuple(c + way * b), r * p, r * q, 10, abs(a) == h or b == h)


NETS = (0x2c6a5c, 0x6d5136, 0x2f5a78)                       # green, tarred brown and blue twine


def IceNetPost():
    """Post of the net-drying rack. Origin: deck under it. The rail lies on its south side, 3.1 m up."""
    log = wood("y", light=0x8f8272, dark=0x3f342b)
    turned(log, (0, 0, 0), [(.115, 0), (.112, .4), (.1, 2), (.092, 3.36), (.05, 3.39)], 14)
    rod(wood("y", **GREY), (0, .03, .82), (0, 2.1, .07), .058, .05, 10)            # brace on the lee side
    box(wood("z", **GREY), 0, .05, .42, .16, .1, 1.02, .01)
    iron = steel(None, .75, .9)
    ring(iron, (0, 1.98, .0), .112, .014, "y", 16, 5)
    tube(iron, [(0, 3.0, .11), (0, 3.0, -.2), (0, 3.09, -.225), (0, 3.2, -.2)], .016, 7)            # hook that carries the rail
    line = cord(0xb9a883, .04)
    ring(line, (0, 3.1, -.03), .125, .014, "y", 18, 6, wobble=.004, rise=.028, turns=4)
    ring(line, (0, 1.72, -.03), .125, .012, "y", 18, 6, wobble=.004, rise=.025, turns=3)
    dome(snow(), 0, 3.37, 0, .135, .13, .13, 4, 14, 4, .5, .2)
    dome(snow(), 0, -.02, .1, .34, .52, .2, 7, 18, 4, .7, .25)


def netbay(nets, seed):
    """One 2.58 m bay of the rack, hung with nets. Origin: deck under its middle, rail along x at z -.09.
    nets: (first x, last x, how far down, colour, how full it hangs)."""
    rng = random.Random(seed)
    pole, thin = wood("x", light=0x93877a, dark=0x42372d), wood("x", **GREY)
    rod(pole, (-1.36, 3.1, -.12), (1.36, 3.1, -.12), .06, .052, 12)
    rod(thin, (-1.33, 1.74, -.12), (1.33, 1.74, -.12), .042, .038, 10)
    for k, (a, b, down, code, full) in enumerate(nets):
        twine, rows, cols = netting(code), 15, 34
        phase, grid, head = rng.uniform(0, 6), [], []
        for i in range(rows):                                # over the rail from behind, then down the front
            row = []
            q = i / (rows - 1) * (down + .5) - .5            # metres of net past the rail
            for j in range(cols):
                t = j / (cols - 1)
                x = a + (b - a) * t
                gather = (1 - math.exp(-max(0, q) * 2.2))
                fold = (.075 * math.sin(t * 9.5 + phase) + .05 * math.sin(t * 23 + phase * 2) + .022 * math.sin(t * 47 + phase)) * full * gather
                pinch = 1 - .1 * math.sin(min(1, max(0, q) / down) * math.pi) - .05 * full * max(0, q) / down
                x = (a + b) / 2 + (x - (a + b) / 2) * pinch + .02 * math.sin(t * 31 + phase) * gather
                hem = 1 + .1 * math.sin(t * 6.1 + phase) + .06 * math.sin(t * 14 + phase * 3)
                if q < 0:                                    # short tail behind the rail
                    y, z = 3.165 + q * 1.1 * (1 + .25 * math.sin(t * 8 + phase)), -.045 + .02 * math.sin(t * 20)
                elif i == rows // 5 or q < .07:
                    y, z = 3.175, -.12 - .06 * (q / .07 if q < .07 else 1)
                else:
                    y, z = 3.17 - q * hem, -.195 - .1 * full * gather - fold
                row.append((x, max(.09, y), z - (max(0, .09 - y) * .6)))
            grid.append(row)
        shell(twine, grid, .035)
        line, hem = cord(0xcbbd98, .04), grid[-1]
        tube(line, [(p[0], p[1] - .01, p[2] - .012) for p in hem], .014, 6)          # foot rope
        head = [(p[0], p[1] - .03 - .05 * math.sin(j * .45), p[2] - .07) for j, p in enumerate(grid[5])]
        tube(line, head, .013, 6)                            # the float line, bunched under the rail
        corks(head, (0xd9561f, 0xe0a52e) if k % 2 else (0xe0a52e, 0xd8d2bf, 0xd9561f), max(5, int((b - a) * 6)))
        for j in range(5):                                   # loose ends
            p = hem[rng.randrange(2, cols - 2)]
            tube(line, bend([p, (p[0] + rng.uniform(-.05, .05), max(.05, p[1] - .14), p[2] - .02), (p[0] + rng.uniform(-.1, .1), max(.03, p[1] - rng.uniform(.2, .36)), p[2] - .03)], 3), .008, 5)
        n = max(4, int((b - a) * 8))
        ridge([(a + .05 + (b - a - .1) * i / n, 3.19, -.12 - .02 * math.sin(i)) for i in range(n + 1)], .19, .1, seed + k)
    span = [(-1.3, -1.3)] + [(q[0], q[1]) for q in nets] + [(1.3, 1.3)]
    for (_, a), (b, _) in zip(span, span[1:]):               # snow on the bare rail between them
        if b - a > .18:
            ridge([(a + .03 + (b - a - .06) * i / 5, 3.155, -.12) for i in range(6)], .11, .06, seed + 9)


def IceNetBayA():
    """Net rack bay with a full green trawl net and a short brown one."""
    netbay([(-1.16, .52, 2.55, NETS[0], 1.15), (.62, 1.18, 1.65, NETS[1], .8)], 3)


def IceNetBayB():
    """Net rack bay with a brown net and a blue one."""
    netbay([(-1.14, -.2, 1.95, NETS[1], 1), (-.08, 1.12, 2.75, NETS[2], 1.2)], 11)


def netheap(code, seed, long, wide, high):
    """Net flaked down on the deck: thick folds laid to and fro, layer on layer. long, wide: half sizes.
    Gives a function for the height of the heap at a point, near enough for snow or a rope to lie on."""
    rng, twine = random.Random(seed), netting(code)

    def top(x, z, lift=.05):
        q = min(1, math.hypot(x / long, z / wide))
        return high * .9 * (1 - q ** 2.6) ** .5 + lift
    dome(twine, 0, 0, 0, long * .9, wide * .88, high * .74, seed, 26, 7, .42, .08)
    for k in range(3):                                       # each layer is smaller than the one under it
        size, folds, path = 1 - .17 * k, 11 - 2 * k, []
        for i in range(folds):                               # to and fro across the heap, one fold beside the other
            x = long * size * (-.92 + 1.84 * i / (folds - 1))
            for j in range(7):
                v = (j / 3 - 1) * (1 if i % 2 else -1)
                z = wide * size * v * math.sqrt(max(.12, 1 - (x / long / size) ** 2 * .82))
                px = x + rng.uniform(-.03, .03) + .07 * math.sin(v * 2.2 + i)
                level = top(px, z, 0) * (.34 + .3 * k)
                path.append((px, max(.1, level) + rng.uniform(-.025, .03), z))
        path = bend(path, 2)
        for i in range(0, len(path) - 1, 14):                # one tube for each fold, so no two are quite as thick
            tube(twine, path[i:i + 15], .125 + rng.uniform(-.018, .025), 8)
    line = cord(0xcbbd98, .045)
    for k in range(2):
        path = bend([(long * (-.75 + 1.5 * i / 11), top(long * (-.75 + 1.5 * i / 11), wide * .5 * math.sin(i * 1.7 + k * 2 + seed), .1), wide * .5 * math.sin(i * 1.7 + k * 2 + seed)) for i in range(12)], 4)
        tube(line, path, .016, 6)
        corks(path, ((0xd9561f, 0xe0a52e), (0xe0a52e, 0xd8d2bf))[k], 14, .06)
    for i in range(3):                                       # ends trailing on the deck
        t = rng.uniform(0, math.tau)
        spot = lambda q, turn, y: (long * q * math.cos(t + turn), y, wide * q * math.sin(t + turn))
        tube(line, bend([spot(.7, 0, top(long * .7 * math.cos(t), wide * .7 * math.sin(t), .12)), spot(.98, .05, .4), spot(1.1, .12, .02), spot(1.22, .3, .018), spot(1.18, .5, .018)]), .016, 6)
    return top


def IceNetHeapA():
    """Green net flaked down, 3 m long, snow in its hollows. Origin: deck under its middle."""
    top = netheap(NETS[0], 5, 1.5, .85, 1.0)
    for x, z, a, b, h, s in ((-.5, .1, .68, .5, .1, 2), (.55, -.08, .5, .46, .09, 6)):
        dome(snow(), x, 0, z, a, b, h, s, 24, 6, .5, .12, .06, lambda px, pz: top(px, pz, .1))


def IceNetHeapB():
    """Brown net under a lashed tarpaulin. Origin: deck under its middle."""
    top = netheap(NETS[1], 9, 1.55, .9, 1.05)
    cloth, grid, n, m = plain(0x3f5a4b, .7, 160, .0015, .45, "tarpaulin"), [], 22, 19

    def over(x, z):
        """Height of the tarpaulin at a point."""
        return 1.19 * (1 - min(1, math.hypot(x / 1.62, z / 1.17)) ** 2.6) ** .5 + .08
    for i in range(n):
        x = -1.52 + 2.5 * i / (n - 1)
        half, row = 1.17 * math.sqrt(1 - (x / 1.62) ** 2), []       # half width of the heap here
        for j in range(m):
            t = (j - 1) / (m - 3) * 2 - 1                    # -1 to 1 from hem to hem. The first and last points lie flat on the deck
            z = half * math.sin(max(-1, min(1, t)) * math.pi / 2)
            if abs(t) > 1:
                row.append((x, .06, math.copysign(half + .16 + .04 * math.sin(i * 1.3), t)))
            else:
                row.append((x, over(x, z) + .022 * math.sin(i * .9 + t * 5) + .014 * math.sin(t * 17 + i * .5), z))
        grid.append(row)
    shell(cloth, grid, .012)
    line = cord(0xd6cba8, .04)
    for i in (5, 11, 17):
        tube(line, [(q[0], q[1] + .02, q[2]) for q in grid[i]], .013, 6)
    for x, z, a, b, h, s in ((-.55, .02, .74, .6, .11, 3), (.5, .08, .4, .45, .09, 5)):
        dome(snow(), x, 0, z, a, b, h, s, 24, 6, .5, .12, .03, lambda px, pz: over(px, pz) + .02)


def frozenboxes(codes, seed):
    """Fish boxes left out for the winter, one on another. codes: colour of each, lowest first. Origin: deck under the middle."""
    rng = random.Random(seed)
    for i, code in enumerate(codes):
        crate(rng.uniform(-.02, .02), i * .315, rng.uniform(-.02, .02), rng.uniform(-4, 4), code)
    y = len(codes) * .315 + .045
    dome(snow(), 0, y - .05, 0, .235, .32, .17, seed, 22, 6, .35, .08, .12)
    ridge([(-.29, y - .012, -.37 + i * .148) for i in range(6)], .06, .035, seed)
    ridge([(.29, y - .012, -.37 + i * .148) for i in range(6)], .06, .03, seed + 1)
    ridge([(-.25 + i * .1, y - .012, -.375) for i in range(6)], .06, .035, seed + 2)
    ridge([(-.25 + i * .1, y - .012, .375) for i in range(6)], .06, .03, seed + 3)


def IceBoxes():
    """Three boxes high."""
    frozenboxes((0x2673a0, 0xb8bcb8, 0x2b7dac), 2)


def IceBoxesOrange():
    """Four boxes high, two of them orange."""
    frozenboxes((0xb8bcb8, 0xc9602a, 0xb8bcb8, 0xc9602a), 5)


def IceBoxesLow():
    """Two boxes high."""
    frozenboxes((0x2f82ab, 0xb8bcb8), 8)


def IcePots():
    """Four cone-shaped crab pots, one stacked over the next, with snow on the top one. 1.6 m wide. Origin: deck under the middle."""
    iron, rng = steel(0x3a4244, .6, .9, name="pot frame"), random.Random(4)
    twines = [plain(c, .85, 200, .0004, .3, f"twine {c:x}") for c in (0x2f7d6c, 0xc9702c)]
    for k in range(4):
        y, x, z, turn = .05 + k * .47, rng.uniform(-.03, .03), rng.uniform(-.03, .03), rng.uniform(0, 1)
        low, high, tall = .79, .47, .74

        def spot(t, h):
            """Point on the cone. t: angle, h: 0 at the bottom ring, 1 at the top ring."""
            r = low + (high - low) * h
            return (x + r * math.cos(t), y + tall * h, z + r * math.sin(t))
        ring(iron, (x, y, z), low, .017, "y", 30, 7)
        ring(iron, (x, y + tall * .5, z), (low + high) / 2, .01, "y", 26, 5)
        ring(iron, (x, y + tall, z), high, .015, "y", 24, 7)
        for i in range(6):
            t = turn + i * math.tau / 6
            rod(iron, spot(t, 0), spot(t, 1), .012, n=7)
        twine, n, rows = twines[k % 2], 30, 5                # diamonds of twine around the cone
        for i in range(n):
            for j in range(rows):
                a, b = (i + j / 2) * math.tau / n, (i + (j + 1) / 2) * math.tau / n
                c = (i + (j - 1) / 2) * math.tau / n
                rod(twine, spot(a, j / rows), spot(b, (j + 1) / rows), .005, n=3, caps=False)
                rod(twine, spot(a, j / rows), spot(c, (j + 1) / rows), .005, n=3, caps=False)
        if k == 3:
            turned(plain(0xd8d2bf, .5, 30), (x, y + tall - .13, z), [(.17, 0), (.2, .15), (.19, .15), (.16, .01)], 22)      # entrance funnel
            for i in range(10):
                t = i * math.tau / 10
                rod(twine, (x + .19 * math.cos(t), y + tall, z + .19 * math.sin(t)), (x + high * math.cos(t), y + tall, z + high * math.sin(t)), .006, n=4)
            ridge([(x + high * math.cos(i * .33), y + tall + .008, z + high * math.sin(i * .33)) for i in range(14)], .07, .05, 3)
            dome(snow(), x - .08, y + tall - .03, z + .06, .36, .33, .13, 6, 20, 5, .45, .12)
            turned(snow(), (x - .08, y + tall - .05, z + .06), [(0, 0), (.33, 0), (.33, .02), (0, .02)], 20)                # its underside, seen through the net
    line = cord(0xe0a52e, .05)
    tube(line, bend([(.42, 2.23, .1), (.55, 2.14, .16), (.7, 1.6, .24), (.84, .7, .3), (.94, .05, .36), (.96, .02, .56), (.78, .02, .7)]), .012, 6)
    dome(snow(), 0, -.02, 0, .74, .72, .3, 9, 22, 5, .5, .25)


def drum(code, x, y, z, seed, lying=False):
    """Steel oil drum, .59 wide and .88 high. x, y, z: middle of its lower end, or of its underside when lying along x."""
    coat, bare = steel(code, .5, .85, name=f"drum {code:x}"), steel(None, .6, .9)
    side = [(0, .02), (.275, .02), (.28, 0), (.293, 0), (.293, .018), (.284, .03), (.284, .26), (.297, .285), (.284, .31), (.284, .56), (.297, .585),
            (.284, .61), (.284, .85), (.293, .862), (.293, .88), (.28, .88), (.275, .858), (0, .858)]                 # both lids lie inside their rims
    if lying:
        turned(coat, (x - .44, y + .293, z), side, 28, "x")
        turned(bare, (x + .41, y + .43, z + .05), [(.034, 0), (.034, .022), (.022, .024), (0, .024)], 10, "x")
        return
    turned(coat, (x, y, z), side, 28)
    turned(bare, (x + .16, y + .855, z + .06), [(.036, 0), (.036, .024), (.022, .026), (0, .026)], 10)
    turned(bare, (x - .19, y + .855, z - .04), [(.022, 0), (.022, .02), (0, .021)], 10)


def IceDrumRed():
    """Red drum with a cap of snow. Origin: deck under its middle."""
    drum(0x9c2f24, 0, 0, 0, 1)
    dome(snow(), -.012, .85, .008, .25, .246, .13, 3, 22, 6, .4, .06)


def IceDrumBlue():
    """Blue drum with a cap of snow."""
    drum(0x2d5570, 0, 0, 0, 2)
    dome(snow(), .015, .85, -.012, .236, .248, .1, 8, 22, 6, .42, .07)


def IceDrumRack():
    """Three drums on their sides on a timber rack, with a tap on the first. Origin: deck under its middle. They lie along x."""
    beam, post = wood("z", **GREY), wood("y", **GREY)
    for s in (-1, 1):
        box(beam, s * .27, .4, 0, .1, .12, 2.1)
        for z in (-.92, 0, .92):
            box(post, s * .27, .17, z, .1, .36, .1)
    box(wood("x", **GREY), 0, .22, .92, .7, .09, .05)
    box(wood("x", **GREY), 0, .22, -.92, .7, .09, .05)
    for i, code in enumerate((0x9c2f24, 0x2d5570, 0x9c2f24)):
        z = (i - 1) * .66
        drum(code, 0, .455, z, i, True)
        for s in (-1, 1):
            box(beam, 0 if s < 0 else 0, .49, z + s * .22, .62, .07, .07, .008, (s * 30, "x"))
        ridge([(-.41 + .082 * k, 1.012, z) for k in range(11)], .27, .1, i + 4)
    brass = steel(0xb08a3c, .3, .3, name="brass")
    rod(brass, (.44, .56, -.66), (.56, .56, -.66), .018, n=9)
    rod(brass, (.54, .585, -.66), (.54, .49, -.66), .014, n=9)
    rod(brass, (.52, .6, -.69), (.52, .6, -.63), .009, n=7)


def IceFuelTank():
    """Diesel tank on a timber stand, 5 m long along x, 3.6 m high. Origin: deck under its middle. The ladder is on the north side."""
    coat, iron, zinc = steel(0xb9b4a4, .42, .95, name="tank"), steel(None, .7, .9), steel(None, .5, .7, True)
    y, r = 2.32, 1.02
    turned(coat, (-2.49, y, 0), [(0, 0), (.3, .012), (.62, .055), (.87, .15), (.98, .25), (r, .36), (r, 4.62), (.98, 4.73), (.87, 4.83), (.62, 4.925), (.3, 4.968), (0, 4.98)], 44, "x")
    for x in (-2.13, -.72, .7, 2.12):                        # weld seams
        ring(coat, (x, y, 0), r + .001, .009, "x", 44, 4)
    leg, sill, rail = wood("y", **GREY), wood("z", **GREY), wood("x", **GREY)
    for s in (-1, 1):
        for x in (-1.75, 1.75):
            box(leg, x, .66, s * .74, .2, 1.3, .2, .012)
            bolt(iron, x, 1.22, s * .845, .025, "z", .02 * s)
        box(sill, s * 1.75, 1.3, 0, .24, .2, 2.05, .012)
        box(sill, s * 1.75, .08, 0, .24, .14, 1.9, .012)
        rod(wood("z", **GREY), (s * 1.75, .2, -.7), (s * 1.75, 1.2, .7), .055, n=8)
        box(rail, 0, .56, s * .74, 3.5, .15, .07)
        for x in (-1.75, 1.75):                              # chocks shaped to the tank
            box(sill, x, 1.52, s * .6, .22, .26, .4, .012, (s * 34, "x"))
    for x in (-1.75, 1.75):                                  # straps
        ring(iron, (x, y, 0), r + .008, .016, "x", 44, 5)
    turned(coat, (-1.1, y + r - .03, 0), [(.26, 0), (.26, .17), (.31, .17), (.31, .2), (.29, .22), (0, .225)], 26)      # manhole
    for i in range(10):
        t = i * math.tau / 10
        bolt(iron, -1.1 + .285 * math.cos(t), y + r + .185, .285 * math.sin(t), .012, "y", .02)
    tube(zinc, [(.15, y + r - .02, 0), (.15, y + r + .42, 0), (.18, y + r + .5, 0), (.27, y + r + .52, 0), (.33, y + r + .46, 0), (.33, y + r + .4, 0)], .03, 9)     # breather
    turned(iron, (1.45, y + r - .03, .1), [(.07, 0), (.07, .16), (.095, .16), (.095, .22), (0, .225)], 16)               # filler
    tube(zinc, [(1.9, y - r + .02, 0), (1.9, y - r - .2, 0), (1.95, y - r - .26, 0), (2.32, y - r - .26, 0), (2.4, y - r - .32, 0), (2.4, .35, 0)], .035, 9)        # outlet
    turned(steel(0xb0301f, .35, .5), (2.15, y - r - .13, 0), [(.1, -.012), (.115, 0), (.1, .012)], 16)                   # valve wheel
    rod(iron, (2.15, y - r - .26, 0), (2.15, y - r - .1, 0), .014, n=7)
    turned(iron, (2.15, y - r - .26, 0), [(.06, -.07), (.075, -.05), (.075, .05), (.06, .07)], 12, "x")
    for s in (-1, 1):                                        # ladder
        tube(zinc, [(1.05 + s * .21, .08, 1.12), (1.05 + s * .21, 3.7, 1.12), (1.05 + s * .21, 3.86, 1.02), (1.05 + s * .21, 3.86, .72), (1.05 + s * .21, 3.3, .42)], .022, 8)
        for h in (1.3, 2.6):
            rod(iron, (1.05 + s * .21, h, 1.12), (1.05 + s * .21, h, .95), .014, n=6)
    for i in range(11):
        rod(zinc, (.84, .36 + i * .3, 1.12), (1.26, .36 + i * .3, 1.12), .013, n=7)
    n, verts = 11, []                                        # snow over the crown
    for i in range(21):
        x = -2.33 + 4.66 * i / 20
        skin = r - .012 - .13 * max(0, (abs(x) - 2.1) / .23) ** 2 - (.02 if i in (0, 20) else 0)       # follows the rounded ends, and dips under them at last
        for k in range(n):
            t = (k / (n - 1) - .5) * 1.55 * (1 + .12 * lump(x, 2, 3))
            thick = 0 if k in (0, n - 1) or i in (0, 20) else .2 * math.cos(t * 1.15) ** .5 * (1 + .25 * lump(x * 1.3, t, 5))
            verts.append(at(x, y + skin * math.cos(t) + thick, (skin + thick * .3) * math.sin(t)))
    mesh("snow", verts, [(i * n + k, i * n + k + 1, i * n + n + k + 1, i * n + n + k) for i in range(20) for k in range(n - 1)], snow(), True, (0, 1, 0))
    turned(coat, (-1.1, y + r + .16, 0), [(.31, 0), (.31, .05), (0, .055)], 26)
    dome(snow(), -1.1, y + r + .2, 0, .3, .3, .14, 5, 18, 5, .4)


def IceFuelPump():
    """Hand pump for the drums. Origin: deck under it."""
    red, iron, rubber = steel(0xa5342a, .45, .8), steel(None, .6, .9), plain(0x1d2022, .5, 30, .0004)
    turned(iron, (0, 0, 0), [(.2, 0), (.2, .03), (.1, .05), (.08, .1)], 18)
    turned(red, (0, .08, 0), [(.075, 0), (.07, .02), (.07, .8), (.13, .84), (.145, .9), (.145, 1.22), (.12, 1.28), (.05, 1.31), (.05, 1.4), (0, 1.41)], 22)
    rod(iron, (0, 1.14, -.2), (0, 1.14, .2), .03, n=10)
    tube(iron, [(0, 1.14, .2), (0, 1.32, .24), (0, 1.58, .24)], .017, 7)
    rod(wood("z"), (0, 1.58, .2), (0, 1.58, .38), .022, n=9)
    turned(iron, (.14, 1.13, 0), [(.05, 0), (.05, .04), (.03, .05), (.03, .1)], 12, "x")
    tube(rubber, bend([(.22, 1.13, 0), (.36, 1.1, 0), (.44, .8, .02), (.42, .35, .06), (.3, .09, .16), (.1, .05, .34), (-.2, .05, .32), (-.34, .05, .1), (-.24, .05, -.18), (.05, .05, -.3), (.34, .06, -.2)]), .022, 8)
    tube(rubber, [(.1, .9, .1), (.19, .98, .15), (.17, 1.2, .14)], .012, 6)
    dome(snow(), 0, 1.46, 0, .09, .09, .06, 2, 14, 4, .5)
    dome(snow(), 0, -.02, 0, .4, .38, .1, 6, 24, 4, .6, .08)


def skiff(length, beam, topside, bottom, over, seed):
    """Lapped wooden boat laid up for the winter, bow to +x. Origin: deck under its middle.
    over: True upside down on trestles, else upright in a cradle and full of snow. topside, bottom: paint."""
    rows, n, deep = 7, 27, .74
    seat = 1.72 if over else .52                             # height of the keel's underside
    coat, under, trim = wood("x", paint=topside, worn=.34), wood("x", paint=bottom, worn=.42), wood("x", light=0xa08c72, dark=0x4d3d2e)

    def rib(i, s):
        """Half width and height above the keel at station i. s: 0 at the keel, 1 at the rail."""
        t = i / (n - 1)
        full = (1 - max(0, (t - .42) / .58) ** 2.3) * (.8 + .2 * math.sin(min(1, t / .42) * math.pi / 2))
        a = s * math.pi / 2
        x = beam / 2 * full * math.sin(a) ** (.72 + .5 * max(0, t - .5))
        lift = .3 * max(0, (t - .72) / .28) ** 2             # forefoot
        rail = deep + .26 * max(0, (t - .35) / .65) ** 2 + .05 * (1 - t)
        return x, lift + (rail - lift) * (1 - math.cos(a)) ** .86

    def turn(x, y, z):
        """From the upright boat to where it lies."""
        return (x, seat - y, z) if over else (x, seat + y, z)
    place = lambda i: -length / 2 + length * i / (n - 1)
    sheet = [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) for j in range(n - 1)]
    for side in (-1, 1):
        for r in range(rows):
            a, b = r / rows, min(1, (r + 1) / rows + .012)
            for inner in ((False, True) if not over and r >= rows - 2 else (False,)):
                pts = []
                for i in range(n):
                    for s, o in ((a, .002), (b, .016)):      # each strake stands proud over the one above it
                        w, h = rib(i, s)
                        o = o - (.03 if inner else 0)
                        pts.append(at(*turn(place(i), h, side * max(.012, w + o))))
                mesh("strake", pts, sheet, coat if r >= rows - 3 else under, True, (0, 0, side * (-1 if inner else 1)))
            if r < rows - 1:                                 # the lap's narrow edge
                pts = []
                for i in range(n):
                    w, h = rib(i, b)
                    pts += [at(*turn(place(i), h, side * max(.012, w + .016))), at(*turn(place(i), h, side * max(.01, w - .004)))]
                mesh("lap", pts, sheet, under, False, (0, -1 if over else 1, 0))
        rail = [turn(place(i), rib(i, 1)[1] + .01, side * max(.03, rib(i, 1)[0] + .012)) for i in range(n)]
        tube(trim, rail, .034, 8)
        tube(coat, [(q[0], q[1] + (.13 if over else -.13), q[2] * .995 + side * .012) for q in rail], .016, 6)          # rubbing strake
    back = [turn(place(0) + .004, rib(0, s / 10)[1], side * rib(0, s / 10)[0]) for side, order in ((1, range(11)), (-1, range(9, 0, -1))) for s in order]
    mesh("transom", [at(*q) for q in back], [tuple(range(len(back)))], coat, out=(-1, 0, 0))
    if not over:
        mesh("transom", [at(q[0] + .03, q[1], q[2]) for q in back], [tuple(range(len(back)))], coat, out=(1, 0, 0))    # its inside
    keel = [turn(place(i), rib(i, 0)[1] - .035, 0) for i in range(n)]
    for a, b in zip(keel[::2], keel[2::2]):
        rod(trim, a, b, .036, n=6)
    stem = [turn(length / 2 + .015, rib(n - 1, s / 6)[1], 0) for s in range(7)]
    tube(trim, stem, .04, 8)
    iron = steel(None, .75, .9)
    ring(iron, (stem[4][0] + .06, stem[4][1], 0), .045, .01, "z", 14, 6)
    tail = turn(-length / 2 - .03, .42, 0)
    box(iron, tail[0], tail[1], 0, .03, .3, .05, .004)
    beam_, post = wood("z", **GREY), wood("y", **GREY)
    for q in (-.27, .25):
        x = q * length
        i = int((q + .5) * (n - 1))
        w = rib(i, 1)[0]
        if over:                                             # trestles under the rail
            top = turn(0, rib(i, 1)[1] + .04, 0)[1]
            box(beam_, x, top - .06, 0, .12, .11, 2 * w + .34)
            for s in (-1, 1):
                for k in (-1, 1):
                    rod(post, (x + k * .24, 0, s * (w - .02)), (x + k * .04, top - .1, s * (w - .14)), .042, n=8)
                box(wood("x", **GREY), x, top * .42, s * (w - .07), .4, .07, .035)
        else:                                                # cradle
            box(beam_, x, .07, 0, .18, .14, 2 * w + .5)
            box(beam_, x, seat - .16, 0, .16, .16, .7)
            for s in (-1, 1):
                box(post, x, .24, s * .28, .14, .24, .1)
                rod(post, (x, .1, s * (w + .14)), (x, seat + .5, s * (rib(i, .8)[0] + .07)), .055, n=8)
                rod(wood("z", **GREY), (x, .16, s * (w + .02)), (x, .42, s * .3), .035, n=7)
    if over:                                                 # snow along the bottom, thickest beside the keel
        m, verts = 11, []
        for i in range(1, n - 2):
            for k in range(m):
                q = k / (m - 1) * 2 - 1
                s = abs(q) * (.62 + .1 * lump(i * .4, q, seed))
                w, h = rib(i, s)
                thick = 0 if k in (0, m - 1) or i in (1, n - 3) else (.15 - .05 * abs(q)) * (1 + .3 * lump(i * .31, q * 1.4, seed))
                verts.append(at(*(lambda p: (p[0], p[1] + thick - (.006 if not thick else 0), p[2]))(turn(place(i), h, math.copysign(w, q)))))
        a = n - 3
    else:                                                    # snow nearly up to the rail, thwarts showing
        m, verts = 9, []
        for i in range(n - 1):
            for k in range(m):
                q = k / (m - 1) * 2 - 1
                w, h = rib(i, .9)
                verts.append(at(place(i) + .02 * (i == 0), seat + h - .1 + .12 * (1 - q * q) * (1 + .5 * lump(i * .35, q, seed)), q * max(.01, w - .03)))
        a = n - 1
        for i in (6, 12, 18):
            box(wood("z", light=0xb09a7c, dark=0x5a4836), place(i), seat + rib(i, .9)[1] + .03, 0, .24, .035, 2 * rib(i, .9)[0] - .05)
            ridge([(place(i), seat + rib(i, .9)[1] + .048, (k / 6 - .5) * 2 * (rib(i, .9)[0] - .12)) for k in range(7)], .2, .07, i)
        for z in (-.22, .2):                                 # oars laid along the thwarts
            y = seat + rib(12, .9)[1] + .16
            rod(trim, (-length * .3, y, z), (length * .2, y + .02, z * .8), .024, n=8)
            box(trim, length * .2 + .3, y + .02, z * .78, .66, .02, .14, .006)
    mesh("snow", verts, [(i * m + k, i * m + k + 1, i * m + m + k + 1, i * m + m + k) for i in range(a - 1) for k in range(m - 1)], snow(), True, (0, 1, 0))


def IceSkiffOver():
    """White skiff upside down on trestles, 6.2 m."""
    skiff(6.2, 2.1, 0xe4e0d2, 0x7c2f27, True, 3)


def IceSkiffTarred():
    """Small tarred boat upside down on trestles, 5.1 m."""
    skiff(5.1, 1.85, 0x2b2a28, 0x1f1d1c, True, 7)


def IceSkiffCradle():
    """Ochre and white boat upright in its cradle, 7.4 m."""
    skiff(7.4, 2.4, 0xc99a3c, 0x7c2f27, False, 5)


def IceSledge():
    """Cargo sledge, 3 m long, front to +x. Origin: deck under its middle."""
    runner, slat, post, iron = wood("x", light=0xa28c70, dark=0x4d3d2e), wood("z", light=0xa99579, dark=0x54432f), wood("y", light=0xa28c70, dark=0x4d3d2e), steel(None, .7, .9)
    for s in (-1, 1):
        z = s * .5
        path = [(-1.5, .07, z), (.95, .07, z), (1.2, .1, z), (1.4, .18, z), (1.56, .32, z), (1.64, .5, z)]
        for a, b in zip(path, path[1:]):
            way = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            long = math.hypot(b[0] - a[0], b[1] - a[1])
            box(runner, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z, long + .03, .1, .07, .008, (way, "z"))
            box(iron, (a[0] + b[0]) / 2 + .055 * math.sin(math.radians(way)), (a[1] + b[1]) / 2 - .055 * math.cos(math.radians(way)), z, long + .02, .012, .06, .002, (way, "z"))
        for x in (-1.2, -.4, .4, 1.05):
            box(post, x, .22, z, .07, .24, .06)
            ring(cord(0xb9a883, .03), (x, .3, z), .055, .009, "y", 10, 5, rise=.018, turns=3)
        box(runner, -.07, .355, z, 2.75, .07, .07, .008)
        rod(runner, (1.3, .36, z), (1.64, .5, z), .03, n=8)
        rod(post, (-1.3, .36, z), (-1.52, 1.12, z), .03, .026, 9)
    for i in range(13):
        box(slat, -1.32 + i * .2, .41, .004 * math.sin(i * 5), .15, .035, 1.18, .006)
    rod(slat, (-1.52, 1.12, -.6), (-1.52, 1.12, .6), .03, n=10)
    rod(slat, (1.64, .5, -.56), (1.64, .5, .56), .032, n=10)
    line = cord(0xb9a883, .04)
    tube(line, bend([(1.64, .52, -.4), (1.74, .36, -.34), (1.95, .04, -.12), (2.12, .02, .12), (1.98, .02, .34), (1.76, .3, .4), (1.64, .52, .4)]), .013, 6)
    crate(-.75, .43, .12, 88, 0xb8bcb8)
    ring(line, (.45, .47, -.1), .26, .02, "y", 24, 7, wobble=.01, rise=.036, turns=4)
    cap(.2, .43, .1, 1.1, .95, .05, 3, 0, 8, 8, -.05)
    dome(snow(), -.75, .72, .12, .34, .24, .14, 4, 18, 5, .4)
    dome(snow(), .62, .42, .2, .5, .34, .12, 7, 18, 5, .5, .25)


def IceHandcart():
    """Two-wheeled quay cart resting on its handles, 2.7 m long, handles to -x. Origin: deck under its axle."""
    side, slat, post, iron = wood("x", paint=0x3d6170, worn=.5), wood("z", light=0xa99579, dark=0x54432f), wood("y", **GREY), steel(None, .7, .9)
    y, tilt = .43, -11                                       # axle height, and the bed's lean toward the handles
    c, s_ = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

    def lean(x, h):
        """Point on the leaning bed. x: along it, h: above the axle."""
        return x * c - h * s_, y + x * s_ + h * c
    rod(iron, (0, y, -.72), (0, y, .72), .028, n=10)
    for s in (-1, 1):
        z = s * .66
        ring(wood("y", light=0x9b866a, dark=0x4b3b2e), (0, y, z), .385, .032, "z", 32, 7)
        ring(iron, (0, y, z), .42, .012, "z", 32, 5)
        turned(wood("z", light=0x9b866a, dark=0x4b3b2e), (0, y, z), [(.05, -.09), (.075, -.06), (.08, 0), (.075, .06), (.05, .09)], 14, "z")
        for i in range(10):
            t = i * math.tau / 10
            rod(post, (.07 * math.cos(t), y + .07 * math.sin(t), z), (.37 * math.cos(t), y + .37 * math.sin(t), z), .019, .016, 7)
        a, b = lean(-1.95, .1), lean(.85, .1)
        rod(wood("x", light=0xa28c70, dark=0x4d3d2e), (*a, s * .42), (*b, s * .42), .036, n=9)
        q = lean(.0, .3)
        box(side, q[0], q[1], s * .5, 1.6, .28, .03, .005, (tilt, "z"))
        for x in (-.72, 0, .72):
            q = lean(x, .27)
            box(post, q[0], q[1], s * .53, .06, .4, .035, .005, (tilt, "z"))
        a, b = lean(-1.2, .1), (lean(-1.25, 0)[0], .0)
        rod(post, (*a, s * .42), (*b, s * .42), .028, n=8)
    for i in range(12):
        q = lean(-.77 + i * .14, .145)
        box(slat, q[0], q[1], 0, .132, .028, .98, .004, (tilt, "z"))
    q = lean(.8, .3)
    box(wood("z", paint=0x3d6170, worn=.5), q[0], q[1], 0, .03, .28, .98, .005, (tilt, "z"))
    for x, h, a, b, d, k in ((-.1, .16, .6, .4, .24, 2), (.42, .16, .28, .36, .18, 5)):
        q = lean(x, h)
        dome(snow(), q[0], q[1], 0, a, b, d, k, 24, 6, .45, .1, .02)


def IceTimber():
    """Stack of 22 logs between stakes, 6 m long along x. Origin: deck under its middle."""
    rng, bark = random.Random(6), [wood("x", light=a, dark=b, rough=.9) for a, b in ((0x7d6a57, 0x352a22), (0x8d7f6e, 0x3d332a))]
    ends = wood("y", light=0xd0b083, dark=0x8a6640)
    for x in (-2, 0, 2):
        box(wood("z", **GREY), x, .07, 0, .18, .14, 2.7)
    k = 0
    for j, count in enumerate((7, 6, 5, 4)):
        for i in range(count):
            r, q = rng.uniform(.165, .19), rng.uniform(-.2, .2)
            z, y, long = (i - (count - 1) / 2) * .372, .14 + .185 + j * .318, rng.uniform(2.85, 3.05)
            n, points = 12, []
            for a in range(8):                               # a slightly crooked log
                t = a / 7
                for b in range(n):
                    g = b * math.tau / n
                    w = r * (1.06 - .14 * t) * (1 + .035 * math.sin(3 * g + k))
                    points.append(at(q - long + 2 * long * t, y + .012 * math.sin(t * 5 + k) + w * math.sin(g), z + .012 * math.sin(t * 7 + k * 2) + w * math.cos(g)))
            mesh("log", points, [(a * n + b, a * n + (b + 1) % n, a * n + n + (b + 1) % n, a * n + n + b) for a in range(7) for b in range(n)], bark[k % 2], True)
            for e, w in ((-1, r * 1.05), (1, r * .915)):
                disc = [at(q + e * long, y + .012 * math.sin((2.5 + e * 2.5) + k) + w * math.sin(b * math.tau / n), z + .012 * math.sin((3.5 + e * 3.5) + k * 2) + w * math.cos(b * math.tau / n)) for b in range(n)]
                mesh("end", disc, [tuple(range(n))], ends, out=(e, 0, 0))
            k += 1
            if i in (0, count - 1) or j == 3:                # snow on what lies open to the sky
                ridge([(q - long + .12 + (2 * long - .24) * a / 14, y + r - .02, z) for a in range(15)], .3, .1 + .05 * (j == 3), k)
    for x in (-2.2, 2.2):
        for s in (-1, 1):
            rod(wood("y", **GREY), (x, 0, s * 1.42), (x, 1.75, s * 1.46), .06, .05, 9)
            dome(snow(), x, 1.74, s * 1.46, .07, .07, .06, 3, 10, 3, .5)
        tube(steel(None, .6, .9), [(x + .02, 1.45, -1.44), (x + .02, 1.52, -.6), (x + .02, 1.54, 0), (x + .02, 1.52, .6), (x + .02, 1.45, 1.44)], .012, 5)


def IceDerrick():
    """Timber derrick with a hand winch, 7.1 m high, boom to +x. Origin: deck under the mast. The boom reaches 4.4 m."""
    mast, boom, iron = wood("y", light=0xa9977d, dark=0x4d3f33), wood("x", light=0xb08d5c, dark=0x5d4229), steel(None, .7, .9)
    wire, coat = steel(None, .3, .4, True, name="wire"), steel(0x3f5558, .5, .8)
    for s in (-1, 1):
        box(wood("x", **GREY), 0, .11, s * .5, 1.9, .22, .24, .015)
        box(wood("z", **GREY), s * .55, .3, 0, .24, .18, 1.5, .015)
        rod(wood("y", **GREY), (-.62, .34, s * .58), (-.05, 2.7, s * .07), .075, n=10)
        for x in (-.55, .55):
            bolt(iron, x, .39, s * .5, .03, "y", .025)
    turned(mast, (0, .2, 0), [(.19, 0), (.185, 1), (.15, 5.6), (.13, 6.8), (.06, 6.86)], 20)
    for h, r in ((.45, .2), (1.35, .19), (2.68, .18), (6.35, .15), (6.75, .142)):
        turned(iron, (0, h, 0), [(r - .02, 0), (r, .004), (r, .07), (r - .02, .074)], 20)
    foot, tip = Vector((.26, 1.45, 0)), Vector((4.4, 5.45, 0))
    way = (tip - foot).normalized()
    rod(boom, tuple(foot + way * .1), tuple(foot + way * 3), .1, .115, 16)
    rod(boom, tuple(foot + way * 3), tuple(tip), .115, .075, 16)
    for q, r in ((.16, .112), (.5, .112), (5.4, .092), (5.62, .088)):
        c = foot + way * q
        rod(iron, tuple(c), tuple(c + way * .07), r, n=16)
    box(iron, .22, 1.44, 0, .14, .2, .26, .01)               # gooseneck
    rod(iron, (.26, 1.3, 0), (.26, 1.6, 0), .03, n=10)
    for s in (-1, 1):                                        # stays and topping lift
        rod(wire, (0, 6.72, s * .1), (-.72, .4, s * .62), .011, n=5)
        rod(wire, (0, 6.72, s * .06), tuple(tip - way * .3 + Vector((0, .08, s * .05))), .01, n=5)

    def block(x, y, z):
        """Wooden pulley block with its sheave. x, y, z: its middle."""
        for s in (-1, 1):
            turned(wood("y", light=0xa9835a, dark=0x5d4229), (x, y, z + s * .045), [(.03, -.012), (.1, -.01), (.105, 0), (.1, .01), (.03, .012)], 18, "z")
        turned(iron, (x, y, z), [(.09, -.025), (.075, 0), (.09, .025)], 18, "z")
        rod(iron, (x, y, z - .08), (x, y, z + .08), .016, n=8)
    head = tip + Vector((.02, -.24, 0))
    rod(iron, tuple(tip + Vector((.0, -.05, 0))), tuple(head + Vector((0, .1, 0))), .016, n=7)
    block(*head)
    low = Vector((head.x + .02, 2.25, 0))
    for s in (-1, 1):
        rod(wire, tuple(head + Vector((s * .08, 0, 0))), tuple(low + Vector((s * .07, .08, 0))), .009, n=5)
    block(*low)
    tube(iron, [(low.x, 2.16, 0), (low.x, 1.98, 0), (low.x + .06, 1.93, 0), (low.x + .1, 1.85, 0), (low.x + .04, 1.76, 0), (low.x - .05, 1.78, 0), (low.x - .07, 1.85, 0)], .019, 8)
    axle = Vector((-.42, 1.02, 0))                           # hand winch on the mast's back
    for s in (-1, 1):
        box(coat, -.4, .8, s * .33, .5, .86, .035, .01)
        box(coat, -.4, 1.02, s * .355, .2, .2, .04, .02)
    rod(steel(None, .5, .8), tuple(axle - Vector((0, 0, .31))), tuple(axle + Vector((0, 0, .31))), .1, n=18)
    for i in range(9):
        ring(wire, (axle.x, axle.y, -.24 + i * .05), .112, .014, "z", 20, 5)
    gear = Vector((-.42, 1.02, .4))
    turned(iron, tuple(gear), [(.24, -.02), (.25, -.018), (.25, .018), (.24, .02)], 36, "z")
    turned(iron, (-.42, 1.33, .4), [(.055, -.025), (.065, -.02), (.065, .02), (.055, .025)], 14, "z")
    rod(iron, (-.42, 1.33, .3), (-.42, 1.33, .52), .018, n=8)
    tube(iron, [(-.42, 1.33, .52), (-.6, 1.52, .52), (-.6, 1.52, .56)], .017, 7)
    rod(wood("z"), (-.6, 1.52, .54), (-.6, 1.52, .72), .024, n=9)
    rod(wire, (-.35, 1.12, 0), (-.16, 6.3, 0), .01, n=5)
    block(-.05, 6.42, 0)
    rod(wire, (.02, 6.5, 0), tuple(tip - way * .15 + Vector((0, .12, 0))), .009, n=5)
    line = cord(0xb9a883, .05)
    ring(line, (.18, 1.0, .2), .16, .018, "x", 20, 7, 1.5, rise=.03, turns=3)
    dome(snow(), 0, 7.04, 0, .16, .15, .13, 4, 14, 4, .45)
    ridge([tuple(foot + way * (.9 + i * .42) + Vector((0, .115, 0))) for i in range(11)], .12, .06, 5)
    dome(snow(), .2, -.02, 0, 1.05, .95, .52, 6, 30, 7, .5, .12)


# ---------------------------------------------------------------- the Northbound's controls. Every front is toward +x, and z runs to the reader's right.

GREEN, LIT = 0x1f9a83, 0xf0e3c4                              # start buttons, and lamps with a white lens


def enamel(code):
    """Glossy plastic or enamel of a knob, button or lens. code: colour."""
    return plain(code, .3, 10, .0002, .2)


def lever(x, y, z, lean, knob, high=.2):
    """Hand lever in a rubber boot on a panel. x, y, z: foot of the boot. lean: how far its top is toward +x. knob: material. high: length of the rod."""
    rubber = plain(0x1c2122, .8, 60, .0008, .4)
    turned(rubber, (x, y, z), [(.045, 0), (.042, .012), (.034, .02), (.036, .032), (.024, .042), (.014, .055)], 14)
    rod(stainless(), (x, y + .038, z), (x + lean, y + .038 + high, z), .008, n=8)
    turned(knob, (x + lean, y + .033 + high, z), [(.014, 0), (.026, .014), (.031, .032), (.026, .05), (.012, .06), (0, .062)], 14)


def button(x, y, z, r, code, n=16):
    """Push button in a metal collar. x: the panel's face. r: radius of the coloured cap."""
    zinc = steel(None, .3, .3, True)
    turned(plain(0x15191b, .5, 30, .0003, .3), (x, y, z), [(r * 1.55, 0), (r * 1.55, r * .12), (r * 1.45, r * .18)], n, "x")
    turned(zinc, (x, y, z), [(r * 1.36, 0), (r * 1.36, r * .42), (r * 1.26, r * .5), (r * 1.08, r * .5), (r * 1.08, r * .3)], n, "x")
    turned(enamel(code), (x, y, z), [(r, 0), (r, r * .62), (r * .92, r * .74), (r * .7, r * .7), (0, r * .64)], n, "x")


def lamp(x, y, z, r, code, n=16):
    """Signal lamp with a domed lens in a metal bezel. x: the panel's face. r: radius of the lens."""
    zinc = steel(None, .3, .3, True)
    turned(zinc, (x, y, z), [(r * 1.4, 0), (r * 1.4, r * .2), (r * 1.25, r * .4), (r * 1.04, r * .4), (r * 1.04, r * .25)], n, "x")
    turned(plain(code, .12, 8, .0002, .1), (x, y, z), [(r, r * .2), (r, r * .5), (r * .86, r * .78), (r * .55, r * .98), (0, r * 1.06)], n, "x")


def halt(x, y, z, r, n=18):
    """Red mushroom stop button on a yellow ring. x: the panel's face. r: radius of the mushroom."""
    turned(enamel(SAFETY), (x, y, z), [(r * 1.4, 0), (r * 1.4, r * .1), (r * 1.3, r * .16)], n, "x")
    turned(steel(None, .3, .3, True), (x, y, z), [(r * .62, r * .1), (r * .62, r * .6)], n, "x")
    turned(enamel(0xb93020), (x, y, z), [(r * .7, r * .55), (r, r * .66), (r, r * .86), (r * .9, r * 1.04), (r * .5, r * 1.16), (0, r * 1.2)], n, "x")


def toggle(x, y, z, up, s=1.0):
    """Bat-handle switch. x: the panel's face. up: 1 for on, -1 for off. s: scale."""
    zinc = steel(None, .3, .3, True)
    turned(zinc, (x, y, z), [(.011 * s, 0), (.011 * s, .004 * s), (.0085 * s, .005 * s), (.0075 * s, .012 * s)], 6, "x", False)
    rod(zinc, (x + .01 * s, y, z), (x + .038 * s, y + up * .018 * s, z), .0032 * s, .0055 * s, 8)


def plate(text, back, ink, x, y, z, wide, high, letter):
    """Screwed name plate with flat painted lettering. back, ink: colours. x: the panel's face. wide, high: size. letter: capital height, less when the words are too long."""
    data = bpy.data.curves.new(text, "FONT")                 # the same letters as words() paints, only to measure them
    data.body, data.size, data.space_character, data.offset = text, letter / .7, 1.06, letter * .014
    curve = bpy.data.objects.new(text, data)
    bpy.context.scene.collection.objects.link(curve)
    bpy.context.view_layer.update()
    fit = min(1, (wide - .085) / curve.dimensions.x)         # share of their natural width that leaves room for the screws
    bpy.data.objects.remove(curve)
    stretch = max(fit, .8)                                   # narrow the letters by a fifth at most, then make them smaller
    letter *= fit / stretch
    sheet = box(steel(back, .2, .25, name=f"plate {back:x}"), x + .005, y, z, .01, high, wide, .002)
    for s in (-1, 1):
        turned(steel(None, .3, .4, True), (x + .01, y, z + s * (wide / 2 - .016)), [(.007, 0), (.006, .002), (0, .003)], 8, "x")
    words(text, ink, [sheet], y, z, letter, stretch, worn=.12)


def cabinet(title, back):
    """Steel switch box, .81 wide, .66 high and .23 deep, with start, lamp and stop. Origin: its middle. title, back: its name plate's words and colour."""
    slate, iron, rubber = steel(0x26343b, .4, .8, name="slate"), steel(None, .6, .8), plain(0x1c2122, .8, 60, .0008, .4)
    box(slate, -.008, 0, 0, .214, .66, .81, .012)
    box(slate, .1, -.002, 0, .02, .6, .75, .008)             # door
    box(slate, .012, .336, 0, .27, .014, .85, .004, (4, "z"))                               # drip hood
    for y in (-.2, .2):
        rod(iron, (.108, y - .04, -.385), (.108, y + .04, -.385), .01, n=8)
    box(iron, .116, 0, .345, .014, .1, .026, .004)           # latch
    for y in (-.27, .27):
        for z in (-.345, .345):
            bolt(iron, .108, y, z, .008, "x", .008)
    for z in (-.2, 0, .2):                                   # cable glands
        turned(iron, (-.03, -.33, z), [(.024, 0), (.024, -.018), (.016, -.022), (.016, -.034)], 10)
        tube(rubber, [(-.03, -.35, z), (-.035, -.4, z), (-.075, -.43, z), (-.112, -.44, z)], .011, 6)
    plate(title, back, 0xe6dfca, .11, .176, 0, .68, .17, .1)
    button(.11, -.049, -.225, .044, GREEN)
    lamp(.11, -.049, 0, .044, LIT)
    halt(.11, -.049, .225, .046)
    plate("STOP", STOP, 0xe6dfca, .11, -.2, .225, .19, .075, .042)


def CircBox():
    """Switch box of the live wells' pumps. Origin: the box's middle."""
    cabinet("CIRC / 2 AUX", 0x26343b)


def CraneStand():
    """The deck crane's local stop, on its post. Origin: middle of the box, 1.13 above the deck."""
    cabinet("LOCAL STOP", STOP)
    slate, iron = steel(0x26343b, .4, .8, name="slate"), steel(None, .6, .8)
    box(slate, 0, -.73, 0, .13, .8, .13, .012)
    box(slate, 0, -.35, 0, .2, .02, .34, .004)
    box(iron, 0, -1.121, 0, .3, .018, .3, .004)
    for a in (-.115, .115):
        for z in (-.115, .115):
            bolt(iron, a, -1.112, z, .013, "y", .012)
        box(slate, a * .75, -1.04, 0, .05, .15, .012, .003, (a * 260, "z"))                  # gussets


def HaulerBrake():
    """The pot hauler's brake stand. Origin: deck under its middle. Red lever: brake. Yellow lever: haul speed. The rail's signal lamp stands on its top."""
    slate, tin, iron = steel(0x26343b, .4, .8, name="slate"), stainless(), steel(None, .6, .8)
    rubber = plain(0x1c2122, .8, 60, .0008, .4)
    box(slate, 0, .53, 0, .22, 1.0, .5, .014)
    box(slate, 0, .03, 0, .3, .06, .58, .01)
    for a in (-.13, .13):
        for z in (-.24, .24):
            bolt(iron, a, .058, z, .012, "y", .012)
    box(slate, .113, .5, 0, .014, .82, .42, .008)            # door
    for y in (.2, .8):
        rod(iron, (.12, y - .04, -.215), (.12, y + .04, -.215), .01, n=8)
    box(iron, .126, .5, .18, .016, .09, .024, .004)
    for i in range(5):                                       # louvres
        box(slate, .122, .2 + i * .035, 0, .012, .01, .26, .002, (30, "z"))
    box(tin, 0, 1.055, 0, .27, .05, .56, .012)
    for z, code, lean in ((-.14, 0xb93020, .03), (.14, SAFETY, -.02)):
        box(rubber, .02, 1.082, z, .15, .006, .1, .003)      # slot plate
        lever(.02, 1.084, z, lean, enamel(code), .19)
    turned(steel(None, .3, .4, True), (.118, .93, -.1), [(.05, 0), (.05, .025), (.055, .028), (.055, .036), (.046, .038)], 20, "x")   # pressure gauge
    turned(enamel(0xece6d2), (.15, .93, -.1), [(.046, 0), (0, .001)], 20, "x")
    halt(.12, .93, .1, .034)
    plate("BRAKE", STOP, 0xe6dfca, .12, .745, 0, .4, .17, .1)
    for i, z in enumerate((-.15, -.05, .05, .15)):           # hoses to the hauler
        tube(rubber, [(-.1, .3 + i * .03, z), (-.17, .28 + i * .03, z), (-.2, .16, z + .01), (-.21, .015, z + .03)], .013, 6)


def IntakePanel():
    """Back plate of the live crab intake, 1.14 wide and 1.02 high. Origin: its middle. Two lamps, and two rubber stops for the lid."""
    green, iron, zinc = steel(0x1d4f45, .4, .9, name="intake green"), steel(None, .6, .8), steel(None, .4, .5, True)
    rubber = plain(0x1c2122, .8, 60, .0008, .4)
    box(green, .02, 0, 0, .016, 1.0, 1.12, .003)
    for z in (-.556, .556):                                  # folded edges
        box(green, -.005, 0, z, .07, 1.02, .03, .006)
    box(green, -.005, .495, 0, .07, .03, 1.14, .006)
    box(green, -.02, -.495, 0, .05, .03, 1.1, .004)
    for y in (-.35, 0, .35):                                 # stiffeners behind it
        box(green, -.012, y, 0, .05, .04, 1.08, .004)
    for y in (-.43, -.15, .15, .43):
        for z in (-.515, .515):
            bolt(iron, .028, y, z, .011, "x", .01)
    for z, code in ((-.245, GREEN), (.245, LIT)):
        box(plain(0x1c2122, .6, 40, .0005, .4), .036, .328, z, .02, .2, .2, .012)                # lamp's housing
        lamp(.046, .328, z, .058, code, 20)
        for k in (-1, 1):
            tube(iron, [(.044, .328 + k * .09, z - .05), (.12, .328 + k * .055, z - .03), (.13, .328 + k * .05, z), (.12, .328 + k * .055, z + .03), (.044, .328 + k * .09, z + .05)], .005, 6)
        tube(zinc, [(.045, .42, z), (.045, .455, z), (.045, .47, z * .9), (.045, .47, 0)], .011, 8)                # conduit along the top
    box(zinc, .05, .47, 0, .045, .05, .09, .006)
    plate("WAIT FOR TANK", HAUL, 0x1d2022, .028, .055, 0, 1.0, .19, .11)
    for z in (-.38, .38):                                    # lid stops
        turned(iron, (.028, -.378, z), [(.085, 0), (.085, .012), (.05, .014), (.05, .07)], 18, "x")
        turned(rubber, (.028, -.378, z), [(.058, .06), (.068, .075), (.068, .13), (.058, .15), (.03, .157), (0, .158)], 18, "x")
        for t in range(3):
            bolt(iron, .038, -.378 + .067 * math.cos(t * 2.1), z + .067 * math.sin(t * 2.1), .007, "x", .008)


def SortButtons():
    """Stop and start of the receiving rollers. Origin: middle of its box, .35 wide."""
    slate, iron = steel(0x26343b, .4, .8, name="slate"), steel(None, .6, .8)
    box(slate, -.008, 0, 0, .134, .23, .35, .016)
    box(slate, .062, 0, 0, .012, .19, .31, .005)
    for y in (-.08, .08):
        for z in (-.14, .14):
            bolt(iron, .067, y, z, .006, "x", .006)
    halt(.068, -.003, .084, .036)
    button(.068, -.003, -.084, .034, GREEN)
    turned(iron, (-.01, -.115, 0), [(.022, 0), (.022, -.018), (.015, -.022), (.015, -.04)], 10)


def BreakerSet():
    """Three lamps over a circuit breaker, for one door of the engine room's switchboard. Origin: the door's face, between the outer lamps."""
    dark, iron = plain(0x1b2022, .55, 40, .0005, .4), steel(None, .6, .8)
    for z, code in ((-.202, 0x2fae62), (0, HAUL), (.202, 0xb93020)):
        lamp(0, 0, z, .038, code)
    box(dark, .045, -.314, 0, .09, .29, .268, .01)           # breaker's case
    box(dark, .1, -.314, 0, .03, .19, .17, .008)
    for y in (-.13, .13):
        for z in (-.11, .11):
            bolt(iron, .09, -.314 + y, z, .006, "x", .005)
    box(enamel(SAFETY), .118, -.314, 0, .008, .14, .14, .003)                                  # escutcheon behind the handle
    turned(enamel(0xb93020), (.12, -.314, 0), [(.052, 0), (.052, .02), (.046, .028), (0, .028)], 20, "x")
    box(enamel(0xb93020), .162, -.314, 0, .05, .13, .034, .01)                                 # handle, upright: on


def ReturnPipe():
    """Pipe and valve body under the live wells' return lever. Origin: the lever's spindle, .26 above the well's rim."""
    zinc, iron, brass = steel(None, .4, .5, True), steel(None, .6, .8), steel(0x9a7a3c, .3, .3, name="brass")
    turned(iron, (0, -.257, 0), [(.075, 0), (.075, .014), (.04, .018), (.04, .03)], 16)
    for i in range(4):
        bolt(iron, .058 * math.cos(i * math.tau / 4 + .8), -.243, .058 * math.sin(i * math.tau / 4 + .8), .007, "y", .008)
    turned(zinc, (0, -.24, 0), [(.03, 0), (.03, .09)], 16)
    turned(brass, (0, -.155, 0), [(.04, 0), (.04, .02), (.034, .024), (.046, .045), (.046, .065), (.034, .085), (.024, .09), (.024, .108)], 16)


def helmlever(code):
    """One engine lever on the wheelhouse counter, .11 wide. Origin: middle of its housing. code: colour of the grip."""
    slate, tin, dark = steel(0x26343b, .3, .4, name="slate"), stainless(), plain(0x15191b, .5, 30, .0003, .3)
    box(slate, 0, -.02, 0, .23, .1, .108, .012)
    box(slate, -.15, -.02, 0, .09, .06, .07, .004)           # bracket to the counter
    turned(slate, (0, .025, -.044), [(.076, 0), (.082, .006), (.082, .082), (.076, .088)], 28, "z")
    ring(dark, (0, .025, 0), .079, .007, "z", 28, 6)         # slot that the lever runs in
    for s in (-1, 1):
        turned(tin, (0, .025, s * .044), [(.024, 0), (.022, s * .006), (0, s * .007)], 14, "z")
    rod(tin, (.02, .08, 0), (.085, .27, 0), .0085, n=10)
    turned(tin, (.085, .262, 0), [(.013, 0), (.016, .004), (.016, .012)], 12)
    turned(enamel(code), (.087, .272, 0), [(.018, 0), (.027, .01), (.032, .035), (.032, .055), (.026, .074), (.014, .084), (0, .086)], 18)


def HelmThrottle():
    """Engine speed lever with a red grip. Origin: middle of its housing."""
    helmlever(0xb93020)


def HelmClutch():
    """Ahead and astern lever with a black grip. Origin: middle of its housing."""
    helmlever(0x15191b)


def HelmDash():
    """Small controls on the wheelhouse dash, 3.8 wide. Origin: the ship's centre line, 3.9 above deck, on the front of the buttons' panel."""
    dark, tin, iron = plain(0x15191b, .5, 30, .0003, .3), stainless(), steel(None, .6, .8)
    for z in (-1.72, -.375):                                 # three buttons under each gauge plate
        box(dark, -.004, .093, z, .012, .05, .2, .003)
        for k, code in ((-.065, 0xb93020), (0, GREEN), (.065, LIT)):
            button(.002, .093, z + k, .0145, code, 12)
    box(iron, -.003, -.083, -1.008, .024, .118, .98, .004)   # row of lit switches
    for i in range(9):
        z, code = -1.436 + .107 * i, HAUL if i % 3 == 0 else GREEN
        box(dark, .014, -.083, z, .02, .1, .088, .005)
        box(tin, .025, -.066, z, .008, .05, .058, .003)
        box(plain(code, .15, 8, .0002, .1), .031, -.066, z, .012, .038, .046, .004, (6, "z"))
        toggle(.024, -.112, z, 1, .8)
    box(iron, -.003, -.093, 1.069, .024, .1, .56, .004)      # four rotary knobs for the chart
    for i in range(4):
        z = .85 + .146 * i
        turned(tin, (.009, -.093, z), [(.04, 0), (.04, .003), (.036, .005)], 20, "x")
        turned(dark, (.012, -.093, z), [(.032, 0), (.03, .012), (.024, .016), (.022, .036), (.018, .04), (0, .041)], 18, "x")
        box(dark, .042, -.093, z, .03, .046, .011, .003, (-35 + 30 * i, "x"))
    for z in (-.64, 1.506):                                  # keys beside each screen
        box(dark, .024, .2825, z, .012, .33, .036, .004)
        for i in range(6):
            box(plain(GREEN if i == 2 else 0x59646a, .45, 20, .0003, .3), .034, .15 + .053 * i, z, .016, .034, .024, .005)


def HelmWheel():
    """Ship's wheel and its shaft, .56 across. Origin: middle of the wheel. The dash is .4 behind it."""
    tin, iron, grip = stainless(), steel(None, .6, .8), plain(0x231a16, .7, 90, .001, .4, "wheel grip")
    ring(grip, (0, 0, 0), .262, .02, "x", 56, 10)
    for i in range(24):                                      # stitched seams of its cover
        t = i * math.tau / 24
        c, s = math.cos(t), math.sin(t)
        ring_ = [(.0208 * math.cos(q * math.tau / 10), (.262 + .0208 * math.sin(q * math.tau / 10)) * c, (.262 + .0208 * math.sin(q * math.tau / 10)) * s) for q in range(10)]
        tube(plain(0x3a2c25, .8, 90, .0005, .3), ring_, .0016, 4, True)
    for i in range(6):
        t = i * math.tau / 6
        c, s = math.cos(t), math.sin(t)
        tube(tin, [(.012, .03 * c, .03 * s), (.012, .09 * c, .09 * s), (.004, .18 * c, .18 * s), (0, .248 * c, .248 * s)], .0085, 8)
    cap = cord(0xd9cfb4, .012)
    for i in range(7):                                       # rope whipping that marks the rudder amidships
        t = (i - 3) * .037
        points = [(.0225 * math.cos(q * math.tau / 10), (.262 + .0225 * math.sin(q * math.tau / 10)) * math.cos(t), (.262 + .0225 * math.sin(q * math.tau / 10)) * math.sin(t)) for q in range(10)]
        tube(cap, points, .0052, 5, True)
    turned(tin, (-.03, 0, 0), [(.05, 0), (.058, .006), (.058, .04), (.05, .05), (.036, .056), (.034, .068), (.026, .074), (0, .076)], 24, "x")
    for i in range(6):
        t = i * math.tau / 6 + math.pi / 6
        bolt(iron, .018, .045 * math.cos(t), .045 * math.sin(t), .005, "x", .006)
    turned(tin, (-.24, 0, 0), [(.032, 0), (.032, .22)], 18, "x")
    slate = steel(0x26343b, .3, .4, name="slate")
    turned(slate, (-.402, 0, 0), [(.15, 0), (.15, .014), (.138, .022), (.085, .034), (.07, .06), (.062, .15), (.055, .19), (.044, .2)], 28, "x")
    for i in range(6):
        t = i * math.tau / 6
        bolt(iron, -.386, .118 * math.cos(t), .118 * math.sin(t), .008, "x", .008)
    turned(tin, (.0, .124, .215), [(.012, 0), (.012, .05)], 10, "x")                               # spinner knob
    turned(enamel(0x3a1f14), (.045, .124, .215), [(.014, 0), (.026, .01), (.029, .028), (.024, .046), (.012, .054), (0, .055)], 18, "x")


def HelmOverhead():
    """Switches over the wheelhouse windows, 3.9 wide. Origin: the ship's centre line, 5.44 above deck, on the front of the plain switch plates."""
    dark, iron, slate = plain(0x15191b, .5, 30, .0003, .3), steel(None, .6, .8), steel(0x26343b, .3, .4, name="slate")
    codes = (LIT, 0xb93020, GREEN, 0x2a3236)
    for i in range(32):                                      # single breakers left and right of the main panels
        z = -1.53 + .121 * i
        if -1.27 < z < 1.45:
            continue
        box(slate, -.018, .03, z, .036, .178, .112, .004)
        box(plain(codes[i % 4], .15, 8, .0002, .1), .002, .078, z, .008, .03, .056, .003)
        box(dark, .003, -.008, z, .01, .08, .05, .003)
        box(dark, .012, -.008, z, .02, .05, .032, .005, (-14 if i % 4 else 14, "z"))
        for y in (-.045, .105):
            bolt(iron, 0, y, z, .004, "x", .003)
    for g in range(7):                                       # seven panels: a lamp, a button and a switch in each column
        z = -1.086 + .3887 * g
        box(slate, .002, .009, z, .076, .22, .378, .008)
        box(dark, .042, .009, z, .008, .196, .354, .003)
        for y in (-.08, .098):
            for k in (-.168, .168):
                bolt(iron, .045, y, z + k, .004, "x", .003)
        for k, code in enumerate((0xb93020, LIT, 0xb93020, GREEN)):
            at_ = z - .1065 + .071 * k
            box(plain(codes[(g + k) % 4], .15, 8, .0002, .1), .048, .076, at_, .008, .022, .044, .003)
            button(.046, .02, at_, .014, code, 12)
            toggle(.046, -.05, at_, 1 if (g * 3 + k) % 5 else -1, 1.15)
    box(slate, .02, -.115, 1.546, .02, .15, .13, .006)       # lamp of the live wells' pumps, hung under the row
    lamp(.03, -.127, 1.546, .038, GREEN, 20)


# ---------------------------------------------------------------- the Northbound's deck gear
# These replace plain shapes of her R6 model, see NorthboundFit. Written with x to starboard, y up and z forward.

def slab(material, outline, push):
    """Flat plate cut to a shape. outline: Unity points round its edge. push: Unity vector of its thickness."""
    n, lift = len(outline), at(*push)
    points = [at(*p) for p in outline]
    points += [p + lift for p in points]
    faces = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    thing = mesh("slab", points, faces, material)
    edge = thing.modifiers.new("edge", "BEVEL")
    edge.width, edge.segments, edge.limit_method = min(.004, Vector(push).length * .3), 1, "ANGLE"
    return thing


def beam(material, stations, side=(0, 0, 1), cut=.18):
    """Box girder with cut corners. stations: (Unity point on its middle line, width along side, height) from one end to the other.
    side: Unity direction of its width. cut: share of its smaller size cut off each corner."""
    path, wide = [at(*s[0]) for s in stations], at(*side).normalized()
    points, faces, k = [], [], len(stations)
    for i, (_, w, h) in enumerate(stations):
        way = path[min(i + 1, k - 1)] - path[max(i - 1, 0)]
        up, c = way.cross(wide).normalized(), cut * min(w, h)
        for a, b in ((w / 2, h / 2 - c), (w / 2 - c, h / 2), (c - w / 2, h / 2), (-w / 2, h / 2 - c),
                     (-w / 2, c - h / 2), (c - w / 2, -h / 2), (w / 2 - c, -h / 2), (w / 2, c - h / 2)):
            points.append(path[i] + wide * a + up * b)
    for i in range(k - 1):
        faces += [(i * 8 + j, i * 8 + (j + 1) % 8, i * 8 + 8 + (j + 1) % 8, i * 8 + 8 + j) for j in range(8)]
    faces += [tuple(range(8)), tuple(range(8 * k - 8, 8 * k))]
    return mesh("beam", points, faces, material)


def mix(a, b, t):
    """Point between Unity points a and b. t: 0 at a, 1 at b."""
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def ram(paint, a, b, r, share=.55):
    """Hydraulic cylinder. paint: material of its barrel. a, b: Unity points of the two pins. r: barrel radius. share: how much of the length is barrel."""
    chrome, iron = plain(0xc9d0d2, .16, 30, .0001, .3, "chrome"), steel(None, .6, .8)
    long = (Vector(b) - Vector(a)).length
    rod(paint, mix(a, b, r * .75 / long), mix(a, b, share), r, n=22)
    rod(iron, mix(a, b, share - .025), mix(a, b, share + .012), r * 1.18, n=22)              # gland nut
    rod(iron, mix(a, b, r / long), mix(a, b, r * 1.6 / long), r * 1.12, n=22)
    rod(chrome, mix(a, b, share), mix(a, b, 1 - r * .5 / long), r * .52, n=16)
    for p in (a, b):                                         # eyes round the pins, which lie along z
        turned(iron, (p[0], p[1], p[2] - r * .7), [(r * .95, 0), (r * .95, r * 1.4)], 18, "z")
    for t in (.1, share - .06):                              # hose stubs
        q = mix(a, b, t)
        rod(iron, q, (q[0], q[1], q[2] + r * 1.5), r * .22, n=8)


def pin(x, y, half, r, z=0):
    """Hinge pin along z with a keeper plate at each end. half: from its middle to the outside of the plates it holds. r: radius."""
    iron = steel(None, .6, .8)
    for s in (-1, 1):
        turned(iron, (x, y, z + s * half), [(r * 1.5, 0), (r * 1.5, s * .012), (r, s * .014), (r, s * .034), (r * .8, s * .04), (0, s * .04)], 24, "z")
        box(iron, x, y + r * 1.5, z + s * (half + .012), r * 1.6, r * .6, .012, .003)


def rounded(x, y, r, first, last, n=10):
    """Points along an arc in the plane of x and y. first, last: degrees from +x toward +y."""
    return [(x + r * math.cos(math.radians(first + (last - first) * i / n)), y + r * math.sin(math.radians(first + (last - first) * i / n))) for i in range(n + 1)]


def swing(before, degrees):
    """Turn everything made since then about the vertical through the origin. before: set of objects to leave. degrees: from +x toward +z."""
    turn = Matrix.Rotation(math.radians(degrees), 4, "Z")
    bpy.context.view_layer.update()
    for thing in bpy.data.objects:
        if thing not in before:
            thing.data.transform(turn @ thing.matrix_world)
            thing.matrix_world = Matrix.Identity(4)


def flange(material, y, r, count, size=.02, thick=.03):
    """Bolted round foot plate. y: its underside. r: radius. count: bolts. size: of a bolt."""
    iron = steel(None, .6, .8)
    turned(material, (0, y, 0), [(r, 0), (r, thick - .005), (r - .005, thick)], 44)
    for i in range(count):
        t = i * math.tau / count
        bolt(iron, (r - size * 2.2) * math.cos(t), y + thick, (r - size * 2.2) * math.sin(t), size, "y", size)


def gussets(material, y, inner, outer, high, count, first=0.0):
    """Upright corner plates between a foot plate and a post. inner, outer: radii they span. high: height at the post."""
    for i in range(count):
        t = first + i * math.tau / count
        c, s = math.cos(t), math.sin(t)
        shape = ((inner, y), (outer, y), (outer, y + .03), (inner + .02, y + high), (inner, y + high))
        slab(material, [(q * c - .007 * s, h, q * s + .007 * c) for q, h in shape], (.014 * s, 0, -.014 * c))


def ShipCrane():
    """Knuckle-boom crane of the Northbound. Origin: deck under its post. The rope leaves its tip at (5.70, 5.47, 1.51)."""
    navy, iron = steel(0x26343b, .78, 2.0, name="old slate"), steel(None, .6, .8)
    amber = steel(HAUL, .81, 2.6, name="old haul")
    rubber, zinc = plain(0x15191b, .6, 60, .0006, .4, "hose"), steel(None, .35, .5, True)
    flange(navy, 0, .57, 16, .022, .035)
    gussets(navy, .035, .44, .55, .3, 8, .2)
    turned(striped(navy, HAUL, ((.40, .47), (1.42, 1.52))), (0, .03, 0), [(.455, 0), (.455, 1.55)], 48)
    for y in (.78, 1.18):                                    # welds between the rings of the post
        turned(navy, (0, y, 0), [(.455, 0), (.461, .004), (.461, .01), (.455, .014)], 48)
    turned(iron, (0, 1.58, 0), [(.455, 0), (.5, .012), (.5, .05), (.43, .055)], 48)                # slewing ring
    for i in range(44):                                      # its teeth
        t = i * math.tau / 44
        box(iron, .492 * math.cos(t), 1.665, .492 * math.sin(t), .036, .05, .034, 0, (-math.degrees(t), "y"))
    turned(iron, (0, 1.64, 0), [(.478, 0), (.478, .05), (.44, .052)], 48)
    turned(amber, (0, 1.69, 0), [(.5, 0), (.5, .045), (.47, .06), (.43, .075), (.41, .3), (.36, .44), (.3, .47), (0, .47)], 48)      # turning head
    for i in range(20):
        t = i * math.tau / 20 + .08
        bolt(iron, .478 * math.cos(t), 1.745, .478 * math.sin(t), .013, "y", .014)
    # Port side: the valve box and the crane's number.
    box(navy, -.5, .98, 0, .12, .44, .44, .012)
    box(navy, -.505, 1.21, 0, .16, .02, .48, .004)
    sign = box(steel(HAUL, .2, .25, name="crane number"), -.565, .98, 0, .012, .15, .4, .003)
    words("NB 02", 0x1b2226, [sign], .98, 0, .095, 1.0, worn=.12, both=True)
    for z in (-.18, .18):
        for y in (.8, 1.16):
            turned(iron, (-.56, y, z), [(.012, 0), (.012, -.008), (0, -.01)], 6, "x", False)
    for i in range(5):                                       # pipes from the deck to the turning joint
        z = -.09 + .045 * i
        tube(zinc, bend([(-.52, .0, z), (-.52, .1, z), (-.52, .3, z), (-.52, .5, z), (-.5, .77, z)], 3), .011, 7)
        tube(rubber, bend([(-.5, 1.2, z), (-.52, 1.34, z), (-.56, 1.6, z * 1.1), (-.5, 1.86, z * 1.2), (-.38, 1.95, z)], 4), .013, 7)
    for y in (.16, .56):
        box(iron, -.515, y, 0, .02, .035, .24, .003)
    was = set(bpy.data.objects)                              # all that turns with the boom, first straight along +x
    turned(navy, (-.24, 1.72, .5), [(.07, 0), (.07, .03), (.085, .035), (.085, .2), (.05, .215), (.05, .3), (0, .3)], 22)          # slewing motor
    box(amber, -.2, 1.78, .43, .26, .06, .22, .008)
    foot_, knee = (.04, 2.46), (.9, 5.9)                     # pins of the lower boom, as (along the boom, up)
    for s in (-1, 1):                                        # cheeks that hold the lower boom
        z = s * .2
        slab(amber, [(x, y, z) for x, y in [(-.33, 2.08), (.62, 1.98), (.62, 2.08), (.32, 2.3)] + rounded(foot_[0], foot_[1], .2, 0, 180) + [(-.33, 2.2)]], (0, 0, s * .035))
        slab(amber, [(x, 2.1, s * .235) for x in (-.05, .1)] + [(.1, 2.36, s * .235), (-.05, 2.36, s * .235)], (0, 0, s * .03))
    pin(*foot_, .265, .062)
    pin(.5, 2.06, .235, .035)
    low = lambda t: (foot_[0] + (knee[0] - foot_[0]) * t, foot_[1] + (knee[1] - foot_[1]) * t, 0)          # on the lower boom's middle line
    lean = Vector((knee[0] - foot_[0], knee[1] - foot_[1])).normalized()
    ahead = lambda t, d: (low(t)[0] + lean.y * d, low(t)[1] - lean.x * d, 0)                               # d metres in front of that line
    turned(amber, (*foot_, -.165), [(.17, 0), (.17, .33)], 28, "z")
    beam(amber, [(low(.0), .3, .3), (low(.1), .31, .4), (low(.5), .3, .42), (low(.9), .27, .33), (low(.965), .27, .3)])
    for s in (-1, 1):                                        # doubling plates on its sides
        slab(amber, [(*ahead(t, d)[:2], s * .15) for t, d in ((.44, .02), (.44, .17), (.62, .17), (.66, .08), (.66, .02))], (0, 0, s * .012))
        slab(amber, [(*ahead(t, d)[:2], s * .125) for t, d in ((.84, -.15), (.84, .15), (.955, .2))] + [(*p, s * .125) for p in rounded(knee[0], knee[1], .2, -30, 190)], (0, 0, s * .04))
    pin(*knee, .17, .062)
    first, second = ahead(.5, .27), ahead(.66, .25)          # lugs of the two rams on the lower boom
    for lug, r in ((first, .07), (second, .065)):
        for s in (-1, 1):
            root = [(lug[0] - .13, lug[1] - .16), (lug[0] - .05, lug[1] + .14)]
            slab(amber, [(*p, s * .075) for p in root + rounded(lug[0], lug[1], r, 60, -70, 6)], (0, 0, s * .022))
        pin(lug[0], lug[1], .1, .03)
    ram(amber, (.5, 2.06, 0), first, .088, .62)
    tip = (5.846, 5.45)
    up = lambda x: knee[1] + (tip[1] - knee[1]) * (x - knee[0]) / (tip[0] - knee[0])                       # height of the upper boom's middle line
    turned(amber, (*knee, -.12), [(.19, 0), (.19, .24)], 30, "z")
    beam(amber, [((x, up(x), 0), w, h) for x, w, h in ((.82, .22, .28), (1.3, .25, .36), (2.6, .25, .37), (4.1, .22, .27))])
    beam(amber, [((x, up(x), 0), .165, .2) for x in (3.9, 5.62)])                                          # part that slides out
    beam(iron, [((x, up(x), 0), .245, .3) for x in (4.02, 4.13)])                                          # its collar
    hitch = (2.6, up(2.6) - .24, 0)
    for s in (-1, 1):
        slab(amber, [(2.35, up(2.35) - .14, s * .075), (2.86, up(2.86) - .14, s * .075)] + [(*p, s * .075) for p in rounded(hitch[0], hitch[1], .065, 0, -180, 7)], (0, 0, s * .022))
    pin(hitch[0], hitch[1], .1, .03)
    ram(amber, second, hitch, .075, .56)
    for s in (-1, 1):                                        # tip: cheeks and sheave
        slab(amber, [(5.45, up(5.45) + .1, s * .085), (5.45, up(5.45) - .1, s * .085)] + [(*p, s * .085) for p in rounded(5.752, 5.47, .12, -90, 90, 8)], (0, 0, s * .02))
    turned(iron, (5.752, 5.47, -.045), [(.165, 0), (.165, .012), (.143, .036), (.143, .054), (.165, .078), (.165, .09)], 32, "z")
    pin(5.752, 5.47, .105, .035)
    wire = plain(0x4b5052, .5, 90, .0006, .5, "wire")
    winch = ahead(.3, -.34)                                  # winch on the boom's back, and its wire over the knee to the tip
    turned(wire, (winch[0], winch[1], -.12), [(.1, 0), (.1, .24)], 24, "z")
    for i in range(12):
        ring(wire, (winch[0], winch[1], -.11 + .02 * i), .1, .0105, "z", 22, 5)
    for s in (-1, 1):
        turned(navy, (winch[0], winch[1], s * .125), [(.17, 0), (.17, s * .012), (.05, s * .014)], 28, "z")
        slab(amber, [(*ahead(t, d)[:2], s * .14) for t, d in ((.25, -.19), (.27, -.42), (.33, -.42), (.36, -.19))], (0, 0, s * .014))
    turned(navy, (winch[0], winch[1], .15), [(.075, 0), (.075, .13), (.05, .15), (0, .15)], 20, "z")
    over = [(knee[0] + .235 * math.cos(math.radians(a)), knee[1] + .235 * math.sin(math.radians(a)), 0) for a in (165, 140, 115, 95)]
    turned(iron, (*knee, -.04), [(.24, 0), (.225, .03), (.225, .05), (.24, .08)], 30, "z")
    tube(wire, [(winch[0] - .1, winch[1] + .03, 0)] + over + [(5.74, 5.62, 0), (5.82, 5.605, 0), (5.885, 5.53, 0), (5.902, 5.47, 0)], .0105, 6)
    for i in range(4):                                       # hoses up the boom's port side and over the knee
        z = -.175 - .03 * (i % 2)
        d = -.12 + .03 * i
        tube(rubber, bend([(-.3 + .03 * i, 2.02, z + .03), (-.3 + .03 * i, 2.32, z), (*ahead(.09, d - .04)[:2], z), (*ahead(.3, d)[:2], z), (*ahead(.8, d)[:2], z),
                           (knee[0] - .2 + .02 * i, knee[1] + .02, z - .03), (knee[0] + .03 * i, knee[1] + .3 - .03 * i, z - .03), (1.35, up(1.35) + .1 - .03 * i, z), (2.4, up(2.4) + .1 - .03 * i, z)], 5), .013, 7)
        tube(rubber, [(2.4, up(2.4) + .1 - .03 * i, z), (3.6, up(3.6) + .07 - .03 * i, z), (4.06, up(4.06) + .05 - .03 * i, z)], .013, 7)
    for t in (.2, .42, .7):                                  # clamps on them
        a = ahead(t, -.075)
        box(iron, a[0], a[1], -.19, .16, .05, .075, .004, (math.degrees(math.atan2(lean.y, lean.x)) - 90, "z"))
    for x in (1.7, 2.9, 3.6):
        box(iron, x, up(x) + .045, -.175, .05, .16, .1, .004)
    swing(was, math.degrees(math.atan2(1.5, 5.65)))


def ShipHauler():
    """Pot hauler of the Northbound: mast, rope drum and hanging block. Origin: on deck, .45 forward of its mast.
    The rope leaves the drum at (-.386, 1.604, .04) and goes over the sheave, whose middle is at (.74, 2.94, .7). NorthboundView draws it."""
    navy, iron, zinc = steel(0x26343b, .78, 2.0, name="old slate"), steel(None, .6, .8), steel(None, .35, .5, True)
    amber, green = steel(HAUL, .81, 2.6, name="old haul"), steel(0x1f5c4c, .78, 2.2, name="hauler green")
    line, rubber = cord(0xb98a4a, .05), plain(0x15191b, .6, 60, .0006, .4, "hose")
    was = set(bpy.data.objects)                              # the mast stands just aft of the drum
    flange(navy, 0, .17, 8, .013, .025)
    gussets(navy, .025, .09, .155, .2, 4, .785)
    turned(striped(navy, HAUL, ((.3, .38),)), (0, .02, 0), [(.097, 0), (.097, 3.3), (.085, 3.325), (0, 3.33)], 32)
    for y in (1.2, 2.45, 3.04):                              # split clamps
        turned(amber, (0, y, 0), [(.097, 0), (.128, .004), (.128, .076), (.097, .08)], 32)
        for s in (-1, 1):
            box(amber, s * .14, y + .04, 0, .05, .08, .06, .005)
            bolt(iron, s * .145, y + .04, .03, .012, "z", .012)
    turned(green, (0, 3.1, 0), [(.12, 0), (.12, .2)], 28)
    bpy.context.view_layer.update()
    for thing in bpy.data.objects:
        if thing not in was:
            thing.matrix_world = Matrix.Translation(at(0, 0, -.45)) @ thing.matrix_world
    hub = (-.15, 1.46)                                       # drum's middle, x and y
    for z, s in ((-.262, -1), (.29, 1)):                     # frames beside the drum
        slab(navy, [(x, y, z) for x, y in [(-.36, .02), (-.27, .02), (-.2, .4), (-.1, .4), (-.03, .02), (.06, .02), (.06, .1)] + rounded(hub[0], hub[1], .13, 0, 180) + [(-.36, .1)]], (0, 0, s * .022))
        box(navy, -.15, .02, z + s * .03, .46, .02, .12, .003)
        turned(navy, (*hub, z), [(.11, 0), (.11, s * .045), (.085, s * .06), (.085, s * .075), (0, s * .08)], 26, "z")
        for i in range(6):
            t = i * math.tau / 6
            turned(iron, (hub[0] + .096 * math.cos(t), hub[1] + .096 * math.sin(t), z + s * .045), [(.011, 0), (.011, s * .009), (0, s * .01)], 6, "z", False)
        for x in (-.33, .03):
            bolt(iron, x, .03, z + s * .06, .014, "y", .014)
    rod(iron, (*hub, -.28), (*hub, .3), .035, n=14)
    motor = (.27, 1.52)                                      # its middle, x and y: outboard of the mast, clear of the person at the rail
    slab(navy, [(*p, -.3) for p in rounded(*hub, .13, 90, 270, 8) + rounded(*motor, .1, -90, 90, 8)], (0, 0, -.045))      # chain case, between drum and mast
    turned(green, (*motor, -.345), [(.085, 0), (.085, -.1), (.068, -.115), (.068, -.2), (0, -.205)], 26, "z")
    for x in (-.025, .025):                                  # its hoses, down the aft side of the mast
        tube(rubber, bend([(motor[0] + x, 1.45, -.5), (motor[0] + x, 1.28, -.55), (.13 + x, 1.08, -.605), (.05 + x, .8, -.605), (.05 + x, .3, -.625), (.05 + x, .0, -.66)], 4), .017, 8)
    for z, s in ((-.205, -1), (.235, 1)):                    # flanges with pressed ribs and a rolled rim
        turned(green, (*hub, z), [(.25, 0), (.355, 0), (.372, s * .008), (.372, s * .022), (.355, s * .028), (.34, s * .016), (.14, s * .016), (.12, s * .03), (.05, s * .03)], 44, "z")
        for i in range(8):
            t = i * math.tau / 8 + .2
            c, q = math.cos(t), math.sin(t)
            rod(green, (hub[0] + .12 * c, hub[1] + .12 * q, z + s * .017), (hub[0] + .335 * c, hub[1] + .335 * q, z + s * .017), .011, n=8)
    turned(line, (*hub, -.2), [(.25, 0), (.25, .43)], 30, "z")
    for i in range(15):                                      # turns of rope on the drum
        ring(line, (*hub, -.186 + .029 * i), .259 if i % 5 else .263, .0162, "z", 34, 6, wobble=.0012)
    end = (.74, 3.27, .7)                                    # over the sheave
    way = Vector(end) - Vector((0, 3.27, -.45))
    side = way.cross(Vector((0, 1, 0)))
    beam(green, [((0, 3.2, -.45), .13, .16), (mix((0, 3.2, -.45), (end[0], 3.23, end[2]), .6), .11, .13), ((end[0], 3.24, end[2]), .1, .1)], side)
    beam(green, [((.03, 2.55, -.403), .07, .07), ((.42, 3.16, .203), .06, .06)], side)                      # its strut
    turned(iron, (end[0], 3.15, end[2]), [(.03, 0), (.045, .01), (.045, .045), (.03, .055)], 16)          # swivel under the arm
    middle = (.74, 2.94)
    for s in (-1, 1):                                        # block: cheeks, straps and pin
        z = .7 + s * .055
        slab(amber, [(x, y, z) for x, y in rounded(*middle, .2, 215, 325, 10) + rounded(*middle, .2, 325, 390, 5) + [(.8, 3.17), (.68, 3.17)] + rounded(*middle, .2, 150, 215, 5)], (0, 0, s * .016))
        box(iron, middle[0], 3.0, z + s * .022, .07, .34, .014, .004)
        turned(iron, (*middle, z + s * .028), [(.055, 0), (.055, s * .02), (.03, s * .026), (0, s * .028)], 18, "z")
        for t in (.5, 2.64, 4.0, 5.4):
            turned(iron, (middle[0] + .165 * math.cos(t), middle[1] + .165 * math.sin(t), z + s * .016), [(.013, 0), (.013, s * .01), (0, s * .011)], 6, "z", False)
    box(iron, middle[0], 3.15, .7, .1, .035, .14, .005)
    turned(zinc, (*middle, .655), [(.268, 0), (.268, .01), (.238, .036), (.238, .054), (.268, .08), (.268, .09)], 40, "z")        # sheave
    tube(rubber, bend([(-.06, .0, -.57), (-.06, .3, -.55), (-.06, 1.0, -.545), (-.06, 2.0, -.545), (-.06, 3.0, -.545), (.02, 3.31, -.42), (.3, 3.32, .0), (.52, 3.3, .34)], 4), .012, 7)      # cable of a lamp under the arm
    turned(navy, (.48, 3.05, .29), [(.05, 0), (.06, .015), (.045, .07), (.02, .085), (.02, .12)], 18)
    turned(plain(LIT, .15, 8, .0002, .1), (.48, 3.045, .29), [(.0, 0), (.04, .002), (.045, .01)], 18)


def ShipLanding():
    """Landing boom of the Northbound that hangs over the rail. Origin: deck under its post. Its hook hangs at (2.16, 3.25, -1.83)."""
    navy, iron = steel(0x26343b, .78, 2.0, name="old slate"), steel(None, .6, .8)
    amber, green = steel(HAUL, .81, 2.6, name="old haul"), steel(0x1f5c4c, .78, 2.2, name="hauler green")
    wire = plain(0x4b5052, .5, 90, .0006, .5, "wire")
    flange(green, 0, .27, 12, .018, .03)
    gussets(green, .03, .14, .25, .26, 6, .3)
    turned(striped(green, HAUL, ((.78, .86),)), (0, .02, 0), [(.15, 0), (.15, 3.48)], 40)
    turned(amber, (0, 2.06, 0), [(.15, 0), (.19, .005), (.19, .1), (.15, .105)], 40)
    turned(iron, (0, 3.48, 0), [(.15, 0), (.19, .008), (.19, .035), (.15, .04)], 40)                      # bearing of the turning head
    turned(amber, (0, 3.52, 0), [(.185, 0), (.185, .04), (.165, .055), (.165, .2), (.14, .24), (0, .25)], 40)
    for i in range(10):
        t = i * math.tau / 10
        bolt(iron, .172 * math.cos(t), 3.56, .172 * math.sin(t), .009, "y", .01)
    was = set(bpy.data.objects)                              # all that turns with the boom, first straight along +x
    head, end = (0, 3.78), (2.83, 4.66)
    up = lambda x: head[1] + (end[1] - head[1]) * x / end[0]
    for s in (-1, 1):
        slab(amber, [(-.13, 3.66, s * .075), (.16, 3.66, s * .075)] + [(*p, s * .075) for p in rounded(.02, up(.02), .1, -10, 190)], (0, 0, s * .022))
    pin(.02, up(.02), .1, .035)
    beam(amber, [((-.06, up(-.06), 0), .12, .15), ((1.5, up(1.5), 0), .125, .18), ((2.72, up(2.72), 0), .1, .11)])
    foot_, lug = (.25, 2.5, 0), (1.55, up(1.55) - .15, 0)
    turned(amber, (0, 2.4, 0), [(.15, 0), (.18, .005), (.18, .195), (.15, .2)], 40)
    for s in (-1, 1):
        slab(amber, [(.15, 2.41, s * .06), (.15, 2.59, s * .06)] + [(*p, s * .06) for p in rounded(foot_[0], foot_[1], .055, 90, -90, 7)], (0, 0, s * .018))
        slab(amber, [(1.35, up(1.35) - .07, s * .055), (1.75, up(1.75) - .07, s * .055)] + [(*p, s * .055) for p in rounded(lug[0], lug[1], .05, 0, -180, 7)], (0, 0, s * .016))
        slab(amber, [(2.62, up(2.62) + .05, s * .05), (2.62, up(2.62) - .05, s * .05)] + [(*p, s * .05) for p in rounded(2.765, 4.63, .07, -80, 90, 7)], (0, 0, s * .014))
    pin(foot_[0], foot_[1], .078, .024)
    pin(lug[0], lug[1], .071, .022)
    pin(2.765, 4.63, .064, .02)
    ram(amber, foot_, lug, .062, .58)
    turned(iron, (2.765, 4.63, -.03), [(.09, 0), (.09, .008), (.066, .024), (.066, .036), (.09, .052), (.09, .06)], 26, "z")
    drum_ = (-.27, 1.5)                                      # hand winch on the post, and its wire up to the tip
    for s in (-1, 1):
        slab(navy, [(-.14, 1.36, s * .1), (-.14, 1.64, s * .1)] + [(*p, s * .1) for p in rounded(drum_[0], drum_[1], .09, 90, 270)], (0, 0, s * .012))
        turned(navy, (*drum_, s * .085), [(.1, 0), (.1, s * .008), (.03, s * .009)], 24, "z")
    turned(wire, (*drum_, -.085), [(.055, 0), (.055, .17)], 20, "z")
    for i in range(12):
        ring(wire, (*drum_, -.078 + .0142 * i), .056, .0072, "z", 16, 4)
    rod(iron, (*drum_, .1), (*drum_, .19), .014, n=10)
    rod(iron, (*drum_, .185), (drum_[0] - .04, drum_[1] - .24, .185), .011, n=8)
    rod(plain(0x15191b, .6, 60, .0006, .4, "hose"), (drum_[0] - .04, drum_[1] - .24, .19), (drum_[0] - .04, drum_[1] - .24, .31), .019, n=12)
    tube(wire, [(drum_[0] - .062, drum_[1], 0), (-.329, 3.84, 0), (-.305, 3.9, 0), (-.245, 3.915, 0), (-.05, up(-.05) + .125, 0), (2.74, 4.705, 0), (2.8, 4.692, 0), (2.832, 4.65, 0), (2.835, 4.6, 0), (2.835, 3.5, 0)], .0075, 6)
    turned(iron, (-.265, 3.85, -.02), [(.07, 0), (.07, .006), (.054, .014), (.054, .026), (.07, .034), (.07, .04)], 22, "z")   # guide wheel behind the head
    for s in (-1, 1):
        slab(amber, [(-.1, 3.68, s * .03), (-.1, 3.8, s * .03)] + [(*p, s * .03) for p in rounded(-.265, 3.85, .035, 90, 270, 6)], (0, 0, s * .01))
    pin(-.265, 3.85, .04, .012)
    turned(iron, (2.835, 3.44, 0), [(.012, 0), (.034, .012), (.034, .05), (.014, .07)], 16)                # ball weight and hook
    ring(iron, (2.835, 3.42, 0), .024, .008, "z", 14, 6)
    tube(steel(0xb93020, .4, .6, name="hook red"), [(2.835, 3.405, 0), (2.835, 3.34, 0), (2.845, 3.3, 0), (2.893, 3.24, 0), (2.9, 3.19, 0), (2.868, 3.145, 0), (2.815, 3.143, 0), (2.783, 3.18, 0), (2.777, 3.215, 0)], .017, 9)
    swing(was, -math.degrees(math.atan2(1.83, 2.16)))


def ShipRack():
    """Pallets, posts and lashings that hold the Northbound's eight stacked pots. Origin: deck under its middle.
    Pots stand at x and z of plus or minus 1.1, their bases .125 and 1.045 up."""
    oak, zinc, iron = wood("x", paint=0x6d2a20, worn=.6), steel(None, .35, .5, True), steel(None, .6, .8)
    runner = wood("z", paint=0x6d2a20, worn=.6)
    teal = plain(0x1f8a76, .8, 220, .0008, .5, "webbing")
    for x in (-1.1, 1.1):
        for z in (-1.1, 1.1):
            for q in (-1.0, 0, 1.0):
                box(runner, x + q, .047, z, .12, .088, 2.16, .008)
            for i in range(8):
                box(oak, x, .108, z - .98 + .28 * i, 2.16, .032, .2, .005)
            for q in (-.7, .7):                              # battens between the tiers
                box(runner, x + q, 1.036, z, .08, .02, 2.08, .003)
    for x in (-2.2, 2.2):
        for z in (-2.2, 0, 2.2):
            turned(zinc, (x, 0, z), [(.075, 0), (.075, .012), (.03, .014), (.03, 2.0), (.034, 2.002), (.034, 2.03), (0, 2.035)], 18)
            for a in (.8, 2.4, 3.9, 5.5):
                bolt(iron, x + .056 * math.cos(a), .012, z + .056 * math.sin(a), .008, "y", .008)
        s = 1 if x > 0 else -1
        for y in (1.03,):                                    # rail between the posts
            rod(zinc, (x, y, -2.2), (x, y, 2.2), .02, n=12)
        for z in (-2.2, 0):                                  # crossed straps on the sides
            for a, b, d in ((.16, 1.9, .034), (1.9, .16, .041)):
                strap(teal, [(x + s * d, a, z + .05), (x + s * d, b, z + 2.15)], (0, 0, 1))
            ratchet(x + s * .046, .62, z + .59)
    for x in (-1.76, -.44, .44, 1.76):                       # straps right over the stack
        strap(teal, [(x, .05, -2.24), (x, 1.9, -2.2), (x, 1.956, -2.14), (x, 1.956, 0), (x, 1.956, 2.14), (x, 1.9, 2.2), (x, .05, 2.24)], (1, 0, 0))
        for s in (-1, 1):
            ring(iron, (x, .045, s * 2.25), .03, .008, "x", 14, 6)
            box(iron, x, .02, s * 2.25, .08, .012, .09, .003)
        for s in (-1, 1):                                    # ratchets at a hand's height, fore and aft
            box(iron, x, 1.12, s * 2.235, .06, .12, .03, .004)
            rod(iron, (x - .038, 1.14, s * 2.25), (x + .038, 1.14, s * 2.25), .017, n=10)
            box(zinc, x, 1.21, s * 2.262, .052, .1, .012, .003)


def strap(cloth, points, wide):
    """Flat webbing, 45 mm wide, through Unity points. wide: Unity direction across it, made square to the first piece."""
    path, across = [Vector(p) for p in points], Vector(wide)
    out = across.cross(path[1] - path[0]).normalized()       # away from the load, or toward it: it has two faces
    rows = []
    for i, p in enumerate(path):
        way = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if abs(way.dot(across)) > .1:                        # a slanting strap on a side: across it, in the plane of that side
            flat = Vector((1, 0, 0))
            side = way.cross(flat).normalized()
        else:
            side, flat = across, across.cross(way).normalized()
        rows.append([p + side * a + flat * b for a, b in ((-.0225, -.002), (.0225, -.002), (.0225, .002), (-.0225, .002))])
    n = len(rows)
    faces = [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(n - 1) for j in range(4)]
    mesh("strap", [at(*q) for r in rows for q in r], faces + [(0, 1, 2, 3), (4 * n - 4, 4 * n - 3, 4 * n - 2, 4 * n - 1)], cloth)


def ratchet(x, y, z):
    """Buckle on a slanting side strap. x, y, z: its middle."""
    iron = steel(None, .6, .8)
    box(iron, x, y, z, .026, .11, .06, .004, (45, "x"))
    rod(iron, (x, y + .03, z - .045), (x, y - .03, z + .045), .015, n=10)


def ShipPotLine():
    """One pot's gear stowed on top of it: the coiled line with its two floats. Origin: the pot's top under the coil's middle. .8 across."""
    line, rng = cord(0xb98a4a, .05), random.Random(11)
    for k in range(5):
        for r in (.3, .262):
            ring(line, (rng.uniform(-.01, .01), .018 + k * .031, rng.uniform(-.01, .01)), r - .006 * k + rng.uniform(-.008, .008), .0175,
                 n=30, m=6, squash=1.06, wobble=.005, start=k + r * 9)
    ring(line, (.01, .018, 0), .2, .0175, n=24, m=6, wobble=.006)
    ring(line, (0, .018, .01), .14, .0175, n=20, m=6, wobble=.006)
    for a in (.4, 2.5, 4.6):                                 # short lashings round the coil
        c, s = math.cos(a), math.sin(a)
        tube(cord(0x23292a, .02), [(c * r, y, s * r * 1.06) for r, y in ((.33, .0), (.337, .08), (.32, .165), (.27, .172), (.225, .15), (.222, .05), (.24, .0))], .006, 5, True)
    was = set(bpy.data.objects)
    buoyant(.125, .2)                                        # both floats lie on the coil
    lay = Matrix.Rotation(math.radians(86), 4, "X")
    bpy.context.view_layer.update()
    for thing in [o for o in bpy.data.objects if o not in was]:
        twin = thing.copy()
        twin.data = thing.data.copy()
        bpy.context.scene.collection.objects.link(twin)
        for one, spot, turn in ((thing, (-.13, .285, .02), 12), (twin, (.14, .285, -.03), -9)):
            one.data.transform(Matrix.Translation(at(*spot)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ lay @ one.matrix_world)
            one.matrix_world = Matrix.Identity(4)
    tube(line, bend([(-.13, .29, .25), (-.12, .25, .33), (.0, .18, .34), (.12, .22, .3), (.14, .29, .21)], 4), .009, 6)


def ShipPorthole():
    """Round window in the wall of the Northbound's house, .73 across. Faces +x. Origin: its middle, on the wall."""
    brass, iron = steel(0x9b6a35, .25, .2, rough=.3, name="old brass"), steel(None, .6, .8)
    dark = plain(0x15191b, .7, 60, .0006, .4, "seal")
    turned(brass, (0, 0, 0), [(.365, 0), (.365, .02), (.352, .03), (.322, .032), (.316, .05), (.3, .052), (.296, .02), (.29, .012)], 56, "x")
    turned(brass, (.045, 0, 0), [(.312, 0), (.312, .03), (.3, .042), (.272, .044), (.262, .03), (.26, .0)], 56, "x")              # opening frame
    ring(dark, (.055, 0, 0), .262, .01, "x", 48, 6)
    turned(glass(), (.02, 0, 0), [(.268, 0), (.268, .03), (0, .033)], 48, "x")
    for i in range(12):
        t = i * math.tau / 12 + .13
        turned(iron, (.03, .337 * math.cos(t), .337 * math.sin(t)), [(.013, 0), (.013, .004), (.008, .01), (0, .011)], 10, "x")
    for s in (-1, 1):                                        # hinge on one side
        box(brass, .06, s * .07, -.33, .05, .05, .07, .008)
    rod(iron, (.075, -.12, -.345), (.075, .12, -.345), .012, n=12)
    for y in (-.13, .13):                                    # two dog bolts with wing nuts on the other
        box(brass, .055, y, .318, .04, .05, .06, .008)
        rod(iron, (.04, y, .33), (.115, y, .33), .01, n=10)
        turned(brass, (.09, y, .33), [(.02, 0), (.02, .012), (.012, .022)], 12, "x")
        for s in (-1, 1):
            box(brass, .108, y + s * .026, .33, .02, .034, .009, .004)


# ---------------------------------------------------------------- inside the Northbound
# These replace plain furniture of her R6 model, see NorthboundFit. They keep its outlines, because the crew walks on a map made from it.

def teak(axis):
    """Oiled cabin wood. axis: "x", "y" or "z", the way its grain runs."""
    return wood(axis, light=0xa56a3c, dark=0x5e351b, rough=.5)


def leather(code, name):
    """Creased, polished hide of seats. code: colour. name: of the material."""
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    grain, cloud, crease = p.noise(260, detail=2), p.noise(5, detail=6), p.noise(14, 14, 14, detail=8)
    rub = p.edge(.02)                                        # paler where people brush past
    colour = p.gain(hue(code), .7 + cloud * .5 + rub * .45)
    colour = p.mix(p.gain(colour, .45), colour, p.shade(.06).ramp(.15, .85))
    return p.done(colour, .42 + cloud * .2, grain * .25 + crease * .75, .0016)


def cushion(cloth, x, y, z, w, h, d, r=.03, turn=None):
    """Upholstered pad centred on x, y, z. w, h, d: size east, up, north. r: roundness of its edges. turn: as for box()."""
    pad = box(cloth, x, y, z, w, h, d, r, turn)
    pad.modifiers["edge"].segments = 3
    pad.data.polygons.foreach_set("use_smooth", [True] * len(pad.data.polygons))
    return pad


def piping(cloth, x, y, z, h, d, r=.02, thick=.005):
    """Sewn cord round the front of a pad that faces +x. x: its front. y, z: middle. h, d: size up and north. r: corner radius."""
    loop = []
    for a, b, first in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(4):
            t = math.radians(first + i * 30)
            up, side = math.cos(t), math.sin(t)
            loop.append((x, y + a * (h / 2 - r) + r * up, z + b * (d / 2 - r) + r * side))
    tube(cloth, loop, thick, 5, True)


def pull(x, y, z, wide=.12):
    """Brass bow handle on a front that faces +x. wide: between its feet."""
    brass = steel(0x9b6a35, .25, .2, rough=.3, name="old brass")
    tube(brass, [(x, y, z - wide / 2), (x + .022, y, z - wide / 2 + .004), (x + .028, y, z - wide / 2 + .018), (x + .028, y, z + wide / 2 - .018), (x + .022, y, z + wide / 2 - .004), (x, y, z + wide / 2)], .0055, 7)
    for s in (-1, 1):
        turned(brass, (x, y, z + s * wide / 2), [(.012, 0), (.011, .003), (0, .004)], 12, "x")


def front(x, y, z, high, wide, handle=None):
    """Framed cabinet door or drawer that faces +x. x: the carcass behind it. y, z: middle. handle: (up, north) of its handle from the middle, or None."""
    box(teak("y"), x + .009, y, z, .018, high, wide, .003)
    if high > .16:
        box(teak("y"), x + .0105, y, z, .02, high - .1, wide - .1, .008)
        for s in (-1, 1):                                    # frame round the panel
            box(teak("y"), x + .013, y, z + s * (wide / 2 - .024), .026, high, .046, .004)
            box(teak("z"), x + .013, y + s * (high / 2 - .024), z, .026, .046, wide - .094, .004)
    if handle:
        pull(x + (.026 if high > .16 else .018), y + handle[0], z + handle[1], .1)


def mug(x, y, z, code, turn=0.0):
    """Empty enamel mug. x, y, z: middle of its foot. code: colour. turn: heading of the handle, radians."""
    coat = plain(code, .25, 12, .0002, .25, f"mug {code:x}")
    turned(coat, (x, y, z), [(0, 0), (.036, 0), (.042, .004), (.043, .095), (.0445, .1), (.041, .1), (.039, .094), (.037, .008), (0, .006)], 22)
    c, s = math.cos(turn), math.sin(turn)
    tube(coat, [(x + c * q, y + h, z + s * q) for q, h in ((.042, .08), (.06, .08), (.071, .066), (.071, .04), (.06, .026), (.041, .024))], .0062, 7)


def saucer(x, y, z, r=.112):
    """Enamel dinner plate with a dark rim. x, y, z: middle of its foot. r: radius."""
    coat, rim = plain(0xe6e1d2, .25, 12, .0002, .2, "plate enamel"), plain(0x24465c, .3, 12, .0002, .2, "plate rim")
    turned(coat, (x, y, z), [(r * .55, 0), (r * .6, .002), (r * .97, .014), (r * .97, .0165), (r * .66, .007), (0, .006)], 30)
    ring(rim, (x, y + .0155, z), r * .975, .0022, n=30, m=5)


def ShipDinette():
    """Mess table with its two benches. What is laid on it is loose, see LooseGear. Origin: floor under the table's middle. The table's top is 1.02 up."""
    hide, cord_ = leather(0x1f5a4e, "mess green"), plain(0x173f38, .5, 90, .0004, .4, "mess piping")
    brass, iron = steel(0x9b6a35, .25, .2, rough=.3, name="old brass"), steel(None, .6, .8)
    navy = steel(0x26343b, .3, .4, name="slate")
    for s in (-1, 1):                                        # s: which side of the table, forward or aft
        z = s * .885
        box(navy, .03, .045, z, 1.94, .09, .44, .004)        # toe space
        box(teak("x"), .03, .36, z, 1.97, .56, .47, .005)
        for i in range(3):                                   # framed panels toward the table
            x = -.62 + .65 * i
            box(teak("y"), x, .36, z - s * .238, .52, .42, .012, .006)
            for a in (-1, 1):
                box(teak("y"), x + a * .295, .36, z - s * .243, .07, .54, .02, .004)
            for b in (-1, 1):
                box(teak("x"), x, .36 + b * .238, z - s * .243, .53, .07, .02, .004)
        for end in (-.955, 1.015):                           # end boards hold the back
            box(teak("y"), end, .62, z + s * .235, .03, 1.24, .1, .006)
            box(teak("y"), end, .4, z - s * .04, .03, .68, .44, .006)
        box(teak("x"), .03, .93, s * 1.128, 1.97, .62, .024, .004)
        box(teak("x"), .03, 1.247, s * 1.11, 2.02, .03, .085, .008)
        for i in range(3):
            x = -.622 + .652 * i
            cushion(hide, x, .728, z - s * .012, .645, .115, .5, .035)
            cushion(hide, x, .995, s * 1.078, .645, .44, .085, .03, (-s * 5, "x"))
            for b in (.9, 1.09):                             # buttons on the back
                for a in (-.15, .15):
                    turned(cord_, (x + a, b, s * (1.031 + (b - .995) * .087)), [(.012, 0), (.01, -s * .004), (0, -s * .006)], 10, "z")
        for x in (-.94, .985):                               # brass rails to hold on to at sea
            tube(brass, [(x, 1.262, s * 1.07), (x, 1.31, s * 1.07), (x, 1.325, s * 1.085), (x, 1.325, s * 1.13), (x, 1.31, s * 1.145), (x, 1.0, s * 1.145)], .009, 8)
    top = teak("x")
    for i in range(6):                                       # planked top
        box(top, -.04, .996, -.335 + .134 * i, 1.9, .036, .1335, .002)
    for s in (-1, 1):                                        # raised edge that stops the plates
        box(top, -.04, 1.004, s * .411, 1.94, .066, .022, .005)
        box(teak("z"), -.04 + s * .961, 1.004, 0, .022, .066, .84, .005)
    for x in (-.69, .59):
        turned(navy, (x, 0, 0), [(.17, 0), (.17, .012), (.06, .03), (.05, .045), (.042, .06), (.042, .9), (.06, .93), (.13, .95), (.13, .978)], 28)
        turned(steel(None, .35, .5, True), (x, .3, 0), [(.043, 0), (.052, .006), (.052, .034), (.043, .04)], 24)
        for i in range(6):
            t = i * math.tau / 6
            bolt(iron, x + .14 * math.cos(t), .012, .14 * math.sin(t), .009, "y", .009)


def ShipGalley():
    """Galley counter with sink, cooker and hood, 2.5 wide. Faces +x. Origin: floor at the wall behind its middle. The top is 1.02 up."""
    navy, iron, tin = steel(0x26343b, .3, .4, name="slate"), steel(None, .6, .8), stainless()
    black = plain(0x15191b, .45, 40, .0004, .3, "cooker enamel")
    box(navy, .29, .05, 0, .54, .1, 2.44, .004)
    box(navy, .31, .53, 0, .6, .86, 2.5, .006)
    # worktop round the sink, whose middle is z -.42, and under the cooker's plates
    def slab_(z0, z1, x0=.0, x1=.665):
        box(tin, (x0 + x1) / 2, .989, (z0 + z1) / 2, x1 - x0, .058, z1 - z0, .004)
    slab_(-1.26, -.72)
    slab_(-.12, 1.26)
    slab_(-.7201, -.1199, 0, .13)
    slab_(-.7201, -.1199, .53, .665)
    for s in (-1, 1):                                        # sink: four walls and a floor
        box(tin, .33, .9, -.42 + s * .296, .4, .19, .008, .002)
        box(tin, .33 + s * .196, .9, -.42, .008, .19, .592, .002)
    box(tin, .33, .808, -.42, .4, .01, .6, .002)
    turned(iron, (.33, .813, -.42), [(.03, 0), (.028, .004), (.0, .002)], 16)
    turned(tin, (.075, 1.018, -.42), [(.032, 0), (.032, .01), (.018, .02), (.016, .06)], 18)                                 # swan-neck tap
    tube(tin, bend([(.075, 1.06, -.42), (.075, 1.2, -.42), (.09, 1.3, -.42), (.16, 1.345, -.42), (.24, 1.32, -.42), (.27, 1.24, -.42)], 4), .0115, 9)
    turned(iron, (.27, 1.222, -.42), [(.014, 0), (.014, .022)], 12)
    for s in (-1, 1):
        turned(tin, (.075, 1.018, -.42 + s * .1), [(.022, 0), (.02, .03), (.012, .045)], 14)
        box(tin, .1, 1.067, -.42 + s * .1, .07, .012, .016, .004)
        turned(plain((0xb93020, 0x2f6f9e)[(s + 1) // 2], .3, 5, .0002, .1), (.075, 1.073, -.42 + s * .1), [(.009, 0), (0, .002)], 10)
    for z, wide in ((-1.0, .44), (-.55, .44), (-.1, .44)):   # three cupboards, each under a drawer
        front(.61, .42, z, .56, wide, (.18, .13 if z < -.6 else -.13))
        front(.61, .81, z, .15, wide, (0, 0))
    front(.61, .42, 1.05, .56, .36, (.18, -.1))
    front(.61, .81, 1.05, .15, .36, (0, 0))
    # Cooker, .68 wide, its middle at z .5
    box(black, .32, .54, .5, .612, .84, .68, .006)
    box(tin, .628, .86, .5, .02, .13, .67, .004)
    for i in range(5):
        z = .24 + .13 * i
        turned(iron, (.638, .86, z), [(.027, 0), (.027, .006), (.021, .01), (.019, .03), (0, .031)], 18, "x")
        box(plain(LIT, .15, 8, .0002, .1), .671, .872, z, .003, .014, .004, 0)
    box(black, .635, .49, .5, .03, .5, .64, .01)             # oven door with its window and rail
    box(tin, .648, .49, .5, .01, .52, .66, .006)
    box(black, .652, .47, .5, .01, .36, .5, .012)
    box(glass(), .656, .47, .5, .006, .29, .43, .008)
    tube(tin, [(.65, .705, .22), (.7, .705, .22), (.7, .705, .78), (.65, .705, .78)], .01, 8)
    for z in (.3, .68):                                      # two burners with cast-iron grates
        box(black, .33, 1.021, z, .44, .008, .36, .004)
        turned(iron, (.33, 1.024, z), [(.06, 0), (.058, .012), (.04, .016), (.038, .022), (0, .024)], 24)
        ring(iron, (.33, 1.046, z), .125, .007, n=28, m=6)
        for i in range(4):
            t = i * math.pi / 2 + .785
            box(iron, .33 + .115 * math.cos(t), 1.044, z + .115 * math.sin(t), .13, .012, .012, .002, (-math.degrees(t), "y"))
    for a in (.08, .58):                                     # rails that hold the pans at sea
        tube(tin, [(a, 1.02, .11), (a, 1.085, .11), (a, 1.085, .87), (a, 1.02, .87)], .007, 7)
    for s in (.11, .87):
        rod(tin, (.08, 1.085, s), (.58, 1.085, s), .007, n=8)
    turned(tin, (.33, 1.053, .3), [(.13, 0), (.138, .008), (.14, .15), (.146, .154), (.136, .154), (.134, .13)], 34)              # soup pot with its lid
    turned(tin, (.33, 1.205, .3), [(.146, 0), (.146, .006), (.12, .02), (.05, .032), (0, .034)], 34)
    turned(black, (.33, 1.238, .3), [(.01, 0), (.022, .012), (.022, .022), (0, .028)], 16)
    for s in (-1, 1):
        tube(black, [(.29, 1.165, .3 + s * .138), (.29, 1.17, .3 + s * .17), (.37, 1.17, .3 + s * .17), (.37, 1.165, .3 + s * .138)], .008, 7)
    turned(enamel(0x9b2a1c), (.33, 1.053, .68), [(.1, 0), (.112, .01), (.115, .05), (.098, .115), (.06, .145), (.045, .15)], 30)   # kettle
    turned(enamel(0x9b2a1c), (.33, 1.2, .68), [(.05, 0), (.045, .01), (0, .016)], 24)
    turned(black, (.33, 1.214, .68), [(.008, 0), (.016, .01), (.012, .022), (0, .026)], 14)
    rod(enamel(0x9b2a1c), (.4, 1.1, .74), (.49, 1.185, .815), .02, .011, 12)
    tube(black, bend([(.27, 1.18, .63), (.25, 1.27, .614), (.33, 1.315, .68), (.41, 1.27, .746), (.39, 1.18, .73)], 4), .008, 7)
    # Hood over the cooker, y 1.75 to 2.1
    base, high = [(.03, -.31), (.7, -.31), (.7, 1.18), (.03, 1.18)], [(.03, -.18), (.4, -.18), (.4, 1.05), (.03, 1.05)]
    points = [at(x, 1.83, z) for x, z in base] + [at(x, 2.1, z) for x, z in high]
    mesh("hood", points, [(0, 1, 2, 3), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], navy)
    box(navy, .365, 1.79, .435, .69, .09, 1.51, .006)
    box(tin, .71, 1.79, .435, .012, .05, 1.4, .003)
    for i in range(4):                                       # filters and a lamp under it
        box(iron, .4, 1.743, -.13 + .28 * i, .46, .012, .25, .003)
        for k in range(7):
            box(tin, .22 + .06 * k, 1.735, -.13 + .28 * i, .02, .008, .23, 0)
    box(plain(LIT, .15, 8, .0002, .1), .4, 1.737, 1.0, .3, .02, .12, .006)
    for i in range(3):
        turned(iron, (.716, 1.79, 1.0 + .05 * i), [(.012, 0), (.011, .012), (0, .014)], 12, "x")
    cloth = striped(plain(0xe9e4d4, .9, 260, .0008, .35, "dish cloth"), 0x2a7d78, ((.46, .475), (.485, .5), (.53, .545)))          # towel over the oven's rail
    rows = [(.688, .64), (.695, .712), (.703, .717), (.712, .71), (.715, .6), (.717, .44)]
    grid = [at(x + .006 * math.sin(k * 1.9) * (1 if j > 2 else -.3), y, .3 + .028 * k) for j, (x, y) in enumerate(rows) for k in range(9)]
    mesh("towel", grid, [(j * 9 + k, j * 9 + k + 1, j * 9 + 10 + k, j * 9 + 9 + k) for j in range(5) for k in range(8)], cloth, True, (1, 0, 0)).modifiers.new("thick", "SOLIDIFY").thickness = .003


def ShipChair():
    """Captain's chair with a control pad on its starboard arm. Faces +x, and starboard is -z. Origin: floor under its post. The seat is .68 up."""
    hide, seam = leather(0x1d1f21, "captain hide"), plain(0x0d0e0f, .6, 90, .0004, .4, "captain seam")
    iron, tin, slate = steel(None, .6, .8), stainless(), steel(0x26343b, .3, .4, name="slate")
    rubber, shell = plain(0x1c2122, .8, 60, .0008, .4), plain(0x111415, .4, 60, .0002, .25, "chair shell")
    turned(slate, (0, 0, 0), [(.24, 0), (.24, .014), (.22, .028), (.1, .05), (.075, .07), (.07, .2)], 40)
    for i in range(8):
        t = i * math.tau / 8 + .2
        bolt(iron, .2 * math.cos(t), .024, .2 * math.sin(t), .01, "y", .012)
    turned(tin, (0, .2, 0), [(.052, 0), (.052, .22)], 24)
    turned(rubber, (0, .38, 0), [(q, i * .0105) for i, q in enumerate((.075, .1, .08) * 4)], 26)          # bellows over the spring
    ring(tin, (.03, .26, 0), .255, .0125, n=44, m=9)         # foot ring
    for t in (0, 2.1, 4.2):
        rod(tin, (.05 * math.cos(t), .27, .05 * math.sin(t)), (.03 + .25 * math.cos(t), .26, .25 * math.sin(t)), .009, n=8)
    box(slate, 0, .525, 0, .42, .04, .4, .008)
    box(shell, 0, .56, 0, .52, .04, .52, .014)
    tube(iron, [(.0, .525, .2), (.02, .52, .3), (.05, .53, .33)], .007, 7)
    turned(rubber, (.05, .52, .33), [(.012, 0), (.018, .012), (.012, .03), (0, .034)], 12)
    cushion(hide, .02, .635, 0, .52, .13, .36, .04)          # seat, with a raised pad along each side
    for s in (-1, 1):
        cushion(hide, .02, .652, s * .215, .53, .15, .11, .045)
        tube(seam, [(-.22, .7, s * .163), (.24, .7, s * .163)], .0035, 5)
    lean = lambda up, out=0: (-.235 - (up - .7) * .12 + out, up)                                         # the back leans aft as it rises
    for i in range(4):                                       # padded rolls of the back
        x, y = lean(.79 + .135 * i, .02)
        cushion(hide, x, y, 0, .09, .138, .36, .042, (7, "z"))
    for s in (-1, 1):                                        # wings beside them, and the long pads over the shoulders
        x, y = lean(.98, .04)
        cushion(hide, x, y, s * .222, .14, .56, .1, .04, (7, "z"))
        x, y = lean(1.255, .03)
        cushion(hide, x, y, s * .15, .13, .1, .25, .04, (7, "z"))
    x, y = lean(1.4, .04)
    cushion(hide, x, y, 0, .13, .21, .34, .055, (7, "z"))    # headrest
    tube(seam, [(x + .066, y - .06, -.12), (x + .068, y - .06, .12)], .003, 5)
    for z in (-.09, .09):
        a, b = lean(1.2), lean(1.35)
        rod(tin, (*a, z), (*b, z), .009, n=8)
    x, y = lean(.99, -.045)
    cushion(shell, x, y, 0, .035, .6, .46, .016, (7, "z"))   # its shell
    for i in range(3):                                       # upholstery seams across the back of the shell
        a, b = lean(.82 + .17 * i, -.0655)
        tube(seam, [(a, b, -.2), (a, b, .2)], .003, 5)
    for s in (-1, 1):
        rod(tin, (-.02, .57, s * .33), (-.02, .85, s * .33), .014, n=12)
        rod(tin, (-.02, .575, s * .2), (-.02, .575, s * .34), .012, n=10)
        box(slate, .0, .855, s * .33, .36, .018, .06, .005)
        cushion(hide, -.03, .888, s * .33, .36, .06, .1, .026)
    box(shell, .2, .885, -.33, .15, .06, .13, .014)          # control pad: steering tiller, course buttons and a stop
    turned(rubber, (.19, .915, -.345), [(.024, 0), (.022, .008), (.012, .014), (.012, .026)], 16)
    rod(tin, (.19, .93, -.345), (.196, .975, -.345), .005, n=8)
    turned(shell, (.196, .968, -.345), [(.008, 0), (.014, .006), (.015, .034), (.01, .042), (0, .044)], 16)
    for i, code in enumerate((GREEN, 0x59646a, 0xb93020)):
        turned(enamel(code), (.155 + .034 * i, .915, -.288), [(.01, 0), (.01, .004), (0, .006)], 14)
    tube(rubber, bend([(.14, .87, -.33), (.06, .8, -.35), (-.04, .7, -.345), (-.03, .56, -.27), (-.04, .45, -.1)], 5), .005, 6)          # its cable


def ShipSettee():
    """Bridge settee, 1.94 long. Faces +x. Origin: floor under its middle, .3 in front of its back. The seat is .62 up."""
    hide, seam = leather(0x23465c, "settee blue"), plain(0x16303f, .6, 90, .0004, .4, "settee seam")
    navy = steel(0x26343b, .3, .4, name="slate")
    box(navy, .03, .045, 0, .6, .09, 1.88, .004)
    box(teak("z"), .04, .27, 0, .66, .38, 1.93, .006)
    for i in range(3):
        z = -.64 + .64 * i
        front(.37, .27, z, .34, .6, (.1, 0))                 # lockers under the seats
        cushion(hide, .055, .54, z, .68, .16, .635, .045)
        piping(seam, .392, .54, z, .12, .6, .03, .005)
        cushion(hide, -.215, .85, z, .13, .47, .635, .045, (7, "z"))
        for a in (-.16, .16):
            for y in (.76, .93):
                turned(seam, (-.137 - (y - .85) * .12, y, z + a), [(.013, 0), (.011, .004), (0, .006)], 10, "x")
    box(teak("z"), -.29, 1.075, 0, .07, .03, 1.95, .008)
    box(teak("z"), -.31, .75, 0, .025, .64, 1.93, .004)
    for s in (-1, 1):                                        # end boards
        slab(teak("x"), [(-.32, .08, s * .966), (.385, .08, s * .966), (.385, .66, s * .966), (.32, .72, s * .966), (-.12, .76, s * .966), (-.2, 1.07, s * .966), (-.32, 1.07, s * .966)], (0, 0, s * .024))


def chartpaper():
    """Paint of a sea chart that lies flat, 1.5 along north and .88 along east: water, depth lines, land, a grid and a pencilled course."""
    p = Paint("chart paper", plain(0xe8dfc4, .85, 60, .0002, .2, "paper"))
    slot = p.shader.inputs["Base Color"]
    colour = Value(p.t, slot.links[0].from_socket)
    east, north = p.x * -1.0, p.y * -1.0
    deep = p.noise(1.7, 1.7, .01, detail=5, own=False)       # the sea bed
    land = deep.op("GREATER_THAN", .60)
    colour = p.mix(colour, hue(0xa9cbd0), deep.op("GREATER_THAN", .52) * .8)
    colour = p.mix(colour, hue(0xd9b777), land)
    line = lambda v, wide: (v - .5).op("ABSOLUTE").op("GREATER_THAN", .5 - wide)
    colour = p.mix(colour, hue(0x4f7f95), line((deep * 26).op("FRACT"), .045) * (1 - land) * .8)
    colour = p.mix(colour, hue(0x3d3226), (deep - .60).op("ABSOLUTE").op("LESS_THAN", .003))
    grid = line((east * (1 / .125)).op("FRACT"), .006).high(line((north * (1 / .125)).op("FRACT"), .006))
    colour = p.mix(colour, hue(0x6d8088), grid * .55)
    course = (east + north * .22 - .02 + (north * 5).op("SINE") * .015).op("ABSOLUTE").op("LESS_THAN", .0014)
    colour = p.mix(colour, hue(0xb0352a), course)
    r = ((east + .22) * (east + .22) + (north - .42) * (north - .42)).op("SQRT")         # compass rose
    turn = (north - .42).op("ARCTAN2", east + .22) * (36 / math.tau) + 36.5
    marks = (turn.op("FRACT") - .5).op("ABSOLUTE").op("LESS_THAN", .06) * r.op("LESS_THAN", .115) * r.op("GREATER_THAN", .1)
    rose = marks.high((r - .118).op("ABSOLUTE").op("LESS_THAN", .0012)).high((r - .075).op("ABSOLUTE").op("LESS_THAN", .001))
    colour = p.mix(colour, hue(0x8c2f5c), rose)
    rim = (east.op("ABSOLUTE") - .41).op("ABSOLUTE").op("LESS_THAN", .002).high((north.op("ABSOLUTE") - .72).op("ABSOLUTE").op("LESS_THAN", .002))
    put(p.t, slot, p.mix(colour, hue(0x3d3226), rim))
    return p.m


def ShipChartTable():
    """Chart table of the bridge, 2.5 long. Faces +x, with drawers for flat charts. Origin: floor under its middle. The top is .94 up."""
    brass, tin, navy = steel(0x9b6a35, .25, .2, rough=.3, name="old brass"), stainless(), steel(0x26343b, .3, .4, name="slate")
    box(navy, -.03, .045, 0, .98, .09, 2.32, .004)
    box(teak("z"), 0, .48, 0, 1.02, .8, 2.38, .006)
    for i in range(5):                                       # shallow drawers for flat charts
        y = .165 + .148 * i
        box(teak("z"), .521, y, -.42, .02, .138, 1.44, .005)
        for z in (-.86, .02):
            pull(.531, y, z, .1)
        box(brass, .533, y, -.42, .004, .034, .1, .001)      # label holder
        box(plain(0xe8dfc4, .85, 60, .0002, .2, "paper"), .5355, y, -.42, .002, .024, .088, 0)
    for z in (.57, .965):                                    # and two cupboards
        front(.51, .46, z, .73, .385, (.12, .12 if z < .7 else -.12))
    for i in range(8):
        box(teak("z"), -.5 + .1429 * i, .91, 0, .1424, .036, 2.44, .0015)
    for s in (-1, 1):                                        # raised edge
        box(teak("z"), s * .586, .917, 0, .028, .076, 2.5, .006)
        box(teak("x"), 0, .917, s * 1.236, 1.15, .076, .028, .006)
    box(chartpaper(), 0, .9315, 0, .88, .004, 1.5, 0)
    clear = plain(0xc9a24a, .3, 20, .0002, .2, "ruler")      # parallel ruler, dividers, pencils, weights
    for a in (0, .055):
        box(clear, .12 + a, .9365, .12 - a * .3, .036, .006, .42, .0015, (24, "y"))
    for z in (-.03, .23):
        box(brass, .148 + (z - .1) * .42, .9405, z + .015, .075, .003, .012, .0008, (-20, "y"))
    for s in (-1, 1):
        rod(brass, (-.08, .943, -.3), (.07, .937, -.3 + s * .03), .0035, .0012, 7)
    turned(brass, (-.085, .936, -.3), [(.009, 0), (.009, .012), (0, .014)], 14)
    for x, z, code, a in ((.3, -.2, 0xc98a1c, .5), (.33, -.12, 0x9b2a1c, .2)):
        rod(plain(code, .35, 20, .0002, .2), (x, .938, z), (x + .15 * math.sin(a), .938, z + .15 * math.cos(a)), .0036, n=6)
    for x, z in ((-.4, -.7), (.4, -.7), (.4, .7), (-.4, .7)):
        turned(brass, (x, .934, z), [(.03, 0), (.032, .004), (.032, .016), (.02, .022), (.009, .024), (.009, .034), (.013, .042), (0, .048)], 22)
    turned(navy, (-.47, .93, .98), [(.055, 0), (.055, .01), (.02, .022), (.012, .03)], 24)                                   # chart lamp on a bent neck
    tube(tin, bend([(-.47, .95, .98), (-.47, 1.1, .98), (-.44, 1.25, .95), (-.34, 1.33, .88), (-.24, 1.3, .82)], 5), .007, 8)
    rod(navy, (-.25, 1.31, .826), (-.19, 1.245, .79), .02, .05, 20)
    rod(plain(LIT, .15, 8, .0002, .1), (-.196, 1.252, .794), (-.187, 1.242, .788), .042, .042, 18)


def gauge(name, x, y, z, r=.1):
    """Round panel gauge that faces +x: a face set back behind a rolled rim, and a thin needle. x: the panel. y, z: middle. r: outer radius. name: in GAUGES of dials.py."""
    rim, black = steel(0x2a2e30, .28, .35, name="gauge rim"), plain(0x0c0e0f, .7, 40, .0002, .2, "gauge black")
    turned(rim, (x, y, z), [(r, 0), (r, .013), (r * .985, .0175), (r * .95, .019), (r * .92, .0165), (r * .9, .004)], 48, "x")
    q = r * .905
    picture("gauges.png", (x + .006, y - q, z - q), (0, 0, 2 * q), (0, 2 * q, 0), gauge_part(name), .16, disc=48)
    t = math.radians(turn(name, GAUGES[name][6]))
    def along(d, side=0):                                    # point d from the middle along the needle, side to the right of it
        return (x + .0105, y + d * math.cos(t) - side * math.sin(t), z + d * math.sin(t) + side * math.cos(t))
    pale, tip = plain(0xe6dfcb, .4, 20, .0001, .1, "needle"), plain(0xd4481f, .4, 20, .0001, .1, "needle tip")
    slab(pale, [along(-.24 * r, -.026 * r), along(-.24 * r, .026 * r), along(.5 * r, .016 * r), along(.5 * r, -.016 * r)], (.0012, 0, 0))
    slab(tip, [along(.5 * r, -.016 * r), along(.5 * r, .016 * r), along(.76 * r, .005 * r), along(.76 * r, -.005 * r)], (.0012, 0, 0))
    turned(black, (x + .006, y, z), [(.1 * r, 0), (.1 * r, .0065), (.07 * r, .008), (0, .008)], 20, "x")


def BridgeGauges():
    """The gauges and the starting panel of the wheelhouse dash, on three plates screwed to its front. Origin: as HelmDash.

    The engine's own three stand together ahead of the engine lever, tanks and batteries left of the wheel, and the starting panel right of it."""
    slate, iron, tin = steel(0x3b464a, .45, .5, name="gauge plate"), steel(None, .6, .8), stainless()
    face, y = .004, .234                                     # face: front of the plates. y: their middle
    for z, wide in ((-1.72, .66), (-.375, .42), (.61, .25)): # z: middle, starboard of the centre line. wide: width
        box(slate, face - .015, y, z, .03, .206, wide, .004)
        for s in (-1, 1):
            for h in (-.088, .088):
                turned(iron, (face, y + h, z + s * (wide / 2 - .014)), [(.006, 0), (.005, .003), (0, .004)], 8, "x")
    for name, z in (("oil", -1.925), ("coolant", -1.72), ("air", -1.515), ("fuel", -.475), ("volts", -.275)):
        gauge(name, face, y, z, .092)
    plate("ENGINE", 0x1b3a40, 0xe9e5d6, face, y + .062, .61, .15, .034, .018)
    turned(tin, (face, y, .54), [(.021, 0), (.021, .005), (.016, .01), (0, .01)], 20, "x")                                                     # key switch, with its key
    box(tin, face + .024, y, .54, .03, .026, .004, .0015)
    button(face, y, .61, .017, GREEN)
    button(face, y, .67, .017, 0xb93020)
    for k, code in enumerate((LIT, 0xc98a1c, 0xb93020)):
        lamp(face, y - .057, .55 + .06 * k, .0095, code)


def EngineBoard():
    """The main engine's instrument board, for the bulkhead that faces the engine's after end.
    Faces +x. Origin: the middle of the board, on the front of the two frames that it hangs across, .96 apart."""
    dark, tin, iron = steel(0x26343b, .55, .9, name="old slate"), stainless(), steel(None, .6, .8)
    rubber = plain(0x15191b, .6, 60, .0006, .4, "hose")
    for y in (-.15, .15):                                    # rails from frame to frame
        box(dark, .012, y, 0, .024, .05, 1.03, .003)
        for s in (-1, 1):
            bolt(iron, .024, y, s * .48, .01, "x", .011)
    box(dark, .084, 0, 0, .12, .47, .88, .01)                # cabinet
    box(tin, .146, 0, 0, .006, .43, .84, .004)               # its door
    for y in (-.13, .13):                                    # hinges
        turned(iron, (.147, y - .035, -.425), [(.008, 0), (.008, .07), (0, .07)], 12, "y")
    face = .149                                              # front of the door
    for name, z in (("oil", -.265), ("coolant", 0), ("gear", .265)):
        gauge(name, face, .06, z, .112)
    plate("MAIN ENGINE", 0x1b3a40, 0xe9e5d6, face, -.115, 0, .3, .05, .026)
    button(face, -.13, -.31, .024, GREEN)
    button(face, -.13, -.22, .024, 0xb93020)
    for k, code in enumerate((LIT, 0xc98a1c, 0xb93020)):
        lamp(face, -.13, .2 + .07 * k, .017, code)
    for z in (-.3, -.2, .3):                                 # cable glands, and conduits up to the pipes under the deck
        turned(iron, (.085, .235, z), [(.022, 0), (.022, .02), (.016, .024), (.016, .04)], 12, "y")
        tube(rubber if z > 0 else iron, [(.085, .26, z), (.085, 1.1, z)], .011, 10)
    box(iron, .06, .6, -.25, .012, .03, .17, .002)           # their clip


def BilgeLines():
    """Suction hose and discharge pipe of BilgePump in the Northbound's engine room. Origin and turn: as that pump, whose ports they start in.
    x: toward the after bulkhead is negative. z: toward the hull is positive."""
    rubber, zinc, iron = plain(0x15191b, .6, 60, .0006, .4, "hose"), steel(None, .35, .5, True), steel(None, .6, .8)
    tube(rubber, bend([(0, .132, .2), (0, .132, .27), (0, .06, .29), (0, .0, .29)], 6), .034, 16)
    turned(iron, (0, 0, .29), [(.07, 0), (.07, .01), (.045, .012), (.045, .03), (.037, .03)], 20, "y")                                       # its flange on the floor
    for k in range(4):
        bolt(iron, .056 * math.cos(k * math.tau / 4 + .8), .01, .29 + .056 * math.sin(k * math.tau / 4 + .8), .006, "y", .007)
    x, z = -.077, .086                                       # the pipe over the discharge port
    tube(rubber, [(x, .29, z), (x, .4, z)], .034, 16)
    turned(zinc, (x, .38, z), [(.037, 0), (.037, .014), (.034, .014)], 20, "y")
    tube(zinc, [(x, .39, z), (x, 2.72, z)], .028, 16)
    turned(iron, (x, .56, z), [(.028, 0), (.046, .004), (.046, .016), (.036, .02), (.05, .05), (.05, .09), (.036, .12), (.046, .124), (.046, .136), (.028, .14)], 20, "y")   # check valve
    box(iron, x, .63, z + .055, .03, .03, .02, .004)
    for y in (1.0, 2.0):                                     # brackets to the bulkhead
        turned(iron, (x, y, z), [(.033, 0), (.033, .03), (.028, .03)], 16, "y")
        box(iron, x - .125, y + .015, z, .2, .03, .008, .002)


def ShipEngineEnd():
    """After end of the Northbound's main engine: flywheel housing, and coupling guard.
    Faces +x. Origin: the middle of the crankshaft, on the end face of the block."""
    coat, dark = steel(0x1f7f6b, .5, .9, name="engine green"), steel(0x26343b, .55, .9, name="old slate")
    iron = steel(None, .6, .8)
    rubber, amber = plain(0x15191b, .6, 60, .0006, .4, "hose"), steel(HAUL, .6, 1.2, name="guard amber")
    box(coat, .02, -.075, 0, .05, 1.47, 1.63, .012)          # end plate, over the whole open end of the block
    turned(coat, (.0, 0, 0), [(.77, 0), (.77, .07), (.735, .085), (.72, .09), (.66, .2), (.655, .225), (.69, .23), (.69, .262), (.62, .268), (.612, .26), (.612, .1), (0, .1)], 64, "x")
    for i in range(20):
        t = i * math.tau / 20
        bolt(iron, .085, .745 * math.cos(t), .745 * math.sin(t), .013, "x", .014)
        if i % 2:
            slab(coat, [(.08, .72 * math.cos(t) + a * math.sin(t), .72 * math.sin(t) - a * math.cos(t)) for a in (-.008, .008)] +
                 [(.23, .665 * math.cos(t) + a * math.sin(t), .665 * math.sin(t) - a * math.cos(t)) for a in (.008, -.008)], (0, .02 * math.cos(t), .02 * math.sin(t)))
    for i in range(16):
        t = i * math.tau / 16 + .1
        bolt(iron, .262, .662 * math.cos(t), .662 * math.sin(t), .01, "x", .011)
    turned(iron, (.17, 0, 0), [(.6, 0), (.6, .05), (.56, .055), (.55, .03), (.24, .03), (.22, .06), (.12, .07), (.11, .2), (0, .2)], 56, "x")      # flywheel
    for i in range(40):                                      # white timing marks are paint; these are the teeth of the starter ring
        t = i * math.tau / 40
        box(iron, .232, .585 * math.cos(t), .585 * math.sin(t), .02, .03, .022, 0, (math.degrees(t), "x"))
    for i in range(8):
        t = i * math.tau / 8
        turned(dark, (.195, .4 * math.cos(t), .4 * math.sin(t)), [(.075, 0), (.075, .012), (.055, .008), (0, .006)], 20, "x")
        bolt(iron, .235, .17 * math.cos(t), .17 * math.sin(t), .014, "x", .015)
    for r in (.62, .5, .38, .26, .14):                       # wire guard in front of it
        ring(amber, (.31 + .06 * (1 - (r / .62) ** 2), 0, 0), r, .0055, "x", 44, 5)
    for i in range(12):
        t = i * math.tau / 12
        c, s = math.cos(t), math.sin(t)
        tube(amber, [(.262, .64 * c, .64 * s), (.31, .62 * c, .62 * s), (.331, .5 * c, .5 * s), (.347, .38 * c, .38 * s), (.36, .26 * c, .26 * s), (.367, .14 * c, .14 * s)], .0065, 6)
    # Starter motor low on one side, and a drain hose on the other
    turned(dark, (.2, -.42, .69), [(.05, 0), (.075, .012), (.075, .2), (.06, .22), (0, .222)], 24, "x")
    box(coat, .2, -.42, .67, .05, .19, .16, .01)
    turned(dark, (.24, -.31, .69), [(.036, 0), (.036, .14), (.02, .15), (0, .15)], 16, "x")
    tube(rubber, bend([(.12, -.5, -.68), (.24, -.56, -.72), (.26, -.7, -.72), (.12, -.82, -.7)], 4), .017, 8)
    for s in (-1, 1):                                        # mounts
        box(dark, .13, -.72, s * .6, .26, .07, .24, .008)
        bolt(iron, .13, -.685, s * .6, .028, "y", .03)


# ---------------------------------------------------------------- the Northbound's bridge
# Laid out after real wheelhouses of Alaskan pot boats. BridgeLining and BridgeFloor are written in the ship's own axes, x to starboard and z forward,
# with the origin on the bridge deck below the centre line at the transom. The other three face aft: x is metres aft of the dash (ship z 9.45),
# z is starboard and y is up from the bridge deck, so that a reader at the wheel looks at their front.

def cherry(axis):
    """Varnished cherry plywood and trim, without open cracks. axis: "x", "y" or "z", the way its grain runs."""
    name = "cherry " + axis
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    grain = lambda run, cross, detail: p.noise(*[run if axis == a else cross for a in "xzy"], detail=detail)
    fibre, figure = grain(1.1, 70, 4), grain(.5, 9, 3)       # fine lines, and the broad waves between them
    colour = p.mix(hue(0x71361d), hue(0xb0653a), (fibre * .5 + figure * .6 - .05).ramp(.25, .8))
    colour = p.gain(colour, .88 + p.piece * .22 + p.edge(.005) * .35)
    colour = p.mix(p.gain(colour, .45), colour, p.shade(.1).ramp(.2, .85))
    return p.done(colour, .3 + fibre * .1 + p.noise(6, detail=6) * .1, fibre, .0004)


def paintwork():
    """White enamel of the lined walls, a little yellowed and scuffed."""
    return plain(0xe3dfd2, .42, 30, .0003, .3, "wall enamel")


def laminate():
    """Black, hard-wearing counter top."""
    return plain(0x24282a, .38, 220, .0002, .25, "black laminate")


def BridgeLining():
    """Inside finish of the bridge: white walls over wood panelling, and a ceiling of dark sheets between thin battens.

    It covers the hull steel, the window posts and the beams. The windows stay open. Inside it is 5.86 wide, 8.53 long and 2.4 high."""
    white, slate, tin = paintwork(), plain(0x59646a, .85, 160, .0002, .2, "ceiling sheet"), stainless()
    port, star, aft, bow = -2.53, 3.285, 1.395, 9.905         # faces of the four walls, ship metres
    posts = (1.42, 2.75, 4.2, 5.65, 7.1, 8.55, 9.88)         # window posts along each side
    for x, s in ((port, 1), (star, -1)):                     # s: which way the wall faces
        for a, b in zip(posts, posts[1:]):                   # sheets below the windows
            box(cherry("y"), x - s * .006, .47, (a + b) / 2, .012, .74, b - a - .012, .002)
            box(cherry("y"), x + s * .003, .47, b, .012, .74, .05, .003)
        box(cherry("z"), x + s * .016, .855, (aft + bow) / 2, .06, .032, bow - aft, .006)                      # rail under the glass
        box(plain(0x1c2122, .8, 60, .0008, .4), x + s * .002, .05, (aft + bow) / 2, .02, .1, bow - aft, .003)  # rubber skirting
        box(white, x - s * .006, 2.31, (aft + bow) / 2, .012, .2, bow - aft, .002)
        box(cherry("z"), x + s * .004, 2.2, (aft + bow) / 2, .03, .03, bow - aft, .004)
        for z in posts[1:-1]:
            box(white, x - s * .004, 1.53, z, .016, 1.32, .2, .003)
            for k in (-.1, .1):
                box(cherry("y"), x + s * .004, 1.53, z + k, .022, 1.32, .018, .004)
            for y in (.95, 1.53, 2.1):
                turned(tin, (x + s * .004, y, z), [(.007, 0), (.005, s * .002), (0, s * .003)], 8, "x")
    for z, s in ((aft, 1), (bow, -1)):                       # the ends
        box(white, .375, 2.31, z - s * .006, 5.85, .2, .012, .002)
        for x in (-2.5, -1.1, -.25, 1.22, 2.62, 3.24):
            box(white, x, 1.42, z - s * .004, .13, 1.62, .016, .003)
            for k in (-.065, .065):
                box(cherry("y"), x + k, 1.42, z + s * .004, .016, 1.62, .022, .004)
    for i in range(5):                                       # panelling under the after windows
        box(cherry("y"), -2.545 + 1.169 * (i + .5), .34, aft - .004, 1.157, .56, .016, .002)
    box(cherry("x"), .375, .64, aft + .014, 5.85, .032, .06, .006)
    columns, rows = 5, 8                                     # ceiling sheets across and along
    wide, long_ = (star - port) / columns, (bow - aft) / rows
    for i in range(columns):
        for j in range(rows):
            box(slate, port + wide * (i + .5), 2.413, aft + long_ * (j + .5), wide - .004, .014, long_ - .004, .002)
            for a in (-.36, .36):                            # screws
                turned(tin, (port + wide * (i + .5) + a * wide * 1.25, 2.407, aft + long_ * (j + .5) + a * long_ * .3), [(.007, 0), (.005, -.002), (0, -.003)], 6)
    for i in range(1, columns):
        box(cherry("z"), port + wide * i, 2.4, aft + long_ * rows / 2, .042, .016, bow - aft, .004)
    for j in range(1, rows):
        box(cherry("x"), (port + star) / 2, 2.401, aft + long_ * j, star - port, .016, .042, .004)
    for x in (-.86, 1.62):                                   # rails to hold in a sea
        tube(tin, [(x, 2.4, 2.2), (x, 2.33, 2.24), (x, 2.325, 2.4), (x, 2.325, 7.8), (x, 2.33, 7.96), (x, 2.4, 8)], .015, 10)
        for z in (4.1, 6.1):
            rod(tin, (x, 2.325, z), (x, 2.4, z), .011, n=10)
        for z in (2.2, 4.1, 6.1, 8):
            turned(tin, (x, 2.404, z), [(.034, 0), (.032, -.006), (.014, -.009)], 14)
    for x, z in LIGHTS:
        turned(tin, (x, 2.408, z), [(.095, 0), (.095, -.012), (.086, -.018), (.074, -.018), (.072, -.004)], 28)


LIGHTS = [(x, z) for x in (-1.96, .38, 2.7) for z in (2.98, 5.12, 7.24)]     # ceiling lamps of the bridge: metres to starboard, and forward of the transom


def matting():
    """Black-grey rubber with raised studs, worn smooth and paler where people walk."""
    p = Paint("bridge matting")
    step = 1 / .032                                          # studs per metre
    a, b = ((p.x * step).op("FRACT") - .5), ((p.y * step).op("FRACT") - .5)
    stud = (a * a + b * b).op("SQRT").ramp(.4, .3)           # 1 on a stud, 0 between them
    cloud, fine = p.noise(1.4, own=False, detail=6), p.noise(40, own=False, detail=4)
    trod = p.noise(.7, own=False, detail=3).ramp(.42, .66)
    colour = p.gain(hue(0x4a5153), .62 + stud * .3 + cloud * .3)
    colour = p.mix(colour, p.gain(hue(0x7c7b70), .8 + fine * .3), trod * stud * .4)
    colour = p.mix(p.gain(colour, .4), colour, p.shade(.15).ramp(.2, .85))
    return p.done(colour, .74 - trod * stud * .2, stud * .8 + fine * .1, .0016)


def BridgeFloor():
    """Rubber matting over the bridge deck, round the stairwell, and a thick mat to stand on at the wheel."""
    rubber, trim, black = matting(), stainless(), plain(0x16191a, .85, 90, .0012, .5, "standing mat")
    for x0, x1, z0, z1 in ((-1.02, 3.3, 1.4, 5.4), (-1.02, 3.3, 5.4, 9.44), (-2.54, -1.02, 1.4, 6.2), (-2.54, -1.02, 8.76, 9.44)):
        box(rubber, (x0 + x1) / 2, .004, (z0 + z1) / 2, x1 - x0, .008, z1 - z0, 0)
    for x0, x1, z0, z1 in ((-1.045, -1.005, 6.18, 8.78), (-2.3, -1.02, 6.18, 6.22), (-2.3, -1.02, 8.74, 8.78)):        # metal edge at the stairs
        box(trim, (x0 + x1) / 2, .006, (z0 + z1) / 2, x1 - x0, .013, z1 - z0, .003)
    box(trim, 1.14, .0085, 5.4, 4.32, .004, .04, .001)       # and over the seam
    box(black, .55, .014, 8.98, 1.5, .02, .66, .008)
    for i in range(24):
        box(black, -.14 + .06 * i, .026, 8.98, .034, .008, .58, .003)


def plaque(material, c, r, u, w, h, near, far):
    """Flat box in any direction. c: Unity point in the middle of its front. r, u: unit vectors to the reader's right and up.
    w, h: size along them. near, far: how far its two faces stand out from c toward the reader, metres."""
    c, r, u = Vector(c), Vector(r), Vector(u)
    out = u.cross(r).normalized()
    slab(material, [tuple(c + r * (a * w / 2) + u * (b * h / 2) + out * near) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], tuple(out * (far - near)))


def facing(turn, tilt):
    """Unit vectors to the right and up of a screen that looks aft. turn: degrees toward starboard. tilt: degrees that it leans to look down."""
    a, b = math.radians(turn), math.radians(tilt)
    r = Vector((-math.sin(a), 0, math.cos(a)))
    out = Vector((math.cos(a) * math.cos(b), -math.sin(b), math.sin(a) * math.cos(b)))
    return r, r.cross(out).normalized()


# Screens of the bridge: picture, middle of the glass, its two directions, width and height in metres, and the piece of the picture. The names say where each hangs.
SCREENS = {
    "overhead cameras": ("cameras.png", (.34, 1.97, -2.0), facing(16, 9), .78, .44, (0, 0, 1, 1)),
    "overhead chart": ("moored.png", (.3, 1.97, -1.12), facing(8, 9), .74, .47, (0, 0, 1, 1)),
    "dash chart": ("moored.png", (.028, 1.048, 1.146), facing(0, 0), .642, .408, (0, 0, 1, 1)),
    "overhead sounder": ("sounder.png", (.33, 1.97, 2.4), facing(-18, 9), .78, .44, (0, 0, 1, 1)),
    "dash forecast": ("weather.png", (-.05, 1.43, -1.8), facing(14, -10), .4, .26, (0, 0, 1, 1)),
    "pod engine": ("engine.png", (-.034, 1.0, 2.1), facing(0, -13), .4, .25, (0, 0, 1, 1)),
    "pod autopilot": ("small.png", (-.036, 1.03, 2.545), facing(0, -13), .17, .055, (0, .752, 1, 1)),
    "pod alarms": ("small.png", (-.034, 1.0, 2.93), facing(0, -13), .38, .178, (0, 0, 1, .375)),
    "wing tally": ("tally.png", (1.4, 1.0, 3.028), ((1, 0, 0), (0, .949, .316)), .5, .3125, (0, 0, 1, 1)),
    "wing rail camera": ("cameras.png", (1.98, 1.0, 3.028), ((1, 0, 0), (0, .949, .316)), .5, .3125, (0, .337, .664, 1)),
    "wing radio one": ("small.png", (.66, 1.085, 3.043), ((1, 0, 0), (0, .949, .316)), .15, .035, (0, .5625, 1, .75)),
    "wing radio two": ("small.png", (.66, .93, 2.9915), ((1, 0, 0), (0, .949, .316)), .15, .035, (0, .375, 1, .5625)),
}


def BridgeGlow():
    """Everything on the bridge that is lit: the glass of its screens and the lenses of the ceiling lamps. The game makes this model glow."""
    for file, c, (r, u), w, h, part in SCREENS.values():
        r, u = Vector(r), Vector(u)
        picture(file, tuple(Vector(c) - r * (w / 2) - u * (h / 2)), tuple(r * w), tuple(u * h), part)
    lens = plain(0xfff0d2, .2, 6, .0001, 0, "lamp lens")
    for x, z in LIGHTS:                                      # from the ship's axes to this model's
        turned(lens, (9.45 - z, 2.4, x), [(.073, 0), (.06, -.004), (0, -.006)], 24)


def casing(name, rim=.014, deep=.045, back=None):
    """Case of one screen: a frame round the glass and a body behind it. name: key of SCREENS. rim: width of the frame. deep: thickness of the body."""
    _, c, (r, u), w, h, _ = SCREENS[name]
    shell = back or plain(0x14181a, .42, 60, .0002, .25, "screen case")
    r, u = Vector(r), Vector(u)
    plaque(shell, c, r, u, w + 2 * rim, h + 2 * rim, -deep, -.0015)
    for s in (-1, 1):
        plaque(shell, Vector(c) + r * (s * (w + rim) / 2), r, u, rim, h + 2 * rim, -.002, .005)
        plaque(shell, Vector(c) + u * (s * (h + rim) / 2), r, u, w, rim, -.002, .005)


def rockers(c, r, u, count, step=.036):
    """Row of black rocker switches in a plate, with a lit dot on some. c: Unity point in its middle. r, u: unit vectors to the reader's right and up. count: how many."""
    black, face = plain(0x111415, .35, 40, .0002, .2, "rocker"), plain(0x202628, .5, 60, .0002, .3, "rocker plate")
    c, r, u = Vector(c), Vector(r), Vector(u)
    plaque(face, c, r, u, count * step + .03, .09, 0, .006)
    for i in range(count):
        spot = c + r * ((i - (count - 1) / 2) * step)
        plaque(black, spot, r, (u + u.cross(r).normalized() * (.12 if i % 3 else -.12)).normalized(), step - .008, .05, .004, .013)
        plaque(enamel(GREEN if i % 3 else 0x4a2018), spot + u * .017, r, u, .008, .004, .012, .0175)


def handset(c, r, u, code=0x16191a, cable=None):
    """Radio microphone on a clip. c: Unity point of the wall behind it. r, u: unit vectors to the reader's right and up. code: colour. cable: Unity points for its coiled cord."""
    shell, dark = plain(code, .5, 60, .0004, .3), plain(0x2b3133, .6, 60, .0004, .4)
    c, r, u = Vector(c), Vector(r), Vector(u)
    out = u.cross(r).normalized()
    plaque(dark, c + u * .02, r, u, .03, .05, 0, .02)         # clip
    plaque(shell, c, r, u, .062, .1, .016, .046)
    plaque(shell, c + u * .035, r, u, .072, .036, .014, .05)
    for i in range(5):                                       # slots of its loudspeaker
        plaque(dark, c - u * (.03 - .011 * i), r, u, .04, .004, .045, .0475)
    plaque(enamel(0xb93020), c + r * .037 - u * .002, r, u, .008, .04, .022, .04)
    if cable:
        path, turns = bend([tuple(c + out * .03 - u * .05)] + cable, 24), []
        for i, (a, b) in enumerate(zip(path, path[1:])):     # the coil winds round this path
            way = (Vector(b) - Vector(a)).normalized()
            side = way.cross(Vector((.3, .2, 1))).normalized()
            for k in range(4):
                t = (i + k / 4) * 5.4
                turns.append(tuple(Vector(a).lerp(Vector(b), k / 4) + (side * math.cos(t) + way.cross(side) * math.sin(t)) * .006))
        tube(plain(0x15191b, .6, 60, .0004, .3), turns, .0024, 4)


def BridgeConsole():
    """Fixed joinery of the bridge: the front under the dash, the instrument box on the starboard counter, and the wing console along the starboard wall.

    The wing is .56 deep and 2.7 long, and its counter is as high as the dash's, .82."""
    dark, black, tin, iron = laminate(), plain(0x15191b, .5, 30, .0003, .3), stainless(), steel(None, .6, .8)
    slate = plain(0x2b3336, .45, 160, .0003, .25, "instrument plate")
    box(black, -.05, .05, .13, .02, .1, 5.1, 0)              # toe space
    for i in range(6):                                       # front under the dash
        z = -2.0 + .87 * i
        low = i in (1, 2)                                    # the row of switches and its sign are over these two
        box(cherry("y"), -.014, .3 if low else .41, z, .022, .4 if low else .62, .856, .003)
        if i != 2:
            for s in (-1, 1):
                turned(tin, (-.003, .44 if low else .62, z + s * .05), [(.013, 0), (.012, .004), (.008, .014), (.013, .02), (0, .024)], 14, "x")
            box(black, -.0025, .3 if low else .41, z, .002, .4 if low else .62, .005, 0)
    box(cherry("z"), .003, .77, .14, .03, .05, 5.16, .005)   # rail under the counter's edge
    box(slate, -.001, .25, .105, .012, .2, .6, .003)         # heater outlet at the captain's feet
    for i in range(9):
        box(black, .009, .17 + .02 * i, .105, .012, .008, .55, .002, (25, "z"))
    tube(tin, [(-.01, .16, -.42), (.12, .16, -.42), (.14, .16, -.38), (.14, .16, .59), (.12, .16, .63), (-.01, .16, .63)], .016, 10)           # foot rail
    # Instrument box, 1.36 wide, on the counter behind the engine levers
    slab(cherry("z"), [(-.005, .82, 1.8), (-.09, 1.175, 1.8), (-.41, 1.175, 1.8), (-.41, .82, 1.8)], (0, 0, 1.42))
    r, u = facing(0, -13)
    plaque(slate, (-.043, 1.0, 2.51), r, u, 1.32, .33, 0, .004)
    for z in (1.87, 2.51, 3.15):
        for y in (.86, 1.14):
            turned(iron, (-.003 - (y - .82) * .24, y, z), [(.006, 0), (.005, .003), (0, .004)], 8, "x")
    casing("pod engine", .016, .02)
    casing("pod alarms", .01, .02)
    casing("pod autopilot", .014, .02)
    turned(black, (-.022, .915, 2.49), [(.034, 0), (.033, .02), (.029, .026), (0, .027)], 26, "x")                                             # its course knob
    box(enamel(HAUL), .006, .938, 2.49, .003, .018, .004, 0)
    for i, code in enumerate((GREEN, 0x59646a, 0xb93020)):
        button(-.02, .915, 2.565 + .03 * i - .005, .0095, code, 12)
    # Wing console. face: its front. wall: its back. long_: its length, metres
    face, wall, long_ = 2.74, 3.27, 2.75
    box(black, 1.4, .05, 3.03, 2.6, .1, .48, 0)
    box(cherry("y"), 1.395, .44, 3.02, long_ - .06, .68, .53, .004)
    box(cherry("y"), long_ - .008, .44, 3.01, .02, .7, .55, .004)
    for i in range(4):                                       # doors toward the captain
        x = .42 + .62 * i
        box(cherry("y"), x, .45, face + .008, .6, .62, .02, .004)
        box(black, x, .45, face + .0035, .5, .52, .012, .002)
        box(cherry("y"), x, .45, face + .001, .49, .51, .012, .004)
        turned(tin, (x + .25, .62, face - .004), [(.013, 0), (.012, -.004), (.008, -.014), (.013, -.02), (0, -.024)], 14, "z")
    box(dark, 1.4, .803, 3.0, long_ - .02, .034, .57, .003)
    box(cherry("x"), 1.41, .806, face - .028, long_ - .01, .05, .028, .008)
    box(cherry("z"), long_ + .008, .806, 3.0, .028, .05, .6, .008)
    slope = [(2.978, .82), (3.1, 1.187), (wall, 1.187), (wall, .82)]                                                                             # section of the raised back
    slab(cherry("x"), [(.36, y, z) for z, y in slope], (long_ - .4, 0, 0))
    r, u = (1, 0, 0), (0, .949, .316)
    plaque(slate, (1.5, 1.0, 3.0375), r, u, 2.2, .34, 0, .003)
    casing("wing tally", .016, .02)
    casing("wing rail camera", .016, .02)
    for y, z, name in ((1.085, 3.066, "wing radio one"), (.93, 3.0145, "wing radio two")):
        plaque(black, (.66, y, z), r, u, .44, .125, 0, .02)   # radio sets
        _, c, (a, b), w, h, _ = SCREENS[name]
        for i in range(4):
            plaque(plain(0x59646a, .45, 20, .0003, .3), (.735 - .05 * i, y - .034, z - .0125), r, u, .034, .012, .018, .025)
        for x, k in ((.83, .026), (.49, .019)):
            turned(black, (x, y - .004, z - .02), [(k, 0), (k * .94, -.018), (k * .8, -.022), (0, -.023)], 18, "z")
    for y, z in ((1.095, 3.0695), (.99, 3.0345), (.885, 2.9995)):
        rockers((2.45, y, z), r, u, 7)
    # On the counter: keyboard, mouse, and the box of the crane's second control
    box(black, 1.98, .83, 2.87, .43, .018, .14, .004, (-4, "x"))
    for i in range(5):
        for k in range(14):
            if i != 4 or k < 3 or k > 9:
                box(plain(0x30383b, .5, 40, .0002, .3, "keys"), 1.78 + .0308 * k, .843 - (i - 2) * .0017, 2.82 + .0245 * i, .026, .008, .02, .002)
    box(plain(0x30383b, .5, 40, .0002, .3, "keys"), 1.98, .8395, 2.918, .18, .008, .02, .002)
    box(plain(0x27465a, .9, 200, .0004, .3, "mouse pad"), 1.6, .823, 2.86, .22, .005, .18, .002)
    cushion(black, 1.6, .84, 2.86, .062, .032, .1, .013)
    box(slate, 1.12, .85, 2.86, .2, .06, .16, .008)
    turned(plain(0x1c2122, .8, 60, .0008, .4), (1.12, .88, 2.86), [(.045, 0), (.042, .012), (.034, .02), (.036, .03), (.022, .042), (.012, .055)], 18)
    rod(tin, (1.12, .92, 2.86), (1.12, .99, 2.86), .008, n=10)
    turned(black, (1.12, .985, 2.86), [(.012, 0), (.02, .008), (.022, .05), (.019, .07), (.012, .078), (0, .08)], 18)
    for s in (-1, 1):
        turned(enamel(0xb93020 if s < 0 else GREEN), (1.12 + s * .075, .88, 2.82), [(.013, 0), (.013, .007), (0, .009)], 14)


def BridgeOutfit():
    """Loose gear and hung gear of the bridge: cases of the overhead screens with their arms and wiring, radio handsets, a telephone, papers,
    a hand radio charger, an extinguisher and a clock."""
    black, tin, white = plain(0x14181a, .42, 60, .0002, .25, "screen case"), stainless(), plain(0xe9e6dc, .4, 30, .0002, .3, "phone")
    wire = plain(0x101314, .6, 40, .0002, .3, "wire")
    for name in ("overhead cameras", "overhead chart", "overhead sounder"):
        casing(name, .014, .04)
        _, c, (r, u), w, h, _ = SCREENS[name]
        c, r, u = Vector(c), Vector(r), Vector(u)
        out = u.cross(r).normalized()
        plaque(black, c, r, u, .46, .26, -.066, -.038)        # its deeper back
        hub = c - out * .085
        plaque(tin, c, r, u, .12, .12, -.078, -.066)
        rod(tin, tuple(hub), (hub.x, 2.4, hub.z), .017, n=14)
        turned(tin, (hub.x, 2.404, hub.z), [(.062, 0), (.06, -.006), (.022, -.01)], 20)
        rod(tin, tuple(c - out * .07), tuple(hub), .024, n=14)
        for s in (-1, 1):                                    # power and picture cables, taped to the arm
            a = c - out * .06 + r * (s * .1) - u * .1
            tube(wire, bend([tuple(a), tuple(a - out * .05 - u * .035), (hub.x - .02, hub.y - .03, hub.z + s * .03), (hub.x - .012, 2.2, hub.z + s * .018), (hub.x - .014, 2.402, hub.z + s * .024)], 7), .0045, 6)
        for y in (2.1, 2.24):
            turned(wire, (hub.x, y, hub.z), [(.026, 0), (.026, .014)], 12)
        turned(enamel(GREEN), tuple(c + r * (w / 2 - .02) - u * (h / 2 + .007) + out * .0045), [(.0025, 0), (0, .001)], 8, "x")
    casing("dash forecast", .02, .05)
    _, c, (r, u), w, h, _ = SCREENS["dash forecast"]
    for s in (-1, 1):                                        # its cradle on top of the dash
        plaque(black, Vector(c) + Vector(r) * (s * (w / 2 + .034)), r, u, .01, .12, -.05, .0)
    box(black, -.09, 1.222, -1.79, .11, .022, .47, .006, (14, "y"))
    r, u = (1, 0, 0), (0, 1, 0)                             # gear on the starboard wall and posts, which face port
    for x, tail in ((.86, .12), (.94, -.1)):                 # two handsets by the window, forward
        handset((x, 1.86, 3.27), r, u, 0x16191a, [(x + tail, 1.62, 3.22), (x + tail * .7, 1.44, 3.2), (x + tail * .2, 1.7, 3.262), (.9, 2.18, 3.28)])
    plaque(black, (.9, 2.31, 3.28), r, u, .3, .09, 0, .06)   # loudspeaker over them
    for i in range(6):
        plaque(wire, (.9, 2.283 + .011 * i, 3.22), r, u, .22, .004, 0, .002)
    plaque(white, (2.35, 1.42, 3.272), r, u, .1, .25, 0, .04) # telephone on the next post
    plaque(white, (2.37, 1.42, 3.232), r, u, .045, .2, .012, .03)
    for y in (1.335, 1.505):
        plaque(white, (2.37, y, 3.232), r, u, .052, .04, 0, .036)
    for i in range(12):
        plaque(plain(0x8f938c, .5, 30, .0002, .3), (2.329 - .014 * (i % 3), 1.47 - .016 * (i // 3), 3.232), r, u, .01, .01, 0, .003)
    coil = bend([(2.37, 1.31, 3.23), (2.37, 1.12, 3.2), (2.34, 1.05, 3.21), (2.32, 1.16, 3.24), (2.32, 1.3, 3.25)], 22)
    tube(white, [(p[0] + .008 * math.cos(i * 2.1), p[1], p[2] + .008 * math.sin(i * 2.1)) for i, p in enumerate(coil)], .003, 5)
    # Papers that are stuck on. The logbook, mugs and flask are loose, see LooseGear
    card = plain(0xe8e4d6, .85, 60, .0002, .2, "paper")
    picture("papers.png", (.16, 1.35, 3.388), (.13, 0, 0), (0, .175, 0), (.25, 0, .4998, 1), .85)                                                                           # tide table, taped to the window
    picture("papers.png", (.0215, .955, .36), (0, .003, .075), (0, .1, -.003), (.5, 0, .7498, 1), .85)                                                                       # note stuck on the dash
    picture("papers.png", (-.02, 1.218, .5), (.0, 0, .1), (-.03, .13, 0), (.75, 0, 1, 1), .5, .002, card)                                                                    # snapshot that leans on the dash
    box(black, .5, .85, 2.93, .17, .06, .1, .01)             # charger with two hand radios
    for i, x in enumerate((.46, .54)):
        box(plain(0x20272a, .5, 60, .0004, .3), x, .93, 2.93, .056, .13, .038, .008)
        rod(black, (x - .017, .99, 2.93), (x - .017, 1.12, 2.93), .006, .004, 8)
        turned(black, (x + .015, .994, 2.93), [(.008, 0), (.008, .014), (0, .015)], 10)
        box(enamel(HAUL if i else GREEN), x, .955, 2.91, .03, .018, .003, .001)
    # On the after wall, seen from forward: extinguisher. Over the side windows: a brass clock
    red = enamel(0xb3261b)
    turned(red, (7.98, .3, -.68), [(.05, 0), (.064, .01), (.066, .03), (.066, .34), (.05, .38), (.024, .4), (.022, .42)], 24)
    box(black, 7.98, .74, -.68, .05, .04, .05, .006)
    box(black, 7.95, .785, -.68, .12, .014, .024, .004, (12, "z"))
    tube(black, bend([(7.955, .73, -.67), (7.9, .74, -.62), (7.89, .6, -.59), (7.905, .46, -.6)], 5), .008, 8)
    box(tin, 8.0, .56, -.68, .1, .024, .142, .003)
    brass = steel(0x9b6a35, .25, .2, rough=.3, name="old brass")
    for x in (3.1, 3.34):
        turned(brass, (x, 2.3, 3.275), [(.085, 0), (.088, -.012), (.082, -.03), (.074, -.032), (.07, -.024)], 32, "z")
        turned(plain(0xf0ead7, .3, 8, .0002, .1, "dial"), (x, 2.3, 3.253), [(.071, 0), (0, -.0005)], 32, "z")
        for i in range(12):
            t = i * math.tau / 12
            q = (x + .06 * math.sin(t), 2.3 + .06 * math.cos(t), 3.252)
            box(black, *q, .004, .012 if i % 3 else .018, .001, 0, (math.degrees(t), "z"))
        for t, far in ((2.4, .036), (4.0, .054)):
            rod(black, (x, 2.3, 3.25), (x + far * math.sin(t), 2.3 + far * math.cos(t), 3.25), .0022, n=5)


def loose(name, x, make, *things, home=False):
    """One part of LooseGear, which the game moves by itself. name: its name there. x: where it is baked, apart from the others, metres.
    make, things: function that builds it on the middle of its foot, and what that function needs after x, y, z.
    home: put it back at the model's origin after baking, where it belongs."""
    old = set(bpy.data.objects)
    make(x, 0, 0, *things)
    pieces = [o for o in bpy.data.objects if o not in old]
    bpy.ops.object.select_all(action="DESELECT")
    for o in pieces:
        o.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.convert(target="MESH")                    # bevels become real edges
    bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active
    foot = Matrix.Translation(at(x, 0, 0))
    whole.data.transform(foot.inverted() @ whole.matrix_world)
    whole.matrix_world = foot                                # its origin is the middle of its foot
    whole.name = "Move_" + name
    if home:
        whole["place"] = (0.0, 0.0, 0.0)


def LooseGear():
    """Small things that slide and fall in a storm, side by side. LooseProps.cs has their sizes and places, LooseView.cs draws them.
    The logbook is the model itself, and everything else is a part of it with its origin under its middle. Handles point to +x, tips and tops of pages to +z."""
    card, tin = plain(0xe8e4d6, .85, 60, .0002, .2, "paper"), stainless()
    picture("papers.png", (-.1, .0125, -.135), (.2, 0, 0), (0, 0, .27), (0, 0, .25, 1), .85, .012, card)

    def flask(x, y, z):
        turned(plain(0x2d5a46, .35, 30, .0002, .25, "flask"), (x, y, z), [(0, 0), (.044, 0), (.046, .01), (.046, .2), (.036, .225), (.036, .23)], 24)
        turned(tin, (x, y + .23, z), [(.038, 0), (.038, .05), (.03, .058), (0, .06)], 24)

    def cutlery(x, y, z, wide):                              # wide: of the fork's tines or the knife's blade
        box(tin, x, y + .0015, z, .008, .003, .17, .001)
        box(tin, x, y + .0015, z + .07, wide, .003, .055, .001)
    for i, (name, code) in enumerate((("MugRed", 0xb93020), ("MugCream", 0xe6e1d2), ("MugTeal", 0x2f7f92), ("MugSlate", 0x27343d))):
        loose(name, .3 + .2 * i, mug, code)
    loose("Coffee", 1.1, lambda x, y, z: turned(plain(0x24140b, .12, 6, .0001, .1, "coffee"), (x, y + .064, z), [(.0385, 0), (0, .001)], 18))
    loose("Plate", 1.4, saucer)
    loose("Flask", 1.7, flask)
    loose("Fork", 1.9, cutlery, .02)
    loose("Knife", 2.0, cutlery, .015)
    loose("Pencil", 2.1, lambda x, y, z: rod(plain(0xc98a1c, .35, 20, .0002, .2), (x, y + .0036, z - .074), (x, y + .0036, z + .074), .0036, n=6))


# ---------------------------------------------------------------- what the harbor workers use, at Gull Inlet and at Bell Bank

def soft(material, x, y, z, w, h, d, r=.04, turn=None):
    """box() with well-rounded edges, for moulded plastic. r: radius of the edges, metres."""
    thing = box(material, x, y, z, w, h, d, r, turn)
    thing.modifiers["edge"].segments = 3
    thing.data.polygons.foreach_set("use_smooth", [True] * len(thing.data.polygons))
    thing.modifiers.new("flat", "WEIGHTED_NORMAL")           # keeps the large faces looking flat
    return thing


def fishskin():
    """Wet herring: dark blue back, silver flanks. For fish(), which writes where the back is."""
    if "fishskin" in Paint.made:
        return Paint.made["fishskin"]
    p = Paint("fishskin")
    along, turn = p.along()                                  # 0 at the snout to 1 at the tail, and 0 on the back to 1 on the belly
    scale = p.noise(160, detail=2)
    flank = p.gain(hue(0xb9c4c6), .75 + scale * .5)
    colour = p.mix(p.gain(hue(0x27465c), .7 + scale * .6), flank, turn.ramp(.24, .40))
    colour = p.mix(colour, p.gain(hue(0x8d8a86), .8), along.ramp(.19, .15) * .55)                    # gill cover
    colour = p.mix(colour, hue(0x3c4a52), along.ramp(.84, .92))                                      # tail fin
    return p.done(colour, .26 + scale * .12, scale, .0004, .25)


def fish(x, y, z, yaw, tilt=0, roll=90, long=.27):
    """One herring. x, y, z: its middle. yaw: way it points, degrees from north. tilt: nose up. roll: 90 lies on its side. long: metres."""
    eye = plain(0x10151a, .15, 5, .0001, .1, "fish eye")
    half = [(0, .004, .003), (.06, .035, .018), (.2, .075, .036), (.42, .098, .044), (.65, .07, .03), (.84, .024, .012), (.9, .03, .006), (1, .10, .002)]  # share of the length, half height and half width there
    m, verts, run, faces = 8, [], [], []
    turnby = Matrix.Rotation(-math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(tilt), 3, "X") @ Matrix.Rotation(math.radians(roll), 3, "Y")
    middle = at(x, y, z)
    spot = lambda f, side, up: middle + turnby @ Vector((side * long, (f - .5) * long, up * long))
    for f, tall, wide in half:
        for k in range(m):
            t = k * math.tau / m
            fork = 1 - .07 * (f == 1) * (1 - abs(math.cos(t)))                                       # notch in the tail
            verts.append(spot(f * fork, wide * math.sin(t), tall * math.cos(t)))
            run.append((f, (1 - math.cos(t)) / 2, 0))
    for i in range(len(half) - 1):
        faces += [(i * m + k, i * m + (k + 1) % m, i * m + m + (k + 1) % m, i * m + m + k) for k in range(m)]
    faces += [tuple(range(m)), tuple(range(len(verts) - m, len(verts)))]
    thing = mesh("fish", verts, faces, fishskin(), True)
    thing.data.attributes.new("run", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", [q for v in run for q in v])
    for s in (-1, 1):
        c = spot(.085, s * .021, .012)
        rod(eye, (-c.x, c.z, -c.y), tuple(Vector((-c.x, c.z, -c.y)) + Vector((lambda q: (-q.x, q.z, -q.y))(turnby @ Vector((s * .003, 0, 0))))), .0042, n=6)


def icebed(x, y, z, w, d, seed, rough=.03, n=9):
    """Crushed ice that fills a box. x, y, z: middle of its surface. w, d: size east and north."""
    ice, rng = plain(0xdce8ea, .32, 24, .01, .3), random.Random(seed)
    pts = []
    for a in range(n):
        for b in range(n):
            edge = min(a, b, n - 1 - a, n - 1 - b)
            pts.append(at(x + (a / (n - 1) - .5) * w, y + (rng.uniform(-rough, rough) if edge else -.03), z + (b / (n - 1) - .5) * d))
    mesh("ice", pts, [(a * n + b, a * n + b + 1, a * n + n + b + 1, a * n + n + b) for a in range(n - 1) for b in range(n - 1)], ice, out=(0, 1, 0))
    for _ in range(n * 3):                                   # loose lumps
        r = rng.uniform(.012, .026)
        box(ice, x + rng.uniform(-.45, .45) * w, y + r * .6, z + rng.uniform(-.45, .45) * d, r * 1.6, r, r * 1.3, 0, (rng.uniform(0, 90), "xyz"[_ % 3]))


def QuayFairlead():
    """Roller that Mac hauls his line over. Origin: deck under the roller, which lies along x with its top at .505."""
    coat, iron, zinc = steel(0x2f5f63, .5, .8), steel(None, .8, .9), steel(None, .35, .35, True, name="roller")
    box(iron, 0, .011, 0, .46, .022, .3, .005)
    for i in (-1, 1):
        for k in (-1, 1):
            turned(iron, (i * .185, .022, k * .11), [(.026, 0), (.026, .005), (.018, .006), (.018, .022), (.011, .024)], 6, "y", False)
    box(coat, 0, .2, 0, .13, .36, .11, .012)                 # pedestal
    for s in (-1, 1):
        mesh("web", [at(s * .06, .022, -.012), at(s * .19, .022, -.012), at(s * .06, .26, -.012), at(s * .06, .022, .012), at(s * .19, .022, .012), at(s * .06, .26, .012)],
             [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], coat)
        outline = [(-.075, .37), (.075, .37), (.085, .47), (.06, .59), (0, .625), (-.06, .59), (-.085, .47)]  # cheek plate: z and y
        n = len(outline)
        plate = mesh("cheek", [at(x, y, z) for x in (s * .158, s * .182) for z, y in outline],
                     [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], coat)
        plate.modifiers.new("edge", "BEVEL").width = .004
        turned(iron, (s * .182, .45, 0), [(.034, 0), (.034, s * .008), (.022, s * .009), (.022, s * .024), (.014, s * .027)], 6, "x", False)
    box(coat, 0, .375, 0, .364, .024, .15, .005)             # yoke under the roller
    turned(zinc, (-.154, .45, 0), [(.03, 0), (.071, .001), (.074, .012), (.062, .04), (.055, .1), (.055, .208), (.062, .268), (.074, .296), (.071, .307), (.03, .308)], 22, "x")


def QuayBoxFull():
    """The iced box of herring that Sol weighs. Same box as QuayCrates. Origin: under its middle."""
    crate(0, 0, 0, 0, 0x2b7dac)
    icebed(0, .268, 0, .5, .69, 4, .016)
    rng = random.Random(8)
    for i in range(14):                                      # laid in two rows, noses out
        row = i % 2
        fish(-.2 + (i // 2) * .066 + rng.uniform(-.012, .012), .292 + rng.uniform(0, .016), (.155 if row else -.155) + rng.uniform(-.02, .02),
             (180 if row else 0) + rng.uniform(-16, 16), rng.uniform(-5, 5), rng.choice((78, 102)))
    for i in range(4):
        fish(-.13 + i * .09, .322, rng.uniform(-.08, .08), rng.uniform(20, 160), rng.uniform(-4, 4), 90)


def tub(code, lid=None):
    """Insulated fish tub, 1.44 x .8 x 1.15 with two fork channels, stacked every .86 m. code: colour. lid: its colour, or None when open."""
    skin, dark, iron = plain(code, .52, 18, .0012, .5), plain(0x1f2629, .7, 30, .0006, .5), steel(None, .7, .9)
    for x in (-.58, 0, .58):                                 # feet, with room for the forks between them
        soft(skin, x, .055, 0, .24, .11, 1.06, .02)
    if lid is None:
        soft(skin, 0, .15, 0, 1.36, .1, 1.07, .03)
        for s in (-1, 1):
            soft(skin, s * .655, .42, 0, .075, .56, 1.09, .03)
            soft(skin, 0, .42, s * .51, 1.36, .56, .075, .03)
    else:
        soft(skin, 0, .4, 0, 1.38, .6, 1.09, .045)
    for s in (-1, 1):
        for x in (-.46, -.155, .155, .46):                   # upright ribs
            soft(skin, x, .37, s * .552, .07, .44, .03, .012)
        for z in (-.36, 0, .36):
            soft(skin, s * .697, .37, z, .03, .44, .07, .012)
        soft(skin, s * .69, .685, 0, .1, .075, 1.17, .025)   # rim
        soft(skin, 0, .685, s * .55, 1.46, .075, .1, .025)
        tube(cord(0x3b6f86, .035), [(s * .71, .6, -.17), (s * .745, .5, -.13), (s * .752, .47, 0), (s * .745, .5, .13), (s * .71, .6, .17)], .012, 6)      # rope handle
        for z in (-.17, .17):
            turned(iron, (s * .702, .6, z), [(.028, 0), (.028, s * .006), (.014, s * .007)], 10, "x")
    turned(dark, (.68, .19, .4), [(.04, 0), (.04, .02), (.026, .021), (.026, .04), (0, .041)], 12, "x")      # drain plug
    box(plain(0xe6e2d3, .6, 30, .0003, .4), .714, .3, -.18, .004, .12, .2, 0)                                # blank label card
    if lid is not None:
        top = plain(lid, .5, 18, .0012, .5)
        soft(top, 0, .75, 0, 1.48, .07, 1.19, .025)
        for x in (-.46, 0, .46):                             # raised panels that lock the tub above
            soft(top, x, .795, 0, .36, .05, .98, .02)
        for s in (-1, 1):
            for x in (-.42, .42):
                box(dark, x, .7, s * .612, .05, .16, .014, .004)


def FishTub():
    """White lidded tub. Origin: ground under its middle."""
    tub(0xd5d2c4, 0xbfc1b8)


def FishTubBlue():
    """Blue lidded tub. Origin: ground under its middle."""
    tub(0x2d6a94, 0x8fa3a8)


def FishTubOpen():
    """White tub without its lid, full of iced herring, for the sorter. Origin: ground under its middle."""
    tub(0xd5d2c4)
    icebed(0, .615, 0, 1.26, .97, 12, .014, 13)
    rng = random.Random(21)
    for i in range(54):                                      # a loose layer on the ice and a second one on top of it in the middle
        high = i >= 38
        fish(rng.uniform(-.5, .5) * (.6 if high else 1), (.652 if high else .632) + rng.uniform(0, .006), rng.uniform(-.38, .38) * (.6 if high else 1),
             rng.uniform(0, 360), rng.uniform(-3, 3), rng.choice((80, 90, 100)), rng.uniform(.24, .3))


def FishTubSling():
    """Blue tub hanging in four web slings from a ring and hook. Origin: ground under its middle. The hook's eye is at 2.29."""
    tub(0x2d6a94, 0x8fa3a8)
    web, iron, coat = plain(0xd8912c, .8, 90, .0008, .4), steel(None, .7, .9), steel(0xd98f2b, .5, .8, name="crane")
    for i in (-1, 1):
        for k in (-1, 1):                                    # from under the tub, up its side and on to the ring
            path = [(i * .3, .10, 0), (i * .3, .10, k * .56), (i * .3, .14, k * .605), (i * .3, .76, k * .625), (i * .28, .86, k * .575), (0, 1.93, k * .03)]
            for a, b in zip(path, path[1:]):
                a, b = Vector(a), Vector(b)
                way = (b - a).normalized()
                flat = Vector((1, 0, 0)) - way * way.x       # the webbing's width runs along the tub
                flat.normalize()
                thick = way.cross(flat) * .004
                c = [p + flat * q * .03 + thick * t for p in (a - way * .003, b + way * .003) for q, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                mesh("web", [at(*p) for p in c], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], web)
    ring(iron, (0, 1.985, 0), .062, .013, "x", 16, 7)
    tube(iron, [(0, 2.12, 0), (0, 2.06, .012), (0, 2.02, .045), (0, 1.965, .05), (0, 1.93, .01), (0, 1.94, -.035), (0, 1.985, -.05)], .016, 8)
    turned(coat, (0, 2.09, 0), [(.02, 0), (.075, .02), (.1, .07), (.1, .12), (.07, .17), (.025, .2), (.02, .21)], 18)
    ring(iron, (0, 2.305, 0), .02, .007, "z", 10, 5)


def DunnageBed():
    """Two bearers and boards the lifted tub is set down on. 1.68 x .14 x 1.48. Origin: ground under its middle."""
    beam_, slat = wood("z", light=0xa58b6b, dark=0x5b4736), wood("x", light=0xb49a78, dark=0x6a5540)
    for x in (-.7, 0, .7):
        box(beam_, x, .05, 0, .12, .1, 1.46, .008)
    for k in range(7):
        box(slat, 0, .12, -.66 + k * .22, 1.68, .034, .17, .005)


def PalletPile():
    """Eight pallets, a little crooked. 2.1 x 1.52 x 1.6. Origin: ground under the middle."""
    rng = random.Random(14)
    slat, block = wood("z", light=0xb49a78, dark=0x6a5540), wood("x", light=0xa58b6b, dark=0x5b4736)
    for i in range(8):
        turn, dx, dz = rng.uniform(-2.2, 2.2), rng.uniform(-.03, .03), rng.uniform(-.03, .03)
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        def put_(m, x, y, z, w, h, d):
            box(m, x * c + z * s + dx, y + i * .19, z * c - x * s + dz, w, h, d, .005, (turn, "y"))
        for z in (-.7, 0, .7):
            put_(block, 0, .09, z, 2.06, .12, .11)
        for x in (-.93, 0, .93):
            put_(slat, x, .015, 0, .14, .03, 1.52)
        for k in range(9):
            if (i, k) != (7, 6):                             # one board of the top pallet is missing
                put_(slat, -.96 + k * .24, .165, 0, .15, .028, 1.56)


def HoseCoil():
    """Blue wash-down hose coiled on the ground with its brass nozzle. 1.8 m across. Origin: ground under its middle."""
    rubber, rng = plain(0x2c5d86, .42, 30, .0004, .5), random.Random(9)
    points = []                                              # one hose, wound outward and up in four layers
    for i in range(34 * 9):
        t, lap = i * math.tau / 34, i // 34
        r = .84 - .062 * (lap % 3) + rng.uniform(-.006, .006) - .02 * (lap // 3)
        points.append((r * math.cos(t), .03 + .052 * (lap // 3) + .006 * math.sin(3 * t + lap), r * math.sin(t)))
    points += [(.86, .12, .16), (.95, .05, .34), (1.02, .03, .55), (.98, .03, .78)]
    tube(rubber, points, .028, 7)
    tail = steel(0xb08a3c, .3, .3, name="brass")
    turned(tail, (.98, .034, .78), [(.02, 0), (.034, .01), (.034, .06), (.022, .075), (.018, .2), (.026, .24), (.026, .27), (.012, .272)], 14, "z")


def shackle(material, points, r=.011):
    """Bent bar through Unity points, for links and hooks."""
    tube(material, points, r, 6)


def ScallopDredge():
    """The Blue Heron's scallop dredge as it lies on the stern deck, 1.7 wide, .9 high and 1.9 long. Origin: deck under its middle, mouth to +z.
    TrawlView lowers the part Load as the catch runs out. The frame rests on two shoes; the bag of steel rings lies behind it."""
    worn, red = steel(None, .95, .9, rough=.38), steel(0x9c3b23, .75, .9)
    front = .28                                              # the plane of the mouth
    for s in (-1, 1):
        box(worn, s * .8, .035, front + .02, .1, .07, .5, .012)                  # shoe that slides on the ground
        box(worn, s * .8, .05, front + .3, .1, .045, .16, .01, (-24, "x"))       # its upturned toe
        box(red, s * .8, .24, front, .035, .4, .3, .006)
        rod(red, (s * .78, .3, front + .1), (s * .05, .34, .9), .034, n=10)      # the bail, which the wire pulls
        rod(red, (s * .4, .43, front - .02), (s * .035, .35, .84), .022, n=8)
        for k in (-.1, .1):
            bolt(worn, s * .82, .3, front + k, .02, "x" if s > 0 else "x")
    box(worn, 0, .055, front - .06, 1.6, .035, .09, .006, (12, "x"))             # cutting bar
    box(red, 0, .43, front + .02, 1.66, .035, .26, .006, (-28, "x"))             # plate that presses it down
    rod(red, (-.8, .42, front - .1), (.8, .42, front - .1), .03, n=10)
    for x in (-.5, 0, .5):
        box(red, x, .25, front - .1, .03, .36, .03, .004)
    turned(worn, (0, .345, .86), [(.03, -.05), (.055, -.045), (.055, .045), (.03, .05)], 14, "y")   # swivel
    ring(worn, (0, .345, .925), .042, .014, "x", 16, 6)

    def skin(u, v):                                          # the bag. u: -1 to 1 across, v: 0 at the mouth to 1 at the tail
        x = u * (.78 - .08 * v)
        z = front - .14 - v * .98
        full = math.sin(min(1, .25 + v * 1.05) * math.pi * .5) * (1 - .55 * max(0, v - .75) / .25)
        return x, .1 + (.3 + .34 * full) * (1 - abs(u) ** 3) , z
    chain, rng = steel(None, .55, .55, rough=.3, name="ring steel"), random.Random(4)
    for row in range(11):                                    # rings on the top and the flanks
        for col in range(15):
            u, v = -1 + (col + .5) / 7.5, (row + .5) / 11
            p, q = Vector(skin(u, v)), Vector(skin(min(1, u + .05), v))
            back = Vector(skin(u, min(1, v + .04)))
            way = (q - p).cross(back - p).normalized()       # stands off the bag
            a = way.orthogonal().normalized()
            b = way.cross(a)
            loop = [tuple(p + (a * math.cos(i * math.tau / 10) + b * math.sin(i * math.tau / 10)) * .049 + way * rng.uniform(-.006, .008)) for i in range(10)]
            tube(chain, loop, .0065, 4, True)
    for row in range(10):                                    # links between them
        for col in range(15):
            p, q = skin(-1 + (col + .5) / 7.5, (row + .86) / 11), skin(-1 + (col + .5) / 7.5, (row + 1.14) / 11)
            rod(chain, (p[0], p[1] + .012, p[2]), (q[0], q[1] + .012, q[2]), .009, n=5)
    for row in range(9):                                     # the belly, flat rings that show while it hangs. Links reach the next ring aft
        for col in range(13):
            x, z = (col - 6) * .115, front - .2 - row * .11
            tube(chain, [(x + .05 * math.cos(i * math.tau / 8), .03 + rng.uniform(-.004, .004), z + .05 * math.sin(i * math.tau / 8)) for i in range(8)], .0065, 4, True)
            rod(chain, (x, .03, z - .04), (x, .03, z - .07), .009, n=4)
    rod(plain(0x8a6b43, .8, 60, .001, .4, "club"), (-.8, .2, -.87), (.8, .2, -.87), .045, n=12)      # club stick that keeps the tail open
    for x in (-.6, -.2, .2, .6):
        ring(worn, (x, .2, -.87), .06, .01, "x", 12, 5)
    for x in (-.45, .45):                                    # hooks for the lifting wire
        shackle(worn, [(x, .24, -.88), (x, .31, -.9), (x, .33, -.87), (x, .3, -.84)], .01)

    def load(x0, y0, z0):                                    # the rock it caught, seen between the rings. ScallopView adds a shell for each real scallop
        dice = random.Random(12)
        dull = rockface()
        for row in range(8):
            for col in range(9):
                u, v = -.86 + col * .215 + dice.uniform(-.05, .05), .06 + row * .118 + dice.uniform(-.03, .03)
                r = dice.uniform(.07, .12)
                p, q, back = Vector(skin(u, v)), Vector(skin(u + .02, v)), Vector(skin(u, v + .02))
                deep = p - (q - p).cross(back - p).normalized() * (r + .01)     # its middle, so far under the rings that it stays inside
                stone(dull, (x0 + deep.x, y0 + max(.05 + r * .72, deep.y), z0 + deep.z), r, dice.randrange(99))
        for k in range(22):                                  # and in the mouth
            stone(dull, (x0 + dice.uniform(-.66, .66), y0 + dice.uniform(.1, .24), z0 + dice.uniform(-.02, .12)), dice.uniform(.06, .1), dice.randrange(99))
        for k in range(42):                                  # on the belly, and up to the club stick
            r = dice.uniform(.09, .12)
            stone(dull, (x0 + (k % 7 - 3) * .2 + dice.uniform(-.03, .03), y0 + .05 + r * .72, z0 - .1 - k // 7 * .135), r, dice.randrange(99))
        box(dull, x0, y0 + .24, z0 - .38, 1, .24, .6, .05)   # fills the middle, so that nobody sees through it
    loose("Load", 3, load, home=True)


def rockface():
    """Wet stone from the bottom, with pink crust and weed on it."""
    if "rockface" in Paint.made:
        return Paint.made["rockface"]
    p = Paint("rockface")
    cloud, fine = p.noise(9, detail=8), p.noise(70, detail=5)
    colour = p.mix(hue(0x2f3436), hue(0x6d6f69), cloud.ramp(.3, .7))
    colour = p.mix(colour, hue(0x74575a), p.noise(14, detail=6).ramp(.56, .64))  # coralline crust
    colour = p.mix(colour, hue(0x3f4a26), p.noise(20, detail=4).ramp(.62, .7))
    colour = p.gain(colour, .75 + fine * .5)
    return p.done(colour, .34 + cloud * .25, fine * .5 + cloud * .5, .004)


def stone(material, centre, r, seed, squash=.72, n=2):
    """Rounded, uneven rock. centre: Unity point. r: radius, metres. seed: its shape. n: how fine the mesh is."""
    from mathutils import noise
    import bmesh
    work = bmesh.new()
    bmesh.ops.create_icosphere(work, subdivisions=n, radius=1)
    far = Vector((seed * 3.7, seed * 1.3, seed * 7.1))       # its own part of the pattern
    points = [at(*centre) + Vector((v.co.x * 1.15, v.co.y * .95, v.co.z * squash)) * r * (1 + .34 * noise.noise(v.co * 1.3 + far) + .1 * noise.noise(v.co * 4 + far))
              for v in work.verts]
    faces = [[v.index for v in f.verts] for f in work.faces]
    work.free()
    return mesh("stone", points, faces, material, True)


def DeckRock():
    """A rock that came up in the dredge, about 19 cm long. Origin: under its middle."""
    stone(rockface(), (0, .058, 0), .084, 5, n=4)


def ribs(dark, light, name, axis=0):
    """Scallop shell: rings of growth and fine ribs from the hinge at z -.06. dark, light: colours of its rings. axis: metres east of the origin where it is baked."""
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    x, z = p.x + axis, .06 - p.y                             # from the hinge. Blender's x and y are Unity's -x and -z
    far = (x * x + z * z).op("SQRT")
    turn = x.op("ARCTAN2", z)
    line = (turn * 62).op("SINE") * .5 + .5
    band = ((far + p.noise(18, own=False) * .012) * 420).op("SINE") * .5 + .5
    colour = p.mix(hue(dark), hue(light), band * .45 + p.noise(24, own=False).ramp(.3, .75) * .5)
    colour = p.gain(colour, .72 + line * .36)
    return p.done(colour, .42 + line * .15, line * .8 + band * .25, .0011)


def valve(material, x0, y0, up, bulge):
    """One half of a scallop, 13 cm across, hinge to -z. x0, y0: where its rim is. up: 1 for the upper half, -1 for the lower. bulge: its height, metres."""
    fan, rows = 40, 7                                        # points round the rim, and rings to the middle
    points, faces = [], []
    for side in (0, 1):                                      # outside and inside
        for j in range(rows):
            s = 1 - j / rows                                 # 1 on the rim
            for i in range(fan):
                t = i * math.tau / fan
                wave = 1 + .012 * math.cos(t * 20) * (s > .9)                    # scalloped rim
                x, z = .065 * s * wave * math.sin(t), .062 * s * wave * math.cos(t)
                points.append(at(x0 + x, y0 + up * (bulge * (1 - s * s) * (1 if side == 0 else .8) + (.0016 if side == 0 else 0)), z))
        points.append(at(x0, y0 + up * (bulge * (1 if side == 0 else .8) + (.0016 if side == 0 else 0)), 0))
    step = rows * fan + 1
    for side in (0, 1):
        for j in range(rows):
            for i in range(fan):
                a, b = side * step + j * fan + i, side * step + j * fan + (i + 1) % fan
                faces.append((a, b, b + fan, a + fan) if j < rows - 1 else (a, b, side * step + rows * fan))
    faces += [(i, (i + 1) % fan, step + (i + 1) % fan, step + i) for i in range(fan)]
    mesh("valve", points, faces, material, True)
    for s in (-1, 1):                                        # the two ears beside the hinge
        ear = [(x0 + s * .002, y0, -.066), (x0 + s * .034, y0, -.064), (x0 + s * .04, y0, -.044), (x0 + s * .012, y0, -.036)]
        top = [(a, b + up * .005, c) for a, b, c in ear]
        mesh("ear", [at(*q) for q in ear + top], [(0, 1, 2, 3), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], material)


def Scallop():
    """Sea scallop, 13 cm across, closed. Origin: under its middle, hinge to -z. ScallopView turns the part Top about the hinge, .022 up at -.062,
    and hides the part Meat when it has been scooped out."""
    white = plain(0xf1e6d2, .35, 40, .0003, .2, "inside")
    valve(ribs(0xb99f80, 0xefe3cf, "lower shell"), 0, .022, -1, .018)
    turned(white, (0, .0075, 0), [(.03, 0), (.048, .006), (.056, .0125), (0, .0095)], 28)         # pearly lining
    loose("Top", .5, lambda x, y, z: valve(ribs(0x6d2f22, 0xc0725a, "upper shell", .5), x, .022, 1, .024), home=True)

    def meat(x, y, z):
        soft_, frill = plain(0xf4e8d0, .22, 30, .0003, .1, "muscle"), plain(0xc98a58, .3, 160, .0012, .3, "frill")
        turned(soft_, (x, .014, .004), [(.019, 0), (.021, .004), (.02, .019), (.016, .0225), (0, .023)], 20)
        points = []
        for i in range(48):                                  # the frill along the rim
            t = i * math.tau / 48
            r = .045 + .004 * math.sin(t * 13)
            points.append((x + r * math.sin(t), .0205 + .002 * math.sin(t * 9), r * .95 * math.cos(t)))
        tube(frill, points, .0055, 6, True)
        points = [(x + .034 * math.sin(t / 10), .0205, .034 * math.cos(t / 10)) for t in range(-10, 14)]
        tube(plain(0xd9643a, .28, 30, .0004, .15, "roe"), points, .0068, 8)
    loose("Meat", 1, meat, home=True)


def RaveButton():
    """Wedge-shaped box with one big red button, 20 cm square. Origin: middle of its foot on the counter. It slopes toward +x, where the reader stands.
    The game pushes the part Cap down along the slope's normal, see NorthboundView.PressRave."""
    case, zinc, black = steel(0x3a4247, .5, .3, name="rave case"), steel(None, .3, .3, True), plain(0x15191b, .5, 30, .0003, .3)
    right, up, out = Vector((0, 0, 1)), Vector((-.928, .371, 0)), Vector((.371, .928, 0))    # of the sloping face, as the reader sees it
    middle = Vector((0, .07, 0))                             # of that face

    def upright(material, x, profile, n):                    # lathe work that stands on the face. x: where a loose part is baked. The rest as in turned
        turned(material, (0, 0, 0), profile, n).matrix_world = Matrix.Translation(at(*(middle + Vector((x, 0, 0))))) @ at(*out).to_track_quat("Z", "Y").to_matrix().to_4x4()
    slab(case, [(-.1, 0, -.1), (.1, 0, -.1), (.1, .03, -.1), (-.1, .11, -.1)], (0, 0, .2))
    corner = middle - right * .095 - up * .1 + out * .0015
    picture("rave.png", tuple(corner), tuple(right * .19), tuple(up * .2), rough=.45, thick=.002, back=black)
    for a in (-1, 1):
        for b in (-1, 1):                                    # a screw in each corner
            q = middle + right * (a * .0885) + up * (b * .0935)
            rod(zinc, tuple(q), tuple(q + out * .0035), .0042, .0036, 10)
    upright(black, 0, [(.036, 0), (.036, .004), (.0345, .006)], 32)                               # rubber seal, metal collar and the stem in it
    upright(zinc, 0, [(.0325, .003), (.0325, .011), (.0312, .013), (.0272, .013), (.0272, .007)], 32)
    upright(black, 0, [(.019, .005), (.019, .017)], 20)

    def mushroom(x, y, z):
        upright(plain(0xc41f16, .22, 10, .0002, .12, "rave red"), x,
                [(.02, .016), (.026, .0165), (.0315, .02), (.033, .025), (.0312, .03), (.0262, .0337), (.017, .0362), (.0068, .0372), (0, .0375)], 32)
    loose("Cap", .5, mushroom, home=True)


def FreeingPort():
    """Slot at the foot of the starboard bulwark where rock is pushed over the side, 2.9 m long and .4 high. Origin: deck under its middle, sea to +x."""
    frame, dark, yellow = steel(None, .35, .7, True), plain(0x07090a, .9, 20, .0002, .2, "night"), steel(0xd9a21b, .5, .6, name="port edge")
    box(dark, .012, .19, 0, .012, .3, 2.78, 0)
    for y in (.025, .36):
        box(yellow if y > .1 else frame, 0, y, 0, .04, .05, 2.9, .006)
    for z in (-1.43, -.48, .48, 1.43):
        box(frame, 0, .19, z, .036, .3, .04, .005)
    for z in (-.95, 0, .95):                                 # flaps that hang half open toward the sea
        box(frame, .03, .27, z, .012, .16, .82, .003, (24, "z"))
        for k in (-.28, .28):
            rod(frame, (-.012, .335, z + k - .05), (-.012, .335, z + k + .05), .013, n=8)
    for i in range(9):
        bolt(frame, -.021, .36, -1.36 + i * .34, .011, "x", .01)


def lampbody(x, y, w, d, coat, iron):
    """Housing of a flood lamp whose bright glass hangs under it. x: middle. y: its underside. w, d: size."""
    soft(coat, x, y + .12, 0, w, .15, d, .03)
    for k in range(int(w / .11)):                            # cooling fins
        box(iron, x - w / 2 + .07 + k * .11, y + .215, 0, .012, .05, d * .8, .003)
    for s in (-1, 1):                                        # rim round the glass
        box(coat, x, y + .025, s * (d / 2 - .012), w, .09, .024, .006)
        box(coat, x + s * (w / 2 - .012), y + .025, 0, .024, .09, d, .006)


def YardLight():
    """Tall lamp post on the pier. Origin: ground under it. BellPort draws its glowing glass, 1.72 x .56, at 5.76."""
    coat, iron, zinc = steel(0x2e3a40, .5, .8), steel(None, .8, .9), steel(None, .35, .6, True)
    box(iron, 0, .012, 0, .44, .024, .44, .006)
    for i in (-1, 1):
        for k in (-1, 1):
            turned(iron, (i * .17, .024, k * .17), [(.03, 0), (.03, .006), (.02, .007), (.02, .026), (.012, .03)], 6, "y", False)
            box(coat, i * .12, .1, k * .0, .12, .16, .012, .003) if k == 1 else box(coat, 0, .1, i * .12, .012, .16, .12, .003)
    turned(zinc, (0, .02, 0), [(.1, 0), (.1, 1.3), (.078, 1.42), (.06, 5.75), (0, 5.76)], 18)
    box(coat, .101, .95, 0, .02, .34, .13, .004)             # hatch for the wires
    turned(iron, (0, 5.6, 0), [(.075, 0), (.085, .02), (.085, .16), (.07, .18)], 16)
    lampbody(0, 5.73, 1.84, .66, coat, iron)


def WallLight():
    """Lamp on a pipe against a shed wall. Origin: ground under the pipe, wall to -x. BellPort draws its glowing glass, .32 x .45, .19 out at 5.85."""
    coat, iron, zinc = steel(0x2e3a40, .5, .8), steel(None, .8, .9), steel(None, .4, .7, True)
    turned(zinc, (0, .02, 0), [(.05, 0), (.05, 5.9), (0, 5.92)], 14)
    for y in (.45, 2.66, 4.87):                              # clamps to the wall
        box(iron, -.13, y, 0, .2, .05, .16, .005)
        turned(iron, (0, y - .03, 0), [(.052, 0), (.062, .002), (.062, .058), (.052, .06)], 14)
        for s in (-1, 1):
            bolt(iron, -.03, y, s * .058, .01)
    tube(zinc, [(0, 5.75, 0), (.02, 5.98, 0), (.09, 6.08, 0), (.19, 6.09, 0)], .03, 8)
    lampbody(.19, 5.83, .44, .55, coat, iron)
    box(coat, .06, 1.25, 0, .1, .26, .18, .01)               # switch box
    turned(plain(0xb23a2a, .4, 10), (.11, 1.28, 0), [(.028, 0), (.028, .014), (0, .018)], 12, "x")


def BellCrane():
    """Knuckle-boom crane on Bell Bank's pier. Origin: ground under its post. Its tip is 4 m east, 2 m south and 5.35 m up."""
    coat, dark, iron = steel(0xd6a033, .5, .8, name="crane"), steel(0x2c3436, .5, .7), steel(None, .75, .9)
    hose = plain(0x1d2022, .5, 30, .0004)
    foot, elbow, tip = (.18, 3.35, 0), (2.05, 6.75, 0), (4.472, 5.35, 0)     # hinges along the reach, which is +x until the last line
    flange(steel(0x4c5557, .6, .9), 0, .72, 12, .026, .05)
    gussets(coat, .05, .36, .64, .34, 8)
    turned(coat, (0, .05, 0), [(.36, 0), (.36, .9), (.40, .92), (.40, 1.0), (.33, 1.02), (.30, 3.0), (0, 3.01)], 28)
    turned(dark, (0, 1.0, 0), [(.43, 0), (.45, .02), (.45, .13), (.43, .15)], 32)                    # slewing ring
    for s in (-1, 1):                                        # cheeks of the post's head
        slab(coat, [(-.33, 2.7, s * .2), (.2, 2.7, s * .2), (.36, 3.25, s * .2), (.3, 3.5, s * .2), (.08, 3.5, s * .2), (-.33, 3.1, s * .2)], (0, 0, s * .03))
    beam(coat, [(foot, .26, .34), (mix(foot, elbow, .3), .27, .44), (mix(foot, elbow, .8), .25, .36), (elbow, .24, .28)])
    for s in (-1, 1):                                        # cheeks of the elbow, with the outer boom between them
        slab(coat, [(1.72, 6.0, s * .135), (1.98, 5.98, s * .135), (2.42, 6.62, s * .135), (2.3, 6.92, s * .135), (1.95, 6.98, s * .135), (1.75, 6.6, s * .135)], (0, 0, s * .024))
    beam(coat, [(elbow, .22, .3), (mix(elbow, tip, .25), .22, .32), (mix(elbow, tip, .66), .2, .24)])
    beam(dark, [(mix(elbow, tip, .63), .25, .29), (mix(elbow, tip, .67), .25, .29)])                 # collar the last piece slides in
    beam(coat, [(mix(elbow, tip, .5), .15, .18), (mix(elbow, tip, .985), .14, .16)])
    pin(foot[0], foot[1], .235, .06)
    pin(elbow[0], elbow[1], .165, .055)
    ram(dark, (.33, 2.0, 0), (1.32, 4.92, 0), .085, .58)     # lifts the inner boom
    ram(dark, (1.38, 6.05, 0), (2.62, 6.18, 0), .06, .56)    # folds the outer boom
    for s in (-1, 1):
        slab(coat, [(.27, 1.85, s * .1), (.42, 1.93, s * .1), (.42, 2.07, s * .1), (.27, 2.2, s * .1)], (0, 0, s * .025))
        slab(coat, [(1.18, 5.0, s * .1), (1.36, 4.82, s * .1), (1.5, 5.12, s * .1), (1.4, 5.4, s * .1)], (0, 0, s * .025))
        slab(coat, [(2.5, 6.4, s * .075), (2.54, 6.1, s * .075), (2.7, 6.1, s * .075), (2.85, 6.22, s * .075)], (0, 0, s * .02))
        slab(coat, [(1.28, 5.62, s * .1), (1.3, 5.98, s * .1), (1.42, 6.13, s * .1), (1.6, 5.92, s * .1)], (0, 0, s * .025))
        slab(coat, [(4.2, 5.62, s * .055), (4.55, 5.44, s * .055), (4.6, 5.3, s * .055), (4.5, 5.22, s * .055), (4.34, 5.28, s * .055), (4.15, 5.42, s * .055)], (0, 0, s * .02))
        tube(hose, [(-.2, 1.3, s * .09), (-.36, 1.9, s * .09), (-.36, 2.9, s * .09), (-.1, 3.6, s * .1), (.42, 4.2, s * .15), (1.0, 5.25, s * .15), (1.5, 6.3, s * .15), (1.85, 7.05, s * .1), (2.4, 6.85, s * .1), (3.2, 6.32, s * .1)], .016, 7)
    turned(dark, (4.372, 5.35, -.035), [(.03, 0), (.12, .001), (.12, .012), (.095, .02), (.095, .05), (.12, .058), (.12, .069), (.03, .07)], 22, "z")      # wheel of the wire
    tube(steel(None, .3, .4, True, name="wire"), [(1.0, 5.1, 0), (2.02, 7.02, 0), (3.2, 6.35, 0), (4.3, 5.5, 0), (4.44, 5.43, 0), (4.472, 5.35, 0), (4.472, 5.0, 0)], .008, 6)
    turned(dark, (.98, 4.95, -.13), [(.16, 0), (.16, .015), (.09, .02), (.09, .24), (.16, .245), (.16, .26)], 20, "z")                                 # winch drum
    box(coat, -.42, 1.55, 0, .34, .62, .62, .02)             # power pack
    for i in range(5):
        box(dark, -.595, 1.4 + i * .07, 0, .012, .03, .44, .003)
    box(dark, -.1, 1.72, .45, .26, .05, .16, .008)           # lever stand
    for i in range(4):
        rod(iron, (-.19 + i * .06, 1.74, .45), (-.19 + i * .06, 1.9, .47), .008, n=6)
        turned(plain(0xb23a2a if i == 2 else 0x1d2022, .4, 5), (-.19 + i * .06, 1.89, .47), [(.01, 0), (.021, .014), (.021, .03), (0, .042)], 10)
    swing(set(), math.degrees(math.atan2(-2, 4)))


def BellSteps():
    """Walkway along the ice conveyor with stairs down to the pier. Origin: ground under the walkway's middle; its floor is 2.8 up. 11 m long, stairs to +x."""
    zinc, coat, iron = steel(None, .35, .6, True), steel(0xd6a033, .55, .8, name="rail"), steel(None, .75, .9)
    frame, tread = steel(0x3b4a50, .5, .85), steel(None, .4, .7, True, .55, "grate")
    for s in (-1, 1):
        box(frame, 0, 2.7, s * .755, 11, .18, .06, .006)     # long bearers
        slab(frame, [(5.36, 2.79, s * .72), (5.56, 2.79, s * .72), (8.56, .16, s * .72), (8.56, 0, s * .72), (8.3, 0, s * .72), (5.36, 2.6, s * .72)], (0, 0, s * .05))
        for y in (3.42, 3.96):                               # hand rail and knee rail, bent down along the stairs
            tube(coat, [(-5.5, y, s * .73), (5.3, y, s * .73), (5.46, y - .02, s * .73), (5.6, y - .12, s * .73), (8.42, y - 2.6, s * .73), (8.5, y - 2.72, s * .73)] +
                 ([(8.5, .02, s * .73)] if y > 3.9 else []), .024, 8)
        for j in range(7):
            x = -5.45 + j * 1.8
            rod(coat, (x, 2.66, s * .73), (x, 3.96, s * .73), .022, n=8)
            box(iron, x, 2.7, s * .79, .1, .14, .012, .003)
        rod(coat, (7.0, 1.4, s * .73), (7.0, 2.66, s * .73), .022, n=8)
        box(coat, 0, 2.87, s * .735, 11, .12, .008, 0)       # toe board
    for j in range(12):
        box(frame, -5.2 + j * .945, 2.68, 0, .05, .1, 1.46, .004)
    for j in range(15):                                      # floor plates of open grating: bars both ways
        z = -.665 + j * .095
        box(tread, 0, 2.79, z, 11, .026, .014, 0)
    for j in range(84):
        box(tread, -5.44 + j * .131, 2.797, 0, .012, .012, 1.4, 0)
    for j in range(11):
        x, y = 5.62 + .27 * j, 2.575 - .238 * j
        for k in range(5):
            box(tread, x - .11 + k * .055, y, 0, .013, .026, 1.42, 0)
        box(iron, x + .125, y, 0, .02, .034, 1.42, .004)     # nosing
        for s in (-1, 1):
            box(iron, x, y - .008, s * .708, .26, .05, .012, 0)
    for x in (-3, 2, 5):                                     # legs
        for s in (-1, 1):
            box(frame, x, 1.32, s * .7, .1, 2.6, .1, .006)
            box(iron, x, .012, s * .7, .24, .024, .24, .004)
        for a, b in ((-1, 1), (1, -1)):
            rod(frame, (x, .4, a * .7), (x, 2.4, b * .7), .02, n=8)


def BellSpout():
    """Head of the ice conveyor, over the cart. Origin: ground under it. It covers a block 1.47 x 1.54 x 1.57 whose middle is 2.37 up."""
    sheet, frame, iron = steel(0x5f7f8c, .5, .95, name="spout"), steel(0x2f3b40, .5, .85), steel(None, .75, .9)
    rubber = plain(0x23262a, .75, 40, .0008, .6)
    for s in (-1, 1):
        box(sheet, 0, 2.37, s * .8, 1.5, 1.56, .012, 0)
        box(sheet, s * .75, 2.37, 0, .012, 1.56, 1.6, 0) if s > 0 else None
        for i in range(9):                                   # folds of the cladding
            rod(sheet, (-.68 + i * .17, 1.6, s * .806), (-.68 + i * .17, 3.14, s * .806), .018, n=6, caps=False)
            rod(sheet, (.756, 1.6, -.72 + i * .18), (.756, 3.14, -.72 + i * .18), .018, n=6, caps=False) if s > 0 else None
        for x in (-.75, .75):
            box(frame, x, 2.37, s * .8, .09, 1.6, .06, .006)
        for y in (1.6, 3.14):
            box(frame, 0, y, s * .81, 1.6, .09, .05, .006)
            box(frame, .765, y, 0, .05, .09, 1.66, .006) if s > 0 else None
    box(frame, .02, 3.21, 0, 1.72, .05, 1.8, .01)            # rain cover
    box(frame, .785, 2.45, 0, .03, .8, .86, .006)            # inspection door
    for y in (2.2, 2.7):
        turned(iron, (.80, y - .05, -.4), [(.018, 0), (.018, .1)], 8)
    tube(iron, [(.8, 2.35, .3), (.85, 2.36, .3), (.85, 2.54, .3), (.8, 2.55, .3)], .011, 6)
    for s in (-1, 1):                                        # rubber strips round the mouth, just clear of the ice cart
        for i in range(8):
            box(rubber, -.62 + i * .178, 1.5, s * .7, .165, .15, .008, 0, (s * (3 + i * 5 % 7), "x"))
            box(rubber, s * .66, 1.5, -.62 + i * .178, .008, .15, .165, 0, (s * (2 + i * 3 % 7), "z"))
    ice, rng = plain(0xd8e6ea, .3, 24, .006, .25), random.Random(6)
    for i in range(14):                                      # ice caught on the lower ledge
        r = rng.uniform(.02, .045)
        box(ice, rng.uniform(-.6, .6), 1.655, .835 * rng.choice((-1, 1)), r * 1.4, r, r, 0, (rng.uniform(0, 90), "y"))


BUDGET = {                                                   # texture width in the game, triangles allowed
    "QuayDeckA": (2048, 9000), "QuayDeckB": (2048, 9000), "QuayFace": (1024, 3000), "QuayPost": (1024, 3000),
    "QuayTyre": (1024, 9000), "QuayFender": (512, 2000), "QuayBollard": (1024, 5000),
    "QuayWallSouth": (2048, 14000), "QuayWallNorth": (2048, 14000), "QuayWallCold": (1024, 6000), "QuayDoor": (1024, 9000),
    "QuayShutter": (1024, 3000), "QuayGableSouth": (2048, 14000), "QuayGableNorth": (2048, 14000), "QuayGableCold": (2048, 9000),
    "QuayRoof": (1024, 5000), "QuaySide": (1024, 9000), "QuayNameBoard": (2048, 12000),
    "QuaySignBuyer": (1024, 4000), "QuaySignOutfit": (1024, 4000), "QuaySignGear": (1024, 4000), "QuaySignBoats": (1024, 4000),
    "QuayLamp": (512, 5000), "QuayCrane": (2048, 12000), "QuayScale": (1024, 9000), "QuayIceChute": (1024, 5000),
    "QuayApron": (1024, 3000), "QuayCrates": (1024, 6000), "QuayCratesFull": (1024, 14000), "QuayTrap": (1024, 2500), "QuayHook": (512, 2000),
    "QuayWallRope": (1024, 9000), "QuayBuoyRow": (1024, 9000), "QuayRopeCoil": (1024, 9000),
    "QuayHose": (512, 9000), "QuayBuyerCounter": (1024, 7000), "QuayOutfitCounter": (1024, 9000), "QuayCoats": (1024, 9000),
    "QuayGearStand": (1024, 9000), "QuayBoatBoard": (1024, 6000), "QuayLadder": (512, 5000), "QuayGangway": (1024, 3000),
    "QuayPile": (512, 1000),
    "BerthMarkerRed": (1024, 4000), "BerthMarkerGreen": (1024, 4000), "MossBoat": (2048, 16000), "MossSling": (1024, 9000),
    "HeronLine": (2048, 30000), "HeronCanopy": (2048, 6000), "HeronControls": (1024, 7000), "HeronPackTable": (2048, 14000), "HeronLiftCase": (1024, 4000),
    "HeronMark": (256, 1000), "HeronFenderOrange": (512, 2500), "HeronFenderYellow": (512, 2500),
    "NetFloat": (256, 400), "NetFloatYellow": (256, 400),
    "PotTable": (2048, 12000), "PotTableBed": (2048, 7000), "PotStop": (256, 700), "PotRam": (512, 1600),
    "PotMarker": (512, 3000), "PotBuoy": (512, 3500), "HookBlock": (512, 4000), "SignalLamp": (256, 1500),
    "CrabBasket": (512, 5000), "WellLatch": (256, 1000), "ReturnHandle": (256, 1000),
    "CircBox": (1024, 4500), "CraneStand": (1024, 5000), "HaulerBrake": (1024, 5000), "IntakePanel": (1024, 5000), "SortButtons": (512, 2000),
    "BreakerSet": (512, 2000), "ReturnPipe": (256, 1500), "HelmThrottle": (512, 2000), "HelmClutch": (512, 2000), "HelmDash": (2048, 14000),
    "HelmWheel": (1024, 12000), "HelmOverhead": (2048, 24000), "RaveButton": (1024, 3000),
    "ShipCrane": (2048, 26000), "ShipHauler": (2048, 20000), "ShipLanding": (1024, 12000), "ShipRack": (2048, 16000),
    "ShipDinette": (2048, 24000), "ShipGalley": (2048, 24000), "ShipChair": (1024, 14000), "ShipSettee": (1024, 9000), "ShipChartTable": (2048, 14000), "ShipEngineEnd": (2048, 24000),
    "BridgeLining": (2048, 16000), "BridgeFloor": (2048, 2000), "BridgeConsole": (2048, 24000), "BridgeOutfit": (2048, 24000), "BridgeGlow": (2048, 1200), "BridgeGauges": (2048, 9000), "EngineBoard": (2048, 9000), "BilgeLines": (512, 3000),
    "RowBar": (2048, 14000), "RowBarRoom": (2048, 20000), "RowBarCounter": (2048, 40000), "RowStool": (512, 3000), "RowTable": (1024, 5000),
    "RowCasino": (2048, 12000), "RowCasinoRoom": (2048, 30000), "RowSlot": (1024, 5000), "RowRoulette": (1024, 9000), "RowCage": (1024, 9000),
    "RowFence": (512, 800), "RowPost": (512, 3000), "RowGate": (1024, 1000),
    "RowNeonBar": (1024, 16000), "RowNeonCasino": (1024, 16000), "RowNeonPearl": (1024, 16000),
    "LooseGear": (1024, 5000), "ShipPotLine": (1024, 8000), "ShipPorthole": (512, 5000),
    "MinnowMast": (2048, 30000), "MinnowWindlass": (1024, 14000), "MinnowRing": (512, 4500),
    "Lighthouse": (2048, 16000), "LightStore": (1024, 3000),
    **{f"House{size}{coat}": (1024, 6000) for size in ("Low", "Tall") for coat in ("Red", "Cedar", "Slate", "Pale")},
    "IceNetPost": (512, 3500), "IceNetBayA": (1024, 14000), "IceNetBayB": (1024, 14000), "IceNetHeapA": (1024, 14000), "IceNetHeapB": (1024, 15000),
    "IceBoxes": (1024, 6000), "IceBoxesOrange": (1024, 7500), "IceBoxesLow": (1024, 5000), "IcePots": (1024, 14000),
    "IceDrumRed": (512, 2500), "IceDrumBlue": (512, 2500), "IceDrumRack": (1024, 6500), "IceFuelTank": (1024, 12000), "IceFuelPump": (512, 3500),
    "IceSkiffOver": (1024, 9000), "IceSkiffTarred": (1024, 9000), "IceSkiffCradle": (1024, 10000), "IceSledge": (1024, 9000), "IceHandcart": (1024, 8000),
    "IceTimber": (1024, 12000), "IceDerrick": (1024, 12000),
    "QuayFairlead": (512, 3000), "QuayBoxFull": (1024, 9000), "FishTub": (1024, 6000), "FishTubBlue": (1024, 6000), "FishTubOpen": (2048, 16000),
    "FishTubSling": (1024, 8000), "DunnageBed": (512, 1500), "PalletPile": (1024, 7000), "HoseCoil": (512, 7000), "YardLight": (512, 4000), "WallLight": (512, 3500), "BellCrane": (2048, 14000), "BellSteps": (1024, 9000), "BellSpout": (1024, 5000),
    "ScallopDredge": (2048, 45000), "DeckRock": (512, 6000), "Scallop": (1024, 9000), "FreeingPort": (1024, 4000)}
