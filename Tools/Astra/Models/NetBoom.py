import bpy
import bmesh
import mathutils
import math
import random

# NetBoom
# Metres, Z up, forward -Y, deck mounting plane Z = 0.
# One mesh, one material, no UVs or external dependencies.

random.seed(73194)

V = mathutils.Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))
F = -Y
PI = math.pi
TAU = 2.0 * PI

bm = bmesh.new()

coating_layer = bm.verts.layers.float_color.new("Coating")
service_layer = bm.verts.layers.float_color.new("Service")
zone_layer = bm.verts.layers.float_color.new("Fabrication")

# Linear RGB. Alpha identifies painted and machined surfaces.
GREEN = (0.015, 0.073, 0.046, 1.0)
GREEN_LIGHT = (0.023, 0.096, 0.061, 1.0)
GREEN_DARK = (0.009, 0.043, 0.029, 1.0)
WELD_GREEN = (0.014, 0.055, 0.036, 1.0)
YELLOW = (0.775, 0.409, 0.032, 1.0)
YELLOW_DARK = (0.664, 0.314, 0.021, 1.0)
IRON = (0.194, 0.211, 0.207, 0.0)
DARK_IRON = (0.077, 0.087, 0.083, 0.0)
ZINC = (0.318, 0.329, 0.306, 0.0)
STEEL = (0.395, 0.415, 0.398, 0.0)
TRACK = (0.545, 0.568, 0.552, 0.0)
BRASS = (0.365, 0.231, 0.076, 0.0)
GASKET = (0.007, 0.011, 0.009, 1.0)

# Fabrication channels identify distinct physical wear environments.
GENERAL = (0.0, 0.0, 0.0, 0.0)
POST = (1.0, 0.0, 0.0, 0.0)
CHEEK = (0.0, 1.0, 0.0, 0.0)
FOOT = (0.0, 0.0, 1.0, 0.0)
WELD = (0.0, 0.0, 0.0, 1.0)

def sat(x):
    return max(0.0, min(1.0, x))


def vertex(p, colour, edge=0.0, runoff=0.0, rub=0.0,
           oil=0.0, zone=GENERAL):
    v = bm.verts.new(V(p))
    v[coating_layer] = colour
    v[service_layer] = (
        sat(edge), sat(runoff), sat(rub), sat(oil)
    )
    v[zone_layer] = zone
    return v


def face(verts, smooth=False):
    f = bm.faces.new(verts)
    f.smooth = smooth
    return f


def bridge(a, b, smooth=True):
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), smooth)


def close_rows(rows, smooth=True, caps=True, cyclic=False):
    for i in range(len(rows) - 1):
        bridge(rows[i], rows[i + 1], smooth)
    if cyclic:
        bridge(rows[-1], rows[0], False)
    elif caps:
        face(tuple(reversed(rows[0])), False)
        face(tuple(rows[-1]), False)


def basis(axis):
    w = V(axis).normalized()
    ref = X if abs(w.dot(X)) < 0.92 else Z
    u = (ref - w * ref.dot(w)).normalized()
    return u, w.cross(u).normalized(), w


def profile(origin, axis, rings, segments=24, phase=0.0,
            smooth=True, variation=0.035, zone=GENERAL):
    origin = V(origin)
    u, v, w = basis(axis)
    rows = []
    offset = random.uniform(0.0, TAU)

    for item in rings:
        d, r, colour, edge, runoff, rub = item[:6]
        oil = item[6] if len(item) > 6 else 0.0
        row = []

        for i in range(segments):
            a = phase + TAU * i / segments
            radial = u * math.cos(a) + v * math.sin(a)
            local = (
                0.45 * math.sin(a * 3.0 + offset)
                + 0.30 * math.sin(a * 7.0 - offset * 0.7)
                + random.uniform(-0.4, 0.4)
            )
            row.append(vertex(
                origin + w * d + radial * r,
                colour,
                edge + variation * local,
                runoff * (0.91 + 0.09 * math.cos(a * 2.0 + offset)),
                rub + variation * 0.45 * local,
                oil,
                zone
            ))

        rows.append(row)

    close_rows(rows, smooth)
    return rows


def polygon_area(points):
    return 0.5 * sum(
        points[i][0] * points[(i + 1) % len(points)][1]
        - points[(i + 1) % len(points)][0] * points[i][1]
        for i in range(len(points))
    )


def inset_polygon(points, distance):
    result = []
    count = len(points)

    for i in range(count):
        a = V(points[i - 1])
        b = V(points[i])
        c = V(points[(i + 1) % count])

        ab = (b - a).normalized()
        bc = (c - b).normalized()
        na = V((-ab.y, ab.x))
        nb = V((-bc.y, bc.x))

        den = max(0.12, 1.0 + na.dot(nb))
        q = b + (na + nb) * (distance / den)
        result.append((q.x, q.y))

    return result


def plate(origin, u, v, points, half, bevel, colour,
          margin=0.005, edge=0.86, runoff=0.32, rub=0.10,
          plain=False, broad_sides=False, zone=GENERAL):
    origin = V(origin)
    u = V(u).normalized()
    v = V(v).normalized()
    w = u.cross(v).normalized()
    points = list(points)

    if polygon_area(points) < 0.0:
        points.reverse()

    if plain:
        section = [
            (-half, 0.0, 0.08),
            (half, 0.0, 0.08)
        ]
    elif broad_sides:
        # Separate the vulnerable corners from the broad side panels.
        section = [
            (-half, bevel + margin, 0.035),
            (-half, bevel, edge * 0.83),
            (-half + bevel, 0.0, edge),
            (-half + bevel + margin, 0.0, 0.055),
            (half - bevel - margin, 0.0, 0.055),
            (half - bevel, 0.0, edge),
            (half, bevel, edge * 0.83),
            (half, bevel + margin, 0.035)
        ]
    else:
        section = [
            (-half, bevel + margin, 0.035),
            (-half, bevel, edge * 0.83),
            (-half + bevel, 0.0, edge),
            (half - bevel, 0.0, edge),
            (half, bevel, edge * 0.83),
            (half, bevel + margin, 0.035)
        ]

    rows = []
    phase = random.uniform(0.0, TAU)

    for d, inset, exposure in section:
        polygon = inset_polygon(points, inset) if inset else points
        row = []

        for i, (a, b) in enumerate(polygon):
            p = origin + u * a + v * b + w * d
            k = math.sin(i * 2.17 + phase)
            local_edge = exposure * (0.91 + 0.15 * k)
            local_runoff = runoff * (
                0.77 + 0.23 * math.sin(i * 4.1 + phase)
            )
            local_rub = rub * (0.74 + 0.26 * k)

            row.append(vertex(
                p, colour, local_edge, local_runoff,
                local_rub, 0.0, zone
            ))

        rows.append(row)

    close_rows(rows, False)
    return rows


def clipped_rectangle(width, height, clip):
    a = width * 0.5
    b = height * 0.5
    return [
        (-a + clip, -b),
        (a - clip, -b),
        (a, -b + clip),
        (a, b - clip),
        (a - clip, b),
        (-a + clip, b),
        (-a, b - clip),
        (-a, -b + clip)
    ]


# --------------------------------------------------------------------
# Low deposited weld fillets
# --------------------------------------------------------------------

