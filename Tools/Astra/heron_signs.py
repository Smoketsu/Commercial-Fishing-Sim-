"""The Blue Heron's signs below deck, for signs.py. Metres in the boat's Blender axes: x to port, y to the stern, z up, deck at 0.

kind: sign, plate, label, dial, letters, stencil, pipe, paper or chalk. text: its lines. w, h: size. at: a clear spot in front of the wall. way: direction to look
from there. tone: main colour. head: share of the height for the first line. turn: clockwise turn, degrees. wear: 0 new, 1 very old.
"""
ROOMS = ["HeronHold", "HeronEngine"]
AFT, FORE, PORT, STAR = (0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0)
SOOT, GREASE = (38, 48, 56), (52, 66, 120)


def aft(kind, text, x, z, w, h, y=-2.5, **more):
    """A sign on a wall behind you when you face the bow."""
    return dict(kind=kind, text=text, at=(x, y, z), way=AFT, w=w, h=h, **more)


def fore(kind, text, x, z, w, h, y=-5.7, **more):
    return dict(kind=kind, text=text, at=(x, y, z), way=FORE, w=w, h=h, **more)


def port(kind, text, y, z, w, h, x=1.0, **more):
    return dict(kind=kind, text=text, at=(x, y, z), way=PORT, w=w, h=h, **more)


def star(kind, text, y, z, w, h, x=-1.0, **more):
    return dict(kind=kind, text=text, at=(x, y, z), way=STAR, w=w, h=h, **more)


