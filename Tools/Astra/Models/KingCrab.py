import bpy
import bmesh
import mathutils
import math
import random

# KingCrab
# Continuous, closed anatomical mesh. Construction dimensions are millimetres.
# The finished object uses metre coordinates and a single bakeable material.

random.seed(713928)
rng = random.Random(713928)
V = mathutils.Vector
pi = math.pi
sin = math.sin
cos = math.cos

P = []
F = []
pigment = []
finish = []
detail = []
normal_hints = {}
spine_tips = set()
spine_bases = {}
scuff_sites = []


# ---------------------------------------------------------------------------
# Pigmentation
# ---------------------------------------------------------------------------

def linear(c):
    c = max(0.0, min(1.0, c / 255.0))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(c):
    return tuple(linear(v) for v in c)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def vary(c, amount):
    d = rng.uniform(-amount, amount)
    return tuple(max(1.0, min(254.0, x + d + rng.uniform(-1.3, 1.3)))
                 for x in c)


wine = (91, 31, 37)
burgundy = (99, 32, 36)
brown = (83, 38, 29)
plum = (72, 32, 43)
oxblood = (113, 37, 29)
brick = (130, 45, 31)
red = (143, 50, 32)
rust = (152, 63, 38)
root_red = (167, 63, 39)
joint = (91, 45, 38)
joint_dark = (65, 34, 32)
tan = (173, 121, 77)
ochre = (200, 153, 96)
ventral = (197, 161, 108)
cream = (222, 193, 145)
ivory = (228, 207, 164)
horn = (48, 31, 28)
horn_tip = (27, 21, 23)
spine_dark = (60, 28, 29)
eye_black = (14, 13, 16)

# Relief, roughness, dorsal pigmentation.
SHELL = (1.0, 0.302, 1.0)
RIM = (0.97, 0.284, 0.95)
LEG = (0.95, 0.282, 0.84)
BELLY = (0.28, 0.352, 0.10)
JOINT = (0.48, 0.324, 0.34)
HORN = (0.20, 0.238, 0.17)
EYE = (0.008, 0.106, 0.008)


def vertex(p, color, surface=SHELL, variation=3.0,
           features=(0.0, 0.0, 0.0), normal=None):
    i = len(P)
    P.append(V(p))
    c = rgb(vary(color, variation) if variation else color)
    pigment.append(tuple(math.sqrt(x) for x in c))
    finish.append(tuple(surface))
    detail.append(tuple(features))
    if normal is not None:
        n = V(normal)
        if n.length_squared > 1.0e-12:
            normal_hints[i] = n.normalized()
    return i


def tri(a, b, c):
    assert a != b and b != c and c != a
    f = (a, b, c)
    F.append(f)
    return f


def quad(a, b, c, d):
    if (P[a] - P[c]).length_squared <= (P[b] - P[d]).length_squared:
        return [tri(a, b, c), tri(a, c, d)]
    return [tri(a, b, d), tri(b, c, d)]


def center(indices):
    return sum((P[i] for i in indices), V((0, 0, 0))) / len(indices)


def reflect(p, side):
    return V((p[0] * side, p[1], p[2]))


def cap(ring, tip):
    for i in range(len(ring)):
        tri(ring[i], ring[(i + 1) % len(ring)], tip)


def phase(n):
    return {3: -150.0, 4: -135.0, 6: -180.0}.get(n, -180.0)


def bridge(a, b):
    na, nb = len(a), len(b)
    result = []
    if na == nb:
        for i in range(na):
            j = (i + 1) % na
            result.extend(quad(a[i], a[j], b[j], b[i]))
        return result

    i, j = 0, 0
    while i < na or j < nb:
        ta = phase(na) + (i + 0.5) * 360.0 / na if i < na else 1.0e9
        tb = phase(nb) + (j + 0.5) * 360.0 / nb if j < nb else 1.0e9
        ai, bj = a[i % na], b[j % nb]
        if abs(ta - tb) < 1.0e-5:
            result.extend(quad(ai, a[(i + 1) % na], b[(j + 1) % nb], bj))
            i += 1
            j += 1
        elif ta < tb:
            result.append(tri(ai, a[(i + 1) % na], bj))
            i += 1
        else:
            result.append(tri(ai, b[(j + 1) % nb], bj))
            j += 1
    return result


def spine(face, direction, height, fraction, base_color=root_red,
          tip_color=spine_dark, weights=(0.34, 0.33, 0.33)):
    F.remove(face)
    origin = sum((P[i] * w for i, w in zip(face, weights)),
                 V((0, 0, 0)))
    axis = V(direction).normalized()
    base = []

    average_normal = sum(
        (normal_hints.get(i, axis) * w for i, w in zip(face, weights)),
        V((0, 0, 0)))
    if average_normal.length_squared < 1.0e-8:
        average_normal = axis.copy()
    average_normal.normalize()

    for i in face:
        p = origin.lerp(P[i], fraction)
        inherited = average_normal.lerp(
            normal_hints.get(i, average_normal), fraction).normalized()

        vi = vertex(
            p, base_color, (0.75, 0.282, 0.83), 4.0,
            (0.0, 0.82, 0.0), inherited)
        base.append(vi)
        spine_bases[vi] = (origin.copy(), axis.copy(), inherited.copy())

    for i in range(3):
        j = (i + 1) % 3
        quad(face[i], face[j], base[j], base[i])

    apex = vertex(
        origin + axis * height, tip_color, (0.28, 0.248, 0.45),
        2.0, (0.0, 0.0, 1.0), axis)
    spine_tips.add(apex)
    cap(base, apex)
    return apex


# ---------------------------------------------------------------------------
# Domed heart-shaped carapace and folded abdominal plate
# ---------------------------------------------------------------------------

outline = [
    (0,  -65, 74),
    (15, -62, 75),
    (31, -56, 73),
    (48, -47, 70),
    (65, -35, 68),
    (79, -20, 66),
    (89,  -1, 64),
    (93,  22, 63),
    (90,  47, 62),
    (79,  71, 63),
    (59,  91, 65),
    (31, 102, 66),
    (0,   93, 63),
]

low = []
rim = []
mantle = []
crown = []
apron_edge = []
apron = []

for k in range(24):
    j = k if k <= 12 else 24 - k
    s = 1 if k <= 12 else -1
    x, y, z = outline[j]
    x *= s

    if j not in (0, 12):
        x += rng.uniform(-0.72, 0.72)
        y += rng.uniform(-0.91, 0.91)
        z += rng.uniform(-0.85, 0.85)

    radial = V((x / 89.0, (y - 18.0) / 83.0, 0.0))
    radial.normalize()

    nlow = V((radial.x * 0.78, radial.y * 0.78, -0.63))
    nrim = V((radial.x, radial.y, 0.25))
    nmid = V((radial.x * 0.68, radial.y * 0.68, 0.76))

    low.append(vertex(
        (x * 0.883, 18.0 + (y - 18.0) * 0.883,
         38.7 + 1.7 * cos(k * pi / 12.0) + rng.uniform(-0.6, 0.6)),
        mix(ventral, tan, rng.uniform(0.10, 0.38)),
        (0.50, 0.329, 0.25), 4.5,
        (0.0, 0.0, 0.0), nlow))

    rim.append(vertex(
        (x, y, z),
        mix(oxblood, red, rng.uniform(0.16, 0.80)),
        RIM, 5.0, (0.0, 0.10, 0.0), nrim))

    bulge = 0.793 + 0.022 * sin(k * 0.91)
    mz = 83.6 + 3.6 * cos(k * pi / 12.0) + 1.35 * sin(k * 1.53)
    mantle.append(vertex(
        (x * bulge, 18.0 + (y - 18.0) * bulge, mz),
        mix(wine, oxblood, rng.uniform(0.12, 0.88)),
        SHELL, 5.5, normal=nmid))

