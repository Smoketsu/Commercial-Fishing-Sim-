import bpy
import bmesh
import math
import random
from mathutils import Vector

# JonahCrab
# Adult male Cancer borealis.
# Anatomical dimensions are specified in millimetres.

random.seed(731904)
rng = random.Random(731904)

sin = math.sin
cos = math.cos
exp = math.exp
sqrt = math.sqrt
pi = math.pi
tau = 2.0 * pi

V = []
F = []
pigments = []
regions = []
surfaces = []
weather = []
fibres = []


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def mul(a, f):
    return tuple(max(0.0, x * f) for x in a)


def gauss(x, y, cx, cy, wx, wy):
    return exp(-((x - cx) / wx) ** 2 - ((y - cy) / wy) ** 2)


def vertex(p, color, shell=0.0, limb=0.0, tip=0.0,
           high=0.35, hair=0.0, grain=1.0,
           rough=0.36, colony=0.0, mud=0.0,
           fibre=(0.0, 0.0, 0.0)):
    i = len(V)
    V.append(Vector(p))
    pigments.append(tuple(color) + (1.0,))
    regions.append((shell, limb, tip))
    surfaces.append((high, hair, grain))
    weather.append((rough, colony, mud))
    fibres.append(tuple(fibre))
    return i


def bridge(a, b):
    assert len(a) == len(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        F.append((a[i], a[j], b[j], b[i]))


def stitch(a, ta, b, tb):
    # Join perimeter samples of different densities in angular order.
    na, nb = len(a), len(b)
    i = j = 0
    while i < na or j < nb:
        ai = a[i % na]
        bj = b[j % nb]
        at = ta[i + 1] if i + 1 < na else 1.0
        bt = tb[j + 1] if j + 1 < nb else 1.0
        if i == na:
            F.append((ai, b[(j + 1) % nb], bj))
            j += 1
        elif j == nb:
            F.append((ai, a[(i + 1) % na], bj))
            i += 1
        elif abs(at - bt) < 0.000001:
            F.append((ai, a[(i + 1) % na], b[(j + 1) % nb], bj))
            i += 1
            j += 1
        elif at < bt:
            F.append((ai, a[(i + 1) % na], bj))
            i += 1
        else:
            F.append((ai, b[(j + 1) % nb], bj))
            j += 1


def cap(loop, reverse=False):
    ids = list(reversed(loop)) if reverse else list(loop)
    for i in range(1, len(ids) - 1):
        F.append((ids[0], ids[i], ids[i + 1]))


def orient(start):
    volume = 0.0
    for f in F[start:]:
        a = V[f[0]]
        for j in range(1, len(f) - 1):
            volume += a.dot(V[f[j]].cross(V[f[j + 1]]))
    if volume < 0.0:
        for j in range(start, len(F)):
            F[j] = tuple(reversed(F[j]))


def frame(d, reference):
    d = Vector(d).normalized()
    ref = Vector(reference).normalized()
    if abs(d.dot(ref)) > 0.974:
        ref = Vector((0, 1, 0))
        if abs(d.dot(ref)) > 0.974:
            ref = Vector((1, 0, 0))
    u = ref.cross(d).normalized()
    v = d.cross(u).normalized()
    return u, v


def loft(sections, sides, paint, reference=(0, 0, 1),
         axis=None, phase=0.0, deform=None):
    start = len(F)
    loops = []
    centres = [Vector(s[0]) for s in sections]
    lengths = [0.0]
    for j in range(1, len(centres)):
        lengths.append(lengths[-1] + (centres[j] - centres[j - 1]).length)

    previous_u = None
    for j, (_, width, height, t) in enumerate(sections):
        c = centres[j]
        if axis is not None:
            d = Vector(axis)
        elif j == 0:
            d = centres[1] - c
        elif j == len(centres) - 1:
            d = c - centres[j - 1]
        else:
            d = ((c - centres[j - 1]).normalized() +
                 (centres[j + 1] - c).normalized())

        u, v = frame(d, reference)
        if previous_u is not None and previous_u.dot(u) < 0.0:
            u, v = -u, -v
        previous_u = u
        ring = []
        for k in range(sides):
            a = tau * k / sides + phase
            lateral = width * cos(a)
            vertical = height * sin(a)
            if deform is not None:
                lateral, vertical = deform(t, a, lateral, vertical, j, k)
            p = c + u * lateral + v * vertical
            kwargs = paint(t, a, p, j)
            kwargs["fibre"] = (lengths[j], lateral, vertical)
            ring.append(vertex(p, **kwargs))
        if loops:
            bridge(loops[-1], ring)
        loops.append(ring)
    cap(loops[0], True)
    cap(loops[-1])
    orient(start)
    return loops


def oval(a, b, w, h, paint, sides=8,
         reference=(0, 0, 1), profile=None):
    if profile is None:
        profile = ((0.0, 0.38), (0.23, 0.91),
                   (0.65, 1.0), (1.0, 0.32))
    a = Vector(a)
    b = Vector(b)
    return loft([(a.lerp(b, t), w * f, h * f, t)
                 for t, f in profile],
                sides, paint, reference=reference, axis=b - a)


# Linear-light biological pigments.

CREAM = (0.610, 0.438, 0.229)
IVORY = (0.735, 0.567, 0.332)
SKIN = (0.469, 0.290, 0.140)
FOLD = (0.144, 0.067, 0.027)
BRICK = (0.224, 0.055, 0.024)
RUSSET = (0.173, 0.042, 0.020)
UMBER = (0.097, 0.031, 0.013)
WINE = (0.105, 0.027, 0.029)
LEG = (0.156, 0.039, 0.033)
HORN = (0.047, 0.015, 0.007)
EYE = (0.0050, 0.0033, 0.0024)
SETAL = (0.075, 0.033, 0.012)


# -------------------------------------------------------------------------
# Dorsal chromatophore distribution.
# The overlapping, incomplete paths describe the underlying pigment fields.
# -------------------------------------------------------------------------

colonies = [
    ([(-57, -8), (-52, -15), (-43, -19), (-35, -21),
      (-27, -20), (-20, -16)], 5.9, 0.99),
    ([(-52, 1), (-49, 8), (-40, 13), (-29, 15)], 5.2, 0.84),
    ([(-45, 20), (-34, 26), (-24, 27)], 4.7, 0.83),
    ([(-22, 26), (-15, 28), (-9, 25)], 4.5, 0.73),
    ([(-22, -5), (-14, -12), (-5, -14), (4, -12)], 5.0, 0.92),
    ([(9, -29), (18, -31), (26, -27), (32, -21)], 4.8, 0.91),
    ([(26, -12), (37, -14), (45, -10), (53, -2), (55, 4)], 6.3, 1.00),
    ([(12, 8), (21, 14), (29, 20), (39, 21), (45, 18)], 5.8, 0.98),
    ([(-7, 18), (1, 22), (9, 22)], 4.1, 0.72),
    ([(-41, -28), (-34, -33), (-26, -34)], 3.3, 0.74),
    ([(48, 6), (55, 11), (57, 17)], 4.3, 0.73),
    ([(13, -6), (21, -3), (25, 1)], 3.8, 0.64),
]


def path_distance(x, y, path):
    best = 1.0e10
    for a, b in zip(path, path[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = clamp(((x - a[0]) * dx + (y - a[1]) * dy) /
                  max(0.0001, dx * dx + dy * dy))
        best = min(best, (x - a[0] - t * dx) ** 2 +
                         (y - a[1] - t * dy) ** 2)
    return sqrt(best)


def colony_field(x, y):
    result = 0.0
    for path, width, strength in colonies:
        d = path_distance(x, y, path)
        result = max(result, strength * exp(-(d / width) ** 2))
    return clamp(result + 0.028)


# -------------------------------------------------------------------------
# Broad low carapace with a distinctly scalloped, thick anterolateral rim.
# -------------------------------------------------------------------------

front = [
    (0.00, -46.00, 0.38),
    (1.65, -45.87, 0.28),
    (3.13, -43.01, -0.68),
    (4.59, -45.13, 0.19),
    (6.39, -44.92, 0.22),
    (8.43, -41.28, -0.78),
    (11.59, -38.62, -1.17),
    (15.48, -38.53, -1.01),
    (19.00, -43.45, 0.00),
]

theta0 = math.asin(19.0 / 70.0)


def outline_half(sign):
    result = []
    for i, (x, y, dz) in enumerate(front[:-1]):
        if i > 0:
            y += rng.uniform(-0.17, 0.17)
        a = theta0 * x / 19.0
        result.append((sign * x, y, dz, 0.0, a))

    widths = [1.00, 1.08, 0.94, 1.03, 0.96, 1.09, 1.02, 0.95, 0.93]
    widths = [w * rng.uniform(0.958, 1.042) for w in widths]
    total = sum(widths)
    u0 = 0.0
    for j, width in enumerate(widths):
        u1 = u0 + width / total
        depth = rng.uniform(2.23, 3.13)
        samples = (
            (0.0, depth if j else 0.31, -1.05 if j else 0.04),
            (rng.uniform(0.18, 0.24), 0.33, 0.18),
            (rng.uniform(0.47, 0.56), 0.00, rng.uniform(0.49, 0.86)),
            (rng.uniform(0.76, 0.83), 0.22, 0.21),
        )
        for f, notch, dz in samples:
            a = theta0 + (pi * 0.5 - theta0) * (u0 + (u1 - u0) * f)
            x = 70.0 * sin(a)
            y = -5.0 - 39.97 * cos(a)
            normal = Vector((sin(a) / 70.0, -cos(a) / 39.97))
            normal.normalize()
            x -= normal.x * notch
            y -= normal.y * notch
            result.append((sign * x, y, dz + rng.uniform(-0.16, 0.16),
                           notch, a))
        u0 = u1

    for i in range(13):
        a = 0.5 * pi * i / 12.0
        x = 70.0 * cos(a)
        y = -5.0 + 51.0 * sin(a)
        if 0 < i < 12:
            x -= 1.70 * sin(2.0 * a) ** 2
        if i == 12:
            x = 0.0
        result.append((sign * x, y, 0.0, 0.0, pi * 0.5 + a))
    return result


right = outline_half(1.0)
left = outline_half(-1.0)
outline = right + [
    (x, y, dz, notch, tau - a)
    for x, y, dz, notch, a in reversed(left[1:-1])
]
assert len(outline) == 112

outline_t = [q[4] / tau for q in outline]


def rim_height(x, y):
    return 29.75 - 0.059 * y + 0.40 * cos(0.061 * x + 0.037 * y)


def shell_xy(a, r):
    x = 70.0 * r * sin(a)
    c = cos(a)
    if c >= 0.0:
        y = -5.0 - 40.75 * r * c
        orbital = exp(-((abs(x) - 13.9 * r) / 4.75) ** 2)
        y += 4.10 * orbital * clamp((r - 0.67) / 0.23)
    else:
        y = -5.0 - 51.0 * r * c
        x -= 1.45 * sin(2.0 * a) ** 2 * r * (1.0 if x > 0 else -1.0)
    return x, y


def anatomy(x, y):
    ax = abs(x)
    gastric = gauss(ax, y, 7.2, -15.0, 10.8, 12.8)
    mesogastric = gauss(x, y, -0.25, -4.0, 8.2, 11.8)
    heart = gauss(x, y, 0.7, 11.5, 11.0, 10.1)
    branchial = gauss(ax, y, 35.5, 5.8 + 0.024 * x, 17.8, 18.2)
    hepatic = gauss(ax, y, 32.8, -20.2, 14.0, 8.9)
    posterior = gauss(ax, y, 19.5, 27.2, 17.9, 8.6)

    branch_line = 13.2 + 0.020 * (y + 1.0) ** 2 + 0.035 * y
    branch_groove = exp(-((ax - branch_line) / 3.35) ** 2 -
                        ((y - 0.7) / 19.9) ** 4)
    cervical = exp(-((y + 6.8 + 0.010 * (ax - 17.0) ** 2) / 3.25) ** 2 -
                   ((ax - 31.0) / 17.4) ** 4)
    cardiac_front = exp(-((y - 3.8 + 0.017 * x * x) / 2.85) ** 2 -
                        (x / 12.8) ** 4)
    cardiac_rear = exp(-((y - 21.2 + 0.016 * x * x) / 3.0) ** 2 -
                       (x / 16.6) ** 4)
    gastric_split = exp(-((ax - 5.6 - 0.115 * (y + 20.5)) / 2.5) ** 2 -
                        ((y + 22.0) / 9.4) ** 4)
    lateral = exp(-((y - 15.4 - 0.20 * (ax - 37.0)) / 3.9) ** 2 -
                   ((ax - 42.0) / 14.0) ** 4)

    grooves = (1.01 * branch_groove + 0.88 * cervical +
               0.83 * cardiac_front + 0.75 * cardiac_rear +
               0.48 * gastric_split + 0.38 * lateral)
    raised = (2.93 * gastric + 1.70 * mesogastric + 3.03 * heart +
              4.27 * branchial + 2.38 * hepatic + 1.18 * posterior)

    sculpt = raised - 2.36 * grooves
    sculpt += 0.24 * sin(x * 0.23 + y * 0.17) * sin(y * 0.27 - x * 0.051)
    return sculpt, clamp(raised / 4.1), clamp(grooves)


shell_start = len(F)

bottom = vertex((0, -3.2, 15.8), CREAM, grain=0.63, rough=0.43)

previous = []
previous_t = []
for i in range(56):
    a = tau * i / 56.0
    x, y = shell_xy(a, 0.813)
    z = rim_height(x, y) - 8.45
    previous.append(vertex((x, y, z), (0.394, 0.200, 0.094),
                           limb=0.14, high=0.15, grain=0.72,
                           rough=0.435, mud=0.23))
    previous_t.append(i / 56.0)

for i in range(56):
    F.append((bottom, previous[(i + 1) % 56], previous[i]))

for radius, rise, retention, base_color, shell_mask in (
    (0.973, -2.96, 0.80, (0.279, 0.112, 0.049), 0.13),
    (1.000, 0.00, 1.00, (0.216, 0.062, 0.023), 0.59),
    (0.974, 1.83, 0.66, (0.135, 0.035, 0.014), 0.94),
):
    loop = []
    for ox, oy, dz, notch, a in outline:
        x, y = ox, oy
        if notch > 0.0:
            outward = Vector((sin(a) / 70.0, -cos(a) / 39.97))
            outward.normalize()
            x += outward.x * notch * (1.0 - retention)
            y += outward.y * notch * (1.0 - retention)
        x *= radius
        y = -5.0 + (y + 5.0) * radius
        rear = clamp((oy + 2.0) / 26.0)
        z = rim_height(x, y) + rise + dz * retention
        if rise > 0.0:
            z += rear * 0.66
        c = mul(base_color, 0.94 + 0.075 * sin(ox * 0.18 + oy * 0.21))
        c = mix(c, (0.324, 0.135, 0.049), rear * 0.24)
        c = mix(c, UMBER, clamp(notch / 2.8) * 0.43)
        loop.append(vertex((x, y, z), c, shell=shell_mask,
                           high=0.29, rough=0.357 + rear * 0.035,
                           grain=0.96, colony=colony_field(x, y) * 0.59,
                           mud=clamp(notch * 0.27)))
    stitch(previous, previous_t, loop, outline_t)
    previous, previous_t = loop, outline_t

interior = (
    (0.901, 64), (0.837, 64), (0.766, 64), (0.695, 64),
    (0.622, 64), (0.551, 64), (0.480, 64),
    (0.410, 48), (0.340, 48), (0.270, 48),
    (0.200, 32), (0.130, 32), (0.063, 16),
)

for r, count in interior:
    loop = []
    angles = []
    for j in range(count):
        a = tau * j / count
        x, y = shell_xy(a, r)
        sculpt, high, dirt = anatomy(x, y)
        dome = 19.75 * max(0.0, 1.0 - r * r) ** 0.634
        edge_blend = clamp((1.0 - r) * 5.7)
        z = rim_height(x, y) + dome + sculpt * edge_blend

        # A shallow posterior rim channel separates the marginal lip.
        rear = clamp((y + 1.0) / 23.0)
        z -= 0.77 * rear * exp(-((r - 0.895) / 0.045) ** 2)

        pigment = 0.5 + 0.5 * sin(x * 0.055 + 0.60) * cos(y * 0.094)
        c = mix((0.140, 0.039, 0.017), BRICK, pigment * 0.78)
        c = mul(c, 1.0 - 0.245 * high)
        c = mix(c, (0.061, 0.034, 0.015), dirt * 0.47)
        c = mix(c, (0.242, 0.098, 0.029), rear * 0.069)
        loop.append(vertex((x, y, z), c, shell=1.0,
                           high=0.19 + 0.81 * high, grain=1.0,
                           rough=0.391 - 0.095 * high + 0.074 * dirt,
                           colony=colony_field(x, y), mud=dirt))
        angles.append(j / count)

    stitch(previous, previous_t, loop, angles)
    previous, previous_t = loop, angles

sculpt, high, dirt = anatomy(0.0, -5.0)
pole = vertex((0, -5.0, rim_height(0, -5.0) + 19.75 + sculpt),
              (0.137, 0.034, 0.015), shell=1.0, high=high,
              rough=0.334, colony=colony_field(0, -5), mud=dirt)

for i in range(len(previous)):
    F.append((previous[i], previous[(i + 1) % len(previous)], pole))

orient(shell_start)
shell_end = len(F)


def roof(x, y):
    highest = -1.0e8
    for f in F[shell_start:shell_end]:
        a = V[f[0]]
        for k in range(1, len(f) - 1):
            b, c = V[f[k]], V[f[k + 1]]
            den = ((b.y - c.y) * (a.x - c.x) +
                   (c.x - b.x) * (a.y - c.y))
            if abs(den) < 1.0e-10:
                continue
            u = ((b.y - c.y) * (x - c.x) +
                 (c.x - b.x) * (y - c.y)) / den
            v = ((c.y - a.y) * (x - c.x) +
                 (a.x - c.x) * (y - c.y)) / den
            w = 1.0 - u - v
            if min(u, v, w) >= -0.00001:
                highest = max(highest, u * a.z + v * b.z + w * c.z)
    return highest


# -------------------------------------------------------------------------
# Ventral thorax, sternites and pointed male abdominal apron.
# -------------------------------------------------------------------------

def ventral_paint(t, a, p, j):
    c = mix((0.386, 0.225, 0.098), CREAM, 0.42 + 0.49 * (1.0 - t))
    c = mul(c, 0.96 + 0.045 * cos(3.0 * a + t))
    return dict(color=c, rough=0.421, grain=0.67,
                high=0.24, mud=0.095 + 0.15 * t)


loft([
    ((0, 0.5, 9.0), 32.8, 25.8, 0.00),
    ((0, 0.0, 11.8), 44.4, 34.1, 0.30),
    ((0, -0.5, 19.8), 49.5, 37.5, 0.70),
    ((0, -0.5, 28.7), 44.1, 34.9, 1.00),
], 24, ventral_paint, reference=(0, 1, 0), axis=(0, 0, 1))


for side in (-1, 1):
    for i, (y, w) in enumerate(((-20.6, 19.5), (-8.0, 24.2),
                                (5.9, 23.8), (18.5, 19.1))):
        def plate_paint(t, a, p, j, i=i):
            c = mix(CREAM, IVORY, 0.32 + 0.14 * cos(a))
            return dict(color=mul(c, 0.99 - i * 0.026),
                        rough=0.407, high=0.21, grain=0.61, mud=0.13)

        loft([
            ((side * 5.6, y, 9.5), 5.0, 1.75, 0.00),
            ((side * w * 0.68, y + 0.5, 9.3 + 0.6 * (i == 0)), 6.55, 2.41, 0.50),
            ((side * (w + 6.0), y + 1.6, 12.0), 5.6, 2.1, 1.00),
        ], 6, plate_paint, axis=(side, 0, 0))


apron = [
    ((0.0, 31.0, 14.5), 5.3, 1.5, 0.00),
    ((0.0, 27.6, 10.8), 9.4, 2.0, 0.08),
    ((0.1, 23.0, 8.6), 10.7, 1.93, 0.17),
    ((0.0, 19.0, 8.1), 9.4, 1.72, 0.26),
    ((0.1, 17.6, 8.0), 9.0, 1.99, 0.29),
    ((0.0, 11.2, 7.8), 7.8, 2.03, 0.41),
    ((-0.1, 9.7, 7.9), 7.3, 1.70, 0.44),
    ((-0.1, 3.1, 7.7), 6.6, 2.00, 0.58),
    ((0.0, 1.7, 7.9), 6.1, 1.61, 0.61),
    ((0.0, -6.5, 8.1), 5.0, 1.88, 0.78),
    ((0.0, -12.9, 8.7), 3.2, 1.67, 0.91),
    ((0.0, -17.2, 9.8), 0.70, 0.72, 1.00),
]


def apron_paint(t, a, p, j):
    seam = 1.0 if j in (3, 6, 8) else 0.0
    return dict(color=mix(IVORY, (0.285, 0.159, 0.071), seam * 0.53),
                rough=0.413 + seam * 0.047, high=0.26, grain=0.63,
                mud=0.065 + seam * 0.31)


loft(apron, 8, apron_paint, axis=(0, -1, 0))


# -------------------------------------------------------------------------
# Walking limbs. Independent articulated poses and flattened podomeres.
# -------------------------------------------------------------------------

layouts = {
    -1: [
        [(36, -17, 17), (84, -25, 36), (101, -38, 29),
         (102, -61, 15), (88, -78, 0)],
        [(40, -4, 17), (91, -2, 41), (111, -10, 33),
         (116, -32, 16), (107, -53, 0)],
        [(39, 10, 17), (90, 21, 38), (111, 31, 30),
         (117, 12, 15), (109, -5, 0)],
        [(31, 21, 17), (72, 47, 34), (94, 57, 27),
         (91, 75, 15), (72, 87, 0)],
    ],
    1: [
        [(36, -17, 17), (84, -23, 38), (102, -34, 31),
         (105, -55, 16), (95, -74, 0)],
        [(40, -4, 17), (91, 2, 40), (112, -5, 32),
         (116, -26, 17), (113, -46, 0)],
        [(39, 10, 17), (87, 25, 37), (109, 37, 29),
         (116, 21, 15), (114, 2, 0)],
        [(31, 21, 17), (69, 49, 32), (87, 64, 26),
         (79, 79, 13), (59, 90, 0)],
    ],
}

merus_profile = [
    (-0.054, 0.58, 0.55),
    (0.095, 0.85, 0.86),
    (0.305, 1.00, 1.00),
    (0.605, 1.03, 0.98),
    (0.835, 0.97, 0.91),
    (0.955, 0.79, 0.79),
    (1.052, 0.53, 0.55),
]
carpus_profile = [
    (-0.145, 0.57, 0.55),
    (0.065, 0.91, 0.88),
    (0.305, 1.00, 1.00),
    (0.665, 0.98, 0.93),
    (0.890, 0.80, 0.79),
    (1.115, 0.48, 0.49),
]
propodus_profile = [
    (-0.120, 0.54, 0.53),
    (0.070, 0.88, 0.86),
    (0.240, 1.00, 1.00),
    (0.505, 0.97, 0.96),
    (0.755, 0.85, 0.84),
    (0.920, 0.68, 0.67),
    (1.100, 0.45, 0.46),
]
dactyl_profile = [
    (-0.115, 0.71, 0.69),
    (0.090, 1.00, 1.00),
    (0.335, 0.88, 0.84),
    (0.605, 0.61, 0.59),
    (0.835, 0.32, 0.33),
    (1.000, 0.050, 0.051),
]


def leg_sections(a, b, profile, width, height, bend):
    a, b, bend = Vector(a), Vector(b), Vector(bend)
    result = []
    for t, w, h in profile:
        u = clamp(t)
        p = a.lerp(b, t) + bend * (4.0 * u * (1.0 - u))
        result.append((p, width * w, height * h, t))
    return result


def leg_shape(t, a, x, z, j, k):
    ridge = 1.0 + 0.052 * cos(4.0 * a + 0.18) + 0.025 * cos(3.0 * a)
    return x * ridge, z * (ridge + 0.035 * abs(cos(a)))


def leg_painter(segment, side, index, tint):
    def paint(t, a, p, j):
        upper = 0.5 + 0.5 * sin(a)
        edge = abs(cos(a)) ** 3.4
        if segment < 3:
            joint = max(clamp((t - 0.865) / 0.125),
                        clamp((0.105 - t) / 0.155))
        else:
            joint = clamp((0.17 - t) / 0.18)

        soft = clamp((joint - 0.13) * 1.23)
        c = mix((0.322, 0.123, 0.071), tint, 0.17 + 0.83 * upper)
        c = mul(c, 0.96 + 0.066 * sin(t * 4.3 + side + index))
        c = mix(c, (0.304, 0.138, 0.068), edge * 0.19)
        c = mix(c, SKIN, soft * 0.83)
        c = mix(c, (0.589, 0.382, 0.180), joint * 0.24)
        distal = 0.0
        if segment == 3:
            distal = 0.016 + 0.91 * clamp(t)
            c = mix(c, HORN, clamp((t - 0.29) * 1.76))
        setae = edge * (0.40 if segment == 0 else 1.0)
        setae *= clamp((t + 0.04) * 6.0) * clamp((1.05 - t) * 7.0)
        return dict(color=c, limb=0.99 - 0.61 * soft, tip=distal,
                    high=0.32 + 0.34 * upper, hair=setae,
                    grain=0.91 - 0.32 * soft,
                    rough=0.351 + 0.083 * soft + 0.026 * edge,
                    mud=0.089 + 0.21 * joint)
    return paint


def bristle(root, direction, radial, length, radius):
    start = len(F)
    d = Vector(direction).normalized()
    u, v = frame(d, radial)
    base = Vector(root) - d * 0.27
    c = mul(SETAL, rng.uniform(0.78, 1.45))
    ids = []
    for j in range(3):
        a = tau * j / 3.0
        p = base + (u * cos(a) + v * sin(a)) * radius
        ids.append(vertex(p, c, rough=0.51, high=0.13, grain=0.27))
    tip = vertex(Vector(root) + d * length, mul(c, 1.29),
                 rough=0.48, high=0.12, grain=0.18)
    F.append((ids[2], ids[1], ids[0]))
    for j in range(3):
        F.append((ids[j], ids[(j + 1) % 3], tip))
    orient(start)


for side, leg_group in layouts.items():
    for index, points in enumerate(leg_group):
        points3 = [Vector((side * x, y, z)) for x, y, z in points]
        scale = (1.035, 1.00, 0.965, 0.874)[index] * rng.uniform(0.975, 1.025)
        tint = mul(mix(LEG, WINE, rng.uniform(0.18, 0.72)),
                   rng.uniform(0.94, 1.12))

        ca = Vector((side * (20.5 if index < 3 else 16.5),
                     points[0][1] * 0.76, 13.0))
        cb = points3[0].lerp(points3[1], 0.242)

        def coxa_paint(t, a, p, j):
            c = mix(CREAM, (0.312, 0.139, 0.064), 0.19 + 0.69 * t)
            return dict(color=c, limb=0.29 * t, grain=0.67,
                        rough=0.411, mud=0.17, high=0.25)

        oval(ca, cb, 8.32 * scale, 6.39 * scale, coxa_paint, sides=6)

        bends = [
            (0.0, -1.2 + index * 0.39, -6.45 + index * 0.38),
            (side * 0.91, 0.35 * (index - 1.4), 1.30),
            (side * 1.18, 0.50 * (index - 1.2), 0.70),
            (side * (2.36 if index < 3 else 1.64),
             -1.11 if index < 3 else 1.61, -0.54),
        ]
        specifications = (
            (merus_profile, 8.82, 6.65, 8),
            (carpus_profile, 7.37, 5.85, 8),
            (propodus_profile, 5.91, 4.34, 8),
            (dactyl_profile, 3.64, 2.78, 7),
        )

        for seg, (profile, width, height, sides) in enumerate(specifications):
            sections = leg_sections(points3[seg], points3[seg + 1],
                                    profile, width * scale, height * scale,
                                    bends[seg])
            if seg == 3:
                q = sections[-1]
                sections[-1] = (q[0] + Vector((0, 0, 0.14)), q[1], q[2], q[3])
            loops = loft(sections, sides, leg_painter(seg, side, index, tint),
                         deform=leg_shape)

            if seg == 2:
                edge_index = 0 if (index + (1 if side > 0 else 0)) % 2 else 4
                positions = sorted(rng.uniform(1.10, 4.85) for _ in range(6))
                for position in positions:
                    j = int(position)
                    f = position - j
                    a = V[loops[j][edge_index]]
                    b = V[loops[j + 1][edge_index]]
                    root = a.lerp(b, f)
                    centre = Vector(sections[j][0]).lerp(
                        Vector(sections[j + 1][0]), f)
                    radial = (root - centre).normalized()
                    along = (points3[seg + 1] - points3[seg]).normalized()
                    direction = (radial * rng.uniform(0.59, 1.04) +
                                 along * rng.uniform(0.45, 1.00) +
                                 Vector((0, 0, rng.uniform(-0.43, 0.23))))
                    bristle(root - radial * 0.16, direction, radial,
                            rng.uniform(1.55, 3.44),
                            rng.uniform(0.126, 0.184))


# -------------------------------------------------------------------------
# Chelipeds. The palm and immovable finger share a continuous skin.
# -------------------------------------------------------------------------

def wrist_shape(t, a, x, z, j, k):
    r = 1.0 + 0.066 * cos(3.0 * a + 0.34) + 0.037 * cos(5.0 * a)
    return x * r, z * r


def palm_shape(t, a, x, z, j, k):
    # Broad longitudinal granular crests on an angular, swollen manus.
    shoulder = clamp((0.69 - t) / 0.25)
    shoulder *= 0.65 + 0.35 * sin(pi * clamp(t * 1.6))
    crest = (0.074 * max(0.0, cos(5.0 * a - 0.52)) ** 2 +
             0.043 * cos(3.0 * a - 0.12) +
             0.025 * cos(7.0 * a + 0.35))
    factor = 1.0 + shoulder * crest
    return x * factor, z * (factor + 0.018 * shoulder * sin(a))


def claw_painter(kind, side):
    def paint(t, a, p, j):
        top = 0.5 + 0.5 * sin(a)
        underside = clamp((-sin(a) - 0.08) * 1.32)
        c = mix((0.286, 0.092, 0.044), (0.142, 0.034, 0.019), top)
        c = mix(c, (0.439, 0.217, 0.102), underside * 0.58)
        c = mul(c, 0.973 if side < 0 else 1.048)
        joint = 0.0
        distal = 0.0
        ridge = 0.0
        if kind in ("arm", "wrist"):
            joint = max(clamp((0.11 - t) * 5.5),
                        clamp((t - 0.86) * 6.9))
            c = mix(c, SKIN, joint * 0.68)
        elif kind == "manus":
            ridge = max(0.0, cos(5.0 * a - 0.52)) ** 2
            ridge *= clamp((0.66 - t) / 0.24)
            c = mix(c, (0.293, 0.111, 0.045), ridge * 0.32)
            c = mul(c, 0.968 + 0.061 * cos(3.0 * a + 0.27))
            distal = clamp((t - 0.427) / 0.56)
            c = mix(c, (0.099, 0.030, 0.012), distal * 0.71)
        elif kind == "mobile":
            distal = 0.061 + t * 0.97
            c = mix(c, (0.107, 0.032, 0.014), clamp(t * 1.14))
        return dict(color=c, limb=0.88 - 0.35 * joint, tip=distal,
                    high=clamp(0.34 + 0.42 * top + 0.28 * ridge),
                    grain=1.0 - 0.32 * joint,
                    rough=0.338 + joint * 0.079 + underside * 0.039,
                    mud=0.083 + 0.23 * joint)
    return paint


for side in (-1, 1):
    heavy = side < 0
    size = 1.0 if heavy else 0.908

    def cp(x, y, z):
        xx = x if heavy else x + 1.35
        yy = -62.0 + (y + 62.0) * (1.0 if heavy else 0.944)
        yy += -0.76 if heavy else 1.24
        zz = 23.0 + (z - 23.0) * size
        zz += 0.38 if heavy else -0.20
        if not heavy:
            zz += 0.030 * (44.0 - x)
        return Vector((side * xx, yy, zz))

    def claw_sections(data):
        return [(cp(x, y, z), w * size, h * size, t)
                for x, y, z, w, h, t in data]

    arm = [
        (27.0, -17.5, 18.9, 6.1, 5.6, -0.03),
        (33.0, -20.8, 18.5, 9.7, 8.3, 0.10),
        (42.0, -24.8, 17.9, 12.0, 9.8, 0.28),
        (52.4, -29.3, 18.0, 13.0, 11.1, 0.54),
        (62.4, -33.0, 19.9, 12.1, 11.3, 0.78),
        (68.9, -35.7, 21.6, 9.6, 9.3, 0.92),
        (73.0, -38.5, 22.6, 5.9, 6.0, 1.04),
    ]
    loft(claw_sections(arm), 9, claw_painter("arm", side),
         deform=wrist_shape)

    wrist = [
        (68.7, -30.7, 21.9, 7.1, 7.2, -0.10),
        (70.9, -36.1, 22.9, 11.9, 10.8, 0.07),
        (72.1, -42.5, 23.8, 13.6, 12.8, 0.27),
        (70.0, -49.5, 24.8, 14.4, 13.7, 0.50),
        (66.5, -55.4, 25.1, 13.3, 12.6, 0.73),
        (62.4, -60.7, 24.9, 10.8, 10.5, 0.91),
        (58.5, -64.3, 24.2, 6.7, 7.0, 1.05),
    ]
    loft(claw_sections(wrist), 10, claw_painter("wrist", side),
         deform=wrist_shape)

    # Continuous lower jaw grows out of the ventral part of the palm.
    manus = [
        (76.0, -53.7, 23.3, 4.3, 5.7, 0.000),
        (71.3, -57.7, 23.8, 10.2, 12.6, 0.060),
        (65.5, -61.5, 24.3, 14.0, 17.4, 0.135),
        (58.6, -64.7, 24.5, 16.4, 20.3, 0.220),
        (51.1, -67.4, 24.1, 17.0, 21.0, 0.305),
        (44.3, -69.7, 23.2, 16.4, 20.2, 0.390),
        (38.2, -71.6, 21.6, 14.4, 17.6, 0.460),
        (33.7, -73.2, 18.3, 12.3, 14.1, 0.515),
        (30.3, -74.8, 15.1, 10.4, 10.7, 0.565),
        (26.6, -76.4, 13.1, 9.3, 8.4, 0.620),
        (22.1, -77.9, 12.2, 8.1, 7.6, 0.685),
        (17.8, -79.0, 12.0, 6.9, 6.7, 0.750),
        (13.6, -79.7, 12.8, 5.8, 5.8, 0.815),
        (9.5, -80.0, 14.2, 4.6, 4.8, 0.875),
        (6.5, -80.0, 16.3, 3.3, 3.4, 0.930),
        (4.6, -79.8, 18.2, 2.2, 2.2, 0.974),
        (3.45, -79.5, 19.6, 0.92, 1.03, 1.000),
    ]
    loft(claw_sections(manus), 14, claw_painter("manus", side),
         axis=(-side, -0.29, 0.0), phase=pi / 14.0, deform=palm_shape)

    mobile = [
        (43.1, -70.5, 28.0, 6.7, 7.0, 0.00),
        (37.0, -72.6, 30.7, 9.6, 9.4, 0.14),
        (31.3, -74.7, 32.0, 10.0, 10.1, 0.28),
        (25.8, -76.5, 31.9, 9.2, 9.7, 0.40),
        (20.0, -78.0, 30.5, 8.0, 8.6, 0.54),
        (14.3, -79.0, 28.2, 6.6, 7.3, 0.68),
        (9.5, -79.5, 25.5, 5.0, 5.7, 0.81),
        (6.1, -79.6, 22.8, 3.3, 3.6, 0.92),
        (3.75, -79.5, 20.2, 1.24, 1.26, 1.00),
    ]
    loft(claw_sections(mobile), 10, claw_painter("mobile", side),
         axis=(-side, -0.19, -0.12), phase=pi / 10.0)

    denticles = [
        (24.3, -77.2, 19.1, 21.95, 3.05, 0.45),
        (16.4, -79.0, 17.2, 20.22, 2.62, 0.68),
        (9.7, -79.8, 17.8, 19.91, 1.90, 0.81),
        (28.0, -76.3, 23.2, 20.82, 2.84, 0.39),
        (20.1, -78.1, 22.8, 19.84, 2.61, 0.56),
    ]
    for x, y, z0, z1, radius, distal in denticles:
        direction = 1.0 if z1 > z0 else -1.0

        def tooth_paint(t, a, p, j, distal=distal):
            c = mix((0.161, 0.076, 0.029), HORN, distal)
            return dict(color=mul(c, 1.0 + 0.17 * t),
                        tip=distal, high=0.29, grain=0.49, rough=0.32)

        a = cp(x, y, z0 - direction * 0.96)
        b = cp(x - 0.48, y - 0.19, z1)
        loft([
            (a, radius * size, radius * size * 0.93, 0.0),
            (b, radius * size * 0.61, radius * size * 0.57, 1.0),
        ], 6, tooth_paint, reference=(0, 1, 0), axis=b - a)


# -------------------------------------------------------------------------
# Orbital rims, stalked eyes, mouth shields and folded sensory appendages.
# -------------------------------------------------------------------------

for side in (-1, 1):
    offset = 0.25 if side < 0 else -0.17

    def fp(x, y, z):
        return Vector((side * x, y + offset, z))

    def socket_paint(t, a, p, j):
        return dict(color=mix(RUSSET, FOLD, 0.48 + 0.21 * sin(a)),
                    grain=0.79, rough=0.393, mud=0.40, high=0.28)

    loft([
        (fp(7.3, -39.8, 32.0), 1.8, 1.9, 0.00),
        (fp(10.0, -42.0, 30.5), 2.6, 2.3, 0.24),
        (fp(14.0, -42.6, 30.1), 3.0, 2.3, 0.50),
        (fp(17.4, -41.6, 31.0), 2.6, 2.3, 0.77),
        (fp(20.5, -39.4, 33.7), 1.7, 1.6, 1.00),
    ], 6, socket_paint, axis=(side, 0, 0))

    def stalk_paint(t, a, p, j):
        return dict(color=mix((0.278, 0.129, 0.052),
                              (0.048, 0.021, 0.010), t),
                    rough=0.332, grain=0.58, high=0.33)

    oval(fp(13.1, -37.8, 29.6), fp(14.1, -43.5, 35.8),
         3.04, 2.87, stalk_paint, sides=8)

    def eye_paint(t, a, p, j):
        return dict(color=mix((0.015, 0.0079, 0.0038), EYE, clamp(t * 2.0)),
                    rough=0.142, grain=0.046, high=0.71)

    oval(fp(14.02, -42.0, 35.3), fp(14.38, -46.9, 36.65 + offset),
         3.13, 2.97, eye_paint, sides=9,
         profile=((0.0, 0.49), (0.29, 0.96), (0.66, 1.0), (1.0, 0.37)))

    def mouth_paint(t, a, p, j):
        c = mix((0.523, 0.303, 0.143), (0.161, 0.061, 0.027),
                0.29 + 0.36 * (0.5 + 0.5 * cos(a)) + 0.17 * t)
        return dict(color=c, rough=0.385, grain=0.81,
                    limb=0.34, high=0.36, mud=0.24)

    loft([
        (fp(6.5, -30.7, 13.1), 3.9, 2.9, 0.00),
        (fp(6.9, -36.4, 16.2), 6.9, 4.4, 0.22),
        (fp(6.7, -41.1, 21.2), 6.8, 4.7, 0.52),
        (fp(5.6, -43.0, 26.4), 5.6, 3.9, 0.79),
        (fp(4.7, -41.4, 30.7), 3.9, 2.7, 1.00),
    ], 8, mouth_paint, reference=(0, -1, 0), axis=(0, -0.42, 1))

    loft([
        (fp(15.9, -31.3, 15.0), 2.9, 2.5, 0.00),
        (fp(16.4, -36.2, 19.2), 4.8, 3.9, 0.32),
        (fp(14.4, -40.4, 24.4), 4.2, 3.7, 0.70),
        (fp(10.8, -42.2, 28.5), 2.3, 2.1, 1.00),
    ], 7, mouth_paint, reference=(0, -1, 0),
       axis=(-side * 0.27, -0.46, 1.0))

    loft([
        (fp(12.7, -38.7, 19.2), 1.9, 1.7, 0.00),
        (fp(10.6, -43.8, 22.6), 2.9, 2.3, 0.51),
        (fp(6.8, -45.0, 25.7), 1.5, 1.2, 1.00),
    ], 6, mouth_paint, axis=(-side * 0.5, -0.55, 0.8))

    def feeler_paint(t, a, p, j):
        return dict(color=mix((0.237, 0.095, 0.031), HORN, t),
                    rough=0.364, grain=0.41, high=0.28, limb=0.33)

    loft([
        (fp(8.0, -40.0, 29.5), 1.18, 1.10, 0.00),
        (fp(8.9, -45.0, 31.8), 0.98, 0.88, 0.27),
        (fp(13.5, -51.0, 34.1 + offset), 0.62, 0.54, 0.61),
        (fp(20.3 if side < 0 else 18.5,
            -58.4 if side < 0 else -56.4, 35.0), 0.18, 0.16, 1.00),
    ], 5, feeler_paint)

    loft([
        (fp(3.2, -40.7, 29.8), 1.06, 0.93, 0.00),
        (fp(4.0, -46.2, 32.0), 0.81, 0.69, 0.49),
        (fp(6.7, -50.5 + side * 0.74, 34.2), 0.29, 0.25, 1.00),
    ], 5, feeler_paint)


# -------------------------------------------------------------------------
# Small attached calcareous barnacles with recessed closed opercula.
# -------------------------------------------------------------------------

def barnacle(x, y, radius, height, phase):
    z = roof(x, y)
    dx = (roof(x + 0.44, y) - roof(x - 0.44, y)) / 0.88
    dy = (roof(x, y + 0.44) - roof(x, y - 0.44)) / 0.88
    normal = Vector((-dx, -dy, 1)).normalized()
    u, v = frame(normal, (0, 1, 0))
    origin = Vector((x, y, z))
    start = len(F)
    loops = []
    sides = 10
    irregular = [rng.uniform(0.90, 1.10) for _ in range(sides)]
    carbonate = (0.417, 0.341, 0.219)

    for j, (fraction, elevation) in enumerate((
        (1.03, -0.53), (0.94, 0.17), (0.60, 0.95), (0.34, 0.72)
    )):
        loop = []
        for k in range(sides):
            a = tau * k / sides + phase
            ripple = irregular[k] * (1.0 + 0.051 * (-1 if k % 2 else 1))
            radial = u * cos(a) + v * sin(a)
            rise = elevation + (0.078 * sin(3.0 * a + phase) if j >= 2 else 0.0)
            p = origin + radial * (radius * fraction * ripple) + normal * (height * rise)
            c = mul(carbonate, (0.62, 0.87, 1.14, 0.52)[j] *
                    (0.91 + 0.14 * cos(4.0 * a + phase)))
            loop.append(vertex(p, c, rough=0.496, grain=0.88,
                               high=0.22, mud=0.16 if j != 3 else 0.39))
        if loops:
            bridge(loops[-1], loop)
        loops.append(loop)

    cap(loops[0], True)
    centre = vertex(origin + normal * height * 0.52,
                    (0.063, 0.051, 0.028), rough=0.55,
                    high=0.14, grain=0.68, mud=0.44)
    for j in range(sides):
        F.append((loops[-1][j], loops[-1][(j + 1) % sides], centre))
    orient(start)


barnacle(-35.7, 9.7, 3.12, 2.20, 0.24)
barnacle(-30.6, 13.5, 2.15, 1.61, 1.09)
barnacle(-40.2, 14.4, 1.63, 1.22, 0.82)


# -------------------------------------------------------------------------
# Single mesh assembly.
# -------------------------------------------------------------------------

triangles = sum(len(f) - 2 for f in F)
assert triangles <= 9500, "Triangle count: %d" % triangles

minimum = Vector(tuple(min(p[i] for p in V) for i in range(3)))
maximum = Vector(tuple(max(p[i] for p in V) for i in range(3)))
extent = maximum - minimum
translation = Vector((-(minimum.x + maximum.x) * 0.5,
                      -(minimum.y + maximum.y) * 0.5,
                      -minimum.z))

assert extent.x <= 250.0
assert extent.y <= 190.0
assert extent.z <= 75.0

mesh = bpy.data.meshes.new("JonahCrab")
mesh.from_pydata([tuple((p + translation) * 0.001) for p in V], [], F)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
assert all(e.is_manifold for e in bm.edges), "Open anatomical surface"
bm.to_mesh(mesh)
bm.free()
mesh.update()

for polygon in mesh.polygons:
    polygon.use_smooth = True

pigment_attr = mesh.color_attributes.new(
    name="CarapacePigment", type='FLOAT_COLOR', domain='POINT')
pigment_attr.data.foreach_set("color", [x for c in pigments for x in c])


def vector_attribute(name, values):
    attr = mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT')
    attr.data.foreach_set("vector", [x for v in values for x in v])


vector_attribute("AnatomicalRegion", regions)
vector_attribute("ChitinSurface", surfaces)
vector_attribute("Weathering", weather)
vector_attribute("SetalFrame", fibres)

obj = bpy.data.objects.new("JonahCrab", mesh)
bpy.context.collection.objects.link(obj)
obj["triangle_count"] = triangles
obj["texture_resolution"] = 1024
obj["texture_set_count"] = 1
obj["target_texture_coverage"] = 0.60
obj["shell_width_m"] = 0.140
obj["shell_length_m"] = 0.092
obj["species"] = "Cancer borealis"
obj["sex"] = "Male"


# -------------------------------------------------------------------------
# Opaque, bakeable wet chitin. One Principled BSDF.
# -------------------------------------------------------------------------

mat = bpy.data.materials.new("JonahCrab_WildWetChitin")
mat.use_nodes = True
mat.diffuse_color = (0.165, 0.042, 0.022, 1.0)
mesh.materials.append(mat)

nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()
rows = {}


def node(kind, label="", col=0):
    n = nodes.new(kind)
    row = rows.get(col, 0)
    rows[col] = row + 1
    n.location = (col * 235.0, 850.0 - row * 235.0)
    if label:
        n.label = label
    return n


def put(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list, Vector)):
        if socket.type == 'RGBA':
            socket.default_value = tuple(value[:3]) + (1.0,)
        else:
            socket.default_value = tuple(value[:3])
    else:
        links.new(value, socket)


def math_node(op, a, b=None, col=1, label=""):
    n = node("ShaderNodeMath", label, col)
    n.operation = op
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    return n.outputs[0]


def add(a, b, col=1):
    return math_node('ADD', a, b, col)


def sub(a, b, col=1):
    return math_node('SUBTRACT', a, b, col)


def times(a, b, col=1):
    return math_node('MULTIPLY', a, b, col)


def maximum_of(a, b, col=1):
    return math_node('MAXIMUM', a, b, col)


def absolute(a, col=1):
    return math_node('ABSOLUTE', a, None, col)


def invert(a, col=1):
    return sub(1.0, a, col)


def smooth(value, low, high, col=1, label=""):
    n = node("ShaderNodeMapRange", label, col)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    put(n.inputs["Value"], value)
    put(n.inputs["From Min"], low)
    put(n.inputs["From Max"], high)
    put(n.inputs["To Min"], 0.0)
    put(n.inputs["To Max"], 1.0)
    return n.outputs["Result"]


def vm(op, a, b, col=1, label=""):
    n = node("ShaderNodeVectorMath", label, col)
    n.operation = op
    put(n.inputs[0], a)
    if op == 'SCALE':
        put(n.inputs["Scale"], b)
    else:
        put(n.inputs[1], b)
    return n.outputs["Vector"]


def mix_color(a, b, factor, col=1, label="", mode='MIX'):
    n = node("ShaderNodeMixRGB", label, col)
    n.blend_type = mode
    n.use_clamp = False
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def color_scale(color, factor, col=1, label=""):
    return mix_color(color, factor, 1.0, col, label, 'MULTIPLY')


def attribute(name, col=-7):
    n = node("ShaderNodeAttribute", name, col)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n


def separate(vector, col=-6, label=""):
    n = node("ShaderNodeSeparateXYZ", label, col)
    put(n.inputs[0], vector)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def noise(coordinate, scale, detail=2.0, roughness=0.55,
          distortion=0.0, col=-3, label=""):
    n = node("ShaderNodeTexNoise", label, col)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], coordinate)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Detail"], detail)
    put(n.inputs["Roughness"], roughness)
    put(n.inputs["Distortion"], distortion)
    return n.outputs["Fac"], n.outputs["Color"]


