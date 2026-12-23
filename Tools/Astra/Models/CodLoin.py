import bpy
import bmesh
import mathutils
import math
import random

random.seed(417209)
rng = random.Random(417209)

sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
pi = math.pi
Vector = mathutils.Vector


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, centre, width):
    return exp(-((x - centre) / width) ** 2)


# All geometric calculations use millimetres until the final conversion.

outline = [
    (0.0,   -55.5,  53.7, 39.7),
    (16.0,  -58.4,  56.4, 41.5),
    (39.0,  -59.3,  57.8, 43.2),
    (63.0,  -59.9,  56.8, 43.8),
    (87.0,  -58.5,  59.6, 43.2),
    (111.0, -57.1,  60.0, 42.8),
    (135.0, -55.8,  58.7, 41.2),
    (157.0, -55.1,  57.6, 40.3),
    (182.0, -56.7,  57.1, 39.8),
    (207.0, -54.8,  55.2, 37.7),
    (229.0, -54.3,  52.0, 35.4),
    (251.0, -52.4,  50.2, 33.2),
    (272.0, -49.8,  48.4, 30.4),
    (294.0, -45.2,  46.5, 27.3),
    (315.0, -39.4,  46.4, 24.5),
    (334.0, -34.7,  45.1, 21.4),
    (351.0, -28.4,  43.0, 18.6),
    (364.0, -22.2,  40.1, 15.3),
    (375.0, -15.9,  36.4, 12.7),
    (382.0,  -9.6,  31.8, 10.1),
]


def outline_at(y, component):
    if y <= outline[0][0]:
        return outline[0][component]

    if y >= outline[-1][0]:
        return outline[-1][component]

    for i in range(len(outline) - 1):
        a = outline[i]
        b = outline[i + 1]

        if a[0] <= y <= b[0]:
            prev = outline[max(0, i - 1)]
            nxt = outline[min(len(outline) - 1, i + 2)]

            interval = b[0] - a[0]
            t = (y - a[0]) / interval

            d0 = (b[component] - prev[component]) / (b[0] - prev[0])
            d1 = (nxt[component] - a[component]) / (nxt[0] - a[0])

            t2 = t * t
            t3 = t2 * t

            return (
                (2.0 * t3 - 3.0 * t2 + 1.0) * a[component]
                + (t3 - 2.0 * t2 + t) * interval * d0
                + (-2.0 * t3 + 3.0 * t2) * b[component]
                + (t3 - t2) * interval * d1
            )

    return outline[-1][component]


# Lateral position, height, optical depth, membrane and upper flesh.

section = [
    (-1.000, 0.371, 0.25, 0.06, 0.13),
    (-0.985, 0.635, 0.48, 0.00, 0.43),
    (-0.917, 0.842, 0.73, 0.00, 0.78),
    (-0.800, 0.954, 0.90, 0.00, 0.96),
    (-0.640, 0.994, 0.98, 0.00, 1.00),
    (-0.474, 1.000, 1.00, 0.00, 1.00),
    (-0.313, 0.984, 0.98, 0.00, 1.00),
    (-0.174, 0.953, 0.95, 0.00, 1.00),
    (-0.073, 0.927, 0.92, 0.00, 1.00),
    ( 0.000, 0.907, 0.90, 0.00, 1.00),
    ( 0.080, 0.884, 0.88, 0.00, 1.00),
    ( 0.207, 0.835, 0.84, 0.00, 1.00),
    ( 0.349, 0.749, 0.74, 0.00, 1.00),
    ( 0.503, 0.620, 0.60, 0.00, 1.00),
    ( 0.646, 0.453, 0.43, 0.00, 0.98),
    ( 0.767, 0.314, 0.29, 0.00, 0.95),
    ( 0.879, 0.212, 0.18, 0.00, 0.83),
    ( 0.965, 0.145, 0.11, 0.02, 0.63),
    ( 1.000, 0.083, 0.05, 0.14, 0.27),
    ( 0.976, 0.028, 0.09, 0.66, 0.035),
    ( 0.821, 0.009, 0.24, 0.96, 0.00),
    ( 0.493, 0.003, 0.59, 1.00, 0.00),
    ( 0.080, 0.000, 0.87, 1.00, 0.00),
    (-0.454, 0.000, 0.99, 1.00, 0.00),
    (-0.795, 0.009, 0.87, 0.96, 0.00),
    (-0.952, 0.092, 0.52, 0.72, 0.00),
]

N = len(section)
section_normals = []

for j in range(N):
    a = section[(j - 1) % N]
    b = section[j]
    c = section[(j + 1) % N]

    ta = Vector((
        (b[0] - a[0]) * 58.0,
        (b[1] - a[1]) * 43.0,
    )).normalized()

    tb = Vector((
        (c[0] - b[0]) * 58.0,
        (c[1] - b[1]) * 43.0,
    )).normalized()

    tangent = (ta + tb).normalized()
    section_normals.append((-tangent.y, tangent.x))


# Unequal, tightly packed muscle blocks.

stations = [
    0.0, 16.5, 37.5, 55.4, 77.2, 93.6,
    112.8, 133.5, 148.4, 167.2, 188.6,
    205.3, 227.0, 244.3, 260.5, 281.6,
    300.2, 315.8, 335.5, 351.5, 368.1, 382.0,
]

last = len(stations) - 1

block_properties = []

for k in range(last + 2):
    block_properties.append((
        rng.uniform(0.14, 0.86),
        rng.uniform(0.24, 0.98),
        rng.uniform(0.19, 0.96),
        rng.uniform(-0.115, 0.115),
        rng.uniform(0.0, 2.0 * pi),
        rng.uniform(0.0, 2.0 * pi),
        rng.uniform(-0.15, 0.20),
        rng.uniform(0.72, 1.32),
    ))


def muscle_phase(t):
    for k in range(last):
        if t <= stations[k + 1]:
            return k + clamp(
                (t - stations[k]) / (stations[k + 1] - stations[k])
            )
    return float(last)


def block_value(p, component):
    p = clamp(p, 0.0, float(last))
    k = min(last, int(math.floor(p)))
    f = smooth(0.0, 1.0, p - k)

    return lerp(
        block_properties[k][component],
        block_properties[k + 1][component],
        f,
    )


def muscle_bend(t, u):
    fade = smooth(1.3, 43.0, t) * (1.0 - smooth(338.0, 380.0, t))

    drift = (
        -0.092
        + 0.151 * sin(0.0263 * t + 0.72)
        + 0.046 * sin(0.0512 * t - 0.37)
    )

    v = u - drift * (1.0 - u * u)

    amplitude = (
        7.36
        + 1.59 * sin(0.027 * t + 3.83 * u)
        + 1.04 * cos(0.044 * t - 2.61 * u + 0.35)
    )

    folds = -0.5 * amplitude * (1.0 - cos(2.0 * pi * v))

    sweep = (1.0 - u * u) * (
        2.64 * sin(0.028 * t + 2.72 * u + 0.35)
        + 1.56 * cos(0.021 * t - 3.15 * u - 0.68)
        + 0.84 * sin(0.052 * t + 5.41 * u)
    )

    asymmetry = (
        2.38 * u * sin(0.0217 * t + 0.52)
        + 1.16 * sin(0.034 * t + 1.74 * u)
    )

    local_curve = (
        2.22 * bell(t, 77.2, 15.3)
        * sin(5.47 * u + 1.53)
        - 1.81 * bell(t, 196.95, 17.5)
        * sin(6.11 * u - 0.74)
        + 1.72 * bell(t, 281.6, 15.8)
        * cos(5.95 * u + 0.79)
    )

    return fade * (folds + sweep + asymmetry + local_curve)