for j in range(12):
    p = P[rim[2 * j]]
    x = p.x * (0.446 + 0.023 * sin(j * 1.7))
    y = 16.0 + (p.y - 16.0) * 0.465
    z = 99.3 + 1.9 * cos(j * pi / 6.0) + rng.uniform(-1.1, 1.1)
    n = V((x / 122.0, (y - 16.0) / 123.0, 1.0))

    crown.append(vertex(
        (x, y, z), mix(wine, brown, rng.uniform(0.0, 0.56)),
        SHELL, 5.5, normal=n))

    bx = p.x * 0.685
    by = 21.0 + (p.y - 18.0) * 0.70
    bz = 23.3 + 1.1 * cos(j * pi / 6.0)
    apron_edge.append(vertex(
        (bx, by, bz), mix(ochre, ventral, rng.random()),
        BELLY, 4.0, (0.28, 0.0, 0.0),
        (bx / 150.0, (by - 20.0) / 150.0, -1.0)))

    apron.append(vertex(
        (bx * 0.90, 23.0 + (by - 23.0) * 0.90,
         17.8 + 0.65 * cos(j * pi / 6.0)),
        mix(cream, ivory, rng.random()), BELLY, 3.5,
        (0.0, 0.0, 0.0),
        (bx / 320.0, (by - 20.0) / 320.0, -1.0)))

peak = vertex((-1.7, 11.5, 108.3), burgundy, SHELL, 3.0,
              normal=(0.0, -0.025, 1.0))
belly_center = vertex((0.0, 24.0, 16.5), cream, BELLY, 3.0,
                      normal=(0.0, 0.0, -1.0))

bridge(apron_edge, apron)
cap(apron, belly_center)

sockets = {}
rim_faces = {}
roof_faces = {}
central_faces = {}

for side in (1, -1):
    def ix(i):
        return (i * side) % 24

    def ic(i):
        return (i * side) % 12

    for i in range(12):
        a, b = ix(i), ix(i + 1)
        opening = [low[a], low[b], rim[b], rim[a]]

        if i in (0, 1, 3, 5, 6, 7):
            sockets[(side, i)] = opening
        else:
            quad(*opening)

        if i != 0:
            rim_faces[(side, i)] = tri(rim[a], rim[b], mantle[a])
        tri(rim[b], mantle[b], mantle[a])

    for j in range(6):
        a, b, c = ix(2 * j), ix(2 * j + 1), ix(2 * j + 2)
        u, v = ic(j), ic(j + 1)

        f0 = tri(mantle[a], mantle[b], crown[u])
        f1 = tri(mantle[b], crown[v], crown[u])
        f2 = tri(mantle[b], mantle[c], crown[v])
        roof_faces[(side, j)] = (f0, f1, f2)
        central_faces[(side, j)] = tri(crown[u], crown[v], peak)

        if j == 0:
            sockets[(side, "palp")] = [
                apron_edge[u], apron_edge[v], low[b], low[a]]
        else:
            tri(low[a], low[b], apron_edge[u])
            tri(low[b], apron_edge[v], apron_edge[u])

        tri(low[b], low[c], apron_edge[v])


# Sixteen uneven marginal spines.
rim_layout = {
    1: [
        (2, 10.4), (3, 8.8), (4, 13.5), (5, 10.0),
        (6, 15.0), (7, 11.5), (9, 14.0), (10, 10.5)
    ],
    -1: [
        (2, 11.5), (4, 10.2), (5, 13.5), (6, 11.2),
        (7, 14.9), (8, 9.5), (9, 12.0), (10, 11.7)
    ]
}

for side in (1, -1):
    for i, height in rim_layout[side]:
        f = rim_faces[(side, i)]
        p = center(f)
        radial = V((p.x / 86.0, (p.y - 18.0) / 82.0, 0.0)).normalized()
        d = radial * rng.uniform(0.93, 1.16)
        d += V((rng.uniform(-0.13, 0.13),
                rng.uniform(-0.13, 0.13),
                rng.uniform(0.63, 1.04)))
        spine(f, d, height, rng.uniform(0.43, 0.57),
              mix(root_red, rust, rng.random()), spine_dark,
              (0.404, 0.396, 0.20))


# Twelve dorsal spines. The central gastric group has a more upright habit.
for side in (1, -1):
    choices = (
        [(0, 2, 9.0), (1, 1, 12.8), (3, 0, 14.8), (4, 2, 11.1)]
        if side == 1 else
        [(0, 1, 10.4), (1, 2, 11.2), (2, 1, 13.8), (4, 1, 13.2)]
    )

    for j, which, height in choices:
        f = roof_faces[(side, j)][which]
        p = center(f)
        d = V((p.x / 110.0 + rng.uniform(-0.10, 0.10),
               (p.y - 17.0) / 125.0 + rng.uniform(-0.14, 0.14),
               1.0))
        spine(f, d, height, rng.uniform(0.31, 0.42),
              mix(red, root_red, 0.75), spine_dark)

    for j, height in ((1, 12.3), (4, 14.4)):
        f = central_faces[(side, j)]
        p = center(f)
        d = V((p.x / 122.0 + rng.uniform(-0.12, 0.12),
               (p.y - 18.0) / 125.0 + rng.uniform(-0.09, 0.13),
               1.0))
        spine(f, d, height + rng.uniform(-1.3, 1.3),
              rng.uniform(0.27, 0.36), root_red, spine_dark,
              (0.38, 0.38, 0.24))


# Normalize the entire spiny shell to its specified 190 x 170 mm envelope.
xmin = min(p.x for p in P)
xmax = max(p.x for p in P)
ymin = min(p.y for p in P)
ymax = max(p.y for p in P)

sx = 190.0 / (xmax - xmin)
sy = 170.0 / (ymax - ymin)


def shell_transform(p):
    return V(((p.x - xmin) * sx - 95.0,
              (p.y - ymin) * sy - 65.0,
              p.z))


P = [shell_transform(p) for p in P]

for i, (origin, axis, inherited) in list(spine_bases.items()):
    spine_bases[i] = (shell_transform(origin), axis, inherited)

for i, n in list(normal_hints.items()):
    normal_hints[i] = V((n.x / sx, n.y / sy, n.z)).normalized()

barnacle_face = roof_faces[(1, 1)][0]
barnacle_site = center(barnacle_face)
scuff_sites.append(center(roof_faces[(-1, 3)][1]))

