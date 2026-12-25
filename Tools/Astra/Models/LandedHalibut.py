import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(718394)

NAME = "LandedHalibut"
PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp


# ---------------------------------------------------------------------------
# Anatomical profiles in metres
# ---------------------------------------------------------------------------

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def mix(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, center, width):
    return exp(-((x - center) / width) ** 2)


def profile(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    count = len(xs)
    slopes = [
        (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i])
        for i in range(count - 1)
    ]
    tangents = [slopes[0]]

    for i in range(1, count - 1):
        a = slopes[i - 1]
        b = slopes[i]

        if a * b <= 0.0:
            tangents.append(0.0)
        else:
            h0 = xs[i] - xs[i - 1]
            h1 = xs[i + 1] - xs[i]
            w0 = 2.0 * h1 + h0
            w1 = h1 + 2.0 * h0
            tangents.append((w0 + w1) / (w0 / a + w1 / b))

    tangents.append(slopes[-1])

    def evaluate(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]

        lo = 0
        hi = count - 1

        while hi - lo > 1:
            mid = (lo + hi) // 2
            if xs[mid] <= x:
                lo = mid
            else:
                hi = mid

        h = xs[lo + 1] - xs[lo]
        t = (x - xs[lo]) / h
        t2 = t * t
        t3 = t2 * t

        return (
            (2.0 * t3 - 3.0 * t2 + 1.0) * ys[lo]
            + (t3 - 2.0 * t2 + t) * h * tangents[lo]
            + (-2.0 * t3 + 3.0 * t2) * ys[lo + 1]
            + (t3 - t2) * h * tangents[lo + 1]
        )

    return evaluate


# Distance increases from the snout towards the caudal edge.
# The right ocular side is uppermost, dorsal margin towards positive X.

centerline = profile([
    (0.000, -0.0230),
    (0.035, -0.0200),
    (0.100, -0.0155),
    (0.235, -0.0035),
    (0.390,  0.0065),
    (0.500,  0.0075),
    (0.635,  0.0010),
    (0.760, -0.0105),
    (0.860, -0.0230),
    (0.910, -0.0305),
    (1.100, -0.0530),
])

half_width = profile([
    (0.0000, 0.0000),
    (0.0015, 0.0098),
    (0.0040, 0.0165),
    (0.0070, 0.0220),
    (0.0110, 0.0272),
    (0.0160, 0.0318),
    (0.0230, 0.0371),
    (0.0400, 0.0472),
    (0.0600, 0.0575),
    (0.0800, 0.0672),
    (0.0870, 0.0705),
    (0.1050, 0.0785),
    (0.1240, 0.0860),
    (0.1450, 0.0930),
    (0.1800, 0.1030),
    (0.2100, 0.1120),
    (0.2500, 0.1250),
    (0.3100, 0.1440),
    (0.3800, 0.1580),
    (0.4500, 0.1635),
    (0.5000, 0.1625),
    (0.5700, 0.1535),
    (0.6400, 0.1370),
    (0.7100, 0.1140),
    (0.7700, 0.0875),
    (0.8200, 0.0610),
    (0.8550, 0.0440),
    (0.8800, 0.0351),
    (0.9000, 0.0324),
    (0.9100, 0.0330),
])

crown_height = profile([
    (0.0000, 0.0140),
    (0.0015, 0.0185),
    (0.0070, 0.0230),
    (0.0160, 0.0270),
    (0.0400, 0.0355),
    (0.0700, 0.0450),
    (0.1000, 0.0535),
    (0.1300, 0.0610),
    (0.1600, 0.0675),
    (0.2100, 0.0755),
    (0.2700, 0.0835),
    (0.3450, 0.0885),
    (0.4100, 0.0890),
    (0.4800, 0.0855),
    (0.5700, 0.0765),
    (0.6650, 0.0610),
    (0.7500, 0.0448),
    (0.8200, 0.0305),
    (0.8750, 0.0210),
    (0.9100, 0.0180),
])

rim_center = profile([
    (0.0000, 0.0140),
    (0.0070, 0.0130),
    (0.0400, 0.0132),
    (0.0900, 0.0140),
    (0.1500, 0.0150),
    (0.2500, 0.0152),
    (0.4100, 0.0140),
    (0.5800, 0.0120),
    (0.7600, 0.0094),
    (0.8500, 0.0078),
    (0.9100, 0.0072),
])

rim_half_depth = profile([
    (0.0000, 0.0000),
    (0.0015, 0.0017),
    (0.0070, 0.0033),
    (0.0250, 0.0045),
    (0.0800, 0.0051),
    (0.2000, 0.0054),
    (0.4000, 0.0050),
    (0.6500, 0.0039),
    (0.8300, 0.0028),
    (0.9100, 0.0022),
])

jaw_path = profile([
    (0.0000,  0.0010),
    (0.0015,  0.0071),
    (0.0040,  0.0124),
    (0.0070,  0.0144),
    (0.0110,  0.0136),
    (0.0160,  0.0109),
    (0.0230,  0.0069),
    (0.0310,  0.0034),
    (0.0400, -0.0008),
    (0.0500, -0.0060),
    (0.0600, -0.0127),
    (0.0700, -0.0192),
    (0.0800, -0.0243),
    (0.0870, -0.0270),
    (0.0930, -0.0284),
    (0.0990, -0.0281),
    (0.1050, -0.0261),
    (0.1080, -0.0240),
    (0.1110, -0.0215),
    (0.1140, -0.0198),
    (0.1200, -0.0206),
    (0.1310, -0.0250),
    (0.1450, -0.0300),
    (0.1960, -0.0360),
    (0.9100, -0.0360),
])

dorsal_extension = profile([
    (0.070, 0.0000),
    (0.087, 0.0060),
    (0.105, 0.0135),
    (0.145, 0.0245),
    (0.196, 0.0345),
    (0.252, 0.0430),
    (0.310, 0.0540),
    (0.380, 0.0680),
    (0.450, 0.0775),
    (0.490, 0.0765),
    (0.550, 0.0690),
    (0.640, 0.0570),
    (0.720, 0.0465),
    (0.790, 0.0345),
    (0.835, 0.0220),
    (0.857, 0.0120),
    (0.880, 0.0000),
])

anal_extension = profile([
    (0.237, 0.0000),
    (0.252, 0.0090),
    (0.269, 0.0200),
    (0.308, 0.0390),
    (0.380, 0.0615),
    (0.450, 0.0730),
    (0.490, 0.0745),
    (0.550, 0.0690),
    (0.640, 0.0575),
    (0.720, 0.0460),
    (0.790, 0.0340),
    (0.835, 0.0210),
    (0.857, 0.0110),
    (0.880, 0.0000),
])


def side_offset(s, u):
    return (
        -0.0040 * bell(s, 0.051, 0.045) * max(-u, 0.0) ** 2
        -0.0058 * bell(s, 0.185, 0.100) * max(-u, 0.0) ** 2
        -0.0036 * bell(s, 0.332, 0.110) * max(-u, 0.0) ** 2
        +0.0018 * bell(s, 0.126, 0.065) * max(u, 0.0) ** 2
    )


def transverse(s, u):
    return half_width(s) * u + side_offset(s, u)


def transverse_inverse(s, x):
    lo = -1.0
    hi = 1.0

    for _ in range(24):
        mid = 0.5 * (lo + hi)
        if transverse(s, mid) < x:
            lo = mid
        else:
            hi = mid

    return 0.5 * (lo + hi)


def rim_z(s, u, upper):
    a = 1.0 if upper else -1.0
    asymmetry = (
        0.00135 * u * bell(s, 0.225, 0.190)
        + 0.00062 * sin(11.0 * s + 0.5) * u
    )
    return rim_center(s) + asymmetry + a * rim_half_depth(s)


def lateral_x(s):
    return (
        0.0015
        + 0.0435 * bell(s, 0.281, 0.093)
        + 0.0075 * bell(s, 0.190, 0.075)
        - 0.0030 * bell(s, 0.635, 0.175)
    )


def underside_z(s, u):
    floor = (
        0.0100 * (1.0 - smooth(0.000, 0.082, s))
        + 0.00195 * bell(s, 0.240, 0.087)
        + 0.0009 * smooth(0.735, 0.910, s)
    )
    floor *= 1.0 - 0.20 * min(1.0, abs(u))
    q = smooth(0.205, 1.0, abs(u)) ** 1.74
    return mix(floor, rim_z(s, u, False), q)


FISH_EYES = [
    (0.1050, 0.0065, 0.01410, 0.955, -0.13),
    (0.1240, 0.0430, 0.01310, 0.940,  0.16),
]


def jaw_weight(s):
    return (
        smooth(0.0050, 0.0155, s)
        * (1.0 - smooth(0.100, 0.114, s))
    )


def maxilla_radius(s, x):
    axis = (
        -0.0193
        - 0.0018 * bell(s, 0.097, 0.011)
        + 0.0014 * bell(s, 0.111, 0.006)
    )

    return sqrt(
        ((s - 0.0965) / 0.0174) ** 2
        + ((x - axis) / 0.0090) ** 2
    )


def maxilla_shape(s, x):
    return 1.0 - smooth(0.51, 1.13, maxilla_radius(s, x))


