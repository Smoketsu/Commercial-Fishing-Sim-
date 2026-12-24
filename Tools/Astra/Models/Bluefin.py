import bpy
import bmesh
import mathutils
import math
import random

random.seed(714193)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
V = mathutils.Vector

# Dimensions are in metres. The longitudinal deformation axis is Y.
STEP = 0.035
START = 0.520
SIDES = 20
LIMIT = 8000

def station(i):
    return round(START + STEP * i, 7)

def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def lerp(a, b, t):
    return a + (b - a) * t

def smooth(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)

def interp(table, x):
    if x <= table[0][0]:
        return table[0][1:]
    if x >= table[-1][0]:
        return table[-1][1:]
    for a, b in zip(table, table[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return tuple(lerp(p, q, t) for p, q in zip(a[1:], b[1:]))
    return table[-1][1:]

# Half breadth, half depth, vertical displacement of the lateral
# meridian. The dorsal and ventral extrema remain centred on Z.
PROFILE = [
    (0.000, 0.0000, 0.0000,  0.0000),
    (0.010, 0.0180, 0.0200, -0.0100),
    (0.023, 0.0290, 0.0360, -0.0130),
    (0.046, 0.0415, 0.0540, -0.0170),
    (0.075, 0.0530, 0.0710, -0.0210),
    (0.108, 0.0640, 0.0870, -0.0260),
    (0.143, 0.0740, 0.1020, -0.0320),
    (0.177, 0.0820, 0.1160, -0.0350),
    (0.205, 0.0890, 0.1270, -0.0340),
    (0.234, 0.0960, 0.1380, -0.0300),
    (0.270, 0.1050, 0.1500, -0.0230),
    (0.312, 0.1150, 0.1630, -0.0160),
    (0.358, 0.1260, 0.1770, -0.0100),
    (0.410, 0.1370, 0.1920, -0.0050),
    (0.465, 0.1470, 0.2070, -0.0020),
    (0.520, 0.1560, 0.2200,  0.0000),
    (0.590, 0.1650, 0.2320,  0.0000),
    (0.660, 0.1730, 0.2410,  0.0000),
    (0.730, 0.1780, 0.2475,  0.0000),
    (0.800, 0.1800, 0.2500,  0.0000),
    (0.870, 0.1790, 0.2490,  0.0000),
    (0.940, 0.1760, 0.2440,  0.0000),
    (1.010, 0.1690, 0.2340,  0.0000),
    (1.080, 0.1580, 0.2190,  0.0000),
    (1.150, 0.1430, 0.1980,  0.0000),
    (1.220, 0.1240, 0.1720,  0.0000),
    (1.290, 0.1030, 0.1430,  0.0000),
    (1.360, 0.0800, 0.1110,  0.0000),
    (1.430, 0.0560, 0.0780,  0.0000),
    (1.465, 0.0450, 0.0620,  0.0000),
    (1.500, 0.0350, 0.0490,  0.0000),
    (1.535, 0.0280, 0.0390,  0.0000),
    (1.570, 0.0240, 0.0330,  0.0000),
    (1.605, 0.0220, 0.0380,  0.0000),
    (1.640, 0.0180, 0.0710,  0.0000),
    (1.675, 0.0145, 0.1120,  0.0000),
]

def dimensions(y):
    return interp(PROFILE, y)

def section(y, a):
    w, h, c = dimensions(y)
    s = sin(a)
    return V((w * cos(a), y,
              c + (h - c if s >= 0.0 else h + c) * s))

def shell_x(y, z):
    w, h, c = dimensions(y)
    if h < 0.000001:
        return 0.0
    s = clamp((z - c) / max(0.00001, h - c if z >= c else h + c),
              -0.99999, 0.99999)
    a = math.asin(s)
    step = TAU / SIDES
    k = math.floor(a / step)
    p = section(y, k * step)
    q = section(y, (k + 1) * step)
    t = clamp((z - p.z) / max(0.0000001, q.z - p.z))
    return lerp(p.x, q.x, t)

def dorsal(y):
    return dimensions(y)[1]

# Linear reflectance values.
SKIN = (0.22, 0.32, 0.39)
LIP = (0.175, 0.173, 0.169)
MOUTH = (0.082, 0.046, 0.048)
THROAT = (0.013, 0.007, 0.009)
TONGUE = (0.155, 0.082, 0.079)
TOOTH = (0.445, 0.405, 0.320)
GILL_DARK = (0.016, 0.019, 0.023)
EYE_DARK = (0.004, 0.006, 0.006)
DORSAL_GREY = (0.039, 0.073, 0.104)
SICKLE = (0.136, 0.068, 0.044)
ANAL = (0.166, 0.092, 0.060)
PECTORAL = (0.035, 0.060, 0.077)
PELVIC = (0.105, 0.142, 0.151)
FINLET = (0.400, 0.255, 0.042)
TAIL = (0.018, 0.035, 0.054)
KEEL = (0.019, 0.042, 0.060)

verts = []
faces = []
face_detail = []
pigments = []
surfaces = []
rays = []
lenses = []
sharp = set()

def clear_geometry():
    for data in (verts, faces, face_detail, pigments, surfaces, rays, lenses):
        data.clear()
    sharp.clear()

def vertex(p, color=SKIN, skin=0.0, zn=None, rough=0.205,
           ray=(0.0, 0.0, 0.0), eye=(0.0, 0.0, 0.0)):
    p = V(p)
    if zn is None:
        zn = p.z / max(0.012, dimensions(p.y)[1])
    index = len(verts)
    verts.append(tuple(p))
    pigments.append(tuple(color))
    surfaces.append((skin, zn, rough))
    rays.append(tuple(ray))
    lenses.append(tuple(eye))
    return index

def face(indices, detail=None):
    f = []
    for i in indices:
        if not f or f[-1] != i:
            f.append(i)
    if len(f) > 1 and f[0] == f[-1]:
        f.pop()
    if len(set(f)) < 3:
        return
    if detail is None:
        y = sum(verts[i][1] for i in f) / len(f)
        detail = 1.0 + 1.15 * (1.0 - smooth((y - 0.42) / 0.15))
    faces.append(tuple(f))
    face_detail.append(float(detail))

def crease(a, b):
    if a != b:
        sharp.add(tuple(sorted((a, b))))

def join_loops(a, b, closed=True, detail=None):
    assert len(a) == len(b)
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), detail)