# Short median rostrum.
beak_hole = [rim[0], rim[1], mantle[0], rim[23]]
beak_center = center(beak_hole)
beak_base = []

for i, index in enumerate(beak_hole):
    p = beak_center.lerp(P[index], 0.54) + V((0.0, -3.5, 0.9))
    beak_base.append(vertex(
        p, brick if i != 2 else rust, RIM, 3.0,
        (0.0, 0.34, 0.0)))

bridge(beak_hole, beak_base)
beak_tip = vertex((0.0, -84.2, 78.8), spine_dark,
                  (0.39, 0.246, 0.49), 2.0, (0.0, 0.0, 1.0))
spine_tips.add(beak_tip)
cap(beak_base, beak_tip)


# ---------------------------------------------------------------------------
# Anatomical limb sections
# ---------------------------------------------------------------------------

def frame(tangent, guide=None):
    t = V(tangent).normalized()
    if guide is None:
        u = V((-t.y, t.x, 0.0))
    else:
        u = V(guide)
        u -= t * u.dot(t)

    if u.length_squared < 1.0e-8:
        u = V((1.0, 0.0, 0.0))
        u -= t * u.dot(t)

    u.normalize()
    v = t.cross(u).normalized()
    return t, u, v


def path_tangent(path, i):
    if i == 0:
        return (path[1] - path[0]).normalized()
    if i == len(path) - 1:
        return (path[-1] - path[-2]).normalized()
    a = (path[i] - path[i - 1]).normalized()
    b = (path[i + 1] - path[i]).normalized()
    return (a + b).normalized()


def ring(side, position, tangent, width, height, n,
         top, bottom, surface=LEG, guide=None, twist=0.0,
         irregular=0.023, paint=None, seam=0.0, slope=0.0):
    t, u, v = frame(tangent, guide)
    c = V(position)
    result = []

    for i in range(n):
        angle = math.radians(phase(n) + 360.0 * i / n + twist)
        a, b = cos(angle), sin(angle)

        if n == 4:
            a *= 1.165
            b *= 1.165
        elif n == 6:
            b *= 1.095
        elif n == 3:
            a *= 1.10
            b *= 1.10

        a *= 1.0 + rng.uniform(-irregular, irregular)
        b *= 1.0 + rng.uniform(-irregular, irregular)

        p = c + u * (width * a) + v * (height * b)
        p += t * rng.uniform(-irregular, irregular) * min(width, height)

        radial = u * (a / max(width, 0.01)) + v * (b / max(height, 0.01))
        radial.normalize()
        radial = (radial - t * slope).normalized()

        if paint is not None:
            color, properties = paint(i, a, b)
        else:
            factor = max(0.0, min(1.0, 0.56 + 0.63 * b))
            color = mix(bottom, top, factor)
            properties = (
                surface[0] * (0.55 + 0.45 * factor),
                surface[1] + 0.035 * (1.0 - factor),
                surface[2] * (0.35 + 0.65 * factor))

        root_pigment = max(0.0, b) * 0.12
        result.append(vertex(
            reflect(p, side), color, properties, 3.5,
            (seam, root_pigment, 0.0), reflect(radial, side)))

    return result


def radius_slope(path, radii, index):
    if index == 0 or index == len(radii) - 1:
        return 0.0
    l = (path[index + 1] - path[index - 1]).length
    a = sum(radii[index - 1]) * 0.5
    b = sum(radii[index + 1]) * 0.5
    return max(-0.42, min(0.42, (b - a) / max(l, 0.01)))


def add_knee_spine(side, candidates, knee, outward, height):
    k = reflect(knee, side)
    d = reflect(outward, side).normalized()
    best = None
    best_score = -1.0e20

    for f in candidates:
        a, b, c = (P[i] for i in f)
        n = (b - a).cross(c - a)
        area = n.length
        if area < 1.0e-6:
            continue
        n.normalize()
        n *= side
        offset = center(f) - k
        score = (offset.dot(d) + 4.8 * n.dot(d)
                 + min(area, 180.0) * 0.008)
        if score > best_score:
            best = f
            best_score = score

    spine(best, d, height, rng.uniform(0.49, 0.58),
          root_red, spine_dark)


leg_layout = {
    -1: [
        ((132, -54, 108), (159, -76, 81),
         (155, -91, 30), (134, -122, 0)),
        ((145, 10, 114), (167, 15, 83),
         (162, 1, 32), (139, -34, 0)),
        ((120, 97, 101), (149, 121, 73),
         (158, 111, 31), (141, 76, 0)),
    ],
    1: [
        ((128, -51, 105), (157, -68, 84),
         (165, -88, 32), (139, -117, 0)),
        ((149, 4, 110), (168, 17, 85),
         (165, 22, 33), (151, -17, 0)),
        ((124, 94, 100), (148, 124, 79),
         (158, 124, 32), (154, 86, 0)),
    ]
}


def walking_leg(side, number, data):
    opening = sockets[(side, 5 + number)]
    root = center(opening)
    root.x *= side

    knee, wrist, ankle, toe = [V(q) for q in data]
    d0 = (knee - root).normalized()
    d1 = (wrist - knee).normalized()
    d2 = (ankle - wrist).normalized()
    d3 = (toe - ankle).normalized()

    breadth = (1.025, 1.0, 0.935)[number] * rng.uniform(0.985, 1.025)
    sweep = V((-d0.y, d0.x, 0.0)).normalized()
    bow = V((3.3, -1.5 + number * 0.9, 1.9))

    path = [
        root.lerp(knee, 0.175) + V((6.2, 0.0, -3.6)),
        root.lerp(knee, 0.35) + bow,
        root.lerp(knee, 0.625) + bow * 0.77,
        knee - d0 * 12.4,
        knee,
        knee.lerp(wrist, 0.415),
        wrist,
        wrist.lerp(ankle, 0.235),
        ankle - d2 * 5.8,
        ankle + d3 * 2.4,
        ankle.lerp(toe, 0.535) + V((2.0, 0.3, -2.5))
    ]

    radii = [
        (8.8, 9.6),
        (12.4, 13.8),
        (10.8, 12.1),
        (7.8, 8.5),
        (11.7, 12.3),
        (9.0, 9.7),
        (6.6, 7.3),
        (8.2, 9.2),
        (4.4, 4.9),
        (5.9, 6.4),
        (3.2, 3.7)
    ]

    upper = [
        joint, red, oxblood, joint_dark, brick, oxblood,
        joint_dark, rust, joint_dark, brick, horn
    ]
    inner = [
        ventral, ivory, cream, tan, ochre, cream,
        tan, ivory, ochre, cream, (103, 72, 50)
    ]
    seams = [0.68, 0.0, 0.0, 1.0, 0.0, 0.0,
             0.95, 0.0, 0.92, 0.0, 0.0]

    extended = [root] + path + [toe]
    prev = opening
    guide = sweep
    knuckle_faces = []
    twist_start = rng.uniform(3.5, 10.5)
    twist_offsets = [0, 2, 5, 9, 15, 12, 8, 5, 2, 0, -3]

    for i, p in enumerate(path):
        tangent = path_tangent(extended, i + 1)

        current = guide - tangent * guide.dot(tangent)
        if current.length_squared < 0.01:
            current = sweep - tangent * sweep.dot(tangent)
        current.normalize()
        guide = current

        w, h = radii[i]
        properties = JOINT if i in (0, 3, 6, 8) else LEG
        if i == 10:
            properties = HORN

        r = ring(
            side, p, tangent, w * breadth, h * breadth, 4,
            upper[i], inner[i], properties, guide=guide,
            twist=twist_start + twist_offsets[i],
            irregular=0.028, seam=seams[i],
            slope=radius_slope(path, radii, i))

        fs = bridge(prev, r)
        if i in (4, 5):
            knuckle_faces.extend(fs)
        prev = r

    end = vertex(reflect(toe, side), horn_tip, HORN, 1.0,
                 (0.0, 0.0, 1.0), reflect(d3, side))
    cap(prev, end)

    d = V((0.67, d0.y * 0.92 + rng.uniform(-0.14, 0.14), 1.0))
    add_knee_spine(side, knuckle_faces, knee, d, rng.uniform(10.1, 13.0))


