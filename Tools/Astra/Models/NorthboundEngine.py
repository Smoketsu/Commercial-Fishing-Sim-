import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(341096)
PI = math.pi
TAU = 2.0 * PI
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
AXES = (X, Y, Z)
LIMIT = 48000                                   # rounder pipes, fans and engine ends

# NorthboundEngine
# Vessel coordinates are preserved throughout.
# All components are closed, stationary shells in one mesh.
# No geometry belonging to the retained engine beyond Y=-7.15 is added.

# ---------------------------------------------------------------------------
# Linear material colours and surface classifications
# ---------------------------------------------------------------------------

def finish(rgb, metal, rough, kind=0, band=(0.0, 0.0, 0.0)):
    return (rgb, metal, rough, float(kind), band)

HULL = finish((0.074, 0.099, 0.101), 0.42, 0.55, 8)
WALL = finish((0.388, 0.421, 0.380), 0.13, 0.52, 8)
FRAME = finish((0.241, 0.287, 0.263), 0.20, 0.49)
FRAME_L = finish((0.382, 0.418, 0.383), 0.17, 0.46)
DARK = finish((0.035, 0.048, 0.049), 0.58, 0.48)
IRON = finish((0.095, 0.118, 0.119), 0.73, 0.43)
STEEL = finish((0.266, 0.294, 0.294), 0.85, 0.36, 7)
BRIGHT = finish((0.414, 0.441, 0.433), 0.90, 0.27, 7)
ZINC = finish((0.250, 0.277, 0.261), 0.73, 0.43)
DECK = finish((0.155, 0.181, 0.181), 0.59, 0.46, 1)
TREAD = finish((0.210, 0.236, 0.230), 0.69, 0.40, 1)
GUTTER = finish((0.069, 0.085, 0.085), 0.66, 0.51, 9)
GREEN = finish((0.057, 0.171, 0.137), 0.17, 0.43)
GREEN_L = finish((0.102, 0.243, 0.194), 0.16, 0.40)
GREEN_D = finish((0.030, 0.099, 0.083), 0.24, 0.47)
GREEN_M = finish((0.078, 0.201, 0.158), 0.18, 0.44)
GEN = finish((0.095, 0.177, 0.188), 0.20, 0.45)
GEN_L = finish((0.155, 0.255, 0.261), 0.18, 0.43)
GEN_D = finish((0.047, 0.106, 0.111), 0.29, 0.47)
BUFF = finish((0.480, 0.198, 0.042), 0.18, 0.44)
OCHRE = finish((0.578, 0.279, 0.052), 0.19, 0.41, 11)
RED = finish((0.376, 0.032, 0.018), 0.20, 0.43, 11)
BRASS = finish((0.309, 0.181, 0.060), 0.75, 0.38)
COPPER = finish((0.236, 0.091, 0.034), 0.76, 0.42)
RUBBER = finish((0.012, 0.017, 0.017), 0.02, 0.66, 6)
CABLE = finish((0.021, 0.029, 0.029), 0.04, 0.55, 10)
LAG = finish((0.447, 0.414, 0.335), 0.04, 0.70, 4)
CORE = finish((0.045, 0.063, 0.063), 0.68, 0.53, 5)
CREAM = finish((0.489, 0.500, 0.431), 0.14, 0.45)
ENAMEL = finish((0.586, 0.588, 0.491), 0.12, 0.40)
CABINET = finish((0.307, 0.349, 0.323), 0.16, 0.48)
TANK = finish((0.218, 0.269, 0.246), 0.21, 0.50)
BOLT = finish((0.214, 0.237, 0.224), 0.77, 0.40, 12)
P_RED = finish((0.337, 0.353, 0.316), 0.29, 0.44, 2,
               (0.495, 0.040, 0.019))
P_BLUE = finish((0.284, 0.326, 0.318), 0.31, 0.44, 2,
                (0.018, 0.091, 0.236))
P_GREEN = finish((0.312, 0.342, 0.296), 0.29, 0.44, 2,
                 (0.017, 0.207, 0.086))
P_YELLOW = finish((0.284, 0.306, 0.271), 0.30, 0.44, 2,
                  (0.599, 0.296, 0.030))
P_BLACK = finish((0.137, 0.158, 0.147), 0.38, 0.46, 2,
                 (0.025, 0.029, 0.025))
V_RED = finish((0.304, 0.331, 0.296), 0.30, 0.44, 3,
               (0.487, 0.040, 0.018))
V_BLUE = finish((0.310, 0.343, 0.321), 0.31, 0.44, 3,
                (0.019, 0.100, 0.256))
V_FUEL = finish((0.302, 0.321, 0.274), 0.30, 0.45, 3,
                (0.572, 0.260, 0.024))

# ---------------------------------------------------------------------------
# Geometry scheduling
# ---------------------------------------------------------------------------

jobs = []
group_id = 0
group_priority = 0
next_group = 0

def optional(priority=0):
    global group_id, group_priority, next_group
    group_priority = priority
    if priority:
        next_group += 1
        group_id = next_group
    else:
        group_id = 0

def submit(make, lo, hi, rate, constant, weight=1.0, floor=None):
    jobs.append({
        "make": make,
        "n": lo,
        "lo": lo,
        "hi": hi,
        "floor": lo if floor is None else floor,
        "rate": rate,
        "constant": constant,
        "weight": weight,
        "group": group_id,
        "priority": group_priority,
        "active": False
    })

verts = []
faces = []
face_data = []
sharp = set()

def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1

def mark_edge(a, b):
    sharp.add((min(a, b), max(a, b)))

def mark_ring(ring):
    for i, a in enumerate(ring):
        mark_edge(a, ring[(i + 1) % len(ring)])

def basis(axis):
    if isinstance(axis, int):
        if axis == 3:
            return X, Z, -Y
        if axis == 4:
            return -Y, Z, -X
        return AXES[(axis + 1) % 3], AXES[(axis + 2) % 3], AXES[axis]
    w = Vector(axis).normalized()
    ref = Z if abs(w.z) < 0.88 else X
    u = ref.cross(w).normalized()
    return u, w.cross(u).normalized(), w

def face(indices, material, detail, smooth=False, border=None,
         wear=1.0, seed=0.0):
    indices = tuple(indices)
    points = [Vector(verts[i]) for i in indices]
    count = len(points)
    normal = (points[1] - points[0]).cross(points[2] - points[0])
    if normal.length_squared < 1.0e-15:
        normal = (points[1] - points[0]).cross(points[-1] - points[0])
    normal.normalize()

    if border is None:
        if abs(normal.z) < 0.97:
            u = Z.cross(normal).normalized()
            v = normal.cross(u).normalized()
        else:
            u = (points[1] - points[0]).normalized()
            v = normal.cross(u).normalized()
        us = [p.dot(u) for p in points]
        vs = [p.dot(v) for p in points]
        a, b = min(us), max(us)
        c, d = min(vs), max(vs)
        border = [(max(0.0, s-a), max(0.0, b-s),
                   max(0.0, t-c), max(0.0, d-t))
                  for s, t in zip(us, vs)]

    # These coordinates locate the upper edge, foot and nearest side of
    # each real sheet. They let gravity streaks start on actual geometry.
    zmin = min(p.z for p in points)
    zmax = max(p.z for p in points)
    gravity = [(max(0.0, zmax-p.z), max(0.0, p.z-zmin))
               for p in points]

    faces.append(indices)
    # Hidden plating is taken out later, so nothing visible has to stay below 0.6.
    face_data.append((material, max(0.6, float(detail)), smooth, border,
                      gravity, float(wear), float(seed)))

def prism(c, u, v, w, polygon, length, material, detail,
          wear=1.0):
    c = Vector(c)
    polygon = tuple(polygon)
    m = len(polygon)
    seed = random.random() * 19.0

    def make(n):
        rings = []
        for s in (-1.0, 1.0):
            rings.append([
                vertex(c + u*a + v*b + w*(s*length*0.5))
                for a, b in polygon
            ])
        face(reversed(rings[0]), material, detail,
             wear=wear, seed=seed)
        face(rings[1], material, detail, wear=wear, seed=seed)
        for j in range(m):
            k = (j+1) % m
            face((rings[0][j], rings[0][k],
                  rings[1][k], rings[1][j]),
                 material, detail, wear=wear, seed=seed)

    submit(make, 1, 1, 0, 4*m-4)

def box(c, size, material, detail=0.5, cut=0.0, axis=2,
        bevel=0.0, importance=1.0, wear=1.0, minimum=0):
    c = Vector(c)
    u, v, w = basis(axis)
    if axis == 3:
        a, b, length = size[0]*0.5, size[2]*0.5, size[1]
    elif axis == 4:
        a, b, length = size[1]*0.5, size[2]*0.5, size[0]
    else:
        a = size[(axis+1) % 3]*0.5
        b = size[(axis+2) % 3]*0.5
        length = size[axis]

    r = min(cut, a*0.78, b*0.78)
    lip = min(bevel if bevel else r*0.28,
              length*0.24, a*0.18, b*0.18)
    seed = random.random()*19.0

    def outline(aa, bb, rr):
        if rr < 0.00001:
            return ((-aa,-bb), (aa,-bb), (aa,bb), (-aa,bb))
        return ((-aa+rr,-bb), (aa-rr,-bb), (aa,-bb+rr),
                (aa,bb-rr), (aa-rr,bb), (-aa+rr,bb),
                (-aa,bb-rr), (-aa,-bb+rr))

    def make(level):
        rr = r if level else 0.0
        plans = [(-length*0.5, 0.0), (length*0.5, 0.0)]
        if level == 2:
            plans = [(-length*0.5, 0.0),
                     (length*0.5-lip, 0.0),
                     (length*0.5, lip)]
        elif level == 3:
            plans = [(-length*0.5, lip),
                     (-length*0.5+lip, 0.0),
                     (length*0.5-lip, 0.0),
                     (length*0.5, lip)]

        rings = []
        for dist, inset in plans:
            poly = outline(a-inset, b-inset,
                           max(rr*0.48, rr-inset*0.58))
            rings.append([vertex(c + u*p + v*q + w*dist)
                          for p, q in poly])

        face(reversed(rings[0]), material, detail,
             wear=wear, seed=seed)
        face(rings[-1], material, detail,
             wear=wear, seed=seed)
        m = len(rings[0])
        for j in range(len(rings)-1):
            for i in range(m):
                k = (i+1) % m
                face((rings[j][i], rings[j][k],
                      rings[j+1][k], rings[j+1][i]),
                     material, detail, wear=wear, seed=seed)

    hi = 0
    if r > 0.0001:
        hi = 3 if lip > 0.0001 else 1
    minimum = min(minimum, hi)
    weight = importance*(0.28+detail)*(
        0.65 + min(0.65, max(a,b)*0.75))
    submit(make, minimum, hi, 16, 12, weight, 0)

def bar(a, b, width, height, material, detail=0.5,
        reference=X, wear=1.0):
    a, b = Vector(a), Vector(b)
    w = (b-a).normalized()
    u = Vector(reference)
    u = u-w*u.dot(w)
    if u.length_squared < 1.0e-12:
        u, v, w = basis(w)
    else:
        u.normalize()
        v = w.cross(u).normalized()
    h, k = width*0.5, height*0.5
    prism((a+b)*0.5, u, v, w,
          ((-h,-k), (h,-k), (h,k), (-h,k)),
          (b-a).length, material, detail, wear)

def lathe(c, axis, profile, material, detail=0.5, n=12,
          ellipse=(1.0,1.0), fixed=False, importance=1.0,
          minimum=None, cap=None, wear=1.0):
    c = Vector(c)
    u, v, w = basis(axis)
    profile = tuple(profile)
    count = len(profile)
    radius = max(p[1] for p in profile)
    seed = random.random()*19.0

    if fixed:
        lo = hi = floor = n
    else:
        lo = max(6, round(n*0.68)) if minimum is None else minimum
        hi = max(lo, round(n*1.30))
        floor = min(lo, 6)

    def make(sides):
        rings = []
        for p in profile:
            ring = []
            for j in range(sides):
                angle = TAU*j/sides + PI/sides
                ring.append(vertex(
                    c + w*p[0]
                    + u*(math.cos(angle)*p[1]*ellipse[0])
                    + v*(math.sin(angle)*p[1]*ellipse[1])))
            rings.append(ring)

        face(reversed(rings[0]), material, detail,
             wear=wear, seed=seed)
        face(rings[-1], cap if cap is not None else material,
             detail, wear=wear, seed=seed)
        mark_ring(rings[0])
        mark_ring(rings[-1])

        for i in range(count-1):
            p, q = profile[i], profile[i+1]
            mat = p[2] if len(p) > 2 else material
            dz = q[0]-p[0]
            dr = q[1]-p[1]
            smooth = not fixed and abs(dz) > abs(dr)*0.12
            if i > 0:
                prev = profile[i-1]
                a1 = math.atan2(p[1]-prev[1], p[0]-prev[0])
                a2 = math.atan2(dr, dz)
                if abs(a1-a2) > 0.67:
                    mark_ring(rings[i])

            # Only real shoulders and ends collect edge wear.
            span = math.hypot(dz, dr)
            bdr = [(0.0, span, 4.0, 4.0),
                   (0.0, span, 4.0, 4.0),
                   (span, 0.0, 4.0, 4.0),
                   (span, 0.0, 4.0, 4.0)]
            for j in range(sides):
                k = (j+1) % sides
                face((rings[i][j], rings[i][k],
                      rings[i+1][k], rings[i+1][j]),
                     mat, detail, smooth, bdr, wear, seed)

    weight = importance*(0.35+1.4*detail)*(0.08+radius)**0.52
    submit(make, lo, hi, 2*count, -4, weight, floor)