def fan(center, loop, closed=True, detail=None):
    for i in range(len(loop) if closed else len(loop) - 1):
        face((center, loop[i], loop[(i + 1) % len(loop)]), detail)

def triangle_count():
    return sum(len(f) - 2 for f in faces)

def ellipse_blob(center, axes, radii, color, rough,
                 slices=10, bands=4, detail=2.5):
    center = V(center)
    ax, ay, az = [V(a) for a in axes]
    rx, ry, rz = radii
    bottom = vertex(center - az * rz, color, rough=rough)
    prev = None
    for j in range(1, bands):
        b = -PI * 0.5 + PI * j / bands
        ring = []
        for k in range(slices):
            a = TAU * k / slices
            p = center + ax * (rx * cos(a) * cos(b))
            p += ay * (ry * sin(a) * cos(b)) + az * (rz * sin(b))
            ring.append(vertex(p, color, rough=rough))
        if prev is None:
            fan(bottom, ring, detail=detail)
        else:
            join_loops(prev, ring, detail=detail)
        prev = ring
    top = vertex(center + az * rz, color, rough=rough)
    fan(top, prev, detail=detail)

def make_body():
    # The two jaw shells meet only at their posterior commissures.
    # Their open boundary continues into a recessed oral chamber.
    upper_tip = vertex((0.0, 0.0, 0.0), LIP, 0.48, 0.0, 0.18)
    lower_tip = vertex((0.0, 0.008, -0.023), LIP, 0.35, -0.65, 0.18)
    upper_arcs = []
    lower_arcs = []
    jaw_data = [
        (0.010, 0.0010, -0.0235),
        (0.023, 0.0015, -0.0260),
        (0.046, 0.0000, -0.0290),
        (0.075, -0.0050, -0.0330),
        (0.108, -0.0120, -0.0370),
        (0.143, -0.0210, -0.0410),
        (0.177, -0.0290, -0.0400),
    ]
    for y, zu, zl in jaw_data:
        w, h, c = dimensions(y)
        up, low = [], []
        for j in range(11):
            a = PI * j / 10.0
            s = sin(a)
            x = w * cos(a)
            z1 = zu + (h - zu) * s
            z2 = zl - (max(h, 0.033) + zl) * s
            # A slightly narrower lower mandible seats inside the upper lip.
            x2 = x * lerp(0.91, 0.997, smooth(y / 0.19))
            up.append(vertex((x, y, z1),
                             LIP if j in (0, 10) else SKIN,
                             0.54 if j in (0, 10) else 1.0,
                             z1 / max(h, 0.025), 0.18))
            low.append(vertex((x2, y, z2),
                              LIP if j in (0, 10) else SKIN,
                              0.43 if j in (0, 10) else 1.0,
                              z2 / max(h, 0.033), 0.18))
        if upper_arcs:
            join_loops(upper_arcs[-1], up, False, 2.7)
            join_loops(lower_arcs[-1], low, False, 2.7)
        else:
            fan(upper_tip, up, False, 2.9)
            fan(lower_tip, low, False, 2.9)
        upper_arcs.append(up)
        lower_arcs.append(low)

    body_y = [0.205, 0.234, 0.270, 0.312, 0.358, 0.410, 0.465]
    body_y += [station(i) for i in range(34)]
    body_rings = []
    for y in body_y:
        ring = []
        for j in range(SIDES):
            a = TAU * j / SIDES
            p = section(y, a)
            tail_blend = smooth((y - 1.535) / 0.115)
            ring.append(vertex(p, TAIL, 1.0 - tail_blend,
                               p.z / max(0.01, dorsal(y)),
                               lerp(0.195, 0.245, tail_blend)))
        if body_rings:
            join_loops(body_rings[-1], ring)
        body_rings.append(ring)

    first = body_rings[0]
    join_loops(upper_arcs[-1], first[:11], False, 2.7)
    join_loops(lower_arcs[-1], [first[0]] + first[19:9:-1], False, 2.7)

    upper = [first[10]]
    upper += [r[10] for r in reversed(upper_arcs)]
    upper += [upper_tip]
    upper += [r[0] for r in upper_arcs]
    upper += [first[0]]
    lower = [first[10]]
    lower += [r[10] for r in reversed(lower_arcs)]
    lower += [lower_tip]
    lower += [r[0] for r in lower_arcs]
    lower += [first[0]]
    boundary = upper + list(reversed(lower[1:-1]))
    nupper = len(upper)
    oral_loops = []
    for layer in range(3):
        ring = []
        for j, idx in enumerate(boundary):
            x, y, z = verts[idx]
            s = 1.0 if j < nupper else -1.0
            opening = max(0.0, 1.0 - (abs(x) / 0.089) ** 2)
            if layer == 0:
                p = (x * 0.976, y + 0.0028,
                     z - s * 0.0014 * opening)
                col, r = LIP, 0.156
            elif layer == 1:
                p = (x * 0.905, y + 0.010,
                     z + s * 0.0027 * opening)
                col, r = MOUTH, 0.185
            else:
                p = (x * 0.64, 0.241,
                     -0.035 + s * 0.0085 * opening)
                col, r = THROAT, 0.235
            ring.append(vertex(p, col, 0.0, rough=r))
        join_loops(boundary if not oral_loops else oral_loops[-1],
                   ring, detail=3.0)
        oral_loops.append(ring)
    throat_center = vertex((0.0, 0.251, -0.035), THROAT, rough=0.26)
    fan(throat_center, oral_loops[-1], detail=2.6)

    ellipse_blob(
        (0.0, 0.105, -0.0345),
        ((1, 0, 0), (0, 0.9982, -0.0600), (0, 0.0600, 0.9982)),
        (0.029, 0.067, 0.0085), TONGUE, 0.166, 12, 4, 3.0
    )

    # Small, inward-directed conical teeth, seated behind the rolled lip.
    for side in (-1, 1):
        for y, zu, zl in jaw_data[2:6]:
            w = dimensions(y)[0]
            for is_upper in (True, False):
                direction = -1.0 if is_upper else 1.0
                x = side * w * (0.877 if is_upper else 0.839)
                z = (zu + 0.002 if is_upper else zl - 0.002)
                y0 = y + 0.012
                radius = random.uniform(0.00085, 0.00123)
                length = random.uniform(0.0027, 0.0043)
                root = []
                for k in range(4):
                    a = TAU * k / 4
                    root.append(vertex((x + cos(a) * radius,
                                        y0 + sin(a) * radius, z),
                                       TOOTH, rough=0.25))
                tip = vertex((x - side * 0.0015, y0 + 0.0016,
                              z + direction * length),
                             TOOTH, rough=0.21)
                face(root, 2.8)
                fan(tip, root, detail=2.8)

    return body_rings[-1]

