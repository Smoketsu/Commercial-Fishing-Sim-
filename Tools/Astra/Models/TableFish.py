import bpy
import math
import random
from mathutils import Vector

random.seed(403817)

PI = math.pi
TAU = 2.0 * PI

# TableFish, juvenile Pollachius virens.
# Construction coordinates are millimetres.
# The completed mesh uses metres, with the head facing -Y.

V, F, S, A, B, R = [], [], [], [], [], []
sharp = set()
seams = set()


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def interp(table, s):
    if s <= table[0][0]:
        return table[0][1:]
    if s >= table[-1][0]:
        return table[-1][1:]
    for a, b in zip(table, table[1:]):
        if a[0] <= s <= b[0]:
            t = (s - a[0]) / (b[0] - a[0])
            return tuple(lerp(x, y, t) for x, y in zip(a[1:], b[1:]))
    return table[-1][1:]


def vertex(x, s, z, skin=(0.5, 0.0, 0.0),
           local=(0.0, 0.0, 0.0), region=(0.0, 0.0, 0.0)):
    i = len(V)
    V.append((float(x), float(s), float(z)))
    A.append(tuple(skin))
    B.append(tuple(local))
    R.append(tuple(region))
    return i


def face(indices, smooth=True):
    p = []
    for i in indices:
        if not p or p[-1] != i:
            p.append(i)
    if len(p) > 1 and p[0] == p[-1]:
        p.pop()
    if len(p) >= 3:
        if len(set(p)) != len(p):
            raise RuntimeError("Repeated polygon vertex")
        F.append(tuple(p))
        S.append(smooth)


def edgekey(a, b):
    return min(a, b), max(a, b)


def seam(a, b):
    if a != b:
        seams.add(edgekey(a, b))


def crease(a, b):
    if a != b:
        sharp.add(edgekey(a, b))


def bridge(a, b):
    assert len(a) == len(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]))


def cap(ring):
    count = len(ring)
    p = [sum(V[i][k] for i in ring) / count for k in range(3)]
    a = [sum(A[i][k] for i in ring) / count for k in range(3)]
    b = [sum(B[i][k] for i in ring) / count for k in range(3)]
    r = [sum(R[i][k] for i in ring) / count for k in range(3)]
    c = vertex(*p, a, b, r)
    for i in range(count):
        face((ring[i], ring[(i + 1) % count], c))
    return c


# Axial position, dorsal edge, ventral edge, lateral half-thickness,
# centre height and lateral-line position.
profile = [
    (0.0,    1.15,  5.36,  1.68,  9.22, -3.70),
    (1.8,   -0.09,  6.78,  3.20,  9.40, -3.79),
    (4.0,   -3.75,  7.74,  4.72,  9.56, -3.93),
    (7.4,   -6.53,  9.34,  5.96,  9.83, -4.12),
    (11.3,  -8.94, 10.64,  7.01, 10.12, -4.37),
    (15.3, -10.83, 11.66,  7.96, 10.33, -4.56),
    (19.5, -12.37, 12.63,  8.69, 10.51, -4.68),
    (23.5, -13.94, 14.02,  9.40, 10.76, -4.72),
    (27.7, -15.13, 15.52, 10.04, 10.93, -4.73),
    (31.0, -16.05, 16.72, 10.64, 11.09, -4.70),
    (37.0, -17.68, 18.36, 11.23, 11.43, -4.59),
    (43.0, -18.97, 19.83, 11.65, 11.63, -4.43),
    (47.0, -19.77, 20.54, 11.93, 11.87, -4.29),
    (52.0, -20.42, 21.12, 12.15, 12.00, -4.08),
    (58.0, -20.83, 21.19, 12.25, 12.02, -3.91),
    (66.0, -21.33, 20.60, 12.21, 11.89, -3.71),
    (74.0, -21.47, 19.27, 12.02, 11.55, -3.55),
    (81.0, -21.18, 18.12, 11.82, 11.15, -3.39),
    (88.0, -20.53, 16.92, 11.42, 10.69, -3.20),
    (94.0, -19.70, 15.94, 10.98, 10.27, -3.01),
    (101.0,-18.29, 14.71, 10.31,  9.64, -2.73),
    (108.0,-16.87, 13.48,  9.57,  8.97, -2.41),
    (114.0,-15.51, 12.59,  9.02,  8.49, -2.06),
    (122.0,-13.28, 11.92,  8.11,  7.77, -1.53),
    (129.0,-11.45, 11.38,  7.32,  7.10, -0.99),
    (136.0, -9.54, 10.36,  6.55,  6.45, -0.45),
    (142.0, -8.00,  9.53,  5.89,  5.86,  0.03),
    (148.0, -6.53,  8.76,  5.19,  5.31,  0.54),
    (154.0, -5.07,  8.09,  4.59,  4.86,  1.01),
    (160.0, -3.94,  7.85,  3.94,  4.34,  1.53),
    (165.0, -3.57,  7.80,  3.56,  3.98,  1.92),
    (170.0, -3.97,  8.49,  3.14,  3.66,  2.22),
    (176.0, -5.04, 10.15,  1.72,  3.06,  2.57),
]


def section(s):
    return interp(profile, s)


def skin_data(x, s, gill=0.0):
    d, b, w, h, line = section(s)
    return (clamp((x - d) / max(0.001, b - d)), x - line, gill)


def body_vertex(x, s, z, gill=0.0, oral=0.0):
    return vertex(
        x, s, z, skin_data(x, s, gill),
        (0.0, 0.0, 0.0), (0.0, 0.0, oral)
    )


def height_at(h, w, q):
    if q < 0.0:
        return h + w * max(-0.935, q * 1.018)
    return h + w * q


def side_surface(x, s, side):
    d, b, w, h, line = section(s)
    u = clamp((2.0 * x - d - b) / max(0.001, b - d), -1.0, 1.0)
    return height_at(h, w, side * math.sqrt(max(0.0, 1.0 - u * u)))


def polygon_surface(x, s, side):
    d, b, w, h, line = section(s)
    points = []
    for j in range(11):
        a = PI * j / 10.0
        xx = (d + b) * 0.5 - (b - d) * 0.5 * math.cos(a)
        zz = height_at(h, w, side * math.sin(a))
        points.append((xx, zz))
    return interp(points, x)[0]


# ---------------------------------------------------------------------------
# Continuous head and recessed mouth.
# ---------------------------------------------------------------------------

jaw_rows = [
    (1.65, 0.00,  0.29, 2.54, 3.91, 5.27, 1.61, 1.53, 9.25, 9.16),
    (2.68, 0.94, -2.04, 2.30, 3.77, 6.45, 3.37, 3.02, 9.42, 9.23),
    (4.93, 3.15, -4.70, 2.39, 3.64, 7.64, 4.96, 4.58, 9.61, 9.42),
    (7.75, 7.06, -6.78, 2.75, 3.73, 9.09, 6.12, 5.84, 9.87, 9.78),
    (11.30,11.30,-8.94, 3.24, 3.86,10.64, 7.01, 7.01,10.12,10.12),
]

jaw_keys = list(range(7)) + [6.2, 6.4, 6.6, 6.8] + list(range(7, 11))
head = []
jaw_cos = math.cos(0.6 * PI)

