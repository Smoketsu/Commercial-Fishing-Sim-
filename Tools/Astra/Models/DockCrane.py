import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(714203)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

BLUE, LIGHT, DARK, PATCH = 1, 2, 3, 4
BLACK, STEEL, IRON, ZINC, CHROME = 5, 6, 7, 8, 9
RUBBER, GRIP, WIRE, BRASS, YELLOW = 10, 11, 12, 13, 14
HOOK, HANDLE, SEAL, VALVE, PIN = 15, 16, 17, 18, 19
OLD_HOSE, NEW_HOSE, CRIMP, SPRING, LATCH = 20, 21, 22, 23, 24
GLAND, STUD, WASHER = 25, 26, 27

# Linear reflectance, metallic, roughness, coating and oxidation affinity.
palette = {
    BLUE:     ((0.024, 0.095, 0.159), 0.09, 0.54, 1.00, 1.00),
    LIGHT:    ((0.043, 0.133, 0.206), 0.08, 0.58, 1.00, 0.96),
    DARK:     ((0.013, 0.052, 0.092), 0.13, 0.50, 1.00, 1.00),
    PATCH:    ((0.019, 0.075, 0.134), 0.10, 0.47, 1.00, 0.97),
    BLACK:    ((0.009, 0.015, 0.019), 0.31, 0.32, 0.91, 0.79),
    STEEL:    ((0.177, 0.184, 0.181), 0.88, 0.39, 0.00, 0.84),
    IRON:     ((0.047, 0.052, 0.052), 0.85, 0.45, 0.00, 0.98),
    ZINC:     ((0.277, 0.294, 0.290), 0.82, 0.40, 0.00, 0.42),
    CHROME:   ((0.565, 0.612, 0.644), 0.98, 0.16, 0.00, 0.025),
    RUBBER:   ((0.016, 0.020, 0.021), 0.00, 0.76, 0.00, 0.00),
    GRIP:     ((0.017, 0.020, 0.019), 0.00, 0.54, 0.00, 0.00),
    WIRE:     ((0.116, 0.121, 0.113), 0.88, 0.42, 0.00, 0.74),
    BRASS:    ((0.238, 0.144, 0.042), 0.82, 0.41, 0.00, 0.29),
    YELLOW:   ((0.570, 0.348, 0.023), 0.04, 0.56, 1.00, 1.00),
    HOOK:     ((0.066, 0.072, 0.074), 0.90, 0.42, 0.00, 0.80),
    HANDLE:   ((0.328, 0.350, 0.350), 0.91, 0.27, 0.00, 0.47),
    SEAL:     ((0.005, 0.008, 0.009), 0.00, 0.64, 0.00, 0.00),
    VALVE:    ((0.083, 0.065, 0.053), 0.77, 0.42, 0.00, 1.00),
    PIN:      ((0.182, 0.179, 0.164), 0.89, 0.34, 0.00, 0.91),
    OLD_HOSE: ((0.022, 0.026, 0.026), 0.00, 0.81, 0.00, 0.00),
    NEW_HOSE: ((0.007, 0.010, 0.012), 0.00, 0.64, 0.00, 0.00),
    CRIMP:    ((0.163, 0.163, 0.148), 0.83, 0.45, 0.00, 0.95),
    SPRING:   ((0.239, 0.251, 0.244), 0.94, 0.31, 0.00, 0.45),
    LATCH:    ((0.139, 0.151, 0.147), 0.90, 0.36, 0.00, 0.79),
    GLAND:    ((0.098, 0.104, 0.103), 0.89, 0.30, 0.00, 0.72),
    STUD:     ((0.091, 0.090, 0.079), 0.83, 0.49, 0.00, 0.96),
    WASHER:   ((0.046, 0.043, 0.037), 0.81, 0.50, 0.00, 1.00),
}

FOUNDATION = 1
BEARING = 2
GUSSET = 3
MAIN = 4
OUTER = 5
MAIN_WEB = 6
OUTER_WEB = 7
CABINET = 8
DOOR = 9
CONTROLS = 10
PIVOTS = 11
TURRET = 12
LUGS = 13
FORK = 14
RAMS = 15
PLUMBING = 16
HEAD_GEAR = 17
LOAD_GEAR = 18
FASTENERS = 19
DOOR_HARDWARE = 20

region = FOUNDATION

verts = []
faces = []
face_info = []
round_jobs = []


def V(p):
    return p.copy() if isinstance(p, Vector) else Vector(p)


def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, finish, detail=1.0, style=0, weld=0.0,
         edge_mode=0, coordinates=None, zone=None):
    indices = tuple(indices)
    faces.append(indices)
    face_info.append((
        finish, detail, style, weld, edge_mode,
        coordinates, region if zone is None else zone
    ))


def triangle_count():
    return sum(len(f) - 2 for f in faces)


def basis(axis):
    axis = V(axis).normalized()
    ref = Z if abs(axis.z) < 0.88 else X
    u = ref.cross(axis).normalized()
    return u, axis.cross(u).normalized()


def bridge(a, b, finish, detail, style=0, weld=0.0):
    for j in range(len(a)):
        k = (j + 1) % len(a)
        face((a[j], a[k], b[k], b[j]),
             finish, detail, style, weld)


def queue_round(centres, us, vs, radii, bands, detail,
                minimum, target, priority, style=1, phase=0.0,
                cap_a=None, cap_b=None, cap_detail=None,
                weld=0.0):
    round_jobs.append({
        "c": centres,
        "u": us,
        "v": vs,
        "r": radii,
        "bands": bands,
        "d": detail,
        "n": minimum,
        "target": max(minimum, target),
        "priority": priority,
        "style": style,
        "phase": phase,
        "ca": bands[0] if cap_a is None else cap_a,
        "cb": bands[-1] if cap_b is None else cap_b,
        "cd": detail if cap_detail is None else cap_detail,
        "zone": region,
        "weld": weld
    })


def lathe(origin, axis, profile, finish, detail=1.0,
          n=8, target=14, priority=1.0, phase=0.0,
          bands=None, flat=False, cap_a=None, cap_b=None,
          cap_detail=None, weld=0.0):
    o = V(origin)
    a = V(axis).normalized()
    u, v = basis(a)
    count = len(profile)

    if bands is None:
        bands = [finish] * (count - 1)

    assert len(bands) == count - 1

    queue_round(
        [o + a * s for s, r in profile],
        [u] * count, [v] * count,
        [(r, r) for s, r in profile],
        bands, detail, n, target, priority,
        0 if flat else 1, phase,
        cap_a, cap_b, cap_detail, weld
    )


def cylinder(a, b, radius, finish, detail=1.0,
             n=7, target=12, priority=0.7,
             flat=False, phase=0.0):
    a, b = V(a), V(b)
    d = b - a
    lathe(
        a, d, [(0.0, radius), (d.length, radius)],
        finish, detail, n, target, priority, phase, flat=flat
    )


def bolt(a, b, radius, finish=ZINC, detail=1.0, bevel=False):
    a, b = V(a), V(b)
    d = b - a
    phase = random.uniform(0.0, PI / 3.0)

    if bevel:
        h = d.length
        c = min(0.25 * h, radius * 0.19)
        lathe(a, d, [
            (0.0, radius),
            (h - c, radius),
            (h, radius * 0.84)
        ], finish, detail, 6, 6, 0.0, phase, flat=True)
    else:
        cylinder(
            a, b, radius, finish, detail,
            6, 6, 0.0, True, phase
        )


def tube(points, radius, finish, detail=1.0,
         n=5, target=7, priority=0.7,
         widths=None, reference=None, phase=0.0):
    pts = [V(p) for p in points]
    tangents = []

    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (
                (pts[i] - pts[i - 1]).normalized() +
                (pts[i + 1] - pts[i]).normalized()
            )
        tangents.append(t.normalized())

    if reference is None:
        u, unused = basis(tangents[0])
    else:
        u = V(reference)
        u = (u - tangents[0] * u.dot(tangents[0])).normalized()

    us, vs = [], []

    for t in tangents:
        u = (u - t * u.dot(t)).normalized()
        us.append(u.copy())
        vs.append(t.cross(u).normalized())

    if widths is None:
        widths = [(radius, radius)] * len(pts)

    radii = [
        (r, r) if isinstance(r, (float, int)) else r
        for r in widths
    ]

    queue_round(
        pts, us, vs, radii,
        [finish] * (len(pts) - 1),
        detail, n, target, priority, 2, phase
    )


def cubic(path, control_a, control_b, end, steps):
    a = V(path[-1])
    b, c, d = V(control_a), V(control_b), V(end)

    for j in range(1, steps + 1):
        t = j / steps
        s = 1.0 - t
        path.append(
            a * (s ** 3) +
            b * (3.0 * s * s * t) +
            c * (3.0 * s * t * t) +
            d * (t ** 3)
        )


def realise_rounds():
    minimum = triangle_count()

    for job in round_jobs:
        minimum += 2 * len(job["c"]) * job["n"] - 4

    remaining = 10000 - minimum

    # Small concealed fittings surrender radial resolution first.
    # Principal silhouettes and all working pins retain their minima.
    if remaining < 0:
        for job in sorted(
            round_jobs,
            key=lambda j: (j["priority"], len(j["c"]))
        ):
            if remaining >= 0:
                break

            if (
                job["style"] == 1 and
                job["n"] < 14 and
                job["priority"] < 3.0
            ):
                while job["n"] > 5 and remaining < 0:
                    job["n"] -= 1
                    remaining += 2 * len(job["c"])

    if remaining < 0:
        raise RuntimeError(
            "Minimum geometry exceeds triangle budget by %d" % (-remaining)
        )

    while remaining >= 4:
        best = None
        score_best = -1.0

        for job in round_jobs:
            cost = 2 * len(job["c"])

            if job["n"] >= job["target"] or cost > remaining:
                continue

            score = job["priority"] / (cost * job["n"] ** 2)

            if score > score_best:
                best = job
                score_best = score

        if best is None:
            break

        best["n"] += 1
        remaining -= 2 * len(best["c"])

    for job in round_jobs:
        n = job["n"]
        rings = []
        lengths = [0.0]

        for i in range(1, len(job["c"])):
            ds = (job["c"][i] - job["c"][i - 1]).length
            dr = job["r"][i][0] - job["r"][i - 1][0]
            lengths.append(lengths[-1] + math.sqrt(ds * ds + dr * dr))

        for i, centre in enumerate(job["c"]):
            u, v = job["u"][i], job["v"][i]
            ru, rv = job["r"][i]

            rings.append([
                vertex(
                    centre +
                    u * (ru * cos(job["phase"] + TAU * j / n)) +
                    v * (rv * sin(job["phase"] + TAU * j / n))
                )
                for j in range(n)
            ])

        for i in range(len(rings) - 1):
            m = job["bands"][i]

            for j in range(n):
                k = (j + 1) % n
                coords = []

                for ii, jj in (
                    (i, j), (i, j + 1),
                    (i + 1, j + 1), (i + 1, j)
                ):
                    theta = job["phase"] + TAU * jj / n

                    coords.append((
                        theta / TAU,
                        lengths[ii],
                        sin(theta),
                        lengths[ii],
                        lengths[-1] - lengths[ii],
                        1.0
                    ))

                face(
                    (rings[i][j], rings[i][k],
                     rings[i + 1][k], rings[i + 1][j]),
                    m, job["d"], job["style"], job["weld"],
                    1, coords, job["zone"]
                )

        for ii, rev, m in (
            (0, True, job["ca"]),
            (len(rings) - 1, False, job["cb"])
        ):
            ids = list(range(n))

            if rev:
                ids.reverse()

            radius = job["r"][ii][0]
            coords = []

            for j in ids:
                theta = job["phase"] + TAU * j / n

                coords.append((
                    cos(theta) * radius,
                    sin(theta) * radius,
                    radius,
                    1.0, 1.0, 1.0
                ))

            face(
                [rings[ii][j] for j in ids],
                m, job["cd"], 0, 0.0,
                2, coords, job["zone"]
            )


def area2(poly):
    return sum(
        poly[i][0] * poly[(i + 1) % len(poly)][1] -
        poly[(i + 1) % len(poly)][0] * poly[i][1]
        for i in range(len(poly))
    )


def inset(poly, amount):
    result = []

    for i, point in enumerate(poly):
        p = Vector(point)
        t0 = (p - Vector(poly[i - 1])).normalized()
        t1 = (Vector(poly[(i + 1) % len(poly)]) - p).normalized()

        n0 = Vector((-t0.y, t0.x))
        n1 = Vector((-t1.y, t1.x))

        offset = (n0 + n1) * (
            amount / max(0.22, 1.0 + n0.dot(n1))
        )

        result.append(tuple(p + offset))

    return result


def plate(origin, u, v, poly, thickness, finish,
          detail=1.0, bevel=0.0, weld=0.0, rounded=False,
          front_only=False):
    o = V(origin)
    u, v = V(u).normalized(), V(v).normalized()
    w = u.cross(v).normalized()
    poly = list(poly)

    if area2(poly) < 0:
        poly.reverse()

    h = thickness * 0.5

    if bevel > 0.0:
        b = min(bevel, h * 0.74)
        inner = inset(poly, b)

        if front_only:
            levels = [
                (-h, poly),
                (h - b, poly),
                (h, inner)
            ]
            shades = [4 if rounded else 0, 3]
        else:
            levels = [
                (-h, inner),
                (-h + b, poly),
                (h - b, poly),
                (h, inner)
            ]
            shades = [3, 4 if rounded else 0, 3]
    else:
        levels = [(-h, poly), (h, poly)]
        shades = [4 if rounded else 0]

    rings = []

    for z, shape in levels:
        rings.append([
            vertex(o + u * a + v * b + w * z)
            for a, b in shape
        ])

    for i, shade in enumerate(shades):
        bridge(
            rings[i], rings[i + 1], finish,
            detail, shade, weld * 0.35
        )

    face(reversed(rings[0]), finish, detail, 0, weld)
    face(rings[-1], finish, detail, 0, weld)


def xz(poly, y, thickness, finish, detail=1.0,
       bevel=0.0, weld=0.0, rounded=False):
    plate(
        (0.0, y, 0.0), X, Z, poly, thickness,
        finish, detail, bevel, weld, rounded
    )


def clipped(a, b, c):
    c = min(c, a * 0.73, b * 0.73)

    if c <= 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]

    return [
        (-a + c, -b), (a - c, -b),
        (a, -b + c), (a, b - c),
        (a - c, b), (-a + c, b),
        (-a, b - c), (-a, -b + c)
    ]


def round_rect(a, b, radius, steps=3):
    r = min(radius, a * 0.94, b * 0.94)
    result = []

    for cx, cy, start in (
        (a - r, -b + r, -PI / 2.0),
        (a - r, b - r, 0.0),
        (-a + r, b - r, PI / 2.0),
        (-a + r, -b + r, PI)
    ):
        for j in range(steps + 1):
            angle = start + PI * 0.5 * j / steps
            result.append((
                cx + r * cos(angle),
                cy + r * sin(angle)
            ))

    return result


def block(centre, size, finish, detail=1.0,
          cut=0.012, bevel=0.0, u=X, v=Z, weld=0.0):
    sx, sy, sz = size

    plate(
        centre, u, v,
        clipped(sx * 0.5, sz * 0.5, cut),
        sy, finish, detail, bevel, weld
    )


