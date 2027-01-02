# ---------------------------------------------------------------- Lantern Row. build.py reads this file with kit.py and models.py.
# The bar, the casino and what stands in them and on their pier. The solid sizes are LanternRow.Solids in Assets/Minnow/Core/LanternRow.cs.
# Origin of a house: the boards under its middle, street to +x. Both are 8.4 deep, and 3.1 to the ceiling.

HALF, CEIL = 4.2, 3.1                                        # half a house's depth, and the height of its ceiling


def upright(material, a, b, low, high, out):
    """A flat sheet of wall. a, b: (x, z) of its two ends. low, high: its heights. out: the (x, z) way it is seen from."""
    mesh("wall", [at(a[0], low, a[1]), at(b[0], low, b[1]), at(b[0], high, b[1]), at(a[0], high, a[1])], [(0, 1, 2, 3)], material, out=(out[0], 0, out[1]))


def level(material, x0, x1, z0, z1, y, up):
    """A flat floor or ceiling between those edges at height y. up: 1 when it is seen from above, -1 from below."""
    mesh("flat", [at(x0, y, z0), at(x1, y, z0), at(x1, y, z1), at(x0, y, z1)], [(0, 1, 2, 3)], material, out=(0, up, 0))


def houseshell(wall, trim, half, door, high):
    """Outside of a house's walls with an open doorway to the street. half: half its width. door: half the doorway's width. high: of the walls."""
    upright(wall, (-HALF, -half), (-HALF, half), 0, high, (-1, 0))
    for s in (-1, 1):
        upright(wall, (-HALF, s * half), (HALF, s * half), 0, high, (0, s))
        upright(wall, (HALF, s * door), (HALF, s * half), 0, high, (1, 0))
        box(trim, HALF - .09, 1.15, s * (door + .04), .3, 2.3, .1, .01)                   # doorway's sides, through the wall's .2
        box(trim, HALF + .03, 1.17, s * (door + .15), .08, 2.34, .16, .008)
        for x in (-HALF, HALF):
            box(trim, x + (.01 if x > 0 else -.01), high / 2, s * (half - .07), .07, high, .18, .006)
            box(trim, x - .07 * (1 if x > 0 else -1), high / 2, s * (half + .01), .18, high, .07, .006)
    upright(wall, (HALF, -door), (HALF, door), 2.3, high, (1, 0))
    box(trim, HALF - .09, 2.35, 0, .3, .1, 2 * door + .16, .01)
    box(trim, HALF + .035, 2.42, 0, .1, .2, 2 * door + .5, .008)


def inside(wall, ceiling, half, door, low):
    """Inside of the same walls above height low, and the ceiling."""
    x, z = HALF - .2, half - .2                              # faces of the walls
    upright(wall, (-x, -z), (-x, z), low, CEIL, (1, 0))
    for s in (-1, 1):
        upright(wall, (-x, s * z), (x, s * z), low, CEIL, (0, -s))
        upright(wall, (x, s * door), (x, s * z), low, CEIL, (-1, 0))
    upright(wall, (x, -door), (x, door), 2.3, CEIL, (-1, 0))
    level(ceiling, -x, x, -z, z, CEIL, -1)


def RowBar():
    """The Soggy Gull from outside: 8 m wide, green boards, a shingled gable to the street."""
    wall, trim = laps("bar wall", 0x2f5f50, .17, .3), plain(0xe8dcc0, .75, 20, .001, .4, "bar trim")
    houseshell(wall, trim, 4, .9, CEIL + .1)
    low, rise = CEIL + .1, 1.5                               # eaves, and the ridge above them
    for s in (-1, 1):
        mesh("gable", [at(s * HALF, low, -4), at(s * HALF, low, 4), at(s * HALF, low + rise, 0)], [(0, 1, 2)], wall, out=(s, 0, 0))
    top, slope = laps("bar roof", 0x454c4f, .13, .15, 3, .01, 0x6d6a60), math.degrees(math.atan2(rise, 4))
    long_ = math.hypot(4, rise) + .3                         # of a roof side, with its eaves
    for s in (-1, 1):
        out = (long_ / 2 - .02) * math.cos(math.radians(slope))
        y = low + rise + .08 - (long_ / 2) * math.sin(math.radians(slope))
        box(top, .12, y, s * out, 8.9, .1, long_, 0, (s * slope, "x"))
        for x in (-4.33, 4.57):
            box(trim, x, y - .1, s * out, .06, .24, long_, .006, (s * slope, "x"))
    box(top, .12, low + rise + .12, 0, 8.92, .06, .3, 0)
    for s in (-1, 1):
        sash(HALF, 1.62, s * 2.45, 1.5, 1.25, .12)
        box(wood("x", light=0x8d7354, dark=0x4a3a2b), HALF + .18, .86, s * 2.45, .36, .05, 1.9)                     # shelf of flower pots gone to weed
        for k in (-.6, 0, .6):
            turned(plain(0xa8603f, .8, 20), (HALF + .18, .885, s * 2.45 + k), [(.06, 0), (.085, .13), (.075, .13), (0, .1)], 12)
            for i in range(5):
                a = i * 1.3 + k * 4
                rod(plain(0x55763c, .8, 30), (HALF + .18, 1.0, s * 2.45 + k), (HALF + .18 + .07 * math.cos(a), 1.16 + .03 * (i % 3), s * 2.45 + k + .08 * math.sin(a)), .008, .002, 4)
        for x in (-2.2, 1.4):
            sash(x, 1.7, s * 4, 1, 1.1, .1, s * 90)
    iron = steel(None, .7, .9)
    for s in (-1, 1):                                        # a lamp on each side of the door
        tube(iron, [(HALF, 2.1, s * 1.32), (HALF + .16, 2.16, s * 1.32), (HALF + .2, 2.05, s * 1.32)], .014, 6)
        turned(steel(0xb08a3c, .4, .4, name="lamp brass"), (HALF + .2, 1.78, s * 1.32), [(.05, 0), (.075, .03), (.07, .05), (.075, .2), (.09, .22), (.03, .29), (0, .3)], 12)
        turned(plain(0xf6e3b8, .15, 5, .0001, .1), (HALF + .2, 1.835, s * 1.32), [(.0715, 0), (.0745, .14)], 12)
    box(steel(0x6b6f70, .4, .7, name="flue"), -2.6, low + 1.5, 1.6, .3, 1.4, .3, .01)
    box(steel(0x6b6f70, .4, .7, name="flue"), -2.6, low + 2.25, 1.6, .42, .05, .42, .01)
    box(wood("z", **DECK), HALF + .17, .02, 0, .34, .04, 1.9)                                                       # worn doorstep


