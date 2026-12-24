import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(341096)
PI = math.pi
TAU = 2.0 * PI
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))
AXES = (X, Y, Z)

# All dimensions and coordinates are in the vessel's original metre system.
# The machinery is static. The front of the vessel is negative Y.
# Geometry is accumulated directly into one mesh, with closed component shells.

# ---------------------------------------------------------------------------
# Surface definitions. RGB values are linear.
# Surface types: 0 paint/metal, 1 chequer plate, 2 longitudinal pipe,
# 3 vertical pipe, 4 insulation, 5 radiator, 6 rubber, 7 brushed steel,
# 8 bulkhead, 9 deck gutter, 10 cable jacket.
# ---------------------------------------------------------------------------

def finish(rgb, metallic, roughness, kind=0, ring=(0.0, 0.0, 0.0)):
    return (rgb, metallic, roughness, float(kind), ring)

HULL = finish((0.105, 0.139, 0.145), 0.43, 0.49, 8)
WALL = finish((0.408, 0.445, 0.402), 0.23, 0.49, 8)
FRAME = finish((0.264, 0.313, 0.294), 0.38, 0.44)
FRAME_LIGHT = finish((0.424, 0.467, 0.429), 0.28, 0.46)
DARK = finish((0.050, 0.068, 0.073), 0.65, 0.43)
IRON = finish((0.115, 0.143, 0.147), 0.76, 0.39)
STEEL = finish((0.309, 0.340, 0.345), 0.86, 0.32, 7)
BRIGHT = finish((0.472, 0.502, 0.497), 0.91, 0.25, 7)
ZINC = finish((0.275, 0.309, 0.292), 0.77, 0.42)
DECK = finish((0.193, 0.223, 0.225), 0.67, 0.41, 1)
TREAD = finish((0.239, 0.266, 0.263), 0.73, 0.38, 1)
GUTTER = finish((0.091, 0.111, 0.112), 0.72, 0.47, 9)
GREEN = finish((0.092, 0.238, 0.195), 0.31, 0.38)
GREEN_L = finish((0.155, 0.324, 0.263), 0.29, 0.36)
GREEN_D = finish((0.048, 0.137, 0.117), 0.39, 0.43)
GEN = finish((0.136, 0.237, 0.252), 0.36, 0.40)
GEN_L = finish((0.201, 0.320, 0.331), 0.34, 0.38)
BUFF = finish((0.557, 0.240, 0.059), 0.29, 0.42)
OCHRE = finish((0.645, 0.335, 0.073), 0.27, 0.39)
RED = finish((0.426, 0.048, 0.026), 0.34, 0.39)
BRASS = finish((0.346, 0.205, 0.074), 0.76, 0.34)
COPPER = finish((0.266, 0.109, 0.045), 0.77, 0.39)
RUBBER = finish((0.018, 0.024, 0.025), 0.04, 0.63, 6)
CABLE = finish((0.029, 0.038, 0.039), 0.09, 0.53, 10)
LAG = finish((0.504, 0.476, 0.392), 0.12, 0.65, 4)
RADIATOR = finish((0.079, 0.107, 0.107), 0.72, 0.49, 5)
CREAM = finish((0.550, 0.573, 0.505), 0.23, 0.43)
ENAMEL = finish((0.652, 0.654, 0.544), 0.18, 0.35)
CABINET = finish((0.343, 0.393, 0.371), 0.32, 0.43)
TANK = finish((0.259, 0.309, 0.285), 0.35, 0.46)
P_RED = finish((0.366, 0.389, 0.348), 0.42, 0.40, 2,
               (0.491, 0.049, 0.021))
P_BLUE = finish((0.314, 0.364, 0.359), 0.42, 0.42, 2,
                (0.026, 0.132, 0.263))
P_GREEN = finish((0.347, 0.382, 0.332), 0.42, 0.42, 2,
                 (0.025, 0.246, 0.111))
P_YELLOW = finish((0.310, 0.337, 0.306), 0.44, 0.41, 2,
                  (0.623, 0.330, 0.038))
P_BLACK = finish((0.160, 0.184, 0.172), 0.49, 0.43, 2,
                 (0.039, 0.043, 0.038))
V_RED = finish((0.337, 0.367, 0.333), 0.43, 0.41, 3,
               (0.532, 0.048, 0.021))
V_BLUE = finish((0.344, 0.383, 0.363), 0.44, 0.40, 3,
                (0.027, 0.133, 0.305))
V_FUEL = finish((0.339, 0.363, 0.311), 0.42, 0.42, 3,
                (0.607, 0.301, 0.032))

# ---------------------------------------------------------------------------
# Geometry scheduling. Each primitive has an exact triangle cost.
# Curved surfaces receive additional subdivisions according to their
# visibility, size and remaining budget.
# ---------------------------------------------------------------------------

jobs = []
priority = 0
group = 0
group_counter = 0

def optional(value):
    global priority, group, group_counter
    priority = value
    if value:
        group_counter += 1
        group = group_counter
    else:
        group = 0

def submit(fn, minimum, maximum, rate, constant, importance=1.0):
    jobs.append({
        "fn": fn,
        "lo": minimum,
        "hi": maximum,
        "n": minimum,
        "rate": rate,
        "constant": constant,
        "weight": importance,
        "priority": priority,
        "group": group,
        "active": False
    })

verts = []
faces = []
face_data = []
sharp = set()

def add_vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1

def mark_edge(a, b):
    sharp.add((min(a, b), max(a, b)))

def mark_ring(indices):
    for i in range(len(indices)):
        mark_edge(indices[i], indices[(i + 1) % len(indices)])

def face(indices, surface, detail, smooth=False, border=None):
    indices = tuple(indices)
    faces.append(indices)
    if border is None:
        # Local planar dimensions used for chipped edges and accumulated dirt.
        points = [Vector(verts[i]) for i in indices]
        edges = [points[(i + 1) % len(points)] - points[i]
                 for i in range(len(points))]
        u = max(edges, key=lambda a: a.length_squared).normalized()
        normal = edges[0].cross(edges[1])
        if normal.length_squared < 1.0e-16:
            normal = edges[0].cross(edges[-1])
        normal.normalize()
        v = normal.cross(u).normalized()
        us = [p.dot(u) for p in points]
        vs = [p.dot(v) for p in points]
        a, b = min(us), max(us)
        c, d = min(vs), max(vs)
        border = [(s - a, b - s, t - c, d - t)
                  for s, t in zip(us, vs)]
    face_data.append((surface, float(detail), smooth, border))

def basis(axis):
    if isinstance(axis, int):
        return (AXES[(axis + 1) % 3], AXES[(axis + 2) % 3], AXES[axis])
    w = Vector(axis).normalized()
    ref = Z if abs(w.z) < 0.88 else X
    u = ref.cross(w).normalized()
    v = w.cross(u).normalized()
    return u, v, w

def prism(c, u, v, w, polygon, length, material, detail):
    centre = Vector(c)
    poly = tuple(polygon)
    m = len(poly)

    def make(n):
        rings = []
        for sign in (-1.0, 1.0):
            rings.append([
                add_vertex(centre + u * a + v * b + w * (sign * length * 0.5))
                for a, b in poly
            ])
        face(reversed(rings[0]), material, detail)
        face(rings[1], material, detail)
        for j in range(m):
            k = (j + 1) % m
            face((rings[0][j], rings[0][k], rings[1][k], rings[1][j]),
                 material, detail)
    submit(make, 1, 1, 0, 4 * m - 4)

def box(c, size, material, detail=0.5, cut=0.0, axis=2):
    u, v, w = basis(axis)
    a = size[(axis + 1) % 3] * 0.5
    b = size[(axis + 2) % 3] * 0.5
    length = size[axis]
    r = min(cut, a * 0.85, b * 0.85)
    if r > 0.0001:
        polygon = (
            (-a + r, -b), (a - r, -b), (a, -b + r), (a, b - r),
            (a - r, b), (-a + r, b), (-a, b - r), (-a, -b + r)
        )
    else:
        polygon = ((-a, -b), (a, -b), (a, b), (-a, b))
    prism(c, u, v, w, polygon, length, material, detail)

def bar(a, b, width, height, material, detail=0.5, reference=X):
    a, b = Vector(a), Vector(b)
    w = (b - a).normalized()
    u = Vector(reference)
    u = u - w * w.dot(u)
    if u.length_squared < 1.0e-12:
        u, v, w = basis(w)
    else:
        u.normalize()
        v = w.cross(u).normalized()
    h, k = width * 0.5, height * 0.5
    prism((a + b) * 0.5, u, v, w,
          ((-h, -k), (h, -k), (h, k), (-h, k)),
          (b - a).length, material, detail)

def lathe(c, axis, profile, material, detail=0.5, n=12,
          ellipse=(1.0, 1.0), fixed=False, importance=1.0):
    # Profile entries are axial distance, radius and optional material
    # for the following span. Axial distances are monotonically increasing.
    c = Vector(c)
    u, v, w = basis(axis)
    profile = tuple(profile)
    count = len(profile)
    radius = max(p[1] for p in profile)
    lo = n if fixed else max(6, int(n * 0.68 + 0.5))
    hi = n if fixed else max(lo, int(n * 1.38 + 0.5))
    def make(sides):
        rings = []
        for p in profile:
            ring = []
            for j in range(sides):
                angle = TAU * j / sides + PI / sides
                ring.append(add_vertex(
                    c + w * p[0]
                    + u * (math.cos(angle) * p[1] * ellipse[0])
                    + v * (math.sin(angle) * p[1] * ellipse[1])))
            rings.append(ring)
        face(reversed(rings[0]), material, detail)
        face(rings[-1], material, detail)
        mark_ring(rings[0])
        mark_ring(rings[-1])
        for i in range(count - 1):
            p, q = profile[i], profile[i + 1]
            mat = p[2] if len(p) > 2 else material
            dz = q[0] - p[0]
            dr = q[1] - p[1]
            smooth = not fixed and abs(dz) > abs(dr) * 0.15
            if i > 0:
                prev = profile[i - 1]
                a1 = math.atan2(p[1] - prev[1], p[0] - prev[0])
                a2 = math.atan2(dr, dz)
                if abs(a1 - a2) > 0.48:
                    mark_ring(rings[i])
            span = math.hypot(dz, dr)
            for j in range(sides):
                k = (j + 1) % sides
                border = [(0.0, span, 2.0, 2.0),
                          (0.0, span, 2.0, 2.0),
                          (span, 0.0, 2.0, 2.0),
                          (span, 0.0, 2.0, 2.0)]
                face((rings[i][j], rings[i][k], rings[i + 1][k],
                      rings[i + 1][j]), mat, detail, smooth, border)
    weight = importance * (0.30 + 1.6 * detail) * (0.07 + radius) ** 0.57
    submit(make, lo, hi, 2 * count, -4, weight)

