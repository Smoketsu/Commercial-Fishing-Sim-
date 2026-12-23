import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(52681)

# PinkShrimp
# Construction coordinates are millimetres.
# Anterior -Y, dorsal +X, anatomical right +Z.

BODY = 0
BEAK = 1
EYE = 2
FAN = 3
LEG = 4
SWIMMER = 5
ANTENNA = 6
ANTENNULE = 7

P = []
F = []
regions = []
coords = []
seams = set()


def vertex(position, region, u=0.0, v=0.0, w=0.0):
    index = len(P)
    P.append(Vector(position))
    regions.append(float(region))
    coords.append((float(u), float(v), float(w)))
    return index


def triangle(a, b, c):
    F.append((a, b, c))


def quad(a, b, c, d):
    if (P[a] - P[c]).length_squared <= (P[b] - P[d]).length_squared:
        triangle(a, b, c)
        triangle(a, c, d)
    else:
        triangle(a, b, d)
        triangle(b, c, d)


def seam(a, b):
    seams.add(tuple(sorted((a, b))))


def seam_path(indices, closed=False):
    for a, b in zip(indices[:-1], indices[1:]):
        seam(a, b)
    if closed:
        seam(indices[-1], indices[0])


def stitch(a, b):
    i = 0
    j = 0

    while i < len(a) - 1 or j < len(b) - 1:
        if i == len(a) - 1:
            advance_a = False
        elif j == len(b) - 1:
            advance_a = True
        else:
            da = (P[a[i + 1]] - P[b[j]]).length_squared
            db = (P[a[i]] - P[b[j + 1]]).length_squared
            advance_a = da < db

        if advance_a:
            triangle(a[i], a[i + 1], b[j])
            i += 1
        else:
            triangle(a[i], b[j + 1], b[j])
            j += 1


def cap(r):
    triangle(r[0], r[1], r[5])
    triangle(r[1], r[2], r[5])
    triangle(r[2], r[4], r[5])
    triangle(r[2], r[3], r[4])


# ---------------------------------------------------------------------------
# Continuous flattened body with six distinct abdominal plates.
# ---------------------------------------------------------------------------

def body_ring(s, dorsal, ventral, z, half_width, upper, lower):
    d = Vector((dorsal[0], dorsal[1], z))
    b = Vector((ventral[0], ventral[1], z))
    ring = []

    for fraction, side in (
        (0.0, 0.0),
        (upper, 1.0),
        (lower, 1.0),
        (1.0, 0.0),
        (lower, -1.0),
        (upper, -1.0),
    ):
        p = d.lerp(b, fraction)
        width = half_width

        if fraction > 0.5:
            width *= 0.958

        p.z += side * width
        ring.append(vertex(p, BODY, s, fraction, side))

    return ring


stations = [
    (0.000, (4.26, -0.54), (-3.61, -0.46), 5.33, 2.76, 0.265, 0.733),
    (0.205, (6.65, 6.27), (-6.38, 5.13), 5.26, 4.45, 0.264, 0.746),
    (0.598, (7.57, 18.92), (-7.31, 17.86), 5.22, 5.17, 0.270, 0.756),
    (1.000, (6.52, 31.31), (-5.95, 28.77), 4.98, 4.81, 0.262, 0.765),
    (2.000, (7.07, 39.36), (-5.91, 37.22), 5.05, 4.98, 0.265, 0.755),
    (3.000, (8.39, 47.94), (-6.02, 44.22), 5.33, 5.28, 0.271, 0.741),
    (4.000, (5.48, 59.48), (-6.46, 51.13), 5.05, 4.95, 0.270, 0.751),
    (5.000, (-1.34, 65.97), (-8.94, 56.46), 4.56, 4.39, 0.270, 0.750),
    (6.000, (-8.92, 70.09), (-12.60, 61.48), 3.93, 3.67, 0.267, 0.748),
    (7.000, (-19.37, 72.45), (-20.39, 67.11), 3.05, 2.31, 0.261, 0.735),
]

rings = [body_ring(*station) for station in stations]

cap(rings[0])

for i in range(3):
    a = rings[i]
    b = rings[i + 1]

    for j in range(6):
        k = (j + 1) % 6
        quad(a[j], b[j], b[k], a[k])

    seam(a[0], b[0])
    seam(a[3], b[3])


# Individual rounded pleura, with deeper overlap along the belly.
plate_outlines = [
    (
        (7.08, 35.21, 5.01),
        (-7.59, 31.39, 4.98),
        (-8.04, 35.04, 5.01),
    ),
    (
        (7.84, 43.78, 5.19),
        (-7.83, 39.54, 5.13),
        (-8.19, 42.65, 5.22),
    ),
    (
        (9.41, 53.21, 5.50),
        (-7.69, 46.54, 5.36),
        (-7.46, 49.64, 5.25),
    ),
    (
        (2.49, 63.20, 4.81),
        (-8.34, 52.69, 4.96),
        (-9.45, 55.02, 4.72),
    ),
    (
        (-4.96, 68.30, 4.22),
        (-10.92, 57.71, 4.30),
        (-12.59, 59.75, 4.06),
    ),
    (
        (-14.17, 71.69, 3.44),
        (-15.16, 63.27, 3.62),
        (-18.57, 66.03, 3.21),
    ),
]

for i, (crest, front, rear) in enumerate(plate_outlines):
    a = rings[i + 3]
    b = rings[i + 4]
    s = float(i + 1)

    d = vertex(crest, BODY, s + 0.498, 0.0, 0.0)
    bf = vertex(front, BODY, s + 0.287, 1.0, 0.0)
    br = vertex(rear, BODY, s + 0.749, 1.0, 0.0)

    tracks = [
        [a[0], d, b[0]],
        [a[1], b[1]],
        [a[2], b[2]],
        [a[3], bf, br, b[3]],
        [a[4], b[4]],
        [a[5], b[5]],
    ]

    # Extra silhouette and lateral volume at the pandalid hump.
    if i == 2:
        back = Vector(crest)
        belly = Vector((-7.54, 48.12, 5.50))

        for j, fraction, side in (
            (1, 0.268, 1.0),
            (2, 0.747, 1.0),
            (4, 0.747, -1.0),
            (5, 0.268, -1.0),
        ):
            p = back.lerp(belly, fraction)
            p.z += side * (5.50 if fraction < 0.5 else 5.27)

            tracks[j].insert(
                1, vertex(p, BODY, s + 0.498, fraction, side))

    for j in range(6):
        stitch(tracks[j], tracks[(j + 1) % 6])

    seam_path(tracks[0])
    seam_path(tracks[3])

