#!/usr/bin/env python3
"""The extra fish on the rods: their measurements and colours.

Usage: python3 Tools/Fish/species.py [Name ...]    (from the top folder of the repository, needs numpy, scipy and pillow)
Writes <Name>.bytes, <Name>Shoal.bytes, <Name>.png and <Name>-Normal.png to Assets/Minnow/Marine/Art, where FishBake reads them.
Leave the names out to make all of them. Guide, with the source of each look: Docs/More-Fish.md. Pictures: Tools/Fish/preview.py.
"""
import sys

import numpy as np

from fish import Fish, finish, make, mix, rgb, step


# Each painter gets the canvas and returns the body, the fins' colours from root to edge, a painter of marks on the fins or None, and
# the colours of the iris and of the skin round the eye.
def haddock(c):
    skin = c.shade((-1, "d9d7d2"), (-.35, "c9c8c6"), (.12, "a5a3a6"), (.55, "6a6570"), (.92, "3d3842"))
    skin = mix(skin, rgb("8d8390"), .18 * step(.2, .7, c.up) * c.blot(c.spot, .4, .8))
    thumb = np.hypot((c.x - .335) / .032, (c.up - .30 - .2 * (c.x - .33)) / .23)   # The black mark over the side fin.
    skin = mix(skin, rgb("23222a"), step(1.25, .55, thumb + .14 * c.spot) * .88)
    skin = finish(c, skin, 74, lambda x: .021 + .030 * np.exp(-((x - .27) / .13) ** 2), "17161c", .0032)
    return skin, ("6b6670", "57525c", "3a3640"), None, "b9b7b0", "8b8890"


def striped_bass(c):
    skin = c.shade((-1, "ecebe4"), (-.3, "d5d8d5"), (.2, "a9b2af"), (.6, "5f6f68"), (.93, "2b3835"))
    ink = np.zeros_like(c.x)
    for i, level in enumerate((.86, .66, .47, .28, .09, -.10, -.28)):   # Seven dark stripes along the scale rows.
        gap = np.abs(c.up - level - .02 * np.sin(c.x * 9 + i)) / .040
        gaps = step(-1.5, -.9, c.small * .5 + c.spot * .6 + .12 * np.sin(c.x * 95 + i * 2))
        ink = np.maximum(ink, np.exp(-gap ** 4) * gaps * step(.24, .29, c.x + .01 * i % .02) * (1 if i < 5 else step([.62, .50][i - 5] + .05, [.62, .50][i - 5], c.x)))
    skin = mix(skin, rgb("1d2523"), ink * .84)
    skin = finish(c, skin, 58)
    return skin, ("8d9692", "68736f", "4a5450"), None, "cbbf8d", "8f9a94"


def black_sea_bass(c):
    skin = c.shade((-1, "4c4f55"), (-.3, "3b4048"), (.2, "2a3038"), (.8, "1a1e25"))
    row = (c.turn / np.pi + .5) * 40 * .36
    part = c.x * 40 + .5 * (np.floor(row) % 2)
    pale = np.exp(-(np.hypot((part % 1 - .5) * .75, (row % 1 - .5) * 1.5) / .30) ** 2)      # Each scale has a pale middle, which draws faint lines.
    skin = mix(skin, rgb("8f9fae"), pale * (.30 + .16 * np.clip(c.spot + .6 * c.cloud, -1, 1)) * step(.24, .30, c.x) * step(1, .55, np.abs(c.up)))
    skin = mix(skin, rgb("3d5f86"), .5 * step(.24, .1, c.x) * c.blot(c.spot, .5, .7))
    skin = mix(skin, rgb("11141a"), .35 * c.blot(np.sin(c.x * 40) + .8 * c.cloud, .7, .9))
    skin = finish(c, skin, 40)

    def marks(kind, a, t, shade, cloud, noise):     # Rows of pale dashes along the back fin.
        if kind not in ("notch", "long"):
            return shade
        rows = np.exp(-(((t * 4.6) % 1 - .5) / .15) ** 2) * step(-.4, .3, np.sin(a * 110 + np.floor(t * 4.6) * 2))
        return mix(shade, rgb("a9b6bf"), rows * .75)
    return skin, ("2a2e35", "23272e", "5d6973"), marks, "9c5a34", "2c3138"


