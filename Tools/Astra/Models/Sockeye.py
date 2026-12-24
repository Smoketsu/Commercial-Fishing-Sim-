import bpy
import bmesh
import mathutils
import math
import random

random.seed(1967)

# Sockeye salmon, ocean phase.
# Construction coordinates are millimetres. Mesh coordinates are metres.
# The snout is the origin. The longitudinal axis is +Y.
# The detail face attribute is a head-priority mask for the texture baker.

pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
V = mathutils.Vector

vertices = []
faces = []
colours = []
properties = []
fin_data = []
eye_data = []
flow_data = []
sharp_edges = set()


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def blend(a, b, t):
    t = clamp(t)
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def tint(c, value):
    return tuple(max(0.0, x * value) for x in c)


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def add_vertex(p, colour, rough=0.22, metal=0.0, scales=0.0,
               fin=(0.0, 0.0, 0.0), eye=(0.0, 0.0, 0.0), flow=None):
    idx = len(vertices)
    vertices.append(tuple(v * 0.001 for v in p))
    colours.append((*colour, 1.0))
    properties.append((rough, metal, scales))
    fin_data.append(fin)
    eye_data.append(eye)
    flow_data.append(p[2] if flow is None else flow)
    return idx


def face(*indices):
    cleaned = []
    for i in indices:
        if not cleaned or cleaned[-1] != i:
            cleaned.append(i)
    if len(cleaned) > 1 and cleaned[0] == cleaned[-1]:
        cleaned.pop()
    if len(set(cleaned)) >= 3:
        faces.append(tuple(cleaned))


def sharp(a, b):
    if a != b:
        sharp_edges.add(tuple(sorted((a, b))))


def bridge(a, b, closed=True):
    count = len(a)
    assert len(b) == count
    for i in range(count if closed else count - 1):
        j = (i + 1) % count
        face(a[i], a[j], b[j], b[i])


def cap(ring, centre):
    for i in range(len(ring)):
        face(ring[i], ring[(i + 1) % len(ring)], centre)


def triangles():
    return sum(len(f) - 2 for f in faces)


def interpolate_table(table, y):
    if y <= table[0][0]:
        return table[0][1:]
    for a, b in zip(table, table[1:]):
        if y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            return tuple(lerp(x, z, t) for x, z in zip(a[1:], b[1:]))
    return table[-1][1:]


# ---------------------------------------------------------------------------
# Body proportions and pigment
# ---------------------------------------------------------------------------

# Y, half breadth, dorsal height, ventral depth, lateral section centre.
body_table = [
    (66,  20.1, 34.0, 34.0, -10.0),
    (76,  22.6, 37.7, 37.7,  -6.7),
    (86,  24.9, 41.2, 41.2,  -3.8),
    (98,  27.0, 45.8, 45.8,  -1.4),
    (110, 28.8, 50.1, 50.1,  -0.5),
    (122, 30.2, 54.2, 54.2,   0.0),
    (136, 31.8, 58.0, 58.0,   0.0),
    (150, 33.2, 61.1, 61.1,   0.0),
    (164, 34.2, 63.7, 63.7,   0.0),
    (178, 35.0, 65.8, 65.8,   0.0),
    (192, 35.6, 67.4, 67.4,   0.0),
    (206, 35.9, 68.5, 68.5,   0.0),
    (220, 36.0, 69.0, 69.0,   0.0),
    (234, 35.9, 68.8, 68.8,   0.0),
    (248, 35.5, 68.1, 68.1,   0.0),
    (262, 34.9, 67.0, 67.0,   0.0),
    (276, 34.1, 65.5, 65.5,   0.0),
    (290, 33.2, 63.7, 63.7,   0.0),
    (304, 32.1, 61.5, 61.5,   0.0),
    (318, 30.8, 59.0, 59.0,   0.0),
    (332, 29.3, 56.3, 56.3,   0.0),
    (346, 27.7, 53.3, 53.3,   0.0),
    (360, 25.9, 50.0, 50.0,   0.0),
    (374, 24.0, 46.6, 46.6,   0.0),
    (388, 22.0, 43.0, 43.0,   0.0),
    (402, 19.9, 39.2, 39.2,   0.0),
    (416, 17.8, 35.2, 35.2,   0.0),
    (430, 15.7, 31.2, 31.2,   0.0),
    (444, 13.6, 27.4, 27.4,   0.0),
    (458, 11.6, 24.0, 24.0,   0.0),
    (472,  9.9, 21.3, 21.3,   0.0),
    (486,  8.2, 19.6, 19.6,   0.0),
    (500,  6.8, 18.8, 18.8,   0.0),
    (514,  4.5, 17.0, 17.0,   0.0),
    (528,  1.5, 12.0, 12.0,   0.0),
]

# The upper and lower jaws use independent sections until the mouth hinge.
# Y, breadth, dorsal height, upper lip, lower lip, lower depth.
head_table = [
    (0.0,  0.0,  0.0,   0.0,  -6.4,  7.0),
    (2.0,  4.0,  3.0,  -0.9,  -6.4,  7.0),
    (5.0,  6.5,  5.5,  -1.7,  -6.6,  8.1),
    (7.0,  7.6,  6.9,  -2.1,  -6.9, 10.1),
    (10.0, 8.9,  8.7,  -2.7,  -7.3, 12.0),
    (17.0,11.1, 12.7,  -3.8,  -8.2, 15.4),
    (26.0,13.3, 17.6,  -5.0,  -9.1, 19.4),
    (36.0,15.3, 22.6,  -6.3, -10.0, 23.5),
    (46.0,17.1, 27.1,  -7.4, -10.5, 27.4),
    (55.0,18.5, 30.5,  -8.5, -10.8, 30.6),
    (62.0,19.5, 32.8,  -9.3, -10.5, 32.8),
    (66.0,20.1, 34.0, -10.0, -10.0, 34.0),
]


def section(y):
    if y < 66.0:
        w, top, upper, lower, bottom = interpolate_table(head_table, y)
        return w, top, bottom, upper
    return interpolate_table(body_table, y)


def breadth_at(y, z):
    w, top, bottom, seam = section(y)
    if y < 66.0:
        w0, top, upper, lower, bottom = interpolate_table(head_table, y)
        if z < lower:
            w = w0 * lerp(0.91, 1.0, smoothstep(42, 66, y))
            seam = lower
    h = top - seam if z >= seam else bottom + seam
    s = clamp(abs(z - seam) / max(0.01, h))
    # Interpolate the actual polygonal sections, including the cheek.
    for k in range(5):
        a = k * pi / 10.0
        b = (k + 1) * pi / 10.0
        if s <= sin(b) + 1.0e-8:
            t = (s - sin(a)) / (sin(b) - sin(a))
            return w * lerp(cos(a) ** 0.95,
                            max(0.0, cos(b)) ** 0.95, t)
    return 0.0