cap(rings[-1])

# Compact anatomical chart boundaries for subsequent automatic packing.
for i in (0, 3, 6, 9):
    seam_path(rings[i], True)


# ---------------------------------------------------------------------------
# Narrow, upward-curving rostrum with seven modelled teeth.
# ---------------------------------------------------------------------------

def rostral_vertex(x, y, depth, side=0.0, width=0.0):
    z = 5.32 + 0.0065 * y + side * width
    return vertex((x, y, z), BEAK, (2.84 - y) / 33.91, depth, side)


top_profile = [
    (5.03, 2.84),
    (4.12, -1.59),
    (4.99, -4.08),
    (3.96, -4.24),
    (4.93, -7.71),
    (3.99, -7.88),
    (5.15, -11.87),
    (4.32, -12.03),
    (5.91, -16.12),
    (5.12, -16.27),
    (7.61, -21.37),
    (6.91, -21.55),
]

bottom_profile = [
    (1.02, 2.84),
    (2.07, -6.41),
    (2.83, -12.76),
    (2.29, -13.14),
    (4.98, -19.42),
    (4.51, -19.87),
]

ridge_profile = [
    (3.11, 2.84, 0.81),
    (3.06, -6.33, 0.425),
    (4.19, -15.65, 0.273),
    (8.01, -24.66, 0.145),
]

top = [rostral_vertex(x, y, 0.0) for x, y in top_profile]
bottom = [rostral_vertex(x, y, 1.0) for x, y in bottom_profile]

ridge_a = [
    rostral_vertex(x, y, 0.46, 1.0, width)
    for x, y, width in ridge_profile
]

ridge_b = [
    rostral_vertex(x, y, 0.46, -1.0, width)
    for x, y, width in ridge_profile
]

tip = rostral_vertex(11.98, -31.07, 0.43)


def rostral_surface(profile, ridge):
    i = 0
    j = 0

    while i < len(profile) - 1 or j < len(ridge) - 1:
        if i == len(profile) - 1:
            advance_edge = False
        elif j == len(ridge) - 1:
            advance_edge = True
        else:
            midpoint = (P[ridge[j]].y + P[ridge[j + 1]].y) * 0.5
            advance_edge = P[profile[i + 1]].y >= midpoint

        if advance_edge:
            triangle(profile[i], profile[i + 1], ridge[j])
            i += 1
        else:
            triangle(profile[i], ridge[j + 1], ridge[j])
            j += 1

    triangle(profile[-1], tip, ridge[-1])


for ridge in (ridge_a, ridge_b):
    rostral_surface(top, ridge)
    rostral_surface(bottom, ridge)

triangle(top[0], ridge_a[0], bottom[0])
triangle(top[0], bottom[0], ridge_b[0])

seam_path(top + [tip])
seam_path(bottom + [tip])
seam_path([top[0], ridge_a[0], bottom[0], ridge_b[0]], True)


# ---------------------------------------------------------------------------
# A pair of polished black compound eyes on tapered integral peduncles.
# ---------------------------------------------------------------------------

def compound_eye(centre, root, radius, side, rotation):
    centre = Vector(centre)
    root = Vector(root)

    axis = (centre - root).normalized()
    a = axis.cross(Vector((1.0, 0.0, 0.0))).normalized()
    b = axis.cross(a).normalized()

    stalk = vertex(root, EYE, -1.88, 0.0, side)
    inner = []
    outer = []

    for k in range(6):
        angle = rotation + math.tau * k / 6.0
        radial = a * math.cos(angle) + b * math.sin(angle)
        p = centre - axis * (radius * 0.473)
        p += radial * (radius * 0.882)
        inner.append(vertex(p, EYE, -0.473, math.cos(angle), side))

    for k in range(6):
        angle = rotation + math.tau * (k + 0.5) / 6.0
        radial = a * math.cos(angle) + b * math.sin(angle)
        p = centre + axis * (radius * 0.349)
        p += radial * (radius * 0.937)
        outer.append(vertex(p, EYE, 0.349, math.cos(angle), side))

    pole = vertex(centre + axis * radius, EYE, 1.0, 0.0, side)

    for k in range(6):
        j = (k + 1) % 6
        triangle(stalk, inner[k], inner[j])
        triangle(inner[k], inner[j], outer[k])
        triangle(outer[k], inner[j], outer[j])
        triangle(outer[k], outer[j], pole)

    seam_path(inner, True)
    seam_path([inner[0], outer[0], pole])


compound_eye((0.47, -2.01, 8.69),
             (-0.04, 1.92, 6.03), 2.40, 1.0, 0.27)

compound_eye((-0.02, -2.39, 2.49),
             (-0.22, 1.69, 4.68), 2.36, -1.0, -0.22)


# ---------------------------------------------------------------------------
# Collapsed, overlapping tail fan with closed lenticular blades.
# ---------------------------------------------------------------------------

def uropod(root, length, angle, width, end_height,
           variation, outer, tilt):
    root = Vector(root)
    axis = Vector((-math.cos(angle), math.sin(angle), 0.0))
    transverse = Vector((math.sin(angle), math.cos(angle), 0.0))

    if outer:
        outline = [
            (0.000, 0.000),
            (0.374, -0.819),
            (0.767, -0.969),
            (0.951, -0.549),
            (1.000, 0.124),
            (0.887, 0.813),
            (0.491, 1.000),
        ]
    else:
        outline = [
            (0.000, 0.000),
            (0.341, -0.808),
            (0.705, -0.986),
            (0.914, -0.719),
            (1.000, -0.122),
            (0.958, 0.484),
            (0.803, 0.884),
            (0.427, 1.000),
        ]

    def blade_vertex(t, lateral, elevation=0.0):
        p = root + axis * (t * length) + transverse * (width * lateral)
        p.z = root.z * (1.0 - t) + end_height * t
        p.z += tilt * lateral + elevation
        return vertex(p, FAN, t, lateral, variation)

    boundary = [blade_vertex(t, v) for t, v in outline]
    centre = blade_vertex(0.548, 0.015, 0.85)

    for i in range(len(boundary)):
        j = (i + 1) % len(boundary)
        triangle(boundary[i], boundary[j], centre)

    for i in range(1, len(boundary) - 1):
        triangle(boundary[0], boundary[i + 1], boundary[i])

    seam_path(boundary, True)