for side in (-1, 1):
    for number, data in enumerate(leg_layout[side]):
        walking_leg(side, number, data)


# ---------------------------------------------------------------------------
# Chelipeds with a larger right crusher and smaller left cutter
# ---------------------------------------------------------------------------

def tooth_between(a, b, slot, direction, depth, color):
    i, j = slot, (slot + 1) % 4
    corners = [a[i], a[j], b[j], b[i]]
    indices = set(corners)
    old = [f for f in F if set(f).issubset(indices)]
    assert len(old) == 2

    for f in old:
        F.remove(f)

    d = V(direction).normalized()
    p = center(corners) + d * depth
    p += (P[b[i]] - P[a[i]]) * 0.08

    tip = vertex(p, color, (0.22, 0.263, 0.14), 1.5,
                 (0.0, 0.0, 0.23), d)
    for k in range(4):
        tri(corners[k], corners[(k + 1) % 4], tip)


def digit(side, opening, centers, radii, tip, upper, big):
    centers = [V(p) for p in centers]
    tip = V(tip)
    root = center(opening)
    root.x *= side
    path = [root] + centers + [tip]
    prev = opening
    rings = []

    for i, p in enumerate(centers):
        tangent = path_tangent(path, i + 1)
        w, h = radii[i]

        if upper:
            tops = [brick, oxblood, (77, 34, 29), horn]
            bottoms = [tan, (155, 101, 61), (79, 53, 40), horn]
        else:
            tops = [rust, (149, 78, 46), (82, 47, 32), horn]
            bottoms = [ivory, ochre, (128, 90, 57), (54, 38, 29)]

        r = ring(
            side, p, tangent, w, h, 4,
            tops[i], bottoms[i], LEG if i < 2 else HORN,
            twist=(-3.0 if upper else 3.0) + rng.uniform(-1.6, 1.6),
            irregular=0.021,
            slope=radius_slope(centers, radii, i))

        for vi in r:
            detail[vi] = (0.0, 0.0, (0.0, 0.06, 0.52, 0.94)[i])

        bridge(prev, r)
        rings.append(r)
        prev = r

    d = (tip - centers[-1]).normalized()
    end = vertex(reflect(tip, side), horn_tip, HORN, 1.0,
                 (0.0, 0.0, 1.0), reflect(d, side))
    cap(prev, end)

    if upper:
        tooth_between(rings[0], rings[1], 0, (0, 0, -1),
                      3.6 if big else 2.4, (126, 86, 52))
    else:
        tooth_between(rings[0], rings[1], 2, (0, 0, 1),
                      3.8 if big else 2.4, (169, 128, 83))
        tooth_between(rings[1], rings[2], 2, (0, 0, 1),
                      2.8 if big else 1.9, (101, 67, 42))


def claw(side):
    big = side == -1
    opening = sockets[(side, 3)]
    root = center(opening)
    root.x *= side

    if big:
        points = [
            (65, -45, 54),
            (79, -52, 61),
            (98, -65, 66),
            (106, -82, 54),
            (104, -95, 43),
            (95, -106, 39),
            (79, -114, 38),
            (59, -122, 38),
        ]
        radii = [
            (9.5, 10.2), (13.5, 14.1), (15.6, 16.0),
            (13.3, 13.7), (10.3, 11.0), (18.7, 24.6),
            (24.8, 32.7), (19.0, 27.3)
        ]
        lower = [
            (48, -126, 22), (34, -130, 19),
            (22, -134, 20), (13, -136, 24)
        ]
        lower_r = [(13.0, 13.5), (9.9, 10.4), (7.2, 7.6), (4.3, 4.6)]
        lower_tip = (8.5, -137.1, 29.0)
        upper = [
            (50, -124, 55), (37, -127, 56),
            (25, -130, 49), (17, -133, 40)
        ]
        upper_r = [(13.3, 14.2), (11.7, 12.2), (8.3, 9.2), (5.1, 5.4)]
        upper_tip = (12.0, -135.9, 32.0)
    else:
        points = [
            (64, -43, 53),
            (78, -49, 57),
            (97, -60, 60),
            (106, -75, 53),
            (104, -88, 44),
            (97, -97, 42),
            (85, -106, 40),
            (71, -114, 38),
        ]
        radii = [
            (8.1, 8.6), (10.8, 11.6), (12.4, 13.0),
            (10.8, 11.3), (8.1, 8.8), (13.0, 17.1),
            (16.6, 22.0), (12.4, 18.5)
        ]
        lower = [
            (62, -120, 27), (51, -126, 24),
            (40, -132, 24), (32, -137, 27)
        ]
        lower_r = [(8.2, 8.7), (6.4, 7.2), (4.9, 5.3), (3.1, 3.4)]
        lower_tip = (26.4, -140.8, 30.0)
        upper = [
            (64, -118, 50), (54, -123, 51),
            (43, -130, 47), (35, -135, 41)
        ]
        upper_r = [(8.6, 9.5), (7.6, 8.0), (5.8, 6.6), (3.5, 4.2)]
        upper_tip = (29.5, -139.0, 35.1)

    points = [V(p) for p in points]
    path = [root] + points + [V((43, -128, 38) if big else (57, -122, 38))]
    top_colors = [joint, brick, red, oxblood, joint_dark, red, oxblood, brick]
    low_colors = [tan, cream, ochre, tan, tan, cream, ivory, cream]
    seams = [0.67, 0.0, 0.10, 0.0, 1.0, 0.0, 0.0, 0.0]
    prev = opening

    for i, p in enumerate(points):
        tangent = path_tangent(path, i + 1)
        if i == 7:
            tangent.z = 0.0
            tangent.normalize()

        n = 4 if i < 5 else 6
        w, h = radii[i]

        def claw_paint(k, u, v):
            t = max(0.0, min(1.0, 0.54 + v * 0.63))
            if i >= 5 and abs(v) < 0.15:
                t = 0.83 if u > 0.0 else 0.61
            col = mix(low_colors[i], top_colors[i], t)
            if i in (0, 4):
                return col, JOINT
            return col, (0.54 + 0.42 * t, 0.312 - 0.045 * t,
                         0.28 + 0.58 * t)

        r = ring(
            side, p, tangent, w, h, n, top_colors[i], low_colors[i],
            LEG, twist=0.0 if n == 6 else 3.5,
            irregular=0.019, paint=claw_paint,
            seam=seams[i], slope=radius_slope(points, radii, i))

        fs = bridge(prev, r)
        if big and i == 7:
            visible = max(fs, key=lambda f: center(f).z - center(f).y * 0.25)
            scuff_sites.append(center(visible))
        prev = r

    lower_opening = [prev[1], prev[2], prev[3], prev[0]]
    upper_opening = [prev[0], prev[3], prev[4], prev[5]]

    digit(side, lower_opening, lower, lower_r, lower_tip, False, big)
    digit(side, upper_opening, upper, upper_r, upper_tip, True, big)


