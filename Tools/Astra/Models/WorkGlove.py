import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731942)

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gauss(x, center, width):
    return math.exp(-((x - center) / width) ** 2)


def spow(x, power):
    return math.copysign(abs(x) ** power, x)


def lerp(a, b, t):
    return a + (b - a) * t


def point(x, s, z):
    return Vector((x, -s, z))


# Construction dimensions are in millimetres.
# All branches share vertices with the palm.

verts = []
faces = []
materials = []
handling = []
loom = []
exposure = []
fold_fields = [[] for _ in range(5)]
fold_regions = []
relax = {}

EMPTY_FOLDS = tuple((8.0, 2.0, 0.0) for _ in range(5))


def vertex(
    p, grip=0.0, wear=0.0, dirt=0.0,
    yarn=(1.0, 0.0, 0.0),
    folds=EMPTY_FOLDS,
    surface=(0.0, 0.0, 0.0),
    region=0
):
    i = len(verts)

    verts.append(Vector(p))
    handling.append(Vector((clamp(grip), clamp(wear), clamp(dirt))))
    loom.append(Vector(yarn))
    exposure.append(Vector(surface))
    fold_regions.append(region)

    for k in range(5):
        fold_fields[k].append(Vector(folds[k]))

    return i


def face(indices, material=0):
    faces.append(tuple(indices))
    materials.append(material)


def bridge(a, b, material=0, omit=None):
    assert len(a) == len(b)

    for j in range(len(a)):
        if omit is not None and j in omit:
            continue

        k = (j + 1) % len(a)
        indices = (a[j], b[j], b[k], a[k])

        assert None not in indices
        face(indices, material)


def fan(ring, center, material=0):
    for j in range(len(ring)):
        face(
            (ring[j], center, ring[(j + 1) % len(ring)]),
            material
        )


def soften(i, weight):
    relax[i] = max(relax.get(i, 0.0), weight)


def periodic_curve(points, t):
    n = len(points)
    i = math.floor(t)
    u = t - i

    a = points[(i - 1) % n]
    b = points[i % n]
    c = points[(i + 1) % n]
    d = points[(i + 2) % n]

    return 0.5 * (
        2.0 * b
        + (c - a) * u
        + (2.0 * a - 5.0 * b + 4.0 * c - d) * u * u
        + (-a + 3.0 * b - 3.0 * c + d) * u * u * u
    )


# -------------------------------------------------------------------------
# Individual compression folds.
# Local coordinates are kept separate at the boundaries of each anatomical
# region to avoid unintended interpolated lines across the glove.
# -------------------------------------------------------------------------

def make_fold_cluster(seed, radius, interior=False, scale=1.0):
    rng = random.Random(seed)

    count = (
        rng.choice((2, 3))
        if interior else rng.choice((3, 4, 4, 5))
    )

    if interior:
        positions = (
            [-2.9, 2.0]
            if count == 2 else [-4.1, -0.35, 3.6]
        )
    elif count == 3:
        positions = [-4.5, -0.2, 4.0]
    elif count == 4:
        positions = [-5.9, -2.1, 1.7, 5.1]
    else:
        positions = [-6.8, -3.4, -0.1, 3.1, 6.0]

    inclination = rng.uniform(-0.18, 0.18)
    result = []

    for k, offset in enumerate(positions):
        if interior:
            cx = rng.uniform(-0.22, 0.22) * radius
            half_span = rng.uniform(0.55, 0.86) * radius
            slope = inclination + rng.uniform(-0.20, 0.20)
            bow = rng.uniform(-1.15, 1.15)
            width = rng.uniform(0.89, 1.22)
            strength = rng.uniform(0.87, 1.14)
        else:
            cx = rng.uniform(-0.39, 0.39) * radius
            half_span = rng.uniform(0.33, 0.75) * radius
            slope = inclination + rng.uniform(-0.33, 0.33)
            bow = rng.uniform(-1.33, 1.33)
            width = rng.uniform(0.79, 1.17)
            strength = rng.uniform(0.44, 0.83)

        if k == 0 or k == count - 1:
            half_span *= rng.uniform(0.76, 0.98)

        result.append((
            cx,
            (offset + rng.uniform(-0.61, 0.61)) * scale,
            half_span,
            slope,
            bow,
            width,
            strength
        ))

    return result


def evaluate_folds(
    pattern, x, along,
    mask=1.0, orientation=1.0, geometry_gain=1.0
):
    fields = []
    displacement = 0.0

    for k in range(5):
        if k >= len(pattern):
            fields.append((8.0, 2.0, 0.0))
            continue

        cx, cy, half_span, slope, bow, width, strength = pattern[k]

        dx = x - cx
        span = dx / half_span

        curve = cy + slope * dx + bow * min(1.8, span * span)

        d = (along - curve) / width
        amplitude = strength * mask

        taper = 1.0 - smooth(0.33, 1.13, abs(span))

        fields.append((
            clamp(d * orientation, -11.0, 11.0),
            clamp(span, -3.0, 3.0),
            amplitude
        ))

        valley = -0.41 * gauss(d, 0.0, 1.48)
        shoulder = (
            0.245 * gauss(d, 2.0, 1.86)
            + 0.115 * gauss(d, -2.35, 2.11)
        )

        displacement += (valley + shoulder) * taper * amplitude

    return fields, displacement * geometry_gain


finger_patterns = {}

for fi in range(4):
    for joint in range(3):
        radius = [14.75, 15.28, 14.23, 12.56][fi]
        radius *= [1.0, 0.95, 0.86][joint]

        finger_patterns[(fi, joint, False)] = make_fold_cluster(
            10877 + fi * 127 + joint * 41,
            radius, False,
            0.87 if joint == 2 else 1.0
        )

        finger_patterns[(fi, joint, True)] = make_fold_cluster(
            22751 + fi * 111 + joint * 73,
            radius, True,
            0.86 if joint == 2 else 1.0
        )


thumb_patterns = {}

for joint in range(2):
    for inside in (False, True):
        thumb_patterns[(joint, inside)] = make_fold_cluster(
            37019 + joint * 107 + int(inside) * 413,
            16.0 if joint == 0 else 14.8,
            inside,
            1.03 if joint == 0 else 0.95
        )


wrist_back = [
    (-23.0, 47.4, 13.7, 0.32, -1.6, 1.43, 0.71),
    (-9.0, 51.9, 17.3, -0.17, 1.4, 1.25, 0.60),
    (15.0, 47.0, 13.1, -0.36, -1.1, 1.57, 0.77),
    (25.0, 55.3, 10.6, 0.43, 0.7, 1.31, 0.51),
    (1.0, 59.4, 12.2, 0.27, 1.4, 1.20, 0.43),
]

wrist_inside = [
    (-21.0, 49.7, 14.0, -0.38, 1.2, 1.56, 0.77),
    (4.5, 46.5, 16.1, 0.20, -1.1, 1.42, 0.78),
    (17.0, 55.2, 17.7, -0.33, 1.8, 1.68, 0.85),
    (-6.5, 58.8, 11.0, 0.38, -0.8, 1.36, 0.61),
]

thumb_web_pattern = [
    (-13.0, -9.6, 11.3, 0.65, 1.9, 1.46, 0.83),
    (-2.4, -5.2, 15.7, -0.46, -1.6, 1.58, 0.94),
    (6.0, 1.0, 12.6, -0.71, 1.3, 1.44, 0.74),
    (14.0, 6.1, 10.2, 0.32, -1.7, 1.29, 0.62),
    (-4.1, 8.5, 8.6, -0.15, 0.8, 1.23, 0.47),
]


# -------------------------------------------------------------------------
# Rolled knit cuff and opaque recessed closure.
# -------------------------------------------------------------------------

N = 54


def wrist_angle(j):
    return PI - TAU * (j + 1.5) / N


cuff = [
    (2.55, 34.0, 21.9, 51.2, 2.6, 2),
    (0.75, 36.2, 24.0, 51.2, 2.6, 1),
    (0.00, 38.5, 25.8, 51.2, 2.6, 1),
    (1.45, 40.1, 26.8, 51.2, 2.6, 1),
    (4.00, 40.3, 26.9, 51.3, 2.6, 1),
    (8.80, 39.4, 26.2, 51.6, 2.5, 1),
    (16.0, 38.6, 25.6, 52.0, 2.4, 1),
    (23.8, 38.1, 25.1, 52.4, 2.3, 1),
    (29.3, 38.8, 25.7, 52.6, 2.1, 1),
    (31.0, 39.0, 25.9, 52.7, 2.0, 1),
    (31.9, 40.8, 27.4, 52.8, 2.0, 0),
    (34.2, 42.0, 28.0, 53.0, 1.9, 0),
    (36.8, 41.8, 27.9, 53.1, 1.8, 0),
    (40.0, 40.8, 26.8, 53.3, 1.7, 0),
]

rings = []

