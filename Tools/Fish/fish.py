"""Shapes and paints a fish from measurements. species.py holds the species and runs this. Guide: Docs/More-Fish.md.

A mesh has its nose at x = 0 and its tail at x = 1, its back toward +y and its sides along z. All sizes are shares of its length.
Both sides share one half of the skin, because nobody sees both at once.
"""
import uuid
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter

OUT = Path("Assets/Minnow/Marine/Art")
SIZE = 1024                                         # Width and height of a finished skin, pixels. It is painted at twice that.
W = SIZE * 2                                        # Width and height of the painting, pixels.
BODY = W * 5 // 8                                   # Rows of the painting that hold one side of the body. The rest holds the fins.
HEAD = .72                                          # Below 1 gives the head a larger share of the skin than its length.
SNOUT = .10                                         # Part of the head that is rounded off, share of the length.
EYE = (.90, .50, .075)                              # Middle and half width of the eye's place in the fins' part, shares of it.
TILES = 8                                           # Fin places in a row. Two rows.


def rgb(text):
    """A colour written as six hexadecimal digits, as three numbers from 0 to 255."""
    return np.array(list(bytes.fromhex(text)), float)


def mix(a, b, share):
    """From colour a to colour b. share: 0 to 1, one number for every pixel."""
    return a + (b - a) * np.clip(share, 0, 1)[..., None]


def step(a, b, x):
    """0 below a, 1 above b and a smooth ramp between them."""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Noise:
    """Random cloudy fields with a mean of 0 and a spread of 1. seed: the fish's own, so a skin comes out the same every time."""
    def __init__(self, seed, shape):
        self.dice, self.shape = np.random.default_rng(seed), shape

    def __call__(self, across, down=None):
        """across, down: size of the clouds along and across the fish, pixels of the painting."""
        field = gaussian_filter(self.dice.standard_normal(self.shape), (down or across, across), mode="wrap")
        return field / field.std()


class Fish:
    """One species: its shape and its painter."""
    def __init__(self, body, fins, tail, side, belly, eye, paint, seed, mouth=(.09, -.25), gill=.24, bulge=.9, lip=.004):
        # body: rows of place, height above the middle line, depth below it and half width.
        # fins: rows of kind (see outline), start, end, height, lean backward, True on the back or False under the belly, number of spines.
        # tail: start, half height, depth of the fork, roundness.
        # side: start, height as the sine of the angle round the body, half width of the root, length, degrees down and degrees out.
        # belly: the same for the belly fins.
        # eye: place, height as the sine of the angle round the body, and radius. mouth: place and height of its corner.
        # gill: place of the gill cover's edge. bulge: 1 gives a round section, less a flatter side. lip: how far the lower jaw juts out.
        self.table = np.array(body, float)
        curves = [PchipInterpolator(self.table[:, 0], self.table[:, i]) for i in (1, 2, 3)]
        blunt = lambda x: np.where(x < SNOUT, SNOUT * (np.clip(x, 0, None) / SNOUT) ** .62, x)      # Rounds the snout off.
        self.high, self.deep, self.wide = ((lambda x, curve=c: curve(blunt(np.asarray(x, float)))) for c in curves)
        self.end = self.table[-1, 0]
        self.fins, self.tail, self.side, self.belly = fins, tail, side, belly
        self.eye, self.paint, self.seed, self.mouth, self.gill, self.bulge, self.lip = eye, paint, seed, mouth, gill, bulge, lip

    def skin(self, x, angle):
        """A point on the right side. x: place along the fish. angle: -90 degrees at the belly to 90 at the back, in radians."""
        s, c = np.sin(angle), np.clip(np.cos(angle), 0, 1)
        y = np.where(s > 0, self.high(x), self.deep(x)) * s
        close = np.clip((self.end + .012 - x) / .05, .05, 1) ** .6                  # The stalk thins out into the tail fin.
        jut = self.lip * step(.05, 0, x) * step(.1, -.5, s)                         # The lower jaw.
        stub = .022 * step(self.end - .05, self.end, x) * c ** 2                    # The stalk ends in a curve on the tail fin.
        return np.stack([x - jut + stub, y, self.wide(x) * c ** self.bulge * close], -1)