def frame(a, b):
    d = V(b) - V(a)
    axis = d.normalized()
    return axis, axis.cross(Y).normalized(), d.length


def local_plate(origin, axis, up, poly, offset_y,
                thickness, finish, detail=0.5,
                bevel=0.0, weld=0.0, rounded=False):
    plate(
        V(origin) + Y * offset_y, axis, up,
        poly, thickness, finish,
        detail, bevel, weld, rounded
    )


def spar(origin, axis, up, sections, finish, detail):
    rings = []

    for s, width, height, corner, offset, bias in sections:
        ring = []

        for y, z in clipped(width, height, corner):
            ring.append(vertex(
                V(origin) + axis * s +
                Y * (y + bias) + up * (z + offset)
            ))

        rings.append(ring)

    for i in range(len(rings) - 1):
        for j in range(8):
            k = (j + 1) % 8
            a, b = rings[i][j], rings[i][k]
            c, d = rings[i + 1][k], rings[i + 1][j]

            w0 = (V(verts[b]) - V(verts[a])).length
            w1 = (V(verts[c]) - V(verts[d])).length

            coords = [
                (0.0, 0.0, 0.0, 0.0, w0, 1.0),
                (0.0, 0.0, 0.0, w0, 0.0, 1.0),
                (0.0, 0.0, 0.0, w1, 0.0, 1.0),
                (0.0, 0.0, 0.0, 0.0, w1, 1.0)
            ]

            face(
                (a, b, c, d), finish, detail,
                3 if j % 2 else 0,
                0.0 if j % 2 else 0.66,
                3, coords
            )

    face(reversed(rings[0]), finish, detail)
    face(rings[-1], finish, detail)


# ----------------------------------------------------------------------
# Pedestal, forty-segment flange and foundation fasteners.
# ----------------------------------------------------------------------

P = Vector((-0.070, 0.0, 0.0))

region = FOUNDATION

lathe(P, Z, [
    (0.645, 0.565),
    (0.659, 0.585),
    (0.758, 0.585),
    (0.778, 0.567),
    (0.778, 0.446),
    (0.805, 0.424),
    (0.900, 0.400),
    (2.104, 0.400),
    (2.132, 0.414),
    (2.163, 0.414)
], BLUE, 1.0, 40, 40, 245.0,
    bands=[
        IRON, DARK, BLUE, BLUE, DARK,
        BLUE, BLUE, BLUE, DARK
    ],
    cap_detail=0.20)

region = FASTENERS

for i in range(10):
    a = TAU * (i + 0.5) / 10.0
    radial = Vector((cos(a), sin(a), 0.0))
    p = P + radial * 0.508

    cylinder(
        p + Z * 0.773, p + Z * 0.799,
        0.049, WASHER, 1.0, 6, 10, 0.85
    )

    bolt(
        p + Z * 0.796, p + Z * 0.851,
        0.042, STEEL if i % 3 else ZINC,
        1.0, True
    )

    h = 0.869 + random.uniform(-0.004, 0.006)

    cylinder(
        p + Z * 0.846, p + Z * h,
        0.0235, STUD, 1.0, 6, 9, 0.32
    )

region = GUSSET

for i in range(10):
    if i in (0, 9):
        continue

    a = TAU * i / 10.0
    radial = Vector((cos(a), sin(a), 0.0))

    plate(P, radial, Z, [
        (0.387, 0.772), (0.548, 0.772),
        (0.548, 0.817), (0.521, 0.875),
        (0.424, 1.066), (0.389, 1.081)
    ], 0.037, DARK if i in (3, 7) else BLUE,
        1.0, weld=1.0)

region = BEARING

lathe(P, Z, [
    (2.143, 0.404),
    (2.157, 0.436),
    (2.173, 0.445),
    (2.203, 0.445),
    (2.215, 0.428),
    (2.229, 0.428),
    (2.239, 0.444),
    (2.291, 0.444),
    (2.315, 0.405)
], DARK, 1.0, 24, 40, 185.0,
    bands=[
        DARK, BLUE, BLUE, IRON,
        IRON, IRON, DARK, BLUE
    ],
    cap_detail=0.5)

region = FASTENERS

for i in range(12):
    a = TAU * i / 12.0 + 0.125
    p = P + Vector((cos(a), sin(a), 0.0)) * 0.376

    bolt(
        p + Z * 2.306, p + Z * 2.345,
        0.028, STEEL
    )

region = BEARING

block(
    (-0.068, -0.433, 2.238),
    (0.164, 0.036, 0.108), PATCH, 1.0, 0.013
)

for x in (-0.118, -0.018):
    bolt(
        (x, -0.442, 2.245),
        (x, -0.466, 2.245),
        0.016, ZINC
    )


# ----------------------------------------------------------------------
# Slewing turret.
# ----------------------------------------------------------------------

region = TURRET

cheek = [
    (-0.288, 2.298), (0.141, 2.298),
    (0.161, 2.336), (0.161, 2.594)
]

for j in range(1, 8):
    a = math.radians(72.0 * j / 7.0)
    cheek.append((
        0.083 + 0.078 * cos(a),
        2.594 + 0.078 * sin(a)
    ))

for j in range(15):
    a = math.radians(65.0 + 115.0 * j / 14.0)
    cheek.append((
        -0.142 + 0.148 * cos(a),
        2.607 + 0.148 * sin(a)
    ))

cheek.append((-0.290, 2.355))

xz(cheek, -0.205, 0.063, BLUE, 1.0,
   weld=0.60, rounded=True)

xz(cheek, 0.191, 0.064, LIGHT, 0.5,
   weld=0.60, rounded=True)

block(
    (-0.069, -0.007, 2.355),
    (0.389, 0.398, 0.105),
    DARK, 0.5, 0.026
)


# ----------------------------------------------------------------------
# Welded tapered booms and reinforcing webs.
# ----------------------------------------------------------------------

ROOT = Vector((-0.144, -0.018, 2.500))
ELBOW = Vector((-1.388, -0.018, 5.558))
HEAD = Vector((1.343, 0.050, 4.040))

MU, MH, ML = frame(ROOT, ELBOW)

OUT = Vector((ELBOW.x, -0.013, ELBOW.z))
END = Vector((HEAD.x, -0.013, HEAD.z))

OU, OH, OL = frame(OUT, END)

region = MAIN

spar(ROOT, MU, MH, [
    (-0.119, 0.144, 0.120, 0.025, 0.0, 0.0),
    (-0.096, 0.155, 0.137, 0.027, 0.0, 0.0),
    (0.243, 0.161, 0.145, 0.029, 0.0, 0.0),
    (1.670, 0.165, 0.150, 0.028, 0.0, 0.0),
    (ML - 0.370, 0.151, 0.160, 0.027, 0.0, 0.0),
    (ML + 0.114, 0.130, 0.130, 0.021, 0.0, 0.0)
], BLUE, 0.5)

main_web = [
    (0.083, -0.080), (0.225, -0.122),
    (2.809, -0.129), (3.143, -0.080),
    (3.176, 0.077), (2.931, 0.124),
    (0.250, 0.112), (0.083, 0.061)
]


def conforming_web(origin, axis, up, poly, side, finish, shape_fn):
    rings = []

    for depth in (-0.009, 0.014):
        ring = []

        for s, h in poly:
            half_width, bias = shape_fn(s)
            y = bias + side * (half_width + depth)
            p = V(origin) + axis * s + up * h + Y * y
            ring.append(vertex(p))

        rings.append(ring)

    if side > 0.0:
        rings = [list(reversed(r)) for r in rings]

    bridge(rings[0], rings[1], finish, 0.5, 0, 0.98)
    face(reversed(rings[0]), finish, 0.2)
    face(rings[1], finish, 0.5, 0, 1.0)


def main_shape(s):
    if s < 0.243:
        return 0.159, 0.0

    if s < 1.670:
        return 0.161 + 0.004 * (s - 0.243) / 1.427, 0.0

    t = min(1.0, (s - 1.670) / (ML - 2.040))
    return 0.165 - 0.014 * t, 0.0


region = MAIN_WEB

conforming_web(ROOT, MU, MH, main_web, -1.0, LIGHT, main_shape)
conforming_web(ROOT, MU, MH, main_web, 1.0, PATCH, main_shape)

region = FORK

fork = []

for j in range(21):
    a = PI * 0.5 + PI * j / 20.0

    fork.append((
        -0.006 + 0.164 * cos(a),
        -0.009 + 0.164 * sin(a)
    ))

fork.extend([
    (0.233, -0.202), (0.844, -0.180),
    (1.072, -0.105), (1.112, 0.069),
    (0.871, 0.176), (0.240, 0.194)
])

local_plate(
    OUT, OU, OH, fork, -0.220, 0.061,
    BLUE, 0.3, weld=0.82, rounded=True
)

local_plate(
    OUT, OU, OH, fork, 0.219, 0.061,
    LIGHT, 0.3, weld=0.82, rounded=True
)

region = OUTER

spar(OUT, OU, OH, [
    (0.647, 0.181, 0.167, 0.027, 0.0, 0.000),
    (0.686, 0.198, 0.189, 0.031, 0.0, 0.000),
    (1.009, 0.195, 0.187, 0.030, 0.0, 0.000),
    (1.830, 0.181, 0.164, 0.027, 0.0, 0.002),
    (2.604, 0.157, 0.137, 0.024, 0.0, 0.010),
    (OL - 0.155, 0.120, 0.108, 0.019, 0.0, 0.023)
], LIGHT, 0.5)

outer_web = [
    (0.983, -0.137), (1.139, -0.153),
    (2.607, -0.111), (2.855, -0.051),
    (2.806, 0.060), (2.495, 0.108),
    (1.102, 0.146), (0.983, 0.090)
]


def outer_shape(s):
    if s < 1.830:
        t = max(0.0, (s - 1.009) / 0.821)
        return 0.195 - 0.014 * t, 0.002 * t

    if s < 2.604:
        t = (s - 1.830) / 0.774
        return 0.181 - 0.024 * t, 0.002 + 0.008 * t

    t = min(1.0, (s - 2.604) / (OL - 2.789))
    return 0.157 - 0.023 * t, 0.010 + 0.011 * t


region = OUTER_WEB

conforming_web(OUT, OU, OH, outer_web, -1.0, BLUE, outer_shape)
conforming_web(OUT, OU, OH, outer_web, 1.0, PATCH, outer_shape)

A = Vector((0.091, -0.018, 2.578))
B = Vector((-0.773, -0.018, 4.807))
C = Vector((-1.165, -0.013, 5.769))
D = Vector((0.573, -0.013, 4.765))

region = LUGS

lift_lug = [
    (-1.169, 4.733), (-1.118, 4.920),
    (-1.005, 4.964), (-0.766, 4.891),
    (-0.691, 4.829), (-0.713, 4.749),
    (-0.830, 4.710)
]

for y in (-0.124, 0.088):
    xz(lift_lug, y, 0.042, DARK, 0.5, weld=0.90)

crank = [
    (-1.462, 5.455), (-1.268, 5.452),
    (-1.102, 5.702), (-1.085, 5.793),
    (-1.136, 5.844), (-1.209, 5.835),
    (-1.405, 5.696)
]

for y in (-0.113, 0.087):
    xz(crank, y, 0.035, PATCH, 0.3, weld=0.85)

outer_lug = [
    (0.287, 4.588), (0.446, 4.479),
    (0.638, 4.585), (0.646, 4.775),
    (0.596, 4.839), (0.531, 4.827)
]

for y in (-0.113, 0.087):
    xz(outer_lug, y, 0.035, BLUE, 0.3, weld=0.90)


# ----------------------------------------------------------------------
# Pivot pins, keepers and hydraulic cylinders.
# ----------------------------------------------------------------------

region = PIVOTS


def pivot(centre, front, back, radius, detail,
          keeper=True, grease=True, rear_lock=False):
    c = V(centre)
    o = Vector((c.x, front, c.z))
    length = back - front
    r = radius

    lathe(o, Y, [
        (0.000, r * 0.86),
        (min(0.014, r * 0.16), r),
        (length, r * 0.96)
    ], PIN, detail, 20, 24, 8.0,
        bands=[PIN, IRON],
        cap_a=PIN, cap_b=STEEL)

    if keeper:
        a = Vector((0.83, 0.0, 0.557)).normalized()
        b = Vector((-a.z, 0.0, a.x))

        plate(
            o - Y * 0.003 + a * (r * 0.35),
            a, b,
            clipped(r * 0.68, r * 0.175, r * 0.085),
            0.015, IRON, detail
        )

        bp = o + a * (r * 0.78)

        bolt(
            bp - Y * 0.006, bp - Y * 0.026,
            r * 0.143, ZINC, detail
        )

    if grease:
        lathe(o + Y * 0.004, -Y, [
            (0.000, 0.0115),
            (0.021, 0.0115),
            (0.034, 0.0075)
        ], BRASS, detail, 5, 6, 0.12)

    if rear_lock:
        end = Vector((c.x, back, c.z))

        bolt(
            end - Y * 0.006, end + Y * 0.017,
            r * 0.38, IRON, detail
        )


pivot(ROOT, -0.275, 0.265, 0.107, 1.0, True, True, True)
pivot(A, -0.263, 0.252, 0.075, 1.0, False, True, True)
pivot(ELBOW, -0.317, 0.245, 0.147, 0.3, True, True, True)
pivot(B, -0.163, 0.130, 0.070, 0.5, False, True)
pivot(C, -0.151, 0.126, 0.066, 0.3, False, False)
pivot(D, -0.150, 0.124, 0.060, 0.3, False, False)

region = RAMS


def ram(p, q, barrel_length, radius, rod, eye, eye_width, detail):
    p, q = V(p), V(q)
    direction = (q - p).normalized()
    length = (q - p).length

    r = radius
    b = barrel_length

    lathe(p, direction, [
        (eye * 0.47, r * 0.53),
        (eye * 1.03, r * 0.88),
        (eye * 1.45, r),
        (b - 0.102, r),
        (b - 0.084, r * 1.045),
        (b - 0.029, r * 1.045),
        (b - 0.006, r * 0.83),
        (b + 0.011, rod * 1.17),
        (b + 0.016, rod),
        (length - eye * 0.52, rod)
    ], BLACK, detail, 9, 18, 25.0,
        bands=[
            IRON, BLACK, BLACK, IRON, BLACK,
            GLAND, GLAND, SEAL, CHROME
        ])

    for i, pos in enumerate((p, q)):
        rr = eye if i == 0 else eye * 0.90
        width = eye_width if i == 0 else eye_width * 0.91

        cylinder(
            pos - Y * width, pos + Y * width,
            rr, IRON, detail, 20, 20, 3.0
        )

    return direction


LU = ram(A, B, 1.514, 0.107, 0.059, 0.081, 0.086, 0.5)
RU = ram(C, D, 1.141, 0.083, 0.044, 0.069, 0.075, 0.3)

LH = LU.cross(Y).normalized()


# ----------------------------------------------------------------------
# Folded enclosure, rounded door, gasket, hinges and quarter-turn latch.
# ----------------------------------------------------------------------

region = CABINET