def fillet_weld(sample, size, resolution, colour=WELD_GREEN,
                exposure=0.64, runoff=0.78):
    phase1 = random.uniform(0.0, TAU)
    phase2 = random.uniform(0.0, TAU)
    phase3 = random.uniform(0.0, TAU)

    section = [
        (-0.24, 1.03, 0.85),
        (0.24, 0.79, 0.41),
        (0.72, 0.34, 0.52),
        (1.06, -0.22, 0.95)
    ]

    rows = [[] for _ in section]

    for i in range(resolution):
        a = TAU * i / resolution
        ripple = (
            1.0
            + 0.072 * math.sin(5.0 * a + phase1)
            + 0.047 * math.sin(11.0 * a + phase2)
            + 0.032 * math.sin(17.0 * a + phase3)
            + random.uniform(-0.029, 0.029)
        )
        uneven = 1.0 + 0.065 * math.sin(7.0 * a - phase2)

        for j, (dr, dz, wear) in enumerate(section):
            p = sample(a, dr * size * ripple, dz * size * uneven)
            rows[j].append(vertex(
                p, colour,
                exposure * wear + random.uniform(-0.045, 0.055),
                runoff * (0.85 + 0.15 * math.sin(3.0 * a + phase1)),
                0.06, 0.055, WELD
            ))

    close_rows(rows, True, caps=False, cyclic=True)


def circular_weld(origin, axis, radius, size, resolution=36,
                  colour=WELD_GREEN, exposure=0.68, runoff=0.79):
    origin = V(origin)
    u, v, w = basis(axis)

    def sample(a, dr, dz):
        radial = u * math.cos(a) + v * math.sin(a)
        return origin + radial * (radius + dr) + w * dz

    fillet_weld(sample, size, resolution, colour, exposure, runoff)


def straight_weld(start, end, out_a, out_b, size, steps=5):
    start = V(start)
    end = V(end)
    out_a = V(out_a).normalized()
    out_b = V(out_b).normalized()
    rows = []

    for i in range(steps):
        t = i / (steps - 1)
        p = start.lerp(end, t)
        scale = size * random.uniform(0.91, 1.09)

        if i == 0 or i == steps - 1:
            scale *= 0.72

        row = []
        for da, db, wear in [
            (-0.23, 0.98, 0.59),
            (0.32, 0.74, 0.31),
            (0.81, 0.28, 0.38),
            (1.00, -0.22, 0.63)
        ]:
            row.append(vertex(
                p + out_a * (da * scale) + out_b * (db * scale),
                WELD_GREEN, wear, 0.77, 0.05, 0.07, WELD
            ))
        rows.append(row)

    close_rows(rows, True)


# --------------------------------------------------------------------
# Bolts, washers and grease fittings
# --------------------------------------------------------------------

def washer(origin, axis, radius, height, segments=12,
           colour=IRON, detailed=False):
    if detailed:
        rings = [
            (-0.00045, radius * 0.96, colour, 0.40, 0.61, 0.25, 0.12),
            (height * 0.69, radius, colour, 0.65, 0.52, 0.34, 0.09),
            (height, radius * 0.91, colour, 0.76, 0.48, 0.46, 0.08)
        ]
    else:
        rings = [
            (-0.0004, radius, colour, 0.51, 0.50, 0.28, 0.10),
            (height, radius * 0.97, colour, 0.69, 0.46, 0.40, 0.08)
        ]

    profile(origin, axis, rings, segments, variation=0.06)


def hex_head(origin, axis, radius, height,
             colour=ZINC, phase=None, oil=0.08):
    if phase is None:
        phase = random.uniform(0.0, PI / 3.0)

    profile(
        origin, axis,
        [
            (-0.00055, radius, colour, 0.40, 0.54, 0.23, oil),
            (height * 0.78, radius, colour, 0.72, 0.42, 0.38, oil),
            (height, radius * 0.83, colour, 0.82, 0.32, 0.52, oil)
        ],
        6, phase, False, 0.09
    )


def exposed_stud(origin, axis, radius, height, segments=10):
    profile(
        origin, axis,
        [
            (-0.0005, radius, DARK_IRON, 0.38, 0.46, 0.21, 0.17),
            (height * 0.76, radius, IRON, 0.67, 0.37, 0.50, 0.11),
            (height, radius * 0.78, ZINC, 0.70, 0.28, 0.65, 0.08)
        ],
        segments, variation=0.06
    )


def through_fastener(head_pos, nut_pos, axis, scale=1.0):
    axis = V(axis).normalized()
    head_pos = V(head_pos)
    nut_pos = V(nut_pos)
    h = 0.0033 * scale
    r = 0.019 * scale

    washer(head_pos, -axis, r, h, 10, DARK_IRON)
    hex_head(
        head_pos - axis * h, -axis,
        0.0143 * scale, 0.011 * scale, IRON
    )

    washer(nut_pos, axis, r, h, 10, IRON)
    hex_head(
        nut_pos + axis * h, axis,
        0.0146 * scale, 0.013 * scale, ZINC
    )

    exposed_stud(
        nut_pos + axis * (h + 0.0127 * scale), axis,
        0.0083 * scale, 0.0057 * scale, 8
    )


def grease_nipple(origin, axis):
    origin = V(origin)
    axis = V(axis).normalized()

    profile(
        origin, axis,
        [
            (-0.0006, 0.0070, BRASS, 0.46, 0.23, 0.35, 0.58),
            (0.0050, 0.0070, BRASS, 0.78, 0.17, 0.51, 0.47)
        ],
        6, random.uniform(0.0, 0.8), False
    )

    profile(
        origin, axis,
        [
            (0.0045, 0.0043, DARK_IRON, 0.42, 0.15, 0.39, 0.72),
            (0.0084, 0.0030, STEEL, 0.35, 0.10, 0.72, 0.65),
            (0.0104, 0.0047, STEEL, 0.38, 0.08, 0.83, 0.48),
            (0.0130, 0.0044, STEEL, 0.48, 0.08, 0.88, 0.38),
            (0.0146, 0.0025, STEEL, 0.51, 0.06, 0.92, 0.34)
        ],
        8
    )


# --------------------------------------------------------------------
# Deck mounting
# --------------------------------------------------------------------

profile(
    (0, 0, 0), Z,
    [
        (0.0000, 0.2210, GREEN_DARK, 0.54, 0.90, 0.15, 0.16),
        (0.0035, 0.2250, GREEN_DARK, 0.94, 0.91, 0.20, 0.15),
        (0.0315, 0.2250, GREEN, 0.74, 0.83, 0.18, 0.13),
        (0.0360, 0.2205, GREEN, 0.96, 0.77, 0.25, 0.12),
        (0.0360, 0.2090, GREEN, 0.06, 0.69, 0.08, 0.10)
    ],
    40, zone=FOOT
)

profile(
    (0, 0, 0), Z,
    [
        (0.0320, 0.1260, GREEN_DARK, 0.49, 0.87, 0.07, 0.17),
        (0.1430, 0.1260, GREEN, 0.10, 0.71, 0.08, 0.12),
        (0.1840, 0.1150, GREEN, 0.23, 0.62, 0.07, 0.09),
        (0.1940, 0.1090, GREEN_LIGHT, 0.74, 0.71, 0.12, 0.08),
        (0.1940, 0.0980, GREEN, 0.29, 0.68, 0.06, 0.08)
    ],
    32, zone=FOOT
)

circular_weld((0, 0, 0.036), Z, 0.126, 0.0092, 44)
circular_weld((0, 0, 0.194), Z, 0.095, 0.0080, 44)

for i in range(8):
    a = PI / 8.0 + i * PI / 4.0
    p = V((0.183 * math.cos(a), 0.183 * math.sin(a), 0.036))

    washer(p, Z, 0.0230, 0.0045, 12, IRON, True)

    nut_h = random.uniform(0.0168, 0.0180)
    hex_head(
        p + Z * 0.0043, Z, 0.0177, nut_h,
        ZINC if i not in (1, 5, 6) else IRON,
        oil=random.uniform(0.12, 0.25)
    )

    exposed_stud(
        p + Z * (0.0040 + nut_h), Z,
        0.0101, random.uniform(0.0058, 0.0087), 10
    )