def voronoi(coordinate, scale, col=-2, label=""):
    n = node("ShaderNodeTexVoronoi", label, col)
    n.voronoi_dimensions = '3D'
    n.feature = 'F1'
    n.distance = 'EUCLIDEAN'
    put(n.inputs["Vector"], coordinate)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Randomness"], 1.0)
    return n.outputs["Distance"], n.outputs["Color"]


tex = node("ShaderNodeTexCoord", "Object-space biological scale", -8)
P = vm('SCALE', tex.outputs["Object"], 1000.0, -7)
P = vm('SUBTRACT', P, tuple(translation), -6)
X, Y, Z = separate(P, -5, "Anatomical coordinates")

base = attribute("CarapacePigment").outputs["Color"]
shell, limb, distal = separate(attribute("AnatomicalRegion").outputs["Vector"])
high, hair, grain = separate(attribute("ChitinSurface").outputs["Vector"])
rough_base, colony, mud = separate(attribute("Weathering").outputs["Vector"])
fibre_position = attribute("SetalFrame").outputs["Vector"]

broad, broad_rgb = noise(P, 0.052, 3.0, 0.61, 0.47, -4,
                         "Wide biological pigment variation")
patch, patch_rgb = noise(P, 0.105, 2.5, 0.63, 0.34, -4,
                         "Uneven old cuticle")
