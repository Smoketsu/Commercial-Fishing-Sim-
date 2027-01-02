"""The Blue Heron's name, port and deck signs, and the paint on her deck and wheelhouse floor, for signs.py. See heron_signs.py for the axes and the meaning of every value.

grid: (across, down), into how many squares a card on a curved surface is divided. px: picture points per metre.
lift: metres in front of the surface.
"""
ROOMS = ["HeronHull", "HeronWheelhouse", "HeronGantry", "HeronHelm"]
AFT, FORE, PORT, STAR, DOWN = (0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, -1)
CREAM, SOOT = (236, 230, 208), (38, 48, 56)


def on(kind, text, at, way, w, h, **more):
    """One sign. at: a clear spot in front of it. way: direction to look from there."""
    return dict(kind=kind, text=text, at=at, way=way, w=w, h=h, **more)


SIGNS = [
    # Stern: name and home port between the rubbing strakes
    on("letters", ["BLUE HERON"], (.66, 3, -.25), FORE, 1.70, .20, tone=CREAM, px=560),
    on("letters", ["GULL INLET"], (.66, 3, -.415), FORE, .80, .09, tone=CREAM),
    # Aft face of the wheelhouse
    on("sign", ["DANGER", "WIRES UNDER LOAD", "STAND CLEAR OF", "WINCH AND NET"], (1.30, -9, 1.44), FORE, .50, .38, tone=RED),
    on("sign", ["NOTICE", "LIFE JACKETS MUST BE", "WORN ON DECK"], (1.30, -9, .62), FORE, .44, .30, tone=BLUE, head=.36),
    # Crane post, exhaust stack and life rafts
    on("stencil", ["SWL 1000 KG"], (2.87, -4.6, 1.72), FORE, .44, .10, tone=SOOT, grid=(12, 1)),
    on("sign", ["DANGER", "OVERHEAD LOAD"], (2.87, -4.6, 1.42), FORE, .36, .24, tone=RED, head=.5, grid=(12, 1)),
    # Bulwarks, inboard side
    on("plate", ["MAN OVERBOARD", "1  Throw a ring", "2  Point and keep pointing", "3  Shout to the wheelhouse"], (-1.5, -5.15, .56), STAR, .44, .28, tone=RED, head=.30, left=True),
    on("sign", ["CAUTION", "SLIPPERY DECK"], (-1.5, -3.53, .56), STAR, .34, .22, tone=YELLOW, head=.5),
]
for side in (1, -1):                                          # port, then starboard
    look = (-side, 0, 0)
    SIGNS += [
        on("letters", ["BLUE HERON"], (side * 8, -15.7, .77), look, 2.30, .40, tone=CREAM, px=420, grid=(32, 6), lift=.006),
        on("letters", ["BH 014"], (side * 8, -6.94, .55), look, .92, .22, tone=CREAM, px=560, grid=(8, 2), lift=.004),
        on("stencil", ["LIFE RAFT", "6 PERSONS"], (side * 3, -14.07, 3.82), look, .19, .11, tone=RED, grid=(1, 8)),
    ]


def mark(shape, starboard, forward, w, h, tone, high=0, **more):
    """Paint on a floor. shape: line, dash or arrow. starboard, forward: its middle, metres from the transom's middle. w: across the ship, h: along her.
    high: height of the floor above the deck."""
    SIGNS.append(on("mark", [shape], (-starboard, -forward, high + .05), DOWN, w, h, tone=tone, px=300, lift=.004, wear=.6, **more))


GOLD, YELLOW_PAINT, PALE = (231, 185, 95), (226, 160, 44), (212, 208, 190)
# Two rows of dashes along the starboard walkway, .91 m apart.
for x, left_out in ((2.02, (2, 3)), (3.14, (0,))):            # the frame of the ladder hatch and the foot of the exhaust stack are in the way
    for i in range(11):
        if i not in left_out:
            mark("dash", x, 1 + .91 * i, .68, .05, GOLD, turn=90)
for z in (3.275, 4.555, 7.875):                               # way aft, between the gratings
    mark("arrow", 2.58, z, .334, .234, PALE, arm=.07)


def frame(x, z, w, h, wide, high=0):
    """Yellow lines round a ladder hatch. x, z: its middle. w, h: between the middles of opposite lines. wide: of one line."""
    for side in (-1, 1):
        mark("line", x + side * w / 2, z, h + wide, wide, YELLOW_PAINT, high, turn=90)
        mark("line", x, z + side * h / 2, w - wide, wide, YELLOW_PAINT, high)


frame(1.57, 3.45, .90, 1.16, .05)                             # on deck. Its starboard line lies in the inner row of dashes.
frame(-1.48, 13.40, .70, .898, .047, 1.05)                    # in the wheelhouse