def cyl(c, axis, length, radius, material, detail=0.5, n=12,
        ellipse=(1.0,1.0), fixed=False, importance=1.0,
        minimum=None, wear=1.0):
    lathe(c, axis, ((-length*0.5, radius), (length*0.5, radius)),
          material, detail, n, ellipse, fixed, importance,
          minimum, wear=wear)

def rod(a, b, radius, material, detail=0.5, n=9,
        importance=1.0):
    a, b = Vector(a), Vector(b)
    cyl((a+b)*0.5, b-a, (b-a).length,
        radius, material, detail, n, importance=importance)

def nut(c, axis, radius=0.019, length=0.018,
        material=BOLT, detail=1.0):
    cyl(c, axis, length, radius, material, detail, 6,
        fixed=True, wear=1.25)

def bolt_circle(c, axis, radius, count, size=0.019,
                depth=0.018, material=BOLT, phase=0.0, detail=1.0):
    u, v, w = basis(axis)
    c = Vector(c)
    for i in range(count):
        a = phase + TAU*i/count
        nut(c + radius*(math.cos(a)*u+math.sin(a)*v),
            axis, size, depth, material, detail)

def rounded_path(points, radius, steps):
    pts = [Vector(p) for p in points]
    result = [pts[0]]
    for i in range(1, len(pts)-1):
        a, b, c = pts[i-1], pts[i], pts[i+1]
        d1, d2 = a-b, c-b
        t1 = d1.normalized()
        t2 = d2.normalized()
        dot = max(-1.0, min(1.0, t1.dot(t2)))
        theta = math.acos(dot)
        if abs(PI-theta) < 0.001 or theta < 0.001:
            result.append(b)
            continue
        dist = min(radius/max(0.001, math.tan(theta*0.5)),
                   d1.length*0.46, d2.length*0.46)
        p = b + t1*dist
        q = b + t2*dist
        r = dist*math.tan(theta*0.5)
        centre = b + (t1+t2).normalized()*(r/math.sin(theta*0.5))
        e0 = (p-centre).normalized()
        e1 = (q-centre).normalized()
        angle = math.acos(max(-1.0, min(1.0, e0.dot(e1))))
        perp = e1-e0*e0.dot(e1)
        if perp.length_squared < 1.0e-12:
            result.extend((p,q))
            continue
        perp.normalize()
        result.append(p)
        for j in range(1,steps+1):
            a = angle*j/steps
            result.append(centre+r*(e0*math.cos(a)+perp*math.sin(a)))
    result.append(pts[-1])
    return result

def tube(points, radius, material, detail=0.5, n=9, bend=0.0,
         steps=3, closed=False, radii=None, importance=1.0,
         minimum=None):
    pts = [Vector(p) for p in points]
    if bend > 0.0 and len(pts) > 2 and not closed:
        pts = rounded_path(pts, bend, steps)
    count = len(pts)
    radii = tuple(radii) if radii is not None else (radius,)*count
    assert len(radii) == count
    lo = max(5, round(n*0.68)) if minimum is None else minimum
    hi = max(lo, round(n*1.28))
    seed = random.random()*19.0

    def make(sides):
        rings = []
        previous = None
        tangents = []
        for i in range(count):
            if closed:
                t = (pts[(i+1)%count]-pts[(i-1)%count]).normalized()
            elif i == 0:
                t = (pts[1]-pts[0]).normalized()
            elif i == count-1:
                t = (pts[-1]-pts[-2]).normalized()
            else:
                t = ((pts[i]-pts[i-1]).normalized()
                     +(pts[i+1]-pts[i]).normalized()).normalized()
            tangents.append(t)

        if closed:
            ref = (pts[1]-pts[0]).cross(pts[2]-pts[1]).normalized()
        else:
            ref = basis(tangents[0])[0]

        for i, p in enumerate(pts):
            t = tangents[i]
            u = ref.copy() if previous is None else previous.copy()
            u -= t*u.dot(t)
            if u.length_squared < 1.0e-12:
                u = basis(t)[0]
            u.normalize()
            v = t.cross(u).normalized()
            previous = u.copy()
            ring = []
            for j in range(sides):
                a = TAU*j/sides
                ring.append(vertex(p + radii[i]*(
                    u*math.cos(a)+v*math.sin(a))))
            rings.append(ring)

        if not closed:
            face(reversed(rings[0]), material, detail, seed=seed)
            face(rings[-1], material, detail, seed=seed)
            mark_ring(rings[0])
            mark_ring(rings[-1])

        bdr = [(4.0,4.0,4.0,4.0)]*4
        for i in range(count if closed else count-1):
            k = (i+1)%count
            for j in range(sides):
                l = (j+1)%sides
                face((rings[i][j], rings[i][l],
                      rings[k][l], rings[k][j]),
                     material, detail, True, bdr, 0.55, seed)

    weight = importance*(0.45+detail)*(0.08+radius)**0.50
    submit(make, lo, hi, 2*count, 0 if closed else -4,
           weight, min(lo,5))

def wheel(c, radius, material=RED, detail=1.0):
    c = Vector(c)
    pts = [c+Vector((0, radius*math.cos(TAU*i/20),
                     radius*math.sin(TAU*i/20)))
           for i in range(20)]
    tube(pts, 0.015, material, detail, 7,
         closed=True, importance=2.2, minimum=5)
    for j in range(3):
        a = TAU*j/3+0.31
        end = c+Vector((0,radius*math.cos(a),radius*math.sin(a)))
        bar(c-X*0.017, end, 0.021, 0.025,
            material, detail, X)
    cyl(c-X*0.013, 0, 0.064, 0.038, material, detail, 10)
    nut(c+X*0.025, 0, 0.025, 0.020, BRASS, detail)

def bracket_xz(x, y, z, sx, sz, thickness, material, detail):
    poly = [(0,0), (sx,0), (0,sz)]
    if sx*sz < 0:
        poly.reverse()
    prism((x,y,z), X, Z, -Y, poly, thickness, material, detail)

def ribbed_drum(c, axis, length, root, crest, ribs,
                material, detail=0.5, n=14, ellipse=(1,1)):
    # A continuous casting with individual cooling fins.
    profile = [(-length*0.5, root*0.93),
               (-length*0.5+0.014, root)]
    pitch = (length-0.046)/ribs
    for i in range(ribs):
        a = -length*0.5+0.023+pitch*i
        profile.extend(((a,root),
                        (a+pitch*0.17,crest),
                        (a+pitch*0.43,crest)))
    profile.extend(((length*0.5-0.013,root),
                    (length*0.5,root*0.94)))
    lathe(c, axis, profile, material, detail, n,
          ellipse, importance=1.1, minimum=9)

# ---------------------------------------------------------------------------
# Hull, double bottom, floor plates and deckhead frames
# ---------------------------------------------------------------------------

box((0,-5.65,-2.93), (6.54,8.70,0.10), HULL, 0.15)

plate_edges = [-3.27,-2.20,-1.055,-0.835,0.835,1.055,2.20,3.27]
plate_rows = [-10.00,-9.67,-8.73,-7.79,-6.85,-5.91,
              -4.97,-4.03,-3.09,-2.15,-1.30]

for i in range(len(plate_edges)-1):
    a,b = plate_edges[i:i+2]
    if i in (2,4):
        box(((a+b)/2,-5.65,-2.864),
            (b-a-0.006,8.692,0.034), GUTTER, 1.0)
        for j in range(12):
            box(((a+b)/2,-1.94-0.71*j,-2.848),
                (0.16,0.57,0.013), GUTTER, 1.0)
        continue
    for j in range(len(plate_rows)-1):
        p,q = plate_rows[j:j+2]
        d = 1.0 if i in (1,5) or j < 3 else 0.5
        if i in (0,6) and 3 <= j <= 8:
            d = 0.25
        box(((a+b)/2,(p+q)/2,-2.863),
            (b-a-0.005,q-p-0.005,0.035), DECK, d)

for s in (-1,1):
    for x,width in ((1.06,0.05),(2.20,0.06)):
        box((s*x,-4.59,-2.847), (width,6.48,0.020), STEEL, 1.0)
    box((s*3.28,-5.65,-1.44), (0.10,8.70,2.88), WALL, 0.5)

for y in (-1.25,-10.05):
    box((0,y,-1.43), (6.60,0.10,2.84), WALL, 0.5)

frame_ys = [-1.57-0.90*j for j in range(10)]
beam_ys = [-1.38,-2.32,-3.25,-4.18,-5.12,-6.05,-8.85,-9.78]

for s in (-1,1):
    for y in frame_ys:
        box((s*3.16,y,-1.43), (0.17,0.08,2.84), FRAME, 0.27)
        box((s*3.07,y,-1.43), (0.022,0.16,2.84), FRAME_L, 0.5)

for y in beam_ys:
    box((0,y,-0.12), (6.45,0.08,0.21), FRAME, 0.20)
    box((0,y,-0.22), (6.45,0.16,0.022), FRAME_L, 0.24)
    for s in (-1,1):
        bracket_xz(s*3.16,y,-0.207,-s*0.225,-0.209,
                   0.047,FRAME,0.25)

for y in (-1.38,-9.92):
    for s in (-1,1):
        for x in (1.06,2.02,2.93):
            box((s*x,y,-1.45), (0.07,0.17,2.80), FRAME, 0.5)

# ---------------------------------------------------------------------------
# Overhead services
# ---------------------------------------------------------------------------

overhead = [
    (-2.80,0.100,P_BLUE,-2.55),
    (-2.52,0.070,P_YELLOW,-2.59),
    (-2.32,0.050,P_BLACK,-2.63),
    (-1.48,0.105,P_RED,-2.69),
    (-1.18,0.100,P_GREEN,-2.74),
    (-0.73,0.065,P_BLUE,-2.78),
    (-0.54,0.070,P_YELLOW,-2.83),
    (0.48,0.050,P_BLACK,-1.34),
    (0.62,0.055,P_RED,-1.36),
    (0.84,0.080,P_GREEN,-1.32),
    (2.57,0.110,P_BLUE,-1.37),
    (2.84,0.085,P_YELLOW,-1.41)
]

for i,(x,r,mat,first) in enumerate(overhead):
    # Short diversions clear both insulated turbo risers.
    if i in (7,8):
        inside = 0.085 if i == 7 else 0.222
        tube([(x,-1.298,-0.36),
              (x,-3.56,-0.36),
              (inside,-4.05,-0.36),
              (inside,-6.57,-0.36),
              (x,-7.05,-0.36),
              (x,-10.002,-0.36)],
             r,mat,0.26,12,0.135,3,importance=1.3)
    else:
        cyl((x,-5.65,-0.36),1,8.704,r,mat,0.25,14,
            importance=1.4,minimum=9)

    for j in range(6):
        y = first-1.65*j
        if y < -9.96 or (r < 0.060 and j%2):
            continue
        if i in (7,8) and -7.15 < y < -3.45:
            continue
        optional(77 if r >= 0.08 else 42)
        cyl((x,y,-0.36),1,0.038 if r < 0.09 else 0.046,
            r+0.020,ZINC if (i+j)%3 else IRON,
            0.28,12,importance=1.0)
        optional()

# Pipe suspension straps connect the runs to the T beams.
for x,r,mat,first in overhead:
    if x in (0.48,0.62):
        continue
    for y in (-2.32,-5.12,-8.85):
        optional(64)
        box((x,y,-0.273), (0.040,0.041,0.129), ZINC, 0.24)
        optional()

# Cable trays and their continuous suspension rails.
for s in (-1,1):
    cable_x = 1.765 if s > 0 else -1.945
    for cy in (-2.34,-4.07,-7.36):
        box((cable_x,cy,-0.545),
            (0.247,1.692,0.025),FRAME,0.20)
        for side in (-1,1):
            box((cable_x+side*0.119,cy,-0.564),
                (0.014,1.694,0.058),ZINC,0.23)
        for k in range(7):
            x = cable_x+(k-3)*0.032
            cyl((x,cy,-0.57),1,1.692,0.0155,
                CABLE if k not in (1,5) else RUBBER,
                0.22,6,fixed=True)
        for dy in (-0.69,0.69):
            box((cable_x,cy+dy,-0.587),
                (0.246,0.024,0.014),ZINC,0.25)
            box((cable_x+s*0.111,cy+dy,-0.376),
                (0.019,0.032,0.329),FRAME,0.20)

    box((cable_x+s*0.111,-5.105,-0.217),
        (0.045,7.54,0.029),FRAME,0.19)

