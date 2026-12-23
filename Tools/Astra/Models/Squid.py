import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion

random.seed(731905)

# Northern shortfin squid, Illex illecebrosus.
# Construction dimensions are millimetres. Mesh coordinates are metres.
# The longitudinal mantle axis passes through the object origin.

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

vertices = []
polygons = []
dermis = []
anatomy = []
sucker_coords = []
membrane = []
sharp_edges = set()


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def sample_profile(keys, x):
    if x <= keys[0][0]:
        return keys[0][1]
    for i in range(1, len(keys)):
        if x <= keys[i][0]:
            a, v = keys[i - 1]
            b, w = keys[i]
            return lerp(v, w, (x - a) / (b - a))
    return keys[-1][1]


def vertex(p, pigment=0.0, light=1.0, pearl=0.0,
           eye=0.0, inner=0.0, wrinkle=0.0,
           cross=0.0, phase=-10.0, sucker=0.0,
           fin=0.0, fin_u=0.0, fin_v=0.0):
    index = len(vertices)
    vertices.append(tuple(float(c) * 0.001 for c in p))
    dermis.append((pigment, light, pearl))
    anatomy.append((eye, inner, wrinkle))
    sucker_coords.append((cross, phase, sucker))
    membrane.append((fin, fin_u, fin_v))
    return index


def face(*indices):
    polygons.append(tuple(indices))


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def sharp_loop(loop):
    for i in range(len(loop)):
        sharp(loop[i], loop[(i + 1) % len(loop)])


def bridge(a, b):
    assert len(a) == len(b)
    for j in range(len(a)):
        k = (j + 1) % len(a)
        face(a[j], a[k], b[k], b[j])


def fan(loop, centre):
    for j in range(len(loop)):
        face(loop[j], loop[(j + 1) % len(loop)], centre)


def signed_power(x, exponent):
    return math.copysign(abs(x) ** exponent, x)


# ---------------------------------------------------------------------
# Mantle with a rolled, free collar and a continuous recessed neck.
# ---------------------------------------------------------------------

N = 16

mantle_specs = [
    # Y, lateral radius, vertical radius, centre Z, lip influence, light
    (-156.5,  1.65,  1.55,  0.08, 0.00, 1.00),
    (-147.0,  5.00,  4.70,  0.14, 0.00, 1.00),
    (-133.0,  8.90,  8.30,  0.27, 0.00, 1.00),
    (-115.0, 13.30, 12.40,  0.43, 0.00, 1.00),
    ( -94.0, 18.10, 16.80,  0.56, 0.00, 1.00),
    ( -70.0, 22.70, 21.00,  0.50, 0.00, 1.00),
    ( -42.0, 26.60, 24.50,  0.16, 0.00, 1.00),
    ( -13.0, 29.40, 26.80, -0.12, 0.00, 1.00),
    (  12.0, 30.50, 27.60, -0.30, 0.00, 1.00),
    (  33.0, 29.80, 26.90, -0.39, 0.00, 1.00),
    (  46.0, 28.70, 25.90, -0.29, 0.18, 1.00),
    (  52.0, 28.10, 25.40, -0.13, 0.65, 1.00),
    (  54.6, 28.10, 25.40, -0.08, 0.96, 1.00),
    (  55.1, 27.50, 24.80, -0.08, 1.00, 1.00),
    (  54.7, 26.80, 24.10, -0.08, 0.97, 0.85),
    (  51.0, 26.60, 23.90, -0.12, 0.60, 0.49),
    (  45.0, 26.30, 23.50, -0.14, 0.12, 0.25),
    (  43.8, 25.40, 22.70, -0.10, 0.00, 0.19),
]

mantle_rings = []

for i, (y, rx, rz, z0, collar, light) in enumerate(mantle_specs):
    loop = []
    for j in range(N):
        a = TAU * j / N
        ca, sa = cos(a), sin(a)
        slack = (
            1.0
            + 0.024 * sin(3.0 * a + y * 0.017)
            + 0.007 * cos(5.0 * a - y * 0.021)
            + 0.016 * sin(2.0 * a + y * 0.060) + 0.010 * sin(4.0 * a - y * 0.095 + 1.0)
        )
        dorsal_point = 2.55 * max(sa, 0.0) ** 14
        wave = (
            0.56 * sin(3.0 * a + 0.55)
            + 0.32 * sin(5.0 * a - 0.30)
            + 0.23 * cos(2.0 * a)
        )

        py = y + collar * (dorsal_point + wave)
        px = rx * ca * slack
        px += 0.36 * sin(y * 0.037) * min(1.0, rx / 15.0)
        px *= 1.0 + 0.045 * max(0.15 - sa, 0.0)
        pz = z0 + rz * slack * (sa if sa > 0 else -0.93 * abs(sa) ** 0.80)
        pz -= 0.34 * max(-sa, 0.0) ** 4 * min(1.0, rz / 20.0)

        pigment = (
            0.105
            + 0.36 * smooth(-0.70, 0.25, sa)
            + 0.60 * smooth(0.25, 0.99, sa)
        )
        pigment *= 0.91 + 0.09 * smooth(-154.0, -105.0, y)

        if i >= 14:
            pigment *= (0.71, 0.42, 0.25, 0.15)[i - 14]

        pearl = 0.92 * (1.0 - abs(sa) ** 1.65)
        wrinkle = max(
            0.95 * smooth(26.0, 54.0, y),
            0.35 * (1.0 - smooth(-110.0, -71.0, y))
        )
        loop.append(vertex(
            (px, py, pz), pigment, light, pearl, wrinkle=wrinkle
        ))
    mantle_rings.append(loop)

tail = vertex((0.0, -160.0, 0.0), 0.48, 1.0, 0.42)
fan(mantle_rings[0], tail)

for i in range(len(mantle_rings) - 1):
    bridge(mantle_rings[i], mantle_rings[i + 1])


# ---------------------------------------------------------------------
# Head. The upper neck fits closely inside the free edge.
# The eye sockets are openings in the head topology, filled by the
# concentric rim and shallow corneal surfaces below.
# ---------------------------------------------------------------------

head_specs = [
    # Y, lateral radius, vertical radius, Z, section exponent, light
    (43.8, 22.85, 20.45, -0.10, 0.96, 0.18),
    (51.0, 23.95, 21.70, -0.04, 0.95, 0.52),
    (56.0, 24.45, 22.10,  0.00, 0.93, 0.91),
    (60.0, 24.65, 22.20,  0.12, 0.87, 0.99),
    (65.2, 25.05, 22.20,  0.30, 0.81, 1.00),
    (70.5, 24.80, 21.20,  0.42, 0.80, 1.00),
    (75.8, 23.60, 19.90,  0.21, 0.82, 1.00),
    (81.0, 21.40, 18.20, -0.08, 0.86, 1.00),
    (85.0, 19.90, 17.10, -0.35, 0.90, 1.00),
    (89.0, 18.30, 16.00, -0.52, 0.94, 0.97),
    (92.0, 15.60, 13.95, -0.56, 0.98, 0.84),
    (93.5,  8.90,  8.15, -0.55, 1.00, 0.46),
    (91.8,  4.65,  4.35, -0.55, 1.00, 0.13),
]

head_rings = []


def eye_interior(i, j):
    return 3 < i < 7 and j in (15, 0, 1, 7, 8, 9)