for ri, (su, sl, d, upper, lower, belly, wu, wl, hu, hl) in enumerate(jaw_rows):
    row = {1: {}, -1: {}}

    for side in (1, -1):
        for j in range(7):
            if j == 0 and side < 0:
                row[side][j] = row[1][j]
                continue

            ang = PI * j / 10.0
            f = (1.0 - math.cos(ang)) / (1.0 - jaw_cos)
            x = lerp(d, upper, f)

            if j == 5:
                x += 0.75 * clamp((su - 5.0) / 6.3)

            z = height_at(hu, wu, side * math.sin(ang))
            row[side][j] = body_vertex(
                x, su, z, oral=0.70 if j == 6 else 0.0
            )

        throat_s = max(su, sl) + (0.58 if ri == 0 else 0.09)
        mx = (upper + lower) * 0.5
        mz = (hu + hl) * 0.5
        mw = min(wu, wl)

        row[side][6.2] = body_vertex(
            upper - 0.12, su + 0.06,
            height_at(hu, wu, side * 0.847), oral=1.11
        )
        row[side][6.4] = body_vertex(
            mx, throat_s,
            height_at(mz, mw, side * 0.625), oral=2.0
        )
        row[side][6.6] = body_vertex(
            lower + 0.12, sl + 0.07,
            height_at(hl, wl, side * 0.822), oral=1.19
        )
        row[side][6.8] = body_vertex(
            lower, sl,
            height_at(hl, wl, side * 0.95106), oral=0.78
        )

        for j in range(7, 11):
            if j == 10 and side < 0:
                row[side][j] = row[1][j]
                continue

            ang = PI * j / 10.0
            t = (jaw_cos - math.cos(ang)) / (1.0 + jaw_cos)
            x = lerp(lower, belly, t)
            z = height_at(hl, wl, side * math.sin(ang))
            row[side][j] = body_vertex(
                x, sl, z, oral=0.14 if j == 7 else 0.0
            )

    head.append(row)

for s in (15.3, 19.5, 23.5, 27.7):
    d, b, w, h, line = section(s)
    row = {1: {}, -1: {}}

    for side in (1, -1):
        for j in range(11):
            if j in (0, 10) and side < 0:
                row[side][j] = row[1][j]
                continue

            a = PI * j / 10.0
            x = (d + b) * 0.5 - (b - d) * 0.5 * math.cos(a)

            if j == 5:
                x += 1.14 * clamp((30.0 - s) / 6.5)
            if j == 6 and s == 15.3:
                x = 3.97

            z = height_at(h, w, side * math.sin(a))
            oral = 0.57 if j == 6 and s == 15.3 else 0.0
            row[side][j] = body_vertex(x, s, z, oral=oral)

    head.append(row)

first = head[0]
for a, b in zip(jaw_keys, jaw_keys[1:]):
    face((first[1][a], first[1][b], first[-1][b], first[-1][a]))
    seam(first[1][a], first[1][b])

for i in range(len(head) - 1):
    r0, r1 = head[i], head[i + 1]

    for side in (1, -1):
        a, b = r0[side], r1[side]

        if i < 4:
            for j, k in zip(jaw_keys, jaw_keys[1:]):
                face((a[j], a[k], b[k], b[j]))

        elif i == 4:
            for j in range(10):
                if 1 <= j < 5:
                    continue
                if j == 6:
                    mouth = [6, 6.2, 6.4, 6.6, 6.8]
                    for p, q in zip(mouth, mouth[1:]):
                        face((a[p], a[q], b[6]))
                    face((a[6.8], a[7], b[7], b[6]))
                else:
                    face((a[j], a[j + 1], b[j + 1], b[j]))

        else:
            for j in range(10):
                if 1 <= j < 5:
                    continue
                face((a[j], a[j + 1], b[j + 1], b[j]))

    seam(r0[1][0], r1[1][0])
    seam(r0[1][10], r1[1][10])


# Corneal domes stitched into the eye apertures.
def make_eye(side):
    cx = -4.83 if side > 0 else -4.76
    cs = 19.36 if side > 0 else 19.21

    previous = [
        head[6][side][5], head[7][side][5],
        head[8][side][5], head[8][side][4],
        head[8][side][3], head[8][side][2],
        head[8][side][1], head[7][side][1],
        head[6][side][1], head[5][side][1],
        head[4][side][1], head[4][side][2],
        head[4][side][3], head[4][side][4],
        head[4][side][5], head[5][side][5],
    ]

    for radius, lift, mask in [
        (1.067, 0.02, 0.00),
        (0.971, 0.40, 0.96),
        (0.853, 0.43, 1.00),
        (0.681, 1.16, 1.00),
        (0.379, 1.73, 1.00),
    ]:
        ring = []

        for j in range(16):
            a = TAU * j / 16.0
            irregular = 1.0 + 0.012 * math.sin(3.0 * a + 0.73)
            irregular += 0.006 * math.cos(5.0 * a - 0.23)

            u = radius * math.cos(a) * irregular
            v = radius * math.sin(a) * irregular
            x = cx + 4.02 * u    # by hand: eye 15% smaller
            s = cs + 4.17 * v
            z = side_surface(x, s, side)
            z += side * (lift + 0.047 * math.sin(a + 0.44))

            ring.append(vertex(
                x, s, max(0.055, z), skin_data(x, s),
                (u, v, 0.0), (0.0, mask, 0.0)
            ))

        bridge(previous, ring)
        previous = ring

    c = vertex(
        cx, cs, max(0.06, side_surface(cx, cs, side) + side * 1.94),
        skin_data(cx, cs), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    )

    for j in range(16):
        face((previous[j], previous[(j + 1) % 16], c))


make_eye(1)
make_eye(-1)

# The opercular opening fades into the cheek before reaching the back.
gill_edge = [
    34.20, 34.68, 36.76, 39.84, 42.42, 43.72,
    42.98, 40.43, 36.84, 34.29, 33.36
]
gill_relief = [
    0.0, 0.0, 0.045, 0.39, 0.86, 1.0,
    0.96, 0.79, 0.43, 0.075, 0.0
]
gill_tissue = [
    0.0, 0.0, 0.0, 0.11, 0.53, 0.91,
    1.0, 0.84, 0.38, 0.035, 0.0
]

gill_rows = []

for ri in range(6):
    row = {1: {}, -1: {}}

    for side in (1, -1):
        for j in range(11):
            if j in (0, 10) and side < 0:
                row[side][j] = row[1][j]
                continue

            f = gill_relief[j]
            t = gill_tissue[j]
            es = gill_edge[j] - (0.27 * f if side < 0 else 0.0)

            if ri == 0:
                s, lift, pink = lerp(27.7, es, 0.35), 0.05 * f, 0.0
            elif ri == 1:
                s, lift, pink = es - 2.15, 0.20 * f, 0.0
            elif ri == 2:
                s, lift, pink = es - 0.37, 0.26 * f, 0.055 * t
            elif ri == 3:
                s, lift, pink = es + 0.16, -0.12 * f, 0.88 * t
            elif ri == 4:
                s, lift, pink = es + 1.04, -0.095 * f, 0.095 * t
            else:
                s, lift, pink = 45.48, 0.0, 0.0

            d, b, w, h, line = section(s)
            ang = PI * j / 10.0
            x = (d + b) * 0.5 - (b - d) * 0.5 * math.cos(ang)
            z = height_at(h, w, side * math.sin(ang)) + side * lift

            row[side][j] = body_vertex(
                x, s, max(0.045, z), gill=pink
            )

    gill_rows.append(row)

previous = head[-1]
for ri, row in enumerate(gill_rows):
    for side in (1, -1):
        for j in range(10):
            face((
                previous[side][j], previous[side][j + 1],
                row[side][j + 1], row[side][j]
            ))
        if ri == 2:
            for j in range(4, 8):
                crease(row[side][j], row[side][j + 1])

    seam(previous[1][0], row[1][0])
    seam(previous[1][10], row[1][10])
    previous = row