def cyl(c, axis, length, radius, material, detail=0.5, n=12,
        ellipse=(1.0, 1.0), fixed=False, importance=1.0):
    lathe(c, axis, ((-length * 0.5, radius), (length * 0.5, radius)),
          material, detail, n, ellipse, fixed, importance)

def rod(a, b, radius, material, detail=0.5, n=9):
    a, b = Vector(a), Vector(b)
    cyl((a + b) * 0.5, b - a, (b - a).length,
        radius, material, detail, n)

def nut(c, axis, radius=0.019, length=0.018, material=BRIGHT, detail=1.0):
    cyl(c, axis, length, radius, material, detail, 6, fixed=True)

def bolt_circle(c, axis, radius, count, size=0.019, depth=0.018,
                material=BRIGHT, phase=0.0, detail=1.0):
    u, v, w = basis(axis)
    for i in range(count):
        a = phase + TAU * i / count
        p = Vector(c) + radius * (math.cos(a) * u + math.sin(a) * v)
        nut(p, axis, size, depth, material, detail)

def rounded_path(points, radius, steps):
    pts = [Vector(p) for p in points]
    result = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        d1, d2 = a - b, c - b
        d = min(radius, d1.length * 0.43, d2.length * 0.43)
        p = b + d1.normalized() * d
        q = b + d2.normalized() * d
        result.append(p)
        for j in range(1, steps + 1):
            t = j / steps
            result.append(p * ((1 - t) ** 2) + b * (2 * t * (1 - t))
                          + q * (t * t))
    result.append(pts[-1])
    return result

def tube(points, radius, material, detail=0.5, n=9, bend=0.0,
         steps=3, closed=False, radii=None, importance=1.0):
    pts = [Vector(p) for p in points]
    if bend > 0.0 and len(pts) > 2 and not closed:
        pts = rounded_path(pts, bend, steps)
    count = len(pts)
    if radii is None:
        radii = [radius] * count
    radii = tuple(radii)
    lo = max(5, int(n * 0.70 + 0.5))
    hi = max(lo, int(n * 1.32 + 0.5))

    def make(sides):
        rings = []
        previous = None
        tangents = []
        for i in range(count):
            if closed:
                t = (pts[(i + 1) % count] - pts[(i - 1) % count]).normalized()
            elif i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == count - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = ((pts[i] - pts[i - 1]).normalized()
                     + (pts[i + 1] - pts[i]).normalized()).normalized()
            tangents.append(t)

        if closed:
            ref = (pts[1] - pts[0]).cross(pts[2] - pts[1]).normalized()
        else:
            ref = basis(tangents[0])[0]

        for i, p in enumerate(pts):
            t = tangents[i]
            u = ref if previous is None else previous
            u = u - t * u.dot(t)
            if u.length_squared < 1.0e-14:
                u = basis(t)[0]
            u.normalize()
            v = t.cross(u).normalized()
            previous = u
            ring = []
            for j in range(sides):
                ang = TAU * j / sides
                ring.append(add_vertex(p + radii[i] * (
                    u * math.cos(ang) + v * math.sin(ang))))
            rings.append(ring)

        if not closed:
            face(reversed(rings[0]), material, detail)
            face(rings[-1], material, detail)
            mark_ring(rings[0])
            mark_ring(rings[-1])

        border = [(1.0, 1.0, 1.0, 1.0)] * 4
        for i in range(count if closed else count - 1):
            k = (i + 1) % count
            for j in range(sides):
                l = (j + 1) % sides
                face((rings[i][j], rings[i][l], rings[k][l], rings[k][j]),
                     material, detail, True, border)

    weight = importance * (0.42 + detail) * (0.08 + radius) ** 0.55
    submit(make, lo, hi, 2 * count, 0 if closed else -4, weight)

def wheel(c, radius, material=RED, detail=1.0):
    c = Vector(c)
    pts = [c + Vector((0.0, radius * math.cos(TAU * i / 16),
                       radius * math.sin(TAU * i / 16)))
           for i in range(16)]
    tube(pts, 0.016, material, detail, 7, closed=True, importance=1.5)
    for j in range(3):
        a = TAU * j / 3 + 0.31
        end = c + Vector((0, radius * math.cos(a), radius * math.sin(a)))
        bar(c - X * 0.017, end, 0.022, 0.026, material, detail, X)
    cyl(c - X * 0.013, 0, 0.065, 0.039, material, detail, 10)
    nut(c + X * 0.026, 0, 0.025, 0.019, BRASS, detail)

def bracket_xz(x, y, z, sx, sz, thickness, material, detail):
    # Right triangular knee, with a closed back and two real side faces.
    pts = [(0.0, 0.0), (sx, 0.0), (0.0, sz)]
    if sx * sz < 0:
        pts.reverse()
    prism((x, y, z), X, Z, -Y, pts, thickness, material, detail)

def ribbed_drum(c, axis, length, root, crest, ribs, material,
                detail=0.5, n=14, ellipse=(1.0, 1.0)):
    profile = [(-length * 0.5, root * 0.92),
               (-length * 0.5 + 0.018, root)]
    pitch = (length - 0.072) / ribs
    for i in range(ribs):
        a = -length * 0.5 + 0.036 + pitch * i
        profile.extend(((a, root), (a + 0.008, crest),
                        (a + 0.024, crest), (a + 0.032, root)))
    profile.extend(((length * 0.5 - 0.012, root),
                    (length * 0.5, root * 0.93)))
    lathe(c, axis, profile, material, detail, n, ellipse)

# ---------------------------------------------------------------------------
# Double bottom, removable floor sheets, drainage channels and boundaries.
# ---------------------------------------------------------------------------

box((0, -5.65, -2.93), (6.54, 8.70, 0.10), HULL, 0.15)

plate_edges = [-3.27, -2.20, -1.055, -0.835, 0.835, 1.055, 2.20, 3.27]
plate_rows = [-10.0, -9.67, -8.73, -7.79, -6.85, -5.91, -4.97,
              -4.03, -3.09, -2.15, -1.30]

for i in range(len(plate_edges) - 1):
    a, b = plate_edges[i:i + 2]
    if i in (2, 4):
        box(((a + b) / 2, -5.65, -2.864),
            (b - a - 0.006, 8.692, 0.034), GUTTER, 1.0)
        for j in range(12):
            y = -1.94 - 0.71 * j
            box(((a + b) / 2, y, -2.848),
                (0.16, 0.57, 0.013), GUTTER, 1.0)
        continue
    for j in range(len(plate_rows) - 1):
        p, q = plate_rows[j:j + 2]
        d = 1.0 if i in (1, 5) or j < 3 else 0.5
        if i in (0, 6) and 3 <= j <= 8:
            d = 0.28
        box(((a + b) / 2, (p + q) / 2, -2.863),
            (b - a - 0.005, q - p - 0.005, 0.035), DECK, d)

for s in (-1, 1):
    for x, width in ((1.06, 0.05), (2.20, 0.06)):
        box((s * x, -4.59, -2.847), (width, 6.48, 0.020), STEEL, 1.0)
    box((s * 3.28, -5.65, -1.44), (0.10, 8.70, 2.88), WALL, 0.5)

for y in (-1.25, -10.05):
    box((0, y, -1.43), (6.60, 0.10, 2.84), WALL, 0.5)

# Hull frames, face bars and deckhead transverse T-sections.
frame_ys = [-1.57 - 0.90 * j for j in range(10)]
beam_ys = [-1.38, -2.32, -3.25, -4.18, -5.12, -6.05, -8.85, -9.78]

for s in (-1, 1):
    for y in frame_ys:
        box((s * 3.16, y, -1.43), (0.17, 0.08, 2.84), FRAME, 0.28)
        box((s * 3.07, y, -1.43), (0.022, 0.16, 2.84), FRAME_LIGHT, 0.5)

for y in beam_ys:
    box((0.0, y, -0.12), (6.45, 0.08, 0.21), FRAME, 0.20)
    box((0.0, y, -0.22), (6.45, 0.16, 0.022), FRAME_LIGHT, 0.23)
    for s in (-1, 1):
        bracket_xz(s * 3.16, y, -0.207, -s * 0.225, -0.209,
                   0.047, FRAME, 0.25)

for y in (-1.38, -9.92):
    for s in (-1, 1):
        for x in (1.06, 2.02, 2.93):
            box((s * x, y, -1.45), (0.07, 0.17, 2.80), FRAME, 0.5)

# ---------------------------------------------------------------------------
# Overhead service runs. Identification rings are entirely shader-generated.
# The wider pieces are mechanical joint flanges and pipe support saddles.
# ---------------------------------------------------------------------------

