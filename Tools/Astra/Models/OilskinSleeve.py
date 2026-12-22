import bpy
import mathutils
import math
import random

from mathutils import Vector
from mathutils.bvhtree import BVHTree

# OilskinSleeve
# Continuous, double-walled oilskin garment.
# Construction and clearance calculations use millimetres.
# Final mesh coordinates use metres.
# Front -Y, up +Z, elbow resting on the XY plane.

random.seed(18473)

pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
exp = math.exp

N = 36
STEP = tau / N
SEAM_ANGLE = -0.61

PLEAT_COUNT = 42
MOUTH_N = 60

MIN_OFFSET = 3.0
MIN_CLEARANCE = 2.0
TARGET_CLEARANCE = 3.035
TRIANGLE_LIMIT = 10000

outer_points = []
outer_data = []
outer_faces = []
outer_regions = []


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, centre, width):
    return exp(-((x - centre) / width) ** 2)


def angular_bell(a, centre, width):
    return exp((cos(a - centre) - 1.0) / (width * width))


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------
# Original coated cloth form
# ------------------------------------------------------------------

long_creases = []

for i in range(13):
    long_creases.append((
        tau * i / 13.0 + random.uniform(-0.15, 0.15),
        random.uniform(0.105, 0.180),
        random.uniform(1.00, 2.95),
        random.uniform(45.0, 315.0),
        random.uniform(64.0, 156.0),
        random.uniform(-0.46, 0.46),
        random.uniform(0.0, tau),
    ))


def compression_shape(s, a):
    f1 = 0.16 + 0.84 * (0.5 + 0.5 * cos(a - 0.36)) ** 1.6
    f2 = 0.13 + 0.87 * (0.5 + 0.5 * cos(a + 1.02)) ** 1.45
    f3 = 0.10 + 0.90 * (0.5 + 0.5 * cos(a - 1.39)) ** 1.7
    f4 = 0.08 + 0.92 * (0.5 + 0.5 * cos(a + 2.48)) ** 1.65

    f1 += 0.42 * angular_bell(a, 2.95, 0.50)
    f2 += 0.48 * angular_bell(a, 1.90, 0.62)
    f3 += 0.43 * angular_bell(a, -2.30, 0.58)

    d = (
        f1 * (
            2.35 * bell(s, 28.0, 8.7)
            - 7.25 * bell(s, 40.0, 4.45)
            + 1.45 * bell(s, 49.0, 7.7)
        )
        + f2 * (
            3.55 * bell(s, 58.0, 11.8)
            - 8.35 * bell(s, 74.2, 5.35)
            + 2.35 * bell(s, 85.0, 8.5)
        )
        + f3 * (
            3.15 * bell(s, 97.0, 12.0)
            - 7.05 * bell(s, 111.4, 5.9)
            + 1.75 * bell(s, 124.0, 10.0)
        )
        + f4 * (
            2.25 * bell(s, 141.0, 14.0)
            - 5.35 * bell(s, 158.0, 7.8)
            + 1.25 * bell(s, 173.0, 11.0)
        )
    )

    d += angular_bell(a, -0.41, 0.42) * (
        1.40 * bell(s, 68.0, 7.0)
        - 2.10 * bell(s, 81.0, 4.8)
    )

    return d


drape_features = (
    (-1.18, 214.0, 63.0, 0.163, 5.05,  0.0044,  1.0),
    (-0.33, 253.0, 54.0, 0.149, 5.65, -0.0042, -1.0),
    ( 0.20, 209.0, 55.0, 0.177, 5.10,  0.0053, -1.0),
    ( 0.79, 264.0, 44.0, 0.145, 4.35,  0.0052,  1.0),
    ( 1.35, 232.0, 62.0, 0.188, 3.85, -0.0050,  1.0),
    ( 1.92, 191.0, 54.0, 0.158, 4.90,  0.0042, -1.0),
    ( 2.48, 263.0, 43.0, 0.177, 4.65, -0.0050, -1.0),
    ( 2.98, 222.0, 62.0, 0.175, 5.10,  0.0039,  1.0),
    (-2.61, 248.0, 51.0, 0.157, 4.15,  0.0047, -1.0),
    (-2.05, 205.0, 52.0, 0.178, 4.45, -0.0055,  1.0),
    (-1.69, 270.0, 41.0, 0.158, 3.65,  0.0046,  1.0),
)


def middle_drape(s, a):
    influence = (
        smooth(133.0, 177.0, s)
        * (1.0 - smooth(275.0, 311.0, s))
    )

    if influence <= 0.0:
        return 0.0

    displacement = 0.0

    for centre, mid, length, width, depth, slope, side in drape_features:
        ds = s - mid

        c = (
            centre
            + ds * slope
            + 0.043 * sin(ds * 0.043 + centre * 2.3)
        )

        valley = angular_bell(a, c, width)
        shoulder = angular_bell(a, c + side * width * 1.59, width * 1.32)
        return_fold = angular_bell(a, c - side * width * 1.73, width * 1.56)

        displacement += depth * bell(s, mid, length) * (
            -valley + 0.48 * shoulder + 0.16 * return_fold
        )

    bank_a = (
        1.00 * angular_bell(a, -0.74, 0.63)
        + 0.79 * angular_bell(a, 2.18, 0.62)
        + 0.18 * angular_bell(a, 0.85, 0.48)
    )

    bank_b = (
        0.96 * angular_bell(a, 0.34, 0.66)
        + 0.88 * angular_bell(a, -2.25, 0.58)
        + 0.38 * angular_bell(a, 2.55, 0.43)
    )

    bank_c = (
        0.84 * angular_bell(a, -1.16, 0.53)
        + 0.68 * angular_bell(a, 1.40, 0.58)
        + 0.59 * angular_bell(a, 2.97, 0.48)
    )

    displacement += bank_a * (
        3.00 * bell(s, 188.0, 10.0)
        - 7.70 * bell(s, 199.5, 5.7)
        + 2.40 * bell(s, 210.5, 9.4)
    )

    displacement += bank_b * (
        3.15 * bell(s, 234.5, 10.8)
        - 7.15 * bell(s, 245.0, 6.0)
        + 2.10 * bell(s, 256.0, 9.0)
    )

    displacement += bank_c * (
        2.15 * bell(s, 267.0, 9.4)
        - 4.65 * bell(s, 277.0, 6.9)
        + 1.35 * bell(s, 287.0, 9.8)
    )

    displacement -= (
        3.20 * angular_bell(a, 0.49, 0.40)
        * bell(s, 229.0, 49.0)
    )

    displacement += (
        2.15 * angular_bell(a, -1.06, 0.49)
        * bell(s, 249.0, 57.0)
    )

    displacement += (
        2.85 * sin(2.0 * a + 0.013 * s - 1.24)
        * bell(s, 231.0, 83.0)
    )

    return displacement * influence


def station_height(s, a):
    tape_wave = (
        2.75 * sin(a + 0.48)
        + 1.06 * sin(3.0 * a - 0.86)
        + 0.48 * cos(5.0 * a + 0.70)
    )

    anchors = (
        (0.0, 0.0),
        (1.45, 0.0),
        (14.0, 0.65 * sin(2.0 * a + 0.37)),
        (40.0, 8.6 * sin(a + 0.70) + 2.65 * sin(3.0 * a - 0.54)),
        (74.0, 12.6 * sin(a - 1.04) + 4.2 * sin(2.0 * a + 0.45)),
        (111.0, 14.3 * sin(a - 2.45) + 4.7 * cos(3.0 * a + 0.28)),
        (158.0, 17.8 * sin(a - 3.58) + 5.4 * sin(2.0 * a - 0.45)),
        (199.5, 22.0 * sin(a + 1.23) + 4.2 * sin(3.0 * a + 1.88)),
        (245.0, 22.0 * sin(a - 0.04) + 4.3 * sin(2.0 * a + 0.50)),
        (277.0, 12.0 * sin(a - 0.60) + 3.3 * sin(3.0 * a - 0.03)),
        (307.0, tape_wave),
        (339.0, tape_wave),
        (365.4, 2.05 * sin(a + 0.76) + 0.91 * cos(3.0 * a)),
        (420.0, 0.0),
    )

    for i in range(len(anchors) - 1):
        s0, z0 = anchors[i]
        s1, z1 = anchors[i + 1]

        if s <= s1:
            t = clamp((s - s0) / (s1 - s0))
            return s + lerp(z0, z1, t)

    return s


def raw_body(s, q):
    a = q + SEAM_ANGLE
    t = clamp((s - 13.0) / 352.4)

    twist = (
        0.076 * sin(pi * t)
        - 0.048 * sin(2.0 * pi * t)
        + 0.055 * t
    )

    angle = a + twist
    r = 95.0 - 25.0 * t

    r -= (
        3.85
        * (1.0 - exp(-max(0.0, s - 13.0) / 21.0))
        * (1.0 - t)
    )

    r += (1.45 - 0.55 * t) * sin(3.0 * a + 0.71 + 1.4 * t)
    r += 0.79 * cos(5.0 * a - 0.32 - 1.9 * t)
    r += 0.42 * sin(7.0 * a + 0.96 + 2.0 * t)

    folds = compression_shape(s, a) * smooth(13.0, 25.0, s)

    vertical = 0.0

    for centre, width, depth, mid, extent, drift, phase in long_creases:
        c = centre + drift * (s - mid) / 180.0
        c += 0.079 * sin(0.024 * s + phase)

        strength = depth * bell(s, mid, extent)
        valley = angular_bell(a, c, width)
        shoulder = angular_bell(a, c + 1.47 * width, width * 1.38)

        vertical += strength * (0.39 * shoulder - valley)

    vertical *= smooth(14.0, 48.0, s)
    vertical *= 1.0 - 0.74 * smooth(307.0, 365.0, s)

    vertical += middle_drape(s, a)

    gather_amount = smooth(311.0, 359.0, s)

    gathers = gather_amount * (
        2.03 * cos(10.0 * a + 0.48 * sin(3.0 * a) + 0.014 * s)
        + 0.88 * sin(7.0 * a - 0.86)
        + 0.59 * cos(13.0 * a + 0.51)
    )

    r += folds + vertical + gathers

    cx = (
        4.65 * sin(2.0 * pi * t) * sin(pi * t)
        + 2.05 * sin(pi * t)
        + 1.85 * bell(s, 248.0, 67.0) * sin(pi * t)
    )

    cy = (
        3.15 * sin(pi * t)
        - 1.45 * sin(2.0 * pi * t)
        - 1.55 * bell(s, 202.0, 57.0) * sin(pi * t)
    )

    flatten = 0.962 + 0.024 * t + 0.008 * sin(pi * t)

    x = cx + r * sin(angle)
    y = cy - r * cos(angle) * flatten
    z = station_height(s, a)

    return x, y, z, angle, folds, vertical, gathers


def section_fit(s, width, depth):
    samples = [
        raw_body(s, (i - 0.5) * STEP)
        for i in range(N)
    ]

    xs = [p[0] for p in samples]
    ys = [p[1] for p in samples]

    x0 = 0.5 * (min(xs) + max(xs))
    y0 = 0.5 * (min(ys) + max(ys))

    sx = width / (max(xs) - min(xs))
    sy = depth / (max(ys) - min(ys))

    return x0, y0, sx, sy


elbow_fit = section_fit(1.45, 190.0, 184.0)
wrist_fit = section_fit(361.6, 140.0, 136.0)