def skin_colour(y, z, side=1.0):
    w, top, bottom, seam = section(y)
    h = z / max(1.0, top if z >= 0 else bottom)
    h += 0.014 * sin(0.043 * y + side * 1.63)
    h += 0.009 * sin(0.079 * y - side * 0.8)

    belly = (0.806, 0.831, 0.793)
    pearl = (0.700, 0.755, 0.745)
    silver = (0.540, 0.650, 0.696)
    steel = (0.215, 0.363, 0.419)
    teal = (0.039, 0.145, 0.178)
    blue = (0.012, 0.053, 0.088)
    crown = (0.008, 0.031, 0.049)

    c = blend(belly, pearl, smoothstep(-0.96, -0.46, h))
    c = blend(c, silver, smoothstep(-0.55, 0.22, h))
    c = blend(c, steel, smoothstep(0.15, 0.54, h))
    c = blend(c, teal, smoothstep(0.43, 0.72, h))
    c = blend(c, blue, smoothstep(0.65, 0.91, h))
    c = blend(c, crown, smoothstep(0.89, 1.0, h))

    if y < 126.0:
        head = blend((0.617, 0.657, 0.599),
                     (0.277, 0.363, 0.349),
                     smoothstep(-0.58, 0.20, h))
        head = blend(head, (0.039, 0.100, 0.119),
                     smoothstep(0.03, 0.72, h))
        head = blend(head, (0.011, 0.041, 0.055),
                     smoothstep(0.60, 1.0, h))
        c = blend(head, c, smoothstep(48, 126, y))
    return c


def skin_vertex(x, y, z, scale_factor=1.0):
    w, top, bottom, seam = section(y)
    h = z / max(1.0, top if z >= 0 else bottom)
    side = 1.0 if x >= 0.0 else -1.0
    c = skin_colour(y, z, side)
    scale = smoothstep(92.0, 142.0, y)
    scale *= 1.0 - 0.55 * smoothstep(466.0, 528.0, y)
    scale *= scale_factor
    metallic = 0.035 + 0.155 * exp(-((h + 0.02) / 0.60) ** 2)
    metallic *= 0.45 + 0.55 * smoothstep(32, 120, y)
    rough = 0.165 + 0.026 * abs(h)
    # A meridional coordinate avoids flattening the scales near the back.
    meridian = math.asin(clamp(h, -1.0, 1.0))
    flow = meridian * (0.64 * top + 0.36 * w)
    return add_vertex((x, y, z), c, rough, metallic, scale, flow=flow)


# ---------------------------------------------------------------------------
# Open jaws with rolled lips, a vaulted palate and a recessed mouth floor
# ---------------------------------------------------------------------------

mouth_dark = (0.075, 0.036, 0.041)
mouth_mid = (0.155, 0.083, 0.087)
lip_colour = (0.264, 0.245, 0.214)

upper_sections = []
lower_sections = []


def jaw_section(y, upper=True, shared=None):
    w, top, up, low, bottom = interpolate_table(head_table, y)
    if not upper:
        w *= lerp(0.91, 1.0, smoothstep(42.0, 66.0, y))

    seam = up if upper else low
    direction = 1.0 if upper else -1.0
    height = top - up if upper else bottom + low
    row = []

    for k in range(11):
        angle = k * pi / 10.0
        x = w * math.copysign(abs(cos(angle)) ** 0.95, cos(angle))
        z = seam + direction * height * sin(angle)

        if shared is not None and k in (0, 10):
            row.append(shared[k])
            continue

        if k in (0, 10):
            col = blend(lip_colour, skin_colour(y, z, x), 0.36)
            if not upper:
                col = blend(col, (0.482, 0.460, 0.391), 0.45)
            row.append(add_vertex((x, y, z), col, 0.19, 0.025))
        else:
            row.append(skin_vertex(x, y, z, 0.0))

    vault = min(5.4, 0.27 * w, height * 0.53)
    if not upper:
        vault *= 0.82

    for u in (-0.94, -0.68, 0.0, 0.68, 0.94):
        x = w * u
        if abs(u) > 0.9:
            roll = 0.30 * (1.0 - smoothstep(48, 66, y))
            z = seam + direction * (0.07 * vault - roll)
            col = blend(lip_colour, mouth_mid, 0.44)
        else:
            z = seam + direction * vault * (1.0 - u * u)
            col = blend(mouth_mid, mouth_dark,
                        0.35 + 0.50 * smoothstep(12, 64, y))
        row.append(add_vertex((x, y, z), col, 0.245, 0.0))
    return row


for y in (2, 5, 10, 17, 26, 36, 46, 55, 62, 66):
    row = jaw_section(y, True)
    if upper_sections:
        bridge(upper_sections[-1], row)
    upper_sections.append(row)

nose = add_vertex((0.0, 0.0, 0.0), (0.149, 0.190, 0.173), 0.175)
cap(upper_sections[0], nose)

for y in (7, 10, 17, 26, 36, 46, 55, 62, 66):
    row = jaw_section(y, False,
                      upper_sections[-1] if y == 66 else None)
    if lower_sections:
        bridge(lower_sections[-1], row)
    lower_sections.append(row)

chin_tip = add_vertex((0.0, 4.7, -7.15),
                      (0.396, 0.371, 0.319), 0.19)
cap(lower_sections[0], chin_tip)

# Close the back of the oral cavity without closing the mouth opening.
palate_end = upper_sections[-1][10:] + [upper_sections[-1][0]]
floor_end = lower_sections[-1][10:] + [lower_sections[-1][0]]
bridge(palate_end, floor_end, False)

for rows in (upper_sections, lower_sections):
    for a, b in zip(rows, rows[1:]):
        sharp(a[11], b[11])
        sharp(a[15], b[15])

# The exterior jaw loops merge into a single 20-sided body section.
body_rings = [
    upper_sections[-1][:11] + list(reversed(lower_sections[-1][1:10]))
]

for y, w, top, bottom, seam in body_table[1:]:
    row = []
    for k in range(20):
        angle = k * 2.0 * pi / 20.0
        x = w * math.copysign(abs(cos(angle)) ** 0.95, cos(angle))
        z = seam + sin(angle) * (
            top - seam if sin(angle) >= 0 else bottom + seam
        )
        row.append(skin_vertex(x, y, z))
    bridge(body_rings[-1], row)
    body_rings.append(row)

tail_core = add_vertex((0.0, 531.0, 0.0),
                       (0.175, 0.240, 0.250), 0.20, 0.055)
cap(body_rings[-1], tail_core)


# ---------------------------------------------------------------------------
# Tongue and small recessed teeth
# ---------------------------------------------------------------------------

tongue_rows = []
for y, width, thick in (
    (14, 2.0, 0.34),
    (19, 4.2, 0.68),
    (27, 5.9, 0.91),
    (38, 7.1, 1.05),
    (50, 7.8, 1.11),
    (61, 7.0, 0.75),
):
    w, top, up, low, bottom = interpolate_table(head_table, y)
    vault = min(5.4, 0.27 * w * 0.94, (bottom + low) * 0.53) * 0.82
    cz = low - vault * 0.62
    row = []
    for k in range(8):
        a = 2.0 * pi * k / 8.0
        x = width * cos(a)
        z = cz + thick * sin(a)
        c = blend((0.112, 0.048, 0.052),
                  (0.253, 0.139, 0.128), 0.5 + 0.5 * sin(a))
        row.append(add_vertex((x, y, z), c, 0.215))
    if tongue_rows:
        bridge(tongue_rows[-1], row)
    tongue_rows.append(row)