# Enclosed deckhead fittings. Their mounting channels reach the beams.
for x in (1.43,-1.50):
    for y in (-2.32,-4.38,-6.52,-8.70):
        box((x,y,-0.31), (0.40,1.27,0.09),FRAME_L,0.24,
            0.025,2,0.008)
        box((x,y,-0.247), (0.108,1.026,0.046),FRAME,0.19)
        for dx in (-0.103,0.103):
            cyl((x+dx,y,-0.388),1,1.076,0.031,ENAMEL,0.26,9)
        for dy in (-0.56,0.56):
            box((x,y+dy,-0.379),
                (0.363,0.042,0.094),FRAME_L,0.26)

# ---------------------------------------------------------------------------
# Main diesel foundation and crankcase
# ---------------------------------------------------------------------------

head_ys = [-3.92,-4.50,-5.09,-5.68,-6.27,-6.86]
engine_start = -7.145
engine_end = -3.33
engine_mid = (engine_start+engine_end)*0.5

box((-0.02,engine_mid,-2.64),
    (1.75,engine_end-engine_start,0.40),
    GREEN_D,0.6,0.055,2,0.014,1.4,minimum=1)
box((0,-5.2575,-2.33),(1.62,3.775,0.12),
    IRON,0.65,0.035,2,0.010,1.3,minimum=1)

# The end casting is recessed behind the flywheel housing.
box((0,-5.185,-1.98),(1.57,3.54,1.23),
    GREEN,0.65,0.082,1,0.020,1.7,minimum=1)
box((0,-5.204,-1.489),(1.59,3.488,0.155),
    GREEN_D,0.6,0.032,2,0.009)

for s in (-1,1):
    box((s*0.785,-5.295,-2.457),(0.139,3.68,0.091),
        GREEN_L,0.65,0.016)
    box((s*0.747,-7.019,-1.991),(0.077,0.238,1.132),
        GREEN,0.9,0.022,3,0.008,1.5)
    for y in head_ys:
        box((s*0.77,y,-2.316),(0.19,0.469,0.063),
            GREEN_D,0.6)
        optional(85)
        box((s*0.790,y+0.246,-1.923),
            (0.059,0.045,0.677),GREEN_L,0.8)
        optional()

# Gasketed crankcase inspection doors.
for j,y in enumerate(head_ys):
    box((0.792,y,-1.945),(0.047,0.446,0.486),
        GREEN_D,1.0,0.055,0,0.008,2.0,minimum=1)
    box((0.818,y,-1.945),(0.021,0.382,0.405),
        GREEN_M,1.0,0.048,0,0.004,2.3,minimum=1)
    for dy in (-0.175,0.175):
        for dz in (-0.185,0.185):
            optional(111)
            nut((0.831,y+dy,-1.945+dz),0,
                0.0175,0.022,BOLT)
            optional()
    if j in (1,4):
        cyl((0.837,y,-1.945),0,0.049,0.093,IRON,1.0,14)
        cyl((0.865,y,-1.945),0,0.016,0.070,GREEN_D,1.0,14)
    else:
        optional(79)
        box((0.837,y,-1.933),(0.019,0.203,0.037),
            GREEN_L,1.0,0.012,0)
        optional()

cyl((0.807,-5.305,-2.266),1,3.65,0.042,STEEL,0.9,11)
for y in (-3.66,-4.79,-5.91,-6.99):
    box((0.809,y,-2.264),(0.109,0.039,0.117),
        GREEN_D,0.9)

# ---------------------------------------------------------------------------
# Engine end face, wholly inside the retained interface
# ---------------------------------------------------------------------------

# Main gear casting with a broad radiused shoulder.
box((0,-6.984,-1.536),(1.38,0.192,1.085),
    GREEN_D,1.0,0.145,3,0.025,3.0,minimum=2)
box((-0.062,-7.061,-1.280),(1.129,0.095,0.530),
    GREEN_M,1.0,0.112,3,0.016,3.4,minimum=2)

# Bell housing, gasket, cover and turned centre bearing.
# Axis 3 points toward the bow, along negative Y.
lathe((0,-6.947,-1.931),3,
      [(-0.080,0.515),
       (-0.020,0.595),
       (0.030,0.628),
       (0.089,0.628),
       (0.105,0.610)],
      GREEN_D,1.0,26,importance=4.5,minimum=20)

cyl((0,-7.059,-1.931),3,0.024,0.606,
    RUBBER,1.0,26,importance=3.5,minimum=20)

lathe((0,-7.074,-1.931),3,
      [(-0.012,0.594),
       (0.007,0.601),
       (0.025,0.590),
       (0.031,0.513),
       (0.047,0.480),
       (0.052,0.418)],
      GREEN_M,1.0,26,importance=5.0,minimum=22)

lathe((0,-7.117,-1.931),3,
      [(-0.012,0.250),
       (0.002,0.239),
       (0.013,0.204),
       (0.019,0.185)],
      GREEN_D,1.0,21,importance=3.2,minimum=16)
cyl((0,-7.137,-1.931),3,0.015,0.162,
    IRON,1.0,20,importance=2.4,minimum=14)
cyl((0,-7.143,-1.931),3,0.009,0.102,
    STEEL,1.0,18,importance=2.4,minimum=14)

# The bolt heads mount on the annular flange.
bolt_circle((0,-7.111,-1.931),3,0.554,14,
            0.024,0.026,BOLT,PI/14,1.0)

for j in range(8):
    a = TAU*j/8+0.12
    v = X*math.cos(a)+Z*math.sin(a)
    p = Vector((0,-7.125,-1.931))+v*0.204
    q = Vector((0,-7.117,-1.931))+v*0.444
    bar(p,q,0.027,0.042,GREEN_L,1.0,Y)

optional(114)
bolt_circle((0,-7.139,-1.931),3,0.138,6,
            0.014,0.016,BOLT,0.17,1.0)
optional()

# Offset cam gear, small accessory drive and governor cover.
for x,z,r in ((-0.275,-1.245,0.191),(0.173,-1.219,0.154)):
    lathe((x,-7.101,z),3,
          [(-0.027,r*0.96),
           (-0.006,r),
           (0.013,r),
           (0.025,r*0.86)],
          GREEN_L,1.0,18,importance=2.6,minimum=13)
    cyl((x,-7.129,z),3,0.017,r*0.47,IRON,1.0,15,
        importance=1.9)
    optional(110)
    bolt_circle((x,-7.130,z),3,r*0.76,5,
                0.013,0.017,BOLT,0.21,1.0)
    optional()

# Fuel lift pump and vertically mounted paired spin-on filters.
box((0.514,-7.029,-1.245),(0.274,0.175,0.184),
    GREEN_D,1.0,0.034,3,0.011,2.1,minimum=1)
for x in (0.440,0.592):
    lathe((x,-7.063,-1.462),2,
          [(-0.171,0.051),
           (-0.158,0.066),
           (-0.127,0.069),
           (0.117,0.069),
           (0.141,0.063)],
          CREAM,1.0,13,importance=2.4,minimum=10)
    cyl((x,-7.063,-1.322),2,0.040,0.074,
        IRON,1.0,12,importance=1.6)
    nut((x,-7.059,-1.144),2,0.019,0.026,BRASS)

# Port-side pump housing and hose unions.
lathe((-0.571,-7.036,-1.512),3,
      [(-0.057,0.100),
       (-0.018,0.131),
       (0.032,0.131),
       (0.056,0.110)],
      GEN,1.0,16,importance=2.4,minimum=12)
cyl((-0.571,-7.103,-1.512),3,0.031,0.093,
    GEN_L,1.0,14,importance=2.0)
nut((-0.571,-7.123,-1.512),3,0.034,0.025,BRASS)
optional(110)
bolt_circle((-0.571,-7.116,-1.512),3,0.076,4,
            0.012,0.018,BOLT,0.37)
optional()

tube([(-0.577,-7.025,-1.452),
      (-0.628,-7.041,-1.292),
      (-0.628,-7.045,-1.099),
      (-0.369,-7.045,-1.099),
      (-0.317,-7.045,-1.171)],
     0.020,COPPER,1.0,8,0.055,3,importance=1.7)
tube([(0.493,-7.044,-1.195),
      (0.493,-7.061,-1.038),
      (0.310,-7.061,-1.038),
      (0.310,-7.048,-1.194)],
     0.016,STEEL,1.0,8,0.047,3,importance=1.7)
tube([(-0.696,-6.863,-1.712),
      (-0.696,-7.071,-1.712),
      (-0.696,-7.071,-2.266),
      (-0.533,-7.070,-2.374),
      (-0.442,-7.064,-2.374)],
     0.025,RUBBER,1.0,9,0.061,3,importance=1.6)
for z in (-1.814,-2.167):
    box((-0.699,-7.069,z),(0.071,0.067,0.031),
        ZINC,1.0)
for x in (-0.548,-0.409,0.397):
    box((x,-7.043,-1.099 if x < 0 else -1.038),
        (0.025,0.052,0.055),ZINC,1.0)

# ---------------------------------------------------------------------------
# Six cylinder stations, rocker covers and individual service branches
# ---------------------------------------------------------------------------

for j,y in enumerate(head_ys):
    # The last head seats behind the upper gear case.
    depth = 0.563 if j < 5 else 0.392
    centre_y = y if j < 5 else -6.776
    box((-0.01,centre_y,-1.28),(1.40,depth,0.67),
        GREEN,0.75,0.046,2,0.013,1.65,minimum=1)
    box((-0.01,y,-0.966),(1.468,0.565,0.067),
        GREEN_D,0.75,0.045,2,0.009,1.4,minimum=1)
    box((-0.01,y,-0.925),(1.422,0.546,0.022),
        RUBBER,0.7,0.042,2,0.004,1.2)
    box((-0.01,y,-0.843),(1.414,0.535,0.174),
        GREEN_L,0.75,0.063,2,0.022,2.8,minimum=2)
    box((-0.01,y,-0.749),(1.30,0.478,0.043),
        GREEN_M,0.7,0.052,2,0.009,2.0,minimum=1)

    box((-0.76,y,-1.22),(0.112,0.249,0.288),
        GREEN_L,0.85,0.035,4,0.009,1.6)
    cyl((-0.838,y,-1.24),0,0.068,0.096,
        GREEN_D,0.9,12)

    for dy in (-0.164,0.164):
        cyl((-0.789,y+dy,-1.23),2,0.628,0.071,
            STEEL,0.85,10)
        optional(78)
        cyl((-0.789,y+dy,-1.008),2,0.068,0.081,
            GREEN_D,0.8,10)
        optional()

    for dx in (-0.578,0.578):
        for dy in (-0.159,0.159):
            optional(93)
            nut((dx-0.01,y+dy,-0.723),2,
                0.021,0.024,BOLT,0.75)
            optional()

    box((0.704,centre_y,-1.261),(0.142,0.292,0.261),
        GREEN_L,0.9,0.035,0,0.009,1.8)
    cyl((0.776,centre_y,-1.256),0,0.077,0.099,
        GREEN_D,0.9,12)
    nut((0.819,centre_y,-1.256),0,0.036,0.022,BRASS,0.9)

# Injector delivery lines with a clipped common return.
cyl((0.817,-5.293,-1.476),1,3.658,0.022,
    COPPER,0.95,9,importance=1.5)
cyl((0.837,-5.293,-1.546),1,3.658,0.017,
    CABLE,0.95,8,importance=1.4)
for j,y in enumerate(head_ys):
    cy = y if j < 5 else -6.776
    tube([(0.817,cy-0.089,-1.482),
          (0.846,cy-0.089,-1.378),
          (0.846,cy+0.061,-1.247),
          (0.784,cy+0.061,-1.237)],
         0.012,COPPER,0.95,7,0.032,2,importance=1.45)
    box((0.817,cy-0.166,-1.513),(0.072,0.029,0.121),
        ZINC,0.95)
    optional(85)
    nut((0.858,cy-0.166,-1.515),0,
        0.012,0.015,BOLT,0.95)
    optional()

for z,r,mat in ((-2.43,0.065,GREEN_D),
                (-1.52,0.045,STEEL),
                (-1.33,0.030,COPPER),
                (-1.44,0.025,ZINC)):
    cyl((-0.88,-5.307,z),1,3.664,r,mat,0.9,11)

for y in (-3.63,-4.47,-5.51,-6.50,-7.045):
    box((-0.855,y,-1.437),(0.137,0.032,0.280),
        GREEN_D,0.8)
    optional(76)
    nut((-0.927,y,-1.489),0,0.016,0.017,BOLT,0.9)
    optional()