# The skin's layout.
def spread(x):
    """Place along the fish to place across the skin, 0 to 1."""
    return np.clip(x, 0, 1) ** HEAD


def tile(index, a, t):
    """Place of a fin's point on the skin. index: which of the 16 places. a: along its root, 0 to 1. t: from the root to the edge."""
    u = (index % TILES + .04 + .92 * a) / TILES * .80
    v = (index // TILES + .05 + .9 * t) / 2
    return np.stack([u, (1 - v) * (1 - BODY / W)], -1)


class Mesh:
    """Points with a direction and a place on the skin, and triangles."""
    def __init__(self):
        self.points, self.uv, self.faces, self.normals = [], [], [], []

    def sheet(self, points, uv, flip=False, normals=None):
        """Adds a grid of points. flip: turns it over. normals: their directions, or None to work them out from the grid."""
        rows, columns = points.shape[:2]
        first = sum(len(p) for p in self.points)
        if normals is None:
            along, across = np.gradient(points, axis=0), np.gradient(points, axis=1)
            normals = np.cross(along, across)
            normals /= np.maximum(np.linalg.norm(normals, axis=-1, keepdims=True), 1e-12)
            if flip:
                normals = -normals
        self.points.append(points.reshape(-1, 3))
        self.uv.append(uv.reshape(-1, 2))
        self.normals.append(normals.reshape(-1, 3))
        at = first + np.arange(rows * columns).reshape(rows, columns)
        a, b, c, d = at[:-1, :-1].ravel(), at[1:, :-1].ravel(), at[1:, 1:].ravel(), at[:-1, 1:].ravel()
        faces = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        self.faces.append(faces[:, ::-1] if flip else faces)

    def save(self, path):
        """Writes the file that FishBake.Read reads: two counts, 14 unused joints, the points and the triangles."""
        points, normals, uv, faces = (np.concatenate(p) for p in (self.points, self.normals, self.uv, self.faces))
        p = points[faces]
        faces = faces[np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) > 1e-9]     # Leaves out those without a surface.
        with open(path, "wb") as f:
            np.array([len(points), len(faces)], "<i4").tofile(f)
            np.zeros((14, 3), "<f4").tofile(f)
            np.hstack([points, normals, uv, np.full((len(points), 1), -1.)]).astype("<f4").tofile(f)
            np.hstack([faces, np.zeros((len(faces), 1), int)]).astype("<i4").tofile(f)
        return len(faces)


def outline(kind, a, spines):
    """Height of a fin along its root, 0 to 1. a: place along the root. spines: how many spines hold its front part up, or 0."""
    if kind == "triangle":                          # High in front and falling away behind, as a cod's.
        h = step(0, .3, a) * (1 - .80 * step(.32, 1, a)) * np.clip((1 - a) * 14, 0, 1) ** .5
    elif kind == "long":                            # Even, with rounded ends, as a wolffish's.
        h = (1 - (1 - np.clip(a * 5, 0, 1)) ** 2) ** .8 * (1 - (1 - np.clip((1 - a) * 6, 0, 1)) ** 2) ** .6
    elif kind == "arch":                            # A half round one.
        h = np.sin(np.pi * np.clip(a, 0, 1) ** .8) ** .7
    elif kind == "notch":                           # Spines in front, a dip, and soft rays behind, as a rockfish's.
        h = np.where(a < .62, .35 + .65 * np.sin(np.pi * np.clip(a / .66, 0, 1) ** .75), 0)
        h = np.where(a < .62, h, .55 + .4 * np.sin(np.pi * np.clip((a - .60) / .42, 0, 1)) ** .8)
        h = h * step(0, .05, a) * (1 - (1 - np.clip((1 - a) * 7, 0, 1)) ** 2) ** .6
    else:
        raise ValueError(kind)
    if spines:                                      # The skin between two spines hangs lower than their tips.
        part = .60 if kind == "notch" else 1
        teeth = np.abs(np.sin(np.pi * np.clip(a / part, 0, 1) * spines))
        h = h * np.where(a < part, 1 - .26 * teeth ** 1.6, 1)
    return h