# ---------------------------------------------------------------------------
# Body and integrated median fins.
# ---------------------------------------------------------------------------

stations = [
    47, 49, 52, 56, 61, 66, 70, 72, 74, 77,
    81, 84, 88, 94, 101, 108, 114, 119, 122, 124,
    129, 132, 136, 142, 148, 154, 158, 160, 165, 170
]

fin_specs = [
    {
        "side": -1, "start": 47, "end": 74,
        "tone": 0.12, "rays": 12.3, "phase": 0.37,
        "round": (1, 2),
        "rows": [
            (49, 51.30, 4.51, 9.54),
            (52, 55.11, 9.09, 6.24),
            (56, 59.63,11.14, 4.59),
            (61, 64.82,10.34, 4.76),
            (66, 69.88, 7.41, 5.71),
            (70, 73.81, 4.03, 7.50),
            (72, 75.84, 1.49, 8.98),
        ],
    },
    {
        "side": -1, "start": 81, "end": 124,
        "tone": 0.19, "rays": 17.8, "phase": 1.92,
        "round": (1, 3),
        "rows": [
            (84, 86.02,3.95, 8.17),
            (88, 91.43,7.22, 5.36),
            (94, 97.68,8.04, 3.91),
            (101,104.99,7.42, 3.00),
            (108,112.08,6.50, 2.72),
            (114,118.28,5.01, 3.56),
            (119,122.64,3.04, 4.39),
            (122,124.81,1.13, 5.83),
        ],
    },
    {
        "side": -1, "start": 129, "end": 160,
        "tone": 0.24, "rays": 14.1, "phase": 3.85,
        "round": (2,),
        "rows": [
            (132,133.91,3.12, 4.41),
            (136,139.11,5.61, 2.31),
            (142,145.81,6.72, 0.91),
            (148,152.16,5.91, 0.22),
            (154,157.90,3.90, 0.15),
            (158,161.77,1.18, 1.06),
        ],
    },
    {
        "side": 1, "start": 70, "end": 122,
        "tone": 0.67, "rays": 23.4, "phase": 2.74,
        "round": (2, 7),
        "rows": [
            (72, 73.68,2.18, 9.66),
            (74, 76.71,4.37, 7.39),
            (77, 80.34,5.79, 5.59),
            (81, 84.48,6.28, 4.55),
            (84, 87.64,6.41, 3.85),
            (88, 91.71,6.17, 3.24),
            (94, 97.96,5.89, 2.39),
            (101,105.19,5.18, 2.01),
            (108,112.24,4.62, 2.33),
            (114,118.26,3.41, 3.41),
            (119,122.73,1.42, 5.03),
        ],
    },
    {
        "side": 1, "start": 129, "end": 160,
        "tone": 0.62, "rays": 13.4, "phase": 5.67,
        "round": (2,),
        "rows": [
            (132,133.60,2.63, 4.03),
            (136,138.96,4.39, 2.48),
            (142,145.73,5.45, 0.77),
            (148,151.81,4.83, 0.14),
            (154,157.79,3.16, 0.18),
            (158,161.18,1.09, 0.88),
        ],
    },
]

root_info = {}
for spec in fin_specs:
    for i, data in enumerate(spec["rows"]):
        root_info[(data[0], 0 if spec["side"] < 0 else 10)] = (spec, i)

trunk = {}

for s in stations:
    d, b, w, h, line = section(s)
    row = {1: {}, -1: {}}

    for side in (1, -1):
        for j in range(11):
            split = (s, j) in root_info
            if j in (0, 10) and side < 0 and not split:
                row[side][j] = row[1][j]
                continue

            a = PI * j / 10.0
            x = (d + b) * 0.5 - (b - d) * 0.5 * math.cos(a)
            z = height_at(h, w, side * math.sin(a))

            if split:
                spec, i = root_info[(s, j)]
                half = 0.385 + 0.052 * math.sin(i * 1.71 + spec["phase"])
                z = h + side * half
                x += 0.11 if j == 0 else -0.11

            row[side][j] = body_vertex(x, s, z)

    trunk[s] = row

previous = gill_rows[-1]

for s in stations:
    row = trunk[s]

    for side in (1, -1):
        for j in range(10):
            face((
                previous[side][j], previous[side][j + 1],
                row[side][j + 1], row[side][j]
            ))

    for j in (0, 10):
        if previous[1][j] == previous[-1][j] and row[1][j] == row[-1][j]:
            seam(previous[1][j], row[1][j])

    previous = row

for s in (47, 124):
    for side in (1, -1):
        for j in range(10):
            seam(trunk[s][side][j], trunk[s][side][j + 1])


def fin_vertex(x, s, z, ray, span, tone):
    return vertex(
        x, s, z, skin_data(x, min(s, 176.0)),
        (ray, span, tone), (1.0, 0.0, 0.0)
    )


def split_outer_face(a, b, c, d, middle, shared_a=False, shared_b=False):
    # Boundary order is a, b, c, middle, d.
    # At the outer caudal corners the upper and lower surfaces share
    # one root vertex. Fan from the opposite, unshared root vertex so
    # each interior diagonal belongs to exactly two triangles.
    if shared_a:
        face((a, b, d))
        face((b, c, middle))
        face((b, middle, d))
    elif shared_b:
        face((a, b, c))
        face((a, c, middle))
        face((a, middle, d))
    else:
        face((a, b, middle))
        face((b, c, middle))
        face((middle, d, a))


def edge_points(tips, i, ray_step, direction, axis):
    """By hand: three points between fin tips i and i + 1, on a smooth curve, ragged."""
    p = [Vector(V[tips[max(0, min(len(tips) - 1, i + k))]]) for k in (-1, 0, 1, 2)]
    out = []
    for n, t in enumerate((0.25, 0.5, 0.75)):
        q = 0.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t
                   + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3)
        q[axis] += direction * (random.uniform(-0.42, -0.10) if n != 1 else random.uniform(-0.05, 0.22))
        q.z = max(0.035, q.z)
        if axis == 1:
            q.y = min(199.99, q.y)
        a, b = tips[i], tips[i + 1]
        out.append(fin_vertex(q.x, q.y, q.z, lerp(B[a][0], B[b][0], t), random.uniform(0.94, 1.0), B[a][2]))
    return out


def fan_outer(a, b, c, d, mids):
    chain = [c] + mids[::-1] + [d]
    face((a, b, c))
    for p, q in zip(chain, chain[1:]):
        face((a, p, q))


