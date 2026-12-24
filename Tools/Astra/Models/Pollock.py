import bpy
import bmesh
import mathutils
import math
import random

# Atlantic pollock, Pollachius virens.
# Metres, Z up, nose at the origin facing -Y.
# One mesh, one material, 31 twenty-sided trunk stations.
# The detail face attribute supplies relative texture allocation weights.

random.seed(730219)
rng = random.Random(730219)

pi = math.pi
tau = 2.0*pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
Vector = mathutils.Vector

V = []
A = []
R = []
F = []
T = []
D = []

SEAMS = set()
SHARP = set()
NORMAL_HINTS = {}

SKIN = 0
EYE = 1
FIN = 3
PELVIC = 4
CAUDAL = 5
GILL = 6

N = 20
Y0 = 0.145
DY = 0.012


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a+(b-a)*t


def smooth(a, b, x):
    t = clamp((x-a)/(b-a))
    return t*t*(3.0-2.0*t)


def station(i):
    return Y0+i*DY


def vert(x, y, z, q=0.0, crease=0.0, shadow=0.0,
         phase=0.0, span=0.0, kind=0.0):
    i = len(V)
    V.append((float(x), float(y), float(z)))
    A.append((float(q), float(crease), float(shadow)))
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

    for j in range(len(row) if closed else len(row)-1):
        fn(row[j], row[(j+1) % len(row)])


def bridge(a, b, tissue=SKIN, detail=1.0, closed=True, skip=()):
    assert len(a) == len(b)

    for i in range(len(a) if closed else len(a)-1):
        if i in skip:
            continue

        j = (i+1) % len(a)
        face((a[i], a[j], b[j], b[i]), tissue, detail)


def fan(row, center, tissue=SKIN, detail=1.0):
    for i in range(len(row)):
        face(
            (center, row[i], row[(i+1) % len(row)]),
            tissue, detail
        )


def connect(a, b, tissue=SKIN, detail=1.0):
    i = 0
    j = 0

    while i < len(a)-1 or j < len(b)-1:
        va = a[i][1]
        vb = b[j][1]

        if i == len(a)-1:
            face((va, vb, b[j+1][1]), tissue, detail)
            j += 1

        elif j == len(b)-1:
            face((va, vb, a[i+1][1]), tissue, detail)
            i += 1

        else:
            ua = a[i+1][0]
            ub = b[j+1][0]

            if abs(ua-ub) < 1.0e-8:
                face(
                    (va, vb, b[j+1][1], a[i+1][1]),
                    tissue, detail
                )
                i += 1
                j += 1

            elif ua < ub:
                face((va, vb, a[i+1][1]), tissue, detail)
                i += 1

            else:
                face((va, vb, b[j+1][1]), tissue, detail)
                j += 1


def curve(values, x):
    if x <= 0.0:
        return values[0]

    if x >= len(values)-1:
        return values[-1]

    i = int(math.floor(x))
    t = x-i

    p0 = values[max(0, i-1)]
    p1 = values[i]
    p2 = values[i+1]
    p3 = values[min(len(values)-1, i+2)]

    m0 = 0.5*(p2-p0)
    m1 = 0.5*(p3-p1)

    return (
        (2*t*t*t-3*t*t+1)*p1 +
        (t*t*t-2*t*t+t)*m0 +
        (-2*t*t*t+3*t*t)*p2 +
        (t*t*t-t*t)*m1
    )


def profile(table, y, column):
    if y <= table[0][0]:
        return table[0][column]

    if y >= table[-1][0]:
        return table[-1][column]

    i = 0

    while table[i+1][0] < y:
        i += 1

    p = table[max(0, i-1)]
    a = table[i]
    b = table[i+1]
    q = table[min(len(table)-1, i+2)]

    h = b[0]-a[0]
    t = (y-a[0])/h

    m0 = h*(b[column]-p[column])/(b[0]-p[0])
    m1 = h*(q[column]-a[column])/(q[0]-a[0])

    if abs(b[column]-a[column]) < 1.0e-10:
        m0 = 0.0
        m1 = 0.0

    return (
        (2*t*t*t-3*t*t+1)*a[column] +
        (t*t*t-2*t*t+t)*m0 +
        (-2*t*t*t+3*t*t)*b[column] +
        (t*t*t-t*t)*m1
    )


