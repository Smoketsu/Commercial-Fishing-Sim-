import bpy
import bmesh
import mathutils
import math
import random

# Alaska pollock, Gadus chalcogrammus
# Metres. Nose at (0, 0, 0), longitudinal axis +Y, dorsal surface +Z.
# One closed mesh, one opaque Principled material, no UV generation.

random.seed(731942)

pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp

BODY = 0
MOUTH = 1
LIP = 2
EYE = 3
LID = 4
PLATE = 5
FIN = 7
FIN_ROOT = 8

STEP = 0.0125
EYE_Y = 0.0605
EYE_Z = 0.0094
EYE_R = 0.01195

bm = bmesh.new()

detail_layer = bm.faces.layers.float.new("detail")
part_layer = bm.faces.layers.float.new("tissue")

layers = {}

for name in (
    "flank", "edge_tone", "cheek", "ray_coordinate",
    "fin_growth", "root_distance", "fin_margin",
    "fin_family", "lip_depth", "fin_leading",
    "operculum", "gill_recess", "orbital_fold",
    "jaw_plate"
):
    layers[name] = bm.verts.layers.float.new(name)

shells = []
shell = None
hard_edges = []
seam_edges = []
skin_triangles = []
collect_skin = True


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def mix(a, b, t):
    return a + (b - a) * t


