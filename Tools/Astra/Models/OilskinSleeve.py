import bpy
import math
import random

# OilskinSleeve
# Continuous hollow garment shell.
# Construction dimensions are in millimetres.
# All stored mesh positions are in metres.
# Front -Y, up +Z, elbow resting on the XY plane.

random.seed(18473)

pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
exp = math.exp

N = 36
CUFF_N = 72
STEP = tau / N
SEAM_ANGLE = -0.61

verts = []
faces = []

handling = []
compression = []
fabric_coordinates = []
tape_lift = []
gather_residue = []

film_faces = []
cuff_faces = []
lining_faces = []
weld_faces = []
hem_faces = []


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
# Coated cloth form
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


# The middle carries long tension folds interrupted by shorter,
# diagonally displaced compression pockets.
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

    # These asymmetric banks follow displaced material stations.
    # Each fold tapers away before it can form a complete ring.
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

    # Slight oval buckling and a change in the direction of tension.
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

    x0 = (min(xs) + max(xs)) * 0.5
    y0 = (min(ys) + max(ys)) * 0.5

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
# Fabric shell and heat-welded longitudinal lap
# ------------------------------------------------------------------

seam_fractions = (0.0, 0.095, 0.235, 0.765, 0.905, 1.0)
seam_relief = (0.0, 1.12, 0.51, 0.65, 1.16, 0.0)
seam_tone = (0.40, 0.96, 0.35, 0.98, 0.39)


def put_vertex(x, y, z, wear, dirt, q, s, lift=0.0, gather=0.0):
    index = len(verts)

    verts.append((x * 0.001, y * 0.001, z * 0.001))
    handling.append(clamp(wear))
    compression.append(clamp(dirt))

    fabric_coordinates.append((cos(q), sin(q), s * 0.001))
    tape_lift.append(clamp(lift))
    gather_residue.append(clamp(gather))

    return index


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