def redfish(c):
    skin = c.shade((-1, "efb7a2"), (-.45, "ea8a6c"), (.1, "de5437"), (.6, "c43a24"), (.95, "8f2a1e"))
    skin = mix(skin, rgb("7f2a22"), .42 * step(.1, .6, c.up) * c.blot(np.sin(c.x * 34 + 1) + .9 * c.cloud, .75, .8))
    skin = mix(skin, rgb("f6c4ae"), .22 * c.blot(c.small + c.spot * .5, 1.0, .6))
    dark = np.hypot((c.x - .285) / .022, (c.up - .33) / .16)
    skin = mix(skin, rgb("5c2320"), step(1.2, .5, dark + .1 * c.spot) * .6)
    skin = finish(c, skin, 62, lambda x: .115 - .16 * (x - .2), "f3a68c", .0028, "571a14", "5a1d18")
    return skin, ("d85a3e", "cd4a30", "a8341f"), None, "e0a23c", "c5583d"


def sculpin(c):
    base = c.shade((-1, "e4dfc8"), (-.52, "d6cda9"), (-.2, "a2905f"), (.35, "6f6038"), (.9, "4b4127"))
    bars = np.sin(c.x * 25.5 - 1.9 + .5 * c.cloud) + .55 * c.spot + .3 * c.small     # Four dark saddles across the back.
    skin = mix(base, rgb("2c2418"), .82 * c.blot(bars, .55, .5) * step(-.42, .05, c.up + .1 * c.spot))
    skin = mix(skin, rgb("cbb98a"), .5 * c.blot(c.small + .5 * c.spot, 1.25, .5) * step(-.4, .1, c.up))
    skin = finish(c, skin, 0, lambda x: .035 + .02 * (1 - x), "b8a878", .0032, "1f1a12", "3a2c20")

    def marks(kind, a, t, shade, cloud, noise):     # Dark bands across pale fins.
        band = np.sin(t * (17 if kind != "belly" else 9) + 1.2 * cloud + (a * 3 if kind == "notch" else 0))
        return mix(shade, rgb("35291a"), step(.05, .55, band) * .8)
    return skin, ("b7a66f", "b3a067", "a18d57"), marks, "c49a45", "6a5c38"


def wolffish(c):
    skin = c.shade((-1, "8b8d8e"), (-.4, "747a80"), (.2, "5b636d"), (.9, "3e4651"))
    wave = c.x * 74 + .55 * c.spot + .25 * np.sin(c.up * 5)
    bars = np.cos((c.x - .30) * 2 * np.pi / .062 + .8 * c.spot + .5 * np.sin(c.up * 4)) + .35 * c.cloud    # Nine to thirteen dark bars.
    skin = mix(skin, rgb("22262d"), .72 * c.blot(bars, .35, .5) * step(.20, .27, c.x) * step(-.75, -.2, c.up))
    skin = mix(skin, rgb("2b3036"), .45 * c.blot(c.spot + .5 * c.small, .95, .4))
    skin = mix(skin, rgb("9aa2a8"), .25 * c.blot(np.sin(wave) + c.small, 1.2, .5))
    skin = finish(c, skin, 0, None, gill="15181c", lips="4b3437")
    # Teeth: pale pegs that show in front of the shut mouth.
    mx = c.fish.mouth[0]
    way = np.clip(c.x / mx, 0, 1)
    sag = c.fish.mouth[1] * way ** 1.5 + .03 * np.sin(way * np.pi) - .02
    peg = np.abs(np.sin(c.x * np.pi / .0125)) ** .6 * step(.045, .036, c.x) * step(.002, .006, c.x)
    skin = mix(skin, rgb("e9dfc4"), peg * step(.11, .07, np.abs(c.up - sag + .02)))

    def marks(kind, a, t, shade, cloud, noise):     # The bars run on into the back fin.
        if kind != "long":
            return shade
        return mix(shade, rgb("20242a"), .7 * step(.1, .6, np.cos(a * 78 + cloud)))
    return skin, ("59616b", "525a64", "3c434c"), marks, "b0a070", "4d545d"