def top_z(s, u):
    u = clamp(u, -1.0, 1.0)
    x = transverse(s, u)
    edge = rim_z(s, u, True)

    exponent = (
        0.685
        + 0.287 * smooth(0.080, 0.295, s)
        - 0.085 * smooth(0.715, 0.910, s)
    )

    cross = max(0.0, 1.0 - u * u) ** exponent
    h = edge + (crown_height(s) - edge) * cross

    h += cross * (
        0.00270 * bell(s, 0.365, 0.198) * bell(u, -0.29, 0.34)
        - 0.00130 * bell(s, 0.455, 0.250) * bell(u, 0.48, 0.21)
        + 0.00165 * bell(s, 0.194, 0.085) * bell(u, -0.44, 0.25)
        + 0.00064 * sin(15.4 * s + 1.8 * u) * bell(s, 0.45, 0.29)
        + 0.00085 * bell(s, 0.535, 0.160) * bell(u, 0.185, 0.26)
    )

    h += cross * (
        0.00315 * bell(s, 0.145, 0.043) * bell(x, -0.038, 0.027)
        + 0.00250 * bell(s, 0.083, 0.041) * bell(x, 0.022, 0.023)
        - 0.00140 * bell(s, 0.145, 0.026) * bell(x, 0.010, 0.018)
        + 0.00155 * bell(s, 0.050, 0.032) * bell(x, -0.020, 0.019)
    )

    if s < 0.215:
        for es, ex, radius, aspect, rotation in FISH_EYES:
            r2 = (
                ((s - es) / (radius * 1.65)) ** 2
                + ((x - ex) / (radius * 1.60)) ** 2
            )
            h += 0.00410 * exp(-r2) * cross

        h += (
            0.00175 * bell(s, 0.111, 0.031)
            * bell(x, 0.024, 0.012) * cross
        )

    if s < 0.155:
        dx = x - jaw_path(s)
        mouth = jaw_weight(s)
        margin = 1.0 - smooth(0.83, 1.0, abs(u))

        # The exposed lower jaw projects ahead of the upper lip.
        projecting_jaw = (
            0.00400 * bell(s, 0.012, 0.015)
            * bell(x, -0.0037, 0.0175)
            * (1.0 - smooth(0.018, 0.038, s))
        )

        dentary = (
            0.00390 * bell(dx, -0.0124, 0.0107)
            + 0.00165 * bell(dx, -0.0052, 0.0038)
        )

        # Broad upper lip with a softly rolled section.
        upper_lip = (
            0.00335 * bell(dx, 0.0040, 0.00415)
            + 0.00132 * bell(dx, 0.0091, 0.00610)
        )

        closed_fold = (
            -0.00108 * bell(dx, -0.0002, 0.00150)
            -0.00039 * bell(dx, -0.0017, 0.00300)
        )

        maxillary_bone = (
            0.00223 * bell(dx, 0.0086, 0.0062)
            * bell(s, 0.068, 0.036)
        )

        flap = maxilla_shape(s, x)

        posterior_fold = (
            bell(maxilla_radius(s, x), 1.035, 0.175)
            * smooth(0.094, 0.108, s)
            * (1.0 - smooth(0.115, 0.126, s))
        )

        h += margin * (
            projecting_jaw
            + mouth * (dentary + upper_lip + closed_fold)
            + maxillary_bone
            + 0.00305 * flap
            - 0.00052 * posterior_fold
        )

    h += (
        0.00066 * bell(x, lateral_x(s), 0.010)
        * smooth(0.175, 0.245, s)
        * (1.0 - smooth(0.800, 0.917, s))
    )

    h += (
        0.00132 * bell(s, 0.249, 0.022)
        * bell(x, -0.041, 0.026)
    )

    return h


# ---------------------------------------------------------------------------
# Asymmetric operculum and the shallower anterior plate
# ---------------------------------------------------------------------------

rear_plate_shift = profile([
    (-1.000,  0.0000),
    (-0.965, -0.0140),
    (-0.900, -0.0340),
    (-0.820, -0.0260),
    (-0.710, -0.0120),
    (-0.590,  0.0015),
    (-0.440,  0.0125),
    (-0.270,  0.0183),
    (-0.120,  0.0180),
    ( 0.025,  0.0148),
    ( 0.170,  0.0090),
    ( 0.310, -0.0005),
    ( 0.460, -0.0130),
    ( 0.590, -0.0250),
    ( 0.730, -0.0370),
    ( 0.840, -0.0410),
    ( 0.925, -0.0230),
    ( 1.000,  0.0000),
])


def gill_weight(u):
    return (
        smooth(-0.975, -0.650, u)
        * (1.0 - smooth(0.205, 0.795, u))
        * (0.76 + 0.24 * bell(u, -0.335, 0.38))
    )


def secondary_weight(u):
    return (
        smooth(-0.875, -0.510, u)
        * (1.0 - smooth(0.210, 0.685, u))
        * (0.76 + 0.24 * bell(u, -0.095, 0.36))
    )


def gill_s(s, u):
    if s <= 0.145 or s >= 0.308:
        return s

    rear = rear_plate_shift(u)
    margin = 1.0 - smooth(0.84, 1.0, abs(u))

    anterior = (
        0.80 * rear
        + margin * (
            -0.0068
            + 0.0036 * u
            + 0.0017 * sin(4.7 * u + 0.25)
        )
    )

    if s <= 0.196:
        offset = anterior * (s - 0.145) / 0.051
    elif s <= 0.201:
        offset = anterior
    elif s < 0.211:
        offset = mix(anterior, rear, (s - 0.201) / 0.010)
    elif s <= 0.227:
        offset = rear
    else:
        offset = rear * (1.0 - smooth(0.227, 0.308, s))

    # Only the central part of the free edge slightly overhangs the recess.
    undercut = (
        -0.00234 * bell(s, 0.218, 0.00065)
        * gill_weight(u) ** 2
    )

    return s + offset + undercut


def gill_relief(s, u):
    gw = gill_weight(u)
    sw = secondary_weight(u)

    broad_plate = (
        smooth(0.145, 0.190, s)
        * (1.0 - smooth(0.207, 0.218, s))
    )

    plate_height = (
        0.00135
        + 0.00103 * bell(u, -0.305, 0.45)
        + 0.00023 * sin(7.2 * u + 0.6)
    )

    # The outer face rolls over into a short, shallow return.
    terminal_roll = (
        0.00076 * bell(s, 0.2142, 0.0044)
        + 0.00047 * bell(s, 0.2160, 0.0018)
        - 0.00023 * bell(s, 0.2210, 0.0037)
    )

    # A separate, softer change in plane in front of the operculum.
    anterior_plate = (
        0.00114 * bell(s, 0.1880, 0.0130)
        + 0.00052 * bell(s, 0.1960, 0.0038)
        - 0.00029 * bell(s, 0.2010, 0.0032)
    )

    return (
        gw * (plate_height * broad_plate + terminal_roll)
        + sw * anterior_plate
    )


# ---------------------------------------------------------------------------
# Geometry and bakeable surface fields
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
dermis = []
rays = []
anatomy = []
optic = []
facial = []
tissue = []
operculum = []


def vertex(x, s, z, skin=(1.0, 1.0, 0.0),
           fin=(0.0, 0.0, 0.0),
           detail=(1.0, 0.0, 1.0),
           eye=(0.0, 0.0, 0.0),
           head=(1.0, 1.0, 0.0),
           flesh=(0.0, 0.0, 0.0),
           plate=(0.0, 0.0, 0.0)):
    index = len(vertices)
    vertices.append((x, s - 0.55, z))
    dermis.append(tuple(skin))
    rays.append(tuple(fin))
    anatomy.append(tuple(detail))
    optic.append(tuple(eye))
    facial.append(tuple(head))
    tissue.append(tuple(flesh))
    operculum.append(tuple(plate))
    return index


def face(indices, material=0):
    clean = []

    for index in indices:
        if not clean or index != clean[-1]:
            clean.append(index)

    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()

    if len(clean) >= 3 and len(set(clean)) == len(clean):
        faces.append(tuple(clean))
        face_materials.append(material)


def bridge(a, b, material=0):
    assert len(a) == len(b)

    for i in range(len(a) - 1):
        face((a[i], a[i + 1], b[i + 1], b[i]), material)


def ring_bridge(a, b, material=0):
    assert len(a) == len(b)

    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), material)


def zipper(a, b, ta=None, tb=None):
    if ta is None:
        ta = [i / (len(a) - 1) for i in range(len(a))]
    if tb is None:
        tb = [i / (len(b) - 1) for i in range(len(b))]

    i = 0
    j = 0

    while i < len(a) - 1 or j < len(b) - 1:
        va = ta[i + 1] if i + 1 < len(a) else 1.0e20
        vb = tb[j + 1] if j + 1 < len(b) else 1.0e20

        if abs(va - vb) < 1.0e-8:
            face((a[i], a[i + 1], b[j + 1], b[j]))
            i += 1
            j += 1
        elif va < vb:
            face((a[i], a[i + 1], b[j]))
            i += 1
        else:
            face((a[i], b[j + 1], b[j]))
            j += 1


# ---------------------------------------------------------------------------
# Continuous body, jaw and gill surfaces
# ---------------------------------------------------------------------------

stations = [
    0.0015, 0.004, 0.007, 0.011, 0.016, 0.023, 0.031, 0.040,
    0.050, 0.060, 0.070, 0.080, 0.087, 0.093, 0.099, 0.105,
    0.108, 0.111, 0.114, 0.117, 0.120, 0.124, 0.131, 0.138,
    0.145, 0.153, 0.162, 0.174, 0.185, 0.196, 0.199, 0.201,
    0.206, 0.211, 0.214, 0.216, 0.218, 0.221, 0.227, 0.237,
    0.252, 0.269, 0.287, 0.308, 0.330, 0.355, 0.380, 0.405,
    0.430, 0.457, 0.485, 0.515, 0.545, 0.575, 0.605, 0.635,
    0.665, 0.694, 0.722, 0.748, 0.772, 0.793, 0.812, 0.829,
    0.844, 0.857, 0.869, 0.880, 0.890, 0.900, 0.910,
]

TOP_N = 34
BOTTOM_N = 10

eye_holes = [
    (stations.index(0.080), stations.index(0.124), 16, 23),
    (stations.index(0.105), stations.index(0.145), 23, 30),
]


