import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(341906)
PI = math.pi
TAU = 2.0 * PI

# All longitudinal measurements are distances forward of the transom.
# The vessel's original construction datum is retained.
verts = []
faces = []
face_data = []

SHELL = 0
DECK = 1

PAINT = 0
RUB = 1
CAP = 2
STEEL = 3
RUBBER = 4
RECESS = 5
PATCH = 6
WALK = 7
BRACKET = 8
KEEL = 9


def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, mat=SHELL, detail=0.5, finish=PAINT, smooth=True):
    ids = list(indices)
    if len(ids) < 3 or len(set(ids)) != len(ids):
        return
    faces.append(ids)
    face_data.append((mat, float(detail), float(finish), bool(smooth)))


def bridge(a, b, mat=SHELL, detail=0.5, finish=PAINT, smooth=True):
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), mat, detail, finish, smooth)


def loft(rings, mat=SHELL, detail=0.5, finish=PAINT,
         closed=False, smooth=True):
    ids = [[vertex(p) for p in ring] for ring in rings]
    for a, b in zip(ids, ids[1:]):
        bridge(a, b, mat, detail, finish, smooth)
    if closed:
        bridge(ids[-1], ids[0], mat, detail, finish, smooth)
    else:
        face(ids[0][::-1], mat, detail, finish, False)
        face(ids[-1], mat, detail, finish, False)
    return ids


def tri_count():
    return sum(len(f) - 2 for f in faces)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def interp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * ((x - x0) / (x1 - x0))
    return table[-1][1]


def roundrect(w, h, r, steps=1):
    result = []
    r = min(r, w * 0.49, h * 0.49)
    for cx, cy, start in (
        (w / 2 - r, -h / 2 + r, -PI / 2),
        (w / 2 - r, h / 2 - r, 0.0),
        (-w / 2 + r, h / 2 - r, PI / 2),
        (-w / 2 + r, -h / 2 + r, PI),
    ):
        for j in range(steps + 1):
            a = start + PI * 0.5 * j / steps
            result.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return result