def build(fish, light):
    """The mesh of one species. light: the simple one for schools. Returns it with nothing painted yet."""
    m = Mesh()
    along, round_ = (11, 6) if light else (46, 17)
    place = np.linspace(0, 1, along)
    place = fish.end * (.0 + place ** 1.35)         # Closer rings at the head.
    angle = np.linspace(-np.pi / 2, np.pi / 2, round_)
    x, a = np.meshgrid(place, angle, indexing="ij")
    e = 1e-3                                        # For the slopes.
    p = fish.skin(x, a)
    slope = fish.skin(np.minimum(x + e, fish.end), a) - fish.skin(np.maximum(x - e, 0), a)
    turn = fish.skin(x, np.minimum(a + e, np.pi / 2)) - fish.skin(x, np.maximum(a - e, -np.pi / 2))
    n = np.cross(slope, turn)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
    n[:, 0] = [0, -1, 0]
    n[:, -1] = [0, 1, 0]
    n[0] = np.stack([-np.ones(round_), .4 * np.sin(angle), .4 * np.cos(angle)], -1) / np.hypot(1, .4)
    uv = np.stack([spread(x), 1 - BODY / W + BODY / W * (a / np.pi + .5)], -1)
    right = n[..., 2].mean() > 0                    # The right side must look toward +z.
    n = n if right else -n
    mirror = np.array([1, 1, -1.])
    # The first and last ring once more, pulled to the middle: they close the nose and the end of the stalk.
    p = np.concatenate([p[:1] * [1, 1, 0], p, p[-1:] * [1, 1, 0]])
    n, uv = (np.concatenate([k[:1], k, k[-1:]]) for k in (n, uv))
    m.sheet(p, uv, flip=False, normals=n)
    m.sheet(p * mirror, uv, flip=True, normals=n * mirror)

    def edge(x, up):                                # Height of the back or depth of the belly at x.
        return fish.high(np.minimum(x, fish.end)) if up else -fish.deep(np.minimum(x, fish.end))

    index = 0                                       # Next free place for a fin on the skin.
    for kind, start, end, height, lean, up, spines in fish.fins:
        columns = 7 if light else max(25, 2 * spines + 1 if kind != "notch" else int(2 * spines / .6) + 2)
        rows = 2 if light else 5
        a, t = np.meshgrid(np.linspace(0, 1, columns), np.linspace(0, 1, rows), indexing="ij")
        high = height * outline(kind, a, 0 if light else spines) * t
        x = start + (end - start) * a
        sign = 1 if up else -1
        wave = .0035 * np.sin(a * 15 + index) * t   # No fin is quite flat.
        m.sheet(np.stack([x + lean * t * high / max(height, 1e-9), edge(x, up) + sign * (high - .006 * (1 - t)), wave], -1), tile(index, a, t))
        index += 1
    # Tail fin. Its rows run from the stalk to the edge, its columns from the upper lobe to the lower one.
    start, half, fork, round_edge = fish.tail
    a, t = np.meshgrid(np.linspace(-1, 1, 7 if light else 23), np.linspace(0, 1, 3 if light else 8), indexing="ij")
    root = float(fish.high(fish.end)) * .9
    reach = 1 - fork * (1 - np.abs(a) ** 1.5) - round_edge * np.abs(a) ** 3 - start
    y = a * (root + (half - root) * t ** (.8 if fork > .02 else .55))
    tail = np.stack([start + reach * t, y, .003 * np.sin(a * 9) * t], -1)
    m.sheet(tail, tile(index, (a + 1) / 2, t))
    index += 1
    # Side and belly fins, one on each side of the fish.
    for start, sine, half, length, down, out in (fish.side, fish.belly):
        s, t = np.meshgrid(np.linspace(-1, 1, 5 if light else 13), np.linspace(0, 1, 2 if light else 7), indexing="ij")
        lift = np.arcsin(sine)
        base = fish.skin(start - s * half * .25, lift - s * half * 5)        # The root's lower end holds the lowest ray.
        shape = length * (1 - .42 * np.abs(s + .25) ** 2.2) * (1 - (0 if light else .035) * np.abs(np.sin(s * 17)))
        fan = np.radians(down) + s * .42            # The rays spread out from the root.
        way = np.stack([np.cos(fan) * np.cos(np.radians(out)), -np.sin(fan), np.cos(fan) * np.sin(np.radians(out)) + .12 * t], -1)
        p = base + way * (shape * t)[..., None]
        p[..., 2] = np.maximum(p[..., 2], .001) - .002 * (1 - t)
        place = tile(index, (s + 1) / 2, t)
        flat = np.cross(np.gradient(p, axis=0)[:, -1:], p[:, -1:] - p[:, :1])       # One direction for each ray, because they all meet in the root.
        flat = np.broadcast_to(flat / np.linalg.norm(flat, axis=-1, keepdims=True), p.shape)
        m.sheet(p, place, normals=flat)
        m.sheet(p * mirror, place, flip=True, normals=flat * mirror)
        index += 1
    # Eyes: shallow domes that sit in the skin.
    x0, sine, radius = fish.eye
    lift = np.arcsin(sine)
    middle = fish.skin(np.array(x0), np.array(lift))
    fore = fish.skin(np.array(x0 + .004), np.array(lift)) - fish.skin(np.array(x0 - .004), np.array(lift))
    fore /= np.linalg.norm(fore)
    up = fish.skin(np.array(x0), np.array(lift + .05)) - fish.skin(np.array(x0), np.array(lift - .05))
    out = np.cross(fore, up)
    out /= np.linalg.norm(out)
    out = out if out[2] > 0 else -out
    up = np.cross(out, fore)
    up = up if up[1] > 0 else -up
    r, w = np.meshgrid(np.linspace(0, 1, 2 if light else 6), np.linspace(0, 2 * np.pi, 7 if light else 21), indexing="ij")
    flat = r * radius
    dome = (radius * .34) * np.sqrt(np.clip(1 - r ** 2, 0, 1)) - radius * .10
    p = middle + fore * (flat * np.cos(w))[..., None] + up * (flat * np.sin(w))[..., None] + out * dome[..., None]
    n = out + (fore * np.cos(w)[..., None] + up * np.sin(w)[..., None]) * (.55 * r[..., None])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    u, v, wide = EYE
    share = 1 - BODY / W
    uv = np.stack([u + wide * r * np.cos(w), (1 - v) * share + wide * r * np.sin(w)], -1)
    turned = np.dot(np.cross(p[1, 0] - p[0, 0], p[1, 1] - p[0, 0]), out) > 0
    m.sheet(p, uv, flip=not turned, normals=n)
    m.sheet(p * mirror, uv, flip=turned, normals=n * mirror)
    return m