# Three short, shallow openings with different lengths and lip shapes.
# The surrounding flesh remains full and continuous.

gapes = [
    (77.2,   -0.468, 0.184, 0.76, 0.69,  0.31),
    (196.95,  0.425, 0.158, 0.57, 0.52, -0.42),
    (281.6,  -0.264, 0.201, 0.49, 0.43,  0.23),
]


def gape_shape(t, u):
    lift = 0.0
    recess = 0.0
    exposed = 0.0
    lip = 0.0

    for centre, lateral, width, rise, depth, skew in gapes:
        dx = (u - lateral) / width
        envelope = exp(-(dx * dx))
        envelope *= clamp(1.0 + skew * dx * 0.46, 0.42, 1.30)
        envelope *= smooth(-0.91, -0.72, u)
        envelope *= 1.0 - smooth(0.64, 0.83, u)

        variable_width = 1.0 + 0.18 * sin(8.5 * u + centre)
        d = (t - centre) / variable_width

        raised = (
            0.82 * bell(d, -1.04, 1.18)
            + 0.31 * bell(d, -2.02, 1.74)
        )

        hollow = (
            0.88 * bell(d, 0.14, 0.73)
            + 0.19 * bell(d, 0.64, 1.59)
        )

        lift += envelope * rise * raised
        recess += envelope * depth * hollow
        exposed += envelope * bell(d, 0.17, 0.79)
        lip += envelope * raised

    return lift - recess, clamp(exposed), clamp(lip)


tears = [
    (55.4,  2.20, 2.13, 0.59),
    (227.0, 2.56, 2.67, 0.88),
    (315.8, 1.76, 1.71, 0.51),
]


def torn_margin(t):
    retreat = 0.0
    curl = 0.0

    for centre, width, depth, amount in tears:
        d = t - centre
        local_width = width * (1.29 if d < 0.0 else 0.72)

        retreat += depth * bell(d, 0.0, local_width)
        curl += amount * (
            bell(d, -1.71, width * 1.11)
            - 0.46 * bell(d, 0.51, width * 0.83)
        )

    return retreat, curl


# Two coplanar loops at the front support the continuous knife bevel.

rings = [
    (0.00, 1.65, 1.00),
    (0.00, 1.17, 1.00),
    (0.16, 0.585, 0.78),
    (0.59, 0.157, 0.29),
    (1.17, 0.000, 0.00),
]

for k in range(last):
    midpoint = 0.5 * (stations[k] + stations[k + 1])
    rings.append((midpoint, 0.0, 0.0))

    if k + 1 < last:
        rings.append((stations[k + 1], 0.0, 0.0))

for centre, lateral, width, rise, depth, skew in gapes:
    for offset in (-3.19, -1.03, 0.94, 2.91):
        rings.append((centre + offset, 0.0, 0.0))

for centre, width, depth, amount in tears:
    rings.append((centre - 3.08, 0.0, 0.0))
    rings.append((centre + 2.72, 0.0, 0.0))

for t in (118.0, 128.0, 137.0, 145.0):
    rings.append((t, 0.0, 0.0))

rings.extend([
    (381.30, 0.000, 0.00),
    (381.78, 0.105, 0.25),
    (382.00, 0.290, 0.71),
    (382.00, 0.410, 0.71),
])

rings.sort(key=lambda item: item[0])


# A thin attached flap which folds down along the trimmed side.

flap_profile = {
    112.80: 0.000,
    118.00: 0.115,
    123.15: 0.315,
    128.00: 0.592,
    133.50: 0.876,
    137.00: 1.000,
    140.95: 0.756,
    145.00: 0.228,
    148.40: 0.000,
}

attr_names = (
    "MusclePhase",
    "FlankPhase",
    "MuscleMass",
    "Across",
    "LowerMembrane",
    "UpperFlesh",
    "CutSurface",
    "Gape",
    "RaisedLip",
    "BlockTone",
    "ThinMargin",
    "LooseFlesh",
    "WaterBead",
    "ShoulderFilm",
    "FlankFilm",
    "FilmWidth",
    "TornEdge",
)

points = []
values = []
triangles = []


def add_point(co, attrs):
    index = len(points)
    points.append(Vector(co))
    values.append(tuple(float(a) for a in attrs))
    return index


def add_triangle(a, b, c):
    triangles.append((a, b, c))


def add_quad(a, b, c, d):
    ac = (points[a] - points[c]).length_squared
    bd = (points[b] - points[d]).length_squared

    if ac <= bd:
        add_triangle(a, b, c)
        add_triangle(a, c, d)
    else:
        add_triangle(a, b, d)
        add_triangle(b, c, d)


def interpolate_values(a, b, f):
    return tuple(lerp(x, y, f) for x, y in zip(a, b))


ring_indices = []
flap_indices = []

