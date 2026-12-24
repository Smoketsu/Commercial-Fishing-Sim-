import bpy
import bmesh
import mathutils
import math
import random

random.seed(730219)
rng = random.Random(730219)

pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
Vector = mathutils.Vector

# Atlantic pollock, Pollachius virens.
# Metres, Z up, nose at the origin, tail towards positive Y.

V = []
A = []
R = []
F = []
T = []
D = []
SHARP = set()
SEAMS = set()

SKIN = 0
EYE = 1
NOSTRIL = 2
MOUTH = 3
TONGUE = 4
TOOTH = 5
FIN = 6
PELVIC = 7
CAUDAL = 8
GILL = 9


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def vert(x, y, z, a=0.0, b=0.0, c=0.0,
         phase=0.0, span=0.0, kind=0.0):
    i = len(V)
    V.append((float(x), float(y), float(z)))
    A.append((float(a), float(b), float(c)))
    R.append((float(phase), float(span), float(kind)))
    return i


def face(ids, tissue=SKIN, detail=1.0):
    clean = []
    for i in ids:
        if not clean or clean[-1] != i:
            clean.append(i)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    if len(clean) < 3 or len(set(clean)) != len(clean):
        return
    F.append(tuple(clean))
    T.append(float(tissue))
    D.append(float(detail))


def key(a, b):
    return min(a, b), max(a, b)


def seam(a, b):
    if a != b:
        SEAMS.add(key(a, b))


def sharp(a, b):
    if a != b:
        SHARP.add(key(a, b))
        seam(a, b)


def mark_row(row, closed=True, hard=False):
    fn = sharp if hard else seam
    for j in range(len(row) if closed else len(row) - 1):
        fn(row[j], row[(j + 1) % len(row)])


def bridge(a, b, tissue=SKIN, detail=1.0, closed=True):
    assert len(a) == len(b)
    for i in range(len(a) if closed else len(a) - 1):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), tissue, detail)


def fan(row, center, tissue=SKIN, detail=1.0):
    for i in range(len(row)):
        face((center, row[i], row[(i + 1) % len(row)]),
             tissue, detail)


def connect(a, b, tissue, detail):
    # Join two ordered open strips, allowing a shared endpoint.
    i = 0
    j = 0

    while i < len(a) - 1 or j < len(b) - 1:
        va = a[i][1]
        vb = b[j][1]

        if i == len(a) - 1:
            face((va, vb, b[j + 1][1]), tissue, detail)
            j += 1
        elif j == len(b) - 1:
            face((va, vb, a[i + 1][1]), tissue, detail)
            i += 1
        else:
            ua = a[i + 1][0]
            ub = b[j + 1][0]

            if abs(ua - ub) < 1.0e-8:
                face((va, vb, b[j + 1][1], a[i + 1][1]),
                     tissue, detail)
                i += 1
                j += 1
            elif ua < ub:
                face((va, vb, a[i + 1][1]), tissue, detail)
                i += 1
            else:
                face((va, vb, b[j + 1][1]), tissue, detail)
                j += 1


def curve(values, x):
    if x <= 0.0:
        return values[0]
    if x >= len(values) - 1:
        return values[-1]

    i = int(math.floor(x))
    t = x - i
    p0 = values[max(0, i - 1)]
    p1 = values[i]
    p2 = values[i + 1]
    p3 = values[min(len(values) - 1, i + 2)]
    m0 = 0.5 * (p2 - p0)
    m1 = 0.5 * (p3 - p1)

    return ((2*t*t*t - 3*t*t + 1) * p1 +
            (t*t*t - 2*t*t + t) * m0 +
            (-2*t*t*t + 3*t*t) * p2 +
            (t*t*t - t*t) * m1)


def profile(table, y, column):
    if y <= table[0][0]:
        return table[0][column]
    if y >= table[-1][0]:
        return table[-1][column]

    i = 0
    while table[i + 1][0] < y:
        i += 1

    p = table[max(0, i - 1)]
    a = table[i]
    b = table[i + 1]
    q = table[min(len(table) - 1, i + 2)]
    h = b[0] - a[0]
    t = (y - a[0]) / h
    m0 = h * (b[column] - p[column]) / (b[0] - p[0])
    m1 = h * (q[column] - a[column]) / (q[0] - a[0])

    if abs(b[column] - a[column]) < 1.0e-10:
        m0 = 0.0
        m1 = 0.0

    return ((2*t*t*t - 3*t*t + 1) * a[column] +
            (t*t*t - 2*t*t + t) * m0 +
            (-2*t*t*t + 3*t*t) * b[column] +
            (t*t*t - t*t) * m1)


N = 20
Y0 = 0.145
DY = 0.012


def station(i):
    return Y0 + i * DY


BODY = [
    (0.064, 0.0262, 0.0360),
    (0.074, 0.0285, 0.0395),
    (0.085, 0.0307, 0.0433),
    (0.100, 0.0334, 0.0480),
    (0.116, 0.0358, 0.0528),
    (0.131, 0.0376, 0.0569),
    (0.145, 0.0387, 0.0598),
    (0.169, 0.0399, 0.0633),
    (0.193, 0.0408, 0.0654),
    (0.217, 0.0410, 0.0660),
    (0.241, 0.0407, 0.0655),
    (0.277, 0.0391, 0.0627),
    (0.313, 0.0362, 0.0580),
    (0.349, 0.0325, 0.0515),
    (0.385, 0.0279, 0.0440),
    (0.421, 0.0226, 0.0354),
    (0.457, 0.0167, 0.0261),
    (0.481, 0.0131, 0.0203),
    (0.493, 0.0118, 0.0186),
    (0.505, 0.0106, 0.0178),
]


def width(y):
    return min(0.041, profile(BODY, y, 1))


def height(y):
    return min(0.066, profile(BODY, y, 2))


def section_point(y, j, shift):
    theta = tau * j / N
    theta += shift * sin(theta)
    s = sin(theta)
    c = cos(theta)
    w = width(y)
    h = height(y)

    x = w * s * (1.0 + 0.043*c*c + 0.029*c)

    if abs(s) < 1.0e-9:
        x = 0.0
    if abs(c) < 1.0e-9:
        x = math.copysign(w, s)

    cheek = math.exp(-((y - 0.084) / 0.023)**2)
    cheek *= math.exp(-((c + 0.24) / 0.43)**2)
    x *= 1.0 + 0.032 * cheek

    return x, h * c, c


def body_ring(y, shift=0.0):
    row = []
    for j in range(N):
        x, z, c = section_point(y, j, shift)
        row.append(vert(x, y, z, c, 0.0, 0.0,
                        (c + 1.0) * 10.0, 0.0, 2.0))
    return row


head_rows = [
    body_ring(0.064, 0.425),
    body_ring(0.074, 0.333),
    body_ring(0.085, 0.236),
]

for a, b in zip(head_rows, head_rows[1:]):
    bridge(a, b, SKIN, 3.55)
    seam(a[0], b[0])
    seam(a[10], b[10])

trunk = [body_ring(Y0)]

for i in range(1, 31):
    row = body_ring(station(i))
    bridge(trunk[-1], row, SKIN, 1.0)
    seam(trunk[-1][0], row[0])
    seam(trunk[-1][10], row[10])
    trunk.append(row)

for i in (0, 15, 30):
    mark_row(trunk[i])

# Integrated cheek and operculum.
# The returning folds form only the free posterior gill margin.

op_half = [
    0.0, 1.0, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0,
    5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 9.0, 10.0
]

op_angles = op_half + [
    20.0 - x for x in reversed(op_half[1:-1])
]

op_edge_y = [
    0.1130, 0.1130, 0.1140, 0.1209, 0.1292,
    0.1361, 0.1408, 0.1431, 0.1438, 0.1435,
    0.1421, 0.1392, 0.1343, 0.1274, 0.1182,
    0.1130, 0.1130
]

op_open = [
    0.0, 0.0, 0.0, 0.12, 0.42, 0.72, 0.91, 0.985,
    1.0, 1.0, 0.985, 0.925, 0.77, 0.51, 0.195, 0.0, 0.0
]

op_rows = []