def make_tail(last):
    # The common diameter creates a continuous, closed fork junction.
    middle = vertex((0.0, station(33), 0.0), TAIL, rough=0.24)
    lobes = [
        last[:11] + [middle],
        [last[0]] + last[19:9:-1] + [middle]
    ]
    outline = [
        (1.6975, 0.0040, 0.1400, 0.0130),
        (1.7100, 0.0220, 0.1550, 0.0120),
        (1.7275, 0.0830, 0.1745, 0.0106),
        (1.7450, 0.1210, 0.1930, 0.0091),
        (1.7800, 0.1690, 0.2240, 0.0074),
        (1.8150, 0.2070, 0.2485, 0.0058),
        (1.8500, 0.2390, 0.2670, 0.0042),
        (1.8850, 0.2680, 0.2785, 0.0024),
    ]
    for sign, initial in zip((1, -1), lobes):
        prev = initial
        for y, lo, hi, thick in outline:
            ring = []
            for j in range(12):
                a = (j - 2) * TAU / 12.0
                t = 0.5 + 0.5 * sin(a)
                z = sign * lerp(lo, hi, t)
                x = thick * cos(a) * (0.90 + 0.18 * t)
                x += 0.0015 * sin(PI * clamp((y - 1.675) / 0.225)) \
                     * (2.0 * t - 1.0)
                u = (abs(z) - 0.39 * (y - 1.675)) * 91.0
                v = clamp((y - 1.665) / 0.235)
                color = tuple(c * lerp(0.73, 1.17, t) for c in TAIL)
                ring.append(vertex((x, y, z), color, rough=0.226,
                                   ray=(u, v, 1.0)))
            join_loops(prev, ring, detail=1.25)
            prev = ring
        tip = vertex((0.0, 1.900, sign * 0.280), TAIL,
                     rough=0.225, ray=(17.5, 1.0, 1.0))
        fan(tip, prev, detail=1.5)

def surface_frame(side, y, z):
    x = shell_x(y, z)
    center = V((side * x, y, z))
    dy = (shell_x(y + 0.007, z) - shell_x(y - 0.007, z)) / 0.014
    dz = (shell_x(y, z + 0.007) - shell_x(y, z - 0.007)) / 0.014
    normal = V((side, -dy, -dz)).normalized()
    along = V((side * dy, 1.0, 0.0)).normalized()
    vertical = normal.cross(along).normalized() * side
    return center, normal, along, vertical

def make_eyes(segments):
    for side in (-1, 1):
        center, normal, along, vertical = surface_frame(side, 0.239, 0.041)
        previous = None
        # The outer collar is embedded. The corneal surface uses a
        # continuous convex profile, with the iris painted in lens space.
        profile = [
            (0.0304, -0.0040, 1.00, 0.20),
            (0.0274,  0.0028, 0.84, 0.16),
            (0.0250,  0.0015, 0.12, 0.10),
            (0.0231,  0.0034, 0.00, 0.063),
            (0.0140,  0.0058, 0.00, 0.044),
        ]
        for radius, lift, skin, rough in profile:
            loop = []
            for k in range(segments):
                a = TAU * k / segments
                q = along * (radius * cos(a)) + vertical * (radius * sin(a))
                p = center + q + normal * lift
                if radius >= 0.0274:
                    target = side * shell_x(p.y, p.z)
                    p.x = lerp(p.x, target + side * lift, 0.76)
                col = (0.046, 0.060, 0.061) if skin > 0.1 else EYE_DARK
                loop.append(vertex(p, col, skin, rough=rough,
                                   eye=(cos(a) * radius / 0.025,
                                        sin(a) * radius / 0.025, 1.0)))
            if previous is None:
                back = vertex(center - normal * 0.009, EYE_DARK, rough=0.24,
                              eye=(0.0, 0.0, 0.0))
                fan(back, loop, detail=3.8)
            else:
                join_loops(previous, loop, detail=4.0)
            previous = loop
        pole = vertex(center + normal * 0.0068, EYE_DARK, rough=0.039,
                      eye=(0.0, 0.0, 1.0))
        fan(pole, previous, detail=4.0)

def make_nares():
    for side in (-1, 1):
        for y, z, ry, rz in [
            (0.126, 0.038, 0.0043, 0.0027),
            (0.160, 0.051, 0.0065, 0.0033)
        ]:
            c, n, a, b = surface_frame(side, y, z)
            prev = None
            for radius, lift, skin, color in [
                (1.28, -0.0017, 1.0, SKIN),
                (1.00,  0.0016, 0.78, SKIN),
                (0.63,  0.0011, 0.0, GILL_DARK),
            ]:
                ring = []
                for k in range(8):
                    t = k * TAU / 8.0
                    q = a * (ry * radius * cos(t))
                    q += b * (rz * radius * sin(t) + 0.19 * ry * radius * cos(t))
                    ring.append(vertex(c + q + n * lift, color, skin,
                                       rough=0.175))
                if prev:
                    join_loops(prev, ring, detail=3.4)
                else:
                    back = vertex(c - n * 0.0030, GILL_DARK, rough=0.25)
                    fan(back, ring, detail=3.0)
                prev = ring
            hole = vertex(c + n * 0.00012, (0.004, 0.007, 0.009), rough=0.29)
            fan(hole, prev, detail=3.6)

def plate_point(side, y, phi, lift):
    w, h, c = dimensions(y)
    z = c + (h - c if phi >= 0.0 else h + c) * sin(phi)
    x = shell_x(y, z)
    n = V((side * cos(phi) / max(w, 0.01),
           -0.7, sin(phi) / max(h, 0.01))).normalized()
    return V((side * x, y, z)) + n * lift