for i, (y, rx, rz, z0, exponent, light) in enumerate(head_specs):
    loop = []
    for j in range(N):
        if eye_interior(i, j):
            loop.append(None)
            continue

        a = TAU * j / N
        ca, sa = cos(a), sin(a)
        px = rx * signed_power(ca, exponent)
        pz = z0 + rz * signed_power(sa, exponent)
        px *= 1.0 + 0.009 * sin(3.0 * a + 0.34 * i)
        pz += 0.17 * sin(2.0 * a + i * 0.7)

        pigment = (
            0.025
            + 0.51 * smooth(-0.74, 0.24, sa)
            + 0.52 * smooth(-0.08, 0.73, sa)
        )

        if i < 3:
            pigment *= 0.85
        if i >= 10:
            pigment *= (0.59, 0.20, 0.05)[i - 10]

        loop.append(vertex(
            (px, y, pz), pigment, light,
            0.53 * (1.0 - abs(sa)),
            wrinkle=0.96 if i < 4 else 0.42
        ))
    head_rings.append(loop)

bridge(mantle_rings[-1], head_rings[0])

for i in range(len(head_rings) - 1):
    for j in range(N):
        k = (j + 1) % N
        if 3 <= i < 7 and j in (14, 15, 0, 1, 6, 7, 8, 9):
            continue
        face(
            head_rings[i][j],
            head_rings[i][k],
            head_rings[i + 1][k],
            head_rings[i + 1][j]
        )

mouth = vertex((0.0, 89.8, -0.55), 0.02, 0.027, 0.0, wrinkle=0.7)
fan(head_rings[-1], mouth)

socket_boundary = (
    [(3, j) for j in range(-2, 2)]
    + [(i, 2) for i in range(3, 7)]
    + [(7, j) for j in range(2, -2, -1)]
    + [(i, -2) for i in range(7, 3, -1)]
)

for side in (-1, 1):
    boundary = []
    for i, j in socket_boundary:
        col = j % N if side == 1 else (8 - j) % N
        boundary.append(head_rings[i][col])

    ey = 70.5
    ez = 0.65
    previous = boundary

    eye_specs = [
        # Radius, lateral position, eye weight, light
        (8.60, 23.90, 0.00, 0.96),
        (6.95, 24.70, 0.00, 1.00),
        (6.45, 24.45, 1.00, 0.80),
        (4.45, 24.85, 1.00, 1.00),
    ]

    for radius, xp, eye_weight, light in eye_specs:
        loop = []
        for k in range(16):
            a = -0.75 * PI - k * TAU / 16.0
            dy = radius * cos(a)
            dz = radius * sin(a)
            upper = max(sin(a), 0.0)
            rim_softness = 0.0
            if radius < 8.0:                 # slack lids: the opening is a soft oval, not a circle
                dz *= (0.80 if dz > 0 else 0.92) if radius > 5.0 else (0.86 if dz > 0 else 0.95)
                dz -= 0.10 * dy

            if eye_weight < 0.5:
                rim_softness = (
                    0.16 * sin(3.0 * a + side * 0.4)
                    + 0.23 * upper
                )
                dz -= 0.18 * upper * upper

            px = side * (xp - 0.035 * dy + rim_softness)
            pigment = 0.21 + 0.77 * smooth(-0.59, 0.74, sin(a))

            loop.append(vertex(
                (px, ey + dy, ez + dz),
                pigment, light, 0.60,
                eye=eye_weight,
                wrinkle=0.52 * (1.0 - eye_weight)
            ))

        bridge(previous, loop)
        previous = loop

    centre = vertex(
        (side * 25.10, ey, ez),
        0.0, 1.0, 0.0, eye=1.0
    )
    fan(previous, centre)


# ---------------------------------------------------------------------
# Paired fins. The interior rows sweep into the mantle at a different
# angle from the perimeter, creating a curved muscular attachment.
# ---------------------------------------------------------------------

body_width = [(s[0], s[1]) for s in mantle_specs[:11]]
body_depth = [(s[0], s[2]) for s in mantle_specs[:11]]

fin_outline = [
    # Root Y, perimeter Y, half-span
    (-158.3, -158.3,  1.30),
    (-150.0, -148.6, 10.40),
    (-140.0, -136.8, 21.20),
    (-130.0, -125.0, 32.40),
    (-122.0, -116.0, 41.20),
    (-115.5, -109.2, 47.60),
    (-110.5, -104.0, 52.00),
    (-106.0,  -99.4, 54.90),
    (-102.0,  -95.2, 56.40),
    ( -98.5,  -91.6, 56.30),
    ( -95.3,  -88.4, 54.60),
    ( -92.4,  -85.9, 51.40),
    ( -89.8,  -84.0, 46.40),
    ( -87.4,  -82.7, 39.60),
    ( -85.0,  -82.0, 30.40),
    ( -81.8,  -81.8, 15.55),
]

fin_across = (0.0, 0.31, 0.72, 1.0)

for side in (-1, 1):
    top = []
    bottom = []

    for i, (root_y, outer_y, extent) in enumerate(fin_outline):
        rt = []
        rb = []
        v = i / (len(fin_outline) - 1)

        rx = sample_profile(body_width, root_y)
        rz = sample_profile(body_depth, root_y)
        root_x = 0.50 * rx
        strength = smooth(-158.3, -128.0, root_y)
        side_factor = 1.0 if side > 0 else 0.955

        for u in fin_across:
            x = lerp(root_x, extent * side_factor, u)
            y = lerp(root_y, outer_y, u)
            y += (0.80 if side > 0 else -0.73) * sin(PI * v) * u * u
            y += 0.44 * sin(v * 5.3 + side) * u * strength
            x += (0.55 * sin(15.0 * v + side)) * u ** 4 * strength * sin(PI * v)

            root_z = 0.615 * rz + 0.10
            arch = (1.85 + 0.52 * side) * sin(PI * u) * strength

            if side > 0:
                droop = (
                    11.6 * u ** 1.82 * strength
                    * (0.54 + 0.46 * sin(PI * v))
                )
                curl = (
                    2.75 * sin(5.15 * v + 0.15)
                    + 1.10 * sin(PI * v)
                ) * u ** 3.0 * strength
            else:
                droop = (
                    7.60 * u ** 1.68 * strength
                    * (0.56 + 0.44 * sin(PI * v))
                )
                curl = (
                    2.65 * sin(5.35 * v - 1.07)
                    - 0.50 * sin(PI * v)
                ) * u ** 3.0 * strength

            front_fold = (
                1.82 * smooth(0.65, 1.0, v)
                * sin(PI * u) * strength
            )
            z = root_z + arch - droop + curl - front_fold
            z += 0.28 * sin(PI * v) * u * side
            z += (1.35 * sin(14.5 * v + 1.9 * side) + 0.60 * sin(24.0 * v - side)) * u ** 2.4 * sin(PI * v) * strength

            thickness = (
                0.20
                + (3.80 * (1.0 - u) ** 1.65
                   + 0.74 * (1.0 - u)) * strength
            )
            thickness *= 0.76 + 0.24 * sin(PI * v)
            thickness *= 0.60 + 0.40 * smooth(0.0, 0.23, v)
            thickness *= 1.0 - 0.52 * smooth(0.77, 1.0, v)

            pigment = (
                0.86 * (1.0 - u) ** 1.55
                + 0.035 * (1.0 - u)
            )
            pigment *= 0.58 + 0.42 * strength
            pearl = 0.49 + 0.48 * u
            wrinkle = 0.49 + 0.45 * (1.0 - u)

            rt.append(vertex(
                (side * x, y, z + 0.5 * thickness),
                pigment, 1.0, pearl,
                wrinkle=wrinkle,
                fin=1.0, fin_u=u, fin_v=v
            ))
            rb.append(vertex(
                (side * x, y, z - 0.5 * thickness),
                pigment * 0.37, 0.93, pearl,
                wrinkle=wrinkle * 0.83,
                fin=1.0, fin_u=u, fin_v=v
            ))

        top.append(rt)
        bottom.append(rb)

    nr = len(top)
    nc = len(fin_across)

    for i in range(nr - 1):
        for j in range(nc - 1):
            face(
                top[i][j], top[i + 1][j],
                top[i + 1][j + 1], top[i][j + 1]
            )
            face(
                bottom[i][j], bottom[i][j + 1],
                bottom[i + 1][j + 1], bottom[i + 1][j]
            )

    perimeter = (
        [(i, 0) for i in range(nr)]
        + [(nr - 1, j) for j in range(1, nc)]
        + [(i, nc - 1) for i in range(nr - 2, -1, -1)]
        + [(0, j) for j in range(nc - 2, 0, -1)]
    )

    for k, (i, j) in enumerate(perimeter):
        ii, jj = perimeter[(k + 1) % len(perimeter)]
        a, b = top[i][j], top[ii][jj]
        c, d = bottom[ii][jj], bottom[i][j]
        face(a, b, c, d)
        sharp(a, b)
        sharp(c, d)