def framed(x, y, z, wide, high, picture_code, turn):
    """A framed picture on a wall, a few blocks of colour. x, y, z: its middle, on the wall. turn: 0 faces +x, 90 +z, -90 -z."""
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))

    def bar(m, out, up, along, thick, h, w):
        box(m, x + c * out - s * along, y + up, z + s * out + c * along, thick if c else w, h, w if c else thick, .004)
    frame = teak("y")
    bar(frame, .015, 0, 0, .03, high + .1, wide + .1)
    bar(plain(0xd8cfb4, .8, 30), .034, 0, 0, .01, high, wide)
    sea, hull = picture_code                                 # colours of the water and of the thing on it
    bar(plain(sea, .7, 30), .041, -high * .27, 0, .006, high * .4, wide * .94)
    bar(plain(hull, .7, 30), .047, -high * .06, wide * .05, .006, high * .14, wide * .46)
    bar(plain(hull, .7, 30), .047, high * .14, wide * .12, .006, high * .3, wide * .04)


def RowBarRoom():
    """Inside of the Soggy Gull: worn floor, panelled walls, beams, pictures, a dart board and things that came up in nets."""
    plaster, beam = plain(0xcdbb90, .9, 30, .0012, .45, "smoked plaster"), wood("x", light=0x6d5238, dark=0x33261a)
    inside(plaster, plaster, 4, .9, 1.1)
    boards_ = wood("x", light=0x9c7a52, dark=0x49331f, rough=.62)
    for i in range(38):                                      # floor
        box(boards_, 0, .012, -3.75 + i * 7.5 / 37, 8.2, .024, .199, .003)
    x, z = HALF - .2, 3.8
    for i in range(44):                                      # panelling
        q = -3.72 + i * 7.44 / 43
        box(teak("y"), -x + .012, .55, q, .024, 1.1, .168, .004)
        if abs(q) > 1.02:
            box(teak("y"), x - .012, .55, q, .024, 1.1, .168, .004)
    for s in (-1, 1):
        for i in range(46):
            box(teak("y"), -3.91 + i * 7.82 / 45, .55, s * (z - .012), .168, 1.1, .024, .004)
        box(teak("x"), 0, 1.12, s * (z - .03), 7.98, .05, .07, .008)
        box(teak("z"), x - .03, 1.12, s * 2.4, .07, .05, 2.75, .008)
    box(teak("z"), -x + .03, 1.12, 0, .07, .05, 7.6, .008)
    for q in (-2.6, 0, 2.6):
        box(beam, 0, 2.99, q, 7.98, .2, .2, .012)
    for s in (-1, 1):
        sash(x, 1.62, s * 2.45, 1.5, 1.25, .05, 180)
        sash(1.4, 1.7, s * z, 1, 1.1, .05, -s * 90)
    framed(-.3, 1.85, z, .8, .55, (0x3c6f83, 0xa8452f), -90)
    framed(.25, 1.7, -z, .7, .5, (0x54727a, 0x2c3a40), 90)
    framed(-.75, 2.0, -z, .5, .65, (0x2f5d4c, 0xd8a033), 90)
    cork, wire = plain(0x23211d, .9, 60, .001, .3, "dart cork"), steel(0xb9a25e, .3, .3, name="dart wire")
    for i in range(20):                                      # dart board on the south wall, by the window
        a, b = i * math.tau / 20, (i + 1) * math.tau / 20
        for r0, r1, pair in ((.03, .12, (0xd8cba4, 0x23211d)), (.12, .135, (0x2f7a4c, 0xa8352b)), (.135, .2, (0xd8cba4, 0x23211d)), (.2, .215, (0x2f7a4c, 0xa8352b))):
            ring_ = [(r0, a), (r1, a), (r1, b), (r0, b)]
            mesh("dart", [at(2.9 + r * math.sin(t), 1.73 + r * math.cos(t), -z + .0415) for r, t in ring_], [(0, 1, 2, 3)], plain(pair[i % 2], .9, 60, .0006, .2), out=(0, 0, 1))
    turned(cork, (2.9, 1.73, -z), [(.27, 0), (.27, .035), (.255, .04), (0, .04)], 32, "z")
    turned(plain(0xa8352b, .9, 60), (2.9, 1.73, -z + .04), [(.03, 0), (.03, .003), (0, .003)], 14, "z")
    ring(wire, (2.9, 1.73, -z + .043), .216, .002, "z", 28, 4)
    for dx, dy in ((.05, .08), (-.09, .02), (.31, .12)):     # three darts, one of them in the wall
        rod(steel(None, .3, .3, True), (2.9 + dx, 1.73 + dy, -z + .03), (2.9 + dx, 1.74 + dy, -z + .13), .004, n=6)
        rod(plain(0xd9a22e, .5), (2.9 + dx, 1.74 + dy, -z + .13), (2.9 + dx, 1.745 + dy, -z + .17), .012, .003, 4)
    buoy, rope = plain(0xd8502f, .5, 30, .001, .4), cord(0xc9b48a)
    ring(plain(0xe5ddca, .6, 30), (-1.6, 2.1, -z + .06), .27, .055, "z", 28, 10)                                     # life ring of some other boat
    for i in range(4):
        a = .785 + i * math.pi / 2
        box(buoy, -1.6 + .27 * math.cos(a), 2.1 + .27 * math.sin(a), -z + .06, .09, .125, .125, .02, (-math.degrees(a), "z"))
    for i in range(7):                                       # old net along the north wall with its corks
        q = -3.3 + i * .32
        tube(rope, [(q, 2.72, z - .03), (q + .16, 2.42 - .05 * (i % 2), z - .05), (q + .32, 2.72, z - .03)], .007, 5)
        turned(buoy if i % 2 else plain(0x7d9a4a, .5, 30), (q + .16, 2.36 - .05 * (i % 2), z - .07), [(.0, 0), (.045, .02), (.05, .06), (.045, .1), (0, .12)], 10)
    for q in (-1.3, 1.3):                                    # lamps on chains; the game hangs a light at each
        for px in (-.9, 2.2):
            rod(steel(None, .6, .7), (px, 2.28, q), (px, CEIL, q), .007, n=5)
            turned(steel(0x2f5f50, .3, .5, name="bar shade"), (px, 2.02, q), [(.23, 0), (.235, .012), (.2, .07), (.09, .19), (.05, .26), (0, .27)], 22)
            turned(plain(0xf6e3b8, .15, 5, .0001, .1), (px, 1.99, q), [(0, 0), (.05, .02), (.055, .06), (.03, .1)], 12)