mottle, mottle_rgb = noise(P, 0.275, 2.7, 0.64, 0.41, -4,
                           "Mineral mottling")
fine, fine_rgb = noise(P, 1.04, 2.4, 0.62, 0.19, -4,
                       "Fine cuticle")
pore, pore_rgb = noise(P, 1.85, 1.8, 0.57, 0.18, -4,
                       "Small surface granulation")
warp, warp_rgb = noise(P, 0.147, 2.5, 0.61, 0.34, -4,
                       "Chromatophore distortion")

# Spatially varied umber, plum and brick pigments.

value = add(0.525, times(broad, 0.603, -3), -2)
value = add(value, times(mottle, 0.315, -3), -1)
value = add(1.0, times(sub(value, 1.0, -1), grain, 0), 1)
color = color_scale(base, value, 2, "Uneven natural pigment")

brick_patch = times(smooth(patch, 0.49, 0.729, 0), shell, 1)
color = mix_color(color, (0.217, 0.050, 0.020),
                  times(brick_patch, 0.42, 2), 3, "Brick-brown cuticle")

umber_mask = times(invert(smooth(broad, 0.255, 0.507, 0), 1), shell, 2)
color = mix_color(color, (0.084, 0.036, 0.013),
                  times(umber_mask, 0.52, 3), 4, "Dull umber regions")