# ---------------------------------------------------------------------
# Ventral siphon with a real lip and a closed recessed lumen.
# ---------------------------------------------------------------------

funnel_specs = [
    (-0.50, 48.0, -16.6, 8.10, 6.00, 0.63),
    (-0.15, 55.0, -20.6, 7.55, 5.35, 0.86),
    ( 0.50, 63.5, -23.6, 6.00, 4.25, 0.98),
    ( 1.10, 69.6, -24.4, 4.94, 3.50, 1.00),
    ( 1.15, 70.1, -24.5, 3.83, 2.58, 0.80),
    ( 0.83, 66.0, -23.8, 3.30, 2.08, 0.17),
]

funnel_rings = []
funnel_axis = Vector((0.04, 1.0, -0.23)).normalized()
funnel_side = Vector((1.0, -0.04, 0.0)).normalized()
funnel_up = funnel_side.cross(funnel_axis).normalized()

for x, y, z, rx, rz, light in funnel_specs:
    centre = Vector((x, y, z))
    loop = []
    for j in range(8):
        a = TAU * j / 8.0
        p = (
            centre
            + funnel_side * (rx * cos(a))
            + funnel_up * (rz * sin(a))
        )
        loop.append(vertex(
            p, 0.035 + 0.09 * max(sin(a), 0.0),
            light, 0.48, wrinkle=0.98
        ))
    funnel_rings.append(loop)

for i in range(len(funnel_rings) - 1):
    bridge(funnel_rings[i], funnel_rings[i + 1])

funnel_root = vertex((-0.5, 47.6, -16.2), 0.04, 0.49, 0.3)
funnel_depth = vertex((0.7, 63.8, -23.2), 0.01, 0.049, 0.0)
fan(funnel_rings[0], funnel_root)
fan(funnel_rings[-1], funnel_depth)


# ---------------------------------------------------------------------
# Eight muscular arms, with varying curvature and torsion.
# ---------------------------------------------------------------------

arm_paths = [
    [
        (5.1, 87.0, 11.3), (5.8, 101.0, 12.4),
        (4.2, 119.0, 10.8), (1.0, 139.0, 7.4),
        (1.8, 155.0, 3.8), (5.7, 167.5, 0.4),
        (8.0, 174.0, -1.7), (6.1, 179.3, -2.8),
        (1.3, 180.0, -3.2)
    ],
    [
        (-5.1, 87.0, 11.3), (-6.1, 101.0, 12.4),
        (-6.7, 120.0, 10.2), (-7.0, 139.0, 6.6),
        (-11.3, 153.0, 4.8), (-17.7, 161.0, 4.2),
        (-22.0, 160.0, 4.6), (-23.4, 156.0, 4.4),
        (-21.2, 152.9, 3.6)
    ],
    [
        (12.1, 87.0, 4.8), (14.8, 102.0, 5.5),
        (13.3, 120.0, 4.8), (14.5, 137.0, 2.9),
        (20.0, 150.0, 0.3), (25.2, 158.6, -2.7),
        (24.6, 165.4, -5.3), (20.0, 168.3, -6.5),
        (16.9, 166.0, -6.8)
    ],
    [
        (-12.1, 87.0, 4.8), (-15.7, 101.0, 5.1),
        (-17.2, 118.0, 3.6), (-16.4, 135.0, 0.9),
        (-14.8, 149.0, -0.4), (-15.5, 161.0, -1.4),
        (-11.7, 173.3, -2.4), (-6.4, 177.2, -2.2),
        (-2.8, 175.5, -1.1)
    ],
    [
        (12.1, 87.0, -5.5), (14.3, 102.0, -5.8),
        (12.2, 119.0, -5.3), (9.9, 136.0, -4.5),
        (10.6, 149.0, -6.8), (14.8, 156.1, -9.4),
        (19.3, 155.4, -11.1), (20.7, 152.0, -11.6),
        (19.0, 149.3, -11.1)
    ],
    [
        (-12.1, 87.0, -5.5), (-13.8, 102.0, -5.7),
        (-10.9, 120.0, -5.1), (-9.1, 137.0, -4.9),
        (-5.1, 153.5, -6.7), (-3.8, 169.0, -8.0),
        (-6.4, 179.7, -8.2), (-11.6, 183.2, -7.6),
        (-15.1, 181.0, -6.9)
    ],
    [
        (5.0, 87.0, -11.9), (5.5, 102.0, -12.7),
        (2.3, 118.0, -11.8), (1.4, 135.0, -10.7),
        (4.2, 149.0, -11.6), (6.0, 160.8, -13.8),
        (3.2, 167.5, -14.8), (-0.8, 168.2, -15.1),
        (-3.5, 165.4, -14.9)
    ],
    [
        (-5.0, 87.0, -11.9), (-6.1, 101.0, -13.0),
        (-7.5, 116.0, -14.5), (-11.3, 130.0, -15.1),
        (-18.3, 140.0, -15.4), (-22.2, 148.2, -14.4),
        (-20.4, 153.5, -13.5), (-16.7, 154.8, -13.1),
        (-14.1, 152.6, -13.6)
    ],
]

# Both feeding tentacles have narrow stalks and wider flattened clubs.
# Their distal curves differ in direction, length and torsion.
tentacle_paths = [
    [
        (8.7, 87.5, -8.7), (11.5, 100.0, -11.9),
        (15.1, 117.0, -12.3), (16.8, 135.0, -14.1),
        (12.4, 153.0, -15.8), (11.5, 168.0, -13.7),
        (13.7, 180.0, -10.8), (12.3, 190.2, -8.3),
        (7.4, 196.3, -6.5), (1.9, 198.7, -6.1)
    ],
    [
        (-8.7, 87.5, -8.7), (-12.8, 101.0, -11.4),
        (-16.5, 116.0, -11.2), (-18.7, 134.0, -9.5),
        (-15.9, 151.5, -8.2), (-12.0, 167.8, -10.5),
        (-14.8, 179.3, -12.1), (-20.5, 188.0, -10.7),
        (-24.4, 191.7, -8.2), (-26.2, 189.5, -6.0)
    ],
]

