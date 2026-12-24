"""What the round gauges of the Northbound show. screens.py draws their faces from it, and models.py sets their needles."""

# Each gauge: words under the middle, unit, lowest and highest value, step between numbers, small marks between two numbers,
# where the needle stands, and the ends of the green and the red arc. None: no arc.
GAUGES = {
    "fuel": ("FUEL", "", 0, 4, 2, 4, 2.9, None, (0, .4)),
    "volts": ("VOLTS", "DC", 16, 32, 4, 4, 27.8, (24, 29), (30, 32)),
    "air": ("START AIR", "PSI", 0, 200, 50, 5, 124, (90, 150), (180, 200)),
    "coolant": ("COOLANT", "\u00b0C", 40, 120, 20, 4, 74, (70, 90), (100, 120)),
    "oil": ("OIL", "PSI", 0, 100, 20, 4, 58, (35, 75), (0, 15)),
    "gear": ("GEAR OIL", "PSI", 0, 400, 100, 5, 290, (240, 330), (0, 120))}


def turn(name, value):
    """Degrees clockwise from straight up at which a gauge shows a value. The open part of the scale is at the bottom."""
    low, high = GAUGES[name][2:4]
    return -130 + 260 * (value - low) / (high - low)


def gauge_part(name):
    """Left, bottom, right and top of a gauge's square in gauges.png, as shares of the picture."""
    i = list(GAUGES).index(name)
    return i % 3 / 3, .5 - i // 3 / 2, (i % 3 + 1) / 3, 1 - i // 3 / 2