for ri, (t, inset, cut_weight) in enumerate(rings):
    row = []

    phase = muscle_phase(t)
    k = min(last - 1, max(0, int(math.floor(phase))))
    local = phase - k

    block_tone = lerp(
        block_properties[k][0],
        block_properties[k + 1][0],
        smooth(0.72, 1.0, local),
    )

    for j, (u, h, fullness, under, upper) in enumerate(section):
        s = t + muscle_bend(t, u) * (0.32 + 0.68 * upper)

        left = outline_at(s, 1)
        right = outline_at(s, 2)
        height = outline_at(s, 3)
        centre = 0.5 * (left + right)
        radius = 0.5 * (right - left)

        tail_scale = (
            1.0
            - 0.012 * smooth(362.0, 375.0, t)
            - 0.061 * smooth(375.0, 382.0, t)
        )

        displacement = (
            -0.096
            + 0.076 * sin(s * 0.0157 + 0.49)
            + 0.029 * sin(s * 0.0415 - 0.92)
            + 0.105 * smooth(201.0, 368.0, s)
        )

        q = u + displacement * (1.0 - u * u)
        x = centre + radius * q * tail_scale

        taper = clamp(height / 32.0, 0.30, 1.0)
        fade = smooth(0.0, 9.0, s) * (1.0 - smooth(371.0, 382.0, s))

        thin_side = smooth(0.57, 1.0, u)
        thick_side = 1.0 - smooth(-1.0, -0.700, u)

        shoulder_trim = (
            0.47 * sin(0.125 * s + 1.34)
            + 0.26 * sin(0.279 * s - 0.78)
            + 1.04 * bell(s, 112.5, 6.7)
            + 1.17 * bell(s, 234.2, 8.1)
            - 0.78 * bell(s, 311.0, 9.3)
        )

        retreat, curl = torn_margin(t)

        soft_trim = (
            0.31 * sin(0.051 * s + 0.28)
            + 0.19 * cos(0.083 * s - 0.71)
            - 0.53 * bell(s, 172.0, 15.2)
            + 0.42 * bell(s, 273.0, 21.2)
        )

        tear_support = smooth(0.812, 0.995, u)

        x += fade * (
            thick_side * shoulder_trim * taper
            + thin_side * soft_trim
            - tear_support * retreat
        )

        shoulder = (
            0.021 * sin(0.040 * s + 2.30 * u)
            + 0.012 * sin(0.079 * s - 3.14 * u + 0.73)
        ) * bell(u, -0.500, 0.535)

        flank = (
            0.031 * sin(0.037 * s + 2.32)
            + 0.017 * cos(0.064 * s + 1.14)
        ) * bell(u, 0.585, 0.375)

        z = height * (h + upper * (shoulder + flank))
        z = z * tail_scale + height * 0.38 * (1.0 - tail_scale)

        relief, exposure, raised = gape_shape(t, u)

        broad_surface = (
            0.295 * sin(0.068 * s + 3.35 * u + 0.52 * sin(0.023 * s))
            + 0.164 * sin(0.108 * s - 5.59 * u + 1.51)
            + 0.119 * cos(0.162 * s + 7.23 * u)
            + 0.142 * sin(0.043 * s - 8.10 * u + 0.66)
        )

        block_fullness = (
            0.096
            * sin(pi * local) ** 2
            * (0.65 + 0.35 * sin(3.15 * u + phase * 0.83))
        )

        z += upper * taper * fade * (
            broad_surface + block_fullness + relief
        )

        z += thin_side * fade * (
            0.48
            + 0.20 * sin(0.056 * s + 0.38)
            + 0.14 * cos(0.087 * s + 0.72)
        ) * (0.44 + 0.56 * taper)

        z += tear_support * curl * fade * (0.36 + 0.64 * upper)

        z += under * abs(u) ** 3 * (
            0.12 + 0.12 * cos(0.059 * s + 0.4)
        )

        if j in (22, 23):
            z = 0.13 * smooth(339.0, 382.0, s)
        elif j in (21, 24):
            z = max(0.035, z)

        nx, nz = section_normals[j]

        x -= nx * inset
        z -= nz * inset

        front_falloff = 1.0 - smooth(0.0, 91.0, s)
        rear_falloff = smooth(303.0, 382.0, s)

        y = (
            s
            + front_falloff * (0.084 * x + 0.058 * z)
            - rear_falloff * (0.229 * (x - 8.0) - 0.034 * z)
        )

        mass = fullness * (height / 43.8) ** 0.73

        # Separate muscle groups end at independently varying positions.

        flank_offset = (
            0.5
            + block_value(phase + 0.5, 3)
            + 0.071 * sin(0.031 * t + 3.21 * u)
            + 0.036 * cos(0.048 * t - 4.55 * u)
        )

        flank_offset = lerp(
            flank_offset,
            0.5,
            bell(t, 196.95, 3.8) * bell(u, 0.425, 0.31),
        )

        flank_phase = phase + flank_offset

        left_reach = (
            0.092
            + 0.168 * sin(t * 0.038 + 1.11)
            + 0.081 * cos(t * 0.071 - 0.54)
            + block_value(phase, 6) * 0.49
        )

        right_reach = (
            -0.112
            + 0.143 * sin(t * 0.031 - 0.79)
            + 0.098 * cos(t * 0.052 + 0.55)
            - block_value(flank_phase, 6) * 0.52
        )

        left_fade = 1.0 - smooth(
            left_reach - 0.15, left_reach + 0.17, u
        )

        right_fade = smooth(
            right_reach - 0.13, right_reach + 0.19, u
        )

        left_angle = block_value(phase, 4)
        right_angle = block_value(flank_phase, 5)

        left_strength = block_value(phase, 1) * left_fade
        left_strength *= clamp(
            0.66
            + 0.32 * sin(5.18 * u + left_angle)
            + 0.17 * cos(9.13 * u - left_angle * 0.81),
            0.035, 1.0,
        )

        right_strength = block_value(flank_phase, 2) * right_fade
        right_strength *= clamp(
            0.61
            + 0.36 * cos(4.67 * u + right_angle)
            + 0.19 * sin(8.55 * u - right_angle * 0.71),
            0.025, 1.0,
        )

        edge_attenuation = 1.0 - 0.67 * smooth(0.69, 1.0, u)

        left_strength *= edge_attenuation
        right_strength *= edge_attenuation

        attrs = (
            phase,
            flank_phase,
            clamp(mass),
            radius * u * tail_scale,
            under,
            upper,
            cut_weight,
            exposure * upper,
            raised * upper,
            block_tone,
            clamp(thin_side + 0.23 * thick_side),
            0.0,
            0.0,
            left_strength,
            right_strength,
            block_value(phase, 7),
            clamp(tear_support * retreat / 2.5),
        )

        row.append(add_point((x, y, max(0.0, z)), attrs))

    ring_indices.append(row)

    flap_key = round(t, 2)
    flap = []

    if flap_key in flap_profile:
        f = flap_profile[flap_key]

        ia = row[17]
        ib = row[18]

        a = points[ia]
        b = points[ib]

        midpoint = a.lerp(b, 0.48)
        tangent = Vector((b.x - a.x, 0.0, b.z - a.z)).normalized()
        outward = Vector((-tangent.z, 0.0, tangent.x))

        attrs = list(interpolate_values(values[ia], values[ib], 0.48))

        if f == 0.0:
            flap.append(add_point(midpoint, attrs))
        else:
            # A rounded free edge and a thin returning underside.

            fold = [
                (-0.96, 0.335, 0.19),
                ( 0.46, 1.095, 0.48),
                ( 2.59, 1.990, 0.82),
                ( 4.21, 2.130, 1.00),
                ( 4.91, 1.755, 1.00),
                ( 4.05, 1.195, 0.93),
                ( 0.71, 0.105, 0.54),
            ]

            for along, out, coverage in fold:
                point = (
                    midpoint
                    + tangent * (along * f)
                    + outward * (out * f)
                )

                point.y += (
                    0.34 * f * coverage
                    * sin(0.24 * t + 0.35)
                )

                point.z += (
                    0.13 * coverage * f
                    * sin(0.41 * t - 0.55)
                )

                attr = list(attrs)
                attr[2] *= 1.0 - 0.55 * f * coverage
                attr[4] *= 0.31
                attr[5] = 0.71
                attr[10] = 1.0
                attr[11] = coverage * f
                attr[13] *= 0.08
                attr[14] *= 0.08

                flap.append(add_point(point, attr))

    flap_indices.append(flap)


# Continuous manifold stitching along the complete perimeter.

for r in range(len(rings) - 1):
    row_a = ring_indices[r]
    row_b = ring_indices[r + 1]

    for j in range(N):
        jj = (j + 1) % N

        if j == 17:
            continue

        add_quad(row_a[j], row_a[jj], row_b[jj], row_b[j])

    edge_a = [row_a[17]] + flap_indices[r] + [row_a[18]]
    edge_b = [row_b[17]] + flap_indices[r + 1] + [row_b[18]]

    if len(edge_a) == len(edge_b):
        for j in range(len(edge_a) - 1):
            add_quad(
                edge_a[j], edge_a[j + 1],
                edge_b[j + 1], edge_b[j]
            )

    elif len(edge_a) == 2:
        add_triangle(edge_a[0], edge_a[1], edge_b[1])
        add_triangle(edge_a[1], edge_b[-1], edge_b[1])
        add_triangle(edge_a[0], edge_b[1], edge_b[0])

    elif len(edge_b) == 2:
        add_triangle(edge_a[0], edge_a[1], edge_b[0])
        add_triangle(edge_a[1], edge_a[-1], edge_b[1])
        add_triangle(edge_a[1], edge_b[1], edge_b[0])

    elif len(edge_a) == 3:
        add_quad(edge_a[0], edge_a[1], edge_b[1], edge_b[0])

        for j in range(1, len(edge_b) - 2):
            add_triangle(edge_a[1], edge_b[j + 1], edge_b[j])

        add_quad(edge_a[1], edge_a[-1], edge_b[-1], edge_b[-2])

    elif len(edge_b) == 3:
        add_quad(edge_a[0], edge_a[1], edge_b[1], edge_b[0])

        for j in range(1, len(edge_a) - 2):
            add_triangle(edge_a[j], edge_a[j + 1], edge_b[1])

        add_quad(edge_a[-2], edge_a[-1], edge_b[-1], edge_b[1])

    else:
        raise RuntimeError("Unexpected flap transition")