def build_median(spec):
    direction = spec["side"]
    index = 0 if direction < 0 else 10
    rows = spec["rows"]
    tone = spec["tone"]
    phase = spec["phase"]

    start = trunk[spec["start"]][1][index]
    end = trunk[spec["end"]][1][index]
    grid = {1: [[start, start, start]], -1: [[start, start, start]]}

    distances = [0.0]
    for a, b in zip(rows, rows[1:]):
        distances.append(
            distances[-1] + math.hypot(b[1] - a[1], b[2] - a[2]) ** 0.86
        )

    for i, (s0, s1, extension, tip_height) in enumerate(rows):
        d0, b0, w0, h0, line = section(s0)
        d1, b1, w1, h1, line = section(s1)

        x0 = d0 + 0.11 if direction < 0 else b0 - 0.11
        x1 = (d1 if direction < 0 else b1) + direction * extension
        f = i / max(1, len(rows) - 1)
        ray = spec["rays"] * distances[i] / max(0.01, distances[-1])
        ray += random.uniform(-0.13, 0.13)

        tip_z = max(0.035, tip_height + 0.066 * math.sin(phase + 1.87 * i))
        tip = fin_vertex(x1, s1, tip_z, ray, 1.0, tone)

        t = 0.51 + 0.036 * math.sin(phase + i * 1.21)
        x = lerp(x0, x1, t) + direction * 0.14
        s = lerp(s0, s1, t) - 0.17
        z = lerp(h0, tip_z, t)
        z += 0.53 + 0.36 * math.sin(phase + f * 5.81)
        z += 0.11 * math.sin(i * 1.63 + phase)
        half = 0.143 + 0.021 * math.cos(phase + 2.4 * i)

        for side in (1, -1):
            root = trunk[s0][side][index]
            B[root] = (ray, 0.0, tone)
            middle = fin_vertex(
                x, s, max(half + 0.02, z) + side * half,
                ray + 0.083 * math.sin(phase + f * 3.5), t, tone
            )
            grid[side].append([root, middle, tip])

    for side in (1, -1):
        grid[side].append([end, end, end])

    extra = {}
    tips = [row[2] for row in grid[1]]
    for i in range(1, len(tips) - 2):
        extra[i] = edge_points(tips, i, 0, direction, 0)

    for side in (1, -1):
        for i, (r0, r1) in enumerate(zip(grid[side], grid[side][1:])):
            face((r0[0], r1[0], r1[1], r0[1]))

            if i in extra:
                fan_outer(r0[1], r1[1], r1[2], r0[2], extra[i])
                chain = [r0[2]] + extra[i] + [r1[2]]
                for p, q in zip(chain, chain[1:]):
                    seam(p, q)
                    crease(p, q)
            else:
                face((r0[1], r1[1], r1[2], r0[2]))
                seam(r0[2], r1[2])
                crease(r0[2], r1[2])

            crease(r0[0], r1[0])


for spec in fin_specs:
    build_median(spec)

# ---------------------------------------------------------------------------
# Continuous caudal peduncle and tapered, slightly forked caudal fan.
# ---------------------------------------------------------------------------

tail_u = [
    -1.00, -0.923, -0.785, -0.548, -0.278,
    -0.037, 0.219, 0.481, 0.746, 0.916, 1.0
]
tail_s = [
    196.21, 199.47, 200.0, 197.71, 194.49,
    192.72, 193.97, 196.35, 199.13, 198.47, 195.61
]
tail_z = [
    0.47, 0.32, 0.43, 0.65, 0.66,
    0.40, 0.19, 0.13, 0.22, 0.48, 0.61
]

tail_rows = [trunk[170]]

for t in (0.214, 0.439, 0.716, 1.0):
    row = {1: {}, -1: {}}

    for side in (1, -1):
        for j in range(11):
            if side < 0 and (j in (0, 10) or t == 1.0):
                row[side][j] = row[1][j]
                continue

            a = PI * j / 10.0
            u0 = -math.cos(a)
            u1 = tail_u[j]
            x0 = 2.26 + 6.23 * u0
            x1 = 3.06 + (15.46 if u1 < 0.0 else 14.79) * u1
            s = lerp(170.0, tail_s[j], t)

            x = lerp(x0, x1, t)
            x += math.sin(PI * t) * (0.31 * u1 + 0.18)
            x += 0.36 * math.sin(PI * t) * math.sin(PI * (u1 + 0.14))

            z = lerp(3.66, tail_z[j], t)
            z += math.sin(PI * t) * (
                0.21 + 0.35 * math.sin(u1 * 4.6 + 0.74)
            )

            half = 3.14 * (1.0 - t) ** 3.27 + 0.36 * (1.0 - t)
            half *= max(0.0, math.sin(a)) ** 0.76
            z += side * half

            ray = (u1 + 1.0) * 9.23 + 0.16 * math.sin(j * 1.77)
            ray += 0.09 * math.sin(PI * t)
            mask = clamp((t - 0.055) / 0.41)

            row[side][j] = vertex(
                x, s, max(0.035, z),
                skin_data(x, min(s, 176.0)),
                (ray, t, 0.25), (mask, 0.0, 0.0)
            )

    tail_rows.append(row)

for i in range(11):
    for side in (1, -1):
        idx = trunk[170][side][i]
        B[idx] = ((tail_u[i] + 1.0) * 9.23, 0.0, 0.25)

tail_extra = {}

for j, dx, ds in [
    (0, -0.17, 0.46),
    (2, 0.01, 0.39),
    (7, 0.03, 0.27),
    (9, 0.16, 0.36),
]:
    a = tail_rows[-1][1][j]
    b = tail_rows[-1][1][j + 1]
    p = Vector(V[a]).lerp(Vector(V[b]), 0.5)
    p.x += dx
    p.y = min(199.99, p.y + ds)
    p.z += 0.038 * math.sin(j + 0.42)

    tail_extra[j] = fin_vertex(
        p.x, p.y, p.z, lerp(B[a][0], B[b][0], 0.5), 1.0, 0.25
    )

tail_mids = {j: edge_points([tail_rows[-1][1][k] for k in range(11)], j, 0, 1, 1) for j in range(1, 9)}
for j in tail_mids:
    tail_extra.pop(j, None)

for ri, (a, b) in enumerate(zip(tail_rows, tail_rows[1:])):
    for side in (1, -1):
        for j in range(10):
            if ri == 3 and j in tail_mids:
                fan_outer(a[side][j], a[side][j + 1], b[side][j + 1], b[side][j], tail_mids[j])
            elif ri == 3 and j in tail_extra:
                shared_a = a[1][j] == a[-1][j]
                shared_b = a[1][j + 1] == a[-1][j + 1]

                split_outer_face(
                    a[side][j], a[side][j + 1],
                    b[side][j + 1], b[side][j],
                    tail_extra[j],
                    shared_a=shared_a,
                    shared_b=shared_b
                )
            else:
                face((
                    a[side][j], a[side][j + 1],
                    b[side][j + 1], b[side][j]
                ))

    seam(a[1][0], b[1][0])
    seam(a[1][10], b[1][10])

for j in range(10):
    a = tail_rows[-1][1][j]
    b = tail_rows[-1][1][j + 1]
    if j in tail_mids:
        chain = [a] + tail_mids[j] + [b]
        for p, q in zip(chain, chain[1:]):
            seam(p, q)
            crease(p, q)
    elif j in tail_extra:
        m = tail_extra[j]
        seam(a, m)
        seam(m, b)
        crease(a, m)
        crease(m, b)
    else:
        seam(a, b)
        crease(a, b)

# ---------------------------------------------------------------------------
# Folded pectorals and pelvic fins.
# ---------------------------------------------------------------------------

def pectoral(side):
    path = [
        (3.88, 42.20, 3.73, -0.56),
        (2.85, 45.38, 4.33,  0.08),
        (0.87, 51.31, 4.48,  0.22),
        (-1.56,58.67, 3.77,  0.17),
        (-3.65,65.83, 2.32,  0.12),
        (-4.66,70.11, 0.43,  0.13),
    ]

    rings = []

    for i, (cx, cs, width, lift) in enumerate(path):
        f = i / (len(path) - 1)
        if side < 0:
            cx += 3.85 * f
            cs -= 2.73 * f + 0.45

        ring = []
        for j in range(8):
            a = TAU * j / 8.0
            q = math.cos(a)
            x = cx + q * width
            s = cs + q * (0.71 + f * 0.59)
            surf = polygon_surface(x, s, side)
            half = (0.29 * (1.0 - f) + 0.061) * math.sin(a)
            arch = (1.0 - q * q) * (0.125 + 0.078 * math.sin(PI * f))

            if side > 0:
                z = surf + lift + arch + half
                z += 0.062 * q * math.sin(f * PI)
            else:
                z = max(0.20, surf - 0.12 * lift) + half * 0.42

            ray = (q + 1.0) * 5.61 + 0.12 * math.sin(f * 3.7 + q)
            ring.append(fin_vertex(x, s, max(0.02, z), ray, f, 0.35))

        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        bridge(a, b)
        seam(a[0], b[0])
        seam(a[4], b[4])

    cap(rings[0])
    cap(rings[-1])