def basis(axis):
    axis = Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.90 else Vector((0, 1, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    return axis, u, v


def turned(center, axis, profile, sides=12, mat=SHELL,
           detail=0.5, finish=STEEL, hollow=False, phase=0.0):
    c = Vector(center)
    axis, u, v = basis(axis)
    directions = [
        u * math.cos(phase + TAU * i / sides) +
        v * math.sin(phase + TAU * i / sides)
        for i in range(sides)
    ]
    rings = [
        [c + axis * d + direction * r for direction in directions]
        for d, r in profile
    ]
    return loft(rings, mat, detail, finish, hollow, True)


def cylinder(a, b, r, sides=10, mat=SHELL,
             detail=0.5, finish=STEEL, bevel=0.0):
    a = Vector(a)
    b = Vector(b)
    d = b - a
    length = d.length
    if length < 0.0001:
        return
    bevel = min(bevel, r * 0.45, length * 0.22)
    if bevel > 0:
        profile = [
            (0, r - bevel),
            (bevel, r),
            (length - bevel, r),
            (length, r - bevel),
        ]
    else:
        profile = [(0, r), (length, r)]
    return turned(a, d, profile, sides, mat, detail, finish)


def section_prism(points, direction, mat=SHELL,
                  detail=0.5, finish=PAINT):
    delta = Vector(direction)
    loft([points, [Vector(p) + delta for p in points]],
         mat, detail, finish, False, False)


def box(center, size, mat=SHELL, detail=0.5, finish=PAINT):
    x, y, z = center
    a, b, c = (t * 0.5 for t in size)
    points = [
        (x - a, y - b, z - c),
        (x + a, y - b, z - c),
        (x + a, y + b, z - c),
        (x - a, y + b, z - c),
    ]
    section_prism(points, (0, 0, 2 * c), mat, detail, finish)


def plate_x(x0, x1, y, z, width, height, radius,
            mat=SHELL, detail=0.5, finish=PATCH, steps=1):
    outline = roundrect(width, height, radius, steps)
    loft([[(x, y + u, z + v) for u, v in outline]
          for x in (x0, x1)], mat, detail, finish, False, False)


# Fair waterlines through the supplied half-breadths.
breadths = [
    (0.04, 3.970), (0.16, 4.050), (0.38, 4.168),
    (0.70, 4.297), (1.00, 4.390), (1.30, 4.453),
    (1.65, 4.488), (2.04, 4.500), (24.30, 4.500),
    (25.48, 4.499), (26.00, 4.493), (26.50, 4.482),
    (27.04, 4.460), (27.39, 4.433), (27.75, 4.396),
    (28.25, 4.339), (28.75, 4.260), (29.04, 4.200),
    (29.50, 4.105), (30.00, 3.982), (30.25, 3.904),
    (30.50, 3.810), (30.75, 3.690), (31.04, 3.570),
    (31.25, 3.426), (31.50, 3.256), (31.75, 3.060),
    (32.00, 2.853), (32.25, 2.630), (32.54, 2.350),
    (32.75, 2.088), (33.00, 1.759), (33.25, 1.390),
    (33.54, 0.910), (33.75, 0.510), (33.96, 0.078),
    (34.00, 0.0),
]


def breadth(s):
    return interp(breadths, s)


def side_normal(s, sign):
    slope = (breadth(s + 0.055) - breadth(s - 0.055)) / 0.110
    if s < 0.095:
        slope = 0.64
    if s > 33.90:
        slope = -2.04
    return Vector((sign, slope, 0)).normalized()


def edgepoint(sign, s, offset, z):
    n = side_normal(s, sign)
    if s > 33.90 and offset < -0.12:
        return Vector((sign * (breadth(s) + offset * 0.24),
                       -s - offset * 1.04, z))
    return Vector((sign * breadth(s), -s, z)) + n * offset


# Lower shell. Each end closes across the moulded section, including
# the sloping inner skin and the return under the deck-edge flat.
stations = [
    0.04, 0.16, 0.38, 0.70, 1.00, 1.30, 1.65, 2.04
]
stations += [round(2.45 + 1.15 * i, 4) for i in range(21)]
stations += [
    25.99, 26.50, 27.04, 27.75, 28.25, 29.04, 29.50,
    30.00, 30.50, 31.04, 31.50, 32.00, 32.25, 32.54,
    32.75, 33.00, 33.25, 33.54, 33.75, 33.96,
]
stations = sorted(set(stations))

# Half beam, height, stem setback, underwater fairing at the forefoot.
outer_profile = [
    (0.000, -3.820, 1.220, 1.000),
    (0.360, -3.817, 1.205, 0.790),
    (2.060, -3.708, 1.080, 0.740),
    (3.150, -3.568, 0.970, 0.730),
    (3.740, -3.400, 0.830, 0.763),
    (4.082, -3.225, 0.740, 0.820),
    (4.307, -3.018, 0.640, 0.864),
    (4.430, -2.800, 0.560, 0.887),
    (4.460, -2.200, 0.420, 0.935),
    (4.510, -1.600, 0.075, 0.993),
    (4.490, -1.060, 0.060, 0.987),
    (4.500, -0.400, 0.015, 0.998),
    (4.500,  0.000, 0.000, 1.000),
]

inner_profile = [
    (4.284,  0.000, 0.000, 1.000),
    (4.284, -0.052, 0.000, 1.000),
    (4.423, -0.100, 0.000, 1.000),
    (4.425, -1.575, 0.075, 0.987),
    (4.348, -2.742, 0.540, 0.882),
    (4.212, -2.968, 0.630, 0.852),
    (3.970, -3.154, 0.710, 0.800),
    (3.550, -3.326, 0.820, 0.750),
    (2.970, -3.456, 0.930, 0.714),
    (1.962, -3.606, 1.050, 0.718),
    (0.000, -3.718, 1.180, 1.000),
]

profile = outer_profile + inner_profile
n_outer = len(outer_profile)


def hull_section(s, sign):
    result = []
    stern = 1.0 - smoothstep(0.04, 2.04, s)
    fore = smoothstep(30.70, 32.54, s)
    rake = clamp((s - 32.25) / (33.96 - 32.25))
    w = breadth(s)
    for k, (beam, z, setback, pinch) in enumerate(profile):
        inner = k >= n_outer
        frac = beam / 4.50
        x = w * frac
        if s < 2.04:
            x += stern * max(0.0, (beam - 3.65) / 0.86) * (
                -0.136 * smoothstep(2.15, 2.80, -z)
            )
        x *= 1.0 + (pinch - 1.0) * fore
        zz = z + 0.33 * stern * smoothstep(2.24, 3.82, -z)
        ss = s - setback * rake

        if 1.65 < s < 25.99 and k in (8, 9, 10, 11):
            frame_phase = (s - 1.30) * PI / 1.15
            x -= 0.0045 * math.sin(frame_phase * 0.5) ** 2

        if inner:
            ii = k - n_outer
            aft_return = 0.215 if ii < 2 else 0.077
            ss += aft_return * (1.0 - smoothstep(0.04, 0.70, s))
            stem_return = 0.210 if ii < 2 else 0.115
            ss -= stem_return * smoothstep(32.54, 33.96, s)
            if s > 30.5:
                x = max(0.0, x - 0.024 * smoothstep(30.5, 33.96, s))
            if ii < 2:
                x = max(0.025, w - 0.216 * abs(side_normal(s, sign).x))
                if s > 33.9:
                    x = 0.026
            if beam == 0:
                x = 0.0
        if beam == 0:
            x = 0.0
        result.append((sign * x, -ss, zz))
    return result


hull_rows = []
for s in stations:
    positive = hull_section(s, 1)
    negative = hull_section(s, -1)
    right = [vertex(p) for p in positive]
    left = [right[0]]
    left += [vertex(p) for p in negative[1:-1]]
    left += [right[-1]]
    hull_rows.append((right, left))

for i in range(len(hull_rows) - 1):
    for side in range(2):
        a = hull_rows[i][side]
        b = hull_rows[i + 1][side]
        for k in range(len(profile) - 1):
            if k < 7:
                settings = (SHELL, 0.18, PAINT, True)
            elif k < 10:
                settings = (SHELL, 0.30, PAINT, True)
            elif k < 12:
                settings = (SHELL, 0.53, PAINT, True)
            elif k == 12:
                settings = (DECK, 1.0, WALK, False)
            elif k <= 14:
                settings = (DECK, 0.90, PAINT, False)
            else:
                settings = (DECK, 0.20, RECESS, True)
            face((a[k], a[k + 1], b[k + 1], b[k]), *settings)

for end in (0, -1):
    pos, neg = hull_rows[end]
    for k in range(len(profile) - 1):
        q = [pos[k], pos[k + 1], neg[k + 1], neg[k]]
        q = list(dict.fromkeys(q))
        if k == 12:
            settings = (DECK, 1.0, WALK, False)
        elif k > 12:
            settings = (DECK, 0.24, RECESS, False)
        else:
            settings = (SHELL, 0.46 if k >= 9 else 0.22, PAINT, False)
        face(q, *settings)


# Keel shoe and the deep welded stern skeg.
def longitudinal_plate(outline, half_width, finish=KEEL):
    p = [(-half_width, -s, z) for s, z in outline]
    section_prism(p, (half_width * 2, 0, 0),
                  SHELL, 0.18, finish)


longitudinal_plate([
    (0.16, -3.395), (0.70, -3.453), (1.42, -3.655),
    (2.04, -3.755), (30.68, -3.755), (32.68, -3.735),
    (32.77, -3.810), (32.55, -3.895), (2.03, -3.895),
    (1.31, -3.801), (0.40, -3.551),
], 0.115)

longitudinal_plate([
    (0.52, -3.498), (1.58, -3.701), (2.60, -3.780),
    (11.60, -3.780), (10.32, -3.921), (6.15, -4.064),
    (2.32, -4.170), (0.88, -4.142), (0.57, -3.966),
], 0.073)

longitudinal_plate([
    (0.72, -4.046), (2.20, -4.106), (6.08, -4.013),
    (10.38, -3.879), (10.04, -3.960), (6.15, -4.114),
    (2.25, -4.216), (0.88, -4.187),
], 0.122)

# Rolled stem bar following the forefoot.
stem_path = [
    (32.60, -3.810), (32.83, -3.700), (33.15, -3.385),
    (33.40, -2.790), (33.55, -2.180), (33.89, -1.590),
    (33.90, -1.060), (33.95, -0.400), (33.96, 0.015),
    (33.96, 2.380),
]
stem_rings = []
for i, (s, z) in enumerate(stem_path):
    before = stem_path[max(0, i - 1)]
    after = stem_path[min(len(stem_path) - 1, i + 1)]
    tangent = Vector((0, -(after[0] - before[0]), after[1] - before[1])).normalized()
    normal = Vector((0, -tangent.z, tangent.y))
    c = Vector((0, -s, z))
    stem_rings.append([
        c + Vector((0.090 * math.cos(TAU * k / 8), 0, 0)) +
        normal * (0.038 * math.sin(TAU * k / 8))
        for k in range(8)
    ])
loft(stem_rings, SHELL, 0.35, RUB)


# Continuous half-round guard sections.
def guard_profile(depth, height):
    return [
        (-0.031, -height * 0.41),
        (depth * 0.22, -height * 0.50),
        (depth * 0.70, -height * 0.42),
        (depth * 0.94, -height * 0.25),
        (depth, 0.0),
        (depth * 0.94, height * 0.25),
        (depth * 0.70, height * 0.42),
        (depth * 0.22, height * 0.50),
        (-0.031, height * 0.41),
    ]


def edge_sweep(samples, profile2, zfunc, mat=SHELL, detail=0.6,
               finish=RUB, base_offset=0.0):
    path = [(1, s) for s in samples] + [(-1, s) for s in reversed(samples)]
    rings = []
    for sign, s in path:
        ring = [
            edgepoint(sign, s, base_offset + o, zfunc(s) + dz)
            for o, dz in profile2
        ]
        rings.append(ring)
    loft(rings, mat, detail, finish)


guard_stations = [
    0.04, 0.16, 0.38, 0.70, 1.00, 1.30, 1.65, 2.04,
    8.20, 15.10, 21.90, 24.30, 25.99, 26.50, 27.04,
    27.75, 28.25, 29.04, 29.50, 30.00, 30.50, 31.04,
    31.50, 32.00, 32.54, 33.00, 33.25, 33.54, 33.75, 33.96,
]

edge_sweep(guard_stations, guard_profile(0.086, 0.160),
           lambda s: -0.030, SHELL, 0.94, RUB)

edge_sweep(guard_stations, guard_profile(0.067, 0.120),
           lambda s: -1.370, SHELL, 0.40, RUB, -0.004)

small_guard = [
    (-0.018, -0.023), (0.016, -0.030), (0.035, -0.018),
    (0.039, 0.0), (0.035, 0.018), (0.016, 0.030),
    (-0.018, 0.023),
]
edge_sweep(guard_stations, small_guard,
           lambda s: -1.560, SHELL, 0.30, RUB, 0.004)

for z, d, h in ((-0.03, 0.086, 0.16), (-1.37, 0.067, 0.12)):
    p = guard_profile(d, h)
    loft([[(x, -0.04 + o, z + dz) for o, dz in p]
          for x in (-3.993, 3.993)], SHELL, 0.60, RUB)


# Forecastle side plating with through-bored hawse pipes.
hawse_centers = [27.39, 28.25, 29.15]
hawse_ranges = [(c - 0.331, c + 0.331) for c in hawse_centers]
fore_samples = [
    26.50, 26.80, 27.90, 28.64, 29.70, 30.00, 30.25,
    30.50, 30.75, 31.04, 31.50, 31.75, 32.00, 32.25,
    32.54, 32.75, 33.00, 33.25, 33.54, 33.75, 33.96,
]
for a, b in hawse_ranges:
    fore_samples += [a, b]
fore_samples = sorted(set(
    s for s in fore_samples
    if not any(a + 0.0001 < s < b - 0.0001 for a, b in hawse_ranges)
))

# Outer plate, deck-edge flat, underside return and inner plating.
wall_section = [
    (0.007, -0.035),
    (0.007, 1.205),
    (0.007, 1.875),
    (0.007, 2.380),
    (-0.221, 2.380),
    (-0.221, 2.329),
    (-0.054, 2.314),
    (-0.054, 1.875),
    (-0.054, 1.205),
    (-0.054, -0.035),
]

wall_paths = [(1, s) for s in fore_samples] + [
    (-1, s) for s in reversed(fore_samples)
]
wall_rings = []
for sign, s in wall_paths:
    wall_rings.append([
        vertex(edgepoint(sign, s, d, z)) for d, z in wall_section
    ])


def is_hawse_interval(a, b):
    low, high = sorted((a, b))
    return any(abs(low - u) < 0.0001 and abs(high - v) < 0.0001
               for u, v in hawse_ranges)


def rectangle_to_circle(corners, circle, mat, detail, finish):
    n = len(circle)
    quarter = n // 4
    half = quarter // 2
    for i in range(4):
        a = corners[i]
        b = corners[(i + 1) % 4]
        start = i * quarter
        for j in range(quarter):
            outer = a if j < half else b
            face((outer, circle[(start + j) % n],
                  circle[(start + j + 1) % n]),
                 mat, detail, finish, False)
        face((a, b, circle[(start + half) % n]),
             mat, detail, finish, False)


def make_hawse(sign, sa, sb, ra, rb):
    if sa > sb:
        sa, sb = sb, sa
        ra, rb = rb, ra

    outer_corners = [ra[1], rb[1], rb[2], ra[2]]
    inner_corners = [ra[8], rb[8], rb[7], ra[7]]
    c = (sa + sb) * 0.5
    n = 20
    normal = side_normal(c, sign)

    def skin_point(u, z, inner=False):
        t = (u - sa) / (sb - sa)
        d = -0.054 if inner else 0.007
        return edgepoint(sign, sa, d, z).lerp(
            edgepoint(sign, sb, d, z), t
        )

    # The rolled collar, barrel and inboard lip share the plate boundary.
    profiles = [
        (0.264, 0.000, False),
        (0.255, 0.030, False),
        (0.245, 0.065, False),
        (0.225, 0.088, False),
        (0.197, 0.092, False),
        (0.179, 0.078, False),
        (0.165, 0.045, False),
        (0.163, -0.023, True),
        (0.178, -0.045, True),
        (0.209, -0.046, True),
        (0.226, -0.027, True),
        (0.236, 0.000, True),
    ]
    rings = []
    for radius, off, inside in profiles:
        ring = []
        for j in range(n):
            a = -0.75 * PI + TAU * j / n
            u = c + radius * math.cos(a)
            z = 1.54 + radius * math.sin(a)
            ring.append(vertex(skin_point(u, z, inside) + normal * off))
        rings.append(ring)

    rectangle_to_circle(outer_corners, rings[0], SHELL, 0.67, PAINT)
    rectangle_to_circle(inner_corners, rings[-1], DECK, 0.82, PAINT)
    for j in range(len(rings) - 1):
        if j in (5, 6, 7):
            bridge(rings[j], rings[j + 1], SHELL, 0.75, RECESS)
        elif j >= 8:
            bridge(rings[j], rings[j + 1], DECK, 0.93, RUB)
        else:
            bridge(rings[j], rings[j + 1], SHELL, 0.83, RUB)

    for j in range(4):
        a = PI * 0.25 + j * PI * 0.5
        p = skin_point(c + 0.231 * math.cos(a),
                       1.54 + 0.231 * math.sin(a))
        turned(p, normal, [(0.056, 0.017), (0.080, 0.017),
                           (0.084, 0.014)],
               6, SHELL, 0.80, STEEL, False, PI / 6)


for i in range(len(wall_rings) - 1):
    a, b = wall_rings[i], wall_rings[i + 1]
    sign, sa = wall_paths[i]
    sign_b, sb = wall_paths[i + 1]
    hole = sign == sign_b and is_hawse_interval(sa, sb)
    for j in range(len(wall_section)):
        k = (j + 1) % len(wall_section)
        if hole and j in (1, 7):
            continue
        if j <= 2:
            prop = (SHELL, 0.62, PAINT, True)
        elif j == 3:
            prop = (DECK, 1.0, WALK, False)
        elif j in (4, 5):
            prop = (DECK, 0.90, PAINT, False)
        else:
            prop = (DECK, 0.72, PAINT, True)
        face((a[j], a[k], b[k], b[j]), *prop)
    if hole:
        make_hawse(sign, sa, sb, a, b)

face(wall_rings[0][::-1], DECK, 0.88, PAINT, False)
face(wall_rings[-1], DECK, 0.88, PAINT, False)

fore_rail_samples = [
    26.50, 27.25, 28.00, 28.75, 29.50, 30.25, 30.75,
    31.00, 31.50, 31.75, 32.00, 32.50, 32.75, 33.00,
    33.25, 33.54, 33.75, 33.96,
]

edge_sweep(fore_rail_samples, guard_profile(0.075, 0.140),
           lambda s: 2.320, SHELL, 0.90, RUB)

sheer_table = [
    (26.50, 2.980), (27.25, 2.980), (28.00, 3.000),
    (28.75, 3.030), (29.50, 3.070), (30.25, 3.130),
    (31.00, 3.190), (31.75, 3.270), (32.50, 3.370),
    (33.25, 3.470), (34.00, 3.580),
]


def rail_center(s):
    return interp(sheer_table, s)


def low_rail(s):
    return rail_center(s) - 0.330


def high_rail(s):
    return rail_center(s) + 0.300


# The solid lower bulwark follows the rising sheer.
coaming_rings = []
for sign, s in [(1, t) for t in fore_rail_samples] + [
        (-1, t) for t in reversed(fore_rail_samples)]:
    z = low_rail(s)
    coaming_rings.append([
        edgepoint(sign, s, 0.006, 2.355),
        edgepoint(sign, s, 0.006, z + 0.012),
        edgepoint(sign, s, -0.034, z + 0.012),
        edgepoint(sign, s, -0.034, 2.355),
    ])

coaming_ids = [[vertex(p) for p in row] for row in coaming_rings]
for a, b in zip(coaming_ids, coaming_ids[1:]):
    for j in range(4):
        k = (j + 1) % 4
        face((a[j], a[k], b[k], b[j]),
             SHELL if j == 0 else DECK, 0.96, PAINT, j in (0, 2))
face(coaming_ids[0], DECK, 1.0, PAINT, False)
face(coaming_ids[-1], DECK, 1.0, PAINT, False)

lower_rail_profile = [
    (-0.066, -0.040), (-0.045, -0.066), (0.024, -0.070),
    (0.060, -0.050), (0.072, 0.000), (0.060, 0.050),
    (0.022, 0.070), (-0.046, 0.066), (-0.066, 0.038),
]

upper_rail_profile = [
    (-0.074, -0.031), (-0.060, -0.057), (-0.033, -0.073),
    (0.026, -0.075), (0.056, -0.060), (0.073, -0.033),
    (0.078, 0.000), (0.071, 0.033), (0.051, 0.061),
    (0.023, 0.076), (-0.027, 0.076), (-0.055, 0.060),
    (-0.072, 0.033), (-0.078, 0.000),
]

edge_sweep(fore_rail_samples, lower_rail_profile,
           low_rail, SHELL, 1.0, RUB)
edge_sweep(fore_rail_samples, upper_rail_profile,
           high_rail, SHELL, 1.0, CAP)

# Short vertical rail standards and welded triangular inboard knees.
standard_stations = [26.50, 27.25, 28.00, 28.75, 29.50,
                     30.25, 31.00, 31.75, 32.50, 33.25]

for sign in (-1, 1):
    for s in standard_stations:
        middle = rail_center(s)
        p = edgepoint(sign, s, -0.003, middle)
        turned(p, (0, 0, 1), [
            (-0.355, 0.026), (-0.282, 0.026),
            (0.261, 0.024), (0.353, 0.024),
        ], 8, SHELL, 1.0, CAP)

        turned(p, (0, 0, 1), [
            (-0.290, 0.041), (-0.261, 0.041),
            (-0.250, 0.031),
        ], 8, SHELL, 1.0, RUB)

        n = side_normal(s, sign)
        along = Vector((-n.y, n.x, 0))
        base = edgepoint(sign, s, -0.022, 2.372)
        h = low_rail(s) - 2.379
        knee = [
            base - along * 0.015,
            base - n * 0.172 - along * 0.015,
            base - n * 0.172 - along * 0.015 + Vector((0, 0, 0.046)),
            base - n * 0.042 - along * 0.015 + Vector((0, 0, h * 0.89)),
            base - along * 0.015 + Vector((0, 0, h + 0.012)),
        ]
        section_prism(knee, along * 0.030, DECK, 1.0, BRACKET)

        foot = [
            base + along * 0.058 - n * 0.006,
            base - along * 0.058 - n * 0.006,
            base - along * 0.058 - n * 0.185,
            base + along * 0.058 - n * 0.185,
        ]
        section_prism(foot, (0, 0, 0.023), DECK, 1.0, PATCH)

# Centreline standard at the stem.
cylinder((0, -33.977, 3.218), (0, -33.977, 3.923),
         0.026, 10, SHELL, 1.0, CAP)


# Heavy transom corner rubbing posts.
for x in (-3.21, 3.33):
    turned((x, 0.04, -0.73), (0, 0, 1), [
        (-0.775, 0.094), (-0.752, 0.120),
        (-0.704, 0.125), (0.710, 0.125),
        (0.754, 0.121), (0.775, 0.099),
    ], 12, SHELL, 0.65, RUB)
    for z in (-1.283, -0.143):
        box((x, -0.013, z), (0.258, 0.084, 0.128),
            SHELL, 0.61, PATCH)


# Freeing-port castings. The waist between these units remains open.
port_locations = {
    1: [3.45, 7.86, 12.57, 17.03, 22.30, 25.06],
    -1: [3.45, 7.86, 12.57, 17.03, 25.06],
}


def freeing_port(sign, s):
    y = -s
    z = 0.36
    outer = roundrect(0.800, 0.290, 0.041, 1)
    inner = roundrect(0.620, 0.199, 0.036, 1)

    def contour(x, shape):
        return [vertex((sign * x, y + u, z + v)) for u, v in shape]

    a = contour(4.491, outer)
    b = contour(4.567, outer)
    c = contour(4.573, inner)
    d = contour(4.491, inner)
    bridge(a, b, SHELL, 1.0, RUB, False)
    bridge(b, c, SHELL, 1.0, PATCH, False)
    bridge(c, d, SHELL, 0.97, RECESS, False)
    bridge(d, a, DECK, 1.0, PAINT, False)

    # Hinged flap with a small, irregular outward set.
    angle = random.uniform(0.056, 0.124)
    flap_shape = roundrect(0.592, 0.183, 0.023, 1)
    flap_rings = []
    for dx in (-0.010, 0.010):
        flap_rings.append([
            (sign * (4.569 + dx + (0.090 - v) * math.sin(angle)),
             y + u, z + 0.001 + v * math.cos(angle))
            for u, v in flap_shape
        ])
    loft(flap_rings, SHELL, 1.0, PATCH, False, False)

    # Bottom rolled stiffener.
    cylinder((sign * 4.587, y - 0.287, 0.261),
             (sign * 4.587, y + 0.287, 0.261),
             0.034, 8, SHELL, 1.0, RUB)

    for side in (-1, 1):
        yy = y + side * 0.218
        cylinder((sign * 4.580, yy - 0.049, 0.457),
                 (sign * 4.580, yy + 0.049, 0.457),
                 0.025, 8, SHELL, 1.0, STEEL)

        box((sign * 4.567, yy, 0.422),
            (0.035, 0.052, 0.086), SHELL, 1.0, RUB)

        # Narrow welded end cheeks support the frame over the deck edge.
        yy = y + side * 0.352
        cheek = [
            (sign * 4.545, yy - 0.016, 0.018),
            (sign * 4.403, yy - 0.016, 0.018),
            (sign * 4.403, yy - 0.016, 0.062),
            (sign * 4.496, yy - 0.016, 0.260),
            (sign * 4.545, yy - 0.016, 0.270),
        ]
        section_prism(cheek, (0, 0.032, 0), DECK, 1.0, BRACKET)
        box((sign * 4.471, yy, 0.013),
            (0.166, 0.091, 0.026), DECK, 1.0, PATCH)

        turned((sign * 4.565, y + side * 0.353, 0.365),
               (sign, 0, 0), [(0.0, 0.017), (0.015, 0.017)],
               6, SHELL, 1.0, STEEL)


for sign, locations in port_locations.items():
    for location in locations:
        freeing_port(sign, location)


# Paired steel tire-hanger posts, welded deck pads and captive tire
# fenders at the original working-side positions.
fender_positions = [
    (2.16, -0.63, 0.190, 0.980),
    (10.52, -0.74, 0.140, 1.080),
    (15.45, -0.49, 0.260, 0.840),
    (23.65, -0.71, 0.150, 1.050),
]

for sign in (-1, 1):
    for s, tire_z, post_z, post_h in fender_positions:
        for offset in (-0.30, 0.30):
            yy = -(s + offset)
            x = sign * 4.566
            z0, z1 = post_z - post_h * 0.5, post_z + post_h * 0.5

            turned((x, yy, 0), (0, 0, 1), [
                (z0, 0.112), (z0 + 0.025, 0.133),
                (z0 + 0.070, 0.136), (z1 - 0.068, 0.136),
                (z1 - 0.037, 0.148), (z1 - 0.014, 0.143),
                (z1, 0.119),
            ], 12, SHELL, 0.96, RUB)

            # The inboard heel is tied into the sheer strake.
            plate_x(sign * 4.474, sign * 4.508,
                    yy, -0.215, 0.355, 0.540, 0.044,
                    SHELL, 0.72, PATCH)

            turned((x, yy, 0), (0, 0, 1), [
                (-0.029, 0.147), (0.009, 0.151),
                (0.034, 0.143),
            ], 10, SHELL, 1.0, PATCH)

            # Closed keeper at the lower end of each hanger.
            keeper_z = tire_z + 0.345
            cylinder((sign * 4.554, yy, keeper_z),
                     (sign * 4.748, yy, keeper_z),
                     0.044, 8, SHELL, 0.67, STEEL)

            turned((sign * 4.737, yy, keeper_z), (sign, 0, 0),
                   [(0.0, 0.059), (0.019, 0.059),
                    (0.026, 0.049)],
                   8, SHELL, 0.72, RUB)

        # Lower chafe doubler below each pair, inset behind the tire.
        plate_x(sign * 4.476, sign * 4.516,
                -s, tire_z, 1.144, 0.858, 0.150,
                SHELL, 0.50, PATCH, 2)


# Unbroken bilge reinforcement, ending in tapered fish-tail plates.
for sign in (-1, 1):
    samples = [
        (2.20, 0.012), (2.80, 0.071), (5.20, 0.095),
        (13.00, 0.095), (21.00, 0.095), (24.70, 0.065),
        (25.60, 0.012),
    ]
    rings = []
    for s, extent in samples:
        centre = Vector((sign * 4.287, -s, -3.025))
        n = Vector((sign * 0.72, 0, -0.694)).normalized()
        cross = Vector((sign * 0.694, 0, 0.72)).normalized()
        rings.append([
            centre - n * 0.030 - cross * 0.028,
            centre + n * extent - cross * 0.023,
            centre + n * (extent + 0.012),
            centre + n * extent + cross * 0.023,
            centre - n * 0.030 + cross * 0.028,
        ])
    loft(rings, SHELL, 0.23, KEEL)


# Allocate the remaining silhouette budget to the rounded fenders.
# The open centre and both tyre beads are fully modelled.
tire_profile = [
    (-0.145, 0.365),
    (-0.150, 0.392),
    (-0.147, 0.430),
    (-0.124, 0.476),
    (-0.093, 0.503),
    (-0.064, 0.514),
    (0.058, 0.515),
    (0.091, 0.505),
    (0.126, 0.478),
    (0.145, 0.448),
    (0.150, 0.406),
    (0.147, 0.373),
    (0.135, 0.355),
    (0.110, 0.349),
    (-0.111, 0.349),
    (-0.135, 0.354),
]

remaining = 29920 - tri_count()
tire_steps = min(52, remaining // (2 * len(tire_profile) * 8))
if tire_steps < 18:
    tire_profile = [tire_profile[i] for i in
                    (0, 2, 3, 5, 6, 8, 10, 12, 13, 14, 15)]
    tire_steps = remaining // (2 * len(tire_profile) * 8)

if tire_steps < 12:
    raise RuntimeError("Insufficient hull triangle budget")

for sign in (-1, 1):
    for s, z, post_z, post_h in fender_positions:
        # Small independent variations in compression and orientation.
        lean = random.uniform(-0.025, 0.025)
        yaw = random.uniform(-0.016, 0.016)
        axis = Vector((sign, yaw, lean)).normalized()
        c = Vector((sign * 4.654, -s, z))
        ax, u, v = basis(axis)
        start = random.uniform(0, PI)
        tire_rings = []
        for d, radius in tire_profile:
            ring = []
            for j in range(tire_steps):
                angle = start + TAU * j / tire_steps
                radial = u * math.cos(angle) + v * math.sin(angle)
                flatten = 1.0 - 0.009 * max(0, -radial.z) ** 5
                ring.append(c + ax * d + radial * (radius * flatten))
            tire_rings.append(ring)
        loft(tire_rings, SHELL, 0.78, RUBBER, True, True)


# Shading helpers. Both materials use the same vessel-space construction
# datum, so waterline and accumulated dirt continue across all fittings.
def create_material(name, deck=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (
        (0.16, 0.185, 0.19, 1.0) if deck
        else (0.022, 0.032, 0.038, 1.0)
    )

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()
    layout = {}

    def node(kind, label=""):
        n = nodes.new(kind)
        if label:
            n.label = label
        return n

    def assign(inp, value):
        if isinstance(value, (int, float)):
            inp.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            inp.default_value = value
        else:
            links.new(value, inp)

    def calc(op, a, b=None, label=""):
        n = node("ShaderNodeMath", label)
        n.operation = op
        assign(n.inputs[0], a)
        if b is not None:
            assign(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b):
        return calc('ADD', a, b)

    def sub(a, b):
        return calc('SUBTRACT', a, b)

    def mul(a, b):
        return calc('MULTIPLY', a, b)

    def absolute(a):
        return calc('ABSOLUTE', a)

    def minimum(a, b):
        return calc('MINIMUM', a, b)

    def maximum(a, b):
        return calc('MAXIMUM', a, b)

    def sat(a):
        return minimum(1.0, maximum(0.0, a))

    def inv(a):
        return sub(1.0, a)

    def math_mix(t, a, b):
        return add(a, mul(t, sub(b, a)))

    def remap(a, lo, hi, label=""):
        n = node("ShaderNodeMapRange", label)
        n.clamp = True
        n.interpolation_type = 'SMOOTHERSTEP'
        assign(n.inputs[0], a)
        assign(n.inputs[1], lo)
        assign(n.inputs[2], hi)
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def window(a, lo, hi, softness):
        return mul(remap(a, lo - softness, lo + softness),
                   inv(remap(a, hi - softness, hi + softness)))

    def band(a, centre, radius, soft):
        return inv(remap(absolute(sub(a, centre)),
                         radius, radius + soft))

    def color_mix(t, a, b, label=""):
        n = node("ShaderNodeMixRGB", label)
        n.blend_type = 'MIX'
        assign(n.inputs[0], t)
        assign(n.inputs[1], a)
        assign(n.inputs[2], b)
        return n.outputs[0]

    def color_multiply(a, b, f=1.0):
        n = node("ShaderNodeMixRGB")
        n.blend_type = 'MULTIPLY'
        assign(n.inputs[0], f)
        assign(n.inputs[1], a)
        assign(n.inputs[2], b)
        return n.outputs[0]

    def vector_scale(v, scales):
        n = node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        assign(n.inputs[0], v)
        n.inputs[1].default_value = scales
        return n.outputs[0]

    def vector_offset(v, offset):
        n = node("ShaderNodeVectorMath")
        n.operation = 'ADD'
        assign(n.inputs[0], v)
        n.inputs[1].default_value = offset
        return n.outputs[0]

    def noise(v, scale, detail=4.0, roughness=0.65,
              distortion=0.0, label=""):
        n = node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        assign(n.inputs['Vector'], v)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = roughness
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def finish_mask(value):
        return calc('COMPARE', finish_socket, value)

    def rgba(r, g, b):
        return (r, g, b, 1.0)

    tex = node("ShaderNodeTexCoord", "Vessel space in metres")
    obj = tex.outputs['Object']
    separate = node("ShaderNodeSeparateXYZ")
    assign(separate.inputs[0], obj)
    x, y, z = separate.outputs[0], separate.outputs[1], separate.outputs[2]
    s = mul(y, -1.0)
    ax = absolute(x)

    attributes = node("ShaderNodeAttribute", "Fabrication finish")
    attributes.attribute_name = "finish"
    finish_socket = attributes.outputs['Fac']

    def typed(value):
        return inv(remap(absolute(sub(finish_socket, value)), 0.04, 0.36))

    rub = typed(RUB)
    cap = typed(CAP)
    metal_part = typed(STEEL)
    rubber = typed(RUBBER)
    recess = typed(RECESS)
    patch = typed(PATCH)
    walking = typed(WALK)
    bracket = typed(BRACKET)
    keel = typed(KEEL)
    exposed = maximum(rub, cap)
    painted_plate = maximum(typed(PAINT), patch)

    geometry = node("ShaderNodeNewGeometry")
    separate_n = node("ShaderNodeSeparateXYZ")
    assign(separate_n.inputs[0], geometry.outputs['Normal'])
    nx = absolute(separate_n.outputs[0])
    nz = separate_n.outputs[2]
    upper = remap(nz, 0.20, 0.92)

    # Distinct, non-symmetric scales of repair, chalk, pitting and salt.
    macro = noise(obj, 0.34, 5.2, 0.68, 0.23, "Old paint and repair fields")
    cloud = noise(vector_offset(obj, (3.83, -16.2, 7.14)),
                  1.57, 5.0, 0.69, 0.34, "Uneven chalking")
    decay = noise(vector_offset(obj, (-7.2, 2.63, 0.52)),
                  6.8, 4.5, 0.72, 0.22, "Breakup of corrosion")
    grain = noise(obj, 38.0, 3.4, 0.72, 0.11, "Paint and scale")
    fine = noise(vector_offset(obj, (0.31, -0.13, 0.84)),
                 126.0, 2.4, 0.63, 0.08, "Fine grit")
    runoff = noise(vector_scale(obj, (5.3, 5.3, 0.34)),
                   2.25, 4.8, 0.65, 0.23, "Gravity streaks")
    thin_runs = noise(vector_scale(obj, (21.0, 21.0, 0.75)),
                      1.60, 3.3, 0.67, 0.13, "Rust rivulets")
    scuff_noise = noise(vector_scale(obj, (7.5, 0.68, 31.0)),
                        2.1, 4.0, 0.69, 0.10, "Pot chafe")
    boot_noise = noise(vector_scale(obj, (1.7, 1.1, 8.0)),
                       3.5, 4.4, 0.72, 0.15, "Marine growth")

    # Staggered plate butts and the slight dish between transverse frames.
    def periodic_distance(v, spacing):
        f = calc('FRACT', mul(v, 1.0 / spacing))
        return mul(minimum(f, inv(f)), spacing)

    shifted_z = add(z, mul(sub(grain, 0.5), 0.0038))
    horizontal = minimum(
        minimum(absolute(add(shifted_z, 2.780)),
                absolute(add(shifted_z, 1.575))),
        minimum(absolute(add(shifted_z, 0.174)),
                absolute(sub(shifted_z, 1.018))),
    )
    seam_offset = mul(
        calc('MODULO', calc('FLOOR', mul(add(z, 4.40), 0.80)), 2.0),
        2.30
    )
    along_plate = add(add(s, 1.00), seam_offset)
    butt_distance = periodic_distance(
        add(along_plate, mul(sub(grain, 0.5), 0.003)), 4.60
    )
    seam_distance = minimum(horizontal, butt_distance)
    weld = inv(remap(seam_distance, 0.0020, 0.0094, "Weld crown"))
    weld_halo = inv(remap(seam_distance, 0.009, 0.043))
    plate_gate = mul(painted_plate, inv(upper))
    weld = mul(weld, plate_gate)
    weld_halo = mul(weld_halo, plate_gate)

    frames = calc('COSINE', mul(sub(s, 1.30), TAU / 0.575))
    dish = mul(add(0.5, mul(frames, 0.5)),
               mul(remap(ax, 2.60, 4.25), plate_gate))

    # Clear areas for separately applied port/starboard and stern names.
    bow_name = mul(window(s, 29.64, 32.93, 0.15),
                   window(z, 0.425, 1.985, 0.10))
    stern_name = mul(
        mul(inv(remap(s, 0.08, 0.22)), inv(remap(ax, 2.45, 2.86))),
        window(z, -0.835, -0.105, 0.060)
    )
    decal_area = mul(maximum(bow_name, stern_name), typed(PAINT))
    weather_gate = sub(1.0, mul(decal_area, 0.95))
    weld = mul(weld, inv(decal_area))
    weld_halo = mul(weld_halo, inv(decal_area))
    dish = mul(dish, inv(decal_area))

    if deck:
        base = color_mix(
            macro,
            rgba(0.108, 0.132, 0.139),
            rgba(0.220, 0.239, 0.237),
            "Weathered grey marine enamel"
        )
        walking_base = color_mix(
            cloud, rgba(0.070, 0.088, 0.092),
            rgba(0.152, 0.171, 0.169)
        )
        base = color_mix(walking, base, walking_base)
        base = color_mix(bracket, base,
                         rgba(0.115, 0.142, 0.147))
        base = color_mix(recess, base,
                         rgba(0.035, 0.049, 0.054))
        base = color_mix(patch, base,
                         rgba(0.135, 0.153, 0.151))
        base = color_mix(rub, base,
                         rgba(0.065, 0.086, 0.092))
    else:
        base = color_mix(
            macro, rgba(0.009, 0.016, 0.022),
            rgba(0.031, 0.050, 0.060),
            "Blue-black working hull"
        )
        base = color_mix(mul(patch, 0.77), base,
                         rgba(0.025, 0.039, 0.043))
        base = color_mix(exposed, base,
                         rgba(0.016, 0.025, 0.030))
        base = color_mix(keel, base,
                         rgba(0.055, 0.032, 0.025))

    # Both horizontal paint transitions live entirely in the material.
    level = add(z, add(mul(sub(cloud, 0.5), 0.011),
                       mul(sub(grain, 0.5), 0.005)))
    anti = inv(remap(level, -1.356, -1.338, "Antifouling boundary"))
    boot = window(level, -1.347, -0.817, 0.008)
    submerged = inv(remap(level, -1.27, -0.925))
    water_wear = band(level, -1.060, 0.106, 0.205)

    antifoul_color = color_mix(
        cloud, rgba(0.102, 0.018, 0.012),
        rgba(0.255, 0.052, 0.028),
        "Oxide red antifouling"
    )
    boot_color = color_mix(
        macro, rgba(0.006, 0.013, 0.015),
        rgba(0.019, 0.030, 0.029),
        "Tar-black boot top"
    )
    if not deck:
        base = color_mix(anti, base, antifoul_color)
        base = color_mix(boot, base, boot_color)

    # Plate-to-plate variation from individual steel shell courses.
    plate_id = add(calc('FLOOR', mul(along_plate, 1.0 / 4.60)),
                   mul(calc('FLOOR', mul(add(z, 4.40), 0.80)), 13.37))
    plate_tone = add(0.945, mul(0.055,
                               calc('SINE', mul(plate_id, 18.47))))
    base = color_multiply(base, plate_tone, mul(plate_gate, 0.72))

    paint_variation = add(0.83, mul(cloud, 0.30))
    base = color_multiply(base, paint_variation, weather_gate)
    touch_up = mul(remap(macro, 0.602, 0.657),
                   remap(cloud, 0.43, 0.56))
    touch_up = mul(touch_up, mul(painted_plate, weather_gate))
    base = color_multiply(base, rgba(0.72, 0.79, 0.81),
                          mul(touch_up, 0.62))

    # Irregular rain and rust trails descending from real fittings.
    def nearest(values):
        distance = absolute(sub(s, values[0]))
        for value in values[1:]:
            distance = minimum(distance, absolute(sub(s, value)))
        return distance

    drain_distance = nearest([3.45, 7.86, 12.57, 17.03, 25.06])
    extra_drain = add(absolute(sub(s, 22.30)),
                      mul(inv(remap(x, 0.0, 1.0)), 20.0))
    drain_distance = minimum(drain_distance, extra_drain)
    hanger_distance = nearest([
        1.86, 2.46, 10.22, 10.82, 15.15, 15.75, 23.35, 23.95
    ])
    hawse_distance = nearest(hawse_centers)

    distortion = mul(sub(runoff, 0.5), 0.13)
    hanger_width = add(0.042, mul(inv(remap(z, -1.29, 0.15)), 0.115))
    drips = inv(remap(add(hanger_distance, distortion),
                      0.010, hanger_width))
    drips = mul(drips, window(z, -1.25, 0.105, 0.24))

    drain_drips = mul(
        inv(remap(add(drain_distance, distortion), 0.036, 0.255)),
        window(z, -1.0, 0.295, 0.19)
    )
    hawse_drips = mul(
        inv(remap(add(hawse_distance, distortion), 0.045, 0.217)),
        window(z, -0.079, 1.40, 0.21)
    )
    rail_drips = mul(
        inv(remap(periodic_distance(add(s, 0.50), 0.75), 0.012, 0.087)),
        mul(remap(s, 26.35, 26.68), window(z, 1.87, 3.34, 0.25))
    )
    leaks = maximum(maximum(drips, drain_drips),
                    maximum(hawse_drips, rail_drips))
    leaks = mul(leaks, add(0.23, mul(thin_runs, 0.98)))
    streaks = mul(leaks, remap(runoff, 0.32, 0.658))
    streaks = mul(streaks, weather_gate)

    # Chafe is stronger to starboard and concentrated at working height.
    work_side = add(0.48, mul(inv(remap(x, -1.0, 1.0)), 0.52))
    work_zone = mul(window(s, 1.05, 26.27, 0.67),
                    window(z, -1.02, 0.25, 0.17))
    chafe = mul(mul(work_side, work_zone), remap(nx, 0.48, 0.94))
    chafe = mul(chafe, remap(scuff_noise, 0.523, 0.710))
    chafe = mul(chafe, remap(cloud, 0.322, 0.596))

    # Wear on the high side of guards, hand rails and walked edges.
    polish = mul(cap, add(0.35, mul(upper, 0.65)))
    polish = maximum(polish, mul(rub, mul(upper, 0.76)))
    polish = maximum(polish, mul(walking, 0.84))
    polish = mul(polish, remap(cloud, 0.284, 0.635))

    near_weld = mul(weld_halo, remap(decay, 0.38, 0.68))
    atmospheric = mul(remap(cloud, 0.54, 0.720),
                      remap(decay, 0.485, 0.668))
    edge_rust = mul(maximum(maximum(exposed, bracket), patch),
                    remap(decay, 0.454, 0.691))
    rust_seed = maximum(
        maximum(mul(atmospheric, 0.69), mul(near_weld, 0.76)),
        maximum(mul(edge_rust, 0.77), mul(streaks, 0.9))
    )
    rust_seed = maximum(rust_seed, mul(chafe, 0.68))
    rust_seed = mul(rust_seed, weather_gate)
    rust_seed = mul(rust_seed, sub(1.0, mul(anti, 0.63)))

    rust = remap(add(mul(rust_seed, 0.81),
                     mul(grain, 0.38)), 0.484, 0.739, "Exposed scale")
    rust = mul(rust, inv(rubber))
    rust_light = color_mix(
        decay, rgba(0.109, 0.029, 0.009),
        rgba(0.353, 0.109, 0.028)
    )
    rust_color = color_mix(
        grain, rgba(0.049, 0.014, 0.006), rust_light
    )

    base = color_mix(mul(streaks, 0.47), base,
                     rgba(0.151, 0.044, 0.011),
                     "Rust bleed below fixtures")
    primer = mul(remap(add(rust_seed, mul(fine, 0.29)),
                       0.510, 0.695), inv(rust))
    primer = mul(primer, weather_gate)
    base = color_mix(mul(primer, 0.62), base,
                     rgba(0.184, 0.068, 0.027))
    base = color_mix(rust, base, rust_color)

    scratch = mul(chafe, remap(scuff_noise, 0.592, 0.713))
    bare = maximum(mul(scratch, 0.88),
                   mul(polish, remap(grain, 0.431, 0.685)))
    bare = maximum(bare, mul(metal_part, 0.90))
    bare = mul(bare, inv(mul(rust, 0.86)))
    bare = mul(bare, weather_gate)

    steel_color = color_mix(
        grain, rgba(0.120, 0.135, 0.137),
        rgba(0.345, 0.363, 0.351)
    )
    base = color_mix(bare, base, steel_color, "Scoured steel")

    # Salt dries above the boot top and in rivulets on dark plating.
    salt_zone = maximum(
        mul(band(z, -0.705, 0.04, 0.56), 0.93),
        mul(remap(z, -0.74, 0.60), 0.31)
    )
    salt_pattern = mul(remap(add(mul(runoff, 0.46),
                                 mul(grain, 0.54)), 0.523, 0.684),
                       remap(cloud, 0.353, 0.642))
    salt = mul(mul(salt_zone, salt_pattern), weather_gate)
    salt = mul(salt, inv(rubber))
    base = color_mix(mul(salt, 0.36), base,
                     rgba(0.422, 0.438, 0.394), "Dried brine")

    weed = mul(water_wear, remap(boot_noise, 0.410, 0.632))
    weed = mul(weed, remap(decay, 0.31, 0.636))
    weed = mul(weed, inv(rubber))
    weed_color = color_mix(
        fine, rgba(0.019, 0.031, 0.010),
        rgba(0.095, 0.109, 0.035)
    )
    if not deck:
        base = color_mix(mul(weed, 0.89), base, weed_color,
                         "Intertidal slime and weed")

    if deck:
        filth = mul(remap(cloud, 0.417, 0.651),
                    remap(runoff, 0.329, 0.636))
        filth = maximum(mul(filth, 0.70), mul(recess, 0.68))
        filth = maximum(filth, mul(bracket, mul(decay, 0.61)))
        base = color_mix(mul(filth, 0.64), base,
                         rgba(0.030, 0.034, 0.024),
                         "Deck oil, mud and fish residue")
        base = color_mix(mul(walking, mul(scuff_noise, 0.24)),
                         base, rgba(0.228, 0.235, 0.223))

    # Black rubber with oxidised sidewalls and directional tread wear.
    tire_grain = noise(vector_scale(obj, (13.0, 3.7, 3.7)),
                       4.6, 3.3, 0.69, 0.10, "Vulcanised rubber")
    tire_color = color_mix(
        tire_grain, rgba(0.0042, 0.0051, 0.0055),
        rgba(0.023, 0.027, 0.026)
    )
    tire_sidewall = remap(nx, 0.52, 0.98)
    tire_color = color_mix(
        mul(tire_sidewall, mul(cloud, 0.49)), tire_color,
        rgba(0.037, 0.039, 0.035)
    )
    tire_color = color_mix(
        mul(remap(grain, 0.610, 0.757), 0.30),
        tire_color, rgba(0.097, 0.098, 0.084)
    )
    base = color_mix(rubber, base, tire_color)

    # A controlled variation in wetness retains readable dark forms.
    wet = maximum(mul(submerged, 0.86),
                  mul(remap(cloud, 0.31, 0.664), 0.55))
    wet = maximum(wet, mul(runoff, 0.35))
    rough = add(0.425, mul(grain, 0.212))
    rough = sub(rough, mul(wet, 0.242))
    rough = add(rough, mul(rust, 0.293))
    rough = add(rough, mul(salt, 0.150))
    rough = sub(rough, mul(bare, 0.185))
    rough = add(rough, mul(walking, 0.060))
    rough = math_mix(rubber, rough,
                     add(0.478, mul(tire_grain, 0.248)))
    rough = maximum(0.155, minimum(0.925, rough))

    metallic = add(0.035, mul(bare, 0.850))
    metallic = mul(metallic, inv(mul(rust, 0.94)))
    metallic = mul(metallic, inv(rubber))
    metallic = sat(metallic)

    # Metric-scale surface relief, baked through the BSDF normal input.
    height = mul(weld, 0.0046)
    height = add(height, mul(weld_halo, 0.00065))
    height = add(height, mul(dish, 0.0028))
    height = add(height, mul(sub(grain, 0.5), 0.00122))
    height = add(height, mul(sub(fine, 0.5), 0.00057))
    height = add(height, mul(rust, mul(decay, 0.00275)))
    height = add(height, mul(salt, 0.00075))
    height = add(height, mul(weed, 0.00172))
    height = sub(height, mul(scratch, 0.00096))
    height = add(height, mul(walking, mul(fine, 0.00115)))
    height = math_mix(rubber, height,
                      mul(sub(tire_grain, 0.5), 0.0022))

    bump = node("ShaderNodeBump", "Baked welds, rolled paint and scale")
    bump.inputs['Strength'].default_value = 0.74
    bump.inputs['Distance'].default_value = 1.0
    assign(bump.inputs['Height'], height)

    bsdf = node("ShaderNodeBsdfPrincipled", "Marine steel and enamel")
    assign(bsdf.inputs['Base Color'], base)
    assign(bsdf.inputs['Metallic'], metallic)
    assign(bsdf.inputs['Roughness'], rough)
    assign(bsdf.inputs['Normal'], bump.outputs['Normal'])

    output = node("ShaderNodeOutputMaterial")
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    # Arrange the dependency graph without an editor or UI context.
    depth_cache = {}

    def graph_depth(n):
        key = n.as_pointer()
        if key in depth_cache:
            return depth_cache[key]
        depth_cache[key] = 0
        depth = 0
        for socket in n.inputs:
            for link in socket.links:
                depth = max(depth, graph_depth(link.from_node) + 1)
        depth_cache[key] = depth
        return depth

    max_depth = graph_depth(output)
    for n in nodes:
        column = graph_depth(n)
        row = layout.get(column, 0)
        n.location = ((column - max_depth) * 225, -row * 205)
        layout[column] = row + 1

    return mat


shell_material = create_material("Shell", False)
deck_material = create_material("Deck", True)


# Orient each closed fabrication independently. This also handles mirrored
# parts and the through-bores without relying on viewport normal operators.
def orient_closed_components():
    edge_use = {}
    for fi, polygon in enumerate(faces):
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            key = (min(a, b), max(a, b))
            edge_use.setdefault(key, []).append((fi, a == key[0]))

    adjacency = [[] for _ in faces]
    for key, uses in edge_use.items():
        if len(uses) != 2:
            raise RuntimeError("Non-manifold fabrication edge: " + str(key))
        (a, da), (b, db) = uses
        parity = da == db
        adjacency[a].append((b, parity))
        adjacency[b].append((a, parity))

    state = [None] * len(faces)
    for start in range(len(faces)):
        if state[start] is not None:
            continue
        stack = [start]
        state[start] = False
        component = []
        while stack:
            current = stack.pop()
            component.append(current)
            for other, parity in adjacency[current]:
                desired = state[current] ^ parity
                if state[other] is None:
                    state[other] = desired
                    stack.append(other)
                elif state[other] != desired:
                    raise RuntimeError("Inconsistent shell winding")

        origin = Vector(verts[faces[component[0]][0]])
        volume6 = 0.0
        for fi in component:
            polygon = faces[fi]
            a = Vector(verts[polygon[0]]) - origin
            sign = -1.0 if state[fi] else 1.0
            for k in range(1, len(polygon) - 1):
                b = Vector(verts[polygon[k]]) - origin
                c = Vector(verts[polygon[k + 1]]) - origin
                volume6 += sign * a.dot(b.cross(c))

        reverse_component = volume6 < 0.0
        for fi in component:
            if state[fi] ^ reverse_component:
                faces[fi].reverse()


orient_closed_components()

if tri_count() > 30000:
    raise RuntimeError("NorthboundHull exceeds the triangle limit")

mesh = bpy.data.meshes.new("NorthboundHull")
mesh.materials.append(shell_material)
mesh.materials.append(deck_material)

bm = bmesh.new()
bm_verts = [bm.verts.new(p) for p in verts]
bm.verts.ensure_lookup_table()

detail_layer = bm.faces.layers.float.new("detail")
finish_layer = bm.faces.layers.float.new("finish")

for ids, settings in zip(faces, face_data):
    mat, detail, finish, smooth = settings
    f = bm.faces.new([bm_verts[i] for i in ids])
    f.material_index = mat
    f[detail_layer] = detail
    f[finish_layer] = finish
    f.smooth = smooth

bm.normal_update()

for e in bm.edges:
    if not e.is_manifold:
        e.smooth = False
        continue
    f0, f1 = e.link_faces
    if not f0.smooth or not f1.smooth:
        e.smooth = False
    elif f0.material_index != f1.material_index:
        e.smooth = False
    else:
        threshold = math.radians(51.0)
        if (int(round(f0[finish_layer])) == RUBBER and
                int(round(f1[finish_layer])) == RUBBER):
            threshold = math.radians(67.0)
        e.smooth = e.calc_face_angle(0.0) < threshold

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 30000:
    raise RuntimeError("Final triangulated hull exceeds 30000 triangles")

hull = bpy.data.objects.new("NorthboundHull", mesh)
bpy.context.scene.collection.objects.link(hull)
hull.location = (0.0, 0.0, 0.0)
hull.rotation_euler = (0.0, 0.0, 0.0)
hull.scale = (1.0, 1.0, 1.0)
