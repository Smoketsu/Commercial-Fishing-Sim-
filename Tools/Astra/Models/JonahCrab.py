import bpy
import bmesh
import math
import random
from mathutils import Vector

# Jonah crab, Cancer borealis
# Dimensions are authored in millimetres and converted to metres at assembly.
# One closed, multipart anatomical mesh and one procedural baking material.

random.seed(731904)
rng = random.Random(731904)

sin = math.sin
cos = math.cos
pi = math.pi
exp = math.exp
sqrt = math.sqrt
tau = 2.0 * pi

vertices = []
faces = []
pigments = []
regions = []
surfaces = []
patterns = []
fibres = []


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def mul(c, f):
    return tuple(max(0.0, x * f) for x in c)


def gaussian(x, y, cx, cy, wx, wy):
    return exp(-((x - cx) / wx) ** 2 - ((y - cy) / wy) ** 2)


def vertex(p, color, shell=0.0, limb=0.0, tip=0.0,
           relief=0.4, hair=0.0, grain=1.0,
           rough=0.34, shoal=0.0, mud=0.0,
           fibre=(0.0, 0.0, 0.0)):
    i = len(vertices)
    vertices.append(Vector(p))
    pigments.append((*color, 1.0))
    regions.append((shell, limb, tip))
    surfaces.append((relief, hair, grain))
    patterns.append((rough, shoal, mud))
    fibres.append(tuple(fibre))
    return i


def bridge(a, b):
    na, nb = len(a), len(b)
    if na == nb:
        for j in range(na):
            k = (j + 1) % na
            faces.append((a[j], a[k], b[k], b[j]))
    elif na == 2 * nb:
        for j in range(nb):
            k = (j + 1) % nb
            m = 2 * j
            faces.append((a[m], a[m + 1], b[j]))
            faces.append((a[m + 1], a[(m + 2) % na], b[k], b[j]))
    elif nb == 2 * na:
        for j in range(na):
            k = (j + 1) % na
            m = 2 * j
            faces.append((a[j], b[m + 1], b[m]))
            faces.append((a[j], a[k], b[(m + 2) % nb], b[m + 1]))
    else:
        raise ValueError("Incompatible anatomical sections")


def cap(loop, reverse=False):
    ids = list(reversed(loop)) if reverse else list(loop)
    for j in range(1, len(ids) - 1):
        faces.append((ids[0], ids[j], ids[j + 1]))


def orient_component(start):
    # Consistent signed volume also resolves the handedness of mirrored limbs.
    volume = 0.0
    for f in faces[start:]:
        a = vertices[f[0]]
        for j in range(1, len(f) - 1):
            volume += a.dot(vertices[f[j]].cross(vertices[f[j + 1]]))
    if volume < 0.0:
        for j in range(start, len(faces)):
            faces[j] = tuple(reversed(faces[j]))


def frame(direction, reference):
    d = Vector(direction).normalized()
    up = Vector(reference).normalized()
    if abs(d.dot(up)) > 0.975:
        up = Vector((0.0, 1.0, 0.0))
        if abs(d.dot(up)) > 0.975:
            up = Vector((1.0, 0.0, 0.0))
    u = up.cross(d).normalized()
    v = d.cross(u).normalized()
    return u, v


def loft(sections, sides, painter, reference=(0.0, 0.0, 1.0),
         fixed_axis=None, phase=0.0, deform=None):
    # Each section consists of centre, lateral radius, vertical radius,
    # and an anatomical parameter used by the material painter.
    start = len(faces)
    loops = []
    centres = [Vector(s[0]) for s in sections]
    distances = [0.0]
    for j in range(1, len(centres)):
        distances.append(distances[-1] + (centres[j] - centres[j - 1]).length)

    previous_u = None
    for j, section in enumerate(sections):
        centre, width, height, t = section
        c = centres[j]
        if fixed_axis is not None:
            tangent = Vector(fixed_axis)
        elif j == 0:
            tangent = centres[1] - c
        elif j == len(sections) - 1:
            tangent = c - centres[j - 1]
        else:
            tangent = ((c - centres[j - 1]).normalized() +
                       (centres[j + 1] - c).normalized())
        u, v = frame(tangent, reference)
        if previous_u is not None and previous_u.dot(u) < 0.0:
            u = -u
            v = -v
        previous_u = u
        ring = []
        for k in range(sides):
            a = tau * k / sides + phase
            ca, sa = cos(a), sin(a)
            lateral, vertical = width * ca, height * sa
            if deform is not None:
                lateral, vertical = deform(t, a, lateral, vertical, j)
            p = c + u * lateral + v * vertical
            data = painter(t, a, p, j)
            data["fibre"] = (distances[j], lateral, vertical)
            ring.append(vertex(p, **data))
        if loops:
            bridge(loops[-1], ring)
        loops.append(ring)
    cap(loops[0], True)
    cap(loops[-1])
    orient_component(start)
    return loops


def simple_paint(color, rough=0.34, grain=0.7, relief=0.4,
                 limb=0.0, tip=0.0):
    def paint(t, a, p, j):
        return dict(color=color, rough=rough, grain=grain, relief=relief,
                    limb=limb, tip=tip)
    return paint


def oval(a, b, w, h, paint, sides=8, reference=(0, 0, 1),
         profile=None):
    if profile is None:
        profile = ((0.0, 0.32), (0.23, 0.90), (0.65, 1.0), (1.0, 0.28))
    a, b = Vector(a), Vector(b)
    sections = [(a.lerp(b, t), w * f, h * f, t) for t, f in profile]
    return loft(sections, sides, paint, reference, fixed_axis=b - a)


# Linear-light shell and soft-tissue pigments.
CREAM = (0.615, 0.436, 0.225)
IVORY = (0.720, 0.552, 0.318)
SKIN = (0.435, 0.270, 0.139)
FOLD = (0.185, 0.083, 0.039)
RUSSET = (0.224, 0.059, 0.029)
BRICK = (0.267, 0.072, 0.036)
WINE = (0.147, 0.039, 0.037)
LEG = (0.187, 0.047, 0.039)
HORN = (0.072, 0.026, 0.015)
EYE = (0.0065, 0.0042, 0.0034)
BRISTLE = (0.084, 0.039, 0.015)


# -------------------------------------------------------------------------
# Carapace perimeter. Eight half-front intervals, nine four-interval teeth
# and twelve smooth posterior intervals give 112 perimeter samples.
# -------------------------------------------------------------------------

front = [
    (0.00, -46.00),
    (1.72, -45.74),
    (3.17, -43.55),
    (4.46, -44.89),
    (6.31, -44.73),
    (8.08, -41.63),
    (10.12, -39.75),
    (14.05, -39.54),
    (17.00, -44.00),
]


def half_outline(sign):
    result = []
    for j, (x, y) in enumerate(front[:-1]):
        if j not in (0, 2):
            y += rng.uniform(-0.20, 0.20)
        result.append((sign * x, y, 0.0, 0.0))

    weights = [1.03, 0.94, 1.08, 0.96, 1.07, 0.91, 1.10, 0.96, 0.95]
    weights = [a * rng.uniform(0.95, 1.05) for a in weights]
    total = sum(weights)
    u0 = 0.0
    for j, weight in enumerate(weights):
        u1 = u0 + weight / total
        depth = rng.uniform(1.22, 2.03)
        shoulder = rng.uniform(0.19, 0.28)
        samples = (
            (0.0, depth if j else 0.34, -0.62),
            (shoulder, 0.12, 0.24),
            (rng.uniform(0.48, 0.59), 0.00, 0.40),
            (rng.uniform(0.76, 0.84), 0.18, 0.09),
        )
        for f, notch, dz in samples:
            a = 0.5 * pi * (u0 + (u1 - u0) * f)
            nx, ny = sin(a), -cos(a)
            x = 17.0 + 53.0 * sin(a) - nx * notch
            y = -5.0 - 39.0 * cos(a) - ny * notch
            result.append((sign * x, y, dz + rng.uniform(-0.17, 0.17), notch))
        u0 = u1

    for j in range(13):
        a = 0.5 * pi * j / 12.0
        x = 70.0 * cos(a)
        y = -5.0 + 51.0 * sin(a)
        if 0 < j < 12:
            x -= 1.15 * sin(a * 2.0) ** 2
        if j == 12:
            x = 0.0
        result.append((sign * x, y, 0.0, 0.0))
    return result


