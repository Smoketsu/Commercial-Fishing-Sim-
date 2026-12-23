import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(472903)
rng = random.Random(472903)

pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

MAX_TRIANGLES = 9000

# Construction coordinates are in millimetres.

verts = []
faces = []
pigments = []
zones = []
finishes = []
spine_patches = []

BRICK = (0.168, 0.042, 0.032)    # by hand: living colours, duller and more purple
WINE = (0.104, 0.027, 0.032)
PLUM = (0.078, 0.025, 0.036)
RUSSET = (0.205, 0.062, 0.035)
CHESTNUT = (0.166, 0.035, 0.020)
ROOT = (0.115, 0.021, 0.019)
HORN = (0.394, 0.221, 0.108)
WORN = (0.566, 0.396, 0.229)
CREAM = (0.639, 0.482, 0.271)
PALE = (0.765, 0.657, 0.449)
OCHRE = (0.384, 0.181, 0.057)
ORANGE = (0.392, 0.098, 0.021)
DARK = (0.038, 0.012, 0.008)
EYE = (0.0055, 0.0040, 0.0036)


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def mix(a, b, t):
    t = clamp(t)
    return tuple(a[i] * (1.0 - t) + b[i] * t for i in range(3))


def tint(c, t):
    return tuple(max(0.0, q * t) for q in c)


def unit(v, fallback=Z):
    v = Vector(v)
    if v.length_squared < 1.0e-12:
        return fallback.copy()
    return v.normalized()


def project(v, n):
    return v - n * v.dot(n)


def basis(direction, preference=Z):
    d = unit(direction)
    u = project(Vector(preference), d)
    if u.length_squared < 0.0001:
        u = project(X, d)
    if u.length_squared < 0.0001:
        u = project(Y, d)
    u.normalize()
    return u, d.cross(u).normalized()


def vert(p, color=BRICK, cream=0.0, net=0.0, hair=0.0, finish=0.0):
    i = len(verts)
    verts.append(Vector(p))
    pigments.append(tuple(color))
    zones.append((clamp(cream), clamp(net), clamp(hair)))
    finishes.append(float(finish))
    return i


def face(indices):
    f = tuple(indices)
    if len(f) >= 3 and len(set(f)) == len(f):
        faces.append(f)


def bridge(a, b):
    m = len(a)
    n = len(b)
    i = 0
    j = 0

    while i < m or j < n:
        aa = (i + 1) * n if i < m else 10**9
        bb = (j + 1) * m if j < n else 10**9

        if aa == bb:
            face((a[i % m], a[(i + 1) % m],
                  b[(j + 1) % n], b[j % n]))
            i += 1
            j += 1
        elif aa < bb:
            face((a[i % m], a[(i + 1) % m], b[j % n]))
            i += 1
        else:
            face((a[i % m], b[(j + 1) % n], b[j % n]))
            j += 1


def close_point(loop, point):
    for j in range(len(loop)):
        face((loop[j], loop[(j + 1) % len(loop)], point))


def center(loop):
    p = Vector((0.0, 0.0, 0.0))
    for i in loop:
        p += verts[i]
    return p / len(loop)


def winding(loop, n):
    c = center(loop)
    v = Vector((0.0, 0.0, 0.0))
    for j, i in enumerate(loop):
        v += (verts[i] - c).cross(verts[loop[(j + 1) % len(loop)]] - c)
    return 1.0 if v.dot(n) > 0.0 else -1.0


def ring(c, normal, tangent, radius, sides, color, cream=0.0,
         finish=0.0, orientation=1.0, squash=1.0, variation=0.0):
    n = unit(normal)
    u = unit(project(tangent, n), basis(n)[0])
    v = n.cross(u) * orientation
    indices = []
    for j in range(sides):
        a = tau * j / sides
        r = radius * rng.uniform(1.0 - variation, 1.0 + variation)
        p = c + (u * cos(a) + v * sin(a) * squash) * r
        indices.append(vert(p, tint(color, rng.uniform(0.955, 1.045)),
                            cream, 0.0, 0.0, finish))
    return indices


def triangles():
    return sum(len(f) - 2 for f in faces)


# --------------------------------------------------------------------
# Carapace
# --------------------------------------------------------------------

def width(q):
    return 93.0 * (1.0 + 0.183 * q - 0.134 * q * q)


def shield_xy(a, r=1.0):
    q = r * cos(a)
    return Vector((width(q) * r * sin(a), 6.0 + 78.0 * q))


def shield_r2(x, y):
    q = (y - 6.0) / 78.0
    return (x / width(q))**2 + q * q


def gauss(x, y, cx, cy, rx, ry):
    return exp(-((x - cx) / rx)**2 - ((y - cy) / ry)**2)


def shell_z(x, y):
    rr = shield_r2(x, y)
    ax = abs(x)

    floor = 77.0 + 23.2 * (1.0 - 0.71 * rr - 0.29 * rr**3)

    gastric = 18.5 * gauss(x, y, -0.8, -23.5, 23.8, 24.4)
    gastric += 3.4 * gauss(x, y, -0.4, -46.0, 12.2, 13.5)

    cardiac = 15.5 * gauss(x, y, 0.2, 22.5, 17.0, 18.0)
    cardiac += 2.1 * gauss(x, y, 0.0, 11.5, 12.2, 8.4)

    branchial = 18.0 * gauss(ax, y, 49.0, 19.0, 27.6, 32.5)
    branchial += 5.7 * gauss(ax, y, 42.0, -21.0, 20.0, 18.0)

    channel_x = 22.7 + 0.075 * (y + 7.0) + 2.6 * sin(y * 0.073)
    channel = -9.4 * exp(-((ax - channel_x) / 4.9)**2)
    channel *= exp(-((y - 4.0) / 39.0)**4)

    cervical_y = -0.7 - 0.0064 * x * x
    cervical = -8.6 * exp(-((y - cervical_y) / 4.1)**2)
    cervical *= exp(-(x / 58.0)**4)

    rear = -5.6 * exp(-((y - 43.5 + 0.0022 * x * x) / 4.1)**2)
    rear *= exp(-(x / 38.0)**4)

    asymmetric = 0.74 * sin(x * 0.083 + y * 0.036)
    asymmetric += 0.47 * sin(y * 0.116 - x * 0.051)
    asymmetric += 0.23 * sin(x * 0.193 + y * 0.131)

    return floor + gastric + cardiac + branchial + channel + cervical + rear + asymmetric


def shell_normal(x, y):
    e = 0.42
    dx = (shell_z(x + e, y) - shell_z(x - e, y)) / (2.0 * e)
    dy = (shell_z(x, y + e) - shell_z(x, y - e)) / (2.0 * e)
    return unit(Vector((-dx, -dy, 1.0)))


def shell_color(x, y):
    ax = abs(x)
    swollen = max(
        gauss(ax, y, 49.0, 19.0, 27.6, 32.5),
        gauss(x, y, 0.0, -23.5, 23.8, 24.4),
        gauss(x, y, 0.0, 22.5, 17.0, 18.0)
    )
    t = 0.53 + 0.20 * sin(x * 0.043 - y * 0.033)
    t += 0.15 * sin(y * 0.105 + x * 0.027)
    c = mix(WINE, BRICK, t)
    c = mix(c, PLUM, 0.43 * swollen)
    c = mix(c, RUSSET, 0.18 * shield_r2(x, y))
    channel_x = 22.7 + 0.075 * (y + 7.0) + 2.6 * sin(y * 0.073)
    groove = max(exp(-((ax - channel_x) / 6.0)**2) * exp(-((y - 4.0) / 39.0)**4),
                 exp(-((y + 0.7 + 0.0064 * x * x) / 5.2)**2) * exp(-(x / 58.0)**4),
                 0.8 * exp(-((y - 43.5 + 0.0022 * x * x) / 5.2)**2) * exp(-(x / 38.0)**4))
    c = mix(c, (0.046, 0.020, 0.017), 0.62 * groove)    # by hand: grime settles in the grooves
    return tint(c, rng.uniform(0.935, 1.065))


def shell_spine(loop, c, normal, lean, radius, height, rim=False):
    n = unit(normal)
    direction = unit(project(Vector(lean), n), basis(n)[0])
    tangent = unit(project(verts[loop[0]] - c, n), basis(n)[0])
    orient = winding(loop, n)

    sides = len(loop)
    if rim:
        sides = 5 if height > 7.3 else 4

    drift = height * rng.uniform(0.27, 0.44)
    last = loop

    if rim or height > 7.2:
        shoulder = ring(
            c + n * (height * 0.17) + direction * (drift * 0.055),
            unit(n + direction * 0.18),
            tangent, radius * 0.78, sides,
            tint(ROOT, rng.uniform(0.87, 1.14)),
            0.0, 0.018, orient, rng.uniform(0.90, 1.0), 0.075
        )
        bridge(last, shoulder)
        last = shoulder

    if not rim or height >= 6.1:
        neck = ring(
            c + n * (height * 0.54) + direction * (drift * 0.32),
            unit(n + direction * 0.38),
            tangent, radius * (0.37 if height > 6.0 else 0.43),
            sides, mix(ROOT, HORN, 0.24),
            0.05, 0.022, orient, 0.93, 0.065
        )
        bridge(last, neck)
        last = neck

    tip_c = c + n * height + direction * drift

    if height >= 6.8:
        crown = ring(
            tip_c, unit(n + direction * 0.56), tangent,
            max(0.43, radius * 0.145), 3,
            mix(HORN, WORN, rng.uniform(0.43, 0.83)),
            0.55, 0.070, orient, 0.87, 0.085
        )
        bridge(last, crown)
        face(crown)
    else:
        tip = vert(tip_c, mix(HORN, WORN, 0.53),
                   0.57, 0.0, 0.0, 0.065)
        close_point(last, tip)


RIM_COUNT = 36
INNER_RADIUS = 0.862

angles = [
    tau * (i - 0.5) / RIM_COUNT + rng.uniform(-0.014, 0.014)
    for i in range(RIM_COUNT)
]
boundary_xy = [shield_xy(a, INNER_RADIUS) for a in angles]

# The three paired rows at the beginning belong to the cardiac plate.
spine_layout = [
    (8.2, 10.0, 4.9, 8.6),
    (11.0, 22.7, 5.3, 10.5),
    (7.4, 35.2, 4.0, 6.0),

    (7.6, -45.2, 4.7, 7.9),
    (15.6, -33.1, 5.1, 8.8),
    (6.8, -22.3, 5.8, 11.4),
    (14.8, -10.7, 4.8, 7.3),

    (24.0, -47.0, 3.9, 5.0),
    (35.0, -35.0, 4.9, 8.1),
    (48.0, -26.0, 3.7, 4.0),
    (32.7, -18.2, 4.3, 4.8),
    (55.3, -10.8, 5.4, 9.8),
    (39.2, -2.7, 4.8, 5.8),
    (65.5, 4.7, 4.3, 5.0),
    (47.5, 13.4, 5.7, 10.1),
    (31.0, 22.3, 3.8, 4.4),
    (64.1, 25.8, 4.9, 7.2),
    (46.7, 35.1, 4.3, 5.2),
    (28.9, 45.2, 4.9, 6.7),
    (40.8, 54.3, 3.3, 3.2)
]