arm_twists = (0.79, -1.02, 1.26, -0.89, -1.16, 1.29, 0.86, -1.24)
arm_sizes = (1.02, 0.99, 1.04, 1.03, 0.99, 1.01, 0.98, 0.96)


def catmull(points, t):
    t = clamp(t)
    n = len(points)
    f = t * (n - 1)
    i = min(int(f), n - 2)
    u = f - i
    p1 = points[i]
    p2 = points[i + 1]
    p0 = points[i - 1] if i > 0 else p1 * 2.0 - p2
    p3 = points[i + 2] if i + 2 < n else p2 * 2.0 - p1
    return 0.5 * (
        2.0 * p1
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u * u
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u * u * u
    )


def curve_length_table(points):
    samples = [catmull(points, i / 240.0) for i in range(241)]
    lengths = [0.0]
    for i in range(1, len(samples)):
        lengths.append(
            lengths[-1] + (samples[i] - samples[i - 1]).length
        )
    return lengths


def curve_fraction(lengths, t):
    f = clamp(t) * (len(lengths) - 1)
    i = min(int(f), len(lengths) - 2)
    return lerp(lengths[i], lengths[i + 1], f - i) / lengths[-1]


def append_sucker(centre, lateral, along, inward, radius,
                  row_x, row_phase, club):
    count = 5 if club else 4
    base = []

    for j in range(count):
        a = TAU * j / count + 0.35
        dx = cos(a)
        dy = sin(a)
        p = (
            centre
            + lateral * (radius * dx)
            + along * (radius * 1.04 * dy)
            - inward * (0.24 * radius)
        )
        base.append(vertex(
            p, 0.0, 0.99, 0.35,
            inner=1.0,
            cross=row_x + 0.254 * dx,
            phase=row_phase + 0.282 * dy,
            sucker=0.88
        ))

    apex = vertex(
        centre + inward * (radius * 0.43),
        0.0, 1.0, 0.36,
        inner=1.0, cross=row_x, phase=row_phase, sucker=1.0
    )
    face(*reversed(base))
    fan(base, apex)
    sharp_loop(base)


def append_arm(path, index, club=False):
    points = [Vector(p) for p in path]
    lengths = curve_length_table(points)

    if club:
        parameters = [
            0.0, 0.070, 0.145, 0.225, 0.305, 0.385,
            0.465, 0.540, 0.605, 0.665, 0.720, 0.770,
            0.819, 0.865, 0.908, 0.948, 0.980
        ]
        twist_amount = 1.17 if index == 0 else 1.03
        size = 1.0
    else:
        parameters = [
            0.0, 0.074, 0.151, 0.234, 0.319, 0.407, 0.495,
            0.583, 0.669, 0.752, 0.831, 0.908, 0.970
        ]
        twist_amount = arm_twists[index]
        size = arm_sizes[index]

    ring_count = len(parameters)

    arm_width = [
        (0.00, 7.30), (0.09, 6.45), (0.22, 5.24),
        (0.38, 4.29), (0.55, 3.45), (0.71, 2.55),
        (0.84, 1.68), (0.94, 0.92), (1.00, 0.18)
    ]
    club_width = [
        (0.00, 3.30), (0.10, 2.50), (0.25, 2.02),
        (0.47, 1.68), (0.61, 1.61), (0.68, 1.92),
        (0.73, 2.94), (0.79, 4.10), (0.85, 4.35),
        (0.90, 3.88), (0.95, 2.72), (0.98, 1.34),
        (1.00, 0.26)
    ]

    centres = []
    widths = []
    fractions = []
    axes = []
    lateral_vectors = []
    outer_vectors = []
    previous_tangent = None
    transport = None

    for t in parameters:
        centre = catmull(points, t)
        tangent = (
            catmull(points, min(1.0, t + 0.001))
            - catmull(points, max(0.0, t - 0.001))
        ).normalized()

        if previous_tangent is None:
            radial = Vector((points[0].x, 0.0, points[0].z + 0.5))
            transport = (
                radial - tangent * radial.dot(tangent)
            ).normalized()
        else:
            transport = (
                previous_tangent.rotation_difference(tangent) @ transport
            )
            transport = (
                transport - tangent * transport.dot(tangent)
            ).normalized()

        fraction = curve_fraction(lengths, t)
        twist = (
            twist_amount * smooth(0.05, 0.95, fraction)
            + 0.18 * sin(PI * fraction * 1.7 + index * 0.9)
            * sin(PI * fraction)
        )

        outer = (Quaternion(tangent, twist) @ transport).normalized()
        lateral = tangent.cross(outer).normalized()

        width = sample_profile(
            club_width if club else arm_width, fraction
        )
        width *= size * (
            1.0 + 0.022 * sin(13.0 * fraction + index)
        )

        centres.append(centre)
        fractions.append(fraction)
        widths.append(width)
        axes.append(tangent)
        lateral_vectors.append(lateral)
        outer_vectors.append(outer)
        previous_tangent = tangent

    phases = [0.0]
    for i in range(1, ring_count):
        ds = (centres[i] - centres[i - 1]).length
        w = 0.5 * (widths[i] + widths[i - 1])
        spacing = max(0.65, w * (0.79 if not club else 0.76))
        phases.append(phases[-1] + ds / spacing)

    phase_origin = sample_profile(
        list(zip(fractions, phases)), 0.724 if club else 0.108
    )
    phases = [p - phase_origin for p in phases]

    # Lateral and radial coordinates define a softly triangular section.
    # The third and fourth vertices form the free edge of a skin fold.
    section = [
        ( 0.000,  1.015, 1.00, 0.00,  0.000),
        ( 0.690,  0.490, 0.94, 0.00,  0.690),
        ( 0.835, -0.245, 0.65, 0.05,  0.835),
        ( 1.145, -0.765, 0.22, 0.58,  1.145),
        ( 0.655, -0.625, 0.00, 1.00,  0.655),
        (-0.765, -0.625, 0.00, 1.00, -0.765),
        (-0.855,  0.070, 0.81, 0.02, -0.855),
    ]

    loops = []
    inward_edges = []

    for i in range(ring_count):
        loop = []
        edge_positions = []
        f = fractions[i]
        w = widths[i]

        if club:
            height = w * (
                0.90 - 0.34 * smooth(0.64, 0.82, f)
            )
        else:
            height = w * 0.96

        lateral = lateral_vectors[i]
        outer = outer_vectors[i]

        for j, (sx, sz, pigment, inner, row_x) in enumerate(section):
            if j == 3:
                sx -= 0.11 * smooth(0.80, 1.0, f)
                sz += 0.071 * sin(f * 17.0 + index)

            pos = (
                centres[i]
                + lateral * (sx * w)
                + outer * (sz * height)
            )

            if j in (4, 5):
                edge_positions.append(pos.copy())

            density = pigment * (1.035 - 0.12 * f)

            if club:
                density *= (
                    0.67 + 0.25 * smooth(0.64, 0.83, f)
                )

            density *= 0.97 + 0.03 * sin(index * 1.6 + 7.0 * f)

            row_weight = inner
            if club:
                row_weight *= smooth(0.645, 0.730, f)
            else:
                row_weight *= smooth(0.008, 0.085, f)

            loop.append(vertex(
                pos, density, 0.99, 0.29 + 0.20 * inner,
                inner=row_weight,
                wrinkle=0.32 + 0.39 * (1.0 - f),
                cross=row_x, phase=phases[i]
            ))

        loops.append(loop)
        inward_edges.append(edge_positions)

    for i in range(ring_count - 1):
        bridge(loops[i], loops[i + 1])

    face(*reversed(loops[0]))
    sharp_loop(loops[0])

    tip = vertex(
        points[-1], 0.25, 1.0, 0.46,
        inner=0.37, wrinkle=0.14,
        cross=0.0, phase=phases[-1] + 1.25
    )
    fan(loops[-1], tip)

    def inward_position(i, t, row_x):
        u = (row_x + 0.765) / 1.420
        p0 = inward_edges[i][1].lerp(inward_edges[i][0], u)
        p1 = inward_edges[i + 1][1].lerp(inward_edges[i + 1][0], u)
        return p0.lerp(p1, t)

    targets = (0, 1, 2, 3) if club else (0,)

    for row_sign in (-1, 1):
        row_x = 0.345 * row_sign
        stagger = 0.16 * row_sign

        for number in targets:
            desired = number + 0.52 + stagger
            segment = None

            for i in range(ring_count - 1):
                if phases[i] <= desired < phases[i + 1]:
                    segment = i
                    break

            if segment is None:
                continue

            i = segment
            t = (desired - phases[i]) / (phases[i + 1] - phases[i])
            centre = inward_position(i, t, row_x)

            across = (
                inward_position(i, t, row_x + 0.08)
                - inward_position(i, t, row_x - 0.08)
            ).normalized()
            along = (
                inward_position(i, 1.0, row_x)
                - inward_position(i, 0.0, row_x)
            ).normalized()

            inward = across.cross(along).normalized()
            reference = -outer_vectors[i].lerp(outer_vectors[i + 1], t)

            if inward.dot(reference) < 0.0:
                inward.negate()

            along = inward.cross(across).normalized()
            if along.dot(axes[i]) < 0.0:
                along.negate()

            width = lerp(widths[i], widths[i + 1], t)
            radius = width * (0.322 if club else 0.255)

            append_sucker(
                centre, across, along, inward, radius,
                row_x, desired, club
            )