def body_sample(s, q, offset=0.0):
    x, y, z, angle, folds, vertical, gathers = raw_body(s, q)

    f = smooth(16.0, 352.0, s)

    x0 = lerp(elbow_fit[0], wrist_fit[0], f)
    y0 = lerp(elbow_fit[1], wrist_fit[1], f)
    sx = lerp(elbow_fit[2], wrist_fit[2], f)
    sy = lerp(elbow_fit[3], wrist_fit[3], f)

    x = (x - x0) * sx + offset * sin(angle)
    y = (y - y0) * sy - offset * cos(angle)

    a = q + SEAM_ANGLE

    contact = (
        0.56 * angular_bell(a, 1.03, 0.49)
        + 0.41 * angular_bell(a, -1.63, 0.43)
        + 0.30 * angular_bell(a, 2.73, 0.56)
    )

    abrasion = (
        0.055
        + contact * (0.32 + 0.68 * bell(s, 108.0, 135.0))
        + 0.49 * bell(s, 7.0, 8.7)
        + 0.16 * bell(s, 356.0, 10.0)
        + 0.105 * max(0.0, folds)
        + 0.073 * max(0.0, vertical)
        + 0.055 * max(0.0, gathers)
    )

    dirt = (
        0.055
        + 0.090 * max(0.0, -folds)
        + 0.081 * max(0.0, -vertical)
        + 0.085 * max(0.0, -gathers)
        + 0.31 * bell(s, 13.5, 2.15)
        + 0.19 * bell(s, 352.0, 11.0)
    )

    return x, y, z, clamp(abrasion), clamp(dirt), angle


# ------------------------------------------------------------------
# Original welded lap and reflective tape geometry
# ------------------------------------------------------------------

seam_fractions = (0.0, 0.095, 0.235, 0.765, 0.905, 1.0)
seam_relief = (0.0, 1.12, 0.51, 0.65, 1.16, 0.0)
seam_tone = (0.40, 0.96, 0.35, 0.98, 0.39)


def reflective_edge(s, q):
    a = q + SEAM_ANGLE

    lower = (
        1.00 * angular_bell(a, 0.53, 0.162)
        + 0.81 * angular_bell(a, -1.18, 0.133)
        + 0.45 * angular_bell(a, 2.64, 0.19)
    )

    upper = (
        0.78 * angular_bell(a, -0.34, 0.145)
        + 0.53 * angular_bell(a, 1.80, 0.19)
        + 0.39 * angular_bell(a, -2.55, 0.125)
    )

    lower *= 0.91 + 0.09 * sin(13.0 * a + 0.18)
    upper *= 0.92 + 0.08 * cos(14.0 * a - 0.65)

    if abs(s - 307.0) < 0.001:
        return 0.10 * lower, -0.16 * lower, 0.49 * lower

    if abs(s - 307.48) < 0.001:
        return 2.85 * lower, -0.52 * lower, lower

    if abs(s - 309.20) < 0.001:
        return 0.12 * lower, 0.0, 0.19 * lower

    if abs(s - 329.80) < 0.001:
        return 0.10 * upper, 0.0, 0.18 * upper

    if abs(s - 331.52) < 0.001:
        return 2.38 * upper, 0.45 * upper, upper

    if abs(s - 332.0) < 0.001:
        return 0.10 * upper, 0.19 * upper, 0.47 * upper

    return 0.0, 0.0, 0.0


def make_sample(x, y, z, wear, dirt, q, s,
                lift=0.0, gather=0.0, angle=None):
    if angle is None:
        angle = q + SEAM_ANGLE + 0.055

    return (
        Vector((x, y, z)),
        (
            clamp(wear),
            clamp(dirt),
            q,
            s,
            clamp(lift),
            clamp(gather),
            angle,
        ),
    )


def body_ring_samples(s, offset, detailed=True, relief=1.0, tape=False):
    samples = []

    for i in range(N):
        q = (i - 0.5) * STEP

        x, y, z, wear, dirt, angle = body_sample(s, q, offset)
        lift = 0.0

        if tape:
            dr, dz, lift = reflective_edge(s, q)
            x += dr * sin(angle)
            y -= dr * cos(angle)
            z += dz
            wear += lift * 0.42
            dirt += lift * 0.16

        samples.append((x, y, z, wear, dirt, angle, lift))

    result = []

    for i, sample in enumerate(samples):
        q = (i - 0.5) * STEP
        x, y, z, wear, dirt, angle, lift = sample

        result.append(
            make_sample(
                x, y, z, wear, dirt, q, s, lift, 0.0, angle
            )
        )

        if i == 0 and detailed:
            other = samples[1]

            for k in range(1, 5):
                t = seam_fractions[k]
                aq = q + STEP * t
                aa = lerp(angle, other[5], t)

                radius = math.hypot(
                    lerp(x, other[0], t),
                    lerp(y, other[1], t),
                )

                curve = radius * 0.5 * STEP * STEP * t * (1.0 - t)
                bump = curve + relief * seam_relief[k]

                xx = lerp(x, other[0], t) + bump * sin(aa)
                yy = lerp(y, other[1], t) - bump * cos(aa)
                zz = lerp(z, other[2], t)

                ww = lerp(wear, other[3], t)
                ww += relief * (0.26 if k in (1, 4) else 0.055)

                dd = lerp(dirt, other[4], t)
                dd += relief * (0.19 if k in (2, 3) else 0.025)

                ll = lerp(lift, other[6], t)

                result.append(
                    make_sample(
                        xx, yy, zz, ww, dd, aq, s, ll, 0.0, aa
                    )
                )

    return result


def add_outer(sample):
    index = len(outer_points)
    outer_points.append(sample[0].copy())
    outer_data.append(sample[1])
    return index


def outer_triangle(a, b, c, zone='PVC', weld=0.0):
    if len({a, b, c}) != 3:
        raise RuntimeError("Repeated vertex in outer surface triangle")

    area = (
        (outer_points[b] - outer_points[a])
        .cross(outer_points[c] - outer_points[a])
    ).length

    if area < 1.0e-7:
        raise RuntimeError("Degenerate outer surface triangle")

    outer_faces.append((a, b, c))
    outer_regions.append((zone, weld))


def outer_quad(a, b, c, d, zone='PVC', weld=0.0):
    ac = (outer_points[a] - outer_points[c]).length_squared
    bd = (outer_points[b] - outer_points[d]).length_squared

    if ac <= bd:
        outer_triangle(a, b, c, zone, weld)
        outer_triangle(a, c, d, zone, weld)
    else:
        outer_triangle(a, b, d, zone, weld)
        outer_triangle(b, c, d, zone, weld)


# ------------------------------------------------------------------
# Original body stations
#
# Preserve all source samples at the seam, tape and opening profiles.
# Between these regions, reduce redundant longitudinal samples using
# measured interpolation error. Retained points are never repositioned.
# The recovered budget is used by the matching inner wall and gathers.
# ------------------------------------------------------------------

hem_profile = (
    (0.00, -1.25, 0.00),
    (0.48, -0.34, 0.18),
    (1.45, 0.00, 0.46),
    (11.60, 0.00, 0.88),
    (13.00, -0.46, 0.83),
    (14.00, -1.12, 0.76),
    (17.00, -0.78, 0.96),
)

body_stations = (
    23.0, 29.0, 35.0, 39.8, 44.2, 51.0, 58.5,
    67.5, 74.0, 79.0, 85.0, 96.0, 104.0, 111.0,
    117.0, 127.0, 140.0, 151.0, 158.0, 166.0,
    179.0, 193.0, 199.5, 204.5, 213.0, 228.0,
    239.0, 245.0, 251.0, 263.0, 277.0, 289.0,
)

body_specs = [
    (s, offset, relief, False)
    for s, offset, relief in hem_profile
]

body_specs.extend(
    (s, 0.0, 1.0, False)
    for s in body_stations
)

body_specs.extend((
    (307.00, 0.00, 1.00, True),
    (307.48, 0.54, 0.80, True),
    (309.20, 0.30, 0.70, True),
    (319.50, 0.62, 0.65, True),
    (329.80, 0.30, 0.70, True),
    (331.52, 0.54, 0.80, True),
    (332.00, 0.00, 1.00, True),
    (339.00, 0.00, 1.00, False),
    (348.00, -0.39, 0.96, False),
    (356.00, -0.43, 0.86, False),
    (361.60, 0.00, 0.66, False),
    (363.60, -0.24, 0.31, False),
))

source_rows = [
    body_ring_samples(s, offset, True, relief, tape)
    for s, offset, relief, tape in body_specs
]

source_s = [spec[0] for spec in body_specs]
body_columns = N + 4
row_count = len(source_rows)

# The opening ring, four detailed gather rings, three elastic rings,
# smooth mouth and three rolled-edge rings use a fixed triangle budget.
cuff_outer_count = (
    4 * PLEAT_COUNT * 3
    + 3 * PLEAT_COUNT * 2
    + MOUTH_N
)

roll_count = 3 * MOUTH_N