def make_plates(gill_rows, cheek_rows):
    for side in (-1, 1):
        prev = None
        for i in range(gill_rows):
            t = i / (gill_rows - 1)
            phi = lerp(-1.155, 1.065, t)
            bell = sin(PI * t) ** 0.74
            front = 0.325 + 0.029 * sin(phi) - 0.018 * bell
            rear = 0.375 + 0.149 * bell + 0.018 * sin(phi)
            rear += 0.005 * sin(2.0 * PI * t)
            span = rear - front
            rim = 0.0116 * bell
            rowspec = [
                (front, -0.0050, 1.0, SKIN),
                (front + span * 0.18, 0.0020 * bell, 1.0, SKIN),
                (front + span * 0.56, 0.0055 * bell, 1.0, SKIN),
                (rear - 0.014, rim * 0.91, 1.0, SKIN),
                (rear, rim, 0.88, (0.165, 0.199, 0.209)),
                (rear + 0.0010, rim - 0.0032, 0.17, GILL_DARK),
                (rear - 0.018, rim * 0.48 - 0.0015, 0.0, GILL_DARK),
                (rear - 0.034, -0.0075, 0.0, GILL_DARK),
            ]
            loop = []
            for y, lift, skin, col in rowspec:
                if i in (0, gill_rows - 1):
                    lift -= 0.004
                loop.append(vertex(plate_point(side, y, phi, lift), col,
                                   skin, rough=0.178 if skin else 0.26))
            if prev is None:
                face(loop, 2.45)
            else:
                join_loops(prev, loop, detail=2.65)
                crease(prev[4], loop[4])
                crease(prev[5], loop[5])
            prev = loop
        face(prev, 2.45)

        prev = None
        for i in range(cheek_rows):
            t = i / (cheek_rows - 1)
            phi = lerp(-0.960, 0.425, t)
            bell = sin(PI * t) ** 0.8
            front = 0.251 - 0.042 * bell + 0.035 * t
            rear = 0.293 + 0.080 * bell + 0.018 * t
            loop = []
            for q, lift, skin in [
                (0.00, -0.0040, 1.0),
                (0.28,  0.0022, 1.0),
                (0.82,  0.0043, 1.0),
                (1.00,  0.0030, 0.76),
                (0.92, -0.0045, 0.3),
            ]:
                y = lerp(front, rear, q)
                lift -= 0.0045 * (1.0 - bell)
                p = plate_point(side, y, phi, lift)
                loop.append(vertex(p, (0.116, 0.144, 0.150), skin,
                                   rough=0.174))
            if prev is None:
                face(loop, 2.5)
            else:
                join_loops(prev, loop, detail=2.5)
            prev = loop
        face(prev, 2.5)

def grid_between(a, b):
    lo = min(a, b)
    hi = max(a, b)
    i0 = math.floor((lo - START) / STEP) - 1
    i1 = math.ceil((hi - START) / STEP) + 1
    return [station(i) for i in range(i0, i1 + 1)
            if lo + 0.0000005 < station(i) < hi - 0.0000005]

def cut_guides(guides):
    # Insert a guide wherever either perimeter crosses a bend station.
    result = [guides[0]]
    for a, b in zip(guides, guides[1:]):
        cuts = []
        for k in (0, 1):
            if abs(b[k] - a[k]) > 0.0000001:
                cuts.extend((y - a[k]) / (b[k] - a[k])
                            for y in grid_between(a[k], b[k]))
        last = -1.0
        for t in sorted(cuts):
            if t - last < 0.00001:
                continue
            result.append(tuple(lerp(x, y, t) for x, y in zip(a, b)))
            last = t
        result.append(b)
    return result

def stitch_ribs(a, b, layer, detail):
    # Both ribs contain every intermediate axial station. Advancing
    # by Y preserves those common cuts across the membrane.
    i = j = 0
    while i < len(a) - 1 or j < len(b) - 1:
        an = a[i + 1][0] if i + 1 < len(a) else 99.0
        bn = b[j + 1][0] if j + 1 < len(b) else 99.0
        if abs(an - bn) < 0.0000005:
            face((a[i][layer], a[i + 1][layer],
                  b[j + 1][layer], b[j][layer]), detail)
            i += 1
            j += 1
        elif an < bn:
            face((a[i][layer], a[i + 1][layer], b[j][layer]), detail)
            i += 1
        else:
            face((a[i][layer], b[j + 1][layer], b[j][layer]), detail)
            j += 1

def make_fin(guides, position, pigment, width, kind="fin",
             extra_root=True, detail=1.4):
    # Guide fields are root Y, free-edge Y, free-edge height,
    # ray coordinate and normalized position along the insertion.
    guides = cut_guides(guides)
    ribs = []
    is_finlet = kind == "finlet"
    for i, guide in enumerate(guides):
        ry, ty, height, u, q = guide
        length = ty - ry
        if length < 0.00001:
            raise ValueError("Fin guide must sweep toward the tail")
        values = [0.0, 1.0]
        values.extend((y - ry) / length for y in grid_between(ry, ty))
        if extra_root and all(abs(t - 0.19) > 0.095 for t in values):
            values.append(0.19)
        if not is_finlet and length < 0.051 and len(values) == 2:
            values.append(0.43)
        values = sorted(values)
        row = []
        for v in values:
            y = ry + v * length
            p, normal = position(y, v, height, q, ry, ty)
            edge = i == 0 or i == len(guides) - 1 or v > 0.999999
            boundary = max(0.0, sin(PI * q)) ** 0.30
            thick = width * boundary * (1.0 - v) ** 0.74
            thick *= 0.91 + 0.12 * cos(TAU * u)
            if edge:
                thick = 0.0
            # The insertion blends from the fish's skin into the fin.
            skin = 0.0 if is_finlet else 0.68 * (1.0 - smooth(v / 0.32))
            if kind == "pectoral":
                skin *= 0.80
            if kind == "pelvic":
                skin *= 0.65
            col = tuple(c * (0.82 + 0.18 * v + 0.065 * sin(q * PI))
                        for c in pigment)
            ray_data = (u, v, 2.0 if is_finlet else 1.0)
            a = vertex(p + normal * thick, col, skin,
                       rough=0.235, ray=ray_data)
            b = a if edge else vertex(p - normal * thick, col, skin,
                                      rough=0.235, ray=ray_data)
            row.append((y, a, b))
        ribs.append(row)
        if i:
            old = ribs[-2]
            stitch_ribs(old, row, 1, detail)
            stitch_ribs(old, row, 2, detail)
            face((old[0][1], row[0][1], row[0][2], old[0][2]), detail)
            crease(old[-1][1], row[-1][1])
    for row in (ribs[0], ribs[-1]):
        for a, b in zip(row, row[1:]):
            crease(a[1], b[1])

