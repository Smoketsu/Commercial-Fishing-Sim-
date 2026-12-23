import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731942)

JOINTS = {
    "Wrist": [(0, 0, 0)],
    "Index": [(-0.039, -0.083, 0), (-0.0436, -0.1214, 0), (-0.0465, -0.1451, 0), (-0.0496, -0.1707, 0)],
    "Middle": [(-0.013, -0.087, 0), (-0.0147, -0.129, 0), (-0.0157, -0.1549, 0), (-0.0168, -0.1829, 0)],
    "Ring": [(0.013, -0.087, 0), (0.0145, -0.1256, 0), (0.0155, -0.1495, 0), (0.0165, -0.1752, 0)],
    "Little": [(0.039, -0.083, 0), (0.043, -0.1159, 0), (0.0454, -0.1363, 0), (0.0481, -0.1583, 0)],
    "Thumb": [(-0.036, -0.032, -0.01), (-0.0723, -0.0567, -0.0198), (-0.0622, -0.1026, -0.0294)],
}

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp

# All construction coordinates and shader reference coordinates are
# millimetres. The finished mesh is converted to metres once.
# The wrist remains at the object origin throughout construction.

J = {
    name: [Vector(p) * 1000.0 for p in points]
    for name, points in JOINTS.items()
}


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gauss(x, center, width):
    return exp(-((x - center) / width) ** 2)


def lerp(a, b, t):
    return a + (b - a) * t


def spow(x, p):
    return math.copysign(abs(x) ** p, x)


def point(x, s, z):
    return Vector((x, -s, z))


def periodic_curve(controls, t):
    n = len(controls)
    i = math.floor(t)
    u = t - i
    a = controls[(i - 1) % n]
    b = controls[i % n]
    c = controls[(i + 1) % n]
    d = controls[(i + 2) % n]

    return 0.5 * (
        2.0 * b
        + (c - a) * u
        + (2.0 * a - 5.0 * b + 4.0 * c - d) * u * u
        + (-a + 3.0 * b - 3.0 * c + d) * u * u * u
    )


# ------------------------------------------------------------------------
# Mesh storage and continuous surface construction.
# ------------------------------------------------------------------------

verts = []
faces = []
face_materials = []

handling = []
exposure = []
coating = []
fold_fields = [[] for _ in range(4)]
fold_regions = []
relax_weights = {}

EMPTY_FOLDS = tuple((12.0, 3.0, 0.0) for _ in range(4))


def vertex(
    p,
    grip=0.0,
    wear=0.0,
    soil=0.0,
    side=0.0,
    tip=0.0,
    web=0.0,
    dip=1.0,
    sleeve=0.0,
    lip=0.0,
    folds=EMPTY_FOLDS,
    region=0
):
    index = len(verts)

    verts.append(Vector(p))

    handling.append(Vector((
        clamp(grip),
        clamp(wear),
        clamp(soil)
    )))

    exposure.append(Vector((
        clamp(side),
        clamp(tip),
        clamp(web)
    )))

    coating.append(Vector((
        clamp(dip),
        clamp(sleeve),
        clamp(lip)
    )))

    fold_regions.append(region)

    for k in range(4):
        fold_fields[k].append(Vector(folds[k]))

    return index


def face(indices, material=0):
    indices = tuple(indices)
    assert len(set(indices)) == len(indices)
    assert None not in indices

    faces.append(indices)
    face_materials.append(material)


def bridge(a, b, material=0, omit=None):
    assert len(a) == len(b)

    for j in range(len(a)):
        if omit is not None and j in omit:
            continue

        k = (j + 1) % len(a)
        face((a[j], b[j], b[k], a[k]), material)


def fan(ring, center, material=0):
    for j in range(len(ring)):
        face((ring[j], center, ring[(j + 1) % len(ring)]), material)


def soften(index, amount):
    relax_weights[index] = max(
        relax_weights.get(index, 0.0),
        amount
    )


# ------------------------------------------------------------------------
# Broad compression folds.
#
# Each fold has its own local coordinates. The mesh receives a small,
# rounded displacement. The remaining relief is supplied by the material.
# ------------------------------------------------------------------------

def fold_pattern(seed, radius, inside=False, scale=1.0):
    rng = random.Random(seed)

    count = rng.choice((2, 3)) if inside else rng.choice((3, 3, 4))

    if count == 2:
        offsets = (-3.8, 3.1)
    elif count == 3:
        offsets = (-6.0, -0.3, 5.6)
    else:
        offsets = (-7.9, -2.7, 2.2, 7.2)

    pattern = []
    inclination = rng.uniform(-0.15, 0.15)

    for i, offset in enumerate(offsets):
        center = rng.uniform(-0.30, 0.30) * radius
        extent = rng.uniform(0.45, 0.88) * radius

        if i == 0 or i == count - 1:
            extent *= rng.uniform(0.78, 0.98)

        if inside:
            extent *= 1.10

        slope = inclination + rng.uniform(-0.28, 0.28)
        curve = rng.uniform(-1.55, 1.55)

        width = rng.uniform(1.30, 1.92) * scale
        strength = (
            rng.uniform(0.80, 1.05)
            if inside else rng.uniform(0.48, 0.83)
        )

        pattern.append((
            center,
            (offset + rng.uniform(-0.75, 0.75)) * scale,
            extent,
            slope,
            curve,
            width,
            strength
        ))

    return pattern


def evaluate_folds(pattern, x, along, mask, orientation=1.0):
    fields = []
    relief = 0.0

    for i in range(4):
        if i >= len(pattern):
            fields.append((12.0, 3.0, 0.0))
            continue

        cx, cy, extent, slope, curve, width, strength = pattern[i]

        dx = x - cx
        span = dx / extent

        centerline = (
            cy
            + slope * dx
            + curve * min(1.7, span * span)
        )

        d = (along - centerline) / width
        amplitude = strength * mask

        taper = 1.0 - smooth(0.25, 1.13, abs(span))

        fields.append((
            clamp(d * orientation, -12.0, 12.0),
            clamp(span, -3.0, 3.0),
            amplitude
        ))

        valley = -0.31 * gauss(d, 0.0, 1.30)
        shoulder = (
            0.24 * gauss(d, 1.85, 1.43)
            + 0.11 * gauss(d, -2.0, 1.65)
        )

        relief += (valley + shoulder) * taper * amplitude

    return fields, relief


finger_names = ("Index", "Middle", "Ring", "Little")

radii = (12.25, 12.65, 12.15, 10.95)
depths = (12.65, 13.05, 12.35, 11.05)

patterns = {}

for fi in range(4):
    for joint in range(3):
        for inside in (False, True):
            patterns[(fi, joint, inside)] = fold_pattern(
                13201 + fi * 317 + joint * 73 + int(inside) * 971,
                radii[fi] * (1.17 if joint == 0 else 1.0),
                inside,
                1.10 if joint == 0 else 0.92
            )


thumb_patterns = {
    inside: fold_pattern(
        22763 + int(inside) * 709,
        14.4,
        inside,
        1.05
    )
    for inside in (False, True)
}


wrist_patterns = {
    False: [
        (-21.5, -10.0, 14.7, 0.36, -1.4, 2.05, 0.78),
        (-7.7, -3.5, 17.2, -0.22, 1.7, 2.15, 0.68),
        (17.1, -6.3, 12.7, -0.46, -1.3, 1.95, 0.79),
        (8.4, 6.2, 17.3, 0.27, 1.8, 2.23, 0.57),
    ],
    True: [
        (-19.0, -5.5, 15.4, -0.31, 1.2, 2.11, 0.83),
        (1.7, -10.8, 18.7, 0.24, -1.7, 2.16, 0.82),
        (18.8, 1.2, 15.5, -0.42, 1.4, 2.27, 0.90),
        (-4.2, 7.3, 14.9, 0.32, -0.7, 1.92, 0.67),
    ],
}

thumb_base_pattern = [
    (-12.0, -10.4, 15.1, 0.57, 1.3, 2.17, 0.81),
    (1.5, -4.2, 17.8, -0.44, -1.8, 2.06, 0.92),
    (9.0, 3.5, 12.6, -0.61, 1.7, 1.96, 0.84),
    (-7.2, 9.1, 12.0, 0.25, -1.3, 2.11, 0.66),
]


# ------------------------------------------------------------------------
# Flared gauntlet.
#
# The first ring is the recessed closure, followed by 30 mm of real
# interior lining, the rolled rim, the outside and the wrist.
# ------------------------------------------------------------------------

N = 52


def wrist_angle(j):
    return PI - TAU * (j + 1.0) / N


def dip_height(a):
    return (
        45.0
        + 1.31 * sin(3.0 * a + 0.61)
        + 0.72 * sin(6.0 * a - 0.84)
        + 0.33 * sin(11.0 * a + 0.31)
    )


def sleeve_shape(y, a):
    ca, sa = cos(a), sin(a)

    flare = smooth(0.0, 120.0, y)

    rx = (
        37.5
        + 11.4 * flare
        + 0.81 * gauss(y, 82.0, 30.0)
    )

    rz = (
        27.5
        + 8.4 * flare
        + 0.57 * gauss(y, 74.0, 32.0)
    )

    envelope = smooth(0.0, 32.0, y)

    longitudinal = (
        1.34 * sin(5.0 * a + 0.009 * y + 0.38)
        + 0.81 * sin(7.0 * a - 0.012 * y - 0.41)
        + 0.51 * sin(3.0 * a + 0.014 * y + 0.87)
        + 0.28 * sin(10.0 * a + 0.006 * y - 0.29)
    )

    slack = (
        1.14 * gauss(y, 16.0 + 5.0 * ca, 8.3)
        - 0.84 * gauss(y, 28.0 - 4.0 * sa, 7.1)
    ) * (
        0.66 + 0.34 * sin(3.0 * a + 0.80)
    )

    radial = longitudinal * envelope + slack * smooth(0.0, 8.0, y)

    return rx, rz, radial


# y, radial offset, surface material, follows dip edge, second dip,
# rolled edge exposure.
#
# The inside closes at y = 90 mm, precisely 30 mm behind the lip.