overhead = [
    (-2.80, 0.100, P_BLUE,  -2.55),
    (-2.52, 0.070, P_YELLOW, -2.59),
    (-2.32, 0.050, P_BLACK, -2.63),
    (-1.48, 0.105, P_RED, -2.69),
    (-1.18, 0.100, P_GREEN, -2.74),
    (-0.73, 0.065, P_BLUE, -2.78),
    (-0.54, 0.070, P_YELLOW, -2.83),
    ( 0.48, 0.050, P_BLACK, -1.34),
    ( 0.62, 0.055, P_RED, -1.36),
    ( 0.84, 0.080, P_GREEN, -1.32),
    ( 2.57, 0.110, P_BLUE, -1.37),
    ( 2.84, 0.085, P_YELLOW, -1.41)
]

for i, (x, r, mat, first) in enumerate(overhead):
    cyl((x, -5.65, -0.36), 1, 8.704, r, mat, 0.23, 12)
    for j in range(6):
        y = first - 1.65 * j
        if y < -9.96:
            continue
        if r < 0.060 and j % 2:
            continue
        optional(88 if r >= 0.08 else 47)
        cyl((x, y, -0.36), 1, 0.036 if r < 0.09 else 0.044,
            r + 0.020, ZINC if (i + j) % 3 else IRON, 0.25, 10)
        optional(0)

# Cable bundles in folded steel support trays, broken at the stair opening.
for s in (-1, 1):
    cable_x = (1.765 if s > 0 else -1.945)
    for cy in (-2.34, -4.07, -7.36):
        box((cable_x, cy, -0.545), (0.247, 1.692, 0.025), FRAME, 0.2)
        for side in (-1, 1):
            box((cable_x + side * 0.119, cy, -0.564),
                (0.014, 1.694, 0.058), ZINC, 0.23)
        for k in range(7):
            x = cable_x + (k - 3) * 0.032
            cyl((x, cy, -0.57), 1, 1.692, 0.0155,
                CABLE if k not in (1, 5) else RUBBER, 0.22, 6, fixed=True)
        for dy in (-0.69, 0.69):
            box((cable_x, cy + dy, -0.587),
                (0.246, 0.024, 0.014), ZINC, 0.25)
        # Short suspension straps terminate on the deckhead structure.
        for dy in (-0.69, 0.69):
            box((cable_x + s * 0.111, cy + dy, -0.376),
                (0.019, 0.032, 0.329), FRAME, 0.2)

# Enclosed industrial deckhead fittings with enamelled guards.
for x in (1.43, -1.50):
    for y in (-2.32, -4.38, -6.52, -8.70):
        box((x, y, -0.31), (0.40, 1.27, 0.09), FRAME_LIGHT, 0.23,
            0.025)
        box((x, y, -0.249), (0.108, 0.92, 0.044), FRAME, 0.18)
        for dx in (-0.103, 0.103):
            cyl((x + dx, y, -0.388), 1, 1.076, 0.031,
                ENAMEL, 0.25, 8)
        for dy in (-0.56, 0.56):
            box((x, y + dy, -0.379), (0.363, 0.042, 0.094),
                FRAME_LIGHT, 0.25)

# ---------------------------------------------------------------------------
# Main six-station marine diesel. No part of this assembly extends aft
# of the retained interface at Y = -7.15.
# ---------------------------------------------------------------------------

head_ys = [-3.92, -4.50, -5.09, -5.68, -6.27, -6.86]
engine_start = -7.145
engine_end = -3.33
engine_mid = (engine_start + engine_end) * 0.5

box((-0.02, engine_mid, -2.64),
    (1.75, engine_end - engine_start, 0.40), GREEN_D, 0.5, 0.055)
box((0, -5.2575, -2.33), (1.62, 3.775, 0.12), IRON, 0.5, 0.035)
box((0, -5.28, -1.98), (1.57, 3.73, 1.23), GREEN, 0.5, 0.092)
box((0, -5.30, -1.489), (1.59, 3.68, 0.155), GREEN_D, 0.5, 0.034)

for s in (-1, 1):
    box((s * 0.785, -5.295, -2.457), (0.139, 3.68, 0.091),
        GREEN_L, 0.5)
    for y in head_ys:
        box((s * 0.77, y, -2.316), (0.19, 0.469, 0.063), GREEN_D, 0.5)
        optional(85)
        box((s * 0.790, y + 0.246, -1.923),
            (0.059, 0.045, 0.677), GREEN_L, 0.7)
        optional(0)

# Inspection covers and an outboard oil gallery.
for j, y in enumerate(head_ys):
    box((0.792, y, -1.945), (0.047, 0.446, 0.486),
        GREEN_L, 1.0, 0.055, 0)
    box((0.817, y, -1.945), (0.018, 0.362, 0.395),
        GREEN, 1.0, 0.047, 0)
    optional(100)
    for dy in (-0.176, 0.176):
        for dz in (-0.188, 0.188):
            nut((0.824, y + dy, -1.945 + dz), 0, 0.0175, 0.025, ZINC)
    optional(0)
    if j in (1, 4):
        cyl((0.837, y, -1.945), 0, 0.049, 0.093, IRON, 1.0, 12)
        cyl((0.865, y, -1.945), 0, 0.016, 0.070, GREEN_D, 1.0, 12)

cyl((0.807, -5.305, -2.266), 1, 3.65, 0.042, STEEL, 0.8, 10)
for y in (-3.66, -4.79, -5.91, -6.99):
    box((0.809, y, -2.264), (0.109, 0.039, 0.117), GREEN_D, 0.9)

# Individual cylinder blocks, rockers, perimeter gaskets and injector hardware.
for j, y in enumerate(head_ys):
    box((-0.01, y, -1.28), (1.40, 0.563, 0.67),
        GREEN, 0.7, 0.043)
    box((-0.01, y, -0.966), (1.468, 0.565, 0.067),
        GREEN_D, 0.7, 0.045)
    box((-0.01, y, -0.925), (1.422, 0.546, 0.022),
        RUBBER, 0.6, 0.042)
    box((-0.01, y, -0.843), (1.414, 0.535, 0.174),
        GREEN_L, 0.65, 0.061)
    box((-0.01, y, -0.749), (1.30, 0.478, 0.043),
        GREEN, 0.6, 0.050)
    box((-0.76, y, -1.22), (0.112, 0.249, 0.288),
        GREEN_L, 0.8, 0.035, 0)
    cyl((-0.838, y, -1.24), 0, 0.068, 0.096, GREEN_D, 0.9, 12)
    for dy in (-0.164, 0.164):
        cyl((-0.789, y + dy, -1.23), 2, 0.628, 0.071,
            STEEL, 0.8, 9)
        optional(79)
        cyl((-0.789, y + dy, -1.008), 2, 0.068, 0.081,
            GREEN_D, 0.75, 9)
        optional(0)
    optional(96)
    for dx in (-0.578, 0.578):
        for dy in (-0.159, 0.159):
            nut((dx - 0.01, y + dy, -0.723), 2, 0.021, 0.024, ZINC, 0.65)
    optional(0)
    # A cast intake branch and its gasket on the starboard bank.
    box((0.704, y, -1.261), (0.142, 0.292, 0.261),
        GREEN_L, 0.9, 0.035, 0)
    cyl((0.776, y, -1.256), 0, 0.077, 0.099, GREEN_D, 0.9, 12)
    optional(81)
    nut((0.819, y, -1.256), 0, 0.039, 0.023, BRASS, 0.9)
    optional(0)

# Low-side service lines and their stand-off clips.
for z, radius, mat in ((-2.43, 0.065, GREEN_D),
                       (-1.52, 0.045, STEEL),
                       (-1.33, 0.030, COPPER),
                       (-1.44, 0.025, ZINC)):
    cyl((-0.88, -5.307, z), 1, 3.664, radius, mat, 0.9, 10)

for y in (-3.63, -4.47, -5.51, -6.50, -7.045):
    box((-0.855, y, -1.437), (0.137, 0.032, 0.280), GREEN_D, 0.75)
    optional(63)
    nut((-0.927, y, -1.489), 0, 0.016, 0.017, STEEL, 0.9)
    optional(0)

# Low-mounted charge-air and oil coolers.
box((-0.96, -5.18, -2.48), (0.35, 1.29, 0.15), GREEN_D, 0.7, 0.028)
for cy, length in ((-4.84, 0.45), (-5.75, 0.49)):
    cyl((-0.93, cy, -2.15), 1, length, 0.224,
        GREEN, 0.9, 15)
cyl((-0.93, -5.19, -2.15), 1, 0.39, 0.137, GREEN_D, 0.9, 12)
cyl((-0.93, -5.419, -2.15), 1, 0.18, 0.232, GREEN_L, 0.9, 14)
cyl((-0.93, -6.13, -2.15), 1, 0.28, 0.229, GREEN_L, 0.9, 14)
for y in (-4.74, -4.98, -5.45, -5.80, -6.08):
    cyl((-0.93, y, -2.15), 1, 0.044, 0.242, ZINC, 0.9, 14)
for y in (-4.68, -5.40, -6.04):
    box((-0.827, y, -2.149), (0.29, 0.105, 0.374), GREEN_D, 0.5)

# Injection pump, governor enclosure and primary filters.
box((-0.85, -4.08, -1.72), (0.36, 0.83, 1.28),
    GREEN, 0.9, 0.054, 0)
box((-0.85, -4.08, -1.057), (0.37, 0.88, 0.082), GREEN_L, 0.8, 0.027)
box((-1.033, -4.08, -1.73), (0.037, 0.662, 0.67),
    GREEN_D, 1.0, 0.048, 0)
for y in (-4.08, -4.27):
    lathe((-1.05, y, -1.70), 2,
          [(-0.215, 0.063), (-0.192, 0.084),
           (0.155, 0.084), (0.165, 0.090), (0.215, 0.090)],
          CREAM, 1.0, 10)

box((-0.925, -6.814, -1.55), (0.154, 0.651, 1.12),
    GREEN_D, 0.8, 0.042, 0)