claw(-1)
claw(1)


# ---------------------------------------------------------------------------
# Ocular peduncles, antennules and folded mouthparts
# ---------------------------------------------------------------------------

for side in (-1, 1):
    offset = -0.7 if side == -1 else 0.6

    eye_open = sockets[(side, 1)]
    eye_path = [
        V((20.5, -65.7, 66.8)),
        V((22.4, -72.8, 75.6 + offset)),
        V((23.2, -77.0, 79.1 + offset)),
    ]
    eye_end = V((23.8, -79.9, 81.5 + offset))
    eye_root = center(eye_open)
    eye_root.x *= side
    extended = [eye_root] + eye_path + [eye_end]
    prev = eye_open

    for i, p in enumerate(eye_path):
        tangent = path_tangent(extended, i + 1)
        n = 4 if i == 0 else 6
        w, h = [(4.9, 5.0), (5.8, 5.7), (4.5, 4.4)][i]
        if i == 0:
            top, bottom, properties = brick, ochre, JOINT
        elif i == 1:
            top, bottom, properties = (23, 18, 18), (43, 30, 22), EYE
        else:
            top, bottom, properties = (11, 12, 15), eye_black, EYE

        r = ring(side, p, tangent, w, h, n,
                 top, bottom, properties, irregular=0.009,
                 slope=-0.26 if i == 2 else 0.0)
        bridge(prev, r)
        prev = r

    tip = vertex(reflect(eye_end, side), (12, 13, 15), EYE, 0.0,
                 normal=reflect((eye_end - eye_path[-1]).normalized(), side))
    cap(prev, tip)

    antenna_open = sockets[(side, 0)]
    if side == -1:
        antenna_path = [
            V((7.5, -66.3, 56.5)),
            V((11.7, -78.0, 60.6)),
            V((23.5, -93.7, 65.7))
        ]
        antenna_end = V((40.5, -106.0, 63.7))
    else:
        antenna_path = [
            V((7.2, -66.5, 57.1)),
            V((10.5, -78.6, 62.6)),
            V((21.4, -93.1, 68.6))
        ]
        antenna_end = V((37.1, -108.2, 72.0))

    root = center(antenna_open)
    root.x *= side
    extended = [root] + antenna_path + [antenna_end]
    prev = antenna_open

    for i, p in enumerate(antenna_path):
        tangent = path_tangent(extended, i + 1)
        radius = (3.25, 2.10, 1.20)[i]
        r = ring(side, p, tangent, radius, radius, 3,
                 (brick, rust, brown)[i], (tan, ochre, tan)[i],
                 (0.19, 0.281, 0.20), irregular=0.012)
        bridge(prev, r)
        prev = r

    tip = vertex(reflect(antenna_end, side), horn, HORN, 1.0,
                 normal=reflect((antenna_end - antenna_path[-1]).normalized(),
                                side))
    cap(prev, tip)

    palp_open = sockets[(side, "palp")]
    palp_path = [
        V((11.8, -55.5, 33.0)),
        V((11.2, -65.6, 36.4)),
        V((6.7, -70.0, 44.0 + offset))
    ]
    palp_end = V((3.7, -69.3, 50.8 + offset))
    root = center(palp_open)
    root.x *= side
    extended = [root] + palp_path + [palp_end]
    prev = palp_open

    for i, p in enumerate(palp_path):
        tangent = path_tangent(extended, i + 1)
        w, h = [(7.8, 6.1), (6.1, 5.5), (3.6, 4.3)][i]
        r = ring(side, p, tangent, w, h, 4,
                 (tan, brick, joint)[i], (cream, ivory, ochre)[i],
                 JOINT, irregular=0.017, seam=0.54 if i == 1 else 0.0)
        bridge(prev, r)
        prev = r

    tip = vertex(reflect(palp_end, side), joint_dark, JOINT, 1.5)
    cap(prev, tip)


# ---------------------------------------------------------------------------
# Envelope, contact plane and topology
# ---------------------------------------------------------------------------

xmin = min(p.x for p in P)
xmax = max(p.x for p in P)
ymin = min(p.y for p in P)
ymax = max(p.y for p in P)
zmin = min(p.z for p in P)
zmax = max(p.z for p in P)


def compress(value, inner, scale):
    a = abs(value)
    if a <= inner:
        return value
    return math.copysign(inner + (a - inner) * scale, value)


xs = min(1.0, 77.6 / max(77.6, max(abs(xmin), abs(xmax)) - 101.0))
ys = min(1.0, 40.0 / max(40.0, max(abs(ymin), abs(ymax)) - 109.0))
zs = min(1.0, 139.2 / max(0.001, zmax - zmin))


def envelope(p):
    return V((compress(p.x, 101.0, xs),
              compress(p.y, 109.0, ys),
              (p.z - zmin) * zs))


P = [envelope(p) for p in P]
barnacle_site = envelope(barnacle_site)
scuff_sites = [envelope(p) for p in scuff_sites]

offset = V((
    (min(p.x for p in P) + max(p.x for p in P)) * 0.5,
    (min(p.y for p in P) + max(p.y for p in P)) * 0.5,
    0.0))

for i, (origin, axis, inherited) in list(spine_bases.items()):
    spine_bases[i] = ((envelope(origin) - offset) * 0.001, axis, inherited)

P = [(p - offset) * 0.001 for p in P]
barnacle_site -= offset
scuff_sites = [p - offset for p in scuff_sites]

assert len(P) == 751
assert len(F) == 1498
assert max(p.x for p in P) - min(p.x for p in P) <= 0.360001
assert max(p.y for p in P) - min(p.y for p in P) <= 0.300001
assert max(p.z for p in P) <= 0.140001
assert abs(min(p.z for p in P)) < 1.0e-8

edges = {}
for f in F:
    for i in range(3):
        e = tuple(sorted((f[i], f[(i + 1) % 3])))
        edges[e] = edges.get(e, 0) + 1

assert all(v == 2 for v in edges.values())
assert len(P) - len(edges) + len(F) == 2

mesh = bpy.data.meshes.new("KingCrab")
mesh.from_pydata([tuple(p) for p in P], [], F)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

assert all(e.is_manifold for e in bm.edges)
assert all(f.calc_area() > 1.0e-12 for f in bm.faces)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if bm.calc_volume(signed=True) < 0.0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()

