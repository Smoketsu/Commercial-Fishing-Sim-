import bpy
import bmesh
import mathutils
import math
import random

# Alaska pollock, Gadus chalcogrammus
# Dimensions in metres. The projecting lower jaw is the origin.
# Longitudinal deformation stations are spaced at 12.5 mm.
# The FACE attribute "detail" supplies relative texel-density weights
# for the downstream 1024-square atlas packer. UVs are intentionally absent.

random.seed(731942)

sin = math.sin
cos = math.cos
pi = math.pi
sqrt = math.sqrt
exp = math.exp
Vector = mathutils.Vector

BODY = 0
ORAL = 1
TONGUE = 2
TOOTH = 3
EYE = 4
EYELID = 5
GILL = 6
FIN = 7
NOSTRIL = 8
CHEEK = 9

bm = bmesh.new()

detail_layer = bm.faces.layers.float.new("detail")
tissue_layer = bm.faces.layers.float.new("tissue")
ray_layer = bm.verts.layers.float.new("ray")
flank_layer = bm.verts.layers.float.new("flank")

sharp_pairs = []
components = []
current_component = None


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def interpolate(table, x):
    if x <= table[0][0]:
        return table[0][1]
    if x >= table[-1][0]:
        return table[-1][1]
    for i in range(len(table) - 1):
        x0, a = table[i]
        x1, b = table[i + 1]
        if x <= x1:
            return lerp(a, b, (x - x0) / (x1 - x0))
    return table[-1][1]


def begin_component():
    global current_component
    current_component = []
    components.append(current_component)


def vert(x, y, z, ray=0.0, flank=None):
    v = bm.verts.new((x, y, z))
    v[ray_layer] = ray
    if flank is None:
        flank = z / max(0.009, body_height(y))
    v[flank_layer] = flank
    return v


def face(vs, tissue=BODY, detail=None):
    clean = []
    for v in vs:
        if not clean or clean[-1] != v:
            clean.append(v)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    if len(set(clean)) < 3:
        return None

    f = bm.faces.new(clean)
    f.smooth = True
    f[tissue_layer] = float(tissue)

    if detail is None:
        y = sum(v.co.y for v in clean) / len(clean)
        if tissue == EYE:
            detail = 3.40
        elif tissue in (EYELID, NOSTRIL, ORAL, TONGUE, TOOTH):
            detail = 2.85
        elif tissue in (GILL, CHEEK):
            detail = 2.15
        elif tissue == FIN:
            detail = 0.88
        else:
            detail = 1.0 + 1.35 * (1.0 - smoothstep(0.115, 0.175, y))

    f[detail_layer] = detail
    current_component.append(f)
    return f


def sharp(a, b):
    if a != b:
        sharp_pairs.append((a, b))


def bridge(a, b, tissue=BODY, closed=True, detail=None):
    assert len(a) == len(b)
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), tissue, detail)


def fan(ring, center, tissue=BODY, detail=None):
    for i in range(len(ring)):
        face((ring[i], ring[(i + 1) % len(ring)], center),
             tissue, detail)


def ring_sharp(ring):
    for a, b in zip(ring, ring[1:] + ring[:1]):
        sharp(a, b)


# --------------------------------------------------------------------------
# Body proportions and cross-section construction
# --------------------------------------------------------------------------

WIDTH = [
    (0.0000, 0.0010),
    (0.0030, 0.0060),
    (0.0100, 0.0101),
    (0.0220, 0.0136),
    (0.0370, 0.0168),
    (0.0520, 0.0194),
    (0.0640, 0.0217),
    (0.0730, 0.0234),
    (0.0820, 0.0249),
    (0.0920, 0.0264),
    (0.1040, 0.0280),
    (0.1125, 0.0292),
    (0.1250, 0.0308),
    (0.1375, 0.0322),
    (0.1500, 0.0332),
    (0.1625, 0.0341),
    (0.1750, 0.0347),
    (0.1875, 0.0350),
    (0.2000, 0.0350),
    (0.2125, 0.0348),
    (0.2375, 0.0341),
    (0.2625, 0.0330),
    (0.2875, 0.0314),
    (0.3125, 0.0296),
    (0.3375, 0.0275),
    (0.3625, 0.0250),
    (0.3875, 0.0222),
    (0.4125, 0.0192),
    (0.4375, 0.0160),
    (0.4625, 0.0131),
    (0.4875, 0.0102),
    (0.5000, 0.0089),
    (0.5125, 0.0078),
    (0.5250, 0.0068),
    (0.5375, 0.0057),
    (0.5500, 0.0028),
    (0.5625, 0.0001),
    (0.6000, 0.0001),
]

HEIGHT = [
    (0.0000, 0.0030),
    (0.0060, 0.0100),
    (0.0140, 0.0150),
    (0.0240, 0.0200),
    (0.0380, 0.0260),
    (0.0520, 0.0310),
    (0.0640, 0.0350),
    (0.0730, 0.0376),
    (0.0820, 0.0400),
    (0.0920, 0.0425),
    (0.1040, 0.0450),
    (0.1125, 0.0468),
    (0.1250, 0.0490),
    (0.1375, 0.0510),
    (0.1500, 0.0527),
    (0.1625, 0.0540),
    (0.1750, 0.0550),
    (0.1875, 0.0557),
    (0.2000, 0.0560),
    (0.2125, 0.0560),
    (0.2250, 0.0558),
    (0.2375, 0.0554),
    (0.2625, 0.0540),
    (0.2875, 0.0519),
    (0.3125, 0.0493),
    (0.3375, 0.0462),
    (0.3625, 0.0425),
    (0.3875, 0.0388),
    (0.4125, 0.0349),
    (0.4375, 0.0304),
    (0.4625, 0.0258),
    (0.4875, 0.0210),
    (0.5000, 0.0185),
    (0.5125, 0.0162),
    (0.5250, 0.0142),
    (0.5375, 0.0123),
    (0.5500, 0.0090),
    (0.5625, 0.0030),
    (0.6000, 0.0030),
]


def body_width(y):
    return interpolate(WIDTH, y)


def body_height(y):
    return interpolate(HEIGHT, y)


def jaw_seam(y):
    return -0.0140 * (1.0 - smoothstep(0.064, 0.119, y))


def body_section(y):
    w = body_width(y)
    h = body_height(y)
    seam = jaw_seam(y)
    sculpt = 1.0 - smoothstep(0.064, 0.125, y)
    trunk = smoothstep(0.105, 0.165, y)
    trunk *= 1.0 - smoothstep(0.420, 0.530, y)

    upper = []
    lower = []

    for i in range(9):
        a = pi * i / 8.0
        c = cos(a)
        s = sin(a)
        # A modestly compressed back and a fuller ventral shoulder.
        xu = w * c * (1.0 + 0.155 * sculpt * s - 0.045 * trunk * s)
        xl = w * c * (1.0 - 0.075 * sculpt * s + 0.048 * trunk * s)
        zu = seam + (h - seam) * s
        zl = seam - (h + seam) * s
        if i == 4:
            xu = xl = 0.0
        upper.append((xu, zu))
        lower.append((xl, zl))

    return upper, lower