def body_ring(s, offset, detailed=True, relief=1.0, tape=False):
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

    indices = []

    for i, sample in enumerate(samples):
        q = (i - 0.5) * STEP
        x, y, z, wear, dirt, angle, lift = sample

        indices.append(
            put_vertex(x, y, z, wear, dirt, q, s, lift)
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

                indices.append(
                    put_vertex(xx, yy, zz, ww, dd, aq, s, ll)
                )

    return indices


# ------------------------------------------------------------------
# Soft gathered fabric storm cuff
# ------------------------------------------------------------------

# Sixteen irregular pleats share a slowly drifting phase.
# The negative half of each wave is compressed to form a narrower
# trough between broad fabric ridges.
pleat_count = 16


def cuff_pleats(s, q):
    a = q + SEAM_ANGLE
    t = clamp((s - 365.4) / 42.0)

    phase = (
        pleat_count * a
        + 0.83 * sin(3.0 * a + 0.87 + 0.52 * t)
        + 0.52 * sin(5.0 * a - 0.34 - 0.47 * t)
        + 0.25 * sin(2.0 * a + 1.16)
        + 0.48 * sin(2.7 * t + 2.0 * a)
    )

    wave = cos(phase)

    strength = (
        0.94
        + 0.17 * sin(3.0 * a + 0.73)
        + 0.12 * cos(7.0 * a - 0.26)
        + 0.08 * sin(5.0 * a + 2.2 * t)
    )

    pleat = strength * (
        0.90 * wave
        - 0.22 * cos(2.0 * phase)
        + 0.09
    )

    pleat += (
        0.13 * sin(5.0 * a + 1.8 * t)
        + 0.10 * cos(8.0 * a - 2.3 * t)
        + 0.08 * sin(3.0 * a + 0.56)
    )

    valley = clamp((0.28 - wave) / 1.23)

    return pleat, valley


def cuff_target(s, radius, amplitude, q):
    a = q + SEAM_ANGLE
    angle = a + 0.055

    pleat, valley = cuff_pleats(s, q)

    edge_smooth = smooth(403.5, 417.8, s)
    shape_fade = 1.0 - edge_smooth

    broad_shape = shape_fade * (
        1.30 * sin(3.0 * a + 0.63)
        + 0.78 * cos(5.0 * a - 0.44)
        + 0.37 * sin(7.0 * a + 1.1)
    )

    r = radius + amplitude * pleat + broad_shape

    cx = 1.30 + 1.25 * sin(pi * clamp((s - 365.4) / 54.6))
    cy = -0.87 + 0.67 * cos(pi * clamp((s - 365.4) / 54.6))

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

    return x, y, z, pleat, valley


def cuff_ring(s, radius, amplitude, inside=False):
    indices = []

    for i in range(CUFF_N):
        q = -0.5 * STEP + tau * i / CUFF_N
        a = q + SEAM_ANGLE

        x, y, z, pleat, valley = cuff_target(s, radius, amplitude, q)

        if s < 372.4:
            # Start the fine pleats from the actual coarse outline.
            # This avoids a separate floating cuff or a rigid shoulder.
            j = i // 2

            q0 = (j - 0.5) * STEP
            q1 = (j + 0.5) * STEP

            p0 = body_sample(365.4, q0, -1.05)
            p1 = body_sample(365.4, q1, -1.05)

            f = 0.5 if i % 2 else 0.0

            bx = lerp(p0[0], p1[0], f)
            by = lerp(p0[1], p1[1], f)
            bz = lerp(p0[2], p1[2], f)

            tx, ty, tz, pleat, valley = cuff_target(
                372.4, 66.7, 3.05, q
            )

            b = (s - 365.4) / 7.0

            x = lerp(bx, tx, b) + 0.43 * sin(a + 0.055)
            y = lerp(by, ty, b) - 0.43 * cos(a + 0.055)
            z = lerp(bz, tz, b)

        gather = valley * clamp(amplitude / 4.0)

        wear = (
            0.105
            + 0.51 * bell(s, 418.3, 3.6)
            + 0.19 * bell(s, 405.4, 2.1)
            + 0.13 * bell(s, 368.0, 4.8)
            + 0.13 * angular_bell(a, 0.89, 0.59)
            + 0.135 * max(0.0, pleat) * clamp(amplitude / 3.0)
        )

        dirt = (
            0.075
            + 0.44 * gather
            + 0.24 * bell(s, 366.8, 3.0)
            + 0.27 * bell(s, 404.0, 1.8)
            + 0.17 * bell(s, 413.0, 1.5)
        )

        indices.append(
            put_vertex(x, y, z, wear, dirt, q, s, 0.0, gather)
        )

    return indices


# ------------------------------------------------------------------
# Topology
# ------------------------------------------------------------------

def add_face(indices, zone, weld=0.0):
    clean = []

    for v in indices:
        if not clean or clean[-1] != v:
            clean.append(v)

    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()

    if len(clean) < 3:
        return

    faces.append(tuple(clean))

    film_faces.append(1.0 if zone == 'FILM' else 0.0)

    cuff_faces.append(
        1.0 if zone in ('CUFF', 'CUFF_HEM', 'CUFF_IN') else 0.0
    )

    lining_faces.append(
        1.0 if zone in ('LINING', 'CUFF_IN') else 0.0
    )

    hem_faces.append(
        1.0 if zone == 'CUFF_HEM' else 0.0
    )

    weld_faces.append(weld if zone == 'PVC' else 0.0)


def expand_coarse_ring(ring):
    return [ring[0]] * 3 + [ring[1]] * 3 + ring[2:]


def bridge_double_resolution(coarse, dense, zone, reverse=False):
    assert len(dense) == 2 * len(coarse)

    for i in range(len(coarse)):
        j = (i + 1) % len(coarse)

        a = coarse[i]
        b = coarse[j]

        p = dense[2 * i]
        m = dense[2 * i + 1]
        q = dense[(2 * i + 2) % len(dense)]

        triangles = (
            (a, b, m),
            (a, m, p),
            (b, q, m),
        )

        for tri in triangles:
            add_face(tuple(reversed(tri)) if reverse else tri, zone)


def connect_rings(lower, upper, zone='PVC', weld_strength=1.0):
    a = lower
    b = upper

    if len(a) == N and len(b) == CUFF_N:
        bridge_double_resolution(a, b, zone)
        return

    if len(a) == CUFF_N and len(b) == N:
        bridge_double_resolution(b, a, zone, True)
        return

    if len(a) != len(b):
        if len(a) == N:
            a = expand_coarse_ring(a)
        if len(b) == N:
            b = expand_coarse_ring(b)

    assert len(a) == len(b)

    count = len(a)

    for i in range(count):
        j = (i + 1) % count
        weld = 0.0

        if count == N + 4 and i < 5:
            weld = seam_tone[i] * weld_strength

        add_face((a[i], a[j], b[j], b[i]), zone, weld)


ring_history = []


def append_ring(ring, zone='PVC', weld_strength=1.0):
    if ring_history:
        connect_rings(ring_history[-1], ring, zone, weld_strength)

    ring_history.append(ring)


# ------------------------------------------------------------------
# Elbow opening and reinforced lower hem
# ------------------------------------------------------------------

hem_profile = (
    (0.00, -1.25, 0.00),
    (0.48, -0.34, 0.18),
    (1.45,  0.00, 0.46),
    (11.60, 0.00, 0.88),
    (13.00, -0.46, 0.83),
    (14.00, -1.12, 0.76),
    (17.00, -0.78, 0.96),
)

for s, offset, relief in hem_profile:
    append_ring(body_ring(s, offset, True, relief), 'PVC', relief)


body_stations = (
    23.0, 29.0, 35.0, 39.8, 44.2, 51.0, 58.5,
    67.5, 74.0, 79.0, 85.0, 96.0, 104.0, 111.0,
    117.0, 127.0, 140.0, 151.0, 158.0, 166.0,
    179.0, 193.0, 199.5, 204.5, 213.0, 228.0,
    239.0, 245.0, 251.0, 263.0, 277.0, 289.0,
)

for s in body_stations:
    append_ring(body_ring(s, 0.0))


# ------------------------------------------------------------------
# Stitched reflective band with lifted edges
# ------------------------------------------------------------------

append_ring(body_ring(307.0, 0.0, True, 1.0, True))

for s, offset, relief in (
    (307.48, 0.54, 0.80),
    (309.20, 0.30, 0.70),
    (319.50, 0.62, 0.65),
    (329.80, 0.30, 0.70),
    (331.52, 0.54, 0.80),
    (332.00, 0.00, 1.00),
):
    append_ring(body_ring(s, offset, True, relief, True), 'FILM')


# ------------------------------------------------------------------
# Wrist housing
# ------------------------------------------------------------------

for s, offset, relief in (
    (339.00,  0.00, 1.00),
    (348.00, -0.39, 0.96),
    (356.00, -0.43, 0.86),
    (361.60,  0.00, 0.66),
    (363.60, -0.24, 0.31),
):
    append_ring(body_ring(s, offset, True, relief), 'PVC', relief)

append_ring(body_ring(365.40, -1.05, False), 'PVC', 0.12)


# ------------------------------------------------------------------
# Deep fabric gathers, elastic channel and circular rolled mouth
# ------------------------------------------------------------------

outer_cuff_profile = (
    (367.60, 67.50, 1.55, 'CUFF'),
    (372.40, 66.70, 3.05, 'CUFF'),
    (380.80, 66.10, 4.55, 'CUFF'),
    (390.20, 64.15, 5.18, 'CUFF'),
    (399.70, 57.85, 4.05, 'CUFF'),
    (404.00, 54.10, 1.85, 'CUFF'),
    (405.80, 54.58, 1.20, 'CUFF_HEM'),
    (413.00, 55.25, 0.46, 'CUFF_HEM'),
    (417.80, 56.00, 0.00, 'CUFF_HEM'),
    (419.40, 55.65, 0.00, 'CUFF_HEM'),
    (420.00, 54.40, 0.00, 'CUFF_HEM'),
)

for s, radius, amplitude, zone in outer_cuff_profile:
    append_ring(cuff_ring(s, radius, amplitude), zone)


inner_cuff_profile = (
    (419.48, 53.15, 0.00, 'CUFF_HEM'),
    (417.80, 52.65, 0.00, 'CUFF_IN'),
    (404.00, 51.20, 1.85, 'CUFF_IN'),
    (399.70, 55.50, 4.05, 'CUFF_IN'),
    (390.20, 61.90, 5.18, 'CUFF_IN'),
    (380.80, 63.85, 4.55, 'CUFF_IN'),
    (372.40, 64.25, 3.05, 'CUFF_IN'),
)

for s, radius, amplitude, zone in inner_cuff_profile:
    append_ring(cuff_ring(s, radius, amplitude, True), zone)

append_ring(body_ring(365.40, -4.25, False), 'CUFF_IN')


# ------------------------------------------------------------------
# Textile lining and returned elbow edge
# ------------------------------------------------------------------

for s, offset in (
    (361.60, -2.32),
    (356.00, -2.22),
    (348.00, -2.10),
    (339.00, -1.55),
    (332.00, -1.50),
    (319.50, -1.50),
    (307.00, -1.50),
):
    append_ring(body_ring(s, offset, False), 'LINING')

for s in reversed(body_stations):
    append_ring(body_ring(s, -1.50, False), 'LINING')

for s, offset in (
    (17.00, -2.26),
    (14.00, -2.70),
    (11.60, -3.18),
    (1.45,  -3.30),
    (0.00,  -2.35),
):
    append_ring(body_ring(s, offset, False), 'LINING')

connect_rings(ring_history[-1], ring_history[0], 'PVC', 0.0)


# ------------------------------------------------------------------
# Mesh and topology validation
# ------------------------------------------------------------------

base_indices = [
    i for i, p in enumerate(verts)
    if abs(p[2]) < 1.0e-10
]

base_cx = 0.5 * (
    min(verts[i][0] for i in base_indices)
    + max(verts[i][0] for i in base_indices)
)

base_cy = 0.5 * (
    min(verts[i][1] for i in base_indices)
    + max(verts[i][1] for i in base_indices)
)

verts = [
    (x - base_cx, y - base_cy, z)
    for x, y, z in verts
]

edge_uses = {}

for polygon in faces:
    for i, a in enumerate(polygon):
        b = polygon[(i + 1) % len(polygon)]

        key = (min(a, b), max(a, b))

        if key not in edge_uses:
            edge_uses[key] = [0, 0]

        edge_uses[key][0] += 1
        edge_uses[key][1] += 1 if a < b else -1

assert all(
    count == 2 and winding == 0
    for count, winding in edge_uses.values()
)

volume6 = 0.0

for polygon in faces:
    p = verts[polygon[0]]

    for i in range(1, len(polygon) - 1):
        q = verts[polygon[i]]
        r = verts[polygon[i + 1]]

        volume6 += (
            p[0] * (q[1] * r[2] - q[2] * r[1])
            + p[1] * (q[2] * r[0] - q[0] * r[2])
            + p[2] * (q[0] * r[1] - q[1] * r[0])
        )

if volume6 < 0.0:
    faces = [tuple(reversed(f)) for f in faces]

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

assert len(mesh.loop_triangles) <= 10000
assert abs(min(v.co.z for v in mesh.vertices)) < 0.000001
assert abs(max(v.co.z for v in mesh.vertices) - 0.420) < 0.000001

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


# Fabric-space strokes use a wrapped angular difference.
# The stroke width and length are specified in metres.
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

# Larger broken scuffs are concentrated on plausible contact edges.
# Their paths follow the material through the folds.
contact_strokes = (
    ( 0.96, 0.087, 0.0080, 0.025, -6.6,  0.042),
    ( 1.09, 0.098, 0.0038, 0.022, -7.0,  0.030),
    (-1.34, 0.146, 0.0067, 0.030,  5.4, -0.028),
    (-1.25, 0.153, 0.0025, 0.021,  5.9, -0.018),
    (-0.20, 0.202, 0.0042, 0.020, -8.0,  0.026),
    ( 0.63, 0.251, 0.0056, 0.025,  4.8, -0.037),
    ( 2.68, 0.123, 0.0072, 0.028, -5.7,  0.032),
    (-2.73, 0.225, 0.0047, 0.026,  6.1,  0.030),
    ( 1.58, 0.354, 0.0041, 0.015, -8.0,  0.014),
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

# Longer distinct handling smears cross the middle of the sleeve.
# Narrow satellite streaks soften the boundary of each wiped patch.
slime_strokes = (
    ( 0.37, 0.185, 0.0100, 0.048, -3.8,  0.056),
    ( 0.51, 0.181, 0.0027, 0.046, -3.9,  0.044),
    ( 0.26, 0.194, 0.0022, 0.036, -3.6,  0.057),
    (-0.87, 0.262, 0.0066, 0.036,  4.3, -0.037),
    (-0.78, 0.263, 0.0025, 0.033,  4.5, -0.036),
    ( 1.25, 0.124, 0.0060, 0.035, -3.2,  0.025),
    ( 2.38, 0.232, 0.0068, 0.046,  3.6, -0.042),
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

pucker_phase = add(
    add(
        mul(angle, 47.0),
        mul(sub(mottle, 0.5), 2.25),
    ),
    mul(station, 56.0),
)

pucker_wave = cosine_pattern(pucker_phase)

pucker_support = mul(
    outer_cuff,
    mul(
        remap(station, 0.365, 0.374),
        invert(remap(station, 0.403, 0.417)),
    ),
)

pucker_height = mul(
    mul(pucker_wave, pucker_support),
    add(0.35, mul(gather, 0.65)),
)

normal = bump_node(
    pucker_height,
    0.000285,
    0.51,
    normal,
    "Fine puckering around the elastic gathers",
)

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


def dependency_depth(n):
    key = n.as_pointer()

    if key in node_depths:
        return node_depths[key]

    upstream = [
        link.from_node
        for socket in n.inputs
        for link in socket.links
    ]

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
obj["cuff_pleat_count"] = pleat_count
obj["construction"] = (
    "Continuous open yellow PVC sleeve with textile backing, "
    "asymmetric drape creases, welded lap seam, stitched silver-grey "
    "reflective tape and gathered elastic fabric storm cuff"
)