def bottle(x, y, z, kind):
    """Bottle on a shelf. x, y, z: middle of its foot. kind: whole number that picks its shape and colours."""
    code = (0x2f5a34, 0x6a3b18, 0x9fb4b0, 0x1f3e52, 0xa5522a, 0x7c8a3a)[kind % 6]
    r, h = ((.035, .2), (.042, .16), (.03, .23))[kind % 3]   # of its body
    turned(plain(code, .12, 6, .0002, .2, f"bottle {code:x}"), (x, y, z), [(r * .9, 0), (r, .012), (r, h * .8), (r * .4, h), (r * .32, h + .08), (r * .42, h + .085), (r * .42, h + .1), (0, h + .1)], 12)
    turned(plain((0xe6dcc0, 0xd9a22e, 0xa8352b)[kind * 7 % 3], .7, 40, .0003), (x, y + h * .25, z), [(r * 1.02, 0), (r * 1.02, h * .36)], 12)


def RowBarCounter():
    """The Soggy Gull's counter, 7.58 long, and the shelves on the wall behind it. Origin: the house's. Solid: x -2.6 to -1.9, 1.1 high."""
    top, skin = wood("z", light=0xa2703f, dark=0x5a3a1f, rough=.42), teak("y")
    for i in range(3):
        box(top, -2.5 + i * .235, 1.07, 0, .232, .06, 7.58, .01)
    box(plain(0x1c1712, .9), -2.25, .52, 0, .56, 1.02, 7.56, 0)
    for i in range(46):
        box(skin, -1.955, .52, -3.7 + i * 7.4 / 45, .03, 1.0, .158, .008)
    box(teak("z"), -1.93, .07, 0, .05, .14, 7.58, .008)
    box(teak("z"), -1.935, .99, 0, .05, .08, 7.58, .01)
    brass = steel(0xb08a3c, .25, .2, rough=.3, name="bar brass")
    rod(brass, (-1.72, .2, -3.75), (-1.72, .2, 3.75), .022, n=12)                                                     # foot rail
    for q in (-3.4, -1.7, 0, 1.7, 3.4):
        tube(brass, [(-1.94, .28, q), (-1.8, .28, q), (-1.72, .2, q)], .016, 8)
    box(brass, -2.28, 1.11, .55, .14, .03, .62, .008)        # the taps
    for i, code in enumerate((0xa8352b, 0xd9a22e, 0x2f5f50)):
        q = .33 + i * .22
        rod(brass, (-2.28, 1.11, q), (-2.28, 1.45, q), .026, n=12)
        tube(brass, [(-2.28, 1.38, q), (-2.18, 1.4, q), (-2.16, 1.32, q)], .013, 8)
        turned(plain(code, .35, 9, .0003, .3), (-2.28, 1.46, q), [(.014, 0), (.018, .03), (.03, .14), (.026, .19), (0, .2)], 12)
    beer, foam, pane = plain(0xc8861f, .1, 5, .0001, .1, "beer"), plain(0xf2ead2, .7, 90, .002, .1, "foam"), plain(0xb9cbc9, .06, 5, .0001, .15, "glassware")
    for q, px, full in ((-2.9, -2.1, 1), (-1.35, -2.08, 1), (1.75, -2.12, 0), (2.95, -2.08, 1)):                       # pints left on the bar
        turned(beer if full else pane, (px, 1.1, q), [(.032, 0), (.04, .115), (.0405, .125)], 14)
        if full:
            turned(foam, (px, 1.222, q), [(.0405, 0), (.041, .015), (0, .022)], 14)
    for q in (-.9, -.78, -.66, -.84, -.72):                  # clean glasses, upside down
        turned(pane, (-2.42 + .1 * (q in (-.84, -.72)), 1.1, q), [(.04, 0), (.031, .12), (0, .121)], 12)
    box(plain(0xa8352b, .9, 80, .002), -2.1, 1.106, -.35, .3, .012, .5, .004, (6, "y"))                               # towel
    rng, back = random.Random(5), -HALF + .2                 # back: the wall behind the bar
    box(teak("z"), back + .25, .45, 0, .46, .9, 7.5, .01)    # low cupboards
    box(top, back + .26, .92, 0, .5, .04, 7.56, .008)
    for i in range(10):
        front(back + .48, .46, -3.34 + i * .742, .74, .7, (.2, -.24 if i % 2 else .24))
    for s in (-1, 1):                                        # shelves of bottles on both sides of the board
        for q in (.98, 3.56):
            box(teak("y"), back + .1, 1.75, s * q, .2, 1.62, .05, .006)
        for j in range(3):
            y = 1.25 + j * .46
            box(teak("z"), back + .11, y, s * 2.27, .22, .035, 2.6, .005)
            if j == 2:
                y += .03
            for i in range(15):
                if rng.random() < .88:
                    bottle(back + .1 + rng.uniform(-.02, .03), y + .018, s * 2.27 - 1.14 + i * .163, rng.randrange(60))
        box(teak("z"), back + .12, 2.58, s * 2.27, .26, .06, 2.7, .012)
    box(teak("z"), back + .03, 1.78, 0, .05, 1.14, 1.76, .01)
    picture("row-drinks.png", (back + .056, 1.27, -.8), (0, 0, 1.6), (0, 1.0, 0), rough=.85)
    gull, grey = plain(0xe9e6da, .8, 60, .002, .35, "gull"), plain(0x7d8a92, .8, 60, .002, .35, "gull wing")          # the gull, stuffed and soggy
    cushion(gull, back + .2, 2.74, 0, .16, .15, .34, .06)
    cushion(grey, back + .2, 2.78, -.06, .18, .09, .36, .04)
    turned(gull, (back + .22, 2.8, .17), [(.0, 0), (.05, .03), (.058, .07), (.04, .11), (0, .125)], 12)
    rod(plain(0xd9a22e, .5), (back + .25, 2.86, .19), (back + .3, 2.845, .29), .018, .004, 7)
    for s in (-1, 1):
        rod(plain(0xd9a22e, .5), (back + .2, 2.6, s * .04 - .02), (back + .2, 2.68, s * .04 - .02), .008, n=5)


