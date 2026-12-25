# The Tin Minnow's detailed fittings, one function each. build.py joins this file with kit.py and models.py, whose shapes and surfaces it uses.
# HullBake.cs places them. Unless its text says otherwise, a model is written in the boat's own metres: x to starboard, y up from the deck,
# z forward from amidships. So it belongs at the boat's origin, and a number here can be compared directly with Loft*.cs and Deck.cs.


def alloy(tone=0xa9b1b3, dirt=.5, name="alloy"):
    """Bare aluminium that has been years at sea. tone: colour of clean metal. dirt: how dark corners and oxide get, 0 to 1. name: its name, one per tone."""
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    cloud, speck, brush = p.noise(4, own=False, detail=7), p.noise(70, detail=4), p.noise(160, 160, 9, detail=2)
    rub, open_ = p.edge(.006), p.shade(.07)
    dull = cloud.ramp(.42, .66) * .6 + speck.ramp(.5, .72) * .4                               # chalky oxide in patches
    colour = p.gain(hue(tone), .78 + cloud * .34 + speck * .12)
    colour = p.mix(colour, hue(0x767c78), dull * dirt * .7)
    colour = p.mix(colour, hue(0xd3d8d8), rub * .6)                                          # bright, rubbed corners
    run = p.noise(34, 34, 1.3, own=False, detail=3).ramp(.6, .76) * cloud.ramp(.44, .6)
    colour = p.mix(colour, hue(0x8a6a4c), run * dirt * .55)                                  # tea-coloured runs from steel bolts
    colour = p.mix(p.gain(colour, 1 - dirt * .9), colour, open_.ramp(.2, .85))
    return p.done(colour, .40 + dull * .22 + speck * .1 - rub * .1, speck * .3 + brush * .15, .0006, .78 - dull * .25)


def weld(material, a, b, r, thick=.006):
    """Weld bead round a pipe. a: Unity point on the pipe's middle line. b: another point on it, for the direction. r: pipe radius. thick: of the bead."""
    long = (Vector(b) - Vector(a)).length
    rod(material, mix(a, b, -thick * 1.6 / long), mix(a, b, 0), r * .98, r + thick, 18, False)
    rod(material, mix(a, b, 0), mix(a, b, thick * 1.8 / long), r + thick, r * .98, 18, False)