right_outline = half_outline(1.0)
left_outline = half_outline(-1.0)
outline = right_outline + list(reversed(left_outline[1:-1]))
assert len(outline) == 112

# Each path defines a broken field of pale chromatophores.
# Separate paths and widths keep the pigmentation asymmetrical.
spot_paths = [
    ([(-53, -10), (-47, -17), (-36, -23), (-27, -23), (-20, -19)], 5.1, 0.95),
    ([(-56, 4), (-51, 10), (-39, 13), (-32, 19)], 6.8, 0.84),
    ([(-31, 27), (-20, 30), (-13, 28)], 4.2, 0.88),
    ([(-19, -5), (-10, -11), (0, -13), (10, -11)], 5.4, 0.85),
    ([(9, -27), (19, -31), (30, -28), (38, -21)], 4.4, 0.84),
    ([(25, -11), (36, -12), (47, -6), (53, 2)], 6.3, 1.00),
    ([(14, 8), (21, 16), (34, 21), (44, 19)], 5.7, 0.96),
    ([(-6, 19), (0, 23), (10, 24)], 3.7, 0.72),
    ([(-43, -31), (-34, -35), (-29, -34)], 3.0, 0.72),
    ([(47, 9), (54, 12), (57, 17)], 3.5, 0.65),
]