def RowStool():
    """Bar stool. Origin: floor under its middle. Solid: .36 x .76 x .36."""
    iron, hide = steel(0x2c3133, .35, .6, name="stool iron"), leather(0x6d2a22, "stool hide")
    turned(iron, (0, 0, 0), [(.17, 0), (.17, .012), (.05, .035), (.026, .06), (.026, .68), (.1, .69)], 20)
    ring(iron, (0, .26, 0), .14, .011, n=22, m=6)
    for a in (0, math.pi / 2):
        rod(iron, (-.14 * math.cos(a), .26, -.14 * math.sin(a)), (.14 * math.cos(a), .26, .14 * math.sin(a)), .008, n=6)
    turned(hide, (0, .685, 0), [(.165, 0), (.178, .02), (.175, .05), (.14, .072), (0, .078)], 24)
    for i in range(16):
        a = i * math.tau / 16
        turned(steel(0xb08a3c, .25, .2, rough=.3, name="bar brass"), (.176 * math.cos(a), .7, .176 * math.sin(a)), [(.007, -.004), (.007, .004)], 6)


def RowTable():
    """Barrel table with a round top, two pints and a bowl of nuts. Origin: floor under its middle. Solid: 1.1 x .78 x 1.1."""
    stave, hoop, top = wood("y", light=0x8f6a42, dark=0x4a3420, rough=.7), steel(None, .5, .8), wood("x", light=0xa2703f, dark=0x5a3a1f, rough=.45)
    body = [(.25, 0), (.3, .18), (.32, .36), (.3, .54), (.26, .7)]
    turned(stave, (0, 0, 0), body, 22)
    for y, r in ((.1, .285), (.25, .315), (.47, .315), (.62, .288)):
        turned(hoop, (0, y, 0), [(r, 0), (r + .006, .004), (r + .006, .036), (r, .04)], 22)
    for i in range(6):                                       # round top of six boards
        z0, z1 = -.545 + i * .1817, -.545 + (i + 1) * .1817 - .003
        n = [(math.sqrt(max(0, .55 ** 2 - q * q)), q) for q in (z0, (z0 + z1) / 2, z1)]
        line = [(x, q) for x, q in n] + [(-x, q) for x, q in reversed(n)]
        pts = [at(x, y, q) for y in (.735, .778) for x, q in line]
        mesh("top", pts, [tuple(range(6)), tuple(range(6, 12))] + [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)], top)
    beer, foam = plain(0xc8861f, .1, 5, .0001, .1, "beer"), plain(0xf2ead2, .7, 90, .002, .1, "foam")
    for x, z in ((.26, .1), (-.2, -.24)):
        turned(beer, (x, .778, z), [(.032, 0), (.04, .1), (.0405, .11)], 14)
        turned(foam, (x, .887, z), [(.0405, 0), (.041, .016), (0, .022)], 14)
    turned(plain(0x3e5a66, .4, 9), (-.05, .778, .2), [(.05, 0), (.09, .035), (.084, .035), (0, .02)], 18)
    rng = random.Random(8)
    for _ in range(14):
        a, r = rng.uniform(0, math.tau), rng.uniform(0, .05)
        turned(plain(0xb98a4f, .8, 60), (-.05 + r * math.cos(a), .8, .2 + r * math.sin(a)), [(0, 0), (.011, .007), (0, .016)], 6)


GOLD = 0xc39a42                                              # trim of the casino


def RowCasino():
    """The Lucky Lobster from outside: 9.6 m wide, a stepped red front with gold trim and a canopy over the door."""
    wall, side = plain(0x7e2630, .8, 24, .0016, .45, "casino front"), laps("casino side", 0x6b3a35, .17, .35)
    trim, half, top = plain(GOLD, .42, 14, .0005, .4, "casino gold"), 4.8, CEIL + .25
    upright(side, (-HALF, -half), (-HALF, half), 0, top, (-1, 0))
    for s in (-1, 1):
        upright(side, (-HALF, s * half), (HALF, s * half), 0, top, (0, s))
        upright(wall, (HALF, s * 1), (HALF, s * half), 0, top, (1, 0))
        box(trim, HALF - .09, 1.15, s * 1.04, .3, 2.3, .1, .01)
        box(trim, HALF + .04, 1.17, s * 1.17, .1, 2.34, .2, .01)
        for q in (1.5, 4.62):                                # flat columns
            box(trim, HALF + .04, top / 2, s * q, .09, top, .26, .012)
            box(trim, HALF + .06, .16, s * q, .13, .32, .34, .012)
            box(trim, HALF + .06, top - .1, s * q, .13, .2, .36, .012)
        sash(HALF, 1.68, s * 3.06, 1.7, 1.4, .12)
        for y in (.3, .72):
            box(trim, HALF + .012, y, s * 3.06, .03, .03, 2.5, .004)
        for k in (-1.25, 1.25):
            box(trim, HALF + .012, .51, s * 3.06 + k, .03, .45, .03, .004)
    upright(wall, (HALF, -1), (HALF, 1), 2.3, top, (1, 0))
    box(trim, HALF - .09, 2.35, 0, .3, .1, 2.16, .01)
    steps = ((4.8, 3.95), (3.4, 4.45), (1.9, 4.95))          # half width and height of each step of the front
    low = top
    for wide, high in steps:
        box(wall, HALF - .12, (low + high) / 2, 0, .24, high - low, 2 * wide, 0)
        for s in (-1, 1):
            box(trim, HALF - .1, high + .04, s * (wide + .0) / 2, .36, .09, wide + .02, .012)
        low = high
    box(trim, HALF + .04, top + .02, 0, .12, .12, 9.6, .012)
    felt = plain(0x3b4144, .9, 40, .001, .5, "roof felt")
    box(felt, -.1, top + .04, 0, 8.2, .08, 9.6, 0)
    for s in (-1, 1):
        box(side, -.12, top + .2, s * 4.74, 8.1, .3, .12, 0)
    box(side, -4.14, top + .2, 0, .12, .3, 9.5, 0)
    box(steel(0x6b6f70, .4, .7, name="flue"), -2.2, top + .45, -2.4, 1.1, .8, 1.3, .02)
    canopy_, bulb = plain(0x9a2a2c, .55, 14, .0006, .4, "canopy red"), plain(0xffe9b8, .15, 5, .0001, .05, "canopy bulb")
    box(canopy_, HALF + .46, 2.78, 0, .92, .26, 2.9, .015)   # over the door
    for y in (2.67, 2.89):
        box(trim, HALF + .925, y, 0, .03, .04, 2.94, .006)
        for s in (-1, 1):
            box(trim, HALF + .46, y, s * 1.455, .95, .04, .03, .006)
    for i in range(13):
        turned(bulb, (HALF + .93, 2.78, -1.32 + i * .22), [(.032, 0), (.034, .012), (.024, .03), (0, .038)], 10, "x")
    for s in (-1, 1):
        rod(steel(None, .5, .6), (HALF + .8, 2.9, s * 1.3), (HALF + .02, 3.5, s * 1.3), .014, n=6)
    box(plain(0x7e1f2a, .95, 90, .002), HALF + .55, .012, 0, 1.1, .022, 1.7, .004)                                    # a red carpet, short and trodden


