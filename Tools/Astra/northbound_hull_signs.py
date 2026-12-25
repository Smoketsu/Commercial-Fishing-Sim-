"""The Northbound's name, port, deck signs and painted deck marks, for signs.py. See heron_signs.py for the axes and the meaning of every value, heron_hull_signs.py for grid, px and lift.

She has no old lettering of her own once the new hull and foredeck are aboard. The boards on her house are left as they were.
"""
import math

ROOMS = ["NorthboundHull", "NorthboundForedeck", "NorthboundHouse", "NorthboundDeck", "NorthboundFloors"]
AFT, FORE = (0, 1, 0), (0, -1, 0)
CREAM, NAVY, PINE = (240, 229, 200), (20, 41, 54), (12, 70, 60)
DOWN = (0, 0, -1)
PALE, AMBER, TEAL, SAND = (214, 219, 206), (232, 172, 26), (6, 112, 92), (226, 205, 160)   # deck paint, in the colors of her first model


def on(kind, text, at, way, w, h, **more):
    """One sign. at: a clear spot in front of it. way: direction to look from there."""
    return dict(kind=kind, text=text, at=at, way=way, w=w, h=h, **more)


SIGNS = [
    # Stern: name and home port
    on("letters", ["NORTHBOUND"], (0, 3, -.33), FORE, 2.00, .30, tone=CREAM, px=480),
    on("letters", ["GULL INLET"], (0, 3, -.62), FORE, 1.00, .14, tone=CREAM),
    # Aft and forward walls of the house
    on("sign", ["NOTICE", "LIFE JACKETS MUST BE", "WORN ON DECK"], (1.55, 1.5, .82), FORE, .52, .36, tone=BLUE, head=.36),
    on("sign", ["CAUTION", "SLIPPERY DECK"], (-1.62, 1.5, .84), FORE, .46, .30, tone=YELLOW, head=.5),
    on("plate", ["HOLD"], (-2.86, -13, 1.54), AFT, .72, .20, tone=PINE),
    on("sign", ["DANGER", "OVERHEAD LOAD", "STAND CLEAR OF", "CRANE AND POTS"], (-1.72, -13, .60), AFT, .60, .46, tone=RED),
    on("sign", ["WARNING", "LINES RUN FAST", "NEVER STAND IN A LOOP"], (1.72, -13, .60), AFT, .60, .42, tone=ORANGE, head=.36),
    # Break of the foredeck, facing the working deck
    on("plate", ["BAIT STORE"], (-1.60, -23, 2.24), FORE, 1.10, .20, tone=NAVY),
    on("plate", ["SORT  /  DOWN"], (1.60, -23, 2.24), FORE, 1.10, .20, tone=NAVY),
    on("sign", ["DANGER", "WINDLASS AND CHAIN", "AUTHORIZED CREW ONLY"], (.30, -23, 1.84), FORE, .56, .38, tone=RED, head=.38),
    on("plate", ["MAN OVERBOARD", "1  Throw a ring", "2  Point and keep pointing", "3  Shout to the bridge"], (-3.10, -23, 1.45), FORE, .62, .40, tone=RED, head=.30, left=True),
]
for side in (1, -1):                                          # port, then starboard
    SIGNS += [
        # The bow turns in and leans out: one looks square at the middle of the name.
        on("letters", ["NORTHBOUND"], (side * 6.17, -33.86, 1.50), (-side * .807, .59, 0), 2.90, .46, tone=CREAM, px=340, grid=(32, 6), lift=.006),
        on("letters", ["NORTHBOUND"], (side * 8, -6.08, -.45), (-side, 0, 0), 3.00, .42, tone=CREAM, px=340, grid=(12, 3), lift=.004),
    ]


def mark(shape, starboard, forward, w, h, tone, **more):
    """Paint on the working deck. shape: line, dash or arrow. starboard, forward: its middle, metres from the transom's middle. w: across the ship, h: along her."""
    return on("mark", [shape], (-starboard, -forward, .02), DOWN, w, h, tone=tone, px=300, lift=.004, wear=.8, **more)


PIECES = 9                                                    # the line is cut in this many cards, each as long as the sheet allows
for i in range(PIECES):                                       # inner edge of the port walkway, 0.39 to 25.89; turned, because the sheet is wider than high
    long = 25.5 / PIECES                                      # length of one card, metres
    SIGNS.append(mark("line", -2.75, .39 + long * (i + .5), long, .05, TEAL, turn=90))
SIGNS += [mark("arrow", -3.55, 1 + 2.5 * i, .48, .34, PALE, arm=.10) for i in range(11)]   # way aft, along the port walkway
for i in range(17):                                           # quarter circle of 3.5 m round the pot launcher: stand clear
    a = math.radians(180 + 6.6625 * i)                        # direction from its middle, from starboard toward the bow
    SIGNS.append(mark("dash", 3.1 + 3.5 * math.cos(a), 20 + 3.5 * math.sin(a), .21, .05, AMBER, turn=-math.degrees(a) - 90))
SIGNS += [mark("dash", x, 21.44 + .33 * i, .214, .048, SAND, turn=90) for x in (.31, 1.25) for i in range(6)]   # both sides of the deck wash
