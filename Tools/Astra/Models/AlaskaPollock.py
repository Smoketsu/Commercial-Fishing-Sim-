import bpy
import bmesh
import mathutils
import math
import random

# Alaska pollock (Gadus chalcogrammus)
# Metres. Nose at (0, 0, 0), longitudinal axis +Y, dorsal side +Z.
# One closed, joined mesh and one opaque Principled material.
# No UV generation. Seams and the FACE-domain detail attribute guide
# subsequent texture packing and baking.

random.seed(731942)

pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
Vector = mathutils.Vector

BODY = 0
MOUTH = 1
TONGUE = 2
TEETH = 3
EYE = 4
RIM = 5
GILL_DARK = 6
FIN = 7
NOSTRIL = 8
PLATE = 9
LIP = 10
FIN_ROOT = 11

bm = bmesh.new()

detail_layer = bm.faces.layers.float.new("detail")
part_layer = bm.faces.layers.float.new("tissue")

height_layer = bm.verts.layers.float.new("flank")
edge_layer = bm.verts.layers.float.new("edge_tone")
cheek_layer = bm.verts.layers.float.new("cheek")
ray_layer = bm.verts.layers.float.new("ray_coordinate")
growth_layer = bm.verts.layers.float.new("fin_growth")
root_layer = bm.verts.layers.float.new("root_distance")
margin_layer = bm.verts.layers.float.new("fin_margin")
family_layer = bm.verts.layers.float.new("fin_family")

shells = []
shell = None
hard_edges = []
uv_seams = []

# Projected head and trunk facets are retained temporarily to fit the
# orbital rim, operculum and paired fins closely to the actual skin.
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
    for (x0, v0), (x1, v1) in zip(table, table[1:]):
        if x <= x1:
            return mix(v0, v1, (x - x0) / (x1 - x0))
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
           growth=0.0, root=-0.010, margin=0.0,
           family=0.0, cheek=0.0):
    v = bm.verts.new((x, y, z))
    v[ray_layer] = ray
    v[edge_layer] = tone
    v[height_layer] = (
        z / max(0.009, height(y)) if flank is None else flank
    )
    v[growth_layer] = growth
    v[root_layer] = root
    v[margin_layer] = margin
    v[family_layer] = family
    v[cheek_layer] = cheek
    return v


def record_skin_triangle(a, b, c):
    ax, ay, az = a.co
    bx, by, bz = b.co
    cx, cy, cz = c.co

    if min(ax, bx, cx) < -0.0000001:
        return
    if min(ay, by, cy) > 0.255:
        return

    den = (by - cy) * (az - cz) + (cz - bz) * (ay - cy)
    if abs(den) < 1.0e-13:
        return

    skin_triangles.append((
        min(ay, by, cy), max(ay, by, cy),
        min(az, bz, cz), max(az, bz, cz),
        ax, ay, az, bx, by, bz, cx, cy, cz, den
    ))


def polygon(vertices, part=BODY, detail=None):
    vs = []
    for v in vertices:
        if not vs or vs[-1] != v:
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
            detail = 3.15
        elif part in (RIM, LIP, NOSTRIL):
            detail = 2.60
        elif part in (MOUTH, TONGUE, TEETH):
            detail = 1.55
        elif part == PLATE:
            detail = 2.15
        elif part == GILL_DARK:
            detail = 0.65
        elif part in (FIN, FIN_ROOT):
            detail = 0.96
        else:
            detail = 1.0 + 1.25 * (1.0 - ease(0.115, 0.164, y))

    f[detail_layer] = detail
    shell.append(f)

    if collect_skin and part == BODY:
        for i in range(1, len(vs) - 1):
            record_skin_triangle(vs[0], vs[i], vs[i + 1])

    return f


def seam(a, b):
    if a != b:
        uv_seams.append((a, b))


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
    # Connect unequal transverse sampling without open edges or T-junctions.
    assert len(indices) == len(coarse)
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


# --------------------------------------------------------------------------
# Body dimensions and deformation stations
# --------------------------------------------------------------------------

WIDTH = [
    (0.0000, 0.0010),
    (0.0030, 0.0065),
    (0.0100, 0.0105),
    (0.0220, 0.0140),
    (0.0370, 0.0171),
    (0.0520, 0.0198),
    (0.0640, 0.0220),
    (0.0730, 0.0237),
    (0.0820, 0.0252),
    (0.0920, 0.0267),
    (0.1040, 0.0284),
    (0.1125, 0.0295),
    (0.1250, 0.0309),
    (0.1375, 0.0322),
    (0.1500, 0.0333),
    (0.1625, 0.0341),
    (0.1750, 0.0347),
    (0.1875, 0.0350),
    (0.2000, 0.0350),
    (0.2125, 0.0348),
    (0.2375, 0.0340),
    (0.2625, 0.0327),
    (0.2875, 0.0311),
    (0.3125, 0.0291),
    (0.3375, 0.0268),
    (0.3625, 0.0243),
    (0.3875, 0.0216),
    (0.4125, 0.0186),
    (0.4375, 0.0156),
    (0.4625, 0.0127),
    (0.4875, 0.0100),
    (0.5000, 0.0088),
    (0.5125, 0.0077),
    (0.5250, 0.0068),
    (0.5375, 0.0059),
    (0.5500, 0.0040),
    (0.5625, 0.0025),
    (0.6000, 0.0002),
]

HEIGHT = [
    (0.0000, 0.0030),
    (0.0060, 0.0110),
    (0.0140, 0.0166),
    (0.0240, 0.0218),
    (0.0380, 0.0271),
    (0.0520, 0.0317),
    (0.0640, 0.0355),
    (0.0730, 0.0380),
    (0.0820, 0.0404),
    (0.0920, 0.0428),
    (0.1040, 0.0452),
    (0.1125, 0.0469),
    (0.1250, 0.0491),
    (0.1375, 0.0510),
    (0.1500, 0.0527),
    (0.1625, 0.0540),
    (0.1750, 0.0550),
    (0.1875, 0.0557),
    (0.2000, 0.0560),
    (0.2125, 0.0560),
    (0.2250, 0.0558),
    (0.2375, 0.0553),
    (0.2625, 0.0537),
    (0.2875, 0.0515),
    (0.3125, 0.0487),
    (0.3375, 0.0454),
    (0.3625, 0.0417),
    (0.3875, 0.0376),
    (0.4125, 0.0333),
    (0.4375, 0.0289),
    (0.4625, 0.0244),
    (0.4875, 0.0199),
    (0.5000, 0.0177),
    (0.5125, 0.0156),
    (0.5250, 0.0138),
    (0.5375, 0.0130),
    (0.5500, 0.0105),
    (0.5625, 0.0080),
    (0.6000, 0.0050),
]


def width(y):
    return sample(WIDTH, y)


def height(y):
    return sample(HEIGHT, y)


STEP = 0.0125

STATIONS = [
    0.0640, 0.0730, 0.0820, 0.0920, 0.1040,
    0.1125, 0.1250, 0.1375, 0.1500
] + [0.1500 + i * STEP for i in range(1, 31)]

UPPER_JAW = [
    (0.0052, 0.0036,  0.0069, 0.0104, 0.0008),
    (0.0082, 0.0078,  0.0064, 0.0135, 0.0018),
    (0.0140, 0.0110,  0.0051, 0.0166, 0.0032),
    (0.0240, 0.0143,  0.0020, 0.0218, 0.0048),
    (0.0380, 0.0174, -0.0031, 0.0271, 0.0062),
    (0.0520, 0.0198, -0.0089, 0.0317, 0.0079),
]

LOWER_JAW = [
    (0.0007, 0.0035,  0.00065, -0.0019, 0.0007),
    (0.0030, 0.0067,  0.00095, -0.0049, 0.0015),
    (0.0100, 0.0105,  0.00030, -0.0094, 0.0025),
    (0.0220, 0.0140, -0.00230, -0.0153, 0.0038),
    (0.0370, 0.0172, -0.00630, -0.0227, 0.0052),
    (0.0520, 0.0198, -0.01090, -0.0296, 0.0067),
]


def jaw_points(row, upper):
    y, w, lip, crown, depth = row
    result = []

    for i in range(9):
        a = pi * i / 8.0
        s = sin(a)
        bulge = (0.148 if upper else -0.070) * ease(0.008, 0.064, y)
        x = w * cos(a) * (1.0 + bulge * s)
        z = mix(lip, crown, s)

        if i == 4:
            x = 0.0

        result.append((x, z))

    return result