def pelvic(side):
    path = [
        (12.68,31.50,1.94, 0.00),
        (15.22,34.71,2.19, 0.27),
        (18.27,39.65,2.25, 0.59),
        (20.48,44.75,1.48, 0.84),
        (21.43,48.16,0.31, 1.00),
    ]

    rings = []
    z0 = polygon_surface(12.68, 31.50, side)

    for i, (cx, cs, width, f) in enumerate(path):
        if side < 0:
            cx += 1.22 * f
            cs -= 3.77 * f + 0.42

        ring = []
        for j in range(6):
            a = TAU * j / 6.0
            q = math.cos(a)
            x = cx + width * q
            s = cs - 0.76 * q
            half = (0.24 * (1.0 - f) + 0.062) * math.sin(a)

            if side > 0:
                z = lerp(z0 - 0.65, 2.92, f)
                z += 0.67 * math.sin(PI * f) - 0.25 * q
            else:
                z = lerp(z0 + 0.24, 0.15, f)
                z += 0.13 * math.sin(PI * f)

            ring.append(fin_vertex(
                x, s, max(0.025, z + half),
                (q + 1.0) * 3.04 + 0.08 * math.sin(PI * f),
                f, 0.86
            ))

        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        bridge(a, b)
        seam(a[0], b[0])
        seam(a[3], b[3])

    cap(rings[0])
    cap(rings[-1])


pectoral(1)
pectoral(-1)
pelvic(1)
pelvic(-1)

# Tiny chin barbel.
barbel_path = [
    (7.13, 4.05, 9.61, 0.46),
    (8.05, 4.13, 9.51, 0.39),
    (9.20, 4.44, 9.24, 0.29),
    (10.22,5.08, 8.89, 0.18),
    (10.88,5.87, 8.55, 0.052),
]

barbel_rings = []

for i, (x, s, z, radius) in enumerate(barbel_path):
    p0 = Vector(barbel_path[max(0, i - 1)][:3])
    p1 = Vector(barbel_path[min(len(barbel_path) - 1, i + 1)][:3])
    tangent = (p1 - p0).normalized()
    e1 = tangent.cross(Vector((0.0, 0.0, 1.0))).normalized()
    e2 = tangent.cross(e1).normalized()
    center = Vector((x, s, z))
    ring = []

    for j in range(5):
        a = TAU * j / 5.0
        p = center + radius * (e1 * math.cos(a) + e2 * math.sin(a))
        ring.append(vertex(
            p.x, p.y, p.z, (0.96, 11.0, 0.0),
            (0.0, 0.0, 0.0), (0.0, 0.0, 0.38)
        ))

    barbel_rings.append(ring)

for a, b in zip(barbel_rings, barbel_rings[1:]):
    bridge(a, b)
    seam(a[0], b[0])

cap(barbel_rings[0])
cap(barbel_rings[-1])

# ---------------------------------------------------------------------------
# Compact the mesh and orient every closed connected component.
# ---------------------------------------------------------------------------

used = sorted({i for poly in F for i in poly})
remap = {old: new for new, old in enumerate(used)}

V = [V[i] for i in used]
A = [A[i] for i in used]
B = [B[i] for i in used]
R = [R[i] for i in used]
F = [tuple(remap[i] for i in poly) for poly in F]

sharp = {
    edgekey(remap[a], remap[b])
    for a, b in sharp if a in remap and b in remap
}
seams = {
    edgekey(remap[a], remap[b])
    for a, b in seams if a in remap and b in remap
}


def orient_shells():
    edges = {}

    for fi, poly in enumerate(F):
        for a, b in zip(poly, poly[1:] + poly[:1]):
            key = edgekey(a, b)
            edges.setdefault(key, []).append((fi, 1 if a < b else -1))

    neighbors = [[] for _ in F]

    for key, uses in edges.items():
        if len(uses) != 2:
            raise RuntimeError(
                "Non-manifold edge " + str(key) +
                " with " + str(len(uses)) + " incident faces"
            )

        (a, sa), (b, sb) = uses
        relation = -sa * sb
        neighbors[a].append((b, relation))
        neighbors[b].append((a, relation))

    winding = [0] * len(F)

    for initial in range(len(F)):
        if winding[initial]:
            continue

        winding[initial] = 1
        stack = [initial]
        component = []

        while stack:
            current = stack.pop()
            component.append(current)

            for other, relation in neighbors[current]:
                required = winding[current] * relation
                if winding[other] == 0:
                    winding[other] = required
                    stack.append(other)
                elif winding[other] != required:
                    raise RuntimeError("Inconsistent shell orientation")

        reference = Vector(V[F[initial][0]])
        volume = 0.0

        for fi in component:
            poly = F[fi]
            a = Vector(V[poly[0]]) - reference
            for k in range(1, len(poly) - 1):
                b = Vector(V[poly[k]]) - reference
                c = Vector(V[poly[k + 1]]) - reference
                volume += winding[fi] * a.dot(b.cross(c))

        flip = -1 if volume < 0.0 else 1

        for fi in component:
            if winding[fi] * flip < 0:
                F[fi] = tuple(reversed(F[fi]))


orient_shells()

triangle_count = sum(len(poly) - 2 for poly in F)
if triangle_count > 4000:
    raise RuntimeError("Triangle budget exceeded: " + str(triangle_count))

lowest = min(p[2] for p in V)
front = min(p[1] for p in V)
rear = max(p[1] for p in V)
midpoint = (front + rear) * 0.5
length_scale = 200.0 / (rear - front)

world_vertices = [
    (
        x * 0.001,
        (s - midpoint) * length_scale * 0.001,
        (z - lowest) * 0.001
    )
    for x, s, z in V
]

mesh = bpy.data.meshes.new("TableFish")
mesh.from_pydata(world_vertices, [], F)
mesh.update()

for polygon, smooth in zip(mesh.polygons, S):
    polygon.use_smooth = smooth

for edge in mesh.edges:
    key = edgekey(edge.vertices[0], edge.vertices[1])
    edge.use_seam = key in seams
    edge.use_edge_sharp = key in sharp

for name, values in (
    ("FishSkin", A),
    ("FishLocal", B),
    ("FishRegion", R),
):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT'
    )
    attribute.data.foreach_set("vector", [v for row in values for v in row])

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 4000:
    raise RuntimeError("Final triangle budget exceeded")

fish = bpy.data.objects.new("TableFish", mesh)
bpy.context.scene.collection.objects.link(fish)

# ---------------------------------------------------------------------------
# Single Principled material with continuous anatomical coordinates.
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("TableFish_WetJuvenilePollock")
material.use_nodes = True
material.diffuse_color = (0.205, 0.228, 0.137, 1.0)
mesh.materials.append(material)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()


def node(kind, label=""):
    n = nodes.new(kind)
    if label:
        n.label = label
    return n