cap(tongue_rows[0], add_vertex(
    (0.0, 11.9, -8.7), (0.190, 0.090, 0.085), 0.22))
cap(tongue_rows[-1], add_vertex(
    (0.0, 64.3, -12.9), mouth_dark, 0.24))

for side in (-1, 1):
    for y in (13.0, 18.2, 23.8, 29.3, 35.5, 41.7, 47.8):
        y += random.uniform(-0.65, 0.65)
        w, top, up, low, bottom = interpolate_table(head_table, y)
        x = side * w * random.uniform(0.715, 0.785)
        vault = min(5.4, 0.27 * w, (top - up) * 0.53)
        z = up + vault * (1.0 - (x / w) ** 2) + 0.28
        rad = random.uniform(0.28, 0.39)
        length = random.uniform(1.15, 1.62)
        base = []
        for k in range(4):
            a = k * pi / 2.0
            base.append(add_vertex(
                (x + rad * cos(a), y + rad * sin(a), z),
                (0.455, 0.427, 0.329), 0.25))
        tip = add_vertex((x - side * 0.29, y + 0.42, z - length),
                         (0.684, 0.637, 0.497), 0.22)
        face(*base)
        cap(base, tip)


# ---------------------------------------------------------------------------
# Eye, orbital tissue and nostrils
# ---------------------------------------------------------------------------

def build_eye(side):
    cy = 43.2
    cz = 9.0
    count = 20
    rings = []
    # Radius, projection, tissue colour, roughness, corneal mask.
    profiles = [
        (3.60, 3.05, (0.014, 0.015, 0.012), 0.065, 1.0),
        (6.40, 2.15, (0.366, 0.302, 0.145), 0.076, 1.0),
        (7.95, 0.94, (0.111, 0.114, 0.083), 0.092, 1.0),
        (8.48, 1.22, (0.105, 0.123, 0.103), 0.151, 0.0),
        (9.36, 0.92, (0.213, 0.250, 0.213), 0.173, 0.0),
        (10.35, -0.58, (0.193, 0.234, 0.209), 0.183, 0.0),
    ]
    for radius, projection, colour, rough, mask in profiles:
        row = []
        for k in range(count):
            a = 2.0 * pi * k / count
            dy = radius * cos(a)
            dz = radius * sin(a)
            y = cy + dy
            z = cz + dz
            x = side * (breadth_at(y, z) + projection)
            c = colour
            if radius >= 8.48:
                c = blend(colour, skin_colour(y, z, side),
                          0.20 if radius < 9.0 else 0.58)
                c = tint(c, 1.0 - 0.19 * sin(a))
            row.append(add_vertex(
                (x, y, z), c, rough, 0.015,
                eye=(dy / 7.95, dz / 7.95, mask)))
        if rings:
            bridge(rings[-1], row)
        rings.append(row)

    apex = add_vertex(
        (side * (breadth_at(cy, cz) + 3.42), cy, cz),
        (0.002, 0.003, 0.003), 0.054,
        eye=(0.0, 0.0, 1.0))
    cap(rings[0], apex)
    back = add_vertex(
        (side * (breadth_at(cy, cz) - 4.8), cy, cz),
        (0.035, 0.039, 0.030), 0.20)
    cap(rings[-1], back)


def build_nostril(side):
    cy = 22.5
    cz = 7.4
    rings = []
    for radius, elev, col in (
        (1.0, -0.26, (0.103, 0.153, 0.143)),
        (0.76, 0.58, (0.170, 0.210, 0.172)),
        (0.49, 0.27, (0.038, 0.055, 0.046)),
    ):
        row = []
        for k in range(9):
            a = 2.0 * pi * k / 9.0
            y = cy + 2.65 * radius * cos(a)
            z = cz + 1.44 * radius * sin(a) + 0.32 * radius * cos(a)
            x = side * (breadth_at(y, z) + elev)
            row.append(add_vertex((x, y, z), col, 0.205))
        if rings:
            bridge(rings[-1], row)
        rings.append(row)
    pit = add_vertex(
        (side * (breadth_at(cy, cz) + 0.065), cy, cz),
        (0.009, 0.014, 0.012), 0.26)
    cap(rings[-1], pit)
    cap(rings[0], add_vertex(
        (side * (breadth_at(cy, cz) - 1.65), cy, cz),
        (0.061, 0.080, 0.069), 0.22))


for side in (-1, 1):
    build_eye(side)
    build_nostril(side)


# ---------------------------------------------------------------------------
# Bony cheek and operculum
# ---------------------------------------------------------------------------

operculum_outline = [
    (69, 19), (75, 27), (86, 33), (97, 35),
    (108, 32.5), (116, 25), (120, 14), (121, 2),
    (119, -11), (114, -23), (105, -32), (94, -37),
    (83, -35), (75, -28), (69, -17), (66, 1),
]

cheek_outline = [
    (50, -3), (53, 4), (59, 10), (68, 15),
    (77, 14), (82, 7), (83, -5), (79, -17),
    (71, -23), (62, -19), (56, -11),
]


def build_plate(side, outline, centre, gill=True):
    cy, cz = centre
    rings = []
    if gill:
        profiles = [
            (0.55, 1.33, 0),
            (0.90, 1.14, 0),
            (1.00, 0.92, 1),
            (0.989, 0.38, 2),
            (1.018, -0.54, 3),
        ]
    else:
        profiles = [(0.78, 0.80, 0), (1.00, -0.33, 1)]

    for factor, elevation, mode in profiles:
        row = []
        for by, bz in outline:
            y = lerp(cy, by, factor)
            z = lerp(cz, bz, factor)
            rear = smoothstep(85, 117, by)
            lower = smoothstep(5, -29, bz)
            lift = 0.0
            if gill:
                if mode == 0:
                    lift = rear * (0.46 + 0.35 * lower)
                elif mode == 1:
                    lift = rear * (1.33 + 0.25 * lower)
                elif mode == 2:
                    lift = rear * 1.07
                else:
                    lift = 0.0

            x = side * (breadth_at(y, z) + elevation + lift)
            col = skin_colour(y, z, side)
            pearl = blend((0.681, 0.715, 0.633),
                          (0.261, 0.360, 0.365),
                          smoothstep(-26, 26, z))
            col = blend(col, pearl, 0.46 if gill else 0.31)
            rough = 0.166
            metal = 0.10
            if gill and mode == 1:
                col = blend(col, (0.511, 0.553, 0.478), 0.25)
            if gill and mode == 2:
                col = blend(col, (0.065, 0.068, 0.054), 0.71)
                rough = 0.235
                metal = 0.01
            if gill and mode == 3:
                col = (0.043, 0.044, 0.037)
                rough = 0.265
                metal = 0.0

            row.append(add_vertex((x, y, z), col, rough, metal))
        if rings:
            bridge(rings[-1], row)
        rings.append(row)

    center_colour = blend(skin_colour(cy, cz, side),
                          (0.458, 0.536, 0.490), 0.39)
    apex = add_vertex(
        (side * (breadth_at(cy, cz) + (1.70 if gill else 1.05)),
         cy, cz), center_colour, 0.157, 0.102)
    cap(rings[0], apex)

    interior = add_vertex(
        (side * (breadth_at(cy, cz) - 5.0), cy, cz),
        (0.051, 0.053, 0.041), 0.26)
    cap(rings[-1], interior)

    if gill:
        for i in range(len(outline)):
            sharp(rings[3][i], rings[3][(i + 1) % len(outline)])


