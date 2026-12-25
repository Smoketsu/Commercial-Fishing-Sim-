import bpy
import bmesh
import math
import random
from mathutils import Vector

# DockBoatA
# Metres, Z up, bow +X, moulded centreline Y = 0.210.
# Design waterline Z = 0. One stationary mesh.
# Surface allocation is intended for a single 4096 x 4096 texture set.

SEED = 194731
random.seed(SEED)
PI = math.pi
TAU = math.tau
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
LIMIT = 15000
TEXTURE_SIZE = 4096


# ------------------------------------------------------------------------
# Closed-shell fabrication
# ------------------------------------------------------------------------

def reset():
    global V, F, M, D, S, HARD, TRI
    V, F, M, D, S = [], [], [], [], []
    HARD = set()
    TRI = 0


def vert(p):
    V.append(tuple(p))
    return len(V)-1


def face(indices, material, detail=1.0, smooth=False):
    global TRI
    ids = tuple(indices)
    if len(ids) < 3 or len(set(ids)) != len(ids):
        raise RuntimeError("Invalid fabrication polygon")
    F.append(ids)
    M.append(material)
    D.append(float(detail))
    S.append(bool(smooth))
    TRI += len(ids)-2


def sharp(a, b):
    HARD.add(tuple(sorted((a, b))))


def sharp_loop(ring):
    for a, b in zip(ring, ring[1:]+ring[:1]):
        sharp(a, b)


def loft(rows, mat, detail=1, smooth=True, bands=None,
         first=None, last=None, cuts=(), rails=()):
    rings = [[vert(p) for p in row] for row in rows]
    n = len(rings[0])
    if any(len(r) != n for r in rings):
        raise RuntimeError("Inconsistent loft sections")
    face(reversed(rings[0]), first or mat, detail)
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        material = bands[i] if bands is not None else mat
        for j in range(n):
            k = (j+1) % n
            face((a[j], a[k], b[k], b[j]), material, detail, smooth)
        for j in rails:
            sharp(a[j], b[j])
    face(rings[-1], last or mat, detail)
    sharp_loop(rings[0])
    sharp_loop(rings[-1])
    for index in cuts:
        sharp_loop(rings[index])
    return rings


def basis(axis, hint=None):
    w = Vector(axis).normalized()
    if hint is None:
        hint = Z if abs(w.z) < 0.91 else Y
    hint = Vector(hint)
    u = hint-w*w.dot(hint)
    if u.length < 0.000001:
        hint = X if abs(w.x) < 0.91 else Y
        u = hint-w*w.dot(hint)
    u.normalize()
    return u, w.cross(u).normalized(), w


def rounded_rect(w, h, r=0, steps=1):
    a, b = w/2, h/2
    r = min(r, a*0.96, b*0.96)
    if r < 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    points = []
    for cx, cy, start in (
        (a-r, -b+r, -PI/2),
        (a-r, b-r, 0),
        (-a+r, b-r, PI/2),
        (-a+r, -b+r, PI)
    ):
        for i in range(steps+1):
            t = start+PI*i/(2*steps)
            points.append((cx+r*math.cos(t), cy+r*math.sin(t)))
    return points


def flatrow(x, y, z, w, h, r=0, steps=1):
    return [(x+a, y+b, z) for a, b in rounded_rect(w, h, r, steps)]


def pad(center, size, mat, detail=1, radius=0, steps=1,
        bevel=0, top=None):
    x, y, z = center
    w, h, t = size
    if Q <= 1 and max(size) < 1.8 and mat not in ("Board", "Deck"):
        radius = 0
    if Q < 0 and max(size) < 2:
        radius, bevel = 0, 0
    bevel = min(bevel, 0.42*t, 0.14*w, 0.14*h)
    rows = [flatrow(x, y, z-t/2, w, h, radius, steps)]
    if bevel > 0.0001:
        rows.append(flatrow(x, y, z+t/2-bevel, w, h, radius, steps))
        r = max(0.001, radius-bevel) if radius else 0
        rows.append(flatrow(x, y, z+t/2, w-2*bevel, h-2*bevel, r, steps))
    else:
        rows.append(flatrow(x, y, z+t/2, w, h, radius, steps))
    loft(rows, mat, detail, steps > 1, last=top,
         cuts=(1,) if bevel else ())


def lathe(origin, axis, profile, mat, detail=1, n=8,
          bands=None, first=None, last=None, cuts=(), hint=None,
          oval=1.0):
    o = Vector(origin)
    u, v, w = basis(axis, hint)
    if Q <= 1 and n != 14:
        n = min(n, 6 if detail >= 0.8 else 5)
    if Q <= -2 and n != 14:
        n = min(n, 5 if detail >= 0.8 else 4)
    directions = [
        u*math.cos(TAU*j/n)+v*oval*math.sin(TAU*j/n)
        for j in range(n)
    ]
    rows = [[o+w*t+d*r for d in directions] for t, r in profile]
    return loft(rows, mat, detail, True, bands, first, last, cuts)


def rod(a, b, radius, mat="Steel", detail=1, n=5, r2=None):
    a, b = Vector(a), Vector(b)
    axis = b-a
    if axis.length < 0.00001:
        raise RuntimeError("Zero length bar")
    if Q <= 2 and n != 14 and radius < 0.049:
        n = min(n, 4)
    if Q <= 0 and n != 14 and (radius < 0.041 or detail < 0.8):
        n = 3
    if Q <= -2 and n != 14 and radius < 0.076:
        n = 3
    lathe(a, axis, [(0, radius), (axis.length, radius if r2 is None else r2)],
          mat, detail, n)


def bar(a, b, width, height, mat, detail=1, up=None):
    a, b = Vector(a), Vector(b)
    u, v, w = basis(b-a, up)
    offsets = [u*h+v*t for t, h in (
        (-width/2, -height/2), (width/2, -height/2),
        (width/2, height/2), (-width/2, height/2)
    )]
    loft([[a+p for p in offsets], [b+p for p in offsets]],
         mat, detail, False)


def pipe(points, radius, mat="Steel", detail=1, n=5, hint=None):
    points = [Vector(p) for p in points]
    rmax = max(radius) if isinstance(radius, (tuple, list)) else radius
    if Q <= 2 and n != 14:
        n = min(n, 4)
    if Q <= 0 and n != 14 and (rmax < 0.035 or detail < 0.8):
        n = 3
    if Q <= -2 and n != 14 and rmax < 0.065:
        n = 3
    segs = [(b-a).normalized() for a, b in zip(points, points[1:])]
    if hint is None:
        hint = min((X, Y, Z), key=lambda h: max(abs(h.dot(s)) for s in segs))
    previous = Vector(hint)
    rows = []
    for i, p in enumerate(points):
        if i == 0:
            tangent = segs[0]
        elif i == len(points)-1:
            tangent = segs[-1]
        else:
            tangent = (segs[i-1]+segs[i]).normalized()
        u, v, w = basis(tangent, previous)
        previous = u
        r = radius[i] if isinstance(radius, (tuple, list)) else radius
        rows.append([p+r*(u*math.cos(TAU*j/n)+v*math.sin(TAU*j/n))
                     for j in range(n)])
    loft(rows, mat, detail, True)


def panel(center, normal, sections, mat, detail=1,
          bands=None, last=None, rake=0, steps=1):
    o = Vector(center)
    n = Vector(normal).normalized()
    u = Z.cross(n).normalized()
    v = Z+n*rake
    rows = [[o+n*d+u*a+v*b for a, b in rounded_rect(w, h, r, steps)]
            for d, w, h, r in sections]
    loft(rows, mat, detail, False, bands, last=last)


def offer(fn, *args, **kwargs):
    global TRI, HARD
    nv, nf, nt = len(V), len(F), TRI
    fn(*args, **kwargs)
    if TRI > LIMIT:
        del V[nv:]
        del F[nf:]
        del M[nf:]
        del D[nf:]
        del S[nf:]
        HARD = {e for e in HARD if e[1] < nv}
        TRI = nt
        return False
    return True


# ------------------------------------------------------------------------
# Lines plan
# X station, half breadth, sheer, deck edge, draft, longitudinal rake
# ------------------------------------------------------------------------

LINES = [
    (-9.550, 1.964, 1.555, 0.697, 0.305,  0.730),
    (-9.468, 2.186, 1.550, 0.694, 0.392,  0.700),
    (-9.245, 2.386, 1.536, 0.685, 0.550,  0.622),
    (-8.870, 2.492, 1.514, 0.672, 0.768,  0.501),
    (-8.220, 2.551, 1.489, 0.654, 0.994,  0.382),
    (-6.920, 2.594, 1.451, 0.636, 1.270,  0.218),
    (-5.620, 2.622, 1.421, 0.624, 1.413,  0.112),
    (-4.320, 2.638, 1.407, 0.616, 1.494,  0.038),
    (-3.020, 2.646, 1.401, 0.612, 1.536,  0.000),
    (-1.720, 2.644, 1.408, 0.614, 1.551,  0.000),
    (-0.420, 2.630, 1.440, 0.632, 1.555,  0.000),
    ( 1.200, 2.582, 1.514, 0.675, 1.548, -0.015),
    ( 2.930, 2.464, 1.651, 0.761, 1.507, -0.050),
    ( 4.490, 2.290, 1.838, 0.886, 1.424, -0.124),
    ( 5.650, 2.043, 2.013, 1.044, 1.323, -0.238),
    ( 6.780, 1.704, 2.184, 1.274, 1.207, -0.416),
    ( 7.720, 1.281, 2.359, 1.526, 1.102, -0.635),
    ( 8.500, 0.843, 2.504, 1.751, 0.975, -0.918),
    ( 9.080, 0.440, 2.612, 1.917, 0.855, -1.252),
    ( 9.390, 0.173, 2.670, 2.000, 0.775, -1.465),
    ( 9.525, 0.043, 2.698, 2.040, 0.724, -1.565)
]

PORTS = (-8.22, -6.92, -5.62, -4.32, -3.02, -1.72, -0.42)
TRANSOM_PORTS = (-1.650, 1.650)


def line(x, k):
    if x <= LINES[0][0]:
        return LINES[0][k]
    if x >= LINES[-1][0]:
        return LINES[-1][k]

    def slope(i):
        if i == 0:
            return (LINES[1][k]-LINES[0][k])/(LINES[1][0]-LINES[0][0])
        if i == len(LINES)-1:
            return (LINES[i][k]-LINES[i-1][k])/(LINES[i][0]-LINES[i-1][0])
        a = (LINES[i][k]-LINES[i-1][k])/(LINES[i][0]-LINES[i-1][0])
        b = (LINES[i+1][k]-LINES[i][k])/(LINES[i+1][0]-LINES[i][0])
        return 0 if a*b <= 0 else 2*a*b/(a+b)

    for i in range(len(LINES)-1):
        a, b = LINES[i], LINES[i+1]
        if a[0] <= x <= b[0]:
            h = b[0]-a[0]
            t = (x-a[0])/h
            return ((2*t**3-3*t*t+1)*a[k]
                    +(t**3-2*t*t+t)*h*slope(i)
                    +(-2*t**3+3*t*t)*b[k]
                    +(t**3-t*t)*h*slope(i+1))


def beam(x):
    return line(x, 1)


def sheer(x):
    return line(x, 2)


def edge(x):
    return line(x, 3)


def deck(x, y=0):
    w = beam(x)
    return edge(x)+0.064*min(1, w/1.6)*max(
        0, 1-abs(y)/max(0.01, w-0.15))


def transom():
    # The two outboard drainage slots pass through the steel transom.
    # Continuous plating is retained through the central decal area.
    ys = (-1.985, -1.814, -1.486, 0, 1.486, 1.814, 1.985)
    grid = {}
    for i, y in enumerate(ys):
        camber = 1-abs(y)/1.985
        levels = (0.644+0.005*camber, 0.773, 0.896,
                  1.550+0.028*camber)
        for j, zz in enumerate(levels):
            for k, xx in enumerate((-9.566, -9.415)):
                grid[i, j, k] = vert((xx, y, zz))

    solid = {(i, j) for i in range(len(ys)-1) for j in range(3)
             if not (j == 1 and i in (1, 4))}
    for i, j in sorted(solid):
        for k in (0, 1):
            ids = [grid[i, j, k], grid[i+1, j, k],
                   grid[i+1, j+1, k], grid[i, j+1, k]]
            face(ids if k else reversed(ids),
                 "Hull" if k == 0 else "Grey", 1 if k == 0 else 0.82)

        for di, dj, a, b in (
            (-1, 0, (i, j), (i, j+1)),
            (1, 0, (i+1, j+1), (i+1, j)),
            (0, -1, (i+1, j), (i, j)),
            (0, 1, (i, j+1), (i+1, j+1))
        ):
            if (i+di, j+dj) not in solid:
                aperture = 0 <= i+di < len(ys)-1 and 0 <= j+dj < 3
                ids = [grid[a[0], a[1], 0], grid[b[0], b[1], 0],
                       grid[b[0], b[1], 1], grid[a[0], a[1], 1]]
                face(ids, "Iron" if aperture else "Hull", 1)
                sharp_loop(ids)

    pad((-9.511, 0, 1.563), (0.174, 3.994, 0.093),
        "Red", 1, 0.048)


def hull():
    stations = [a[0] for a in LINES if a[0] not in PORTS]
    for x in PORTS:
        stations.extend((x-0.178, x+0.178))
    stations.sort()
    sections = []

    for x in stations:
        w, s, d, draft, rake = [line(x, k) for k in range(1, 6)]
        fore = max(0, (x-3.15)/6.375)
        aft = max(0, (-x-5.4)/4.15)
        inset = min(0.108, w*0.43)
        flare = min(0.081+0.115*fore, w*0.235)
        wb = w*(0.946-0.135*fore-0.074*aft)
        root = vert((x+rake, 0, -draft))
        top = vert((x, 0, d+0.064*min(1, w/1.6)))
        sides = {}
        for sign in (-1, 1):
            offsets = [
                (x+rake*0.917, wb*0.425*(1-0.30*aft), -draft*0.949),
                (x+rake*0.752, wb*0.741*(1-0.22*aft), -draft*0.800),
                (x+rake*0.523, wb*0.944*(1-0.07*aft), -draft*0.446),
                (x+rake*0.326, wb, 0),
                (x, w-flare*0.885, d+0.032),
                (x, w-flare*0.751, d+0.152),
                (x, w, s),
                (x, w-inset, s-0.005),
                (x, w-flare*0.751-inset, d+0.152),
                (x, w-flare*0.885-inset, d+0.032),
                (x, w-flare-inset, d)
            ]
            sides[sign] = [root]+[
                vert((xx, sign*yy, zz)) for xx, yy, zz in offsets
            ]+[top]
        sections.append(sides)

    for i in range(len(stations)-1):
        mid = (stations[i]+stations[i+1])*0.5
        opening = any(abs(mid-p) < 0.0001 for p in PORTS)
        for sign in (-1, 1):
            a, b = sections[i][sign], sections[i+1][sign]
            for j in range(12):
                if opening and j in (5, 9):
                    continue
                if j < 7:
                    mat = "Hull"
                    dt = 0.16 if j < 2 else (0.28 if j == 2 else 1)
                elif j == 7:
                    mat, dt = "Red", 1
                elif j == 11:
                    mat, dt = "Deck", 0.5
                else:
                    mat, dt = "Grey", 0.83
                ids = (a[j], a[j+1], b[j+1], b[j])
                face(ids if sign > 0 else reversed(ids), mat, dt, j != 7)
            for j in (0, 7, 8, 11):
                sharp(a[j], b[j])
            if opening:
                for ids in (
                    (a[5], a[10], b[10], b[5]),
                    (a[9], a[6], b[6], b[9]),
                    (a[5], a[6], a[9], a[10]),
                    (b[10], b[9], b[6], b[5])
                ):
                    face(ids if sign > 0 else reversed(ids), "Iron", 1)
                    sharp_loop(list(ids))

    for end in (0, -1):
        p, n = sections[end][1], sections[end][-1]

        def seal(ids, dt):
            ids = list(ids)
            face(ids, "Hull", dt)
            sharp_loop(ids)

        seal((p[0], p[1], n[1]), 0.17)
        for j in range(1, 4):
            seal((p[j], p[j+1], n[j+1], n[j]), 0.23 if j < 3 else 0.90)
        seal(p[4:12], 1)
        seal(n[4:12], 1)
        seal((p[4], p[11], p[12], n[11], n[4]), 0.95)

    for sign in (-1, 1):
        rows = []
        for x, w, s, d, draft, rake in LINES:
            inner = max(0.004, w-min(0.143, w*0.76))
            outer = w+min(0.054, w*0.59)
            section = [(inner, s-0.065), (outer, s-0.058),
                       (outer, s+0.008), (inner, s+0.018)]
            rows.append([(x, sign*y, z) for y, z in section])
        loft(rows, "Red", 1, True, rails=(0, 1, 2, 3))

    transom()

    rows = []
    for x, z, half, h in (
        (-8.550, -0.912, 0.049, 0.313),
        (-7.280, -1.306, 0.074, 0.258),
        (-5.450, -1.557, 0.086, 0.226),
        (-2.600, -1.676, 0.096, 0.236),
        (0.280, -1.680, 0.097, 0.235),
        (3.150, -1.609, 0.084, 0.229),
        (5.980, -1.347, 0.071, 0.247),
        (7.160, -1.141, 0.055, 0.215),
        (7.953, -0.751, 0.043, 0.155)
    ):
        rows.append([(x, -half, z), (x, half, z),
                     (x, half, z+h), (x, -half, z+h)])
    loft(rows, "Antifoul", 0.15, False)

    pipe([(7.955, 0, -0.716), (8.085, 0, -0.681),
          (8.348, 0, -0.575), (8.694, 0, -0.322),
          (9.017, 0, 0.002), (9.521, 0, 1.987),
          (9.535, 0, 2.684)], 0.045, "Hull", 0.66, 14, Y)

    for sign in (-1, 1):
        frame_x = (-9.02, -7.61, -6.28, -4.97, -3.68,
                   -2.37, -1.065, 0.27, 1.72, 3.30, 4.78, 6.04, 7.17)
        if Q < 0:
            frame_x = frame_x[:7]+frame_x[10:]
        if Q <= -3:
            frame_x = frame_x[:7]
        for x in frame_x:
            w, s, d = beam(x), sheer(x), edge(x)
            fore = max(0, (x-3.15)/6.375)
            foot = w-0.165-0.114*fore
            section = [(foot+0.043, d-0.034),
                       (foot-0.143, d-0.019),
                       (w-0.094, s-0.035)]
            loft([[(x+dx, sign*y, z) for y, z in section]
                  for dx in (-0.029, 0.029)], "Grey", 0.73, False)

        points = []
        for x in (-8.878, -8.218, -6.922, -5.620, -4.323,
                  -3.020, -1.719, -0.416, 1.205, 2.939, 4.164):
            fore = max(0, (x-3.15)/6.375)
            points.append((x, sign*(beam(x)-0.083-0.115*fore),
                           edge(x)-0.081))
        pipe(points, 0.046, "Iron", 1, 5, Z)


def underwater():
    rod((-6.910, 0, -0.978), (-8.506, 0, -0.978),
        0.079, "Antifoul", 0.15, 5)
    for sign in (-1, 1):
        bar((-8.133, 0, -0.965), (-7.830, sign*0.313, -0.675),
            0.052, 0.071, "Antifoul", 0.15)
    lathe((-8.425, 0, -0.978), X,
          [(-0.172, 0.045), (-0.083, 0.108), (0.161, 0.079)],
          "Bronze", 0.15, 6)
    for j in range(3):
        a = TAU*j/3+0.21
        radial = Vector((0, math.cos(a), math.sin(a)))
        tangent = X.cross(radial)
        hub = Vector((-8.435, 0, -0.978))
        rows = []
        for r, chord, sweep, pitch in (
            (0.068, 0.064, 0, 0.63),
            (0.268, 0.107, 0.045, 0.42),
            (0.389, 0.054, 0.097, 0.27)
        ):
            c = hub+radial*r+tangent*sweep
            u = tangent*math.cos(pitch)+X*math.sin(pitch)
            v = X*math.cos(pitch)-tangent*math.sin(pitch)
            rows.append([c+u*h+v*t for h, t in (
                (-chord, -0.014), (chord, -0.012),
                (chord, 0.012), (-chord, 0.014))])
        loft(rows, "Bronze", 0.15, False)

    rod((-8.958, 0, -1.349), (-8.958, 0, -0.116),
        0.065, "Antifoul", 0.15, 5)
    rows = []
    for z, aft, fwd, half in (
        (-1.385, -9.197, -8.841, 0.035),
        (-1.331, -9.285, -8.797, 0.048),
        (-0.537, -9.361, -8.758, 0.057)
    ):
        rows.append([(aft, -0.012, z), (fwd-0.081, -half, z),
                     (fwd, 0, z), (fwd-0.081, half, z),
                     (aft, 0.012, z)])
    loft(rows, "Antifoul", 0.16, True, rails=(0, 4))


# ------------------------------------------------------------------------
# Accommodation and wheelhouse
# ------------------------------------------------------------------------