def vertical_position(sign, curve, inset, lean=0.0):
    def position(y, v, h, q, ry, ty):
        base = dorsal(y)
        arch = v + curve * v * (1.0 - v)
        root = inset * (1.0 - v) ** 2
        z = sign * (base + h * arch - root)
        x = lean * v * v + 0.0022 * sin(PI * v) * sin(PI * q)
        return V((x, y, z)), V((1.0, 0.0, 0.0))
    return position

def make_first_dorsal():
    guides = []
    heights = [
        0.102, 0.099, 0.090, 0.080, 0.069, 0.056,
        0.045, 0.035, 0.026, 0.019, 0.013, 0.007
    ]
    for i, h in enumerate(heights):
        ry = station(1 + i)
        ty = ry + 0.070
        q = i / 11.0
        guides.append((ry, ty, h, float(i), q))
        if i < 11:
            dip = lerp(h, heights[i + 1], 0.5)
            dip -= min(0.0082, dip * 0.16) * random.uniform(0.75, 1.08)
            guides.append((ry + STEP * 0.5, ty + STEP * 0.5,
                           dip, i + 0.5, (i + 0.5) / 11.0))
    make_fin(guides, vertical_position(1, 0.11, 0.007, -0.010),
             DORSAL_GREY, 0.0064, "dorsal", True, 1.55)

def make_sickle(sign, start_i, scale, color, ray_count):
    start = station(start_i)
    # An elongated leading ray and a deeply concave trailing margin.
    control = [
        (0.00, 6.00, 0.193),
        (0.15, 5.26, 0.148),
        (0.32, 4.47, 0.101),
        (0.50, 3.88, 0.062),
        (0.67, 3.57, 0.034),
        (0.82, 3.68, 0.018),
        (1.00, 4.15, 0.007),
    ]
    guides = []
    for j in range(ray_count * 2 + 1):
        q = j / (ray_count * 2)
        offset, h = interp(control, q)
        if j % 2:
            h -= min(0.0040, h * 0.15) * random.uniform(0.63, 1.12)
            offset -= 0.019 * random.uniform(0.4, 1.1)
        ry = start + 3.0 * STEP * q
        ty = start + offset * STEP
        guides.append((ry, ty, h * scale, j * 0.5, q))
    make_fin(guides, vertical_position(sign, 0.16, 0.009,
                                       0.0030 if sign > 0 else -0.0025),
             color, 0.0084, "sickle", True, 1.65)

def make_pectorals(n):
    for side in (-1, 1):
        start = station(0)
        control = [
            (0.00, 0.305,  0.062),
            (0.15, 0.275,  0.028),
            (0.35, 0.228, -0.007),
            (0.60, 0.181, -0.032),
            (0.82, 0.143, -0.048),
            (1.00, 0.121, -0.056),
        ]
        guides = []
        for j in range(2 * n + 1):
            q = j / (2.0 * n)
            dy, z = interp(control, q)
            if j % 2:
                dy -= random.uniform(0.0018, 0.0039)
                z -= random.uniform(0.0006, 0.0016)
            ry = start + 0.070 * q
            guides.append((ry, start + dy, z, j * 0.5, q))

        def position(y, v, h, q, ry, ty, side=side):
            root_z = lerp(0.042, -0.049, q)
            z = lerp(root_z, h, v) + 0.011 * sin(PI * v) * (1.0 - q)
            root_x = shell_x(ry, root_z) - 0.0085
            margin = 0.030 + 0.023 * (1.0 - q)
            tip_x = shell_x(ty, h) + margin
            x = lerp(root_x, tip_x, v) + 0.021 * sin(PI * v)
            x += 0.0015 * sin(PI * q) * v * (1.0 if side > 0 else -0.7)
            return V((side * x, y, z)), V((side, 0.0, 0.0))

        make_fin(guides, position, PECTORAL, 0.0073,
                 "pectoral", True, 1.65)

def make_pelvics():
    for side in (-1, 1):
        guides = []
        for j in range(7):
            q = j / 6.0
            ry = 0.555 + 0.0525 * q
            ty = 0.708 - 0.066 * q
            h = 0.033 * (1.0 - q) + 0.007
            if j % 2:
                h -= 0.0025
            guides.append((ry, ty, h, j * 0.5, q))

        def position(y, v, h, q, ry, ty, side=side):
            w, depth, c = dimensions(y)
            x = side * (0.028 + 0.020 * q + 0.019 * v)
            z = -depth * sqrt(max(0.0, 1.0 - (x / w) ** 2))
            z += 0.0075 * (1.0 - v) - h * v
            return V((x, y, z)), V((side * 0.92, 0.0, -0.39)).normalized()

        make_fin(guides, position, PELVIC, 0.0048,
                 "pelvic", False, 1.3)

def make_finlets(simple):
    for sign, count, start in [(1, 9, 1.150), (-1, 8, 1.2025)]:
        for i in range(count):
            y = start + 0.0525 * i
            q = i / max(1, count - 1)
            scale = (1.0 - 0.36 * q) * random.uniform(0.95, 1.045)
            h = 0.0325 * scale
            span = 0.047 * (1.0 - 0.12 * q)
            foot = 0.0215 * (1.0 - 0.18 * q)
            template = [
                (0.00, 1.00, 1.00, 0.0),
                (0.24, 0.86, 0.70, 0.7),
                (0.50, 0.80, 0.43, 1.5),
                (0.74, 0.88, 0.23, 2.2),
                (1.00, 1.08, 0.10, 3.0),
            ]
            if simple:
                template.pop(1)
            guides = []
            for t, sweep, height, u in template:
                guides.append((y + foot * t, y + span * sweep,
                               h * height, u, t))
            position = vertical_position(sign, 0.075, 0.0036,
                                         random.uniform(-0.0013, 0.0013))
            col = tuple(c * random.uniform(0.94, 1.045) for c in FINLET)
            make_fin(guides, position, col, 0.0032 * scale,
                     "finlet", True, 1.35)