def path_distance(x, y, points):
    best = 1.0e10
    for a, b in zip(points, points[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = clamp(((x - a[0]) * dx + (y - a[1]) * dy) /
                  max(0.0001, dx * dx + dy * dy))
        best = min(best, (x - a[0] - t * dx) ** 2 +
                         (y - a[1] - t * dy) ** 2)
    return sqrt(best)


def spot_field(x, y):
    value = 0.0
    for points, width, strength in spot_paths:
        d = path_distance(x, y, points)
        value = max(value, strength * exp(-(d / width) ** 2))
    return clamp(0.025 + value)


def anatomy(x, y):
    ax = abs(x)
    # Gastric, hepatic, cardiac and branchial lobes.
    gastric = gaussian(x, y, -0.8, -13.8, 15.5, 13.5)
    meso = gaussian(x, y, 0.2, -1.0, 9.1, 10.7)
    heart = gaussian(x, y, 0.7, 11.8, 11.9, 10.7)
    gill = gaussian(ax, y, 34.8, 4.8 + 0.036 * x, 17.2, 18.7)
    hepatic = gaussian(ax, y, 30.8, -20.0, 13.9, 9.6)
    posterior = gaussian(ax, y, 17.5, 26.0, 16.7, 9.3)

    branch_x = 13.0 + 0.020 * (y + 1.5) ** 2 + 0.030 * y
    groove_a = exp(-((ax - branch_x) / 3.0) ** 2 -
                   ((y - 1.0) / 18.7) ** 4)
    groove_b = exp(-((y + 6.1 + 0.009 * (ax - 19.0) ** 2) / 2.9) ** 2 -
                   ((ax - 29.2) / 16.0) ** 4)
    groove_c = exp(-((y - 4.0 + 0.022 * x * x) / 2.8) ** 2 -
                   (x / 12.9) ** 4)
    groove_d = exp(-((y - 21.0 + 0.013 * x * x) / 3.2) ** 2 -
                   (x / 16.8) ** 4)
    groove_e = exp(-((ax - 5.8 - 0.10 * (y + 21)) / 2.3) ** 2 -
                   ((y + 22.0) / 8.5) ** 4)
    grooves = (0.95 * groove_a + 0.76 * groove_b + 0.71 * groove_c +
               0.62 * groove_d + 0.42 * groove_e)
    raised = (1.95 * gastric + 1.14 * meso + 2.02 * heart +
              2.92 * gill + 1.43 * hepatic + 0.80 * posterior)
    height = raised - 1.62 * grooves
    height += 0.19 * sin(x * 0.27 + y * 0.12) * sin(y * 0.23 - x * 0.07)
    return height, clamp(raised / 3.0), clamp(grooves)


def edge_z(x, y):
    return 30.7 - 0.058 * y + 0.44 * cos(x * 0.077 + y * 0.045)


def outline_xy(i, r, retain=1.0):
    x, y, dz, notch = outline[i % 112]
    # The notches die away immediately inside the thickened rim.
    if notch > 0.0 and retain < 1.0:
        direction = Vector((x, y + 5.0))
        if direction.length > 0:
            direction.normalize()
            x += direction.x * notch * (1.0 - retain)
            y += direction.y * notch * (1.0 - retain)
    return x * r, -3.0 + (y + 3.0) * r


shell_start = len(faces)
shell_loops = []

bottom_pole = vertex((0.0, -3.0, 16.3), CREAM, rough=0.43, grain=0.6)
for r, offset, count in ((0.77, -10.5, 56), (0.914, -5.6, 56)):
    loop = []
    for j in range(count):
        i = j * 2
        x, y = outline_xy(i, r, 0.05)
        z = edge_z(x, y) + offset
        c = mix(CREAM, (0.390, 0.188, 0.083), 0.31 if r < 0.8 else 0.67)
        loop.append(vertex((x, y, z), c, limb=0.12, relief=0.18,
                           grain=0.75, rough=0.43, mud=0.23))
    if shell_loops:
        bridge(shell_loops[-1], loop)
    else:
        for j in range(count):
            faces.append((bottom_pole, loop[(j + 1) % count], loop[j]))
    shell_loops.append(loop)

for r, offset, retain, pigment, shellmask in (
    (0.982, -2.62, 0.86, (0.320, 0.127, 0.051), 0.10),
    (1.000, 0.00, 1.00, (0.249, 0.077, 0.032), 0.43),
    (0.973, 1.91, 0.61, (0.168, 0.042, 0.020), 0.90),
):
    loop = []
    for i, (ox, oy, dz, notch) in enumerate(outline):
        x, y = outline_xy(i, r, retain)
        z = edge_z(x, y) + offset + dz * retain
        rear = clamp((oy + 2.0) / 23.0)
        c = mul(pigment, 1.0 + 0.048 * sin(ox * 0.26 + oy * 0.15))
        c = mix(c, (0.349, 0.145, 0.054), rear * 0.23)
        loop.append(vertex((x, y, z), c, shell=shellmask, relief=0.24,
                           rough=0.32 + 0.04 * rear,
                           shoal=spot_field(x, y) * 0.48,
                           mud=clamp(notch * 0.26), grain=0.95))
    bridge(shell_loops[-1], loop)
    shell_loops.append(loop)

for r in (0.905, 0.824, 0.740, 0.650, 0.560,
          0.470, 0.380, 0.290, 0.200, 0.110):
    loop = []
    for j in range(56):
        i = j * 2
        x, y = outline_xy(i, r, 0.0)
        # Gently regularise the denser anterior samples toward the centre.
        blend = clamp((0.75 - r) / 0.50)
        a = tau * j / 56.0
        x = x * (1.0 - blend) + 67.0 * r * sin(a) * blend
        y = y * (1.0 - blend) + (-3.0 - 46.0 * r * cos(a)) * blend
        sculpt, high, dirt = anatomy(x, y)
        dome = 22.45 * max(0.0, 1.0 - r * r) ** 0.645
        z = edge_z(x, y) + dome + sculpt * clamp((1.0 - r) * 6.0)
        variation = 0.5 + 0.5 * sin(x * 0.071 + 0.7) * cos(y * 0.104)
        c = mix((0.175, 0.043, 0.020), BRICK, variation * 0.75)
        c = mul(c, 1.0 - 0.235 * high)
        c = mix(c, (0.078, 0.037, 0.016), dirt * 0.38)
        loop.append(vertex((x, y, z), c, shell=1.0,
                           relief=0.20 + 0.80 * high,
                           rough=0.338 - 0.079 * high + 0.087 * dirt,
                           shoal=spot_field(x, y), mud=dirt, grain=1.0))
    bridge(shell_loops[-1], loop)
    shell_loops.append(loop)

sculpt, high, dirt = anatomy(0.0, -3.0)
top_pole = vertex((0.0, -3.0, edge_z(0.0, -3.0) + 22.45 + sculpt),
                  (0.177, 0.041, 0.020), shell=1.0,
                  relief=high, rough=0.295, shoal=spot_field(0.0, -3.0),
                  mud=dirt)
for j in range(56):
    faces.append((shell_loops[-1][j], shell_loops[-1][(j + 1) % 56], top_pole))
orient_component(shell_start)
shell_end = len(faces)


def roof(x, y):
    highest = -1.0e6
    for f in faces[shell_start:shell_end]:
        a = vertices[f[0]]
        for k in range(1, len(f) - 1):
            b, c = vertices[f[k]], vertices[f[k + 1]]
            den = ((b.y - c.y) * (a.x - c.x) +
                   (c.x - b.x) * (a.y - c.y))
            if abs(den) < 1.0e-9:
                continue
            u = ((b.y - c.y) * (x - c.x) +
                 (c.x - b.x) * (y - c.y)) / den
            v = ((c.y - a.y) * (x - c.x) +
                 (a.x - c.x) * (y - c.y)) / den
            w = 1.0 - u - v
            if min(u, v, w) >= -1.0e-5:
                highest = max(highest, u * a.z + v * b.z + w * c.z)
    return highest


# -------------------------------------------------------------------------
# Ventral thorax, sternites, coxal plates and narrow male abdominal apron.
# -------------------------------------------------------------------------

def ventral_paint(t, a, p, j):
    c = mix((0.408, 0.251, 0.119), CREAM, 0.38 + 0.46 * (1.0 - t))
    c = mul(c, 0.96 + 0.055 * cos(a * 3.0 + t))
    return dict(color=c, rough=0.40, grain=0.68, relief=0.25,
                mud=0.10 + 0.13 * t)


loft([
    ((0, 0.8, 9.3), 32.5, 25.1, 0.0),
    ((0, 0.0, 11.7), 43.7, 33.5, 0.3),
    ((0, -0.5, 19.9), 48.5, 36.7, 0.7),
    ((0, -0.5, 28.7), 43.5, 34.3, 1.0),
], 24, ventral_paint, reference=(0, 1, 0), fixed_axis=(0, 0, 1))

for s in (-1, 1):
    for j, (y, w) in enumerate(((-20.7, 19.1), (-8.1, 24.0),
                                (5.8, 23.2), (18.4, 18.4))):
        def plate_paint(t, a, p, k, j=j):
            c = mix(CREAM, IVORY, 0.28 + 0.15 * cos(a))
            return dict(color=mul(c, 0.98 - j * 0.026), grain=0.61,
                        rough=0.41, relief=0.25, mud=0.09)
        loft([
            ((s * 4.1, y, 10.7), 4.1, 1.3, 0.0),
            ((s * (w * 0.68), y + 0.6, 10.4), 6.8, 2.35, 0.5),
            ((s * (w + 6.0), y + 1.7, 13.1), 4.7, 1.7, 1.0),
        ], 6, plate_paint, fixed_axis=(s, 0, 0))

apron_sections = [
    ((0.0, 31.0, 14.5), 5.2, 1.30, 0.00),
    ((0.1, 27.6, 10.6), 9.3, 1.83, 0.08),
    ((0.1, 23.0, 8.5), 10.7, 1.80, 0.17),
    ((0.0, 19.1, 8.2), 9.4, 1.48, 0.26),
    ((0.1, 17.8, 8.0), 9.0, 1.83, 0.29),
    ((0.0, 11.3, 7.8), 7.8, 1.90, 0.41),
    ((-0.1, 9.8, 7.9), 7.3, 1.55, 0.44),
    ((-0.1, 3.2, 7.7), 6.6, 1.86, 0.58),
    ((0.0, 1.9, 7.9), 6.1, 1.42, 0.61),
    ((0.0, -6.4, 8.1), 5.1, 1.70, 0.78),
    ((0.0, -12.7, 8.8), 3.4, 1.47, 0.91),
    ((0.0, -17.0, 9.7), 0.75, 0.60, 1.00),
]


def apron_paint(t, a, p, j):
    seam = 1.0 if j in (3, 6, 8) else 0.0
    return dict(color=mix(IVORY, (0.291, 0.166, 0.075), seam * 0.49),
                rough=0.40 + seam * 0.055, grain=0.61,
                relief=0.31, mud=0.06 + seam * 0.32)


loft(apron_sections, 8, apron_paint, fixed_axis=(0, -1, 0))


# -------------------------------------------------------------------------
# Walking legs. Independent joint layouts retain a compact, live posture.
# -------------------------------------------------------------------------

leg_layouts = {
    -1: [
        [(36, -17, 17), (85, -26, 36), (102, -39, 30),
         (103, -60, 15), (89, -77, 0)],
        [(40, -4, 17), (91, -1, 40), (112, -9, 32),
         (117, -31, 16), (111, -52, 0)],
        [(39, 10, 17), (89, 22, 39), (112, 34, 30),
         (118, 15, 15), (111, -3, 0)],
        [(31, 21, 17), (71, 48, 34), (92, 60, 27),
         (88, 77, 14), (68, 88, 0)],
    ],
    1: [
        [(36, -17, 17), (83, -24, 38), (101, -37, 31),
         (103, -58, 16), (92, -75, 0)],
        [(40, -4, 17), (92, 1, 42), (113, -6, 33),
         (117, -28, 17), (114, -49, 0)],
        [(39, 10, 17), (89, 25, 37), (111, 36, 29),
         (117, 19, 13), (113, 0, 0)],
        [(31, 21, 17), (70, 50, 33), (89, 62, 25),
         (83, 79, 13), (62, 90, 0)],
    ],
}


def leg_painter(segment, side, index, tint):
    def paint(t, a, p, j):
        top = 0.5 + 0.5 * sin(a)
        edge = abs(cos(a)) ** 4
        joint = 0.0
        if segment < 3:
            joint = max(clamp((t - 0.86) / 0.13),
                        clamp((0.09 - t) / 0.13))
        else:
            joint = clamp((0.14 - t) / 0.16)
        soft = clamp((joint - 0.22) * 1.22)
        c = mix((0.333, 0.129, 0.081), tint, 0.23 + 0.77 * top)
        c = mul(c, 1.0 + 0.05 * sin(t * 4.7 + side + index))
        c = mix(c, SKIN, soft * 0.80)
        c = mix(c, (0.499, 0.311, 0.155), joint * 0.23)
        tip = 0.0
        if segment == 3:
            tip = 0.09 + 0.88 * clamp(t)
            c = mix(c, HORN, clamp((t - 0.22) * 1.8))
        hair = edge * (0.32 if segment == 0 else 0.95)
        hair *= clamp((t + 0.04) * 6.0) * clamp((1.03 - t) * 7.0)
        return dict(color=c, limb=0.93 - 0.58 * soft, tip=tip,
                    relief=0.40 + 0.27 * top, hair=hair,
                    grain=0.84 - 0.29 * soft,
                    rough=0.315 + 0.079 * soft + 0.025 * edge,
                    mud=0.095 + 0.16 * joint)
    return paint


def leg_shape(t, a, x, z, j):
    radius = 1.0 + 0.046 * cos(4.0 * a + 0.19) + 0.016 * cos(3.0 * a)
    return x * radius, z * radius


def leg_section(a, b, profile, width, height, bend):
    a, b, bend = Vector(a), Vector(b), Vector(bend)
    sections = []
    for t, w, h in profile:
        p = a.lerp(b, t) + bend * (4.0 * clamp(t) * (1.0 - clamp(t)))
        sections.append((p, width * w, height * h, t))
    return sections


merus_profile = [
    (-0.055, 0.48, 0.46),
    (0.075, 0.78, 0.76),
    (0.30, 1.03, 1.04),
    (0.61, 1.00, 0.98),
    (0.84, 0.84, 0.88),
    (0.951, 0.68, 0.68),
    (1.048, 0.46, 0.46),
]
carpus_profile = [
    (-0.13, 0.48, 0.47),
    (0.075, 0.86, 0.86),
    (0.33, 1.00, 1.00),
    (0.69, 0.91, 0.88),
    (0.89, 0.72, 0.73),
    (1.105, 0.43, 0.43),
]
propodus_profile = [
    (-0.105, 0.50, 0.49),
    (0.075, 0.84, 0.81),
    (0.255, 1.00, 1.00),
    (0.50, 0.91, 0.94),
    (0.76, 0.75, 0.80),
    (0.913, 0.59, 0.61),
    (1.085, 0.39, 0.39),
]
dactyl_profile = [
    (-0.10, 0.63, 0.64),
    (0.095, 1.00, 1.00),
    (0.34, 0.83, 0.83),
    (0.61, 0.57, 0.57),
    (0.84, 0.32, 0.31),
    (1.00, 0.057, 0.055),
]


def add_bristle(root, direction, radial, length, radius):
    start = len(faces)
    d = Vector(direction).normalized()
    u, v = frame(d, radial)
    base = Vector(root) - d * 0.21
    color = mul(BRISTLE, rng.uniform(0.74, 1.32))
    ids = []
    for j in range(3):
        a = tau * j / 3.0
        p = base + (u * cos(a) + v * sin(a)) * radius
        ids.append(vertex(p, color, rough=0.50, grain=0.25, relief=0.12))
    tip = vertex(Vector(root) + d * length,
                 mul(color, 1.36), rough=0.48, grain=0.20, relief=0.12)
    faces.append((ids[2], ids[1], ids[0]))
    for j in range(3):
        faces.append((ids[j], ids[(j + 1) % 3], tip))
    orient_component(start)


for side, layouts in leg_layouts.items():
    for index, points in enumerate(layouts):
        p = [Vector((side * x, y, z)) for x, y, z in points]
        scale = (1.03, 1.00, 0.964, 0.881)[index] * rng.uniform(0.975, 1.025)
        tint = mix(LEG, WINE, rng.uniform(0.12, 0.69))
        tint = mul(tint, rng.uniform(0.94, 1.10))

        # Broad ventral coxa entering the fused sternum.
        ca = Vector((side * (21.0 if index < 3 else 17.0),
                     points[0][1] * 0.76, 13.1))
        cb = p[0].lerp(p[1], 0.225)

        def coxa_paint(t, a, pos, j):
            c = mix(CREAM, (0.350, 0.159, 0.075), 0.22 + 0.62 * t)
            return dict(color=c, limb=0.26 * t, grain=0.67,
                        rough=0.399, mud=0.14, relief=0.24)

        oval(ca, cb, 7.95 * scale, 6.10 * scale, coxa_paint, sides=6)

        bends = [
            (0.0, (-1.1 + index * 0.45), -6.2 + index * 0.35),
            (side * 0.87, 0.31 * (index - 1.3), 1.12),
            (side * 1.05, 0.46 * (index - 1.1), 0.53),
            (side * (1.9 if index < 3 else 1.25),
             -0.82 if index < 3 else 1.45, -0.38),
        ]
        specs = (
            (merus_profile, 8.35, 6.37, 8),
            (carpus_profile, 6.85, 5.62, 8),
            (propodus_profile, 5.47, 4.16, 8),
            (dactyl_profile, 3.32, 2.67, 7),
        )
        for seg, (profile, width, height, sides) in enumerate(specs):
            sections = leg_section(p[seg], p[seg + 1], profile,
                                    width * scale, height * scale, bends[seg])
            if seg == 3:
                last = sections[-1]
                sections[-1] = (last[0] + Vector((0, 0, 0.15)),
                                last[1], last[2], last[3])
            loops = loft(sections, sides, leg_painter(seg, side, index, tint),
                         deform=leg_shape)

            if seg == 2:
                # Sparse individual setae emerge from the textured edge.
                edge_index = 0 if (index + (1 if side > 0 else 0)) % 2 else 4
                for m in range(5):
                    j = rng.choice((1, 2, 3, 4))
                    f = rng.uniform(0.10, 0.86)
                    a = vertices[loops[j][edge_index]]
                    b = vertices[loops[j + 1][edge_index]]
                    root = a.lerp(b, f)
                    centre = Vector(sections[j][0]).lerp(
                        Vector(sections[j + 1][0]), f)
                    radial = (root - centre).normalized()
                    along = (p[seg + 1] - p[seg]).normalized()
                    direction = (radial * rng.uniform(0.65, 1.05) +
                                 along * rng.uniform(0.47, 0.96) +
                                 Vector((0, 0, rng.uniform(-0.36, 0.14))))
                    add_bristle(root - radial * 0.13, direction, radial,
                                rng.uniform(1.15, 2.65),
                                rng.uniform(0.105, 0.155))


# -------------------------------------------------------------------------
# Chelipeds. The animal's right chela is the heavier crusher.
# -------------------------------------------------------------------------

def claw_paint(kind, side):
    def paint(t, a, p, j):
        top = 0.5 + 0.5 * sin(a)
        underside = clamp((-sin(a) - 0.05) * 1.32)
        pigment = mix((0.311, 0.103, 0.055), (0.183, 0.041, 0.025), top)
        pigment = mix(pigment, (0.480, 0.244, 0.111), underside * 0.58)
        pigment = mul(pigment, 0.97 if side < 0 else 1.045)
        joint = 0.0
        tip = 0.0
        if kind in ("arm", "wrist"):
            joint = max(clamp((0.09 - t) * 5.8),
                        clamp((t - 0.87) * 6.3))
            pigment = mix(pigment, SKIN, joint * 0.66)
        if kind == "palm":
            pigment = mix(pigment, BRICK, 0.18 * (1.0 - underside))
            pigment = mul(pigment, 0.95 + 0.062 * cos(a * 3.0 + 0.3))
        if kind in ("fixed", "mobile"):
            tip = 0.045 + t * 0.98
            pigment = mix(pigment, (0.135, 0.042, 0.019), clamp(t * 1.2))
        return dict(color=pigment, limb=0.73 - 0.28 * joint, tip=tip,
                    relief=0.38 + 0.43 * top, grain=0.99 - 0.38 * joint,
                    rough=0.295 + joint * 0.085 + underside * 0.045,
                    mud=0.065 + 0.21 * joint)
    return paint


def palm_shape(t, a, x, z, j):
    ridge = (0.055 * max(0.0, cos(5.0 * a - 0.65)) ** 3 +
             0.021 * cos(3.0 * a + 0.27))
    ridge *= 0.48 + 0.52 * sin(pi * clamp(t))
    return x * (1.0 + ridge), z * (1.0 + 1.12 * ridge)


def wrist_shape(t, a, x, z, j):
    r = 1.0 + 0.051 * cos(a * 3.0 + 0.34) + 0.033 * cos(a * 5.0)
    return x * r, z * r


for side in (-1, 1):
    heavy = side < 0
    size = 1.0 if heavy else 0.914
    shift_y = -0.65 if heavy else 1.35
    shift_z = 0.35 if heavy else -0.18

    def chela_point(x, y, z):
        xx = x if heavy else x + 0.75
        yy = -63.0 + (y + 63.0) * (1.0 if heavy else 0.969) + shift_y
        zz = 23.0 + (z - 23.0) * size + shift_z
        return Vector((side * xx, yy, zz))

    def chela_sections(data, scale=1.0):
        return [(chela_point(x, y, z), w * size * scale,
                 h * size * scale, t) for x, y, z, w, h, t in data]

    arm = [
        (28.0, -18.0, 19.0, 5.7, 5.1, -0.03),
        (34.0, -21.5, 18.9, 9.2, 7.6, 0.10),
        (42.0, -25.3, 18.1, 11.5, 9.3, 0.28),
        (53.0, -29.4, 18.4, 12.6, 10.9, 0.54),
        (63.0, -33.0, 20.3, 11.3, 10.9, 0.78),
        (69.0, -36.0, 22.0, 8.9, 8.9, 0.92),
        (73.0, -38.1, 22.9, 5.2, 5.5, 1.04),
    ]
    loft(chela_sections(arm), 9, claw_paint("arm", side),
         deform=wrist_shape)

    wrist = [
        (69.1, -31.2, 22.1, 6.5, 6.6, -0.10),
        (70.7, -36.9, 23.2, 11.5, 10.4, 0.07),
        (71.5, -43.4, 24.2, 13.4, 12.5, 0.27),
        (69.9, -50.5, 25.1, 14.0, 13.6, 0.50),
        (66.8, -56.6, 25.5, 12.9, 12.1, 0.73),
        (62.4, -62.0, 25.1, 10.3, 10.0, 0.91),
        (59.2, -65.1, 24.4, 6.2, 6.8, 1.05),
    ]
    loft(chela_sections(wrist), 10, claw_paint("wrist", side),
         deform=wrist_shape)

    palm = [
        (76.0, -55.0, 24.0, 4.0, 5.2, 0.00),
        (71.4, -58.7, 24.1, 10.4, 12.9, 0.10),
        (65.4, -62.2, 24.8, 14.5, 18.2, 0.22),
        (58.8, -65.5, 25.1, 16.3, 21.2, 0.36),
        (51.4, -68.2, 25.0, 17.1, 22.2, 0.50),
        (44.9, -70.1, 24.1, 16.0, 21.4, 0.63),
        (39.3, -71.8, 23.1, 14.4, 19.6, 0.74),
        (34.7, -73.2, 21.4, 12.1, 16.3, 0.84),
        (30.1, -74.3, 19.1, 9.3, 12.3, 0.94),
        (26.8, -75.0, 17.2, 5.7, 7.6, 1.00),
    ]
    loft(chela_sections(palm), 16, claw_paint("palm", side),
         fixed_axis=(-side, -0.31, 0.0), phase=pi / 16.0,
         deform=palm_shape)

    fixed = [
        (43.0, -70.5, 17.7, 8.2, 8.2, 0.00),
        (37.0, -73.0, 15.9, 11.5, 11.0, 0.12),
        (31.8, -75.5, 13.7, 10.4, 9.9, 0.26),
        (26.3, -77.2, 12.2, 8.7, 8.4, 0.38),
        (20.3, -78.7, 11.7, 7.1, 6.8, 0.53),
        (14.8, -79.8, 12.1, 5.9, 5.6, 0.67),
        (9.7, -80.2, 13.9, 4.4, 4.3, 0.80),
        (5.8, -80.2, 16.8, 2.9, 2.8, 0.92),
        (3.5, -79.8, 19.2, 1.05, 1.14, 1.00),
    ]
    mobile = [
        (42.0, -70.7, 29.6, 5.7, 6.3, 0.00),
        (36.9, -72.8, 32.0, 9.0, 9.1, 0.14),
        (31.0, -74.8, 33.3, 9.8, 10.0, 0.28),
        (25.5, -76.5, 33.5, 8.7, 9.0, 0.40),
        (19.5, -78.1, 32.4, 7.5, 7.8, 0.54),
        (14.0, -79.1, 30.1, 6.1, 6.2, 0.68),
        (9.3, -79.5, 27.0, 4.7, 4.6, 0.81),
        (6.0, -79.6, 23.8, 3.0, 3.0, 0.92),
        (3.8, -79.5, 21.0, 1.13, 1.17, 1.00),
    ]
    loft(chela_sections(fixed), 10, claw_paint("fixed", side),
         fixed_axis=(-side, -0.20, 0.09), phase=pi / 10.0)
    loft(chela_sections(mobile), 10, claw_paint("mobile", side),
         fixed_axis=(-side, -0.20, -0.12), phase=pi / 10.0)

    # Blunt molar denticles interlock inside the narrow gape.
    teeth = [
        (26.2, -77.3, 19.5, 22.0, 3.00, 0.36),
        (18.7, -78.9, 17.2, 20.4, 2.52, 0.57),
        (11.7, -79.9, 16.4, 19.6, 1.91, 0.75),
        (29.0, -75.8, 25.3, 22.2, 2.84, 0.34),
        (22.5, -77.7, 25.3, 21.6, 2.62, 0.50),
        (15.0, -79.0, 24.6, 21.4, 2.05, 0.66),
    ]
    for k, (x, y, z0, z1, radius, distal) in enumerate(teeth):
        direction = 1.0 if z1 > z0 else -1.0
        c = mix((0.212, 0.105, 0.044), HORN, clamp(distal * 1.15))

        def tooth_paint(t, a, p, j, c=c, distal=distal):
            return dict(color=mul(c, 1.0 + 0.21 * t),
                        tip=distal * 0.94, relief=0.29,
                        grain=0.39, rough=0.29)

        a = chela_point(x, y, z0 - direction * 0.72)
        b = chela_point(x - 0.45, y - 0.18, z1)
        loft([(a, radius * size, radius * size * 0.92, 0.0),
              (b, radius * size * 0.59, radius * size * 0.56, 1.0)],
             6, tooth_paint, reference=(0, 1, 0), fixed_axis=b - a)


# -------------------------------------------------------------------------
# Orbits, eyes, folded maxillipeds, antennules and short antennae.
# -------------------------------------------------------------------------

for side in (-1, 1):
    offset = 0.23 if side < 0 else -0.12

    def face_point(x, y, z):
        return Vector((side * x, y + offset, z))

    socket_sections = [
        (face_point(7.4, -40.4, 33.2), 1.5, 1.6, 0.00),
        (face_point(9.5, -42.1, 31.8), 2.4, 2.0, 0.24),
        (face_point(12.9, -42.7, 31.3), 2.7, 2.0, 0.50),
        (face_point(16.0, -41.5, 32.1), 2.4, 2.1, 0.77),
        (face_point(18.8, -39.6, 34.2), 1.5, 1.4, 1.00),
    ]

    def socket_paint(t, a, p, j):
        return dict(color=mix(RUSSET, FOLD, 0.42 + 0.22 * sin(a)),
                    grain=0.76, rough=0.36, mud=0.33, relief=0.31)

    loft(socket_sections, 6, socket_paint, fixed_axis=(side, 0, 0))

    stalk_a = face_point(12.0, -38.3, 30.6)
    stalk_b = face_point(12.9, -44.0, 36.1)

    def stalk_paint(t, a, p, j):
        return dict(color=mix((0.311, 0.144, 0.058),
                              (0.068, 0.028, 0.014), t),
                    rough=0.30, grain=0.59, relief=0.30)

    oval(stalk_a, stalk_b, 2.88, 2.71, stalk_paint, sides=8)

    eye_a = face_point(12.85, -42.6, 35.6)
    eye_b = face_point(13.13, -47.3, 37.0 + offset)

    def eye_paint(t, a, p, j):
        return dict(color=mix((0.019, 0.010, 0.005), EYE, clamp(t * 2.2)),
                    rough=0.134, grain=0.055, relief=0.68)

    oval(eye_a, eye_b, 3.04, 2.91, eye_paint, sides=9,
         profile=((0.0, 0.47), (0.29, 0.95), (0.66, 1.0), (1.0, 0.37)))

    def mouth_paint(t, a, p, j):
        c = mix((0.506, 0.300, 0.141), (0.199, 0.073, 0.035),
                0.33 + 0.34 * (0.5 + 0.5 * cos(a)) + 0.18 * t)
        return dict(color=c, rough=0.365, grain=0.76, limb=0.28,
                    relief=0.35, mud=0.18)

    # Broad paired third maxillipeds cover the ventral mouth opening.
    loft([
        (face_point(6.5, -30.6, 13.2), 3.6, 2.7, 0.00),
        (face_point(6.9, -35.9, 16.4), 6.6, 4.2, 0.22),
        (face_point(6.7, -40.2, 21.7), 6.5, 4.3, 0.52),
        (face_point(5.7, -42.3, 26.7), 5.2, 3.5, 0.79),
        (face_point(4.9, -41.6, 30.8), 3.5, 2.4, 1.00),
    ], 8, mouth_paint, reference=(0, -1, 0),
       fixed_axis=(0, -0.42, 1.0))

    loft([
        (face_point(15.7, -31.5, 15.2), 2.7, 2.3, 0.00),
        (face_point(16.2, -36.0, 19.3), 4.5, 3.7, 0.32),
        (face_point(14.0, -40.1, 24.9), 3.9, 3.5, 0.70),
        (face_point(10.8, -41.7, 29.0), 2.1, 1.8, 1.00),
    ], 7, mouth_paint, reference=(0, -1, 0),
       fixed_axis=(-side * 0.27, -0.46, 1.0))

    loft([
        (face_point(12.4, -38.2, 19.4), 1.8, 1.5, 0.00),
        (face_point(10.6, -43.1, 22.8), 2.7, 2.1, 0.51),
        (face_point(6.7, -44.4, 26.0), 1.4, 1.1, 1.00),
    ], 6, mouth_paint, fixed_axis=(-side * 0.5, -0.55, 0.8))

    def feeler_paint(t, a, p, j):
        return dict(color=mix((0.259, 0.107, 0.036), HORN, t),
                    rough=0.33, grain=0.37, relief=0.23, limb=0.24)

    loft([
        (face_point(8.5, -40.5, 29.3), 1.04, 0.98, 0.00),
        (face_point(8.8, -45.4, 31.9), 0.89, 0.78, 0.27),
        (face_point(13.0, -51.2, 34.4 + offset), 0.55, 0.47, 0.61),
        (face_point(19.6 if side < 0 else 18.2,
                    -57.5 if side < 0 else -55.8, 35.1),
         0.16, 0.15, 1.00),
    ], 5, feeler_paint)

    loft([
        (face_point(3.3, -41.4, 30.0), 0.94, 0.85, 0.00),
        (face_point(3.9, -46.1, 32.2), 0.74, 0.63, 0.49),
        (face_point(6.4, -50.1 + side * 0.65, 34.3), 0.25, 0.22, 1.00),
    ], 5, feeler_paint)


# -------------------------------------------------------------------------
# Three low, weathered calcareous barnacles seated into the dorsal shell.
# -------------------------------------------------------------------------

def barnacle(x, y, radius, height, phase):
    z = roof(x, y)
    dx = (roof(x + 0.45, y) - roof(x - 0.45, y)) / 0.9
    dy = (roof(x, y + 0.45) - roof(x, y - 0.45)) / 0.9
    normal = Vector((-dx, -dy, 1.0)).normalized()
    u, v = frame(normal, (0, 1, 0))
    origin = Vector((x, y, z))
    start = len(faces)
    loops = []
    sides = 10
    irregular = [rng.uniform(0.91, 1.10) for _ in range(sides)]
    carbonate = (0.400, 0.335, 0.213)
    for j, (fraction, elevation) in enumerate((
            (1.02, -0.36), (0.92, 0.19), (0.59, 0.96), (0.34, 0.74))):
        loop = []
        for k in range(sides):
            a = tau * k / sides + phase
            ripple = irregular[k] * (1.0 + 0.046 * (-1 if k % 2 else 1))
            radial = u * cos(a) + v * sin(a)
            rise = elevation + (0.065 * sin(3 * a + phase) if j >= 2 else 0.0)
            p = origin + radial * (radius * fraction * ripple) + normal * (height * rise)
            c = mul(carbonate, (0.68, 0.88, 1.17, 0.55)[j] *
                    (0.91 + 0.12 * cos(a * 4.0 + phase)))
            loop.append(vertex(p, c, rough=0.49, grain=0.88, relief=0.24,
                               mud=0.11 if j != 3 else 0.38))
        if loops:
            bridge(loops[-1], loop)
        loops.append(loop)
    cap(loops[0], True)
    centre = vertex(origin + normal * (height * 0.55),
                    (0.075, 0.062, 0.035), rough=0.53,
                    grain=0.70, relief=0.16, mud=0.41)
    for j in range(sides):
        faces.append((loops[-1][j], loops[-1][(j + 1) % sides], centre))
    orient_component(start)


barnacle(-34.9, 9.8, 3.13, 2.18, 0.22)
barnacle(-29.8, 13.8, 2.17, 1.49, 1.14)
barnacle(-39.1, 14.5, 1.68, 1.17, 0.73)


# -------------------------------------------------------------------------
# Assemble the single mesh. No modifiers or UV layers are required.
# -------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)
assert triangle_count <= 9500, "Triangle budget exceeded: %d" % triangle_count

minimum = Vector(tuple(min(p[i] for p in vertices) for i in range(3)))
maximum = Vector(tuple(max(p[i] for p in vertices) for i in range(3)))
offset = Vector((-(minimum.x + maximum.x) * 0.5,
                 -(minimum.y + maximum.y) * 0.5,
                 -minimum.z))
extent = maximum - minimum
assert extent.x <= 250.0 and extent.y <= 190.0 and extent.z <= 75.0

mesh = bpy.data.meshes.new("JonahCrab")
mesh.from_pydata([tuple((p + offset) * 0.001) for p in vertices], [], faces)
mesh.update()

# Explicitly recalculate connected-shell normals, including all buried caps.
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
assert all(e.is_manifold for e in bm.edges), "Open anatomical surface"
bm.to_mesh(mesh)
bm.free()
mesh.update()

for poly in mesh.polygons:
    poly.use_smooth = True

color_attr = mesh.color_attributes.new(
    name="CarapacePigment", type='FLOAT_COLOR', domain='POINT')
color_attr.data.foreach_set("color", [x for c in pigments for x in c])


def vector_attribute(name, values):
    attr = mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT')
    attr.data.foreach_set("vector", [x for v in values for x in v])


vector_attribute("AnatomicalRegion", regions)
vector_attribute("ChitinSurface", surfaces)
vector_attribute("Weathering", patterns)
vector_attribute("SetalFrame", fibres)

obj = bpy.data.objects.new("JonahCrab", mesh)
bpy.context.collection.objects.link(obj)
obj["triangle_count"] = triangle_count
obj["texture_resolution"] = 1024
obj["texture_set_count"] = 1
obj["target_texture_coverage"] = 0.60
obj["shell_width_m"] = 0.140
obj["shell_length_m"] = 0.092
obj["species"] = "Cancer borealis"
obj["sex"] = "Male"

# -------------------------------------------------------------------------
# Single Principled material.
# Object-space millimetres keep all procedural features at biological scale.
# Anatomical attributes control the colour boundaries, local roughness,
# chromatophore colonies, granulation and setal texture.
# -------------------------------------------------------------------------

mat = bpy.data.materials.new("JonahCrab_WetChitin")
mat.use_nodes = True
mat.diffuse_color = (0.203, 0.053, 0.029, 1.0)
mesh.materials.append(mat)
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

column_rows = {}


def node(kind, label="", col=0):
    n = nodes.new(kind)
    row = column_rows.get(col, 0)
    column_rows[col] = row + 1
    n.location = (col * 235.0, 840.0 - row * 238.0)
    if label:
        n.label = label
    return n


def put(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list, Vector)):
        if socket.type == 'RGBA':
            socket.default_value = tuple(value[:3]) + (1.0,)
        else:
            socket.default_value = tuple(value[:3])
    else:
        links.new(value, socket)


def math_node(op, a, b=None, col=1, label=""):
    n = node("ShaderNodeMath", label, col)
    n.operation = op
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    return n.outputs[0]


def add(a, b, col=1):
    return math_node('ADD', a, b, col)


def sub(a, b, col=1):
    return math_node('SUBTRACT', a, b, col)


def times(a, b, col=1):
    return math_node('MULTIPLY', a, b, col)


def maximum_of(a, b, col=1):
    return math_node('MAXIMUM', a, b, col)


def absolute(a, col=1):
    return math_node('ABSOLUTE', a, None, col)


def smooth(value, low, high, col=1, label=""):
    n = node("ShaderNodeMapRange", label, col)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    put(n.inputs["Value"], value)
    put(n.inputs["From Min"], low)
    put(n.inputs["From Max"], high)
    put(n.inputs["To Min"], 0.0)
    put(n.inputs["To Max"], 1.0)
    return n.outputs["Result"]


def invert(value, col=1):
    return sub(1.0, value, col)


def vm(op, a, b, col=1, label=""):
    n = node("ShaderNodeVectorMath", label, col)
    n.operation = op
    put(n.inputs[0], a)
    if op == 'SCALE':
        put(n.inputs["Scale"], b)
    else:
        put(n.inputs[1], b)
    return n.outputs["Vector"]


def mix_color(a, b, factor, col=1, label="", mode='MIX'):
    n = node("ShaderNodeMixRGB", label, col)
    n.blend_type = mode
    n.use_clamp = False
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def color_scale(color, factor, col=1, label=""):
    return mix_color(color, factor, 1.0, col, label, 'MULTIPLY')


def attribute(name, col=-7):
    n = node("ShaderNodeAttribute", name, col)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n


def separate(vector, col=-6, label=""):
    n = node("ShaderNodeSeparateXYZ", label, col)
    put(n.inputs[0], vector)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def noise(coordinate, scale, detail=2.0, roughness=0.55,
          distortion=0.0, col=-3, label=""):
    n = node("ShaderNodeTexNoise", label, col)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], coordinate)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Detail"], detail)
    put(n.inputs["Roughness"], roughness)
    put(n.inputs["Distortion"], distortion)
    return n.outputs["Fac"], n.outputs["Color"]