for side in (-1, 1):
    build_plate(side, cheek_outline, (67, -4), False)
    build_plate(side, operculum_outline, (93, -1), True)


# ---------------------------------------------------------------------------
# Fleshy, rayless adipose fin
# ---------------------------------------------------------------------------

adipose_profiles = [
    # Y, bottom Z, top Z, half thickness
    (403.5, 35.4, 39.6, 1.60),
    (410.0, 33.7, 42.7, 2.55),
    (416.0, 31.7, 46.4, 3.00),
    (423.0, 30.2, 49.2, 3.15),
    (430.0, 29.0, 50.4, 2.84),
    (436.0, 28.7, 49.5, 2.34),
    (440.5, 31.5, 47.8, 1.82),
    (444.0, 35.9, 45.2, 1.31),
    (447.0, 40.1, 43.0, 0.67),
]

adipose_rows = []
for y, low, high, width in adipose_profiles:
    row = []
    for k in range(8):
        a = k * 2.0 * pi / 8.0
        z = (low + high) * 0.5 + (high - low) * 0.5 * sin(a)
        x = width * cos(a) + 0.22 * sin((y - 403.0) * 0.11)
        c = blend((0.069, 0.111, 0.117), (0.026, 0.052, 0.059),
                  0.5 + 0.5 * sin(a))
        row.append(add_vertex((x, y, z), c, 0.196, 0.022))
    if adipose_rows:
        bridge(adipose_rows[-1], row)
    adipose_rows.append(row)

cap(adipose_rows[0], add_vertex(
    (0.0, 401.3, 37.7), (0.039, 0.076, 0.080), 0.20))
cap(adipose_rows[-1], add_vertex(
    (0.0, 448.1, 41.9), (0.048, 0.079, 0.082), 0.20))


# ---------------------------------------------------------------------------
# Ray-supported fins
#
# Each membrane is a closed, double-surfaced mesh. Individual ray paths
# establish the outline, camber and shading coordinates. Every strip is
# clipped at the same transverse planes as the body, including the stalk.
# ---------------------------------------------------------------------------

cut_planes = [76.0, 86.0, 98.0, 110.0]
cut_planes += [float(122 + 14 * i) for i in range(35)]


def sample_list(values, u):
    i = min(len(values) - 2, max(0, int(math.floor(u))))
    t = clamp(u - i)
    return tuple(lerp(a, b, t) for a, b in zip(values[i], values[i + 1]))


def clip_polygon(poly, plane, keep_low):
    if not poly:
        return []

    def inside(p):
        return p[2] <= plane + 1.0e-8 if keep_low else p[2] >= plane - 1.0e-8

    result = []
    a = poly[-1]
    ai = inside(a)
    for b in poly:
        bi = inside(b)
        if ai != bi:
            d = b[2] - a[2]
            if abs(d) > 1.0e-10:
                t = clamp((plane - a[2]) / d)
                result.append((lerp(a[0], b[0], t),
                               lerp(a[1], b[1], t), plane))
        if bi:
            result.append(b)
        a = b
        ai = bi

    cleaned = []
    for p in result:
        if not cleaned or (
            abs(p[0] - cleaned[-1][0]) +
            abs(p[1] - cleaned[-1][1]) > 1.0e-7
        ):
            cleaned.append(p)
    if len(cleaned) > 1:
        if (abs(cleaned[0][0] - cleaned[-1][0]) +
                abs(cleaned[0][1] - cleaned[-1][1]) < 1.0e-7):
            cleaned.pop()
    return cleaned


def orient_2d(a, b, c):
    return ((b[0] - a[0]) * (c[1] - a[1]) -
            (b[1] - a[1]) * (c[0] - a[0]))


def triangulate_strip(poly):
    if len(poly) < 3:
        return []
    area = sum(a[0] * b[1] - b[0] * a[1]
               for a, b in zip(poly, poly[1:] + poly[:1]))
    if abs(area) < 1.0e-11:
        return []
    work = list(poly if area > 0 else reversed(poly))
    result = []

    while len(work) > 3:
        candidate = None
        score = -1.0
        n = len(work)
        for i in range(n):
            a = work[(i - 1) % n]
            b = work[i]
            c = work[(i + 1) % n]
            cross = orient_2d(a, b, c)
            if cross < 1.0e-10:
                continue
            valid = True
            for j, p in enumerate(work):
                if j in ((i - 1) % n, i, (i + 1) % n):
                    continue
                if (orient_2d(a, b, p) >= -1.0e-10 and
                    orient_2d(b, c, p) >= -1.0e-10 and
                    orient_2d(c, a, p) >= -1.0e-10):
                    valid = False
                    break
            if not valid:
                continue
            length = ((a[0] - c[0]) ** 2 +
                      25.0 * (a[1] - c[1]) ** 2)
            quality = cross / (0.01 + length)
            if quality > score:
                candidate = i
                score = quality

        if candidate is None:
            # Collinear boundary points are retained in the adjacent strip.
            # Select a valid convex corner in the remaining polygon.
            candidate = max(
                range(len(work)),
                key=lambda k: orient_2d(
                    work[k - 1], work[k], work[(k + 1) % len(work)]))
        i = candidate
        result.append((work[i - 1], work[i], work[(i + 1) % len(work)]))
        work.pop(i)

    if len(work) == 3 and abs(orient_2d(*work)) > 1.0e-11:
        result.append(tuple(work))
    return result