def make_keels():
    for side in (-1, 1):
        for kind in (0, -1, 1):
            if kind == 0:
                data = [
                    (1.395, 0.0015, 0.0025),
                    (1.430, 0.0060, 0.0045),
                    (1.465, 0.0140, 0.0058),
                    (1.500, 0.0240, 0.0063),
                    (1.535, 0.0320, 0.0064),
                    (1.570, 0.0360, 0.0056),
                    (1.605, 0.0340, 0.0049),
                    (1.640, 0.0240, 0.0041),
                    (1.675, 0.0050, 0.0021),
                ]
            else:
                data = [
                    (1.535, 0.0010, 0.0019),
                    (1.570, 0.0060, 0.0026),
                    (1.605, 0.0100, 0.0030),
                    (1.640, 0.0080, 0.0027),
                    (1.675, 0.0018, 0.0018),
                ]
            prev = None
            for y, reach, thick in data:
                if kind == 0:
                    z = 0.0
                else:
                    z = kind * (0.014 + 0.030 * clamp((y - 1.565) / 0.110))
                base = shell_x(y, z)
                inner = base - 0.0045
                outer = base + reach
                ring = []
                # The diamond-like fairing is thickest at its insertion.
                for q, t in [
                    (0.00, 0.00), (0.21, 0.95), (0.68, 0.65),
                    (1.00, 0.00), (0.68, -0.65), (0.21, -0.95)
                ]:
                    p = (side * lerp(inner, outer, q), y, z + t * thick)
                    ring.append(vertex(p, KEEL, 0.32 * (1.0 - q),
                                       rough=0.204))
                if prev is None:
                    face(ring, 1.2)
                else:
                    join_loops(prev, ring, detail=1.2)
                prev = ring
            face(prev, 1.2)

def build_geometry(quality):
    clear_geometry()
    random.seed(714193)
    last = make_body()
    make_tail(last)
    make_eyes([28, 26, 24, 22, 20][quality])
    make_nares()
    make_plates([16, 15, 14, 13, 12][quality],
                [10, 9, 9, 8, 7][quality])
    make_first_dorsal()
    make_sickle(1, 13, 1.0, SICKLE, [10, 9, 8, 7, 6][quality])
    make_sickle(-1, 15, 0.88, ANAL, [9, 8, 8, 7, 6][quality])
    make_pectorals([8, 7, 6, 5, 4][quality])
    make_pelvics()
    make_finlets(quality >= 3)
    make_keels()

for quality_level in range(5):
    build_geometry(quality_level)
    if triangle_count() <= LIMIT:
        break

if triangle_count() > LIMIT:
    raise RuntimeError("Bluefin geometry exceeds the triangle limit")

mesh = bpy.data.meshes.new("Bluefin")
mesh.from_pydata(verts, [], faces)
mesh.update()

def vector_attribute(name, data):
    attr = mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT')
    attr.data.foreach_set("vector", [n for item in data for n in item])
    return attr

vector_attribute("Pigment", pigments)
vector_attribute("Surface", surfaces)
vector_attribute("FinRay", rays)
vector_attribute("Lens", lenses)

detail_attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
detail_attr.data.foreach_set("value", face_detail)

# Recalculate closed components independently, including the concave mouth.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()

for e in bm.edges:
    key = tuple(sorted((e.verts[0].index, e.verts[1].index)))
    e.smooth = key not in sharp

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

# Explicit signed volume fixes winding even on mirrored, thin components.
remaining = set(bm.faces)
while remaining:
    first = remaining.pop()
    stack = [first]
    component = []
    while stack:
        f = stack.pop()
        component.append(f)
        for e in f.edges:
            for other in e.link_faces:
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
    volume6 = 0.0
    origin = component[0].verts[0].co.copy()
    for f in component:
        points = [v.co - origin for v in f.verts]
        for k in range(1, len(points) - 1):
            volume6 += points[0].dot(points[k].cross(points[k + 1]))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

for f in bm.faces:
    f.smooth = True

bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final triangle count exceeds 8000")

obj = bpy.data.objects.new("Bluefin", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj["texture_resolution"] = 2048
obj["triangle_count"] = len(mesh.loop_triangles)
obj["species"] = "Thunnus thynnus"

# One procedural, bake-ready surface. Object coordinates are physical metres.
mat = bpy.data.materials.new("Bluefin")
mat.use_nodes = True
mat.diffuse_color = (0.103, 0.194, 0.256, 1.0)
nt = mat.node_tree
nodes = nt.nodes
links = nt.links
nodes.clear()

layout_counter = {}

def node(kind, label="", column=0):
    n = nodes.new(kind)
    if label:
        n.label = label
    row = layout_counter.get(column, 0)
    n.location = (column * 235.0, -row * 170.0)
    layout_counter[column] = row + 1
    return n

def put(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value

def scalar(op, a, b=None, c=None, col=5, label=""):
    n = node("ShaderNodeMath", label, col)
    n.operation = op
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    if c is not None:
        put(n.inputs[2], c)
    return n.outputs[0]

def add(a, b, col=5):
    return scalar('ADD', a, b, col=col)

def sub(a, b, col=5):
    return scalar('SUBTRACT', a, b, col=col)

def mul(a, b, col=5):
    return scalar('MULTIPLY', a, b, col=col)

def maximum(a, b, col=5):
    return scalar('MAXIMUM', a, b, col=col)

def minimum(a, b, col=5):
    return scalar('MINIMUM', a, b, col=col)

def saturate(a, col=5):
    return minimum(maximum(a, 0.0, col), 1.0, col)

def ramp_scalar(a, lo, hi, col=5):
    return saturate(mul(sub(a, lo, col), 1.0 / (hi - lo), col), col)

def blend_scalar(a, b, t, col=7):
    return add(a, mul(sub(b, a, col), t, col), col)

def vecmath(op, a, b=None, col=2):
    n = node("ShaderNodeVectorMath", "", col)
    n.operation = op
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
        return n.outputs["Value"]
    return n.outputs["Vector"]

def split(a, col=1):
    n = node("ShaderNodeSeparateXYZ", "", col)
    put(n.inputs[0], a)
    return tuple(n.outputs[i] for i in range(3))

def combine(x, y, z, col=3):
    n = node("ShaderNodeCombineXYZ", "", col)
    put(n.inputs[0], x)
    put(n.inputs[1], y)
    put(n.inputs[2], z)
    return n.outputs[0]

def mix(a, b, fac, col=7, mode='MIX', label=""):
    n = node("ShaderNodeMixRGB", label, col)
    n.blend_type = mode
    put(n.inputs[0], fac)
    for socket, value in ((n.inputs[1], a), (n.inputs[2], b)):
        if isinstance(value, (tuple, list)) and len(value) == 3:
            value = tuple(value) + (1.0,)
        put(socket, value)
    return n.outputs[0]

def gray(x, col=6):
    return combine(x, x, x, col)

def attr(name):
    n = node("ShaderNodeAttribute", name, 0)
    n.attribute_name = name
    return n.outputs["Vector"]

def noise(coord, scale, detail=2.0, rough=0.55, distortion=0.0,
          label="", col=3):
    n = node("ShaderNodeTexNoise", label, col)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], coord)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]