for y in (-6.64, -6.99):
    lathe((-1.03, y, -1.63), 2,
          [(-0.205, 0.076), (-0.178, 0.114),
           (0.164, 0.114), (0.205, 0.105)],
          CREAM, 1.0, 12)
    cyl((-1.03, y, -1.40), 2, 0.12, 0.13, GREEN_L, 0.9, 12)
    optional(89)
    nut((-1.03, y, -1.329), 2, 0.027, 0.034, BRASS)
    optional(0)

# Side-mounted plate heat exchanger with end plates and tie rods.
box((-0.94, -5.39, -1.25), (0.21, 1.69, 0.76),
    GREEN_D, 0.9, 0.041, 0)
box((-1.05, -5.39, -1.25), (0.047, 1.64, 0.72),
    STEEL, 1.0, 0.035, 0)
box((-1.081, -5.39, -1.25), (0.033, 1.60, 0.70),
    RADIATOR, 1.0, 0.029, 0)
for y in (-4.609, -6.171):
    box((-1.097, y, -1.25), (0.027, 0.045, 0.697),
        GREEN_L, 1.0)
for z in (-0.920, -1.58):
    box((-1.096, -5.39, z), (0.026, 1.57, 0.044), GREEN_L, 1.0)

for y in (-4.85, -5.24, -5.62, -6.01):
    cyl((-1.068, y, -1.76), 2, 0.552, 0.073,
        GREEN, 0.85, 9, (1.17, 0.89))
    optional(87)
    cyl((-1.068, y, -1.991), 2, 0.047, 0.091, ZINC, 0.85, 9)
    optional(0)

# Insulated exhaust trunk, with sectional lagging and actual clamping straps.
cyl((0.03, -5.286, -0.67), 1, 3.711, 0.193, LAG, 0.5, 18)
for y in (-3.47, -3.91, -4.71, -5.51, -6.44, -7.088):
    cyl((0.03, y, -0.67), 1, 0.056, 0.216, STEEL, 0.55, 16)
for j in range(17):
    y = -3.43 - 0.226 * j
    if y - 0.09 < -7.15:
        continue
    optional(73)
    cyl((0.03, y, -0.67), 1, 0.179, 0.2035, LAG, 0.5, 13)
    optional(0)

# Turbochargers. A tapered scroll wraps a distinct compressor inlet,
# with turbine housings seated behind the compressor.
for y in (-4.36, -6.26):
    cyl((0.493, y, -0.84), 0, 0.236, 0.295, IRON, 0.65, 17)
    cyl((0.604, y, -0.84), 0, 0.252, 0.306, GREEN_D, 0.8, 17)
    lathe((0.643, y, -0.84), 0,
          [(-0.091, 0.293), (-0.048, 0.321),
           (0.023, 0.327), (0.068, 0.287),
           (0.086, 0.244), (0.091, 0.204)],
          ZINC, 0.9, 18)
    # The scroll lies in the YZ plane and gradually increases in section.
    scroll = []
    sizes = []
    for j in range(15):
        t = j / 14.0
        a = -0.25 * PI + t * 1.86 * PI
        r = 0.204 + 0.019 * t
        scroll.append((0.684, y + r * math.cos(a), -0.84 + r * math.sin(a)))
        sizes.append(0.062 + 0.052 * t)
    tube(scroll, 0.095, STEEL, 0.9, 9, radii=sizes, importance=1.35)
    cyl((0.729, y, -0.84), 0, 0.066, 0.155, IRON, 1.0, 17)
    cyl((0.765, y, -0.84), 0, 0.023, 0.125, RADIATOR, 1.0, 16)
    cyl((0.781, y, -0.84), 0, 0.025, 0.038, ZINC, 1.0, 10)
    optional(96)
    bolt_circle((0.749, y, -0.84), 0, 0.178, 7,
                0.015, 0.023, BRIGHT, 0.19, 0.9)
    optional(0)
    cyl((0.11, y, -0.60), 0, 0.714, 0.101, LAG, 0.5, 12)
    cyl((0.48, y, -0.324), 2, 0.648, 0.139, LAG, 0.35, 14)
    for z in (-0.50, -0.34, -0.19):
        cyl((0.48, y, z), 2, 0.040, 0.153, STEEL, 0.4, 13)
    box((0.478, y, -0.991), (0.31, 0.355, 0.20), GREEN_D, 0.5, 0.03)

# Intake silencer, port-side charge-air branches and vertical tie pipes.
cyl((-0.70, -6.67, -0.82), 1, 0.920, 0.187, GREEN_D, 0.6, 15)
for i in range(15):
    y = -6.27 - 0.055 * i
    optional(58)
    cyl((-0.70, y, -0.82), 1, 0.017, 0.198, ZINC, 0.6, 11)
    optional(0)
cyl((-0.42, -6.19, -0.81), 0, 0.565, 0.158, GREEN_L, 0.65, 13)

for y in (-4.91, -5.15, -5.64, -5.88):
    cyl((-0.81, y, -0.759), 1, 0.082, 0.18, GREEN, 0.65, 12,
        (1.82, 1.0))
for y in (-4.53, -6.41):
    cyl((-0.90, y, -1.15), 2, 1.15, 0.041, STEEL, 0.8, 9)
    for z in (-0.69, -1.557):
        cyl((-0.90, y, z), 2, 0.076, 0.057, BRASS, 0.8, 9)

# Handrails remain within the original service-side envelope.
for a, b in ((-3.42, -4.63), (-6.06, -7.123)):
    for y in (a, b):
        cyl((-1.00, y, -2.32), 2, 1.01, 0.029, OCHRE, 1.0, 10)
        box((-0.945, y, -2.727), (0.16, 0.093, 0.176), GREEN_D, 0.8)
        optional(83)
        cyl((-1.00, y, -2.738), 2, 0.057, 0.052, ZINC, 0.9, 9)
        optional(0)
    for z in (-2.32, -1.82):
        rod((-1.00, a + 0.005, z), (-1.00, b - 0.005, z),
            0.029, OCHRE, 1.0, 10)
    box((-1.00, (a + b) / 2, -2.73), (0.05, abs(a - b), 0.16),
        GREEN_D, 0.8)

# ---------------------------------------------------------------------------
# Reduction gear, coupling and shaft-driven auxiliary machine.
# ---------------------------------------------------------------------------

box((0, -3.02, -2.67), (1.35, 1.32, 0.32), GREEN_D, 0.5, 0.074)
lathe((0, -3.02, -2.19), 1,
      [(-0.315, 0.508), (-0.254, 0.576),
       (-0.192, 0.600), (0.189, 0.600),
       (0.262, 0.574), (0.315, 0.507)],
      GREEN, 0.7, 23)
cyl((0, -3.40, -2.19), 1, 0.267, 0.544, GREEN_D, 0.65, 20)
cyl((0, -2.75, -2.19), 1, 0.11, 0.582, GREEN_L, 0.8, 21)
cyl((0, -2.64, -2.19), 1, 0.123, 0.460, GREEN_D, 0.8, 19)
cyl((0, -2.52, -2.19), 1, 0.204, 0.356, STEEL, 0.8, 18)
cyl((0, -2.32, -2.19), 1, 0.181, 0.253, IRON, 0.7, 15)
cyl((0, -1.89, -2.19), 1, 1.142, 0.132, BRIGHT, 0.65, 14)
cyl((0, -1.40, -2.19), 1, 0.226, 0.295, GREEN_D, 0.65, 15)
cyl((0, -1.62, -2.19), 1, 0.224, 0.226, ZINC, 0.7, 14)
box((0, -3.03, -1.76), (0.76, 0.71, 0.54), GREEN, 0.7, 0.080)
box((0, -3.03, -1.45), (0.83, 0.66, 0.092), GREEN_L, 0.7, 0.047)
optional(103)
bolt_circle((0, -2.688, -2.19), 1, 0.522, 12, 0.025, 0.027,
            ZINC, 0.10, 0.8)
optional(0)

ribbed_drum((0, -1.986, -2.12), 1, 0.875, 0.393, 0.435,
            13, GEN, 0.65, 13, (0.807, 1.0))
for y in (-1.53, -2.44):
    box((0, y, -2.30), (0.92, 0.055, 1.10), GEN_L, 0.6, 0.113, 1)
for x in (-0.43, 0.43):
    for z in (-2.47, -1.86):
        cyl((x, -1.98, z), 1, 0.921, 0.022, STEEL, 0.7, 8)

# Flat switchboard surfaces are reserved for the existing game fittings.
# The three retained breaker assemblies are intentionally absent.
box((0, -1.43, -1.38), (1.32, 0.18, 0.83),
    DARK, 0.65, 0.041, 1)
box((0, -1.531, -1.38), (1.25, 0.064, 0.74),
    CABINET, 0.9, 0.030, 1)
for x in (-0.60, 0.60):
    for z in (-1.68, -1.08):
        optional(70)
        nut((x, -1.570, z), 1, 0.015, 0.019, ZINC, 0.8)
        optional(0)
for x in (0.46, 0.40, 0.34, -0.46, -0.52, -0.58):
    cyl((x, -1.44, -2.30), 2, 1.10, 0.024, CABLE, 0.45, 7)

# Forward risers.
for s in (-1, 1):
    x = 1.35 * s
    cyl((x, -1.55, -1.51), 2, 2.60, 0.136,
        V_BLUE if s > 0 else V_RED, 0.65, 14)
    for z in (-2.651, -1.57, -0.47):
        cyl((x, -1.55, z), 2, 0.047, 0.151, ZINC, 0.6, 12)
        box((x, -1.429, z), (0.169, 0.245, 0.061), FRAME, 0.5)

# ---------------------------------------------------------------------------
# Two auxiliary diesel-generator sets.
# ---------------------------------------------------------------------------