def voronoi(coordinate, scale, col=-2, label=""):
    n = node("ShaderNodeTexVoronoi", label, col)
    n.voronoi_dimensions = '3D'
    n.feature = 'F1'
    n.distance = 'EUCLIDEAN'
    put(n.inputs["Vector"], coordinate)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Randomness"], 1.0)
    return n.outputs["Distance"], n.outputs["Color"]


tex = node("ShaderNodeTexCoord", "Metric object coordinates", -8)
P = vm('SCALE', tex.outputs["Object"], 1000.0, -7)
P = vm('SUBTRACT', P, tuple(offset), -6)
X, Y, Z = separate(P, -5, "Anatomical millimetres")

base = attribute("CarapacePigment").outputs["Color"]
shell, limb, distal = separate(attribute("AnatomicalRegion").outputs["Vector"])
high, hair, grain = separate(attribute("ChitinSurface").outputs["Vector"])
rough_base, shoal, mud = separate(attribute("Weathering").outputs["Vector"])
fibre_position = attribute("SetalFrame").outputs["Vector"]

broad, broad_rgb = noise(P, 0.047, 3.1, 0.62, 0.37, -4,
                         "Large wild pigment variation")
mottle, mottle_rgb = noise(P, 0.245, 2.6, 0.65, 0.42, -4,
                           "Irregular chitin mottling")
