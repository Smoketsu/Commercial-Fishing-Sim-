"""The Northbound's signs below deck, for signs.py. See heron_signs.py for the axes and the meaning of every value.

The boards with the names of the rooms, wells and racks say the same and hang in the same places as before.
"""
ROOMS = ["NorthboundColdHold", "NorthboundEngine", "NorthboundStairs", "NorthboundWells"]
AFT, FORE, PORT, STAR = (0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0)
NAVY, DEEP, PINE = (20, 41, 54), (16, 56, 74), (12, 70, 60)


def on(kind, text, at, way, w, h, **more):
    """One sign. at: a clear spot in front of it. way: direction to look from there."""
    return dict(kind=kind, text=text, at=at, way=way, w=w, h=h, **more)


SIGNS = [
    # Names of the rooms
    on("plate", ["EXIT  /  UP"], (-1.49, -10.6, -1.16), AFT, .90, .20, tone=PINE, px=480),
    on("plate", ["LIVE WELLS"], (0, -15.3, -.42), FORE, 1.10, .22, tone=PINE, px=480),
    on("plate", ["BOX HOLD"], (0, -16.2, -.42), AFT, 1.10, .22, tone=PINE, px=480),
    on("plate", ["SORT ROOM"], (.03, -19.6, -.42), FORE, 1.10, .22, tone=PINE, px=480),
    on("plate", ["LIVE WELLS"], (0, -20.5, -.42), AFT, 1.10, .22, tone=PINE, px=480),
    # Engine room, aft wall
    on("plate", ["DISCHARGE OF OIL PROHIBITED", "Federal law forbids the discharge of oil", "or oily waste into the waters of the", "United States. Violators are subject to", "civil and criminal penalties."], (2.52, -2.0, -1.10), AFT, .52, .34, tone=BLUE, head=.27, wear=.6),
    on("sign", ["DANGER", "NO SMOKING", "NO OPEN FLAME"], (-1.72, -2.0, -1.10), AFT, .38, .30, tone=RED, head=.38),
    # Engine room, forward wall
    on("sign", ["CAUTION", "HEARING PROTECTION", "REQUIRED WHEN", "ENGINES ARE RUNNING"], (1.55, -9.0, -1.05), FORE, .50, .38, tone=YELLOW),
    on("sign", ["DANGER", "ROTATING SHAFT", "KEEP HANDS AND", "CLOTHING CLEAR"], (-1.55, -9.0, -1.05), FORE, .50, .38, tone=RED),
    on("plate", ["ESCAPE", "UP THE LADDER"], (-.77, -9.0, -1.50), FORE, .32, .20, tone=GREEN, head=.58),
    # Engine room, starboard side: switchboard and pumps
    on("sign", ["DANGER", "HIGH VOLTAGE", "AUTHORIZED CREW ONLY"], (-1.4, -6.95, -1.74), STAR, .42, .30, tone=RED, head=.38),
    on("plate", ["LOCK OUT AND TAG", "BEFORE SERVICE"], (-1.4, -6.13, -1.74), STAR, .36, .17, tone=BLUE, head=.54),
    on("sign", ["DANGER", "HIGH VOLTAGE", "AUTHORIZED CREW ONLY"], (-1.4, -4.49, -1.74), STAR, .42, .30, tone=RED, head=.38),
    # Engine room, port side: generators and stair
    on("sign", ["WARNING", "GENERATORS START", "WITHOUT WARNING"], (1.4, -4.64, -1.10), PORT, .50, .36, tone=ORANGE, head=.38),
    on("sign", ["CAUTION", "MIND YOUR HEAD"], (1.4, -9.35, -1.15), PORT, .42, .27, tone=YELLOW, head=.5),
]
# Live wells: two on each side of the aisle, on the framed boards of the tanks
for name, side, y in (("LIVE  01", 1, -16.91), ("LIVE  02", 1, -18.83), ("LIVE  03", -1, -16.91), ("LIVE  04", -1, -18.83)):
    SIGNS.append(on("plate", [name], (side * .8, y, -2.12), (side, 0, 0), .74, .09, tone=DEEP, px=560))
# Cold hold: ten numbered shelves on each side, two high, in the holders of the boxes
for i, y in enumerate((-11.97, -12.71, -13.46, -14.21, -14.96)):
    for side, first in ((1, 1), (-1, 11)):
        for z, step in ((-2.36, 0), (-1.75, 5)):
            SIGNS.append(on("plate", [f"{first + i + step:02d}"], (side * 1.1, y, z), (side, 0, 0), .205, .082, tone=NAVY, px=1100))