for z in (1.157, 1.729):
    block(
        (0.285, 0.005, z),
        (0.210, 0.512, 0.065),
        DARK, 1.0, 0.0, weld=0.85
    )

plate(
    (0.439, 0.055, 1.444), X, Z,
    round_rect(0.1975, 0.362, 0.034, 3),
    0.525, BLUE, 1.0, 0.010,
    weld=0.75, rounded=True, front_only=True
)

plate(
    (0.633, 0.057, 1.448), Y, Z,
    round_rect(0.264, 0.350, 0.032, 3),
    0.020, SEAL, 1.0, rounded=True
)

region = DOOR

plate(
    (0.649, 0.057, 1.448), Y, Z,
    round_rect(0.262, 0.347, 0.033, 3),
    0.028, LIGHT, 1.0, 0.008,
    rounded=True
)

region = DOOR_HARDWARE

for z in (1.230, 1.657):
    block(
        (0.636, 0.311, z),
        (0.044, 0.056, 0.112),
        DARK, 1.0, 0.009
    )

    cylinder(
        (0.654, 0.318, z - 0.065),
        (0.654, 0.318, z + 0.065),
        0.016, STEEL, 1.0, 7, 10, 0.9
    )

# Recessed escutcheon, spindle and projecting cast cam handle.
latch_centre = Vector((0.661, -0.150, 1.475))

lathe(latch_centre, X, [
    (-0.003, 0.031),
    (0.007, 0.032),
    (0.011, 0.026),
    (0.016, 0.015)
], LATCH, 1.0, 10, 14, 2.6,
    bands=[IRON, LATCH, STEEL],
    cap_b=IRON)

plate(
    (0.679, -0.150, 1.475), Y, Z,
    [
        (-0.013, 0.012),
        (-0.014, -0.016),
        (-0.022, -0.068),
        (-0.016, -0.083),
        (-0.001, -0.086),
        (0.009, -0.077),
        (0.009, -0.024),
        (0.015, 0.007),
        (0.007, 0.016)
    ],
    0.017, LATCH, 1.0, 0.0035,
    rounded=True, front_only=True
)

cylinder(
    (0.681, -0.150, 1.475),
    (0.690, -0.150, 1.475),
    0.0095, STEEL, 1.0, 8, 10, 0.6
)

region = CONTROLS

block(
    (0.452, -0.241, 1.389),
    (0.354, 0.097, 0.167),
    IRON, 1.0, 0.025
)

for i in range(4):
    x = 0.329 + i * 0.081

    block(
        (x, -0.276, 1.401),
        (0.070, 0.063, 0.147),
        VALVE if i in (0, 2) else STEEL,
        1.0, 0.008
    )

    p = Vector((x, -0.273, 1.459))

    direction = Vector((
        random.uniform(-0.078, 0.078),
        -0.244 + random.uniform(-0.095, 0.070),
        1.0
    )).normalized()

    length = 0.203 + random.uniform(-0.010, 0.014)

    lathe(p, direction, [
        (-0.012, 0.023),
        (0.008, 0.026),
        (0.028, 0.018),
        (0.040, 0.008),
        (length - 0.061, 0.008),
        (length - 0.048, 0.019),
        (length - 0.012, 0.020),
        (length, 0.013)
    ], HANDLE, 1.0, 6, 10, 3.5,
        bands=[
            IRON, RUBBER, RUBBER, HANDLE,
            GRIP, GRIP, GRIP
        ],
        cap_b=GRIP)

for x in (0.296, 0.607):
    bolt(
        (x, -0.282, 1.353),
        (x, -0.309, 1.353),
        0.014, ZINC
    )


# ----------------------------------------------------------------------
# Hydraulic lines and steel retaining clips.
# ----------------------------------------------------------------------

region = PLUMBING


def ferrule(p, direction, radius, length,
            detail=1.0, finish=CRIMP):
    direction = V(direction).normalized()
    p = V(p)

    cylinder(
        p - direction * 0.005,
        p + direction * length,
        radius * 1.21, finish, detail,
        6, 8, 0.42, flat=True
    )


for i in range(4):
    sx = 0.329 + 0.081 * i
    ex = 0.069 - 0.043 * i
    sy = -0.269 - 0.004 * (i % 2)
    low = 1.107 - i * 0.036
    fy = -0.421 - i * 0.003

    path = [
        Vector((sx, sy, 1.335)),
        Vector((sx, sy - 0.005, 1.262))
    ]

    cubic(
        path,
        (sx, sy - 0.013, low + 0.079),
        (sx - 0.020, sy - 0.059, low + 0.002),
        (sx - 0.090, sy - 0.098, low), 9
    )

    path.append(Vector((
        ex + 0.101, fy + 0.018, low + 0.005
    )))

    cubic(
        path,
        (ex + 0.031, fy + 0.003, low + 0.011),
        (ex, fy - 0.002, low + 0.061),
        (ex, fy - 0.003, low + 0.142), 9
    )

    path.append(Vector((ex - 0.004, fy, 1.924)))

    cubic(
        path,
        (ex - 0.003, fy, 1.984),
        (ex, fy + 0.012, 2.008),
        (ex, -0.370, 2.011), 6
    )

    hose_finish = (OLD_HOSE, RUBBER, NEW_HOSE, OLD_HOSE)[i]

    tube(path, 0.0135, hose_finish, 1.0, 5, 7, 0.92)

    ferrule((sx, sy, 1.329), -Z, 0.017, 0.060)

    ep = Vector((ex, -0.378, 2.011))

    bolt(
        ep + Y * 0.018, ep - Y * 0.047,
        0.021, CRIMP
    )

for z in (1.348, 1.815):
    block(
        (0.002, -0.403, z),
        (0.207, 0.061, 0.037),
        DARK, 1.0, 0.0
    )

    block(
        (0.002, -0.441, z),
        (0.192, 0.016, 0.027),
        ZINC, 1.0, 0.0
    )

# Continuous, tangent-matched bends over the folding knuckle.
for i in range(2):
    offset = 0.041 * i

    points = [
        Vector((-0.123 - offset, -0.297, 2.306))
    ]

    cubic(
        points,
        (-0.127 - offset, -0.343, 2.413),
        (-0.141 - offset, -0.344, 2.653),
        (-0.183 - offset, -0.290, 2.791), 4
    )

    cubic(
        points,
        (-0.225 - offset, -0.236, 2.929),
        (-0.302 - offset, -0.219, 3.092),
        (-0.373 - offset, -0.216, 3.258), 3
    )

    points.append(Vector((
        -1.005 - offset, -0.213, 4.805
    )))

    cubic(
        points,
        (-1.097 - offset, -0.214, 5.026),
        (-1.168 - offset, -0.262, 5.210),
        (-1.205 - offset, -0.281, 5.330), 5
    )

    cubic(
        points,
        (-1.242 - offset, -0.300, 5.450),
        (-1.250 - offset, -0.301, 5.566),
        (-1.206 - offset, -0.271, 5.633), 7
    )

    summit = Vector((
        -1.063 - offset * 0.12,
        -0.173,
        5.731 + i * 0.024
    ))

    cubic(
        points,
        (-1.162 - offset, -0.241, 5.700),
        (-1.121 - offset * 0.55, -0.205,
         5.732 + i * 0.024),
        summit, 7
    )

    if i == 0:
        port = C + RU * 0.200

        cubic(
            points,
            summit + Vector((0.037, 0.020, -0.001)),
            (port.x, -0.129, port.z + 0.035),
            (port.x, -0.087, port.z), 5
        )
    else:
        port = C + RU * 1.025

        cubic(
            points,
            summit + Vector((0.080, 0.044, -0.002)),
            (-0.848, -0.134, 5.665),
            (-0.696, -0.136, 5.576), 4
        )

        points.append(Vector((-0.438, -0.138, 5.429)))

        cubic(
            points,
            (-0.368, -0.139, 5.389),
            (port.x - 0.008, -0.130, port.z + 0.025),
            (port.x, -0.087, port.z), 5
        )

    tube(
        points, 0.0142,
        OLD_HOSE if i == 0 else RUBBER,
        0.5, 5, 7, 0.72
    )

    ferrule(points[0], Z, 0.018, 0.061)

    ferrule(
        port - Y * 0.065, -Y,
        0.018, 0.064, 0.3
    )

for s in (0.825, 1.852, 2.703):
    local_plate(ROOT, MU, MH, [
        (s - 0.020, -0.122), (s + 0.020, -0.122),
        (s + 0.020, 0.067), (s - 0.020, 0.067)
    ], -0.198, 0.063, DARK, 0.5)

    local_plate(ROOT, MU, MH, [
        (s - 0.014, -0.103), (s + 0.014, -0.103),
        (s + 0.014, 0.049), (s - 0.014, 0.049)
    ], -0.224, 0.021, ZINC, 0.5)


def lift_hose_point(s, out=0.036, front=0.133):
    return A + LU * s - LH * out - Y * front


for i, station in enumerate((0.206, 1.396)):
    port = A + LU * station
    start = Vector((0.075 + i * 0.047, -0.278, 2.307))

    if i == 0:
        path = [
            start,
            (0.088, -0.300, 2.421),
            (0.129, -0.310, 2.538),
            (0.155, -0.279, 2.665),
            (0.142, -0.238, 2.747),
            (0.093, -0.201, 2.796),
            (port.x, -0.180, port.z + 0.021),
            (port.x, -0.111, port.z)
        ]
    else:
        path = [
            start,
            (0.139, -0.294, 2.420),
            (0.165, -0.289, 2.561),
            (0.165, -0.252, 2.707),
            (0.115, -0.200, 2.805),
            lift_hose_point(0.397, 0.074, 0.146),
            lift_hose_point(0.580, 0.045, 0.136),
            lift_hose_point(0.881),
            lift_hose_point(1.160, 0.039, 0.135),
            lift_hose_point(1.312, 0.041, 0.145),
            (port.x + 0.012, -0.170, port.z + 0.016),
            (port.x, -0.111, port.z)
        ]

    tube(path, 0.0145, RUBBER, 1.0, 5, 8, 0.80)

    ferrule(start, Z, 0.018, 0.056)

    ferrule(
        port - Y * 0.084, -Y,
        0.019, 0.070, 0.5
    )

strap = A + LU * 0.881

cylinder(
    strap - LU * 0.019, strap + LU * 0.019,
    0.1125, IRON, 0.5, 9, 16, 2.8
)

plate(
    strap - LH * 0.032 - Y * 0.120,
    LU, LH, clipped(0.019, 0.050, 0.0),
    0.052, STEEL, 0.5
)


# ----------------------------------------------------------------------
# Head sheave, wire rope and suspended load gear.
# ----------------------------------------------------------------------

region = HEAD_GEAR

nose = [
    (OL - 0.446, -0.091), (OL - 0.330, -0.132),
    (OL - 0.030, -0.148), (OL + 0.079, -0.118),
    (OL + 0.145, -0.054), (OL + 0.149, 0.038),
    (OL + 0.103, 0.106), (OL + 0.031, 0.141),
    (OL - 0.286, 0.139), (OL - 0.442, 0.087)
]

local_plate(
    OUT, OU, OH, nose, -0.039, 0.036,
    BLUE, 0.5, weld=0.82, rounded=True
)

local_plate(
    OUT, OU, OH, nose, 0.147, 0.037,
    LIGHT, 0.5, weld=0.82, rounded=True
)

lathe(HEAD - Y * 0.066, Y, [
    (0.000, 0.099), (0.013, 0.137),
    (0.036, 0.137), (0.050, 0.105),
    (0.082, 0.105), (0.096, 0.137),
    (0.119, 0.137), (0.132, 0.099)
], IRON, 0.5, 11, 20, 7.0,
    bands=[
        STEEL, IRON, STEEL, STEEL,
        STEEL, IRON, STEEL
    ])

cylinder(
    (HEAD.x, -0.085, HEAD.z),
    (HEAD.x, 0.181, HEAD.z),
    0.049, PIN, 0.5, 20, 22, 2.4
)

bolt(
    (HEAD.x, -0.081, HEAD.z),
    (HEAD.x, -0.107, HEAD.z),
    0.037, IRON, 0.5
)

bolt(
    (HEAD.x, 0.175, HEAD.z),
    (HEAD.x, 0.196, HEAD.z),
    0.036, STEEL, 0.5
)

rope = [
    (1.460, 0.050, 2.749),
    (1.460, 0.050, 4.040)
]

for a in (0.215, 0.430, 0.645, 0.860, 1.075):
    rope.append((
        HEAD.x + 0.117 * cos(a),
        0.050,
        HEAD.z + 0.117 * sin(a)
    ))

rope.extend([
    (1.194, 0.050, 4.253),
    (1.004, 0.050, 4.351)
])

tube(
    rope, 0.0128, WIRE, 0.5,
    6, 10, 1.2, reference=Y
)

region = LOAD_GEAR

BALL = Vector((1.460, 0.050, 0.0))

lathe(BALL, Z, [
    (2.546, 0.025), (2.566, 0.032),
    (2.593, 0.032), (2.602, 0.043),
    (2.623, 0.057), (2.660, 0.064),
    (2.690, 0.061), (2.721, 0.049),
    (2.738, 0.034), (2.756, 0.025),
    (2.779, 0.023)
], YELLOW, 0.5, 14, 14, 6.0,
    bands=[
        STEEL, IRON, STEEL, YELLOW, YELLOW,
        YELLOW, YELLOW, YELLOW, IRON, STEEL
    ])

lathe(BALL, Z, [
    (2.514, 0.023), (2.527, 0.030),
    (2.541, 0.035), (2.551, 0.035),
    (2.558, 0.025)
], IRON, 0.5, 8, 14, 0.9,
    bands=[STEEL, STEEL, IRON, STEEL])

hook_points = [
    (1.460, 0.050, 2.537),
    (1.438, 0.050, 2.521),
    (1.403, 0.050, 2.509),
    (1.377, 0.050, 2.484),
    (1.362, 0.050, 2.448),
    (1.366, 0.050, 2.415),
    (1.386, 0.050, 2.390),
    (1.419, 0.050, 2.374),
    (1.458, 0.050, 2.371),
    (1.498, 0.050, 2.381),
    (1.531, 0.050, 2.402),
    (1.554, 0.050, 2.433),
    (1.565, 0.050, 2.467),
    (1.559, 0.050, 2.495),
    (1.546, 0.050, 2.511)
]

hook_widths = [
    (0.021, 0.022), (0.024, 0.024), (0.026, 0.028),
    (0.026, 0.028), (0.025, 0.028), (0.025, 0.027),
    (0.024, 0.026), (0.023, 0.025), (0.022, 0.024),
    (0.021, 0.023), (0.020, 0.021), (0.018, 0.019),
    (0.015, 0.016), (0.012, 0.013), (0.008, 0.009)
]

tube(
    hook_points, 0.020, HOOK, 0.5,
    14, 14, 4.0,
    widths=hook_widths,
    reference=Y, phase=PI / 14.0
)

# Thin folded spring steel gate with a real return at the nose.
xz([
    (1.407, 2.509),
    (1.415, 2.521),
    (1.428, 2.521),
    (1.540, 2.502),
    (1.553, 2.504),
    (1.555, 2.498),
    (1.543, 2.495),
    (1.427, 2.514),
    (1.419, 2.505)
], 0.046, 0.006, SPRING, 0.5)