def head_distribution(s):
    if s >= 0.196:
        return [-cos(PI * i / TOP_N) for i in range(TOP_N + 1)]

    left = transverse(s, -1.0)
    right = transverse(s, 1.0)
    m = clamp(jaw_path(s), left * 0.70, right * 0.76)

    a = min(0.0195, (m - left) * 0.51)
    b = min(0.0160, (right - m) * 0.47)

    orbital_grid = smooth(0.070, 0.080, s)
    x16 = mix(m + b, -0.0124, orbital_grid)

    xs = []

    for i in range(6):
        t = i / 5.0
        f = 0.5 - 0.5 * cos(PI * t)
        xs.append(mix(left, m - a, f))

    xs.extend([
        m - 0.625 * a,
        m - 0.335 * a,
        m - 0.149 * a,
        m - 0.050 * a,
        m,
    ])

    for fraction in (0.075, 0.195, 0.370, 0.595, 0.815, 1.0):
        xs.append(mix(m, x16, fraction))

    x23 = mix(
        x16 + (right - x16) * 0.390,
        0.0253,
        orbital_grid,
    )

    x30 = mix(
        x16 + (right - x16) * 0.775,
        0.0613,
        orbital_grid,
    )

    for i in range(1, 8):
        xs.append(mix(x16, x23, i / 7.0))

    for i in range(1, 8):
        xs.append(mix(x23, x30, i / 7.0))

    for i in range(1, 5):
        xs.append(mix(x30, right, sin(0.5 * PI * i / 4.0)))

    assert len(xs) == TOP_N + 1

    trunk = smooth(0.145, 0.196, s)
    result = []

    for i, x in enumerate(xs):
        regular = -cos(PI * i / TOP_N)
        result.append(mix(transverse_inverse(s, x), regular, trunk))

    result[0] = -1.0
    result[-1] = 1.0

    return result


def inside_eye_vertex(row, col):
    return any(
        r0 < row < r1 and c0 < col < c1
        for r0, r1, c0, c1 in eye_holes
    )


def inside_eye_face(row, col):
    return any(
        r0 <= row < r1 and c0 <= col < c1
        for r0, r1, c0, c1 in eye_holes
    )


top_rows = []
bottom_rows = []
top_u = []
bottom_u = []

for row_index, s0 in enumerate(stations):
    distribution = head_distribution(s0)
    top_u.append(distribution)
    upper = []

    for i, u in enumerate(distribution):
        if inside_eye_vertex(row_index, i):
            upper.append(None)
            continue

        s = gill_s(s0, u)
        x = transverse(s, u)
        z = top_z(s, u) + gill_relief(s0, u)

        gw = gill_weight(u)
        sw = secondary_weight(u)

        # Broad soft occlusion beneath the free edge.
        rear_shadow = gw * (
            0.094 * bell(s0, 0.2185, 0.00265)
            + 0.076 * bell(s0, 0.2220, 0.00680)
            + 0.028 * bell(s0, 0.2270, 0.01100)
        )

        anterior_shadow = sw * (
            0.066 * bell(s0, 0.2010, 0.00330)
            + 0.025 * bell(s0, 0.2050, 0.00670)
        )

        shade = 1.0 - rear_shadow - anterior_shadow

        plate_mask = (
            smooth(0.148, 0.183, s0)
            * (1.0 - smooth(0.211, 0.218, s0))
            * gw
        )

        anterior_mask = (
            smooth(0.145, 0.177, s0)
            * (1.0 - smooth(0.196, 0.202, s0))
            * sw
        )

        edge_mask = (
            gw * bell(s0, 0.2130, 0.0058)
            + 0.52 * sw * bell(s0, 0.1940, 0.0048)
        )

        pale = 0.011 * plate_mask

        mouth = jaw_weight(s0)
        dx = x - jaw_path(s0)
        flap = maxilla_shape(s0, x)

        fold = mouth * (
            0.465 * bell(dx, -0.00014, 0.00165)
            + 0.142 * bell(dx, -0.00165, 0.00385)
        )

        shade *= 1.0 - fold

        posterior_fold = (
            bell(maxilla_radius(s0, x), 1.035, 0.205)
            * smooth(0.094, 0.108, s0)
            * (1.0 - smooth(0.115, 0.126, s0))
        )

        shade *= 1.0 - 0.127 * posterior_fold

        pale += mouth * (
            0.135 * bell(dx, -0.0068, 0.0051)
            + 0.060 * bell(dx, 0.0044, 0.0035)
        )

        pale += 0.068 * flap

        jaw_return = (
            (1.0 - smooth(0.111, 0.245, s0))
            * (1.0 - smooth(-0.60, -0.22, u))
        )

        margin_distance = (
            (x - transverse(s0, -1.0))
            / max(0.0001, -transverse(s0, -1.0))
        )

        canal_strength = (
            smooth(0.161, 0.224, s)
            * (1.0 - smooth(0.861, 0.927, s))
        )

        scale_strength = (
            0.20 + 0.80 * smooth(0.127, 0.267, s)
        ) * (1.0 - 0.48 * smooth(0.80, 1.0, abs(u)))

        shoulder = (
            bell(s, 0.253, 0.025)
            * bell(x, -0.043, 0.024)
        )

        fin_shadow = (
            bell(s, 0.303, 0.054)
            * bell(x, -0.049, 0.033)
        )

        shade *= 1.0 - 0.061 * shoulder - 0.036 * fin_shadow

        upper.append(vertex(
            centerline(s) + x, s, z,
            (1.0, shade, pale),
            (0.0, 0.0, 0.0),
            (x - lateral_x(s), canal_strength, scale_strength),
            head=(x, s, 1.0 - smooth(0.160, 0.265, s)),
            flesh=(margin_distance, jaw_return, fold),
            plate=(plate_mask, anterior_mask, edge_mask),
        ))

    top_rows.append(upper)

    bottom_count = 6 if s0 < 0.237 else BOTTOM_N

    lower = []
    lower_distribution = []

    for i in range(bottom_count + 1):
        u = -cos(PI * i / bottom_count)
        lower_distribution.append(u)

        x = transverse(s0, u)
        z = underside_z(s0, u)

        pigmentation = (
            0.018 + 0.19 * smooth(0.82, 1.0, abs(u))
            + 0.045 * smooth(0.68, 0.91, s0)
        )

        lower.append(vertex(
            centerline(s0) + x, s0, z,
            (pigmentation, 0.995, 0.025),
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 0.36),
        ))

    bottom_rows.append(lower)
    bottom_u.append(lower_distribution)


# Cache the actual triangulated shoulder beneath the folded pectoral.

shoulder_triangles = []


def shoulder_triangle(a, b, c):
    face((a, b, c))

    p0 = vertices[a]
    p1 = vertices[b]
    p2 = vertices[c]

    xmin = min(p0[0], p1[0], p2[0])
    xmax = max(p0[0], p1[0], p2[0])
    ymin = min(p0[1], p1[1], p2[1])
    ymax = max(p0[1], p1[1], p2[1])

    shoulder_triangles.append(
        (p0, p1, p2, xmin, xmax, ymin, ymax)
    )


for j in range(len(stations) - 1):
    for i in range(TOP_N):
        if inside_eye_face(j, i):
            continue

        a = top_rows[j][i]
        b = top_rows[j][i + 1]
        c = top_rows[j + 1][i + 1]
        d = top_rows[j + 1][i]

        if (
            0.221 <= stations[j] <= 0.405
            and top_u[j][i] < 0.10
            and top_u[j][i + 1] > -0.85
        ):
            ac = sum(
                (vertices[a][k] - vertices[c][k]) ** 2
                for k in range(3)
            )

            bd = sum(
                (vertices[b][k] - vertices[d][k]) ** 2
                for k in range(3)
            )

            if ac <= bd:
                shoulder_triangle(a, b, c)
                shoulder_triangle(a, c, d)
            else:
                shoulder_triangle(a, b, d)
                shoulder_triangle(b, c, d)
        else:
            face((a, b, c, d))

    if len(bottom_rows[j]) == len(bottom_rows[j + 1]):
        bridge(bottom_rows[j], bottom_rows[j + 1])
    else:
        zipper(
            bottom_rows[j],
            bottom_rows[j + 1],
            [(u + 1.0) * 0.5 for u in bottom_u[j]],
            [(u + 1.0) * 0.5 for u in bottom_u[j + 1]],
        )

    for side in (-1, 1):
        start = 0.070 if side == 1 else 0.237
        end = 0.880

        if stations[j] >= start and stations[j + 1] <= end:
            continue

        ti = -1 if side == 1 else 0
        bi = -1 if side == 1 else 0

        face((
            top_rows[j][ti], top_rows[j + 1][ti],
            bottom_rows[j + 1][bi], bottom_rows[j][bi],
        ))


snout = vertex(
    centerline(0.0) - 0.0015, 0.0, 0.0140,
    (0.56, 0.97, 0.105),
    detail=(1.0, 0.0, 0.08),
    head=(-0.0015, 0.0, 1.0),
    flesh=(0.014, 0.53, 0.0),
)

front_loop = top_rows[0] + list(reversed(bottom_rows[0]))

for i in range(len(front_loop)):
    face((
        snout,
        front_loop[i],
        front_loop[(i + 1) % len(front_loop)],
    ))


def shoulder_surface(x, s):
    y = s - 0.55
    result = None

    for p0, p1, p2, xmin, xmax, ymin, ymax in shoulder_triangles:
        if x < xmin - 1.0e-8 or x > xmax + 1.0e-8:
            continue
        if y < ymin - 1.0e-8 or y > ymax + 1.0e-8:
            continue

        ax = p1[0] - p0[0]
        ay = p1[1] - p0[1]
        bx = p2[0] - p0[0]
        by = p2[1] - p0[1]

        det = ax * by - ay * bx

        if abs(det) < 1.0e-14:
            continue

        dx = x - p0[0]
        dy = y - p0[1]

        u = (dx * by - dy * bx) / det
        v = (ax * dy - ay * dx) / det

        if u >= -1.0e-6 and v >= -1.0e-6 and u + v <= 1.000001:
            z = (
                p0[2]
                + u * (p1[2] - p0[2])
                + v * (p2[2] - p0[2])
            )

            if result is None or z > result:
                result = z

    if result is None:
        u = transverse_inverse(s, x - centerline(s))
        return top_z(s, u)

    return result


# ---------------------------------------------------------------------------
# Orbital mounds, rounded skin lids and continuous convex corneas
# ---------------------------------------------------------------------------