def cuckoo_wrasse(c):
    skin = c.shade((-1, "f5a23c"), (-.35, "f47b1f"), (.25, "ee6a1c"), (.8, "c4561f"))
    blue = np.zeros_like(c.x)                       # The male's blue: his head, and streaks from it to the tail.
    for level, start, end in ((.78, .16, .86), (.46, .16, .97), (.12, .15, .90), (-.24, .14, .42)):
        wander = level + .06 * np.sin(c.x * 15 + level * 9) + .035 * c.cloud
        wide = .115 * step(end + .05, end - .3, c.x) + .035
        blue = np.maximum(blue, step(1.25, .6, np.abs(c.up - wander) / wide + .16 * c.spot) * step(end + .02, end - .03, c.x))
    face = step(.31, .20, c.x + .035 * np.sin(c.up * 13) + .012 * c.spot) * step(-.72, -.45, c.up + .1 * c.cloud)
    veins = .5 + .5 * np.sin(c.x * 74 + c.up * 13 + 1.4 * c.spot)
    blue = np.maximum(blue, face * (1 - .55 * step(.62, .9, veins)))
    paint = mix(np.broadcast_to(rgb("1f49b8"), skin.shape), rgb("2f8fe0"), .5 + .4 * c.spot)
    skin = skin + (paint - skin) * (blue * .93)[..., None]
    skin = finish(c, skin, 46, None, gill="152a5c", lips="6a3020")

    def marks(kind, a, t, shade, cloud, noise):     # Orange fins with a blue edge, and a blue patch in front.
        rim = step(.72, .88, t)
        if kind == "notch":
            rim = np.maximum(rim, step(.30, .16, a + .05 * cloud) * step(.15, .35, t))
        return mix(shade, rgb("2a5fd0"), rim * (.9 if kind != "side" else .3))
    return skin, ("ee7a26", "f28a2c", "f0a03a"), marks, "d6562c", "2b58b8"


def black_rockfish(c):
    skin = c.shade((-1, "a5a8a8"), (-.55, "7c8387"), (-.1, "474f56"), (.4, "272e35"), (.9, "15191f"))
    skin = mix(skin, rgb("0e1217"), .55 * c.blot(c.spot + .7 * c.cloud, .35, .6) * step(-.3, .3, c.up))
    skin = mix(skin, rgb("7f8a91"), .30 * c.blot(c.small + .3 * c.cloud, .75, .6) * step(.95, .3, np.abs(c.up)))
    skin = finish(c, skin, 60, lambda x: .105 - .13 * (x - .2), "808a90", .0024)

    def marks(kind, a, t, shade, cloud, noise):     # Black spots on the skin of the back fin.
        return mix(shade, rgb("0c0f13"), .7 * step(.5, 1., noise(9)[:t.shape[0], :t.shape[1]])) if kind == "notch" else shade
    return skin, ("3c434a", "2b3137", "15181d"), marks, "a98a4a", "2b3238"


def kelp_greenling(c):
    skin = c.shade((-1, "cfc7b0"), (-.4, "a7a08a"), (.1, "7d786a"), (.6, "5c564c"), (.95, "403b36"))
    skin = mix(skin, rgb("4a4038"), .5 * c.blot(np.sin(c.x * 37) + .9 * c.cloud, .6, .8) * step(-.4, .2, c.up))
    cell = (c.x * 36, (c.up + 1) * 5.2)             # The male's blue spots, each ringed with rust, on the front half.
    odd = np.floor(cell[1]) % 2
    u, v = (cell[0] + .5 * odd) % 1 - .5, cell[1] % 1 - .5
    key = np.sin((np.floor(cell[0] + .5 * odd) * 12.9898 + np.floor(cell[1]) * 78.233)) * 43758.5453 % 1
    gap = np.hypot(u - .3 * (key - .5), v - .3 * ((key * 7) % 1 - .5)) / (.23 + .14 * key) + .06 * c.small
    front = step(.60, .40, c.x + .05 * c.cloud) * step(.045, .07, c.x) * step(.93, .8, np.abs(c.up)) * (key > .22)
    skin = mix(skin, rgb("6e3a22"), step(1.65, 1.2, gap) * front * .85)
    skin = mix(skin, rgb("4fb4e6"), step(1.05, .72, gap) * front * .95)
    skin = finish(c, skin, 84, lambda x: .052 - .04 * (x - .2), "a39c88", .0022)

    def marks(kind, a, t, shade, cloud, noise):
        return mix(shade, rgb("3b352d"), .6 * step(.1, .7, np.sin(a * 30 + t * 5 + 1.5 * cloud)))
    return skin, ("8a8068", "7a705a", "a38c58"), marks, "b07a3a", "6b6254"


