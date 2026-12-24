import bpy
import bmesh
import mathutils
import math
import random

random.seed(714193)

V = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
radians = math.radians

START = 0.520
STEP = 0.035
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


def interpolate(table, x):
    if x <= table[0][0]:
        return table[0][1:]
    if x >= table[-1][0]:
        return table[-1][1:]

    for a, b in zip(table, table[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return tuple(lerp(p, q, t) for p, q in zip(a[1:], b[1:]))

    return table[-1][1:]


# Longitudinal half-width, half-depth and lateral centre offset.
# The fullest section is beneath the forward first dorsal.
# The posterior peduncle and caudal attachment retain their size.

PROFILE = [
    (0.0000, 0.0000, 0.0000,  0.0000),
    (0.0015, 0.0064, 0.0071, -0.0004),
    (0.0045, 0.0113, 0.0126, -0.0011),
    (0.0100, 0.0171, 0.0190, -0.0021),
    (0.0220, 0.0275, 0.0331, -0.0037),
    (0.0380, 0.0369, 0.0456, -0.0050),
    (0.0580, 0.0465, 0.0596, -0.0066),
    (0.0820, 0.0561, 0.0746, -0.0083),
    (0.1090, 0.0654, 0.0900, -0.0102),
    (0.1350, 0.0735, 0.1034, -0.0125),
    (0.1560, 0.0795, 0.1138, -0.0149),
    (0.1730, 0.0842, 0.1219, -0.0170),
    (0.1890, 0.0885, 0.1295, -0.0182),
    (0.2050, 0.0928, 0.1370, -0.0185),
    (0.2340, 0.1012, 0.1501, -0.0173),
    (0.2700, 0.1118, 0.1658, -0.0146),
    (0.3120, 0.1239, 0.1832, -0.0110),
    (0.3580, 0.1364, 0.2010, -0.0078),
    (0.4100, 0.1498, 0.2186, -0.0044),
    (0.4650, 0.1622, 0.2345, -0.0017),
    (0.5200, 0.1725, 0.2478,  0.0000),
    (0.5900, 0.1819, 0.2602,  0.0000),
    (0.6600, 0.1860, 0.2650,  0.0000),
    (0.6950, 0.1858, 0.2646,  0.0000),
    (0.7300, 0.1850, 0.2630,  0.0000),
    (0.8000, 0.1820, 0.2572,  0.0000),
    (0.8700, 0.1780, 0.2508,  0.0000),
    (0.9400, 0.1718, 0.2410,  0.0000),
    (1.0100, 0.1633, 0.2285,  0.0000),
    (1.0800, 0.1521, 0.2125,  0.0000),
    (1.1500, 0.1376, 0.1920,  0.0000),
    (1.2200, 0.1200, 0.1670,  0.0000),
    (1.2900, 0.0990, 0.1380,  0.0000),
    (1.3600, 0.0765, 0.1070,  0.0000),
    (1.4300, 0.0538, 0.0755,  0.0000),
    (1.4650, 0.0430, 0.0600,  0.0000),
    (1.5000, 0.0340, 0.0470,  0.0000),
    (1.5350, 0.0270, 0.0370,  0.0000),
    (1.5700, 0.0230, 0.0330,  0.0000),
    (1.6050, 0.0215, 0.0430,  0.0000),
    (1.6400, 0.0180, 0.0780,  0.0000),
    (1.6750, 0.0140, 0.1220,  0.0000)
]


def profile_slopes():
    result = []

    for i, row in enumerate(PROFILE):
        values = []

        for j in range(1, 4):
            if i == 0:
                a, b = PROFILE[:2]
                m = (b[j] - a[j]) / (b[0] - a[0])

            elif i == len(PROFILE) - 1:
                a, b = PROFILE[-2:]
                m = (b[j] - a[j]) / (b[0] - a[0])

            else:
                a, b, c = PROFILE[i - 1:i + 2]
                h0 = b[0] - a[0]
                h1 = c[0] - b[0]
                s0 = (b[j] - a[j]) / h0
                s1 = (c[j] - b[j]) / h1

                if s0 * s1 <= 0.0:
                    m = 0.0
                else:
                    w0 = 2.0 * h1 + h0
                    w1 = h1 + 2.0 * h0
                    m = (w0 + w1) / (w0 / s0 + w1 / s1)

            values.append(m)

        result.append(tuple(values))

    return result


SLOPES = profile_slopes()


def dimensions(y):
    if y <= 0.0:
        return PROFILE[0][1:]

    if y >= PROFILE[-1][0]:
        return PROFILE[-1][1:]

    for i, (a, b) in enumerate(zip(PROFILE, PROFILE[1:])):
        if a[0] <= y <= b[0]:
            h = b[0] - a[0]
            t = (y - a[0]) / h
            t2 = t * t
            t3 = t2 * t

            return tuple(
                (2.0 * t3 - 3.0 * t2 + 1.0) * a[k + 1] +
                (t3 - 2.0 * t2 + t) * h * SLOPES[i][k] +
                (-2.0 * t3 + 3.0 * t2) * b[k + 1] +
                (t3 - t2) * h * SLOPES[i + 1][k]
                for k in range(3)
            )

    return PROFILE[-1][1:]


def depth(y):
    return dimensions(y)[1]


def body_depth(y):
    if y < START:
        return depth(y)

    i = max(0, min(32, int(math.floor((y - START) / STEP))))
    a = station(i)
    b = station(i + 1)

    return lerp(depth(a), depth(b), clamp((y - a) / STEP))


def section(y, angle, lift=0.0):
    w, h, c = dimensions(y)
    s = sin(angle)
    ca = cos(angle)

    return V((
        (w + lift) * ca,
        y,
        h * s + c * ca * ca + lift * s
    ))


def section_normal(y, angle):
    if y <= 0.000001:
        return V((0.0, -1.0, 0.0))

    dy = min(0.0015, max(0.00005, y * 0.12))

    p0 = section(max(0.0, y - dy), angle)
    p1 = section(min(1.675, y + dy), angle)

    da = section(y, angle + 0.0008) - section(y, angle - 0.0008)
    n = (p1 - p0).cross(da)

    if n.length_squared < 1.0e-22:
        return V((cos(angle), 0.0, sin(angle))).normalized()

    return n.normalized()


def angle_for_z(y, z):
    w, h, c = dimensions(y)

    if h < 1.0e-9:
        return 0.0

    s = clamp((z - c) / h, -1.0, 1.0)

    for _ in range(6):
        value = h * s + c * (1.0 - s * s) - z
        deriv = h - 2.0 * c * s

        if abs(deriv) > 1.0e-10:
            s = clamp(s - value / deriv, -1.0, 1.0)

    return math.asin(s)


def smooth_x(y, z):
    return section(y, angle_for_z(y, z)).x


def side_normal(side, y, z):
    n = section_normal(y, angle_for_z(y, z))
    n.x *= side
    return n.normalized()


def shell_x_at_ring(y, z):
    w, h, c = dimensions(y)

    if h < 1.0e-7:
        return 0.0

    z = clamp(z, -h, h)
    old = section(y, -PI * 0.5)

    for j in range(1, 11):
        p = section(y, -PI * 0.5 + PI * j / 10.0)

        if old.z <= z <= p.z:
            t = clamp((z - old.z) / max(1.0e-9, p.z - old.z))
            return lerp(old.x, p.x, t)

        old = p

    return 0.0


def shell_x(y, z):
    if y <= START:
        return shell_x_at_ring(y, z)

    i = max(0, min(32, int(math.floor((y - START) / STEP))))
    ya = station(i)
    yb = station(i + 1)
    t = clamp((y - ya) / STEP)

    return lerp(
        shell_x_at_ring(ya, z),
        shell_x_at_ring(yb, z),
        t
    )


def ventral_at_ring(y, x):
    x = abs(x)
    previous = section(y, -PI * 0.5)

    for i in range(1, 6):
        current = section(y, radians(-90.0 + i * 18.0))

        if previous.x <= x <= current.x:
            t = clamp(
                (x - previous.x) /
                max(1.0e-9, current.x - previous.x)
            )
            return lerp(previous.z, current.z, t)

        previous = current

    return previous.z


def ventral_surface(y, x):
    i = max(0, min(32, int(math.floor((y - START) / STEP))))
    ya = station(i)
    yb = station(i + 1)

    return lerp(
        ventral_at_ring(ya, x),
        ventral_at_ring(yb, x),
        clamp((y - ya) / STEP)
    )


SKIN = (0.108, 0.171, 0.213)
GILL = (0.011, 0.019, 0.021)
DORSAL = (0.029, 0.046, 0.063)
SICKLE = (0.029, 0.043, 0.050)
ANAL = (0.048, 0.062, 0.065)
PECTORAL = (0.024, 0.043, 0.057)
PELVIC = (0.060, 0.081, 0.090)
FINLET = (0.157, 0.124, 0.035)
TAIL = (0.013, 0.026, 0.039)
KEEL = (0.012, 0.024, 0.034)

verts = []
faces = []
details = []
pigments = []
surface_data = []
ray_data = []
lens_data = []
anatomy_data = []
web_data = []
normal_data = []
keel_data = []
seams = set()
sharp = set()


def reset_geometry():
    for collection in (
        verts, faces, details, pigments, surface_data,
        ray_data, lens_data, anatomy_data, web_data,
        normal_data, keel_data
    ):
        collection.clear()

    seams.clear()
    eye_faces.clear()
    sharp.clear()


def vertex(p, color=SKIN, skin=0.0, latitude=None, rough=0.213,
           ray=(0.0, 0.0, 0.0), lens=(0.0, 0.0, 0.0),
           anatomy=(0.0, 0.0, 0.0), web=(0.0, 0.0, 0.0),
           normal=None, keel=(0.0, 0.0, 0.0)):
    p = V(p)

    if latitude is None:
        latitude = p.z / max(0.055, depth(p.y))

    index = len(verts)

    verts.append(tuple(p))
    pigments.append(tuple(color))
    surface_data.append((skin, latitude, rough))
    ray_data.append(tuple(ray))
    lens_data.append(tuple(lens))
    anatomy_data.append(tuple(anatomy))
    web_data.append(tuple(web))
    keel_data.append(tuple(keel))

    if normal is None:
        normal_data.append((0.0, 0.0, 0.0))
    else:
        normal_data.append(tuple(V(normal).normalized()))

    return index


def set_normal(index, normal):
    n = V(normal)

    if n.length_squared > 1.0e-18:
        normal_data[index] = tuple(n.normalized())


def face(ids, detail=1.0):
    f = []

    for i in ids:
        if not f or f[-1] != i:
            f.append(i)

    if len(f) > 1 and f[0] == f[-1]:
        f.pop()

    if len(set(f)) < 3:
        return

    faces.append(tuple(f))
    details.append(float(detail))


def seam(a, b):
    if a != b:
        seams.add(tuple(sorted((a, b))))


def crease(a, b):
    if a != b:
        sharp.add(tuple(sorted((a, b))))


def seam_loop(loop):
    for a, b in zip(loop, loop[1:] + loop[:1]):
        seam(a, b)


def connect(a, b, detail=1.0, closed=True):
    assert len(a) == len(b)

    for i in range(len(a) if closed else len(a) - 1):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), detail)


def fan(center, loop, detail=1.0, closed=True):
    for i in range(len(loop) if closed else len(loop) - 1):
        face((center, loop[i], loop[(i + 1) % len(loop)]), detail)


def triangle_count():
    return sum(len(f) - 2 for f in faces)


def zipper(a, pa, b, pb, detail):
    i = 0
    j = 0

    while i < len(a) - 1 or j < len(b) - 1:
        if i == len(a) - 1:
            face((a[i], b[j], b[j + 1]), detail)
            j += 1
            continue

        if j == len(b) - 1:
            face((a[i], a[i + 1], b[j]), detail)
            i += 1
            continue

        da = pa[i + 1]
        db = pb[j + 1]

        if abs(da - db) < 0.00001:
            face((a[i], a[i + 1], b[j + 1], b[j]), detail)
            i += 1
            j += 1

        elif da < db:
            face((a[i], a[i + 1], b[j]), detail)
            i += 1

        else:
            face((a[i], b[j + 1], b[j]), detail)
            j += 1

    seam(a[0], b[0])
    seam(a[-1], b[-1])


def full_angles(half):
    return list(half) + [180.0 - a for a in reversed(half[1:-1])]


COARSE_HALF = [-90, -72, -54, -36, -18, 0, 18, 36, 54, 72, 90]
COARSE = full_angles(COARSE_HALF)

HEAD_FINAL = [
    -90, -72, -54, -40, -30, -24,
    -19, -14, -9, -4, 1, 7,
    14, 22, 33, 49, 69, 90
]


def ring_halves(ring):
    m = len(ring) // 2

    return {
        1: ring[:m + 1],
        -1: [ring[0]] + ring[:m:-1] + [ring[m]]
    }


def coarse_ring(y):
    ring = []
    w, h, c = dimensions(y)

    for deg in COARSE:
        angle = radians(deg)
        p = section(y, angle)

        ring.append(vertex(
            p, SKIN, 1.0, p.z / max(0.055, h), 0.208,
            normal=section_normal(y, angle)
        ))

    return ring


# The lips are a continuous fold of the head mesh.
# The closing portion runs level beneath the maxilla.

JAW_PATH = [
    (0.0000,  0.00000),
    (0.0015, -0.00034),
    (0.0045, -0.00092),
    (0.0100, -0.00190),
    (0.0220, -0.00342),
    (0.0380, -0.00522),
    (0.0580, -0.00721),
    (0.0820, -0.00860),
    (0.1090, -0.00928),
    (0.1350, -0.00960),
    (0.1560, -0.00977),
    (0.1730, -0.00983),
    (0.1870, -0.00987),
    (0.1990, -0.00989),
    (0.2110, -0.00992),
    (0.2260, -0.00994),
    (0.2420, -0.00996),
    (0.2580, -0.01000),
    (0.2700, -0.01010),
    (0.3000, -0.01040)
]

