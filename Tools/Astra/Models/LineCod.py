import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(174931)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp

# Anatomical construction coordinates are millimetres.
# X runs from dorsal to ventral, s from snout to caudal edge.
vertices = []
faces = []
pigments = []
dermis = []
details = []
ocular = []
lateral = []
tissues = []
sharp_edges = set()
seam_edges = set()
upper_panels = []
lower_panels = []


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gauss(x, c, w):
    return exp(-((x - c) / w) ** 2)


def mix(a, b, t):
    return tuple(lerp(a[i], b[i], clamp(t)) for i in range(3))


def shade(c, f):
    return tuple(max(0.0, v * f) for v in c)


def interp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for a, b in zip(table, table[1:]):
        if x <= b[0]:
            return lerp(a[1], b[1], (x - a[0]) / (b[0] - a[0]))
    return table[-1][1]


def interp_color(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for a, b in zip(table, table[1:]):
        if x <= b[0]:
            return mix(a[1], b[1], (x - a[0]) / (b[0] - a[0]))
    return table[-1][1]


def station_sample(table, x):
    if x <= table[0][0]:
        return table[0][1:]
    for a, b in zip(table, table[1:]):
        if x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return tuple(lerp(a[j], b[j], t) for j in range(1, len(a)))
    return table[-1][1:]


def cubic(a, b, c, d, t):
    return b + 0.5 * t * (
        c - a + t * (
            2.0 * a - 5.0 * b + 4.0 * c - d
            + t * (3.0 * (b - c) + d - a)
        )
    )


def curve_sample(path, t):
    q = clamp(t) * (len(path) - 1)
    i = min(len(path) - 2, int(q))
    f = q - i
    a = path[max(0, i - 1)]
    b = path[i]
    c = path[i + 1]
    d = path[min(len(path) - 1, i + 2)]
    return tuple(cubic(a[j], b[j], c[j], d[j], f)
                 for j in range(len(b)))


line_path = [
    (0, -9.0), (90, -15.2), (108, -18.0),
    (124, -21.0), (137, -22.5), (151, -22.2),
    (165, -20.9), (180, -18.1), (195, -14.1),
    (212, -10.0), (230, -7.1), (248, -5.8),
    (268, -4.9), (294, -4.0), (320, -3.0),
    (345, -1.9), (369, -0.9), (390, -0.05),
    (410, 0.75), (425, 1.32), (480, 2.5)
]


def line_x(s):
    return interp(line_path, s)


def V(x, s, z, color, spots=0.0, line=0.0, ray=0.0,
      fin=0.0, rough=0.46, eye=(2.0, 0.0, 0.0), skin=0.0,
      fin_r=0.0, teeth=0.0, belly=0.0):
    i = len(vertices)
    vertices.append(Vector((x, s, z)))
    pigments.append(tuple(color))
    dermis.append((spots, x - line_x(s), skin))
    details.append((ray, fin, rough))
    ocular.append(tuple(eye))
    lateral.append(line)
    tissues.append((fin_r, teeth, belly))
    return i


def F(*ids):
    ring = []
    for i in ids:
        if not ring or ring[-1] != i:
            ring.append(i)
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring.pop()
    if len(ring) >= 3 and len(set(ring)) == len(ring):
        faces.append(tuple(ring))


def sharp(a, b):
    sharp_edges.add(tuple(sorted((a, b))))


def seam(a, b):
    seam_edges.add(tuple(sorted((a, b))))


def seam_path(path):
    for a, b in zip(path, path[1:]):
        seam(a, b)


def bridge(a, b):
    assert len(a) == len(b)
    for j in range(len(a)):
        k = (j + 1) % len(a)
        F(a[j], a[k], b[k], b[j])


def cap(ring, anchor=0):
    r = ring[anchor:] + ring[:anchor]
    for i in range(1, len(r) - 1):
        F(r[0], r[i], r[i + 1])


def closed_loft(rings):
    for a, b in zip(rings, rings[1:]):
        bridge(a, b)
    cap(rings[0])
    cap(rings[-1])


def add_panel(ids, panels):
    F(*ids)
    if panels is not None:
        panels.append(tuple(ids))


def zipper(a, au, b, bu, panels=None):
    i = 0
    j = 0
    while i < len(a) - 1 or j < len(b) - 1:
        aa = au[i + 1] if i + 1 < len(a) else 2.0
        bb = bu[j + 1] if j + 1 < len(b) else 2.0
        if abs(aa - bb) < 0.00001:
            add_panel((a[i], a[i + 1], b[j + 1], b[j]), panels)
            i += 1
            j += 1
        elif aa < bb:
            add_panel((a[i], a[i + 1], b[j]), panels)
            i += 1
        else:
            add_panel((a[i], b[j + 1], b[j]), panels)
            j += 1


# Broad anterior trunk, slightly curved centerline and compressed underside.
sections = [
    (52,  -29.8, 47.8, 31.0, 31.9, 1.70),
    (58,  -31.2, 50.0, 31.7, 32.6, 1.14),
    (65,  -32.8, 52.2, 32.4, 33.3, 0.71),
    (71,  -33.9, 54.0, 32.8, 34.0, 0.42),
    (84,  -36.0, 57.7, 33.5, 35.0, 0.09),
    (100, -38.0, 61.2, 34.0, 36.3, 0.00),
    (116, -39.1, 63.7, 34.4, 37.5, 0.00),
    (126, -39.7, 64.9, 34.5, 38.2, 0.00),
    (136, -40.1, 65.2, 34.5, 38.5, 0.00),
    (146, -40.0, 64.9, 34.4, 38.5, 0.00),
    (165, -39.6, 63.2, 34.0, 37.9, 0.00),
    (187, -38.7, 59.0, 33.3, 36.2, 0.00),
    (212, -37.4, 52.1, 32.0, 34.0, 0.00),
    (238, -35.5, 44.6, 30.1, 31.6, 0.10),
    (265, -33.2, 37.7, 27.6, 28.9, 0.20),
    (294, -30.1, 30.5, 24.5, 25.8, 0.35),
    (320, -26.9, 24.6, 21.6, 22.7, 0.45),
    (345, -22.7, 19.8, 18.8, 19.4, 0.65),
    (369, -18.1, 16.5, 16.1, 16.2, 0.85),
    (390, -13.8, 13.9, 13.5, 12.9, 1.05),
    (410, -10.8, 12.4, 11.7, 10.5, 1.35),
    (425, -9.6, 12.4, 10.7, 8.7, 1.60)
]


def section(s):
    return station_sample(sections, s)


def outline(s, side):
    d, v, c, h, floor = section(s)
    return d if side < 0 else v


def body_u(x, s):
    d, v, c, h, floor = section(s)
    return clamp((x - d) / (v - d))


up_profile = [
    (0.0, 0.0), (0.012, 0.166), (0.035, 0.286),
    (0.063, 0.412), (0.106, 0.556), (0.150, 0.674),
    (0.200, 0.782), (0.255, 0.868), (0.310, 0.933),
    (0.385, 0.982), (0.440, 1.0), (0.500, 0.998),
    (0.550, 0.990), (0.620, 0.969), (0.710, 0.918),
    (0.775, 0.851), (0.830, 0.762), (0.880, 0.645),
    (0.925, 0.514), (0.963, 0.354), (0.989, 0.193),
    (1.0, 0.0)
]

down_profile = [
    (0.0, 0.0), (0.042, 0.355), (0.145, 0.706),
    (0.270, 0.920), (0.340, 0.984), (0.416, 1.0),
    (0.550, 1.0), (0.650, 0.999), (0.710, 0.991),
    (0.770, 0.973), (0.840, 0.895), (0.930, 0.629),
    (0.986, 0.277), (1.0, 0.0)
]

head_u = [
    0.0, 0.012, 0.043, 0.079, 0.118, 0.163,
    0.216, 0.270, 0.326, 0.355, 0.385, 0.443,
    0.490, 0.550, 0.607, 0.665, 0.720, 0.774,
    0.825, 0.879, 0.925, 0.963, 0.989, 1.0
]
head_l = [
    0.0, 0.042, 0.145, 0.270, 0.416, 0.550,
    0.710, 0.840, 0.940, 0.986, 1.0
]
body_upper = [
    0.0, 0.035, 0.106, 0.20, 0.31, 0.44,
    0.575, 0.71, 0.83, 0.925, 0.979, 1.0
]
body_lower = [0.0, 0.045, 0.16, 0.34, 0.575, 0.77, 0.93, 1.0]

jaw_index = head_u.index(0.550)
lower_jaw_index = head_l.index(0.550)
eye_end = head_u.index(0.443)


def skull_relief(x, s, u):
    mask = smooth(13.0, 34.0, s) * (1.0 - smooth(95.0, 128.0, s))
    mask *= smooth(0.0, 0.095, u) * (1.0 - smooth(0.8, 1.0, u))
    flat = -1.46 * gauss(u, 0.416, 0.17) * gauss(s, 53, 29)
    hollow = -2.63 * gauss(x, -16.1, 7.2) * gauss(s, 65.8, 11.0)
    brow = 1.35 * gauss(x, -16.3, 5.0) * gauss(s, 49.8, 12.7)
    ridge_x = 0.30 + 0.094 * (s - 54.0) + 0.012 * (s - 54.0) ** 2
    ridge = 2.18 * gauss(x, ridge_x, 3.85) * gauss(s, 56.0, 16.7)
    cheek = 3.26 * gauss(x, 11.2, 16.4) * gauss(s, 77.1, 16.1)
    cheek_dip = -0.86 * gauss(x, -2.5, 5.7) * gauss(s, 71.0, 9.3)
    return mask * (flat + hollow + brow + ridge + cheek + cheek_dip)


def flank_z(x, s, top=True):
    d, v, c, h, floor = section(s)
    u = clamp((x - d) / (v - d))
    if top:
        z = c + h * interp(up_profile, u)
        z += skull_relief(x, s, u)
        z += 0.68 * gauss(u, 0.754, 0.128) * gauss(s, 143, 55)
        return z
    z = c - (c - floor) * interp(down_profile, u)
    z += 0.92 * gauss(x, 8.0, 16.5) * gauss(s, 166.0, 38.0)
    return z


skin_palette = [
    (0.00, (0.082, 0.085, 0.037)),
    (0.09, (0.125, 0.126, 0.053)),
    (0.20, (0.183, 0.171, 0.070)),
    (0.32, (0.246, 0.221, 0.103)),
    (0.44, (0.321, 0.283, 0.157)),
    (0.55, (0.397, 0.353, 0.230)),
    (0.65, (0.492, 0.459, 0.344)),
    (0.76, (0.612, 0.576, 0.486)),
    (0.88, (0.719, 0.670, 0.591)),
    (1.00, (0.778, 0.727, 0.647))
]


def skin_color(u, s, top=True):
    col = interp_color(skin_palette, u)
    head = (1.0 - smooth(42.0, 133.0, s)) * (1.0 - smooth(0.4, 0.83, u))
    col = shade(col, 1.0 - 0.16 * head)
    pink = 0.23 * smooth(0.65, 0.94, u) * gauss(s, 119.0, 83.0)
    col = mix(col, (0.712, 0.591, 0.546), pink)
    return col if top else shade(col, 0.974)


def spot_amount(u, s):
    return (1.0 - smooth(0.34, 0.774, u)) * (
        0.83 + 0.17 * smooth(5.0, 53.0, s)
    )


def skin_vertex(x, s, z, u, top=True, color=None,
                line_strength=0.0, spot_mult=1.0):
    if color is None:
        color = skin_color(u, s, top)
    return V(
        x, s, z, color,
        spots=spot_amount(u, s) * spot_mult,
        line=line_strength,
        skin=1.0,
        rough=0.462 + 0.048 * (1.0 - smooth(48.0, 130.0, s)),
        belly=smooth(0.61, 0.91, u)
    )


# The inner cheek step is shallow and disappears towards the crown.
pre_arc = [
    (0.0, 83.0), (0.08, 81.2), (0.16, 82.4),
    (0.27, 87.0), (0.385, 93.7), (0.49, 97.7),
    (0.55, 98.1), (0.665, 94.6), (0.774, 87.8),
    (0.879, 81.6), (0.963, 78.3), (1.0, 77.1)
]

gill_arc = [
    (0.0, 109.0), (0.043, 106.8), (0.079, 107.1),
    (0.118, 109.5), (0.163, 114.4), (0.216, 121.8),
    (0.270, 129.0), (0.326, 133.4), (0.355, 134.5),
    (0.385, 134.9), (0.443, 134.2), (0.490, 133.1),
    (0.550, 131.1), (0.607, 128.4), (0.665, 124.8),
    (0.720, 120.4), (0.774, 115.4), (0.825, 110.3),
    (0.879, 105.4), (0.925, 101.6), (0.963, 98.8),
    (0.989, 97.4), (1.0, 96.9)
]

head_stations = [
    52, 58, 65, 71, 78, 89, 91, 92, 94,
    110, 119, 124, 127, 128, 129, 130,
    131, 132, 133, 135, 140, 148, 150, 158
]

edge_offsets = {
    124: -5.8, 127: -2.35, 128: -1.10,
    129: -0.33, 130: 0.0, 131: -0.21,
    132: -0.84, 133: -1.71, 135: -1.26,
    140: 1.65, 148: 8.65
}

edge_lifts = {
    124: 2.13, 127: 2.68, 128: 2.72,
    129: 2.49, 130: 1.97, 131: 1.31,
    132: 0.84, 133: 0.59, 135: -0.52,
    140: -0.42, 148: -0.03
}


def anatomical_station(q, u, top):
    pre = interp(pre_arc, u)
    gill = interp(gill_arc, u)
    active = smooth(0.015, 0.145, u) * (1.0 - smooth(0.90, 0.999, u))
    if not top:
        active *= 0.14
    if q <= 71:
        return float(q)
    if q <= 91:
        return lerp(71.0, pre, (q - 71.0) / 20.0)
    if q <= 94:
        return pre + (q - 91.0) * 0.76
    if q < 124:
        return lerp(pre + 2.28, gill - 5.8, (q - 94.0) / 30.0)
    if q <= 148:
        regular = lerp(-5.8, 8.65, (q - 124.0) / 24.0)
        return gill + lerp(regular, edge_offsets[q], active)
    if q == 150:
        return interp([
            (0.0, 130.0), (0.12, 134.0), (0.27, 145.0),
            (0.385, 150.0), (0.55, 149.0),
            (0.78, 142.0), (1.0, 135.0)
        ], u)
    return float(q)


def head_point(q, u, top):
    s = anatomical_station(q, u, top)
    d, v, c, h, floor = section(s)
    x = lerp(d, v, u)
    z = flank_z(x, s, top)

    if u == 0.0 and q >= 150:
        return skin_vertex(x, s, c + (1.58 if top else -1.58),
                           u, top, line_strength=0.0)

    active = smooth(0.014, 0.15, u) * (1.0 - smooth(0.90, 0.998, u))
    factor = active * (1.0 if top else 0.24)
    pre_factor = smooth(0.11, 0.31, u) * (1.0 - smooth(0.75, 0.945, u))
    pre_factor *= 1.0 if top else 0.24
    lift = 0.0
    tone = 1.0
    density = 1.0
    membrane = 0.0
    shadow = 0.0

    if q == 78:
        lift = 0.33 * pre_factor
    elif q == 89:
        lift = 0.79 * pre_factor
        tone += 0.015 * pre_factor
    elif q == 91:
        lift = 0.96 * pre_factor
    elif q == 92:
        lift = 0.35 * pre_factor
        tone -= 0.047 * pre_factor
    elif q == 94:
        lift = -0.06 * pre_factor
        tone -= 0.022 * pre_factor
    elif q == 110:
        lift = 1.13 * factor
    elif q == 119:
        lift = 1.82 * factor
    elif q in edge_lifts:
        lift = edge_lifts[q] * factor
        membrane = {
            127: 0.020, 128: 0.068, 129: 0.163,
            130: 0.30, 131: 0.37, 132: 0.21
        }.get(q, 0.0) * factor
        shadow = {
            132: 0.05, 133: 0.29, 135: 0.56,
            140: 0.13, 148: 0.012
        }.get(q, 0.0) * factor
        density -= {
            128: 0.09, 129: 0.23, 130: 0.46,
            131: 0.66, 132: 0.72, 133: 0.60,
            135: 0.49, 140: 0.12
        }.get(q, 0.0) * factor

    if top:
        z += lift
    else:
        z = max(floor, z - lift)

    col = shade(skin_color(u, s, top), tone)
    col = mix(col, (0.584, 0.499, 0.366), membrane)
    col = mix(col, (0.077, 0.046, 0.028), shadow)
    line_strength = {
        140: 0.015, 148: 0.63, 150: 0.91, 158: 1.0
    }.get(q, 0.0)

    return skin_vertex(x, s, z, u, top, col, line_strength, density)


head_rows = {}
for q in head_stations:
    up = [head_point(q, u, True) for u in head_u]
    lo = [head_point(q, 0.0, False) if q >= 150 else up[0]]
    lo += [head_point(q, u, False) for u in head_l[1:-1]]
    lo += [up[-1]]
    head_rows[q] = (up, lo)


def join_head_rows(a, b, eye_interval):
    for side, panels, cut in [
        (0, upper_panels, (2, eye_end)),
        (1, lower_panels, (1, 4))
    ]:
        aa = a[side]
        bb = b[side]
        for j in range(len(aa) - 1):
            if eye_interval and cut[0] <= j < cut[1]:
                continue
            add_panel((aa[j], aa[j + 1], bb[j + 1], bb[j]), panels)


for qa, qb in zip(head_stations, head_stations[1:]):
    join_head_rows(head_rows[qa], head_rows[qb], qa < 71)
    if qa == 148:
        F(head_rows[qa][0][0], head_rows[qb][0][0], head_rows[qb][1][0])
    if qb <= 148:
        seam(head_rows[qa][0][0], head_rows[qb][0][0])
    seam(head_rows[qa][0][-1], head_rows[qb][0][-1])


# The median fins are extensions of the trunk surface.
dorsal_intervals = [(130.0, 206.0), (211.0, 315.0), (321.0, 390.0)]
anal_intervals = [(211.0, 315.0), (321.0, 390.0)]

root_edges = {-1: [], 1: []}
for q in (150, 158):
    up, lo = head_rows[q]
    root_edges[-1].append((vertices[up[0]].y, up[0], lo[0]))

previous_up, previous_lo = head_rows[158]
previous_u = head_u
previous_l = head_l

body_stations = [182, 206, 211, 237, 264, 291, 315, 321, 345, 369, 390, 410]

previous_s = 158.0
for s in body_stations:
    d, v, c, h, floor = section(s)
    split_back = s <= 390
    split_belly = 211 <= s <= 390
    up = []

    for u in body_upper:
        x = lerp(d, v, u)
        z = flank_z(x, s, True)
        if (u == 0.0 and split_back) or (u == 1.0 and split_belly):
            z = c + 1.58
        up.append(skin_vertex(x, s, z, u, True, line_strength=1.0))

    if split_back:
        lo = [skin_vertex(d, s, c - 1.58, 0.0, False, line_strength=1.0)]
    else:
        lo = [up[0]]

    for u in body_lower[1:-1]:
        x = lerp(d, v, u)
        z = flank_z(x, s, False)
        lo.append(skin_vertex(x, s, z, u, False, line_strength=1.0))

    if split_belly:
        lo.append(skin_vertex(v, s, c - 1.58, 1.0, False, line_strength=1.0))
    else:
        lo.append(up[-1])

    zipper(previous_up, previous_u, up, body_upper, upper_panels)
    zipper(previous_lo, previous_l, lo, body_lower, lower_panels)

    for side, endpoint, intervals in [
        (-1, 0, dorsal_intervals), (1, -1, anal_intervals)
    ]:
        pa = previous_up[endpoint]
        pb = previous_lo[endpoint]
        a = up[endpoint]
        b = lo[endpoint]
        old_split = pa != pb
        new_split = a != b
        within = any(
            previous_s >= start - 0.001 and s <= end + 0.001
            for start, end in intervals
        )

        if old_split and new_split:
            if not within:
                F(pa, a, b, pb)
                seam(pa, a)
        elif old_split:
            F(pa, a, pb)
            seam(pa, a)
        elif new_split:
            F(pa, a, b)
            seam(pa, a)
        else:
            seam(pa, a)

        if new_split:
            root_edges[side].append((float(s), a, b))

    previous_up, previous_lo = up, lo
    previous_u, previous_l = body_upper, body_lower
    previous_s = float(s)

peduncle_up = previous_up
peduncle_lo = previous_lo


# The thick upper muzzle projects beyond the shorter mandible.
upper_front = [
    (0.0,   0.5,  3.8, 27.4,  1.0,  1.0),
    (0.65, -4.8,  5.1, 27.5,  9.7,  8.9),
    (2.0,  -8.5,  5.9, 27.7, 14.1, 12.9),
    (5.0, -12.3,  6.8, 27.9, 18.0, 16.6),
    (9.0, -15.4,  7.8, 28.2, 20.9, 19.3),
    (14.0,-18.4,  8.8, 28.6, 23.5, 21.7),
    (21.0,-21.2,  9.9, 29.0, 25.9, 23.8),
    (29.0,-24.0, 11.0, 29.6, 28.0, 25.6),
    (32.0,-24.9, 11.3, 29.8, 28.6, 26.1),
    (38.0,-26.5, 11.9, 30.2, 29.7, 27.1),
    (45.0,-28.2, 12.5, 30.6, 30.8, 28.1),
    (52.0,-29.8, 12.88,31.0, 31.581, 29.30)
]

lower_front = [
    (8.5,  12.65, 16.5, 27.5,  1.1,  1.0),
    (9.4,  12.90, 21.2, 27.6, 10.0,  9.2),
    (11.5, 13.27, 25.0, 27.8, 13.9, 12.8),
    (14.0, 13.62, 28.1, 28.0, 17.1, 15.8),
    (21.0, 14.04, 33.5, 28.6, 22.5, 20.7),
    (29.0, 14.28, 38.1, 29.3, 26.0, 23.9),
    (32.0, 14.21, 39.7, 29.5, 26.9, 24.7),
    (38.0, 13.97, 42.4, 30.0, 28.6, 26.2),
    (45.0, 13.48, 45.4, 30.6, 30.3, 27.8),
    (52.0, 12.88, 47.8, 31.0, 31.581, 29.30)
]

oral_dark = (0.043, 0.021, 0.016)
oral_warm = (0.210, 0.100, 0.081)
oral_pink = (0.472, 0.270, 0.222)
upper_lip = (0.449, 0.343, 0.249)
lower_lip = (0.621, 0.493, 0.378)

upper_rel = [u / 0.55 for u in head_u[:jaw_index + 1]]
upper_rel_down = [u / 0.55 for u in head_l[:lower_jaw_index + 1]]
lower_rel = [(u - 0.55) / 0.45 for u in head_u[jaw_index:]]
lower_rel_down = [(u - 0.55) / 0.45 for u in head_l[lower_jaw_index:]]

inner_f = [0.973, 0.919, 0.831, 0.649, 0.345, 0.0,
           -0.345, -0.649, -0.831, -0.919, -0.973]


def muzzle_profile(t, upper, top, s):
    if upper:
        u = t * 0.55
        f0 = sqrt(max(0.0, t * (2.0 - t)))
        f0 -= 0.019 * gauss(t, 0.854, 0.086)
        f0 += 0.009 * gauss(t, 0.974, 0.052)
    else:
        u = 0.55 + t * 0.45
        f0 = sqrt(max(0.0, 1.0 - t * t))
        f0 -= 0.021 * gauss(t, 0.155, 0.085)
        f0 += 0.009 * gauss(t, 0.038, 0.055)
    f1 = interp(up_profile if top else down_profile, u)
    f1 /= 0.990 if top else 1.0
    return lerp(f0, f1, smooth(12.0, 52.0, s))


def muzzle_vertex(s, t, upper, top):
    a, b, c, h, lo = station_sample(upper_front if upper else lower_front, s)
    u = t * 0.55 if upper else 0.55 + 0.45 * t
    x = lerp(a, b, t)
    f = muzzle_profile(t, upper, top, s)
    z = c + (h if top else -lo) * f

    proximity = t if upper else 1.0 - t
    envelope = smooth(0.73, 1.0, proximity) * (1.0 - smooth(39.0, 52.0, s))
    roll = (0.43 + 0.13 * sin(s * 0.29 + (0.0 if upper else 1.18))) * envelope

    if top:
        z += skull_relief(x, s, u) + roll
    else:
        z = max(0.29, z - roll * 0.59)

    col = mix(skin_color(u, s, top), upper_lip if upper else lower_lip,
              envelope * (0.70 if upper else 0.61))

    return skin_vertex(
        x, s, z, u, top, col,
        spot_mult=(1.0 - 0.92 * envelope) * (1.0 if upper else 0.30)
    )


def oral_wall(s, upper):
    a, b, c, h, lo = station_sample(upper_front if upper else lower_front, s)
    m = b if upper else a
    fade = 1.0 - smooth(41.0, 52.0, s)
    wall = []
    for j, f in enumerate(inner_f):
        w = abs(f)
        z = c + f * (h if f >= 0.0 else lo)
        curl = (0.22 + 0.77 * (1.0 - w)) * fade
        curl += 0.19 * gauss(w, 0.81, 0.13) * fade
        x = m + (-curl if upper else curl)
        if w > 0.95:
            x = m + (0.23 if upper else -0.22) * fade
        col = mix(oral_dark, oral_warm, smooth(0.47, 0.91, w))
        col = mix(col, oral_pink, 0.72 * smooth(0.80, 0.98, w))
        col = mix(col, upper_lip if upper else lower_lip,
                  0.51 * smooth(0.92, 0.983, w))
        teeth = 0.0
        if j in (1, 9):
            teeth = smooth(5.0, 13.0, s) * (1.0 - smooth(34.0, 47.0, s))
            teeth *= 1.0 if upper else 0.35
        wall.append(V(x, s, z, col, rough=0.417, teeth=teeth))
    return wall


upper_rows = {}
lower_rows = {}
for row in upper_front[1:-1]:
    s = row[0]
    up = [muzzle_vertex(s, t, True, True) for t in upper_rel]
    lo = [up[0]] + [muzzle_vertex(s, t, True, False)
                    for t in upper_rel_down[1:]]
    upper_rows[s] = (up, lo, oral_wall(s, True))

for row in lower_front[1:-1]:
    s = row[0]
    up = [muzzle_vertex(s, t, False, True) for t in lower_rel]
    lo = [muzzle_vertex(s, t, False, False)
          for t in lower_rel_down[:-1]] + [up[-1]]
    lower_rows[s] = (up, lo, oral_wall(s, False))

first_up, first_lo = head_rows[52]
partition = []
for f in inner_f:
    c = 31.0
    h = vertices[first_up[jaw_index]].z - c
    b = c - vertices[first_lo[lower_jaw_index]].z
    partition.append(V(
        vertices[first_up[jaw_index]].x, 52.0, c + f * (h if f >= 0 else b),
        oral_dark, rough=0.414
    ))

upper_rows[52.0] = (
    first_up[:jaw_index + 1], first_lo[:lower_jaw_index + 1], partition
)
lower_rows[52.0] = (
    first_up[jaw_index:], first_lo[lower_jaw_index:], partition
)

upper_keys = sorted(upper_rows)
lower_keys = sorted(lower_rows)


def muzzle_ring(row, upper):
    up, lo, inner = row
    if upper:
        return up + inner + list(reversed(lo[1:]))
    return up + list(reversed(lo[:-1])) + list(reversed(inner))


# A pair of apertures receives the sculpted nostrils.
# The upper and lower oral linings meet at an integral soft palate.
for qa, qb in zip(upper_keys, upper_keys[1:]):
    aa, bb = upper_rows[qa], upper_rows[qb]
    for side, panels, cut in [
        (0, upper_panels, (2, eye_end)),
        (1, lower_panels, (1, 4))
    ]:
        a, b = aa[side], bb[side]
        for j in range(len(a) - 1):
            if qa >= 38.0 and cut[0] <= j < cut[1]:
                continue
            if side == 0 and 21.0 <= qa < 38.0 and 5 <= j < 8:
                continue
            add_panel((a[j], a[j + 1], b[j + 1], b[j]), panels)

    a = [aa[0][-1]] + aa[2] + [aa[1][-1]]
    b = [bb[0][-1]] + bb[2] + [bb[1][-1]]
    for j in range(len(a) - 1):
        if qa >= 14.0 and j in (5, 6):
            continue
        F(a[j], a[j + 1], b[j + 1], b[j])

    seam(aa[0][0], bb[0][0])
    seam(aa[1][-1], bb[1][-1])


for qa, qb in zip(lower_keys, lower_keys[1:]):
    aa, bb = lower_rows[qa], lower_rows[qb]

    for side, panels in [(0, upper_panels), (1, lower_panels)]:
        a, b = aa[side], bb[side]
        for j in range(len(a) - 1):
            if qa == 11.5 and j == len(a) - 2:
                continue
            add_panel((a[j], a[j + 1], b[j + 1], b[j]), panels)

    a = [aa[0][0]] + aa[2] + [aa[1][0]]
    b = [bb[0][0]] + bb[2] + [bb[1][0]]
    for j in range(len(a) - 1):
        if qa >= 14.0 and j in (5, 6):
            continue
        F(a[j], a[j + 1], b[j + 1], b[j])

    seam(aa[0][-1], bb[0][-1])
    seam(aa[1][0], bb[1][0])

for upper, rows, keys, position in [
    (True, upper_rows, upper_keys, (0.84, 0.0, 27.42)),
    (False, lower_rows, lower_keys, (15.19, 8.50, 27.50))
]:
    ring = muzzle_ring(rows[keys[0]], upper)
    pole = V(*position, upper_lip if upper else lower_lip,
             skin=0.31, rough=0.462)
    for i in range(len(ring)):
        F(ring[i], ring[(i + 1) % len(ring)], pole)


# Continuous oral floor and throat.
floor_stations = [14.0, 21.0, 29.0, 32.0, 38.0, 45.0, 52.0]
for sa, sb in zip(floor_stations, floor_stations[1:]):
    ua, ub = upper_rows[sa][2], upper_rows[sb][2]
    la, lb = lower_rows[sa][2], lower_rows[sb][2]
    for index in (4, 6):
        F(ua[index], ub[index], lb[index], la[index])

ua = upper_rows[14.0][2]
la = lower_rows[14.0][2]
F(ua[4], ua[5], la[5], la[4])
F(ua[5], ua[6], la[6], la[5])


# Surface interpolation used for the maxilla and paired fins.
def triangle_interpolate(p, q, a, b, c, axis0, axis1, result_axis):
    den = ((b[axis1] - c[axis1]) * (a[axis0] - c[axis0])
           + (c[axis0] - b[axis0]) * (a[axis1] - c[axis1]))
    if abs(den) < 0.0000001:
        return None
    u = ((b[axis1] - c[axis1]) * (p - c[axis0])
         + (c[axis0] - b[axis0]) * (q - c[axis1])) / den
    v = ((c[axis1] - a[axis1]) * (p - c[axis0])
         + (a[axis0] - c[axis0]) * (q - c[axis1])) / den
    w = 1.0 - u - v
    if min(u, v, w) < -0.00001:
        return None
    return u * a[result_axis] + v * b[result_axis] + w * c[result_axis]


def panel_samples(p, q, panels, axis0, axis1, result_axis):
    values = []
    for ids in panels:
        points = [vertices[i] for i in ids]
        if p < min(v[axis0] for v in points) - 0.001:
            continue
        if p > max(v[axis0] for v in points) + 0.001:
            continue
        if q < min(v[axis1] for v in points) - 0.001:
            continue
        if q > max(v[axis1] for v in points) + 0.001:
            continue
        if len(points) == 3:
            tris = (tuple(points),)
        else:
            a, b, c, d = points
            if (a - c).length_squared <= (b - d).length_squared:
                tris = ((a, b, c), (a, c, d))
            else:
                tris = ((a, b, d), (b, c, d))
        for tri in tris:
            value = triangle_interpolate(
                p, q, *tri, axis0, axis1, result_axis)
            if value is not None:
                values.append(value)
    return values


def raw_surface(x, s, top=True):
    if s >= 52.0:
        return flank_z(x, s, top)
    d, m, c, h, b = station_sample(upper_front, s)
    t = clamp((x - d) / (m - d))
    u = t * 0.55
    z = c + (h if top else -b) * muzzle_profile(t, True, top, s)
    if top:
        z += skull_relief(x, s, u)
    return z


def surface_z(x, s, top=True):
    panels = upper_panels if top else lower_panels
    heights = panel_samples(x, s, panels, 0, 1, 2)
    if heights:
        return max(heights) if top else min(heights)
    return raw_surface(x, s, top)


def belly_x(s, z):
    values = panel_samples(s, z, upper_panels, 1, 2, 0)
    values += panel_samples(s, z, lower_panels, 1, 2, 0)
    if values:
        return max(values)
    d, v, c, h, floor = section(s)
    f = abs(z - c) / max(0.01, h if z >= c else c - floor)
    return lerp(d, v, 0.5 + 0.5 * sqrt(max(0.0, 1.0 - f * f)))


def rectangle_boundary(rows, a, b):
    out = list(rows[0][a:b + 1])
    out += [r[b] for r in rows[1:]]
    out += list(reversed(rows[-1][a:b]))
    out += [r[a] for r in reversed(rows[1:-1])]
    return out


def boundary_angles(boundary, cx, cs, rx, ry):
    angles = []
    for index in boundary:
        p = vertices[index]
        angle = math.atan2((p.y - cs) / ry, (p.x - cx) / rx)
        if angles:
            while angle < angles[-1] - PI:
                angle += TAU
            while angle > angles[-1] + PI:
                angle -= TAU
        angles.append(angle)
    offset = sum(angles[j] - TAU * j / len(angles)
                 for j in range(len(angles))) / len(angles)
    return angles, offset


# Real recessed eye sockets integrated into the surrounding skin.
EYE = 0.75


def make_eye(top):
    side = 0 if top else 1
    a, b = (2, eye_end) if top else (1, 4)
    rows = [
        upper_rows[38.0][side], upper_rows[45.0][side],
        head_rows[52][side], head_rows[58][side],
        head_rows[65][side], head_rows[71][side]
    ]
    boundary = rectangle_boundary(rows, a, b)
    cx, cs = -9.7, 54.8
    sign = 1.0 if top else -1.0
    n = len(boundary)

    z0 = raw_surface(cx, cs, top)
    sx = (raw_surface(cx + 2.8, cs, top)
          - raw_surface(cx - 2.8, cs, top)) / 5.6
    sy = (raw_surface(cx, cs + 2.8, top)
          - raw_surface(cx, cs - 2.8, top)) / 5.6

    if top:
        levels = [
            (11.55, 0.08, 0.0, 0.77),
            (10.45, 0.73, 0.0, 0.61),
            (9.48, 0.96, 0.0, 0.34),
            (8.82, 0.16, 0.0, 0.08),
            (8.45, 0.30, 1.0, 0.00),
            (6.48, 1.61, 1.0, 0.00),
            (3.52, 2.58, 1.0, 0.00)
        ]
    else:
        levels = [
            (10.24, 0.16, 0.0, 0.48),
            (8.79, 0.09, 0.0, 0.12),
            (8.32, 0.22, 1.0, 0.00),
            (4.21, 0.83, 1.0, 0.00)
        ]

    angles, offset = boundary_angles(boundary, cx, cs, 0.908, 1.018)
    previous = boundary

    for k, (radius, lift, enabled, density) in enumerate(levels):
        ring = []
        for j in range(n):
            angle = lerp(angles[j], offset + TAU * j / n,
                         0.30 if k == 0 else (0.72 if k == 1 else 1.0))
            irregular = (
                0.046 * sin(3.0 * angle + 0.78)
                + 0.021 * sin(5.0 * angle - 0.4)
                + 0.015 * cos(2.0 * angle)
            ) * (1.0 - enabled)
            dx = EYE * radius * 0.908 * cos(angle) * (1.0 + irregular)
            ds = EYE * radius * 1.018 * sin(angle) * (1.0 + irregular)
            x, s = cx + dx, cs + ds

            physical = raw_surface(x, s, top)
            plane = z0 + sx * dx + sy * ds
            optical = plane - sign * 0.0070 * (dx * dx + ds * ds)
            blend = 0.87 * enabled + 0.36 * (1.0 - enabled) * smooth(0, 3, k)
            z = lerp(physical, optical, blend)
            z += sign * (
                EYE * lift + (1.0 - enabled) * EYE *
                (0.23 * sin(2.0 * angle + 0.71) + 0.12 * cos(3.0 * angle))
            )
            if not top:
                z = max(0.19, z)

            u = body_u(x, max(52.0, s))
            col = skin_color(u, s, top)
            if k == 1:
                col = mix(col, (0.253, 0.178, 0.083), 0.22)
            if k == 2 and top:
                col = mix(col, (0.212, 0.148, 0.076), 0.30)
            if (top and k == 3) or (not top and k == 1):
                col = mix(col, (0.061, 0.039, 0.021), 0.65)

            ring.append(V(
                x, s, z, col, spots=density,
                rough=0.476 if not enabled else 0.141,
                eye=(dx / (EYE * 8.45 * 0.908), ds / (EYE * 8.45 * 1.018), enabled),
                skin=1.0 - enabled
            ))
        bridge(previous, ring)
        previous = ring

    center = V(
        cx, cs, max(0.18, z0 + sign * EYE * (2.94 if top else 1.04)),
        (0.014, 0.018, 0.015),
        rough=0.136, eye=(0.0, 0.0, 1.0)
    )
    for j in range(n):
        F(previous[j], previous[(j + 1) % n], center)


make_eye(True)
make_eye(False)


# Small recessed nasal openings with asymmetrical fleshy rims.
def nostril(stations, cx, cs, rx, ry, rotation):
    rows = [upper_rows[s][0] for s in stations]
    boundary = rectangle_boundary(rows, 5, 8)
    angles, offset = boundary_angles(boundary, cx, cs, rx, ry)
    n = len(boundary)
    previous = boundary

    for k, (scale, height) in enumerate([
        (1.24, 0.04), (0.83, 0.56), (0.47, -0.21)
    ]):
        ring = []
        for j in range(n):
            a = lerp(angles[j], offset + TAU * j / n,
                     0.54 if k == 0 else 1.0)
            r = scale * (1.0 + 0.096 * sin(3.0 * a + cs))
            dx = rx * r * cos(a)
            dy = ry * r * sin(a)
            x = cx + dx * cos(rotation) - dy * sin(rotation)
            s = cs + dx * sin(rotation) + dy * cos(rotation)
            z = raw_surface(x, s) + height + 0.12 * cos(a)
            col = [(0.170, 0.138, 0.068),
                   (0.218, 0.165, 0.080),
                   (0.058, 0.036, 0.017)][k]
            ring.append(V(x, s, z, col, spots=0.22 if k == 0 else 0.0,
                          rough=0.467, skin=0.42))
        bridge(previous, ring)
        previous = ring

    center = V(cx, cs, raw_surface(cx, cs) - 0.79,
               (0.018, 0.011, 0.007), rough=0.431)
    for j in range(n):
        F(previous[j], previous[(j + 1) % n], center)


nostril([21.0, 29.0, 32.0], -8.65, 28.2, 1.42, 1.84, -0.36)
nostril([32.0, 38.0], -8.91, 35.1, 1.69, 1.94, 0.24)


# A flattened maxillary blade follows the mouth towards the eye.
maxilla = [
    (8.6, 4.25, 0.39, 0.24, -0.52),
    (13.5, 5.49, 0.87, 0.48, -0.13),
    (21.0, 6.53, 1.25, 0.66, 0.035),
    (28.0, 7.55, 1.67, 0.77, 0.10),
    (35.0, 8.48, 2.13, 0.84, 0.14),
    (41.0, 9.35, 2.67, 0.91, 0.17),
    (46.5, 10.01, 3.02, 0.93, 0.21),
    (50.3, 10.51, 2.73, 0.85, 0.13),
    (53.3, 10.84, 1.64, 0.59, -0.09),
    (55.5, 11.05, 0.55, 0.22, -0.53)
]

blade_rings = []
for s, x, width, height, lift in maxilla:
    ring = []
    for j in range(8):
        angle = TAU * j / 8.0
        xx = x + width * cos(angle)
        zz = surface_z(xx, s) + lift + height * sin(angle)
        zz -= 0.33 * (1.0 - sin(angle)) ** 2
        col = mix((0.327, 0.251, 0.158),
                  (0.494, 0.393, 0.281), smooth(12.0, 53.0, s))
        col = shade(col, 0.961 + 0.039 * sin(angle))
        ring.append(V(xx, s, zz, col, spots=0.078,
                      skin=0.66, rough=0.479))
    blade_rings.append(ring)
closed_loft(blade_rings)
seam_path([r[6] for r in blade_rings])


# The barbel emerges directly from the mandibular skin.
a = lower_rows[11.5]
b = lower_rows[14.0]
barbel_boundary = [
    a[0][-2], b[0][-2], b[0][-1],
    b[1][-2], a[1][-2], a[0][-1]
]

barbel_path = [
    (26.71, 12.85, 27.88, 1.67),
    (28.22, 12.62, 27.47, 1.46),
    (30.43, 12.13, 26.61, 1.27),
    (32.93, 11.39, 25.19, 1.04),
    (35.16, 10.39, 23.41, 0.82),
    (36.93, 9.09, 21.25, 0.61),
    (37.93, 7.76, 19.10, 0.37),
    (38.02, 6.73, 17.78, 0.13)
]

barbel_samples = [curve_sample(barbel_path, i / 8.0) for i in range(9)]
bx, bs = barbel_samples[0][:2]
barbel_samples = [(bx + 0.76 * (x - bx), bs + 0.76 * (q - bs), station_sample(lower_front, bs + 0.76 * (q - bs))[2], 0.86 * w)
                  for x, q, z, w in barbel_samples]
previous = barbel_boundary

for i, sample in enumerate(barbel_samples):
    p = Vector(sample[:3])
    radius = sample[3]
    tangent = (
        Vector(barbel_samples[min(i + 1, len(barbel_samples) - 1)][:3])
        - Vector(barbel_samples[max(0, i - 1)][:3])
    ).normalized()

    axis = Vector((0.0, 1.0, 0.0))
    axis -= tangent * axis.dot(tangent)
    axis.normalize()
    other = tangent.cross(axis).normalized()
    ring = []

    for j in range(6):
        angle = 2.0 * PI / 3.0 - TAU * j / 6.0
        q = p + axis * (radius * cos(angle)) + other * (0.90 * radius * sin(angle))
        col = mix((0.526, 0.432, 0.316),
                  (0.710, 0.609, 0.461), i / 8.0)
        ring.append(V(q.x, q.y, q.z, col, rough=0.453, skin=0.29))

    bridge(previous, ring)
    seam(previous[4], ring[4])
    previous = ring

cap(previous)


# Low relief rays and thickness are shared by both membrane surfaces.
fin_dorsal = (0.157, 0.126, 0.061)
fin_anal = (0.383, 0.332, 0.229)
fin_pectoral = (0.211, 0.170, 0.087)
fin_pelvic = (0.506, 0.437, 0.317)
fin_caudal = (0.181, 0.146, 0.074)


def fin_color(base, root, r, peak, t):
    col = mix(root, base, smooth(0.025, 0.77, r))
    value = lerp(1.0, 0.70, smooth(0.60, 1.0, r))
    value *= 1.0 + 0.025 * peak * smooth(0.15, 0.78, r)
    value *= 1.0 + 0.046 * sin(7.7 * t + 1.33 * r) * r
    return shade(col, value)


def fin_vertex(p, color, phase, r, intensity=1.0,
               root_spot=0.0, outer_spot=0.0, line=0.0):
    return V(
        p.x, p.y, p.z, color,
        spots=lerp(root_spot, outer_spot, smooth(0.035, 0.84, r)),
        line=line,
        ray=phase,
        fin=intensity * smooth(0.015, 0.28, r),
        rough=0.458 + 0.035 * r,
        skin=1.0 - smooth(0.01, 0.62, r),
        fin_r=r
    )


def fin_cap(ring):
    half = len(ring) // 2
    for j in range(half - 1):
        F(ring[j], ring[j + 1], ring[-2 - j], ring[-1 - j])


def fin_loft(rings):
    half = len(rings[0]) // 2
    for a, b in zip(rings, rings[1:]):
        bridge(a, b)
        sharp(a[half - 1], b[half - 1])
        sharp(a[half], b[half])
        seam(a[half - 1], b[half - 1])
        seam(a[0], b[0])
    fin_cap(rings[0])
    fin_cap(rings[-1])


def ray_height(phase, r, variation):
    primary = cos(TAU * phase)
    secondary = cos(TAU * (phase * 2.0 + variation * 0.16))
    return lerp(primary, 0.49 * primary + 0.51 * secondary,
                smooth(0.46, 0.96, r))


def longitudinal_fin(s0, s1, side, spans, contour, maximum,
                     base_col, seed, ray_count):
    spans = int(spans * 1.18)
    ray_count *= 1.45
    rng = random.Random(seed)
    root = [(s, a, b) for s, a, b in root_edges[side]
            if s0 - 0.001 <= s <= s1 + 0.001]
    assert len(root) >= 2
    assert abs(root[0][0] - s0) < 0.01
    assert abs(root[-1][0] - s1) < 0.01

    upper = [[] for _ in range(5)]
    lower = [[] for _ in range(5)]
    root_t = []

    for i in range(spans + 1):
        t = i / spans
        k = t + (rng.uniform(-0.11, 0.11) / spans if 0 < i < spans else 0.0)
        envelope = max(0.0, sin(PI * k)) ** 0.57
        se, reach = curve_sample(contour, k)
        se += 0.50 * reach
        reach = max(0.75, 0.60 * reach)
        root_fraction = 0.63 * k + 0.37 * k ** 1.76
        s = lerp(s0, s1, root_fraction)

        phase = k * ray_count + 0.095 * sin(7.6 * k + seed)
        phase += 0.043 * sin(16.2 * k + seed * 0.34)
        variation = sin(9.7 * k + seed)
        peak = ray_height(phase, 1.0, variation)
        reach += (0.75 * peak + rng.uniform(-0.55, 0.40)) * envelope
        se += (0.13 * peak + rng.uniform(-0.105, 0.105)) * envelope
        root_t.append(root_fraction)

        d, v, c, h, floor = section(s)
        droop = smooth(0.015, 0.73, reach / maximum)
        ze = lerp(c - 0.51, 0.62 + 0.25 * sin(5.9 * k + seed), droop)
        ze += (0.15 * peak + rng.uniform(-0.07, 0.07)) * envelope
        ze = c

        root_color = skin_color(0.0 if side < 0 else 1.0, s)
        root_spot = spot_amount(0.0 if side < 0 else 1.0, s)
        root_offset = min(0.71, reach * 0.31)

        for j, (r, thick) in enumerate([
            (0.045, 1.53), (0.285, 1.13), (0.595, 0.754),
            (0.875, 0.427), (1.0, 0.30)
        ]):
            f = (r - 0.045) / 0.955
            ss = lerp(s, se, f)
            xx = outline(ss, side) + side * lerp(root_offset, reach, f)

            zz = c
            thick *= 0.72
            tilt = min(0.73, (c - ze) / max(1.0, reach + c - ze))
            tilt *= smooth(0.035, 0.48, r)
            normal = Vector((side * tilt, 0.0, 1.0 - 0.32 * tilt)).normalized()
            thickness = thick + 0.073 * ray_height(phase, r, variation) * sin(PI * r)
            thickness *= 0.84 + 0.16 * envelope
            if j == 4:
                thickness = 0.30

            point = Vector((xx, ss, zz))
            col = fin_color(base_col, root_color, r, peak, k)
            for sign, layers in [(1.0, upper), (-1.0, lower)]:
                q = point + normal * (sign * thickness)
                layers[j].append(fin_vertex(
                    q, col, phase, r,
                    root_spot=root_spot,
                    outer_spot=0.22 if side < 0 else 0.01
                ))

    body_t = [(s - s0) / (s1 - s0) for s, a, b in root]
    body_up = [a for s, a, b in root]
    body_lo = [b for s, a, b in root]
    zipper(body_up, body_t, upper[0], root_t)
    zipper(body_lo, body_t, lower[0], root_t)

    for j in range(4):
        for i in range(spans):
            F(upper[j][i], upper[j][i + 1],
              upper[j + 1][i + 1], upper[j + 1][i])
            F(lower[j][i], lower[j][i + 1],
              lower[j + 1][i + 1], lower[j + 1][i])

    for i in range(spans):
        F(upper[-1][i], upper[-1][i + 1],
          lower[-1][i + 1], lower[-1][i])
        sharp(upper[-1][i], upper[-1][i + 1])
        sharp(lower[-1][i], lower[-1][i + 1])

    for end in (0, -1):
        top_edge = [body_up[end]] + [layer[end] for layer in upper]
        bottom_edge = [body_lo[end]] + [layer[end] for layer in lower]
        for j in range(len(top_edge) - 1):
            F(top_edge[j], top_edge[j + 1],
              bottom_edge[j + 1], bottom_edge[j])
        seam_path(top_edge)
        seam_path(bottom_edge)

    seam_path(upper[-1])
    seam_path(body_up)
    seam_path(body_lo)


longitudinal_fin(
    130.0, 206.0, -1, 28,
    [(130.7, 0.85), (137.4, 4.65), (146.1, 11.1),
     (155.1, 19.4), (164.0, 27.6), (172.4, 33.1),
     (179.8, 35.3), (185.9, 34.2), (191.5, 30.5),
     (196.8, 24.9), (201.1, 18.1), (204.4, 10.9),
     (206.8, 4.5), (207.5, 0.90)],
    35.3, fin_dorsal, 111, 12.6
)

longitudinal_fin(
    211.0, 315.0, -1, 34,
    [(211.7, 0.82), (219.4, 5.5), (228.1, 12.3),
     (237.6, 19.1), (247.2, 23.7), (256.3, 25.7),
     (265.4, 25.4), (274.9, 23.8), (284.1, 21.6),
     (292.6, 18.9), (300.4, 15.7), (307.2, 11.6),
     (312.6, 6.9), (315.5, 3.1), (316.8, 0.87)],
    25.7, (0.163, 0.134, 0.064), 207, 16.3
)

longitudinal_fin(
    321.0, 390.0, -1, 24,
    [(321.7, 0.79), (327.8, 4.7), (335.5, 10.7),
     (343.1, 16.0), (350.7, 19.2), (358.3, 20.3),
     (366.0, 19.1), (373.5, 16.1), (380.4, 12.3),
     (386.0, 7.6), (390.1, 3.0), (391.2, 0.86)],
    20.3, (0.165, 0.135, 0.065), 303, 10.7
)

longitudinal_fin(
    211.0, 315.0, 1, 28,
    [(211.6, 0.84), (219.8, 4.4), (229.0, 10.3),
     (238.9, 17.5), (248.4, 23.8), (257.7, 27.3),
     (267.3, 27.4), (276.9, 25.0), (286.0, 21.5),
     (294.4, 17.5), (302.0, 13.3), (308.7, 8.6),
     (314.0, 3.5), (316.4, 0.86)],
    27.4, fin_anal, 409, 13.4
)

longitudinal_fin(
    321.0, 390.0, 1, 22,
    [(321.7, 0.82), (328.0, 4.6), (335.3, 10.3),
     (342.8, 16.0), (350.6, 19.9), (358.4, 21.2),
     (366.2, 20.2), (373.9, 17.1), (380.6, 12.8),
     (386.2, 7.6), (390.0, 3.0), (391.1, 0.85)],
    21.2, (0.344, 0.292, 0.188), 503, 10.1
)


# The caudal edge is nearly straight with rounded outer corners.
tail_spans = 38
tail_t = [0.5 - 0.5 * cos(PI * i / tail_spans)
          for i in range(tail_spans + 1)]
tail_rows = []
rng = random.Random(726)
tail_parameters = []

for i, t in enumerate(tail_t):
    phase = t * 21.6 + 0.105 * sin(8.1 * t) + 0.039 * sin(19.6 * t)
    peak = ray_height(phase, 1.0, sin(8.6 * t))
    e = max(0.0, sin(PI * t))
    xedge = lerp(-27.6, 29.4, t)
    corner_distance = min(t, 1.0 - t) * 75.70
    corner_radius = 7.85
    corner = 0.0
    if corner_distance < corner_radius:
        q = 1.0 - corner_distance / corner_radius
        corner = corner_radius * (1.0 - sqrt(max(0.0, 1.0 - q * q)))
    sedge = 479.97 - 1.80 * e ** 2.35 - corner
    sedge += (0.55 * peak + rng.uniform(-0.70, 0.10)) * e
    sedge = min(479.98, sedge)
    zedge = 0.61 + 1.04 * e + 0.37 * sin(4.4 * t + 0.4)
    zedge += 0.105 * peak + rng.uniform(-0.066, 0.066)
    zedge = max(0.42, zedge)
    tail_parameters.append((t, phase, peak, e, xedge, sedge, zedge))

longest = max(range(len(tail_parameters)),
              key=lambda i: tail_parameters[i][5])
p = list(tail_parameters[longest])
p[5] = 480.0
tail_parameters[longest] = tuple(p)

for row_index, (r, spread, station, center_height, thick_center, thick_edge) in enumerate([
    (0.00, 0.000, 425.0, 10.70, 8.65, 0.29),
    (0.16, 0.123, 431.6, 9.80, 5.00, 0.32),
    (0.39, 0.372, 440.6, 8.15, 2.12, 0.32),
    (0.65, 0.729, 454.3, 5.35, 1.03, 0.31),
    (0.87, 0.946, 466.8, 2.94, 0.52, 0.30),
    (1.00, 1.000, 480.0, 0.00, 0.30, 0.30)
]):
    up = []
    lo = []
    for t, phase, peak, e, xedge, sedge, zedge in tail_parameters:
        x0 = lerp(-9.60, 12.40, t)
        x = lerp(x0, xedge, spread)
        if row_index == 5:
            s = sedge
            center = 10.70
        else:
            s = station
            s += 1.35 * (1.0 - e) * sin(PI * r)
            center = 10.70

        thick = lerp(thick_edge, thick_center, e ** 0.69)
        thick += 0.095 * peak * sin(PI * r) * e
        root_col = skin_color(t, 425.0)
        col = fin_color(fin_caudal, root_col, r, peak, t)
        density = spot_amount(t, 425.0)
        line = 1.0 - smooth(0.01, 0.43, r)

        for top, out in [(True, up), (False, lo)]:
            z = max(0.045, center + (thick if top else -thick))
            out.append(fin_vertex(
                Vector((x, s, z)), col, phase, r,
                root_spot=density,
                outer_spot=0.126 * (1.0 - t), line=line
            ))
    tail_rows.append((up, lo))

tail_up, tail_lo = tail_rows[0]
zipper(peduncle_up, body_upper, tail_up, tail_t)
zipper(peduncle_lo, body_lower, tail_lo, tail_t)
F(peduncle_up[0], tail_up[0], tail_lo[0])
F(peduncle_up[-1], tail_lo[-1], tail_up[-1])
seam(peduncle_up[0], tail_up[0])
seam(peduncle_up[-1], tail_up[-1])

for (au, al), (bu, bl) in zip(tail_rows, tail_rows[1:]):
    for j in range(tail_spans):
        F(au[j], au[j + 1], bu[j + 1], bu[j])
        F(al[j], al[j + 1], bl[j + 1], bl[j])
    F(au[0], bu[0], bl[0], al[0])
    F(au[-1], bu[-1], bl[-1], al[-1])
    seam(au[0], bu[0])
    seam(au[-1], bu[-1])

au, al = tail_rows[-1]
for j in range(tail_spans):
    F(au[j], au[j + 1], al[j + 1], al[j])
    sharp(au[j], au[j + 1])
    sharp(al[j], al[j + 1])
    seam(au[j], au[j + 1])


# The pectoral insertion follows the actual rear curve of the opercle.
# Its first exposed row sits behind that curve throughout its width.
pectoral_edge = [
    (-0.4, 141.0), (-2.4, 151.1), (-4.5, 163.2),
    (-5.4, 175.4), (-4.6, 186.9), (-2.5, 196.4),
    (0.8, 203.0), (4.8, 207.1), (8.6, 207.4),
    (12.4, 204.1), (16.6, 197.8), (20.5, 189.2),
    (23.6, 178.6), (25.4, 166.9), (25.2, 155.4),
    (24.2, 145.1), (22.5, 136.8)
]


def gill_rear_s(x):
    s = 133.0
    for _ in range(4):
        s = interp(gill_arc, body_u(x, s))
    return s


def paired_pectoral(top):
    rng = random.Random(821 if top else 827)
    spans = 26 if top else 9
    rings = []

    for i in range(spans + 1):
        t = i / spans
        k = t + (rng.uniform(-0.12, 0.12) / spans if 0 < i < spans else 0.0)
        e = max(0.0, sin(PI * t)) ** 0.61
        phase = 11.65 * k + 0.085 * sin(7.0 * k + 0.71)
        peak = ray_height(phase, 1.0, sin(8.8 * k))

        x0 = lerp(0.88, 22.3, k)
        rear = gill_rear_s(x0)
        s0 = rear - 1.12
        xe, se = curve_sample(pectoral_edge, k)
        xe += (0.15 * peak + rng.uniform(-0.10, 0.10)) * e
        se += (0.19 * peak + rng.uniform(-0.15, 0.15)) * e

        root_color = skin_color(body_u(x0, s0), s0, top)
        root_spot = spot_amount(body_u(x0, s0), s0)
        items = []
        levels = (
            [(0.0, 1.61), (0.15, 1.39), (0.48, 0.83),
             (0.80, 0.46), (1.0, 0.30)]
            if top else
            [(0.0, 1.13), (0.49, 0.51), (1.0, 0.29)]
        )

        for r, thick in levels:
            x = lerp(x0, xe, r) - 1.21 * sin(PI * r) * e
            s = lerp(s0, se, r)
            fold = gauss(k, 0.857, 0.081) * smooth(0.29, 0.95, r)
            x -= 1.25 * fold
            if r > 0.0 and top:
                s = max(s, gill_rear_s(x) + min(2.75, 0.57 * (se - s0)))
                s = min(s, se)
            shell = surface_z(x, s, top)

            if top:
                if r == 0.0:
                    z = flank_z(x, s, True) - 2.38
                else:
                    lift = interp([
                        (0.15, -0.03), (0.48, 0.92),
                        (0.80, 0.53), (1.0, 0.14)
                    ], r)
                    lift += 0.21 * e * sin(PI * r)
                    lift += 0.17 * ray_height(phase, r, sin(8.0 * k)) * e * r
                    lift += 1.13 * fold
                    z = shell + lift
            else:
                z = max(thick + 0.045, shell + 0.91 * (1.0 - r) - 0.35 * r)

            items.append((Vector((x, s, z)), thick, r))

        ring = []
        for sign in (1.0, -1.0):
            for p, thick, r in (items if sign > 0 else reversed(items)):
                q = p.copy()
                q.z = max(0.042, q.z + sign * thick)
                col = fin_color(fin_pectoral, root_color, r, peak, k)
                ring.append(fin_vertex(
                    q, col, phase, r, root_spot=root_spot,
                    outer_spot=0.084
                ))
        rings.append(ring)
    fin_loft(rings)


paired_pectoral(True)
paired_pectoral(False)


# Narrow paired pelvic fins with a single longer trailing filament.
def paired_pelvic(top):
    rng = random.Random(916 if top else 918)
    spans = 17 if top else 10
    rings = []
    for i in range(spans + 1):
        t = i / spans
        k = t + (rng.uniform(-0.08, 0.08) / spans if 0 < i < spans else 0.0)
        e = max(0.0, sin(PI * k))
        phase = 6.35 * k + 0.06 * sin(6.5 * k)
        peak = ray_height(phase, 1.0, sin(7.1 * k))
        s0 = lerp(100.1, 89.7, k)
        z0 = lerp(51.3, 40.1, k) if top else lerp(13.3, 24.8, k)

        filament = gauss(k, 0.351, 0.057)
        length = 7.4 + 36.3 * e ** 0.91 + 11.7 * filament
        if not top:
            length *= 0.88
        se = s0 + length
        if top:
            ze = lerp(50.0, 41.5, k) - 2.4 * e - 0.6 * filament
        else:
            ze = lerp(12.3, 21.0, k) - 5.2 * e - 0.76 * filament

        se += 0.16 * peak * e
        ze += rng.uniform(-0.07, 0.07) * e

        reach = (0.28 + 2.66 * e + 0.44 * filament) if top else (0.32 + 2.85 * e)
        x0 = belly_x(s0, z0)
        root_color = skin_color(body_u(x0, s0), s0, top)
        items = []
        levels = (
            [(0.0, 1.62), (0.18, 1.38), (0.49, 0.78),
             (0.80, 0.45), (1.0, 0.30)]
            if top else
            [(0.0, 1.37), (0.24, 1.02), (0.67, 0.58), (1.0, 0.30)]
        )

        for r, thickness in levels:
            s = lerp(s0, se, r)
            z = lerp(z0, ze, r) - 0.53 * e * sin(PI * r)
            shell = belly_x(s, z)
            lift = lerp(-2.14, reach, smooth(0.0, 0.98, r))
            lift += 0.15 * peak * sin(PI * r) * e
            x = shell + lift
            thick = thickness * (0.77 + 0.23 * e)
            if r == 1.0:
                thick = 0.29
            items.append((Vector((x, s, z)), thick, r))

        ring = []
        for sign in (1.0, -1.0):
            for p, thickness, r in (items if sign > 0 else reversed(items)):
                q = p.copy()
                q.x += sign * thickness
                col = fin_color(fin_pelvic, root_color, r, peak, k)
                ring.append(fin_vertex(q, col, phase, r, root_spot=0.022))
        rings.append(ring)
    fin_loft(rings)


paired_pelvic(True)
paired_pelvic(False)


# Remove the grid points replaced by the inset anatomical topology.
used = sorted({i for f in faces for i in f})
remap = {old: new for new, old in enumerate(used)}

vertices = [vertices[i] for i in used]
pigments = [pigments[i] for i in used]
dermis = [dermis[i] for i in used]
details = [details[i] for i in used]
ocular = [ocular[i] for i in used]
lateral = [lateral[i] for i in used]
tissues = [tissues[i] for i in used]
faces = [tuple(remap[i] for i in f) for f in faces]
sharp_edges = {
    tuple(sorted((remap[a], remap[b])))
    for a, b in sharp_edges if a in remap and b in remap
}
seam_edges = {
    tuple(sorted((remap[a], remap[b])))
    for a, b in seam_edges if a in remap and b in remap
}

# The side that faced up on the packing cod is the finished one. Keep it, mirror it on the
# middle plane, then lay the whole fish slightly slack.
def middle(x, s):
    """Height of the plane between the fish's left and right half."""
    if s >= 425.0:
        return 10.70
    if s >= 52.0:
        return section(s)[2]
    m, c = station_sample(upper_front, s)[1:3]
    m2, c2 = station_sample(lower_front, s)[0::2][:2]
    return lerp(c, c2, clamp((x - m) / max(0.1, m2 - m)))


back_scale = [(0, 1.02), (40, 1.05), (90, 1.07), (150, 1.04), (260, 1.0), (380, 0.97), (430, 1.0)]
belly_scale = [(0, 1.02), (40, 1.06), (90, 1.10), (150, 1.17), (200, 1.14), (290, 1.02), (380, 0.97), (430, 1.0)]
width_scale = [(0, 1.03), (40, 1.08), (90, 1.11), (150, 1.10), (210, 1.05), (300, 0.98), (430, 1.0)]
rest_height = [(0, 37.0), (60, 40.5), (130, 42.5), (210, 41.5), (300, 36.0), (390, 29.0), (480, 23.5)]


def eased(table, s):
    return sum(interp(table, s + d) for d in (-24, -12, 0, 12, 24)) / 5.0


half = []
for v in vertices:
    w = v.z - middle(v.x, v.y)
    if abs(w) < (0.25 if v.y < 60.0 else 0.10):
        w = 0.0
    fx = eased(back_scale if v.x < 0.0 else belly_scale, v.y)
    half.append((v.x * fx, v.y, w * eased(width_scale, v.y)))

mesh = bpy.data.meshes.new("LineCod")
mesh.from_pydata(half, [], faces)
mesh.update()
for name, values in (("CodPigment", pigments), ("CodDermis", dermis), ("CodDetail", details),
                     ("CodEye", ocular), ("CodTissue", tissues)):
    mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT').data.foreach_set(
        "vector", [c for value in values for c in value])