sleeve_sections = [
    (90.0, -2.65, 2, False, 0.0, 0.0),
    (101.5, -2.62, 1, False, 0.0, 0.0),
    (112.0, -2.61, 1, False, 0.0, 0.0),
    (116.1, -2.59, 1, False, 0.0, 0.0),
    (118.0, -2.43, 1, False, 0.0, 0.1),
    (119.25, -1.83, 0, False, 0.0, 0.7),
    (120.0, -0.58, 0, False, 0.0, 1.0),
    (119.77, 0.69, 0, False, 0.0, 1.0),
    (118.64, 1.40, 0, False, 0.0, 1.0),
    (117.02, 1.35, 0, False, 0.0, 0.9),
    (115.34, 0.52, 0, False, 0.0, 0.4),
    (112.8, 0.00, 0, False, 0.0, 0.0),
    (104.0, 0.00, 0, False, 0.0, 0.0),
    (92.0, 0.00, 0, False, 0.0, 0.0),
    (80.0, 0.00, 0, False, 0.0, 0.0),
    (68.0, 0.00, 0, False, 0.0, 0.0),
    (57.0, 0.00, 0, False, 0.0, 0.0),
    (50.0, 0.00, 0, True, 0.0, 0.0),
    (47.4, 0.06, 0, True, 0.03, 0.0),
    (46.2, 0.43, 0, True, 0.19, 0.0),
    (45.1, 0.96, 0, True, 0.52, 0.0),
    (43.9, 1.03, 0, True, 0.89, 0.0),
    (42.5, 0.69, 0, True, 1.00, 0.0),
    (39.7, 0.40, 0, True, 1.00, 0.0),
    (34.0, 0.30, 0, False, 1.00, 0.0),
    (27.0, 0.22, 0, False, 1.00, 0.0),
    (21.0, 0.12, 0, False, 1.00, 0.0),
    (14.0, 0.07, 0, False, 1.00, 0.0),
    (7.0, 0.03, 0, False, 1.00, 0.0),
    (0.0, 0.00, 0, False, 1.00, 0.0),
]

sleeve_rings = []

for ri, section in enumerate(sleeve_sections):
    y0, offset, material, follow, dip, lip = section

    ring = []

    for j in range(N):
        a = wrist_angle(j)
        ca, sa = cos(a), sin(a)

        y = y0 + (dip_height(a) - 45.0 if follow else 0.0)

        rx, rz, radial = sleeve_shape(y, a)

        if ri <= 4:
            radial *= 0.94

        x = (rx + radial + offset) * ca
        z = (rz + radial * 0.82 + offset) * sa

        inside = sa < 0.0

        mask = (
            smooth(0.13, 0.73, abs(sa))
            * (1.0 - smooth(12.0, 27.0, y))
        )

        folds, bunch = evaluate_folds(
            wrist_patterns[inside],
            x,
            -y,
            mask
        )

        if y < 27.0:
            x += ca * bunch * 0.79
            z += sa * bunch * 0.79

        grime = (
            0.025
            + 0.048 * (1.0 - smooth(5.0, 75.0, y))
            + 0.10 * lip
        )

        if material == 1:
            grime += (
                0.15
                + 0.22 * smooth(99.0, 119.0, y)
                + 0.08 * (0.5 + 0.5 * sin(3.0 * a))
            )

        ring.append(vertex(
            Vector((x, y, z)),
            grip=smooth(-0.38, 0.76, -sa) * 0.27,
            wear=0.025 * lip,
            soil=grime,
            side=abs(ca) * 0.14,
            dip=dip,
            sleeve=smooth(-3.0, 45.0, y),
            lip=lip,
            folds=folds,
            region=(1 + int(inside)) if y < 27.0 else 0
        ))

    if sleeve_rings:
        bridge(sleeve_rings[-1], ring, material)

    sleeve_rings.append(ring)

disc_center = vertex(Vector((0.0, 90.0, 0.0)), dip=0.0, sleeve=1.0)
fan(sleeve_rings[0], disc_center, 2)

wrist_ring = sleeve_rings[-1]


# ------------------------------------------------------------------------
# Palm and thumb opening.
#
# A single outer boundary changes from a wrist ellipse to four adjoining
# knuckle arches. Its radial side contains the thumb's shared opening.
# ------------------------------------------------------------------------

def cross_coordinate(j):
    if 0 <= j <= 24:
        return float(j), 1.0

    if 26 <= j <= 50:
        return float(50 - j), -1.0

    if j == 25:
        return 24.0, 0.0

    return 0.0, 0.0


def palm_form(j, s):
    a = wrist_angle(j)
    ca, sa = cos(a), sin(a)

    q, hemisphere = cross_coordinate(j)

    t = q / 24.0
    linear = 2.0 * t - 1.0

    target_x = (
        0.84 * linear
        + 0.16 * (-cos(PI * t))
    ) * 0.958

    if hemisphere == 0.0:
        target_x = -1.0 if j == 51 else 1.0

    target_z = (
        max(0.0, 1.0 - target_x * target_x) ** 0.355
        * hemisphere
    )

    blend = smooth(0.0, 66.0, s)

    xn = lerp(ca, target_x, blend)
    zn = lerp(sa, target_z, blend)

    rx = (
        37.5
        + 12.6 * smooth(0.0, 66.0, s)
        + 0.40 * gauss(s, 39.0, 17.0)
    )

    depth = (
        27.5
        - 7.55 * smooth(0.0, 69.0, s)
    )

    x = xn * rx
    z = zn * depth

    anatomy = smooth(0.0, 38.0, s)

    if zn > 0.0:
        broad_arch = (
            0.71 * gauss(x, -11.0, 31.0)
            + 0.34 * gauss(x, 27.0, 19.0)
        )

        z += broad_arch * anatomy * abs(zn)

        z += anatomy * abs(zn) * (
            0.33 * sin(0.077 * s + 0.069 * x)
            + 0.21 * cos(0.043 * s - 0.121 * x)
        )

    else:
        thenar = gauss(x, -24.0, 17.4) * gauss(s, 39.0, 25.0)
        hypothenar = gauss(x, 29.0, 16.2) * gauss(s, 45.0, 28.0)
        hollow = gauss(x, 5.0, 20.0) * gauss(s, 49.0, 29.0)

        z += (
            -3.35 * thenar
            - 2.26 * hypothenar
            + 2.42 * hollow
        ) * abs(zn) * anatomy

    slack = (
        0.48 * sin(3.0 * a + 0.064 * s)
        + 0.27 * sin(5.0 * a - 0.125 * s)
    ) * smooth(0.0, 10.0, s) * (
        1.0 - smooth(25.0, 62.0, s)
    )

    x += ca * slack
    z += sa * slack

    return point(x, s, z)


opening_columns = [45, 46, 47, 48, 49, 50, 51, 0, 1]
opening_edges = set(opening_columns[:-1])

palm_stations = (6.0, 14.0, 22.0, 32.0, 42.0, 52.0, 62.0)
palm_rows = {}
previous = wrist_ring

for s in palm_stations:
    ring = []

    for j in range(N):
        if (
            6.0 < s < 62.0
            and j in opening_columns[1:-1]
        ):
            ring.append(None)
            continue

        p = palm_form(j, s)

        a = wrist_angle(j)
        ca, sa = cos(a), sin(a)

        inside = sa < 0.0

        grip = smooth(
            -0.34,
            0.70,
            -sa + 0.07 * sin(0.13 * s + 3.0 * a)
        )

        wrist_mask = (
            smooth(0.14, 0.72, abs(sa))
            * (1.0 - smooth(9.0, 27.0, s))
        )

        fold_values, bunch = evaluate_folds(
            wrist_patterns[inside],
            p.x,
            s,
            wrist_mask
        )

        p.x += ca * bunch * 0.92
        p.z += sa * bunch * 0.92

        pressure = (
            0.48 * gauss(p.x, -25.0, 17.0) * gauss(s, 43.0, 23.0)
            + 0.32 * gauss(p.x, 26.0, 22.0) * gauss(s, 51.0, 21.0)
            + 0.16 * gauss(p.x, 2.0, 42.0) * gauss(s, 60.0, 23.0)
        ) * grip

        soil = (
            0.04
            + 0.11 * grip * smooth(0.0, 40.0, s)
            + 0.035 * abs(ca)
        )

        ring.append(vertex(
            p,
            grip=grip,
            wear=pressure,
            soil=soil,
            side=0.28 * abs(ca) ** 2,
            dip=1.0,
            folds=fold_values if s < 27.0 else EMPTY_FOLDS,
            region=(1 + int(inside)) if s < 27.0 else 0
        ))

    bridge(
        previous,
        ring,
        omit=opening_edges if s > 6.0 else None
    )

    palm_rows[s] = ring
    previous = ring


# ------------------------------------------------------------------------
# Finger centrelines and deformation frames.
#
# Each supplied joint is interpolated exactly. Finger cross sections are
# normal to the local longitudinal direction, with no imposed curl.
# ------------------------------------------------------------------------

finger_data = []

for fi, name in enumerate(finger_names):
    points = J[name]

    lengths = [
        (points[i + 1] - points[i]).length
        for i in range(3)
    ]

    directions = [
        (points[i + 1] - points[i]).normalized()
        for i in range(3)
    ]

    cumulative = [
        0.0,
        lengths[0],
        lengths[0] + lengths[1],
        sum(lengths)
    ]

    finger_data.append((
        points,
        lengths,
        directions,
        cumulative
    ))


def finger_frame(fi, u):
    points, lengths, directions, stations = finger_data[fi]

    if u <= stations[1]:
        c = points[0] + directions[0] * u
    elif u <= stations[2]:
        c = points[1] + directions[1] * (u - stations[1])
    else:
        c = points[2] + directions[2] * (u - stations[2])

    tangent = directions[0].lerp(
        directions[1],
        smooth(stations[1] - 8.0, stations[1] + 8.0, u)
    ).normalized()

    tangent = tangent.lerp(
        directions[2],
        smooth(stations[2] - 8.0, stations[2] + 8.0, u)
    ).normalized()

    horizontal = Vector((-tangent.y, tangent.x, 0.0)).normalized()
    vertical = tangent.cross(horizontal).normalized()

    return c, horizontal, vertical, tangent


