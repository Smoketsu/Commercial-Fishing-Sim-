import bpy
import bmesh
import mathutils
import math
import random

random.seed(1967)

# Sockeye salmon in ocean-phase colour.
# Construction coordinates are millimetres.
# Mesh coordinates are metres, with the nose at the origin.

pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp

verts = []
faces = []
pigments = []
surfaces = []
skins = []
rays = []
eyes = []
meridians = []
hard_edges = set()
seam_edges = set()


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def blend(a, b, t):
    t = clamp(t)
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def tint(c, f):
    return tuple(max(0.0, x * f) for x in c)


def ss(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def vertex(p, colour, rough=0.185, metal=0.0, scale=0.0,
           skin=(0.0, 0.0, 0.0), ray=(0.0, 0.0, 0.0),
           eye=(0.0, 0.0, 0.0), meridian=None):
    i = len(verts)
    verts.append(tuple(x * 0.001 for x in p))
    pigments.append((*colour, 1.0))
    surfaces.append((rough, metal, scale))
    skins.append(skin)
    rays.append(ray)
    eyes.append(eye)
    meridians.append(p[2] if meridian is None else meridian)
    return i


def face(*indices):
    result = []
    for i in indices:
        if not result or result[-1] != i:
            result.append(i)
    if len(result) > 1 and result[0] == result[-1]:
        result.pop()
    if len(set(result)) >= 3:
        faces.append(tuple(result))


def sharp(a, b):
    if a != b:
        hard_edges.add(tuple(sorted((a, b))))


def seam(a, b):
    if a != b:
        seam_edges.add(tuple(sorted((a, b))))


def seam_ring(row):
    for i in range(len(row)):
        seam(row[i], row[(i + 1) % len(row)])


def seam_path(row):
    for a, b in zip(row, row[1:]):
        seam(a, b)


def bridge(a, b, closed=True):
    assert len(a) == len(b)
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        face(a[i], a[j], b[j], b[i])


def cap(ring, center):
    for i in range(len(ring)):
        face(ring[i], ring[(i + 1) % len(ring)], center)


def triangle_count():
    return sum(len(f) - 2 for f in faces)


def lookup(table, y):
    if y <= table[0][0]:
        return table[0][1:]
    for a, b in zip(table, table[1:]):
        if y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            return tuple(lerp(x, z, t) for x, z in zip(a[1:], b[1:]))
    return table[-1][1:]


# ---------------------------------------------------------------------------
# Body proportions
# ---------------------------------------------------------------------------

# Y, half breadth, dorsal height, ventral depth, lateral centre.
body_table = [
    (66,  20.8, 34.7, 33.2, -9.6),
    (76,  23.0, 38.2, 36.9, -6.3),
    (86,  25.1, 41.9, 40.8, -3.3),
    (98,  27.4, 46.4, 45.7, -1.2),
    (110, 29.0, 50.8, 50.5, -0.3),
    (122, 30.5, 54.6, 54.6,  0.0),
    (136, 32.0, 58.3, 58.3,  0.0),
    (150, 33.3, 61.4, 61.4,  0.0),
    (164, 34.3, 64.0, 64.0,  0.0),
    (178, 35.0, 66.0, 66.0,  0.0),
    (192, 35.6, 67.5, 67.5,  0.0),
    (206, 35.9, 68.5, 68.5,  0.0),
    (220, 36.0, 69.0, 69.0,  0.0),
    (234, 35.9, 68.9, 68.9,  0.0),
    (248, 35.6, 68.3, 68.3,  0.0),
    (262, 35.0, 67.3, 67.3,  0.0),
    (276, 34.3, 65.9, 65.9,  0.0),
    (290, 33.4, 64.2, 64.2,  0.0),
    (304, 32.3, 62.1, 62.1,  0.0),
    (318, 31.1, 59.8, 59.8,  0.0),
    (332, 29.7, 57.2, 57.2,  0.0),
    (346, 28.1, 54.4, 54.4,  0.0),
    (360, 26.4, 51.3, 51.3,  0.0),
    (374, 24.5, 47.9, 47.9,  0.0),
    (388, 22.6, 44.3, 44.3,  0.0),
    (402, 20.5, 40.4, 40.4,  0.0),
    (416, 18.4, 36.3, 36.3,  0.0),
    (430, 16.3, 32.0, 32.0,  0.0),
    (444, 14.2, 27.9, 27.9,  0.0),
    (458, 12.3, 24.3, 24.3,  0.0),
    (472, 10.8, 21.6, 21.6,  0.0),
    (486,  9.5, 20.0, 20.0,  0.0),
    (500,  8.3, 20.8, 20.8,  0.0),
]

# Y, half breadth, crown, upper lip, lower lip, chin depth.
head_table = [
    (0.0,  0.0,  0.0,  0.0, -5.4,  6.0),
    (2.0,  4.7,  3.8, -0.9, -5.6,  7.0),
    (5.0,  7.5,  6.7, -1.6, -5.9,  8.9),
    (7.0,  8.6,  8.2, -2.0, -6.2, 10.5),
    (10.0, 9.9, 10.3, -2.5, -6.7, 12.7),
    (17.0,12.2, 14.7, -3.3, -7.3, 16.1),
    (26.0,14.2, 19.4, -4.2, -8.0, 19.6),
    (36.0,16.1, 23.8, -5.3, -8.9, 23.3),
    (46.0,17.8, 27.8, -6.5, -9.5, 26.8),
    (55.0,19.2, 31.0, -7.8, -10.0, 29.8),
    (62.0,20.2, 33.3, -8.9, -10.0, 32.0),
    (66.0,20.8, 34.7, -9.6, -9.6, 33.2),
]


def section(y):
    if y < 66.0:
        w, top, up, low, bottom = lookup(head_table, y)
        return w, top, bottom, up
    return lookup(body_table, y)


def profile_x(y, z):
    w, top, bottom, center = section(y)
    if y < 66.0:
        w0, top, up, low, bottom = lookup(head_table, y)
        if z < low:
            w = w0 * lerp(0.925, 1.0, ss(40, 66, y))
            center = low

    h = top - center if z >= center else bottom + center
    s = clamp(abs(z - center) / max(0.01, h))

    for k in range(5):
        a = k * pi / 10.0
        b = (k + 1) * pi / 10.0
        if s <= sin(b) + 1.0e-7:
            t = (s - sin(a)) / (sin(b) - sin(a))
            return w * lerp(max(0.0, cos(a)) ** 0.945,
                            max(0.0, cos(b)) ** 0.945, t)
    return 0.0


def natural_colour(y, z, side):
    w, top, bottom, center = section(y)
    h = z / max(1.0, top if z >= 0 else bottom)
    h += 0.012 * sin(y * 0.054 + side * 1.34)
    h += 0.008 * sin(y * 0.091 - side * 0.78)

    c = blend((0.825, 0.846, 0.790),
              (0.695, 0.749, 0.722), ss(-0.94, -0.46, h))
    c = blend(c, (0.564, 0.674, 0.715), ss(-0.46, 0.15, h))
    c = blend(c, (0.225, 0.392, 0.454), ss(0.21, 0.48, h))
    c = blend(c, (0.036, 0.153, 0.179), ss(0.40, 0.65, h))
    c = blend(c, (0.009, 0.045, 0.072), ss(0.59, 0.87, h))
    c = blend(c, (0.005, 0.020, 0.034), ss(0.84, 1.00, h))

    head = blend((0.643, 0.651, 0.564),
                 (0.370, 0.449, 0.404), ss(-0.64, 0.04, h))
    head = blend(head, (0.100, 0.176, 0.169),
                 ss(-0.03, 0.43, h))
    head = blend(head, (0.012, 0.043, 0.050),
                 ss(0.38, 0.92, h))
    c = blend(head, c, ss(40.0, 131.0, y))

    transition = ss(459.0, 518.0, y)
    tail = blend((0.292, 0.373, 0.356),
                 (0.056, 0.120, 0.131), ss(-0.76, 0.82, h))
    return blend(c, tail, transition * 0.80)


def body_vertex(x, y, z, coverage=1.0, colour=None,
                skin_weight=1.0, rough=None, metal=None):
    w, top, bottom, center = section(y)
    h = z / max(1.0, top if z >= 0 else bottom)
    side = -1.0 if x < 0 else 1.0
    c = natural_colour(y, z, side) if colour is None else colour

    sc = ss(100.0, 145.0, y)
    sc *= 1.0 - 0.68 * ss(450.0, 510.0, y)
    sc *= coverage

    if metal is None:
        metal = 0.025 + 0.164 * exp(-((h + 0.015) / 0.57) ** 2)
        metal *= 0.42 + 0.58 * ss(36.0, 126.0, y)

    if rough is None:
        rough = 0.143 + 0.031 * abs(h)

    arc = math.asin(clamp(h, -1.0, 1.0)) * (0.655 * top + 0.345 * w)

    return vertex(
        (x, y, z), c, rough, metal, sc,
        skin=(h, skin_weight, ss(43, 130, y)),
        meridian=arc)


# ---------------------------------------------------------------------------
# Open mouth and jaw surfaces
# ---------------------------------------------------------------------------

mouth_dark = (0.053, 0.024, 0.030)
mouth_mid = (0.131, 0.065, 0.072)
upper_rows = []
lower_rows = []


def jaw_row(y, upper, shared=None):
    w, top, up, low, bottom = lookup(head_table, y)

    if not upper:
        w *= lerp(0.925, 1.0, ss(40, 66, y))

    center = up if upper else low
    height = top - up if upper else bottom + low
    direction = 1.0 if upper else -1.0
    row = []

    for k in range(11):
        if shared is not None and k in (0, 10):
            row.append(shared[k])
            continue

        a = k * pi / 10.0
        x = w * math.copysign(abs(cos(a)) ** 0.945, cos(a))
        z = center + direction * height * sin(a)

        if k in (0, 10):
            c = (0.205, 0.194, 0.154) if upper else (0.395, 0.370, 0.295)
            side = -1.0 if x < 0 else 1.0
            c = blend(c, natural_colour(y, z, side), ss(47, 66, y) * 0.58)
            row.append(vertex((x, y, z), c, 0.17, 0.023))
        else:
            row.append(body_vertex(x, y, z, 0.0))

    vault = min(5.0, w * 0.27, height * 0.51)
    vault *= 1.0 if upper else 0.82

    for u in (-0.945, -0.665, 0.0, 0.665, 0.945):
        x = w * u

        if abs(u) > 0.90:
            z = center + direction * (
                0.09 * vault - 0.21 * (1.0 - ss(47, 66, y)))
            col = blend((0.221, 0.181, 0.149), mouth_mid, 0.47)
        else:
            z = center + direction * vault * (1.0 - u * u)
            col = blend(mouth_mid, mouth_dark,
                        0.29 + 0.57 * ss(8, 64, y))

        row.append(vertex((x, y, z), col, 0.225))

    return row


for y in (2, 5, 10, 17, 26, 36, 46, 55, 62, 66):
    row = jaw_row(y, True)
    if upper_rows:
        bridge(upper_rows[-1], row)
    upper_rows.append(row)

nose = vertex((0.0, 0.0, 0.0), (0.164, 0.193, 0.157), 0.15)
cap(upper_rows[0], nose)

for y in (7, 10, 17, 26, 36, 46, 55, 62, 66):
    row = jaw_row(y, False, upper_rows[-1] if y == 66 else None)
    if lower_rows:
        bridge(lower_rows[-1], row)
    lower_rows.append(row)

chin = vertex((0.0, 4.6, -6.2), (0.413, 0.376, 0.299), 0.175)
cap(lower_rows[0], chin)

bridge(upper_rows[-1][10:] + [upper_rows[-1][0]],
       lower_rows[-1][10:] + [lower_rows[-1][0]], False)

for rows, tip in ((upper_rows, nose), (lower_rows, chin)):
    for a, b in zip(rows, rows[1:]):
        sharp(a[11], b[11])
        sharp(a[15], b[15])
        seam(a[11], b[11])
        seam(a[15], b[15])
        seam(a[5], b[5])

    seam(tip, rows[0][5])
    seam(tip, rows[0][11])
    seam(tip, rows[0][15])
    seam_path(rows[-1][10:] + [rows[-1][0]])

trunk = [
    upper_rows[-1][:11] + list(reversed(lower_rows[-1][1:10]))
]

for y, w, top, bottom, center in body_table[1:]:
    row = []
    for k in range(20):
        a = k * pi / 10.0
        x = w * math.copysign(abs(cos(a)) ** 0.945, cos(a))
        z = center + sin(a) * (
            top - center if sin(a) >= 0 else bottom + center)
        row.append(body_vertex(x, y, z))

    bridge(trunk[-1], row)
    trunk.append(row)

# Atlas boundaries follow the dorsal and ventral midlines.
# Compact flank regions are separated at existing transverse rings.
# No UV coordinates are created.

for a, b in zip(trunk, trunk[1:]):
    seam(a[5], b[5])
    seam(a[15], b[15])

for row, station in zip(trunk, body_table):
    if station[0] in (122, 304, 500):
        seam_ring(row)


# ---------------------------------------------------------------------------
# Tongue and recessed teeth
# ---------------------------------------------------------------------------

tongue_rows = []

for y, width, thick in (
    (14, 2.0, 0.35),
    (19, 4.1, 0.63),
    (27, 5.8, 0.82),
    (38, 7.1, 0.98),
    (50, 7.5, 1.02),
    (61, 6.7, 0.72),
):
    w, top, up, low, bottom = lookup(head_table, y)
    vault = min(5.0, 0.25 * w, (bottom + low) * 0.51) * 0.82
    cz = low - 0.57 * vault
    row = []

    for k in range(8):
        a = k * 2.0 * pi / 8.0
        x = width * cos(a)
        z = cz + thick * sin(a)
        col = blend((0.101, 0.043, 0.047),
                    (0.234, 0.127, 0.120), 0.5 + 0.5 * sin(a))
        row.append(vertex((x, y, z), col, 0.21))

    if tongue_rows:
        bridge(tongue_rows[-1], row)
        seam(tongue_rows[-1][0], row[0])
        seam(tongue_rows[-1][4], row[4])

    tongue_rows.append(row)

tongue_front = vertex((0, 11.8, -7.8), (0.177, 0.089, 0.081), 0.21)
tongue_back = vertex((0, 64.5, -12.3), mouth_dark, 0.23)

cap(tongue_rows[0], tongue_front)
cap(tongue_rows[-1], tongue_back)

for k in (0, 4):
    seam(tongue_front, tongue_rows[0][k])
    seam(tongue_back, tongue_rows[-1][k])

for side in (-1, 1):
    for y0 in (13.0, 18.5, 24.1, 30.2, 36.4, 42.1, 47.3):
        y = y0 + random.uniform(-0.58, 0.58)
        w, top, up, low, bottom = lookup(head_table, y)
        u = random.uniform(0.725, 0.785)
        x = side * w * u
        vault = min(5.0, 0.27 * w, (top - up) * 0.51)
        z = up + vault * (1.0 - u * u) + 0.19
        r = random.uniform(0.28, 0.37)
        base = []

        for k in range(4):
            a = k * pi / 2.0
            base.append(vertex(
                (x + r * cos(a), y + r * sin(a), z),
                (0.462, 0.426, 0.321), 0.22))

        tip = vertex(
            (x - side * 0.27, y + 0.39,
             z - random.uniform(1.10, 1.49)),
            (0.660, 0.604, 0.464), 0.19)

        face(*base)
        cap(base, tip)
        seam_path(base)
        seam(base[0], tip)


# ---------------------------------------------------------------------------
# Domed eyes and nostrils
# ---------------------------------------------------------------------------

def build_eye(side):
    cy, cz = 43.8, 9.55
    count = 20
    rows = []

    profiles = [
        (3.75, 2.87, (0.006, 0.008, 0.007), 0.046, 1.0),
        (6.45, 1.99, (0.281, 0.248, 0.134), 0.052, 1.0),
        (7.98, 0.83, (0.064, 0.071, 0.047), 0.073, 1.0),
        (8.52, 1.06, (0.090, 0.109, 0.086), 0.130, 0.0),
        (9.35, 0.68, (0.220, 0.249, 0.195), 0.155, 0.0),
        (10.3, -0.51, (0.168, 0.209, 0.174), 0.165, 0.0),
    ]

    for radius, lift, colour, rough, mask in profiles:
        row = []

        for k in range(count):
            a = k * 2.0 * pi / count
            dy = radius * cos(a)
            dz = radius * sin(a)
            y, z = cy + dy, cz + dz
            x = side * (profile_x(y, z) + lift)
            col = colour

            if radius > 8.0:
                col = blend(col, natural_colour(y, z, side),
                            0.19 if radius < 9.0 else 0.61)
                col = tint(col, 1.0 - 0.21 * sin(a))

            row.append(vertex(
                (x, y, z), col, rough, 0.01,
                eye=(dy / 7.98, dz / 7.98, mask)))

        if rows:
            bridge(rows[-1], row)
        rows.append(row)

    apex = vertex(
        (side * (profile_x(cy, cz) + 3.28), cy, cz),
        (0.001, 0.002, 0.002), 0.042,
        eye=(0.0, 0.0, 1.0))

    back = vertex(
        (side * (profile_x(cy, cz) - 4.5), cy, cz),
        (0.023, 0.030, 0.022), 0.19)

    cap(rows[0], apex)
    cap(rows[-1], back)
    seam_ring(rows[-1])


def build_nostril(side):
    cy, cz = 22.7, 7.1
    rows = []

    for f, lift, col in (
        (1.0, -0.24, (0.114, 0.160, 0.130)),
        (0.77, 0.48, (0.159, 0.198, 0.156)),
        (0.51, 0.21, (0.033, 0.047, 0.037)),
    ):
        row = []

        for k in range(9):
            a = k * 2.0 * pi / 9.0
            y = cy + 2.75 * f * cos(a)
            z = cz + 1.41 * f * sin(a) + 0.43 * f * cos(a)
            x = side * (profile_x(y, z) + lift)
            row.append(vertex((x, y, z), col, 0.19))

        if rows:
            bridge(rows[-1], row)
        rows.append(row)

    cap(rows[-1], vertex(
        (side * (profile_x(cy, cz) + 0.045), cy, cz),
        (0.007, 0.012, 0.009), 0.23))

    cap(rows[0], vertex(
        (side * (profile_x(cy, cz) - 1.5), cy, cz),
        (0.047, 0.068, 0.054), 0.21))

    seam_ring(rows[0])


for side in (-1, 1):
    build_eye(side)
    build_nostril(side)


# ---------------------------------------------------------------------------
# Swept opercula and integrated cheek plates
# ---------------------------------------------------------------------------

operculum_outline = [
    (61.0, 4.5), (62.0, 13.4), (67.0, 22.0), (76.0, 29.9),
    (85.6, 34.8), (94.0, 36.2), (101.5, 34.8), (108.0, 30.3),
    (113.0, 24.1), (116.7, 16.6), (119.2, 7.8), (120.3, -1.8),
    (119.1, -11.6), (115.1, -21.6), (108.3, -30.6), (99.0, -37.3),
    (88.7, -39.6), (78.7, -34.0), (71.0, -24.2), (65.3, -10.7),
]

cheek_outline = [
    (42.0, -4.0), (48.3, -0.9), (54.3, 2.5),
    (62.8, 7.1), (72.0, 11.4), (79.5, 9.5),
    (84.3, 1.0), (84.0, -9.7), (79.2, -20.5),
    (72.0, -23.0), (64.0, -15.3), (55.0, -8.6),
]


def build_gill(side):
    cy, cz = 91.3, -2.2
    rows = []

    profiles = [
        (0.47, 1.24, 0),
        (0.78, 1.04, 0),
        (0.955, 0.84, 1),
        (1.0, 0.64, 2),
        (0.989, 0.21, 3),
        (1.019, -0.63, 4),
    ]

    for fraction, lift, kind in profiles:
        row = []

        for by, bz in operculum_outline:
            y = lerp(cy, by, fraction)
            z = lerp(cz, bz, fraction)
            rear = ss(86.0, 116.0, by)
            lower = ss(-8.0, -36.0, bz) * ss(72.0, 92.0, by)
            exposed = clamp(0.98 * rear + 0.63 * lower)
            transition = ss(0.50, 0.98, fraction)

            if kind == 0:
                elevation = lift + 0.27 * exposed
            elif kind == 1:
                elevation = lift + 0.73 * exposed
            elif kind == 2:
                elevation = lift + 1.57 * exposed
            elif kind == 3:
                elevation = lift + 0.76 * exposed
            else:
                elevation = lift

            elevation -= transition * (1.0 - exposed) * 1.16
            x = side * (profile_x(y, z) + elevation)

            col = natural_colour(y, z, side)
            nacre = blend((0.710, 0.731, 0.622),
                          (0.235, 0.350, 0.343), ss(-27, 23, z))

            sheen = (0.17 + 0.15 * ss(68, 104, y))
            sheen *= 1.0 - ss(17, 34, z)
            col = blend(col, nacre, sheen)

            if kind <= 2:
                if kind == 2:
                    col = blend(col, (0.495, 0.532, 0.429), exposed * 0.23)
                row.append(body_vertex(
                    x, y, z, 0.0, col, 0.73,
                    0.134 + 0.014 * kind, 0.135))
            else:
                col = blend(col, (0.030, 0.037, 0.029),
                            exposed * (0.86 if kind == 3 else 0.97))
                row.append(vertex((x, y, z), col, 0.225, 0.012))

        if rows:
            bridge(rows[-1], row)
        rows.append(row)

    center_colour = blend(
        natural_colour(cy, cz, side), (0.439, 0.505, 0.446), 0.23)

    cap(rows[0], body_vertex(
        side * (profile_x(cy, cz) + 1.48),
        cy, cz, 0.0, center_colour, 0.73, 0.135, 0.13))

    cap(rows[-1], vertex(
        (side * (profile_x(cy, cz) - 5.0), cy, cz),
        (0.038, 0.047, 0.036), 0.245))

    seam_ring(rows[4])

    for i in range(6, 17):
        sharp(rows[4][i], rows[4][(i + 1) % len(rows[4])])


def build_cheek(side):
    cy, cz = 66.9, -5.8
    rows = []

    for fraction, elevation in (
        (0.54, 0.91),
        (0.83, 0.54),
        (1.0, -0.45),
    ):
        row = []

        for by, bz in cheek_outline:
            y = lerp(cy, by, fraction)
            z = lerp(cz, bz, fraction)

            exposure = ss(45.0, 68.0, by) * (1.0 - ss(0.0, 12.0, bz))
            lift = elevation + 0.34 * exposure
            lift -= 0.34 * ss(75.0, 84.0, by)

            x = side * (profile_x(y, z) + lift)
            col = natural_colour(y, z, side)
            col = blend(col, (0.562, 0.584, 0.480),
                        0.10 + 0.075 * ss(4, -18, z))

            row.append(body_vertex(
                x, y, z, 0.0, col, 0.82, 0.148, 0.105))

        if rows:
            bridge(rows[-1], row)
        rows.append(row)

    cap(rows[0], body_vertex(
        side * (profile_x(cy, cz) + 1.08),
        cy, cz, 0.0, None, 0.78, 0.143, 0.11))

    cap(rows[-1], vertex(
        (side * (profile_x(cy, cz) - 3.2), cy, cz),
        (0.068, 0.075, 0.056), 0.21))

    seam_ring(rows[-1])


for side in (-1, 1):
    build_cheek(side)
    build_gill(side)


# ---------------------------------------------------------------------------
# Adipose fin
# ---------------------------------------------------------------------------

adipose_sections = [
    (402.8, 36.8, 40.3, 1.35),
    (410.0, 35.0, 43.1, 2.24),
    (416.0, 32.5, 46.1, 2.82),
    (423.4, 30.6, 48.7, 2.90),
    (430.0, 29.8, 49.6, 2.60),
    (435.5, 30.0, 48.6, 2.12),
    (440.2, 33.5, 46.7, 1.58),
    (444.0, 36.9, 44.5, 1.13),
    (447.3, 39.3, 42.1, 0.58),
]

adipose_rows = []

for y, low, high, width in adipose_sections:
    row = []

    for k in range(8):
        a = k * pi / 4.0
        z = (high + low) * 0.5 + (high - low) * 0.5 * sin(a)
        x = width * cos(a) + 0.29 * sin((y - 402.0) * 0.099)
        col = blend((0.069, 0.123, 0.126),
                    (0.018, 0.041, 0.046), 0.5 + 0.5 * sin(a))
        row.append(vertex((x, y, z), col, 0.164, 0.019))

    if adipose_rows:
        bridge(adipose_rows[-1], row)
        seam(adipose_rows[-1][2], row[2])
        seam(adipose_rows[-1][6], row[6])

    adipose_rows.append(row)

adipose_front = vertex(
    (0, 400.4, 38.9), (0.037, 0.071, 0.073), 0.17)

adipose_back = vertex(
    (0, 448.9, 40.5), (0.042, 0.069, 0.069), 0.17)

cap(adipose_rows[0], adipose_front)
cap(adipose_rows[-1], adipose_back)

for k in (2, 6):
    seam(adipose_front, adipose_rows[0][k])
    seam(adipose_back, adipose_rows[-1][k])


# ---------------------------------------------------------------------------
# Fin construction
# ---------------------------------------------------------------------------

cut_planes = [76.0, 86.0, 98.0, 110.0]
cut_planes += [float(122 + 14 * i) for i in range(35)]


def sample(values, u):
    i = min(len(values) - 2, max(0, int(math.floor(u))))
    t = clamp(u - i)
    return tuple(lerp(a, b, t) for a, b in zip(values[i], values[i + 1]))


def clip(poly, plane, low):
    if not poly:
        return []

    def inside(v):
        if low:
            return v[2] <= plane + 1.0e-8
        return v[2] >= plane - 1.0e-8

    result = []
    a = poly[-1]
    inside_a = inside(a)

    for b in poly:
        inside_b = inside(b)

        if inside_a != inside_b:
            d = b[2] - a[2]
            if abs(d) > 1.0e-10:
                t = clamp((plane - a[2]) / d)
                result.append((
                    lerp(a[0], b[0], t),
                    lerp(a[1], b[1], t),
                    plane))

        if inside_b:
            result.append(b)

        a = b
        inside_a = inside_b

    clean = []

    for p in result:
        if not clean or (
            abs(p[0] - clean[-1][0]) +
            abs(p[1] - clean[-1][1]) > 1.0e-7
        ):
            clean.append(p)

    if len(clean) > 1:
        if (abs(clean[0][0] - clean[-1][0]) +
                abs(clean[0][1] - clean[-1][1]) < 1.0e-7):
            clean.pop()

    return clean


def signed_area(a, b, c):
    return ((b[0] - a[0]) * (c[1] - a[1]) -
            (b[1] - a[1]) * (c[0] - a[0]))


def triangulate(poly):
    if len(poly) < 3:
        return []

    area = sum(
        a[0] * b[1] - b[0] * a[1]
        for a, b in zip(poly, poly[1:] + poly[:1]))

    if abs(area) < 1.0e-11:
        return []

    work = list(poly if area > 0 else reversed(poly))
    result = []

    while len(work) > 3:
        best = None
        quality = -1.0
        n = len(work)

        for i in range(n):
            a = work[i - 1]
            b = work[i]
            c = work[(i + 1) % n]
            cross = signed_area(a, b, c)

            if cross < 1.0e-11:
                continue

            valid = True

            for j, p in enumerate(work):
                if j in ((i - 1) % n, i, (i + 1) % n):
                    continue

                if (signed_area(a, b, p) >= -1.0e-10 and
                        signed_area(b, c, p) >= -1.0e-10 and
                        signed_area(c, a, p) >= -1.0e-10):
                    valid = False
                    break

            if not valid:
                continue

            length = (a[0] - c[0]) ** 2 + 24.0 * (a[1] - c[1]) ** 2
            score = cross / (0.01 + length)

            if score > quality:
                quality = score
                best = i

        if best is None:
            best = max(
                range(n),
                key=lambda i: signed_area(
                    work[i - 1], work[i], work[(i + 1) % n]))

        i = best
        result.append((work[i - 1], work[i], work[(i + 1) % n]))
        work.pop(i)

    if len(work) == 3 and abs(signed_area(*work)) > 1.0e-11:
        result.append(tuple(work))

    return result


def build_fin(kind, roots, tips, side=1, notch=0.028):
    count = len(roots)
    assert count == len(tips)

    cache = {}
    edge_map = {}
    phase = random.uniform(0, 2 * pi)
    jitter = [random.uniform(-0.044, 0.044) for _ in roots]
    jitter[0] = 0.0
    jitter[-1] = 0.0
    caudal = kind == 'caudal'

    def point(p):
        u, t, y = p
        key = (round(u, 6), round(t, 6), round(y, 5))

        if key in cache:
            return cache[key]

        f = u / (count - 1)
        root = sample(roots, u)
        tip = sample(tips, u)
        x = lerp(root[0], tip[0], t)
        z = lerp(root[2], tip[2], t)

        camber = sin(pi * t)
        span = sin(pi * f)
        rim = abs(2.0 * f - 1.0)
        wave = sin(6.35 * f + phase + 1.27 * t)
        ridge = 0.5 + 0.5 * cos(2 * pi * u)
        nx, nz = 1.0, 0.0

        if caudal:
            x += 1.40 * camber * sin(4.4 * f + 0.43)
            x += 0.63 * t * t * wave
            z += 0.65 * camber * (2.0 * f - 1.0)

            edge_factor = sqrt(max(0.0, 1.0 - rim ** 1.75))
            half = (0.225 + 0.21 * ridge * (1.0 - 0.66 * t) +
                    (0.42 + 5.76 * edge_factor) * (1 - t) ** 2.25)

            root_colour = blend(
                (0.298, 0.373, 0.354),
                (0.044, 0.100, 0.109), ss(0.13, 0.94, f))

            mid_colour = blend(
                (0.200, 0.265, 0.260),
                (0.060, 0.106, 0.111), rim ** 1.4)

            outer_colour = blend(
                (0.093, 0.136, 0.137),
                (0.025, 0.046, 0.048), rim ** 1.5)

            colour = blend(root_colour, mid_colour, ss(0.0, 0.49, t))
            colour = blend(colour, outer_colour, ss(0.50, 1.0, t) * 0.75)
            colour = tint(colour, 1.0 - 0.19 * ss(0.81, 1.0, t))
            ray_mask = 0.34 + 0.66 * ss(0.0, 0.40, t)

        elif kind == 'dorsal':
            x += 1.66 * camber * (0.55 + span) + 0.88 * t * t * wave
            z += 1.37 * camber * span

            half = (2.77 * (1.0 - t) ** 2.5 +
                    0.188 + 0.17 * ridge * (1.0 - 0.53 * t))
            half *= 1.0 - 0.30 * rim ** 5

            root_colour = (0.023, 0.066, 0.080)
            mid_colour = blend(
                (0.142, 0.197, 0.201),
                (0.043, 0.079, 0.086), 0.65 * rim)

            colour = blend(root_colour, mid_colour, ss(0.04, 0.55, t))
            colour = blend(colour, (0.030, 0.057, 0.063),
                           0.66 * ss(0.58, 1.0, t))
            ray_mask = 0.64 + 0.36 * ss(0.04, 0.45, t)

        elif kind == 'anal':
            x -= 1.47 * camber * (0.56 + span)
            x += 0.54 * t * t * wave
            z -= 1.27 * camber * span

            half = (2.15 * (1.0 - t) ** 2.3 +
                    0.188 + 0.15 * ridge * (1.0 - 0.48 * t))
            half *= 1.0 - 0.26 * rim ** 5

            root_colour = (0.434, 0.475, 0.410)
            mid_colour = blend(
                (0.331, 0.371, 0.337),
                (0.132, 0.173, 0.157), 0.57 * rim)

            colour = blend(root_colour, mid_colour, ss(0.01, 0.57, t))
            colour = blend(colour, (0.078, 0.104, 0.095),
                           0.65 * ss(0.58, 1.0, t))
            ray_mask = 0.65 + 0.35 * ss(0.02, 0.47, t)

        elif kind == 'pectoral':
            x += side * (
                2.70 * camber * (0.55 + span) +
                0.69 * t * t * wave)
            z += 2.0 * camber * (0.25 - f)
            nx, nz = side * 0.958, -0.287

            half = (2.45 * (1.0 - t) ** 2.27 +
                    0.190 + 0.14 * ridge * (1.0 - 0.53 * t))
            half *= 1.0 - 0.28 * rim ** 5

            root_colour = (0.315, 0.344, 0.286)
            mid_colour = blend(
                (0.264, 0.294, 0.248),
                (0.074, 0.108, 0.092), 0.66 * (1.0 - f))

            colour = blend(root_colour, mid_colour, ss(0.04, 0.56, t))
            colour = blend(colour, (0.060, 0.084, 0.074),
                           0.63 * ss(0.58, 1.0, t))
            ray_mask = 0.65 + 0.35 * ss(0.04, 0.43, t)

        else:
            x += side * (1.98 * camber + 0.55 * t * t * wave)
            z -= 1.49 * camber * (0.50 + span)
            nx, nz = side * 0.817, -0.577

            half = (2.08 * (1.0 - t) ** 2.18 +
                    0.185 + 0.13 * ridge * (1.0 - 0.50 * t))
            half *= 1.0 - 0.26 * rim ** 5

            root_colour = (0.545, 0.564, 0.492)
            mid_colour = blend(
                (0.385, 0.415, 0.360),
                (0.161, 0.194, 0.165), 0.51 * rim)

            colour = blend(root_colour, mid_colour, ss(0.04, 0.55, t))
            colour = blend(colour, (0.103, 0.139, 0.120),
                           0.61 * ss(0.53, 1.0, t))
            ray_mask = 0.60 + 0.40 * ss(0.04, 0.47, t)

        colour = tint(colour, 0.987 + 0.035 * sin(7.6 * f + phase))

        j = min(count - 2, max(0, int(u)))
        ray_u = u + lerp(jitter[j], jitter[j + 1], u - j)
        ray_coords = (ray_u, t, ray_mask)
        rough = 0.157 + 0.043 * t

        a = vertex(
            (x + nx * half, y, z + nz * half),
            colour, rough, 0.018, ray=ray_coords)

        b = vertex(
            (x - nx * half, y, z - nz * half),
            tint(colour, 0.988), rough, 0.018, ray=ray_coords)

        cache[key] = (a, b)
        return a, b

    def record_edge(a, b):
        key = tuple(sorted((a[0], b[0])))
        if key in edge_map:
            edge_map[key][0] += 1
        else:
            edge_map[key] = [1, a, b]

    for i in range(count - 1):
        a, b = roots[i], roots[i + 1]
        c, d = tips[i + 1], tips[i]

        mid_y = 0.5 * (c[1] + d[1])
        base_y = 0.5 * (a[1] + b[1])
        tip_t = 1.0 - notch * random.uniform(0.58, 1.28)
        dip_y = lerp(base_y, mid_y, tip_t)

        for plane in cut_planes:
            if dip_y < plane < min(c[1], d[1]):
                dip_y = plane + 0.025
                tip_t = clamp(
                    (dip_y - base_y) / max(0.001, mid_y - base_y),
                    0.0, 0.9998)

        poly = [
            (float(i), 0.0, a[1]),
            (float(i + 1), 0.0, b[1]),
            (float(i + 1), 1.0, c[1]),
            (i + 0.5, tip_t, dip_y),
            (float(i), 1.0, d[1]),
        ]

        minimum_y = min(v[2] for v in poly)
        maximum_y = max(v[2] for v in poly)
        remaining = poly
        pieces = []

        for plane in cut_planes:
            if plane <= minimum_y + 1.0e-7 or plane >= maximum_y - 1.0e-7:
                continue

            lower = clip(remaining, plane, True)

            if len(lower) >= 3:
                pieces.append(lower)

            remaining = clip(remaining, plane, False)

        if len(remaining) >= 3:
            pieces.append(remaining)

        for piece in pieces:
            for tri in triangulate(piece):
                p, q, r = [point(v) for v in tri]

                if len({p[0], q[0], r[0]}) < 3:
                    continue

                face(p[0], q[0], r[0])
                face(r[1], q[1], p[1])

                record_edge(p, q)
                record_edge(q, r)
                record_edge(r, p)

    root_pairs = [
        point((float(i), 0.0, r[1]))
        for i, r in enumerate(roots)
    ]

    root_ids = {p[0] for p in root_pairs}

    for uses, a, b in edge_map.values():
        if uses != 1:
            continue

        if caudal and a[0] in root_ids and b[0] in root_ids:
            continue

        face(a[0], b[0], b[1], a[1])
        sharp(a[0], b[0])
        sharp(a[1], b[1])
        seam(a[1], b[1])

    return root_pairs


# ---------------------------------------------------------------------------
# Continuous caudal transition
# ---------------------------------------------------------------------------

caudal_outline = [
    (584.8, -66.8),
    (593.8, -69.1),
    (600.0, -70.0),
    (599.2, -63.1),
    (594.0, -54.3),
    (587.9, -45.0),
    (582.8, -35.6),
    (578.6, -26.4),
    (575.3, -17.3),
    (573.3, -8.5),
    (572.7, 0.0),
    (573.7, 8.7),
    (575.8, 17.5),
    (579.1, 26.5),
    (583.5, 35.8),
    (588.8, 45.3),
    (594.8, 54.5),
    (599.4, 63.0),
    (600.0, 70.0),
    (593.6, 69.2),
    (584.7, 67.1),
]

caudal_roots = []
caudal_tips = []

for i, (y, z) in enumerate(caudal_outline):
    s = i / 10.0 - 1.0
    root_z = 27.2 * math.copysign(abs(s) ** 1.025, s)
    caudal_roots.append((0.0, 514.0, root_z))
    caudal_tips.append((0.0, y, z))

caudal_base = build_fin(
    'caudal', caudal_roots, caudal_tips, notch=0.0165)


def join_transition(old, new):
    old_pos = []
    new_pos = []

    for ids, coords in ((old, old_pos), (new, new_pos)):
        z0 = verts[ids[0]][2]
        z1 = verts[ids[-1]][2]

        for index in ids:
            coords.append((verts[index][2] - z0) / (z1 - z0))

    i = 0
    j = 0

    while i < len(old) - 1 or j < len(new) - 1:
        a = old_pos[i + 1] if i < len(old) - 1 else 2.0
        b = new_pos[j + 1] if j < len(new) - 1 else 2.0

        if abs(a - b) < 1.0e-7:
            face(old[i], old[i + 1], new[j + 1], new[j])
            i += 1
            j += 1
        elif a < b:
            face(old[i], old[i + 1], new[j])
            i += 1
        else:
            face(old[i], new[j + 1], new[j])
            j += 1


last_ring = trunk[-1]
positive_side = [last_ring[k % 20] for k in range(15, 26)]
negative_side = [last_ring[k] for k in range(15, 4, -1)]

join_transition(positive_side, [p[0] for p in caudal_base])
join_transition(negative_side, [p[1] for p in caudal_base])

face(last_ring[15], caudal_base[0][0], caudal_base[0][1])
face(last_ring[5], caudal_base[-1][1], caudal_base[-1][0])

seam(last_ring[15], caudal_base[0][1])
seam(last_ring[5], caudal_base[-1][1])

for k in range(20):
    index = last_ring[k]
    h = verts[index][2] / 0.0208
    rays[index] = (10.0 * (h + 1.0), 0.0, 0.0)


# ---------------------------------------------------------------------------
# Remaining fins
# ---------------------------------------------------------------------------

dorsal_outline = [
    (266.7, 99.4), (274.8, 111.6),
    (282.7, 115.0), (290.5, 111.7),
    (298.3, 105.8), (306.7, 98.3),
    (315.0, 91.0), (323.6, 84.5),
    (332.4, 79.2), (341.1, 74.8),
    (350.3, 71.6), (359.1, 69.2),
]

anal_outline = [
    (413.2, -66.2), (420.7, -73.9),
    (427.7, -76.4), (434.6, -74.1),
    (441.5, -69.5), (448.1, -64.1),
    (454.4, -58.4), (460.9, -53.3),
    (467.0, -48.5), (472.8, -44.2),
    (478.2, -40.7), (483.1, -37.7),
    (487.3, -35.3), (490.9, -33.1),
]

pectoral_outline = [
    (46.4, 200.3, -35.6),
    (47.5, 196.2, -40.1),
    (48.0, 190.5, -44.4),
    (47.8, 184.2, -48.1),
    (46.9, 177.7, -51.1),
    (45.2, 171.6, -53.3),
    (43.2, 166.7, -54.6),
    (40.9, 162.2, -54.9),
    (38.4, 158.0, -54.1),
    (35.8, 154.5, -52.5),
    (33.4, 151.9, -50.1),
]

pelvic_outline = [
    (27.4, 352.4, -70.5),
    (28.1, 349.6, -73.8),
    (27.7, 346.0, -76.8),
    (26.1, 341.9, -78.8),
    (23.8, 337.2, -79.7),
    (20.8, 332.2, -79.2),
    (17.6, 327.7, -77.4),
    (14.3, 323.6, -74.6),
]


def fin_checkpoint():
    return (
        len(verts), len(faces),
        set(hard_edges), set(seam_edges), random.getstate())


def restore_fin_checkpoint(state):
    nv, nf, saved_edges, saved_seams, seed = state

    for array in (verts, pigments, surfaces, skins, rays, eyes, meridians):
        del array[nv:]

    del faces[nf:]

    hard_edges.clear()
    hard_edges.update(saved_edges)

    seam_edges.clear()
    seam_edges.update(saved_seams)

    random.setstate(seed)


def other_fins(reduction):
    dorsal = list(dorsal_outline)
    anal = list(anal_outline)
    pec = list(pectoral_outline)
    pelvic = list(pelvic_outline)

    if reduction >= 1:
        anal.pop(8)
        pec.pop(6)
    if reduction >= 2:
        dorsal.pop(7)
        pelvic.pop(5)
    if reduction >= 3:
        anal.pop(5)
        pec.pop(4)
    if reduction >= 4:
        dorsal.pop(4)
        anal.pop(7)
        pelvic.pop(3)

    roots, tips = [], []

    for i, (y, z) in enumerate(dorsal):
        f = i / (len(dorsal) - 1)
        ry = 244.3 + 85.6 * f
        roots.append((0.0, ry, section(ry)[1] - 3.75))
        tips.append((0.0, y, z))

    build_fin('dorsal', roots, tips, notch=0.031)

    roots, tips = [], []

    for i, (y, z) in enumerate(anal):
        f = i / (len(anal) - 1)
        ry = 385.3 + 74.9 * f
        roots.append((0.0, ry, -section(ry)[2] + 3.35))
        tips.append((0.0, y, z))

    build_fin('anal', roots, tips, notch=0.035)

    for side in (-1, 1):
        roots, tips = [], []

        for i, (x, y, z) in enumerate(pec):
            f = i / (len(pec) - 1)
            ry = 117.8 + 17.6 * f
            rz = -16.9 - 17.6 * f
            rx = profile_x(ry, rz) - 2.0

            roots.append((side * rx, ry, rz))
            tips.append((side * x, y, z + 0.38 * side * sin(pi * f)))

        build_fin('pectoral', roots, tips, side, 0.022)

        roots, tips = [], []

        for i, (x, y, z) in enumerate(pelvic):
            f = i / (len(pelvic) - 1)
            ry = 279.9 + 22.4 * f
            w, top, bottom, center = section(ry)
            rx = 12.7 - 5.8 * f
            rz = -bottom * sqrt(max(0.0, 1.0 - (rx / w) ** 2)) + 3.15

            roots.append((side * rx, ry, rz))
            tips.append((side * x, y, z + 0.26 * side * sin(pi * f)))

        build_fin('pelvic', roots, tips, side, 0.028)


checkpoint = fin_checkpoint()

for reduction in range(5):
    if reduction:
        restore_fin_checkpoint(checkpoint)

    other_fins(reduction)

    if triangle_count() <= 6000:
        break

assert triangle_count() <= 6000, "Triangle budget exceeded"


# ---------------------------------------------------------------------------
# Single mesh assembly and outward normals
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("Sockeye")
mesh.from_pydata(verts, [], faces)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.verts.index_update()
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

remaining_faces = set(bm.faces)

while remaining_faces:
    start = remaining_faces.pop()
    component = [start]
    pending = [start]

    while pending:
        current = pending.pop()

        for e in current.edges:
            for adjacent in e.link_faces:
                if adjacent in remaining_faces:
                    remaining_faces.remove(adjacent)
                    component.append(adjacent)
                    pending.append(adjacent)

    origin = component[0].verts[0].co.copy()
    volume6 = 0.0

    for polygon in component:
        points = [v.co - origin for v in polygon.verts]

        for i in range(1, len(points) - 1):
            volume6 += points[0].dot(points[i].cross(points[i + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

for polygon in bm.faces:
    polygon.smooth = True

for e in bm.edges:
    key = tuple(sorted((e.verts[0].index, e.verts[1].index)))
    e.smooth = key not in hard_edges
    e.seam = key in seam_edges

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.vertices) == len(verts)
assert len(mesh.loop_triangles) <= 6000

fish = bpy.data.objects.new("Sockeye", mesh)
bpy.context.scene.collection.objects.link(fish)

fish.location = (0.0, 0.0, 0.0)
fish.rotation_euler = (0.0, 0.0, 0.0)
fish.scale = (1.0, 1.0, 1.0)


# ---------------------------------------------------------------------------
# Surface data for baking
# ---------------------------------------------------------------------------

mesh.color_attributes.new(
    name="Pigment", type='FLOAT_COLOR', domain='POINT')

for name in ("Surface", "Skin", "FinRays", "Cornea"):
    mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT')

mesh.attributes.new(name="Meridian", type='FLOAT', domain='POINT')
mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')

pigment_attr = mesh.color_attributes["Pigment"]
surface_attr = mesh.attributes["Surface"]
skin_attr = mesh.attributes["Skin"]
ray_attr = mesh.attributes["FinRays"]
eye_attr = mesh.attributes["Cornea"]
arc_attr = mesh.attributes["Meridian"]
detail_attr = mesh.attributes["detail"]

for i in range(len(verts)):
    pigment_attr.data[i].color = pigments[i]
    surface_attr.data[i].vector = surfaces[i]
    skin_attr.data[i].vector = skins[i]
    ray_attr.data[i].vector = rays[i]
    eye_attr.data[i].vector = eyes[i]
    arc_attr.data[i].value = meridians[i]

# A uniform priority region ends at an existing transverse section.
# It includes the mouth, eyes, cheek plates and opercula.

for polygon in mesh.polygons:
    y = sum(mesh.vertices[i].co.y for i in polygon.vertices)
    y /= len(polygon.vertices)
    detail_attr.data[polygon.index].value = 1.0 if y <= 0.12201 else 0.0


# ---------------------------------------------------------------------------
# Single Principled material
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("Sockeye_Atlantic_Silver")

if material.node_tree is None:
    material.use_nodes = True

material.diffuse_color = (0.43, 0.55, 0.58, 1.0)
mesh.materials.append(material)

nodes = material.node_tree.nodes
links = material.node_tree.links
nodes.clear()

node_number = 0


def node(kind, label, x=None, y=None):
    global node_number

    n = nodes.new(kind)
    n.name = label
    n.label = label

    if x is None:
        x = -2200 + (node_number // 13) * 215
        y = 1700 - (node_number % 13) * 195

    n.location = (x, y)
    node_number += 1
    return n


def plug(value, socket):
    if isinstance(value, (float, int)):
        if socket.type == 'RGBA':
            socket.default_value = (
                float(value), float(value), float(value), 1.0)
        else:
            socket.default_value = float(value)

    elif isinstance(value, (tuple, list)):
        if len(value) == 3 and socket.type == 'RGBA':
            socket.default_value = (*value, 1.0)
        else:
            socket.default_value = value

    else:
        links.new(value, socket)


def attribute(name, x, y):
    n = node("ShaderNodeAttribute", name, x, y)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n


def mathop(operation, a, b=None, name=None):
    n = node("ShaderNodeMath", name or operation)
    n.operation = operation
    plug(a, n.inputs[0])
    if b is not None:
        plug(b, n.inputs[1])
    return n.outputs[0]


def add(a, b, name=None):
    return mathop('ADD', a, b, name)


def sub(a, b, name=None):
    return mathop('SUBTRACT', a, b, name)


def mul(a, b, name=None):
    return mathop('MULTIPLY', a, b, name)


def power(a, b, name=None):
    return mathop('POWER', a, b, name)


def absolute(a, name=None):
    return mathop('ABSOLUTE', a, None, name)


def cosine(a, name=None):
    return mathop('COSINE', a, None, name)


def minimum(a, b, name=None):
    return mathop('MINIMUM', a, b, name)


def maximum(a, b, name=None):
    return mathop('MAXIMUM', a, b, name)


def ramp(value, lo, hi, name):
    n = node("ShaderNodeMapRange", name)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True

    plug(value, n.inputs["Value"])
    n.inputs["From Min"].default_value = lo
    n.inputs["From Max"].default_value = hi
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0

    return n.outputs[0]


def separate(vector, name):
    n = node("ShaderNodeSeparateXYZ", name)
    plug(vector, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


def combine(x, y, z, name):
    n = node("ShaderNodeCombineXYZ", name)
    plug(x, n.inputs[0])
    plug(y, n.inputs[1])
    plug(z, n.inputs[2])
    return n.outputs[0]


def vscale(vector, factor, name):
    n = node("ShaderNodeVectorMath", name)
    n.operation = 'SCALE'
    plug(vector, n.inputs[0])
    plug(factor, n.inputs["Scale"])
    return n.outputs[0]


def noise(vector, scale, detail, roughness, name):
    n = node("ShaderNodeTexNoise", name)
    n.noise_dimensions = '3D'
    plug(vector, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    return n.outputs["Fac"]


def mix(a, b, factor, name, mode='MIX'):
    n = node("ShaderNodeMixRGB", name)
    n.blend_type = mode
    plug(factor, n.inputs[0])
    plug(a, n.inputs[1])
    plug(b, n.inputs[2])
    return n.outputs[0]


def colour_scale(colour, factor, name):
    return mix(colour, factor, 1.0, name, 'MULTIPLY')


def weighted(a, b, factor, name):
    return add(
        mul(a, sub(1.0, factor)),
        mul(b, factor), name)


pigment = attribute("Pigment", -3100, 1800)
surface = attribute("Surface", -3100, 1530)
skin = attribute("Skin", -3100, 1260)
fin = attribute("FinRays", -3100, 990)
eye = attribute("Cornea", -3100, 720)
arc = attribute("Meridian", -3100, 450)

coords = node(
    "ShaderNodeTexCoord", "Local fish coordinates", -3100, 180)

rough_base, metallic_base, scale_mask = separate(
    surface.outputs["Vector"], "Surface properties")

height, skin_mask, trunk_mask = separate(
    skin.outputs["Vector"], "Anatomical pigment coordinates")

ray_u, ray_t, ray_mask = separate(
    fin.outputs["Vector"], "Fin fibre paths")

eye_u, eye_v, eye_mask = separate(
    eye.outputs["Vector"], "Corneal coordinates")

position = vscale(coords.outputs["Object"], 1000.0, "Millimetres")
px, py, pz = separate(position, "Anatomical position")


# ---------------------------------------------------------------------------
# Ocean-phase pigmentation
# ---------------------------------------------------------------------------

broad = noise(position, 0.0205, 3.2, 0.54, "Natural pigment variation")
film = noise(position, 0.077, 3.4, 0.59, "Broken slime film")
fine = noise(position, 0.282, 2.2, 0.54, "Fine wet surface")
warp = noise(position, 0.041, 2.6, 0.57, "Irregular row displacement")
loss_field = noise(position, 0.043, 2.75, 0.54, "Abraded scale patches")

elongated = combine(
    mul(px, 0.94), mul(py, 0.52), mul(pz, 1.30),
    "Lengthwise pigment coordinate")

nacre = noise(elongated, 0.054, 3.6, 0.60, "Silver plate variation")
dust = noise(position, 0.35, 2.1, 0.52, "Sparse dorsal pigment")

h = add(height, mul(sub(broad, 0.5), 0.097),
        "Dorsal transition variation")

h = add(h, mul(sub(nacre, 0.5), 0.078),
        "Irregular silver boundary")

silver = mix(
    (0.861, 0.876, 0.821), (0.740, 0.784, 0.749),
    ramp(h, -0.93, -0.47, "Pearl belly"),
    "Cream white belly")

silver = mix(
    silver, (0.616, 0.736, 0.773),
    ramp(h, -0.48, 0.16, "Polished flank"),
    "Cold polished silver")

silver = mix(
    silver, (0.237, 0.432, 0.494),
    ramp(h, 0.218, 0.461, "Silver shoulder"),
    "Steel blue shoulder")

silver = mix(
    silver, (0.027, 0.143, 0.161),
    ramp(h, 0.397, 0.625, "Marine green shoulder"),
    "Blue green flanks")

silver = mix(
    silver, (0.007, 0.038, 0.065),
    ramp(h, 0.557, 0.825, "Deep dorsal blue"),
    "Ocean blue back")

silver = mix(
    silver, (0.0038, 0.015, 0.025),
    ramp(h, 0.824, 0.993, "Dorsal crown"),
    "Dark blue crown")

body_weight = mul(skin_mask, trunk_mask, "Trunk pigment coverage")

body_weight = mul(
    body_weight,
    sub(1.0, ramp(py, 460.0, 508.0, "Caudal colour transition")),
    "Peduncle colour blend")

colour = mix(
    pigment.outputs["Color"], silver, mul(body_weight, 0.87),
    "Continuous body pigmentation")

flank = mul(skin_mask, trunk_mask, "Silver scale region")

flank = mul(
    flank,
    sub(1.0, ramp(absolute(h), 0.28, 0.78, "Flank falloff")),
    "Flank reflection mask")

nacre_colour = mix(
    (0.470, 0.639, 0.694), (0.793, 0.798, 0.654),
    ramp(nacre, 0.273, 0.743, "Nacre temperature"),
    "Silver and champagne reflection")

colour = mix(
    colour, nacre_colour, mul(flank, 0.265),
    "Natural silver interference")

pigment_variation = add(
    0.825, mul(broad, 0.350), "Organic colour variation")

pigment_variation = add(
    pigment_variation,
    mul(sub(nacre, 0.5), mul(flank, 0.257)),
    "Broken flank luminosity")

colour = colour_scale(
    colour, pigment_variation, "Natural pigment body")

dust_mask = mul(
    ramp(dust, 0.682, 0.816, "Faint dorsal dusting"),
    ramp(h, 0.49, 0.82, "Dorsal dust region"))

dust_mask = mul(dust_mask, mul(skin_mask, 0.158))

colour = colour_scale(
    colour, sub(1.0, dust_mask), "Fine dorsal melanophores")


# ---------------------------------------------------------------------------
# Lateral line and irregular scale loss
# ---------------------------------------------------------------------------

line_height = add(
    2.10, mul(sub(broad, 0.5), 5.2), "Sensory canal height")

line_height = add(
    line_height, mul(sub(warp, 0.5), 2.2), "Canal drift")

line_distance = absolute(sub(pz, line_height), "Canal distance")

line_mask = sub(
    1.0, ramp(line_distance, 0.31, 2.57,
              "Soft lateral line falloff"))

line_mask = mul(line_mask, scale_mask, "Lateral line area")

colour = mix(
    colour, (0.159, 0.253, 0.265), mul(line_mask, 0.153),
    "Subtle sensory line")

loss = ramp(loss_field, 0.632, 0.765, "Scale loss")
loss = mul(loss, scale_mask, "Scale loss on trunk")

remaining = sub(1.0, mul(loss, 0.975), "Intact scales")
active_scales = mul(scale_mask, remaining, "Remaining scale layer")

exposed_colour = mix(
    colour, (0.361, 0.440, 0.417), 0.34,
    "Exposed muted skin")

colour = mix(colour, exposed_colour, loss, "Rubbed skin patches")


# ---------------------------------------------------------------------------
# Cycloid scales in the normal channel
# ---------------------------------------------------------------------------

axial = add(
    py, mul(sub(warp, 0.5), 1.20), "Scale row displacement")

axial = add(
    axial, mul(sub(nacre, 0.5), 0.43),
    "Small scale alignment changes")

axial = mul(axial, 1.47, "Longitudinal scale spacing")

circ = add(
    arc.outputs["Fac"], mul(sub(film, 0.5), 0.73),
    "Meridional scale displacement")

circ = mul(circ, 0.985, "Scale row spacing")

row_cos = cosine(circ, "Rounded scale rows")
curvature = mul(row_cos, 1.29, "Scale overlap curvature")

arc_a = cosine(add(axial, curvature), "First overlapping row")
arc_b = cosine(sub(add(axial, pi), curvature), "Second overlapping row")

crossfade = ramp(row_cos, -0.26, 0.26, "Alternating scale rows")

scale_wave = weighted(
    arc_b, arc_a, crossfade, "Staggered scale margins")

scale_wave = add(mul(scale_wave, 0.5), 0.5, "Scale profile")
scale_wave = power(scale_wave, 2.85, "Soft scale edge")
scale_wave = mul(scale_wave, active_scales, "Intact scale relief")

scale_wave = mul(
    scale_wave, add(0.31, mul(fine, 1.11)),
    "Irregular scale glints")


# ---------------------------------------------------------------------------
# Tapered fin fibres
# ---------------------------------------------------------------------------

ray_drift = mul(sub(film, 0.5), 0.039, "Fibre path variation")
ray_coord = add(ray_u, ray_drift, "Following principal rays")
ray_phase = mul(ray_coord, 2.0 * pi, "Primary ray frequency")

principal_ray = add(
    mul(cosine(ray_phase), 0.5), 0.5, "Primary ray shape")

principal_ray = power(principal_ray, 5.4, "Round fin rays")

branch_phase = add(
    mul(ray_phase, 2.0), mul(ray_t, 1.02),
    "Diverging fin branches")

branch = add(
    mul(cosine(branch_phase), 0.5), 0.5,
    "Secondary fibre profile")

branch = mul(
    power(branch, 5.6),
    ramp(ray_t, 0.32, 0.89, "Distal branches"),
    "Branching rays")

ray_relief = add(
    mul(principal_ray, 0.77), mul(branch, 0.30),
    "Separated fin fibres")

ray_relief = mul(ray_relief, ray_mask, "Fibre coverage")

membrane_mottle = add(
    0.87, mul(film, 0.26), "Membrane variation")

membrane_colour = colour_scale(
    colour, membrane_mottle, "Fin membrane")

colour = mix(
    colour, membrane_colour, ray_mask,
    "Membrane pigmentation")

ray_colour = mix(
    (0.292, 0.350, 0.318), (0.448, 0.456, 0.373),
    ramp(sub(0.0, pz), 18.0, 67.0, "Lower fin warmth"),
    "Fin ray mineral colour")

colour = mix(
    colour, ray_colour, mul(ray_relief, 0.405),
    "Pale individual fin rays")


# ---------------------------------------------------------------------------
# Golden-silver iris, black pupil and glossy cornea
# ---------------------------------------------------------------------------

radius_squared = add(
    mul(eye_u, eye_u), mul(eye_v, eye_v),
    "Eye radius squared")

radius = mathop('SQRT', radius_squared, None, "Eye radial distance")

pupil_edge = ramp(radius, 0.497, 0.549, "Pupil boundary")
iris_edge = ramp(radius, 0.765, 0.978, "Outer limbal ring")
inner_iris = ramp(radius, 0.535, 0.708, "Inner iris colour")

iris = mix(
    (0.254, 0.187, 0.071), (0.524, 0.460, 0.243),
    inner_iris, "Muted gold iris")

lower_iris = ramp(
    sub(0.0, eye_v), -0.08, 0.76, "Lower iris")

iris = mix(
    iris, (0.525, 0.564, 0.448),
    mul(lower_iris, 0.55), "Silver lower iris")

iris = mix(
    iris, (0.020, 0.027, 0.020),
    iris_edge, "Dark outer iris")

iris_tissue = noise(
    position, 0.54, 2.2, 0.53, "Fine iris tissue")

iris = colour_scale(
    iris, add(0.745, mul(iris_tissue, 0.51)),
    "Iris tissue variation")

orbital_shade = ramp(eye_v, 0.01, 0.91, "Orbital shade")

iris = colour_scale(
    iris, sub(1.0, mul(orbital_shade, 0.45)),
    "Upper iris shade")

eye_colour = mix(
    (0.0008, 0.0014, 0.0017), iris,
    pupil_edge, "Deep black pupil")

cornea_mask = ramp(eye_mask, 0.08, 0.94, "Corneal coverage")

final_colour = mix(
    colour, eye_colour, cornea_mask, "Eye and body pigment")


# ---------------------------------------------------------------------------
# Wet film and restricted metallic response
# ---------------------------------------------------------------------------

wet = add(
    rough_base, mul(sub(film, 0.5), 0.201),
    "Large wet reflection breakup")

wet = add(
    wet, mul(sub(fine, 0.5), 0.078),
    "Fine reflection breakup")

wet = add(
    wet, mul(sub(nacre, 0.5), mul(flank, 0.103)),
    "Silver roughness variation")

wet = add(wet, mul(loss, 0.133), "Duller rubbed patches")
wet = sub(wet, mul(ray_relief, 0.029), "Glossy fin rays")

wet = maximum(wet, 0.073, "Minimum wet roughness")
wet = minimum(wet, 0.365, "Maximum wet roughness")

roughness = weighted(
    wet, 0.043, cornea_mask, "Highly glossy cornea")

metallic = mul(
    metallic_base, sub(1.0, mul(loss, 0.78)),
    "Reduced exposed skin metallic")

metallic = mul(
    metallic, sub(1.0, cornea_mask), "Nonmetallic eye")

metallic = minimum(
    metallic, 0.19, "Limited silver metallic response")


# ---------------------------------------------------------------------------
# Surface microrelief
# ---------------------------------------------------------------------------

film_height = mul(sub(fine, 0.5), 0.122, "Wet microfilm")

film_height = add(
    film_height, mul(sub(film, 0.5), 0.167),
    "Uneven slime thickness")

relief = add(
    mul(scale_wave, 0.63), mul(ray_relief, 0.89),
    "Scale and fin relief")

relief = add(relief, film_height, "Wet microscopic surface")
relief = sub(relief, mul(line_mask, 0.089), "Sensory canal relief")
relief = mul(relief, sub(1.0, cornea_mask), "Smooth cornea")

bump = node(
    "ShaderNodeBump", "Fine physical surface normal", 2870, 130)

bump.inputs["Strength"].default_value = 0.60
bump.inputs["Distance"].default_value = 0.00036
plug(relief, bump.inputs["Height"])

principled = node(
    "ShaderNodeBsdfPrincipled", "Wet ocean sockeye", 3160, 720)

output = node(
    "ShaderNodeOutputMaterial", "Surface output", 3500, 720)

plug(final_colour, principled.inputs["Base Color"])
plug(metallic, principled.inputs["Metallic"])
plug(roughness, principled.inputs["Roughness"])

links.new(bump.outputs["Normal"], principled.inputs["Normal"])
links.new(principled.outputs["BSDF"], output.inputs["Surface"])

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
assert len(trunk) >= 26
assert all(len(row) == 20 for row in trunk)
assert abs(min(v.co.y for v in mesh.vertices)) < 1.0e-7
assert abs(max(v.co.y for v in mesh.vertices) - 0.600) < 1.0e-6
assert mesh.attributes["detail"].domain == 'FACE'