for ri, (s, rx, rz, zc, xc, material) in enumerate(cuff):
    ring = []

    for j in range(N):
        a = wrist_angle(j)
        ca, sa = cos(a), sin(a)

        wave = (
            0.74 * sin(3.0 * a + 0.13 * s)
            + 0.39 * sin(6.0 * a - 0.12 * s)
            + 0.19 * sin(11.0 * a + 0.07 * s)
        )

        edge = (
            0.91 * sin(3.0 * a + 0.42)
            + 0.47 * sin(5.0 * a - 0.71)
            + 0.29 * sin(9.0 * a + 1.12)
        )

        if ri == 0:
            wave *= 0.27
            edge = 0.0
        elif ri < 5:
            edge *= 0.64
        elif ri < 8:
            edge *= 0.42

        if 3 <= ri <= 9:
            wave += (
                0.74 * gauss(s, 9.0 + 3.5 * ca, 4.8)
                - 0.54 * gauss(s, 18.0 - 4.0 * sa, 4.1)
            ) * (0.5 + 0.5 * sin(3.0 * a + 0.4))

        x = xc + (rx + wave) * ca
        z = zc + (rz + 0.77 * wave) * sa

        z += 0.82 * ca + 0.40 * sin(2.0 * a)
        ss = s + edge

        yarn_angle = (
            a
            + 0.016 * sin(0.137 * s + 2.0 * a)
            + 0.006 * sin(5.0 * a - s * 0.17)
        )

        yarn = (cos(yarn_angle), sin(yarn_angle), ss)

        dirt = 0.12

        if ri in (0, 1, 8, 9, 10):
            dirt = 0.59

        if ri == 13:
            dirt = 0.26

        fold_values = EMPTY_FOLDS
        region = 0

        if ri >= 10:
            wrist_pattern = wrist_back if sa >= 0.0 else wrist_inside

            fold_values, unused_displacement = evaluate_folds(
                wrist_pattern,
                x, ss,
                smooth(0.15, 0.75, abs(sa))
                * smooth(35.0, 44.0, ss)
            )

            region = 1 if sa >= 0.0 else 2

        ring.append(vertex(
            point(x, ss, z),
            smooth(-0.08, 0.81, -sa),
            0.0,
            dirt,
            yarn,
            fold_values,
            (abs(ca) * 0.35, 1.0 if ri >= 10 else 0.0, 0.0),
            region
        ))

    if rings:
        bridge(rings[-1], ring, material)

    rings.append(ring)

disc_center = vertex(point(2.6, 2.55, 51.2))
fan(rings[0], disc_center, 2)


# -------------------------------------------------------------------------
# Anatomical palm, metacarpal arch and interdigital webbing.
# -------------------------------------------------------------------------

edges_x = [-60.0, -29.2, 2.9, 33.1, 60.0]
edges_s = [145.0, 153.0, 152.0, 145.0, 135.5]

finger_z = [58.8, 61.5, 58.0, 51.8]
finger_width = [14.75, 15.28, 14.23, 12.56]
finger_depth = [15.42, 15.83, 14.92, 13.20]

finger_x = [
    0.5 * (edges_x[i] + edges_x[i + 1]) for i in range(4)
]

finger_s = [
    0.5 * (edges_s[i] + edges_s[i + 1]) for i in range(4)
]


def finger_angle(k):
    return PI - (k + 1.5) * TAU / 18.0


def cross_coordinate(j):
    if 0 <= j <= 24:
        return float(j), 1.0

    if 27 <= j <= 51:
        return float(51 - j), -1.0

    if j in (25, 26):
        return 24.0, (1.0 if j == 25 else -1.0) / 3.0

    return 0.0, (-1.0 if j == 52 else 1.0) / 3.0