for i in range(4):
    a = i * PI / 2.0
    radial = V((math.cos(a), math.sin(a), 0.0))
    tangent = Z.cross(radial)

    plate(
        (0, 0, 0), radial, Z,
        [
            (0.1220, 0.0340),
            (0.2020, 0.0340),
            (0.2020, 0.0510),
            (0.1430, 0.1430),
            (0.1220, 0.1430)
        ],
        0.0080, 0.0016, GREEN,
        margin=0.0033, edge=0.83, runoff=0.74, rub=0.11
    )

    for side in (-1.0, 1.0):
        outward = tangent * side

        straight_weld(
            radial * 0.130 + outward * 0.008 + Z * 0.036,
            radial * 0.198 + outward * 0.008 + Z * 0.036,
            outward, Z, 0.0058
        )
        straight_weld(
            radial * 0.1257 + outward * 0.008 + Z * 0.042,
            radial * 0.1257 + outward * 0.008 + Z * 0.137,
            outward, radial, 0.0053
        )


# --------------------------------------------------------------------
# Main post
# --------------------------------------------------------------------

post_sections = [
    (0.1120, 0.0950, 0.12, 0.75, 0.02, 0.12),
    (0.1970, 0.0950, 0.64, 0.88, 0.08, 0.08),
    (0.2380, 0.0950, 0.13, 0.66, 0.04, 0.05),
    (0.4800, 0.0950, 0.04, 0.40, 0.03, 0.025),
    (0.8300, 0.0950, 0.03, 0.36, 0.12, 0.02),
    (1.1600, 0.0950, 0.04, 0.44, 0.24, 0.025),
    (1.5400, 0.0950, 0.04, 0.57, 0.28, 0.035),
    (1.8920, 0.0950, 0.04, 0.83, 0.17, 0.035),
    (2.0550, 0.0950, 0.09, 0.90, 0.08, 0.04),
    (2.4000, 0.0950, 0.06, 0.78, 0.06, 0.05),
    (2.5740, 0.0950, 0.20, 0.77, 0.07, 0.06),
    (2.6000, 0.0950, 0.55, 0.51, 0.08, 0.08)
]

post_rows = []

for z, radius, edge, runoff, base_rub, oil in post_sections:
    row = []

    for i in range(40):
        a = TAU * i / 40.0
        ca = math.cos(a)
        sa = math.sin(a)
        front = max(0.0, -sa)

        contact1 = math.exp(
            -((ca + 0.35 - 0.07 * math.sin(z * 4.1)) / 0.32) ** 2
        )
        contact2 = math.exp(
            -((ca - 0.73 + 0.05 * math.cos(z * 5.4)) / 0.24) ** 2
        )

        rub = base_rub * (
            0.20 + front * (1.94 * contact1 + 1.12 * contact2)
        )

        joint_run = runoff * (
            0.53 + 0.38 * front
            + 0.15 * math.sin(a * 5.0 + 0.86)
            + 0.10 * math.sin(a * 9.0 - 1.74)
        )

        row.append(vertex(
            (radius * ca, radius * sa, z),
            GREEN,
            edge + random.uniform(-0.012, 0.012),
            joint_run,
            rub,
            oil,
            POST
        ))

    post_rows.append(row)

close_rows(post_rows, True)

profile(
    (0, 0, 0), Z,
    [
        (2.5920, 0.0970, GREEN_DARK, 0.40, 0.63, 0.08, 0.05),
        (2.6055, 0.0980, GREEN, 0.82, 0.50, 0.14, 0.04),
        (2.6100, 0.0935, GREEN_LIGHT, 0.92, 0.33, 0.16, 0.03),
        (2.6100, 0.0850, GREEN_LIGHT, 0.07, 0.26, 0.07, 0.02)
    ],
    40
)

circular_weld(
    (0, 0, 2.592), -Z, 0.095,
    0.0048, 40, WELD_GREEN, 0.68, 0.78
)


# --------------------------------------------------------------------
# Cope-cut horizontal arm and diagonal brace
# --------------------------------------------------------------------

ARM_Z = 2.500
POST_R = 0.095
ARM_R = 0.075


def coped_member(start, direction, radius, end_distance,
                 segments, end_on_arm=False):
    start = V(start)
    direction = V(direction).normalized()
    u, v, w = basis(direction)

    def radial(a):
        return u * math.cos(a) + v * math.sin(a)

    def at_post(a, dr=0.0, da=0.0):
        p = start + radial(a) * (radius + dr)
        target_y = -math.sqrt(
            max(0.000001, POST_R ** 2 - p.x ** 2)
        )
        t = (target_y - p.y) / w.y
        return p + w * (t + da)

    def at_end(a, dr=0.0, da=0.0):
        p = start + radial(a) * (radius + dr)

        if end_on_arm:
            target_z = ARM_Z - math.sqrt(
                max(0.000001, ARM_R ** 2 - p.x ** 2)
            )
            t = (target_z - p.z) / w.z
            return p + w * (t - da)

        return p + w * (end_distance - da)

    rows = []

    if end_on_arm:
        stations = [
            (0.000, -0.0030, 0.49, 0.87),
            (0.105, 0.0000, 0.09, 0.47),
            (0.860, 0.0000, 0.08, 0.66),
            (1.000, -0.0030, 0.52, 0.89)
        ]
    else:
        stations = [
            (0.000, -0.0035, 0.55, 0.84),
            (0.190, 0.0000, 0.06, 0.43),
            (1.000, -0.0020, 0.44, 0.72)
        ]

    for t, penetration, edge, rain in stations:
        row = []

        for i in range(segments):
            a = TAU * i / segments
            a0 = at_post(a)
            a1 = at_end(a)
            p = a0.lerp(a1, t)

            if t == 0.0:
                p += w * penetration
            elif t == 1.0:
                p -= w * penetration

            r = radial(a)
            underside = max(0.0, -r.z)
            side_wear = max(0.0, r.x) ** 4

            row.append(vertex(
                p, GREEN,
                edge + random.uniform(-0.022, 0.022),
                rain * (0.66 + 0.34 * underside),
                0.045 + side_wear * (0.10 if end_on_arm else 0.16),
                0.035 + underside * 0.045
            ))

        rows.append(row)

    close_rows(rows, True)

    fillet_weld(
        at_post,
        0.0070 if end_on_arm else 0.0084,
        28 if end_on_arm else 44,
        WELD_GREEN, 0.77, 0.94
    )

    if end_on_arm:
        fillet_weld(
            at_end, 0.0070, 28,
            WELD_GREEN, 0.74, 0.90
        )


coped_member(
    (0, 0, ARM_Z), F,
    ARM_R, 0.528, 28, False
)

brace_start = V((0, 0, 1.905))
brace_target = V((0, -0.466, ARM_Z))

coped_member(
    brace_start,
    brace_target - brace_start,
    0.042, 0.0, 20, True
)


# --------------------------------------------------------------------
# Serviceable boom flange
# --------------------------------------------------------------------

flange_outline = clipped_rectangle(0.214, 0.210, 0.019)
seal_outline = clipped_rectangle(0.207, 0.203, 0.018)

plate(
    (0, -0.5350, ARM_Z), X, Z,
    flange_outline, 0.0105, 0.0022,
    GREEN, margin=0.0060, edge=0.86, runoff=0.68
)

plate(
    (0, -0.5470, ARM_Z), X, Z,
    seal_outline, 0.00165, 0.0,
    GASKET, plain=True
)