# A closed double wall with two annular returns has Euler characteristic
# zero. For this fully triangulated surface, F = 2V.
body_point_budget = (
    (TRIANGLE_LIMIT // 2 - roll_count) // 2
    - cuff_outer_count
    - N
)

protected_stations = {
    0.0, 0.48, 1.45, 11.6, 14.0, 17.0,
    307.0, 307.48, 309.2, 319.5, 329.8, 331.52, 332.0,
    361.6, 363.6,
}

kept_rows = [
    list(range(row_count))
    for _ in range(body_columns)
]


def removal_error(column, left, right):
    p0 = source_rows[left][column][0]
    p1 = source_rows[right][column][0]

    zspan = p1.z - p0.z

    if zspan <= 1.0e-5:
        return 1.0e12

    error = 0.0

    for k in range(left + 1, right):
        point, data = source_rows[k][column]
        t = clamp((point.z - p0.z) / zspan)
        fitted = p0.lerp(p1, t)

        positional = (point - fitted).length
        d0 = source_rows[left][column][1]
        d1 = source_rows[right][column][1]

        wear_error = abs(data[0] - lerp(d0[0], d1[0], t))
        dirt_error = abs(data[1] - lerp(d0[1], d1[1], t))

        error = max(
            error,
            positional + 0.24 * wear_error + 0.34 * dirt_error,
        )

    interval = source_s[right] - source_s[left]

    return (
        error
        + 0.00038 * interval * interval
        + 0.028 * (right - left - 1) ** 2
    )


def best_removal(column):
    # Preserve the complete heat-welded profile.
    if column <= 5:
        return None

    rows = kept_rows[column]
    best = None

    for j in range(1, len(rows) - 1):
        current = rows[j]

        if source_s[current] in protected_stations:
            continue

        left = rows[j - 1]
        right = rows[j + 1]

        cost = removal_error(column, left, right)

        candidate = (cost, column, j)

        if best is None or candidate < best:
            best = candidate

    return best


candidates = [
    best_removal(column)
    for column in range(body_columns)
]

current_body_points = body_columns * row_count

while current_body_points > body_point_budget:
    eligible = [item for item in candidates if item is not None]

    if not eligible:
        raise RuntimeError("Insufficient body samples for triangle budget")

    cost, column, j = min(eligible)

    kept_rows[column].pop(j)
    candidates[column] = best_removal(column)
    current_body_points -= 1


column_indices = []

for column in range(body_columns):
    indices = {}

    for row in kept_rows[column]:
        indices[row] = add_outer(source_rows[row][column])

    column_indices.append(indices)


def body_region(column, row):
    s = source_s[row]

    if 307.0 < s <= 332.0:
        return 'FILM', 0.0

    weld = 0.0

    if column < 5:
        weld = seam_tone[column] * body_specs[row][2]

    return 'PVC', weld


def connect_body_columns(column):
    other = (column + 1) % body_columns

    left = kept_rows[column]
    right = kept_rows[other]

    a_map = column_indices[column]
    b_map = column_indices[other]

    i = 0
    j = 0

    while i + 1 < len(left) or j + 1 < len(right):
        a = a_map[left[i]]
        b = b_map[right[j]]

        can_left = i + 1 < len(left)
        can_right = j + 1 < len(right)

        next_left = left[i + 1] if can_left else None
        next_right = right[j + 1] if can_right else None

        if (
            can_left
            and can_right
            and left[i] == right[j]
            and next_left == next_right
        ):
            zone, weld = body_region(column, next_left)

            outer_quad(
                a, b, b_map[next_right], a_map[next_left],
                zone, weld,
            )

            i += 1
            j += 1
            continue

        if not can_right:
            advance_left = True
        elif not can_left:
            advance_left = False
        elif next_left == right[j]:
            advance_left = True
        elif next_right == left[i]:
            advance_left = False
        else:
            left_mid = 0.5 * (
                source_s[left[i]] + source_s[next_left]
            )

            right_mid = 0.5 * (
                source_s[right[j]] + source_s[next_right]
            )

            advance_left = left_mid <= right_mid

        if advance_left:
            zone, weld = body_region(column, next_left)
            outer_triangle(a, b, a_map[next_left], zone, weld)
            i += 1
        else:
            zone, weld = body_region(column, next_right)
            outer_triangle(a, b, b_map[next_right], zone, weld)
            j += 1


for column in range(body_columns):
    connect_body_columns(column)


bottom_ring = [
    column_indices[column][0]
    for column in range(body_columns)
]

housing_ring = [
    column_indices[column][row_count - 1]
    for column in range(body_columns)
]

cuff_root = [
    add_outer(sample)
    for sample in body_ring_samples(365.4, -1.05, False)
]


# ------------------------------------------------------------------
# Ring transitions with unequal angular sampling
# ------------------------------------------------------------------

def angular_positions(ring):
    start = -0.5 * STEP

    return [
        (outer_data[index][2] - start) / tau
        for index in ring
    ]


def connect_outer_rings(lower, upper, zone='CUFF', seam_end=False):
    na = len(lower)
    nb = len(upper)

    ua = angular_positions(lower) + [1.0]
    ub = angular_positions(upper) + [1.0]

    i = 0
    j = 0

    while i < na or j < nb:
        a = lower[i % na]
        p = upper[j % nb]

        next_a = ua[i + 1] if i < na else 2.0
        next_b = ub[j + 1] if j < nb else 2.0

        weld = 0.0

        if seam_end and i < 5:
            weld = seam_tone[i] * 0.12

        if i < na and j < nb and abs(next_a - next_b) < 1.0e-8:
            b = lower[(i + 1) % na]
            q = upper[(j + 1) % nb]

            outer_quad(a, b, q, p, zone, weld)

            i += 1
            j += 1

        elif i < na and (
            j >= nb
            or 0.5 * (ua[i] + next_a) <= 0.5 * (ub[j] + next_b)
        ):
            b = lower[(i + 1) % na]
            outer_triangle(a, b, p, zone, weld)
            i += 1

        else:
            q = upper[(j + 1) % nb]
            outer_triangle(a, q, p, zone, weld)
            j += 1


connect_outer_rings(housing_ring, cuff_root, 'PVC', True)


# ------------------------------------------------------------------
# Fine gathered elastic storm cuff
#
# Each pucker has its own width, depth, shoulder balance, start height,
# length and small lean. The dense rings resolve narrow valleys and
# softer shoulders. The two elastic channels compress these gathers.
# ------------------------------------------------------------------

gather_rng = random.Random(721643)

widths = []

for i in range(PLEAT_COUNT):
    a = tau * i / PLEAT_COUNT

    widths.append(
        gather_rng.uniform(0.81, 1.19)
        * (1.0 + 0.077 * sin(5.0 * a + 0.31))
    )

width_total = sum(widths)

pleats = []
running = 0.0

for i, width in enumerate(widths):
    span = tau * width / width_total
    start = running

    pleats.append((
        start,
        span,
        gather_rng.uniform(0.72, 1.21),
        gather_rng.uniform(365.5, 378.5),
        gather_rng.uniform(385.5, 397.5),
        gather_rng.uniform(0.78, 1.16),
        gather_rng.uniform(0.275, 0.392),
        gather_rng.uniform(0.605, 0.755),
        gather_rng.uniform(-0.12, 0.12),
        gather_rng.uniform(0.0, tau),
    ))

    running += span


def gather_station(s, radius, amplitude, resolution):
    ring = []

    for i, spec in enumerate(pleats):
        (
            start, span, depth, begin, peak,
            shoulder_balance, f1, f2, lean, phase,
        ) = spec

        if resolution == 3:
            fractions = (0.0, f1, f2)
        else:
            fractions = (0.0, 0.5 * (f1 + f2))

        for k, f in enumerate(fractions):
            q = -0.5 * STEP + start + span * f
            a = q + SEAM_ANGLE

            rise = smooth(begin - 5.0, begin + 12.0, s)

            extent = (
                0.68
                + 0.32 * bell(s, peak, 13.0 + 3.0 * sin(phase))
            )

            amount = (
                (0.20 + 0.80 * rise)
                * extent
                * depth
            )

            if s >= 404.0:
                amount = (
                    0.81
                    + 0.19 * depth
                    + 0.08 * sin(phase + 0.60)
                )

            if k == 0:
                profile = -1.0
                valley = 1.0
            elif resolution == 3 and k == 1:
                profile = 0.47 * shoulder_balance
                valley = 0.075
            elif resolution == 3:
                profile = 0.52 / shoulder_balance
                valley = 0.050
            else:
                profile = 0.57 * shoulder_balance
                valley = 0.035

            local_amplitude = amplitude * amount

            # Longitudinal variation remains gentle enough for the
            # corresponding lining to follow the same narrow gathers.
            wander = (
                0.012 * sin(3.0 * a + 0.043 * (s - 365.4))
                + 0.006 * sin(7.0 * a - 0.021 * s)
            )

            wander += (
                span * lean
                * sin(pi * clamp((s - 365.4) / 47.5))
                * sin(pi * f)
            )

            wander *= 1.0 - smooth(402.0, 417.8, s)

            angle = a + 0.055 + wander

            broad_fade = 1.0 - smooth(396.0, 417.8, s)

            broad_shape = broad_fade * (
                1.30 * sin(3.0 * a + 0.63)
                + 0.78 * cos(5.0 * a - 0.44)
                + 0.37 * sin(7.0 * a + 1.1)
            )

            feeding = (
                0.43 * sin(10.0 * a + 0.62)
                * (1.0 - smooth(370.0, 388.0, s))
            )

            r = (
                radius
                + broad_shape
                + feeding
                + local_amplitude * profile
            )

            t = clamp((s - 365.4) / 54.6)

            cx = 1.30 + 1.25 * sin(pi * t)
            cy = -0.87 + 0.67 * cos(pi * t)

            edge_smooth = smooth(403.5, 417.8, s)
            flatten = lerp(0.971, 1.0, edge_smooth)

            x = cx + r * sin(angle)
            y = cy - r * cos(angle) * flatten

            wrist_wave = station_height(365.4, a) - 365.4

            z = s + (
                wrist_wave * (1.0 - smooth(365.4, 411.0, s))
                + (
                    1.34 * sin(5.0 * a + 0.32)
                    + 0.65 * cos(9.0 * a - 0.52)
                    + 0.42 * sin(15.0 * a + 0.67)
                )
                * smooth(365.4, 376.0, s)
                * (1.0 - smooth(399.7, 417.8, s))
            )

            z += (
                0.37 * sin(phase + 1.7 * f)
                * smooth(367.0, 380.0, s)
                * (1.0 - smooth(396.0, 405.65, s))
            )

            gather = valley * clamp(local_amplitude / 2.25)

            wear = (
                0.105
                + 0.51 * bell(s, 418.3, 3.6)
                + 0.19 * bell(s, 405.4, 2.1)
                + 0.13 * bell(s, 368.0, 4.8)
                + 0.13 * angular_bell(a, 0.89, 0.59)
                + 0.135 * max(0.0, profile)
                * clamp(local_amplitude / 1.85)
            )

            dirt = (
                0.075
                + 0.44 * gather
                + 0.24 * bell(s, 366.8, 3.0)
                + 0.27 * bell(s, 404.0, 1.8)
                + 0.17 * bell(s, 413.0, 1.5)
            )

            ring.append(
                add_outer(
                    make_sample(
                        x, y, z, wear, dirt,
                        q, s, 0.0, gather, angle,
                    )
                )
            )

    return ring


gather_profile = (
    (372.40, 66.70, 1.31, 3, 'CUFF'),
    (380.80, 66.10, 1.91, 3, 'CUFF'),
    (390.20, 64.15, 2.22, 3, 'CUFF'),
    (399.70, 57.85, 1.70, 3, 'CUFF'),
    (405.65, 54.08, 0.48, 2, 'CUFF_HEM'),
    (409.35, 55.52, 0.94, 2, 'CUFF_HEM'),
    (412.90, 54.79, 0.31, 2, 'CUFF_HEM'),
)

previous_ring = cuff_root

for s, radius, amplitude, resolution, zone in gather_profile:
    ring = gather_station(s, radius, amplitude, resolution)

    connect_outer_rings(previous_ring, ring, zone)
    previous_ring = ring


def smooth_mouth_sample(s, radius, i):
    q = -0.5 * STEP + tau * i / MOUTH_N
    a = q + SEAM_ANGLE
    angle = a + 0.055

    t = clamp((s - 365.4) / 54.6)

    cx = 1.30 + 1.25 * sin(pi * t)
    cy = -0.87 + 0.67 * cos(pi * t)

    x = cx + radius * sin(angle)
    y = cy - radius * cos(angle)

    wear = (
        0.105
        + 0.51 * bell(s, 418.3, 3.6)
        + 0.19 * bell(s, 405.4, 2.1)
        + 0.13 * angular_bell(a, 0.89, 0.59)
    )

    dirt = (
        0.075
        + 0.27 * bell(s, 404.0, 1.8)
        + 0.17 * bell(s, 413.0, 1.5)
    )

    return make_sample(
        x, y, s, wear, dirt, q, s, 0.0, 0.0, angle
    )


mouth_ring = [
    add_outer(smooth_mouth_sample(417.8, 56.0, i))
    for i in range(MOUTH_N)
]

connect_outer_rings(previous_ring, mouth_ring, 'CUFF_HEM')


# ------------------------------------------------------------------
# Outer topology and shared offset field
#
# The lining is generated exclusively from the finished outer vertices.
# No independently evaluated inner profile or separate cuff is used.
# All triangles, angular transitions, seam samples and folds correspond
# one-to-one across the two walls.
# ------------------------------------------------------------------

outer_count = len(outer_points)

outer_tree = BVHTree.FromPolygons(
    outer_points,
    outer_faces,
    all_triangles=True,
    epsilon=0.0,
)

neighbours = [set() for _ in range(outer_count)]
vertex_faces = [[] for _ in range(outer_count)]
outer_edges = set()

weighted_normals = [
    Vector((0.0, 0.0, 0.0))
    for _ in range(outer_count)
]

radials = []

for data in outer_data:
    angle = data[6]
    radials.append(Vector((sin(angle), -cos(angle), 0.0)))

for fi, tri in enumerate(outer_faces):
    a, b, c = tri

    p = outer_points[a]
    q = outer_points[b]
    r = outer_points[c]

    normal = (q - p).cross(r - p)

    if normal.length < 1.0e-8:
        raise RuntimeError("Zero area in finished outer wall")

    unit = normal.normalized()

    for k in range(3):
        v = tri[k]
        w = tri[(k + 1) % 3]
        u = tri[(k + 2) % 3]

        neighbours[v].add(w)
        neighbours[v].add(u)
        vertex_faces[v].append(fi)

        outer_edges.add((min(v, w), max(v, w)))

        e1 = outer_points[w] - outer_points[v]
        e2 = outer_points[u] - outer_points[v]

        angle_weight = math.atan2(
            e1.cross(e2).length,
            e1.dot(e2),
        )

        weighted_normals[v] += unit * angle_weight


for i, normal in enumerate(weighted_normals):
    if normal.length < 1.0e-8:
        weighted_normals[i] = radials[i].copy()
    else:
        normal.normalize()

        if normal.dot(radials[i]) < 0.0:
            normal.negate()


# Regularize the offset direction across short edges. The actual
# outer surface remains completely unchanged.
smoothed_normals = [n.copy() for n in weighted_normals]

for iteration in range(3):
    next_normals = []

    for i, normal in enumerate(smoothed_normals):
        total = normal * 2.0
        weight = 2.0

        for j in neighbours[i]:
            distance = (outer_points[j] - outer_points[i]).length
            influence = 1.0 / (1.0 + (distance / 5.5) ** 2)

            total += smoothed_normals[j] * influence
            weight += influence

        total /= weight

        if total.length < 1.0e-8:
            total = radials[i].copy()
        else:
            total.normalize()

        next_normals.append(total)

    smoothed_normals = next_normals


def closest_distance(tree, point):
    hit = tree.find_nearest(point)

    if hit is None or hit[0] is None:
        raise RuntimeError("Failed to query cloth clearance")

    return hit[3]


def check_surface_self_intersection(points, triangles, tree):
    # Shared edges and shared vertices are the intended connectivity.
    for a, b in tree.overlap(tree):
        if a >= b:
            continue

        fa = triangles[a]
        fb = triangles[b]

        if (
            fa[0] in fb
            or fa[1] in fb
            or fa[2] in fb
        ):
            continue

        return a, b

    return None


outer_overlap = check_surface_self_intersection(
    outer_points, outer_faces, outer_tree
)

if outer_overlap is not None:
    raise RuntimeError(
        "Outer cloth intersects itself at triangles "
        + str(outer_overlap)
    )


def offset_direction(index, normal_weight):
    s = outer_data[index][3]
    radial = radials[index]

    # Keep the two edges level and circular.
    edge_influence = (
        smooth(1.45, 18.0, s)
        * (1.0 - smooth(409.35, 417.8, s))
    )

    normal = smoothed_normals[index]

    # Limit tangential drift where the fold radius is smaller than
    # the fabric thickness. This also protects narrow weld shoulders.
    blend = normal_weight * edge_influence

    if s >= 365.4:
        blend *= 0.72

    if 307.0 <= s <= 332.0:
        blend *= 0.48

    direction = radial.lerp(normal, blend)

    if direction.length < 1.0e-8:
        return radial.copy()

    direction.normalize()

    if direction.dot(radial) < 0.76:
        direction = direction.lerp(radial, 0.53).normalized()

    return direction


def initial_offset(s):
    if s < 0.01:
        return 3.16

    if s < 0.70:
        return 4.35

    if s < 1.60:
        return 4.62

    if s <= 11.60:
        return 3.90

    if s >= 417.79:
        return 3.35

    if s >= 365.4:
        return 3.34

    return 3.24


def make_inner_point(i, direction, distance):
    point = outer_points[i] - direction * distance

    if outer_data[i][3] == 0.0:
        point.z = 0.0

    return point


def solve_point_offset(i, direction, initial, target):
    # Measure distance to the complete triangulated garment, including
    # neighbouring fold banks and the edges of the reflective tape.
    distance = max(initial, MIN_OFFSET + 0.025)

    point = make_inner_point(i, direction, distance)

    if closest_distance(outer_tree, point) >= target:
        return point, distance

    lower = distance
    upper = distance

    for _ in range(64):
        upper += 0.30

        point = make_inner_point(i, direction, upper)
        measured = closest_distance(outer_tree, point)

        if measured >= target:
            break

        lower = upper
    else:
        raise RuntimeError(
            "Could not find a safe inward offset for point "
            + str(i)
        )

    for _ in range(13):
        middle = 0.5 * (lower + upper)
        point = make_inner_point(i, direction, middle)

        if closest_distance(outer_tree, point) >= target:
            upper = middle
        else:
            lower = middle

    upper += 0.018

    return make_inner_point(i, direction, upper), upper


def interior_segment_distance_squared(p0, p1, q0, q1):
    # Distance between the interiors of two line segments.
    # Endpoint cases are already covered by vertex-to-surface tests.
    u = p1 - p0
    v = q1 - q0
    w = p0 - q0

    aa = u.dot(u)
    bb = u.dot(v)
    cc = v.dot(v)
    dd = u.dot(w)
    ee = v.dot(w)

    denominator = aa * cc - bb * bb

    if denominator <= 1.0e-10 * max(aa * cc, 1.0):
        return None

    s = (bb * ee - cc * dd) / denominator
    t = (aa * ee - bb * dd) / denominator

    if not (0.0 < s < 1.0 and 0.0 < t < 1.0):
        return None

    delta = w + u * s - v * t
    return delta.length_squared


def clearance_violations(inner_points, inner_tree, limit):
    # Test vertices in both directions and interior edge pairs.
    # Together with triangle intersection testing this also catches
    # a narrow outer ridge approaching the middle of a lining face.
    corrections = {}

    def require(index, amount):
        corrections[index] = max(
            corrections.get(index, 0.0),
            amount,
        )

    for i, point in enumerate(inner_points):
        distance = closest_distance(outer_tree, point)

        if distance < limit:
            require(i, limit - distance + 0.14)

    for point in outer_points:
        nearest = inner_tree.find_nearest(point)

        if nearest[0] is None:
            raise RuntimeError("Failed reverse clearance query")

        if nearest[3] < limit:
            amount = limit - nearest[3] + 0.14

            for i in outer_faces[nearest[2]]:
                require(i, amount)

    limit_squared = limit * limit

    for ia, ib in outer_edges:
        p0 = inner_points[ia]
        p1 = inner_points[ib]

        midpoint = (p0 + p1) * 0.5
        search_radius = 0.5 * (p1 - p0).length + limit + 0.002

        nearby = outer_tree.find_nearest_range(
            midpoint,
            search_radius,
        )

        seen = set()

        for hit in nearby:
            tri = outer_faces[hit[2]]

            for k in range(3):
                a = tri[k]
                b = tri[(k + 1) % 3]

                key = (min(a, b), max(a, b))

                if key in seen:
                    continue

                seen.add(key)

                distance_squared = interior_segment_distance_squared(
                    p0, p1, outer_points[a], outer_points[b]
                )

                if (
                    distance_squared is not None
                    and distance_squared < limit_squared
                ):
                    distance = math.sqrt(max(0.0, distance_squared))
                    amount = limit - distance + 0.14

                    require(ia, amount)
                    require(ib, amount)

    return corrections


def build_matching_lining(normal_weight):
    directions = [
        offset_direction(i, normal_weight)
        for i in range(outer_count)
    ]

    distances = []
    inner_points = []

    for i in range(outer_count):
        s = outer_data[i][3]

        point, distance = solve_point_offset(
            i,
            directions[i],
            initial_offset(s),
            TARGET_CLEARANCE,
        )

        inner_points.append(point)
        distances.append(distance)

    # Prevent abrupt thickness changes between adjacent points.
    # Only increase distances, preserving the minimum offset.
    for iteration in range(4):
        new_distances = list(distances)

        for a, b in outer_edges:
            edge_length = (outer_points[a] - outer_points[b]).length
            allowed_change = 0.58 * edge_length + 0.10

            if outer_data[a][3] > 1.45 and outer_data[a][3] < 417.79:
                new_distances[a] = max(
                    new_distances[a],
                    distances[b] - allowed_change,
                )

            if outer_data[b][3] > 1.45 and outer_data[b][3] < 417.79:
                new_distances[b] = max(
                    new_distances[b],
                    distances[a] - allowed_change,
                )

        for i, distance in enumerate(new_distances):
            if distance > distances[i] + 1.0e-6:
                point, distance = solve_point_offset(
                    i, directions[i], distance, TARGET_CLEARANCE,
                )

                inner_points[i] = point
                distances[i] = distance

    for iteration in range(10):
        inner_tree = BVHTree.FromPolygons(
            inner_points,
            outer_faces,
            all_triangles=True,
            epsilon=0.0,
        )

        self_hit = check_surface_self_intersection(
            inner_points, outer_faces, inner_tree
        )

        if self_hit is not None:
            return None

        corrections = {}

        intersections = outer_tree.overlap(inner_tree)

        for outer_index, inner_index in intersections:
            for i in outer_faces[inner_index]:
                corrections[i] = max(
                    corrections.get(i, 0.0), 0.65
                )

        if not intersections:
            corrections = clearance_violations(
                inner_points, inner_tree, MIN_CLEARANCE + 0.035
            )

        if not corrections:
            return inner_points, directions, distances, inner_tree

        for i, amount in corrections.items():
            if outer_data[i][3] >= 417.79:
                return None

            distance = distances[i] + max(0.20, amount * 1.35)

            point, distance = solve_point_offset(
                i, directions[i], distance, TARGET_CLEARANCE,
            )

            inner_points[i] = point
            distances[i] = distance

    return None


# Use the local surface normals wherever the curvature permits.
# Progressively constrain tangential movement if offsetting a tight
# concavity would fold the inner triangulation over itself.
lining_result = None

for weight in (0.90, 0.68, 0.46, 0.24, 0.10, 0.0):
    result = build_matching_lining(weight)

    if result is not None:
        lining_result = result
        accepted_normal_weight = weight
        break

if lining_result is None:
    raise RuntimeError(
        "Unable to construct a non-intersecting lining "
        "with the required minimum clearance"
    )

inner_points, offset_directions, offset_distances, inner_tree = (
    lining_result
)


# ------------------------------------------------------------------
# Mandatory independent lining validation
# ------------------------------------------------------------------

minimum_vertex_clearance = float('inf')
minimum_paired_offset = float('inf')

for i, point in enumerate(inner_points):
    separation = (outer_points[i] - point).length

    minimum_paired_offset = min(
        minimum_paired_offset, separation
    )

    if separation < MIN_OFFSET - 0.0001:
        raise RuntimeError(
            "Lining offset below 3 mm at vertex "
            + str(i)
            + " (" + str(separation) + " mm)"
        )

    inward = (outer_points[i] - point).dot(radials[i])

    if inward <= 0.0:
        raise RuntimeError(
            "Outward-facing lining offset at vertex " + str(i)
        )

    nearest = outer_tree.find_nearest(point)

    if nearest[0] is None:
        raise RuntimeError(
            "Missing outer surface near lining vertex " + str(i)
        )

    distance = nearest[3]

    minimum_vertex_clearance = min(
        minimum_vertex_clearance, distance
    )

    if distance < MIN_CLEARANCE:
        raise RuntimeError(
            "Lining clearance below 2 mm at vertex "
            + str(i)
            + " (" + str(distance) + " mm)"
        )

    if point.z < -0.0001 or point.z > 420.0001:
        raise RuntimeError("Lining escapes the garment height")

if outer_tree.overlap(inner_tree):
    raise RuntimeError("The lining crosses the outer fabric")

if clearance_violations(
    inner_points, inner_tree, MIN_CLEARANCE
):
    raise RuntimeError(
        "A lining edge or face violates the 2 mm clearance"
    )

if check_surface_self_intersection(
    inner_points, outer_faces, inner_tree
) is not None:
    raise RuntimeError("The lining intersects itself")


# ------------------------------------------------------------------
# Matched inner triangulation and the two permitted edge returns
# ------------------------------------------------------------------

points = [p.copy() for p in outer_points]
points.extend(p.copy() for p in inner_points)

vertex_data = list(outer_data)
vertex_data.extend(outer_data)

faces = []
regions = []


def final_triangle(a, b, c, zone, weld=0.0):
    if len({a, b, c}) != 3:
        raise RuntimeError("Degenerate final triangle")

    faces.append((a, b, c))
    regions.append((zone, weld))


def final_quad(a, b, c, d, zone):
    ac = (points[a] - points[c]).length_squared
    bd = (points[b] - points[d]).length_squared

    if ac <= bd:
        final_triangle(a, b, c, zone)
        final_triangle(a, c, d, zone)
    else:
        final_triangle(a, b, d, zone)
        final_triangle(b, c, d, zone)


for tri, region in zip(outer_faces, outer_regions):
    a, b, c = tri
    zone, weld = region

    final_triangle(a, b, c, zone, weld)

    inside_zone = (
        'CUFF_IN'
        if zone in ('CUFF', 'CUFF_HEM')
        else 'LINING'
    )

    final_triangle(
        c + outer_count,
        b + outer_count,
        a + outer_count,
        inside_zone,
    )


# Lower hem. This is the only lower connection between the walls.
for i in range(len(bottom_ring)):
    j = (i + 1) % len(bottom_ring)

    a = bottom_ring[i]
    b = bottom_ring[j]

    final_quad(
        a + outer_count,
        b + outer_count,
        b,
        a,
        'PVC',
    )


def add_roll_ring(s, radius):
    ring = []

    for i in range(MOUTH_N):
        sample = smooth_mouth_sample(s, radius, i)

        ring.append(len(points))
        points.append(sample[0])
        vertex_data.append(sample[1])

    return ring


def connect_return_rings(a, b, zone):
    if len(a) != len(b):
        raise RuntimeError("Mismatched rolled-edge rings")

    for i in range(len(a)):
        j = (i + 1) % len(a)
        final_quad(a[i], a[j], b[j], b[i], zone)


# The smooth rolled wrist edge is the only upper connection.
roll_outer = add_roll_ring(419.40, 55.65)
roll_crown = add_roll_ring(420.00, 54.40)
roll_inner = add_roll_ring(419.48, 53.15)

inner_mouth = [index + outer_count for index in mouth_ring]

connect_return_rings(mouth_ring, roll_outer, 'CUFF_HEM')
connect_return_rings(roll_outer, roll_crown, 'CUFF_HEM')
connect_return_rings(roll_crown, roll_inner, 'CUFF_HEM')
connect_return_rings(roll_inner, inner_mouth, 'CUFF_HEM')


# ------------------------------------------------------------------
# Validate the complete closed cloth thickness
# ------------------------------------------------------------------

if len(faces) > TRIANGLE_LIMIT:
    raise RuntimeError(
        "Triangle budget exceeded: " + str(len(faces))
    )

edge_uses = {}
volume6 = 0.0

for a, b, c in faces:
    p = points[a]
    q = points[b]
    r = points[c]

    area_vector = (q - p).cross(r - p)

    if area_vector.length < 1.0e-7:
        raise RuntimeError("Zero-area triangle in finished sleeve")

    volume6 += p.dot(q.cross(r))

    for x, y in ((a, b), (b, c), (c, a)):
        key = (min(x, y), max(x, y))

        if key not in edge_uses:
            edge_uses[key] = [0, 0]

        edge_uses[key][0] += 1
        edge_uses[key][1] += 1 if x < y else -1

for edge, usage in edge_uses.items():
    count, winding = usage

    if count != 2 or winding != 0:
        raise RuntimeError(
            "Non-manifold or inconsistent edge " + str(edge)
        )

if volume6 < 0.0:
    faces = [(c, b, a) for a, b, c in faces]

if abs(volume6) < 1.0:
    raise RuntimeError("The finished cloth has no enclosed volume")

final_tree = BVHTree.FromPolygons(
    points,
    faces,
    all_triangles=True,
    epsilon=0.0,
)

final_overlap = check_surface_self_intersection(
    points, faces, final_tree
)

if final_overlap is not None:
    raise RuntimeError(
        "Finished garment intersects itself at triangles "
        + str(final_overlap)
    )

# Confirm the inner and outer walls connect only at their two borders.
bottom_set = set(bottom_ring)
mouth_set = set(mouth_ring)

for a, b in edge_uses:
    if a < outer_count and outer_count <= b < 2 * outer_count:
        if a not in bottom_set or b - outer_count not in bottom_set:
            raise RuntimeError("Unexpected connection between cloth walls")


# ------------------------------------------------------------------
# Mesh assembly and material attributes
# ------------------------------------------------------------------

base_indices = [
    i for i, p in enumerate(points)
    if abs(p.z) < 1.0e-7
]

base_cx = 0.5 * (
    min(points[i].x for i in base_indices)
    + max(points[i].x for i in base_indices)
)

base_cy = 0.5 * (
    min(points[i].y for i in base_indices)
    + max(points[i].y for i in base_indices)
)

verts = [
    (
        (p.x - base_cx) * 0.001,
        (p.y - base_cy) * 0.001,
        p.z * 0.001,
    )
    for p in points
]

mesh = bpy.data.meshes.new("OilskinSleeve")
mesh.from_pydata(verts, [], faces)
mesh.update()

for polygon in mesh.polygons:
    polygon.use_smooth = True


def float_attribute(name, domain, values):
    attribute = mesh.attributes.new(
        name=name,
        type='FLOAT',
        domain=domain,
    )

    attribute.data.foreach_set("value", values)
    return attribute


handling = [d[0] for d in vertex_data]
compression = [d[1] for d in vertex_data]
tape_lift = [d[4] for d in vertex_data]
gather_residue = [d[5] for d in vertex_data]

fabric_coordinates = [
    (cos(d[2]), sin(d[2]), d[3] * 0.001)
    for d in vertex_data
]

film_faces = [
    1.0 if zone == 'FILM' else 0.0
    for zone, weld in regions
]

cuff_faces = [
    1.0 if zone in ('CUFF', 'CUFF_HEM', 'CUFF_IN') else 0.0
    for zone, weld in regions
]

lining_faces = [
    1.0 if zone in ('LINING', 'CUFF_IN') else 0.0
    for zone, weld in regions
]

hem_faces = [
    1.0 if zone == 'CUFF_HEM' else 0.0
    for zone, weld in regions
]

weld_faces = [
    weld if zone == 'PVC' else 0.0
    for zone, weld in regions
]

float_attribute("HandlingWear", 'POINT', handling)
float_attribute("FoldResidue", 'POINT', compression)
float_attribute("TapeLift", 'POINT', tape_lift)
float_attribute("GatherResidue", 'POINT', gather_residue)

float_attribute("ReflectiveFilm", 'FACE', film_faces)
float_attribute("StormCuff", 'FACE', cuff_faces)
float_attribute("TextileBacking", 'FACE', lining_faces)
float_attribute("WeldPressure", 'FACE', weld_faces)
float_attribute("CuffHem", 'FACE', hem_faces)

fabric_attr = mesh.attributes.new(
    name="FabricDirection",
    type='FLOAT_VECTOR',
    domain='POINT',
)

fabric_attr.data.foreach_set(
    "vector",
    [component for vector in fabric_coordinates for component in vector],
)

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > TRIANGLE_LIMIT:
    raise RuntimeError("Final mesh exceeds 10000 triangles")

if abs(min(v.co.z for v in mesh.vertices)) > 0.000001:
    raise RuntimeError("The elbow does not rest on z=0")

if abs(max(v.co.z for v in mesh.vertices) - 0.420) > 0.000001:
    raise RuntimeError("The sleeve height is incorrect")

obj = bpy.data.objects.new("OilskinSleeve", mesh)
bpy.context.scene.collection.objects.link(obj)


# ------------------------------------------------------------------
# Procedural material for the single texture set
# ------------------------------------------------------------------

mat = bpy.data.materials.new("OilskinSleeve | Wet Atlantic Oilskin")
mat.use_nodes = True
mat.diffuse_color = (0.755, 0.425, 0.014, 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()


def node(kind, label=""):
    n = nodes.new(kind)

    if label:
        n.label = label

    return n


def assign(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def operation(mode, a, b=None, label=""):
    n = node("ShaderNodeMath", label)
    n.operation = mode

    assign(n.inputs[0], a)

    if b is not None:
        assign(n.inputs[1], b)

    return n.outputs[0]


def add(a, b):
    return operation('ADD', a, b)


def sub(a, b):
    return operation('SUBTRACT', a, b)


def mul(a, b):
    return operation('MULTIPLY', a, b)


def divide(a, b):
    return operation('DIVIDE', a, b)


def absolute(a):
    return operation('ABSOLUTE', a)


def minimum(a, b):
    return operation('MINIMUM', a, b)


def maximum(a, b):
    return operation('MAXIMUM', a, b)


def saturate(a):
    return minimum(maximum(a, 0.0), 1.0)


def invert(a):
    return sub(1.0, a)


def square(a):
    return mul(a, a)


def scalar_mix(a, b, factor):
    return add(a, mul(sub(b, a), factor))


def remap(value, low, high, out_low=0.0, out_high=1.0, label=""):
    n = node("ShaderNodeMapRange", label)

    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True

    assign(n.inputs["Value"], value)
    assign(n.inputs["From Min"], low)
    assign(n.inputs["From Max"], high)
    assign(n.inputs["To Min"], out_low)
    assign(n.inputs["To Max"], out_high)

    return n.outputs["Result"]


def mix_color(a, b, factor, label=""):
    n = node("ShaderNodeMix", label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    n.clamp_result = False

    assign(n.inputs[0], factor)
    assign(n.inputs[6], a)
    assign(n.inputs[7], b)

    return n.outputs[2]


def vector_math(mode, a, b, label=""):
    n = node("ShaderNodeVectorMath", label)
    n.operation = mode

    assign(n.inputs[0], a)
    assign(n.inputs[1], b)

    return n.outputs["Vector"]


def scaled_vector(v, scale):
    return vector_math('MULTIPLY', v, scale)


def combine_vector(x, y, z, label=""):
    n = node("ShaderNodeCombineXYZ", label)

    assign(n.inputs["X"], x)
    assign(n.inputs["Y"], y)
    assign(n.inputs["Z"], z)

    return n.outputs["Vector"]


def noise(v, scale, detail, roughness, distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'

    assign(n.inputs["Vector"], v)
    assign(n.inputs["Scale"], scale)
    assign(n.inputs["Detail"], detail)
    assign(n.inputs["Roughness"], roughness)
    assign(n.inputs["Distortion"], distortion)

    return n.outputs["Fac"]


def attr(name, vector=False):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector" if vector else "Fac"]


def cosine_pattern(phase):
    return add(0.5, mul(0.5, operation('COSINE', phase)))


def narrow_line(distance, core, edge):
    return invert(remap(distance, core, edge))


def bump_node(height, distance, strength, previous=None, label=""):
    n = node("ShaderNodeBump", label)

    assign(n.inputs["Height"], height)
    assign(n.inputs["Distance"], distance)
    assign(n.inputs["Strength"], strength)

    if previous is not None:
        assign(n.inputs["Normal"], previous)

    return n.outputs["Normal"]


# ------------------------------------------------------------------
# Coordinates and garment regions
# ------------------------------------------------------------------

coords = node("ShaderNodeTexCoord", "Metre-scale object coordinates")
position = coords.outputs["Object"]

xyz = node("ShaderNodeSeparateXYZ", "Local surface position")
links.new(position, xyz.inputs[0])

px = xyz.outputs["X"]
py = xyz.outputs["Y"]
pz = xyz.outputs["Z"]

wear = attr("HandlingWear")
fold_dirt = attr("FoldResidue")
film = attr("ReflectiveFilm")
cuff = attr("StormCuff")
inside = attr("TextileBacking")
weld = attr("WeldPressure")
hem = attr("CuffHem")
peeling = attr("TapeLift")
gather = attr("GatherResidue")

cloth = attr("FabricDirection", True)

separate = node("ShaderNodeSeparateXYZ", "Continuous fabric coordinates")
links.new(cloth, separate.inputs[0])

angle = operation(
    'ARCTAN2',
    separate.outputs["Y"],
    separate.outputs["X"],
    "Angular fabric direction",
)

station = separate.outputs["Z"]
fabric_angle = add(angle, SEAM_ANGLE)

outside = invert(inside)
yellow_area = mul(outside, invert(film))
outer_cuff = mul(cuff, outside)

facing = operation('COSINE', sub(fabric_angle, 0.63))
outer_side = remap(facing, -0.34, 0.91, 0.10, 1.0)
low_splash = invert(remap(station, 0.015, 0.183))

cloud = noise(position, 11.0, 4.0, 0.61, 0.17, "Weathered pigment")
mottle = noise(position, 48.0, 4.2, 0.64, 0.23, "Coating mottling")
fine = noise(position, 335.0, 3.2, 0.65, 0.07, "Embedded fine grit")
grain = noise(position, 1480.0, 2.0, 0.57, 0.0, "PVC micrograin")


def fabric_stroke(
    centre_angle,
    centre_height,
    half_width,
    half_length,
    slope,
    bend,
    breakup=None,
):
    ds = sub(station, centre_height)

    drifting = add(
        centre_angle,
        add(
            mul(ds, slope),
            mul(square(divide(ds, half_length)), bend),
        ),
    )

    delta = sub(fabric_angle, drifting)
    along = absolute(divide(ds, half_length))

    across = mul(
        operation(
            'SQRT',
            maximum(
                mul(2.0, sub(1.0, operation('COSINE', delta))),
                0.0,
            ),
        ),
        0.080,
    )

    if breakup is not None:
        across = add(
            across,
            mul(sub(breakup, 0.5), half_width * 0.78),
        )

    taper = sub(1.0, mul(square(along), 0.68))
    width = mul(half_width, maximum(taper, 0.15))

    cross_mask = invert(remap(divide(across, width), 0.36, 1.15))
    length_mask = invert(remap(along, 0.62, 1.0))

    return mul(cross_mask, length_mask)


# ------------------------------------------------------------------
# Yellow PVC pigment, crease grime and weld pressure
# ------------------------------------------------------------------

pigment = remap(
    add(mul(cloud, 0.72), mul(mottle, 0.28)),
    0.24, 0.76,
)

color = mix_color(
    (0.616, 0.320, 0.008, 1.0),
    (0.895, 0.548, 0.022, 1.0),
    pigment,
    "Heavy yellow commercial oilskin",
)

color = mix_color(
    color,
    (0.413, 0.203, 0.008, 1.0),
    mul(weld, 0.49),
    "Heat-welded overlapping sheet",
)

dirt_breakup = remap(
    add(mul(mottle, 0.72), mul(fine, 0.28)),
    0.27, 0.70, 0.26, 0.96,
)

dirt = mul(mul(fold_dirt, dirt_breakup), yellow_area)

color = mix_color(
    color,
    (0.144, 0.098, 0.023, 1.0),
    mul(dirt, 0.72),
    "Deposits in the deep cloth folds",
)

cuff_fade = mul(
    outer_cuff,
    add(0.045, mul(remap(mottle, 0.38, 0.72), 0.095)),
)

color = mix_color(
    color,
    (0.881, 0.572, 0.061, 1.0),
    cuff_fade,
    "Faded yellow elastic housing",
)

gather_grime = mul(
    mul(gather, outer_cuff),
    remap(fine, 0.23, 0.75, 0.31, 0.82),
)

color = mix_color(
    color,
    (0.196, 0.111, 0.018, 1.0),
    mul(gather_grime, 0.58),
    "Grime inside tightly gathered fabric",
)


# ------------------------------------------------------------------
# Worn cuff binding and textile backing
# ------------------------------------------------------------------

hem_distance = absolute(sub(station, 0.4187))

hem_edge = mul(
    hem,
    invert(remap(hem_distance, 0.00055, 0.0042)),
)

hem_breakup = noise(
    scaled_vector(position, (2.8, 2.8, 0.75)),
    113.0, 3.4, 0.64, 0.14,
    "Abrasion along the folded cuff edge",
)

hem_wear = mul(
    hem_edge,
    remap(
        add(mul(hem_breakup, 0.69), mul(fine, 0.31)),
        0.36, 0.67, 0.22, 0.98,
    ),
)

color = mix_color(
    color,
    (0.621, 0.462, 0.155, 1.0),
    mul(hem_wear, 0.84),
    "Worn yellow binding",
)

hem_fibres = mul(
    hem_wear,
    remap(add(mul(fine, 0.67), mul(grain, 0.33)), 0.54, 0.70),
)

color = mix_color(
    color,
    (0.315, 0.257, 0.136, 1.0),
    mul(hem_fibres, 0.81),
    "Exposed textile flecks",
)

backing_color = mix_color(
    (0.158, 0.104, 0.036, 1.0),
    (0.365, 0.251, 0.086, 1.0),
    remap(pigment, 0.12, 0.88),
    "Dull textile backing",
)

backing_color = mix_color(
    backing_color,
    (0.460, 0.311, 0.063, 1.0),
    mul(cuff, 0.36),
    "Returned yellow cuff fabric",
)

backing_color = mix_color(
    backing_color,
    (0.100, 0.071, 0.029, 1.0),
    mul(mul(fold_dirt, dirt_breakup), 0.48),
    "Ingrained lining dirt",
)

color = mix_color(color, backing_color, inside)


# ------------------------------------------------------------------
# Silver-grey reflective tape
# ------------------------------------------------------------------

tape_phase_a = add(mul(angle, 238.0), mul(station, 3420.0))
tape_phase_b = sub(mul(angle, 238.0), mul(station, 3420.0))

prism_a = cosine_pattern(tape_phase_a)
prism_b = cosine_pattern(tape_phase_b)
prisms = mul(prism_a, prism_b)

tape_warp = cosine_pattern(mul(angle, 486.0))
tape_weft = cosine_pattern(mul(station, 7300.0))

tape_weave = add(mul(tape_warp, 0.49), mul(tape_weft, 0.51))

tape_base = mix_color(
    (0.302, 0.345, 0.352, 1.0),
    (0.675, 0.716, 0.708, 1.0),
    remap(add(mul(mottle, 0.68), mul(fine, 0.32)), 0.23, 0.76),
    "Silver-grey reflective carrier",
)

tape_base = mix_color(
    tape_base,
    (0.850, 0.876, 0.857, 1.0),
    mul(prisms, 0.39),
    "Crossed microprismatic cells",
)

tape_base = mix_color(
    tape_base,
    (0.264, 0.303, 0.303, 1.0),
    mul(invert(tape_weave), 0.20),
    "Fine woven tape reinforcement",
)

tape_distance = minimum(
    absolute(sub(station, 0.307)),
    absolute(sub(station, 0.332)),
)

tape_border = narrow_line(tape_distance, 0.00018, 0.00119)

tape_base = mix_color(
    tape_base,
    (0.218, 0.233, 0.211, 1.0),
    mul(tape_border, 0.47),
    "Sealed tape edges",
)

lifted_film = mul(film, peeling)

tape_base = mix_color(
    tape_base,
    (0.272, 0.252, 0.191, 1.0),
    mul(mul(peeling, tape_border), 0.82),
    "Dirty adhesive beneath lifted margins",
)

tape_scuff_field = noise(
    scaled_vector(position, (2.2, 2.2, 8.3)),
    65.0, 3.3, 0.64, 0.14,
    "Horizontal reflective film abrasion",
)

film_damage = remap(
    add(
        add(mul(tape_scuff_field, 0.49), mul(fine, 0.27)),
        add(mul(mottle, 0.24), mul(peeling, 0.13)),
    ),
    0.565, 0.689,
)

film_damage = mul(
    film_damage,
    remap(cloud, 0.25, 0.66, 0.31, 1.0),
)

tape_scrape = maximum(
    fabric_stroke(-0.94, 0.318, 0.0045, 0.011, 17.0, 0.022, fine),
    fabric_stroke(0.74, 0.322, 0.0055, 0.010, -20.0, -0.015, fine),
)

tape_scrape = mul(
    tape_scrape,
    remap(tape_scuff_field, 0.36, 0.62, 0.08, 0.93),
)

film_damage = saturate(add(film_damage, mul(tape_scrape, 0.86)))

tape_base = mix_color(
    tape_base,
    (0.145, 0.162, 0.154, 1.0),
    mul(film_damage, 0.76),
    "Scuffed and missing reflective cells",
)

color = mix_color(color, tape_base, film)


# ------------------------------------------------------------------
# Material-space stitching
# ------------------------------------------------------------------

def stitch_row(centre, repeats, phase_shift, half_width, variation):
    drift = mul(sub(variation, 0.5), 0.00031)

    distance = absolute(sub(station, add(centre, drift)))

    phase = add(mul(angle, float(repeats)), phase_shift)

    unit = divide(phase, tau)
    local = sub(operation('FRACT', add(unit, 0.5)), 0.5)

    along = absolute(local)

    transverse = divide(distance, half_width)
    rounded_end = divide(maximum(sub(along, 0.270), 0.0), 0.120)

    cross_section = add(square(transverse), square(rounded_end))

    thread = invert(remap(cross_section, 0.21, 1.05))

    hole_along = divide(absolute(sub(along, 0.422)), 0.093)
    hole_across = divide(distance, half_width * 1.39)

    hole = invert(
        remap(add(square(hole_along), square(hole_across)), 0.08, 1.12)
    )

    channel = narrow_line(
        distance, half_width * 0.62, half_width * 2.55
    )

    return thread, hole, channel


thread_low, holes_low, channel_low = stitch_row(
    0.30920, 112, 0.32, 0.000365, mottle
)

thread_high, holes_high, channel_high = stitch_row(
    0.32980, 112, 1.72, 0.000365, mottle
)

thread = mul(film, maximum(thread_low, thread_high))
needle_holes = mul(film, maximum(holes_low, holes_high))
stitch_channel = mul(film, maximum(channel_low, channel_high))

thread_integrity = remap(
    add(mul(fine, 0.62), mul(mottle, 0.38)),
    0.23, 0.40, 0.36, 1.0,
)

thread = mul(
    thread,
    mul(thread_integrity, sub(1.0, mul(film_damage, 0.46))),
)

color = mix_color(
    color,
    (0.148, 0.164, 0.150, 1.0),
    mul(stitch_channel, 0.44),
    "Twin compressed sewing channels",
)

color = mix_color(
    color,
    (0.048, 0.055, 0.047, 1.0),
    mul(needle_holes, 0.92),
    "Recessed needle punctures",
)

thread_color = mix_color(
    (0.375, 0.382, 0.327, 1.0),
    (0.806, 0.806, 0.698, 1.0),
    remap(fine, 0.25, 0.75),
    "Weathered polyester thread",
)

color = mix_color(color, thread_color, mul(thread, 0.95))

cuff_thread_a, cuff_holes_a, cuff_channel_a = stitch_row(
    0.40565, 101, 0.72, 0.000295, mottle
)

cuff_thread_b, cuff_holes_b, cuff_channel_b = stitch_row(
    0.41290, 101, 1.14, 0.000295, mottle
)

cuff_thread = mul(
    outer_cuff, maximum(cuff_thread_a, cuff_thread_b)
)

cuff_holes = mul(
    outer_cuff, maximum(cuff_holes_a, cuff_holes_b)
)

cuff_channel = mul(
    outer_cuff, maximum(cuff_channel_a, cuff_channel_b)
)

color = mix_color(
    color,
    (0.252, 0.148, 0.020, 1.0),
    mul(cuff_channel, 0.45),
    "Compressed elastic pocket",
)

color = mix_color(
    color,
    (0.127, 0.078, 0.017, 1.0),
    mul(cuff_holes, 0.80),
    "Cuff needle holes",
)

color = mix_color(
    color,
    (0.712, 0.490, 0.110, 1.0),
    mul(cuff_thread, 0.87),
    "Worn yellow cuff stitching",
)


# ------------------------------------------------------------------
# Directional abrasion and grey contact transfer
# ------------------------------------------------------------------

scratch_coords = combine_vector(
    mul(add(px, mul(pz, 0.58)), 2.1),
    mul(sub(py, mul(pz, 0.27)), 2.8),
    mul(pz, 13.5),
    "Oblique dragged abrasion",
)

scratches = noise(
    scratch_coords, 53.0, 3.0, 0.59, 0.17,
    "Directional deck-gear scratches",
)

scrape_field = noise(
    position, 72.0, 4.0, 0.68, 0.30,
    "Abrasion islands",
)

contact = saturate(add(mul(wear, 1.30), mul(weld, 0.14)))

scrape_density = add(
    add(mul(scrape_field, 0.55), mul(scratches, 0.33)),
    add(mul(fine, 0.12), mul(contact, 0.225)),
)

scuff_fringe = remap(scrape_density, 0.735, 0.806)
scuff_core = remap(scrape_density, 0.793, 0.863)

scratch_lines = mul(
    remap(scratches, 0.690, 0.793),
    remap(scrape_field, 0.46, 0.67),
)

scuff_fringe = mul(scuff_fringe, contact)

scuff_core = mul(
    saturate(add(scuff_core, mul(scratch_lines, 0.72))),
    contact,
)

contact_strokes = (
    (0.96, 0.087, 0.0080, 0.025, -6.6, 0.042),
    (1.09, 0.098, 0.0038, 0.022, -7.0, 0.030),
    (-1.34, 0.146, 0.0067, 0.030, 5.4, -0.028),
    (-1.25, 0.153, 0.0025, 0.021, 5.9, -0.018),
    (-0.20, 0.202, 0.0042, 0.020, -8.0, 0.026),
    (0.63, 0.251, 0.0056, 0.025, 4.8, -0.037),
    (2.68, 0.123, 0.0072, 0.028, -5.7, 0.032),
    (-2.73, 0.225, 0.0047, 0.026, 6.1, 0.030),
    (1.58, 0.354, 0.0041, 0.015, -8.0, 0.014),
)

stroke_mask = 0.0

for centre, height, width, length, slope, bend in contact_strokes:
    stroke_mask = maximum(
        stroke_mask,
        fabric_stroke(
            centre, height, width, length, slope, bend, fine
        ),
    )

stroke_breakup = remap(
    add(mul(scrape_field, 0.46), mul(scratches, 0.54)),
    0.385, 0.627, 0.05, 1.0,
)

stroke_core = mul(stroke_mask, stroke_breakup)

scuff_core = saturate(
    add(scuff_core, mul(stroke_core, 0.91))
)

scuff_fringe = saturate(
    add(scuff_fringe, mul(stroke_mask, 0.52))
)

scuff_support = mul(outside, sub(1.0, mul(film, 0.50)))

scuff_fringe = mul(scuff_fringe, scuff_support)
scuff_core = mul(scuff_core, scuff_support)

color = mix_color(
    color,
    (0.610, 0.538, 0.291, 1.0),
    mul(scuff_fringe, 0.66),
    "Rubbed pigment fringe",
)

grey_scuff = mix_color(
    (0.076, 0.089, 0.083, 1.0),
    (0.300, 0.318, 0.291, 1.0),
    remap(fine, 0.29, 0.72),
    "Grey transferred deck grime",
)

color = mix_color(
    color,
    grey_scuff,
    mul(scuff_core, 0.90),
    "Dragged contact marks on outer edges",
)


# ------------------------------------------------------------------
# Localized dried brine and salt tide lines
# ------------------------------------------------------------------

salt_coords = scaled_vector(position, (1.08, 1.17, 0.79))

salt_cloud = noise(
    salt_coords, 24.0, 4.5, 0.65, 0.32,
    "Evaporated seawater boundaries",
)

salt_breakup = noise(
    position, 151.0, 3.5, 0.66, 0.17,
    "Fragmented salt crystals",
)

salt_field = add(mul(salt_cloud, 0.89), mul(salt_breakup, 0.11))
salt_boundary = absolute(sub(salt_field, 0.578))

salt_ring = invert(remap(salt_boundary, 0.004, 0.020))
salt_patches = remap(salt_field, 0.575, 0.690)

salt_distribution = remap(
    add(mul(cloud, 0.76), mul(mottle, 0.24)),
    0.458, 0.623,
)

salt_distribution = mul(
    salt_distribution,
    remap(salt_breakup, 0.33, 0.65, 0.12, 1.0),
)

salt_exposure = saturate(
    add(
        add(0.105, mul(low_splash, 0.36)),
        add(
            add(mul(wear, 0.26), mul(fold_dirt, 0.34)),
            mul(outer_side, 0.35),
        ),
    )
)

salt = mul(
    add(mul(salt_ring, 0.75), mul(salt_patches, 0.17)),
    mul(salt_distribution, salt_exposure),
)

brine_coords = combine_vector(
    mul(add(px, mul(pz, 0.105)), 2.40),
    mul(sub(py, mul(pz, 0.055)), 2.15),
    mul(pz, 0.53),
    "Lengthwise brine trails",
)

brine_noise = noise(
    brine_coords, 46.0, 4.0, 0.63, 0.21,
    "Dried water runoff",
)

brine_outline = narrow_line(
    absolute(sub(brine_noise, 0.613)), 0.004, 0.018
)

brine_crystals = mul(
    brine_outline,
    mul(
        remap(salt_breakup, 0.43, 0.68),
        mul(outer_side, remap(cloud, 0.42, 0.63)),
    ),
)

spray_specks = mul(
    remap(fine, 0.675, 0.792),
    mul(
        remap(salt_cloud, 0.535, 0.70),
        remap(grain, 0.42, 0.69),
    ),
)

salt = saturate(
    add(
        add(salt, mul(brine_crystals, 0.52)),
        mul(mul(spray_specks, salt_exposure), 0.42),
    )
)

salt = mul(salt, outside)

salt_color = mix_color(
    (0.532, 0.533, 0.432, 1.0),
    (0.830, 0.829, 0.732, 1.0),
    fine,
    "Pale marine salt",
)

color = mix_color(color, salt_color, salt)


# ------------------------------------------------------------------
# Fish slime, wiped residue and drainage streaks
# ------------------------------------------------------------------

drain_coords = scaled_vector(position, (1.65, 1.65, 0.32))

drainage = noise(
    drain_coords, 41.0, 4.0, 0.62, 0.24,
    "Vertical drainage streaks",
)

slime_cloud = noise(
    position, 20.0, 4.0, 0.65, 0.31,
    "Localized fish handling residue",
)

slime_field = add(
    add(mul(drainage, 0.49), mul(slime_cloud, 0.38)),
    mul(mottle, 0.13),
)

slime = remap(slime_field, 0.548, 0.683)

slime = mul(
    slime,
    saturate(add(0.34, add(mul(fold_dirt, 0.52), mul(wear, 0.46)))),
)

slime = mul(slime, mul(outside, add(0.25, mul(outer_side, 0.75))))

smear_coords = combine_vector(
    mul(add(px, mul(pz, 0.31)), 3.70),
    mul(sub(py, mul(pz, 0.16)), 3.15),
    mul(pz, 0.43),
    "Oblique wiped fish slime",
)

smear_noise = noise(
    smear_coords, 44.0, 3.5, 0.63, 0.19,
    "Organic drag marks",
)

smear_filaments = noise(
    scaled_vector(smear_coords, (2.80, 2.80, 0.78)),
    52.0, 2.5, 0.60, 0.10,
    "Fine filaments in slime",
)

smear_patch = remap(
    add(mul(slime_cloud, 0.69), mul(cloud, 0.31)),
    0.43, 0.63,
)

smear = remap(
    add(mul(smear_noise, 0.76), mul(smear_filaments, 0.24)),
    0.555, 0.675,
)

smear = mul(smear, mul(smear_patch, mul(outer_side, outside)))

smear_edge = narrow_line(
    absolute(sub(smear_noise, 0.602)), 0.006, 0.027
)

smear_edge = mul(
    smear_edge,
    mul(
        mul(smear_patch, outer_side),
        mul(outside, remap(smear_filaments, 0.32, 0.68)),
    ),
)

slime_strokes = (
    (0.37, 0.185, 0.0100, 0.048, -3.8, 0.056),
    (0.51, 0.181, 0.0027, 0.046, -3.9, 0.044),
    (0.26, 0.194, 0.0022, 0.036, -3.6, 0.057),
    (-0.87, 0.262, 0.0066, 0.036, 4.3, -0.037),
    (-0.78, 0.263, 0.0025, 0.033, 4.5, -0.036),
    (1.25, 0.124, 0.0060, 0.035, -3.2, 0.025),
    (2.38, 0.232, 0.0068, 0.046, 3.6, -0.042),
)

organic_strokes = 0.0

for centre, height, width, length, slope, bend in slime_strokes:
    organic_strokes = maximum(
        organic_strokes,
        fabric_stroke(
            centre, height, width, length, slope, bend, mottle
        ),
    )

organic_strokes = mul(
    organic_strokes,
    mul(
        outside,
        remap(
            add(mul(smear_noise, 0.73), mul(smear_filaments, 0.27)),
            0.30, 0.64, 0.25, 1.0,
        ),
    ),
)

smear = saturate(add(smear, mul(organic_strokes, 0.91)))

slime = saturate(
    add(
        add(slime, mul(smear, 0.89)),
        mul(smear_edge, 0.32),
    )
)

slime_color = mix_color(
    (0.105, 0.137, 0.061, 1.0),
    (0.383, 0.405, 0.208, 1.0),
    remap(mottle, 0.24, 0.72),
    "Olive-grey fish residue",
)

color = mix_color(
    color,
    slime_color,
    mul(slime, 0.43),
    "Thin wiped fish slime",
)

color = mix_color(
    color,
    (0.515, 0.516, 0.345, 1.0),
    mul(smear_edge, 0.17),
    "Pale dried residue edges",
)

wet_field = add(
    mul(
        noise(position, 23.0, 4.0, 0.61, 0.12, "Patchy wet coating"),
        0.68,
    ),
    mul(drainage, 0.32),
)

wet = remap(wet_field, 0.31, 0.66, 0.18, 1.0)
wet = mul(wet, outside)

bead_coords = scaled_vector(position, (1.0, 1.0, 0.82))

vor = node("ShaderNodeTexVoronoi", "Small surface water beads")
vor.voronoi_dimensions = '3D'
vor.feature = 'F1'
vor.distance = 'EUCLIDEAN'

assign(vor.inputs["Vector"], bead_coords)
assign(vor.inputs["Scale"], 288.0)
assign(vor.inputs["Randomness"], 1.0)

bead_radius = remap(mottle, 0.31, 0.72, 0.083, 0.238)
bead_dist = divide(vor.outputs["Distance"], bead_radius)

bead_profile = invert(remap(bead_dist, 0.04, 1.0))

bead_profile = mul(
    bead_profile,
    remap(fine, 0.30, 0.64, 0.16, 1.0),
)

beads = mul(bead_profile, wet)

color = mix_color(
    color,
    (0.218, 0.173, 0.044, 1.0),
    mul(mul(wet, yellow_area), 0.047),
    "Slight darkening beneath water",
)


# ------------------------------------------------------------------
# Roughness and metallic
# ------------------------------------------------------------------

roughness = add(
    0.280,
    add(
        mul(sub(mottle, 0.5), 0.108),
        mul(sub(grain, 0.5), 0.058),
    ),
)

roughness = sub(roughness, mul(wet, 0.104))
roughness = sub(roughness, mul(weld, 0.036))
roughness = add(roughness, mul(dirt, 0.14))

roughness = add(roughness, mul(outer_cuff, 0.024))
roughness = add(roughness, mul(gather_grime, 0.065))
roughness = scalar_mix(roughness, 0.443, hem_wear)
roughness = scalar_mix(roughness, 0.550, hem_fibres)

roughness = scalar_mix(
    roughness,
    add(0.56, mul(sub(fine, 0.5), 0.16)),
    inside,
)

film_roughness = add(
    0.260,
    add(
        mul(sub(prisms, 0.25), 0.095),
        mul(tape_border, 0.065),
    ),
)

film_roughness = add(
    film_roughness,
    mul(sub(tape_weave, 0.5), 0.065),
)

film_roughness = sub(film_roughness, mul(wet, 0.063))
film_roughness = scalar_mix(film_roughness, 0.485, film_damage)

roughness = scalar_mix(roughness, film_roughness, film)
roughness = scalar_mix(roughness, 0.458, lifted_film)

roughness = scalar_mix(roughness, 0.530, thread)
roughness = scalar_mix(roughness, 0.477, needle_holes)
roughness = scalar_mix(roughness, 0.476, cuff_thread)
roughness = scalar_mix(roughness, 0.426, cuff_holes)

roughness = scalar_mix(roughness, 0.475, scuff_fringe)
roughness = scalar_mix(roughness, 0.530, scuff_core)
roughness = scalar_mix(roughness, 0.629, salt)
roughness = scalar_mix(roughness, 0.094, slime)
roughness = scalar_mix(roughness, 0.078, smear)
roughness = scalar_mix(roughness, 0.067, beads)

roughness = minimum(maximum(roughness, 0.062), 0.75)

metallic = mul(film, add(0.175, mul(prisms, 0.120)))
metallic = mul(metallic, invert(mul(film_damage, 0.77)))
metallic = mul(metallic, invert(thread))
metallic = mul(metallic, invert(needle_holes))
metallic = mul(metallic, invert(scuff_core))
metallic = mul(metallic, invert(salt))
metallic = mul(metallic, invert(mul(slime, 0.67)))


# ------------------------------------------------------------------
# Baking normal structure
# ------------------------------------------------------------------

warp = cosine_pattern(mul(angle, 438.0))
weft = cosine_pattern(mul(station, 6540.0))

weave = add(mul(warp, 0.46), mul(weft, 0.54))

weave_visibility = add(
    add(0.16, mul(inside, 0.84)),
    add(mul(outer_cuff, 0.095), mul(hem_wear, 0.31)),
)

weave = mul(weave, mul(weave_visibility, invert(film)))

micro_height = add(mul(grain, 0.36), mul(fine, 0.135))
micro_height = add(micro_height, mul(weave, 0.42))

reflective_height = add(
    mul(prisms, 0.36),
    mul(tape_weave, 0.25),
)

micro_height = add(
    micro_height,
    mul(
        mul(film, reflective_height),
        invert(mul(film_damage, 0.85)),
    ),
)

normal = bump_node(
    micro_height,
    0.000068,
    0.33,
    label="Coated textile and woven reflective microstructure",
)

crease_coords = combine_vector(
    mul(add(px, mul(pz, 0.16)), 2.75),
    mul(sub(py, mul(pz, 0.095)), 2.45),
    mul(pz, 0.46),
    "Fine hanging fabric creases",
)

crease_noise = noise(
    crease_coords, 38.0, 3.0, 0.59, 0.25,
    "Secondary cloth puckering",
)

crease_valley = narrow_line(
    absolute(sub(crease_noise, 0.492)), 0.008, 0.058
)

crease_mask = mul(
    remap(station, 0.112, 0.175),
    invert(remap(station, 0.275, 0.310)),
)

crease_mask = mul(
    mul(crease_mask, yellow_area),
    remap(mottle, 0.28, 0.69, 0.22, 1.0),
)

crease_height = mul(crease_valley, crease_mask)

normal = bump_node(
    sub(0.0, crease_height),
    0.000325,
    0.40,
    normal,
    "Secondary pressure wrinkles in the hanging cloth",
)


# ------------------------------------------------------------------
# Fine fabric creases between the narrow elastic gathers
# ------------------------------------------------------------------

pucker_coords = combine_vector(
    mul(add(px, mul(pz, 0.046)), 3.8),
    mul(sub(py, mul(pz, 0.031)), 3.8),
    mul(pz, 0.48),
    "Fine longitudinal cuff creases",
)

pucker_noise = noise(
    pucker_coords,
    59.0, 3.0, 0.58, 0.11,
    "Uneven elastic pucker lengths",
)

pucker_phase = add(
    add(
        mul(angle, 113.0),
        mul(sub(mottle, 0.5), 3.65),
    ),
    add(
        mul(station, 72.0),
        mul(sub(pucker_noise, 0.5), 2.30),
    ),
)

secondary_phase = add(
    mul(angle, 157.0),
    add(
        mul(station, -103.0),
        mul(sub(pucker_noise, 0.5), 4.6),
    ),
)

pucker_wave = cosine_pattern(pucker_phase)
secondary_wave = cosine_pattern(secondary_phase)

pucker_valley = narrow_line(
    absolute(sub(pucker_wave, 0.085)),
    0.016, 0.155,
)

secondary_valley = narrow_line(
    absolute(sub(secondary_wave, 0.112)),
    0.014, 0.138,
)

pucker_support = mul(
    outer_cuff,
    mul(
        remap(station, 0.365, 0.374),
        invert(remap(station, 0.413, 0.4178)),
    ),
)

elastic_distance = minimum(
    absolute(sub(station, 0.40565)),
    absolute(sub(station, 0.41290)),
)

elastic_relief = remap(
    elastic_distance,
    0.00035, 0.0028,
    0.15, 1.0,
)

pucker_variation = remap(
    pucker_noise,
    0.29, 0.72,
    0.29, 1.0,
)

pucker_height = sub(
    mul(pucker_wave, 0.26),
    add(
        mul(pucker_valley, 0.64),
        mul(secondary_valley, 0.28),
    ),
)

pucker_height = mul(
    pucker_height,
    mul(
        mul(pucker_support, elastic_relief),
        mul(
            pucker_variation,
            add(0.52, mul(gather, 0.48)),
        ),
    ),
)

normal = bump_node(
    pucker_height,
    0.000345,
    0.56,
    normal,
    "Fine irregular creases between elastic gathers",
)

channel_wrinkle = narrow_line(
    absolute(sub(pucker_noise, 0.485)),
    0.012, 0.094,
)

channel_support = mul(
    outer_cuff,
    mul(
        remap(station, 0.402, 0.40565),
        invert(remap(station, 0.41290, 0.4165)),
    ),
)

channel_wrinkle = mul(
    channel_wrinkle,
    mul(channel_support, elastic_relief),
)

normal = bump_node(
    sub(0.0, channel_wrinkle),
    0.000155,
    0.41,
    normal,
    "Short fabric wrinkles between stitched elastic lines",
)


# ------------------------------------------------------------------
# Raised stitching and surface deposits
# ------------------------------------------------------------------

thread_height = add(
    sub(mul(thread, 0.88), mul(needle_holes, 0.64)),
    sub(mul(cuff_thread, 0.77), mul(cuff_holes, 0.54)),
)

thread_height = sub(
    thread_height,
    add(mul(stitch_channel, 0.19), mul(cuff_channel, 0.17)),
)

normal = bump_node(
    thread_height,
    0.000285,
    0.65,
    normal,
    "Raised thread and recessed needle holes",
)

damage_height = add(
    mul(salt, 0.73),
    sub(
        add(mul(slime, 0.25), mul(smear_edge, 0.21)),
        add(
            mul(scuff_core, 0.47),
            add(
                mul(mul(film, film_damage), 0.31),
                mul(hem_fibres, 0.39),
            ),
        ),
    ),
)

normal = bump_node(
    damage_height,
    0.000122,
    0.45,
    normal,
    "Salt crystals, worn coating and organic residue",
)

normal = bump_node(
    beads,
    0.000235,
    0.68,
    normal,
    "Rounded moisture beads",
)


# ------------------------------------------------------------------
# Single Principled surface
# ------------------------------------------------------------------

bsdf = node(
    "ShaderNodeBsdfPrincipled",
    "Wet yellow PVC, silver reflective tape and gathered cuff",
)

assign(bsdf.inputs["Base Color"], color)
assign(bsdf.inputs["Metallic"], metallic)
assign(bsdf.inputs["Roughness"], roughness)
assign(bsdf.inputs["Normal"], normal)

output = node("ShaderNodeOutputMaterial", "OilskinSleeve")
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])


# ------------------------------------------------------------------
# Arrange the editable material graph by dependency depth
# ------------------------------------------------------------------

node_depths = {}
dependencies = {
    n.as_pointer(): []
    for n in nodes
}

for link in links:
    dependencies[link.to_node.as_pointer()].append(link.from_node)


def dependency_depth(n):
    key = n.as_pointer()

    if key in node_depths:
        return node_depths[key]

    upstream = dependencies[key]

    depth = 0 if not upstream else 1 + max(
        dependency_depth(parent) for parent in upstream
    )

    node_depths[key] = depth

    return depth


columns = {}

for n in nodes:
    depth = dependency_depth(n)
    columns.setdefault(depth, []).append(n)

for depth, column in columns.items():
    y = 0.0

    for n in column:
        n.location = (depth * 245.0, y)

        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            y -= 610.0
        elif n.bl_idname in {
            "ShaderNodeTexNoise",
            "ShaderNodeTexVoronoi",
            "ShaderNodeMapRange",
        }:
            y -= 350.0
        elif n.bl_idname in {
            "ShaderNodeMix",
            "ShaderNodeVectorMath",
            "ShaderNodeBump",
        }:
            y -= 265.0
        else:
            y -= 195.0

        n.select = False

nodes.active = bsdf


# ------------------------------------------------------------------
# Asset metadata
# ------------------------------------------------------------------

obj["asset_name"] = "OilskinSleeve"
obj["height_m"] = 0.420
obj["elbow_width_m"] = 0.190
obj["wrist_housing_width_m"] = 0.140
obj["reflective_band_width_m"] = 0.025
obj["triangle_count"] = len(mesh.loop_triangles)
obj["material_count"] = len(mesh.materials)
obj["cuff_pleat_count"] = PLEAT_COUNT
obj["elastic_stitch_rows"] = 2
obj["paired_outer_vertices"] = outer_count
obj["paired_inner_vertices"] = outer_count
obj["minimum_paired_offset_mm"] = minimum_paired_offset
obj["minimum_vertex_clearance_mm"] = minimum_vertex_clearance
obj["minimum_required_clearance_mm"] = MIN_CLEARANCE
obj["offset_normal_weight"] = accepted_normal_weight
obj["lining_clearance_checked"] = True
obj["surface_intersections_checked"] = True
obj["construction"] = (
    "Continuous open yellow PVC sleeve with matched inward-offset "
    "textile backing, asymmetric drape creases, welded lap seam, "
    "stitched silver-grey reflective tape, 42 irregular shallow "
    "elastic gathers and a smooth rolled wrist opening"
)