BODY = [
    (0.000, 0.0028, 0.0060),
    (0.010, 0.0108, 0.0125),
    (0.021, 0.0148, 0.0195),
    (0.035, 0.0190, 0.0260),
    (0.050, 0.0233, 0.0318),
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


def skin_q(y, z):
    return clamp(z/max(0.010, height(y)), -1.0, 1.0)


def section_point(y, j, shift=0.0):
    theta = tau*j/N
    theta += shift*sin(theta)

    s = sin(theta)
    c = cos(theta)

    w = width(y)
    h = height(y)

    x = w*s*(1.0+0.043*c*c+0.029*c)

    if abs(s) < 1.0e-9:
        x = 0.0

    if abs(c) < 1.0e-9:
        x = math.copysign(w, s)

    cheek = exp(-((y-0.084)/0.023)**2)
    cheek *= exp(-((c+0.24)/0.43)**2)

    x *= 1.0+0.028*cheek

    return x, h*c, c


def section_normal(y, j, shift=0.0):
    a = section_point(y, j-0.001, shift)
    b = section_point(y, j+0.001, shift)

    p = section_point(y-0.0002, j, shift)
    q = section_point(y+0.0002, j, shift)

    angular = Vector((b[0]-a[0], 0.0, b[1]-a[1]))
    along = Vector((q[0]-p[0], 0.0004, q[1]-p[1]))

    n = angular.cross(along)

    if n.length_squared > 1.0e-18:
        n.normalize()

    return n


def skull_x(y, z):
    q = clamp(z/height(y), -0.9999, 0.9999)
    w = width(y)

    x = w*sqrt(max(0.0, 1.0-q*q))
    x *= 1.0+0.043*q*q+0.029*q

    cheek = exp(-((y-0.084)/0.023)**2)
    cheek *= exp(-((q+0.24)/0.43)**2)

    return x*(1.0+0.028*cheek)


def body_ring(y, shift=0.0):
    row = []

    for j in range(N):
        x, z, c = section_point(y, j, shift)

        vi = vert(
            x, y, z, c, 0.0, 0.0,
            (c+1.0)*10.0, 0.0, 2.0
        )

        if y < 0.500:
            weight = 0.88 if y >= 0.085 else 0.69

            NORMAL_HINTS[vi] = (
                section_normal(y, j, shift), weight
            )

        row.append(vi)

    return row


# Main bending topology.

head_rows = [
    body_ring(0.064, 0.048),
    body_ring(0.074, 0.033),
    body_ring(0.085, 0.020),
]

for arow, brow in zip(head_rows, head_rows[1:]):
    bridge(
        arow, brow, SKIN, 4.15, True,
        (2, 3, 4, 15, 16, 17)
    )

    seam(arow[0], brow[0])
    seam(arow[10], brow[10])

trunk = [body_ring(Y0)]

for i in range(1, 31):
    row = body_ring(station(i))

    bridge(trunk[-1], row, SKIN, 1.0)

    seam(trunk[-1][0], row[0])
    seam(trunk[-1][10], row[10])

    trunk.append(row)

for i in (0, 15, 30):
    mark_row(trunk[i])


# Integrated cheek, underlying bones and returning opercular margin.

op_half = (
    [0.0, 1.0] +
    [2.0+i/3.0 for i in range(19)] +
    [9.0, 10.0]
)

op_angles = (
    op_half +
    [20.0-x for x in reversed(op_half[1:-1])]
)

op_edge_table = [
    (0.0, 0.1118),
    (1.0, 0.1118),
    (1.7, 0.1123),
    (2.0, 0.1140),
    (2.5, 0.1204),
    (3.0, 0.1280),
    (3.5, 0.1342),
    (4.0, 0.1386),
    (4.5, 0.1410),
    (5.0, 0.1418),
    (5.5, 0.1415),
    (6.0, 0.1400),
    (6.5, 0.1371),
    (7.0, 0.1323),
    (7.5, 0.1258),
    (8.0, 0.1179),
    (8.5, 0.1131),
    (9.0, 0.1118),
    (10.0, 0.1118),
]


def opercular_bone(y, c):
    cheek = exp(
        -((y-0.097)/0.0163)**2 -
        ((c+0.170)/0.405)**2
    )

    broad_plate = exp(
        -((y-0.119)/0.022)**2 -
        ((c-0.055)/0.53)**2
    )

    lower_plate = exp(
        -((y-0.111)/0.017)**2 -
        ((c+0.465)/0.212)**2
    )

    transition = exp(
        -((y-0.105+0.006*c)/0.0068)**2 -
        ((c+0.18)/0.49)**2
    )

    return (
        0.00057*cheek +
        0.00046*broad_plate +
        0.00036*lower_plate -
        0.00019*transition
    )


op_rows = []

for layer in range(9):
    row = []

    for j in op_angles:
        jj = min(j, 20.0-j)
        side = 1.0 if j < 10.0 else -1.0

        e = profile(op_edge_table, jj, 1)

        opening = (
            smooth(2.03, 4.08, jj) *
            (1.0-smooth(6.47, 8.53, jj))
        )

        fold = smooth(0.065, 0.88, opening)
        room = Y0-e
        forward = e-0.085

        if layer == 0:
            y = 0.085+0.225*forward
            lift = 0.00007
            shadow = 0.0

        elif layer == 1:
            y = 0.085+0.477*forward
            lift = 0.00016
            shadow = 0.0

        elif layer == 2:
            y = 0.085+0.735*forward
            lift = 0.00022+0.00011*opening
            shadow = 0.0

        elif layer == 3:
            y = e-lerp(0.104*forward, 0.00265, fold)
            lift = 0.00020+0.00061*opening
            shadow = 0.014*opening

        elif layer == 4:
            y = e
            lift = 0.00011+0.00092*opening
            shadow = 0.048*opening

        elif layer == 5:
            y = lerp(e+room*0.145, e+0.00018, fold)
            lift = 0.000065+0.00064*opening
            shadow = 0.255*opening

        elif layer == 6:
            y = lerp(e+room*0.355, e-0.00088, fold)
            lift = 0.000035+0.00012*opening
            shadow = 0.735*opening

        elif layer == 7:
            y = lerp(e+room*0.58, e-0.00024, fold)
            lift = -0.00030*opening
            shadow = 0.755*opening

        else:
            y = lerp(e+room*0.81, e+0.00102, fold)
            lift = -0.000055*opening
            shadow = 0.145*opening

        y = min(y, Y0-0.00023)

        progress = clamp((y-0.085)/0.060)
        shift = 0.020*(1.0-progress)**1.4

        x, z, c = section_point(y, j, shift)

        cheek_weight = (
            smooth(1.5, 3.65, jj) *
            (1.0-smooth(7.25, 9.10, jj))
        )

        lift *= max(cheek_weight, opening)

        bone_weight = (
            smooth(0.085, 0.096, y) *
            (1.0-smooth(0.128, 0.145, y))
        )

        if layer >= 5:
            bone_weight *= (0.65, 0.33, 0.16, 0.06)[layer-5]

        lift += opercular_bone(y, c)*bone_weight*cheek_weight

        if jj == 0.0 or jj == 10.0:
            x = 0.0
        else:
            x += side*lift

        if layer >= 7 and abs(j-round(j)) > 0.01:
            lo = int(math.floor(j))
            hi = lo+1
            f = j-lo

            x0, z0, _ = section_point(y, lo, shift)
            x1, z1, _ = section_point(y, hi, shift)

            align = 0.19 if layer == 7 else 0.68
            align *= smooth(0.128, 0.145, y)

            x = lerp(x, lerp(x0, x1, f)+side*lift, align)
            z = lerp(z, lerp(z0, z1, f), align)

        vi = vert(
            x, y, z, skin_q(y, z), 0.0, shadow,
            (c+1.0)*10.0, 0.0, 2.0
        )

        weights = (
            0.79, 0.54, 0.62, 0.55, 0.24,
            0.0, 0.0, 0.12, 0.74
        )

        weight = max(weights[layer], 0.91*(1.0-opening))

        if weight > 0.01:
            NORMAL_HINTS[vi] = (
                section_normal(y, j, shift), weight
            )

        row.append(vi)

    op_rows.append(row)


def angular_loop(row, parameters):
    result = [(float(u), v) for u, v in zip(parameters, row)]
    result.append((20.0, row[0]))
    return result


connect(
    angular_loop(head_rows[-1], range(N)),
    angular_loop(op_rows[0], op_angles),
    GILL, 4.35
)

for i in range(8):
    bridge(
        op_rows[i], op_rows[i+1],
        GILL, 4.4 if i < 5 else 2.85
    )

connect(
    angular_loop(op_rows[-1], op_angles),
    angular_loop(trunk[0], range(N)),
    GILL, 3.55
)

for j0, j1 in ((0, 0), (10, len(op_half)-1)):
    seam(head_rows[-1][j0], op_rows[0][j1])

    for i in range(8):
        seam(op_rows[i][j1], op_rows[i+1][j1])

    seam(op_rows[-1][j1], trunk[0][j0])

for i, j in enumerate(op_angles):
    k = (i+1) % len(op_angles)
    jj = min(j, 20.0-j)
    kk = min(op_angles[k], 20.0-op_angles[k])

    if min(jj, kk) >= 3.0 and max(jj, kk) <= 7.65:
        seam(op_rows[6][i], op_rows[6][k])


# Closed lower jaw and overlapping maxillary plate.

jaw_y = [
    0.0180, 0.0230, 0.0295, 0.0365,
    0.0435, 0.0511, 0.0550
]

jaw_w = [
    0.01305, 0.01455, 0.01660, 0.01892,
    0.02103, 0.02318, 0.02428
]

jaw_line = [
    -0.00015, -0.00024, -0.00032, -0.00039,
    -0.00043, -0.00045, -0.00043
]

jaw_margin = [
    0.00082, 0.00090, 0.00089, 0.00085,
    0.00078, 0.00065, 0.0
]

upper_center_y = [
    0.00258, 0.00560, 0.01150, 0.02070,
    0.03230, 0.04350, 0.05350
]

upper_center_z = [
    0.00212, 0.00605, 0.01290, 0.01990,
    0.02590, 0.03015, 0.03345
]

lower_center_y = [
    0.00000, 0.00195, 0.00850, 0.01850,
    0.03080, 0.04280, 0.05310
]

lower_center_z = [
    0.00000, -0.00470, -0.01280, -0.02070,
    -0.02720, -0.03145, -0.03395
]

upper = []
lower = []

for f in range(7):
    ur = []
    lr = []

    for j in range(-5, 6):
        t = j/5.0
        s = sin(pi*t*0.5)
        c = max(0.0, cos(pi*t*0.5))
        blend = smooth(0.0, 6.0, f)

        cross_x = lerp(sin(1.21*t)/sin(1.21), s, blend)
        cross_x *= 1.0+0.038*blend*c

        travel = lerp(t*t, s*s, blend)
        shape = lerp(c*c, c, smooth(0.0, 4.0, f))

        for up, row, yc, zc in (
            (True, ur, upper_center_y[f], upper_center_z[f]),
            (False, lr, lower_center_y[f], lower_center_z[f])
        ):
            if f == 6 and abs(j) == 5 and not up:
                row.append(ur[-1])
                continue

            y = lerp(yc, jaw_y[f], travel)

            ze = jaw_line[f]+(
                jaw_margin[f] if up else -jaw_margin[f]
            )

            z = lerp(ze, zc, shape)
            x = jaw_w[f]*cross_x

            lateral = smooth(0.64, 1.0, abs(t))
            end_taper = 1.0-smooth(4.85, 6.0, f)

            if up:
                plate = (
                    0.00012 +
                    0.00027*exp(-((f-4.3)/1.65)**2)
                )

                x += math.copysign(
                    lateral*end_taper*plate, t
                )

                if f == 5:
                    y += 0.00078*lateral
                    z += 0.00020*lateral

            else:
                x -= math.copysign(
                    0.00017*lateral*end_taper, t
                )

                if f == 5:
                    y -= 0.00038*lateral

            if j == 0:
                x = 0.0

            if f == 0 and j == 0 and not up:
                x, y, z = 0.0, 0.0, 0.0

            row.append(vert(x, y, z, skin_q(y, z)))

    upper.append(ur)
    lower.append(lr)

upper.append([head_rows[0][j % N] for j in range(-5, 6)])
lower.append([head_rows[0][(10-j) % N] for j in range(-5, 6)])

for i in range(7):
    upper_skip = (0, 1, 2, 7, 8, 9) if i == 6 else ()
    lower_skip = (4, 5) if i == 2 else ()

    bridge(
        upper[i], upper[i+1],
        SKIN, 4.6, False, upper_skip
    )

    bridge(
        lower[i], lower[i+1],
        SKIN, 4.5, False, lower_skip
    )

    seam(upper[i][5], upper[i+1][5])
    seam(lower[i][5], lower[i+1][5])


# Vestigial chin papilla sharing the lower jaw surface.

chin_boundary = [
    lower[2][4], lower[2][5], lower[2][6],
    lower[3][6], lower[3][5], lower[3][4]
]

chin_rows = []

for radius, offset in (
    (0.00118, 0.00004),
    (0.00036, 0.00058),
):
    row = []

    for j in range(6):
        t = -pi*0.5+(j-1)*tau/6.0

        x = radius*cos(t)
        y = 0.01455+radius*sin(t)

        z = lerp(
            lower_center_z[2], lower_center_z[3],
            (y-lower_center_y[2]) /
            (lower_center_y[3]-lower_center_y[2])
        )

        z += 0.00005*(x/0.00118)**2
        z -= offset

        row.append(vert(x, y, z, skin_q(y, z)))

    chin_rows.append(row)

bridge(chin_boundary, chin_rows[0], SKIN, 3.0)
bridge(chin_rows[0], chin_rows[1], SKIN, 2.6)

chin_tip = vert(0.0, 0.01492, -0.01902, -0.98)
fan(chin_rows[1], chin_tip, SKIN, 2.6)

seam(lower[2][5], chin_rows[0][1])
seam(chin_rows[0][1], chin_rows[1][1])
seam(chin_rows[1][1], chin_tip)
seam(chin_tip, chin_rows[1][4])
seam(chin_rows[1][4], chin_rows[0][4])
seam(chin_rows[0][4], lower[3][5])


def jaw_boundary(rows):
    return (
        [rows[i][0] for i in range(6, 0, -1)] +
        rows[0][:] +
        [rows[i][-1] for i in range(1, 7)]
    )


upper_lip = jaw_boundary(upper)
lower_lip = jaw_boundary(lower)

assert len(upper_lip) == 23
assert upper_lip[0] == lower_lip[0]
assert upper_lip[-1] == lower_lip[-1]

lip_rows = [lower_lip]

lip_sections = [
    (0.15, 0.000030, 0.00043, 0.035),
    (0.31, 0.000300, 0.00142, 0.160),
    (0.455, 0.000940, 0.00310, 0.750),
    (0.545, 0.001020, 0.00323, 0.950),
    (0.685, 0.000335, 0.00268, 0.325),
    (0.855, -0.000070, 0.00242, 0.055),
]

for level, groove, tip_y, pigment in lip_sections:
    row = []

    for k, (lo, hi) in enumerate(zip(lower_lip, upper_lip)):
        if lo == hi:
            row.append(lo)
            continue

        v = Vector(V[lo]).lerp(Vector(V[hi]), level)

        x = v.x
        y = v.y
        z = v.z

        d = abs(k-11)
        side = -1.0 if k < 11 else 1.0

        taper = 1.0-smooth(8.0, 11.1, d)
        angle = min(1.0, d/5.0)*pi*0.5

        outward = sin(angle)
        front = max(0.0, cos(angle))

        asym = 0.5+0.5*sin(0.81*d+0.47*side)

        depth_factor = (
            0.78 +
            0.19*asym +
            0.14*exp(-((d-6.4)/2.25)**2)
        )

        depth = groove*taper*depth_factor
        x -= side*outward*depth

        if d <= 5:
            y += (tip_y-0.00258*level)*front*front
            y += 0.00011*front*outward*groove/0.00102

        if d >= 8:
            corner = smooth(8.0, 10.0, d)

            y += (
                0.00084*corner*max(0.0, 2.0*level-1.0) -
                0.00030*corner*sin(pi*level)
            )*taper

            x += side*0.00012*corner*taper*level

        z -= (
            0.000065+0.000032*asym
        )*taper*sin(pi*level)

        shadow = pigment*taper*depth_factor

        row.append(vert(
            x, y, z, skin_q(y, z),
            clamp(shadow), 0.0
        ))

    lip_rows.append(row)

lip_rows.append(upper_lip)

for arow, brow in zip(lip_rows, lip_rows[1:]):
    bridge(arow, brow, SKIN, 5.2, False)

mark_row(lip_rows[3], False)


# Orbital surface integrated directly into the skull.
# The dome is shallow and the peripheral fold sits below the cheek.

def orbital_patch(side):
    ey = 0.0687
    ez = 0.01325

    grid = []

    for col in range(4):
        row = []

        for j in (5, 4, 3, 2):
            if col == 0:
                vi = upper[6][5+side*j]
            else:
                vi = head_rows[col-1][(side*j) % N]

            row.append(vi)

        grid.append(row)

    perimeter = (
        [grid[i][0] for i in range(4)] +
        [grid[3][i] for i in range(1, 4)] +
        [grid[i][3] for i in range(2, -1, -1)] +
        [grid[0][i] for i in (2, 1)]
    )

    assert len(perimeter) == 12

    slope_y = (
        skull_x(ey+0.0015, ez)-skull_x(ey-0.0015, ez)
    )/0.003

    slope_z = (
        skull_x(ey, ez+0.0015)-skull_x(ey, ez-0.0015)
    )/0.003

    sy = sqrt(1.0+slope_y*slope_y)
    sz = sqrt(1.0+slope_z*slope_z)

    angles = []

    for vi in perimeter:
        x, y, z = V[vi]
        t = math.atan2((z-ez)*sz, (y-ey)*sy)

        if angles:
            while t <= angles[-1]:
                t += tau

        angles.append(t)

    angles.append(angles[0]+tau)

    samples = []

    for j in range(12):
        samples.append(angles[j])
        samples.append(0.5*(angles[j]+angles[j+1]))

    def orbital_x(y, z):
        u = (y-ey)*sy/0.0105
        v = (z-ez)*sz/0.0105
        d = sqrt(u*u+v*v)

        dome = 0.00088*max(0.0, 1.0-d*d)**1.42

        seat = 0.000235*exp(
            -((d-0.976)/0.112)**2
        )

        seat *= 1.0+0.19*v-0.06*u*side

        socket = 0.00029*(1.0-smooth(0.53, 1.17, d))

        return skull_x(y, z)+dome-seat-socket

    def orbital_normal(y, z):
        h = 0.000065

        dy = (
            orbital_x(y+h, z)-orbital_x(y-h, z)
        )/(2.0*h)

        dz = (
            orbital_x(y, z+h)-orbital_x(y, z-h)
        )/(2.0*h)

        return Vector((float(side), -dy, -dz)).normalized()

    rings = []

    for radius in (
        0.01232, 0.01113, 0.01018,
        0.00862, 0.00608, 0.00324
    ):
        row = []

        for t in samples:
            y = ey+radius*cos(t)/sy
            z = ez+radius*sin(t)/sz
            x = orbital_x(y, z)

            u = radius/0.0105

            vi = vert(
                side*x, y, z, skin_q(y, z),
                0.0, 0.0, u*cos(t), u*sin(t), side
            )

            NORMAL_HINTS[vi] = (
                orbital_normal(y, z), 0.985
            )

            row.append(vi)

        rings.append(row)

    first = rings[0]

    for j in range(12):
        k = (j+1) % 12

        a0 = perimeter[j]
        a1 = perimeter[k]

        b0 = first[2*j]
        bm0 = first[2*j+1]
        b1 = first[(2*j+2) % 24]

        face((a0, a1, bm0), SKIN, 5.3)
        face((a0, bm0, b0), SKIN, 5.3)
        face((a1, b1, bm0), SKIN, 5.3)

    for i in range(len(rings)-1):
        bridge(rings[i], rings[i+1], EYE, 7.4)

    center = vert(
        side*orbital_x(ey, ez), ey, ez,
        skin_q(ey, ez), 0.0, 0.0,
        0.0, 0.0, side
    )

    NORMAL_HINTS[center] = (orbital_normal(ey, ez), 1.0)

    fan(rings[-1], center, EYE, 7.4)
    mark_row(rings[0])


orbital_patch(-1)
orbital_patch(1)


# Closed tapered fin membranes.

def tapered_sheet(front, back, edge, tissue, detail):
    for rows in (front, back):
        for arow, brow in zip(rows, rows[1:]):
            connect(arow, brow, tissue, detail)

        connect(rows[-1], edge, tissue, detail)

    for i in range(len(front[0])-1):
        a0 = front[0][i][1]
        b0 = front[0][i+1][1]
        c0 = back[0][i+1][1]
        d0 = back[0][i][1]

        face((a0, b0, c0, d0), tissue, detail)
        seam(a0, b0)

    for end in (0, -1):
        for j in range(len(front)-1):
            a0 = front[j][end][1]
            b0 = front[j+1][end][1]
            c0 = back[j+1][end][1]
            d0 = back[j][end][1]

            face((a0, b0, c0, d0), tissue, detail)
            seam(a0, b0)

        p = front[-1][end][1]
        q = back[-1][end][1]
        tip = edge[end][1]

        face((p, q, tip), tissue, detail)
        seam(p, tip)

    mark_row([v for u, v in edge], False, True)


def outline_samples(n, extra_leading=False):
    samples = [0.0]

    for i in range(n):
        count = 4 if extra_leading and i < 3 else 3

        for k in range(1, count):
            t = (k+rng.uniform(-0.105, 0.105))/count
            samples.append(i+t)

        samples.append(float(i+1))

    return samples


def nick_field(u, n, nicks):
    result = 0.0

    for center, width0, depth in nicks:
        result += depth*exp(-((u-center)/width0)**2)

    return (
        result*smooth(0.0, 0.6, u) *
        (1.0-smooth(n-0.62, n, u))
    )


def median_fin(start, heights, sign, leading, phase_offset):
    n = len(heights)-1
    elevations = [h*0.001 for h in heights]

    outline = outline_samples(n, True)

    roots = sorted(
        [float(i) for i in range(n+1)] +
        [n-1.5, n-0.5]
    )

    nicks = []

    for k in range(3 if n >= 10 else 2):
        nicks.append((
            rng.uniform(leading+0.3, n-0.65),
            rng.uniform(0.135, 0.29),
            rng.uniform(0.00029, 0.00068)
        ))

    front = []
    back = []

    sweep = 0.48 if sign == 1 else 0.56

    if start == 2:
        sweep = 0.54

    pitch = 0.00440 if n < 10 else 0.00465
    reference_h = height(station(start))

    def make(u, t, side):
        y = station(start)+DY*u
        f = u/n
        h = height(y)

        elevation = curve(elevations, u)

        free = smooth(n-2.08, n, u)
        leading_edge = smooth(0.0, 1.17, u)

        base = h-0.0041
        tip = h+elevation

        if start == 2 and u < 3.0:
            tip += 0.00064*sin(pi*u/3.0)**2

        soft_variation = (
            0.000105*sin(5.1*f+phase_offset) +
            0.000065*sin(12.4*f+0.61*phase_offset)
        )

        tip += soft_variation*sin(pi*f)**2
        tip -= nick_field(u, n, nicks)

        length = max(0.00046, tip-base)

        zabs = base+t*length
        z = sign*zabs

        camber = (
            0.00185*sin(2.8*f+phase_offset)*t*t +
            0.00131*sin(4.1*f+0.71*phase_offset)*sin(pi*t)
        )

        camber *= 0.34+0.66*leading_edge
        camber += 0.00027*sin(7.2*f+phase_offset)*t*t
        camber += 0.00015*sin(11.3*f+1.7*phase_offset)*t*t

        if side == 0:
            half = 0.0
        else:
            half = (
                0.000075 +
                0.00233*(1.0-t)**3.25 +
                0.00019*sin(pi*t)*(1.0-f)
            )

            half *= 1.0-0.76*free
            half *= 0.58+0.42*leading_edge

        attachment = (
            1.0-smooth(-0.0013, 0.0052, zabs-h)
        )*(1.0-free)

        edge = max(
            smooth(0.77, 1.0, t),
            0.67*free
        )

        ray = (
            (y-station(start)) -
            sweep*(zabs-reference_h)
        )/pitch

        ray += phase_offset*0.43

        vi = vert(
            camber+side*half, y, z,
            float(sign), edge, attachment,
            ray, t, 0.0
        )

        if side != 0 and t < 0.60:
            hint = Vector((
                float(side),
                -0.035*cos(3.1*f+phase_offset),
                sign*0.050
            )).normalized()

            NORMAL_HINTS[vi] = (hint, 0.38*attachment)

        return vi

    for side, rows in ((1, front), (-1, back)):
        for t in (0.0, 0.235):
            rows.append([
                (u, make(u, t, side)) for u in roots
            ])

        rows.append([
            (u, make(u, 0.735, side)) for u in outline
        ])

    edge = [
        (u, make(u, 1.0, 0)) for u in outline
    ]

    tapered_sheet(front, back, edge, FIN, 1.62)


median_fin(
    2, [0.45, 17.4, 32.1, 36.8, 31.4, 21.4, 10.6, 1.7],
    1, 3, 0.47
)

median_fin(
    10, [0.5, 13.2, 22.1, 24.7, 24.0, 22.6,
         20.8, 18.7, 15.6, 11.8, 7.0, 1.5],
    1, 2, 2.18
)

median_fin(
    22, [0.4, 12.2, 19.4, 20.9, 18.5, 14.0, 8.0, 1.5],
    1, 2, 3.78
)

median_fin(
    9, [0.5, 14.1, 25.2, 27.8, 26.5, 24.3, 22.0,
        19.7, 17.0, 14.0, 10.8, 6.6, 1.4],
    -1, 2, 1.79
)

median_fin(
    22, [0.4, 11.6, 18.8, 19.8, 17.6, 13.2, 7.6, 1.4],
    -1, 2, 4.24
)


# Paired fins with curved fleshy attachment zones.

def paired_fin(side, pelvic=False):
    if pelvic:
        start = -2

        top = [
            -42.8, -48.4, -53.6,
            -58.4, -62.6, -65.8
        ]

        bottom = [
            -47.4, -58.3, -66.0,
            -70.0, -69.4, -66.2
        ]

        tissue_id = PELVIC

    else:
        start = 0

        top = [
            0.7, 1.8, 2.1, 1.8, 0.7,
            -0.9, -2.8, -5.0, -7.15
        ]

        bottom = [
            -13.3, -20.5, -24.9, -26.0, -24.6,
            -21.4, -17.0, -12.3, -7.55
        ]

        tissue_id = FIN

    top = [v*0.001 for v in top]
    bottom = [v*0.001 for v in bottom]

    n = len(top)-1
    outline = outline_samples(n, False)

    nicks = [
        (
            rng.uniform(1.15, n-0.45),
            rng.uniform(0.13, 0.28),
            rng.uniform(0.00020, 0.00048)
        )
        for k in range(2 if pelvic else 3)
    ]

    def make(u, t, layer_side):
        y = station(start)+DY*u
        f = u/n

        ztop = curve(top, u)
        zbottom = curve(bottom, u)

        zbottom += nick_field(u, n, nicks)
        zbottom = min(zbottom, ztop-0.00025)

        z = lerp(ztop, zbottom, t)

        asym = float(side)
        bulge = sin(pi*t)

        if pelvic:
            x = (
                0.0098+0.0138*f +
                0.0037*sin(pi*f) +
                0.0034*t*sin(pi*f)
            )

            x += 0.00035*asym*sin(pi*f)
            x += 0.00114*sin(pi*f)*bulge

            z += 0.00046*asym*sin(pi*f)*bulge
            z -= 0.00055*sin(pi*f)*bulge

            half = 0.000075+0.00094*(1.0-f)**2.6

            attachment = 1.0-smooth(0.075, 0.48, f)

            ray = (
                (0.0410+z)/max(0.012, y-0.0980)
            )*16.0+5.15

        else:
            free_x = (
                0.0330 +
                0.0145*(1.0-exp(-4.65*f)) +
                0.0031*f +
                0.0038*sin(pi*f)
            )

            free_x += 0.0025*t*sin(pi*f)
            free_x += 0.0014*sin(pi*f)*bulge
            free_x += 0.00044*asym*sin(pi*f)

            z += 0.00048*asym*sin(pi*f)*t

            base_x = skull_x(y, z)

            root_offset = (
                -0.00345 +
                0.00520*smooth(0.0, 1.65, u) +
                0.00218*bulge*smooth(0.0, 1.05, u)
            )

            root_offset -= (
                0.00064*(1.0-bulge) *
                (1.0-smooth(0.5, 2.4, u))
            )

            root_x = base_x+root_offset

            x = lerp(
                root_x, free_x,
                smooth(0.85, 2.85, u)
            )

            half = (
                0.000095 +
                0.00162*(1.0-f)**3.4 +
                0.00061*exp(-((u-1.3)/0.94)**2)
            )

            attachment = 1.0-smooth(0.055, 0.355, f)

            ray = (
                (0.0032-z)/max(0.020, y-0.114)
            )*26.0+0.65

        half *= (0.50+0.50*bulge)*(1.0-0.46*t)

        if layer_side == 0:
            half = 0.0

        edge = max(
            smooth(0.765, 1.0, t),
            0.53*(1.0-smooth(0.0, 0.17, t)),
            0.92*smooth(0.83, 1.0, f)
        )

        vi = vert(
            side*x+layer_side*half, y, z,
            skin_q(y, z), edge, attachment,
            ray, 0.20*t+0.80*f, 1.0
        )

        if not pelvic and layer_side == side and u < 2.45:
            hint = Vector((
                float(side),
                -0.16+0.065*u,
                0.32*skin_q(y, z)
            )).normalized()

            NORMAL_HINTS[vi] = (hint, 0.60*attachment)

        return vi

    ridge = []

    for i in range(2*n+1):
        u = i*0.5
        ridge.append((u, make(u, 0.0, 0)))

    front = [ridge]
    back = [ridge]

    for layer_side, rows in ((1, front), (-1, back)):
        for t in (0.105, 0.365, 0.645, 0.895):
            row = []

            for i in range(n+1):
                u = float(i)
                row.append((u, make(u, t, layer_side)))

            rows.append(row)

    edge = [
        (u, make(u, 1.0, 0)) for u in outline
    ]

    tapered_sheet(
        front, back, edge, tissue_id,
        1.95 if pelvic else 1.82
    )

    mark_row([v for u, v in ridge], False, True)


for side in (-1, 1):
    paired_fin(side, False)
    paired_fin(side, True)


# Continuous caudal peduncle and shallowly forked tail.

tail_rows = [trunk[-1]]

tail_profiles = [
    (0.517, 0.00775, 0.0203),
    (0.529, 0.00514, 0.0295),
    (0.541, 0.00289, 0.0412),
    (0.553, 0.00147, 0.0520),
    (0.565, 0.00074, 0.0598),
]


def tail_phase(y, z):
    return 10.0+14.86*z/max(0.024, y-0.500)


for k, (y, w, h) in enumerate(tail_profiles, 1):
    f = k/5.0
    row = []

    for j in range(N):
        t = tau*j/N
        c = cos(t)

        linear_q = abs(10-j)*0.2-1.0

        q = clamp(
            lerp(c, linear_q, smooth(0.04, 0.98, f)),
            -1.0, 1.0
        )

        mag = sqrt(max(0.0, 1.0-q*q))
        side = 1.0 if j < 10 else -1.0

        if j in (0, 10):
            side = 0.0

        x = side*w*(mag**0.78)
        x += 0.00074*sin(2.55*q+0.44)*f*f

        z = h*q
        phase = tail_phase(y, z)

        edge = (
            smooth(0.86, 1.0, abs(q)) *
            smooth(0.19, 0.69, f)
        )

        root = 1.0-smooth(0.01, 0.57, f)

        row.append(vert(
            x, y, z, q, edge, root,
            phase, 0.79*f, 2.0
        ))

    bridge(tail_rows[-1], row, CAUDAL, 1.7)

    seam(tail_rows[-1][0], row[0])
    seam(tail_rows[-1][10], row[10])

    tail_rows.append(row)

last = tail_rows[-1]


def tail_pair(y, z, q, half, span, edge=0.0):
    center = (
        0.00074+0.00020*smooth(0.565, 0.600, y)
    )*sin(2.55*q+0.44)

    center += (
        0.00012*sin(5.1*q+0.2) *
        smooth(0.565, 0.600, y)
    )

    edge = max(edge, smooth(0.91, 1.0, abs(q)))
    phase = tail_phase(y, z)

    if half <= 1.0e-10:
        vi = vert(
            center, y, z, q, edge, 0.0,
            phase, span, 2.0
        )
        return vi, vi

    a0 = vert(
        center+half, y, z, q, edge, 0.0,
        phase, span, 2.0
    )

    b0 = vert(
        center-half, y, z, q, edge, 0.0,
        phase, span, 2.0
    )

    return a0, b0


center_edge = tail_pair(
    0.5715, 0.0, 0.0, 0.000115, 1.0, 1.0
)

for lobe in (-1, 1):
    edge_pairs = [center_edge]
    edge_z = [0.0]

    tail_nicks = [
        (
            rng.uniform(2.1, 7.5),
            rng.uniform(0.39, 0.67),
            rng.uniform(0.00023, 0.00047)
        ),
        (
            rng.uniform(10.5, 14.7),
            rng.uniform(0.35, 0.72),
            rng.uniform(0.00022, 0.00052)
        ),
        (
            rng.uniform(16.8, 18.5),
            0.50,
            rng.uniform(0.00015, 0.00034)
        ),
    ]

    for j in range(1, 21):
        q = j/20.0

        if j not in (9, 16, 20):
            q += rng.uniform(-0.0040, 0.0040)

        y = 0.5715+0.0285*(q**1.93)
        zabs = 0.0675*q

        for center, width0, depth in tail_nicks:
            y -= depth*exp(-((j-center)/width0)**2)

        if j == 9:
            y = 0.5770
            zabs = 0.030375

        if j == 16:
            y = 0.5890
            zabs = 0.0540

        if j == 20:
            y = 0.6000
            zabs = 0.06712

        half = 0.000092+0.000018*sin(1.31*j+lobe)

        if j == 20:
            half = 0.0

        pair = tail_pair(
            y, lobe*zabs, lobe*zabs/0.0675,
            half, 1.0, 1.0
        )

        edge_pairs.append(pair)
        edge_z.append(zabs)

    shoulder = tail_pair(
        0.59916, lobe*0.06614, lobe*0.97985,
        0.000075, 1.0, 1.0
    )

    crown = tail_pair(
        0.59865, lobe*0.0675, float(lobe),
        0.0, 0.995, 1.0
    )

    mid1 = []

    for zabs in (
        0.0360, 0.0420, 0.0480,
        0.0540, 0.0600, 0.06448
    ):
        q = lobe*zabs/0.06448
        half = 0.00043*max(0.0, 1.0-q*q)**0.40

        mid1.append((
            zabs,
            tail_pair(0.577, lobe*zabs, q, half, 0.864)
        ))

    mid2 = []

    for zabs in (0.0574, 0.0610, 0.0640, 0.06691):
        q = lobe*zabs/0.06691
        half = 0.000265*max(0.0, 1.0-q*q)**0.40

        mid2.append((
            zabs,
            tail_pair(0.589, lobe*zabs, q, half, 0.939)
        ))

    for s in (0, 1):
        col0 = []

        for j in range(6):
            if s == 0:
                index = (5-lobe*j) % N
            else:
                index = (15+lobe*j) % N

            col0.append((j/5.0, last[index]))

        col1 = [
            (edge_z[j]/0.06448, edge_pairs[j][s])
            for j in range(10)
        ]

        col1 += [
            (z/0.06448, pair[s]) for z, pair in mid1
        ]

        col2 = [
            (edge_z[j]/0.06691, edge_pairs[j][s])
            for j in range(9, 17)
        ]

        col2 += [
            (z/0.06691, pair[s]) for z, pair in mid2
        ]

        col3 = [
            (edge_z[j]/0.0675, edge_pairs[j][s])
            for j in range(16, 20)
        ]

        col3 += [
            (0.06614/0.0675, shoulder[s]),
            (0.06712/0.0675, edge_pairs[20][s]),
            (1.0, crown[s])
        ]

        strip1 = col1[9:]
        strip2 = col2[7:]

        assert strip1[0][1] == col2[0][1]
        assert strip2[0][1] == col3[0][1]

        connect(col0, col1, CAUDAL, 1.72)
        connect(strip1, col2, CAUDAL, 1.72)
        connect(strip2, col3, CAUDAL, 1.76)

    outer = [
        last[0] if lobe == 1 else last[10],
        mid1[-1][1][0],
        mid2[-1][1][0],
        crown[0],
        edge_pairs[20][0]
    ]

    mark_row(outer, False)

    rim = edge_pairs[:20]+[shoulder, edge_pairs[20]]

    for j in range(len(rim)-1):
        a0, d0 = rim[j]
        b0, c0 = rim[j+1]

        face((a0, b0, c0, d0), CAUDAL, 1.12)
        sharp(a0, b0)

        if c0 != d0:
            SHARP.add(key(c0, d0))


# Remove unused vertices from the orbital openings.

used = sorted({vi for poly in F for vi in poly})
remap = {old: new for new, old in enumerate(used)}

V = [V[i] for i in used]
A = [A[i] for i in used]
R = [R[i] for i in used]

F = [tuple(remap[i] for i in poly) for poly in F]

SEAMS = {
    key(remap[a], remap[b])
    for a, b in SEAMS if a in remap and b in remap
}

SHARP = {
    key(remap[a], remap[b])
    for a, b in SHARP if a in remap and b in remap
}

NORMAL_HINTS = {
    remap[i]: value
    for i, value in NORMAL_HINTS.items() if i in remap
}


# Validate topology and orient each closed shell independently.

triangle_count = sum(len(p)-2 for p in F)

assert triangle_count <= 6000, (
    "Triangle budget exceeded: %d" % triangle_count
)

edge_use = {}

for poly in F:
    for j in range(len(poly)):
        k = key(poly[j], poly[(j+1) % len(poly)])
        edge_use[k] = edge_use.get(k, 0)+1

bad_edges = [
    (k, count) for k, count in edge_use.items()
    if count != 2
]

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
    assert len(e.link_faces) == 2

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
        p = f.verts[0].co-origin

        for j in range(1, len(f.verts)-1):
            q = f.verts[j].co-origin
            r = f.verts[j+1].co-origin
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

if hasattr(mesh, "normals_split_custom_set"):
    custom_normals = []

    for loop in mesh.loops:
        vi = loop.vertex_index

        if vi not in NORMAL_HINTS:
            custom_normals.append((0.0, 0.0, 0.0))
            continue

        hint, weight = NORMAL_HINTS[vi]
        original = mesh.vertices[vi].normal.copy()

        if original.length_squared > 1.0e-12:
            original.normalize()

        if original.dot(hint) > 0.05:
            n = original.lerp(hint, weight)

            if n.length_squared > 1.0e-12:
                n.normalize()
                custom_normals.append(tuple(n))
            else:
                custom_normals.append((0.0, 0.0, 0.0))
        else:
            custom_normals.append((0.0, 0.0, 0.0))

    mesh.normals_split_custom_set(custom_normals)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert abs(min(v.co.y for v in mesh.vertices)) < 1.0e-7
assert abs(max(v.co.y for v in mesh.vertices)-0.600) < 1.0e-6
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
obj["bend_ring_spacing_m"] = DY
obj["bend_ring_count"] = 31
obj["bend_ring_sides"] = N


# Single four-channel procedural material.
# Colour values are scene-linear.

mat = bpy.data.materials.new("Pollock_Fresh_Atlantic")
mat.use_nodes = True
mat.diffuse_color = (0.178, 0.192, 0.154, 1.0)
mat.roughness = 0.205
mat.metallic = 0.033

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

    n.location = (
        -15200+(node_index//34)*245,
        3150-(node_index % 34)*185
    )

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


def inv(x):
    return sub(1.0, x)


def centered(x):
    return sub(x, 0.5)


def mixf(f, a0, b0):
    return add(a0, mul(f, sub(b0, a0)))


def smooth_range(value, lo, hi):
    n = node("ShaderNodeMapRange")
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True

    put(value, n.inputs['Value'])
    put(lo, n.inputs['From Min'])
    put(hi, n.inputs['From Max'])

    n.inputs['To Min'].default_value = 0.0
    n.inputs['To Max'].default_value = 1.0

    return n.outputs['Result']


def band(value, a0, a1, b0, b1):
    return mul(
        smooth_range(value, a0, a1),
        inv(smooth_range(value, b0, b1))
    )


def rgb(c):
    return c[0], c[1], c[2], 1.0


def mixc(f, a0, b0, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    n.use_clamp = False

    put(f, n.inputs[0])
    put(a0, n.inputs[1])
    put(b0, n.inputs[2])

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


def ramp(value, stops, label="", interpolation='B_SPLINE'):
    n = node("ShaderNodeValToRGB", label)
    cr = n.color_ramp
    cr.interpolation = interpolation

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


def shifted(v, offset):
    return vector_math('ADD', v, offset)


def stretched(v, scale):
    return vector_math('MULTIPLY', v, scale)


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
    return math_node('COMPARE', tissue, float(i), 0.10)


skin_mask = mask(SKIN)
gill_mask = mask(GILL)
eye_mask = mask(EYE)
fin_mask = mask(FIN)
pelvic_mask = mask(PELVIC)
tail_mask = mask(CAUDAL)

tail_blend = smooth_range(span, 0.085, 0.545)

fin_surface = add(
    add(fin_mask, pelvic_mask),
    mul(tail_mask, tail_blend)
)

skin_surface = add(
    add(skin_mask, gill_mask),
    mul(tail_mask, inv(tail_blend))
)


# Spatially independent pigment, tissue and surface-film fields.

long_domain = stretched(position, (1.67, 0.73, 1.28))
middle_domain = stretched(position, (1.14, 0.94, 1.37))
film_domain = stretched(position, (1.79, 0.54, 1.83))

broad = noise(
    long_domain, 16.5, 3.7, 0.61, 0.47,
    "Deep irregular pigment"
)

middle = noise(
    middle_domain, 46.0, 3.5, 0.62, 0.39,
    "Subcutaneous mottling"
)

fine = noise(
    position, 164.0, 2.6, 0.59, 0.27,
    "Soft epidermal variation"
)

micro = noise(
    shifted(position, (0.326, -0.461, 0.287)),
    316.0, 1.75, 0.54, 0.19,
    "Fine wet epidermis"
)

warm = noise(
    shifted(long_domain, (-0.190, 0.430, 0.267)),
    20.5, 3.4, 0.61, 0.38,
    "Warm underlying pigment"
)

cool = noise(
    shifted(middle_domain, (0.431, 0.912, -0.316)),
    35.5, 3.2, 0.61, 0.39,
    "Silver-grey variation"
)

slime = noise(
    film_domain, 55.0, 3.7, 0.62, 0.48,
    "Uneven clear surface mucus"
)

film_break = noise(
    shifted(middle_domain, (0.217, -0.139, 0.331)),
    107.0, 2.85, 0.61, 0.43,
    "Interrupted wet reflection"
)

wear = noise(
    shifted(long_domain, (0.413, -0.297, 0.637)),
    35.0, 3.4, 0.62, 0.49,
    "Local scale retention"
)

silver_flow = noise(
    shifted(film_domain, (0.750, -0.140, 0.810)),
    32.0, 3.5, 0.61, 0.51,
    "Uneven silver tissue"
)

patch_field = noise(
    shifted(long_domain, (0.731, 0.204, -0.517)),
    25.0, 3.4, 0.62, 0.52,
    "Changing chromatophore density"
)

pigment_domain = combine(
    mul(px, 1.22),
    add(mul(py, 0.93), mul(centered(middle), 0.0048)),
    add(mul(pz, 1.31), mul(centered(broad), 0.0092))
)

pigment_detail = noise(
    pigment_domain, 65.0, 3.0, 0.60, 0.51,
    "Diffuse dark pigment"
)

olive_variation = noise(
    shifted(pigment_domain, (0.189, -0.823, 0.364)),
    32.0, 3.5, 0.59, 0.41,
    "Muted olive-brown variation"
)

streak_domain = combine(
    add(mul(px, 1.92), mul(centered(middle), 0.0041)),
    add(mul(py, 0.36), mul(centered(warm), 0.0077)),
    add(mul(pz, 2.09), mul(centered(broad), 0.016))
)

streak_field = noise(
    streak_domain, 67.0, 2.85, 0.58, 0.47,
    "Broken clear film"
)

dull_field = noise(
    shifted(long_domain, (-0.412, 0.314, 0.770)),
    25.0, 3.6, 0.61, 0.53,
    "Disturbed mucus patches"
)

body_region = band(py, 0.098, 0.159, 0.469, 0.536)
head_region = inv(smooth_range(py, 0.104, 0.166))


# Countershading with a broad, irregular brassy transition.
# Lower flanks retain their warm silver under diffuse illumination.

section = add(0.5, mul(a, 0.5))
section = add(section, mul(centered(broad), 0.204))
section = add(section, mul(centered(middle), 0.101))
section = add(section, mul(centered(patch_field), 0.086))
section = add(section, mul(centered(fine), 0.021))
section = sat(section)

skin_color = ramp(section, [
    (0.000, (0.374, 0.383, 0.329)),
    (0.095, (0.411, 0.421, 0.366)),
    (0.195, (0.398, 0.413, 0.365)),
    (0.305, (0.344, 0.360, 0.317)),
    (0.405, (0.282, 0.298, 0.248)),
    (0.480, (0.219, 0.229, 0.173)),
    (0.555, (0.149, 0.155, 0.103)),
    (0.625, (0.088, 0.093, 0.055)),
    (0.715, (0.048, 0.053, 0.029)),
    (0.810, (0.025, 0.030, 0.016)),
    (0.920, (0.013, 0.016, 0.009)),
    (1.000, (0.006, 0.009, 0.005)),
], "Dark olive-brown to warm flank silver")

shoulder = band(section, 0.275, 0.45, 0.575, 0.79)
silver_band = band(section, 0.025, 0.17, 0.41, 0.64)
upper_flank = band(section, 0.305, 0.49, 0.91, 1.00)

brass = mul(
    shoulder,
    mul(0.29, smooth_range(warm, 0.22, 0.77))
)

skin_color = mixc(
    brass, skin_color,
    rgb((0.247, 0.229, 0.154)),
    "Diffuse brass beneath the lateral surface"
)

silver_tissue = mul(
    silver_band,
    mul(0.35, smooth_range(silver_flow, 0.26, 0.74))
)

skin_color = mixc(
    silver_tissue, skin_color,
    rgb((0.404, 0.421, 0.382))
)

skin_color = mixc(
    mul(
        mul(silver_band, smooth_range(cool, 0.39, 0.75)),
        0.235
    ),
    skin_color, rgb((0.226, 0.253, 0.235))
)

pigment = add(
    1.0,
    add(
        mul(centered(broad), 0.51),
        mul(centered(middle), 0.38)
    )
)

pigment = add(pigment, mul(centered(patch_field), 0.34))
pigment = add(pigment, mul(centered(fine), 0.092))

skin_color = scale_color(skin_color, pigment)

pigment_cloud = smooth_range(
    add(pigment_detail, mul(centered(patch_field), 0.28)),
    0.385, 0.753
)

pigment_cloud = mul(
    pigment_cloud,
    mul(upper_flank, mixf(body_region, 0.57, 1.0))
)

skin_color = scale_color(
    skin_color, sub(1.0, mul(pigment_cloud, 0.31))
)

olive_brown = mul(
    smooth_range(section, 0.46, 0.81),
    smooth_range(olive_variation, 0.29, 0.715)
)

brown_color = mixc(
    broad,
    rgb((0.019, 0.020, 0.011)),
    rgb((0.062, 0.057, 0.030))
)

skin_color = mixc(
    mul(olive_brown, 0.33),
    skin_color, brown_color,
    "Brown-black dorsal pigment"
)

dark_back = mul(
    smooth_range(section, 0.675, 0.965),
    smooth_range(cool, 0.27, 0.72)
)

skin_color = mixc(
    mul(dark_back, 0.34),
    skin_color, rgb((0.007, 0.011, 0.006))
)


# Pearly, irregular tissue beneath the transparent scales.

pearl_domain = combine(
    add(mul(px, 1.63), mul(centered(middle), 0.007)),
    mul(py, 0.63),
    add(mul(pz, 1.91), mul(centered(broad), 0.012))
)

pearl_field = noise(
    shifted(pearl_domain, (0.617, -0.129, 0.476)),
    52.0, 3.4, 0.61, 0.48,
    "Diffuse pearly tissue"
)

pearl_area = mul(
    body_region,
    band(section, 0.025, 0.145, 0.435, 0.655)
)

pearl_light = mul(
    pearl_area,
    smooth_range(pearl_field, 0.405, 0.73)
)

pearl_dark = mul(
    pearl_area,
    inv(smooth_range(pearl_field, 0.255, 0.535))
)

skin_color = mixc(
    mul(pearl_light, 0.275),
    skin_color, rgb((0.445, 0.455, 0.403))
)

skin_color = mixc(
    mul(pearl_dark, 0.235),
    skin_color, rgb((0.187, 0.216, 0.193))
)


# Cheek and opercular tissue.
# Low-frequency relief follows the buried bones in the mesh.

cheek = mul(
    head_region,
    inv(smooth_range(a, -0.15, 0.61))
)

cheek_color = ramp(section, [
    (0.000, (0.317, 0.328, 0.284)),
    (0.230, (0.371, 0.382, 0.330)),
    (0.405, (0.304, 0.317, 0.264)),
    (0.540, (0.181, 0.193, 0.139)),
    (0.690, (0.078, 0.087, 0.051)),
    (1.000, (0.013, 0.017, 0.009)),
], "Warm silver cheek")

cheek_color = scale_color(
    cheek_color,
    add(
        1.0,
        add(
            mul(centered(middle), 0.39),
            mul(centered(fine), 0.135)
        )
    )
)

skin_color = mixc(
    mul(cheek, 0.625), skin_color, cheek_color
)

cheek_domain = combine(
    mul(px, 1.51),
    add(py, mul(centered(broad), 0.0045)),
    add(mul(pz, 1.27), mul(centered(middle), 0.0032))
)

cheek_flow = noise(
    shifted(cheek_domain, (0.169, 0.447, -0.619)),
    77.0, 3.0, 0.60, 0.42,
    "Uneven cheek silver"
)

head_side = mul(
    band(py, 0.036, 0.060, 0.136, 0.151),
    band(a, -0.91, -0.58, 0.43, 0.75)
)


def plate_field(yc, zc, ry, rz, lean):
    dy = sub(py, yc)
    dz = sub(pz, zc)

    local_y = add(dy, mul(dz, lean))
    local_y = add(local_y, mul(centered(middle), 0.0030))

    local_z = add(
        dz, mul(centered(cheek_flow), 0.0020)
    )

    radial = vector_math(
        'LENGTH',
        combine(div(local_y, ry), div(local_z, rz), 0.0)
    )

    return inv(smooth_range(radial, 0.32, 1.18))


suborbital_plate = plate_field(
    0.0805, -0.0068, 0.0240, 0.0143, -0.27
)

cheek_plate = plate_field(
    0.1000, -0.0170, 0.0195, 0.0220, 0.36
)

opercular_plate = plate_field(
    0.1208, 0.0009, 0.0212, 0.0370, -0.12
)

plate_relief = mul(
    head_side,
    add(
        mul(suborbital_plate, 0.37),
        add(
            mul(cheek_plate, 0.49),
            mul(opercular_plate, 0.58)
        )
    )
)

plate_silver = mixc(
    cheek_flow,
    rgb((0.175, 0.202, 0.171)),
    rgb((0.425, 0.435, 0.365))
)

skin_color = mixc(
    mul(
        mul(plate_relief, inv(smooth_range(a, 0.10, 0.61))),
        0.39
    ),
    skin_color, plate_silver,
    "Silver over the cheek bones"
)

opercular_sheen = mul(
    head_side,
    mul(
        opercular_plate,
        smooth_range(cheek_flow, 0.32, 0.716)
    )
)

skin_color = mixc(
    mul(opercular_sheen, 0.19),
    skin_color,
    rgb((0.366, 0.376, 0.315))
)

cheek_warmth = mul(
    band(py, 0.065, 0.095, 0.121, 0.148),
    mul(
        band(section, 0.09, 0.24, 0.41, 0.58),
        smooth_range(warm, 0.42, 0.73)
    )
)

skin_color = mixc(
    mul(cheek_warmth, 0.165),
    skin_color, rgb((0.350, 0.285, 0.229))
)

pore_domain = combine(
    mul(px, 1.83),
    add(py, mul(centered(middle), 0.002)),
    add(pz, mul(centered(fine), 0.00045))
)

head_pore_field = noise(
    shifted(pore_domain, (0.411, 0.367, -0.519)),
    276.0, 2.0, 0.56, 0.29,
    "Irregular facial pores"
)

pore_distribution = noise(
    shifted(position, (-0.118, 0.251, 0.513)),
    69.0, 2.7, 0.57, 0.32,
    "Facial pore distribution"
)

head_pores = mul(
    head_side,
    mul(
        smooth_range(head_pore_field, 0.55, 0.79),
        smooth_range(pore_distribution, 0.33, 0.72)
    )
)

skin_color = scale_color(
    skin_color, sub(1.0, mul(head_pores, 0.235))
)


# Paired nasal depressions. All four are flush normal and colour detail.

nose_side = smooth_range(absolute(px), 0.007, 0.015)

nose_side_sign = sub(
    mul(smooth_range(px, -0.008, 0.008), 2.0), 1.0
)


def nasal_dent(yc, zc, ry, rz, angle, asymmetry):
    dy = sub(
        py, add(yc, mul(nose_side_sign, asymmetry))
    )

    dz = sub(
        pz, add(zc, mul(nose_side_sign, asymmetry*0.56))
    )

    along = add(
        mul(dy, cos(angle)), mul(dz, sin(angle))
    )

    across = sub(
        mul(dz, cos(angle)), mul(dy, sin(angle))
    )

    along = add(along, mul(centered(fine), 0.00019))
    across = add(across, mul(centered(micro), 0.00011))

    local = combine(
        div(along, ry), div(across, rz), 0.0
    )

    radius = vector_math('LENGTH', local)

    depth = inv(smooth_range(radius, 0.12, 1.16))
    core = inv(smooth_range(radius, 0.075, 0.84))

    return mul(depth, nose_side), mul(core, nose_side)


nasal_a, nasal_core_a = nasal_dent(
    0.0424, 0.0098, 0.00181, 0.00102, 0.31, 0.00014
)

nasal_b, nasal_core_b = nasal_dent(
    0.0492, 0.0121, 0.00199, 0.00108, -0.48, -0.00017
)

nasal_depth = mul(skin_mask, maximum(nasal_a, nasal_b))

nasal_core = mul(
    skin_mask, maximum(nasal_core_a, nasal_core_b)
)

nasal_pigment = sat(
    add(mul(nasal_depth, 0.41), mul(nasal_core, 0.54))
)

skin_color = mixc(
    nasal_pigment,
    skin_color,
    mixc(
        middle,
        rgb((0.007, 0.009, 0.005)),
        rgb((0.028, 0.030, 0.018))
    ),
    "Recessed nasal openings"
)


# Soft areas of scale loss with independent placement on either flank.

def surface_patch(center, radii, angle, distortion):
    dx = sub(px, center[0])
    dy = sub(py, center[1])
    dz = sub(pz, center[2])

    along = add(mul(dy, cos(angle)), mul(dz, sin(angle)))
    across = sub(mul(dz, cos(angle)), mul(dy, sin(angle)))

    across = add(across, mul(centered(middle), distortion))
    along = add(along, mul(centered(broad), distortion*1.4))

    local = combine(
        div(dx, radii[0]),
        div(along, radii[1]),
        div(across, radii[2])
    )

    distance = vector_math('LENGTH', local)

    distance = add(
        distance, mul(centered(pigment_detail), 0.36)
    )

    return inv(smooth_range(distance, 0.28, 1.22))


scuff1 = surface_patch(
    (0.0373, 0.204, 0.017),
    (0.014, 0.018, 0.0082), -0.17, 0.0030
)

scuff2 = surface_patch(
    (-0.0331, 0.306, -0.009),
    (0.014, 0.015, 0.0071), 0.36, 0.0029
)

scuff3 = surface_patch(
    (0.0253, 0.385, -0.011),
    (0.012, 0.0120, 0.0065), -0.49, 0.0022
)

scuff4 = surface_patch(
    (-0.0382, 0.166, 0.006),
    (0.012, 0.0105, 0.0058), 0.71, 0.0021
)

scuff5 = surface_patch(
    (0.0302, 0.322, -0.026),
    (0.010, 0.0160, 0.0080), 0.23, 0.0026
)

scuffs = maximum(
    maximum(scuff1, scuff2),
    maximum(maximum(scuff3, scuff4), scuff5)
)

scuffs = mul(
    scuffs,
    add(0.48, mul(0.52, smooth_range(wear, 0.26, 0.72)))
)

rubbed_color = mixc(
    silver_flow,
    rgb((0.222, 0.243, 0.218)),
    rgb((0.366, 0.380, 0.341))
)

skin_color = mixc(
    mul(scuffs, 0.125), skin_color,
    rubbed_color, "Disturbed scale beds"
)


# Grey and faint pink-grey ventral tissue with a few soft creases.

belly = mul(
    inv(smooth_range(section, 0.185, 0.435)),
    band(py, 0.054, 0.137, 0.411, 0.503)
)

belly_domain = combine(
    mul(px, 1.42),
    add(mul(py, 0.75), mul(centered(broad), 0.014)),
    mul(pz, 1.67)
)

grey_stain_field = noise(
    shifted(belly_domain, (0.231, 0.912, -0.405)),
    34.0, 3.5, 0.62, 0.54,
    "Grey ventral marbling"
)

rose_stain_field = noise(
    shifted(belly_domain, (-0.551, 0.273, 0.768)),
    23.0, 3.1, 0.60, 0.55,
    "Faint pink-grey ventral tissue"
)

grey_stain = mul(
    belly, smooth_range(grey_stain_field, 0.412, 0.695)
)

rose_stain = mul(
    belly, smooth_range(rose_stain_field, 0.475, 0.713)
)

rose_stain = mul(
    rose_stain, smooth_range(warm, 0.29, 0.67)
)

skin_color = mixc(
    mul(grey_stain, 0.355),
    skin_color, rgb((0.212, 0.238, 0.216))
)

skin_color = mixc(
    mul(rose_stain, 0.245),
    skin_color, rgb((0.383, 0.287, 0.253))
)

ventral_gold = mul(
    belly, smooth_range(warm, 0.275, 0.761)
)

skin_color = mixc(
    mul(ventral_gold, 0.115),
    skin_color, rgb((0.396, 0.382, 0.289))
)


def belly_crease(y0, x0, length, width0, tilt, bend):
    local = div(sub(px, x0), length)

    center_y = add(y0, mul(sub(px, x0), tilt))
    center_y = add(center_y, mul(mul(local, local), bend))
    center_y = add(center_y, mul(centered(middle), 0.00154))

    d = absolute(sub(py, center_y))

    taper = inv(smooth_range(absolute(local), 0.20, 1.0))
    soft = inv(smooth_range(d, width0*0.19, width0*1.67))

    return mul(mul(taper, soft), belly)


crease1 = belly_crease(
    0.174, -0.010, 0.019, 0.00114, 0.36, 0.0031
)

crease2 = belly_crease(
    0.251, 0.016, 0.015, 0.00121, -0.45, -0.0024
)

crease3 = belly_crease(
    0.346, -0.008, 0.020, 0.00108, 0.14, 0.0038
)

creases = maximum(crease1, maximum(crease2, crease3))

creases = mul(
    creases, add(0.47, mul(0.53, film_break))
)

skin_color = scale_color(
    skin_color, sub(1.0, mul(creases, 0.125))
)


# Continuous pale cream lateral canal with a low arch above the
# pectoral fin and an irregular, softly raised surface.

line_t = sat(div(sub(py, 0.139), 0.386))

line_domain = combine(
    mul(px, 1.84), py, mul(pz, 0.42)
)

line_wander = noise(
    shifted(line_domain, (0.371, 0.825, -0.170)),
    22.0, 2.35, 0.54, 0.19,
    "Lateral canal variation"
)

line_detail = noise(
    shifted(line_domain, (-0.190, 0.482, 0.734)),
    72.0, 2.15, 0.56, 0.23,
    "Fine canal width variation"
)

canal_pore_domain = combine(
    mul(px, 3.6),
    add(py, mul(centered(line_detail), 0.0016)),
    mul(pz, 1.44)
)

canal_pore_field = noise(
    canal_pore_domain, 202.0, 1.9, 0.56, 0.29,
    "Irregular canal pores"
)

arch_coordinate = div(sub(py, 0.194), 0.067)

arch = math_node(
    'EXPONENT',
    mul(mul(arch_coordinate, arch_coordinate), -1.0)
)

line_z = sub(0.00625, mul(line_t, 0.00466))
line_z = add(line_z, mul(arch, 0.00255))
line_z = add(line_z, mul(centered(line_wander), 0.00124))
line_z = add(line_z, mul(centered(line_detail), 0.00041))
line_z = add(line_z, mul(centered(broad), 0.00037))

line_width = add(
    0.000775, mul(centered(line_detail), 0.000265)
)

line_width = mul(
    line_width, sub(1.0, mul(line_t, 0.125))
)

line_distance = absolute(sub(pz, line_z))

line_soft = inv(smooth_range(
    line_distance,
    mul(line_width, 0.075),
    mul(line_width, 1.90)
))

line_core = inv(smooth_range(
    line_distance,
    mul(line_width, 0.035),
    mul(line_width, 1.05)
))

canal_pores = smooth_range(canal_pore_field, 0.29, 0.725)

line = add(
    mul(line_soft, 0.525),
    mul(line_core, 0.395)
)

line = mul(
    line, add(0.835, mul(0.165, canal_pores))
)

line = mul(
    line,
    add(0.875, mul(0.125, smooth_range(fine, 0.24, 0.74)))
)

line = mul(line, smooth_range(py, 0.129, 0.145))

line = mul(
    line,
    sub(1.0, mul(0.225, smooth_range(py, 0.335, 0.508)))
)

line = mul(line, inv(smooth_range(py, 0.510, 0.542)))

line = mul(
    line, inv(smooth_range(absolute(a), 0.48, 0.77))
)

line_color = mixc(
    line_wander,
    rgb((0.451, 0.447, 0.343)),
    rgb((0.607, 0.593, 0.463))
)

skin_color = mixc(
    line, skin_color,
    line_color, "Continuous pale cream lateral canal"
)


# Natural jaw pigmentation, mouth cavity shading and branchial shadow.

snout = inv(smooth_range(py, 0.012, 0.058))

chin_area = mul(
    snout, inv(smooth_range(a, -0.62, 0.11))
)

chin_pigment = mixc(
    middle,
    rgb((0.217, 0.225, 0.186)),
    rgb((0.306, 0.317, 0.264))
)

skin_color = mixc(
    mul(chin_area, 0.48),
    skin_color, chin_pigment,
    "Subdued warm silver chin"
)

tip_tissue = mul(
    inv(smooth_range(py, 0.0015, 0.0150)),
    inv(smooth_range(absolute(pz), 0.002, 0.008))
)

skin_color = mixc(
    mul(tip_tissue, 0.41),
    skin_color, rgb((0.128, 0.141, 0.105))
)

lip_fold = mul(skin_mask, sat(b))

lip_depth = smooth_range(lip_fold, 0.045, 0.945)

lip_depth = mul(
    lip_depth,
    add(0.86, mul(0.14, smooth_range(middle, 0.23, 0.76)))
)

fold_color = mixc(
    middle,
    rgb((0.020, 0.017, 0.013)),
    rgb((0.052, 0.043, 0.034))
)

skin_color = mixc(
    mul(lip_depth, 0.88),
    skin_color, fold_color,
    "Shadow inside the maxillary fold"
)

op_shadow = mul(gill_mask, sat(c))

gill_shadow_color = mixc(
    broad,
    rgb((0.025, 0.029, 0.020)),
    rgb((0.062, 0.067, 0.049))
)

skin_color = mixc(
    mul(op_shadow, 0.84),
    skin_color, gill_shadow_color,
    "Soft branchial recess"
)


# Integrated wet eye.
# The iris has uneven radial pigmentation and a shaded upper sector.
# The pupil is slightly wider below its centre.

eye_radius = vector_math(
    'LENGTH', combine(phase, span, 0.0)
)

eye_direction = vector_math(
    'NORMALIZE',
    combine(phase, span, mul(fin_kind, 0.033))
)

iris_fibres = noise(
    eye_direction, 9.4, 2.8, 0.59, 0.26,
    "Fine iris fibres"
)

iris_mottle = noise(
    combine(
        mul(phase, 1.37), mul(span, 1.63),
        mul(fin_kind, 0.91)
    ),
    4.2, 3.1, 0.58, 0.36,
    "Mottled iris tissue"
)

iris_cloud = noise(
    combine(
        mul(phase, 0.93),
        mul(span, 1.12),
        mul(fin_kind, 1.27)
    ),
    2.75, 2.8, 0.61, 0.28,
    "Uneven outer iris pigment"
)

pupil_u = sub(
    phase, mul(mul(span, span), 0.022)
)

pear_width = add(1.0, mul(span, -0.135))
pupil_u = div(pupil_u, maximum(pear_width, 0.75))

pupil_v = add(
    mul(span, 0.978), mul(phase, 0.027)
)

pupil_r = vector_math(
    'LENGTH', combine(pupil_u, pupil_v, 0.0)
)

pupil_r = add(
    pupil_r, mul(centered(iris_fibres), 0.010)
)

iris_r = add(
    eye_radius, mul(centered(iris_fibres), 0.030)
)

iris_r = add(
    iris_r, mul(centered(iris_mottle), 0.048)
)

iris_r = add(
    iris_r, mul(centered(iris_cloud), 0.073)
)

pupil_color = mixc(
    iris_mottle,
    rgb((0.00017, 0.00023, 0.00019)),
    rgb((0.00080, 0.00100, 0.00086))
)

iris_color = ramp(iris_r, [
    (0.000, (0.006, 0.007, 0.004)),
    (0.515, (0.014, 0.014, 0.008)),
    (0.575, (0.041, 0.039, 0.023)),
    (0.637, (0.100, 0.099, 0.064)),
    (0.702, (0.138, 0.136, 0.092)),
    (0.761, (0.116, 0.122, 0.087)),
    (0.824, (0.068, 0.076, 0.050)),
    (0.890, (0.031, 0.037, 0.023)),
    (0.951, (0.017, 0.022, 0.013)),
    (1.000, (0.015, 0.018, 0.011)),
], "Silver-gold iris")

iris_area = mul(
    smooth_range(pupil_r, 0.57, 0.64),
    inv(smooth_range(iris_r, 0.82, 0.975))
)

iris_variation = add(
    mul(centered(iris_fibres), 0.84),
    add(
        mul(centered(iris_mottle), 1.05),
        mul(centered(iris_cloud), 0.84)
    )
)

iris_color = scale_color(
    iris_color,
    maximum(0.28, add(1.0, mul(iris_variation, iris_area)))
)

iris_gold = mul(
    iris_area,
    mul(0.33, smooth_range(iris_mottle, 0.39, 0.77))
)

iris_color = mixc(
    iris_gold, iris_color, rgb((0.174, 0.142, 0.066))
)

iris_silver = mul(
    iris_area,
    mul(0.29, smooth_range(iris_fibres, 0.42, 0.76))
)

iris_color = mixc(
    iris_silver,
    iris_color, rgb((0.170, 0.177, 0.143))
)

lower_iris = mul(
    iris_area,
    mul(
        inv(smooth_range(span, -0.61, 0.28)),
        smooth_range(iris_cloud, 0.24, 0.73)
    )
)

iris_color = mixc(
    mul(lower_iris, 0.31),
    iris_color, rgb((0.207, 0.198, 0.132))
)

upper_eye_shadow = mul(
    iris_area,
    smooth_range(
        add(span, mul(centered(iris_cloud), 0.40)),
        -0.38, 0.65
    )
)

iris_color = scale_color(
    iris_color, sub(1.0, mul(upper_eye_shadow, 0.70))
)

eye_color = mixc(
    smooth_range(pupil_r, 0.610, 0.680),
    pupil_color, iris_color
)

orbital_distance = add(
    eye_radius, mul(centered(iris_cloud), 0.039)
)

orbital_blend = smooth_range(
    orbital_distance, 0.861, 1.137
)

eyelid_shadow = mul(
    band(orbital_distance, 0.84, 0.93, 0.99, 1.15),
    add(0.13, mul(0.16, iris_cloud))
)

orbital_skin = scale_color(
    skin_color, sub(1.0, eyelid_shadow)
)

eye_color = mixc(
    orbital_blend, eye_color,
    orbital_skin, "Thin recessed eyelid"
)


# Straight fin rays.
# The paired and caudal fans use projective coordinates to preserve
# straight supporting rays across the triangulated membranes.

paired_selection = mul(
    fin_mask, smooth_range(fin_kind, 0.5, 0.95)
)

paired_phase = add(
    mul(
        div(sub(0.0032, pz), maximum(0.020, sub(py, 0.114))),
        26.0
    ),
    0.65
)

pelvic_phase = add(
    mul(
        div(add(0.0410, pz), maximum(0.012, sub(py, 0.098))),
        16.0
    ),
    5.15
)

caudal_phase = add(
    10.0,
    mul(div(pz, maximum(0.024, sub(py, 0.500))), 14.86)
)

ray_coordinate = mixf(paired_selection, phase, paired_phase)
ray_coordinate = mixf(pelvic_mask, ray_coordinate, pelvic_phase)
ray_coordinate = mixf(tail_mask, ray_coordinate, caudal_phase)

ray_id = math_node('FLOOR', add(ray_coordinate, 0.5))

ray_seed = combine(
    mul(ray_id, 0.71),
    mul(fin_kind, 1.81),
    add(mul(tissue, 0.37), mul(paired_selection, 0.48))
)

ray_identity = noise(
    ray_seed, 2.17, 1.5, 0.52, 0.0,
    "Individual supporting rays"
)

ray_branch_identity = noise(
    shifted(ray_seed, (0.263, 0.718, -0.397)),
    2.63, 1.6, 0.53, 0.0,
    "Individual branching"
)

ray_offset = mul(centered(ray_identity), 0.16)
ray_phase = add(ray_coordinate, ray_offset)

ray_width = add(5.8, mul(ray_identity, 7.1))

branch_start = add(
    0.435, mul(ray_branch_identity, 0.275)
)

branch_progress = smooth_range(
    span, branch_start, add(branch_start, 0.255)
)

branch = mul(
    branch_progress,
    smooth_range(ray_identity, 0.265, 0.585)
)

split = mul(
    branch, add(0.135, mul(ray_branch_identity, 0.115))
)

left_wave = add(
    0.5,
    mul(
        0.5,
        math_node('COSINE', mul(sub(ray_phase, split), tau))
    )
)

right_wave = add(
    0.5,
    mul(
        0.5,
        math_node('COSINE', mul(add(ray_phase, split), tau))
    )
)

left_ray = power(
    maximum(left_wave, 0.0),
    add(ray_width, mul(branch, 2.7))
)

right_ray = power(
    maximum(right_wave, 0.0),
    add(ray_width, mul(branch, 4.2))
)

ray = maximum(
    left_ray,
    mul(right_ray, add(0.65, mul(0.30, ray_identity)))
)

ray = mul(ray, smooth_range(span, 0.065, 0.235))
ray = mul(ray, add(0.73, mul(0.35, fine)))
ray = mul(ray, sub(1.0, mul(branch, 0.19)))

fin_edge = sat(b)
fin_root = sat(c)

edge_break = noise(
    shifted(middle_domain, (0.498, -0.240, 0.635)),
    91.0, 2.55, 0.59, 0.43,
    "Uneven thin membrane margin"
)

edge_dark = mul(
    smooth_range(fin_edge, 0.15, 0.96),
    add(
        0.67,
        mul(0.33, smooth_range(edge_break, 0.22, 0.74))
    )
)

edge_dark = mul(edge_dark, inv(mul(fin_root, 0.96)))

fin_color = ramp(sat(span), [
    (0.000, (0.062, 0.062, 0.046)),
    (0.165, (0.080, 0.079, 0.059)),
    (0.430, (0.068, 0.068, 0.053)),
    (0.710, (0.053, 0.053, 0.042)),
    (0.900, (0.039, 0.039, 0.031)),
    (1.000, (0.027, 0.027, 0.021)),
], "Dusky olive membrane")

fin_density = add(
    0.62,
    add(
        mul(broad, 0.29),
        add(mul(middle, 0.30), mul(fine, 0.17))
    )
)

fin_color = scale_color(fin_color, fin_density)

ray_color = mixc(
    ray_identity,
    rgb((0.092, 0.092, 0.070)),
    rgb((0.140, 0.138, 0.106))
)

ray_contrast = mul(
    ray, sub(0.34, mul(edge_dark, 0.16))
)

fin_color = mixc(
    ray_contrast, fin_color,
    ray_color, "Fine straight bifurcating rays"
)

fin_color = mixc(
    mul(edge_dark, 0.46),
    fin_color,
    mixc(
        middle,
        rgb((0.020, 0.021, 0.016)),
        rgb((0.040, 0.041, 0.031))
    ),
    "Dark thin fin margins"
)

median_root = mixc(
    smooth_range(a, -0.4, 0.5),
    rgb((0.129, 0.145, 0.109)),
    rgb((0.017, 0.023, 0.012))
)

paired_root = mixc(
    broad,
    rgb((0.067, 0.083, 0.052)),
    rgb((0.123, 0.139, 0.094))
)

paired_root = mixc(
    0.46, paired_root,
    scale_color(skin_color, 0.76)
)

root_color = mixc(
    smooth_range(fin_kind, 0.2, 0.8),
    median_root, paired_root
)

fin_color = mixc(
    mul(fin_root, 0.96),
    fin_color, root_color,
    "Fleshy fin attachment"
)

pelvic_color = mixc(
    mul(0.085, inv(smooth_range(span, 0.08, 0.80))),
    fin_color, rgb((0.123, 0.142, 0.093))
)

tail_color = mixc(
    tail_blend, skin_color,
    fin_color, "Continuous caudal peduncle"
)

base_color = skin_color

for selection, color in (
    (eye_mask, eye_color),
    (fin_mask, fin_color),
    (pelvic_mask, pelvic_color),
    (tail_mask, tail_color),
):
    base_color = mixc(selection, base_color, color)


# Overlapping cycloid scales.
# Each staggered row has its own gently varying spacing, lip curvature
# and overlap. The pattern affects normal and roughness only.

scale_drift = noise(
    shifted(position, (0.163, -0.517, 0.274)),
    32.5, 3.0, 0.59, 0.40,
    "Scale growth direction"
)

scale_irregularity = noise(
    shifted(middle_domain, (0.736, 0.214, -0.327)),
    114.0, 2.45, 0.57, 0.34,
    "Local scale spacing"
)

scale_y = add(py, mul(centered(broad), 0.0038))
scale_y = add(scale_y, mul(centered(scale_drift), 0.00126))

scale_y = add(
    scale_y, mul(centered(scale_irregularity), 0.00059)
)

scale_y = add(scale_y, mul(centered(fine), 0.00021))

scale_z = add(pz, mul(centered(warm), 0.0029))
scale_z = add(scale_z, mul(centered(middle), 0.00091))

scale_z = add(
    scale_z, mul(centered(scale_irregularity), 0.00043)
)

scale_z = add(scale_z, mul(centered(micro), 0.00011))

side_curve = mul(
    mul(a, mul(a, a)),
    mul(absolute(px), 0.225)
)

scale_z = add(scale_z, side_curve)

scale_u = div(scale_y, 0.00324)
scale_v = div(scale_z, 0.00258)

scale_u = add(scale_u, mul(centered(fine), 0.074))
scale_v = add(scale_v, mul(centered(scale_drift), 0.105))


def scale_arc(u, v, u_offset, v_offset):
    shifted_v = add(v, v_offset)

    row_number = math_node(
        'FLOOR', mul(shifted_v, 0.5)
    )

    row_v = sub(
        mul(
            math_node('FRACT', mul(shifted_v, 0.5)),
            2.0
        ),
        1.0
    )

    row_identity = noise(
        combine(
            mul(row_number, 0.43),
            mul(py, 12.0),
            mul(px, 19.0)
        ),
        1.67, 1.75, 0.51, 0.0,
        "Independent scale rows"
    )

    lateral = absolute(row_v)

    extent = inv(
        smooth_range(lateral, 0.37, 0.94)
    )

    curvature = mul(row_v, row_v)

    arc = sub(
        0.254,
        mul(
            add(
                0.61,
                add(
                    mul(centered(scale_drift), 0.17),
                    mul(centered(row_identity), 0.20)
                )
            ),
            curvature
        )
    )

    delta = sub(add(u, u_offset), arc)

    delta = add(
        delta, mul(centered(row_identity), 0.30)
    )

    wrapped = sub(
        math_node('FRACT', add(delta, 0.5)),
        0.5
    )

    ridge = inv(smooth_range(
        absolute(wrapped), 0.012, 0.265
    ))

    trough = inv(smooth_range(
        absolute(add(wrapped, 0.198)), 0.035, 0.288
    ))

    dome = mul(
        inv(smooth_range(
            absolute(add(wrapped, 0.195)), 0.02, 0.350
        )),
        inv(smooth_range(lateral, 0.11, 0.87))
    )

    ridge = mul(ridge, extent)
    trough = mul(trough, extent)

    return ridge, trough, dome


ridge0, trough0, dome0 = scale_arc(
    scale_u, scale_v, 0.0, 0.0
)

ridge1, trough1, dome1 = scale_arc(
    scale_u, scale_v, 0.5, 1.0
)

scale_ridge = maximum(ridge0, ridge1)
scale_trough = maximum(trough0, trough1)
scale_dome = maximum(dome0, dome1)

retention = inv(smooth_range(wear, 0.59, 0.814))

body_scales = mul(
    smooth_range(py, 0.095, 0.165),
    inv(smooth_range(py, 0.479, 0.528))
)

cheek_scales = mul(
    head_side,
    mul(
        0.245,
        inv(smooth_range(a, 0.05, 0.56))
    )
)

retention = mul(
    retention, maximum(body_scales, cheek_scales)
)

retention = mul(
    retention,
    sub(
        1.0,
        mul(0.35, smooth_range(absolute(a), 0.74, 0.99))
    )
)

retention = mul(retention, inv(mul(scuffs, 0.97)))
retention = mul(retention, inv(mul(line, 0.28)))
retention = mul(retention, inv(mul(op_shadow, 0.92)))

scale_strength = add(
    0.40,
    mul(
        0.73,
        smooth_range(scale_irregularity, 0.235, 0.755)
    )
)

scale_strength = mul(
    scale_strength,
    add(0.61, mul(0.62, film_break))
)

scale_strength = mul(
    scale_strength,
    add(0.68, mul(0.48, smooth_range(fine, 0.26, 0.735)))
)

scale_pattern = add(
    sub(
        mul(scale_ridge, 0.59),
        mul(scale_trough, 0.25)
    ),
    mul(scale_dome, 0.17)
)

scale_relief = mul(
    mul(scale_pattern, retention), scale_strength
)

scale_breakup = mul(
    retention,
    mul(
        scale_strength,
        sub(scale_ridge, mul(scale_trough, 0.45))
    )
)


# A small metallic component is restricted to silver tissue and iris.

silver = mul(
    inv(smooth_range(section, 0.405, 0.72)),
    smooth_range(section, 0.005, 0.23)
)

silver = mul(
    silver, add(0.63, mul(0.53, silver_flow))
)

metallic = mul(skin_surface, mul(silver, 0.067))

iris_metal = mul(
    iris_area,
    add(
        0.033,
        mul(0.049, smooth_range(iris_mottle, 0.30, 0.74))
    )
)

metallic = add(metallic, mul(eye_mask, iris_metal))


# Uneven wetness at several spatial scales.
# Smooth slick areas remain interspersed with disturbed mucus and
# slightly rougher areas of exposed silver tissue.

film = smooth_range(slime, 0.246, 0.748)
breakup = smooth_range(film_break, 0.26, 0.745)

slick_streak = smooth_range(streak_field, 0.435, 0.731)
dull_patch = smooth_range(dull_field, 0.485, 0.752)

streak_strength = mul(
    slick_streak, smooth_range(broad, 0.235, 0.685)
)

wet_roughness = add(
    0.112,
    add(
        mul(film, 0.132),
        add(
            mul(breakup, 0.076),
            mul(centered(broad), 0.058)
        )
    )
)

wet_roughness = add(
    wet_roughness, mul(centered(fine), 0.061)
)

wet_roughness = add(
    wet_roughness, mul(centered(micro), 0.033)
)

wet_roughness = sub(
    wet_roughness, mul(streak_strength, 0.082)
)

wet_roughness = add(
    wet_roughness, mul(dull_patch, 0.094)
)

wet_roughness = add(
    wet_roughness, mul(scuffs, 0.077)
)

wet_roughness = add(
    wet_roughness, mul(op_shadow, 0.065)
)

wet_roughness = add(
    wet_roughness, mul(creases, 0.028)
)

wet_roughness = sub(
    wet_roughness, mul(scale_breakup, 0.027)
)

wet_roughness = add(
    wet_roughness, mul(belly, 0.009)
)

wet_roughness = sub(
    wet_roughness, mul(line, 0.018)
)

wet_roughness = add(
    wet_roughness, mul(lip_fold, 0.061)
)

wet_roughness = add(
    wet_roughness, mul(tip_tissue, 0.038)
)

wet_roughness = add(
    wet_roughness, mul(nasal_depth, 0.041)
)

wet_roughness = add(
    wet_roughness, mul(head_pores, 0.027)
)

wet_roughness = add(
    wet_roughness,
    mul(head_side, mul(centered(cheek_flow), 0.063))
)

wet_roughness = sub(
    wet_roughness, mul(opercular_sheen, 0.025)
)

wet_roughness = minimum(
    maximum(wet_roughness, 0.093), 0.415
)

fin_roughness = add(
    0.158,
    add(mul(film, 0.096), mul(breakup, 0.052))
)

fin_roughness = sub(fin_roughness, mul(ray, 0.023))

fin_roughness = sub(
    fin_roughness, mul(streak_strength, 0.029)
)

fin_roughness = add(
    fin_roughness, mul(fin_edge, 0.033)
)

fin_roughness = add(
    fin_roughness, mul(fin_root, 0.063)
)

roughness = mixf(
    fin_surface, wet_roughness, fin_roughness
)

eye_roughness = mixf(
    smooth_range(eye_radius, 0.852, 1.146),
    add(0.029, mul(fine, 0.012)),
    wet_roughness
)

roughness = mixf(eye_mask, roughness, eye_roughness)
roughness = minimum(maximum(roughness, 0.028), 0.425)


# Fine normal relief. The eye retains a smooth corneal surface.

canal_relief = mul(
    line, add(0.54, mul(centered(canal_pores), 0.12))
)

skin_relief = add(
    mul(scale_relief, 0.83),
    add(
        mul(fine, 0.090),
        add(mul(slime, 0.158), mul(film_break, 0.104))
    )
)

skin_relief = add(
    skin_relief, mul(micro, 0.039)
)

skin_relief = add(
    skin_relief, mul(streak_strength, 0.086)
)

skin_relief = add(skin_relief, canal_relief)

skin_relief = add(
    skin_relief, mul(plate_relief, 0.81)
)

skin_relief = add(
    skin_relief,
    mul(head_side, mul(centered(cheek_flow), 0.135))
)

skin_relief = sub(
    skin_relief, mul(head_pores, 0.26)
)

skin_relief = sub(
    skin_relief, mul(nasal_depth, 1.46)
)

skin_relief = sub(
    skin_relief, mul(nasal_core, 0.39)
)

skin_relief = sub(
    skin_relief, mul(creases, 0.27)
)

skin_relief = sub(
    skin_relief, mul(scuffs, 0.084)
)

skin_relief = mul(skin_relief, skin_surface)

fin_relief = mul(
    fin_surface,
    add(
        mul(
            mul(ray, 0.34),
            inv(mul(fin_root, 0.93))
        ),
        add(mul(fine, 0.052), mul(middle, 0.074))
    )
)

orbital_relief = mul(
    eye_mask,
    mul(
        smooth_range(eye_radius, 0.969, 1.153),
        add(mul(fine, 0.086), mul(slime, 0.144))
    )
)

bump_height = add(
    skin_relief,
    add(fin_relief, orbital_relief)
)

bump = node(
    "ShaderNodeBump",
    "Wet cycloid scales, nasal depressions and fine fin rays"
)

put(bump_height, bump.inputs['Height'])

bump.inputs['Strength'].default_value = 0.65
bump.inputs['Distance'].default_value = 0.000265

principled = node(
    "ShaderNodeBsdfPrincipled",
    "Fresh Atlantic pollock"
)

put(base_color, principled.inputs['Base Color'])
put(metallic, principled.inputs['Metallic'])
put(roughness, principled.inputs['Roughness'])
put(bump.outputs['Normal'], principled.inputs['Normal'])

output = node("ShaderNodeOutputMaterial", "Pollock")

links.new(
    principled.outputs['BSDF'],
    output.inputs['Surface']
)

principled.location = (3850, 240)
output.location = (4230, 240)
bump.location = (3510, -260)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
assert mesh.attributes["detail"].domain == 'FACE'
assert len(obj.modifiers) == 0

assert sum(
    1 for n in nodes
    if n.bl_idname == "ShaderNodeBsdfPrincipled"
) == 1

assert any(
    abs(v.co.x) < 1.0e-7 and
    abs(v.co.y) < 1.0e-7 and
    abs(v.co.z) < 1.0e-7
    for v in mesh.vertices
)

obj["triangle_count"] = len(mesh.loop_triangles)