def section_parameters(y):
    jaw = 1.0 - ease(0.064, 0.120, y)
    seam_z = -0.0138 * jaw
    trunk = ease(0.104, 0.175, y) * (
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
            * (1.0 + 0.148 * jaw * s - 0.055 * trunk * s)
        )

    s = clamp((seam_z - z) / max(0.00001, h + seam_z))
    return (
        w * sqrt(max(0.0, 1.0 - s * s))
        * (1.0 - 0.070 * jaw * s + 0.062 * trunk * s)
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


# The cheek is part of the continuous head surface. Its shallow relief
# returns smoothly into the jaw without an intersecting plate edge.

CHEEK_PROFILE = {
    0.0640: (-0.0066, -0.0190, 0.00042),
    0.0730: (-0.0057, -0.0237, 0.00093),
    0.0820: (-0.0031, -0.0270, 0.00115),
    0.0920: (-0.0033, -0.0280, 0.00097),
    0.1040: (-0.0100, -0.0237, 0.00034),
}

EYE_Y = 0.0675
EYE_Z = 0.0108


def head_side(y):
    regular = regular_side(y)
    top, bottom, lift = CHEEK_PROFILE[y]
    z_upper = regular[2][1]
    z_lower = regular[7][1]

    mid = 0.5 * (top + bottom)

    if y == 0.0640:
        mid = -0.0138

    zs = [
        z_upper,
        mix(z_upper, top, 0.49),
        top + 0.0020,
        top - 0.0010,
        top - 0.0040,
        mid,
        bottom + 0.0040,
        bottom + 0.0010,
        bottom - 0.0020,
        mix(bottom - 0.0020, z_lower, 0.34),
        mix(bottom - 0.0020, z_lower, 0.69),
        z_lower,
    ]

    profile = [
        0.0, 0.0, 0.022, 0.235, 0.710, 1.0,
        0.755, 0.270, 0.035, 0.0, 0.0, 0.0
    ]

    points = [regular[0], regular[1]]

    for z, weight in zip(zs, profile):
        x = section_x(y, z) + lift * weight

        # A very shallow orbital depression beneath the wet corneal surface.
        orbital_r = sqrt((y - EYE_Y) ** 2 + (z - EYE_Z) ** 2)
        socket = 1.0 - ease(0.0070, 0.0175, orbital_r)
        x -= 0.00062 * socket

        points.append((x, z, weight * lift / 0.00115))

    points.append(regular[8])

    assert len(points) == 15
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


start_shell()

body_sides = []
body_rings = []

for y in STATIONS:
    profile = head_side(y) if y in CHEEK_PROFILE else regular_side(y)
    positive = [
        vertex(x, y, z, cheek=weight)
        for x, z, weight in profile
    ]

    negative = [positive[0]]
    for x, z, weight in profile[1:-1]:
        negative.append(vertex(-x, y, z, cheek=weight))
    negative.append(positive[-1])

    body_sides.append((positive, negative))
    body_rings.append(positive + list(reversed(negative[1:-1])))

for i in range(len(body_sides) - 1):
    for side_index in range(2):
        a = body_sides[i][side_index]
        b = body_sides[i + 1][side_index]

        if len(a) == len(b):
            bridge(a, b, BODY, False)
        else:
            graded_bridge(
                b, a,
                [0, 1, 2, 3, 4, 7, 11, 13, 14]
            )

    seam(body_sides[i][0][0], body_sides[i + 1][0][0])
    seam(body_sides[i][0][-1], body_sides[i + 1][0][-1])

for y, ring in zip(STATIONS, body_rings):
    if any(abs(y - cut) < 0.000001
           for cut in (0.1375, 0.2875, 0.4250, 0.5250)):
        path_seam(ring, True)


# --------------------------------------------------------------------------
# Continuous jaw rims and recessed mouth cavity
# --------------------------------------------------------------------------

def jaw_ring(row, upper):
    y, w, lip, crown, depth = row
    sgn = 1.0 if upper else -1.0
    outside = [vertex(x, y, z) for x, z in jaw_points(row, upper)]
    inside = []

    for i in range(7):
        a = pi * i / 6.0
        inside.append(vertex(
            0.880 * w * cos(a), y,
            lip + sgn * (0.00038 + depth * sin(a))
        ))

    return outside, inside


def connect_jaws(a, b):
    ao, ai = a
    bo, bi = b

    bridge(ao, bo, BODY, False)
    bridge(ai, bi, MOUTH, False)

    polygon((ao[0], ai[0], bi[0], bo[0]), LIP)
    polygon((ao[-1], ai[-1], bi[-1], bo[-1]), LIP)

    for i in (0, -1):
        seam(ai[i], bi[i])
        hard(ai[i], bi[i])

    seam(ao[4], bo[4])


inner_upper = [
    vertex(
        0.0192 * cos(i * pi / 6.0), 0.064,
        -0.0138 + 0.0098 * sin(i * pi / 6.0)
    )
    for i in range(7)
]

inner_lower = [inner_upper[0]]
for i in range(1, 6):
    a = pi * i / 6.0
    inner_lower.append(vertex(
        0.0192 * cos(a), 0.064,
        -0.0138 - 0.0082 * sin(a)
    ))
inner_lower.append(inner_upper[-1])

throat = inner_upper + list(reversed(inner_lower[1:-1]))
cap(throat, vertex(0.0, 0.0705, -0.0124), MOUTH)
path_seam(throat, True)

for upper, rows, inner_end in (
    (True, UPPER_JAW, inner_upper),
    (False, LOWER_JAW, inner_lower),
):
    parts = [jaw_ring(row, upper) for row in rows]

    for a, b in zip(parts, parts[1:]):
        connect_jaws(a, b)

    outer, inner = parts[-1]
    bridge(inner, inner_end, MOUTH, False)

    for side_index in range(2):
        head = body_sides[0][side_index]

        if side_index == 0:
            jaw_arc = list(reversed(outer[:5]))
            border = 0
        else:
            jaw_arc = outer[4:]
            border = -1

        if upper:
            head_arc = head[:8]
            mapping = [0, 1, 2, 3, 7]
        else:
            head_arc = list(reversed(head[7:]))
            mapping = [0, 1, 2, 4, 7]

        graded_bridge(jaw_arc, head_arc, mapping)

        polygon((
            outer[border], inner[border],
            inner_end[border], head[7]
        ), LIP)

        seam(inner[border], inner_end[border])
        hard(inner[border], inner_end[border])

    seam(outer[4], body_sides[0][0][0 if upper else -1])

    outside, inside = parts[0]
    p = (
        vertex(0.0, 0.0045, 0.0083)
        if upper else vertex(0.0, 0.0, 0.0)
    )

    for i in range(8):
        polygon((outside[i], outside[i + 1], p), BODY, 2.15)

    for i in range(6):
        polygon((inside[i], inside[i + 1], p), MOUTH)

    polygon((outside[0], inside[0], p), LIP)
    polygon((outside[-1], inside[-1], p), LIP)

    seam(outside[4], p)
    seam(inside[0], p)
    seam(inside[-1], p)

collect_skin = False


# --------------------------------------------------------------------------
# Fin construction helpers
# --------------------------------------------------------------------------

def uneven_fractions(count, amount=0.22):
    # Individual supporting rays have unequal intervals. The intermediate
    # membrane samples remain inside their neighbouring ray intervals.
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
            random.uniform(0.40, 0.60)
        ))

    values.append(1.0)
    return values


def ribbon_section(fractions, fn, growth, family):
    a, b = [], []
    n = len(fractions)

    for j, t in enumerate(fractions):
        support = 1.0 if j % 2 == 0 else 0.0
        p, q, root_distance, margin = fn(t, support, j)
        ray_coord = 0.5 * j

        va = vertex(
            *p, ray=ray_coord, growth=growth,
            root=root_distance, margin=margin, family=family
        )

        vb = va if j in (0, n - 1) else vertex(
            *q, ray=ray_coord, growth=growth,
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
            FIN_ROOT, 0.50
        )

    for side in (a, b):
        path_seam(side)
        path_hard(side)


def close_ribbon_tip(section, tips):
    n = len(tips)

    for strip in section:
        for j in range(n - 1):
            if j == 0:
                polygon((strip[j], strip[j + 1], tips[j]), FIN)
                polygon((strip[j + 1], tips[j + 1], tips[j]), FIN)
            elif j == n - 2:
                polygon((strip[j], strip[j + 1], tips[j + 1]), FIN)
                polygon((strip[j], tips[j + 1], tips[j]), FIN)
            else:
                polygon((
                    strip[j], strip[j + 1],
                    tips[j + 1], tips[j]
                ), FIN)

    path_hard(tips)
    path_seam(tips)

    for j in (0, -1):
        hard(section[0][j], tips[j])
        seam(section[0][j], tips[j])