def root_sample(j):
    q, side = cross_coordinate(j)
    f = min(3, int(q // 6))
    k = q - 6.0 * f

    a = finger_angle(k)
    t = 0.5 * (cos(a) / cos(PI / 6.0) + 1.0)

    x = lerp(edges_x[f], edges_x[f + 1], t)
    ss = lerp(edges_s[f], edges_s[f + 1], t)

    height = finger_z[f]

    if k < 1.5 and f > 0:
        height = lerp(
            0.5 * (finger_z[f - 1] + finger_z[f]),
            height,
            smooth(0.0, 1.5, k)
        )

    if k > 4.5 and f < 3:
        height = lerp(
            height,
            0.5 * (finger_z[f] + finger_z[f + 1]),
            smooth(4.5, 6.0, k)
        )

    depth = finger_depth[f]
    arc = abs(sin(a)) ** 0.89

    if k == 0.0 or k == 6.0:
        boundary = f if k == 0.0 else f + 1

        if 0 < boundary < 4:
            depth = 0.5 * (
                finger_depth[boundary - 1]
                + finger_depth[boundary]
            )
            arc = 0.45
        else:
            x += 1.7 if boundary == 0 else -1.7

    if abs(side) < 0.9:
        x = -60.0 if q == 0.0 else 60.0
        arc = 0.53

    z = height + depth * arc * side

    ss -= 3.35 * side * arc
    ss += 0.49 * sin(q * 0.69 + 0.2)

    return point(x, ss, z)


root_positions = [root_sample(j) for j in range(N)]


def palm_form(j, s):
    a = wrist_angle(j)
    ca, sa = cos(a), sin(a)

    q, side = cross_coordinate(j)
    t = q / 24.0

    curve = 0.52 * (-cos(PI * t)) + 0.48 * (2.0 * t - 1.0)
    curve *= 0.952

    if abs(side) < 0.9:
        curve = -1.0 if q == 0.0 else 1.0

    blend = smooth(43.0, 109.0, s)

    xn = lerp(ca, curve, blend)
    zn = max(0.0, 1.0 - curve * curve) ** 0.431

    if abs(side) < 0.9:
        zn = 0.117

    zn *= 1.0 if side > 0.0 else -1.0
    zn = lerp(sa, zn, blend)

    rx = 40.4 + 19.6 * smooth(43.0, 115.0, s)
    xc = 1.65 * (1.0 - smooth(43.0, 110.0, s))
    zc = 53.5 + 3.8 * smooth(48.0, 110.0, s)
    depth = 26.1 - 1.65 * smooth(44.0, 110.0, s)

    x = xc + rx * xn
    z = zc + depth * zn

    z += (-2.7 * xn - 2.15 * xn * xn) * blend

    anatomy = smooth(46.0, 100.0, s)

    if side > 0.0:
        tendons = 0.0

        for i in range(4):
            path = finger_x[i] * (
                0.49 + 0.51 * smooth(43.0, 115.0, s)
            )
            path += 1.6 * sin(0.032 * s + i)
            tendons += gauss(x, path, 6.7 + i * 0.37)

        z += anatomy * abs(zn) * (
            2.25 * tendons
            - 0.90
            + 0.47 * sin(0.070 * s + 0.068 * x)
        )

        z += 0.61 * gauss(x, -24.0, 13.0) * gauss(s, 76.0, 24.0)

        z += (
            0.35 * sin(0.082 * s + 0.116 * x + 0.8)
            + 0.21 * cos(0.153 * s - 0.053 * x)
        ) * abs(zn) * anatomy

    else:
        thenar = gauss(x, -27.0, 19.7) * gauss(s, 88.0, 34.0)
        hypothenar = gauss(x, 34.0, 17.7) * gauss(s, 93.0, 36.0)
        hollow = gauss(x, 3.0, 22.0) * gauss(s, 102.0, 34.0)

        z += (
            -6.7 * thenar
            - 5.1 * hypothenar
            + 4.6 * hollow
        ) * abs(zn)

        z += 1.15 * gauss(s, 80.0 - 0.39 * x, 5.8) * abs(zn)

    slack = (
        0.31 * sin(3.0 * a + 0.056 * s)
        + 0.18 * sin(5.0 * a - 0.117 * s)
    )

    x += slack * ca
    z += slack * sa

    ss = s + 0.52 * sin(3.0 * a + 0.042 * s)

    return point(x, ss, z)


opening_columns = [48, 49, 50, 51, 52, 53, 0, 1]
opening_edges = set(opening_columns[:-1])

palm_rows = {}

for s in (44.0, 48.0, 52.0, 56.0, 67.0, 79.0, 91.0, 103.0, 115.0):
    ring = []

    for j in range(N):
        a = wrist_angle(j)
        ca, sa = cos(a), sin(a)

        p = palm_form(j, s)

        grip = smooth(
            -0.39, 0.72,
            -sa + 0.075 * sin(0.097 * s + 3.0 * a)
        )

        cuff_zone = 1.0 - smooth(38.0, 78.0, s)

        dirt = (
            0.035
            + cuff_zone * (
                0.17 + 0.071 * sin(2.0 * a + 0.08 * s)
            )
            + 0.114 * gauss(s, 80.0 - 0.36 * p.x, 7.7) * grip
        )

        wrist_mask = (
            smooth(0.13, 0.68, abs(sa))
            * (1.0 - smooth(57.0, 77.0, s))
        )

        wrist_pattern = wrist_back if sa >= 0.0 else wrist_inside

        fold_values, amount = evaluate_folds(
            wrist_pattern,
            p.x, -p.y,
            wrist_mask,
            geometry_gain=1.17
        )

        p.x += ca * amount
        p.z += sa * amount

        region = 1 if sa >= 0.0 else 2

        if s >= 79.0:
            fold_values = EMPTY_FOLDS
            region = 0

        if 56.0 < s < 115.0 and j in opening_columns[1:-1]:
            ring.append(None)
        else:
            ring.append(vertex(
                p,
                grip,
                0.014,
                dirt,
                folds=fold_values,
                surface=(
                    0.39 * abs(ca) ** 2,
                    cuff_zone,
                    0.0
                ),
                region=region
            ))

    bridge(
        rings[-1], ring, 0,
        opening_edges if s > 56.0 else None
    )

    rings.append(ring)
    palm_rows[s] = ring


knuckle_rows = []


def knuckle_fold_sample(j, t, force_finger=None):
    q, side = cross_coordinate(j)

    f = (
        min(3, int(q // 6))
        if force_finger is None else force_finger
    )

    local = q - 6.0 * f
    lobe = sin(PI * local / 6.0) ** 2

    base = palm_form(j, 115.0)
    target = root_positions[j]

    span = max(16.0, -target.y + base.y)

    local_x = (
        cos(finger_angle(local))
        * finger_width[f] / cos(PI / 6.0)
    )

    center_t = [0.46, 0.42, 0.48, 0.44][f]
    along = (t - center_t) * span

    inside = side < 0.0

    mask = (
        smooth(0.02, 0.55, lobe)
        * smooth(0.0, 0.27, t)
        * (1.0 - smooth(0.73, 1.0, t))
        * smooth(0.34, 0.92, abs(side))
    )

    fields, amount = evaluate_folds(
        finger_patterns[(f, 0, inside)],
        local_x,
        along,
        mask,
        1.0,
        0.74 if not inside else 0.91
    )

    return fields, amount, 10 + 2 * f + int(inside)


# Continue the correct local coordinates into the inactive row behind
# the knuckles, eliminating the previous narrow transverse artifacts.

for j, index in enumerate(palm_rows[115.0]):
    fields, unused_amount, region = knuckle_fold_sample(j, 0.0)

    for k in range(5):
        fold_fields[k][index] = Vector(fields[k])

    fold_regions[index] = region


for t in (0.285, 0.455, 0.595, 0.775, 1.0):
    ring = []

    for j in range(N):
        q, side = cross_coordinate(j)
        f = min(3, int(q // 6))
        local = q - 6.0 * f

        base = palm_form(j, 115.0)
        target = root_positions[j]

        p = base.lerp(target, t)

        lobe = sin(PI * local / 6.0) ** 2
        dorsal = max(0.0, side)
        palmar = max(0.0, -side)

        crest = gauss(t, 0.36 + 0.026 * sin(f * 2.1), 0.285)
        attenuation = 1.0 - smooth(0.77, 1.0, t)

        p.z += (
            (1.15 + 2.71 * lobe) * dorsal
            - (1.37 + 1.36 * lobe) * palmar
        ) * crest * attenuation

        p.x += 0.61 * sin(0.72 * q + 0.30) * sin(PI * t) * abs(side)
        p.y += 0.77 * sin(0.57 * q + 0.38) * sin(PI * t)

        fold_values, bunch, region = knuckle_fold_sample(j, t)

        p.z += side * bunch

        grip = smooth(-0.36, 0.73, -side)

        dirt = (
            0.038
            + 0.21 * (1.0 - lobe) * t
            + 0.025 * sin(local + f * 1.7)
        )

        ring.append(vertex(
            p,
            grip,
            0.055 * lobe,
            dirt,
            folds=fold_values,
            surface=(
                0.46 * (1.0 - lobe) * t,
                0.0,
                0.0
            ),
            region=region
        ))

    bridge(rings[-1], ring)
    rings.append(ring)
    knuckle_rows.append(ring)


palm_root = rings[-1]
webs = {}

for i in range(1, 4):
    upper = palm_root[6 * i]
    lower = palm_root[51 - 6 * i]

    web = []

    for k in (1, 2):
        t = k / 3.0

        p = verts[upper].lerp(verts[lower], t)
        p.y -= 2.27 * sin(PI * t)
        p.x += 0.27 * sin(2.0 * i + t)

        index = vertex(
            p, t, 0.0, 0.38,
            surface=(0.86, 0.0, 0.0)
        )

        web.append(index)
        soften(index, 0.27)

    webs[i] = web
    soften(upper, 0.22)
    soften(lower, 0.22)


# -------------------------------------------------------------------------
# Independently articulated fingers and asymmetric contact pads.
# -------------------------------------------------------------------------

finger_specs = [
    (100.4, 0.415, 0.708, 4.2, 23.0, 41.5, -6.3, 1.6, -0.130, 0.50),
    (109.4, 0.423, 0.715, 6.5, 29.0, 47.5, -1.2, 0.3, -0.042, 2.10),
    (103.2, 0.411, 0.703, 9.0, 34.0, 52.0, 3.2, -3.0, 0.095, 4.35),
    (83.5, 0.404, 0.693, 11.0, 38.0, 56.0, 6.3, -4.3, 0.190, 5.70),
]

pad_specs = [
    (-0.31, 0.881, 0.58, 0.125, 0.98, 0.24, 0.961, 0.62),
    (0.19, 0.846, 0.74, 0.146, 0.86, -0.50, 0.927, 0.79),
    (0.37, 0.919, 0.54, 0.108, 0.91, -0.14, 0.805, 0.57),
    (-0.24, 0.823, 0.66, 0.135, 0.71, 0.32, 0.949, 0.46),
]


def finger_frame_function(fi):
    length, pf, df, a0, a1, a2, spread, hook, roll, phase = finger_specs[fi]

    pip = pf * length
    dip = df * length

    def angle(u):
        return math.radians(
            a0
            + (a1 - a0) * smooth(pip - 10.4, pip + 10.4, u)
            + (a2 - a1) * smooth(dip - 8.0, dip + 8.0, u)
        )

    def center(u):
        du = u / 48.0
        ds = 0.0
        dz = 0.0

        for i in range(48):
            a = angle((i + 0.5) * du)
            ds += cos(a) * du
            dz -= sin(a) * du

        v = u / length

        dx = spread * (
            0.25 * v + 0.75 * smooth(0.0, 1.0, v)
        )

        dx += hook * smooth(0.48, 1.0, v)
        dx += 0.42 * sin(phase) * sin(PI * v)

        return point(
            finger_x[fi] + dx,
            finger_s[fi] + ds,
            finger_z[fi] + dz
        )

    def frame(u):
        c = center(u)
        tangent = (center(u + 0.10) - center(u - 0.10)).normalized()

        horizontal = Vector((1.0, 0.0, 0.0))

        horizontal = (
            horizontal - tangent * horizontal.dot(tangent)
        ).normalized()

        vertical = tangent.cross(horizontal).normalized()

        twist = roll * (0.32 + 0.68 * smooth(0.0, length, u))

        h = horizontal * cos(twist) + vertical * sin(twist)
        z = vertical * cos(twist) - horizontal * sin(twist)

        return c, h, z, tangent

    return frame


finger_loops = []

for fi, spec in enumerate(finger_specs):
    length, pf, df, a0, a1, a2, spread, hook, roll, phase = spec

    pip = pf * length
    dip = df * length

    radius = finger_width[fi]
    depth = finger_depth[fi]

    cap_length = radius * 1.10
    cap_start = length - cap_length

    root = [palm_root[6 * fi + k] for k in range(7)]

    if fi == 3:
        root.extend((palm_root[25], palm_root[26]))
    else:
        root.extend(webs[fi + 1])

    root.extend(
        palm_root[51 - 6 * (fi + 1) + k]
        for k in range(7)
    )

    if fi == 0:
        root.extend((palm_root[52], palm_root[53]))
    else:
        root.extend(reversed(webs[fi]))

    assert len(root) == 18

    sections = sorted([
        4.7,
        length * 0.125,
        length * 0.223,
        pip - 10.0,
        pip - 7.1,
        pip - 4.3,
        pip - 1.7,
        pip + 1.1,
        pip + 4.2,
        pip + 7.5,
        pip + 10.7,
        (pip + dip) * 0.50,
        dip - 8.3,
        dip - 5.3,
        dip - 2.4,
        dip + 0.6,
        dip + 3.7,
        dip + 6.4,
        (dip + 6.4 + cap_start) * 0.5,
        cap_start,
        length - cap_length * 0.722,
        length - cap_length * 0.472,
        length - cap_length * 0.261,
        length - cap_length * 0.110,
        length - cap_length * 0.026,
    ])

    frame = finger_frame_function(fi)
    c0, h0, z0, t0 = frame(0.0)

    previous = root
    loops = [root]

    px, pv, pw, pl, pa, sx, sv, secondary = pad_specs[fi]

    for section_index, u in enumerate(sections):
        c, horizontal, vertical, tangent = frame(u)

        v = u / length
        ring = []

        cap_t = clamp((u - cap_start) / cap_length)
        cap_power = [2.24, 2.15, 2.31, 2.17][fi]

        cap = max(
            0.0, 1.0 - cap_t ** cap_power
        ) ** (1.0 / cap_power)

        width_profile = (
            0.985
            - 0.083 * smooth(0.04, 0.34, v)
            + 0.066 * gauss(u, pip, 11.6)
            - 0.041 * smooth(pip + 2.0, dip - 6.0, u)
            + 0.041 * gauss(u, dip, 8.9)
            - 0.032 * smooth(dip + 4.0, cap_start + 2.0, u)
        )

        depth_profile = (
            0.993
            - 0.120 * smooth(0.05, 0.34, v)
            + 0.080 * gauss(u, pip, 11.1)
            - 0.055 * smooth(pip + 3.0, dip - 7.0, u)
            + 0.046 * gauss(u, dip, 8.5)
            + 0.013 * smooth(dip, cap_start, u)
        )

        for k in range(18):
            a = finger_angle(k)
            ca, sa = cos(a), sin(a)

            dorsal = max(0.0, sa)
            pad = max(0.0, -sa)
            side = abs(ca)

            distal = smooth(dip + 1.0, cap_start + 3.0, u)

            xx = spow(ca, 0.845 - 0.055 * distal)
            zz = spow(sa, 0.845 - 0.105 * distal)

            joint = 1 if u <= (pip + dip) * 0.5 else 2
            joint_center = pip if joint == 1 else dip

            inside = sa < 0.0

            transverse = ca * radius * (
                0.95 if joint == 1 else 0.86
            )

            along = u - joint_center

            fold_mask = (
                smooth(0.20, 0.71, abs(sa))
                * smooth(5.0, 16.0, u)
                * (1.0 - smooth(9.0, 14.8, abs(along)))
            )

            fold_mask *= 1.04 if inside else 0.93

            fold_values, bunch = evaluate_folds(
                finger_patterns[(fi, joint, inside)],
                transverse,
                along,
                fold_mask,
                -1.0 if joint == 1 else 1.0,
                1.26 if inside else 0.94
            )

            loose_fabric = (
                0.26 * sin(3.0 * a + 0.115 * u + phase)
                + 0.15 * cos(5.0 * a - 0.087 * u)
                + 0.10 * sin(2.0 * a - 0.164 * u + phase)
            ) * (1.0 - smooth(0.76, 1.0, v))

            hw = radius * width_profile + 0.55 * bunch + loose_fabric
            hd = depth * depth_profile + bunch + loose_fabric

            hd += 1.02 * dorsal ** 2 * gauss(u, pip, 8.0)
            hd += 0.63 * dorsal ** 2 * gauss(u, dip, 6.5)

            hd += pad ** 2 * (
                1.15 * gauss(u, pip * 0.57, 13.5)
                + 1.05 * gauss(u, (pip + dip) * 0.51, 10.0)
                + 1.57 * gauss(u, cap_start + 1.8, 10.0)
            )

            hd -= (
                1.12 * dorsal ** 3
                * smooth(dip + 1.0, cap_start + 1.0, u)
            )

            flatten = [1.32, 1.09, 1.24, 0.91][fi]

            hd -= (
                flatten
                * pad ** 3.2
                * distal
                * (0.93 + 0.12 * sin(phase + 3.0 * a))
            )

            hw += (
                0.40 * pad * distal
                + 0.29 * distal * sin(a + phase)
            )

            local_x = xx * hw * cap
            local_z = zz * hd * cap

            local_z -= 0.95 * smooth(0.72, 1.0, v)
            local_x += 0.54 * sin(phase + 1.2) * smooth(0.56, 1.0, v)

            local_x += (
                0.37 * sin(phase + 0.91)
                * cap * distal * pad
            )

            tip_bias = (
                0.62 * ca * sin(phase + 0.31)
                - 0.41 * sa
                + 0.18 * sin(2.0 * a + phase)
            ) * cap * smooth(0.77, 0.99, v)

            p = (
                c
                + horizontal * local_x
                + vertical * local_z
                + tangent * tip_bias
            )

            if u < 19.0:
                ideal_root = (
                    c0
                    + h0 * (spow(ca, 0.845) * radius)
                    + z0 * (spow(sa, 0.845) * depth)
                )

                p += (
                    verts[root[k]] - ideal_root
                ) * (1.0 - smooth(0.0, 18.5, u))

            side_grime = (
                side ** 2.3
                * (0.65 + 0.20 * sin(phase + 0.072 * u + 2.0 * a))
                * (1.0 - 0.56 * smooth(0.72, 1.0, v))
            )

            dirt = (
                0.029
                + 0.17 * side_grime
                + 0.19 * gauss(u, 0.0, 9.3) * side
            )

            grip = smooth(
                -0.39, 0.75,
                -sa + 0.087 * sin(0.103 * u + phase + 2.0 * a)
            )

            main_contact = (
                pa
                * gauss(ca, px + 0.09 * sin(phase + v * 9.0), pw)
                * gauss(v, pv + 0.038 * ca, pl)
            )

            second_contact = (
                secondary
                * gauss(ca, sx, 0.39)
                * gauss(v, sv - 0.033 * ca, 0.079)
            )

            edge_rub = (
                [0.37, 0.26, 0.33, 0.22][fi]
                * gauss(v, [0.925, 0.872, 0.955, 0.893][fi], 0.084)
                * gauss(ca, [-0.77, 0.74, 0.82, -0.66][fi], 0.36)
                * smooth(-0.64, 0.49, -sa + 0.19)
            )

            wear = (
                max(main_contact, second_contact)
                * smooth(-0.25, 0.72, -sa)
                + 0.15 * gauss(v, 0.959, 0.066)
                * smooth(-0.3, 0.76, -sa + 0.42 * ca)
                + edge_rub
                + 0.071 * gauss(u, pip, 8.6) * dorsal
                + 0.048 * gauss(u, dip, 6.7) * dorsal
                + 0.052 * side_grime
            )

            region = 30 + fi * 4 + (joint - 1) * 2 + int(inside)

            index = vertex(
                p,
                grip,
                wear,
                dirt,
                folds=fold_values,
                surface=(side_grime, 0.0, distal),
                region=region
            )

            ring.append(index)

            if section_index == 0:
                soften(index, 0.095)

        bridge(previous, ring)
        previous = ring
        loops.append(ring)

    c, horizontal, vertical, tangent = frame(length)

    end = (
        c
        - vertical * 0.95
        + horizontal * (0.54 * sin(phase + 1.2))
    )

    tip = vertex(
        end,
        [0.68, 0.56, 0.71, 0.61][fi],
        [0.43, 0.32, 0.51, 0.24][fi],
        0.031,
        surface=(0.11, 0.0, 1.0)
    )

    fan(previous, tip)
    finger_loops.append(loops)


# -------------------------------------------------------------------------
# Opposed thumb, continuous with the radial palm opening.
# -------------------------------------------------------------------------

thumb_boundary = []
thumb_s = [56.0, 67.0, 79.0, 91.0, 103.0, 115.0]

for s in thumb_s:
    thumb_boundary.append(palm_rows[s][1])

for j in reversed(opening_columns[:-1]):
    thumb_boundary.append(palm_rows[115.0][j])

for s in reversed(thumb_s[:-1]):
    thumb_boundary.append(palm_rows[s][48])

for j in opening_columns[1:-1]:
    thumb_boundary.append(palm_rows[56.0][j])

assert len(thumb_boundary) == 24
assert len(set(thumb_boundary)) == 24

for index in thumb_boundary:
    soften(index, 0.38)

    for lane in range(5):
        fold_fields[lane][index].z *= 0.20


thumb_a = [
    point(-59.5, 88.0, 67.1),
    point(-60.5, 106.0, 61.9),
    point(-61.8, 116.7, 47.7),
    point(-55.3, 108.0, 32.6),
    point(-50.1, 86.8, 24.7),
    point(-51.2, 68.5, 28.9),
    point(-59.9, 65.3, 44.7),
    point(-61.6, 73.8, 59.7),
]

thumb_b = [
    point(-72.8, 104.5, 63.5),
    point(-66.7, 114.9, 58.6),
    point(-64.7, 120.0, 44.8),
    point(-61.8, 111.9, 29.0),
    point(-64.8, 95.9, 22.4),
    point(-75.9, 83.5, 27.6),
    point(-83.3, 84.5, 43.7),
    point(-81.4, 92.6, 58.4),
]

thumb_length = 70.0
thumb_ip = 35.8
thumb_origin = point(-81.0, 115.5, 40.8)


def thumb_direction(u):
    az = math.radians(
        59.0
        + 20.8 * smooth(0.0, 34.0, u)
        + 25.5 * smooth(27.0, 50.0, u)
    )

    depression = math.radians(
        18.5
        + 8.4 * smooth(3.0, 33.0, u)
        - 4.5 * smooth(35.0, 56.0, u)
    )

    return Vector((
        -cos(az) * cos(depression),
        -sin(az) * cos(depression),
        -sin(depression)
    ))


def thumb_frame(u):
    c = thumb_origin.copy()
    du = u / 48.0

    for i in range(48):
        c += thumb_direction((i + 0.5) * du) * du

    tangent = thumb_direction(u).normalized()

    horizontal = Vector((
        -tangent.y, tangent.x, 0.0
    )).normalized()

    vertical = tangent.cross(horizontal).normalized()

    return c, horizontal, vertical, tangent


def thumb_theta(j):
    return PI * 0.5 - (j - 2.5) * TAU / 24.0


def thumb_grip(j, u):
    a = thumb_theta(j)
    roll = 0.55 + 0.57 * smooth(0.0, 52.0, u)

    return smooth(
        -0.37, 0.77,
        -sin(a) * cos(roll)
        + cos(a) * sin(roll)
        + 0.064 * sin(3.0 * a + 0.107 * u)
    )


thumb_previous = thumb_boundary
thumb_loops = []

for stage in range(3):
    ring = []

    for j in range(24):
        t = (j - 2.5) / 3.0

        pa = periodic_curve(thumb_a, t)
        pb = periodic_curve(thumb_b, t)

        if stage == 0:
            p = verts[thumb_boundary[j]].lerp(pa, 0.57)
            p.x -= 0.51
        elif stage == 1:
            p = pa
        else:
            p = pb

        a = thumb_theta(j)

        web = gauss(cos(a), 1.0, 0.31)
        grip = thumb_grip(j, 0.0)

        web_x = (j - 8.5) * 5.0
        web_along = [-9.5, -1.2, 7.3][stage]

        web_mask = (
            (1.0 - smooth(14.0, 28.0, abs(web_x)))
            * [0.71, 1.0, 0.84][stage]
        )

        fold_values, bunch = evaluate_folds(
            thumb_web_pattern,
            web_x,
            web_along,
            web_mask,
            1.0,
            1.20
        )

        p.x += cos(a) * bunch * 0.65
        p.z += sin(a) * bunch
        p.y -= cos(a) * bunch * 0.51

        dirt = (
            0.068
            + 0.19 * web
            + 0.048 * sin(2.0 * a + 0.71 * stage)
        )

        index = vertex(
            p,
            grip,
            0.018,
            dirt,
            folds=fold_values,
            surface=(
                0.28 + 0.37 * web,
                0.19 if stage == 0 else 0.0,
                0.0
            ),
            region=60
        )

        soften(index, 0.33 if stage < 2 else 0.19)
        ring.append(index)

    bridge(thumb_previous, ring)
    thumb_previous = ring
    thumb_loops.append(ring)


thumb_sections = [
    0.0, 3.0, 6.1, 9.4, 13.8, 19.0, 24.0, 27.4,
    30.8, 33.1, 35.4, 37.8, 40.5, 43.8, 48.0, 51.8,
    54.0, 57.0, 60.0, 62.5, 65.3, 67.4, 68.9, 69.7,
]

for u in thumb_sections:
    c, horizontal, vertical, tangent = thumb_frame(u)

    ring = []

    cap_t = clamp((u - 54.0) / 16.0)
    cap = max(0.0, 1.0 - cap_t ** 2.23) ** (1.0 / 2.23)

    distal = smooth(39.0, 55.0, u)

    for j in range(24):
        a = thumb_theta(j)
        ca, sa = cos(a), sin(a)

        grip = thumb_grip(j, u)

        roll = 0.55 + 0.57 * smooth(0.0, 52.0, u)

        pad_direction = -sin(a - roll)
        transverse_direction = cos(a - roll)

        inside = pad_direction > 0.0
        joint = 0 if u < 20.0 else 1

        joint_center = 6.4 if joint == 0 else thumb_ip
        along = u - joint_center

        transverse = transverse_direction * (
            16.0 if joint == 0 else 14.8
        )

        mask = (
            smooth(0.22, 0.72, abs(pad_direction))
            * (1.0 - smooth(9.0, 14.0, abs(along)))
            * smooth(-1.5, 4.0, u)
        )

        fold_values, bunch = evaluate_folds(
            thumb_patterns[(joint, inside)],
            transverse,
            along,
            mask,
            -1.0 if joint == 0 else 1.0,
            1.21 if inside else 0.94
        )

        width = (
            18.5
            - 3.2 * smooth(0.0, 26.0, u)
            + 0.85 * gauss(u, thumb_ip, 9.2)
            - 0.97 * smooth(39.0, 56.0, u)
            + bunch * 0.72
        )

        depth = (
            18.1
            - 3.0 * smooth(0.0, 26.0, u)
            + 0.98 * gauss(u, thumb_ip, 8.8)
            - 0.88 * smooth(39.0, 56.0, u)
            + bunch
        )

        exponent = 0.875 - 0.078 * distal

        local_x = spow(ca, exponent) * width
        local_z = spow(sa, exponent) * depth

        pad = grip * gauss(u, 51.0, 12.0)

        local_x += 1.30 * pad
        local_z -= 0.88 * pad

        local_x -= 0.80 * (1.0 - grip) * gauss(u, 52.0, 10.0)

        flatten = (
            1.33
            * max(0.0, pad_direction) ** 3.1
            * distal
        )

        local_x -= sin(roll) * flatten
        local_z += cos(roll) * flatten

        detail = (
            0.28 * sin(3.0 * a + u * 0.118)
            + 0.14 * cos(5.0 * a - u * 0.085)
        )

        local_x += detail * ca
        local_z += detail * sa

        p = (
            c
            + horizontal * (local_x * cap)
            + vertical * (local_z * cap)
        )

        p += horizontal * (0.68 * smooth(45.0, 70.0, u))
        p -= vertical * (0.55 * smooth(45.0, 70.0, u))

        p += tangent * (
            (0.56 * sa - 0.29 * ca + 0.19 * sin(2.0 * a))
            * distal * cap
        )

        wear = (
            0.031
            + 0.92 * gauss(transverse_direction, -0.24, 0.61)
            * gauss(u, 57.0 + 3.0 * transverse_direction, 10.4)
            * grip
            + 0.54 * gauss(transverse_direction, 0.47, 0.35)
            * gauss(u, 63.4, 6.7)
            * grip
            + 0.095 * gauss(u, thumb_ip, 8.4)
            * (1.0 - grip)
            + 0.25 * gauss(u, 61.0, 7.3)
            * gauss(transverse_direction, -0.70, 0.36)
        )

        side_grime = (
            abs(transverse_direction) ** 2.1
            * (0.66 + 0.19 * sin(a + u * 0.083))
            * (1.0 - 0.54 * distal)
        )

        dirt = (
            0.044
            + 0.17 * side_grime
            + 0.096 * gauss(u, 0.0, 6.8)
        )

        ring.append(vertex(
            p,
            grip,
            wear,
            dirt,
            folds=fold_values,
            surface=(side_grime, 0.0, distal),
            region=70 + joint * 2 + int(inside)
        ))

    bridge(thumb_previous, ring)
    thumb_previous = ring
    thumb_loops.append(ring)


c, horizontal, vertical, tangent = thumb_frame(thumb_length)

thumb_tip = vertex(
    c + horizontal * 0.68 - vertical * 0.55,
    0.69,
    0.38,
    0.03,
    surface=(0.12, 0.0, 1.0)
)

fan(thumb_previous, thumb_tip)


# -------------------------------------------------------------------------
# Seven irregular material-only flakes.
# -------------------------------------------------------------------------

scale_sites = [
    (palm_rows[91.0][13], 2.76, 0.63, 0.36, 1, 0.37),
    (knuckle_rows[1][16], 2.30, 0.55, -0.54, 2, 0.48),
    (palm_rows[103.0][38], 2.93, 0.71, 1.25, 0, 0.48),
    (finger_loops[0][15][12], 2.39, 0.62, -0.32, 0, 0.49),
    (finger_loops[1][10][11], 2.74, 0.71, 0.82, 1, 0.39),
    (finger_loops[2][18][4], 1.97, 0.56, 1.73, 2, 0.43),
    (thumb_loops[12][8], 2.51, 0.65, 0.52, 0, 0.46),
]


# -------------------------------------------------------------------------
# Local relaxation of branch transitions.
# -------------------------------------------------------------------------

neighbors = [set() for _ in verts]

for polygon in faces:
    for k, index in enumerate(polygon):
        other = polygon[(k + 1) % len(polygon)]
        neighbors[index].add(other)
        neighbors[other].add(index)

for iteration in range(3):
    revised = {}

    for index, weight in relax.items():
        adjacent = neighbors[index]

        if not adjacent:
            continue

        average = sum(
            (verts[i] for i in adjacent),
            Vector((0.0, 0.0, 0.0))
        ) / len(adjacent)

        revised[index] = verts[index].lerp(
            average,
            weight * (0.93 if iteration == 0 else 0.62)
        )

    for index, p in revised.items():
        verts[index] = p


reference = [
    palm_rows[115.0][25],
    palm_rows[115.0][26],
    palm_rows[115.0][52],
    palm_rows[115.0][53],
]

for row in knuckle_rows:
    reference.extend((row[25], row[26], row[52], row[53]))

kn_min = min(verts[i].x for i in reference)
kn_max = max(verts[i].x for i in reference)

x_factor = 120.0 / (kn_max - kn_min)

for p in verts:
    p.x *= x_factor

xmin = min(p.x for p in verts)
xmax = max(p.x for p in verts)
ymin = min(p.y for p in verts)
ymax = max(p.y for p in verts)
zmin = min(p.z for p in verts)

cx = 0.5 * (xmin + xmax)
cy = 0.5 * (ymin + ymax)
y_factor = 250.0 / (ymax - ymin)

for p in verts:
    p.x -= cx
    p.y = (p.y - cy) * y_factor
    p.z -= zmin


mesh = bpy.data.meshes.new("WorkGlove")

mesh.from_pydata(
    [tuple(p * 0.001) for p in verts],
    [],
    faces
)

mesh.update()

obj = bpy.data.objects.new("WorkGlove", mesh)
bpy.context.scene.collection.objects.link(obj)


# -------------------------------------------------------------------------
# Procedural material graph helpers.
# -------------------------------------------------------------------------

class Graph:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links

        self.nodes.clear()

        self.out = self.nodes.new("ShaderNodeOutputMaterial")
        self.bsdf = self.nodes.new("ShaderNodeBsdfPrincipled")

        self.bsdf.inputs["Metallic"].default_value = 0.0

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.out.inputs["Surface"]
        )

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        n.label = label
        return n

    def feed(self, socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)

        elif isinstance(value, (tuple, list, Vector)):
            values = tuple(value)

            if socket.type == 'RGBA' and len(values) == 3:
                values = (*values, 1.0)

            socket.default_value = values

        else:
            self.links.new(value, socket)

    def attr(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_name = name
        return n.outputs["Vector"]

    def separate(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.feed(n.inputs[0], vector)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def math(self, operation, a, b=None, clamp_result=False):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp_result

        self.feed(n.inputs[0], a)

        if b is not None:
            self.feed(n.inputs[1], b)

        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def saturate(self, a):
        return self.math('MULTIPLY', a, 1.0, True)

    def inverse(self, a):
        return self.sub(1.0, a)

    def vector(self, operation, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation

        self.feed(n.inputs[0], a)

        if b is not None:
            if operation == 'SCALE':
                self.feed(n.inputs["Scale"], b)
            else:
                self.feed(n.inputs[1], b)

        if operation in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE'):
            return n.outputs["Value"]

        return n.outputs["Vector"]

    def noise(
        self, v, frequency, detail=3.0,
        roughness=0.62, distortion=0.0, label=""
    ):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'

        self.feed(n.inputs["Vector"], v)

        n.inputs["Scale"].default_value = frequency
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion

        return n.outputs["Fac"], n.outputs["Color"]

    def ramp(
        self, value, low, high,
        out_low=0.0, out_high=1.0, label=""
    ):
        n = self.node("ShaderNodeMapRange", label)

        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True

        self.feed(n.inputs["Value"], value)

        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = out_low
        n.inputs["To Max"].default_value = out_high

        return n.outputs["Result"]

    def mix(self, factor, a, b, label=""):
        n = self.node("ShaderNodeMix", label)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True

        self.feed(n.inputs[0], factor)
        self.feed(n.inputs[6], a)
        self.feed(n.inputs[7], b)

        return n.outputs[2]

    def blend(self, factor, a, b):
        return self.add(a, self.mul(factor, self.sub(b, a)))

    def bump(self, height, strength, distance, normal=None, label=""):
        n = self.node("ShaderNodeBump", label)

        self.feed(n.inputs["Height"], height)
        self.feed(n.inputs["Strength"], strength)

        n.inputs["Distance"].default_value = distance

        if normal is not None:
            self.feed(n.inputs["Normal"], normal)

        return n.outputs["Normal"]

    def finish(self, color, roughness, normal=None):
        self.feed(self.bsdf.inputs["Base Color"], color)
        self.feed(self.bsdf.inputs["Roughness"], roughness)

        if normal is not None:
            self.feed(self.bsdf.inputs["Normal"], normal)

        levels = {}

        def visit(node, level):
            if levels.get(node, -1) >= level:
                return

            levels[node] = level

            for socket in node.inputs:
                for link in socket.links:
                    visit(link.from_node, level + 1)

        visit(self.out, 0)

        offsets = {}

        for n, level in sorted(levels.items(), key=lambda x: x[1]):
            row = offsets.get(level, 0)
            n.location = (1800 - 235 * level, 260 - 260 * row)
            offsets[level] = row + 1

        self.bsdf.location = (1450, 260)
        self.out.location = (1800, 260)


pvc = Graph(
    "WorkGlove | Weathered orange dipped PVC",
    (0.649, 0.102, 0.009)
)

knit = Graph(
    "WorkGlove | Stained pale yellow knit",
    (0.61, 0.48, 0.19)
)

closure = Graph(
    "WorkGlove | Dark cuff closure",
    (0.017, 0.013, 0.009)
)

mesh.materials.append(pvc.mat)
mesh.materials.append(knit.mat)
mesh.materials.append(closure.mat)

for polygon, mat in zip(mesh.polygons, materials):
    polygon.material_index = mat
    polygon.use_smooth = True


# -------------------------------------------------------------------------
# Outward normals, manifold verification and flake tangent frames.
# -------------------------------------------------------------------------

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if bm.calc_volume(signed=True) < 0.0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()

assert all(e.is_manifold for e in bm.edges)
assert all(e.is_contiguous for e in bm.edges)
assert all(len(v.link_faces) > 0 for v in bm.verts)
assert bm.calc_volume(signed=True) > 0.0

visited = set()
pending = [bm.verts[0]]

while pending:
    v = pending.pop()

    if v in visited:
        continue

    visited.add(v)

    for edge in v.link_edges:
        other = edge.other_vert(v)

        if other not in visited:
            pending.append(other)

assert len(visited) == len(bm.verts)

scale_frames = []

for index, radius, aspect, rotation, torn, opacity in scale_sites:
    v = bm.verts[index]
    normal = v.normal.normalized()

    guide = Vector((0.0, 1.0, 0.0))

    if abs(guide.dot(normal)) > 0.90:
        guide = Vector((1.0, 0.0, 0.0))

    tangent = (guide - normal * guide.dot(normal)).normalized()
    bitangent = normal.cross(tangent).normalized()

    axis = tangent * cos(rotation) + bitangent * sin(rotation)
    cross_axis = normal.cross(axis).normalized()

    scale_frames.append((
        verts[index].copy(),
        axis,
        cross_axis,
        normal,
        radius,
        aspect,
        torn,
        opacity
    ))

bm.to_mesh(mesh)
bm.free()

mesh.update()


def vector_attribute(name, data):
    assert len(data) == len(mesh.vertices)

    attribute = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )

    for element, value in zip(attribute.data, data):
        element.vector = value


vector_attribute("Glove_RestMM", verts)
vector_attribute("Glove_Handling", handling)
vector_attribute("Glove_Loom", loom)
vector_attribute("Glove_Exposure", exposure)


# Fold coordinates are stored per face corner. Inactive corners bordering
# a different anatomical region inherit nearby local coordinates with
# zero strength. This keeps interpolation from creating false creases.

knuckle_lookup = {}

for j, index in enumerate(palm_rows[115.0]):
    knuckle_lookup[index] = (j, 0.0)

for row, t in zip(knuckle_rows, (0.285, 0.455, 0.595, 0.775, 1.0)):
    for j, index in enumerate(row):
        knuckle_lookup[index] = (j, t)


def fold_corner_attribute(lane):
    attribute = mesh.attributes.new(
        name="Glove_Fold_%d" % lane,
        type='FLOAT_VECTOR',
        domain='CORNER'
    )

    data = fold_fields[lane]

    for poly in mesh.polygons:
        indices = list(poly.vertices)
        values = [data[i].copy() for i in indices]

        if poly.material_index != 0:
            for li in poly.loop_indices:
                attribute.data[li].vector = (8.0, 2.0, 0.0)
            continue

        # The shared borders between adjacent knuckle lobes receive
        # the local coordinates of the lobe occupying this face.
        if all(i in knuckle_lookup for i in indices):
            q_values = [
                cross_coordinate(knuckle_lookup[i][0])[0]
                for i in indices
            ]

            mean_q = sum(q_values) / len(q_values)
            f = min(3, max(0, int(mean_q // 6)))

            for n, i in enumerate(indices):
                j, t = knuckle_lookup[i]
                q, side = cross_coordinate(j)

                if 6.0 * f <= q <= 6.0 * (f + 1):
                    fields, unused, unused_region = knuckle_fold_sample(
                        j, t, f
                    )
                    values[n] = Vector(fields[lane])

        else:
            active = [
                n for n, value in enumerate(values)
                if value.z > 0.025
            ]

            if active:
                strongest = max(active, key=lambda n: values[n].z)
                selected_region = fold_regions[indices[strongest]]

                valid = [
                    n for n in active
                    if fold_regions[indices[n]] == selected_region
                ]

                for n, index in enumerate(indices):
                    if fold_regions[index] == selected_region:
                        continue

                    nearest = min(
                        valid,
                        key=lambda m: (
                            verts[indices[m]] - verts[index]
                        ).length_squared
                    )

                    source = values[nearest]

                    values[n] = Vector((
                        source.x,
                        source.y,
                        0.0
                    ))

            else:
                values = [
                    Vector((8.0, 2.0, 0.0))
                    for _ in indices
                ]

        for li, value in zip(poly.loop_indices, values):
            attribute.data[li].vector = value


for lane in range(5):
    fold_corner_attribute(lane)


# -------------------------------------------------------------------------
# Dipped PVC film, textile grain and irregular grip coverage.
# -------------------------------------------------------------------------

g = pvc

position = g.attr("Glove_RestMM")

grip, abrasion, trapped_dirt = g.separate(
    g.attr("Glove_Handling")
)

side_exposure, cuff_exposure, distal = g.separate(
    g.attr("Glove_Exposure")
)

macro, macro_color = g.noise(
    position, 0.019, 3.4, 0.60, 0.27,
    "PVC compound variation"
)

weather, weather_color = g.noise(
    position, 0.060, 3.5, 0.64, 0.42,
    "Uneven working exposure"
)

film, film_color = g.noise(
    position, 0.173, 3.2, 0.62, 0.23,
    "Dipped fabric irregularities"
)

grain, grain_color = g.noise(
    position, 0.465, 2.7, 0.60, 0.16,
    "Fine coating grain"
)

warp = g.vector(
    'SUBTRACT', weather_color, (0.5, 0.5, 0.5)
)

warp = g.vector('SCALE', warp, 4.1)
warped = g.vector('ADD', position, warp)

fine_warp = g.vector(
    'SUBTRACT', film_color, (0.5, 0.5, 0.5)
)

fine_warp = g.vector('SCALE', fine_warp, 0.79)
coating_coords = g.vector('ADD', warped, fine_warp)

micro, unused = g.noise(
    coating_coords, 1.86, 2.0, 0.54, 0.11,
    "Embedded textile grain"
)

lumps, unused = g.noise(
    coating_coords, 0.245, 3.15, 0.62, 0.29,
    "Soft dipped coating lumps"
)

fabric_coords = g.vector(
    'MULTIPLY',
    coating_coords,
    (1.19, 0.67, 1.04)
)

fabric, unused = g.noise(
    fabric_coords, 0.79, 2.6, 0.58, 0.17,
    "Fabric beneath the PVC film"
)

grip_boundary = g.add(
    grip,
    g.add(
        g.mul(g.sub(weather, 0.5), 0.48),
        g.mul(g.sub(film, 0.5), 0.21)
    )
)

grip_region = g.ramp(
    grip_boundary, 0.025, 0.87,
    label="Irregular dipped grip boundary"
)

crinkle_field, unused = g.noise(
    coating_coords, 0.50, 3.3, 0.65, 0.49,
    "Compressed PVC crinkle"
)

crinkle_secondary, unused = g.noise(
    warped, 0.32, 2.6, 0.61, 0.24,
    "Uneven crinkle spacing"
)

crinkle_center = g.add(
    0.495,
    g.mul(g.sub(crinkle_secondary, 0.5), 0.19)
)

crinkle = g.absolute(g.sub(crinkle_field, crinkle_center))
crinkle = g.ramp(crinkle, 0.009, 0.178)

crinkle = g.mul(
    crinkle,
    g.add(0.64, g.mul(lumps, 0.67))
)


# -------------------------------------------------------------------------
# Short broken folds. The valleys are expressed primarily through normals.
# -------------------------------------------------------------------------

fold_warp = g.add(
    g.mul(g.sub(film, 0.5), 0.83),
    g.mul(g.sub(grain, 0.5), 0.25)
)

fold_break_field, unused = g.noise(
    warped, 0.194, 2.5, 0.61, 0.21,
    "Interrupted fabric compression"
)

fold_breakup = g.ramp(
    g.add(
        g.mul(fold_break_field, 0.65),
        g.mul(weather, 0.35)
    ),
    0.30, 0.65, 0.31, 1.0
)

fold_relief = 0.0
fold_valleys = 0.0

for k in range(5):
    distance, across, strength = g.separate(
        g.attr("Glove_Fold_%d" % k)
    )

    active = g.mul(
        strength,
        g.ramp(strength, 0.065, 0.31)
    )

    taper = g.ramp(
        g.absolute(across),
        0.25, 1.075,
        1.0, 0.0
    )

    variation = [0.76, -0.92, 0.61, -0.73, 0.87][k]

    distance = g.add(
        distance,
        g.mul(fold_warp, variation)
    )

    distance = g.add(
        distance,
        g.mul(
            g.sub(fold_break_field, 0.5),
            [0.40, 0.61, -0.49, 0.36, -0.58][k]
        )
    )

    valley = g.ramp(
        g.absolute(distance),
        0.045, 1.46,
        1.0, 0.0
    )

    shoulder = g.ramp(
        g.absolute(
            g.sub(
                distance,
                [1.58, -1.72, 1.40, -1.63, 1.76][k]
            )
        ),
        0.065, 1.98,
        1.0, 0.0
    )

    compression = g.mul(
        g.mul(active, taper),
        fold_breakup
    )

    relief = g.mul(
        compression,
        g.sub(
            g.mul(shoulder, 0.39),
            g.mul(valley, 0.88)
        )
    )

    fold_relief = g.add(fold_relief, relief)

    fold_valleys = g.maximum(
        fold_valleys,
        g.mul(compression, valley)
    )


# -------------------------------------------------------------------------
# Off-centre pad wear and softened abrasion.
# -------------------------------------------------------------------------

rub_coords = g.vector(
    'MULTIPLY', warped, (0.81, 0.39, 0.68)
)

rub_field, unused = g.noise(
    rub_coords, 0.208, 3.1, 0.63, 0.52,
    "Broad softened rubbing marks"
)

rub_detail, unused = g.noise(
    coating_coords, 0.285, 2.8, 0.61, 0.31,
    "Broken abrasion boundaries"
)

wear_field = g.add(
    abrasion,
    g.add(
        g.mul(g.sub(rub_field, 0.5), 0.88),
        g.add(
            g.mul(g.sub(weather, 0.5), 0.42),
            g.mul(g.sub(rub_detail, 0.5), 0.45)
        )
    )
)

wear = g.mul(
    g.ramp(wear_field, 0.117, 0.76),
    g.ramp(abrasion, 0.035, 0.29)
)

polished = g.mul(
    g.ramp(
        g.add(
            g.mul(abrasion, 0.85),
            g.mul(rub_field, 0.48)
        ),
        0.29, 0.82
    ),
    g.ramp(abrasion, 0.025, 0.29)
)

scuff = g.mul(
    g.ramp(rub_detail, 0.46, 0.70),
    g.mul(
        g.ramp(rub_field, 0.36, 0.66),
        g.ramp(abrasion, 0.08, 0.57)
    )
)

grip_mask = g.mul(
    grip_region,
    g.inverse(g.mul(polished, 0.94))
)


# -------------------------------------------------------------------------
# Grey-brown working grime concentrated along sides, webs and cuff.
# -------------------------------------------------------------------------

soil_coords = g.vector(
    'MULTIPLY', warped, (0.83, 0.54, 0.88)
)

soil_noise, unused = g.noise(
    soil_coords, 0.112, 3.5, 0.66, 0.53,
    "Grey-brown deck grime"
)

soil_field = g.add(
    g.mul(soil_noise, 0.56),
    g.add(
        g.mul(weather, 0.27),
        g.mul(macro, 0.17)
    )
)

soil_patches = g.ramp(soil_field, 0.397, 0.666)

side_deposit = g.mul(
    side_exposure,
    g.add(
        0.19,
        g.mul(soil_patches, 0.78)
    )
)

cuff_deposit = g.mul(
    cuff_exposure,
    g.add(
        0.13,
        g.mul(soil_patches, 0.62)
    )
)

soil = g.add(
    g.mul(
        trapped_dirt,
        g.add(0.37, g.mul(weather, 0.55))
    ),
    g.add(
        g.mul(side_deposit, 0.82),
        g.mul(cuff_deposit, 0.68)
    )
)

soil = g.add(
    soil,
    g.mul(
        g.ramp(soil_field, 0.56, 0.703),
        g.add(0.078, g.mul(grip_region, 0.23))
    )
)

fold_soil = g.mul(
    fold_valleys,
    g.mul(
        g.ramp(soil_noise, 0.53, 0.72),
        g.ramp(weather, 0.39, 0.66)
    )
)

soil = g.add(soil, g.mul(fold_soil, 0.125))

soil = g.mul(
    g.saturate(soil),
    g.inverse(g.mul(wear, 0.49))
)


# -------------------------------------------------------------------------
# Wet and drying compound, thin dragged deposits and localized salt.
# -------------------------------------------------------------------------

wet_coords = g.vector(
    'MULTIPLY', warped, (0.73, 0.55, 0.92)
)

wet_field, unused = g.noise(
    wet_coords, 0.049, 3.35, 0.61, 0.43,
    "Uneven wet patches"
)

wetness = g.ramp(
    g.add(
        g.mul(wet_field, 0.73),
        g.add(
            g.mul(weather, 0.19),
            g.mul(grip_region, 0.08)
        )
    ),
    0.365, 0.635,
    label="Damp and drying PVC"
)

slime_coords = g.vector(
    'MULTIPLY', warped, (0.91, 0.268, 0.76)
)

slime_field, unused = g.noise(
    slime_coords, 0.124, 3.0, 0.61, 0.48,
    "Thin smeared fish residue"
)

slime_continuity, unused = g.noise(
    warped, 0.036, 2.7, 0.57, 0.29,
    "Irregular residue distribution"
)

slime = g.mul(
    g.ramp(
        g.add(slime_field, g.mul(grip_region, 0.063)),
        0.514, 0.697
    ),
    g.ramp(slime_continuity, 0.408, 0.662)
)

wet_slime = g.mul(
    slime,
    g.ramp(wet_field, 0.395, 0.643)
)

dry_slime = g.mul(
    slime,
    g.inverse(g.mul(wetness, 0.87))
)

salt_coords = g.vector(
    'MULTIPLY',
    coating_coords,
    (0.87, 0.345, 0.68)
)

salt_field, unused = g.noise(
    salt_coords, 0.144, 3.0, 0.63, 0.29,
    "Dragged salt deposits"
)

salt_bloom, unused = g.noise(
    warped, 0.041, 2.7, 0.59, 0.25,
    "Drying brine"
)

salt = g.mul(
    g.ramp(salt_field, 0.552, 0.732),
    g.ramp(salt_bloom, 0.475, 0.671)
)

salt = g.mul(
    salt,
    g.inverse(g.mul(wetness, 0.85))
)

salt = g.mul(
    salt,
    g.add(
        0.55,
        g.mul(
            g.maximum(side_exposure, cuff_exposure),
            0.62
        )
    )
)


# -------------------------------------------------------------------------
# Orange PVC base colour.
# -------------------------------------------------------------------------

pigment = g.ramp(
    g.add(
        g.mul(macro, 0.57),
        g.add(
            g.mul(weather, 0.27),
            g.mul(film, 0.16)
        )
    ),
    0.25, 0.75
)

base = g.mix(
    pigment,
    (0.502, 0.060, 0.0048),
    (0.834, 0.148, 0.0105),
    "Orange PVC compound"
)

base = g.mix(
    g.mul(grip_region, 0.24),
    base,
    (0.476, 0.062, 0.0066),
    "Thicker palm compound"
)

base = g.mix(
    g.mul(g.ramp(lumps, 0.26, 0.73), 0.076),
    base,
    (0.808, 0.173, 0.022),
    "Irregular film thickness"
)

wet_colour = g.mix(
    macro,
    (0.291, 0.030, 0.0029),
    (0.562, 0.078, 0.0059)
)

base = g.mix(
    g.mul(wetness, 0.53),
    base,
    wet_colour,
    "Darker wetted orange"
)

worn_color = g.mix(
    rub_detail,
    (0.671, 0.185, 0.036),
    (0.920, 0.345, 0.102),
    "Pale worn compound"
)

base = g.mix(
    g.mul(wear, 0.78),
    base,
    worn_color,
    "Uneven fingertip abrasion"
)

base = g.mix(
    g.mul(scuff, 0.39),
    base,
    (0.933, 0.361, 0.105),
    "Soft-edged pad scuffing"
)

soil_color = g.mix(
    soil_noise,
    (0.055, 0.043, 0.029),
    (0.196, 0.157, 0.112),
    "Grey-brown marine soil"
)

base = g.mix(
    g.mul(soil, 0.77),
    base,
    soil_color,
    "Embedded side and wrist grime"
)

slime_color = g.mix(
    weather,
    (0.105, 0.090, 0.046),
    (0.372, 0.327, 0.184)
)

base = g.mix(
    g.mul(wet_slime, 0.29),
    base,
    slime_color,
    "Clear damp residue"
)

base = g.mix(
    g.mul(dry_slime, 0.31),
    base,
    (0.450, 0.386, 0.221),
    "Thin dried slime"
)

base = g.mix(
    g.mul(salt, 0.37),
    base,
    (0.748, 0.648, 0.470),
    "Soft salt smears"
)


# -------------------------------------------------------------------------
# Thin irregular flakes with chipped edges and directional colour variation.
# Their translucency is approximated by retaining substrate colour.
# -------------------------------------------------------------------------

flake_mask = 0.0
flake_coverage = 0.0
flake_tint = 0.0

flake_noise, unused = g.noise(
    position, 0.69, 2.4, 0.58, 0.21,
    "Natural flake edges"
)

flake_jitter = g.mul(g.sub(flake_noise, 0.5), 0.33)

for si, frame in enumerate(scale_frames):
    center, axis, cross_axis, normal, radius, aspect, torn, opacity = frame

    local = g.vector('SUBTRACT', position, center)

    x = g.vector(
        'DOT_PRODUCT', local,
        axis * (1.0 / radius)
    )

    y = g.vector(
        'DOT_PRODUCT', local,
        cross_axis * (1.0 / (radius * aspect))
    )

    z = g.absolute(
        g.vector('DOT_PRODUCT', local, normal)
    )

    skew = [0.16, -0.23, 0.27, -0.13, 0.19, -0.21, 0.11][si]

    x1 = g.add(x, g.mul(y, skew))
    y1 = g.add(y, g.mul(x, -skew * 0.57))

    ax = g.absolute(x1)
    ay = g.absolute(y1)

    edge_a = g.add(
        g.mul(ax, 0.94),
        g.mul(ay, 0.28)
    )

    edge_b = g.add(
        g.mul(ay, 0.92),
        g.mul(ax, 0.37)
    )

    edge_c = g.add(
        g.mul(x1, 0.67),
        g.mul(y1, 0.74)
    )

    edge_d = g.add(
        g.mul(x1, -0.77),
        g.mul(y1, 0.61)
    )

    boundary = g.maximum(
        g.maximum(edge_a, edge_b),
        g.maximum(edge_c, edge_d)
    )

    boundary = g.add(
        boundary,
        g.mul(flake_jitter, 1.0 + 0.08 * si)
    )

    coverage = g.ramp(
        boundary, 0.795, 1.065,
        1.0, 0.0
    )

    if torn == 1:
        tear = g.add(
            g.sub(y1, g.mul(x1, 0.34)),
            g.mul(flake_jitter, 2.35)
        )

        coverage = g.mul(
            coverage,
            g.ramp(tear, -0.32, -0.012)
        )

    elif torn == 2:
        tear = g.add(
            g.add(x1, g.mul(y1, 0.53)),
            g.mul(flake_jitter, 2.91)
        )

        coverage = g.mul(
            coverage,
            g.ramp(tear, -0.46, -0.10)
        )

    coverage = g.mul(
        coverage,
        g.ramp(z, 0.46, 1.18, 1.0, 0.0)
    )

    directional_tint = g.ramp(
        g.add(
            g.mul(x1, 0.25),
            g.add(
                g.mul(y1, 0.17),
                g.mul(flake_noise, 0.58)
            )
        ),
        -0.28, 0.85, 0.19, 0.91
    )

    flake_mask = g.maximum(
        flake_mask,
        g.mul(coverage, opacity)
    )

    flake_coverage = g.maximum(
        flake_coverage,
        coverage
    )

    flake_tint = g.maximum(
        flake_tint,
        g.mul(coverage, directional_tint)
    )

flake_colour = g.mix(
    flake_tint,
    (0.452, 0.520, 0.478),
    (0.786, 0.812, 0.741),
    "Thin silvery organic flakes"
)

base = g.mix(
    flake_mask,
    base,
    flake_colour,
    "Partly translucent-looking flakes"
)


# -------------------------------------------------------------------------
# Dull, uneven wet sheen and layered coating relief.
# -------------------------------------------------------------------------

roughness = g.add(
    0.464,
    g.add(
        g.mul(g.sub(weather, 0.5), 0.214),
        g.mul(g.sub(film, 0.5), 0.131)
    )
)

roughness = g.add(
    roughness,
    g.mul(g.sub(fabric, 0.5), 0.082)
)

roughness = g.add(roughness, g.mul(grip_mask, 0.091))
roughness = g.add(roughness, g.mul(soil, 0.106))
roughness = g.add(roughness, g.mul(salt, 0.132))
roughness = g.add(roughness, g.mul(dry_slime, 0.068))

roughness = g.sub(
    roughness,
    g.mul(polished, 0.081)
)

roughness = g.blend(
    g.mul(wetness, 0.81),
    roughness,
    g.add(0.245, g.mul(film, 0.117))
)

roughness = g.blend(
    wet_slime,
    roughness,
    0.196
)

roughness = g.blend(
    g.mul(flake_coverage, 0.78),
    roughness,
    g.add(0.224, g.mul(flake_tint, 0.073))
)

roughness = g.maximum(
    0.185,
    g.minimum(0.73, roughness)
)

fine_strength = g.mul(
    g.add(
        0.155,
        g.mul(g.ramp(film, 0.29, 0.70), 0.105)
    ),
    g.inverse(g.mul(polished, 0.68))
)

normal = g.bump(
    micro,
    fine_strength,
    0.000084,
    label="Fine PVC tooth"
)

normal = g.bump(
    fabric,
    g.mul(
        0.29,
        g.inverse(g.mul(polished, 0.79))
    ),
    0.000173,
    normal,
    "Dipped fabric texture"
)

normal = g.bump(
    grain,
    g.mul(
        0.24,
        g.inverse(g.mul(polished, 0.68))
    ),
    0.000213,
    normal,
    "Fine uneven film"
)

normal = g.bump(
    lumps,
    g.mul(
        0.36,
        g.inverse(g.mul(polished, 0.54))
    ),
    0.000357,
    normal,
    "Soft coating lumps"
)

normal = g.bump(
    crinkle,
    g.mul(grip_mask, 0.64),
    0.000437,
    normal,
    "Crinkled palm and pads"
)

normal = g.bump(
    fold_relief,
    0.68,
    0.00062,
    normal,
    "Short individual compression folds"
)

normal = g.bump(
    g.add(
        g.mul(dry_slime, 0.53),
        g.add(
            g.mul(salt, 0.30),
            g.mul(wet_slime, 0.24)
        )
    ),
    0.23,
    0.000102,
    normal,
    "Thin surface deposits"
)

normal = g.bump(
    flake_coverage,
    0.15,
    0.000025,
    normal,
    "Almost flush fish flakes"
)

g.finish(base, roughness, normal)


# -------------------------------------------------------------------------
# Stretched pale yellow knit.
# -------------------------------------------------------------------------

g = knit

position = g.attr("Glove_RestMM")

lx, ly, axial = g.separate(
    g.attr("Glove_Loom")
)

unused_grip, unused_wear, cuff_dirt = g.separate(
    g.attr("Glove_Handling")
)

knit_macro, unused = g.noise(
    position, 0.043, 3.5, 0.65, 0.32,
    "Absorbed deck grime"
)

knit_spots, unused = g.noise(
    position, 0.155, 3.4, 0.67, 0.24,
    "Uneven yarn staining"
)

fibres, unused = g.noise(
    position, 3.5, 2.1, 0.58, 0.0,
    "Knitted fibre texture"
)

angle = g.math('ARCTAN2', ly, lx)
phase = g.mul(angle, 78.0)

phase = g.add(
    phase,
    g.mul(g.sub(knit_spots, 0.5), 0.79)
)

rib_cos = g.math('COSINE', phase)
rib = g.ramp(rib_cos, -0.94, 0.83)

direction = g.math('SINE', phase)

loop_phase = g.add(
    g.mul(axial, TAU / 1.76),
    g.mul(g.absolute(direction), 2.65)
)

loop_shape = g.add(
    0.5,
    g.mul(g.math('COSINE', loop_phase), 0.5)
)

thread = g.mul(
    loop_shape,
    g.add(0.20, g.mul(rib, 0.80))
)

knit_color = g.mix(
    knit_spots,
    (0.415, 0.316, 0.102),
    (0.846, 0.726, 0.353),
    "Pale yellow yarn"
)

knit_color = g.mix(
    g.mul(g.inverse(rib), 0.34),
    knit_color,
    (0.238, 0.180, 0.060)
)

knit_color = g.mix(
    g.mul(thread, 0.23),
    knit_color,
    (0.834, 0.717, 0.390)
)

stain_field = g.add(
    g.mul(knit_macro, 0.68),
    g.mul(knit_spots, 0.32)
)

cuff_stain = g.ramp(stain_field, 0.38, 0.684)

end_dirt = g.maximum(
    g.ramp(axial, 1.0, 10.0, 0.89, 0.0),
    g.ramp(axial, 18.0, 32.0, 0.0, 0.97)
)

cuff_stain = g.saturate(
    g.add(
        g.mul(cuff_stain, 0.63),
        g.add(
            g.mul(end_dirt, 0.31),
            g.mul(cuff_dirt, 0.18)
        )
    )
)

knit_color = g.mix(
    cuff_stain,
    knit_color,
    (0.109, 0.076, 0.025),
    "Absorbed marine dirt"
)

damp_patch = g.ramp(knit_macro, 0.56, 0.73)

knit_color = g.mix(
    g.mul(damp_patch, 0.36),
    knit_color,
    (0.102, 0.095, 0.032)
)

knit_roughness = g.add(
    0.713,
    g.mul(g.sub(fibres, 0.5), 0.17)
)

knit_roughness = g.sub(
    knit_roughness,
    g.mul(cuff_stain, 0.104)
)

knit_roughness = g.sub(
    knit_roughness,
    g.mul(damp_patch, 0.084)
)

knit_normal = g.bump(
    fibres, 0.24, 0.000105,
    label="Fine yarn fibres"
)

knit_normal = g.bump(
    thread, 0.43, 0.000275,
    knit_normal,
    "Interlocking knit loops"
)

knit_normal = g.bump(
    rib, 0.59, 0.000665,
    knit_normal,
    "Elastic cuff ribbing"
)

g.finish(knit_color, knit_roughness, knit_normal)


# -------------------------------------------------------------------------
# Opaque recessed black fabric closure.
# -------------------------------------------------------------------------

g = closure

position = g.attr("Glove_RestMM")

disc_noise, unused = g.noise(
    position, 0.35, 2.8, 0.59, 0.11,
    "Dark fabric lining"
)

disc_color = g.mix(
    disc_noise,
    (0.0050, 0.0040, 0.0030),
    (0.0270, 0.0210, 0.0140)
)

disc_normal = g.bump(
    disc_noise, 0.16, 0.000105
)

g.finish(disc_color, 0.795, disc_normal)


# -------------------------------------------------------------------------
# Final validation.
# -------------------------------------------------------------------------

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 8000
assert len(mesh.uv_layers) == 0
assert len(obj.modifiers) == 0

assert len(mesh.materials) == 3
assert all(p.material_index < 3 for p in mesh.polygons)

assert all(
    len([
        node for node in mat.node_tree.nodes
        if node.type == 'BSDF_PRINCIPLED'
    ]) == 1
    for mat in mesh.materials
)

actual_length = (
    max(v.co.y for v in mesh.vertices)
    - min(v.co.y for v in mesh.vertices)
)

actual_knuckles = (
    max(mesh.vertices[i].co.x for i in reference)
    - min(mesh.vertices[i].co.x for i in reference)
)

center_x = 0.5 * (
    max(v.co.x for v in mesh.vertices)
    + min(v.co.x for v in mesh.vertices)
)

center_y = 0.5 * (
    max(v.co.y for v in mesh.vertices)
    + min(v.co.y for v in mesh.vertices)
)

assert abs(actual_length - 0.250) < 0.00001
assert abs(actual_knuckles - 0.120) < 0.00001

assert abs(center_x) < 0.000001
assert abs(center_y) < 0.000001
assert abs(min(v.co.z for v in mesh.vertices)) < 0.000001

assert len(scale_frames) == 7
assert len(mesh.vertices) == len(verts)

obj.name = "WorkGlove"
mesh.name = "WorkGlove"

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