def atka_mackerel(c):
    skin = c.shade((-1, "e8dda6"), (-.4, "dcc566"), (.2, "c2a02c"), (.75, "8f7422"), (.95, "4d431d"))
    wave = (c.x - .27) / .118 * 2 * np.pi           # Six broad black bars.
    bars = np.cos(wave + .35 * c.cloud + .3 * c.up) + .22 * c.spot
    skin = mix(skin, rgb("1b1a17"), .95 * c.blot(bars, .02, .34) * step(.2, .245, c.x) * step(-.62, -.34, c.up + .06 * c.spot))
    skin = mix(skin, rgb("4c4320"), step(.27, .12, c.x) * step(-.1, .6, c.up + .1 * c.cloud) * .8)
    skin = finish(c, skin, 88)

    def marks(kind, a, t, shade, cloud, noise):     # The front back fin is banded with black, as the body under it.
        if kind == "notch" or kind == "long":
            return mix(shade, rgb("1a1916"), .85 * step(.0, .5, np.cos(a * 22 + .5 * cloud) + .6 * step(.7, 1, t)))
        return shade
    return skin, ("8d7a34", "4e4526", "1f1d18"), marks, "d7bb5e", "6f6028"


def lingcod(c):
    skin = c.shade((-1, "d4cfb6"), (-.5, "b8ae88"), (0, "8a7d55"), (.5, "655a3c"), (.95, "443d2b"))
    skin = mix(skin, rgb("332a1c"), .78 * c.blot(c.cloud + .45 * c.spot + .15 * c.small, .45, .28) * step(-.55, -.05, c.up))
    skin = mix(skin, rgb("a8743a"), .6 * c.blot(c.spot + .3 * c.small, 1.0, .35) * step(-.4, .1, c.up))
    skin = mix(skin, rgb("57825f"), .22 * step(.2, .8, c.wide))
    skin = finish(c, skin, 100, lambda x: .040 - .02 * (x - .2), "cfc6a2", .0024)

    def marks(kind, a, t, shade, cloud, noise):
        return mix(shade, rgb("32291b"), .7 * step(.1, .6, np.sin(a * 26 + t * 9 + 1.8 * cloud)))
    return skin, ("91835a", "7f7150", "6b5f42"), marks, "c8a24a", "5e5439"


def irish_lord(c):
    skin = c.shade((-1, "efe3b4"), (-.5, "e2c25c"), (0, "c99a2e"), (.5, "a06f24"), (.95, "70491d"))
    skin = mix(skin, rgb("5b3216"), .85 * c.blot(np.sin(c.x * 24 - 1.4) + .75 * c.cloud + .4 * c.spot, .5, .35) * step(-.45, .0, c.up))
    skin = mix(skin, rgb("b5451f"), .55 * c.blot(c.spot + .5 * c.cloud, .7, .5))
    skin = mix(skin, rgb("f3dc8c"), .7 * c.blot(c.small + .5 * c.spot, 1.3, .35))
    skin = finish(c, skin, 0, lambda x: .045 + .01 * (1 - x), "f0dc9a", .0030, "2f1c0e", "c98a2a")

    def marks(kind, a, t, shade, cloud, noise):
        return mix(shade, rgb("6a3a16"), .8 * step(.05, .5, np.sin(t * (15 if kind != "belly" else 8) + a * 2 + 1.3 * cloud)))
    return skin, ("d0a53c", "d9b24a", "e2c566"), marks, "e0902c", "9a6b26"