spine_specs = []
for k, (xx, yy, rr, hh) in enumerate(spine_layout):
    for sign in (-1, 1):
        x = sign * xx + rng.uniform(-1.05, 1.05)
        y = yy + rng.uniform(-1.15, 1.15)
        r = rr * rng.uniform(0.91, 1.055)
        h = hh * rng.uniform(0.86, 1.06)

        if k in (9, 12, 15, 19) and rng.random() < 0.65:
            h *= 0.65

        while shield_r2(x, y) > 0.806**2:
            x *= 0.979
            y = 6.0 + (y - 6.0) * 0.979

        spine_specs.append([x, y, r, h])

for i, a in enumerate(spine_specs):
    for j in range(i):
        b = spine_specs[j]
        d = math.hypot(a[0] - b[0], a[1] - b[1])
        if a[2] + b[2] > d - 2.2:
            scale = max(0.4, (d - 2.2) / (a[2] + b[2]))
            a[2] *= scale
            b[2] *= scale

    for j in range(RIM_COUNT):
        p = boundary_xy[j]
        q = boundary_xy[(j + 1) % RIM_COUNT]
        e = q - p
        v = Vector((a[0], a[1])) - p
        d = abs(e.x * v.y - e.y * v.x) / e.length
        a[2] = min(a[2], max(1.55, d - 1.5))

samples = []
constraints = []
sample_indices = []
sample_owners = []


def add_sample(x, y, owner=-1):
    i = len(samples)
    samples.append(Vector((x, y)))
    col = shell_color(x, y)
    if owner >= 0:
        col = mix(col, ROOT, 0.49)
    sample_indices.append(vert((x, y, shell_z(x, y)), col))
    sample_owners.append(owner)
    return i


def constrain(loop):
    for i, a in enumerate(loop):
        constraints.append((a, loop[(i + 1) % len(loop)]))


boundary_ids = [add_sample(p.x, p.y) for p in boundary_xy]
constrain(boundary_ids)

root_ids = []

for index, (x, y, radius, height) in enumerate(spine_specs):
    sides = 6 if height > 9.0 else (5 if height > 5.6 else 4)
    phase = rng.uniform(-0.9, 0.9)
    ids = []

    for j in range(sides):
        a = phase + tau * j / sides
        r = radius * rng.uniform(0.925, 1.0)
        ids.append(add_sample(x + r * cos(a), y + r * sin(a), index))

    constrain(ids)
    root_ids.append(ids)


def extra_sample(x, y, separation=3.8):
    if shield_r2(x, y) > 0.835**2:
        return

    for cx, cy, radius, h in spine_specs:
        if (x - cx)**2 + (y - cy)**2 < (radius + 1.55)**2:
            return

    for p in samples:
        if (x - p.x)**2 + (y - p.y)**2 < separation**2:
            return

    add_sample(x, y)


support_start = len(samples)

for side in (-1, 1):
    for y in range(-43, 49, 7):
        x = 22.7 + 0.075 * (y + 7.0) + 2.6 * sin(y * 0.073)
        extra_sample(side * x, y, 3.1)
        extra_sample(side * (x + 5.7), y + 1.1, 3.3)

for x in range(-58, 59, 6):
    y = -0.7 - 0.0064 * x * x
    extra_sample(x, y, 3.15)
    extra_sample(x + 0.8, y - 5.3, 3.4)

for x in range(-35, 36, 7):
    extra_sample(x, 43.5 - 0.0022 * x * x, 3.3)

for y in range(-55, 66, 8):
    extra_sample(rng.uniform(-1.0, 1.0), y, 3.6)

attempts = 0
while len(samples) < support_start + 153 and attempts < 3000:
    attempts += 1
    extra_sample(rng.uniform(-80.0, 80.0),
                 rng.uniform(-59.0, 71.0), 6.2)

cdt = mathutils.geometry.delaunay_2d_cdt(
    samples, constraints, [], 0, 0.00001
)
out_points, out_edges, out_faces, original_vertices, original_edges, original_faces = cdt

point_map = {}
owner_map = {}

for i, p in enumerate(out_points):
    if original_vertices[i]:
        k = original_vertices[i][0]
        point_map[i] = sample_indices[k]
        owner_map[i] = sample_owners[k]
    else:
        point_map[i] = vert((p.x, p.y, shell_z(p.x, p.y)),
                            shell_color(p.x, p.y))
        owner_map[i] = -1


def inside_shield(x, y):
    p = Vector((x, y))
    sign = 0
    for j in range(RIM_COUNT):
        a = boundary_xy[j]
        b = boundary_xy[(j + 1) % RIM_COUNT]
        e = b - a
        v = p - a
        d = e.x * v.y - e.y * v.x

        if abs(d) < 0.00001:
            continue

        current = 1 if d > 0.0 else -1
        if sign and current != sign:
            return False
        sign = current

    return True


for f in out_faces:
    if len(f) < 3:
        continue

    owners = [owner_map[i] for i in f]
    if owners[0] >= 0 and all(k == owners[0] for k in owners):
        continue

    cx = sum(out_points[i].x for i in f) / len(f)
    cy = sum(out_points[i].y for i in f) / len(f)
    if inside_shield(cx, cy):
        face([point_map[i] for i in f])

for i, ids in enumerate(root_ids):
    x, y, radius, height = spine_specs[i]
    loop = [sample_indices[j] for j in ids]
    direction = Vector((
        0.019 * x + rng.uniform(-0.13, 0.13),
        0.012 * (y - 12.0) - 0.28 + rng.uniform(-0.14, 0.14),
        0.0
    ))
    shell_spine(loop, Vector((x, y, shell_z(x, y))),
                shell_normal(x, y), direction, radius, height)

inner = [sample_indices[i] for i in boundary_ids]
outer = []
outer_parameters = []

for i, a in enumerate(angles):
    next_a = angles[(i + 1) % RIM_COUNT]
    if i == RIM_COUNT - 1:
        next_a += tau

    mid = (a + next_a) * 0.5 + rng.uniform(-0.008, 0.008)

    for angle, radius, peak in (
        (a, rng.uniform(0.971, 0.985), False),
        (mid, rng.uniform(1.000, 1.016), True)
    ):
        p = shield_xy(angle, radius)
        if cos(angle) < -0.97:
            p.y -= 3.1 * exp(-(p.x / 15.0)**2)

        z = shell_z(p.x, p.y) + (0.65 if peak else -0.8)
        z += rng.uniform(-0.58, 0.58)
        col = mix(shell_color(p.x, p.y), RUSSET, 0.25)
        outer.append(vert((p.x, p.y, z), col))
        outer_parameters.append((angle, radius))

for i in range(RIM_COUNT):
    j = (i + 1) % RIM_COUNT
    loop = [
        outer[2 * i + 1],
        outer[(2 * i + 2) % (2 * RIM_COUNT)],
        inner[j], inner[i], outer[2 * i]
    ]

    a = outer_parameters[2 * i + 1][0]
    p = shield_xy(a, 0.933)
    c = Vector((p.x, p.y, shell_z(p.x, p.y) - 0.3))
    radial = unit(Vector((sin(a), cos(a), 0.0)))
    n = unit(radial * 0.69 + Z * 0.86)

    h = rng.uniform(4.1, 8.3)
    if i in (3, 7, 11, 15, 21, 25, 29, 33):
        h = rng.uniform(8.5, 11.5)
    if i in (0, 5, 13, 18, 23, 31):
        h *= 0.61

    shell_spine(loop, c, n, radial + Vector((0.0, -0.24, 0.0)),
                rng.uniform(3.7, 5.0), h, True)

skirt = []
for i, (a, radius) in enumerate(outer_parameters):
    p = shield_xy(a, radius * 0.978)
    z = 65.5 + 2.3 * cos(a) + 1.35 * sin(3.0 * a)
    z += rng.uniform(-0.65, 0.65)
    col = mix(CHESTNUT, RUSSET, rng.uniform(0.18, 0.61))
    skirt.append(vert((p.x, p.y, z), col, rng.uniform(0.13, 0.29)))
bridge(outer, skirt)

lower = []
for a in angles:
    p = shield_xy(a, 0.854 + rng.uniform(-0.008, 0.008))
    z = 48.2 + 1.9 * cos(a) + 1.1 * sin(3.0 * a)
    lower.append(vert((p.x, p.y, z), OCHRE, rng.uniform(0.66, 0.89)))
bridge(skirt, lower)

ventral = []
for i in range(18):
    a = angles[2 * i]
    p = shield_xy(a, 0.601)
    z = 36.1 + 1.9 * cos(a) + 0.65 * sin(4.0 * a)
    ventral.append(vert((p.x, p.y, z), CREAM, 0.93))
belly_from = len(faces)                                  # by hand: old bare belly, replaced further down
bridge(lower, ventral)

close_point(ventral, vert((1.2, 3.1, 34.0), CREAM, 0.96))
old_belly = set(range(belly_from, len(faces)))


# --------------------------------------------------------------------
# Continuous jointed limbs
# --------------------------------------------------------------------

def queue_spine(loop, outward, height, radius, lean, priority=0.0):
    spine_patches.append({
        "loop": list(loop),
        "normal": unit(outward),
        "height": height,
        "radius": radius,
        "lean": Vector(lean),
        "priority": height + priority + rng.uniform(-0.5, 0.5)
    })


class Bend:
    def __init__(self, a, p, b, radius):
        incoming = unit(p - a)
        outgoing = unit(b - p)
        self.angle = math.acos(clamp(incoming.dot(outgoing), -0.9999, 0.9999))
        self.axis = unit(incoming.cross(outgoing), X)
        self.incoming = incoming
        self.outgoing = outgoing

        cut = radius * math.tan(self.angle * 0.5)
        limit = 0.415 * min((p - a).length, (b - p).length)

        if cut > limit:
            radius *= limit / cut
            cut = limit

        self.radius = radius
        self.start = p - incoming * cut
        self.end = p + outgoing * cut
        self.pivot = self.start + self.axis.cross(incoming) * radius
        self.initial_radius = self.start - self.pivot

    def at(self, t):
        rot = mathutils.Quaternion(self.axis, self.angle * t)
        return self.pivot + rot @ self.initial_radius, unit(rot @ self.incoming)