# ---------------------------------------------------------------------------
# Oil coolers, governor, filters and service equipment
# ---------------------------------------------------------------------------

box((-0.96,-5.18,-2.48),(0.35,1.29,0.15),
    GREEN_D,0.75,0.028)
for cy,length in ((-4.84,0.45),(-5.75,0.49)):
    cyl((-0.93,cy,-2.15),1,length,0.224,
        GREEN,0.9,16,importance=1.7)
cyl((-0.93,-5.19,-2.15),1,0.39,0.137,GREEN_D,0.9,13)
cyl((-0.93,-5.419,-2.15),1,0.18,0.232,GREEN_L,0.9,15)
cyl((-0.93,-6.13,-2.15),1,0.28,0.229,GREEN_L,0.9,15)
for y in (-4.74,-4.98,-5.45,-5.80,-6.08):
    cyl((-0.93,y,-2.15),1,0.044,0.242,ZINC,0.9,15)
for y in (-4.68,-5.40,-6.04):
    box((-0.827,y,-2.149),(0.29,0.105,0.374),GREEN_D,0.6)

box((-0.85,-4.08,-1.72),(0.36,0.83,1.28),
    GREEN,0.95,0.054,4,0.016,1.8,minimum=1)
box((-0.85,-4.08,-1.057),(0.37,0.88,0.082),
    GREEN_L,0.85,0.027)
box((-1.033,-4.08,-1.73),(0.037,0.662,0.67),
    GREEN_D,1.0,0.048,4,0.008,1.8,minimum=1)

for y in (-4.08,-4.27):
    lathe((-1.05,y,-1.70),2,
          [(-0.215,0.063),(-0.192,0.084),
           (0.155,0.084),(0.165,0.090),(0.215,0.090)],
          CREAM,1.0,12,importance=1.65,minimum=9)

box((-0.925,-6.814,-1.55),(0.154,0.651,1.12),
    GREEN_D,0.85,0.042,4,0.010,1.6)
for y in (-6.64,-6.99):
    lathe((-1.03,y,-1.63),2,
          [(-0.205,0.076),(-0.178,0.114),
           (0.164,0.114),(0.205,0.105)],
          CREAM,1.0,14,importance=2.0,minimum=10)
    cyl((-1.03,y,-1.40),2,0.12,0.13,
        GREEN_L,0.95,13,importance=1.6)
    nut((-1.03,y,-1.329),2,0.027,0.034,BRASS)

box((-0.94,-5.39,-1.25),(0.21,1.69,0.76),
    GREEN_D,0.95,0.041,4,0.011,1.8,minimum=1)
box((-1.05,-5.39,-1.25),(0.047,1.64,0.72),
    STEEL,1.0,0.035,4,0.007,1.7)
box((-1.081,-5.39,-1.25),(0.033,1.60,0.70),
    CORE,1.0,0.029,4,0.005,1.8)
for y in (-4.609,-6.171):
    box((-1.097,y,-1.25),(0.027,0.045,0.697),
        GREEN_L,1.0)
for z in (-0.920,-1.58):
    box((-1.096,-5.39,z),(0.026,1.57,0.044),
        GREEN_L,1.0)
for y in (-4.61,-6.17):
    for z in (-0.935,-1.565):
        nut((-1.114,y,z),0,0.017,0.023,BOLT,1.0)

for y in (-4.85,-5.24,-5.62,-6.01):
    cyl((-1.068,y,-1.76),2,0.552,0.073,
        GREEN,0.9,11,(1.17,0.89))
    optional(80)
    cyl((-1.068,y,-1.991),2,0.047,0.091,ZINC,0.9,10)
    optional()

# ---------------------------------------------------------------------------
# Insulated exhaust manifold and steel terminal caps
# ---------------------------------------------------------------------------

# The longitudinal insulation is one continuous jacket.
# Its fine sectional joints are formed in the normal map.
cyl((0.03,-5.263,-0.67),1,3.651,0.202,
    LAG,0.65,25,importance=4.1,minimum=20)
for y in (-3.47,-3.91,-4.71,-5.51,-6.44,-7.064):
    cyl((0.03,y,-0.67),1,0.049,0.216,
        STEEL,0.7,22,importance=2.1,minimum=14)

# Rolled, closed stainless end cap at the visible engine interface.
lathe((0.03,-7.073,-0.67),3,
      [(-0.036,0.201),
       (-0.018,0.211),
       (0.007,0.215),
       (0.038,0.215),
       (0.057,0.205),
       (0.068,0.182)],
      STEEL,1.0,30,importance=5.3,minimum=24,cap=ZINC)
cyl((0.03,-7.142,-0.67),3,0.009,0.157,
    STEEL,1.0,26,importance=3.1,minimum=20)
optional(109)
bolt_circle((0.03,-7.142,-0.67),3,0.188,6,
            0.011,0.012,BOLT,0.12,1.0)
optional()

lathe((0.03,-3.453,-0.67),1,
      [(-0.043,0.201),(-0.020,0.211),
       (0.021,0.211),(0.034,0.190)],
      ZINC,0.65,22,importance=2.0,minimum=16)

# Turbocharger assemblies.
for y in (-4.36,-6.26):
    cyl((0.493,y,-0.84),0,0.236,0.295,
        IRON,0.75,19,importance=1.7)
    cyl((0.604,y,-0.84),0,0.252,0.306,
        GREEN_D,0.85,19,importance=1.6)
    lathe((0.643,y,-0.84),0,
          [(-0.091,0.293),(-0.048,0.321),
           (0.023,0.327),(0.068,0.287),
           (0.086,0.244),(0.091,0.204)],
          ZINC,0.95,21,importance=2.8,minimum=15)

    # Rounded compressor scroll with an increasing flow section.
    scroll = []
    sizes = []
    for j in range(21):
        t = j/20.0
        a = -0.25*PI+t*1.86*PI
        r = 0.202+0.021*t
        scroll.append((0.684,y+r*math.cos(a),
                       -0.84+r*math.sin(a)))
        sizes.append(0.061+0.051*t)
    tube(scroll,0.095,STEEL,0.98,11,radii=sizes,
         importance=3.5,minimum=8)

    lathe((0.742,y,-0.84),0,
          [(-0.030,0.163),(-0.009,0.164),
           (0.017,0.150),(0.027,0.130)],
          IRON,1.0,20,importance=2.4,minimum=14)
    cyl((0.768,y,-0.84),0,0.017,0.125,
        CORE,1.0,19,importance=2.0,minimum=14)
    cyl((0.781,y,-0.84),0,0.025,0.038,
        ZINC,1.0,12)

    optional(101)
    bolt_circle((0.749,y,-0.84),0,0.178,7,
                0.015,0.023,BOLT,0.19,0.95)
    optional()

    cyl((0.11,y,-0.60),0,0.714,0.101,
        LAG,0.6,16,importance=1.6)
    cyl((0.48,y,-0.333),2,0.628,0.139,
        LAG,0.55,23,importance=3.0,minimum=17)
    for z in (-0.50,-0.34,-0.19):
        cyl((0.48,y,z),2,0.040,0.153,
            STEEL,0.6,20,importance=2.0,minimum=14)

    # Steel closing ferrule replaces the exposed white polygonal end.
    lathe((0.48,y,-0.041),2,
          [(-0.037,0.139),
           (-0.021,0.149),
           (0.011,0.149),
           (0.028,0.143),
           (0.039,0.129)],
          STEEL,0.72,27,importance=3.8,minimum=21,cap=ZINC)
    cyl((0.48,y,-0.003),2,0.006,0.112,
        STEEL,0.7,25,importance=3.0,minimum=19)
    box((0.478,y,-0.991),(0.31,0.355,0.20),
        GREEN_D,0.65,0.03)

    # Oil feed and return, held against the cast pedestal.
    optional(89)
    tube([(0.737,y-0.166,-0.993),
          (0.789,y-0.166,-1.069),
          (0.789,y-0.240,-1.236),
          (0.744,y-0.240,-1.304)],
         0.016,COPPER,0.95,8,0.035,2,importance=1.3)
    box((0.776,y-0.226,-1.190),
        (0.053,0.059,0.029),ZINC,0.95)
    optional()

cyl((-0.70,-6.67,-0.82),1,0.920,0.187,
    GREEN_D,0.7,19,importance=1.9,minimum=13)
for i in range(15):
    y = -6.27-0.055*i
    optional(59)
    cyl((-0.70,y,-0.82),1,0.017,0.198,
        ZINC,0.7,14,importance=1.1)
    optional()
cyl((-0.42,-6.19,-0.81),0,0.565,0.158,
    GREEN_L,0.75,15)

for y in (-4.91,-5.15,-5.64,-5.88):
    cyl((-0.81,y,-0.759),1,0.082,0.18,
        GREEN,0.75,15,(1.82,1.0),importance=1.65)
for y in (-4.53,-6.41):
    cyl((-0.90,y,-1.15),2,1.15,0.041,STEEL,0.85,10)
    for z in (-0.69,-1.557):
        cyl((-0.90,y,z),2,0.076,0.057,BRASS,0.85,10)

# Service handrails.
for a,b in ((-3.42,-4.63),(-6.06,-7.115)):
    for y in (a,b):
        cyl((-1.00,y,-2.32),2,1.01,0.029,
            OCHRE,1.0,11,importance=1.8)
        box((-0.945,y,-2.727),(0.16,0.093,0.176),
            GREEN_D,0.85)
        optional(84)
        cyl((-1.00,y,-2.738),2,0.057,0.052,
            ZINC,0.95,10)
        optional()
    for z in (-2.32,-1.82):
        rod((-1,a+0.005,z),(-1,b-0.005,z),
            0.029,OCHRE,1.0,11,1.8)
    box((-1.00,(a+b)/2,-2.73),(0.05,abs(a-b),0.16),
        GREEN_D,0.85)

# ---------------------------------------------------------------------------
# Reduction gearbox and shaft-driven auxiliary
# ---------------------------------------------------------------------------

box((0,-3.02,-2.67),(1.35,1.32,0.32),
    GREEN_D,0.6,0.074,2,0.019,1.4,minimum=1)
lathe((0,-3.02,-2.19),1,
      [(-0.315,0.508),(-0.254,0.576),
       (-0.192,0.600),(0.189,0.600),
       (0.262,0.574),(0.315,0.507)],
      GREEN,0.8,25,importance=2.4,minimum=17)
cyl((0,-3.40,-2.19),1,0.267,0.544,
    GREEN_D,0.75,22,importance=1.8)
cyl((0,-2.75,-2.19),1,0.11,0.582,
    GREEN_L,0.85,24,importance=2.0)
cyl((0,-2.64,-2.19),1,0.123,0.460,
    GREEN_D,0.85,21,importance=1.8)
cyl((0,-2.52,-2.19),1,0.204,0.356,STEEL,0.85,20)
cyl((0,-2.32,-2.19),1,0.181,0.253,IRON,0.8,17)
cyl((0,-1.89,-2.19),1,1.142,0.132,BRIGHT,0.7,16)
cyl((0,-1.40,-2.19),1,0.226,0.295,GREEN_D,0.7,17)
cyl((0,-1.62,-2.19),1,0.224,0.226,ZINC,0.75,16)
box((0,-3.03,-1.76),(0.76,0.71,0.54),
    GREEN,0.8,0.080,2,0.019,1.9,minimum=1)
box((0,-3.03,-1.45),(0.83,0.66,0.092),
    GREEN_L,0.8,0.047,2,0.011,1.7,minimum=1)
optional(104)
bolt_circle((0,-2.688,-2.19),1,0.522,12,
            0.025,0.027,BOLT,0.10,0.85)
optional()

ribbed_drum((0,-1.986,-2.12),1,0.875,0.393,0.435,
            13,GEN,0.7,14,(0.807,1.0))
for y in (-1.53,-2.44):
    box((0,y,-2.30),(0.92,0.055,1.10),
        GEN_L,0.7,0.113,1,0.009,1.7,minimum=1)
for x in (-0.43,0.43):
    for z in (-2.47,-1.86):
        cyl((x,-1.98,z),1,0.921,0.022,STEEL,0.8,9)

# Original switchboard envelope. The retained three breakers are omitted.
box((0,-1.43,-1.38),(1.32,0.18,0.83),
    DARK,0.7,0.041,3,0.010,1.5)
box((0,-1.531,-1.38),(1.25,0.064,0.74),
    CABINET,0.95,0.030,3,0.007,1.8,minimum=1)
for x in (-0.60,0.60):
    for z in (-1.68,-1.08):
        optional(82)
        nut((x,-1.570,z),1,0.015,0.019,BOLT,0.9)
        optional()
for x in (0.46,0.40,0.34,-0.46,-0.52,-0.58):
    cyl((x,-1.44,-2.30),2,1.10,0.024,CABLE,0.5,8)