for gen_index, cy in enumerate((-3.38, -5.96)):
    motor_y = cy + 0.72
    block_y = cy - 0.29
    box((2.64, cy, -2.69), (1.08, 2.34, 0.32),
        GEN, 0.65, 0.051)
    box((2.64, cy, -2.535), (1.036, 2.293, 0.073),
        DARK, 0.65, 0.031)
    for x in (2.174, 3.106):
        box((x, cy, -2.705), (0.096, 2.288, 0.242), GEN_L, 0.7)
    for dy in (-0.91, -0.23, 0.79):
        box((2.64, cy + dy, -2.513), (0.966, 0.148, 0.116),
            IRON, 0.6)
        optional(85)
        for x in (2.199, 3.08):
            nut((x, cy + dy, -2.445), 2, 0.026, 0.029, ZINC, 0.75)
        optional(0)

    box((2.64, block_y, -2.17), (0.92, 1.58, 0.80),
        GEN, 0.8, 0.077)
    box((2.64, block_y, -1.805), (0.944, 1.519, 0.091),
        GEN_L, 0.8, 0.043)
    box((2.64, block_y, -2.411), (0.955, 1.515, 0.129),
        GEN_L, 0.75, 0.034)

    # Alternator casing with machined cooling fins.
    ribbed_drum((2.64, motor_y, -2.14), 1, 0.715,
                0.404, 0.436, 11, GEN_L, 0.72, 14)
    cyl((2.64, motor_y + 0.363, -2.14), 1, 0.055,
        0.383, DARK, 0.75, 16)
    cyl((2.64, motor_y + 0.395, -2.14), 1, 0.035,
        0.324, RADIATOR, 0.75, 16)
    cyl((2.64, motor_y + 0.419, -2.14), 1, 0.032,
        0.128, GEN, 0.75, 13)
    cyl((2.64, motor_y - 0.358, -2.14), 1, 0.069,
        0.421, DARK, 0.7, 16)
    box((2.64, motor_y, -1.772), (0.448, 0.421, 0.184),
        GEN, 0.65, 0.042)
    box((2.64, motor_y, -1.675), (0.471, 0.445, 0.039),
        GEN_L, 0.65, 0.028)

    # Four independently cast heads, filters and injection lines.
    for k in range(4):
        y = cy + 0.13 - k * 0.32
        box((2.62, y, -1.69), (0.89, 0.296, 0.18),
            GEN_L, 0.8, 0.039)
        box((2.62, y, -1.592), (0.811, 0.267, 0.032),
            GEN, 0.8, 0.029)
        cyl((2.50, y, -1.54), 0, 0.31, 0.063,
            ZINC, 0.85, 9, (0.86, 1.07))
        lathe((2.21, y, -2.06), 2,
              [(-0.165, 0.063), (-0.146, 0.087),
               (0.130, 0.087), (0.155, 0.078)],
              CREAM, 1.0, 10)
        cyl((2.21, y, -1.902), 2, 0.048, 0.094, GEN_L, 0.9, 10)
        box((2.244, y, -1.905), (0.160, 0.111, 0.071), GEN_L, 0.8)
        optional(87)
        for x in (2.305, 2.932):
            nut((x, y, -1.569), 2, 0.019, 0.019, ZINC, 0.8)
        optional(0)

    cyl((2.35, cy - 0.20, -1.51), 1, 1.49, 0.081, GREEN_D, 0.8, 12)
    cyl((2.35, cy + 0.49, -0.78), 2, 1.51, 0.090, V_RED, 0.5, 12)
    for z in (-1.411, -0.87, -0.33):
        cyl((2.35, cy + 0.49, z), 2, 0.055, 0.108, ZINC, 0.5, 10)

    box((2.14, cy - 0.07, -1.51), (0.16, 0.92, 0.27),
        GEN_L, 1.0, 0.032, 0)
    box((2.058, cy - 0.07, -1.51), (0.024, 0.824, 0.207),
        CABINET, 1.0, 0.022, 0)
    # Cooler box, core and protection louvres fixed to the hull frames.
    box((3.01, cy, -1.05), (0.13, 1.51, 0.63), GEN, 0.5, 0.029, 0)
    box((2.941, cy, -1.05), (0.023, 1.456, 0.569), RADIATOR, 0.65)
    for j in range(11):
        z = -1.31 + 0.049 * j
        box((2.930, cy, z), (0.071, 1.441, 0.019),
            GEN_L, 0.65)
    for dy in (-0.655, 0.655):
        box((3.057, cy + dy, -1.05), (0.092, 0.079, 0.767),
            FRAME, 0.4)
    for dy in (-0.58, 0.58):
        box((2.985, cy + dy, -1.414), (0.099, 0.097, 0.24),
            GEN_D if False else GREEN_D, 0.45)

    # Steel return line inside the generator's existing side envelope.
    tube([(2.252, cy - 0.81, -2.339),
          (2.148, cy - 0.81, -2.339),
          (2.148, cy + 0.32, -2.339),
          (2.302, cy + 0.32, -2.339)],
         0.021, STEEL, 0.9, 8, 0.069, 2)
    for dy in (-0.71, -0.19, 0.26):
        box((2.172, cy + dy, -2.339), (0.087, 0.035, 0.069),
            GEN_L, 0.9)

# ---------------------------------------------------------------------------
# Port-side service tanks, switchgear and associated piping.
# ---------------------------------------------------------------------------

tank_ys = (-4.49, -5.31, -6.13, -6.95)
for i, y in enumerate(tank_ys):
    box((-2.97, y, -1.73), (1.09, 0.804, 2.22),
        TANK, 0.35, 0.051)
    box((-2.435, y, -1.73), (0.092, 0.798, 2.176),
        DARK, 0.65, 0.027, 0)
    box((-2.410, y, -1.72), (0.082, 0.780, 2.102),
        CABINET, 1.0, 0.024, 0)
    box((-2.44, y, -2.74), (0.151, 0.79, 0.16),
        GREEN_D, 0.8)
    for z in (-2.54, -2.48, -2.42, -2.36, -2.30, -2.18):
        box((-2.357, y, z), (0.049, 0.531, 0.021),
            FRAME, 1.0)
    # Door hinges and compression latches leave the broad faces clear.
    for z in (-0.868, -1.668, -2.524):
        cyl((-2.37, y + 0.372, z), 2, 0.104,
            0.018, ZINC, 1.0, 8)
    for z in (-0.986, -2.093):
        box((-2.351, y - 0.321, z), (0.036, 0.061, 0.113),
            IRON, 1.0, 0.012, 0)
        optional(83)
        nut((-2.329, y - 0.321, z), 0, 0.020, 0.022, BRIGHT)
        optional(0)
    for dy in (-0.19, 0.19):
        cyl((-2.62, y + dy, -0.37), 2, 0.542, 0.039,
            V_FUEL if dy < 0 else V_BLUE, 0.35, 9)
        cyl((-2.62, y + dy, -0.608), 2, 0.056, 0.063,
            BRASS, 0.5, 9)
    # No instrument faces or the three original breaker mechanisms.
    if i == 1:
        box((-2.324, y, -1.28), (0.097, 0.354, 0.537),
            DARK, 1.0, 0.038, 0)
        box((-2.268, y, -1.28), (0.019, 0.316, 0.491),
            CABINET, 1.0, 0.022, 0)

# ---------------------------------------------------------------------------
# Sea water and fuel transfer manifold, pump pair and handwheels.
# ---------------------------------------------------------------------------

box((-3.08, -2.71, -1.67), (0.12, 2.56, 2.34), FRAME, 0.5)
box((-2.95, -2.72, -2.71), (1.15, 2.52, 0.27),
    GREEN_D, 0.65, 0.056)
cyl((-2.72, -2.63, -2.11), 1, 2.602, 0.115, P_BLUE, 0.75, 13)
for y in (-1.64, -2.80, -3.78):
    cyl((-2.72, y, -2.11), 1, 0.051, 0.155, ZINC, 0.8, 13)

for index, y in enumerate((-2.23, -3.25)):
    mat = V_BLUE if index == 0 else V_FUEL
    box((-2.66, y, -2.40), (0.60, 0.71, 0.35),
        GEN, 0.9, 0.049)
    box((-2.66, y, -2.578), (0.65, 0.75, 0.060),
        IRON, 0.8)
    for z in (-2.49, -2.43, -2.37, -2.31):
        box((-2.35, y, z), (0.051, 0.55, 0.031), GEN_L, 1.0)
    # Pump volute and bolted casing.
    lathe((-2.557, y, -2.254), 0,
          [(-0.24, 0.133), (-0.151, 0.188),
           (0.105, 0.189), (0.152, 0.155),
           (0.184, 0.114)],
          GEN_L, 0.9, 13)
    cyl((-2.381, y, -2.254), 0, 0.047, 0.129,
        GREEN_D, 0.95, 12)
    optional(93)
    bolt_circle((-2.351, y, -2.254), 0, 0.098, 6,
                0.013, 0.022, STEEL, 0.15, 1.0)
    optional(0)
    cyl((-2.55, y, -1.53), 2, 1.411, 0.110, mat, 0.9, 13)
    for z in (-2.17, -1.92, -1.24, -0.89):
        cyl((-2.55, y, z), 2, 0.059, 0.136,
            ZINC, 0.9, 13)
    # Cast gate valve body, bolted bonnet and gland.
    lathe((-2.509, y, -1.52), 2,
          [(-0.265, 0.112), (-0.214, 0.143),
           (-0.118, 0.179), (0.102, 0.182),
           (0.194, 0.147), (0.265, 0.111)],
          GREEN if index == 0 else BUFF, 1.0, 14, (0.82, 1.0))
    cyl((-2.405, y, -1.52), 0, 0.165, 0.137, IRON, 1.0, 13)
    cyl((-2.316, y, -1.52), 0, 0.083, 0.111,
        BRASS, 1.0, 12)
    cyl((-2.263, y, -1.52), 0, 0.106, 0.024, BRIGHT, 1.0, 9)
    wheel((-2.225, y, -1.52), 0.133, RED if index == 0 else OCHRE)
    cyl((-2.428, y, -1.05), 0, 0.078, 0.132, GREEN_D, 0.9, 12)
    cyl((-2.393, y, -1.05), 0, 0.029, 0.109, ZINC, 0.9, 12)
    # Return elbow anchored to the backing plate.
    tube([(-2.55, y, -0.856), (-2.55, y, -0.745),
          (-2.88, y, -0.745), (-3.038, y, -0.813)],
         0.066, mat, 0.65, 10, 0.087, 3)
    box((-2.939, y, -1.586), (0.258, 0.116, 0.197),
        FRAME, 0.6)
    cyl((-2.803, y, -1.586), 0, 0.279, 0.058, ZINC, 0.65, 9)