def section(position, tangent, radius, joint=0.0,
            color=BRICK, flatten=0.81, hair=0.0):
    return (Vector(position), unit(tangent), radius, joint,
            color, flatten, hair)


def limb_rings(sections, sides=8, roll=0.0, arm=False):
    rings = []
    centers = []
    frames = []
    previous_t = None
    previous_u = None

    for k, (c, tangent, radius, joint, color, flatten, hair) in enumerate(sections):
        if previous_u is None:
            u, v = basis(tangent, Z)
        else:
            rot = previous_t.rotation_difference(tangent)
            u = unit(project(rot @ previous_u, tangent), basis(tangent)[0])
            v = tangent.cross(u).normalized()

        previous_t = tangent.copy()
        previous_u = u.copy()

        twist = roll * sin(pi * k / max(1, len(sections) - 1))
        u2 = u * cos(twist) + v * sin(twist)
        v2 = tangent.cross(u2).normalized()

        centers.append(c)
        frames.append((u2, v2, tangent))
        loop = []

        for j in range(sides):
            a = tau * j / sides - pi / sides
            ca, sa = cos(a), sin(a)
            irregular = rng.uniform(0.982, 1.018)
            p = c + (u2 * ca + v2 * sa * flatten) * (radius * irregular)

            dorsal = clamp(0.60 + ca * 0.56)
            col = mix(OCHRE, color, dorsal)
            col = mix(col, RUSSET, 0.06 * (1.0 + sin(0.75 * k + 1.3 * j)))

            pale = clamp(0.39 - 0.71 * ca + joint * (0.77 + 0.18 * ca))

            if joint > 0.90:
                col = mix(col, OCHRE, 0.65)
                pale = max(0.79, pale)

            if hair > 0.0:
                col = mix(col, color, 0.88)
                pale *= 1.0 - hair * 0.93

            loop.append(vert(p, tint(col, rng.uniform(0.95, 1.052)),
                             pale, 0.0, hair, 0.057 * joint))

        rings.append(loop)

    return rings, centers, frames