fine, fine_rgb = noise(P, 1.16, 2.4, 0.63, 0.16, -4,
                       "Fine cuticle")
pore, pore_rgb = noise(P, 2.10, 1.7, 0.56, 0.13, -4,
                       "Microscopic surface")
warp, warp_rgb = noise(P, 0.134, 2.4, 0.59, 0.28, -4,
                       "Pigment distortion")

# Natural pigment drift and small translucent-looking mineral inclusions,
# expressed entirely as opaque base colour.
value = add(0.67, times(broad, 0.47, -3), -2)
value = add(value, times(mottle, 0.22, -3), -1)
value = add(1.0, times(sub(value, 1.0, -1), grain, 0), 1)
color = color_scale(base, value, 2, "Uneven shell pigment")
brick_patch = times(smooth(broad, 0.48, 0.75, 0), shell, 1)
color = mix_color(color, (0.255, 0.061, 0.025),
                  times(brick_patch, 0.31, 2), 3, "Deep brick patches")

# Distort the coordinates before constructing irregular pigment islands.
warp_vector = vm('SUBTRACT', warp_rgb, (0.5, 0.5, 0.5), -3)
warped = vm('ADD', P, vm('SCALE', warp_vector, 3.25, -2), -1)
large_d, large_rgb = voronoi(warped, 0.204, 0, "Large ochre islands")
small_d, small_rgb = voronoi(warped, 0.354, 0, "Small yellow islands")
lr, lg, lb = separate(large_rgb, 1)
sr, sg, sb = separate(small_rgb, 1)