mesh.attributes.new(name="CodLateral", type='FLOAT', domain='POINT').data.foreach_set("value", lateral)
mesh.attributes.new(name="CodSide", type='FLOAT', domain='POINT').data.foreach_set("value", [1.0] * len(half))

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.index_update()
original_index = bm.verts.layers.int.new("OriginalCodIndex")
for v in bm.verts:
    v[original_index] = v.index
bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method='SHORT_EDGE', ngon_method='EAR_CLIP')
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
for f in bm.faces:
    f.tag = False
for start in list(bm.faces):
    if start.tag:
        continue
    start.tag = True
    component, stack = [], [start]
    while stack:
        f = stack.pop()
        component.append(f)
        for edge in f.edges:
            for neighbor in edge.link_faces:
                if not neighbor.tag:
                    neighbor.tag = True
                    stack.append(neighbor)
    volume = sum(f.verts[0].co.dot(f.verts[1].co.cross(f.verts[2].co)) for f in component)
    if volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)
for edge in bm.edges:
    key = tuple(sorted((edge.verts[0][original_index], edge.verts[1][original_index])))
    edge.smooth = key not in sharp_edges
    edge.seam = key in seam_edges
bm.verts.layers.int.remove(original_index)

bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=0.02,
                       plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
flat = [f for f in bm.faces if all(abs(v.co.z) < 0.03 for v in f.verts)]       # faces lying in the middle plane
bmesh.ops.delete(bm, geom=flat, context='FACES')
for edge in bm.edges:
    if len(edge.link_faces) == 1:
        edge.seam = True
        for v in edge.verts:
            v.co.z = 0.0
