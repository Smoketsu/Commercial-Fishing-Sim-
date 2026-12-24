"""The Northbound's name, port and deck signs, for signs.py. See heron_signs.py for the axes and the meaning of every value, heron_hull_signs.py for grid, px and lift.

She has no old lettering of her own once the new hull and foredeck are aboard. The boards on her house are left as they were.
"""
ROOMS = ["NorthboundHull", "NorthboundForedeck", "NorthboundHouse", "NorthboundDeck"]
AFT, FORE = (0, 1, 0), (0, -1, 0)
CREAM, NAVY, PINE = (240, 229, 200), (20, 41, 54), (12, 70, 60)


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