def carpet():
    """Red carpet with gold lozenges, trodden darker where people walk."""
    if "casino carpet" in Paint.made:
        return Paint.made["casino carpet"]
    p = Paint("casino carpet")
    a, b = ((p.x + p.y) * 1.6).op("FRACT") - .5, ((p.x - p.y) * 1.6).op("FRACT") - .5
    edge = a.op("ABSOLUTE").high(b.op("ABSOLUTE"))           # .5 on the lines of the lozenges, 0 in their middle
    line, spot = edge.ramp(.46, .48), edge.ramp(.1, .07)
    cloud, pile = p.noise(1.1, own=False, detail=6), p.noise(320, detail=2, own=False)
    colour = p.mix(hue(0x6e1a22), hue(0xb58a3a), line.high(spot) * .85)
    colour = p.gain(colour, .55 + cloud * .5 + pile * .3)
    return p.done(colour, .95, pile, .002)


def RowCasinoRoom():
    """Inside of the Lucky Lobster: carpet, gold-striped walls, curtains, a coffered ceiling with two chandeliers, and the big lobster."""
    paper, cream = plain(0x5c1d27, .8, 30, .0008, .4, "casino paper"), plain(0xd9c79c, .8, 24, .0008, .4, "casino ceiling")
    inside(paper, cream, 4.8, 1, 1.0)
    level(carpet(), -4, 4, -4.6, 4.6, .012, 1)
    gold, dark, x, z = plain(GOLD, .42, 14, .0005, .4, "casino gold"), teak("y"), HALF - .2, 4.6
    for i in range(11):                                      # panelled lower wall
        q = -4.18 + i * .836
        box(dark, -x + .015, .5, q, .03, 1.0, .82, .004)
        box(gold, -x + .034, .5, q, .01, .62, .5, .004)
        box(paper, -x + .038, .5, q, .01, .54, .42, .003)
        if abs(q) > 1.4:
            box(dark, x - .015, .5, q, .03, 1.0, .82, .004)
    for s in (-1, 1):
        for i in range(10):
            q = -3.6 + i * .8
            box(dark, q, .5, s * (z - .015), .785, 1.0, .03, .004)
            box(gold, q, .5, s * (z - .034), .48, .62, .01, .004)
            box(paper, q, .5, s * (z - .038), .4, .54, .01, .003)
        box(gold, 0, 1.02, s * (z - .03), 7.98, .05, .06, .008)
        box(gold, 0, 3.02, s * (z - .05), 7.98, .14, .1, .02)
        box(gold, s * (x - .05), 3.02, 0, .1, .14, 9.2, .02)
        box(gold, x - .03, 1.02, s * 2.85, .06, .05, 3.5, .008)
        for i in range(12):                                  # stripes of the wallpaper
            box(gold, -3.66 + i * .665, 1.98, s * (z - .004), .02, 1.86, .008, 0)
        sash(x, 1.68, s * 3.06, 1.7, 1.4, .05, 180)
        velvet = plain(0x8c1f2b, .95, 60, .003, .6, "casino curtain")
        for k in (-1, 1):                                    # curtains beside both windows, in folds
            pts, n = [], 18
            for y in (.5, 2.72):
                for i in range(n + 1):
                    pts.append(at(x - .1 - .035 * math.sin(i * 1.7), y, s * 3.06 + k * (1.02 + (i / n - .5) * .42)))
            mesh("curtain", pts, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], velvet, True, out=(-1, 0, 0))
        rod(gold, (x - .1, 2.74, s * 1.72), (x - .1, 2.74, s * 4.4), .02, n=8)
    box(gold, -x + .03, 1.02, 0, .06, .05, 9.2, .008)
    for i in range(1, 4):                                    # coffers
        box(gold, -4 + i * 2, 3.05, 0, .1, .1, 9.1, .01)
    for i in range(1, 5):
        box(gold, 0, 3.05, -4.6 + i * 1.84, 7.9, .1, .1, .01)
    red, black = plain(0xb8331f, .35, 14, .0015, .4, "the lobster"), plain(0x14110f, .3)                              # the lobster on the back wall
    for i in range(6):
        cushion(red, -x + .1, 2.28 - i * .13, .3 - .002 * i, .17 - i * .012, .15, .44 - i * .045, .05)
    cushion(red, -x + .12, 2.5, .3, .2, .34, .46, .09)
    for k in range(-2, 3):
        cushion(red, -x + .06, 1.45 - .03 * (2 - abs(k)), .3 + k * .1, .04, .2, .11, .015, (k * 16, "x"))
    for s in (-1, 1):
        tube(red, [(-x + .14, 2.55, .3 + s * .2), (-x + .17, 2.66, .3 + s * .5), (-x + .15, 2.5, .3 + s * .78), (-x + .15, 2.3, .3 + s * .86)], .05, 9)
        cushion(red, -x + .15, 2.08, .3 + s * .9, .13, .44, .26, .06, (s * 9, "x"))
        cushion(red, -x + .15, 2.1, .3 + s * 1.1, .1, .3, .11, .045, (s * 18, "x"))
        for i in range(4):
            tube(red, [(-x + .1, 2.36 - i * .1, .3 + s * .18), (-x + .16, 2.3 - i * .15, .3 + s * .48), (-x + .05, 2.06 - i * .17, .3 + s * .66)], .018, 6)
        rod(red, (-x + .18, 2.66, .3 + s * .08), (-x + .22, 2.73, .3 + s * .1), .014, n=7)
        turned(black, (-x + .22, 2.73, .3 + s * .1), [(0, -.025), (.025, 0), (0, .025)], 8)
        tube(red, [(-x + .16, 2.68, .3 + s * .04), (-x + .3, 2.84, .3 + s * .3), (-x + .2, 2.9, .3 + s * .8)], .007, 5)
    for q in (-1.9, 1.9):                                    # chandeliers made from ships' wheels
        ring(teak("x"), (.4, 2.48, q), .42, .028, n=28, m=8)
        turned(gold, (.4, 2.44, q), [(.0, 0), (.07, .02), (.07, .07), (.02, .12), (.02, CEIL - 2.44)], 12)
        for i in range(8):
            a = i * math.pi / 4
            px, pz = math.cos(a), math.sin(a)
            rod(teak("x"), (.4 + .05 * px, 2.48, q + .05 * pz), (.4 + .55 * px, 2.48, q + .55 * pz), .014, n=6)
            turned(plain(0xffe9b8, .15, 5, .0001, .05, "canopy bulb"), (.4 + .42 * px, 2.51, q + .42 * pz), [(.02, 0), (.034, .03), (.028, .065), (0, .1)], 9)


