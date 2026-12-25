import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(341906)

PI = math.pi
TAU = 2.0 * PI

# NorthboundHull
# Ship construction coordinates, metres.
# s is distance forward from the transom, y = -s.
# Main deck 0.00, forecastle 2.38, design waterline -1.06.
# The original vessel datum is deliberately retained.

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
COLLAR = 10
KEEPER = 11
FLAP = 12
FASTENER = 13

verts = []
faces = []
face_data = []
vertex_data = []


def vertex(p, edge=0.0, dirt=0.0):
    verts.append(tuple(p))
    vertex_data.append((float(edge), float(dirt)))
    return len(verts) - 1


def face(indices, mat=SHELL, detail=0.5, finish=PAINT, smooth=True):
    ids = list(indices)
    if len(ids) < 3 or len(set(ids)) != len(ids):
        raise RuntimeError("Invalid hull face")
    faces.append(ids)
    face_data.append((mat, float(detail), float(finish), bool(smooth)))


def bridge(a, b, mat=SHELL, detail=0.5, finish=PAINT, smooth=True):
    if len(a) != len(b):
        raise RuntimeError("Section mismatch")
    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), mat, detail, finish, smooth)


def loft(rings, mat=SHELL, detail=0.5, finish=PAINT,
         closed=False, smooth=True, section_wear=None, ring_wear=None):
    ids = []
    for i, ring in enumerate(rings):
        row = []
        for j, p in enumerate(ring):
            e, d = 0.0, 0.0
            if section_wear is not None:
                e, d = section_wear[j]
            if ring_wear is not None:
                re, rd = ring_wear[i]
                e = max(e, re)
                d = max(d, rd)
            row.append(vertex(p, e, d))
        ids.append(row)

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


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def interp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0)
            return y0 + (y1 - y0) * t
    return table[-1][1]


def roundrect(w, h, r, steps=1):
    result = []
    r = min(r, w * 0.49, h * 0.49)
    for cx, cy, start in (
        (w * 0.5 - r, -h * 0.5 + r, -PI * 0.5),
        (w * 0.5 - r, h * 0.5 - r, 0.0),
        (-w * 0.5 + r, h * 0.5 - r, PI * 0.5),
        (-w * 0.5 + r, -h * 0.5 + r, PI),
    ):
        for j in range(steps + 1):
            a = start + PI * 0.5 * j / steps
            result.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return result