for s in (-1,1):
    x = 1.35*s
    cyl((x,-1.55,-1.51),2,2.60,0.136,
        V_BLUE if s > 0 else V_RED,0.75,17,
        importance=1.7,minimum=12)
    for z in (-2.651,-1.57,-0.47):
        cyl((x,-1.55,z),2,0.047,0.151,ZINC,0.7,14)
        box((x,-1.429,z),(0.169,0.245,0.061),FRAME,0.6)

# ---------------------------------------------------------------------------
# Two auxiliary generator sets
# ---------------------------------------------------------------------------

for gen_index,cy in enumerate((-3.38,-5.96)):
    motor_y = cy+0.72
    block_y = cy-0.29

    box((2.64,cy,-2.69),(1.08,2.34,0.32),
        GEN,0.7,0.051,2,0.013,1.5,minimum=1)
    box((2.64,cy,-2.535),(1.036,2.293,0.073),
        DARK,0.7,0.031)
    for x in (2.174,3.106):
        box((x,cy,-2.705),(0.096,2.288,0.242),
            GEN_L,0.8)
    for dy in (-0.91,-0.23,0.79):
        box((2.64,cy+dy,-2.513),(0.966,0.148,0.116),
            IRON,0.7)
        for x in (2.199,3.08):
            optional(81)
            nut((x,cy+dy,-2.445),2,0.026,0.029,BOLT,0.8)
            optional()

    box((2.64,block_y,-2.17),(0.92,1.58,0.80),
        GEN,0.85,0.077,2,0.018,1.9,minimum=1)
    box((2.64,block_y,-1.805),(0.944,1.519,0.091),
        GEN_L,0.85,0.043)
    box((2.64,block_y,-2.411),(0.955,1.515,0.129),
        GEN_L,0.8,0.034)

    ribbed_drum((2.64,motor_y,-2.14),1,
                0.715,0.404,0.436,11,GEN_L,0.8,15)
    cyl((2.64,motor_y+0.363,-2.14),1,0.055,
        0.383,DARK,0.8,18,importance=1.6)
    cyl((2.64,motor_y+0.395,-2.14),1,0.035,
        0.324,CORE,0.8,18,importance=1.6)
    cyl((2.64,motor_y+0.419,-2.14),1,0.032,
        0.128,GEN,0.8,15)
    cyl((2.64,motor_y-0.358,-2.14),1,0.069,
        0.421,DARK,0.75,18)
    box((2.64,motor_y,-1.772),(0.448,0.421,0.184),
        GEN,0.75,0.042)
    box((2.64,motor_y,-1.675),(0.471,0.445,0.039),
        GEN_L,0.75,0.028)

    for k in range(4):
        y = cy+0.13-k*0.32
        box((2.62,y,-1.69),(0.89,0.296,0.18),
            GEN_L,0.85,0.039,2,0.012,1.8,minimum=1)
        box((2.62,y,-1.592),(0.811,0.267,0.032),
            GEN,0.85,0.029)
        cyl((2.50,y,-1.54),0,0.31,0.063,
            ZINC,0.9,10,(0.86,1.07))
        lathe((2.21,y,-2.06),2,
              [(-0.165,0.063),(-0.146,0.087),
               (0.130,0.087),(0.155,0.078)],
              CREAM,1.0,12,importance=1.8,minimum=9)
        cyl((2.21,y,-1.902),2,0.048,0.094,
            GEN_L,0.95,11)
        box((2.244,y,-1.905),(0.160,0.111,0.071),
            GEN_L,0.85)
        for x in (2.305,2.932):
            optional(82)
            nut((x,y,-1.569),2,0.019,0.019,BOLT,0.85)
            optional()

    cyl((2.35,cy-0.20,-1.51),1,1.49,0.081,
        GREEN_D,0.85,13)
    cyl((2.35,cy+0.49,-0.78),2,1.51,0.090,
        V_RED,0.6,15,importance=1.5,minimum=10)
    for z in (-1.411,-0.87,-0.33):
        cyl((2.35,cy+0.49,z),2,0.055,0.108,ZINC,0.6,12)

    box((2.14,cy-0.07,-1.51),(0.16,0.92,0.27),
        GEN_L,1.0,0.032,4,0.008,2.0,minimum=1)
    box((2.058,cy-0.07,-1.51),(0.024,0.824,0.207),
        CABINET,1.0,0.022,4,0.004,1.9)

    box((3.01,cy,-1.05),(0.13,1.51,0.63),
        GEN,0.6,0.029,4)
    box((2.941,cy,-1.05),(0.023,1.456,0.569),
        CORE,0.7)
    for j in range(11):
        z = -1.31+0.049*j
        box((2.930,cy,z),(0.071,1.441,0.019),
            GEN_L,0.7)
    for dy in (-0.655,0.655):
        box((3.057,cy+dy,-1.05),(0.092,0.079,0.767),
            FRAME,0.45)
    for dy in (-0.58,0.58):
        box((2.985,cy+dy,-1.414),(0.099,0.097,0.24),
            GEN_D,0.5)

    tube([(2.252,cy-0.81,-2.339),
          (2.148,cy-0.81,-2.339),
          (2.148,cy+0.32,-2.339),
          (2.302,cy+0.32,-2.339)],
         0.021,STEEL,0.95,9,0.069,3,importance=1.4)
    for dy in (-0.71,-0.19,0.26):
        box((2.172,cy+dy,-2.339),(0.087,0.035,0.069),
            GEN_L,0.95)

    optional(89)
    tube([(2.211,cy-0.81,-1.902),
          (2.146,cy-0.81,-1.820),
          (2.146,cy+0.16,-1.820),
          (2.251,cy+0.16,-1.815)],
         0.014,COPPER,0.95,8,0.042,2)
    optional()

# ---------------------------------------------------------------------------
# Starboard service tanks and fitted cabinets
# ---------------------------------------------------------------------------

# Absolute elevations come from the old vessel geometry.
# The tank tops are at -0.620, the door tops at -0.669.
# The vent pipes are separate overhead connections.

tank_ys = (-4.49,-5.31,-6.13,-6.95)
for i,y in enumerate(tank_ys):
    box((-2.97,y,-1.73),(1.09,0.804,2.22),
        TANK,0.4,0.051,2,0.012,1.5,minimum=1)
    box((-2.435,y,-1.73),(0.092,0.798,2.176),
        DARK,0.75,0.027,0,0.007,1.4)
    box((-2.410,y,-1.72),(0.082,0.780,2.102),
        CABINET,1.0,0.024,0,0.008,2.2,minimum=1)
    box((-2.44,y,-2.74),(0.151,0.79,0.16),
        GREEN_D,0.85)

    for z in (-2.54,-2.48,-2.42,-2.36,-2.30,-2.18):
        box((-2.357,y,z),(0.049,0.531,0.021),
            FRAME,1.0)

    for z in (-0.868,-1.668,-2.524):
        cyl((-2.37,y+0.372,z),2,0.104,0.018,
            ZINC,1.0,9)
    for z in (-0.986,-2.093):
        box((-2.351,y-0.321,z),(0.036,0.061,0.113),
            IRON,1.0,0.012,0,0.004,1.6)
        nut((-2.329,y-0.321,z),0,0.020,0.022,BOLT)

    for dy in (-0.19,0.19):
        cyl((-2.62,y+dy,-0.37),2,0.542,0.039,
            V_FUEL if dy < 0 else V_BLUE,0.4,10)
        cyl((-2.62,y+dy,-0.608),2,0.056,0.063,
            BRASS,0.55,11)

    # Plain recessed electrical access lid.
    if i == 1:
        box((-2.324,y,-1.28),(0.097,0.354,0.537),
            DARK,1.0,0.038,0,0.010,1.9,minimum=1)
        box((-2.268,y,-1.28),(0.019,0.316,0.491),
            CABINET,1.0,0.022,0,0.004,1.8)

# ---------------------------------------------------------------------------
# Transfer manifold and pump pair
# ---------------------------------------------------------------------------

# The support base ends at -2.575, pump beds at -2.225,
# and the capped original risers at -0.825.
box((-3.08,-2.71,-1.67),(0.12,2.56,2.34),FRAME,0.55)
box((-2.95,-2.72,-2.71),(1.15,2.52,0.27),
    GREEN_D,0.7,0.056,2,0.014,1.5,minimum=1)
cyl((-2.72,-2.63,-2.11),1,2.602,0.115,
    P_BLUE,0.85,16,importance=1.9,minimum=12)
for y in (-1.64,-2.80,-3.78):
    cyl((-2.72,y,-2.11),1,0.051,0.155,
        ZINC,0.9,15,importance=1.5)

for index,y in enumerate((-2.23,-3.25)):
    mat = V_BLUE if index == 0 else V_FUEL
    box((-2.66,y,-2.40),(0.60,0.71,0.35),
        GEN,0.95,0.049,2,0.014,1.9,minimum=1)
    box((-2.66,y,-2.578),(0.65,0.75,0.060),
        IRON,0.85)
    for z in (-2.49,-2.43,-2.37,-2.31):
        box((-2.35,y,z),(0.051,0.55,0.031),GEN_L,1.0)

    lathe((-2.557,y,-2.254),0,
          [(-0.24,0.133),(-0.151,0.188),
           (0.105,0.189),(0.152,0.155),
           (0.184,0.114)],
          GEN_L,1.0,17,importance=2.4,minimum=12)
    cyl((-2.381,y,-2.254),0,0.047,0.129,
        GREEN_D,1.0,15,importance=1.6)
    optional(107)
    bolt_circle((-2.351,y,-2.254),0,0.098,6,
                0.013,0.022,BOLT,0.15,1.0)
    optional()

    cyl((-2.55,y,-1.53),2,1.410,0.110,
        mat,0.95,17,importance=2.0,minimum=12)
    for z in (-2.17,-1.92,-1.24,-0.89):
        cyl((-2.55,y,z),2,0.059,0.136,
            ZINC,0.95,16,importance=1.6,minimum=10)

    lathe((-2.509,y,-1.52),2,
          [(-0.265,0.112),(-0.214,0.143),
           (-0.118,0.179),(0.102,0.182),
           (0.194,0.147),(0.265,0.111)],
          GREEN if index == 0 else BUFF,
          1.0,17,(0.82,1.0),importance=2.4,minimum=12)
    cyl((-2.405,y,-1.52),0,0.165,0.137,
        IRON,1.0,15,importance=1.8)
    cyl((-2.316,y,-1.52),0,0.083,0.111,
        BRASS,1.0,14,importance=1.6)
    cyl((-2.263,y,-1.52),0,0.106,0.024,
        BRIGHT,1.0,10)
    wheel((-2.225,y,-1.52),0.133,
          RED if index == 0 else OCHRE)

    cyl((-2.428,y,-1.05),0,0.078,0.132,
        GREEN_D,0.95,14)
    cyl((-2.393,y,-1.05),0,0.029,0.109,
        ZINC,0.95,14)

    # The return elbow remains below the old riser top.
    tube([(-2.55,y,-1.034),
          (-2.55,y,-0.909),
          (-2.84,y,-0.909),
          (-3.038,y,-0.967)],
         0.061,mat,0.8,12,0.085,3,importance=1.6)
    box((-2.939,y,-1.586),(0.258,0.116,0.197),
        FRAME,0.7)
    cyl((-2.803,y,-1.586),0,0.279,0.058,
        ZINC,0.75,10)

for y in (-1.68,-3.77):
    box((-2.98,y,-0.93),(0.072,0.221,0.349),
        GREEN_D,0.6,0.024,0)

# ---------------------------------------------------------------------------
# Workbench and permanently mounted vice
# ---------------------------------------------------------------------------

# Work surface and backboard retain the old top elevations of -1.900
# and -0.560 respectively. All bench equipment seats on that work surface.
box((-2.84,-8.53,-2.401),(0.85,1.78,0.879),
    GREEN_D,0.8,0.036,2,0.011,1.5,minimum=1)
box((-2.79,-8.53,-1.94),(1.00,1.92,0.080),
    STEEL,1.0,0.023,2,0.008,2.1,minimum=2)
box((-2.792,-8.53,-1.987),(0.991,1.90,0.032),
    DARK,0.9)
box((-3.00,-8.53,-1.23),(0.071,1.83,1.34),
    FRAME,0.85,0.033,0,0.008,1.6,minimum=1)

for y in (-8.10,-8.96):
    for z in (-2.66,-2.48,-2.29,-2.11):
        box((-2.40,y,z),(0.052,0.82,0.16),
            GEN_L,1.0,0.016,0,0.005,1.6)
        box((-2.366,y,z+0.022),(0.022,0.311,0.046),
            DARK,1.0)
        box((-2.348,y,z+0.037),(0.024,0.294,0.026),
            STEEL,1.0,0.008,1,0.003,1.5)

for j in range(12):
    box((-2.95,-8.53,-1.79+0.106*j),
        (0.021,1.77,0.021),ZINC,0.8)