def RowSlot():
    """Slot machine. Origin: floor under its middle, the player at +x. Solid: .7 deep, 1.13 wide, 1.9 high. Three stand side by side."""
    body, gold, chrome = plain(0x7c1c22, .35, 12, .0004, .4, "slot red"), plain(GOLD, .42, 14, .0005, .4, "casino gold"), steel(None, .2, .1, True, name="slot chrome")
    box(teak("y"), -.02, .36, 0, .62, .72, .96, .02)         # stand
    box(gold, .295, .36, 0, .012, .5, .74, .004)
    box(body, -.04, 1.26, 0, .58, 1.1, .96, .05)
    picture("row-slot.png", (.256, .98, -.4), (0, 0, .8), (0, .83, 0), rough=.25)
    box(gold, -.04, 1.85, 0, .6, .07, 1.0, .02)
    box(chrome, .29, .82, 0, .14, .07, .74, .012)            # tray
    box(chrome, .36, .86, 0, .02, .08, .74, .008)
    for i in range(7):
        turned(gold, (.3, .857, -.2 + i * .045), [(.022, 0), (.022, .004), (0, .004)], 12)
    for s in (-1, 1):
        box(chrome, .252, 1.4, s * .44, .02, .86, .05, .008)
    rod(chrome, (-.02, 1.2, .48), (-.02, 1.2, .53), .05, n=14)                                                       # the arm
    rod(chrome, (-.02, 1.2, .525), (.08, 1.6, .525), .014, n=8)
    turned(plain(0x14110f, .2, 5), (.085, 1.6, .525), [(0, -.035), (.03, -.02), (.035, 0), (.03, .02), (0, .035)], 14)
    for i in range(9):
        turned(plain(0xffe9b8, .15, 5, .0001, .05, "canopy bulb"), (.255, 1.85, -.4 + i * .1), [(.018, 0), (.016, .012), (0, .018)], 8, "x")


def RowRoulette():
    """Roulette table, 2.8 m long, .95 high and 1.4 deep. Origin: floor under its middle, the players at +x and the croupier at -x."""
    wood_, gold, rim = teak("z"), plain(GOLD, .42, 14, .0005, .4, "casino gold"), leather(0x3b2317, "table rail")
    for q in (-.95, .95):                                    # two turned feet
        turned(teak("y"), (0, 0, q), [(.3, 0), (.3, .05), (.16, .1), (.1, .2), (.14, .42), (.09, .6), (.2, .74)], 20)
    box(wood_, 0, .8, 0, 1.24, .16, 2.64, .02)
    box(plain(0x1d5a41, .95, 200, .001, .3, "casino cloth"), 0, .885, 0, 1.2, .02, 2.6, .004)
    for s in (-1, 1):                                        # padded rail all round
        cushion(rim, s * .64, .905, 0, .11, .085, 2.76, .035)
        cushion(rim, 0, .905, s * 1.34, 1.2, .085, .11, .035)
        box(gold, s * .626, .76, 0, .012, .02, 2.6, .003)
    picture("row-cloth.png", (.5, .8962, -.62), (0, 0, 1.8), (-.98, 0, 0), rough=.95)
    middle = (0, .9, -.96)                                   # of the wheel's bowl, at the south end
    turned(teak("x"), middle, [(.33, 0), (.345, .03), (.345, .055), (.315, .058), (.3, .03), (.0, .022)], 40)
    picture("row-wheel.png", (.262, .9275, -.96 - .262), (0, 0, .524), (-.524, 0, 0), rough=.3, disc=40)
    turned(gold, (0, .9275, -.96), [(.06, 0), (.045, .012), (.016, .03), (.016, .07), (.03, .085), (0, .1)], 16)
    for i in range(4):
        a = i * math.pi / 2 + .4
        rod(gold, (0, .985, -.96), (.085 * math.cos(a), .99, -.96 + .085 * math.sin(a)), .007, n=6)
    turned(plain(0xf3efe2, .15, 5), (.2, .934, -.86), [(0, -.01), (.01, 0), (0, .01)], 9)
    rng, chips = random.Random(3), (0xb8331f, 0x2d6f9a, 0xe6dcc0, 0x23211d)
    for px, pz, n in ((-.44, .6, 9), (-.44, .68, 12), (-.44, .76, 6), (-.44, .84, 10), (.12, .3, 3), (.27, .75, 2), (.06, -.05, 4)):
        for i in range(n):
            code = chips[round(pz * 12) % 4]
            turned(plain(code, .5, 40, .0004, .3), (px + rng.uniform(-.002, .002), .8965 + i * .0062, pz + rng.uniform(-.002, .002)), [(.021, 0), (.021, .0056), (0, .0056)], 12)