def build_fin(kind, roots, tips, side=1, notch=0.034):
    count = len(roots)
    assert len(tips) == count

    cache = {}
    edge_use = {}
    ray_jitter = [random.uniform(-0.065, 0.065) for _ in roots]
    ray_jitter[0] = 0.0
    ray_jitter[-1] = 0.0
    phase = random.uniform(0.0, 2.0 * pi)

    def fin_point(p):
        u, t, y = p
        key = (round(u, 6), round(t, 6), round(y, 5))
        if key in cache:
            return cache[key]

        f = u / (count - 1)
        root = sample_list(roots, u)
        tip = sample_list(tips, u)
        x = lerp(root[0], tip[0], t)
        z = lerp(root[2], tip[2], t)
        camber = sin(pi * t)
        span = sin(pi * f)
        rim = abs(2.0 * f - 1.0)
        wave = sin(5.8 * f + phase + 1.15 * t)
        ray = 0.5 + 0.5 * cos(2.0 * pi * u)
        nx, nz = 1.0, 0.0

        if kind == 'caudal':
            x += 1.37 * camber * sin(3.8 * f + 0.7)
            x += 0.69 * t * t * wave
            z += 0.80 * camber * (2.0 * f - 1.0)
            half = (4.70 * (1.0 - t) ** 2.05 +
                    0.235 + 0.22 * ray * (1.0 - 0.60 * t))
            half *= 1.0 - 0.50 * rim ** 5
            root_col = (0.114, 0.184, 0.203)
            outer_col = (0.065, 0.100, 0.111)
            light_col = (0.197, 0.250, 0.249)
            pigment = 0.53 * rim ** 1.6 + 0.19 * t

        elif kind == 'dorsal':
            x += 1.26 * camber * (0.40 + span)
            x += 0.73 * t * t * wave
            z += 1.05 * camber * span
            half = (2.42 * (1.0 - t) ** 2.3 +
                    0.235 + 0.14 * ray * (1.0 - 0.48 * t))
            half *= 1.0 - 0.31 * rim ** 5
            root_col = (0.040, 0.083, 0.096)
            outer_col = (0.056, 0.088, 0.097)
            light_col = (0.163, 0.211, 0.221)
            pigment = 0.41 * rim + 0.29 * t

        elif kind == 'anal':
            x += -1.05 * camber * (0.65 + span)
            x += 0.47 * t * t * wave
            z -= 1.0 * camber * span
            half = (2.03 * (1.0 - t) ** 2.2 +
                    0.21 + 0.14 * ray * (1.0 - 0.5 * t))
            half *= 1.0 - 0.27 * rim ** 5
            root_col = (0.385, 0.423, 0.385)
            outer_col = (0.134, 0.163, 0.154)
            light_col = (0.378, 0.415, 0.392)
            pigment = 0.36 * rim + 0.36 * t

        elif kind == 'pectoral':
            x += side * (3.1 * camber * (0.67 + span) +
                         0.72 * t * t * wave)
            z += 2.24 * camber * (0.35 - f)
            nx, nz = side * 0.965, -0.262
            half = (2.22 * (1.0 - t) ** 2.1 +
                    0.22 + 0.12 * ray * (1.0 - 0.55 * t))
            half *= 1.0 - 0.29 * rim ** 5
            root_col = (0.285, 0.320, 0.279)
            outer_col = (0.086, 0.111, 0.104)
            light_col = (0.259, 0.290, 0.264)
            pigment = 0.43 * (1.0 - f) + 0.24 * t + 0.11 * rim

        else:
            x += side * (2.5 * camber + 0.52 * t * t * wave)
            z -= 1.60 * camber * (0.5 + span)
            nx, nz = side * 0.79, -0.613
            half = (1.94 * (1.0 - t) ** 2.05 +
                    0.22 + 0.12 * ray * (1.0 - 0.48 * t))
            half *= 1.0 - 0.25 * rim ** 5
            root_col = (0.505, 0.526, 0.470)
            outer_col = (0.154, 0.180, 0.164)
            light_col = (0.410, 0.435, 0.396)
            pigment = 0.35 * (1.0 - f) + 0.34 * t + 0.10 * rim

        colour = blend(light_col, outer_col, pigment)
        colour = blend(root_col, colour, smoothstep(0.04, 0.67, t))
        colour = tint(colour, 0.973 + 0.027 * sin(7.1 * f + phase))
        i = min(count - 2, max(0, int(u)))
        ray_coord = u + lerp(ray_jitter[i], ray_jitter[i + 1], u - i)
        mask = 0.80 + 0.20 * smoothstep(0.05, 0.40, t)
        data = (ray_coord, t, mask)
        rough = 0.193 + 0.038 * t
        a = add_vertex((x + nx * half, y, z + nz * half),
                       colour, rough, 0.024, fin=data)
        b = add_vertex((x - nx * half, y, z - nz * half),
                       tint(colour, 0.987), rough, 0.024, fin=data)
        cache[key] = (a, b)
        return a, b

    def record_edge(a, b):
        key = tuple(sorted((a[0], b[0])))
        if key in edge_use:
            edge_use[key][0] += 1
        else:
            edge_use[key] = [1, a, b]

    for i in range(count - 1):
        a = roots[i]
        b = roots[i + 1]
        c = tips[i + 1]
        d = tips[i]
        middle_y = (c[1] + d[1]) * 0.5
        root_y = (a[1] + b[1]) * 0.5
        depth = notch * random.uniform(0.68, 1.23)
        tip_t = 1.0 - depth
        dip_y = lerp(root_y, middle_y, tip_t)

        # Keep the notch on the same side of a cut as both adjacent tips.
        for plane in cut_planes:
            if dip_y < plane < min(c[1], d[1]):
                dip_y = plane + 0.045
                tip_t = clamp((dip_y - root_y) /
                              max(0.001, middle_y - root_y), 0.0, 0.9997)

        polygon = [
            (float(i), 0.0, a[1]),
            (float(i + 1), 0.0, b[1]),
            (float(i + 1), 1.0, c[1]),
            (i + 0.5, tip_t, dip_y),
            (float(i), 1.0, d[1]),
        ]
        lowest = min(p[2] for p in polygon)
        highest = max(p[2] for p in polygon)
        pieces = []
        remaining = polygon
        for plane in cut_planes:
            if plane <= lowest + 1.0e-7 or plane >= highest - 1.0e-7:
                continue
            lower = clip_polygon(remaining, plane, True)
            if len(lower) >= 3:
                pieces.append(lower)
            remaining = clip_polygon(remaining, plane, False)
        if len(remaining) >= 3:
            pieces.append(remaining)

        for piece in pieces:
            for tri in triangulate_strip(piece):
                p, q, r = [fin_point(v) for v in tri]
                if len({p[0], q[0], r[0]}) != 3:
                    continue
                face(p[0], q[0], r[0])
                face(r[1], q[1], p[1])
                record_edge(p, q)
                record_edge(q, r)
                record_edge(r, p)

    # Genuine thickness around every exposed edge of the membrane.
    for use, a, b in edge_use.values():
        if use == 1:
            face(a[0], b[0], b[1], a[1])
            sharp(a[0], b[0])
            sharp(a[1], b[1])


# Caudal fin. The central rays are shorter and the lobes have rounded points.
# The two extremal vertices are exactly 600 mm aft and 140 mm apart.
caudal_outline = [
    (590.7, -67.6), (600.0, -70.0),
    (599.1, -61.7), (593.0, -52.5),
    (586.6, -43.5), (581.4, -34.8),
    (577.2, -26.0), (574.2, -17.1),
    (571.9, -8.5), (571.0, 0.0),
    (572.1, 8.7), (574.5, 17.5),
    (577.9, 26.1), (582.4, 34.9),
    (587.8, 43.7), (594.0, 52.4),
    (599.2, 61.5), (600.0, 70.0),
    (591.0, 67.8),
]
caudal_roots = []
caudal_tips = []
for i, (y, z) in enumerate(caudal_outline):
    s = 2.0 * i / (len(caudal_outline) - 1) - 1.0
    caudal_roots.append((0.0, 505.1 - 24.2 * s * s, 15.7 * s))
    caudal_tips.append((0.0, y, z))

build_fin('caudal', caudal_roots, caudal_tips, notch=0.019)

dorsal_outline = [
    (270.1, 107.0), (278.4, 115.6),
    (286.3, 115.0), (294.7, 109.6),
    (303.0, 102.2), (311.5, 94.9),
    (320.1, 87.9), (328.3, 81.4),
    (336.9, 75.8), (345.0, 71.1),
    (353.0, 67.4), (360.7, 64.1),
]
dorsal_roots = []
dorsal_tips = []
for i, (y, z) in enumerate(dorsal_outline):
    f = i / (len(dorsal_outline) - 1)
    ry = 245.0 + 86.0 * f
    h = section(ry)[1]
    dorsal_roots.append((0.0, ry, h - 3.6))
    dorsal_tips.append((0.0, y, z))
