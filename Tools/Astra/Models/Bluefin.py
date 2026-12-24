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

START = 0.520
STEP = 0.035
LIMIT = 8000


def station(i):
    return round(START + STEP * i, 7)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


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


PROFILE = [
    (0.000, 0.0000, 0.0000,  0.0000),
    (0.010, 0.0170, 0.0190, -0.0100),
    (0.023, 0.0280, 0.0340, -0.0130),
    (0.046, 0.0410, 0.0515, -0.0170),
    (0.075, 0.0530, 0.0690, -0.0210),
    (0.108, 0.0640, 0.0870, -0.0260),
    (0.143, 0.0740, 0.1030, -0.0310),
    (0.177, 0.0820, 0.1170, -0.0340),
    (0.205, 0.0890, 0.1280, -0.0330),
    (0.234, 0.0965, 0.1390, -0.0290),
    (0.270, 0.1055, 0.1520, -0.0230),
    (0.312, 0.1160, 0.1660, -0.0160),
    (0.358, 0.1270, 0.1800, -0.0100),
    (0.410, 0.1380, 0.1950, -0.0050),
    (0.465, 0.1480, 0.2090, -0.0020),
    (0.520, 0.1570, 0.2210,  0.0000),
    (0.590, 0.1660, 0.2330,  0.0000),
    (0.660, 0.1730, 0.2420,  0.0000),
    (0.730, 0.1780, 0.2480,  0.0000),
    (0.800, 0.1800, 0.2500,  0.0000),
    (0.870, 0.1790, 0.2490,  0.0000),
    (0.940, 0.1755, 0.2435,  0.0000),
    (1.010, 0.1680, 0.2330,  0.0000),
    (1.080, 0.1570, 0.2180,  0.0000),
    (1.150, 0.1420, 0.1970,  0.0000),
    (1.220, 0.1230, 0.1700,  0.0000),
    (1.290, 0.1020, 0.1410,  0.0000),
    (1.360, 0.0780, 0.1090,  0.0000),
    (1.430, 0.0540, 0.0760,  0.0000),
    (1.465, 0.0430, 0.0600,  0.0000),
    (1.500, 0.0340, 0.0470,  0.0000),
    (1.535, 0.0270, 0.0370,  0.0000),
    (1.570, 0.0230, 0.0330,  0.0000),
    (1.605, 0.0215, 0.0430,  0.0000),
    (1.640, 0.0180, 0.0780,  0.0000),
    (1.675, 0.0140, 0.1220,  0.0000),
]


def dimensions(y):
    return interpolate(PROFILE, y)


def depth(y):
    return dimensions(y)[1]


def section(y, angle, lift=0.0):
    w, h, c = dimensions(y)
    s = sin(angle)
    ca = cos(angle)
    z = h * s + c * ca * ca
    return V(((w + lift) * ca, y, z + lift * s))


def shell_x(y, z):
    w, h, c = dimensions(y)
    if h < 0.00001:
        return 0.0
    z = clamp(z, -h, h)
    previous = section(y, -PI * 0.5)
    for j in range(1, 11):
        current = section(y, -PI * 0.5 + PI * j / 10.0)
        if previous.z <= z <= current.z:
            t = clamp((z - previous.z) /
                      max(0.0000001, current.z - previous.z))
            return lerp(previous.x, current.x, t)
        previous = current
    return 0.0


SKIN = (0.180, 0.260, 0.320)
LIP = (0.036, 0.040, 0.043)
MOUTH = (0.061, 0.033, 0.037)
THROAT = (0.006, 0.0035, 0.005)
TONGUE = (0.113, 0.061, 0.065)
TOOTH = (0.330, 0.313, 0.246)
GILL = (0.006, 0.011, 0.014)
SOCKET = (0.010, 0.019, 0.022)
DORSAL = (0.033, 0.064, 0.092)
SICKLE = (0.132, 0.065, 0.038)
ANAL = (0.151, 0.078, 0.043)
PECTORAL = (0.031, 0.060, 0.078)
PELVIC = (0.085, 0.117, 0.128)
FINLET = (0.237, 0.164, 0.035)
TAIL = (0.012, 0.027, 0.046)
KEEL = (0.015, 0.035, 0.052)

verts = []
faces = []
details = []
pigments = []
surface_data = []
ray_data = []
lens_data = []
anatomy_data = []
web_data = []
seams = set()
sharp = set()
head_triangles = []


def reset_geometry():
    for collection in (
        verts, faces, details, pigments, surface_data,
        ray_data, lens_data, anatomy_data, web_data,
        head_triangles
    ):
        collection.clear()
    seams.clear()
    sharp.clear()


def vertex(p, color=SKIN, skin=0.0, latitude=None, rough=0.18,
           ray=(0.0, 0.0, 0.0), lens=(0.0, 0.0, 0.0),
           anatomy=(0.0, 0.0, 0.0), web=(0.0, 0.0, 0.0)):
    p = V(p)
    if latitude is None:
        latitude = p.z / max(0.014, depth(p.y))
    index = len(verts)
    verts.append(tuple(p))
    pigments.append(tuple(color))
    surface_data.append((skin, latitude, rough))
    ray_data.append(tuple(ray))
    lens_data.append(tuple(lens))
    anatomy_data.append(tuple(anatomy))
    web_data.append(tuple(web))
    return index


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


def seam_loop(ring):
    for a, b in zip(ring, ring[1:] + ring[:1]):
        seam(a, b)


def connect(a, b, detail=1.0, closed=True):
    assert len(a) == len(b)
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), detail)


def fan(center, loop, detail=1.0, closed=True):
    for i in range(len(loop) if closed else len(loop) - 1):
        face((center, loop[i], loop[(i + 1) % len(loop)]), detail)