def MinnowMast():
    """Everything on the Tin Minnow's roof: mast, legs, ladder, lamps, aerials, radar, exhausts, lifting spar and its tackle. Boat metres.

    Fixed by the game: the deck lamps' glass at (+-1.03, 4.55, .85), which Floodlight.cs lights. The spar ends at (0, 4.43, -2.14).
    """
    tin, dark = alloy(), steel(None, .6, .8)
    zinc = steel(None, .35, .5, True)
    slate, amber = steel(0x26343b, .42, .9, name="slate"), steel(HAUL, .5, 1.0, name="haul")
    rubber, cream = plain(0x15191b, .6, 60, .0006, .4, "hose"), plain(0xe6e3d6, .38, 14, .0004, .55, "gelcoat")
    iron = plain(0x33383a, .55, 90, .0008, .5, "cast lamp")
    foot_, head = (0, 2.61, 1.166), (0, 5.62, .82)                                          # the mast's middle line
    on = lambda y: mix(foot_, head, (y - foot_[1]) / (head[1] - foot_[1]))                   # its point at height y
    across = lambda x, y, out=0.0: (x, y, on(y)[2] + out)
    # Mast: a stepped pipe on a bolted foot
    box(tin, 0, 2.618, 1.166, .36, .018, .36, .006)
    for i in (-1, 1):
        for k in (-1, 1):
            bolt(dark, i * .145, 2.626, 1.166 + k * .145, .014, "y", .012)
    for t in range(4):
        c, s = math.cos(t * math.tau / 4 + math.pi / 4), math.sin(t * math.tau / 4 + math.pi / 4)
        slab(tin, [(c * .085, 2.625, 1.166 + s * .085), (c * .165, 2.625, 1.166 + s * .165), (c * .09, 2.80, 1.15 + s * .09)], (.009 * s, 0, -.009 * c))
    rod(tin, foot_, on(4.0), .095, .088, 24)
    rod(tin, on(3.99), on(4.06), .088, .072, 24, False)
    rod(tin, on(4.05), head, .072, .056, 22)
    weld(tin, foot_, on(3), .095)
    weld(tin, on(4.06), on(5), .072)
    # Legs, with their feet and the welded collar where they meet the mast
    for s in (-1, 1):
        low, high = (1.18 * s, 2.61, 1.26), (.075 * s, 4.82, .912)
        rod(tin, low, high, .046, n=16)
        turned(tin, (1.18 * s, 2.61, 1.26), [(.095, 0), (.095, .012), (.05, .016)], 18)
        weld(tin, mix(low, high, .008), high, .046)
        weld(tin, mix(high, low, .012), low, .046, .008)
        for k in range(4):
            t = k * math.tau / 4 + .6
            bolt(dark, 1.18 * s + .075 * math.cos(t), 2.62, 1.26 + .075 * math.sin(t), .009, "y", .009)
        turned(zinc, (1.28 * s, 2.61, 4.25), [(.035, 0), (.035, .01), (.012, .012), (.012, .03)], 12)             # forestay's eye and its turnbuckle
        a, b = (1.28 * s, 2.64, 4.25), (0, 5.3, .86)
        rod(zinc, mix(a, b, .0), mix(a, b, .03), .007, n=8)
        rod(zinc, mix(a, b, .03), mix(a, b, .075), .015, n=8)
        rod(zinc, mix(a, b, .075), mix(a, b, .1), .007, n=8)
        tube(plain(0x4b5052, .5, 90, .0006, .5, "wire"), [mix(a, b, .09), mix(a, b, .55), b], .0055, 6)
    turned(tin, on(5.27), [(.062, 0), (.082, .006), (.082, .05), (.062, .056)], 20)                              # band the stays hang from
    # Crossbar with the deck lamps. The lamps are lit by the game.
    bar = 4.39
    rod(tin, across(-1.26, bar), across(1.26, bar), .040, n=16)
    for s in (-1, 1):
        turned(rubber, (1.26 * s, bar, on(bar)[2]), [(.043, -.02 * s), (.045, .004 * s), (.03, .012 * s), (0, .013 * s)], 16, "x")
        rod(tin, across(.95 * s, bar - .02), across(.045 * s, 3.86), .022, n=12)
        weld(tin, across(.93 * s, bar - .042), across(.045 * s, 3.86), .022, .005)
        weld(tin, across(.075 * s, 3.877), across(.95 * s, bar), .022, .005)
        weld(tin, across(.075 * s, bar), across(.95 * s, bar), .040)
        x = 1.03 * s                                                                          # one lamp: cast body, cooling fins, yoke, glass and guard
        box(iron, x, 4.55, .925, .40, .27, .10, .02)
        box(iron, x, 4.55, .866, .425, .292, .028, .008)
        for i in range(9):
            box(iron, x - .168 + .042 * i, 4.55, 1.0, .012, .235, .075, .003)
        box(iron, x, 4.55, .984, .11, .30, .05, .006)
        box(plain(0xe8e2cc, .12, 260, .0009, .35, "lens"), x, 4.55, .853, .348, .214, .012, .003)
        for i in range(-2, 3):
            tube(zinc, [(x + i * .07, 4.424, .856), (x + i * .07, 4.43, .838), (x + i * .07, 4.67, .838), (x + i * .07, 4.676, .856)], .0042, 6)
        for y in (4.50, 4.60):
            rod(zinc, (x - .17, y, .834), (x + .17, y, .834), .0038, n=6)
        for e in (-1, 1):
            box(zinc, x + e * .222, 4.49, .945, .008, .20, .045, .002)
            turned(dark, (x + e * .226, 4.555, .945), [(.02, 0), (.02, e * .008), (.012, e * .010), (.012, e * .022), (0, e * .023)], 10, "x")
        box(zinc, x, 4.394, .945, .455, .008, .045, .002)
        for i in range(-2, 3, 4):
            bolt(dark, x + i * .02, 4.432, .955, .010, "y", .012)
        # Aerials: a cream whip and its lamp-black base, on the bar
        z = on(bar)[2]
        box(zinc, .72 * s, bar + .005, z, .075, .10, .09, .004)
        turned(cream, (.72 * s, bar + .045, z), [(.022, 0), (.03, .01), (.03, .13), (.024, .14), (.022, .40), (.015, .43)], 16)
        rod(cream, (.72 * s, bar + .47, z), (.72 * s, 5.91 + s * .25, z), .0085, .0035, 8)
        # Slack wires to the lamps, clipped along the bar
        tube(rubber, bend([(x - .06 * s, 4.45, 1.03), (x - .1 * s, 4.33, 1.03), (.74 * s, 4.30, .985), (.45 * s, 4.335, .985), (.2 * s, 4.29, 1.0), (.045 * s, 4.18, on(4.18)[2] + .08), (.045 * s, 3.9, on(3.9)[2] + .092)], 4), .008, 6)
        tube(rubber, [(.045 * s, 3.9, on(3.9)[2] + .092), (.045 * s, 3.2, on(3.2)[2] + .1), (.045 * s, 2.72, on(2.72)[2] + .11), (.06 * s, 2.63, 1.36)], .008, 6)
        for w in (.24, .5, .82):
            box(rubber, w * s, bar - .035, on(bar)[2] + .012, .018, .03, .085, .003)
    for y in (2.9, 3.4, 3.8):
        turned(zinc, on(y), [(.098 - .003 * (y - 2.9), 0), (.103, .003), (.103, .018), (.098, .02)], 20)
    # Rungs up the forward side of the mast
    rail = lambda y: 1.32 + (1.028 - 1.32) * (y - 2.61) / (4.33 - 2.61)
    for s in (-1, 1):
        rod(tin, (.15 * s, 2.61, rail(2.61)), (.15 * s, 4.36, rail(4.36)), .0165, n=10)
        for y in (2.95, 3.65, 4.25):
            rod(tin, (.15 * s, y, rail(y)), (.05 * s, y, on(y)[2] + .06), .010, n=8)
        turned(tin, (.15 * s, 2.61, rail(2.61)), [(.034, 0), (.034, .008), (.018, .01)], 12)
    for i in range(6):
        y = 2.82 + i * .26
        rod(tin, (-.15, y, rail(y)), (.15, y, rail(y)), .0125, n=10)
        for k in range(5):                                                                    # grip bands
            turned(rubber, (-.07 + .035 * k - .006, y, rail(y)), [(.0125, 0), (.0145, .002), (.0145, .01), (.0125, .012)], 8, "x")
    # Masthead: anchor lamp with a guard, wind vane
    turned(slate, (0, 5.585, .824), [(.075, 0), (.115, .012), (.115, .03), (.07, .036)], 24)
    turned(plain(0xe9c25a, .14, 200, .0005, .25, "amber lens"), (0, 5.62, .824), [(.068, 0), (.072, .01), (.072, .14), (.058, .165), (.02, .178), (0, .18)], 24)
    for i in range(4):
        t = i * math.tau / 4 + .4
        c, s = .086 * math.cos(t), .086 * math.sin(t)
        tube(zinc, [(c, 5.61, .824 + s), (c, 5.77, .824 + s), (c * .6, 5.82, .824 + s * .6), (0, 5.835, .824)], .0045, 6)
    ring(zinc, (0, 5.70, .824), .086, .004, "y", 24, 5)
    # Radar on its own pedestal: turning case, bar aerial and a mesh of cables
    z = 3.4
    turned(tin, (0, 2.61, z), [(.17, 0), (.17, .014), (.085, .018)], 28)
    for i in range(6):
        t = i * math.tau / 6
        bolt(dark, .145 * math.cos(t), 2.624, z + .145 * math.sin(t), .011, "y", .011)
    rod(tin, (0, 2.62, z), (0, 3.25, z), .078, n=24)
    gussets_ = [(.076, 2.63), (.15, 2.63), (.078, 2.80)]
    for t in (.5, 2.07, 3.64, 5.21):
        c, s = math.cos(t), math.sin(t)
        slab(tin, [(q * c, h, z + q * s) for q, h in gussets_], (.009 * s, 0, -.009 * c))
    box(tin, 0, 3.245, z, .40, .014, .34, .004)
    for s in (-1, 1):
        rod(tin, (.36 * s, 2.61, 2.95), (.04 * s, 3.16, z - .05), .026, n=12)
        turned(tin, (.36 * s, 2.61, 2.95), [(.055, 0), (.055, .01), (.028, .013)], 14)
    turned(cream, (0, 3.252, z), [(.20, 0), (.262, .012), (.31, .05), (.316, .10), (.305, .15), (.26, .19), (.14, .212), (0, .216)], 40)
    turned(rubber, (0, 3.33, z), [(.3155, 0), (.3205, .003), (.3205, .012), (.3155, .015)], 40)
    turned(slate, (0, 3.462, z), [(.07, 0), (.07, .03), (.05, .036)], 20)
    beam(cream, [((x, 3.56, z), .13 * w, .115 * w) for x, w in ((-.81, .5), (-.79, .85), (-.74, 1), (.74, 1), (.79, .85), (.81, .5))], (0, 0, 1), .3)
    box(plain(0x1d5469, .45, 30, .0003, .3, "radar blue"), 0, 3.56, z + .0655, 1.24, .034, .004, .001)
    tube(rubber, bend([(.1, 3.27, z + .17), (.1, 3.12, z + .19), (.02, 3.05, z + .095), (.02, 2.8, z + .092), (.05, 2.63, z + .19)], 4), .011, 7)
    # Two loudhailers on the roof
    for s in (-1, 1):
        rod(tin, (.73 * s, 2.61, 2.37), (.73 * s, 2.80, 2.37), .018, n=10)
        turned(tin, (.73 * s, 2.61, 2.37), [(.045, 0), (.045, .008), (.02, .01)], 14)
        tube(zinc, [(.73 * s - .085, 2.85, 2.40), (.73 * s - .085, 2.80, 2.40), (.73 * s + .085, 2.80, 2.40), (.73 * s + .085, 2.85, 2.40)], .008, 7)
        turned(slate, (.73 * s, 2.85, 2.29), [(0, 0), (.05, .002), (.058, .02), (.058, .11), (.044, .13), (.05, .22), (.068, .36), (.095, .50), (.122, .60), (.127, .604), (.118, .602),
                                              (.09, .50), (.05, .34), (.03, .30), (0, .30)], 28, "z")
    # Exhausts: lagged pipes with a guard, and a flap over the mouth
    soot = steel(0x23282a, .72, 1.4, name="exhaust")
    for s in (-1, 1):
        x, z = 1.21 * s, 1.05
        turned(tin, (x, 2.60, z), [(.130, 0), (.130, .016), (.105, .022)], 24)
        for i in range(6):
            t = i * math.tau / 6 + .3
            bolt(dark, x + .118 * math.cos(t), 2.614, z + .118 * math.sin(t), .008, "y", .009)
        turned(soot, (x, 2.60, z), [(.092, 0), (.092, .10), (.086, .11), (.086, .20)], 24)
        turned(zinc, (x, 2.80, z), [(.098, 0), (.104, .004), (.104, .44), (.098, .444)], 28)     # perforated guard: drawn as rows of shallow dimples
        for y in (2.83, 3.0, 3.19):
            turned(zinc, (x, y, z), [(.1045, 0), (.109, .003), (.109, .019), (.1045, .022)], 28)
            box(dark, x + s * .112, y + .011, z, .018, .024, .04, .003)
        for r in range(4):
            for i in range(14):
                t = (i + r % 2 * .5) * math.tau / 14
                c, q = math.cos(t), math.sin(t)
                h = (2.88, 2.945, 3.075, 3.14)[r]
                rod(soot, (x + .1035 * c, h, z + .1035 * q), (x + .1053 * c, h, z + .1053 * q), .0095, n=6)
        path = bend([(x, 3.2, z), (x, 3.34, z), (x, 3.43, z - .03), (x, 3.50, z - .12), (x, 3.535, z - .24), (x, 3.54, z - .33)], 5)
        tube(soot, path, .083, 22)
        turned(dark, (x, 3.541, z - .325), [(.083, 0), (.089, -.004), (.089, -.03), (.079, -.034), (.074, -.02), (.07, .05), (0, .052)], 24, "z")
    # Lifting spar: heel fitting, pipe, doubled tip and its tackle
    heel, tip = (0, 2.78, 1.075), (0, 4.43, -2.14)
    way = (Vector(tip) - Vector(heel)).normalized()
    beside = lambda t, up: tuple(p + q * up for p, q in zip(mix(heel, tip, t), (0, -way.z, way.y)))          # up metres above its middle line
    for s in (-1, 1):
        slab(tin, [(s * .06, 2.70, 1.10), (s * .06, 2.89, 1.09), (s * .06, 2.86, .99), (s * .06, 2.72, .99)], (s * .012, 0, 0))
    turned(dark, (-.095, 2.79, 1.03), [(.019, 0), (.019, .19)], 12, "x")
    for s in (-1, 1):
        turned(dark, (s * .086, 2.79, 1.03), [(.03, 0), (.03, s * .01), (0, s * .011)], 6, "x", False)
    rod(tin, mix(heel, tip, .0), mix(heel, tip, .06), .045, .066, 20)
    rod(tin, mix(heel, tip, .06), mix(heel, tip, .955), .066, n=24)
    for t in (.06, .33, .66, .93):
        rod(tin, mix(heel, tip, t), mix(heel, tip, t + .012), .071, n=24)
    for t0, t1 in ((.70, .76), (.80, .86)):                                                   # flat painted bands near the tip, .3 mm proud
        rod(amber, mix(heel, tip, t0), mix(heel, tip, t1), .0664, n=24, caps=False)
    for s in (-1, 1):
        slab(amber, [(s * .062, *beside(.93, .09)[1:]), (s * .062, *beside(.93, -.09)[1:]), (s * .062, 4.43 - .13, -2.14 + .02), (s * .062, 4.43 - .10, -2.14 - .09), (s * .062, 4.43, -2.14 - .125),
                     (s * .062, 4.43 + .09, -2.14 - .09), (s * .062, 4.43 + .125, -2.14 + .0)], (s * .014, 0, 0))
        turned(dark, (s * .076, 4.43, -2.14), [(.042, 0), (.042, s * .008), (.024, s * .010), (.024, s * .026), (0, s * .028)], 14, "x")
        turned(dark, (s * .076, 4.43, -2.14), [(.034, s * .001), (.034, s * .012)], 6, "x", False)
    turned(zinc, (-.036, 4.43, -2.14), [(.115, 0), (.115, .008), (.088, .024), (.088, .048), (.115, .064), (.115, .072)], 28, "x")
    wire = cord(0x20272a, .03)
    top = (0, 5.27 + .03, .86)
    tube(wire, [mix(top, beside(.93, .1), .03), mix(top, beside(.93, .1), .5), beside(.93, .1)], .010, 6)          # topping lift
    turned(dark, tuple(p - q for p, q in zip(beside(.93, .1), (.012, 0, 0))), [(.022, 0), (.022, .024)], 12, "x")
    fall = [(0, 3.21, .955), beside(.12, .125), beside(.5, .118), beside(.93, .108), (0, 4.525, -2.13), (0, 4.505, -2.19), (0, 4.47, -2.225), (0, 4.43, -2.232), (0, 4.10, -2.215), (0, 3.95, -2.195)]
    tube(wire, fall, .009, 6)                                                                 # hoisting line, along the spar and over its sheave
    box(slate, 0, 3.16, .985, .15, .17, .07, .006)                                            # hand winch that line comes from
    turned(zinc, (-.055, 3.16, .925), [(.062, 0), (.062, .006), (.034, .01), (.034, .10), (.062, .104), (.062, .11)], 22, "x")
    ring(wire, (-.032, 3.16, .925), .042, .009, "x", 20, 5, rise=.016, turns=4)
    tube(dark, [(.055, 3.16, .925), (.10, 3.16, .925), (.105, 3.12, .90), (.11, 3.05, .855), (.15, 3.05, .855)], .008, 7)
    # Hook on a swivel with its weight
    x, y, z = 0, 3.94, -2.195
    turned(amber, (x, y - .11, z), [(.018, 0), (.045, .015), (.052, .045), (.045, .085), (.02, .11)], 20)
    turned(dark, (x, y - .16, z), [(.014, 0), (.02, .008), (.02, .04), (.014, .05)], 12)
    hook = [(x, y - .155, z), (x, y - .20, z), (x, y - .225, z + .03), (x, y - .27, z + .05), (x, y - .315, z + .03), (x, y - .33, z - .015), (x, y - .30, z - .055), (x, y - .262, z - .06)]
    tube(dark, bend(hook, 3), .0115, 9)
    rod(zinc, (x, y - .20, z + .005), (x, y - .262, z - .058), .004, n=6)
    # Work lamps over the after deck, under the edge of the roof
    navy = steel(NAVY, .35, .8, name="navy")
    for s in (-1, 1):
        x, y = 1.09 * s, 2.372
        box(navy, x, y, .625, .416, .189, .15, .012)
        box(navy, x, y, .545, .43, .20, .022, .005)
        box(plain(0xf0c060, .15, 240, .0008, .3, "amber glass"), x, y - .002, .532, .35, .135, .012, .003)
        for i in range(-1, 2):
            rod(zinc, (x + i * .1, y - .088, .52), (x + i * .1, y + .086, .52), .0036, n=6)
        for i in (-1, 1):
            bolt(dark, x + i * .195, y + .082, .533, .006, "z", -.006)
            bolt(dark, x + i * .195, y - .082, .533, .006, "z", -.006)
        tube(rubber, bend([(x - .15 * s, y + .05, .70), (x - .15 * s, y + .05, .77), (x - .16 * s, y + .05, .86)], 3), .008, 6)