for y in (-1.68, -3.77):
    box((-2.98, y, -0.93), (0.072, 0.221, 0.349),
        GREEN_D, 0.5, 0.024, 0)

# ---------------------------------------------------------------------------
# Fitted workbench, steel drawers, backboard and permanently mounted vice.
# ---------------------------------------------------------------------------

box((-2.84, -8.53, -2.401), (0.85, 1.78, 0.879),
    GREEN_D, 0.7, 0.036)
box((-2.79, -8.53, -1.94), (1.00, 1.92, 0.080),
    STEEL, 1.0, 0.023)
box((-2.792, -8.53, -1.987), (0.991, 1.90, 0.032),
    DARK, 0.85)
box((-3.00, -8.53, -1.23), (0.071, 1.83, 1.34),
    FRAME, 0.75, 0.033, 0)

for y in (-8.10, -8.96):
    for z in (-2.66, -2.48, -2.29, -2.11):
        box((-2.40, y, z), (0.052, 0.82, 0.16),
            GEN_L, 1.0, 0.016, 0)
        box((-2.366, y, z + 0.022), (0.022, 0.311, 0.046), DARK, 1.0)
        box((-2.348, y, z + 0.037), (0.024, 0.294, 0.026), STEEL, 1.0)
for j in range(12):
    box((-2.95, -8.53, -1.79 + 0.106 * j),
        (0.021, 1.77, 0.021), ZINC, 0.7)
for y in (-7.68, -9.38):
    box((-2.936, y, -1.23), (0.047, 0.042, 1.31),
        FRAME_LIGHT, 0.75)

# Vice bolted to a reinforced pad on the steel work surface.
box((-2.59, -8.92, -1.862), (0.255, 0.435, 0.092),
    IRON, 1.0, 0.027)
box((-2.59, -8.92, -1.789), (0.221, 0.401, 0.095),
    GEN, 1.0, 0.024)
cyl((-2.65, -8.91, -1.68), 1, 0.410, 0.091, GEN, 1.0, 12)
for y in (-9.056, -8.765):
    box((-2.601, y, -1.681), (0.246, 0.095, 0.183),
        GEN_L, 1.0, 0.022, 1)
    box((-2.602, y, -1.598), (0.246, 0.095, 0.039), STEEL, 1.0)
cyl((-2.65, -9.140, -1.68), 1, 0.092, 0.045, BRIGHT, 1.0, 9)
rod((-2.751, -9.179, -1.733), (-2.55, -9.179, -1.625),
    0.012, BRIGHT, 1.0, 8)
for y in (-9.065, -8.77):
    for x in (-2.68, -2.49):
        optional(82)
        nut((x, y, -1.808), 2, 0.018, 0.023, ZINC)
        optional(0)

# Fixed utility connections on the back edge of the bench.
for y in (-7.91, -8.13, -8.35):
    cyl((-2.64, y, -1.79), 2, 0.219, 0.070, GREEN_D, 0.9, 10)
    cyl((-2.64, y, -1.686), 2, 0.040, 0.075, ZINC, 0.9, 10)
    box((-2.804, y, -1.794), (0.32, 0.065, 0.079), FRAME, 0.65)

# ---------------------------------------------------------------------------
# Companionway stair and escape ladder.
# Original tread elevations and clear widths are retained.
# ---------------------------------------------------------------------------

steps_yz = [
    (-8.57, -2.64), (-8.40, -2.42), (-8.24, -2.21),
    (-8.07, -1.99), (-7.90, -1.78), (-7.73, -1.57),
    (-7.57, -1.35), (-7.40, -1.14), (-7.23, -0.92),
    (-7.07, -0.71)
]
for i, (y, z) in enumerate(steps_yz):
    thickness = 0.060 if i < 6 else 0.070
    box((1.68, y, z), (1.13, 0.23, thickness), TREAD, 1.0)
    box((1.68, y - 0.117, z + 0.004),
        (1.12, 0.023, 0.042), STEEL, 1.0)
    for x in (1.145, 2.215):
        optional(91)
        nut((x, y - 0.044, z + thickness * 0.5 + 0.004),
            2, 0.015, 0.017, ZINC)
        optional(0)

for x in (1.14, 2.22):
    bar((x, -8.656, -2.772), (x, -7.017, -0.664),
        0.064, 0.132, FRAME, 1.0, X)
    box((x, -8.628, -2.812), (0.094, 0.189, 0.067), FRAME, 1.0)
    tube([(x, -8.698, -2.781),
          (x, -8.698, -1.806),
          (x, -7.428, -0.210),
          (x, -7.428, -1.193)],
         0.032, OCHRE, 1.0, 11, 0.117, 4, importance=1.65)
    cyl((x, -7.80, -1.16), 2, 0.94, 0.029,
        OCHRE, 1.0, 10)
    for y, z in ((-8.696, -2.661), (-7.80, -1.597), (-7.43, -1.164)):
        cyl((x, y, z), 2, 0.091, 0.041, ZINC, 1.0, 9)

# Escape ladder on the aft bulkhead.
for x in (-0.485, 0.485):
    cyl((x, -9.87, -1.44), 2, 2.51, 0.030, OCHRE, 1.0, 10)
    for z in (-2.58, -1.57, -0.385):
        box((x, -9.937, z), (0.061, 0.145, 0.086),
            FRAME, 0.8)
        box((x, -9.990, z), (0.129, 0.033, 0.136),
            ZINC, 0.7)
        optional(75)
        nut((x, -9.968, z), 1, 0.018, 0.024, BRIGHT, 0.8)
        optional(0)
for z in (-2.59, -2.33, -2.06, -1.79, -1.53, -1.27, -1.00, -0.73, -0.47):
    cyl((0, -9.87, z), 0, 0.97, 0.025, STEEL, 1.0, 10)

# Bulkhead junction enclosures. Broad uninterrupted lids take game decals.
for y, direction in ((-1.34, -1), (-9.96, 1)):
    for x in (-0.76, 0.76):
        box((x, y, -1.02), (0.241, 0.082, 0.372),
            DARK, 0.7, 0.039, 1)
        box((x, y + direction * 0.044, -1.02),
            (0.195, 0.027, 0.319), BUFF, 0.8, 0.031, 1)
        optional(65)
        for z in (-1.142, -0.898):
            nut((x, y + direction * 0.063, z), 1,
                0.013, 0.017, BRIGHT, 0.85)
        optional(0)

# Additional genuine mounting details. These groups compete for the
# remaining budget after the principal equipment and walking surfaces.
for x in (-1.17, 1.17, -2.08, 2.08):
    for y in (-2.15, -3.09, -4.03, -4.97, -5.91, -6.85, -7.79, -8.73, -9.67):
        optional(54)
        nut((x, y + 0.046, -2.843), 2, 0.014, 0.014, ZINC, 1.0)
        optional(0)

for y in (-4.61, -6.17):
    for z in (-0.935, -1.565):
        optional(97)
        nut((-1.114, y, z), 0, 0.017, 0.023, BRIGHT, 1.0)
        optional(0)

for i, y in enumerate(head_ys):
    optional(61)
    tube([(0.807, y - 0.087, -1.493),
          (0.846, y - 0.087, -1.379),
          (0.846, y + 0.061, -1.247),
          (0.784, y + 0.061, -1.237)],
         0.012, COPPER, 0.9, 7, 0.032, 2)
    optional(0)

# ---------------------------------------------------------------------------
# Exact triangle budgeting.
# Primary geometry is retained. Secondary fittings are admitted in complete
# groups. Remaining triangles improve roundness, especially at hand height.
# ---------------------------------------------------------------------------

LIMIT = 30000

def job_cost(j, n=None):
    return j["rate"] * (j["n"] if n is None else n) + j["constant"]

mandatory = [j for j in jobs if j["priority"] == 0]
for j in mandatory:
    j["active"] = True

used = sum(job_cost(j) for j in mandatory)

# Conservative fallback for exceptionally dense profile collections.
# Only the round-section subdivision floor changes.
if used > LIMIT:
    candidates = sorted(
        [j for j in mandatory if j["rate"] and j["lo"] > 6
         and j["hi"] > j["lo"]],
        key=lambda j: j["weight"] / max(1, j["rate"])
    )
    for j in candidates:
        while j["n"] > 6 and used > LIMIT:
            j["n"] -= 1
            j["lo"] = j["n"]
            used -= j["rate"]
        if used <= LIMIT:
            break

assert used <= LIMIT, "Primary mesh exceeds the permitted triangle count"

groups = {}
for j in jobs:
    if j["priority"]:
        groups.setdefault(j["group"], []).append(j)

ordered_groups = sorted(
    groups.values(),
    key=lambda g: (-g[0]["priority"], g[0]["group"])
)
reserve = min(2700, max(0, int((LIMIT - used) * 0.40)))
for batch in ordered_groups:
    cost = sum(job_cost(j) for j in batch)
    if used + cost <= LIMIT - reserve:
        for j in batch:
            j["active"] = True
        used += cost

