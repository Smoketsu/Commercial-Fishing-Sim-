import bpy
import bmesh
import mathutils
import math
import random

random.seed(1967)

# Ocean-bright sockeye salmon, Oncorhynchus nerka.
# Construction dimensions are millimetres. Mesh coordinates are metres.
# Nose at the origin, longitudinal axis +Y, dorsal surface +Z.

pi = math.pi
tau = 2.0 * pi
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
anatomy = []
tissues = []
normal_guides = {}

hard_edges = set()
seam_edges = set()


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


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


def signed_power(x, p):
    return math.copysign(abs(x) ** p, x)


def lookup(table, y):
    if y <= table[0][0]:
        return table[0][1:]

    for a, b in zip(table, table[1:]):
        if y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            return tuple(
                lerp(x, z, t) for x, z in zip(a[1:], b[1:])
            )

    return table[-1][1:]


def vertex(p, colour, rough=0.17, metal=0.0, scale=0.0,
           skin=(0.0, 0.0, 0.0),
           ray=(0.0, 0.0, 0.0),
           eye=(0.0, 0.0, 0.0),
           meridian=None,
           region=(0.0, 0.0, 0.0),
           tissue=(0.0, 0.0, 0.0)):

    i = len(verts)

    verts.append(tuple(v * 0.001 for v in p))
    pigments.append((*colour, 1.0))
    surfaces.append((rough, metal, scale))
    skins.append(skin)
    rays.append(ray)
    eyes.append(eye)
    meridians.append(p[2] if meridian is None else meridian)
    anatomy.append(region)
    tissues.append(tissue)

    return i


def face(*indices):
    result = []

    for i in indices:
        if not result or result[-1] != i:
            result.append(i)

    if len(result) > 1 and result[0] == result[-1]:
        result.pop()

    if len(result) >= 3 and len(result) == len(set(result)):
        faces.append(tuple(result))


def sharp(a, b):
    if a != b:
        hard_edges.add(tuple(sorted((a, b))))


def seam(a, b):
    if a != b:
        seam_edges.add(tuple(sorted((a, b))))


def seam_ring(row):
    for i, a in enumerate(row):
        seam(a, row[(i + 1) % len(row)])


def bridge(a, b, closed=True):
    assert len(a) == len(b)

    count = len(a) if closed else len(a) - 1

    for i in range(count):
        j = (i + 1) % len(a)
        face(a[i], a[j], b[j], b[i])


def cap(row, center):
    for i, a in enumerate(row):
        face(a, row[(i + 1) % len(row)], center)


def stitch_open(a, b, pa=None, pb=None):
    if pa is None:
        pa = [i / (len(a) - 1) for i in range(len(a))]

    if pb is None:
        pb = [i / (len(b) - 1) for i in range(len(b))]

    i = 0
    j = 0

    while i < len(a) - 1 or j < len(b) - 1:
        u = pa[i + 1] if i < len(a) - 1 else 2.0
        v = pb[j + 1] if j < len(b) - 1 else 2.0

        if abs(u - v) < 1.0e-7:
            face(a[i], a[i + 1], b[j + 1], b[j])
            i += 1
            j += 1

        elif u < v:
            face(a[i], a[i + 1], b[j])
            i += 1

        else:
            face(a[i], b[j + 1], b[j])
            j += 1


def circular_join(a, b):
    stitch_open(a + [a[0]], b + [b[0]])


def triangle_count():
    return sum(len(p) - 2 for p in faces)


# ---------------------------------------------------------------------------
# Body proportions and original deformation stations
# ---------------------------------------------------------------------------

body_table = [
    (76,  23.5, 39.8, 38.6, 0.0),
    (86,  25.5, 43.5, 42.5, 0.0),
    (98,  27.6, 47.4, 46.8, 0.0),
    (110, 29.1, 51.3, 51.0, 0.0),
    (122, 30.5, 54.6, 54.6, 0.0),
    (136, 32.0, 58.3, 58.3, 0.0),
    (150, 33.3, 61.4, 61.4, 0.0),
    (164, 34.3, 64.0, 64.0, 0.0),
    (178, 35.0, 66.0, 66.0, 0.0),
    (192, 35.6, 67.5, 67.5, 0.0),
    (206, 35.9, 68.5, 68.5, 0.0),
    (220, 36.0, 69.0, 69.0, 0.0),
    (234, 35.9, 68.9, 68.9, 0.0),
    (248, 35.6, 68.3, 68.3, 0.0),
    (262, 35.0, 67.3, 67.3, 0.0),
    (276, 34.3, 65.9, 65.9, 0.0),
    (290, 33.4, 64.2, 64.2, 0.0),
    (304, 32.3, 62.1, 62.1, 0.0),
    (318, 31.1, 59.8, 59.8, 0.0),
    (332, 29.7, 57.2, 57.2, 0.0),
    (346, 28.1, 54.4, 54.4, 0.0),
    (360, 26.4, 51.3, 51.3, 0.0),
    (374, 24.5, 47.9, 47.9, 0.0),
    (388, 22.6, 44.3, 44.3, 0.0),
    (402, 20.5, 40.4, 40.4, 0.0),
    (416, 18.4, 36.3, 36.3, 0.0),
    (430, 16.3, 32.0, 32.0, 0.0),
    (444, 14.2, 27.9, 27.9, 0.0),
    (458, 12.3, 24.3, 24.3, 0.0),
    (472, 10.8, 21.6, 21.6, 0.0),
    (486,  9.5, 20.0, 20.0, 0.0),
    (500,  8.3, 20.8, 20.8, 0.0),
]

head_table = [
    (0.0,   0.0,  0.0,  0.0, 0.0),
    (0.95,  3.3,  2.8,  2.5, 0.0),
    (3.0,   6.3,  5.7,  5.9, 0.0),
    (6.5,   8.9,  9.1,  9.8, 0.0),
    (11.0, 10.9, 12.4, 13.2, 0.0),
    (17.0, 12.8, 16.0, 16.7, 0.0),
    (24.0, 14.5, 19.7, 20.1, 0.0),
    (31.0, 15.9, 23.0, 23.0, 0.0),
    (38.0, 17.2, 26.0, 25.8, 0.0),
    (45.0, 18.4, 28.8, 28.3, 0.0),
    (52.0, 19.6, 31.4, 30.7, 0.0),
    (60.0, 20.9, 34.3, 33.4, 0.0),
    (68.0, 22.2, 37.1, 36.0, 0.0),
    (76.0, 23.5, 39.8, 38.6, 0.0),
]


def section(y):
    return lookup(head_table if y < 76.0 else body_table, y)