uropod((-17.61, 68.63, 2.01), 16.57, -0.397,
       2.28, 0.34, 0.12, True, 0.16)

uropod((-17.98, 69.10, 2.51), 18.47, -0.153,
       2.48, 0.61, 0.37, False, -0.16)

uropod((-18.04, 70.15, 3.28), 17.92, 0.164,
       2.45, 0.92, 0.66, False, 0.19)

uropod((-17.64, 70.94, 3.47), 15.93, 0.405,
       2.24, 0.48, 0.94, True, -0.14)

telson_root = vertex((-17.14, 69.76, 3.16), FAN, 0.0, 0.0, 1.37)

telson = [
    vertex((-22.66, 68.54, 2.61), FAN, 0.247, -1.0, 1.37),
    vertex((-22.61, 69.81, 4.02), FAN, 0.247, 0.0, 1.37),
    vertex((-22.60, 71.05, 2.66), FAN, 0.247, 1.0, 1.37),
    vertex((-22.64, 69.79, 2.12), FAN, 0.247, 0.0, 1.37),
]

telson_tip = vertex((-39.48, 69.67, 1.09), FAN, 1.0, 0.0, 1.37)

for i in range(4):
    j = (i + 1) % 4
    triangle(telson_root, telson[i], telson[j])
    triangle(telson_tip, telson[j], telson[i])

seam_path([telson_root, telson[0], telson_tip])
seam_path([telson_root, telson[2], telson_tip])


# ---------------------------------------------------------------------------
# Orient closed connected components independently.
# ---------------------------------------------------------------------------

assert len(F) == 318

bm = bmesh.new()
bv = [bm.verts.new(p) for p in P]
bm.verts.index_update()

for f in F:
    bm.faces.new(tuple(bv[i] for i in f))

bm.faces.ensure_lookup_table()
assert all(e.is_manifold for e in bm.edges)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

unvisited = set(bm.faces)

while unvisited:
    first = unvisited.pop()
    stack = [first]
    component = [first]

    while stack:
        current = stack.pop()

        for e in current.edges:
            for adjacent in e.link_faces:
                if adjacent in unvisited:
                    unvisited.remove(adjacent)
                    component.append(adjacent)
                    stack.append(adjacent)

    signed_volume = 0.0

    for f in component:
        a, b, c = (v.co for v in f.verts)
        signed_volume += a.dot(b.cross(c))

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

F = [tuple(v.index for v in f.verts) for f in bm.faces]
bm.free()


# ---------------------------------------------------------------------------
# Fine double-faced appendages.
# Long ribbons are separated at shared cross-sections into compact runs.
# Both adjacent runs use precisely the same endpoints and miter direction.
# ---------------------------------------------------------------------------

def ribbon(path, widths, region, variation, cuts=()):
    points = [Vector(p) for p in path]
    count = len(points)

    offsets = []
    distances = [0.0]

    for i in range(1, count):
        distances.append(distances[-1] + (points[i] - points[i - 1]).length)

    for i in range(count):
        if i == 0:
            incoming = points[1] - points[0]
        else:
            incoming = points[i] - points[i - 1]

        if i == count - 1:
            outgoing = incoming.copy()
        else:
            outgoing = points[i + 1] - points[i]

        incoming.z = 0.0
        outgoing.z = 0.0
        incoming.normalize()
        outgoing.normalize()

        na = Vector((-incoming.y, incoming.x, 0.0))
        nb = Vector((-outgoing.y, outgoing.x, 0.0))
        miter = na + nb

        if miter.length_squared < 0.0001:
            miter = nb
        else:
            miter.normalize()

        correction = min(1.27, 1.0 / max(0.35, miter.dot(nb)))
        offsets.append(miter * widths[i] * 0.5 * correction)

    breaks = [0] + sorted(k for k in cuts if 0 < k < count - 1)
    breaks.append(count - 1)

    for start, stop in zip(breaks[:-1], breaks[1:]):
        for reverse in (False, True):
            rows = []

            for i in range(start, stop + 1):
                if region in (ANTENNA, ANTENNULE):
                    longitudinal = distances[i] / distances[-1]
                else:
                    longitudinal = float(i)

                rows.append((
                    vertex(points[i] + offsets[i], region,
                           longitudinal, -1.0, variation),
                    vertex(points[i] - offsets[i], region,
                           longitudinal, 1.0, variation),
                ))

            for i in range(len(rows) - 1):
                a, b = rows[i]
                d, c = rows[i + 1]

                if reverse:
                    triangle(a, c, b)
                    triangle(a, d, c)
                else:
                    triangle(a, b, c)
                    triangle(a, c, d)


# Five pairs of walking legs. All attachments lie inside the belly margin.
near_legs = [
    [
        (-5.17, 3.99, 5.90),
        (-8.54, 2.10, 5.08),
        (-11.04, 4.52, 3.61),
        (-11.89, 9.13, 2.14),
    ],
    [
        (-5.91, 8.37, 6.03),
        (-10.89, 6.21, 4.82),
        (-15.26, 10.42, 2.49),
        (-17.17, 18.41, 0.55),
    ],
    [
        (-6.38, 13.69, 5.96),
        (-11.51, 13.12, 4.63),
        (-15.82, 19.27, 2.61),
        (-15.02, 25.32, 0.49),
    ],
    [
        (-6.39, 18.91, 5.90),
        (-11.08, 19.74, 4.47),
        (-16.24, 25.02, 2.11),
        (-18.73, 31.39, 0.32),
    ],
    [
        (-5.86, 24.51, 5.73),
        (-10.42, 26.12, 4.11),
        (-12.83, 30.54, 2.07),
        (-12.27, 35.72, 0.21),
    ],
]

far_legs = [
    [
        (-5.11, 4.32, 4.64),
        (-9.14, 1.89, 2.29),
        (-10.48, 7.71, 0.36),
    ],
    [
        (-5.98, 9.34, 4.54),
        (-13.16, 8.18, 1.83),
        (-16.41, 15.39, 0.12),
    ],
    [
        (-6.32, 14.51, 4.50),
        (-12.67, 16.59, 1.53),
        (-17.34, 23.51, 0.13),
    ],
    [
        (-6.28, 20.04, 4.41),
        (-12.48, 23.41, 1.42),
        (-14.46, 29.89, 0.13),
    ],
    [
        (-5.75, 25.26, 4.27),
        (-10.71, 28.32, 1.38),
        (-15.35, 34.87, 0.13),
    ],
]