cylinder(
    (1.420, 0.020, 2.511),
    (1.420, 0.080, 2.511),
    0.011, IRON, 0.5, 6, 9, 0.28
)

realise_rounds()


# ----------------------------------------------------------------------
# Consolidated mesh and baking attributes.
# ----------------------------------------------------------------------

mesh = bpy.data.meshes.new("DockCrane")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

obj = bpy.data.objects.new("DockCrane", mesh)
bpy.context.scene.collection.objects.link(obj)

for name in (
    "detail", "finish_id", "region_id",
    "metal_base", "rough_base", "coating",
    "oxidation", "weld_mask", "edge_mode", "rolled_edge"
):
    mesh.attributes.new(name=name, type='FLOAT', domain='FACE')

mesh.color_attributes.new(
    name="stock_color",
    type='FLOAT_COLOR',
    domain='CORNER'
)

for name in ("edge_a", "edge_b", "surface_coord"):
    mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='CORNER'
    )

attrs = mesh.attributes
stock_attr = mesh.color_attributes["stock_color"]


def boundary_distances(poly):
    points = [mesh.vertices[i].co.copy() for i in poly.vertices]
    fn = poly.normal.normalized()
    candidates = []

    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        delta = b - a

        if delta.length < 1.0e-7:
            continue

        inward = fn.cross(delta.normalized())
        ds = [(p - a).dot(inward) for p in points]

        if min(ds) < -0.0025:
            continue

        candidates.append((
            delta.length,
            [max(0.0, d) for d in ds]
        ))

    candidates.sort(key=lambda x: x[0], reverse=True)

    if len(points) > 12:
        candidates = [
            c for c in candidates if c[0] > 0.051
        ]

    candidates = candidates[:6]
    result = []

    for i in range(len(points)):
        row = [c[1][i] for c in candidates]
        row.extend([1.0] * (6 - len(row)))
        result.append(row)

    return result


adjacent = [[] for _ in mesh.vertices]

for poly in mesh.polygons:
    i = poly.index
    m, detail, style, weld, mode, coords, zone = face_info[i]
    color, metal, roughness, paint, oxidation = palette[m]

    z = poly.center.z

    if poly.normal.z < -0.82:
        detail = min(detail, 0.25)

    if z > 4.85:
        detail = min(detail, 0.30)
    elif z > 3.15:
        detail = min(detail, 0.50)

    if z < 0.660:
        detail = 0.15

    if poly.center.y > 0.22 and z > 2.45:
        detail = min(detail, 0.30)

    if zone in (
        CABINET, DOOR, DOOR_HARDWARE, CONTROLS
    ) and poly.normal.z > -0.8:
        detail = 1.0

    values = {
        "detail": detail,
        "finish_id": float(m),
        "region_id": float(zone),
        "metal_base": metal,
        "rough_base": roughness,
        "coating": paint,
        "oxidation": oxidation,
        "weld_mask": weld,
        "edge_mode": float(mode),
        "rolled_edge": 1.0 if style == 3 else 0.0
    }

    for key, value in values.items():
        attrs[key].data[i].value = value

    if mode == 0:
        edge_values = boundary_distances(poly)

    for j, li in enumerate(poly.loop_indices):
        vi = mesh.loops[li].vertex_index
        adjacent[vi].append(i)

        stock_attr.data[li].color = (*color, 1.0)

        if mode == 0:
            row = edge_values[j]
            ea = tuple(row[:3])
            eb = tuple(row[3:6])
            uvw = (0.0, 0.0, 0.0)

        elif mode in (1, 3):
            row = coords[j]
            ea = (row[3], row[4], 1.0)
            eb = (1.0, 1.0, 1.0)
            uvw = tuple(row[:3])

        else:
            ea = eb = (1.0, 1.0, 1.0)
            uvw = tuple(coords[j][:3])

        attrs["edge_a"].data[li].vector = ea
        attrs["edge_b"].data[li].vector = eb
        attrs["surface_coord"].data[li].vector = uvw

split_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)

for poly in mesh.polygons:
    poly.use_smooth = True
    style = face_info[poly.index][2]
    fn = poly.normal.copy()

    for li in poly.loop_indices:
        vi = mesh.loops[li].vertex_index
        total = Vector((0.0, 0.0, 0.0))

        if style != 0:
            for fi in adjacent[vi]:
                other = mesh.polygons[fi]
                other_style = face_info[fi][2]
                dot = fn.dot(other.normal)

                if style == 1:
                    if other_style == 1 and dot > 0.48:
                        total += other.normal

                elif style == 2:
                    if other_style == 2 and dot > 0.10:
                        total += other.normal

                elif style == 4:
                    if other_style == 4 and dot > 0.79:
                        total += other.normal

                elif style == 3 and dot > 0.42:
                    total += other.normal * (
                        3.5 if other_style == 0 else 1.0
                    )

        if total.length_squared > 1.0e-12:
            split_normals[li] = tuple(total.normalized())
        else:
            split_normals[li] = tuple(fn)

mesh.normals_split_custom_set(split_normals)
mesh.update()


# ----------------------------------------------------------------------
# Shared weathered marine material.
# ----------------------------------------------------------------------

mat = bpy.data.materials.new("DockCrane_Atlantic_25yr_2048")
mat.use_nodes = True
mat.diffuse_color = (0.031, 0.115, 0.176, 1.0)

mesh.materials.append(mat)

nt = mat.node_tree
nodes = nt.nodes
links = nt.links
nodes.clear()

node_number = 0


def node(kind, name=None):
    global node_number

    n = nodes.new(kind)
    column = node_number // 40
    row = node_number % 40

    n.location = (
        -14000 + column * 220,
        3600 - row * 165
    )

    node_number += 1

    if name:
        n.name = name
        n.label = name

    return n


def plug(socket, value):
    if isinstance(value, (float, int)):
        if socket.type == 'RGBA':
            socket.default_value = (value, value, value, 1.0)
        elif socket.type == 'VECTOR':
            socket.default_value = (value, value, value)
        else:
            socket.default_value = float(value)

    elif isinstance(value, (list, tuple, Vector)):
        v = tuple(value)

        if socket.type == 'RGBA' and len(v) == 3:
            v = (*v, 1.0)

        socket.default_value = v
    else:
        links.new(value, socket)


def op(operation, a, b=0.0, clamp=False):
    n = node("ShaderNodeMath")
    n.operation = operation
    plug(n.inputs[0], a)
    plug(n.inputs[1], b)
    n.use_clamp = clamp
    return n.outputs[0]


def add(a, b):
    return op('ADD', a, b)


def sub(a, b):
    return op('SUBTRACT', a, b)


def mul(a, b):
    return op('MULTIPLY', a, b)


def div(a, b):
    return op('DIVIDE', a, b)


def maximum(a, b):
    return op('MAXIMUM', a, b)


def minimum(a, b):
    return op('MINIMUM', a, b)


def absolute(a):
    return op('ABSOLUTE', a)


def square(a):
    return mul(a, a)


def root(a):
    return op('SQRT', a)


def sine(a):
    return op('SINE', a)


def sat(a):
    return op('ADD', a, 0.0, True)


def inv(a):
    return sub(1.0, a)


def ramp(a, lo, hi):
    return op(
        'MULTIPLY', sub(a, lo),
        1.0 / (hi - lo), True
    )


def near(a, centre, radius, softness):
    return inv(ramp(
        absolute(sub(a, centre)),
        radius, radius + softness
    ))


def interval(a, lo, hi, fade):
    return mul(
        ramp(a, lo - fade, lo),
        inv(ramp(a, hi, hi + fade))
    )


def blend(a, b, f):
    return add(a, mul(sub(b, a), f))


def product(*items):
    r = items[0]
    for v in items[1:]:
        r = mul(r, v)
    return r


def union(*items):
    r = items[0]
    for v in items[1:]:
        r = maximum(r, v)
    return r


def sum_fields(*items):
    r = items[0]
    for v in items[1:]:
        r = add(r, v)
    return r


def mix(f, a, b, mode='MIX'):
    n = node("ShaderNodeMixRGB")
    n.blend_type = mode
    n.use_clamp = False
    plug(n.inputs[0], f)
    plug(n.inputs[1], a)
    plug(n.inputs[2], b)
    return n.outputs[0]


def tint(color, amount):
    return mix(1.0, color, amount, 'MULTIPLY')


def vector_op(operation, a, b):
    n = node("ShaderNodeVectorMath")
    n.operation = operation
    plug(n.inputs[0], a)
    plug(n.inputs[1], b)
    return n.outputs[0]


def vmul(a, b):
    return vector_op('MULTIPLY', a, b)


def vadd(a, b):
    return vector_op('ADD', a, b)


def separate(a):
    n = node("ShaderNodeSeparateXYZ")
    plug(n.inputs[0], a)
    return tuple(n.outputs[j] for j in range(3))


def combine(a, b, c):
    n = node("ShaderNodeCombineXYZ")
    plug(n.inputs[0], a)
    plug(n.inputs[1], b)
    plug(n.inputs[2], c)
    return n.outputs[0]


def attr(name, output="Fac"):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs[output]


def noise(coord, scale, detail, roughness, name):
    n = node("ShaderNodeTexNoise", name)
    n.noise_dimensions = '3D'
    plug(n.inputs["Vector"], coord)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    return n.outputs["Fac"]


def is_id(value, index):
    return op(
        'LESS_THAN',
        absolute(sub(value, float(index))), 0.25
    )


def distance2(a, b, x, y):
    return root(add(
        square(sub(a, x)),
        square(sub(b, y))
    ))


def ellipse_distance(a, b, x, y, rx, ry):
    return root(add(
        square(mul(sub(a, x), 1.0 / rx)),
        square(mul(sub(b, y), 1.0 / ry))
    ))


def ellipse(a, b, x, y, rx, ry, feather=0.15):
    d = ellipse_distance(a, b, x, y, rx, ry)
    return inv(ramp(d, 1.0 - feather, 1.0 + feather))


def ring_mask(distance, radius, half_width, softness):
    return near(distance, radius, half_width, softness)


tex = node("ShaderNodeTexCoord", "Object-space metres")
pos = tex.outputs["Object"]

geo = node(
    "ShaderNodeNewGeometry",
    "Physical surface orientation"
)

px, py, pz = separate(pos)
nx, ny, nz = separate(geo.outputs["Normal"])

stock = attr("stock_color", "Color")
finish = attr("finish_id")
zone = attr("region_id")
metal_base = attr("metal_base")
rough_base = attr("rough_base")
coating = attr("coating")
oxidation = attr("oxidation")
weld_allowed = attr("weld_mask")
edge_mode = attr("edge_mode")
rolled = attr("rolled_edge")

ea = separate(attr("edge_a", "Vector"))
eb = separate(attr("edge_b", "Vector"))

theta, arclength, radial_sine = separate(
    attr("surface_coord", "Vector")
)

zone_masks = {}
finish_masks = {}


def region_mask(*ids):
    result = []

    for i in ids:
        if i not in zone_masks:
            zone_masks[i] = is_id(zone, i)
        result.append(zone_masks[i])

    return union(*result)


def finish_mask(*ids):
    result = []

    for i in ids:
        if i not in finish_masks:
            finish_masks[i] = is_id(finish, i)
        result.append(finish_masks[i])

    return union(*result)


mast = region_mask(FOUNDATION)
bearing = region_mask(BEARING)
gusset = region_mask(GUSSET)
main_boom = region_mask(MAIN, MAIN_WEB)
outer_boom = region_mask(OUTER, OUTER_WEB)

booms = region_mask(
    MAIN, MAIN_WEB, OUTER, OUTER_WEB,
    FORK, LUGS, HEAD_GEAR
)

cabinet = region_mask(CABINET)
door = region_mask(DOOR)
hardware = region_mask(DOOR_HARDWARE)
controls = region_mask(CONTROLS)
pins = region_mask(PIVOTS)
rams = region_mask(RAMS)
plumbing = region_mask(PLUMBING)
foundation = region_mask(FOUNDATION, GUSSET, FASTENERS)
cheeks = region_mask(TURRET, FORK, LUGS)
fasteners = region_mask(FASTENERS)

blue_paint = finish_mask(BLUE, LIGHT, DARK, PATCH)
yellow = finish_mask(YELLOW)
wire = finish_mask(WIRE)
hook = finish_mask(HOOK)
grip = finish_mask(GRIP)
handles = finish_mask(HANDLE)
chrome = finish_mask(CHROME)
rubber = finish_mask(RUBBER, OLD_HOSE, NEW_HOSE)
old_hose = finish_mask(OLD_HOSE)
new_hose = finish_mask(NEW_HOSE)
seal = finish_mask(SEAL)
black_barrel = finish_mask(BLACK)
pin_steel = finish_mask(PIN)
crimp = finish_mask(CRIMP)
gland = finish_mask(GLAND)
latch = finish_mask(LATCH)
spring = finish_mask(SPRING)

sun = ramp(nz, -0.18, 0.92)

sunny_side = ramp(
    add(mul(ny, -0.82), mul(nx, 0.36)),
    -0.25, 0.86
)

vertical = inv(ramp(absolute(nz), 0.12, 0.90))

mast_x = add(px, 0.070)
mast_radius = root(add(square(mast_x), square(py)))
mast_angle = op('ARCTAN2', mast_x, mul(py, -1.0))
mast_s = mul(mast_angle, 0.400)


def boom_coord(origin, axis):
    return add(
        mul(sub(px, origin.x), axis.x),
        mul(sub(pz, origin.z), axis.z)
    )


ms = boom_coord(ROOT, MU)
mh = boom_coord(ROOT, MH)
os = boom_coord(OUT, OU)
oh = boom_coord(OUT, OH)

lift_s = boom_coord(A, LU)
fold_s = boom_coord(C, RU)


# ----------------------------------------------------------------------
# Multi-scale weathering fields.
# ----------------------------------------------------------------------

macro = noise(
    pos, 1.08, 3.6, 0.64,
    "Long exposure variation"
)

coat = noise(
    pos, 4.75, 3.4, 0.65,
    "Overlapping old paint coats"
)

mottle = noise(
    pos, 15.7, 3.6, 0.69,
    "Chalk breakup"
)

pitting = noise(
    pos, 42.0, 3.0, 0.72,
    "Undercut corrosion"
)

chips = noise(
    pos, 94.0, 2.8, 0.73,
    "Fractured paint"
)

grain = noise(
    pos, 210.0, 2.2, 0.66,
    "Grit and salt crystals"
)

fine = noise(
    pos, 455.0, 1.6, 0.60,
    "Fine coating texture"
)

corrosion_mass = noise(
    vadd(pos, (3.81, 8.27, -4.92)),
    6.4, 3.1, 0.60,
    "Large isolated corrosion colonies"
)

flake_field = noise(
    vadd(pos, (-1.73, 4.19, 7.03)),
    31.0, 3.8, 0.74,
    "Flaking oxide islands"
)

warp_noise = noise(
    vmul(pos, (7.3, 7.3, 4.5)),
    1.0, 3.2, 0.67,
    "Wind and surface tension in runoff"
)