HEAD_STATIONS = [
    0.0640, 0.0730, 0.0820, 0.0920, 0.1040,
    0.1125, 0.1250, 0.1375, 0.1500
]
TRUNK_STATIONS = [0.1500 + 0.0125 * i for i in range(1, 33)]
BODY_STATIONS = HEAD_STATIONS + TRUNK_STATIONS


def section_surface(y, z):
    upper, lower = body_section(y)
    profile = list(reversed(lower[:5])) + upper[1:5]
    for i in range(len(profile) - 1):
        x0, z0 = profile[i]
        x1, z1 = profile[i + 1]
        if z0 <= z <= z1 and z1 > z0:
            return max(0.0, lerp(x0, x1, (z - z0) / (z1 - z0)))
    return 0.0


def skin_x(y, z):
    if y < 0.064:
        return front_skin_x(y, z)
    for i in range(len(BODY_STATIONS) - 1):
        a = BODY_STATIONS[i]
        b = BODY_STATIONS[i + 1]
        if a <= y <= b:
            xa = section_surface(a, z)
            xb = section_surface(b, z)
            return lerp(xa, xb, (y - a) / (b - a))
    return section_surface(y, z)


# The two anterior lofts join at the mouth corner. Their inner surfaces
# continue back to a recessed throat, leaving a genuinely open mouth.

UPPER_JAW = [
    # y, half width, lip z, crown z, inside arch height
    (0.0058, 0.0032,  0.0081, 0.0108, 0.0009),
    (0.0085, 0.0072,  0.0072, 0.0130, 0.0020),
    (0.0140, 0.0106,  0.0058, 0.0160, 0.0030),
    (0.0240, 0.0139,  0.0024, 0.0208, 0.0045),
    (0.0380, 0.0170, -0.0030, 0.0262, 0.0060),
    (0.0520, 0.0194, -0.0090, 0.0310, 0.0078),
]

LOWER_JAW = [
    (0.0007, 0.0031,  0.0007, -0.0017, 0.0008),
    (0.0030, 0.0063,  0.0009, -0.0045, 0.0015),
    (0.0100, 0.0100,  0.0001, -0.0088, 0.0025),
    (0.0220, 0.0137, -0.0024, -0.0145, 0.0038),
    (0.0370, 0.0169, -0.0065, -0.0217, 0.0052),
    (0.0520, 0.0194, -0.0110, -0.0286, 0.0065),
]


def jaw_outer_points(row, upper):
    y, w, lip, crown, depth = row
    result = []
    s_factor = smoothstep(0.010, 0.064, y)
    for i in range(9):
        a = i * pi / 8.0
        s = sin(a)
        x = w * cos(a) * (
            1.0 + (0.155 if upper else -0.075) * s_factor * s
        )
        z = lerp(lip, crown, s)
        result.append((x, z))
    return result


def front_skin_x(y, z):
    rows = UPPER_JAW + [(0.064, 0.0217, -0.014, 0.035, 0.009)]
    values = []
    for row in rows:
        pts = jaw_outer_points(row, True)[:5]
        xx = 0.0
        if z <= pts[0][1]:
            xx = pts[0][0]
        else:
            for i in range(4):
                x0, z0 = pts[i]
                x1, z1 = pts[i + 1]
                if z0 <= z <= z1:
                    xx = lerp(x0, x1, (z - z0) / (z1 - z0))
                    break
        values.append((row[0], xx))
    return interpolate(values, y)


def jaw_ring(row, upper):
    y, w, lip, crown, depth = row
    sign = 1.0 if upper else -1.0
    outer = [vert(x, y, z) for x, z in jaw_outer_points(row, upper)]
    inner = []
    for i in range(7):
        a = pi * i / 6.0
        x = 0.885 * w * cos(a)
        z = lip + sign * (0.00045 + depth * sin(a))
        inner.append(vert(x, y, z))
    return outer, inner


def join_jaw_sections(a, b):
    ao, ai = a
    bo, bi = b
    bridge(ao, bo, BODY, False)
    bridge(ai, bi, ORAL, False)
    face((ao[0], ai[0], bi[0], bo[0]), EYELID, 2.6)
    face((ao[-1], ai[-1], bi[-1], bo[-1]), EYELID, 2.6)
    sharp(ai[0], bi[0])
    sharp(ai[-1], bi[-1])


begin_component()

outer_body = []
body_halves = []

for y in BODY_STATIONS:
    upper, lower = body_section(y)
    u = [vert(x, y, z) for x, z in upper]
    l = [u[0]] + [vert(x, y, z) for x, z in lower[1:-1]] + [u[-1]]
    body_halves.append((u, l))
    outer_body.append(u + list(reversed(l[1:-1])))

for a, b in zip(outer_body, outer_body[1:]):
    bridge(a, b)

tail_body_end = vert(0.0, 0.5625, 0.0)
fan(outer_body[-1], tail_body_end)

upper_outer, lower_outer = body_halves[0]
inner_upper = []
for i in range(7):
    a = pi * i / 6.0
    inner_upper.append(vert(0.0191 * cos(a), 0.064,
                            -0.014 + 0.0095 * sin(a)))

inner_lower = [inner_upper[0]]
for i in range(1, 6):
    a = pi * i / 6.0
    inner_lower.append(vert(0.0191 * cos(a), 0.064,
                            -0.014 - 0.0079 * sin(a)))
inner_lower.append(inner_upper[-1])

throat_ring = inner_upper + list(reversed(inner_lower[1:-1]))
fan(throat_ring, vert(0.0, 0.0680, -0.0125), ORAL)

for upper, rows, end_section in (
    (True, UPPER_JAW, (upper_outer, inner_upper)),
    (False, LOWER_JAW, (lower_outer, inner_lower)),
):
    sections = [jaw_ring(row, upper) for row in rows]
    sections.append(end_section)
    for a, b in zip(sections, sections[1:]):
        join_jaw_sections(a, b)

    outer, inside = sections[0]
    p = vert(0.0, 0.0050, 0.0090) if upper else vert(0.0, 0.0, 0.0)
    for i in range(8):
        face((outer[i], outer[i + 1], p), BODY, 2.8)
    for i in range(6):
        face((inside[i], inside[i + 1], p), ORAL)
    face((outer[0], inside[0], p), EYELID)
    face((outer[-1], inside[-1], p), EYELID)


# --------------------------------------------------------------------------
# Tongue and minute inward-facing teeth
# --------------------------------------------------------------------------