plum_mask = times(smooth(patch, 0.448, 0.702, 1), limb, 2)
color = mix_color(color, (0.094, 0.027, 0.033),
                  times(plum_mask, 0.44, 3), 5, "Purple-brown limbs")

warp_vector = vm('SUBTRACT', warp_rgb, (0.5, 0.5, 0.5), -3)
warped = vm('ADD', P, vm('SCALE', warp_vector, 3.68, -2), -1)

# Irregular, differently sized yellow pigment islands.
large_d, large_rgb = voronoi(warped, 0.192, 0, "Large pale islands")
small_d, small_rgb = voronoi(warped, 0.358, 0, "Small ochre inclusions")
lr, lg, lb = separate(large_rgb, 1)
sr, sg, sb = separate(small_rgb, 1)

large_radius = add(0.134, times(lr, 0.260, 2), 3)
large_boundary = sub(large_d, large_radius, 4)
large_boundary = add(large_boundary, times(sub(fine, 0.5, 2), 0.105, 3), 5)
large_spot = invert(smooth(large_boundary, -0.078, 0.087, 6), 7)
large_spot = times(large_spot, smooth(lg, 0.19, 0.43, 5), 8)

small_radius = add(0.138, times(sr, 0.206, 2), 3)
small_boundary = sub(small_d, small_radius, 4)
small_spot = invert(smooth(small_boundary, -0.096, 0.112, 5), 6)
small_spot = times(small_spot, smooth(sg, 0.275, 0.593, 5), 7)
small_spot = times(small_spot, 0.78, 8)

