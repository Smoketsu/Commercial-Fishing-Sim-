#!/usr/bin/env python3
"""Paints the skins of the skipjack: the bluefin's own skins with the dark stripes a skipjack has along its belly.

The model stays the bluefin's, which is a close relative of the same shape. FishBake shrinks it to 60 cm.
Usage: python3 Tools/Warm/skipjack.py          (from the top folder of the repository, needs numpy and pillow)
Writes Assets/Minnow/Marine/Art/Skipjack.png and SkipjackShoal.png.
Stripes and colours after https://www.fishbase.se/summary/107: dark purplish blue back, silvery sides and belly with 4 to 6 dark bands.
"""
import struct
import zlib

import numpy as np
from PIL import Image

ART = "Assets/Minnow/Art/Astra/"                    # The bluefin's models and skins.
OUT = "Assets/Minnow/Marine/Art/"                   # Where FishBake looks for a skin.
BANDS = (-6, -26, -44, -61)                         # Middle of each stripe on one side, degrees above the side of the fish. Below zero is the belly.
HALF = 4.6                                          # Half the width of a stripe, degrees.
START, END = .27, .93                               # Share of the length at which the stripes begin, behind the gills, and end, at the tail.
DARK = np.array([38, 45, 62.])                      # Colour of a stripe.
SILVER = np.array([1.05, 1.06, 1.08])               # Makes the bluefin's belly brighter, by colour.


def nodes(data, at, wide, end):
    """All nodes of a binary FBX file between two offsets. wide: whether offsets are 8 bytes long. Each is (name, values, children)."""
    found = []
    head = struct.Struct("<QQQB" if wide else "<IIIB")
    while at < end:
        stop, count, size, letters = head.unpack_from(data, at)
        if stop == 0:
            break
        at += head.size
        name = data[at:at + letters].decode()
        at += letters
        values, inner = [], at + size               # inner: where the children start.
        for _ in range(count):
            kind = chr(data[at])
            at += 1
            if kind in "YCIFDL":
                one = struct.Struct("<" + {"Y": "h", "C": "b", "I": "i", "F": "f", "D": "d", "L": "q"}[kind])
                values.append(one.unpack_from(data, at)[0])
                at += one.size
            elif kind in "SR":
                length = struct.unpack_from("<I", data, at)[0]
                values.append(data[at + 4:at + 4 + length])
                at += 4 + length
            else:                                   # An array: f, d, l, i or b.
                amount, packed, length = struct.unpack_from("<III", data, at)
                raw = data[at + 12:at + 12 + length]
                values.append(np.frombuffer(zlib.decompress(raw) if packed else raw, {"f": "<f4", "d": "<f8", "l": "<i8", "i": "<i4", "b": "i1"}[kind], amount))
                at += 12 + length
        found.append((name, values, nodes(data, inner, wide, stop) if inner < stop else []))
        at = stop
    return found


def mesh(path):
    """Corner positions and corner places on the skin of every triangle: two arrays of triangles by 3."""
    data = open(path, "rb").read()
    wide = struct.unpack_from("<I", data, 23)[0] >= 7500
    top = {n[0]: n for n in nodes(data, 27, wide, len(data))}
    shape = next(n for n in top["Objects"][2] if n[0] == "Geometry")
    part = {n[0]: n for n in shape[2]}
    points = part["Vertices"][1][0].reshape(-1, 3)
    corners = part["PolygonVertexIndex"][1][0]
    layer = {n[0]: n for n in part["LayerElementUV"][2]}
    uv = layer["UV"][1][0].reshape(-1, 2)
    if "UVIndex" in layer:
        uv = uv[layer["UVIndex"][1][0]]
    fans, first = [], 0                             # A face is a run of corners whose last one is negative. Cuts each into triangles.
    for last in np.flatnonzero(corners < 0):
        fans += [(first, i, i + 1) for i in range(first + 1, last)]
        first = last + 1
    corners = np.where(corners < 0, ~corners, corners)
    return points[corners[fans]], uv[fans]