begin_component()
tongue_rows = [
    (0.0130, 0.0037, -0.0036, 0.00125),
    (0.0220, 0.0071, -0.0052, 0.00190),
    (0.0350, 0.0090, -0.0091, 0.00225),
    (0.0480, 0.0095, -0.0140, 0.00260),
]

tongue_loops = []
for y, w, z, h in tongue_rows:
    loop = []
    for i in range(8):
        a = 2.0 * pi * i / 8.0
        loop.append(vert(w * cos(a), y, z + h * sin(a)))
    tongue_loops.append(loop)

for a, b in zip(tongue_loops, tongue_loops[1:]):
    bridge(a, b, TONGUE)

fan(tongue_loops[0], vert(0.0, 0.0101, -0.0029), TONGUE)
fan(tongue_loops[-1], vert(0.0, 0.0550, -0.0165), TONGUE)

for side in (-1.0, 1.0):
    for y in (0.0135, 0.0195, 0.0268, 0.0342, 0.0420):
        begin_component()
        y += random.uniform(-0.00065, 0.00065)
        width = interpolate([(r[0], r[1]) for r in UPPER_JAW], y)
        lip = interpolate([(r[0], r[2]) for r in UPPER_JAW], y)
        arch = interpolate([(r[0], r[4]) for r in UPPER_JAW], y)
        x = side * width * 0.744
        z = lip + 0.0004 + arch * 0.53
        radius = random.uniform(0.00032, 0.00048)
        base = []
        for i in range(4):
            a = 2.0 * pi * i / 4.0
            base.append(vert(x + radius * cos(a),
                             y + radius * sin(a), z + 0.00025))
        root = vert(x, y, z + 0.00065)
        tip = vert(x - side * 0.00030, y + 0.00042,
                   z - random.uniform(0.00105, 0.00155))
        fan(base, root, TOOTH)
        fan(base, tip, TOOTH)


# --------------------------------------------------------------------------
# Domed eyes with a fleshy socket and a continuous corneal surface
# --------------------------------------------------------------------------

EYE_Y = 0.0680
EYE_Z = 0.0121

for side in (-1.0, 1.0):
    begin_component()
    rings = []

    # Radius and elevation relative to the actual polygonal head surface.
    profiles = [
        (0.01570, -0.00165),
        (0.01490,  0.00072),
        (0.01405,  0.00148),
        (0.01337,  0.00080),
        (0.01165,  0.00273),
        (0.00710,  0.00477),
    ]

    for k, (radius, lift) in enumerate(profiles):
        ring = []
        for i in range(20):
            a = 2.0 * pi * i / 20.0
            y = EYE_Y + radius * cos(a)
            z = EYE_Z + radius * sin(a)

            # The upper eyelid has a little extra flesh.
            adjustment = 0.00028 * max(0.0, sin(a)) if k in (1, 2) else 0.0
            x = skin_x(y, z) + lift + adjustment
            ring.append(vert(side * x, y, z))
        rings.append(ring)

    for i in range(len(rings) - 1):
        bridge(rings[i], rings[i + 1], EYELID if i < 3 else EYE)

    front = vert(side * (skin_x(EYE_Y, EYE_Z) + 0.00565),
                 EYE_Y, EYE_Z)
    back = vert(side * (skin_x(EYE_Y, EYE_Z) - 0.0045),
                EYE_Y, EYE_Z)
    fan(rings[-1], front, EYE)
    fan(rings[0], back, EYELID)
    ring_sharp(rings[3])


# --------------------------------------------------------------------------
# Operculum, preopercular cheek and nasal openings
# --------------------------------------------------------------------------

GILL_OUTLINE = [
    (0.0820,  0.0060),
    (0.0860,  0.0195),
    (0.0990,  0.0280),
    (0.1155,  0.0318),
    (0.1305,  0.0287),
    (0.1416,  0.0200),
    (0.1470,  0.0070),
    (0.1480, -0.0065),
    (0.1440, -0.0200),
    (0.1350, -0.0315),
    (0.1200, -0.0360),
    (0.1020, -0.0305),
    (0.0890, -0.0200),
    (0.0830, -0.0080),
]

CHEEK_OUTLINE = [
    (0.0478, -0.0035),
    (0.0550, -0.0063),
    (0.0700, -0.0058),
    (0.0835,  0.0005),
    (0.0930, -0.0040),
    (0.1040, -0.0170),
    (0.1050, -0.0250),
    (0.0920, -0.0290),
    (0.0740, -0.0230),
    (0.0600, -0.0140),
]


def operculum(side):
    begin_component()
    cy, cz = 0.1150, -0.0030
    rings = []

    for k in range(4):
        ring = []
        for y0, z0 in GILL_OUTLINE:
            rear = smoothstep(0.111, 0.144, y0)
            lower = smoothstep(0.013, 0.033, -z0)
            raised = rear * (1.0 - 0.30 * lower)
            if k == 0:
                y = y0 - 0.0052 * raised
                z = lerp(z0, cz, 0.070)
                lift = -0.00175
            elif k == 1:
                y = y0 - 0.00035 * raised
                z = z0
                lift = -0.00058 + 0.00270 * raised
            elif k == 2:
                y = lerp(y0, cy, 0.036)
                z = lerp(z0, cz, 0.042)
                lift = 0.00018 + 0.00292 * raised
            else:
                y = lerp(y0, cy, 0.38)
                z = lerp(z0, cz, 0.38)
                lift = 0.00105 + 0.00155 * raised

            ring.append(vert(side * (skin_x(y, z) + lift), y, z))
        rings.append(ring)

    bridge(rings[0], rings[1], GILL)
    bridge(rings[1], rings[2], CHEEK)
    bridge(rings[2], rings[3], CHEEK)
    fan(rings[3], vert(side * (skin_x(cy, cz) + 0.00185), cy, cz), CHEEK)
    fan(rings[0], vert(side * (skin_x(cy, cz) - 0.0040), cy, cz), GILL)
    ring_sharp(rings[1])


def cheek_plate(side):
    begin_component()
    cy, cz = 0.0790, -0.0140
    rings = []

    for k, (scale, lift) in enumerate((
        (1.00, -0.00105),
        (0.94,  0.00082),
        (0.61,  0.00130),
    )):
        ring = []
        for y0, z0 in CHEEK_OUTLINE:
            y = lerp(cy, y0, scale)
            z = lerp(cz, z0, scale)
            x = skin_x(y, z)
            ring.append(vert(side * (x + lift), y, z))
        rings.append(ring)

    bridge(rings[0], rings[1], CHEEK)
    bridge(rings[1], rings[2], CHEEK)
    fan(rings[-1], vert(side * (skin_x(cy, cz) + 0.00145), cy, cz), CHEEK)
    fan(rings[0], vert(side * (skin_x(cy, cz) - 0.0020), cy, cz), CHEEK)