# Painting.
class Canvas:
    """What the painter of a species works on: one side of the body, the fins and the eye."""
    def __init__(self, fish):
        self.fish = fish
        v, u = np.mgrid[0:BODY, 0:W]
        self.x = ((u + .5) / W) ** (1 / HEAD)       # Place along the fish of every pixel.
        self.turn = (.5 - (v + .5) / BODY) * np.pi  # Angle round it: pi / 2 at the back.
        self.up = np.sin(self.turn)                 # -1 at the belly to 1 at the back.
        self.y = np.where(self.up > 0, fish.high(np.minimum(self.x, fish.end)), fish.deep(np.minimum(self.x, fish.end))) * self.up
        self.noise = Noise(fish.seed, self.x.shape)
        self.fine, self.small, self.spot, self.cloud, self.wide = (self.noise(s) for s in (1.6, 5, 13, 42, 120))
        self.bump = np.zeros_like(self.x)           # Height of the skin, for the normal map.

    def shade(self, *stops):
        """Colours from belly to back. stops: pairs of height, -1 to 1, and colour. Their borders waver."""
        level = self.up + .07 * self.cloud + .04 * self.spot + .05 * self.wide
        out = np.broadcast_to(rgb(stops[0][1]), self.x.shape + (3,)).copy()
        for (low, _), (high, colour) in zip(stops, stops[1:]):
            out = mix(out, rgb(colour), step(low, high, level))
        return out

    def blot(self, field, level, soft):
        """1 where a noise field is above a level. soft: width of the border."""
        return step(level - soft, level + soft, field)