def mark_meridians(a, b):
    seam(a[len(a) // 4], b[len(b) // 4])
    seam(a[3 * len(a) // 4], b[3 * len(b) // 4])


def triangle_count():
    return sum(len(f) - 2 for f in faces)


def remember_head(first_face):
    for f in faces[first_face:]:
        for i in range(1, len(f) - 1):
            a, b, c = [verts[k] for k in (f[0], f[i], f[i + 1])]
            if max(a[0], b[0], c[0]) <= 0.0:
                continue
            if min(a[1], b[1], c[1]) > 0.325:
                continue
            head_triangles.append((a, b, c))


def head_x(y, z):
    best = -1.0
    for a, b, c in head_triangles:
        if y < min(a[1], b[1], c[1]) - 0.000001:
            continue
        if y > max(a[1], b[1], c[1]) + 0.000001:
            continue
        if z < min(a[2], b[2], c[2]) - 0.000001:
            continue
        if z > max(a[2], b[2], c[2]) + 0.000001:
            continue
        d = ((b[2] - c[2]) * (a[1] - c[1]) +
             (c[1] - b[1]) * (a[2] - c[2]))
        if abs(d) < 0.0000000001:
            continue
        r = ((b[2] - c[2]) * (y - c[1]) +
             (c[1] - b[1]) * (z - c[2])) / d
        s = ((c[2] - a[2]) * (y - c[1]) +
             (a[1] - c[1]) * (z - c[2])) / d
        t = 1.0 - r - s
        if min(r, s, t) >= -0.00001:
            best = max(best, r * a[0] + s * b[0] + t * c[0])
    return best if best >= 0.0 else shell_x(y, z)


def ellipsoid(center, axes, radii, color, rough,
              slices=10, bands=4, detail=1.5):
    center = V(center)
    ax, ay, az = [V(a).normalized() for a in axes]
    rx, ry, rz = radii
    pole = vertex(center - az * rz, color, rough=rough)
    previous = None
    for j in range(1, bands):
        angle = -PI * 0.5 + PI * j / bands
        ring = []
        for k in range(slices):
            a = TAU * k / slices
            p = center + ax * (rx * cos(a) * cos(angle))
            p += ay * (ry * sin(a) * cos(angle))
            p += az * (rz * sin(angle))
            ring.append(vertex(p, color, rough=rough))
        if previous is None:
            fan(pole, ring, detail)
            seam(pole, ring[0])
        else:
            connect(previous, ring, detail)
            seam(previous[0], ring[0])
        previous = ring
    pole = vertex(center + az * rz, color, rough=rough)
    fan(pole, previous, detail)
    seam(pole, previous[0])


def local_index(tick):
    if tick <= 10:
        return tick
    if tick <= 30:
        return 20 - tick
    return tick - 40


def bridge_head_rings(coarse, fine, ticks, detail):
    lookup = dict(zip(ticks, fine))
    for j in range(20):
        k = (j + 1) % 20
        a = 2 * j
        b = (a + 2) % 40
        mid = (a + 1) % 40
        if mid in lookup:
            face((coarse[j], lookup[a], lookup[mid]), detail)
            face((coarse[j], lookup[mid], coarse[k]), detail)
            face((coarse[k], lookup[mid], lookup[b]), detail)
        else:
            face((coarse[j], lookup[a], lookup[b], coarse[k]), detail)
    seam(coarse[5], lookup[10])
    seam(coarse[15], lookup[30])


def make_opercula(hinge):
    previous = hinge
    for y in (0.233, 0.265):
        loop = [
            vertex(section(y, TAU * j / 20), SKIN, 1.0, rough=0.169)
            for j in range(20)
        ]
        connect(previous, loop, 1.95)
        mark_meridians(previous, loop)
        previous = loop

    # Additional meridians live only on the lateral cheeks.
    # The dorsal and ventral meridians have no folded edge.
    ticks = [
        t for t in range(40)
        if t % 2 == 0 or -8 < local_index(t) < 4
    ]

    edge_curve = [
        (-10, 0.385),
        (-8, 0.350),
        (-7, 0.399),
        (-6, 0.438),
        (-5, 0.466),
        (-4, 0.486),
        (-3, 0.499),
        (-2, 0.504),
        (-1, 0.501),
        (0, 0.490),
        (1, 0.466),
        (2, 0.425),
        (3, 0.351),
        (4, 0.365),
        (6, 0.385),
        (8, 0.397),
        (10, 0.401),
    ]

    columns = []
    for tick in ticks:
        j = local_index(tick)
        angle = TAU * tick / 40
        rear = interpolate(edge_curve, j)[0]
        active = -8 < j < 3

        if active:
            t = (j + 8.0) / 11.0
            strength = max(0.0, sin(PI * t)) ** 0.68
        else:
            strength = 0.0

        lift = 0.0092 * strength
        col = []

        def point(y, offset=0.0, cover=0.0,
                  skin=1.0, color=SKIN, rough=0.170):
            p = section(y, angle, offset)
            return vertex(
                p, color, skin,
                p.z / max(0.01, depth(y)), rough,
                anatomy=(cover, 0.0, 0.0)
            )

        col.append(point(0.302))
        col.append(point(lerp(0.302, rear, 0.36),
                         0.17 * lift, 0.08 * strength))
        col.append(point(lerp(0.302, rear, 0.72),
                         0.48 * lift, 0.22 * strength))
        col.append(point(rear - 0.0075,
                         0.82 * lift, 0.48 * strength))
        col.append(point(rear, lift, 0.77 * strength))

        if active:
            col.append(point(
                rear + 0.0023 * strength,
                0.68 * lift, -0.20 * strength,
                1.0 - 0.58 * strength, GILL, 0.192
            ))
            col.append(point(
                rear - 0.0065 * strength,
                0.17 * lift, -0.98 * strength,
                1.0 - strength, GILL, 0.232
            ))
            col.append(point(
                rear - 0.0145 * strength,
                -0.0053 * strength, -0.86 * strength,
                1.0 - strength, GILL, 0.242
            ))
            col.append(point(
                rear + 0.0030 * strength,
                -0.0022 * strength, -0.34 * strength,
                1.0 - 0.25 * strength, GILL, 0.191
            ))
        else:
            col.extend([col[-1]] * 4)

        col.append(point(lerp(rear, 0.520, 0.58)))
        columns.append(col)

    front = [c[0] for c in columns]
    bridge_head_rings(previous, front, ticks, 1.85)

    for i, col in enumerate(columns):
        nxt = columns[(i + 1) % len(columns)]
        for row in range(len(col) - 1):
            face((col[row], nxt[row], nxt[row + 1], col[row + 1]),
                 1.75 if row < 5 else 1.48)

        if col[4] != col[5] or nxt[4] != nxt[5]:
            crease(col[5], nxt[5])
            seam(col[5], nxt[5])
            seam(col[8], nxt[8])

        if ticks[i] in (10, 30):
            for a, b in zip(col, col[1:]):
                seam(a, b)

    rear_loop = [
        vertex(section(0.520, TAU * j / 20), SKIN, 1.0, rough=0.174)
        for j in range(20)
    ]
    bridge_head_rings(rear_loop, [c[-1] for c in columns], ticks, 1.38)
    return rear_loop


def make_head():
    start_faces = len(faces)

    upper_tip = vertex(
        (0.0, 0.0, 0.0), LIP, 0.08, 0.0, 0.143,
        anatomy=(0.0, 0.0, 1.0)
    )
    lower_tip = vertex(
        (0.0, 0.0085, -0.0215), LIP, 0.12, -0.73, 0.153,
        anatomy=(0.0, 0.0, 1.0)
    )

    jaw_sections = [
        (0.010,  0.0006, -0.0215),
        (0.023,  0.0014, -0.0231),
        (0.046,  0.0008, -0.0250),
        (0.075, -0.0019, -0.0273),
        (0.108, -0.0070, -0.0314),
        (0.143, -0.0160, -0.0375),
        (0.177, -0.0305, -0.0414),
    ]
    uppers = []
    lowers = []

    for y, top_lip, bottom_lip in jaw_sections:
        w, h, c = dimensions(y)
        up = []
        low = []

        for j in range(11):
            a = PI * j / 10.0
            s = sin(a)
            z1 = top_lip + (h - top_lip) * s
            z2 = bottom_lip - (max(h, 0.032) + bottom_lip) * s
            x = w * cos(a)
            lower_y = y + 0.0065 * (1.0 - smooth(y / 0.12))
            lower_x = x * lerp(0.79, 0.997, smooth(y / 0.175))
            border = j in (0, 10)

            up.append(vertex(
                (x, y, z1), SKIN, 1.0,
                z1 / max(0.025, h), 0.159,
                anatomy=(0.0, 0.0, 1.0 if border else 0.0)
            ))
            low.append(vertex(
                (lower_x, lower_y, z2), SKIN, 1.0,
                z2 / max(0.032, h), 0.169,
                anatomy=(0.0, 0.0, 1.0 if border else 0.0)
            ))

        if uppers:
            connect(uppers[-1], up, 1.95, False)
            connect(lowers[-1], low, 1.95, False)
            seam(uppers[-1][5], up[5])
            seam(lowers[-1][5], low[5])
        else:
            fan(upper_tip, up, 2.0, False)
            fan(lower_tip, low, 2.0, False)
            seam(upper_tip, up[5])
            seam(lower_tip, low[5])

        uppers.append(up)
        lowers.append(low)

    hinge = []
    for j in range(20):
        p = section(0.205, TAU * j / 20)
        hinge.append(vertex(
            p, SKIN, 1.0, rough=0.171,
            anatomy=(0.0, 0.0, 0.86 if j in (0, 10) else 0.0)
        ))

    connect(uppers[-1], hinge[:11], 2.0, False)
    connect(lowers[-1], [hinge[0]] + hinge[19:9:-1], 2.0, False)
    seam(uppers[-1][5], hinge[5])
    seam(lowers[-1][5], hinge[15])

    upper = [hinge[10]] + [r[10] for r in reversed(uppers)]
    upper += [upper_tip] + [r[0] for r in uppers] + [hinge[0]]
    lower = [hinge[10]] + [r[10] for r in reversed(lowers)]
    lower += [lower_tip] + [r[0] for r in lowers] + [hinge[0]]
    lip = upper + list(reversed(lower[1:-1]))

    last_head = make_opercula(hinge)
    remember_head(start_faces)

    seam_loop(lip)
    inner = lip

    # A narrow rolled lip leads into a closed, recessed oral cavity.
    for layer in range(3):
        new = []
        for j, idx in enumerate(lip):
            x, y, z = verts[idx]
            sign = 1.0 if j < len(upper) else -1.0
            opening = max(0.0, 1.0 - (abs(x) / 0.089) ** 2)

            if layer == 0:
                p = (x * 0.978, y + 0.0023,
                     z - sign * 0.00085 * opening)
                color, rough = LIP, 0.137
            elif layer == 1:
                p = (x * 0.899, y + 0.0105,
                     z + sign * 0.0028 * opening)
                color, rough = MOUTH, 0.164
            else:
                p = (x * 0.61, 0.241,
                     -0.034 + sign * 0.0085 * opening)
                color, rough = THROAT, 0.226

            new.append(vertex(p, color, rough=rough))

        connect(inner, new, 1.72)
        seam(inner[0], new[0])
        inner = new

    pole = vertex((0.0, 0.252, -0.034), THROAT, rough=0.245)
    fan(pole, inner, 1.38)

    ellipsoid(
        (0.0, 0.106, -0.0340),
        ((1, 0, 0), (0, 1, -0.060), (0, 0.060, 1)),
        (0.0290, 0.066, 0.0089), TONGUE, 0.148, 10, 4, 1.72
    )

    for side in (-1, 1):
        for y, zu, zl in jaw_sections[2:6]:
            w = dimensions(y)[0]
            for upper_tooth in (True, False):
                sign = -1.0 if upper_tooth else 1.0
                x = side * w * (0.879 if upper_tooth else 0.807)
                z = zu + 0.0027 if upper_tooth else zl - 0.0024
                y0 = y + 0.0110
                radius = random.uniform(0.00071, 0.00097)
                length = random.uniform(0.0024, 0.00345)
                root = []
                for k in range(3):
                    a = TAU * k / 3
                    root.append(vertex(
                        (x + radius * cos(a), y0 + radius * sin(a), z),
                        TOOTH, rough=0.218
                    ))
                tip = vertex(
                    (x - side * 0.0015, y0 + 0.0015, z + sign * length),
                    TOOTH, rough=0.193
                )
                face(root, 1.2)
                fan(tip, root, 1.32)
                seam_loop(root)

    return last_head


def make_maxillae():
    # Narrow upper jaw plates overlap the curved mouth commissures.
    outline = [
        (0.086, -0.0035, 0.0010, 0.0004),
        (0.105, -0.0060, 0.0032, 0.0018),
        (0.130, -0.0119, 0.0045, 0.0028),
        (0.154, -0.0196, 0.0057, 0.0035),
        (0.176, -0.0289, 0.0077, 0.0041),
        (0.192, -0.0341, 0.0091, 0.0045),
        (0.205, -0.0349, 0.0081, 0.0037),
        (0.217, -0.0326, 0.0048, 0.0020),
        (0.224, -0.0284, 0.0010, 0.0003),
    ]

    for side in (-1, 1):
        previous = None

        for y, z, height, lift in outline:
            w = dimensions(y)[0]
            ring = []

            for k in range(6):
                a = TAU * k / 6
                zz = z + height * sin(a)
                surface = head_x(y, zz)

                if y < 0.201:
                    surface = max(surface, w * 0.989)

                thickness = 0.0019 + 0.70 * lift
                xx = surface + lift - 0.0021 + thickness * cos(a)
                skin = 0.91 if cos(a) > -0.1 else 0.53

                ring.append(vertex(
                    (side * xx, y, zz),
                    (0.074, 0.086, 0.088), skin,
                    rough=0.162,
                    anatomy=(0.0, 1.0, 0.0)
                ))

            if previous is None:
                face(ring, 1.72)
                seam_loop(ring)
            else:
                connect(previous, ring, 2.05)
                seam(previous[3], ring[3])

            previous = ring

        face(previous, 1.72)
        seam_loop(previous)


def make_body(last_head):
    previous = last_head
    seam_loop(last_head)

    for i in range(1, 34):
        y = station(i)
        ring = []

        for j in range(20):
            a = TAU * j / 20
            p = section(y, a)
            fade = smooth((y - 1.535) / 0.120)
            ring.append(vertex(
                p, TAIL, 1.0 - fade,
                p.z / max(0.01, depth(y)),
                lerp(0.172, 0.199, fade)
            ))

        connect(previous, ring)
        mark_meridians(previous, ring)

        if i in (21, 30):
            seam_loop(ring)

        previous = ring

    return previous


def make_tail(last):
    center = vertex((0.0, 1.675, 0.0), TAIL, rough=0.199)
    roots = [
        last[:11] + [center],
        [last[0]] + last[19:9:-1] + [center]
    ]

    outline = [
        (1.6830, 0.0250, 0.1320, 0.0132),
        (1.6950, 0.0540, 0.1470, 0.0124),
        (1.7100, 0.0810, 0.1650, 0.0113),
        (1.7450, 0.1320, 0.2020, 0.0090),
        (1.7800, 0.1770, 0.2310, 0.0071),
        (1.8150, 0.2165, 0.2530, 0.0054),
        (1.8500, 0.2475, 0.2680, 0.0038),
        (1.8850, 0.2710, 0.2785, 0.0019),
    ]

    seam_loop(last)

    for sign, root in zip((1, -1), roots):
        previous = root

        for y, lo, hi, thick in outline:
            ring = []
            for j in range(12):
                a = (j - 2) * TAU / 12
                t = 0.5 + 0.5 * sin(a)
                z = sign * lerp(lo, hi, t)
                x = thick * cos(a) * (0.86 + 0.26 * t)
                x += 0.0015 * sin(
                    PI * clamp((y - 1.675) / 0.225)
                ) * (2 * t - 1)

                u = (abs(z) - 0.35 * (y - 1.675)) * 94.0
                v = clamp((y - 1.660) / 0.240)
                tone = 0.66 + 0.57 * t

                ring.append(vertex(
                    (x, y, z), tuple(c * tone for c in TAIL),
                    rough=0.204, ray=(u, v, 1.0),
                    web=(t, v, 0.0)
                ))

            connect(previous, ring, 1.13)
            seam(previous[5], ring[5])
            seam(previous[11], ring[11])
            previous = ring

        tip = vertex(
            (0.0, 1.900, sign * 0.280), TAIL,
            rough=0.203, ray=(18.9, 1.0, 1.0),
            web=(0.5, 1.0, 0.0)
        )
        fan(tip, previous, 1.28)
        seam(previous[5], tip)
        seam(previous[11], tip)


def surface_frame(side, y, z):
    center = V((side * head_x(y, z), y, z))
    dy = (head_x(y + 0.008, z) - head_x(y - 0.008, z)) / 0.016
    dz = (head_x(y, z + 0.008) - head_x(y, z - 0.008)) / 0.016
    normal = V((side, -dy, -dz)).normalized()
    along = V((side * dy, 1.0, 0.0)).normalized()
    vertical = normal.cross(along).normalized() * side
    return center, normal, along, vertical


def make_eyes(segments):
    for side in (-1, 1):
        center, normal, along, vertical = surface_frame(
            side, 0.235, 0.039
        )

        profile = [
            (0.0293, -0.0033, 1.00, 0.171),
            (0.0267,  0.0010, 0.70, 0.135),
            (0.0250,  0.00145, 0.00, 0.084),
            (0.0212,  0.00275, 0.00, 0.044),
            (0.0125,  0.00390, 0.00, 0.030),
        ]

        previous = None

        for row, (radius, lift, skin, rough) in enumerate(profile):
            ring = []

            for j in range(segments):
                a = TAU * j / segments
                q = along * (radius * cos(a))
                q += vertical * (radius * sin(a))
                p = center + q + normal * lift
                shell = side * (head_x(p.y, p.z) + lift)

                if row < 2:
                    p.x = shell
                elif row == 2:
                    p.x = lerp(p.x, shell, 0.71)
                elif row == 3:
                    p.x = lerp(p.x, shell, 0.24)

                ring.append(vertex(
                    p, SOCKET, skin, rough=rough,
                    lens=(
                        cos(a) * radius / 0.025,
                        sin(a) * radius / 0.025,
                        1.0
                    )
                ))

            if previous is None:
                back = vertex(center - normal * 0.008,
                              SOCKET, rough=0.24)
                fan(back, ring, 1.48)
                seam_loop(ring)
            else:
                connect(previous, ring, 2.95)

            previous = ring

        pole = vertex(
            center + normal * 0.00435,
            (0.0003, 0.0005, 0.0007), rough=0.028,
            lens=(0.0, 0.0, 1.0)
        )
        fan(pole, previous, 3.1)


def make_nostrils():
    for side in (-1, 1):
        for y, z, ry, rz in (
            (0.128, 0.035, 0.0047, 0.0030),
            (0.164, 0.049, 0.0069, 0.0035)
        ):
            c, n, along, vertical = surface_frame(side, y, z)
            previous = None

            for r, lift, skin, color in (
                (1.33, -0.0018, 1.00, SKIN),
                (1.00,  0.00145, 0.72, SKIN),
                (0.67,  0.00092, 0.00, GILL),
            ):
                loop = []

                for k in range(8):
                    a = TAU * k / 8
                    q = along * (ry * r * cos(a))
                    q += vertical * (
                        rz * r * sin(a) + 0.19 * ry * r * cos(a)
                    )
                    p = c + q
                    p.x = side * (head_x(p.y, p.z) + lift)

                    loop.append(vertex(
                        p, color, skin, rough=0.161
                    ))

                if previous is None:
                    back = vertex(c - n * 0.0035, GILL, rough=0.22)
                    fan(back, loop, 1.34)
                    seam_loop(loop)
                else:
                    connect(previous, loop, 2.18)

                previous = loop

            hole = vertex(
                c + n * 0.00016,
                (0.002, 0.004, 0.006), rough=0.265
            )
            fan(hole, previous, 2.25)


def grid_between(a, b):
    lo, hi = min(a, b), max(a, b)
    start = math.floor((lo - START) / STEP) - 1
    end = math.ceil((hi - START) / STEP) + 1
    return [
        station(i) for i in range(start, end + 1)
        if lo + 0.0000005 < station(i) < hi - 0.0000005
    ]


def sampled_outline(control):
    control = sorted(control, key=lambda a: a[0])
    ys = [r[0] for r in control]
    for y in grid_between(ys[0], ys[-1]):
        if all(abs(y - other) > 0.000001 for other in ys):
            ys.append(y)

    return [(y,) + interpolate(control, y) for y in sorted(ys)]


def make_blade(control, position, pigment, width, kind,
               sides=8, detail=1.12):
    # Closed transverse sections keep the two membrane surfaces
    # together through every deformation station.
    rows = sampled_outline(control)
    first_y, last_y = rows[0][0], rows[-1][0]
    previous = None
    start_pole = None

    for i, (y, lo, hi, ray_lo, ray_hi) in enumerate(rows):
        t = clamp((y - first_y) / (last_y - first_y))
        pole = i == 0 or i == len(rows) - 1
        ring = []

        for k in range(1 if pole else sides):
            a = TAU * k / sides
            v = 0.5 if pole else 0.5 - 0.5 * cos(a)
            h = lerp(lo, hi, v)
            u = lerp(ray_lo, ray_hi, v)

            p, normal, root, exposure = position(y, h, t, v)
            taper = max(0.0, sin(PI * t)) ** 0.46
            thickness = width * taper
            thickness *= 0.65 + 0.56 * (1.0 - v)
            thickness *= 0.91 + 0.09 * cos(TAU * u)
            thickness *= 1.0 + 0.16 * (1.0 - exposure)

            if not pole:
                p += normal * (thickness * sin(a))

            if kind == "finlet":
                skin = 0.20 * root
                ray_kind = 2.0
                rough = 0.220
                web_kind = 1.0
            elif kind == "pectoral":
                skin = 0.12 * root
                ray_kind = 1.0
                rough = 0.192
                web_kind = 0.0
            elif kind == "pelvic":
                skin = 0.36 * root
                ray_kind = 1.0
                rough = 0.195
                web_kind = 0.0
            else:
                skin = 0.52 * root
                ray_kind = 1.0
                rough = 0.201
                web_kind = 0.0

            tone = 0.80 + 0.14 * exposure + 0.11 * v
            col = tuple(c * tone for c in pigment)

            ring.append(vertex(
                p, col, skin, rough=rough,
                ray=(u, exposure, ray_kind),
                web=(v, t, web_kind)
            ))

        if i == 0:
            start_pole = ring[0]
        elif i == 1:
            fan(start_pole, ring, detail)
            seam(start_pole, ring[0])
            seam(start_pole, ring[sides // 2])
        elif pole:
            fan(ring[0], previous, detail)
            seam(previous[0], ring[0])
            seam(previous[sides // 2], ring[0])
        else:
            connect(previous, ring, detail)
            seam(previous[0], ring[0])
            seam(previous[sides // 2], ring[sides // 2])
            crease(previous[0], ring[0])
            crease(previous[sides // 2], ring[sides // 2])

        previous = ring


def vertical_position(sign, lean, camber, root_depth):
    def position(y, h, t, v):
        z = sign * (depth(y) + h)
        emergence = smooth((h + root_depth) / (root_depth + 0.023))
        x = lean * emergence * (0.30 + 0.70 * t)
        x += camber * sin(PI * v) * sin(PI * t)
        root = 1.0 - smooth((h + 0.003) / 0.019)
        return V((x, y, z)), V((1, 0, 0)), root, emergence
    return position


def make_first_dorsal():
    heights = [
        0.0860, 0.0865, 0.0815, 0.0730,
        0.0625, 0.0520, 0.0425, 0.0330,
        0.0240, 0.0165, 0.0100, 0.0050
    ]

    control = [
        (station(1), -0.008, -0.008, 0.0, 0.0),
        (station(2), -0.008, 0.043, 0.9, 0.0)
    ]

    for i, h in enumerate(heights):
        y = station(3 + i)
        lo = -0.008 + 0.013 * smooth((i - 9.0) / 2.0)
        control.append((y, lo, h, min(11.0, i + 2.0), float(i)))

        if i < 11:
            dip = lerp(h, heights[i + 1], 0.5)
            dip -= min(0.0052, dip * 0.16) * random.uniform(0.72, 1.08)
            lower = -0.008 + 0.013 * smooth((i + 0.5 - 9.0) / 2.0)
            control.append((
                y + 0.5 * STEP, lower, dip,
                min(11.0, i + 2.5), i + 0.5
            ))

    make_blade(
        control, vertical_position(1, -0.014, 0.0024, 0.008),
        DORSAL, 0.0060, "first", 8, 1.18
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
        (6.10, 0.1980),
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
        (6.10, 0.1980),
    ]

    control = [
        (start, -0.0085 * scale, -0.0085 * scale,
         float(rays), 0.0)
    ]

    for j in range(2 * rays + 1):
        q = j / (2.0 * rays)
        s = 3.0 + 3.10 * (q ** 1.32)
        y = start + s * STEP
        lo = interpolate(inner, s)[0]
        hi = interpolate(outer, s)[0]

        if j % 2:
            lo += min(0.0035, (hi - lo) * 0.13) * random.uniform(0.7, 1.14)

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
            sign, 0.0035 if sign > 0 else -0.0020,
            0.0028, 0.009
        ),
        color, 0.0082, "sickle", sides, 1.26
    )


def make_pectorals(rays, sides):
    trailing = [
        (0.00, 0.614, -0.0530),
        (0.23, 0.646, -0.0480),
        (0.45, 0.684, -0.0335),
        (0.66, 0.726, -0.0120),
        (0.85, 0.775,  0.0200),
        (1.00, 0.816,  0.0570),
    ]
    leading = [
        (0.515, 0.0150),
        (0.529, 0.0250),
        (0.555, 0.0355),
        (0.590, 0.0430),
        (0.635, 0.0490),
        (0.690, 0.0525),
        (0.750, 0.0540),
        (0.790, 0.0555),
        (0.816, 0.0570),
    ]

    for side in (-1, 1):
        control = [
            (0.515, 0.0150, 0.0150, 0.0, 0.0),
            (0.529, -0.0040, 0.0250, 1.4, 0.0),
            (0.550, -0.0290, 0.0340, 3.2, 0.0),
            (0.575, -0.0450, 0.0400, rays * 0.78, 0.0),
        ]

        for j in range(2 * rays + 1):
            q = j / (2.0 * rays)
            y, lo = interpolate(trailing, q)
            hi = interpolate(leading, y)[0]

            if j % 2:
                lo += min(0.0028, (hi - lo) * 0.14) * random.uniform(0.71, 1.16)

            if j == 2 * rays:
                lo = hi

            control.append((y, lo, hi, rays * (1.0 - q), 0.0))

        def position(y, h, t, v, side=side):
            z = h
            sx = shell_x(y, z)
            emergence = smooth((y - 0.518) / 0.073)
            tuck = 0.0115 * (1.0 - emergence)
            arch = 0.0135 * sin(PI * t)
            arch *= 0.72 + 0.28 * sin(PI * v)
            projection = 0.0240 * t + arch
            projection += 0.0015 * sin(PI * t) * (v - 0.5) * side

            x = sx - tuck + projection
            root = 1.0 - emergence

            return (
                V((side * x, y, z)),
                V((side, 0, 0)),
                root, emergence
            )

        make_blade(
            control, position, PECTORAL,
            0.0061, "pectoral", sides, 1.32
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
            (0.7000,  0.0320, 0.0320, 0.0, 0.0),
        ]

        def position(y, h, t, v, side=side):
            w, d, c = dimensions(y)
            x = side * (0.025 + 0.015 * (1.0 - v) + 0.016 * t)
            z = -d * sqrt(max(0.0, 1.0 - (x / w) ** 2)) - h
            exposure = smooth((h + 0.006) / 0.021)
            return (
                V((x, y, z)),
                V((side * 0.94, 0, -0.34)).normalized(),
                1.0 - exposure, exposure
            )

        make_blade(
            control, position, PELVIC,
            0.0042, "pelvic", 6, 1.04
        )


def make_finlets(simple):
    # The final pair end ahead of the narrowest peduncle station.
    for sign, count, start in ((1, 9, 1.150), (-1, 8, 1.2025)):
        for i in range(count):
            q = i / (count - 1)
            y = lerp(start, 1.513, q)
            scale = (1.0 - 0.34 * q) * random.uniform(0.969, 1.025)
            span = min(0.0744 * scale, 1.565 - y)
            height = 0.0300 * scale

            # The trailing half is free of the body. Its lower contour
            # rises clear of the skin and converges into a swept point.
            shape = [
                (0.00, -0.135, -0.135, 0.0, 0.0),
                (0.19, -0.120,  0.314, 0.8, 0.0),
                (0.385, -0.028, 0.646, 2.4, 0.0),
                (0.535, 0.185, 0.832, 2.1, 0.0),
                (0.710, 0.477, 0.933, 1.5, 0.0),
                (0.865, 0.754, 0.975, 0.8, 0.0),
                (1.00, 1.000, 1.000, 0.0, 0.0),
            ]

            if simple:
                shape.pop(4)

            control = [
                (y + span * t, a * height, b * height, u, v)
                for t, a, b, u, v in shape
            ]

            lean = random.uniform(-0.0010, 0.0010)
            factor = random.uniform(0.91, 1.063)
            color = tuple(c * factor for c in FINLET)

            make_blade(
                control,
                vertical_position(sign, lean, 0.0011, 0.004),
                color, 0.00265 * scale, "finlet", 6, 1.14
            )


def make_keels():
    for side in (-1, 1):
        for kind in (0, -1, 1):
            if kind == 0:
                data = [
                    (1.395, 0.0015, 0.0023),
                    (1.430, 0.0050, 0.0044),
                    (1.465, 0.0130, 0.0056),
                    (1.500, 0.0230, 0.0063),
                    (1.535, 0.0310, 0.0063),
                    (1.570, 0.0350, 0.0056),
                    (1.605, 0.0320, 0.0048),
                    (1.640, 0.0210, 0.0040),
                    (1.675, 0.0030, 0.0020),
                ]
            else:
                data = [
                    (1.535, 0.0010, 0.0018),
                    (1.570, 0.0060, 0.0027),
                    (1.605, 0.0100, 0.0033),
                    (1.640, 0.0075, 0.0026),
                    (1.675, 0.0016, 0.0018),
                ]

            previous = None

            for y, reach, thick in data:
                z = 0.0 if kind == 0 else kind * (
                    0.0135 + 0.032 * clamp((y - 1.565) / 0.110)
                )
                base = shell_x(y, z)
                inner = base - 0.0048
                outer = base + reach
                loop = []

                for q, t in (
                    (0.00, 0.00), (0.21, 0.95), (0.68, 0.62),
                    (1.00, 0.00), (0.68, -0.62), (0.21, -0.95)
                ):
                    p = (side * lerp(inner, outer, q), y, z + t * thick)
                    fade = 0.71 * (1.0 - q) * (
                        1.0 - smooth((y - 1.49) / 0.13)
                    )
                    loop.append(vertex(p, KEEL, fade, rough=0.183))

                if previous is None:
                    face(loop, 0.9)
                    seam_loop(loop)
                else:
                    connect(previous, loop, 1.0)
                    seam(previous[0], loop[0])
                    seam(previous[3], loop[3])

                previous = loop

            face(previous, 0.9)
            seam_loop(previous)


def build_geometry(quality):
    reset_geometry()
    random.seed(714193)

    head = make_head()
    tail_base = make_body(head)
    make_tail(tail_base)

    make_maxillae()
    make_eyes([28, 26, 24, 24, 22, 20][quality])
    make_nostrils()

    make_first_dorsal()

    sickle_sides = 8 if quality < 4 else 6
    make_sickle(
        1, 13, 1.0, SICKLE,
        [9, 8, 8, 7, 7, 6][quality], sickle_sides
    )
    make_sickle(
        -1, 15, 0.87, ANAL,
        [8, 8, 7, 7, 6, 6][quality], sickle_sides
    )

    make_pectorals(
        [8, 7, 7, 6, 6, 5][quality],
        8 if quality < 5 else 6
    )
    make_pelvics()
    make_finlets(quality >= 2)
    make_keels()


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

detail_attribute = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attribute.data.foreach_set("value", details)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()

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


# One opaque Principled surface. All spatial patterning is evaluated
# in local metres or from interpolated anatomical attributes.
mat = bpy.data.materials.new("Bluefin")
mat.use_nodes = True
mat.diffuse_color = (0.060, 0.133, 0.196, 1.0)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()
layout = {}


def node(kind, label="", column=0):
    n = nodes.new(kind)
    n.label = label
    row = layout.get(column, 0)
    n.location = (column * 245.0, -row * 180.0)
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
    return add(
        a, mul(sub(b, a, column), t, column), column
    )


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
    n = node("ShaderNodeMixRGB", label, column)
    n.blend_type = mode
    put(n.inputs[0], factor)

    for socket, value in ((n.inputs[1], a), (n.inputs[2], b)):
        if isinstance(value, (tuple, list)) and len(value) == 3:
            value = tuple(value) + (1.0,)
        put(socket, value)

    return n.outputs[0]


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
    d = add(square(mul(dy, 1.0 / ry)),
            square(mul(dz, 1.0 / rz)))
    return sub(1.0, transition(d, feather, 1.0))


coordinates = node("ShaderNodeTexCoord", "Physical object coordinates", 0)
P = coordinates.outputs["Object"]
X, Y, Z = split(P)

pigment = attribute("Pigment")
skin, latitude, base_rough = split(attribute("Surface"))
ray_u, ray_v, ray_kind = split(attribute("FinRay"))
eye_u, eye_v, eye_present = split(attribute("Lens"))
plate, maxilla, lip = split(attribute("Anatomy"))
web_v, web_t, web_kind = split(attribute("Web"))

broad = noise(P, 4.8, 3.2, 0.58, 0.31, "Asymmetric dermal fields")
medium = noise(P, 19.0, 2.8, 0.58, 0.35, "Natural skin variation")
wet = noise(P, 47.0, 2.1, 0.59, 0.29, "Broken water film")
fine = noise(P, 164.0, 1.7, 0.53, 0.08, "Fine wet microstructure")

flow_warp = combine(
    mul(sub(medium, 0.5), 0.006),
    mul(sub(broad, 0.5), 0.023),
    add(mul(sub(broad, 0.5), 0.013),
        mul(sub(medium, 0.5), 0.0036))
)
flow_position = vector_math('ADD', P, flow_warp)

satin_coord = vector_math(
    'MULTIPLY', flow_position, (1.35, 0.105, 1.75)
)
satin = noise(
    satin_coord, 52.0, 2.0, 0.54, 0.18,
    "Lengthwise satin structure"
)

long_coord = vector_math(
    'MULTIPLY', flow_position, (1.15, 0.205, 1.38)
)
long_flow = noise(
    long_coord, 18.1, 2.4, 0.57, 0.31,
    "Long irregular slime streaks"
)

border_coord = vector_math(
    'MULTIPLY', flow_position, (1.26, 0.55, 1.88)
)
border_noise = noise(
    border_coord, 11.2, 2.8, 0.60, 0.43,
    "Uneven dorsal pigmentation boundary"
)

warp = add(
    mul(sub(broad, 0.5), 0.155),
    mul(sub(border_noise, 0.5), 0.148)
)
warp = add(warp, mul(sub(long_flow, 0.5), 0.088))
warp = add(warp, mul(sub(satin, 0.5), 0.026))

latitude_warped = add(latitude, warp)
height = sat(add(0.5, mul(latitude_warped, 0.5)))

body_color = colors(height, [
    (0.000, (0.7290, 0.7470, 0.7110)),
    (0.085, (0.6980, 0.7270, 0.7030)),
    (0.205, (0.6180, 0.6670, 0.6710)),
    (0.315, (0.5030, 0.5870, 0.6080)),
    (0.403, (0.3580, 0.4600, 0.5040)),
    (0.465, (0.2220, 0.3370, 0.4130)),
    (0.515, (0.1180, 0.2270, 0.3250)),
    (0.550, (0.0520, 0.1370, 0.2300)),
    (0.579, (0.0200, 0.0780, 0.1530)),
    (0.608, (0.0070, 0.0340, 0.0870)),
    (0.657, (0.0041, 0.0190, 0.0540)),
    (0.742, (0.0027, 0.0120, 0.0350)),
    (0.878, (0.0019, 0.0070, 0.0220)),
    (1.000, (0.0015, 0.0048, 0.0140)),
], "Blue-black back, steel flank and silver-white belly")

body_tone = add(
    0.749,
    add(mul(broad, 0.205), mul(medium, 0.119))
)
body_tone = add(body_tone, mul(long_flow, 0.104))
body_tone = add(body_tone, mul(satin, 0.079))

body_color = mix(
    body_color, gray(body_tone), 1.0, 7, 'MULTIPLY',
    "Directional variation in the skin"
)

steel_zone = interval(latitude_warped, -0.36, 0.29, 0.19)
steel_sheen = mul(
    steel_zone,
    transition(long_flow, 0.352, 0.672)
)

body_color = mix(
    body_color, (0.119, 0.259, 0.343),
    mul(steel_sheen, 0.155), 8,
    label="Iridescent steel reflections"
)

# A subdued and interrupted bronze-violet border follows the pigment.
border_distance = absolute(sub(latitude_warped, 0.119))
border_mask = sub(1.0, transition(border_distance, 0.010, 0.086))
border_mask = mul(
    border_mask, interval(Y, 0.201, 1.508, 0.100)
)
border_mask = mul(
    border_mask, transition(long_flow, 0.306, 0.635)
)

border_hue = mix(
    (0.100, 0.070, 0.137), (0.199, 0.148, 0.076),
    transition(border_noise, 0.350, 0.670), 7,
    label="Violet and tarnished bronze undertone"
)

body_color = mix(
    body_color, border_hue,
    mul(border_mask, 0.235), 8,
    label="Wavering iridescent border"
)

satin_light = mul(
    interval(latitude, -0.72, 0.41, 0.20),
    mul(sub(satin, 0.5), 0.147)
)
body_color = mix(
    body_color, gray(add(1.0, satin_light)), 1.0,
    8, 'MULTIPLY', "Long, fine satin glints"
)

# Lower flank patterning is formed from independent, warped fields.
# The two sides sample different parts of each three-dimensional field.
flank = mul(
    interval(latitude, -0.765, -0.095, 0.125),
    interval(Y, 0.500, 1.405, 0.089)
)
flank = mul(flank, transition(absolute(X), 0.012, 0.072))

mark_warp = combine(
    mul(sub(medium, 0.5), 0.012),
    add(mul(sub(broad, 0.5), 0.042),
        mul(sub(wet, 0.5), 0.0062)),
    add(mul(sub(medium, 0.5), 0.017),
        mul(sub(broad, 0.5), 0.022))
)

marked = vector_math('ADD', P, mark_warp)
crossed = vector_math('MULTIPLY', marked, (1.15, 3.3, 0.44))

bars = noise(
    crossed, 10.4, 1.65, 0.53, 0.39,
    "Broken vertical pigmentation"
)
breakup = noise(
    marked, 18.7, 2.2, 0.57, 0.38,
    "Natural interruptions in the flank markings"
)

bar_mask = mul(
    transition(bars, 0.536, 0.689),
    transition(breakup, 0.350, 0.580)
)
bar_mask = mul(bar_mask, flank)

spot_coord = vector_math(
    'MULTIPLY', marked, (1.10, 0.89, 1.16)
)
spot_noise = noise(
    spot_coord, 39.5, 1.35, 0.49, 0.27,
    "Soft irregular pigmentation spots"
)

row_coord = vector_math(
    'MULTIPLY', marked, (1.20, 0.185, 1.95)
)
row_field = noise(
    row_coord, 14.4, 1.75, 0.55, 0.28,
    "Fragmented longitudinal groups of spots"
)

spot_mask = mul(
    transition(spot_noise, 0.591, 0.718),
    transition(row_field, 0.395, 0.600)
)
spot_mask = mul(spot_mask, flank)
spot_mask = mul(
    spot_mask, transition(broad, 0.277, 0.551)
)

marking = sat(add(
    mul(bar_mask, 0.312),
    mul(spot_mask, 0.283)
))

body_color = mix(
    body_color, (0.788, 0.814, 0.789),
    marking, 9, label="Pale lower flank pigmentation"
)

# Broad, faint subcutaneous discoloration.
bruise_coord = vector_math(
    'MULTIPLY', flow_position, (1.26, 0.73, 1.38)
)
bruise_noise = noise(
    bruise_coord, 9.5, 2.4, 0.61, 0.47,
    "Faint pink-grey pressure discoloration"
)

bruise_mask = mul(
    transition(bruise_noise, 0.551, 0.710),
    interval(latitude, -0.85, -0.108, 0.166)
)
bruise_mask = mul(
    bruise_mask, interval(Y, 0.305, 1.398, 0.140)
)
bruise_mask = mul(
    bruise_mask, transition(medium, 0.288, 0.562)
)

body_color = mix(
    body_color, (0.388, 0.287, 0.306),
    mul(bruise_mask, 0.174), 9,
    label="Muted deep tissue variation"
)

# The lateral sensory line fades progressively into the peduncle.
line_center = add(
    0.021, mul(0.125, sub(1.0, transition(Y, 0.565, 1.330)))
)
line_center = add(
    line_center, mul(sub(broad, 0.5), 0.029)
)
line_center = add(
    line_center, mul(sub(long_flow, 0.5), 0.009)
)
line_dist = absolute(sub(latitude, line_center))

line_mask = sub(1.0, transition(line_dist, 0.004, 0.022))
line_mask = mul(line_mask, interval(Y, 0.485, 1.505, 0.055))
line_mask = mul(line_mask, add(0.31, mul(medium, 0.69)))

body_color = mix(
    body_color, (0.163, 0.199, 0.169),
    mul(line_mask, 0.239), 9,
    label="Subtle lateral sensory line"
)

# Only the lateral opercular undercut carries the gill shadow.
positive_plate = maximum(plate, 0.0)
negative_plate = maximum(mul(plate, -1.0), 0.0)

plate_silver = mul(
    positive_plate,
    sub(1.0, transition(latitude, 0.06, 0.50))
)

body_color = mix(
    body_color, (0.462, 0.548, 0.555),
    mul(plate_silver, 0.142), 9,
    label="Polished opercular edge"
)
body_color = mix(
    body_color, (0.010, 0.019, 0.021),
    mul(negative_plate, 0.63), 9,
    label="Recess beneath the gill cover"
)

# The front cheek boundary is confined to normal relief.
cheek_center = add(
    0.314, mul(0.024, sub(1.0, square(latitude)))
)
cheek_center = sub(cheek_center, mul(latitude, 0.018))
cheek_center = add(
    cheek_center, mul(sub(broad, 0.5), 0.006)
)
cheek_distance = absolute(sub(Y, cheek_center))
cheek_crease = sub(
    1.0, transition(cheek_distance, 0.0014, 0.0078)
)
cheek_crease = mul(
    cheek_crease, interval(latitude, -0.704, 0.141, 0.132)
)
cheek_crease = mul(
    cheek_crease, transition(absolute(X), 0.049, 0.101)
)

# A shallow, smoothly fading pectoral recess is carried by the skin.
groove_z = add(
    0.001, mul(sub(Y, 0.638), 0.194)
)
groove_z = add(
    groove_z, mul(sub(broad, 0.5), 0.0045)
)

groove_wide = ellipse_mask(
    Y, Z, 0.636, 0.004, 0.185, 0.062,
    0.197, 0.21
)
groove_inner = ellipse_mask(
    Y, Z, 0.622, -0.002, 0.139, 0.037,
    0.197, 0.36
)

groove = mul(
    add(mul(groove_wide, 0.66), mul(groove_inner, 0.34)),
    transition(absolute(X), 0.110, 0.150)
)

body_color = mix(
    body_color, (0.053, 0.101, 0.135),
    mul(groove, 0.283), 9,
    label="Soft recess beneath each pectoral fin"
)

# A few broad, tapered scuffs follow the length of the fish.
# Their colour remains close to that of the surrounding skin.
scuff_z = add(
    Z, mul(sub(long_flow, 0.5), 0.006)
)
positive_side = transition(X, -0.025, 0.025)
negative_side = sub(1.0, positive_side)

scuff_a = mul(
    ellipse_mask(Y, scuff_z, 0.934, 0.119,
                 0.143, 0.0075, -0.102, 0.10),
    positive_side
)
scuff_b = mul(
    ellipse_mask(Y, scuff_z, 0.669, 0.066,
                 0.096, 0.0058, 0.061, 0.12),
    negative_side
)
scuff_c = mul(
    ellipse_mask(Y, scuff_z, 1.195, 0.031,
                 0.103, 0.0068, -0.129, 0.09),
    negative_side
)
scuff_d = mul(
    ellipse_mask(Y, scuff_z, 0.401, -0.042,
                 0.081, 0.0055, -0.187, 0.09),
    positive_side
)

scuffs = maximum(
    maximum(scuff_a, scuff_b), maximum(scuff_c, scuff_d)
)
scuffs = mul(scuffs, add(0.52, mul(long_flow, 0.48)))

scuff_color = mix(
    body_color, (0.175, 0.218, 0.242),
    0.27, 9
)
body_color = mix(
    body_color, scuff_color,
    mul(scuffs, 0.54), 10,
    label="Long, softly rubbed patches of slime"
)

# Uneven creases on the pale underside.
crease_coord = vector_math(
    'MULTIPLY', marked, (1.06, 2.15, 0.36)
)
crease_field = noise(
    crease_coord, 16.5, 1.8, 0.54, 0.37,
    "Soft folds beneath the silver flank"
)
crease_mask = mul(
    transition(crease_field, 0.621, 0.751),
    interval(latitude, -0.944, -0.397, 0.116)
)
crease_mask = mul(
    crease_mask, interval(Y, 0.431, 1.289, 0.115)
)
crease_mask = mul(
    crease_mask, transition(broad, 0.414, 0.658)
)

body_color = mix(
    body_color, (0.290, 0.338, 0.349),
    mul(crease_mask, 0.091), 10,
    label="Shallow abdominal creases"
)

jaw_center = add(
    -0.008, mul(Y, -0.136)
)
jaw_center = sub(
    jaw_center, mul(transition(Y, 0.111, 0.190), 0.008)
)
jaw_distance = absolute(sub(Z, jaw_center))

jaw_wear = mul(
    interval(Y, 0.015, 0.196, 0.043),
    sub(1.0, transition(jaw_distance, 0.0028, 0.013))
)
jaw_wear = mul(jaw_wear, transition(medium, 0.318, 0.608))

body_color = mix(
    body_color, (0.329, 0.326, 0.297),
    mul(jaw_wear, 0.235), 10,
    label="Soft line rub at the jaw"
)

body_color = mix(
    body_color, (0.162, 0.192, 0.192),
    mul(maxilla, 0.152), 10,
    label="Upper jaw bone"
)

lip_mask = transition(lip, 0.895, 0.993)
body_color = mix(
    body_color, (0.032, 0.036, 0.039),
    mul(lip_mask, 0.93), 10,
    label="Thin dark grey lip margin"
)

# Firm, thin fin membranes with raised rays on both sides.
ray_active = sat(ray_kind)
finlet_mask = transition(ray_kind, 1.18, 1.82)

phase = add(
    mul(ray_u, TAU),
    mul(sub(medium, 0.5), 0.25)
)
ray_cos = scalar('COSINE', phase)
ray_peak = maximum(0.0, add(0.5, mul(0.5, ray_cos)))
ridge = scalar('POWER', ray_peak, 4.2)
ridge = mul(ridge, ray_active)
ridge = mul(ridge, add(0.26, mul(0.74, ray_v)))

membrane_variation = add(
    0.752, add(mul(medium, 0.283), mul(ridge, 0.355))
)
membrane_variation = add(
    membrane_variation, mul(sub(long_flow, 0.5), 0.128)
)

fin_color = mix(
    pigment, gray(membrane_variation),
    1.0, 8, 'MULTIPLY',
    "Fine separate fin rays"
)

membrane_light = mul(
    mul(ray_active, ray_v), sub(1.0, ridge)
)
fin_color = mix(
    fin_color, (0.105, 0.134, 0.144),
    mul(membrane_light, 0.063), 8
)

# Dusky yellow finlets with a softened charcoal perimeter.
web_edge = minimum(web_v, sub(1.0, web_v))
edge_width = add(
    0.173, mul(sub(medium, 0.5), 0.066)
)
edge_side = sub(
    1.0, transition(web_edge, 0.015, edge_width)
)
edge_tip = transition(web_t, 0.790, 0.993)
edge_front = sub(1.0, transition(web_t, 0.010, 0.165))
finlet_edge = mul(
    finlet_mask, maximum(maximum(edge_side, edge_tip), edge_front)
)
finlet_edge = mul(finlet_edge, web_kind)

fin_color = mix(
    fin_color, (0.020, 0.025, 0.024),
    mul(finlet_edge, 0.86), 9,
    label="Diffuse charcoal finlet margin"
)

surface_color = mix(fin_color, body_color, skin, 11)

# Large black pupil, narrow dark mottled iris and a fine limbal rim.
eye_xy = combine(eye_u, eye_v, 0.0)
radius = vector_math('LENGTH', eye_xy, column=4)

eye_mask = mul(
    eye_present, sub(1.0, transition(radius, 0.977, 1.063))
)
eye_direction = vector_math('NORMALIZE', eye_xy, column=4)

iris_fibres = noise(
    eye_direction, 12.8, 2.1, 0.55, 0.23,
    "Fine radial iris structure", 5
)

iris_offset = combine(mul(X, 7.0), 0.0, 0.0)
iris_position = vector_math('ADD', eye_xy, iris_offset)

iris_mottle = noise(
    iris_position, 5.2, 2.8, 0.59, 0.47,
    "Mottled olive and bronze iris", 5
)

iris = colors(radius, [
    (0.000, (0.00024, 0.00043, 0.00057)),
    (0.490, (0.00032, 0.00052, 0.00069)),
    (0.577, (0.00047, 0.00078, 0.00092)),
    (0.600, (0.00110, 0.00175, 0.00183)),
    (0.622, (0.01200, 0.01600, 0.00810)),
    (0.676, (0.05200, 0.04700, 0.01500)),
    (0.722, (0.06300, 0.06100, 0.02000)),
    (0.782, (0.03500, 0.04300, 0.01600)),
    (0.841, (0.01400, 0.02400, 0.01700)),
    (0.903, (0.00480, 0.01100, 0.01400)),
    (0.951, (0.00150, 0.00410, 0.00520)),
    (0.980, (0.00120, 0.00300, 0.00380)),
    (1.000, (0.00800, 0.01500, 0.01700)),
], "Large pupil and low-value green-gold iris", 8)

iris_zone = interval(radius, 0.620, 0.886, 0.026)

iris_tone = add(
    1.0,
    mul(
        add(mul(sub(iris_fibres, 0.5), 0.83),
            mul(sub(iris_mottle, 0.5), 1.16)),
        iris_zone
    )
)
iris = mix(iris, gray(iris_tone), 1.0, 9, 'MULTIPLY')

iris_olive = mul(
    iris_zone, transition(iris_mottle, 0.478, 0.716)
)
iris = mix(
    iris, (0.018, 0.034, 0.022),
    mul(iris_olive, 0.47), 9,
    label="Dark olive iris mottling"
)

final_color = mix(
    surface_color, iris, eye_mask, 12,
    label="Shallow polished cornea"
)

# Tiny embedded corselet scales are restricted to normal relief.
corselet_end = add(
    0.682, mul(0.085, sub(1.0, absolute(latitude)))
)
corselet_end = add(
    corselet_end, mul(sub(broad, 0.5), 0.047)
)
corselet = mul(
    transition(Y, 0.493, 0.544),
    sub(1.0, transition(sub(Y, corselet_end), -0.044, 0.032))
)
corselet = mul(corselet, interval(latitude, -0.69, 0.78, 0.13))
corselet = mul(corselet, skin)
corselet = mul(corselet, sub(1.0, mul(groove, 0.58)))

intact = transition(
    noise(P, 26.4, 2.9, 0.61, 0.29,
          "Small rubbed areas of the corselet"),
    0.316, 0.477
)
corselet = mul(corselet, intact)

scale_coord = vector_math(
    'MULTIPLY', flow_position, (1.05, 0.91, 1.32)
)
scale_node = node("ShaderNodeTexVoronoi", "Embedded corselet scales", 4)
scale_node.voronoi_dimensions = '3D'
scale_node.feature = 'DISTANCE_TO_EDGE'
put(scale_node.inputs["Vector"], scale_coord)
scale_node.inputs["Scale"].default_value = 152.0
scale_node.inputs["Randomness"].default_value = 0.75

scale_edges = sub(
    1.0,
    transition(scale_node.outputs["Distance"], 0.014, 0.163)
)
scale_height = mul(corselet, scale_edges)

# Spatially varying water film with long wet paths and dull islands.
film_coord = vector_math(
    'MULTIPLY', flow_position, (1.22, 0.145, 1.89)
)
film = noise(
    film_coord, 31.7, 2.6, 0.61, 0.29,
    "Thin, running water film"
)
dull_noise = noise(
    P, 12.6, 2.6, 0.59, 0.44,
    "Uneven duller slime patches"
)

dull_patch = mul(
    transition(dull_noise, 0.505, 0.693),
    transition(medium, 0.322, 0.572)
)
wet_path = mul(
    transition(film, 0.462, 0.686),
    transition(long_flow, 0.292, 0.591)
)

wet_variation = add(
    mul(sub(wet, 0.5), 0.115),
    mul(sub(satin, 0.5), 0.084)
)
wet_variation = add(
    wet_variation, mul(sub(broad, 0.5), 0.067)
)
wet_variation = add(
    wet_variation, mul(sub(long_flow, 0.5), 0.086)
)
wet_variation = add(
    wet_variation, mul(dull_patch, 0.103)
)
wet_variation = sub(
    wet_variation, mul(wet_path, 0.079)
)

roughness = add(
    base_rough,
    mul(wet_variation, add(0.42, mul(skin, 0.58))), 9
)
roughness = add(roughness, mul(scuffs, mul(skin, 0.070)), 9)
roughness = add(roughness, mul(crease_mask, mul(skin, 0.035)), 9)
roughness = sub(roughness, mul(ridge, 0.024), 9)
roughness = sub(roughness, mul(positive_plate, 0.021), 9)
roughness = sub(roughness, mul(lip_mask, 0.024), 9)
roughness = minimum(maximum(roughness, 0.055, 10), 0.337, 10)

eye_roughness = add(0.026, mul(radius, 0.022))
roughness = blend(roughness, eye_roughness, eye_mask, 11)

silver = mul(
    interval(latitude, -0.83, 0.16, 0.17), skin
)
metallic = mul(
    silver, add(0.030, mul(broad, 0.056)), 10
)
metallic = mul(metallic, sub(1.0, eye_mask), 10)

micrograin = mul(sub(fine, 0.5), 0.087)
slime_relief = mul(sub(film, 0.5), 0.094)
satin_relief = mul(sub(satin, 0.5), 0.075)

relief = add(micrograin, slime_relief, 9)
relief = add(relief, mul(satin_relief, skin), 9)
relief = sub(relief, mul(scale_height, 0.355), 9)
relief = add(relief, mul(ridge, 0.82), 9)
relief = sub(relief, mul(scuffs, mul(skin, 0.143)), 9)
relief = sub(relief, mul(line_mask, mul(skin, 0.083)), 9)
relief = sub(relief, mul(cheek_crease, mul(skin, 0.255)), 9)
relief = sub(relief, mul(groove, mul(skin, 0.245)), 9)
relief = sub(relief, mul(crease_mask, mul(skin, 0.153)), 9)
relief = mul(relief, sub(1.0, eye_mask), 10)

bump = node("ShaderNodeBump", "Wet skin, scales and fin membrane relief", 12)
bump.inputs["Strength"].default_value = 0.39
bump.inputs["Distance"].default_value = 0.00037
put(bump.inputs["Height"], relief)

bsdf = node("ShaderNodeBsdfPrincipled", "Atlantic bluefin wet surface", 14)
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