def color_ramp(factor, stops, label="", col=6):
    n = node("ShaderNodeValToRGB", label, col)
    r = n.color_ramp
    r.interpolation = 'EASE'
    r.elements.remove(r.elements[1])
    for i, (position, color) in enumerate(stops):
        e = r.elements[0] if i == 0 else r.elements.new(position)
        e.position = position
        e.color = tuple(color) + (1.0,)
    put(n.inputs[0], factor)
    return n.outputs[0]

def interval(x, low, high, feather, col=5):
    a = ramp_scalar(x, low - feather, low, col)
    b = sub(1.0, ramp_scalar(x, high, high + feather, col), col)
    return mul(a, b, col)

tex = node("ShaderNodeTexCoord", "Object space in metres", 0)
P = tex.outputs["Object"]
X, Y, Z = split(P)
pigment = attr("Pigment")
skin, latitude, base_rough = split(attr("Surface"))
ray_u, ray_v, ray_kind = split(attr("FinRay"))
eye_u, eye_v, eye_present = split(attr("Lens"))

broad = noise(P, 5.3, 3.0, 0.57, 0.23, "Natural colour variation")
medium = noise(P, 28.0, 2.5, 0.58, 0.14, "Irregular dermal tone")
wet_field = noise(P, 63.0, 2.0, 0.59, 0.25, "Uneven wetting")
fine = noise(P, 185.0, 1.4, 0.54, 0.0, "Fine skin grain")

# Blue-black dorsum, narrow steel-blue transition, reflective silver sides.
variation = add(mul(sub(broad, 0.5), 0.090),
                mul(sub(medium, 0.5), 0.036))
latitude_warped = add(latitude, variation)
height01 = saturate(add(0.5, mul(latitude_warped, 0.5)))
skin_color = color_ramp(height01, [
    (0.000, (0.655, 0.689, 0.660)),
    (0.105, (0.608, 0.661, 0.659)),
    (0.255, (0.515, 0.593, 0.614)),
    (0.382, (0.370, 0.481, 0.537)),
    (0.475, (0.236, 0.345, 0.415)),
    (0.542, (0.128, 0.229, 0.310)),
    (0.598, (0.042, 0.116, 0.192)),
    (0.651, (0.012, 0.048, 0.101)),
    (0.736, (0.006, 0.025, 0.063)),
    (0.865, (0.0038, 0.0140, 0.0360)),
    (1.000, (0.0026, 0.0085, 0.0220)),
], "Atlantic bluefin countershading")

tone = add(0.912, add(mul(broad, 0.104), mul(medium, 0.072)))
skin_color = mix(skin_color, gray(tone), 1.0, 7, 'MULTIPLY')

# Asymmetric, softly interrupted pale markings confined to the lower flank.
# The fields vary in all three dimensions and have no repeated stamp.
lower_flank = mul(interval(latitude, -0.74, -0.105, 0.14),
                  interval(Y, 0.525, 1.385, 0.090))
side_factor = ramp_scalar(scalar('ABSOLUTE', X), 0.014, 0.085)
lower_flank = mul(lower_flank, side_factor)
warp_vector = combine(mul(sub(medium, 0.5), 0.013),
                      mul(sub(broad, 0.5), 0.035),
                      mul(sub(wet_field, 0.5), 0.012))
marked_P = vecmath('ADD', P, warp_vector)
cross_P = vecmath('MULTIPLY', marked_P, (1.2, 3.7, 0.43))
cross_noise = noise(cross_P, 11.0, 1.6, 0.54, 0.30,
                    "Soft broken flank bars")
cross_mask = ramp_scalar(cross_noise, 0.607, 0.759)
breakup = ramp_scalar(noise(marked_P, 24.0, 2.0, 0.55, 0.42),
                      0.402, 0.646)
cross_mask = mul(mul(cross_mask, breakup), lower_flank)

cloud_P = vecmath('MULTIPLY', marked_P, (1.0, 0.75, 1.37))
clouds = noise(cloud_P, 43.0, 1.8, 0.54, 0.35,
               "Faded irregular pale mottling")
pale_spots = mul(ramp_scalar(clouds, 0.655, 0.776),
                 mul(lower_flank, ramp_scalar(broad, 0.32, 0.60)))
mark_strength = add(mul(cross_mask, 0.157), mul(pale_spots, 0.119))
skin_color = mix(skin_color, (0.725, 0.780, 0.773),
                 mark_strength, 8, label="Subdued lower-side markings")

# Long, non-periodic areas of rubbed slime and occasional shallow scuffs.
rub_P = vecmath('MULTIPLY', P, (1.25, 0.225, 1.55))
rub = noise(rub_P, 79.0, 2.2, 0.54, 0.42, "Elongated wet surface")
scuff_gate = ramp_scalar(noise(P, 9.4, 2.3, 0.6, 0.25), 0.53, 0.705)
scuffs = mul(ramp_scalar(rub, 0.674, 0.793), scuff_gate)
scuffs = mul(scuffs, interval(Y, 0.12, 1.57, 0.12))
skin_color = mix(skin_color, (0.526, 0.589, 0.590),
                 mul(scuffs, 0.228), 9, label="Light abrasion")

# A faint, irregularly worn area on the jaw.
jaw_y = interval(Y, 0.018, 0.185, 0.047)
jaw_center = sub(-0.015, mul(Y, 0.154))
jaw_distance = scalar('ABSOLUTE', sub(Z, jaw_center))
jaw_width = sub(1.0, ramp_scalar(jaw_distance, 0.004, 0.015))
jaw_rub = mul(mul(jaw_y, jaw_width), ramp_scalar(medium, 0.35, 0.69))
skin_color = mix(skin_color, (0.417, 0.405, 0.360),
                 mul(jaw_rub, 0.33), 9, label="Jaw line rub")