for i, path in enumerate(arm_paths):
    append_arm(path, i, False)

for i, path in enumerate(tentacle_paths):
    append_arm(path, i, True)


# ---------------------------------------------------------------------
# One mesh. Each anatomical shell has a closed, outward-facing surface.
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("Squid")
mesh.from_pydata(vertices, [], polygons)
mesh.update()

for name, data in (
    ("Dermis", dermis),
    ("Anatomy", anatomy),
    ("SuckerCoordinates", sucker_coords),
    ("FinTissue", membrane),
):
    attr = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT'
    )
    attr.data.foreach_set(
        "vector", [value for triple in data for value in triple]
    )

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()

for f in bm.faces:
    f.smooth = True

for edge in bm.edges:
    a, b = edge.verts[0].index, edge.verts[1].index
    if (min(a, b), max(a, b)) in sharp_edges:
        edge.smooth = False

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

remaining = set(bm.faces)

while remaining:
    seed = remaining.pop()
    stack = [seed]
    shell = [seed]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    stack.append(neighbor)
                    shell.append(neighbor)

    reference = shell[0].verts[0].co.copy()
    volume6 = 0.0

    for f in shell:
        vs = [v.co - reference for v in f.verts]
        for j in range(1, len(vs) - 1):
            volume6 += vs[0].dot(vs[j].cross(vs[j + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=shell)

bm.normal_update()

assert all(len(e.link_faces) == 2 for e in bm.edges)
triangle_count = sum(len(f.verts) - 2 for f in bm.faces)
assert triangle_count <= 4000

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

obj = bpy.data.objects.new("Squid", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)


# ---------------------------------------------------------------------
# Single opaque, nonmetallic Principled material.
# Procedural detail is evaluated in millimetres over the entire mesh.
# ---------------------------------------------------------------------

mat = bpy.data.materials.new("Squid")
mat.use_nodes = True
mat.diffuse_color = (0.29, 0.095, 0.058, 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_serial = 0


def new_node(kind, label=""):
    global node_serial
    n = nodes.new(kind)
    if label:
        n.label = label
    n.location = (
        -3600 + (node_serial // 21) * 205,
        1450 - (node_serial % 21) * 162
    )
    node_serial += 1
    return n


def connect(value, socket):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def scalar(op, a, b=None, c=None, label=""):
    n = new_node("ShaderNodeMath", label)
    n.operation = op
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    if c is not None:
        connect(c, n.inputs[2])
    return n.outputs[0]


def add(a, b):
    return scalar('ADD', a, b)


def sub(a, b):
    return scalar('SUBTRACT', a, b)


def mul(a, b):
    return scalar('MULTIPLY', a, b)


def div(a, b):
    return scalar('DIVIDE', a, b)


def minimum(a, b):
    return scalar('MINIMUM', a, b)


def maximum(a, b):
    return scalar('MAXIMUM', a, b)


def absolute(a):
    return scalar('ABSOLUTE', a)


def square(a):
    return mul(a, a)


def inverse(a):
    return sub(1.0, a)


def saturate(a):
    return minimum(1.0, maximum(0.0, a))


def remap(a, low, high, out_low=0.0, out_high=1.0):
    n = new_node("ShaderNodeMapRange")
    n.data_type = 'FLOAT'
    n.interpolation_type = 'LINEAR'
    n.clamp = True
    connect(a, n.inputs["Value"])
    connect(low, n.inputs["From Min"])
    connect(high, n.inputs["From Max"])
    connect(out_low, n.inputs["To Min"])
    connect(out_high, n.inputs["To Max"])
    return n.outputs[0]


def smooth_mask(a, low, high):
    n = new_node("ShaderNodeMapRange")
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    connect(a, n.inputs["Value"])
    connect(low, n.inputs["From Min"])
    connect(high, n.inputs["From Max"])
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0
    return n.outputs[0]


def vector_math(op, a, b=None, scale=None):
    n = new_node("ShaderNodeVectorMath")
    n.operation = op
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    if scale is not None:
        connect(scale, n.inputs["Scale"])
    if op in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
        return n.outputs["Value"]
    return n.outputs["Vector"]


def vadd(a, b):
    return vector_math('ADD', a, b)


def vmul(a, b):
    return vector_math('MULTIPLY', a, b)


def vscale(a, s):
    return vector_math('SCALE', a, scale=s)


def combine(x, y, z):
    n = new_node("ShaderNodeCombineXYZ")
    connect(x, n.inputs[0])
    connect(y, n.inputs[1])
    connect(z, n.inputs[2])
    return n.outputs[0]


def separate(v):
    n = new_node("ShaderNodeSeparateXYZ")
    connect(v, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


def attribute(name):
    n = new_node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return separate(n.outputs["Vector"])


def color_mix(factor, a, b, blend='MIX', label=""):
    n = new_node("ShaderNodeMixRGB", label)
    n.blend_type = blend
    n.use_clamp = False
    connect(factor, n.inputs[0])
    connect(a, n.inputs[1])
    connect(b, n.inputs[2])
    return n.outputs[0]


def noise(v, scale, detail=3.0, roughness=0.55,
          distortion=0.0, label=""):
    n = new_node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    connect(v, n.inputs["Vector"])
    connect(scale, n.inputs["Scale"])
    connect(detail, n.inputs["Detail"])
    connect(roughness, n.inputs["Roughness"])
    connect(distortion, n.inputs["Distortion"])
    return n.outputs["Fac"]


def distance2(x, y):
    return scalar('SQRT', add(square(x), square(y)))


coord = new_node("ShaderNodeTexCoord", "Object-space coordinates")
mm = vscale(coord.outputs["Object"], 1000.0)
x, y, z = separate(mm)

density, cavity, pearl = attribute("Dermis")
eye_weight, inward_weight, wrinkle_weight = attribute("Anatomy")
row_x, row_phase, bump_weight = attribute("SuckerCoordinates")
fin, fin_u, fin_v = attribute("FinTissue")

macro = noise(
    mm, 0.037, 3.5, 0.57, 0.26,
    "Broad changes in underlying tissue"
)
clouds = noise(
    vadd(mm, (17.4, -46.2, 9.1)),
    0.139, 3.4, 0.61, 0.24,
    "Irregular pigment concentrations"
)
fine = noise(
    mm, 2.6, 2.0, 0.52, 0.04,
    "Microscopic skin grain"
)
long_clouds = noise(
    vmul(vadd(mm, (-9.4, 16.8, 4.2)), (1.25, 0.52, 0.94)),
    0.074, 3.1, 0.57, 0.32,
    "Longitudinal subcutaneous mottling"
)

# Pale green-gold flesh and a cooler pearly lateral reflection colour.
cream = (0.560, 0.468, 0.395, 1.0)
cool_cream = (0.415, 0.405, 0.365, 1.0)
gold_cream = (0.690, 0.524, 0.280, 1.0)
pearl_white = (0.560, 0.565, 0.515, 1.0)

base = color_mix(
    remap(macro, 0.23, 0.75, 0.10, 0.62),
    cream, cool_cream, label="Milky mantle tissue"
)
base = color_mix(
    mul(0.27, remap(long_clouds, 0.25, 0.76)),
    base, gold_cream
)
base = color_mix(
    mul(pearl, add(0.21, mul(macro, 0.37))),
    base, pearl_white, label="Pearly side tissue"
)

# Organs and muscle showing faintly through the pearly wall, and a silvery green sheen by the collar and eyes.
base = color_mix(
    mul(0.50, smooth_mask(add(mul(macro, 0.45), mul(clouds, 0.55)), 0.47, 0.64)),
    base, (0.255, 0.198, 0.180, 1.0)
)
sheen = mul(mul(smooth_mask(y, 12.0, 58.0), inverse(smooth_mask(y, 82.0, 92.0))), smooth_mask(long_clouds, 0.36, 0.60))
base = color_mix(mul(0.60, mul(sheen, inverse(smooth_mask(density, 0.30, 0.90)))), base, (0.330, 0.445, 0.365, 1.0))

# The pigment field has a broad irregular envelope. Individual pigment
# cells remain distinct on the sides and coalesce over the dorsal mantle.
broad_variation = add(
    0.60,
    add(
        mul(0.46, macro),
        add(mul(0.31, clouds), mul(0.21, long_clouds))
    )
)
density_mod = saturate(mul(density, broad_variation))

dorsal_signal = add(
    density_mod,
    add(
        mul(sub(clouds, 0.5), 0.52),
        mul(sub(long_clouds, 0.5), 0.42)
    )
)
dark_field = smooth_mask(dorsal_signal, 0.60, 1.14)
flush = smooth_mask(dorsal_signal, 0.25, 0.95)
base = color_mix(mul(0.42, flush), base, (0.500, 0.225, 0.110, 1.0), label="Warm flush below the spots")

underpigment = color_mix(
    smooth_mask(long_clouds, 0.24, 0.76),
    (0.205, 0.047, 0.021, 1.0),
    (0.075, 0.0125, 0.0135, 1.0)
)
underpigment = color_mix(
    mul(0.39, smooth_mask(macro, 0.36, 0.68)),
    underpigment, (0.125, 0.022, 0.013, 1.0)
)

base = color_mix(
    mul(0.74, dark_field),
    base, underpigment,
    label="Broken dark reddish-brown dorsal band"
)

fin_fibre_coordinates = combine(
    mul(fin_u, 1.5),
    mul(fin_v, 40.0),
    mul(z, 0.035)
)
fin_fibres = noise(
    fin_fibre_coordinates, 1.0, 2.5, 0.53, 0.23,
    "Fine fibres radiating through the fins"
)

fin_cloud = noise(
    vmul(mm, (0.65, 1.0, 0.38)),
    0.126, 3.1, 0.58, 0.18,
    "Clouds in translucent fin tissue"
)

fin_flesh = color_mix(
    remap(fin_cloud, 0.22, 0.77),
    (0.300, 0.268, 0.222, 1.0),
    (0.455, 0.408, 0.338, 1.0)
)
fin_flesh = color_mix(
    mul(0.55, smooth_mask(fin_fibres, 0.42, 0.68)),
    fin_flesh, (0.560, 0.520, 0.440, 1.0)
)

fin_edge = smooth_mask(fin_u, 0.49, 1.0)
fin_flesh = color_mix(
    mul(fin_edge, 0.72),
    fin_flesh, (0.190, 0.200, 0.185, 1.0),
    label="Glassy fin margins"
)

base = color_mix(mul(fin, smooth_mask(fin_u, 0.02, 0.50)), base, fin_flesh)


# Irregular groups of expanded and contracted chromatophores.
# Several independent three-dimensional seed fields produce soft
# circular intersections across the skin without UV seams.
def chromatophore_layer(vector, scale, offset,
                        r_min, r_max, coverage, softness,
                        orange, red, purple, label):
    n = new_node("ShaderNodeTexVoronoi", label)
    n.voronoi_dimensions = '3D'
    n.feature = 'F1'
    n.distance = 'EUCLIDEAN'
    connect(vadd(vector, offset), n.inputs["Vector"])
    connect(scale, n.inputs["Scale"])
    n.inputs["Randomness"].default_value = 1.0

    random_size, random_presence, random_hue = separate(
        n.outputs["Color"]
    )

    size = add(
        r_min, mul(sub(r_max, r_min), random_size)
    )
    size = mul(
        size, add(0.79, mul(0.265, density_mod))
    )

    disc = inverse(smooth_mask(
        n.outputs["Distance"],
        sub(size, softness),
        add(size, softness)
    ))

    cluster = add(
        0.31,
        add(mul(0.85, clouds), mul(0.54, long_clouds))
    )
    presence_threshold = saturate(
        mul(coverage, mul(density_mod, cluster))
    )

    presence = inverse(smooth_mask(
        random_presence,
        sub(presence_threshold, 0.035),
        add(presence_threshold, 0.035)
    ))
    presence = mul(
        presence, smooth_mask(density_mod, 0.016, 0.125)
    )

    mask = mul(disc, presence)
    pigment = color_mix(
        smooth_mask(random_hue, 0.11, 0.52),
        orange, red
    )
    pigment = color_mix(
        smooth_mask(random_hue, 0.48, 0.94),
        pigment, purple
    )
    pigment = color_mix(
        mul(0.28, dark_field),
        pigment, (0.029, 0.0045, 0.0075, 1.0)
    )
    return mask, pigment


spot_settings = [
    (
        0.350, (11.37, -3.80, 29.20),
        0.179, 0.424, 0.98, 0.050,
        (0.420, 0.115, 0.022, 1.0),
        (0.165, 0.019, 0.009, 1.0),
        (0.035, 0.0055, 0.011, 1.0),
        "Large expanded chromatophores"
    ),
    (
        0.620, (-24.63, 16.32, 3.09),
        0.177, 0.451, 1.16, 0.055,
        (0.450, 0.135, 0.030, 1.0),
        (0.183, 0.025, 0.012, 1.0),
        (0.043, 0.0065, 0.013, 1.0),
        "Medium brick-red pigment cells"
    ),
    (
        1.041, (3.52, 38.75, -20.97),
        0.166, 0.407, 1.05, 0.060,
        (0.332, 0.083, 0.018, 1.0),
        (0.150, 0.018, 0.008, 1.0),
        (0.029, 0.0045, 0.009, 1.0),
        "Fine brown and purple pigment"
    ),
    (
        1.640, (35.79, -13.21, 44.10),
        0.210, 0.358, 0.85, 0.060,
        (0.391, 0.112, 0.029, 1.0),
        (0.207, 0.036, 0.016, 1.0),
        (0.051, 0.009, 0.013, 1.0),
        "Small contracted chromatophores"
    ),
]

pigment_union = 0.0

for settings in spot_settings:
    mask, pigment = chromatophore_layer(mm, *settings)
    base = color_mix(mul(mask, 0.956), base, pigment)
    pigment_union = maximum(pigment_union, mask)


# ---------------------------------------------------------------------
# Thin fin tissue, with diffuse root pigmentation and subtle fibres.
# ---------------------------------------------------------------------

fin_root = mul(
    fin,
    mul(
        inverse(smooth_mask(fin_u, 0.12, 0.62)),
        remap(long_clouds, 0.22, 0.75, 0.10, 0.37)
    )
)
base = color_mix(
    fin_root, base, (0.271, 0.123, 0.064, 1.0),
    label="Pigmented muscular fin attachments"
)


# ---------------------------------------------------------------------
# Small irregular rubbed areas. All abrasions remain in the material.
# ---------------------------------------------------------------------

def abrasion(cx, cy, slope, length, width, seed):
    local_y = sub(y, cy)
    local_x = sub(sub(x, cx), mul(local_y, slope))

    irregularity = noise(
        vadd(mm, (seed, seed * 0.31, -seed * 0.73)),
        1.15, 2.3, 0.57, 0.16
    )
    local_x = add(
        local_x, mul(sub(irregularity, 0.5), width * 1.18)
    )
    local_x = add(
        local_x, mul(square(div(local_y, length)), width * 0.51)
    )

    radius = distance2(
        div(local_x, width), div(local_y, length)
    )
    radius = add(radius, mul(sub(irregularity, 0.5), 0.39))

    patch = inverse(smooth_mask(radius, 0.48, 1.14))
    patch = mul(patch, smooth_mask(z, 5.0, 15.0))

    return mul(
        patch, remap(irregularity, 0.20, 0.70, 0.56, 1.0)
    )


scratches = maximum(
    abrasion(9.7, -18.0, -0.31, 5.7, 0.37, 3.9),
    abrasion(-12.1, 25.5, 0.53, 4.2, 0.48, 19.5)
)
scratches = maximum(
    scratches, abrasion(4.8, -71.3, 0.18, 3.4, 0.32, 23.7)
)
scratches = maximum(
    scratches, abrasion(-5.6, -46.0, -0.69, 2.35, 0.69, 39.8)
)
base = color_mix(
    mul(0.42, scratches),
    base, (0.719, 0.628, 0.459, 1.0),
    label="Rubbed-off pigment"
)

ink_x = sub(sub(x, 14.5), mul(sub(y, 44.5), 0.39))
ink_y = sub(y, 44.5)
ink_distance = distance2(div(ink_x, 4.4), div(ink_y, 9.3))
ink_noise = noise(
    vmul(mm, (0.83, 0.25, 0.75)),
    0.66, 3.4, 0.62, 0.38,
    "Dilute ink streak"
)
ink = inverse(smooth_mask(
    add(ink_distance, mul(sub(ink_noise, 0.5), 0.91)),
    0.11, 1.28
))
ink = mul(ink, smooth_mask(z, 4.0, 15.5))
ink = mul(ink, remap(ink_noise, 0.20, 0.75, 0.21, 0.58))
base = color_mix(ink, base, (0.012, 0.012, 0.018, 1.0))


# ---------------------------------------------------------------------
# Two staggered rows of annular suckers.
# The same coordinate system covers the proximal geometric bumps.
# ---------------------------------------------------------------------

inner = smooth_mask(inward_weight, 0.17, 0.90)
row_side = sub(
    mul(2.0, smooth_mask(row_x, -0.10, 0.10)), 1.0
)
staggered_phase = sub(row_phase, mul(row_side, 0.16))
phase_distance = absolute(sub(
    scalar('FRACT', sub(staggered_phase, 0.02)), 0.5
))
across_distance = absolute(sub(absolute(row_x), 0.345))

sucker_distance = distance2(
    div(across_distance, 0.272),
    div(phase_distance, 0.308)
)

sucker_mask = mul(
    inverse(smooth_mask(sucker_distance, 0.82, 1.08)),
    inner
)
sucker_rim = mul(
    mul(
        smooth_mask(sucker_distance, 0.34, 0.59),
        inverse(smooth_mask(sucker_distance, 0.75, 1.01))
    ),
    inner
)
sucker_cup = mul(
    inverse(smooth_mask(sucker_distance, 0.19, 0.54)),
    inner
)

inner_flesh = color_mix(
    remap(macro, 0.23, 0.77),
    (0.594, 0.468, 0.311, 1.0),
    (0.796, 0.708, 0.551, 1.0)
)
base = color_mix(
    inner, base, inner_flesh,
    label="Cream inner surfaces of the arms"
)
base = color_mix(
    sucker_mask, base, (0.751, 0.642, 0.466, 1.0)
)
base = color_mix(
    sucker_rim, base, (0.886, 0.799, 0.623, 1.0),
    label="Cream sucker rims"
)
base = color_mix(
    mul(0.88, sucker_cup),
    base, (0.307, 0.197, 0.115, 1.0),
    label="Shallow sucker recesses"
)


# ---------------------------------------------------------------------
# Pale silvery iris, fine radial structure, dark limbus and notched pupil.
# ---------------------------------------------------------------------

eye_y = sub(y, 70.5)
eye_z = sub(z, 0.65)
eye_radius = distance2(eye_y, eye_z)
safe_radius = maximum(eye_radius, 0.001)

eye_direction = combine(
    div(eye_y, safe_radius),
    div(eye_z, safe_radius),
    mul(eye_radius, 0.023)
)

iris_fibres = noise(
    eye_direction, 35.0, 2.9, 0.60, 0.13,
    "Radial iris fibres"
)
iris_cloud = noise(
    eye_direction, 8.2, 2.3, 0.52, 0.20,
    "Subtle iris colour variation"
)

iris = color_mix(
    remap(iris_cloud, 0.20, 0.80),
    (0.300, 0.360, 0.350, 1.0),
    (0.600, 0.620, 0.520, 1.0)
)
iris = color_mix(
    mul(0.75, inverse(smooth_mask(eye_z, -4.9, 1.9))),
    iris, (0.735, 0.566, 0.253, 1.0)
)
iris = color_mix(
    mul(0.51, remap(iris_fibres, 0.23, 0.78)),
    iris, (0.720, 0.700, 0.560, 1.0)
)
iris = color_mix(
    mul(0.47, inverse(remap(iris_fibres, 0.28, 0.69))),
    iris, (0.126, 0.207, 0.211, 1.0)
)

upper_eye = smooth_mask(eye_z, -0.4, 5.0)
iris = color_mix(
    mul(0.86, upper_eye),
    iris, (0.081, 0.017, 0.014, 1.0),
    label="Reddish shading beneath the upper rim"
)

limbus = mul(0.85, smooth_mask(eye_radius, 4.7, 6.3))
iris = color_mix(
    limbus, iris, (0.300, 0.215, 0.165, 1.0)
)

notch_width = add(
    0.13, mul(0.30, maximum(0.0, sub(eye_y, 3.0)))
)
notch = mul(
    smooth_mask(eye_y, 2.95, 3.5),
    inverse(smooth_mask(
        absolute(eye_z), notch_width, add(notch_width, 0.13)
    ))
)
pupil_radius = sub(4.45, mul(0.45, notch))
pupil = inverse(smooth_mask(
    eye_radius, sub(pupil_radius, 0.35), add(pupil_radius, 0.35)
))
iris = color_mix(
    pupil, iris, (0.0015, 0.0022, 0.0029, 1.0),
    label="Black pupil with small anterior notch"
)

eye = smooth_mask(eye_weight, 0.08, 0.88)
base = color_mix(eye, base, iris, label="Flush wet cornea")

# Natural colour darkening in the mantle recess, mouth and funnel.
cavity_tint = combine(
    cavity,
    mul(cavity, add(0.79, mul(0.21, cavity))),
    mul(cavity, add(0.72, mul(0.28, cavity)))
)
base = color_mix(
    1.0, base, cavity_tint, blend='MULTIPLY',
    label="Recessed flesh and cavities"
)


# ---------------------------------------------------------------------
# Uneven wet film and low-amplitude skin relief.
# ---------------------------------------------------------------------

wet_patches = noise(
    vadd(mm, (28.0, -10.7, 11.1)),
    0.079, 3.8, 0.59, 0.28,
    "Uneven water film"
)
wet_fine = noise(
    vadd(mm, (-7.0, 1.0, 18.0)),
    0.61, 2.3, 0.56, 0.10
)

wet = add(mul(0.78, wet_patches), mul(0.22, wet_fine))
rough = remap(wet, 0.34, 0.68, 0.14, 0.350)
rough = add(rough, mul(0.015, pigment_union))
rough = add(rough, mul(0.038, scratches))
rough = add(rough, mul(0.026, sucker_rim))
rough = sub(rough, mul(0.013, fin_edge))
rough = add(mul(rough, inverse(eye)), mul(eye, 0.18))
rough = minimum(0.36, maximum(0.15, rough))

neck_coordinates = vmul(mm, (0.28, 2.45, 0.42))
neck_lines = noise(
    neck_coordinates, 0.88, 3.1, 0.57, 0.31,
    "Fine transverse wrinkles near the collar"
)

fin_coordinates = combine(
    mul(fin_u, 4.2),
    mul(fin_v, 54.0),
    mul(z, 0.13)
)
fin_lines = noise(
    fin_coordinates, 1.08, 2.6, 0.55, 0.25,
    "Delicate wrinkles in the fin membranes"
)

wrinkles = add(
    mul(neck_lines, inverse(fin)),
    mul(fin_lines, fin)
)
wrinkles = mul(
    mul(sub(wrinkles, 0.5), wrinkle_weight),
    inverse(eye)
)

grain = mul(
    sub(fine, 0.5), mul(0.085, inverse(eye))
)
lumps = mul(add(mul(clouds, 5.0), add(mul(long_clouds, 5.0), mul(wet_fine, 1.1))), inverse(eye))
skin_height = add(add(mul(wrinkles, 0.72), grain), add(lumps, mul(mul(fin_fibres, fin), 1.6)))

skin_bump = new_node("ShaderNodeBump", "Fine wet skin relief")
skin_bump.inputs["Strength"].default_value = 0.60
skin_bump.inputs["Distance"].default_value = 0.000105
connect(skin_height, skin_bump.inputs["Height"])

sucker_height = add(
    mul(0.39, sucker_mask),
    sub(mul(0.82, sucker_rim), mul(0.51, sucker_cup))
)
sucker_height = mul(
    sucker_height,
    sub(1.0, mul(0.26, bump_weight))
)

cup_bump = new_node("ShaderNodeBump", "Paired sucker relief")
cup_bump.inputs["Strength"].default_value = 0.78
cup_bump.inputs["Distance"].default_value = 0.000231
connect(sucker_height, cup_bump.inputs["Height"])
connect(skin_bump.outputs["Normal"], cup_bump.inputs["Normal"])

bsdf = new_node("ShaderNodeBsdfPrincipled", "Wet squid skin")
connect(base, bsdf.inputs["Base Color"])
bsdf.inputs["Metallic"].default_value = 0.0
connect(rough, bsdf.inputs["Roughness"])
connect(cup_bump.outputs["Normal"], bsdf.inputs["Normal"])

output = new_node("ShaderNodeOutputMaterial", "Squid surface")
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])


# Arrange the procedural network by connection depth.
depth_cache = {}


def node_depth(n):
    if n in depth_cache:
        return depth_cache[n]

    upstream = [
        link.from_node
        for socket in n.inputs
        for link in socket.links
    ]
    d = 0 if not upstream else 1 + max(
        node_depth(p) for p in upstream
    )
    depth_cache[n] = d
    return d


columns = {}

for n in nodes:
    d = node_depth(n)
    columns.setdefault(d, []).append(n)

max_depth = max(columns)

for d, column in columns.items():
    column_height = 0.0
    positions = []

    for n in column:
        h = 175.0
        if n.bl_idname in {
            "ShaderNodeTexNoise", "ShaderNodeTexVoronoi"
        }:
            h = 365.0
        elif n.bl_idname == "ShaderNodeMapRange":
            h = 265.0
        elif n.bl_idname == "ShaderNodeMixRGB":
            h = 225.0
        elif n.bl_idname == "ShaderNodeBsdfPrincipled":
            h = 530.0
        elif n.bl_idname == "ShaderNodeBump":
            h = 235.0

        positions.append((n, column_height))
        column_height += h

    for n, offset in positions:
        n.location = (
            (d - max_depth) * 235.0,
            column_height * 0.5 - offset
        )

assert len(mesh.materials) == 1
assert len(mesh.loop_triangles) <= 4000
assert len(mesh.uv_layers) == 0
assert max(v.co.y for v in mesh.vertices) <= 0.200001
assert min(v.co.z for v in mesh.vertices) < 0.0

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