plate(
    (0, -0.5590, ARM_Z), X, Z,
    flange_outline, 0.0105, 0.0022,
    GREEN_LIGHT, margin=0.0060, edge=0.91, runoff=0.73
)

circular_weld(
    (0, -0.5245, ARM_Z), Y,
    ARM_R, 0.0068, 32, WELD_GREEN, 0.72, 0.85
)

circular_weld(
    (0, -0.5695, ARM_Z), F,
    ARM_R, 0.0068, 32, WELD_GREEN, 0.69, 0.88
)

for sx in (-1.0, 1.0):
    for sz in (-1.0, 1.0):
        through_fastener(
            (sx * 0.077, -0.5245, ARM_Z + sz * 0.075),
            (sx * 0.077, -0.5695, ARM_Z + sz * 0.075),
            F, 0.98
        )

profile(
    (0, 0, ARM_Z), F,
    [
        (0.5650, 0.0750, GREEN, 0.37, 0.76, 0.08),
        (0.6040, 0.0750, GREEN, 0.06, 0.56, 0.09),
        (0.6430, 0.0750, GREEN, 0.15, 0.70, 0.10),
        (0.6510, 0.0775, WELD_GREEN, 0.58, 0.78, 0.12),
        (0.6750, 0.0770, GREEN_DARK, 0.30, 0.61, 0.08)
    ],
    28
)

plate(
    (0, -0.764, ARM_Z), F, Z,
    clipped_rectangle(0.216, 0.158, 0.012),
    0.0790, 0.0028, GREEN_DARK,
    margin=0.0070, edge=0.86, runoff=0.73,
    rub=0.10, broad_sides=True
)


# --------------------------------------------------------------------
# Sheave block
# --------------------------------------------------------------------

WHEEL_Y = -0.780
WHEEL_Z = 2.215
wheel_center = V((0.0, WHEEL_Y, WHEEL_Z))

cheek_outline = [
    (0.660, 2.544),
    (0.679, 2.567),
    (0.876, 2.567),
    (0.898, 2.544),
    (0.898, 2.452),
    (0.860, WHEEL_Z)
]

for i in range(1, 9):
    a = PI * i / 8.0
    cheek_outline.append((
        0.780 + 0.080 * math.cos(a),
        WHEEL_Z - 0.080 * math.sin(a)
    ))

cheek_outline.append((0.660, 2.452))

for side in (-1.0, 1.0):
    plate(
        (side * 0.0875, 0, 0), F, Z,
        cheek_outline, 0.0095, 0.0022,
        YELLOW if side > 0 else YELLOW_DARK,
        margin=0.0090, edge=0.97,
        runoff=0.74, rub=0.16, zone=CHEEK
    )

for forward in (0.718, 0.834):
    through_fastener(
        (-0.0970, -forward, 2.500),
        (0.0970, -forward, 2.500),
        X, 1.11
    )

# Solid turned steel sheave with recessed webs, substantial rim lips,
# and a dished, burnished running groove.
wheel_profile = [
    (-0.0540, 0.0590, GREEN_DARK, 0.22, 0.50, 0.12, 0.35),
    (-0.0530, 0.0710, GREEN, 0.55, 0.53, 0.16, 0.21),
    (-0.0390, 0.0820, GREEN_DARK, 0.16, 0.57, 0.11, 0.14),
    (-0.0390, 0.1190, GREEN, 0.08, 0.47, 0.14, 0.10),
    (-0.0520, 0.1320, GREEN, 0.51, 0.56, 0.28, 0.13),
    (-0.0548, 0.1465, GREEN, 0.39, 0.49, 0.29, 0.11),
    (-0.0550, 0.1510, YELLOW_DARK, 0.58, 0.43, 0.43, 0.12),
    (-0.0510, 0.1580, YELLOW, 0.84, 0.37, 0.64, 0.10),
    (-0.0430, 0.1610, YELLOW, 0.94, 0.32, 0.78, 0.10),
    (-0.0360, 0.1590, IRON, 0.67, 0.22, 0.74, 0.13),
    (-0.0290, 0.1490, STEEL, 0.32, 0.14, 0.91, 0.16),
    (-0.0210, 0.1370, TRACK, 0.21, 0.09, 0.98, 0.17),
    (-0.0100, 0.1300, TRACK, 0.12, 0.08, 1.00, 0.16),
    (0.0000, 0.1280, TRACK, 0.10, 0.07, 1.00, 0.15),
    (0.0110, 0.1305, TRACK, 0.14, 0.08, 1.00, 0.16),
    (0.0210, 0.1370, TRACK, 0.19, 0.10, 0.98, 0.18),
    (0.0290, 0.1490, STEEL, 0.36, 0.14, 0.92, 0.14),
    (0.0360, 0.1590, IRON, 0.69, 0.23, 0.76, 0.12),
    (0.0430, 0.1610, YELLOW, 0.96, 0.35, 0.79, 0.11),
    (0.0510, 0.1580, YELLOW, 0.82, 0.38, 0.59, 0.10),
    (0.0550, 0.1510, YELLOW_DARK, 0.56, 0.41, 0.42, 0.12),
    (0.0547, 0.1460, GREEN, 0.37, 0.47, 0.27, 0.13),
    (0.0520, 0.1320, GREEN, 0.52, 0.54, 0.28, 0.14),
    (0.0390, 0.1190, GREEN, 0.08, 0.51, 0.14, 0.12),
    (0.0390, 0.0820, GREEN_DARK, 0.19, 0.64, 0.12, 0.16),
    (0.0540, 0.0670, GREEN_DARK, 0.43, 0.59, 0.19, 0.27)
]

profile(
    wheel_center, X, wheel_profile, 40,
    variation=0.032
)

profile(
    wheel_center, X,
    [
        (-0.1030, 0.0430, DARK_IRON, 0.28, 0.44, 0.38, 0.70),
        (0.1030, 0.0430, DARK_IRON, 0.32, 0.41, 0.42, 0.73)
    ],
    16
)

for side in (-1.0, 1.0):
    axis = X * side
    boss_origin = wheel_center + axis * 0.0970

    profile(
        boss_origin, axis,
        [
            (-0.0020, 0.0670, GREEN_DARK, 0.48, 0.76, 0.12, 0.41),
            (0.0090, 0.0670, GREEN, 0.52, 0.61, 0.24, 0.35),
            (0.0150, 0.0610, GREEN, 0.89, 0.52, 0.34, 0.29),
            (0.0150, 0.0560, GREEN_DARK, 0.12, 0.64, 0.19, 0.35)
        ],
        20
    )

    for j in range(3):
        a = TAU * j / 3.0 + 0.20 + 0.13 * side
        p = (
            boss_origin
            + axis * 0.0150
            + Y * (0.0495 * math.cos(a))
            + Z * (0.0495 * math.sin(a))
        )
        hex_head(p, axis, 0.0081, 0.0061, IRON, oil=0.37)

    p = boss_origin + axis * 0.0150
    washer(p, axis, 0.0360, 0.0048, 16, DARK_IRON, True)

    if side > 0.0:
        hex_head(
            p + axis * 0.0045, axis,
            0.0300, 0.0205, IRON, phase=0.19, oil=0.41
        )
        exposed_stud(
            p + axis * 0.0245, axis,
            0.0168, 0.0080, 16
        )
        grease_nipple(p + axis * 0.0323, axis)
    else:
        profile(
            p, axis,
            [
                (0.0040, 0.0310, DARK_IRON, 0.48, 0.49, 0.39, 0.56),
                (0.0140, 0.0310, IRON, 0.74, 0.39, 0.52, 0.46),
                (0.0180, 0.0270, IRON, 0.69, 0.36, 0.56, 0.47)
            ],
            16
        )
        grease_nipple(p + axis * 0.0178, axis)