for layer in range(9):
    row = []

    for j in op_angles:
        jj = j if j <= 10.0 else 20.0 - j
        ix = op_half.index(jj)
        e = op_edge_y[ix]
        opening = op_open[ix]
        side = 1.0 if j < 10.0 else -1.0
        fold = smooth(0.08, 0.88, opening)
        room = Y0 - e
        forward = e - 0.085

        if layer == 0:
            y = 0.085 + 0.244 * forward
            lift = 0.00023
            shadow = 0.0
        elif layer == 1:
            y = 0.085 + 0.508 * forward
            lift = 0.00065
            shadow = 0.0
        elif layer == 2:
            y = 0.085 + 0.764 * forward
            lift = 0.00087 + 0.00034 * opening
            shadow = 0.0
        elif layer == 3:
            y = e - lerp(0.105 * forward, 0.00235, fold)
            lift = 0.00065 + 0.00123 * opening
            shadow = 0.0
        elif layer == 4:
            y = e
            lift = 0.00036 + 0.00194 * opening
            shadow = 0.018 * opening
        elif layer == 5:
            y = lerp(e + room * 0.145, e + 0.00016, fold)
            lift = 0.00022 + 0.00147 * opening
            shadow = 0.23 * opening
        elif layer == 6:
            y = lerp(e + room * 0.355, e - 0.00165, fold)
            lift = 0.00010 + 0.00036 * opening
            shadow = 0.82 * opening
        elif layer == 7:
            y = lerp(e + room * 0.58, e - 0.00072, fold)
            lift = -0.00064 * opening
            shadow = 0.98 * opening
        else:
            y = lerp(e + room * 0.81, e + 0.00057, fold)
            lift = -0.00017 * opening
            shadow = 0.28 * opening

        y = min(y, Y0 - 0.00022)
        progress = clamp((y - 0.085) / 0.060)
        angular_shift = 0.236 * (1.0 - progress)**1.43

        x, z, c = section_point(y, j, angular_shift)

        cheek_weight = (
            smooth(1.5, 3.6, jj) *
            (1.0 - smooth(7.35, 9.15, jj))
        )

        lifting_weight = max(cheek_weight, opening)

        if layer < 4:
            lift *= cheek_weight
        else:
            lift *= lifting_weight

        if j in (0.0, 10.0):
            x = 0.0
            lift = 0.0
        else:
            x += side * lift

        if layer >= 7 and abs(j - round(j)) > 0.1:
            lo = int(math.floor(j))
            hi = lo + 1
            x0, z0, _ = section_point(y, lo, angular_shift)
            x1, z1, _ = section_point(y, hi, angular_shift)
            align = 0.12 if layer == 7 else 0.44
            align *= smooth(0.132, 0.145, y)
            x = lerp(x, 0.5*(x0 + x1) + side*lift, align)
            z = lerp(z, 0.5*(z0 + z1), align)

        row.append(vert(x, y, z, c, 0.0, shadow,
                        (c + 1.0)*10.0, 0.0, 2.0))

    op_rows.append(row)


def angular_loop(row, parameters):
    result = [(float(u), v) for u, v in zip(parameters, row)]
    result.append((20.0, row[0]))
    return result


connect(angular_loop(head_rows[-1], range(20)),
        angular_loop(op_rows[0], op_angles), GILL, 3.8)

for i in range(8):
    bridge(op_rows[i], op_rows[i + 1], GILL,
           3.8 if i < 5 else 2.45)

connect(angular_loop(op_rows[-1], op_angles),
        angular_loop(trunk[0], range(20)), GILL, 3.0)

for j0, j1 in ((0, 0), (10, 16)):
    seam(head_rows[-1][j0], op_rows[0][j1])
    for i in range(8):
        seam(op_rows[i][j1], op_rows[i + 1][j1])
    seam(op_rows[-1][j1], trunk[0][j0])

for i, j in enumerate(op_angles):
    k = (i + 1) % len(op_angles)
    jj = min(j, 20.0 - j)
    kk = min(op_angles[k], 20.0 - op_angles[k])

    if min(jj, kk) >= 3.0 and max(jj, kk) <= 7.5:
        seam(op_rows[6][i], op_rows[6][k])

# Pointed head and slightly projecting lower jaw.

UPPER = [
    (0.0049, 0.0238, 0.0135,  0.0054, -0.0058),
    (0.0061, 0.0260, 0.0147,  0.0082, -0.0062),
    (0.0128, 0.0320, 0.0164,  0.0129, -0.0079),
    (0.0225, 0.0390, 0.0189,  0.0194, -0.0098),
    (0.0357, 0.0470, 0.0215,  0.0261, -0.0116),
    (0.0499, 0.0550, 0.0237,  0.0314, -0.0133),
]

LOWER = [
    (0.0000, 0.0230, 0.0139,  0.0000, -0.0091),
    (0.0019, 0.0253, 0.0151, -0.0038, -0.0099),
    (0.0094, 0.0315, 0.0170, -0.0124, -0.0114),
    (0.0207, 0.0387, 0.0194, -0.0215, -0.0128),
    (0.0348, 0.0468, 0.0216, -0.0286, -0.0139),
    (0.0489, 0.0548, 0.0238, -0.0329, -0.0145),
]

upper = []
lower = []

for f in range(6):
    ur = []
    lr = []

    for j in range(-5, 6):
        t = pi*j/10.0
        s = sin(t)
        c = cos(t)

        for is_upper, table, row in (
            (True, UPPER, ur), (False, LOWER, lr)
        ):
            yc, ye, w, zc, ze = table[f]
            y = lerp(yc, ye, s*s)
            blend = smooth(0.0, 5.0, f)
            z = lerp(ze, zc, lerp(c*c, c, blend))
            x = w*s*(1.0 + 0.068*blend*c)

            if j == 0:
                x = 0.0

            if not is_upper and f == 0 and j == 0:
                y = 0.0
                z = 0.0

            lip = (1.0, 0.34, 0.035, 0.0, 0.0, 0.0)[f]
            h = max(0.015, 0.016 + y*0.315)
            row.append(vert(x, y, z, clamp(z/h, -1.0, 1.0), lip))

    upper.append(ur)
    lower.append(lr)

upper.append([head_rows[0][j % N] for j in range(-5, 6)])
lower.append([head_rows[0][(10-j) % N] for j in range(-5, 6)])

for i in range(6):
    bridge(upper[i], upper[i + 1], SKIN, 3.9, False)
    bridge(lower[i], lower[i + 1], SKIN, 3.9, False)
    seam(upper[i][5], upper[i + 1][5])
    seam(lower[i][5], lower[i + 1][5])

# Sample the exterior for embedded facial structures.

exterior_triangles = []

for poly in F:
    for i in range(1, len(poly) - 1):
        a, b, c = [V[k] for k in (poly[0], poly[i], poly[i + 1])]

        if min(a[0], b[0], c[0]) < -1.0e-8:
            continue
        if min(a[1], b[1], c[1]) > 0.160:
            continue

        d = ((b[2] - c[2])*(a[1] - c[1]) +
             (c[1] - b[1])*(a[2] - c[2]))

        if abs(d) > 1.0e-13:
            exterior_triangles.append((a, b, c, d))


def surface_x(y, z):
    result = -1.0

    for a, b, c, d in exterior_triangles:
        u = ((b[2] - c[2])*(y - c[1]) +
             (c[1] - b[1])*(z - c[2])) / d

        if u < -1.0e-6 or u > 1.000001:
            continue

        v = ((c[2] - a[2])*(y - c[1]) +
             (a[1] - c[1])*(z - c[2])) / d
        w = 1.0 - u - v

        if v >= -1.0e-6 and w >= -1.0e-6:
            result = max(result, u*a[0] + v*b[0] + w*c[0])

    if result >= 0.0:
        return result

    yy = max(y, 0.064)
    return width(yy)*sqrt(max(0.0, 1.0 - (z/height(yy))**2))


# Continuous mouth cavity with a narrow rolled inner lip.

boundary = (
    upper[0][:]
    + [upper[i][-1] for i in range(1, 7)]
    + [lower[i][-1] for i in range(5, 0, -1)]
    + list(reversed(lower[0]))
    + [lower[i][0] for i in range(1, 7)]
    + [upper[i][0] for i in range(5, 0, -1)]
)

assert len(boundary) == 44
mark_row(boundary)

oral_a = []
oral_b = []
oral_c = []

for k, vi in enumerate(boundary):
    x, y, z = V[vi]
    angle = tau*(k - 5)/44.0
    sa = sin(angle)
    ca = cos(angle)
    forward = 1.0 - smooth(0.018, 0.061, y)

    ax = x*(0.949 + 0.014*(1.0 - forward))
    ay = y + 0.00058 + 0.00092*forward
    az = z - 0.00043*ca

    oral_a.append(vert(ax, ay, az, 0.17))

    cx = 0.0141*sa
    cy = 0.0731 + 0.0018*ca
    cz = -0.0088 + 0.0097*ca

    bx = lerp(ax, cx, 0.35)
    by = lerp(ay, cy, 0.35)
    bz = lerp(az, cz, 0.35) + 0.0044*ca*forward

    oral_b.append(vert(bx, by, bz, 0.72))

THROAT_SIDES = 12

for j in range(THROAT_SIDES):
    angle = tau*(j/THROAT_SIDES - 5.0/44.0)
    oral_c.append(vert(
        0.0141*sin(angle),
        0.0731 + 0.0018*cos(angle),
        -0.0088 + 0.0097*cos(angle),
        0.98
    ))

bridge(boundary, oral_a, MOUTH, 3.3)
bridge(oral_a, oral_b, MOUTH, 2.3)

oral_outer = [(i/44.0, oral_b[i]) for i in range(44)]
oral_outer.append((1.0, oral_b[0]))

oral_inner = [
    (i/THROAT_SIDES, oral_c[i]) for i in range(THROAT_SIDES)
]
oral_inner.append((1.0, oral_c[0]))

connect(oral_outer, oral_inner, MOUTH, 1.15)