def finger_angle(k):
    return PI - (k + 1.0) * TAU / 16.0


# Shared metacarpal boundaries are averaged between adjacent finger
# frames. The crown of each arch follows its finger's knuckle centre.

def boundary_point(boundary, u):
    if boundary == 0:
        c, h, unused_z, unused_t = finger_frame(0, u)
        return c - h * 14.15

    if boundary == 4:
        c, h, unused_z, unused_t = finger_frame(3, u)
        return c + h * 13.65

    ca, ha, unused_z, unused_t = finger_frame(boundary - 1, u)
    cb, hb, unused_z, unused_t = finger_frame(boundary, u)

    return 0.5 * (
        ca + ha * radii[boundary - 1]
        + cb - hb * radii[boundary]
    )


def knuckle_coordinates(j, u, force_finger=None):
    q, side = cross_coordinate(j)

    fi = (
        min(3, int(q // 6))
        if force_finger is None else force_finger
    )

    local = q - 6.0 * fi
    a = finger_angle(local)

    arch = sin(PI * local / 6.0) ** 2

    planar = local / 6.0
    rounded = 0.5 * (cos(a) / cos(PI / 8.0) + 1.0)

    t = lerp(planar, rounded, smooth(-15.0, 6.0, u) * 0.76)

    left = boundary_point(fi, u)
    right = boundary_point(fi + 1, u)

    c, h, vertical, tangent = finger_frame(fi, u)

    xy = left.lerp(right, t)

    # Preserve the local joint axis at the top of each arch.
    mid = left.lerp(right, 0.5)
    xy += (c - mid) * arch

    if q == 0.0 or q == 24.0:
        if side == 0.0:
            xy += h * (-0.52 if q == 0.0 else 0.52)

    end_factor = smooth(-14.0, 5.5, u)

    dorsal_depth = (
        16.7
        + 0.92 * gauss(u, -1.5, 8.6)
        - 1.55 * smooth(-1.0, 5.5, u)
    )

    palmar_depth = (
        17.0
        + 0.54 * gauss(u, -2.8, 10.6)
        - 1.44 * smooth(-1.0, 5.5, u)
    )

    thickness = dorsal_depth if side > 0.0 else palmar_depth

    groove = (
        0.76
        + 0.24 * arch
        - 0.30 * end_factor * (1.0 - arch)
    )

    if q == 0.0 or q == 24.0:
        groove = 0.455

    height = thickness * groove * side

    if side == 0.0:
        height = 0.0

    p = xy + vertical * height

    return p, fi, local, side, arch


def knuckle_folds(j, u, force_finger=None):
    p, fi, local, side, arch = knuckle_coordinates(
        j, u, force_finger
    )

    inside = side < 0.0

    transverse = (
        cos(finger_angle(local))
        / cos(PI / 8.0)
        * radii[fi]
    )

    mask = (
        smooth(0.02, 0.62, arch)
        * smooth(-19.0, -10.5, u)
        * abs(side)
    )

    fields, amount = evaluate_folds(
        patterns[(fi, 0, inside)],
        transverse,
        u,
        mask
    )

    return fields, amount, 10 + fi * 2 + int(inside)


knuckle_stations = (
    -17.0, -12.6, -8.4, -4.2, 0.0, 5.5
)

knuckle_rows = []
knuckle_lookup = {}

for u in knuckle_stations:
    ring = []

    for j in range(N):
        p, fi, local, side, arch = knuckle_coordinates(j, u)

        if u < -8.0:
            base = palm_form(j, 62.0)

            # Blend the cross section without disturbing ring spacing.
            blend = smooth(-21.0, -7.5, u)

            p.x = lerp(base.x, p.x, blend)
            p.z = lerp(base.z, p.z, blend)

        fields, bunch, region = knuckle_folds(j, u)

        p.z += side * bunch * 0.85

        grip = smooth(-0.38, 0.73, -side)

        wear = (
            0.12
            + 0.28 * arch
            + 0.055 * sin(1.73 * fi + 0.62 * local)
        ) * grip

        dirt = (
            0.06
            + 0.14 * grip
            + 0.17 * (1.0 - arch) * smooth(-10.0, 5.5, u)
        )

        index = vertex(
            p,
            grip=grip,
            wear=wear,
            soil=dirt,
            side=0.43 * (1.0 - arch),
            web=(1.0 - arch) * smooth(-5.0, 5.5, u),
            folds=fields,
            region=region
        )

        ring.append(index)
        knuckle_lookup[index] = (j, u)

    bridge(previous, ring)

    previous = ring
    knuckle_rows.append(ring)


# The three interdigital webs share vertices with both neighbouring
# fingers. Their central edges are part of the closed surface.

palm_root = knuckle_rows[-1]
webs = {}

for boundary in range(1, 4):
    top = palm_root[boundary * 6]
    bottom = palm_root[50 - boundary * 6]

    p = verts[top].lerp(verts[bottom], 0.5)

    p.y -= 1.55
    p.x += 0.16 * sin(boundary * 1.71)

    web = vertex(
        p,
        grip=0.54,
        wear=0.04,
        soil=0.36,
        side=0.92,
        web=1.0
    )

    webs[boundary] = web

    soften(top, 0.10)
    soften(bottom, 0.10)
    soften(web, 0.13)


# ------------------------------------------------------------------------
# Four full, blunt PVC fingers.
#
# The regular transverse loops pass through the supplied PIP and DIP
# centres. The free loops continue the metacarpal deformation zone.
# ------------------------------------------------------------------------

pad_specs = [
    (-0.31, 0.855, 0.60, 0.165, 0.99, 0.36, 0.943, 0.54),
    (0.23, 0.813, 0.73, 0.179, 0.91, -0.41, 0.923, 0.72),
    (0.36, 0.883, 0.58, 0.155, 0.84, -0.21, 0.775, 0.56),
    (-0.20, 0.792, 0.69, 0.164, 0.77, 0.39, 0.921, 0.43),
]

finger_loops = []
finger_joint_loops = {}

for fi, name in enumerate(finger_names):
    points, lengths, directions, stations = finger_data[fi]

    pip = stations[1]
    dip = stations[2]
    total = stations[3]

    radius = radii[fi]
    depth = depths[fi]

    extension = 1.65

    if name == "Middle":
        extension = (
            (-185.0 - points[-1].y)
            / directions[-1].y
        )

    end_u = total + extension
    cap_length = (11.25, 11.66, 11.05, 9.75)[fi]
    cap_start = end_u - cap_length

    root = [palm_root[fi * 6 + k] for k in range(7)]

    if fi == 3:
        root.append(palm_root[25])
    else:
        root.append(webs[fi + 1])

    root.extend(
        palm_root[50 - 6 * (fi + 1) + k]
        for k in range(7)
    )

    if fi == 0:
        root.append(palm_root[51])
    else:
        root.append(webs[fi])

    assert len(root) == 16

    # Seven proximal loops, six middle-phalanx intervals and four
    # distal intervals are followed by the rounded tip support loops.
    proximal = [
        lerp(11.8 if fi != 3 else 11.3, pip, i / 7.0)
        for i in range(8)
    ]

    middle = [
        lerp(pip, dip, i / 6.0)
        for i in range(1, 7)
    ]

    distal_sections = [
        lerp(dip, cap_start, i / 4.0)
        for i in range(1, 5)
    ]

    cap_sections = [
        cap_start + cap_length * t
        for t in (0.30, 0.55, 0.76, 0.91, 0.980)
    ]

    sections = proximal + middle + distal_sections + cap_sections

    phase = (0.71, 2.17, 4.31, 5.63)[fi]

    px, pv, pw, pl, pa, sx, sv, secondary = pad_specs[fi]

    loops = [root]
    previous = root

    for section_index, u in enumerate(sections):
        c, horizontal, vertical, tangent = finger_frame(fi, u)

        v = u / end_u
        ring = []

        cap_t = clamp((u - cap_start) / cap_length)
        cap_power = (2.39, 2.33, 2.42, 2.28)[fi]

        cap = max(
            0.0,
            1.0 - cap_t ** cap_power
        ) ** (1.0 / cap_power)

        width_profile = (
            0.991
            - 0.028 * smooth(11.0, pip - 7.0, u)
            + 0.036 * gauss(u, pip, 9.5)
            - 0.025 * smooth(pip + 4.0, dip - 5.0, u)
            + 0.027 * gauss(u, dip, 7.6)
            + 0.018 * smooth(dip, cap_start, u)
        )

        depth_profile = (
            1.008
            - 0.043 * smooth(11.0, pip - 7.0, u)
            + 0.041 * gauss(u, pip, 9.1)
            - 0.031 * smooth(pip + 3.0, dip - 5.0, u)
            + 0.032 * gauss(u, dip, 7.2)
            + 0.022 * smooth(dip, cap_start, u)
        )

        for k in range(16):
            a = finger_angle(k)
            ca, sa = cos(a), sin(a)

            dorsal = max(0.0, sa)
            pad = max(0.0, -sa)
            lateral = abs(ca)

            distal = smooth(dip - 3.0, cap_start + 2.0, u)

            xx = spow(ca, 0.819 - 0.036 * distal)
            zz = spow(sa, 0.865 - 0.101 * distal)

            if u < 0.5 * pip:
                joint = 0
                center = 0.0
            elif u < 0.5 * (pip + dip):
                joint = 1
                center = pip
            else:
                joint = 2
                center = dip

            inside = sa < 0.0
            along = u - center

            fold_mask = (
                smooth(0.19, 0.69, abs(sa))
                * (1.0 - smooth(9.0, 15.8, abs(along)))
            )

            fields, bunch = evaluate_folds(
                patterns[(fi, joint, inside)],
                ca * radius,
                along,
                fold_mask,
                -1.0 if joint == 1 else 1.0
            )

            loose = (
                0.145 * sin(3.0 * a + 0.095 * u + phase)
                + 0.098 * cos(5.0 * a - 0.073 * u)
                + 0.078 * sin(2.0 * a - 0.147 * u + phase)
            ) * (1.0 - smooth(0.72, 1.0, v))

            # Opposing radial samples retain the supplied centreline.
            joint_lock = (
                1.0
                - 0.86 * max(
                    gauss(u, pip, 2.4),
                    gauss(u, dip, 2.4)
                )
            )

            hw = (
                radius * width_profile
                + (0.54 * bunch + loose) * joint_lock
            )

            hd = (
                depth * depth_profile
                + (0.82 * bunch + loose) * joint_lock
            )

            hd += (
                0.35 * pad ** 2 * gauss(u, cap_start, 10.0)
                + 0.28 * dorsal ** 2 * gauss(u, pip, 9.0)
            ) * joint_lock

            hd -= (
                0.57 * pad ** 3.2
                + 0.27 * dorsal ** 3.0
            ) * distal * joint_lock

            local_x = xx * hw * cap
            local_z = zz * hd * cap

            # Slightly asymmetric dipped tips, with the terminal point
            # remaining on the specified finger axis.
            local_x += (
                0.21 * sin(phase + 0.51)
                * distal * pad * cap
            )

            tip_bias = (
                0.29 * ca * sin(phase + 0.4)
                - 0.18 * sa
                + 0.09 * sin(2.0 * a + phase)
            ) * cap * smooth(0.79, 0.97, v)

            p = (
                c
                + horizontal * local_x
                + vertical * local_z
                + tangent * tip_bias
            )

            # Keep the entire middle fingertip behind its terminal plane.
            if fi == 1 and cap_t > 0.0:
                p.y = max(p.y, -184.985)

            grip = smooth(
                -0.39, 0.75,
                -sa + 0.069 * sin(0.091 * u + phase + 2.0 * a)
            )

            side_grime = (
                lateral ** 2.15
                * (0.67 + 0.19 * sin(phase + 0.065 * u + 2.0 * a))
            )

            primary = (
                pa
                * gauss(ca, px + 0.09 * sin(phase + v * 8.0), pw)
                * gauss(v, pv + 0.032 * ca, pl)
            )

            secondary_contact = (
                secondary
                * gauss(ca, sx, 0.41)
                * gauss(v, sv - 0.030 * ca, 0.102)
            )

            shaft_contact = (
                0.29 * gauss(u, pip * 0.67, 14.0)
                + 0.35 * gauss(u, 0.47 * (pip + dip), 11.0)
            ) * pad

            wear = (
                max(primary, secondary_contact)
                * smooth(-0.27, 0.68, -sa)
                + shaft_contact
                + 0.16 * side_grime * smooth(0.68, 0.97, v)
                + 0.055 * gauss(u, pip, 10.0) * dorsal
            )

            tip_soil = smooth(
                0.59 + 0.046 * sin(phase + 2.0 * a),
                0.97,
                v
            )

            dirt = (
                0.071
                + 0.11 * grip
                + 0.15 * side_grime
                + tip_soil * (
                    0.19 + 0.14 * grip
                    + 0.043 * sin(phase + a)
                )
                + 0.11 * gauss(u, 7.0, 8.0) * lateral
            )

            if joint == 0:
                region = 10 + fi * 2 + int(inside)
            else:
                region = 30 + fi * 4 + 2 * (joint - 1) + int(inside)

            index = vertex(
                p,
                grip=grip,
                wear=wear,
                soil=dirt,
                side=side_grime,
                tip=tip_soil,
                web=gauss(u, 6.0, 7.0) * lateral,
                folds=fields,
                region=region
            )

            ring.append(index)

        bridge(previous, ring)

        previous = ring
        loops.append(ring)

        if abs(u - pip) < 0.0001:
            finger_joint_loops[(fi, 1)] = ring

        if abs(u - dip) < 0.0001:
            finger_joint_loops[(fi, 2)] = ring

    c, horizontal, vertical, tangent = finger_frame(fi, end_u)

    if fi == 1:
        c.y = -185.0

    tip = vertex(
        c,
        grip=(0.68, 0.60, 0.71, 0.60)[fi],
        wear=(0.53, 0.43, 0.57, 0.37)[fi],
        soil=(0.42, 0.46, 0.39, 0.37)[fi],
        side=0.19,
        tip=1.0
    )

    fan(previous, tip)

    finger_loops.append(loops)


# ------------------------------------------------------------------------
# Opposed thumb.
#
# The rectangular palm opening is converted into a rounded 28-edge
# deformation cage. Every subsequent loop belongs to this same skin.
# ------------------------------------------------------------------------

thumb_boundary = []

for s in palm_stations:
    thumb_boundary.append(palm_rows[s][1])

for j in reversed(opening_columns[:-1]):
    thumb_boundary.append(palm_rows[62.0][j])

for s in reversed(palm_stations[:-1]):
    thumb_boundary.append(palm_rows[s][45])

for j in opening_columns[1:-1]:
    thumb_boundary.append(palm_rows[6.0][j])

assert len(thumb_boundary) == 28
assert len(set(thumb_boundary)) == 28

# Rotate the indexing so sample zero lies along the dorsal thumb axis.
thumb_boundary = thumb_boundary[3:] + thumb_boundary[:3]

for index in thumb_boundary:
    soften(index, 0.105)

    for lane in range(4):
        fold_fields[lane][index].z *= 0.34


thumb_points = J["Thumb"]

thumb_d0 = (thumb_points[1] - thumb_points[0]).normalized()
thumb_d1 = (thumb_points[2] - thumb_points[1]).normalized()

thumb_proximal_length = (thumb_points[1] - thumb_points[0]).length
thumb_distal_length = (thumb_points[2] - thumb_points[1]).length

THUMB_N = 28


def thumb_angle(k):
    return PI * 0.5 - TAU * k / THUMB_N


def thumb_frame(u):
    # u is measured from the supplied interphalangeal joint.
    # The centreline passes through the prescribed point at u = 0.
    straight_center = (
        thumb_points[1]
        + (thumb_d0 if u < 0.0 else thumb_d1) * u
    )

    blend = smooth(-12.0, 12.0, u)

    curved_center = (
        thumb_points[1]
        + thumb_d0.lerp(thumb_d1, blend) * u
    )

    c = straight_center.lerp(curved_center, 0.74)

    # Spread the large directional change across the joint zone so
    # the inner support rings retain positive longitudinal spacing.
    angular_blend = clamp((u + 20.0) / 40.0)

    tangent = thumb_d0.slerp(
        thumb_d1,
        angular_blend
    ).normalized()

    horizontal = Vector((
        -tangent.y,
        tangent.x,
        0.0
    )).normalized()

    vertical = tangent.cross(horizontal).normalized()

    return c, horizontal, vertical, tangent


def thumb_grip(k, u):
    a = thumb_angle(k)
    roll = 0.64 + 0.43 * smooth(-17.0, 34.0, u)

    return smooth(
        -0.38, 0.75,
        -sin(a - roll)
        + 0.055 * sin(3.0 * a + 0.083 * u)
    )


def thumb_surface(k, u):
    c, horizontal, vertical, tangent = thumb_frame(u)

    a = thumb_angle(k)
    ca, sa = cos(a), sin(a)

    roll = 0.64 + 0.43 * smooth(-17.0, 34.0, u)

    pad_direction = -sin(a - roll)
    transverse = cos(a - roll)

    inside = pad_direction > 0.0
    grip = thumb_grip(k, u)

    mask = (
        smooth(0.19, 0.72, abs(pad_direction))
        * (1.0 - smooth(10.0, 17.0, abs(u)))
    )

    fields, bunch = evaluate_folds(
        thumb_patterns[inside],
        transverse * 14.0,
        u,
        mask
    )

    distal = smooth(10.0, 32.0, u)

    end_u = thumb_distal_length + 1.72
    cap_length = 12.5
    cap_start = end_u - cap_length
    cap_t = clamp((u - cap_start) / cap_length)

    cap = max(
        0.0,
        1.0 - cap_t ** 2.32
    ) ** (1.0 / 2.32)

    joint_lock = 1.0 - 0.87 * gauss(u, 0.0, 2.4)

    width = (
        14.0
        + 1.33 * (1.0 - smooth(-17.0, -3.0, u))
        + 0.45 * gauss(u, 0.0, 8.2)
        - 0.43 * smooth(7.0, 26.0, u)
        + 0.43 * bunch * joint_lock
    )

    depth = (
        14.1
        + 1.37 * (1.0 - smooth(-17.0, -3.0, u))
        + 0.41 * gauss(u, 0.0, 9.3)
        - 0.47 * smooth(6.0, 28.0, u)
        + 0.69 * bunch * joint_lock
    )

    exponent = 0.885 - 0.064 * distal

    x = spow(ca, exponent) * width
    z = spow(sa, exponent) * depth

    flatten = (
        0.74
        * max(0.0, pad_direction) ** 3.1
        * distal
    )

    x -= sin(roll) * flatten
    z += cos(roll) * flatten

    detail = (
        0.14 * sin(3.0 * a + u * 0.105)
        + 0.08 * cos(5.0 * a - u * 0.082)
    ) * joint_lock

    x += detail * ca
    z += detail * sa

    p = (
        c
        + horizontal * (x * cap)
        + vertical * (z * cap)
        + tangent * (
            (0.23 * sa - 0.13 * ca + 0.07 * sin(2.0 * a))
            * distal * cap
        )
    )

    wear = (
        0.035
        + 0.89 * gauss(transverse, -0.25, 0.65)
        * gauss(u, 33.0 + 2.6 * transverse, 13.5)
        * grip
        + 0.52 * gauss(transverse, 0.49, 0.40)
        * gauss(u, 40.5, 8.1)
        * grip
        + 0.20 * gauss(u, 9.5, 13.0) * grip
        + 0.063 * gauss(u, 0.0, 8.3) * (1.0 - grip)
    )

    side = abs(transverse) ** 2.1 * (
        0.63 + 0.17 * sin(a + u * 0.081)
    )

    tip = smooth(17.0, 43.0, u)

    soil = (
        0.064
        + 0.16 * grip
        + 0.13 * side
        + 0.23 * tip
        + 0.078 * gauss(u, -15.0, 8.0)
    )

    return (
        p, grip, wear, soil, side,
        tip, fields, 70 + int(inside)
    )


# The transition guides give the thumb a broad thenar heel, with a
# substantial saddle of fabric leading into the interdigital web.

thumb_guide_samples = {
    0: point(-49.0, 39.5, 8.4),
    2: point(-48.9, 51.8, 6.7),
    3: point(-49.4, 56.1, 4.0),
    4: point(-50.7, 58.2, -0.7),
    5: point(-51.0, 59.1, -5.3),
    6: point(-49.4, 58.7, -10.7),
    7: point(-46.2, 57.9, -15.7),
    8: point(-43.0, 57.1, -19.1),
    9: point(-39.9, 55.7, -21.8),
    11: point(-35.1, 51.1, -25.0),
    14: point(-36.7, 34.3, -29.1),
    17: point(-35.1, 16.8, -23.5),
    19: point(-40.4, 13.2, -17.5),
    21: point(-46.3, 15.1, -10.6),
    23: point(-47.0, 17.8, -2.2),
    25: point(-45.5, 21.4, 5.4),
    27: point(-47.6, 32.6, 8.3),
}


def thumb_guide(k):
    if k in thumb_guide_samples:
        return thumb_guide_samples[k].copy()

    keys = sorted(thumb_guide_samples)

    left = max(i for i in keys if i < k)
    right = min(i for i in keys if i > k)

    t = (k - left) / (right - left)

    return thumb_guide_samples[left].lerp(
        thumb_guide_samples[right], t
    )


thumb_first_u = -16.8

thumb_target = [
    thumb_surface(k, thumb_first_u)[0]
    for k in range(THUMB_N)
]

thumb_previous = thumb_boundary
thumb_loops = []

# Five shared support rings distribute the thumb-base deformation.
for stage, t in enumerate((0.15, 0.31, 0.49, 0.67, 0.84)):
    ring = []

    for k in range(THUMB_N):
        start = verts[thumb_boundary[k]]
        target = thumb_target[k]
        guide = thumb_guide(k)

        control = 2.0 * guide - 0.5 * (start + target)

        # Blend toward the direct interpolation near the small web.
        web_factor = gauss(k, 6.2, 2.0)
        control = control.lerp(
            start.lerp(target, 0.5),
            0.25 * web_factor
        )

        p = (
            start * ((1.0 - t) ** 2)
            + control * (2.0 * (1.0 - t) * t)
            + target * (t * t)
        )

        a = thumb_angle(k)
        ca, sa = cos(a), sin(a)

        web_x = (k - 6.7) * 4.1
        along = lerp(-17.0, 16.0, t)

        mask = (
            (1.0 - smooth(13.0, 27.0, abs(web_x)))
            * smooth(0.0, 0.28, t)
            * (1.0 - smooth(0.67, 1.0, t))
        )

        fields, bunch = evaluate_folds(
            thumb_base_pattern,
            web_x,
            along,
            mask
        )

        p.x += ca * bunch * 0.63
        p.z += sa * bunch * 0.74
        p.y -= ca * bunch * 0.47

        grip = lerp(
            handling[thumb_boundary[k]].x,
            thumb_grip(k, thumb_first_u),
            t
        )

        dirt = (
            0.069
            + 0.11 * grip
            + 0.19 * gauss(k, 6.5, 3.2)
        )

        index = vertex(
            p,
            grip=grip,
            wear=0.075 + 0.21 * grip * gauss(k, 12.0, 4.8),
            soil=dirt,
            side=0.27 + 0.29 * abs(ca),
            web=gauss(k, 6.5, 3.3),
            folds=fields,
            region=60
        )

        soften(index, 0.105 if stage in (0, 4) else 0.125)

        ring.append(index)

    bridge(thumb_previous, ring)

    thumb_previous = ring
    thumb_loops.append(ring)


thumb_end_u = thumb_distal_length + 1.72
thumb_cap_start = thumb_end_u - 12.5

thumb_sections = [
    -16.8, -12.6, -8.4, -4.2,
    0.0,
    4.2, 8.4, 12.6, 16.8, 21.0,
    26.0, 31.0, thumb_cap_start,
]

thumb_sections.extend(
    thumb_cap_start + 12.5 * t
    for t in (0.27, 0.51, 0.73, 0.89, 0.979)
)

for u in thumb_sections:
    ring = []

    for k in range(THUMB_N):
        p, grip, wear, soil, side, tip, fields, region = thumb_surface(
            k, u
        )

        index = vertex(
            p,
            grip=grip,
            wear=wear,
            soil=soil,
            side=side,
            tip=tip,
            web=gauss(k, 6.0, 3.0) * gauss(u, -17.0, 8.0),
            folds=fields,
            region=region
        )

        ring.append(index)

    bridge(thumb_previous, ring)

    thumb_previous = ring
    thumb_loops.append(ring)

    if abs(u) < 0.0001:
        thumb_joint_loop = ring

thumb_tip_point = (
    thumb_points[2] + thumb_d1 * 1.72
)

thumb_tip = vertex(
    thumb_tip_point,
    grip=0.74,
    wear=0.52,
    soil=0.43,
    side=0.17,
    tip=1.0
)

fan(thumb_previous, thumb_tip)


# ------------------------------------------------------------------------
# Restricted relaxation at branching transitions.
# No joint-centred finger or wrist ring is relaxed.
# ------------------------------------------------------------------------

neighbors = [set() for _ in verts]

for polygon in faces:
    for k, index in enumerate(polygon):
        other = polygon[(k + 1) % len(polygon)]

        neighbors[index].add(other)
        neighbors[other].add(index)

for iteration in range(3):
    changes = {}

    for index, weight in relax_weights.items():
        adjacent = neighbors[index]

        average = sum(
            (verts[i] for i in adjacent),
            Vector((0.0, 0.0, 0.0))
        ) / len(adjacent)

        changes[index] = verts[index].lerp(
            average,
            weight * (1.0 if iteration == 0 else 0.67)
        )

    for index, p in changes.items():
        verts[index] = p


# ------------------------------------------------------------------------
# Material-only surface details.
# The positions are attached to the original surface, so they follow
# deformation after the procedural channels are baked.
# ------------------------------------------------------------------------

flake_sites = [
    (palm_rows[42.0][12], 2.54, 0.66, 0.43, 1, 0.47),
    (knuckle_rows[3][16], 2.27, 0.59, -0.63, 2, 0.51),
    (palm_rows[52.0][37], 2.88, 0.70, 1.14, 0, 0.49),
    (finger_loops[0][14][11], 2.33, 0.61, -0.32, 0, 0.45),
    (finger_loops[1][10][10], 2.71, 0.68, 0.84, 1, 0.43),
    (thumb_loops[13][8], 2.25, 0.66, 0.49, 2, 0.48),
]

nick_site = finger_loops[0][9][1]


# ------------------------------------------------------------------------
# Mesh creation and normal verification.
# ------------------------------------------------------------------------

mesh = bpy.data.meshes.new("WorkGlove")

mesh.from_pydata(
    [tuple(p * 0.001) for p in verts],
    [],
    faces
)

mesh.update()

obj = bpy.data.objects.new("WorkGlove", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)


# ------------------------------------------------------------------------
# Principled material graph helpers.
# ------------------------------------------------------------------------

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
        if isinstance(value, (int, float)):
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

    def separate(self, value):
        n = self.node("ShaderNodeSeparateXYZ")
        self.feed(n.inputs[0], value)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def math(self, operation, a, b=None, clamped=False):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamped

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

    def inverse(self, a):
        return self.sub(1.0, a)

    def saturate(self, a):
        return self.math('MULTIPLY', a, 1.0, True)

    def vector(self, operation, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation

        self.feed(n.inputs[0], a)

        if b is not None:
            if operation == 'SCALE':
                self.feed(n.inputs["Scale"], b)
            else:
                self.feed(n.inputs[1], b)

        if operation in ('DOT_PRODUCT', 'DISTANCE', 'LENGTH'):
            return n.outputs["Value"]

        return n.outputs["Vector"]

    def noise(
        self, position, frequency,
        detail=3.0, roughness=0.60,
        distortion=0.0, label=""
    ):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'

        self.feed(n.inputs["Vector"], position)

        n.inputs["Scale"].default_value = frequency
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion

        return n.outputs["Fac"], n.outputs["Color"]

    def voronoi(self, position, frequency, smoothness, label=""):
        n = self.node("ShaderNodeTexVoronoi", label)

        n.voronoi_dimensions = '3D'
        n.feature = 'SMOOTH_F1'
        n.distance = 'EUCLIDEAN'

        self.feed(n.inputs["Vector"], position)

        n.inputs["Scale"].default_value = frequency
        n.inputs["Smoothness"].default_value = smoothness
        n.inputs["Randomness"].default_value = 1.0

        return n.outputs["Distance"]

    def ramp(
        self, value, low, high,
        out_low=0.0, out_high=1.0,
        label=""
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

        for n, level in sorted(levels.items(), key=lambda item: item[1]):
            row = offsets.get(level, 0)

            n.location = (
                1850 - 245 * level,
                260 - 270 * row
            )

            offsets[level] = row + 1

        self.bsdf.location = (1490, 260)
        self.out.location = (1850, 260)


pvc = Graph(
    "WorkGlove | Double-dipped burnt orange PVC",
    (0.565, 0.081, 0.006)
)

liner = Graph(
    "WorkGlove | Stained seamless cotton",
    (0.646, 0.538, 0.350)
)

closure = Graph(
    "WorkGlove | Recessed dark closure",
    (0.010, 0.008, 0.006)
)

mesh.materials.append(pvc.mat)
mesh.materials.append(liner.mat)
mesh.materials.append(closure.mat)

for polygon, material in zip(mesh.polygons, face_materials):
    polygon.material_index = material
    polygon.use_smooth = True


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
assert all(f.calc_area() > 1.0e-13 for f in bm.faces)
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


def surface_frame(index, rotation):
    v = bm.verts[index]
    normal = v.normal.normalized()

    guide = Vector((0.0, 1.0, 0.0))

    if abs(guide.dot(normal)) > 0.90:
        guide = Vector((1.0, 0.0, 0.0))

    tangent = (guide - normal * guide.dot(normal)).normalized()
    bitangent = normal.cross(tangent).normalized()

    axis = tangent * cos(rotation) + bitangent * sin(rotation)
    cross_axis = normal.cross(axis).normalized()

    return verts[index].copy(), axis, cross_axis, normal


flake_frames = []

for index, radius, aspect, rotation, torn, opacity in flake_sites:
    frame = surface_frame(index, rotation)

    flake_frames.append((
        *frame,
        radius, aspect, torn, opacity
    ))

nick_frame = surface_frame(nick_site, -0.48)

bm.to_mesh(mesh)
bm.free()

mesh.update()


# ------------------------------------------------------------------------
# Reference-space mesh attributes.
#
# No UV layer is created. All visible detail is evaluated across the
# complete surface in millimetres for subsequent texture baking.
# ------------------------------------------------------------------------

def vector_attribute(name, values):
    assert len(values) == len(mesh.vertices)

    attr = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )

    for element, value in zip(attr.data, values):
        element.vector = value


vector_attribute("Glove_RestMM", verts)
vector_attribute("Glove_Handling", handling)
vector_attribute("Glove_Exposure", exposure)
vector_attribute("Glove_Coating", coating)


def fold_corner_attribute(lane):
    attr = mesh.attributes.new(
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
                attr.data[li].vector = (12.0, 3.0, 0.0)
            continue

        if all(i in knuckle_lookup for i in indices):
            q_values = [
                cross_coordinate(knuckle_lookup[i][0])[0]
                for i in indices
            ]

            mean_q = sum(q_values) / len(q_values)
            fi = min(3, max(0, int(mean_q // 6)))

            for n, index in enumerate(indices):
                j, u = knuckle_lookup[index]
                q, side = cross_coordinate(j)

                if 6.0 * fi <= q <= 6.0 * (fi + 1):
                    fields, unused, unused_region = knuckle_folds(
                        j, u, fi
                    )

                    values[n] = Vector(fields[lane])

        else:
            active = [
                n for n, value in enumerate(values)
                if value.z > 0.016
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
                    Vector((12.0, 3.0, 0.0))
                    for _ in indices
                ]

        for li, value in zip(poly.loop_indices, values):
            attr.data[li].vector = value


for lane in range(4):
    fold_corner_attribute(lane)


# ------------------------------------------------------------------------
# Weathered, double-dipped PVC.
# ------------------------------------------------------------------------

g = pvc

position = g.attr("Glove_RestMM")

grip, abrasion, trapped_soil = g.separate(
    g.attr("Glove_Handling")
)

side, tip, web = g.separate(
    g.attr("Glove_Exposure")
)

dip, sleeve, lip = g.separate(
    g.attr("Glove_Coating")
)

hand = g.inverse(sleeve)
single_dip = g.inverse(dip)

macro, macro_color = g.noise(
    position, 0.018, 3.4, 0.60, 0.24,
    "Compound colour variation"
)

weather, weather_color = g.noise(
    position, 0.055, 3.7, 0.65, 0.37,
    "Uneven working exposure"
)

film, film_color = g.noise(
    position, 0.151, 3.2, 0.62, 0.25,
    "Uneven dipping thickness"
)

warp = g.vector(
    'SUBTRACT', weather_color, (0.5, 0.5, 0.5)
)

warped = g.vector(
    'ADD', position,
    g.vector('SCALE', warp, 4.25)
)

fine_warp = g.vector(
    'SUBTRACT', film_color, (0.5, 0.5, 0.5)
)

coating_coords = g.vector(
    'ADD', warped,
    g.vector('SCALE', fine_warp, 0.72)
)

grain, grain_color = g.noise(
    coating_coords, 0.62, 2.8, 0.60, 0.18,
    "Fine irregular PVC grain"
)

grain_warp = g.vector(
    'SUBTRACT', grain_color, (0.5, 0.5, 0.5)
)

pebble_coords = g.vector(
    'ADD', position,
    g.vector('SCALE', grain_warp, 0.47)
)

pebble = g.voronoi(
    pebble_coords, 0.79, 0.39,
    "Rounded fused orange-peel grain"
)

pebble_secondary = g.voronoi(
    coating_coords, 1.27, 0.47,
    "Smaller coating granules"
)

pebble = g.ramp(
    pebble, 0.055, 0.81, 1.0, 0.0
)

pebble_secondary = g.ramp(
    pebble_secondary, 0.035, 0.83, 1.0, 0.0
)

pebble_height = g.add(
    g.mul(pebble, 0.59),
    g.add(
        g.mul(pebble_secondary, 0.17),
        g.mul(grain, 0.24)
    )
)

micro, unused = g.noise(
    coating_coords, 2.17, 2.2, 0.55, 0.11,
    "Fine matt coating tooth"
)

lumps, unused = g.noise(
    coating_coords, 0.247, 3.1, 0.61, 0.29,
    "Soft double-dip surface"
)


# ------------------------------------------------------------------------
# Broken, broad rubber compression folds.
# ------------------------------------------------------------------------

fold_noise, unused = g.noise(
    warped, 0.132, 2.7, 0.61, 0.20,
    "Broad compression breakup"
)

fold_warp = g.add(
    g.mul(g.sub(film, 0.5), 0.65),
    g.mul(g.sub(grain, 0.5), 0.12)
)

fold_break = g.ramp(
    g.add(
        g.mul(fold_noise, 0.63),
        g.mul(weather, 0.37)
    ),
    0.30, 0.64, 0.33, 1.0
)

fold_relief = 0.0
fold_valleys = 0.0

for lane in range(4):
    distance, across, strength = g.separate(
        g.attr("Glove_Fold_%d" % lane)
    )

    active = g.mul(
        strength,
        g.ramp(strength, 0.045, 0.27)
    )

    taper = g.ramp(
        g.absolute(across),
        0.19, 1.095, 1.0, 0.0
    )

    distance = g.add(
        distance,
        g.mul(fold_warp, (0.76, -0.84, 0.63, -0.71)[lane])
    )

    distance = g.add(
        distance,
        g.mul(
            g.sub(fold_noise, 0.5),
            (0.39, 0.51, -0.42, 0.33)[lane]
        )
    )

    valley = g.ramp(
        g.absolute(distance),
        0.035, 1.41, 1.0, 0.0
    )

    shoulder = g.ramp(
        g.absolute(
            g.sub(distance, (1.52, -1.61, 1.43, -1.55)[lane])
        ),
        0.042, 1.79, 1.0, 0.0
    )

    compression = g.mul(
        g.mul(active, taper),
        fold_break
    )

    fold_relief = g.add(
        fold_relief,
        g.mul(
            compression,
            g.sub(
                g.mul(shoulder, 0.51),
                g.mul(valley, 0.77)
            )
        )
    )

    fold_valleys = g.maximum(
        fold_valleys,
        g.mul(compression, valley)
    )


# ------------------------------------------------------------------------
# Pressure wear and irregular smooth contact patches.
# ------------------------------------------------------------------------

rub_coords = g.vector(
    'MULTIPLY', warped, (0.83, 0.46, 0.73)
)

rub_field, unused = g.noise(
    rub_coords, 0.152, 3.2, 0.63, 0.48,
    "Broad pad abrasion"
)

rub_detail, unused = g.noise(
    coating_coords, 0.264, 2.8, 0.61, 0.33,
    "Irregular polished patch boundaries"
)

contact_field = g.add(
    abrasion,
    g.add(
        g.mul(g.sub(rub_field, 0.5), 0.83),
        g.add(
            g.mul(g.sub(weather, 0.5), 0.48),
            g.mul(g.sub(rub_detail, 0.5), 0.36)
        )
    )
)

polished = g.mul(
    g.ramp(contact_field, 0.116, 0.71),
    g.ramp(abrasion, 0.038, 0.25)
)

scuff = g.mul(
    g.ramp(rub_detail, 0.43, 0.69),
    g.mul(
        g.ramp(rub_field, 0.36, 0.67),
        g.ramp(abrasion, 0.06, 0.54)
    )
)

grain_retention = g.inverse(
    g.mul(polished, 0.92)
)

grain_strength = g.mul(
    grain_retention,
    g.add(0.21, g.mul(dip, 0.79))
)


# ------------------------------------------------------------------------
# Dirt embedded in the grain, along the sides and in the soft folds.
# ------------------------------------------------------------------------

soil_coords = g.vector(
    'MULTIPLY', warped, (0.79, 0.52, 0.89)
)

soil_noise, unused = g.noise(
    soil_coords, 0.103, 3.6, 0.66, 0.49,
    "Black-brown deck grime"
)

soil_field = g.add(
    g.mul(soil_noise, 0.57),
    g.add(
        g.mul(weather, 0.26),
        g.mul(macro, 0.17)
    )
)

soil_patches = g.ramp(soil_field, 0.38, 0.66)

embedded_grain = g.mul(
    g.ramp(
        pebble_height, 0.23, 0.55, 1.0, 0.0
    ),
    grain_retention
)

contact_soil = g.add(
    g.mul(trapped_soil, 0.86),
    g.add(
        g.mul(side, 0.18),
        g.add(
            g.mul(grip, 0.15),
            g.mul(web, 0.13)
        )
    )
)

soil = g.mul(
    contact_soil,
    g.add(0.39, g.mul(soil_patches, 0.96))
)

grain_soil = g.mul(
    embedded_grain,
    g.mul(
        g.add(0.23, g.mul(soil_patches, 0.61)),
        g.add(0.16, g.mul(contact_soil, 0.74))
    )
)

soil = g.add(soil, g.mul(grain_soil, 0.48))

fold_soil = g.mul(
    fold_valleys,
    g.mul(
        g.ramp(soil_noise, 0.42, 0.68),
        g.ramp(weather, 0.34, 0.65)
    )
)

soil = g.add(soil, g.mul(fold_soil, 0.34))

soil = g.add(
    soil,
    g.mul(
        g.mul(tip, 0.18),
        g.ramp(soil_noise, 0.33, 0.67)
    )
)

soil = g.mul(
    g.saturate(soil),
    g.add(0.36, g.mul(hand, 0.64))
)


# ------------------------------------------------------------------------
# Patchy dampness, drying fish slime, grey bait and light brine residue.
# ------------------------------------------------------------------------

wet_coords = g.vector(
    'MULTIPLY', warped, (0.73, 0.51, 0.91)
)

wet_field, unused = g.noise(
    wet_coords, 0.047, 3.35, 0.61, 0.41,
    "Localized wet PVC"
)

wetness = g.ramp(
    g.add(
        g.mul(wet_field, 0.74),
        g.add(
            g.mul(weather, 0.19),
            g.mul(grip, 0.07)
        )
    ),
    0.496, 0.661
)

wetness = g.mul(
    wetness,
    g.add(0.56, g.mul(hand, 0.44))
)

slime_coords = g.vector(
    'MULTIPLY', warped, (0.92, 0.284, 0.74)
)

slime_field, unused = g.noise(
    slime_coords, 0.119, 3.1, 0.61, 0.45,
    "Dragged fish slime"
)

slime_distribution, unused = g.noise(
    warped, 0.034, 2.8, 0.58, 0.27,
    "Residue accumulation"
)

slime = g.mul(
    g.ramp(
        g.add(slime_field, g.mul(grip, 0.064)),
        0.514, 0.694
    ),
    g.ramp(slime_distribution, 0.414, 0.662)
)

slime = g.mul(
    slime,
    g.add(0.25, g.mul(hand, 0.75))
)

wet_slime = g.mul(
    slime,
    g.ramp(wet_field, 0.436, 0.651)
)

dry_slime = g.mul(
    slime,
    g.inverse(g.mul(wetness, 0.95))
)

salt_coords = g.vector(
    'MULTIPLY', coating_coords, (0.86, 0.37, 0.66)
)

salt_field, unused = g.noise(
    salt_coords, 0.131, 3.0, 0.63, 0.30,
    "Soft dried brine smears"
)

salt_bloom, unused = g.noise(
    warped, 0.039, 2.7, 0.58, 0.23,
    "Irregular salt distribution"
)

salt = g.mul(
    g.ramp(salt_field, 0.558, 0.735),
    g.ramp(salt_bloom, 0.49, 0.68)
)

salt = g.mul(
    salt,
    g.inverse(g.mul(wetness, 0.87))
)

bait_local = g.vector(
    'SUBTRACT', warped, (17.5, -50.0, -21.0)
)

bait_local = g.vector(
    'MULTIPLY', bait_local, (0.047, 0.071, 0.086)
)

bait_distance = g.vector('LENGTH', bait_local)

bait_distance = g.add(
    bait_distance,
    g.add(
        g.mul(g.sub(weather, 0.5), 1.41),
        g.mul(g.sub(film, 0.5), 0.54)
    )
)

bait_stain = g.mul(
    g.ramp(bait_distance, 0.28, 1.33, 1.0, 0.0),
    g.ramp(soil_noise, 0.29, 0.66, 0.36, 1.0)
)

bait_stain = g.mul(bait_stain, grip)


# ------------------------------------------------------------------------
# Burnt orange compound and the deeper single-dipped gauntlet.
# ------------------------------------------------------------------------

pigment = g.ramp(
    g.add(
        g.mul(macro, 0.58),
        g.add(
            g.mul(weather, 0.27),
            g.mul(film, 0.15)
        )
    ),
    0.27, 0.73
)

double_color = g.mix(
    pigment,
    (0.455, 0.052, 0.0038),
    (0.742, 0.123, 0.0093),
    "Heavy burnt orange double dip"
)

single_color = g.mix(
    pigment,
    (0.335, 0.027, 0.0029),
    (0.604, 0.069, 0.0058),
    "Deeper red-orange single dip"
)

base = g.mix(
    dip,
    single_color,
    double_color,
    "Soft raised second-dip transition"
)

base = g.mix(
    g.mul(grip, 0.27),
    base,
    (0.330, 0.039, 0.0042),
    "Worked palm compound"
)

base = g.mix(
    g.mul(
        g.ramp(lumps, 0.28, 0.72),
        0.047
    ),
    base,
    (0.745, 0.148, 0.013),
    "Uneven dipping thickness"
)

base = g.mix(
    g.mul(polished, 0.31),
    base,
    (0.310, 0.045, 0.0067),
    "Dark compressed rubber"
)

base = g.mix(
    g.mul(scuff, 0.20),
    base,
    (0.527, 0.105, 0.016),
    "Broad rubbed scuffs"
)

wet_color = g.mix(
    macro,
    (0.218, 0.020, 0.0023),
    (0.456, 0.054, 0.0047)
)

base = g.mix(
    g.mul(wetness, 0.53),
    base,
    wet_color,
    "Darker wet patches"
)

soil_color = g.mix(
    soil_noise,
    (0.025, 0.019, 0.012),
    (0.126, 0.096, 0.061),
    "Black-brown accumulated dirt"
)

base = g.mix(
    g.mul(soil, 0.80),
    base,
    soil_color,
    "Working grime in grain and creases"
)

bait_color = g.mix(
    weather,
    (0.129, 0.119, 0.097),
    (0.361, 0.347, 0.292)
)

base = g.mix(
    g.mul(bait_stain, 0.67),
    base,
    bait_color,
    "Grey bait stain"
)

slime_color = g.mix(
    film,
    (0.085, 0.078, 0.038),
    (0.331, 0.305, 0.158)
)

base = g.mix(
    g.mul(wet_slime, 0.32),
    base,
    slime_color,
    "Damp fish residue"
)

base = g.mix(
    g.mul(dry_slime, 0.33),
    base,
    (0.404, 0.356, 0.218),
    "Thin dried slime"
)

base = g.mix(
    g.mul(salt, 0.25),
    base,
    (0.698, 0.603, 0.448),
    "Dried salt smears"
)


# ------------------------------------------------------------------------
# Flat, irregular fish scales.
#
# The substrate remains visible through restrained colour blending.
# There is no separate scale geometry, transparency or dark outline.
# ------------------------------------------------------------------------

flake_mask = 0.0
flake_coverage = 0.0
flake_tint = 0.0

flake_noise, unused = g.noise(
    position, 0.67, 2.4, 0.58, 0.20,
    "Irregular flake edges"
)

flake_jitter = g.mul(g.sub(flake_noise, 0.5), 0.35)

for si, frame in enumerate(flake_frames):
    center, axis, cross_axis, normal, radius, aspect, torn, opacity = frame

    local = g.vector('SUBTRACT', position, center)

    x = g.vector(
        'DOT_PRODUCT',
        local,
        axis * (1.0 / radius)
    )

    y = g.vector(
        'DOT_PRODUCT',
        local,
        cross_axis * (1.0 / (radius * aspect))
    )

    z = g.absolute(
        g.vector('DOT_PRODUCT', local, normal)
    )

    skew = (0.16, -0.23, 0.27, -0.13, 0.19, -0.21)[si]

    x1 = g.add(x, g.mul(y, skew))
    y1 = g.add(y, g.mul(x, -skew * 0.55))

    ax = g.absolute(x1)
    ay = g.absolute(y1)

    edge_a = g.add(g.mul(ax, 0.94), g.mul(ay, 0.28))
    edge_b = g.add(g.mul(ay, 0.92), g.mul(ax, 0.37))
    edge_c = g.add(g.mul(x1, 0.67), g.mul(y1, 0.74))
    edge_d = g.add(g.mul(x1, -0.77), g.mul(y1, 0.61))

    boundary = g.maximum(
        g.maximum(edge_a, edge_b),
        g.maximum(edge_c, edge_d)
    )

    boundary = g.add(
        boundary,
        g.mul(flake_jitter, 1.0 + 0.07 * si)
    )

    coverage = g.ramp(
        boundary, 0.78, 1.075, 1.0, 0.0
    )

    if torn == 1:
        tear = g.add(
            g.sub(y1, g.mul(x1, 0.34)),
            g.mul(flake_jitter, 2.23)
        )

        coverage = g.mul(
            coverage,
            g.ramp(tear, -0.34, -0.015)
        )

    elif torn == 2:
        tear = g.add(
            g.add(x1, g.mul(y1, 0.53)),
            g.mul(flake_jitter, 2.73)
        )

        coverage = g.mul(
            coverage,
            g.ramp(tear, -0.47, -0.10)
        )

    coverage = g.mul(
        coverage,
        g.ramp(z, 0.44, 1.22, 1.0, 0.0)
    )

    tint = g.ramp(
        g.add(
            g.mul(x1, 0.25),
            g.add(
                g.mul(y1, 0.17),
                g.mul(flake_noise, 0.58)
            )
        ),
        -0.27, 0.84, 0.19, 0.91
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
        g.mul(coverage, tint)
    )

flake_color = g.mix(
    flake_tint,
    (0.405, 0.477, 0.435),
    (0.767, 0.793, 0.726),
    "Thin silvery fish scales"
)

base = g.mix(
    flake_mask,
    base,
    flake_color,
    "Flat partly transparent-looking flakes"
)


# ------------------------------------------------------------------------
# One small torn nick exposing the cotton liner.
# ------------------------------------------------------------------------

nick_center, nick_axis, nick_cross, nick_normal = nick_frame

nick_local = g.vector('SUBTRACT', position, nick_center)

nick_x = g.vector(
    'DOT_PRODUCT', nick_local,
    nick_axis * (1.0 / 2.67)
)

nick_y = g.vector(
    'DOT_PRODUCT', nick_local,
    nick_cross * (1.0 / 1.13)
)

nick_z = g.absolute(
    g.vector('DOT_PRODUCT', nick_local, nick_normal)
)

nick_y = g.add(
    nick_y,
    g.add(
        g.mul(g.sub(grain, 0.5), 0.48),
        g.mul(nick_x, 0.17)
    )
)

nick_shape = g.add(
    g.mul(nick_x, nick_x),
    g.mul(nick_y, nick_y)
)

nick_shape = g.add(
    nick_shape,
    g.mul(g.sub(flake_noise, 0.5), 0.51)
)

nick = g.mul(
    g.ramp(nick_shape, 0.42, 1.15, 1.0, 0.0),
    g.ramp(nick_z, 0.35, 1.13, 1.0, 0.0)
)

nick_fibres, unused = g.noise(
    position, 1.64, 2.5, 0.59, 0.10,
    "Exposed cotton fibres"
)

nick_color = g.mix(
    nick_fibres,
    (0.458, 0.377, 0.242),
    (0.814, 0.718, 0.509)
)

base = g.mix(
    nick,
    base,
    nick_color,
    "Small worn-through nick"
)


# ------------------------------------------------------------------------
# Matt roughness, polished contact areas and localized wet sheen.
# ------------------------------------------------------------------------

roughness = g.add(
    0.654,
    g.add(
        g.mul(g.sub(weather, 0.5), 0.135),
        g.mul(g.sub(film, 0.5), 0.088)
    )
)

roughness = g.add(
    roughness,
    g.mul(g.sub(grain, 0.5), 0.063)
)

roughness = g.sub(
    roughness,
    g.mul(single_dip, 0.104)
)

roughness = g.sub(
    roughness,
    g.mul(polished, 0.131)
)

roughness = g.add(
    roughness,
    g.mul(soil, 0.061)
)

roughness = g.add(
    roughness,
    g.mul(salt, 0.083)
)

roughness = g.add(
    roughness,
    g.mul(dry_slime, 0.072)
)

roughness = g.blend(
    g.mul(wetness, 0.95),
    roughness,
    g.add(0.235, g.mul(film, 0.104))
)

roughness = g.blend(
    wet_slime,
    roughness,
    0.214
)

roughness = g.blend(
    g.mul(flake_coverage, 0.84),
    roughness,
    g.add(0.237, g.mul(flake_tint, 0.063))
)

roughness = g.blend(
    nick,
    roughness,
    0.814
)

roughness = g.maximum(
    0.19,
    g.minimum(0.85, roughness)
)


# ------------------------------------------------------------------------
# Layered normal relief.
# ------------------------------------------------------------------------

surface_mask = g.inverse(
    g.maximum(
        g.mul(flake_coverage, 0.85),
        nick
    )
)

fine_strength = g.mul(
    g.mul(
        g.add(0.12, g.mul(dip, 0.12)),
        g.inverse(g.mul(polished, 0.73))
    ),
    surface_mask
)

normal = g.bump(
    micro,
    fine_strength,
    0.000071,
    label="Fine matt PVC tooth"
)

normal = g.bump(
    grain,
    g.mul(
        g.mul(grain_strength, 0.29),
        surface_mask
    ),
    0.000148,
    normal,
    "Fine dipped grain"
)

normal = g.bump(
    pebble_height,
    g.mul(
        g.mul(grain_strength, 0.67),
        surface_mask
    ),
    0.000317,
    normal,
    "Fused coarse orange-peel grip"
)

normal = g.bump(
    lumps,
    g.mul(
        g.add(0.16, g.mul(dip, 0.18)),
        g.inverse(g.mul(polished, 0.53))
    ),
    0.000308,
    normal,
    "Soft coating irregularities"
)

normal = g.bump(
    fold_relief,
    0.71,
    0.000735,
    normal,
    "Broad broken compression folds"
)

normal = g.bump(
    g.add(
        g.mul(dry_slime, 0.57),
        g.add(
            g.mul(salt, 0.31),
            g.mul(wet_slime, 0.25)
        )
    ),
    0.21,
    0.000095,
    normal,
    "Thin drying deposits"
)

normal = g.bump(
    flake_coverage,
    0.15,
    0.000028,
    normal,
    "Almost flush organic scales"
)

normal = g.bump(
    g.sub(
        g.mul(nick_fibres, g.mul(nick, 0.28)),
        nick
    ),
    0.62,
    0.00043,
    normal,
    "Shallow nick exposing cotton"
)

g.finish(base, roughness, normal)


# ------------------------------------------------------------------------
# Seamless cotton interior.
# ------------------------------------------------------------------------

g = liner

position = g.attr("Glove_RestMM")

unused_grip, unused_wear, liner_soil = g.separate(
    g.attr("Glove_Handling")
)

x, y, z = g.separate(position)

liner_macro, liner_macro_color = g.noise(
    position, 0.037, 3.5, 0.65, 0.31,
    "Absorbed moisture"
)

liner_spots, unused = g.noise(
    position, 0.142, 3.4, 0.66, 0.26,
    "Uneven cotton staining"
)

liner_warp = g.vector(
    'SUBTRACT',
    liner_macro_color,
    (0.5, 0.5, 0.5)
)

liner_coords = g.vector(
    'ADD',
    position,
    g.vector('SCALE', liner_warp, 1.67)
)

fibre_coords = g.vector(
    'MULTIPLY', liner_coords, (1.27, 0.56, 1.19)
)

fibres, unused = g.noise(
    fibre_coords, 2.84, 2.5, 0.59, 0.12,
    "Fine cotton fibres"
)

thread, unused = g.noise(
    liner_coords, 1.18, 2.9, 0.61, 0.17,
    "Seamless liner texture"
)

cotton = g.mix(
    liner_spots,
    (0.465, 0.389, 0.253),
    (0.815, 0.733, 0.531),
    "Unbleached off-white cotton"
)

cotton = g.mix(
    g.mul(g.ramp(thread, 0.28, 0.71), 0.13),
    cotton,
    (0.872, 0.783, 0.589)
)

liner_stain = g.ramp(
    g.add(
        g.mul(liner_macro, 0.66),
        g.mul(liner_spots, 0.34)
    ),
    0.39, 0.69
)

rim_dirt = g.ramp(
    y, 104.0, 119.0, 0.0, 0.86
)

liner_stain = g.saturate(
    g.add(
        g.mul(liner_stain, 0.56),
        g.add(
            g.mul(rim_dirt, 0.23),
            g.mul(liner_soil, 0.26)
        )
    )
)

cotton = g.mix(
    liner_stain,
    cotton,
    (0.156, 0.112, 0.061),
    "Stained cuff lining"
)

recess = g.ramp(
    y, 90.0, 117.0, 0.68, 0.0
)

cotton = g.mix(
    recess,
    cotton,
    (0.070, 0.055, 0.034),
    "Depth inside the cuff"
)

liner_roughness = g.add(
    0.795,
    g.mul(g.sub(fibres, 0.5), 0.12)
)

liner_roughness = g.sub(
    liner_roughness,
    g.mul(liner_stain, 0.081)
)

liner_normal = g.bump(
    fibres,
    0.27,
    0.000103,
    label="Cotton fibre tooth"
)

liner_normal = g.bump(
    thread,
    0.38,
    0.000186,
    liner_normal,
    "Soft seamless textile"
)

g.finish(cotton, liner_roughness, liner_normal)


# ------------------------------------------------------------------------
# Dark, opaque recessed closure.
# ------------------------------------------------------------------------

g = closure

position = g.attr("Glove_RestMM")

disc_noise, unused = g.noise(
    position, 0.37, 2.8, 0.58, 0.11,
    "Dark recessed fabric"
)

disc_color = g.mix(
    disc_noise,
    (0.0030, 0.0025, 0.0020),
    (0.0160, 0.0130, 0.0090)
)

disc_normal = g.bump(
    disc_noise,
    0.16,
    0.000102
)

g.finish(disc_color, 0.835, disc_normal)


# ------------------------------------------------------------------------
# Final validation.
#
# The asset remains a single closed mesh. No armature, separate moving
# parts, UV layers, texture images or unapplied modifiers are created.
# ------------------------------------------------------------------------

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 9000
assert len(mesh.vertices) == len(verts)
assert len(mesh.uv_layers) == 0
assert len(obj.modifiers) == 0

assert len(mesh.materials) == 3
assert all(poly.material_index < 3 for poly in mesh.polygons)

assert all(
    len([
        node for node in material.node_tree.nodes
        if node.type == 'BSDF_PRINCIPLED'
    ]) == 1
    for material in mesh.materials
)

assert all(
    material.node_tree.nodes.get("Principled BSDF") is not None
    or any(
        node.type == 'BSDF_PRINCIPLED'
        for node in material.node_tree.nodes
    )
    for material in mesh.materials
)

ymin = min(v.co.y for v in mesh.vertices)
ymax = max(v.co.y for v in mesh.vertices)
zmin = min(v.co.z for v in mesh.vertices)
zmax = max(v.co.z for v in mesh.vertices)

assert abs(ymin + 0.185) < 0.000002
assert abs(ymax - 0.120) < 0.000002
assert abs((ymax - ymin) - 0.305) < 0.000003
assert zmin < 0.0 < zmax

knuckle_ring = knuckle_rows[4]

knuckle_width = (
    max(mesh.vertices[i].co.x for i in knuckle_ring)
    - min(mesh.vertices[i].co.x for i in knuckle_ring)
)

knuckle_depth = (
    max(mesh.vertices[i].co.z for i in knuckle_ring)
    - min(mesh.vertices[i].co.z for i in knuckle_ring)
)

assert 0.105 <= knuckle_width <= 0.115
assert 0.032 <= knuckle_depth <= 0.038

wrist_width = (
    max(mesh.vertices[i].co.x for i in wrist_ring)
    - min(mesh.vertices[i].co.x for i in wrist_ring)
)

wrist_depth = (
    max(mesh.vertices[i].co.z for i in wrist_ring)
    - min(mesh.vertices[i].co.z for i in wrist_ring)
)

assert 0.073 <= wrist_width <= 0.077
assert 0.053 <= wrist_depth <= 0.057

for fi, name in enumerate(finger_names):
    for joint in (1, 2):
        ring = finger_joint_loops[(fi, joint)]

        center = sum(
            (verts[i] for i in ring),
            Vector((0.0, 0.0, 0.0))
        ) / len(ring)

        assert len(ring) == 16
        assert (center - J[name][joint]).length < 0.55

thumb_center = sum(
    (verts[i] for i in thumb_joint_loop),
    Vector((0.0, 0.0, 0.0))
) / len(thumb_joint_loop)

assert len(thumb_joint_loop) == 28
assert (thumb_center - J["Thumb"][1]).length < 0.60

assert len(flake_frames) == 6
assert len(finger_loops) == 4

obj.name = "WorkGlove"
mesh.name = "WorkGlove"

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