for y in (-7.68,-9.38):
    box((-2.936,y,-1.23),(0.047,0.042,1.31),
        FRAME_L,0.85)

box((-2.59,-8.92,-1.862),(0.255,0.435,0.092),
    IRON,1.0,0.027,2,0.008,1.8,minimum=1)
box((-2.59,-8.92,-1.789),(0.221,0.401,0.095),
    GEN,1.0,0.024,2,0.007,1.7)
cyl((-2.65,-8.91,-1.68),1,0.410,0.091,
    GEN,1.0,14,importance=1.6)
for y in (-9.056,-8.765):
    box((-2.601,y,-1.681),(0.246,0.095,0.183),
        GEN_L,1.0,0.022,1,0.006,1.7)
    box((-2.602,y,-1.598),(0.246,0.095,0.039),
        STEEL,1.0)
cyl((-2.65,-9.140,-1.68),1,0.092,0.045,
    BRIGHT,1.0,11)
rod((-2.751,-9.179,-1.733),(-2.55,-9.179,-1.625),
    0.012,BRIGHT,1.0,9)

for y in (-9.065,-8.77):
    for x in (-2.68,-2.49):
        optional(87)
        nut((x,y,-1.808),2,0.018,0.023,BOLT)
        optional()

for y in (-7.91,-8.13,-8.35):
    cyl((-2.64,y,-1.79),2,0.220,0.070,
        GREEN_D,0.95,12)
    cyl((-2.64,y,-1.686),2,0.040,0.075,
        ZINC,0.95,12)
    box((-2.804,y,-1.794),(0.32,0.065,0.079),
        FRAME,0.75)

# ---------------------------------------------------------------------------
# Companionway and escape ladder
# ---------------------------------------------------------------------------

steps_yz = [
    (-8.57,-2.64),(-8.40,-2.42),(-8.24,-2.21),
    (-8.07,-1.99),(-7.90,-1.78),(-7.73,-1.57),
    (-7.57,-1.35),(-7.40,-1.14),(-7.23,-0.92),
    (-7.07,-0.71)
]

for i,(y,z) in enumerate(steps_yz):
    thickness = 0.060 if i < 6 else 0.070
    box((1.68,y,z),(1.13,0.23,thickness),
        TREAD,1.0,0.012,2,0.004,1.7)
    box((1.68,y-0.117,z+0.004),(1.12,0.023,0.042),
        STEEL,1.0,0.006,0,0.003,1.6)
    for x in (1.145,2.215):
        optional(94)
        nut((x,y-0.044,z+thickness*0.5+0.004),
            2,0.015,0.017,BOLT)
        optional()

for x in (1.14,2.22):
    bar((x,-8.656,-2.772),(x,-7.017,-0.664),
        0.064,0.132,FRAME,1.0,X)
    box((x,-8.628,-2.812),(0.094,0.189,0.067),
        FRAME,1.0)
    tube([(x,-8.698,-2.781),
          (x,-8.698,-1.806),
          (x,-7.428,-0.210),
          (x,-7.428,-1.193)],
         0.032,OCHRE,1.0,12,0.117,5,
         importance=3.0,minimum=9)
    cyl((x,-7.80,-1.16),2,0.94,0.029,
        OCHRE,1.0,12,importance=2.1,minimum=8)
    for y,z in ((-8.696,-2.661),(-7.80,-1.597),
                (-7.43,-1.164)):
        cyl((x,y,z),2,0.091,0.041,ZINC,1.0,11)

for x in (-0.485,0.485):
    cyl((x,-9.87,-1.44),2,2.51,0.030,
        OCHRE,1.0,12,importance=2.0,minimum=8)
    for z in (-2.58,-1.57,-0.385):
        box((x,-9.937,z),(0.061,0.145,0.086),FRAME,0.9)
        box((x,-9.990,z),(0.129,0.033,0.136),ZINC,0.8)
        optional(83)
        nut((x,-9.968,z),1,0.018,0.024,BOLT,0.9)
        optional()

for z in (-2.59,-2.33,-2.06,-1.79,-1.53,-1.27,-1.00,-0.73,-0.47):
    cyl((0,-9.87,z),0,0.97,0.025,
        STEEL,1.0,11,importance=1.8,minimum=8)

# Bulkhead junction boxes with uninterrupted lids.
for y,direction in ((-1.34,-1),(-9.96,1)):
    for x in (-0.76,0.76):
        box((x,y,-1.02),(0.241,0.082,0.372),
            DARK,0.8,0.039,1,0.009,1.5)
        box((x,y+direction*0.044,-1.02),
            (0.195,0.027,0.319),BUFF,0.9,
            0.031,1,0.005,1.5)
        for z in (-1.142,-0.898):
            optional(75)
            nut((x,y+direction*0.063,z),1,
                0.013,0.017,BOLT,0.9)
            optional()

# Floor panel retaining fasteners.
for x in (-1.17,1.17,-2.08,2.08):
    for y in (-2.15,-3.09,-4.03,-4.97,-5.91,-6.85,
              -7.79,-8.73,-9.67):
        optional(57)
        nut((x,y+0.046,-2.843),2,0.014,0.014,BOLT,1.0)
        optional()

# ---------------------------------------------------------------------------
# Exact triangle allocation
# ---------------------------------------------------------------------------

def cost(job, n=None):
    return job["rate"]*(job["n"] if n is None else n)+job["constant"]

mandatory = [j for j in jobs if not j["priority"]]
for j in mandatory:
    j["active"] = True

used = sum(cost(j) for j in mandatory)

# Reduce the least visible subdivision floors first if required.
# High-value silhouettes and exposed bevels are preserved preferentially.
while used > LIMIT:
    choice = None
    lowest = 1.0e30
    for j in mandatory:
        if j["n"] <= j["floor"] or j["rate"] == 0:
            continue
        score = j["weight"]/(j["rate"]**0.55)
        if j["rate"] == 16 and j["n"] == 1:
            score *= 2.0
        if score < lowest:
            lowest = score
            choice = j
    if choice is None:
        break
    choice["n"] -= 1
    used -= choice["rate"]

assert used <= LIMIT, "Core geometry exceeds triangle limit"

groups = {}
for j in jobs:
    if j["priority"]:
        groups.setdefault(j["group"],[]).append(j)

ordered_groups = sorted(groups.values(),
                        key=lambda g:(-g[0]["priority"],g[0]["group"]))

# Reserve space for curved fittings and tangible edge bevels.
remaining = LIMIT-used
reserve = int(remaining*0.42)
for batch in ordered_groups:
    batch_cost = sum(cost(j) for j in batch)
    if used+batch_cost <= LIMIT-reserve:
        for j in batch:
            j["active"] = True
        used += batch_cost

active = [j for j in jobs if j["active"]]

while True:
    best = None
    best_score = -1.0
    for j in active:
        n = j["n"]
        if n >= j["hi"] or j["rate"] == 0:
            continue
        if used+j["rate"] > LIMIT:
            continue

        if j["constant"] == 12 and j["rate"] == 16:
            value = j["weight"]*(1.5,0.96,0.62)[n]/5.4
        else:
            value = (j["weight"]*(j["hi"]/max(n,1))**2
                     /(j["rate"]**0.62))
        if value > best_score:
            best_score = value
            best = j

    if best is None:
        break
    best["n"] += 1
    used += best["rate"]

for batch in ordered_groups:
    if batch[0]["active"]:
        continue
    batch_cost = sum(cost(j) for j in batch)
    if used+batch_cost <= LIMIT:
        for j in batch:
            j["active"] = True
        used += batch_cost

for j in jobs:
    if j["active"]:
        j["make"](j["n"])

triangles = sum(len(f)-2 for f in faces)
assert triangles == used
assert triangles <= LIMIT

# ---------------------------------------------------------------------------
# One mesh with face and corner data for the shared bakeable surface
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("NorthboundEngine")
mesh.from_pydata(verts,[],faces)
mesh.update()

obj = bpy.data.objects.new("NorthboundEngine",mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0,0.0,0.0)

for poly,data in zip(mesh.polygons,face_data):
    poly.use_smooth = data[2]

if mesh.attributes.get("sharp_edge") is None:
    mesh.attributes.new("sharp_edge",'BOOLEAN','EDGE')

for name,kind,domain in (
    ("detail",'FLOAT','FACE'),
    ("coat",'FLOAT_COLOR','FACE'),
    ("surface_data",'FLOAT_VECTOR','FACE'),
    ("pipe_paint",'FLOAT_COLOR','FACE'),
    ("wear_data",'FLOAT_VECTOR','FACE'),
    ("edge_a",'FLOAT_VECTOR','CORNER'),
    ("edge_b",'FLOAT_VECTOR','CORNER'),
    ("gravity_data",'FLOAT_VECTOR','CORNER')
):
    mesh.attributes.new(name,kind,domain)

sharp_attr = mesh.attributes["sharp_edge"]
for edge in mesh.edges:
    a,b = edge.vertices
    sharp_attr.data[edge.index].value = (min(a,b),max(a,b)) in sharp

detail_attr = mesh.attributes["detail"]
coat_attr = mesh.attributes["coat"]
spec_attr = mesh.attributes["surface_data"]
ring_attr = mesh.attributes["pipe_paint"]
wear_attr = mesh.attributes["wear_data"]
edge_a = mesh.attributes["edge_a"]
edge_b = mesh.attributes["edge_b"]
gravity_attr = mesh.attributes["gravity_data"]

for poly,data in zip(mesh.polygons,face_data):
    mat,detail,smooth,border,gravity,wear,seed = data
    rgb,metal,rough,kind,band = mat
    i = poly.index
    detail_attr.data[i].value = detail
    coat_attr.data[i].color = (*rgb,1.0)
    spec_attr.data[i].vector = (metal,rough,kind)
    ring_attr.data[i].color = (*band,1.0)
    wear_attr.data[i].vector = (wear,seed,1.0 if smooth else 0.0)
    for li,dist,g in zip(poly.loop_indices,border,gravity):
        edge_a.data[li].vector = (dist[0],dist[1],0.0)
        edge_b.data[li].vector = (dist[2],dist[3],0.0)
        gravity_attr.data[li].vector = (g[0],g[1],0.0)

mesh.update()

# ---------------------------------------------------------------------------
# Shared weathered marine surface
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("NorthboundEngine_Surface")
material.use_nodes = True
mesh.materials.append(material)
tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_index = 0