large_radius = add(0.155, times(lr, 0.231, 2), 3)
large_boundary = sub(large_d, large_radius, 4)
large_spot = invert(smooth(large_boundary, -0.075, 0.083, 5), 6)
large_spot = times(large_spot, smooth(lg, 0.21, 0.44, 5), 7)

small_radius = add(0.169, times(sr, 0.172, 2), 3)
small_boundary = sub(small_d, small_radius, 4)
small_spot = invert(smooth(small_boundary, -0.096, 0.115, 5), 6)
small_spot = times(small_spot, smooth(sg, 0.30, 0.62, 5), 7)
small_spot = times(small_spot, 0.79, 8)

colony = add(shoal, times(sub(warp, 0.50, 2), 0.94, 3), 4)
colony = smooth(colony, 0.12, 0.72, 5, "Broken curved colonies")
spots = maximum_of(large_spot, small_spot, 9)
spots = times(spots, colony, 10)
spots = times(spots, shell, 11)
spot_color = mix_color((0.422, 0.216, 0.057), (0.715, 0.507, 0.202),
                       add(times(lb, 0.55, 5), times(mottle, 0.45, 6), 7),
                       8, "Yellow and straw chromatophores")
color = mix_color(color, spot_color, times(spots, 0.87, 12), 13,
                  "Dorsal chromatophore clusters")