body_triangle_count = len(triangles)


# Sample the upper triangles so the water beads intersect the flesh.

def sample_surface(x, y):
    best = None
    best_z = -1.0e10

    for ia, ib, ic in triangles[:body_triangle_count]:
        a = points[ia]
        b = points[ib]
        c = points[ic]

        if x < min(a.x, b.x, c.x) - 0.00001:
            continue
        if x > max(a.x, b.x, c.x) + 0.00001:
            continue
        if y < min(a.y, b.y, c.y) - 0.00001:
            continue
        if y > max(a.y, b.y, c.y) + 0.00001:
            continue

        denom = (
            (b.y - c.y) * (a.x - c.x)
            + (c.x - b.x) * (a.y - c.y)
        )

        if abs(denom) < 1.0e-10:
            continue

        wa = (
            (b.y - c.y) * (x - c.x)
            + (c.x - b.x) * (y - c.y)
        ) / denom

        wb = (
            (c.y - a.y) * (x - c.x)
            + (a.x - c.x) * (y - c.y)
        ) / denom

        wc = 1.0 - wa - wb

        if min(wa, wb, wc) < -0.00001:
            continue

        z = wa * a.z + wb * b.z + wc * c.z

        if z > best_z:
            attrs = tuple(
                wa * values[ia][j]
                + wb * values[ib][j]
                + wc * values[ic][j]
                for j in range(len(attr_names))
            )

            best_z = z
            best = (z, attrs)

    if best is None:
        raise RuntimeError("Upper flesh surface could not be located")

    return best


def water_drop(x, y, rx, ry, height, angle):
    count = 8
    ca = cos(angle)
    sa = sin(angle)

    def droplet_point(dx, dy, dz):
        px = x + dx * ca - dy * sa
        py = y + dx * sa + dy * ca

        surface_z, attrs = sample_surface(px, py)
        attr = list(attrs)
        attr[12] = 1.0

        return add_point((px, py, surface_z + dz), attr)

    bottom = droplet_point(0.0, 0.0, -0.17)
    loops = []

    for radius, level in (
        (0.83, -0.095),
        (1.00,  0.146),
        (0.68,  0.741),
    ):
        loop = []

        for j in range(count):
            theta = 2.0 * pi * j / count

            asymmetry = (
                1.0
                + 0.053 * sin(3.0 * theta + angle)
                + 0.028 * cos(2.0 * theta - 0.71)
            )

            dx = rx * radius * asymmetry * cos(theta)
            dy = ry * radius * asymmetry * sin(theta)

            dx += 0.072 * rx * max(0.0, level)
            dy -= 0.041 * ry * max(0.0, level)

            loop.append(droplet_point(dx, dy, height * level))

        loops.append(loop)

    top = droplet_point(0.078 * rx, -0.046 * ry, height)

    for j in range(count):
        jj = (j + 1) % count

        add_triangle(bottom, loops[0][jj], loops[0][j])

        for k in range(len(loops) - 1):
            add_quad(
                loops[k][j],
                loops[k][jj],
                loops[k + 1][jj],
                loops[k + 1][j],
            )

        add_triangle(loops[-1][j], loops[-1][jj], top)




# Build the single game mesh and retain its anatomical attributes.

mesh = bpy.data.meshes.new("CodLoin")
bm = bmesh.new()

layers = {
    name: bm.verts.layers.float.new(name)
    for name in attr_names
}

verts = []

for co, attr in zip(points, values):
    v = bm.verts.new(co)

    for name, value in zip(attr_names, attr):
        v[layers[name]] = value

    verts.append(v)

for indices in triangles:
    face = bm.faces.new(tuple(verts[i] for i in indices))
    face.smooth = True

front_cap = bm.faces.new(tuple(
    verts[i] for i in reversed(ring_indices[0])
))

rear_cap = bm.faces.new(tuple(
    verts[i] for i in ring_indices[-1]
))

front_cap.smooth = True
rear_cap.smooth = True

bmesh.ops.triangulate(
    bm,
    faces=[front_cap, rear_cap],
    quad_method='BEAUTY',
    ngon_method='EAR_CLIP',
)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Shade the knife cuts flat: blended normals shadow themselves in a dark line.
for face in bm.faces:
    face.smooth = abs(face.normal.y) < 0.9

assert all(e.is_manifold for e in bm.edges)
assert all(len(f.verts) == 3 for f in bm.faces)
assert all(f.calc_area() > 1.0e-10 for f in bm.faces)
assert len(bm.faces) <= 4000


# Exact overall dimensions, including the attached flap and water beads.

xmin = min(v.co.x for v in bm.verts)
xmax = max(v.co.x for v in bm.verts)
ymin = min(v.co.y for v in bm.verts)
ymax = max(v.co.y for v in bm.verts)
zmin = min(v.co.z for v in bm.verts)
zmax = max(v.co.z for v in bm.verts)

sx = 0.120 / (xmax - xmin)
sy = 0.385 / (ymax - ymin)
sz = 0.044 / (zmax - zmin)

cx = 0.5 * (xmin + xmax)
cy = 0.5 * (ymin + ymax)

for v in bm.verts:
    x, y, z = v.co
    v.co = (
        (x - cx) * sx,
        (y - cy) * sy,
        (z - zmin) * sz,
    )

bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("CodLoin", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)


# ---------------------------------------------------------------------
# Wet raw Atlantic cod
# ---------------------------------------------------------------------