# --------------------------------------------------------------------------
# Continuous peduncle and caudal fin
# --------------------------------------------------------------------------

tail_rows = [
    (0.5375, 0.0130, 0.00585, 0.00),
    (0.5500, 0.0222, 0.00370, 0.40),
    (0.5625, 0.0330, 0.00205, 0.72),
    (0.5750, 0.0426, 0.00123, 0.90),
    (0.5875, 0.0493, 0.00075, 1.00),
]

tail_sections = []
tail_fractions = uneven_fractions(33, 0.25)

for k, (y, h, w, flare) in enumerate(tail_rows):
    def tail_point(t, support, j):
        q = mix(cos(pi * t), 1.0 - 2.0 * t, flare)
        arch = max(0.0, sin(pi * t))

        z = h * q + 0.00045 * flare * sin(2.0 * pi * t) * arch

        x = flare * arch * (
            0.00078 * sin(4.1 * t + 0.5)
            + 0.00029 * sin(8.5 * t)
        )

        d = w * arch ** (1.0 - 0.46 * flare)
        d *= 1.0 - 0.145 * flare * (1.0 - support)

        # Skin extends into the central caudal rays in a shallow rounded
        # tongue. The material further breaks up this irregular boundary.
        root = (
            y - 0.5379
            - 0.0083 * arch ** 1.65
            + 0.0010 * sin(6.1 * t + 0.71)
        )

        margin = min(1.0, min(t, 1.0 - t) * 9.0)

        return (x + d, y, z), (x - d, y, z), root, margin

    tail_sections.append(ribbon_section(
        tail_fractions, tail_point,
        (y - 0.5375) / 0.0625, 1.0
    ))

right, left = body_sides[-1]

for coarse, fine in (
    (right, tail_sections[0][0]),
    (left, tail_sections[0][1]),
):
    graded_bridge(
        coarse, fine,
        [0, 4, 8, 12, 16, 20, 24, 28, 32],
        BODY
    )

seam(right[0], tail_sections[0][0][0])
seam(right[-1], tail_sections[0][0][-1])

for i, (a, b) in enumerate(zip(tail_sections, tail_sections[1:])):
    join_ribbon(a, b, FIN_ROOT if i == 0 else FIN)

tail_tips = []