# --------------------------------------------------------------------
# Final mesh
# --------------------------------------------------------------------

bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.normal_update()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

for e in bm.edges:
    if not e.is_manifold:
        e.smooth = False
        continue

    f1, f2 = e.link_faces
    e.smooth = (
        f1.smooth and f2.smooth
        and f1.normal.dot(f2.normal) > 0.745
    )

triangle_count = sum(len(f.verts) - 2 for f in bm.faces)

assert triangle_count <= 12000, "NetBoom triangle budget exceeded"
assert all(e.is_manifold for e in bm.edges), "Open component detected"

mesh = bpy.data.meshes.new("NetBoom")
bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("NetBoom", mesh)
bpy.context.scene.collection.objects.link(obj)

obj["triangle_count"] = triangle_count
obj["post_diameter_m"] = 0.19
obj["post_height_m"] = 2.61
obj["arm_diameter_m"] = 0.15
obj["sheave_reach_m"] = 0.78


# --------------------------------------------------------------------
# Single Principled material
# --------------------------------------------------------------------

mat = bpy.data.materials.new("NetBoom | Weathered Atlantic Steel")
mat.use_nodes = True
mat.diffuse_color = (0.020, 0.082, 0.053, 1.0)

nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()


def node(kind, name=None):
    n = nodes.new(kind)
    if name:
        n.name = name
        n.label = name
    return n


def put(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def operation(op, a, b=None, name=None):
    n = node("ShaderNodeMath", name)
    n.operation = op
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    return n.outputs[0]


def add(a, b):
    return operation("ADD", a, b)


def sub(a, b):
    return operation("SUBTRACT", a, b)


def mul(a, b):
    return operation("MULTIPLY", a, b)


def maximum(a, b):
    return operation("MAXIMUM", a, b)


def minimum(a, b):
    return operation("MINIMUM", a, b)


def absolute(a):
    return operation("ABSOLUTE", a)


def square(a):
    return mul(a, a)


def sqrt(a):
    return operation("SQRT", a)


def clamp(a):
    return minimum(1.0, maximum(0.0, a))


def inverse(a):
    return sub(1.0, a)


def remap(a, lo, hi, outlo=0.0, outhi=1.0, name=None):
    n = node("ShaderNodeMapRange", name)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    put(n.inputs["Value"], a)
    put(n.inputs["From Min"], lo)
    put(n.inputs["From Max"], hi)
    put(n.inputs["To Min"], outlo)
    put(n.inputs["To Max"], outhi)
    return n.outputs["Result"]


def mix(factor, a, b, name=None):
    n = node("ShaderNodeMixRGB", name)
    n.blend_type = 'MIX'
    n.use_clamp = False
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def multiply_colour(colour, factor, name=None):
    n = node("ShaderNodeMixRGB", name)
    n.blend_type = 'MULTIPLY'
    n.inputs[0].default_value = 1.0
    put(n.inputs[1], colour)
    put(n.inputs[2], factor)
    return n.outputs[0]


def vector_math(op, a, b, name=None):
    n = node("ShaderNodeVectorMath", name)
    n.operation = op
    put(n.inputs[0], a)
    put(n.inputs[1], b)
    return n.outputs[0]


def scaled_vector(vector, scale):
    return vector_math("MULTIPLY", vector, scale)


def offset_vector(vector, offset):
    return vector_math("ADD", vector, offset)


def separate(vector, name=None):
    n = node("ShaderNodeSeparateXYZ", name)
    put(n.inputs[0], vector)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def noise(vector, scale, detail, roughness, distortion=0.0,
          name=None, colour=False):
    n = node("ShaderNodeTexNoise", name)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], vector)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Detail"], detail)
    put(n.inputs["Roughness"], roughness)
    put(n.inputs["Distortion"], distortion)
    return n.outputs["Color"] if colour else n.outputs["Fac"]


def weighted(a, weight):
    return mul(sub(a, 0.5), weight)


def scalar_colour(value):
    n = node("ShaderNodeCombineXYZ")
    for i in range(3):
        put(n.inputs[i], value)
    return n.outputs[0]


def distance2(a, b):
    return sqrt(add(square(a), square(b)))


def attribute(name, label):
    n = node("ShaderNodeAttribute", label)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n


coord = node("ShaderNodeTexCoord", "Local metre coordinates")
position = coord.outputs["Object"]
px, py, pz = separate(position, "Object position")

coat_attr = attribute("Coating", "Original coating")
service_attr = attribute("Service", "Mechanical exposure")
zones = attribute("Fabrication", "Physical wear regions")

paint_flag = remap(coat_attr.outputs["Alpha"], 0.38, 0.62)
bare_flag = inverse(paint_flag)
base_coat = coat_attr.outputs["Color"]

edge_access, runoff_access, contact = separate(
    service_attr.outputs["Color"], "Edges, runoff and contact"
)
oil_access = service_attr.outputs["Alpha"]

post_zone, cheek_zone, foot_zone = separate(
    zones.outputs["Color"], "Post, cheeks and deck flange"
)
weld_zone = zones.outputs["Alpha"]


# --------------------------------------------------------------------
# Independent scales of coating degradation
# --------------------------------------------------------------------

broad = noise(
    position, 2.65, 4.2, 0.61, 0.24,
    "Large-scale exposure"
)
cloud = noise(
    offset_vector(position, (1.37, -4.82, 7.61)),
    9.7, 4.5, 0.68, 0.39,
    "Chalky pigment clouds"
)
medium = noise(
    offset_vector(position, (-1.73, 5.31, -2.07)),
    31.0, 4.0, 0.68, 0.43,
    "Flaking paint"
)
chips = noise(
    offset_vector(position, (6.21, 0.92, -4.18)),
    121.0, 3.6, 0.71, 0.32,
    "Broken chip boundaries"
)
grain = noise(
    position, 410.0, 2.3, 0.63, 0.08,
    "Enamel and oxide grain"
)
micro = noise(
    offset_vector(position, (3.11, 8.47, 1.53)),
    1130.0, 2.0, 0.62, 0.0,
    "Fine surface texture"
)
rust_age = noise(
    offset_vector(position, (-3.42, 1.79, 6.13)),
    17.5, 4.1, 0.71, 0.42,
    "Corrosion age"
)
rust_grain = noise(
    offset_vector(position, (8.4, 2.7, 1.8)),
    186.0, 3.0, 0.73, 0.22,
    "Pitted iron oxide"
)

# Gravity-aligned deposits.
warp = noise(
    scaled_vector(position, (5.8, 5.8, 2.1)),
    1.0, 3.2, 0.65, 0.27,
    "Runoff deflection", True
)
warp = vector_math("SUBTRACT", warp, (0.5, 0.5, 0.5))
warp = scaled_vector(warp, (0.025, 0.025, 0.004))
drip_space = vector_math("ADD", position, warp)

long_run = noise(
    scaled_vector(drip_space, (48.0, 48.0, 3.3)),
    1.0, 3.4, 0.63, 0.17,
    "Long gravity streaks"
)
thin_run = noise(
    scaled_vector(
        offset_vector(drip_space, (0.037, -0.061, 0.27)),
        (169.0, 169.0, 7.2)
    ),
    1.0, 2.7, 0.65, 0.14,
    "Fine salt rivulets"
)
run_break = noise(
    scaled_vector(position, (14.0, 14.0, 10.0)),
    1.0, 3.8, 0.69, 0.28,
    "Dry interruptions in runoff"
)