for eye_index, hole in enumerate(eye_holes):
    r0, r1, c0, c1 = hole
    es, ex, radius, aspect, rotation = FISH_EYES[eye_index]

    boundary = []

    for c in range(c0, c1):
        boundary.append(top_rows[r0][c])

    for r in range(r0, r1):
        boundary.append(top_rows[r][c1])

    for c in range(c1, c0, -1):
        boundary.append(top_rows[r1][c])

    for r in range(r1, r0, -1):
        boundary.append(top_rows[r][c0])

    boundary_angles = []

    for idx in boundary:
        px, py, pz = vertices[idx]
        s = py + 0.55
        local_x = px - centerline(s)

        theta = math.atan2((s - es) / aspect, local_x - ex)

        if boundary_angles:
            while theta < boundary_angles[-1]:
                theta += TAU

        boundary_angles.append(theta)

    sample_count = len(boundary)

    offset = sum(
        angle - TAU * i / sample_count
        for i, angle in enumerate(boundary_angles)
    ) / sample_count

    regular_angles = [
        offset + TAU * i / sample_count
        for i in range(sample_count)
    ]

    def eye_surface(dx, ds):
        s = es + ds
        u = transverse_inverse(s, ex + dx)
        return top_z(s, u)

    center_z = eye_surface(0.0, 0.0)

    slope_x = (
        eye_surface(0.0014, 0.0) - eye_surface(-0.0014, 0.0)
    ) / 0.0028

    slope_s = (
        eye_surface(0.0, 0.0014) - eye_surface(0.0, -0.0014)
    ) / 0.0028

    previous = boundary

    rings = [
        (1.258, 0.00042, 0.990, 0.006, False),
        (1.147, 0.00136, 0.920, 0.009, False),
        (1.055, 0.00175, 0.755, 0.003, False),
        (0.986, 0.00072, 0.490, 0.000, False),
        (0.835, 0.00000, 1.000, 0.000, True),
        (0.602, 0.00000, 1.000, 0.000, True),
        (0.310, 0.00000, 1.000, 0.000, True),
    ]

    corneal_radius = radius * 0.986
    dome_height = 0.00580 if eye_index == 0 else 0.00540

    sphere_radius = (
        corneal_radius * corneal_radius + dome_height * dome_height
    ) / (2.0 * dome_height)

    sphere_base = sqrt(
        max(0.0, sphere_radius ** 2 - corneal_radius ** 2)
    )

    for ring_index, (rf, dz, shade, pale, cornea) in enumerate(rings):
        current = []

        for i in range(sample_count):
            theta = mix(
                boundary_angles[i],
                regular_angles[i],
                smooth(-0.35, 2.75, ring_index),
            )

            deformation = (
                0.025 * sin(theta + 0.8 + eye_index)
                + 0.015 * sin(3.0 * theta - 0.7)
                + 0.009 * cos(5.0 * theta + 0.3)
            ) * (1.0 - smooth(0.0, 3.0, ring_index))

            r = radius * rf * (1.0 + deformation)

            dx = r * cos(theta)
            ds = r * sin(theta) * aspect

            s = es + ds
            x = centerline(s) + ex + dx

            plane = center_z + slope_x * dx + slope_s * ds
            underlying = eye_surface(dx, ds)

            lid_asymmetry = (
                0.00054 * sin(theta - 0.75 + eye_index * 0.4)
                + 0.00019 * sin(3.0 * theta + 1.3)
            ) * (1.0 - smooth(1.0, 3.0, ring_index))

            if cornea:
                cap = sqrt(
                    max(0.0, sphere_radius ** 2 - r ** 2)
                ) - sphere_base

                z = plane + 0.00072 + cap
            else:
                flatten = smooth(-0.20, 3.0, ring_index)
                z = mix(underlying, plane, flatten) + dz + lid_asymmetry

            ox = rf * cos(theta + rotation) / 0.986
            oy = rf * sin(theta + rotation) / 0.986

            lid_shade = shade

            if not cornea:
                lid_shade *= (
                    1.0
                    - 0.080 * bell(rf, 1.045, 0.082)
                    * (0.5 + 0.5 * sin(theta + 0.7))
                )

            current.append(vertex(
                x, s, z,
                (1.0, lid_shade, pale),
                (0.0, 0.0, 0.0),
                (1.0, 0.0, 0.050 if not cornea else 0.0),
                (ox, oy, float(eye_index)),
                (ex + dx, s, 1.0),
                (1.0, 0.0, 0.0),
            ))

        ring_bridge(previous, current, 1 if cornea else 0)
        previous = current

    eye_center = vertex(
        centerline(es) + ex,
        es,
        center_z + 0.00072 + dome_height,
        (1.0, 1.0, 0.0),
        detail=(1.0, 0.0, 0.0),
        eye=(0.0, 0.0, float(eye_index)),
        head=(ex, es, 1.0),
        flesh=(1.0, 0.0, 0.0),
    )

    for i in range(len(previous)):
        face((
            previous[i],
            previous[(i + 1) % len(previous)],
            eye_center,
        ), 1)


# ---------------------------------------------------------------------------
# Dorsal and anal fringes
# ---------------------------------------------------------------------------