def finish(c, colour, scales, line=None, line_colour="d8d6c4", line_wide=.0035, gill="20242a", lips="3a3230"):
    """What every fish has: scales, gill cover, mouth, nostrils and the line along its side.

    c: the canvas. colour: the painted body. scales: scales along the whole fish, or 0 for a bare skin.
    line: height of the side line as a function of the place along the fish, or None. gill, lips: their colours.
    """
    f, x, y = c.fish, c.x, c.y
    body = step(f.gill - .005, f.gill + .02, x)     # Behind the gill cover.
    if scales:
        # Overlapping round scales in staggered rows. Of those that cover a pixel, the one nearest the head lies on top.
        row = (c.turn / np.pi + .5) * scales * .40 + .05 * c.spot
        part = x * scales + .06 * c.spot
        first, ridge = np.full(x.shape, np.inf), np.ones(x.shape)                    # Place of the top one, and distance from its middle.
        for j in (-1, 0, 1):
            line_ = np.floor(row) + j
            shift = .5 * (line_ % 2)
            for i in (-1, 0, 1):
                middle = np.floor(part - shift) + i + shift
                far = np.hypot(part - middle - .5, (row - line_ - .5) * .85) / .78
                top = (far < 1) & (middle < first)
                first, ridge = np.where(top, middle, first), np.where(top, far, ridge)
        size = .12 + .88 * body
        c.bump += .0006 * (48 / scales) * (ridge ** 2 - ridge ** 14) * size          # Each rises to its free edge and drops there.
        colour = colour * (1 + (.10 * (.55 - ridge ** 3) + .03 * c.small)[..., None] * size[..., None])
    else:
        c.bump += .00018 * c.small + .0003 * c.spot
    colour = colour * (1 + .025 * c.fine + .03 * c.cloud)[..., None]
    if line is not None:
        gap = np.abs(y - line(x)) / line_wide
        broken = .75 + .25 * np.clip(c.small, -1, 1)
        ink = np.exp(-gap ** 2 * 2) * step(f.gill, f.gill + .03, x) * step(f.end + .02, f.end - .03, x) * broken
        colour = mix(colour, rgb(line_colour), ink)
        c.bump += .0008 * ink
    # Gill cover: its free edge throws a soft shadow backward, and the cheek plate in front of it has a fainter one.
    for place, bend, strong in ((f.gill, .055, 1.), (f.gill * .74, .035, .35)):
        rim = place - bend * (c.up * 1.05 + .1) ** 2 + .003 * c.wide * .3
        gap = x - rim
        inside = step(1.0, .72, np.abs(c.up + .12))
        shadow = np.exp(np.where(gap > 0, -gap / .0075, gap / .0012)) * inside * strong
        colour = mix(colour, rgb(gill), shadow * .8)
        colour = colour * (1 + .16 * strong * inside * np.exp(-((gap + .008) / .006) ** 2))[..., None]
        c.bump += .004 * strong * inside * step(.004, -.006, gap)
    # Mouth: a dark fold from the snout to its corner, with the lip above it a little lighter.
    mx, my = f.mouth
    way = np.clip(x / mx, 0, 1)
    sag = (my * way ** 1.5 + .03 * np.sin(way * np.pi) - .02)
    gap = (c.up - sag) * np.interp(x, [0, mx], [.02, max(float(f.deep(mx)), .03)])
    inside = step(mx + .004, mx - .006, x)
    colour = mix(colour, rgb(lips), np.exp(-(gap / .0021) ** 2) * inside)
    colour = colour * (1 + .22 * np.exp(-((gap - .0055) / .003) ** 2) * inside)[..., None]
    colour = colour * (1 - .18 * np.exp(-((gap + .006) / .004) ** 2) * inside)[..., None]
    c.bump -= .0045 * np.exp(-(gap / .0028) ** 2) * inside
    # Nostrils and a dark soft fold round the eye.
    ex, es, er = f.eye
    ey = float(f.high(ex) if es > 0 else f.deep(ex)) * es
    for ahead, size in ((1.75, .0026), (2.15, .0018)):
        spot = np.exp(-(np.hypot(x - ex + er * ahead, y - ey - er * .25) / size) ** 2)
        colour = mix(colour, rgb("15181a"), spot * .85)
        c.bump -= .002 * spot
    ring = np.hypot(x - ex, (c.turn - np.arcsin(es)) * float(np.hypot(f.wide(ex), f.high(ex)) * .72))
    colour = colour * (1 - .45 * np.exp(-((ring - er) / (er * .22)) ** 2))[..., None]
    return colour


