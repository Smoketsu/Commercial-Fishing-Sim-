import bpy
import bmesh
import mathutils
import math
import random
from mathutils import Vector

random.seed(731942)
rng = random.Random(731942)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
V = Vector

X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))

LIMIT = 8120  # before the hidden faces are dropped; under 8000 after

# HarborTug
# Marine coordinates, metres, waterline z=0, bow facing -Y.
# Empty mast mounting plate terminates at z=7.480.
#
# Triangle savings are taken from buried porthole backs, funnel bases,
# the capstan foot and the underside of the radar pedestal.

verts = []
faces = []
face_mats = []
face_detail = []
face_smooth = []
face_local = []
face_recess = []
point_local = []
point_wear = []
point_normal = []
triangle_count = 0


# ---------------------------------------------------------------------
# Closed mesh fabrication
# ---------------------------------------------------------------------

def vert(p, wear=0.35, local=(0, 0, 0), normal=None):
    verts.append(V(p))
    point_local.append(tuple(local))
    point_wear.append(float(wear))
    point_normal.append(
        tuple(V(normal).normalized()) if normal is not None
        else (0.0, 0.0, 0.0)
    )
    return len(verts) - 1


def face(ids, mat, detail=1.0, smooth=False, local=None, recess=None):
    global triangle_count
    ids = list(ids)
    if len(ids) < 3 or len(ids) != len(set(ids)):
        raise ValueError("Degenerate polygon")
    faces.append(ids)
    face_mats.append(mat)
    face_detail.append(float(detail))
    face_smooth.append(bool(smooth))
    face_local.append(list(local) if local is not None else None)
    face_recess.append(list(recess) if recess is not None else None)
    triangle_count += len(ids) - 2


def begin():
    return len(faces)


def finish(start):
    origin = verts[faces[start][0]]
    volume = 0.0
    for ids in faces[start:]:
        a = verts[ids[0]] - origin
        for i in range(1, len(ids) - 1):
            b = verts[ids[i]] - origin
            c = verts[ids[i + 1]] - origin
            volume += a.dot(b.cross(c))

    if abs(volume) < 1.0e-13:
        raise ValueError("Zero-volume component")

    if volume < 0.0:
        for i in range(start, len(faces)):
            faces[i].reverse()
            if face_local[i] is not None:
                face_local[i].reverse()
            if face_recess[i] is not None:
                face_recess[i].reverse()


def pick(value, i):
    return value[i] if isinstance(value, (tuple, list)) else value


def bridge(a, b, mat, detail=1.0, smooth=True, reverse=False):
    if len(a) != len(b):
        raise ValueError("Section size mismatch")
    for i in range(len(a)):
        j = (i + 1) % len(a)
        ids = [a[i], a[j], b[j], b[i]]
        if reverse:
            ids.reverse()
        face(ids, mat, detail, smooth)


def transition(a, b, mat, detail, closed=True, reverse=False,
               period=None, smooth=True):
    aa = list(a)
    bb = list(b)

    if closed:
        end = HN if period is None else period
        aa.append((end, aa[0][1]))
        bb.append((end, bb[0][1]))

    i = 0
    j = 0
    while i < len(aa) - 1 or j < len(bb) - 1:
        na = aa[i + 1][0] if i + 1 < len(aa) else float("inf")
        nb = bb[j + 1][0] if j + 1 < len(bb) else float("inf")

        if abs(na - nb) < 1.0e-8:
            ids = [aa[i][1], aa[i + 1][1], bb[j + 1][1], bb[j][1]]
            i += 1
            j += 1
        elif na < nb:
            ids = [aa[i][1], aa[i + 1][1], bb[j][1]]
            i += 1
        else:
            ids = [aa[i][1], bb[j + 1][1], bb[j][1]]
            j += 1

        if reverse:
            ids.reverse()
        face(ids, mat, detail, smooth)


def circular_transition(a, b, mat, detail=1.0, reverse=False,
                        smooth=True):
    if len(a) == len(b):
        bridge(a, b, mat, detail, smooth, reverse)
        return
    aa = [(i / len(a), vi) for i, vi in enumerate(a)]
    bb = [(i / len(b), vi) for i, vi in enumerate(b)]
    transition(aa, bb, mat, detail, True, reverse, 1.0, smooth)


def loft(rings, mats, detail=1.0, smooth=True, bottom=None,
         top=None, caps=None):
    start = begin()

    for i in range(len(rings) - 1):
        circular_transition(rings[i], rings[i + 1],
                            pick(mats, i), pick(detail, i),
                            False, pick(smooth, i))

    bm = pick(mats, 0) if bottom is None else bottom
    tm = pick(mats, len(rings) - 2) if top is None else top

    if caps is None:
        db = pick(detail, 0)
        dt = pick(detail, len(rings) - 2)
    elif isinstance(caps, (tuple, list)):
        db, dt = caps
    else:
        db = dt = caps

    face(reversed(rings[0]), bm, db)
    face(rings[-1], tm, dt)
    finish(start)


def basis(axis):
    w = V(axis).normalized()
    ref = Z if abs(w.z) < 0.92 else X
    u = ref.cross(w).normalized()
    v = w.cross(u).normalized()
    return u, v, w


def circle(p, u, v, radius, n, wear=0.45, phase=0.0,
           ry=None, local_scale=None, local_z=0.0,
           radial_normals=False):
    p = V(p)
    ry = radius if ry is None else ry
    out = []
    for i in range(n):
        angle = phase + TAU * i / n
        c, q = cos(angle), sin(angle)
        local = ((c * local_scale, q * local_scale, local_z)
                 if local_scale is not None else (0, 0, 0))
        nr = u * c + v * q if radial_normals else None
        out.append(vert(p + u * (radius * c) + v * (ry * q),
                        wear, local, nr))
    return out


def turned(origin, axis, profile, n, mats, detail=1.0, smooth=True,
           bottom=None, top=None, caps=None, phase=0.0):
    u, v, w = basis(axis)
    origin = V(origin)
    rings = []
    for i, item in enumerate(profile):
        distance, radius = item[:2]
        wear = item[2] if len(item) > 2 else 0.48
        count = pick(n, i)
        rings.append(circle(
            origin + w * distance, u, v, radius, count,
            wear, phase, radial_normals=(len(profile) == 2)
        ))
    loft(rings, mats, detail, smooth, bottom, top, caps)
    return rings


def lathe(x, y, profile, n, mats, detail=1.0, smooth=True,
          bottom=None, top=None, caps=None, phase=0.0):
    return turned((x, y, 0), Z, profile, n, mats, detail,
                  smooth, bottom, top, caps, phase)


def rod(a, b, r, mat, n=6, detail=1.0, end_radius=None,
        wear=0.64, phase=0.0):
    a, b = V(a), V(b)
    length = (b - a).length
    if length < 1.0e-7:
        raise ValueError("Zero-length rod")
    r2 = r if end_radius is None else end_radius
    turned(a, b - a, [(0, r, wear), (length, r2, wear)],
           n, mat, detail, True, caps=detail, phase=phase)


def sweep(path, radii, n, mat, detail=1.0, wear=0.72,
          rope=False, ref=None):
    pts = [V(p) for p in path]
    if not isinstance(radii, (tuple, list)):
        radii = [radii] * len(pts)

    first = (pts[1] - pts[0]).normalized()
    previous = basis(first)[0] if ref is None else V(ref)
    distance = 0.0
    rings = []

    for i, p in enumerate(pts):
        if i == 0:
            t = first
        elif i == len(pts) - 1:
            t = (p - pts[i - 1]).normalized()
        else:
            t = ((p - pts[i - 1]).normalized()
                 + (pts[i + 1] - p).normalized()).normalized()

        if i:
            distance += (p - pts[i - 1]).length

        u = previous - t * previous.dot(t)
        if u.length < 0.001:
            u = basis(t)[0]
        u.normalize()
        v = t.cross(u).normalized()
        previous = u
        ring = []

        for j in range(n):
            angle = TAU * j / n
            nr = u * cos(angle) + v * sin(angle)
            local = (distance, cos(angle), sin(angle)) if rope else (0, 0, 0)
            ring.append(vert(p + nr * radii[i], wear, local, nr))
        rings.append(ring)

    loft(rings, mat, detail, True, caps=detail)


def plate(points, offset, mat, detail=1.0, wear=0.74,
          top=None, bottom=None):
    off = V(offset) * 0.5
    a = [vert(V(p) - off, wear) for p in points]
    b = [vert(V(p) + off, wear) for p in points]
    loft([a, b], mat, detail, False, bottom, top,
         (min(detail, 0.25), detail))


def clipped_rectangle(x, y, width, length, cut):
    a, b = width * 0.5, length * 0.5
    c = min(cut, a * 0.82, b * 0.82)
    return [(x - a + c, y - b), (x + a - c, y - b),
            (x + a, y - b + c), (x + a, y + b - c),
            (x + a - c, y + b), (x - a + c, y + b),
            (x - a, y + b - c), (x - a, y - b + c)]


def horizontal_plate(plan0, z0, z1, mat, detail=0.5):
    plate([(x, y, (z0 + z1) * 0.5) for x, y in plan0],
          (0, 0, z1 - z0), mat, detail)


def rounded_plan(width, front, back, rf, lf, rb, lb, steps=4,
                 with_normals=False):
    a = width * 0.5
    out = []
    normals0 = []
    corners = [
        (a - rf, front + lf, rf, lf, -PI / 2),
        (a - rb, back - lb, rb, lb, 0),
        (-a + rb, back - lb, rb, lb, PI / 2),
        (-a + rf, front + lf, rf, lf, PI)
    ]
    for cx, cy, rx, ry, start in corners:
        for k in range(steps + 1):
            angle = start + PI * 0.5 * k / steps
            out.append((cx + rx * cos(angle), cy + ry * sin(angle)))
            normals0.append(V((cos(angle) / rx,
                               sin(angle) / ry, 0)).normalized())
    return (out, normals0) if with_normals else out


def plan_ring(plan0, z, sx=1.0, sy=1.0, cy=0.0,
              wear=0.4, shift=0.0, normals0=None):
    result = []
    for i, (x, y) in enumerate(plan0):
        nr = None
        if normals0 is not None:
            a = normals0[i]
            nr = V((a.x / sx, a.y / sy, a.z)).normalized()
        result.append(vert((x * sx, cy + (y - cy) * sy + shift, z),
                           wear, normal=nr))
    return result


def torus(center, axis, major, minor, n, m, mat, detail=1.0,
          oval=1.0, phase=0.0, flatten=1.0):
    center = V(center)
    u, v, w = basis(axis)
    rows = []
    for i in range(n):
        a = TAU * i / n + phase
        radial = (u * cos(a) + v * sin(a)).normalized()
        p = center + major * (u * cos(a) + v * (sin(a) * oval))
        ring = []
        for j in range(m):
            b = TAU * j / m
            offset = radial * cos(b) + w * (sin(b) * flatten)
            normal = (radial * cos(b)
                      + w * (sin(b) / flatten)).normalized()
            ring.append(vert(p + offset * minor, 0.84,
                             (cos(a), sin(a), sin(b)), normal))
        rows.append(ring)
    start = begin()
    for i in range(n):
        bridge(rows[i], rows[(i + 1) % n], mat, detail, True)
    finish(start)


def chain_link(a, b, side, half_width, wire=0.022, n=6):
    a, b = V(a), V(b)
    long_axis = (b - a).normalized()
    side = V(side)
    side = (side - long_axis * side.dot(long_axis)).normalized()
    normal = long_axis.cross(side).normalized()
    center = (a + b) * 0.5
    half_length = (b - a).length * 0.5
    rings = []

    for i in range(n):
        angle = TAU * i / n
        c, q = cos(angle), sin(angle)
        p = center + long_axis * (half_length * c) + side * (half_width * q)
        r = (long_axis * (c / half_length)
             + side * (q / half_width)).normalized()
        ring = []
        for j in range(3):
            b0 = TAU * j / 3
            nr = r * cos(b0) + normal * sin(b0)
            ring.append(vert(p + nr * wire, 0.96, normal=nr))
        rings.append(ring)

    start = begin()
    for i in range(n):
        bridge(rings[i], rings[(i + 1) % n], "Chain", 1.0, True)
    finish(start)


# ---------------------------------------------------------------------
# Displacement hull, rubbing strake, bulwarks and freeing ports
# ---------------------------------------------------------------------

original_half = [
    (0.000, -5.450),
    (0.474, -5.399),
    (0.914, -5.269),
    (1.288, -5.042),
    (1.600, -4.704),
    (1.871, -4.143),
    (2.072, -3.375),
    (2.222, -2.340),
    (2.342, -1.650),
    (2.402, -0.900),
    (2.420, -0.150),
    (2.417, 0.630),
    (2.395, 1.380),
    (2.348, 2.140),
    (2.237, 2.930),
    (2.020, 3.610),
    (1.706, 4.085),
    (1.242, 4.411),
    (0.837, 4.558),
    (0.422, 4.632),
    (0.000, 4.650)
]

half_hull = []
old_index = {}

for i in range(20):
    old_index[i] = len(half_hull)
    half_hull.append(original_half[i])
    if i < 5 or i >= 15:
        p1 = V(original_half[i])
        p2 = V(original_half[i + 1])
        p0 = (V((-original_half[1][0], original_half[1][1]))
              if i == 0 else V(original_half[i - 1]))
        p3 = (V((-original_half[19][0], original_half[19][1]))
              if i == 19 else V(original_half[i + 2]))
        half_hull.append(tuple((p1 + p2) * 0.5625 - (p0 + p3) * 0.0625))

old_index[20] = len(half_hull)
half_hull.append(original_half[-1])

plan = half_hull + [(-x, y) for x, y in reversed(half_hull[1:-1])]
HN = len(plan)


def sheer(y):
    f = max(0.0, (-y - 1.27) / 4.18)
    a = max(0.0, (y - 1.23) / 3.42)
    return 1.389 + 0.265 * f ** 2.06 + 0.103 * a ** 2.20


def bulwark(y):
    f = max(0.0, (-y - 1.50) / 3.95)
    a = max(0.0, (y - 1.75) / 2.90)
    return sheer(y) + 0.375 + 0.184 * f ** 1.68 + 0.135 * a ** 2


def hull_side(y):
    for i in range(len(half_hull) - 1):
        x0, y0 = half_hull[i]
        x1, y1 = half_hull[i + 1]
        if y0 <= y <= y1 and y1 - y0 > 1.0e-8:
            t = (y - y0) / (y1 - y0)
            return x0 + t * (x1 - x0), (x1 - x0) / (y1 - y0)
    return 0.0, 0.0


normals = []
arc = [0.0]

for i in range(HN):
    a = V(plan[i - 1])
    b = V(plan[i])
    c = V(plan[(i + 1) % HN])
    t = ((b - a).normalized() + (c - b).normalized()).normalized()
    normals.append(V((t.y, -t.x)))
    if i:
        arc.append(arc[-1] + (b - a).length)

perimeter = arc[-1] + (V(plan[0]) - V(plan[-1])).length

hrows = [[] for _ in range(12)]
stations = [[] for _ in range(5)]
bottom_extra = {26, 29, 31, 34}
bilge_extra = {25, 29, 31, 35}

for i, (x, y) in enumerate(plan):
    h = sheer(y)
    cap = bulwark(y)
    f = max(0.0, (-y - 1.95) / 3.5)
    a = max(0.0, (y - 1.95) / 2.70)
    e = max(f, a)
    l = y + 0.4
    n = normals[i]
    along = min(arc[i], perimeter - arc[i])

    sections = [
        (x * 0.304, -0.22 + l * 0.654, -1.750, 0.13),
        (x * (0.748 - 0.063 * e), -0.32 + l * 0.882,
         -1.365 + 0.154 * e * e, 0.21),
        (x * (0.895 - 0.029 * e), -0.38 + l * 0.957,
         -0.562 + 0.113 * e * e, 0.31),
        (x * 0.919, -0.4 + l * 0.982, h - 0.687, 0.40),
        (x * 0.944, -0.4 + l * 0.994, h - 0.245, 0.86)
    ]

    for k, (xx, yy, zz, wear) in enumerate(sections):
        if k < 2 and i % 4 and i not in bottom_extra:
            continue
        if 2 <= k < 4 and i % 2 and i not in bilge_extra:
            continue
        vi = vert((xx, yy, zz), wear, (along, cap - zz, zz - h))
        hrows[k].append(vi)
        stations[k].append((i, vi))

    extension = 0.063 + 0.023 * abs(n.y)
    for k, (off, z, wear) in enumerate([
        (extension, h - 0.204, 0.89),
        (extension, h - 0.055, 0.98),
        (0.000, h - 0.019, 0.87),
        (0.032, cap - 0.054, 0.99),
        (0.003, cap, 0.98),
        (-0.136, cap - 0.006, 0.94),
        (-0.104, h, 0.73)
    ], 5):
        p = (x + n.x * off, y + n.y * off, z)
        nr = None
        if k == 8:
            nr = (n.x, n.y, 0.33)
        elif k == 9:
            nr = (n.x * 0.34, n.y * 0.34, 1.0)
        elif k == 10:
            nr = (-n.x * 0.35, -n.y * 0.35, 1.0)
        hrows[k].append(vert(p, wear, (along, cap - z, z - h), nr))


def panel_lerp(panel, u, v):
    a, b, c, d = panel
    return verts[a].lerp(verts[b], u).lerp(
        verts[d].lerp(verts[c], u), v)


def opening(panel, l, r, lo, hi):
    out = []
    for u, v in [(l, lo), (r, lo), (r, hi), (l, hi)]:
        p = panel_lerp(panel, u, v)
        out.append(vert(p, 1.0, (0, bulwark(p.y) - p.z,
                                 p.z - sheer(p.y))))
    return out


def port_surround(panel, hole, l, r, lo, hi, reverse=False):
    outer_uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    inner_uv = [(l, lo), (r, lo), (r, hi), (l, hi)]
    cx, cy = (r + l) * 0.5, (lo + hi) * 0.5
    w, h = (r - l) * 0.5, (hi - lo) * 0.5

    def coord(uv):
        return ((uv[0] - cx) / w, (uv[1] - cy) / h, 1.0)

    for k in range(4):
        j = (k + 1) % 4
        ids = [panel[k], panel[j], hole[j], hole[k]]
        rc = [coord(outer_uv[k]), coord(outer_uv[j]),
              coord(inner_uv[j]), coord(inner_uv[k])]
        if reverse:
            ids.reverse()
            rc.reverse()
        face(ids, "Bulwark", 0.59 if reverse else 1.0, True, recess=rc)


scupper_corners = []
port_segments = {old_index[i] for i in (5, 7, 9, 11, 13, 16)}
port_segments |= {HN - 1 - i for i in tuple(port_segments)}

start = begin()
face(reversed(hrows[0]), "Hull", 0.15)

for k, density in enumerate((0.15, 0.23, 0.76, 1.0)):
    transition(stations[k], stations[k + 1], "Hull", density)

for k in range(4, 7):
    bridge(hrows[k], hrows[k + 1], "Belt", 1.0, True)

for i in range(HN):
    j = (i + 1) % HN
    outer = [hrows[7][i], hrows[7][j], hrows[8][j], hrows[8][i]]
    inner = [hrows[11][i], hrows[11][j], hrows[10][j], hrows[10][i]]

    if i in port_segments:
        l = rng.uniform(0.157, 0.197)
        r = rng.uniform(0.813, 0.861)
        hi = rng.uniform(0.555, 0.635)
        lo = rng.uniform(0.092, 0.127)
        ao = opening(outer, l, r, lo, hi)
        ai = opening(inner, l, r, 0.021, hi - 0.071)
        port_surround(outer, ao, l, r, lo, hi)
        port_surround(inner, ai, l, r, 0.021, hi - 0.071, True)
        bridge(ao, ai, "Scupper", 0.94, False)
        for q in ao[:2]:
            scupper_corners.append(tuple(verts[q]))
    else:
        face(outer, "Bulwark", 1.0, True)
        face(reversed(inner), "Bulwark", 0.57, True)