HEAD_Y = [
    0.0015, 0.0045, 0.0100, 0.0220,
    0.0380, 0.0580, 0.0820, 0.1090,
    0.1350, 0.1560, 0.1730, 0.1870,
    0.1990, 0.2110, 0.2260, 0.2420,
    0.2580, 0.2700, 0.2850, 0.3000
]

EYE_LEFT = 11
EYE_RIGHT = 17
EYE_BOTTOM = 10
EYE_TOP = 14

EYE_Y = 0.2275
EYE_Z = 0.0360
EYE_RADIUS = 0.0290


def head_sample(side, y, row):
    w, h, c = dimensions(y)
    m = interpolate(JAW_PATH, y)[0]

    def z_at(deg):
        return section(y, radians(deg)).z

    front = smooth(y / 0.026)
    socket_zone = smooth((y - 0.077) / 0.110)

    closure = 1.0 - smooth((y - 0.153) / 0.062)
    fold_strength = (0.16 + 0.84 * front) * closure

    irregular = (
        0.956 +
        0.035 * sin(y * 94.0 + side * 0.63) +
        0.029 * sin(y * 147.0 + side * 0.41)
    )

    m += (
        0.00022 * sin(y * 73.0 + side * 0.57) *
        front * (1.0 - smooth((y - 0.133) / 0.042))
    )

    upper = [
        lerp(z_at(18), 0.0170, socket_zone),
        lerp(z_at(28), 0.0360, socket_zone),
        lerp(z_at(36), 0.0549, socket_zone),
        lerp(z_at(45), 0.0735, socket_zone)
    ]

    low_gap = max(0.0005, m - z_at(-18))
    high_gap = max(0.0005, upper[0] - m)

    low_scale = min(1.0, low_gap / 0.0125)
    high_scale = min(1.0, high_gap / 0.0160)

    lip_scale = 0.47 + 0.53 * closure

    z_values = [
        z_at(-90), z_at(-72), z_at(-54),
        z_at(-36), z_at(-18),
        m - 0.0087 * low_scale,
        m - 0.00265 * low_scale * lip_scale,
        m - 0.00040 * low_scale * lip_scale,
        m + 0.00012 * high_scale * lip_scale,
        m + 0.00235 * high_scale * lip_scale,
        m + 0.0115 * high_scale,
        upper[0], upper[1], upper[2], upper[3],
        z_at(54), z_at(72), z_at(90)
    ]

    if y >= 0.187:
        end_table = [
            (0.187, -0.0210, -0.01165, -0.01013, -0.00978, -0.00822, 0.0000),
            (0.199, -0.0232, -0.01153, -0.01007, -0.00979, -0.00836, 0.0000),
            (0.211, -0.0260, -0.01300, -0.01018, -0.00965, -0.00781, 0.0000),
            (0.226, -0.0320, -0.02150, -0.01450, -0.00960, -0.00550, 0.0000),
            (0.242, -0.0370, -0.02800, -0.02000, -0.01320, -0.00640, 0.0000),
            (0.258, -0.0400, -0.03100, -0.02300, -0.01530, -0.00710, 0.0000),
            (0.270, -0.0420, -0.03300, -0.02400, -0.01600, -0.00800, 0.0000)
        ]

        z_values[5:11] = interpolate(end_table, y)

    offset = 0.0
    occlusion = 0.0
    jaw = 0.0
    tilt = 0.0

    if 5 <= row <= 10:
        k = row - 5

        offsets = [
            0.00020, -0.00015, -0.00265,
            0.00043, 0.00137, 0.00059
        ]

        shadows = [0.012, 0.127, 0.94, 0.29, 0.022, 0.0]
        plate = [0.015, 0.048, 0.13, 0.64, 0.83, 0.39]
        turns = [0.012, 0.172, 0.046, -0.415, -0.103, 0.051]

        offset = offsets[k] * fold_strength * irregular
        offset *= min(low_scale, high_scale) ** 0.75

        occlusion = shadows[k] * fold_strength * irregular
        jaw = plate[k] * fold_strength
        tilt = turns[k] * fold_strength

    z = z_values[row]

    if y > 0.270:
        t = smooth((y - 0.270) / 0.030)
        target_z = section(y, radians(HEAD_FINAL[row])).z
        z = lerp(z, target_z, t)

        offset *= 1.0 - t
        tilt *= 1.0 - t
        occlusion *= 1.0 - t
        jaw *= 1.0 - t

    if row in (0, 17):
        p = V((0.0, y, -h if row == 0 else h))
        n = section_normal(y, -PI * 0.5 if row == 0 else PI * 0.5)
        return p, n, 0.0, 0.0

    x = smooth_x(y, z)

    p = V((side * (x + offset), y, z))
    n = side_normal(side, y, z)
    n = (n + V((0.0, 0.0, tilt))).normalized()

    return p, n, occlusion, jaw


eye_faces = set()


def clone(index):
    for data in (
        verts, pigments, surface_data, ray_data, lens_data,
        anatomy_data, web_data, keel_data, normal_data
    ):
        data.append(data[index])

    return len(verts) - 1


def make_orbit(side, grid):
    boundary = []

    for i in range(EYE_LEFT, EYE_RIGHT + 1):
        boundary.append(grid[i][EYE_BOTTOM])

    for j in range(EYE_BOTTOM + 1, EYE_TOP + 1):
        boundary.append(grid[EYE_RIGHT][j])

    for i in range(EYE_RIGHT - 1, EYE_LEFT - 1, -1):
        boundary.append(grid[i][EYE_TOP])

    for j in range(EYE_TOP - 1, EYE_BOTTOM, -1):
        boundary.append(grid[EYE_LEFT][j])

    assert len(boundary) == 20

    cy = EYE_Y
    cz = EYE_Z
    radius = EYE_RADIUS

    center_n = side_normal(side, cy, cz)
    center_x = smooth_x(cy, cz)

    centre = V((side * center_x, cy, cz))

    dy = (
        smooth_x(cy + 0.002, cz) -
        smooth_x(cy - 0.002, cz)
    ) / 0.004

    along = V((side * dy, 1.0, 0.0)).normalized()
    up = center_n.cross(along).normalized() * side

    directions = []

    for index in boundary:
        p = V(verts[index]) - centre
        directions.append(math.atan2(p.dot(up), p.dot(along)))

    previous = boundary

    # An uninterrupted corneal cap rolls back beneath the skin.
    # Its optical curvature is independent of the iris pigment.

    eye_rows = [
        (1.200, -0.00008, 0.000, 0.208),
        (1.105, -0.00034, 0.030, 0.181),
        (1.026, -0.00080, 0.140, 0.120),
        (0.949, -0.00060, 0.850, 0.048),
        (0.761,  0.00013, 1.000, 0.031),
        (0.425,  0.00104, 1.000, 0.029)
    ]

    for row, (r, lift, dome_blend, rough) in enumerate(eye_rows):
        loop = []

        for a in directions:
            u = cos(a) * r
            v = sin(a) * r

            tangent = along * u + up * v
            plane = centre + tangent * radius

            py = plane.y
            pz = plane.z

            px = smooth_x(py, pz)
            skin_point = V((side * px, py, pz))
            natural = side_normal(side, py, pz)

            variation = (
                0.000105 * sin(3.0 * a + 0.47 * side) +
                0.000052 * sin(5.0 * a - 0.21 * side)
            )

            if row <= 2:
                p = skin_point + natural * (
                    lift + variation * (0.35 + 0.26 * row)
                )
            else:
                dome_height = 0.00330 - 0.00560 * r * r
                cap = plane + center_n * dome_height
                sunk = skin_point + natural * lift

                p = sunk.lerp(
                    cap,
                    0.64 if row == 3 else 1.0
                )

            radial = along * cos(a) + up * sin(a)

            dome = (
                center_n +
                tangent * 0.46
            ).normalized()

            if row == 0:
                natural = (natural - radial * 0.009).normalized()
            elif row == 1:
                natural = (natural - radial * 0.068).normalized()
            elif row == 2:
                natural = (natural + radial * 0.039).normalized()

            normal = natural.lerp(dome, dome_blend).normalized()

            loop.append(vertex(
                p, SKIN, 1.0, rough=rough,
                lens=(u, v, 1.0),
                normal=normal
            ))

        connect(previous, loop, 3.85 if row > 2 else 3.13)
        previous = loop

        if row == 2:
            # From here inward the eye is a piece of its own, so that
            # it can have a sharper share of the texture. The join lies
            # in the groove and both sides carry the same normals.
            previous = [clone(index) for index in loop]
            eye_start = len(faces)

    center = vertex(
        centre + center_n * 0.00330,
        SKIN, 1.0, rough=0.028,
        lens=(0.0, 0.0, 1.0),
        normal=center_n
    )

    fan(center, previous, 4.0)
    eye_faces.update(range(eye_start, len(faces)))


def cubic(a, b, c, d, t):
    q = 1.0 - t

    return (
        q * q * q * a +
        3.0 * q * q * t * b +
        3.0 * q * t * t * c +
        t * t * t * d
    )


def operculum_profile():
    result = [
        (-90.0, 0.3720, 0.0),
        (-77.0, 0.3580, 0.0)
    ]

    for i in range(25):
        if i <= 12:
            t = i / 12.0
            a = cubic(-67.0, -55.0, -37.0, -19.0, t)
            y = cubic(0.3540, 0.4510, 0.5040, 0.5040, t)
        else:
            t = (i - 12) / 12.0
            a = cubic(-19.0, -1.0, 17.0, 29.0, t)
            y = cubic(0.5040, 0.5040, 0.4490, 0.3550, t)

        strength = sin(PI * i / 24.0) ** 1.06

        if i == 0 or i == 24:
            strength = 0.0

        result.append((a, y, strength))

    result.extend([
        (38.0, 0.3670, 0.0),
        (54.0, 0.3840, 0.0),
        (72.0, 0.3960, 0.0),
        (90.0, 0.4010, 0.0)
    ])

    return result


def make_opercula(previous):
    profile = operculum_profile()
    angles = [p[0] for p in profile]

    rear_ring = coarse_ring(START)
    rear_halves = ring_halves(rear_ring)

    shared = {}

    for side in (1, -1):
        columns = []

        for i, (deg, rear, strength) in enumerate(profile):
            if side == -1 and i in shared:
                columns.append(shared[i])
                continue

            angle = radians(deg)
            lift = 0.00378 * strength

            def point(y, off=0.0, plate=0.0, skin=1.0,
                      color=SKIN, rough=0.209, turn=0.0,
                      use_normal=True):
                p = section(y, angle, off)
                p.x *= side

                n = None

                if use_normal:
                    n = section_normal(y, angle)
                    n.x *= side
                    n = (n + V((0.0, turn, 0.0))).normalized()

                return vertex(
                    p, color, skin,
                    p.z / max(0.055, depth(y)), rough,
                    anatomy=(plate, 0.0, 0.0),
                    normal=n
                )

            col = [
                point(
                    lerp(0.300, rear, 0.44),
                    lift * 0.12, strength * 0.19
                ),
                point(
                    rear - 0.0158,
                    lift * 0.52, strength * 0.45,
                    turn=-0.014 * strength
                ),
                point(
                    rear - 0.0046,
                    lift * 0.87, strength * 0.72,
                    turn=-0.026 * strength
                ),
                point(
                    rear,
                    lift, strength * 0.81,
                    rough=0.196, turn=0.082 * strength
                )
            ]

            if strength > 0.000001:
                col.extend([
                    point(
                        rear + 0.00125 * strength,
                        lift * 0.56,
                        -0.11 * strength,
                        1.0 - 0.23 * strength,
                        GILL, 0.222,
                        use_normal=False
                    ),
                    point(
                        rear - 0.0039 * strength,
                        -0.00172 * strength,
                        -0.92 * strength,
                        1.0 - 0.80 * strength,
                        GILL, 0.272,
                        use_normal=False
                    ),
                    point(
                        rear + 0.00265 * strength,
                        -0.00146 * strength,
                        -0.52 * strength,
                        1.0 - 0.42 * strength,
                        GILL, 0.244,
                        turn=-0.036 * strength
                    ),
                    point(
                        rear + 0.0080 * strength,
                        -0.00022 * strength,
                        -0.09 * strength,
                        1.0 - 0.055 * strength,
                        GILL, 0.221
                    )
                ])
            else:
                col.extend([col[-1]] * 4)

            columns.append(col)

            if i in (0, len(profile) - 1):
                shared[i] = col

        zipper(
            previous[side], HEAD_FINAL,
            [c[0] for c in columns], angles, 2.33
        )

        for a, b in zip(columns, columns[1:]):
            for j in range(7):
                face(
                    (a[j], b[j], b[j + 1], a[j + 1]),
                    2.11 if j < 5 else 1.83
                )

            if a[3] != a[4] or b[3] != b[4]:
                seam(a[4], b[4])
                seam(a[6], b[6])
                crease(a[5], b[5])

        for boundary in (columns[0], columns[-1]):
            for i, j in zip(boundary, boundary[1:]):
                seam(i, j)

        zipper(
            [c[-1] for c in columns], angles,
            rear_halves[side], COARSE_HALF, 1.66
        )

    return rear_ring