for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("KingCrab", mesh)
bpy.context.scene.collection.objects.link(obj)

for attr_name, values in (
        ("CuticlePigment", pigment),
        ("CuticleFinish", finish),
        ("CuticleDetail", detail)):
    attr = mesh.color_attributes.new(
        name=attr_name, type='FLOAT_COLOR', domain='POINT')
    for i, value in enumerate(values):
        attr.data[i].color = (*value, 1.0)


# Continuous anatomical normals prevent the inset spine footprints from
# producing radial star-shaped dents in the broad polished dorsal plates.
custom_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

for poly in mesh.polygons:
    face_normal = poly.normal.copy()
    cone_face = any(i in spine_tips for i in poly.vertices)

    for li in poly.loop_indices:
        vi = mesh.loops[li].vertex_index
        geom = mesh.vertices[vi].normal.copy()
        n = normal_hints.get(vi, geom).copy()

        if vi in spine_tips:
            n = n.lerp(face_normal, 0.76)
        elif vi in spine_bases:
            origin, axis, inherited = spine_bases[vi]
            if cone_face:
                radial = P[vi] - origin
                radial -= axis * radial.dot(axis)
                if radial.length_squared > 1.0e-14:
                    radial.normalize()
                    side_normal = (radial + axis * 0.35).normalized()
                    n = inherited.lerp(side_normal, 0.68)
                else:
                    n = inherited.lerp(face_normal, 0.55)
            else:
                n = inherited.copy()
        elif vi in normal_hints:
            n = n.lerp(geom, 0.12)

        if n.length_squared < 1.0e-12:
            n = face_normal.copy()
        n.normalize()

        if n.dot(face_normal) < 0.075:
            n += face_normal * (0.075 - n.dot(face_normal))
            n.normalize()

        custom_normals[li] = tuple(n)

mesh.normals_split_custom_set(custom_normals)
mesh.update()


# ---------------------------------------------------------------------------
# Single procedural wet-cuticle material
# ---------------------------------------------------------------------------