# body: place, height, depth, half width. fins: kind, start, end, height, lean, on the back, spines. See fish.Fish.
SPECIES = {
    "Haddock": Fish(
        [(0, .006, .010, .006), (.03, .026, .026, .018), (.09, .055, .048, .034), (.17, .090, .073, .046), (.27, .114, .092, .053),
         (.38, .110, .094, .051), (.52, .084, .074, .039), (.67, .053, .047, .026), (.80, .028, .026, .014), (.88, .022, .021, .008)],
        [("triangle", .265, .405, .118, .040, True, 0), ("triangle", .425, .625, .062, .050, True, 0), ("triangle", .650, .800, .050, .040, True, 0),
         ("triangle", .455, .640, .058, .045, False, 0), ("triangle", .655, .800, .046, .036, False, 0)],
        (.865, .108, .055, .0), (.262, .02, .012, .118, 6, 16), (.215, -.86, .008, .070, 48, 18),
        (.098, .42, .0215), haddock, 11, mouth=(.062, -.36), gill=.225),
    "StripedBass": Fish(
        [(0, .006, .010, .006), (.03, .025, .030, .017), (.09, .053, .054, .036), (.18, .092, .082, .052), (.29, .121, .103, .062),
         (.42, .121, .104, .061), (.56, .098, .083, .050), (.70, .064, .055, .032), (.81, .038, .036, .017), (.885, .035, .034, .010)],
        [("arch", .330, .500, .082, .030, True, 9), ("triangle", .525, .690, .078, .050, True, 0), ("triangle", .585, .710, .076, .050, False, 0)],
        (.868, .118, .055, .0), (.262, -.18, .011, .105, 14, 16), (.285, -.93, .009, .085, 32, 14),
        (.092, .36, .0150), striped_bass, 23, mouth=(.092, -.30), gill=.245, lip=.010),
    "BlackSeaBass": Fish(
        [(0, .008, .012, .007), (.03, .035, .034, .020), (.09, .083, .066, .040), (.18, .135, .097, .057), (.28, .163, .121, .064),
         (.40, .154, .125, .061), (.54, .120, .104, .048), (.67, .082, .075, .032), (.77, .056, .054, .018), (.83, .053, .052, .011)],
        [("notch", .265, .725, .092, .050, True, 10), ("triangle", .525, .690, .085, .060, False, 0)],
        (.815, .100, .0, .035), (.290, -.12, .014, .165, 12, 15), (.290, -.93, .011, .125, 30, 15),
        (.105, .47, .0200), black_sea_bass, 31, mouth=(.100, -.26), gill=.285, lip=.008),
    "Redfish": Fish(
        [(0, .008, .016, .008), (.03, .038, .044, .022), (.09, .088, .080, .042), (.18, .138, .112, .058), (.29, .160, .133, .064),
         (.41, .146, .130, .060), (.55, .108, .102, .046), (.68, .070, .068, .030), (.78, .045, .044, .016), (.85, .041, .040, .010)],
        [("notch", .235, .735, .090, .038, True, 14), ("triangle", .545, .690, .092, .052, False, 3)],
        (.835, .098, .030, .0), (.285, -.18, .015, .160, 16, 17), (.300, -.92, .011, .115, 30, 15),
        (.118, .52, .0350), redfish, 43, mouth=(.105, -.22), gill=.285, lip=.014),
    "Sculpin": Fish(
        [(0, .012, .014, .014), (.03, .040, .034, .045), (.09, .080, .052, .080), (.17, .106, .066, .098), (.27, .108, .080, .094),
         (.37, .098, .082, .074), (.50, .077, .064, .050), (.65, .053, .043, .031), (.78, .034, .029, .017), (.85, .030, .026, .009)],
        [("arch", .275, .470, .092, .022, True, 9), ("long", .490, .770, .088, .034, True, 14), ("long", .515, .770, .064, .036, False, 13)],
        (.835, .072, .0, .040), (.285, -.42, .030, .215, 12, 42), (.255, -.90, .009, .125, 26, 16),
        (.112, .74, .0205), sculpin, 53, mouth=(.110, -.24), gill=.275, bulge=.8),
    "Wolffish": Fish(
        [(0, .026, .034, .022), (.02, .052, .056, .038), (.06, .083, .076, .055), (.12, .098, .086, .062), (.20, .098, .090, .060),
         (.32, .091, .089, .054), (.48, .076, .072, .043), (.65, .055, .051, .030), (.82, .034, .031, .017), (.935, .017, .016, .007)],
        [("long", .160, .930, .066, .020, True, 0), ("long", .430, .925, .044, .016, False, 0)],
        (.920, .038, .0, .030), (.215, -.50, .027, .135, 14, 34), (.165, -.96, .003, .010, 40, 10),
        (.058, .62, .0135), wolffish, 61, mouth=(.075, -.22), gill=.205, lip=.0),
    "CuckooWrasse": Fish(
        [(0, .010, .010, .007), (.03, .031, .029, .018), (.09, .066, .056, .034), (.18, .102, .085, .049), (.29, .122, .107, .056),
         (.42, .122, .110, .055), (.56, .104, .094, .046), (.69, .077, .070, .032), (.79, .055, .052, .018), (.86, .051, .050, .010)],
        [("long", .270, .800, .070, .026, True, 17), ("long", .545, .795, .064, .026, False, 0)],
        (.845, .083, .0, .030), (.262, -.18, .014, .120, 10, 16), (.275, -.92, .009, .090, 28, 14),
        (.112, .52, .0150), cuckoo_wrasse, 71, mouth=(.052, -.20), gill=.240),
    "BlackRockfish": Fish(
        [(0, .008, .014, .008), (.03, .034, .038, .022), (.09, .079, .070, .043), (.18, .126, .103, .060), (.30, .150, .125, .068),
         (.43, .140, .124, .064), (.57, .106, .099, .049), (.70, .068, .065, .031), (.79, .046, .045, .017), (.86, .043, .042, .010)],
        [("notch", .250, .745, .078, .036, True, 13), ("triangle", .550, .700, .080, .050, False, 3)],
        (.845, .098, .022, .0), (.285, -.20, .015, .150, 16, 17), (.300, -.92, .011, .115, 30, 15),
        (.110, .47, .0250), black_rockfish, 83, mouth=(.108, -.28), gill=.275, lip=.010),
    "KelpGreenling": Fish(
        [(0, .008, .010, .007), (.03, .029, .027, .017), (.09, .061, .051, .033), (.18, .091, .077, .047), (.30, .108, .098, .054),
         (.44, .106, .098, .052), (.58, .087, .081, .042), (.72, .059, .054, .027), (.82, .038, .036, .014), (.885, .034, .033, .009)],
        [("notch", .235, .800, .070, .028, True, 21), ("long", .465, .800, .052, .024, False, 0)],
        (.870, .080, .008, .010), (.255, -.32, .022, .135, 14, 18), (.275, -.93, .009, .100, 28, 14),
        (.092, .55, .0160), kelp_greenling, 97, mouth=(.055, -.22), gill=.225),
    "AtkaMackerel": Fish(
        [(0, .006, .008, .006), (.03, .023, .022, .015), (.09, .050, .045, .031), (.18, .080, .075, .046), (.31, .102, .098, .056),
         (.45, .102, .099, .054), (.59, .080, .078, .041), (.72, .051, .049, .025), (.82, .028, .027, .012), (.88, .023, .022, .008)],
        [("long", .225, .800, .062, .030, True, 20), ("long", .440, .795, .048, .026, False, 0)],
        (.862, .115, .060, .0), (.240, -.25, .020, .125, 12, 16), (.262, -.93, .009, .085, 28, 14),
        (.080, .45, .0135), atka_mackerel, 101, mouth=(.050, -.25), gill=.210),
    "Lingcod": Fish(
        [(0, .008, .014, .012), (.03, .026, .030, .028), (.09, .050, .049, .046), (.18, .074, .066, .057), (.29, .086, .080, .060),
         (.43, .083, .081, .054), (.58, .067, .065, .042), (.72, .046, .044, .027), (.82, .030, .029, .014), (.89, .027, .026, .008)],
        [("notch", .235, .815, .066, .026, True, 25), ("long", .525, .805, .046, .024, False, 0)],
        (.875, .073, .006, .008), (.270, -.42, .024, .115, 14, 24), (.265, -.93, .009, .095, 26, 14),
        (.092, .62, .0140), lingcod, 113, mouth=(.122, -.26), gill=.265, lip=.014),
    "IrishLord": Fish(
        [(0, .012, .014, .013), (.03, .046, .037, .040), (.09, .096, .059, .072), (.17, .128, .077, .090), (.27, .131, .092, .088),
         (.38, .116, .092, .070), (.51, .088, .072, .048), (.66, .058, .047, .030), (.78, .037, .031, .017), (.85, .033, .029, .009)],
        [("notch", .235, .500, .088, .024, True, 10), ("long", .510, .785, .092, .034, True, 16), ("long", .520, .775, .060, .034, False, 13)],
        (.835, .076, .0, .035), (.285, -.42, .030, .200, 12, 40), (.255, -.90, .009, .115, 26, 16),
        (.115, .78, .0240), irish_lord, 127, mouth=(.105, -.24), gill=.275, bulge=.85),
}

if __name__ == "__main__":
    for name in sys.argv[1:] or SPECIES:
        make(name, SPECIES[name])