def RowCage():
    """The cashier's cage in the corner behind the slot machines. Origin: floor under its middle, its window to +x. Solid: 1.1 x 2.3 x 3.6."""
    brass, dark, top = steel(0xb08a3c, .25, .2, rough=.3, name="bar brass"), teak("y"), teak("z")
    for i in range(6):
        box(dark, .52, .5, -1.5 + i * .6, .05, 1.0, .59, .006)
        box(plain(GOLD, .42, 14, .0005, .4, "casino gold"), .548, .5, -1.5 + i * .6, .008, .6, .36, .003)
    box(dark, 0, .5, -1.77, 1.06, 1.0, .05, .006)
    box(top, .42, 1.03, 0, .3, .06, 3.58, .012)
    box(top, 0, 1.03, -1.72, 1.08, .06, .14, .012)
    for i in range(30):                                      # bars, with a gap to pass money through
        q = -1.72 + i * 3.44 / 29
        rod(brass, (.5, 1.4 if abs(q) < .32 else 1.06, q), (.5, 2.2, q), .011, n=7)
    for i in range(8):
        rod(brass, (-.5 + i * .13, 1.06, -1.74), (-.5 + i * .13, 2.2, -1.74), .011, n=7)
    rod(brass, (.5, 1.4, -.36), (.5, 1.4, .36), .013, n=7)
    box(top, .5, 2.24, 0, .1, .1, 3.58, .012)
    box(top, 0, 2.24, -1.74, 1.06, .1, .1, .012)
    board_ = box(plain(0x23211d, .6, 20), .565, 2.23, 0, .025, .24, 1.3, .004)
    words("CASHIER", 0xf2d27c, [board_], 2.23, 0, .15, 1.1, 0)
    safe = steel(0x2c4038, .3, .5, name="safe")
    box(safe, -.2, .62, 1.05, .62, 1.24, .9, .03)            # the safe
    turned(brass, (.11, .8, 1.0), [(.07, 0), (.07, .02), (.02, .03), (.02, .06), (0, .06)], 16, "x")
    box(brass, .12, .58, 1.28, .03, .03, .2, .006)
    for i in range(5):                                       # money that never comes back out
        box(plain(0x7d9a6a, .85, 60, .0006), .38, 1.075 + .012 * (i % 3), -1.1 + i * .16, .075, .02 + .012 * (i % 3), .15, .003, (i * 5 - 9, "y"))


def RowFence():
    """One metre of tall board fence. Origin: ground under its middle. Solid: .1 x 2 x 1, stretched along z where it stands."""
    skin = wood("y", paint=0x3d5a57, worn=.5)
    for i in range(6):
        box(skin, .02, .99 + .012 * (i % 3), -.4167 + i * .1667, .03, 1.97, .162, .005)
    for y in (.4, 1.5):
        box(wood("z", light=0x8d7354, dark=0x4a3a2b), -.02, y, 0, .05, .1, 1.0, .004)


def RowPost():
    """Lantern post of the pier. Origin: the boards under its middle. Solid: .2 x 3.2 x .2. The strings of bulbs are the game's own, from its hook 3.05 up."""
    post, iron = wood("y", paint=0x2b4a48, worn=.35), steel(None, .6, .8)
    box(post, 0, 1.56, 0, .15, 3.12, .15, .016)
    box(post, 0, .2, 0, .2, .4, .2, .02)
    turned(steel(0xb08a3c, .4, .4, name="lamp brass"), (0, 3.12, 0), [(.11, 0), (.11, .02), (.05, .05), (.055, .08), (0, .11)], 12)
    for s in (-1, 1):
        tube(iron, [(0, 3.05, s * .07), (0, 3.08, s * .11), (0, 3.04, s * .13)], .008, 6)
    tube(iron, [(-.07, 2.5, 0), (-.3, 2.62, 0), (-.38, 2.54, 0), (-.38, 2.46, 0)], .012, 6)
    lamp = steel(0xa8352b, .35, .5, name="red lantern")
    turned(lamp, (-.38, 2.12, 0), [(.075, 0), (.08, .02), (.06, .04)], 14)
    turned(lamp, (-.38, 2.12, 0), [(.06, .24), (.1, .26), (.05, .32), (.02, .35), (0, .35)], 14)
    turned(plain(0xffdf9c, .15, 5, .0001, .05, "lantern glass"), (-.38, 2.12, 0), [(.055, .04), (.078, .1), (.078, .18), (.055, .24)], 14)
    for i in range(4):
        a = i * math.pi / 2 + .785
        rod(lamp, (-.38 + .083 * math.cos(a), 2.14, .083 * math.sin(a)), (-.38 + .083 * math.cos(a), 2.38, .083 * math.sin(a)), .005, n=5)


def RowGate():
    """LANTERN ROW on a board over the start of the pier, 3.66 m long, read from both sides. Origin: its middle. It hangs between the bar's corner and a post."""
    back, edge = wood("z", paint=0x2b4a48, worn=.3), plain(0xd9a22e, .6, 20, .0006, .4)
    things = [box(back, 0, -.2 + i * .2, 0, .05, .196, 3.66, .006) for i in range(3)]
    for s in (-1, 1):
        box(edge, 0, s * .32, 0, .075, .045, 3.7, .006)
        box(steel(None, .5, .8), 0, 0, s * 1.8, .08, .5, .05, .005)
    words("LANTERN ROW", 0xf2d27c, things, 0, 0, .33, .96, .2, both=True)