# Finer diffuse yellow mottling on the legs and chelae.
leg_mottle = add(times(mottle, 0.65, 1), times(fine, 0.35, 1), 2)
leg_mottle = smooth(leg_mottle, 0.548, 0.712, 3)
leg_mottle = times(leg_mottle, limb, 4)
leg_mottle = times(leg_mottle, smooth(broad, 0.26, 0.61, 4), 5)
color = mix_color(color, (0.496, 0.288, 0.102),
                  times(leg_mottle, 0.61, 6), 14, "Limb mottling")

# Fine, irregular setal texture follows each leg's own longitudinal frame.
fibre_coord = vm('MULTIPLY', fibre_position, (1.55, 0.27, 0.31), -4)
fibre_coord = vm('ADD', fibre_coord, vm('SCALE', warp_vector, 0.72, -3), -2)
setal_noise, _ = noise(fibre_coord, 0.96, 1.7, 0.57, 0.29, -1,
                       "Short brown setae")
setae = times(hair, smooth(setal_noise, 0.505, 0.692, 0), 1)
setae = times(setae, smooth(mottle, 0.29, 0.62, 1), 2)
color = mix_color(color, (0.079, 0.032, 0.012),
                  times(setae, 0.82, 3), 15, "Setal edge")

# Soft-tissue rust staining and restrained mud accumulation.
neutral = invert(smooth(add(shell, limb, 0), 0.08, 0.66, 1), 2)
stain = times(neutral, smooth(broad, 0.545, 0.76, 2), 3)
stain = times(stain, smooth(mottle, 0.38, 0.68, 3), 4)
stain = times(stain, grain, 5)
color = mix_color(color, (0.277, 0.110, 0.033),
                  times(stain, 0.32, 6), 16, "Faint ventral rust stains")