mat = bpy.data.materials.new("CodLoin_WetIvory")
mat.use_nodes = True
mat.diffuse_color = (0.704, 0.590, 0.466, 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

columns = {}


def node(kind, label, column):
    n = nodes.new(kind)
    n.name = label
    n.label = label

    row = columns.get(column, 0)
    columns[column] = row + 1

    n.location = (column * 248.0, -row * 254.0)
    n.width = 196.0

    return n


def attach(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def calculate(op, a, b, label, col):
    n = node("ShaderNodeMath", label, col)
    n.operation = op

    attach(n.inputs[0], a)

    if b is not None:
        attach(n.inputs[1], b)

    return n.outputs[0]


def add(a, b, label="Add", col=3):
    return calculate('ADD', a, b, label, col)


def sub(a, b, label="Difference", col=3):
    return calculate('SUBTRACT', a, b, label, col)


def mul(a, b, label="Multiply", col=3):
    return calculate('MULTIPLY', a, b, label, col)


def absolute(a, label="Absolute", col=3):
    return calculate('ABSOLUTE', a, None, label, col)


def sine(a, label="Sine", col=3):
    return calculate('SINE', a, None, label, col)


def maximum(a, b, label="Maximum", col=3):
    return calculate('MAXIMUM', a, b, label, col)


def minimum(a, b, label="Minimum", col=3):
    return calculate('MINIMUM', a, b, label, col)


def remap(value, low, high, start, end, label, col=4):
    n = node("ShaderNodeMapRange", label, col)
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True

    attach(n.inputs[0], value)
    attach(n.inputs[1], low)
    attach(n.inputs[2], high)
    attach(n.inputs[3], start)
    attach(n.inputs[4], end)

    return n.outputs[0]


def mix(factor, a, b, label, col):
    n = node("ShaderNodeMix", label, col)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True

    attach(n.inputs[0], factor)
    attach(n.inputs[6], a)
    attach(n.inputs[7], b)

    return n.outputs[2]


def combine(x, y, z, label, col):
    n = node("ShaderNodeCombineXYZ", label, col)

    attach(n.inputs[0], x)
    attach(n.inputs[1], y)
    attach(n.inputs[2], z)

    return n.outputs[0]


def vector_scale(vector, scale, label, col):
    n = node("ShaderNodeVectorMath", label, col)
    n.operation = 'SCALE'

    attach(n.inputs[0], vector)
    attach(n.inputs[3], scale)

    return n.outputs[0]


def noise(vector, scale, detail, roughness, distortion, label, col):
    n = node("ShaderNodeTexNoise", label, col)
    n.noise_dimensions = '3D'

    attach(n.inputs["Vector"], vector)
    attach(n.inputs["Scale"], scale)
    attach(n.inputs["Detail"], detail)
    attach(n.inputs["Roughness"], roughness)
    attach(n.inputs["Distortion"], distortion)

    return n.outputs["Fac"]


def attribute(name):
    n = node("ShaderNodeAttribute", name, -4)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name

    return n.outputs["Fac"]


def bump(height, strength, distance, label, col, normal=None):
    n = node("ShaderNodeBump", label, col)
    n.invert = False

    attach(n.inputs["Height"], height)
    attach(n.inputs["Strength"], strength)
    attach(n.inputs["Distance"], distance)

    if normal is not None:
        attach(n.inputs["Normal"], normal)

    return n.outputs["Normal"]


def centred_phase(value, label, col):
    shifted = add(value, 0.5, label + " offset", col)

    fraction = calculate(
        'FRACT', shifted, None, label + " interval", col + 1
    )

    return sub(fraction, 0.5, label + " distance", col + 2)


phase = attribute("MusclePhase")
flank_phase = attribute("FlankPhase")
mass = attribute("MuscleMass")
across = attribute("Across")
under = attribute("LowerMembrane")
upper = attribute("UpperFlesh")
cut = attribute("CutSurface")
gape = attribute("Gape")
raised = attribute("RaisedLip")
tone = attribute("BlockTone")
margin = attribute("ThinMargin")
loose = attribute("LooseFlesh")
bead = attribute("WaterBead")
shoulder_film = attribute("ShoulderFilm")
flank_film = attribute("FlankFilm")
film_width = attribute("FilmWidth")
torn_edge = attribute("TornEdge")

tex = node("ShaderNodeTexCoord", "Local coordinates", -4)

mm = vector_scale(
    tex.outputs["Object"], 1000.0,
    "Physical millimetres", -3
)

xyz = node("ShaderNodeSeparateXYZ", "Physical axes", -2)
attach(xyz.inputs[0], mm)

px = xyz.outputs["X"]
py = xyz.outputs["Y"]
pz = xyz.outputs["Z"]

geom = node("ShaderNodeNewGeometry", "Surface orientation", -4)
normal_xyz = node("ShaderNodeSeparateXYZ", "Surface direction", -3)
attach(normal_xyz.inputs[0], geom.outputs["Normal"])
nz = normal_xyz.outputs["Z"]


# Broad internal colour changes and independent surface moisture.

cloud = noise(
    mm, 0.0215, 2.65, 0.49, 0.27,
    "Deep milky clouds", -1
)

tissue = noise(
    mm, 0.044, 2.55, 0.49, 0.27,
    "Soft internal changes", -1
)

fine_tissue = noise(
    mm, 0.119, 2.35, 0.49, 0.23,
    "Fine tissue irregularity", -1
)

film = noise(
    mm, 0.043, 3.1, 0.57, 0.51,
    "Uneven drying and moisture", -1
)

wet_detail = noise(
    mm, 0.138, 2.8, 0.53, 0.36,
    "Small variations in the water film", -1
)

micro = noise(
    mm, 0.65, 2.15, 0.46, 0.17,
    "Microscopic wet surface", -1
)

cloud_delta = sub(cloud, 0.5, "Deep cloud variation", 0)
tissue_delta = sub(tissue, 0.5, "Local tissue variation", 0)
fine_delta = sub(fine_tissue, 0.5, "Fine tissue variation", 0)

density = add(
    mass,
    mul(cloud_delta, 0.52, "Milky optical variation", 1),
    "Apparent flesh depth", 2
)

density = add(
    density,
    mul(tissue_delta, 0.225, "Local optical variation", 1),
    "Soft internal density", 3
)

density = add(
    density,
    mul(
        sub(tone, 0.5, "Muscle tone deviation", 1),
        0.091, "Individual muscle opacity", 2
    ),
    "Variation between blocks", 4
)

opaque = remap(
    density, 0.045, 1.035, 0.0, 1.0,
    "Milky interior", 5
)

base = mix(
    opaque,
    (0.506, 0.318, 0.242, 1.0),
    (0.737, 0.642, 0.517, 1.0),
    "Warm translucent edge to ivory centre", 6
)

milk = remap(
    cloud, 0.247, 0.747, 0.008, 0.345,
    "Soft internal milkiness", 5
)

base = mix(
    milk,
    base,
    (0.843, 0.766, 0.643, 1.0),
    "Pearly depth beneath the wet surface", 7
)

clear_edge = mul(
    margin,
    remap(
        tissue, 0.24, 0.77, 0.075, 0.36,
        "Uneven thin edge translucency", 4
    ),
    "Clear trimmed margin", 5
)

base = mix(
    clear_edge,
    base,
    (0.631, 0.412, 0.312, 1.0),
    "Pink beige translucent margin", 8
)

base = mix(
    mul(loose, 0.43, "Loose flap translucency", 5),
    base,
    (0.682, 0.463, 0.349, 1.0),
    "Thin folded flesh", 9
)

base = mix(
    mul(torn_edge, 0.185, "Fresh edge exposure", 5),
    base,
    (0.792, 0.653, 0.523, 1.0),
    "Pale irregular fibres at small tears", 10
)


# Independently fading films between broad curved muscle blocks.

sweep_coord = combine(
    mul(px, 0.61, "Joint sweep width", 1),
    mul(py, 0.81, "Joint sweep length", 1),
    mul(pz, 0.43, "Joint sweep depth", 1),
    "Connective tissue coordinates", 2
)

joint_noise = noise(
    sweep_coord, 0.074, 2.75, 0.51, 0.32,
    "Wandering connective film", 3
)

joint_delta = sub(
    joint_noise, 0.5,
    "Connective film displacement", 4
)

warp = add(
    mul(joint_delta, 0.194, "Slow joint distortion", 5),
    mul(fine_delta, 0.044, "Fine joint distortion", 5),
    "Organic muscle boundaries", 6
)

warp = mul(
    warp,
    sub(
        1.0,
        mul(gape, 0.94, "Retain physical opening", 4),
        "Opening alignment", 5
    ),
    "Joint alignment with flesh", 7
)

left_phase = add(
    phase, warp,
    "Rounded shoulder muscle phase", 8
)

right_phase = add(
    flank_phase,
    mul(warp, -0.81, "Independent flank distortion", 8),
    "Thin flank muscle phase", 9
)

left_signed = centred_phase(left_phase, "Shoulder joint", 9)
right_signed = centred_phase(right_phase, "Flank joint", 10)

left_distance = absolute(
    left_signed, "Shoulder film distance", 12
)

right_distance = absolute(
    right_signed, "Flank film distance", 13
)

width_variation = mul(
    film_width,
    remap(
        tissue, 0.25, 0.75, 0.79, 1.25,
        "Local connective film width", 8
    ),
    "Unequal connective film widths", 9
)

left_distance = mul(
    left_distance, width_variation,
    "Uneven shoulder film", 13
)

right_distance = mul(
    right_distance,
    remap(
        joint_noise, 0.23, 0.77, 1.30, 0.73,
        "Flank film width", 9
    ),
    "Uneven flank film", 14
)

left_visibility = remap(
    joint_noise, 0.333, 0.633, 0.015, 1.0,
    "Disappearing shoulder films", 8
)

right_visibility = remap(
    fine_tissue, 0.317, 0.688, 0.025, 0.98,
    "Disappearing flank films", 8
)

left_visibility = mul(
    left_visibility, shoulder_film,
    "Interrupted shoulder joints", 10
)

right_visibility = mul(
    right_visibility, flank_film,
    "Interrupted flank joints", 10
)

surface_support = mul(
    upper,
    sub(1.0, cut, "Exclude the knife face", 6),
    "Upper muscle surface", 7
)

surface_support = mul(
    surface_support,
    sub(
        1.0,
        mul(loose, 0.89, "Loose flap attenuation", 6),
        "Intact muscle coverage", 7
    ),
    "Exposed upper muscle", 8
)


def film_profile(distance, visibility, label, col):
    fine = remap(
        distance, 0.001, 0.027, 1.0, 0.0,
        label + " fine white membrane", col
    )

    feather = remap(
        distance, 0.009, 0.088, 1.0, 0.0,
        label + " diffuse membrane", col
    )

    fine = mul(
        fine, 0.61,
        label + " membrane core", col + 1
    )

    feather = mul(
        feather, 0.39,
        label + " membrane softness", col + 1
    )

    combined = add(
        fine, feather,
        label + " feathered film", col + 2
    )

    return mul(
        combined, visibility,
        label + " broken film", col + 3
    )


left_membrane = film_profile(
    left_distance, left_visibility, "Shoulder", 14
)

right_membrane = film_profile(
    right_distance, right_visibility, "Flank", 15
)

joint_film = maximum(
    left_membrane, right_membrane,
    "Independent white membranes", 19
)

joint_film = mul(
    joint_film, surface_support,
    "Hair-thin connective films", 20
)

base = mix(
    mul(joint_film, 0.59, "Natural white film opacity", 21),
    base,
    (0.887, 0.819, 0.695, 1.0),
    "Pearly connective membranes", 22
)


# Soft tonal modelling of the muscle interiors.

left_lobe = remap(
    absolute(
        sub(left_signed, 0.183, "Shoulder lobe offset", 12),
        "Shoulder lobe distance", 13
    ),
    0.008, 0.315, 1.0, 0.0,
    "Full shoulder muscle block", 14
)

right_lobe = remap(
    absolute(
        sub(right_signed, 0.149, "Flank lobe offset", 13),
        "Flank lobe distance", 14
    ),
    0.013, 0.291, 1.0, 0.0,
    "Full flank muscle block", 15
)

lobe = maximum(
    mul(left_lobe, shoulder_film, "Shoulder fullness", 16),
    mul(right_lobe, flank_film, "Flank fullness", 16),
    "Soft overlapping blocks", 17
)

lobe = mul(
    lobe, surface_support,
    "Local muscle fullness", 18
)

base = mix(
    mul(lobe, 0.215, "Soft opaque muscle interiors", 19),
    base,
    (0.839, 0.752, 0.612, 1.0),
    "Full milky muscle blocks", 23
)

left_depth = remap(
    absolute(
        add(left_signed, 0.078, "Shoulder depth offset", 13),
        "Shoulder boundary depth", 14
    ),
    0.01, 0.183, 1.0, 0.0,
    "Shoulder tissue translucency", 15
)

right_depth = remap(
    absolute(
        add(right_signed, 0.061, "Flank depth offset", 14),
        "Flank boundary depth", 15
    ),
    0.012, 0.154, 1.0, 0.0,
    "Flank tissue translucency", 16
)

block_depth = maximum(
    mul(left_depth, left_visibility, "Shoulder tissue depth", 17),
    mul(right_depth, right_visibility, "Flank tissue depth", 17),
    "Translucent block margins", 18
)

block_depth = mul(
    block_depth, surface_support,
    "Exposed block margins", 19
)

base = mix(
    mul(block_depth, 0.134, "Subtle depth between blocks", 20),
    base,
    (0.478, 0.326, 0.242, 1.0),
    "Warm translucency within muscle layers", 24
)

base = mix(
    mul(gape, 0.275, "Moist opening depth", 16),
    base,
    (0.486, 0.326, 0.245, 1.0),
    "Soft recesses beneath the three lifted flakes", 25
)

base = mix(
    mul(raised, 0.285, "Lifted tissue exposure", 16),
    base,
    (0.858, 0.774, 0.636, 1.0),
    "Pale moist raised lips", 26
)


# The blush has a broad, wandering footprint and separated patches.

blush_wander = add(
    8.6,
    mul(
        sine(
            add(
                mul(py, 0.032, "Blush progression", 2),
                1.05, "Blush phase", 3
            ),
            "Blush wandering", 4
        ),
        5.9, "Blush displacement", 5
    ),
    "Off-centre connective tissue", 6
)

blush_wander = add(
    blush_wander,
    mul(cloud_delta, 14.1, "Deep blush displacement", 5),
    "Broad blush position", 7
)

blush_wander = add(
    blush_wander,
    mul(tissue_delta, 6.41, "Local blush displacement", 5),
    "Soft anatomical wandering", 8
)

blush_distance = absolute(
    add(across, blush_wander, "Blush coordinate", 9),
    "Distance from diffuse blush", 10
)

blush_width = remap(
    tissue, 0.22, 0.78, 0.82, 1.37,
    "Irregular blush width", 7
)

blush_distance = mul(
    blush_distance, blush_width,
    "Variable pink beige tissue width", 11
)

blush = remap(
    blush_distance, 0.41, 8.35, 1.0, 0.0,
    "Soft pink beige cloud", 12
)

blush_coords = combine(
    mul(px, 0.31, "Blush lateral softness", 2),
    py,
    mul(pz, 0.24, "Blush depth softness", 2),
    "Longitudinal blush coordinates", 3
)

blush_noise = noise(
    blush_coords, 0.038, 2.22, 0.48, 0.38,
    "Separated areas of faint blush", 4
)

blush_broken = remap(
    blush_noise, 0.395, 0.585, 0.0, 1.0,
    "Disappearing pink beige tissue", 5
)

thick_blush = remap(
    absolute(
        add(py, 142.0, "Thick end blush position", 3),
        "Thick end blush distance", 4
    ),
    4.0, 35.0, 0.68, 0.0,
    "Diffuse thick-end blush", 5
)

blush_broken = maximum(
    blush_broken, thick_blush,
    "Natural areas of retained blush", 6
)

blush_falloff = remap(
    py, -149.0, 114.0, 1.0, 0.055,
    "Blush concentrated near the thick end", 5
)

blush = mul(
    blush, blush_broken,
    "Broken natural blush", 13
)

blush = mul(
    blush, blush_falloff,
    "Blush taper", 14
)

blush = mul(
    blush,
    add(
        0.13,
        mul(upper, 0.87, "Surface blush coverage", 6),
        "Blush within flesh", 7
    ),
    "Diffuse connective tissue tint", 15
)

base = mix(
    mul(blush, 0.325, "Faint pink beige intensity", 16),
    base,
    (0.749, 0.402, 0.304, 1.0),
    "Interrupted warm blush", 27
)


# Long, fine muscle fibres with unequal visibility and slight curvature.

fibre_warp_coords = combine(
    mul(px, 0.82, "Fibre curvature width", 2),
    mul(py, 0.28, "Fibre curvature length", 2),
    mul(pz, 0.71, "Fibre curvature depth", 2),
    "Long muscle grain direction", 3
)

fibre_warp = noise(
    fibre_warp_coords, 0.082, 2.62, 0.50, 0.31,
    "Wandering muscle fibres", 4
)

fibre_x = add(
    px,
    mul(
        sub(fibre_warp, 0.5, "Fibre wandering amount", 5),
        3.83, "Fibre curvature", 6
    ),
    "Curving longitudinal grain", 7
)

fibre_x = add(
    fibre_x,
    mul(cloud_delta, 3.57, "Broad longitudinal drift", 5),
    "Long muscle fibre position", 8
)

fibre_coords = combine(
    fibre_x,
    add(
        mul(py, 0.107, "Lengthwise fibre stretch", 4),
        mul(pz, 0.174, "Fibre inclination", 4),
        "Fibre progression", 5
    ),
    mul(pz, 0.81, "Fibre cross section", 4),
    "Fine longitudinal muscle coordinates", 9
)

fibres = noise(
    fibre_coords, 0.895, 2.32, 0.48, 0.24,
    "Fine lengthwise muscle fibres", 10
)

bundle_coords = combine(
    mul(fibre_x, 0.63, "Bundle width", 9),
    mul(py, 0.157, "Bundle length", 5),
    mul(pz, 0.59, "Bundle depth", 5),
    "Soft longitudinal bundle coordinates", 10
)

bundles = noise(
    bundle_coords, 0.365, 2.75, 0.51, 0.30,
    "Faint bundles inside muscle blocks", 11
)

fibre_visibility = remap(
    bundles, 0.242, 0.755, 0.095, 0.98,
    "Uneven fibre visibility", 12
)

fibre_visibility = mul(
    fibre_visibility,
    sub(
        1.0,
        mul(cut, 0.96, "Cut grain attenuation", 6),
        "Longitudinal grain coverage", 7
    ),
    "Visible grain along the loin", 13
)

fine_grain = remap(
    fibres, 0.285, 0.714, 0.0, 0.205,
    "Fine pearly grain", 12
)

fine_grain = mul(
    fine_grain, fibre_visibility,
    "Intermittent longitudinal fibres", 14
)

base = mix(
    fine_grain,
    base,
    (0.893, 0.816, 0.684, 1.0),
    "Fine ivory muscle fibres", 28
)

base = mix(
    remap(
        bundles, 0.225, 0.761, 0.112, 0.0,
        "Soft internal bundle contrast", 13
    ),
    base,
    (0.477, 0.332, 0.244, 1.0),
    "Translucent spaces between muscle fibres", 29
)


# Eccentric nested layers on the freshly cut face.

cut_x = add(px, 21.5, "Cross-cut muscle centre", 2)

cut_x = add(
    cut_x,
    mul(cloud_delta, 5.46, "Cut centre irregularity", 3),
    "Shifted cross-cut centre", 4
)

cut_dx = mul(
    cut_x, 0.525,
    "Cross-cut arch width", 5
)

cut_rise = maximum(
    add(px, 12.0, "Thin side cut curvature", 2),
    0.0, "Outer cut curve", 3
)

cut_rise = mul(
    mul(cut_rise, cut_rise, "Curved cross-cut profile", 4),
    0.00215, "Asymmetrical cut rise", 5
)

cut_z = add(
    add(pz, 6.8, "Cut arch origin", 3),
    cut_rise, "Nested arch elevation", 6
)

cut_z = add(
    cut_z,
    mul(tissue_delta, 3.46, "Organic cross-cut curvature", 4),
    "Uneven cut muscle height", 7
)

cut_radius = calculate(
    'SQRT',
    add(
        mul(cut_dx, cut_dx, "Arch width squared", 6),
        mul(cut_z, cut_z, "Arch height squared", 8),
        "Curved muscle radius", 9
    ),
    None, "Nested muscle arches", 10
)

cut_phase = add(
    mul(cut_radius, 0.109, "Cross-cut muscle spacing", 11),
    mul(cloud_delta, 0.194, "Unequal arch spacing", 6),
    "Cross-cut muscle coordinate", 12
)

cut_phase = add(
    cut_phase,
    mul(fine_delta, 0.072, "Fine arch distortion", 5),
    "Irregular exposed muscle layers", 13
)

cut_signed = centred_phase(
    cut_phase, "Exposed muscle arch", 14
)

cut_band = remap(
    absolute(cut_signed, "Cross-cut film distance", 17),
    0.004, 0.146, 1.0, 0.0,
    "Faint curved layers on the cut", 18
)

cut_coords = combine(
    add(
        px,
        mul(tissue_delta, 2.85, "Cut fibre drift", 4),
        "Cut fibre position", 5
    ),
    mul(py, 0.19, "Cut fibre depth", 4),
    add(
        mul(pz, 1.23, "Exposed fibre height", 4),
        mul(cloud_delta, 3.65, "Cut grain curvature", 4),
        "Cut fibre elevation", 5
    ),
    "Freshly cut fibre coordinates", 6
)

cut_grain = noise(
    cut_coords, 0.486, 2.35, 0.48, 0.24,
    "Freshly severed muscle ends", 7
)

cut_cloud = noise(
    cut_coords, 0.054, 2.7, 0.50, 0.31,
    "Soft cut-face opacity", 7
)

cut_colour = mix(
    remap(
        cut_cloud, 0.20, 0.78, 0.17, 0.91,
        "Cross-cut optical density", 8
    ),
    (0.527, 0.369, 0.277, 1.0),
    (0.797, 0.694, 0.561, 1.0),
    "Warm sliced muscle", 9
)

cut_colour = mix(
    remap(
        cut_grain, 0.24, 0.75, 0.015, 0.154,
        "Severed fibre visibility", 8
    ),
    cut_colour,
    (0.878, 0.808, 0.686, 1.0),
    "Small pale fibre ends", 10
)

cut_colour = mix(
    mul(
        cut_band,
        remap(
            cut_cloud, 0.28, 0.72, 0.085, 0.351,
            "Intermittent cut membranes", 11
        ),
        "Soft nested cut bands", 19
    ),
    cut_colour,
    (0.869, 0.802, 0.687, 1.0),
    "Curved exposed flake ends", 20
)

base = mix(
    mul(cut, 0.86, "Knife-cut tissue coverage", 21),
    base,
    cut_colour,
    "Continuous freshly cut end", 30
)


# Retained silvery connective membrane underneath.

downward = remap(
    nz, -0.955, -0.12, 1.0, 0.0,
    "Downward surface", 2
)

under_support = mul(
    under, downward,
    "Membrane support", 3
)

membrane_coords = combine(
    mul(px, 0.94, "Membrane width", 2),
    mul(py, 0.31, "Membrane length", 2),
    pz,
    "Underside connective tissue coordinates", 3
)

membrane_noise = noise(
    membrane_coords, 0.067, 3.3, 0.58, 0.46,
    "Irregular retained membrane", 4
)

membrane = remap(
    membrane_noise, 0.465, 0.707, 0.0, 1.0,
    "Sparse membrane remnants", 5
)

membrane = mul(
    membrane, under_support,
    "Membrane beneath the loin", 6
)

membrane = mul(
    membrane,
    remap(
        across, -42.0, 28.0, 1.0, 0.19,
        "Membrane concentrated under shoulder", 5
    ),
    "Partial membrane coverage", 7
)

silver_coords = combine(
    add(
        px,
        mul(cloud_delta, 5.25, "Membrane fibre curvature", 3),
        "Membrane fibre position", 4
    ),
    mul(py, 0.21, "Membrane fibre length", 3),
    mul(pz, 1.13, "Membrane fibre depth", 3),
    "Silvery membrane grain coordinates", 5
)

silver_noise = noise(
    silver_coords, 0.615, 2.55, 0.51, 0.24,
    "Fine adherent membrane fibres", 6
)

silver = mix(
    remap(
        silver_noise, 0.23, 0.77, 0.07, 0.94,
        "Membrane reflectance variation", 7
    ),
    (0.392, 0.335, 0.273, 1.0),
    (0.752, 0.710, 0.620, 1.0),
    "Warm silvery connective tissue", 8
)

base = mix(
    mul(membrane, 0.71, "Silver membrane visibility", 9),
    base,
    silver,
    "Small underside membrane remnants", 31
)

metallic = mul(
    membrane,
    remap(
        silver_noise, 0.23, 0.77, 0.018, 0.126,
        "Subtle membrane reflectance", 8
    ),
    "Silvery underside response", 10
)


# Water beads reproduce the local tissue colour with a smoother surface.

base = mix(
    mul(bead, 0.058, "Water bead optical depth", 10),
    base,
    (0.855, 0.777, 0.665, 1.0),
    "Flesh visible through surface moisture", 32
)


# Moisture breaks the long reflections into irregular glossy patches.

dry_coords = combine(
    add(
        px,
        mul(tissue_delta, 7.4, "Drying boundary distortion", 3),
        "Drying patch width", 4
    ),
    add(
        mul(py, 0.83, "Drying patch length", 3),
        mul(cloud_delta, 9.2, "Drying patch curvature", 3),
        "Drying patch position", 4
    ),
    mul(pz, 0.91, "Drying patch depth", 3),
    "Surface moisture coordinates", 5
)

dry_noise = noise(
    dry_coords, 0.071, 2.65, 0.52, 0.37,
    "Partly evaporated water", 6
)

dryness = add(
    mul(film, 0.58, "Broad moisture distribution", 6),
    mul(dry_noise, 0.42, "Local drying distribution", 7),
    "Combined surface wetness", 8
)

dryness = remap(
    dryness, 0.358, 0.637, 0.0, 1.0,
    "Broad wet and dull patches", 9
)

roughness = add(
    0.113,
    mul(dryness, 0.221, "Dry patch roughness", 10),
    "Uneven moisture roughness", 11
)

roughness = add(
    roughness,
    mul(
        sub(wet_detail, 0.5, "Water film variation", 4),
        0.187, "Fine moisture variation", 5
    ),
    "Unequal film thickness", 12
)

roughness = add(
    roughness,
    mul(
        sub(micro, 0.5, "Microscopic film variation", 4),
        0.043, "Minute gloss variation", 5
    ),
    "Small wet reflections", 13
)

roughness = add(
    roughness,
    mul(
        sub(bundles, 0.5, "Fibre gloss variation", 12),
        0.083, "Muscle-dependent moisture", 13
    ),
    "Moisture on exposed fibres", 14
)

roughness = sub(
    roughness,
    mul(joint_film, 0.018, "Moist connective films", 21),
    "Gloss along muscle membranes", 22
)

roughness = sub(
    roughness,
    mul(gape, 0.023, "Retained moisture in openings", 15),
    "Wet flake recesses", 23
)

roughness = sub(
    roughness,
    mul(raised, 0.038, "Freshly raised muscle moisture", 15),
    "Gloss on raised edges", 24
)

roughness = sub(
    roughness,
    mul(cut, 0.032, "Fresh knife-cut moisture", 15),
    "Wet knife face", 25
)

roughness = sub(
    roughness,
    mul(membrane, 0.039, "Gloss of underside tissue", 15),
    "Wet membrane", 26
)

roughness = sub(
    roughness,
    mul(loose, 0.031, "Loose flap moisture", 15),
    "Gloss of thin folded flesh", 27
)

roughness = maximum(
    roughness, 0.087,
    "Sharpest water film highlights", 28
)

roughness = minimum(
    roughness, 0.379,
    "Partially dried muscle", 29
)

roughness = add(
    mul(
        roughness,
        sub(1.0, bead, "Ordinary surface coverage", 16),
        "Flesh surface roughness", 30
    ),
    mul(bead, 0.052, "Smooth moisture beads", 16),
    "Final wet roughness", 31
)


# Low, physical-scale normal relief.

flesh_strength = sub(
    1.0,
    mul(bead, 0.992, "Smooth bead surface", 9),
    "Flesh normal coverage", 10
)

broad_height = add(
    mul(cloud, 0.37, "Broad flesh contours", 6),
    mul(tissue, 0.63, "Soft muscle contours", 6),
    "Organic slab surface", 7
)

normal = bump(
    broad_height,
    mul(flesh_strength, 0.48, "Broad relief strength", 11),
    0.00061,
    "Soft continuous flesh surface", 12
)

muscle_height = add(
    mul(lobe, 0.67, "Broad block convexity", 19),
    mul(joint_film, 0.095, "Connective film relief", 21),
    "Low muscle block relief", 22
)

muscle_height = sub(
    muscle_height,
    mul(block_depth, 0.215, "Feathered block recesses", 20),
    "Gentle overlapping muscle contours", 23
)

normal = bump(
    muscle_height,
    mul(flesh_strength, 0.42, "Muscle relief strength", 12),
    0.000195,
    "Softly overlapping muscle blocks", 24,
    normal
)

grain_height = add(
    mul(bundles, 0.57, "Muscle bundle relief", 12),
    mul(fibres, 0.43, "Fine longitudinal relief", 12),
    "Fine lengthwise tissue structure", 13
)

grain_height = mul(
    grain_height,
    sub(
        1.0,
        mul(cut, 0.91, "Longitudinal relief at cut", 12),
        "Fibre relief coverage", 13
    ),
    "Exposed longitudinal grain", 14
)

cut_height = add(
    mul(cut_grain, 0.72, "Cut fibre relief", 12),
    mul(cut_band, 0.28, "Curved cut layer relief", 19),
    "Soft end grain", 20
)

grain_height = add(
    grain_height,
    mul(cut_height, cut, "End grain coverage", 21),
    "Flesh and knife face texture", 22
)

normal = bump(
    grain_height,
    mul(flesh_strength, 0.365, "Fibre relief strength", 13),
    0.000117,
    "Very fine muscle fibre relief", 25,
    normal
)

film_height = add(
    mul(wet_detail, 0.71, "Uneven moisture film", 9),
    mul(dry_noise, 0.29, "Wet patch contours", 9),
    "Water film structure", 10
)

normal = bump(
    film_height,
    mul(flesh_strength, 0.47, "Water film relief strength", 13),
    0.000219,
    "Irregular wet reflections", 26,
    normal
)

normal = bump(
    micro,
    mul(flesh_strength, 0.245, "Minute film relief strength", 13),
    0.000046,
    "Fine wet surface contours", 27,
    normal
)

normal = bump(
    mul(silver_noise, membrane, "Underside membrane relief", 12),
    0.28,
    0.000079,
    "Delicate retained membrane", 28,
    normal
)


# Single bake-compatible Principled surface.

bsdf = node("ShaderNodeBsdfPrincipled", "Wet raw Atlantic cod", 34)
bsdf.width = 272.0

attach(bsdf.inputs["Base Color"], base)
attach(bsdf.inputs["Metallic"], metallic)
attach(bsdf.inputs["Roughness"], roughness)
attach(bsdf.inputs["Normal"], normal)

output = node("ShaderNodeOutputMaterial", "CodLoin surface", 36)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

mesh.update()

assert len(mesh.polygons) <= 4000
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