def places(path, size):
    """Position on the fish of every pixel of its skin, and which pixels are used. size: of the skin, pixels."""
    points, uv = mesh(path)
    spot = np.zeros((size, size, 3))
    used = np.zeros((size, size), bool)
    for p, t in zip(points, uv * [size, -size] + [0, size]):
        x0, y0 = np.floor(t.min(0)).astype(int) - 2
        x1, y1 = np.ceil(t.max(0)).astype(int) + 2
        x, y = np.meshgrid(np.arange(max(x0, 0), min(x1, size)), np.arange(max(y0, 0), min(y1, size)))
        (ax, ay), (bx, by), (cx, cy) = t
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-9 or not x.size:
            continue
        u = ((x + .5 - ax) * (cy - ay) - (cx - ax) * (y + .5 - ay)) / area
        v = ((bx - ax) * (y + .5 - ay) - (x + .5 - ax) * (by - ay)) / area
        slack = 1.5 / np.sqrt(abs(area))            # Paints a little past the edge, so no gap shows between two pieces.
        inside = (u > -slack) & (v > -slack) & (u + v < 1 + slack)
        exact = (u >= 0) & (v >= 0) & (u + v <= 1)
        inside &= exact | ~used[y, x]
        spot[y[inside], x[inside]] = p[0] + u[inside, None] * (p[1] - p[0]) + v[inside, None] * (p[2] - p[0])
        used[y[exact], x[exact]] = True
    return spot, points


def paint(name, out, size):
    """Paints one skin. name: the bluefin model. out: file to write. size: pixels of the new skin."""
    skin = Image.open(f"{ART}{name}/{name}-Colour.png").convert("RGB")
    spot, _ = places(f"{ART}{name}/{name}.fbx", skin.width)
    side, up, along = spot[..., 0], spot[..., 1], -spot[..., 2]
    wide, high = (np.interp(along, BODY[0], BODY[i]) for i in (1, 2))
    around = np.hypot(side / wide, up / high)       # 1 on the body, more on the fins.
    angle = np.degrees(np.arctan2(up / high, np.abs(side) / wide))
    share = along / 1.9
    ends = np.clip((share - START) / .05, 0, 1) * np.clip((END - .11 - share) / .06, 0, 1)
    wave = .9 * np.sin(share * 40) + .5 * np.sin(share * 97)    # No stripe is quite straight.
    ink = np.zeros_like(up)
    for i, middle in enumerate(BANDS):
        gap = np.abs(angle - middle - wave)
        ink = np.maximum(ink, np.clip((HALF - i * .5 - gap) / 2.2, 0, 1))
    ink *= ends * np.clip((1.12 - around) / .05, 0, 1) * np.clip((around - .8) / .05, 0, 1)
    colour = np.asarray(skin, float)
    colour = np.clip(colour * np.where((angle < 5)[..., None], SILVER, 1), 0, 255)
    colour += (DARK - colour) * (ink * .85)[..., None]
    gold = (colour[..., 0] > colour[..., 2] * 1.35) & (colour[..., 0] > 60)   # The bluefin's yellow finlets. A skipjack's are grey.
    colour[gold] = colour[gold].mean(-1, keepdims=True) * [.8, .9, 1]
    Image.fromarray(colour.astype(np.uint8)).resize((size, size), Image.LANCZOS).save(OUT + out, optimize=True)


# The bluefin's body, from PROFILE in Tools/Astra/Models/Bluefin.py: metres behind the nose, half its width and half its depth.
BODY = np.array([(0, .001, .001), (.022, .0275, .0331), (.058, .0465, .0596), (.109, .0654, .09), (.173, .0842, .1219), (.27, .1118, .1658),
                 (.41, .1498, .2186), (.52, .1725, .2478), (.66, .186, .265), (.8, .182, .2572), (1.01, .1633, .2285), (1.15, .1376, .192),
                 (1.29, .099, .138), (1.43, .0538, .0755), (1.535, .027, .037), (1.675, .014, .03)]).T

if __name__ == "__main__":
    paint("Bluefin", "Skipjack.png", 1024)
    paint("BluefinFar", "SkipjackShoal.png", 256)