def node(node_type,name=None):
    global node_index
    nd = nodes.new(node_type)
    if name:
        nd.name = name
        nd.label = name
    nd.location = ((node_index%18)*205-2100,
                   -(node_index//18)*225)
    node_index += 1
    return nd

def connect(socket,value):
    if hasattr(value,"is_output"):
        links.new(value,socket)
    else:
        socket.default_value = value

def scalar(operation,a,b=None,clamp=False):
    nd = node("ShaderNodeMath")
    nd.operation = operation
    nd.use_clamp = clamp
    connect(nd.inputs[0],a)
    if b is not None:
        connect(nd.inputs[1],b)
    return nd.outputs[0]

def add(a,b):
    return scalar('ADD',a,b)

def sub(a,b):
    return scalar('SUBTRACT',a,b)

def mul(a,b):
    return scalar('MULTIPLY',a,b)

def div(a,b):
    return scalar('DIVIDE',a,b)

def absolute(a):
    return scalar('ABSOLUTE',a)

def maximum(a,b):
    return scalar('MAXIMUM',a,b)

def minimum(a,b):
    return scalar('MINIMUM',a,b)

def inverse(a):
    return sub(1.0,a)

def saturate(a):
    return scalar('MULTIPLY',a,1.0,True)

def greater(a,b):
    return scalar('GREATER_THAN',a,b)

def less(a,b):
    return scalar('LESS_THAN',a,b)

def fract(a):
    return scalar('FRACT',a)

def sine(a):
    return scalar('SINE',a)

def cosine(a):
    return scalar('COSINE',a)

def floor_value(a):
    return scalar('FLOOR',a)

def remap(a,lo,hi):
    return saturate(div(sub(a,lo),hi-lo))

def mix_scalar(f,a,b):
    return add(a,mul(f,sub(b,a)))

def rgba(r,g,b):
    return (r,g,b,1.0)

def color_mix(f,a,b,blend='MIX'):
    nd = node("ShaderNodeMix")
    nd.data_type = 'RGBA'
    nd.blend_type = blend
    nd.clamp_factor = True
    connect(nd.inputs[0],f)
    connect(nd.inputs[6],a)
    connect(nd.inputs[7],b)
    return nd.outputs[2]

def vector_math(operation,a,b):
    nd = node("ShaderNodeVectorMath")
    nd.operation = operation
    connect(nd.inputs[0],a)
    connect(nd.inputs[1],b)
    return nd.outputs[0]

def combine(x,y,z):
    nd = node("ShaderNodeCombineXYZ")
    connect(nd.inputs[0],x)
    connect(nd.inputs[1],y)
    connect(nd.inputs[2],z)
    return nd.outputs[0]

def separate(v):
    nd = node("ShaderNodeSeparateXYZ")
    connect(nd.inputs[0],v)
    return tuple(nd.outputs[i] for i in range(3))

def attribute(name,output):
    nd = node("ShaderNodeAttribute",name)
    nd.attribute_name = name
    return nd.outputs[output]

def noise(v,scale,detail=3.0,rough=0.63,distortion=0.0,name=None):
    nd = node("ShaderNodeTexNoise",name)
    nd.noise_dimensions = '3D'
    connect(nd.inputs["Vector"],v)
    nd.inputs["Scale"].default_value = scale
    nd.inputs["Detail"].default_value = detail
    nd.inputs["Roughness"].default_value = rough
    nd.inputs["Distortion"].default_value = distortion
    return nd.outputs["Fac"]

def kind_mask(k):
    return less(absolute(sub(kind,float(k))),0.25)

def periodic_distance(a):
    return absolute(sub(fract(a),0.5))

def line_mask(distance,width,feather):
    return inverse(remap(absolute(distance),width,width+feather))

def smooth_bar(coord,half_width,feather):
    return line_mask(coord,half_width,feather)

def band_mask(coord,period,phase):
    d = periodic_distance(add(div(coord,period),phase))
    wide = inverse(remap(d,0.0350,0.0358))
    narrow = inverse(remap(absolute(sub(d,0.057)),0.0060,0.0068))
    return maximum(wide,narrow)

coord = node("ShaderNodeTexCoord","Original vessel coordinates").outputs["Object"]
x,y,z = separate(coord)
coat = attribute("coat","Color")
metal,rough,kind = separate(attribute("surface_data","Vector"))
pipe_color = attribute("pipe_paint","Color")
wear_strength,seed,smooth_surface = separate(
    attribute("wear_data","Vector"))
ea0,ea1,_ = separate(attribute("edge_a","Vector"))
eb0,eb1,_ = separate(attribute("edge_b","Vector"))
drop,rise,_ = separate(attribute("gravity_data","Vector"))

side_distance = minimum(ea0,ea1)
end_distance = minimum(eb0,eb1)
edge_distance = minimum(side_distance,end_distance)
geometry = node("ShaderNodeNewGeometry","Surface direction")
nx,ny,nz = separate(geometry.outputs["Normal"])

upward = remap(nz,0.70,0.96)
vertical = inverse(remap(absolute(nz),0.24,0.72))
flat_vertical = mul(vertical,inverse(smooth_surface))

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
is_handle = kind_mask(11)
is_bolt = kind_mask(12)
is_pipe = maximum(is_pipe_y,is_pipe_z)
is_floor = maximum(is_deck,is_gutter)
is_soft = maximum(is_lag,maximum(is_rubber,is_cable))
paintable = mul(inverse(is_soft),inverse(is_core))
painted = mul(paintable,inverse(maximum(is_steel,is_bolt)))

# ---------------------------------------------------------------------------
# Multiscale finish variation
# ---------------------------------------------------------------------------

large = noise(coord,0.66,3.8,0.61,0.19,"Long term chalking")
medium = noise(coord,3.65,4.2,0.65,0.31,"Uneven old enamel")
fine = noise(coord,28.7,3.5,0.69,0.16,"Corrosion breakup")
micro = noise(coord,163.0,2.8,0.66,0.07,"Rolled steel grain")
chips = noise(coord,72.0,3.3,0.71,0.28,"Fractured paint edges")

gravity_coord = vector_math('MULTIPLY',coord,(19.3,18.7,0.96))
gravity_coord = vector_math('ADD',gravity_coord,(13.72,-3.47,7.12))
gravity_noise = noise(gravity_coord,1.22,3.1,0.62,0.23,
                      "Gravity aligned wash")

scratch_coord = vector_math('MULTIPLY',coord,(3.1,74.0,42.0))
scratch_coord = vector_math('ADD',scratch_coord,(4.1,-7.3,11.2))
scratches = noise(scratch_coord,3.5,2.0,0.58,0.08,
                  "Directional scuffing")

# Identification bands use undistorted axial coordinates.
# Constant per-component phase prevents around-pipe slant or smearing.
band_phase = add(0.21,mul(fract(mul(seed,0.317)),0.32))
bands_y = band_mask(y,1.649,band_phase)
bands_z = band_mask(z,0.831,band_phase)
bands = maximum(mul(is_pipe_y,bands_y),mul(is_pipe_z,bands_z))

# Broad quiet fields of faded paint.
fade = remap(add(mul(large,0.74),mul(medium,0.26)),0.28,0.76)
base = color_mix(mul(fade,0.105),coat,
                 rgba(0.76,0.78,0.73),'MULTIPLY')
chalk = mul(remap(large,0.43,0.80),painted)
base = color_mix(mul(chalk,0.085),base,rgba(0.67,0.69,0.62))

# Sparse soft-edged roller repairs.
roller_coord = vector_math('MULTIPLY',coord,(1.83,1.64,1.20))
roller = noise(roller_coord,1.6,2.0,0.50,0.26,
               "Soft roller patch boundaries")
roller_fibre = noise(vector_math('MULTIPLY',coord,(8.1,8.2,1.4)),
                     2.1,2.0,0.55,0.08,"Roller naps")
patch = remap(add(roller,mul(sub(roller_fibre,0.5),0.071)),0.625,0.680)
patch = mul(patch,mul(painted,remap(large,0.31,0.65)))
base = color_mix(mul(patch,0.63),base,
                 rgba(1.105,1.074,1.043),'MULTIPLY')

# Uniform paint boundaries with ordinary enamel variation inside the bands.
base = color_mix(bands,base,pipe_color)
base = color_mix(mul(bands,mul(sub(1.0,large),0.055)),
                 base,rgba(0.82,0.83,0.80),'MULTIPLY')

# ---------------------------------------------------------------------------
# Hull plating, real frame stations, plate deflection and welds
# ---------------------------------------------------------------------------

side_wall = mul(is_wall,greater(absolute(nx),0.72))
end_wall = mul(is_wall,greater(absolute(ny),0.72))
wall_mask = maximum(side_wall,end_wall)

# Hull frame station field in metres.
frame_phase = div(add(y,1.57),0.90)
frame_dist = mul(periodic_distance(add(frame_phase,0.5)),0.90)

# The end bulkheads use the actual paired frame positions.
end_frame_dist = minimum(
    absolute(sub(absolute(x),1.06)),
    minimum(absolute(sub(absolute(x),2.02)),
            absolute(sub(absolute(x),2.93))))
frame_distance = mix_scalar(side_wall,end_frame_dist,frame_dist)

# Slight plate hollows between welded stiffeners.
side_bay = mul(0.5,sub(1.0,cosine(mul(frame_phase,TAU))))
end_bay = mul(0.5,sub(1.0,cosine(mul(div(absolute(x),0.955),TAU))))
bay = mix_scalar(side_wall,end_bay,side_bay)
vertical_bay = mul(0.5,sub(1.0,cosine(mul(div(add(z,2.85),2.85),TAU))))
hollow = mul(wall_mask,mul(bay,vertical_bay))
hollow = mul(hollow,add(0.73,mul(large,0.40)))

# Structural weld toes, horizontal plate welds and small irregular beads.
frame_weld = mul(wall_mask,line_mask(frame_distance,0.004,0.005))
horizontal_seam = minimum(absolute(add(z,2.827)),
                          absolute(add(z,0.036)))
wall_weld = mul(wall_mask,line_mask(horizontal_seam,0.003,0.005))
butt_y = mul(periodic_distance(add(div(add(y,1.57),2.70),0.5)),2.70)
butt_x = mul(periodic_distance(add(div(x,2.12),0.5)),2.12)
butt = maximum(mul(side_wall,line_mask(butt_y,0.0025,0.0045)),
               mul(end_wall,line_mask(butt_x,0.0025,0.0045)))
weld = maximum(frame_weld,maximum(wall_weld,butt))
weld_ripple = add(0.76,mul(sine(add(mul(z,595.0),
                                     mul(fine,2.8))),0.16))
weld_height = mul(weld,weld_ripple)

# Local plate edge fields remain independent of object orientation.
edge_width = add(0.0021,mul(medium,0.0105))
edge = inverse(remap(div(edge_distance,edge_width),0.12,1.06))
seam = inverse(remap(edge_distance,0.0002,0.0028))
foot = mul(flat_vertical,inverse(remap(rise,0.001,0.046)))
upper_lip = mul(flat_vertical,inverse(remap(drop,0.001,0.012)))
side_seam = mul(flat_vertical,inverse(remap(side_distance,0.002,0.017)))
low = inverse(remap(z,-2.84,-2.10))
very_low = inverse(remap(z,-2.85,-2.52))

# ---------------------------------------------------------------------------
# Source-driven corrosion and downward tapering rust streaks
# ---------------------------------------------------------------------------

# Sparse coating failures are constrained to edges, welds and fittings.
failure_field = add(mul(fine,0.52),mul(chips,0.48))
failure = remap(failure_field,0.455,0.645)
edge_seed = mul(mul(edge,failure),wear_strength)
weld_seed = mul(weld,remap(medium,0.39,0.65))
foot_seed = mul(foot,remap(medium,0.42,0.66))
bolt_seed = mul(is_bolt,remap(medium,0.47,0.67))

# Choose the horizontal coordinate appropriate to the vertical surface.
horizontal = mix_scalar(greater(absolute(nx),absolute(ny)),x,y)

# Each upper edge receives a small irregular set of active run sources.
# Source selection is independent of Z. The same source is followed
# down the sheet, with a varying run length and diminishing width.
cell = add(mul(horizontal,6.33),mul(seed,0.719))
cell_index = floor_value(cell)
source_hash = fract(mul(sine(add(mul(cell_index,19.371),
                                mul(seed,3.791))),4375.137))
source_hash2 = fract(mul(sine(add(mul(cell_index,6.271),
                                 mul(seed,7.113))),2591.731))
source_centre = add(0.19,mul(source_hash2,0.62))
source_active = remap(source_hash,0.62,0.83)
run_length = add(0.072,mul(source_hash2,0.588))
run_progress = saturate(div(drop,run_length))
run_end = inverse(remap(run_progress,0.61,1.0))

# A narrow gravity path with small surface deflections.
drift = mul(sub(gravity_noise,0.5),
            add(0.015,mul(run_progress,0.062)))
run_distance = absolute(add(sub(fract(cell),source_centre),drift))
run_width = mul(add(0.027,mul(source_hash,0.052)),
                sub(1.0,mul(run_progress,0.78)))
run_path = inverse(remap(div(run_distance,run_width),0.24,1.14))
top_run = mul(mul(run_path,source_active),run_end)
top_run = mul(top_run,flat_vertical)
top_run = mul(top_run,remap(add(drop,rise),0.055,0.16))
top_run = mul(top_run,add(0.65,mul(fine,0.42)))

# Narrow runs down hull frame welds. Local source heights vary by bay.
frame_source = add(-0.18,mul(
    fract(mul(sine(add(mul(floor_value(add(frame_phase,0.5)),18.17),
                       mul(nx,4.83))),1342.38)),-1.14))
frame_drop = sub(frame_source,z)
frame_progress = saturate(div(frame_drop,0.98))
frame_width = add(0.003,mul(inverse(frame_progress),0.019))
frame_path = inverse(remap(div(frame_distance,frame_width),0.12,1.25))
frame_run = mul(side_wall,mul(frame_path,greater(frame_drop,0.0)))
frame_run = mul(frame_run,inverse(remap(frame_drop,0.25,0.98)))
frame_run = mul(frame_run,remap(gravity_noise,0.33,0.62))

# Staining from the compression latches on the four tank doors.
door_zone = mul(greater(nx,0.80),
                mul(line_mask(add(x,2.369),0.025,0.035),
                    mul(greater(y,-7.37),less(y,-4.07))))
door_phase = div(add(y,4.811),0.82)
latch_dist = mul(periodic_distance(add(door_phase,0.5)),0.82)
door_drop_1 = sub(-0.986,z)
door_drop_2 = sub(-2.093,z)

def taper_run(distance,down,length,width):
    t = saturate(div(down,length))
    w = mul(width,sub(1.0,mul(t,0.80)))
    path = inverse(remap(div(distance,w),0.15,1.15))
    return mul(path,mul(greater(down,0.0),
                        inverse(remap(t,0.56,1.0))))

latch_run = maximum(taper_run(latch_dist,door_drop_1,0.41,0.013),
                    taper_run(latch_dist,door_drop_2,0.28,0.010))
latch_run = mul(door_zone,mul(latch_run,
                             remap(gravity_noise,0.26,0.65)))

# Gravity marks beneath flywheel flange fasteners.
end_zone = mul(less(ny,-0.67),
               mul(line_mask(add(y,7.109),0.037,0.018),
                   mul(less(absolute(x),0.67),
                       less(absolute(add(z,1.931)),0.69))))
bolt_runs = 0.0
for j in range(14):
    a = PI/14+TAU*j/14
    bx = 0.554*math.cos(a)
    bz = -1.931+0.554*math.sin(a)
    if j in (1,3,4,8,11,13):
        d = absolute(sub(x,bx))
        down = sub(bz,z)
        bolt_runs = maximum(bolt_runs,
                            taper_run(d,down,
                                      0.09+0.029*(j%5),
                                      0.006+0.002*(j%3)))
bolt_runs = mul(end_zone,mul(bolt_runs,
                            add(0.51,mul(fine,0.65))))

runs = maximum(mul(top_run,0.66),
               maximum(mul(frame_run,0.78),
                       maximum(latch_run,bolt_runs)))

# Corrosion takes hold only on exposed ferrous areas.
corrosion_source = maximum(
    mul(edge_seed,0.77),
    maximum(mul(weld_seed,0.82),
            maximum(mul(foot_seed,0.64),mul(bolt_seed,0.52))))
rust = maximum(corrosion_source,mul(runs,0.86))
rust = mul(rust,paintable)
rust = mul(rust,inverse(mul(is_steel,0.83)))
rust = mul(rust,inverse(mul(is_floor,0.56)))
rust = mul(rust,inverse(mul(is_pipe,0.32)))
rust = saturate(rust)

# Dark primer is visible at chipped edges before rust develops.
primer = mul(mul(edge_seed,painted),0.66)
primer = mul(primer,inverse(mul(bands,0.68)))
base = color_mix(primer,base,rgba(0.162,0.070,0.031))

rust_tone = color_mix(remap(fine,0.34,0.68),
                      rgba(0.060,0.019,0.007),
                      rgba(0.286,0.079,0.019))
rust_tone = color_mix(mul(runs,0.40),rust_tone,
                      rgba(0.196,0.067,0.022))
base = color_mix(mul(rust,0.87),base,rust_tone)

# ---------------------------------------------------------------------------
# Contact polish, oil accumulation and salt deposits
# ---------------------------------------------------------------------------

# Bright metal is concentrated on handles, treads, work surfaces
# and contact areas of fittings.
hand_height = mul(remap(z,-2.62,-2.04),
                  inverse(remap(z,-0.67,-0.24)))
hand_rub = mul(is_handle,add(0.21,mul(hand_height,0.68)))
hand_rub = mul(hand_rub,remap(medium,0.25,0.72))

bench_zone = mul(upward,mul(
    line_mask(add(z,1.90),0.008,0.024),
    mul(less(x,-2.25),less(y,-7.53))))
bench_rub = mul(bench_zone,remap(scratches,0.48,0.71))
steel_rub = mul(is_steel,mul(edge,remap(chips,0.47,0.69)))
bolt_rub = mul(is_bolt,mul(edge,remap(chips,0.51,0.72)))

bare = maximum(mul(hand_rub,0.67),
               maximum(mul(bench_rub,0.55),
                       maximum(mul(steel_rub,0.39),
                               mul(bolt_rub,0.48))))
bare = mul(bare,inverse(mul(rust,0.85)))
base = color_mix(bare,base,rgba(0.386,0.416,0.410))

# Oil gathers around low fittings, machinery feet and seams.
corner = maximum(mul(edge,inverse(failure)),
                 maximum(mul(foot,0.92),mul(side_seam,0.54)))
floor_oil = mul(is_floor,remap(add(mul(medium,0.66),
                                    mul(large,0.34)),0.43,0.70))
oil = maximum(mul(corner,add(0.065,mul(low,0.45))),
              mul(floor_oil,0.55))
oil = maximum(oil,mul(mul(very_low,remap(medium,0.43,0.66)),0.27))
oil = mul(oil,inverse(mul(is_lag,0.84)))
base = color_mix(oil,base,rgba(0.218,0.231,0.187),'MULTIPLY')

salt_source = maximum(mul(very_low,0.72),
                      maximum(mul(foot,0.69),mul(weld,0.28)))
salt_field = remap(add(mul(fine,0.71),mul(micro,0.29)),0.49,0.69)
salt = mul(mul(salt_source,salt_field),
           remap(large,0.35,0.69))
salt = mul(salt,inverse(mul(oil,0.74)))
base = color_mix(mul(salt,0.34),base,rgba(0.658,0.649,0.545))

# ---------------------------------------------------------------------------
# Chequer plate, gutter slots, radiator fins and insulation weave
# ---------------------------------------------------------------------------

gx = div(x,0.055)
gy = div(y,0.055)
cx = sub(fract(gx),0.5)
cy = sub(fract(gy),0.5)
parity = greater(mul(sine(mul(gx,PI)),sine(mul(gy,PI))),0.0)
long_axis = mix_scalar(parity,add(cx,cy),sub(cx,cy))
short_axis = mix_scalar(parity,sub(cx,cy),add(cx,cy))
diamond_field = add(mul(absolute(long_axis),1.57),
                    mul(absolute(short_axis),7.3))
diamond = inverse(remap(diamond_field,0.69,1.035))
chequer = mul(mul(diamond,is_deck),upward)
chequer = mul(chequer,remap(edge_distance,0.004,0.012))

# Boot wear is heavier along the established passages and stair centres.
aisle_dist = minimum(absolute(sub(absolute(x),1.55)),
                     absolute(sub(absolute(x),1.78)))
aisle = inverse(remap(aisle_dist,0.12,0.68))
stair_zone = mul(greater(y,-8.73),
                 mul(less(y,-6.92),
                     line_mask(sub(x,1.68),0.32,0.31)))
traffic = maximum(aisle,stair_zone)
boot_wear = mul(chequer,mul(traffic,
                            add(0.29,mul(medium,0.43))))
base = color_mix(boot_wear,base,rgba(0.358,0.388,0.379))

slots = smooth_bar(sub(fract(mul(y,31.0)),0.5),0.175,0.055)
slots = mul(slots,mul(is_gutter,upward))
slots = mul(slots,remap(edge_distance,0.009,0.019))
base = color_mix(mul(slots,0.88),base,rgba(0.015,0.021,0.020))

core_axis = add(mul(y,87.0),mul(x,81.0))
core_fins = smooth_bar(sub(fract(core_axis),0.5),0.11,0.075)
core_cross = smooth_bar(sub(fract(mul(z,41.0)),0.5),0.045,0.040)
core_pattern = mul(maximum(core_fins,core_cross),is_core)
base = color_mix(mul(core_pattern,0.65),base,rgba(0.173,0.199,0.184))

# Insulation joints follow the appropriate local trunk direction.
vertical_lag = mul(is_lag,greater(z,-0.49))
wrap_axis = mix_scalar(vertical_lag,y,z)
wrap_coord = add(mul(wrap_axis,4.43),0.305)
wrap_joint = mul(smooth_bar(sub(fract(wrap_coord),0.5),
                            0.009,0.013),is_lag)
cloth = noise(vector_math('MULTIPLY',coord,(1.0,0.42,1.0)),
              134.0,2.0,0.57,0.12,"Insulation weave")
base = color_mix(mul(wrap_joint,0.43),base,rgba(0.138,0.119,0.085))
base = color_mix(mul(mul(is_lag,cloth),0.12),
                 base,rgba(0.71,0.67,0.55))

# Subtle seam dirt and heat discolouration.
seam_dark = mul(seam,mul(inverse(bare),0.18))
base = color_mix(seam_dark,base,rgba(0.052,0.058,0.048))
base = color_mix(mul(weld,0.13),base,rgba(0.135,0.157,0.140))
base = color_mix(mul(micro,0.055),base,
                 rgba(0.87,0.89,0.88),'MULTIPLY')

# ---------------------------------------------------------------------------
# Metallic and roughness
# ---------------------------------------------------------------------------

metal_final = mix_scalar(bands,metal,0.16)
metal_final = mix_scalar(bare,metal_final,0.91)
metal_final = mix_scalar(boot_wear,metal_final,0.91)
metal_final = mix_scalar(rust,metal_final,0.10)
metal_final = mix_scalar(salt,metal_final,0.06)
metal_final = saturate(metal_final)

rough_final = add(rough,mul(sub(medium,0.50),0.176))
rough_final = add(rough_final,mul(sub(micro,0.50),0.079))
rough_final = mix_scalar(mul(patch,0.44),rough_final,0.38)
rough_final = mix_scalar(bands,rough_final,0.422)
rough_final = mix_scalar(bare,rough_final,0.259)
rough_final = mix_scalar(boot_wear,rough_final,0.249)
rough_final = mix_scalar(rust,rough_final,0.754)
rough_final = mix_scalar(salt,rough_final,0.687)
rough_final = mix_scalar(oil,rough_final,0.236)
rough_final = maximum(0.17,minimum(0.87,rough_final))

# ---------------------------------------------------------------------------
# Normal-only relief
# ---------------------------------------------------------------------------

# Fine coating texture and local film loss.
grain_height = add(mul(sub(micro,0.5),0.057),
                   mul(sub(fine,0.5),0.049))
grain_height = add(grain_height,
                   mul(mul(is_lag,sub(cloth,0.5)),0.158))
grain_height = add(grain_height,
                   mul(mul(is_steel,sub(scratches,0.5)),0.071))
grain_height = sub(grain_height,mul(primer,0.085))
grain_height = sub(grain_height,mul(rust,0.083))
grain_height = add(grain_height,mul(salt,0.075))
grain_height = sub(grain_height,mul(seam,0.075))
grain_height = add(grain_height,mul(patch,0.018))

fine_bump = node("ShaderNodeBump","Enamel, corrosion and abrasion")
fine_bump.inputs["Strength"].default_value = 0.43
fine_bump.inputs["Distance"].default_value = 0.0017
connect(fine_bump.inputs["Height"],grain_height)

# The edge roll supplements the actual bevels on smaller fittings.
edge_roll = inverse(remap(edge_distance,0.00015,0.0037))
edge_roll = mul(edge_roll,inverse(smooth_surface))
formed_height = add(mul(chequer,0.78),mul(core_pattern,0.24))
formed_height = sub(formed_height,mul(slots,0.66))
formed_height = sub(formed_height,mul(wrap_joint,0.24))
formed_height = sub(formed_height,mul(edge_roll,0.24))
formed_height = add(formed_height,mul(weld_height,0.64))

formed_bump = node("ShaderNodeBump","Rolled edges, welds and tread")
formed_bump.inputs["Strength"].default_value = 0.79
formed_bump.inputs["Distance"].default_value = 0.0034
connect(formed_bump.inputs["Height"],formed_height)
connect(formed_bump.inputs["Normal"],fine_bump.outputs["Normal"])

# Broad, shallow plate deflection between structural members.
sheet_span = mul(remap(add(ea0,ea1),0.26,0.85),
                 remap(add(eb0,eb1),0.26,0.85))
sheet_interior = mul(remap(side_distance,0.0,0.18),
                     remap(end_distance,0.0,0.18))
local_panel = mul(mul(sheet_span,sheet_interior),
                  mul(flat_vertical,inverse(is_wall)))
local_panel = mul(local_panel,add(0.46,mul(large,0.49)))
plate_height = sub(mul(hollow,-0.73),mul(local_panel,0.24))
plate_height = add(plate_height,mul(
    mul(sub(large,0.5),wall_mask),0.12))

plate_bump = node("ShaderNodeBump","Plate hollows between frames")
plate_bump.inputs["Strength"].default_value = 0.78
plate_bump.inputs["Distance"].default_value = 0.0065
connect(plate_bump.inputs["Height"],plate_height)
connect(plate_bump.inputs["Normal"],formed_bump.outputs["Normal"])

# Exactly one surface shader. All appearance is contained in the four
# channels retained by the common engine-room bake.
bsdf = node("ShaderNodeBsdfPrincipled","Twenty year marine finish")
connect(bsdf.inputs["Base Color"],base)
connect(bsdf.inputs["Metallic"],metal_final)
connect(bsdf.inputs["Roughness"],rough_final)
connect(bsdf.inputs["Normal"],plate_bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial","NorthboundEngine surface")
links.new(bsdf.outputs["BSDF"],output.inputs["Surface"])

bsdf.location = (2140,-550)
output.location = (2460,-550)
plate_bump.location = (1900,-1030)
formed_bump.location = (1660,-1220)
fine_bump.location = (1420,-1410)

# ---------------------------------------------------------------------------
# Final verification
# ---------------------------------------------------------------------------

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangles
assert len(mesh.loop_triangles) <= LIMIT
assert len(mesh.materials) == 1
assert mesh.attributes["detail"].domain == 'FACE'
assert mesh.attributes["detail"].data_type == 'FLOAT'
assert len(mesh.uv_layers) == 0
assert len(obj.modifiers) == 0
assert obj.parent is None
assert tuple(obj.location) == (0.0,0.0,0.0)

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((-2.9, -9.8, -2.3), (2.9, -1.5, -0.6), 1),    # engine
]