def connect_limb(rings, centers, frames, thorn_specs, arm=False):
    n = len(rings[0])
    selected = {}

    for k, edge, height, radius in thorn_specs:
        if k < 0 or k >= len(rings) - 1:
            continue
        front = 1 if frames[k][1].y < 0.0 else -1
        selected[(k, (edge * front) % n)] = (height, radius)

    for k in range(len(rings) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            loop = [
                rings[k][j], rings[k][j2],
                rings[k + 1][j2], rings[k + 1][j]
            ]

            if (k, j) not in selected:
                face(loop)
                continue

            h, r = selected[(k, j)]
            c = center(loop)
            mid = (centers[k] + centers[k + 1]) * 0.5
            direction = unit(centers[k + 1] - centers[k])
            outward = unit(project(c - mid, direction), frames[k][0])

            queue_spine(
                loop, outward, h * rng.uniform(0.86, 1.11),
                r * rng.uniform(0.91, 1.05),
                direction * rng.uniform(0.35, 0.85) + Vector((0, -0.25, 0.1)),
                0.75 if arm else 0.0
            )


def make_walking_leg(sign, row, size, coordinates):
    a, b, c, d, e = [Vector(p) for p in coordinates]

    ab = unit(b - a)
    bc = unit(c - b)
    cd = unit(d - c)
    de = unit(e - d)

    j1 = Bend(a, b, c, 18.7 * size)
    j2 = Bend(b, c, d, 16.0 * size)
    j3 = Bend(c, d, e, 11.6 * size)

    red = mix(BRICK, WINE, rng.uniform(0.12, 0.38))
    red2 = mix(red, RUSSET, 0.14)
    s = []

    def straight(p, t, r, joint=0.0, color=None, flatten=0.81, hair=0.0):
        s.append(section(p, t, r * size, joint, color or red, flatten, hair))

    def curved(bend, t, r, joint=0.0, color=None, flatten=0.81):
        p, direction = bend.at(t)
        straight(p, direction, r, joint, color, flatten)

    first = a - ab * 4.5
    u, v = basis(ab, Z)
    bow = u * rng.uniform(2.2, 3.7) + v * rng.uniform(-1.8, 1.8)

    straight(first, ab, 10.0, 0.46)
    straight(first.lerp(j1.start, 0.22) + bow * 0.62, ab, 13.7, 0.12)
    straight(first.lerp(j1.start, 0.49) + bow, ab, 12.8)
    straight(first.lerp(j1.start, 0.76) + bow * 0.63, ab, 12.0)

    curved(j1, 0.00, 13.9, 0.02)
    curved(j1, 0.27, 14.2, 0.18)
    curved(j1, 0.50, 9.0, 1.00, OCHRE, 0.89)
    curved(j1, 0.73, 12.6, 0.23, red2)
    curved(j1, 1.00, 12.8, 0.03, red2)

    straight(j1.end.lerp(j2.start, 0.49), bc, 11.35, 0.0, red2)

    curved(j2, 0.00, 12.3, 0.03, red2)
    curved(j2, 0.27, 12.1, 0.19, red2)
    curved(j2, 0.50, 7.6, 1.00, OCHRE, 0.90)
    curved(j2, 0.73, 10.3, 0.23)
    curved(j2, 1.00, 10.5, 0.03)

    outward = unit(Vector((sign, -0.12, 0.25)))
    straight(j2.end.lerp(j3.start, 0.34) + outward * 1.75,
             cd, 9.2, 0.0)
    straight(j2.end.lerp(j3.start, 0.69) + outward * 1.30,
             cd, 7.9, 0.0)

    curved(j3, 0.00, 8.7, 0.09)
    curved(j3, 0.27, 8.5, 0.24)
    curved(j3, 0.50, 5.1, 1.00, OCHRE, 0.88)
    curved(j3, 1.00, 6.8, 0.38, mix(RUSSET, OCHRE, 0.4), 0.79)

    tip_side = unit(Vector((-de.y, de.x, 0.0)), X)
    curve = tip_side * rng.uniform(-3.7, 3.7) + Z * rng.uniform(3.3, 4.7)
    tail = j3.end

    for t, radius, color, hair in (
        (0.29, 5.45, CHESTNUT, 0.22),
        (0.57, 3.88, (0.100, 0.029, 0.013), 0.54),
        (0.82, 2.22, DARK, 0.71)
    ):
        p = tail.lerp(e, t) + curve * sin(pi * t)
        tangent = unit(e - tail + curve * (pi * cos(pi * t)))
        straight(p, tangent, radius, 0.0, color, 0.76, hair)

    rings, centers, frames = limb_rings(
        s, 8, rng.uniform(-0.16, 0.16)
    )

    thorns = [
        (1, 0, 4.2, 3.5),
        (2, 0, 6.0, 3.8),
        (3, 0, 5.3, 3.5),
        (4, 0, 8.1, 3.7),
        (1, 1, 3.9, 3.0),
        (3, 1, 5.0, 3.3),
        (4, -1, 4.5, 3.3),

        (7, 0, 6.9, 3.6),
        (8, 1, 4.3, 2.9),
        (9, 0, 6.0, 3.3),
        (10, -1, 4.0, 2.7),

        (13, 0, 5.9, 3.2),
        (14, 1, 4.3, 2.7),
        (15, 0, 4.8, 2.9),
        (16, 1, 3.6, 2.4),
        (17, 0, 3.9, 2.3)
    ]

    if row == 2:
        thorns.pop(4)
    if sign == 1 and row == 1:
        thorns[1] = (2, -1, 5.2, 3.5)
    if sign == -1 and row == 0:
        thorns[-2] = (16, -1, 3.8, 2.6)

    face(rings[0])
    connect_limb(rings, centers, frames, thorns)
    close_point(rings[-1], vert(e, (0.022, 0.009, 0.006),
                                0.0, 0.0, 0.12, 0.055))


leg_poses = [
    (-1, 0, 1.045, [
        (-50, -29, 51), (-133, -64, 114),
        (-161, -81, 77), (-145, -105, 24), (-113, -128, 0.0)
    ]),
    (1, 0, 0.975, [
        (51, -26, 50), (136, -60, 111),
        (162, -75, 76), (147, -102, 23), (116, -123, 0.0)
    ]),
    (-1, 1, 1.020, [
        (-58, -1, 51), (-144, -8, 115),
        (-164, 12, 82), (-155, -16, 26), (-125, -48, 0.0)
    ]),
    (1, 1, 1.000, [
        (58, -3, 51), (147, -4, 113),
        (165, 13, 79), (156, -23, 24), (124, -53, 0.0)
    ]),
    (-1, 2, 0.925, [
        (-49, 34, 51), (-105, 103, 103),
        (-136, 124, 71), (-159, 80, 24), (-139, 39, 0.0)
    ]),
    (1, 2, 0.945, [
        (50, 33, 50), (108, 105, 106),
        (140, 123, 73), (160, 76, 23), (136, 35, 0.0)
    ])
]

for pose in leg_poses:
    make_walking_leg(*pose)


# --------------------------------------------------------------------
# Chelipeds and dentition
# --------------------------------------------------------------------

def make_arm_and_palm(sign, start, elbow, wrist, palm_end, size):
    d0 = unit(elbow - start)
    d1 = unit(wrist - elbow)
    d2 = unit(palm_end - wrist)

    scale = 0.78 + 0.22 * size
    bend1 = Bend(start, elbow, wrist, 18.9 * scale)
    bend2 = Bend(elbow, wrist, palm_end, 17.5 * scale)

    s = []

    def add(p, tangent, radius, joint=0.0, color=BRICK):
        s.append(section(p, tangent, radius * scale,
                         joint, color, 0.87))

    def curved(bend, t, r, joint=0.0, color=BRICK):
        p, tangent = bend.at(t)
        add(p, tangent, r, joint, color)

    root = start - d0 * 4.2
    add(root, d0, 10.3, 0.46)
    add(root.lerp(bend1.start, 0.29) + Z * 1.8, d0, 14.1, 0.07)
    add(root.lerp(bend1.start, 0.61) + Z * 2.1, d0, 13.5)
    curved(bend1, 0.0, 14.3)
    curved(bend1, 0.27, 14.2, 0.18)
    curved(bend1, 0.50, 9.2, 1.0, OCHRE)
    curved(bend1, 0.73, 13.7, 0.24)
    curved(bend1, 1.0, 14.0, 0.03)

    add(bend1.end.lerp(bend2.start, 0.48), d1, 12.6)

    curved(bend2, 0.0, 13.4, 0.03)
    curved(bend2, 0.27, 13.2, 0.18)
    curved(bend2, 0.50, 9.0, 1.0, OCHRE)
    curved(bend2, 0.76, 11.9, 0.26)

    rings, centers, frames = limb_rings(s, 8, sign * 0.08, True)
    face(rings[0])

    features = [
        (1, 0, 5.7, 3.5),
        (2, 0, 6.7, 3.9),
        (2, 1, 4.4, 3.2),
        (3, 0, 7.8, 3.8),
        (3, -1, 4.5, 3.3),
        (6, 0, 6.8, 3.7),
        (7, 1, 4.4, 3.0),
        (8, 0, 5.5, 3.5),
        (9, -1, 4.0, 2.9)
    ]
    connect_limb(rings, centers, frames, features, True)

    # A continuous wrist opens into the deep crushing palm.
    u, v = basis(d2, Vector((0.0, 0.32, 1.0)))
    target_u = frames[-1][0]
    roll_angle = math.atan2(target_u.dot(v), target_u.dot(u))

    profile = [
        (0.00, 0.57, 0.13),
        (0.16, 0.75, 0.04),
        (0.36, 0.93, 0.00),
        (0.57, 1.03, 0.00),
        (0.76, 1.00, 0.00),
        (0.92, 0.895, 0.02),
        (1.055, 0.69, 0.06),
        (1.145, 0.38, 0.13)
    ]

    palm_rings = []
    palm_centers = []
    palm_start = bend2.end
    n = 10

    for k, (t, radius, joint) in enumerate(profile):
        c = palm_start.lerp(palm_end, t)
        c += Vector((0.0, -2.75 * sin(pi * clamp(t)),
                     1.8 * sin(pi * clamp(t))))
        palm_centers.append(c)

        angle_shift = roll_angle * (1.0 - clamp(t * 1.55))
        up = u * cos(angle_shift) + v * sin(angle_shift)
        side = d2.cross(up).normalized()

        loop = []
        for j in range(n):
            a = tau * j / n - pi / n
            ca, sa = cos(a), sin(a)
            f = radius * rng.uniform(0.978, 1.022)

            p = c + up * (25.5 * size * f * ca)
            p += side * (20.3 * size * f * sa)

            dorsal = clamp(0.62 + 0.53 * ca)
            col = mix((0.343, 0.116, 0.037),
                      mix(WINE, BRICK, 0.62), dorsal)
            col = mix(col, RUSSET, 0.10 * (1.0 + sin(j * 1.42 + t)))

            cream = clamp(0.235 - ca * 0.69 + joint * 0.73)
            net = clamp(1.03 - joint * 1.4 - max(0.0, -ca) * 0.74)

            loop.append(vert(p, tint(col, rng.uniform(0.942, 1.055)),
                             cream, net))
        palm_rings.append(loop)

    bridge(rings[-1], palm_rings[0])

    front = 1 if v.y < 0.0 else -1
    bumps = {
        (0, 0): (4.2, 3.1),
        (1, 0): (5.3, 3.4),
        (2, 0): (7.2, 4.2),
        (3, 0): (8.1, 4.5),
        (4, 0): (6.0, 3.9),
        (5, 0): (4.4, 3.1),
        (1, front % n): (3.8, 3.1),
        (2, (-front) % n): (4.8, 3.4),
        (3, front % n): (5.2, 3.7),
        (4, (-front) % n): (4.3, 3.1),
        (5, front % n): (3.6, 2.7),
        (3, (2 * front) % n): (2.9, 2.5)
    }

    for k in range(len(palm_rings) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            loop = [
                palm_rings[k][j], palm_rings[k][j2],
                palm_rings[k + 1][j2], palm_rings[k + 1][j]
            ]

            if (k, j) in bumps:
                h, r = bumps[(k, j)]
                mid = (palm_centers[k] + palm_centers[k + 1]) * 0.5
                outward = unit(project(center(loop) - mid, d2), u)
                queue_spine(loop, outward, h * size, r * size,
                            d2 * 0.48 + Vector((0, -0.17, 0.15)), 2.0)
            else:
                face(loop)

    face(palm_rings[-1])


def tooth(base, direction, radius, height):
    n = unit(direction)
    u, v = basis(n, X)
    loops = []

    for k, (t, r) in enumerate(((-0.26, 0.88), (0.44, 1.0), (0.88, 0.58))):
        loop = []
        for j in range(4):
            a = tau * j / 4 + 0.23
            p = base + n * (t * height)
            p += (u * (1.11 * cos(a)) + v * (0.91 * sin(a))) * (r * radius)
            col = mix((0.465, 0.329, 0.159), PALE, 0.43 + 0.27 * k)
            loop.append(vert(p, col, 0.83 + 0.075 * k,
                             0.0, 0.0, 0.055))
        if loops:
            bridge(loops[-1], loop)
        loops.append(loop)
    face(loops[0])
    face(loops[-1])


def finger(sign, pivot, size, upper, reach):
    f = 1.0 if upper else -1.0
    toward = Vector((-sign, 0.0, 0.0))
    opening = unit(Vector((0.0, 0.41 + 0.021 * sign, 1.0)))
    forward = unit(Vector((0.0, -1.0, 0.41 + 0.021 * sign)))

    if upper:
        offsets = [9.8, 13.7, 15.7, 14.8, 11.4, 6.9, 2.65]
        radii = [10.3, 10.7, 8.5, 6.8, 5.1, 3.15, 0.0]
        advance = [-0.23, 0.015, 0.255, 0.52, 0.745, 0.92, 1.0]
    else:
        offsets = [10.3, 12.9, 14.0, 13.4, 10.9, 7.3, 3.10]
        radii = [11.3, 10.7, 8.5, 7.0, 5.2, 3.4, 0.0]
        advance = [-0.25, 0.015, 0.27, 0.53, 0.77, 0.94, 1.045]

    points = []
    for i, t in enumerate(advance):
        p = pivot + toward * (reach * t)
        p += opening * (f * offsets[i] * size)
        p += forward * (size * (3.5 * clamp(t) + 1.9 * sin(pi * clamp(t))))
        p.z -= 1.35 * clamp(t)
        points.append(p)

    loops = []
    previous = opening.copy()

    for k in range(6):
        if k == 0:
            tangent = unit(points[1] - points[0])
        else:
            tangent = unit(unit(points[k] - points[k - 1]) +
                           unit(points[k + 1] - points[k]))

        u, v = basis(tangent, previous)
        previous = u.copy()
        loop = []

        for j in range(8):
            a = tau * j / 8 + pi / 8
            ca, sa = cos(a), sin(a)
            radius = radii[k] * size
            p = points[k] + u * (radius * ca) + v * (radius * 0.85 * sa)

            inner = clamp(0.5 - 0.54 * f * ca)
            col = mix(RUSSET, OCHRE, 0.14 + 0.43 * k / 5.0)

            if k >= 4:
                col = mix(col, CHESTNUT, (k - 3) * 0.25)

            col = mix(col, HORN, inner * 0.53)
            cream = clamp(0.085 + inner * 0.78 + (0.12 if not upper else 0.0))
            hair = clamp((k - 1.5) * 0.35) * (0.38 + 0.62 * inner)

            loop.append(vert(p, col, cream, 0.0, hair, 0.023))

        if loops:
            bridge(loops[-1], loop)
        loops.append(loop)

    face(loops[0])
    tip = vert(points[-1], mix(CHESTNUT, HORN, 0.43),
               0.27, 0.0, 0.39, 0.055)
    close_point(loops[-1], tip)

    if upper:
        teeth = [(1.37, 2.33), (2.28, 2.83), (3.21, 1.93), (4.07, 1.34)]
    else:
        teeth = [(1.15, 2.59), (1.93, 1.87), (2.84, 2.46),
                 (3.63, 1.78), (4.34, 1.26)]

    if size < 0.90:
        teeth = teeth[:-1]

    for t, rs in teeth:
        k = int(t)
        q = t - k
        c = points[k].lerp(points[k + 1], q)
        radius = (radii[k] * (1.0 - q) + radii[k + 1] * q) * size
        direction = unit(-opening * f + toward * rng.uniform(-0.15, 0.19))
        base = c + direction * (radius * 0.80)
        tooth(base, direction, rs * size, rs * size * rng.uniform(1.38, 1.74))


for sign in (-1, 1):
    if sign == -1:
        size = 1.0
        start = Vector((-39.0, -38.0, 48.0))
        elbow = Vector((-92.5, -72.0, 68.5))
        wrist = Vector((-86.0, -111.5, 43.5))
        palm_end = Vector((-40.0, -121.5, 43.0))
        reach = 33.0
    else:
        size = 0.775
        start = Vector((41.0, -39.0, 47.5))
        elbow = Vector((90.0, -69.0, 64.0))
        wrist = Vector((83.0, -106.0, 44.0))
        palm_end = Vector((39.0, -118.5, 45.5))
        reach = 28.3

    make_arm_and_palm(sign, start, elbow, wrist, palm_end, size)
    finger(sign, palm_end, size, False, reach)
    finger(sign, palm_end, size, True, reach)


# --------------------------------------------------------------------
# Face, eyes and sensory appendages
# --------------------------------------------------------------------

def tube(points, radii, colors, sides=6, preference=Z,
         creams=None, flatten=1.0, phase=0.0, finish=0.0,
         pointed=False, hairs=None):
    points = [Vector(p) for p in points]
    loops = []
    previous_u = None
    previous_t = None
    count = len(points) - (1 if pointed else 0)

    for k in range(count):
        if k == 0:
            tangent = unit(points[1] - points[0])
        elif k == len(points) - 1:
            tangent = unit(points[k] - points[k - 1])
        else:
            tangent = unit(unit(points[k] - points[k - 1]) +
                           unit(points[k + 1] - points[k]))

        if previous_u is None:
            u, v = basis(tangent, preference)
        else:
            rot = previous_t.rotation_difference(tangent)
            u, v = basis(tangent, rot @ previous_u)

        previous_u = u.copy()
        previous_t = tangent.copy()
        loop = []

        for j in range(sides):
            a = tau * j / sides + phase
            p = points[k] + (u * cos(a) + v * flatten * sin(a)) * radii[k]
            col = colors[k] if isinstance(colors, list) else colors
            cream = creams[k] if creams is not None else 0.0
            hair = hairs[k] if hairs is not None else 0.0
            loop.append(vert(p, col, cream, 0.0, hair, finish))

        if loops:
            bridge(loops[-1], loop)
        loops.append(loop)

    face(loops[0])

    if pointed:
        col = colors[-1] if isinstance(colors, list) else colors
        cream = creams[-1] if creams is not None else 0.0
        hair = hairs[-1] if hairs is not None else 0.0
        close_point(loops[-1], vert(points[-1], col, cream, 0.0, hair, finish))
    else:
        face(loops[-1])

    return loops


def eye_ball(c, axis):
    n = unit(axis)
    u, v = basis(n, X)
    lower_pole = vert(c - n * 4.6, EYE, 0.0, 0.0, 0.0, -0.185)
    last = None

    for k in range(1, 5):
        phi = -pi * 0.5 + pi * k / 5.0
        loop = []
        for j in range(8):
            a = tau * j / 8
            p = c + n * (4.6 * sin(phi))
            p += u * (4.6 * cos(phi) * cos(a))
            p += v * (4.2 * cos(phi) * sin(a))
            loop.append(vert(p, EYE, 0.0, 0.0, 0.0, -0.185))
        if last is None:
            close_point(loop, lower_pole)
        else:
            bridge(last, loop)
        last = loop

    close_point(last, vert(c + n * 4.6, EYE, 0.0, 0.0, 0.0, -0.185))


tube(
    [(0, -59, 81), (0.3, -70, 84), (-0.3, -80, 85.5), (-0.2, -87, 84.7)],
    [9.6, 8.2, 5.6, 3.5],
    [BRICK, ROOT, CHESTNUT, HORN],
    7, Z, [0.0, 0.0, 0.03, 0.15], 0.87
)

for sign in (-1, 1):
    tube(
        [(sign * 1.7, -82.0, 85.0),
         (sign * 3.0, -87.4, 85.4),
         (sign * 4.7, -92.7, 84.6),
         (sign * 6.0, -97.3 + sign * 0.8, 82.9)],
        [3.6, 2.7, 1.48, 0.0],
        [ROOT, RUSSET, HORN, WORN],
        5, Z, [0.0, 0.02, 0.23, 0.65], 0.90, 0.1, 0.025, True
    )

    tube(
        [(sign * 5.8, -69.4, 84.9),
         (sign * 7.1, -74.8, 90.2),
         (sign * 8.2, -80.5, 95.2)],
        [3.7, 2.1, 0.0],
        [ROOT, CHESTNUT, WORN],
        5, X, [0.0, 0.04, 0.61], 0.92, 0.0, 0.025, True
    )

    eye_c = Vector((sign * 20.1, -84.0 + sign * 0.75, 84.0 + sign * 0.6))

    tube(
        [(sign * 14.1, -64.5, 74.9),
         (sign * 17.1, -75.0, 79.2),
         eye_c + Vector((-sign * 0.6, 1.7, -0.7))],
        [5.7, 4.3, 3.7],
        [CHESTNUT, mix(ORANGE, OCHRE, 0.45), (0.098, 0.042, 0.016)],
        6, Z, [0.26, 0.19, 0.02], 0.91, 0.13, 0.02
    )
    eye_ball(eye_c, Vector((sign * 0.19, -1.0, 0.33)))

    antenna = [
        (sign * 25.2, -63.0, 68.0),
        (sign * 28.0, -76.0, 70.8),
        (sign * 31.1, -86.0, 73.0),
        (sign * 37.5, -97.0, 77.0),
        (sign * 47.2, -109.0, 81.2),
        (sign * 59.3, -121.0, 82.9 + sign * 1.1),
        (sign * 72.1, -131.0, 81.3 + sign * 1.8),
        (sign * 85.7, -139.0 + sign * 2.0, 77.0 + sign * 2.2),
        (sign * 98.3, -143.8 + sign * 2.3, 71.8 + sign * 3.0)
    ]
    tube(
        antenna,
        [3.6, 2.65, 1.48, 1.12, 0.95, 0.79, 0.66, 0.50, 0.29],
        [CHESTNUT, ORANGE, ORANGE, (0.475, 0.135, 0.025),
         (0.481, 0.149, 0.030), (0.448, 0.132, 0.026),
         (0.410, 0.116, 0.023), (0.334, 0.094, 0.021), HORN],
        5, Z, [0.12, 0.07, 0.03, 0.0, 0.0, 0.0, 0.0, 0.0, 0.11],
        0.93, 0.0, 0.018
    )

    tube(
        [(sign * 9.2, -67.9, 70.0),
         (sign * 10.1, -80.8, 73.3),
         (sign * 12.2, -91.7, 75.5),
         (sign * 17.0, -100.4, 73.1),
         (sign * 22.8, -106.0 + sign, 69.2)],
        [2.6, 1.86, 1.16, 0.78, 0.34],
        [OCHRE, ORANGE, ORANGE, HORN, WORN],
        5, Z, [0.29, 0.07, 0.02, 0.07, 0.23],
        0.90, 0.1, 0.035
    )

    mouth = [
        Vector((sign * 16.8, -55.0, 54.8)),
        Vector((sign * 17.0, -67.9, 56.8)),
        Vector((sign * 15.4, -75.9, 54.6)),
        Vector((sign * 11.9, -80.6, 49.8)),
        Vector((sign * 8.2, -82.6, 44.0)),
        Vector((sign * 5.2, -79.4, 40.5)),
        Vector((sign * 4.2, -74.5, 43.9))
    ]
    widths = [6.6, 7.5, 7.1, 5.8, 5.0, 4.0, 2.6]
    previous = X.copy()
    mouth_loops = []

    for k, p in enumerate(mouth):
        if k == 0:
            t = unit(mouth[1] - p)
        elif k == len(mouth) - 1:
            t = unit(p - mouth[k - 1])
        else:
            t = unit(mouth[k + 1] - mouth[k - 1])

        u, v = basis(t, previous)
        previous = u
        loop = []

        for j in range(6):
            a = tau * j / 6 + 0.14
            q = p + u * (widths[k] * cos(a))
            q += v * (widths[k] * 0.62 * sin(a))
            edge = abs(cos(a))**4
            col = mix(CREAM, ORANGE, 0.18 + 0.78 * edge)
            loop.append(vert(q, col, 0.86 - edge * 0.64,
                             0.0, 0.17 if k > 3 else 0.0, 0.048))

        if mouth_loops:
            bridge(mouth_loops[-1], loop)
        mouth_loops.append(loop)

    face(mouth_loops[0])
    face(mouth_loops[-1])


# --------------------------------------------------------------------
# Asymmetric folded abdominal plates
# --------------------------------------------------------------------

def abdominal_plate(y0, y1, w0, w1, shift, elevation, thickness):
    loops = []
    for t, factor in ((0.0, 0.83), (0.44, 1.0), (1.0, 0.86)):
        y = y0 + (y1 - y0) * t
        w = (w0 * (1.0 - t) + w1 * t) * factor
        middle = shift + 1.9 * sin(y * 0.061)
        z = elevation + 0.65 * sin(pi * t)
        loop = []

        for j in range(6):
            a = tau * j / 6
            x = middle + w * cos(a) * (1.0 + 0.072 * cos(a))
            yy = y + 1.2 * cos(a) + 0.8 * cos(a)**2
            zz = z + thickness * sin(a)
            col = mix(CREAM, OCHRE, 0.12 + 0.18 * abs(cos(a)))
            loop.append(vert((x, yy, zz), col,
                             0.91 - 0.17 * abs(cos(a)), 0.0, 0.0, 0.075))

        if loops:
            bridge(loops[-1], loop)
        loops.append(loop)

    face(loops[0])
    face(loops[-1])


plates_from = len(faces)
abdominal_plate(37.0, 18.0, 29.0, 36.6, -2.8, 35.2, 5.2)
abdominal_plate(20.5, 0.7, 36.6, 34.4, -3.5, 32.9, 4.7)
abdominal_plate(3.3, -16.0, 34.5, 27.9, -2.6, 32.1, 4.2)
abdominal_plate(-13.4, -34.5, 27.7, 12.4, 0.5, 32.8, 4.2)
old_belly |= set(range(plates_from, len(faces)))


# --------------------------------------------------------------------
# Small attached barnacles
# --------------------------------------------------------------------

def barnacle(x, y, radius, height):
    c = Vector((x, y, shell_z(x, y)))
    n = shell_normal(x, y)
    u, v = basis(n, Vector((0.7, 0.4, 0.0)))
    phase = rng.uniform(0.0, tau)
    pattern = [rng.uniform(0.87, 1.12) for _ in range(6)]
    last = None

    for k, (level, factor) in enumerate(((-0.39, 1.38),
                                        (0.62, 0.88),
                                        (0.86, 0.46))):
        loop = []
        for j in range(6):
            a = phase + tau * j / 6
            r = radius * factor * pattern[j]
            z = level * height
            if k == 2:
                z += rng.uniform(-0.16, 0.20) * height

            p = c + n * z + u * (r * cos(a)) + v * (r * 0.89 * sin(a))

            if k == 0:
                col = (0.150, 0.110, 0.085)
            elif k == 1:
                col = tint((0.300, 0.272, 0.225), rng.uniform(0.88, 1.16))
            else:
                col = tint((0.385, 0.355, 0.295), rng.uniform(0.88, 1.08))

            loop.append(vert(p, col, 0.0, 0.0, 0.0, 0.16))

        if last is None:
            face(loop)
        else:
            bridge(last, loop)
        last = loop

    hole = vert(c + n * (height * 0.49),
                (0.215, 0.185, 0.145), 0.0, 0.0, 0.0, 0.19)
    close_point(last, hole)


barnacle(-32.5, 8.1, 3.35, 2.67)
barnacle(-37.8, 12.0, 2.10, 1.69)
barnacle(50.0, 47.3, 2.91, 2.23)
barnacle(24.5, -28.1, 2.22, 1.80)


# --------------------------------------------------------------------
# Sculpted limb spines
# --------------------------------------------------------------------

def complete_spine(patch, detail):
    loop = patch["loop"]
    if detail == 0:
        face(loop)
        return

    c = center(loop)
    n = patch["normal"].copy()

    # Use the local patch plane to follow curved joints.
    diagonal_a = verts[loop[2]] - verts[loop[0]]
    diagonal_b = verts[loop[3]] - verts[loop[1]]
    surface_n = unit(diagonal_a.cross(diagonal_b), n)

    if surface_n.dot(n) < 0.0:
        surface_n.negate()

    n = unit(n * 0.28 + surface_n * 0.72, n)
    lean = unit(project(patch["lean"], n), basis(n)[0])
    h = patch["height"]
    orientation = winding(loop, n)

    radial = []
    minimum = 1.0e9
    inradius = 1.0e9

    for i in loop:
        q = project(verts[i] - c, n)
        radial.append(unit(q, basis(n)[0]))
        minimum = min(minimum, q.length)

    for j in range(4):
        a = project(verts[loop[j]] - c, n)
        b = project(verts[loop[(j + 1) % 4]] - c, n)
        e = b - a

        if e.length > 0.00001:
            inradius = min(inradius, abs(a.cross(b).dot(n)) / e.length)

    radius = min(patch["radius"], minimum * 0.78, inradius * 0.98)
    radius = max(0.40, radius)
    h = min(h, max(2.2, radius * 3.2))

    if detail == 1:
        level = 0.35
        width_factor = 0.66
    else:
        level = 0.17
        width_factor = 0.89

    shoulder = []
    for j in range(4):
        p = c + n * (h * level) + lean * (h * 0.035)
        p += radial[j] * radius * width_factor * rng.uniform(0.93, 1.05)
        shoulder.append(vert(p, tint(ROOT, rng.uniform(0.92, 1.15)),
                             0.025, 0.0, 0.0, 0.018))

    bridge(loop, shoulder)
    last = shoulder

    if detail >= 2:
        neck = []
        for j in range(4):
            p = c + n * (h * 0.58) + lean * (h * 0.14)
            p += radial[j] * radius * 0.40 * rng.uniform(0.92, 1.04)
            neck.append(vert(p, mix(ROOT, HORN, 0.27),
                             0.08, 0.0, 0.0, 0.024))
        bridge(shoulder, neck)
        last = neck

    tip_c = c + n * h + lean * (h * 0.34)

    if detail >= 3:
        crown = ring(tip_c, unit(n + lean * 0.44), radial[0],
                     max(0.28, radius * 0.17), 3,
                     mix(HORN, WORN, 0.65), 0.55, 0.065,
                     orientation, 0.89, 0.085)
        bridge(last, crown)
        face(crown)
    else:
        tip = vert(tip_c, mix(HORN, WORN, 0.52),
                   0.55, 0.0, 0.0, 0.058)
        close_point(last, tip)


ordered_patches = sorted(spine_patches,
                         key=lambda p: p["priority"], reverse=True)

remaining = MAX_TRIANGLES - triangles() - 2 * len(ordered_patches)
details = [0] * len(ordered_patches)

for i in range(len(details)):
    if remaining >= 10:
        details[i] = 1
        remaining -= 10

for i, patch in enumerate(ordered_patches):
    if details[i] == 1 and remaining >= 8 and patch["height"] >= 4.0:
        details[i] = 2
        remaining -= 8

for i, patch in enumerate(ordered_patches):
    if details[i] == 2 and remaining >= 4 and patch["height"] >= 5.0:
        details[i] = 3
        remaining -= 4

for i, patch in enumerate(ordered_patches):
    if details[i] == 1 and remaining >= 8:
        details[i] = 2
        remaining -= 8

for patch, detail in zip(ordered_patches, details):
    complete_spine(patch, detail)


# --------------------------------------------------------------------
# Underside, by hand: leg bases and chest plates with shallow grooves, and the
# male's narrow flap folded forward from the rear edge. Added last, so that
# everything seen from above, the front and the sides stays exactly the same.
# --------------------------------------------------------------------

faces = [f for i, f in enumerate(faces) if i not in old_belly]
SEAMS = [(-24.7, -0.333), (-2.8, -0.169), (20.4, 0.047), (42.5, 0.154)]    # y = y0 + k * |x|
under = {}                                     # vertex -> (belly, flap, across, along)


def belly_z(x, y, relief=True):
    q = sqrt(shield_r2(x, y))
    z = 34.0 + 2.1 * (q / 0.6)**2 if q < 0.6 else 36.1 + 12.1 * (min(q, 0.854) - 0.6)**1.5 / 0.254**1.5
    if relief:
        d = min(abs(y - a - k * abs(x)) / sqrt(1.0 + k * k) for a, k in SEAMS)
        z -= 3.6 * (1.0 - exp(-(d / 6.0)**2)) * (1.0 - (q / 0.854)**5) * clamp((abs(x) - 4.0) / 16.0) * (1.0 - clamp((y - 44.0) / 16.0) * clamp((40.0 - abs(x)) / 14.0))
    return z


last = lower
for radius in (0.765, 0.67, 0.56, 0.44, 0.31, 0.17):
    loop = []
    count = 36 if radius > 0.4 else 18
    for i in range(count):
        p = shield_xy(angles[i * 36 // count], radius)
        loop.append(vert((p.x, p.y, belly_z(p.x, p.y)), CREAM, 0.97))
        under[loop[-1]] = (1.0, 0.0, 0.5, 0.0)
    bridge(last, loop)
    last = loop
p = Vector((0.0, 6.0))
hub = vert((p.x, p.y, belly_z(p.x, p.y)), CREAM, 0.97)
under[hub] = (1.0, 0.0, 0.5, 0.0)
close_point(last, hub)

last = None
for i in range(12):                            # flap: rear edge first, blunt tip toward the mouth
    t = i / 11.0
    y = 73.5 - 108.0 * t
    half = (1.0 + 0.045 * sin(i * 2.4)) * (4.2 + 17.0 * (1.0 - t)**0.85) * (0.46, 0.76, 0.95)[min(i, 2)] * (1.0 if i < 11 else 0.62)
    x0 = -2.6 * sin(pi * t) + 0.8 * sin(5.0 * t)
    loop = []
    for a, rise in ((-1.0, -1.6), (-0.95, 2.6), (-0.46, 3.9), (0.0, 4.4), (0.42, 3.9), (0.95, 2.5), (1.0, -1.6), (0.0, -2.2)):
        w = half * (1.07 if a < 0 else 0.95)
        x = x0 + a * w
        rise = rise * min(1.0, 0.42 + i * 0.30) - 1.4 * (rise > 0) * (i == 11)
        loop.append(vert((x, y - 0.0085 * x * x * (1.0 - t)**2, belly_z(x, y - 0.0085 * x * x * (1.0 - t)**2, False) - rise), CREAM, 0.97))
        under[loop[-1]] = (1.0, 1.0, a * 0.5 + 0.5, t)
    if last:
        bridge(last, loop)
    else:
        face(loop)
    last = loop
face(last)


# --------------------------------------------------------------------
# Metre scale, centered footprint and closed outward-facing geometry
# --------------------------------------------------------------------

min_x = min(p.x for p in verts)
max_x = max(p.x for p in verts)
min_y = min(p.y for p in verts)
max_y = max(p.y for p in verts)
min_z = min(p.z for p in verts)
max_z = max(p.z for p in verts)

offset = Vector(((min_x + max_x) * 0.5,
                 (min_y + max_y) * 0.5,
                 min_z))

fit = min(1.0,
          359.6 / (max_x - min_x),
          299.6 / (max_y - min_y),
          139.6 / (max_z - min_z))

positions = [(p - offset) * (0.001 * fit) for p in verts]

mesh = bpy.data.meshes.new("KingCrab")
mesh.from_pydata(positions, [], faces)
mesh.update()

mesh.color_attributes.new(name="CuticlePigment",
                          type='FLOAT_COLOR', domain='POINT')
mesh.color_attributes.new(name="CuticleZones",
                          type='FLOAT_COLOR', domain='POINT')
mesh.color_attributes.new(name="Belly",
                          type='FLOAT_COLOR', domain='POINT')
mesh.attributes.new(name="CuticleFinish",
                    type='FLOAT', domain='POINT')

pigment_data = mesh.color_attributes["CuticlePigment"].data
zone_data = mesh.color_attributes["CuticleZones"].data
belly_data = mesh.color_attributes["Belly"].data
finish_data = mesh.attributes["CuticleFinish"].data

for i in range(len(verts)):
    pigment_data[i].color = (*pigments[i], 1.0)
    zone_data[i].color = (*zones[i], 1.0)
    finish_data[i].value = finishes[i]
    belly_data[i].color = under.get(i, (0.0, 0.0, 0.5, 0.0))

bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bm.normal_update()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

for f in bm.faces:
    f.tag = False

for seed in bm.faces:
    if seed.tag:
        continue

    seed.tag = True
    stack = [seed]
    component = []

    while stack:
        f = stack.pop()
        component.append(f)
        for edge in f.edges:
            for adjacent in edge.link_faces:
                if not adjacent.tag:
                    adjacent.tag = True
                    stack.append(adjacent)

    origin = component[0].verts[0].co.copy()
    volume = 0.0

    for f in component:
        points = [v.co - origin for v in f.verts]
        for j in range(1, len(points) - 1):
            volume += points[0].dot(points[j].cross(points[j + 1]))

    if volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bmesh.ops.triangulate(bm, faces=list(bm.faces),
                      quad_method='BEAUTY', ngon_method='BEAUTY')
bm.normal_update()

for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()
mesh.update()

assert len(mesh.polygons) <= 9500, "Triangle budget exceeded"

crab = bpy.data.objects.new("KingCrab", mesh)
bpy.context.collection.objects.link(crab)


# --------------------------------------------------------------------
# Single bakeable living cuticle material
# --------------------------------------------------------------------

material = bpy.data.materials.new("KingCrab_Cuticle")
material.use_nodes = True
material.diffuse_color = (0.196, 0.037, 0.027, 1.0)
mesh.materials.append(material)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()


def node(kind, name, x, y):
    n = nodes.new(kind)
    n.name = name
    n.label = name
    n.location = (x, y)
    return n


def link(a, b):
    links.new(a, b)


def assign(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        if len(value) == 3 and socket.type == 'RGBA':
            socket.default_value = (*value, 1.0)
        else:
            socket.default_value = value
    else:
        link(value, socket)


def mathop(operation, a, b=None, x=0, y=0, name=None, bounded=False):
    n = node("ShaderNodeMath", name or operation, x, y)
    n.operation = operation
    n.use_clamp = bounded
    assign(n.inputs[0], a)
    if b is not None:
        assign(n.inputs[1], b)
    return n.outputs[0]


def vectorop(operation, a, b=None, x=0, y=0, name=None):
    n = node("ShaderNodeVectorMath", name or operation, x, y)
    n.operation = operation
    assign(n.inputs[0], a)

    if b is not None:
        if operation == 'SCALE':
            assign(n.inputs["Scale"], b)
        else:
            assign(n.inputs[1], b)

    if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
        return n.outputs["Value"]
    return n.outputs["Vector"]


def color_mix(a, b, factor, x, y, name, operation='MIX'):
    n = node("ShaderNodeMixRGB", name, x, y)
    n.blend_type = operation
    assign(n.inputs[0], factor)
    assign(n.inputs[1], a)
    assign(n.inputs[2], b)
    return n.outputs[0]


def ramp(value, stops, x, y, name):
    n = node("ShaderNodeValToRGB", name, x, y)
    cr = n.color_ramp
    cr.interpolation = 'EASE'
    cr.elements.remove(cr.elements[1])

    for i, (position, color) in enumerate(stops):
        e = cr.elements[0] if i == 0 else cr.elements.new(position)
        e.position = position

        if isinstance(color, (int, float)):
            e.color = (color, color, color, 1.0)
        else:
            e.color = (*color, 1.0)

    assign(n.inputs[0], value)
    return n.outputs["Color"]


def noise(coordinates, scale, detail, roughness, distortion, x, y, name):
    n = node("ShaderNodeTexNoise", name, x, y)
    n.noise_dimensions = '3D'
    assign(n.inputs["Vector"], coordinates)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n


def attribute(name, x, y):
    n = node("ShaderNodeAttribute", name, x, y)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n


output = node("ShaderNodeOutputMaterial", "Surface", 3200, 300)
bsdf = node("ShaderNodeBsdfPrincipled", "Wet living chitin", 2910, 300)
bsdf.inputs["Metallic"].default_value = 0.0
link(bsdf.outputs["BSDF"], output.inputs["Surface"])

coordinates = node("ShaderNodeTexCoord", "Local position", -3200, 0)
millimetres = vectorop("SCALE", coordinates.outputs["Object"], 1000.0 / fit,
                       -2990, 0, "Millimetres")
position = vectorop("ADD", millimetres, tuple(offset),
                    -2770, 0, "Anatomical coordinates")

pigment = attribute("CuticlePigment", -2940, 1400)
zone = attribute("CuticleZones", -2940, 1060)
finish = attribute("CuticleFinish", -2940, -1050)

channels = node("ShaderNodeSeparateXYZ", "Cream, reticulation and bristles",
                -2710, 1060)
link(zone.outputs["Color"], channels.inputs["Vector"])

cream_zone = channels.outputs["X"]
net_zone = channels.outputs["Y"]
hair_zone = channels.outputs["Z"]

broad = noise(position, 0.032, 4.0, 0.61, 0.28,
              -2460, 1520, "Regional wine and brick pigmentation")
middle = noise(position, 0.115, 4.1, 0.64, 0.35,
               -2460, 1210, "Uneven cuticle pigment")
fine = noise(position, 0.49, 3.3, 0.63, 0.19,
             -2460, 880, "Small cuticle granules")
pores = noise(position, 1.47, 2.2, 0.56, 0.15,
              -2460, 560, "Fine irregular pores")
water = noise(position, 0.079, 3.5, 0.61, 0.32,
              -2460, -1070, "Broken water film")

regional = ramp(
    broad.outputs["Fac"],
    [(0.15, (0.44, 0.52, 0.74)),
     (0.34, (0.68, 0.74, 0.92)),
     (0.52, (1.01, 0.97, 0.94)),
     (0.69, (1.30, 1.28, 1.00)),
     (0.85, (1.46, 1.55, 1.20))],
    -2200, 1500, "Regional colour variation"
)

mottled = ramp(
    middle.outputs["Fac"],
    [(0.18, (0.65, 0.63, 0.68)),
     (0.40, (0.86, 0.84, 0.85)),
     (0.59, (1.075, 1.045, 1.012)),
     (0.80, (1.29, 1.22, 1.08))],
    -2200, 1260, "Irregular pigment density"
)

color = color_mix(pigment.outputs["Color"], regional, 1.0,
                  -1950, 1500, "Regional pigmentation", 'MULTIPLY')
color = color_mix(color, mottled, 0.95,
                  -1720, 1490, "Mottled shell", 'MULTIPLY')

variation = mathop("SUBTRACT", middle.outputs["Fac"], 0.5,
                   -2190, 1000, "Boundary variation")
variation = mathop("MULTIPLY", variation, 0.74,
                   -1980, 1000, "Mottling amplitude")
cream_field = mathop("ADD", cream_zone, variation,
                     -1760, 1000, "Cream pigment boundary")

cream_mask = ramp(
    cream_field,
    [(0.18, 0.0), (0.34, 0.025), (0.51, 0.31),
     (0.67, 0.84), (0.85, 1.0)],
    -1530, 1000, "Broken cream transition"
)

cream_color = ramp(
    fine.outputs["Fac"],
    [(0.14, (0.311, 0.184, 0.064)),
     (0.33, (0.468, 0.316, 0.142)),
     (0.51, (0.641, 0.485, 0.267)),
     (0.69, (0.746, 0.624, 0.411)),
     (0.88, (0.810, 0.718, 0.541))],
    -1530, 750, "Warm ventral chitin"
)

color = color_mix(color, cream_color, cream_mask,
                  -1250, 1390, "Cream underside and soft joints")

warp = vectorop("SUBTRACT", middle.outputs["Color"],
                (0.5, 0.5, 0.5), -2150, 420, "Cell distortion")
warp = vectorop("SCALE", warp, 8.0, -1940, 420, "Uneven cells")
cell_position = vectorop("ADD", position, warp,
                         -1730, 420, "Palm pattern coordinates")

cells = node("ShaderNodeTexVoronoi", "Palm reticulation", -1510, 420)
cells.voronoi_dimensions = '3D'
cells.feature = 'DISTANCE_TO_EDGE'
link(cell_position, cells.inputs["Vector"])
cells.inputs["Scale"].default_value = 0.40
if "Randomness" in cells.inputs:
    cells.inputs["Randomness"].default_value = 1.0

net_lines = ramp(
    cells.outputs["Distance"],
    [(0.0, 0.93), (0.034, 0.77), (0.078, 0.15), (0.116, 0.0)],
    -1270, 420, "Soft pale cellular markings"
)
net_breaks = ramp(
    middle.outputs["Fac"],
    [(0.36, 0.0), (0.47, 0.18), (0.60, 0.85), (0.78, 1.0)],
    -1270, 175, "Interrupted reticulation"
)
net = mathop("MULTIPLY", net_lines, net_zone,
             -1020, 420, "Palm mask")
net = mathop("MULTIPLY", net, net_breaks,
             -800, 420, "Irregular net distribution")
net = mathop("MULTIPLY", net, 0.30,
             -580, 420, "Pale net strength")

color = color_mix(color, (0.601, 0.404, 0.221), net,
                  -310, 1340, "Palm markings")

worn = ramp(fine.outputs["Fac"], [(0.55, 0.0), (0.66, 0.55), (0.80, 1.0)], -310, 1050, "Worn bump tops")
worn = mathop("MULTIPLY", worn, 0.30, -200, 1050, "Worn bump strength")
color = color_mix(color, (0.330, 0.170, 0.120), worn, -190, 1330, "Pale bump tops")

hair_coordinates = vectorop("MULTIPLY", position, (0.46, 2.7, 3.4),
                            -1510, -140, "Bristle direction")
hair_noise = noise(hair_coordinates, 1.0, 2.3, 0.61, 0.21,
                   -1270, -140, "Short dark fibers")

hair_fibers = ramp(
    hair_noise.outputs["Fac"],
    [(0.34, 0.0), (0.51, 0.035), (0.61, 0.66), (0.72, 1.0)],
    -1030, -140, "Short sensory bristles"
)
hair_clusters = ramp(
    middle.outputs["Fac"],
    [(0.26, 0.035), (0.43, 0.18), (0.57, 0.91), (0.75, 1.0)],
    -1030, -380, "Irregular bristle tufts"
)
hair = mathop("MULTIPLY", hair_fibers, hair_clusters,
              -790, -150, "Broken sensory fibers")
hair = mathop("MULTIPLY", hair, hair_zone,
              -570, -150, "Bristle distribution")

color = color_mix(color, (0.028, 0.010, 0.006), hair,
                  -80, 1310, "Dark finger bristles")

# Individually positioned broad abrasions with rounded, fading ends.
scar_specs = [
    ((-51.8, 27.6), (0.88, -0.44, 0.12), 7.2, 1.62, 0.53),
    ((31.4, -12.0), (0.30, 0.93, -0.10), 5.6, 1.48, 0.39),
    ((-7.0, 49.8), (0.79, 0.53, -0.22), 4.4, 1.68, 0.32),
    ((37.6, 29.6), (0.58, -0.77, 0.14), 6.1, 1.55, 0.41)
]

scars = None

for i, (xy, direction, length, breadth, strength) in enumerate(scar_specs):
    x, y = xy
    c = Vector((x, y, shell_z(x, y)))
    n = shell_normal(x, y)
    along = unit(project(Vector(direction), n), X)
    across = n.cross(along).normalized()
    yy = -1630 - i * 360

    relative = vectorop("SUBTRACT", position, tuple(c),
                        -2380, yy, "Scuff offset %02d" % i)
    axial = vectorop("DOT_PRODUCT", relative, tuple(along),
                     -2170, yy + 80, "Scuff length %02d" % i)
    lateral = vectorop("DOT_PRODUCT", relative, tuple(across),
                       -2170, yy - 30, "Scuff width %02d" % i)
    depth = vectorop("DOT_PRODUCT", relative, tuple(n),
                     -2170, yy - 140, "Scuff depth %02d" % i)

    axial = mathop("DIVIDE", axial, length, -1960, yy + 80)
    lateral = mathop("DIVIDE", lateral, breadth, -1960, yy - 30)
    depth = mathop("DIVIDE", depth, 3.9, -1960, yy - 140)

    axial2 = mathop("MULTIPLY", axial, axial, -1750, yy + 80)
    lateral2 = mathop("MULTIPLY", lateral, lateral, -1750, yy - 30)
    depth2 = mathop("MULTIPLY", depth, depth, -1750, yy - 140)

    metric = mathop("ADD", axial2, lateral2, -1540, yy + 25)
    metric = mathop("ADD", metric, depth2, -1330, yy + 25)
    mark = mathop("SUBTRACT", 1.0, metric, -1120, yy + 25,
                  "Soft worn edge %02d" % i, True)
    mark = mathop("MULTIPLY", mark, strength, -910, yy + 25)

    if scars is None:
        scars = mark
    else:
        scars = mathop("MAXIMUM", scars, mark,
                       -680 + i * 175, yy + 25, "Old abrasions")

scar_grain = ramp(
    fine.outputs["Fac"],
    [(0.19, 0.27), (0.42, 0.63), (0.66, 0.96), (0.84, 1.0)],
    0, -1000, "Abraded surface grain"
)
scars = mathop("MULTIPLY", scars, scar_grain,
               230, -990, "Broken old scuffs")

color = color_mix(color, (0.452, 0.277, 0.157), scars,
                  280, 1240, "Worn shell scars")

stain = ramp(
    broad.outputs["Fac"],
    [(0.10, 0.46), (0.25, 0.25), (0.36, 0.046), (0.46, 0.0)],
    120, 750, "Brown stain distribution"
)
stain = mathop("MULTIPLY", stain, fine.outputs["Fac"],
               360, 750, "Broken brown staining")
color = color_mix(color, (0.141, 0.066, 0.022), stain,
                  550, 1190, "Mineral staining")

granules = ramp(
    fine.outputs["Fac"],
    [(0.22, 0.25), (0.43, 0.34), (0.56, 0.47),
     (0.67, 0.70), (0.82, 0.83)],
    180, 290, "Rounded low granules"
)
pit_mask = ramp(
    pores.outputs["Fac"],
    [(0.14, 1.0), (0.26, 0.84), (0.34, 0.24),
     (0.405, 0.0), (0.66, 0.0)],
    180, 40, "Sparse fine pits"
)

eye_mask = mathop("LESS_THAN", finish.outputs["Fac"], -0.12,
                  260, -580, "Eye mask")
cuticle_mask = mathop("SUBTRACT", 1.0, eye_mask,
                      470, -580, "Chitin mask")
pit_mask = mathop("MULTIPLY", pit_mask, cuticle_mask,
                  510, 40, "Pitted surface")

pit_color = mathop("MULTIPLY", pit_mask, 0.19,
                   720, 40, "Pore darkness")
color = color_mix(color, (0.33, 0.28, 0.24), pit_color,
                  850, 1150, "Dull pore interiors", 'MULTIPLY')

grain = ramp(
    pores.outputs["Fac"],
    [(0.18, (0.79, 0.76, 0.73)),
     (0.48, (0.985, 0.975, 0.96)),
     (0.78, (1.12, 1.11, 1.08))],
    730, 800, "Fine cuticle colour"
)

color = color_mix(color, grain, 0.21,
                  1110, 1130, "Subtle surface grain", 'MULTIPLY')
color = color_mix(color, pigment.outputs["Color"], eye_mask,
                  1370, 1100, "Dark unbroken eyes")

# --- underside only: everything here is multiplied by the Belly mask ---
belly_at = attribute("Belly", 400, 2400)
bs = node("ShaderNodeSeparateXYZ", "Belly, flap, across", 600, 2400)
link(belly_at.outputs["Color"], bs.inputs["Vector"])
is_under, is_flap = bs.outputs["X"], mathop("GREATER_THAN", bs.outputs["Y"], 0.5)
along = belly_at.outputs["Alpha"]
across = mathop("MULTIPLY", mathop("SUBTRACT", bs.outputs["Z"], 0.5), 2.0)
wander = mathop("SUBTRACT", noise(position, 0.10, 2.0, 0.5, 0.0, 0, 2200, "Wandering seams").outputs["Fac"], 0.5)
px = node("ShaderNodeSeparateXYZ", "Belly place", 600, 2200)
link(position, px.inputs["Vector"])
side = mathop("ABSOLUTE", px.outputs["X"])
back = mathop("ADD", px.outputs["Y"], mathop("MULTIPLY", wander, 5.0))
gap = None
for a, k in SEAMS:
    d = mathop("ABSOLUTE", mathop("SUBTRACT", mathop("SUBTRACT", back, a), mathop("MULTIPLY", side, k)))
    gap = d if gap is None else mathop("MINIMUM", gap, d)
mid_y = mathop("SUBTRACT", back, 4.0)
hip = mathop("ABSOLUTE", mathop("SUBTRACT", mathop("ADD", side, mathop("MULTIPLY", wander, 3.0)), mathop("SUBTRACT", 43.0, mathop("MULTIPLY", mathop("MULTIPLY", mid_y, mid_y), 0.0052))))
hip = mathop("ADD", mathop("MULTIPLY", hip, 0.8), 1.8)
gap = mathop("MINIMUM", gap, hip)
chest_line = ramp(mathop("DIVIDE", gap, 6.0), [(0.0, 1.0), (0.10, 0.60), (0.26, 0.13), (0.60, 0.0)], 900, 2300, "Chest grooves")

off = mathop("ABSOLUTE", mathop("ADD", across, mathop("MULTIPLY", wander, 0.35)))
chest_round = ramp(mathop("DIVIDE", gap, 14.0), [(0.0, 0.0), (0.10, 0.30), (0.40, 0.80), (1.0, 1.0)], 900, 2250, "Rounded blocks")
lengthwise = mathop("MULTIPLY", mathop("ABSOLUTE", mathop("SUBTRACT", off, 0.40)), 14.0)
bent = mathop("ADD", mathop("SUBTRACT", mathop("MULTIPLY", along, 7.0), mathop("MULTIPLY", mathop("MULTIPLY", off, off), 0.75)), mathop("MULTIPLY", wander, 0.5))
crosswise = mathop("MULTIPLY", mathop("PINGPONG", mathop("ADD", bent, 0.35), 0.5), 15.0)
tail_plate = mathop("GREATER_THAN", along, 0.66)
lengthwise = mathop("ADD", lengthwise, mathop("MULTIPLY", tail_plate, 20.0))
flap_line = ramp(mathop("DIVIDE", mathop("MINIMUM", lengthwise, crosswise), 5.0), [(0.0, 1.0), (0.10, 0.55), (0.26, 0.10), (0.5, 0.0)], 900, 2000, "Flap seams")
flap_round = ramp(mathop("DIVIDE", mathop("MINIMUM", lengthwise, crosswise), 7.0), [(0.0, 0.0), (0.12, 0.40), (0.45, 0.85), (1.0, 1.0)], 900, 1950, "Rounded plates")
knob = node("ShaderNodeTexVoronoi", "Small knobs along the middle", 600, 1900)
knob.voronoi_dimensions = '3D'
link(position, knob.inputs["Vector"])
knob.inputs["Scale"].default_value = 0.21
knob_here = mathop("MULTIPLY", mathop("LESS_THAN", off, 0.40), mathop("SUBTRACT", 1.0, tail_plate))
knob_here = mathop("MULTIPLY", knob_here, is_flap)
knob_round = ramp(knob.outputs["Distance"], [(0.0, 1.0), (0.42, 0.88), (0.80, 0.0)], 900, 1900, "Knob shape")
flap_line = color_mix(flap_line, mathop("MULTIPLY", mathop("SUBTRACT", 1.0, knob_round), 0.62), knob_here, 1000, 1900, "Middle plates")
flap_round = color_mix(flap_round, knob_round, knob_here, 1000, 1850, "Middle relief")
swell = mathop("MULTIPLY", color_mix(mathop("MULTIPLY", chest_round, 2.0), flap_round, is_flap, 1100, 2250, "Belly swell"), is_under)
groove = mathop("MULTIPLY", color_mix(chest_line, flap_line, is_flap, 1100, 2300, "Belly grooves"), is_under)
corner = node("ShaderNodeAmbientOcclusion", "Shaded joints", 900, 2600)
corner.samples = 24
corner.inputs["Distance"].default_value = 0.020
shade = mathop("MULTIPLY", ramp(corner.outputs["AO"], [(0.42, 1.0), (0.74, 0.55), (0.96, 0.0)], 1100, 2600, "Joint shade"), is_under)

calm = color_mix((0.560, 0.405, 0.225), (0.735, 0.605, 0.415), middle.outputs["Fac"], 900, 2800, "Calm cream")
color = color_mix(color, calm, mathop("MULTIPLY", is_under, 0.50), 1200, 2800, "Less speckle below")
color = color_mix(color, (0.600, 0.330, 0.200), mathop("MULTIPLY", mathop("MULTIPLY", is_under, ramp(broad.outputs["Fac"], [(0.45, 0.0), (0.68, 1.0)], 1000, 3000, "Warm patches")), 0.30), 1300, 2800, "Warm blush")
color = color_mix(color, (0.300, 0.175, 0.085), mathop("MULTIPLY", mathop("MULTIPLY", groove, ramp(middle.outputs["Fac"], [(0.32, 0.35), (0.62, 1.0)], 1300, 2600, "Uneven dirt")), 0.70), 1400, 2800, "Dirt in belly grooves")
color = color_mix(color, (0.150, 0.075, 0.035), mathop("MULTIPLY", shade, 0.70), 1500, 2800, "Shaded leg joints")
link(color, bsdf.inputs["Base Color"])

wet_roughness = ramp(
    water.outputs["Fac"],
    [(0.22, 0.27), (0.38, 0.35), (0.50, 0.44),
     (0.62, 0.54), (0.78, 0.62)],
    600, -1000, "Uneven water film"
)

roughness = mathop("ADD", wet_roughness, finish.outputs["Fac"],
                   860, -1000, "Local cuticle finish")
pit_roughness = mathop("MULTIPLY", pit_mask, 0.18,
                       860, -1170, "Dull pits")
roughness = mathop("ADD", roughness, pit_roughness,
                   1080, -1000, "Pore roughness")
scar_roughness = mathop("MULTIPLY", scars, 0.24,
                        1080, -1170, "Worn patches")
roughness = mathop("ADD", roughness, scar_roughness,
                   1300, -1000, "Scuffed chitin")
hair_roughness = mathop("MULTIPLY", hair, 0.17,
                        1300, -1170, "Bristle roughness")
roughness = mathop("ADD", roughness, hair_roughness,
                   1520, -1000, "Wet roughness")
roughness = mathop("MAXIMUM", roughness, 0.115,
                   1740, -1000, "Minimum roughness")
roughness = mathop("MINIMUM", roughness, 0.76,
                   1960, -1000, "Maximum roughness")

link(roughness, bsdf.inputs["Roughness"])

granule_height = mathop("MULTIPLY", granules, 0.76,
                        930, 370, "Granule height")
pit_depth = mathop("MULTIPLY", pit_mask, 0.35,
                   930, 190, "Pore depth")
height = mathop("SUBTRACT", granule_height, pit_depth,
                1160, 350, "Granules and pits")

fiber_height = mathop("MULTIPLY", hair, 0.42,
                      1160, 165, "Sensory fiber relief")
height = mathop("ADD", height, fiber_height,
                1380, 350, "Fine surface relief")
scar_depth = mathop("MULTIPLY", scars, 0.24,
                    1380, 165, "Abrasion depth")
height = mathop("SUBTRACT", height, scar_depth,
                1600, 350, "Worn chitin relief")

height = mathop("ADD", height, mathop("MULTIPLY", swell, 8.0), 1700, 500, "Belly relief")
bump_strength = mathop("MULTIPLY", cuticle_mask, 0.39,
                       1600, 35, "Cuticle bump strength")
bump = node("ShaderNodeBump", "Fine chitin microrelief", 2060, 320)
bump.inputs["Distance"].default_value = 0.00050

link(bump_strength, bump.inputs["Strength"])
link(height, bump.inputs["Height"])
link(bump.outputs["Normal"], bsdf.inputs["Normal"])

mesh.update()
bpy.context.view_layer.objects.active = crab
crab.select_set(True)

print("OFFSET", tuple(offset), fit)