# Directional abrasion.
scratch_warp = noise(
    scaled_vector(position, (6.0, 6.0, 3.0)),
    1.0, 3.0, 0.63, 0.32,
    "Scuff path variation", True
)
scratch_warp = vector_math(
    "SUBTRACT", scratch_warp, (0.5, 0.5, 0.5)
)
scratch_space = vector_math(
    "ADD", position,
    scaled_vector(scratch_warp, (0.016, 0.014, 0.005))
)

scuff = noise(
    scaled_vector(scratch_space, (237.0, 194.0, 15.0)),
    1.0, 2.8, 0.62, 0.18,
    "Hauling scratches"
)
cross_scuff = noise(
    scaled_vector(
        offset_vector(position, (2.4, 7.2, -2.9)),
        (25.0, 137.0, 287.0)
    ),
    1.0, 2.5, 0.64, 0.12,
    "Handling scratches"
)
drag = noise(
    scaled_vector(
        offset_vector(scratch_space, (-1.1, 0.53, 3.02)),
        (65.0, 84.0, 6.8)
    ),
    1.0, 3.1, 0.65, 0.21,
    "Long irregular rubbing"
)

scratch_mask = maximum(
    remap(scuff, 0.603, 0.737),
    mul(0.67, remap(cross_scuff, 0.647, 0.765))
)


# --------------------------------------------------------------------
# Localised working wear on the post
# --------------------------------------------------------------------

# Each swipe follows its own oblique route around the cylindrical post.
# Width, travel, severity and the local breakup are independent.
# Protected portions of the shaft cannot acquire random bare patches.

sx, sy, sz = separate(scratch_space, "Distorted contact coordinates")


def shaft_swipe(angle, center_z, half_length, width, slope, severity):
    a = math.radians(angle)
    ux = math.sin(a)
    uy = -math.cos(a)
    tx = math.cos(a)
    ty = math.sin(a)

    axial = sub(sz, center_z)
    tangent = add(mul(sx, tx), mul(sy, ty))
    facing = add(mul(px, ux), mul(py, uy))

    lateral = sub(tangent, mul(axial, slope))
    across = mul(absolute(lateral), 1.0 / width)
    along = mul(axial, 1.0 / half_length)

    outline = add(
        across,
        add(
            mul(square(along), 0.92),
            add(weighted(medium, 0.44), weighted(chips, 0.24))
        )
    )

    shape = inverse(remap(outline, 0.13, 1.16))
    side_mask = remap(facing, 0.059, 0.082)

    return mul(mul(shape, side_mask), severity)


working_wear = 0.0

for stroke in (
    (-53.0, 1.505, 0.203, 0.0195, 0.085, 1.00),
    (-40.0, 1.404, 0.128, 0.0061, 0.105, 0.91),
    (-71.0, 1.154, 0.120, 0.0145, -0.143, 0.87),
    (-24.0, 1.799, 0.094, 0.0110, 0.207, 0.92),
    (23.0, 1.254, 0.086, 0.0160, -0.195, 0.85),
    (61.0, 1.580, 0.161, 0.0138, 0.063, 0.96),
    (78.0, 1.646, 0.066, 0.0063, 0.130, 0.82),
    (111.0, 1.842, 0.078, 0.0155, -0.270, 0.83),
    (155.0, 1.388, 0.075, 0.0115, 0.205, 0.76),
    (-123.0, 1.079, 0.104, 0.0120, -0.144, 0.84),
    (-84.0, 0.783, 0.167, 0.0140, 0.132, 0.90),
    (42.0, 0.550, 0.119, 0.0100, -0.163, 0.81)
):
    working_wear = maximum(working_wear, shaft_swipe(*stroke))

working_wear = mul(working_wear, post_zone)

worked_path = mul(
    working_wear,
    add(
        0.63,
        add(
            mul(remap(drag, 0.31, 0.70), 0.35),
            mul(scratch_mask, 0.31)
        )
    )
)

# A muted, wider hand-polished zone surrounds the actual scratches.
hand_zone = mul(
    post_zone,
    mul(
        remap(pz, 0.77, 1.12),
        inverse(remap(pz, 1.62, 1.96))
    )
)

hand_polish = mul(
    hand_zone,
    mul(
        remap(sub(0.03, py), 0.018, 0.119),
        add(0.27, mul(remap(drag, 0.28, 0.71), 0.73))
    )
)


# --------------------------------------------------------------------
# Four painted warning bands
# --------------------------------------------------------------------

band_z = add(
    pz,
    add(
        weighted(cloud, 0.0052),
        add(
            weighted(medium, 0.0029),
            add(weighted(chips, 0.0023), weighted(grain, 0.0007))
        )
    )
)

band = 0.0
band_rim = 0.0
band_age = 0.0

for center, width, age in (
    (1.133, 0.111, 0.83),
    (1.367, 0.108, 1.00),
    (1.601, 0.112, 0.91),
    (1.834, 0.110, 0.72)
):
    distance = absolute(sub(band_z, center))
    half_width = width * 0.5

    stripe = inverse(
        remap(distance, half_width - 0.0005, half_width + 0.0005)
    )
    boundary = inverse(
        remap(
            absolute(sub(distance, half_width)),
            0.0003, 0.0085
        )
    )

    band = maximum(band, stripe)
    band_rim = maximum(band_rim, boundary)
    band_age = maximum(band_age, mul(stripe, age))

band = mul(band, post_zone)
band_rim = mul(band_rim, post_zone)
band_age = mul(band_age, post_zone)

# Yellow loses adhesion before the underlying marine enamel.
band_failure = add(
    mul(working_wear, 0.83),
    add(
        mul(band_rim, 0.54),
        add(
            mul(hand_polish, 0.19),
            add(
                weighted(medium, 1.02),
                add(weighted(chips, 0.79), weighted(grain, 0.31))
            )
        )
    )
)

band_loss = mul(
    band,
    mul(
        band_age,
        remap(band_failure, 0.475, 0.645)
    )
)

surviving_band = mul(band, inverse(band_loss))

yellow_coat = mix(
    remap(add(broad, weighted(cloud, 0.43)), 0.32, 0.70),
    (0.698, 0.342, 0.023, 1.0),
    (0.857, 0.505, 0.071, 1.0),
    "Uneven safety-yellow pigment"
)

paint_colour = mix(
    surviving_band, base_coat, yellow_coat,
    "Four worn warning bands"
)


# --------------------------------------------------------------------
# Wear and deposits around physical joints and bolt seats
# --------------------------------------------------------------------

# The post-side seam of the upper boom.
upper_seam_distance = absolute(
    sub(distance2(px, sub(pz, ARM_Z)), ARM_R)
)
front_post = mul(
    post_zone,
    inverse(remap(py, -0.044, -0.012))
)
upper_seam = mul(
    front_post,
    inverse(remap(upper_seam_distance, 0.0010, 0.0140))
)

# The brace intersects the shaft on an elliptical saddle.
brace_axis = (brace_target - brace_start).normalized()
brace_perp = add(
    mul(py, -brace_axis.z),
    mul(sub(pz, 1.905), brace_axis.y)
)
brace_seam_distance = absolute(
    sub(distance2(px, brace_perp), 0.042)
)
brace_seam = mul(
    front_post,
    inverse(remap(brace_seam_distance, 0.0010, 0.0125))
)

post_seams = maximum(upper_seam, brace_seam)

# Different-length runoff paths beneath each welded saddle.
upper_trail = mul(
    front_post,
    mul(
        inverse(remap(absolute(px), 0.040, 0.083)),
        mul(
            remap(pz, 1.98, 2.28),
            inverse(remap(pz, 2.42, 2.50))
        )
    )
)