side_layer = bm.verts.layers.float["CodSide"]
copied = bmesh.ops.duplicate(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces))["geom"]
other = [g for g in copied if isinstance(g, bmesh.types.BMVert)]
for v in other:
    v.co.z = -v.co.z
    v[side_layer] = 0.0
bmesh.ops.reverse_faces(bm, faces=[g for g in copied if isinstance(g, bmesh.types.BMFace)])
bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.z == 0.0], dist=0.004)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])

open_edges = [e for e in bm.edges if len(e.link_faces) != 2]

assert not [e for e in open_edges if len(e.link_faces) < 2]                  # no holes

tissue_layer = bm.verts.layers.float_vector["CodTissue"]
for v in bm.verts:
    x, q, w = v.co
    fin = v[tissue_layer][0] * (1.0 - smooth(3.0, 7.0, abs(w))) * smooth(125.0, 150.0, q)
    slack = fin * (2.6 * sin(0.055 * q + (0.9 if x > 0 else 0.0)) + 1.1 * sin(0.17 * q + 0.05 * x))
    v.co.x = x + 1.3 * sin(0.0105 * q + 0.4)                                    # nearly straight, never ruler straight
    v.co.z = w + eased(rest_height, q) + slack

xmin = min(v.co.x for v in bm.verts)
xmax = max(v.co.x for v in bm.verts)
ymin = min(v.co.y for v in bm.verts)
ymax = max(v.co.y for v in bm.verts)
zmin = min(v.co.z for v in bm.verts)
zmax = max(v.co.z for v in bm.verts)
xc = (xmin + xmax) * 0.5
xscale = yscale = zscale = 0.720 / (ymax - ymin)
for v in bm.verts:
    v.co = ((v.co.x - xc) * xscale, -0.360 + (v.co.y - ymin) * yscale, (v.co.z - zmin) * zscale)