warp_fine = noise(
    vmul(pos, (24.0, 24.0, 15.0)),
    1.0, 2.1, 0.61,
    "Small diversions around paint flakes"
)

warp = add(
    mul(sub(warp_noise, 0.5), 0.033),
    mul(sub(warp_fine, 0.5), 0.007)
)

drip_pos = vadd(
    pos,
    combine(warp, mul(warp, -0.69), 0.0)
)

wide_run = noise(
    vmul(drip_pos, (8.3, 8.3, 1.3)),
    1.0, 3.0, 0.64,
    "Old water tracks"
)

run = noise(
    vmul(drip_pos, (31.0, 31.0, 3.4)),
    1.0, 3.0, 0.65,
    "Dust in old runoff"
)

thread = noise(
    vmul(drip_pos, (92.0, 92.0, 7.0)),
    1.0, 2.2, 0.66,
    "Fine runoff breakup"
)

edge_distance = ea[0]

for component in (*ea[1:], *eb):
    edge_distance = minimum(edge_distance, component)

cap_distance = maximum(
    0.0,
    sub(
        radial_sine,
        root(add(square(theta), square(arclength)))
    )
)

round_cap = is_id(edge_mode, 2)
round_side = is_id(edge_mode, 1)

edge_distance = blend(
    edge_distance, cap_distance, round_cap
)

# The pedestal's lathe stations carry no artificial corrosion lines.
edge_distance = blend(
    edge_distance, 1.0,
    product(mast, round_side)
)

edge_width = add(
    0.0020,
    mul(square(mottle), 0.014)
)

edge_band = inv(ramp(
    div(edge_distance, edge_width), 0.15, 1.15
))

edge_band = maximum(edge_band, mul(rolled, 0.69))
edge_broad = inv(ramp(edge_distance, 0.003, 0.039))

door_clear = product(
    door,
    ramp(nx, 0.72, 0.98),
    interval(py, -0.073, 0.193, 0.035),
    interval(pz, 1.312, 1.616, 0.041)
)

boom_clear = product(
    outer_boom,
    ramp(absolute(ny), 0.72, 0.97),
    interval(os, 1.34, 2.18, 0.085),
    interval(oh, -0.066, 0.067, 0.033)
)

clear = maximum(door_clear, boom_clear)
damage_allowed = inv(clear)


# ----------------------------------------------------------------------
# Chalked paint and the three rolled maintenance coats.
# ----------------------------------------------------------------------

exposure = sat(sum_fields(
    mul(sun, 0.62),
    mul(sunny_side, 0.29),
    mul(macro, 0.30),
    mul(booms, 0.085)
))

chalk_amount = product(
    blue_paint,
    add(0.055, mul(exposure, 0.49)),
    add(0.64, mul(coat, 0.68))
)

chalk_color = mix(
    mottle,
    (0.112, 0.201, 0.247),
    (0.191, 0.283, 0.310)
)

color = mix(chalk_amount, stock, chalk_color)
color = tint(color, add(0.843, mul(coat, 0.285)))

box_fade = product(
    maximum(cabinet, door),
    blue_paint,
    ramp(pz, 1.173, 1.822),
    add(0.54, mul(macro, 0.58))
)

color = mix(
    mul(box_fade, 0.26),
    color, (0.173, 0.254, 0.279)
)

water_shadow = product(
    blue_paint, vertical, damage_allowed,
    ramp(add(mul(wide_run, 0.68), mul(macro, 0.32)),
         0.395, 0.655)
)

color = tint(color, inv(mul(water_shadow, 0.230)))


def repair_patch(a, b, x, y, half_x, half_y, skew, roughness):
    local_x = sub(a, x)
    local_y = add(sub(b, y), mul(local_x, skew))

    dx = sub(absolute(local_x), half_x)
    dy = sub(absolute(local_y), half_y)
    boundary = maximum(dx, dy)

    jitter = add(
        mul(sub(mottle, 0.5), roughness),
        mul(sub(chips, 0.5), 0.008)
    )

    return inv(ramp(
        add(boundary, jitter),
        -0.0028, 0.0028
    ))


patch_a = product(
    mast,
    interval(pz, 0.930, 2.080, 0.025),
    repair_patch(
        mast_s, pz, -0.295, 1.585,
        0.121, 0.169, -0.066, 0.057
    )
)

patch_b = product(
    main_boom,
    ramp(mul(ny, -1.0), 0.40, 0.92),
    repair_patch(
        ms, mh, 1.739, 0.018,
        0.271, 0.091, 0.035, 0.035
    )
)

patch_c = product(
    outer_boom,
    ramp(mul(ny, -1.0), 0.40, 0.92),
    repair_patch(
        os, oh, 2.501, 0.004,
        0.187, 0.079, -0.041, 0.027
    )
)

patches = product(
    union(patch_a, patch_b, patch_c),
    blue_paint, damage_allowed
)

brush_coord = combine(
    blend(mast_s, os, outer_boom),
    mul(py, 0.8),
    blend(pz, oh, outer_boom)
)

bristles = noise(
    vmul(brush_coord, (4.0, 12.0, 175.0)),
    1.2, 2.0, 0.63,
    "Roller and bristle marks"
)

repair_color = mix(
    patch_b,
    (0.026, 0.091, 0.149),
    (0.047, 0.131, 0.190)
)

repair_color = tint(
    repair_color,
    add(0.855, mul(bristles, 0.29))
)

color = mix(mul(patches, 0.77), color, repair_color)


# ----------------------------------------------------------------------
# Quiet weld relief and selective rubbing.
# ----------------------------------------------------------------------

phase = sum_fields(
    mul(px, -0.87),
    mul(py, 0.93),
    mul(pz, 1.17),
    mul(sub(pitting, 0.5), 0.004)
)

weld_wave = add(
    0.5,
    mul(sine(mul(phase, TAU / 0.0092)), 0.5)
)

weld_profile = inv(ramp(
    edge_distance, 0.0006, 0.0072
))

plate_weld = product(
    weld_allowed, weld_profile, blue_paint
)

mast_weld = product(
    mast,
    near(
        add(pz, mul(sub(mottle, 0.5), 0.0024)),
        0.900, 0.0012, 0.0048
    )
)

knee_phase = add(mast_angle, PI * 0.5)
knee_position = absolute(sine(mul(knee_phase, 5.0)))

knee_line = product(
    inv(ramp(knee_position, 0.026, 0.102)),
    inv(product(
        ramp(mast_x, 0.265, 0.370),
        inv(ramp(py, 0.080, 0.180))
    ))
)

knee_weld = product(
    mast, knee_line,
    interval(pz, 0.785, 1.062, 0.020),
    interval(mast_radius, 0.388, 0.448, 0.015)
)

weld = product(
    union(
        plate_weld,
        mul(mast_weld, 0.44),
        knee_weld
    ),
    damage_allowed
)

bead = mul(weld, add(0.59, mul(weld_wave, 0.41)))

weld_zone = maximum(
    product(
        weld_allowed,
        inv(ramp(edge_distance, 0.001, 0.027))
    ),
    knee_weld
)

rub_selection = ramp(
    add(mul(coat, 0.69), mul(corrosion_mass, 0.31)),
    0.504, 0.650
)

rub_break = ramp(
    add(mul(pitting, 0.60), mul(chips, 0.40)),
    0.359, 0.574
)

edge_rub = product(
    edge_band,
    rub_selection,
    rub_break,
    blue_paint,
    damage_allowed,
    inv(mast)
)

primer = mix(
    mottle,
    (0.087, 0.102, 0.103),
    (0.211, 0.212, 0.189)
)

rubbed_steel = mix(
    pitting,
    (0.071, 0.077, 0.076),
    (0.221, 0.224, 0.211)
)

color = mix(mul(edge_rub, 0.86), color, rubbed_steel)


# ----------------------------------------------------------------------
# Handling damage on the pedestal.
# ----------------------------------------------------------------------

scar_coord = add(
    mast_s,
    mul(sub(mottle, 0.5), 0.016)
)

scar_wander = sum_fields(
    mul(sub(pitting, 0.5), 0.015),
    mul(sub(grain, 0.5), 0.004),
    mul(sub(coat, 0.5), 0.026)
)


def gouge(centre, z, length, thickness, slope, bow):
    t = sub(scar_coord, centre)
    curve = add(mul(t, slope), mul(square(t), bow))

    d = absolute(add(
        sub(pz, z),
        add(curve, scar_wander)
    ))

    half_width = mul(
        thickness,
        add(0.32, mul(chips, 1.33))
    )

    across = inv(ramp(
        div(d, half_width), 0.64, 1.10
    ))

    along = inv(ramp(
        add(absolute(t), mul(sub(mottle, 0.5), 0.055)),
        length * 0.62, length
    ))

    return mul(across, along)


scrapes = union(
    gouge(-0.312, 1.078, 0.245, 0.0140, -0.084, 0.16),
    gouge(-0.252, 1.104, 0.165, 0.0051, -0.079, 0.09),
    gouge(-0.378, 1.314, 0.185, 0.0080, 0.153, -0.14),
    gouge(-0.167, 1.427, 0.106, 0.0160, -0.195, 0.08),
    gouge(-0.096, 1.454, 0.078, 0.0043, -0.161, 0.11),
    gouge(0.208, 1.186, 0.219, 0.0094, 0.052, 0.27),
    gouge(0.274, 1.217, 0.146, 0.0043, 0.072, 0.18),
    gouge(0.402, 1.519, 0.193, 0.0115, -0.151, -0.09),
    gouge(-0.698, 1.709, 0.150, 0.0068, 0.061, 0.24),
    gouge(0.797, 1.031, 0.171, 0.0090, 0.113, -0.12),
    gouge(-0.872, 1.257, 0.263, 0.0060, 0.035, 0.11),
    gouge(1.008, 1.601, 0.126, 0.0064, -0.119, 0.08),
    gouge(-1.083, 1.388, 0.173, 0.0085, 0.095, 0.10),
    gouge(1.101, 1.231, 0.115, 0.0053, -0.135, 0.08)
)

impact_zone = product(
    mast, vertical,
    interval(pz, 0.945, 1.845, 0.035)
)

impact_break = ramp(
    add(mul(chips, 0.60), mul(grain, 0.40)),
    0.316, 0.510
)

scrapes = product(scrapes, impact_zone, impact_break)

scrape_steel = product(
    scrapes,
    ramp(add(mul(pitting, 0.67), mul(mottle, 0.33)),
         0.408, 0.601)
)

color = mix(scrapes, color, primer)
color = mix(scrape_steel, color, rubbed_steel)


# ----------------------------------------------------------------------
# Connected corrosion colonies with irregular flaking boundaries.
# ----------------------------------------------------------------------

# Each footprint is located at a physical water trap, damaged plate
# end, fitting, or impact site. Different length scales break its outline.
broad_jitter = add(
    mul(sub(corrosion_mass, 0.5), 0.95),
    mul(sub(mottle, 0.5), 0.78)
)

fine_jitter = add(
    mul(sub(flake_field, 0.5), 0.59),
    mul(sub(chips, 0.5), 0.32)
)

fracture_jitter = add(broad_jitter, fine_jitter)


def colony_field(a, b, sites):
    fields = []

    for x, y, rx, ry in sites:
        d = ellipse_distance(a, b, x, y, rx, ry)
        fields.append(sub(1.0, d))

    return union(*fields)


main_colonies = colony_field(ms, mh, [
    (0.234, -0.111, 0.158, 0.043),
    (0.325, -0.076, 0.070, 0.019),
    (0.143, 0.067, 0.056, 0.027),
    (0.862, -0.126, 0.052, 0.020),
    (2.052, 0.119, 0.077, 0.017),
    (2.823, -0.124, 0.101, 0.028),
    (3.086, -0.081, 0.043, 0.023)
])

outer_colonies = colony_field(os, oh, [
    (1.074, -0.141, 0.117, 0.038),
    (1.177, -0.122, 0.067, 0.024),
    (1.575, -0.139, 0.030, 0.015),
    (2.354, -0.120, 0.092, 0.024),
    (2.614, -0.097, 0.166, 0.041),
    (2.760, -0.059, 0.064, 0.025),
    (2.438, 0.104, 0.048, 0.013)
])

fork_colonies = colony_field(os, oh, [
    (0.054, -0.143, 0.087, 0.034),
    (0.348, -0.190, 0.125, 0.036),
    (0.914, -0.158, 0.102, 0.032),
    (1.070, 0.028, 0.032, 0.061)
])

mast_colonies = colony_field(mast_s, pz, [
    (-0.368, 2.128, 0.086, 0.035),
    (-0.157, 2.135, 0.045, 0.026),
    (0.050, 2.132, 0.057, 0.028),
    (0.468, 2.136, 0.104, 0.034),
    (-0.785, 2.131, 0.064, 0.031),
    (0.888, 2.130, 0.051, 0.030),
    (0.012, 2.010, 0.024, 0.020),
    (0.138, 1.815, 0.026, 0.016),
    (-0.028, 1.350, 0.030, 0.022),
    (-0.279, 0.853, 0.117, 0.069),
    (-0.587, 0.837, 0.072, 0.081),
    (0.254, 0.866, 0.134, 0.069),
    (0.934, 0.842, 0.086, 0.056),
    (-1.092, 0.847, 0.093, 0.061)
])

box_colonies = colony_field(px, pz, [
    (0.276, 1.112, 0.056, 0.049),
    (0.342, 1.092, 0.073, 0.027),
    (0.601, 1.117, 0.049, 0.068),
    (0.618, 1.752, 0.027, 0.036),
    (0.421, 1.794, 0.048, 0.013),
    (0.300, 1.793, 0.022, 0.014)
])

door_colonies = colony_field(py, pz, [
    (-0.172, 1.132, 0.046, 0.047),
    (-0.103, 1.109, 0.088, 0.026),
    (0.041, 1.112, 0.037, 0.019),
    (0.268, 1.123, 0.072, 0.033),
    (0.304, 1.185, 0.025, 0.060),
    (0.307, 1.647, 0.021, 0.027),
    (-0.189, 1.687, 0.015, 0.032),
    (-0.160, 1.473, 0.021, 0.018)
])

pin_distances = []
pin_grime_masks = []
pin_rust_fields = []

for centre, radius in (
    (ROOT, 0.107),
    (A, 0.075),
    (ELBOW, 0.147),
    (B, 0.070),
    (C, 0.066),
    (D, 0.060),
    (HEAD, 0.049)
):
    d = distance2(px, pz, centre.x, centre.z)
    pin_distances.append(d)

    pin_grime_masks.append(
        ring_mask(d, radius * 0.99, radius * 0.105, radius * 0.50)
    )

    radial = div(
        absolute(sub(d, radius * 1.10)),
        max(0.012, radius * 0.36)
    )

    lower = inv(ramp(
        pz, centre.z - radius * 0.4,
        centre.z + radius * 0.75
    ))

    pin_rust_fields.append(
        sub(
            add(0.37, mul(lower, 0.64)),
            radial
        )
    )

pin_envelope = union(*pin_rust_fields)

# Rust at the actual knees and anchor washers.
stud_across = mul(
    absolute(sine(mul(mast_angle, 5.0))), 0.1016
)

stud_distance = root(add(
    square(sub(mast_radius, 0.508)),
    square(stud_across)
))