PANE_DATA = {
    "UpperPane": ("X", (1.945, 2.915, 3.887, 4.820),
                  3.736, 0.872, 0.931, 0.096),
    "LowerPane": ("X", (0.676, 1.811, 2.946, 4.081),
                  2.064, 0.710, 0.465, 0.092),
    "SmallPane": ("X", (5.015,), 2.064, 0.525, 0.465, 0.084),
    "ForwardPane": ("Y", (-1.082, -0.362, 0.362, 1.082),
                    3.736, 0.673, 0.976, 0.091),
    "AftPane": ("Y", (-1.007, 0, 1.007),
                3.736, 0.852, 0.894, 0.096),
    "DoorPane": ("X", (-0.495,), 1.835, 0.531, 0.575, 0.072),
    "BridgeDoorPane": ("X", (1.012,), 3.680, 0.549, 0.651, 0.072),
    "AftDoorPane": ("Y", (0,), 1.827, 0.561, 0.570, 0.073)
}


def window(center, normal, key, rake=0, detail=1):
    _, _, _, width, height, r = PANE_DATA[key]
    o = Vector(center)
    n = Vector(normal).normalized()
    u, v = Z.cross(n).normalized(), Z+n*rake
    rear = [
        vert(o-n*0.026+u*(sx*(width/2-r*0.37))
             +v*(sy*(height/2-r*0.37)))
        for sx, sy in ((1, -1), (1, 1), (-1, 1), (-1, -1))
    ]
    front = [vert(o+n*0.047+u*a+v*b)
             for a, b in rounded_rect(width, height, r, 4)]
    face(reversed(rear), "Rubber", detail)
    face(front, key, detail)
    for c in range(4):
        k = c*5
        for j in range(4):
            face((rear[c], front[k+j+1], front[k+j]),
                 "Rubber", detail, True)
        face((rear[c], rear[(c+1) % 4], front[(k+5) % 20], front[k+4]),
             "WindowSteel", detail, True)
    sharp_loop(rear)
    sharp_loop(front)


def door(center, normal, width, height, pane):
    o = Vector(center)
    n = Vector(normal).normalized()
    u = Z.cross(n).normalized()
    panel(o, n, [
        (-0.052, width+0.040, height+0.040, 0.066),
        (0.034, width+0.017, height+0.016, 0.062),
        (0.068, width-0.036, height-0.037, 0.048)
    ], "House", 1, ["Rubber", "WindowSteel"], "House")

    p = o+n*0.071
    p.z = PANE_DATA[pane][2]
    window(p, n, pane)

    for dz in (-height*0.295, height*0.302):
        p = o-u*(width*0.463)+n*0.067+Z*dz
        rod(p-Z*0.069, p+Z*0.069, 0.024, "Galv", 1, 4)
    p = o+n*0.097+u*(width*0.306)-Z*0.094
    rod(p-n*0.043, p+n*0.026, 0.033, "Steel", 1, 4)
    rod(p+n*0.021+u*0.009, p+n*0.021-u*0.156,
        0.016, "Galv", 1, 4)
    for dz in (-height*0.311, height*0.292):
        p = o+n*0.071+u*(width*0.418)+Z*dz
        bar(p-u*0.050-Z*0.026, p+u*0.054+Z*0.026,
            0.033, 0.031, "Steel", 1, n)


def house():
    k = 3 if Q >= 4 else 2
    loft([
        flatrow(2.187, 0, 0.582, 6.701, 3.716, 0.225, k),
        flatrow(2.214, 0, 2.525, 6.749, 3.674, 0.222, k)
    ], "House", 1, True)

    pad((2.213, 0, 2.568), (6.958, 3.902, 0.120),
        "Patch", 0.63, 0.266, k, 0.020 if Q >= 4 else 0, "Deck")

    loft([
        flatrow(2.881, 0, 2.588, 4.960, 3.205, 0.225, k),
        flatrow(2.881, 0, 3.163, 4.960, 3.205, 0.225, k),
        flatrow(2.915, 0, 4.398, 5.146, 3.347, 0.247, k)
    ], "House", 1, True, cuts=(1,))

    pad((2.928, 0, 4.435), (5.384, 3.631, 0.139),
        "Patch", 0.49, 0.280, k, 0.021 if Q >= 3 else 0, "House")

    loft([
        flatrow(5.432, 0, 4.307, 0.542, 3.496, 0.154),
        flatrow(5.493, 0, 4.372, 0.630, 3.555, 0.175)
    ], "House", 0.91, False, first="Patch")

    side_rake = 0.065/1.136
    zmid = 3.736
    side_plane = 1.6025+(zmid-3.163)*side_rake

    for sign in (-1, 1):
        n = (0, sign, 0)
        door((-0.495, sign*1.851, 1.556), n, 0.742, 1.681, "DoorPane")
        for x in (0.676, 1.811, 2.946, 4.081, 5.015):
            window((x, sign*1.849, 2.064), n,
                   "SmallPane" if x > 4.8 else "LowerPane", -0.011)
        door((1.012, sign*1.628, 3.426), n,
             0.767, 1.529, "BridgeDoorPane")
        for x in (1.945, 2.915, 3.887, 4.820):
            window((x, sign*side_plane, zmid), n, "UpperPane", side_rake)
        pipe([(0.590, sign*1.564, 3.098),
              (0.631, sign*1.751, 3.107),
              (4.724, sign*1.751, 3.107),
              (4.774, sign*1.572, 3.099)],
             0.024, "Galv", 1, 5, Z)
        rod((2.797, sign*1.577, 3.107),
            (2.797, sign*1.755, 3.107), 0.017, "Steel", 1, 4)

    rake = 0.117/1.136
    fx = 5.361+(zmid-3.163)*rake
    for y in (-1.082, -0.362, 0.362, 1.082):
        window((fx, y, zmid), X, "ForwardPane", rake)
        p = Vector((fx+0.098, y-0.065, 4.171))
        q = Vector((fx+0.050, y+0.061, 3.612))
        rod(p, q, 0.012, "Iron", 1, 4)
        blade = Vector((-0.020, 0.046, -0.190))
        bar(q-blade, q+blade, 0.022, 0.019, "Rubber", 1, X)

    for y in (-1.007, 0, 1.007):
        window((0.376, y, zmid), -X, "AftPane", 0.0432, 0.87)
    door((-1.152, 0, 1.550), -X, 0.783, 1.667, "AftDoorPane")

    for y in (1.184, 1.578):
        pipe([(-1.105, y, 0.780), (-1.307, y, 0.819),
              (-1.307, y, 2.801), (-1.172, y, 2.877),
              (-1.044, y, 2.595)],
             0.026, "Galv", 0.76, 4, Y)
    for j in range(6):
        z = 0.916+j*0.302
        rod((-1.307, 1.173, z), (-1.307, 1.589, z),
            0.019, "Galv", 0.76, 4)

    for sign in (-1, 1):
        y = sign*1.431
        for x in (0.673, 2.612, 4.576):
            rod((x, y, 4.451), (x, y, 4.994),
                0.019, "Galv", 0.27, 4)
        for z, r in ((4.985, 0.021), (4.759, 0.014)):
            rod((0.660, y, z), (4.588, y, z), r, "Galv", 0.27, 4)
    rod((4.576, -1.444, 4.985), (4.576, 1.444, 4.985),
        0.021, "Galv", 0.27, 4)


# ------------------------------------------------------------------------
# Inflated floats
# Fourteen-sided working circumference and smoothly rounded shoulders
# ------------------------------------------------------------------------

def float_body(center, axis, r, h, mat, long_float=False):
    o = Vector(center)
    u, v, w = basis(axis, X)

    if long_float:
        profile = [
            (-0.946, 0.382, 7),
            (-0.733, 0.796, 14),
            (-0.322, 0.969, 14),
            (0.190, 0.996, 14),
            (0.638, 0.865, 14),
            (0.884, 0.487, 14),
            (0.992, 0.223, 7)
        ]
    else:
        profile = [
            (-0.927, 0.391, 7),
            (-0.649, 0.772, 14),
            (-0.230, 0.974, 14),
            (0.220, 0.980, 14),
            (0.627, 0.789, 14),
            (0.888, 0.469, 14),
            (0.993, 0.224, 7)
        ]

    if Q <= 2:
        if long_float:
            profile = [
                (-0.937, 0.407, 7),
                (-0.696, 0.823, 14),
                (-0.202, 0.994, 14),
                (0.385, 0.961, 14),
                (0.797, 0.671, 14),
                (0.992, 0.223, 7)
            ]
        else:
            profile = [
                (-0.915, 0.413, 7),
                (-0.594, 0.809, 14),
                (-0.083, 1.000, 14),
                (0.458, 0.897, 14),
                (0.821, 0.592, 14),
                (0.993, 0.224, 7)
            ]

    if Q <= -3 and not long_float:
        profile = [
            (-0.889, 0.481, 7),
            (-0.476, 0.892, 14),
            (0.077, 1.000, 14),
            (0.626, 0.787, 14),
            (0.968, 0.279, 7)
        ]

    rings = []
    phase = 0.19*math.sin(o.x*5.019+o.y*2.17)
    for zz, rr, n in profile:
        ring = []
        for j in range(n):
            t = TAU*j/n+phase
            deform = 1+0.006*math.sin(3*t+o.x)+0.004*math.cos(5*t+o.y)
            p = o+w*(h*zz)+r*rr*deform*(
                u*math.cos(t)+v*(0.985*math.sin(t)))
            ring.append(vert(p))
        rings.append(ring)

    pole = vert(o-w*h)
    a = rings[0]
    for j in range(len(a)):
        face((pole, a[(j+1) % len(a)], a[j]), mat, 1, True)
    for a, b in zip(rings, rings[1:]):
        if len(a) == len(b):
            for j in range(len(a)):
                k = (j+1) % len(a)
                face((a[j], a[k], b[k], b[j]), mat, 1, True)
        elif len(b) == 2*len(a):
            for j in range(len(a)):
                k = (j+1) % len(a)
                face((a[j], a[k], b[2*k], b[2*j+1]), mat, 1, True)
                face((a[j], b[2*j+1], b[2*j]), mat, 1, True)
        else:
            for j in range(len(b)):
                k = (j+1) % len(b)
                face((a[2*j], a[2*j+1], b[j]), mat, 1, True)
                face((a[2*j+1], a[2*k], b[k], b[j]), mat, 1, True)
    face(rings[-1], mat, 1, True)
    return o+w*h, u, v, w


def buoy(center, r, h, mat, anchor, tilt=0, twist=0, long_float=False):
    axis = Vector((tilt, 0.031*math.sin(twist), 1)).normalized()
    p, u, v, w = float_body(center, axis, r, h, mat, long_float)
    transverse = u*math.cos(twist)+v*math.sin(twist)
    er = min(0.044, r*0.207)
    thick = min(0.0185, r*0.091)
    points = [
        p-transverse*er-w*0.031,
        p-transverse*er+w*er*0.66,
        p-transverse*er*0.66+w*er*1.37,
        p+w*er*1.59,
        p+transverse*er*0.66+w*er*1.37,
        p+transverse*er+w*er*0.66,
        p+transverse*er-w*0.031
    ]
    if Q < 0:
        points = [points[i] for i in (0, 1, 3, 5, 6)]
    pipe(points, thick, mat, 1, 5 if Q >= 4 else 4, w.cross(transverse))
    tie = p+w*er*1.39
    a = Vector(anchor)
    if long_float:
        mid = (a+tie)*0.5+Vector((0.017, -0.033, -0.018))
        pipe([tie, mid, a], 0.015, "Rope", 1, 4)
    else:
        rod(tie, a, 0.0125, "Rope", 1, 4)


def hand_coil(center, radius, turns, rope_radius, material,
              count, angle=0, squash=1):
    x, y, z = center
    pts = []
    for i in range(count+1):
        p = i/count
        a = angle+TAU*turns*p
        rr = radius*(1-0.76*p)
        pts.append((x+rr*math.cos(a),
                    y+rr*squash*math.sin(a),
                    z+0.007*math.sin(a*1.45)+0.012*p))
    pipe(pts, rope_radius, material, 0.91, 4, Z)


# ------------------------------------------------------------------------
# Shelter roof and cargo
# ------------------------------------------------------------------------

def roof_z(y):
    return 2.858-0.049*abs(y)/2.050


def roof_line():
    cx, cy = -4.851, -0.479
    pts = []
    count = 78
    for i in range(count+1):
        a = 0.55+TAU*i/24
        p = i/count
        rr = 0.112+0.263*p
        rr += 0.009*math.sin(a*2.06+0.8)+0.007*math.sin(a*3.1)
        dx = rr*math.cos(a)+0.022*p*math.sin(a*0.64)
        dy = rr*0.944*math.sin(a)+0.019*p*math.cos(a*0.57)
        x, y = cx+dx, cy+dy
        z = roof_z(y)+0.026+0.005*math.sin(a*1.79)
        z += 0.023*math.exp(-((i-48)/4.5)**2)
        pts.append(Vector((x, y, z)))

    end = pts[-1]
    direction = (pts[-1]-pts[-2]).normalized()
    sideways = Z.cross(direction)
    for dist, width, rise in (
        (0.095, 0.005, 0.009),
        (0.185, 0.033, 0.004),
        (0.278, 0.094, 0.000),
        (0.339, 0.174, 0.001),
        (0.387, 0.278, 0.004),
        (0.453, 0.342, 0.001),
        (0.540, 0.365, 0.000)
    ):
        p = end+direction*dist+sideways*width
        p.z = roof_z(p.y)+0.025+rise
        pts.append(p)
    pipe(pts, 0.026, "Rope", 0.86, 4 if Q >= 2 else 3, Z)


def tarp():
    sections = [
        (-7.481, 0.431, 0.452, 0.142, 0.020),
        (-7.352, 0.407, 0.642, 0.247, -0.026),
        (-7.160, 0.416, 0.630, 0.223, 0.004),
        (-6.943, 0.423, 0.691, 0.282, 0.022),
        (-6.754, 0.441, 0.688, 0.259, -0.018),
        (-6.555, 0.417, 0.624, 0.228, -0.010),
        (-6.388, 0.403, 0.637, 0.260, 0.016),
        (-6.231, 0.401, 0.447, 0.146, -0.006)
    ]
    rows = []
    for x, y, w, h, skew in sections:
        z = roof_z(y)-0.013
        rows.append([
            (x, y-w*0.500, z),
            (x, y+w*0.505, z),
            (x, y+w*0.525, z+h*0.39),
            (x, y+w*0.418, z+h*0.80+skew),
            (x, y+w*0.199, z+h*0.968),
            (x, y+w*0.018, z+h*0.91-skew),
            (x, y-w*0.181, z+h+skew*0.44),
            (x, y-w*0.392, z+h*0.823),
            (x, y-w*0.482, z+h*0.543-skew),
            (x, y-w*0.438, z+h*0.321)
        ])
    loft(rows, "Tarp", 0.84, True, rails=(0, 1, 5, 8, 9))

    rows = []
    for x, y, z, width, twist in (
        (-7.238, 0.182, 2.965, 0.113, 0.029),
        (-7.349, 0.099, 2.923, 0.125, 0.021),
        (-7.499, 0.038, 2.893, 0.101, -0.014),
        (-7.588, -0.044, 2.875, 0.038, 0.007)
    ):
        rows.append([
            (x, y-width, z-0.011-twist),
            (x, y+width, z-0.011+twist),
            (x, y+width, z+0.004+twist),
            (x, y-width, z+0.004-twist)
        ])
    loft(rows, "Tarp", 0.90, False)

    for direction in (-1, 1):
        pts = []
        for p, y, z in (
            (0.000, 0.009, 2.837),
            (0.098, 0.087, 3.001),
            (0.210, 0.155, 3.071),
            (0.380, 0.286, 3.125),
            (0.535, 0.422, 3.119),
            (0.720, 0.569, 3.112),
            (0.865, 0.695, 3.050),
            (1.000, 0.812, 2.823)
        ):
            x = -6.861+direction*(p-0.5)*0.787
            pts.append((x, y, z+(0.012 if direction > 0 else 0)))
        pipe(pts, 0.015, "Line", 0.91, 4, X)


def roof_cargo():
    tarp()
    roof_line()
    for j, y in enumerate((1.401, 1.519)):
        a = (-7.741+0.175*j, y, roof_z(y)+0.020)
        b = (-4.337+0.345*j, y+0.090, roof_z(y+0.090)+0.020)
        rod(a, b, 0.024, "Pole", 0.67, 5)
        rod((b[0]-0.095, b[1]-0.004, b[2]),
            (b[0]+0.120, b[1]+0.006, b[2]+0.009),
            0.027, "Galv", 0.69, 5, 0.015)

    for x in (-7.267, -5.529):
        pipe([(x, 1.346, 2.805), (x, 1.395, 2.881),
              (x, 1.596, 2.883), (x, 1.643, 2.807)],
             0.012, "Rope", 0.72, 4, X)

    for x, y, z, r, m, tilt in (
        (-2.415, 1.721, 3.012, 0.187, "Salmon", 0.16),
        (-2.764, 1.759, 2.992, 0.166, "YellowFloat", -0.19)
    ):
        buoy((x, y, z), r, r*1.05, m,
             (x+0.071, 2.076, 2.958), tilt, 0.54)


def hook(x, sign, z):
    y = sign*2.072
    a = random.uniform(-0.15, 0.15)
    u = Vector((math.cos(a), math.sin(a), 0))
    o = Vector((x, y, z))
    rod((x-0.021, y, 2.154), (x, y, z+0.011),
        0.0085, "Line", 1, 4)
    r = 0.048
    pts = [o+Z*0.019, o-Z*0.144]
    for j in range(1, 6):
        t = PI*j/5
        pts.append(o+u*(r-r*math.cos(t))-Z*(0.144+r*math.sin(t)))
    pts.append(o+u*0.089-Z*0.099)
    global Q
    kept, Q = Q, 4
    pipe(pts, [0.0095]*7+[0.0055], "Galv", 1, 5, Z.cross(u))
    Q = kept


def shelter():
    sections = []
    for i, x in enumerate((-8.072, -7.994, -1.812, -1.734)):
        w = 2.024 if i in (0, 3) else 2.087
        sections.append([
            (x, -w, 2.679), (x, -w, 2.785),
            (x, -w+0.037, 2.809), (x, 0, 2.858),
            (x, w-0.037, 2.809), (x, w, 2.785),
            (x, w, 2.679), (x, w-0.044, 2.679),
            (x, w-0.044, 2.738), (x, 0, 2.781),
            (x, -w+0.044, 2.738), (x, -w+0.044, 2.679)
        ])
    loft(sections, "Roof", 0.73, False, first="Patch", last="Patch")

    for sign in (-1, 1):
        y = sign*2.019
        for x in (-8.027, -5.950, -3.866, -1.785):
            bar((x, y, deck(x, y)-0.052),
                (x, y, 2.775), 0.088, 0.090, "Patch", 1, X)
        for x, direction in ((-8.027, 1), (-1.785, -1)):
            bar((x, y, 2.277), (x+direction*0.463, y, 2.744),
                0.056, 0.061, "Patch", 1, Y)
        rod((-8.046, y, 1.664), (-1.761, y, 1.664),
            0.030, "Galv", 1, 5)
        rod((-8.046, sign*2.076, 2.958),
            (-1.759, sign*2.076, 2.958), 0.024, "Galv", 0.82, 5)
        for x in (-7.995, -5.950, -3.866, -1.804):
            rod((x, sign*2.037, 2.739),
                (x, sign*2.076, 2.969), 0.018, "Steel", 0.81, 4)

    for x in (-7.996, -5.950, -3.866, -1.805):
        bar((x, -2.045, 2.684), (x, 2.045, 2.684),
            0.076, 0.095, "Grey", 0.62, Z)

    floats = (
        (-7.601, -2.278, 2.581, 0.198, "Vermilion", 0.13, 0.12, -7.423),
        (-7.258, -2.265, 2.677, 0.164, "YellowFloat", -0.15, 0.67, -7.352),
        (-6.914, -2.289, 2.554, 0.206, "Salmon", -0.13, -0.54, -7.071),
        (-3.653, -2.270, 2.649, 0.181, "Orange", 0.12, 0.24, -3.525),
        (-3.314, -2.259, 2.513, 0.193, "Salmon", -0.11, 0.70, -3.484),
        (-2.992, -2.253, 2.660, 0.165, "Ivory", -0.09, -0.27, -3.332),
        (-7.210, 2.270, 2.610, 0.195, "Orange", 0.08, -0.52, -7.070),
        (-6.865, 2.262, 2.682, 0.164, "Salmon", -0.13, 0.42, -7.015),
        (-3.467, 2.269, 2.635, 0.188, "YellowFloat", 0.14, 0.68, -3.310),
        (-3.138, 2.277, 2.542, 0.171, "Vermilion", -0.18, -0.39, -3.264)
    )
    for x, y, z, r, m, tilt, twist, tie_x in floats:
        sign = -1 if y < 0 else 1
        buoy((x, y, z), r, r*1.045, m,
             (tie_x, sign*2.076, 2.959), tilt, twist)

    for sign in (-1, 1):
        y = sign*2.061
        for a, b in ((-7.854, -6.183), (-3.714, -2.009)):
            rod((a, y, 2.144), (b, y, 2.144),
                0.027, "Steel", 1, 5)
            for x in (a, b):
                rod((x, y, 2.121), (x, sign*2.029, 2.746),
                    0.015, "Iron", 0.9, 4)

    hook(-7.511, -1, 1.974)
    hook(-3.485, -1, 2.013)
    if Q >= 3:
        hook(-6.595, -1, 1.972)
        hook(-2.544, -1, 1.951)
    roof_cargo()