def build_fringe(side, start, end, ray_count, extension):
    j0 = stations.index(start)
    j1 = stations.index(end)

    ti = -1 if side == 1 else 0
    bi = -1 if side == 1 else 0

    roots_top = [top_rows[j][ti] for j in range(j0, j1 + 1)]
    roots_bottom = [bottom_rows[j][bi] for j in range(j0, j1 + 1)]

    root_t = [
        (stations[j] - start) / (end - start)
        for j in range(j0, j1 + 1)
    ]

    def phase(t):
        return (
            ray_count * t
            + 0.42 * sin(TAU * t)
            + 0.13 * sin(5.0 * TAU * t)
            + 0.055 * sin(11.0 * TAU * t)
        )

    for k, t in enumerate(root_t):
        for idx in (roots_top[k], roots_bottom[k]):
            rays[idx] = (phase(t), 0.0, 0.0)

    ragged = []

    for k in range(ray_count * 2 + 1):
        tip = random.uniform(-0.00058, 0.00058)

        if k % 2:
            tip -= random.uniform(0.00055, 0.00210)
        else:
            tip += random.uniform(0.00005, 0.00095)

        if random.random() < 0.043:
            tip -= random.uniform(0.0014, 0.0037)

        ragged.append(tip)

    previous_upper = roots_top
    previous_lower = roots_bottom
    previous_t = root_t

    for level, count in (
        (0.185, ray_count // 2),
        (0.565, ray_count),
        (1.000, ray_count * 2),
    ):
        upper = []
        lower = []
        params = []

        for k in range(count + 1):
            t = k / count
            params.append(t)

            if k == 0:
                upper.append(roots_top[0])
                lower.append(roots_bottom[0])
                continue

            if k == count:
                upper.append(roots_top[-1])
                lower.append(roots_bottom[-1])
                continue

            s0 = mix(start, end, t)
            reach = extension(s0)

            end_fade = smooth(0.0, 0.050, t) * (
                1.0 - smooth(0.925, 1.0, t)
            )

            ph = phase(t)

            waviness = (
                0.00175 * sin(23.0 * t + 0.7 * side)
                + 0.00105 * sin(47.0 * t - 0.8)
                + 0.00055 * sin(89.0 * t + 1.9)
            )

            tip_index = int(round(t * ray_count * 2))
            broken_edge = ragged[tip_index] * level ** 4

            reach = max(
                0.0001,
                reach + end_fade * (waviness + broken_edge),
            )

            sweep = (
                0.335 + 0.625 * smooth(0.140, 0.830, s0)
                + 0.052 * sin(15.0 * t + side)
                + 0.025 * sin(34.0 * t - 0.8)
            )

            s = s0 + reach * level * sweep
            xroot = centerline(s0) + transverse(s0, float(side))

            x = xroot + side * reach * level

            x += end_fade * level * (1.0 - level) * (
                0.0030 * sin(18.0 * t + side)
            )

            root_upper = rim_z(s0, float(side), True)
            root_lower = rim_z(s0, float(side), False)

            tip_floor = (
                0.00011
                + 0.00085 * (0.5 + 0.5 * sin(21.0 * t + side)) ** 2
                + 0.00072 * (0.5 + 0.5 * sin(47.0 * t + 1.3)) ** 3
            )

            attenuation = smooth(0.0, 0.14, reach / 0.075)
            tip_floor = mix(root_lower, tip_floor, attenuation)

            zlow = mix(
                root_lower,
                tip_floor,
                1.0 - (1.0 - level) ** 1.38,
            )

            fold = end_fade * (
                0.00180 * sin(17.0 * t + 1.2 * side)
                + 0.00100 * sin(35.0 * t + 0.4)
                + 0.00052 * cos(13.0 * t - 0.5)
            ) * sin(PI * level)

            zlow = max(0.000055, zlow + fold)

            edge_thickness = (
                0.00040 + 0.00017 * (0.5 + 0.5 * cos(TAU * ph))
            )

            thickness = mix(
                edge_thickness,
                root_upper - root_lower,
                (1.0 - level) ** 2.15,
            )

            thickness += (
                0.00058 * (0.5 + 0.5 * cos(TAU * ph))
                * level * (1.0 - level)
            )

            phase_value = ph + level * (
                0.058 * sin(9.0 * t)
                + 0.025 * sin(33.0 * t)
            )

            fin_data = (
                phase_value,
                level,
                smooth(0.025, 0.40, level),
            )

            upper.append(vertex(
                x, s, zlow + thickness,
                (1.0, 0.985, 0.0),
                fin_data,
                (1.0, 0.0, 0.30 * (1.0 - level)),
            ))

            lower.append(vertex(
                x, s, zlow,
                (0.24 + 0.47 * level, 0.955, 0.0),
                fin_data,
                (1.0, 0.0, 0.065),
            ))

        zipper(previous_upper, upper, previous_t, params)
        zipper(previous_lower, lower, previous_t, params)

        previous_upper = upper
        previous_lower = lower
        previous_t = params

    bridge(previous_upper, previous_lower)


build_fringe(1, 0.070, 0.880, 104, dorsal_extension)
build_fringe(-1, 0.237, 0.880, 80, anal_extension)


# ---------------------------------------------------------------------------
# Caudal peduncle and slightly hollow caudal edge
# ---------------------------------------------------------------------------

tail_upper = top_rows[-1]
tail_lower = bottom_rows[-1]

tail_upper_t = [(u + 1.0) * 0.5 for u in top_u[-1]]
tail_lower_t = [(u + 1.0) * 0.5 for u in bottom_u[-1]]

for idx, t in zip(tail_upper, tail_upper_t):
    rays[idx] = (20.0 * t, 0.0, 0.0)

for idx, t in zip(tail_lower, tail_lower_t):
    rays[idx] = (20.0 * t, 0.0, 0.0)

tail_width = profile([
    (0.00, 0.0330),
    (0.14, 0.0375),
    (0.34, 0.0535),
    (0.60, 0.0760),
    (0.82, 0.0945),
    (1.00, 0.1030),
])

tail_damage = [
    random.uniform(-0.00075, 0.00060)
    - (random.uniform(0.00040, 0.00200) if i % 2 else 0.0)
    for i in range(41)
]

tail_damage[0] = 0.0
tail_damage[-1] = 0.0
tail_damage[7] -= 0.0018
tail_damage[31] -= 0.0014

for level, count in [
    (0.14, 22), (0.34, 30), (0.60, 40), (0.82, 40), (1.00, 40)
]:
    upper = []
    lower = []
    params = []

    for k in range(count + 1):
        t = k / count
        params.append(t)

        u = 2.0 * t - 1.0
        a = abs(u)

        ph = (
            20.0 * t
            + 0.19 * sin(TAU * t)
            + 0.07 * sin(3.0 * TAU * t)
        )

        hollow = 0.0195 * (1.0 - a ** 1.65)

        tip_s = 1.100 - hollow - 0.0038 * (1.0 - u) * 0.5
        tip_s -= 0.0018 * bell(u, -0.53, 0.28)

        damage = tail_damage[int(round(t * 40.0))]

        s = mix(0.910, tip_s, level)
        s += damage * level ** 5
        s += 0.0024 * sin(PI * level) * sin(3.0 * u + 0.4)
        s = min(s, 1.100)

        width = tail_width(level)
        x = centerline(s) + width * u

        x += (
            0.00265 * sin(PI * level) * (1.0 - u * u)
            + 0.00135 * level * sin(2.0 * PI * t)
            + 0.00130 * level * level * sin(4.0 * PI * t + 0.4)
        )

        base_lo = underside_z(0.910, u)
        base_hi = top_z(0.910, u)

        tip_z = (
            0.00020
            + 0.00079 * (0.5 + 0.5 * sin(6.8 * u + 0.3)) ** 2
            + 0.00118 * a ** 4
        )

        zlow = mix(base_lo, tip_z, level ** 0.83)

        zlow += (
            0.00130 * sin(PI * level) * sin(5.2 * u - 0.4)
            + 0.00062 * sin(PI * level) * cos(11.0 * u)
        )

        zlow = max(0.00008, zlow)

        thickness = mix(
            0.00049 + 0.00017 * (0.5 + 0.5 * cos(TAU * ph)),
            base_hi - base_lo,
            (1.0 - level) ** 1.74,
        )

        thickness += (
            0.00065 * sin(PI * level)
            * (0.5 + 0.5 * cos(TAU * ph))
        )

        fin_data = (ph, level, smooth(0.040, 0.43, level))

        upper.append(vertex(
            x, s, zlow + thickness,
            (1.0, 0.985, 0.0),
            fin_data,
            (width * u, 0.12 * (1.0 - level), 0.35 * (1.0 - level)),
        ))

        lower.append(vertex(
            x, s, zlow,
            (0.19 + 0.54 * level, 0.96, 0.0),
            fin_data,
            (1.0, 0.0, 0.08),
        ))

    zipper(tail_upper, upper, tail_upper_t, params)
    zipper(tail_lower, lower, tail_lower_t, params)

    face((tail_upper[0], upper[0], lower[0], tail_lower[0]))
    face((tail_upper[-1], upper[-1], lower[-1], tail_lower[-1]))

    tail_upper = upper
    tail_lower = lower
    tail_upper_t = params
    tail_lower_t = params

bridge(tail_upper, tail_lower)


# ---------------------------------------------------------------------------
# Folded ocular pectoral with a softly emerging muscular base
# ---------------------------------------------------------------------------

def build_ocular_pectoral():
    ray_count = 12
    count = ray_count * 2

    levels = [
        0.000, 0.055, 0.115, 0.195, 0.300,
        0.435, 0.585, 0.735, 0.865, 0.950, 1.000,
    ]

    edge_noise = [
        random.uniform(-0.00038, 0.00038)
        - (random.uniform(0.00046, 0.00142) if i % 2 else 0.0)
        for i in range(count + 1)
    ]

    edge_noise[7] -= 0.00085
    edge_noise[17] -= 0.00105

    previous_upper = None
    previous_lower = None

    for q in levels:
        upper = []
        lower = []

        for i in range(count + 1):
            t = i / count

            root_s = (
                0.2390 + 0.0085 * t
                - 0.0034 * sin(PI * t)
            )

            root_x = -0.0600 + 0.0340 * t

            theta = PI * (0.035 + 0.920 * t)

            tip_x = (
                -0.0510
                - 0.0315 * cos(theta)
                - 0.00120 * sin(2.0 * theta)
            )

            tip_s = (
                0.2710
                + 0.0840 * sin(theta)
                + 0.0260 * (1.0 - cos(theta))
                + 0.00155 * sin(3.0 * theta + 0.3)
            )

            damage = edge_noise[i] * q ** 5

            s = mix(root_s, tip_s, q)
            s += damage * sin(theta)
            s += 0.0016 * sin(PI * q) * sin(PI * t)

            xr = mix(root_x, tip_x, q)

            xr -= (
                0.00325 + 0.00335 * t
            ) * sin(PI * q)

            xr += (
                0.00125 * sin(TAU * q)
                * sin(PI * t)
            )

            xr += (
                0.00155 * sin(TAU * q + 0.25)
                * sin(PI * q) * t ** 3
            )

            xr -= damage * cos(theta)
            x = centerline(s) + xr

            surface = shoulder_surface(x, s)

            ph = (
                ray_count * t
                + 0.105 * sin(TAU * t)
                + 0.043 * sin(3.0 * TAU * t)
                + 0.055 * sin(PI * q) * sin(5.2 * t)
            )

            ray_ridge = (0.5 + 0.5 * cos(TAU * ph)) ** 2

            edge_softness = (
                smooth(0.0, 0.155, t)
                * (1.0 - smooth(0.810, 1.0, t))
            )

            emergence = smooth(0.0, 0.285, q)

            root_flesh = (
                0.00275
                * bell(q, 0.205, 0.220)
                * (0.57 + 0.43 * sin(PI * t))
            )

            thickness = (
                0.00032
                + 0.00075 * (1.0 - q) ** 1.10
                + root_flesh
                + 0.00024 * ray_ridge * sin(PI * q)
            )

            thickness *= mix(
                0.43 + 0.57 * edge_softness,
                1.0,
                1.0 - smooth(0.0, 0.39, q),
            )

            fold = (
                0.00066 * sin(PI * q)
                * (0.5 + 0.5 * sin(5.8 * t - 0.48))
                + 0.00017 * sin(PI * q) * cos(12.2 * t + 0.6)
            )

            contact = (
                0.000105
                + fold * (0.25 + 0.75 * edge_softness)
                - 0.000079 * smooth(0.75, 1.0, q)
            )

            buried = (
                -0.00340 * (1.0 - emergence)
                - 0.00036 * (1.0 - edge_softness)
                * (1.0 - smooth(0.10, 0.56, q))
            )

            zlow = surface + buried + contact * emergence
            zhigh = zlow + thickness

            # Taper the root continuously into the muscular shoulder.
            root_blend = 1.0 - smooth(0.055, 0.370, q)

            basal_height = (
                -0.00082
                + 0.00311 * smooth(0.0, 0.225, q)
            ) * (0.53 + 0.47 * edge_softness)

            zhigh = mix(
                zhigh,
                surface + basal_height,
                root_blend,
            )

            zlow = min(zlow, zhigh - 0.00019)

            if q > 0.94:
                zlow -= 0.000055 * smooth(0.94, 1.0, q)

            fin_strength = (
                smooth(0.140, 0.630, q)
                * (0.80 + 0.12 * edge_softness)
            )

            fin_data = (ph, q, fin_strength)

            skin_shade = (
                1.0
                - 0.024 * bell(q, 0.17, 0.15)
                - 0.017 * (1.0 - edge_softness)
                * smooth(0.28, 1.0, q)
            )

            upper.append(vertex(
                x, s, zhigh,
                (1.0, skin_shade, 0.0),
                fin_data,
                (1.0, 0.0, 0.53 * (1.0 - q) ** 1.8),
                flesh=(1.0, 0.0, 0.0),
            ))

            lower.append(vertex(
                x, s, zlow,
                (0.96, 0.915, 0.0),
                fin_data,
                (1.0, 0.0, 0.075),
                flesh=(1.0, 0.0, 0.0),
            ))

        if previous_upper is None:
            bridge(upper, lower)
        else:
            bridge(previous_upper, upper)
            bridge(previous_lower, lower)

            face((
                previous_upper[0], upper[0],
                lower[0], previous_lower[0],
            ))

            face((
                previous_upper[-1], upper[-1],
                lower[-1], previous_lower[-1],
            ))

        previous_upper = upper
        previous_lower = lower

    bridge(previous_upper, previous_lower)


build_ocular_pectoral()


# ---------------------------------------------------------------------------
# Flattened blind-side pectoral
# ---------------------------------------------------------------------------

def build_blind_pectoral():
    count = 12
    levels = (0.0, 0.15, 0.38, 0.67, 0.87, 1.0)

    edge_noise = [
        random.uniform(-0.00043, 0.00043)
        - (random.uniform(0.00040, 0.00135) if i % 2 else 0.0)
        for i in range(count + 1)
    ]

    previous_upper = None
    previous_lower = None

    for q in levels:
        upper = []
        lower = []

        for i in range(count + 1):
            t = i / count
            ph = 8.0 * t + 0.115 * sin(TAU * t)

            root_s = 0.2155 + 0.0160 * t + 0.0035 * sin(PI * t)
            root_x = -0.0610 + 0.0380 * t

            tip_s = (
                0.2780
                + 0.1030 * sin(0.545 * PI * t) ** 0.84
                + 0.0050 * sin(PI * t)
                - 0.0090 * smooth(0.85, 1.0, t)
            )

            tip_x = (
                -0.0765 + 0.0600 * t
                - 0.0070 * sin(PI * t)
                - 0.0030 * t * t
            )

            tip_s = root_s + 0.76 * (tip_s - root_s)
            tip_x = mix(root_x, tip_x, 0.74)

            s = mix(root_s, tip_s, q) + q ** 5 * edge_noise[i]

            xr = mix(root_x, tip_x, q)
            xr -= 0.0091 * sin(PI * q) * (0.34 + 0.66 * (1.0 - t))
            xr += 0.0017 * sin(TAU * q) * sin(PI * t)

            x = centerline(s) + xr
            u = clamp(xr / half_width(s), -0.98, 0.98)

            surface = underside_z(s, u)

            zlow = max(
                0.000025,
                surface - 0.00118 * smooth(0.0, 0.30, q),
            )

            zhigh = zlow + mix(0.00215, 0.00035, q)
            pigmentation = 0.06 + 0.21 * q

            fin_data = (
                ph + 0.041 * sin(PI * q) * sin(5.0 * t),
                q,
                smooth(0.065, 0.40, q) * 0.88,
            )

            upper.append(vertex(
                x, s, zhigh,
                (pigmentation, 0.965, 0.0),
                fin_data,
                (1.0, 0.0, 0.26 * (1.0 - q)),
            ))

            lower.append(vertex(
                x, s, zlow,
                (pigmentation * 0.87, 0.86, 0.0),
                fin_data,
                (1.0, 0.0, 0.06),
            ))

        if previous_upper is None:
            bridge(upper, lower)
        else:
            bridge(previous_upper, upper)
            bridge(previous_lower, lower)

            face((
                previous_upper[0], upper[0],
                lower[0], previous_lower[0],
            ))

            face((
                previous_upper[-1], upper[-1],
                lower[-1], previous_lower[-1],
            ))

        previous_upper = upper
        previous_lower = lower

    bridge(previous_upper, previous_lower)


build_blind_pectoral()


# ---------------------------------------------------------------------------
# Flattened pelvic fin
# ---------------------------------------------------------------------------

def build_pelvic():
    count = 14
    previous_upper = None
    previous_lower = None

    for q in (0.0, 0.17, 0.40, 0.66, 0.86, 1.0):
        upper = []
        lower = []

        for i in range(count + 1):
            t = i / count
            ph = 7.0 * t + 0.055 * sin(TAU * t)

            root_s = 0.190 + 0.031 * t
            tip_s = 0.240 + 0.054 * t + 0.006 * sin(PI * t)

            s = mix(root_s, tip_s, q)

            if i % 2:
                s -= 0.00095 * q ** 4

            root_x = -half_width(root_s) * (0.77 + 0.125 * t)
            tip_x = -0.135 - 0.011 * sin(PI * t) + 0.002 * t

            xr = mix(root_x, tip_x, q)
            xr -= 0.0048 * sin(PI * q)

            x = centerline(s) + xr

            zlow = mix(
                0.0067 + 0.0010 * t,
                0.00009 + 0.00030 * sin(PI * t),
                q ** 0.76,
            )

            zlow += 0.00062 * sin(PI * q) * sin(PI * t)
            thickness = mix(0.0038, 0.00038, q ** 0.75)

            fin_data = (ph, q, smooth(0.0, 0.34, q))

            upper.append(vertex(
                x, s, zlow + thickness,
                (0.87, 0.955, 0.025),
                fin_data,
                (1.0, 0.0, 0.10),
            ))

            lower.append(vertex(
                x, s, zlow,
                (0.25, 0.93, 0.03),
                fin_data,
                (1.0, 0.0, 0.06),
            ))

        if previous_upper is None:
            bridge(upper, lower)
        else:
            bridge(previous_upper, upper)
            bridge(previous_lower, lower)

            face((
                previous_upper[0], upper[0],
                lower[0], previous_lower[0],
            ))

            face((
                previous_upper[-1], upper[-1],
                lower[-1], previous_lower[-1],
            ))

        previous_upper = upper
        previous_lower = lower

    bridge(previous_upper, previous_lower)


build_pelvic()


# ---------------------------------------------------------------------------
# Closed-shell validation, outward winding and exact dimensions
# ---------------------------------------------------------------------------

used = sorted({idx for f in faces for idx in f})
remap = {old: new for new, old in enumerate(used)}

vertices = [vertices[i] for i in used]
dermis = [dermis[i] for i in used]
rays = [rays[i] for i in used]
anatomy = [anatomy[i] for i in used]
optic = [optic[i] for i in used]
facial = [facial[i] for i in used]
tissue = [tissue[i] for i in used]
operculum = [operculum[i] for i in used]

faces = [tuple(remap[i] for i in f) for f in faces]

xmin = min(v[0] for v in vertices)
xmax = max(v[0] for v in vertices)
ymin = min(v[1] for v in vertices)
ymax = max(v[1] for v in vertices)
zmin = min(v[2] for v in vertices)
zmax = max(v[2] for v in vertices)

sx = 0.48 / (xmax - xmin)
sy = 1.10 / (ymax - ymin)
sz = 0.09 / (zmax - zmin)

cx = 0.5 * (xmin + xmax)
cy = 0.5 * (ymin + ymax)

vertices = [
    ((x - cx) * sx, (y - cy) * sy, (z - zmin) * sz)
    for x, y, z in vertices
]

edge_uses = {}

for fi, f in enumerate(faces):
    for k, a in enumerate(f):
        b = f[(k + 1) % len(f)]
        key = (min(a, b), max(a, b))
        edge_uses.setdefault(key, []).append((fi, a < b))

for edge, uses in edge_uses.items():
    if len(uses) != 2:
        raise RuntimeError("Non-manifold surface at edge %s" % (edge,))

neighbors = [[] for _ in faces]

for uses in edge_uses.values():
    (a, da), (b, db) = uses
    opposite = da == db

    neighbors[a].append((b, opposite))
    neighbors[b].append((a, opposite))

flipped = {}
components = []

for start in range(len(faces)):
    if start in flipped:
        continue

    flipped[start] = False
    stack = [start]
    component = []

    while stack:
        fi = stack.pop()
        component.append(fi)

        for other, opposite in neighbors[fi]:
            state = flipped[fi] ^ opposite

            if other not in flipped:
                flipped[other] = state
                stack.append(other)
            elif flipped[other] != state:
                raise RuntimeError("Inconsistent surface topology")

    components.append(component)

for fi, reverse in flipped.items():
    if reverse:
        faces[fi] = tuple(reversed(faces[fi]))

positions = [Vector(p) for p in vertices]

for component in components:
    volume6 = 0.0
    reference = positions[faces[component[0]][0]]

    for fi in component:
        f = faces[fi]
        p0 = positions[f[0]] - reference

        for k in range(1, len(f) - 1):
            p1 = positions[f[k]] - reference
            p2 = positions[f[k + 1]] - reference
            volume6 += p0.dot(p1.cross(p2))

    if volume6 < 0.0:
        for fi in component:
            faces[fi] = tuple(reversed(faces[fi]))

triangle_count = sum(len(f) - 2 for f in faces)

if triangle_count > 12000:
    raise RuntimeError("Triangle budget exceeded: %d" % triangle_count)


# ---------------------------------------------------------------------------
# Procedural Principled material helpers
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True

        self.tree = self.material.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()

        self.serial = 0

        self.output = self.node(
            "ShaderNodeOutputMaterial",
            "Material Output",
        )

        self.bsdf = self.node(
            "ShaderNodeBsdfPrincipled",
            "Wet fish surface",
        )

        self.output.location = (6600, 200)
        self.bsdf.location = (6280, 200)

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"],
        )

        self.geometry = self.node(
            "ShaderNodeNewGeometry",
            "Metric position",
        )

        self.position = self.geometry.outputs["Position"]

    def node(self, kind, label=""):
        n = self.nodes.new(kind)

        if label:
            n.label = label

        col = self.serial // 12
        row = self.serial % 12

        n.location = (-3300 + col * 285, 1500 - row * 260)
        self.serial += 1

        return n

    def put(self, socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = value
        elif isinstance(value, (tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, label=""):
        n = self.node("ShaderNodeMath", label)
        n.operation = operation
        self.put(n.inputs[0], a)

        if b is not None:
            self.put(n.inputs[1], b)

        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def power(self, a, b):
        return self.math("POWER", a, b)

    def range(self, value, a, b, c=0.0, d=1.0, smoothstep=False):
        n = self.node("ShaderNodeMapRange")
        n.clamp = True

        if smoothstep:
            n.interpolation_type = "SMOOTHSTEP"

        self.put(n.inputs[0], value)
        n.inputs[1].default_value = a
        n.inputs[2].default_value = b
        n.inputs[3].default_value = c
        n.inputs[4].default_value = d

        return n.outputs[0]

    def attr(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_type = "GEOMETRY"
        n.attribute_name = name

        split = self.node(
            "ShaderNodeSeparateXYZ",
            name + " components",
        )

        self.links.new(n.outputs["Vector"], split.inputs[0])

        return tuple(split.outputs[i] for i in range(3))

    def scalar_attr(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_type = "GEOMETRY"
        n.attribute_name = name
        return n.outputs["Fac"]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)

        return n.outputs[0]

    def vector(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.58, distortion=0.0,
              vector=None, label=""):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = "3D"

        if hasattr(n, "normalize"):
            n.normalize = True

        self.put(
            n.inputs["Vector"],
            self.position if vector is None else vector,
        )

        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough

        if "Distortion" in n.inputs:
            n.inputs["Distortion"].default_value = distortion

        return n.outputs["Fac"]

    def ramp(self, value, stops, label=""):
        n = self.node("ShaderNodeValToRGB", label)
        cr = n.color_ramp
        cr.interpolation = "B_SPLINE"

        first = cr.elements[0]
        last = cr.elements[1]

        first.position = stops[0][0]
        first.color = (*stops[0][1], 1.0)

        last.position = stops[-1][0]
        last.color = (*stops[-1][1], 1.0)

        for pos, color in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = (*color, 1.0)

        self.put(n.inputs["Fac"], value)

        return n.outputs["Color"]

    def blend(self, a, b, factor, mode="MIX", label=""):
        n = self.node("ShaderNodeMix", label)
        n.data_type = "RGBA"
        n.blend_type = mode
        n.clamp_factor = True
        n.clamp_result = False

        if isinstance(a, tuple) and len(a) == 3:
            a = (*a, 1.0)

        if isinstance(b, tuple) and len(b) == 3:
            b = (*b, 1.0)

        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)

        return n.outputs[2]

    def bump(self, height, strength, distance, previous=None):
        n = self.node("ShaderNodeBump")
        self.put(n.inputs["Strength"], strength)
        n.inputs["Distance"].default_value = distance
        self.put(n.inputs["Height"], height)

        if previous is not None:
            self.put(n.inputs["Normal"], previous)

        return n.outputs["Normal"]

    def finish(self, color, metallic, roughness, normal=None):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)

        return self.material


# ---------------------------------------------------------------------------
# Single bakeable material
# ---------------------------------------------------------------------------

S = Surface("LandedHalibut_WetSkin")

pigment, fold_shade, pale_tissue = S.attr("Dermis")
ray_phase, membrane_distance, fin_influence = S.attr("Rays")
canal_distance, canal_strength, scale_strength = S.attr("Anatomy")
head_x, head_s, head_mask = S.attr("Facial")
margin_distance, jaw_return, mouth_fold = S.attr("Tissue")
plate_mask, anterior_mask, plate_edge = S.attr("Operculum")
ox, oy, eye_number = S.attr("Optic")

cornea_mask = S.scalar_attr("Cornea")
skin_mask = S.sub(1.0, cornea_mask)


# ---------------------------------------------------------------------------
# Mottled ocular skin and ivory blind side
# ---------------------------------------------------------------------------

large = S.noise(
    7.7, 3.6, 0.62, 0.37,
    label="Broad olive fields",
)

middle = S.noise(
    22.0, 4.0, 0.63, 0.48,
    label="Chocolate mottling",
)

small = S.noise(
    68.0, 3.5, 0.61, 0.32,
    label="Subcutaneous pigment",
)

fine = S.noise(
    228.0, 2.6, 0.57, 0.16,
    label="Minute pigment variation",
)

pattern = S.add(
    S.add(S.mul(large, 0.43), S.mul(middle, 0.365)),
    S.add(S.mul(small, 0.165), S.mul(fine, 0.040)),
)

upper_color = S.ramp(pattern, [
    (0.215, (0.0075, 0.0051, 0.0031)),
    (0.327, (0.0130, 0.0086, 0.0045)),
    (0.398, (0.0250, 0.0150, 0.0070)),
    (0.457, (0.0440, 0.0280, 0.0120)),
    (0.505, (0.0695, 0.0520, 0.0205)),
    (0.553, (0.0890, 0.0800, 0.0310)),
    (0.604, (0.1340, 0.1230, 0.0530)),
    (0.669, (0.1970, 0.1730, 0.0840)),
    (0.780, (0.2750, 0.2310, 0.1240)),
], "Dark chocolate through muted olive")

cloud_source = S.add(S.mul(middle, 0.54), S.mul(small, 0.46))

pale_cloud = S.mul(
    S.range(cloud_source, 0.535, 0.725, 0.0, 1.0, True),
    S.range(large, 0.30, 0.67, 0.17, 0.72, True),
)

upper_color = S.blend(
    upper_color,
    (0.210, 0.174, 0.093),
    S.mul(pale_cloud, 0.55),
    label="Diffuse pale mottles",
)

warm_cloud = S.mul(
    S.range(middle, 0.275, 0.510, 1.0, 0.0, True),
    S.range(small, 0.320, 0.615, 0.12, 0.52, True),
)

upper_color = S.blend(
    upper_color,
    (0.0350, 0.0165, 0.0075),
    warm_cloud,
    label="Deep brown pigment patches",
)

olive_variation = S.mul(
    S.range(large, 0.36, 0.68, 0.0, 0.25, True),
    S.range(middle, 0.32, 0.70, 0.3, 1.0, True),
)

upper_color = S.blend(
    upper_color,
    (0.107, 0.111, 0.039),
    olive_variation,
    label="Uneven olive pigmentation",
)

blind_color = S.ramp(
    S.add(S.mul(large, 0.55), S.mul(small, 0.45)),
    [
        (0.18, (0.350, 0.351, 0.304)),
        (0.38, (0.485, 0.495, 0.441)),
        (0.54, (0.627, 0.631, 0.570)),
        (0.71, (0.729, 0.724, 0.659)),
        (0.86, (0.795, 0.778, 0.714)),
    ],
    "Wet ivory blind side",
)

jaw_coords = S.vector(
    "MULTIPLY",
    S.position,
    (1.13, 0.73, 1.0),
)

jaw_clouds = S.noise(
    32.0, 3.7, 0.61, 0.26,
    jaw_coords,
    "Broken pigmentation along the mandible",
)

jaw_fine = S.noise(
    99.0, 2.8, 0.58, 0.16,
    jaw_coords,
    "Fine changes in the white return",
)

margin_warp = S.add(
    S.mul(S.sub(jaw_clouds, 0.5), 0.315),
    S.mul(S.sub(jaw_fine, 0.5), 0.105),
)

irregular_margin = S.add(margin_distance, margin_warp)

white_return = S.mul(
    jaw_return,
    S.range(irregular_margin, -0.036, 0.265, 1.0, 0.0, True),
)

white_return = S.mul(
    white_return,
    S.range(jaw_clouds, 0.23, 0.76, 0.38, 0.79, True),
)

effective_pigment = S.mul(
    pigment,
    S.sub(1.0, white_return),
)

skin_color = S.blend(
    blind_color,
    upper_color,
    effective_pigment,
    label="Soft irregular brown to ivory transition",
)


# ---------------------------------------------------------------------------
# Fleshy fin roots and fine membrane rays
# ---------------------------------------------------------------------------

phase_vector = S.combine(ray_phase, 0.0, 0.0)

ray_variation = S.noise(
    0.66, 2.3, 0.57, 0.0,
    phase_vector,
    "Unequal ray pigmentation",
)

phase_warp = S.mul(S.sub(small, 0.5), 0.145)

wave = S.math(
    "COSINE",
    S.mul(S.add(ray_phase, phase_warp), TAU),
)

wave = S.add(0.5, S.mul(0.5, wave))

ray_core = S.power(wave, 5.5)
ray_broad = S.power(wave, 1.45)

visible_fin = S.mul(
    fin_influence,
    S.range(membrane_distance, 0.040, 0.69, 0.02, 1.0, True),
)

membrane_pattern = S.add(
    S.mul(large, 0.38),
    S.add(S.mul(middle, 0.31), S.mul(ray_variation, 0.31)),
)

membrane = S.ramp(
    membrane_pattern,
    [
        (0.17, (0.024, 0.018, 0.009)),
        (0.36, (0.051, 0.038, 0.017)),
        (0.50, (0.093, 0.075, 0.035)),
        (0.65, (0.154, 0.131, 0.066)),
        (0.84, (0.222, 0.195, 0.111)),
    ],
    "Thin amber olive membrane",
)

membrane = S.blend(
    membrane,
    (0.260, 0.224, 0.139),
    S.mul(
        S.range(membrane_distance, 0.42, 1.0, 0.0, 0.29, True),
        S.range(large, 0.22, 0.74, 0.48, 1.0),
    ),
    label="Light scattering at thin margins",
)

ray_color = S.ramp(
    ray_variation,
    [
        (0.15, (0.018, 0.012, 0.005)),
        (0.38, (0.039, 0.027, 0.011)),
        (0.55, (0.069, 0.052, 0.023)),
        (0.77, (0.125, 0.100, 0.049)),
    ],
    "Pigmented fin rays",
)

membrane = S.blend(
    membrane,
    ray_color,
    S.add(S.mul(ray_broad, 0.235), S.mul(ray_core, 0.545)),
    label="Fine uneven rays",
)

fin_color = S.blend(
    skin_color,
    membrane,
    S.mul(visible_fin, 0.78),
    label="Fleshy fin root and thin distal tissue",
)


# ---------------------------------------------------------------------------
# Lateral sensory canal
# ---------------------------------------------------------------------------

canal_jitter = S.mul(S.sub(small, 0.5), 0.00165)

canal_abs = S.math(
    "ABSOLUTE",
    S.add(canal_distance, canal_jitter),
)

canal_mask = S.mul(
    S.range(canal_abs, 0.00015, 0.00205, 1.0, 0.0, True),
    canal_strength,
)

canal_mask = S.mul(
    canal_mask,
    S.range(fine, 0.25, 0.72, 0.42, 0.97, True),
)

canal_color = S.blend(
    fin_color,
    (0.245, 0.205, 0.104),
    S.mul(canal_mask, 0.48),
    label="Lateral sensory canal",
)


# ---------------------------------------------------------------------------
# Broad gill plate, anterior plate and moist folded lips
# ---------------------------------------------------------------------------

plate_variation = S.range(
    middle, 0.25, 0.74, 0.48, 0.95, True,
)

plate_color = S.blend(
    canal_color,
    (0.118, 0.102, 0.055),
    S.mul(S.mul(plate_mask, plate_variation), 0.165),
    label="Subtle olive opercular bone beneath the skin",
)

plate_color = S.blend(
    plate_color,
    (0.075, 0.052, 0.026),
    S.mul(anterior_mask, 0.095),
    label="Warmer anterior cheek plate",
)

plate_color = S.blend(
    plate_color,
    (0.158, 0.133, 0.076),
    S.mul(
        plate_edge,
        S.range(small, 0.24, 0.76, 0.035, 0.105, True),
    ),
    label="Soft thin tissue at the rolled plate margin",
)

tissue_color = S.blend(
    plate_color,
    (0.292, 0.205, 0.122),
    pale_tissue,
    label="Jaw and opercular tissue",
)

lip_fold_color = S.ramp(
    jaw_clouds,
    [
        (0.15, (0.0100, 0.0052, 0.0028)),
        (0.43, (0.0240, 0.0135, 0.0068)),
        (0.68, (0.0460, 0.0270, 0.0130)),
        (0.85, (0.0700, 0.0430, 0.0210)),
    ],
    "Moist tissue inside the closed jaw",
)

tissue_color = S.blend(
    tissue_color,
    lip_fold_color,
    S.mul(mouth_fold, 0.32),
    label="Soft closed lip fold",
)


def nasal_depression(x, s, rx, rs, tilt):
    dx = S.sub(head_x, x)
    ds = S.sub(head_s, s)

    tx = S.add(dx, S.mul(ds, tilt))

    px = S.mul(tx, 1.0 / rx)
    py = S.mul(ds, 1.0 / rs)

    rr = S.add(S.mul(px, px), S.mul(py, py))

    return S.mul(
        head_mask,
        S.range(rr, 0.045, 1.35, 1.0, 0.0, True),
    )


nostril_a = nasal_depression(
    0.0138, 0.0730, 0.00165, 0.0030, 0.34,
)

nostril_b = nasal_depression(
    0.0227, 0.0810, 0.00135, 0.0024, -0.20,
)

nostrils = S.add(nostril_a, nostril_b)

tissue_color = S.blend(
    tissue_color,
    (0.0090, 0.0055, 0.0025),
    S.mul(nostrils, 0.77),
    label="Nasal openings",
)

shaded_color = S.blend(
    tissue_color,
    fold_shade,
    1.0,
    "MULTIPLY",
    "Soft occlusion inside skin folds",
)


# ---------------------------------------------------------------------------
# Embedded scales and retained water
# ---------------------------------------------------------------------------

scale_coords = S.vector(
    "MULTIPLY",
    S.position,
    (1.10, 0.83, 1.0),
)

scale_warp = S.noise(
    43.0, 2.0, 0.55, 0.0,
    scale_coords,
    "Minute changes in scale direction",
)

warp_amount = S.mul(S.sub(scale_warp, 0.5), 0.0023)

scale_coords = S.vector(
    "ADD",
    scale_coords,
    S.combine(warp_amount, S.mul(warp_amount, 0.48), 0.0),
)

vor = S.node(
    "ShaderNodeTexVoronoi",
    "Embedded microscopic scale edges",
)

vor.voronoi_dimensions = "3D"
vor.feature = "DISTANCE_TO_EDGE"

S.put(vor.inputs["Vector"], scale_coords)
vor.inputs["Scale"].default_value = 570.0

if "Randomness" in vor.inputs:
    vor.inputs["Randomness"].default_value = 0.65

scale_relief = S.range(
    vor.outputs["Distance"],
    0.014, 0.205, 0.0, 1.0, True,
)

scale_relief = S.mul(scale_relief, scale_strength)

micro = S.noise(
    1070.0, 2.2, 0.52, 0.0,
    label="Wet epidermal grain",
)

micro_height = S.add(
    S.mul(scale_relief, 0.68),
    S.mul(micro, 0.32),
)

normal = S.bump(
    micro_height,
    S.mul(skin_mask, 0.225),
    0.000095,
)

ray_height = S.mul(
    S.add(S.mul(ray_core, 0.56), S.mul(ray_broad, 0.44)),
    visible_fin,
)

normal = S.bump(
    ray_height,
    S.mul(skin_mask, 0.34),
    0.00047,
    normal,
)

normal = S.bump(
    canal_mask,
    S.mul(skin_mask, 0.20),
    0.00032,
    normal,
)

normal = S.bump(
    S.sub(1.0, nostrils),
    S.mul(skin_mask, 0.30),
    0.00085,
    normal,
)

slime_coords = S.vector(
    "MULTIPLY",
    S.position,
    (1.32, 0.61, 1.0),
)

slime = S.noise(
    28.0, 3.3, 0.60, 0.33,
    slime_coords,
    "Uneven wet slime film",
)

slime_fine = S.noise(
    115.0, 2.4, 0.56, 0.12,
    slime_coords,
    "Fine variations in retained water",
)

roughness = S.add(
    S.range(slime, 0.22, 0.78, 0.135, 0.253, True),
    S.mul(S.sub(slime_fine, 0.5), 0.069),
)

roughness = S.add(
    roughness,
    S.mul(visible_fin, 0.031),
)

roughness = S.add(
    roughness,
    S.mul(S.sub(1.0, fold_shade), 0.055),
)

roughness = S.add(
    roughness,
    S.mul(plate_edge, 0.023),
)

roughness = S.add(
    roughness,
    S.mul(mouth_fold, 0.034),
)

roughness = S.range(
    roughness,
    0.105, 0.320, 0.105, 0.320,
)


# ---------------------------------------------------------------------------
# Smooth convex eyes with continuous bronze-olive pigmentation
# ---------------------------------------------------------------------------

eye_radius = S.math(
    "SQRT",
    S.add(S.mul(ox, ox), S.mul(oy, oy)),
)

px = S.mul(S.add(ox, 0.038), 0.920)
py = S.mul(S.sub(oy, 0.021), 1.105)

pupil_radius = S.math(
    "SQRT",
    S.add(S.mul(px, px), S.mul(py, py)),
)

iris_coords = S.combine(
    S.add(ox, S.mul(eye_number, 3.63)),
    S.add(oy, S.mul(eye_number, 1.75)),
    S.mul(eye_number, 2.31),
)

iris_cloud = S.noise(
    1.72, 3.3, 0.60, 0.21,
    iris_coords,
    "Diffuse olive iris pigment",
)

iris_grain = S.noise(
    6.8, 2.4, 0.56, 0.12,
    iris_coords,
    "Soft bronze pigment variation",
)

iris_value = S.add(
    S.mul(iris_cloud, 0.73),
    S.mul(iris_grain, 0.27),
)

pupil_edge = S.add(
    pupil_radius,
    S.mul(S.sub(iris_cloud, 0.5), 0.049),
)

pupil_transition = S.range(
    pupil_edge,
    0.548, 0.730, 0.0, 1.0, True,
)

limbal_transition = S.range(
    eye_radius,
    0.765, 1.015, 1.0, 0.0, True,
)

iris_mask = S.mul(
    pupil_transition,
    limbal_transition,
)

iris_mask = S.mul(
    iris_mask,
    S.range(iris_cloud, 0.19, 0.76, 0.70, 0.99, True),
)

iris_color = S.ramp(
    iris_value,
    [
        (0.140, (0.0100, 0.0080, 0.0040)),
        (0.290, (0.0220, 0.0170, 0.0080)),
        (0.400, (0.0420, 0.0340, 0.0145)),
        (0.500, (0.0690, 0.0580, 0.0250)),
        (0.600, (0.0990, 0.0880, 0.0390)),
        (0.710, (0.1430, 0.1270, 0.0630)),
        (0.840, (0.1810, 0.1600, 0.0850)),
    ],
    "Muted bronze olive iris",
)

pupil_color = S.blend(
    (0.00075, 0.00105, 0.00110),
    (0.00310, 0.00385, 0.00335),
    S.mul(iris_cloud, 0.29),
    label="Deep black pupil",
)

eye_color = S.blend(
    pupil_color,
    iris_color,
    iris_mask,
    label="Soft pupil and iris transition",
)

outer_darkening = S.range(
    eye_radius,
    0.846, 1.015, 0.0, 0.65, True,
)

eye_color = S.blend(
    eye_color,
    (0.0070, 0.0071, 0.0049),
    outer_darkening,
    label="Dark tissue beneath the soft lid",
)

eye_metallic = S.mul(
    iris_mask,
    S.range(iris_value, 0.21, 0.81, 0.075, 0.235, True),
)

eye_roughness = S.add(
    0.062,
    S.add(
        S.mul(iris_mask, 0.013),
        S.mul(iris_cloud, 0.012),
    ),
)


# ---------------------------------------------------------------------------
# One Principled surface for the complete fish
# ---------------------------------------------------------------------------

final_color = S.blend(
    shaded_color,
    eye_color,
    cornea_mask,
    label="Skin and clear ocular surface",
)

final_metallic = S.mul(
    cornea_mask,
    eye_metallic,
)

final_roughness = S.add(
    S.mul(roughness, skin_mask),
    S.mul(eye_roughness, cornea_mask),
)

fish_material = S.finish(
    final_color,
    final_metallic,
    final_roughness,
    normal,
)

fish_material.diffuse_color = (0.067, 0.050, 0.021, 1.0)


# ---------------------------------------------------------------------------
# Final unified game mesh
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME + "_Mesh")
mesh.from_pydata(vertices, [], faces)
mesh.materials.append(fish_material)