def basis(axis):
    axis = Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((0, 1, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    return axis, u, v


def turned(center, axis, profile, sides=12, mat=SHELL,
           detail=0.5, finish=STEEL, hollow=False, phase=0.0,
           wear=None):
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
    return loft(rings, mat, detail, finish, hollow, True,
                ring_wear=wear)


def cylinder(a, b, r, sides=10, mat=SHELL,
             detail=0.5, finish=STEEL, bevel=0.0):
    a = Vector(a)
    b = Vector(b)
    d = b - a
    length = d.length
    if length < 0.00001:
        raise RuntimeError("Zero-length fitting")
    bevel = min(bevel, r * 0.45, length * 0.22)
    if bevel > 0:
        profile = [
            (0.0, r - bevel),
            (bevel, r),
            (length - bevel, r),
            (length, r - bevel),
        ]
        wear = [(0.40, 0.65), (0.80, 0.18),
                (0.90, 0.04), (0.74, 0.04)]
    else:
        profile = [(0.0, r), (length, r)]
        wear = [(0.29, 0.28), (0.54, 0.08)]
    return turned(a, d, profile, sides, mat, detail, finish,
                  wear=wear)


def section_prism(points, direction, mat=SHELL,
                  detail=0.5, finish=PAINT, wear=None):
    delta = Vector(direction)
    return loft(
        [points, [Vector(p) + delta for p in points]],
        mat, detail, finish, False, False,
        section_wear=wear
    )


def box(center, size, mat=SHELL, detail=0.5, finish=PAINT):
    x, y, z = center
    a, b, c = (t * 0.5 for t in size)
    points = [
        (x - a, y - b, z - c),
        (x + a, y - b, z - c),
        (x + a, y + b, z - c),
        (x - a, y + b, z - c),
    ]
    return section_prism(points, (0, 0, 2 * c), mat, detail, finish)


def plate_x(x0, x1, y, z, width, height, radius,
            mat=SHELL, detail=0.5, finish=PATCH, steps=1):
    outline = roundrect(width, height, radius, steps)
    rings = [[(x, y + u, z + v) for u, v in outline]
             for x in (x0, x1)]
    return loft(rings, mat, detail, finish, False, False,
                ring_wear=[(0.06, 0.82), (0.52, 0.18)])


def bolt(center, axis, radius, length, detail=0.85, mat=SHELL):
    phase = random.uniform(0.0, PI / 3.0)
    return turned(
        center, axis,
        [(-0.007, radius), (length, radius)],
        6, mat, detail, FASTENER, False, phase,
        [(0.26, 0.85), (0.87, 0.05)]
    )


# Fair waterlines taken from the existing hull mould.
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
    (34.00, 0.000),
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
    if offset < 0.0 and s > 33.50:
        # Mitred returns at the stem keep the inner flanges separate.
        blend = smoothstep(33.50, 33.96, s)
        dx = min(abs(n.x), 0.61 * breadth(s) / max(-offset, 0.001))
        x = breadth(s) + offset * (
            abs(n.x) * (1.0 - blend) + dx * blend
        )
        y = -s + offset * (n.y * (1.0 - blend) - 1.04 * blend)
        return Vector((sign * x, y, z))
    return Vector((sign * breadth(s), -s, z)) + n * offset


stations = [
    0.04, 0.16, 0.38, 0.70, 1.00, 1.30, 1.65, 2.04
]
stations += [round(2.45 + 1.15 * i, 4) for i in range(21)]
stations += [
    25.99, 26.50, 27.04, 27.75, 28.25, 28.75,
    29.04, 29.50, 30.00, 30.25, 30.50, 30.75,
    31.04, 31.50, 31.75, 32.00, 32.25, 32.54,
    32.75, 33.00, 33.25, 33.54, 33.75, 33.96,
]
stations = sorted(set(stations))

# Half beam, elevation, stem setback and forefoot pinch.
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
    (3.550, -3.326, 0.820, 0.750),
    (1.962, -3.606, 1.050, 0.718),
    (0.000, -3.718, 1.180, 1.000),
]

profile = outer_profile + inner_profile
n_outer = len(outer_profile)


def hull_section(s, sign):
    result = []
    stern = 1.0 - smoothstep(0.04, 2.04, s)
    fore = smoothstep(30.70, 32.54, s)
    rake = clamp((s - 32.25) / 1.71)
    w = breadth(s)

    for k, (beam, z, setback, pinch) in enumerate(profile):
        inner = k >= n_outer
        x = w * beam / 4.50

        if s < 2.04:
            x -= (
                stern * max(0.0, (beam - 3.65) / 0.86) *
                0.136 * smoothstep(2.15, 2.80, -z)
            )

        x *= 1.0 + (pinch - 1.0) * fore
        zz = z + 0.33 * stern * smoothstep(2.24, 3.82, -z)
        ss = s - setback * rake

        # Very shallow permanent set in the broad side plating.
        # Finer frame hollows are carried by the material normal.
        if 1.65 < s < 25.99 and k in (8, 9, 10, 11):
            phase = (s - 1.30) * PI / 2.30
            amplitude = 0.0036 + 0.0014 * math.sin(
                s * 1.731 + sign * 2.946 + z * 0.91
            )
            x -= amplitude * math.sin(phase) ** 2

        if inner:
            ii = k - n_outer
            aft_return = 0.215 if ii < 2 else 0.077
            ss += aft_return * (1.0 - smoothstep(0.04, 0.70, s))
            stem_return = 0.210 if ii < 2 else 0.115
            ss -= stem_return * smoothstep(32.54, 33.96, s)

            if s > 30.5:
                x = max(0.012, x - 0.024 * smoothstep(30.5, 33.96, s))

            if ii < 2:
                x = max(0.029, w - 0.216 * abs(side_normal(s, sign).x))

        if beam == 0:
            x = 0.0

        result.append((sign * x, -ss, zz))
    return result


def hull_wear(k):
    if k == 12:
        return 0.65, 0.28
    if k == 13:
        return 0.88, 0.22
    if k == 14:
        return 0.44, 0.72
    if k == 15:
        return 0.04, 1.00
    if k in (16, 17):
        return 0.02, 0.42
    if k > 17:
        return 0.00, 0.72
    return 0.00, 0.00


hull_rows = []
for s in stations:
    positive = hull_section(s, 1)
    negative = hull_section(s, -1)
    right = [vertex(p, *hull_wear(i)) for i, p in enumerate(positive)]
    left = [right[0]]
    left.extend(vertex(negative[i], *hull_wear(i))
                for i in range(1, len(profile) - 1))
    left.append(right[-1])
    hull_rows.append((right, left))

for i in range(len(hull_rows) - 1):
    for side in range(2):
        a = hull_rows[i][side]
        b = hull_rows[i + 1][side]
        for k in range(len(profile) - 1):
            if k < 7:
                settings = (SHELL, 0.18, PAINT, True)
            elif k < 10:
                settings = (SHELL, 0.29, PAINT, True)
            elif k < 12:
                settings = (SHELL, 0.55, PAINT, True)
            elif k == 12:
                settings = (DECK, 1.0, WALK, False)
            elif k <= 14:
                settings = (DECK, 0.92, PAINT, False)
            else:
                settings = (DECK, 0.21, RECESS, True)
            face((a[k], a[k + 1], b[k + 1], b[k]), *settings)

# Close both shell ends with the same section topology as the side plating.
for end in (0, -1):
    pos, neg = hull_rows[end]
    for k in range(len(profile) - 1):
        q = list(dict.fromkeys(
            [pos[k], pos[k + 1], neg[k + 1], neg[k]]
        ))
        if k == 12:
            settings = (DECK, 1.0, WALK, False)
        elif k > 12:
            settings = (DECK, 0.28, RECESS, False)
        else:
            settings = (SHELL, 0.51 if k >= 9 else 0.22, PAINT, False)
        face(q, *settings)


# Keel shoe, stern skeg and sacrificial bottom shoe.
def longitudinal_plate(outline, half_width, finish=KEEL):
    p = [(-half_width, -s, z) for s, z in outline]
    section_prism(p, (half_width * 2, 0, 0), SHELL, 0.18, finish)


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

# Worn rolled stem bar, seated into the forward closing plate.
stem_path = [
    (32.69, -3.810), (32.84, -3.700), (33.125, -3.385),
    (33.398, -2.790), (33.545, -2.180), (33.884, -1.590),
    (33.899, -1.060), (33.944, -0.400), (33.958, 0.015),
    (33.958, 2.380),
]
stem_rings = []

for i, (s, z) in enumerate(stem_path):
    before = stem_path[max(0, i - 1)]
    after = stem_path[min(len(stem_path) - 1, i + 1)]
    tangent = Vector((0, -(after[0] - before[0]),
                      after[1] - before[1])).normalized()
    normal = Vector((0, -tangent.z, tangent.y))
    c = Vector((0, -s, z))
    stem_rings.append([
        c + Vector((0.090 * math.cos(TAU * k / 10), 0, 0)) +
        normal * (0.042 * math.sin(TAU * k / 10))
        for k in range(10)
    ])

loft(stem_rings, SHELL, 0.38, RUB,
     section_wear=[
         (max(0.0, math.sin(TAU * k / 10)), 0.08)
         for k in range(10)
     ])


# Continuous rolled fender bars. The aft bars turn on a mitre into
# the transom and the stem bars share a single swept return.
def guard_profile(depth, height):
    return [
        (-0.030, -height * 0.39),
        (depth * 0.24, -height * 0.50),
        (depth * 0.74, -height * 0.40),
        (depth * 0.95, -height * 0.22),
        (depth, 0.0),
        (depth * 0.95, height * 0.22),
        (depth * 0.74, height * 0.40),
        (depth * 0.24, height * 0.50),
        (-0.030, height * 0.39),
    ]


def edge_sweep(samples, profile2, zfunc, mat=SHELL, detail=0.6,
               finish=RUB, base_offset=0.0, transom=False,
               underwater=False):
    path = [(1, s) for s in samples]
    path += [(-1, s) for s in reversed(samples)]
    rings = []

    max_d = max(p[0] for p in profile2)
    max_z = max(abs(p[1]) for p in profile2)

    wear = []
    for o, dz in profile2:
        edge = clamp((o + 0.008) / (max_d + 0.008))
        edge = max(edge, 0.78 * clamp(dz / max_z))
        dirt = clamp((-o + 0.017) / 0.050) * (
            0.55 + 0.45 * clamp(-dz / max_z)
        )
        wear.append((edge, dirt))

    for sign, s in path:
        row = []
        for o, dz in profile2:
            offset = base_offset + o
            z = zfunc(s) + dz

            if transom and s == samples[0]:
                p = Vector((
                    sign * (breadth(s) + 0.545 * offset),
                    -s + offset,
                    z
                ))
            else:
                p = edgepoint(sign, s, offset, z)

            if underwater:
                # Follow the actual raked underwater skin at the forefoot.
                q = clamp((s - 32.25) / 1.71)
                setback = interp([
                    (-1.65, 0.075), (-1.60, 0.075),
                    (-1.06, 0.060), (-0.4, 0.015), (0.0, 0.0)
                ], z)
                p.y += q * setback
                p.x -= sign * breadth(s) * 0.008 * smoothstep(
                    30.70, 32.54, s
                )
            row.append(p)
        rings.append(row)

    return loft(rings, mat, detail, finish, transom, True,
                section_wear=wear)


guard_stations = [
    0.04, 0.16, 0.38, 0.70, 1.00, 1.30, 1.65, 2.04,
    15.10, 24.30, 25.99, 26.50, 27.04, 27.75, 28.25,
    29.04, 29.50, 30.00, 30.50, 30.75, 31.04,
    31.50, 32.00, 32.54, 33.00, 33.25, 33.54, 33.75, 33.96,
]

edge_sweep(guard_stations, guard_profile(0.086, 0.160),
           lambda s: -0.030, SHELL, 0.98, RUB,
           transom=True)

edge_sweep(guard_stations, guard_profile(0.067, 0.120),
           lambda s: -1.370, SHELL, 0.42, RUB, -0.004,
           transom=True, underwater=True)

small_guard = [
    (-0.022, -0.022), (0.016, -0.030), (0.035, -0.018),
    (0.039, 0.0), (0.035, 0.018), (0.016, 0.030),
    (-0.022, 0.022),
]

edge_sweep(guard_stations, small_guard,
           lambda s: -1.560, SHELL, 0.30, RUB, 0.004,
           underwater=True)


# Forecastle shell with six genuine through-bored hawse pipes.
hawse_centers = [27.39, 28.25, 29.15]
hawse_ranges = [(c - 0.331, c + 0.331) for c in hawse_centers]

fore_samples = [
    26.50, 26.80, 27.90, 28.64, 29.70, 30.00, 30.25,
    30.50, 30.75, 31.04, 31.50, 31.75, 32.00, 32.25,
    32.54, 32.75, 33.00, 33.25, 33.54, 33.75, 33.96,
]
for a, b in hawse_ranges:
    fore_samples.extend((a, b))

fore_samples = sorted(set(
    s for s in fore_samples
    if not any(a + 0.0001 < s < b - 0.0001 for a, b in hawse_ranges)
))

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

wall_wear = [
    (0.10, 0.91), (0.00, 0.02), (0.00, 0.03),
    (0.56, 0.18), (0.92, 0.16), (0.40, 0.74),
    (0.04, 0.94), (0.01, 0.07), (0.01, 0.08),
    (0.08, 0.98)
]

wall_paths = [(1, s) for s in fore_samples]
wall_paths += [(-1, s) for s in reversed(fore_samples)]

wall_rings = []
for sign, s in wall_paths:
    wall_rings.append([
        vertex(edgepoint(sign, s, d, z), *wall_wear[j])
        for j, (d, z) in enumerate(wall_section)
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

    # Radius, distance from adjacent skin, inboard flag,
    # exposed edge and accumulated dirt.
    profiles = [
        (0.264, 0.000, False, 0.14, 1.00),
        (0.254, 0.034, False, 0.39, 0.56),
        (0.240, 0.073, False, 0.57, 0.18),
        (0.214, 0.091, False, 0.91, 0.08),
        (0.183, 0.081, False, 1.00, 0.05),
        (0.164, 0.042, False, 0.92, 0.23),
        (0.163, -0.021, True, 0.56, 0.70),
        (0.183, -0.046, True, 0.96, 0.13),
        (0.215, -0.039, True, 0.66, 0.26),
        (0.236, 0.000, True, 0.12, 0.97),
    ]

    rings = []
    for radius, off, inside, edge, dirt in profiles:
        ring = []
        for j in range(n):
            angle = -0.75 * PI + TAU * j / n
            u = c + radius * math.cos(angle)
            z = 1.54 + radius * math.sin(angle)
            p = skin_point(u, z, inside) + normal * off
            bottom = max(0.0, -math.sin(angle))
            ring.append(vertex(
                p,
                edge * (0.58 + 0.42 * bottom),
                clamp(dirt + 0.17 * bottom)
            ))
        rings.append(ring)

    rectangle_to_circle(outer_corners, rings[0], SHELL, 0.77, PAINT)
    rectangle_to_circle(inner_corners, rings[-1], DECK, 0.91, PAINT)

    for j in range(len(rings) - 1):
        if j in (4, 5):
            bridge(rings[j], rings[j + 1], SHELL, 0.87, RECESS)
        elif j >= 6:
            bridge(rings[j], rings[j + 1], DECK, 1.0, COLLAR)
        else:
            bridge(rings[j], rings[j + 1], SHELL, 0.90, COLLAR)

    # Retaining studs are seated in the raised shoulder of each casting.
    for j in range(4):
        angle = PI * 0.25 + j * PI * 0.5
        p = skin_point(c + 0.231 * math.cos(angle),
                       1.54 + 0.231 * math.sin(angle))
        bolt(p + normal * 0.074, normal, 0.0175, 0.016, 0.91)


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
            settings = (SHELL, 0.66, PAINT, True)
        elif j == 3:
            settings = (DECK, 1.0, WALK, False)
        elif j in (4, 5):
            settings = (DECK, 0.94, PAINT, False)
        elif j == 9:
            settings = (DECK, 0.45, RECESS, False)
        else:
            settings = (DECK, 0.86, PAINT, True)
        face((a[j], a[k], b[k], b[j]), *settings)

    if hole:
        make_hawse(sign, sa, sb, a, b)

face(wall_rings[0][::-1], DECK, 1.0, PAINT, False)
face(wall_rings[-1], DECK, 1.0, PAINT, False)


# Existing forecastle sheer and rail coordinates.
fore_rail_samples = [
    26.50, 27.25, 28.00, 28.75, 29.50, 30.00,
    30.25, 30.50, 30.75, 31.00, 31.50, 31.75,
    32.00, 32.50, 32.75, 33.00, 33.25, 33.54, 33.75, 33.96,
]

edge_sweep(fore_rail_samples, guard_profile(0.075, 0.140),
           lambda s: 2.320, SHELL, 0.95, RUB)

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


# Solid lower bulwark, with a genuine inboard face and top return.
coaming_ids = []
coaming_path = [(1, t) for t in fore_rail_samples]
coaming_path += [(-1, t) for t in reversed(fore_rail_samples)]

for sign, s in coaming_path:
    z = low_rail(s)
    coaming_ids.append([
        vertex(edgepoint(sign, s, 0.006, 2.355), 0.08, 0.92),
        vertex(edgepoint(sign, s, 0.006, z + 0.012), 0.31, 0.32),
        vertex(edgepoint(sign, s, -0.034, z + 0.012), 0.45, 0.25),
        vertex(edgepoint(sign, s, -0.034, 2.355), 0.11, 1.00),
    ])

for a, b in zip(coaming_ids, coaming_ids[1:]):
    for j in range(4):
        k = (j + 1) % 4
        face((a[j], a[k], b[k], b[j]),
             SHELL if j == 0 else DECK, 1.0, PAINT, j in (0, 2))

face(coaming_ids[0], DECK, 1.0, PAINT, False)
face(coaming_ids[-1], DECK, 1.0, PAINT, False)

lower_rail_profile = [
    (-0.066, -0.040), (-0.045, -0.066), (0.024, -0.070),
    (0.060, -0.050), (0.072, 0.000), (0.060, 0.050),
    (0.022, 0.070), (-0.046, 0.066), (-0.066, 0.038),
]

upper_rail_profile = [
    (-0.078 * math.cos(TAU * i / 14),
     -0.076 * math.sin(TAU * i / 14))
    for i in range(14)
]

edge_sweep(fore_rail_samples, lower_rail_profile,
           low_rail, SHELL, 1.0, RUB)

edge_sweep(fore_rail_samples, upper_rail_profile,
           high_rail, SHELL, 1.0, CAP)

standard_stations = [
    26.50, 27.25, 28.00, 28.75, 29.50,
    30.25, 31.00, 31.75, 32.50, 33.25
]

for sign in (-1, 1):
    for s in standard_stations:
        middle = rail_center(s)
        p = edgepoint(sign, s, -0.003, middle)

        cylinder(p + Vector((0, 0, -0.353)),
                 p + Vector((0, 0, 0.343)),
                 0.025, 10, SHELL, 1.0, CAP)

        turned(p, (0, 0, 1), [
            (-0.290, 0.040),
            (-0.265, 0.040),
            (-0.250, 0.030),
        ], 8, SHELL, 1.0, COLLAR,
            wear=[(0.10, 0.90), (0.71, 0.31), (0.50, 0.20)])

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
        section_prism(
            knee, along * 0.030, DECK, 1.0, BRACKET,
            [(0.05, 1.0), (0.28, 0.95), (0.79, 0.35),
             (0.64, 0.17), (0.21, 0.78)]
        )

        foot = [
            base + along * 0.058 - n * 0.006,
            base - along * 0.058 - n * 0.006,
            base - along * 0.058 - n * 0.185,
            base + along * 0.058 - n * 0.185,
        ]
        section_prism(
            foot, (0, 0, 0.023), DECK, 1.0, PATCH,
            [(0.08, 0.93), (0.08, 0.93),
             (0.70, 0.41), (0.70, 0.41)]
        )

cylinder((0, -33.977, 3.218), (0, -33.977, 3.923),
         0.026, 10, SHELL, 1.0, CAP)


# Transom rubbing posts, welded to their landing plates.
for x in (-3.21, 3.33):
    turned((x, 0.04, -0.73), (0, 0, 1), [
        (-0.775, 0.094), (-0.752, 0.120),
        (-0.704, 0.125), (0.710, 0.125),
        (0.754, 0.121), (0.775, 0.099),
    ], 14, SHELL, 0.72, RUB,
        wear=[
            (0.32, 0.39), (0.65, 0.21), (0.72, 0.12),
            (0.79, 0.08), (0.91, 0.06), (0.73, 0.10)
        ])

    for z in (-1.283, -0.143):
        box((x, -0.021, z), (0.258, 0.095, 0.128),
            SHELL, 0.66, PATCH)


# Existing freeing-port positions and open working-side clearances.
port_locations = {
    1: [3.45, 7.86, 12.57, 17.03, 22.30, 25.06],
    -1: [3.45, 7.86, 12.57, 17.03, 25.06],
}


def freeing_port(sign, s):
    y = -s
    z = 0.36

    outer = roundrect(0.800, 0.290, 0.041, 1)
    rolled = roundrect(0.786, 0.276, 0.036, 1)
    inner = roundrect(0.620, 0.199, 0.036, 1)

    def contour(x, shape, edge, dirt):
        return [
            vertex((sign * x, y + u, z + v), edge,
                   clamp(dirt + 0.28 * max(0.0, -v / 0.145)))
            for u, v in shape
        ]

    a = contour(4.491, outer, 0.15, 0.66)
    b = contour(4.559, outer, 0.78, 0.16)
    c = contour(4.568, rolled, 0.94, 0.08)
    d = contour(4.573, inner, 0.76, 0.52)
    e = contour(4.491, inner, 0.18, 0.83)

    bridge(a, b, SHELL, 1.0, RUB, False)
    bridge(b, c, SHELL, 1.0, COLLAR, True)
    bridge(c, d, SHELL, 1.0, PATCH, False)
    bridge(d, e, SHELL, 1.0, RECESS, False)
    bridge(e, a, DECK, 1.0, PAINT, False)

    # Closed steel flap with a small independent resting angle.
    angle = random.uniform(0.054, 0.116)
    flap_shape = roundrect(0.592, 0.183, 0.023, 1)
    flap_rings = []

    for dx in (-0.010, 0.010):
        flap_rings.append([
            (sign * (4.569 + dx + (0.090 - v) * math.sin(angle)),
             y + u, z + 0.001 + v * math.cos(angle))
            for u, v in flap_shape
        ])

    loft(flap_rings, SHELL, 1.0, FLAP, False, False,
         section_wear=[
             (0.58 if v > 0 else 0.80, 0.22 if v > 0 else 0.71)
             for u, v in flap_shape
         ])

    cylinder((sign * 4.587, y - 0.287, 0.261),
             (sign * 4.587, y + 0.287, 0.261),
             0.034, 9, SHELL, 1.0, RUB)

    for side in (-1, 1):
        yy = y + side * 0.218

        # Hinge knuckles and ears overlap the flap and frame.
        cylinder((sign * 4.580, yy - 0.049, 0.457),
                 (sign * 4.580, yy + 0.049, 0.457),
                 0.025, 8, SHELL, 1.0, KEEPER)

        box((sign * 4.567, yy, 0.422),
            (0.035, 0.052, 0.086), SHELL, 1.0, BRACKET)

        yy = y + side * 0.352

        cheek = [
            (sign * 4.545, yy - 0.016, 0.012),
            (sign * 4.403, yy - 0.016, 0.012),
            (sign * 4.403, yy - 0.016, 0.062),
            (sign * 4.496, yy - 0.016, 0.260),
            (sign * 4.545, yy - 0.016, 0.270),
        ]

        section_prism(
            cheek, (0, 0.032, 0), DECK, 1.0, BRACKET,
            [(0.12, 0.96), (0.38, 0.92), (0.74, 0.41),
             (0.63, 0.19), (0.22, 0.73)]
        )

        box((sign * 4.471, yy, 0.012),
            (0.166, 0.091, 0.028), DECK, 1.0, PATCH)

        bolt((sign * 4.564, y + side * 0.353, 0.365),
             (sign, 0, 0), 0.017, 0.016, 1.0)


for sign, locations in port_locations.items():
    for location in locations:
        freeing_port(sign, location)


# Paired hanger posts and their captive fender hardware.
fender_positions = [
    (2.16, -0.63, 0.190, 0.980),
    (10.52, -0.74, 0.140, 1.080),
    (15.45, -0.49, 0.260, 0.840),
    (23.65, -0.71, 0.150, 1.050),
]


def hanger_strap(sign, yy, tire_z, bottom):
    # The bent keeper sits against the post, crosses the tyre shoulder,
    # and terminates at the captive cross pin.
    z_pin = tire_z + 0.345
    z_top = max(bottom + 0.145, tire_z + 0.559)
    x_top = 4.675
    x_pin = 4.776

    path = [
        (x_top - 0.010, z_top + 0.030),
        (x_top + 0.008, z_top - 0.024),
        (4.735, tire_z + 0.474),
        (x_pin, z_pin + 0.036),
        (x_pin - 0.004, z_pin - 0.035),
    ]

    rings = []
    for i, (x, z) in enumerate(path):
        prev = path[max(0, i - 1)]
        nxt = path[min(len(path) - 1, i + 1)]
        tangent = Vector((sign * (nxt[0] - prev[0]), 0,
                          nxt[1] - prev[1])).normalized()
        across = Vector((0, 1, 0))
        normal = tangent.cross(across).normalized()
        c = Vector((sign * x, yy, z))
        rings.append([
            c - across * 0.032 - normal * 0.013,
            c + across * 0.032 - normal * 0.013,
            c + across * 0.032 + normal * 0.013,
            c - across * 0.032 + normal * 0.013,
        ])

    loft(rings, SHELL, 0.89, KEEPER, False, False,
         section_wear=[
             (0.48, 0.38), (0.57, 0.34),
             (0.91, 0.10), (0.80, 0.13)
         ])

    cylinder((sign * 4.555, yy, z_pin),
             (sign * 4.796, yy, z_pin),
             0.038, 8, SHELL, 0.83, KEEPER)

    bolt((sign * 4.793, yy, z_pin), (sign, 0, 0),
         0.052, 0.021, 0.92)


for sign in (-1, 1):
    for s, tire_z, post_z, post_h in fender_positions:
        for offset in (-0.30, 0.30):
            yy = -(s + offset)
            x = sign * 4.566
            z0 = post_z - post_h * 0.5
            z1 = post_z + post_h * 0.5

            turned((x, yy, 0), (0, 0, 1), [
                (z0, 0.112),
                (z0 + 0.031, 0.134),
                (z1 - 0.067, 0.136),
                (z1 - 0.037, 0.148),
                (z1 - 0.014, 0.143),
                (z1, 0.119),
            ], 14, SHELL, 1.0, RUB,
                wear=[
                    (0.22, 0.89), (0.55, 0.45),
                    (0.53, 0.09), (0.93, 0.05),
                    (1.00, 0.04), (0.74, 0.11)
                ])

            plate_x(sign * 4.469, sign * 4.509,
                    yy, -0.215, 0.355, 0.540, 0.044,
                    SHELL, 0.84, PATCH)

            turned((x, yy, 0), (0, 0, 1), [
                (-0.028, 0.147),
                (0.009, 0.151),
                (0.034, 0.143),
            ], 10, SHELL, 1.0, COLLAR,
                wear=[(0.10, 1.00), (0.71, 0.37), (0.73, 0.18)])

            hanger_strap(sign, yy, tire_z, z0)

        # Rounded lower doubler, closely fitted behind the tyre.
        plate_x(sign * 4.461, sign * 4.517,
                -s, tire_z, 1.144, 0.858, 0.150,
                SHELL, 0.58, PATCH, 2)


# Tapered bilge reinforcement along both lower chines.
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

    loft(rings, SHELL, 0.23, KEEL,
         section_wear=[
             (0.04, 0.92), (0.56, 0.34), (0.90, 0.15),
             (0.56, 0.27), (0.04, 0.90)
         ])


# Reserve the remaining silhouette budget for smooth, fully modelled
# tyre fenders. Each carcass has a real open central bore.
tire_profiles = [
    [
        (-0.146, 0.358), (-0.150, 0.395),
        (-0.144, 0.439), (-0.114, 0.484),
        (-0.069, 0.512), (0.062, 0.515),
        (0.107, 0.492), (0.137, 0.457),
        (0.150, 0.410), (0.147, 0.374),
        (0.130, 0.354), (0.104, 0.349),
        (-0.110, 0.349),
    ],
    [
        (-0.145, 0.358), (-0.150, 0.415),
        (-0.120, 0.478), (-0.068, 0.513),
        (0.065, 0.515), (0.117, 0.483),
        (0.146, 0.439), (0.150, 0.390),
        (0.135, 0.356), (0.107, 0.349),
        (-0.111, 0.349),
    ],
    [
        (-0.145, 0.359), (-0.147, 0.436),
        (-0.084, 0.506), (0.067, 0.515),
        (0.128, 0.472), (0.150, 0.407),
        (0.140, 0.360), (0.110, 0.349),
        (-0.110, 0.349),
    ],
]

remaining = 29980 - tri_count()
tire_profile = tire_profiles[-1]

for candidate in tire_profiles:
    if remaining // (16 * len(candidate)) >= 25:
        tire_profile = candidate
        break

tire_steps = min(56, remaining // (16 * len(tire_profile)))

if tire_steps < 16:
    raise RuntimeError("Insufficient fender silhouette budget")

# Distribute extra sectors between the individual carcasses.
extra_sectors = max(
    0, (remaining - 16 * tire_steps * len(tire_profile)) //
    (2 * len(tire_profile))
)

fender_index = 0
for sign in (-1, 1):
    for s, z, post_z, post_h in fender_positions:
        lean = random.uniform(-0.022, 0.022)
        yaw = random.uniform(-0.014, 0.014)
        axis = Vector((sign, yaw, lean)).normalized()
        c = Vector((sign * 4.654, -s, z))
        ax, u, v = basis(axis)
        start = random.uniform(0.0, TAU)

        count = tire_steps + (1 if fender_index < extra_sectors else 0)
        fender_index += 1

        rings = []
        for d, radius in tire_profile:
            ring = []
            for j in range(count):
                angle = start + TAU * j / count
                radial = u * math.cos(angle) + v * math.sin(angle)
                flatten = 1.0 - 0.010 * max(0.0, -radial.z) ** 5
                compression = 0.006 * max(0.0, radial.z) ** 6
                wobble = 0.0018 * math.sin(3.0 * angle + start)
                ring.append(
                    c + ax * d +
                    radial * (radius * flatten - compression + wobble)
                )
            rings.append(ring)

        loft(rings, SHELL, 0.87, RUBBER, True, True,
             ring_wear=[
                 (clamp((r - 0.35) / 0.16),
                  clamp((0.405 - r) / 0.059))
                 for d, r in tire_profile
             ])


# Material construction.
# All weathering is evaluated in the vessel's object-space coordinates.
# The two materials share the same construction levels and fitting data.

def create_material(name, deck=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (
        (0.126, 0.148, 0.153, 1.0) if deck
        else (0.022, 0.035, 0.043, 1.0)
    )

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    columns = {}
    depths = {}

    def node(kind, label=""):
        n = nodes.new(kind)
        if label:
            n.label = label
        depths[n.as_pointer()] = 0
        return n

    def assign(inp, value):
        if isinstance(value, (int, float)):
            inp.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            inp.default_value = value
        else:
            links.new(value, inp)
            target = inp.node.as_pointer()
            source = value.node.as_pointer()
            depths[target] = max(
                depths.get(target, 0),
                depths.get(source, 0) + 1
            )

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

    def div(a, b):
        return calc('DIVIDE', a, b)

    def absolute(a):
        return calc('ABSOLUTE', a)

    def minimum(a, b):
        return calc('MINIMUM', a, b)

    def maximum(a, b):
        return calc('MAXIMUM', a, b)

    def min_many(*values):
        result = values[0]
        for value in values[1:]:
            result = minimum(result, value)
        return result

    def max_many(*values):
        result = values[0]
        for value in values[1:]:
            result = maximum(result, value)
        return result

    def sat(a):
        return minimum(1.0, maximum(0.0, a))

    def inv(a):
        return sub(1.0, a)

    def blend(t, a, b):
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

    def attribute(attr_name, label):
        n = node("ShaderNodeAttribute", label)
        n.attribute_name = attr_name
        return n.outputs['Fac']

    def rgba(r, g, b):
        return (r, g, b, 1.0)

    def distance2(a, b):
        return calc('SQRT', add(mul(a, a), mul(b, b)))

    def periodic_distance(v, spacing):
        f = calc('FRACT', mul(v, 1.0 / spacing))
        return mul(minimum(f, inv(f)), spacing)

    def nearest(coord, positions):
        return min_many(*[absolute(sub(coord, value))
                          for value in positions])

    tex = node("ShaderNodeTexCoord", "Vessel coordinates in metres")
    obj = tex.outputs['Object']

    separate = node("ShaderNodeSeparateXYZ")
    assign(separate.inputs[0], obj)
    x, y, z = separate.outputs[0], separate.outputs[1], separate.outputs[2]
    s = mul(y, -1.0)
    ax = absolute(x)

    finish_socket = attribute("finish", "Fabrication finish")
    edge = attribute("edge_wear", "Exposed rolled edges")
    dirt = attribute("dirt_trap", "Weld toes and sheltered corners")

    def typed(value):
        return inv(remap(absolute(sub(finish_socket, value)), 0.04, 0.36))

    plain = typed(PAINT)
    rub = typed(RUB)
    cap = typed(CAP)
    steel = typed(STEEL)
    rubber = typed(RUBBER)
    recess = typed(RECESS)
    patch = typed(PATCH)
    walk = typed(WALK)
    bracket = typed(BRACKET)
    keel = typed(KEEL)
    collar = typed(COLLAR)
    keeper = typed(KEEPER)
    flap = typed(FLAP)
    fastener = typed(FASTENER)

    fittings = max_many(rub, cap, bracket, collar, keeper, flap, fastener)
    hard_metal = max_many(steel, keeper, fastener)
    plate = max_many(plain, patch, walk)
    nonrubber = inv(rubber)

    geometry = node("ShaderNodeNewGeometry")
    sep_normal = node("ShaderNodeSeparateXYZ")
    assign(sep_normal.inputs[0], geometry.outputs['Normal'])
    nx = absolute(sep_normal.outputs[0])
    ny = absolute(sep_normal.outputs[1])
    nz = sep_normal.outputs[2]
    upper = remap(nz, 0.28, 0.92)
    vertical = inv(remap(absolute(nz), 0.43, 0.90))
    side = remap(nx, 0.22, 0.86)
    starboard = inv(remap(x, -0.50, 0.50))

    # Independent spatial scales keep the large plates quiet.
    macro = noise(
        vector_offset(obj, (1.762, 8.341, -2.921)),
        0.235, 4.0, 0.64, 0.21, "Long-term paint fading"
    )
    chalk = noise(
        vector_offset(obj, (-4.103, 2.741, 8.3)),
        0.83, 4.2, 0.65, 0.28, "Chalked enamel"
    )
    cloud = noise(
        vector_offset(obj, (3.83, -16.2, 7.14)),
        2.16, 4.5, 0.67, 0.22, "Local paint history"
    )
    decay = noise(
        vector_offset(obj, (-7.2, 2.63, 0.52)),
        8.3, 4.0, 0.71, 0.17, "Scale breakup at corrosion sources"
    )
    grain = noise(obj, 36.0, 3.2, 0.69, 0.12, "Rolled paint")
    fine = noise(
        vector_offset(obj, (0.31, -0.13, 0.84)),
        121.0, 2.3, 0.63, 0.08, "Fine surface grain"
    )

    runoff = noise(
        vector_scale(obj, (4.5, 4.5, 0.26)),
        2.3, 3.7, 0.67, 0.18, "Gravity-aligned wash"
    )
    thin_runs = noise(
        vector_scale(obj, (17.0, 17.0, 0.53)),
        1.65, 3.1, 0.66, 0.15, "Individual rust rivulets"
    )
    run_length = noise(
        vector_scale(obj, (1.3, 1.3, 0.065)),
        1.25, 3.6, 0.67, 0.21, "Unequal runoff lengths"
    )
    scuff_noise = noise(
        vector_scale(obj, (6.4, 0.53, 27.0)),
        2.4, 3.8, 0.69, 0.12, "Longitudinal pot and wire scratches"
    )
    boot_noise = noise(
        vector_scale(obj, (1.4, 1.1, 7.2)),
        3.1, 4.0, 0.70, 0.19, "Marine slime"
    )

    # Clear decal landings on both bows and the centre of the stern.
    bow_name = mul(window(s, 29.64, 32.93, 0.14),
                   window(z, 0.425, 1.985, 0.10))
    stern_name = mul(
        mul(inv(remap(s, 0.08, 0.22)),
            inv(remap(ax, 2.45, 2.86))),
        window(z, -0.835, -0.105, 0.060)
    )
    decal = mul(maximum(bow_name, stern_name), plain)
    weather = sub(1.0, mul(decal, 0.985))

    # Staggered plate courses. Transom welds use transverse coordinates.
    transom = mul(inv(remap(s, 0.10, 0.36)), remap(ny, 0.42, 0.90))
    along = blend(transom, s, add(x, 5.31))
    uneven_z = add(z, mul(sub(grain, 0.5), 0.0038))

    horizontal = min_many(
        absolute(add(uneven_z, 2.780)),
        absolute(add(uneven_z, 1.575)),
        absolute(add(uneven_z, 0.174)),
        absolute(sub(uneven_z, 1.018)),
        absolute(sub(uneven_z, 2.305))
    )

    course = calc('FLOOR', mul(add(z, 4.40), 0.80))
    seam_offset = mul(calc('MODULO', course, 2.0), 2.30)
    along_plate = add(add(along, 1.00), seam_offset)

    butt = periodic_distance(
        add(along_plate, mul(sub(grain, 0.5), 0.003)), 4.60
    )
    vertical_plate = mul(plain, vertical)
    seam_distance = minimum(horizontal, butt)

    shell_weld = mul(
        inv(remap(seam_distance, 0.0016, 0.0085, "Raised weld crown")),
        vertical_plate
    )
    shell_halo = mul(
        inv(remap(seam_distance, 0.008, 0.039)),
        vertical_plate
    )
    shell_toe = mul(
        band(seam_distance, 0.011, 0.0012, 0.0075),
        vertical_plate
    )

    deck_butt = periodic_distance(add(along, 0.53), 2.30)
    edge_weld = mul(inv(remap(deck_butt, 0.0015, 0.008)), walk)
    edge_halo = mul(inv(remap(deck_butt, 0.007, 0.035)), walk)

    weld = mul(maximum(shell_weld, edge_weld), inv(decal))
    weld_halo = mul(maximum(shell_halo, edge_halo), inv(decal))
    toe = mul(shell_toe, inv(decal))

    # Small concave bays between frames, with varying deflection.
    frame_dist = periodic_distance(sub(along, 1.30), 0.575)
    frame_shape = remap(frame_dist, 0.015, 0.286)
    frame_depth = add(0.00135, mul(cloud, 0.00335))
    dish = mul(mul(frame_shape, frame_depth),
               mul(vertical_plate, inv(decal)))

    plate_id = add(
        calc('FLOOR', mul(along_plate, 1.0 / 4.60)),
        mul(course, 13.37)
    )
    plate_tone = add(0.974, mul(0.026,
                               calc('SINE', mul(plate_id, 18.47))))

    # Enamel and touch-up paint.
    if deck:
        base = color_mix(
            macro, rgba(0.095, 0.121, 0.128),
            rgba(0.181, 0.205, 0.206), "Grey working-deck enamel"
        )
        base = color_mix(
            walk, base,
            color_mix(chalk, rgba(0.079, 0.101, 0.107),
                      rgba(0.146, 0.167, 0.165))
        )
        base = color_mix(bracket, base, rgba(0.096, 0.119, 0.123))
        base = color_mix(recess, base, rgba(0.029, 0.042, 0.047))
        base = color_mix(patch, base, rgba(0.116, 0.137, 0.138))
        base = color_mix(collar, base, rgba(0.066, 0.086, 0.092))
    else:
        base = color_mix(
            macro, rgba(0.165, 0.013, 0.011),
            rgba(0.262, 0.026, 0.019), "Faded red hull enamel"
        )
        base = color_mix(mul(patch, 0.78), base,
                         rgba(0.196, 0.018, 0.014))
        base = color_mix(maximum(rub, cap), base,
                         rgba(0.017, 0.028, 0.035))
        base = color_mix(collar, base, rgba(0.022, 0.034, 0.039))
        base = color_mix(keeper, base, rgba(0.026, 0.033, 0.035))
        base = color_mix(flap, base, rgba(0.028, 0.043, 0.049))
        base = color_mix(recess, base, rgba(0.009, 0.014, 0.016))
        base = color_mix(keel, base, rgba(0.064, 0.030, 0.020))

    # Paint bands are continuous across the entire outer hull.
    level = add(
        z, add(mul(sub(chalk, 0.5), 0.012),
               mul(sub(grain, 0.5), 0.005))
    )
    anti = inv(remap(level, -1.356, -1.338))
    boot = window(level, -1.347, -0.817, 0.008)
    submerged = inv(remap(level, -1.26, -0.94))

    antifoul_color = color_mix(
        chalk, rgba(0.016, 0.018, 0.018),
        rgba(0.040, 0.043, 0.041), "Worn black antifouling"
    )
    boot_color = color_mix(
        macro, rgba(0.005, 0.012, 0.015),
        rgba(0.018, 0.029, 0.030), "Dark boot top"
    )

    if not deck:
        base = color_mix(anti, base, antifoul_color)
        base = color_mix(boot, base, boot_color)

    base = color_multiply(base, plate_tone, mul(plate, weather))
    base = color_multiply(
        base, add(0.918, mul(chalk, 0.164)), weather
    )

    # A small number of asymmetric roller repairs with softened edges.
    roller_field = noise(
        vector_scale(obj, (2.0, 1.4, 4.8)),
        2.2, 3.6, 0.65, 0.23, "Soft roller edges"
    )

    def repair_patch(cs, cz, half_s, half_z, which_side):
        du = div(absolute(sub(s, cs)), half_s)
        dv = div(absolute(sub(z, cz)), half_z)
        shape = maximum(du, dv)
        broken = add(shape, mul(sub(roller_field, 0.5), 0.30))
        side_mask = starboard if which_side < 0 else inv(starboard)
        return mul(inv(remap(broken, 0.81, 1.09)),
                   mul(side_mask, vertical_plate))

    repair = max_many(
        repair_patch(5.16, -0.43, 0.79, 0.225, -1),
        repair_patch(18.62, -0.51, 1.27, 0.283, -1),
        repair_patch(21.02, -0.34, 0.64, 0.184, 1),
        repair_patch(8.91, -0.48, 0.91, 0.290, 1),
        repair_patch(27.61, 0.60, 0.58, 0.320, 1)
    )
    repair = mul(repair, weather)

    repair_color = (
        rgba(0.103, 0.127, 0.129) if deck
        else rgba(0.150, 0.019, 0.017)
    )
    base = color_mix(mul(repair, 0.67), base, repair_color,
                     "Isolated repainted panels")

    # Gravity-constrained rust sources.
    # Each run starts at a real fitting, narrows towards its lower end
    # and terminates at an independently varying distance.
    drift = add(
        mul(sub(runoff, 0.5), 0.038),
        mul(sub(thin_runs, 0.5), 0.013)
    )
    warped_s = add(s, drift)
    warped_x = add(x, mul(sub(runoff, 0.5), 0.041))

    def falling_run(distance, top, length, width, label):
        drop = sub(top, z)
        varied_length = mul(length, add(0.37, mul(run_length, 1.25)))
        progress = sat(div(drop, varied_length))
        taper = add(0.125, mul(0.875, inv(progress)))
        radius = mul(width, mul(taper, add(0.65, mul(runoff, 0.70))))
        core = inv(remap(distance, mul(radius, 0.07), radius, label))
        wash = inv(remap(distance, mul(radius, 0.34), mul(radius, 2.35)))
        start = remap(drop, -0.012, 0.029)
        end = inv(remap(progress, 0.66, 1.0))
        path = mul(start, end)
        broken_core = mul(core, add(0.26, mul(thin_runs, 0.91)))
        return mul(path, maximum(broken_core, mul(wash, 0.26)))

    drains = nearest(warped_s, [3.45, 7.86, 12.57, 17.03, 25.06])
    extra_drain = add(absolute(sub(warped_s, 22.30)),
                      mul(starboard, 10.0))
    drains = minimum(drains, extra_drain)

    # Dark discharge beneath freeing-port lower corners.
    drain_corners = absolute(sub(drains, 0.298))
    drain_stain = maximum(
        falling_run(drain_corners, 0.258, 1.14, 0.076,
                    "Scupper corner runs"),
        mul(falling_run(drains, 0.237, 0.97, 0.204,
                        "Dirty scupper wash"), 0.48)
    )

    hanger_centers = [
        1.86, 2.46, 10.22, 10.82,
        15.15, 15.75, 23.35, 23.95
    ]
    hanger_dist = nearest(warped_s, hanger_centers)
    hanger_run = falling_run(
        hanger_dist, 0.046, 1.16, 0.067, "Tyre keeper and post runoff"
    )

    hawse_dist = nearest(warped_s, hawse_centers)
    hawse_run = maximum(
        falling_run(hawse_dist, 1.337, 1.59, 0.081,
                    "Anchor chain rust run"),
        mul(falling_run(absolute(sub(hawse_dist, 0.157)),
                        1.382, 0.93, 0.042,
                        "Hawse shoulder runoff"), 0.76)
    )

    rail_dist = nearest(warped_s, standard_stations)
    rail_run = falling_run(
        rail_dist, 2.381, 0.77, 0.039, "Forecastle stay runoff"
    )

    stern_dist = nearest(warped_x, [-3.21, 3.33])
    stern_run = mul(
        falling_run(stern_dist, -0.106, 1.32, 0.074,
                    "Transom post runoff"), transom
    )

    # The tyre scrapes track the individual hanging heights.
    tyre_ring_distance = None
    tyre_contact = None
    keeper_run = None
    tyre_bead_distance = None

    for cs, cz, post_z, post_h in fender_positions:
        du = sub(s, cs)
        dv = sub(z, cz)
        r = distance2(du, dv)
        ring_dist = absolute(sub(r, 0.482))
        contact = inv(remap(r, 0.429, 0.716))
        bead_dist = minimum(absolute(sub(r, 0.366)),
                            absolute(sub(r, 0.461)))

        current_keeper = falling_run(
            absolute(sub(absolute(sub(warped_s, cs)), 0.30)),
            cz + 0.344, 0.70, 0.045, "Captive tyre hardware"
        )
        if tyre_ring_distance is None:
            tyre_ring_distance = ring_dist
            tyre_contact = contact
            keeper_run = current_keeper
            tyre_bead_distance = bead_dist
        else:
            tyre_ring_distance = minimum(tyre_ring_distance, ring_dist)
            tyre_contact = maximum(tyre_contact, contact)
            keeper_run = maximum(keeper_run, current_keeper)
            tyre_bead_distance = minimum(tyre_bead_distance, bead_dist)

    fitting_run = max_many(
        drain_stain,
        hanger_run,
        hawse_run,
        mul(rail_run, 0.69),
        keeper_run
    )

    fitting_run = mul(fitting_run, mul(side, vertical))
    fitting_run = maximum(fitting_run, stern_run)
    fitting_run = mul(fitting_run, mul(weather, nonrubber))
    fitting_run = mul(fitting_run, sub(1.0, mul(repair, 0.82)))

    # General weld runoff is confined to the lower side of the seam.
    # Broad intact fields between seams receive no random rust mask.
    seam_below = max_many(
        window(z, -0.529, -0.177, 0.029),
        window(z, 0.707, 1.016, 0.028),
        window(z, 1.938, 2.304, 0.029),
        window(z, -1.945, -1.578, 0.030)
    )

    vertical_butt = mul(
        inv(remap(butt, 0.003, 0.039)),
        mul(vertical_plate, remap(runoff, 0.50, 0.70))
    )
    seam_stain = mul(
        mul(seam_below, vertical_plate),
        mul(remap(thin_runs, 0.569, 0.710),
            remap(chalk, 0.525, 0.675))
    )
    seam_stain = mul(maximum(seam_stain, vertical_butt), weather)

    # Wear from crab pots, wire, nets and the swinging tyres.
    work_zone = mul(
        window(s, 1.06, 26.27, 0.62),
        window(z, -1.045, 0.192, 0.15)
    )
    working_side = add(0.39, mul(starboard, 0.61))
    pot_chafe = mul(mul(work_zone, working_side), side)
    pot_chafe = mul(
        pot_chafe,
        mul(remap(scuff_noise, 0.576, 0.732),
            remap(cloud, 0.419, 0.646))
    )

    tyre_contact = mul(tyre_contact, mul(side, nonrubber))
    ring_scour = mul(
        inv(remap(tyre_ring_distance, 0.027, 0.181)),
        tyre_contact
    )
    ring_scour = mul(
        ring_scour,
        maximum(remap(decay, 0.393, 0.654),
                mul(remap(scuff_noise, 0.475, 0.694), 0.81))
    )

    chafe = mul(maximum(pot_chafe, ring_scour), weather)
    chafe = mul(chafe, nonrubber)

    # Corrosion is seeded only at physical sources.
    edge_source = mul(
        mul(edge, max_many(fittings, patch, bracket)),
        remap(cloud, 0.423, 0.659)
    )
    foot_source = mul(
        dirt, mul(max_many(bracket, collar, fastener, keeper, patch),
                  remap(decay, 0.407, 0.682))
    )
    joint_source = mul(
        maximum(mul(weld_halo, 0.74), toe),
        mul(remap(chalk, 0.467, 0.657),
            remap(decay, 0.390, 0.681))
    )
    bolt_source = mul(fastener, remap(cloud, 0.330, 0.692))
    chafe_source = mul(chafe, remap(grain, 0.416, 0.664))

    source = max_many(
        mul(edge_source, 0.83),
        mul(foot_source, 0.93),
        mul(joint_source, 0.92),
        mul(bolt_source, 0.77),
        mul(chafe_source, 0.72),
        mul(fitting_run, 0.89),
        mul(seam_stain, 0.61)
    )

    source = mul(source, weather)
    source = mul(source, nonrubber)
    source = mul(source, sub(1.0, mul(anti, 0.67)))
    source = mul(source, sub(1.0, mul(repair, 0.86)))

    corrosion_breakup = add(mul(decay, 0.65), mul(grain, 0.35))
    oxidation = mul(
        source, remap(corrosion_breakup, 0.292, 0.632)
    )
    rust = remap(oxidation, 0.181, 0.656, "Broken iron oxide at joints")
    primer = mul(
        remap(source, 0.126, 0.436),
        inv(mul(rust, 0.93))
    )

    rust_body = color_mix(
        decay, rgba(0.049, 0.013, 0.005),
        rgba(0.218, 0.060, 0.015)
    )
    rust_color = color_mix(
        mul(grain, 0.73), rust_body,
        rgba(0.321, 0.095, 0.027)
    )

    stain = maximum(mul(fitting_run, 0.81), mul(seam_stain, 0.40))
    stain_color = color_mix(
        runoff, rgba(0.054, 0.022, 0.010),
        rgba(0.198, 0.060, 0.017)
    )

    base = color_mix(stain, base, stain_color,
                     "Downward iron-bearing runoff")
    base = color_mix(mul(primer, 0.55), base,
                     rgba(0.139, 0.049, 0.020), "Exposed old primer")
    base = color_mix(rust, base, rust_color, "Local oxidised steel")

    # Bright metal is restricted to genuine contact surfaces.
    hand_contact = mul(cap, mul(edge, add(0.23, mul(upper, 0.77))))
    guard_contact = mul(rub, mul(edge, mul(upper, 0.73)))
    chain_contact = mul(
        collar, mul(edge, remap(absolute(sub(z, 1.54)), 0.070, 0.180))
    )
    boot_contact = mul(walk, mul(upper, remap(cloud, 0.415, 0.641)))
    keeper_contact = mul(hard_metal, mul(edge, 0.61))

    contact = max_many(
        hand_contact, guard_contact, chain_contact,
        mul(boot_contact, 0.56), keeper_contact, chafe
    )
    contact = mul(contact, mul(weather, nonrubber))
    bare = mul(contact, remap(grain, 0.441, 0.657))
    bare = mul(bare, inv(mul(rust, 0.94)))

    steel_color = color_mix(
        grain, rgba(0.115, 0.128, 0.131),
        rgba(0.348, 0.366, 0.357)
    )
    base = color_mix(bare, base, steel_color, "Polished working steel")

    # Corners retain oily dirt and condensed brine.
    sheltered = mul(
        dirt, add(0.31, mul(cloud, 0.69))
    )
    near_deck = maximum(
        band(z, 0.012, 0.023, 0.13),
        band(z, 2.387, 0.022, 0.12)
    )
    mud = maximum(
        mul(sheltered, 0.83),
        mul(mul(near_deck, vertical), remap(cloud, 0.38, 0.69))
    )
    mud = mul(mud, mul(weather, nonrubber))

    if deck:
        mud = maximum(mud, mul(recess, 0.62))
        grease = mul(
            mul(walk, remap(chalk, 0.467, 0.652)),
            remap(runoff, 0.408, 0.666)
        )
        mud = maximum(mud, mul(grease, 0.72))

    base = color_mix(
        mul(mud, 0.62), base,
        rgba(0.014, 0.019, 0.016), "Oil, mud and grime in corners"
    )

    salt_zone = max_many(
        mul(band(z, -0.741, 0.041, 0.40), 0.94),
        mul(sheltered, 0.72),
        mul(near_deck, 0.43),
        mul(weld_halo, 0.31)
    )
    salt_pattern = mul(
        remap(add(mul(runoff, 0.52), mul(grain, 0.48)),
              0.534, 0.690),
        remap(chalk, 0.354, 0.626)
    )
    salt = mul(salt_zone, salt_pattern)
    salt = mul(salt, mul(weather, nonrubber))
    salt = mul(salt, inv(mul(anti, 0.90)))

    base = color_mix(
        mul(salt, 0.31), base,
        rgba(0.386, 0.405, 0.368), "Dried brine in sheltered seams"
    )

    # Separate irregular wet meniscus, accumulated scum and weed.
    scum_level = add(
        level, add(mul(sub(macro, 0.5), 0.129),
                   mul(sub(boot_noise, 0.5), 0.042))
    )
    meniscus = band(scum_level, -1.060, 0.012, 0.045)
    intertidal = band(scum_level, -1.08, 0.096, 0.205)
    weed = mul(
        intertidal,
        mul(remap(boot_noise, 0.384, 0.623),
            remap(decay, 0.342, 0.630))
    )
    weed = mul(weed, nonrubber)

    scum = mul(
        maximum(mul(meniscus, 0.85), mul(intertidal, 0.42)),
        remap(cloud, 0.31, 0.635)
    )
    scum = mul(scum, nonrubber)

    if not deck:
        weed_color = color_mix(
            boot_noise, rgba(0.013, 0.024, 0.009),
            rgba(0.079, 0.096, 0.027)
        )
        base = color_mix(mul(scum, 0.72), base,
                         rgba(0.052, 0.057, 0.028),
                         "Irregular waterline scum")
        base = color_mix(mul(weed, 0.88), base, weed_color,
                         "Thin intertidal growth")

    # Vulcanised tyre carcasses. Sidewall beads and fine cracking are
    # represented in relief, keeping the geometric budget on curvature.
    tire_grain = noise(
        vector_scale(obj, (10.2, 4.1, 4.1)),
        4.1, 3.6, 0.70, 0.13, "Weathered rubber"
    )
    tire_sidewall = remap(nx, 0.50, 0.97)
    bead = mul(inv(remap(tyre_bead_distance, 0.0024, 0.0081)),
               tire_sidewall)
    tire_cracks = mul(
        remap(tire_grain, 0.626, 0.749),
        remap(cloud, 0.428, 0.643)
    )

    tire_color = color_mix(
        tire_grain, rgba(0.0038, 0.0046, 0.0049),
        rgba(0.019, 0.022, 0.021)
    )
    tire_color = color_mix(
        mul(tire_sidewall, mul(chalk, 0.44)),
        tire_color, rgba(0.035, 0.037, 0.033)
    )
    tire_color = color_mix(mul(tire_cracks, 0.40), tire_color,
                           rgba(0.003, 0.0035, 0.0035))
    tire_color = color_mix(mul(bead, 0.18), tire_color,
                           rgba(0.041, 0.045, 0.041))
    base = color_mix(rubber, base, tire_color)

    # Wet enamel remains dielectric. Only actual exposed steel receives
    # a high metallic value.
    wet = max_many(
        mul(submerged, 0.88),
        mul(remap(chalk, 0.353, 0.641), 0.40),
        mul(runoff, 0.27),
        mul(mud, 0.52),
        mul(fitting_run, 0.48),
        mul(scum, 0.65)
    )

    rough = add(0.429, mul(grain, 0.155))
    rough = sub(rough, mul(wet, 0.221))
    rough = add(rough, mul(rust, 0.285))
    rough = add(rough, mul(salt, 0.173))
    rough = add(rough, mul(walk, 0.078))
    rough = sub(rough, mul(bare, 0.193))
    rough = sub(rough, mul(repair, 0.037))
    rough = blend(rubber, rough, add(0.478, mul(tire_grain, 0.232)))
    rough = maximum(0.158, minimum(0.925, rough))

    metallic = mul(bare, 0.92)
    metallic = mul(metallic, inv(mul(rust, 0.98)))
    metallic = mul(metallic, nonrubber)
    metallic = sat(metallic)

    # All fine fabrication detail is confined to the baked normal.
    # Weld crowns, weld toes and frame hollows are measured in metres.
    weld_ripple = add(0.82, mul(grain, 0.36))
    height = mul(mul(weld, 0.0048), weld_ripple)
    height = add(height, mul(weld_halo, 0.00065))
    height = sub(height, mul(toe, 0.00062))
    height = sub(height, dish)
    height = add(height, mul(sub(grain, 0.5), 0.00073))
    height = add(height, mul(sub(fine, 0.5), 0.00038))
    height = add(height, mul(rust, mul(decay, 0.00265)))
    height = add(height, mul(salt, 0.00058))
    height = add(height, mul(weed, 0.00132))
    height = sub(height, mul(chafe, 0.00092))
    height = add(height, mul(walk, mul(fine, 0.00096)))
    height = mul(height, sub(1.0, mul(decal, 0.91)))

    tire_height = add(
        mul(sub(tire_grain, 0.5), 0.00165),
        mul(bead, 0.00185)
    )
    tire_height = sub(tire_height, mul(tire_cracks, 0.00116))
    height = blend(rubber, height, tire_height)

    bump = node("ShaderNodeBump", "Plate dish, welds and coating relief")
    bump.inputs['Strength'].default_value = 0.79
    bump.inputs['Distance'].default_value = 1.0
    assign(bump.inputs['Height'], height)

    bsdf = node("ShaderNodeBsdfPrincipled", "Marine enamel and worn steel")
    assign(bsdf.inputs['Base Color'], base)
    assign(bsdf.inputs['Metallic'], metallic)
    assign(bsdf.inputs['Roughness'], rough)
    assign(bsdf.inputs['Normal'], bump.outputs['Normal'])

    output = node("ShaderNodeOutputMaterial")
    assign(output.inputs['Surface'], bsdf.outputs['BSDF'])

    # Arrange the dependency graph without a window or editor context.
    max_depth = max(depths.values())
    for n in nodes:
        column = depths.get(n.as_pointer(), 0)
        row = columns.get(column, 0)
        n.location = ((column - max_depth) * 225, -row * 215)
        columns[column] = row + 1

    return mat


# Every individual fabrication is a closed manifold. Establish consistent
# winding by edge adjacency and choose outward orientation by signed volume.
def orient_closed_components():
    edge_use = {}

    for fi, polygon in enumerate(faces):
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            key = (min(a, b), max(a, b))
            edge_use.setdefault(key, []).append((fi, a == key[0]))

    adjacency = [[] for _ in faces]

    for key, uses in edge_use.items():
        if len(uses) != 2:
            raise RuntimeError("Non-manifold fabrication edge " + str(key))
        (a, da), (b, db) = uses
        parity = da == db
        adjacency[a].append((b, parity))
        adjacency[b].append((a, parity))

    state = [None] * len(faces)
    positions = [Vector(p) for p in verts]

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
                    raise RuntimeError("Inconsistent fabrication winding")

        origin = positions[faces[component[0]][0]]
        volume6 = 0.0

        for fi in component:
            polygon = faces[fi]
            a = positions[polygon[0]] - origin
            winding = -1.0 if state[fi] else 1.0

            for k in range(1, len(polygon) - 1):
                b = positions[polygon[k]] - origin
                c = positions[polygon[k + 1]] - origin
                volume6 += winding * a.dot(b.cross(c))

        if abs(volume6) < 1.0e-12:
            raise RuntimeError("Zero-volume fabrication")

        reverse_component = volume6 < 0.0
        for fi in component:
            if state[fi] ^ reverse_component:
                faces[fi].reverse()


orient_closed_components()

if tri_count() > 30000:
    raise RuntimeError("NorthboundHull exceeds the triangle limit")

shell_material = create_material("Shell", False)
deck_material = create_material("Deck", True)

# One still mesh, one shared texture allocation and two material slots.
mesh = bpy.data.meshes.new("NorthboundHull")
mesh.materials.append(shell_material)
mesh.materials.append(deck_material)

bm = bmesh.new()

detail_layer = bm.faces.layers.float.new("detail")
finish_layer = bm.faces.layers.float.new("finish")
edge_layer = bm.verts.layers.float.new("edge_wear")
dirt_layer = bm.verts.layers.float.new("dirt_trap")

bm_verts = []
for p, (edge_value, dirt_value) in zip(verts, vertex_data):
    v = bm.verts.new(p)
    v[edge_layer] = edge_value
    v[dirt_layer] = dirt_value
    bm_verts.append(v)

bm.verts.ensure_lookup_table()

for ids, settings in zip(faces, face_data):
    mat_index, detail, finish, smooth = settings
    f = bm.faces.new([bm_verts[i] for i in ids])
    f.material_index = mat_index
    f[detail_layer] = detail
    f[finish_layer] = finish
    f.smooth = smooth

bm.normal_update()

for e in bm.edges:
    if not e.is_manifold:
        raise RuntimeError("Open edge in finished hull")

    f0, f1 = e.link_faces
    finish0 = int(round(f0[finish_layer]))
    finish1 = int(round(f1[finish_layer]))

    if not f0.smooth or not f1.smooth:
        e.smooth = False
    elif f0.material_index != f1.material_index:
        e.smooth = False
    else:
        threshold = math.radians(49.0)

        if finish0 == RUBBER and finish1 == RUBBER:
            threshold = math.radians(72.0)
        elif finish0 == COLLAR and finish1 == COLLAR:
            threshold = math.radians(60.0)
        elif finish0 == CAP and finish1 == CAP:
            threshold = math.radians(58.0)
        elif finish0 == FASTENER or finish1 == FASTENER:
            threshold = math.radians(35.0)

        e.smooth = e.calc_face_angle(0.0) < threshold

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 30000:
    raise RuntimeError("Final triangulated hull exceeds 30000 triangles")

detail_attribute = mesh.attributes.get("detail")
if (detail_attribute is None or
        detail_attribute.domain != 'FACE' or
        detail_attribute.data_type != 'FLOAT'):
    raise RuntimeError("Missing face-domain detail attribute")

hull = bpy.data.objects.new("NorthboundHull", mesh)
bpy.context.scene.collection.objects.link(hull)

hull.location = (0.0, 0.0, 0.0)
hull.rotation_euler = (0.0, 0.0, 0.0)
hull.scale = (1.0, 1.0, 1.0)

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((5.6, -49.1, -0.76), (24.8, 15.2, 9), 1),    # port
    ((-24.8, -49.1, -0.76), (-5.6, 15.2, 9), 1),    # star
    ((-4.8, 1.2, -0.76), (4.8, 20.2, 9), 1),    # stern
    ((-4.8, -54.1, -0.76), (4.8, -35.1, 9), 1),    # bow
    ((-4.8, -34.1, 6.3), (4.8, 0.2, 26), 1),    # above
    ((-4, -25, 0.8), (4, -11.2, 2.3), 1),    # deck
    ((3.6, -11, 0.8), (4.3, -0.5, 2.2), 1),    # alleyP
    ((-4.3, -11, 0.8), (-3.6, -0.5, 2.2), 1),    # alleyS
    ((-3.2, -32.5, 3.1), (3.2, -26, 4.4), 1),    # fore
    ((-13.8, -42.1, -10.2), (13.8, 8.2, -4.9), 0.35),    # sea
    ((5.4, -42.1, -4.2), (13.8, 8.2, -1.36), 0.35),    # seaP
    ((-13.8, -42.1, -4.2), (-5.4, 8.2, -1.36), 0.35),    # seaS
    ((-3.8, -33, 0.8), (3.8, -25.9, 2.1), 1),    # store
]