def ease(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def sample(table, x):
    if x <= table[0][0]:
        return table[0][1]

    for (x0, a), (x1, b) in zip(table, table[1:]):
        if x <= x1:
            return mix(a, b, (x - x0) / (x1 - x0))

    return table[-1][1]


def smooth_sample(table, x):
    if x <= table[0][0]:
        return table[0][1]

    if x >= table[-1][0]:
        return table[-1][1]

    for i in range(len(table) - 1):
        x0, y0 = table[i]
        x1, y1 = table[i + 1]

        if x0 <= x <= x1:
            xa, ya = table[max(0, i - 1)]
            xb, yb = table[min(len(table) - 1, i + 2)]

            m0 = (y1 - ya) / (x1 - xa)
            m1 = (yb - y0) / (xb - x0)

            t = (x - x0) / (x1 - x0)
            t2 = t * t
            t3 = t2 * t

            return (
                (2.0 * t3 - 3.0 * t2 + 1.0) * y0
                + (t3 - 2.0 * t2 + t) * (x1 - x0) * m0
                + (-2.0 * t3 + 3.0 * t2) * y1
                + (t3 - t2) * (x1 - x0) * m1
            )

    return table[-1][1]


def start_shell():
    global shell
    shell = []
    shells.append(shell)


def vertex(x, y, z, ray=0.0, tone=0.0, flank=None,
           growth=0.0, root=-0.012, margin=0.0,
           family=0.0, cheek=0.0, lip=0.0,
           leading=0.0, operculum=0.0, recess=0.0,
           orbital=0.0, jaw=0.0):

    v = bm.verts.new((x, y, z))

    values = {
        "flank": z / max(0.013, height(y)) if flank is None else flank,
        "edge_tone": tone,
        "cheek": cheek,
        "ray_coordinate": ray,
        "fin_growth": growth,
        "root_distance": root,
        "fin_margin": margin,
        "fin_family": family,
        "lip_depth": lip,
        "fin_leading": leading,
        "operculum": operculum,
        "gill_recess": recess,
        "orbital_fold": orbital,
        "jaw_plate": jaw,
    }

    for key, value in values.items():
        v[layers[key]] = float(value)

    return v


def record_skin(a, b, c):
    ax, ay, az = a.co
    bx, by, bz = b.co
    cx, cy, cz = c.co

    if min(ax, bx, cx) < -0.0000001:
        return

    if min(ay, by, cy) > 0.255:
        return

    den = (by - cy) * (az - cz) + (cz - bz) * (ay - cy)

    if abs(den) < 1.0e-14:
        return

    skin_triangles.append((
        min(ay, by, cy), max(ay, by, cy),
        min(az, bz, cz), max(az, bz, cz),
        ax, ay, az, bx, by, bz, cx, cy, cz, den
    ))


def polygon(vertices, part=BODY, detail=None):
    vs = []

    for v in vertices:
        if not vs or v != vs[-1]:
            vs.append(v)

    if len(vs) > 1 and vs[0] == vs[-1]:
        vs.pop()

    if len(set(vs)) < 3:
        return None

    f = bm.faces.new(vs)
    f.smooth = True
    f[part_layer] = float(part)

    if detail is None:
        y = sum(v.co.y for v in vs) / len(vs)

        if part == EYE:
            detail = 3.95
        elif part in (LID, LIP, MOUTH):
            detail = 3.10
        elif part == PLATE:
            detail = 2.30
        elif part in (FIN, FIN_ROOT):
            detail = 0.96
        else:
            detail = 1.0 + 1.58 * (1.0 - ease(0.105, 0.158, y))

    f[detail_layer] = detail
    shell.append(f)

    if collect_skin and part in (BODY, PLATE):
        for i in range(1, len(vs) - 1):
            record_skin(vs[0], vs[i], vs[i + 1])

    return f


def seam(a, b):
    if a != b:
        seam_edges.append((a, b))


def hard(a, b):
    if a != b:
        hard_edges.append((a, b))


def path_seam(path, closed=False):
    for a, b in zip(path, path[1:]):
        seam(a, b)

    if closed:
        seam(path[-1], path[0])


def path_hard(path, closed=False):
    for a, b in zip(path, path[1:]):
        hard(a, b)

    if closed:
        hard(path[-1], path[0])


def bridge(a, b, part=BODY, closed=True, detail=None):
    assert len(a) == len(b)

    n = len(a)

    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        polygon((a[i], a[j], b[j], b[i]), part, detail)


def cap(ring, center, part=BODY, detail=None):
    for i, a in enumerate(ring):
        polygon((a, ring[(i + 1) % len(ring)], center), part, detail)


def graded_bridge(coarse, fine, indices, part=BODY):
    assert len(coarse) == len(indices)
    assert indices[0] == 0
    assert indices[-1] == len(fine) - 1

    for i in range(len(coarse) - 1):
        a, b = coarse[i], coarse[i + 1]
        j0, j1 = indices[i], indices[i + 1]

        assert j1 > j0

        k = (j0 + j1 - 1) // 2

        for j in range(j0, k):
            polygon((a, fine[j], fine[j + 1]), part)

        polygon((a, fine[k], fine[k + 1], b), part)

        for j in range(k + 1, j1):
            polygon((b, fine[j], fine[j + 1]), part)


def graded_ring(coarse, fine, part=BODY):
    assert len(fine) == 2 * len(coarse)

    for i, a in enumerate(coarse):
        b = coarse[(i + 1) % len(coarse)]
        j = i * 2

        polygon((a, fine[j], fine[j + 1]), part)
        polygon((
            a, fine[j + 1],
            fine[(j + 2) % len(fine)], b
        ), part)


# ---------------------------------------------------------------------------
# Trunk envelope
# ---------------------------------------------------------------------------

WIDTH = [
    (0.0000, 0.0010), (0.0030, 0.0080),
    (0.0080, 0.0110), (0.0180, 0.0144),
    (0.0320, 0.0178), (0.0460, 0.0205),
    (0.0580, 0.0226), (0.0665, 0.0240),
    (0.0750, 0.0254), (0.0845, 0.0269),
    (0.0950, 0.0283), (0.1060, 0.0296),
    (0.1165, 0.0308), (0.1265, 0.0318),
    (0.1375, 0.0326), (0.1500, 0.0333),
    (0.1625, 0.0341), (0.1750, 0.0347),
    (0.1875, 0.0350), (0.2000, 0.0350),
    (0.2125, 0.0348), (0.2375, 0.0340),
    (0.2625, 0.0327), (0.2875, 0.0311),
    (0.3125, 0.0291), (0.3375, 0.0268),
    (0.3625, 0.0243), (0.3875, 0.0216),
    (0.4125, 0.0186), (0.4375, 0.0156),
    (0.4625, 0.0127), (0.4875, 0.0100),
    (0.5000, 0.0088), (0.5125, 0.0077),
    (0.5250, 0.0068), (0.5375, 0.0059),
    (0.5500, 0.0039), (0.5625, 0.0023),
    (0.6000, 0.0002),
]

HEIGHT = [
    (0.0000, 0.0032), (0.0030, 0.0108),
    (0.0080, 0.0156), (0.0180, 0.0213),
    (0.0320, 0.0273), (0.0460, 0.0322),
    (0.0580, 0.0361), (0.0665, 0.0385),
    (0.0750, 0.0408), (0.0845, 0.0430),
    (0.0950, 0.0451), (0.1060, 0.0470),
    (0.1165, 0.0487), (0.1265, 0.0501),
    (0.1375, 0.0514), (0.1500, 0.0527),
    (0.1625, 0.0540), (0.1750, 0.0550),
    (0.1875, 0.0557), (0.2000, 0.0560),
    (0.2125, 0.0560), (0.2250, 0.0558),
    (0.2375, 0.0553), (0.2625, 0.0537),
    (0.2875, 0.0515), (0.3125, 0.0487),
    (0.3375, 0.0454), (0.3625, 0.0417),
    (0.3875, 0.0376), (0.4125, 0.0333),
    (0.4375, 0.0289), (0.4625, 0.0244),
    (0.4875, 0.0199), (0.5000, 0.0177),
    (0.5125, 0.0156), (0.5250, 0.0138),
    (0.5375, 0.0130), (0.5500, 0.0110),
    (0.5625, 0.0080), (0.6000, 0.0050),
]


def width(y):
    return sample(WIDTH, y)


def height(y):
    return sample(HEIGHT, y)


def section_parameters(y):
    jaw = 1.0 - ease(0.058, 0.112, y)
    seam_z = -0.0134 * jaw

    trunk = ease(0.095, 0.175, y) * (
        1.0 - ease(0.420, 0.525, y)
    )

    return jaw, seam_z, trunk


def section_x(y, z):
    h = height(y)
    w = width(y)

    jaw, seam_z, trunk = section_parameters(y)

    if z >= seam_z:
        s = clamp((z - seam_z) / max(0.00001, h - seam_z))

        return (
            w * sqrt(max(0.0, 1.0 - s * s))
            * (1.0 + 0.142 * jaw * s - 0.055 * trunk * s)
        )

    s = clamp((seam_z - z) / max(0.00001, h + seam_z))

    return (
        w * sqrt(max(0.0, 1.0 - s * s))
        * (1.0 - 0.066 * jaw * s + 0.062 * trunk * s)
    )


def regular_side(y):
    h = height(y)
    jaw, seam_z, trunk = section_parameters(y)
    points = []

    for i in range(5):
        s = sin((4 - i) * pi / 8.0)
        z = seam_z + (h - seam_z) * s
        x = section_x(y, z)

        points.append((0.0 if i == 0 else x, z, 0.0))

    for i in range(1, 5):
        s = sin(i * pi / 8.0)
        z = seam_z - (h + seam_z) * s
        x = section_x(y, z)

        points.append((0.0 if i == 4 else x, z, 0.0))

    return points


def skin(y, z):
    best = -1.0

    for rec in skin_triangles:
        ymin, ymax, zmin, zmax = rec[:4]

        if y < ymin - 0.0000002 or y > ymax + 0.0000002:
            continue

        if z < zmin - 0.0000002 or z > zmax + 0.0000002:
            continue

        ax, ay, az, bx, by, bz, cx, cy, cz, den = rec[4:]

        wa = ((by - cy) * (z - cz) + (cz - bz) * (y - cy)) / den
        wb = ((cy - ay) * (z - cz) + (az - cz) * (y - cy)) / den
        wc = 1.0 - wa - wb

        if min(wa, wb, wc) >= -0.00015:
            best = max(best, wa * ax + wb * bx + wc * cx)

    if best >= 0.0:
        return best

    return section_x(y, z)


def make_section(y, profile):
    positive = [
        vertex(x, y, z, cheek=weight)
        for x, z, weight in profile
    ]

    negative = [positive[0]]

    for x, z, weight in profile[1:-1]:
        negative.append(vertex(-x, y, z, cheek=weight))

    negative.append(positive[-1])

    return positive, negative


def section_ring(section):
    return section[0] + list(reversed(section[1][1:-1]))


def section_seams(a, b):
    seam(a[0][0], b[0][0])
    seam(a[0][-1], b[0][-1])


# ---------------------------------------------------------------------------
# Integrated cranial surface
# ---------------------------------------------------------------------------

start_shell()


def jaw_bottom(y):
    return sample([
        (0.0000, 0.0000),
        (0.0065, -0.0094),
        (0.0145, -0.0146),
        (0.0245, -0.0200),
        (0.0350, -0.0252),
        (0.0460, -0.0302),
        (0.0530, -0.0336),
        (0.0610, -0.0368),
        (0.0690, -0.0392),
        (0.0770, -0.0413),
        (0.0850, -0.0431),
        (0.0950, -0.0451),
    ], y)


def cranial_x(y, z):
    h = smooth_sample(HEIGHT, y)
    w = smooth_sample(WIDTH, y)
    low = abs(jaw_bottom(y))

    if z >= 0.0:
        s = clamp(z / max(0.0001, h))

        x = w * sqrt(max(0.0, 1.0 - s * s))
        x *= 1.0 - 0.078 * s * ease(0.022, 0.060, y)

        x *= 1.0 + (
            0.108 * s * (1.0 - ease(0.018, 0.054, y))
        )
    else:
        s = clamp(-z / max(0.0001, low))
        x = w * sqrt(max(0.0, 1.0 - s * s))
        x *= 1.0 - 0.046 * s

    blend_factor = ease(0.074, 0.095, y)
    x = mix(x, section_x(y, z), blend_factor)

    cheek_bone = (
        0.00074
        * exp(-((y - 0.075) / 0.020) ** 2)
        * exp(-((z + 0.0135) / 0.0108) ** 2)
    )

    upper_bone = (
        0.00025
        * exp(-((y - 0.079) / 0.022) ** 2)
        * exp(-((z - 0.019) / 0.010) ** 2)
    )

    cheek_hollow = (
        0.00024
        * exp(-((y - 0.063) / 0.014) ** 2)
        * exp(-((z + 0.022) / 0.008) ** 2)
    )

    return max(0.0, x + cheek_bone + upper_bone - cheek_hollow)


HEAD_Y = [
    0.0350, 0.0410, 0.0460, 0.0530, 0.0610,
    0.0690, 0.0770, 0.0850, 0.0950
]

EYE_TOP = [
    0.0220, 0.0239, 0.0253, 0.0268, 0.0280,
    0.0291, 0.0301, 0.0313, 0.0326
]

EYE_BOTTOM = [
    0.00120, 0.00110, 0.00045, -0.00480, -0.00680,
    -0.00650, -0.00500, -0.00380, -0.00280
]

head_top = [[], []]
head_lower = [[], []]
head_vertical = [[], []]

for j, y in enumerate(HEAD_Y):
    h = height(y)

    crown = vertex(0.0, y, h, flank=1.0)
    chin = vertex(0.0, y, jaw_bottom(y), flank=-1.0)

    for si, side in enumerate((1.0, -1.0)):
        z1 = h * 0.924
        z2 = EYE_TOP[j]

        top = [
            crown,
            vertex(side * cranial_x(y, z1), y, z1),
            vertex(side * cranial_x(y, z2), y, z2),
        ]

        head_top[si].append(top)

        b = EYE_BOTTOM[j]

        lower = [
            vertex(
                side * cranial_x(y, b), y, b,
                cheek=0.12 * ease(0.042, 0.075, y)
            )
        ]

        if j <= 2:
            line = [-0.00170, -0.00202, -0.00232][j]

            depth = [0.00074, 0.00089, 0.00096][j]
            upper_lift = [0.00053, 0.00070, 0.00083][j]

            profiles = [
                (line + 0.00116, 0.00030, 0.00, 0.50),
                (line + 0.00048, upper_lift, 0.10, 1.00),
                (line + 0.000035, 0.00014, 0.53, 0.80),
                (line - 0.00010, -depth, 1.00, 0.24),
                (line - 0.00066, -0.00009, 0.24, 0.04),
            ]

            for z, lift, lip, jaw in profiles:
                lower.append(vertex(
                    side * (cranial_x(y, z) + lift),
                    y, z, lip=lip, jaw=jaw
                ))

        else:
            soft_bone = exp(-((y - 0.070) / 0.020) ** 2)

            z5 = mix(
                -0.0096, -0.0223,
                ease(0.053, 0.095, y)
            )

            for fraction in (0.17, 0.34, 0.51, 0.72, 1.0):
                z = mix(b, z5, fraction)

                lift = (
                    0.00027 * soft_bone
                    * sin(pi * fraction)
                )

                lower.append(vertex(
                    side * (cranial_x(y, z) + lift),
                    y, z,
                    cheek=(0.20 + 0.72 * soft_bone)
                    * sin(pi * fraction * 0.87)
                ))

        z5 = lower[-1].co.z

        for t in (0.23, 0.47, 0.71, 0.91):
            z = mix(z5, jaw_bottom(y), t)

            cheek = (
                exp(-((y - 0.074) / 0.022) ** 2)
                * (1.0 - t) * 0.66
            )

            lower.append(vertex(
                side * cranial_x(y, z), y, z, cheek=cheek
            ))

        lower.append(chin)
        head_lower[si].append(lower)

for si, side in enumerate((1.0, -1.0)):
    for end in (0, 8):
        y = HEAD_Y[end]
        a = EYE_TOP[end]
        b = EYE_BOTTOM[end]

        path = [head_top[si][end][-1]]

        for t in (0.16, 0.33, 0.50, 0.67, 0.84):
            z = mix(a, b, t)

            path.append(vertex(
                side * cranial_x(y, z), y, z,
                cheek=0.11 * ease(0.060, 0.095, y)
            ))

        path.append(head_lower[si][end][0])
        head_vertical[si].append(path)

    for j in range(8):
        bridge(
            head_top[si][j],
            head_top[si][j + 1],
            BODY, False
        )

        a = head_lower[si][j]
        b = head_lower[si][j + 1]

        if j != 2:
            for k in range(10):
                part = BODY

                if j < 2:
                    if k in (2, 3):
                        part = MOUTH
                    elif k == 4:
                        part = LIP

                polygon(
                    (a[k], a[k + 1], b[k + 1], b[k]),
                    part
                )

            if j < 2:
                seam(a[4], b[4])

        else:
            turn_data = [
                [
                    (0.04745, -0.00122, 0.00039, 0.00, 0.55),
                    (0.04763, -0.00170, 0.00083, 0.10, 1.00),
                    (0.04788, -0.00200, 0.00015, 0.48, 0.74),
                    (0.04813, -0.00235, -0.00076, 0.90, 0.23),
                    (0.04842, -0.00299, -0.00007, 0.18, 0.05),
                ],
                [
                    (0.04920, -0.00268, 0.00032, 0.00, 0.38),
                    (0.04940, -0.00305, 0.00049, 0.05, 0.52),
                    (0.04961, -0.00342, 0.00019, 0.19, 0.34),
                    (0.04984, -0.00395, -0.00022, 0.32, 0.14),
                    (0.05014, -0.00488, -0.00001, 0.06, 0.02),
                ],
            ]

            turns = []

            for data in turn_data:
                col = []

                for y, z, lift, lip, jaw in data:
                    col.append(vertex(
                        side * (cranial_x(y, z) + lift),
                        y, z, lip=lip, jaw=jaw,
                        cheek=0.17
                    ))

                turns.append(col)

            d, e = turns

            polygon((a[0], a[1], d[0]), BODY)
            polygon((a[0], d[0], e[0], b[0]), BODY)
            polygon((b[0], e[0], b[1]), BODY)

            paths = [a[1:6], d, e, b[1:6]]

            for p, q in zip(paths, paths[1:]):
                for k in range(4):
                    part = BODY

                    if k in (1, 2):
                        part = MOUTH
                    elif k == 3:
                        part = LIP

                    polygon(
                        (p[k], p[k + 1], q[k + 1], q[k]),
                        part
                    )

                seam(p[3], q[3])

            polygon((a[5], d[4], a[6]), BODY)
            polygon((d[4], e[4], b[6], a[6]), BODY)
            polygon((e[4], b[5], b[6]), BODY)

            for k in range(6, 10):
                polygon(
                    (a[k], a[k + 1], b[k + 1], b[k]),
                    BODY
                )

for j in range(8):
    seam(head_top[0][j][0], head_top[0][j + 1][0])
    seam(head_lower[0][j][-1], head_lower[0][j + 1][-1])


# ---------------------------------------------------------------------------
# Flush 28-sided corneal patches
# ---------------------------------------------------------------------------

for si, side in enumerate((1.0, -1.0)):
    top = [row[-1] for row in head_top[si]]
    bottom = [row[0] for row in head_lower[si]]

    boundary = (
        top
        + head_vertical[si][1][1:-1]
        + list(reversed(bottom))
        + list(reversed(head_vertical[si][0][1:-1]))
    )

    n = len(boundary)
    assert n == 28

    angles = [
        pi * 0.5 + 4.0 * 2.0 * pi / n - i * 2.0 * pi / n
        for i in range(n)
    ]

    def orbital_point(radius, angle, lift, fold=0.0):
        y = EYE_Y + radius * cos(angle)
        z = EYE_Z + radius * sin(angle)
        x = cranial_x(y, z) + lift

        return vertex(
            side * x, y, z,
            orbital=fold,
            tone=max(0.0, sin(angle)) * fold
        )

    transition = []

    for i, v in enumerate(boundary):
        dy = v.co.y - EYE_Y
        dz = v.co.z - EYE_Z

        outer_angle = math.atan2(dz, dy)
        target = angles[i]

        delta = math.atan2(
            sin(outer_angle - target),
            cos(outer_angle - target)
        )

        r = sqrt(dy * dy + dz * dz)
        angle = target + 0.38 * delta
        radius = mix(0.01375, r, 0.43)

        transition.append(orbital_point(radius, angle, 0.0))

    rings = []

    for radius, lift, fold in (
        (0.01375, -0.000025, 0.08),
        (0.01235, -0.000255, 0.84),
        (EYE_R, -0.000285, 1.00),
        (0.00815, 0.000455, 0.00),
    ):
        ring = []

        for angle in angles:
            upper = max(0.0, sin(angle))
            local_lift = lift

            if radius > EYE_R:
                local_lift -= 0.000055 * upper * fold

            ring.append(orbital_point(
                radius, angle, local_lift, fold
            ))

        rings.append(ring)

    inner = [
        orbital_point(0.00412, angles[i], 0.000930)
        for i in range(0, n, 2)
    ]

    center = vertex(
        side * (cranial_x(EYE_Y, EYE_Z) + 0.001095),
        EYE_Y, EYE_Z
    )

    bridge(boundary, transition, BODY)
    bridge(transition, rings[0], BODY)
    bridge(rings[0], rings[1], LID)
    bridge(rings[1], rings[2], LID)
    bridge(rings[2], rings[3], EYE)

    graded_ring(inner, rings[3], EYE)
    cap(inner, center, EYE)

    path_seam(rings[2], True)


def head_end(si, end):
    j = 0 if end == 0 else 8

    return (
        head_top[si][j]
        + head_vertical[si][end][1:-1]
        + head_lower[si][j]
    )


# ---------------------------------------------------------------------------
# Closed mouth and projecting lower jaw
# ---------------------------------------------------------------------------

JAW_ROWS = [
    (0.0065, 0.0100, 0.00000, 0.0141, -0.0094),
    (0.0145, 0.0132, -0.00046, 0.0195, -0.0146),
    (0.0245, 0.0160, -0.00108, 0.0243, -0.0200),
]


def make_jaw_row(row):
    y, w, line, crown, bottom = row

    upper_z = line + 0.00048
    lower_z = line - 0.00066

    top = vertex(0.0, y, crown)
    base = vertex(0.0, y, bottom)

    t = ease(0.0065, 0.035, y)
    sides = []

    for side in (1.0, -1.0):
        upper = [top]
        lower = [base]

        for i in range(1, 5):
            a = pi * i / 8.0
            s, c = sin(a), cos(a)

            z = mix(upper_z, crown, c)
            x = w * s * (1.0 + 0.082 * c * t)

            if i == 4:
                x += 0.00053 * t

            upper.append(vertex(
                side * x, y, z,
                lip=0.10 if i == 4 else 0.0,
                jaw=0.83 if i == 4 else 0.0
            ))

        for i in range(1, 6):
            a = pi * i / 10.0
            s, c = sin(a), cos(a)

            z = mix(lower_z, bottom, c)
            x = w * s * (1.0 - 0.046 * c * t)

            if i == 5:
                x -= 0.00009 * t

            lower.append(vertex(
                side * x, y, z,
                lip=0.21 if i == 5 else 0.0
            ))

        tucked = vertex(
            side * (w + 0.000105 * t),
            y, line + 0.000055,
            lip=0.53, jaw=0.73
        )

        depth = 0.00043 + 0.00031 * t

        crease = vertex(
            side * (w - depth),
            y, line - 0.000105,
            lip=1.0, jaw=0.17
        )

        sides.append((
            upper, lower,
            [upper[-1], tucked, crease, lower[-1]]
        ))

    return sides


def connect_lip_paths(a, b):
    polygon((a[0], a[1], b[1], b[0]), MOUTH)
    polygon((a[1], a[2], b[2], b[1]), MOUTH)
    polygon((a[2], a[3], b[3], b[2]), LIP)

    seam(a[2], b[2])


jaw_rows = [make_jaw_row(row) for row in JAW_ROWS]

for a, b in zip(jaw_rows, jaw_rows[1:]):
    for si in range(2):
        au, al, ap = a[si]
        bu, bl, bp = b[si]

        bridge(au, bu, BODY, False)
        bridge(al, bl, BODY, False)
        connect_lip_paths(ap, bp)

    seam(a[0][0][0], b[0][0][0])
    seam(a[0][1][0], b[0][1][0])

for si in range(2):
    upper, lower, line = jaw_rows[-1][si]
    head = head_end(si, 0)

    assert len(head) == 19

    graded_bridge(
        upper, head[:11], [0, 1, 3, 6, 10]
    )

    bridge(
        lower, list(reversed(head[13:])),
        BODY, False
    )

    connect_lip_paths(line, head[10:14])

seam(jaw_rows[-1][0][0][0], head_top[0][0][0])
seam(jaw_rows[-1][0][1][0], head_lower[0][0][-1])

front_center = [
    vertex(0.0, 0.00165, 0.00102, lip=0.10, jaw=0.83),
    vertex(0.0, 0.00206, 0.00057, lip=0.53, jaw=0.73),
    vertex(0.0, 0.00243, 0.00039, lip=1.00, jaw=0.17),
    vertex(0.0, 0.00000, 0.00000, lip=0.21),
]

front_mid_upper = vertex(0.0, 0.00315, 0.00892)
front_mid_lower = vertex(0.0, 0.00183, -0.00549)

for si, side in enumerate((1.0, -1.0)):
    outer_upper, outer_lower, last_line = jaw_rows[0][si]

    front_paths = [front_center]
    mid_upper = [front_mid_upper]
    mid_lower = [front_mid_lower]

    for i in range(1, 4):
        a = pi * i / 8.0
        q = sin(a)
        c = cos(a)

        x = 0.0100 * q

        upper_z = 0.00048 + 0.00054 * c
        lower_z = -0.00066 * (1.0 - c)

        upper = vertex(
            side * x,
            0.0065 - 0.00485 * c,
            upper_z, lip=0.10, jaw=0.83
        )

        tucked = vertex(
            side * x,
            0.0065 - 0.00444 * c,
            0.000055 + 0.000515 * c,
            lip=0.53, jaw=0.73
        )

        crease = vertex(
            side * (x - 0.00043 * q),
            0.0065 - 0.00407 * c,
            -0.000105 + 0.000495 * c,
            lip=1.0, jaw=0.17
        )

        lower = vertex(
            side * x,
            0.0065 - 0.00650 * c,
            lower_z, lip=0.21
        )

        front_paths.append([upper, tucked, crease, lower])

        mid_upper.append(vertex(
            side * (0.0100 * q * (1.0 + 0.018 * c)),
            0.0065 - 0.00335 * c,
            upper_z + 0.00790 * c
        ))

        mid_lower.append(vertex(
            side * (0.0100 * q * (1.0 - 0.017 * c)),
            0.0065 - 0.00467 * c,
            lower_z - 0.00549 * c
        ))

    front_paths.append(last_line)
    mid_upper.append(outer_upper[-1])
    mid_lower.append(outer_lower[-1])

    front_upper = [p[0] for p in front_paths]
    front_lower = [p[3] for p in front_paths]

    bridge(outer_upper, mid_upper, BODY, False)
    bridge(mid_upper, front_upper, BODY, False)

    graded_bridge(
        mid_lower, outer_lower,
        [0, 1, 2, 4, 5]
    )

    bridge(mid_lower, front_lower, BODY, False)

    for a, b in zip(front_paths, front_paths[1:]):
        connect_lip_paths(a, b)

seam(jaw_rows[0][0][0][0], front_mid_upper)
seam(front_mid_upper, front_center[0])
seam(jaw_rows[0][0][1][0], front_mid_lower)
seam(front_mid_lower, front_center[3])


# ---------------------------------------------------------------------------
# Continuous rounded operculum
# ---------------------------------------------------------------------------

GILL_FRACTIONS = []
GILL_EDGE_Y = []
GILL_WEIGHT = []

for i in range(21):
    if i <= 2:
        s = (1.0, 0.924, 0.840)[i]
        y = (0.1250, 0.1180, 0.1120)[i]
        w = 0.0

    elif i >= 18:
        s = (-0.840, -0.924, -1.0)[i - 18]
        y = (0.1120, 0.1180, 0.1250)[i - 18]
        w = 0.0

    else:
        a = (10 - i) * 1.47 / 7.0

        s = 0.764 * sin(a)
        y = 0.1070 + 0.0326 * cos(a)

        w = ease(0.0, 3.7, 7.0 - abs(i - 10))

    GILL_FRACTIONS.append(s)
    GILL_EDGE_Y.append(y)
    GILL_WEIGHT.append(w)


def make_opercular_section(k):
    positive = []
    negative = []

    for i, (s, edge_y, w) in enumerate(zip(
        GILL_FRACTIONS, GILL_EDGE_Y, GILL_WEIGHT
    )):
        cheek_strength = (
            exp(-((s + 0.19) / 0.49) ** 2)
            * (1.0 - abs(s) ** 3)
        )

        if k == 0:
            y = mix(0.095, edge_y, 0.47)

            lift = (
                0.00051 * cheek_strength
                + 0.00041 * w
            )

            cover = 0.53 * cheek_strength + 0.12 * w
            recess = 0.0
            tone = 0.0

        elif k == 1:
            y = edge_y - mix(0.0033, 0.0019, w)
            lift = 0.00135 * w + 0.00016 * cheek_strength
            cover = 0.91 * w
            recess = 0.0
            tone = 0.025 * w

        elif k == 2:
            y = edge_y
            lift = 0.00134 * w
            cover = 0.97 * w
            recess = 0.065 * w
            tone = 0.12 * w

        elif k == 3:
            y = edge_y + mix(0.0030, -0.00043, w)
            lift = 0.00053 * w
            cover = 0.56 * w
            recess = 0.72 * w
            tone = 0.48 * w

        elif k == 4:
            y = edge_y + mix(0.0060, -0.00208, w)
            lift = -0.00069 * w
            cover = 0.10 * w
            recess = 1.0 * w
            tone = 0.87 * w

        elif k == 5:
            y = edge_y + mix(0.0100, 0.00085, w)
            lift = -0.00094 * w
            cover = 0.0
            recess = 0.63 * w
            tone = 0.36 * w

        else:
            y = edge_y + mix(0.0150, 0.0048, w)
            lift = -0.00010 * w
            cover = 0.0
            recess = 0.022 * w
            tone = 0.0

        z = height(y) * s

        bone = (
            0.00031
            * exp(-((z + 0.003 + (y - 0.104) * 0.28) / 0.010) ** 2)
            * ease(0.091, 0.105, y)
            * (1.0 - ease(0.119, 0.137, y))
        )

        if k <= 1:
            lift += bone

        x = min(0.0348, section_x(y, z) + lift)

        if i in (0, 20):
            x = 0.0

        cheek_value = (
            cheek_strength
            * max(0.0, 1.0 - k / 3.0) * 0.52
        )

        v = vertex(
            x, y, z, flank=s, tone=tone,
            cheek=cheek_value,
            operculum=clamp(cover),
            recess=recess
        )

        positive.append(v)

        if i in (0, 20):
            negative.append(v)
        else:
            negative.append(vertex(
                -x, y, z, flank=s, tone=tone,
                cheek=cheek_value,
                operculum=clamp(cover),
                recess=recess
            ))

    return positive, negative


opercular_sections = [
    make_opercular_section(i) for i in range(7)
]

for si in range(2):
    graded_bridge(
        head_end(si, 1),
        opercular_sections[0][si],
        [
            0, 1, 3, 5, 6, 7, 8, 9, 10,
            11, 12, 13, 14, 15, 16, 17, 18, 19, 20
        ],
        BODY
    )

seam(head_top[0][-1][0], opercular_sections[0][0][0])
seam(head_lower[0][-1][-1], opercular_sections[0][0][-1])

for k, (a, b) in enumerate(zip(
    opercular_sections, opercular_sections[1:]
)):
    for si in range(2):
        for j in range(20):
            local_weight = max(
                GILL_WEIGHT[j], GILL_WEIGHT[j + 1]
            )

            part = PLATE if k <= 2 and 3 <= j <= 16 else BODY
            detail = None

            if k in (3, 4) and local_weight > 0.4:
                detail = 0.72
            elif k == 5 and local_weight > 0.4:
                detail = 1.38

            polygon((
                a[si][j], a[si][j + 1],
                b[si][j + 1], b[si][j]
            ), part, detail)

    section_seams(a, b)

for si in range(2):
    path_seam(opercular_sections[4][si])

    for j in range(6, 14):
        hard(
            opercular_sections[4][si][j],
            opercular_sections[4][si][j + 1]
        )


# ---------------------------------------------------------------------------
# Thirty-one evenly spaced sixteen-sided body stations
# ---------------------------------------------------------------------------

STATIONS = [0.1500 + i * STEP for i in range(31)]

body_sides = [
    make_section(y, regular_side(y)) for y in STATIONS
]

for si in range(2):
    graded_bridge(
        body_sides[0][si],
        opercular_sections[-1][si],
        [0, 1, 4, 7, 10, 13, 16, 19, 20],
        BODY
    )

section_seams(opercular_sections[-1], body_sides[0])

for a, b in zip(body_sides, body_sides[1:]):
    for si in range(2):
        bridge(a[si], b[si], BODY, False)

    section_seams(a, b)

for y, section in zip(STATIONS, body_sides):
    if any(
        abs(y - cut) < 0.000001
        for cut in (0.1500, 0.2875, 0.4250, 0.5250)
    ):
        path_seam(section_ring(section), True)

collect_skin = False


# ---------------------------------------------------------------------------
# Closed fin ribbons
# ---------------------------------------------------------------------------

def uneven_fractions(count, amount=0.22):
    n = (count - 1) // 2

    weights = [
        random.uniform(1.0 - amount, 1.0 + amount)
        for _ in range(n)
    ]

    total = sum(weights)
    anchors = [0.0]
    cumulative = 0.0

    for w in weights:
        cumulative += w
        anchors.append(cumulative / total)

    anchors[-1] = 1.0
    values = []

    for i in range(n):
        values.append(anchors[i])
        values.append(mix(
            anchors[i], anchors[i + 1],
            random.uniform(0.37, 0.63)
        ))

    values.append(1.0)

    return values


def ribbon_section(fractions, fn, growth, family, ray_step=0.5):
    a, b = [], []
    n = len(fractions)

    for j, t in enumerate(fractions):
        support = 1.0 if j % 2 == 0 else 0.0

        p, q, root_distance, margin = fn(t, support, j)

        va = vertex(
            *p, ray=ray_step * j, growth=growth,
            root=root_distance, margin=margin, family=family
        )

        vb = va if j in (0, n - 1) else vertex(
            *q, ray=ray_step * j, growth=growth,
            root=root_distance, margin=margin, family=family
        )

        a.append(va)
        b.append(vb)

    return a, b


def join_ribbon(a, b, part=FIN):
    bridge(a[0], b[0], part, False)
    bridge(a[1], b[1], part, False)

    for j in (0, -1):
        seam(a[0][j], b[0][j])
        hard(a[0][j], b[0][j])


def close_ribbon_root(section):
    a, b = section

    for j in range(len(a) - 1):
        polygon(
            (a[j], a[j + 1], b[j + 1], b[j]),
            FIN_ROOT, 0.42
        )

    for side in (a, b):
        path_seam(side)
        path_hard(side)


def close_ribbon_tip(section, tips):
    for strip in section:
        for j in range(len(tips) - 1):
            polygon((
                strip[j], strip[j + 1],
                tips[j + 1], tips[j]
            ), FIN)

    path_hard(tips)
    path_seam(tips)

    for j in (0, -1):
        hard(section[0][j], tips[j])
        seam(section[0][j], tips[j])


# ---------------------------------------------------------------------------
# Caudal peduncle and slightly hollow tail
# ---------------------------------------------------------------------------

tail_rows = [
    (0.5375, 0.0130, 0.00585, 0.00, 4),
    (0.5500, 0.0222, 0.00360, 0.40, 2),
    (0.5625, 0.0330, 0.00192, 0.72, 1),
    (0.5750, 0.0426, 0.00106, 0.90, 1),
    (0.5875, 0.0493, 0.00059, 1.00, 1),
]

tail_sections = []
tail_fractions = uneven_fractions(33, 0.30)

for k, (y, h, w, flare, stride) in enumerate(tail_rows):
    fractions = tail_fractions[::stride]

    if k == 0:
        fractions = [i / 8.0 for i in range(9)]

    def tail_point(t, support, j):
        q = mix(cos(pi * t), 1.0 - 2.0 * t, flare)
        arch = max(0.0, sin(pi * t))

        z = h * q + 0.00043 * flare * sin(2.0 * pi * t) * arch

        x = flare * arch * (
            0.00072 * sin(4.1 * t + 0.5)
            + 0.00035 * sin(8.5 * t)
        )

        d = w * arch ** (1.0 - 0.43 * flare)

        if stride == 1:
            d *= 1.0 - 0.108 * flare * (1.0 - support)

        root = (
            y - 0.5365
            - 0.0130 * arch ** 1.62
            + 0.0013 * sin(6.1 * t + 0.71)
            + 0.00055 * sin(12.7 * t)
        )

        margin = min(1.0, min(t, 1.0 - t) * 9.0)

        return (x + d, y, z), (x - d, y, z), root, margin

    section = ribbon_section(
        fractions, tail_point,
        (y - 0.5250) / 0.0750, 1.0,
        ray_step=0.5 * stride
    )

    for side in section:
        for v in side:
            v[layers["flank"]] = v.co.z / h

    tail_sections.append(section)

right, left = body_sides[-1]

for side in (right, left):
    for j, v in enumerate(side):
        v[layers["fin_family"]] = 1.0
        v[layers["ray_coordinate"]] = j * 2.0
        v[layers["root_distance"]] = -0.0145
        v[layers["fin_margin"]] = min(1.0, min(j, 8 - j) * 0.8)

bridge(right, tail_sections[0][0], FIN_ROOT, False)
bridge(left, tail_sections[0][1], FIN_ROOT, False)

seam(right[0], tail_sections[0][0][0])
seam(right[-1], tail_sections[0][0][-1])

for i, (a, b) in enumerate(zip(tail_sections, tail_sections[1:])):
    if len(a[0]) != len(b[0]):
        for side_index in range(2):
            graded_bridge(
                a[side_index], b[side_index],
                [j * 2 for j in range(len(a[side_index]))],
                FIN_ROOT if i == 0 else FIN
            )

        for j in (0, -1):
            seam(a[0][j], b[0][j])
            hard(a[0][j], b[0][j])
    else:
        join_ribbon(a, b, FIN)

tail_tips = []

tail_irregularity = [
    random.uniform(-0.00039, 0.00039)
    for _ in range(17)
]

for j, t in enumerate(tail_fractions):
    q = 1.0 - 2.0 * t
    y = 0.6000 - 0.0062 * (1.0 - q * q)

    if j not in (0, 32):
        if j % 2 == 0:
            irregular = tail_irregularity[j // 2]
        else:
            irregular = 0.5 * (
                tail_irregularity[j // 2]
                + tail_irregularity[j // 2 + 1]
            )

            irregular -= random.uniform(0.00010, 0.00066)

        if j == 7:
            irregular -= 0.00142
        elif j == 23:
            irregular -= 0.00186
        elif j == 25:
            irregular -= 0.00042

        y += irregular + 0.00021 * sin(12.5 * t + 0.8)
        y = min(y, 0.59985)

    x = sin(pi * t) * (
        0.00081 * sin(4.1 * t + 0.52)
        + 0.00041 * sin(8.5 * t)
    )

    tail_tips.append(vertex(
        x, y, 0.0525 * q,
        ray=0.5 * j, growth=1.0,
        root=0.049, margin=0.0, family=1.0,
        flank=q
    ))

close_ribbon_tip(tail_sections[-1], tail_tips)


# ---------------------------------------------------------------------------
# Three dorsal and two anal fins
# ---------------------------------------------------------------------------

def median_fin(start, intervals, subdivisions, sign, envelope,
               thickness, phase, family, nick_index=None):
    start_shell()

    count = intervals * subdivisions
    anchors = []

    for interval in range(intervals):
        for sub_index in range(subdivisions):
            local = sub_index / subdivisions

            if sub_index:
                local += random.uniform(-0.20, 0.20) / subdivisions

            anchors.append((interval + local) / intervals)

    anchors.append(1.0)

    fractions = []

    for j in range(count):
        fractions.append(anchors[j])
        fractions.append(mix(
            anchors[j], anchors[j + 1],
            random.uniform(0.365, 0.635)
        ))

    fractions.append(1.0)

    variation = [
        random.uniform(-0.00069, 0.00069)
        for _ in range(count + 1)
    ]

    ray_heights = []

    for j, t in enumerate(anchors):
        delta = (
            0.54 * variation[j]
            + 0.23 * variation[max(0, j - 1)]
            + 0.23 * variation[min(count, j + 1)]
        )

        h = smooth_sample(envelope, t)
        h += delta + 0.00023 * sin(8.7 * t + phase)

        ray_heights.append(max(0.0022, h))

    columns = []

    for j, t in enumerate(fractions):
        y0 = start + STEP * intervals * t
        ym = y0 + STEP
        yt = y0 + 2.0 * STEP

        if j % 2 == 0:
            h = ray_heights[j // 2]
            support = random.uniform(0.66, 1.0)
        else:
            i = j // 2

            f = (t - anchors[i]) / (anchors[i + 1] - anchors[i])
            h = mix(ray_heights[i], ray_heights[i + 1], f)

            dip = random.uniform(0.00008, 0.00057)
            dip *= 0.48 + 0.52 * sin(pi * t)

            if nick_index is not None and i == nick_index:
                dip += random.uniform(0.00110, 0.00152)

            h -= min(dip, h * 0.21)
            support = random.uniform(0.03, 0.28)

        wave = sin(phase + t * pi * 1.48)

        lean = (
            0.00156 * wave
            + 0.00057 * sin(phase + 5.3 * t)
        )

        lean *= 0.65 + 0.35 * sin(pi * t)

        envelope_width = (
            0.41 + 0.59 * max(0.0, sin(pi * t)) ** 0.54
        )

        root_half = thickness * envelope_width * (
            0.965 + 0.035 * support
        )

        mid_half = (
            0.000304 + 0.000162 * support
        ) * envelope_width

        leading = 1.0 - ease(0.0, 0.155, t)
        mid_fraction = 0.51 - 0.045 * leading

        root_z = sign * (height(y0) - 0.00310)
        mid_z = sign * (height(ym) + h * mid_fraction)
        tip_z = sign * (height(yt) + h)

        camber = (
            0.00057 * sin(pi * t + phase)
            + 0.000055 * (1.0 - support)
        )

        mid_x = lean * 0.32 + camber
        tip_x = lean + (1.0 - support) * 0.000059

        coord = 0.5 * j
        margin = min(1.0, min(t, 1.0 - t) * 12.0)

        def fin_vertex(x, y, z, growth, root, margin):
            return vertex(
                x, y, z,
                ray=coord, growth=growth,
                root=root, margin=margin,
                family=family, leading=leading,
                flank=sign * clamp(
                    abs(z) / max(height(y), 0.013), 0.0, 1.0
                )
            )

        columns.append([
            fin_vertex(
                -root_half, y0, root_z, 0.0, -0.00310, margin
            ),
            fin_vertex(
                mid_x - mid_half, ym, mid_z,
                mid_fraction, h * mid_fraction, margin
            ),
            fin_vertex(
                tip_x, yt, tip_z, 1.0, h, 0.0
            ),
            fin_vertex(
                mid_x + mid_half, ym, mid_z,
                mid_fraction, h * mid_fraction, margin
            ),
            fin_vertex(
                root_half, y0, root_z, 0.0, -0.00310, margin
            ),
        ])

    for a, b in zip(columns, columns[1:]):
        for k in range(5):
            m = (k + 1) % 5

            polygon(
                (a[k], a[m], b[m], b[k]),
                FIN_ROOT if k == 4 else FIN,
                0.43 if k == 4 else 0.97
            )

        for k in (0, 2, 4):
            seam(a[k], b[k])
            hard(a[k], b[k])

    for col in (columns[0], columns[-1]):
        polygon((col[0], col[1], col[4]), FIN)
        polygon((col[1], col[3], col[4]), FIN)
        polygon((col[1], col[2], col[3]), FIN)

        path_seam(col, True)
        hard(col[0], col[4])


median_fin(
    0.1500, 4, 3, 1.0,
    [(0.00, 0.0238), (0.12, 0.0290), (0.27, 0.0340),
     (0.45, 0.0284), (0.67, 0.0190), (0.86, 0.0104),
     (1.00, 0.0039)],
    0.00275, 0.74, 2.0, 6
)

median_fin(
    0.2375, 8, 2, 1.0,
    [(0.00, 0.0141), (0.11, 0.0212), (0.27, 0.0252),
     (0.45, 0.0239), (0.69, 0.0196), (0.87, 0.0120),
     (1.00, 0.0046)],
    0.00255, 2.09, 3.0, 11
)

median_fin(
    0.3875, 6, 2, 1.0,
    [(0.00, 0.0115), (0.17, 0.0187), (0.38, 0.0236),
     (0.59, 0.0227), (0.79, 0.0176), (1.00, 0.0054)],
    0.00215, 4.32, 4.0
)

median_fin(
    0.2125, 10, 2, -1.0,
    [(0.00, 0.0107), (0.10, 0.0169), (0.25, 0.0207),
     (0.47, 0.0194), (0.72, 0.0144), (0.90, 0.0085),
     (1.00, 0.0032)],
    0.00245, 1.71, 5.0, 8
)

median_fin(
    0.3750, 7, 2, -1.0,
    [(0.00, 0.0095), (0.16, 0.0159), (0.38, 0.0207),
     (0.60, 0.0192), (0.81, 0.0146), (1.00, 0.0049)],
    0.00205, 5.08, 6.0
)


# ---------------------------------------------------------------------------
# Paired pectoral fins
# ---------------------------------------------------------------------------

def pectoral(side):
    start_shell()

    sections = []
    phase = random.uniform(0.0, 2.0 * pi)
    fractions = uneven_fractions(11, 0.30)

    family = 7.0 if side > 0.0 else 8.0

    rows = [
        (0.1375, -0.0098, 0.0067, -0.0038, 0.00132),
        (0.1500, -0.0091, 0.0103, 0.0002, 0.00196),
        (0.1625, -0.0084, 0.0117, 0.0025, 0.00159),
        (0.1750, -0.0067, 0.0120, 0.0038, 0.00113),
        (0.1875, -0.0042, 0.0111, 0.0044, 0.00085),
        (0.2000, -0.0012, 0.0096, 0.0046, 0.00067),
        (0.2125, 0.0018, 0.0071, 0.0044, 0.00049),
        (0.2250, 0.0045, 0.0040, 0.0041, 0.00034),
    ]

    for k, (y, cz, half, lift, thickness) in enumerate(rows):
        def point(t, support, j):
            q = 1.0 - 2.0 * t
            arch = max(0.0, sin(pi * t))

            z = cz + half * q
            x = section_x(y, z) if k == 0 else skin(y, z)

            x += lift
            x += arch * (
                0.00124 + 0.00049 * sin(phase + k * 0.39)
            )
            x += 0.000070 * arch * (1.0 - support)

            d = thickness * arch ** 0.65 * (
                0.80 + 0.20 * support
            )

            root = (
                y - 0.1486
                - 0.0017 * arch
                + 0.00052 * sin(phase + 4.1 * t)
            )

            return (
                (side * (x + d), y, z),
                (side * (x - d), y, z),
                root,
                min(1.0, min(t, 1.0 - t) * 7.0)
            )

        sections.append(ribbon_section(
            fractions, point, (y - 0.1375) / 0.1025, family
        ))

    close_ribbon_root(sections[0])

    for k, (a, b) in enumerate(zip(sections, sections[1:])):
        join_ribbon(a, b, FIN_ROOT if k == 0 else FIN)

    tips = []

    for j, t in enumerate(fractions):
        y = 0.2400 - 0.0109 * t ** 1.29
        y += 0.00023 * sin(phase + 7.3 * t)

        if j % 2:
            y -= random.uniform(0.00010, 0.00048)

        if side > 0.0 and j == 5:
            y -= 0.00087

        z = 0.00825 - 0.00790 * t + 0.00042 * sin(pi * t)
        x = skin(y, z) + 0.0037 + 0.00068 * sin(pi * t)

        tips.append(vertex(
            side * x, y, z,
            ray=0.5 * j, growth=1.0,
            root=0.073, margin=0.0, family=family
        ))

    close_ribbon_tip(sections[-1], tips)


# ---------------------------------------------------------------------------
# Slender pelvic fins
# ---------------------------------------------------------------------------

def pelvic(side):
    start_shell()

    sections = []
    fractions = uneven_fractions(7, 0.28)

    family = 9.0 if side > 0.0 else 10.0
    phase = random.uniform(0.0, 2.0 * pi)

    rows = [
        (0.1125, 0.0104, -0.0408, 0.0042, 0.00124),
        (0.1250, 0.0127, -0.0461, 0.0061, 0.00132),
        (0.1375, 0.0153, -0.0511, 0.0068, 0.00103),
        (0.1500, 0.0175, -0.0550, 0.0060, 0.00077),
        (0.1625, 0.0190, -0.0578, 0.0049, 0.00055),
        (0.1750, 0.0198, -0.0591, 0.0031, 0.00038),
    ]

    for k, (y, cx, cz, half, thickness) in enumerate(rows):
        def point(t, support, j):
            q = 1.0 - 2.0 * t
            arch = max(0.0, sin(pi * t))

            x = cx + 0.68 * half * q + 0.00072 * arch
            z = cz + 0.733 * half * q + 0.00032 * arch

            d = thickness * arch ** 0.63 * (
                0.79 + 0.21 * support
            )

            root = (
                y - 0.1268
                - 0.0014 * q
                - 0.0014 * arch
                + 0.00051 * sin(phase + 5.6 * t)
            )

            return (
                (side * (x + 0.733 * d), y, z - 0.68 * d),
                (side * (x - 0.733 * d), y, z + 0.68 * d),
                root,
                min(1.0, min(t, 1.0 - t) * 6.0)
            )

        sections.append(ribbon_section(
            fractions, point, (y - 0.1125) / 0.0775, family
        ))

    close_ribbon_root(sections[0])

    for k, (a, b) in enumerate(zip(sections, sections[1:])):
        join_ribbon(a, b, FIN_ROOT if k == 0 else FIN)

    tips = []

    for j, t in enumerate(fractions):
        y = 0.1900 - 0.0110 * t
        y += 0.00018 * sin(phase + 5.2 * t)

        if j % 2:
            y -= random.uniform(0.00010, 0.00046)

        x = 0.0215 - 0.0031 * t
        z = -0.0590 - 0.0040 * t

        tips.append(vertex(
            side * x, y, z,
            ray=0.5 * j, growth=1.0,
            root=0.042, margin=0.0, family=family
        ))

    close_ribbon_tip(sections[-1], tips)


for side in (-1.0, 1.0):
    pectoral(side)
    pelvic(side)


# ---------------------------------------------------------------------------
# Topology, outward normals and triangle budget
# ---------------------------------------------------------------------------

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

for e in bm.edges:
    e.smooth = True

for a, b in hard_edges:
    e = bm.edges.get((a, b))

    if e is not None:
        e.smooth = False

for a, b in seam_edges:
    e = bm.edges.get((a, b))

    if e is not None:
        e.seam = True

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

for faces in shells:
    reference = faces[0].verts[0].co.copy()
    signed_volume = 0.0

    for f in faces:
        vs = list(f.verts)
        p = vs[0].co - reference

        for i in range(1, len(vs) - 1):
            a = vs[i].co - reference
            b = vs[i + 1].co - reference
            signed_volume += p.dot(a.cross(b))

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=faces)

bm.normal_update()

assert all(len(e.link_faces) == 2 for e in bm.edges), (
    "Open mesh boundary"
)

assert all(e.is_contiguous for e in bm.edges), (
    "Inconsistent face winding"
)

assert all(len(v.link_faces) > 0 for v in bm.verts), (
    "Unused vertex"
)

triangle_count = sum(len(f.verts) - 2 for f in bm.faces)

assert triangle_count <= 6000, (
    "Triangle budget exceeded: " + str(triangle_count)
)

mesh = bpy.data.meshes.new("AlaskaPollock")
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert abs(max(v.co.y for v in mesh.vertices) - 0.6000) < 0.000001
assert abs(min(v.co.y for v in mesh.vertices)) < 0.000001
assert mesh.attributes.get("detail") is not None
assert mesh.attributes["detail"].domain == 'FACE'

obj = bpy.data.objects.new("AlaskaPollock", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)

obj["texture_resolution"] = 1024
obj["atlas_coverage_target"] = 0.60
obj["triangle_count"] = len(mesh.loop_triangles)
obj["longitudinal_station_spacing"] = STEP
obj["body_station_count_after_gills"] = 31
obj["body_depth_metres"] = 0.112
obj["body_width_metres"] = 0.070
obj["nose_to_tail_metres"] = 0.600
obj["corneal_boundary_segments"] = 28


# ---------------------------------------------------------------------------
# Single opaque Principled material
# ---------------------------------------------------------------------------

mat = bpy.data.materials.new("AlaskaPollock_WetSkin")
mat.use_nodes = True
mat.diffuse_color = (0.205, 0.201, 0.173, 1.0)

mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_number = 0


def node(kind, label=""):
    global node_number

    n = nodes.new(kind)
    n.label = label

    n.location = (
        -16800 + 238 * (node_number // 34),
        3600 - 194 * (node_number % 34)
    )

    node_number += 1

    return n


def connect(socket, value):
    if isinstance(value, (float, int, tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def calc(operation, a, b=None):
    n = node("ShaderNodeMath")
    n.operation = operation

    connect(n.inputs[0], a)

    if b is not None:
        connect(n.inputs[1], b)

    return n.outputs[0]


def add(a, b):
    return calc('ADD', a, b)


def sub(a, b):
    return calc('SUBTRACT', a, b)


def mul(a, b):
    return calc('MULTIPLY', a, b)


def div(a, b):
    return calc('DIVIDE', a, b)


def absolute(a):
    return calc('ABSOLUTE', a)


def minimum(a, b):
    return calc('MINIMUM', a, b)


def maximum(a, b):
    return calc('MAXIMUM', a, b)


def inverse(a):
    return sub(1.0, a)


def saturate(a):
    return minimum(1.0, maximum(0.0, a))


def square(a):
    return mul(a, a)


def centered(a):
    return sub(a, 0.5)


def lerp_value(a, b, factor):
    return add(a, mul(sub(b, a), factor))


def smooth(value, low, high):
    n = node("ShaderNodeMapRange")

    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHERSTEP'
    n.clamp = True

    connect(n.inputs[0], value)
    connect(n.inputs[1], low)
    connect(n.inputs[2], high)
    connect(n.inputs[3], 0.0)
    connect(n.inputs[4], 1.0)

    return n.outputs[0]


def band(value, low, high, softness):
    return mul(
        smooth(value, low - softness, low + softness),
        inverse(smooth(value, high - softness, high + softness))
    )


def vector(x, y, z):
    n = node("ShaderNodeCombineXYZ")

    connect(n.inputs[0], x)
    connect(n.inputs[1], y)
    connect(n.inputs[2], z)

    return n.outputs[0]


def vector_op(operation, a, b):
    n = node("ShaderNodeVectorMath")
    n.operation = operation

    connect(n.inputs[0], a)
    connect(n.inputs[1], b)

    return n.outputs["Vector"]


def components(value):
    n = node("ShaderNodeSeparateXYZ")

    connect(n.inputs[0], value)

    return n.outputs[0], n.outputs[1], n.outputs[2]


def attribute(name):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name

    return n.outputs["Fac"]


def blend(a, b, factor, label=""):
    n = node("ShaderNodeMix", label)

    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True

    connect(n.inputs[0], factor)
    connect(n.inputs[6], a)
    connect(n.inputs[7], b)

    return n.outputs[2]


def gain(color, factor, label=""):
    n = node("ShaderNodeMix", label)

    n.data_type = 'RGBA'
    n.blend_type = 'MULTIPLY'
    n.clamp_factor = True

    n.inputs[0].default_value = 1.0

    connect(n.inputs[6], color)
    connect(n.inputs[7], factor)

    return n.outputs[2]


def ramp(value, stops, label=""):
    n = node("ShaderNodeValToRGB", label)

    cr = n.color_ramp
    cr.interpolation = 'B_SPLINE'

    stops = sorted(stops, key=lambda p: p[0])

    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = (*stops[0][1], 1.0)

    cr.elements[1].position = stops[-1][0]
    cr.elements[1].color = (*stops[-1][1], 1.0)

    for p, color in stops[1:-1]:
        element = cr.elements.new(p)
        element.color = (*color, 1.0)

    connect(n.inputs[0], value)

    return n.outputs["Color"]


def noise_node(coords, scale=1.0, detail=3.0, roughness=0.56,
               distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'

    connect(n.inputs["Vector"], coords)
    connect(n.inputs["Scale"], scale)
    connect(n.inputs["Detail"], detail)
    connect(n.inputs["Roughness"], roughness)
    connect(n.inputs["Distortion"], distortion)

    return n


def noise(coords, scale=1.0, detail=3.0, roughness=0.56,
          distortion=0.0, label=""):
    return noise_node(
        coords, scale, detail, roughness, distortion, label
    ).outputs["Fac"]


def voronoi(coords, feature='F1', dimensions='3D',
            randomness=0.90, label=""):
    n = node("ShaderNodeTexVoronoi", label)

    n.voronoi_dimensions = dimensions
    n.feature = feature

    if feature in ('F1', 'F2', 'SMOOTH_F1'):
        n.distance = 'EUCLIDEAN'

    connect(n.inputs["Vector"], coords)
    connect(n.inputs["Scale"], 1.0)

    if "Randomness" in n.inputs:
        connect(n.inputs["Randomness"], randomness)

    return n


def edge_cells(coords, randomness=0.90, label=""):
    return voronoi(
        coords, 'DISTANCE_TO_EDGE', '3D',
        randomness, label
    ).outputs["Distance"]


def region(number):
    n = node("ShaderNodeMath")
    n.operation = 'COMPARE'

    connect(n.inputs[0], tissue)

    n.inputs[1].default_value = float(number)
    n.inputs[2].default_value = 0.10

    return n.outputs[0]


coords = node(
    "ShaderNodeTexCoord", "Rest-space position in metres"
).outputs["Object"]

X, Y, Z = components(coords)

tissue = attribute("tissue")
flank = attribute("flank")
edge_tone = attribute("edge_tone")
cheek = attribute("cheek")
operculum = attribute("operculum")
gill_recess = attribute("gill_recess")
orbital_fold = attribute("orbital_fold")
jaw_plate = attribute("jaw_plate")

ray_coordinate = attribute("ray_coordinate")
fin_growth = attribute("fin_growth")
root_distance = attribute("root_distance")
fin_margin = attribute("fin_margin")
fin_family = attribute("fin_family")
lip_depth = attribute("lip_depth")
fin_leading = attribute("fin_leading")

body_mask = region(BODY)
mouth_mask = region(MOUTH)
lip_mask = region(LIP)
eye_mask = region(EYE)
lid_mask = region(LID)
plate_mask = region(PLATE)
fin_mask = region(FIN)
root_mask = region(FIN_ROOT)

skin_mask = maximum(body_mask, plate_mask)
all_fins = maximum(fin_mask, root_mask)

head_mask = inverse(smooth(Y, 0.115, 0.155))

side_field = div(
    X, calc('SQRT', add(square(X), 0.000028))
)


# ---------------------------------------------------------------------------
# Shared tissue and wet-film fields
# ---------------------------------------------------------------------------

broad = noise(
    vector(mul(X, 35.0), mul(Y, 15.0), mul(Z, 29.0)),
    1.0, 3.2, 0.60, 0.47,
    "Broad natural tissue variation"
)

middle = noise(
    vector(mul(X, 73.0), mul(Y, 48.0), mul(Z, 77.0)),
    1.0, 2.9, 0.59, 0.43,
    "Irregular pigment beneath skin"
)

fine = noise(
    coords, 228.0, 2.0, 0.54, 0.20,
    "Fine organic variation"
)

sheen_field = noise(
    vector(
        add(mul(X, 42.0), 7.12),
        add(mul(Y, 31.0), 4.65),
        add(mul(Z, 58.0), 2.04)
    ),
    1.0, 3.1, 0.58, 0.43,
    "Variation in silver sheen"
)


# ---------------------------------------------------------------------------
# Longitudinal pollock marbling
#
# The flank coordinate follows the local depth of each body section.
# Longitudinal compression increases gradually toward the peduncle.
# All pigment shapes are continuous, nonperiodic, warped noise fields.
# The two flanks sample different parts of the same pigment volume.
# ---------------------------------------------------------------------------

tail_parameter = maximum(0.0, sub(Y, 0.178))

pattern_length = add(
    Y,
    add(
        mul(square(tail_parameter), 1.38),
        mul(
            mul(square(tail_parameter), tail_parameter),
            1.72
        )
    )
)

pattern_side = mul(
    side_field,
    add(1.47, mul(inverse(smooth(flank, 0.76, 0.995)), 1.36))
)

flow_noise = noise_node(
    vector(
        add(mul(pattern_length, 7.7), 4.715),
        add(mul(flank, 1.73), 8.163),
        add(pattern_side, 12.317)
    ),
    1.0, 2.5, 0.56, 0.27,
    "Longitudinal drift of the pigment"
)

flow_x, flow_z, flow_depth = components(
    flow_noise.outputs["Color"]
)

secondary_flow = noise_node(
    vector(
        add(mul(pattern_length, 22.6), 17.43),
        add(mul(flank, 4.82), 3.19),
        add(mul(pattern_side, 1.47), 24.63)
    ),
    1.0, 2.7, 0.58, 0.33,
    "Unequal branching along the upper flank"
)

branch_x, branch_z, branch_depth = components(
    secondary_flow.outputs["Color"]
)

edge_warp = noise_node(
    vector(
        add(mul(pattern_length, 67.0), 9.71),
        add(mul(flank, 9.65), 28.32),
        add(mul(pattern_side, 2.17), 11.48)
    ),
    1.0, 2.3, 0.58, 0.27,
    "Fine fraying at marbled pigment edges"
)

fray_x, fray_z, fray_depth = components(
    edge_warp.outputs["Color"]
)

flow_u = add(
    pattern_length,
    add(
        mul(centered(flow_x), 0.0240),
        add(
            mul(centered(branch_x), 0.0063),
            mul(centered(fray_x), 0.00165)
        )
    )
)

flow_v = add(
    flank,
    add(
        mul(centered(flow_z), 0.405),
        add(
            mul(centered(branch_z), 0.173),
            mul(centered(fray_z), 0.057)
        )
    )
)

flow_w = add(
    pattern_side,
    add(
        mul(centered(flow_depth), 0.58),
        mul(centered(branch_depth), 0.29)
    )
)

long_cloud = noise(
    vector(
        add(mul(flow_u, 12.1), 31.27),
        add(mul(flow_v, 3.26), 6.91),
        add(flow_w, 19.74)
    ),
    1.0, 3.0, 0.58, 0.36,
    "Long uneven olive and tan pigment fields"
)

marble_grain = noise(
    vector(
        add(mul(flow_u, 39.2), 7.94),
        add(mul(flow_v, 8.7), 21.37),
        add(mul(flow_w, 1.43), 2.64)
    ),
    1.0, 2.7, 0.57, 0.37,
    "Elongated feathering within the marbling"
)

marble_fray = noise(
    vector(
        add(mul(flow_u, 89.0), 16.63),
        add(mul(flow_v, 13.2), 8.27),
        add(mul(flow_w, 2.08), 40.13)
    ),
    1.0, 2.1, 0.57, 0.24,
    "Soft irregular pigment erosion"
)

shared_erosion = add(
    mul(centered(marble_grain), 0.155),
    add(
        mul(centered(marble_fray), 0.080),
        mul(centered(fray_depth), 0.044)
    )
)


def marbled_band(center, half_width, wander,
                 longitudinal_frequency, vertical_frequency,
                 offset, continuity, erosion_scale, softness,
                 label):

    # Independently varying band direction and thickness.
    drift = noise(
        vector(
            add(mul(pattern_length, longitudinal_frequency * 0.48),
                offset + 3.75),
            add(mul(flank, 0.77), offset * 0.37 + 6.24),
            add(mul(pattern_side, 0.93), offset * 1.31 + 9.13)
        ),
        1.0, 2.2, 0.55, 0.23,
        label + " wandering axis"
    )

    axis = add(
        center,
        add(
            mul(centered(drift), wander),
            mul(centered(long_cloud), 0.090)
        )
    )

    local_v = sub(flow_v, axis)

    breadth = noise(
        vector(
            add(mul(flow_u, longitudinal_frequency * 0.79),
                offset + 14.72),
            add(mul(flow_v, 1.56), offset * 0.49 + 4.26),
            add(flow_w, offset * 1.73 + 7.83)
        ),
        1.0, 2.4, 0.57, 0.28,
        label + " changing breadth"
    )

    body_field = noise(
        vector(
            add(mul(flow_u, longitudinal_frequency), offset),
            add(mul(local_v, vertical_frequency),
                offset * 1.19 + 5.34),
            add(flow_w, offset * 0.65 + 13.17)
        ),
        1.0, 2.8, 0.59, 0.32,
        label + " stretched pigment"
    )

    continuity_field = noise(
        vector(
            add(mul(flow_u, longitudinal_frequency * 0.69),
                offset * 1.83 + 17.74),
            add(mul(local_v, 1.29), offset * 0.85 + 11.53),
            add(mul(flow_w, 0.83), offset * 2.21 + 21.16)
        ),
        1.0, 2.15, 0.56, 0.25,
        label + " natural interruptions"
    )

    local_width = add(
        half_width,
        mul(centered(breadth), half_width * 1.93)
    )

    signed_mask = sub(
        local_width,
        absolute(local_v)
    )

    signed_mask = add(
        signed_mask,
        mul(centered(body_field), half_width * 2.87)
    )

    signed_mask = add(
        signed_mask,
        mul(
            sub(continuity_field, continuity),
            half_width * 4.20
        )
    )

    signed_mask = add(
        signed_mask,
        mul(shared_erosion, erosion_scale)
    )

    # Soft truncation keeps isolated fragments associated with their band.
    envelope = inverse(smooth(
        absolute(local_v),
        half_width * 1.13,
        half_width * 2.23
    ))

    mask = mul(
        smooth(signed_mask, -softness, softness),
        envelope
    )

    variation = add(
        mul(body_field, 0.53),
        add(
            mul(breadth, 0.26),
            mul(marble_grain, 0.21)
        )
    )

    return mask, variation


upper_band, upper_value = marbled_band(
    0.535, 0.143, 0.405,
    12.6, 3.24, 3.871,
    0.449, 1.04, 0.042,
    "Upper broken brown-black band"
)

middle_band, middle_value = marbled_band(
    0.244, 0.115, 0.376,
    16.5, 4.03, 18.327,
    0.495, 0.94, 0.037,
    "Middle longitudinal marbling"
)

lower_band, lower_value = marbled_band(
    -0.021, 0.063, 0.248,
    23.7, 6.21, 37.519,
    0.554, 0.62, 0.029,
    "Thin interrupted lower pigment band"
)

# Narrow connections between adjacent marbled regions.

bridge_field = noise(
    vector(
        add(mul(flow_u, 27.6), 41.26),
        add(mul(flow_v, 2.58), 17.72),
        add(mul(flow_w, 1.15), 23.48)
    ),
    1.0, 2.6, 0.59, 0.42,
    "Irregular bridges between dark areas"
)

bridge_gate = noise(
    vector(
        add(mul(flow_u, 10.8), 11.52),
        add(mul(flow_v, 3.67), 32.26),
        add(flow_w, 53.24)
    ),
    1.0, 2.2, 0.56, 0.31,
    "Sparse bridge distribution"
)

bridge_mask = smooth(
    add(
        bridge_field,
        add(
            mul(centered(marble_grain), 0.27),
            mul(centered(marble_fray), 0.16)
        )
    ),
    0.535, 0.660
)

bridge_mask = mul(
    bridge_mask,
    smooth(bridge_gate, 0.442, 0.625)
)

bridge_mask = mul(
    bridge_mask,
    band(flow_v, 0.065, 0.621, 0.123)
)

bridge_mask = mul(
    bridge_mask,
    add(0.46, mul(smooth(flow_v, 0.075, 0.354), 0.54))
)

# A ragged dorsal boundary merges directly into the upper band.

dorsal_break = noise(
    vector(
        add(mul(flow_u, 16.3), 27.51),
        add(mul(flow_v, 3.79), 41.28),
        add(flow_w, 12.54)
    ),
    1.0, 3.1, 0.58, 0.35,
    "Interlocking edge of dark dorsal pigment"
)

dorsal_boundary = add(
    0.646,
    add(
        mul(centered(dorsal_break), 0.540),
        add(
            mul(centered(long_cloud), 0.241),
            mul(centered(marble_grain), 0.138)
        )
    )
)

dorsal_mask = smooth(
    sub(flow_v, dorsal_boundary),
    -0.082, 0.090
)

ridge_mask = smooth(
    add(flank, mul(centered(broad), 0.095)),
    0.738, 0.995
)

dorsal_mask = maximum(dorsal_mask, ridge_mask)

# Small pale openings cut through the dark regions.

opening_field = noise(
    vector(
        add(mul(flow_u, 23.4), 64.71),
        add(mul(flow_v, 5.86), 9.75),
        add(mul(flow_w, 1.36), 18.21)
    ),
    1.0, 2.6, 0.56, 0.33,
    "Pale elongated openings in the marbling"
)

opening_mask = smooth(
    add(
        opening_field,
        add(
            mul(centered(marble_grain), 0.28),
            mul(centered(marble_fray), 0.15)
        )
    ),
    0.558, 0.695
)

opening_mask = mul(
    opening_mask,
    inverse(smooth(flank, 0.606, 0.908))
)

opening_mask = mul(
    opening_mask,
    smooth(flank, -0.152, 0.127)
)

main_marbling = maximum(
    upper_band,
    maximum(
        middle_band,
        maximum(mul(lower_band, 0.94), mul(bridge_mask, 0.91))
    )
)

main_marbling = mul(
    main_marbling,
    inverse(mul(opening_mask, 0.81))
)

pattern_extent = mul(
    smooth(Y, 0.099, 0.151),
    inverse(smooth(Y, 0.532, 0.561))
)

lower_limit = smooth(
    add(flank, mul(centered(marble_grain), 0.055)),
    -0.219, -0.104
)

main_marbling = mul(
    main_marbling,
    mul(pattern_extent, lower_limit)
)

# A few subdued smaller clouds continue over the cranium and gill cover.

head_cloud_field = noise(
    vector(
        add(mul(X, 64.0), 19.35),
        add(mul(Y, 34.4), 8.73),
        add(mul(Z, 94.0), 31.24)
    ),
    1.0, 2.8, 0.57, 0.39,
    "Faint irregular cranial pigment clouds"
)

head_cloud_mask = smooth(
    add(
        head_cloud_field,
        add(
            mul(centered(middle), 0.31),
            mul(centered(fine), 0.12)
        )
    ),
    0.492, 0.668
)

head_cloud_mask = mul(
    head_cloud_mask,
    mul(
        smooth(Y, 0.013, 0.049),
        inverse(smooth(Y, 0.116, 0.152))
    )
)

head_cloud_mask = mul(
    head_cloud_mask,
    smooth(
        add(flank, mul(centered(broad), 0.211)),
        0.021, 0.479
    )
)

head_cloud_mask = mul(
    head_cloud_mask,
    add(0.25, mul(smooth(Y, 0.052, 0.123), 0.27))
)

# ---------------------------------------------------------------------------
# White abdomen, cool bright silver sides and olive-tan upper ground
# ---------------------------------------------------------------------------

belly = inverse(smooth(flank, -0.94, -0.33))

abdomen_white = inverse(smooth(
    add(flank, mul(centered(broad), 0.035)),
    -0.855, -0.488
))

silver_gradient = smooth(
    flank, -0.793, 0.073
)

silver_color = blend(
    (0.650, 0.663, 0.674, 1.0),
    (0.406, 0.463, 0.492, 1.0),
    silver_gradient,
    "Bright slightly bluish silver flank"
)

silver_color = blend(
    silver_color,
    (0.731, 0.735, 0.726, 1.0),
    abdomen_white,
    "Plain white abdomen"
)

silver_color = gain(
    silver_color,
    add(
        1.0,
        mul(
            mul(centered(broad), 0.092),
            inverse(abdomen_white)
        )
    ),
    "Quiet silver variation"
)

silver_color = gain(
    silver_color,
    add(
        1.0,
        mul(
            mul(centered(fine), 0.053),
            inverse(mul(abdomen_white, 0.78))
        )
    ),
    "Fine silver grain"
)

# The silver intrudes between the low ends of the marbled patches.

silver_intrusion = noise(
    vector(
        add(mul(flow_u, 17.1), 28.49),
        add(mul(flow_v, 4.13), 13.64),
        add(flow_w, 39.87)
    ),
    1.0, 2.9, 0.58, 0.33,
    "Irregular silver edge beneath the upper pigmentation"
)

olive_boundary = add(
    0.052,
    add(
        mul(centered(silver_intrusion), 0.402),
        add(
            mul(centered(long_cloud), 0.250),
            mul(centered(marble_grain), 0.105)
        )
    )
)

olive_extent = smooth(
    sub(flow_v, olive_boundary),
    -0.162, 0.174
)

olive_extent = mul(
    olive_extent, smooth(flank, -0.222, 0.056)
)

olive_extent = maximum(
    olive_extent,
    mul(main_marbling, 0.93)
)

olive_extent = maximum(
    olive_extent,
    smooth(flank, 0.310, 0.605)
)

pale_ground = blend(
    (0.134, 0.131, 0.075, 1.0),
    (0.287, 0.257, 0.163, 1.0),
    smooth(long_cloud, 0.261, 0.727),
    "Pale olive-tan gaps between markings"
)

pale_ground = blend(
    pale_ground,
    (0.324, 0.311, 0.225, 1.0),
    mul(
        smooth(marble_grain, 0.366, 0.715),
        0.27
    ),
    "Weathered olive and pale tan pigment"
)

pale_ground = blend(
    pale_ground,
    (0.079, 0.075, 0.039, 1.0),
    mul(
        smooth(flank, 0.044, 0.752),
        0.58
    ),
    "Darkening toward the dorsal surface"
)

pale_ground = gain(
    pale_ground,
    add(
        0.924,
        add(
            mul(marble_fray, 0.087),
            mul(middle, 0.065)
        )
    )
)

skin_color = blend(
    silver_color, pale_ground, olive_extent,
    "Interlocking olive-tan and silver fields"
)

# Dark brown-black marbling with restrained variation inside each patch.

marble_value = add(
    mul(upper_value, 0.30),
    add(
        mul(middle_value, 0.28),
        add(
            mul(lower_value, 0.16),
            mul(long_cloud, 0.26)
        )
    )
)

marble_value = add(
    marble_value,
    add(
        mul(centered(marble_grain), 0.32),
        mul(centered(marble_fray), 0.15)
    )
)

marble_color = blend(
    (0.0115, 0.0099, 0.0059, 1.0),
    (0.0620, 0.0515, 0.0255, 1.0),
    smooth(marble_value, 0.318, 0.685),
    "Dark brown-black pollock marbling"
)

marble_color = blend(
    marble_color,
    (0.094, 0.086, 0.048, 1.0),
    mul(
        inverse(smooth(flank, -0.088, 0.265)),
        0.33
    ),
    "Softer pigment in the lowest broken band"
)

marble_strength = mul(
    main_marbling,
    add(
        0.865,
        mul(smooth(marble_grain, 0.250, 0.710), 0.125)
    )
)

skin_color = blend(
    skin_color, marble_color, marble_strength,
    "Long ragged patches and irregular narrow bridges"
)

# Nearly blackish brown along the ridge.

dorsal_color = blend(
    (0.0190, 0.0165, 0.0085, 1.0),
    (0.0650, 0.0575, 0.0285, 1.0),
    smooth(
        add(
            long_cloud,
            mul(centered(marble_grain), 0.31)
        ),
        0.250, 0.733
    ),
    "Dark olive-brown back"
)

dorsal_color = blend(
    dorsal_color,
    (0.0095, 0.0081, 0.0049, 1.0),
    mul(ridge_mask, 0.82),
    "Nearly black-brown dorsal ridge"
)

dorsal_color = gain(
    dorsal_color,
    add(
        0.871,
        add(
            mul(marble_fray, 0.153),
            mul(fine, 0.105)
        )
    )
)

dorsal_strength = mul(
    dorsal_mask,
    inverse(mul(opening_mask, 0.56))
)

dorsal_strength = maximum(
    ridge_mask, dorsal_strength
)

dorsal_strength = mul(
    dorsal_strength,
    add(
        0.78,
        mul(smooth(Y, 0.030, 0.119), 0.22)
    )
)

skin_color = blend(
    skin_color, dorsal_color, dorsal_strength,
    "Marbling merging into the dark back"
)

skin_color = blend(
    skin_color,
    (0.039, 0.034, 0.018, 1.0),
    head_cloud_mask,
    "Subdued continuation across the crown and upper gill cover"
)

# Fine tonal modulation remains restricted to pigmented skin.

pigment_texture_mask = mul(
    smooth(flank, -0.143, 0.176),
    inverse(smooth(Y, 0.543, 0.575))
)

skin_color = gain(
    skin_color,
    add(
        1.0,
        mul(
            pigment_texture_mask,
            add(
                mul(centered(marble_fray), 0.154),
                mul(centered(fine), 0.109)
            )
        )
    ),
    "Fine irregular light and dark pigment variation"
)


# ---------------------------------------------------------------------------
# Abdominal fold relief
# ---------------------------------------------------------------------------

belly_cloud = noise(
    vector(
        add(mul(X, 61.0), 5.31),
        add(mul(Y, 25.0), 3.61),
        add(mul(Z, 58.0), 1.73)
    ),
    1.0, 3.2, 0.61, 0.65,
    "Abdominal tissue relief variation"
)

crease_warp = noise(
    vector(mul(X, 48.0), mul(Y, 38.0), mul(Z, 71.0)),
    1.0, 2.8, 0.56, 0.55,
    "Abdominal fold direction"
)

crease_coords = vector(
    add(mul(X, 49.0), mul(crease_warp, 2.00)),
    add(mul(Y, 118.0), mul(crease_warp, 1.40)),
    add(mul(Z, 61.0), mul(belly_cloud, 1.10))
)

crease_field = noise(
    crease_coords, 1.0, 2.0, 0.54, 0.66,
    "Interrupted abdominal folds"
)

crease = inverse(smooth(
    absolute(sub(crease_field, 0.458)), 0.018, 0.086
))

crease = mul(
    crease,
    mul(
        belly,
        mul(
            smooth(belly_cloud, 0.380, 0.628),
            inverse(smooth(Y, 0.292, 0.445))
        )
    )
)


# ---------------------------------------------------------------------------
# Fine scale relief
# ---------------------------------------------------------------------------

scale_warp = noise_node(
    vector(mul(X, 84.0), mul(Y, 63.0), mul(Z, 95.0)),
    1.0, 2.3, 0.57, 0.31,
    "Local scale direction and size variation"
)

swx, swy, swz = components(scale_warp.outputs["Color"])

scale_coords = vector(
    add(mul(X, 337.0), mul(centered(swx), 0.67)),
    add(
        add(mul(Y, 332.0), mul(Z, 29.0)),
        mul(centered(swy), 0.60)
    ),
    add(
        add(mul(Z, 416.0), mul(Y, 11.0)),
        mul(centered(swz), 0.69)
    )
)

scale_distance = edge_cells(
    scale_coords, 0.69,
    "Fine irregular cycloid scale boundaries"
)

scale_cells = voronoi(
    scale_coords, 'F1', '3D', 0.69,
    "Individual scale centres"
)

scale_local = vector_op(
    'SUBTRACT', scale_coords, scale_cells.outputs["Position"]
)

scale_local_x, scale_local_y, scale_local_z = components(scale_local)

scale_plateau = smooth(scale_distance, 0.016, 0.220)

scale_lip = mul(
    smooth(scale_distance, 0.012, 0.071),
    inverse(smooth(scale_distance, 0.071, 0.197))
)

posterior_lip = smooth(scale_local_y, -0.25, 0.31)

scale_lip = mul(
    scale_lip,
    add(0.30, mul(posterior_lip, 0.70))
)

scale_shape = add(
    mul(scale_plateau, 0.61),
    mul(scale_lip, 0.49)
)

scale_shape = add(
    scale_shape,
    mul(mul(scale_plateau, posterior_lip), 0.135)
)


# ---------------------------------------------------------------------------
# Lateral sensory line
# ---------------------------------------------------------------------------

arch_parameter = div(sub(Y, 0.1815), 0.0695)
arch = calc('EXPONENT', mul(-1.0, square(arch_parameter)))

line_center = add(0.00085, mul(0.0152, arch))
line_center = add(line_center, mul(centered(broad), 0.00062))
line_center = add(line_center, mul(centered(middle), 0.00030))
line_center = add(line_center, mul(centered(fine), 0.00018))

line_distance = absolute(sub(Z, line_center))

line_width = add(
    0.00096, mul(centered(sheen_field), 0.00025)
)

line = inverse(smooth(line_distance, 0.000075, line_width))

line = mul(line, smooth(Y, 0.130, 0.153))
line = mul(line, inverse(smooth(Y, 0.527, 0.558)))

line_break = noise(
    vector(
        add(mul(X, 97.0), 5.37),
        add(mul(Y, 171.0), 1.93),
        add(mul(Z, 116.0), 4.17)
    ),
    1.0, 2.3, 0.57, 0.32,
    "Interruptions in the lateral line"
)

line = mul(
    line,
    add(0.36, mul(smooth(line_break, 0.30, 0.64), 0.64))
)

line = mul(
    line,
    add(0.61, mul(scale_plateau, 0.39))
)

line_color = blend(
    (0.058, 0.058, 0.035, 1.0),
    (0.109, 0.115, 0.078, 1.0),
    smooth(sheen_field, 0.25, 0.75)
)

skin_color = blend(
    skin_color, line_color, mul(line, 0.71),
    "Soft lateral line"
)


# ---------------------------------------------------------------------------
# Cranial pores and uneven silver over underlying bone
# ---------------------------------------------------------------------------

head_field = noise(
    vector(
        add(mul(X, 95.0), 3.11),
        add(mul(Y, 83.0), 6.47),
        add(mul(Z, 101.0), 2.37)
    ),
    1.0, 3.0, 0.59, 0.40,
    "Fine irregular cranial pigmentation"
)

pore_warp = noise_node(
    vector(mul(X, 105.0), mul(Y, 89.0), mul(Z, 123.0)),
    1.0, 2.2, 0.57, 0.28,
    "Cranial pore distribution"
)

px, py, pz = components(pore_warp.outputs["Color"])

pore_coords = vector(
    add(mul(X, 355.0), mul(px, 0.79)),
    add(mul(Y, 338.0), mul(py, 0.61)),
    add(mul(Z, 392.0), mul(pz, 0.82))
)

pore_cells = voronoi(
    pore_coords, 'F1', '3D', 0.98,
    "Small irregular skin pores"
)

pore_distance = pore_cells.outputs["Distance"]

pore_random, pore_random_b, pore_random_c = components(
    pore_cells.outputs["Color"]
)

pores = inverse(smooth(
    pore_distance, 0.025,
    add(0.165, mul(pore_random, 0.145))
))

pores = mul(
    pores,
    mul(
        smooth(pore_random_b, 0.15, 0.68),
        smooth(head_field, 0.23, 0.54)
    )
)

pores = mul(pores, head_mask)

skin_color = gain(
    skin_color,
    sub(1.0, mul(pores, 0.112)),
    "Subtle pore shading"
)

cheek_region = mul(
    band(Y, 0.042, 0.137, 0.013),
    band(flank, -0.79, 0.27, 0.22)
)

cheek_region = maximum(
    mul(cheek_region, 0.83),
    mul(smooth(cheek, 0.015, 0.94), 0.92)
)

cheek_region = maximum(
    cheek_region,
    mul(
        operculum,
        inverse(smooth(flank, 0.12, 0.71))
    )
)

cheek_grain = noise(
    vector(
        add(mul(X, 161.0), 5.12),
        add(mul(Y, 116.0), 1.71),
        add(mul(Z, 151.0), 9.32)
    ),
    1.0, 2.6, 0.59, 0.44,
    "Uneven silver beneath cranial skin"
)

cheek_color = blend(
    (0.171, 0.185, 0.159, 1.0),
    (0.460, 0.454, 0.398, 1.0),
    smooth(head_field, 0.205, 0.755)
)

cheek_color = blend(
    cheek_color,
    (0.359, 0.367, 0.330, 1.0),
    mul(smooth(sheen_field, 0.43, 0.71), 0.30)
)

cheek_color = gain(
    cheek_color, add(0.873, mul(cheek_grain, 0.254))
)

skin_color = blend(
    skin_color, cheek_color,
    mul(cheek_region, 0.385),
    "Uneven silver over cheek and gill cover"
)

bone_axis = add(
    -0.0109,
    add(
        mul(sub(Y, 0.070), -0.295),
        mul(square(sub(Y, 0.080)), 3.83)
    )
)

bone_axis = add(
    bone_axis, mul(centered(head_field), 0.00138)
)

cheek_bone = inverse(smooth(
    absolute(sub(Z, bone_axis)), 0.00068, 0.0058
))

cheek_bone = mul(
    cheek_bone, band(Y, 0.049, 0.108, 0.011)
)

gill_axis = add(
    0.0066,
    add(
        mul(sub(Y, 0.098), -0.24),
        mul(square(sub(Y, 0.107)), -7.4)
    )
)

gill_bone = inverse(smooth(
    absolute(sub(Z, gill_axis)), 0.00075, 0.0063
))

gill_bone = mul(
    gill_bone,
    mul(operculum, band(Y, 0.087, 0.132, 0.008))
)

bone_relief = maximum(cheek_bone, gill_bone)

skin_color = gain(
    skin_color,
    add(1.0, mul(bone_relief, 0.073)),
    "Soft underlying cranial bone relief"
)

skin_color = gain(
    skin_color,
    add(
        1.0,
        mul(
            mul(centered(cheek_grain), head_mask),
            0.097
        )
    ),
    "Fine cranial skin variation"
)

# ---------------------------------------------------------------------------
# Soft graduated shadow beneath the lifted operculum
# ---------------------------------------------------------------------------

recess_shadow = smooth(gill_recess, 0.065, 0.975)

gill_center = add(
    -0.032,
    mul(centered(head_field), 0.062)
)

gill_distance = absolute(sub(flank, gill_center))

gill_end_fade = inverse(
    smooth(gill_distance, 0.103, 0.713)
)

gill_shadow_variation = noise(
    vector(
        add(mul(X, 71.0), 3.23),
        add(mul(Y, 53.0), 17.91),
        add(mul(Z, 73.0), 9.47)
    ),
    1.0, 2.2, 0.55, 0.30,
    "Uneven soft shadow beneath the gill plate"
)

gill_color_weight = mul(
    smooth(gill_recess, 0.018, 0.985),
    mul(
        add(0.13, mul(gill_end_fade, 0.87)),
        add(
            0.595,
            mul(smooth(gill_shadow_variation, 0.21, 0.75), 0.190)
        )
    )
)

gill_dark_color = blend(
    (0.032, 0.029, 0.022, 1.0),
    (0.094, 0.088, 0.068, 1.0),
    smooth(middle, 0.25, 0.72),
    "Soft brown-grey gill recess"
)

skin_color = blend(
    skin_color,
    gill_dark_color,
    gill_color_weight,
    "Gill shadow strongest at the middle and fading at both ends"
)

skin_color = gain(
    skin_color,
    sub(
        1.0,
        mul(
            mul(mul(edge_tone, operculum), gill_end_fade),
            0.065
        )
    )
)


# ---------------------------------------------------------------------------
# Flush nasal depressions
# ---------------------------------------------------------------------------

nostril_y = sub(
    Y, add(0.03330, mul(side_field, 0.00011))
)

nostril_z = sub(
    sub(Z, add(0.01080, mul(side_field, 0.00008))),
    mul(nostril_y, 0.235)
)

nostril_radius = calc(
    'SQRT',
    add(
        square(div(nostril_y, 0.00212)),
        square(div(nostril_z, 0.00124))
    )
)

nostril_radius = add(
    nostril_radius, mul(centered(head_field), 0.095)
)

nasal_depression = mul(
    inverse(smooth(nostril_radius, 0.12, 1.16)),
    skin_mask
)

nasal_core = mul(
    inverse(smooth(nostril_radius, 0.065, 0.78)),
    skin_mask
)

nasal_color = blend(
    (0.014, 0.015, 0.011, 1.0),
    (0.039, 0.040, 0.029, 1.0),
    smooth(head_field, 0.24, 0.74)
)

skin_color = blend(
    skin_color, nasal_color,
    add(
        mul(nasal_depression, 0.52),
        mul(nasal_core, 0.43)
    ),
    "Flush nasal depression"
)


# ---------------------------------------------------------------------------
# Dusky fin membranes and uneven branching rays
# ---------------------------------------------------------------------------

fin_variation = noise(
    vector(mul(X, 121.0), mul(Y, 69.0), mul(Z, 87.0)),
    1.0, 2.7, 0.57, 0.34,
    "Dusky grey-brown membrane pigmentation"
)

fin_cloud = noise(
    vector(
        add(mul(X, 67.0), 4.2),
        add(mul(Y, 38.0), 6.6),
        add(mul(Z, 51.0), 1.8)
    ),
    1.0, 3.0, 0.62, 0.60,
    "Uneven web thickness"
)

root_breakup = noise(
    vector(
        add(mul(X, 112.0), 7.45),
        add(mul(Y, 76.0), 2.13),
        add(mul(Z, 93.0), 4.64)
    ),
    1.0, 2.5, 0.56, 0.32,
    "Soft skin-to-fin transition"
)

tail_family = inverse(smooth(
    absolute(sub(fin_family, 1.0)), 0.05, 0.40
))

paired_family = smooth(fin_family, 6.15, 6.85)
pelvic_family = smooth(fin_family, 8.15, 8.85)

anal_family = mul(
    smooth(fin_family, 4.15, 4.85),
    inverse(smooth(fin_family, 6.15, 6.85))
)

dorsal_family = mul(
    smooth(fin_family, 1.15, 1.85),
    inverse(smooth(fin_family, 4.15, 4.85))
)

ray_noise = noise(
    vector(
        mul(ray_coordinate, 0.70),
        mul(fin_growth, 1.53),
        mul(fin_family, 2.83)
    ),
    1.0, 2.0, 0.57, 0.31,
    "Natural variations in fin ray calibre"
)

ray_bend = mul(
    centered(ray_noise),
    add(0.105, mul(fin_growth, 0.265))
)

ray_axis = add(ray_coordinate, ray_bend)

ray_axis = add(
    ray_axis,
    mul(mul(centered(fin_variation), 0.15), fin_growth)
)

ray_half_width = add(0.073, mul(ray_noise, 0.125))

ray_distance = absolute(sub(
    calc('FRACT', add(ray_axis, 0.5)), 0.5
))

principal_ray = inverse(smooth(
    ray_distance,
    mul(ray_half_width, 0.17),
    add(ray_half_width, 0.091)
))

fork_start = add(0.43, mul(ray_noise, 0.32))
fork_weight = smooth(fin_growth, fork_start, 0.985)

fork_spread = mul(
    fork_weight,
    add(0.150, mul(fin_cloud, 0.232))
)

fork_axis = sub(ray_axis, fork_spread)

fork_distance = absolute(sub(
    calc('FRACT', add(fork_axis, 0.5)), 0.5
))

fork_ray = inverse(smooth(
    fork_distance,
    mul(ray_half_width, 0.09),
    mul(ray_half_width, 0.98)
))

fork_ray = mul(
    fork_ray,
    mul(fork_weight, add(0.31, mul(ray_noise, 0.49)))
)

ray_strength = maximum(
    mul(principal_ray, inverse(mul(fork_weight, 0.22))),
    fork_ray
)

ray_strength = mul(
    ray_strength, add(0.48, mul(fin_variation, 0.50))
)

ray_strength = mul(
    ray_strength,
    add(0.68, mul(smooth(fin_cloud, 0.32, 0.69), 0.32))
)

web = blend(
    (0.029, 0.027, 0.021, 1.0),
    (0.083, 0.082, 0.069, 1.0),
    smooth(fin_cloud, 0.22, 0.755),
    "Dusky grey-brown fin web"
)

web = blend(
    web,
    (0.096, 0.083, 0.063, 1.0),
    mul(smooth(fin_variation, 0.38, 0.70), 0.32)
)

web = gain(
    web, add(0.864, mul(fin_variation, 0.248))
)

fin_color = blend(
    web,
    (0.147, 0.142, 0.112, 1.0),
    mul(ray_strength, 0.405),
    "Subdued branching supporting rays"
)

margin_distance = minimum(
    fin_margin, mul(inverse(fin_growth), 5.05)
)

margin_width = add(0.26, mul(fin_variation, 0.425))

pale_margin = inverse(smooth(
    margin_distance, 0.020, margin_width
))

pale_margin = mul(
    pale_margin,
    mul(
        smooth(fin_growth, 0.20, 0.71),
        add(0.47, mul(fin_cloud, 0.46))
    )
)

pale_margin = mul(
    pale_margin, inverse(mul(fin_leading, 0.96))
)

margin_color = blend(
    (0.113, 0.109, 0.090, 1.0),
    (0.185, 0.177, 0.148, 1.0),
    smooth(fin_variation, 0.28, 0.72)
)

fin_color = blend(
    fin_color, margin_color,
    mul(pale_margin, 0.59),
    "Pale terminal membrane"
)

fin_color = gain(
    fin_color, add(0.925, mul(fin_cloud, 0.15))
)

base_web = blend(
    (0.098, 0.099, 0.083, 1.0),
    (0.185, 0.185, 0.155, 1.0),
    smooth(fin_cloud, 0.20, 0.79),
    "Muted translucent-looking basal membrane"
)

base_web = blend(
    base_web,
    (0.220, 0.208, 0.166, 1.0),
    mul(ray_strength, 0.35),
    "Supporting rays through basal membrane"
)

base_web = blend(
    base_web,
    (0.113, 0.113, 0.096, 1.0),
    mul(dorsal_family, 0.46)
)

base_web = blend(
    base_web,
    (0.158, 0.155, 0.136, 1.0),
    mul(anal_family, 0.22)
)

root_progress = add(
    root_distance,
    add(
        mul(centered(root_breakup), 0.00185),
        mul(centered(fin_cloud), 0.00112)
    )
)

median_enter = smooth(root_progress, -0.0042, 0.0035)

median_develop = smooth(
    add(fin_growth, mul(centered(fin_cloud), 0.045)),
    0.035, 0.715
)

anal_enter = smooth(root_progress, -0.0048, 0.0039)

anal_develop = smooth(
    add(fin_growth, mul(centered(fin_cloud), 0.034)),
    0.035, 0.805
)

paired_enter = smooth(
    add(fin_growth, mul(centered(root_breakup), 0.018)),
    0.008, 0.207
)

paired_develop = smooth(
    add(fin_growth, mul(centered(fin_cloud), 0.036)),
    0.085, 0.680
)

pelvic_enter = smooth(
    add(fin_growth, mul(centered(root_breakup), 0.017)),
    0.012, 0.267
)

pelvic_develop = smooth(
    add(fin_growth, mul(centered(fin_cloud), 0.027)),
    0.130, 0.795
)

tail_progress = add(
    root_distance,
    add(
        mul(centered(root_breakup), 0.0054),
        mul(centered(fin_cloud), 0.0035)
    )
)

tail_enter = smooth(tail_progress, -0.0027, 0.0104)
tail_develop = smooth(tail_progress, 0.0003, 0.0235)

fin_enter = lerp_value(median_enter, anal_enter, anal_family)
fin_enter = lerp_value(fin_enter, paired_enter, paired_family)
fin_enter = lerp_value(fin_enter, pelvic_enter, pelvic_family)
fin_enter = lerp_value(fin_enter, tail_enter, tail_family)

fin_develop = lerp_value(
    median_develop, anal_develop, anal_family
)

fin_develop = lerp_value(
    fin_develop, paired_develop, paired_family
)

fin_develop = lerp_value(
    fin_develop, pelvic_develop, pelvic_family
)

fin_develop = lerp_value(
    fin_develop, tail_develop, tail_family
)

fin_enter = mul(fin_enter, all_fins)
fin_develop = mul(fin_develop, all_fins)

fin_color = blend(
    base_web, fin_color, fin_develop,
    "Gradual transition from basal web to dusky fin"
)

fin_color = blend(
    fin_color,
    (0.045, 0.043, 0.034, 1.0),
    mul(mul(fin_leading, dorsal_family), 0.39),
    "Soft dark dorsal leading folds"
)

fleshy_skin = mul(all_fins, inverse(fin_enter))

fin_ray_visibility = mul(
    all_fins,
    maximum(
        fin_enter,
        mul(paired_family, smooth(fin_growth, 0.025, 0.19))
    )
)


# ---------------------------------------------------------------------------
# Original integrated cornea and hand-toned iris
# ---------------------------------------------------------------------------

eye_y = sub(Y, EYE_Y)
eye_z = sub(Z, EYE_Z)

eye_radius = calc(
    'SQRT', add(square(eye_y), square(eye_z))
)

safe_radius = maximum(eye_radius, 0.00009)
eye_r = div(eye_radius, EYE_R)

eye_direction_y = div(eye_y, safe_radius)
eye_direction_z = div(eye_z, safe_radius)

toward_snout = smooth(
    mul(eye_direction_y, -1.0), 0.025, 0.995
)

pupil_y = div(
    add(eye_y, 0.00016),
    add(0.00820, mul(toward_snout, 0.00070))
)

pupil_z = div(
    add(eye_z, 0.00010),
    sub(0.00825, mul(toward_snout, 0.00073))
)

pupil_distance = calc(
    'SQRT', add(square(pupil_y), square(pupil_z))
)

pupil = inverse(smooth(pupil_distance, 0.940, 1.060))

iris_coords = vector(
    mul(eye_direction_y, 7.6),
    mul(eye_direction_z, 7.6),
    add(mul(X, 42.0), mul(eye_r, 1.73))
)

iris_fibres = noise(
    iris_coords, 1.0, 2.3, 0.57, 0.41,
    "Irregular radial iris fibres"
)

iris_clouds = noise(
    vector(
        add(mul(X, 134.0), 4.71),
        mul(eye_y, 254.0),
        mul(eye_z, 254.0)
    ),
    1.0, 2.6, 0.60, 0.45,
    "Soft silver and brown iris variation"
)

iris_depth = add(
    eye_r, mul(centered(iris_clouds), 0.042)
)

iris = ramp(iris_depth, [
    (0.000, (0.010, 0.010, 0.008)),
    (0.575, (0.021, 0.020, 0.015)),
    (0.645, (0.060, 0.055, 0.038)),
    (0.698, (0.150, 0.143, 0.104)),
    (0.751, (0.225, 0.217, 0.163)),
    (0.810, (0.190, 0.180, 0.128)),
    (0.865, (0.125, 0.113, 0.075)),
    (0.918, (0.062, 0.052, 0.032)),
    (0.963, (0.026, 0.021, 0.013)),
    (1.000, (0.012, 0.012, 0.008)),
], "Silvery iris with a soft brown outer rim")

iris = gain(
    iris,
    add(
        0.69,
        add(
            mul(iris_fibres, 0.32),
            mul(iris_clouds, 0.29)
        )
    )
)

iris_silver = mul(
    smooth(iris_fibres, 0.37, 0.69),
    band(eye_r, 0.688, 0.869, 0.063)
)

iris = blend(
    iris,
    (0.420, 0.415, 0.340, 1.0),
    mul(iris_silver, 0.10),
    "Uneven metallic silver iris"
)

rim_brown = mul(
    smooth(eye_r, 0.784, 0.978),
    add(0.41, mul(iris_clouds, 0.49))
)

iris = blend(
    iris,
    (0.068, 0.044, 0.025, 1.0),
    mul(rim_brown, 0.58),
    "Brown pigment shading toward the orbital fold"
)

iris_shadow = mul(
    smooth(eye_z, -0.0017, 0.0117),
    add(0.34, mul(iris_clouds, 0.26))
)

iris = gain(iris, inverse(iris_shadow))

pupil_color = blend(
    (0.00024, 0.00042, 0.00072, 1.0),
    (0.00121, 0.00177, 0.00270, 1.0),
    smooth(pupil_distance, 0.25, 1.00)
)

eye_color = blend(
    iris, pupil_color, pupil,
    "Large black pupil tapered toward the snout"
)

lid_pigment = blend(
    (0.018, 0.018, 0.012, 1.0),
    (0.061, 0.054, 0.034, 1.0),
    smooth(head_field, 0.22, 0.71),
    "Pigment of the orbital skin fold"
)

lid_pigment = gain(
    lid_pigment, sub(1.0, mul(edge_tone, 0.22))
)

orbital_zone = mul(
    inverse(smooth(eye_radius, 0.01203, 0.01371)),
    smooth(orbital_fold, 0.015, 0.91)
)

lid_color = blend(
    skin_color, lid_pigment,
    mul(orbital_zone, 0.94),
    "Skin blending into the corneal margin"
)

eye_color = blend(
    eye_color,
    lid_pigment,
    mul(smooth(eye_r, 0.950, 0.998), 0.80),
    "Soft corneal boundary"
)


# ---------------------------------------------------------------------------
# Low-contrast jaw tissue and recessed mouth fold
# ---------------------------------------------------------------------------

jaw_variation = noise(
    vector(
        add(mul(X, 121.0), 2.42),
        add(mul(Y, 95.0), 5.46),
        add(mul(Z, 169.0), 1.37)
    ),
    1.0, 2.1, 0.55, 0.34,
    "Uneven jaw tissue"
)

mandible_mask = mul(
    inverse(smooth(Y, 0.025, 0.071)),
    inverse(smooth(Z, -0.009, 0.0020))
)

mandible_tone = blend(
    (0.193, 0.180, 0.152, 1.0),
    (0.303, 0.288, 0.250, 1.0),
    smooth(head_field, 0.22, 0.74)
)

skin_color = blend(
    skin_color, mandible_tone,
    mul(mandible_mask, 0.31),
    "Subdued warm mandible"
)

lip_tissue = blend(
    (0.122, 0.112, 0.094, 1.0),
    (0.217, 0.202, 0.173, 1.0),
    smooth(jaw_variation, 0.22, 0.76)
)

lip_color = blend(
    skin_color, lip_tissue,
    mul(smooth(lip_depth, 0.035, 0.53), 0.66)
)

mouth_dark = blend(
    (0.0090, 0.0075, 0.0065, 1.0),
    (0.0350, 0.0255, 0.0210, 1.0),
    smooth(head_field, 0.25, 0.73)
)

fold_depth = smooth(
    add(lip_depth, mul(centered(jaw_variation), 0.086)),
    0.15, 0.88
)

fold_depth = mul(
    fold_depth,
    add(0.83, mul(jaw_variation, 0.17))
)

mouth_color = blend(
    lip_color, mouth_dark,
    fold_depth,
    "Variable depth inside the overlapping jaw fold"
)

lower_fold_color = blend(
    lip_color, mouth_dark,
    mul(fold_depth, 0.94)
)

skin_color = gain(
    skin_color,
    sub(1.0, mul(jaw_plate, 0.056)),
    "Soft maxillary plate"
)

color = blend(
    skin_color, fin_color, fin_enter,
    "Continuous skin and fin attachment"
)

for mask, target, label in (
    (mouth_mask, mouth_color, "Recessed jaw fold"),
    (lip_mask, lower_fold_color, "Lower margin of closed jaw"),
    (lid_mask, lid_color, "Continuous orbital skin"),
    (eye_mask, eye_color, "Silver iris and black pupil"),
):
    color = blend(color, target, mask, label)


# ---------------------------------------------------------------------------
# Restrained silver reflectivity
# ---------------------------------------------------------------------------

silver = mul(
    smooth(flank, -1.18, -0.60),
    inverse(smooth(flank, 0.10, 0.66))
)

silver = mul(
    silver, add(0.74, mul(sheen_field, 0.43))
)

skin_response = maximum(skin_mask, fleshy_skin)

metallic = mul(mul(silver, 0.105), skin_response)

metallic = add(
    metallic,
    mul(mul(cheek_region, skin_mask), 0.048)
)

iris_metal = mul(
    eye_mask,
    mul(
        inverse(pupil),
        mul(
            band(eye_r, 0.655, 0.917, 0.061),
            add(0.071, mul(iris_clouds, 0.070))
        )
    )
)

metallic = add(metallic, iris_metal)

metallic = mul(metallic, inverse(recess_shadow))
metallic = mul(metallic, inverse(nasal_depression))
metallic = minimum(metallic, 0.155)


# ---------------------------------------------------------------------------
# Uneven wet film, subdued cranial gloss and disturbed slime
# ---------------------------------------------------------------------------

slime = noise(
    vector(mul(X, 102.0), mul(Y, 43.0), mul(Z, 94.0)),
    1.0, 3.4, 0.62, 0.56,
    "Uneven surface slime film"
)

water = noise(
    vector(mul(X, 191.0), mul(Y, 112.0), mul(Z, 177.0)),
    1.0, 2.3, 0.57, 0.43,
    "Broken fine water film"
)

streak_warp = noise(
    vector(
        add(mul(X, 49.0), 1.72),
        mul(Y, 24.0),
        add(mul(Z, 57.0), 6.82)
    ),
    1.0, 3.0, 0.61, 0.55,
    "Changing wet streak direction"
)

streak_coords = vector(
    add(mul(X, 144.0), mul(streak_warp, 1.78)),
    add(mul(Y, 27.0), mul(broad, 1.04)),
    add(mul(Z, 161.0), mul(streak_warp, 2.74))
)

streak_noise = noise(
    streak_coords, 1.0, 2.65, 0.57, 0.61,
    "Broken longitudinal trails of water"
)

streaks = mul(
    smooth(streak_noise, 0.437, 0.671),
    smooth(slime, 0.237, 0.589)
)

rub = noise(
    vector(
        add(mul(X, 74.0), 4.95),
        add(mul(Y, 43.0), 1.21),
        add(mul(Z, 87.0), 6.37)
    ),
    1.0, 2.6, 0.62, 0.61,
    "Locally rubbed scale relief"
)

dull_cloud = noise(
    vector(
        add(mul(X, 64.0), 2.23),
        add(mul(Y, 32.0), 8.13),
        add(mul(Z, 73.0), 4.57)
    ),
    1.0, 3.3, 0.61, 0.67,
    "Disturbed slime and dull patches"
)

dull = mul(
    smooth(dull_cloud, 0.458, 0.691),
    inverse(smooth(rub, 0.251, 0.581))
)

wet_pools = mul(
    smooth(water, 0.465, 0.671),
    smooth(slime, 0.293, 0.605)
)

roughness = add(
    0.112,
    mul(inverse(smooth(slime, 0.235, 0.722)), 0.129)
)

roughness = add(roughness, mul(centered(water), 0.095))
roughness = sub(roughness, mul(streaks, 0.077))
roughness = sub(roughness, mul(wet_pools, 0.041))
roughness = add(roughness, mul(dull, 0.151))
roughness = add(roughness, mul(crease, 0.030))
roughness = add(roughness, mul(pores, 0.060))
roughness = add(roughness, mul(belly, 0.013))

roughness = minimum(
    0.376, maximum(0.051, roughness)
)

cranial_roughness = add(
    0.171,
    add(
        mul(inverse(head_field), 0.092),
        mul(centered(cheek_grain), 0.071)
    )
)

cranial_roughness = add(
    cranial_roughness,
    add(mul(pores, 0.055), mul(dull, 0.063))
)

cranial_roughness = sub(
    cranial_roughness,
    mul(streaks, 0.031)
)

roughness = lerp_value(
    roughness,
    cranial_roughness,
    mul(head_mask, 0.77)
)

roughness = maximum(
    roughness,
    mul(head_mask, 0.133)
)

roughness = lerp_value(
    roughness, 0.283, recess_shadow
)

roughness = add(
    roughness,
    mul(mandible_mask, 0.039)
)

roughness = maximum(
    roughness,
    mul(mandible_mask, 0.218)
)

fin_roughness = add(
    0.166,
    add(
        mul(fin_variation, 0.112),
        mul(centered(fin_cloud), 0.068)
    )
)

fin_roughness = sub(
    fin_roughness, mul(ray_strength, 0.027)
)

fin_roughness = sub(
    fin_roughness, mul(pale_margin, 0.014)
)

fin_roughness = add(
    fin_roughness,
    mul(mul(fin_leading, dorsal_family), 0.105)
)

fin_roughness = maximum(fin_roughness, 0.142)

roughness = lerp_value(
    roughness, fin_roughness, fin_enter
)

dorsal_lead_mask = mul(
    all_fins, mul(fin_leading, dorsal_family)
)

roughness = maximum(
    roughness, mul(dorsal_lead_mask, 0.295)
)

roughness = lerp_value(
    roughness,
    add(0.172, mul(head_field, 0.057)),
    lid_mask
)

roughness = lerp_value(
    roughness,
    add(0.221, mul(jaw_variation, 0.048)),
    lip_mask
)

roughness = lerp_value(
    roughness,
    add(0.203, mul(jaw_variation, 0.054)),
    mouth_mask
)

roughness = lerp_value(
    roughness,
    add(0.033, mul(iris_clouds, 0.009)),
    eye_mask
)


# ---------------------------------------------------------------------------
# Scale lips, pores, nasal depressions and wet-film relief
# ---------------------------------------------------------------------------

scale_presence = smooth(rub, 0.244, 0.416)

scale_presence = mul(
    scale_presence, add(0.63, mul(water, 0.62))
)

scale_extent = add(
    0.035, mul(smooth(Y, 0.051, 0.139), 0.965)
)

scale_extent = mul(
    scale_extent,
    inverse(smooth(Y, 0.540, 0.578))
)

scale_extent = mul(
    scale_extent,
    inverse(mul(operculum, 0.78))
)

scale_extent = mul(
    scale_extent,
    inverse(mul(recess_shadow, 0.92))
)

scale_mask = mul(
    mul(skin_response, scale_extent),
    scale_presence
)

scale_mask = mul(
    scale_mask,
    add(0.98, mul(belly, 0.135))
)

scale_relief = mul(
    mul(scale_shape, scale_mask), 0.32
)

wet_relief = add(
    mul(slime, 0.205), mul(water, 0.142)
)

wet_relief = add(wet_relief, mul(fine, 0.063))
wet_relief = add(wet_relief, mul(streaks, 0.106))

relief_mask = maximum(
    skin_mask, maximum(all_fins, lid_mask)
)

relief = add(
    scale_relief, mul(wet_relief, relief_mask)
)

relief = sub(
    relief,
    mul(mul(crease, skin_response), 0.178)
)

relief = add(
    relief,
    mul(mul(ray_strength, fin_ray_visibility), 0.142)
)

relief = sub(
    relief,
    mul(mul(line, skin_response), 0.048)
)

relief = sub(
    relief,
    mul(mul(pores, skin_mask), 0.315)
)

relief = add(
    relief,
    mul(mul(bone_relief, skin_mask), 0.36)
)

relief = add(
    relief,
    mul(
        mul(head_field, mul(head_mask, skin_mask)),
        0.134
    )
)

cranial_microtexture = noise(
    vector(
        add(mul(X, 391.0), 7.15),
        add(mul(Y, 323.0), 1.29),
        add(mul(Z, 389.0), 3.84)
    ),
    1.0, 2.0, 0.53, 0.21,
    "Fine irregular cranial skin relief"
)

relief = add(
    relief,
    mul(
        mul(
            centered(cranial_microtexture),
            mul(head_mask, skin_mask)
        ),
        0.132
    )
)

relief = sub(
    relief,
    mul(nasal_depression, 1.22)
)

relief = sub(
    relief,
    mul(nasal_core, 0.61)
)

relief = mul(
    relief,
    inverse(mul(dorsal_lead_mask, 0.78))
)

relief = mul(
    relief,
    inverse(
        smooth(orbital_fold, 0.05, 0.96)
    )
)

relief = mul(
    relief, inverse(eye_mask)
)

bump = node(
    "ShaderNodeBump",
    "Fine scales, cranial pores, nasal dents and wet film"
)

connect(bump.inputs["Strength"], 0.69)
connect(bump.inputs["Distance"], 0.000192)
connect(bump.inputs["Height"], relief)


# ---------------------------------------------------------------------------
# Single opaque Principled surface
# ---------------------------------------------------------------------------

shader = node(
    "ShaderNodeBsdfPrincipled",
    "Fresh Alaska pollock"
)

shader.location = (5200, 300)

connect(shader.inputs["Base Color"], color)
connect(shader.inputs["Metallic"], metallic)
connect(shader.inputs["Roughness"], roughness)
connect(shader.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Opaque surface")
output.location = (5580, 300)

links.new(shader.outputs["BSDF"], output.inputs["Surface"])

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