mat = bpy.data.materials.new("KingCrab_WildAtlantic")
mat.use_nodes = True
mat.diffuse_color = (*rgb(oxblood), 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()
columns = {}


def node(kind, label, column):
    n = nodes.new(kind)
    n.name = label
    n.label = label
    row = columns.get(column, 0)
    columns[column] = row + 1
    n.location = (column * 224.0, 600.0 - row * 305.0)
    n.width = 187
    return n


def plug(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def math_node(operation, a, b, label, column, clamp=False):
    n = node("ShaderNodeMath", label, column)
    n.operation = operation
    n.use_clamp = clamp
    plug(n.inputs[0], a)
    if b is not None:
        plug(n.inputs[1], b)
    return n.outputs[0]


def add(a, b, label="By hand", col=9):
    return math_node('ADD', a, b, label, col)


def sub(a, b, label, col):
    return math_node('SUBTRACT', a, b, label, col)


def mul(a, b, label="By hand", col=9):
    return math_node('MULTIPLY', a, b, label, col)


def vec(operation, a, b, label, col):
    n = node("ShaderNodeVectorMath", label, col)
    n.operation = operation
    plug(n.inputs[0], a)
    if operation == 'SCALE':
        plug(n.inputs["Scale"], b)
    elif b is not None:
        plug(n.inputs[1], b)
    if operation in {'DOT_PRODUCT', 'LENGTH', 'DISTANCE'}:
        return n.outputs["Value"]
    return n.outputs["Vector"]


def remap(value, lo, hi, out_lo, out_hi, label="By hand", col=9,
          interpolation='SMOOTHERSTEP'):
    n = node("ShaderNodeMapRange", label, col)
    n.data_type = 'FLOAT'
    n.interpolation_type = interpolation
    n.clamp = True
    plug(n.inputs["Value"], value)
    n.inputs["From Min"].default_value = lo
    n.inputs["From Max"].default_value = hi
    n.inputs["To Min"].default_value = out_lo
    n.inputs["To Max"].default_value = out_hi
    return n.outputs["Result"]


def blend_color(factor, a, b, label="By hand", col=9):
    n = node("ShaderNodeMixRGB", label, col)
    n.blend_type = 'MIX'
    n.use_clamp = False
    plug(n.inputs[0], factor)
    plug(n.inputs[1], a)
    plug(n.inputs[2], b)
    return n.outputs[0]


def rgba(c):
    return (*rgb(c), 1.0)


def noise(coord, scale, depth, roughness, distortion, label, col):
    n = node("ShaderNodeTexNoise", label, col)
    n.noise_dimensions = '3D'
    plug(n.inputs["Vector"], coord)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = depth
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    if "Lacunarity" in n.inputs:
        n.inputs["Lacunarity"].default_value = 2.14
    return n.outputs["Fac"], n.outputs["Color"]


def cells(coord, scale, label, col):
    n = node("ShaderNodeTexVoronoi", label, col)
    n.voronoi_dimensions = '3D'
    n.feature = 'F1'
    n.distance = 'EUCLIDEAN'
    plug(n.inputs["Vector"], coord)
    n.inputs["Scale"].default_value = scale
    n.inputs["Randomness"].default_value = 1.0
    return n.outputs["Distance"], n.outputs["Color"]


def separate(value, label, col):
    n = node("ShaderNodeSeparateColor", label, col)
    n.mode = 'RGB'
    plug(n.inputs["Color"], value)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def attribute(name, label):
    n = node("ShaderNodeAttribute", label, 0)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Color"]


tex = node("ShaderNodeTexCoord", "Continuous object space", 0)
mm = vec('SCALE', tex.outputs["Object"], 1000.0,
         "Anatomical millimetres", 1)

pig = attribute("CuticlePigment", "Anatomical pigment")
surface = attribute("CuticleFinish", "Surface properties")
features = attribute("CuticleDetail", "Joint and horn masks")

relief, wet, dorsal = separate(surface, "Relief roughness dorsal", 1)
seam, root_pig, horn_mask = separate(features, "Seams roots horn", 1)
base = vec('MULTIPLY', pig, pig, "Pigment absorption", 1)

cloud, cloud_color = noise(mm, 0.019, 4.2, 0.63, 0.22,
                           "Deep burgundy chromatophores", 2)
marble, marble_color = noise(mm, 0.053, 3.6, 0.66, 0.31,
                             "Clotted red pigment", 2)
grain, grain_color = noise(mm, 0.245, 3.6, 0.64, 0.17,
                           "Fine cuticle grain", 2)
micro, micro_color = noise(mm, 1.12, 2.5, 0.61, 0.13,
                           "Microscopic skin texture", 2)

cloud_center = vec('SUBTRACT', cloud_color, (0.5, 0.5, 0.5),
                   "Broad vector variation", 3)
grain_center = vec('SUBTRACT', grain_color, (0.5, 0.5, 0.5),
                   "Fine vector variation", 3)

broad_warp = vec('SCALE', cloud_center, 6.8,
                 "Organic broad distortion", 4)
fine_warp = vec('SCALE', grain_center, 1.10,
                "Organic fine distortion", 4)
combined_warp = vec('ADD', broad_warp, fine_warp,
                    "Combined growth distortion", 5)
warped = vec('ADD', mm, combined_warp,
             "Irregular growth coordinates", 6)

# Deep plum and brown fields, with warmer irregular patches.
patch_field = add(mul(cloud, 0.77, "Broad pigment weight", 3),
                  mul(marble, 0.23, "Fine pigment weight", 3),
                  "Layered chromatophore field", 4)
patch = remap(patch_field, 0.415, 0.635, 0.0, 0.84,
              "Purple-brown regions", 5)
patch = mul(patch, dorsal, "Dorsal dark pigmentation", 6)
color = blend_color(patch, base, rgba((56, 27, 43)),
                    "Living burgundy shell", 7)

warm = remap(marble, 0.515, 0.716, 0.0, 0.47,
             "Irregular warmer areas", 4)
warm = mul(warm, dorsal, "Warm dorsal pigment", 5)
color = blend_color(warm, color, rgba((142, 66, 40)),
                    "Natural reddish brown", 8)

tone = remap(grain, 0.19, 0.81, 0.79, 1.16,
             "Fine uneven pigmentation", 4, 'LINEAR')
color = vec('SCALE', color, tone, "Fine pigment modulation", 9)

# By hand: dull brown film in places, so the red is never one even coat.
film = mul(remap(add(mul(grain, 0.6), mul(marble, 0.4)), 0.47, 0.64, 0.0, 0.46), dorsal)
color = blend_color(film, color, rgba((88, 58, 46)))

# Flexible cuticle around limb articulation, broken up by local grain.
joint_noise = remap(marble, 0.22, 0.75, -0.075, 0.075,
                    "Variation along articulations", 5, 'LINEAR')
joint_field = add(seam, joint_noise, "Irregular joint boundary", 6)
joint_mask = remap(joint_field, 0.69, 0.97, 0.0, 0.69,
                   "Narrow flexible joint membrane", 7)
color = blend_color(joint_mask, color, rgba((55, 30, 29)),
                    "Deep articulation pigment", 10)

root_mask = remap(root_pig, 0.16, 0.80, 0.0, 0.43,
                  "Warm calcified spine roots", 7)
color = blend_color(root_mask, color, rgba((165, 58, 34)),
                    "Pigmented spine roots", 11)

horn_field = add(horn_mask,
                 remap(grain, 0.20, 0.78, -0.065, 0.065,
                       "Worn horn boundary", 6, 'LINEAR'),
                 "Horn transition", 7)
horn_color = remap(horn_field, 0.53, 0.98, 0.0, 0.74,
                   "Dark claw and spine tips", 8)
color = blend_color(horn_color, color, rgba((32, 23, 23)),
                    "Dark horny cuticle", 12)

# Secondary spines and tubercles. Larger irregular cones are interrupted
# by low-growth patches and nested amongst finer pores.
distance, cell_color = cells(warped, 0.225,
                             "Secondary cuticle spines", 7)
cell_r, cell_g, cell_b = separate(cell_color, "Individual tubercles", 8)

growth, growth_color = noise(warped, 0.078, 3.7, 0.68, 0.39,
                             "Unequal colonies of tubercles", 7)
growth_density = remap(growth, 0.26, 0.56, 0.34, 1.0,
                       "Patchy spine density", 8)
keep = remap(cell_g, 0.08, 0.46, 0.10, 1.0,
             "Individual spine development", 9)
size = remap(cell_r, 0.0, 1.0, 0.62, 1.62,
             "Unequal spine size", 9, 'LINEAR')

distance = math_node('DIVIDE', distance, size,
                     "Variable tubercle footprint", 10)
cone = remap(distance, 0.012, 0.425, 1.0, 0.0,
             "Tapered minor spines", 11, 'SMOOTHSTEP')
cone_core = remap(distance, 0.012, 0.155, 1.0, 0.0,
                  "Tubercles with dark caps", 11)

growth_mask = mul(growth_density, keep, "Broken growth field", 10)
growth_mask = mul(growth_mask, relief, "Anatomical growth distribution", 11)
cone = mul(cone, growth_mask, "Scattered raised tubercles", 12)
cone_core = mul(cone_core, growth_mask, "Scattered horny points", 12)

color = blend_color(mul(cone, 0.81, "Warm tubercle roots", 13),
                    color, rgba((169, 67, 39)),
                    "Small reddish spine bases", 14)
color = blend_color(mul(cone_core, 0.91, "Pigmented tubercle tips", 13),
                    color, rgba((53, 28, 28)),
                    "Dark minor spine caps", 15)

# Independently scattered pits.
pit_coord = vec('ADD', warped, (31.73, -8.19, 44.86),
                "Offset pore coordinates", 7)
pit_distance, pit_color = cells(pit_coord, 0.48,
                                 "Scattered cuticle pores", 8)
pit_r, pit_g, pit_b = separate(pit_color, "Individual pore variation", 9)
pit_size = remap(pit_r, 0.0, 1.0, 0.70, 1.31,
                 "Variable pore size", 10, 'LINEAR')
pit_distance = math_node('DIVIDE', pit_distance, pit_size,
                         "Irregular pore footprint", 11)
pits = remap(pit_distance, 0.024, 0.267, 1.0, 0.0,
             "Soft recessed pits", 12)
pit_keep = remap(pit_b, 0.35, 0.86, 0.0, 1.0,
                 "Broken pore coverage", 10)
pits = mul(pits, pit_keep, "Scattered pore depth", 13)
pits = mul(pits, relief, "Porous anatomy", 14)

color = blend_color(mul(pits, 0.46, "Dark recessed pore pigment", 15),
                    color, rgba((54, 32, 28)),
                    "Brown cuticle pits", 16)

# Two soft-edged abrasions on exposed shell and crusher surfaces.
scuff_mask = None

for k, site in enumerate(scuff_sites):
    delta = vec('SUBTRACT', mm, tuple(site),
                "Abrasion position " + str(k + 1), 3)
    distortion = vec('SCALE', grain_center, 1.60 + 0.28 * k,
                     "Abrasion edge irregularity " + str(k + 1), 4)
    delta = vec('ADD', delta, distortion,
                "Abrasion coordinates " + str(k + 1), 5)

    if k == 0:
        axis = V((0.76, 0.59, 0.26)).normalized()
        radius, stretch = 3.25, 0.57
    else:
        axis = V((0.86, -0.31, 0.41)).normalized()
        radius, stretch = 2.9, 0.52

    along = vec('DOT_PRODUCT', delta, tuple(axis),
                "Abrasion direction " + str(k + 1), 6)
    axial = vec('SCALE', tuple(axis), along,
                "Abrasion axial component " + str(k + 1), 7)
    axial = vec('SCALE', axial, stretch,
                "Abrasion extent " + str(k + 1), 8)
    footprint = vec('SUBTRACT', delta, axial,
                    "Abrasion footprint " + str(k + 1), 9)
    dist = vec('LENGTH', footprint, None,
               "Abrasion distance " + str(k + 1), 10)
    mask = remap(dist, radius * 0.13, radius * 1.36, 1.0, 0.0,
                 "Feathered abrasion " + str(k + 1), 11)

    if scuff_mask is None:
        scuff_mask = mask
    else:
        scuff_mask = math_node('MAXIMUM', scuff_mask, mask,
                               "Isolated abrasions", 12)

scuff_break = remap(grain, 0.22, 0.72, 0.21, 0.79,
                    "Patchy exposed cuticle", 13)
scuff_mask = mul(scuff_mask, scuff_break, "Pale shell wear", 14)
color = blend_color(scuff_mask, color, rgba((197, 158, 116)),
                    "Exposed pale shell", 17)

# A small irregular acorn barnacle painted on a branchial plate.
barn_delta = vec('SUBTRACT', mm, tuple(barnacle_site),
                 "Barnacle local position", 3)
barn_warp = vec('SCALE', grain_center, 1.18,
                "Asymmetric mineral growth", 4)
barn_delta = vec('ADD', barn_delta, barn_warp,
                 "Eroded barnacle outline", 5)

ba, bb, bc = [P[i] for i in barnacle_face]
bn = (bb - ba).cross(bc - ba).normalized()
if bn.z < 0.0:
    bn.negate()
bu = (bb - ba).normalized()
bv = bn.cross(bu).normalized()

bx = vec('DOT_PRODUCT', barn_delta, tuple(bu),
         "Barnacle plate axis", 6)
by = vec('DOT_PRODUCT', barn_delta, tuple(bv),
         "Barnacle transverse axis", 6)
bz = vec('DOT_PRODUCT', barn_delta, tuple(bn),
         "Barnacle surface offset", 6)

bx2 = mul(bx, bx, "Calcium local X squared", 7)
by2 = mul(by, by, "Calcium local Y squared", 7)
by2 = mul(by2, 1.28, "Asymmetric barnacle", 8)
bz2 = mul(bz, bz, "Calcium depth squared", 7)
bd2 = add(bx2, by2, "Barnacle local extent", 9)
bd2 = add(bd2, mul(bz2, 2.25, "Calcium surface constraint", 8),
          "Local mineral footprint", 10)
bd = math_node('SQRT', bd2, None, "Barnacle radius", 11)

barn_outer = remap(bd, 3.29, 4.69, 1.0, 0.0,
                   "Chipped barnacle boundary", 12)
barn_wall = remap(bd, 1.47, 4.45, 1.0, 0.0,
                  "Sloping calcified plates", 12)
barn_center = remap(bd, 0.98, 2.03, 1.0, 0.0,
                    "Recessed operculum", 12)

slit_offset = mul(bx, 0.22, "Oblique plate seam", 8)
slit_line = sub(by, slit_offset, "Opercular seam axis", 9)
slit_abs = math_node('ABSOLUTE', slit_line, None,
                     "Plate seam distance", 10)
slit = remap(slit_abs, 0.10, 0.54, 1.0, 0.0,
             "Soft opercular opening", 11)
slit = mul(slit, barn_center, "Recessed barnacle slit", 13)

calcium_tone = remap(micro, 0.19, 0.79, 0.0, 1.0,
                     "Uneven calcite grain", 13)
calcium = blend_color(calcium_tone, rgba((139, 121, 98)),
                      rgba((223, 212, 179)), "Weathered ivory calcium", 14)

color = blend_color(barn_outer, color, calcium,
                    "Painted mineral wall", 18)
color = blend_color(barn_center, color, rgba((126, 109, 85)),
                    "Barnacle opercular plates", 19)
color = blend_color(slit, color, rgba((49, 40, 33)),
                    "Barnacle aperture", 20)

# Normal field. Relief stays within the shader for the texture bake.
grain_h = sub(grain, 0.5, "Centered fine grain", 12)
grain_h = mul(grain_h, 0.20, "Soft chitin grain", 13)
micro_h = sub(micro, 0.5, "Centered microscopic grain", 12)
micro_h = mul(micro_h, 0.070, "Fine skin relief", 13)

fine_h = add(grain_h, micro_h, "Combined fine relief", 14)
fine_h = mul(fine_h, relief, "Anatomical fine relief", 15)

cone_h = mul(cone, 1.55, "Minor spine elevation", 15)
pit_h = mul(pits, 0.124, "Cuticle pit depth", 15)
height = add(fine_h, cone_h, "Combined tubercle relief", 16)
height = sub(height, pit_h, "Pitted cuticle", 17)
height = sub(height, mul(scuff_mask, 0.048, "Abraded depth", 16),
             "Worn cuticle relief", 18)
height = sub(height, mul(joint_mask, 0.112, "Joint recess", 16),
             "Joint membrane relief", 19)

barn_h = mul(barn_wall, 1.12, "Calcified wall elevation", 14)
barn_recess = mul(barn_center, 0.27, "Opercular recess", 14)
barn_h = sub(barn_h, barn_recess, "Raised calcium plates", 15)
barn_h = sub(barn_h, mul(slit, 0.21, "Aperture depth", 14),
             "Plate incision", 16)
barn_grain = mul(micro_h, barn_outer, "Calcite texture", 15)
barn_h = add(barn_h, barn_grain, "Mineral relief", 17)
height = add(height, barn_h, "Complete cuticle normal source", 20)

bump = node("ShaderNodeBump", "Wet chitin and calcium normals", 22)
bump.inputs["Strength"].default_value = 1.0
bump.inputs["Distance"].default_value = 0.00185
plug(bump.inputs["Height"], height)

# Unequal moisture, low-gloss flexible joints and matte pores.
wet_field = remap(marble, 0.22, 0.78, -0.056, 0.074,
                  "Uneven surface water", 13, 'LINEAR')
wet_field = mul(wet_field, relief, "Wet anatomical variation", 14)
roughness = add(wet, wet_field, "Local wet roughness", 15)
# By hand: a damp, rough shell with a few standing wet patches, not an even lacquer.
damp = remap(add(mul(cloud, 0.55), mul(grain, 0.45)), 0.40, 0.58, 0.27, 0.07)
roughness = add(roughness, mul(damp, relief))
roughness = add(roughness, mul(pits, 0.225, "Matte pores", 16),
                "Pitted roughness", 17)
roughness = add(roughness, mul(scuff_mask, 0.108, "Weathered areas", 16),
                "Abraded roughness", 18)
roughness = add(roughness, mul(joint_mask, 0.074, "Softer membranes", 16),
                "Joint roughness", 19)
roughness = add(roughness, mul(barn_outer, 0.187, "Dull mineral surface", 16),
                "Calcium roughness", 20)
roughness = math_node('MAXIMUM', roughness, 0.097,
                      "Preserve wet eye reflections", 21)
roughness = math_node('MINIMUM', roughness, 0.635,
                      "Limit recessed roughness", 22)

bsdf = node("ShaderNodeBsdfPrincipled", "Living Atlantic king crab", 24)
bsdf.inputs["Metallic"].default_value = 0.0
plug(bsdf.inputs["Base Color"], color)
plug(bsdf.inputs["Roughness"], roughness)
plug(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "KingCrab surface", 25)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == 1498
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