bridge(hrows[8], hrows[9], "WhiteEdge", 1.0, True)
bridge(hrows[9], hrows[10], "WhiteEdge", 0.93, True)

deck_center = vert((0, -0.36, 1.418), 0.30)
for i in range(HN):
    face([hrows[11][i], hrows[11][(i + 1) % HN], deck_center],
         "Deck", 0.50)

finish(start)


# ---------------------------------------------------------------------
# Deckhouse, wheelhouse and continuous rolled roof edges
# ---------------------------------------------------------------------

lower_plan, lower_normals = rounded_plan(
    3.340, -2.875, 1.615, 0.837, 0.675, 0.352, 0.372, 8, True)

lower_wall_normals = []
for (px, py), nr in zip(lower_plan, lower_normals):
    taper = V((-0.013 * px, -0.008 * (py + 0.63), 1.988))
    nz = -(nr.x * taper.x + nr.y * taper.y) / taper.z
    lower_wall_normals.append(V((nr.x, nr.y, nz)).normalized())

loft([plan_ring(lower_plan, 1.323, wear=0.81,
                normals0=lower_wall_normals),
      plan_ring(lower_plan, 3.311, 0.987, 0.992, -0.63, 0.52,
                normals0=lower_wall_normals)],
     "House", 1.0, True, caps=(0.15, 0.15))


def roof(plan0, cy, sx, sy, z0, z1, roll, shift=0.0):
    rings = [
        plan_ring(plan0, z0, sx * 0.976, sy * 0.980, cy, 0.66, shift),
        plan_ring(plan0, z0 + roll, sx, sy, cy, 0.98, shift),
        plan_ring(plan0, z1, sx * 0.990, sy * 0.991, cy, 0.86, shift)
    ]
    loft(rings, "RoofEdge", [0.48, 0.90], [True, True],
         bottom="Roof", top="Roof", caps=(0.22, 0.50))


roof(lower_plan, -0.63, 1.168, 1.089, 3.245, 3.475, 0.060, -0.119)

wheel_base = rounded_plan(3.25, -2.960, 0.480,
                          1.075, 0.751, 0.490, 0.465, 4)

wheel_plan = []
edge_groups = []
group_counter = 0

for i, a in enumerate(wheel_base):
    b = wheel_base[(i + 1) % len(wheel_base)]
    splits = 3 if i in (4, 14) else (2 if i == 9 else 1)
    for k in range(splits):
        t = k / splits
        wheel_plan.append((a[0] + (b[0] - a[0]) * t,
                           a[1] + (b[1] - a[1]) * t))
        if i in (0, 1, 2, 3):
            group = 100 + i // 2
        elif i in (5, 6, 7, 8):
            group = 110
        elif i in (10, 11, 12, 13):
            group = 120
        elif i in (15, 16, 17, 18):
            group = 130 + (i - 15) // 2
        else:
            group = 200 + group_counter
            group_counter += 1
        edge_groups.append(group)

wn = len(wheel_plan)
wheel_low = plan_ring(wheel_plan, 3.409, 0.979, 0.984, -1.24, 0.59)
wheel_high = plan_ring(wheel_plan, 5.125, 1.007, 1.005, -1.24, 0.66)

group_lengths = {}
edge_lengths = []

for i in range(wn):
    j = (i + 1) % wn
    length = (V(wheel_plan[j]) - V(wheel_plan[i])).length
    edge_lengths.append(length)
    group = edge_groups[i]
    group_lengths[group] = group_lengths.get(group, 0.0) + length

progress = {}
start = begin()

for i in range(wn):
    j = (i + 1) % wn
    g = edge_groups[i]
    half = group_lengths[g] * 0.5
    u0 = progress.get(g, 0.0) - half
    u1 = u0 + edge_lengths[i]
    progress[g] = progress.get(g, 0.0) + edge_lengths[i]
    panel = [wheel_low[i], wheel_low[j], wheel_high[j], wheel_high[i]]
    face(panel, "Wheelhouse", 1.0, True,
         [(u0, 3.409 - 4.397, half), (u1, 3.409 - 4.397, half),
          (u1, 5.125 - 4.397, half), (u0, 5.125 - 4.397, half)])

face(reversed(wheel_low), "White", 0.15)
face(wheel_high, "White", 0.15)
finish(start)

wheel_roof = rounded_plan(3.25, -2.960, 0.480,
                          1.075, 0.751, 0.490, 0.465, 6)
roof(wheel_roof, -1.23, 1.136, 1.124, 5.072, 5.332, 0.075)


# ---------------------------------------------------------------------
# Portholes and rounded steel doors
# ---------------------------------------------------------------------

def porthole(center, direction, diameter):
    center = V(center)
    u, v, w = basis(direction)
    radius = diameter * 0.5
    phase = PI / 16

    # The ten-sided rear seating is buried in the house plating.
    # The visible rim and glazing retain sixteen sides.
    back = circle(center - w * 0.054, u, v, radius, 10,
                  0.90, phase, local_scale=1.0)
    front = circle(center + w * 0.054, u, v, radius * 0.865, 16,
                   0.94, phase, local_scale=1.0)

    loft([back, front], "PortFrame", 1.0, True,
         bottom="Iron", top="PortGlass", caps=(0.15, 1.0))


for sign in (-1, 1):
    for yy in (-0.217, -1.237, -2.155):
        porthole((sign * 1.654, yy, 2.612),
                 (sign, 0, 0), 0.485 if yy < -2 else 0.505)
    porthole((sign * 0.418, -2.859, 2.599), (0, -1, 0), 0.456)


def door(origin, horizontal, outward, width, height):
    origin = V(origin)
    u = V(horizontal).normalized()
    n = V(outward).normalized()
    w = width * 0.5
    outline = rounded_plan(width, 0, height,
                           0.106, 0.106, 0.106, 0.106, 3)
    rings = []

    for depth, factor in [(-0.044, 1.0), (0.066, 0.973)]:
        ring = []
        for dx, dz in outline:
            p = (origin + u * (dx * factor)
                 + Z * (height / 2 + (dz - height / 2) * factor)
                 + n * depth)
            ring.append(vert(p, 0.94,
                             (dx / w, dz * 2 / height - 1, 0)))
        rings.append(ring)

    loft(rings, "Gasket", 1.0, True,
         bottom="Iron", top="Door", caps=(0.15, 1.0))

    for z in (0.294, height - 0.294):
        p = origin - u * (w - 0.016) + n * 0.055 + Z * z
        rod(p - Z * 0.094, p + Z * 0.094,
            0.040, "Steel", 3, 1.0, phase=0.22)

    for z, slope in ((0.294, 0.058), (height - 0.294, -0.055)):
        p = origin + u * (w - 0.066) + n * 0.056 + Z * z
        rod(p - u * 0.034, p + u * 0.116 + Z * slope + n * 0.016,
            0.031, "Steel", 3, 1.0, 0.020)

    p = origin + n * 0.062 + Z * 0.786
    rod(p + u * (w - 0.070), p + u * 0.044 + n * 0.041 - Z * 0.021,
        0.037, "Iron", 3, 1.0, 0.029)


door((0, 1.604, 1.467), (1, 0, 0), (0, 1, 0), 0.749, 1.625)

for sign in (-1, 1):
    door((sign * 1.655, 0.801, 1.468),
         (0, sign, 0), (sign, 0, 0), 0.693, 1.627)


# ---------------------------------------------------------------------
# Open tyre casings, chain eyes and lashings
# ---------------------------------------------------------------------

tyre_specs = []
anchor_locations = []


def tyre(center, tangent, up, outward, radius, width, hole, phase, var):
    profile = [
        (-0.77, hole, -0.62, -0.78, 0.56, 12),
        (-0.80, 0.941, -0.57, 0.82, 0.69, 20),
        (0.67, 0.995, 0.39, 0.92, 0.94, 20),
        (0.89, hole, 0.70, -0.71, 0.87, 20)
    ]
    rings = []

    for axial, radial, na, nr, wear, count in profile:
        ring = []
        for k in range(count):
            a = TAU * k / count + phase
            radial_dir = tangent * cos(a) + up * sin(a)
            deform = (1 + 0.011 * sin(3 * a + var)
                      + 0.006 * cos(5 * a - var))
            rr = radius * radial * deform
            p = center + radial_dir * rr + outward * (axial * width)
            ring.append(vert(
                p, wear,
                (radial * cos(a + var), radial * sin(a + var), axial),
                outward * na + radial_dir * nr))
        rings.append(ring)

    start = begin()
    circular_transition(rings[0], rings[1], "Tyre", 0.32)
    bridge(rings[1], rings[2], "Tyre", 1.0, True)
    bridge(rings[2], rings[3], "Tyre", 1.0, True)
    circular_transition(rings[0], rings[3], "Tyre", 0.69, True)
    finish(start)


height_offsets = [
    [0.869, 0.795, 0.913, 0.822, 0.862],
    [0.778, 0.916, 0.814, 0.893, 0.781]
]

for si, sign in enumerate((-1, 1)):
    for station, yy in enumerate((-2.82, -1.29, 0.24, 1.77, 3.30)):
        y = yy + rng.uniform(-0.038, 0.038)
        hx, slope = hull_side(y)
        t0 = V((sign * slope, 1, 0)).normalized()
        n0 = V((sign, -slope, 0)).normalized()
        tilt = rng.uniform(0.050, 0.129)
        yaw = rng.uniform(-0.083, 0.084)
        outward = (n0 * cos(yaw) + t0 * sin(yaw) - Z * tilt).normalized()
        tangent = Z.cross(outward).normalized()
        if tangent.dot(t0) < 0:
            tangent = -tangent
        up = (Z - outward * outward.dot(Z)).normalized()

        large = (station + si) % 3 != 0
        radius = (0.580 if large else 0.497) + rng.uniform(-0.009, 0.009)
        width = (0.149 if large else 0.129) + rng.uniform(-0.004, 0.004)
        z = height_offsets[si][station] + rng.uniform(-0.012, 0.012)

        extent = max(
            sign * outward.x * ax * width
            + radius * rr * 1.017
            * sqrt(tangent.x ** 2 + up.x ** 2)
            for ax, rr in [(-0.77, 0.53), (-0.80, 0.941),
                           (0.67, 0.995), (0.89, 0.53)]
        )

        x = min(hx + 0.112, 2.603 - extent)
        center = V((sign * x, y, z))
        hole = rng.uniform(0.506, 0.548)
        phase = rng.uniform(0, PI / 10)
        var = rng.uniform(0, TAU)

        tyre(center, tangent, up, outward, radius, width, hole, phase, var)
        tyre_specs.append((tuple(center), radius, sign))

        for side in (-1, 1):
            along = side * rng.uniform(0.177, 0.222)
            attach = (center + tangent * along
                      + up * (radius * 0.823)
                      + outward * (width * 0.64))
            anchor_y = y + along * tangent.y + rng.uniform(-0.024, 0.024)
            ax, _ = hull_side(anchor_y)
            anchor = V((sign * (ax - 0.014), anchor_y,
                        bulwark(anchor_y) - 0.029))
            anchor_locations.append(tuple(anchor))
            joint = attach.lerp(anchor, 0.42) + outward * 0.046

            if side == (1 if (station + sign) % 2 == 0 else -1):
                chain_link(attach - up * 0.042, anchor + up * 0.014,
                           tangent, 0.064, 0.024, 6)
            else:
                sweep([attach - up * 0.056, joint, anchor],
                      [0.034, 0.039, 0.033], 3, "Lashing",
                      1.0, 0.92, True)


# ---------------------------------------------------------------------
# Main deck guardrails
# ---------------------------------------------------------------------

for sign in (-1, 1):
    xx = sign * 2.006
    sweep([(xx, -3.00, sheer(-3.0) - 0.086),
           (xx, -3.00, 2.273),
           (xx, 3.00, 2.273),
           (xx, 3.00, sheer(3.0) - 0.086)],
          0.037, 6, "WhiteEdge", 0.88, 0.84, False, X)

    for yy in (-2, -1, 0, 1, 2):
        rod((xx, yy, 1.359), (xx, yy, 2.281),
            0.032, "WhiteEdge", 6, 0.87)

    rod((xx, -3.014, 1.938), (xx, 3.014, 1.938),
        0.026, "WhiteEdge", 6, 0.87)


# ---------------------------------------------------------------------
# Funnels, machinery casing and attachment knees
# ---------------------------------------------------------------------

for sign in (-1, 1):
    x = sign * 1.17

    # Twelve vertices at the buried foot, sixteen at the exposed lip.
    rr = []
    for z, y, radius, count in [(1.337, 1.891, 0.366, 12),
                                (5.393, 2.001, 0.355, 16)]:
        rr.append(circle((x, y, z), X, Y, radius, count,
                         0.65, PI / 16, radial_normals=True))

    loft(rr, "Stack", 0.88, True,
         bottom="Iron", top="Soot", caps=(0.15, 0.30))

    ax = V((0, 0.245, 1)).normalized()
    turned((x, 1.998, 5.331), ax,
           [(0, 0.223, 0.93), (0.394, 0.212, 0.98)],
           10, "Exhaust", 0.56, True,
           bottom="Steel", top="Soot", caps=(0.15, 0.33))

    rod((x, 2.079, 5.655), (x, 2.112, 5.804),
        0.050, "Soot", 3, 0.30)

    lathe(x, 2.106,
          [(5.762, 0.301, 0.95), (5.870, 0.185, 0.89)],
          8, "Exhaust", 0.42, True,
          bottom="Soot", top="Soot", caps=(0.17, 0.30))

    for side in (-1, 1):
        rod((x + side * 0.131, 2.221, 1.785),
            (x + side * 0.131, 2.301, 3.743),
            0.023, "Iron", 3, 0.79)

    for k in range(4):
        z = 2.066 + k * 0.456
        y = 2.221 + 0.04085 * (z - 1.785)
        rod((x - 0.158, y, z), (x + 0.158, y, z),
            0.026, "Steel", 3, 0.84)

    casing_plan = [
        (sign * 0.455, 1.478),
        (sign * 1.526, 1.478),
        (sign * 1.608, 1.656),
        (sign * 1.590, 2.260),
        (sign * 1.454, 2.426),
        (sign * 0.455, 2.426)
    ]

    low = [vert((px, py, 1.354), 0.88) for px, py in casing_plan]
    high = [vert((px, py, 1.836 - 0.082 * max(0, py - 1.62)),
                 0.94) for px, py in casing_plan]

    loft([low, high], "Casing", 0.91, False,
         bottom="Iron", top="Navy", caps=(0.15, 0.82))

    plate([(x, 1.536, 2.714),
           (x, 1.536, 3.197),
           (x, 1.866, 3.197),
           (x, 1.781, 3.005)],
          (0.132, 0, 0), "Navy", 0.80, 0.94)

horizontal_plate([
    (-0.532, 1.532), (0.532, 1.532),
    (0.532, 1.862), (0.451, 1.944),
    (-0.451, 1.944), (-0.532, 1.862)
], 1.354, 1.494, "Deck", 0.66)


# ---------------------------------------------------------------------
# Mast, stays, radar, horn and searchlight
# ---------------------------------------------------------------------

lathe(0, -0.710, [(5.251, 0.124), (7.436, 0.071)],
      8, "White", 0.30, True, caps=(0.15, 0.23))

lathe(0, -0.710, [(7.407, 0.128), (7.480, 0.128)],
      6, "WhiteEdge", 0.25, True, top="White",
      caps=(0.19, 0.25))

rod((-1.085, -0.710, 6.520), (1.085, -0.710, 6.520),
    0.053, "White", 6, 0.30)

for sign in (-1, 1):
    rod((sign * 0.034, -0.710, 7.095),
        (sign * 1.190, 0.123, 5.296),
        0.013, "Chain", 3, 0.27)

rod((0.784, -0.710, 6.493), (0.784, -0.710, 7.291),
    0.016, "Steel", 3, 0.27, 0.009)

lathe(0, -2.190, [(5.270, 0.231), (5.837, 0.142)],
      [6, 8], "White", 0.37, True, top="Iron")

horizontal_plate(clipped_rectangle(0, -2.19, 1.68, 0.265, 0.085),
                 5.812, 5.957, "White", 0.36)

turned((-0.538, -0.710, 6.514), (0, -1, 0.075),
       [(-0.041, 0.042), (0.319, 0.120)],
       8, "Steel", 0.37, True, top="Soot")

turned((0.495, -0.710, 6.543), (0, -1, -0.071),
       [(-0.078, 0.109), (0.183, 0.147)],
       8, "Iron", 0.40, True, top="Lamp")


# ---------------------------------------------------------------------
# Mushroom ventilators
# ---------------------------------------------------------------------

def mushroom_vent(x, y):
    profile = [
        (5.307, 0.133, 6, 0.97, 0.00),
        (5.357, 0.133, 6, 0.99, 0.12),
        (5.367, 0.073, 6, 0.88, 0.18),
        (5.467, 0.071, 6, 0.76, 0.59),
        (5.475, 0.151, 7, 0.94, 0.65),
        (5.522, 0.141, 7, 0.83, 0.84),
        (5.563, 0.077, 7, 0.71, 1.00)
    ]
    rings = []
    for k, (z, r, count, wear, local_z) in enumerate(profile):
        row = []
        for i in range(count):
            a = TAU * i / count + 0.21
            radial = X * cos(a) + Y * sin(a)
            p = V((x, y, z)) + radial * r
            if k == 4:
                nr = radial * 0.93 - Z * 0.25
            elif k == 5:
                nr = radial * 0.82 + Z * 0.57
            elif k == 6:
                nr = radial * 0.32 + Z * 0.95
            elif k in (2, 3):
                nr = radial
            else:
                nr = radial + Z * (0.16 if k else -0.12)
            row.append(vert(p, wear, (cos(a), sin(a), local_z), nr))
        rings.append(row)

    loft(rings, ["Vent", "Vent", "Vent", "VentGap", "Vent", "Vent"],
         [0.35, 0.51, 0.53, 0.43, 0.58, 0.53],
         [True, False, True, False, True, True],
         bottom="Iron", top="Vent", caps=(0.15, 0.51))


for sign in (-1, 1):
    mushroom_vent(sign * 1.493, -2.518)


# ---------------------------------------------------------------------
# Bow pudding and vertical rubber fender blocks
# ---------------------------------------------------------------------

def bow_y(x):
    return -5.464 + 0.194 * x * x + 0.018 * x ** 4


def bow_z(x):
    e = abs(x) / 1.770
    return 2.095 + 0.128 * sin(e * PI) - 0.129 * e ** 4


def bow_normal(x):
    return V((0.388 * x + 0.072 * x ** 3, -1.0, 0)).normalized()


block_edges = [-1.718, -1.394, -1.031, -0.632, -0.222,
               0.185, 0.595, 1.007, 1.394, 1.718]

brng = random.Random(948162)