colony_mask = add(colony, times(sub(warp, 0.50, 2), 1.04, 3), 4)
colony_mask = smooth(colony_mask, 0.135, 0.710, 5, "Broken curved colonies")
colony_mask = times(colony_mask, smooth(patch, 0.226, 0.531, 5), 6)

spots = maximum_of(large_spot, small_spot, 9)
spots = times(spots, colony_mask, 10)
spots = times(spots, shell, 11)

spot_color = mix_color((0.390, 0.204, 0.046), (0.746, 0.537, 0.220),
                       add(times(lb, 0.56, 5), times(mottle, 0.44, 6), 7),
                       8, "Ochre and pale yellow variation")
color = mix_color(color, spot_color, times(spots, 0.92, 12), 13,
                  "Dorsal chromatophores")

# Small irregular limb inclusions survive the shared game texture.
leg_mottle = add(times(mottle, 0.59, 1), times(fine, 0.41, 1), 2)
leg_mottle = smooth(leg_mottle, 0.518, 0.676, 3)
leg_mottle = times(leg_mottle, limb, 4)
leg_mottle = times(leg_mottle, smooth(broad, 0.245, 0.568, 4), 5)

leg_inclusions = times(small_spot, times(limb, 0.68, 5), 9)
leg_inclusions = times(leg_inclusions, smooth(warp, 0.367, 0.651, 5), 10)
leg_pattern = maximum_of(leg_mottle, leg_inclusions, 11)
color = mix_color(color, (0.472, 0.261, 0.079),
                  times(leg_pattern, 0.62, 12), 14, "Yellowish limb mottling")