# ------------------------------------------------------------------------
# Guards and mooring fittings
# ------------------------------------------------------------------------

def cleat(x, y, z, length):
    pad((x, y, z+0.020), (length*0.81, 0.121, 0.066), "Iron", 1)
    for s in (-1, 1):
        rod((x+s*length*0.151, y, z+0.023),
            (x+s*length*0.188, y, z+0.124),
            0.031, "Galv", 1, 4, 0.024)
    pipe([(x-length*0.5, y, z+0.155),
          (x-length*0.365, y, z+0.124),
          (x+length*0.365, y, z+0.124),
          (x+length*0.5, y, z+0.155)],
         0.025, "Galv", 1, 4, Y)


def bitts(x, y, z):
    pad((x, y, z+0.023), (0.455, 0.274, 0.072), "Grey", 0.95)
    for s in (-1, 1):
        lathe((x+s*0.122, y, z), Z,
              [(0.008, 0.073), (0.210, 0.067), (0.259, 0.092)],
              "Iron", 0.97, 5, cuts=(1,))


def rails():
    for sign in (-1, 1):
        xs = (-8.128, -7.172, -6.130, -5.146, -4.141, -3.137, -2.145)
        points = [(x, sign*(beam(x)-0.045), sheer(x)+0.386) for x in xs]
        pipe(points, 0.066, "Red", 1, 8 if Q >= 3 else 6, Z)
        for x in (-8.128, -6.130, -4.141, -2.145):
            y = sign*(beam(x)-0.045)
            rod((x, y, sheer(x)-0.048),
                (x, y, sheer(x)+0.396), 0.0295, "Galv", 1, 4)

        xs = (4.484, 5.652, 6.780, 7.720, 8.500, 9.078, 9.407, 9.514)
        for h, r in ((0.476, 0.025), (0.241, 0.018)):
            pts = [(x, sign*max(0.013, beam(x)-0.048), sheer(x)+h)
                   for x in xs]
            pipe(pts, r, "Galv", 1, 4, Z)
        for x in (4.484, 6.780, 8.500, 9.407):
            y = sign*max(0.015, beam(x)-0.048)
            rod((x, y, sheer(x)-0.034), (x, y, sheer(x)+0.488),
                0.023, "Galv", 1, 4)

        cleat(-2.031, sign*(beam(-2.031)-0.041),
              sheer(-2.031)-0.005, 0.421)
        cleat(-8.478, sign*(beam(-8.478)-0.105),
              sheer(-8.478)-0.008, 0.348)
        bitts(6.332, sign*1.482, deck(6.332, 1.482)-0.021)
        bitts(-8.852, sign*1.413, deck(-8.852, 1.413)-0.018)

        x = 6.415
        y = sign*(beam(x)-0.064)
        z = sheer(x)-0.021
        pad((x, y, z+0.035), (0.369, 0.163, 0.084), "Steel", 1)
        for dx in (-0.122, 0.122):
            rod((x+dx, y, z+0.037), (x+dx, y, z+0.194),
                0.042, "Galv", 1, 5)
        rod((x-0.143, y, z+0.176), (x+0.143, y, z+0.176),
            0.031, "Steel", 1, 5)

    for h, r in ((0.476, 0.025), (0.241, 0.018)):
        rod((9.509, -0.031, sheer(9.509)+h),
            (9.509, 0.031, sheer(9.509)+h), r, "Galv", 0.78, 4)

    buoy((-7.100, -2.840, 1.028), 0.282, 0.453, "FenderOrange",
         (-7.163, -(beam(-7.163)-0.045), sheer(-7.163)+0.381),
         -0.064, -0.16, True)

    for x, y, z, r, h, m, tilt in (
        (-4.780, -2.689, 0.468, 0.137, 0.229, "FenderWhite", 0.047),
        (-0.920, -2.676, 0.425, 0.136, 0.221, "FenderOrange", -0.047),
        (2.930, -2.506, 0.493, 0.137, 0.231, "FenderWhite", 0.056)
    ):
        ax = x+0.014
        buoy((x, y, z), r, h, m,
             (ax, -(beam(ax)-0.019), sheer(ax)-0.012),
             tilt, 0.23+x*0.54, True)

    buoy((6.227, -2.099, 1.327), 0.284, 0.572, "FenderOrange",
         (6.293, -(beam(6.415)-0.064), sheer(6.415)+0.116),
         -0.141, 0.62, True)


# ------------------------------------------------------------------------
# Working deck
# ------------------------------------------------------------------------

def hatch(x, y, z, w, h, depth, mat="Grey", detail=0.8, handles=True):
    pad((x, y, z+depth*0.410), (w, h, depth*0.930),
        "Patch", detail, min(0.116, h*0.12))
    pad((x, y, z+depth-0.025), (w+0.057, h+0.057, 0.084),
        mat, detail, min(0.122, h*0.13))
    if handles:
        for sign in (-1, 1):
            yy = y+sign*h*0.377
            pipe([(x-0.097, yy, z+depth+0.002),
                  (x-0.097, yy, z+depth+0.059),
                  (x+0.097, yy, z+depth+0.059),
                  (x+0.097, yy, z+depth+0.002)],
                 0.014, "Galv", detail, 4, Y)


TUBS = [
    (-7.519, 1.245, -0.39, 0.315),
    (-6.749, 1.298, 0.23, 0.322),
    (-5.986, 1.211, -0.67, 0.304)
]


def line_tub(index):
    x, y, angle, r = TUBS[index]
    z = deck(x, y)-0.026
    n = 12 if Q >= 3 else (9 if Q >= 0 else 7)
    rows = []
    for dz, radius in (
        (0, 0.245), (0.367, r-0.014), (0.414, r+0.010),
        (0.445, r-0.021), (0.347, r-0.046)
    ):
        row = []
        for j in range(n):
            a = TAU*j/n
            dx, dy = radius*math.cos(a), radius*0.92*math.sin(a)
            row.append((x+dx*math.cos(angle)-dy*math.sin(angle),
                        y+dx*math.sin(angle)+dy*math.cos(angle), z+dz))
        rows.append(row)
    loft(rows, "Teal" if index != 1 else "TubGreen", 0.92,
         True, last="TubCoil"+str(index), cuts=(1, 2, 3))
    if Q >= 2 or index == 0:
        tub_grip(index)


def tub_grip(index):
    x, y, angle, r = TUBS[index]
    z = deck(x, y)-0.026
    u = Vector((math.cos(angle), math.sin(angle), 0))
    v = Vector((-math.sin(angle), math.cos(angle), 0))
    p = Vector((x, y, z+0.390))-v*(r*0.85)
    pipe([p-u*0.081, p-u*0.064-v*0.059-Z*0.061,
          p+u*0.064-v*0.059-Z*0.061, p+u*0.081],
         0.012, "Ivory", 0.97, 4, Z)


def knife(x, y, angle, scale=1):
    u = Vector((math.cos(angle), math.sin(angle), 0))
    v = Z.cross(u)
    p = Vector((x, y, 1.342))
    rows = []
    for a, b, c in ((-0.014, 0.026, -0.023),
                    (0.111, 0.024, -0.018),
                    (0.192, 0.008, 0.002)):
        rows.append([p+scale*(u*a+v*dy)+Z*dz for dy, dz in (
            (b, -0.006), (c, -0.006), (c, 0.005), (b, 0.006))])
    loft(rows, "Knife", 1, False)
    rod(p-u*0.126*scale, p+u*0.009, 0.018,
        "KnifeGrip", 1, 6, 0.020)


def glove(x, y, angle, mirror):
    u = Vector((math.cos(angle), math.sin(angle), 0))
    v = Z.cross(u)*mirror
    o = Vector((x, y, 1.349))
    outline = [
        (-0.116, -0.049), (-0.041, -0.056),
        (0.003, -0.065), (0.083, -0.060),
        (0.119, -0.029), (0.125, 0.023),
        (0.098, 0.053), (0.037, 0.052),
        (0.072, 0.090), (0.058, 0.104),
        (0.007, 0.083), (-0.031, 0.054),
        (-0.116, 0.053)
    ]
    rows = []
    for dz, factor in ((-0.014, 1), (0.017, 0.945)):
        rows.append([o+u*(a*factor)+v*(b*factor)+Z*dz
                     for a, b in outline])
    loft(rows, "Glove", 1, False)


def work_deck():
    hatch(-4.900, 0, 0.645, 1.676, 1.028, 0.216, "Grey", 0.90)
    lathe((-7.246, -1.167, 0.649), Z,
          [(0, 0.389), (0.074, 0.389), (0.117, 0.348)],
          "Steel", 0.87, 9, ["Patch", "Iron"], last="Grey", cuts=(1,))

    for i in range(3):
        line_tub(i)

    x, y = -4.551, 1.189
    z = deck(x, y)
    lathe((x, y, z-0.017), Z, [(0, 0.314), (0.066, 0.320)],
          "DeckCoil", 0.89, 9)
    hand_coil((x, y, z+0.053), 0.292, 2.31, 0.022,
              "Line", 23 if Q >= 2 else 17, -0.77, 0.96)

    tx, ty = -6.217, -1.158
    for dx in (-0.465, 0.465):
        for dy in (-0.248, 0.248):
            bar((tx+dx, ty+dy, deck(tx+dx, ty+dy)-0.036),
                (tx+dx, ty+dy, 1.294),
                0.051, 0.050, "Galv", 0.95, X)
        bar((tx+dx, ty-0.257, 0.818),
            (tx+dx, ty+0.257, 0.818),
            0.040, 0.049, "Steel", 0.82)

    pad((tx, ty, 1.255), (1.095, 0.684, 0.118), "Galv", 1, 0.055)
    pad((tx-0.012, ty, 1.319), (1.011, 0.592, 0.034),
        "Board", 1, 0.046)
    bar((tx-0.534, ty+0.314, 1.353),
        (tx+0.534, ty+0.314, 1.353),
        0.040, 0.189, "Galv", 1)
    for sign in (-1, 1):
        bar((tx+sign*0.514, ty-0.288, 1.329),
            (tx+sign*0.514, ty+0.332, 1.329),
            0.038, 0.100, "Steel", 1)

    knife(-6.417, -1.291, 0.19)
    knife(-6.475, -1.103, -0.34, 0.79)
    glove(-6.014, -1.232, 0.30, 1)
    glove(-6.009, -1.006, -0.19, -1)

    wx, wy, wz = -2.132, -0.743, 1.157
    pad((wx, wy, 0.759), (0.749, 0.881, 0.242),
        "Grey", 0.93, 0.078)
    for sign in (-1, 1):
        y = wy+sign*0.345
        rows = []
        for zz, a in ((0.815, 0.313), (1.214, 0.181)):
            rows.append([(wx-a, y-0.038, zz), (wx+a, y-0.038, zz),
                         (wx+a, y+0.038, zz), (wx-a, y+0.038, zz)])
        loft(rows, "Patch", 0.96, False)

    lathe((wx, wy, wz), Y,
          [(-0.343, 0.252), (-0.318, 0.298),
           (-0.280, 0.298), (-0.264, 0.212),
           (0.264, 0.212), (0.280, 0.298),
           (0.318, 0.298), (0.343, 0.252)],
          "Steel", 1, 14,
          ["Steel", "Red", "Iron", "WinchLine", "Iron", "Red", "Steel"],
          cuts=(1, 2, 3, 4, 5, 6))
    lathe((wx, wy-0.338, wz), -Y,
          [(0, 0.115), (0.113, 0.136), (0.197, 0.074)],
          "Iron", 1, 8)
    pipe([(wx+0.012, wy-0.494, wz-0.061),
          (wx+0.173, wy-0.521, wz-0.154),
          (wx+0.289, wy-0.436, 0.805),
          (wx+0.265, wy-0.258, 0.728)],
         0.019, "Rubber", 1, 5)

    hx, hy, hz = -5.099, -2.551, 1.643
    pad((hx, -2.411, 1.412), (0.595, 0.479, 0.137),
        "Patch", 1, 0.071)
    for dx in (-0.201, 0.201):
        bar((hx+dx, -2.373, 1.082),
            (hx+dx, -2.589, 1.491),
            0.070, 0.080, "Grey", 1, X)

    lathe((hx, hy, hz), Y,
          [(-0.218, 0.163), (-0.185, 0.251),
           (-0.132, 0.263), (-0.068, 0.181),
           (0.010, 0.181), (0.079, 0.259),
           (0.127, 0.253), (0.161, 0.153)],
          "RollerRed", 1, 14, cuts=(1, 2, 3, 4, 5, 6))
    lathe((hx, hy-0.211, hz), -Y,
          [(0, 0.109), (0.056, 0.114), (0.076, 0.079)],
          "Iron", 1, 8)

    rod((hx-0.300, -2.855, 1.474),
        (hx-0.300, -2.405, 1.474), 0.061, "Galv", 1, 14)
    for y in (-2.815, -2.448):
        bar((hx-0.305, y, 1.443), (hx-0.163, hy, 1.428),
            0.046, 0.050, "Steel", 1)
    pipe([(hx-0.269, -2.606, 1.461),
          (hx-0.146, -2.588, 1.797),
          (hx+0.020, -2.578, 1.837),
          (hx+0.241, -2.497, 1.688),
          (hx+0.411, -2.236, 1.326),
          (hx+0.570, -2.028, 0.650)],
         0.014, "Rope", 1, 4)
    for offset in (0, 0.067):
        pipe([(-5.010+offset, -2.410, 1.549),
              (-4.879+offset, -2.244, 1.362),
              (-4.947+offset, -2.200, 0.945),
              (-4.817+offset, -2.170, 0.690),
              (-4.457+offset, -1.920, 0.668),
              (-3.889+offset, -2.029, 0.661)],
             0.019, "Rubber", 1, 4)


# ------------------------------------------------------------------------
# Anchor handling gear
# ------------------------------------------------------------------------

def bow():
    rows = [
        [(6.805, -0.806, 1.224), (6.805, 0.402, 1.224),
         (6.805, 0.402, 1.922), (6.805, -0.806, 1.922)],
        [(7.711, -0.735, 1.475), (7.711, 0.405, 1.475),
         (7.711, 0.405, 1.971), (7.711, -0.735, 1.971)],
        [(8.272, -0.465, 1.610), (8.272, 0.317, 1.610),
         (8.272, 0.317, 2.034), (8.272, -0.465, 2.034)]
    ]
    loft(rows, "Grey", 0.79, False)
    hatch(7.326, 0.727, 1.349, 1.256, 0.501, 0.641,
          "Patch", 0.75, False)
    hatch(6.223, 0.655, 1.037, 0.878, 0.677, 0.660,
          "Grey", 0.73, False)

    wx, wy, wz = 7.574, -0.254, 2.130
    for dy in (-0.270, 0.270):
        bar((wx-0.196, wy+dy, 1.936),
            (wx+0.009, wy+dy, 2.154),
            0.064, 0.115, "Patch", 0.91, Y)
    lathe((wx, wy, wz), Y,
          [(-0.356, 0.106), (-0.300, 0.188),
           (-0.182, 0.123), (0.100, 0.123),
           (0.164, 0.196), (0.262, 0.099)],
          "Steel", 0.94, 14,
          ["Iron", "Steel", "Iron", "Galv", "Steel"],
          cuts=(1, 2, 3, 4))
    lathe((wx, wy+0.224, wz), Y,
          [(0, 0.115), (0.217, 0.128), (0.257, 0.092)],
          "Iron", 0.89, 14)

    # Welded bow roller on the stem head, with a plough anchor hove up on it
    global Q
    kept, Q = Q, 4
    rx, rz = 9.590, 2.782
    cheek = [(9.230, 2.690), (9.470, 2.690)]
    cheek += [(rx+0.088*math.cos(math.radians(d)), rz+0.088*math.sin(math.radians(d)))
              for d in (-95, -55, -15, 25, 65, 105)]
    cheek += [(9.330, 2.838), (9.250, 2.780)]
    for sign in (-1, 1):
        loft([[(x, sign*0.076+dy, z) for x, z in cheek]
              for dy in (-0.009, 0.009)], "Galv", 1, False)
        rod((rx, sign*0.080, rz), (rx, sign*0.100, rz), 0.022, "Steel", 1, 6)
    pad((9.370, 0, 2.697), (0.280, 0.150, 0.020), "Galv", 1)
    lathe((rx, 0, rz), Y,
          [(-0.065, 0.050), (-0.024, 0.032), (0.024, 0.032), (0.065, 0.050)],
          "Steel", 1, 10)

    # Shank over the roller, down to the hinge ahead of the stem
    pipe([(8.900, 0, 2.846), (9.560, 0, 2.846), (9.655, 0, 2.832),
          (9.722, 0, 2.778), (9.756, 0, 2.690), (9.762, 0, 2.490)],
         (0.021, 0.030, 0.031, 0.032, 0.032, 0.030), "Galv", 1, 6)
    lathe((9.760, 0, 2.470), Y,
          [(-0.052, 0.024), (-0.044, 0.038), (0.044, 0.038), (0.052, 0.024)],
          "Galv", 1, 8)
    ridge = [(9.762, 0, 2.470), (9.742, 0, 2.250), (9.624, 0, 1.985)]
    pipe(ridge, (0.034, 0.028, 0.012), "Iron", 1, 6)
    for sign in (-1, 1):
        blade = [(9.758, 0.004, 2.452), (9.738, 0.004, 2.250), (9.624, 0.004, 1.990),
                 (9.622, 0.072, 2.062), (9.628, 0.150, 2.190),
                 (9.648, 0.196, 2.325), (9.676, 0.186, 2.408), (9.722, 0.094, 2.446)]
        loft([[(x+dx, sign*y, z+dx*0.4) for x, y, z in blade]
              for dx in (-0.009, 0.009)], "Iron", 1, False)
    # Doubling plate where the point rests on the stem
    pad((9.590, 0, 2.110), (0.040, 0.130, 0.250), "Galv", 1, 0.012)

    # Shackle, three links, then the anchor warp to the windlass
    def ring(c, along, across, long, wide, r):
        c, s, w = Vector(c), Vector(along).normalized(), Vector(across).normalized()
        pipe([c+s*long*math.cos(TAU*(i+0.5)/6)+w*wide*math.sin(TAU*(i+0.5)/6)
              for i in range(7)], r, "Iron", 1, 3)
    way = Vector((8.560, -0.070, 2.700))-Vector((8.900, 0, 2.846))
    flat = way.cross(Z)
    up = flat.cross(way)
    for i in range(3):
        ring(Vector((8.900, 0, 2.846))+way*(0.03+0.36*i),
             way, up if i % 2 else flat, 0.082, 0.040, 0.0125)
    pipe([(7.562, -0.299, 2.253), (7.966, -0.249, 2.340),
          (8.320, -0.140, 2.560), (8.574, -0.073, 2.704)],
         0.022, "Iron", 0.96, 5)
    Q = kept


# ------------------------------------------------------------------------
# Derrick, rigging, mast, radar and roof fittings
# ------------------------------------------------------------------------

