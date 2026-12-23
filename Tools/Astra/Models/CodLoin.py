import bpy
import bmesh
import mathutils
import math
import random

random.seed(417209)
rng = random.Random(417209)

Vector = mathutils.Vector
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
pi = math.pi


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, centre, width):
    return exp(-((x - centre) / width) ** 2)


# All construction coordinates are millimetres until final scaling.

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


def outline_at(s, component):
    if s <= 0.0:
        return outline[0][component]

    if s >= 382.0:
        return outline[-1][component]

    for i in range(len(outline) - 1):
        a = outline[i]
        b = outline[i + 1]

        if a[0] <= s <= b[0]:
            prev = outline[max(0, i - 1)]
            nxt = outline[min(len(outline) - 1, i + 2)]

            span = b[0] - a[0]
            f = (s - a[0]) / span
            f2 = f * f
            f3 = f2 * f

            da = (
                (b[component] - prev[component])
                / (b[0] - prev[0])
            )

            db = (
                (nxt[component] - a[component])
                / (nxt[0] - a[0])
            )

            return (
                (2.0 * f3 - 3.0 * f2 + 1.0) * a[component]
                + (f3 - 2.0 * f2 + f) * span * da
                + (-2.0 * f3 + 3.0 * f2) * b[component]
                + (f3 - f2) * span * db
            )

    return outline[-1][component]


# Cross section from the rounded shoulder to the thin trimmed margin.
# Lateral position, height, optical thickness and upper flesh coverage.

section = [
    (-1.000, 0.371, 0.25, 0.13),
    (-0.985, 0.635, 0.48, 0.43),
    (-0.917, 0.842, 0.73, 0.78),
    (-0.800, 0.954, 0.90, 0.96),
    (-0.640, 0.994, 0.98, 1.00),
    (-0.474, 1.000, 1.00, 1.00),
    (-0.313, 0.984, 0.98, 1.00),
    (-0.160, 0.950, 0.95, 1.00),
    ( 0.000, 0.907, 0.90, 1.00),
    ( 0.157, 0.856, 0.85, 1.00),
    ( 0.300, 0.782, 0.78, 1.00),
    ( 0.440, 0.678, 0.67, 1.00),
    ( 0.560, 0.556, 0.54, 1.00),
    ( 0.700, 0.386, 0.37, 0.97),
    ( 0.820, 0.260, 0.23, 0.89),
    ( 0.941, 0.164, 0.12, 0.66),
    ( 1.000, 0.083, 0.05, 0.22),
]

lower_section = [
    (-0.940, 0.076, 0.53, 0.74),
    (-0.795, 0.009, 0.87, 0.96),
    (-0.454, 0.000, 0.99, 1.00),
    ( 0.080, 0.000, 0.87, 1.00),
    ( 0.493, 0.003, 0.59, 1.00),
    ( 0.821, 0.009, 0.24, 0.96),
    ( 0.976, 0.028, 0.09, 0.66),
]

N = len(section)

stations = [
    0.0,
    13.6, 22.9, 34.2, 48.8, 62.5,
    71.2, 84.4, 94.3, 109.0, 121.8,
    135.8, 145.0, 157.1, 170.9, 180.5,
    194.8, 208.5, 217.4, 231.8, 243.4,
    256.9, 265.7, 279.4, 293.1, 302.4,
    316.8, 327.0, 338.9, 352.7, 361.7,
    373.0, 382.0,
]

last = len(stations) - 1

properties = []

for k in range(last + 1):
    properties.append({
        "height": rng.uniform(0.77, 1.32),
        "tone": rng.uniform(0.11, 0.94),
        "wet": rng.uniform(0.12, 0.97),
        "strength": rng.uniform(0.68, 1.00),
        "width": rng.uniform(0.77, 1.25),
        "phase": rng.uniform(0.0, 2.0 * pi),
        "shift": rng.uniform(-0.85, 0.85),
        "slope": rng.uniform(-1.15, 1.15),
        "left": rng.uniform(-1.25, 1.25),
        "right": rng.uniform(-1.25, 1.25),
        "crown": rng.uniform(-0.85, 0.85),
        "roll": rng.uniform(0.84, 1.19),
    })


# Anatomical guides for the two unequal bends of the nested myomeres.
# The crest and both troughs migrate independently along the loin.
# Each guide stores station, three lateral control positions and
# five longitudinal offsets from the shoulder to the trimmed margin.

guides = [
    ( 0, -0.57, -0.09, 0.51,  2.0, -3.6,  4.5, -3.0,  2.0),
    ( 3, -0.60, -0.13, 0.45,  3.0, -6.8,  4.4, -2.4,  5.1),
    ( 6, -0.45,  0.06, 0.62,  1.8, -3.8,  7.1, -4.6,  1.2),
    ( 9, -0.38,  0.18, 0.59,  5.1, -4.7,  4.0, -6.6, -0.4),
    (12, -0.51, -0.04, 0.39,  4.3, -6.4,  2.8, -3.4,  5.4),
    (15, -0.67, -0.18, 0.51,  0.3, -3.9,  6.7, -2.7,  4.2),
    (18, -0.55,  0.01, 0.65,  5.6, -2.9,  4.4, -6.1,  0.6),
    (21, -0.36,  0.16, 0.57,  2.9, -6.1,  6.0, -2.1,  3.0),
    (24, -0.49, -0.03, 0.34, -0.5, -4.3,  3.1, -5.2,  6.1),
    (27, -0.64, -0.19, 0.48,  3.8, -3.2,  6.2, -4.7,  1.2),
    (30, -0.44,  0.11, 0.61,  4.4, -5.9,  3.4, -2.8,  3.0),
    (32, -0.48,  0.02, 0.50,  1.4, -2.4,  2.5, -2.1,  1.2),
]


def guide_at(k):
    for i in range(len(guides) - 1):
        a = guides[i]
        b = guides[i + 1]

        if a[0] <= k <= b[0]:
            f = smooth(a[0], b[0], k)

            return tuple(
                lerp(a[j], b[j], f)
                for j in range(1, len(a))
            )

    return guides[-1][1:]


def muscle_bend(k, u):
    t = stations[k]
    p = properties[k]

    fade = (
        smooth(0.0, 29.0, t)
        * (1.0 - smooth(346.0, 382.0, t))
    )

    l, m, r, a0, a1, a2, a3, a4 = guide_at(k)

    l += 0.025 * p["left"]
    m += 0.037 * p["crown"]
    r += 0.028 * p["right"]

    knots = [-1.0, l, m, r, 1.0]

    heights = [
        a0 + 0.44 * p["left"],
        a1 + p["left"],
        a2 + p["crown"],
        a3 + p["right"],
        a4 + 0.51 * p["right"],
    ]

    curve = 0.0

    for j in range(4):
        if knots[j] <= u <= knots[j + 1]:
            f = (u - knots[j]) / (knots[j + 1] - knots[j])

            f = (
                0.47 * (0.5 - 0.5 * cos(pi * f))
                + 0.53 * f * f * (3.0 - 2.0 * f)
            )

            curve = lerp(heights[j], heights[j + 1], f)
            break

    curve += (
        p["shift"] * (0.72 + 0.28 * cos(3.8 * u))
        + p["slope"] * u
        + 0.44 * sin(6.1 * u + p["phase"])
        + 0.31 * cos(9.4 * u + t * 0.037)
    )

    curve += (
        1.07 * sin(t * 0.039 + u * 2.35)
        + 0.73 * cos(t * 0.021 - u * 4.1)
    )

    return fade * curve


# Project adjacent stations onto the 8-15 mm interval while preserving
# the individual curved profiles and the fixed knife-cut endpoints.

station_grid = [[0.0] * N for _ in range(last + 1)]

for j, (u, h, fullness, upper) in enumerate(section):
    column = [
        stations[k] + muscle_bend(k, u)
        for k in range(last + 1)
    ]

    column[0] = 0.0
    column[-1] = 382.0

    for iteration in range(64):
        order = (
            range(last)
            if iteration % 2 == 0
            else range(last - 1, -1, -1)
        )

        for k in order:
            distance = column[k + 1] - column[k]
            correction = distance - clamp(distance, 8.12, 14.92)

            if abs(correction) < 0.000001:
                continue

            if k == 0:
                column[k + 1] -= correction
            elif k == last - 1:
                column[k] += correction
            else:
                column[k] += correction * 0.5
                column[k + 1] -= correction * 0.5

    for k in range(last + 1):
        station_grid[k][j] = column[k]


# Six distinct local separations, concentrated towards the thin flank
# and the tapering end. Heights and longitudinal undercuts are in mm.

openings = {
    5:  (-0.410, 0.249, 2.61, 0.52,  0.24),
    10: ( 0.392, 0.240, 2.77, 0.63, -0.31),
    17: ( 0.506, 0.272, 2.91, 0.69,  0.18),
    22: ( 0.102, 0.303, 2.64, 0.51, -0.21),
    26: ( 0.454, 0.326, 2.86, 0.64,  0.29),
    29: (-0.125, 0.353, 2.54, 0.48, -0.23),
}

forks = {
    3:  (-0.39, 0.43,  1.0),
    7:  ( 0.32, 0.41, -1.0),
    11: (-0.17, 0.48, -1.0),
    15: ( 0.45, 0.39,  1.0),
    19: (-0.46, 0.39,  1.0),
    24: ( 0.10, 0.47, -1.0),
    28: (-0.18, 0.42,  1.0),
    30: ( 0.35, 0.43, -1.0),
}

fading_sections = {
    2:  (-0.28, 0.178),
    4:  ( 0.52, 0.159),
    6:  ( 0.37, 0.187),
    9:  (-0.52, 0.158),
    12: ( 0.04, 0.198),
    14: (-0.25, 0.151),
    16: ( 0.54, 0.163),
    18: ( 0.22, 0.141),
    20: (-0.15, 0.182),
    23: (-0.39, 0.191),
    25: ( 0.45, 0.168),
    27: ( 0.21, 0.173),
    31: (-0.09, 0.184),
}