for k in range(len(block_edges) - 1):
    left = block_edges[k]
    right = block_edges[k + 1]
    mid = (left + right) * 0.5
    half = (right - left) * 0.5
    end_factor = abs(mid) / 1.718

    low = 0.521 + 0.174 * end_factor ** 2 + brng.uniform(-0.020, 0.023)
    high = bow_z(mid) - 0.010
    depth = brng.uniform(0.069, 0.096)
    tilt = brng.uniform(-0.023, 0.023)

    bottom_ring = []
    top_ring = []

    section = [
        (-1.025, -0.390, -0.77, -0.64),
        (1.025, -0.390, 0.77, -0.64),
        (1.028, -0.017, 0.91, 0.42),
        (0.753, depth, 0.27, 0.96),
        (-0.753, depth, -0.27, 0.96),
        (-1.028, -0.017, -0.91, 0.42)
    ]

    damaged = brng.choice((2, 3, 4, 5))

    for j, (u, off, nt, nf) in enumerate(section):
        x = mid + half * u
        terminal = min(1.0, max(0.0, (abs(x) - 1.405) / 0.313))
        n = bow_normal(x)
        tangent = V((-n.y, n.x, 0))
        pos = V((x, bow_y(x), 0))

        if j < 2:
            pos.x *= 0.902
            pos.y += 0.096
        else:
            off -= 0.195 * terminal ** 2

        p = pos + n * off
        chip = brng.uniform(0.028, 0.076) if j == damaged else 0.0

        z0 = low + tilt * u + chip
        z0 += 0.058 if j < 2 else brng.uniform(-0.008, 0.011)
        z1 = high + 0.024 * sin(2.6 * x + 0.5)

        p0 = p + Z * z0
        p1 = p + Z * z1

        if j >= 2:
            p0 -= n * (0.018 + chip * 0.45)

        nr = (tangent * nt + n * nf).normalized()

        bottom_ring.append(vert(
            p0, 0.96, (u, 0.0, float(k)),
            (nr - Z * (0.25 if j >= 2 else 0.05)).normalized()
        ))
        top_ring.append(vert(
            p1, 0.89, (u, 1.0, float(k)), nr
        ))

    loft([bottom_ring, top_ring], "BowRubber", 1.0, True,
         caps=(0.72, 0.28))


# ---------------------------------------------------------------------
# Fourteen-sided woven upper hawser
# ---------------------------------------------------------------------

beard_x = [-1.770, -1.572, -1.242, -0.857, -0.429,
           0.0, 0.432, 0.858, 1.245, 1.574, 1.770]

beard_path = []

for i, x in enumerate(beard_x):
    y = bow_y(x)
    z = bow_z(x)
    if i in (0, len(beard_x) - 1):
        y += 0.149
        z -= 0.050
    z += 0.009 * sin(x * 6.84 + 0.46)
    beard_path.append(V((x, y, z)))

beard_rows = []
distance = 0.0

for i, p in enumerate(beard_path):
    if i == 0:
        t = (beard_path[1] - p).normalized()
    elif i == len(beard_path) - 1:
        t = (p - beard_path[i - 1]).normalized()
    else:
        t = (beard_path[i + 1] - beard_path[i - 1]).normalized()

    if i:
        distance += (p - beard_path[i - 1]).length

    front = t.cross(Z).normalized()
    up = front.cross(t).normalized()
    e = abs(p.x) / 1.770
    r = 0.197 - 0.058 * e ** 5
    rz = r * (0.815 + 0.140 * e)
    row = []

    for j in range(14):
        a = TAU * j / 14
        c, q = cos(a), sin(a)
        compression = 1.0 - 0.074 * max(0.0, c) * (1.0 - e)
        jitter = 1.0 + 0.013 * sin(3 * a + p.x * 5.6)
        pos = p + front * (r * c * compression * jitter) + up * (rz * q)
        nr = (front * (c / r) + up * (q / rz)).normalized()
        row.append(vert(pos, 0.98, (distance, c, q), nr))
    beard_rows.append(row)

loft(beard_rows, "Beard", 1.0, True, caps=(0.84, 0.84))


# ---------------------------------------------------------------------
# Closed, lumpy mat of unlaid hawser
# ---------------------------------------------------------------------

mat_rng = random.Random(207613)
fray_rng = random.Random(913804)
mat_count = 29

mat_x = []
mat_profiles = []
mat_rows = [[] for _ in range(5)]
mat_distance = 0.0
last_p = None

for i in range(mat_count):
    t = i / (mat_count - 1)
    x = -1.621 + 3.242 * t
    if 0 < i < mat_count - 1:
        x += mat_rng.uniform(-0.032, 0.032)
    mat_x.append(x)

hem_offsets = [
    0.013, -0.042, -0.013, 0.043, 0.019, -0.061,
    -0.022, 0.012, 0.033, -0.049, -0.074, -0.012,
    0.021, -0.033, -0.059, 0.008, 0.047, 0.011,
    -0.027, -0.009, 0.019, -0.054, -0.036, 0.035,
    0.004, -0.069, -0.023, 0.027, -0.019
]

for i, x in enumerate(mat_x):
    e = abs(x) / 1.621
    y = bow_y(x)
    n = bow_normal(x)
    tang = V((-n.y, n.x, 0))
    top = bow_z(x) + 0.027

    bulk = (0.5 + 0.23 * sin(4.89 * x + 0.67)
            + 0.16 * sin(9.28 * x - 0.29)
            + 0.11 * cos(15.03 * x + 0.67))

    drop = (0.695 + 0.081 * (1.0 - e * e)
            + 0.081 * sin(4.31 * x + 1.2)
            + 0.036 * sin(9.13 * x - 0.19)
            + 0.027 * cos(14.03 * x)
            + mat_rng.uniform(-0.022, 0.022))

    bottom = top - drop + 0.106 * e ** 3 + hem_offsets[i] + 0.026
    middle = bottom + (top - bottom) * (
        0.43 + 0.10 * sin(4.7 * x - 0.54)
    )

    p = V((x, y, 0))
    if last_p is not None:
        mat_distance += (p - last_p).length
    last_p = p

    contact = math.exp(-((x / 0.48) ** 2))
    belly = (0.139 + 0.084 * bulk
             + 0.016 * (1.0 - e) - 0.045 * contact
             + mat_rng.uniform(-0.013, 0.013))
    belly = max(0.105, min(0.244, belly))

    toe = max(0.083, 0.099 + bulk * 0.059
              + mat_rng.uniform(-0.015, 0.015) - 0.016 * contact)

    drift = (0.024 * sin(5.2 * x + 1.5)
             + 0.014 * sin(10.4 * x)
             + mat_rng.uniform(-0.009, 0.009))

    upper = 0.125 + 0.018 * sin(6.32 * x + 1.19)
    rough = mat_rng.uniform(-0.15, 0.15)

    section = [
        (-0.085, top - 0.020, 0.0, -0.75, 0.65),
        (-0.035, bottom + 0.104, drift * 0.44, -0.72, -0.68),
        (toe, bottom, drift, 0.64, -0.73),
        (belly, middle, drift * 0.42, 1.0, -0.015),
        (upper, top - 0.038, 0.0, 0.88, 0.36)
    ]

    for j, (off, z, slip, nf, nz) in enumerate(section):
        if j < 2 and i not in (0, 7, 14, 21, 28):
            continue

        position = p + n * off + tang * slip + Z * z

        if i in (0, 28) and j in (2, 3):
            direction = -1 if i == 0 else 1
            position += tang * direction * (0.018 if j == 2 else 0.041)

        local = (mat_distance, (z - bottom) / (top - bottom), bulk)

        sideways = rough if j in (2, 3) else rough * 0.2
        nr = (n * nf + Z * nz + tang * sideways).normalized()
        vi = vert(position, 0.94, local, nr)
        mat_rows[j].append((i, vi))

    mat_profiles.append((p, n, tang, bottom, middle, toe, belly, drift))

start = begin()

for j in range(5):
    transition(mat_rows[j], mat_rows[(j + 1) % 5],
               "RopeMat", 1.0 if j in (1, 2, 3) else 0.40,
               closed=False)

face([row[0][1] for row in mat_rows], "RopeMat", 0.86)
face([row[-1][1] for row in reversed(mat_rows)], "RopeMat", 0.86)
finish(start)


# Shoulder eyes and short seizings.

for sign in (-1, 1):
    eye_y = -4.316
    eye_x, slope = hull_side(eye_y)
    eye = V((sign * (eye_x + 0.012), eye_y, 1.938))
    eye_axis = V((sign, -slope, 0)).normalized()

    torus(eye, eye_axis, 0.092, 0.025,
          5, 3, "Chain", 1.0, 1.18, 0.11)

    end = beard_path[0 if sign < 0 else -1]
    sweep([end + V((0, -0.045, 0.008)),
           (sign * 1.823, -4.431, 1.966),
           eye + eye_axis * 0.010],
          [0.046, 0.041, 0.035], 3,
          "Lashing", 1.0, 0.93, True)


# ---------------------------------------------------------------------
# Towing winch, frame, brake, gear case and bitts
# ---------------------------------------------------------------------

turned((0, 3.110, 1.990), X,
       [(-0.457, 0.417), (0.457, 0.429)],
       16, "Hawser", 1.0, True)

for sign in (-1, 1):
    turned((sign * 0.477, 3.110, 1.990), X,
           [(-0.034, 0.552, 0.98), (0.034, 0.552, 0.97)],
           16, "Brake", 1.0, True,
           bottom="Winch", top="Winch", phase=PI / 16)

rod((-0.932, 3.110, 1.990), (0.932, 3.110, 1.990),
    0.113, "Steel", 8, 0.93)

for sign in (-1, 1):
    xx = sign * 0.616
    profile = [(xx, 2.749, 1.365), (xx, 3.491, 1.365),
               (xx, 3.407, 1.717), (xx, 3.233, 2.141),
               (xx, 2.983, 2.141), (xx, 2.811, 1.717)]
    plate(profile, (0.116, 0, 0), "Winch", 0.94, 0.92)

turned((0.644, 3.113, 1.959), X,
       [(-0.065, 0.324), (0.167, 0.284)],
       10, "Winch", 0.97, True, top="Gear")

for sign in (-1, 1):
    lathe(sign * 0.875, 3.110,
          [(1.359, 0.165, 0.92),
           (2.383, 0.143, 0.82),
           (2.509, 0.197, 0.99)],
          14, ["Navy", "Steel"], 0.98, True,
          bottom="Iron", top="Iron", caps=(0.15, 0.90))

lathe(0, 4.170, [(1.376, 0.161), (2.209, 0.144)],
      14, "Winch", 0.98, True, top="Steel")

rod((-0.481, 4.170, 2.125), (0.481, 4.170, 2.125),
    0.097, "Iron", 10, 1.0)

sweep([(-0.370, 3.016, 2.390),
       (-0.105, 3.197, 2.412),
       (0.171, 3.381, 2.326),
       (0.353, 3.489, 2.174)],
      [0.031, 0.034, 0.034, 0.029],
      3, "Lashing", 1.0, 0.89, True)

sweep([(-0.204, 3.327, 2.316),
       (-0.181, 3.661, 2.226),
       (-0.146, 3.922, 2.085),
       (-0.103, 4.126, 2.009)],
      0.039, 4, "Lashing", 1.0, 0.89, True)

lathe(0, -3.823,
      [(1.375, 0.303, 0.94),
       (1.634, 0.181, 0.81),
       (1.965, 0.176, 0.85),
       (2.113, 0.269, 0.98)],
      [8, 12, 12, 12], ["Steel", "Winch", "Steel"], 0.98, True,
      bottom="Iron", top="Iron", caps=(0.15, 0.93))


# ---------------------------------------------------------------------
# Roof ladder, guardrails and deck equipment
# ---------------------------------------------------------------------

for xx in (-0.302, 0.302):
    rod((xx, 0.662, 3.422), (xx, 0.662, 5.769),
        0.033, "WhiteEdge", 5, 0.80)

for k in range(8):
    z = 3.584 + k * 0.262
    rod((-0.322, 0.662, z), (0.322, 0.662, z),
        0.028, "Steel", 3, 0.84)

roof_rail_path = [
    (-0.307, 0.660, 5.731),
    (-1.349, 0.504, 5.731),
    (-1.554, -0.347, 5.731),
    (-1.523, -1.701, 5.731),
    (-0.962, -2.659, 5.731),
    (0.962, -2.659, 5.731),
    (1.523, -1.701, 5.731),
    (1.554, -0.347, 5.731),
    (1.349, 0.504, 5.731),
    (0.307, 0.660, 5.731)
]

sweep(roof_rail_path, 0.027, 5, "WhiteEdge", 0.44, 0.76, False, Z)

for index in (1, 3, 4, 5, 6, 8):
    x, y, z = roof_rail_path[index]
    rod((x, y, 5.291), (x, y, z + 0.009),
        0.027, "White", 5, 0.41)

torus((-0.942, 3.884, 1.496), Z, 0.251, 0.145,
      10, 3, "Coils", 0.88, 1.0, 0.08, 0.52)

torus((2.085, 0.989, 1.907), X, 0.303, 0.083,
      16, 3, "LifeRing", 1.0, 1.0, 0.044)

torus((-2.062, 0.971, 1.941), X, 0.224, 0.071,
      9, 3, "Mooring", 0.96, 1.335)

rod((-2.132, 0.971, 2.216), (-1.960, 0.971, 2.272),
    0.026, "Iron", 3, 0.93)

for sign in (-1, 1):
    lathe(sign * 1.174, -3.397,
          [(1.365, 0.108), (1.804, 0.093), (1.901, 0.171)],
          6, ["Navy", "WhiteEdge"], 0.89, True,
          bottom="Iron", top="WhiteEdge", caps=(0.15, 0.82))

sweep([(0.749, 3.188, 1.899),
       (0.933, 3.289, 1.702),
       (0.998, 3.407, 1.473),
       (0.848, 3.579, 1.442),
       (0.632, 3.454, 1.426)],
      0.040, 3, "Belt", 0.88, 0.89)


# ---------------------------------------------------------------------
# Windshield wipers
# ---------------------------------------------------------------------

for sign in (-1, 1):
    rod((sign * 0.174, -2.951, 4.929),
        (sign * 0.313, -2.991, 4.253),
        0.017, "Iron", 3, 1.0)
    rod((sign * 0.138, -2.988, 4.216),
        (sign * 0.492, -2.987, 4.294),
        0.021, "Belt", 3, 1.0)


# ---------------------------------------------------------------------
# Solid tapering rope ends, rooted inside the actual mat surface
# ---------------------------------------------------------------------

def mat_edge(row, station):
    station = max(0.0, min(28.0, station))
    i = min(27, int(station))
    fraction = station - i
    a = verts[mat_rows[row][i][1]]
    b = verts[mat_rows[row][i + 1][1]]
    return a.lerp(b, fraction)


def frayed_bundle(root, tip, radius, tip_radius, tangent, seed):
    axis = (tip - root).normalized()
    u = tangent - axis * tangent.dot(axis)
    if u.length < 0.001:
        u = basis(axis)[0]
    u.normalize()
    v = axis.cross(u).normalized()
    phase = seed * 2.83
    rings = []
    length = (tip - root).length

    for k, (center, r) in enumerate(((root, radius), (tip, tip_radius))):
        ring = []
        for j in range(3):
            a = phase + TAU * j / 3 + k * 0.17
            radial = u * cos(a) + v * sin(a)
            pos = center + radial * r
            nr = (radial + axis * ((radius - tip_radius) / length)).normalized()
            ring.append(vert(pos, 0.97,
                             (k * length, cos(a), sin(a)), nr))
        rings.append(ring)

    loft(rings, "LooseRope", 1.0, True, caps=(0.72, 1.0))


fringe_stations = [
    0.18, 0.76, 1.41, 2.91, 3.38, 4.77, 5.14, 5.73,
    7.19, 8.56, 9.02, 9.66, 10.48, 11.87, 12.33,
    13.17, 13.87, 14.39, 15.81, 16.62, 17.06, 18.71,
    19.22, 20.76, 21.18, 22.35, 23.91, 24.48, 26.42, 27.68
]

fringe_lengths = [
    0.082, 0.139, 0.051, 0.104, 0.063, 0.171, 0.092, 0.047,
    0.110, 0.068, 0.094, 0.178, 0.121, 0.054, 0.073,
    0.156, 0.063, 0.116, 0.043, 0.135, 0.091, 0.142,
    0.058, 0.119, 0.175, 0.071, 0.106, 0.048, 0.138, 0.085
]

fringe_specs = []

for station, length in zip(fringe_stations, fringe_lengths):
    station += fray_rng.uniform(-0.087, 0.087)
    hem = mat_edge(2, station)
    belly = mat_edge(3, station)
    idx = min(27, max(0, int(station)))
    t = station - idx

    n = mat_profiles[idx][1].lerp(
        mat_profiles[idx + 1][1], t).normalized()
    tang = V((-n.y, n.x, 0)).normalized()

    radius = fray_rng.uniform(0.021, 0.043)
    embed = fray_rng.uniform(0.060, 0.099)
    a = min(0.40, embed / max(0.15, belly.z - hem.z))

    root = hem.lerp(belly, a) - n * (0.023 + radius * 0.37)
    slip = fray_rng.uniform(-0.038, 0.038)
    reach = fray_rng.uniform(-0.004, 0.030)
    tip = hem + tang * slip + n * reach - Z * length

    fringe_specs.append((
        root, tip, radius,
        radius * fray_rng.uniform(0.29, 0.67),
        tang, fray_rng.random()
    ))

side_fringe_specs = []

for sign in (-1, 1):
    idx = 0 if sign < 0 else 28
    n = mat_profiles[idx][1]
    tang = mat_profiles[idx][2]

    for row, fraction, reach, drop in [
        (2, 0.25, 0.020, 0.176),
        (2, 0.79, 0.024, 0.158),
        (3, 0.54, 0.021, 0.142)
    ]:
        fraction += fray_rng.uniform(-0.062, 0.062)
        p = verts[mat_rows[row][idx][1]].lerp(
            verts[mat_rows[row + 1][idx][1]], fraction)
        root = p - tang * (sign * 0.047) - n * 0.032
        tip = (p + tang * (sign * reach)
               + n * fray_rng.uniform(-0.005, 0.019) - Z * drop)
        radius = fray_rng.uniform(0.022, 0.034)

        side_fringe_specs.append((
            root, tip, radius, radius * 0.42, n, fray_rng.random()
        ))

# Each solid three-sided tapered bundle costs exactly eight triangles.
# All other geometry is complete before the remaining budget is assigned.

bundle_budget = (LIMIT - triangle_count) // 8
bundle_count = min(36, bundle_budget)

if bundle_count < 30:
    raise RuntimeError("Insufficient triangle budget for the rope fringe")

lower_count = bundle_count - len(side_fringe_specs)
selected_fringe = []

for i in range(lower_count):
    index = round(i * (len(fringe_specs) - 1) / max(1, lower_count - 1))
    selected_fringe.append(fringe_specs[index])

selected_fringe.extend(side_fringe_specs)

for spec in selected_fringe:
    frayed_bundle(*spec)

if triangle_count > LIMIT:
    raise RuntimeError("HarborTug exceeds 8000 triangles: "
                       + str(triangle_count))


# ---------------------------------------------------------------------
# Procedural material construction
# ---------------------------------------------------------------------