base_top = product(
    mast,
    interval(pz, 0.755, 0.800, 0.012),
    ramp(nz, 0.28, 0.90)
)

anchor_stain = product(
    base_top,
    inv(ramp(
        add(
            stud_distance,
            mul(sub(mottle, 0.5), 0.042)
        ),
        0.043, 0.091
    )),
    add(0.38, mul(coat, 0.76))
)

gusset_source = maximum(
    product(
        gusset,
        inv(ramp(pz, 0.806, 0.984))
    ),
    product(
        mast,
        knee_line,
        interval(pz, 0.773, 1.046, 0.024)
    )
)

foot_pockets = product(
    maximum(mast, gusset),
    inv(ramp(pz, 0.790, 0.991)),
    ramp(
        add(mul(corrosion_mass, 0.72), mul(coat, 0.28)),
        0.464, 0.634
    )
)

# Signed footprint fields are gated before being combined.
def signed_region(field, mask):
    return blend(-3.0, field, mask)


colony = union(
    signed_region(main_colonies, main_boom),
    signed_region(outer_colonies, outer_boom),
    signed_region(fork_colonies, region_mask(FORK)),
    signed_region(mast_colonies, mast),
    signed_region(box_colonies, cabinet),
    signed_region(door_colonies, door),
    signed_region(
        pin_envelope,
        union(cheeks, booms, region_mask(TURRET))
    ),
    signed_region(
        sub(mul(gusset_source, 1.45), 0.86),
        union(mast, gusset)
    ),
    signed_region(
        sub(mul(foot_pockets, 1.55), 0.88),
        union(mast, gusset)
    ),
    signed_region(
        sub(mul(anchor_stain, 1.35), 0.85),
        base_top
    )
)

# A small secondary population is permitted only in broad, connected
# moisture traps. The entire edge never receives a rust threshold.
sheltered_edges = product(
    maximum(weld_zone, edge_broad),
    blue_paint,
    inv(mast),
    ramp(corrosion_mass, 0.585, 0.710),
    ramp(coat, 0.458, 0.625)
)

secondary_colony = sub(mul(sheltered_edges, 1.25), 0.94)

colony = maximum(colony, secondary_colony)

colony_depth = sum_fields(
    colony,
    fracture_jitter,
    mul(sub(grain, 0.5), 0.125)
)

colony_gate = product(
    blue_paint,
    damage_allowed,
    ramp(colony, -0.67, -0.21)
)

oxide_footprint = product(
    colony_gate,
    ramp(colony_depth, -0.036, 0.026)
)

oxide_core_mask = product(
    colony_gate,
    ramp(colony_depth, 0.084, 0.176)
)

orange_margin = maximum(
    0.0,
    sub(oxide_footprint, oxide_core_mask)
)

lifted_paint = product(
    colony_gate,
    near(colony_depth, -0.060, 0.025, 0.074),
    add(0.46, mul(chips, 0.72))
)

blisters = product(
    colony_gate,
    interval(colony_depth, -0.273, 0.052, 0.082),
    ramp(
        add(mul(pitting, 0.47), mul(flake_field, 0.53)),
        0.412, 0.660
    )
)

flake_steel = product(
    oxide_core_mask,
    ramp(
        add(mul(flake_field, 0.59), mul(chips, 0.41)),
        0.564, 0.699
    )
)

oxide_core = mix(
    flake_field,
    (0.016, 0.006, 0.0025),
    (0.095, 0.029, 0.008)
)

oxide_core = tint(
    oxide_core, add(0.64, mul(pitting, 0.73))
)

oxide_edge = mix(
    chips,
    (0.136, 0.044, 0.009),
    (0.296, 0.094, 0.015)
)

color = mix(mul(lifted_paint, 0.46), color, primer)
color = mix(oxide_footprint, color, oxide_core)
color = mix(mul(orange_margin, 0.88), color, oxide_edge)
color = mix(mul(flake_steel, 0.74), color, rubbed_steel)

# Unpainted hardware corrodes in irregular patches.
bare_field = sum_fields(
    mul(corrosion_mass, 0.37),
    mul(flake_field, 0.36),
    mul(pitting, 0.27)
)

bare_oxide = product(
    inv(coating), oxidation,
    ramp(bare_field, 0.455, 0.627)
)

crimp_oxide = product(
    crimp,
    ramp(
        add(mul(flake_field, 0.58), mul(mottle, 0.42)),
        0.377, 0.593
    )
)

anchor_oxide = product(
    fasteners,
    inv(ramp(pz, 0.875, 1.050)),
    ramp(bare_field, 0.327, 0.603)
)

metal_oxide = sat(sum_fields(
    mul(bare_oxide, 0.73),
    mul(crimp_oxide, 0.82),
    mul(anchor_oxide, 0.64)
))

color = mix(
    metal_oxide,
    color,
    mix(
        pitting,
        (0.033, 0.012, 0.004),
        (0.150, 0.050, 0.012)
    )
)

color = mix(
    mul(anchor_stain, 0.46),
    color,
    mix(
        flake_field,
        (0.053, 0.022, 0.008),
        (0.132, 0.050, 0.014)
    )
)


# ----------------------------------------------------------------------
# Fading gravity-driven iron runoff.
# ----------------------------------------------------------------------

def tear(horizontal, source, height, length, width, drift,
         bend=1.0, softness=1.0):
    drop = sub(height, pz)
    t = div(drop, length)
    t_clip = sat(t)

    wander = product(
        warp,
        ramp(drop, -0.002, min(length * 0.40, 0.095)),
        bend
    )

    path = sum_fields(
        sub(horizontal, source),
        wander,
        mul(drop, drift),
        mul(
            product(t_clip, inv(t_clip)),
            drift * length * 1.7
        )
    )

    taper = add(0.115, mul(inv(t_clip), 0.885))

    w = product(
        width, taper,
        add(0.61, mul(run, 0.72))
    )

    core = inv(ramp(
        div(absolute(path), w),
        0.025, 1.12 * softness
    ))

    diffuse = inv(ramp(
        div(absolute(path), w),
        0.22, 2.70 * softness
    ))

    tail = product(
        ramp(drop, -0.006, 0.009),
        inv(ramp(t, 0.44, 1.0)),
        inv(mul(t_clip, 0.38)),
        add(0.65, mul(thread, 0.49))
    )

    return product(
        add(mul(core, 0.71), mul(diffuse, 0.29)),
        tail
    )


mast_tears = union(
    tear(mast_s, -0.363, 2.123, 0.764, 0.0105, 0.009, 1.20),
    tear(mast_s, -0.390, 2.114, 0.371, 0.0051, -0.007, 0.75),
    tear(mast_s, -0.341, 2.118, 0.201, 0.0043, 0.014, 0.65),
    tear(mast_s, -0.156, 2.123, 0.456, 0.0064, -0.012, 1.10),
    tear(mast_s, 0.052, 2.119, 0.617, 0.0091, 0.014, 1.15),
    tear(mast_s, 0.073, 2.113, 0.253, 0.0040, -0.004, 0.81),
    tear(mast_s, 0.465, 2.124, 0.820, 0.0108, -0.013, 1.34),
    tear(mast_s, 0.494, 2.118, 0.493, 0.0057, 0.009, 0.86),
    tear(mast_s, -0.786, 2.119, 0.538, 0.0082, -0.012, 1.23),
    tear(mast_s, 0.887, 2.120, 0.702, 0.0066, 0.008, 1.04),
    tear(mast_s, 0.012, 2.000, 0.344, 0.0063, 0.010, 0.86),
    tear(mast_s, 0.135, 1.805, 0.291, 0.0068, -0.016, 0.96),
    tear(mast_s, -0.027, 1.339, 0.239, 0.0056, 0.013, 0.68)
)

mast_tears = product(mast_tears, mast, vertical)

box_tears = product(
    union(
        tear(px, 0.300, 1.786, 0.283, 0.0061, -0.011),
        tear(px, 0.424, 1.784, 0.193, 0.0048, 0.015),
        tear(px, 0.616, 1.755, 0.438, 0.0084, 0.012),
        tear(px, 0.602, 1.740, 0.221, 0.0039, -0.006),
        tear(px, 0.595, 1.140, 0.066, 0.0063, -0.012)
    ),
    cabinet, vertical
)

door_tears = product(
    union(
        tear(py, 0.302, 1.642, 0.286, 0.0068, 0.007),
        tear(py, -0.159, 1.461, 0.177, 0.0057, -0.019),
        tear(py, -0.188, 1.680, 0.332, 0.0062, 0.013),
        tear(py, 0.276, 1.149, 0.050, 0.0058, 0.005)
    ),
    door, ramp(nx, 0.50, 0.95), damage_allowed
)

pin_tears = product(
    union(
        tear(px, -0.159, 2.423, 0.148, 0.011, -0.022),
        tear(px, -0.134, 2.405, 0.091, 0.005, 0.013),
        tear(px, 0.083, 2.521, 0.185, 0.009, 0.018),
        tear(px, -1.403, 5.441, 0.221, 0.010, -0.024),
        tear(px, -1.375, 5.428, 0.115, 0.005, 0.018),
        tear(px, -0.779, 4.759, 0.130, 0.008, 0.018),
        tear(px, 0.568, 4.721, 0.119, 0.006, -0.019),
        tear(px, 1.343, 4.005, 0.106, 0.007, 0.008)
    ),
    union(cheeks, booms), vertical
)

boom_tears = product(
    union(
        tear(px, 0.837, 4.221, 0.110, 0.0070, 0.014),
        tear(px, 0.864, 4.209, 0.074, 0.0046, -0.011),
        tear(px, -0.527, 4.894, 0.123, 0.0054, 0.013),
        tear(px, -0.143, 2.757, 0.174, 0.0080, -0.009)
    ),
    booms, vertical, damage_allowed
)

iron_runs = sat(sum_fields(
    mul(mast_tears, 0.69),
    mul(box_tears, 0.62),
    mul(door_tears, 0.65),
    mul(pin_tears, 0.73),
    mul(boom_tears, 0.59)
))

run_color = mix(
    thread,
    (0.060, 0.024, 0.009),
    (0.147, 0.059, 0.018)
)

color = mix(iron_runs, color, run_color)


# ----------------------------------------------------------------------
# Cabinet handling wear, recessed old screw plugs and panel damage.
# ----------------------------------------------------------------------

door_face = product(door, ramp(nx, 0.73, 0.97))
box_front = product(cabinet, ramp(mul(ny, -1.0), 0.68, 0.98))

latch_distance = distance2(py, pz, -0.150, 1.475)

hand_grime = product(
    door_face,
    union(
        ellipse(py, pz, -0.151, 1.443, 0.074, 0.117, 0.31),
        ellipse(py, pz, -0.187, 1.503, 0.044, 0.087, 0.36)
    ),
    ramp(
        add(mul(mottle, 0.52), mul(pitting, 0.48)),
        0.236, 0.621
    ),
    damage_allowed
)

latch_rub = product(
    door_face,
    union(
        ring_mask(latch_distance, 0.032, 0.003, 0.009),
        product(
            ring_mask(latch_distance, 0.080, 0.0024, 0.006),
            inv(ramp(pz, 1.457, 1.480))
        ),
        ellipse(py, pz, -0.190, 1.440, 0.012, 0.066, 0.36)
    ),
    ramp(pitting, 0.308, 0.582),
    damage_allowed
)

door_edge_rub = product(
    door,
    edge_band,
    ramp(
        add(mul(coat, 0.56), mul(mottle, 0.44)),
        0.441, 0.615
    ),
    union(
        inv(ramp(py, -0.189, -0.130)),
        inv(ramp(pz, 1.129, 1.240)),
        mul(ramp(pz, 1.721, 1.790), 0.50)
    )
)

hardware_polish = product(
    latch,
    ramp(
        add(mul(grain, 0.49), mul(mottle, 0.51)),
        0.344, 0.641
    ),
    add(0.49, mul(ramp(nx, 0.2, 0.9), 0.51))
)

color = mix(
    mul(hand_grime, 0.70),
    color, (0.025, 0.032, 0.028)
)

color = mix(
    maximum(latch_rub, door_edge_rub),
    color, rubbed_steel
)

color = mix(
    hardware_polish,
    color,
    mix(
        grain,
        (0.178, 0.188, 0.176),
        (0.371, 0.376, 0.349)
    )
)

# Shallow sheet-metal deformation, retained in the normal channel.
dent_y = add(
    py,
    mul(sub(pz, 1.242), 0.33)
)

dent_distance = ellipse_distance(
    dent_y, pz, 0.155, 1.242, 0.061, 0.035
)

dent_bowl = product(
    door_face,
    square(inv(ramp(dent_distance, 0.08, 1.10))),
    damage_allowed
)

dent_lip = product(
    door_face,
    near(dent_distance, 0.94, 0.064, 0.21),
    damage_allowed
)

side_dent = product(
    box_front,
    ellipse(px, pz, 0.557, 1.221, 0.037, 0.026, 0.43)
)

color = tint(
    color,
    inv(mul(maximum(dent_bowl, side_dent), 0.092))
)


def panel_scratch(a, b, x, y, length, width, slope):
    t = sub(a, x)

    d = absolute(sum_fields(
        sub(b, y),
        mul(t, slope),
        mul(sub(chips, 0.5), 0.0046)
    ))

    return product(
        inv(ramp(d, width * 0.33, width)),
        inv(ramp(absolute(t), length * 0.62, length)),
        ramp(grain, 0.236, 0.487)
    )


low_scratches = product(
    door_face,
    union(
        panel_scratch(py, pz, 0.031, 1.218, 0.074, 0.0027, 0.146),
        panel_scratch(py, pz, 0.062, 1.230, 0.050, 0.0016, 0.191),
        panel_scratch(py, pz, 0.024, 1.197, 0.047, 0.0032, 0.082),
        panel_scratch(py, pz, 0.084, 1.210, 0.039, 0.0019, 0.221),
        panel_scratch(py, pz, 0.011, 1.249, 0.031, 0.0012, -0.172)
    )
)

side_scratches = product(
    box_front,
    union(
        panel_scratch(px, pz, 0.536, 1.200, 0.057, 0.0024, -0.190),
        panel_scratch(px, pz, 0.545, 1.190, 0.045, 0.0015, -0.158),
        panel_scratch(px, pz, 0.521, 1.221, 0.037, 0.0017, -0.108)
    )
)

box_scratches = maximum(low_scratches, side_scratches)

color = mix(
    box_scratches,
    color,
    mix(chips, primer, rubbed_steel)
)

plug_discs = []
plug_lips = []
plug_stains = []

for y, z, radius in (
    (-0.115, 1.696, 0.0068),
    (0.217, 1.691, 0.0062)
):
    d = distance2(py, pz, y, z)

    plug_discs.append(inv(ramp(d, radius * 0.76, radius)))
    plug_lips.append(
        ring_mask(d, radius, 0.0007, 0.0015)
    )

    plug_stains.append(
        product(
            inv(ramp(d, radius * 1.1, radius * 2.9)),
            ramp(pitting, 0.352, 0.651)
        )
    )

plug_disc = product(door_face, union(*plug_discs))
plug_lip = product(door_face, union(*plug_lips))
plug_stain = product(door_face, union(*plug_stains))