mud_mask = times(mud, smooth(mottle, 0.24, 0.71, 2), 3)
color = mix_color(color, (0.076, 0.049, 0.021),
                  times(mud_mask, 0.49, 4), 17, "Sediment in recesses")

# A single irregular, tapered old scar crosses the left branchial lobe.
# Its finite envelope produces soft ends without repeated scratch motifs.
scar_x = add(X, 27.8, -3)
scar_y = add(Y, 8.2, -3)
scar_axis = add(scar_y, times(scar_x, 0.47, -2), -1)
scar_curve = times(times(scar_x, scar_x, -2), 0.018, -1)
scar_axis = sub(scar_axis, scar_curve, 0)
scar_axis = add(scar_axis, times(sub(mottle, 0.5, -1), 1.20, 0), 1)
scar_width = invert(smooth(absolute(scar_axis, 2), 0.35, 1.42, 3), 4)
scar_end = invert(smooth(absolute(scar_x, 1), 6.45, 10.0, 2), 3)
scar = times(times(scar_width, scar_end, 5), shell, 6)
scar = times(scar, smooth(Z, 38.0, 45.0, 5), 7)
color = mix_color(color, (0.325, 0.172, 0.072),
                  times(scar, 0.73, 8), 18, "Healed branchial scar")

# Broad, worn scuffs are confined to the exposed high surfaces.
scuff_coord = vm('MULTIPLY', warped, (0.092, 0.34, 0.168), 1)
scuff_noise, _ = noise(scuff_coord, 1.0, 2.3, 0.58, 0.47, 2,
                       "Weathered chitin abrasions")
scuff = smooth(scuff_noise, 0.623, 0.764, 3)
scuff = times(scuff, smooth(warp, 0.48, 0.70, 3), 4)
scuff = times(scuff, high, 5)
scuff = times(scuff, maximum_of(shell, limb, 5), 6)
color = mix_color(color, (0.392, 0.218, 0.096),
                  times(scuff, 0.49, 7), 19, "Dull old scuffs")

# The distal colour boundary is a noisy tissue transition, not a band.
boundary = add(distal, times(sub(mottle, 0.5, 0), 0.26, 1), 2)
boundary = add(boundary, times(sub(fine, 0.5, 1), 0.075, 2), 3)
dark_tip = smooth(boundary, 0.398, 0.463, 4, "Irregular black claw boundary")
horn_color = mix_color((0.009, 0.0047, 0.0030), (0.046, 0.016, 0.007),
                       smooth(mottle, 0.22, 0.77, 4), 5, "Dark horn")
horn_color = mix_color(horn_color, (0.006, 0.0036, 0.0026),
                       times(smooth(distal, 0.50, 0.95, 5), 0.64, 6), 7)
color = mix_color(color, horn_color, dark_tip, 20, "Blackened chela fingers")

# Two biological granule sizes. Coarser, raised granules become prominent
# over the gastric, cardiac and branchial regions.
grain_d, grain_rgb = voronoi(warped, 0.91, -1, "Raised shell granules")
grain_random, _, _ = separate(grain_rgb, 0)
grain_radius = add(0.17, times(grain_random, 0.20, 1), 2)
grain_edge = sub(grain_d, grain_radius, 3)
granules = invert(smooth(grain_edge, -0.13, 0.16, 4), 5)
coarse_amount = times(high, shell, 3)
coarse_amount = add(0.13, times(coarse_amount, 0.77, 4), 5)
granule_height = times(granules, coarse_amount, 6)
micro_height = add(times(fine, 0.51, 4), times(pore, 0.32, 4), 5)
height = add(micro_height, times(granule_height, 0.64, 7), 8)
height = add(height, times(setae, 0.30, 7), 9)
height = sub(height, times(scar, 0.31, 8), 10)
height = sub(height, times(scuff, 0.15, 8), 11)
height = times(height, grain, 12)

bump = node("ShaderNodeBump", "Wet granular cuticle", 21)
put(bump.inputs["Strength"], 0.72)
put(bump.inputs["Distance"], 0.00031)
put(bump.inputs["Height"], height)

# Broken wet highlights, with softer reflections in recesses and on scars.
roughness = add(rough_base, times(sub(mottle, 0.5, 4), 0.154, 5), 6)
roughness = add(roughness, times(sub(fine, 0.5, 5), 0.081, 6), 7)
roughness = add(roughness, times(mud_mask, 0.115, 6), 8)
roughness = add(roughness, times(scar, 0.114, 8), 9)
roughness = add(roughness, times(scuff, 0.072, 8), 10)
roughness = add(roughness, times(setae, 0.119, 7), 11)
roughness = sub(roughness, times(dark_tip, 0.048, 8), 12)
roughness = sub(roughness, times(granule_height, 0.035, 8), 13)
roughness = maximum_of(roughness, 0.105, 14)
roughness = math_node('MINIMUM', roughness, 0.61, 15)

bsdf = node("ShaderNodeBsdfPrincipled", "Jonah crab wet chitin", 23)
put(bsdf.inputs["Base Color"], color)
put(bsdf.inputs["Metallic"], 0.0)
put(bsdf.inputs["Roughness"], roughness)
put(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Surface", 25)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

mesh.update()
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 9500
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