def make_head():
    nose = vertex(
        (0.0, 0.0, 0.0), SKIN, 1.0, 0.0, 0.207,
        anatomy=(0.0, 0.29, 0.21),
        normal=(0.0, -1.0, 0.0)
    )

    grids = {}
    shared = {}

    for side in (1, -1):
        grid = []

        for i, y in enumerate(HEAD_Y):
            col = []

            for j in range(18):
                inside_eye = (
                    EYE_LEFT < i < EYE_RIGHT and
                    EYE_BOTTOM < j < EYE_TOP
                )

                if inside_eye:
                    col.append(None)
                    continue

                key = (i, j)

                if side == -1 and key in shared:
                    col.append(shared[key])
                    continue

                p, n, compression, jaw = head_sample(side, y, j)

                index = vertex(
                    p, SKIN, 1.0,
                    p.z / max(0.055, depth(p.y)), 0.208,
                    anatomy=(0.0, compression, jaw),
                    normal=n
                )

                col.append(index)

                if j in (0, 17):
                    shared[key] = index

            grid.append(col)

        fan(nose, grid[0], 2.98, False)
        seam(nose, grid[0][0])
        seam(nose, grid[0][-1])

        for i in range(len(grid) - 1):
            a, b = grid[i], grid[i + 1]

            for j in range(17):
                if (
                    EYE_LEFT <= i < EYE_RIGHT and
                    EYE_BOTTOM <= j < EYE_TOP
                ):
                    continue

                ids = (a[j], a[j + 1], b[j + 1], b[j])
                assert None not in ids

                if j in (5, 6, 7, 8, 9) and i < 15:
                    detail = 3.16
                elif i < 17:
                    detail = 2.68
                else:
                    detail = 2.35

                face(ids, detail)

            seam(a[0], b[0])
            seam(a[-1], b[-1])

        make_orbit(side, grid)
        grids[side] = grid

    return make_opercula({
        1: grids[1][-1],
        -1: grids[-1][-1]
    })


# Integral caudal keels, carried by the same twenty-sided rings.

KEEL_PROFILE = [
    (1.360, 0.0000, 0.0000, 0.0000),
    (1.395, 0.0004, 0.0000, 0.0250),
    (1.430, 0.0036, 0.0000, 0.1450),
    (1.465, 0.0115, 0.0000, 0.4100),
    (1.500, 0.0220, 0.0000, 0.7100),
    (1.535, 0.0305, 0.0005, 0.9200),
    (1.570, 0.0350, 0.0058, 1.0000),
    (1.605, 0.0310, 0.0095, 1.0000),
    (1.640, 0.0190, 0.0072, 1.0000),
    (1.675, 0.0010, 0.0008, 1.0000)
]


def stalk_point(y, deg):
    a = radians(deg)
    base = section(y, a)

    if y <= 1.360:
        return base, 0.0, 0.0

    w, h, c = dimensions(y)
    large, small, strength = interpolate(KEEL_PROFILE, y)

    side = 1 if cos(a) >= 0 else -1
    sign = 1 if sin(a) >= 0 else -1

    local = abs(math.degrees(math.asin(clamp(sin(a), -1.0, 1.0))))
    k = int(round(local / 18.0))

    if k == 5:
        return V((0.0, y, sign * h)), 0.0, 0.0

    if k == 0:
        return V((side * (w + large), y, 0.0)), strength, 1.0

    minor_z = 0.0135 + 0.032 * smooth((y - 1.565) / 0.110)
    minor_z = clamp(minor_z, 0.22 * h, 0.57 * h)

    z1 = min(0.0076, h * 0.185)
    z2 = minor_z
    z3 = max(z2 + h * 0.135, 0.60 * h)
    z4 = max(z3 + h * 0.105, 0.855 * h)

    z3 = min(z3, 0.745 * h)
    z4 = min(z4, 0.925 * h)

    values = [0.0, z1, z2, z3, z4, h]
    z = values[k]

    target_x = w * sqrt(max(0.0, 1.0 - (z / h) ** 2))

    if k == 1:
        target_x += large * 0.115
    elif k == 2:
        target_x += small
    elif k == 3:
        target_x += small * 0.055

    target = V((side * target_x, y, sign * z))
    p = base.lerp(target, strength)

    ridge = [1.0, 0.72, 0.55, 0.16, 0.0, 0.0][k]

    return p, strength * ridge, 0.0


def stalk_normal(y, index):
    deg = COARSE[index]
    p, weight, crest = stalk_point(y, deg)

    if y <= 1.360:
        return section_normal(y, radians(deg))

    before = max(1.325, y - 0.0175)
    after = min(1.675, y + 0.0175)

    longitudinal = (
        stalk_point(after, deg)[0] -
        stalk_point(before, deg)[0]
    ).normalized()

    prev_p = stalk_point(y, COARSE[(index - 1) % 20])[0]
    next_p = stalk_point(y, COARSE[(index + 1) % 20])[0]

    d0 = (p - prev_p).normalized()
    d1 = (next_p - p).normalized()

    transverse = (d0 + d1).normalized()
    n = longitudinal.cross(transverse).normalized()

    if n.length_squared < 0.5:
        n = section_normal(y, radians(deg))

    return n


def make_body(last_head):
    previous = last_head
    seam_loop(last_head)

    for i in range(1, 34):
        y = station(i)
        ring = []
        w, h, c = dimensions(y)

        for j, deg in enumerate(COARSE):
            p, keel_weight, crest = stalk_point(y, deg)
            fade = smooth((y - 1.526) / 0.137)

            if y < 1.360:
                n = section_normal(y, radians(deg))
            else:
                n = stalk_normal(y, j)

            dark = smooth((y - 1.410) / 0.153) * keel_weight

            color = tuple(
                lerp(TAIL[k], KEEL[k], keel_weight)
                for k in range(3)
            )

            ring.append(vertex(
                p, color,
                (1.0 - fade) * (1.0 - 0.88 * dark),
                p.z / max(0.012, h),
                lerp(0.207, 0.227, max(fade, dark)),
                normal=n,
                keel=(keel_weight, crest, fade)
            ))

        connect(previous, ring, 1.0 if i < 28 else 1.03)

        seam(previous[0], ring[0])
        seam(previous[10], ring[10])

        if i in (21, 30):
            seam_loop(ring)

        previous = ring

    return previous[5:] + previous[:5]


TAIL_OUTLINE = [
    (1.6750, 0.0000, 0.1220, 0.0140),
    (1.6790, 0.0135, 0.1270, 0.0136),
    (1.6830, 0.0250, 0.1320, 0.0132),
    (1.6950, 0.0540, 0.1470, 0.0124),
    (1.7100, 0.0810, 0.1650, 0.0113),
    (1.7280, 0.1090, 0.1852, 0.0101),
    (1.7450, 0.1320, 0.2020, 0.0090),
    (1.7630, 0.1565, 0.2178, 0.0080),
    (1.7800, 0.1770, 0.2310, 0.0071),
    (1.7975, 0.1975, 0.2428, 0.0062),
    (1.8150, 0.2165, 0.2530, 0.0054),
    (1.8325, 0.2332, 0.2613, 0.0046),
    (1.8500, 0.2475, 0.2680, 0.0038),
    (1.8675, 0.2602, 0.2738, 0.0029),
    (1.8850, 0.2710, 0.2785, 0.0019),
    (1.9000, 0.2800, 0.2800, 0.0000)
]

TAIL_ANGLES = [
    -60.0, -30.0, -3.0, 29.0, 64.0, 90.0,
    116.0, 151.0, 183.0, 210.0, 240.0, 270.0
]


def tail_section_point(row, sign, angle):
    y, lo, hi, thick = row
    a = radians(angle)

    t = clamp((y - 1.675) / 0.225)
    v = 0.5 + 0.5 * sin(a)

    x = thick * cos(a) * (0.84 + 0.27 * v)
    x += 0.00135 * sin(PI * t) * (2.0 * v - 1.0)

    z = sign * lerp(lo, hi, v)

    return V((x, y, z))


def tail_surface_normal(rows, index, sign, angle):
    row = rows[index]
    y, lo, hi, thick = row

    a = radians(angle)
    v = 0.5 + 0.5 * sin(a)

    lower = max(0, index - 1)
    upper = min(len(rows) - 1, index + 1)

    p = tail_section_point(row, sign, angle)
    p0 = tail_section_point(rows[lower], sign, angle)
    p1 = tail_section_point(rows[upper], sign, angle)

    if lower != index and upper != index:
        left = (p - p0) / max(0.000001, y - rows[lower][0])
        right = (p1 - p) / max(0.000001, rows[upper][0] - y)

        dl = y - rows[lower][0]
        dr = rows[upper][0] - y

        longitudinal = (left * dr + right * dl) / (dl + dr)
    else:
        longitudinal = (p1 - p0).normalized()

    t = clamp((y - 1.675) / 0.225)

    dx = thick * (
        -sin(a) * (0.84 + 0.27 * v) +
        0.135 * cos(a) * cos(a)
    )

    dx += 0.00135 * sin(PI * t) * cos(a)

    dz = sign * 0.5 * (hi - lo) * cos(a)

    transverse = V((dx, 0.0, dz))
    n = longitudinal.cross(transverse) * sign

    if n.length_squared < 1.0e-18:
        return V((0.0, 1.0, 0.0))

    return n.normalized()


def make_tail(last):
    center = vertex(
        (0.0, 1.675, 0.0), TAIL, rough=0.230,
        normal=(0.0, 1.0, 0.0),
        keel=(0.0, 0.0, 1.0)
    )

    roots = [
        last[:11] + [center],
        [last[0]] + last[19:9:-1] + [center]
    ]

    seam_loop(last)

    root_normal_sums = {}

    for sign, root in zip((1, -1), roots):
        rows = [tuple(r) for r in TAIL_OUTLINE]

        for i in range(1, len(rows) - 1):
            y, lo, hi, thick = rows[i]

            if y in (1.7280, 1.7630):
                lo += random.uniform(0.00025, 0.00085)

            rows[i] = (y, lo, hi, thick)

        previous = root

        for index in range(1, len(rows) - 1):
            y, lo, hi, thick = rows[index]

            ring = []
            t = clamp((y - 1.675) / 0.225)

            for j, angle in enumerate(TAIL_ANGLES):
                a = radians(angle)
                v = 0.5 + 0.5 * sin(a)

                p = tail_section_point(rows[index], sign, angle)
                n = tail_surface_normal(rows, index, sign, angle)

                if y < 1.750:
                    # Carry the body's own cross-section out into the blade.
                    root_p = V(verts[root[j]])
                    factor = smooth((y - 1.675) / 0.075)

                    p.x = lerp(root_p.x * thick / 0.0140, p.x, factor)
                    p.z = lerp(
                        sign * lerp(lo, hi, abs(root_p.z) / 0.1220),
                        p.z, factor
                    )

                    root_n = V(normal_data[root[j]])

                    if root_n.length_squared > 0.25:
                        influence = (
                            0.60 * (1.0 - factor)
                            if j not in (5, 11) else
                            0.28 * (1.0 - factor)
                        )
                        n = n.lerp(root_n, influence).normalized()

                u = (abs(p.z) - 0.34 * (y - 1.675)) * 103.0
                tone = 0.81 + 0.24 * v

                activation = smooth((y - 1.675) / 0.033)

                ring.append(vertex(
                    p,
                    tuple(c * lerp(1.0, tone, activation) for c in TAIL),
                    rough=0.232,
                    ray=(
                        u,
                        activation * (0.55 + 0.45 * t),
                        activation
                    ),
                    web=(v, t, 0.0),
                    normal=n,
                    keel=(0.0, 0.0, 1.0)
                ))

            if index == 1:
                for j in range(12):
                    vi = root[j]
                    n = V(normal_data[ring[j]])

                    if vi not in root_normal_sums:
                        root_normal_sums[vi] = []

                    root_normal_sums[vi].append(n)

            connect(previous, ring, 1.17)
            seam(previous[5], ring[5])
            seam(previous[11], ring[11])

            previous = ring

        tip_normal = V((0.0, 0.83, sign * 0.557)).normalized()

        tip = vertex(
            (0.0, 1.900, sign * 0.280),
            TAIL, rough=0.225,
            ray=(20.96, 1.0, 1.0),
            web=(0.5, 1.0, 0.0),
            normal=tip_normal,
            keel=(0.0, 0.0, 1.0)
        )

        fan(tip, previous, 1.34)
        seam(previous[5], tip)
        seam(previous[11], tip)

    # Both lobes share the same normals through the fork centre.
    # The caudal root has no split normals or sharp centre edge.

    for vi, neighbours in root_normal_sums.items():
        if vi == center:
            set_normal(vi, (0.0, 1.0, 0.0))
            continue

        base = V(normal_data[vi])
        average = V((0.0, 0.0, 0.0))

        for n in neighbours:
            average += n

        if average.length_squared < 1.0e-12:
            continue

        average.normalize()

        if len(neighbours) == 2:
            combined = base.lerp(average, 0.53)
            combined.z = 0.0
        else:
            combined = base.lerp(average, 0.39)

        set_normal(vi, combined)


def grid_between(a, b):
    lo, hi = min(a, b), max(a, b)
    first = math.floor((lo - START) / STEP) - 1
    last = math.ceil((hi - START) / STEP) + 1

    return [
        station(i) for i in range(first, last + 1)
        if lo + 0.0000005 < station(i) < hi - 0.0000005
    ]


def sampled_outline(control):
    control = sorted(control, key=lambda r: r[0])
    ys = [r[0] for r in control]

    for y in grid_between(ys[0], ys[-1]):
        nearest = min(range(len(ys)), key=lambda i: abs(ys[i] - y))

        if abs(ys[nearest] - y) < 0.000001:
            continue

        if (
            0 < nearest < len(ys) - 1 and
            abs(ys[nearest] - y) < 0.00115
        ):
            ys[nearest] = y
        else:
            ys.append(y)

    ys = sorted(set(ys))

    return [(y,) + interpolate(control, y) for y in ys]