build_fin('dorsal', dorsal_roots, dorsal_tips, notch=0.035)

anal_outline = [
    (416.8, -71.1), (424.1, -76.4),
    (431.4, -75.5), (438.2, -71.2),
    (444.3, -65.4), (450.2, -60.3),
    (456.0, -55.4), (461.6, -50.3),
    (466.7, -45.6), (471.7, -41.4),
    (476.1, -37.8), (480.1, -34.9),
    (483.7, -32.0), (486.9, -29.7),
]
anal_roots = []
anal_tips = []
for i, (y, z) in enumerate(anal_outline):
    f = i / (len(anal_outline) - 1)
    ry = 385.5 + 74.0 * f
    h = section(ry)[2]
    anal_roots.append((0.0, ry, -h + 3.05))
    anal_tips.append((0.0, y, z))
build_fin('anal', anal_roots, anal_tips, notch=0.041)

pectoral_outline = [
    (49.3, 198.5, -35.5),
    (50.1, 194.4, -40.2),
    (50.2, 189.1, -44.0),
    (49.7, 183.4, -47.5),
    (48.5, 177.0, -50.0),
    (46.9, 171.1, -52.1),
    (44.9, 165.1, -53.4),
    (42.7, 159.9, -54.0),
    (40.0, 155.3, -53.8),
    (37.3, 151.1, -52.7),
    (34.8, 147.4, -50.6),
]

pelvic_outline = [
    (31.3, 354.1, -73.9),
    (32.0, 351.0, -77.0),
    (31.2, 347.6, -79.8),
    (29.3, 343.4, -81.1),
    (26.5, 338.6, -81.6),
    (23.5, 334.6, -80.5),
    (20.0, 330.2, -78.2),
    (16.6, 326.7, -75.1),
]

for side in (-1, 1):
    roots = []
    tips = []
    for i, (x, y, z) in enumerate(pectoral_outline):
        f = i / (len(pectoral_outline) - 1)
        ry = 116.5 + 17.6 * f
        rz = -17.8 - 17.4 * f
        rx = breadth_at(ry, rz) - 1.70
        roots.append((side * rx, ry, rz))
        tips.append((side * x, y, z + 0.45 * side * sin(pi * f)))
    build_fin('pectoral', roots, tips, side, 0.026)

    roots = []
    tips = []
    for i, (x, y, z) in enumerate(pelvic_outline):
        f = i / (len(pelvic_outline) - 1)
        ry = 281.3 + 25.5 * f
        w, top, bottom, seam = section(ry)
        rx = 12.4 - 5.7 * f
        rz = -bottom * sqrt(max(0.0, 1.0 - (rx / w) ** 2)) + 2.4
        roots.append((side * rx, ry, rz))
        tips.append((side * x, y, z + 0.38 * side * sin(pi * f)))
    build_fin('pelvic', roots, tips, side, 0.033)


# ---------------------------------------------------------------------------
# Mesh assembly and outward orientation
# ---------------------------------------------------------------------------

assert triangles() <= 6000, "Sockeye exceeds the triangle budget"

mesh = bpy.data.meshes.new("Sockeye")
mesh.from_pydata(vertices, [], faces)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.verts.index_update()
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Orient each closed component independently. This also handles the mirrored
# orbital tissue, plates and paired fins.
unvisited = set(bm.faces)
while unvisited:
    initial = unvisited.pop()
    component = [initial]
    pending = [initial]
    while pending:
        current = pending.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    component.append(neighbour)
                    pending.append(neighbour)

    reference = component[0].verts[0].co.copy()
    volume6 = 0.0
    for polygon in component:
        points = [v.co - reference for v in polygon.verts]
        for i in range(1, len(points) - 1):
            volume6 += points[0].dot(points[i].cross(points[i + 1]))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

for polygon in bm.faces:
    polygon.smooth = True

for edge in bm.edges:
    key = tuple(sorted((edge.verts[0].index, edge.verts[1].index)))
    edge.smooth = key not in sharp_edges

bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()

assert len(mesh.vertices) == len(vertices)
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 6000

sockeye = bpy.data.objects.new("Sockeye", mesh)
bpy.context.scene.collection.objects.link(sockeye)
sockeye.location = (0.0, 0.0, 0.0)
sockeye.rotation_euler = (0.0, 0.0, 0.0)
sockeye.scale = (1.0, 1.0, 1.0)

# Bake-source attributes. The surface resolves into one Principled material.
colour_attr = mesh.color_attributes.new(
    name="Pigment", type='FLOAT_COLOR', domain='POINT')
surface_attr = mesh.attributes.new(
    name="Surface", type='FLOAT_VECTOR', domain='POINT')
fin_attr = mesh.attributes.new(
    name="FinRays", type='FLOAT_VECTOR', domain='POINT')
eye_attr = mesh.attributes.new(
    name="Cornea", type='FLOAT_VECTOR', domain='POINT')
flow_attr = mesh.attributes.new(
    name="Meridian", type='FLOAT', domain='POINT')
detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE')

# Reacquire references after adding all custom data layers.
colour_attr = mesh.color_attributes["Pigment"]
surface_attr = mesh.attributes["Surface"]
fin_attr = mesh.attributes["FinRays"]
eye_attr = mesh.attributes["Cornea"]
flow_attr = mesh.attributes["Meridian"]
detail_attr = mesh.attributes["detail"]

for i in range(len(vertices)):
    colour_attr.data[i].color = colours[i]
    surface_attr.data[i].vector = properties[i]
    fin_attr.data[i].vector = fin_data[i]
    eye_attr.data[i].vector = eye_data[i]
    flow_attr.data[i].value = flow_data[i]

for polygon in mesh.polygons:
    y = sum(mesh.vertices[i].co.y for i in polygon.vertices)
    y /= len(polygon.vertices)
    detail_attr.data[polygon.index].value = (
        1.0 if y <= 0.125 else
        0.45 * (1.0 - smoothstep(0.125, 0.152, y))
    )


# ---------------------------------------------------------------------------
# Single bakeable wet-skin material
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("Sockeye_Ocean_Silver")
material.use_nodes = True
material.diffuse_color = (0.42, 0.55, 0.59, 1.0)
mesh.materials.append(material)

nodes = material.node_tree.nodes
links = material.node_tree.links
nodes.clear()


def node(kind, label, x, y):
    n = nodes.new(kind)
    n.name = label
    n.label = label
    n.location = (x, y)
    return n


def plug(value, socket):
    if isinstance(value, (int, float)):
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


def math_node(op, a, b=None, label="", x=0, y=0, clamp_result=False):
    n = node("ShaderNodeMath", label or op, x, y)
    n.operation = op
    n.use_clamp = clamp_result
    plug(a, n.inputs[0])
    if b is not None:
        plug(b, n.inputs[1])
    return n.outputs[0]


def add(a, b, label="", x=0, y=0):
    return math_node('ADD', a, b, label, x, y)


def sub(a, b, label="", x=0, y=0):
    return math_node('SUBTRACT', a, b, label, x, y)