def nasal_valve(side):
    begin_component()
    cy, cz = 0.0370, 0.0110
    rings = []
    for scale, offset in (
        (1.00, -0.00060),
        (0.87,  0.00075),
        (0.57,  0.00057),
    ):
        ring = []
        for i in range(8):
            a = 2.0 * pi * i / 8.0
            dy = 0.00320 * scale * cos(a)
            dz = 0.00173 * scale * sin(a)
            y = cy + dy
            z = cz + dz + 0.23 * dy
            x = skin_x(y, z) + offset
            ring.append(vert(side * x, y, z))
        rings.append(ring)

    bridge(rings[0], rings[1], BODY)
    bridge(rings[1], rings[2], EYELID)
    fan(rings[2], vert(side * (skin_x(cy, cz) + 0.00009), cy, cz), NOSTRIL)
    fan(rings[0], vert(side * (skin_x(cy, cz) - 0.0014), cy, cz), BODY)


for side in (-1.0, 1.0):
    operculum(side)
    cheek_plate(side)
    nasal_valve(side)


# --------------------------------------------------------------------------
# Median soft fins
#
# Every column is a sealed five-point section. Alternating elevations form
# actual ray ridges, with recessed valleys and a scalloped shared knife edge.
# The main ray stations register with the body's 12.5 mm deformation grid.
# --------------------------------------------------------------------------

STEP = 0.0125


def fin_envelope(points, t):
    return interpolate(points, t)