def make_blade(control, position, pigment, width, kind,
               sides=8, detail=1.15):
    rows = sampled_outline(control)
    first_y = rows[0][0]
    last_y = rows[-1][0]

    previous = None
    start_pole = None

    ray_types = {
        "first": 1.0,
        "finlet": 2.0,
        "pectoral": 3.0,
        "sickle": 4.0,
        "anal": 5.0,
        "pelvic": 1.0
    }

    for i, (y, low, high, ray_low, ray_high) in enumerate(rows):
        t = clamp((y - first_y) / (last_y - first_y))
        pole = i == 0 or i == len(rows) - 1
        loop = []

        for k in range(1 if pole else sides):
            a = TAU * k / sides
            v = 0.5 if pole else 0.5 - 0.5 * cos(a)

            h = lerp(low, high, v)
            u = lerp(ray_low, ray_high, v)

            p, normal, root, exposure = position(y, h, t, v)
            taper = max(0.0, sin(PI * t)) ** 0.45

            thickness = width * taper
            thickness *= 0.70 + 0.48 * (1.0 - v)
            thickness *= 1.0 + 0.18 * (1.0 - exposure)

            if kind == "pectoral":
                thickness *= 1.0 + 0.55 * (1.0 - smooth(t / 0.37))

            if kind == "finlet":
                thickness *= 0.91 + 0.13 * (1.0 - t)

            if not pole:
                p += normal * (thickness * sin(a))

            if kind == "finlet":
                skin = 0.085 * root
                rough = 0.252
                web_kind = 1.0

            elif kind == "pectoral":
                skin = 0.70 * root
                rough = 0.222
                web_kind = 0.0

            elif kind == "pelvic":
                skin = 0.29 * root
                rough = 0.234
                web_kind = 0.0

            else:
                skin = 0.26 * root
                rough = 0.229
                web_kind = 0.0

            tone = 0.80 + 0.15 * exposure + 0.08 * v

            if kind == "pectoral":
                tone += 0.035 * sin(PI * t)

            color = tuple(c * tone for c in pigment)

            loop.append(vertex(
                p, color, skin, rough=rough,
                ray=(u, exposure, ray_types[kind]),
                web=(v, t, web_kind)
            ))

        if i == 0:
            start_pole = loop[0]

        elif i == 1:
            fan(start_pole, loop, detail)
            seam(start_pole, loop[0])
            seam(start_pole, loop[sides // 2])

        elif pole:
            fan(loop[0], previous, detail)
            seam(previous[0], loop[0])
            seam(previous[sides // 2], loop[0])

        else:
            connect(previous, loop, detail)
            seam(previous[0], loop[0])
            seam(previous[sides // 2], loop[sides // 2])

            if kind != "finlet":
                crease(previous[0], loop[0])
                crease(previous[sides // 2], loop[sides // 2])

        previous = loop


def vertical_position(sign, lean, camber, root_depth):
    def position(y, h, t, v):
        z = sign * (body_depth(y) + h)
        exposure = smooth((h + root_depth) / (root_depth + 0.019))

        x = lean * exposure * (0.28 + 0.72 * t)
        x += camber * sin(PI * v) * sin(PI * t)

        root = 1.0 - smooth((h + 0.003) / 0.016)

        return (
            V((x, y, z)),
            V((1.0, 0.0, 0.0)),
            root,
            exposure
        )

    return position


def make_first_dorsal(sides):
    heights = [
        0.0760, 0.0800, 0.0768, 0.0695,
        0.0598, 0.0505, 0.0410, 0.0322,
        0.0245, 0.0166, 0.0095, 0.0020
    ]

    control = [
        (station(1), -0.0075, -0.0075, 0.0, 0.0),
        (station(2), -0.0080, 0.0390, 0.85, 0.0)
    ]

    dips = [
        0.0011, 0.0034, 0.00045, 0.00435,
        0.00088, 0.00295, 0.00043, 0.00315,
        0.00075, 0.00056, 0.00035
    ]

    for i, h in enumerate(heights):
        y = station(3 + i)
        low = -0.0080 + 0.0100 * smooth((i - 9.0) / 2.0)

        control.append((
            y, low, h, min(11.0, i + 2.0), float(i)
        ))

        if i < len(heights) - 1:
            f = random.uniform(0.29, 0.74)
            high = lerp(h, heights[i + 1], f) - dips[i]
            low = -0.0080 + 0.0100 * smooth((i + f - 9.0) / 2.0)

            control.append((
                y + f * STEP, low, high,
                min(11.0, i + 2.0 + f), i + f
            ))

    make_blade(
        control,
        vertical_position(1, -0.013, 0.0029, 0.008),
        DORSAL, 0.0047, "first", sides, 1.28
    )


def make_sickle(sign, start_i, scale, color, rays, sides):
    start = station(start_i)

    outer = [
        (0.00, -0.0085),
        (0.52, 0.0220),
        (1.00, 0.0450),
        (2.00, 0.0940),
        (3.00, 0.1340),
        (4.00, 0.1640),
        (5.00, 0.1860),
        (5.65, 0.1950),
        (6.10, 0.1980)
    ]

    inner = [
        (0.00, -0.0085),
        (1.00, -0.0090),
        (2.45, -0.0080),
        (3.00, -0.0035),
        (3.16, 0.0100),
        (3.28, 0.0360),
        (3.48, 0.0650),
        (3.83, 0.0980),
        (4.26, 0.1300),
        (4.80, 0.1580),
        (5.46, 0.1810),
        (6.10, 0.1980)
    ]

    control = [
        (start, -0.0085 * scale, -0.0085 * scale,
         float(rays), 0.0)
    ]

    for j in range(2 * rays + 1):
        q = j / (2.0 * rays)

        if 0 < j < 2 * rays:
            q += random.uniform(-0.19, 0.19) / (2.0 * rays)

        s = 3.0 + 3.10 * q ** 1.32
        y = start + s * STEP

        lo = interpolate(inner, s)[0]
        hi = interpolate(outer, s)[0]

        if j % 2:
            lo += min(
                random.uniform(0.00055, 0.00265),
                (hi - lo) * 0.12
            )

        if j == 2 * rays:
            lo = hi

        control.append((
            y, lo * scale, hi * scale,
            rays * (1.0 - q), 0.0
        ))

    for s in (0.52, 1.0, 2.0):
        control.append((
            start + s * STEP,
            interpolate(inner, s)[0] * scale,
            interpolate(outer, s)[0] * scale,
            rays * s / 3.0, 0.0
        ))

    make_blade(
        control,
        vertical_position(
            sign, 0.0043 if sign > 0 else -0.0032,
            0.0034, 0.009
        ),
        color, 0.0056,
        "sickle" if sign > 0 else "anal",
        sides, 1.39
    )


def make_pectorals(rays, sides):
    trailing = [
        (0.00, 0.614, -0.0530),
        (0.23, 0.646, -0.0480),
        (0.45, 0.684, -0.0335),
        (0.66, 0.726, -0.0120),
        (0.85, 0.775,  0.0200),
        (1.00, 0.816,  0.0570)
    ]

    leading = [
        (0.515, 0.0130),
        (0.529, 0.0260),
        (0.555, 0.0355),
        (0.590, 0.0430),
        (0.635, 0.0490),
        (0.690, 0.0525),
        (0.750, 0.0540),
        (0.790, 0.0555),
        (0.816, 0.0570)
    ]

    for side in (-1, 1):
        control = [
            (0.515, 0.0130, 0.0130, 0.0, 0.0),
            (0.526, -0.0030, 0.0240, 1.1, 0.0),
            (0.539, -0.0180, 0.0305, 2.2, 0.0),
            (0.556, -0.0340, 0.0358, 4.1, 0.0),
            (0.577, -0.0460, 0.0406, rays * 0.81, 0.0)
        ]

        for j in range(2 * rays + 1):
            q = j / (2.0 * rays)

            if 0 < j < 2 * rays:
                q += random.uniform(-0.18, 0.18) / (2.0 * rays)

            y, lo = interpolate(trailing, q)
            hi = interpolate(leading, y)[0]

            if j % 2:
                lo += min(
                    random.uniform(0.00042, 0.00212),
                    (hi - lo) * 0.115
                )

            if j == 2 * rays:
                lo = hi

            control.append((y, lo, hi, rays * (1.0 - q), 0.0))

        def position(y, h, t, v, side=side):
            z = h
            sx = shell_x(y, z)

            root_curve = (
                0.526 +
                0.030 * (2.0 * v - 1.0) ** 2 +
                0.006 * (1.0 - v)
            )

            emergence = smooth((y - root_curve) / 0.058)
            tuck = 0.0102 * (1.0 - emergence)

            arch = 0.0098 * sin(PI * t)
            arch *= 0.67 + 0.33 * sin(PI * v)

            projection = (
                0.0197 * t +
                arch * (0.36 + 0.64 * emergence)
            )

            projection += (
                0.00155 * sin(PI * t) *
                (v - 0.5) * side
            )

            root = 1.0 - smooth((y - root_curve + 0.008) / 0.079)

            return (
                V((side * (sx - tuck + projection), y, z)),
                V((side, 0.0, 0.0)),
                root,
                emergence
            )

        make_blade(
            control, position, PECTORAL,
            0.00465, "pectoral", sides, 1.47
        )


def make_pelvics():
    for side in (-1, 1):
        control = [
            (0.5550, -0.0080, -0.0080, 0.0, 0.0),
            (0.5780, -0.0070, 0.0070, 1.0, 0.0),
            (0.6075, -0.0040, 0.0160, 3.0, 0.0),
            (0.6270,  0.0015, 0.0220, 2.5, 0.0),
            (0.6390,  0.0050, 0.0250, 2.0, 0.0),
            (0.6570,  0.0145, 0.0280, 1.5, 0.0),
            (0.6770,  0.0200, 0.0305, 1.0, 0.0),
            (0.6890,  0.0275, 0.0315, 0.5, 0.0),
            (0.7000,  0.0320, 0.0320, 0.0, 0.0)
        ]

        def position(y, h, t, v, side=side):
            x = side * (0.025 + 0.015 * (1.0 - v) + 0.016 * t)
            z = ventral_surface(y, x) - h

            exposure = smooth((h + 0.006) / 0.021)

            return (
                V((x, y, z)),
                V((side * 0.94, 0.0, -0.34)).normalized(),
                1.0 - exposure, exposure
            )

        make_blade(
            control, position,
            PELVIC, 0.0035, "pelvic", 6, 1.10
        )


def make_finlets(simple, sides):
    for sign, count, first in ((1, 9, 1.150), (-1, 8, 1.2025)):
        for i in range(count):
            q = i / (count - 1)
            y = lerp(first, 1.508, q)

            if 0 < i < count - 1:
                y += random.uniform(-0.0034, 0.0034)

            length = lerp(0.0642, 0.0506, q)
            length += random.uniform(-0.0014, 0.0014)
            length = clamp(length, 0.0500, min(0.067, 1.563 - y))

            height = lerp(0.0234, 0.0119, q)
            height *= random.uniform(0.935, 1.065)

            rooted = random.uniform(0.407, 0.469)
            sweep = random.uniform(0.854, 0.984)

            shape = [
                (0.000, -0.184, -0.184, 0.0, 0.0),
                (0.175, -0.178, 0.252, 0.75, 0.0),
                (rooted, -0.128, 0.674, 2.5, 0.0),
                (rooted + 0.092, 0.069, 0.799, 2.1, 0.0),
                (0.704, 0.456, 0.927, 1.4, 0.0),
                (0.858, 0.731, 0.974, 0.7, 0.0),
                (1.000, sweep, sweep, 0.0, 0.0)
            ]

            if simple or i >= count - 3:
                shape.pop(5)

            control = [
                (y + length * t, lo * height, hi * height, u, v)
                for t, lo, hi, u, v in shape
            ]

            lean = random.uniform(-0.00185, 0.00185)
            factor = random.uniform(0.87, 1.065)

            color = (
                FINLET[0] * factor,
                FINLET[1] * factor * random.uniform(0.94, 1.045),
                FINLET[2] * random.uniform(0.86, 1.16)
            )

            def position(y, h, t, v, sign=sign, lean=lean):
                exposure = smooth((h + 0.0034) / 0.0125)
                root = 1.0 - smooth((h + 0.0029) / 0.0095)

                x = lean * t * exposure
                x += 0.00031 * sin(PI * v) * sin(PI * t)

                return (
                    V((x, y, sign * (body_depth(y) + h))),
                    V((1.0, 0.0, 0.0)),
                    root, exposure
                )

            make_blade(
                control, position,
                color, 0.00079 * (1.0 - q * 0.29),
                "finlet", sides, 1.36
            )


def build_geometry(quality):
    reset_geometry()
    random.seed(714193)

    head = make_head()
    tail_base = make_body(head)
    make_tail(tail_base)
    # One continuous highlight where the leading edges leave the tail root.
    ties = {}
    for f in faces:
        for a in f:
            if 1.64 < verts[a][1] < 1.73 and abs(verts[a][2]) > 0.075:
                ties.setdefault(a, set()).update(b for b in f if b != a)
    for _ in range(4):
        soft = {}
        for a, near in ties.items():
            total = V((0.0, 0.0, 0.0))
            for b in near:
                total += V(normal_data[b])
            if total.length_squared > 0.01:
                soft[a] = V(normal_data[a]).lerp(total.normalized(), 0.5)
        for a, n in soft.items():
            set_normal(a, n)

    make_first_dorsal(8 if quality < 3 else 6)

    sickle_sides = 8 if quality < 2 else 6

    make_sickle(
        1, 13, 1.0, SICKLE,
        [9, 8, 8, 7, 7, 6][quality],
        sickle_sides
    )

    make_sickle(
        -1, 15, 0.87, ANAL,
        [8, 8, 7, 7, 6, 6][quality],
        sickle_sides
    )

    make_pectorals(
        [9, 8, 8, 7, 7, 6][quality],
        8 if quality < 4 else 6
    )

    make_pelvics()

    make_finlets(
        quality >= 1,
        6 if quality < 5 else 4
    )


for quality in range(6):
    build_geometry(quality)

    if triangle_count() <= LIMIT:
        break

if triangle_count() > LIMIT:
    raise RuntimeError("Bluefin exceeds the triangle budget")


mesh = bpy.data.meshes.new("Bluefin")
mesh.from_pydata(verts, [], faces)
mesh.update()


def vector_attribute(name, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT'
    )

    attribute.data.foreach_set(
        "vector", [v for item in values for v in item]
    )


vector_attribute("Pigment", pigments)
vector_attribute("Surface", surface_data)
vector_attribute("FinRay", ray_data)
vector_attribute("Lens", lens_data)
vector_attribute("Anatomy", anatomy_data)
vector_attribute("Web", web_data)
vector_attribute("Keel", keel_data)
vector_attribute("FormNormal", normal_data)

detail_attribute = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
# The eyes get about twice the sharpness of everything else.
detail_attribute.data.foreach_set("value", [
    1.0 if i in eye_faces else 0.45 * min(d, 1.0)
    for i, d in enumerate(details)
])

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()
bm.faces.index_update()

for edge in bm.edges:
    key = tuple(sorted((edge.verts[0].index, edge.verts[1].index)))
    edge.seam = key in seams
    edge.smooth = key not in sharp

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    stack = [first]
    component = []

    while stack:
        f = stack.pop()
        component.append(f)

        for edge in f.edges:
            for other in edge.link_faces:
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)

    origin = component[0].verts[0].co.copy()
    volume = 0.0

    for f in component:
        p = [v.co - origin for v in f.verts]

        for k in range(1, len(p) - 1):
            volume += p[0].dot(p[k].cross(p[k + 1]))

    if len(component) < 130 and all(f.index in eye_faces for f in component):
        # An open cap has no volume to go by: it must look outward.
        volume = sum(f.normal.x * f.calc_center_median().x for f in component)

    if volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

for f in bm.faces:
    f.smooth = True

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final mesh exceeds 8000 triangles")

if hasattr(mesh, "normals_split_custom_set"):
    form = mesh.attributes.get("FormNormal")
    keel_attr = mesh.attributes.get("Keel")

    normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            n = V(form.data[vi].vector)
            p = mesh.vertices[vi].co
            keel = keel_attr.data[vi].vector

            if n.length_squared > 0.25:
                if (
                    keel.y > 0.99 and
                    keel.x > 0.03 and
                    1.36 < p.y < 1.641
                ):
                    side = 1.0 if p.x > 0.0 else -1.0
                    sign = 1.0 if poly.center.z >= 0.0 else -1.0

                    amount = (
                        smooth((p.y - 1.407) / 0.121) *
                        (1.0 - smooth((p.y - 1.586) / 0.054))
                    )

                    edge_normal = V((
                        side * 0.31, n.y * 0.36, sign * 0.95
                    )).normalized()

                    n = n.lerp(edge_normal, 0.72 * amount).normalized()

                normals[li] = tuple(n.normalized())

    mesh.normals_split_custom_set(normals)

form = mesh.attributes.get("FormNormal")

if form is not None:
    mesh.attributes.remove(form)

obj = bpy.data.objects.new("Bluefin", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)

obj["texture_resolution"] = 2048
obj["texture_minimum_coverage"] = 0.60
obj["triangle_count"] = len(mesh.loop_triangles)
obj["species"] = "Thunnus thynnus"
obj["body_station_spacing"] = STEP
obj["body_station_count"] = 34
obj["body_section_sides"] = 20
obj["nose_to_tail_length"] = 1.90
obj["maximum_body_depth"] = 0.530
obj["maximum_body_width"] = 0.372
obj["maximum_body_depth_y"] = 0.660


# One opaque Principled surface throughout.
# All procedural coordinates are expressed in object-space metres.

mat = bpy.data.materials.new("Bluefin")
mat.use_nodes = True
mat.diffuse_color = (0.070, 0.126, 0.161, 1.0)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()
layout = {}


def node(kind, label="", column=0):
    n = nodes.new(kind)
    n.label = label

    row = layout.get(column, 0)
    n.location = (column * 255.0, -row * 184.0)
    layout[column] = row + 1

    return n


def put(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def scalar(operation, a, b=None, column=5):
    n = node("ShaderNodeMath", "", column)
    n.operation = operation

    put(n.inputs[0], a)

    if b is not None:
        put(n.inputs[1], b)

    return n.outputs[0]


def add(a, b, column=5):
    return scalar('ADD', a, b, column)


def sub(a, b, column=5):
    return scalar('SUBTRACT', a, b, column)


def mul(a, b, column=5):
    return scalar('MULTIPLY', a, b, column)


def minimum(a, b, column=5):
    return scalar('MINIMUM', a, b, column)


def maximum(a, b, column=5):
    return scalar('MAXIMUM', a, b, column)


def absolute(a):
    return scalar('ABSOLUTE', a)


def square(a):
    return mul(a, a)


def sat(a, column=5):
    return minimum(maximum(a, 0.0, column), 1.0, column)


def transition(x, lo, hi, column=5):
    n = node("ShaderNodeMapRange", "", column)
    n.clamp = True
    n.interpolation_type = 'SMOOTHSTEP'

    put(n.inputs[0], x)
    put(n.inputs[1], lo)
    put(n.inputs[2], hi)

    n.inputs[3].default_value = 0.0
    n.inputs[4].default_value = 1.0

    return n.outputs[0]


def interval(x, lo, hi, feather):
    return mul(
        transition(x, lo - feather, lo),
        sub(1.0, transition(x, hi, hi + feather))
    )


def blend(a, b, t, column=8):
    return add(a, mul(sub(b, a, column), t, column), column)


def vector_math(operation, a, b=None, column=2):
    n = node("ShaderNodeVectorMath", "", column)
    n.operation = operation

    put(n.inputs[0], a)

    if b is not None:
        put(n.inputs[1], b)

    if operation in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
        return n.outputs["Value"]

    return n.outputs["Vector"]


def split(value, column=1):
    n = node("ShaderNodeSeparateXYZ", "", column)
    put(n.inputs[0], value)
    return tuple(n.outputs[i] for i in range(3))


def combine(x, y, z, column=3):
    n = node("ShaderNodeCombineXYZ", "", column)
    put(n.inputs[0], x)
    put(n.inputs[1], y)
    put(n.inputs[2], z)

    return n.outputs[0]


def gray(x):
    return combine(x, x, x, 6)


def mix(a, b, factor, column=8, mode='MIX', label=""):
    n = node("ShaderNodeMix", label, column)
    n.data_type = 'RGBA'
    n.blend_type = mode
    n.clamp_factor = True

    put(n.inputs[0], factor)

    for socket, value in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(value, (tuple, list)) and len(value) == 3:
            value = tuple(value) + (1.0,)

        put(socket, value)

    return n.outputs[2]


def attribute(name):
    n = node("ShaderNodeAttribute", name, 0)
    n.attribute_name = name
    return n.outputs["Vector"]


def noise(coord, scale, detail=2.0, rough=0.55,
          distortion=0.0, label="", column=3):
    n = node("ShaderNodeTexNoise", label, column)
    n.noise_dimensions = '3D'

    put(n.inputs["Vector"], coord)

    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = distortion

    return n.outputs["Fac"]


def colors(factor, stops, label="", column=6):
    n = node("ShaderNodeValToRGB", label, column)
    ramp = n.color_ramp
    ramp.interpolation = 'EASE'
    ramp.elements.remove(ramp.elements[1])

    for i, (position, color) in enumerate(stops):
        e = ramp.elements[0] if i == 0 else ramp.elements.new(position)
        e.position = position
        e.color = tuple(color) + (1.0,)

    put(n.inputs[0], factor)

    return n.outputs[0]


def ellipse_mask(y, z, cy, cz, ry, rz, slope=0.0, feather=0.55):
    dy = sub(y, cy)
    dz = sub(sub(z, cz), mul(dy, slope))

    distance = add(
        square(mul(dy, 1.0 / ry)),
        square(mul(dz, 1.0 / rz))
    )

    return sub(1.0, transition(distance, feather, 1.0))


def voronoi(coord, scale, randomness, label, feature='F1'):
    n = node("ShaderNodeTexVoronoi", label, 4)
    n.voronoi_dimensions = '3D'
    n.feature = feature

    put(n.inputs["Vector"], coord)
    n.inputs["Scale"].default_value = scale
    n.inputs["Randomness"].default_value = randomness

    if feature == 'SMOOTH_F1' and n.inputs.get("Smoothness"):
        n.inputs["Smoothness"].default_value = 0.46

    return n.outputs["Distance"]


coordinates = node("ShaderNodeTexCoord", "Physical object coordinates", 0)
P = coordinates.outputs["Object"]

X, Y, Z = split(P)
abs_x = absolute(X)
abs_z = absolute(Z)

pigment = attribute("Pigment")
skin, latitude, base_rough = split(attribute("Surface"))
ray_u, ray_v, ray_kind = split(attribute("FinRay"))
eye_u, eye_v, eye_present = split(attribute("Lens"))
plate, compression, jaw_plate = split(attribute("Anatomy"))
web_v, web_t, web_kind = split(attribute("Web"))
keel_weight, keel_crest, tail_fade = split(attribute("Keel"))

positive_side = transition(X, -0.025, 0.025)
negative_side = sub(1.0, positive_side)

broad = noise(
    P, 4.9, 3.3, 0.61, 0.36,
    "Asymmetric deep pigmentation"
)
medium = noise(
    P, 18.7, 3.0, 0.60, 0.42,
    "Uneven dermal pigmentation"
)
wet = noise(
    P, 46.2, 2.5, 0.59, 0.28,
    "Water film interruptions"
)
fine = noise(
    P, 166.0, 1.65, 0.55, 0.12,
    "Fine skin grain"
)
micro = noise(
    P, 282.0, 1.15, 0.51, 0.08,
    "Microscopic surface variation"
)

flow_warp = combine(
    mul(sub(medium, 0.5), 0.0055),
    mul(sub(broad, 0.5), 0.019),
    add(
        mul(sub(broad, 0.5), 0.011),
        mul(sub(medium, 0.5), 0.0035)
    )
)

flow_position = vector_math('ADD', P, flow_warp)

satin_coord = vector_math(
    'MULTIPLY', flow_position, (1.26, 0.115, 1.83)
)
satin = noise(
    satin_coord, 57.0, 2.35, 0.56, 0.23,
    "Longitudinal satin grain"
)

long_coord = vector_math(
    'MULTIPLY', flow_position, (1.13, 0.193, 1.46)
)
long_flow = noise(
    long_coord, 20.5, 2.5, 0.58, 0.37,
    "Swept slime and skin grain"
)

border_coord = vector_math(
    'MULTIPLY', flow_position, (1.16, 0.56, 1.76)
)
border_noise = noise(
    border_coord, 12.6, 3.2, 0.61, 0.48,
    "Irregular blue pigment boundary"
)

mottle_coord = vector_math(
    'MULTIPLY', flow_position, (1.03, 0.81, 1.24)
)
mottle = noise(
    mottle_coord, 32.5, 2.8, 0.62, 0.39,
    "Fine clouding beneath wet skin"
)

pearl_coord = vector_math(
    'MULTIPLY', flow_position, (1.30, 0.41, 1.83)
)
pearl = noise(
    pearl_coord, 29.5, 2.7, 0.61, 0.52,
    "Broken pearlescent skin grain"
)

warp = add(
    mul(sub(broad, 0.5), 0.220),
    mul(sub(border_noise, 0.5), 0.209)
)

warp = add(warp, mul(sub(long_flow, 0.5), 0.128))
warp = add(warp, mul(sub(satin, 0.5), 0.050))
warp = add(warp, mul(sub(mottle, 0.5), 0.057))

snout = sub(1.0, transition(Y, 0.011, 0.113))
latitude_warped = add(latitude, warp)

latitude_warped = blend(
    latitude_warped,
    add(0.045, mul(latitude_warped, 0.79)),
    snout
)

height = sat(add(0.5, mul(latitude_warped, 0.5)))

body_color = colors(height, [
    (0.000, (0.3730, 0.4070, 0.4030)),
    (0.105, (0.4330, 0.4680, 0.4620)),
    (0.215, (0.4200, 0.4650, 0.4680)),
    (0.320, (0.3650, 0.4230, 0.4400)),
    (0.400, (0.2940, 0.3670, 0.3900)),
    (0.466, (0.2000, 0.2820, 0.3190)),
    (0.518, (0.1160, 0.1880, 0.2350)),
    (0.562, (0.0670, 0.1240, 0.1690)),
    (0.608, (0.0340, 0.0780, 0.1190)),
    (0.662, (0.0190, 0.0490, 0.0830)),
    (0.738, (0.0100, 0.0300, 0.0590)),
    (0.846, (0.0051, 0.0160, 0.0360)),
    (1.000, (0.0035, 0.0100, 0.0240))
], "Dark Atlantic steel blue and cold silver")

dermal_tone = add(
    1.0,
    add(
        mul(sub(broad, 0.5), 0.305),
        mul(sub(medium, 0.5), 0.283)
    )
)

dermal_tone = add(dermal_tone, mul(sub(long_flow, 0.5), 0.252))
dermal_tone = add(dermal_tone, mul(sub(satin, 0.5), 0.205))
dermal_tone = add(dermal_tone, mul(sub(mottle, 0.5), 0.261))
dermal_tone = add(dermal_tone, mul(sub(fine, 0.5), 0.102))
dermal_tone = add(dermal_tone, mul(sub(pearl, 0.5), 0.161))

body_color = mix(
    body_color, gray(dermal_tone), 1.0,
    7, 'MULTIPLY', "Layered natural pigment density"
)

steel_zone = interval(latitude_warped, -0.36, 0.48, 0.24)

steel_sheen = mul(
    steel_zone,
    mul(
        transition(long_flow, 0.331, 0.679),
        transition(pearl, 0.286, 0.602)
    )
)

steel_hue = mix(
    (0.077, 0.125, 0.157),
    (0.165, 0.196, 0.210),
    transition(medium, 0.35, 0.67), 7
)

body_color = mix(
    body_color, steel_hue,
    mul(steel_sheen, 0.156), 8,
    label="Uneven steel reflection beneath slime"
)

iridescence = mul(
    interval(latitude_warped, -0.18, 0.42, 0.18),
    transition(mottle, 0.342, 0.638)
)

iridescent_color = mix(
    (0.057, 0.120, 0.129),
    (0.092, 0.081, 0.125),
    transition(border_noise, 0.350, 0.659), 7
)

body_color = mix(
    body_color, iridescent_color,
    mul(iridescence, 0.144), 8,
    label="Subtle green and violet skin variation"
)

border_distance = absolute(sub(latitude_warped, 0.123))
border_mask = sub(1.0, transition(border_distance, 0.019, 0.137))

border_mask = mul(border_mask, interval(Y, 0.182, 1.504, 0.104))
border_mask = mul(border_mask, transition(long_flow, 0.318, 0.651))
border_mask = mul(border_mask, transition(medium, 0.268, 0.591))

border_hue = mix(
    (0.082, 0.066, 0.111),
    (0.164, 0.131, 0.077),
    transition(broad, 0.331, 0.673), 7
)

body_color = mix(
    body_color, border_hue,
    mul(border_mask, 0.212), 8,
    label="Interrupted bronze-violet flank shimmer"
)

silver_zone = interval(latitude_warped, -0.87, -0.035, 0.19)

pearl_mask = mul(
    silver_zone, transition(pearl, 0.404, 0.687)
)
pearl_mask = mul(
    pearl_mask, transition(long_flow, 0.279, 0.592)
)

pearl_hue = mix(
    (0.337, 0.405, 0.424),
    (0.501, 0.508, 0.468),
    transition(medium, 0.331, 0.664), 8
)

body_color = mix(
    body_color, pearl_hue,
    mul(pearl_mask, 0.228), 9,
    label="Broken silver and pewter reflections"
)


# Irregular oblique lower-flank marks.
# Independent three-dimensional fields break up their lengths,
# spacing, width and opacity on opposite sides.

flank = mul(
    interval(latitude, -0.805, -0.098, 0.150),
    interval(Y, 0.575, 1.391, 0.116)
)
flank = mul(flank, transition(abs_x, 0.020, 0.073))

posterior_flank = mul(
    flank, transition(Y, 0.692, 0.842)
)

mark_warp = combine(
    mul(sub(medium, 0.5), 0.015),
    add(
        mul(sub(broad, 0.5), 0.047),
        mul(sub(wet, 0.5), 0.0065)
    ),
    add(
        mul(sub(medium, 0.5), 0.017),
        mul(sub(broad, 0.5), 0.024)
    )
)

marked = vector_math('ADD', P, mark_warp)
marked_x, marked_y, marked_z = split(marked)

slant = add(
    0.151,
    mul(sub(broad, 0.5), 0.165)
)

slanted_y = add(
    marked_y,
    mul(marked_z, slant)
)

crossed = combine(
    mul(marked_x, 0.89),
    mul(slanted_y, 3.46),
    mul(marked_z, 0.47)
)

bars = noise(
    crossed, 9.8, 1.68, 0.54, 0.40,
    "Unequal broken transverse pigmentation"
)

breakup = noise(
    marked, 17.7, 2.28, 0.57, 0.39,
    "Uneven interruptions in lower pigmentation"
)

bar_mask = mul(
    transition(bars, 0.516, 0.666),
    transition(breakup, 0.296, 0.575)
)
bar_mask = mul(bar_mask, flank)

secondary_crossed = combine(
    add(mul(marked_x, 1.21), 0.413),
    add(
        mul(add(marked_y, mul(marked_z, 0.213)), 3.82),
        0.791
    ),
    mul(marked_z, 0.58)
)

secondary_bars = noise(
    secondary_crossed, 10.3, 1.53, 0.53, 0.32,
    "Faint slanting broken silver bars"
)

secondary_breakup = noise(
    marked, 23.9, 2.0, 0.57, 0.41,
    "Unequal fading of pale transverse marks"
)

secondary_bar_mask = mul(
    transition(secondary_bars, 0.568, 0.706),
    transition(secondary_breakup, 0.352, 0.602)
)

secondary_bar_mask = mul(
    secondary_bar_mask, posterior_flank
)

spot_coord = vector_math(
    'MULTIPLY', marked, (1.04, 0.91, 1.16)
)

spot_distance = voronoi(
    spot_coord, 32.7, 0.98,
    "Irregular submerged silver flecks"
)

spot_field = sub(
    1.0, transition(spot_distance, 0.094, 0.278)
)

group_coord = vector_math(
    'MULTIPLY', marked, (1.07, 0.155, 2.08)
)

group_field = noise(
    group_coord, 14.1, 1.81, 0.56, 0.31,
    "Broken longitudinal fleck groups"
)

spot_mask = mul(
    spot_field, transition(group_field, 0.324, 0.582)
)
spot_mask = mul(spot_mask, flank)
spot_mask = mul(spot_mask, transition(broad, 0.235, 0.515))

secondary_spots = noise(
    spot_coord, 42.0, 1.35, 0.51, 0.23,
    "Diffuse lower flank flecks"
)

secondary_spots = mul(
    flank,
    mul(
        transition(secondary_spots, 0.578, 0.709),
        transition(group_field, 0.348, 0.598)
    )
)

extra_spot_coord = combine(
    add(mul(marked_x, 1.31), 0.195),
    mul(slanted_y, 0.89),
    add(mul(marked_z, 1.16), 0.538)
)

extra_spot_distance = voronoi(
    extra_spot_coord, 38.2, 1.0,
    "Sparse additional pale flecks"
)

extra_spots = mul(
    sub(1.0, transition(extra_spot_distance, 0.087, 0.248)),
    transition(secondary_breakup, 0.392, 0.639)
)

extra_spots = mul(extra_spots, posterior_flank)

marking = sat(add(
    add(
        mul(bar_mask, 0.376),
        mul(secondary_bar_mask, 0.265)
    ),
    add(
        mul(spot_mask, 0.394),
        add(
            mul(secondary_spots, 0.255),
            mul(extra_spots, 0.290)
        )
    )
))

marking = minimum(marking, 0.53)

body_color = mix(
    body_color, (0.584, 0.616, 0.603),
    marking, 9,
    label="Soft pale lower flank pigmentation"
)

bruise_coord = vector_math(
    'MULTIPLY', flow_position, (1.31, 0.71, 1.41)
)

bruise_noise = noise(
    bruise_coord, 9.8, 2.6, 0.61, 0.51,
    "Subsurface pressure discoloration"
)

bruise_mask = mul(
    transition(bruise_noise, 0.527, 0.705),
    interval(latitude, -0.857, -0.113, 0.157)
)

bruise_mask = mul(bruise_mask, interval(Y, 0.287, 1.390, 0.141))
bruise_mask = mul(bruise_mask, transition(medium, 0.293, 0.565))

body_color = mix(
    body_color, (0.305, 0.221, 0.232),
    mul(bruise_mask, 0.227), 9,
    label="Muted pink-grey tissue beneath silver skin"
)

line_center = add(
    0.023, mul(0.119, sub(1.0, transition(Y, 0.558, 1.332)))
)

line_center = add(line_center, mul(sub(broad, 0.5), 0.032))
line_center = add(line_center, mul(sub(long_flow, 0.5), 0.012))

line_dist = absolute(sub(latitude, line_center))

line_mask = sub(1.0, transition(line_dist, 0.006, 0.027))
line_mask = mul(line_mask, interval(Y, 0.496, 1.501, 0.063))
line_mask = mul(line_mask, add(0.22, mul(medium, 0.71)))

body_color = mix(
    body_color, (0.108, 0.147, 0.145),
    mul(line_mask, 0.154), 9,
    label="Soft sensory line"
)


# Brushed cheek and shallow bony relief.
# The plate contours are smooth height fields beneath intact skin.

head_mask = mul(
    sub(1.0, transition(Y, 0.465, 0.542)),
    transition(abs_x, 0.012, 0.055)
)

brush_vector = combine(
    mul(X, 0.82),
    mul(Y, 0.245),
    add(
        mul(Z, 1.80),
        add(
            mul(square(sub(Y, 0.310)), 1.32),
            mul(sub(medium, 0.5), 0.0039)
        )
    )
)

brush = noise(
    brush_vector, 74.3, 2.35, 0.58, 0.19,
    "Fine brushed cheek lamellae"
)

cheek_field = ellipse_mask(
    Y, Z, 0.307, -0.043,
    0.210, 0.127, -0.077, 0.115
)

cheek_field = mul(cheek_field, head_mask)
cheek_field = mul(
    cheek_field,
    sub(1.0, transition(latitude_warped, 0.028, 0.272))
)

cheek_tone = add(
    0.974,
    add(
        mul(sub(brush, 0.5), 0.314),
        mul(sub(pearl, 0.5), 0.219)
    )
)

cheek_hue = mix(
    (0.311, 0.373, 0.394),
    (0.491, 0.516, 0.493),
    transition(mottle, 0.286, 0.684), 8
)

cheek_hue = mix(
    cheek_hue, gray(cheek_tone), 1.0, 8,
    'MULTIPLY', "Uneven silver on the cheek"
)

body_color = mix(
    body_color, cheek_hue,
    mul(cheek_field, 0.708), 9,
    label="Bright brushed bluefin cheek"
)

positive_plate = maximum(plate, 0.0)
negative_plate = maximum(mul(plate, -1.0), 0.0)

plate_mask = mul(
    positive_plate,
    sub(1.0, transition(latitude, 0.08, 0.51))
)

plate_hue = mix(
    (0.257, 0.318, 0.337),
    (0.442, 0.460, 0.431),
    transition(pearl, 0.313, 0.666), 8
)

plate_hue = mix(
    plate_hue,
    gray(add(1.0, mul(sub(brush, 0.5), 0.193))),
    1.0, 8, 'MULTIPLY'
)

body_color = mix(
    body_color, plate_hue,
    mul(plate_mask, 0.298), 9,
    label="Thin nacreous operculum"
)

body_color = mix(
    body_color, (0.016, 0.028, 0.031),
    mul(negative_plate, 0.49), 9,
    label="Shadow inside the opercular undercut"
)

# A shallow rounded maxillary plate terminates below the
# anterior portion of the eye. Its lower margin overlaps the lip.

jaw_dy = sub(Y, 0.163)

jaw_axis = add(
    -0.0024,
    add(
        mul(jaw_dy, 0.018),
        mul(square(jaw_dy), -0.48)
    )
)

jaw_axis = add(jaw_axis, mul(sub(mottle, 0.5), 0.0018))

jaw_z = sub(Z, jaw_axis)

jaw_length = mul(jaw_dy, 1.0 / 0.0615)

jaw_width = add(
    0.0093,
    mul(0.0096, transition(Y, 0.128, 0.211))
)

jaw_height_coord = scalar(
    'DIVIDE', jaw_z, jaw_width
)

jaw_distance = add(
    square(jaw_length),
    square(jaw_height_coord)
)

jaw_distance = add(
    jaw_distance,
    mul(sub(medium, 0.5), 0.055)
)

jaw_soft = sub(1.0, transition(jaw_distance, 0.31, 1.12))

jaw_roll = sub(
    1.0, transition(jaw_distance, 0.64, 1.32)
)

jaw_base_mask = mul(
    head_mask, transition(Y, 0.077, 0.136)
)

jaw_base_mask = mul(
    jaw_base_mask, transition(abs_x, 0.035, 0.066)
)

jaw_soft = mul(jaw_soft, jaw_base_mask)
jaw_roll = mul(jaw_roll, jaw_base_mask)

jaw_relief = add(
    mul(jaw_soft, 0.73),
    mul(jaw_roll, 0.27)
)

jaw_relief = mul(
    jaw_relief, add(0.89, mul(medium, 0.22))
)

jaw_surface_tone = add(
    1.0,
    mul(
        jaw_soft,
        add(0.043, mul(sub(brush, 0.5), 0.095))
    )
)

body_color = mix(
    body_color, gray(jaw_surface_tone),
    1.0, 9, 'MULTIPLY',
    "Subtle maxillary bone beneath silver skin"
)

# The broad preopercular plate curves from behind the orbit
# down and forward into the softer cheek and throat.

cheek_curve_z = mul(add(Z, 0.032), 1.0 / 0.142)

cheek_center = sub(
    0.352,
    mul(square(cheek_curve_z), 0.072)
)

cheek_center = sub(
    cheek_center, mul(cheek_curve_z, 0.022)
)

cheek_center = add(
    cheek_center, mul(sub(broad, 0.5), 0.0075)
)

cheek_center = add(
    cheek_center, mul(sub(mottle, 0.5), 0.0017)
)

cheek_signed = sub(Y, cheek_center)

cheek_limit = mul(
    interval(latitude, -0.694, 0.253, 0.143),
    transition(abs_x, 0.048, 0.098)
)

cheek_limit = mul(cheek_limit, head_mask)
cheek_limit = mul(cheek_limit, transition(Y, 0.209, 0.269))

cheek_crease = mul(
    sub(1.0, transition(
        absolute(cheek_signed), 0.0016, 0.0138
    )),
    cheek_limit
)

cheek_roll = mul(
    sub(1.0, transition(
        absolute(add(cheek_signed, 0.0155)), 0.0038, 0.032
    )),
    cheek_limit
)

cheek_plate = mul(
    sub(1.0, transition(cheek_signed, -0.022, 0.0035)),
    cheek_limit
)

cheek_relief = add(
    mul(cheek_plate, 0.38),
    sub(
        mul(cheek_roll, 0.45),
        mul(cheek_crease, 0.39)
    )
)

cheek_relief = mul(
    cheek_relief, add(0.77, mul(medium, 0.41))
)

bone_tone = add(
    1.0,
    add(
        mul(cheek_roll, 0.044),
        mul(cheek_crease, -0.031)
    )
)

body_color = mix(
    body_color, gray(bone_tone),
    1.0, 9, 'MULTIPLY',
    "Soft tonal change over the preopercle"
)

pore_coord = vector_math(
    'MULTIPLY', flow_position, (1.05, 1.0, 1.18)
)

pore_distance = voronoi(
    pore_coord, 94.0, 1.0,
    "Scattered sensory pores in the head skin"
)

pores = sub(
    1.0, transition(pore_distance, 0.046, 0.169)
)

pores = mul(
    pores, transition(wet, 0.402, 0.646)
)

pores = mul(
    pores, mul(head_mask, interval(latitude, -0.743, 0.386, 0.118))
)

pores = mul(
    pores, transition(Y, 0.069, 0.151)
)

pores = mul(
    pores, add(0.62, mul(cheek_field, 0.54))
)

body_color = mix(
    body_color, (0.085, 0.118, 0.124),
    mul(pores, 0.161), 9,
    label="Faint irregular sensory pores"
)


# Flush nasal depressions in colour and normal only.

nostril_warp_y = add(Y, mul(sub(wet, 0.5), 0.00048))
nostril_warp_z = add(Z, mul(sub(fine, 0.5), 0.00031))

nostril_a = ellipse_mask(
    nostril_warp_y, nostril_warp_z,
    0.125, 0.0278, 0.0040, 0.00215, 0.30, 0.11
)

nostril_b = ellipse_mask(
    nostril_warp_y, nostril_warp_z,
    0.159, 0.0395, 0.00533, 0.00268, 0.22, 0.12
)

nasal = mul(
    maximum(nostril_a, nostril_b),
    transition(abs_x, 0.032, 0.054)
)

nasal_shoulder = maximum(
    ellipse_mask(
        nostril_warp_y, nostril_warp_z,
        0.125, 0.0278, 0.0060, 0.00365, 0.30, 0.055
    ),
    ellipse_mask(
        nostril_warp_y, nostril_warp_z,
        0.159, 0.0395, 0.0073, 0.0041, 0.22, 0.055
    )
)

nasal_shoulder = mul(
    nasal_shoulder, transition(abs_x, 0.032, 0.054)
)

body_color = mix(
    body_color, (0.035, 0.052, 0.060),
    mul(nasal_shoulder, 0.31), 10,
    label="Soft nasal depressions"
)

body_color = mix(
    body_color, (0.0045, 0.0080, 0.0100),
    mul(nasal, 0.91), 10,
    label="Dark interior of shallow nares"
)


# The lip shadow fades before the rounded end of the jaw plate.

jaw_tissue = mul(
    jaw_plate,
    add(0.73, mul(brush, 0.42))
)

jaw_hue = mix(
    (0.116, 0.151, 0.163),
    (0.251, 0.275, 0.268),
    transition(pearl, 0.318, 0.638), 8
)

body_color = mix(
    body_color, jaw_hue,
    mul(jaw_tissue, 0.225), 10,
    label="Silver-grey upper jaw tissue"
)

lip_end = sub(1.0, transition(Y, 0.168, 0.216))

lip_shadow = mul(
    sat(compression),
    add(0.87, mul(mottle, 0.24))
)

lip_shadow = mul(
    lip_shadow, add(0.21, mul(lip_end, 0.79))
)

lip_tissue = transition(compression, 0.025, 0.338)
lip_tissue = mul(lip_tissue, sub(1.0, mul(lip_shadow, 0.4)))
lip_tissue = mul(lip_tissue, lip_end)

body_color = mix(
    body_color, (0.070, 0.084, 0.085),
    mul(lip_tissue, 0.32), 10,
    label="Compressed grey lip tissue"
)

body_color = mix(
    body_color, (0.012, 0.016, 0.017),
    mul(lip_shadow, 0.952), 10,
    label="Occlusion within the closed jaw fold"
)

jaw_wear = mul(
    ellipse_mask(
        Y, Z, 0.101, -0.016,
        0.088, 0.0082, -0.038, 0.095
    ),
    transition(medium, 0.346, 0.647)
)

jaw_wear = mul(jaw_wear, sub(1.0, lip_shadow))

body_color = mix(
    body_color, (0.208, 0.224, 0.211),
    mul(jaw_wear, 0.138), 10,
    label="Fine jaw rub"
)


# Shallow diffuse recess beneath the pectoral fin.

groove_wide = ellipse_mask(
    Y, Z, 0.639, 0.003,
    0.177, 0.059, 0.197, 0.115
)

groove_inner = ellipse_mask(
    Y, Z, 0.624, -0.002,
    0.136, 0.032, 0.197, 0.18
)

groove = mul(
    add(mul(groove_wide, 0.67), mul(groove_inner, 0.33)),
    transition(abs_x, 0.110, 0.147)
)

groove = mul(groove, transition(Y, 0.472, 0.542))

body_color = mix(
    body_color, (0.051, 0.082, 0.102),
    mul(groove, 0.218), 10,
    label="Soft pectoral recess"
)

scuff_z = add(Z, mul(sub(long_flow, 0.5), 0.0055))

scuff_a = mul(
    ellipse_mask(
        Y, scuff_z, 0.934, 0.119,
        0.143, 0.0076, -0.102, 0.10
    ),
    positive_side
)

scuff_b = mul(
    ellipse_mask(
        Y, scuff_z, 0.669, 0.066,
        0.096, 0.0064, 0.061, 0.12
    ),
    negative_side
)

scuff_c = mul(
    ellipse_mask(
        Y, scuff_z, 1.195, 0.031,
        0.103, 0.0071, -0.129, 0.09
    ),
    negative_side
)

scuff_d = mul(
    ellipse_mask(
        Y, scuff_z, 0.401, -0.042,
        0.081, 0.0061, -0.187, 0.09
    ),
    positive_side
)

scuffs = maximum(
    maximum(scuff_a, scuff_b),
    maximum(scuff_c, scuff_d)
)

scuffs = mul(scuffs, add(0.43, mul(long_flow, 0.57)))

body_color = mix(
    body_color, (0.129, 0.163, 0.184),
    mul(scuffs, 0.143), 10,
    label="Soft lengthwise slime rubs"
)

crease_coord = vector_math(
    'MULTIPLY', marked, (1.09, 2.22, 0.39)
)

crease_field = noise(
    crease_coord, 16.9, 1.81, 0.54, 0.38,
    "Soft abdominal folds"
)

crease_mask = mul(
    transition(crease_field, 0.605, 0.742),
    interval(latitude, -0.941, -0.393, 0.119)
)

crease_mask = mul(crease_mask, interval(Y, 0.428, 1.288, 0.121))
crease_mask = mul(crease_mask, transition(broad, 0.407, 0.662))

body_color = mix(
    body_color, (0.215, 0.263, 0.276),
    mul(crease_mask, 0.117), 10,
    label="Shallow silver abdominal creases"
)


# Continuous analytic fin-ray directions.

ray_active = transition(ray_kind, 0.01, 0.80)
finlet_mask = interval(ray_kind, 1.94, 2.06, 0.31)
pectoral_mask = interval(ray_kind, 2.94, 3.06, 0.31)
sickle_mask = interval(ray_kind, 3.94, 4.06, 0.31)
anal_mask = interval(ray_kind, 4.94, 5.06, 0.31)

curved_fin = maximum(
    pectoral_mask, maximum(sickle_mask, anal_mask)
)

pect_dy = sub(Y, 0.500)

pect_axis = add(
    0.032,
    sub(mul(pect_dy, 0.120), mul(square(pect_dy), 0.120))
)

pect_angle = scalar(
    'ARCTAN2',
    sub(pect_axis, Z),
    maximum(0.008, sub(Y, 0.480))
)

pect_phase = mul(pect_angle, 14.96)
pect_phase = add(
    pect_phase,
    mul(square(sub(Y, 0.633)), 7.6)
)


def sickle_phase(start, base_depth, slope, scale):
    dy = sub(Y, start)

    h = mul(
        add(sub(abs_z, base_depth), mul(dy, slope)),
        1.0 / scale
    )

    h = maximum(0.0, h)

    h2 = square(h)
    h4 = square(h2)

    sweep = add(
        mul(h, 0.650),
        add(mul(h2, 1.40), mul(h4, 15.0))
    )

    return mul(sub(dy, sweep), 85.5)


dorsal_phase = sickle_phase(
    station(13), depth(station(13)), 0.260, 1.0
)

anal_phase = sickle_phase(
    station(15), depth(station(15)), 0.324, 0.87
)

continuous_phase = blend(ray_u, pect_phase, pectoral_mask)
continuous_phase = blend(continuous_phase, dorsal_phase, sickle_mask)
continuous_phase = blend(continuous_phase, anal_phase, anal_mask)

ray_wander = add(
    mul(sub(medium, 0.5), 0.48),
    mul(sub(wet, 0.5), 0.148)
)

phase = add(mul(continuous_phase, TAU), ray_wander)

ray_peak = maximum(
    0.0, add(0.5, mul(0.5, scalar('COSINE', phase)))
)

ray_power = add(5.20, mul(mottle, 3.65))

ridge = scalar('POWER', ray_peak, ray_power)
ridge = mul(ridge, ray_active)
ridge = mul(ridge, add(0.08, mul(0.92, ray_v)))
ridge = mul(ridge, add(0.43, mul(mottle, 0.92)))

fine_ray_phase = add(
    mul(continuous_phase, TAU * 2.0),
    mul(sub(medium, 0.5), 0.78)
)

fine_ray = maximum(0.0, scalar('COSINE', fine_ray_phase))

fine_ray = mul(
    scalar('POWER', fine_ray, 6.6),
    mul(ray_active, ray_v)
)

fine_ray = mul(fine_ray, transition(pearl, 0.341, 0.647))

tail_region = mul(
    tail_fade, transition(Y, 1.636, 1.704)
)

tail_ray_fade = blend(
    1.0,
    transition(Y, 1.679, 1.732),
    tail_region
)

ridge = mul(ridge, tail_ray_fade)
fine_ray = mul(fine_ray, tail_ray_fade)

ray_strength = blend(0.448, 0.301, curved_fin)
ray_strength = blend(ray_strength, 0.240, finlet_mask)

membrane_variation = add(
    0.783,
    add(mul(medium, 0.346), mul(ridge, ray_strength))
)

membrane_variation = add(
    membrane_variation, mul(sub(long_flow, 0.5), 0.203)
)

membrane_variation = add(
    membrane_variation, mul(fine_ray, 0.105)
)

fin_color = mix(
    pigment, gray(membrane_variation),
    1.0, 8, 'MULTIPLY',
    "Fine gently curved fin rays"
)

membrane_light = mul(
    mul(ray_active, ray_v), sub(1.0, sat(ridge))
)

membrane_light = mul(
    membrane_light, sub(1.0, finlet_mask)
)

fin_color = mix(
    fin_color, (0.098, 0.127, 0.136),
    mul(membrane_light, 0.062), 8,
    label="Thin wet fin membrane"
)

web_edge = minimum(web_v, sub(1.0, web_v))

margin_width = add(
    0.098, mul(sub(wet, 0.5), 0.081)
)

margin = sub(1.0, transition(web_edge, 0.004, margin_width))

margin = maximum(margin, transition(web_t, 0.938, 0.997))
margin = mul(margin, ray_active)
margin = mul(margin, ray_v)
margin = mul(margin, sub(1.0, finlet_mask))
margin = mul(margin, add(0.23, mul(mottle, 0.94)))
margin = mul(margin, tail_ray_fade)

fin_color = mix(
    fin_color, (0.137, 0.158, 0.158),
    mul(margin, 0.224), 9,
    label="Paler irregular worn membrane edges"
)

finlet_width = add(
    0.179, mul(sub(medium, 0.5), 0.076)
)

edge_side = sub(
    1.0, transition(web_edge, 0.008, finlet_width)
)

edge_tip = transition(web_t, 0.815, 0.990)
edge_front = sub(1.0, transition(web_t, 0.010, 0.154))

finlet_edge = mul(
    finlet_mask,
    maximum(maximum(edge_side, edge_tip), edge_front)
)

finlet_edge = mul(finlet_edge, web_kind)

finlet_hue = mix(
    (0.109, 0.087, 0.033),
    (0.184, 0.145, 0.038),
    transition(mottle, 0.304, 0.674), 8
)

fin_color = mix(
    fin_color, finlet_hue,
    mul(finlet_mask, 0.34), 9,
    label="Muted ochre finlet membrane"
)

fin_color = mix(
    fin_color, (0.017, 0.022, 0.022),
    mul(finlet_edge, 0.912), 9,
    label="Feathered charcoal finlet margin"
)

root_shadow = mul(
    finlet_mask,
    sub(1.0, transition(ray_v, 0.015, 0.48))
)

fin_color = mix(
    fin_color, (0.040, 0.042, 0.029),
    mul(root_shadow, 0.61), 9,
    label="Embedded finlet roots"
)

surface_color = mix(fin_color, body_color, skin, 11)

keel_blend = mul(
    keel_weight, transition(Y, 1.400, 1.543)
)

peduncle_hue = mix(
    (0.013, 0.024, 0.033),
    (0.022, 0.034, 0.043),
    transition(long_flow, 0.32, 0.69), 9
)

surface_color = mix(
    surface_color, peduncle_hue,
    mul(keel_blend, 0.38), 11,
    label="Continuous pigmented caudal keel"
)


# A large blue-black pupil and a narrow, softly mottled silver
# iris beneath one continuous glossy corneal surface.

eye_xy = combine(eye_u, eye_v, 0.0)

radius = vector_math('LENGTH', eye_xy, column=4)
eye_direction = vector_math('NORMALIZE', eye_xy, column=4)

iris_offset = combine(mul(X, 8.0), 0.0, 0.0)
iris_position = vector_math('ADD', eye_xy, iris_offset)

iris_mottle = noise(
    iris_position, 4.25, 2.55, 0.56, 0.34,
    "Soft silver iris pigmentation", 5
)

iris_fibres = noise(
    eye_direction, 13.7, 2.10, 0.54, 0.29,
    "Underlying iris fibres", 5
)

eye_boundary = add(
    radius,
    mul(sub(iris_mottle, 0.5), 0.028)
)

orbital_present = transition(eye_present, 0.934, 0.995)

eye_mask = mul(
    orbital_present,
    sub(1.0, transition(eye_boundary, 0.889, 1.092))
)

clear_cornea = mul(
    orbital_present,
    sub(1.0, transition(eye_boundary, 0.906, 1.025))
)

pupil_u = mul(
    add(eye_u, mul(eye_v, 0.012)),
    add(1.0, mul(eye_v, 0.046))
)

pupil_v = mul(add(eye_v, 0.012), 0.994)

pupil_radius = vector_math(
    'LENGTH', combine(pupil_u, pupil_v, 0.0), column=4
)

pupil_radius = add(
    pupil_radius, mul(sub(iris_mottle, 0.5), 0.019)
)

# The pupil takes just over half the width of the eye.
iris_fraction = transition(pupil_radius, 0.590, 0.640)

# Broad uneven clouds of darker pigment, different on each eye.
iris_cloud = noise(
    iris_position, 1.55, 2.90, 0.60, 0.55,
    "Broad cloudy iris pigment", 5
)

iris_upper_shadow = transition(
    add(eye_v, mul(sub(iris_cloud, 0.5), 2.60)),
    -0.62, 0.40
)

iris_silver = mix(
    (0.185, 0.182, 0.158),
    (0.034, 0.050, 0.066),
    iris_upper_shadow, 8,
    label="Silver to pale gold iris, blue-grey towards the top"
)

iris_tone = maximum(add(
    0.98,
    add(
        mul(sub(iris_fibres, 0.5), 0.80),
        add(mul(sub(iris_mottle, 0.5), 3.10), mul(sub(iris_cloud, 0.5), 2.60))
    )
), 0.22)

iris_silver = mix(
    iris_silver, gray(iris_tone),
    1.0, 9, 'MULTIPLY',
    "Cloudy silver with fine radial streaks"
)

iris_silver = mix(
    iris_silver, (0.400, 0.350, 0.225),
    mul(
        mul(
            transition(pupil_radius, 0.628, 0.655),
            sub(1.0, transition(pupil_radius, 0.660, 0.735))
        ),
        sub(0.74, mul(iris_upper_shadow, 0.44))
    ), 9,
    label="Brighter inner margin of the iris"
)

iris_outer_fade = transition(
    add(radius, mul(sub(iris_mottle, 0.5), 0.22)),
    0.66, 0.99
)

iris_silver = mix(
    iris_silver, (0.026, 0.040, 0.050),
    mul(iris_outer_fade, 0.86), 9,
    label="Gradual iris darkening beneath the skin"
)

pupil_depth = mix(
    (0.00023, 0.00057, 0.00115),
    (0.00085, 0.00170, 0.00285),
    transition(eye_v, -0.71, 0.59), 8,
    label="Deep blue-black pupil"
)

eye_color = mix(
    pupil_depth, iris_silver,
    iris_fraction, 10,
    label="Soft optical transition from pupil to iris"
)

orbital_fold = mul(
    orbital_present,
    mul(
        transition(eye_boundary, 0.926, 1.039),
        sub(1.0, transition(eye_boundary, 1.040, 1.244))
    )
)

orbital_fold = mul(
    orbital_fold,
    add(0.62, mul(iris_mottle, 0.47))
)

surface_color = mix(
    surface_color, (0.019, 0.032, 0.039),
    mul(orbital_fold, 0.16), 11,
    label="Soft dark orbital skin fold"
)

final_color = mix(
    surface_color, eye_color, eye_mask, 12,
    label="Flush wet cornea"
)


# The shoulder scales are approximately 2 to 3 mm across.
# Rounded low-contrast scale crowns affect the water film mostly
# through roughness, with very little geometric normal variation.

corselet_end = add(
    0.754,
    mul(0.107, sub(1.0, absolute(latitude)))
)

corselet_end = add(
    corselet_end, mul(sub(broad, 0.5), 0.098)
)

corselet = mul(
    transition(Y, 0.494, 0.578),
    sub(1.0, transition(sub(Y, corselet_end), -0.135, 0.121))
)

corselet = mul(
    corselet, interval(latitude, -0.716, 0.765, 0.176)
)

corselet = mul(corselet, skin)
corselet = mul(corselet, sub(1.0, mul(groove, 0.34)))

intact = transition(
    noise(
        P, 26.1, 2.73, 0.59, 0.33,
        "Sparse rubbed areas of the corselet"
    ),
    0.289, 0.462
)

corselet = mul(corselet, intact)

scale_warp = combine(
    mul(sub(medium, 0.5), 0.00076),
    mul(sub(mottle, 0.5), 0.00054),
    mul(sub(wet, 0.5), 0.00034)
)

scale_position = vector_math('ADD', P, scale_warp)

scale_coord = vector_math(
    'MULTIPLY', scale_position, (1.02, 0.94, 1.09)
)

scale_distance = voronoi(
    scale_coord, 395.0, 0.77,
    "Fine rounded shoulder scale crowns",
    'SMOOTH_F1'
)

scale_crowns = sub(
    1.0, transition(scale_distance, 0.087, 0.534)
)

scale_grain = noise(
    scale_coord, 347.0, 1.10, 0.51, 0.07,
    "Minute variation across the embedded scales"
)

scale_pattern = add(
    mul(sub(scale_crowns, 0.49), 0.69),
    mul(sub(scale_grain, 0.5), 0.31)
)

scale_pattern = mul(
    scale_pattern,
    add(0.68, mul(mottle, 0.57))
)

scale_height = mul(corselet, scale_pattern)

tiny_skin = mul(skin, transition(Y, 0.323, 0.575))

tiny_skin = mul(
    tiny_skin, sub(1.0, transition(Y, 1.416, 1.579))
)

tiny_skin = mul(tiny_skin, add(0.37, mul(wet, 0.69)))

tiny_height = mul(
    tiny_skin, sub(scale_grain, 0.5)
)

film_coord = vector_math(
    'MULTIPLY', flow_position, (1.24, 0.167, 1.87)
)

film = noise(
    film_coord, 32.9, 2.7, 0.62, 0.33,
    "Running water and thin clear slime"
)

dull_noise = noise(
    P, 13.2, 2.85, 0.61, 0.47,
    "Uneven duller wet patches"
)

dull_patch = mul(
    transition(dull_noise, 0.473, 0.681),
    transition(medium, 0.301, 0.574)
)

wet_path = mul(
    transition(film, 0.426, 0.669),
    transition(long_flow, 0.268, 0.592)
)

wet_variation = add(
    mul(sub(wet, 0.5), 0.181),
    mul(sub(satin, 0.5), 0.128)
)

wet_variation = add(
    wet_variation, mul(sub(broad, 0.5), 0.079)
)

wet_variation = add(
    wet_variation, mul(sub(long_flow, 0.5), 0.121)
)

wet_variation = add(
    wet_variation, mul(sub(fine, 0.5), 0.103)
)

wet_variation = add(
    wet_variation, mul(dull_patch, 0.124)
)

wet_variation = sub(
    wet_variation, mul(wet_path, 0.095)
)

roughness = add(
    base_rough,
    mul(wet_variation, add(0.49, mul(skin, 0.51))), 9
)

roughness = sub(roughness, mul(scale_height, 0.045), 9)
roughness = add(roughness, mul(tiny_height, 0.012), 9)
roughness = add(roughness, mul(scuffs, mul(skin, 0.082)), 9)
roughness = add(roughness, mul(crease_mask, mul(skin, 0.039)), 9)
roughness = add(roughness, mul(pores, 0.037), 9)
roughness = add(roughness, mul(nasal, 0.059), 9)
roughness = sub(roughness, mul(ridge, 0.023), 9)
roughness = sub(roughness, mul(positive_plate, 0.017), 9)
roughness = sub(roughness, mul(jaw_plate, 0.012), 9)
roughness = sub(roughness, mul(cheek_field, 0.012), 9)
roughness = sub(roughness, mul(jaw_soft, 0.009), 9)

roughness = blend(
    roughness,
    add(0.224, mul(sub(long_flow, 0.5), 0.046)),
    mul(keel_blend, 0.62), 10
)

tail_edge = mul(
    tail_region,
    transition(web_v, 0.685, 0.978)
)

tail_smoothness = mul(
    tail_region,
    add(0.27, mul(tail_edge, 0.54))
)

roughness = blend(
    roughness,
    add(
        0.218,
        add(
            mul(sub(long_flow, 0.5), 0.052),
            mul(sub(medium, 0.5), 0.035)
        )
    ),
    tail_smoothness, 10
)

roughness = minimum(
    maximum(roughness, 0.083, 10), 0.398, 10
)

eye_roughness = add(
    0.028,
    mul(
        transition(radius, 0.791, 1.022),
        0.026
    )
)

roughness = blend(
    roughness, eye_roughness, clear_cornea, 11
)

silver = mul(
    interval(latitude, -0.875, 0.262, 0.201), skin
)

metallic = mul(
    silver, add(0.044, mul(broad, 0.066)), 10
)

steel_metallic = mul(
    mul(steel_zone, skin),
    mul(long_flow, 0.028)
)

metallic = add(metallic, steel_metallic, 10)
metallic = add(metallic, mul(cheek_field, 0.019), 10)
metallic = mul(metallic, sub(1.0, clear_cornea), 10)
metallic = minimum(metallic, 0.143, 10)


# Broad relief of the bones and softer tissues is evaluated
# independently of fine skin grain and the water film.

facial_relief = add(
    mul(jaw_relief, 0.76),
    mul(cheek_relief, 0.98)
)

facial_relief = mul(facial_relief, skin)

facial_relief = sub(
    facial_relief, mul(groove, mul(skin, 0.29))
)

facial_relief = sub(
    facial_relief, mul(nasal_shoulder, 0.31)
)

facial_relief = sub(
    facial_relief, mul(nasal, 0.79)
)

facial_relief = sub(
    facial_relief, mul(lip_shadow, 0.089)
)

facial_relief = sub(
    facial_relief, mul(negative_plate, 0.058)
)

facial_relief = mul(
    facial_relief, sub(1.0, eye_mask)
)

bone_bump = node(
    "ShaderNodeBump",
    "Rounded maxilla and preopercular bone under intact skin",
    11
)

bone_bump.inputs["Strength"].default_value = 0.72
bone_bump.inputs["Distance"].default_value = 0.00125

put(bone_bump.inputs["Height"], facial_relief)


# Fine water-film relief, subdued shoulder scales and fin rays.

micrograin = mul(sub(fine, 0.5), 0.121)
micrograin = add(micrograin, mul(sub(micro, 0.5), 0.039))

slime_relief = mul(sub(film, 0.5), 0.158)
satin_relief = mul(sub(satin, 0.5), 0.107)

relief = add(micrograin, slime_relief, 9)
relief = add(relief, mul(satin_relief, skin), 9)

relief = add(relief, mul(scale_height, 0.020), 9)
relief = add(relief, mul(tiny_height, 0.009), 9)

ray_relief = blend(0.684, 0.502, curved_fin)
ray_relief = blend(ray_relief, 0.328, finlet_mask)

relief = add(relief, mul(ridge, ray_relief), 9)
relief = add(relief, mul(fine_ray, 0.105), 9)

relief = sub(relief, mul(scuffs, mul(skin, 0.143)), 9)
relief = sub(relief, mul(line_mask, mul(skin, 0.071)), 9)
relief = sub(relief, mul(crease_mask, mul(skin, 0.166)), 9)

relief = add(
    relief,
    mul(mul(sub(brush, 0.5), cheek_field), 0.174), 9
)

relief = sub(relief, mul(pores, 0.308), 9)

relief = mul(
    relief, sub(1.0, mul(keel_blend, 0.61)), 10
)

relief = mul(
    relief,
    sub(
        1.0,
        mul(
            tail_region,
            add(0.23, mul(tail_edge, 0.57))
        )
    ),
    10
)

relief = mul(relief, sub(1.0, clear_cornea), 10)

bump = node(
    "ShaderNodeBump",
    "Wet skin, fine pores and delicate fin rays",
    12
)

bump.inputs["Strength"].default_value = 0.51
bump.inputs["Distance"].default_value = 0.00047

put(bump.inputs["Height"], relief)
put(bump.inputs["Normal"], bone_bump.outputs["Normal"])

bsdf = node(
    "ShaderNodeBsdfPrincipled", "Fresh Atlantic bluefin", 14
)

put(bsdf.inputs["Base Color"], final_color)
put(bsdf.inputs["Metallic"], metallic)
put(bsdf.inputs["Roughness"], roughness)
put(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Bluefin", 16)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

mesh.materials.append(mat)

for polygon in mesh.polygons:
    polygon.material_index = 0
    polygon.use_smooth = True

mesh.update()
mesh.calc_loop_triangles()

obj["triangle_count"] = len(mesh.loop_triangles)

assert len(mesh.loop_triangles) <= LIMIT
assert len(mesh.materials) == 1

assert abs(min(v.co.y for v in mesh.vertices)) < 0.000001
assert abs(max(v.co.y for v in mesh.vertices) - 1.900) < 0.000001

assert mesh.attributes.get("detail") is not None
assert mesh.attributes["detail"].domain == 'FACE'
assert len(mesh.uv_layers) == 0

assert abs(dimensions(0.660)[1] * 2.0 - 0.530) < 0.000001
assert abs(dimensions(0.660)[0] * 2.0 - 0.372) < 0.000001

assert abs(obj.location.x) < 0.000001
assert abs(obj.location.y) < 0.000001
assert abs(obj.location.z) < 0.000001