color = mix(
    mul(plug_stain, 0.56),
    color, (0.068, 0.031, 0.014)
)

color = mix(
    plug_disc,
    color, (0.061, 0.111, 0.149)
)

color = mix(
    mul(plug_lip, 0.84),
    color, (0.052, 0.048, 0.039)
)


# ----------------------------------------------------------------------
# Damp flange, accumulated salt, puddle marks and algae.
# ----------------------------------------------------------------------

low_base = product(
    foundation,
    inv(ramp(pz, 0.794, 1.081))
)

foot_corner = product(
    low_base,
    union(
        inv(ramp(
            absolute(sub(mast_radius, 0.426)),
            0.004, 0.084
        )),
        product(
            knee_line,
            interval(mast_radius, 0.400, 0.550, 0.016)
        ),
        mul(gusset, 0.78),
        anchor_stain
    )
)

base_dirt = product(
    maximum(mul(low_base, 0.44), foot_corner),
    ramp(
        add(mul(macro, 0.35), mul(mottle, 0.65)),
        0.242, 0.630
    )
)

green_growth = product(
    maximum(
        mul(foot_corner, 0.92),
        product(gusset, inv(ramp(pz, 0.831, 1.036)))
    ),
    ramp(
        sum_fields(
            mul(coat, 0.37),
            mul(mottle, 0.41),
            mul(pitting, 0.22)
        ),
        0.395, 0.629
    ),
    add(0.64, mul(inv(sun), 0.34))
)

dirt_color = mix(
    mottle,
    (0.010, 0.018, 0.012),
    (0.057, 0.074, 0.046)
)

color = mix(mul(base_dirt, 0.77), color, dirt_color)

color = mix(
    mul(green_growth, 0.85),
    color,
    mix(
        pitting,
        (0.013, 0.027, 0.012),
        (0.062, 0.087, 0.035)
    )
)

puddle_shape = union(
    sub(1.0, ellipse_distance(
        px, py, -0.239, -0.460, 0.123, 0.060
    )),
    sub(1.0, ellipse_distance(
        px, py, 0.153, -0.415, 0.095, 0.062
    )),
    sub(1.0, ellipse_distance(
        px, py, -0.515, 0.085, 0.066, 0.113
    )),
    sub(1.0, ellipse_distance(
        px, py, 0.162, 0.405, 0.127, 0.067
    ))
)

puddle_shape = add(
    puddle_shape,
    add(
        mul(sub(mottle, 0.5), 0.64),
        mul(sub(pitting, 0.5), 0.23)
    )
)

puddle = product(
    base_top,
    ramp(puddle_shape, -0.063, 0.093)
)

tide_mark = product(
    base_top,
    near(puddle_shape, -0.014, 0.022, 0.074),
    ramp(grain, 0.248, 0.631)
)

color = tint(color, inv(mul(puddle, 0.39)))

color = mix(
    mul(tide_mark, 0.48),
    color, (0.169, 0.173, 0.132)
)

salt_field = sum_fields(
    mul(grain, 0.29),
    mul(pitting, 0.26),
    mul(wide_run, 0.25),
    mul(mottle, 0.20)
)

salt_mask = product(
    ramp(salt_field, 0.526, 0.661),
    sat(sum_fields(
        mul(foot_corner, 0.96),
        mul(low_base, 0.46),
        mul(weld_zone, 0.21),
        mul(sun, 0.19),
        mul(vertical, 0.052),
        mul(tide_mark, 0.35)
    )),
    maximum(blue_paint, mul(oxidation, 0.51)),
    damage_allowed
)

salt_color = mix(
    grain,
    (0.235, 0.264, 0.249),
    (0.515, 0.533, 0.493)
)

color = mix(mul(salt_mask, 0.73), color, salt_color)


# ----------------------------------------------------------------------
# Black grease, hydraulic seepage and trapped dust.
# ----------------------------------------------------------------------

pin_ring = product(
    union(*pin_grime_masks),
    union(cheeks, pins, booms, rams, region_mask(HEAD_GEAR)),
    add(0.60, mul(mottle, 0.68))
)

pin_face_grime = product(
    pins,
    ramp(
        add(mul(mottle, 0.56), mul(flake_field, 0.44)),
        0.320, 0.624
    )
)

gear_gap = product(
    bearing,
    near(pz, 2.221, 0.012, 0.019)
)

gear_dust = product(
    bearing,
    near(pz, 2.219, 0.024, 0.048),
    ramp(mottle, 0.282, 0.673)
)

grease = sat(sum_fields(
    mul(gear_gap, 0.99),
    mul(gear_dust, 0.53),
    mul(pin_ring, 0.95),
    mul(pin_face_grime, 0.43)
))

grease_color = mix(
    grain,
    (0.0020, 0.0030, 0.0030),
    (0.012, 0.013, 0.010)
)

color = mix(mul(grease, 0.92), color, grease_color)

# The gland masks follow the actual cylinder axes.
lift_gland = product(
    rams,
    interval(lift_s, 1.379, 1.556, 0.037),
    inv(ramp(pz, 4.328, 4.660))
)

fold_gland = product(
    rams,
    interval(fold_s, 1.013, 1.189, 0.039),
    ramp(pz, 4.812, 5.061)
)

gland_zone = union(lift_gland, fold_gland, gland)

gland_oil = product(
    gland_zone,
    add(0.55, mul(inv(sun), 0.45)),
    add(0.60, mul(run, 0.60))
)

lift_weeping = product(
    rams, black_barrel,
    interval(lift_s, 0.976, 1.514, 0.066),
    inv(ramp(pz, 4.358, 4.725)),
    ramp(
        add(mul(run, 0.48), mul(wide_run, 0.52)),
        0.370, 0.603
    ),
    add(0.39, mul(inv(sun), 0.61))
)

fold_weeping = product(
    rams, black_barrel,
    interval(fold_s, 0.714, 1.141, 0.070),
    ramp(pz, 4.799, 5.052),
    ramp(run, 0.361, 0.625)
)

valve_drips = []

for i in range(4):
    source = 0.329 + 0.081 * i

    valve_drips.append(
        tear(
            px, source, 1.464 - i * 0.005,
            (0.297, 0.385, 0.256, 0.337)[i],
            (0.014, 0.021, 0.011, 0.018)[i],
            (0.013, -0.016, 0.004, -0.009)[i],
            (0.75, 1.12, 0.71, 0.94)[i]
        )
    )

valve_oil = product(
    union(*valve_drips),
    union(controls, cabinet, plumbing),
    ramp(mul(py, -1.0), 0.112, 0.253)
)

wet_apron = product(
    cabinet,
    interval(px, 0.286, 0.611, 0.045),
    interval(pz, 1.092, 1.349, 0.028),
    ramp(mul(py, -1.0), 0.160, 0.204),
    ramp(
        add(mul(run, 0.53), mul(wide_run, 0.47)),
        0.275, 0.589
    )
)

control_grime = product(
    controls,
    inv(ramp(pz, 1.432, 1.529)),
    add(0.36, mul(mottle, 0.72))
)

mast_oil_run = product(
    mast, vertical,
    tear(
        mast_s, 0.156, 2.136,
        1.064, 0.017, -0.021, 1.40, 1.15
    )
)

mast_oil_halo = product(
    mast, vertical,
    tear(
        mast_s, 0.156, 2.136,
        0.912, 0.035, -0.018, 1.22, 1.38
    ),
    ramp(wide_run, 0.284, 0.606)
)

ram_pass = add(
    sub(px, A.x),
    mul(sub(pz, A.z), -LU.x / LU.z)
)

under_ram = product(
    union(mast, bearing, region_mask(TURRET)),
    interval(pz, 1.870, 2.615, 0.086),
    inv(ramp(absolute(ram_pass), 0.071, 0.251)),
    ramp(mul(py, -1.0), 0.008, 0.250),
    ramp(wide_run, 0.256, 0.596)
)

oil = sat(sum_fields(
    mul(gland_oil, 0.94),
    mul(lift_weeping, 0.74),
    mul(fold_weeping, 0.65),
    mul(valve_oil, 0.94),
    mul(wet_apron, 0.85),
    mul(control_grime, 0.68),
    mul(mast_oil_run, 0.98),
    mul(mast_oil_halo, 0.48),
    mul(under_ram, 0.46)
))

oil = product(
    oil, damage_allowed,
    inv(mul(chrome, 0.84))
)

oil_color = mix(
    wide_run,
    (0.0035, 0.0050, 0.0040),
    (0.021, 0.021, 0.013)
)

color = mix(mul(oil, 0.88), color, oil_color)

oily_dust = product(
    maximum(oil, mul(grease, 0.84)),
    ramp(
        add(mul(grain, 0.54), mul(thread, 0.46)),
        0.469, 0.656
    )
)

color = mix(
    mul(oily_dust, 0.53),
    color, (0.077, 0.068, 0.047)
)


# ----------------------------------------------------------------------
# Gull residue on horizontal exposed surfaces.
# ----------------------------------------------------------------------

def dropping(x, y, rx, ry):
    jitter_x = mul(sub(chips, 0.5), 0.009)
    jitter_y = mul(sub(pitting, 0.5), 0.012)

    return ellipse(
        add(px, jitter_x), add(py, jitter_y),
        x, y, rx, ry, 0.19
    )


box_droppings = product(
    cabinet,
    interval(pz, 1.775, 1.830, 0.020),
    ramp(nz, 0.31, 0.82),
    union(
        dropping(0.376, -0.104, 0.031, 0.020),
        dropping(0.397, -0.120, 0.016, 0.011),
        dropping(0.353, -0.084, 0.009, 0.007),
        dropping(0.414, -0.088, 0.006, 0.005),
        dropping(0.555, 0.153, 0.018, 0.027),
        dropping(0.566, 0.135, 0.008, 0.014)
    )
)

elbow_droppings = product(
    union(booms, cheeks),
    interval(pz, 5.420, 5.865, 0.030),
    ramp(nz, 0.22, 0.78),
    union(
        dropping(-1.330, -0.114, 0.049, 0.031),
        dropping(-1.299, -0.123, 0.021, 0.012),
        dropping(-1.360, -0.087, 0.011, 0.014),
        dropping(-1.159, 0.075, 0.038, 0.024),
        dropping(-1.180, 0.094, 0.014, 0.011)
    )
)

flange_droppings = product(
    base_top,
    union(
        dropping(-0.193, -0.487, 0.026, 0.018),
        dropping(-0.210, -0.478, 0.015, 0.012),
        dropping(-0.170, -0.502, 0.009, 0.006),
        dropping(-0.222, -0.505, 0.006, 0.005),
        dropping(0.319, 0.285, 0.020, 0.030),
        dropping(0.335, 0.305, 0.009, 0.011),
        dropping(-0.533, -0.118, 0.012, 0.016)
    )
)

gull = union(
    box_droppings, elbow_droppings, flange_droppings
)

gull_color = mix(
    ramp(pitting, 0.298, 0.676),
    (0.196, 0.184, 0.126),
    (0.640, 0.635, 0.551)
)

color = mix(mul(gull, 0.91), color, gull_color)


# ----------------------------------------------------------------------
# Material-scale scratches and brush grain.
# ----------------------------------------------------------------------

scratch_coord = combine(
    blend(px, ms, main_boom),
    py,
    blend(pz, mh, main_boom)
)

scratch_coord2 = combine(
    blend(px, os, outer_boom),
    py,
    blend(pz, oh, outer_boom)
)

scratch_a = noise(
    vmul(scratch_coord, (5.0, 68.0, 282.0)),
    1.0, 2.0, 0.62,
    "Long handling scratches"
)

scratch_b = noise(
    vmul(scratch_coord2, (12.0, 153.0, 344.0)),
    1.0, 1.8, 0.63,
    "Fine cross scratches"
)

scratch_mask = product(
    maximum(
        ramp(scratch_a, 0.665, 0.739),
        mul(ramp(scratch_b, 0.681, 0.753), 0.68)
    ),
    ramp(mottle, 0.315, 0.628),
    maximum(
        edge_broad,
        add(0.16, mul(impact_zone, 0.53))
    ),
    oxidation, damage_allowed
)

color = mix(
    mul(scratch_mask, 0.54),
    color, (0.240, 0.244, 0.228)
)


# ----------------------------------------------------------------------
# Aged hydraulic rubber and rusty swaged steel.
# ----------------------------------------------------------------------

hose_coord = combine(
    mul(theta, 3.0),
    mul(arclength, 74.0),
    mul(radial_sine, 1.4)
)

cover_breakup = noise(
    hose_coord, 1.0, 2.7, 0.68,
    "Fatigue cracking in old rubber"
)

cover_age = noise(
    vmul(pos, (13.0, 13.0, 8.0)),
    1.0, 2.8, 0.62,
    "Weathered hose sections"
)

cover_cracks = product(
    old_hose,
    round_side,
    inv(ramp(
        absolute(sub(cover_breakup, 0.483)),
        0.004, 0.028
    )),
    ramp(cover_age, 0.464, 0.651),
    ramp(chips, 0.290, 0.548)
)

hose_chalk = product(
    rubber,
    inv(new_hose),
    ramp(
        add(mul(cover_age, 0.61), mul(mottle, 0.39)),
        0.298, 0.636
    )
)

hose_color = mix(
    grain,
    (0.010, 0.013, 0.014),
    (0.025, 0.029, 0.029)
)

hose_color = mix(
    mul(hose_chalk, 0.68),
    hose_color, (0.038, 0.042, 0.041)
)

hose_color = mix(
    new_hose,
    hose_color,
    mix(
        grain,
        (0.0054, 0.0075, 0.0081),
        (0.012, 0.015, 0.016)
    )
)

hose_color = mix(
    mul(cover_cracks, 0.88),
    hose_color, (0.0027, 0.0032, 0.0032)
)

hose_color = mix(
    mul(oil, 0.68), hose_color, oil_color
)

color = mix(rubber, color, hose_color)

crimp_ridges = product(
    crimp,
    round_side,
    add(0.5, mul(
        sine(mul(arclength, TAU / 0.0057)), 0.5
    ))
)

color = tint(
    color, inv(mul(crimp_ridges, 0.125))
)


# ----------------------------------------------------------------------
# Cast yellow weight with scraped steel, impact dents and grease.
# ----------------------------------------------------------------------

ball_end = maximum(
    inv(ramp(pz, 2.606, 2.646)),
    ramp(pz, 2.704, 2.739)
)

cast_field = sum_fields(
    mul(pitting, 0.45),
    mul(chips, 0.35),
    mul(grain, 0.20)
)

ball_angle = op(
    'ARCTAN2',
    sub(px, 1.460),
    sub(0.050, py)
)

ball_s = mul(ball_angle, 0.059)

ball_damage_field = colony_field(ball_s, pz, [
    (-0.044, 2.623, 0.030, 0.014),
    (0.018, 2.611, 0.026, 0.011),
    (0.060, 2.665, 0.016, 0.009),
    (-0.082, 2.684, 0.022, 0.010),
    (0.104, 2.701, 0.019, 0.012),
    (-0.114, 2.637, 0.029, 0.017),
    (0.147, 2.650, 0.013, 0.021),
    (-0.009, 2.718, 0.020, 0.008)
])