def MinnowWindlass():
    """Anchor windlass, chain and bow roller on the Tin Minnow's foredeck. Boat metres. Nothing is higher than 1.365, so the helmsman sees over it."""
    tin, dark, zinc = alloy(), steel(None, .6, .8), steel(None, .35, .5, True)
    coat, grey = steel(0x2f4b57, .5, 1.0, name="windlass"), steel(0x5a6468, .4, .7, name="casing")
    chain = steel(None, .85, 1.3, name="chain")
    red = steel(STOP, .4, .8, name="stop")
    z, axle = 6.22, 1.16                                                                      # of the drums' shaft
    box(coat, 0, .952, z, .80, .02, .66, .006)
    for i in (-1, 1):
        for k in (-1, 0, 1):
            bolt(dark, i * .365, .962, z + k * .28, .014, "y", .013)
    for s in (-1, 1):                                                                         # cast side frames
        shape = [(z - .20, .962), (z + .20, .962), (z + .12, 1.10)] + [(z + .098 * math.cos(math.radians(a)), axle + .098 * math.sin(math.radians(a))) for a in range(0, 181, 20)] + [(z - .12, 1.10)]
        slab(coat, [(s * .20, y, q) for q, y in shape], (s * .035, 0, 0))
        turned(dark, (s * .235, axle, z), [(.06, 0), (.06, s * .012), (.045, s * .014)], 20, "x")
        turned(tin, (s * .25, axle, z), [(.20, 0), (.20, s * .012), (.125, s * .03), (.112, s * .06), (.112, s * .115), (.135, s * .145), (.17, s * .155), (.17, s * .165), (.05, s * .165), (.05, s * .18), (0, s * .182)], 36, "x")   # rope drums
        for i in range(8):                                                                    # whelps that grip the rope
            t = i * math.tau / 8
            box(tin, s * .332, axle + .113 * math.sin(t), z + .113 * math.cos(t), .06, .02, .022, .003, (-math.degrees(t) + 90, "x"))
    turned(dark, (-.42, axle, z), [(.032, 0), (.032, .84)], 16, "x")
    turned(tin, (-.075, axle, z), [(.165, 0), (.165, .02), (.115, .05), (.105, .075), (.115, .10), (.165, .13), (.165, .15)], 32, "x")     # chain wheel
    for i in range(6):
        t = i * math.tau / 6
        for s in (-1, 1):
            box(tin, s * .042, axle + .125 * math.sin(t), z + .125 * math.cos(t), .026, .045, .05, .006, (-math.degrees(t), "x"))
    turned(grey, (.095, axle - .0, z), [(.12, 0), (.12, .06), (.10, .075), (.05, .085)], 28, "x")                                          # gearbox and motor
    box(grey, 0, 1.035, z - .20, .34, .145, .17, .02)
    turned(grey, (-.16, 1.045, z - .265), [(0, 0), (.06, .003), (.072, .02), (.072, .30), (.06, .317), (0, .32)], 26, "x")
    for i in range(10):
        ring(grey, (-.11 + .025 * i, 1.045, z - .265), .073, .004, "x", 26, 5)
    # Brake lever and its band
    tube(red, bend([(-.13, 1.22, z - .09), (-.13, 1.29, z - .13), (-.13, 1.335, z - .22), (-.13, 1.345, z - .30)], 3), .011, 9)
    turned(plain(0x17191a, .6, 60, .0006, .4), (-.13, 1.346, z - .36), [(0, 0), (.014, .004), (.016, .02), (.016, .09), (.012, .096)], 12, "z")
    ring(dark, (-.13, axle, z), .137, .012, "x", 30, 6)
    # Bow roller: two cheeks on a bed, roller and keeper pin
    box(tin, 0, 1.0, 6.99, .30, .025, 1.06, .006)
    for s in (-1, 1):
        box(tin, s * .137, .965, 6.98, .022, .09, 1.02, .004)
        cheek = [(6.98, 1.01), (7.53, .98), (7.545, 1.09), (7.50, 1.185), (7.42, 1.20), (7.20, 1.115), (6.98, 1.04)]
        slab(tin, [(s * .118, y, q) for q, y in cheek], (s * .02, 0, 0))
        turned(dark, (s * .138, 1.09, 7.43), [(.034, 0), (.034, s * .009), (.018, s * .011), (.018, s * .026), (0, s * .028)], 6, "x", False)
        turned(dark, (s * .138, 1.165, 7.46), [(.018, 0), (.018, s * .012), (0, s * .013)], 12, "x")
        for q in (6.60, 6.85, 7.1):
            bolt(dark, s * .10, 1.012, q, .011, "y", .010)
    turned(plain(0x1b1f21, .55, 40, .0008, .45, "roller"), (-.112, 1.09, 7.43), [(.030, 0), (.074, .004), (.072, .04), (.045, .085), (.040, .112), (.045, .139), (.072, .184), (.074, .22), (.030, .224)], 28, "x")
    rod(dark, (-.15, 1.165, 7.46), (.15, 1.165, 7.46), .010, n=10)
    # Chain from the wheel to the roller, with the pawl that takes its load
    def link(c, turn, tilt):
        """One chain link. c: its middle. turn: quarter turn about the chain's run. tilt: radians that the run drops forward."""
        pts = []
        for i in range(10):
            t = i * math.tau / 10
            run, wide = .036 * math.cos(t) * (1.25 if abs(math.cos(t)) > .3 else 1), .022 * math.sin(t)
            side, up = (wide, 0) if turn else (0, wide)
            pts.append((c[0] + side, c[1] + up * math.cos(tilt) - run * math.sin(tilt), c[2] + run * math.cos(tilt) + up * math.sin(tilt)))
        tube(chain, pts, .0085, 6, True)
    way = [(0, 1.29, 6.17), (0, 1.29, 6.24), (0, 1.262, 6.32), (0, 1.20, 6.47), (0, 1.115, 6.72), (0, 1.075, 6.95), (0, 1.085, 7.2), (0, 1.142, 7.42), (0, 1.09, 7.512), (0, .98, 7.53)]
    gone, step, i = 0.0, .056, 0                                                              # metres since the last link, metres from link to link, links so far
    for a, b in zip(way, way[1:]):
        long = (Vector(b) - Vector(a)).length
        while gone <= long:
            link(mix(a, b, gone / long), i % 2, math.asin((a[1] - b[1]) / long) if b[2] >= a[2] else 0)
            gone, i = gone + step, i + 1
        gone -= long
    box(red, 0, 1.03, 6.68, .13, .04, .10, .006)
    for s in (-1, 1):
        slab(red, [(s * .035, 1.04, 6.63), (s * .035, 1.04, 6.73), (s * .035, 1.15, 6.70), (s * .035, 1.15, 6.67)], (s * .016, 0, 0))
    rod(dark, (-.06, 1.135, 6.685), (.06, 1.135, 6.685), .008, n=10)
    # Deck pipe where the chain goes below
    turned(zinc, (0, .955, z - .015), [(.09, 0), (.09, .02), (.06, .03), (.055, .012)], 24)