for polygon in mesh.polygons:
    polygon.material_index = 0
    polygon.use_smooth = True

for attribute_name, values in (
    ("Dermis", dermis),
    ("Rays", rays),
    ("Anatomy", anatomy),
    ("Optic", optic),
    ("Facial", facial),
    ("Tissue", tissue),
    ("Operculum", operculum),
):
    attribute = mesh.attributes.new(
        name=attribute_name,
        type="FLOAT_VECTOR",
        domain="POINT",
    )

    attribute.data.foreach_set(
        "vector",
        [component for value in values for component in value],
    )

cornea_attribute = mesh.attributes.new(
    name="Cornea",
    type="FLOAT",
    domain="FACE",
)

cornea_attribute.data.foreach_set(
    "value",
    [float(value) for value in face_materials],
)

mesh.update(calc_edges=True)

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangle_count
assert len(mesh.loop_triangles) <= 12000
assert len(mesh.uv_layers) == 0
assert len(mesh.materials) == 1

assert abs(max(v[0] for v in vertices) - 0.24) < 1.0e-6
assert abs(min(v[0] for v in vertices) + 0.24) < 1.0e-6
assert abs(max(v[1] for v in vertices) - 0.55) < 1.0e-6
assert abs(min(v[1] for v in vertices) + 0.55) < 1.0e-6
assert abs(max(v[2] for v in vertices) - 0.09) < 1.0e-6
assert abs(min(v[2] for v in vertices)) < 1.0e-6

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