def rgb(value):
    value = value.lstrip("#")
    result = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        result.append(c / 12.92 if c <= 0.04045
                      else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(result) + (1.0,)


materials = {}
material_order = []


class Surface:
    def __init__(self, name, colour):
        self.name = name
        self.mat = bpy.data.materials.new("HarborTug | " + name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = rgb(colour)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.counter = 0

        self.output = self.node("ShaderNodeOutputMaterial")
        self.output.location = (1550, 100)
        self.shader = self.node("ShaderNodeBsdfPrincipled")
        self.shader.location = (1200, 100)

        self.links.new(self.shader.outputs["BSDF"],
                       self.output.inputs["Surface"])

        tex = self.node("ShaderNodeTexCoord")
        self.p = tex.outputs["Object"]
        self.x, self.y, self.z = self.separate(self.p)

        attr = self.node("ShaderNodeAttribute")
        attr.attribute_name = "exposure"
        self.wear = attr.outputs["Fac"]

        attr = self.node("ShaderNodeAttribute")
        attr.attribute_name = "local_shape"
        self.u, self.v, self.w = self.separate(attr.outputs["Vector"])

        self.base = rgb(colour)

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (-14600 + (self.counter % 52) * 274,
                      1800 - (self.counter // 52) * 290)
        self.counter += 1
        return n

    def link(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def separate(self, value):
        n = self.node("ShaderNodeSeparateXYZ")
        self.link(value, n.inputs[0])
        return tuple(n.outputs[i] for i in range(3))

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.link(x, n.inputs[0])
        self.link(y, n.inputs[1])
        self.link(z, n.inputs[2])
        return n.outputs[0]

    def math(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.link(a, n.inputs[0])
        if b is not None:
            self.link(b, n.inputs[1])
        return n.outputs[0]

    def add(self, *args):
        a = args[0]
        for b in args[1:]:
            a = self.math("ADD", a, b)
        return a

    def mul(self, *args):
        a = args[0]
        for b in args[1:]:
            a = self.math("MULTIPLY", a, b)
        return a

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def div(self, a, b):
        return self.math("DIVIDE", a, b)

    def inv(self, a):
        return self.sub(1.0, a)

    def abs(self, a):
        return self.math("ABSOLUTE", a)

    def minimum(self, *args):
        a = args[0]
        for b in args[1:]:
            a = self.math("MINIMUM", a, b)
        return a

    def maximum(self, *args):
        a = args[0]
        for b in args[1:]:
            a = self.math("MAXIMUM", a, b)
        return a

    def clamp(self, a):
        n = self.node("ShaderNodeClamp")
        self.link(a, n.inputs[0])
        return n.outputs[0]

    def ramp(self, a, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.clamp = True
        n.interpolation_type = 'LINEAR'
        self.link(a, n.inputs[0])
        self.link(lo, n.inputs[1])
        self.link(hi, n.inputs[2])
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def smooth(self, a, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP'
        self.link(a, n.inputs[0])
        self.link(lo, n.inputs[1])
        self.link(hi, n.inputs[2])
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def band(self, a, center, inner, outer):
        return self.inv(self.smooth(self.abs(self.sub(a, center)),
                                    inner, outer))

    def sin(self, a):
        return self.math("SINE", a)

    def cos(self, a):
        return self.math("COSINE", a)

    def power(self, a, b):
        return self.math("POWER", self.maximum(a, 0.0), b)

    def length(self, a, b):
        return self.math("SQRT", self.add(self.mul(a, a), self.mul(b, b)))

    def mix(self, a, b, factor, mode="MIX"):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.blend_type = mode
        n.clamp_factor = True
        n.clamp_result = False
        self.link(factor, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return n.outputs[2]

    def scale(self, vector, factors):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        self.link(vector, n.inputs[0])
        n.inputs[1].default_value = factors
        return n.outputs[0]

    def noise(self, scale, detail=4.0, rough=0.69,
              stretch=None, distortion=0.17, vector=None):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        p = self.p if vector is None else vector
        if stretch is not None:
            p = self.scale(p, stretch)
        self.link(p, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def voronoi(self, vector, scale=1.0, edge=False):
        n = self.node("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = '3D'
        n.feature = 'DISTANCE_TO_EDGE' if edge else 'F1'
        if not edge:
            n.distance = 'EUCLIDEAN'
        self.link(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 0.97
        return n.outputs["Distance"]

    def cells(self, scale):
        return self.voronoi(self.p, scale)

    def palette(self, a, stops):
        n = self.node("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = 'EASE'
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = rgb(stops[0][1])
        cr.elements[1].position = stops[-1][0]
        cr.elements[1].color = rgb(stops[-1][1])
        for position, colour in stops[1:-1]:
            e = cr.elements.new(position)
            e.color = rgb(colour)
        self.link(a, n.inputs[0])
        return n.outputs["Color"]

    def finish(self, colour, rough, metal, height=None,
               distance=0.012, strength=0.45):
        self.link(colour, self.shader.inputs["Base Color"])
        self.link(rough, self.shader.inputs["Roughness"])
        self.link(metal, self.shader.inputs["Metallic"])
        if height is not None:
            bump = self.node("ShaderNodeBump")
            bump.location = (920, -180)
            bump.inputs["Distance"].default_value = distance
            bump.inputs["Strength"].default_value = strength
            self.link(height, bump.inputs["Height"])
            self.link(bump.outputs["Normal"], self.shader.inputs["Normal"])
        materials[self.name] = self.mat
        material_order.append(self.name)


# ---------------------------------------------------------------------
# Local corrosion and abrasion sources
# ---------------------------------------------------------------------

def nearest(s, coordinate, positions):
    return s.minimum(*[s.abs(s.sub(coordinate, a)) for a in positions])


def streak_parameters():
    r = random.Random(558713)
    result = []
    for p in anchor_locations:
        result.append((p[0], p[1], p[2],
                       r.uniform(0.29, 1.44),
                       r.uniform(0.010, 0.026),
                       r.uniform(-0.022, 0.022),
                       r.uniform(0.62, 1.0)))
    for p in scupper_corners:
        result.append((p[0], p[1], p[2],
                       r.uniform(0.17, 1.31),
                       r.uniform(0.008, 0.021),
                       r.uniform(-0.025, 0.025),
                       r.uniform(0.51, 0.96)))
    return result


rust_sources = streak_parameters()


def source_streaks(s, kind, rain, narrow):
    side = s.math("LESS_THAN", s.x, 0)
    coord = s.add(s.y, s.mul(side, 16.0))
    waviness = s.add(s.mul(s.sub(rain, 0.5), 0.024),
                     s.mul(s.sub(narrow, 0.5), 0.011))
    coord = s.add(coord, waviness)
    trails = []
    origins = []

    for x, y, z, length, width, slope, darkness in rust_sources:
        yy = y + (16.0 if x < 0 else 0.0)

        if kind == "hull":
            top = sheer(y) - 0.231
            length = max(0.105, length - 0.15)
        else:
            top = z
            length = min(length, 0.59)

        dy = s.sub(coord, yy)
        dz = s.sub(top, s.z)
        falling = s.ramp(dz, -0.012, 0.009)
        along = s.ramp(dz, 0.0, length)
        distance = s.abs(s.sub(dy, s.mul(dz, slope)))
        breadth = s.mul(width, s.sub(1.24, s.mul(along, 0.78)))
        stripe = s.inv(s.ramp(s.div(distance, breadth), 0.18, 1.0))
        trails.append(s.mul(stripe, falling, s.inv(along), darkness))

        if kind == "bulwark":
            head = s.inv(s.ramp(
                s.length(dy, s.mul(dz, 0.82)), 0.012, width * 2.05))
            origins.append(s.mul(head, darkness))

    broken = s.add(0.48, s.mul(s.ramp(narrow, 0.229, 0.691), 0.52))
    sided = s.ramp(s.abs(s.x), 1.14, 1.79)
    streak = s.mul(s.maximum(*trails), broken, sided)
    head = s.mul(s.maximum(*origins), sided) if origins else 0.0
    return streak, head


def repaint_patches(s, kind, flake, brush):
    if kind == "house":
        fields = [
            (1, -1.824, 1.956, 0.928, 0.439, -0.091),
            (1, 0.124, 2.971, 0.670, 0.308, 0.068),
            (-1, -0.408, 1.814, 0.971, 0.437, 0.083),
            (-1, -1.882, 2.988, 0.848, 0.310, -0.063),
            (1, 1.232, 2.276, 0.427, 0.617, 0.052)
        ]
    else:
        fields = [
            (1, -3.487, 1.641, 0.746, 0.179, 0.058),
            (-1, -2.151, 1.595, 0.681, 0.168, -0.025),
            (1, 0.738, 1.554, 0.854, 0.213, -0.017),
            (-1, 2.583, 1.587, 0.582, 0.177, 0.037),
            (1, 3.723, 1.768, 0.456, 0.213, -0.033)
        ]

    patches = []
    ridges = []

    warp = s.add(s.mul(s.sub(flake, 0.5), 0.037),
                 s.mul(s.sub(brush, 0.5), 0.019))

    for sign, y, z, width, height, slope in fields:
        dy = s.sub(s.y, y)
        dz = s.sub(s.sub(s.z, z), s.mul(dy, slope))
        tx = s.add(dy, s.mul(dz, slope))
        side = s.ramp(s.mul(s.x, sign), 1.22, 1.55)

        if kind == "house":
            roller_field = s.noise(
                1.0, 2.0, 0.60,
                vector=s.combine(s.mul(tx, 1.9),
                                 s.mul(dz, 13.0), sign * 3.7))
            stagger = s.mul(s.sub(roller_field, 0.5), 0.103)
            qx = s.sub(s.abs(s.add(tx, stagger)), width * 0.5)
            qz = s.sub(s.abs(dz), height * 0.5)
        else:
            qx = s.sub(s.abs(tx), width * 0.5)
            qz = s.sub(s.abs(dz), height * 0.5)

        boundary = s.add(s.maximum(qx, qz), warp)
        mask = s.mul(side, s.inv(s.ramp(boundary, -0.009, 0.009)))
        rim = s.mul(side, s.band(boundary, 0.0, 0.002, 0.012))

        if kind == "house":
            mask = s.mul(mask, s.add(0.69, s.mul(roller_field, 0.46)))

        patches.append(mask)
        ridges.append(rim)

    return s.maximum(*patches), s.maximum(*ridges)


def tyre_contact(s, patch, brush, upper=False):
    marks = []
    fields = []

    for i, (center, radius, sign) in enumerate(tyre_specs):
        dy = s.sub(s.y, center[1])
        side = s.ramp(s.mul(s.x, sign), 1.25, 1.93)

        if upper:
            dz = s.sub(s.z, center[2] + radius * 0.92)
            d = s.length(s.mul(dy, 0.49), dz)
            smear = s.inv(s.ramp(d, 0.053, 0.244))
        else:
            dz = s.sub(s.z, center[2])
            angle = 0.075 * sin(2.7 * i + 0.4)
            yy = s.add(dy, s.mul(dz, angle))
            zz = s.add(dz, s.mul(dy, angle * 0.43))

            r = s.length(s.mul(yy, 0.90), zz)
            distortion = s.mul(s.sub(patch, 0.5), 0.089)
            d = s.abs(s.sub(s.add(r, distortion), radius * 0.81))
            ring = s.inv(s.smooth(d, 0.057, 0.189))
            core = s.inv(s.smooth(r, radius * 0.48, radius * 1.03))

            below = s.inv(s.smooth(
                s.length(s.mul(yy, 0.65),
                         s.add(zz, radius * 0.47)), 0.13, 0.40))

            smear = s.maximum(s.mul(ring, 0.97),
                              s.mul(core, 0.52), s.mul(below, 0.66))

            broad_r = s.length(s.mul(yy, 0.41), s.mul(zz, 1.22))
            field = s.inv(s.smooth(broad_r, 0.29, 0.72))
            fields.append(s.mul(field, side))

        marks.append(s.mul(smear, side))

    breakup = s.add(0.57, s.mul(s.ramp(
        s.add(s.mul(patch, 0.68), s.mul(brush, 0.32)),
        0.26, 0.66), 0.43))

    mask = s.mul(s.maximum(*marks), breakup)
    return mask if upper else (mask, s.maximum(*fields))


# ---------------------------------------------------------------------
# Industrial paint and weathering
# ---------------------------------------------------------------------

def paint(name, colour, kind, roughness=0.49, metallic=0.16):
    s = Surface(name, colour)

    broad = s.noise(0.49, 4, 0.64, distortion=0.29)
    patch = s.noise(2.17, 4, 0.69, distortion=0.38)
    flake = s.noise(12.3, 4, 0.73, distortion=0.18)
    grit = s.noise(57.0, 3, 0.69)
    fine = s.noise(143.0, 2, 0.63)
    rain = s.noise(1.0, 4, 0.72, (14.0, 14.0, 0.98), 0.30)
    narrow = s.noise(1.0, 3, 0.69, (43.0, 43.0, 2.3), 0.19)
    brush = s.noise(1.0, 3, 0.67, (2.2, 2.2, 48.0), 0.30)

    exposure = s.ramp(s.wear, 0.38, 0.98)

    field = s.add(s.mul(patch, 0.43), s.mul(flake, 0.39),
                  s.mul(grit, 0.18))

    paint_field = s.add(s.mul(broad, 0.77), s.mul(patch, 0.23))
    repairs = s.ramp(paint_field, 0.541, 0.557)
    fade = s.smooth(paint_field, 0.30, 0.69)
    base = s.base
    orange_edge = 1.0

    if kind == "hull":
        below = s.math("LESS_THAN", s.z, 0.0)
        base = s.mix(rgb("122637"), rgb("A23121"), below)

    elif kind == "stack":
        orange = s.math("GREATER_THAN", s.z, 4.595)
        base = s.mix(rgb("122637"), rgb("E65216"), orange)

    elif kind == "fascia":
        # Both complete roof boundaries use absolute elevation only.
        lower_orange = s.mul(s.math("GREATER_THAN", s.z, 3.305),
                             s.math("LESS_THAN", s.z, 4.0))
        upper_orange = s.math("GREATER_THAN", s.z, 5.147)
        orange_edge = s.maximum(lower_orange, upper_orange)
        base = s.mix(rgb("122637"), rgb("E65216"), orange_edge)

    tonal = s.palette(broad, [
        (0.12, "929B9A"), (0.35, "CBD0CB"),
        (0.58, "ECEBDD"), (0.85, "FFF9EA")])

    base = s.mix(base, tonal, 0.44, "MULTIPLY")
    base = s.mix(base, (0.61, 0.72, 0.77, 1.0),
                 s.mul(repairs, 0.49), "MULTIPLY")

    brush_tone = s.palette(brush, [
        (0.21, "B9BBB1"), (0.77, "FFF9EC")])

    base = s.mix(base, brush_tone, 0.24, "MULTIPLY")

    chalk_strength = 0.043
    if kind in {"house", "bulwark", "fascia", "door", "casing"}:
        chalk_strength = 0.084
    if kind in {"iron", "chain", "steel", "winch", "soot",
                "exhaust", "brake", "gear", "gasket"}:
        chalk_strength = 0.018
    if kind in {"hull", "roof", "stack"}:
        chalk_strength = 0.024
    if kind == "fascia":
        chalk_strength = s.add(0.024, s.mul(orange_edge, 0.060))

    base = s.mix(base, rgb("C4C5B3"), s.mul(fade, chalk_strength))

    edge = s.mul(exposure, 0.31)
    local_rust = 0.0
    stain = 0.0
    origin_rust = 0.0
    grime = 0.0
    feature_height = 0.0
    bare_factor = 0.78
    protected = 0.0
    rub = 0.0
    grease = 0.0
    hard_damage = 0.0
    roof_damage = 0.0

    if kind in {"house", "bulwark", "fascia", "door", "casing"}:
        if kind == "bulwark":
            top = s.inv(s.ramp(s.v, 0.048, 0.346))
            low = s.inv(s.ramp(s.w, 0.018, 0.191))
        elif kind == "fascia":
            top = s.add(0.35, s.mul(fade, 0.55))
            low = 0.11
        elif kind == "casing":
            top = s.ramp(s.z, 1.498, 1.832)
            low = s.inv(s.ramp(s.z, 1.402, 1.619))
        else:
            top = s.ramp(s.z, 2.186, 3.252)
            low = s.inv(s.ramp(s.z, 1.454, 2.074))

        sunny = s.ramp(s.x, -1.54, 1.46)
        bleach = s.clamp(s.add(
            s.mul(top, s.add(0.27, s.mul(patch, 0.56))),
            s.mul(sunny, broad, 0.26)))

        base = s.mix(base, rgb("E48A6B"), s.mul(bleach, orange_edge))
        base = s.mix(base, rgb("592B1B"),
                     s.mul(low, s.add(0.22, s.mul(broad, 0.51)),
                           orange_edge))

        if kind in {"house", "bulwark"}:
            repair, roller = repaint_patches(s, kind, flake, brush)

            if kind == "house":
                repaint = s.mix(rgb("C9532B"), rgb("DE6737"), patch)
                base = s.mix(base, repaint, s.mul(repair, 0.62))
                base = s.mix(base, rgb("E17C51"), s.mul(roller, 0.29))
            else:
                repaint = s.mix(rgb("AF3F1B"), rgb("CC4A20"), patch)
                base = s.mix(base, repaint, s.mul(repair, 0.68))
                base = s.mix(base, rgb("D4653F"), s.mul(roller, 0.48))

            feature_height = s.add(s.mul(repair, 0.055),
                                   s.mul(roller, 0.19))

    if kind in {"hull", "bulwark"}:
        stain, origin_rust = source_streaks(s, kind, rain, narrow)

    if kind == "bulwark":
        lip = s.inv(s.ramp(s.v, 0.051, 0.122))
        toe = s.inv(s.ramp(s.abs(s.w), 0.018, 0.097))
        edge = s.maximum(edge, lip, toe)

        att = s.node("ShaderNodeAttribute")
        att.attribute_name = "recess"
        ru, rv, active = s.separate(att.outputs["Vector"])

        dist = s.maximum(s.abs(ru), s.abs(rv))
        rim = s.mul(s.inv(s.ramp(dist, 1.006, 1.286)), active)

        bleed = s.mul(s.ramp(s.abs(ru), 0.78, 0.98),
                      s.inv(s.ramp(s.abs(ru), 1.04, 1.24)),
                      s.inv(s.ramp(rv, -0.97, -0.64)), active)

        edge = s.maximum(edge, rim)
        local_rust = s.add(s.mul(rim, 0.49),
                           s.mul(bleed, rain, 0.54),
                           s.mul(origin_rust, 0.74))

        feature_height = s.add(feature_height, s.mul(rim, -0.19))
        cap = s.math("LESS_THAN", s.v, 0.069)
        base = s.mix(base, rgb("DAD6BF"), cap)

        rubbing = tyre_contact(s, patch, brush, True)
        base = s.mix(base, rgb("221F1B"), s.mul(rubbing, 0.83))
        local_rust = s.add(local_rust,
                           s.mul(rubbing, s.ramp(flake, 0.52, 0.68), 0.41))

    if kind == "scupper":
        local_rust = s.add(0.31, s.mul(patch, 0.50))
        grime = 0.37
        edge = exposure

    if kind == "house":
        xx = s.abs(s.x)
        side = s.ramp(xx, 1.31, 1.61)
        front = s.inv(s.ramp(s.y, -2.79, -2.54))
        rear = s.ramp(s.y, 1.30, 1.62)

        protected = s.mul(side, s.band(s.y, -1.108, 0.51, 0.73),
                          s.band(s.z, 2.052, 0.121, 0.217))
        clear = s.sub(1.0, s.mul(protected, 0.91))

        soft_vertical = s.noise(1.0, 4, 0.68,
                                (5.1, 5.1, 0.66), 0.34)
        wash = s.noise(1.0, 4, 0.65, (20.0, 20.0, 1.48), 0.28)

        flow = s.add(s.mul(soft_vertical, 0.60),
                     s.mul(rain, 0.27), s.mul(wash, 0.13))

        sunline = s.add(3.076, s.mul(s.sub(broad, 0.5), 0.146),
                        s.mul(s.sub(soft_vertical, 0.5), 0.071))

        chalk = s.mul(s.smooth(s.z, 2.34, sunline),
                      s.inv(s.smooth(s.z, sunline, 3.268)),
                      s.ramp(flow, 0.29, 0.62), clear)

        base = s.mix(base, rgb("EA9C7B"), s.mul(chalk, 0.49))

        wash_down = s.mul(s.smooth(flow, 0.422, 0.637),
                          s.ramp(s.z, 1.48, 2.25), clear)

        base = s.mix(base, rgb("97482D"), s.mul(wash_down, 0.26))

        clean_run = s.mul(s.inv(s.ramp(flow, 0.31, 0.476)),
                          s.ramp(s.z, 1.41, 2.88), clear)

        base = s.mix(base, rgb("E78B65"), s.mul(clean_run, 0.35))

        # Independent planar projections stop stiffener relief before
        # either curved shoulder. No periodic welds cross the rolled plate.

        straight_side = s.mul(
            s.smooth(s.y, -2.165, -1.943),
            s.inv(s.smooth(s.y, 1.071, 1.238)),
            s.smooth(xx, 1.573, 1.647))

        flat_front = s.mul(
            s.inv(s.smooth(s.y, -2.830, -2.737)),
            s.inv(s.smooth(xx, 0.615, 0.815)))

        flat_rear = s.mul(
            s.smooth(s.y, 1.536, 1.593),
            s.inv(s.smooth(xx, 1.080, 1.284)))

        bay_side = s.abs(s.sin(s.mul(s.add(s.y, 0.131), PI / 0.562)))
        bay_end = s.abs(s.sin(s.mul(s.add(s.x, 0.131), PI / 0.562)))

        flat_end = s.maximum(flat_front, flat_rear)

        bay_shape = s.add(s.mul(bay_side, bay_side, straight_side),
                          s.mul(bay_end, bay_end, flat_end))

        bay_shape = s.mul(bay_shape,
                          s.ramp(s.z, 1.414, 1.795),
                          s.inv(s.ramp(s.z, 2.921, 3.274)),
                          s.add(0.52, s.mul(patch, 0.66)), clear)

        weld = s.add(
            s.mul(s.inv(s.ramp(bay_side, 0.009, 0.041)), straight_side),
            s.mul(s.inv(s.ramp(bay_end, 0.009, 0.041)), flat_end))

        feature_height = s.add(feature_height,
                               s.mul(bay_shape, -0.81),
                               s.mul(weld, 0.073),
                               s.mul(wash, 0.025))

        port_rust = []
        port_chips = []
        port_stains = []

        port_specs = [
            (-0.217, 2.612, 0.2525, 0.88, 0.13),
            (-1.237, 2.612, 0.2525, 0.76, -0.15),
            (-2.155, 2.612, 0.2425, 1.00, 0.16)
        ]

        for i, (yy, zz, rr, intensity, offset) in enumerate(port_specs):
            dx = s.sub(s.y, yy)
            dz = s.sub(s.z, zz)
            pr = s.length(dx, dz)
            angle = s.math("ARCTAN2", dz, dx)

            irregular = s.add(s.mul(s.sub(flake, 0.5), 0.046),
                              s.mul(s.sub(patch, 0.5), 0.029),
                              s.mul(s.sin(s.add(s.mul(angle, 3.0),
                                                1.87 * i)), 0.009))

            dist = s.abs(s.sub(s.add(pr, irregular), rr))
            rim = s.mul(s.inv(s.ramp(dist, 0.009, 0.054)), side)
            lower = s.inv(s.ramp(dz, -0.235, 0.101))

            failure = s.ramp(s.add(s.mul(flake, 0.41),
                                    s.mul(patch, 0.33),
                                    s.mul(grit, 0.12),
                                    s.mul(lower, 0.20)),
                             0.504, 0.626)

            broken = s.mul(rim, failure, intensity)
            port_rust.append(broken)
            port_chips.append(s.mul(broken, s.ramp(grit, 0.36, 0.61)))

            for j, lateral in enumerate((offset, -offset * 0.74)):
                length = 0.389 + i * 0.128 + j * 0.110
                drop = s.sub(zz - rr + 0.050, s.z)

                dx0 = s.add(s.sub(dx, lateral),
                            s.mul(s.sub(wash, 0.5), 0.032),
                            s.mul(drop, 0.013 * (-1 if j else 1)))

                width = 0.012 + 0.005 * j

                tear = s.mul(
                    s.inv(s.smooth(s.abs(dx0), 0.002, width)),
                    s.ramp(drop, -0.010, 0.020),
                    s.inv(s.ramp(drop, 0, length)),
                    s.add(0.37, s.mul(rain, 0.79)), side)

                port_stains.append(tear)

        fp = s.length(s.sub(xx, 0.418), s.sub(s.z, 2.599))

        front_ring = s.mul(
            s.band(s.add(fp, s.mul(s.sub(flake, 0.5), 0.043)),
                   0.228, 0.008, 0.050),
            s.ramp(field, 0.461, 0.609), front)

        broken_ring = s.maximum(front_ring, *port_rust)
        chips = s.maximum(front_ring, *port_chips)

        sill_height = s.add(1.476, s.mul(s.sub(patch, 0.5), 0.146),
                            s.mul(s.sub(flake, 0.5), 0.068))

        sill = s.inv(s.ramp(s.z, sill_height,
                            s.add(sill_height, 0.151)))

        sill_break = s.mul(sill, s.ramp(field, 0.382, 0.549))

        corners = s.mul(s.ramp(xx, 1.34, 1.65),
                        s.maximum(s.inv(s.ramp(s.y, -2.51, -2.17)),
                                  s.ramp(s.y, 1.13, 1.48)))

        edge = s.maximum(s.mul(edge, 0.34), broken_ring,
                         sill_break, s.mul(corners, 0.61))

        local_rust = s.add(s.mul(broken_ring, 0.82),
                           s.mul(sill_break, 0.73),
                           s.mul(corners, s.ramp(field, 0.46, 0.61), 0.38))

        hard_damage = s.maximum(chips, s.mul(sill_break,
                                              s.ramp(flake, 0.436, 0.61)))

        stain = s.mul(s.maximum(*port_stains), 0.94)

        handed = s.math("GREATER_THAN", s.x, 0.0)
        handle_y = s.add(0.542, s.mul(handed, 0.518))

        handle_d = s.length(s.mul(s.sub(s.y, handle_y), 0.87),
                            s.sub(s.z, 2.244))

        handle = s.mul(s.inv(s.smooth(handle_d, 0.093, 0.332)), side)

        handrail = s.mul(s.band(s.z, 1.941, 0.028, 0.154),
                         s.band(s.y, 0.677, 0.39, 1.32),
                         side, s.ramp(flow, 0.32, 0.59))

        grease = s.mul(s.maximum(handle, s.mul(handrail, 0.77)),
                       s.add(0.32, s.mul(patch, 0.84)), clear)

        grime = s.add(s.mul(rear, s.ramp(s.z, 2.08, 3.28), 0.39),
                      s.mul(sill, s.inv(patch), 0.39),
                      s.mul(grease, 0.59))

    if kind == "door":
        qx = s.sub(s.abs(s.u), 0.712)
        qy = s.mul(s.sub(s.abs(s.v), 0.869), 2.23)

        dist = s.add(s.length(s.maximum(qx, 0), s.maximum(qy, 0)),
                     s.minimum(s.maximum(qx, qy), 0.0))

        a = s.add(dist, 0.712)
        gasket = s.ramp(a, 0.854, 0.881)
        bead = s.band(a, 0.904, 0.012, 0.032)
        border = s.ramp(a, 0.954, 0.990)
        rubbed = s.mul(gasket, s.ramp(field, 0.421, 0.604))

        base = s.mix(base, rgb("413D34"), gasket)
        base = s.mix(base, rgb("171E1D"), bead)
        base = s.mix(base, rgb("ADA48A"), s.mul(rubbed, 0.59))
        base = s.mix(base, rgb("49382C"), border)

        sill = s.inv(s.ramp(s.v, -0.97, -0.71))
        dog_x = s.band(s.abs(s.u), 0.802, 0.062, 0.134)
        dog_y = s.band(s.abs(s.v), 0.641, 0.041, 0.081)
        dogs = s.mul(dog_x, dog_y)

        hand_d = s.length(s.mul(s.sub(s.u, 0.55), 0.40),
                          s.add(s.v, 0.037))

        grease = s.mul(s.inv(s.smooth(hand_d, 0.025, 0.248)),
                       s.add(0.427, s.mul(flake, 0.73)))

        grime = s.mul(grease, 0.54)
        base = s.mix(base, rgb("5B5243"), dogs)

        edge = s.maximum(gasket, sill, dogs)

        local_rust = s.add(s.mul(sill, field, 0.85),
                           s.mul(gasket, s.ramp(field, 0.38, 0.59), 0.65),
                           s.mul(dogs, 0.26))

        feature_height = s.add(s.mul(gasket, 0.43),
                               s.mul(dogs, 0.74), s.mul(bead, -0.19))

    if kind == "gasket":
        edge = exposure
        local_rust = s.mul(s.ramp(field, 0.423, 0.618), 0.68)
        grime = s.mul(patch, 0.32)

    if kind == "casing":
        ax = s.abs(s.x)
        rear = s.ramp(s.y, 2.373, 2.420)

        panel = s.mul(rear, s.ramp(ax, 0.534, 0.565),
                      s.inv(s.ramp(ax, 1.339, 1.369)),
                      s.ramp(s.z, 1.471, 1.503),
                      s.inv(s.ramp(s.z, 1.692, 1.723)))

        slat = s.ramp(s.sin(s.mul(s.add(s.z, 0.007), TAU / 0.044)),
                      -0.24, 0.04)

        grille = s.mul(panel, slat)
        base = s.mix(base, rgb("111A1D"), panel)
        base = s.mix(base, rgb("53605F"), grille)

        frame = s.mul(rear,
                      s.maximum(s.band(ax, 0.555, 0.008, 0.024),
                                s.band(ax, 1.352, 0.008, 0.024),
                                s.band(s.z, 1.490, 0.007, 0.021),
                                s.band(s.z, 1.707, 0.007, 0.021)))

        edge = s.maximum(edge, frame)

        feature_height = s.add(s.mul(panel, -0.41),
                               s.mul(grille, 0.78), s.mul(frame, 0.39))

        local_rust = s.mul(frame, field, 0.65)
        grime = s.mul(s.inv(s.ramp(s.z, 1.424, 1.66)), 0.44)

    if kind == "stack":
        straps = s.maximum(
            s.band(s.z, 2.154, 0.011, 0.033),
            s.band(s.z, 3.544, 0.012, 0.032),
            s.band(s.z, 4.824, 0.021, 0.048),
            s.band(s.z, 5.316, 0.018, 0.044))

        seam = s.band(s.abs(s.sub(s.abs(s.x), 1.17)), 0.285,
                      0.003, 0.010)

        base = s.mix(base, rgb("505A56"), s.mul(straps, 0.77))
        feature_height = s.add(s.mul(straps, 0.72), s.mul(seam, 0.31))

        heat = s.ramp(s.z, 4.904, 5.357)
        base = s.mix(base, rgb("944A2B"), s.mul(heat, patch, 0.80))

        soot = s.mul(s.ramp(s.z, 4.982, 5.392),
                     s.add(0.52, s.mul(rain, 0.57)))

        aft = s.ramp(s.y, 1.870, 2.295)

        grime = s.clamp(s.add(soot, s.mul(aft, broad, 0.22)))
        local_rust = s.mul(straps, field, 0.59)
        edge = s.maximum(s.mul(edge, 0.42), straps)

    if kind == "exhaust":
        heat = s.palette(patch, [
            (0.20, "151A19"), (0.39, "25241F"),
            (0.56, "363A36"), (0.74, "59412B")])

        base = s.mix(base, heat, 0.94)

        grime = s.add(0.39, s.mul(s.ramp(s.z, 5.381, 5.851),
                                  s.add(0.27, s.mul(broad, 0.31))))

        local_rust = s.mul(s.ramp(flake, 0.553, 0.711), 0.38)
        edge = s.mul(exposure, 0.68)
        bare_factor = 0.19

    if kind == "soot":
        grime = s.add(0.64, s.mul(patch, 0.35))
        bare_factor = 0.06

    if kind == "deck":
        seam_y = s.abs(s.sin(s.mul(s.add(s.y, 0.13), PI / 1.26)))
        seam_x = s.abs(s.sin(s.mul(s.add(s.x, 0.18), PI / 1.39)))
        seam = s.inv(s.ramp(s.minimum(seam_y, seam_x), 0.003, 0.020))

        d = nearest(s, s.y, (-3, -2, -1, 0, 1, 2, 3))
        foot_d = s.length(s.sub(s.abs(s.x), 2.006), d)
        foot = s.inv(s.ramp(foot_d, 0.034, 0.156))
        foot_ring = s.band(foot_d, 0.052, 0.008, 0.022)

        house_corner = s.mul(
            s.inv(s.ramp(s.abs(s.sub(s.abs(s.x), 1.65)), 0.027, 0.189)),
            s.inv(s.ramp(s.abs(s.add(s.y, 0.63)), 1.79, 2.24)))

        local_rust = s.add(s.mul(seam, 0.30), s.mul(foot, 0.71),
                           s.mul(foot_ring, 0.39))

        edge = s.maximum(edge, foot_ring)

        feature_height = s.add(s.mul(seam, 0.39), s.mul(foot_ring, 0.38))

        grime = s.add(s.mul(s.ramp(s.y, 2.14, 3.41),
                            s.ramp(patch, 0.30, 0.62), 0.53),
                      s.mul(house_corner, 0.41))

        base = s.mix(base, rgb("222A28"), s.mul(seam, 0.51))

    if kind in {"winch", "iron", "gear", "brake", "chain", "steel"}:
        grime = s.mul(s.ramp(patch, 0.32, 0.68), 0.37)
        edge = s.mul(exposure, 0.84)
        local_rust = s.mul(s.ramp(field, 0.503, 0.649), 0.42)

        if kind == "chain":
            local_rust = s.mul(s.ramp(field, 0.427, 0.634), 0.69)

        if kind == "steel":
            local_rust = s.mul(local_rust, 0.43)
            grime = s.mul(grime, 0.53)

        if kind == "gear":
            dy = s.sub(s.y, 3.113)
            dz = s.sub(s.z, 1.959)
            r = s.length(dy, dz)
            a = s.math("ARCTAN2", dz, dy)

            rim = s.band(r, 0.239, 0.012, 0.027)
            hub = s.inv(s.ramp(r, 0.081, 0.094))

            bolts = s.mul(s.band(r, 0.200, 0.011, 0.024),
                          s.ramp(s.cos(s.mul(a, 8)), 0.82, 0.98))

            raised = s.maximum(rim, hub, bolts)
            base = s.mix(base, rgb("899087"), s.mul(raised, 0.75))
            feature_height = s.mul(raised, 0.83)

        if kind == "brake":
            base = s.mix(base, rgb("77533D"), 0.47)
            grime = s.mul(grime, 1.24)

        if kind == "winch":
            r = s.length(s.sub(s.y, 3.110), s.sub(s.z, 1.990))
            angle = s.math("ARCTAN2", s.sub(s.z, 1.990), s.sub(s.y, 3.110))
            rim = s.band(r, 0.491, 0.012, 0.037)

            bolts = s.mul(s.band(r, 0.397, 0.015, 0.037),
                          s.ramp(s.cos(s.mul(angle, 10)), 0.90, 0.98))

            on_drum = s.band(s.abs(s.x), 0.477, 0.041, 0.059)
            raised = s.mul(s.maximum(rim, bolts), on_drum)
            base = s.mix(base, rgb("8D8B78"), s.mul(raised, 0.69))
            feature_height = s.mul(raised, 0.64)

    if kind == "portframe":
        local_rust = s.mul(s.ramp(field, 0.455, 0.628), 0.48)
        edge = s.mul(exposure, 0.80)

    if kind in {"white", "whiteedge"}:
        rear = s.ramp(s.y, -0.15, 0.46)
        soot_zone = s.mul(rear, s.ramp(s.z, 3.52, 4.93))
        grime = s.mul(soot_zone, patch, 0.49)

        if kind == "whiteedge":
            cap_zone = s.mul(s.ramp(s.abs(s.x), 1.66, 2.08),
                             s.inv(s.ramp(s.z, 1.97, 2.29)))

            rail_zone = s.mul(s.band(s.abs(s.x), 2.006, 0.020, 0.063),
                              s.inv(s.ramp(s.z, 1.42, 1.60)))

            edge = s.maximum(s.mul(exposure, 0.62),
                             s.mul(cap_zone, 0.86), rail_zone)

            local_rust = s.add(
                s.mul(cap_zone, s.ramp(field, 0.521, 0.612), 0.54),
                s.mul(rail_zone, s.ramp(field, 0.389, 0.556), 0.78))

    if kind == "vent":
        foot = s.inv(s.smooth(s.z, 5.354, 5.390))

        mouth = s.mul(s.smooth(s.z, 5.423, 5.438),
                      s.inv(s.smooth(s.z, 5.465, 5.473)))

        cap_rim = s.band(s.z, 5.480, 0.005, 0.018)
        base = s.mix(base, rgb("202927"), mouth)

        local_rust = s.mul(foot, s.ramp(field, 0.386, 0.584), 0.78)
        grime = s.add(s.mul(foot, 0.17), s.mul(mouth, 0.46))
        edge = s.maximum(s.mul(foot, 0.86), s.mul(cap_rim, 0.56))

        bolts = s.mul(
            foot,
            s.ramp(s.cos(s.mul(s.math("ARCTAN2", s.v, s.u), 6.0)),
                   0.84, 0.986),
            s.band(s.z, 5.358, 0.002, 0.006))

        base = s.mix(base, rgb("78674C"), bolts)
        feature_height = s.mul(bolts, 0.42)

    if kind == "ventgap":
        base = s.mix(rgb("0B1212"), rgb("252C29"), patch)
        grime = 0.20
        edge = 0.03
        local_rust = s.mul(s.ramp(field, 0.55, 0.68), 0.20)

    if kind in {"roof", "fascia"}:
        x = s.abs(s.x)
        upper = s.math("GREATER_THAN", s.z, 4.5)

        sites = [
            (1.86, -1.693, 3.442, 0.17, 0.326, 0.081),
            (1.872, 0.448, 3.431, 0.16, 0.144, 0.092),
            (-1.852, -0.486, 3.448, 0.22, 0.442, 0.076),
            (-1.736, 1.403, 3.422, 0.18, 0.169, 0.069),
            (0.439, -3.162, 3.442, 0.381, 0.21, 0.084),
            (-1.109, -3.033, 3.424, 0.135, 0.17, 0.057),
            (1.073, 1.596, 3.433, 0.27, 0.20, 0.079),
            (-1.721, -1.769, 5.270, 0.18, 0.288, 0.082),
            (0.791, -3.054, 5.267, 0.244, 0.17, 0.071)
        ]

        failures = []

        for xx, yy, zz, rx, ry, rz in sites:
            dx = s.div(s.sub(s.x, xx), rx)
            dy = s.div(s.sub(s.y, yy), ry)
            dz = s.div(s.sub(s.z, zz), rz)

            d = s.length(s.length(dx, dy), dz)

            d = s.add(d, s.mul(s.sub(flake, 0.5), 0.65),
                      s.mul(s.sub(patch, 0.5), 0.74))

            failures.append(s.inv(s.smooth(d, 0.49, 1.13)))

        roof_damage = s.maximum(*failures)

        roof_damage = s.mul(
            roof_damage,
            s.add(0.48, s.mul(s.ramp(field, 0.32, 0.61), 0.52)))

        edge = s.add(0.034, s.mul(roof_damage, 0.96))
        local_rust = s.mul(roof_damage, 0.70)
        bare_factor = 0.21
        hard_damage = s.mul(roof_damage, s.ramp(flake, 0.432, 0.638))

        if kind == "roof":
            mast_d = s.length(s.x, s.add(s.y, 0.710))
            radar_d = s.length(s.x, s.add(s.y, 2.190))
            vent_d = s.length(s.sub(x, 1.493), s.add(s.y, 2.518))

            foot = s.maximum(s.band(mast_d, 0.133, 0.027, 0.121),
                             s.band(radar_d, 0.229, 0.026, 0.109))

            foot = s.mul(foot, upper)

            vent_foot = s.mul(
                upper, s.band(vent_d, 0.134, 0.011, 0.044),
                s.ramp(field, 0.369, 0.58))

            edge = s.maximum(edge, foot, vent_foot)

            local_rust = s.add(local_rust, s.mul(foot, 0.39),
                               s.mul(vent_foot, 0.54))

            soot = s.mul(s.ramp(s.y, -0.72, 0.55),
                         s.inv(s.ramp(s.abs(s.sub(x, 1.17)), 0.23, 1.01)),
                         s.add(0.26, s.mul(patch, 0.63)))

            grime = s.add(s.mul(s.ramp(s.y, -0.58, 1.68), patch, 0.33),
                          s.mul(soot, 0.72))

    if kind == "hull":
        bow_field = s.mul(s.inv(s.ramp(s.y, -3.835, -3.111)),
                          s.ramp(s.abs(s.x), 1.30, 1.83),
                          s.band(s.z, 0.889, 0.149, 0.304))

        stern_field = s.mul(s.ramp(s.y, 4.019, 4.383),
                            s.inv(s.ramp(s.abs(s.x), 0.81, 1.49)),
                            s.band(s.z, 0.912, 0.143, 0.303))

        protected = s.maximum(bow_field, stern_field)
        clear = s.sub(1.0, s.mul(protected, 0.94))

        smear, tyre_zone = tyre_contact(s, patch, brush)

        scour = s.noise(1.0, 4, 0.64, (1.15, 0.50, 2.45), 0.28)
        chalk = s.noise(1.0, 3, 0.66, (2.18, 0.84, 4.05), 0.21)

        rub_field = s.add(s.mul(scour, 0.52), s.mul(chalk, 0.24),
                          s.mul(tyre_zone, 0.24))

        zone = s.mul(s.ramp(s.z, 0.072, 0.312),
                     s.inv(s.ramp(s.z, 1.043, 1.327)),
                     s.ramp(s.abs(s.x), 1.42, 1.96), clear)

        rub = s.mul(s.smooth(rub_field, 0.406, 0.635), zone)

        abrasion = s.mix(rgb("374B56"), rgb("667274"),
                         s.ramp(scour, 0.31, 0.76))

        base = s.mix(base, abrasion, s.mul(rub, 0.61))

        scratch_specs = [
            (-1, -2.005, 0.671, 2.33, 0.019, 0.008),
            (-1, -0.170, 0.511, 1.68, -0.026, 0.005),
            (-1, 1.477, 0.902, 2.47, 0.016, 0.009),
            (-1, 2.141, 0.781, 1.79, -0.014, 0.005),
            (-1, -0.490, 1.006, 2.08, -0.022, 0.007),
            (1, -1.870, 0.522, 2.77, -0.017, 0.007),
            (1, -1.237, 0.752, 1.63, 0.035, 0.005),
            (1, 0.338, 0.881, 2.94, -0.012, 0.009),
            (1, 2.177, 0.668, 2.11, 0.021, 0.007),
            (1, 1.899, 0.475, 1.94, 0.014, 0.005)
        ]

        scratches = []

        for sign, yy, zz, length, slope, width in scratch_specs:
            dy = s.sub(s.y, yy)

            dz = s.add(s.sub(s.z, zz), s.mul(dy, slope),
                       s.mul(s.sub(patch, 0.5), 0.014),
                       s.mul(s.sub(flake, 0.5), 0.005))

            line = s.mul(s.inv(s.smooth(s.abs(dz), width * 0.22, width)),
                         s.inv(s.smooth(s.abs(dy), length * 0.31,
                                        length * 0.50)),
                         s.ramp(s.mul(s.x, sign), 1.42, 1.90))

            scratches.append(line)

        scratch = s.mul(s.maximum(*scratches), clear,
                        s.add(0.17, s.mul(rub, 0.83)))

        base = s.mix(base, rgb("90938A"), s.mul(scratch, 0.66))

        smear = s.mul(smear, clear)
        base = s.mix(base, rgb("080D0F"), s.mul(smear, 0.91))

        local_rust = s.add(local_rust,
                           s.mul(smear, s.ramp(flake, 0.578, 0.702), 0.34))

        edge = s.maximum(s.mul(edge, 0.37), s.mul(smear, 0.47))

        sw = s.add(s.u, s.mul(s.sub(broad, 0.5), 0.031))
        zw = s.add(s.z, s.mul(s.sub(patch, 0.5), 0.008))

        frame = s.abs(s.sin(s.mul(s.add(sw, 0.171), PI / 0.646)))
        course = s.abs(s.sin(s.mul(s.add(zw, 0.126), PI / 0.728)))

        dent = s.mul(frame, frame, course, course,
                     s.add(0.37, s.mul(patch, 0.59)))

        seam_h = s.inv(s.ramp(course, 0.009, 0.036))

        stagger = s.mul(s.math("FLOOR", s.div(
            s.add(zw, 0.126), 0.728)), 0.707)

        vertical = s.abs(s.sin(s.mul(s.add(sw, stagger, 0.277),
                                      PI / 2.584)))

        seam_v = s.inv(s.ramp(vertical, 0.002, 0.012))
        weld = s.maximum(seam_h, seam_v)

        feature_height = s.add(s.mul(dent, -1.58),
                               s.mul(weld, 0.57),
                               s.mul(scratch, -0.26),
                               s.mul(rub, -0.035))

        base = s.mix(base, rgb("46504D"), s.mul(weld, 0.32))
        local_rust = s.add(local_rust, s.mul(weld, flake, 0.41))

    # Thick coats, exposed primer, oxidised centres and polished steel.

    chip_threshold = s.sub(0.676, s.mul(edge, 0.162))
    chip_field = s.sub(field, chip_threshold)

    chip = s.mul(s.ramp(chip_field, -0.007, 0.013),
                 s.add(0.043, s.mul(edge, 0.91)))

    core = s.mul(s.ramp(chip_field, 0.014, 0.046), edge)
    isolated = s.mul(s.ramp(field, 0.662, 0.718), 0.27)

    running = s.mul(s.ramp(s.add(s.mul(rain, 0.65),
                                  s.mul(narrow, 0.35)), 0.613, 0.739),
                    s.add(0.034, s.mul(edge, 0.15)))

    if kind in {"white", "fascia", "vent"}:
        chip = s.mul(chip, 0.61)
        isolated = s.mul(isolated, 0.34)
        running = s.mul(running, 0.64)

    if kind in {"roof", "fascia"}:
        chip = s.mul(chip, roof_damage, 0.67)
        isolated = s.mul(isolated, roof_damage, 0.13)
        running = s.mul(running, 0.035)

    if kind == "stack":
        chip = s.mul(chip, 0.46)
        isolated = s.mul(isolated, 0.13)
        running = s.mul(running, 0.25)

    if kind in {"steel", "iron", "exhaust", "chain", "scupper",
                "brake", "winch", "gear"}:
        chip = s.mul(chip, 0.56)

    if kind == "deck":
        running = s.mul(running, 0.09)

    if kind == "hull":
        isolated = s.mul(isolated, 0.21)

    clean_factor = s.sub(1.0, s.mul(protected, 0.90))

    rust = s.mul(s.clamp(s.add(chip, isolated, running, local_rust)),
                 clean_factor)

    stain = s.mul(stain, clean_factor)
    core = s.mul(s.maximum(core, hard_damage), clean_factor)

    rust_col = s.palette(s.add(s.mul(patch, 0.56), s.mul(flake, 0.44)), [
        (0.18, "241D18"), (0.35, "472B20"), (0.50, "773D23"),
        (0.62, "A2552A"), (0.83, "C48247")])

    primer = s.mul(s.ramp(chip_field, -0.038, -0.007),
                   edge, 0.36, clean_factor)

    base = s.mix(base, rgb("92533B"), primer)
    base = s.mix(base, rust_col, rust)
    base = s.mix(base, rgb("3B251B"), s.mul(core, 0.81))

    runoff_colour = s.mix(rgb("A65C33"), rgb("41281B"),
                           s.ramp(stain, 0.22, 0.83))

    base = s.mix(base, runoff_colour, s.mul(stain, 0.87))
    base = s.mix(base, rgb("30231B"), s.mul(origin_rust, 0.74))

    bare = s.mul(edge, s.ramp(grit, 0.648, 0.742),
                 s.ramp(flake, 0.42, 0.59), bare_factor, clean_factor)

    base = s.mix(base, rgb("8A938D"), bare)
    base = s.mix(base, rgb("101615"), s.clamp(grime))

    salt_field = s.add(s.mul(grit, 0.31), s.mul(flake, 0.44),
                       s.mul(patch, 0.25))

    salt = s.mul(s.ramp(salt_field, 0.593, 0.694),
                 s.add(0.048, s.mul(edge, 0.19)), clean_factor)

    if kind == "hull":
        salt = s.mul(salt, 0.30)

    if kind in {"roof", "fascia"}:
        salt = s.mul(salt, 0.44)

    base = s.mix(base, rgb("C5C7B6"), salt)

    height = s.add(s.mul(fine, 0.084), s.mul(grit, 0.15),
                   s.mul(brush, 0.13), s.mul(rust, 0.18),
                   s.mul(chip, -0.34), s.mul(primer, 0.29),
                   s.mul(hard_damage, -0.31), feature_height)

    rough = s.clamp(s.add(roughness - 0.128, s.mul(grit, 0.13),
                          s.mul(patch, 0.104), s.mul(rust, 0.18),
                          s.mul(salt, 0.19), s.mul(grime, -0.109),
                          s.mul(grease, -0.104), s.mul(rub, 0.048)))

    metal = s.clamp(s.add(s.mul(metallic, s.inv(rust)),
                          s.mul(bare, 0.72)))

    if kind == "hull":
        microgrowth = s.noise(1.0, 4, 0.73, (24.0, 24.0, 8.0), 0.45)
        hair_noise = s.noise(1.0, 3, 0.74, (87.0, 87.0, 5.6), 0.32)

        drift = s.add(s.mul(s.sub(patch, 0.5), 0.072),
                      s.mul(s.sub(flake, 0.5), 0.037),
                      s.mul(s.sub(microgrowth, 0.5), 0.022))

        level = s.add(s.z, 0.023, drift)

        weed = s.mul(s.inv(s.ramp(s.abs(level), 0.013, 0.047)),
                     s.add(0.39, s.mul(s.ramp(patch, 0.302, 0.570), 0.61)))

        hairs = s.mul(s.inv(s.ramp(level, -0.017, -0.003)),
                      s.ramp(level, -0.121, -0.035),
                      s.ramp(hair_noise, 0.524, 0.652),
                      s.ramp(microgrowth, 0.336, 0.595))

        weed = s.maximum(weed, s.mul(hairs, 0.86))

        weed_col = s.palette(s.add(s.mul(patch, 0.52),
                                    s.mul(microgrowth, 0.48)), [
            (0.15, "171C13"), (0.35, "282C19"),
            (0.53, "414326"), (0.73, "5C522B"), (0.90, "716343")])

        base = s.mix(base, weed_col, weed)

        dried = s.mul(s.band(level, 0.046, 0.004, 0.022),
                      s.ramp(s.add(s.mul(microgrowth, 0.48),
                                   s.mul(flake, 0.52)), 0.361, 0.604))

        base = s.mix(base, rgb("938967"), s.mul(dried, 0.46))

        shells = s.inv(s.ramp(s.cells(54.0), 0.092, 0.201))

        clusters = s.mul(s.band(level, -0.082, 0.031, 0.119),
                         s.ramp(patch, 0.565, 0.672),
                         s.ramp(microgrowth, 0.46, 0.67))

        barnacles = s.mul(shells, clusters)
        base = s.mix(base, rgb("9D9875"), s.mul(barnacles, 0.81))

        oxide_patch = s.mul(s.math("LESS_THAN", s.z, -0.061),
                            s.ramp(paint_field, 0.552, 0.596), 0.35)

        base = s.mix(base, rgb("732D23"), oxide_patch)

        oxide_fade = s.mul(s.math("LESS_THAN", s.z, -0.12),
                           s.ramp(flake, 0.55, 0.67), 0.19)

        base = s.mix(base, rgb("B9563A"), oxide_fade)

        damp = s.inv(s.ramp(s.z, -0.19, 0.548))

        rough = s.clamp(s.add(rough, s.mul(damp, -0.149),
                              s.mul(barnacles, 0.26), s.mul(dried, 0.12)))

        height = s.add(height, s.mul(weed, 0.21),
                       s.mul(hairs, 0.18), s.mul(barnacles, 0.57))

        s.finish(base, rough, metal, height, 0.018, 0.65)

    elif kind == "house":
        s.finish(base, rough, metal, height, 0.014, 0.64)

    else:
        s.finish(base, rough, metal, height, 0.010, 0.48)


# ---------------------------------------------------------------------
# Rubber tyres, fender blocks and life ring
# ---------------------------------------------------------------------

def rubber(name, kind):
    s = Surface(name, "202625")

    broad = s.noise(0.95, 5, 0.68)
    medium = s.noise(6.7, 4, 0.72)
    fine = s.noise(62, 3, 0.73)
    dust = s.noise(163, 2, 0.63)

    tone = s.add(s.mul(broad, 0.51), s.mul(medium, 0.49))

    base = s.palette(tone, [
        (0.14, "0A0F10"), (0.33, "171D1E"),
        (0.51, "292F2F"), (0.68, "404540"), (0.87, "565B52")])

    scrape = s.mul(s.ramp(s.add(s.mul(fine, 0.53),
                                  s.mul(medium, 0.47)), 0.531, 0.687),
                   s.wear)

    base = s.mix(base, rgb("74786F"), s.mul(scrape, 0.30))

    height = s.add(s.mul(fine, 0.37), s.mul(dust, 0.20))
    rough = s.add(0.465, s.mul(medium, 0.24))
    distance = 0.012
    strength = 0.43
    metal = 0.0

    if kind == "tyre":
        angle = s.math("ARCTAN2", s.v, s.u)
        radius = s.length(s.u, s.v)
        axial = s.abs(s.w)
        tread_zone = s.ramp(radius, 0.837, 0.933)

        pattern = s.add(s.mul(angle, 17.0), s.mul(axial, 2.55),
                        s.mul(s.sin(s.mul(s.w, 5.3)), 0.22))

        block = s.inv(s.ramp(s.abs(s.sin(pattern)), 0.084, 0.285))

        grooves = s.maximum(s.band(axial, 0.344, 0.036, 0.096),
                            s.band(axial, 0.036, 0.024, 0.075))

        worn = s.add(0.46, s.mul(medium, 0.53))
        tread = s.mul(s.maximum(grooves, block), tread_zone, worn)

        ribs = s.maximum(s.band(radius, 0.590, 0.006, 0.021),
                         s.band(radius, 0.750, 0.004, 0.014),
                         s.band(radius, 0.818, 0.006, 0.018))

        ribs = s.mul(ribs, s.ramp(axial, 0.55, 0.79), s.inv(tread_zone))

        scuff = s.mul(s.ramp(medium, 0.394, 0.661),
                      s.ramp(axial, 0.57, 0.83))

        base = s.mix(base, rgb("646861"), s.mul(scuff, 0.52))
        base = s.mix(base, rgb("080D0E"), s.mul(tread, 0.97))
        base = s.mix(base, rgb("50544D"), s.mul(ribs, 0.53))

        interior = s.mul(s.inv(s.ramp(radius, 0.526, 0.612)),
                         s.inv(s.ramp(axial, 0.48, 0.77)))

        base = s.mix(base, rgb("090D0E"), s.mul(interior, 0.83))

        height = s.add(s.mul(height, 0.23), s.mul(tread, -0.97),
                       s.mul(ribs, 0.36))

        distance = 0.022
        strength = 0.79

    if kind == "bow":
        u = s.abs(s.u)
        face_zone = s.inv(s.smooth(u, 0.53, 0.98))
        shoulder = s.ramp(u, 0.65, 1.016)
        joint = s.ramp(u, 0.87, 1.012)

        stone = s.noise(1.0, 4, 0.70, (3.0, 4.7, 2.1), 0.34)
        torn = s.noise(1.0, 4, 0.71, (19.0, 14.0, 3.6), 0.72)
        rubgrain = s.noise(1.0, 3, 0.65, (4.0, 3.0, 41.0), 0.22)

        different = s.add(0.5, s.mul(s.sin(s.add(
            s.mul(s.w, 2.417), 0.47)), 0.5))

        rubber_tone = s.add(s.mul(stone, 0.39), s.mul(medium, 0.37),
                            s.mul(different, 0.24))

        base = s.palette(rubber_tone, [
            (0.11, "0E1415"), (0.34, "191F20"),
            (0.55, "292E2E"), (0.84, "414541")])

        working = s.mul(s.inv(s.smooth(s.abs(s.x), 0.27, 1.48)),
                        s.smooth(s.z, 0.58, 0.83),
                        s.inv(s.smooth(s.z, 1.24, 1.68)),
                        s.add(0.37, s.mul(stone, 0.79)))

        burnish = s.mul(working, s.add(0.65, s.mul(face_zone, 0.35)))

        base = s.mix(base, rgb("62665E"), s.mul(burnish, 0.68))

        base = s.mix(base, rgb("83847A"),
                     s.mul(burnish, s.ramp(rubgrain, 0.57, 0.72), 0.43))

        base = s.mix(base, rgb("0B1010"), s.mul(joint, 0.90))

        base = s.mix(base, rgb("414441"),
                     s.mul(shoulder, s.ramp(torn, 0.48, 0.64), 0.41))

        corner = s.mul(s.ramp(u, 0.57, 0.99),
                       s.inv(s.ramp(s.v, 0.034, 0.32)))

        cut_line = s.abs(s.add(s.sub(torn, 0.501),
                               s.mul(s.sub(medium, 0.5), 0.12)))

        cuts = s.mul(s.inv(s.ramp(cut_line, 0.004, 0.026)),
                     s.ramp(medium, 0.416, 0.65),
                     s.add(0.27, s.mul(corner, 0.72)))

        lower = s.inv(s.smooth(s.add(s.v, s.mul(s.sub(stone, 0.5), 0.14)),
                               0.018, 0.247))

        slime_colour = s.mix(rgb("222C22"), rgb("5D5132"), stone)

        base = s.mix(base, slime_colour, s.mul(lower, 0.76))
        base = s.mix(base, rgb("090D0C"), cuts)

        bolt_z = s.add(0.265, s.mul(s.sin(s.mul(s.w, 2.63)), 0.029))
        dx = s.mul(s.sub(s.u, 0.741), 0.202)
        dz = s.mul(s.sub(s.v, bolt_z), 1.47)

        d = s.length(dx, dz)
        washer = s.inv(s.smooth(d, 0.032, 0.044))
        bolt = s.inv(s.smooth(d, 0.018, 0.027))
        boss = s.inv(s.smooth(d, 0.001, 0.025))

        stain = s.mul(s.inv(s.smooth(s.abs(dx), 0.007, 0.024)),
                      s.inv(s.smooth(dz, -0.034, 0.0)),
                      s.smooth(dz, -0.242, -0.052))

        base = s.mix(base, rgb("70412A"), s.mul(stain, 0.53))
        base = s.mix(base, rgb("342E25"), washer)
        base = s.mix(base, s.mix(rgb("50473A"), rgb("888577"), fine), bolt)

        metal = s.mul(bolt, 0.63)

        height = s.add(s.mul(height, 0.25),
                       s.mul(face_zone, 0.23),
                       s.mul(joint, -0.64),
                       s.mul(cuts, -0.70),
                       s.mul(corner, torn, -0.48),
                       s.mul(washer, -0.14),
                       s.mul(boss, 0.92),
                       s.mul(rubgrain, working, 0.10))

        rough = s.clamp(s.add(0.53, s.mul(medium, 0.16),
                              s.mul(lower, -0.18),
                              s.mul(burnish, -0.12),
                              s.mul(bolt, -0.16)))

        distance = 0.021
        strength = 0.76

    if kind == "life":
        base = s.mix(rgb("B84622"), rgb("E4602D"), medium)
        base = s.mix(base, rgb("DDA287"), s.mul(scrape, 0.37))
        base = s.mix(base, rgb("6D4130"),
                     s.mul(s.ramp(broad, 0.58, 0.72), 0.37))

    salt = s.mul(s.ramp(s.add(s.mul(fine, 0.63),
                               s.mul(medium, 0.37)), 0.618, 0.739),
                 0.052 if kind == "bow" else 0.18)

    base = s.mix(base, rgb("959786"), salt)
    s.finish(base, rough, metal, height, distance, strength)


# ---------------------------------------------------------------------
# Basket-woven upper bow hawser
# ---------------------------------------------------------------------

def woven_beard():
    s = Surface("Beard", "786A54")

    broad = s.noise(1.08, 5, 0.72)
    dirt = s.noise(7.6, 4, 0.73)
    fiber = s.noise(116.0, 3, 0.74)
    fuzz = s.noise(218.0, 2, 0.66)

    around = s.math("ARCTAN2", s.w, s.v)

    longitudinal = s.add(s.mul(s.u, TAU / 0.127),
                         s.mul(s.sub(dirt, 0.5), 0.85))

    circumferential = s.mul(around, 7.0)

    a = s.add(longitudinal, circumferential)
    b = s.sub(longitudinal, circumferential)

    wa = s.mul(s.add(1.0, s.cos(a)), 0.5)
    wb = s.mul(s.add(1.0, s.cos(b)), 0.5)

    strand_a = s.power(wa, 0.41)
    strand_b = s.power(wb, 0.41)

    over_under = s.mul(s.sin(s.mul(a, 0.5)), s.sin(s.mul(b, 0.5)))
    crossing = s.ramp(over_under, -0.19, 0.19)

    raised_a = s.mul(strand_a, s.add(0.60, s.mul(crossing, 0.40)))
    raised_b = s.mul(strand_b, s.sub(1.0, s.mul(crossing, 0.40)))

    woven = s.maximum(raised_a, raised_b)

    twist_a = s.sin(s.add(s.mul(a, 3.0), s.mul(b, 0.5),
                          s.mul(fiber, 2.4)))

    twist_b = s.sin(s.add(s.mul(b, 3.0), s.mul(a, -0.5),
                          s.mul(fiber, 2.4)))

    twist = s.add(s.mul(twist_a, crossing),
                  s.mul(twist_b, s.inv(crossing)))

    height = s.add(s.mul(woven, 0.73), s.mul(twist, 0.075),
                   s.mul(fiber, 0.16), s.mul(fuzz, 0.041))

    shade = s.clamp(s.add(s.mul(woven, 0.63), s.mul(broad, 0.29),
                          s.mul(fiber, 0.16), s.mul(twist, 0.041)))

    base = s.palette(shade, [
        (0.06, "29251C"), (0.30, "494133"),
        (0.54, "73664E"), (0.74, "9A8B6C"),
        (0.96, "B6A584")])

    front = s.ramp(s.v, -0.20, 0.78)
    center = s.inv(s.ramp(s.abs(s.x), 0.189, 1.266))
    contact = s.mul(front, center)

    greasy = s.mul(contact, s.add(0.45, s.mul(dirt, 0.48)))
    base = s.mix(base, rgb("403B30"), greasy)

    thread = s.mul(contact, s.ramp(fiber, 0.570, 0.691),
                   s.ramp(dirt, 0.451, 0.657))

    base = s.mix(base, rgb("A8997D"), s.mul(thread, 0.58))

    grime = s.mul(s.ramp(dirt, 0.526, 0.719), 0.47)
    base = s.mix(base, rgb("2C2920"), grime)

    height = s.mul(height, s.sub(1.0, s.mul(contact, 0.43)))
    rough = s.add(0.59, s.mul(fiber, 0.23), s.mul(contact, -0.16))

    s.finish(base, rough, 0.0, height, 0.026, 0.78)


# ---------------------------------------------------------------------
# Overlapping twisted yarns and wet matted rope
# ---------------------------------------------------------------------

def hanging_rope_mat():
    s = Surface("RopeMat", "665A46")

    broad = s.noise(1.31, 5, 0.71)
    dirt = s.noise(8.9, 4, 0.74)
    fiber = s.noise(128.0, 3, 0.72)
    fuzz = s.noise(224.0, 2, 0.70)

    u = s.u
    z = s.z
    v = s.clamp(s.v)
    depth = s.w

    warp_a = s.noise(
        1.0, 3, 0.61, distortion=0.29,
        vector=s.combine(s.mul(u, 3.10), s.mul(z, 3.46), 1.37))

    warp_b = s.noise(
        1.0, 3, 0.64, distortion=0.31,
        vector=s.combine(s.mul(u, 6.10), s.mul(z, 5.32), 8.73))

    warp_c = s.noise(
        1.0, 3, 0.64, distortion=0.37,
        vector=s.combine(s.mul(u, 11.2), s.mul(z, 8.94), 4.17))

    ua = s.add(u, s.mul(s.sub(warp_a, 0.5), 0.175),
               s.mul(s.sub(warp_b, 0.5), 0.037),
               s.mul(s.sin(s.add(s.mul(z, 10.1),
                                 s.mul(u, 4.6))), 0.019))

    ub = s.add(u, s.mul(s.sub(warp_a, 0.5), -0.132),
               s.mul(s.sub(warp_c, 0.5), 0.046),
               s.mul(s.sin(s.add(s.mul(z, 11.3),
                                 s.mul(u, 5.9))), -0.024))

    uc = s.add(u, s.mul(s.sub(warp_b, 0.5), 0.089),
               s.mul(s.sub(warp_c, 0.5), -0.029),
               s.mul(s.sub(z, 1.68), 0.225))

    group_a = s.combine(s.mul(ua, 13.3), s.mul(z, 2.71),
                        s.add(1.3, s.mul(warp_b, 0.51)))

    group_b = s.combine(s.add(s.mul(ub, 20.7), 6.9),
                        s.mul(z, 3.88), s.mul(warp_c, 0.72))

    group_c = s.combine(s.add(s.mul(uc, 28.3), 12.3),
                        s.mul(z, 5.26), s.add(5.47, s.mul(warp_a, 0.47)))

    edge_a = s.voronoi(group_a, edge=True)
    edge_b = s.voronoi(group_b, edge=True)
    edge_c = s.voronoi(group_c, edge=True)

    strand_a = s.power(s.smooth(edge_a, 0.005, 0.285), 0.42)
    strand_b = s.power(s.smooth(edge_b, 0.004, 0.249), 0.48)
    strand_c = s.power(s.smooth(edge_c, 0.003, 0.212), 0.54)

    clump_a = s.noise(1.0, 3, 0.64, distortion=0.25, vector=group_a)
    clump_b = s.noise(1.0, 3, 0.65, distortion=0.29, vector=group_b)
    clump_c = s.noise(1.0, 3, 0.66, distortion=0.28, vector=group_c)

    overlap_a = s.smooth(s.add(s.mul(warp_a, 0.52),
                               s.mul(clump_a, 0.48)), 0.362, 0.638)

    overlap_b = s.smooth(s.add(s.mul(warp_b, 0.56),
                               s.mul(clump_b, 0.44)), 0.386, 0.619)

    overlap_c = s.smooth(s.add(s.mul(warp_c, 0.58),
                               s.mul(clump_c, 0.42)), 0.431, 0.624)

    # Three independent lays with different pitch and handedness.

    phase_a = s.add(s.mul(ua, TAU / 0.052), s.mul(z, TAU / 0.090),
                    s.mul(s.sub(warp_c, 0.5), 2.6))

    phase_b = s.add(s.mul(ub, TAU / 0.038), s.mul(z, -TAU / 0.074),
                    s.mul(s.sub(warp_a, 0.5), 3.1))

    phase_c = s.add(s.mul(uc, TAU / 0.028), s.mul(z, TAU / 0.061),
                    s.mul(s.sub(warp_b, 0.5), 2.1))

    ply_a = s.power(s.mul(s.add(1.0, s.cos(phase_a)), 0.5), 0.47)
    ply_b = s.power(s.mul(s.add(1.0, s.cos(phase_b)), 0.5), 0.43)
    ply_c = s.power(s.mul(s.add(1.0, s.cos(phase_c)), 0.5), 0.51)

    a = s.mul(strand_a, s.add(0.58, s.mul(overlap_a, 0.42)),
              s.add(0.61, s.mul(ply_a, 0.39)))

    b = s.mul(strand_b, s.add(0.43, s.mul(overlap_b, 0.57)),
              s.add(0.56, s.mul(ply_b, 0.44)))

    c = s.mul(strand_c, s.add(0.19, s.mul(overlap_c, 0.81)),
              s.add(0.53, s.mul(ply_c, 0.47)))

    top_ab = s.smooth(s.sub(b, a), -0.091, 0.091)
    mass_ab = s.maximum(a, b)
    top_c = s.smooth(s.sub(c, mass_ab), -0.073, 0.083)

    relief = s.add(s.mul(s.maximum(mass_ab, c), 0.79),
                   s.mul(s.add(a, b, c), 0.075))

    rope_a = s.palette(clump_a, [
        (0.18, "332F25"), (0.37, "5A4935"), (0.49, "786345"),
        (0.61, "97815F"), (0.80, "AE9D80")])

    rope_b = s.palette(clump_b, [
        (0.16, "252A25"), (0.36, "444840"), (0.50, "68695D"),
        (0.63, "88887A"), (0.82, "AFA891")])

    rope_c = s.palette(clump_c, [
        (0.17, "25221A"), (0.36, "433929"), (0.51, "756449"),
        (0.64, "8B8069"), (0.87, "B5AC94")])

    base = s.mix(rope_a, rope_b, top_ab)
    base = s.mix(base, rope_c, top_c)

    fibre_a = s.noise(
        1.0, 2, 0.62, distortion=0.21,
        vector=s.combine(s.add(s.mul(ua, 94.0), s.mul(z, 26.0)),
                         s.mul(z, 13.4), s.mul(ub, 8.0)))

    fibre_b = s.noise(
        1.0, 2, 0.64, distortion=0.24,
        vector=s.combine(s.add(s.mul(ub, 127.0), s.mul(z, -37.0)),
                         s.mul(z, 17.8), s.mul(uc, 11.0)))

    hairs = s.add(s.mul(fibre_a, s.inv(top_ab)), s.mul(fibre_b, top_ab))
    crossing = s.add(s.mul(ply_a, s.inv(top_ab)), s.mul(ply_b, top_ab))
    crossing = s.add(s.mul(crossing, s.inv(top_c)), s.mul(ply_c, top_c))

    groove = s.inv(s.smooth(relief, 0.153, 0.413))
    shadow = s.mul(groove, s.add(0.48, s.mul(dirt, 0.42)))

    base = s.mix(base, rgb("211F19"), shadow)

    base = s.mix(base, rgb("B2A38A"),
                 s.mul(s.smooth(relief, 0.49, 0.84),
                       s.smooth(crossing, 0.41, 0.89), 0.36))

    centre = s.inv(s.smooth(s.abs(s.x), 0.28, 1.36))

    tar_field = s.noise(
        1.0, 4, 0.68, distortion=0.39,
        vector=s.combine(s.mul(ub, 8.4), s.mul(z, 3.03), 7.31))

    oil = s.mul(s.smooth(s.add(s.mul(tar_field, 0.72),
                                s.mul(dirt, 0.28)), 0.512, 0.683),
                s.add(0.63, s.mul(centre, 0.33)))

    wet_boundary = s.add(0.12, s.mul(clump_a, 0.32),
                         s.mul(warp_b, 0.24),
                         s.mul(s.sub(dirt, 0.5), 0.18))

    wet = s.inv(s.smooth(v, s.sub(wet_boundary, 0.19),
                         s.add(wet_boundary, 0.16)))

    wet = s.maximum(wet, s.mul(oil, 0.69))

    base = s.mix(base, rgb("232822"), s.mul(wet, 0.64))
    base = s.mix(base, rgb("171C19"), s.mul(oil, 0.78))

    growth = s.noise(1.0, 4, 0.71, (8.3, 8.3, 12.7), 0.47)

    green = s.mul(s.smooth(s.add(s.mul(growth, 0.62),
                                  s.mul(warp_a, 0.38)), 0.493, 0.655),
                  s.add(0.13, s.mul(wet, 0.87)),
                  s.add(0.48, s.mul(clump_b, 0.52)))

    green_colour = s.mix(rgb("283126"), rgb("59613C"), growth)
    base = s.mix(base, green_colour, s.mul(green, 0.73))

    bleach = s.mul(s.smooth(v, 0.32, 0.94),
                   s.add(0.31, s.mul(broad, 0.69)),
                   s.inv(s.mul(oil, 0.77)))

    base = s.mix(base, rgb("B5A58A"), s.mul(bleach, 0.42))

    loose_fibres = s.mul(s.ramp(hairs, 0.563, 0.705),
                         s.ramp(fiber, 0.421, 0.658),
                         s.add(0.27, s.mul(s.inv(wet), 0.73)))

    base = s.mix(base, rgb("C0B399"), s.mul(loose_fibres, 0.58))

    base = s.mix(base, rgb("30291F"),
                 s.mul(s.ramp(dirt, 0.539, 0.713), 0.33))

    height = s.add(s.mul(relief, 0.84),
                   s.mul(crossing, 0.19),
                   s.mul(hairs, 0.17),
                   s.mul(fiber, 0.058),
                   s.mul(fuzz, 0.023),
                   s.mul(groove, -0.23),
                   s.mul(depth, 0.12),
                   s.mul(green, 0.06))

    rough = s.clamp(s.add(0.658, s.mul(fiber, 0.18),
                          s.mul(wet, -0.235), s.mul(oil, -0.14),
                          s.mul(green, -0.042)))

    s.finish(base, rough, 0.0, height, 0.023, 0.86)


def loose_rope():
    s = Surface("LooseRope", "514735")

    broad = s.noise(2.2, 4, 0.71)
    dirt = s.noise(11.7, 4, 0.71)
    fiber = s.noise(113.0, 3, 0.72)

    around = s.math("ARCTAN2", s.w, s.v)

    phase = s.add(s.mul(s.u, 114.0), s.mul(around, 3.0),
                  s.mul(s.sub(dirt, 0.5), 1.49))

    twist = s.power(s.mul(s.add(1.0, s.cos(phase)), 0.5), 0.47)

    tone = s.add(s.mul(broad, 0.46), s.mul(dirt, 0.30),
                 s.mul(twist, 0.24))

    base = s.palette(tone, [
        (0.10, "1A1D18"), (0.34, "302F24"),
        (0.54, "514A39"), (0.72, "716B58"), (0.91, "94866A")])

    wet = s.ramp(s.u, 0.032, 0.21)
    base = s.mix(base, rgb("1B211C"), s.mul(wet, 0.51))

    growth = s.mul(s.ramp(dirt, 0.493, 0.655), wet)
    base = s.mix(base, rgb("414B31"), s.mul(growth, 0.55))

    height = s.add(s.mul(twist, 0.71), s.mul(fiber, 0.26))
    rough = s.add(0.54, s.mul(fiber, 0.17), s.mul(wet, -0.16))

    s.finish(base, rough, 0.0, height, 0.014, 0.74)


# ---------------------------------------------------------------------
# Winch winding, lashings and coiled lines
# ---------------------------------------------------------------------

def rope(name, kind):
    s = Surface(name, "876643")

    broad = s.noise(1.33, 5, 0.71)
    dirt = s.noise(7.4, 4, 0.70)
    fiber = s.noise(119.0, 3, 0.72)

    dark, light = rgb("443420"), rgb("AA875A")
    wet = 0.0

    if kind == "hawser":
        around = s.math("ARCTAN2", s.sub(s.z, 1.990), s.sub(s.y, 3.110))

        irregularity = s.add(
            s.mul(s.sin(s.add(s.mul(s.x, 15.7), 0.56)), 0.59),
            s.mul(s.sin(s.add(s.mul(s.x, 31.6), s.mul(around, 2))), 0.23),
            s.mul(s.sub(dirt, 0.5), 0.53))

        phase = s.add(s.mul(s.x, TAU / 0.053), around, irregularity)
        fine_phase = s.add(s.mul(phase, 3.0), s.mul(around, 11.0))

        dark, light = rgb("382416"), rgb("AC804D")

        wet = s.mul(s.ramp(s.add(s.mul(broad, 0.52),
                                  s.mul(dirt, 0.48)), 0.475, 0.627),
                    s.add(0.52, s.mul(s.inv(s.ramp(s.z, 1.79, 2.34)), 0.48)))

    elif kind == "coils":
        dx = s.add(s.x, 0.942)
        dy = s.sub(s.y, 3.884)
        r = s.length(dx, dy)
        a = s.math("ARCTAN2", dy, dx)

        phase = s.add(s.mul(r, TAU / 0.047), a,
                      s.mul(s.sub(dirt, 0.5), 0.81))

        fine_phase = s.add(s.mul(phase, 4.0), s.mul(a, 9.0))
        wet = s.mul(s.inv(s.ramp(s.z, 1.45, 1.56)), 0.63)

    elif kind == "mooring":
        a = s.math("ARCTAN2", s.v, s.u)
        phase = s.add(s.mul(a, 24), s.mul(s.w, 7.0))
        fine_phase = s.add(s.mul(phase, 3.0), s.mul(s.w, 9.0))

    else:
        around = s.math("ARCTAN2", s.w, s.v)

        phase = s.add(s.mul(s.u, 144.0), s.mul(around, 3.0),
                      s.mul(s.sub(dirt, 0.5), 0.64))

        fine_phase = s.add(s.mul(s.u, 496.0), s.mul(around, 9.0))
        wet = s.mul(s.ramp(dirt, 0.493, 0.689), 0.49)

    strand = s.power(s.mul(s.add(s.cos(phase), 1), 0.5), 0.47)

    twist = s.mul(s.add(s.sin(s.add(fine_phase, s.mul(fiber, 2.4))), 1),
                  0.5)

    height = s.add(s.mul(strand, 0.74), s.mul(twist, 0.19),
                   s.mul(fiber, 0.07))

    base = s.mix(dark, light, s.add(s.mul(height, 0.63),
                                    s.mul(broad, 0.37)))

    base = s.mix(base, rgb("29261D"),
                 s.mul(s.ramp(dirt, 0.499, 0.736), 0.55))

    base = s.mix(base, rgb("302316"), s.mul(wet, 0.64))

    if kind == "hawser":
        groove = s.inv(s.ramp(strand, 0.073, 0.25))
        base = s.mix(base, rgb("211A12"), s.mul(groove, 0.66))
        height = s.add(height, s.mul(groove, -0.29))

    rough = s.clamp(s.add(0.59, s.mul(fiber, 0.27), s.mul(wet, -0.24)))

    s.finish(base, rough, 0.0, height, 0.026, 0.78)


# ---------------------------------------------------------------------
# Opaque glazing, rubber frames and interior impressions
# ---------------------------------------------------------------------

def wheelhouse_surface():
    s = Surface("Wheelhouse", "E8E4D2")

    broad = s.noise(0.87, 5, 0.68)
    patch = s.noise(4.31, 4, 0.71)
    fine = s.noise(73.0, 3, 0.69)
    rain = s.noise(1.0, 4, 0.71, (28, 28, 1.5), 0.29)
    micro = s.noise(156, 2, 0.65)

    radius = 0.099

    qx = s.sub(s.abs(s.u), s.sub(s.w, 0.048 + radius))
    qy = s.sub(s.abs(s.v), 0.550 - radius)

    outside = s.length(s.maximum(qx, 0.0), s.maximum(qy, 0.0))
    inside = s.minimum(s.maximum(qx, qy), 0.0)
    sd = s.sub(s.add(outside, inside), radius)

    frame = s.inv(s.ramp(sd, -0.002, 0.006))
    pane = s.inv(s.ramp(sd, -0.057, -0.047))
    bead = s.band(sd, -0.029, 0.008, 0.019)
    outer_lip = s.band(sd, -0.006, 0.003, 0.010)

    painted = s.mix(rgb("B8B5A0"), rgb("E5DFC8"),
                    s.ramp(broad, 0.19, 0.72))

    yellow = s.mul(s.ramp(patch, 0.479, 0.695), 0.32)
    painted = s.mix(painted, rgb("BDAD81"), yellow)

    rear = s.ramp(s.y, -0.297, 0.443)

    soot = s.mul(rear, s.ramp(s.z, 3.49, 5.124),
                 s.add(0.28, s.mul(patch, 0.65)))

    painted = s.mix(painted, rgb("343C39"), soot)

    sill_distance = s.abs(s.sub(s.abs(s.u), s.sub(s.w, 0.101)))

    run_position = s.add(sill_distance, s.mul(s.sub(rain, 0.5), 0.031))
    corner_run = s.inv(s.ramp(s.abs(run_position), 0.006, 0.033))

    bottom = s.inv(s.ramp(s.v, -0.565, -0.476))
    drip_fade = s.ramp(s.v, -1.002, -0.569)

    drips = s.mul(s.add(s.mul(s.ramp(rain, 0.531, 0.679), 0.33),
                        s.mul(corner_run, 0.52)), bottom, drip_fade)

    painted = s.mix(painted, rgb("795237"), drips)

    shoe = s.mul(s.inv(s.ramp(s.z, 3.46, 3.63)),
                 s.ramp(patch, 0.33, 0.63))

    painted = s.mix(painted, rgb("736A53"), s.mul(shoe, 0.46))

    rubber_col = s.mix(rgb("172021"), rgb("414A49"), patch)
    rubber_col = s.mix(rubber_col, rgb("70766A"), s.mul(outer_lip, 0.46))
    rubber_col = s.mix(rubber_col, rgb("0E1517"), s.mul(bead, 0.57))

    base = s.mix(painted, rubber_col, frame)

    sky = s.ramp(s.v, -0.46, 0.44)

    glass_col = s.mix(rgb("0C1820"), rgb("2F4653"),
                      s.add(s.mul(sky, 0.69), s.mul(broad, 0.24)))

    window_width = s.maximum(s.sub(s.w, 0.102), 0.095)
    ux = s.div(s.u, window_width)

    forward = s.inv(s.ramp(s.y, -2.650, -2.113))
    side = s.ramp(s.abs(s.x), 1.22, 1.53)

    location = s.add(s.mul(s.x, 0.94), s.mul(s.y, 0.628))

    far_line = s.add(0.104, s.mul(s.sin(s.mul(location, 1.23)), 0.041))

    opposite = s.inv(s.ramp(s.abs(s.sub(s.v, far_line)), 0.104, 0.177))
    opposite = s.mul(opposite, s.inv(s.ramp(s.abs(ux), 0.69, 0.95)))

    pillar = s.inv(s.ramp(s.abs(s.sin(s.add(s.mul(location, 4.1), 0.72))),
                           0.05, 0.18))

    opposite = s.mul(opposite, s.inv(pillar),
                     s.add(0.16, s.mul(broad, 0.25)))

    glass_col = s.mix(glass_col, rgb("4A6067"), opposite)

    dashline = s.add(-0.238, s.mul(s.x, 0.021),
                     s.mul(s.sub(broad, 0.5), 0.078))

    console = s.mul(s.inv(s.ramp(s.sub(s.v, dashline), -0.011, 0.014)),
                    s.inv(s.ramp(s.y, -1.39, -0.28)))

    chair_front = s.mul(s.inv(s.ramp(s.abs(s.sub(s.x, 0.348)),
                                      0.147, 0.212)), forward)

    chair_side = s.mul(s.inv(s.ramp(s.abs(s.add(s.y, 1.10)),
                                     0.168, 0.228)), side)

    chair = s.mul(s.maximum(chair_front, chair_side),
                  s.inv(s.ramp(s.abs(s.add(s.v, 0.069)), 0.203, 0.283)))

    wx = s.add(s.x, 0.152)
    wz = s.add(s.v, 0.101)
    wheel_radius = s.length(wx, wz)

    wheel = s.band(wheel_radius, 0.154, 0.007, 0.017)
    hub = s.inv(s.ramp(wheel_radius, 0.021, 0.039))

    spokes = s.mul(s.inv(s.ramp(wheel_radius, 0.131, 0.154)),
                   s.ramp(s.cos(s.mul(s.math("ARCTAN2", wz, wx), 3.0)),
                          0.970, 0.996))

    wheel = s.mul(s.maximum(wheel, hub, spokes), forward)

    glass_col = s.mix(glass_col, rgb("091418"), s.mul(chair, 0.64))
    glass_col = s.mix(glass_col, rgb("091316"), s.mul(console, 0.84))
    glass_col = s.mix(glass_col, rgb("060E11"), s.mul(wheel, 0.88))

    visor = s.ramp(s.v, 0.302, 0.321)
    glass_col = s.mix(glass_col, rgb("0E1D26"), s.mul(visor, 0.81))

    arc_x = s.sub(s.abs(s.x), 0.174)
    arc_z = s.sub(s.z, 4.916)
    arc_r = s.length(arc_x, arc_z)

    sweep_angle = s.math("ARCTAN2", arc_x, s.mul(arc_z, -1.0))

    cleaned = s.mul(s.inv(s.ramp(arc_r, 0.751, 0.779)),
                    s.ramp(arc_r, 0.186, 0.208),
                    s.inv(s.ramp(s.abs(sweep_angle), 0.659, 0.711)),
                    s.inv(s.ramp(s.y, -2.849, -2.712)))

    arc_edge = s.mul(s.band(arc_r, 0.762, 0.004, 0.016),
                     s.inv(s.ramp(s.abs(sweep_angle), 0.66, 0.73)),
                     forward)

    salt = s.mul(s.ramp(sd, -0.169, -0.055),
                 s.ramp(s.add(s.mul(patch, 0.47),
                              s.mul(fine, 0.53)), 0.452, 0.642))

    corners = s.mul(s.ramp(s.abs(ux), 0.61, 0.936),
                    s.ramp(s.abs(s.v), 0.257, 0.46))

    film = s.mul(s.add(s.mul(s.ramp(rain, 0.519, 0.731), 0.15),
                       s.mul(salt, 0.24), s.mul(corners, 0.17)),
                 s.sub(1.0, s.mul(cleaned, 0.86)))

    glass_col = s.mix(glass_col, rgb("9CA89D"), s.clamp(film))
    glass_col = s.mix(glass_col, rgb("7A8780"), s.mul(arc_edge, 0.19))

    base = s.mix(base, glass_col, pane)

    gloss = s.add(0.171, s.mul(fine, 0.052), s.mul(film, 0.48))

    rough = s.add(s.mul(s.inv(pane), s.add(0.427, s.mul(patch, 0.14))),
                  s.mul(pane, gloss))

    height = s.add(s.mul(frame, 0.57), s.mul(bead, 0.41),
                   s.mul(outer_lip, 0.18), s.mul(pane, -0.609),
                   s.mul(s.inv(pane), micro, 0.067),
                   s.mul(salt, pane, 0.091))

    s.finish(base, rough, 0.137, height, 0.022, 0.81)


def glass(name, lamp=False):
    s = Surface(name, "314853")

    broad = s.noise(1.47, 4, 0.67)
    fine = s.noise(68.0, 3, 0.72)
    rain = s.noise(1.0, 4, 0.70, (36, 36, 1.4))

    if lamp:
        base = s.mix(rgb("586C6B"), rgb("C4C6A8"),
                     s.add(s.mul(broad, 0.61), s.mul(fine, 0.39)))

        s.finish(base, s.add(0.29, s.mul(fine, 0.12)), 0.14,
                 fine, 0.002, 0.19)
        return

    radius = s.length(s.u, s.v)
    angle = s.math("ARCTAN2", s.v, s.u)

    rim = s.ramp(radius, 0.783, 0.825)
    seal = s.band(radius, 0.790, 0.013, 0.042)

    bolts = s.mul(s.band(radius, 0.903, 0.028, 0.065),
                  s.ramp(s.cos(s.mul(angle, 8.0)), 0.847, 0.963))

    base = s.mix(rgb("0C1B23"), rgb("344D59"),
                 s.add(s.mul(broad, 0.42), s.mul(s.add(s.v, 1), 0.24)))

    salt = s.mul(s.ramp(radius, 0.48, 0.78),
                 s.ramp(fine, 0.46, 0.68), 0.22)

    base = s.mix(base, rgb("93A097"), salt)

    steel = s.mix(rgb("414B49"), rgb("929382"), broad)

    steel = s.mix(steel, rgb("783D25"),
                  s.mul(s.ramp(rain, 0.43, 0.66), 0.60))

    base = s.mix(base, steel, rim)
    base = s.mix(base, rgb("101819"), seal)
    base = s.mix(base, rgb("B0AD93"), bolts)

    height = s.add(s.mul(rim, 0.57), s.mul(bolts, 0.39),
                   s.mul(seal, -0.17), s.mul(fine, 0.031))

    s.finish(base, s.add(0.202, s.mul(rim, 0.31), s.mul(salt, 0.3)),
             s.add(0.14, s.mul(rim, 0.45)), height, 0.013, 0.74)


# ---------------------------------------------------------------------
# Material assignment
# ---------------------------------------------------------------------

paint_specs = {
    "Hull": ("122637", "hull", 0.45, 0.19),
    "Bulwark": ("E65216", "bulwark", 0.50, 0.15),
    "Scupper": ("68412B", "scupper", 0.57, 0.38),
    "House": ("E65216", "house", 0.49, 0.14),
    "Door": ("E65216", "door", 0.49, 0.16),
    "Gasket": ("504539", "gasket", 0.54, 0.39),
    "Casing": ("C54A20", "casing", 0.52, 0.18),
    "Navy": ("122637", "navy", 0.47, 0.20),
    "Roof": ("122637", "roof", 0.49, 0.15),
    "RoofEdge": ("E65216", "fascia", 0.49, 0.14),
    "White": ("E8E4D2", "white", 0.46, 0.14),
    "WhiteEdge": ("DFDDCB", "whiteedge", 0.48, 0.21),
    "Vent": ("E3DFCB", "vent", 0.48, 0.19),
    "VentGap": ("19201F", "ventgap", 0.60, 0.28),
    "Deck": ("4B5551", "deck", 0.66, 0.17),
    "Steel": ("8C948D", "steel", 0.36, 0.79),
    "Iron": ("343D3F", "iron", 0.44, 0.66),
    "Chain": ("766653", "chain", 0.49, 0.69),
    "PortFrame": ("787D72", "portframe", 0.42, 0.69),
    "Stack": ("122637", "stack", 0.47, 0.18),
    "Exhaust": ("30312D", "exhaust", 0.48, 0.67),
    "Soot": ("191E1D", "soot", 0.64, 0.42),
    "Winch": ("243B43", "winch", 0.46, 0.43),
    "Brake": ("614B36", "brake", 0.46, 0.53),
    "Gear": ("35464B", "gear", 0.47, 0.53)
}

used = set(face_mats)

for name, specs in paint_specs.items():
    if name in used:
        paint(name, *specs)

for name, kind in [
    ("Belt", "belt"), ("Tyre", "tyre"),
    ("BowRubber", "bow"), ("LifeRing", "life")
]:
    if name in used:
        rubber(name, kind)

for name, kind in [
    ("Hawser", "hawser"), ("Lashing", "lashing"),
    ("Coils", "coils"), ("Mooring", "mooring")
]:
    if name in used:
        rope(name, kind)

woven_beard()
hanging_rope_mat()

if "LooseRope" in used:
    loose_rope()

wheelhouse_surface()
glass("PortGlass")
glass("Lamp", True)

missing = used.difference(materials)

if missing:
    raise RuntimeError("Missing material definitions " + str(missing))


# ---------------------------------------------------------------------
# Single mesh, face density and analytical split normals
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("HarborTug")
mesh.from_pydata([tuple(p) for p in verts], [], faces)
mesh.update(calc_edges=True)

slot = {}

for name in material_order:
    if name in used:
        slot[name] = len(mesh.materials)
        mesh.materials.append(materials[name])

for i, poly in enumerate(mesh.polygons):
    poly.material_index = slot[face_mats[i]]
    poly.use_smooth = face_smooth[i]

attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
attr.data.foreach_set("value", face_detail)

attr = mesh.attributes.new(name="exposure", type='FLOAT', domain='POINT')
attr.data.foreach_set("value", point_wear)

corner_values = []
recess_values = []
loop_normals = []

for i, poly in enumerate(mesh.polygons):
    override = face_local[i]
    recess = face_recess[i]

    for j, li in enumerate(poly.loop_indices):
        vi = mesh.loops[li].vertex_index
        local = override[j] if override is not None else point_local[vi]

        corner_values.extend(local)
        recess_values.extend(recess[j] if recess is not None else (0, 0, 0))

        normal = point_normal[vi] if face_smooth[i] else (0.0, 0.0, 0.0)

        if normal != (0.0, 0.0, 0.0):
            if V(normal).dot(poly.normal) < 0.045:
                normal = (0.0, 0.0, 0.0)

        loop_normals.append(normal)

attr = mesh.attributes.new(name="local_shape",
                           type='FLOAT_VECTOR', domain='CORNER')
attr.data.foreach_set("vector", corner_values)

attr = mesh.attributes.new(name="recess",
                           type='FLOAT_VECTOR', domain='CORNER')
attr.data.foreach_set("vector", recess_values)

mesh.update()

adjacent = [[] for _ in mesh.edges]
directions = [[] for _ in mesh.edges]

for poly in mesh.polygons:
    loop_ids = list(poly.loop_indices)
    for j, li in enumerate(loop_ids):
        loop = mesh.loops[li]
        next_loop = mesh.loops[loop_ids[(j + 1) % len(loop_ids)]]
        adjacent[loop.edge_index].append(poly.index)
        directions[loop.edge_index].append(
            (loop.vertex_index, next_loop.vertex_index))

sharp = mesh.attributes.get("sharp_edge")

if sharp is None:
    sharp = mesh.attributes.new(name="sharp_edge",
                                type='BOOLEAN', domain='EDGE')

sharp_values = []

for i, items in enumerate(adjacent):
    if len(items) != 2:
        raise RuntimeError("Open edge in HarborTug at " + str(i))

    if directions[i][0] != tuple(reversed(directions[i][1])):
        raise RuntimeError("Inconsistent winding at " + str(i))

    a = mesh.polygons[items[0]]
    b = mesh.polygons[items[1]]
    ma = face_mats[items[0]]
    mb = face_mats[items[1]]

    hard = not (a.use_smooth and b.use_smooth)

    if not hard:
        angle = 54.0

        if ma == mb and ma in {
            "Tyre", "LifeRing", "Mooring", "Coils",
            "Chain", "Beard", "Lashing", "RopeMat", "LooseRope"
        }:
            angle = 155.0
        elif ma == mb and ma == "BowRubber":
            angle = 101.0
        elif ma == mb and ma in {
            "White", "WhiteEdge", "Steel", "Iron", "Navy", "Vent"
        }:
            angle = 81.0
        elif ma == mb and ma in {"House", "Wheelhouse"}:
            angle = 56.0
        elif ma == mb and ma == "Hull":
            angle = 67.0
        elif ma == mb and ma == "Bulwark":
            angle = 68.0
        elif ma == mb and ma == "RoofEdge":
            angle = 73.0

        if {ma, mb} in ({"Hull", "Belt"}, {"Belt", "Bulwark"}):
            hard = True
        elif {ma, mb} == {"Bulwark", "WhiteEdge"}:
            hard = a.normal.dot(b.normal) < cos(math.radians(71.0))
        elif {ma, mb} == {"Vent", "VentGap"}:
            hard = True
        elif a.normal.dot(b.normal) < cos(math.radians(angle)):
            hard = True

    sharp_values.append(hard)

sharp.data.foreach_set("value", sharp_values)
mesh.update()

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

actual_triangles = len(mesh.loop_triangles)

if actual_triangles > LIMIT:
    raise RuntimeError("Final HarborTug triangle count exceeds 8000: "
                       + str(actual_triangles))

if actual_triangles != triangle_count:
    raise RuntimeError("Unexpected mesh tessellation: "
                       + str(actual_triangles) + " versus "
                       + str(triangle_count))

if any(len([n for n in mat.node_tree.nodes
            if n.type == 'BSDF_PRINCIPLED']) != 1
       for mat in mesh.materials):
    raise RuntimeError("Each material must have one Principled BSDF")

obj = bpy.data.objects.new("HarborTug", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0, 0, 0)
obj.rotation_euler = (0, 0, 0)
obj.scale = (1, 1, 1)

obj["triangle_count"] = actual_triangles
obj["texture_resolution"] = 2048
obj["texture_sets"] = 1
obj["waterline_z"] = 0.0
obj["bow_direction"] = "-Y"
obj["mast_plate_z"] = 7.48
obj["beacon_mount"] = (0.0, -0.710, 7.480)
obj["stationary"] = True
obj["rope_fringe_count"] = len(selected_fringe)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-8.7, -6.4, 1.5), (-3.1, 6.4, 7), 1), ((-2.7, -11.4, 1.5), (2.7, -5.8, 7), 1), ((-7.7, -5.4, -3.75), (-3.2, 5.4, -0.4), 0.35), ((3.1, -6.4, 1.5), (8.7, 6.4, 7), 1), ((-2.7, 5.8, 1.5), (2.7, 11.4, 7), 1), ((3.2, -5.4, -3.75), (7.7, 5.4, -0.4), 0.35), ((-2.7, -5.4, -5.75), (2.7, 5.4, -2.75), 0.35), ((-5.7, -8.4, 14), (5.7, 8.4, 18), 0.5)]