# What each boat's life ring says at the top and at the bottom, with the height of the capitals in metres.
RINGS = {"TinMinnow": (("TIN", .058), ("MINNOW", .037)), "BlueHeron": (("BLUE", .058), ("HERON", .044)), "Northbound": (("NORTHBOUND", .030),) * 2}


def MinnowRing():
    """The life ring, .83 across, facing +x with its name on both sides. Origin: its middle.

    RING, the boat in RINGS, is written into the script by build.py from the environment variable of that name. All boats share the shape, and differ only in the colour texture.

    HullBake turns it to face the bow, so that its ring lies in x and y like the plain one's.
    """
    r, thick = .345, .068                                                                     # middle radius, and half the thickness
    orange = plain(0xd8481c, .5, 13, .0009, .45, "ring orange")
    tape = plain(0xe7e4d8, .42, 30, .0005, .4, "ring white")
    line = cord(0xe3dcc6, .035)
    parts = []
    # Eight pieces in turn: four long orange ones and four short white bands.
    for q in range(4):
        for first, span, skin, n, fat in ((-28, 56, orange, 14, 1.0), (28, 34, tape, 8, 1.012)):
            pts, faces, m = [], [], 20
            for i in range(n + 1):
                t = math.radians(first + q * 90 + span * i / n)
                for k in range(m):
                    a = k * math.tau / m
                    d = r + thick * fat * math.cos(a) * 1.04
                    pts.append(at(thick * fat * math.sin(a) * .9, d * math.sin(t), d * math.cos(t)))
            for i in range(n):
                faces += [(i * m + k, i * m + (k + 1) % m, i * m + m + (k + 1) % m, i * m + m + k) for k in range(m)]
            faces += [tuple(range(m)), tuple(range(n * m, n * m + m))]
            thing = mesh("piece", pts, faces, skin, True)
            thing.data.set_sharp_from_angle(angle=math.radians(50))
            parts.append(thing)
    whole = parts
    for (text, high), y in zip(RINGS[RING], (r, -r + .004)):    # above, then below
        words(text, 0xf0ece0, whole, y, 0, high, 1.0, worn=.15, both=True)
    # Grab line, held at each white band and hanging slack between them
    out = r + thick + .012
    grip = [math.radians(45 + 90 * q) for q in range(4)]
    pts = []
    for q in range(4):
        for i in range(8):
            f = i / 8
            t = grip[q] + math.pi / 2 * f
            lift = out - .006 + .030 * math.sin(math.pi * f)
            pts.append((.012 * math.sin(f * 6.3), lift * math.sin(t), lift * math.cos(t)))
    tube(line, pts, .0088, 7, True)
    for t in grip:                                                                            # webbing loops sewn round ring and line
        pts, faces, m = [], [], 22
        for w in (-1, 1):
            u = t + w * .055
            for k in range(m):
                a = k * math.tau / m
                bulge = 1.05 + .16 * max(0, math.cos(a)) ** 8
                d = r + thick * bulge * math.cos(a) * 1.04
                pts.append(at(thick * 1.04 * math.sin(a) * .92, d * math.sin(u), d * math.cos(u)))
        faces = [(k, (k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)]
        mesh("strap", pts, faces, plain(0x22333b, .8, 260, .0006, .3, "webbing"), True)