def put(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def mathop(operation, a, b=None):
    n = node("ShaderNodeMath")
    n.operation = operation
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    return n.outputs[0]


def add(a, b):
    return mathop('ADD', a, b)


def sub(a, b):
    return mathop('SUBTRACT', a, b)


def mul(a, b):
    return mathop('MULTIPLY', a, b)


def minimum(a, b):
    return mathop('MINIMUM', a, b)


def maximum(a, b):
    return mathop('MAXIMUM', a, b)


def absolute(a):
    return mathop('ABSOLUTE', a)


def power(a, b):
    return mathop('POWER', a, b)


def sine(a):
    return mathop('SINE', a)


def sqr(a):
    return mul(a, a)


def sqrt_node(a):
    return mathop('SQRT', a)


def sat(a):
    return minimum(1.0, maximum(0.0, a))


def blend(a, b, factor):
    return add(a, mul(sub(b, a), factor))


def smooth(a, low, high, label=""):
    n = node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    put(n.inputs["Value"], a)
    put(n.inputs["From Min"], low)
    put(n.inputs["From Max"], high)
    put(n.inputs["To Min"], 0.0)
    put(n.inputs["To Max"], 1.0)
    return n.outputs["Result"]


def vm(operation, a, b=None, scale=None, label=""):
    n = node("ShaderNodeVectorMath", label)
    n.operation = operation
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    if scale is not None:
        put(n.inputs["Scale"], scale)
    return n.outputs[0]


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")
    put(n.inputs[0], x)
    put(n.inputs[1], y)
    put(n.inputs[2], z)
    return n.outputs[0]


def xyz(vector, label=""):
    n = node("ShaderNodeSeparateXYZ", label)
    put(n.inputs[0], vector)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def rgb(r, g, b):
    return (r, g, b, 1.0)


def gray(value):
    return combine(value, value, value)


def mix(a, b, factor, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    n.use_clamp = False
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def multiply_color(a, b, factor=1.0, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MULTIPLY'
    n.use_clamp = False
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def ramp(value, entries, label=""):
    n = node("ShaderNodeValToRGB", label)
    n.color_ramp.interpolation = 'EASE'
    cr = n.color_ramp
    cr.elements[0].position = entries[0][0]
    cr.elements[0].color = entries[0][1]
    cr.elements[1].position = entries[-1][0]
    cr.elements[1].color = entries[-1][1]

    for position, color in entries[1:-1]:
        e = cr.elements.new(position)
        e.color = color

    put(n.inputs[0], value)
    return n.outputs["Color"]


def noise(vector, scale, detail=3.0, roughness=0.55,
          distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], vector)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Detail"], detail)
    put(n.inputs["Roughness"], roughness)
    put(n.inputs["Distortion"], distortion)
    return n.outputs["Fac"], n.outputs["Color"]


def attr(name):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector"]


tc = node("ShaderNodeTexCoord", "Continuous object coordinates")
mm = vm('SCALE', tc.outputs["Object"], scale=1000.0,
        label="Physical millimetres")
px, py, pz = xyz(mm, "Local position")
axial = add(py, 100.0)

depth, lateral, gill = xyz(attr("FishSkin"), "Flank and gill coordinates")
local_x, local_y, tone = xyz(attr("FishLocal"), "Fin flow and iris coordinates")
fin_raw, eye_raw, oral = xyz(attr("FishRegion"), "Anatomical surface selection")

fin_mask = smooth(fin_raw, 0.012, 0.43)
eye_mask = smooth(eye_raw, 0.05, 0.91)

macro_vector = vm('MULTIPLY', mm, (1.0, 0.66, 1.0))
broad, broad_rgb = noise(
    macro_vector, 0.087, 3.7, 0.58, 0.21, "Natural pigment variation"
)
medium, medium_rgb = noise(
    mm, 0.53, 3.2, 0.58, 0.17, "Irregular surface colour"
)
micro, micro_rgb = noise(
    mm, 3.46, 2.8, 0.54, 0.08, "Microscopic wet skin"
)

# Natural countershading.
pigment_depth = add(
    depth,
    add(mul(sub(broad, 0.5), 0.17), mul(sub(medium, 0.5), 0.13))
)

skin = ramp(pigment_depth, [
    (0.000, rgb(0.026, 0.024, 0.016)),
    (0.115, rgb(0.045, 0.041, 0.026)),
    (0.215, rgb(0.077, 0.069, 0.043)),
    (0.315, rgb(0.124, 0.110, 0.070)),
    (0.398, rgb(0.186, 0.165, 0.110)),
    (0.480, rgb(0.268, 0.240, 0.174)),
    (0.545, rgb(0.348, 0.326, 0.262)),
    (0.627, rgb(0.446, 0.440, 0.396)),
    (0.740, rgb(0.570, 0.605, 0.549)),
    (0.865, rgb(0.691, 0.718, 0.665)),
    (1.000, rgb(0.781, 0.789, 0.731)),
], "Greenish brown back through brass to silver")

skin = multiply_color(
    skin, gray(add(0.806, mul(broad, 0.380))),
    1.0, "Uneven pigment density"
)

# By hand: brown-olive mottling that breaks up into the flank.
mottle, mottle_rgb = noise(vm('MULTIPLY', mm, (1.0, 0.62, 1.0)), 0.235, 3.4, 0.62, 0.55, "Back mottling")
mottle_area = sub(1.0, smooth(add(depth, mul(sub(broad, 0.5), 0.30)), 0.30, 0.60))
skin = mix(skin, rgb(0.036, 0.030, 0.018), mul(mul(smooth(mottle, 0.52, 0.64), mottle_area), 0.62), "Dark mottles")
skin = mix(skin, rgb(0.235, 0.205, 0.135), mul(mul(sub(1.0, smooth(mottle, 0.36, 0.47)), mottle_area), 0.42), "Pale mottles")

flank = mul(
    smooth(depth, 0.17, 0.39),
    sub(1.0, smooth(depth, 0.66, 0.88))
)
brass = mul(flank, mul(smooth(broad, 0.32, 0.70), 0.132))
skin = mix(
    skin, rgb(0.365, 0.282, 0.115),
    brass, "Brassy flank reflection"
)

# Pearl cheek, preopercular fold and local pink gill margin.
head_mask = sub(1.0, smooth(axial, 34.0, 47.5))
cheek = mul(
    head_mask,
    mul(smooth(depth, 0.24, 0.49), sub(1.0, smooth(depth, 0.73, 0.96)))
)
skin = mix(
    skin, rgb(0.373, 0.423, 0.358),
    mul(cheek, 0.29), "Pearl cheek"
)

crease_curve = sub(34.20, mul(0.066, sqr(add(px, 0.74))))
crease_dist = absolute(sub(axial, crease_curve))
cheek_crease = mul(
    sub(1.0, smooth(crease_dist, 0.095, 0.55)),
    mul(smooth(px, -10.64, -6.95), sub(1.0, smooth(px, 8.05, 11.7)))
)
skin = mix(skin, rgb(0.095, 0.105, 0.059), mul(cheek_crease, 0.09))

gill_mask = mul(sat(gill), add(0.73, mul(medium, 0.27)))
gill_shadow = smooth(gill_mask, 0.40, 0.85)

skin = mix(
    skin, rgb(0.348, 0.153, 0.129),
    mul(gill_mask, 0.40), "Soft pink opercular tissue"
)
skin = mix(
    skin, rgb(0.121, 0.055, 0.043),
    mul(gill_shadow, 0.10), "Local gill recess"
)

# Fine scales with irregular reflective margins and rubbed patches.
scale_vector = vm(
    'MULTIPLY', mm, (1.51, 1.16, 1.32), label="Fine scale proportions"
)
scale_warp = vm('SUBTRACT', medium_rgb, (0.5, 0.5, 0.5))
scale_warp = vm('SCALE', scale_warp, scale=0.36)
scale_vector = vm('ADD', scale_vector, scale_warp)

# By hand: overlapping scales in staggered rows, free edges toward the tail, about 1.3 mm.
warp_x, warp_y, warp_z = xyz(scale_warp)
row_v = add(mul(mathop('ARCCOSINE', sub(1.0, mul(sat(depth), 2.0))), 12.7), mul(warp_x, 0.55))
row_id = mathop('FLOOR', row_v)
across = sub(mul(mathop('FRACT', row_v), 2.0), 1.0)
along = add(mul(axial, 0.77), mul(warp_y, 0.75))
along = add(along, mul(mathop('MODULO', row_id, 2.0), 0.5))
scale_step = mathop('FRACT', sub(along, mul(sub(1.0, sqr(across)), 0.46)))
edge = mul(smooth(scale_step, 0.62, 0.90), sub(1.0, smooth(scale_step, 0.95, 1.0)))
scale_gap = sub(1.0, smooth(scale_step, 0.0, 0.26))
scale_area = mul(
    smooth(axial, 36.0, 47.0),
    sub(1.0, smooth(axial, 128.0, 172.0))
)
scale_area = mul(
    scale_area,
    mul(smooth(depth, 0.055, 0.245),
        sub(1.0, smooth(depth, 0.77, 0.978)))
)

rub_vector = vm('MULTIPLY', mm, (1.0, 0.60, 1.07))
rub_noise, rub_rgb = noise(
    rub_vector, 0.325, 3.7, 0.61, 0.34, "Irregular rubbed areas"
)
rubbed = mul(
    scale_area,
    mul(smooth(rub_noise, 0.575, 0.690), smooth(broad, 0.445, 0.630))
)

facet_gate = smooth(medium, 0.355, 0.691)
scale_margin = mul(
    mul(scale_area, edge),
    mul(sub(1.0, mul(rubbed, 0.97)), add(0.16, mul(facet_gate, 0.84)))
)

skin = mix(
    skin, rgb(0.625, 0.659, 0.552),
    mul(scale_margin, 0.26), "Broken silver scale edges"
)
skin = multiply_color(
    skin, gray(sub(1.0, mul(mul(scale_gap, scale_area), mul(sub(1.0, rubbed), 0.24)))), 1.0, "Shade under each scale"
)
skin = mix(
    skin, rgb(0.410, 0.414, 0.316),
    mul(rubbed, 0.42), "A few dislodged scales"
)

# Pale lateral line.
line_waver = add(
    mul(sub(broad, 0.5), 0.37),
    mul(sub(medium, 0.5), 0.115)
)
line_distance = absolute(add(lateral, line_waver))
line_width = add(0.16, mul(medium, 0.15))
line_center = sub(1.0, smooth(
    line_distance, mul(line_width, 0.47), line_width
))
line_soft = sub(1.0, smooth(line_distance, 0.18, 0.50))
line_ends = mul(
    smooth(axial, 40.1, 46.8),
    sub(1.0, smooth(axial, 168.0, 177.2))
)
line_mask = mul(
    line_ends,
    mul(add(mul(line_center, 0.46), mul(line_soft, 0.12)), add(0.18, mul(smooth(micro, 0.40, 0.56), 0.82)))
)
line_mask = mul(line_mask, add(0.84, mul(medium, 0.22)))

skin = mix(
    skin, rgb(0.665, 0.684, 0.559),
    line_mask, "Pale pollock lateral line"
)

# Nostril and lip tissues.
nostril_x = mul(add(px, 3.42), 1.0 / 0.42)
nostril_y = mul(sub(axial, 9.60), 1.0 / 0.66)
nostril_d = sqrt_node(add(sqr(nostril_x), sqr(nostril_y)))
nostril = sub(1.0, smooth(nostril_d, 0.45, 1.18))
skin = mix(skin, rgb(0.012, 0.014, 0.008), mul(nostril, 0.83))

lip_mask = smooth(oral, 0.05, 0.82)
inside = smooth(oral, 0.98, 1.79)
lip_color = mix(
    rgb(0.355, 0.310, 0.218),
    rgb(0.644, 0.626, 0.485),
    smooth(depth, 0.46, 0.88)
)
skin = mix(skin, lip_color, mul(lip_mask, 0.78))
skin = mix(skin, rgb(0.032, 0.013, 0.011), inside)

vent_x = mul(sub(px, 19.90), 1.0 / 0.47)
vent_y = mul(sub(axial, 67.67), 1.0 / 0.91)
vent_z = mul(sub(pz, 11.6), 1.0 / 0.80)
vent_d = sqrt_node(add(add(sqr(vent_x), sqr(vent_y)), sqr(vent_z)))
vent_mask = sub(1.0, smooth(vent_d, 0.39, 1.19))
skin = mix(skin, rgb(0.195, 0.139, 0.092), mul(vent_mask, 0.49))

# Irregular fin fibres.
ray = local_x
span = local_y

fin_flow = combine(
    mul(ray, 0.72), mul(span, 1.60), mul(px, 0.033)
)
fin_variation, fin_rgb = noise(
    fin_flow, 1.0, 3.4, 0.57, 0.24, "Uneven fin pigmentation"
)

ray_flow = combine(
    mul(ray, 1.35), mul(span, 0.64), mul(axial, 0.006)
)
ray_noise, ray_rgb = noise(
    ray_flow, 1.0, 2.8, 0.53, 0.23, "Lengthwise fin fibres"
)

ray_phase = add(
    ray,
    add(
        mul(sub(fin_variation, 0.5), 0.29),
        mul(sub(medium, 0.5), 0.066)
    )
)
ray_wave = add(0.5, mul(0.5, sine(mul(ray_phase, TAU))))
ray_core = power(maximum(0.0, ray_wave), 5.25)

ray_strength = mul(
    ray_core,
    mul(
        add(0.075, mul(smooth(ray_noise, 0.28, 0.70), 0.66)),
        sub(1.0, mul(smooth(span, 0.77, 1.0), 0.53))
    )
)
ray_strength = add(
    mul(ray_strength, 0.66),
    mul(smooth(ray_noise, 0.51, 0.76), 0.21)
)

fin_base = mix(
    rgb(0.060, 0.056, 0.038),
    rgb(0.215, 0.205, 0.160),
    tone, "Dusky olive membranes"
)
fin_base = mix(
    fin_base, rgb(0.099, 0.111, 0.077),
    mul(smooth(span, 0.43, 1.0), 0.32)
)
fin_base = multiply_color(
    fin_base, gray(add(0.670, mul(fin_variation, 0.630))), 1.0
)
fin_base = mix(
    fin_base, rgb(0.082, 0.092, 0.050),
    mul(sub(1.0, smooth(span, 0.03, 0.28)), 0.06)
)

ray_color = mix(
    rgb(0.255, 0.238, 0.170),
    rgb(0.410, 0.432, 0.306), tone
)
fin_color = mix(
    fin_base, ray_color, sat(mul(ray_strength, 1.25)), "Subtle soft rays"
)
fin_edge = smooth(add(span, mul(sub(fin_variation, 0.5), 0.35)), 0.38, 1.0)
fin_color = mix(
    fin_color, rgb(0.330, 0.320, 0.262),
    mul(fin_edge, 0.55)
)

# Clear cornea, dark pupil and uneven silver iris.
eye_u = local_x
eye_v = local_y
eye_radius = sqrt_node(add(sqr(eye_u), sqr(eye_v)))

iris_noise, iris_rgb = noise(
    mm, 1.83, 3.0, 0.54, 0.12, "Fine iris texture"
)
iris_distortion = mul(sub(iris_noise, 0.5), 0.084)
iris_radius = add(eye_radius, iris_distortion)

pupil_u = mul(add(eye_u, 0.034), 1.035)
pupil_v = mul(sub(eye_v, 0.021), 0.978)
pupil_radius = add(
    sqrt_node(add(sqr(pupil_u), sqr(pupil_v))),
    mul(iris_distortion, 0.29)
)

iris = ramp(iris_radius, [
    (0.00, rgb(0.005, 0.007, 0.004)),
    (0.54, rgb(0.009, 0.012, 0.008)),
    (0.61, rgb(0.026, 0.034, 0.019)),
    (0.695, rgb(0.070, 0.062, 0.036)),
    (0.735, rgb(0.270, 0.232, 0.135)),
    (0.770, rgb(0.430, 0.392, 0.270)),
    (0.805, rgb(0.200, 0.172, 0.100)),
    (0.850, rgb(0.050, 0.046, 0.026)),
    (0.900, rgb(0.018, 0.018, 0.011)),
    (0.948,rgb(0.041, 0.051, 0.024)),
    (1.000,rgb(0.132, 0.144, 0.076)),
], "Uneven silver iris and dark limbus")

angle = mathop('ARCTAN2', eye_v, eye_u)
iris_fibre = sine(add(mul(angle, 39.0), mul(iris_noise, 6.72)))
iris_ring = mul(
    smooth(iris_radius, 0.64, 0.717),
    sub(1.0, smooth(iris_radius, 0.79, 0.86))
)
iris_value = add(
    1.0,
    mul(iris_ring, add(
        mul(iris_fibre, 0.093),
        mul(sub(iris_noise, 0.5), 2.6)
    ))
)
iris = multiply_color(iris, gray(iris_value))

pupil = sub(1.0, smooth(pupil_radius, 0.625, 0.690))
eye_color = mix(
    iris, mix(rgb(0.010, 0.013, 0.013), rgb(0.030, 0.036, 0.037), smooth(eye_v, -0.5, 0.5)),
    pupil, "Deep clear pupil"
)
rim = smooth(eye_radius, 0.919, 1.046)
eye_color = mix(
    eye_color, rgb(0.107, 0.123, 0.066), mul(rim, 0.72)
)

# Wet surface response.
slime_vector = vm('MULTIPLY', mm, (1.15, 0.54, 1.02))
slime, slime_rgb = noise(
    slime_vector, 0.73, 4.1, 0.61, 0.37, "Broken clear slime film"
)
wet_patch = smooth(slime, 0.284, 0.675)
wet_detail = smooth(micro, 0.28, 0.72)

skin_rough = add(
    0.073,
    add(
        mul(wet_patch, 0.143),
        mul(sub(wet_detail, 0.5), 0.050)
    )
)
skin_rough = add(skin_rough, mul(rubbed, 0.046))
skin_rough = sub(skin_rough, mul(scale_margin, 0.026))
skin_rough = blend(skin_rough, 0.119, gill_mask)
skin_rough = blend(skin_rough, 0.174, inside)
skin_rough = maximum(0.055, skin_rough)

silver = mul(
    smooth(depth, 0.27, 0.51),
    sub(1.0, smooth(depth, 0.75, 0.99))
)
skin_metal = add(
    0.027,
    add(mul(silver, 0.42), mul(line_mask, 0.063))
)
skin_metal = add(skin_metal, mul(scale_margin, 0.047))
skin_metal = mul(skin_metal, sub(1.0, mul(rubbed, 0.67)))
skin_metal = mul(skin_metal, sub(1.0, mul(gill_mask, 0.87)))
skin_metal = mul(skin_metal, sub(1.0, mul(lip_mask, 0.81)))

fin_rough = add(
    0.105,
    add(mul(wet_patch, 0.126), mul(fin_variation, 0.038))
)
fin_rough = sub(fin_rough, mul(ray_strength, 0.023))
fin_metal = add(0.018, mul(ray_strength, 0.047))

eye_rough = add(0.040, mul(iris_noise, 0.021))
eye_rough = blend(eye_rough, 0.149, rim)
eye_metal = add(0.009, mul(iris_ring, 0.34))

base_color = mix(skin, fin_color, fin_mask, "Skin and fins")
base_color = mix(base_color, eye_color, eye_mask, "Eye colour")

roughness = blend(skin_rough, fin_rough, fin_mask)
roughness = blend(roughness, eye_rough, eye_mask)

metallic = blend(skin_metal, fin_metal, fin_mask)
metallic = blend(metallic, eye_metal, eye_mask)

skin_height = add(
    mul(sub(micro, 0.5), 0.183),
    add(mul(sub(slime, 0.5), 0.360), mul(scale_margin, 0.10))
)
skin_height = add(skin_height, mul(mul(scale_step, scale_area), mul(sub(1.0, mul(rubbed, 0.7)), 0.95)))
skin_height = add(skin_height, mul(line_mask, 0.082))
skin_height = sub(skin_height, mul(cheek_crease, 0.17))
skin_height = sub(skin_height, mul(nostril, 0.52))
skin_height = sub(skin_height, mul(rubbed, 0.088))
skin_height = sub(skin_height, mul(gill_mask, 0.12))

fin_height = add(
    mul(ray_strength, 1.15),
    add(
        mul(sub(micro, 0.5), 0.095),
        mul(sub(fin_variation, 0.5), 0.131)
    )
)
surface_height = blend(skin_height, fin_height, fin_mask)
surface_height = blend(
    surface_height, mul(sub(micro, 0.5), 0.005), eye_mask
)

bump = node("ShaderNodeBump", "Microscopic scales and wet surface relief")
put(bump.inputs["Strength"], 0.75)
put(bump.inputs["Distance"], 0.000048)
put(bump.inputs["Height"], surface_height)

bsdf = node("ShaderNodeBsdfPrincipled", "Fresh juvenile pollock")
put(bsdf.inputs["Base Color"], base_color)
put(bsdf.inputs["Metallic"], metallic)
put(bsdf.inputs["Roughness"], roughness)
put(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "TableFish surface")
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

# Arrange the procedural material graph by dependency.
depth_cache = {}


def dependency_depth(n):
    key = n.as_pointer()
    if key in depth_cache:
        return depth_cache[key]

    upstream = []
    for socket in n.inputs:
        if socket.is_linked:
            upstream.extend(
                dependency_depth(link.from_node) for link in socket.links
            )

    value = max(upstream, default=-1) + 1
    depth_cache[key] = value
    return value


columns = {}
for n in nodes:
    columns.setdefault(dependency_depth(n), []).append(n)

last = dependency_depth(output)

for column, column_nodes in columns.items():
    y = 0.0
    for n in column_nodes:
        n.location = ((column - last) * 245.0, y)
        if n.bl_idname == "ShaderNodeValToRGB":
            n.width = 226
            y -= 319.0
        elif n.bl_idname == "ShaderNodeTexNoise":
            n.width = 184
            y -= 351.0
        elif n.bl_idname == "ShaderNodeTexVoronoi":
            y -= 349.0
        elif n.bl_idname == "ShaderNodeMapRange":
            y -= 277.0
        elif n.bl_idname == "ShaderNodeVectorMath":
            y -= 232.0
        elif n.bl_idname == "ShaderNodeBsdfPrincipled":
            y -= 647.0
        else:
            y -= 190.0

mesh.update()
fish.select_set(True)
bpy.context.view_layer.objects.active = fish