# Fine rays belong to the thin membrane's surface and continue on both sides.
ray_active = saturate(ray_kind)
finlet_mask = ramp_scalar(ray_kind, 1.18, 1.82)
phase = add(mul(ray_u, TAU), mul(sub(medium, 0.5), 0.26))
ray_cos = scalar('COSINE', phase)
ray_ridge = scalar('POWER', maximum(0.0, add(0.5, mul(0.5, ray_cos))), 5.0)
ray_ridge = mul(ray_ridge, ray_active)
ray_fade = add(0.34, mul(0.66, ray_v))
ray_ridge = mul(ray_ridge, ray_fade)
fin_tone = add(0.865, add(mul(0.18, medium), mul(0.168, ray_ridge)))
fin_color = mix(pigment, gray(fin_tone), 1.0, 7, 'MULTIPLY')
fin_edge_u = minimum(ray_u, sub(3.0, ray_u))
fin_edge_side = sub(1.0, ramp_scalar(fin_edge_u, 0.035, 0.225))
fin_edge_tip = ramp_scalar(ray_v, 0.883, 0.982)
fin_edge = mul(finlet_mask, maximum(fin_edge_side, fin_edge_tip))
fin_color = mix(fin_color, (0.009, 0.013, 0.014), fin_edge, 8,
                label="Dusky black finlet margins")
surface_color = mix(fin_color, skin_color, skin, 10)

# Radial lens coordinates keep the circular eye independent of head curvature.
lens_xy = combine(eye_u, eye_v, 0.0)
radius = vecmath('LENGTH', lens_xy, col=4)
lens_mask = mul(eye_present, sub(1.0, ramp_scalar(radius, 0.955, 1.013)))
iris_dir = vecmath('NORMALIZE', lens_xy, col=4)
iris_noise = noise(iris_dir, 16.0, 2.1, 0.56, 0.15,
                   "Radial iris fibres", 5)
iris = color_ramp(radius, [
    (0.000, (0.0010, 0.0015, 0.0018)),
    (0.473, (0.0012, 0.0017, 0.0023)),
    (0.522, (0.0040, 0.0055, 0.0052)),
    (0.568, (0.1050, 0.1010, 0.0380)),
    (0.670, (0.2040, 0.1730, 0.0590)),
    (0.760, (0.1390, 0.1390, 0.0460)),
    (0.857, (0.0520, 0.0680, 0.0270)),
    (0.918, (0.0110, 0.0180, 0.0120)),
    (1.000, (0.0030, 0.0060, 0.0060)),
], "Black pupil and dark golden-green iris", 8)
iris_zone = interval(radius, 0.560, 0.889, 0.035)
iris_variation = add(1.0, mul(mul(sub(iris_noise, 0.5), 0.75), iris_zone))
iris = mix(iris, gray(iris_variation), 1.0, 9, 'MULTIPLY')
final_color = mix(surface_color, iris, lens_mask, 11,
                  label="Continuous wet cornea")

# The corselet is confined to a small area behind the operculum.
# Scale boundaries affect only the normal, never the albedo.
corselet_end = add(0.695, mul(0.066, sub(1.0,
                      scalar('ABSOLUTE', latitude))))
corselet_y = mul(ramp_scalar(Y, 0.487, 0.545),
                  sub(1.0, ramp_scalar(sub(Y, corselet_end), -0.045, 0.035)))
corselet_z = interval(latitude, -0.68, 0.78, 0.13)
corselet = mul(mul(corselet_y, corselet_z), skin)
intact = ramp_scalar(noise(P, 31.0, 2.8, 0.57, 0.20,
                           "Small areas of lost scales"), 0.31, 0.47)
corselet = mul(corselet, intact)

scale_coords = vecmath('MULTIPLY', P, (1.0, 0.91, 1.30))
vor = node("ShaderNodeTexVoronoi", "Fine embedded corselet scales", 4)
vor.voronoi_dimensions = '3D'
vor.feature = 'DISTANCE_TO_EDGE'
put(vor.inputs["Vector"], scale_coords)
vor.inputs["Scale"].default_value = 137.0
vor.inputs["Randomness"].default_value = 0.84
scale_boundary = sub(1.0, ramp_scalar(vor.outputs["Distance"], 0.008, 0.129))
scale_height = mul(corselet, scale_boundary)

# Physical wet roughness is deliberately nonuniform. Metallic response is
# restricted to a small fraction of the pale silver flank.
wet_patch = add(mul(sub(wet_field, 0.5), 0.097),
                mul(sub(rub, 0.5), 0.079))
wet_patch = add(wet_patch, mul(sub(broad, 0.5), 0.050))
roughness = add(base_rough, wet_patch, 8)
roughness = add(roughness, mul(scuffs, mul(skin, 0.064)), 8)
roughness = sub(roughness, mul(ray_ridge, 0.020), 8)
roughness = minimum(maximum(roughness, 0.102, 9), 0.322, 9)
corneal_roughness = add(0.037, mul(radius, 0.019))
roughness = blend_scalar(roughness, corneal_roughness, lens_mask, 10)

silver_zone = mul(interval(latitude, -0.82, 0.16, 0.19), skin)
metallic = mul(silver_zone, add(0.032, mul(broad, 0.052)), 9)

height_grain = mul(sub(fine, 0.5), 0.108)
height_slime = mul(sub(rub, 0.5), 0.082)
height_surface = add(height_grain, height_slime, 8)
height_surface = sub(height_surface, mul(scale_height, 0.255), 8)
height_surface = add(height_surface, mul(ray_ridge, 0.86), 8)
height_surface = sub(height_surface, mul(scuffs, mul(skin, 0.12)), 8)
height_surface = mul(height_surface, sub(1.0, lens_mask), 9)

bump = node("ShaderNodeBump", "Shallow rays, scales and wet microrelief", 11)
bump.inputs["Strength"].default_value = 0.33
bump.inputs["Distance"].default_value = 0.00031
put(bump.inputs["Height"], height_surface)

bsdf = node("ShaderNodeBsdfPrincipled", "Bluefin wet skin", 13)
put(bsdf.inputs["Base Color"], final_color)
put(bsdf.inputs["Metallic"], metallic)
put(bsdf.inputs["Roughness"], roughness)
put(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Surface", 15)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
mesh.materials.append(mat)

for poly in mesh.polygons:
    poly.material_index = 0
    poly.use_smooth = True

mesh.update()