active = [j for j in jobs if j["active"]]
while True:
    best = None
    score = -1.0
    for j in active:
        if j["n"] >= j["hi"] or not j["rate"]:
            continue
        if used + j["rate"] > LIMIT:
            continue
        # Angular error decreases approximately with the square of n.
        value = (j["weight"] * (j["hi"] / j["n"]) ** 2
                 / (j["rate"] ** 0.64))
        if value > score:
            score = value
            best = j
    if best is None:
        break
    best["n"] += 1
    used += best["rate"]

# Fill any whole-group remainder after subdivision.
for batch in ordered_groups:
    if batch[0]["active"]:
        continue
    cost = sum(job_cost(j) for j in batch)
    if used + cost <= LIMIT:
        for j in batch:
            j["active"] = True
        used += cost

for j in jobs:
    if j["active"]:
        j["fn"](j["n"])

actual_triangles = sum(len(f) - 2 for f in faces)
assert actual_triangles == used
assert actual_triangles <= LIMIT

# ---------------------------------------------------------------------------
# Single static mesh. Disconnected components are individually closed solids.
# The coordinates are left unchanged, including the ship-relative origin.
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("NorthboundEngine")
mesh.from_pydata(verts, [], faces)
mesh.update()

obj = bpy.data.objects.new("NorthboundEngine", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

for poly, data in zip(mesh.polygons, face_data):
    poly.use_smooth = data[2]

sharp_attr = mesh.attributes.get("sharp_edge")
if sharp_attr is None:
    sharp_attr = mesh.attributes.new("sharp_edge", 'BOOLEAN', 'EDGE')
for edge in mesh.edges:
    a, b = edge.vertices
    sharp_attr.data[edge.index].value = (min(a, b), max(a, b)) in sharp

detail_attr = mesh.attributes.new("detail", 'FLOAT', 'FACE')
coat_attr = mesh.attributes.new("coat", 'FLOAT_COLOR', 'FACE')
spec_attr = mesh.attributes.new("surface_data", 'FLOAT_VECTOR', 'FACE')
ring_attr = mesh.attributes.new("pipe_paint", 'FLOAT_COLOR', 'FACE')
border_a = mesh.attributes.new("edge_a", 'FLOAT_VECTOR', 'CORNER')
border_b = mesh.attributes.new("edge_b", 'FLOAT_VECTOR', 'CORNER')

# Reacquire attributes after creating all custom layers.
detail_attr = mesh.attributes["detail"]
coat_attr = mesh.attributes["coat"]
spec_attr = mesh.attributes["surface_data"]
ring_attr = mesh.attributes["pipe_paint"]
border_a = mesh.attributes["edge_a"]
border_b = mesh.attributes["edge_b"]

for poly, data in zip(mesh.polygons, face_data):
    mat, detail, smooth, border = data
    rgb, metal, rough, kind, ring = mat
    idx = poly.index
    detail_attr.data[idx].value = detail
    coat_attr.data[idx].color = (*rgb, 1.0)
    spec_attr.data[idx].vector = (metal, rough, kind)
    ring_attr.data[idx].color = (*ring, 1.0)
    for loop_index, distances in zip(poly.loop_indices, border):
        border_a.data[loop_index].vector = (
            max(0.0, distances[0]), max(0.0, distances[1]), 0.0)
        border_b.data[loop_index].vector = (
            max(0.0, distances[2]), max(0.0, distances[3]), 0.0)

mesh.update()

# ---------------------------------------------------------------------------
# One procedural material and one Principled surface.
# Object-space texture scale is measured directly in metres.
# All wear, paint bands, tread pattern, fine joints and surface grain are
# generated in the four bakeable channels.
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("NorthboundEngine_Surface")
material.use_nodes = True
mesh.materials.append(material)
tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_index = 0

def node(node_type, name=None):
    global node_index
    nd = nodes.new(node_type)
    if name:
        nd.name = name
        nd.label = name
    nd.location = ((node_index % 13) * 205 - 1450,
                   -(node_index // 13) * 245)
    node_index += 1
    return nd

def connect(socket, value):
    if hasattr(value, "is_output"):
        links.new(value, socket)
    else:
        socket.default_value = value

def scalar(operation, a, b=None, clamp=False):
    nd = node("ShaderNodeMath")
    nd.operation = operation
    nd.use_clamp = clamp
    connect(nd.inputs[0], a)
    if b is not None:
        connect(nd.inputs[1], b)
    return nd.outputs[0]

def add(a, b):
    return scalar('ADD', a, b)

def sub(a, b):
    return scalar('SUBTRACT', a, b)

def mul(a, b):
    return scalar('MULTIPLY', a, b)

def div(a, b):
    return scalar('DIVIDE', a, b)

def absolute(a):
    return scalar('ABSOLUTE', a)

def minimum(a, b):
    return scalar('MINIMUM', a, b)

def maximum(a, b):
    return scalar('MAXIMUM', a, b)

def saturate(a):
    return scalar('MULTIPLY', a, 1.0, True)

def inverse(a):
    return sub(1.0, a)

def greater(a, b):
    return scalar('GREATER_THAN', a, b)

def less(a, b):
    return scalar('LESS_THAN', a, b)

def fract(a):
    return scalar('FRACT', a)

def sine(a):
    return scalar('SINE', a)

def remap(a, lo, hi):
    return saturate(div(sub(a, lo), hi - lo))

def mix_scalar(f, a, b):
    return add(a, mul(f, sub(b, a)))

def color_mix(f, a, b, blend='MIX'):
    nd = node("ShaderNodeMixRGB")
    nd.blend_type = blend
    connect(nd.inputs[0], f)
    connect(nd.inputs[1], a)
    connect(nd.inputs[2], b)
    return nd.outputs[0]

def rgba(r, g, b):
    return (r, g, b, 1.0)

def vector_math(operation, a, b):
    nd = node("ShaderNodeVectorMath")
    nd.operation = operation
    connect(nd.inputs[0], a)
    connect(nd.inputs[1], b)
    return nd.outputs[0]

def separate(v):
    nd = node("ShaderNodeSeparateXYZ")
    connect(nd.inputs[0], v)
    return tuple(nd.outputs[i] for i in range(3))

def attribute(name, output):
    nd = node("ShaderNodeAttribute", name)
    nd.attribute_name = name
    return nd.outputs[output]

def noise(v, scale, detail=3.0, rough=0.63, distortion=0.0, name=None):
    nd = node("ShaderNodeTexNoise", name)
    nd.noise_dimensions = '3D'
    connect(nd.inputs["Vector"], v)
    nd.inputs["Scale"].default_value = scale
    nd.inputs["Detail"].default_value = detail
    nd.inputs["Roughness"].default_value = rough
    nd.inputs["Distortion"].default_value = distortion
    return nd.outputs["Fac"]

def kind_mask(k):
    return less(absolute(sub(kind, float(k))), 0.25)

def periodic_distance(a):
    return absolute(sub(fract(a), 0.5))

def smooth_bar(coord, half_width, feather):
    return inverse(remap(absolute(coord), half_width, half_width + feather))

def band_mask(coord, period, phase):
    q = add(div(coord, period), phase)
    d = periodic_distance(q)
    wide = inverse(remap(d, 0.039, 0.041))
    narrow = inverse(remap(absolute(sub(d, 0.064)), 0.008, 0.010))
    return maximum(wide, narrow)

coord = node("ShaderNodeTexCoord", "Vessel space in metres").outputs["Object"]
x, y, z = separate(coord)
coat = attribute("coat", "Color")
metal, rough, kind = separate(attribute("surface_data", "Vector"))
pipe_color = attribute("pipe_paint", "Color")
ea0, ea1, unused_a = separate(attribute("edge_a", "Vector"))
eb0, eb1, unused_b = separate(attribute("edge_b", "Vector"))
edge_distance = minimum(minimum(ea0, ea1), minimum(eb0, eb1))

is_deck = kind_mask(1)
is_pipe_y = kind_mask(2)
is_pipe_z = kind_mask(3)
is_lag = kind_mask(4)
is_core = kind_mask(5)
is_rubber = kind_mask(6)
is_steel = kind_mask(7)
is_wall = kind_mask(8)
is_gutter = kind_mask(9)
is_cable = kind_mask(10)
is_soft = maximum(maximum(is_lag, is_rubber), is_cable)
is_floor = maximum(is_deck, is_gutter)
paintable = mul(inverse(is_soft), inverse(is_core))

large = noise(coord, 0.77, 4.1, 0.66, 0.22, "Uneven old paint")
medium = noise(coord, 4.7, 4.5, 0.69, 0.38, "Touch ups and oil")
fine = noise(coord, 37.0, 3.4, 0.68, 0.17, "Salt and pitting")
micro = noise(coord, 181.0, 2.8, 0.68, 0.08, "Steel grain")
chips = noise(coord, 76.0, 3.5, 0.72, 0.31, "Broken paint edges")

run_coord = vector_math('MULTIPLY', coord, (13.1, 12.7, 0.92))
run_coord = vector_math('ADD', run_coord, (17.21, -8.34, 3.45))
runs = noise(run_coord, 1.75, 3.6, 0.65, 0.51, "Rust and wash streaks")

scratch_coord = vector_math('MULTIPLY', coord, (2.1, 82.0, 44.0))
scratch_coord = vector_math('ADD', scratch_coord, (9.27, 3.81, -1.76))
scratches = noise(scratch_coord, 3.1, 2.0, 0.61, 0.14, "Scuffed metal")

# Identification paint. Longitudinal and vertical pipe runs have independent
# phase offsets, while all mechanical joint geometry remains unpainted steel.
phase_y = mul(sine(add(mul(x, 13.7), 1.6)), 0.19)
phase_z = mul(sine(add(mul(y, 8.33), mul(x, 3.07))), 0.16)
bands_y = band_mask(y, 1.649, add(phase_y, 0.19))
bands_z = band_mask(z, 0.831, add(phase_z, 0.37))
bands = maximum(mul(is_pipe_y, bands_y), mul(is_pipe_z, bands_z))
base = color_mix(bands, coat, pipe_color)

# Broad coat variation, fading and patches of slightly newer paint.
fade = remap(add(mul(large, 0.69), mul(medium, 0.31)), 0.26, 0.73)
base = color_mix(mul(fade, 0.18), base, rgba(0.75, 0.77, 0.71), 'MULTIPLY')
patch = mul(remap(medium, 0.56, 0.64), remap(large, 0.35, 0.60))
base = color_mix(mul(patch, 0.24), base, rgba(1.23, 1.16, 1.10), 'MULTIPLY')
chalk = mul(remap(large, 0.52, 0.77), paintable)
base = color_mix(mul(chalk, 0.11), base, rgba(0.65, 0.67, 0.60))

# Proximity to the real edges of cut plate, castings and cylindrical spans.
edge_width = add(0.0027, mul(medium, 0.0145))
edge = inverse(remap(div(edge_distance, edge_width), 0.18, 1.06))
seam = inverse(remap(edge_distance, 0.0003, 0.0027))
edge_breakup = remap(add(mul(chips, 0.64), mul(fine, 0.36)), 0.375, 0.635)
edge_wear = mul(mul(edge, edge_breakup), paintable)
primer = mul(edge_wear, 0.76)
base = color_mix(primer, base, rgba(0.211, 0.112, 0.065))
bare = mul(edge_wear, remap(chips, 0.45, 0.69))
bare = maximum(bare, mul(mul(remap(scratches, 0.715, 0.78), paintable), 0.46))
base = color_mix(bare, base, rgba(0.316, 0.343, 0.338))

# Gravity-aligned staining. Position and multi-scale noise give every side
# different runs, tide marks and accumulated oily grime.
low = inverse(remap(z, -2.84, -2.06))
run_mask = mul(remap(runs, 0.56, 0.74), remap(large, 0.30, 0.66))
rust_seed = maximum(mul(edge, remap(fine, 0.44, 0.70)),
                    mul(run_mask, add(0.27, mul(low, 0.42))))
rust = mul(mul(rust_seed, paintable), inverse(mul(is_steel, 0.78)))
rust = mul(rust, inverse(mul(is_floor, 0.54)))
rust_tone = color_mix(remap(fine, 0.37, 0.67),
                      rgba(0.090, 0.036, 0.015),
                      rgba(0.328, 0.107, 0.029))
base = color_mix(mul(rust, 0.74), base, rust_tone)

oil = mul(remap(add(mul(medium, 0.65), mul(large, 0.35)), 0.46, 0.69),
          add(0.11, mul(low, 0.64)))
oil = maximum(oil, mul(mul(edge, inverse(edge_breakup)), 0.38))
oil = mul(oil, inverse(mul(is_lag, 0.74)))
base = color_mix(oil, base, rgba(0.327, 0.315, 0.252), 'MULTIPLY')

salt = mul(remap(add(mul(fine, 0.67), mul(micro, 0.33)), 0.60, 0.73),
           remap(large, 0.39, 0.70))
salt = mul(salt, add(0.10, mul(is_wall, 0.16)))
base = color_mix(salt, base, rgba(0.688, 0.683, 0.559))

# Alternating diagonal raised chequers on standing surfaces.
# Cells are staggered, with rounded elongated diamonds in the normal map.
gx = div(x, 0.055)
gy = div(y, 0.055)
cx = sub(fract(gx), 0.5)
cy = sub(fract(gy), 0.5)
parity = greater(mul(sine(mul(gx, PI)), sine(mul(gy, PI))), 0.0)
long_axis = mix_scalar(parity, add(cx, cy), sub(cx, cy))
short_axis = mix_scalar(parity, sub(cx, cy), add(cx, cy))
diamond_field = add(mul(absolute(long_axis), 1.57),
                    mul(absolute(short_axis), 7.3))
diamond = inverse(remap(diamond_field, 0.71, 1.035))
geometry = node("ShaderNodeNewGeometry", "Surface direction")
nx, ny, nz = separate(geometry.outputs["Normal"])
upward = remap(nz, 0.75, 0.96)
chequer = mul(mul(diamond, is_deck), upward)
boot_wear = mul(chequer, add(0.21, mul(medium, 0.33)))
base = color_mix(boot_wear, base, rgba(0.412, 0.437, 0.428))

# Recessed drainage slots, radiator fins, insulation wraps and brushed grain.
slots = smooth_bar(sub(fract(mul(y, 31.0)), 0.5), 0.175, 0.055)
slots = mul(slots, mul(is_gutter, upward))
slots = mul(slots, remap(edge_distance, 0.009, 0.019))
base = color_mix(mul(slots, 0.87), base, rgba(0.022, 0.030, 0.030))

core_axis = add(mul(y, 87.0), mul(x, 81.0))
core_fins = smooth_bar(sub(fract(core_axis), 0.5), 0.11, 0.075)
core_cross = smooth_bar(sub(fract(mul(z, 41.0)), 0.5), 0.045, 0.040)
core_pattern = mul(maximum(core_fins, core_cross), is_core)
base = color_mix(mul(core_pattern, 0.69), base, rgba(0.223, 0.246, 0.230))

wrap_coord = add(mul(y, 4.43), mul(z, 0.23))
wrap_joint = mul(smooth_bar(sub(fract(wrap_coord), 0.5), 0.009, 0.013),
                 is_lag)
cloth = noise(vector_math('MULTIPLY', coord, (1.0, 0.38, 1.0)),
              134.0, 2.0, 0.57, 0.12, "Insulation weave")
base = color_mix(mul(wrap_joint, 0.46), base, rgba(0.157, 0.136, 0.103))
base = color_mix(mul(mul(is_lag, cloth), 0.15),
                 base, rgba(0.79, 0.74, 0.61))

# Millimetre-scale seam dirt and fine weld discoloration.
seam_dark = mul(seam, mul(inverse(bare), 0.21))
base = color_mix(seam_dark, base, rgba(0.061, 0.067, 0.056))
tiny_grain = mul(sub(micro, 0.5), 0.12)
base = color_mix(saturate(add(0.36, tiny_grain)),
                 base, rgba(0.949, 0.962, 0.957), 'MULTIPLY')

# Bakeable metallic and roughness channels.
metal_final = mix_scalar(bands, metal, 0.29)
metal_final = mix_scalar(bare, metal_final, 0.91)
metal_final = mix_scalar(boot_wear, metal_final, 0.92)
metal_final = mix_scalar(rust, metal_final, 0.19)
metal_final = mix_scalar(salt, metal_final, 0.10)
metal_final = saturate(metal_final)

rough_final = add(rough, mul(sub(medium, 0.50), 0.217))
rough_final = add(rough_final, mul(sub(micro, 0.50), 0.085))
rough_final = mix_scalar(bare, rough_final, 0.279)
rough_final = mix_scalar(boot_wear, rough_final, 0.251)
rough_final = mix_scalar(rust, rough_final, 0.764)
rough_final = mix_scalar(salt, rough_final, 0.665)
rough_final = mix_scalar(oil, rough_final, 0.246)
rough_final = maximum(0.17, minimum(0.87, rough_final))

# Fine height variation is converted to normals only.
grain_height = add(mul(sub(micro, 0.5), 0.068),
                   mul(sub(fine, 0.5), 0.084))
grain_height = add(grain_height, mul(mul(is_lag, sub(cloth, 0.5)), 0.134))
grain_height = add(grain_height, mul(mul(is_steel, sub(scratches, 0.5)), 0.058))
grain_height = sub(grain_height, mul(bare, 0.083))
grain_height = sub(grain_height, mul(rust, 0.066))
grain_height = add(grain_height, mul(salt, 0.071))
grain_height = sub(grain_height, mul(seam, 0.11))

fine_bump = node("ShaderNodeBump", "Paint grain, chips and abrasion")
fine_bump.inputs["Strength"].default_value = 0.41
fine_bump.inputs["Distance"].default_value = 0.0016
connect(fine_bump.inputs["Height"], grain_height)

formed_height = add(mul(chequer, 0.81), mul(core_pattern, 0.25))
formed_height = sub(formed_height, mul(slots, 0.69))
formed_height = sub(formed_height, mul(wrap_joint, 0.26))
formed_bump = node("ShaderNodeBump", "Tread, insulation and cooler relief")
formed_bump.inputs["Strength"].default_value = 0.84
formed_bump.inputs["Distance"].default_value = 0.0032
connect(formed_bump.inputs["Height"], formed_height)
connect(formed_bump.inputs["Normal"], fine_bump.outputs["Normal"])

bsdf = node("ShaderNodeBsdfPrincipled", "Weathered marine machinery")
connect(bsdf.inputs["Base Color"], base)
connect(bsdf.inputs["Metallic"], metal_final)
connect(bsdf.inputs["Roughness"], rough_final)
connect(bsdf.inputs["Normal"], formed_bump.outputs["Normal"])
output = node("ShaderNodeOutputMaterial", "Baked surface source")
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

bsdf.location = (1580, -640)
output.location = (1920, -640)
formed_bump.location = (1320, -1070)
fine_bump.location = (1080, -1280)

# Final topology and budget verification. No modifiers, UV layers, moving
# children, cameras, lights or separate objects are created.
mesh.update()
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 30000
assert len(mesh.materials) == 1
assert mesh.attributes["detail"].domain == 'FACE'
assert mesh.attributes["detail"].data_type == 'FLOAT'
assert len(mesh.uv_layers) == 0
