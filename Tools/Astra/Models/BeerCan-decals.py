"""Label of the invented Soggy Gull Lager (Tools/Astra/decal.py), printed twice round the can."""
from math import cos, pi, sin
TEAL, DARK, CREAM, WHITE, GREY, ORANGE = (22, 98, 102), (12, 52, 58), (226, 214, 180), (240, 238, 226), (120, 132, 136), (214, 120, 30)
AROUND = 2 * pi * .033


def oval(x, y, a, b, turn, colour, n=28):
    return ("shape", [(x + a * cos(t) * cos(turn) - b * sin(t) * sin(turn), y + a * cos(t) * sin(turn) + b * sin(t) * cos(turn))
                      for t in (2 * pi * k / n for k in range(n))], colour)


def gull(x, y, s):
    """A wet, sulking gull on a post, about 30 s tall."""
    p = lambda pts: [(x + a * s, y + b * s) for a, b in pts]
    line = lambda a, b, c, d, w, colour: ("line", x + a * s, y + b * s, x + c * s, y + d * s, w * s, colour)
    return [
        ("disc", x, y, 15.5 * s, CREAM), ("disc", x, y, 14.5 * s, TEAL),
        ("shape", p([(-3, -14), (3.6, -14), (3.2, -9), (-2.6, -9)]), DARK),                    # post
        line(-.6, -9, -.4, -5, .8, ORANGE), line(1.4, -9, 1.2, -5, .8, ORANGE),
        ("shape", p([(-12, -4.6), (-5, -3), (-4, .5), (-11, -3)]), DARK),                       # tail
        oval(x, y - 1.2 * s, 7.4 * s, 4.7 * s, .32, WHITE),                                    # body
        ("shape", p([(2, 1), (6.6, 1.5), (7.6, 6), (3.4, 6.5)]), WHITE),                        # neck
        oval(x + 5.7 * s, y + 6.6 * s, 3.5 * s, 3.1 * s, 0, WHITE),                            # head
        ("shape", p([(4.4, .6), (1.6, 2.6), (-3, 1.4), (-10.6, -3.6), (-3, -2.9), (2.6, -2.2)]), GREY),   # wing
        ("shape", p([(8.6, 7.4), (13, 5.6), (12.8, 4.6), (8.7, 5.3)]), ORANGE),                 # bill
        ("disc", x + 6.8 * s, y + 7.4 * s, .62 * s, DARK), line(5.4, 8.7, 8, 8.1, .6, DARK),    # eye and frown
        line(-7, 9, -7.6, 6.6, .8, CREAM), line(-1, 12, -1.6, 9.6, .8, CREAM), line(-10.6, 4, -11.2, 1.6, .8, CREAM), line(10.4, 0, 9.8, -2.4, .8, CREAM),
    ]


art = []
for y, h, c in ((.0365, .007, TEAL), (.0318, .0012, DARK), (-.0365, .007, TEAL), (-.0318, .0012, DARK)):
    art.append(("box", 0, y, AROUND, h, c))
for x in (-AROUND / 4, AROUND / 4):
    art += gull(x, .0125, .00108)
    art += [("text", "SOGGY GULL", x, -.0105, .0086, DARK), ("text", "LAGER", x, -.0193, .0072, TEAL),
            ("line", x - .026, -.0193, x - .0145, -.0193, .0008, TEAL), ("line", x + .0145, -.0193, x + .026, -.0193, .0008, TEAL),
            ("text", "BREWED IN THE RAIN", x, -.0268, .0034, DARK)]
for x in (0, AROUND / 2 - .004):
    art += [("text", "330 ML", x, .004, .0042, DARK), ("text", "4.8 % VOL", x, -.002, .0036, DARK)]
DECALS = [dict(name="Soggy Gull label", at=(0, 0, 0), right=(1, 0, 0), up=(0, 0, 1), size=(AROUND, .080), depth=.006, round=.033, wear=.22, art=art)]