for i, path in enumerate(near_legs):
    ribbon(path, [0.70, 0.65, 0.57, 0.45],
           LEG, 0.13 + i * 0.158, (1,))

for i, path in enumerate(far_legs):
    ribbon(path, [0.66, 0.58, 0.43],
           LEG, -0.14 - i * 0.153, (1,))


# Small paired abdominal paddles.
def paddle(root, end, variation):
    root = Vector(root)
    end = Vector(end)
    direction = end - root
    normal = Vector((-direction.y, direction.x, 0.0)).normalized()

    outline = [
        (root + normal * 0.217, 0.0, -1.0),
        (root - normal * 0.217, 0.0, 1.0),
        (root.lerp(end, 0.631) - normal * 0.437, 0.631, 1.0),
        (end - normal * 0.275, 1.0, 0.83),
        (end + normal * 0.252, 0.983, -0.88),
    ]

    for reverse in (False, True):
        ids = [
            vertex(p, SWIMMER, u, v, variation)
            for p, u, v in outline
        ]

        for a, b, c in ((0, 1, 2), (0, 2, 4), (2, 3, 4)):
            if reverse:
                triangle(ids[a], ids[c], ids[b])
            else:
                triangle(ids[a], ids[b], ids[c])


swimmer_pairs = [
    (
        (-6.97, 33.19, 5.49), (-11.63, 38.28, 2.38),
        (-7.06, 33.85, 4.54), (-12.26, 37.27, 1.11),
    ),
    (
        (-7.11, 40.89, 5.61), (-12.72, 44.96, 2.24),
        (-7.17, 41.68, 4.70), (-13.39, 43.73, 0.95),
    ),
    (
        (-6.83, 47.22, 5.73), (-13.01, 49.84, 2.22),
        (-6.89, 48.09, 4.77), (-13.51, 48.16, 1.06),
    ),
    (
        (-7.98, 53.36, 5.05), (-14.34, 54.12, 1.84),
        (-8.21, 54.21, 4.12), (-14.43, 52.25, 0.89),
    ),
    (
        (-10.72, 58.51, 4.38), (-16.52, 57.79, 1.44),
        (-11.08, 59.13, 3.59), (-16.36, 55.94, 0.67),
    ),
]

for i, (a, b, c, d) in enumerate(swimmer_pairs):
    paddle(a, b, 0.17 + i * 0.151)
    ribbon([c, d], [0.48, 0.69],
           SWIMMER, -0.18 - i * 0.146)


# Short antennules beneath the eyes.
ribbon([
    (-1.88, 1.14, 6.10),
    (-3.93, -10.28, 4.87),
    (-3.49, -24.46, 1.33),
], [0.67, 0.52, 0.40], ANTENNULE, 0.30, (1,))

ribbon([
    (-2.19, 0.84, 4.59),
    (-5.68, -8.77, 2.54),
    (-10.19, -20.31, 0.21),
], [0.64, 0.49, 0.40], ANTENNULE, -0.47, (1,))


# Two unequal, relaxed arcs of dark red flagella.
long_a = [
    (-2.39, 1.35, 6.06),
    (-4.68, -6.28, 5.21),
    (-7.84, -13.42, 3.86),
    (-12.09, -19.19, 2.43),
    (-17.48, -23.12, 1.22),
    (-23.78, -24.79, 0.47),
    (-30.16, -23.69, 0.16),
    (-35.58, -19.71, 0.069),
    (-38.83, -12.97, 0.052),
    (-39.63, -3.73, 0.042),
    (-37.88, 7.62, 0.055),
    (-35.04, 20.74, 0.078),
    (-34.51, 34.35, 0.064),
    (-37.55, 48.08, 0.047),
    (-42.48, 62.17, 0.053),
    (-44.11, 76.93, 0.047),
]

long_b = [
    (-2.57, 0.69, 4.43),
    (-5.14, -6.12, 3.07),
    (-8.81, -11.92, 1.74),
    (-13.73, -15.99, 0.63),
    (-19.27, -17.41, 0.18),
    (-24.75, -15.92, 0.063),
    (-28.89, -11.48, 0.044),
    (-30.72, -4.37, 0.052),
    (-30.19, 4.64, 0.063),
    (-28.92, 14.89, 0.062),
    (-30.12, 26.45, 0.056),
    (-34.83, 37.35, 0.043),
    (-42.29, 47.33, 0.057),
    (-49.62, 57.54, 0.051),
    (-54.26, 69.16, 0.047),
]

for path, base_width, variation, cuts in (
    (long_a, 0.615, 0.25, (3, 5, 7, 9, 11, 13)),
    (long_b, 0.578, -0.68, (3, 5, 7, 9, 11, 13)),
):
    widths = [
        0.40 + (base_width - 0.40) *
        (1.0 - i / (len(path) - 1)) ** 1.68
        for i in range(len(path))
    ]
    ribbon(path, widths, ANTENNA, variation, cuts)


# ---------------------------------------------------------------------------
# One mesh, true metric coordinates, centred bounds and a grounded base.
# ---------------------------------------------------------------------------

assert len(F) == 600
assert len(P) == len(regions) == len(coords)

low = Vector(tuple(min(p[i] for p in P) for i in range(3)))
high = Vector(tuple(max(p[i] for p in P) for i in range(3)))

offset = Vector((
    (low.x + high.x) * 0.5,
    (low.y + high.y) * 0.5,
    low.z,
))

mesh = bpy.data.meshes.new("PinkShrimp")

mesh.from_pydata(
    [tuple((p - offset) * 0.001) for p in P],
    [],
    F,
)

mesh.update()

for poly in mesh.polygons:
    poly.use_smooth = True

for e in mesh.edges:
    if tuple(sorted(e.vertices)) in seams:
        e.use_seam = True

mesh.attributes.new(name="Anatomy", type='FLOAT', domain='POINT')
mesh.attributes.new(name="ShellCoordinates", type='FLOAT_VECTOR', domain='POINT')
mesh.attributes.new(name="PhysicalMM", type='FLOAT_VECTOR', domain='POINT')

anatomy_attribute = mesh.attributes["Anatomy"]
shell_attribute = mesh.attributes["ShellCoordinates"]
physical_attribute = mesh.attributes["PhysicalMM"]