tail_irregularity = [
    random.uniform(-0.00040, 0.00040)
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
            irregular -= random.uniform(0.00010, 0.00073)

        y += irregular
        y += 0.00024 * sin(12.5 * t + 0.8)
        y = min(y, 0.59985)

    x = sin(pi * t) * (
        0.00084 * sin(4.1 * t + 0.52)
        + 0.00039 * sin(8.5 * t)
    )

    tail_tips.append(vertex(
        x, y, 0.0525 * q,
        ray=0.5 * j, growth=1.0,
        root=0.050, margin=0.0, family=1.0
    ))

close_ribbon_tip(tail_sections[-1], tail_tips)


# --------------------------------------------------------------------------
# Tongue and tiny wholly internal teeth
# --------------------------------------------------------------------------

start_shell()
tongue_rings = []

for y, w, z, h in (
    (0.0130, 0.0038, -0.0036, 0.0013),
    (0.0220, 0.0070, -0.0052, 0.0019),
    (0.0350, 0.0092, -0.0091, 0.0023),
    (0.0480, 0.0097, -0.0140, 0.0027),
):
    tongue_rings.append([
        vertex(
            w * cos(i * pi / 4.0),
            y,
            z + h * sin(i * pi / 4.0)
        )
        for i in range(8)
    ])

for a, b in zip(tongue_rings, tongue_rings[1:]):
    bridge(a, b, TONGUE)
    seam(a[0], b[0])
    seam(a[4], b[4])

front = vertex(0.0, 0.0100, -0.0028)
back = vertex(0.0, 0.0555, -0.0167)

cap(tongue_rings[0], front, TONGUE)
cap(tongue_rings[-1], back, TONGUE)

for i in (0, 4):
    seam(tongue_rings[0][i], front)
    seam(tongue_rings[-1][i], back)

for side in (-1.0, 1.0):
    for y0 in (0.0145, 0.0220, 0.0300, 0.0392):
        start_shell()

        y = y0 + random.uniform(-0.00065, 0.00065)
        w = sample([(r[0], r[1]) for r in UPPER_JAW], y)
        lip = sample([(r[0], r[2]) for r in UPPER_JAW], y)
        arch = sample([(r[0], r[4]) for r in UPPER_JAW], y)

        x = side * w * 0.724
        z = lip + 0.00042 + arch * 0.54
        r = random.uniform(0.00030, 0.00043)

        ring = [
            vertex(
                x + r * cos(2.0 * pi * i / 3.0),
                y + r * sin(2.0 * pi * i / 3.0),
                z + 0.00018
            )
            for i in range(3)
        ]

        root = vertex(x, y, z + 0.00062)
        tip = vertex(
            x - side * 0.00036,
            y + 0.00034,
            z - random.uniform(0.00090, 0.00132)
        )

        cap(ring, root, TEETH)
        cap(ring, tip, TEETH)

        path_seam(ring, True)
        seam(ring[0], root)
        seam(ring[0], tip)


# --------------------------------------------------------------------------
# Low-profile orbital rims and gently convex corneal surfaces
# --------------------------------------------------------------------------

for side in (-1.0, 1.0):
    start_shell()

    rings = []
    cx = skin(EYE_Y, EYE_Z)

    dy = (
        skin(EYE_Y + 0.006, EYE_Z)
        - skin(EYE_Y - 0.006, EYE_Z)
    ) / 0.012

    dz = (
        skin(EYE_Y, EYE_Z + 0.006)
        - skin(EYE_Y, EYE_Z - 0.006)
    ) / 0.012

    profiles = (
        (0.01565, -0.00105),
        (0.01495,  0.00013),
        (0.01420,  0.00038),
        (0.01372,  0.00019),
        (0.01110,  0.00073),
        (0.00705,  0.00122),
    )

    for k, (radius, lift) in enumerate(profiles):
        ring = []

        for i in range(22):
            a = 2.0 * pi * i / 22.0

            yy = radius * cos(a)
            zz = radius * sin(a)

            if k < 4:
                zz *= 0.986
                zz -= 0.00017 * max(0.0, sin(a)) ** 2

            y = EYE_Y + yy
            z = EYE_Z + zz
            upper = max(0.0, sin(a))

            surface_x = skin(y, z)
            tangent_x = cx + dy * yy + dz * zz

            if k <= 3:
                x = surface_x + lift

                if k in (1, 2):
                    x += 0.00022 * upper
            else:
                cap_x = (
                    tangent_x + 0.00155
                    - 0.00245 * (radius / 0.01372) ** 2
                )

                x = max(
                    surface_x + 0.00035,
                    mix(
                        surface_x + lift,
                        cap_x,
                        0.52 if k == 4 else 0.80
                    )
                )

            ring.append(vertex(
                side * x, y, z,
                tone=upper if k < 4 else 0.0
            ))

        rings.append(ring)

    for i in range(5):
        bridge(rings[i], rings[i + 1], RIM if i < 3 else EYE)

    eye_front = vertex(
        side * (cx + 0.00165), EYE_Y, EYE_Z
    )
    eye_back = vertex(
        side * (cx - 0.0046), EYE_Y, EYE_Z
    )

    cap(rings[-1], eye_front, EYE)
    cap(rings[0], eye_back, RIM, 0.45)

    path_seam(rings[0], True)
    path_seam(rings[3], True)


# --------------------------------------------------------------------------
# Gently lifted operculum with a recessed rear edge
# --------------------------------------------------------------------------

GILL_OUTLINE = [
    (0.0810,  0.0055),
    (0.0860,  0.0190),
    (0.0980,  0.0280),
    (0.1155,  0.0325),
    (0.1310,  0.0285),
    (0.1420,  0.0190),
    (0.1480,  0.0060),
    (0.1490, -0.0060),
    (0.1450, -0.0200),
    (0.1360, -0.0320),
    (0.1200, -0.0367),
    (0.1020, -0.0312),
    (0.0890, -0.0205),
    (0.0820, -0.0085),
]


def make_gill(side):
    start_shell()
    cy, cz = 0.1155, -0.0035
    rings = []

    for k in range(5):
        ring = []

        for y0, z0 in GILL_OUTLINE:
            rear = ease(0.110, 0.144, y0)
            rear *= 1.0 - 0.27 * ease(0.014, 0.034, -z0)

            if k == 0:
                y = y0 - 0.0062 * rear
                z = mix(z0, cz, 0.082)
                lift = -0.00165
                tone = 1.0
            elif k == 1:
                y = y0 - 0.0031 * rear
                z = mix(z0, cz, 0.025)
                lift = -0.00050 + 0.00080 * rear
                tone = 0.97
            elif k == 2:
                y, z = y0, z0
                lift = -0.00050 + 0.00240 * rear
                tone = 0.65 * rear
            elif k == 3:
                y = mix(y0, cy, 0.040)
                z = mix(z0, cz, 0.047)
                lift = -0.00006 + 0.00252 * rear
                tone = 0.18 * rear
            else:
                y = mix(y0, cy, 0.385)
                z = mix(z0, cz, 0.385)
                lift = 0.00086 + 0.00150 * rear
                tone = 0.0

            x = min(0.03493, skin(y, z) + lift)
            ring.append(vertex(side * x, y, z, tone=tone))

        rings.append(ring)

    bridge(rings[0], rings[1], GILL_DARK)
    bridge(rings[1], rings[2], GILL_DARK)
    bridge(rings[2], rings[3], PLATE)
    bridge(rings[3], rings[4], PLATE)

    cap(
        rings[4],
        vertex(side * (skin(cy, cz) + 0.00160), cy, cz),
        PLATE
    )
    cap(
        rings[0],
        vertex(side * (skin(cy, cz) - 0.0051), cy, cz),
        GILL_DARK, 0.45
    )

    path_seam(rings[2], True)
    path_hard(rings[2], True)


def make_nostril(side):
    start_shell()
    cy, cz = 0.0375, 0.0107
    rings = []

    for scale, lift in (
        (1.00, -0.00065),
        (0.82,  0.00054),
        (0.55,  0.00034),
    ):
        ring = []

        for i in range(8):
            a = pi * i / 4.0
            dy = 0.00310 * scale * cos(a)
            dz = 0.00155 * scale * sin(a)

            y = cy + dy
            z = cz + dz + dy * 0.25

            x = skin(y, z) + lift + 0.00014 * max(0.0, -cos(a))
            ring.append(vertex(side * x, y, z))

        rings.append(ring)

    bridge(rings[0], rings[1], BODY)
    bridge(rings[1], rings[2], RIM)

    cap(
        rings[2],
        vertex(side * (skin(cy, cz) + 0.000025), cy, cz),
        NOSTRIL
    )
    cap(
        rings[0],
        vertex(side * (skin(cy, cz) - 0.0017), cy, cz),
        BODY, 0.40
    )

    path_seam(rings[0], True)


for side in (-1.0, 1.0):
    make_gill(side)
    make_nostril(side)


# --------------------------------------------------------------------------
# Three dorsal and two anal fins
# --------------------------------------------------------------------------

def median_fin(start, intervals, subdivisions, sign, envelope,
               thickness, phase, family):
    start_shell()
    count = intervals * subdivisions

    # Preserve every deformation station, with irregular ray spacing
    # between the stations.
    anchors = []

    for interval in range(intervals):
        for sub_index in range(subdivisions):
            local = sub_index / subdivisions

            if sub_index:
                local += random.uniform(-0.17, 0.17) / subdivisions

            anchors.append((interval + local) / intervals)

    anchors.append(1.0)

    fractions = []

    for j in range(count):
        fractions.append(anchors[j])
        fractions.append(mix(
            anchors[j], anchors[j + 1],
            random.uniform(0.395, 0.605)
        ))

    fractions.append(1.0)

    raw_variation = [
        random.uniform(-0.00074, 0.00074)
        for _ in range(count + 1)
    ]

    ray_heights = []
    for j, t in enumerate(anchors):
        variation = (
            0.58 * raw_variation[j]
            + 0.21 * raw_variation[max(0, j - 1)]
            + 0.21 * raw_variation[min(count, j + 1)]
        )
        h = smooth_sample(envelope, t)
        h += variation
        h += 0.00031 * sin(8.7 * t + phase)
        ray_heights.append(max(0.0022, h))

    columns = []

    for j, t in enumerate(fractions):
        y0 = start + STEP * intervals * t
        ym = y0 + STEP
        yt = y0 + 2.0 * STEP
        is_ray = j % 2 == 0

        if is_ray:
            h = ray_heights[j // 2]
            support = random.uniform(0.74, 1.0)
        else:
            i = j // 2
            f = (t - anchors[i]) / (anchors[i + 1] - anchors[i])
            h = mix(ray_heights[i], ray_heights[i + 1], f)

            dip = random.uniform(0.00009, 0.00069)
            dip *= 0.55 + 0.45 * sin(pi * t)
            h -= min(dip, h * 0.090)
            support = random.uniform(0.03, 0.24)

        wave = sin(phase + t * pi * 1.48)

        lean = (
            0.00160 * wave
            + 0.00060 * sin(phase + 5.3 * t)
        )
        lean *= 0.65 + 0.35 * sin(pi * t)

        envelope_width = 0.59 + 0.41 * sin(pi * t) ** 0.64

        root_half = (
            thickness * envelope_width * (0.97 + 0.03 * support)
        )
        mid_half = (
            (0.00043 + 0.00020 * support) * envelope_width
        )

        root_z = sign * (height(y0) - 0.00310)
        mid_z = sign * (height(ym) + h * 0.51)
        tip_z = sign * (height(yt) + h)

        camber = (
            0.00068 * sin(pi * t + phase)
            + 0.00008 * (1.0 - support)
        )

        mid_x = lean * 0.29 + camber
        tip_x = lean + (1.0 - support) * 0.000075

        coord = 0.5 * j
        margin = min(1.0, min(t, 1.0 - t) * 12.0)

        columns.append([
            vertex(
                -root_half, y0, root_z,
                ray=coord, growth=0.0,
                root=-0.00310, margin=margin, family=family
            ),
            vertex(
                mid_x - mid_half, ym, mid_z,
                ray=coord, growth=0.51,
                root=h * 0.51, margin=margin, family=family
            ),
            vertex(
                tip_x, yt, tip_z,
                ray=coord, growth=1.0,
                root=h, margin=0.0, family=family
            ),
            vertex(
                mid_x + mid_half, ym, mid_z,
                ray=coord, growth=0.51,
                root=h * 0.51, margin=margin, family=family
            ),
            vertex(
                root_half, y0, root_z,
                ray=coord, growth=0.0,
                root=-0.00310, margin=margin, family=family
            ),
        ])

    for a, b in zip(columns, columns[1:]):
        for k in range(5):
            m = (k + 1) % 5

            polygon(
                (a[k], a[m], b[m], b[k]),
                FIN_ROOT if k == 4 else FIN,
                0.45 if k == 4 else 0.96
            )

        for k in (0, 2, 4):
            seam(a[k], b[k])
            hard(a[k], b[k])

    for col in (columns[0], columns[-1]):
        polygon((col[0], col[1], col[4]), FIN)
        polygon((col[1], col[3], col[4]), FIN)
        polygon((col[1], col[2], col[3]), FIN)

        path_hard(col, True)
        path_seam(col, True)


median_fin(
    0.1500, 4, 3, 1.0,
    [(0.00, 0.0205), (0.12, 0.0310), (0.27, 0.0340),
     (0.45, 0.0284), (0.67, 0.0190), (0.86, 0.0104),
     (1.00, 0.0039)],
    0.00285, 0.74, 2.0
)

median_fin(
    0.2375, 8, 2, 1.0,
    [(0.00, 0.0132), (0.11, 0.0224), (0.27, 0.0252),
     (0.45, 0.0239), (0.69, 0.0196), (0.87, 0.0120),
     (1.00, 0.0046)],
    0.00265, 2.09, 3.0
)

median_fin(
    0.3875, 6, 2, 1.0,
    [(0.00, 0.0108), (0.17, 0.0197), (0.38, 0.0236),
     (0.59, 0.0227), (0.79, 0.0176), (1.00, 0.0054)],
    0.00225, 4.32, 4.0
)

median_fin(
    0.2125, 10, 2, -1.0,
    [(0.00, 0.0100), (0.10, 0.0176), (0.25, 0.0207),
     (0.47, 0.0194), (0.72, 0.0144), (0.90, 0.0085),
     (1.00, 0.0032)],
    0.00255, 1.71, 5.0
)

median_fin(
    0.3750, 7, 2, -1.0,
    [(0.00, 0.0085), (0.16, 0.0166), (0.38, 0.0207),
     (0.60, 0.0192), (0.81, 0.0146), (1.00, 0.0049)],
    0.00215, 5.08, 6.0
)


# --------------------------------------------------------------------------
# Swept paired fins with fleshy, colour-continuous attachments
# --------------------------------------------------------------------------

def pectoral(side):
    start_shell()
    sections = []
    phase = random.uniform(0.0, 2.0 * pi)
    fractions = uneven_fractions(11, 0.25)
    family = 7.0 if side > 0.0 else 8.0

    rows = [
        (0.1375, -0.0098, 0.0067, -0.0034, 0.00135),
        (0.1500, -0.0091, 0.0103,  0.0002, 0.00210),
        (0.1625, -0.0084, 0.0117,  0.0025, 0.00175),
        (0.1750, -0.0067, 0.0120,  0.0038, 0.00130),
        (0.1875, -0.0042, 0.0111,  0.0044, 0.00102),
        (0.2000, -0.0012, 0.0096,  0.0046, 0.00084),
        (0.2125,  0.0018, 0.0071,  0.0044, 0.00064),
        (0.2250,  0.0045, 0.0040,  0.0041, 0.00043),
    ]

    for k, (y, cz, half, lift, thickness) in enumerate(rows):
        def point(t, support, j):
            q = 1.0 - 2.0 * t
            arch = max(0.0, sin(pi * t))
            z = cz + half * q

            x = skin(y, z) + lift
            x += arch * (
                0.00128 + 0.00046 * sin(phase + k * 0.39)
            )
            x += 0.000095 * arch * (1.0 - support)

            d = thickness * arch ** 0.65 * (
                0.79 + 0.21 * support
            )

            root = (
                y - 0.1495
                - 0.0028 * arch
                + 0.0010 * sin(phase + 4.1 * t)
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
        y = 0.2400 - 0.0128 * t ** 1.23
        y += 0.00030 * sin(phase + 7.3 * t)

        if j % 2:
            y -= random.uniform(0.00012, 0.00055)

        z = 0.0079 - 0.0058 * t + 0.00053 * sin(pi * t)
        x = skin(y, z) + 0.0037 + 0.00068 * sin(pi * t)

        tips.append(vertex(
            side * x, y, z,
            ray=0.5 * j, growth=1.0,
            root=0.073, margin=0.0, family=family
        ))

    close_ribbon_tip(sections[-1], tips)


def pelvic(side):
    start_shell()
    sections = []
    fractions = uneven_fractions(7, 0.24)
    family = 9.0 if side > 0.0 else 10.0
    phase = random.uniform(0.0, 2.0 * pi)

    rows = [
        (0.1125, 0.0104, -0.0408, 0.0042, 0.00125),
        (0.1250, 0.0127, -0.0461, 0.0061, 0.00140),
        (0.1375, 0.0153, -0.0511, 0.0068, 0.00116),
        (0.1500, 0.0175, -0.0550, 0.0060, 0.00090),
        (0.1625, 0.0190, -0.0578, 0.0049, 0.00066),
        (0.1750, 0.0198, -0.0591, 0.0031, 0.00047),
    ]

    for k, (y, cx, cz, half, thickness) in enumerate(rows):
        def point(t, support, j):
            q = 1.0 - 2.0 * t
            arch = max(0.0, sin(pi * t))

            x = cx + 0.68 * half * q + 0.00072 * arch
            z = cz + 0.733 * half * q + 0.00032 * arch
            d = thickness * arch ** 0.63 * (
                0.78 + 0.22 * support
            )

            root = (
                y - 0.1290
                - 0.0026 * q
                - 0.0020 * arch
                + 0.00105 * sin(phase + 5.6 * t)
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
        y += 0.00020 * sin(phase + 5.2 * t)

        if j % 2:
            y -= random.uniform(0.00010, 0.00052)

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


# --------------------------------------------------------------------------
# Orientation, topology and triangle-budget validation
# --------------------------------------------------------------------------

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

for e in bm.edges:
    e.smooth = True

for a, b in hard_edges:
    e = bm.edges.get((a, b))
    if e is not None:
        e.smooth = False

for a, b in uv_seams:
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


# --------------------------------------------------------------------------
# Single opaque wet-skin material
# --------------------------------------------------------------------------

mat = bpy.data.materials.new("AlaskaPollock_WetSkin")
mat.use_nodes = True
mat.diffuse_color = (0.205, 0.238, 0.204, 1.0)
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
        -7800 + 230 * (node_number // 22),
        2800 - 190 * (node_number % 22)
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


def maximum(a, b):
    return calc('MAXIMUM', a, b)


def minimum(a, b):
    return calc('MINIMUM', a, b)


def inverse(a):
    return sub(1.0, a)


def saturate(a):
    return minimum(1.0, maximum(0.0, a))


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


def attribute(name):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Fac"]


def blend(a, b, factor, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    connect(n.inputs[0], factor)
    connect(n.inputs[1], a)
    connect(n.inputs[2], b)
    return n.outputs[0]


def gain(color, factor):
    n = node("ShaderNodeMixRGB")
    n.blend_type = 'MULTIPLY'
    n.inputs[0].default_value = 1.0
    connect(n.inputs[1], color)
    connect(n.inputs[2], factor)
    return n.outputs[0]


def ramp(value, stops, label=""):
    n = node("ShaderNodeValToRGB", label)
    cr = n.color_ramp
    cr.interpolation = 'EASE'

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


def edge_cells(coords, randomness=0.90, label=""):
    n = node("ShaderNodeTexVoronoi", label)
    n.voronoi_dimensions = '3D'
    n.feature = 'DISTANCE_TO_EDGE'

    connect(n.inputs["Vector"], coords)
    connect(n.inputs["Scale"], 1.0)

    if "Randomness" in n.inputs:
        connect(n.inputs["Randomness"], randomness)

    return n.outputs["Distance"]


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

xyz = node("ShaderNodeSeparateXYZ")
connect(xyz.inputs[0], coords)

X, Y, Z = xyz.outputs[0], xyz.outputs[1], xyz.outputs[2]

tissue = attribute("tissue")
flank = attribute("flank")
edge_tone = attribute("edge_tone")
cheek = attribute("cheek")

ray_coordinate = attribute("ray_coordinate")
fin_growth = attribute("fin_growth")
root_distance = attribute("root_distance")
fin_margin = attribute("fin_margin")
fin_family = attribute("fin_family")

body_mask = region(BODY)
mouth_mask = region(MOUTH)
tongue_mask = region(TONGUE)
teeth_mask = region(TEETH)
eye_mask = region(EYE)
rim_mask = region(RIM)
gill_mask = region(GILL_DARK)
fin_mask = region(FIN)
nose_mask = region(NOSTRIL)
plate_mask = region(PLATE)
lip_mask = region(LIP)
root_mask = region(FIN_ROOT)

skin_mask = maximum(body_mask, plate_mask)
all_fins = maximum(fin_mask, root_mask)


# --------------------------------------------------------------------------
# Independent three-dimensional pigment fields
# --------------------------------------------------------------------------

broad = noise(
    vector(mul(X, 31.0), mul(Y, 13.5), mul(Z, 27.0)),
    1.0, 3.4, 0.60, 0.46, "Broad pigment fields"
)

middle = noise(
    vector(mul(X, 65.0), mul(Y, 42.0), mul(Z, 72.0)),
    1.0, 3.0, 0.59, 0.38, "Uneven skin pigment"
)

fine = noise(
    coords, 252.0, 2.1, 0.55, 0.18,
    "Fine changes beneath the wet surface"
)

pigment_height = add(flank, mul(sub(broad, 0.5), 0.235))
pigment_height = add(
    pigment_height, mul(sub(middle, 0.5), 0.090)
)

height_factor = saturate(add(0.5, mul(pigment_height, 0.5)))

skin_color = ramp(height_factor, [
    (0.000, (0.627, 0.660, 0.630)),
    (0.125, (0.582, 0.634, 0.611)),
    (0.260, (0.469, 0.549, 0.548)),
    (0.385, (0.350, 0.428, 0.431)),
    (0.480, (0.243, 0.315, 0.301)),
    (0.565, (0.145, 0.193, 0.151)),
    (0.665, (0.094, 0.124, 0.074)),
    (0.800, (0.058, 0.075, 0.039)),
    (0.920, (0.032, 0.041, 0.022)),
    (1.000, (0.021, 0.028, 0.015)),
], "Silver-white belly, silver sides and olive back")

warm_olive = blend(
    (0.095, 0.079, 0.038, 1.0),
    (0.040, 0.081, 0.048, 1.0),
    smooth(broad, 0.24, 0.77)
)

skin_color = blend(
    skin_color, warm_olive,
    mul(smooth(flank, 0.20, 0.83), 0.30)
)


def pigment_track(center, wander, width_value, frequency,
                  offset_x, offset_y, offset_z, threshold):
    drift = noise(
        vector(
            add(mul(X, 47.0), offset_x),
            add(mul(Y, frequency * 0.42), offset_y),
            add(mul(Z, 15.0), offset_z)
        ),
        1.0, 2.4, 0.58, 0.57
    )

    axis = add(center, mul(sub(drift, 0.5), wander))
    axis = add(axis, mul(sub(middle, 0.5), 0.17))

    distance = absolute(sub(flank, axis))
    irregular_width = add(
        width_value, mul(sub(broad, 0.5), 0.13)
    )

    band = inverse(smooth(
        distance, mul(irregular_width, 0.19), irregular_width
    ))

    patch = noise(
        vector(
            add(mul(X, 86.0), offset_x * 1.79),
            add(mul(Y, frequency), offset_y * 1.63),
            add(mul(Z, 78.0), offset_z * 2.11)
        ),
        1.0, 2.25, 0.58, 0.51
    )

    breakup = smooth(
        patch, threshold - 0.080, threshold + 0.070
    )

    return mul(band, breakup)


row_a = pigment_track(
    0.135, 0.62, 0.240, 31.0, 3.2, 1.9, 0.7, 0.456
)
row_b = pigment_track(
    0.455, 0.59, 0.265, 24.5, 8.7, 6.1, 3.2, 0.445
)
row_c = pigment_track(
    0.746, 0.48, 0.224, 34.0, 5.1, 9.3, 7.3, 0.503
)

patches = maximum(row_a, maximum(row_b, mul(row_c, 0.86)))

patch_extent = mul(
    smooth(Y, 0.081, 0.148),
    inverse(smooth(Y, 0.508, 0.558))
)

patches = mul(patches, patch_extent)

brown = blend(
    (0.013, 0.013, 0.006, 1.0),
    (0.054, 0.043, 0.018, 1.0),
    smooth(middle, 0.24, 0.74)
)

skin_color = blend(
    skin_color, brown,
    mul(patches, 0.85),
    "Broken lengthwise pollock blotches"
)

mottling = mul(
    smooth(middle, 0.42, 0.68),
    mul(smooth(flank, -0.12, 0.57), 0.24)
)

skin_color = blend(
    skin_color,
    (0.032, 0.041, 0.019, 1.0),
    mottling
)


# --------------------------------------------------------------------------
# Soft, broken pigment network on the upper flank
# --------------------------------------------------------------------------

net_coords = vector(
    mul(X, 103.0),
    mul(Y, 91.0),
    mul(Z, 124.0)
)

net_warp = noise_node(
    net_coords, 0.39, 2.6, 0.61, 0.47,
    "Distorted pigment network"
)

net_coords = vector_op(
    'ADD', net_coords,
    vector_op(
        'MULTIPLY',
        net_warp.outputs["Color"],
        (1.18, 1.36, 1.13)
    )
)

net_distance = edge_cells(
    net_coords, 0.97, "Irregular subcutaneous pigment"
)

net_break = noise(
    vector(
        add(mul(X, 108.0), 1.8),
        add(mul(Y, 75.0), 4.7),
        add(mul(Z, 128.0), 7.9)
    ),
    1.0, 2.7, 0.61, 0.46,
    "Broken dark and pale flecks"
)

net_mask = mul(
    smooth(flank, -0.52, 0.17),
    mul(
        smooth(Y, 0.048, 0.147),
        inverse(smooth(Y, 0.501, 0.560))
    )
)

soft_network = inverse(smooth(net_distance, 0.035, 0.255))

dark_flecks = mul(
    mul(soft_network, smooth(net_break, 0.41, 0.665)),
    net_mask
)

light_flecks = mul(
    mul(
        smooth(net_distance, 0.065, 0.300),
        inverse(smooth(net_break, 0.335, 0.555))
    ),
    net_mask
)

skin_color = gain(
    skin_color,
    sub(1.0, mul(dark_flecks, 0.235))
)

skin_color = blend(
    skin_color,
    (0.276, 0.308, 0.245, 1.0),
    mul(light_flecks, 0.126),
    "Soft silver and olive flecks"
)


# --------------------------------------------------------------------------
# Silver-white belly with subdued natural staining and folds
# --------------------------------------------------------------------------

belly = inverse(smooth(flank, -0.95, -0.36))

belly_cloud = noise(
    vector(
        add(mul(X, 61.0), 5.31),
        add(mul(Y, 25.0), 3.61),
        add(mul(Z, 58.0), 1.73)
    ),
    1.0, 3.2, 0.61, 0.65,
    "Soft abdominal colour variation"
)

belly_grey = noise(
    vector(
        add(mul(X, 87.0), 8.21),
        add(mul(Y, 39.0), 1.16),
        add(mul(Z, 62.0), 6.42)
    ),
    1.0, 2.7, 0.59, 0.52,
    "Uneven grey abdominal stains"
)

pink_mask = mul(
    belly,
    mul(
        smooth(belly_cloud, 0.485, 0.705),
        inverse(smooth(belly_grey, 0.44, 0.70))
    )
)

grey_mask = mul(
    belly,
    smooth(belly_grey, 0.515, 0.735)
)

skin_color = blend(
    skin_color,
    (0.585, 0.466, 0.443, 1.0),
    mul(pink_mask, 0.245),
    "Faint pink-grey belly tissue"
)

skin_color = blend(
    skin_color,
    (0.311, 0.376, 0.390, 1.0),
    mul(grey_mask, 0.213),
    "Diffuse abdominal staining"
)

crease_warp = noise(
    vector(mul(X, 48.0), mul(Y, 38.0), mul(Z, 71.0)),
    1.0, 2.8, 0.56, 0.55,
    "Abdominal fold direction"
)

crease_coords = vector(
    add(mul(X, 49.0), mul(crease_warp, 2.00)),
    add(mul(Y, 122.0), mul(crease_warp, 1.40)),
    add(mul(Z, 61.0), mul(belly_cloud, 1.10))
)

crease_field = noise(
    crease_coords, 1.0, 2.0, 0.54, 0.66,
    "Interrupted abdominal creases"
)

crease = inverse(smooth(
    absolute(sub(crease_field, 0.458)), 0.020, 0.089
))

crease = mul(
    crease,
    mul(
        belly,
        mul(
            smooth(belly_cloud, 0.37, 0.62),
            inverse(smooth(Y, 0.292, 0.445))
        )
    )
)

skin_color = gain(
    skin_color,
    sub(1.0, mul(crease, 0.073))
)


# --------------------------------------------------------------------------
# Lateral line and soft cheek integration
# --------------------------------------------------------------------------

arch_parameter = div(sub(Y, 0.187), 0.073)

arch = calc(
    'EXPONENT',
    mul(-1.0, mul(arch_parameter, arch_parameter))
)

line_center = add(0.0012, mul(0.0158, arch))
line_center = add(
    line_center, mul(sub(broad, 0.5), 0.0011)
)

line_distance = absolute(sub(Z, line_center))

line = inverse(smooth(line_distance, 0.00034, 0.00130))
line = mul(line, smooth(Y, 0.122, 0.155))
line = mul(line, inverse(smooth(Y, 0.520, 0.559)))
line = mul(line, add(0.66, mul(middle, 0.26)))

skin_color = blend(
    skin_color,
    (0.433, 0.505, 0.436, 1.0),
    mul(mul(line, smooth(middle, 0.30, 0.62)), 0.36),
    "Curved lateral line"
)

skin_color = gain(
    skin_color,
    add(0.867, mul(broad, 0.258))
)

cheek_color = blend(
    (0.237, 0.298, 0.279, 1.0),
    (0.421, 0.504, 0.470, 1.0),
    smooth(middle, 0.27, 0.75)
)

cheek_color = blend(
    cheek_color,
    skin_color,
    smooth(flank, -0.35, 0.58)
)

skin_color = blend(
    skin_color,
    cheek_color,
    mul(smooth(cheek, 0.01, 0.92), 0.245),
    "Continuous shallow cheek plate"
)

opercular_tint = mul(
    plate_mask,
    mul(smooth(Y, 0.085, 0.123), 0.32)
)

skin_color = blend(
    skin_color,
    cheek_color,
    opercular_tint,
    "Cool opercular reflection"
)

skin_color = gain(
    skin_color,
    sub(1.0, mul(mul(edge_tone, plate_mask), 0.26))
)


# --------------------------------------------------------------------------
# Fin pigmentation and organic root transition
# --------------------------------------------------------------------------

fin_variation = noise(
    vector(
        mul(X, 121.0),
        mul(Y, 67.0),
        mul(Z, 82.0)
    ),
    1.0, 2.8, 0.57, 0.32,
    "Grey-brown membrane pigmentation"
)

fin_cloud = noise(
    vector(
        add(mul(X, 67.0), 4.2),
        add(mul(Y, 38.0), 6.6),
        add(mul(Z, 51.0), 1.8)
    ),
    1.0, 3.1, 0.62, 0.61,
    "Uneven membrane thickness"
)

root_breakup = noise(
    vector(
        add(mul(X, 170.0), 7.45),
        add(mul(Y, 97.0), 2.13),
        add(mul(Z, 141.0), 4.64)
    ),
    1.0, 2.7, 0.60, 0.51,
    "Ragged skin-to-fin transition"
)

tail_family = inverse(smooth(
    absolute(sub(fin_family, 1.0)), 0.05, 0.40
))

paired_family = smooth(fin_family, 6.15, 6.85)

root_width = add(
    0.0103,
    add(mul(tail_family, 0.0020), mul(paired_family, 0.0074))
)

root_jitter = add(
    mul(sub(root_breakup, 0.5), 0.0102),
    mul(sub(fin_cloud, 0.5), 0.0058)
)

root_progress = add(
    root_distance,
    mul(
        root_jitter,
        smooth(root_distance, -0.0015, 0.0058)
    )
)

fin_blend = smooth(
    root_progress, 0.00030, root_width
)

fin_blend = mul(fin_blend, all_fins)

# Preserve the actual skin colour, roughness, metallic response and scale
# relief at the attachment. Both fin tissue regions use this same field.
fleshy_skin = mul(all_fins, inverse(fin_blend))

ray_noise = noise(
    vector(
        mul(ray_coordinate, 0.61),
        mul(fin_growth, 1.37),
        mul(fin_family, 2.83)
    ),
    1.0, 2.1, 0.59, 0.30,
    "Variable supporting ray calibre"
)

ray_bend = mul(
    sub(ray_noise, 0.5),
    add(0.11, mul(fin_growth, 0.26))
)

ray_axis = add(ray_coordinate, ray_bend)

ray_axis = add(
    ray_axis,
    mul(
        mul(sub(fin_variation, 0.5), 0.15),
        fin_growth
    )
)

ray_half_width = add(
    0.058,
    mul(ray_noise, 0.114)
)

ray_distance = absolute(sub(
    calc('FRACT', add(ray_axis, 0.5)), 0.5
))

principal_ray = inverse(smooth(
    ray_distance,
    mul(ray_half_width, 0.16),
    add(ray_half_width, 0.085)
))

# Fine secondary branches separate progressively near each free edge.
fork_start = add(0.46, mul(ray_noise, 0.26))

fork_weight = smooth(
    fin_growth, fork_start, 0.985
)

fork_spread = mul(
    fork_weight,
    add(0.135, mul(fin_cloud, 0.205))
)

fork_axis = sub(ray_axis, fork_spread)

fork_distance = absolute(sub(
    calc('FRACT', add(fork_axis, 0.5)), 0.5
))

fork_ray = inverse(smooth(
    fork_distance,
    mul(ray_half_width, 0.08),
    mul(ray_half_width, 0.92)
))

fork_ray = mul(
    fork_ray,
    mul(fork_weight, add(0.32, mul(ray_noise, 0.47)))
)

ray_strength = maximum(
    mul(principal_ray, inverse(mul(fork_weight, 0.21))),
    fork_ray
)

ray_strength = mul(
    ray_strength,
    add(0.46, mul(fin_variation, 0.49))
)

web = blend(
    (0.026, 0.028, 0.023, 1.0),
    (0.071, 0.075, 0.061, 1.0),
    smooth(fin_cloud, 0.22, 0.77),
    "Smoky translucent-looking membrane"
)

web = blend(
    web,
    (0.078, 0.073, 0.057, 1.0),
    mul(smooth(fin_variation, 0.39, 0.70), 0.29)
)

web = gain(
    web,
    add(0.865, mul(fin_variation, 0.244))
)

fin_color = blend(
    web,
    (0.109, 0.113, 0.091, 1.0),
    mul(ray_strength, 0.334),
    "Fine low-contrast forked rays"
)

margin_distance = minimum(
    fin_margin,
    mul(inverse(fin_growth), 5.6)
)

margin_width = add(
    0.16,
    mul(fin_variation, 0.41)
)

dark_margin = inverse(smooth(
    margin_distance, 0.025, margin_width
))

dark_margin = mul(
    dark_margin,
    mul(
        smooth(fin_growth, 0.11, 0.57),
        add(0.28, mul(fin_cloud, 0.55))
    )
)

fin_color = blend(
    fin_color,
    (0.013, 0.015, 0.012, 1.0),
    mul(dark_margin, 0.55),
    "Uneven darker fin margins"
)

fin_color = gain(
    fin_color,
    add(0.94, mul(fin_cloud, 0.12))
)


# --------------------------------------------------------------------------
# Large, dark pear-shaped pupil and restrained silver-brass iris
# --------------------------------------------------------------------------

eye_y = sub(Y, EYE_Y)
eye_z = sub(Z, EYE_Z)

eye_radius = calc(
    'SQRT',
    add(mul(eye_y, eye_y), mul(eye_z, eye_z))
)

safe_radius = maximum(eye_radius, 0.00009)
eye_r = div(eye_radius, 0.0140)

eye_direction_y = div(eye_y, safe_radius)
eye_direction_z = div(eye_z, safe_radius)

toward_snout = smooth(
    mul(eye_direction_y, -1.0), 0.025, 0.995
)

# The anterior end extends slightly towards the snout and narrows gently.
pupil_y = div(
    add(eye_y, 0.00018),
    add(0.00843, mul(toward_snout, 0.00062))
)

pupil_z = div(
    add(eye_z, 0.00012),
    sub(0.00862, mul(toward_snout, 0.00080))
)

pupil_distance = calc(
    'SQRT',
    add(mul(pupil_y, pupil_y), mul(pupil_z, pupil_z))
)

pupil = inverse(smooth(pupil_distance, 0.973, 1.045))

iris_coords = vector(
    mul(eye_direction_y, 8.6),
    mul(eye_direction_z, 8.6),
    add(mul(X, 37.0), mul(eye_r, 1.85))
)

iris_fibres = noise(
    iris_coords, 1.0, 2.5, 0.58, 0.42,
    "Subtle radial iris fibres"
)

iris_clouds = noise(
    vector(
        add(mul(X, 128.0), 4.71),
        mul(eye_y, 265.0),
        mul(eye_z, 265.0)
    ),
    1.0, 2.7, 0.62, 0.47,
    "Mottled silver-brass iris"
)

iris = ramp(eye_r, [
    (0.000, (0.013, 0.015, 0.012)),
    (0.560, (0.021, 0.024, 0.021)),
    (0.615, (0.048, 0.050, 0.039)),
    (0.665, (0.105, 0.108, 0.091)),
    (0.735, (0.163, 0.170, 0.148)),
    (0.810, (0.116, 0.125, 0.111)),
    (0.875, (0.066, 0.073, 0.062)),
    (0.935, (0.022, 0.026, 0.022)),
    (1.000, (0.007, 0.009, 0.008)),
], "Dark silver-grey iris and outer limbus")

brass_mask = mul(
    smooth(iris_clouds, 0.405, 0.675),
    inverse(smooth(eye_r, 0.805, 0.954))
)

iris = blend(
    iris,
    (0.145, 0.117, 0.066, 1.0),
    mul(brass_mask, 0.285),
    "Faint brassy cast"
)

iris = gain(
    iris,
    add(
        0.72,
        add(mul(iris_fibres, 0.32), mul(iris_clouds, 0.23))
    )
)

iris_shadow = mul(
    smooth(eye_z, -0.0023, 0.0133), 0.57
)

iris = gain(iris, inverse(iris_shadow))

pupil_color = blend(
    (0.00038, 0.00054, 0.00063, 1.0),
    (0.00110, 0.00146, 0.00151, 1.0),
    smooth(pupil_distance, 0.27, 1.00)
)

eye_color = blend(
    iris, pupil_color, pupil,
    "Deep enlarged anteriorly tapered pupil"
)

iris_band = mul(
    inverse(pupil),
    inverse(smooth(eye_r, 0.88, 0.99))
)

rim_color = blend(
    (0.020, 0.024, 0.017, 1.0),
    (0.067, 0.077, 0.053, 1.0),
    smooth(broad, 0.22, 0.71),
    "Thin dark orbital skin"
)

rim_color = gain(
    rim_color,
    sub(1.0, mul(edge_tone, 0.31))
)


# --------------------------------------------------------------------------
# Mouth, lips and gill recess
# --------------------------------------------------------------------------

lip_color = blend(
    (0.108, 0.083, 0.065, 1.0),
    (0.239, 0.198, 0.155, 1.0),
    smooth(middle, 0.22, 0.76)
)

lip_color = blend(
    lip_color, skin_color,
    mul(smooth(Y, 0.031, 0.064), 0.47)
)

mouth_color = blend(
    (0.034, 0.019, 0.022, 1.0),
    (0.108, 0.069, 0.071, 1.0),
    smooth(middle, 0.27, 0.74)
)

mouth_color = gain(
    mouth_color,
    sub(1.0, mul(smooth(Y, 0.011, 0.068), 0.48))
)

tongue_color = blend(
    (0.104, 0.068, 0.065, 1.0),
    (0.195, 0.133, 0.123, 1.0),
    smooth(middle, 0.26, 0.72)
)

color = blend(
    skin_color, fin_color, fin_blend,
    "Skin carried into fleshy fin roots"
)

for mask, target, label in (
    (mouth_mask, mouth_color, "Dark pink-grey mouth"),
    (tongue_mask, tongue_color, "Small tongue"),
    (teeth_mask, (0.431, 0.388, 0.299, 1.0), "Internal teeth"),
    (lip_mask, lip_color, "Lip tissue"),
    (rim_mask, rim_color, "Soft orbital rim"),
    (gill_mask, (0.018, 0.013, 0.012, 1.0), "Gill recess"),
    (nose_mask, (0.008, 0.011, 0.008, 1.0), "Nasal recess"),
    (eye_mask, eye_color, "Wet corneal surface"),
):
    color = blend(color, target, mask, label)


# --------------------------------------------------------------------------
# Restrained silver reflectivity
# --------------------------------------------------------------------------

silver = mul(
    smooth(flank, -0.97, -0.34),
    inverse(smooth(flank, 0.065, 0.57))
)

skin_response = maximum(skin_mask, fleshy_skin)

metallic = mul(mul(silver, 0.114), skin_response)
metallic = add(metallic, mul(plate_mask, 0.018))
metallic = add(
    metallic,
    mul(mul(eye_mask, iris_band), 0.029)
)


# --------------------------------------------------------------------------
# Wet streaks, interrupted highlights and dull rubbed patches
# --------------------------------------------------------------------------

slime = noise(
    vector(mul(X, 97.0), mul(Y, 37.0), mul(Z, 85.0)),
    1.0, 3.7, 0.62, 0.56,
    "Uneven wet slime film"
)

water = noise(
    vector(mul(X, 186.0), mul(Y, 93.0), mul(Z, 162.0)),
    1.0, 2.3, 0.57, 0.42,
    "Fine water film"
)

streak_warp = noise(
    vector(
        add(mul(X, 48.0), 1.72),
        mul(Y, 21.0),
        add(mul(Z, 54.0), 6.82)
    ),
    1.0, 3.1, 0.61, 0.54,
    "Wet streak meander"
)

streak_coords = vector(
    add(mul(X, 151.0), mul(streak_warp, 1.7)),
    add(mul(Y, 21.0), mul(broad, 0.92)),
    add(mul(Z, 169.0), mul(streak_warp, 2.60))
)

streak_noise = noise(
    streak_coords, 1.0, 2.8, 0.57, 0.59,
    "Irregular longitudinal wet streaks"
)

streaks = mul(
    smooth(streak_noise, 0.475, 0.665),
    smooth(slime, 0.245, 0.58)
)

rub = noise(
    vector(
        add(mul(X, 71.0), 4.95),
        add(mul(Y, 39.0), 1.21),
        add(mul(Z, 79.0), 6.37)
    ),
    1.0, 2.6, 0.62, 0.61,
    "Irregular rubbed areas"
)

dull_cloud = noise(
    vector(
        add(mul(X, 64.0), 2.23),
        add(mul(Y, 32.0), 8.13),
        add(mul(Z, 73.0), 4.57)
    ),
    1.0, 3.5, 0.61, 0.67,
    "Duller patches of disturbed slime"
)

dull = mul(
    smooth(dull_cloud, 0.485, 0.692),
    inverse(smooth(rub, 0.265, 0.565))
)

wetness = smooth(slime, 0.25, 0.71)

roughness = add(0.094, mul(wetness, 0.128))
roughness = add(
    roughness, mul(sub(water, 0.5), 0.075)
)

roughness = sub(roughness, mul(streaks, 0.093))
roughness = add(roughness, mul(dull, 0.136))
roughness = add(roughness, mul(crease, 0.026))

roughness = minimum(0.365, maximum(0.052, roughness))

fin_roughness = add(
    0.161,
    add(
        mul(fin_variation, 0.110),
        mul(sub(fin_cloud, 0.5), 0.068)
    )
)

fin_roughness = sub(
    fin_roughness,
    mul(ray_strength, 0.027)
)

roughness = lerp_value(
    roughness, fin_roughness, fin_blend
)

roughness = lerp_value(roughness, 0.148, rim_mask)
roughness = lerp_value(roughness, 0.124, lip_mask)
roughness = lerp_value(roughness, 0.151, mouth_mask)
roughness = lerp_value(roughness, 0.121, tongue_mask)
roughness = lerp_value(roughness, 0.209, teeth_mask)
roughness = lerp_value(roughness, 0.265, gill_mask)
roughness = lerp_value(roughness, 0.233, nose_mask)

roughness = lerp_value(
    roughness,
    add(0.037, mul(iris_clouds, 0.010)),
    eye_mask
)


# --------------------------------------------------------------------------
# Fine scale relief confined to the normal channel
# --------------------------------------------------------------------------

scale_coords = vector(
    mul(X, 291.0),
    mul(Y, 348.0),
    mul(Z, 417.0)
)

distort = noise_node(
    scale_coords, 0.19, 2.1, 0.59, 0.32,
    "Nonuniform scale distortion"
)

warp = vector_op(
    'MULTIPLY',
    distort.outputs["Color"],
    (0.82, 0.69, 0.76)
)

scale_coords = vector_op('ADD', scale_coords, warp)

scale_distance = edge_cells(
    scale_coords, 0.80,
    "Fine small body scales"
)

scale_centers = smooth(scale_distance, 0.014, 0.205)

scale_lip = mul(
    smooth(scale_distance, 0.012, 0.066),
    inverse(smooth(scale_distance, 0.066, 0.162))
)

scale_shape = add(
    mul(scale_centers, 0.69),
    mul(scale_lip, 0.31)
)

scale_presence = smooth(rub, 0.285, 0.458)

scale_presence = mul(
    scale_presence,
    add(0.57, mul(water, 0.69))
)

# Small scales continue across the flanks, back, belly and peduncle.
# The smooth snout, eye and gill plate carry much less relief.
scale_extent = add(
    0.115,
    mul(smooth(Y, 0.051, 0.151), 0.885)
)

scale_extent = mul(
    scale_extent,
    inverse(smooth(Y, 0.539, 0.578))
)

ordinary_scales = mul(
    maximum(body_mask, fleshy_skin),
    scale_extent
)

plate_scales = mul(plate_mask, 0.18)

scale_mask = mul(
    maximum(ordinary_scales, plate_scales),
    scale_presence
)

scale_mask = mul(
    scale_mask,
    sub(1.0, mul(belly, 0.24))
)

scale_relief = mul(
    mul(scale_shape, scale_mask), 0.72
)

wet_relief = add(
    mul(slime, 0.225),
    mul(water, 0.165)
)

wet_relief = add(wet_relief, mul(fine, 0.075))
wet_relief = add(wet_relief, mul(streaks, 0.087))

relief_mask = maximum(
    skin_mask,
    maximum(all_fins, rim_mask)
)

relief = add(
    scale_relief,
    mul(wet_relief, relief_mask)
)

relief = sub(
    relief,
    mul(mul(crease, skin_response), 0.185)
)

relief = add(
    relief,
    mul(mul(ray_strength, fin_blend), 0.083)
)

bump = node(
    "ShaderNodeBump",
    "Faint uneven scales, wet film and soft folds"
)

connect(bump.inputs["Strength"], 0.54)
connect(bump.inputs["Distance"], 0.000148)
connect(bump.inputs["Height"], relief)


# --------------------------------------------------------------------------
# The only surface shader
# --------------------------------------------------------------------------

shader = node(
    "ShaderNodeBsdfPrincipled",
    "Alaska pollock — wet organic surface"
)

shader.location = (3300, 300)

connect(shader.inputs["Base Color"], color)
connect(shader.inputs["Metallic"], metallic)
connect(shader.inputs["Roughness"], roughness)
connect(shader.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Opaque surface")
output.location = (3650, 300)

links.new(shader.outputs["BSDF"], output.inputs["Surface"])

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