# Short brown setae follow the edge of each individual segment.
fibre_coord = vm('MULTIPLY', fibre_position, (1.32, 0.205, 0.245), -4)
fibre_coord = vm('ADD', fibre_coord, vm('SCALE', warp_vector, 0.87, -3), -2)
setal_noise, _ = noise(fibre_coord, 0.94, 1.7, 0.57, 0.37, -1,
                       "Fine longitudinal setae")
setae = times(hair, smooth(setal_noise, 0.491, 0.672, 0), 1)
setae = times(setae, smooth(mottle, 0.261, 0.587, 1), 2)
color = mix_color(color, (0.064, 0.027, 0.010),
                  times(setae, 0.89, 3), 15, "Brown setal fringe")

# Cream sternites carry faint iron-coloured organic staining.
neutral = invert(smooth(add(shell, limb, 0), 0.076, 0.672, 1), 2)
stain = times(neutral, smooth(broad, 0.526, 0.756, 2), 3)
stain = times(stain, smooth(mottle, 0.354, 0.672, 3), 4)
stain = times(stain, grain, 5)
color = mix_color(color, (0.261, 0.099, 0.028),
                  times(stain, 0.36, 6), 16, "Faint ventral staining")

# Sternites: brown sutures between the plates and a finely pitted, slightly warmer cuticle.
below = times(neutral, invert(smooth(Z, 15.0, 19.0, 2), 3), 4)
sideways = absolute(X, 1)
suture = None                             # 1 in the seams between the breast plates
for seam_y in (-27.4, -14.0, -0.8, 12.6, 25.0):
    line = add(absolute(sub(sub(Y, times(sideways, 0.035, 1), 1), seam_y, 2), 3), times(sub(mottle, 0.5, 1), 0.9, 2), 4)
    line = invert(smooth(line, 0.15, 1.35, 5), 6)
    suture = line if suture is None else maximum_of(suture, line, 7)