tears = [
    (55.4,  2.20, 2.13, 0.59),
    (227.0, 2.56, 2.67, 0.88),
    (315.8, 1.76, 1.71, 0.51),
]


def torn_margin(s):
    retreat = 0.0
    curl = 0.0

    for centre, width, depth, amount in tears:
        d = s - centre
        local_width = width * (1.29 if d < 0.0 else 0.72)

        retreat += depth * bell(d, 0.0, local_width)

        curl += amount * (
            bell(d, -1.71, width * 1.11)
            - 0.46 * bell(d, 0.51, width * 0.83)
        )

    return retreat, curl


def opening_shape(k, u):
    if k not in openings:
        return 0.0, 0.0, 0.0

    centre, width, height, tuck, skew = openings[k]

    d = (u - centre) / width
    d *= 1.0 + skew * clamp(d, -1.0, 1.0) * 0.37

    envelope = 1.0 - smooth(0.12, 1.22, abs(d))
    envelope *= smooth(-0.93, -0.73, u)
    envelope *= 1.0 - smooth(0.76, 0.93, u)

    return envelope, height, tuck


def fork_shape(k, u):
    if k not in forks:
        return 0.0, 0.0

    centre, width, direction = forks[k]

    f = 0.5 + 0.5 * (u - centre) / width

    if direction < 0.0:
        f = 1.0 - f

    f = clamp(f)

    offset = (
        0.023
        + 0.316 * smooth(0.02, 0.94, f)
        + 0.017 * sin(pi * f)
    )

    strength = (
        smooth(0.0, 0.17, f)
        * (1.0 - smooth(0.67, 1.0, f))
    )

    return strength, offset


def film_continuity(k, u):
    p = properties[k]

    strength = p["strength"] * (
        0.90
        + 0.123 * sin(4.53 * u + p["phase"])
        + 0.071 * cos(8.73 * u - p["phase"] * 0.71)
    )

    if k in fading_sections:
        centre, width = fading_sections[k]

        strength *= 1.0 - 0.86 * bell(u, centre, width)

    return clamp(strength, 0.09, 1.0)


def approximate_phase(s):
    if s <= 0.0:
        return 0.39

    for k in range(last):
        if s <= stations[k + 1]:
            return k + clamp(
                (s - stations[k])
                / (stations[k + 1] - stations[k])
            )

    return last - 0.38


# The scalar fields follow the actual surface topology.

attr_names = (
    "MusclePhase",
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
    "FilmContinuity",
    "FilmWidth",
    "JointWetness",
    "ForkStrength",
    "ForkOffset",
    "TornEdge",
    "CutPhase",
    "CutGap",
    "CutCoverage",
)

attr_index = {name: i for i, name in enumerate(attr_names)}

points = []
values = []
triangles = []
flat_flags = []
sharp_pairs = set()
root_vertices = set()


def add_point(co, attrs):
    index = len(points)
    points.append(Vector(co))
    values.append(tuple(float(a) for a in attrs))
    return index


def add_triangle(a, b, c, flat=False):
    if a == b or b == c or a == c:
        return

    triangles.append((a, b, c))
    flat_flags.append(bool(flat))


def add_quad(a, b, c, d, flat=False):
    ac = (points[a] - points[c]).length_squared
    bd = (points[b] - points[d]).length_squared

    if ac <= bd:
        add_triangle(a, b, c, flat)
        add_triangle(a, c, d, flat)
    else:
        add_triangle(a, b, d, flat)
        add_triangle(b, c, d, flat)


def mark_sharp(a, b):
    sharp_pairs.add(tuple(sorted((a, b))))


def interpolate_values(a, b, f):
    return tuple(lerp(x, y, f) for x, y in zip(a, b))


def transformed_coordinate(x, s, z):
    front_falloff = 1.0 - smooth(0.0, 91.0, s)
    rear_falloff = smooth(303.0, 382.0, s)

    y = (
        s
        + front_falloff * (0.084 * x + 0.058 * z)
        - rear_falloff * (0.229 * (x - 8.0) - 0.034 * z)
    )

    return x, y, max(0.0, z)