def rig():
    lathe((-1.527, -0.219, 0.687), Z,
          [(-0.057, 0.147), (0.323, 0.108),
           (4.180, 0.094), (7.256, 0.059)],
          "Patch", 0.36, 6, cuts=(1,))
    rod((-1.527, -0.219, 7.906), (-1.527, -0.219, 7.984),
        0.088, "Iron", 0.22, 5)
    for sign in (-1, 1):
        bar((-1.527, -0.219, 3.912),
            (-1.811, sign*1.485, 2.740),
            0.053, 0.068, "Steel", 0.49)

    heel = Vector((-1.588, -0.167, 3.303))
    tip = Vector((-5.427, 0.369, 5.933))
    axis = tip-heel
    length = axis.length
    lathe(heel, axis,
          [(-0.077, 0.109), (0.138, 0.112),
           (0.235, 0.086), (length-0.181, 0.070),
           (length+0.031, 0.093)],
          "Grey", 0.52, 7,
          ["Iron", "Steel", "Grey", "Red"], cuts=(1, 2, 3))

    rod((-1.591, -0.381, 3.304), (-1.591, 0.049, 3.304),
        0.073, "Iron", 0.67, 6)
    rod((-1.527, -0.219, 7.739), tip+Z*0.021,
        0.018, "Steel", 0.29, 4)
    rod((-1.527, -0.211, 7.542), heel+axis*0.696,
        0.013, "Steel", 0.29, 4)
    rod((-1.523, -0.218, 7.687), (1.446, -1.428, 4.476),
        0.015, "Steel", 0.26, 4)
    rod((-1.527, -0.219, 7.878), (1.463, 1.427, 4.475),
        0.014, "Steel", 0.26, 4)

    bx, by, bz = -5.426, 0.367, 4.873
    for dy in (-0.044, 0.044):
        rod((tip.x, tip.y+dy, tip.z),
            (bx, by+dy, bz+0.069), 0.012, "Line", 0.52, 4)
    lathe((bx, by, bz), Y,
          [(-0.055, 0.080), (-0.031, 0.119), (0.055, 0.080)],
          "Iron", 0.64, 7)
    for sign in (-1, 1):
        bar((bx, by+sign*0.060, bz-0.116),
            (bx, by+sign*0.060, bz+0.129),
            0.037, 0.124, "Red", 0.67, X)
    rod((bx, by-0.085, bz), (bx, by+0.085, bz),
        0.027, "Galv", 0.63, 5)
    pipe([(bx, by, bz-0.083), (bx, by, bz-0.193),
          (bx-0.038, by, bz-0.235), (bx-0.098, by, bz-0.228),
          (bx-0.118, by, bz-0.180), (bx-0.095, by, bz-0.152)],
         0.017, "Steel", 0.61, 5, Y)

    lathe((1.612, 0, 4.451), (-0.049, 0, 1),
          [(0, 0.127), (0.193, 0.080), (1.156, 0.074), (3.791, 0.045)],
          "House", 0.27, 6, cuts=(1,))
    lathe((1.549, 0, 5.591), Z,
          [(0, 0.151), (0.105, 0.180), (0.228, 0.106)],
          "Patch", 0.24, 7)
    pad((1.595, 0, 5.856), (0.177, 1.106, 0.107),
        "House", 0.26, 0.058)

    rod((1.450, -0.953, 7.675), (1.450, 0.953, 7.675),
        0.046, "Patch", 0.22, 5)
    for y in (-0.741, 0.741):
        pad((1.446, y, 7.797), (0.237, 0.292, 0.208),
            "House", 0.22, 0.053)
    for y, upper in ((-0.741, 10.315), (0.741, 9.827),
                     (-0.950, 8.574), (0.949, 9.221)):
        rod((1.444, y, 7.657), (1.437, y, upper),
            0.014, "Iron", 0.18, 4, 0.007)

    rod((1.434, 0, 8.148), (1.434, 0, 8.907),
        0.042, "House", 0.20, 5, 0.027)
    lathe((1.434, 0, 8.842), Z,
          [(0, 0.091), (0.033, 0.102), (0.170, 0.057)],
          "Ivory", 0.20, 6, ["Iron", "Ivory"], cuts=(1,))
    rod((0.895, -0.397, 4.465), (0.895, -0.397, 6.326),
        0.020, "Iron", 0.22, 4, 0.010)

    lathe((-0.842, -1.322, 2.577), Z,
          [(0, 0.161), (0.101, 0.163), (0.158, 0.117), (1.421, 0.123)],
          "Iron", 0.85, 7, cuts=(1, 2))
    pipe([(-0.842, -1.322, 3.920),
          (-0.864, -1.322, 4.041),
          (-1.042, -1.322, 4.088)],
         0.116, "Iron", 0.85, 7, Y)

    for yy in (0.655, 1.325):
        pad((-0.420, yy, 2.678), (0.441, 0.087, 0.171),
            "Steel", 0.84)
    lathe((-0.420, 0.990, 2.916), Y,
          [(-0.516, 0.126), (-0.449, 0.218),
           (0.402, 0.230), (0.516, 0.115)],
          "Ivory", 0.87, 9)
    for yy in (0.654, 1.326):
        rod((-0.420, yy-0.026, 2.916),
            (-0.420, yy+0.026, 2.916),
            0.237, "Iron", 0.87, 9)

    sx, sy, sz = 4.822, -0.863, 4.764
    rod((sx, sy, 4.449), (sx, sy, sz),
        0.042, "Galv", 0.57, 5)
    for sign in (-1, 1):
        bar((sx, sy, 4.565), (sx, sy+sign*0.133, sz),
            0.030, 0.036, "Steel", 0.61, X)
    lathe((sx, sy, sz), (1, -0.10, -0.12),
          [(-0.163, 0.059), (-0.122, 0.111),
           (0.081, 0.150), (0.135, 0.125)],
          "House", 0.65, 14,
          ["Patch", "House", "Galv"], last="Lens", cuts=(2,))

    rod((4.753, 0.793, 4.467), (4.753, 0.793, 4.622),
        0.032, "Galv", 0.51, 4)
    lathe((4.753, 0.793, 4.622), X,
          [(-0.091, 0.048), (0.101, 0.038),
           (0.228, 0.065), (0.327, 0.105),
           (0.332, 0.080), (0.252, 0.035)],
          "Galv", 0.54, 14,
          ["Steel", "Galv", "Galv", "Steel", "Iron"],
          last="Iron", cuts=(3, 4))

    for sign in (-1, 1):
        y = sign*1.578
        pad((3.827, y, 4.520), (0.259, 0.219, 0.086),
            "Patch", 0.61)
        lathe((3.827, y, 4.549), Z,
              [(0, 0.085), (0.037, 0.093),
               (0.151, 0.089), (0.178, 0.070)],
              "Iron", 0.62, 14,
              ["Iron", "GreenLens" if sign < 0 else "RedLens", "Iron"],
              cuts=(1, 2))


# ------------------------------------------------------------------------
# Secondary fabrication
# ------------------------------------------------------------------------

def bolt(p, normal, r=0.020, depth=0.018, detail=1):
    p, n = Vector(p), Vector(normal).normalized()
    rod(p-n*0.007, p+n*depth, r, "Galv", detail, 6)


def control():
    pipe([(-3.865, -2.043, 2.677),
          (-3.865, -2.051, 1.886),
          (-3.897, -2.081, 1.746)],
         0.012, "Rubber", 1, 4)
    pad((-3.882, -2.071, 1.766), (0.142, 0.116, 0.207),
        "Patch", 1, 0.024)
    rod((-3.871, -2.105, 1.833), (-3.886, -2.169, 1.923),
        0.016, "Steel", 1, 5)
    rod((-3.886, -2.169, 1.912), (-3.886, -2.169, 1.959),
        0.032, "Red", 1, 6)


def stern_lead(sign):
    y = sign*1.757
    rod((-9.484, y-0.115, 1.632), (-9.484, y+0.115, 1.632),
        0.058, "Iron", 1, 7)
    for dy in (-0.112, 0.112):
        rod((-9.487, y+dy, 1.540), (-9.487, y+dy, 1.688),
            0.029, "Galv", 1, 5)


def secondary():
    for sign in (-1, 1):
        offer(stern_lead, sign)
    if Q < 3:
        offer(hook, -6.595, -1, 1.972)
        offer(hook, -2.544, -1, 1.951)
    offer(control)
    if Q < 2:
        for i in (1, 2):
            offer(tub_grip, i)
    for x in (-8.027, -5.950, -3.866, -1.785):
        for sign in (-1, 1):
            y = sign*2.019
            offer(pad, (x, y, deck(x, y)+0.028),
                  (0.174, 0.163, 0.081), "Grey", 0.88, 0.024)
    for i, (x, y, angle, r) in enumerate(TUBS):
        offer(hand_coil, (x, y, deck(x, y)+0.334),
              r-0.073, 2.1, 0.020,
              "Line" if i == 1 else "Rope", 19, angle, 0.91)
    for j in range(6):
        a = TAU*j/6+0.10
        offer(bolt, (-5.099+0.139*math.cos(a), -2.760,
                     1.643+0.139*math.sin(a)), -Y, 0.018, 0.023)
    for x in (-5.615, -4.185):
        for y in (-0.421, 0.421):
            offer(bolt, (x, y, 0.875), Z, 0.024, 0.018, 0.93)
    for s in (-1, 1):
        for x in (-8.027, -5.950, -3.866, -1.785):
            offer(bolt, (x, s*2.061, 2.341),
                  (0, s, 0), 0.019, 0.016)
    for s in (-1, 1):
        for x in (-2.031, -8.478):
            y = s*(beam(x)-(0.041 if x > -3 else 0.105))
            for dx in (-0.102, 0.102):
                offer(bolt, (x+dx, y, sheer(x)+0.041),
                      Z, 0.016, 0.016)


# ------------------------------------------------------------------------
# Material library
# Linear RGB, metallic fraction, perceptual roughness
# ------------------------------------------------------------------------

PALETTE = {
    "Hull":         ((0.249, 0.281, 0.287), 0.14, 0.575),
    "House":        ((0.650, 0.659, 0.614), 0.035, 0.595),
    "Grey":         ((0.221, 0.252, 0.255), 0.15, 0.590),
    "Patch":        ((0.316, 0.350, 0.348), 0.13, 0.580),
    "WindowSteel":  ((0.300, 0.332, 0.326), 0.37, 0.485),
    "Roof":         ((0.233, 0.265, 0.260), 0.15, 0.625),
    "Deck":         ((0.049, 0.091, 0.075), 0.10, 0.735),
    "Red":          ((0.250, 0.036, 0.023), 0.075, 0.712),
    "RollerRed":    ((0.214, 0.031, 0.020), 0.095, 0.703),
    "Iron":         ((0.052, 0.064, 0.062), 0.65, 0.515),
    "Steel":        ((0.214, 0.244, 0.243), 0.77, 0.460),
    "Galv":         ((0.342, 0.372, 0.371), 0.71, 0.465),
    "Bronze":       ((0.218, 0.133, 0.051), 0.73, 0.510),
    "Rubber":       ((0.012, 0.016, 0.017), 0.01, 0.705),
    "Lens":         ((0.290, 0.353, 0.346), 0.42, 0.285),
    "Orange":       ((0.702, 0.110, 0.021), 0.01, 0.640),
    "Vermilion":    ((0.620, 0.058, 0.018), 0.01, 0.622),
    "Salmon":       ((0.680, 0.164, 0.079), 0.01, 0.681),
    "YellowFloat":  ((0.562, 0.409, 0.182), 0.01, 0.670),
    "Ivory":        ((0.579, 0.557, 0.461), 0.01, 0.620),
    "FenderOrange": ((0.574, 0.080, 0.018), 0.01, 0.670),
    "FenderWhite":  ((0.492, 0.468, 0.384), 0.01, 0.690),
    "Teal":         ((0.020, 0.105, 0.112), 0.02, 0.630),
    "TubGreen":     ((0.021, 0.078, 0.063), 0.02, 0.660),
    "Rope":         ((0.280, 0.222, 0.137), 0.00, 0.810),
    "Line":         ((0.112, 0.139, 0.104), 0.00, 0.790),
    "WinchLine":    ((0.111, 0.128, 0.095), 0.00, 0.785),
    "TubCoil0":     ((0.309, 0.238, 0.148), 0.00, 0.810),
    "TubCoil1":     ((0.108, 0.137, 0.102), 0.00, 0.790),
    "TubCoil2":     ((0.238, 0.188, 0.109), 0.00, 0.820),
    "DeckCoil":     ((0.100, 0.132, 0.095), 0.00, 0.810),
    "Antifoul":     ((0.143, 0.026, 0.019), 0.08, 0.730),
    "Board":        ((0.402, 0.371, 0.277), 0.01, 0.744),
    "Tarp":         ((0.052, 0.123, 0.137), 0.00, 0.750),
    "Pole":         ((0.237, 0.174, 0.097), 0.00, 0.670),
    "Glove":        ((0.444, 0.206, 0.035), 0.00, 0.713),
    "Knife":        ((0.389, 0.413, 0.398), 0.86, 0.356),
    "KnifeGrip":    ((0.083, 0.115, 0.105), 0.00, 0.690),
    "GreenLens":    ((0.009, 0.095, 0.052), 0.22, 0.340),
    "RedLens":      ((0.187, 0.012, 0.008), 0.22, 0.340)
}