for i in (0, 22):
    seam(boundary[i], oral_a[i])
    seam(oral_a[i], oral_b[i])
    seam(oral_b[i], oral_c[i*THROAT_SIDES//44])

throat = vert(0.0, 0.077, -0.009, 1.0)
fan(oral_c, throat, MOUTH, 0.8)
seam(oral_c[0], throat)
seam(oral_c[THROAT_SIDES//2], throat)

tongue_rows = []

for y, w, z, h in [
    (0.0120, 0.0044, -0.0053, 0.0023),
    (0.0230, 0.0086, -0.0087, 0.0046),
    (0.0370, 0.0071, -0.0129, 0.0041),
]:
    row = []

    for j in range(7):
        t = tau*j/7.0
        row.append(vert(w*sin(t), y, z + h*cos(t),
                        0.5 + 0.5*cos(t)))

    tongue_rows.append(row)

for i in range(2):
    bridge(tongue_rows[i], tongue_rows[i + 1], TONGUE, 2.25)
    seam(tongue_rows[i][3], tongue_rows[i + 1][3])

tongue_front = vert(0.0, 0.0093, -0.0049, 0.8)
tongue_back = vert(0.0, 0.047, -0.016, 0.3)

fan(tongue_rows[0], tongue_front, TONGUE, 2.2)
fan(tongue_rows[2], tongue_back, TONGUE, 1.4)

seam(tongue_front, tongue_rows[0][3])
seam(tongue_back, tongue_rows[2][3])

# Minute recessed teeth with low-cost closed triangular bases.

for k in (1, 2, 3, 4, 6, 7, 8, 9):
    p = Vector(V[oral_a[k]]).lerp(
        Vector(V[oral_b[k]]), rng.uniform(0.25, 0.33)
    )

    radius = rng.uniform(0.00027, 0.00039)
    row = []

    for j in range(3):
        t = tau*j/3.0
        row.append(vert(p.x + radius*cos(t),
                        p.y + radius*sin(t),
                        p.z + 0.00028))

    face(row, TOOTH, 1.0)

    tip = vert(p.x*0.98, p.y + 0.00043,
               p.z - rng.uniform(0.00077, 0.00114), 1.0)

    fan(row, tip, TOOTH, 1.2)
    seam(row[0], tip)
    mark_row(row, False)

# Vestigial chin barbel.

barbel = []

for y, z, radius in [
    (0.0145, -0.0150, 0.00068),
    (0.0153, -0.0177, 0.00033),
]:
    row = []

    for j in range(4):
        t = tau*j/4.0
        row.append(vert(radius*cos(t), y + radius*sin(t),
                        z, -0.92, 0.05))

    barbel.append(row)

bridge(barbel[0], barbel[1], SKIN, 1.7)

bb0 = vert(0.0, 0.0144, -0.0144, -0.9)
bb1 = vert(0.0, 0.0160, -0.0184, -0.98)

fan(barbel[0], bb0, SKIN, 1.7)
fan(barbel[1], bb1, SKIN, 1.7)

seam(bb0, barbel[0][0])
seam(barbel[0][0], barbel[1][0])
seam(barbel[1][0], bb1)

# Fine orbital rim and convex cornea.

for side in (-1, 1):
    ey = 0.0684
    ez = 0.0160
    ex = surface_x(ey, ez)

    slope_y = (
        surface_x(ey + 0.002, ez) -
        surface_x(ey - 0.002, ez)
    ) / 0.004

    slope_z = (
        surface_x(ey, ez + 0.002) -
        surface_x(ey, ez - 0.002)
    ) / 0.004

    eye_rows = []

    for radius, lift, coordinate, tangent_mix in [
        (0.01220, -0.00116, 1.162, 0.00),
        (0.01101,  0.00019, 1.049, 0.02),
        (0.01032,  0.00012, 0.983, 0.08),
        (0.00922,  0.00074, 0.878, 0.30),
        (0.00670,  0.00179, 0.638, 0.67),
        (0.00390,  0.00237, 0.371, 0.90),
    ]:
        row = []

        for j in range(24):
            t = tau*j/24.0
            dy = radius*cos(t)/sqrt(1.0 + slope_y*slope_y)
            dz = radius*sin(t)/sqrt(1.0 + slope_z*slope_z)

            y = ey + dy
            z = ez + dz

            skull = surface_x(y, z)
            tangent = ex + slope_y*dy + slope_z*dz
            x = lerp(skull, tangent, tangent_mix) + lift

            row.append(vert(side*x, y, z,
                            coordinate*cos(t),
                            coordinate*sin(t), float(side)))

        eye_rows.append(row)

    for a, b in zip(eye_rows, eye_rows[1:]):
        bridge(a, b, EYE, 5.8)

    fan(eye_rows[-1],
        vert(side*(ex + 0.00261), ey, ez, 0.0, 0.0, float(side)),
        EYE, 5.8)

    fan(eye_rows[0],
        vert(side*(ex - 0.0045), ey, ez, 1.25, 0.0, float(side)),
        EYE, 0.75)

    mark_row(eye_rows[0])

    # Paired nasal openings.

    for ny, nz, ry, rz, alpha in [
        (0.0424, 0.0104, 0.00202, 0.00136, 0.31),
        (0.0492, 0.0131, 0.00241, 0.00132, -0.48),
    ]:
        rows = []

        for scale, lift, dark in [
            (1.24, -0.00070, 0.00),
            (1.00,  0.00042, 0.15),
            (0.61,  0.00013, 0.94),
        ]:
            row = []

            for j in range(8):
                t = tau*j/8.0
                yy = ry*cos(t)*scale
                zz = rz*sin(t)*scale

                y = ny + yy*cos(alpha) - zz*sin(alpha)
                z = nz + yy*sin(alpha) + zz*cos(alpha)
                x = surface_x(y, z) + lift

                if scale == 1.0:
                    x += 0.00019*(0.5 + 0.5*sin(t))

                row.append(vert(side*x, y, z, dark, z/0.032))

            rows.append(row)

        bridge(rows[0], rows[1], NOSTRIL, 3.8)
        bridge(rows[1], rows[2], NOSTRIL, 3.8)

        fan(rows[2],
            vert(side*(surface_x(ny, nz) - 0.00010),
                 ny, nz, 1.0, nz/0.032),
            NOSTRIL, 3.8)

        fan(rows[0],
            vert(side*(surface_x(ny, nz) - 0.00125),
                 ny, nz, 0.0, nz/0.032),
            NOSTRIL, 0.8)

        mark_row(rows[0])

# Flexible closed fin membranes.

def tapered_sheet(front, back, edge, tissue, detail):
    for rows in (front, back):
        for a, b in zip(rows, rows[1:]):
            connect(a, b, tissue, detail)
        connect(rows[-1], edge, tissue, detail)

    for i in range(len(front[0]) - 1):
        a = front[0][i][1]
        b = front[0][i + 1][1]
        c = back[0][i + 1][1]
        d = back[0][i][1]

        face((a, b, c, d), tissue, detail)
        seam(a, b)

    for end in (0, -1):
        for j in range(len(front) - 1):
            a = front[j][end][1]
            b = front[j + 1][end][1]
            c = back[j + 1][end][1]
            d = back[j][end][1]

            face((a, b, c, d), tissue, detail)
            seam(a, b)

        p = front[-1][end][1]
        q = back[-1][end][1]
        tip = edge[end][1]

        face((p, q, tip), tissue, detail)
        seam(p, tip)

    mark_row([v for u, v in edge], False, True)


def scallops(n, leading, count, subdivisions=0):
    result = [(0.0, 0.0, 0.0)]

    for i in range(leading):
        additional = subdivisions if i < 3 else 0

        for k in range(1, additional + 1):
            u = i + k/(additional + 1.0)
            result.append((u, 0.0, 0.0))

        result.append((float(i + 1), 0.0, 0.0))

    phase = 0.0

    for i in range(leading, n):
        cuts = [0.0]

        for k in range(1, count):
            cuts.append((k + rng.uniform(-0.23, 0.23))/count)

        cuts.append(1.0)

        for k in range(count):
            lo = cuts[k]
            hi = cuts[k + 1]
            midpoint = lerp(lo, hi, rng.uniform(0.36, 0.64))

            result.append((i + midpoint, phase + 0.5,
                           rng.uniform(0.55, 1.30)))
            phase += 1.0
            result.append((i + hi, phase, 0.0))

    return result


def median_fin(start, heights, sign, leading, rays,
               phase_offset, subdivisions=0):
    n = len(heights) - 1
    heights = [h*0.001 for h in heights]
    outline = scallops(n, leading, rays, subdivisions)
    total = (n - leading)*rays
    front = []
    back = []

    variation = {
        u: rng.uniform(-0.00029, 0.00029)
        if leading < u < n else 0.0
        for u, phase, dip in outline
    }

    def make(u, t, side, ray, dip):
        y = station(start) + DY*u
        f = u/n
        h = height(y)
        elevation = curve(heights, u)
        free = smooth(n - 2.55, n, u)
        leading_edge = smooth(0.0, 1.30, u)

        base = h - 0.0049 + free*(elevation + 0.00395)
        tip = h + elevation

        if start == 2 and u < 3.0:
            tip += 0.00054*sin(pi*u/3.0)**2

        if t > 0.70:
            tip += variation.get(u, 0.0)
            tip -= dip*(0.00067 + 0.00030*sin(pi*f))

        length = max(0.00070, tip - base)
        z = sign*(base + t*length)

        camber = (
            0.00204*sin(2.8*f + phase_offset)*t*t +
            0.00134*sin(4.1*f + 0.71*phase_offset)*sin(pi*t)
        )

        camber *= 0.38 + 0.62*leading_edge
        camber += 0.00024*sin(7.2*f + phase_offset)*t*t

        if side == 0:
            half = 0.0
        else:
            half = (0.00019 + 0.00414*(1.0 - t)**2.72 +
                    0.00038*sin(pi*t)*(1.0 - f))
            half *= 1.0 - 0.70*free
            half *= 0.53 + 0.47*leading_edge

            if t > 0.70:
                half += 0.00017*(1.0 - clamp(dip))

        return vert(camber + side*half, y, z, float(sign),
                    0.0, 0.0, ray, t, 0.0)

    for side, rows in ((1, front), (-1, back)):
        for t in (0.0, 0.285):
            row = []

            for i in range(n + 1):
                f = i/n
                root_phase = total*f
                edge_phase = max(0.0, (i - leading)*rays)
                phase = lerp(root_phase, edge_phase, t**0.93)
                phase += (0.15*sin(pi*f) *
                          sin(3.3*f + phase_offset)*(1.0 - t))

                row.append((float(i), make(float(i), t, side,
                                            phase, 0.0)))

            rows.append(row)

        row = []

        for u, phase, dip in outline:
            ray = lerp(total*u/n, phase, 0.81)
            row.append((u, make(u, 0.79, side, ray, dip)))

        rows.append(row)

    edge = [(u, make(u, 1.0, 0, phase, dip))
            for u, phase, dip in outline]

    tapered_sheet(front, back, edge, FIN, 1.40)


# Three discrete dorsal fins.

median_fin(
    2, [1.0, 17.8, 32.5, 37.0, 31.2, 22.1, 13.3, 7.4],
    1, 3, 3, 0.47, 2
)

median_fin(
    10, [1.0, 13.6, 22.3, 24.8, 24.2, 22.6,
         20.9, 18.7, 16.2, 13.1, 9.7, 5.4],
    1, 2, 2, 2.18, 1
)

median_fin(
    22, [0.9, 12.3, 19.6, 21.0, 18.6, 14.8, 10.5, 5.8],
    1, 2, 3, 3.78, 0
)

# Two separate anal fins.

median_fin(
    9, [1.0, 14.6, 25.6, 28.1, 26.8, 24.5, 22.1,
        19.8, 17.1, 14.7, 11.9, 8.9, 5.1],
    -1, 2, 2, 1.79, 1
)

median_fin(
    22, [0.9, 11.9, 19.0, 20.0, 17.8, 13.9, 9.8, 5.4],
    -1, 2, 3, 4.24, 0
)


def paired_fin(side, pelvic=False):
    if pelvic:
        start = -2
        top = [-42.8, -48.4, -53.6, -58.3, -62.4, -65.9]
        bottom = [-47.4, -58.5, -66.4, -70.6, -70.0, -66.5]
        layers = (0.0, 0.27, 0.55)
        leading = 0
        count = 2
        tissue = PELVIC
    else:
        start = 0
        top = [1.0, 1.9, 2.4, 2.1, 0.9, -0.8, -2.8, -5.0, -7.1]
        bottom = [-13.5, -20.8, -25.2, -26.3, -24.9,
                  -21.6, -17.2, -12.5, -7.7]
        layers = (0.0, 0.20, 0.51)
        leading = 1
        count = 2
        tissue = FIN

    top = [v*0.001 for v in top]
    bottom = [v*0.001 for v in bottom]
    n = len(top) - 1
    outline = scallops(n, leading, count)
    total = (n - leading)*count

    front = []
    back = []

    variation = {
        u: rng.uniform(-0.00020, 0.00020)
        for u, phase, dip in outline
    }

    def make(u, t, layer_side, phase, dip):
        y = station(start) + DY*u
        f = u/n
        ztop = curve(top, u)
        zbottom = curve(bottom, u)

        if t > 0.75 and 0.0 < u < n:
            zbottom += dip*(0.00061 if pelvic else 0.00087)
            zbottom += variation.get(u, 0.0)

        z = lerp(ztop, zbottom, t)
        asym = float(side)

        if pelvic:
            x = (0.0098 + 0.0138*f + 0.0037*sin(pi*f) +
                 0.0034*t*sin(pi*f))
            x += 0.00035*asym*sin(pi*f)
            x += 0.00114*sin(pi*f)*sin(pi*t)
            z += 0.00046*asym*sin(pi*f)*sin(pi*t)
            z -= 0.00055*sin(pi*f)*sin(pi*t)
            half = 0.00016 + 0.00121*(1.0 - f)**2.35
        else:
            x = (0.0333 + 0.0146*(1.0 - math.exp(-4.6*f)) +
                 0.0031*f + 0.0038*sin(pi*f))
            x += 0.0025*t*sin(pi*f) + 0.0014*sin(pi*f)*sin(pi*t)
            x += 0.00046*asym*sin(pi*f)
            z += 0.00052*asym*sin(pi*f)*t
            half = 0.00027 + 0.00292*(1.0 - f)**2.6

        half *= 1.0 - 0.44*t

        if layer_side == 0:
            half = 0.0
        elif t > 0.75:
            half += (0.000085 if pelvic else 0.00012) * (
                1.0 - clamp(dip)
            )

        return vert(side*x + layer_side*half, y, z,
                    -0.75 if pelvic else -0.12,
                    0.0, 0.0, phase, 0.16*t + 0.84*f, 1.0)

    def paired_phase(u, t):
        along = clamp((u - leading)/max(1.0, n - leading))
        remaining = total*(1.0 - along)
        sweep = 0.21*sin(pi*u/n)*sin(pi*t)
        return remaining*(t**0.96) + sweep

    for layer_side, rows in ((1, front), (-1, back)):
        for t in layers:
            row = []

            for i in range(n + 1):
                phase = paired_phase(float(i), t)
                row.append((float(i), make(float(i), t, layer_side,
                                           phase, 0.0)))

            rows.append(row)

        row = []

        for u, phase, dip in outline:
            if dip > 0.0:
                continue

            pp = lerp(paired_phase(u, 0.82), total - phase, 0.17)
            row.append((u, make(u, 0.82, layer_side, pp, 0.0)))

        rows.append(row)

    edge = [(u, make(u, 1.0, 0, total - phase, dip))
            for u, phase, dip in outline]

    tapered_sheet(front, back, edge, tissue,
                  1.65 if pelvic else 1.45)


for side in (-1, 1):
    paired_fin(side, False)
    paired_fin(side, True)

# Continuous caudal fan.
# Partial axial sections extend into the rounded lobes.

tail_rows = [trunk[-1]]

tail_profiles = [
    (0.517, 0.00780, 0.0203),
    (0.529, 0.00527, 0.0295),
    (0.541, 0.00314, 0.0412),
    (0.553, 0.00173, 0.0520),
    (0.565, 0.00091, 0.0598),
]

for k, (y, w, h) in enumerate(tail_profiles, 1):
    f = k/5.0
    row = []

    for j in range(20):
        t = tau*j/20.0
        c = cos(t)
        linear_q = abs(10 - j)*0.2 - 1.0

        q = clamp(lerp(c, linear_q, smooth(0.04, 0.98, f)),
                  -1.0, 1.0)

        mag = sqrt(max(0.0, 1.0 - q*q))
        side = 1.0 if j < 10 else -1.0

        if j in (0, 10):
            side = 0.0

        x = side*w*(mag**0.78)
        x += 0.00082*sin(2.55*q + 0.44)*f*f
        phase = (q + 1.0)*10.0

        row.append(vert(x, y, h*q, q, 0.0, 0.0,
                        phase, 0.79*f, 2.0))

    bridge(tail_rows[-1], row, CAUDAL, 1.45)
    seam(tail_rows[-1][0], row[0])
    seam(tail_rows[-1][10], row[10])
    tail_rows.append(row)

last = tail_rows[-1]


def tail_pair(y, z, q, phase, span, half):
    center = (0.00082 + 0.00022*smooth(0.565, 0.600, y))
    center *= sin(2.55*q + 0.44)
    center += 0.00012*sin(5.1*q + 0.2)*smooth(0.565, 0.600, y)

    if half <= 1.0e-10:
        i = vert(center, y, z, q, 0.0, 0.0, phase, span, 2.0)
        return i, i

    a = vert(center + half, y, z, q, 0.0, 0.0, phase, span, 2.0)
    b = vert(center - half, y, z, q, 0.0, 0.0, phase, span, 2.0)

    return a, b


center_edge = tail_pair(0.5720, 0.0, 0.0, 10.0, 1.0, 0.00022)

for lobe in (-1, 1):
    edge_pairs = [center_edge]
    edge_z = [0.0]

    for j in range(1, 21):
        q = j/20.0

        if j % 2:
            q += rng.uniform(-0.0075, 0.0075)

        y = 0.5720 + 0.0280*(q**1.86)
        zabs = 0.0675*q

        if j % 2:
            y -= rng.uniform(0.00067, 0.00128)
        elif j != 20:
            y += rng.uniform(-0.00020, 0.00020)

        if j == 9:
            y = 0.5770
            zabs = 0.030375

        if j == 16:
            y = 0.5890
            zabs = 0.0540

        if j == 20:
            y = 0.6000
            zabs = 0.06700

        phase = 10.0 + lobe*j*0.5
        half = 0.000193 + 0.000058*cos(tau*phase)

        if j == 20:
            half = 0.0

        pair = tail_pair(y, lobe*zabs, lobe*zabs/0.0675,
                         phase, 1.0, half)

        edge_pairs.append(pair)
        edge_z.append(zabs)

    shoulder = tail_pair(
        0.59945, lobe*0.06605, lobe*0.97852,
        10.0 + lobe*9.82, 1.0, 0.00013
    )

    crown = tail_pair(
        0.59905, lobe*0.0675, float(lobe),
        10.0 + lobe*10.0, 0.995, 0.0
    )

    mid1 = []

    for zabs in (0.0360, 0.0420, 0.0480, 0.0540, 0.0600, 0.06445):
        q = lobe*zabs/0.06445
        half = 0.00056*(max(0.0, 1.0 - q*q)**0.40)

        mid1.append((
            zabs,
            tail_pair(0.577, lobe*zabs, q, (q + 1.0)*10.0,
                      0.864, half)
        ))

    mid2 = []

    for zabs in (0.0574, 0.0610, 0.0640, 0.06697):
        q = lobe*zabs/0.06697
        half = 0.00037*(max(0.0, 1.0 - q*q)**0.40)

        mid2.append((
            zabs,
            tail_pair(0.589, lobe*zabs, q, (q + 1.0)*10.0,
                      0.939, half)
        ))

    for s in (0, 1):
        col0 = []

        for j in range(6):
            if s == 0:
                index = (5 - lobe*j) % 20
            else:
                index = (15 + lobe*j) % 20

            col0.append((j/5.0, last[index]))

        col1 = [
            (edge_z[j]/0.06445, edge_pairs[j][s])
            for j in range(10)
        ]
        col1 += [(z/0.06445, pair[s]) for z, pair in mid1]

        col2 = [
            (edge_z[j]/0.06697, edge_pairs[j][s])
            for j in range(9, 17)
        ]
        col2 += [(z/0.06697, pair[s]) for z, pair in mid2]

        col3 = [
            (edge_z[j]/0.0675, edge_pairs[j][s])
            for j in range(16, 20)
        ]

        col3 += [
            (0.06605/0.0675, shoulder[s]),
            (0.06700/0.0675, edge_pairs[20][s]),
            (1.0, crown[s]),
        ]

        # Each successive strip begins at its shared trailing-edge
        # vertex. Earlier rim segments already belong to the preceding
        # strip and must remain free for the thickness closure.
        strip1 = col1[9:]
        strip2 = col2[7:]

        assert strip1[0][1] == col2[0][1]
        assert strip2[0][1] == col3[0][1]

        connect(col0, col1, CAUDAL, 1.50)
        connect(strip1, col2, CAUDAL, 1.50)
        connect(strip2, col3, CAUDAL, 1.55)

    outer = [
        last[0] if lobe == 1 else last[10],
        mid1[-1][1][0],
        mid2[-1][1][0],
        crown[0],
        edge_pairs[20][0]
    ]

    mark_row(outer, False)

    rim = edge_pairs[:20] + [shoulder, edge_pairs[20]]

    for j in range(len(rim) - 1):
        a, d = rim[j]
        b, c = rim[j + 1]

        face((a, b, c, d), CAUDAL, 1.0)
        sharp(a, b)

        if c != d:
            SHARP.add(key(c, d))

# Triangle accounting and topology validation before mesh creation.

triangle_count = sum(len(p) - 2 for p in F)

assert triangle_count <= 6000, (
    "Triangle budget exceeded: %d" % triangle_count
)

edge_use = {}

for poly in F:
    for j in range(len(poly)):
        k = key(poly[j], poly[(j + 1) % len(poly)])
        edge_use[k] = edge_use.get(k, 0) + 1

bad_edges = [(k, count) for k, count in edge_use.items()
             if count != 2]

assert not bad_edges, (
    "Invalid edge incidence: %s" % str(bad_edges[:12])
)

mesh = bpy.data.meshes.new("Pollock")
mesh.from_pydata(V, [], F)
mesh.update()

mesh.attributes.new("anatomy", 'FLOAT_VECTOR', 'POINT')
mesh.attributes.new("ray_field", 'FLOAT_VECTOR', 'POINT')
mesh.attributes.new("tissue", 'FLOAT', 'FACE')
mesh.attributes.new("detail", 'FLOAT', 'FACE')

anatomy_attr = mesh.attributes["anatomy"]
ray_attr = mesh.attributes["ray_field"]
tissue_attr = mesh.attributes["tissue"]
detail_attr = mesh.attributes["detail"]

for i in range(len(V)):
    anatomy_attr.data[i].vector = A[i]
    ray_attr.data[i].vector = R[i]

for i in range(len(F)):
    tissue_attr.data[i].value = T[i]
    detail_attr.data[i].value = D[i]

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()

for e in bm.edges:
    assert len(e.link_faces) == 2, (
        "Non-manifold edge %d %d" %
        (e.verts[0].index, e.verts[1].index)
    )

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    shell = [first]
    stack = [first]

    while stack:
        current = stack.pop()

        for e in current.edges:
            for adjacent in e.link_faces:
                if adjacent in remaining:
                    remaining.remove(adjacent)
                    shell.append(adjacent)
                    stack.append(adjacent)

    volume6 = 0.0
    origin = shell[0].verts[0].co.copy()

    for f in shell:
        p = f.verts[0].co - origin

        for j in range(1, len(f.verts) - 1):
            q = f.verts[j].co - origin
            r = f.verts[j + 1].co - origin
            volume6 += p.dot(q.cross(r))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=shell)

for f in bm.faces:
    f.smooth = True

for e in bm.edges:
    k = key(e.verts[0].index, e.verts[1].index)
    e.smooth = k not in SHARP
    e.seam = k in SEAMS

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert abs(min(v.co.y for v in mesh.vertices)) < 1.0e-7
assert abs(max(v.co.y for v in mesh.vertices) - 0.600) < 1.0e-6
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("Pollock", mesh)
bpy.context.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj["triangle_count"] = len(mesh.loop_triangles)
obj["texture_resolution"] = 1024
obj["atlas_minimum_coverage"] = 0.60
obj["atlas_weight_attribute"] = "detail"
obj["length_m"] = 0.600
obj["body_depth_m"] = 0.132
obj["body_thickness_m"] = 0.082

# Single procedural material and single Principled surface.

mat = bpy.data.materials.new("Pollock_Wet_Atlantic")
mat.use_nodes = True
mat.diffuse_color = (0.188, 0.229, 0.181, 1.0)
mat.roughness = 0.17
mat.metallic = 0.025

mesh.materials.append(mat)

nt = mat.node_tree
nt.nodes.clear()

nodes = nt.nodes
links = nt.links
node_index = 0


def node(kind, label=""):
    global node_index

    n = nodes.new(kind)

    if label:
        n.label = label

    n.location = (-7800 + (node_index//24)*235,
                  2300 - (node_index % 24)*185)

    node_index += 1
    return n


def put(value, socket):
    if hasattr(value, "is_output"):
        links.new(value, socket)
    else:
        socket.default_value = value


def math_node(operation, x, y=None, z=None):
    n = node("ShaderNodeMath")
    n.operation = operation

    put(x, n.inputs[0])

    if y is not None:
        put(y, n.inputs[1])
    if z is not None:
        put(z, n.inputs[2])

    return n.outputs[0]


def add(x, y):
    return math_node('ADD', x, y)


def sub(x, y):
    return math_node('SUBTRACT', x, y)


def mul(x, y):
    return math_node('MULTIPLY', x, y)


def div(x, y):
    return math_node('DIVIDE', x, y)


def absolute(x):
    return math_node('ABSOLUTE', x)


def power(x, y):
    return math_node('POWER', x, y)


def maximum(x, y):
    return math_node('MAXIMUM', x, y)


def minimum(x, y):
    return math_node('MINIMUM', x, y)


def sat(x):
    return minimum(maximum(x, 0.0), 1.0)


def mixf(f, a, b):
    return add(a, mul(f, sub(b, a)))


def smooth_range(value, a, b):
    n = node("ShaderNodeMapRange")
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True

    put(value, n.inputs['Value'])
    put(a, n.inputs['From Min'])
    put(b, n.inputs['From Max'])

    n.inputs['To Min'].default_value = 0.0
    n.inputs['To Max'].default_value = 1.0

    return n.outputs['Result']


def inv(x):
    return sub(1.0, x)


def centered(x):
    return sub(x, 0.5)


def rgb(c):
    return c[0], c[1], c[2], 1.0


def mixc(f, a, b, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    n.use_clamp = False

    put(f, n.inputs[0])
    put(a, n.inputs[1])
    put(b, n.inputs[2])

    return n.outputs[0]


def scale_color(color, value):
    n = node("ShaderNodeMixRGB")
    n.blend_type = 'MULTIPLY'
    n.inputs[0].default_value = 1.0

    put(color, n.inputs[1])

    if isinstance(value, (float, int)):
        n.inputs[2].default_value = (value, value, value, 1.0)
    else:
        put(value, n.inputs[2])

    return n.outputs[0]


def vector_math(operation, x, y=None):
    n = node("ShaderNodeVectorMath")
    n.operation = operation

    put(x, n.inputs[0])

    if y is not None:
        put(y, n.inputs[1])

    if operation in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
        return n.outputs['Value']

    return n.outputs['Vector']


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")

    put(x, n.inputs[0])
    put(y, n.inputs[1])
    put(z, n.inputs[2])

    return n.outputs[0]


def separate(v):
    n = node("ShaderNodeSeparateXYZ")
    put(v, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


def ramp(value, stops, label=""):
    n = node("ShaderNodeValToRGB", label)
    cr = n.color_ramp
    cr.interpolation = 'EASE'

    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = rgb(stops[0][1])
    cr.elements[1].position = stops[-1][0]
    cr.elements[1].color = rgb(stops[-1][1])

    for pos, col in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = rgb(col)

    put(value, n.inputs[0])
    return n.outputs['Color']


def noise(v, scale, detail=3.0, rough=0.58,
          distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'

    put(v, n.inputs['Vector'])
    put(scale, n.inputs['Scale'])
    put(detail, n.inputs['Detail'])
    put(rough, n.inputs['Roughness'])

    if 'Distortion' in n.inputs:
        put(distortion, n.inputs['Distortion'])

    return n.outputs['Fac']


def attr(name, output):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs[output]


tex = node("ShaderNodeTexCoord", "Rest-space metre coordinates")
position = tex.outputs['Object']
px, py, pz = separate(position)

a, b, c = separate(attr("anatomy", "Vector"))
phase, span, fin_kind = separate(attr("ray_field", "Vector"))
tissue = attr("tissue", "Fac")


def mask(i):
    return math_node('COMPARE', tissue, float(i), 0.1)


skin_mask = mask(SKIN)
gill_mask = mask(GILL)
eye_mask = mask(EYE)
nostril_mask = mask(NOSTRIL)
mouth_mask = mask(MOUTH)
tongue_mask = mask(TONGUE)
tooth_mask = mask(TOOTH)
fin_mask = mask(FIN)
pelvic_mask = mask(PELVIC)
tail_mask = mask(CAUDAL)

tail_blend = smooth_range(span, 0.035, 0.48)

fin_surface = add(
    add(fin_mask, pelvic_mask),
    mul(tail_mask, tail_blend)
)

skin_surface = add(
    add(skin_mask, gill_mask),
    mul(tail_mask, inv(tail_blend))
)

# Asymmetric spatial domains for pigment, scales and moisture.

long_domain = vector_math('MULTIPLY', position, (1.73, 0.65, 1.42))
micro_domain = vector_math('MULTIPLY', position, (1.13, 0.88, 1.48))
film_domain = vector_math('MULTIPLY', position, (1.79, 0.55, 1.93))

broad = noise(long_domain, 18.0, 3.4, 0.59, 0.32,
              "Broad olive and silver variation")

middle = noise(micro_domain, 53.0, 3.2, 0.62, 0.29,
               "Irregular biological pigment")

fine = noise(position, 187.0, 2.5, 0.59, 0.17,
             "Fine epidermis")

slime = noise(film_domain, 68.0, 3.7, 0.64, 0.43,
              "Uneven wet mucus")

film_break = noise(
    vector_math('ADD', micro_domain, (0.217, -0.139, 0.331)),
    109.0, 2.7, 0.62, 0.34, "Broken highlights"
)

wear = noise(
    vector_math('ADD', long_domain, (0.413, -0.297, 0.637)),
    39.0, 3.2, 0.63, 0.38, "Rubbing and scale retention"
)

warm = noise(
    vector_math('ADD', long_domain, (-0.19, 0.43, 0.267)),
    23.5, 3.3, 0.57, 0.21, "Warm flank bloom"
)

silver_flow = noise(
    vector_math('ADD', film_domain, (0.75, -0.14, 0.81)),
    31.0, 3.4, 0.60, 0.41, "Irregular silver sheen"
)

fleck_domain = combine(
    mul(px, 1.38),
    add(mul(py, 0.84), mul(centered(middle), 0.0058)),
    add(mul(pz, 1.64), mul(centered(broad), 0.011))
)

fleck_field = noise(
    fleck_domain, 86.0, 2.6, 0.59, 0.56,
    "Soft irregular pigment inclusions"
)

bronze_field = noise(
    vector_math('ADD', fleck_domain, (0.189, -0.823, 0.364)),
    58.0, 3.1, 0.61, 0.42, "Broken brass beneath skin"
)

patch_field = noise(
    vector_math('ADD', long_domain, (0.731, 0.204, -0.517)),
    29.0, 2.5, 0.59, 0.51, "Uneven pigment density"
)

streak_domain = combine(
    add(mul(px, 2.35), mul(centered(middle), 0.0041)),
    mul(py, 0.27),
    add(mul(pz, 2.8), mul(centered(broad), 0.015))
)

streak_field = noise(
    streak_domain, 91.0, 2.6, 0.55, 0.32,
    "Thin changing streams in the slime"
)

dull_field = noise(
    vector_math('ADD', long_domain, (-0.412, 0.314, 0.770)),
    25.0, 3.4, 0.59, 0.43, "Areas of disturbed mucus"
)

# Countershading with uneven transitions.

section = add(0.5, mul(a, 0.5))
section = add(section, mul(centered(broad), 0.147))
section = add(section, mul(centered(middle), 0.058))
section = add(section, mul(centered(patch_field), 0.041))
section = sat(section)

skin_color = ramp(section, [
    (0.000, (0.737, 0.776, 0.756)),
    (0.100, (0.682, 0.732, 0.711)),
    (0.220, (0.548, 0.619, 0.602)),
    (0.335, (0.398, 0.471, 0.451)),
    (0.425, (0.281, 0.343, 0.316)),
    (0.497, (0.169, 0.210, 0.163)),
    (0.570, (0.101, 0.133, 0.077)),
    (0.665, (0.052, 0.075, 0.036)),
    (0.765, (0.029, 0.044, 0.021)),
    (0.895, (0.013, 0.022, 0.011)),
    (1.000, (0.007, 0.013, 0.006)),
], "Atlantic saithe countershading")

shoulder = mul(smooth_range(section, 0.30, 0.49),
               inv(smooth_range(section, 0.57, 0.765)))

brass = mul(shoulder, mul(0.38, smooth_range(warm, 0.27, 0.73)))

skin_color = mixc(brass, skin_color, rgb((0.233, 0.219, 0.118)),
                  "Muted brass through the shoulder")

silver_band = mul(smooth_range(section, 0.09, 0.29),
                  inv(smooth_range(section, 0.38, 0.565)))

cool_silver = mul(silver_band,
                  mul(0.23, smooth_range(silver_flow, 0.28, 0.73)))

skin_color = mixc(cool_silver, skin_color,
                  rgb((0.456, 0.548, 0.549)))

pigment = add(1.0, add(mul(centered(broad), 0.42),
                       mul(centered(middle), 0.23)))

pigment = add(pigment, mul(centered(patch_field), 0.22))
skin_color = scale_color(skin_color, pigment)

body_region = mul(smooth_range(py, 0.086, 0.166),
                  inv(smooth_range(py, 0.472, 0.535)))

upper_flank = mul(smooth_range(section, 0.31, 0.56),
                  inv(smooth_range(section, 0.88, 1.0)))

dark_flecks = smooth_range(
    add(fleck_field, mul(centered(patch_field), 0.31)),
    0.555, 0.752
)

dark_flecks = mul(dark_flecks, mul(upper_flank, body_region))

dark_flecks = mul(
    dark_flecks,
    add(0.36, mul(0.64, smooth_range(wear, 0.30, 0.68)))
)

skin_color = scale_color(
    skin_color, sub(1.0, mul(dark_flecks, 0.33))
)

brassy_flecks = smooth_range(
    add(bronze_field, mul(centered(warm), 0.37)),
    0.569, 0.754
)

brassy_flecks = mul(brassy_flecks, body_region)

brassy_flecks = mul(
    brassy_flecks,
    mul(smooth_range(section, 0.32, 0.51),
        inv(smooth_range(section, 0.70, 0.91)))
)

gold_tint = mixc(broad, rgb((0.128, 0.118, 0.054)),
                 rgb((0.234, 0.205, 0.096)))

skin_color = mixc(mul(brassy_flecks, 0.27), skin_color, gold_tint,
                  "Subdued irregular brassy flecks")

# Continuous silver cheek.

head = inv(smooth_range(py, 0.119, 0.157))
cheek = mul(head, inv(smooth_range(a, 0.01, 0.59)))

cheek_color = ramp(section, [
    (0.000, (0.651, 0.701, 0.671)),
    (0.265, (0.481, 0.544, 0.512)),
    (0.435, (0.353, 0.412, 0.378)),
    (0.550, (0.199, 0.249, 0.207)),
    (0.695, (0.078, 0.106, 0.064)),
    (1.000, (0.016, 0.026, 0.013)),
], "Soft silvery cheek")

skin_color = mixc(mul(cheek, 0.73), skin_color, cheek_color)

gill_silver = mul(
    smooth_range(py, 0.080, 0.111),
    inv(smooth_range(py, 0.132, 0.150))
)

gill_silver = mul(
    gill_silver,
    mul(0.20, inv(smooth_range(section, 0.42, 0.69)))
)

skin_color = mixc(
    gill_silver, skin_color,
    mixc(silver_flow, rgb((0.282, 0.338, 0.306)),
         rgb((0.476, 0.526, 0.467)))
)

# Individually positioned soft scuffs.

def surface_patch(center, radii, angle, distortion):
    dx = sub(px, center[0])
    dy = sub(py, center[1])
    dz = sub(pz, center[2])

    along = add(mul(dy, cos(angle)), mul(dz, sin(angle)))
    across = sub(mul(dz, cos(angle)), mul(dy, sin(angle)))

    across = add(across, mul(centered(middle), distortion))
    along = add(along, mul(centered(broad), distortion*1.5))

    local = combine(div(dx, radii[0]),
                    div(along, radii[1]),
                    div(across, radii[2]))

    distance = vector_math('LENGTH', local)
    distance = add(distance, mul(centered(fleck_field), 0.33))

    return inv(smooth_range(distance, 0.37, 1.18))


scuff1 = surface_patch(
    (0.0373, 0.204, 0.017),
    (0.014, 0.024, 0.0051), -0.17, 0.0027
)

scuff2 = surface_patch(
    (-0.0331, 0.306, -0.009),
    (0.014, 0.018, 0.0040), 0.36, 0.0021
)

scuff3 = surface_patch(
    (0.0253, 0.385, -0.011),
    (0.012, 0.0140, 0.0037), -0.49, 0.0017
)

scuff4 = surface_patch(
    (-0.0382, 0.166, 0.006),
    (0.012, 0.0115, 0.0033), 0.71, 0.0015
)

scuffs = maximum(maximum(scuff1, scuff2), maximum(scuff3, scuff4))
scuffs = mul(scuffs, add(0.52, mul(0.48, wear)))

rubbed_color = mixc(
    silver_flow, rgb((0.254, 0.305, 0.271)),
    rgb((0.484, 0.523, 0.463))
)

skin_color = mixc(mul(scuffs, 0.32), skin_color, rubbed_color,
                  "Rubbed scale beds")

# Faint underside stains and isolated, tapered curved creases.

belly = mul(inv(smooth_range(section, 0.20, 0.405)),
            smooth_range(py, 0.065, 0.150))

belly = mul(belly, inv(smooth_range(py, 0.410, 0.502)))

belly_domain = combine(
    mul(px, 1.32),
    add(mul(py, 0.72), mul(centered(broad), 0.012)),
    mul(pz, 1.58)
)

grey_stain_field = noise(
    vector_math('ADD', belly_domain, (0.231, 0.912, -0.405)),
    34.0, 3.3, 0.60, 0.44, "Faint grey underside staining"
)

rose_stain_field = noise(
    vector_math('ADD', belly_domain, (-0.551, 0.273, 0.768)),
    23.0, 3.0, 0.58, 0.51, "Subtle pink-grey ventral tissue"
)

grey_stain = mul(belly, smooth_range(grey_stain_field, 0.49, 0.718))
rose_stain = mul(belly, smooth_range(rose_stain_field, 0.54, 0.734))
rose_stain = mul(rose_stain, smooth_range(warm, 0.32, 0.65))

skin_color = mixc(mul(grey_stain, 0.20), skin_color,
                  rgb((0.361, 0.409, 0.406)))

skin_color = mixc(mul(rose_stain, 0.18), skin_color,
                  rgb((0.568, 0.436, 0.409)))


def belly_crease(y0, x0, length, width0, tilt, bend):
    local = div(sub(px, x0), length)
    center_y = add(y0, mul(sub(px, x0), tilt))
    center_y = add(center_y, mul(mul(local, local), bend))
    center_y = add(center_y, mul(centered(middle), 0.00140))

    d = absolute(sub(py, center_y))
    taper = inv(smooth_range(absolute(local), 0.20, 1.0))
    soft = inv(smooth_range(d, width0*0.23, width0*1.55))

    return mul(mul(taper, soft), belly)


crease1 = belly_crease(
    0.174, -0.010, 0.019, 0.00115, 0.36, 0.0031
)

crease2 = belly_crease(
    0.251, 0.016, 0.015, 0.00124, -0.45, -0.0024
)

crease3 = belly_crease(
    0.346, -0.008, 0.020, 0.00110, 0.14, 0.0038
)

creases = maximum(crease1, maximum(crease2, crease3))
creases = mul(creases, add(0.55, mul(0.45, film_break)))

skin_color = scale_color(
    skin_color, sub(1.0, mul(creases, 0.105))
)

# Thin, gently wavering lateral canal.

line_t = sat(div(sub(py, 0.143), 0.386))
line_domain = combine(mul(px, 1.84), py, mul(pz, 0.42))

line_wander = noise(
    vector_math('ADD', line_domain, (0.371, 0.825, -0.170)),
    31.0, 2.4, 0.52, 0.17, "Soft lateral canal wander"
)

line_detail = noise(
    vector_math('ADD', line_domain, (-0.190, 0.482, 0.734)),
    87.0, 2.1, 0.55, 0.19, "Small lateral canal variations"
)

pore_domain = combine(
    mul(px, 4.3),
    add(py, mul(centered(line_detail), 0.0018)),
    mul(pz, 1.51)
)

pore_field = noise(
    pore_domain, 253.0, 1.8, 0.53, 0.32,
    "Uneven lateral line pores"
)

line_z = add(sub(0.0076, mul(line_t, 0.0054)),
             mul(0.00068, math_node('SINE', mul(line_t, pi))))

line_z = add(line_z, mul(centered(line_wander), 0.00186))
line_z = add(line_z, mul(centered(line_detail), 0.00055))
line_z = add(line_z, mul(centered(broad), 0.00046))

line_width = add(0.00091, mul(centered(line_detail), 0.00042))
line_width = mul(line_width, sub(1.0, mul(line_t, 0.20)))

line_distance = absolute(sub(pz, line_z))

line_soft = inv(smooth_range(
    line_distance, mul(line_width, 0.14), mul(line_width, 1.82)
))

pore_core = inv(smooth_range(
    line_distance, mul(line_width, 0.08), mul(line_width, 0.97)
))

pores = smooth_range(pore_field, 0.325, 0.72)

interrupted = add(
    0.60, mul(0.40, smooth_range(line_detail, 0.27, 0.68))
)

line = add(mul(line_soft, 0.59), mul(mul(pore_core, pores), 0.35))
line = mul(line, interrupted)
line = mul(line, smooth_range(py, 0.141, 0.153))
line = mul(line, sub(1.0, mul(0.43, smooth_range(py, 0.335, 0.502))))
line = mul(line, inv(smooth_range(py, 0.495, 0.529)))
line = mul(line, inv(smooth_range(absolute(a), 0.48, 0.78)))

line_color = mixc(
    line_wander, rgb((0.414, 0.466, 0.397)),
    rgb((0.614, 0.650, 0.558))
)

skin_color = mixc(line, skin_color, line_color,
                  "Pale porous lateral canal")

# Grey outer lips and recessed gill shadow.

lip_mask = mul(skin_mask, sat(b))

lip_color = mixc(
    middle, rgb((0.225, 0.251, 0.227)),
    rgb((0.375, 0.399, 0.362))
)

skin_color = mixc(mul(lip_mask, 0.46), skin_color, lip_color,
                  "Grey outer lip")

op_shadow = mul(gill_mask, sat(c))

skin_color = mixc(
    mul(op_shadow, 0.97), skin_color,
    rgb((0.012, 0.010, 0.009)), "Recess behind gill cover"
)

# Large black pupil and mottled silver-grey iris.

eye_radius = vector_math('LENGTH', combine(a, b, 0.0))

eye_direction = vector_math(
    'NORMALIZE', combine(a, b, mul(c, 0.026))
)

iris_fibres = noise(
    eye_direction, 10.7, 2.6, 0.58, 0.26,
    "Irregular radial iris fibres"
)

iris_mottle = noise(
    combine(mul(a, 1.4), mul(b, 1.68), mul(c, 0.91)),
    4.2, 3.0, 0.56, 0.27, "Mottled iris tissue"
)

iris_r = add(eye_radius, mul(centered(iris_fibres), 0.023))
iris_r = add(iris_r, mul(centered(iris_mottle), 0.019))

eye_color = ramp(iris_r, [
    (0.000, (0.00035, 0.00052, 0.00047)),
    (0.480, (0.00060, 0.00081, 0.00072)),
    (0.564, (0.00110, 0.00145, 0.00128)),
    (0.582, (0.00220, 0.00260, 0.00217)),
    (0.601, (0.02800, 0.02600, 0.01600)),
    (0.635, (0.12900, 0.12700, 0.08700)),
    (0.696, (0.23600, 0.24600, 0.19000)),
    (0.748, (0.21600, 0.22800, 0.18200)),
    (0.812, (0.12700, 0.14300, 0.11000)),
    (0.871, (0.05200, 0.06500, 0.04600)),
    (0.917, (0.01300, 0.01900, 0.01300)),
    (0.971, (0.00500, 0.00800, 0.00500)),
    (1.000, (0.01200, 0.01700, 0.01100)),
], "Black pupil and narrow yellow-grey iris")

iris_area = mul(
    smooth_range(eye_radius, 0.579, 0.630),
    inv(smooth_range(eye_radius, 0.848, 0.945))
)

iris_variation = add(mul(centered(iris_fibres), 0.60),
                     mul(centered(iris_mottle), 0.72))

eye_color = scale_color(
    eye_color, add(1.0, mul(iris_variation, iris_area))
)

iris_gold = mul(
    iris_area, mul(0.26, smooth_range(iris_mottle, 0.45, 0.73))
)

eye_color = mixc(iris_gold, eye_color, rgb((0.219, 0.193, 0.104)))

upper_eye_shadow = mul(
    iris_area, smooth_range(b, -0.22, 0.71)
)

eye_color = scale_color(
    eye_color, sub(1.0, mul(upper_eye_shadow, 0.47))
)

rim_color = mixc(
    middle, rgb((0.025, 0.034, 0.021)),
    rgb((0.060, 0.077, 0.045))
)

orbital_skin = mixc(
    broad, rgb((0.054, 0.075, 0.042)),
    rgb((0.135, 0.156, 0.094))
)

rim_color = mixc(smooth_range(eye_radius, 1.046, 1.155),
                 rim_color, orbital_skin)

eye_color = mixc(smooth_range(eye_radius, 0.979, 1.045),
                 eye_color, rim_color, "Fine recessed orbital margin")

nostril_color = mixc(
    a, mixc(middle, rgb((0.044, 0.059, 0.031)),
            rgb((0.106, 0.128, 0.071))),
    rgb((0.0040, 0.0048, 0.0036))
)

# Narrow dull flesh colour inside the grey lips.

mouth_depth = sat(a)

inner_lip = mixc(
    middle, rgb((0.128, 0.087, 0.079)),
    rgb((0.184, 0.132, 0.117))
)

mouth_color = mixc(
    smooth_range(mouth_depth, 0.055, 0.245),
    rgb((0.179, 0.178, 0.158)), inner_lip
)

mouth_color = mixc(
    smooth_range(mouth_depth, 0.145, 0.405),
    mouth_color, rgb((0.038, 0.022, 0.021)),
    "Narrow dull inner lip"
)

mouth_color = mixc(
    smooth_range(mouth_depth, 0.32, 0.94),
    mouth_color, rgb((0.0058, 0.0038, 0.0042)),
    "Deep hollow oral cavity"
)

tongue_color = mixc(
    mul(a, 0.72),
    rgb((0.047, 0.026, 0.026)),
    rgb((0.137, 0.081, 0.073))
)

tooth_color = mixc(
    a, rgb((0.218, 0.193, 0.149)),
    rgb((0.409, 0.385, 0.315))
)

# Irregular soft rays bifurcate towards the membrane margins.

ray_domain = combine(
    mul(phase, 0.41),
    mul(span, 0.94),
    add(mul(py, 4.3), mul(px, 8.1))
)

ray_variance = noise(
    ray_domain, 1.95, 2.2, 0.55, 0.21,
    "Individual ray variation"
)

ray_bend = noise(
    vector_math('ADD', ray_domain, (0.37, 0.72, -0.15)),
    2.3, 2.2, 0.52, 0.18, "Slightly uneven ray paths"
)

ray_phase = add(phase, mul(centered(ray_bend), 0.145))
ray_phase = add(ray_phase, mul(centered(middle), 0.084))

ray_width = add(2.52, mul(ray_variance, 2.75))
branch_start = add(0.48, mul(ray_variance, 0.25))

branch = smooth_range(
    span, branch_start, add(branch_start, 0.245)
)

branch = mul(branch, smooth_range(ray_bend, 0.22, 0.63))
split = mul(branch, add(0.110, mul(ray_variance, 0.109)))

left_wave = add(0.5, mul(0.5, math_node(
    'COSINE', mul(sub(ray_phase, split), tau)
)))

right_wave = add(0.5, mul(0.5, math_node(
    'COSINE', mul(add(ray_phase, split), tau)
)))

left_ray = power(left_wave, add(ray_width, mul(branch, 1.43)))
right_ray = power(right_wave, add(ray_width, mul(branch, 1.82)))

ray = maximum(
    left_ray,
    mul(right_ray, add(0.79, mul(0.21, ray_variance)))
)

ray = mul(ray, smooth_range(span, 0.035, 0.20))
ray = mul(ray, add(0.69, mul(fine, 0.44)))
ray = mul(ray, sub(1.0, mul(branch, 0.15)))

fin_color = ramp(sat(span), [
    (0.000, (0.065, 0.083, 0.047)),
    (0.165, (0.082, 0.104, 0.064)),
    (0.430, (0.073, 0.096, 0.067)),
    (0.710, (0.053, 0.070, 0.051)),
    (1.000, (0.030, 0.042, 0.031)),
], "Dusky olive fin membranes")

fin_color = scale_color(
    fin_color, add(0.76, add(mul(broad, 0.30), mul(middle, 0.20)))
)

fin_color = mixc(mul(ray, 0.37), fin_color,
                 rgb((0.136, 0.156, 0.109)), "Forking soft rays")

dorsal_root = mixc(
    smooth_range(a, -0.4, 0.5),
    rgb((0.194, 0.238, 0.199)),
    rgb((0.016, 0.025, 0.013))
)

paired_root = mixc(
    broad, rgb((0.080, 0.104, 0.067)),
    rgb((0.142, 0.168, 0.119))
)

root_color = mixc(
    smooth_range(fin_kind, 0.2, 0.8),
    dorsal_root, paired_root
)

fin_color = mixc(
    mul(0.58, inv(smooth_range(span, 0.0, 0.23))),
    fin_color, root_color
)

pelvic_color = mixc(
    mul(0.105, inv(smooth_range(span, 0.10, 0.77))),
    fin_color, rgb((0.153, 0.182, 0.134)),
    "Dusky thin pelvic membrane"
)

tail_color = mixc(tail_blend, skin_color, fin_color,
                  "Caudal skin to membrane transition")

base_color = skin_color

for selection, color in [
    (eye_mask, eye_color),
    (nostril_mask, nostril_color),
    (mouth_mask, mouth_color),
    (tongue_mask, tongue_color),
    (tooth_mask, tooth_color),
    (fin_mask, fin_color),
    (pelvic_mask, pelvic_color),
    (tail_mask, tail_color),
]:
    base_color = mixc(selection, base_color, color)

silver = mul(inv(smooth_range(section, 0.405, 0.705)),
             smooth_range(section, 0.015, 0.22))

metallic = mul(skin_surface, mul(silver, 0.046))
metallic = add(metallic, mul(mul(eye_mask, iris_area), 0.012))

# Broken specular reflections from the uneven wet film.

film = smooth_range(slime, 0.275, 0.725)
breakup = smooth_range(film_break, 0.29, 0.73)
slick_streak = smooth_range(streak_field, 0.48, 0.711)
dull_patch = smooth_range(dull_field, 0.537, 0.730)

streak_strength = mul(
    slick_streak, smooth_range(broad, 0.23, 0.67)
)

wet_roughness = add(
    0.073,
    add(mul(film, 0.116),
        add(mul(breakup, 0.051), mul(centered(broad), 0.045)))
)

wet_roughness = sub(wet_roughness, mul(streak_strength, 0.061))
wet_roughness = add(wet_roughness, mul(dull_patch, 0.080))
wet_roughness = add(wet_roughness, mul(scuffs, 0.077))
wet_roughness = add(wet_roughness, mul(op_shadow, 0.041))
wet_roughness = add(wet_roughness, mul(creases, 0.023))
wet_roughness = sub(wet_roughness, mul(line, 0.013))

fin_roughness = add(
    0.115, add(mul(film, 0.105), mul(breakup, 0.033))
)

fin_roughness = sub(fin_roughness, mul(ray, 0.022))
fin_roughness = sub(fin_roughness, mul(streak_strength, 0.025))

roughness = mixf(fin_surface, wet_roughness, fin_roughness)

eye_roughness = mixf(
    smooth_range(eye_radius, 0.958, 1.098),
    0.035, 0.156
)

roughness = mixf(eye_mask, roughness, eye_roughness)
roughness = mixf(nostril_mask, roughness, 0.162)
roughness = mixf(mouth_mask, roughness, add(0.124, mul(fine, 0.066)))
roughness = mixf(tongue_mask, roughness, 0.140)
roughness = mixf(tooth_mask, roughness, 0.223)
roughness = minimum(maximum(roughness, 0.033), 0.346)

# Fine overlapping scale edges affect the normal channel exclusively.

scale_y = add(py, mul(centered(broad), 0.0032))
scale_y = add(scale_y, mul(centered(middle), 0.00067))

scale_z = add(pz, mul(centered(warm), 0.00275))
scale_z = add(scale_z, mul(centered(middle), 0.00058))

row_coord = div(scale_z, 0.00324)
row_index = math_node('FLOOR', row_coord)
row_local = sub(math_node('FRACT', row_coord), 0.5)

row_offset = mul(
    math_node('MODULO', absolute(row_index), 2.0), 0.5
)

column_coord = add(div(scale_y, 0.00395), row_offset)
column_coord = add(column_coord, mul(centered(fine), 0.065))
column_local = sub(math_node('FRACT', column_coord), 0.5)

arc = sub(0.286, mul(1.30, mul(row_local, row_local)))
arc_distance = absolute(sub(column_local, arc))

scale_lip = inv(smooth_range(arc_distance, 0.020, 0.185))

scale_lip = mul(
    scale_lip,
    inv(smooth_range(absolute(row_local), 0.345, 0.50))
)

retention = inv(smooth_range(wear, 0.626, 0.790))
retention = mul(retention, smooth_range(py, 0.115, 0.166))
retention = mul(retention, inv(smooth_range(py, 0.477, 0.520)))
retention = mul(retention, inv(smooth_range(absolute(a), 0.76, 0.985)))
retention = mul(retention, inv(mul(line, 0.80)))
retention = mul(retention, inv(mul(scuffs, 0.985)))
retention = mul(retention, inv(gill_mask))

scale_relief = mul(scale_lip, retention)
canal_relief = mul(line, mul(centered(pores), 0.107))

skin_relief = add(
    mul(scale_relief, 0.57),
    add(mul(fine, 0.076),
        add(mul(slime, 0.196), mul(film_break, 0.086)))
)

skin_relief = add(skin_relief, mul(streak_strength, 0.063))
skin_relief = add(skin_relief, canal_relief)
skin_relief = sub(skin_relief, mul(creases, 0.26))
skin_relief = sub(skin_relief, mul(scuffs, 0.093))
skin_relief = mul(skin_relief, skin_surface)

fin_relief = mul(
    fin_surface, add(mul(ray, 0.77), mul(fine, 0.055))
)

soft_relief = mul(
    add(nostril_mask, add(mouth_mask, tongue_mask)),
    mul(fine, 0.065)
)

bump_height = add(skin_relief, add(fin_relief, soft_relief))

bump = node("ShaderNodeBump", "Wet scales and flexible fin rays")
put(bump_height, bump.inputs['Height'])

bump.inputs['Strength'].default_value = 0.54
bump.inputs['Distance'].default_value = 0.000255

principled = node("ShaderNodeBsdfPrincipled", "Wet Atlantic pollock")

put(base_color, principled.inputs['Base Color'])
put(metallic, principled.inputs['Metallic'])
put(roughness, principled.inputs['Roughness'])
put(bump.outputs['Normal'], principled.inputs['Normal'])

output = node("ShaderNodeOutputMaterial", "Pollock")
links.new(principled.outputs['BSDF'], output.inputs['Surface'])

principled.location = (2850, 240)
output.location = (3200, 240)
bump.location = (2540, -260)

# The external atlas stage receives seams and FACE detail weights.

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
assert mesh.attributes["detail"].domain == 'FACE'

obj["triangle_count"] = len(mesh.loop_triangles)