SIGNS = [
    # Engine room, aft wall
    aft("sign", ["DANGER", "ROTATING SHAFT", "KEEP HANDS AND", "CLOTHING CLEAR"], 0, -1.16, .42, .32, tone=RED),
    aft("plate", ["DISCHARGE OF OIL PROHIBITED", "Federal law forbids the discharge of oil", "or oily waste into the waters of the", "United States. Violators are subject to", "civil and criminal penalties."], -1.03, -.99, .46, .30, tone=BLUE, head=.27, wear=.6),
    aft("sign", ["DANGER", "NO SMOKING", "NO OPEN FLAME"], -1.89, -1.08, .32, .26, tone=RED, head=.38),
    aft("sign", ["CAUTION", "HEARING PROTECTION", "REQUIRED WHEN", "ENGINE IS RUNNING"], 1.03, -.99, .40, .31, tone=YELLOW),
    aft("paper", ["ENGINE HOURS", "oil 11,240", "filters 11,240", "impeller 10,900", "belts 11,015", "zincs - next haulout"], 1.03, -1.44, .21, .27, tone=INK),
    # Engine room, forward wall
    fore("plate", ["FISH HOLD"], 1.04, -.66, .46, .11, tone=GREEN),
    fore("sign", ["CAUTION", "HOLD MAY LACK OXYGEN", "VENTILATE AND TEST AIR", "BEFORE ENTERING"], 1.04, -1.0, .42, .31, tone=YELLOW),
    fore("plate", ["EMERGENCY STOP", "FOR ENGINE AND FUEL", "IS IN THE WHEELHOUSE"], -1.03, -.98, .40, .25, tone=RED, head=.42),
    # Engine room, port side: pump, day tank
    port("plate", ["FIRE AND BILGE PUMP", "1  Open suction valve", "2  Open one discharge only", "3  Start pump, check pressure", "4  Shut all valves when done"], -2.80, -1.03, .40, .30, tone=RED, head=.28, left=True),
    port("pipe", ["SEA WATER"], -3.648, -.866, .30, .085, tone=GREEN, turn=90, grid=(6, 10)),
    port("pipe", ["BILGE"], -2.285, -1.12, .28, .08, tone=(60, 62, 64), turn=-90, grid=(6, 10)),
    port("stencil", ["DIESEL DAY TANK", "240 US GAL"], -4.80, -.85, .52, .15, tone=(226, 222, 206)),
    port("sign", ["WARNING", "EYE PROTECTION", "REQUIRED"], -5.95, -1.05, .32, .25, tone=ORANGE, head=.38),
    # Engine room, starboard side: switchboard and ladder
    star("sign", ["DANGER", "HIGH VOLTAGE", "AUTHORIZED CREW ONLY"], -4.63, -.98, .40, .29, tone=RED, head=.38),
    star("plate", ["LOCK OUT AND TAG", "BEFORE SERVICE"], -4.63, -1.30, .30, .14, tone=BLUE, head=.54),
    star("plate", ["ESCAPE", "UP THE LADDER"], -3.86, -.86, .32, .20, tone=GREEN, head=.58),
    star("paper", ["CREW!", "Oily rags go in", "the steel can.", "Wipe up spills", "before you leave."], -2.68, -1.08, .22, .23, tone=INK),
    # Fish hold, aft and forward ends
    aft("plate", ["ENGINE ROOM"], 0, -.435, .50, .085, y=-6.9, tone=GREEN),
    aft("sign", ["CAUTION", "HOLD MAY LACK OXYGEN", "VENTILATE AND TEST AIR", "BEFORE ENTERING"], .78, -1.10, .30, .24, y=-6.9, tone=YELLOW),
    aft("paper", ["HOLD TEMP", "Mon  33", "Tue  33", "Wed  34", "Thu  33"], -.865, -.92, .17, .21, y=-6.9, tone=INK),
    fore("sign", ["CAUTION", "FANS START", "WITHOUT WARNING"], -1.03, -1.22, .38, .28, y=-13.9, tone=YELLOW, head=.38),
    fore("plate", ["KEEP FISH ON ICE", "Hold at 32 to 34 degrees F", "Shut the hatch behind you"], 1.28, -1.20, .44, .26, y=-13.9, tone=BLUE, head=.44),
    # Fish hold, sides
    port("stencil", ["STACK 4 BOXES HIGH", "NO MORE"], -12.55, -1.28, .86, .30, x=.9, tone=SOOT),
    port("sign", ["NOTICE", "ONE PERSON ON", "LADDER AT A TIME"], -13.66, -.92, .36, .27, x=.9, tone=BLUE, head=.36),
    star("plate", ["ICE EVERY LAYER", "Bottom, sides and top"], -12.80, -1.14, .46, .20, x=-.9, tone=BLUE, head=.60),
    star("sign", ["DANGER", "LOAD OVERHEAD", "STAND CLEAR OF HATCH"], -14.52, -1.14, .42, .30, x=-.9, tone=RED, head=.38),
    star("chalk", ["#14 cod", "#9 had", "#7 pol", "#3 cusk"], -13.65, -1.33, .80, .60, x=-.9, tone=GREASE),
]
# Fish chute, on its lip toward the aisle
SIGNS.append(star("label", ["LIFT · 25 KG"], -8.67, -.76, .56, .10, x=-.6, tone=(28, 30, 32), wear=.4))
# Switchboard, from left to right: panel meters in its empty rings, and the breakers' names under them. first, last, step, small steps; reading; coloured ranges
SIGNS.append(star("label", ["AUXILIARY"], -5.612, -.766, .70, .09, tone=(28, 30, 32), wear=.4))
OK, BAD = (40, 128, 70), (182, 40, 32)
for y, unit, note, scale, value, bands, breaker in (
        (-6.07, "V", "AC VOLTS", (0, 150, 30, 3), 119, [(110, 126, OK), (132, 150, BAD)], "MAIN"),
        (-5.86, "A", "AC AMPERES", (0, 100, 20, 4), 37, [(80, 100, BAD)], "BILGE PUMP"),
        (-5.65, "Hz", "FREQUENCY", (55, 65, 2, 4), 60.1, [(59, 61, OK)], "HOLD LIGHTS"),
        (-5.43, "V", "BATTERY", (20, 32, 2, 4), 27.3, [(24, 29, OK), (30, 32, BAD)], "REFRIG"),
        (-5.22, "A", "CHARGE", (0, 60, 10, 5), 14, [(50, 60, BAD)], "HYDRAULICS")):
    SIGNS.append(star("dial", [unit, note], y, -.908, .132, .132, scale=scale, value=value, bands=bands, px=2000, wear=.15))
    SIGNS.append(star("label", [breaker], y, -1.088, .098, .032, tone=(24, 25, 26), px=2400, wear=.3))
# The pens' name boards hang under the pipes, six on each side, counted from the stern as the crew's jobs name them.
for i, y in enumerate((-7.05, -7.85, -8.65, -9.45, -10.25, -11.05)):
    SIGNS.append(port("stencil", [f"P{i + 1}"], y, -.64, .20, .10, x=.9, tone=(236, 232, 214), wear=.35))
for i, y in enumerate((-6.91, -7.68, -9.75, -10.55, -11.35, -12.15)):
    SIGNS.append(star("stencil", [f"S{i + 1}"], y, -.64, .20, .10, x=-.9, tone=(236, 232, 214), wear=.35))