def material_for(key):
    is_pane = key in PANE_DATA
    base, metallic, roughness = (
        ((0.010, 0.019, 0.021), 0.15, 0.335)
        if is_pane else PALETTE[key]
    )

    mat = bpy.data.materials.new("DockBoatA_"+key)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1)
    tree = mat.node_tree
    tree.nodes.clear()
    links = tree.links
    index = [0]
    dependencies = {}

    def node(kind, label=""):
        n = tree.nodes.new(kind)
        i = index[0]
        index[0] += 1
        n.location = (-5400+(i//28)*215, 2400-(i % 28)*185)
        if label:
            n.label = label
        dependencies[n] = []
        return n

    def put(sock, value):
        if isinstance(value, (int, float, tuple, list)):
            sock.default_value = value
        else:
            links.new(value, sock)
            dependencies[sock.node].append(value.node)

    def op(which, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = which
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b):
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def div(a, b):
        return op("DIVIDE", a, b)

    def inv(a):
        return sub(1, a)

    def absolute(a):
        return op("ABSOLUTE", a)

    def minimum(a, b):
        return op("MINIMUM", a, b)

    def maximum(a, b):
        return op("MAXIMUM", a, b)

    def square(a):
        return mul(a, a)

    def length(a, b):
        return op("SQRT", add(square(a), square(b)))

    def sine(a):
        return op("SINE", a)

    def clamp01(a):
        return op("MULTIPLY", a, 1, True)

    def mix_scalar(f, a, b):
        return add(a, mul(f, sub(b, a)))

    def centered(a, gain=1.0):
        return mul(sub(a, 0.5), gain)

    def contrast(a, gain):
        return clamp01(add(0.5, centered(a, gain)))

    def mask(a, lo, hi):
        n = node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHERSTEP'
        n.clamp = True
        put(n.inputs["Value"], a)
        put(n.inputs["From Min"], lo)
        put(n.inputs["From Max"], hi)
        n.inputs["To Min"].default_value = 0
        n.inputs["To Max"].default_value = 1
        return n.outputs[0]

    def band(a, center, inner, outer):
        return inv(mask(absolute(sub(a, center)), inner, outer))

    def span(a, low, high, feather=0.025):
        return mul(mask(a, low-feather, low+feather),
                   inv(mask(a, high-feather, high+feather)))

    def reduce_fields(values, operation):
        work = list(values)
        if not work:
            return 0.0
        while len(work) > 1:
            work = [operation(work[i], work[i+1])
                    if i+1 < len(work) else work[i]
                    for i in range(0, len(work), 2)]
        return work[0]

    def near(a, values):
        return reduce_fields([absolute(sub(a, value)) for value in values],
                             minimum)

    def union(values):
        return reduce_fields(values, maximum)

    def closest(values):
        return reduce_fields(values, minimum)

    def ellipse(a, b, ca, cb, ra, rb, feather=0.18):
        rr = length(div(sub(a, ca), ra), div(sub(b, cb), rb))
        return inv(mask(rr, 1-feather, 1+feather))

    def rect_distance(a, b, cx, cy, w, h, r):
        dx = sub(absolute(sub(a, cx)), w/2-r)
        dy = sub(absolute(sub(b, cy)), h/2-r)
        outside = length(maximum(dx, 0), maximum(dy, 0))
        inside = minimum(maximum(dx, dy), 0)
        return sub(add(outside, inside), r)

    def contact(distance):
        # Physical coating-failure eligibility in metres.
        # Full contact through 60 mm and exactly zero beyond 250 mm.
        return inv(mask(distance, 0.060, 0.250))

    def joint(dx, dz):
        return contact(length(dx, dz))

    def vector_op(which, a, b):
        n = node("ShaderNodeVectorMath")
        n.operation = which
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def scaled(v, factors):
        return vector_op('MULTIPLY', v, factors)

    def shifted(v, offset):
        return vector_op('ADD', v, offset)

    def combine(a, b, c):
        n = node("ShaderNodeCombineXYZ")
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        put(n.inputs[2], c)
        return n.outputs[0]

    def noise_node(v, scale, detail=3.5, rough=0.62,
                   distortion=0, lacunarity=2.0, label=""):
        n = node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        if n.inputs.get("Lacunarity") is not None:
            n.inputs["Lacunarity"].default_value = lacunarity
        if hasattr(n, "normalize"):
            n.normalize = True
        return n

    def noise(v, scale, detail=3.5, rough=0.62, distortion=0,
              lacunarity=2.0, label=""):
        return noise_node(v, scale, detail, rough, distortion,
                          lacunarity, label).outputs["Fac"]

    def warp(v, scale, amplitude, detail=2.5, rough=0.62):
        w = noise_node(shifted(v, (3.714, -8.527, 4.169)),
                       scale, detail, rough, 0.13,
                       label="Independent domain warp").outputs["Color"]
        delta = vector_op("SUBTRACT", w, (0.5, 0.5, 0.5))
        delta = scaled(delta, (amplitude, amplitude, amplitude))
        return vector_op("ADD", v, delta)

    def blend(factor, a, b, mode='MIX'):
        n = node("ShaderNodeMixRGB")
        n.blend_type = mode
        put(n.inputs[0], factor)
        for i, value in ((1, a), (2, b)):
            if isinstance(value, tuple) and len(value) == 3:
                value = (*value, 1)
            put(n.inputs[i], value)
        return n.outputs[0]

    def shade(f):
        return tuple(min(1, c*f) for c in base)

    def ramp(fac, stops):
        n = node("ShaderNodeValToRGB")
        r = n.color_ramp
        r.interpolation = 'EASE'
        r.elements[0].position = stops[0][0]
        r.elements[0].color = (*stops[0][1], 1)
        r.elements[1].position = stops[-1][0]
        r.elements[1].color = (*stops[-1][1], 1)
        for p, c in stops[1:-1]:
            e = r.elements.new(p)
            e.color = (*c, 1)
        put(n.inputs[0], fac)
        return n.outputs[0]

    tc = node("ShaderNodeTexCoord", "Continuous metre coordinates")
    pos = tc.outputs["Object"]
    sep = node("ShaderNodeSeparateXYZ")
    put(sep.inputs[0], pos)
    x = sep.outputs[0]
    y = sub(sep.outputs[1], 0.210)
    z = sep.outputs[2]
    ay = absolute(y)

    geometry = node("ShaderNodeNewGeometry")
    normal = node("ShaderNodeSeparateXYZ")
    put(normal.inputs[0], geometry.outputs["Normal"])
    nx, ny, nz = normal.outputs[0], normal.outputs[1], normal.outputs[2]
    up = mask(nz, 0.18, 0.89)
    dock = inv(mask(y, -0.12, 0.12))
    vertical = inv(mask(absolute(nz), 0.35, 0.82))

    broad = noise(pos, 0.57, 4.5, 0.61, 0.28)
    mid = noise(pos, 4.8, 4.1, 0.64, 0.18)
    fine = noise(pos, 53.0, 3.8, 0.67, 0.11)
    grit = noise(pos, 187.0, 2.5, 0.66)
    streak = noise(scaled(pos, (13.7, 12.2, 0.77)),
                   2.35, 3.7, 0.66, 0.20)
    wash = noise(scaled(pos, (4.3, 4.7, 0.34)),
                 2.04, 4.3, 0.61, 0.14)

    color = ramp(broad, [
        (0.09, shade(0.78)), (0.39, shade(0.95)),
        (0.62, shade(1.04)), (0.93, shade(1.15))
    ])
    rough = add(roughness, centered(mid, 0.18))
    metal = metallic
    height = add(mul(fine, 0.67), mul(grit, 0.33))
    bump_distance = 0.0017
    bump_strength = 0.25

    # --------------------------------------------------------------------
    # Coating failure
    #
    # A physical contact field gates the low-frequency exposure field.
    # Broad exposure maxima produce groups of connected flakes.
    # The original warped five-octave field supplies their torn outlines.
    # --------------------------------------------------------------------

    def failure_field(p, proximity, importance, threshold):
        large = noise(shifted(p, (8.193, -2.571, 5.823)),
                      0.89, 0.85, 0.48, 0.08,
                      label="Exposure 1.12 m")
        small = noise(shifted(p, (-4.861, 7.214, 2.337)),
                      3.07, 0.55, 0.48, 0.04,
                      label="Exposure 0.33 m")
        place = add(mul(large, 0.69), mul(small, 0.31))
        place = add(place, mul(importance, 0.073))

        selected = mask(place, 0.604, 0.612)
        selected = mul(selected, proximity)
        concentrated = mask(place, 0.620, 0.704)
        place = contrast(place, 1.60)
        place = clamp01(add(place, mul(concentrated, 0.105)))

        warped = warp(p, 13.7, 0.073, 2.7, 0.64)
        shape_raw = noise(warped, 8.65, 4.0, 0.68, 0.0, 2.48,
                          "Five octaves from 116 mm to 3 mm")
        shape = contrast(shape_raw, 1.79)

        score = add(mul(place, 0.55), mul(shape, 0.45))
        score = sub(score, mul(inv(selected), 0.80))
        return score, mask(score, threshold-0.005, threshold+0.005)

    def corrosion(col, met, rough_in, hgt, contact_function,
                  allow=1.0, threshold=0.730, runoff=True):
        proximity, importance = contact_function(z)
        score, flake = failure_field(pos, proximity, importance, threshold)
        physical_gate = mul(allow, op("GREATER_THAN", proximity, 0.0001))
        flake = mul(physical_gate, flake)

        scale_noise = noise(shifted(pos, (6.337, 3.819, -8.717)),
                            37.4, 4.0, 0.73, 0.27,
                            label="Fractured oxide scale")
        oxide_fine = noise(shifted(pos, (-7.403, 4.521, 9.712)),
                           163.0, 2.0, 0.71, 0.18)
        oxide_value = add(mul(scale_noise, 0.71), mul(oxide_fine, 0.29))
        scale_col = ramp(oxide_value, [
            (0.13, (0.022, 0.013, 0.009)),
            (0.32, (0.036, 0.020, 0.012)),
            (0.45, (0.052, 0.028, 0.015)),
            (0.56, (0.072, 0.037, 0.018)),
            (0.68, (0.096, 0.048, 0.022)),
            (0.82, (0.125, 0.060, 0.025)),
            (0.94, (0.150, 0.074, 0.029))
        ])

        fringe_noise = noise(shifted(pos, (2.773, 5.489, -3.817)),
                             24.3, 2.7, 0.66, 0.12)
        fringe_present = mask(fringe_noise, 0.472, 0.536)
        fringe_width = mul(fringe_present,
                           add(0.006, mul(scale_noise, 0.022)))
        lower = sub(threshold, fringe_width)
        oxidized = mul(physical_gate, mask(score, sub(lower, 0.004),
                                           add(lower, 0.004)))
        fringe = mul(maximum(sub(oxidized, flake), 0), fringe_present)

        primer_width = add(0.009, mul(oxide_fine, 0.012))
        outer = sub(lower, primer_width)
        paint_loss = mul(physical_gate, mask(score, sub(outer, 0.0035),
                                             add(outer, 0.0035)))
        primer = maximum(sub(paint_loss, oxidized), 0)
        raised_outer = mul(physical_gate, mask(score, sub(outer, 0.009),
                                               sub(outer, 0.002)))
        lifted = maximum(sub(raised_outer, paint_loss), 0)

        if runoff:
            water_course = noise(
                scaled(shifted(pos, (6.471, -2.184, 11.167)),
                       (1.8, 1.8, 0.13)), 2.51, 2.6, 0.57, 0.10)
            rivulet_pos = combine(
                add(x, centered(water_course, 0.019)),
                add(sep.outputs[1], centered(wash, 0.014)), z)
            hair = noise(scaled(rivulet_pos, (1, 1, 0.010)),
                         103.0, 1.8, 0.60, 0.09,
                         label="Thin 3 to 15 mm rivulets")
            coarse_hair = noise(
                scaled(shifted(rivulet_pos, (2.46, -1.11, 0.91)),
                       (1, 1, 0.019)), 52.7, 1.3, 0.57, 0.06)
            water_threads = mask(add(mul(hair, 0.65),
                                     mul(coarse_hair, 0.35)),
                                 0.464, 0.634)
            lifetime = noise(
                scaled(shifted(pos, (-6.582, 4.696, 0)),
                       (1, 1, 0.025)), 7.23, 2.0, 0.58, 0.08)
            travel = add(0.1, mul(mask(lifetime, 0.26, 0.74), 0.6))

            sources = []
            for distance in (0.012, 0.034, 0.067, 0.111, 0.168,
                             0.239, 0.329, 0.437, 0.556, 0.673):
                above = shifted(pos, (0, 0, distance))
                close_above, importance_above = contact_function(
                    add(z, distance))
                _, source = failure_field(
                    above, close_above, importance_above, threshold)
                fade = inv(mask(div(distance, travel), 0.06, 1.0))
                sources.append(mul(source, fade))

            source_mask = union(sources)
            run = mul(mul(source_mask, water_threads),
                      mul(vertical, allow))
            run_strength = add(0.15, mul(mask(wash, 0.26, 0.74), 0.30))
            run_col = blend(scale_noise, (0.101, 0.034, 0.012),
                            (0.237, 0.092, 0.027))
            col = blend(mul(run, run_strength), col, run_col)
            rough_in = add(rough_in, mul(run, 0.023))

        primer_col = blend(scale_noise, (0.342, 0.319, 0.257),
                           (0.536, 0.503, 0.395))
        fringe_col = blend(oxide_fine, (0.198, 0.042, 0.006),
                           (0.456, 0.116, 0.012))

        col = blend(primer, col, primer_col)
        col = blend(oxidized, col, scale_col)
        col = blend(mul(fringe, 0.98), col, fringe_col)
        col = blend(mul(lifted, 0.12), col, shade(1.13))

        met = mix_scalar(paint_loss, met, 0.080)
        rough_in = mix_scalar(primer, rough_in, 0.705)
        rough_in = mix_scalar(oxidized, rough_in,
                              add(0.747, mul(oxide_fine, 0.143)))

        hgt = add(hgt, mul(lifted, 0.85))
        hgt = add(hgt, mul(primer, 0.18))
        hgt = sub(hgt, mul(oxidized, 0.57))
        hgt = add(hgt, mul(oxidized, centered(scale_noise, 0.82)))
        hgt = add(hgt, mul(oxidized, centered(oxide_fine, 0.45)))
        return col, met, rough_in, hgt

    def tears(a, b, sources):
        drift = add(centered(wash, 0.023), centered(streak, 0.007))
        fields = []
        for ca, cb, extent, width, lean in sources:
            down = sub(cb, b)
            t = clamp01(div(down, extent))
            center = add(ca, add(drift, mul(t, lean)))
            dx = absolute(sub(a, center))
            taper = mul(width, sub(1.0, mul(t, 0.64)))
            narrow = inv(mask(dx, mul(taper, 0.20), taper))
            wide = inv(mask(dx, mul(taper, 0.48), mul(taper, 2.75)))
            run = add(mul(narrow, 0.79), mul(wide, 0.21))
            fade = mul(mask(down, -0.010, 0.022),
                       inv(mask(down, extent*0.18, extent)))
            fields.append(mul(run, fade))
        continuity = add(0.67, mul(streak, 0.53))
        return mul(union(fields), continuity)

    def apply_tears(col, field, strength=1.0):
        stain = blend(wash, (0.104, 0.032, 0.009),
                      (0.271, 0.091, 0.022))
        return blend(mul(field, strength), col, stain)

    def antifouling():
        p = warp(shifted(pos, (-3.771, 6.189, -2.531)),
                 2.42, 0.177, 3.1, 0.64)
        age = noise(p, 0.88, 3.7, 0.65, 0.23)
        wear = noise(scaled(p, (0.83, 1.41, 2.36)),
                     1.72, 4.3, 0.68, 0.36)
        drag = noise(scaled(p, (0.55, 1.64, 6.7)),
                     2.23, 3.4, 0.65, 0.13)
        coat = ramp(age, [
            (0.09, (0.084, 0.017, 0.013)),
            (0.31, (0.117, 0.022, 0.017)),
            (0.51, (0.154, 0.029, 0.022)),
            (0.72, (0.193, 0.042, 0.030)),
            (0.91, (0.213, 0.056, 0.040))
        ])
        layer = add(add(mul(wear, 0.52), mul(drag, 0.28)),
                    add(mul(fine, 0.12), mul(age, 0.08)))
        old = mask(layer, 0.502, 0.552)
        oldest = mask(layer, 0.565, 0.598)
        old_color = blend(drag, (0.058, 0.012, 0.010),
                          (0.112, 0.025, 0.017))
        coat = blend(mul(old, 0.88), coat, old_color)
        coat = blend(mul(oldest, 0.83), coat, (0.044, 0.012, 0.010))
        polishing = mul(mask(drag, 0.560, 0.690),
                        mask(wear, 0.41, 0.67))
        return blend(mul(polishing, 0.24), coat, (0.166, 0.049, 0.031))

    # --------------------------------------------------------------------
    # White house paint
    # --------------------------------------------------------------------

    if key == "House":
        color = ramp(broad, [
            (0.10, (0.533, 0.548, 0.505)),
            (0.44, (0.621, 0.634, 0.586)),
            (0.72, (0.674, 0.686, 0.638)),
            (0.94, (0.708, 0.716, 0.670))
        ])
        side = mask(absolute(ny), 0.42, 0.91)
        plain = mul(side, mul(span(x, 1.644, 4.485, 0.060),
                              span(z, 2.775, 3.048, 0.028)))
        allow = mul(vertical, inv(plain))

        lower_sills = inv(mask(near(x, (0.676, 1.811, 2.946,
                                        4.081, 5.015)), 0.285, 0.433))
        upper_sills = inv(mask(near(x, (1.945, 2.915, 3.887, 4.820)),
                               0.360, 0.511))
        lower_sills = mix_scalar(side, 0.21, lower_sills)
        upper_sills = mix_scalar(side, 0.94, upper_sills)

        side_corner = inv(mask(near(x, (-1.106, 0.423, 5.366, 5.529)),
                               0.019, 0.204))
        end_corner = inv(mask(near(ay, (1.564, 1.819)), 0.017, 0.181))
        corner = mix_scalar(side, end_corner, side_corner)
        rail_contact = mul(side, span(x, 0.572, 4.816, 0.068))

        rain = noise(scaled(shifted(pos, (9.331, -5.258, 1.553)),
                            (6.6, 6.4, 0.28)), 2.73, 3.8, 0.60, 0.17)
        chalk = noise(scaled(shifted(pos, (-3.184, 2.776, 5.384)),
                             (4.1, 4.7, 0.52)), 3.56, 3.1, 0.62, 0.14)
        ambient_dirt = mul(mask(wash, 0.30, 0.74), 0.112)
        color = blend(ambient_dirt, color, (0.303, 0.302, 0.240))

        below_lower = mul(lower_sills, mul(
            inv(mask(z, 1.823, 1.854)), mask(z, 1.357, 1.813)))
        below_upper = mul(upper_sills, mul(
            inv(mask(z, 3.263, 3.284)), mask(z, 2.842, 3.258)))
        below_rail = mul(rail_contact, mul(
            inv(mask(z, 3.103, 3.138)), mask(z, 2.825, 3.082)))
        under_brow = mul(inv(mask(z, 4.337, 4.382)),
                         mask(z, 4.174, 4.337))
        lower_brow = mul(inv(mask(z, 2.483, 2.524)),
                         mask(z, 2.282, 2.491))
        feet = inv(mask(near(z, (0.733, 2.638)), 0.012, 0.145))
        sheltered = union([
            mul(below_lower, 0.78), mul(below_upper, 0.92),
            mul(below_rail, 0.78), mul(corner, 0.55),
            mul(under_brow, 0.76), mul(lower_brow, 0.60),
            mul(feet, 0.88)
        ])

        dirt = mul(mul(sheltered, allow),
                   add(0.36, mul(mask(rain, 0.28, 0.68), 0.64)))
        color = blend(mul(dirt, 0.335), color, (0.241, 0.230, 0.159))

        chalk_paths = mul(allow, mask(chalk, 0.434, 0.673))
        chalk_paths = mul(chalk_paths, add(0.34, mul(sheltered, 0.66)))
        color = blend(mul(chalk_paths, 0.166), color,
                      (0.756, 0.745, 0.665))

        dirty_sill = union([
            mul(lower_sills, band(z, 1.823, 0.006, 0.049)),
            mul(upper_sills, band(z, 3.261, 0.007, 0.052)),
            mul(rail_contact, band(z, 3.086, 0.006, 0.039))
        ])
        color = blend(mul(mul(dirty_sill, allow), 0.165),
                      color, (0.217, 0.207, 0.154))
        rough = add(rough, mul(dirt, 0.065))
        rough = add(rough, mul(chalk_paths, 0.049))

        # The source points correspond to the lower corners of the actual
        # window gaskets, door thresholds, hinges and rail attachments.
        lc = near(x, tuple(c+s*0.309
                           for c in (0.676, 1.811, 2.946, 4.081)
                           for s in (-1, 1))+(4.793, 5.237))
        uc = near(x, tuple(c+s*0.382
                           for c in (1.945, 2.915, 3.887, 4.820)
                           for s in (-1, 1)))
        front_c = near(y, tuple(c+s*0.287
                                 for c in (-1.082, -0.362, 0.362, 1.082)
                                 for s in (-1, 1)))
        aft_c = near(y, tuple(c+s*0.363
                               for c in (-1.007, 0, 1.007)
                               for s in (-1, 1)))
        upper_end_c = mix_scalar(mask(x, 1.0, 4.5), aft_c, front_c)
        upper_dx = mix_scalar(side, upper_end_c, uc)
        low_door_dx = mix_scalar(
            side, absolute(sub(ay, 0.365)), near(x, (-0.855, -0.135)))
        bridge_door_dx = near(x, (0.649, 1.375))
        bracket_dx = near(x, (0.631, 2.797, 4.724))
        low_corner_dx = mix_scalar(
            side, absolute(sub(ay, 1.705)), near(x, (-1.104, 5.490)))
        high_corner_dx = mix_scalar(
            side, absolute(sub(ay, 1.555)), near(x, (0.421, 5.402)))
        on_house = inv(mask(z, 4.474, 4.550))

        def house_contacts(zz):
            lower_window = mul(side, joint(lc, sub(zz, 1.835)))
            upper_window = joint(upper_dx, sub(zz, 3.269))
            low_door = joint(low_door_dx, sub(zz, 0.733))
            bridge_door = mul(side, joint(bridge_door_dx, sub(zz, 2.670)))
            low_hinge = joint(low_door_dx, near(zz, (1.061, 2.064)))
            high_hinge = mul(side, joint(
                bridge_door_dx, near(zz, (2.966, 3.881))))
            brackets = mul(side, joint(bracket_dx, sub(zz, 3.108)))
            drip_low = joint(low_corner_dx, sub(zz, 2.487))
            drip_high = joint(high_corner_dx, sub(zz, 4.349))
            lower_base = mul(contact(absolute(sub(zz, 0.733))),
                             inv(mask(low_corner_dx, 0.11, 0.40)))
            upper_base = mul(contact(absolute(sub(zz, 2.638))),
                             inv(mask(high_corner_dx, 0.11, 0.40)))
            eligible = union([
                lower_window, upper_window, low_door, bridge_door,
                low_hinge, high_hinge, brackets, drip_low, drip_high,
                lower_base, upper_base
            ])
            importance = union([
                mul(lower_window, 0.65), mul(upper_window, 0.73),
                low_door, bridge_door, mul(low_hinge, 0.83),
                mul(high_hinge, 0.83), mul(brackets, 0.79),
                mul(drip_low, 0.84), mul(drip_high, 0.88),
                mul(lower_base, 0.40), mul(upper_base, 0.40)
            ])
            return eligible, importance

        color, metal, rough, height = corrosion(
            color, metal, rough, height, house_contacts,
            mul(allow, on_house), threshold=0.752, runoff=True)
        color = blend(mul(plain, 0.76), color,
                      (0.644, 0.654, 0.606))
        height = mul(height, sub(1, mul(plain, 0.76)))
        bump_distance = 0.0023
        bump_strength = 0.34

    # --------------------------------------------------------------------
    # Fog-grey hull, welded plating and stern
    # --------------------------------------------------------------------

    elif key == "Hull":
        color = ramp(broad, [
            (0.07, (0.195, 0.222, 0.228)),
            (0.38, (0.231, 0.260, 0.265)),
            (0.65, (0.261, 0.292, 0.296)),
            (0.94, (0.289, 0.314, 0.315))
        ])
        side = mask(absolute(ny), 0.13, 0.67)
        stern = mul(inv(mask(x, -9.320, -8.630)),
                    mask(mul(nx, -1), 0.30, 0.83))
        quarter = mul(inv(mask(x, -8.960, -7.754)), side)
        name_bow = mul(span(x, 6.818, 8.623, 0.105),
                       span(z, 1.438, 2.039, 0.080))
        name_stern = mul(inv(mask(x, -9.545, -9.348)),
                         mul(band(y, 0, 1.325, 1.455),
                             span(z, 0.824, 1.391, 0.048)))
        plain = maximum(name_bow, name_stern)
        active = inv(plain)
        exposed = mul(active, side)
        aft_exposed = mul(active, stern)

        # Hand-rolled repairs.
        roller = noise(scaled(pos, (8.4, 7.3, 1.1)), 4.4, 3.4, 0.61, 0.12)
        roller_edge_a = noise(scaled(
            shifted(pos, (4.409, -5.512, 1.743)), (0.71, 1.3, 3.15)),
            2.17, 3.4, 0.64, 0.33)
        roller_edge_b = noise(scaled(
            shifted(pos, (-2.233, 8.316, 5.419)), (2.52, 1.3, 0.58)),
            2.31, 3.3, 0.61, 0.29)
        roll_x = add(x, add(centered(roller_edge_a, 0.174),
                            centered(fine, 0.028)))
        roll_z = add(z, add(centered(roller_edge_b, 0.123),
                            centered(roller, 0.036)))

        for cx, cz, w, h, which, tint in (
            (-2.488, 1.065, 1.242, 0.388, 1, (0.183, 0.218, 0.227)),
            (1.259, 0.873, 1.573, 0.448, 1, (0.304, 0.333, 0.330)),
            (-5.683, 1.129, 1.601, 0.363, 0, (0.290, 0.318, 0.314)),
            (3.682, 1.093, 1.158, 0.421, 0, (0.194, 0.223, 0.231))
        ):
            dist = rect_distance(roll_x, roll_z, cx, cz, w, h, 0.023)
            patch = mul(inv(mask(dist, -0.009, 0.014)),
                        dock if which else inv(dock))
            patch = mul(patch, exposed)
            tint2 = tuple(v*1.055 for v in tint)
            coat = blend(roller, tint, tint2)
            color = blend(mul(patch, 0.445), color, coat)
            rough = mix_scalar(patch, rough, 0.608)

        side_welds = (-8.865, -6.281, -3.681, -1.065, 1.720, 4.780, 7.170)
        plate_x = near(x, side_welds)
        plate_z = near(z, (0.288, 1.087))
        horizontal = inv(mask(plate_z, 0.0018, 0.0115))
        vertical_bead = inv(mask(plate_x, 0.0016, 0.0098))
        bead = mul(maximum(horizontal, vertical_bead), exposed)
        shoulder = mul(inv(mask(minimum(plate_z, plate_x), 0.008, 0.024)),
                       exposed)

        # Continuous welded plate returns across the transom.
        stern_weld_y = near(y, (-1.855, -1.169, 0.743, 1.836))
        stern_weld_z = near(z, (0.288, 0.718, 1.087))
        stern_weld_dist = minimum(stern_weld_y, stern_weld_z)
        aft_bead = mul(aft_exposed, inv(mask(stern_weld_dist, 0.002, 0.012)))
        aft_shoulder = mul(aft_exposed, inv(mask(stern_weld_dist, 0.008, 0.026)))
        bead = maximum(bead, aft_bead)
        shoulder = maximum(shoulder, aft_shoulder)
        color = blend(mul(shoulder, 0.075), color, (0.142, 0.158, 0.160))
        color = blend(mul(bead, 0.125), color, (0.307, 0.330, 0.323))

        frame_dist = near(x, (-9.02, -7.61, -6.28, -4.97, -3.68,
                              -2.37, -1.065, 0.27, 1.72, 3.30,
                              4.78, 6.04, 7.17, 8.19))
        dish = mask(frame_dist, 0.027, 0.570)
        plate_shape = mul(mask(z, 0.024, 0.423), inv(mask(z, 1.08, 1.67)))
        dent = mul(mul(dish, plate_shape),
                   mul(exposed, add(0.42, mul(broad, 0.80))))
        color = blend(mul(dent, 0.073), color, (0.113, 0.141, 0.144))

        after = maximum(sub(-3.1, x), 0)
        fore = maximum(add(x, 1.52), 0)
        cap_z = add(1.416, add(mul(square(fore), 0.0106),
                                mul(square(after), 0.0032)))

        # Existing long runs from the freeing ports.
        drift = add(centered(streak, 0.032), centered(wash, 0.051))
        rx = add(x, drift)
        port_dx = near(rx, tuple(p+dx for p in PORTS
                                 for dx in (-0.171, 0.169)))
        port_z = add(0.665, mul(square(after), 0.0024))
        from_port = sub(port_z, z)
        port_runs = mul(inv(mask(port_dx, 0.006, 0.053)),
                        mul(mask(from_port, -0.028, 0.04),
                            inv(mask(from_port, 0.201, 0.723))))
        port_runs = mul(port_runs, mask(add(mul(streak, 0.60),
                                            mul(wash, 0.40)), 0.27, 0.65))
        color = apply_tears(color, mul(port_runs, exposed), 0.82)

        fitting_runs = tears(x, z, [
            (-8.474, 1.467, 0.833, 0.023, 0.022),
            (-8.137, 1.447, 0.534, 0.014, -0.016),
            (-7.162, 1.410, 0.713, 0.025, 0.026),
            (-6.134, 1.393, 0.623, 0.014, -0.008),
            (-5.127, 1.384, 1.071, 0.025, 0.026),
            (-5.071, 1.380, 0.592, 0.012, 0.014),
            (-4.123, 1.354, 0.756, 0.019, -0.015),
            (-2.033, 1.369, 0.810, 0.024, 0.013),
            (-0.913, 1.391, 0.730, 0.012, -0.010),
            (2.943, 1.582, 0.846, 0.016, 0.024),
            (4.487, 1.783, 0.581, 0.020, -0.021),
            (6.416, 2.045, 1.291, 0.033, -0.032),
            (6.467, 2.037, 0.784, 0.015, 0.017),
            (9.282, 2.573, 1.069, 0.029, -0.058)
        ])
        color = apply_tears(color, mul(fitting_runs, exposed), 0.72)

        stern_runs = tears(y, z, [
            (-1.808, 0.781, 0.579, 0.023, -0.023),
            (-1.753, 0.774, 0.342, 0.012, 0.020),
            (-1.500, 0.778, 0.652, 0.019, 0.035),
            (1.494, 0.774, 0.491, 0.014, -0.021),
            (1.782, 0.775, 0.620, 0.027, -0.019),
            (1.809, 0.778, 0.363, 0.011, 0.029),
            (-1.767, 1.527, 0.573, 0.020, 0.018),
            (1.752, 1.519, 0.458, 0.014, -0.021)
        ])
        color = apply_tears(color, mul(stern_runs, aft_exposed), 0.77)

        # Physical origins of coating failure.
        posts = (-8.478, -8.128, -7.163, -6.130, -5.099, -4.141,
                 -2.145, -2.031, -0.920, 2.930, 4.484, 6.415,
                 6.780, 8.500, 9.330)
        post_dx = near(x, posts)
        port_center_dx = near(x, PORTS)
        port_corner_dx = near(x, tuple(p+dx for p in PORTS
                                         for dx in (-0.178, 0.178)))
        transom_port_dx = near(y, (-1.814, -1.486, 1.486, 1.814))
        transom_foot_dx = near(y, (-1.757, 1.757))
        chock_dx = near(x, (6.292, 6.537))
        stem_dx = absolute(sub(x, 9.367))
        lower_guard_x = span(x, -8.905, 4.205, 0.052)
        weld_length = mul(side, span(x, -9.470, 8.665, 0.090))
        port_bottom_z = add(0.647, mul(square(after), 0.0017))

        def hull_contacts(zz):
            seam = mul(weld_length,
                       contact(minimum(plate_x, near(zz, (0.288, 1.087)))))
            aft_seam = mul(stern, contact(minimum(
                stern_weld_y, near(zz, (0.288, 0.718, 1.087)))))
            cap_distance = absolute(sub(zz, sub(cap_z, 0.059)))
            cap_edge = mul(side, contact(cap_distance))
            feet = mul(side, joint(post_dx, cap_distance))
            port_corner = mul(side, joint(
                port_corner_dx, sub(zz, port_bottom_z)))
            port_sill = mul(side, joint(
                maximum(sub(port_center_dx, 0.178), 0),
                sub(zz, port_bottom_z)))
            guard = mul(mul(side, lower_guard_x), contact(
                absolute(sub(zz, sub(port_bottom_z, 0.113)))))
            hawse = mul(side, joint(chock_dx, sub(zz, 2.034)))
            pocket = mul(inv(mask(ay, 0.245, 0.487)),
                         joint(stem_dx, near(zz, (2.079, 2.529))))
            aft_port = mul(stern, joint(transom_port_dx, sub(zz, 0.773)))
            aft_feet = mul(stern, joint(transom_foot_dx, sub(zz, 1.519)))
            eligible = union([seam, aft_seam, cap_edge, feet, port_corner,
                              port_sill, guard, hawse, pocket, aft_port, aft_feet])
            importance = union([
                mul(seam, 0.22), mul(aft_seam, 0.38),
                mul(cap_edge, 0.26), feet, port_corner,
                mul(port_sill, 0.66), mul(guard, 0.35),
                hawse, pocket, aft_port, mul(aft_feet, 0.91)
            ])
            return eligible, importance

        rust_allow = mul(active, mul(maximum(side, stern),
                                     mask(z, 0.091, 0.258)))
        color, metal, rough, height = corrosion(
            color, metal, rough, height, hull_contacts,
            rust_allow, threshold=0.731, runoff=True)

        # Fender transfer consists of overlapping longitudinal strokes.
        # A lightly used white fender at X 2.93 retains almost clean plating.
        lateral_drift = noise(scaled(
            shifted(pos, (7.913, 4.791, -1.242)), (0.47, 1.58, 2.61)),
            1.57, 2.6, 0.57, 0.13)
        rubbed_z = add(z, add(centered(lateral_drift, 0.053),
                              centered(mid, 0.009)))
        pressure = noise(scaled(
            shifted(pos, (-1.095, 3.685, 7.113)), (0.94, 1.57, 4.3)),
            2.19, 3.4, 0.61, 0.16)
        variable_x = add(x, centered(pressure, 0.187))
        contacts = []
        for cx, cz, half_length, half_height, lean, strength in (
            (-7.100, 0.924, 0.846, 0.415, 0.056, 0.97),
            (-4.780, 0.453, 0.689, 0.242, -0.036, 0.73),
            (-0.920, 0.462, 0.824, 0.252, 0.048, 0.91),
            (2.930, 0.524, 0.557, 0.212, -0.028, 0.052),
            (6.227, 1.241, 0.777, 0.415, 0.106, 0.81)
        ):
            along = sub(variable_x, cx)
            axis_z = add(cz, mul(along, lean))
            length_mask = inv(mask(absolute(along),
                                   half_length*0.31, half_length*1.19))
            cross_mask = inv(mask(absolute(sub(rubbed_z, axis_z)),
                                  half_height*0.21, half_height))
            contacts.append(mul(strength, mul(length_mask, cross_mask)))

        rub = mul(union(contacts), mul(dock, exposed))
        rub_p = combine(x, y, rubbed_z)
        strokes_a = noise(scaled(
            shifted(rub_p, (0.38, -1.76, 3.74)), (1.18, 2.2, 49.0)),
            2.20, 2.6, 0.57, 0.055,
            label="Dragged rubber fine streaks")
        strokes_b = noise(scaled(
            shifted(rub_p, (-5.52, 3.75, -2.41)), (0.79, 1.9, 21.8)),
            2.57, 2.7, 0.62, 0.085,
            label="Dragged rubber broken passes")
        strokes_c = noise(scaled(
            shifted(rub_p, (2.81, -1.25, 6.83)), (0.65, 1.6, 8.2)),
            2.02, 2.9, 0.59, 0.10)
        long_breaks = noise(scaled(
            shifted(pos, (3.773, -5.393, 6.332)), (1.37, 2.11, 5.73)),
            1.72, 3.2, 0.61, 0.12)

        pass_a = mask(strokes_a, 0.502, 0.665)
        pass_b = mask(strokes_b, 0.455, 0.628)
        pass_c = mask(strokes_c, 0.430, 0.660)
        broken_pass = add(0.17, mul(mask(long_breaks, 0.324, 0.621), 0.83))
        transfer = add(mul(pass_a, 0.47),
                       add(mul(pass_b, 0.39), mul(pass_c, 0.14)))
        dense = mul(rub, mul(transfer, broken_pass))
        rubber_col = blend(strokes_b, (0.018, 0.022, 0.020),
                           (0.070, 0.075, 0.068))
        color = blend(mul(dense, 0.93), color, rubber_col)
        color = blend(mul(mul(rub, pass_c), 0.115),
                      color, (0.098, 0.109, 0.101))

        # Old dock rubbing between the current fender positions.
        lane_fields = []
        for lo, hi, center, half_width, lean, strength in (
            (-7.546, -4.952, 0.911, 0.198, -0.018, 0.61),
            (-4.693, -1.504, 0.405, 0.142, 0.023, 0.47),
            (-1.556, 1.813, 0.463, 0.169, 0.011, 0.50),
            (3.603, 5.869, 0.858, 0.201, 0.045, 0.39)
        ):
            centerline = add(center, mul(sub(x, (lo+hi)/2), lean))
            lane_fields.append(mul(
                mul(span(variable_x, lo, hi, 0.223),
                    band(rubbed_z, centerline, half_width*0.20, half_width)),
                strength))
        broad_rub = mul(union(lane_fields), exposed)
        broad_rub = mul(broad_rub, add(0.47, mul(dock, 0.53)))
        old_transfer = mul(broad_rub, mul(broken_pass,
                           add(mul(pass_b, 0.61), mul(pass_a, 0.39))))
        color = blend(mul(old_transfer, 0.77), color, (0.061, 0.072, 0.067))

        scratches = mul(maximum(rub, broad_rub),
                        mul(mask(strokes_a, 0.631, 0.724),
                            mask(pressure, 0.407, 0.628)))
        color = blend(mul(scratches, 0.69), color, (0.075, 0.080, 0.072))

        dragged = add(z, centered(lateral_drift, 0.038))
        scars = []
        for lo, hi, zz, r in (
            (-8.108, -7.319, 0.945, 0.006),
            (-7.773, -6.652, 1.039, 0.010),
            (-7.608, -6.833, 0.998, 0.005),
            (-6.834, -5.163, 0.960, 0.009),
            (-6.472, -5.599, 0.927, 0.004),
            (-5.260, -4.628, 0.524, 0.010),
            (-5.015, -4.288, 0.487, 0.005),
            (-4.311, -2.825, 0.447, 0.008),
            (-3.515, -1.634, 0.391, 0.005),
            (-1.546, -0.638, 0.565, 0.006),
            (-1.285, -0.161, 0.477, 0.008),
            (-0.288, 1.386, 0.471, 0.006),
            (0.628, 2.214, 0.493, 0.004),
            (3.686, 5.526, 0.890, 0.008),
            (5.618, 6.613, 1.131, 0.007),
            (5.867, 6.531, 1.275, 0.005)
        ):
            scars.append(mul(span(x, lo, hi, 0.132),
                             band(dragged, zz, r*0.18, r)))
        scar = mul(union(scars), mul(exposed, mask(mid, 0.19, 0.55)))
        color = blend(mul(scar, 0.49), color, (0.371, 0.380, 0.339))
        rough = sub(rough, add(mul(dense, 0.071), mul(old_transfer, 0.048)))
        rough = add(rough, mul(scratches, 0.051))

        # Aft plating picks up discoloured wash above the waterline.
        aft_zone = mul(active, maximum(stern, quarter))
        aft_dirt = noise(scaled(shifted(pos, (-5.71, 3.72, 2.18)),
                                (2.3, 2.7, 1.27)),
                         3.5, 4.1, 0.63, 0.23)
        dirty_height = add(0.367, centered(aft_dirt, 0.239))
        lower_dirt = mul(aft_zone, mul(mask(z, -0.018, 0.051),
                         inv(mask(z, 0.063, dirty_height))))
        water_grime = mul(lower_dirt,
                          add(0.44, mul(mask(wash, 0.29, 0.67), 0.56)))
        color = blend(mul(water_grime, 0.48), color, (0.081, 0.085, 0.057))
        dirty_wash = mul(aft_zone, mul(
            mask(streak, 0.451, 0.670),
            span(z, 0.134, 0.743, 0.104)))
        color = blend(mul(dirty_wash, 0.157), color, (0.109, 0.116, 0.094))

        stern_drift = noise(scaled(shifted(pos, (6.2, -2.1, 3.3)),
                                  (1.3, 1.15, 3.61)),
                           2.1, 2.2, 0.57, 0.05)
        stern_z = add(z, centered(stern_drift, 0.045))
        aft_tracks = []
        for lo, hi, level, lean, width in (
            (-1.910, -0.731, 0.578, 0.040, 0.012),
            (-1.806, -1.021, 0.542, 0.035, 0.006),
            (-1.598, -0.489, 0.408, -0.019, 0.009),
            (-0.465, 0.673, 0.329, 0.029, 0.005),
            (0.277, 1.771, 0.617, -0.027, 0.010),
            (0.962, 1.883, 0.659, -0.035, 0.006),
            (1.473, 1.929, 1.193, 0.080, 0.011),
            (-1.921, -1.492, 1.041, -0.032, 0.007)
        ):
            line_z = add(level, mul(sub(y, (lo+hi)/2), lean))
            aft_tracks.append(mul(span(y, lo, hi, 0.063),
                                  band(stern_z, line_z, width*0.20, width)))
        aft_scrape = mul(aft_exposed, mul(union(aft_tracks),
                         mask(aft_dirt, 0.239, 0.539)))

        quarter_marks = []
        for lo, hi, level, width in (
            (-9.498, -8.509, 0.528, 0.014),
            (-9.352, -8.262, 0.574, 0.007),
            (-9.142, -8.097, 0.918, 0.008),
            (-9.475, -8.810, 1.051, 0.010),
            (-9.074, -7.834, 0.356, 0.005)
        ):
            quarter_marks.append(mul(span(x, lo, hi, 0.084),
                                      band(dragged, level, 0.001, width)))
        quarter_scrape = mul(mul(quarter, active),
                             mul(union(quarter_marks), broken_pass))
        aft_scrape = maximum(aft_scrape, quarter_scrape)
        aft_rubber = noise(scaled(combine(x, y, stern_z),
                                  (1.2, 1.3, 35.8)),
                           2.3, 2.7, 0.60, 0.08)
        aft_rub = mul(aft_zone, mul(span(z, 0.301, 0.712, 0.102),
                      mul(mask(aft_rubber, 0.527, 0.708),
                          mask(aft_dirt, 0.413, 0.666))))
        color = blend(mul(aft_rub, 0.36), color, (0.056, 0.064, 0.057))
        color = blend(mul(aft_scrape, 0.69), color,
                      blend(fine, (0.132, 0.147, 0.135),
                            (0.412, 0.423, 0.382)))
        metal = mix_scalar(mul(aft_scrape, 0.64), metal, 0.71)
        rough = sub(rough, mul(aft_scrape, 0.089))

        # Anchor chafe and descending bare-steel scratches.
        anchor_zone = mul(span(x, 8.789, 9.614, 0.096),
                          span(z, 0.842, 2.677, 0.154))
        anchor_zone = mul(anchor_zone, inv(mask(ay, 0.105, 0.549)))
        anchor_zone = mul(anchor_zone, active)
        anchor_p = warp(shifted(pos, (7.227, 4.139, -3.605)),
                        4.17, 0.092, 2.8, 0.61)
        scraped = noise(scaled(anchor_p, (1.2, 2.5, 0.84)),
                        5.11, 3.6, 0.63, 0.21)
        chafe = mul(anchor_zone, mask(scraped, 0.327, 0.653))
        color = blend(mul(chafe, 0.71), color, (0.113, 0.129, 0.126))

        anchor_y = add(ay, centered(wash, 0.023))
        anchor_tracks = []
        for start, end, center, slope, width in (
            (2.437, 1.284, 0.087, 0.064, 0.007),
            (2.257, 1.596, 0.151, 0.032, 0.011),
            (2.164, 1.011, 0.224, -0.057, 0.006),
            (2.088, 1.492, 0.286, -0.036, 0.009),
            (2.553, 1.839, 0.045, 0.027, 0.004)
        ):
            path = add(center, mul(sub(start, z), slope))
            anchor_tracks.append(mul(
                band(anchor_y, path, width*0.28, width),
                span(z, end, start, 0.077)))
        track = mul(union(anchor_tracks), anchor_zone)
        track = mul(track, mask(mid, 0.27, 0.53))
        bright = maximum(track, mul(chafe, mask(scraped, 0.587, 0.714)))
        exposed_steel = blend(fine, (0.232, 0.251, 0.244),
                              (0.456, 0.473, 0.451))
        color = blend(bright, color, exposed_steel)
        metal = mix_scalar(bright, metal, 0.83)
        rough = mix_scalar(bright, rough, 0.428)

        # Straight painted antifouling boundary.
        painted_edge = mask(z, -0.058, -0.053)
        color = blend(painted_edge, antifouling(), color)
        rough = mix_scalar(painted_edge, add(0.736, centered(mid, 0.13)),
                           rough)
        metal = mix_scalar(painted_edge, 0.074, metal)
        wet = inv(mask(z, 0.025, 0.440))
        rough = sub(rough, mul(wet, 0.135))

        variation = add(centered(mid, 0.026), centered(fine, 0.014))
        fringe_z = add(z, variation)
        density = noise(scaled(
            shifted(pos, (-7.291, 5.793, 0.671)), (1.76, 1.61, 0.42)),
            2.65, 3.8, 0.64, 0.36)
        broken = mask(add(mul(density, 0.77), mul(fine, 0.23)),
                      0.477, 0.589)
        fringe = mul(band(fringe_z, -0.026, 0.003, 0.016), broken)

        kelp = noise(scaled(pos, (24.7, 21.5, 0.93)),
                     2.75, 3.1, 0.65, 0.39)
        hang_length = add(0.035, mul(mask(density, 0.46, 0.75), 0.186))
        hanging = mul(mask(kelp, 0.571, 0.687),
                      mul(mask(density, 0.510, 0.646),
                          mul(inv(mask(z, -0.033, -0.014)),
                              mask(add(z, hang_length), -0.014, 0.032))))
        weed = maximum(fringe, hanging)
        algae = ramp(add(mul(mid, 0.61), mul(fine, 0.39)), [
            (0.09, (0.007, 0.014, 0.006)),
            (0.42, (0.018, 0.038, 0.013)),
            (0.64, (0.051, 0.077, 0.022)),
            (0.88, (0.094, 0.112, 0.030))
        ])
        color = blend(mul(weed, 0.91), color, algae)

        scum = mul(band(add(z, mul(variation, 0.44)), 0.026, 0.010, 0.041),
                   add(0.43, mul(wash, 0.62)))
        color = blend(mul(scum, 0.76), color, (0.097, 0.052, 0.019))
        salt = mul(band(add(z, mul(variation, 0.31)), 0.077, 0.005, 0.029),
                   mask(fine, 0.37, 0.69))
        color = blend(mul(salt, 0.20), color, (0.465, 0.456, 0.381))

        clusters = union([
            ellipse(x, z, -8.010, -0.058, 0.260, 0.089),
            ellipse(x, z, -5.181, -0.027, 0.186, 0.063),
            ellipse(x, z, -2.685, -0.084, 0.333, 0.103),
            ellipse(x, z, 1.786, -0.040, 0.217, 0.078),
            ellipse(x, z, 5.753, -0.071, 0.274, 0.084)
        ])
        clusters = mul(clusters, mask(mid, 0.353, 0.613))
        vor = node("ShaderNodeTexVoronoi", "Small shell colonies")
        vor.voronoi_dimensions = '3D'
        vor.feature = 'F1'
        put(vor.inputs["Vector"], pos)
        vor.inputs["Scale"].default_value = 55
        vd = vor.outputs["Distance"]
        shells = mul(clusters, inv(mask(vd, 0.249, 0.391)))
        shell_rim = mul(shells, mask(vd, 0.093, 0.233))
        color = blend(mul(shells, 0.72), color, (0.199, 0.166, 0.107))
        color = blend(mul(shell_rim, 0.89), color, (0.481, 0.442, 0.326))

        height = add(mul(height, 0.24), add(mul(bead, 0.56),
                     add(mul(shell_rim, 0.56), mul(weed, 0.22))))
        height = sub(height, add(mul(dent, 1.82), mul(scar, 0.16)))
        height = sub(height, add(mul(track, 0.19), mul(scratches, 0.038)))
        height = sub(height, mul(aft_scrape, 0.15))
        color = blend(mul(plain, 0.79), color, (0.249, 0.281, 0.287))
        height = mul(height, sub(1, mul(plain, 0.84)))
        bump_distance = 0.0095
        bump_strength = 0.42

    # --------------------------------------------------------------------
    # Opaque windows, gasket, salt, reflections and interior silhouettes
    # --------------------------------------------------------------------

    elif is_pane:
        axis, centers, cz, width, h, radius = PANE_DATA[key]
        a = x if axis == "X" else y
        u = sub(a, centers[0])
        for cx in centers[1:]:
            other = sub(a, cx)
            choose = op("LESS_THAN", absolute(other), absolute(u))
            u = mix_scalar(choose, u, other)
        v = sub(z, cz)
        d = rect_distance(u, v, 0, 0, width, h, radius)
        inset = mul(d, -1)
        steel_lip = inv(mask(inset, 0.008, 0.015))
        gasket = inv(mask(inset, 0.029, 0.038))
        inner_lip = band(inset, 0.037, 0.0012, 0.0048)

        reflection = noise(scaled(pos, (0.73, 0.72, 2.26)),
                           0.86, 3.4, 0.57, 0.17)
        sky_level = add(div(v, h), add(mul(u, 0.096),
                                       centered(reflection, 0.17)))
        sky = mask(sky_level, -0.31, 0.43)
        glass = blend(sky, (0.004, 0.008, 0.009),
                      (0.024, 0.037, 0.042))
        glass = blend(mul(reflection, 0.18), glass, (0.026, 0.036, 0.038))
        horizon = band(sky_level, 0.038, 0.014, 0.102)
        glass = blend(mul(horizon, 0.075), glass, (0.055, 0.068, 0.070))

        def silhouette_rect(cx, cy, w, hh, r, feather=0.008):
            dist = rect_distance(u, v, cx, cy, w, hh, r)
            return inv(mask(dist, -feather, feather))

        def silhouette_segment(ax, ay0, bx, by, width0):
            dx, dy = bx-ax, by-ay0
            t = clamp01(div(add(mul(sub(u, ax), dx),
                                mul(sub(v, ay0), dy)), dx*dx+dy*dy))
            dd = length(sub(u, add(ax, mul(t, dx))),
                        sub(v, add(ay0, mul(t, dy))))
            return inv(mask(dd, width0*0.50, width0*1.50))

        low = inv(mask(add(v, mul(u, 0.075)), -h*0.38, -h*0.245))
        glass = blend(mul(low, 0.52), glass, (0.002, 0.005, 0.006))

        if key == "ForwardPane":
            wheel_pane = band(y, -0.362, 0.29, 0.34)
            wheel_dist = length(sub(u, 0.023), add(v, 0.284))
            wheel = band(wheel_dist, 0.165, 0.006, 0.016)
            hub = inv(mask(wheel_dist, 0.021, 0.038))
            spokes = union([
                silhouette_segment(0.023, -0.284, -0.109, -0.188, 0.009),
                silhouette_segment(0.023, -0.284, 0.155, -0.188, 0.009),
                silhouette_segment(0.023, -0.284, 0.023, -0.441, 0.010)
            ])
            wheel = mul(wheel_pane, union([wheel, hub, spokes]))
            glass = blend(mul(wheel, 0.89), glass, (0.0015, 0.003, 0.004))

            screen_pane = band(y, 0.362, 0.29, 0.34)
            screen = mul(screen_pane, silhouette_rect(
                -0.038, -0.245, 0.362, 0.228, 0.026, 0.013))
            glass = blend(mul(screen, 0.87), glass, (0.002, 0.005, 0.006))
            screen_inner = mul(screen_pane, silhouette_rect(
                -0.038, -0.243, 0.314, 0.181, 0.016, 0.014))
            glass = blend(mul(screen_inner, 0.46), glass,
                          (0.014, 0.025, 0.024))

            chair_pane = band(y, 1.082, 0.29, 0.34)
            chair = mul(chair_pane, silhouette_rect(
                0.042, -0.230, 0.309, 0.408, 0.073, 0.021))
            glass = blend(mul(chair, 0.72), glass, (0.003, 0.006, 0.007))

        if key == "UpperPane":
            chair_pane = band(x, 3.887, 0.38, 0.45)
            chair = mul(chair_pane, silhouette_rect(
                -0.069, -0.218, 0.325, 0.428, 0.079, 0.021))
            glass = blend(mul(chair, 0.76), glass, (0.002, 0.005, 0.006))
            console_pane = band(x, 4.820, 0.37, 0.45)
            console = mul(console_pane, silhouette_rect(
                0.083, -0.282, 0.437, 0.236, 0.027, 0.015))
            glass = blend(mul(console, 0.79), glass, (0.002, 0.005, 0.006))

            chosen = mul(band(x, 1.945, 0.39, 0.45), dock)
            edge_curve = add(-0.006, add(mul(v, 0.068),
                                         centered(mid, 0.033)))
            cloth = mul(chosen, inv(mask(sub(u, edge_curve), -0.008, 0.013)))
            cloth = mul(cloth, inv(mask(v, 0.369, 0.415)))
            fold_noise = noise(scaled(pos, (3.9, 2.8, 0.53)),
                               2.9, 3.0, 0.56, 0.35)
            cloth_col = blend(fold_noise, (0.020, 0.026, 0.025),
                              (0.081, 0.078, 0.060))
            glass = blend(mul(cloth, 0.53), glass, cloth_col)

        if key == "AftPane":
            chosen = band(y, 1.007, 0.38, 0.45)
            cloth = mul(chosen, mask(add(u, mul(v, 0.094)), -0.065, -0.034))
            cloth = mul(cloth, inv(mask(v, 0.342, 0.391)))
            weave = noise(scaled(pos, (1.4, 4.4, 0.53)),
                          2.5, 3.0, 0.57, 0.30)
            glass = blend(mul(cloth, 0.45), glass,
                          blend(weave, (0.025, 0.029, 0.027),
                                (0.074, 0.068, 0.050)))

        bottom = inv(mask(add(v, h/2), 0.033, h*0.28))
        sides = mask(absolute(u), width*0.20, width*0.46)
        corners = mul(bottom, add(0.25, mul(sides, 0.75)))
        peripheral = inv(mask(inset, 0.041, 0.092))
        spray = noise(pos, 69.0, 3.0, 0.67, 0.21)
        salt = mul(mask(add(mul(spray, 0.61), mul(fine, 0.39)), 0.50, 0.70),
                   add(0.11, add(mul(corners, 0.80), mul(peripheral, 0.32))))
        film = add(mul(corners, 0.20), mul(peripheral, 0.085))
        wiped = 0.0
        arc = 0.0
        if key == "ForwardPane":
            dx = add(u, 0.065)
            dy = sub(0.435, v)
            rr = length(dx, dy)
            annulus = span(rr, 0.360, 0.779, 0.007)
            wedge = mask(sub(mul(dy, 0.755), absolute(dx)), -0.010, 0.013)
            wiped = mul(annulus, wedge)
            arc = mul(maximum(band(rr, 0.365, 0.001, 0.007),
                              band(rr, 0.774, 0.001, 0.008)), wedge)
            salt = mul(salt, sub(1, mul(wiped, 0.94)))
            film = mul(film, sub(1, mul(wiped, 0.87)))
            glass = blend(mul(wiped, 0.13), glass, (0.004, 0.009, 0.011))

        glass = blend(mul(film, 0.33), glass, (0.119, 0.134, 0.126))
        glass = blend(mul(salt, 0.39), glass, (0.305, 0.318, 0.283))
        glass = blend(mul(arc, 0.19), glass, (0.116, 0.131, 0.126))
        color = blend(gasket, glass, (0.008, 0.011, 0.012))
        rim_col = blend(mid, (0.098, 0.116, 0.114), (0.273, 0.302, 0.294))
        color = blend(steel_lip, color, rim_col)
        color = blend(mul(inner_lip, 0.42), color, (0.070, 0.077, 0.072))
        rough = add(0.308, add(mul(salt, 0.294), mul(film, 0.165)))
        rough = add(rough, mul(gasket, 0.28))
        rough = sub(rough, mul(wiped, 0.054))
        metal = add(0.148, mul(steel_lip, 0.474))
        height = add(mul(gasket, 0.66), mul(inner_lip, 0.21))
        height = add(height, add(mul(salt, 0.12), mul(fine, 0.018)))
        bump_distance = 0.0027
        bump_strength = 0.37

    # --------------------------------------------------------------------
    # Layered dull red enamel, rope grooves and exposed working steel
    # --------------------------------------------------------------------

    elif key in ("Red", "RollerRed"):
        enamel_pos = warp(shifted(pos, (-2.719, 4.883, 7.503)),
                          9.61, 0.054, 2.8, 0.64)
        enamel = noise(enamel_pos, 7.14, 3.8, 0.62, 0.14)
        abrasion_noise = noise(enamel_pos, 23.7, 4.0, 0.69, 0.13)
        chalk_noise = noise(shifted(pos, (1.845, -3.991, 8.314)),
                            1.29, 3.3, 0.57, 0.12)
        old_red = ramp(broad, [
            (0.10, (0.130, 0.019, 0.014)),
            (0.38, (0.195, 0.028, 0.020)),
            (0.59, (0.240, 0.038, 0.026)),
            (0.79, (0.270, 0.049, 0.034)),
            (0.96, (0.301, 0.065, 0.045))
        ])
        sun = mask(nz, -0.19, 0.85)
        sun = mul(sun, add(0.44, mul(chalk_noise, 0.65)))
        chalk_col = blend(enamel, (0.294, 0.068, 0.050),
                          (0.403, 0.118, 0.087))
        color = blend(mul(sun, 0.72), old_red, chalk_col)

        lower = inv(mask(nz, -0.61, 0.18))
        grime = mul(lower, add(0.31, mul(mid, 0.69)))
        color = blend(mul(grime, 0.67), color, (0.038, 0.020, 0.014))

        chip_field = add(mul(enamel, 0.60), mul(abrasion_noise, 0.40))
        working_face = maximum(up, mul(dock, mask(absolute(ny), 0.26, 0.90)))

        if key == "Red":
            hauling = mul(inv(mask(y, -1.92, -1.28)),
                          band(x, -5.115, 0.383, 1.183))
            red_foot_dx = near(x, (-8.478, -7.163, -6.130,
                                    -4.141, -2.145, -2.031,
                                    -0.920, 2.930, 6.415))
            contacts = inv(mask(red_foot_dx, 0.029, 0.151))
            contact_wear = mul(contacts, mask(mid, 0.329, 0.628))
            work = maximum(mul(contact_wear, 0.83),
                           mul(hauling, add(0.28, mul(up, 0.72))))
            work = maximum(work, mul(working_face, 0.19))

            groove_x = add(x, add(centered(wash, 0.027),
                                  centered(fine, 0.006)))
            grooves = union([
                band(groove_x, -7.159, 0.002, 0.012),
                band(groove_x, -5.279, 0.003, 0.014),
                band(groove_x, -5.122, 0.004, 0.019),
                band(groove_x, -4.931, 0.002, 0.010),
                band(groove_x, -4.772, 0.003, 0.012),
                band(groove_x, -2.022, 0.002, 0.009),
                band(groove_x, -0.914, 0.003, 0.013),
                band(groove_x, 2.941, 0.002, 0.010),
                band(groove_x, 6.392, 0.003, 0.015)
            ])
            grooves = mul(grooves, mul(working_face,
                                      add(0.42, mul(dock, 0.58))))

            abrasion = add(chip_field,
                           add(mul(work, 0.172), mul(sun, 0.030)))
            primer = mask(abrasion, 0.643, 0.654)
            bare = mask(abrasion, 0.693, 0.705)
            polished = mul(mul(hauling, up),
                           mask(enamel, 0.296, 0.493))
            bare = maximum(bare, maximum(polished, mul(grooves, 0.94)))
            primer = maximum(primer, bare)
            coat_loss = mask(abrasion, 0.597, 0.610)
        else:
            axial = add(y, 2.551)
            radial = length(add(x, 5.099), sub(z, 1.643))
            flange = mask(radial, 0.132, 0.227)
            center = add(axial, 0.0285)
            abraded_edge = add(center, centered(abrasion_noise, 0.021))
            bare_middle = band(abraded_edge, 0, 0.056, 0.071)
            working_ring = mul(flange, mask(enamel, 0.374, 0.605))
            groove_coord = add(center, centered(fine, 0.004))
            grooves = maximum(
                band(groove_coord, -0.024, 0.0012, 0.005),
                band(groove_coord, 0.016, 0.0015, 0.006))
            grooves = mul(grooves, bare_middle)
            abrasion = add(chip_field, mul(working_ring, 0.156))
            primer = maximum(mask(abrasion, 0.594, 0.608),
                             band(abraded_edge, 0, 0.065, 0.082))
            bare = maximum(bare_middle, mask(abrasion, 0.656, 0.667))
            coat_loss = maximum(mask(abrasion, 0.568, 0.582), primer)
            grime = maximum(grime, inv(mask(z, 1.433, 1.692)))
            color = blend(mul(grime, 0.32), color, (0.046, 0.024, 0.015))

        primer_col = blend(enamel, (0.112, 0.127, 0.121),
                           (0.216, 0.228, 0.210))
        steel_color = blend(mid, (0.101, 0.118, 0.115),
                            (0.275, 0.292, 0.278))
        color = blend(mul(coat_loss, 0.72), color, (0.126, 0.022, 0.015))
        color = blend(primer, color, primer_col)
        color = blend(bare, color, steel_color)
        color = blend(mul(grooves, 0.42), color, (0.076, 0.087, 0.081))

        metal = mix_scalar(primer, 0.057, 0.16)
        metal = mix_scalar(bare, metal, 0.79)
        rough = add(0.699, centered(enamel, 0.123))
        rough = add(rough, mul(sun, 0.059))
        rough = mix_scalar(bare, rough,
                           add(0.539, centered(abrasion_noise, 0.094)))
        rough = add(rough, mul(grime, 0.058))
        rough = sub(rough, mul(grooves, 0.041))

        height = add(mul(fine, 0.23), mul(grit, 0.16))
        height = sub(height, add(mul(coat_loss, 0.14), mul(primer, 0.12)))
        height = sub(height, add(mul(bare, 0.28), mul(grooves, 0.56)))

        if key == "Red":
            def rail_contacts(zz):
                foot = contact(red_foot_dx)
                hauling_point = mul(dock, contact(
                    near(x, (-5.279, -5.122, -4.931))))
                return maximum(foot, hauling_point), maximum(
                    mul(contacts, 0.74), mul(hauling_point, 0.51))

            color, metal, rough, height = corrosion(
                color, metal, rough, height, rail_contacts,
                mul(inv(bare), 0.92), threshold=0.751, runoff=False)

        bump_strength = 0.34
        bump_distance = 0.0028

    # --------------------------------------------------------------------
    # Shelter roof
    # --------------------------------------------------------------------

    elif key == "Roof":
        seam_x = near(x, (-7.978, -5.950, -3.866, -1.814))
        seam_y = near(y, (-2.035, -1.039, 0.012, 1.038, 2.035))
        seam = minimum(seam_x, seam_y)
        weld = inv(mask(seam, 0.002, 0.010))
        edge_dirt = inv(mask(seam, 0.012, 0.095))
        color = blend(mul(edge_dirt, 0.13), color, (0.092, 0.109, 0.100))
        color = blend(mul(weld, 0.29), color, (0.164, 0.183, 0.179))

        pond = noise(scaled(pos, (0.88, 1.64, 1.2)), 0.98, 4.1, 0.65, 0.45)
        pond_dist = add(pond, centered(mid, 0.091))
        pooled = mul(mask(pond_dist, 0.531, 0.608), up)
        old_ring = mul(band(pond_dist, 0.549, 0.003, 0.018), up)
        color = blend(mul(pooled, 0.43), color, (0.096, 0.124, 0.112))
        color = blend(mul(old_ring, 0.42), color, (0.314, 0.286, 0.215))
        rough = sub(rough, mul(pooled, 0.239))

        post_distance = length(
            near(x, (-7.995, -5.950, -3.866, -1.804)),
            absolute(sub(ay, 2.044)))
        corner_distance = length(near(x, (-8.019, -1.787)),
                                 absolute(sub(ay, 2.042)))
        edge_distance = minimum(absolute(sub(ay, 2.046)),
                                near(x, (-8.067, -1.742)))
        roof_foot = contact(post_distance)
        drip_corner = contact(corner_distance)
        roof_edge = contact(edge_distance)
        seam_contact = contact(seam)

        # Standing-water discoloration remains across the roof.
        # Actual corrosion requires a seam, return or attachment.
        roof_eligible = union([roof_foot, drip_corner, roof_edge, seam_contact])
        roof_importance = union([
            mul(roof_foot, 0.98), drip_corner,
            mul(roof_edge, 0.19),
            mul(seam_contact, add(0.13, mul(pooled, 0.23)))
        ])

        def roof_contacts(zz):
            return roof_eligible, roof_importance

        color, metal, rough, height = corrosion(
            color, metal, rough, height, roof_contacts,
            mask(nz, -0.42, 0.19), threshold=0.746, runoff=False)

        deposits = []
        for cx, cy, rx, ry in (
            (-7.895, -1.810, 0.071, 0.043),
            (-7.765, -1.756, 0.030, 0.019),
            (-6.004, 1.883, 0.057, 0.082),
            (-5.845, 1.762, 0.023, 0.041),
            (-3.871, -1.948, 0.064, 0.037),
            (-3.788, -1.859, 0.026, 0.047),
            (-2.094, 0.375, 0.063, 0.029),
            (-2.181, 0.281, 0.025, 0.017),
            (-4.670, 0.954, 0.044, 0.069)
        ):
            deposits.append(ellipse(add(x, centered(fine, 0.033)),
                                    add(y, centered(grit, 0.035)),
                                    cx, cy, rx, ry, 0.22))
        droppings = mul(union(deposits), up)
        color = blend(mul(droppings, 0.89), color, (0.613, 0.602, 0.516))
        color = blend(mul(mul(droppings, mask(fine, 0.548, 0.677)), 0.87),
                      color, (0.117, 0.125, 0.077))
        height = add(mul(height, 0.59),
                     add(mul(weld, 0.81), mul(droppings, 0.53)))
        bump_strength = 0.38
        bump_distance = 0.0031

    # --------------------------------------------------------------------
    # Working-deck non-skid paint
    # Grey steel exposed by foot traffic and dark stains at fittings
    # --------------------------------------------------------------------

    elif key == "Deck":
        color = ramp(broad, [
            (0.12, (0.028, 0.054, 0.046)),
            (0.39, (0.042, 0.077, 0.064)),
            (0.61, (0.057, 0.100, 0.082)),
            (0.91, (0.084, 0.127, 0.105))
        ])
        aggregate = noise(pos, 151, 3.1, 0.74)
        walk_noise = noise(scaled(
            shifted(pos, (6.513, -1.914, 4.639)), (0.75, 2.4, 1.1)),
            1.65, 3.7, 0.62, 0.17)
        walk_y = add(y, centered(walk_noise, 0.327))
        walk_x = add(x, centered(mid, 0.141))
        main_lane = mul(band(walk_y, -0.667, 0.150, 0.723),
                        span(walk_x, -8.253, -1.441, 0.418))
        outside_lane = mul(band(walk_y, -1.728, 0.121, 0.530),
                           span(walk_x, -6.890, 3.831, 0.344))
        tub_lane = mul(band(walk_y, 0.571, 0.104, 0.416),
                       span(walk_x, -8.073, -1.513, 0.297))
        door_lane = mul(band(walk_x, -1.505, 0.152, 0.561),
                        span(walk_y, -1.751, 1.552, 0.289))
        stern_lane = mul(band(walk_x, -8.411, 0.108, 0.459),
                         span(walk_y, -1.817, 1.615, 0.268))
        path = mul(up, union([main_lane, outside_lane,
                              mul(tub_lane, 0.71), door_lane,
                              mul(stern_lane, 0.74)]))
        path = mul(path, inv(mask(z, 1.957, 2.527)))

        traffic = mul(path, mask(add(mul(mid, 0.46), mul(broad, 0.54)),
                                 0.281, 0.674))
        color = blend(mul(traffic, 0.58), color, (0.106, 0.129, 0.109))
        rough = sub(rough, mul(traffic, 0.148))

        slime = mul(mask(add(mul(wash, 0.37), mul(mid, 0.63)),
                         0.504, 0.671),
                    maximum(band(y, -1.676, 0.123, 0.824),
                            band(y, 1.772, 0.212, 0.765)))
        color = blend(mul(slime, 0.55), color, (0.037, 0.062, 0.025))
        wet = mask(add(mul(broad, 0.52), mul(mid, 0.48)), 0.484, 0.653)
        rough = sub(rough, mul(wet, 0.217))

        wear_p = warp(shifted(pos, (-5.92, 2.83, 7.91)),
                      5.94, 0.089, 3.0, 0.64)
        wear_mass = noise(scaled(wear_p, (1.08, 2.36, 1.27)),
                          3.3, 3.8, 0.63, 0.19)
        wear_flake = noise(wear_p, 18.7, 4.0, 0.68, 0.12)
        wear_score = add(mul(wear_mass, 0.58),
                         add(mul(wear_flake, 0.25), mul(walk_noise, 0.17)))
        wear_score = add(wear_score, mul(path, 0.108))
        primer = mul(path, mask(wear_score, 0.598, 0.637))
        steel = mul(path, mask(wear_score, 0.634, 0.653))
        boot_drag = noise(scaled(wear_p, (1.04, 12.9, 4.1)),
                          5.53, 2.8, 0.61, 0.12)
        boot_scars = mul(traffic, mul(mask(boot_drag, 0.583, 0.707),
                                     mask(wear_mass, 0.409, 0.623)))
        steel = maximum(steel, mul(boot_scars, 0.78))
        primer = maximum(primer, steel)
        worn_grey = blend(mid, (0.102, 0.121, 0.115),
                          (0.191, 0.208, 0.194))
        grey_steel = blend(fine, (0.147, 0.161, 0.156),
                           (0.285, 0.297, 0.279))
        color = blend(mul(primer, 0.85), color, worn_grey)
        color = blend(steel, color, grey_steel)
        metal = mix_scalar(steel, metal, 0.68)
        rough = mix_scalar(steel, rough,
                           add(0.481, centered(mid, 0.117)))
        rough = sub(rough, mul(mul(steel, wet), 0.068))

        height = add(mul(aggregate, 0.72), mul(grit, 0.28))
        height = mul(height, sub(1, mul(traffic, 0.50)))
        height = mul(height, sub(1, mul(steel, 0.78)))
        height = sub(height, add(mul(primer, 0.18), mul(steel, 0.31)))

        # Fixed feet and machinery footprints are the only sources of
        # brown staining on the working deck.
        post_d = length(near(x, (-8.027, -5.950, -3.866, -1.785)),
                        absolute(sub(ay, 2.019)))
        post_d = maximum(sub(post_d, 0.054), 0)
        table_d = length(near(x, (-6.682, -5.752)),
                         near(y, (-1.406, -0.910)))
        table_d = maximum(sub(table_d, 0.027), 0)
        aft_bitt = maximum(rect_distance(
            x, ay, -8.852, 1.413, 0.455, 0.274, 0.024), 0)
        fore_bitt = maximum(rect_distance(
            x, ay, 6.332, 1.482, 0.455, 0.274, 0.024), 0)
        winch_d = maximum(rect_distance(
            x, y, -2.132, -0.743, 0.749, 0.881, 0.062), 0)
        hatch_d = absolute(rect_distance(
            x, y, -4.900, 0, 1.676, 1.028, 0.116))
        mast_d = maximum(sub(length(add(x, 1.527), add(y, 0.219)),
                             0.128), 0)
        fitting_distance = closest([
            post_d, table_d, aft_bitt, fore_bitt, winch_d, hatch_d, mast_d
        ])
        stain_boundary = add(fitting_distance, centered(wear_flake, 0.033))
        fitting_stain = mul(inv(mask(stain_boundary, 0.010, 0.164)),
                            mul(contact(fitting_distance),
                                add(0.41, mul(mask(mid, 0.286, 0.684), 0.59))))
        fitting_stain = mul(fitting_stain, mul(up, inv(mask(z, 2.01, 2.44))))
        stain_col = blend(wash, (0.044, 0.038, 0.026),
                          (0.097, 0.075, 0.043))
        color = blend(mul(fitting_stain, 0.61), color, stain_col)
        rough = add(rough, mul(fitting_stain, 0.049))
        metal = mix_scalar(fitting_stain, metal, 0.093)
        bump_strength = 0.49
        bump_distance = 0.0032

    # --------------------------------------------------------------------
    # Grey fabrication paint, roof returns and window frames
    # --------------------------------------------------------------------

    elif key in ("Grey", "Patch", "WindowSteel"):
        color = blend(mul(mask(wash, 0.411, 0.762), 0.125),
                      color, (0.107, 0.124, 0.113))

        if key == "WindowSteel":
            jamb_dx = near(x, (-0.860, -0.129, 0.637, 1.393))
            jamb_side = mask(absolute(ny), 0.33, 0.84)
            door_dx = mix_scalar(jamb_side, absolute(sub(ay, 0.370)),
                                 jamb_dx)

            def frame_contacts(zz):
                sill_dist = near(zz, (
                    0.737, 1.543, 1.829, 2.673, 3.255, 3.354
                ))
                sills = contact(sill_dist)
                hinge = joint(door_dx, near(zz, (1.061, 2.064, 2.966, 3.881)))
                return maximum(sills, hinge), maximum(
                    mul(sills, 0.63), mul(hinge, 0.85))

            color, metal, rough, height = corrosion(
                color, metal, rough, height, frame_contacts,
                0.93, threshold=0.747, runoff=False)

        else:
            post_distance = length(
                near(x, (-8.027, -5.950, -3.866, -1.785)),
                absolute(sub(ay, 2.019)))
            upper_corner = length(near(x, (0.296, 5.548)),
                                  absolute(sub(ay, 1.742)))
            lower_corner = length(near(x, (-1.231, 5.612)),
                                  absolute(sub(ay, 1.882)))
            roof_corner = minimum(upper_corner, lower_corner)
            rail_foot = length(near(x, (0.673, 2.612, 4.576)),
                               absolute(sub(ay, 1.431)))
            shelter_corner = length(near(x, (-8.025, -1.783)),
                                    absolute(sub(ay, 2.036)))
            machinery = closest([
                length(absolute(add(x, 5.099)), absolute(add(y, 2.411))),
                length(absolute(add(x, 2.132)), absolute(add(y, 0.743))),
                length(absolute(sub(x, 6.332)), absolute(sub(ay, 1.482))),
                length(absolute(add(x, 8.852)), absolute(sub(ay, 1.413))),
                length(absolute(sub(x, 9.252)), absolute(sub(ay, 0.156)))
            ])
            stern_port = near(y, (-1.814, -1.486, 1.486, 1.814))
            aft_gate = inv(mask(x, -9.388, -9.125))
            bulwark_frames = near(x, (-9.02, -7.61, -6.28, -4.97, -3.68,
                                        -2.37, -1.065, 0.27, 1.72, 3.30,
                                        4.78, 6.04, 7.17))
            bulwark_location = mask(ay, 1.909, 2.237)

            def fabrication_contacts(zz):
                post_joints = joint(post_distance,
                                    near(zz, (0.683, 1.664, 2.697)))
                roof_turn = joint(roof_corner, near(zz, (2.567, 4.435)))
                shelter_turn = joint(shelter_corner, sub(zz, 2.759))
                rail_joint = joint(rail_foot, sub(zz, 4.486))
                machinery_joint = joint(machinery, near(
                    zz, (0.738, 1.261, 1.423, 2.504)))
                scupper = mul(aft_gate, joint(stern_port, sub(zz, 0.773)))
                frame_foot = mul(bulwark_location,
                                 joint(bulwark_frames, sub(zz, 0.679)))
                eligible = union([post_joints, roof_turn, shelter_turn,
                                  rail_joint, machinery_joint, scupper,
                                  frame_foot])
                importance = union([
                    post_joints, mul(roof_turn, 0.92),
                    mul(shelter_turn, 0.90), rail_joint,
                    mul(machinery_joint, 0.67), scupper,
                    mul(frame_foot, 0.79)
                ])
                return eligible, importance

            sheltered = mul(vertical, inv(mask(
                near(z, (0.711, 1.651, 2.555, 2.691, 4.402)),
                0.007, 0.132)))
            color = blend(mul(mul(sheltered, wash), 0.157),
                          color, (0.130, 0.120, 0.086))

            color, metal, rough, height = corrosion(
                color, metal, rough, height, fabrication_contacts,
                1.0, threshold=0.736, runoff=True)

        bump_distance = 0.0023
        bump_strength = 0.33

    # --------------------------------------------------------------------
    # Inflated rubber, chalking and working scuffs
    # --------------------------------------------------------------------

    elif key in ("Orange", "Vermilion", "Salmon", "YellowFloat",
                 "Ivory", "FenderWhite", "FenderOrange"):
        is_long = key in ("FenderWhite", "FenderOrange")
        orange = key in ("Orange", "Vermilion", "Salmon", "FenderOrange")
        pale = ((0.787, 0.308, 0.197) if orange
                else (0.667, 0.603, 0.435))
        fade = add(mul(mask(broad, 0.238, 0.748), 0.44),
                   mul(mask(nz, -0.49, 0.87), 0.56))
        color = blend(mul(fade, 0.46 if orange else 0.32), color, pale)

        sun_bleach = noise(shifted(pos, (5.317, -2.853, 7.986)),
                           3.9, 3.5, 0.61, 0.19)
        chalk_top = mul(mask(nz, -0.13, 0.83),
                        add(0.49, mul(sun_bleach, 0.51)))
        chalk_color = ((0.804, 0.359, 0.235) if orange
                       else (0.702, 0.652, 0.519))
        color = blend(mul(chalk_top, 0.29), color, chalk_color)
        rough = add(rough, mul(chalk_top, 0.072))

        dirt = mask(add(mul(streak, 0.49), mul(mid, 0.51)), 0.455, 0.663)
        underside = inv(mask(nz, -0.790, 0.235))
        dirt = mul(dirt, add(0.36, mul(underside, 0.64)))
        color = blend(mul(dirt, 0.52), color, (0.083, 0.059, 0.031))

        scratches = noise(scaled(pos, (9.1, 8.6, 1.47)),
                          11.2, 3.8, 0.72, 0.62)
        abrasion = mask(add(mul(scratches, 0.68), mul(mid, 0.32)),
                        0.530, 0.688)
        dragged = noise(scaled(
            warp(shifted(pos, (3.183, -8.622, 2.632)), 8.1, 0.026),
            (1.7, 2.2, 10.7)), 8.5, 3.0, 0.63, 0.13)
        dragged = mul(mask(dragged, 0.574, 0.708),
                      mask(sun_bleach, 0.383, 0.632))
        if is_long:
            rub = mul(mask(absolute(ny), 0.190, 0.843),
                      inv(mask(absolute(nz), 0.30, 0.86)))
            abrasion = mul(abrasion, add(0.45, mul(rub, 0.55)))
            color = blend(mul(rub, 0.25), color, (0.242, 0.174, 0.114))
            color = blend(mul(abrasion, 0.80), color, (0.054, 0.043, 0.030))
            chalk = mask(add(mul(fine, 0.54), mul(scratches, 0.46)),
                         0.609, 0.716)
            color = blend(mul(chalk, 0.39), color, (0.509, 0.422, 0.303))
            color = blend(mul(mul(dragged, rub), 0.68), color,
                          (0.063, 0.059, 0.046))
            rough = sub(rough, mul(rub, 0.093))
        else:
            color = blend(mul(abrasion, 0.47), color, (0.176, 0.112, 0.069))
            color = blend(mul(dragged, 0.33), color,
                          (0.152, 0.114, 0.077))
        height = add(mul(grit, 0.48), mul(scratches, 0.52))
        height = sub(height, mul(dragged, 0.14))
        bump_distance = 0.0018
        bump_strength = 0.31

    # --------------------------------------------------------------------
    # Metallic fittings and working surfaces
    # --------------------------------------------------------------------

    elif key in ("Iron", "Steel", "Galv", "Bronze", "Knife"):
        oxidation = mask(add(mul(mid, 0.34),
                             add(mul(wash, 0.39), mul(fine, 0.27))),
                         0.503, 0.671)
        if key == "Bronze":
            color = blend(mul(oxidation, 0.71), color, (0.036, 0.087, 0.067))
        elif key == "Galv":
            zinc = noise(pos, 32.0, 3.1, 0.74, 0.35)
            color = blend(mul(zinc, 0.37), color, (0.227, 0.248, 0.240))
            color = blend(mul(oxidation, 0.20), color, (0.152, 0.153, 0.129))
        elif key == "Knife":
            brushed = noise(scaled(pos, (1, 16.7, 16)), 24, 2.8)
            color = blend(mul(brushed, 0.31), color, (0.235, 0.257, 0.249))
            color = blend(mul(mask(mid, 0.605, 0.703), 0.58),
                          color, (0.125, 0.023, 0.012))
            height = brushed
        else:
            color = blend(mul(oxidation, 0.39 if key == "Iron" else 0.26),
                          color, (0.071, 0.068, 0.054))

        metal = sub(metallic, mul(oxidation, 0.28))
        rough = add(rough, mul(oxidation, 0.132))
        polished = mul(up, mask(fine, 0.449, 0.659))
        rough = sub(rough, mul(polished, 0.063))
        height = add(mul(height, 0.63), mul(oxidation, 0.37))

        if key in ("Iron", "Steel", "Galv"):
            rail_dx = near(x, (-8.128, -6.130, -4.141, -2.145,
                                4.484, 6.780, 8.500, 9.407))
            post_dx = near(x, (-8.027, -5.950, -3.866, -1.785))
            bracket_dx = near(x, (0.631, 2.797, 4.724))
            cleat_dx = near(x, (-8.478, -2.031, 6.415))
            scupper_dx = near(x, tuple(p+dx for p in PORTS
                                        for dx in (-0.178, 0.178)))
            aft_dx = near(y, (-1.814, -1.486, 1.486, 1.814))
            aft_gate = inv(mask(x, -9.380, -9.120))
            rail_height = add(1.416, add(
                mul(square(maximum(add(x, 1.52), 0)), 0.0106),
                mul(square(maximum(sub(-3.1, x), 0)), 0.0032)))

            def steel_contacts(zz):
                rail = joint(rail_dx, sub(zz, rail_height))
                post = joint(post_dx, near(zz, (0.689, 1.664, 2.759)))
                bracket = joint(bracket_dx, sub(zz, 3.107))
                chock = joint(cleat_dx, sub(zz, rail_height))
                scupper = joint(scupper_dx, sub(zz, 0.697))
                aft_slot = mul(aft_gate, joint(aft_dx, sub(zz, 0.793)))
                anchor = joint(absolute(sub(x, 9.394)),
                               near(zz, (2.074, 2.631)))
                eligible = union([rail, post, bracket, chock,
                                  scupper, aft_slot, anchor])
                return eligible, mul(eligible, 0.72)

            limit = {"Iron": 0.741, "Steel": 0.752, "Galv": 0.775}[key]
            color, metal, rough, height = corrosion(
                color, metal, rough, height, steel_contacts,
                1.0, threshold=limit, runoff=False)

        bump_distance = 0.0013

    elif key == "Board":
        grain = noise(scaled(pos, (1.3, 13.1, 8.2)), 11, 3.6, 0.69, 0.42)
        cuts = noise(scaled(pos, (4.6, 23.1, 4.1)), 15, 2.7, 0.71)
        color = blend(mul(grain, 0.44), color, (0.244, 0.229, 0.159))
        color = blend(mul(mask(cuts, 0.612, 0.725), 0.62),
                      color, (0.191, 0.170, 0.119))
        stain = mul(ellipse(x, y, -6.254, -1.185, 0.426, 0.229, 0.28),
                    mask(add(mul(mid, 0.45), mul(fine, 0.55)), 0.348, 0.654))
        color = blend(mul(stain, 0.83), color, (0.143, 0.034, 0.016))
        height = add(mul(cuts, 0.63), mul(grain, 0.37))
        rough = sub(rough, mul(stain, 0.188))
        bump_distance = 0.0024

    # --------------------------------------------------------------------
    # Fibre, canvas, poles and deck equipment
    # --------------------------------------------------------------------

    elif key in ("Rope", "Line", "WinchLine", "DeckCoil",
                 "TubCoil0", "TubCoil1", "TubCoil2"):
        fibre = noise(scaled(pos, (1.7, 11.9, 13.2)),
                      18.1, 3.4, 0.70, 0.31)
        color = blend(mul(fibre, 0.53), color, shade(0.53))
        if key.startswith("TubCoil") or key == "DeckCoil":
            if key.startswith("TubCoil"):
                cx, cy, angle, radius = TUBS[int(key[-1])]
            else:
                cx, cy = -4.551, 1.189
            dx, dy = sub(x, cx), sub(y, cy)
            radial = length(dx, dy)
            phase = op("ARCTAN2", dy, dx)
            coil = add(mul(radial, TAU/0.037), phase)
            coil = add(coil, centered(mid, 1.38))
            ridge = add(0.5, mul(sine(coil), 0.5))
            groove = inv(mask(ridge, 0.02, 0.26))
            color = blend(mul(groove, 0.79), color, shade(0.19))
            color = blend(mul(ridge, 0.29), color, shade(1.29))
            height = add(mul(ridge, 0.79), mul(fibre, 0.21))
            bump_distance = 0.008
            bump_strength = 0.69
        elif key == "WinchLine":
            turns = add(mul(y, TAU/0.0178), mul(x, 2.9))
            ridge = add(0.5, mul(sine(turns), 0.5))
            color = blend(mul(inv(ridge), 0.60), color, shade(0.31))
            height = add(mul(ridge, 0.73), mul(fibre, 0.27))
            bump_strength = 0.59
            bump_distance = 0.0047
        else:
            height = fibre
            bump_strength = 0.47
            bump_distance = 0.0029

    elif key == "Tarp":
        folds = noise(scaled(pos, (2.6, 9.7, 2.1)), 4.3, 4.0, 0.69, 0.49)
        fabric = noise(scaled(pos, (9.3, 12.6, 4.1)), 26, 2.8, 0.64)
        creases = noise(scaled(pos, (6.6, 1.9, 7.1)), 4.6, 3.4, 0.68, 0.53)
        color = blend(mul(folds, 0.48), color, (0.020, 0.055, 0.065))
        chalk = mask(add(mul(folds, 0.70), mul(fine, 0.30)), 0.485, 0.704)
        color = blend(mul(chalk, 0.51), color, (0.165, 0.239, 0.229))
        crease_shadow = inv(mask(creases, 0.318, 0.473))
        color = blend(mul(crease_shadow, 0.33), color, (0.016, 0.041, 0.044))
        color = blend(mul(up, 0.17), color, (0.130, 0.202, 0.202))
        height = add(mul(folds, 0.49),
                     add(mul(fabric, 0.16), mul(creases, 0.35)))
        bump_strength = 0.57
        bump_distance = 0.0062

    elif key == "Pole":
        grain = noise(scaled(pos, (0.9, 15.2, 14.4)), 8.9, 3.9, 0.67)
        color = blend(mul(grain, 0.55), color, (0.086, 0.062, 0.032))
        height = grain

    elif key in ("Teal", "TubGreen", "Rubber", "Glove", "KnifeGrip"):
        rub = noise(scaled(pos, (4.2, 4.6, 1.3)), 13.1, 4, 0.69)
        grime = mask(add(mul(rub, 0.56), mul(mid, 0.44)), 0.478, 0.678)
        color = blend(mul(grime, 0.59), color, (0.037, 0.031, 0.021))
        scuff = mask(add(mul(fine, 0.65), mul(streak, 0.35)), 0.602, 0.721)
        color = blend(mul(scuff, 0.27), color, shade(1.76))
        if key == "Glove":
            color = blend(mul(mask(mid, 0.473, 0.622), 0.63),
                          color, (0.117, 0.031, 0.014))
        height = add(mul(rub, 0.57), mul(grit, 0.43))
        bump_distance = 0.0016

    elif key == "Antifoul":
        color = antifouling()
        height = add(mul(fine, 0.52), mul(mid, 0.48))
        bump_distance = 0.0035

    elif key in ("Lens", "GreenLens", "RedLens"):
        color = blend(mul(mask(streak, 0.579, 0.761), 0.13),
                      color, (0.212, 0.223, 0.196))
        bump_strength = 0.041
        bump_distance = 0.0007

    # All surface information terminates in the four bakeable inputs.
    bump = node("ShaderNodeBump", "Baked surface relief")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_distance
    put(bump.inputs["Height"], height)

    shader = node("ShaderNodeBsdfPrincipled", "Opaque marine surface")
    shader.location = (max(2800, -4700+(index[0]//28)*215), 440)
    put(shader.inputs["Base Color"], color)
    put(shader.inputs["Metallic"], clamp01(metal))
    put(shader.inputs["Roughness"], clamp01(rough))
    put(shader.inputs["Normal"], bump.outputs["Normal"])

    output = node("ShaderNodeOutputMaterial")
    output.location = (shader.location.x+340, 440)
    put(output.inputs["Surface"], shader.outputs["BSDF"])

    used = set()
    pending = [output]
    while pending:
        current = pending.pop()
        if current in used:
            continue
        used.add(current)
        pending.extend(dependencies.get(current, ()))
    for unused in list(tree.nodes):
        if unused not in used:
            tree.nodes.remove(unused)

    return mat


# ------------------------------------------------------------------------
# Geometry budget
# ------------------------------------------------------------------------

def fabricate():
    random.seed(SEED)
    reset()
    hull()
    house()
    shelter()
    rails()
    work_deck()
    bow()
    rig()
    underwater()


for Q in (4, 3, 2, 1, 0, -1, -2, -3):
    fabricate()
    if TRI <= LIMIT:
        break

if TRI > LIMIT:
    raise RuntimeError("DockBoatA exceeds its 15000 triangle limit")

secondary()


# ------------------------------------------------------------------------
# Single mesh assembly and independent outward-normal verification
# ------------------------------------------------------------------------

coords = [(x, y+0.210, z) for x, y, z in V]
mesh = bpy.data.meshes.new("DockBoatA")
mesh.from_pydata(coords, [], F)
mesh.update(calc_edges=True)

indices = {}
for name in dict.fromkeys(M):
    indices[name] = len(mesh.materials)
    mesh.materials.append(material_for(name))

for i, poly in enumerate(mesh.polygons):
    poly.material_index = indices[M[i]]
    poly.use_smooth = S[i]

for e in mesh.edges:
    if tuple(sorted(e.vertices)) in HARD:
        e.use_edge_sharp = True

attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
attr.data.foreach_set("value", D)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

for e in bm.edges:
    if len(e.link_faces) != 2:
        bm.free()
        raise RuntimeError("Open or non-manifold fabrication")

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

visited = set()
for seed in bm.faces:
    if seed in visited:
        continue
    stack = [seed]
    visited.add(seed)
    component = []
    while stack:
        f = stack.pop()
        component.append(f)
        for e in f.edges:
            for other in e.link_faces:
                if other not in visited:
                    visited.add(other)
                    stack.append(other)

    ref = component[0].verts[0].co.copy()
    signed = 0.0
    for f in component:
        points = [v.co-ref for v in f.verts]
        for j in range(1, len(points)-1):
            signed += points[0].dot(points[j].cross(points[j+1]))
    if signed < 0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final vessel exceeds 15000 triangles")

detail_attribute = mesh.attributes.get("detail")
if (detail_attribute is None or detail_attribute.domain != 'FACE'
        or detail_attribute.data_type != 'FLOAT'):
    raise RuntimeError("Missing face-domain detail allocation")

for mat in mesh.materials:
    if sum(n.type == 'BSDF_PRINCIPLED' for n in mat.node_tree.nodes) != 1:
        raise RuntimeError("Invalid Principled material")

obj = bpy.data.objects.new("DockBoatA", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0, 0, 0)
obj.rotation_euler = (0, 0, 0)
obj.scale = (1, 1, 1)
obj["texture_size"] = TEXTURE_SIZE

# From where she is looked at: low corner, high corner, how closely
EYES = [((-10.8, -9.1, 1.5), (10.8, -3.5, 7), 1), ((-15.8, -3.1, 1.5), (-10.2, 3.1, 7), 1), ((-9.8, -8.1, -3.7), (9.8, -3.6, -0.4), 0.35), ((-10.8, 3.5, 1.5), (10.8, 9.1, 7), 1), ((10.2, -3.1, 1.5), (15.8, 3.1, 7), 1), ((-9.8, 3.6, -3.7), (9.8, 8.1, -0.4), 0.35), ((-9.8, -3.1, -5.7), (9.8, 3.1, -2.7), 0.35), ((-12.8, -6.1, 14), (12.8, 6.1, 18), 0.5)]
