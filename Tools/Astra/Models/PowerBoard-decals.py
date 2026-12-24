"""Flat lettering and gauge scales for the switchboard (Tools/Astra/decal.py)."""
from math import cos, pi, sin
INK, RED, AMBER = (28, 30, 30), (150, 34, 26), (170, 112, 20)
DECALS = []


def label(words, x, z, w, h, tall, wear=.35):
    # the front looks to +Y, so the reader's right is -X
    DECALS.append(dict(name=words, at=(x, .0374, z), right=(-1, 0, 0), up=(0, 0, 1), size=(w, h), depth=.0035, wear=wear,
                       art=[("text", words, 0, 0, tall, INK)]))


def gauge(x, unit, steps, red_from, small):
    art, r = [], .130
    turn = lambda f: pi / 2 + (120 - 240 * f) * pi / 180         # the game turns the needle from 120 degrees left to 120 right
    for k in range(24):                                         # coloured warning band
        f0, f1 = red_from + (1 - red_from) * k / 24, red_from + (1 - red_from) * (k + 1) / 24
        art.append(("shape", [(q * cos(turn(f)), q * sin(turn(f))) for q, f in ((r - .010, f0), (r - .010, f1), (r + .001, f1), (r + .001, f0))], RED))
    marks = (len(steps) - 1) * small
    for k in range(marks + 1):
        a, big = turn(k / marks), k % small == 0
        q = r - (.018 if big else .009)
        art.append(("line", q * cos(a), q * sin(a), r * cos(a), r * sin(a), .0026 if big else .0013, INK))
    for k, words in enumerate(steps):
        a = turn(k / (len(steps) - 1))
        art.append(("text", str(words), (r - .035) * cos(a), (r - .032) * sin(a), .0125, INK))
    art.append(("text", unit, 0, -.052, .020, INK))
    DECALS.append(dict(name="gauge " + unit, at=(x, DIAL, .193), right=(-1, 0, 0), up=(0, 0, 1), size=(.29, .29), depth=.005, wear=.12, art=art))


DIAL = .036
label("BLUE HERON / AUXILIARY    MSB 06", 0, .480, .584, .049, .023)
for x, w in zip((.394, 0, -.394), ("DEMAND", "BUS LOAD", "BILGE")):
    label(w, x, -.033, .202, .032, .017)
for x, w in zip((.46, .23, 0, -.23, -.46), ("WINCH  2", "SORT  1", "CUT  2", "ICE  1", "PUMP  2")):
    label(w, x, -.085, .137, .020, .0115)
for x, w in zip((.5, .3, .1, -.1, -.3, -.5), ("PREVIEW", "PRIORITY", "PUMP", "RESET", "ISOLATE", "STOP")):
    label(w, x, -.420, .112, .017, .0098)
for x in (.46, .23, 0, -.23, -.46):
    DECALS.append(dict(name="TRIP", at=(x, .102, -.180), right=(-1, 0, 0), up=(0, 0, 1), size=(.096, .038), depth=.003, wear=.25,
                       art=[("text", "TRIP", 0, 0, .019, (226, 218, 200))]))
gauge(.394, "x 10 kW", range(9), .75, 2)
gauge(0, "x 10 kW", range(7), .8333, 5)
gauge(-.394, "%", (0, 25, 50, 75, 100), .75, 5)
