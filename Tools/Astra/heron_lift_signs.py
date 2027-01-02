"""The hazard stripes on the Blue Heron's fish lift, for signs.py. See heron_signs.py for the axes and the meaning of every value.

The lift itself is in BlueHeron.bytes, not in a finished model, so every card is loose: "at" is its exact place, 2 mm in front of the dark strip it lies on.
"""
ROOMS, SHEET = [], 512
STAR = (-1, 0, 0)
YELLOW_PAINT = (234, 165, 46)


def stripes(starboard, high, forward, w, h, n):
    """One strip of n stripes, seen from the middle of the boat. starboard, high, forward: its middle, metres in the ship's axes. w: along her, h: its height."""
    return dict(kind="mark", text=["hazard"], at=(-starboard, -forward, high), way=STAR, w=w, h=h, tone=YELLOW_PAINT, stripes=n, px=600, wear=.35, loose=True)


SIGNS = [
    stripes(1.161, 1.439, 8.67, .766, .057, 11),              # over the opening on deck, between the posts
    stripes(1.161, -.423, 8.67, .766, .057, 11),              # and over the one in the hold
    stripes(.889, .783, 8.67, .698, .033, 13),                # front of the deck's tray
    stripes(.889, -1.547, 8.67, .698, .033, 13),              # front of the hold's tray
    stripes(1.061, -1.224, 9.117, .14, .04, 3),               # under the brake lever
    dict(kind="mark", text=["line"], at=(-1.124, -8.807, -1.767), way=STAR, w=.083, h=.009, tone=YELLOW_PAINT, px=600, wear=.35, loose=True),   # on the brake drum
]