bm.normal_update()
for face in bm.faces:
    face.smooth = True
print("LINECOD triangles", len(bm.faces))
assert len(bm.faces) <= 14000
print("LINECOD triangles", len(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("LineCod", mesh)
bpy.context.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

mat = bpy.data.materials.new("LineCod_WetAtlanticSkin")
mat.use_nodes = True
mat.diffuse_color = (0.245, 0.208, 0.108, 1.0)
mesh.materials.append(mat)

nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()


def N(kind, name, x, y):
    n = nodes.new(kind)
    n.name = name
    n.label = name
    n.location = (x, y)
    return n


def connect(value, socket):
    if isinstance(value, (int, float, tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def math_node(op, a, b=None, name="", loc=(0, 0), saturate=False):
    n = N("ShaderNodeMath", name or op, *loc)
    n.operation = op
    n.use_clamp = saturate
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    return n.outputs[0]


def add(a, b, name, x, y):
    return math_node('ADD', a, b, name, (x, y))


def sub(a, b, name, x, y):
    return math_node('SUBTRACT', a, b, name, (x, y))


def mul(a, b, name, x, y):
    return math_node('MULTIPLY', a, b, name, (x, y))


def absolute(a, name, x, y):
    return math_node('ABSOLUTE', a, None, name, (x, y))


def sat(a, name, x, y):
    return math_node('MULTIPLY', a, 1.0, name, (x, y), True)


def vm(op, a, b, name, x, y):
    n = N("ShaderNodeVectorMath", name, x, y)
    n.operation = op
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs["Scale"] if op == 'SCALE' else n.inputs[1])
    return n.outputs["Vector"]


def length(v, name, x, y):
    n = N("ShaderNodeVectorMath", name, x, y)
    n.operation = 'LENGTH'
    connect(v, n.inputs[0])
    return n.outputs["Value"]


def split(v, name, x, y):
    n = N("ShaderNodeSeparateXYZ", name, x, y)
    connect(v, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


def combine(a, b, c, name, x, y):
    n = N("ShaderNodeCombineXYZ", name, x, y)
    connect(a, n.inputs[0])
    connect(b, n.inputs[1])
    connect(c, n.inputs[2])
    return n.outputs[0]


def rgb_mix(a, b, factor, name, x, y, mode='MIX'):
    n = N("ShaderNodeMixRGB", name, x, y)
    n.blend_type = mode
    connect(factor, n.inputs[0])
    connect(a, n.inputs[1])
    connect(b, n.inputs[2])
    return n.outputs[0]


def ramp(source, stops, name, x, y, interpolation='EASE'):
    n = N("ShaderNodeValToRGB", name, x, y)
    cr = n.color_ramp
    cr.interpolation = interpolation

    def rgba(color):
        if isinstance(color, (int, float)):
            return (color, color, color, 1.0)
        if len(color) == 3:
            return (*color, 1.0)
        return tuple(color)

    stops = sorted(stops, key=lambda p: p[0])
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = rgba(stops[0][1])
    cr.elements[1].position = stops[-1][0]
    cr.elements[1].color = rgba(stops[-1][1])
    for pos, color in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = rgba(color)
    connect(source, n.inputs[0])
    return n.outputs["Color"]


def attribute(name, x, y, output="Vector"):
    n = N("ShaderNodeAttribute", name, x, y)
    n.attribute_name = name
    return n.outputs[output]


def noise(vector, scale, detail, roughness, distortion, name, x, y):
    n = N("ShaderNodeTexNoise", name, x, y)
    n.noise_dimensions = '3D'
    connect(vector, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"], n.outputs["Color"]


def voronoi(vector, scale, feature, name, x, y):
    n = N("ShaderNodeTexVoronoi", name, x, y)
    n.voronoi_dimensions = '3D'
    n.feature = feature
    if feature == 'F1':
        n.distance = 'EUCLIDEAN'
    connect(vector, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Randomness"].default_value = 1.0
    return n


coord = N("ShaderNodeTexCoord", "Object-space metres", -6600, 850)
P = coord.outputs["Object"]
px, py, pz = split(P, "Anatomical axes", -6360, 920)
one_side = attribute("CodSide", -6600, 2100, "Fac")

pigment = attribute("CodPigment", -6600, 1550)
spot_density, lateral_distance, skin_mask = split(
    attribute("CodDermis", -6600, 1300),
    "Spot coverage and lateral distance", -6360, 1300
)
phase, fin_mask, base_rough = split(
    attribute("CodDetail", -6600, 430),
    "Fin rays and local wetness", -6360, 430
)
eye_x, eye_y, eye_mask = split(
    attribute("CodEye", -6600, -1300),
    "Orbital coordinates", -6360, -1300
)
fin_r, tooth_mask, belly_mask = split(
    attribute("CodTissue", -6600, -60),
    "Membrane depth and soft tissues", -6360, -60
)
line_mask = attribute("CodLateral", -6600, 1820, "Fac")

x_mm = add(mul(px, 1.0 / xscale, "Transverse millimetres", -6130, 1080),
           xc, "Transverse anatomical position", -5890, 1080)
s_mm = add(mul(py, 1.0 / yscale, "Longitudinal millimetres", -6130, 850),
           0.360 / yscale + ymin, "Distance from snout", -5890, 850)
z_mm = add(mul(pz, 1.0 / zscale, "Height in millimetres", -6130, 620),
           zmin, "Anatomical height", -5890, 620)


# Olive and warm brown fields beneath the individual markings.
broad, broad_rgb = noise(P, 17.5, 4.1, 0.65, 0.51,
                         "Olive and ochre clouds", -5520, 2630)
mottle, mottle_rgb = noise(P, 57.2, 4.3, 0.68, 0.56,
                           "Uneven chromatophore fields", -5520, 2320)
fine, fine_rgb = noise(P, 463.0, 2.8, 0.64, 0.27,
                       "Fine pigment irregularity", -5520, 2000)

cloud_color = ramp(
    broad,
    [(0.11, (0.62, 0.65, 0.45)),
     (0.30, (0.76, 0.80, 0.58)),
     (0.44, (0.93, 0.94, 0.79)),
     (0.56, (1.08, 1.02, 0.84)),
     (0.72, (1.31, 1.14, 0.86)),
     (0.90, (1.42, 1.25, 0.99))],
    "Local olive and yellow-brown hues", -5250, 2660
)

skin_cloud = mul(mul(skin_mask, sub(1.0, mul(belly_mask, 0.80, "Even belly", -5250, 2900), "Calm cream belly", -5110, 2900), "Clouds above the belly", -5050, 2800), 0.85, "Skin pigment strength", -4980, 2690)
fin_cloud = mul(fin_mask, 0.48, "Membrane pigment strength", -4980, 2500)
cloud_amount = add(skin_cloud, fin_cloud, "Local colour variation", -4740, 2610)
body_color = rgb_mix(pigment, cloud_color, cloud_amount,
                     "Natural olive skin", -4500, 2640, 'MULTIPLY')

mottle_tint = ramp(
    mottle,
    [(0.10, (0.47, 0.52, 0.35)),
     (0.30, (0.66, 0.70, 0.48)),
     (0.43, (0.87, 0.86, 0.69)),
     (0.57, (1.092, 1.067, 0.94)),
     (0.74, (1.27, 1.19, 1.04)),
     (0.89, (1.37, 1.30, 1.14))],
    "Broken light and dark fields", -5250, 2280
)

mottle_amount = add(
    mul(spot_density, 0.61, "Dorsal colour variation", -4980, 2250),
    mul(skin_mask, 0.21, "Pale skin variation", -4980, 2070),
    "Mottling along the flanks", -4730, 2240
)
body_color = rgb_mix(body_color, mottle_tint, mottle_amount,
                     "Broken yellow-brown skin", -4250, 2510, 'MULTIPLY')


# Crowded markings of different sizes merge into irregular patches.
warp, warp_rgb = noise(P, 86.0, 3.9, 0.66, 0.58,
                       "Coarse pigment distortion", -5510, 1600)
warp2, warp2_rgb = noise(P, 252.0, 3.1, 0.68, 0.46,
                         "Fine pigment distortion", -5510, 1300)

warp_center = vm('SUBTRACT', warp_rgb, (0.5, 0.5, 0.5),
                 "Centred pigment distortion", -5250, 1620)
warp2_center = vm('SUBTRACT', warp2_rgb, (0.5, 0.5, 0.5),
                  "Centred fine distortion", -5250, 1300)
warp_vector = vm('SCALE', warp_center, 0.0067,
                 "Millimetre organic distortion", -5010, 1600)
warp2_vector = vm('SCALE', warp2_center, 0.00174,
                  "Soft irregular margins", -5010, 1300)
warp_vector = vm('ADD', warp_vector, warp2_vector,
                 "Combined natural distortion", -4770, 1530)
spot_coord = vm('ADD', P, warp_vector,
                "Distorted pigment coordinates", -4530, 1530)
spot_coord = vm('MULTIPLY', spot_coord, (1.06, 0.91, 1.03),
                "Slightly elongated markings", -4290, 1530)

cells = voronoi(spot_coord, 218.0, 'F1',
                "Crowded primary chromatophores", -4030, 1660)
small_coord = vm('ADD', spot_coord, (0.067, -0.032, 0.081),
                 "Offset pigment coordinates", -4290, 1190)
small_cells = voronoi(small_coord, 356.0, 'F1',
                      "Smaller pigment islands", -4030, 1190)

spot_noise, spot_noise_rgb = noise(
    spot_coord, 161.0, 3.4, 0.68, 0.41,
    "Marbled pigment bridges", -4030, 810
)
patches, patch_rgb = noise(
    P, 117.0, 3.1, 0.69, 0.52,
    "Irregular spot size fields", -4030, 480
)

radius = add(
    mul(patches, 0.73, "Variable spot dimensions", -3760, 480),
    0.102, "Primary pigment radius", -3520, 480
)
radius = add(
    radius,
    mul(sub(mottle, 0.5, "Local pigment density", -3760, 270),
        0.40, "Merged patch density", -3520, 270),
    "Varying spot radius", -3280, 490
)

disturbance = add(
    mul(sub(spot_noise, 0.50, "Irregular pigment contours", -3760, 900),
        0.57, "Contour breakup", -3520, 900),
    mul(sub(fine, 0.50, "Fine contour variation", -3760, 690),
        0.17, "Fine margins", -3520, 690),
    "Soft organic contours", -3280, 880
)

distance = add(cells.outputs["Distance"], disturbance,
               "Uneven primary pigment distance", -3050, 1320)
delta = sub(radius, distance, "Primary pigment interior", -2810, 1320)
threshold = add(delta, 0.50, "Soft primary threshold", -2570, 1320)

spot_core = ramp(
    threshold,
    [(0.225, 0.0), (0.330, 0.06), (0.422, 0.24),
     (0.530, 0.61), (0.663, 0.91), (0.792, 1.0)],
    "Diffused primary pigment margins", -2330, 1320
)

small_distance = add(
    small_cells.outputs["Distance"],
    mul(disturbance, 0.62, "Small pigment distortion", -3040, 1020),
    "Uneven smaller spots", -2790, 1010
)
small_field = ramp(
    small_distance,
    [(0.025, 1.0), (0.171, 0.88), (0.296, 0.55),
     (0.431, 0.15), (0.578, 0.0)],
    "Soft small markings", -2550, 1010
)
small_field = mul(
    small_field,
    ramp(patches, [(0.18, 0.16), (0.39, 0.42),
                   (0.55, 0.71), (0.78, 0.94)],
         "Clustered smaller pigment", -2540, 750),
    "Intermixed small markings", -2270, 980
)

marble = ramp(
    spot_noise,
    [(0.13, 1.0), (0.29, 0.84), (0.40, 0.43),
     (0.49, 0.12), (0.59, 0.0)],
    "Soft connecting pigment", -2560, 460
)
marble = mul(marble, 0.64, "Irregular marbling", -2300, 470)

spot_field = math_node('MAXIMUM', spot_core, small_field,
                       "Overlapping pigment scales", (-2030, 1230))
spot_field = add(
    spot_field,
    mul(marble, sub(1.0, spot_field, "Unmarked skin", -2010, 830),
        "Pigment bridges", -1760, 830),
    "Merged brown islands", -1520, 1200
)

coverage = add(
    mul(spot_density, 1.09, "Dorsal marking density", -3000, 2130),
    mul(sub(mottle, 0.5, "Broken ventral boundary", -3230, 1910),
        1.24, "Pigment boundary variation", -2990, 1910),
    "Uneven ventral transition", -2750, 2090
)
coverage = sat(coverage, "Limited pigment density", -2510, 2090)
limit = ramp(
    spot_density,
    [(0.0, 0.0), (0.034, 0.12), (0.125, 0.55),
     (0.245, 0.84), (0.41, 1.0)],
    "Cream belly pigment limit", -2510, 1830
)
coverage = mul(coverage, limit, "Fading markings on sides", -2250, 2070)

spot_hue_noise, hue_rgb = noise(
    spot_coord, 132.0, 2.8, 0.66, 0.30,
    "Warm chromatophore colour changes", -1990, 410
)
spot_hue = ramp(
    spot_hue_noise,
    [(0.08, (0.054, 0.033, 0.013)),
     (0.25, (0.073, 0.042, 0.015)),
     (0.39, (0.100, 0.054, 0.017)),
     (0.53, (0.142, 0.073, 0.021)),
     (0.67, (0.197, 0.100, 0.027)),
     (0.80, (0.251, 0.132, 0.038)),
     (0.94, (0.302, 0.163, 0.054))],
    "Umber through yellow-orange brown", -1720, 410
)
spot_hue = rgb_mix(spot_hue, cloud_color, 0.49,
                   "Local warm brown markings", -1450, 420, 'MULTIPLY')

spot_alpha = mul(spot_field, coverage, "Wild cod maculation", -1260, 1350)
spot_alpha = mul(spot_alpha, 0.93, "Subdermal pigment depth", -1020, 1350)
body_color = rgb_mix(body_color, spot_hue, spot_alpha,
                     "Irregular crowded markings", -770, 2280)

belly_tint = ramp(
    mottle,
    [(0.12, (0.80, 0.73, 0.70)),
     (0.35, (0.93, 0.88, 0.86)),
     (0.54, (1.026, 1.012, 1.007)),
     (0.72, (1.11, 1.09, 1.061)),
     (0.89, (1.16, 1.12, 1.08))],
    "Cream and faint pink-grey variation", -1000, 2650
)
belly_strength = mul(belly_mask, 0.59, "Soft belly colour depth", -720, 2670)
body_color = rgb_mix(body_color, belly_tint, belly_strength,
                     "Pale throat and belly", -455, 2280, 'MULTIPLY')


belly_vein = ramp(warp, [(0.30, 0.0), (0.44, 0.25), (0.50, 1.0), (0.56, 0.25), (0.70, 0.0)], "Grey veining", 0, 3900)
belly_cloud = ramp(patches, [(0.30, 0.0), (0.50, 0.35), (0.68, 1.0)], "Grey belly clouds", 0, 4100)
belly_dirt = mul(add(mul(belly_vein, 0.30, "a", 0, 0), mul(belly_cloud, 0.42, "b", 0, 0), "c", 0, 0), mul(belly_mask, skin_mask, "d", 0, 0), "Belly pattern", 0, 0)
body_color = rgb_mix(body_color, (0.430, 0.425, 0.420, 1.0), belly_dirt, "Grey pattern on the belly", 0, 0)
belly_pink = mul(ramp(broad, [(0.42, 0.0), (0.62, 1.0)], "Pink fields", 0, 0), mul(belly_mask, 0.26, "e", 0, 0), "Pink breath", 0, 0)
body_color = rgb_mix(body_color, (0.690, 0.470, 0.410, 1.0), belly_pink, "Pink belly", 0, 0)
back_deep = mul(mul(sub(1.0, belly_mask, "f", 0, 0), skin_mask, "g", 0, 0), ramp(spot_density, [(0.45, 0.0), (0.95, 0.55)], "h", 0, 0), "Deep back", 0, 0)
body_color = rgb_mix(body_color, (0.62, 0.60, 0.52, 1.0), back_deep, "Darker back", 0, 0, 'MULTIPLY')

# Fine grain keeps the skin from looking airbrushed at arm's length.
skin_grain = ramp(fine, [(0.24, (0.70, 0.68, 0.64)), (0.47, (0.96, 0.95, 0.94)), (0.58, (1.05, 1.05, 1.04)), (0.80, (1.24, 1.21, 1.15))],
                  "Fine skin grain", -700, 2900)
body_color = rgb_mix(body_color, skin_grain, mul(mul(skin_mask, sub(1.0, mul(belly_mask, 0.75, "Smooth belly", -900, 2900), "Less grain below", -800, 2900), "Skin above the belly", -700, 2800), 0.55, "Grain on skin", -600, 2800), "Grainy skin", -400, 2700, 'MULTIPLY')

# A pale, uneven lateral band softens and narrows towards the peduncle.
line_drift = mul(sub(mottle, 0.5, "Large scale line drift", -1260, 3350),
                 1.78, "Gentle lateral variation", -1010, 3350)
line_jitter = mul(sub(fine, 0.5, "Fine line drift", -1260, 3150),
                  3.10, "Fine irregular edges", -1010, 3150)
line_distance = add(lateral_distance, line_drift,
                    "Arched lateral distance", -755, 3350)
line_distance = add(line_distance, line_jitter,
                    "Uneven lateral distance", -510, 3350)
line_distance = absolute(line_distance, "Lateral centre distance", -260, 3350)

tail_progress = sat(
    mul(sub(s_mm, 132.0, "Distance behind opercle", -1000, 2920),
        1.0 / 287.0, "Lateral taper", -755, 2920),
    "Lateral taper range", -510, 2920
)
line_radius = sub(
    1.80, mul(tail_progress, 0.83, "Narrower caudal line", -255, 2920),
    "Local lateral half width", -10, 2920
)
line_radius = add(
    line_radius,
    mul(sub(patches, 0.5, "Natural line width changes", -255, 2720),
        1.12, "Local width irregularity", -10, 2720),
    "Variable pale line radius", 235, 2920
)
line_ratio = math_node('DIVIDE', line_distance, line_radius,
                       "Normalised line distance", (235, 3350))
line_ratio = mul(line_ratio, 0.51, "Soft line profile", 480, 3350)
line_band = ramp(
    line_ratio,
    [(0.0, 1.0), (0.17, 0.94), (0.34, 0.76),
     (0.51, 0.48), (0.70, 0.16), (0.91, 0.0)],
    "Diffused lateral pigmentation", 725, 3350
)
line_break = ramp(
    patches,
    [(0.11, 0.035), (0.26, 0.14), (0.345, 0.41),
     (0.455, 0.78), (0.59, 0.97), (0.78, 1.0)],
    "Small breaks in the lateral line", 720, 3020
)
line_band = mul(line_band, line_mask, "Line behind the gill flap", 980, 3340)
line_band = mul(line_band, line_break, "Uneven line continuity", 1220, 3340)
line_band = mul(line_band, 0.46, "Subdermal cream pigment", 1460, 3340)

line_color = rgb_mix(
    (0.459, 0.423, 0.306, 1.0),
    (0.707, 0.654, 0.505, 1.0),
    mottle, "Natural lateral cream", 1210, 3010
)
body_color = rgb_mix(body_color, line_color, line_band,
                     "Soft arched lateral line", 1700, 2460)


# Soft branching fin rays in colour and relief.
ray_wobble = mul(sub(fine, 0.5, "Ray fibre variation", -4640, 130),
                 0.109, "Uneven fibre spacing", -4400, 130)
ray_phase = add(phase, ray_wobble, "Continuous ray phase", -4160, 130)
ray_angle = mul(ray_phase, TAU, "Primary ray period", -3920, 130)
ray_primary = math_node('COSINE', ray_angle, None,
                        "Low primary fin rays", (-3680, 130))
fork_amount = ramp(
    fin_r, [(0.0, 0.0), (0.33, 0.0), (0.58, 0.31),
            (0.79, 0.78), (1.0, 1.0)],
    "Branches near the free edge", -3910, -185
)
branch_angle = add(
    mul(ray_angle, 2.0, "Divided ray frequency", -3660, -170),
    mul(sub(mottle, 0.5, "Ray branch asymmetry", -3900, -420),
        1.73, "Uneven secondary fibres", -3660, -420),
    "Branching ray direction", -3420, -190
)
secondary = math_node('COSINE', branch_angle, None,
                      "Fine divided rays", (-3170, -190))
ray_weight = mul(fork_amount, 0.56, "Distal branch depth", -3170, -430)
rays = add(
    mul(ray_primary, sub(1.0, ray_weight, "Primary ray share", -2910, 120),
        "Primary fibre strength", -2670, 120),
    mul(secondary, ray_weight, "Secondary fibre strength", -2670, -130),
    "Soft branching rays", -2430, 80
)
ray_field = mul(rays, fin_mask, "Membrane relief only", -2190, 80)
ray_tone = add(mul(ray_field, 0.21, "Subtle ray contrast", -1950, 80),
               1.0, "Natural ray colour", -1710, 80)
body_color = rgb_mix(body_color, ray_tone, 1.0,
                     "Subtle fin fibres", 1940, 2380, 'MULTIPLY')

fin_mottle = ramp(
    mottle,
    [(0.10, (0.58, 0.53, 0.39)),
     (0.36, (0.79, 0.75, 0.60)),
     (0.56, (1.08, 1.03, 0.87)),
     (0.82, (1.29, 1.19, 0.99))],
    "Uneven membrane colour", 1430, 2000
)
body_color = rgb_mix(
    body_color, fin_mottle,
    mul(fin_mask, 0.51, "Membrane colour variation", 1680, 2000),
    "Wet folded fin membranes", 2190, 2340, 'MULTIPLY'
)


# The dental detail is entirely within the inner oral texture.
tooth_phase = add(
    mul(s_mm, 5.82, "Tiny oral tooth spacing", -1870, -460),
    mul(sub(fine, 0.5, "Tooth spacing variation", -2110, -685),
        1.86, "Irregular teeth", -1870, -685),
    "Fine tooth phase", -1630, -460
)
tooth_wave = math_node('COSINE', tooth_phase, None,
                       "Minute teeth", (-1390, -460))
tooth_wave = add(mul(tooth_wave, 0.5, "Tooth shape", -1150, -460),
                 0.5, "Positive dental detail", -910, -460)
tooth_wave = ramp(
    tooth_wave, [(0.0, 0.13), (0.42, 0.27), (0.68, 0.69), (1.0, 1.0)],
    "Soft ivory tooth tips", -670, -460
)
tooth_amount = mul(tooth_mask, tooth_wave, "Inner tooth band", -410, -460)
tooth_amount = mul(tooth_amount, 0.66, "Restrained tooth colour", -170, -460)
body_color = rgb_mix(
    body_color, (0.665, 0.516, 0.387, 1.0), tooth_amount,
    "Pale pink mouth and fine teeth", 2430, 2280
)


# Localised soft-ended handling marks and faint ventral vessels.
mark_warp_x = mul(sub(warp, 0.5, "Mark distortion X", -5330, -860),
                  1.94, "Organic mark curvature", -5090, -860)
mark_warp_s = mul(sub(warp2, 0.5, "Mark distortion Y", -5330, -1070),
                  0.98, "Fine mark curvature", -5090, -1070)
mark_x = add(x_mm, mark_warp_x, "Distorted transverse position", -4850, -870)
mark_s = add(s_mm, mark_warp_s, "Distorted lengthwise position", -4850, -1080)


def soft_mark(x0, s0, x1, s1, width, name, x, y):
    dx = x1 - x0
    ds = s1 - s0
    mag = sqrt(dx * dx + ds * ds)
    cx = (x0 + x1) * 0.5
    cs = (s0 + s1) * 0.5
    ux = dx / mag
    us = ds / mag
    a = sub(mark_x, cx, name + " X", x, y)
    b = sub(mark_s, cs, name + " Y", x, y - 175)
    along = add(
        mul(a, ux, name + " Along X", x + 210, y),
        mul(b, us, name + " Along Y", x + 210, y - 175),
        name + " Along", x + 420, y
    )
    across = add(
        mul(a, -us, name + " Across X", x + 210, y - 350),
        mul(b, ux, name + " Across Y", x + 210, y - 525),
        name + " Across", x + 420, y - 350
    )
    along = mul(along, 2.0 / mag, name + " Length", x + 630, y)
    across = mul(across, 1.0 / width, name + " Width", x + 630, y - 350)
    v = combine(along, across, 0.0, name + " Profile", x + 840, y - 110)
    radius = length(v, name + " Radius", x + 1050, y - 110)
    return ramp(radius, [(0.0, 1.0), (0.32, 0.92),
                         (0.64, 0.55), (0.88, 0.13), (1.0, 0.0)],
                name, x + 1260, y - 110)


vein1 = soft_mark(45.8, 90.5, 53.7, 114.8, 0.75,
                  "Subtle throat vein", -4450, -1500)
vein2 = soft_mark(49.5, 101.5, 56.1, 106.7, 0.57,
                  "Fine vein branch", -4450, -2190)
vein3 = soft_mark(54.9, 119.4, 57.2, 137.5, 0.71,
                  "Small ventral vein", -4450, -2880)
vein4 = soft_mark(50.8, 124.3, 55.8, 130.3, 0.56,
                  "Short ventral vein branch", -4450, -3570)

v12 = math_node('MAXIMUM', vein1, vein2, "Throat vessels", (-2880, -1550))
v34 = math_node('MAXIMUM', vein3, vein4, "Ventral vessels", (-2880, -2780))
veins = math_node('MAXIMUM', v12, v34, "A few faint veins", (-2640, -1840))
veins = mul(veins, belly_mask, "Veins within pale skin", -2390, -1840)
veins = mul(veins, one_side, "veins on one side", 0, 0)
veins = mul(veins, 0.245, "Subtle subcutaneous colour", -2150, -1840)
body_color = rgb_mix(
    body_color, (0.427, 0.284, 0.279, 1.0), veins,
    "Faint pink-grey ventral veins", 2680, 2220
)

scrape1 = soft_mark(-9.1, 221.0, -3.6, 230.3, 1.32,
                    "Small handling scrape", -2010, -2100)
scrape2 = soft_mark(12.3, 273.6, 15.4, 280.5, 1.08,
                    "Faint flank scrape", -2010, -2790)
scrape3 = soft_mark(-19.1, 104.0, -15.6, 108.8, 1.01,
                    "Small cheek scuff", -2010, -3480)

scrapes = math_node('MAXIMUM', scrape1, scrape2,
                    "Scattered handling marks", (-470, -2180))
scrapes = math_node('MAXIMUM', scrapes, scrape3,
                    "Local skin scuffs", (-240, -2180))
scrapes = mul(scrapes, skin_mask, "Scuffs on skin", 0, -2180)
scrapes = mul(scrapes, one_side, "scrapes on one side", 0, 0)
scrapes = mul(scrapes, 0.34, "Subtle scrape pigment loss", 240, -2180)
body_color = rgb_mix(
    body_color, (0.551, 0.492, 0.357, 1.0), scrapes,
    "Small soft handling scrapes", 2920, 2170
)

slime1 = soft_mark(7.6, 151.5, 14.1, 182.4, 1.16,
                   "Thin wet handling streak", 460, -2240)
slime2 = soft_mark(-10.4, 296.6, -8.0, 319.4, 0.95,
                   "Thin caudal slime streak", 460, -2930)
slime3 = soft_mark(25.7, 190.8, 29.4, 208.0, 1.04,
                   "Soft belly slime streak", 460, -3620)

slime = math_node('MAXIMUM', slime1, slime2,
                  "Local wet streaks", (1990, -2320))
slime = math_node('MAXIMUM', slime, slime3,
                  "Scattered slime film", (2230, -2320))
slime = mul(slime, skin_mask, "Wet streaks on skin", 2470, -2320)
slime = mul(slime, one_side, "slime on one side", 0, 0)


# Small scales, loose skin and underlying muscle affect normals only.
scale_coord = vm('MULTIPLY', P, (1.15, 0.85, 1.03),
                 "Small scale proportions", -5350, -4310)
scale_warp = vm('SCALE', warp_center, 0.00052,
                "Irregular scale placement", -5110, -4520)
scale_coord = vm('ADD', scale_coord, scale_warp,
                 "Fine organic scales", -4870, -4310)
scale_cells = voronoi(scale_coord, 760.0, 'DISTANCE_TO_EDGE',
                      "Very fine scale edges", -4630, -4310)
scale_height = ramp(
    scale_cells.outputs["Distance"],
    [(0.0, 0.28), (0.042, 0.39), (0.128, 0.61), (0.335, 0.70)],
    "Very shallow scale relief", -4370, -4310
)

micro, micro_rgb = noise(P, 1740.0, 2.4, 0.63, 0.21,
                         "Wet microstructure", -5350, -4810)
dents, dents_rgb = noise(P, 92.0, 3.2, 0.67, 0.50,
                         "Small slack skin depressions", -5350, -5110)

muscle_x = mul(absolute(lateral_distance, "Muscle arc distance", -5020, -5470),
               0.00045, "Curved muscle offset", -4780, -5470)
muscle_y = add(py, muscle_x, "Myomere alignment", -4540, -5470)
muscle_y = add(
    muscle_y,
    mul(sub(broad, 0.5, "Underlying muscle asymmetry", -4770, -5700),
        0.018, "Uneven muscle intervals", -4530, -5700),
    "Soft muscle alignment", -4290, -5470
)
muscle_phase = mul(muscle_y, 368.0, "Underlying muscle groups", -4050, -5470)
muscle_wave = math_node('SINE', muscle_phase, None,
                        "Faint muscle shape", (-3810, -5470))
muscle_strength = ramp(
    mottle, [(0.1, 0.021), (0.38, 0.053), (0.69, 0.086), (0.90, 0.103)],
    "Local muscle depth", -3800, -5720
)
muscle_wave = mul(muscle_wave, muscle_strength,
                  "Soft muscle relief", -3550, -5470)

scale_relief = mul(scale_height, 0.62, "Fine scale depth", -4110, -4310)
skin_relief = add(
    scale_relief, mul(dents, 0.36, "Loose skin depth", -4110, -4680),
    "Small scale and skin relief", -3870, -4310
)
skin_relief = add(skin_relief, muscle_wave,
                  "Soft muscle under skin", -3310, -4470)
skin_relief = mul(skin_relief, skin_mask, "Skin relief only", -3070, -4470)

fin_relief = mul(ray_field, 0.85, "Soft fin rays", -3060, -4210)
height_field = add(skin_relief, fin_relief,
                   "Skin and membrane relief", -2820, -4470)
height_field = add(
    height_field, mul(micro, 0.23, "Fine slime texture", -2820, -4800),
    "Wet organic surface", -2580, -4470
)
height_field = sub(
    height_field, mul(scrapes, 0.18, "Shallow handling wear", -2570, -4200),
    "Small handling impressions", -2330, -4470
)
not_eye = sub(1.0, eye_mask, "Preserve corneal clarity", -2090, -4740)
height_field = mul(height_field, not_eye,
                   "Smooth optical surface", -1850, -4470)

bump = N("ShaderNodeBump", "Fine scales and soft tissue relief", -1570, -4420)
bump.inputs["Strength"].default_value = 0.56
bump.inputs["Distance"].default_value = 0.00030
connect(height_field, bump.inputs["Height"])


# Interrupted wet film with small glints and subdued broad reflections.
wet, wet_rgb = noise(P, 236.0, 4.4, 0.69, 0.46,
                     "Small broken wet highlights", -1610, -4970)
wet_variation = mul(sub(wet, 0.5, "Centred wetness", -1350, -4970),
                    0.45, "Wet film variation", -1110, -4970)
roughness = add(base_rough, wet_variation,
                "Local skin roughness", -870, -4970)
roughness = sub(roughness, 0.055, "Freshly landed", -800, -4900)
roughness = add(
    roughness,
    mul(sub(mottle, 0.5, "Broad wetness changes", -1120, -5210),
        0.19, "Uneven wet patches", -880, -5210),
    "Broken wet film", -630, -4970
)
roughness = add(
    roughness,
    mul(sub(micro, 0.5, "Minute wetness changes", -870, -5450),
        0.135, "Fine interrupted glints", -630, -5450),
    "Fine wet surface", -390, -4970
)
roughness = add(
    roughness, mul(belly_mask, -0.075, "Wet belly", -380, -4680),
    "Gentler belly highlights", -140, -4970
)
roughness = sub(
    roughness, mul(slime, 0.104, "Fresh slime sheen", -130, -4680),
    "Handling streak gloss", 100, -4970
)
roughness = add(
    roughness, mul(scrapes, 0.14, "Duller scuffed skin", 110, -4710),
    "Scuff roughness", 340, -4970
)
roughness = math_node('MAXIMUM', roughness, 0.23,
                      "Minimum slime roughness", (580, -4970))
roughness = math_node('MINIMUM', roughness, 0.60,
                      "Maximum slime roughness", (820, -4970))


# Natural orbital pigmentation and slight post-mortem corneal haze.
ocular_x = add(eye_x, 0.021, "Small orbital offset", -5350, -6310)
ocular_y = sub(eye_y, 0.034, "Pupil offset", -5350, -6510)
pear = add(mul(ocular_x, 0.165, "Pupil taper", -5110, -6310),
           1.0, "Pear-shaped pupil width", -4870, -6310)
pupil_y = mul(ocular_y, pear, "Asymmetrical pupil", -4630, -6510)
pupil_x = add(
    ocular_x,
    mul(mul(ocular_y, ocular_y, "Pupil curvature", -4870, -6740),
        0.077, "Gentle pupil asymmetry", -4630, -6740),
    "Natural pupil shape", -4390, -6310
)

pupil_plane = combine(pupil_x, pupil_y, 0.0,
                      "Dark pupil plane", -4150, -6420)
pupil_radius = length(pupil_plane, "Pupil radius", -3910, -6420)
eye_plane = combine(eye_x, eye_y, 0.0,
                    "Optical surface plane", -4150, -7000)
eye_radius = length(eye_plane, "Iris radius", -3910, -7000)
eye_unit = vm('NORMALIZE', eye_plane, None,
              "Radial iris direction", -3670, -7000)

iris_noise, iris_rgb = noise(
    eye_unit, 10.3, 3.4, 0.68, 0.41,
    "Irregular iris fibres", -3420, -7000
)
iris_fine, iris_fine_rgb = noise(
    eye_unit, 38.7, 2.8, 0.64, 0.32,
    "Fine brassy fibres", -3420, -7310
)
iris_blots, iris_blots_rgb = noise(
    eye_plane, 4.68, 3.2, 0.66, 0.44,
    "Dark mottled iris patches", -3420, -7620
)

iris_offset = mul(sub(iris_noise, 0.5, "Iris edge variation", -3150, -6790),
                  0.127, "Uneven pupil boundary", -2910, -6790)
pupil_radius = add(pupil_radius, iris_offset,
                   "Soft irregular pupil edge", -2670, -6420)
inner_iris = ramp(
    pupil_radius,
    [(0.0, 0.0), (0.576, 0.0), (0.625, 0.14),
     (0.690, 0.79), (0.750, 1.0), (1.0, 1.0)],
    "Large slightly pear-shaped pupil", -2420, -6420
)
outer_iris = ramp(
    eye_radius,
    [(0.0, 1.0), (0.790, 1.0), (0.859, 0.84),
     (0.928, 0.27), (0.986, 0.0)],
    "Soft dark limbus", -2420, -6700
)
iris_band = mul(inner_iris, outer_iris,
                "Natural irregular iris", -2150, -6430)

iris_tint = ramp(
    iris_noise,
    [(0.08, (0.061, 0.035, 0.012)),
     (0.27, (0.109, 0.067, 0.022)),
     (0.42, (0.189, 0.124, 0.044)),
     (0.56, (0.286, 0.198, 0.078)),
     (0.70, (0.365, 0.282, 0.140)),
     (0.91, (0.463, 0.384, 0.234))],
    "Dull brassy-brown iris", -3140, -7130
)
iris_fibres = ramp(
    iris_fine,
    [(0.08, 0.44), (0.32, 0.63), (0.54, 0.90), (0.84, 1.0)],
    "Irregular fine iris fibre depth", -2890, -7430
)
iris_patches = ramp(
    iris_blots,
    [(0.12, 0.17), (0.32, 0.34), (0.45, 0.66),
     (0.59, 0.92), (0.84, 1.0)],
    "Dark iris mottling", -2890, -7740
)
iris_top = add(mul(eye_x, 0.264, "Dorsal iris shading", -2650, -8030),
               0.760, "Darker upper iris", -2410, -8030)
iris_tint = rgb_mix(iris_tint, iris_fibres, 0.76,
                    "Brassy radial striations", -2640, -7120, 'MULTIPLY')
iris_tint = rgb_mix(iris_tint, iris_patches, 0.82,
                    "Irregular dark brassy patches", -2390, -7110, 'MULTIPLY')
iris_tint = rgb_mix(iris_tint, iris_top, 1.0,
                    "Subdued upper iris", -2140, -7110, 'MULTIPLY')

cloudy_pupil = ramp(
    mottle,
    [(0.11, (0.006, 0.009, 0.008)),
     (0.36, (0.011, 0.015, 0.014)),
     (0.57, (0.018, 0.024, 0.022)),
     (0.86, (0.033, 0.041, 0.037))],
    "Inactive slightly cloudy pupil", -1910, -6760
)
eye_color = rgb_mix(cloudy_pupil, iris_tint, iris_band,
                    "Natural landed cod eye", -1650, -6450)

veil = ramp(
    eye_radius,
    [(0.0, 0.010), (0.36, 0.008),
     (0.68, 0.004), (1.0, 0.0)],
    "Subtle corneal haze", -1640, -7020
)
eye_color = rgb_mix(eye_color, (0.134, 0.157, 0.143, 1.0),
                    veil, "Slight post-mortem clouding", -1370, -6450)

eye_rough = add(
    0.119,
    mul(fine, 0.053, "Fine corneal variation", -1110, -6820),
    "Glossy domed cornea", -870, -6820
)
roughness = add(
    mul(roughness, not_eye, "Skin wetness outside eye", 1080, -4970),
    mul(eye_rough, eye_mask, "Corneal gloss only", 1080, -5240),
    "Anatomical roughness", 1330, -4970
)

final_color = rgb_mix(body_color, eye_color, eye_mask,
                      "Complete Atlantic cod pigmentation", 3190, 2080)

shader = N("ShaderNodeBsdfPrincipled", "Wet Atlantic cod", 3490, 1710)
shader.inputs["Metallic"].default_value = 0.0
connect(final_color, shader.inputs["Base Color"])
connect(roughness, shader.inputs["Roughness"])
links.new(bump.outputs["Normal"], shader.inputs["Normal"])

output = N("ShaderNodeOutputMaterial", "LineCod Surface", 3850, 1710)
links.new(shader.outputs["BSDF"], output.inputs["Surface"])

mesh.update()
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

assert obj.name == "LineCod"
assert len(mesh.polygons) <= 14000
assert len(mesh.materials) == 1
assert abs(min(v.co.z for v in mesh.vertices)) < 0.000001
assert abs(max(v.co.y for v in mesh.vertices) - 0.360) < 0.0005