suture = times(times(suture, smooth(sideways, 4.0, 8.0, 2), 8), below, 9)
color = mix_color(color, (0.44, 0.27, 0.13), times(times(below, smooth(patch, 0.36, 0.70, 3), 4), 0.45, 5), 16, "Warm blotches below")
color = mix_color(color, (0.150, 0.070, 0.026), times(suture, 0.72, 10), 16, "Brown sutures below")

mud_mask = times(mud, smooth(mottle, 0.218, 0.695, 2), 3)
mud_mask = times(mud_mask, add(0.60, times(patch, 0.75, 3), 4), 5)
color = mix_color(color, (0.056, 0.039, 0.017),
                  times(mud_mask, 0.58, 6), 17, "Fine sediment in grooves")

# One tapered, healed scar with a soft irregular boundary.
scar_x = add(X, 28.8, -3)
scar_y = add(Y, 8.8, -3)
scar_axis = add(scar_y, times(scar_x, 0.47, -2), -1)
scar_curve = times(times(scar_x, scar_x, -2), 0.020, -1)
scar_axis = sub(scar_axis, scar_curve, 0)
scar_axis = add(scar_axis, times(sub(mottle, 0.5, -1), 1.45, 0), 1)
scar_width = invert(smooth(absolute(scar_axis, 2), 0.33, 1.49, 3), 4)
scar_end = invert(smooth(absolute(scar_x, 1), 5.50, 9.80, 2), 3)
scar = times(times(scar_width, scar_end, 5), shell, 6)
scar = times(scar, smooth(Z, 36.0, 43.0, 5), 7)
scar = times(scar, add(0.57, times(patch, 0.75, 6), 7), 8)
color = mix_color(color, (0.286, 0.151, 0.063),
                  times(scar, 0.65, 9), 18, "Dull healed scar")