brace_trail = mul(
    front_post,
    mul(
        inverse(remap(absolute(px), 0.023, 0.057)),
        mul(
            remap(pz, 1.41, 1.78),
            inverse(remap(pz, 1.97, 2.07))
        )
    )
)

post_trail = maximum(upper_trail, brace_trail)

# Distances to the actual crosshead fasteners and bearing covers.
bolt_y = minimum(
    absolute(add(py, 0.718)),
    absolute(add(py, 0.834))
)
bolt_distance = distance2(bolt_y, sub(pz, 2.500))

cheek_bolt_halo = mul(
    cheek_zone,
    inverse(remap(bolt_distance, 0.0200, 0.0340))
)

cheek_bolt_edge = mul(
    cheek_zone,
    inverse(
        remap(absolute(sub(bolt_distance, 0.0210)), 0.0007, 0.0085)
    )
)

bearing_distance = distance2(
    add(py, 0.780), sub(pz, WHEEL_Z)
)
bearing_halo = mul(
    cheek_zone,
    inverse(remap(bearing_distance, 0.0655, 0.0825))
)

bearing_edge = mul(
    cheek_zone,
    inverse(
        remap(
            absolute(sub(bearing_distance, 0.0670)),
            0.0007, 0.0080
        )
    )
)

cheek_trail = mul(
    cheek_zone,
    mul(
        inverse(remap(bolt_y, 0.003, 0.028)),
        mul(
            remap(pz, 2.288, 2.413),
            inverse(remap(pz, 2.477, 2.501))
        )
    )
)

# Deck fastening pattern folded into one octant.
ax = absolute(px)
ay = absolute(py)
major = maximum(ax, ay)
minor = minimum(ax, ay)

anchor_distance = distance2(
    sub(major, 0.183 * math.cos(PI / 8.0)),
    sub(minor, 0.183 * math.sin(PI / 8.0))
)

anchor_halo = mul(
    foot_zone,
    inverse(remap(anchor_distance, 0.0220, 0.0360))
)

anchor_edge = mul(
    foot_zone,
    inverse(
        remap(
            absolute(sub(anchor_distance, 0.0230)),
            0.0007, 0.0085
        )
    )
)

joint_edge = maximum(
    post_seams,
    maximum(
        anchor_edge,
        maximum(cheek_bolt_edge, bearing_edge)
    )
)

joint_halo = maximum(
    anchor_halo,
    maximum(cheek_bolt_halo, bearing_halo)
)

effective_runoff = clamp(
    add(
        mul(runoff_access, 0.77),
        add(
            mul(post_trail, 0.48),
            add(
                mul(cheek_trail, 0.59),
                mul(weld_zone, 0.14)
            )
        )
    )
)

long_mask = remap(long_run, 0.506, 0.701)
fine_mask = remap(thin_run, 0.551, 0.731)

run_strength = mul(
    effective_runoff,
    add(0.19, mul(0.81, remap(run_break, 0.27, 0.67)))
)

salt_streak = mul(
    run_strength,
    clamp(add(mul(long_mask, 0.80), mul(fine_mask, 0.85)))
)


# --------------------------------------------------------------------
# Pigment, primer, steel and corrosion
# --------------------------------------------------------------------

fade = clamp(
    add(
        0.028,
        add(
            mul(0.13, remap(broad, 0.26, 0.73)),
            mul(0.14, remap(cloud, 0.34, 0.70))
        )
    )
)

faded_colour = mix(
    fade, paint_colour,
    (0.208, 0.254, 0.214, 1.0),
    "Chalked marine enamel"
)

pigment_variation = add(
    0.967,
    add(
        weighted(broad, 0.38),
        add(weighted(medium, 0.24), weighted(grain, 0.10))
    )
)

faded_colour = multiply_colour(
    faded_colour, scalar_colour(pigment_variation)
)

contact_path = mul(
    contact,
    add(
        0.39,
        add(
            mul(0.40, remap(scuff, 0.34, 0.68)),
            mul(0.50, scratch_mask)
        )
    )
)

# Damage is gated by fabricated edges, welds, bolt contact or known
# mechanical wear paths. Flat protected panels retain their coating.
physical_access = maximum(
    edge_access,
    maximum(
        worked_path,
        maximum(
            mul(joint_edge, 0.89),
            mul(contact_path, 0.86)
        )
    )
)

eligible = remap(physical_access, 0.19, 0.43)

access = clamp(
    add(
        physical_access,
        add(
            mul(band_rim, mul(working_wear, 0.14)),
            mul(weld_zone, 0.055)
        )
    )
)

fracture = add(
    weighted(cloud, 0.63),
    add(
        weighted(medium, 1.11),
        add(weighted(chips, 0.85), weighted(grain, 0.39))
    )
)

damage = add(
    access,
    add(
        fracture,
        mul(mul(maximum(contact, working_wear), scratch_mask), 0.25)
    )
)

primer_mask = mul(
    eligible, remap(damage, 0.615, 0.736)
)
deep_mask = mul(
    eligible, remap(damage, 0.781, 0.901)
)
bright_edge = mul(
    eligible, remap(damage, 0.966, 1.125)
)

primer_colour = mix(
    remap(cloud, 0.26, 0.74),
    (0.112, 0.129, 0.123, 1.0),
    (0.276, 0.290, 0.261, 1.0),
    "Grey anticorrosion primer"
)

primer_colour = multiply_colour(
    primer_colour,
    scalar_colour(add(0.96, weighted(chips, 0.38)))
)

colour = mix(
    primer_mask, faded_colour, primer_colour,
    "Exposed grey primer"
)

rust_colour = mix(
    remap(
        add(rust_age, weighted(rust_grain, 0.43)),
        0.33, 0.69
    ),
    (0.043, 0.014, 0.006, 1.0),
    (0.329, 0.087, 0.019, 1.0),
    "Old scale and orange-brown oxide"
)

rust_colour = multiply_colour(
    rust_colour,
    scalar_colour(add(0.91, weighted(rust_grain, 0.61)))
)

burnished = clamp(
    add(
        mul(bright_edge, 0.50),
        add(
            mul(remap(contact, 0.25, 0.89), 0.66),
            mul(working_wear, 0.41)
        )
    )
)

exposed_steel = mix(
    remap(medium, 0.31, 0.72),
    (0.124, 0.140, 0.138, 1.0),
    (0.382, 0.402, 0.389, 1.0),
    "Steel at freshly worn edges"
)

rust_fraction = mul(
    inverse(burnished),
    remap(
        add(
            rust_age,
            add(
                weighted(rust_grain, 0.43),
                mul(joint_edge, 0.11)
            )
        ),
        0.24, 0.61
    )
)

steel_damage = mix(rust_fraction, exposed_steel, rust_colour)

colour = mix(
    deep_mask, colour, steel_damage,
    "Localised full-depth paint loss"
)

halo = mul(
    mul(primer_mask, inverse(deep_mask)),
    mul(0.40, remap(rust_age, 0.40, 0.68))
)

colour = mix(halo, colour, rust_colour)

# Old seating stains remain beneath the bearing and mounting hardware.
seat_stain = mul(
    joint_halo,
    add(
        0.19,
        mul(0.56, remap(add(rust_age, weighted(chips, 0.40)), 0.37, 0.68))
    )
)

colour = mix(
    seat_stain, colour,
    (0.067, 0.032, 0.014, 1.0),
    "Bolt-seat staining"
)

# Machined surfaces and fasteners.
machine_polish = remap(contact, 0.49, 0.96)