def body_metrics(s, u):
    left = outline_at(s, 1)
    right = outline_at(s, 2)
    height = outline_at(s, 3)

    centre = 0.5 * (left + right)
    radius = 0.5 * (right - left)

    tail_scale = (
        1.0
        - 0.012 * smooth(362.0, 375.0, s)
        - 0.061 * smooth(375.0, 382.0, s)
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

    fade = (
        smooth(0.0, 9.0, s)
        * (1.0 - smooth(371.0, 382.0, s))
    )

    thin_side = smooth(0.57, 1.0, u)
    thick_side = 1.0 - smooth(-1.0, -0.700, u)

    shoulder_trim = (
        0.47 * sin(0.125 * s + 1.34)
        + 0.26 * sin(0.279 * s - 0.78)
        + 1.04 * bell(s, 112.5, 6.7)
        + 1.17 * bell(s, 234.2, 8.1)
        - 0.78 * bell(s, 311.0, 9.3)
    )

    soft_trim = (
        0.31 * sin(0.051 * s + 0.28)
        + 0.19 * cos(0.083 * s - 0.71)
        - 0.53 * bell(s, 172.0, 15.2)
        + 0.42 * bell(s, 273.0, 21.2)
    )

    retreat, curl = torn_margin(s)
    tear_support = smooth(0.812, 0.995, u)

    x += fade * (
        thick_side * shoulder_trim * taper
        + thin_side * soft_trim
        - tear_support * retreat
        - 1.26 * thin_side * bell(s, 135.0, 13.0)
    )

    return (
        x, height, radius, tail_scale,
        taper, fade, thin_side, thick_side,
        tear_support, retreat, curl,
    )


perimeter_profile = [
    (p[0], p[1]) for p in section
] + [
    (p[0], p[1]) for p in reversed(lower_section)
]

profile_normals = []

for j in range(len(perimeter_profile)):
    a = perimeter_profile[(j - 1) % len(perimeter_profile)]
    b = perimeter_profile[j]
    c = perimeter_profile[(j + 1) % len(perimeter_profile)]

    ta = Vector((
        (b[0] - a[0]) * 58.0,
        (b[1] - a[1]) * 43.0,
    )).normalized()

    tb = Vector((
        (c[0] - b[0]) * 58.0,
        (c[1] - b[1]) * 43.0,
    )).normalized()

    tangent = (ta + tb).normalized()
    profile_normals.append((-tangent.y, tangent.x))


def upper_point(
    j,
    s,
    phase,
    k,
    inset=0.0,
    cut=0.0,
    relief=0.0,
    gape=0.0,
    raised=0.0,
    continuity=None,
    branch=0.0,
    branch_offset=0.0,
    tone=None,
):
    u, h, fullness, upper = section[j]

    (
        x, height, radius, tail_scale,
        taper, fade, thin_side, thick_side,
        tear_support, retreat, curl,
    ) = body_metrics(s, u)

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

    broad_surface = (
        0.289 * sin(0.068 * s + 3.35 * u + 0.52 * sin(0.023 * s))
        + 0.187 * sin(0.108 * s - 5.59 * u + 1.51)
        + 0.126 * cos(0.162 * s + 7.23 * u)
        + 0.157 * sin(0.043 * s - 8.10 * u + 0.66)
    )

    z += upper * taper * fade * broad_surface
    z += relief

    z += thin_side * fade * (
        0.48
        + 0.20 * sin(0.056 * s + 0.38)
        + 0.14 * cos(0.087 * s + 0.72)
    ) * (0.44 + 0.56 * taper)

    z += tear_support * curl * fade * (0.36 + 0.64 * upper)

    nx, nz = profile_normals[j]

    x -= nx * inset
    z -= nz * inset

    mass = fullness * (height / 43.8) ** 0.76

    p = properties[min(last, max(0, k))]

    if continuity is None:
        continuity = film_continuity(k, u)

    if tone is None:
        tone = p["tone"]

    width = p["width"] * (
        1.0 + 0.165 * sin(5.4 * u + p["phase"])
    )

    wet = clamp(
        p["wet"]
        + 0.19 * sin(5.71 * u + p["phase"])
    )

    attrs = (
        phase,
        clamp(mass),
        radius * u * tail_scale,
        0.04 * thick_side * (1.0 - upper),
        upper,
        cut,
        gape,
        raised,
        tone,
        clamp(thin_side + 0.21 * thick_side),
        0.0,
        continuity,
        width,
        wet,
        branch,
        branch_offset,
        clamp(tear_support * retreat / 2.5),
        0.47,
        0.0,
        cut if s < 3.0 else 0.0,
    )

    return add_point(transformed_coordinate(x, s, z), attrs)


def lower_point(j, s, inset=0.0, cut=0.0):
    u, h, fullness, under = lower_section[j]

    (
        x, height, radius, tail_scale,
        taper, fade, thin_side, thick_side,
        tear_support, retreat, curl,
    ) = body_metrics(s, u)

    z = height * h * tail_scale

    z += under * abs(u) ** 3 * (
        0.12 + 0.12 * cos(0.059 * s + 0.4)
    )

    if j in (2, 3):
        z = 0.13 * smooth(339.0, 382.0, s)
    elif j in (1, 4, 5):
        z = max(0.035, z)

    if j == 6:
        z += 0.17 * fade
        z += curl * fade * 0.19

    profile_index = N + len(lower_section) - 1 - j
    nx, nz = profile_normals[profile_index]

    x -= nx * inset
    z -= nz * inset

    if s < 1.16:
        front = 1.0 - smooth(0.0, 1.15, s)

        if j in (0, 6):
            z = lerp(z, 1.79, front)
        else:
            z = lerp(z, 0.78 + 0.18 * abs(u), front)

    phase = approximate_phase(s)
    k = min(last, max(0, int(phase)))

    attrs = (
        phase,
        clamp(fullness * (height / 43.8) ** 0.76),
        radius * u * tail_scale,
        under,
        0.0,
        cut,
        0.0,
        0.0,
        properties[k]["tone"],
        clamp(thin_side + 0.21 * thick_side),
        0.0,
        0.0,
        1.0,
        properties[k]["wet"],
        0.0,
        0.0,
        clamp(tear_support * retreat / 2.5),
        0.47,
        0.0,
        0.0,
    )

    return add_point(transformed_coordinate(x, s, z), attrs)


def joint_point(k, j, profile):
    u, h, fullness, upper = section[j]
    p = properties[k]

    s0 = station_grid[k][j]

    env, lift_height, tuck = opening_shape(k, u)
    visible = film_continuity(k, u)

    edge_support = (
        smooth(-1.0, -0.802, u)
        * (1.0 - smooth(0.805, 1.0, u))
    )

    support = 0.045 + 0.955 * edge_support

    height_variation = (
        0.92
        + 0.17 * sin(4.47 * u + p["phase"])
        + 0.10 * cos(7.63 * u - p["phase"] * 0.59)
        + 0.067 * sin(3.11 * u + 0.67 * k)
    )

    ordinary_height = clamp(
        p["height"] * height_variation,
        0.63,
        1.47,
    )

    # By hand: soft, unequal steps. Some flakes barely show, a few stand up.
    ordinary_height *= support * (0.10 + 0.50 * p["strength"] * p["wet"] + 0.16 * sin(2.3 * u + 1.9 * k))

    if k in fading_sections:
        centre, width = fading_sections[k]

        ordinary_height *= (
            1.0 - 0.57 * bell(u, centre, width)
        )

    total_height = lerp(ordinary_height, lift_height, env)

    roll_width = p["roll"] * (
        1.0
        + 0.16 * cos(4.65 * u + p["phase"])
        + 0.07 * sin(7.80 * u - 0.47 * k)
    )

    if k in openings:
        profiles = [
            (-1.55, -0.136, 0.72, 0.00, 0.52),
            (-0.29, -0.041, 1.00, 0.00, 1.00),
            ( 0.30,  0.008, 0.63, 0.41, 0.41),
            ( 0.92,  0.077, 0.00, 1.00, 0.00),
        ]
    else:
        profiles = [
            (-1.26, -0.111, 0.945, 0.00, 0.83),
            (-0.17, -0.025, 0.835, 0.15, 0.75),
            ( 0.83,  0.065, 0.000, 0.84, 0.00),
        ]

    offset, phase_offset, elevation, hollow, lip = profiles[profile]

    if k in openings:
        if profile == 0:
            offset -= 0.48 * env
        elif profile == 1:
            offset += 0.24 * env
        elif profile == 2:
            offset += 0.43 * env
        else:
            offset -= (0.92 + tuck) * env

    offset *= roll_width
    s = s0 + offset

    relief = (
        total_height * (elevation - 0.26)
        - 0.075 * hollow * visible * support
    )

    if k in openings:
        relief -= 0.15 * env * hollow

    relief += (
        0.078
        * sin(5.35 * u + p["phase"])
        * support
        * (1.0 - env)
    )

    branch, branch_offset = fork_shape(k, u)

    if profile == len(profiles) - 1:
        tone = properties[k]["tone"]
    else:
        tone = properties[k - 1]["tone"]

    tone = clamp(
        tone + 0.089 * sin(4.1 * u + p["phase"])
    )

    index = upper_point(
        j,
        s,
        k + phase_offset,
        k,
        relief=relief,
        gape=env * hollow,
        raised=env * lip,
        continuity=visible,
        branch=branch,
        branch_offset=branch_offset,
        tone=tone,
    )

    if profile == len(profiles) - 1 and 2 <= j <= 14:
        if env < 0.14:
            root_vertices.add(index)

    return index


def stitch(a, b, pa, pb, flat=False):
    i = 0
    j = 0

    while i < len(a) - 1 or j < len(b) - 1:
        if i == len(a) - 1:
            add_triangle(a[i], b[j + 1], b[j], flat)
            j += 1
            continue

        if j == len(b) - 1:
            add_triangle(a[i], a[i + 1], b[j], flat)
            i += 1
            continue

        next_a = pa[i + 1]
        next_b = pb[j + 1]

        if abs(next_a - next_b) < 1.0e-7:
            add_quad(
                a[i], a[i + 1],
                b[j + 1], b[j],
                flat,
            )
            i += 1
            j += 1
        elif next_a < next_b:
            add_triangle(a[i], a[i + 1], b[j], flat)
            i += 1
        else:
            add_triangle(a[i], b[j + 1], b[j], flat)
            j += 1


# The upper shell shares its complete perimeter with the sidewalls.

groups = []


def boundary_group(s, inset, cut, phase, k):
    row = [
        upper_point(
            j,
            s,
            phase,
            k,
            inset=inset,
            cut=cut,
            continuity=0.0,
        )
        for j in range(N)
    ]

    groups.append({
        "k": k,
        "left_s": s,
        "right_s": s,
        "left": row[0],
        "right": row[-1],
        "rows": [row[1:-1]],
        "inset": inset,
        "cut": cut,
    })


boundary_group(0.00, 0.91, 1.00, 0.39, 0)
boundary_group(0.29, 0.245, 0.39, 0.42, 0)
boundary_group(1.15, 0.00, 0.00, 0.46, 0)

for k in range(1, last):
    left_s = station_grid[k][0]
    right_s = station_grid[k][-1]

    left = upper_point(
        0, left_s, float(k), k,
        continuity=0.0,
    )

    right = upper_point(
        N - 1, right_s, float(k), k,
        continuity=0.0,
    )

    profile_count = 4 if k in openings else 3

    rows = []

    for profile in range(profile_count):
        rows.append([
            joint_point(k, j, profile)
            for j in range(1, N - 1)
        ])

    groups.append({
        "k": k,
        "left_s": left_s,
        "right_s": right_s,
        "left": left,
        "right": right,
        "rows": rows,
        "inset": 0.0,
        "cut": 0.0,
    })

boundary_group(381.20, 0.00, 0.00, last - 0.43, last)
boundary_group(382.00, 0.24, 1.00, last - 0.38, last)

all_rows = []

for group in groups:
    all_rows.extend(group["rows"])

for r in range(len(all_rows) - 1):
    a = all_rows[r]
    b = all_rows[r + 1]

    for j in range(len(a) - 1):
        add_quad(a[j], a[j + 1], b[j + 1], b[j])


# Local creases preserve the physical returning wall of lifted flakes.

for group in groups:
    if group["k"] in openings and len(group["rows"]) == 4:
        root = group["rows"][-1]
        k = group["k"]

        for j in range(len(root) - 1):
            u = 0.5 * (section[j + 1][0] + section[j + 2][0])
            env, _, _ = opening_shape(k, u)

            if env > 0.16:
                mark_sharp(root[j], root[j + 1])


# The margins remain smooth independently of the muscle joints.

left_chain = []
right_chain = []

tear_samples = []

for centre, width, depth, amount in tears:
    tear_samples.extend((
        centre - 3.08,
        centre,
        centre + 2.72,
    ))

flap_samples = []

for k in (9, 10, 11):
    s0 = station_grid[k][-1]
    s1 = station_grid[k + 1][-1]
    flap_samples.append(0.5 * (s0 + s1))

flap_station_list = [
    station_grid[9][-1],
    flap_samples[0],
    station_grid[10][-1],
    flap_samples[1],
    station_grid[11][-1],
    flap_samples[2],
    station_grid[12][-1],
]

flap_profile = [0.0, 0.19, 0.46, 0.82, 1.0, 0.64, 0.0]


def flap_strength(s):
    for t, f in zip(flap_station_list, flap_profile):
        if abs(t - s) < 1.0e-5:
            return f

    return None


for gi, group in enumerate(groups):
    left_chain.append((
        group["left_s"],
        group["left"],
        group["inset"],
        group["cut"],
    ))

    right_chain.append((
        group["right_s"],
        group["right"],
        group["inset"],
        group["cut"],
    ))

    rows = group["rows"]

    for r in range(len(rows) - 1):
        add_triangle(
            group["left"],
            rows[r][0],
            rows[r + 1][0],
        )

        add_triangle(
            rows[r][-1],
            group["right"],
            rows[r + 1][-1],
        )

    if gi == len(groups) - 1:
        continue

    nxt = groups[gi + 1]

    add_quad(
        group["left"],
        rows[-1][0],
        nxt["rows"][0][0],
        nxt["left"],
    )

    s0 = group["right_s"]
    s1 = nxt["right_s"]

    samples = []

    for s in tear_samples:
        if s0 + 0.58 < s < s1 - 0.58:
            samples.append(s)

    for s in flap_samples:
        if s0 + 0.01 < s < s1 - 0.01:
            samples.append(s)

    samples.sort()

    outer = [group["right"]]
    outer_params = [0.0]

    for s in samples:
        f = (s - s0) / (s1 - s0)

        phase = lerp(
            values[group["right"]][0],
            values[nxt["right"]][0],
            f,
        )

        idx = upper_point(
            N - 1, s, phase, group["k"],
            continuity=0.0,
        )

        right_chain.append((s, idx, 0.0, 0.0))
        outer.append(idx)
        outer_params.append(f)

    outer.append(nxt["right"])
    outer_params.append(1.0)

    stitch(
        [rows[-1][-1], nxt["rows"][0][-1]],
        outer,
        [0.0, 1.0],
        outer_params,
    )


left_lower = []

for s, idx, inset, cut in left_chain:
    low = lower_point(0, s, inset, cut)
    left_lower.append((s, low))

for r in range(len(left_chain) - 1):
    add_quad(
        left_chain[r][1],
        left_lower[r][1],
        left_lower[r + 1][1],
        left_chain[r + 1][1],
    )


# One attached fold of thin flesh with a rounded free edge and
# a continuous returning underside.

right_lower = []
flap_rows = []

for s, idx, inset, cut in right_chain:
    low = lower_point(6, s, inset, cut)
    right_lower.append((s, low))

    f = flap_strength(s)

    if f is None:
        flap_rows.append([idx, low])
        continue

    a = points[idx]
    b = points[low]

    attrs = interpolate_values(values[idx], values[low], 0.46)

    if f == 0.0:
        middle = add_point(a.lerp(b, 0.46), attrs)
        flap_rows.append([idx, middle, low])
        continue

    fold = [
        (0.135, 0.44, 0.19),
        (0.158, 1.79, 0.61),
        (0.284, 2.83, 0.93),
        (0.514, 3.05, 1.00),
        (0.675, 2.35, 0.92),
        (0.698, 0.53, 0.39),
    ]

    row = [idx]

    for along, extension, coverage in fold:
        fraction = lerp(0.46, along, f)
        co = a.lerp(b, fraction)

        co.x += extension * f

        co.y += (
            0.27 * f * coverage
            * sin(0.24 * s + 0.35)
        )

        co.z += (
            0.105 * f * coverage
            * sin(0.41 * s - 0.55)
        )

        at = list(interpolate_values(
            values[idx], values[low], fraction,
        ))

        at[attr_index["MuscleMass"]] *= 1.0 - 0.55 * coverage * f
        at[attr_index["LowerMembrane"]] *= 0.25
        at[attr_index["UpperFlesh"]] = 0.44
        at[attr_index["ThinMargin"]] = 1.0
        at[attr_index["LooseFlesh"]] = coverage * f
        at[attr_index["FilmContinuity"]] = 0.0

        row.append(add_point(co, at))

    row.append(low)
    flap_rows.append(row)


for r in range(len(flap_rows) - 1):
    a = flap_rows[r]
    b = flap_rows[r + 1]

    if len(a) == len(b):
        for j in range(len(a) - 1):
            add_quad(a[j], a[j + 1], b[j + 1], b[j])

    elif len(a) == 2 and len(b) == 3:
        add_triangle(a[0], a[1], b[1])
        add_triangle(a[1], b[2], b[1])
        add_triangle(a[0], b[1], b[0])

    elif len(a) == 3 and len(b) == 2:
        add_triangle(a[0], a[1], b[0])
        add_triangle(a[1], a[2], b[1])
        add_triangle(a[1], b[1], b[0])

    elif len(a) == 3 and len(b) > 3:
        add_quad(a[0], a[1], b[1], b[0])

        for j in range(1, len(b) - 2):
            add_triangle(a[1], b[j + 1], b[j])

        add_quad(a[1], a[-1], b[-1], b[-2])

    elif len(b) == 3 and len(a) > 3:
        add_quad(a[0], a[1], b[1], b[0])

        for j in range(1, len(a) - 2):
            add_triangle(a[j], a[j + 1], b[1])

        add_quad(a[-2], a[-1], b[-1], b[1])

    else:
        raise RuntimeError("Invalid folded-margin topology")


bottom_stations = [
    (0.00,   0.910, 1.00),
    (0.29,   0.245, 0.39),
    (1.15,   0.000, 0.00),
    (29.0,   0.000, 0.00),
    (61.5,   0.000, 0.00),
    (98.0,   0.000, 0.00),
    (132.0,  0.000, 0.00),
    (169.0,  0.000, 0.00),
    (207.0,  0.000, 0.00),
    (246.0,  0.000, 0.00),
    (282.5,  0.000, 0.00),
    (317.0,  0.000, 0.00),
    (348.5,  0.000, 0.00),
    (369.5,  0.000, 0.00),
    (381.20, 0.000, 0.00),
    (382.00, 0.240, 1.00),
]

bottom_columns = [
    [idx for s, idx in left_lower]
]

bottom_parameters = [
    [s for s, idx in left_lower]
]

for j in range(1, 6):
    bottom_columns.append([
        lower_point(j, s, inset, cut)
        for s, inset, cut in bottom_stations
    ])

    bottom_parameters.append([
        s for s, inset, cut in bottom_stations
    ])

bottom_columns.append([idx for s, idx in right_lower])
bottom_parameters.append([s for s, idx in right_lower])

for j in range(len(bottom_columns) - 1):
    stitch(
        bottom_columns[j],
        bottom_columns[j + 1],
        bottom_parameters[j],
        bottom_parameters[j + 1],
    )


# The knife face shares all of its boundary vertices with the body.

front = groups[0]
rear = groups[-1]

front_outer = (
    [bottom_columns[0][0]]
    + [front["left"]]
    + front["rows"][0]
    + [front["right"]]
    + [bottom_columns[-1][0]]
)

rear_outer = (
    [bottom_columns[0][-1]]
    + [rear["left"]]
    + rear["rows"][0]
    + [rear["right"]]
    + [bottom_columns[-1][-1]]
)

front_bottom = [col[0] for col in bottom_columns]
rear_bottom = [col[-1] for col in bottom_columns]

for boundary in (
    front_outer,
    front_bottom,
    rear_outer,
    rear_bottom,
):
    for a, b in zip(boundary[:-1], boundary[1:]):
        mark_sharp(a, b)


# Independently shaped nested arches expose the severed muscle blocks.
# The lower layers become progressively smaller and less symmetrical.

arch_shapes = [
    [
        (-46.3, 1.79),
        (-47.8, 11.8),
        (-46.0, 21.5),
        (-40.8, 28.2),
        (-33.2, 31.0),
        (-24.6, 31.35),
        (-15.0, 30.1),
        (-4.6, 27.7),
        (5.4, 24.1),
        (15.0, 19.0),
        (23.3, 12.6),
        (31.2, 6.42),
        (40.5, 1.79),
    ],
    [
        (-40.0, 1.79),
        (-41.3, 9.4),
        (-39.6, 16.7),
        (-35.6, 21.0),
        (-29.9, 23.2),
        (-23.3, 23.65),
        (-16.1, 22.9),
        (-8.1, 21.1),
        (0.4, 18.2),
        (7.9, 14.2),
        (14.4, 9.8),
        (20.0, 5.36),
        (27.2, 1.79),
    ],
    [
        (-34.0, 1.79),
        (-34.9, 7.2),
        (-33.5, 12.0),
        (-30.2, 14.9),
        (-26.0, 16.3),
        (-21.4, 16.6),
        (-16.3, 15.9),
        (-10.8, 14.8),
        (-5.6, 12.8),
        (0.1, 10.1),
        (4.7, 7.2),
        (8.8, 4.21),
        (13.8, 1.79),
    ],
    [
        (-28.4, 1.79),
        (-28.8, 4.9),
        (-27.8, 7.3),
        (-25.9, 8.9),
        (-23.2, 9.5),
        (-20.4, 9.55),
        (-17.3, 9.1),
        (-14.1, 8.2),
        (-11.1, 7.1),
        (-8.4, 5.8),
        (-6.0, 4.4),
        (-3.7, 3.05),
        (-1.3, 1.79),
    ],
]

tier_depths = [0.0, 1.03, -0.075, 1.075, 0.055]

arch_gap_centres = [
    (0.338, 0.109, 0.87),
    (0.711, 0.123, 0.97),
    (0.235, 0.104, 0.91),
    (0.594, 0.149, 0.83),
]


def cut_point(x, z, setback, phase, gap, coverage=1.0):
    # By hand: a knife leaves a nearly flat face, so the layers are mostly colour.
    y = 0.084 * x + 0.058 * z + 0.3 * setback

    mass = clamp(
        0.96
        - 0.35 * smooth(-5.0, 49.0, x)
        - 0.15 * (1.0 - smooth(0.0, 12.0, z))
    )

    attrs = (
        0.43,
        mass,
        x,
        0.0,
        0.0,
        1.0,
        0.0,
        0.0,
        0.64,
        smooth(19.0, 51.0, x),
        0.0,
        0.0,
        1.0,
        0.79,
        0.0,
        0.0,
        0.0,
        phase,
        gap,
        coverage,
    )

    return add_point((x, y, z), attrs)


current_arch = front_outer

current_params = [
    0.0, 0.055, 0.119, 0.180, 0.236,
    0.296, 0.357, 0.408, 0.462, 0.520,
    0.577, 0.631, 0.685, 0.737, 0.792,
    0.849, 0.902, 0.957, 1.0,
]

left_baseline = [front_outer[0]]
right_baseline = [front_outer[-1]]

arch_params = [j / 12.0 for j in range(13)]

for ai, shape in enumerate(arch_shapes):
    layer = ai + 1
    previous_depth = tier_depths[ai]
    next_depth = tier_depths[ai + 1]

    c, w, amount = arch_gap_centres[ai]
    arch_rows = []

    for profile in range(3):
        row = []

        for j, (x0, z0) in enumerate(shape):
            f = j / 12.0

            gap = (
                amount * bell(f, c, w)
                + 0.32 * bell(f, 0.82 - 0.11 * ai, 0.084)
            )

            gap *= smooth(0.0, 0.15, f)
            gap *= 1.0 - smooth(0.85, 1.0, f)
            gap = clamp(gap)

            dx = x0 + 20.2
            dz = z0 - 1.79
            length = max(0.001, sqrt(dx * dx + dz * dz))

            nx = dx / length
            nz = dz / length

            if profile == 0:
                radial = 0.49
                setback = previous_depth
                phase = layer - 0.072
                shadow = 0.04 * gap

            elif profile == 1:
                radial = 0.0
                setback = (
                    max(previous_depth, next_depth)
                    + 0.15
                    + 0.46 * gap
                )
                phase = layer
                shadow = 0.21 + 0.79 * gap

            else:
                radial = -0.47
                setback = next_depth
                phase = layer + 0.071
                shadow = 0.07 * gap

            radial *= (
                0.91
                + 0.15 * sin(4.8 * f + ai * 1.71)
            )

            x = x0 + nx * radial
            z = z0 + nz * radial

            if j in (0, 12):
                z = 1.79

            row.append(cut_point(
                x, z, setback, phase, shadow,
            ))

        arch_rows.append(row)
        left_baseline.append(row[0])
        right_baseline.append(row[-1])

    stitch(
        current_arch,
        arch_rows[0],
        current_params,
        arch_params,
        flat=True,
    )

    for r in range(2):
        for j in range(12):
            add_quad(
                arch_rows[r][j],
                arch_rows[r][j + 1],
                arch_rows[r + 1][j + 1],
                arch_rows[r + 1][j],
                flat=True,
            )

    current_arch = arch_rows[-1]
    current_params = arch_params


centre_cut = cut_point(
    -17.1, 4.22, tier_depths[-1],
    4.49, 0.0,
)

for j in range(len(current_arch) - 1):
    add_triangle(
        current_arch[j],
        current_arch[j + 1],
        centre_cut,
        flat=True,
    )

add_triangle(
    current_arch[-1],
    current_arch[0],
    centre_cut,
    flat=True,
)

baseline = left_baseline + list(reversed(right_baseline))

baseline_params = [points[i].x for i in baseline]
bottom_params = [points[i].x for i in front_bottom]

baseline_params[0] = bottom_params[0]
baseline_params[-1] = bottom_params[-1]

stitch(
    baseline,
    front_bottom,
    baseline_params,
    bottom_params,
    flat=True,
)

rear_perimeter = (
    rear_outer
    + list(reversed(rear_bottom[1:-1]))
)


# Build the single watertight mesh.

mesh = bpy.data.meshes.new("CodLoin")
bm = bmesh.new()

for name in attr_names:
    bm.verts.layers.float.new(name)

layers = {
    name: bm.verts.layers.float[name]
    for name in attr_names
}

verts = []

for co, attrs in zip(points, values):
    v = bm.verts.new(co)

    for name, value in zip(attr_names, attrs):
        v[layers[name]] = value

    verts.append(v)

for indices, flat in zip(triangles, flat_flags):
    face = bm.faces.new(tuple(verts[i] for i in indices))
    face.smooth = not flat

rear_cap = bm.faces.new(tuple(verts[i] for i in rear_perimeter))
rear_cap.smooth = False

bmesh.ops.triangulate(
    bm,
    faces=[rear_cap],
    quad_method='BEAUTY',
    ngon_method='EAR_CLIP',
)

for a, b in sharp_pairs:
    edge = bm.edges.get((verts[a], verts[b]))

    if edge is not None:
        edge.smooth = False

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if bm.calc_volume(signed=True) < 0.0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()

assert all(e.is_manifold for e in bm.edges)
assert all(len(f.verts) == 3 for f in bm.faces)
assert all(f.calc_area() > 1.0e-10 for f in bm.faces)
assert len(bm.faces) <= 4000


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
bm.verts.index_update()

# Weight the normals at recessed roots toward the broad adjoining
# muscle face. This confines the rolled-edge shading to the overlap
# and leaves the wide muscle interiors full and softly curved.

root_normal_map = {}

for index in root_vertices:
    vertex = verts[index]

    if not vertex.link_faces:
        continue

    if any(not e.smooth for e in vertex.link_edges):
        continue

    area_normal = Vector((0.0, 0.0, 0.0))
    total_weight = 0.0

    for face in vertex.link_faces:
        if not face.smooth:
            continue

        area = face.calc_area()

        if area <= 1.0e-16:
            continue

        weight = area ** 0.83
        area_normal += face.normal * weight
        total_weight += weight

    if total_weight <= 0.0 or area_normal.length < 1.0e-12:
        continue

    area_normal.normalize()

    result = (
        0.23 * vertex.normal
        + 0.77 * area_normal
    )

    if result.length > 1.0e-8:
        result.normalize()

        if result.dot(vertex.normal) > 0.55:
            root_normal_map[vertex.index] = tuple(result)


bm.to_mesh(mesh)
bm.free()
mesh.update()

if root_normal_map and hasattr(mesh, "normals_split_custom_set"):
    custom_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

    for poly in mesh.polygons:
        if not poly.use_smooth:
            continue

        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index

            if vi in root_normal_map:
                custom_normals[li] = root_normal_map[vi]

    mesh.normals_split_custom_set(custom_normals)
    mesh.update()


obj = bpy.data.objects.new("CodLoin", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)


# ---------------------------------------------------------------------
# Raw cod flesh. Single Principled surface with bake-compatible inputs.
# ---------------------------------------------------------------------

mat = bpy.data.materials.new("CodLoin_WetPearl")
mat.use_nodes = True
mat.diffuse_color = (0.715, 0.748, 0.744, 1.0)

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

    n.location = (column * 246.0, -row * 246.0)
    n.width = 194.0

    return n


def attach(socket, value):
    if isinstance(value, (float, int)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def calculate(operation, a, b, label, column):
    n = node("ShaderNodeMath", label, column)
    n.operation = operation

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
    n = node("ShaderNodeAttribute", name, -5)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name

    return n.outputs["Fac"]


def bump(height, strength, distance, label, col, normal=None):
    n = node("ShaderNodeBump", label, col)

    attach(n.inputs["Height"], height)
    attach(n.inputs["Strength"], strength)
    attach(n.inputs["Distance"], distance)

    if normal is not None:
        attach(n.inputs["Normal"], normal)

    return n.outputs["Normal"]


def centred_phase(value, label, col):
    shifted = add(value, 0.5, label + " offset", col)

    fraction = calculate(
        'FRACT', shifted, None,
        label + " interval", col + 1,
    )

    return sub(
        fraction, 0.5,
        label + " signed distance", col + 2,
    )


def profile(value, centre, inner, outer, label, col):
    distance = absolute(
        sub(value, centre, label + " position", col),
        label + " distance", col + 1,
    )

    return remap(
        distance, inner, outer, 1.0, 0.0,
        label + " softness", col + 2,
    )


def weighted(a, b, wa, wb, label, col):
    return add(
        mul(a, wa, label + " first component", col),
        mul(b, wb, label + " second component", col),
        label, col + 1,
    )


phase = attribute("MusclePhase")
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
continuity = attribute("FilmContinuity")
film_width = attribute("FilmWidth")
joint_wetness = attribute("JointWetness")
fork_strength = attribute("ForkStrength")
fork_offset = attribute("ForkOffset")
torn_edge = attribute("TornEdge")
cut_phase = attribute("CutPhase")
cut_gap = attribute("CutGap")
cut_coverage = attribute("CutCoverage")

tex = node("ShaderNodeTexCoord", "Local coordinates", -5)

mm = vector_scale(
    tex.outputs["Object"],
    1000.0,
    "Physical millimetres",
    -4,
)

xyz = node("ShaderNodeSeparateXYZ", "Physical axes", -3)
attach(xyz.inputs[0], mm)

px = xyz.outputs["X"]
py = xyz.outputs["Y"]
pz = xyz.outputs["Z"]

geom = node("ShaderNodeNewGeometry", "Surface orientation", -5)
normal_xyz = node("ShaderNodeSeparateXYZ", "Surface direction", -4)
attach(normal_xyz.inputs[0], geom.outputs["Normal"])

nz = normal_xyz.outputs["Z"]


# Low-frequency internal opacity gives the muscle a milky depth.
# Independent irregular fields prevent the surface colour and wetness
# from tracing the same pattern.

cloud = noise(
    mm, 0.0178, 2.42, 0.47, 0.27,
    "Deep milky clouds", -2,
)

tissue = noise(
    mm, 0.043, 2.36, 0.48, 0.24,
    "Soft internal tissue density", -2,
)

fine_tissue = noise(
    mm, 0.126, 2.19, 0.46, 0.25,
    "Fine muscle variation", -2,
)

film = noise(
    mm, 0.032, 3.15, 0.55, 0.47,
    "Broad surface moisture", -2,
)

wet_detail = noise(
    mm, 0.141, 2.61, 0.52, 0.35,
    "Small water film changes", -2,
)

micro = noise(
    mm, 0.586, 2.05, 0.45, 0.13,
    "Microscopic wet contours", -2,
)

cloud_delta = sub(cloud, 0.5, "Cloud deviation", -1)
tissue_delta = sub(tissue, 0.5, "Tissue deviation", -1)
fine_delta = sub(fine_tissue, 0.5, "Fine tissue deviation", -1)

depth_coords = combine(
    add(
        px,
        mul(tissue_delta, 9.2, "Internal cloud drift", 0),
        "Internal cloud width", 1,
    ),
    mul(py, 0.71, "Internal cloud length", 0),
    mul(pz, 0.83, "Internal cloud depth", 0),
    "Unequal muscle opacity coordinates", 2,
)

depth_cloud = noise(
    depth_coords, 0.026, 2.36, 0.46, 0.32,
    "Soft translucent areas", 3,
)

density = add(
    mass,
    mul(cloud_delta, 0.59, "Broad opacity changes", 0),
    "Internal optical thickness", 1,
)

density = add(
    density,
    mul(tissue_delta, 0.27, "Local opacity changes", 0),
    "Uneven optical thickness", 2,
)

density = add(
    density,
    mul(
        sub(tone, 0.5, "Individual muscle tone", 0),
        0.146,
        "Unequal muscle opacity",
        1,
    ),
    "Optical depth of each muscle block", 3,
)

opaque = remap(
    density, 0.035, 1.045, 0.0, 1.0,
    "Pearly optical depth", 4,
)

base = mix(
    opaque,
    (0.304, 0.356, 0.388, 1.0),
    (0.655, 0.650, 0.620, 1.0),
    "Clear thin tissue to clean pearly flesh",
    5,
)

milk = remap(
    depth_cloud, 0.265, 0.705, 0.018, 0.397,
    "Internal milkiness", 4,
)

milk = mul(
    milk,
    remap(
        mass, 0.09, 0.91, 0.22, 1.0,
        "Thickness of milky tissue", 4,
    ),
    "Clouds beneath thick muscle", 5,
)

base = mix(
    milk,
    base,
    (0.913, 0.926, 0.906, 1.0),
    "Pearly diffusion inside the loin",
    6,
)

cool_depth = remap(
    depth_cloud, 0.286, 0.646, 0.247, 0.0,
    "Cold translucent muscle depth", 5,
)

base = mix(
    cool_depth,
    base,
    (0.344, 0.411, 0.452, 1.0),
    "Soft blue-grey depth beneath white tissue",
    7,
)

thin_depth = mul(
    margin,
    remap(
        tissue, 0.23, 0.77, 0.113, 0.434,
        "Varying thin edge opacity", 4,
    ),
    "Frosted trimmed edge", 5,
)

base = mix(
    thin_depth,
    base,
    (0.287, 0.345, 0.379, 1.0),
    "Cool clear margin",
    8,
)

end_depth = remap(
    py, 73.0, 192.0, 0.0, 0.237,
    "Progressively clearer thin end", 5,
)

base = mix(
    end_depth,
    base,
    (0.315, 0.369, 0.399, 1.0),
    "Glassy tissue near the taper",
    9,
)

base = mix(
    mul(loose, 0.42, "Folded tissue translucency", 5),
    base,
    (0.433, 0.482, 0.494, 1.0),
    "Loose folded flesh",
    10,
)

base = mix(
    mul(torn_edge, 0.46, "Fresh tear exposure", 5),
    base,
    (0.817, 0.845, 0.831, 1.0),
    "Pale exposed fibres at small tears",
    11,
)


# Joint shading follows the curved geometric steps. Small variations
# in the membrane contour break up the otherwise continuous crests.

joint_coords = combine(
    mul(px, 0.71, "Joint curvature width", 0),
    mul(py, 0.84, "Joint curvature length", 0),
    mul(pz, 0.56, "Joint curvature depth", 0),
    "Connective tissue coordinates", 1,
)

joint_noise = noise(
    joint_coords, 0.085, 2.49, 0.49, 0.27,
    "Connective film variation", 2,
)

joint_delta = sub(
    joint_noise, 0.5,
    "Connective film deviation", 3,
)

warp = add(
    mul(joint_delta, 0.127, "Soft membrane wandering", 4),
    mul(fine_delta, 0.029, "Fine membrane distortion", 4),
    "Irregular muscle boundaries", 5,
)

warp = mul(
    warp,
    sub(
        1.0,
        mul(gape, 0.93, "Opening alignment", 3),
        "Warp around raised muscle", 4,
    ),
    "Membranes following the physical lips", 6,
)

muscle_coordinate = add(
    phase, warp,
    "Curved overlapping muscle coordinate", 7,
)

signed_joint = centred_phase(
    muscle_coordinate,
    "Muscle joint",
    8,
)

surface_support = mul(
    upper,
    sub(1.0, cut, "Exclude the knife faces", 3),
    "Upper flesh coverage", 4,
)

surface_support = mul(
    surface_support,
    sub(
        1.0,
        mul(loose, 0.98, "Folded edge attenuation", 3),
        "Intact muscle coverage", 4,
    ),
    "Exposed upper muscle", 5,
)

film_variation = remap(
    joint_noise, 0.314, 0.663, 0.47, 1.0,
    "Broken connective film visibility", 4,
)

joint_support = mul(
    continuity,
    film_variation,
    "Unequal connective film coverage", 5,
)

joint_support = mul(
    joint_support,
    surface_support,
    "Visible muscle boundaries", 6,
)

width_variation = mul(
    film_width,
    remap(
        tissue, 0.24, 0.74, 0.77, 1.26,
        "Local connective film width", 4,
    ),
    "Unequal membrane widths", 5,
)

crown = profile(
    signed_joint, -0.155, 0.018, 0.326,
    "Broad raised muscle crown", 11,
)

crown = mul(
    crown,
    surface_support,
    "Full overlapping muscle crowns", 14,
)

crown = mul(
    crown,
    remap(
        tone, 0.12, 0.91, 0.62, 1.0,
        "Individual crown opacity", 10,
    ),
    "Unequal opaque muscle crowns", 15,
)

lip_distance = absolute(
    add(
        signed_joint, 0.042,
        "Rolled lip position", 11,
    ),
    "Distance from the rolled edge", 12,
)

lip_distance = mul(
    lip_distance, width_variation,
    "Unequal rolled edge widths", 13,
)

lip = remap(
    lip_distance, 0.009, 0.124, 1.0, 0.0,
    "Rounded pearly edge", 14,
)

lip = mul(
    lip,
    joint_support,
    "Exposed muscle lips", 15,
)

white_film = remap(
    lip_distance, 0.003, 0.042, 1.0, 0.0,
    "Thin white connective membrane", 14,
)

white_film = mul(
    white_film,
    joint_support,
    "Pearly connective tissue films", 15,
)

root = profile(
    signed_joint, 0.102, 0.015, 0.227,
    "Clear muscle base", 11,
)

root = mul(
    root,
    joint_support,
    "Cool translucent muscle roots", 14,
)

contact = profile(
    signed_joint, 0.040, 0.004, 0.073,
    "Contact beneath a raised edge", 11,
)

contact = mul(
    contact,
    joint_support,
    "Shadow between adjacent flakes", 14,
)

contact = mul(
    contact,
    remap(
        fine_tissue, 0.29, 0.721, 0.51, 1.0,
        "Uneven contact depth", 9,
    ),
    "Soft intermittent contact shadows", 15,
)

fork_coordinate = sub(
    signed_joint, fork_offset,
    "Secondary muscle boundary", 11,
)

branch_distance = absolute(
    fork_coordinate,
    "Distance from secondary film", 12,
)

branch = remap(
    branch_distance, 0.007, 0.062, 1.0, 0.0,
    "Tapered secondary membrane", 13,
)

branch = mul(
    branch, fork_strength,
    "Local splitting of muscle joints", 14,
)

branch = mul(
    branch, surface_support,
    "Exposed forked membranes", 15,
)

branch = mul(
    branch,
    remap(
        fine_tissue, 0.27, 0.71, 0.33, 0.93,
        "Secondary membrane variation", 10,
    ),
    "Fading branches of the muscle joints", 16,
)

branch_root = profile(
    fork_coordinate, 0.062, 0.005, 0.102,
    "Small secondary muscle recess", 12,
)

branch_root = mul(
    branch_root,
    fork_strength,
    "Depth beneath a branching membrane", 15,
)

branch_root = mul(
    branch_root,
    surface_support,
    "Local secondary muscle depth", 16,
)

base = mix(
    mul(crown, 0.20, "Crown opacity", 16),
    base,
    (0.886, 0.906, 0.892, 1.0),
    "Milky muscle block interiors",
    17,
)

base = mix(
    mul(root, 0.60, "Clear muscle root intensity", 15),
    base,
    (0.354, 0.412, 0.443, 1.0),
    "Cool clear tissue beneath the raised edges",
    18,
)

base = mix(
    mul(contact, 0.34, "Soft shadow intensity", 16),
    base,
    (0.216, 0.271, 0.299, 1.0),
    "Soft contact beneath the overlapping flakes",
    19,
)

base = mix(
    mul(lip, 0.30, "Raised edge opacity", 16),
    base,
    (0.915, 0.935, 0.918, 1.0),
    "Whiter rounded edge of each muscle block",
    20,
)

base = mix(
    mul(white_film, 0.758, "Fine film opacity", 16),
    base,
    (0.957, 0.969, 0.948, 1.0),
    "Fine pearly connective tissue",
    21,
)

base = mix(
    mul(branch_root, 0.202, "Secondary recess intensity", 17),
    base,
    (0.346, 0.408, 0.441, 1.0),
    "Small translucent areas under branching flakes",
    22,
)

base = mix(
    mul(branch, 0.718, "Secondary film whiteness", 17),
    base,
    (0.913, 0.939, 0.925, 1.0),
    "Short merging connective films",
    23,
)

opening_depth = remap(
    gape, 0.14, 0.87, 0.0, 1.0,
    "Dark separation under lifted muscle", 11,
)

opening_depth = mul(
    opening_depth,
    remap(
        wet_detail, 0.23, 0.77, 0.82, 1.0,
        "Wet cavity opacity", 10,
    ),
    "Irregular wet opening depth", 12,
)

base = mix(
    mul(opening_depth, 0.862, "Separated muscle shadow", 13),
    base,
    (0.095, 0.142, 0.166, 1.0),
    "Narrow wet gaps beneath the six raised flakes",
    24,
)

base = mix(
    mul(raised, 0.477, "Fresh lifted tissue opacity", 13),
    base,
    (0.926, 0.944, 0.924, 1.0),
    "Freshly separated pearly muscle",
    25,
)


# Three isolated soft rose traces inside the thick end.

def rose_patch(x, y, width, length, tilt, label, col):
    dy = sub(py, y, label + " longitudinal distance", col)

    dx = add(
        sub(across, x, label + " lateral distance", col),
        mul(dy, tilt, label + " inclination", col + 1),
        label + " lateral position", col + 2,
    )

    dx = add(
        dx,
        mul(tissue_delta, 6.1, label + " internal drift", col + 1),
        label + " diffuse centre", col + 3,
    )

    dx = mul(dx, 1.0 / width, label + " width", col + 4)
    dy = mul(dy, 1.0 / length, label + " length", col + 2)

    dist = add(
        mul(dx, dx, label + " width squared", col + 5),
        mul(dy, dy, label + " length squared", col + 3),
        label + " optical distance", col + 6,
    )

    return remap(
        dist, 0.02, 1.0, 1.0, 0.0,
        label + " faded trace", col + 7,
    )


rose_a = rose_patch(
    -10.2, -161.0, 7.5, 14.9, 0.21, "First rose trace", 1,
)

rose_b = rose_patch(
    -4.3, -132.7, 5.8, 10.8, -0.29, "Second rose trace", 1,
)

rose_c = rose_patch(
    -15.7, -104.0, 5.1, 8.9, 0.14, "Third rose trace", 1,
)

rose = maximum(
    rose_a,
    mul(rose_b, 0.67, "Second trace intensity", 9),
    "Two faint rose traces", 10,
)

rose = maximum(
    rose,
    mul(rose_c, 0.47, "Third trace intensity", 9),
    "Sparse retained rose tint", 11,
)

rose = mul(
    rose, upper,
    "Rose traces in the upper tissue", 12,
)

rose = mul(
    rose,
    remap(
        cloud, 0.26, 0.72, 0.41, 0.96,
        "Clouded rose variation", 10,
    ),
    "Diffuse internal rose traces", 13,
)

base = mix(
    mul(rose, 0.176, "Very faint rose colour", 14),
    base,
    (0.804, 0.492, 0.471, 1.0),
    "Soft rose traces near the thick end",
    26,
)


# Longitudinal fibres move gently within the broader muscle blocks.

fibre_warp_coords = combine(
    mul(px, 0.79, "Fibre drift width", 0),
    mul(py, 0.24, "Fibre drift length", 0),
    mul(pz, 0.66, "Fibre drift depth", 0),
    "Longitudinal muscle direction", 1,
)

fibre_warp = noise(
    fibre_warp_coords, 0.082, 2.44, 0.48, 0.29,
    "Curving longitudinal muscle grain", 2,
)

fibre_x = add(
    px,
    mul(
        sub(fibre_warp, 0.5, "Fibre deviation", 3),
        4.16,
        "Local fibre curvature",
        4,
    ),
    "Fine grain position", 5,
)

fibre_x = add(
    fibre_x,
    mul(cloud_delta, 3.76, "Broad grain displacement", 4),
    "Longitudinal fibre position", 6,
)

fibre_coords = combine(
    fibre_x,
    add(
        mul(py, 0.105, "Fine fibre length", 3),
        mul(pz, 0.167, "Fibre inclination", 3),
        "Fine fibre progression", 4,
    ),
    mul(pz, 0.79, "Fine fibre depth", 3),
    "Fine muscle fibre coordinates", 7,
)

fibres = noise(
    fibre_coords, 0.764, 2.20, 0.46, 0.22,
    "Fine uneven lengthwise fibres", 8,
)

bundle_coords = combine(
    mul(fibre_x, 0.65, "Bundle width", 7),
    mul(py, 0.156, "Bundle length", 4),
    mul(pz, 0.61, "Bundle depth", 4),
    "Muscle bundle coordinates", 8,
)

bundles = noise(
    bundle_coords, 0.327, 2.55, 0.49, 0.26,
    "Soft groups of muscle fibres", 9,
)

fibre_visibility = remap(
    bundles, 0.263, 0.726, 0.13, 1.0,
    "Uneven fibre visibility", 10,
)

fibre_visibility = mul(
    fibre_visibility,
    sub(
        1.0,
        mul(cut, 0.97, "Cut grain attenuation", 6),
        "Intact grain coverage", 7,
    ),
    "Fibres along the intact loin", 11,
)

fine_grain = mul(
    remap(
        fibres, 0.267, 0.729, 0.0, 0.242,
        "Fine pearl fibre opacity", 10,
    ),
    fibre_visibility,
    "Intermittent visible muscle fibres", 12,
)

base = mix(
    fine_grain,
    base,
    (0.924, 0.943, 0.923, 1.0),
    "Pale individual muscle fibres",
    27,
)

bundle_depth = remap(
    bundles, 0.246, 0.744, 0.143, 0.0,
    "Translucent bundle spaces", 11,
)

bundle_depth = mul(
    bundle_depth,
    sub(1.0, cut, "Fibre space cut exclusion", 10),
    "Visible spaces within intact tissue", 12,
)

base = mix(
    bundle_depth,
    base,
    (0.374, 0.432, 0.460, 1.0),
    "Fine depth within the longitudinal grain",
    28,
)


# The curved knife-cut colour boundaries follow the physical arches.

cut_coords = combine(
    add(
        px,
        mul(tissue_delta, 2.47, "Cut fibre drift", 3),
        "Cut fibre position", 4,
    ),
    mul(py, 0.21, "Knife-cut depth", 3),
    add(
        mul(pz, 1.21, "Severed muscle height", 3),
        mul(cloud_delta, 3.23, "Cut grain curvature", 3),
        "Severed fibre position", 4,
    ),
    "Fresh knife-cut coordinates", 5,
)

cut_grain = noise(
    cut_coords, 0.497, 2.25, 0.47, 0.22,
    "Severed muscle fibre ends", 6,
)

cut_cloud = noise(
    cut_coords, 0.057, 2.43, 0.48, 0.31,
    "Soft cut-face density", 6,
)

cut_warp = mul(
    sub(cut_grain, 0.5, "Cut grain deviation", 7),
    0.038,
    "Fine cut membrane variation", 8,
)

cut_signed = centred_phase(
    add(
        cut_phase, cut_warp,
        "Nested muscle layer positions", 9,
    ),
    "Knife-cut muscle layer",
    10,
)

cut_support = mul(
    cut_coverage,
    remap(
        pz, 1.58, 3.32, 0.0, 1.0,
        "Lower knife bevel coverage", 7,
    ),
    "Exposed muscle arches", 8,
)

cut_lip = profile(
    cut_signed, -0.055, 0.009, 0.138,
    "White cut muscle edge", 13,
)

cut_lip = mul(
    cut_lip, cut_support,
    "White curved arch edges", 16,
)

cut_film = profile(
    cut_signed, -0.034, 0.004, 0.057,
    "Thin cut connective membrane", 13,
)

cut_film = mul(
    cut_film,
    cut_support,
    "Connective films on the knife face", 16,
)

cut_root = profile(
    cut_signed, 0.069, 0.009, 0.187,
    "Clear root of a cut muscle layer", 13,
)

cut_root = mul(
    cut_root,
    cut_support,
    "Cool depth between stacked layers", 16,
)

cut_shadow = mul(
    cut_gap, cut_support,
    "Gaps in the fresh knife face", 13,
)

cut_shadow = remap(
    cut_shadow, 0.035, 0.84, 0.0, 1.0,
    "Dark wet cut interfaces", 14,
)

cut_colour = mix(
    remap(
        cut_cloud, 0.245, 0.749, 0.17, 0.93,
        "Exposed muscle opacity", 7,
    ),
    (0.411, 0.467, 0.489, 1.0),
    (0.817, 0.843, 0.831, 1.0),
    "Fresh pearly cut muscle", 8,
)

cut_colour = mix(
    remap(
        cut_grain, 0.247, 0.753, 0.019, 0.184,
        "Severed fibre visibility", 7,
    ),
    cut_colour,
    (0.929, 0.944, 0.923, 1.0),
    "Small pale fibre ends", 9,
)

cut_colour = mix(
    mul(cut_root, 0.381, "Clear cut layer depth", 17),
    cut_colour,
    (0.287, 0.352, 0.384, 1.0),
    "Cool tissue between the curved cut layers",
    18,
)

cut_colour = mix(
    mul(cut_lip, 0.579, "White cut edge opacity", 17),
    cut_colour,
    (0.897, 0.919, 0.909, 1.0),
    "Bent muscle crowns on the knife face",
    19,
)

cut_colour = mix(
    mul(cut_film, 0.743, "Cut membrane opacity", 17),
    cut_colour,
    (0.959, 0.970, 0.948, 1.0),
    "Thin white films between exposed layers",
    20,
)

cut_colour = mix(
    mul(cut_shadow, 0.42, "Cut gap shadow", 17),
    cut_colour,
    (0.108, 0.157, 0.184, 1.0),
    "Small wet gaps in the nested arches",
    21,
)

base = mix(
    mul(cut, 0.974, "Knife face opacity", 22),
    base,
    cut_colour,
    "Fresh flat-shaded knife cuts",
    29,
)


# Sparse silver connective membrane underneath the loin.

downward = remap(
    nz, -0.955, -0.12, 1.0, 0.0,
    "Downward surface", 1,
)

under_support = mul(
    under, downward,
    "Underside tissue support", 2,
)

membrane_coords = combine(
    mul(px, 0.94, "Membrane width", 1),
    mul(py, 0.31, "Membrane length", 1),
    pz,
    "Retained membrane coordinates", 2,
)

membrane_noise = noise(
    membrane_coords, 0.067, 3.15, 0.56, 0.41,
    "Irregular retained membrane", 3,
)

membrane = remap(
    membrane_noise, 0.475, 0.71, 0.0, 1.0,
    "Sparse silver remnants", 4,
)

membrane = mul(
    membrane, under_support,
    "Adherent underside tissue", 5,
)

membrane = mul(
    membrane,
    remap(
        across, -42.0, 28.0, 1.0, 0.19,
        "Membrane beneath the shoulder", 4,
    ),
    "Uneven underside coverage", 6,
)

silver_coords = combine(
    add(
        px,
        mul(cloud_delta, 5.25, "Membrane fibre drift", 3),
        "Membrane grain position", 4,
    ),
    mul(py, 0.21, "Membrane fibre length", 3),
    mul(pz, 1.13, "Membrane fibre depth", 3),
    "Silvery membrane grain", 5,
)

silver_noise = noise(
    silver_coords, 0.615, 2.45, 0.49, 0.21,
    "Adherent silvery fibres", 6,
)

silver = mix(
    remap(
        silver_noise, 0.23, 0.77, 0.07, 0.94,
        "Membrane reflectance variation", 7,
    ),
    (0.275, 0.319, 0.344, 1.0),
    (0.759, 0.789, 0.786, 1.0),
    "Silvery connective tissue", 8,
)

base = mix(
    mul(membrane, 0.71, "Membrane visibility", 9),
    base,
    silver,
    "Small retained underside remnants",
    30,
)

metallic = mul(
    membrane,
    remap(
        silver_noise, 0.23, 0.77, 0.012, 0.104,
        "Subtle membrane reflectance", 8,
    ),
    "Silvery underside response", 10,
)


# A broken surface film alternates sharp reflections with broad,
# partly dried areas. No separate water objects are created.

dry_coords = combine(
    add(
        px,
        mul(tissue_delta, 8.6, "Dry patch distortion", 3),
        "Dry patch width", 4,
    ),
    add(
        mul(py, 0.79, "Dry patch length", 3),
        mul(cloud_delta, 10.1, "Dry patch curvature", 3),
        "Dry patch position", 4,
    ),
    mul(pz, 0.89, "Dry patch depth", 3),
    "Uneven surface moisture coordinates", 5,
)

dry_noise = noise(
    dry_coords, 0.068, 2.68, 0.52, 0.42,
    "Partly evaporated water film", 6,
)

dryness = weighted(
    film, dry_noise, 0.51, 0.49,
    "Combined surface drying", 7,
)

dryness = remap(
    dryness, 0.389, 0.602, 0.0, 1.0,
    "Broken wet sheen", 9,
)

roughness = add(
    0.105,
    mul(dryness, 0.291, "Duller exposed tissue", 10),
    "Uneven surface roughness", 11,
)

roughness = add(
    roughness,
    mul(
        sub(wet_detail, 0.5, "Local moisture deviation", 5),
        0.194,
        "Fine water film variation",
        6,
    ),
    "Unequal water film thickness", 12,
)

roughness = add(
    roughness,
    mul(
        sub(micro, 0.5, "Minute film variation", 5),
        0.041,
        "Microscopic gloss variation",
        6,
    ),
    "Small changes in surface gloss", 13,
)

roughness = add(
    roughness,
    mul(
        sub(bundles, 0.5, "Fibre gloss deviation", 10),
        0.084,
        "Moisture between fibres",
        11,
    ),
    "Moisture on the muscle grain", 14,
)

crown_wetness = mul(
    crown,
    remap(
        fine_tissue, 0.284, 0.698, 0.08, 1.0,
        "Patchy moisture on the crowns", 10,
    ),
    "Wet areas of raised muscle", 16,
)

roughness = sub(
    roughness,
    mul(crown_wetness, 0.071, "Crown gloss", 17),
    "Glossy patches on muscle blocks", 18,
)

water_line = profile(
    signed_joint, 0.023, 0.005, 0.074,
    "Narrow water-filled joint", 11,
)

water_line = mul(
    water_line,
    surface_support,
    "Water retained on the upper muscle", 14,
)

water_breaks = weighted(
    joint_noise, wet_detail, 0.48, 0.52,
    "Broken stretches of water", 9,
)

water_breaks = remap(
    water_breaks, 0.397, 0.589, 0.015, 1.0,
    "Interrupted reflections within the joints", 11,
)

water_line = mul(
    water_line, water_breaks,
    "Discontinuous wet seams", 15,
)

water_line = mul(
    water_line,
    remap(
        joint_wetness, 0.12, 0.94, 0.49, 1.0,
        "Individual muscle moisture", 11,
    ),
    "Unequal glossy connective seams", 16,
)

water_line = maximum(
    water_line,
    mul(opening_depth, 0.97, "Moisture inside openings", 15),
    "Water beneath lifted flakes", 17,
)

roughness = sub(
    roughness,
    mul(water_line, 0.239, "Water line gloss", 18),
    "Wet reflections between individual flakes", 19,
)

roughness = sub(
    roughness,
    mul(raised, 0.108, "Lifted muscle gloss", 15),
    "Moist exposed edges", 20,
)

roughness = sub(
    roughness,
    mul(branch, 0.091, "Secondary joint moisture", 17),
    "Wet branching connective films", 21,
)

roughness = sub(
    roughness,
    mul(cut, 0.041, "Knife-cut moisture", 15),
    "Fresh wet cut surface", 22,
)

roughness = sub(
    roughness,
    mul(cut_shadow, 0.159, "Water inside cut layers", 16),
    "Wet gaps between cut arches", 23,
)

roughness = sub(
    roughness,
    mul(membrane, 0.047, "Membrane moisture", 15),
    "Wet silvery tissue", 24,
)

roughness = sub(
    roughness,
    mul(loose, 0.052, "Folded flesh moisture", 15),
    "Gloss of the folded margin", 25,
)

roughness = maximum(
    roughness, 0.058,
    "Sharpest wet reflections", 26,
)

roughness = minimum(
    roughness, 0.443,
    "Dullest exposed tissue", 27,
)


# Layered normal relief follows the geometry at three physical scales.

broad_height = weighted(
    cloud, tissue, 0.35, 0.65,
    "Continuous soft muscle contours", 6,
)

normal = bump(
    broad_height,
    0.43,
    0.00052,
    "Broad flesh contours", 8,
)

muscle_height = weighted(
    crown, lip, 0.39, 0.57,
    "Rounded overlapping muscle relief", 16,
)

muscle_height = add(
    muscle_height,
    mul(white_film, 0.126, "Fine membrane elevation", 16),
    "Rounded connective film contours", 18,
)

muscle_height = sub(
    muscle_height,
    mul(root, 0.209, "Clear muscle root depression", 15),
    "Soft step behind each flake", 19,
)

muscle_height = sub(
    muscle_height,
    mul(contact, 0.337, "Contact depression", 16),
    "Recess beneath the rolled edge", 20,
)

muscle_height = add(
    muscle_height,
    mul(branch, 0.27, "Secondary film relief", 17),
    "Short branching muscle contours", 21,
)

muscle_height = sub(
    muscle_height,
    mul(branch_root, 0.145, "Secondary recess relief", 17),
    "Fine secondary flake boundaries", 22,
)

normal = bump(
    muscle_height,
    0.38,
    0.000325,
    "Rounded overlapping cod flakes", 23,
    normal,
)

separation_height = sub(
    mul(raised, 0.73, "Soft lifted muscle lip", 16),
    mul(opening_depth, 0.48, "Undercut muscle root", 16),
    "Separated muscle contours", 17,
)

normal = bump(
    separation_height,
    0.47,
    0.000249,
    "Moist edges of the six lifted flakes", 24,
    normal,
)

cut_height = weighted(
    cut_lip, cut_film, 0.59, 0.31,
    "Nested cut muscle contours", 17,
)

cut_height = sub(
    cut_height,
    mul(cut_shadow, 0.56, "Cut interface depth", 17),
    "Recesses in the exposed muscle layers", 19,
)

normal = bump(
    cut_height,
    0.53,
    0.000194,
    "Fine relief on the flat knife face", 25,
    normal,
)

grain_height = weighted(
    bundles, fibres, 0.56, 0.44,
    "Fine lengthwise muscle structure", 11,
)

grain_height = mul(
    grain_height,
    sub(
        1.0,
        mul(cut, 0.94, "Cut grain exclusion", 12),
        "Intact grain coverage", 13,
    ),
    "Fine exposed longitudinal grain", 14,
)

grain_height = add(
    grain_height,
    mul(cut_grain, cut, "Severed fibre relief", 13),
    "Fresh cut and intact muscle fibres", 15,
)

normal = bump(
    grain_height,
    0.39,
    0.000121,
    "Very fine natural muscle fibres", 26,
    normal,
)

film_height = weighted(
    wet_detail, dry_noise, 0.65, 0.35,
    "Broken water film contours", 9,
)

film_height = add(
    film_height,
    mul(water_line, 0.139, "Water held in the joints", 18),
    "Water film over the muscle boundaries", 19,
)

normal = bump(
    film_height,
    0.46,
    0.000228,
    "Uneven sharp wet reflections", 27,
    normal,
)

normal = bump(
    micro,
    0.206,
    0.000038,
    "Minute water film changes", 28,
    normal,
)

normal = bump(
    mul(silver_noise, membrane, "Membrane grain relief", 12),
    0.26,
    0.000078,
    "Delicate underside connective tissue", 29,
    normal,
)


bsdf = node(
    "ShaderNodeBsdfPrincipled",
    "Wet raw Atlantic cod",
    32,
)

bsdf.width = 272.0

# By hand: raw cod is a warm, slightly grey white, not blue.
base = mix(
    0.40, base, (0.74, 0.665, 0.56, 1.0),
    "Warmth of raw flesh", 31,
)

attach(bsdf.inputs["Base Color"], base)
attach(bsdf.inputs["Metallic"], metallic)
attach(bsdf.inputs["Roughness"], roughness)
attach(bsdf.inputs["Normal"], normal)

output = node(
    "ShaderNodeOutputMaterial",
    "CodLoin surface",
    34,
)

links.new(
    bsdf.outputs["BSDF"],
    output.inputs["Surface"],
)

mesh.update()

assert len(mesh.polygons) <= 4000
assert all(len(p.vertices) == 3 for p in mesh.polygons)
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0

coordinates = [v.co for v in mesh.vertices]

assert abs(
    max(v.x for v in coordinates)
    - min(v.x for v in coordinates)
    - 0.120
) < 0.000001

assert abs(
    max(v.y for v in coordinates)
    - min(v.y for v in coordinates)
    - 0.385
) < 0.000001

assert abs(
    max(v.z for v in coordinates)
    - min(v.z for v in coordinates)
    - 0.044
) < 0.000001

assert abs(min(v.z for v in coordinates)) < 0.000001