def fins_skin(fish, colours, marks, noise):
    """The fins' part of the skin and its bumps. colours: root, middle and edge of the fins. marks: paints on one of them, or None."""
    rows = W - BODY
    colour = np.zeros((rows, W, 3)) + rgb(colours[1])
    bump = np.zeros((rows, W))
    fine, cloud = noise(1.5), noise(26)
    kinds = [f[0] for f in fish.fins] + ["tail", "side", "belly"]
    for index, kind in enumerate(kinds):
        left, right = (int((index % TILES + k) / TILES * .80 * W) for k in (0, 1))
        top, bottom = (int((index // TILES + k) / 2 * rows) for k in (0, 1))
        a, t = np.meshgrid(((np.arange(left, right) - left) / (right - left) - .04) / .92, ((np.arange(top, bottom) - top) / (bottom - top) - .05) / .9)
        part = np.s_[top:bottom, left:right]
        spines = fish.fins[index][6] if index < len(fish.fins) else 0
        count = {"tail": 26, "side": 15, "belly": 8}.get(kind, spines or 24)
        lean = a + (.010 * np.sin(t * 5 + a * 23) if not spines else 0)
        fork = lean * count * np.where(t > .55, 2, 1) if not spines else lean * count / (.6 if kind == "notch" else 1)
        soft = np.abs((fork + .5) % 1 - .5)         # 0 on a ray, .5 between two.
        ray = np.exp(-(soft / .17) ** 2) * (.65 + .35 * step(1.05, .4, t))
        shade = mix(np.broadcast_to(rgb(colours[0]), a.shape + (3,)), rgb(colours[1]), step(-.05, .45, t))
        shade = mix(shade, rgb(colours[2]), step(.45, 1.02, t + .05 * cloud[part]))
        if marks:
            shade = marks(kind, a, t, shade, cloud[part], noise)
        shade = shade * (.80 + .36 * ray + .035 * fine[part] + .05 * cloud[part])[..., None]
        colour[part] = shade
        bump[part] = .0022 * ray
    return colour, bump


def eye_skin(colour, iris, rim, noise):
    """Paints the eye into the fins' part. iris, rim: colour of the ring round the pupil, and of the skin round the eye."""
    rows = W - BODY
    u, v, wide = EYE
    y, x = np.mgrid[0:rows, 0:W]
    dx, dy = (x + .5) / W - u, (v * rows - (y + .5)) / W
    r = np.hypot(dx, dy) / wide                     # 1 at the eye's edge.
    turn = np.arctan2(dy, dx)
    streak = np.sin(turn * 31 + 3 * np.sin(turn * 7)) * .5 + noise(3)[:rows] * .4 + noise(16)[:rows] * .6
    light = 1 - .34 * step(-.2, .8, dy / wide) + .10 * streak - .3 * step(.74, .95, r)
    ring = rgb(iris) * light[..., None]
    pupil = step(.50, .455, np.hypot(dx * 1.0, dy * 1.05) / wide)
    ring = mix(ring, rgb("e2c98c"), np.exp(-((r - .515) / .028) ** 2) * .55)
    ring = mix(ring, rgb("050708"), pupil)
    ring = mix(ring, rgb(rim) * .35, step(.86, .99, r))
    return np.where((r < 1.18)[..., None], ring, colour)


def normal_map(fish, body, fins):
    """Bumps to a normal map with green up. body, fins: heights as shares of the fish's length."""
    u = (np.arange(W) + .5) / W
    stretch = np.gradient(u ** (1 / HEAD), 1.0)     # Share of the length that one pixel covers, column by column.
    girth = np.pi / 2 * (fish.high(np.minimum(u ** (1 / HEAD), fish.end)) + fish.deep(np.minimum(u ** (1 / HEAD), fish.end))) / BODY
    sx = np.vstack([np.gradient(gaussian_filter(body, .8), axis=1) / stretch, np.gradient(fins, axis=1) / (.16 / (W * .1))])
    sy = np.vstack([np.gradient(gaussian_filter(body, .8), axis=0) / np.maximum(girth, 1e-5), np.zeros_like(fins)])
    n = np.stack([-np.clip(sx, -1.2, 1.2), np.clip(sy, -1.2, 1.2), np.ones_like(sx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return (n * .5 + .5) * 255


def shrink(picture):
    """Half the size, from the mean of every four pixels."""
    return picture.reshape(SIZE, 2, SIZE, 2, 3).mean((1, 3))


META = """fileFormatVersion: 2
guid: {guid}
TextureImporter:
  externalObjects: {{}}
  serializedVersion: 13
  mipmaps:
    enableMipMap: 1
    sRGBTexture: {srgb}
  nPOTScale: 0
  maxTextureSize: 1024
  textureType: {kind}
"""
RAW = "fileFormatVersion: 2\nguid: {guid}\nTextScriptImporter:\n  externalObjects: {{}}\n"


def meta(path, text, **values):
    """Writes the file Unity keeps beside each asset, once. Its number follows from the name, so it never changes."""
    path = Path(str(path) + ".meta")
    if not path.exists():
        path.write_text(text.format(guid=uuid.uuid5(uuid.NAMESPACE_URL, "minnow-fish/" + path.name).hex, **values))


def make(name, fish):
    """Makes the four files of one species and says how large they are."""
    counts = []
    for light in (False, True):
        path = OUT / f"{name}{'Shoal' if light else ''}.bytes"
        counts.append(build(fish, light).save(path))
        meta(path, RAW)
    c = Canvas(fish)
    body, fin_colours, marks, iris, rim = fish.paint(c)
    c.bump *= step(fish.end + .01, fish.end - .03, c.x)
    body = mix(body, rgb(fin_colours[0]), .85 * step(fish.end - .045, fish.end - .005, c.x + .003 * c.spot + .02 * (1 - c.up ** 2)))      # The tail's rays begin on the stalk.
    noise = Noise(fish.seed + 1, (W - BODY, W))
    fins, bumps = fins_skin(fish, fin_colours, marks, noise)
    fins = eye_skin(fins, iris, rim, noise)
    for end, picture in (("", np.vstack([body, fins])), ("-Normal", normal_map(fish, c.bump, bumps))):
        path = OUT / f"{name}{end}.png"
        Image.fromarray(np.clip(shrink(picture), 0, 255).astype(np.uint8)).save(path, optimize=True)
        meta(path, META, srgb=int(not end), kind=int(bool(end)))
    print(f"{name}: {counts[0]} triangles, {counts[1]} in schools")