ball_damage_field = add(
    ball_damage_field,
    add(
        mul(sub(chips, 0.5), 0.91),
        mul(sub(grain, 0.5), 0.46)
    )
)

ball_scrape = product(
    yellow,
    ramp(ball_damage_field, -0.105, 0.050)
)

ball_dents = product(
    yellow,
    union(
        ellipse(ball_s, pz, -0.032, 2.648, 0.012, 0.009, 0.45),
        ellipse(ball_s, pz, 0.061, 2.664, 0.010, 0.008, 0.41),
        ellipse(ball_s, pz, -0.097, 2.687, 0.008, 0.011, 0.47),
        ellipse(ball_s, pz, 0.121, 2.646, 0.014, 0.012, 0.43)
    )
)

cast_chips = product(
    yellow,
    ramp(
        add(cast_field, mul(ball_end, 0.105)),
        0.583, 0.693
    )
)

cast_grease = product(
    yellow, ball_end,
    ramp(wide_run, 0.306, 0.686)
)

yellow_color = mix(
    coat,
    (0.365, 0.228, 0.010),
    (0.641, 0.441, 0.035)
)

yellow_color = tint(
    yellow_color,
    add(0.806, mul(grain, 0.320))
)

color = mix(yellow, color, yellow_color)

color = mix(
    maximum(ball_scrape, cast_chips),
    color,
    mix(
        pitting,
        (0.065, 0.067, 0.061),
        (0.241, 0.245, 0.225)
    )
)

ball_oxide = product(
    maximum(ball_scrape, cast_chips),
    ramp(
        add(mul(mottle, 0.58), mul(chips, 0.42)),
        0.402, 0.614
    )
)

color = mix(
    ball_oxide, color,
    mix(
        pitting,
        (0.033, 0.017, 0.008),
        (0.143, 0.059, 0.012)
    )
)

color = mix(
    mul(cast_grease, 0.76),
    color, grease_color
)


# ----------------------------------------------------------------------
# Forged hook, polished load throat and spring gate.
# ----------------------------------------------------------------------

throat = product(
    hook, round_side,
    ramp(radial_sine, 0.10, 0.82),
    interval(pz, 2.351, 2.468, 0.031)
)

forge_color = mix(
    pitting,
    (0.025, 0.029, 0.031),
    (0.103, 0.105, 0.097)
)

forge_rust = product(
    hook, inv(throat),
    ramp(cast_field, 0.505, 0.683)
)

color = mix(hook, color, forge_color)
color = mix(mul(forge_rust, 0.78), color, oxide_core)

color = mix(
    throat, color,
    mix(
        grain,
        (0.204, 0.211, 0.202),
        (0.423, 0.438, 0.414)
    )
)

spring_polish = product(
    spring,
    ramp(grain, 0.316, 0.658)
)

color = mix(
    mul(spring_polish, 0.78),
    color, (0.344, 0.361, 0.348)
)


# ----------------------------------------------------------------------
# Six-strand wire rope with finer individual wire lay.
# ----------------------------------------------------------------------

lay = sub(theta, div(arclength, 0.157))
strand_phase = mul(lay, TAU * 6.0)

strand = add(
    0.5, mul(sine(strand_phase), 0.5)
)

strand_ridge = op(
    'POWER', maximum(strand, 0.0001), 0.47
)

wire_phase = add(
    mul(lay, TAU * 30.0),
    mul(arclength, TAU / 0.036)
)

wire_ridge = add(
    0.5, mul(sine(wire_phase), 0.5)
)

wire_valley = inv(ramp(strand, 0.035, 0.45))

wire_color = mix(
    strand_ridge,
    (0.015, 0.018, 0.017),
    (0.204, 0.210, 0.191)
)

wire_color = tint(
    wire_color,
    add(0.79, mul(wire_ridge, 0.26))
)

wire_oxide = product(
    wire,
    ramp(
        add(mul(pitting, 0.60), mul(mottle, 0.40)),
        0.464, 0.665
    )
)

color = mix(wire, color, wire_color)

color = mix(
    mul(wire_oxide, 0.73),
    color, (0.111, 0.049, 0.017)
)

color = mix(
    product(wire, wire_valley, 0.70),
    color, grease_color
)


# ----------------------------------------------------------------------
# Rubber grips, handled steel and polished piston rods.
# ----------------------------------------------------------------------

grip_wear = product(
    grip,
    ramp(
        add(mul(mottle, 0.49), mul(grain, 0.51)),
        0.330, 0.661
    ),
    add(0.55, mul(sunny_side, 0.45))
)

grip_color = mix(
    grain,
    (0.008, 0.011, 0.010),
    (0.029, 0.032, 0.028)
)

color = mix(grip, color, grip_color)

color = mix(
    mul(grip_wear, 0.87),
    color, (0.051, 0.055, 0.048)
)

handle_polish = product(
    handles,
    ramp(pz, 1.492, 1.569),
    add(0.70, mul(grain, 0.30))
)

color = mix(
    handle_polish,
    color, (0.392, 0.410, 0.401)
)

color = mix(
    mul(chrome, 0.93),
    color,
    mix(
        grain,
        (0.428, 0.469, 0.499),
        (0.645, 0.693, 0.711)
    )
)

tonal = add(
    0.909,
    mul(
        add(mul(grain, 0.68), mul(fine, 0.32)),
        0.177
    )
)

final_color = tint(color, tonal)


# ----------------------------------------------------------------------
# Metallic response.
# ----------------------------------------------------------------------

exposed_steel = union(
    edge_rub,
    scrape_steel,
    flake_steel,
    latch_rub,
    door_edge_rub,
    box_scratches
)

metallic = maximum(
    metal_base, mul(exposed_steel, 0.88)
)

metallic = maximum(
    metallic, mul(scratch_mask, 0.75)
)

metallic = mul(
    metallic,
    inv(mul(oxide_footprint, 0.93))
)

metallic = maximum(
    metallic, mul(flake_steel, 0.72)
)

metallic = mul(metallic, inv(mul(metal_oxide, 0.98)))
metallic = mul(metallic, inv(mul(iron_runs, 0.43)))
metallic = mul(metallic, inv(mul(salt_mask, 0.86)))
metallic = mul(metallic, inv(mul(gull, 0.97)))
metallic = mul(metallic, inv(mul(base_dirt, 0.75)))
metallic = mul(metallic, inv(mul(green_growth, 0.83)))
metallic = mul(metallic, inv(mul(oil, 0.58)))
metallic = mul(metallic, inv(mul(grease, 0.79)))
metallic = mul(metallic, inv(mul(hand_grime, 0.41)))

metallic = blend(metallic, 0.83, hardware_polish)
metallic = blend(metallic, 0.09, plug_disc)
metallic = blend(metallic, 0.045, yellow)
metallic = blend(metallic, 0.79, maximum(ball_scrape, cast_chips))
metallic = blend(metallic, 0.11, ball_oxide)
metallic = blend(metallic, 0.13, cast_grease)
metallic = blend(metallic, 0.88, hook)
metallic = blend(metallic, 0.19, forge_rust)
metallic = blend(metallic, 0.96, throat)
metallic = blend(metallic, 0.94, spring)
metallic = blend(metallic, 0.85, wire)
metallic = blend(metallic, 0.14, wire_oxide)
metallic = blend(metallic, 0.96, handle_polish)
metallic = blend(metallic, 0.985, chrome)

metallic = blend(
    metallic, 0.0, union(grip, rubber, seal)
)

metallic = sat(metallic)


# ----------------------------------------------------------------------
# Roughness response.
# ----------------------------------------------------------------------

roughness = sum_fields(
    rough_base,
    mul(sub(grain, 0.5), 0.18),
    mul(sub(mottle, 0.5), 0.17),
    mul(sub(macro, 0.5), 0.12),
    mul(chalk_amount, 0.19),
    mul(box_fade, 0.045),
    mul(oxide_footprint, 0.23),
    mul(metal_oxide, 0.25),
    mul(salt_mask, 0.22),
    mul(base_dirt, 0.095),
    mul(green_growth, 0.083)
)

roughness = sub(roughness, mul(patches, 0.067))
roughness = sub(roughness, mul(exposed_steel, 0.116))
roughness = sub(roughness, mul(scratch_mask, 0.107))
roughness = sub(roughness, mul(water_shadow, 0.133))

roughness = blend(
    roughness,
    add(0.315, mul(grain, 0.160)),
    puddle
)

roughness = blend(
    roughness,
    add(0.133, mul(grain, 0.105)), oil
)

roughness = blend(
    roughness,
    add(0.179, mul(pitting, 0.137)), grease
)

roughness = blend(roughness, 0.528, oily_dust)
roughness = blend(roughness, 0.791, gull)
roughness = blend(roughness, 0.392, hand_grime)
roughness = blend(roughness, 0.265, hardware_polish)
roughness = blend(roughness, 0.601, plug_disc)

roughness = blend(
    roughness,
    add(0.504, mul(grain, 0.178)), yellow
)

roughness = blend(roughness, 0.425, ball_scrape)
roughness = blend(roughness, 0.704, ball_oxide)
roughness = blend(roughness, 0.217, cast_grease)

roughness = blend(
    roughness,
    add(0.378, mul(pitting, 0.195)), hook
)

roughness = blend(roughness, 0.665, forge_rust)
roughness = blend(roughness, 0.207, throat)
roughness = blend(roughness, 0.279, spring_polish)

roughness = blend(
    roughness,
    add(0.274, mul(strand_ridge, 0.137)), wire
)

roughness = blend(roughness, 0.646, wire_oxide)
roughness = blend(roughness, 0.241, mul(wire, wire_valley))

hose_roughness = add(
    0.688,
    add(mul(grain, 0.124), mul(hose_chalk, 0.071))
)

hose_roughness = blend(
    hose_roughness,
    add(0.548, mul(grain, 0.119)),
    new_hose
)

hose_roughness = blend(
    hose_roughness, 0.875, cover_cracks
)

hose_roughness = blend(
    hose_roughness, 0.339, mul(oil, 0.72)
)

roughness = blend(roughness, hose_roughness, rubber)
roughness = blend(roughness, 0.307, grip_wear)
roughness = blend(roughness, 0.208, handle_polish)

roughness = blend(
    roughness,
    add(0.120, mul(grain, 0.073)), chrome
)

roughness = maximum(
    0.105, minimum(0.915, roughness)
)


# ----------------------------------------------------------------------
# Normal-channel relief. All heights are expressed in metres.
# ----------------------------------------------------------------------

micro_height = sum_fields(
    mul(sub(fine, 0.5), 0.00019),
    mul(sub(grain, 0.5), 0.00027),
    mul(sub(chips, 0.5), 0.00018),
    mul(sub(pitting, 0.5), 0.00013)
)

micro_height = mul(
    micro_height,
    inv(mul(chrome, 0.90))
)

brush_height = product(
    sub(bristles, 0.5),
    add(0.000058, mul(patches, 0.000130)),
    blue_paint
)

flake_relief = product(
    oxide_core_mask,
    sub(flake_field, 0.5),
    0.00102
)

height = sum_fields(
    micro_height,
    brush_height,
    mul(bead, 0.00193),
    mul(blisters, 0.00078),
    mul(lifted_paint, 0.00068),
    mul(orange_margin, 0.00019),
    flake_relief,
    mul(salt_mask, 0.00029),
    mul(gull, 0.00070),
    mul(patches, 0.000115),
    mul(oily_dust, 0.000105),
    mul(base_dirt, 0.00022),
    mul(green_growth, 0.00023),
    mul(tide_mark, 0.000088),
    mul(plug_lip, 0.00036),
    mul(dent_lip, 0.00055),
    mul(crimp_ridges, 0.00017)
)

height = sub(height, mul(edge_rub, 0.00034))
height = sub(height, mul(scrapes, 0.00061))
height = sub(height, mul(scrape_steel, 0.00023))
height = sub(height, mul(oxide_footprint, 0.00058))
height = sub(height, mul(flake_steel, 0.00037))
height = sub(height, mul(scratch_mask, 0.00018))
height = sub(height, mul(box_scratches, 0.00034))
height = sub(height, mul(cast_chips, 0.00049))
height = sub(height, mul(ball_scrape, 0.00056))
height = sub(height, mul(square(ball_dents), 0.00185))
height = sub(height, mul(cover_cracks, 0.00033))
height = sub(height, mul(plug_disc, 0.00043))
height = sub(height, mul(dent_bowl, 0.00345))
height = sub(height, mul(side_dent, 0.00185))

cast_relief = product(
    maximum(yellow, hook),
    inv(throat),
    sub(cast_field, 0.5),
    0.00065
)

height = add(height, cast_relief)

rope_height = add(
    mul(strand_ridge, 0.00118),
    mul(wire_ridge, 0.000155)
)

height = blend(height, rope_height, wire)

bump = node(
    "ShaderNodeBump",
    "Coating, corrosion, welds and wire relief"
)

plug(bump.inputs["Height"], height)

bump.inputs["Strength"].default_value = 0.63
bump.inputs["Distance"].default_value = 1.0
bump.invert = False

bsdf = node(
    "ShaderNodeBsdfPrincipled",
    "Atlantic dock crane steel"
)

plug(bsdf.inputs["Base Color"], final_color)
plug(bsdf.inputs["Metallic"], metallic)
plug(bsdf.inputs["Roughness"], roughness)
plug(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Surface")

links.new(
    bsdf.outputs["BSDF"],
    output.inputs["Surface"]
)

end_x = -14000 + (node_number // 40 + 2) * 220

bump.location = (end_x, -380)
bsdf.location = (end_x + 270, 180)
output.location = (end_x + 610, 180)


# ----------------------------------------------------------------------
# Final mesh and texture-set checks.
# ----------------------------------------------------------------------

mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 10000
assert min(v.co.z for v in mesh.vertices) >= 0.64499
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
assert len(obj.modifiers) == 0
assert mesh.attributes["detail"].domain == 'FACE'
assert mesh.attributes["detail"].data_type == 'FLOAT'

edge_use = {}
edge_orientation = {}

for poly in mesh.polygons:
    indices = list(poly.vertices)

    for j, a in enumerate(indices):
        b = indices[(j + 1) % len(indices)]
        key = (min(a, b), max(a, b))

        edge_use[key] = edge_use.get(key, 0) + 1
        edge_orientation[key] = (
            edge_orientation.get(key, 0) +
            (1 if a < b else -1)
        )

assert all(count == 2 for count in edge_use.values())
assert all(value == 0 for value in edge_orientation.values())

obj["triangle_count"] = len(mesh.loop_triangles)
obj["texture_resolution"] = 2048
obj["dock_surface_z"] = 0.645
obj["forward_axis"] = "-Y"
obj["parked_folded"] = True
obj["texture_sets"] = 1
obj["surface_age_years"] = 25

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-2.57, -6.58, 1.2), (2.57, -0.98, 2.7), 1), ((-7.57, -0.58, 1.2), (-1.97, 0.58, 2.7), 1), ((-2.57, 0.98, 1.2), (2.57, 6.58, 2.7), 1), ((1.97, -0.58, 1.2), (7.57, 0.58, 2.7), 1), ((-3.57, -2.58, 6.5), (3.57, 2.58, 8), 0.7)]