# Worn high regions, without repeated line motifs.
scuff_coord = vm('MULTIPLY', warped, (0.086, 0.322, 0.147), 1)
scuff_noise, _ = noise(scuff_coord, 1.0, 2.2, 0.59, 0.53, 2,
                       "Irregular cuticle abrasion")
scuff = smooth(scuff_noise, 0.599, 0.748, 3)
scuff = times(scuff, smooth(warp, 0.453, 0.674, 3), 4)
scuff = times(scuff, high, 5)
scuff = times(scuff, maximum_of(shell, limb, 5), 6)
color = mix_color(color, (0.348, 0.190, 0.076),
                  times(scuff, 0.50, 7), 19, "Old surface scuffs")

# Black keratinised fingers with a ragged but distinct pigment edge.
boundary = add(distal, times(sub(mottle, 0.5, 0), 0.301, 1), 2)
boundary = add(boundary, times(sub(fine, 0.5, 1), 0.084, 2), 3)
boundary = add(boundary, times(sub(patch, 0.5, 1), 0.106, 2), 4)
dark_tip = smooth(boundary, 0.365, 0.432, 5, "Uneven dark finger boundary")

horn_color = mix_color((0.0068, 0.0038, 0.0025),
                       (0.039, 0.013, 0.0055),
                       smooth(mottle, 0.228, 0.757, 4), 5,
                       "Dark brown horn")
horn_color = mix_color(horn_color, (0.0047, 0.0028, 0.0020),
                       times(smooth(distal, 0.50, 0.94, 5), 0.65, 6), 7)
color = mix_color(color, horn_color, dark_tip, 20, "Dark claw tips")

# Multi-scale, uneven low granules, most prominent over the dorsal lobes.
grain_d, grain_rgb = voronoi(warped, 0.748, -1, "Coarse cuticle granules")
grain_random, grain_green, _ = separate(grain_rgb, 0)
grain_radius = add(0.156, times(grain_random, 0.232, 1), 2)
grain_edge = sub(grain_d, grain_radius, 3)
granules = invert(smooth(grain_edge, -0.125, 0.167, 4), 5)
granules = times(granules, add(0.42, times(grain_green, 0.69, 3), 4), 6)

coarse_amount = times(high, shell, 3)
coarse_amount = add(0.13, times(coarse_amount, 0.91, 4), 5)
coarse_amount = add(coarse_amount, times(limb, 0.18, 4), 6)
granule_height = times(granules, coarse_amount, 7)

micro_height = add(times(fine, 0.48, 4), times(pore, 0.38, 4), 5)
micro_height = times(micro_height, add(0.67, times(patch, 0.62, 5), 6), 7)
height = add(micro_height, times(granule_height, 0.78, 8), 9)
height = add(height, times(setae, 0.34, 7), 10)
height = sub(height, times(scar, 0.34, 9), 11)
height = sub(height, times(scuff, 0.17, 8), 12)
height = times(height, grain, 13)
height = sub(height, times(suture, 1.1, 12), 14)

bump = node("ShaderNodeBump", "Uneven granular exoskeleton", 22)
put(bump.inputs["Strength"], 0.79)
put(bump.inputs["Distance"], 0.000375)
put(bump.inputs["Height"], height)

# Local water retention breaks the highlight into uneven wet and dull areas.
roughness = add(rough_base, times(sub(mottle, 0.5, 4), 0.198, 5), 6)
roughness = add(roughness, times(sub(fine, 0.5, 5), 0.094, 6), 7)
roughness = add(roughness, times(mud_mask, 0.125, 6), 8)
roughness = add(roughness, times(scar, 0.122, 9), 10)
roughness = add(roughness, times(scuff, 0.093, 8), 11)
roughness = add(roughness, times(setae, 0.132, 7), 12)
roughness = sub(roughness, times(dark_tip, 0.053, 8), 13)
roughness = sub(roughness, times(granule_height, 0.055, 8), 14)

wet_patch = times(smooth(patch, 0.44, 0.705, 4), high, 5)
wet_patch = times(wet_patch, maximum_of(shell, limb, 5), 6)
roughness = sub(roughness, times(wet_patch, 0.058, 7), 15)
roughness = maximum_of(roughness, 0.118, 16)
roughness = math_node('MINIMUM', roughness, 0.645, 17)

bsdf = node("ShaderNodeBsdfPrincipled", "Living wet Jonah crab", 24)
put(bsdf.inputs["Base Color"], color)
put(bsdf.inputs["Metallic"], 0.0)
put(bsdf.inputs["Roughness"], roughness)
put(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Surface", 26)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

mesh.update()
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 9500
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