def median_fin(start, intervals, subdivisions, sign, envelope, thickness,
               phase, sweep=2.0):
    begin_component()
    n_rays = intervals * subdivisions
    n_columns = 2 * n_rays + 1
    columns = []

    ray_heights = []
    for i in range(n_rays + 1):
        t = i / n_rays
        h = fin_envelope(envelope, t)
        h *= random.uniform(0.962, 1.035)
        ray_heights.append(h)

    for j in range(n_columns):
        t = j / (n_columns - 1)
        y0 = start + STEP * intervals * t
        ym = y0 + STEP * sweep * 0.5
        yt = y0 + STEP * sweep
        is_ray = (j % 2 == 0)

        if is_ray:
            h = ray_heights[j // 2]
            ray = random.uniform(0.82, 1.0)
        else:
            h = 0.5 * (ray_heights[j // 2] + ray_heights[j // 2 + 1])
            h -= min(0.00165, h * random.uniform(0.050, 0.104))
            ray = random.uniform(0.015, 0.13)

        # Slightly variable camber, without bending the fish's centreline.
        wave = sin(phase + t * pi * 1.65)
        lean = (0.00125 * wave + 0.00040 * sin(phase + 5.1 * t))
        lean *= 0.60 + 0.40 * sin(pi * t)
        edge_factor = 0.58 + 0.42 * sin(pi * t) ** 0.6
        root_half = thickness * edge_factor * (0.92 + ray * 0.08)
        mid_half = (0.00036 + 0.00046 * ray) * edge_factor
        root_z = sign * (body_height(y0) - 0.00315)
        mid_z = sign * (body_height(ym) + 0.53 * h)
        tip_z = sign * (body_height(yt) + h)

        # Moderate web bowing between the stiffer fin rays.
        mid_x = lean * 0.37 + (1.0 - ray) * 0.00014 * sin(phase + t * 4.0)
        tip_x = lean + (1.0 - ray) * 0.00015

        col = [
            vert(-root_half, y0, root_z, 0.36 + 0.24 * ray),
            vert(-mid_half + mid_x, ym, mid_z, ray),
            vert(tip_x, yt, tip_z, ray),
            vert(mid_half + mid_x, ym, mid_z, ray),
            vert(root_half, y0, root_z, 0.36 + 0.24 * ray),
        ]
        columns.append(col)

    for a, b in zip(columns, columns[1:]):
        bridge(a, b, FIN)
        sharp(a[2], b[2])
        sharp(a[0], b[0])
        sharp(a[4], b[4])

    for col in (columns[0], columns[-1]):
        face((col[0], col[1], col[2]), FIN)
        face((col[0], col[2], col[4]), FIN)
        face((col[2], col[3], col[4]), FIN)
        ring_sharp(col)


# Three distinct dorsal fins. The second has the longest attachment.
median_fin(
    0.1500, 4, 3, 1.0,
    [(0.00, 0.0250), (0.14, 0.0350), (0.30, 0.0330),
     (0.55, 0.0245), (0.79, 0.0140), (1.00, 0.0045)],
    0.00265, 0.68
)

median_fin(
    0.2375, 8, 2, 1.0,
    [(0.00, 0.0170), (0.12, 0.0253), (0.30, 0.0262),
     (0.54, 0.0235), (0.78, 0.0170), (1.00, 0.0055)],
    0.00245, 2.19
)

median_fin(
    0.3875, 6, 3, 1.0,
    [(0.00, 0.0130), (0.16, 0.0220), (0.42, 0.0245),
     (0.67, 0.0223), (0.87, 0.0165), (1.00, 0.0070)],
    0.00205, 4.15
)

# The anterior anal fin begins well ahead of the second dorsal fin.
median_fin(
    0.2125, 10, 2, -1.0,
    [(0.00, 0.0132), (0.12, 0.0205), (0.31, 0.0213),
     (0.58, 0.0178), (0.82, 0.0125), (1.00, 0.0040)],
    0.00240, 1.41
)

median_fin(
    0.3750, 7, 2, -1.0,
    [(0.00, 0.0105), (0.19, 0.0180), (0.43, 0.0215),
     (0.70, 0.0196), (0.88, 0.0148), (1.00, 0.0060)],
    0.00195, 5.32
)


# --------------------------------------------------------------------------
# Double-sided tapered ribbon surfaces for paired fins and caudal fin
# --------------------------------------------------------------------------

def ribbon_section(sample_count, coordinate):
    # Only the two margins are shared. The interior has actual thickness.
    a = []
    b = []
    for j in range(sample_count):
        t = j / (sample_count - 1)
        ray = 1.0 if j % 2 == 0 else 0.03
        p, q = coordinate(t, ray, j)
        va = vert(*p, ray=ray)
        vb = va if j == 0 or j == sample_count - 1 else vert(*q, ray=ray)
        a.append(va)
        b.append(vb)
    return a, b


def join_ribbon(a, b):
    bridge(a[0], b[0], FIN, False)
    bridge(a[1], b[1], FIN, False)
    sharp(a[0][0], b[0][0])
    sharp(a[0][-1], b[0][-1])


def close_ribbon_root(section):
    a, b = section
    for i in range(len(a) - 1):
        face((a[i], a[i + 1], b[i + 1], b[i]), FIN)
    for edge in (a, b):
        for x, y in zip(edge, edge[1:]):
            sharp(x, y)


def close_ribbon_tip(section, tips):
    n = len(tips)
    for strip in section:
        for j in range(n - 1):
            # Explicit corner diagonals keep the shared leading and trailing
            # margins manifold even where the two surfaces meet.
            if j == 0:
                face((strip[j], strip[j + 1], tips[j]), FIN)
                face((strip[j + 1], tips[j + 1], tips[j]), FIN)
            elif j == n - 2:
                face((strip[j], strip[j + 1], tips[j + 1]), FIN)
                face((strip[j], tips[j + 1], tips[j]), FIN)
            else:
                face((strip[j], strip[j + 1], tips[j + 1], tips[j]), FIN)

    for a, b in zip(tips, tips[1:]):
        sharp(a, b)
    sharp(section[0][0], tips[0])
    sharp(section[0][-1], tips[-1])


def pectoral_fin(side):
    begin_component()
    sections = []

    # Long, swept lanceolate pectorals, extending beyond the first anal root.
    rows = [
        (0.1375, -0.0095, 0.0063, -0.0024, 0.00110),
        (0.1500, -0.0087, 0.0100,  0.0014, 0.00190),
        (0.1625, -0.0078, 0.0116,  0.0037, 0.00155),
        (0.1750, -0.0054, 0.0119,  0.0051, 0.00120),
        (0.1875, -0.0027, 0.0110,  0.0059, 0.00097),
        (0.2000,  0.0004, 0.0092,  0.0060, 0.00081),
        (0.2125,  0.0035, 0.0068,  0.0056, 0.00060),
        (0.2250,  0.0060, 0.0040,  0.0046, 0.00045),
    ]
    phase = random.uniform(0.0, 2.0 * pi)

    for k, (y, cz, half, lift, thick) in enumerate(rows):
        def section_point(t, ray, j):
            q = 1.0 - 2.0 * t
            z = cz + q * half
            arch = sin(pi * t)
            fold = 0.00065 * arch * sin(phase + k * 0.46)
            x = skin_x(y, z) + lift + 0.0012 * arch + fold
            d = thick * arch ** 0.66 * (0.59 + 0.41 * ray)
            return ((side * (x + d), y, z), (side * (x - d), y, z))

        sections.append(ribbon_section(9, section_point))

    close_ribbon_root(sections[0])
    for a, b in zip(sections, sections[1:]):
        join_ribbon(a, b)

    tips = []
    for j in range(9):
        t = j / 8.0
        ray = 1.0 if j % 2 == 0 else 0.035
        y = 0.2375 - 0.0100 * t ** 1.28
        if j % 2:
            y -= random.uniform(0.00048, 0.00094)
        z = 0.0092 - t * 0.0050 + 0.00043 * sin(pi * t)
        x = skin_x(y, z) + 0.0039 + 0.0007 * sin(pi * t)
        tips.append(vert(side * x, y, z, ray))
    close_ribbon_tip(sections[-1], tips)


def pelvic_fin(side):
    begin_component()
    sections = []
    rows = [
        (0.1125, 0.0110, -0.0410, 0.0031, 0.00110),
        (0.1250, 0.0130, -0.0460, 0.0050, 0.00130),
        (0.1375, 0.0151, -0.0502, 0.0057, 0.00108),
        (0.1500, 0.0165, -0.0534, 0.0050, 0.00085),
        (0.1625, 0.0177, -0.0553, 0.0039, 0.00068),
        (0.1750, 0.0181, -0.0564, 0.0025, 0.00048),
    ]

    for k, (y, cx, cz, half, thick) in enumerate(rows):
        def section_point(t, ray, j):
            q = 1.0 - 2.0 * t
            arch = sin(pi * t)
            x = cx + 0.79 * half * q + 0.0005 * arch
            z = cz + 0.61 * half * q + 0.00052 * arch
            d = thick * arch ** 0.65 * (0.60 + 0.40 * ray)
            return (
                (side * (x + 0.61 * d), y, z - 0.79 * d),
                (side * (x - 0.61 * d), y, z + 0.79 * d)
            )

        sections.append(ribbon_section(5, section_point))

    close_ribbon_root(sections[0])
    for a, b in zip(sections, sections[1:]):
        join_ribbon(a, b)

    tips = []
    for j in range(5):
        t = j / 4.0
        ray = 1.0 if j % 2 == 0 else 0.03
        y = 0.1875 - 0.0081 * t
        if j % 2:
            y -= 0.00075
        x = 0.0192 - 0.0025 * t
        z = -0.0561 - 0.0031 * t
        tips.append(vert(side * x, y, z, ray))
    close_ribbon_tip(sections[-1], tips)


for side in (-1.0, 1.0):
    pectoral_fin(side)
    pelvic_fin(side)


# --------------------------------------------------------------------------
# Caudal fin. A shallow emargination, with precisely 105 mm overall span.
# --------------------------------------------------------------------------

begin_component()

tail_sections = []
tail_rows = [
    # longitudinal station, half span, central half thickness
    (0.5250, 0.00980, 0.00445),
    (0.5375, 0.01450, 0.00428),
    (0.5500, 0.02350, 0.00275),
    (0.5625, 0.03360, 0.00179),
    (0.5750, 0.04310, 0.00114),
    (0.5875, 0.04955, 0.00078),
]

for row_index, (y, half, thick) in enumerate(tail_rows):
    u = row_index / (len(tail_rows) - 1)

    def tail_point(t, ray, j):
        q = 1.0 - 2.0 * t
        edge = sin(pi * t)
        z = half * q
        z += 0.00052 * u * sin(2.0 * pi * t) * edge
        x = u * (0.00065 * sin(3.9 * t + 0.52)
                 + 0.00024 * sin(8.3 * t)) * edge
        d = thick * edge ** 0.52 * (1.0 - u * 0.32 * (1.0 - ray))
        return ((x + d, y, z), (x - d, y, z))

    tail_sections.append(ribbon_section(33, tail_point))

close_ribbon_root(tail_sections[0])
for a, b in zip(tail_sections, tail_sections[1:]):
    join_ribbon(a, b)

tail_tips = []
for j in range(33):
    t = j / 32.0
    q = 1.0 - 2.0 * t
    ray = 1.0 if j % 2 == 0 else 0.03
    y = 0.6000 - 0.00525 * (1.0 - q * q)
    if j not in (0, 32):
        if j % 2:
            y -= random.uniform(0.00058, 0.00118)
        else:
            y -= random.uniform(0.00002, 0.00029)
    z = 0.0525 * q
    x = (0.00072 * sin(3.9 * t + 0.52)
         + 0.00034 * sin(8.3 * t)) * sin(pi * t)
    tail_tips.append(vert(x, y, z, ray))

close_ribbon_tip(tail_sections[-1], tail_tips)


# --------------------------------------------------------------------------
# Closed-surface orientation, sharp membrane margins and triangle budget
# --------------------------------------------------------------------------

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

for e in bm.edges:
    e.smooth = True

for a, b in sharp_pairs:
    e = bm.edges.get((a, b))
    if e is not None:
        e.smooth = False

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Verify each closed shell independently. This also handles mirrored anatomy.
for component in components:
    volume6 = 0.0
    reference = component[0].verts[0].co.copy()
    for f in component:
        vs = list(f.verts)
        p = vs[0].co - reference
        for i in range(1, len(vs) - 1):
            a = vs[i].co - reference
            b = vs[i + 1].co - reference
            volume6 += p.dot(a.cross(b))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

for e in bm.edges:
    assert len(e.link_faces) == 2, "Unexpected open or nonmanifold edge"

triangle_count = sum(len(f.verts) - 2 for f in bm.faces)
assert triangle_count <= 6000, "AlaskaPollock exceeds triangle budget"

mesh = bpy.data.meshes.new("AlaskaPollock")
bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("AlaskaPollock", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj["texture_resolution"] = 1024
obj["atlas_coverage_target"] = 0.60
obj["triangle_count"] = triangle_count
obj["longitudinal_station_spacing"] = STEP

mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 6000


# --------------------------------------------------------------------------
# One opaque, bakeable Principled surface
# --------------------------------------------------------------------------

mat = bpy.data.materials.new("AlaskaPollock_WetSkin")
mat.use_nodes = True
mat.diffuse_color = (0.237, 0.267, 0.217, 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_index = 0


def node(kind, label=""):
    global node_index
    n = nodes.new(kind)
    n.label = label
    n.location = (
        -3100.0 + 235.0 * (node_index // 15),
        1750.0 - 185.0 * (node_index % 15)
    )
    node_index += 1
    return n


def assign(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = value
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def math_node(operation, a, b=None, label=""):
    n = node("ShaderNodeMath", label)
    n.operation = operation
    assign(n.inputs[0], a)
    if b is not None:
        assign(n.inputs[1], b)
    return n.outputs[0]


def add(a, b):
    return math_node("ADD", a, b)


def sub(a, b):
    return math_node("SUBTRACT", a, b)


def mul(a, b):
    return math_node("MULTIPLY", a, b)


def div(a, b):
    return math_node("DIVIDE", a, b)


def absolute(a):
    return math_node("ABSOLUTE", a)


def maximum(a, b):
    return math_node("MAXIMUM", a, b)


def minimum(a, b):
    return math_node("MINIMUM", a, b)


def power(a, b):
    return math_node("POWER", a, b)


def saturate(a):
    return minimum(1.0, maximum(0.0, a))


def inverse(a):
    return sub(1.0, a)


def scalar_mix(a, b, factor):
    return add(a, mul(sub(b, a), factor))


def smooth(a, lo, hi):
    n = node("ShaderNodeMapRange")
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHERSTEP'
    n.clamp = True
    assign(n.inputs[0], a)
    assign(n.inputs[1], lo)
    assign(n.inputs[2], hi)
    assign(n.inputs[3], 0.0)
    assign(n.inputs[4], 1.0)
    return n.outputs[0]


def combine(x, y, z, label=""):
    n = node("ShaderNodeCombineXYZ", label)
    assign(n.inputs[0], x)
    assign(n.inputs[1], y)
    assign(n.inputs[2], z)
    return n.outputs[0]


def vector_math(operation, a, b=None):
    n = node("ShaderNodeVectorMath")
    n.operation = operation
    assign(n.inputs[0], a)
    if b is not None:
        assign(n.inputs[1], b)
    if operation in {"LENGTH", "DISTANCE", "DOT_PRODUCT"}:
        return n.outputs["Value"]
    return n.outputs["Vector"]


def attr(name):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Fac"]


def mix_color(a, b, factor, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    assign(n.inputs[0], factor)
    assign(n.inputs[1], a)
    assign(n.inputs[2], b)
    return n.outputs[0]


def color_gain(color, gain):
    n = node("ShaderNodeMixRGB")
    n.blend_type = 'MULTIPLY'
    n.inputs[0].default_value = 1.0
    assign(n.inputs[1], color)
    assign(n.inputs[2], gain)
    return n.outputs[0]


def color_ramp(value, points, label=""):
    n = node("ShaderNodeValToRGB", label)
    ramp = n.color_ramp
    ramp.interpolation = 'EASE'
    stops = sorted(points, key=lambda x: x[0])
    ramp.elements[0].position = stops[0][0]
    ramp.elements[0].color = (*stops[0][1], 1.0)
    ramp.elements[1].position = stops[-1][0]
    ramp.elements[1].color = (*stops[-1][1], 1.0)
    for position, rgb in stops[1:-1]:
        element = ramp.elements.new(position)
        element.color = (*rgb, 1.0)
    assign(n.inputs[0], value)
    return n.outputs["Color"]


def noise(coordinates, scale=1.0, detail=3.0, roughness=0.57,
          distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    assign(n.inputs["Vector"], coordinates)
    assign(n.inputs["Scale"], scale)
    assign(n.inputs["Detail"], detail)
    assign(n.inputs["Roughness"], roughness)
    if "Distortion" in n.inputs:
        assign(n.inputs["Distortion"], distortion)
    return n.outputs["Fac"]


def zone(number):
    n = node("ShaderNodeMath")
    n.operation = 'COMPARE'
    assign(n.inputs[0], tissue)
    n.inputs[1].default_value = float(number)
    n.inputs[2].default_value = 0.10
    return n.outputs[0]


tex = node("ShaderNodeTexCoord", "Rest-space coordinates")
coord = tex.outputs["Object"]
separate = node("ShaderNodeSeparateXYZ")
assign(separate.inputs[0], coord)
X, Y, Z = separate.outputs[0], separate.outputs[1], separate.outputs[2]

tissue = attr("tissue")
flank = attr("flank")
ray = attr("ray")

mask_body = zone(BODY)
mask_oral = zone(ORAL)
mask_tongue = zone(TONGUE)
mask_tooth = zone(TOOTH)
mask_eye = zone(EYE)
mask_lid = zone(EYELID)
mask_gill = zone(GILL)
mask_fin = zone(FIN)
mask_nose = zone(NOSTRIL)
mask_cheek = zone(CHEEK)

skin_mask = maximum(mask_body, mask_cheek)

# Different sampling positions on the two flanks prevent mirrored markings.
large_coord = combine(mul(X, 26.0), mul(Y, 18.0), mul(Z, 33.0))
large = noise(large_coord, 1.0, 3.8, 0.62, 0.37, "Broad organic variation")

medium_coord = combine(mul(X, 59.0), mul(Y, 45.0), mul(Z, 83.0))
medium = noise(medium_coord, 1.0, 3.3, 0.57, 0.44, "Skin pigment variation")

micro = noise(coord, 292.0, 2.5, 0.58, 0.14, "Fine wet-skin grain")

# Silver flanks, a warm ivory underside and a dark brown-green dorsal field.
tonal_height = add(flank, mul(sub(large, 0.5), 0.20))
tonal_height = add(tonal_height, mul(sub(medium, 0.5), 0.073))
gradient = saturate(add(0.5, mul(tonal_height, 0.5)))

base_skin = color_ramp(gradient, [
    (0.000, (0.710, 0.737, 0.700)),
    (0.130, (0.630, 0.680, 0.653)),
    (0.280, (0.471, 0.535, 0.509)),
    (0.420, (0.324, 0.393, 0.374)),
    (0.515, (0.229, 0.291, 0.254)),
    (0.620, (0.135, 0.174, 0.111)),
    (0.760, (0.079, 0.105, 0.057)),
    (0.895, (0.046, 0.064, 0.033)),
    (1.000, (0.029, 0.040, 0.022)),
], "Natural countershading")

olive_shift = mix_color(
    (0.063, 0.070, 0.033, 1.0),
    (0.052, 0.093, 0.053, 1.0),
    smooth(large, 0.26, 0.75)
)
base_skin = mix_color(
    base_skin, olive_shift,
    mul(smooth(flank, 0.34, 0.92), 0.31)
)

# Two strong, disrupted pigment tracks and a weaker third saddle track.
# Their noise domains, widths and longitudinal breakups are independent.
def blotch_track(center, wander, width, frequency, xoffset, yoffset,
                  threshold, asymmetry):
    path_coord = combine(
        add(mul(X, 34.0), xoffset),
        add(mul(Y, frequency * 0.52), yoffset),
        add(mul(Z, 12.0), asymmetry)
    )
    drift = noise(path_coord, 1.0, 2.5, 0.63, 0.43)
    path = add(center, mul(sub(drift, 0.5), wander))
    path = add(path, mul(sub(medium, 0.5), 0.16))

    distance = absolute(sub(flank, path))
    breadth = add(width, mul(sub(large, 0.5), 0.090))
    band = inverse(smooth(distance, mul(breadth, 0.24), breadth))

    blotch_coord = combine(
        add(mul(X, 75.0), xoffset * 2.13),
        add(mul(Y, frequency), yoffset * 1.31),
        add(mul(Z, 94.0), asymmetry * 2.12)
    )
    pattern = noise(blotch_coord, 1.0, 2.9, 0.56, 0.58)
    breakup = smooth(pattern, threshold - 0.086, threshold + 0.073)
    return mul(band, breakup)


track_a = blotch_track(0.180, 0.65, 0.225, 36.5, 3.21, 1.93, 0.485, 0.61)
track_b = blotch_track(0.484, 0.54, 0.240, 29.0, 8.79, 6.12, 0.470, 3.17)
track_c = blotch_track(0.762, 0.51, 0.218, 41.5, 5.11, 9.28, 0.542, 7.31)

tracks = maximum(track_a, maximum(track_b, mul(track_c, 0.82)))
mark_extent = mul(smooth(Y, 0.086, 0.158), inverse(smooth(Y, 0.500, 0.550)))
tracks = mul(tracks, mark_extent)

dark_pigment = mix_color(
    (0.024, 0.023, 0.013, 1.0),
    (0.072, 0.067, 0.035, 1.0),
    smooth(medium, 0.21, 0.77)
)
skin = mix_color(base_skin, dark_pigment, mul(tracks, 0.79),
                 "Broken olive-brown pollock markings")

mottle = smooth(medium, 0.40, 0.72)
mottle_weight = mul(mottle, mul(smooth(flank, -0.15, 0.56), 0.19))
skin = mix_color(skin, (0.045, 0.052, 0.027, 1.0), mottle_weight)

# The lateral line arches above the pectoral attachment and straightens aft.
arch_arg = div(sub(Y, 0.189), 0.071)
arch_curve = math_node("EXPONENT", mul(-1.0, mul(arch_arg, arch_arg)))
line_z = add(0.0015, mul(0.0153, arch_curve))
line_z = add(line_z, mul(sub(large, 0.5), 0.0012))
line_distance = absolute(sub(Z, line_z))
line = inverse(smooth(line_distance, 0.00036, 0.00130))
line = mul(line, smooth(Y, 0.121, 0.154))
line = mul(line, inverse(smooth(Y, 0.495, 0.540)))
line = mul(line, add(0.61, mul(medium, 0.29)))

skin = mix_color(skin, (0.474, 0.531, 0.448, 1.0),
                 mul(line, 0.75), "Pale arched lateral line")

skin = color_gain(skin, add(0.893, mul(large, 0.20)))

# The operculum catches more silver than its surrounding skin.
cheek_tone = mix_color(
    (0.277, 0.326, 0.287, 1.0),
    (0.489, 0.531, 0.464, 1.0),
    smooth(medium, 0.24, 0.78)
)
cheek_tone = mix_color(cheek_tone, skin, smooth(flank, -0.32, 0.63))
skin = mix_color(skin, cheek_tone, mul(mask_cheek, 0.43))

# Fin rays are driven by the actual ridge geometry. The pigment is slightly
# irregular along the rays, with darker webbing between them.
fin_noise = noise(
    combine(mul(X, 125.0), mul(Y, 89.0), mul(Z, 74.0)),
    1.0, 2.7, 0.62, 0.23, "Fin membrane variation"
)
ray_light = smooth(ray, 0.36, 0.95)
ray_light = mul(ray_light, add(0.61, mul(fin_noise, 0.37)))

web_color = mix_color(
    (0.018, 0.024, 0.021, 1.0),
    (0.062, 0.075, 0.060, 1.0),
    smooth(fin_noise, 0.27, 0.75)
)
fin_color = mix_color(web_color, (0.146, 0.162, 0.131, 1.0),
                      mul(ray_light, 0.73), "Lighter supporting fin rays")

# Eye pigmentation is entirely material-based. The corneal bulge is real.
eye_dy = sub(Y, EYE_Y)
eye_dz = sub(Z, EYE_Z)
eye_radius = math_node(
    "SQRT",
    add(mul(eye_dy, eye_dy), mul(eye_dz, eye_dz))
)
eye_r = div(eye_radius, 0.0140)

iris_coord = combine(
    mul(div(eye_dy, maximum(eye_radius, 0.0001)), 9.7),
    mul(div(eye_dz, maximum(eye_radius, 0.0001)), 9.7),
    mul(X, 29.0)
)
iris_grain = noise(iris_coord, 1.0, 2.2, 0.54, 0.22, "Radial iris fibres")

iris = color_ramp(eye_r, [
    (0.000, (0.0010, 0.0016, 0.0016)),
    (0.414, (0.0017, 0.0024, 0.0023)),
    (0.452, (0.0080, 0.0120, 0.0100)),
    (0.482, (0.3800, 0.4270, 0.3660)),
    (0.532, (0.6900, 0.7390, 0.6530)),
    (0.700, (0.5770, 0.6390, 0.5760)),
    (0.817, (0.3340, 0.3860, 0.3280)),
    (0.908, (0.0740, 0.0900, 0.0670)),
    (0.975, (0.0150, 0.0230, 0.0180)),
    (1.000, (0.0100, 0.0150, 0.0110)),
], "Black pupil and silver iris")

iris_band = mul(smooth(eye_r, 0.452, 0.510),
                inverse(smooth(eye_r, 0.80, 0.96)))
iris = color_gain(iris, add(1.0, mul(mul(sub(iris_grain, 0.5), 0.58),
                                      iris_band)))

lid_color = mix_color(
    (0.096, 0.105, 0.066, 1.0),
    (0.222, 0.247, 0.180, 1.0),
    smooth(large, 0.28, 0.74)
)
lip_region = inverse(smooth(Y, 0.050, 0.066))
lid_color = mix_color(lid_color, (0.227, 0.177, 0.147, 1.0), lip_region)

oral_color = mix_color(
    (0.047, 0.024, 0.026, 1.0),
    (0.113, 0.068, 0.068, 1.0),
    smooth(medium, 0.23, 0.76)
)
tongue_color = mix_color(
    (0.122, 0.074, 0.071, 1.0),
    (0.202, 0.129, 0.115, 1.0),
    smooth(medium, 0.25, 0.77)
)

final_color = skin
for mask, color, label in (
    (mask_oral, oral_color, "Recessed oral cavity"),
    (mask_tongue, tongue_color, "Small tongue"),
    (mask_tooth, (0.524, 0.472, 0.343, 1.0), "Internal teeth"),
    (mask_lid, lid_color, "Socket and lips"),
    (mask_gill, (0.029, 0.019, 0.017, 1.0), "Opercular shadow"),
    (mask_nose, (0.012, 0.017, 0.011, 1.0), "Nasal recess"),
    (mask_fin, fin_color, "Dark soft fins"),
    (mask_eye, iris, "Cornea and iris"),
):
    final_color = mix_color(final_color, color, mask, label)

# Low metallicity preserves a recognisably silver flank in subdued lighting.
silver = mul(smooth(flank, -0.93, -0.35),
             inverse(smooth(flank, 0.06, 0.61)))
metallic = mul(mul(silver, 0.115), skin_mask)
metallic = add(metallic, mul(mask_cheek, 0.025))
metallic = add(metallic, mul(mul(mask_eye, iris_band), 0.065))

# Uneven water film and slime. No coat, transmission or displacement inputs.
slime_coord = combine(mul(X, 106.0), mul(Y, 47.0), mul(Z, 94.0))
slime = noise(slime_coord, 1.0, 3.7, 0.59, 0.37, "Broken slime film")
wet = smooth(slime, 0.25, 0.76)

roughness = add(0.104, mul(wet, 0.124))
roughness = add(roughness, mul(sub(micro, 0.5), 0.031))
roughness = scalar_mix(roughness, add(0.166, mul(fin_noise, 0.115)), mask_fin)
roughness = scalar_mix(roughness, 0.196, mask_lid)
roughness = scalar_mix(roughness, 0.158, mask_oral)
roughness = scalar_mix(roughness, 0.138, mask_tongue)
roughness = scalar_mix(roughness, 0.225, mask_tooth)
roughness = scalar_mix(roughness, 0.265, mask_gill)
roughness = scalar_mix(roughness, 0.245, mask_nose)
roughness = scalar_mix(roughness, add(0.042, mul(iris_grain, 0.014)), mask_eye)

# Fine, irregular scale relief exists exclusively in the normal channel.
# The low-frequency removal mask creates soft rubbed patches.
scale_coord = combine(mul(X, 365.0), mul(Y, 422.0), mul(Z, 568.0))
scale_warp = node("ShaderNodeTexNoise", "Natural scale distortion")
scale_warp.noise_dimensions = '3D'
assign(scale_warp.inputs["Vector"], scale_coord)
assign(scale_warp.inputs["Scale"], 0.17)
assign(scale_warp.inputs["Detail"], 2.0)
assign(scale_warp.inputs["Roughness"], 0.59)
warp_vector = vector_math("MULTIPLY", scale_warp.outputs["Color"],
                          (0.42, 0.35, 0.41))
scale_coord = vector_math("ADD", scale_coord, warp_vector)

voronoi = node("ShaderNodeTexVoronoi", "Subtle scale boundaries")
voronoi.voronoi_dimensions = '3D'
voronoi.feature = 'DISTANCE_TO_EDGE'
assign(voronoi.inputs["Vector"], scale_coord)
assign(voronoi.inputs["Scale"], 1.0)
if "Randomness" in voronoi.inputs:
    assign(voronoi.inputs["Randomness"], 0.82)

scale_edge = smooth(voronoi.outputs["Distance"], 0.015, 0.151)
rub_coord = combine(mul(X, 83.0), mul(Y, 42.0), mul(Z, 71.0))
rub_noise = noise(rub_coord, 1.0, 2.8, 0.62, 0.64, "Small rubbed patches")
scales_present = smooth(rub_noise, 0.285, 0.455)
scales_present = mul(scales_present, smooth(Y, 0.118, 0.180))
scales_present = mul(scales_present, inverse(smooth(Y, 0.510, 0.556)))
scales_present = mul(scales_present, mask_body)

scale_relief = mul(mul(scale_edge, scales_present), 0.40)
slime_relief = mul(slime, 0.25)
grain_relief = mul(micro, 0.12)
surface_relief = add(scale_relief, add(slime_relief, grain_relief))

# Suppress scale and film relief on the cornea and inside the mouth.
relief_mask = maximum(skin_mask, maximum(mask_lid, mask_fin))
surface_relief = mul(surface_relief, relief_mask)

bump = node("ShaderNodeBump", "Microscopic wet-skin relief")
assign(bump.inputs["Strength"], 0.38)
assign(bump.inputs["Distance"], 0.000105)
assign(bump.inputs["Height"], surface_relief)

principled = node("ShaderNodeBsdfPrincipled", "Alaska pollock")
principled.location = (2250, 300)
assign(principled.inputs["Base Color"], final_color)
assign(principled.inputs["Metallic"], metallic)
assign(principled.inputs["Roughness"], roughness)
assign(principled.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Opaque baked surface")
output.location = (2590, 300)
links.new(principled.outputs["BSDF"], output.inputs["Surface"])

# The finished asset is one mesh, one material and no moving objects.
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