for i, p in enumerate(P):
    anatomy_attribute.data[i].value = regions[i]
    shell_attribute.data[i].vector = coords[i]
    physical_attribute.data[i].vector = tuple(p)

mesh.update()

shrimp = bpy.data.objects.new("PinkShrimp", mesh)
bpy.context.scene.collection.objects.link(shrimp)


# ---------------------------------------------------------------------------
# One opaque Principled material.
# Physical-space noise and anatomical coordinates survive automatic baking.
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("PinkShrimp_RawWetChitin")
material.use_nodes = True
material.diffuse_color = (0.538, 0.154, 0.157, 1.0)
mesh.materials.append(material)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

layout = {}


def node(kind, label, column=0):
    n = nodes.new(kind)
    n.label = label
    row = layout.get(column, 0)
    n.location = (column * 243, 900 - row * 179)
    layout[column] = row + 1
    return n


def wire(value, socket):
    if isinstance(value, (float, int)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        v = tuple(value)
        if len(v) == 3 and socket.type == 'RGBA':
            v = (*v, 1.0)
        socket.default_value = v
    else:
        links.new(value, socket)


def math_op(operation, a, b=None, column=3):
    n = node("ShaderNodeMath", operation, column)
    n.operation = operation
    wire(a, n.inputs[0])
    if b is not None:
        wire(b, n.inputs[1])
    return n.outputs[0]


def add(a, b, c=3):
    return math_op('ADD', a, b, c)


def sub(a, b, c=3):
    return math_op('SUBTRACT', a, b, c)


def mul(a, b, c=3):
    return math_op('MULTIPLY', a, b, c)


def invert(a, c=3):
    return sub(1.0, a, c)


def absolute(a, c=3):
    return math_op('ABSOLUTE', a, None, c)


def sine(a, c=3):
    return math_op('SINE', a, None, c)


def fractional(a, c=3):
    return math_op('FRACT', a, None, c)


def maximum(a, b, c=3):
    return math_op('MAXIMUM', a, b, c)


def minimum(a, b, c=3):
    return math_op('MINIMUM', a, b, c)


def smooth(value, low, high, label, column=5):
    n = node("ShaderNodeMapRange", label, column)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    wire(value, n.inputs["Value"])
    n.inputs["From Min"].default_value = low
    n.inputs["From Max"].default_value = high
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0
    return n.outputs[0]


def band(value, centre, inner, outer, label, column=5):
    d = absolute(sub(value, centre, column - 1), column - 1)
    return invert(smooth(d, inner, outer, label, column), column)


def mix(factor, a, b, label, column=8):
    n = node("ShaderNodeMixRGB", label, column)
    n.blend_type = 'MIX'
    n.use_clamp = False
    wire(factor, n.inputs[0])
    wire(a, n.inputs[1])
    wire(b, n.inputs[2])
    return n.outputs[0]


def colour_ramp(value, stops, label, column=6):
    n = node("ShaderNodeValToRGB", label, column)
    ramp = n.color_ramp
    ramp.interpolation = 'EASE'
    ramp.elements[0].position = stops[0][0]
    ramp.elements[0].color = (*stops[0][1], 1.0)
    ramp.elements[1].position = stops[-1][0]
    ramp.elements[1].color = (*stops[-1][1], 1.0)

    for loc, col in stops[1:-1]:
        element = ramp.elements.new(loc)
        element.color = (*col, 1.0)

    wire(value, n.inputs[0])
    return n.outputs[0]


def attribute(name, channel):
    n = node("ShaderNodeAttribute", name, -2)
    n.attribute_name = name
    return n.outputs[channel]


def noise(scale, detail, roughness, distortion, label):
    n = node("ShaderNodeTexNoise", label, 1)
    n.noise_dimensions = '3D'
    wire(physical, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]


def region_mask(number):
    n = node("ShaderNodeMath", "Anatomical region %d" % number, 2)
    n.operation = 'COMPARE'
    wire(anatomy, n.inputs[0])
    n.inputs[1].default_value = float(number)
    n.inputs[2].default_value = 0.1
    return n.outputs[0]


anatomy = attribute("Anatomy", "Fac")
shell_coordinates = attribute("ShellCoordinates", "Vector")
physical = attribute("PhysicalMM", "Vector")

split = node("ShaderNodeSeparateXYZ", "Length, depth and side", -1)
wire(shell_coordinates, split.inputs[0])

s = split.outputs["X"]
v = split.outputs["Y"]
side = split.outputs["Z"]

body_mask = region_mask(BODY)
beak_mask = region_mask(BEAK)
eye_mask = region_mask(EYE)
fan_mask = region_mask(FAN)
leg_mask = region_mask(LEG)
swimmer_mask = region_mask(SWIMMER)
antenna_mask = region_mask(ANTENNA)
short_mask = region_mask(ANTENNULE)

limb_mask = add(leg_mask, swimmer_mask, 3)
feeler_mask = add(antenna_mask, short_mask, 3)

cloud = noise(0.138, 3.7, 0.62, 0.46,
              "Large subsurface pigment clouds")

mottle = noise(0.448, 4.1, 0.63, 0.52,
               "Chromatophore clusters")

fine = noise(1.73, 3.2, 0.59, 0.26,
             "Fine cuticle pigment")

grain = noise(5.92, 2.2, 0.53, 0.18,
              "Microscopic shell pores")

water = noise(0.754, 2.7, 0.58, 0.73,
              "Interrupted surface water film")

cloud_delta = sub(cloud, 0.5, 2)
mottle_delta = sub(mottle, 0.5, 2)
fine_delta = sub(fine, 0.5, 2)

head = invert(smooth(s, 0.778, 1.021, "Head shield length", 4), 4)
abdomen = smooth(s, 0.771, 1.037, "Abdominal transition", 4)

depth = add(
    v,
    add(mul(cloud_delta, 0.094, 3),
        mul(mottle_delta, 0.038, 3), 4), 5)

back = invert(smooth(depth, 0.031, 0.268,
                     "Dorsal pigment concentration", 5), 5)

belly = smooth(depth, 0.852, 0.993,
               "Pleural lower margins", 5)


# ---------------------------------------------------------------------------
# Raw abdominal pigmentation and the deeper red head shield.
# ---------------------------------------------------------------------------

abdomen_colour = colour_ramp(depth, [
    (0.000, (0.205, 0.010, 0.020)),
    (0.082, (0.376, 0.028, 0.043)),
    (0.184, (0.537, 0.094, 0.111)),
    (0.304, (0.613, 0.249, 0.257)),
    (0.486, (0.597, 0.397, 0.398)),
    (0.657, (0.653, 0.431, 0.406)),
    (0.813, (0.668, 0.335, 0.310)),
    (0.924, (0.531, 0.132, 0.130)),
    (1.000, (0.305, 0.025, 0.040)),
], "Grey-pink muscle under red shell", 6)

shield_colour = colour_ramp(depth, [
    (0.000, (0.161, 0.008, 0.017)),
    (0.105, (0.305, 0.018, 0.032)),
    (0.283, (0.466, 0.055, 0.071)),
    (0.484, (0.553, 0.143, 0.142)),
    (0.683, (0.613, 0.247, 0.231)),
    (0.832, (0.582, 0.203, 0.184)),
    (1.000, (0.298, 0.028, 0.039)),
], "Deep crimson head shield", 6)

body_colour = mix(head, abdomen_colour, shield_colour,
                  "Natural anterior pigmentation", 7)

red_cloud = smooth(cloud, 0.337, 0.681,
                   "Deep uneven pigment patches", 5)

red_cluster = smooth(mottle, 0.349, 0.671,
                     "Smaller red concentrations", 5)

cloud_strength = mul(
    add(mul(red_cloud, 0.54, 6), mul(red_cluster, 0.46, 6), 7),
    add(0.321, mul(back, 0.233, 6), 7), 8)

body_colour = mix(cloud_strength, body_colour,
                  (0.347, 0.025, 0.039),
                  "Red pigment within the cuticle", 9)

pale_cloud = invert(smooth(cloud, 0.262, 0.507,
                           "Translucent muscle patches", 5), 5)

pale_band = band(depth, 0.606, 0.06, 0.337,
                 "Light along the flank", 6)

body_colour = mix(
    mul(mul(pale_cloud, pale_band, 7), 0.481, 8),
    body_colour, (0.680, 0.468, 0.446),
    "Pale interrupted flank", 10)


# Subdued digestive thread visible inside the abdominal shell.
gut_centre = add(
    0.273,
    add(mul(cloud_delta, 0.076, 4),
        mul(sine(mul(s, 2.29, 4), 4), 0.019, 5), 5), 6)

gut_haze = band(depth, gut_centre, 0.017, 0.117,
                "Soft shadow around digestive tract", 7)

gut_core = band(depth, gut_centre, 0.006, 0.039,
                "Fine dark gut thread", 7)

gut_extent = mul(
    smooth(s, 0.492, 1.024, "Gut emerging from head", 5),
    invert(smooth(s, 6.04, 6.93, "Gut fading toward tail", 5), 5), 6)

gut_mask = mul(
    gut_extent,
    add(mul(gut_haze, 0.182, 8),
        mul(gut_core, 0.373, 8), 8), 9)

body_colour = mix(gut_mask, body_colour,
                  (0.079, 0.037, 0.027),
                  "Digestive shadow beneath chitin", 11)


# Internal organ mass and the fine folds of the gill chamber.
organ_s = add(s, mul(cloud_delta, 0.116, 5), 6)
organ_v = add(depth, mul(mottle_delta, 0.117, 5), 6)

organ_length = band(organ_s, 0.424, 0.104, 0.392,
                    "Visceral mass length", 7)

organ_depth = band(organ_v, 0.422, 0.061, 0.301,
                   "Visceral mass depth", 7)

organ_mask = mul(
    mul(organ_length, organ_depth, 8),
    add(0.317, mul(red_cloud, 0.391, 8), 9), 9)

organ_colour = mix(
    mottle, (0.078, 0.032, 0.026), (0.219, 0.095, 0.055),
    "Muted internal organ colour", 8)

body_colour = mix(organ_mask, body_colour, organ_colour,
                  "Internal head structures under shell", 12)

gill_length = band(s, 0.674, 0.088, 0.283,
                   "Gill chamber length", 6)

gill_depth = band(depth, 0.662, 0.071, 0.224,
                  "Gill chamber width", 6)

gill_phase = add(
    mul(s, 64.1, 6),
    add(mul(depth, 17.6, 6),
        mul(cloud_delta, 5.37, 6), 7), 8)

gill_folds = smooth(sine(gill_phase, 8), 0.247, 0.941,
                    "Fine irregular oblique gill folds", 9)

gill_mask = mul(
    mul(gill_length, gill_depth, 8),
    mul(gill_folds, 0.29, 9), 10)

body_colour = mix(gill_mask, body_colour,
                  (0.306, 0.075, 0.061),
                  "Gill folds behind the carapace", 13)

# A faint curved carina breaks the otherwise broad head shield.
carina_centre = add(
    0.639,
    add(mul(sine(add(mul(s, 4.61, 6), 0.24, 6), 7), 0.103, 7),
        mul(cloud_delta, 0.029, 7), 8), 9)

carina = mul(
    band(depth, carina_centre, 0.003, 0.024,
         "Fine longitudinal carapace ridge", 10),
    mul(head, smooth(s, 0.044, 0.28, "Ridge anterior fade", 7), 8),
    11)

body_colour = mix(
    mul(carina, 0.346, 11), body_colour,
    (0.674, 0.296, 0.254),
    "Translucent carapace ridge", 14)


# ---------------------------------------------------------------------------
# Curved shell overlaps with differentiated lips, shadows and membranes.
# ---------------------------------------------------------------------------

arc = sine(mul(v, math.pi, 5), 5)

arc_amount = add(
    0.201,
    mul(sine(mul(s, 1.839, 5), 5), 0.041, 6), 6)

plate_offset = add(
    mul(arc, arc_amount, 7),
    add(mul(mottle_delta, 0.025, 6),
        mul(cloud_delta, 0.037, 6), 7), 8)

phase = fractional(add(sub(s, plate_offset, 8), 0.5, 8), 9)

plate_gate = smooth(s, 0.705, 0.936, "First posterior shell edge", 7)

blush = mul(
    band(phase, 0.411, 0.021, 0.158,
         "Red plate extremities", 9), plate_gate, 10)

lip = mul(
    band(phase, 0.474, 0.005, 0.029,
         "Raised translucent lip", 9), plate_gate, 10)

groove = mul(
    band(phase, 0.513, 0.004, 0.029,
         "Shadow beneath overlapping plate", 9), plate_gate, 10)

membrane = mul(
    band(phase, 0.564, 0.008, 0.067,
         "Soft thin intersegmental membrane", 9), plate_gate, 10)

body_colour = mix(
    mul(blush, 0.556, 11), body_colour,
    (0.343, 0.021, 0.036),
    "Deep red shell overlaps", 15)

body_colour = mix(
    mul(lip, 0.551, 11), body_colour,
    (0.743, 0.427, 0.378),
    "Fine pale cuticle rim", 16)

body_colour = mix(
    mul(groove, 0.603, 11), body_colour,
    (0.126, 0.022, 0.028),
    "Recess under each shell edge", 17)

body_colour = mix(
    mul(membrane, 0.268, 11), body_colour,
    (0.647, 0.354, 0.329),
    "Subtle exposed joint membrane", 18)

body_colour = mix(
    mul(belly, 0.477, 9), body_colour,
    (0.303, 0.024, 0.035),
    "Red scalloped pleural margins", 19)


# ---------------------------------------------------------------------------
# Beak, eyes and caudal fan.
# ---------------------------------------------------------------------------

beak_ridge = band(v, 0.46, 0.029, 0.223,
                  "Rostral longitudinal keel", 6)

beak_edge = smooth(
    absolute(sub(v, 0.5, 5), 5), 0.261, 0.489,
    "Thin serrated rostral edges", 6)

beak_colour = mix(
    mottle, (0.247, 0.013, 0.022), (0.489, 0.057, 0.069),
    "Crimson rostral shell", 7)

beak_colour = mix(
    mul(beak_ridge, 0.552, 7), beak_colour,
    (0.670, 0.244, 0.210),
    "Pale rostral vein", 8)

beak_colour = mix(
    mul(beak_edge, 0.657, 7), beak_colour,
    (0.211, 0.008, 0.018),
    "Red toothed margins", 9)

stalk = invert(smooth(s, -1.23, -0.598,
                      "Cornea to peduncle", 6), 6)

eye_colour = mix(
    fine, (0.0012, 0.0010, 0.0013), (0.0064, 0.0041, 0.0038),
    "Deep polished black cornea", 7)

stalk_colour = mix(
    mottle, (0.125, 0.016, 0.021), (0.381, 0.066, 0.056),
    "Pigmented eye stalk", 7)

eye_colour = mix(
    stalk, eye_colour, stalk_colour,
    "Integral short eye peduncle", 8)

fan_edge = smooth(absolute(v, 5), 0.571, 0.973,
                  "Uropod marginal pigmentation", 6)

fan_tip = smooth(s, 0.786, 0.994, "Distal fan fringe", 6)
fan_margin = maximum(fan_edge, fan_tip, 7)

fan_rib = band(v, 0.0, 0.019, 0.143,
               "Central uropod support", 6)

ray_phase = add(
    mul(v, 20.79, 6),
    add(mul(side, 4.679, 6),
        mul(mottle_delta, 2.31, 6), 7), 8)

rays = smooth(sine(ray_phase, 8), 0.48, 0.932,
              "Fine radiating fan veins", 9)

fan_colour = mix(
    cloud, (0.296, 0.019, 0.033), (0.624, 0.173, 0.157),
    "Red translucent fan membranes", 8)

fan_colour = mix(
    mul(rays, 0.328, 9), fan_colour,
    (0.693, 0.301, 0.268),
    "Pale fine rays", 10)

fan_colour = mix(
    mul(fan_rib, 0.475, 9), fan_colour,
    (0.661, 0.255, 0.211),
    "Fan blade midrib", 11)

fan_colour = mix(
    mul(fan_margin, 0.761, 9), fan_colour,
    (0.233, 0.011, 0.022),
    "Deep red distal fan fringes", 12)

telson_mask = smooth(side, 1.08, 1.33, "Central telson", 6)

fan_colour = mix(
    telson_mask, fan_colour, (0.324, 0.019, 0.030),
    "Darker narrow central telson", 13)


# ---------------------------------------------------------------------------
# Fine appendage pigmentation.
# ---------------------------------------------------------------------------

joint_phase = fractional(add(s, 0.5, 5), 6)

joint = band(joint_phase, 0.50, 0.015, 0.101,
             "Dark articulated leg joints", 7)

shaft = band(v, 0.0, 0.039, 0.641,
             "Pale fibre inside each leg", 6)

leg_colour = mix(
    cloud, (0.321, 0.047, 0.057), (0.616, 0.209, 0.189),
    "Pink walking leg cuticle", 7)

leg_colour = mix(
    mul(shaft, 0.363, 7), leg_colour,
    (0.687, 0.310, 0.263),
    "Pale leg centre", 8)

leg_colour = mix(
    mul(joint, 0.779, 8), leg_colour,
    (0.204, 0.012, 0.024),
    "Deep red joint rings", 9)

swim_colour = mix(
    mottle, (0.367, 0.047, 0.055), (0.632, 0.217, 0.182),
    "Small pleopod membranes", 8)

swim_colour = mix(
    mul(absolute(v, 8), 0.497, 8), swim_colour,
    (0.264, 0.022, 0.035),
    "Pleopod fringe", 9)

antenna_colour = mix(
    mottle, (0.091, 0.003, 0.010), (0.253, 0.014, 0.025),
    "Dark crimson antennae", 7)

antenna_colour = mix(
    mul(invert(s, 7), 0.204, 8), antenna_colour,
    (0.384, 0.039, 0.047),
    "Antennal bases", 9)

short_colour = mix(
    mottle, (0.221, 0.012, 0.022), (0.471, 0.073, 0.071),
    "Short red antennules", 8)

colour = body_colour

for factor, part_colour, label, column in (
    (beak_mask, beak_colour, "Rostrum", 20),
    (fan_mask, fan_colour, "Caudal fan", 21),
    (leg_mask, leg_colour, "Walking legs", 22),
    (swimmer_mask, swim_colour, "Pleopods", 23),
    (antenna_mask, antenna_colour, "Long flagella", 24),
    (short_mask, short_colour, "Antennules", 25),
):
    colour = mix(factor, colour, part_colour, label, column)


# ---------------------------------------------------------------------------
# Scattered individual chromatophores in two physical size ranges.
# ---------------------------------------------------------------------------

def pigment_cells(scale, label, column):
    n = node("ShaderNodeTexVoronoi", label, column)
    n.voronoi_dimensions = '3D'
    n.feature = 'F1'
    n.distance = 'EUCLIDEAN'
    wire(physical, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Randomness"].default_value = 1.0
    return n.outputs["Distance"]


cell_distance = pigment_cells(1.043, "Individual red chromatophores", 2)

distance = add(cell_distance, mul(fine_delta, 0.113, 4), 5)

dot = invert(smooth(distance, 0.056, 0.172,
                    "Discrete pigment centres", 6), 6)

halo = invert(smooth(distance, 0.112, 0.302,
                     "Diffuse red pigment halos", 6), 6)

distribution = smooth(mottle, 0.281, 0.568,
                      "Irregular chromatophore density", 6)

concentration = add(
    0.625,
    add(mul(back, 0.216, 7),
        mul(head, 0.140, 7), 8), 9)

pigment_area = add(
    mul(body_mask, concentration, 10),
    add(mul(fan_mask, 0.656, 9),
        mul(beak_mask, 0.397, 9), 10), 11)

dot_mask = mul(mul(dot, distribution, 8), pigment_area, 12)
halo_mask = mul(mul(halo, distribution, 8), pigment_area, 12)

# By hand: less candy pink. Raw shell is a see-through coral with amber muscle behind it.
colour = mix(
    mul(add(body_mask, mul(fan_mask, 0.6, 9), 11), 0.18, 12), colour,
    (0.520, 0.250, 0.170),
    "See-through amber muscle", 25)

colour = mix(
    mul(halo_mask, 0.391, 13), colour,
    (0.361, 0.024, 0.035),
    "Diffuse pigment around discrete spots", 26)

colour = mix(
    mul(dot_mask, 0.937, 13), colour,
    (0.161, 0.004, 0.014),
    "Red cuticle specks", 27)

fine_cells = pigment_cells(2.366, "Fine secondary red specks", 2)

small_dots = invert(smooth(
    add(fine_cells, mul(fine_delta, 0.081, 5), 6),
    0.027, 0.139, "Small uneven pigment spots", 7), 7)

small_dot_mask = mul(
    mul(small_dots, red_cluster, 8),
    mul(pigment_area, 0.547, 12), 13)

colour = mix(
    small_dot_mask, colour,
    (0.261, 0.013, 0.023),
    "Fine secondary chromatophores", 28)

colour = mix(
    eye_mask, colour, eye_colour,
    "Deep black eyes", 29)


# ---------------------------------------------------------------------------
# Wet, broken specular response.
# ---------------------------------------------------------------------------

water_mask = smooth(water, 0.297, 0.689,
                    "Uneven wetting", 7)

roughness = add(
    0.121,
    add(mul(water_mask, 0.153, 8),
        add(mul(cloud_delta, 0.142, 8),
            mul(fine_delta, 0.071, 8), 9), 10), 11)

plate_roughness = maximum(blush, maximum(lip, groove, 10), 11)

body_edge = maximum(
    plate_roughness, mul(belly, 0.839, 10), 12)

roughness = add(
    roughness,
    mul(mul(body_mask, body_edge, 13), 0.157, 14), 15)

roughness = add(
    roughness,
    mul(mul(fan_mask, fan_margin, 12), 0.133, 13), 16)

roughness = add(
    roughness,
    mul(add(limb_mask, feeler_mask, 12), 0.079, 13), 17)

eye_roughness = add(
    0.061,
    add(mul(grain, 0.027, 10),
        mul(stalk, 0.192, 10), 11), 12)

roughness = add(
    mul(roughness, invert(eye_mask, 15), 18),
    mul(eye_mask, eye_roughness, 17), 19)

roughness = maximum(roughness, 0.058, 20)
roughness = minimum(roughness, 0.462, 21)


# ---------------------------------------------------------------------------
# Bakeable shell relief and microscopic cuticle texture.
# ---------------------------------------------------------------------------

shell_height = sub(
    add(mul(lip, 0.632, 11),
        mul(blush, 0.186, 11), 12),
    mul(groove, 0.701, 11), 13)

shell_height = add(
    shell_height,
    add(mul(back, 0.109, 11),
        mul(gill_mask, 0.127, 11), 12), 14)

shell_height = add(
    shell_height, mul(carina, 0.217, 13), 15)

shell_height = mul(body_mask, shell_height, 16)

fan_height = add(
    mul(fan_rib, 0.512, 11),
    add(mul(rays, 0.184, 11),
        mul(fan_margin, 0.173, 11), 12), 13)

fan_height = mul(fan_height, fan_mask, 14)

beak_height = mul(
    add(mul(beak_ridge, 0.528, 11),
        mul(beak_edge, 0.193, 11), 12),
    beak_mask, 13)

leg_height = mul(
    add(mul(joint, 0.487, 11),
        mul(shaft, 0.206, 11), 12),
    limb_mask, 13)

relief = add(
    add(shell_height, fan_height, 17),
    add(beak_height, leg_height, 15), 18)

shell_bump = node("ShaderNodeBump", "Shell lips and anatomical ridges", 23)
shell_bump.inputs["Strength"].default_value = 0.747
shell_bump.inputs["Distance"].default_value = 0.000151
wire(relief, shell_bump.inputs["Height"])

micro_height = add(
    mul(fine, 0.372, 14),
    mul(grain, 0.491, 14), 15)

micro_height = sub(
    micro_height, mul(dot_mask, 0.229, 15), 16)

micro_height = mul(
    micro_height,
    invert(mul(eye_mask, 0.95, 15), 16), 17)

micro_bump = node("ShaderNodeBump", "Minute wet cuticle pores", 25)
micro_bump.inputs["Strength"].default_value = 0.303
micro_bump.inputs["Distance"].default_value = 0.000021

wire(micro_height, micro_bump.inputs["Height"])
wire(shell_bump.outputs["Normal"], micro_bump.inputs["Normal"])


# ---------------------------------------------------------------------------
# Exactly one Principled BSDF and one material output.
# ---------------------------------------------------------------------------

principled = node("ShaderNodeBsdfPrincipled",
                  "Raw northern pink shrimp", 30)

principled.inputs["Metallic"].default_value = 0.0

wire(colour, principled.inputs["Base Color"])
wire(roughness, principled.inputs["Roughness"])
wire(micro_bump.outputs["Normal"], principled.inputs["Normal"])

output = node("ShaderNodeOutputMaterial", "PinkShrimp surface", 31)
wire(principled.outputs["BSDF"], output.inputs["Surface"])

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == 600
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
assert abs(min(v.co.z for v in mesh.vertices)) < 0.0000001

shrimp.select_set(True)
bpy.context.view_layer.objects.active = shrimp