# Single-stroke letters of the neon signs on a grid .6 wide and 1 high: each is a list of lines through (across, up).
def arc(cx, cy, rx, ry, a, b, n=8):
    """Points along a part of an oval. a, b: degrees from the right, turning left."""
    return [(cx + rx * math.cos(math.radians(a + (b - a) * i / n)), cy + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]


STROKES = {
    "A": [[(0, 0), (.3, 1), (.6, 0)], [(.11, .36), (.49, .36)]],
    "B": [[(0, 0), (0, 1)] + arc(.3, .76, .25, .24, 90, -90) + [(0, .52)], arc(.3, .26, .3, .26, 90, -90) + [(0, 0)]],
    "C": [arc(.32, .5, .32, .5, 50, 310, 14)], "D": [[(0, 0), (0, 1)] + arc(.2, .5, .4, .5, 90, -90, 12) + [(0, 0)]],
    "E": [[(.52, 1), (0, 1), (0, 0), (.52, 0)], [(0, .52), (.42, .52)]], "G": [arc(.32, .5, .32, .5, 50, 340, 14) + [(.62, .46), (.36, .46)]],
    "H": [[(0, 0), (0, 1)], [(.58, 0), (.58, 1)], [(0, .52), (.58, .52)]], "I": [[(.3, 0), (.3, 1)]],
    "K": [[(0, 0), (0, 1)], [(.56, 1), (.02, .46)], [(.2, .62), (.58, 0)]], "L": [[(0, 1), (0, 0), (.5, 0)]],
    "M": [[(0, 0), (.06, 1), (.32, .36), (.58, 1), (.64, 0)]], "N": [[(0, 0), (0, 1), (.56, 0), (.56, 1)]],
    "O": [arc(.32, .5, .32, .5, 90, 450, 18)], "P": [[(0, 0), (0, 1)] + arc(.28, .73, .28, .27, 90, -90) + [(0, .46)]],
    "R": [[(0, 0), (0, 1)] + arc(.28, .74, .28, .26, 90, -90) + [(0, .48)], [(.26, .48), (.58, 0)]],
    "S": [arc(.3, .745, .27, .255, 40, 270) + arc(.3, .25, .29, .25, 90, -140)[1:]], "T": [[(0, 1), (.6, 1)], [(.3, 1), (.3, 0)]],
    "U": [[(0, 1), (0, .3)] + arc(.29, .3, .29, .3, 180, 360) + [(.58, 1)]], "Y": [[(0, 1), (.3, .48), (.6, 1)], [(.3, .48), (.3, 0)]],
    "'": [[(.3, 1), (.26, .8)]]}


def neon(text, code, y, high, wide=1.0):
    """A line of glass tubes on the board. code: colour of the light. y: middle of the line. high: of its letters. wide: their stretch."""
    step = {"I": .5, "'": .34, " ": .55}                     # room a letter takes along the line, in heights
    room = [step.get(q, .86) for q in text]
    z, glow = -sum(room) * high * wide / 2, plain(code, .2, 4, .0001, 0, f"neon {code:x}")
    for letter, r in zip(text, room):
        inset = (r - .6) / 2
        for line in STROKES.get(letter, []):
            tube(glow, [(.07, y + (b - .5) * high, z + (a + inset) * high * wide) for a, b in line], high * .045, 7)
        z += r * high * wide


def neonboard(wide, high):
    """The dark board behind a neon sign, with its rim. The game makes the whole model glow, so it is nearly black."""
    box(plain(0x0b0d10, .6, 20, .0004, .2, "neon board"), 0, 0, 0, .06, high, wide, .012)
    for s in (-1, 1):
        box(plain(0x1a1512, .5, 20, .0004, .2, "neon rim"), .01, s * high / 2, 0, .1, .04, wide + .04, .006)
        box(plain(0x1a1512, .5, 20, .0004, .2, "neon rim"), .01, 0, s * wide / 2, .1, high, .04, .006)


def glowing(code, *lines, r=.018):
    """More tubes of that colour. lines: each a list of (up, north)."""
    for line in lines:
        tube(plain(code, .2, 4, .0001, 0, f"neon {code:x}"), [(.07, a, b) for a, b in line], r, 7)


def RowNeonBar():
    """Neon of the Soggy Gull: its name and a pint. Origin: the middle of its back."""
    neonboard(4.1, .84)
    neon("THE SOGGY GULL", 0xffb12e, .02, .36, .78)
    for s in (-1, 1):                                        # a pint at both ends
        z = s * 1.78
        glowing(0xffc65a, [(-.22, z - .1), (.14, z - .13), (.14, z + .13), (-.22, z + .1), (-.22, z - .1)])
        glowing(0xfff3d8, [(.16, z - .14), (.25, z - .1), (.22, z - .03), (.28, z + .03), (.22, z + .09), (.16, z + .14)])
        glowing(0xffc65a, [(.08, z + .13 * s), (.06, z + .22 * s), (-.1, z + .21 * s), (-.12, z + .115 * s)], r=.014)


def RowNeonCasino():
    """Neon of the Lucky Lobster: its name, CASINO, and a lobster's claws round both. Origin: the middle of its back."""
    neonboard(4.6, 1.3)
    neon("LUCKY LOBSTER", 0xff4630, .24, .4, .82)
    neon("CASINO", 0xffd24a, -.34, .34, 1.1)
    for s in (-1, 1):
        claw = [(-.5, 1.25), (-.34, 1.5), (-.1, 1.62), (.02, 1.5), (-.08, 1.42), (-.02, 1.34), (-.14, 1.36), (-.26, 1.4)]
        glowing(0xff4630, [(y, s * z) for y, z in claw], r=.02)
        glowing(0x39d6ff, [(.52, s * .1), (.52, s * 2.1), (.3, s * 2.18), (-.52, s * 2.18), (-.52, s * 1.75)], r=.014)


def RowNeonPearl():
    """Neon of Madam Pearl's: her name and an oyster with its pearl. Origin: the middle of its back."""
    neonboard(4.3, .92)
    neon("MADAM PEARL'S", 0xff5fa2, -.02, .36, .82)
    for s in (-1, 1):
        z = s * 1.9
        glowing(0xb78cff, [(-.05 + .24 * math.sin(a), z + .17 * math.cos(a)) for a in [i * math.pi / 8 for i in range(9)]],
                [(-.05 - .12 * math.sin(a), z + .17 * math.cos(a)) for a in [i * math.pi / 8 for i in range(9)]], r=.014)
        turned(plain(0xfff3f8, .2, 4, .0001, 0, "neon pearl"), (.07, -.03, z), [(0, -.05), (.035, -.035), (.05, 0), (.035, .035), (0, .05)], 12)