machined_colour = multiply_colour(
    base_coat,
    scalar_colour(
        add(
            0.96,
            add(
                weighted(cloud, 0.25),
                add(weighted(grain, 0.16), weighted(micro, 0.07))
            )
        )
    )
)

fastener_oxide = mul(
    inverse(machine_polish),
    mul(
        remap(
            add(
                rust_age,
                add(weighted(chips, 0.58), weighted(grain, 0.30))
            ),
            0.458, 0.707
        ),
        add(0.26, mul(0.66, runoff_access))
    )
)

machined_colour = mix(
    fastener_oxide, machined_colour, rust_colour,
    "Oxidised hardware"
)

colour = mix(
    bare_flag, colour, machined_colour,
    "Enamel and machined steel"
)

oxide_source = clamp(
    add(
        mul(run_strength, 0.32),
        add(
            mul(post_trail, 0.66),
            mul(cheek_trail, 0.82)
        )
    )
)

oxide_trail = mul(
    mul(oxide_source, remap(long_run, 0.525, 0.701)),
    mul(
        remap(add(rust_age, weighted(run_break, 0.50)), 0.32, 0.65),
        mul(0.61, inverse(machine_polish))
    )
)

colour = mix(
    oxide_trail, colour,
    (0.159, 0.056, 0.015, 1.0),
    "Iron carried down from joints"
)

# Salt bloom is stronger below joints and on exposed splash surfaces.
salt_crystal = mul(
    salt_streak,
    add(0.23, mul(0.77, remap(grain, 0.33, 0.68)))
)

salt_amount = mul(
    inverse(machine_polish),
    clamp(
        add(
            mul(0.41, salt_streak),
            mul(0.25, salt_crystal)
        )
    )
)

colour = mix(
    salt_amount, colour,
    (0.493, 0.529, 0.474, 1.0),
    "Dried seawater"
)

# Damp heel, irregular wetting boundary and grease around moving parts.
wet_height = add(
    pz,
    add(weighted(broad, 0.28), weighted(cloud, 0.115))
)

wet_base = inverse(remap(wet_height, 0.10, 0.66))

wet = clamp(
    add(
        mul(
            wet_base,
            add(0.59, mul(0.41, remap(medium, 0.29, 0.69)))
        ),
        mul(
            0.14,
            mul(effective_runoff, remap(thin_run, 0.48, 0.70))
        )
    )
)

oil = clamp(
    add(
        mul(
            oil_access,
            add(0.47, mul(0.53, remap(medium, 0.26, 0.67)))
        ),
        mul(
            bearing_halo,
            mul(0.43, remap(drag, 0.30, 0.72))
        )
    )
)

colour = multiply_colour(
    colour,
    scalar_colour(sub(1.0, mul(wet, 0.285))),
    "Wet steel and enamel"
)

colour = mix(
    mul(oil, 0.58), colour,
    (0.020, 0.024, 0.017, 1.0),
    "Bearing grease"
)


# --------------------------------------------------------------------
# Metallic response
# --------------------------------------------------------------------

paint_metal = mul(
    deep_mask,
    mul(inverse(rust_fraction), 0.91)
)

hardware_metal = mul(
    inverse(fastener_oxide),
    add(0.78, mul(0.21, machine_polish))
)

metallic = add(
    mul(paint_flag, paint_metal),
    mul(bare_flag, hardware_metal)
)

metallic = clamp(
    mul(
        metallic,
        mul(
            inverse(mul(salt_amount, 0.79)),
            inverse(mul(oil, 0.42))
        )
    )
)


# --------------------------------------------------------------------
# Roughness
# --------------------------------------------------------------------

paint_rough = add(
    0.505,
    add(
        weighted(broad, 0.19),
        add(weighted(cloud, 0.22), weighted(grain, 0.13))
    )
)

paint_rough = add(
    paint_rough,
    add(
        mul(primer_mask, 0.092),
        mul(mul(deep_mask, rust_fraction), 0.185)
    )
)

paint_rough = sub(
    paint_rough,
    add(
        mul(mul(deep_mask, burnished), 0.212),
        mul(hand_polish, 0.078)
    )
)

hardware_rough = add(
    0.384,
    add(weighted(grain, 0.13), weighted(medium, 0.15))
)

hardware_rough = add(
    hardware_rough, mul(fastener_oxide, 0.285)
)
hardware_rough = sub(
    hardware_rough, mul(machine_polish, 0.208)
)

roughness = add(
    mul(paint_flag, paint_rough),
    mul(bare_flag, hardware_rough)
)

roughness = add(roughness, mul(salt_amount, 0.174))
roughness = sub(roughness, mul(wet, 0.242))
roughness = sub(roughness, mul(oil, 0.154))
roughness = maximum(0.105, minimum(0.895, roughness))


# --------------------------------------------------------------------
# Fine normal relief
# --------------------------------------------------------------------

paint_loss = mul(
    paint_flag,
    add(
        mul(primer_mask, 0.285),
        add(mul(deep_mask, 0.49), mul(band_loss, 0.16))
    )
)

oxide_relief = add(
    mul(paint_flag, mul(deep_mask, rust_fraction)),
    mul(bare_flag, fastener_oxide)
)

surface_grain = add(
    weighted(grain, 0.153),
    add(weighted(micro, 0.070), weighted(chips, 0.050))
)

surface_grain = mul(
    surface_grain,
    inverse(mul(mul(bare_flag, machine_polish), 0.77))
)

height = add(0.57, surface_grain)
height = sub(height, paint_loss)
height = add(height, mul(salt_crystal, 0.115))

height = add(
    height,
    mul(oxide_relief, weighted(rust_grain, 0.53))
)

height = sub(
    height,
    mul(
        mul(
            scratch_mask,
            maximum(working_wear, maximum(contact, edge_access))
        ),
        0.125
    )
)

# Fine irregular deposited-metal texture over the low geometric beads.
weld_grain = noise(
    offset_vector(position, (0.19, -2.7, 4.2)),
    238.0, 2.7, 0.63, 0.26,
    "Fine deposited weld texture"
)

height = add(
    height,
    mul(weld_zone, weighted(weld_grain, 0.28))
)

bump = node("ShaderNodeBump", "Chipped coatings and pitted steel")
bump.inputs["Strength"].default_value = 0.58
bump.inputs["Distance"].default_value = 0.00065
put(bump.inputs["Height"], height)

bsdf = node("ShaderNodeBsdfPrincipled", "NetBoom marine surface")
put(bsdf.inputs["Base Color"], colour)
put(bsdf.inputs["Metallic"], metallic)
put(bsdf.inputs["Roughness"], roughness)
put(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Material Output")
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])


# --------------------------------------------------------------------
# Arrange the material graph and assign the single texture set
# --------------------------------------------------------------------

depths = {}


def node_depth(n):
    key = n.as_pointer()

    if key in depths:
        return depths[key]

    depths[key] = 0

    upstream = [
        node_depth(link.from_node)
        for socket in n.inputs
        for link in socket.links
    ]

    result = 1 + max(upstream) if upstream else 0
    depths[key] = result
    return result


columns = {}

for n in nodes:
    d = node_depth(n)
    columns.setdefault(d, []).append(n)

for depth, column in columns.items():
    y = 0.0

    for n in column:
        n.location = (depth * 230.0, y)
        n.width = 185.0

        if n.type == 'TEX_NOISE':
            y -= 370.0
        elif n.type == 'BSDF_PRINCIPLED':
            y -= 650.0
        elif n.type == 'MAP_RANGE':
            y -= 260.0
        else:
            y -= 205.0

mesh.materials.append(mat)

for poly in mesh.polygons:
    poly.material_index = 0

mesh.update()