def mul(a, b, label="", x=0, y=0):
    return math_node('MULTIPLY', a, b, label, x, y)


def absolute(a, label="", x=0, y=0):
    return math_node('ABSOLUTE', a, None, label, x, y)


def cosine(a, label="", x=0, y=0):
    return math_node('COSINE', a, None, label, x, y)


def power(a, b, label="", x=0, y=0):
    return math_node('POWER', a, b, label, x, y)


def limit(a, label="", x=0, y=0):
    return math_node('MULTIPLY', a, 1.0, label, x, y, True)


def smooth_range(value, lo, hi, label, x, y):
    n = node("ShaderNodeMapRange", label, x, y)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    plug(value, n.inputs["Value"])
    n.inputs["From Min"].default_value = lo
    n.inputs["From Max"].default_value = hi
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0
    return n.outputs[0]


def separate(vector, label, x, y):
    n = node("ShaderNodeSeparateXYZ", label, x, y)
    plug(vector, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


def combine(xv, yv, zv, label, x, y):
    n = node("ShaderNodeCombineXYZ", label, x, y)
    plug(xv, n.inputs[0])
    plug(yv, n.inputs[1])
    plug(zv, n.inputs[2])
    return n.outputs[0]


def vector_scale(v, amount, label, x, y):
    n = node("ShaderNodeVectorMath", label, x, y)
    n.operation = 'SCALE'
    plug(v, n.inputs[0])
    plug(amount, n.inputs["Scale"])
    return n.outputs[0]


def noise(v, scale, detail, roughness, label, x, y):
    n = node("ShaderNodeTexNoise", label, x, y)
    n.noise_dimensions = '3D'
    plug(v, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    return n.outputs["Fac"]


def mix_colour(a, b, factor, label, x, y, mode='MIX'):
    n = node("ShaderNodeMixRGB", label, x, y)
    n.blend_type = mode
    plug(factor, n.inputs[0])
    plug(a, n.inputs[1])
    plug(b, n.inputs[2])
    return n.outputs[0]


def scale_colour(colour, factor, label, x, y):
    return mix_colour(colour, factor, 1.0, label, x, y, 'MULTIPLY')


output = node("ShaderNodeOutputMaterial", "Surface Output", 3460, 480)
principled = node("ShaderNodeBsdfPrincipled", "Wet Sockeye", 3150, 480)
links.new(principled.outputs["BSDF"], output.inputs["Surface"])

pigment = attribute("Pigment", -2500, 1200)
surface = attribute("Surface", -2500, 920)
rays = attribute("FinRays", -2500, -750)
cornea = attribute("Cornea", -2500, 2050)
meridian = attribute("Meridian", -2500, -200)

rough_base, metal_base, scale_mask = separate(
    surface.outputs["Vector"], "Skin properties", -2270, 920)
ray_u, ray_t, fin_mask = separate(
    rays.outputs["Vector"], "Ray paths", -2270, -750)
eye_u, eye_v, eye_mask = separate(
    cornea.outputs["Vector"], "Eye coordinates", -2270, 2050)

texcoord = node("ShaderNodeTexCoord", "Local coordinates", -2500, 480)
position = vector_scale(texcoord.outputs["Object"], 1000.0,
                        "Millimetres", -2270, 480)
px, py, pz = separate(position, "Body coordinates", -2050, 480)

# Broad organic variation is sampled in three dimensions to keep the
# markings different on opposite flanks.
broad = noise(position, 0.024, 3.2, 0.57,
              "Subtle pigment variation", -1800, 1340)
film = noise(position, 0.087, 3.4, 0.61,
             "Broken wet film", -1800, 1110)
micro = noise(position, 0.300, 2.2, 0.53,
              "Fine surface variation", -1800, 880)
loss_noise = noise(position, 0.046, 2.6, 0.60,
                   "Rubbed scale patches", -1800, 650)
warp_noise = noise(position, 0.054, 2.4, 0.53,
                   "Scale alignment variation", -1800, 390)

body_var = add(0.917, mul(broad, 0.166, "Pigment range", -1530, 1340),
               "Organic tonal variation", -1320, 1340)
body_colour = scale_colour(pigment.outputs["Color"], body_var,
                           "Natural skin pigment", -1070, 1340)

# A restrained, diffuse lateral line. Its height and strength wander along
# the body, with no modelled line, individual marks or repeated dots.
line_drift = mul(sub(broad, 0.5, "Line wander centre", -1520, 520),
                 5.0, "Lateral drift", -1300, 520)
line_height = add(2.45, line_drift, "Sensory line height", -1090, 520)
line_dist = absolute(sub(pz, line_height, "Line distance", -870, 520),
                     "Line falloff", -660, 520)
line_mask = sub(1.0, smooth_range(line_dist, 0.30, 2.65,
                                 "Soft lateral line", -450, 520),
                "Lateral line profile", -230, 520)
line_mask = mul(line_mask, scale_mask, "Lateral skin mask", -20, 520)
line_mask = mul(line_mask, 0.105, "Faint lateral pigmentation", 190, 520)
body_colour = mix_colour(body_colour, (0.207, 0.310, 0.326),
                         line_mask, "Lateral pigment", 420, 1290)

# Irregular rubbed patches expose a slightly duller layer underneath.
loss = smooth_range(loss_noise, 0.651, 0.772,
                    "Partial scale loss", -1490, 700)
loss = mul(loss, scale_mask, "Loss confined to scales", -1270, 700)
remaining = sub(1.0, mul(loss, 0.94, "Exposed skin", -1050, 700),
                "Remaining scale coverage", -830, 700)
active_scales = mul(scale_mask, remaining,
                    "Intact scale surface", -610, 700)

dull_colour = mix_colour(body_colour, (0.397, 0.471, 0.461),
                         0.28, "Underlying skin tone", 650, 1400)
body_colour = mix_colour(body_colour, dull_colour, loss,
                         "Rubbed flank", 900, 1290)

# Fine overlapping scales are confined to the normal channel.
# Two staggered curved rows form the exposed margins of cycloid scales.
warp = mul(sub(warp_noise, 0.5, "Warp centre", -1510, 190),
           0.92, "Uneven scale rows", -1300, 190)
axial = add(py, warp, "Scale longitudinal coordinate", -1090, 190)
axial = mul(axial, 1.537, "Scale pitch", -870, 190)
circ = add(meridian.outputs["Fac"],
           mul(sub(film, 0.5, "Row offset centre", -1510, -10),
               0.70, "Row offset", -1300, -10),
           "Curved scale coordinate", -1090, -10)
circ = mul(circ, 1.0472, "Row pitch", -870, -10)

row_cos = cosine(circ, "Scale row curvature", -650, -10)
curve = mul(row_cos, 1.18, "Overlapping arcs", -440, -10)
arc_a = cosine(add(axial, curve, "First row phase", -220, 190),
               "First scale arc", 0, 190)
arc_b = cosine(sub(add(axial, pi, "Stagger", -440, -210),
                   curve, "Second row phase", -220, -210),
               "Second scale arc", 0, -210)

row_blend = smooth_range(row_cos, -0.24, 0.24,
                         "Staggered row blend", 0, -10)
scale_a = mul(arc_a, row_blend, "First row", 230, 190)
scale_b = mul(arc_b, sub(1.0, row_blend, "Other row", 230, -200),
              "Second row", 450, -200)
arc = add(scale_a, scale_b, "Cycloid overlap", 680, 70)
arc = add(mul(arc, 0.5, "Arc amplitude", 900, 70),
          0.5, "Scale relief", 1110, 70)
arc = power(arc, 2.4, "Fine scale margins", 1310, 70)
arc = mul(arc, active_scales, "Scale relief mask", 1510, 70)
arc = mul(arc, add(0.44, mul(micro, 0.86, "Glint strength", 1100, -110),
                   "Irregular scale glints", 1310, -110),
          "Broken scale relief", 1730, 70)

# Fins have individual tapered principal rays and finer branching fibres.
ray_bend = mul(sub(film, 0.5, "Ray drift centre", -1800, -720),
               0.043, "Ray irregularity", -1590, -720)
ray_phase = add(ray_u, ray_bend, "Ray coordinate", -1370, -720)
ray_phase = mul(ray_phase, 2.0 * pi, "Ray spacing", -1150, -720)
main_ray = add(mul(cosine(ray_phase, "Primary fibres", -930, -720),
                   0.5, "Fibre amplitude", -710, -720),
               0.5, "Ray profile", -500, -720)
main_ray = power(main_ray, 5.8, "Round principal rays", -280, -720)

branch_phase = add(mul(ray_phase, 2.0, "Branch frequency", -930, -960),
                   mul(ray_t, 0.83, "Branch splay", -930, -1150),
                   "Branch phase", -710, -960)
branch = add(mul(cosine(branch_phase, "Fine fibres", -500, -960),
                 0.5, "Fine fibre amplitude", -280, -960),
             0.5, "Fine fibre profile", -60, -960)
branch = power(branch, 5.0, "Fine ray tips", 160, -960)
branch = mul(branch, smooth_range(ray_t, 0.31, 0.92,
                                  "Ray branching", -60, -1150),
             "Distal branches", 380, -960)

ray_relief = add(mul(main_ray, 0.76, "Main ray weight", 160, -720),
                 mul(branch, 0.27, "Branch weight", 600, -960),
                 "Ray structure", 820, -750)
ray_relief = mul(ray_relief, fin_mask, "Fin relief mask", 1040, -750)
fin_colour_mask = mul(ray_relief, 0.29, "Subtle pale rays", 1260, -750)
body_colour = mix_colour(body_colour, (0.327, 0.363, 0.334),
                         fin_colour_mask, "Fin ray pigment", 1520, 1260)

# A deep, glossy pupil and a muted golden-silver iris under the domed eye.
eye_r2 = add(mul(eye_u, eye_u, "Eye Y squared", -2030, 2200),
             mul(eye_v, eye_v, "Eye Z squared", -2030, 2010),
             "Eye radius squared", -1810, 2100)
eye_r = math_node('SQRT', eye_r2, None, "Eye radius", -1590, 2100)
pupil_edge = smooth_range(eye_r, 0.485, 0.532,
                          "Soft pupil margin", -1370, 2310)
iris_edge = smooth_range(eye_r, 0.755, 0.985,
                         "Dark iris perimeter", -1370, 2080)
iris_inner = smooth_range(eye_r, 0.53, 0.71,
                          "Inner iris", -1370, 1850)

iris = mix_colour((0.292, 0.229, 0.105), (0.537, 0.477, 0.286),
                  iris_inner, "Golden silver iris", -1130, 2080)
iris = mix_colour(iris, (0.043, 0.049, 0.036),
                  iris_edge, "Limbal pigmentation", -890, 2080)
iris_grain = noise(position, 0.49, 2.0, 0.52,
                   "Iris tissue", -1120, 1700)
iris = scale_colour(iris, add(0.78, mul(iris_grain, 0.42,
                                       "Iris flecks", -880, 1700),
                             "Iris luminosity", -650, 1700),
                    "Iris variation", -410, 2080)
eye_colour = mix_colour((0.0012, 0.0020, 0.0025),
                        iris, pupil_edge, "Deep pupil", -170, 2080)
corneal_mask = smooth_range(eye_mask, 0.10, 0.94,
                            "Corneal boundary", 70, 2080)
final_colour = mix_colour(body_colour, eye_colour, corneal_mask,
                          "Eye and skin colour", 2330, 1260)

# The wet film changes roughness over several spatial scales. The cornea
# remains smooth, while exposed skin in rubbed patches is less reflective.
wet_variation = sub(film, 0.5, "Film variation centre", 650, 910)
wet_variation = mul(wet_variation, 0.157, "Uneven highlights", 870, 910)
fine_variation = mul(sub(micro, 0.5, "Fine film centre", 650, 740),
                     0.055, "Fine film variation", 870, 740)
roughness = add(rough_base, wet_variation, "Wet roughness", 1100, 910)
roughness = add(roughness, fine_variation, "Broken reflection", 1320, 910)
roughness = add(roughness, mul(loss, 0.099, "Dull exposed patches", 1320, 740),
                "Skin roughness", 1540, 910)
roughness = sub(roughness, mul(ray_relief, 0.022, "Glossy fin rays", 1540, 730),
                "Fin roughness", 1760, 910)
roughness = math_node('MAXIMUM', roughness, 0.092,
                      "Minimum skin roughness", 1980, 910)
roughness = math_node('MINIMUM', roughness, 0.36,
                      "Maximum skin roughness", 2200, 910)
roughness = add(
    mul(roughness, sub(1.0, corneal_mask, "Outside eye", 2190, 730),
        "Skin roughness mask", 2420, 910),
    mul(corneal_mask, 0.054, "Glossy cornea", 2420, 730),
    "Final wet roughness", 2650, 910)

metallic = mul(metal_base,
               sub(1.0, mul(loss, 0.74, "Lost silver", 1740, 500),
                   "Silver coverage", 1960, 500),
               "Low silver metallic response", 2190, 500)
metallic = mul(metallic, sub(1.0, corneal_mask, "Nonmetal eye", 2410, 500),
               "Final metallic", 2640, 500)

# True microrelief is baked exclusively through the Normal input.
film_height = mul(sub(micro, 0.5, "Film height centre", 1530, -350),
                  0.105, "Thin slime relief", 1750, -350)
height = add(mul(arc, 0.53, "Scale bump strength", 1950, 70),
             mul(ray_relief, 0.83, "Ray bump strength", 1950, -170),
             "Skin and fin relief", 2180, 20)
height = add(height, film_height, "Wet surface relief", 2400, 20)
height = mul(height, sub(1.0, corneal_mask, "Smooth eye mask", 2400, -200),
             "Final microrelief", 2620, 20)

bump = node("ShaderNodeBump", "Microscopic wet surface", 2850, 30)
bump.inputs["Strength"].default_value = 0.47
bump.inputs["Distance"].default_value = 0.000145
plug(height, bump.inputs["Height"])

plug(final_colour, principled.inputs["Base Color"])
plug(metallic, principled.inputs["Metallic"])
plug(roughness, principled.inputs["Roughness"])
links.new(bump.outputs["Normal"], principled.inputs["Normal"])

mesh.update()