def profile_x(y, z, sides=20):
    w, top, bottom, center = section(y)
    h = top if z >= 0.0 else bottom
    s = clamp(abs(z) / max(h, 0.001))

    for k in range(sides // 4):
        a = tau * k / sides
        b = tau * (k + 1) / sides

        if s <= sin(b) + 1.0e-7:
            f = (s - sin(a)) / max(1.0e-7, sin(b) - sin(a))

            return w * lerp(
                max(0.0, cos(a)) ** 0.945,
                max(0.0, cos(b)) ** 0.945, f)

    return 0.0


def natural_colour(y, z, side):
    w, top, bottom, center = section(y)
    h = z / max(1.0, top if z >= 0.0 else bottom)

    h += 0.013 * sin(y * 0.041 + side * 1.31)
    h += 0.008 * sin(y * 0.078 - side * 0.76)

    c = blend(
        (0.545, 0.599, 0.592),
        (0.631, 0.693, 0.683),
        ss(-1.0, -0.43, h))

    c = blend(c, (0.613, 0.730, 0.755),
              ss(-0.48, 0.15, h))

    c = blend(c, (0.226, 0.410, 0.438),
              ss(0.12, 0.49, h))

    c = blend(c, (0.040, 0.143, 0.156),
              ss(0.34, 0.64, h))

    c = blend(c, (0.013, 0.047, 0.090),
              ss(0.48, 0.81, h))

    c = blend(c, (0.005, 0.017, 0.038),
              ss(0.75, 1.0, h))

    head = blend(
        (0.498, 0.552, 0.548),
        (0.626, 0.718, 0.748),
        ss(-0.94, -0.18, h))

    head = blend(
        head, (0.421, 0.581, 0.619),
        ss(-0.075, 0.24, h))

    head = blend(
        head, (0.065, 0.177, 0.193),
        ss(0.115, 0.43, h))

    head = blend(
        head, (0.012, 0.043, 0.079),
        ss(0.278, 0.595, h))

    head = blend(
        head, (0.005, 0.018, 0.039),
        ss(0.49, 0.93, h))

    c = blend(head, c, ss(75.0, 143.0, y))

    tail = blend(
        (0.250, 0.320, 0.311),
        (0.048, 0.093, 0.110),
        ss(-0.86, 0.90, h))

    return blend(c, tail, 0.78 * ss(460.0, 517.0, y))


def body_vertex(x, y, z, coverage=1.0, colour=None,
                skin_weight=1.0, rough=None, metal=None,
                gill_shadow=0.0, plate=0.0,
                eye_coords=(0.0, 0.0, 0.0),
                tissue=(0.0, 0.0, 0.0)):

    w, top, bottom, center = section(y)
    h = z / max(1.0, top if z >= 0.0 else bottom)
    side = -1.0 if x < 0.0 else 1.0

    col = natural_colour(y, z, side) if colour is None else colour

    sc = ss(106.0, 142.0, y)
    sc *= 1.0 - 0.76 * ss(452.0, 513.0, y)
    sc *= coverage

    if rough is None:
        rough = 0.162 + 0.022 * abs(h)

    if metal is None:
        metal = 0.017 + 0.145 * exp(-((h + 0.040) / 0.60) ** 2)
        metal *= 0.82 + 0.18 * ss(29.0, 129.0, y)

    theta = math.asin(clamp(h, -1.0, 1.0))
    hh = top if z >= 0.0 else bottom

    arc = (
        0.5 * (hh + w) * theta
        + 0.25 * (hh - w) * sin(2.0 * theta)
    )

    return vertex(
        (x, y, z), col, rough, metal, sc,
        skin=(h, skin_weight, ss(48.0, 130.0, y)),
        eye=eye_coords,
        meridian=arc,
        region=(gill_shadow, plate, 0.0),
        tissue=tissue)


# ---------------------------------------------------------------------------
# Continuous rounded cranium
# ---------------------------------------------------------------------------

head_stations = [
    0.95, 2.6, 4.9, 7.7, 11.5, 16.5,
    22.0, 27.0, 32.0, 38.0, 43.0,
    48.8, 52.0, 56.0, 60.0, 68.0, 76.0,
]

head_rows = []

eye_start = head_stations.index(22.0)
eye_end = head_stations.index(60.0)
jaw_start = head_stations.index(2.6)
jaw_end = head_stations.index(60.0)


def head_fullness(y, z):
    maxilla = exp(
        -((y - 37.5) / 16.0) ** 2
        -((z + 3.8) / 5.6) ** 2)

    cheek = exp(
        -((y - 64.0) / 17.0) ** 2
        -((z + 7.5) / 15.0) ** 2)

    chin = exp(
        -((y - 30.0) / 23.0) ** 2
        -((z + 13.0) / 7.0) ** 2)

    preoperculum = exp(
        -((y - 71.0 + 0.014 * (z + 3.0) ** 2) / 5.7) ** 2
        -((z + 2.0) / 24.0) ** 2)

    fullness = (
        0.22 * maxilla
        + 0.38 * cheek
        + 0.22 * chin
        + 0.12 * preoperculum
    )

    return fullness * (1.0 - ss(11.0, 29.0, z))


def head_surface_x(y, z):
    w, top, bottom, center = section(y)
    h = top if z >= 0.0 else bottom

    ratio = clamp(abs(z) / max(0.001, h))
    ca = sqrt(max(0.0, 1.0 - ratio * ratio))

    crown = ss(0.30, 0.86, z / max(top, 0.001))
    crown *= 1.0 - ss(55.0, 96.0, y)

    exponent = lerp(0.945, 1.0, crown)

    return w * ca ** exponent + ca * head_fullness(y, z)


def crown_normal(index, weight=1.0):
    x, y, z = (v * 1000.0 for v in verts[index])

    if y < 0.8 or y > 150.0 or z <= 0.0:
        return

    w, top, bottom, center = section(y)

    if w < 0.01 or top < 0.01:
        return

    h = clamp(z / top)

    influence = ss(0.46, 0.83, h)
    influence *= 1.0 - ss(100.0, 150.0, y)
    influence *= weight

    if influence <= 0.001:
        return

    delta = min(5.5, max(0.48, y * 0.30))

    ya = max(0.0, y - delta)
    yb = min(500.0, y + delta)

    wa, ta, ba, ca = section(ya)
    wb, tb, bb, cb = section(yb)

    dw = (wb - wa) / max(yb - ya, 0.001)
    dh = (tb - ta) / max(yb - ya, 0.001)

    nx = x / (w * w)
    nz = z / (top * top)

    ny = -(
        x * x * dw / (w * w * w)
        + z * z * dh / (top * top * top)
    )

    guide = mathutils.Vector((nx, ny, nz))

    if guide.length > 1.0e-10:
        guide.normalize()
        normal_guides[index] = (guide, influence)


def head_index(side, q):
    return q if side > 0 else (-q) % 32


equator_table = [
    (0.95, -0.12),
    (2.6, -0.28),
    (4.9, -0.46),
    (11.5, -0.74),
    (22.0, -1.02),
    (32.0, -1.31),
    (38.0, -1.49),
    (43.0, -1.12),
    (48.8, 1.16),
    (52.0, 1.63),
    (56.0, 1.55),
    (60.0, 1.20),
    (68.0, 0.38),
    (76.0, 0.0),
]


def cranial_z(y, q):
    w, top, bottom, center = section(y)
    equator = lookup(equator_table, y)[0]

    e_angle = math.asin(clamp(
        equator / (top if equator >= 0.0 else bottom),
        -1.0, 1.0))

    regular = -0.5 * pi + q * pi / 16.0

    low = -max(
        bottom * sin(3.0 * pi / 16.0),
        min(bottom * 0.874, 7.45))

    a5 = math.asin(clamp(low / bottom, -1.0, 0.0))

    if q <= 5:
        angle = lerp(-0.5 * pi, a5, q / 5.0)

    elif q < 8:
        angle = lerp(a5, e_angle, (q - 5.0) / 3.0)

    else:
        t = (q - 8.0) / 8.0
        angle = regular + e_angle * (1.0 - t) ** 2

    regular_weight = (
        1.0 - ss(0.95, 2.6, y)
        + ss(60.0, 76.0, y)
    )

    angle = lerp(angle, regular, clamp(regular_weight))

    return sin(angle) * (top if angle >= 0.0 else bottom)


jaw_skip_edges = set()
eye_skip_edges = set()

for side in (-1, 1):
    for q in range(5, 8):
        jaw_skip_edges.add(tuple(sorted((
            head_index(side, q),
            head_index(side, q + 1)))))

    for q in range(8, 14):
        eye_skip_edges.add(tuple(sorted((
            head_index(side, q),
            head_index(side, q + 1)))))


for j, y in enumerate(head_stations):
    row = [None] * 32

    for side in (1, -1):
        for q in range(17):
            k = head_index(side, q)

            if row[k] is not None:
                continue

            if jaw_start < j < jaw_end and 5 < q < 8:
                continue

            if eye_start < j < eye_end and 8 < q < 14:
                continue

            z = cranial_z(y, q)
            x = 0.0 if q in (0, 16) else side * head_surface_x(y, z)

            row[k] = body_vertex(
                x, y, z,
                coverage=0.0,
                rough=0.151 + 0.011 * abs(z) / max(1.0, section(y)[1]))

            crown_normal(row[k])

    if head_rows:
        old = head_rows[-1]

        for k in range(32):
            n = (k + 1) % 32
            key = tuple(sorted((k, n)))

            if jaw_start < j <= jaw_end and key in jaw_skip_edges:
                continue

            if eye_start < j <= eye_end and key in eye_skip_edges:
                continue

            quad = (old[k], old[n], row[n], row[k])

            if None not in quad:
                face(*quad)

        seam(old[0], row[0])
        seam(old[16], row[16])

    head_rows.append(row)


nose = body_vertex(
    0.0, 0.0, 0.0,
    coverage=0.0,
    colour=(0.082, 0.129, 0.139),
    rough=0.151)

cap(head_rows[0], nose)
seam(nose, head_rows[0][0])
seam(nose, head_rows[0][16])


# ---------------------------------------------------------------------------
# Closed mouth with a slim, overlapping maxilla.
# The contact fold loses depth below the posterior edge of the eye.
# There is no returning groove around the end of the upper jaw.
# ---------------------------------------------------------------------------

def mouth_level(y, side):
    return (
        -1.02
        - 1.58 * (1.0 - exp(-y / 7.8))
        - 0.0615 * y
        - 0.32 * ss(29.0, 47.0, y)
        + 0.042 * sin(0.179 * y + side * 0.29)
        + 0.028 * sin(0.324 * y - side * 0.42)
    )


def jaw_vertex(side, y, z, lift, shadow, plate, lip):
    x = max(0.01, head_surface_x(y, z) + lift)

    return body_vertex(
        side * x, y, z,
        coverage=0.0,
        rough=0.151 + 0.020 * shadow,
        metal=0.083 + 0.028 * plate,
        tissue=(shadow, plate, lip))


def build_jaw(side):
    def boundary(j, q):
        return head_rows[j][head_index(side, q)]

    previous = [boundary(jaw_start, q) for q in range(5, 9)]

    for j in range(jaw_start + 1, jaw_end):
        y = head_stations[j]
        m = mouth_level(y, side)

        zbot = verts[boundary(j, 5)][2] * 1000.0
        ztop = verts[boundary(j, 8)][2] * 1000.0

        m = clamp(m, zbot + 1.30, ztop - 1.00)

        onset = 0.48 + 0.52 * ss(3.0, 11.0, y)
        terminal = 1.0 - ss(41.8, 50.5, y)
        terminal_plate = 1.0 - ss(42.4, 51.6, y)

        strength = onset * terminal
        strength *= (
            0.955
            + 0.045 * sin(y * 0.164 + side * 0.42)
            + 0.021 * sin(y * 0.316 - side)
        )

        width = 0.82 + 0.18 * ss(6.0, 20.0, y)
        width *= 1.0 + 0.035 * sin(0.18 * y + side)
        width *= 0.64 + 0.36 * terminal_plate

        upper_room = ztop - m

        profile = [
            (-1.130,  0.026, 0.000, 0.00, 0.08),
            (-0.465,  0.146, 0.044, 0.00, 0.32),
            (-0.070, -0.405, 0.840, 0.01, 0.08),
            (-0.115,  0.181, 0.172, 0.14, 0.22),
            (0.285,   0.412, 0.018, 0.56, 0.24),
            (0.810,   0.360, 0.000, 0.81, 0.09),
        ]

        row = [boundary(j, 5)]

        for k, (dz, lift, shadow, plate, lip) in enumerate(profile):
            z = m + dz * width

            if k == 3:
                z += 0.16 * (1.0 - terminal)

            if k >= 4:
                z = min(z, m + 0.57 * upper_room)

            row.append(jaw_vertex(
                side, y, z,
                lift * strength,
                shadow * strength,
                plate * terminal_plate * ss(6.0, 24.0, y),
                lip * strength))

        lower_z = verts[row[-1]][2] * 1000.0

        for f, lift, plate in (
            (0.32, 0.268, 0.72),
            (0.66, 0.128, 0.31),
            (0.87, 0.030, 0.08),
        ):
            z = lerp(lower_z, ztop, f)

            row.append(jaw_vertex(
                side, y, z,
                lift * strength,
                0.0,
                plate * terminal_plate * ss(9.0, 28.0, y),
                0.0))

        row.append(boundary(j, 8))

        if len(previous) == len(row):
            bridge(previous, row, False)
        else:
            stitch_open(previous, row)

        previous = row

    final_row = [boundary(jaw_end, q) for q in range(5, 9)]

    stitch_open(
        previous, final_row,
        [0.0, 0.22, 0.31, 0.37, 0.42, 0.47,
         0.54, 0.65, 0.78, 0.91, 1.0],
        [0.0, 0.333333, 0.666667, 1.0])


for side in (-1, 1):
    build_jaw(side)


# ---------------------------------------------------------------------------
# Integrated low corneal domes and narrow recessed orbital skin
# ---------------------------------------------------------------------------

def build_integrated_eye(side):
    cy = 39.7
    cz = 8.72
    radius = 7.60

    def boundary_vertex(j, q):
        return head_rows[j][head_index(side, q)]

    boundary = []

    for j in range(eye_start, eye_end + 1):
        boundary.append(boundary_vertex(j, 8))

    for q in range(9, 15):
        boundary.append(boundary_vertex(eye_end, q))

    for j in range(eye_end - 1, eye_start - 1, -1):
        boundary.append(boundary_vertex(j, 14))

    for q in range(13, 8, -1):
        boundary.append(boundary_vertex(eye_start, q))

    assert None not in boundary
    assert len(boundary) == len(set(boundary))

    angles = []

    for idx in boundary:
        p = verts[idx]
        dy = p[1] * 1000.0 - cy
        dz = p[2] * 1000.0 - cz

        a = math.atan2(dz, dy)

        if angles:
            while a < angles[-1] - pi:
                a += tau

            if a <= angles[-1]:
                a = angles[-1] + 0.0001

        angles.append(a)

    count = 28
    offset = angles[0]
    ring_angles = [offset + tau * i / count for i in range(count)]

    profiles = [
        (9.15,  0.000, 0.00, 0.00, 0.157),
        (8.16, -0.055, 0.23, 0.00, 0.147),
        (7.77, -0.235, 0.92, 0.27, 0.116),
        (7.40, -0.150, 0.34, 1.00, 0.058),
        (5.37,  0.282, 0.00, 1.00, 0.046),
    ]

    previous = None

    for r, lift, fold, eye_weight, rough in profiles:
        row = []

        for a in ring_angles:
            uneven = 1.0 + (
                (0.009 * sin(3.0 * a + side * 0.71)
                 + 0.005 * sin(5.0 * a - side))
                * (1.0 - eye_weight)
            )

            dy = r * cos(a) * uneven
            dz = r * sin(a) * uneven

            y = cy + dy
            z = cz + dz

            orbital_lift = lift

            if r > 7.5:
                orbital_lift -= (
                    0.032 * fold * (0.5 + 0.5 * sin(a + 0.3))
                )

            x = head_surface_x(y, z) + orbital_lift

            col = natural_colour(y, z, side)

            col = blend(
                col, (0.036, 0.049, 0.042),
                0.57 * fold)

            col = blend(
                col, (0.018, 0.024, 0.020),
                0.84 * eye_weight)

            idx = body_vertex(
                side * x, y, z,
                coverage=0.0,
                colour=col,
                skin_weight=1.0 - eye_weight,
                rough=rough,
                metal=0.038 * (1.0 - eye_weight),
                eye_coords=(dy / radius, dz / radius, eye_weight),
                tissue=(0.0, 0.0, -fold))

            row.append(idx)

            if r > 8.5:
                crown_normal(idx, 0.54)

        if previous is None:
            pa = [(a - offset) / tau for a in angles] + [1.0]
            pb = [i / count for i in range(count + 1)]

            stitch_open(
                boundary + [boundary[0]],
                row + [row[0]],
                pa, pb)
        else:
            bridge(previous, row)

        previous = row

    apex = body_vertex(
        side * (head_surface_x(cy, cz) + 0.692),
        cy, cz,
        coverage=0.0,
        colour=(0.0005, 0.0009, 0.0012),
        skin_weight=0.0,
        rough=0.043,
        metal=0.0,
        eye_coords=(0.0, 0.0, 1.0))

    cap(previous, apex)


for side in (-1, 1):
    build_integrated_eye(side)


# ---------------------------------------------------------------------------
# Thin, curved opercular margin
# ---------------------------------------------------------------------------

gill_sides = 48


def gill_point(k, stage):
    a = -0.5 * pi + tau * k / gill_sides

    ca = cos(a)
    sa = sin(a)

    s = abs(sa)
    side = 1.0 if ca >= 0.0 else -1.0

    rounded_edge = (
        114.95
        - 20.20 * s * s
        - 11.00 * s ** 4
        + 2.30 * s ** 6
        - 0.41 * sa
    )

    expose = 1.0 - ss(0.52, 0.84, s)
    expose *= 0.984 + 0.016 * cos(2.1 * sa)

    transition = 1.0 - ss(0.816, 0.994, s)

    neutral = (82.0, 88.5, 95.0, 101.0, 107.0, 113.0, 117.6)

    positions = (
        lerp(76.0, rounded_edge - 3.5, 0.315),
        lerp(76.0, rounded_edge - 3.5, 0.675),
        rounded_edge - 2.45,
        rounded_edge - 0.28,
        rounded_edge + lerp(1.50, -0.12, expose),
        rounded_edge + lerp(3.35, -0.76, expose),
        rounded_edge + lerp(5.55, 1.38, expose),
    )

    y = lerp(neutral[stage], positions[stage], transition)

    w, top, bottom, center = section(y)

    z = sa * (top if sa >= 0.0 else bottom)
    x = w * signed_power(ca, 0.945)

    if abs(ca) < 1.0e-8:
        x = 0.0

    lift_profile = (0.28, 0.48, 0.72, 0.95, 0.49, -0.15, -0.025)
    lift = lift_profile[stage] * expose

    if stage < 2:
        lift += 0.14 * exp(
            -((y - 77.0) / 15.5) ** 2
            -((z + 5.0) / 14.0) ** 2)

    x += side * lift * abs(ca) ** 0.58
    z += 0.33 * lift * sa

    shadow = (
        0.0, 0.0, 0.0, 0.020,
        0.30, 0.64, 0.090
    )[stage] * expose * (1.0 - ss(0.46, 0.72, s))

    plate = (
        0.45, 0.78, 0.95, 0.96,
        0.51, 0.08, 0.0
    )[stage] * (1.0 - ss(0.76, 0.99, s))

    col = blend(
        natural_colour(y, z, side),
        (0.025, 0.040, 0.043),
        shadow)

    idx = body_vertex(
        x, y, z,
        coverage=0.0 if stage < 6 else 0.31,
        colour=col,
        skin_weight=1.0 - 0.81 * shadow,
        rough=0.155 + 0.068 * shadow,
        metal=0.126 * (1.0 - 0.86 * shadow),
        gill_shadow=shadow,
        plate=plate)

    crown_normal(idx, 1.0 - expose * 0.93)

    return idx


gill_rows = []
previous = head_rows[-1]

for stage in range(7):
    row = [gill_point(k, stage) for k in range(gill_sides)]

    if stage == 0:
        circular_join(previous, row)
        seam(previous[0], row[0])
        seam(previous[16], row[24])
    else:
        bridge(previous, row)
        seam(previous[0], row[0])
        seam(previous[24], row[24])

    gill_rows.append(row)
    previous = row

seam_ring(gill_rows[5])

for k in range(gill_sides):
    a = -0.5 * pi + tau * (k + 0.5) / gill_sides

    if abs(sin(a)) < 0.95:
        sharp(gill_rows[5][k],
              gill_rows[5][(k + 1) % gill_sides])


# ---------------------------------------------------------------------------
# Regular twenty-sided transverse bending rings
# ---------------------------------------------------------------------------

trunk = []
trunk_stations = []

for y, w, top, bottom, center in body_table:
    if y < 122.0:
        continue

    row = []

    for k in range(20):
        a = -0.5 * pi + k * pi / 10.0

        x = w * signed_power(cos(a), 0.945)
        z = sin(a) * (top if sin(a) >= 0.0 else bottom)

        if abs(cos(a)) < 1.0e-8:
            x = 0.0

        idx = body_vertex(x, y, z)
        row.append(idx)

        if y <= 150.0:
            crown_normal(idx)

    if trunk:
        bridge(trunk[-1], row)
        seam(trunk[-1][0], row[0])
        seam(trunk[-1][10], row[10])
    else:
        circular_join(gill_rows[-1], row)
        seam(gill_rows[-1][0], row[0])
        seam(gill_rows[-1][24], row[10])

    trunk.append(row)
    trunk_stations.append(float(y))

for row, y in zip(trunk, trunk_stations):
    if y in (122.0, 304.0, 500.0):
        seam_ring(row)


# ---------------------------------------------------------------------------
# Fleshy adipose fin
# ---------------------------------------------------------------------------

adipose_sections = [
    (402.0, 35.8, 40.5, 1.48),
    (409.0, 33.6, 43.1, 2.30),
    (416.0, 31.4, 46.0, 2.76),
    (423.0, 29.4, 48.4, 2.82),
    (430.0, 28.4, 49.2, 2.47),
    (435.6, 28.6, 48.3, 2.02),
    (440.4, 32.7, 46.4, 1.53),
    (444.0, 36.2, 44.2, 1.02),
    (447.2, 39.0, 42.0, 0.53),
]

adipose_rows = []

for y, low, high, width in adipose_sections:
    row = []

    for k in range(8):
        a = k * pi / 4.0

        z = (high + low) * 0.5 + (high - low) * 0.5 * sin(a)
        x = width * cos(a) + 0.24 * sin((y - 402.0) * 0.098)

        col = blend(
            (0.055, 0.093, 0.098),
            (0.020, 0.038, 0.047),
            0.5 + 0.5 * sin(a))

        row.append(vertex(
            (x, y, z), col, 0.171, 0.012))

    if adipose_rows:
        bridge(adipose_rows[-1], row)

        seam(adipose_rows[-1][2], row[2])
        seam(adipose_rows[-1][6], row[6])

    adipose_rows.append(row)

adipose_front = vertex(
    (0.0, 399.8, 38.3),
    (0.034, 0.060, 0.066), 0.174)

adipose_back = vertex(
    (0.0, 448.9, 40.3),
    (0.041, 0.068, 0.070), 0.175)

cap(adipose_rows[0], adipose_front)
cap(adipose_rows[-1], adipose_back)

for k in (2, 6):
    seam(adipose_front, adipose_rows[0][k])
    seam(adipose_back, adipose_rows[-1][k])


# ---------------------------------------------------------------------------
# Fin shells with genuine thickness and common transverse bending cuts
# ---------------------------------------------------------------------------

cut_planes = [76.0, 86.0, 98.0, 110.0]
cut_planes += [float(122 + 14 * i) for i in range(35)]


def interpolate_point(a, b, f):
    return tuple(lerp(x, y, f) for x, y in zip(a, b))


def clip_fin(poly, plane, low):
    if not poly:
        return []

    def inside(v):
        if low:
            return v[0] <= plane + 1.0e-8
        return v[0] >= plane - 1.0e-8

    result = []
    a = poly[-1]
    previous_inside = inside(a)

    for b in poly:
        current_inside = inside(b)

        if previous_inside != current_inside:
            d = b[0] - a[0]

            if abs(d) > 1.0e-10:
                f = clamp((plane - a[0]) / d)
                p = list(interpolate_point(a, b, f))
                p[0] = plane
                result.append(tuple(p))

        if current_inside:
            result.append(b)

        a = b
        previous_inside = current_inside

    clean = []

    for p in result:
        if not clean or (
            abs(p[0] - clean[-1][0])
            + abs(p[1] - clean[-1][1]) > 1.0e-7
        ):
            clean.append(p)

    if len(clean) > 1 and (
        abs(clean[0][0] - clean[-1][0])
        + abs(clean[0][1] - clean[-1][1]) < 1.0e-7
    ):
        clean.pop()

    return clean


def signed_area(a, b, c):
    return (
        (b[0] - a[0]) * (c[1] - a[1])
        - (b[1] - a[1]) * (c[0] - a[0])
    )


def triangulate_fin(poly):
    if len(poly) < 3:
        return []

    area = sum(
        a[0] * b[1] - b[0] * a[1]
        for a, b in zip(poly, poly[1:] + poly[:1]))

    if abs(area) < 1.0e-10:
        return []

    work = list(poly if area > 0.0 else reversed(poly))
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

            if cross <= 1.0e-10:
                continue

            valid = True

            for j, p in enumerate(work):
                if j in ((i - 1) % n, i, (i + 1) % n):
                    continue

                if (
                    signed_area(a, b, p) >= -1.0e-9
                    and signed_area(b, c, p) >= -1.0e-9
                    and signed_area(c, a, p) >= -1.0e-9
                ):
                    valid = False
                    break

            if not valid:
                continue

            length = sum(
                (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2
                for p, q in ((a, b), (b, c), (c, a)))

            score = cross / (length + 0.000001)

            if score > quality:
                best = i
                quality = score

        if best is None:
            best = max(
                range(n),
                key=lambda i: signed_area(
                    work[i - 1], work[i], work[(i + 1) % n]))

        result.append((
            work[best - 1], work[best], work[(best + 1) % n]))

        work.pop(best)

    result.append(tuple(work))

    return result


def build_fin(kind, roots, tips, side=1, extra_base=False):
    count = len(roots)

    assert len(tips) == count

    caudal = kind == 'caudal'
    paired = kind in ('pectoral', 'pelvic')

    if kind == 'pectoral':
        slope = 0.54
    elif kind == 'pelvic':
        slope = 2.60
    else:
        slope = 0.0

    normal_length = sqrt(1.0 + slope * slope)

    cache = {}
    edge_map = {}

    phase = random.uniform(0.0, tau)

    ray_counts = {
        'caudal': 19.5,
        'dorsal': 11.2,
        'anal': 13.3,
        'pectoral': 12.6,
        'pelvic': 8.2,
    }

    ray_count = ray_counts[kind]

    if caudal:
        nick_indices = {4, 9, 15}
    elif kind == 'anal':
        nick_indices = {
            max(2, int((count - 1) * 0.32)),
            min(count - 2, int((count - 1) * 0.77)),
        }
    else:
        nick_indices = {
            max(1, int((count - 1) * 0.29)),
            min(count - 2, int((count - 1) * 0.72)),
        }

    def projected(p, u, t):
        x, y, z = p

        if paired:
            v = -z - slope * abs(x)
        elif kind == 'anal':
            v = -z
        else:
            v = z

        return (y, v, float(u), float(t), abs(x))

    root_p = [
        projected(p, i / (count - 1), 0.0)
        for i, p in enumerate(roots)
    ]

    tip_p = [
        projected(p, i / (count - 1), 1.0)
        for i, p in enumerate(tips)
    ]

    def point(p):
        y, v, u, t, lateral = p

        key = (
            round(y, 6), round(v, 6),
            round(u, 7), round(t, 7))

        if key in cache:
            return cache[key]

        f = clamp(u)
        t = clamp(t)

        camber = sin(pi * t)
        span = sin(pi * f)
        rim = abs(2.0 * f - 1.0)

        wave = sin(5.43 * f + phase + 1.17 * t)

        x = lateral
        z = v
        nx = 1.0
        nz = 0.0

        base_flesh = 0.0

        if caudal:
            x = (
                1.06 * camber * sin(4.26 * f + 0.47)
                + 0.55 * t * t * wave
            )

            root_shape = sqrt(max(0.0, 1.0 - rim ** 1.78))

            half = (
                0.125
                + 0.105 * (1.0 - t)
                + (0.54 + 5.82 * root_shape)
                * (1.0 - t) ** 2.48
            )

            root_col = blend(
                (0.238, 0.303, 0.297),
                (0.046, 0.092, 0.108),
                ss(0.09, 0.94, f))

            membrane = blend(
                (0.135, 0.188, 0.187),
                (0.043, 0.078, 0.085),
                rim ** 1.38)

            outer = blend(
                (0.093, 0.139, 0.142),
                (0.037, 0.064, 0.071),
                rim ** 1.55)

            colour = blend(
                root_col, membrane,
                ss(0.0, 0.60, t))

            colour = blend(
                colour, outer,
                0.66 * ss(0.38, 1.0, t))

            ray_mask = 0.44 + 0.56 * ss(0.0, 0.37, t)

        elif kind == 'dorsal':
            x = (
                1.31 * camber * (0.51 + span)
                + 0.62 * t * t * wave
            )

            half = (
                0.122
                + 0.126 * (1.0 - t)
                + 2.39 * (1.0 - t) ** 2.54
            )

            half *= 1.0 - 0.25 * rim ** 5

            root_col = (0.027, 0.061, 0.076)

            outer = blend(
                (0.112, 0.160, 0.165),
                (0.046, 0.081, 0.092),
                0.69 * rim)

            colour = blend(root_col, outer, 0.09 + 0.79 * t)
            colour = tint(colour, 1.0 + 0.083 * camber)

            ray_mask = 0.83 + 0.17 * t

        elif kind == 'anal':
            z = -v

            # A continuously tapered, gently swept membrane.
            # The longest anterior rays carry the lower leading corner.
            x = (
                -0.77 * sin(pi * t) * (0.74 + 0.45 * span)
                + 0.30 * t * t * wave
                - 0.16 * t * sin(2.8 * f + 0.4)
            )

            half = (
                0.105
                + 0.105 * (1.0 - t)
                + 1.83 * (1.0 - t) ** 2.38
            )

            half *= 1.0 - 0.19 * rim ** 5

            # Identical pigment and ray coverage through every cut.
            # The distal variation is evaluated continuously in the shader.
            colour = (
                0.125 + 0.017 * (1.0 - f),
                0.171 + 0.018 * (1.0 - f),
                0.170 + 0.014 * (1.0 - f),
            )

            ray_mask = 1.0

        elif kind == 'pectoral':
            curve = (
                2.13 * camber * (0.58 + span)
                + 0.48 * t * t * wave
                + 0.79 * exp(-((t - 0.145) / 0.13) ** 2) * span
            )

            x = lateral + curve / normal_length
            z = -v - slope * x

            x *= side

            nx = side / normal_length
            nz = -slope / normal_length

            half = (
                0.116
                + 0.105 * (1.0 - t)
                + 2.42 * (1.0 - t) ** 2.70
                + 0.52 * exp(-((t - 0.11) / 0.145) ** 2)
                * (0.47 + 0.53 * span)
            )

            half *= 1.0 - 0.23 * rim ** 5

            root_col = (0.243, 0.302, 0.280)

            outer = blend(
                (0.165, 0.208, 0.195),
                (0.073, 0.115, 0.111),
                0.71 * (1.0 - f))

            colour = blend(root_col, outer, 0.075 + 0.865 * t)

            base_flesh = (
                (1.0 - ss(0.035, 0.34, t))
                * (0.74 + 0.26 * span)
            )

            colour = blend(
                colour,
                natural_colour(y, z, side),
                0.59 * base_flesh)

            ray_mask = 0.38 + 0.62 * ss(0.025, 0.32, t)

        else:
            curve = (
                1.49 * camber
                + 0.34 * t * t * wave
            )

            x = lateral + curve / normal_length
            z = -v - slope * x

            x *= side

            nx = side / normal_length
            nz = -slope / normal_length

            half = (
                0.115
                + 0.103 * (1.0 - t)
                + 1.94 * (1.0 - t) ** 2.49
            )

            half *= 1.0 - 0.23 * rim ** 5

            root_col = blend(
                (0.225, 0.278, 0.262),
                (0.182, 0.232, 0.220),
                0.36 * rim)

            outer = blend(
                (0.142, 0.191, 0.180),
                (0.091, 0.130, 0.122),
                0.56 * rim)

            colour = blend(root_col, outer, 0.11 + 0.79 * t)
            colour = tint(colour, 1.0 + 0.037 * camber)

            ray_mask = 0.86 + 0.14 * t

        colour = tint(
            colour,
            0.983 + 0.034 * sin(6.6 * f + phase))

        ray_u = ray_count * f

        ray_u += (
            0.077 * sin(5.3 * f + phase)
            + 0.049 * sin(11.4 * f - phase * 0.63)
        ) * sin(pi * f)

        ray_coords = (ray_u, t, ray_mask)

        edge_mask = ss(0.85, 1.0, t)

        rough = 0.181 + 0.017 * t

        region = (0.0, 0.0, edge_mask)
        tissue = (0.0, 0.0, base_flesh)

        if kind == 'anal':
            tissue = (0.0, 0.0, -2.0)
            rough = 0.187

        a = vertex(
            (x + nx * half, y, z + nz * half),
            colour, rough, 0.009,
            ray=ray_coords,
            region=region,
            tissue=tissue)

        b = vertex(
            (x - nx * half, y, z - nz * half),
            tint(colour, 0.994), rough, 0.009,
            ray=ray_coords,
            region=region,
            tissue=tissue)

        cache[key] = (a, b)
        return a, b

    def record_edge(a, b):
        key = tuple(sorted((a[0], b[0])))

        if key in edge_map:
            edge_map[key][0] += 1
        else:
            edge_map[key] = [1, a, b]

    def emit_polygon(poly):
        minimum_y = min(p[0] for p in poly)
        maximum_y = max(p[0] for p in poly)

        remaining = poly
        pieces = []

        for plane in cut_planes:
            if plane <= minimum_y + 1.0e-7:
                continue

            if plane >= maximum_y - 1.0e-7:
                continue

            lower = clip_fin(remaining, plane, True)

            if len(lower) >= 3:
                pieces.append(lower)

            remaining = clip_fin(remaining, plane, False)

        if len(remaining) >= 3:
            pieces.append(remaining)

        for piece in pieces:
            for tri in triangulate_fin(piece):
                p, q, r = [point(v) for v in tri]

                if len({p[0], q[0], r[0]}) != 3:
                    continue

                face(p[0], q[0], r[0])
                face(r[1], q[1], p[1])

                record_edge(p, q)
                record_edge(q, r)
                record_edge(r, p)

    for i in range(count - 1):
        a = root_p[i]
        b = root_p[i + 1]
        c = tip_p[i + 1]
        d = tip_p[i]

        if extra_base:
            base_t = 0.145 if kind != 'anal' else 0.245

            a2 = interpolate_point(a, d, base_t)
            b2 = interpolate_point(b, c, base_t)

            emit_polygon([a, b, b2, a2])

            a = a2
            b = b2

        poly = [a, b, c]

        if i in nick_indices:
            f = random.uniform(0.38, 0.61)

            outer_mid = interpolate_point(d, c, f)
            inner_mid = interpolate_point(a, b, f)

            distance = math.hypot(
                outer_mid[0] - inner_mid[0],
                outer_mid[1] - inner_mid[1])

            nick_depth = random.uniform(0.63, 1.12)

            if caudal:
                nick_depth *= 1.17
            elif kind == 'anal':
                nick_depth *= 0.67

            depth = min(0.039, nick_depth / max(distance, 1.0))

            dip = interpolate_point(outer_mid, inner_mid, depth)

            for plane in cut_planes:
                if dip[0] < plane < min(c[0], d[0]):
                    delta = outer_mid[0] - inner_mid[0]

                    if abs(delta) > 0.00001:
                        depth = clamp(
                            (outer_mid[0] - plane - 0.035) / delta,
                            0.0001, depth)

                        dip = interpolate_point(
                            outer_mid, inner_mid, depth)

            poly.append(dip)

        poly.append(d)

        emit_polygon(poly)

    root_pairs = [point(p) for p in root_p]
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
# Shallow forked caudal fin, joined to the peduncle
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
    root_z = 27.2 * signed_power(s, 1.025)

    caudal_roots.append((0.0, 514.0, root_z))
    caudal_tips.append((0.0, y, z))

caudal_base = build_fin(
    'caudal', caudal_roots, caudal_tips)


def join_transition(old, new):
    positions = []

    for ids in (old, new):
        z0 = verts[ids[0]][2]
        z1 = verts[ids[-1]][2]

        positions.append([
            (verts[index][2] - z0) / (z1 - z0)
            for index in ids
        ])

    stitch_open(old, new, positions[0], positions[1])


last_ring = trunk[-1]

positive_side = [last_ring[k] for k in range(11)]
negative_side = [last_ring[(-k) % 20] for k in range(11)]

join_transition(positive_side, [p[0] for p in caudal_base])
join_transition(negative_side, [p[1] for p in caudal_base])

face(last_ring[0], caudal_base[0][0], caudal_base[0][1])
face(last_ring[10], caudal_base[-1][1], caudal_base[-1][0])

seam(last_ring[0], caudal_base[0][1])
seam(last_ring[10], caudal_base[-1][1])

for index in last_ring:
    h = verts[index][2] / 0.0208
    rays[index] = (9.75 * (h + 1.0), 0.0, 0.0)


# ---------------------------------------------------------------------------
# Original dorsal and paired fin placement
# Anal fin with a long anterior lobe and shallow concave distal margin
# ---------------------------------------------------------------------------

dorsal_outline = [
    (266.7, 99.4),
    (274.8, 111.6),
    (282.7, 115.0),
    (290.5, 111.7),
    (298.3, 105.8),
    (306.7, 98.3),
    (315.0, 91.0),
    (323.6, 84.5),
    (332.4, 79.2),
    (341.1, 74.8),
    (350.3, 71.6),
    (359.1, 69.2),
]

anal_outline = [
    (411.9, -65.0),
    (418.6, -73.5),
    (424.2, -76.4),
    (428.5, -75.6),
    (433.9, -70.2),
    (439.8, -64.0),
    (445.8, -58.0),
    (452.1, -52.4),
    (458.4, -47.7),
    (465.0, -43.3),
    (471.6, -39.9),
    (478.1, -37.0),
    (484.5, -34.8),
    (490.9, -33.1),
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
    (33.4, 151.9, -50.8),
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


def checkpoint():
    return (
        len(verts), len(faces),
        set(hard_edges), set(seam_edges),
        random.getstate())


def restore(state):
    nv, nf, old_hard, old_seams, seed = state

    for array in (
        verts, pigments, surfaces, skins, rays,
        eyes, meridians, anatomy, tissues
    ):
        del array[nv:]

    del faces[nf:]

    hard_edges.clear()
    hard_edges.update(old_hard)

    seam_edges.clear()
    seam_edges.update(old_seams)

    random.setstate(seed)


def other_fins(reduction):
    dorsal = list(dorsal_outline)
    anal = list(anal_outline)
    pec = list(pectoral_outline)
    pelvic = list(pelvic_outline)

    if reduction >= 1:
        pec.pop(6)
        anal.pop(9)

    if reduction >= 2:
        pec.pop(3)
        pelvic.pop(5)
        dorsal.pop(7)

    if reduction >= 3:
        anal.pop(6)
        pec.pop(5)
        dorsal.pop(4)

    if reduction >= 4:
        pelvic.pop(3)
        anal.pop(8)
        pec.pop(2)

    if reduction >= 5:
        dorsal.pop(5)
        anal.pop(5)
        pelvic.pop(2)

    if reduction >= 6:
        pec.pop(3)
        dorsal.pop(3)
        anal.pop(6)

    if reduction >= 7:
        anal = [anal_outline[i] for i in (0, 1, 2, 3, 5, 8, 11, 13)]
        dorsal = [dorsal_outline[i] for i in (0, 1, 2, 3, 5, 8, 11)]
        pec = [pectoral_outline[i] for i in (0, 2, 4, 7, 9, 10)]
        pelvic = [pelvic_outline[i] for i in (0, 2, 4, 7)]

    roots = []
    tips = []

    for i, (y, z) in enumerate(dorsal):
        f = i / (len(dorsal) - 1)
        ry = 248.0 + 81.9 * f

        roots.append((0.0, ry, section(ry)[1] - 3.8))
        tips.append((0.0, y, z))

    build_fin('dorsal', roots, tips)

    roots = []
    tips = []

    for i, (y, z) in enumerate(anal):
        f = i / (len(anal) - 1)
        ry = 391.25 + 68.95 * f

        roots.append((0.0, ry, -section(ry)[2] + 3.45))
        tips.append((0.0, y, z))

    build_fin(
        'anal', roots, tips,
        extra_base=(reduction < 5))

    for side in (-1, 1):
        roots = []
        tips = []

        for i, (x, y, z) in enumerate(pec):
            f = i / (len(pec) - 1)

            ry = 117.8 + 17.6 * f
            rz = -16.9 - 17.6 * f

            rx = profile_x(ry, rz, 20) - 2.72

            roots.append((side * rx, ry, rz))

            tips.append((
                side * x,
                y,
                z + 0.31 * side * sin(pi * f)))

        build_fin(
            'pectoral', roots, tips,
            side=side, extra_base=(reduction < 7))

        roots = []
        tips = []

        for i, (x, y, z) in enumerate(pelvic):
            f = i / (len(pelvic) - 1)

            ry = 280.0 + 14.0 * f
            rx = 14.3 - 9.2 * f
            rz = -55.4 - 3.7 * f

            roots.append((side * rx, ry, rz))

            tips.append((
                side * x,
                y,
                z + 0.22 * side * sin(pi * f)))

        build_fin('pelvic', roots, tips, side=side)


saved = checkpoint()

for reduction in range(8):
    if reduction:
        restore(saved)

    other_fins(reduction)

    if triangle_count() <= 6000:
        break

assert triangle_count() <= 6000, "Triangle budget exceeded"


# ---------------------------------------------------------------------------
# Mesh assembly and consistent outward orientation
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

        for edge in current.edges:
            for adjacent in edge.link_faces:
                if adjacent in remaining_faces:
                    remaining_faces.remove(adjacent)
                    component.append(adjacent)
                    pending.append(adjacent)

    origin = component[0].verts[0].co.copy()
    volume6 = 0.0

    for polygon in component:
        points = [v.co - origin for v in polygon.verts]

        for i in range(1, len(points) - 1):
            volume6 += points[0].dot(
                points[i].cross(points[i + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

for polygon in bm.faces:
    polygon.smooth = True

for edge in bm.edges:
    key = tuple(sorted((
        edge.verts[0].index,
        edge.verts[1].index)))

    edge.smooth = key not in hard_edges
    edge.seam = key in seam_edges

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.vertices) == len(verts)
assert len(mesh.loop_triangles) <= 6000

# Smooth, common crown normals prevent angular reflected streaks at the
# transitions between the cranial, opercular and twenty-sided body rings.

if normal_guides:
    split_normals = []

    for loop in mesh.loops:
        idx = loop.vertex_index

        if idx in normal_guides:
            guide, weight = normal_guides[idx]
            native = mesh.vertices[idx].normal.copy()

            if native.length < 1.0e-8:
                native = guide.copy()
            else:
                native.normalize()

            if native.dot(guide) > 0.0:
                n = native.lerp(guide, weight)
                n.normalize()
                split_normals.append(tuple(n))
            else:
                split_normals.append((0.0, 0.0, 0.0))
        else:
            split_normals.append((0.0, 0.0, 0.0))

    mesh.normals_split_custom_set(split_normals)
    mesh.update()

fish = bpy.data.objects.new("Sockeye", mesh)
bpy.context.scene.collection.objects.link(fish)

fish.location = (0.0, 0.0, 0.0)
fish.rotation_euler = (0.0, 0.0, 0.0)
fish.scale = (1.0, 1.0, 1.0)


# ---------------------------------------------------------------------------
# Point attributes and face detail allocation
# ---------------------------------------------------------------------------

mesh.color_attributes.new(
    name="Pigment", type='FLOAT_COLOR', domain='POINT')

for name in (
    "Surface", "Skin", "FinRays",
    "Cornea", "Anatomy", "Tissue"
):
    mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT')

mesh.attributes.new(
    name="Meridian", type='FLOAT', domain='POINT')

mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE')

pigment_attr = mesh.color_attributes["Pigment"]

vector_attributes = [
    (mesh.attributes["Surface"], surfaces),
    (mesh.attributes["Skin"], skins),
    (mesh.attributes["FinRays"], rays),
    (mesh.attributes["Cornea"], eyes),
    (mesh.attributes["Anatomy"], anatomy),
    (mesh.attributes["Tissue"], tissues),
]

arc_attr = mesh.attributes["Meridian"]
detail_attr = mesh.attributes["detail"]

for i in range(len(verts)):
    pigment_attr.data[i].color = pigments[i]
    arc_attr.data[i].value = meridians[i]

    for attr, values in vector_attributes:
        attr.data[i].vector = values[i]

for polygon in mesh.polygons:
    y = sum(mesh.vertices[i].co.y for i in polygon.vertices)
    y /= len(polygon.vertices)

    detail_attr.data[polygon.index].value = (
        1.0 if y <= 0.12201 else 0.0)


# ---------------------------------------------------------------------------
# Single bake-compatible Principled material
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("Sockeye_Ocean_Silver")

if material.node_tree is None:
    material.use_nodes = True

material.diffuse_color = (0.426, 0.532, 0.552, 1.0)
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
        x = -6800 + (node_number // 26) * 228
        y = 3000 - (node_number % 26) * 205

    n.location = (x, y)
    node_number += 1

    return n


def plug(value, socket):
    if isinstance(value, (float, int)):
        if socket.type == 'RGBA':
            socket.default_value = (
                float(value), float(value), float(value), 1.0)

        elif socket.type == 'VECTOR':
            socket.default_value = (
                float(value), float(value), float(value))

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


def div(a, b, name=None):
    return mathop('DIVIDE', a, b, name)


def power(a, b, name=None):
    return mathop('POWER', a, b, name)


def absolute(a, name=None):
    return mathop('ABSOLUTE', a, None, name)


def cosine(a, name=None):
    return mathop('COSINE', a, None, name)


def sine(a, name=None):
    return mathop('SINE', a, None, name)


def floor_value(a, name=None):
    return mathop('FLOOR', a, None, name)


def fraction(a, name=None):
    return mathop('FRACT', a, None, name)


def minimum(a, b, name=None):
    return mathop('MINIMUM', a, b, name)


def maximum(a, b, name=None):
    return mathop('MAXIMUM', a, b, name)


def square(a):
    return mul(a, a)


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


def band(value, lo, start, end, hi, name):
    return mul(
        ramp(value, lo, start, name + " entrance"),
        sub(1.0, ramp(value, end, hi, name + " falloff")),
        name)


def soft_line(distance, core, width, name):
    return sub(
        1.0,
        ramp(absolute(distance), core, width, name))


pigment = attribute("Pigment", -7650, 2600)
surface = attribute("Surface", -7650, 2310)
skin = attribute("Skin", -7650, 2020)
fin = attribute("FinRays", -7650, 1730)
eye = attribute("Cornea", -7650, 1440)
arc = attribute("Meridian", -7650, 1150)
regions = attribute("Anatomy", -7650, 860)
tissue_attr = attribute("Tissue", -7650, 570)

coords = node(
    "ShaderNodeTexCoord",
    "Object space anatomical coordinates", -7650, 240)

rough_base, metallic_base, scale_mask = separate(
    surface.outputs["Vector"], "Surface parameters")

height, skin_mask, trunk_mask = separate(
    skin.outputs["Vector"], "Skin coverage and height")

ray_u, ray_t, ray_mask = separate(
    fin.outputs["Vector"], "Continuous fin ray coordinates")

eye_u, eye_v, eye_mask = separate(
    eye.outputs["Vector"], "Integrated corneal coordinates")

gill_shadow, gill_plate, fin_edge = separate(
    regions.outputs["Vector"], "Operculum and fin margin")

jaw_shadow, jaw_plate, tissue_edge = separate(
    tissue_attr.outputs["Vector"], "Folded anatomical tissue")

position = vscale(
    coords.outputs["Object"], 1000.0,
    "Local coordinates in millimetres")

px, py, pz = separate(position, "Longitudinal anatomical position")

side_field = mathop(
    'SIGN', px, None, "Independent body sides")

anal_mask = mul(
    ray_mask,
    ramp(
        sub(0.0, tissue_edge), 1.12, 1.92,
        "Anal fin identity"),
    "Anal membrane coverage")

orbital_fold = mul(
    maximum(sub(0.0, tissue_edge), 0.0),
    sub(1.0, ray_mask),
    "Recessed orbital skin")

lip_tissue = mul(
    maximum(tissue_edge, 0.0),
    skin_mask, "Fleshy labial tissue")

fin_flesh = mul(
    maximum(tissue_edge, 0.0),
    sub(1.0, skin_mask),
    "Fleshy paired fin insertion")


# ---------------------------------------------------------------------------
# Spatially coherent pigment and water-film variation
# ---------------------------------------------------------------------------

broad = noise(
    position, 0.0183, 3.5, 0.56,
    "Broad natural pigments")

film = noise(
    position, 0.071, 3.5, 0.59,
    "Uneven water film")

fine = noise(
    position, 0.294, 2.25, 0.55,
    "Fine wet skin variation")

warp = noise(
    position, 0.036, 3.1, 0.57,
    "Irregular skin growth")

elongated = combine(
    mul(px, 0.93),
    mul(py, 0.42),
    mul(pz, 1.24),
    "Lengthwise silver structure")

nacre = noise(
    elongated, 0.059, 3.5, 0.59,
    "Silver tissue variation")

pigment_cloud = noise(
    position, 0.116, 3.3, 0.58,
    "Small pigment clouds")

dust = noise(
    position, 0.356, 2.2, 0.54,
    "Very fine dorsal pigmentation")

streak_coordinate = combine(
    add(px, mul(sub(warp, 0.5), 4.1)),
    mul(py, 0.141),
    add(mul(pz, 1.28), mul(sub(broad, 0.5), 8.3)),
    "Long silver reflection paths")

streak_field = noise(
    streak_coordinate, 0.086, 3.1, 0.56,
    "Broken lengthwise silver reflections")

violet_coordinate = combine(
    add(mul(px, 1.04), 12.8),
    mul(py, 0.47),
    add(mul(pz, 0.90), mul(sub(broad, 0.5), 10.8)),
    "Broad iridescent regions")

violet_field = noise(
    violet_coordinate, 0.031, 2.6, 0.56,
    "Soft pink violet interference")

green_coordinate = combine(
    sub(mul(px, 0.87), 22.6),
    add(mul(py, 0.49), 11.1),
    sub(mul(pz, 0.81), mul(sub(warp, 0.5), 9.3)),
    "Green nacre coordinates")

green_field = noise(
    green_coordinate, 0.035, 2.8, 0.55,
    "Soft green iridescence")

boundary_coordinate = combine(
    add(px, mul(sub(nacre, 0.5), 4.8)),
    mul(py, 0.74),
    add(mul(pz, 1.13), mul(sub(warp, 0.5), 7.2)),
    "Organic shoulder boundary")

boundary_field = noise(
    boundary_coordinate, 0.048, 4.0, 0.60,
    "Mottled blue green transition")

h = add(
    height,
    mul(sub(broad, 0.5), 0.157),
    "Broad dorsal pigment drift")

h = add(
    h,
    mul(sub(boundary_field, 0.5), 0.226),
    "Broken shoulder boundary")

h = add(
    h,
    mul(sub(nacre, 0.5), 0.105),
    "Uneven silver transition")


# ---------------------------------------------------------------------------
# Ocean-phase silver body and dark steel-blue back
# ---------------------------------------------------------------------------

silver = mix(
    (0.560, 0.570, 0.550),
    (0.600, 0.610, 0.590),
    ramp(h, -1.0, -0.47, "Silver white abdomen"),
    "Cold silver belly")

silver = mix(
    silver, (0.500, 0.545, 0.555),
    ramp(h, -0.49, 0.12, "Polished flank"),
    "Ocean bright silver")

silver = mix(
    silver, (0.330, 0.430, 0.455),
    ramp(h, 0.105, 0.485, "Soft silver shoulder"),
    "Steel shoulder")

silver = mix(
    silver, (0.060, 0.128, 0.140),
    ramp(h, 0.306, 0.622, "Underwater green border"),
    "Marine green transition")

silver = mix(
    silver, (0.016, 0.056, 0.107),
    ramp(h, 0.456, 0.747, "Steel blue shoulder"),
    "Cold blue upper body")

silver = mix(
    silver, (0.008, 0.028, 0.058),
    ramp(h, 0.635, 0.885, "Upper dorsal blue"),
    "Deep ocean blue")

silver = mix(
    silver, (0.0047, 0.015, 0.033),
    ramp(h, 0.818, 0.999, "Dorsal crown"),
    "Dark steel crown")

body_weight = mul(
    skin_mask, trunk_mask, "Body pigment coverage")

body_weight = mul(
    body_weight,
    sub(1.0, ramp(py, 458.0, 510.0, "Tail pigment fade")),
    "Peduncle transition")

colour = mix(
    pigment.outputs["Color"], silver,
    mul(body_weight, 0.912),
    "Continuous marine pigmentation")

flank = mul(
    mul(skin_mask, trunk_mask),
    band(h, -0.88, -0.58, 0.26, 0.66,
         "Silver flank height"),
    "Reflective flanks")

shoulder = mul(
    band(h, 0.10, 0.34, 0.62, 0.87,
         "Shoulder iridescence"),
    body_weight,
    "Green blue shoulder coverage")

green_flash = mul(
    ramp(boundary_field, 0.32, 0.72,
         "Mottled shoulder iridescence"),
    shoulder,
    "Marine green flash")

colour = mix(
    colour, (0.033, 0.184, 0.165),
    mul(green_flash, 0.264),
    "Muted green shoulder sheen")

blue_flash = mul(
    ramp(nacre, 0.31, 0.70,
         "Cold blue interference"),
    shoulder,
    "Scattered blue shoulder reflections")

colour = mix(
    colour, (0.037, 0.107, 0.195),
    mul(blue_flash, 0.215),
    "Steel blue interference")

nacre_colour = mix(
    (0.220, 0.310, 0.345),
    (0.560, 0.575, 0.520),
    ramp(nacre, 0.255, 0.748, "Silver temperature"),
    "Pearl silver tissue")

colour = mix(
    colour, nacre_colour, mul(flank, 0.60),
    "Natural silver variation")

pigment_variation = add(
    1.0,
    mul(sub(broad, 0.5), 0.334),
    "Organic pigment variation")

pigment_variation = add(
    pigment_variation,
    mul(sub(nacre, 0.5), mul(flank, 0.55)),
    "Uneven flank luminosity")

pigment_variation = add(
    pigment_variation,
    mul(sub(pigment_cloud, 0.5),
        mul(skin_mask, 0.185)),
    "Fine pigment variation")

colour = colour_scale(
    colour, pigment_variation,
    "Broken natural pigmentation")

streak_mask = mul(
    flank,
    band(h, -0.76, -0.46, 0.23, 0.49,
         "Lengthwise reflection falloff"),
    "Silver streak coverage")

streak_modulation = mul(
    sub(streak_field, 0.5),
    mul(streak_mask, 0.80),
    "Long directional glints")

colour = colour_scale(
    colour, add(1.0, streak_modulation),
    "Soft irregular silver streaks")

pink_mask = mul(
    mul(
        flank,
        band(h, -0.65, -0.32, 0.15, 0.45,
             "Pink violet flank region")),
    ramp(violet_field, 0.354, 0.701,
         "Broad pearlescent warmth"),
    "Pink violet interference coverage")

colour = mix(
    colour, (0.701, 0.524, 0.674),
    mul(pink_mask, 0.222),
    "Faint pink violet nacre")

green_silver = mul(
    mul(
        flank,
        band(h, -0.64, -0.31, 0.23, 0.51,
             "Green silver region")),
    ramp(green_field, 0.366, 0.703,
         "Soft green pigment patches"),
    "Green silver interference coverage")

colour = mix(
    colour, (0.370, 0.653, 0.555),
    mul(green_silver, 0.174),
    "Faint green nacre")

dorsal_mask = mul(
    ramp(h, 0.31, 0.71, "Dorsal pigment region"),
    skin_mask, "Dorsal skin")

dust_density = add(
    dust,
    mul(sub(pigment_cloud, 0.5), 0.153),
    "Clustered fine melanophores")

dust_mask = mul(
    ramp(dust_density, 0.619, 0.752,
         "Sparse natural dorsal dusting"),
    dorsal_mask,
    "Fine dorsal melanophores")

dust_mask = mul(
    dust_mask,
    add(0.276, mul(broad, 0.46)),
    "Variable fine dust density")

colour = colour_scale(
    colour, sub(1.0, dust_mask),
    "Small dark dorsal pigments")

dorsal_mottle = mul(
    dorsal_mask,
    mul(sub(pigment_cloud, 0.5), 0.435),
    "Broken dorsal tissue")

colour = colour_scale(
    colour, add(1.0, dorsal_mottle),
    "Natural dorsal variation")


# ---------------------------------------------------------------------------
# Continuous blue-black crown, silver cheeks and brushed operculum
# ---------------------------------------------------------------------------

cranial_mask = mul(
    skin_mask,
    sub(1.0, ramp(py, 95.0, 139.0,
                  "Cranial pigment transition")),
    "Head skin")

snout_field = noise(
    combine(
        add(px, 6.38),
        mul(py, 0.87),
        add(pz, mul(sub(warp, 0.5), 3.9)),
        "Snout pigment coordinates"),
    0.094, 3.4, 0.59,
    "Natural snout mottling")

head_height = add(
    height,
    mul(sub(snout_field, 0.5), 0.112),
    "Soft cranial colour boundary")

head_height = add(
    head_height,
    mul(sub(broad, 0.5), 0.098),
    "Broad cranial pigment variation")

head_height = add(
    head_height,
    mul(
        sub(1.0, ramp(py, 12.0, 77.0,
                      "Anterior crown shape")),
        0.062),
    "Dark anterior snout")

head_colour = mix(
    (0.420, 0.440, 0.425),
    (0.450, 0.475, 0.470),
    ramp(head_height, -0.95, -0.35,
         "Silver lower jaw"),
    "Bright silver jaw tissue")

head_colour = mix(
    head_colour, (0.385, 0.435, 0.445),
    ramp(head_height, -0.42, 0.065,
         "Cold silver cheek"),
    "Polished blue silver")

head_colour = mix(
    head_colour, (0.318, 0.480, 0.529),
    ramp(head_height, 0.07, 0.325,
         "Silver upper cheek transition"),
    "Steel blue cheek transition")

head_colour = mix(
    head_colour, (0.049, 0.145, 0.162),
    ramp(head_height, 0.185, 0.427,
         "Cranial marine pigment border"),
    "Narrow green blue transition")

head_colour = mix(
    head_colour, (0.012, 0.043, 0.081),
    ramp(head_height, 0.303, 0.554,
         "Blue black above the orbit"),
    "Continuous anterior crown")

head_colour = mix(
    head_colour, (0.005, 0.017, 0.037),
    ramp(head_height, 0.49, 0.936,
         "Dorsal cranial darkening"),
    "Deep blue black cranial pigment")

head_pigment = mul(
    cranial_mask,
    sub(1.0, mul(gill_shadow, 0.96)),
    "Cranial pigmentation outside the branchial gap")

colour = mix(
    colour, head_colour,
    mul(head_pigment, 0.958),
    "Unbroken silver and blue head pigmentation")

# The crown has one longitudinal pigment field extending over the
# occipital region. All cheek shading is restricted below this field.

crown_height = add(
    height,
    mul(sub(boundary_field, 0.5), 0.091),
    "Continuous dorsal head height")

crown_height = add(
    crown_height,
    mul(sub(broad, 0.5), 0.063),
    "Dorsal pigment drift")

crown_transition = ramp(
    py, 56.0, 140.0,
    "Cranial to body crown transition")

crown_threshold = add(
    0.375,
    mul(crown_transition, 0.176),
    "Upper orbital pigment boundary")

crown_coverage = ramp(
    sub(crown_height, crown_threshold),
    -0.096, 0.155,
    "Soft lower edge of blue black crown")

crown_coverage = mul(
    crown_coverage,
    mul(
        skin_mask,
        sub(1.0, ramp(py, 107.0, 149.0,
                      "Continuous crown into back"))),
    "Unbroken cranial cap")

crown_colour = mix(
    (0.018, 0.062, 0.096),
    (0.009, 0.032, 0.063),
    ramp(crown_height, 0.36, 0.74,
         "Deep crown flank"),
    "Dark blue cranial tissue")

crown_colour = mix(
    crown_colour, (0.0048, 0.0158, 0.034),
    ramp(crown_height, 0.70, 0.987,
         "Blue black dorsal midline"),
    "Uninterrupted dark cranial ridge")

crown_colour = colour_scale(
    crown_colour,
    add(
        1.0,
        add(
            mul(sub(broad, 0.5), 0.224),
            mul(sub(snout_field, 0.5), 0.119))),
    "Restrained crown variation")

crown_colour = colour_scale(
    crown_colour,
    sub(1.0, mul(dust_mask, 0.44)),
    "Sparse cranial pigmentation")

colour = mix(
    colour, crown_colour,
    mul(crown_coverage, 0.965),
    "Continuous blue black snout and back")

# A light silver maxillary plate derives its visibility from the shallow
# geometric overlap and a restrained contact shadow.

jaw_nacre = mix(
    (0.468, 0.552, 0.562),
    (0.641, 0.708, 0.703),
    ramp(nacre, 0.256, 0.735,
         "Maxillary bone variation"),
    "Soft silver maxilla")

colour = mix(
    colour, jaw_nacre,
    mul(jaw_plate, 0.109),
    "Thin upper jaw plate")

colour = mix(
    colour, (0.340, 0.371, 0.353),
    mul(lip_tissue, 0.076),
    "Soft lip tissue")

contact_colour = mix(
    (0.047, 0.043, 0.045),
    (0.114, 0.105, 0.102),
    ramp(film, 0.26, 0.75,
         "Moist contact variation"),
    "Recessed lip tissue")

contact_mask = mul(
    jaw_shadow,
    add(0.77, mul(snout_field, 0.21)),
    "Anatomical mouth occlusion")

colour = mix(
    colour, contact_colour,
    mul(contact_mask, 0.698),
    "Soft natural shadow inside the closed fold")


# ---------------------------------------------------------------------------
# Small flush nasal apertures
# ---------------------------------------------------------------------------

nostril_y = sub(
    py, add(20.35, mul(side_field, 0.14)),
    "Nasal center")

nostril_z = sub(
    sub(pz, add(6.15, mul(side_field, 0.095))),
    mul(nostril_y, 0.185),
    "Oblique nasal depression")

nostril_y = add(
    nostril_y,
    mul(sub(fine, 0.5), 0.255),
    "Soft irregular nasal outline")

nostril_distance = mathop(
    'SQRT',
    add(
        square(mul(nostril_y, 1.0 / 1.92)),
        square(mul(nostril_z, 1.0 / 1.08))),
    None, "Nasal aperture distance")

nostril_mask = mul(
    sub(
        1.0,
        ramp(nostril_distance, 0.19, 1.06,
             "Soft nasal depression")),
    cranial_mask,
    "Flush nostril")

colour = mix(
    colour, (0.007, 0.015, 0.014),
    mul(nostril_mask, 0.929),
    "Small shaded nasal dent")


# ---------------------------------------------------------------------------
# Smooth brushed silver cheek and gently curved underlying plate edges
# ---------------------------------------------------------------------------

head_region = mul(
    skin_mask,
    band(py, 22.0, 43.0, 108.0, 130.0,
         "Cheek length"),
    "Cheek skin coverage")

cheek_height_mask = band(
    head_height, -0.93, -0.65, 0.075, 0.351,
    "Silver cheek height")

cheek_region = mul(
    head_region, cheek_height_mask,
    "Silver cheek and operculum")

cheek_region = mul(
    cheek_region,
    sub(1.0, mul(gill_shadow, 0.97)),
    "Silver tissue around the branchial margin")

cheek_region = mul(
    cheek_region,
    sub(1.0, mul(crown_coverage, 0.995)),
    "Cheek below the dark crown")

cheek_coordinate = combine(
    add(px, 13.71),
    mul(py, 0.79),
    add(pz, 26.37),
    "Independent cheek markings")

cheek_silver = noise(
    cheek_coordinate, 0.071, 2.65, 0.53,
    "Very soft silver cheek variation")

cheek_fleck_field = noise(
    cheek_coordinate, 0.287, 2.05, 0.52,
    "Fine dark cheek flecks")

cheek_streak_coord = combine(
    add(mul(px, 0.76), mul(sub(warp, 0.5), 1.68)),
    mul(py, 0.215),
    add(mul(pz, 1.32), mul(sub(film, 0.5), 1.86)),
    "Brushed opercular grain coordinates")

cheek_grain = noise(
    cheek_streak_coord, 0.146, 2.3, 0.51,
    "Smooth brushed silver grain")

cheek_fleck_zone = mul(
    head_region,
    band(head_height, -0.01, 0.12, 0.29, 0.44,
         "Upper cheek pigment region"),
    "Upper edge of silver cheek")

cheek_flecks = mul(
    cheek_fleck_zone,
    ramp(cheek_fleck_field, 0.689, 0.797,
         "Sparse isolated opercular pigments"),
    "Few tiny dark upper cheek flecks")

cheek_nacre = mix(
    (0.400, 0.440, 0.445),
    (0.580, 0.600, 0.590),
    ramp(cheek_silver, 0.245, 0.759,
         "Subtle plate silver variation"),
    "Flank matched blue silver")

cheek_nacre = mix(
    cheek_nacre,
    (0.540, 0.565, 0.560),
    0.382,
    "Bright even opercular silver")

cheek_reflection = mul(
    cheek_region,
    add(0.685, mul(gill_plate, 0.12)),
    "Silver plate reflectance")

colour = mix(
    colour, cheek_nacre,
    cheek_reflection,
    "Smooth silver operculum")

colour = colour_scale(
    colour,
    add(
        1.0,
        mul(sub(cheek_grain, 0.5),
            mul(cheek_region, 0.127))),
    "Faint lengthwise cheek sheen")

colour = colour_scale(
    colour,
    sub(1.0, mul(cheek_flecks, 0.382)),
    "Sparse upper cheek pigmentation")

pore_coordinate = combine(
    add(mul(px, 0.81), 4.68),
    add(py, mul(sub(snout_field, 0.5), 2.05)),
    sub(mul(pz, 1.17), 16.36),
    "Irregular skin pore coordinates")

pore_field = noise(
    pore_coordinate, 0.348, 2.25, 0.54,
    "Faint dermal pores")

pore_density = add(
    pore_field,
    mul(sub(cheek_silver, 0.5), 0.091),
    "Variable pore density")

pore_mask = mul(
    ramp(pore_density, 0.686, 0.798,
         "Soft isolated pores"),
    mul(cheek_region, add(0.30, mul(film, 0.42))),
    "Subtle cranial pores")

# One softly curved preopercular crease behind the eye.

fold_z = add(pz, 3.4, "Preopercular center")

fold_curve = sub(
    79.85, mul(square(fold_z), 0.0158),
    "Curved preopercular bone")

fold_curve = add(
    fold_curve,
    mul(sub(cheek_silver, 0.5), 0.83),
    "Natural plate contour")

fold_distance = sub(
    py, fold_curve, "Preopercular distance")

fold_region = mul(
    cheek_region,
    band(pz, -29.0, -18.0, 10.0, 23.0,
         "Tapering anterior plate"),
    "Anterior opercular bone")

fold_mask = mul(
    soft_line(fold_distance, 0.08, 2.95,
              "Rounded plate depression"),
    fold_region,
    "Faint anterior opercular depression")

fold_roll = mul(
    soft_line(add(fold_distance, 2.34), 0.16, 4.27,
              "Soft anterior bone roll"),
    fold_region,
    "Underlying preopercular edge")

bone_z = add(pz, 8.2, "Suborbital center")

bone_curve = add(
    60.8,
    mul(square(bone_z), 0.0132),
    "Suborbital bone contour")

bone_curve = add(
    bone_curve,
    mul(sub(cheek_grain, 0.5), 0.87),
    "Natural bone contour")

bone_distance = sub(
    py, bone_curve, "Suborbital distance")

bone_mask = mul(
    soft_line(bone_distance, 0.12, 3.10,
              "Soft suborbital edge"),
    mul(
        cheek_region,
        band(pz, -21.0, -13.0, -0.5, 8.5,
             "Suborbital ends")),
    "Fine cheek bone depression")

lower_fold_path = sub(
    -18.9,
    mul(sub(py, 74.0), 0.175),
    "Lower bone direction")

lower_fold_path = add(
    lower_fold_path,
    mul(square(sub(py, 80.0)), 0.00345),
    "Lower plate curvature")

lower_fold_path = add(
    lower_fold_path,
    mul(sub(cheek_silver, 0.5), 0.83),
    "Soft irregular plate edge")

lower_fold = mul(
    soft_line(
        sub(pz, lower_fold_path), 0.10, 2.86,
        "Lower opercular depression"),
    mul(
        cheek_region,
        band(py, 55.0, 68.0, 88.0, 104.0,
             "Lower plate ends")),
    "Lower opercular relief")

cheek_relief = add(
    mul(fold_mask, 0.60),
    mul(bone_mask, 0.17),
    "Underlying opercular bones")

cheek_relief = add(
    cheek_relief,
    mul(lower_fold, 0.20),
    "Lower opercular edge")

cheek_relief = sub(
    cheek_relief,
    mul(fold_roll, 0.30),
    "Soft raised bone tissue")

# Seam between the gill cover and the narrow plate under it.
suture = mul(
    soft_line(
        add(add(pz, 12.0),
            add(mul(sub(py, 84.0), 0.30), mul(sub(cheek_silver, 0.5), 1.6))),
        0.10, 2.60, "Suture under the gill cover"),
    mul(cheek_region,
        band(py, 80.0, 85.0, 106.0, 113.0, "Suture ends")),
    "Suture")

# Fine ridges that fan out over the gill cover from its front upper corner.
fan_angle = mathop('ARCTAN2', sub(pz, 11.0), sub(py, 74.0), "Fan angle")
fan = mul(
    sub(noise(combine(mul(fan_angle, 9.0), mul(py, 0.012), side_field,
                      "Fan coordinates"),
              1.5, 2.6, 0.60, "Fan ridges"), 0.5),
    mul(cheek_region, band(py, 78.0, 86.0, 118.0, 128.0, "Gill cover")),
    "Ridges of the gill cover")

cheek_relief = add(
    cheek_relief, add(mul(suture, 0.42), mul(fan, 0.60)),
    "Seam and ridges")

# Brassy and rosy sheen in soft patches, as on a fresh fish.
colour = mix(
    colour, (0.560, 0.480, 0.330),
    mul(ramp(cheek_silver, 0.50, 0.74, "Brass patches"),
        mul(cheek_region, 0.42)),
    "Brassy gill cover")
colour = colour_scale(
    colour, add(1.0, mul(fan, 0.45)), "Tone of the ridges")

colour = colour_scale(
    colour,
    sub(1.0, mul(maximum(cheek_relief, 0.0), 0.62)),
    "Restrained plate occlusion")

colour = colour_scale(
    colour,
    sub(1.0, mul(gill_shadow, 0.45)),
    "Narrow branchial shadow")


# ---------------------------------------------------------------------------
# Lateral sensory canal
# ---------------------------------------------------------------------------

line_height = add(
    1.84,
    mul(sub(broad, 0.5), 4.8),
    "Lateral canal height")

line_height = add(
    line_height,
    mul(sub(warp, 0.5), 1.8),
    "Subtle lateral canal drift")

line_mask = mul(
    soft_line(
        sub(pz, line_height), 0.18, 1.93,
        "Subcutaneous sensory canal"),
    scale_mask,
    "Lateral sensory coverage")

colour = mix(
    colour, (0.188, 0.283, 0.292),
    mul(line_mask, 0.121),
    "Faint silver lateral canal")


# ---------------------------------------------------------------------------
# Fine overlapping cycloid scales
# Independently warped rows, smooth overlapping surfaces, sparse glints
# and irregular regions where the scale relief is nearly absent.
# Scale structure affects roughness and normals only.
# ---------------------------------------------------------------------------

scale_warp_coordinate = combine(
    add(px, 17.63),
    mul(py, 0.87),
    add(mul(pz, 1.14), 7.31),
    "Cycloid growth coordinates")

scale_warp = noise(
    scale_warp_coordinate, 0.091, 2.3, 0.49,
    "Small variations in scale growth")

scale_scatter_coordinate = combine(
    add(mul(px, 1.13), 4.71),
    add(mul(py, 0.94), 37.9),
    sub(mul(pz, 0.91), 13.6),
    "Independent scale distortion coordinates")

scale_scatter = noise(
    scale_scatter_coordinate, 0.141, 2.18, 0.51,
    "Local scale displacement")

scale_long = add(
    py, mul(sub(warp, 0.5), 3.03),
    "Longitudinal scale drift")

scale_long = add(
    scale_long,
    mul(sub(nacre, 0.5), 1.37),
    "Irregular scale spacing")

scale_long = add(
    scale_long,
    mul(sub(scale_warp, 0.5), 1.14),
    "Small cycloid distortion")

scale_long = add(
    scale_long,
    mul(sub(scale_scatter, 0.5), 0.75),
    "Independent scale offsets")

scale_arc = add(
    arc.outputs["Fac"],
    mul(sub(warp, 0.5), 2.13),
    "Meridional row drift")

scale_arc = add(
    scale_arc,
    mul(sub(film, 0.5), 0.93),
    "Irregular row heights")

scale_arc = add(
    scale_arc,
    mul(sub(broad, 0.5), 2.65),
    "Long natural scale drift")

scale_arc = add(
    scale_arc,
    mul(sub(scale_scatter, 0.5), 0.94),
    "Irregular individual scale width")

axial_cells = mul(
    scale_long, 1.0 / 3.86,
    "Longitudinal scale spacing")

row_coord = mul(
    scale_arc, 1.0 / 2.79,
    "Meridional scale spacing")


def cycloid_layer(parity):
    label = "Outer" if parity == 0 else "Overlapping"

    shifted = sub(row_coord, float(parity))

    nearest_row = floor_value(
        add(mul(shifted, 0.5), 0.5),
        label + " cycloid row")

    row_number = add(
        mul(nearest_row, 2.0), float(parity),
        label + " anatomical row")

    row_identity = combine(
        mul(row_number, 1.737),
        add(mul(side_field, 9.81), 7.39),
        add(mul(py, 0.017), 11.74),
        label + " independent row identity")

    row_random = noise(
        row_identity, 0.96, 1.65, 0.49,
        label + " natural row variation")

    v = sub(
        row_coord, row_number,
        label + " meridional scale coordinate")

    v = add(
        v,
        mul(
            sub(row_random, 0.5),
            mul(sub(1.0, square(v)), 0.185)),
        label + " irregular row center")

    taper = sub(
        1.0,
        ramp(
            absolute(v), 0.28, 0.985,
            label + " feathered scale sides"))

    curvature = add(
        0.507,
        mul(sub(scale_warp, 0.5), 0.242),
        label + " curved trailing margin")

    curvature = add(
        curvature,
        mul(sub(row_random, 0.5), 0.157),
        label + " variable edge curvature")

    curve = mul(
        square(v), curvature,
        label + " curved cycloid surface")

    phase = add(
        add(axial_cells, 0.5 * parity),
        curve,
        label + " staggered cycloid surface")

    phase = add(
        phase,
        mul(sub(row_random, 0.5), 0.39),
        label + " independently shifted rows")

    phase = add(
        phase,
        mul(v, mul(sub(nacre, 0.5), 0.146)),
        label + " irregular local tilt")

    column = floor_value(
        add(phase, 0.5),
        label + " scale column")

    u = sub(
        phase, column,
        label + " longitudinal scale coordinate")

    cell_coordinate = combine(
        add(mul(column, 1.683), 12.82),
        add(mul(row_number, 1.919), 7.13),
        mul(side_field, 21.37),
        label + " individual scale identity")

    cell_random = noise(
        cell_coordinate, 0.91, 1.15, 0.48,
        label + " independent scale reflection")

    second_identity = combine(
        sub(mul(column, 1.287), 7.61),
        add(mul(row_number, 2.131), 29.7),
        mul(side_field, 11.18),
        label + " secondary scale identity")

    second_random = noise(
        second_identity, 1.13, 1.25, 0.49,
        label + " uneven scale visibility")

    cell_strength = ramp(
        cell_random, 0.342, 0.714,
        label + " varied glint")

    visibility = ramp(
        second_random, 0.331, 0.632,
        label + " broken scale coverage")

    # A smooth asymmetric wave returns to zero at both cell limits.
    # This avoids hard discontinuities between neighbouring scales.

    forward = ramp(
        u, -0.205, 0.153,
        label + " softly overlapping edge")

    plane = ramp(
        u, -0.50, 0.50,
        label + " shallow scale plane")

    lip = sub(
        forward, plane,
        label + " rounded asymmetric scale surface")

    lip = mul(
        lip, taper,
        label + " feathered scale surface")

    edge = mul(
        soft_line(u, 0.032, 0.232,
                  label + " broad glancing margin"),
        taper,
        label + " directional scale reflection")

    amplitude = add(
        0.10, mul(cell_strength, 0.98),
        label + " individual relief")

    amplitude = mul(
        amplitude,
        add(0.11, mul(visibility, 0.89)),
        label + " independently fading scales")

    amplitude = mul(
        amplitude,
        add(0.59, mul(fine, 0.73)),
        label + " wet irregular relief")

    relief = mul(
        lip, amplitude,
        label + " fine tilted cycloid surface")

    glint = mul(
        sub(cell_strength, 0.5),
        mul(
            visibility,
            mul(taper, add(0.31, mul(edge, 0.69)))),
        label + " uneven scale sheen")

    return relief, glint, mul(edge, visibility), cell_random, taper


scale_a, glint_a, edge_a, random_a, taper_a = cycloid_layer(0)
scale_b, glint_b, edge_b, random_b, taper_b = cycloid_layer(1)

layer_sum = maximum(
    add(taper_a, taper_b), 0.60,
    "Overlapping scale coverage")

scale_pattern = div(
    add(scale_a, scale_b), layer_sum,
    "Continuous overlapping scale relief")

cell_glint = div(
    add(glint_a, glint_b), layer_sum,
    "Individual silver scale sheen")

scale_margin = maximum(
    edge_a, edge_b,
    "Fine feathered cycloid margins")

cell_random = div(
    add(mul(random_a, taper_a), mul(random_b, taper_b)),
    layer_sum,
    "Irregular scale bed identity")

scale_zone = mul(
    scale_mask,
    sub(
        1.0,
        mul(
            ramp(absolute(height), 0.81, 0.997,
                 "Finer crown and belly scales"),
            0.47)),
    "Anatomical scale coverage")

scale_visibility_coord = combine(
    add(mul(px, 0.84), 23.9),
    add(mul(py, 0.72), mul(sub(warp, 0.5), 5.84)),
    sub(mul(pz, 1.13), 17.2),
    "Irregular glint patches")

scale_visibility_field = noise(
    scale_visibility_coord, 0.052, 3.1, 0.57,
    "Uneven patches of scale visibility")

scale_visibility_field = add(
    scale_visibility_field,
    mul(sub(scale_scatter, 0.5), 0.177),
    "Broken borders of glint patches")

scale_visibility = ramp(
    scale_visibility_field, 0.334, 0.627,
    "Soft variation in scale prominence")

scale_visibility = mul(
    scale_visibility,
    add(0.43, mul(
        ramp(film, 0.294, 0.689,
             "Wet scale visibility variation"), 0.57)),
    "Interrupted glancing scale highlights")


# ---------------------------------------------------------------------------
# Small irregular scale losses and handling wear
# ---------------------------------------------------------------------------

loss_coordinate = combine(
    mul(px, 0.97),
    add(mul(py, 0.79), mul(sub(broad, 0.5), 6.2)),
    add(pz, mul(sub(warp, 0.5), 3.9)),
    "Asymmetric abrasion coordinates")

loss_field = noise(
    loss_coordinate, 0.047, 2.68, 0.54,
    "Small clusters of missing scales")

loss_field = add(
    loss_field,
    mul(sub(cell_random, 0.5), 0.194),
    "Individual missing scales")

loss_field = add(
    loss_field,
    mul(sub(scale_margin, 0.5), 0.028),
    "Ragged scale shaped edges")

loss = ramp(
    loss_field, 0.667, 0.751,
    "Sparse irregular scale loss")

loss_region = mul(
    scale_mask,
    band(h, -0.56, -0.35, 0.86, 0.995,
         "Natural abrasion region"),
    "Clean lower belly")

loss = mul(
    loss, loss_region,
    "Missing scale clusters")

handling_coordinate = combine(
    add(px, 33.57),
    add(mul(py, 0.69), mul(sub(warp, 0.5), 9.0)),
    add(mul(pz, 1.19), mul(sub(film, 0.5), 3.2)),
    "Handling wear coordinates")

handling_field = noise(
    handling_coordinate, 0.0365, 2.7, 0.55,
    "Dull rubbed silver patches")

handling_field = add(
    handling_field,
    mul(sub(cell_random, 0.5), 0.071),
    "Interrupted handling boundaries")

handling = mul(
    ramp(handling_field, 0.652, 0.753,
         "Soft handling abrasion"),
    mul(flank, scale_mask),
    "Duller silver patches")

handling = mul(
    handling,
    band(h, -0.49, -0.27, 0.25, 0.48,
         "Flank abrasion limits"),
    "Unmarked pelvic region")

remaining_scales = sub(
    1.0, mul(loss, 0.977),
    "Remaining scales")

active_scales = mul(
    scale_zone, remaining_scales,
    "Intact scale layer")

active_scales = mul(
    active_scales,
    sub(1.0, mul(handling, 0.68)),
    "Flattened scale areas")

active_scales = mul(
    active_scales,
    add(0.52, mul(scale_visibility, 0.48)),
    "Locally visible scale relief")

rubbed_silver = mix(
    colour, (0.319, 0.389, 0.397),
    0.324, "Muted exposed silver tissue")

rubbed_back = colour_scale(
    colour,
    add(0.814, mul(broad, 0.234)),
    "Dull exposed dorsal tissue")

rubbed_back = mix(
    rubbed_back, (0.014, 0.036, 0.055),
    0.073, "Underlying blue dermis")

exposed_colour = mix(
    rubbed_silver, rubbed_back,
    ramp(h, 0.27, 0.66,
         "Dorsal abrasion transition"),
    "Matched exposed tissue")

colour = mix(
    colour, exposed_colour, loss,
    "Small scale losses")

colour = mix(
    colour, (0.351, 0.415, 0.422),
    mul(handling, 0.247),
    "Soft natural rubbing")

# Every scale has its own silver and a darker rim. The relief is 2.6 times
# the first version, which looked like bare plastic from close by.
colour = colour_scale(
    colour,
    add(sub(1.0, mul(scale_margin, mul(active_scales, 0.30))),
        mul(sub(cell_random, 0.5), mul(active_scales, 0.34))),
    "Silver of each scale")

scale_wave = mul(
    scale_pattern, mul(active_scales, 2.6),
    "Fine irregular cycloid normal relief")


# ---------------------------------------------------------------------------
# Lower flank and abdominal creases
# ---------------------------------------------------------------------------

belly_region = mul(
    band(h, -0.989, -0.875, -0.60, -0.37,
         "Abdominal fold height"),
    mul(skin_mask, trunk_mask),
    "Lower silver flanks")

belly_region = mul(
    belly_region,
    band(py, 120.0, 165.0, 355.0, 442.0,
         "Abdominal fold length"),
    "Localized abdominal tissue")

crease_coordinate = combine(
    add(mul(px, 0.78), mul(sub(broad, 0.5), 5.9)),
    add(mul(py, 0.194), mul(sub(warp, 0.5), 3.1)),
    add(mul(pz, 1.34), mul(sub(nacre, 0.5), 6.9)),
    "Natural abdominal fold coordinates")

crease_field = noise(
    crease_coordinate, 0.088, 2.4, 0.49,
    "Irregular abdominal folds")

crease_ridge = soft_line(
    sub(crease_field, 0.493), 0.007, 0.075,
    "Shallow abdominal crease")

crease_breakup = ramp(
    broad, 0.426, 0.658,
    "Interrupted crease lengths")

belly_crease = mul(
    mul(crease_ridge, crease_breakup),
    belly_region,
    "Fine lower flank creases")

colour = colour_scale(
    colour,
    sub(1.0, mul(belly_crease, 0.037)),
    "Restrained abdominal fold shading")


# ---------------------------------------------------------------------------
# Dusky grey fin membranes and progressively branching fine rays
# ---------------------------------------------------------------------------

ray_noise_coord = combine(
    mul(ray_u, 0.73),
    mul(ray_t, 1.27),
    add(mul(px, 0.021), mul(pz, 0.012)),
    "Fin tissue coordinates")

ray_noise = noise(
    ray_noise_coord, 1.01, 2.1, 0.52,
    "Organic ray variation")

ray_number = floor_value(
    add(ray_u, 0.5),
    "Individual principal ray")

ray_identity = combine(
    add(mul(ray_number, 1.63), 4.16),
    mul(side_field, 5.71),
    add(9.41, mul(py, 0.007)),
    "Natural fin ray identity")

ray_random = noise(
    ray_identity, 0.94, 1.4, 0.49,
    "Varied ray strength")

ray_drift = add(
    mul(sub(film, 0.5), 0.049),
    mul(sub(ray_noise, 0.5), 0.139),
    "Slight lateral ray displacement")

ray_drift = add(
    ray_drift,
    mul(
        mul(sub(ray_random, 0.5), 0.102),
        sine(mul(ray_t, pi))),
    "Natural bending of fin fibres")

ray_coord = add(
    ray_u, ray_drift,
    "Continuous ray paths")

branch_start = add(
    0.315, mul(ray_random, 0.217),
    "Variable ray division height")

branch_progress = ramp(
    sub(ray_t, branch_start),
    -0.035, 0.473,
    "Progressive fin ray branching")

branch_spread = mul(
    branch_progress,
    add(0.119, mul(ray_random, 0.141)),
    "Divergence of secondary rays")


def ray_profile(coordinate, exponent, label):
    ridge = add(
        0.5,
        mul(cosine(mul(coordinate, tau)), 0.5),
        label + " rounded profile")

    return power(ridge, exponent, label)


principal_ray = ray_profile(
    ray_coord, 8.6, "Thin principal ray")

left_branch = ray_profile(
    sub(ray_coord, branch_spread),
    13.0, "Fine left ray branch")

right_branch = ray_profile(
    add(ray_coord, branch_spread),
    14.5, "Fine right ray branch")

divided_ray = maximum(
    left_branch, right_branch,
    "Separated distal ray branches")

ray_shape = weighted(
    principal_ray, divided_ray,
    branch_progress,
    "Continuous bifurcating rays")

ray_strength = add(
    0.46, mul(ray_random, 0.91),
    "Unequal fin ray strength")

ray_strength = mul(
    ray_strength,
    add(0.77, mul(ray_noise, 0.44)),
    "Uneven membrane fibres")

ray_relief = mul(
    mul(ray_shape, ray_mask),
    ray_strength,
    "Fine continuous fin ray relief")

ray_relief = mul(
    ray_relief,
    sub(1.0, mul(branch_progress, 0.156)),
    "Thinning distal fibres")

membrane_mottle = add(
    0.839, mul(film, 0.324),
    "Wet membrane mottling")

membrane_mottle = add(
    membrane_mottle,
    mul(sub(ray_noise, 0.5), 0.116),
    "Subtle fin tissue variation")

membrane_colour = colour_scale(
    colour, membrane_mottle,
    "Dusky translucent looking fin tissue")

colour = mix(
    colour, membrane_colour, ray_mask,
    "Natural grey membrane")

# The entire anal fin uses one end-to-end material function.
# No colour boundary is attached to a transverse mesh cut.

anal_colour = mix(
    (0.145, 0.194, 0.190),
    (0.099, 0.141, 0.142),
    ray_t,
    "Continuous anal fin pigment")

anal_colour = colour_scale(
    anal_colour,
    add(
        1.0,
        add(
            mul(sub(film, 0.5), 0.187),
            mul(sub(ray_noise, 0.5), 0.125))),
    "Subtle anal membrane variation")

colour = mix(
    colour, anal_colour, anal_mask,
    "Uniform dusky anal membrane")

ray_colour = mix(
    (0.213, 0.271, 0.272),
    (0.273, 0.315, 0.295),
    ramp(sub(0.0, pz), 17.0, 69.0,
         "Subdued lower ray warmth"),
    "Grey silver ray tissue")

ray_colour = mix(
    ray_colour,
    (0.217, 0.272, 0.263),
    anal_mask,
    "Fine grey anal ray tissue")

colour = mix(
    colour, (0.070, 0.082, 0.086),
    mul(ray_mask, 0.62),
    "Smoky grey of the fins")
colour = colour_scale(
    colour,
    sub(1.0, mul(ray_mask, mul(ramp(ray_t, 0.35, 1.0, "Dusky edge"), 0.50))),
    "Darker towards the edge")
colour = mix(
    colour, ray_colour,
    mul(minimum(ray_relief, 1.0), 0.44),
    "Pale branching rays")

edge_pattern = add(
    mul(film, 0.58), mul(ray_noise, 0.42),
    "Irregular membrane rim")

edge_coverage = mul(
    mul(fin_edge, ray_mask),
    ramp(ray_t, 0.875, 0.997,
         "Fine distal membrane"),
    "Narrow membrane margin")

edge_coverage = mul(
    edge_coverage,
    add(0.21, mul(edge_pattern, 0.81)),
    "Broken pale fin edge")

anal_edge = mul(
    ramp(ray_t, 0.958, 0.999,
         "Thin anal membrane extremity"),
    add(0.21, mul(edge_pattern, 0.64)),
    "Uneven anal fin extremity")

edge_coverage = weighted(
    edge_coverage, anal_edge, anal_mask,
    "Continuous fin margins")

colour = mix(
    colour, (0.284, 0.334, 0.317),
    mul(edge_coverage, 0.239),
    "Thin uneven grey fin margin")

colour = mix(
    colour,
    (0.286, 0.352, 0.325),
    mul(fin_flesh, 0.103),
    "Soft fleshy pectoral insertion")


# ---------------------------------------------------------------------------
# Head and back: darker crown and fine black specks
colour = mix(
    colour, (0.012, 0.028, 0.036),
    mul(crown_coverage, 0.50), "Dark crown")
speck = mul(
    ramp(noise(position, 0.62, 1.5, 0.45, "Back specks"),
         0.66, 0.72, "Fine specks"),
    mul(skin_mask, ramp(pz, 14.0, 30.0, "On the back")),
    "Black specks")
colour = mix(
    colour, (0.004, 0.006, 0.008), mul(speck, 0.70),
    "Speckled back")
# Steel blue rather than turquoise
steel = node("ShaderNodeHueSaturation", "Steel blue back")
steel.inputs["Saturation"].default_value = 0.66
steel.inputs["Value"].default_value = 0.92
plug(ramp(pz, 4.0, 22.0, "Blue half"), steel.inputs["Fac"])
plug(colour, steel.inputs["Color"])
colour = steel.outputs["Color"]


# ---------------------------------------------------------------------------
# Flush eyes, irregular golden silver iris and slightly pear-shaped pupil
# ---------------------------------------------------------------------------

radius_squared = add(
    square(eye_u), square(eye_v),
    "Corneal radius squared")

radius = mathop(
    'SQRT', radius_squared, None,
    "Corneal radius")

iris_coordinate = combine(
    add(mul(eye_u, 3.71), mul(px, 0.137)),
    add(mul(eye_v, 3.93), 6.41),
    add(mul(radius, 2.31), mul(px, 0.146)),
    "Independent iris pigment coordinates")

iris_tissue = noise(
    iris_coordinate, 1.31, 3.4, 0.58,
    "Mottled golden silver iris")

iris_fine = noise(
    position, 0.692, 2.4, 0.55,
    "Fine iris granulation")

iris_sector_coordinate = combine(
    add(mul(eye_u, 2.28), 3.95),
    sub(mul(eye_v, 2.42), 6.72),
    add(mul(px, 0.185), 1.37),
    "Irregular iris sectors")

iris_sector = noise(
    iris_sector_coordinate, 0.96, 2.25, 0.52,
    "Soft iris colour sectors")

pupil_x = div(
    eye_u,
    add(1.0, mul(eye_v, -0.091)),
    "Slight pear shaped pupil breadth")

pupil_y = add(
    eye_v, 0.023,
    "Natural pupil center")

pupil_x = add(
    pupil_x,
    mul(square(eye_v), 0.024),
    "Slight pupil asymmetry")

pupil_radius = mathop(
    'SQRT',
    add(square(pupil_x), square(pupil_y)),
    None, "Soft pear shaped pupil")

pupil_edge = ramp(
    pupil_radius, 0.586, 0.635,
    "Dark pupil transition")

iris_gold = mix(
    (0.048, 0.043, 0.026),
    (0.202, 0.165, 0.091),
    ramp(iris_tissue, 0.245, 0.754,
         "Muted gold variation"),
    "Golden iris tissue")

iris_silver = mix(
    (0.066, 0.076, 0.069),
    (0.254, 0.271, 0.227),
    ramp(iris_fine, 0.25, 0.744,
         "Silver iris variation"),
    "Soft metallic silver iris")

silver_iris_mask = add(
    0.29,
    mul(iris_sector, 0.532),
    "Irregular golden silver balance")

silver_iris_mask = add(
    silver_iris_mask,
    mul(
        ramp(sub(0.0, eye_v), -0.39, 0.83,
             "Lower iris lightness"),
        0.111),
    "Natural lower iris silver")

iris = mix(
    iris_gold, iris_silver,
    silver_iris_mask,
    "Soft golden silver iris")

iris = colour_scale(
    iris,
    add(0.637, mul(iris_tissue, 0.687)),
    "Varied iris luminosity")

iris = colour_scale(
    iris,
    sub(
        1.0,
        mul(
            ramp(eye_v, -0.03, 0.90,
                 "Upper orbital shade"),
            0.352)),
    "Soft upper eye shade")

irregular_radius = add(
    radius,
    mul(sub(iris_sector, 0.5), 0.137),
    "Uneven peripheral iris pigmentation")

irregular_radius = add(
    irregular_radius,
    mul(sub(iris_tissue, 0.5), 0.064),
    "Fine iris rim variation")

iris_edge = ramp(
    irregular_radius, 0.660, 0.960,
    "Irregular limbal darkening")

iris = mix(
    iris, (0.012, 0.020, 0.019),
    mul(iris_edge, 0.96),
    "Dark outer iris")

pupil_colour = mix(
    (0.00036, 0.00058, 0.00081),
    (0.00155, 0.00251, 0.00320),
    mul(radius, 0.71),
    "Deep black pupil")

eye_colour = mix(
    pupil_colour, iris, pupil_edge,
    "Pear shaped pupil and silver iris")

cornea_mask = ramp(
    eye_mask, 0.038, 0.958,
    "Flush corneal transition")

colour = mix(
    colour, (0.023, 0.034, 0.030),
    mul(orbital_fold, 0.375),
    "Thin dark fold of orbital skin")

final_colour = mix(
    colour, eye_colour, cornea_mask,
    "Fresh ocean bright sockeye")


# ---------------------------------------------------------------------------
# Wet surface response
# ---------------------------------------------------------------------------

wet = add(
    rough_base,
    mul(sub(film, 0.5), 0.244),
    "Broken water film highlights")

wet = add(
    wet,
    mul(sub(fine, 0.5), 0.094),
    "Fine wet highlight breakup")

wet = add(
    wet,
    mul(sub(nacre, 0.5), mul(flank, 0.129)),
    "Silver roughness variation")

wet = sub(
    wet,
    mul(cell_glint, mul(active_scales, 0.103)),
    "Individual scale reflectivity")

wet = sub(
    wet,
    mul(scale_margin, mul(active_scales, 0.016)),
    "Fine glossy overlapping lips")

wet = sub(
    wet,
    mul(sub(streak_field, 0.5), mul(streak_mask, 0.133)),
    "Elongated broken reflections")

wet = add(
    wet, mul(loss, 0.145),
    "Dull exposed scale beds")

wet = add(
    wet, mul(handling, 0.113),
    "Flattened rubbed scales")

wet = add(
    wet, mul(belly_crease, 0.018),
    "Abdominal fold roughness")

wet = add(
    wet, mul(jaw_shadow, 0.027),
    "Shaded mouth fold")

wet = add(
    wet, mul(nostril_mask, 0.048),
    "Nasal depression roughness")

cheek_wet = add(
    0.154,
    mul(sub(film, 0.5), 0.121),
    "Smooth wet silver cheek")

cheek_wet = add(
    cheek_wet,
    mul(sub(cheek_grain, 0.5), 0.088),
    "Brushed opercular highlights")

cheek_wet = add(
    cheek_wet,
    mul(sub(fine, 0.5), 0.039),
    "Fine cheek highlight breakup")

cheek_wet = add(
    cheek_wet, mul(pore_mask, 0.023),
    "Fine pore roughness")

wet = weighted(
    wet, cheek_wet,
    mul(cheek_region, 0.86),
    "Smooth silver opercular response")

wet = sub(
    wet, mul(gill_plate, 0.006),
    "Wet opercular film")

crown_wet = add(
    0.149,
    mul(sub(film, 0.5), 0.107),
    "Smooth wet cranial crown")

crown_wet = add(
    crown_wet,
    mul(sub(fine, 0.5), 0.033),
    "Subtle cranial water film")

wet = weighted(
    wet, crown_wet,
    mul(crown_coverage, 0.90),
    "Continuous soft crown reflection")

wet = maximum(
    wet, 0.077, "Minimum wet skin roughness")

wet = minimum(
    wet, 0.382, "Maximum wet skin roughness")

fin_roughness = add(
    0.187,
    mul(sub(film, 0.5), 0.096),
    "Continuous wet fin membrane")

fin_roughness = add(
    fin_roughness,
    mul(sub(ray_noise, 0.5), 0.045),
    "Fine membrane roughness")

fin_roughness = sub(
    fin_roughness,
    mul(ray_relief, 0.015),
    "Restrained wet fin rays")

fin_roughness = add(
    fin_roughness,
    mul(edge_coverage, 0.018),
    "Thin fin edge roughness")

fin_roughness = maximum(
    fin_roughness, 0.138,
    "Soft fin highlights")

wet = weighted(
    wet, fin_roughness, ray_mask,
    "Continuous fin surface response")

cornea_roughness = add(
    0.044,
    mul(sub(fine, 0.5), 0.008),
    "Clear wet cornea")

roughness = weighted(
    wet, cornea_roughness, cornea_mask,
    "Glossy eye")

metallic = mul(
    metallic_base,
    sub(1.0, mul(loss, 0.80)),
    "Exposed tissue metallic response")

metallic = mul(
    metallic,
    sub(1.0, mul(handling, 0.65)),
    "Reduced rubbed silver response")

metallic = weighted(
    metallic, 0.139, cheek_region,
    "Silver cheek matched to flank")

metallic = weighted(
    metallic, 0.018, crown_coverage,
    "Low metallic blue black crown")

iris_metallic = mul(
    mul(pupil_edge, sub(1.0, iris_edge)),
    add(0.036, mul(iris_sector, 0.067)),
    "Restrained iris metallic colour")

metallic = weighted(
    metallic, iris_metallic, cornea_mask,
    "Subtle golden silver iris reflectance")

# Bright silver sides mirror sky and water. With 0.17 they looked like white paint.
metallic = minimum(
    mul(metallic, 3.9), 0.760,
    "Limited silver metallic response")


# ---------------------------------------------------------------------------
# Physical surface relief for normal baking
# ---------------------------------------------------------------------------

film_height = mul(
    sub(fine, 0.5), 0.083,
    "Thin irregular microfilm")

film_height = add(
    film_height,
    mul(sub(film, 0.5), 0.131),
    "Slime thickness variation")

film_height = mul(
    film_height,
    sub(1.0, mul(ray_mask, 0.59)),
    "Reduced membrane microfilm")

film_height = mul(
    film_height,
    sub(1.0, mul(crown_coverage, 0.66)),
    "Smooth wet crown film")

film_height = mul(
    film_height,
    sub(1.0, mul(cheek_region, 0.43)),
    "Smooth wet silver cheek film")

relief = add(
    mul(scale_wave, 0.487),
    mul(ray_relief, 0.62),
    "Fine cycloid and fin fibre relief")

relief = add(
    relief, film_height,
    "Wet microscopic surface")

relief = sub(
    relief, mul(line_mask, 0.067),
    "Subcutaneous sensory canal")

relief = sub(
    relief, cheek_relief,
    "Soft underlying cranial bones")

relief = add(
    relief,
    mul(
        sub(cheek_grain, 0.5),
        mul(cheek_region, 0.056)),
    "Fine brushed opercular grain")

relief = sub(
    relief,
    mul(pore_mask, 0.069),
    "Faint recessed skin pores")

relief = sub(
    relief,
    mul(jaw_shadow, 0.046),
    "Moist labial fold microrelief")

relief = add(
    relief,
    mul(
        mul(sub(snout_field, 0.5), jaw_plate),
        0.038),
    "Subtle jaw plate surface variation")

relief = sub(
    relief,
    mul(nostril_mask, 0.923),
    "Small recessed nasal opening")

relief = sub(
    relief,
    mul(belly_crease, 0.134),
    "Natural abdominal folds")

relief = sub(
    relief,
    mul(loss, 0.062),
    "Shallow exposed scale beds")

relief = mul(
    relief,
    sub(1.0, cornea_mask),
    "Smooth clear corneal surface")

bump = node(
    "ShaderNodeBump",
    "Wet anatomical surface normal", 4300, 40)

bump.inputs["Strength"].default_value = 0.68
bump.inputs["Distance"].default_value = 0.000325

plug(relief, bump.inputs["Height"])

principled = node(
    "ShaderNodeBsdfPrincipled",
    "Ocean bright sockeye", 4610, 720)

output = node(
    "ShaderNodeOutputMaterial",
    "Surface output", 5010, 720)

plug(final_colour, principled.inputs["Base Color"])
plug(metallic, principled.inputs["Metallic"])
plug(roughness, principled.inputs["Roughness"])

links.new(
    bump.outputs["Normal"],
    principled.inputs["Normal"])

links.new(
    principled.outputs["BSDF"],
    output.inputs["Surface"])


# ---------------------------------------------------------------------------
# Final asset checks
# ---------------------------------------------------------------------------

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0

assert len(trunk) >= 26
assert all(len(row) == 20 for row in trunk)

assert all(
    abs((b - a) - 14.0) < 1.0e-6
    for a, b in zip(trunk_stations, trunk_stations[1:])
)

assert abs(min(v.co.y for v in mesh.vertices)) < 1.0e-7
assert abs(max(v.co.y for v in mesh.vertices) - 0.600) < 1.0e-6

assert abs(mesh.vertices[nose].co.x) < 1.0e-7
assert abs(mesh.vertices[nose].co.y) < 1.0e-7
assert abs(mesh.vertices[nose].co.z) < 1.0e-7

fullest_ring = trunk[trunk_stations.index(220.0)]

assert abs(
    max(mesh.vertices[i].co.x for i in fullest_ring)
    - min(mesh.vertices[i].co.x for i in fullest_ring)
    - 0.072
) < 1.0e-6

assert abs(
    max(mesh.vertices[i].co.z for i in fullest_ring)
    - min(mesh.vertices[i].co.z for i in fullest_ring)
    - 0.138
) < 1.0e-6

tail_vertices = [
    v for v in mesh.vertices
    if v.co.y >= 0.514 - 1.0e-7
]

assert abs(
    max(v.co.z for v in tail_vertices)
    - min(v.co.z for v in tail_vertices)
    - 0.140
) < 1.0e-6

assert mesh.attributes["detail"].domain == 'FACE'

assert len([
    n for n in material.node_tree.nodes
    if n.type == 'BSDF_PRINCIPLED'
]) == 1

assert all(
    math.isfinite(value)
    for v in mesh.vertices
    for value in v.co
)
