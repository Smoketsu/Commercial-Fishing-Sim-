import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector
from math import sin, cos, sqrt, pi, floor, exp

random.seed(476192)
rng = random.Random(476192)
gear_rng = random.Random(751892)
skirt_rng = random.Random(841793)

TAU = 2.0 * pi
PERIOD = 80
COUNT = 40
FISH_SLOTS = 11
CHAFE_SLOTS = 5
HANKS = 52
MAX_TRIANGLES = 12000
UP = Vector((0.0, 0.0, 1.0))


# ========================================================================
# Numerical helpers
# ========================================================================

def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def unit(v):
    if v.length_squared < 1.0e-18:
        return Vector((0.0, 0.0, 1.0))
    return v.normalized()


def wrap(a):
    return (a + 40.0) % 80.0 - 40.0


def lerp(a, b, t):
    return a + (b - a) * t


def gaussian(x, width):
    return exp(-((x / width) ** 2))


# ========================================================================
# Loaded net profile
# ========================================================================

PROFILE = [
    (0,  -0.773, 0.109, 0.139, 0.104),
    (1,  -0.736, 0.119, 0.144, 0.112),
    (3,  -0.658, 0.300, 0.181, 0.204),
    (5,  -0.568, 0.461, 0.230, 0.282),
    (7,  -0.477, 0.596, 0.272, 0.353),
    (9,  -0.374, 0.702, 0.301, 0.426),
    (12, -0.217, 0.777, 0.318, 0.488),
    (15, -0.054, 0.808, 0.336, 0.519),
    (18,  0.117, 0.815, 0.342, 0.532),
    (21,  0.291, 0.792, 0.327, 0.521),
    (24,  0.455, 0.761, 0.313, 0.491),
    (27,  0.618, 0.704, 0.297, 0.450),
    (29,  0.718, 0.641, 0.282, 0.401),
    (31,  0.810, 0.535, 0.263, 0.345),
    (33,  0.887, 0.379, 0.236, 0.262),
    (34,  0.919, 0.268, 0.218, 0.197),
    (35,  0.941, 0.137, 0.203, 0.108),
    (36,  0.950, 0.000, 0.193, 0.000),
]


def profile(b):
    b = clamp(b, 0.0, 36.0)

    for i in range(len(PROFILE) - 1):
        p1 = PROFILE[i]
        p2 = PROFILE[i + 1]

        if b <= p2[0]:
            p0 = PROFILE[max(0, i - 1)]
            p3 = PROFILE[min(len(PROFILE) - 1, i + 2)]
            span = p2[0] - p1[0]
            t = (b - p1[0]) / span
            t2 = t * t
            t3 = t2 * t
            result = []

            for k in range(1, 5):
                m1 = (p2[k] - p0[k]) * span / (p2[0] - p0[0])
                m2 = (p3[k] - p1[k]) * span / (p3[0] - p1[0])

                result.append(
                    (2 * t3 - 3 * t2 + 1) * p1[k]
                    + (t3 - 2 * t2 + t) * m1
                    + (-2 * t3 + 3 * t2) * p2[k]
                    + (t3 - t2) * m2
                )

            return result

    return PROFILE[-1][1:]


def theta_at(a, b):
    t = TAU * a / PERIOD
    t += 0.030 * sin(b * 0.34 + 0.3)
    t += 0.022 * sin(t * 3.0 - b * 0.23)
    t += 0.044 * sin(t * 5.0 + 0.19 * b) * exp(-b / 6.0)
    return t


def load_at(b):
    return smooth(0.6, 6.0, b) * (1.0 - smooth(29.5, 36.0, b))


def base_point(a, b):
    if b >= 35.99999:
        return Vector((0.007, 0.950, 0.193))

    y, w, zc, h = profile(b)
    t = theta_at(a, b)
    s, c = sin(t), cos(t)
    load = load_at(b)

    centre = load * (
        0.035 * sin(0.217 * b - 0.55)
        + 0.015 * sin(0.493 * b + 0.21)
    )
    centre += 0.007 * smooth(30.0, 36.0, b)

    front_fold = (
        0.036 * cos(10.0 * t + 0.20 * b)
        + 0.023 * sin(7.0 * t - 0.34 * b)
        + 0.014 * cos(14.0 * t + 0.62)
    ) * exp(-b / 4.35)

    front_fold *= 0.13 + 0.87 * smooth(0.5, 2.4, b)

    rear_weight = smooth(27.0, 34.0, b)
    rear_weight *= 1.0 - smooth(34.5, 36.0, b) * 0.73

    rear_fold = rear_weight * (
        0.037 * cos(6.0 * t + 0.21 * b)
        + 0.018 * sin(4.0 * t - 0.32 * b)
        + 0.010 * cos(9.0 * t + 0.19 * b)
    )

    lump = load * (
        0.024 * sin(t * 3.0 + b * 0.41 + 0.8)
        + 0.019 * cos(t * 5.0 - b * 0.53)
        + 0.008 * sin(t * 7.0 + b * 0.87 + 1.9)
        + 0.003 * cos(t * 11.0 - b * 1.19)
    )

    bulge = (
        0.025 * gaussian(b - 13.1, 3.9) * gaussian(wrap(a - 7.0), 5.9)
        + 0.031 * gaussian(b - 21.8, 3.3) * gaussian(wrap(a + 13.5), 5.0)
        - 0.018 * gaussian(b - 17.3, 3.5) * gaussian(wrap(a + 1.6), 4.0)
        + 0.021 * gaussian(b - 26.0, 3.7) * gaussian(wrap(a - 15.0), 4.9)
    )

    displacement = front_fold + rear_fold + lump + bulge * load
    displacement *= 0.58 + 0.42 * smooth(-0.91, -0.28, c)

    x = centre + w * s * (1.0 - 0.242 * c * load)
    x *= 1.0 + 0.013 * sin(t + 0.33 * b) * load
    x += s * displacement

    z = zc + h * c + c * displacement
    z += load * (0.020 * s + 0.010 * sin(2.0 * t + 0.28 * b))

    y += load * (
        0.012 * sin(3.0 * t + b * 0.29)
        + 0.008 * cos(6.0 * t - b * 0.51)
    )

    y += displacement * (
        0.37 * smooth(28.0, 35.0, b)
        - 0.28 * (1.0 - smooth(1.0, 6.0, b))
    )

    floor_z = 0.0038 + 0.0008 * (0.5 + 0.5 * sin(t * 5.0 + b))
    d = z - floor_z
    z = floor_z + 0.5 * (d + sqrt(d * d + 0.00017))

    return Vector((x, y, z))


def base_normal(a, b):
    if b >= 35.88:
        return Vector((0.0, 1.0, 0.0))

    da = base_point(a + 0.18, b) - base_point(a - 0.18, b)
    db = (
        base_point(a, min(36.0, b + 0.13))
        - base_point(a, max(0.0, b - 0.13))
    )

    return unit(da.cross(db))


# ========================================================================
# Individual fish
# ========================================================================

def fish_width(x):
    p = clamp(x / 0.854)
    w = sqrt(max(0.0, 4.0 * p * (1.0 - p)))
    w *= 1.27 - 0.81 * p
    w += 0.045
    return max(w, clamp((x - 0.784) * 4.24))


class Fish:
    def __init__(self, a, b, length, half_depth, angle, dorsal,
                 seed, anchor, rolled, layer):
        self.a = a
        self.b = b
        self.length = length
        self.half_depth = half_depth
        self.seed = seed
        self.anchor = anchor
        self.rolled = rolled
        self.layer = layer

        va = (
            base_point(a + 0.35, b) - base_point(a - 0.35, b)
        ) / 0.7

        vb = (
            base_point(a, min(35.9, b + 0.35))
            - base_point(a, max(0.0, b - 0.35))
        ) / 0.7

        ea = unit(va)
        la = clamp(va.length, 0.025, 0.078)
        shear = clamp(vb.dot(ea), -0.026, 0.026)
        lb = clamp((vb - ea * vb.dot(ea)).length, 0.037, 0.094)

        ca, sa = cos(angle), sin(angle)

        self.xa = ca * la / length
        self.xb = (ca * shear + sa * lb) / length
        self.ya = -sa * la * dorsal / half_depth
        self.yb = (-sa * shear + ca * lb) * dorsal / half_depth
        self.det = self.xa * self.yb - self.xb * self.ya

        self.bend = (seed - 0.5) * 2.45
        self.code = seed + (1.0 if rolled else 0.0) + 2.0 * layer

    def coords(self, a, b):
        da = a - self.a
        db = b - self.b

        return (
            self.anchor[0] + da * self.xa + db * self.xb,
            self.anchor[1] + da * self.ya + db * self.yb,
            self.code
        )

    def chart(self, x, y):
        dx = x - self.anchor[0]
        dy = y - self.anchor[1]

        return (
            self.a + (dx * self.yb - dy * self.xb) / self.det,
            self.b + (dy * self.xa - dx * self.ya) / self.det
        )

    def sample(self, a, b):
        x, y, unused = self.coords(a, b)
        y += self.bend * (x - 0.112) * (0.93 - x)
        w = fish_width(x)

        d = min(
            x * 7.5,
            (0.889 + 0.134 * abs(y) - x) * 8.5,
            (1.0 - x) * 8.5,
            w - abs(y)
        )

        return x, y, w, d

    def bounds(self):
        corners = [
            self.chart(x, y)
            for x in (-0.045, 1.045)
            for y in (-1.50, 1.50)
        ]

        return (
            min(p[0] for p in corners),
            max(p[0] for p in corners),
            min(p[1] for p in corners),
            max(p[1] for p in corners)
        )


# ========================================================================
# Staggered net chart
# ========================================================================

def refined_edge(a, b):
    return 4 <= b <= 31 and abs(wrap(a + 1)) <= 11.5


chart_faces = {}
parent_faces = {}
fish_lists = {}


def prepare_chart():
    for b in range(35):
        for a in range(-40 + (b & 1), 40, 2):
            originals = (
                ((a, b), (a + 2, b), (a + 1, b + 1)),
                ((a, b), (a + 1, b + 1), (a - 1, b + 1))
            )

            for kind, chart in enumerate(originals):
                parent = (a, b, kind)
                p0, p1, p2 = chart

                if kind == 0 and refined_edge(a, b):
                    m = (a + 1, b)
                    children = ((p0, m, p2), (m, p1, p2))
                elif kind == 1 and refined_edge(a - 1, b + 1):
                    m = (a, b + 1)
                    children = ((p0, p1, m), (p0, m, p2))
                else:
                    children = (chart,)

                parent_faces[parent] = []

                for child, tri in enumerate(children):
                    key = (a, b, kind, child)
                    chart_faces[key] = tri
                    fish_lists[key] = []
                    parent_faces[parent].append(key)


prepare_chart()


def chart_key(a, b):
    if b < 0.0 or b >= 35.0 or abs(a) >= 37.0:
        return None

    row = int(floor(b))
    v = b - row
    left = int(2 * floor((a - (row & 1)) * 0.5) + (row & 1))
    u = a - left

    if u < v:
        parent = (left, row, 1)
    elif u > 2.0 - v:
        parent = (left + 2, row, 1)
    else:
        parent = (left, row, 0)

    children = parent_faces.get(parent)

    if not children:
        return None

    if len(children) == 1:
        return children[0]

    if parent[2] == 0:
        return children[0 if a <= parent[0] + 1.0 else 1]

    return children[0 if a >= parent[0] else 1]


def occupying_fish(a, b):
    key = chart_key(a, b)

    if key is None:
        return None

    for fish in fish_lists[key]:
        data = fish.sample(a, b)

        if data[3] > 0.0:
            return fish, data

    return None


def clipped_polygon(poly, axis, limit, greater):
    if not poly:
        return []

    result = []
    previous = poly[-1]
    prev_inside = (
        previous[axis] >= limit if greater else previous[axis] <= limit
    )

    for current in poly:
        inside = (
            current[axis] >= limit if greater else current[axis] <= limit
        )

        if inside != prev_inside:
            span = current[axis] - previous[axis]

            if abs(span) > 1.0e-12:
                t = (limit - previous[axis]) / span

                result.append((
                    lerp(previous[0], current[0], t),
                    lerp(previous[1], current[1], t)
                ))

        if inside:
            result.append(current)

        previous = current
        prev_inside = inside

    return result


def intersecting_faces(fish):
    amin, amax, bmin, bmax = fish.bounds()

    if amin < -37.0 or amax > 37.0:
        return []

    out = []
    rb = max(0, int(floor(bmin)) - 1)
    re = min(35, int(floor(bmax)) + 2)

    for b in range(rb, re):
        start = int(2 * floor((amin - 2 - (b & 1)) * 0.5) + (b & 1))
        end = int(amax) + 4

        for a in range(start, end, 2):
            for kind in (0, 1):
                for key in parent_faces.get((a, b, kind), ()):
                    poly = [
                        fish.coords(u, v)[:2]
                        for u, v in chart_faces[key]
                    ]

                    if max(q[0] for q in poly) < -0.035:
                        continue
                    if min(q[0] for q in poly) > 1.035:
                        continue
                    if min(q[1] for q in poly) > 1.49:
                        continue
                    if max(q[1] for q in poly) < -1.49:
                        continue

                    poly = clipped_polygon(poly, 0, -0.035, True)
                    poly = clipped_polygon(poly, 0, 1.035, False)
                    poly = clipped_polygon(poly, 1, -1.49, True)
                    poly = clipped_polygon(poly, 1, 1.49, False)

                    if not poly:
                        continue

                    if len(fish_lists[key]) >= FISH_SLOTS:
                        return []

                    out.append(key)

    return out


fish_population = []


def register_fish(fish, faces):
    fish_population.append(fish)

    for key in faces:
        fish_lists[key].append(fish)


def fish_proposal(a, b, layer, anchor=None, visible_head=False):
    if layer == 0:
        length = rng.uniform(0.285, 0.350)
    elif layer == 1:
        length = rng.uniform(0.225, 0.343)
    else:
        length = rng.uniform(0.200, 0.318)

    rolled = False if visible_head else rng.random() < 0.57
    half_depth = length * rng.uniform(0.112, 0.144)

    if rolled:
        half_depth *= rng.uniform(0.82, 0.98)

    if rng.random() < 0.61:
        angle = rng.choice((-1.0, 1.0)) * pi * 0.5
        angle += rng.uniform(-0.88, 0.88)
    else:
        angle = rng.uniform(-pi, pi)

    if anchor is None:
        anchor = (0.112, 0.132)

    return Fish(
        a, b, length, half_depth, angle,
        rng.choice((-1.0, 1.0)),
        rng.uniform(0.021, 0.979),
        anchor, rolled, layer
    )


def populate_fish():
    hero_sites = []

    for b in range(4, 33):
        for a in range(-23, 24):
            if rng.random() < 0.5:
                hero_sites.append((a + 0.5, float(b)))
            else:
                hero_sites.append((float(a), b + 0.5))

    rng.shuffle(hero_sites)
    heroes = []

    for a, b in hero_sites:
        if len(heroes) >= 46:
            break

        a += rng.uniform(-0.075, 0.075)
        b += rng.uniform(-0.075, 0.075)

        if base_point(a, b).z < 0.158:
            continue

        if occupying_fish(a, b) is not None:
            continue

        if any((a - u) ** 2 + (b - v) ** 2 < 5.3 for u, v in heroes):
            continue

        fish = fish_proposal(a, b, 0, visible_head=True)

        samples = [
            fish.chart(x, y)
            for x, y in (
                (0.05, 0.0), (0.17, 0.0), (0.26, 0.4),
                (0.26, -0.4), (0.41, 0.0), (0.57, 0.25),
                (0.65, -0.18), (0.77, 0.0), (0.91, 0.51)
            )
        ]

        if any(v < 2.0 or v > 34.6 or abs(u) > 28.0 for u, v in samples):
            continue

        if sum(occupying_fish(u, v) is None for u, v in samples) < 7:
            continue

        faces = intersecting_faces(fish)

        if faces:
            register_fish(fish, faces)
            heroes.append((a, b))

    for attempt in range(4200):
        a = rng.uniform(-27.0, 27.0)
        b = rng.uniform(2.15, 34.5)

        if base_point(a, b).z < 0.068:
            continue

        if occupying_fish(a, b) is not None:
            continue

        layer = 1 if attempt < 1450 else 2

        anchor = (
            rng.uniform(0.22, 0.69),
            rng.uniform(-0.42, 0.42)
        )

        fish = fish_proposal(a, b, layer, anchor)
        head_a, head_b = fish.chart(0.112, 0.132)

        if not fish.rolled and occupying_fish(head_a, head_b) is None:
            if rng.random() < 0.46:
                fish.rolled = True
                fish.code = fish.seed + 1.0 + 2.0 * layer

        faces = intersecting_faces(fish)

        if faces:
            register_fish(fish, faces)

    for unused in range(1050):
        a = rng.uniform(-25.5, 25.5)
        b = rng.uniform(3.0, 33.9)

        if occupying_fish(a, b) is not None:
            continue

        if base_point(a, b).z < 0.108:
            continue

        fish = fish_proposal(
            a, b, 3,
            (rng.uniform(0.28, 0.58), rng.uniform(-0.23, 0.23))
        )

        fish.rolled = True
        fish.code = fish.seed + 7.0

        faces = intersecting_faces(fish)

        if faces:
            register_fish(fish, faces)


populate_fish()


def fish_relief(a, b):
    record = occupying_fish(wrap(a), b)

    if record is None:
        return -0.0045

    fish, (x, y, w, d) = record
    rounded = sqrt(max(0.0, w * w - y * y))
    tail = smooth(0.73, 0.885, x)
    depth = 1.0 - 0.105 * fish.layer

    return (
        0.0195 * rounded * (1.0 - 0.79 * tail) * depth
        + 0.0032 * smooth(0.0, 0.16, d)
        - 0.005
    )


def sculpt_point(a, b):
    p = base_point(a, b)
    n = base_normal(a, b)

    r = 0.48 * fish_relief(a, b)

    for da, db in (
        (0.39, 0.0), (-0.39, 0.0),
        (0.0, 0.37), (0.0, -0.37)
    ):
        r += 0.13 * fish_relief(a + da, b + db)

    r *= load_at(b) * smooth(0.084, 0.22, p.z)

    if 4.0 < b < 31.0:
        crown = 1.0 - smooth(9.0, 21.0, abs(wrap(a)))

        average = (
            base_point(a - 0.85, b)
            + base_point(a + 0.85, b)
            + base_point(a, b - 0.50)
            + base_point(a, b + 0.50)
        ) * 0.25

        p = p.lerp(average, 0.20 * crown)

    p += n * r
    p.z = max(0.0038, p.z)

    inset = 1.0 - smooth(0.012, 0.148, p.z)
    inset *= smooth(1.0, 5.5, b) * (1.0 - smooth(31.0, 35.0, b))

    p.x *= 1.0 - 0.048 * inset
    p.y = 0.065 + (p.y - 0.065) * (1.0 - 0.028 * inset)

    return p


# ========================================================================
# Shader construction helpers
# ========================================================================

class S:
    def __init__(self, socket):
        self.s = socket

    def __add__(self, b):
        return shader_op('ADD', self, b)

    def __radd__(self, b):
        return shader_op('ADD', b, self)

    def __sub__(self, b):
        return shader_op('SUBTRACT', self, b)

    def __rsub__(self, b):
        return shader_op('SUBTRACT', b, self)

    def __mul__(self, b):
        return shader_op('MULTIPLY', self, b)

    def __rmul__(self, b):
        return shader_op('MULTIPLY', b, self)

    def __truediv__(self, b):
        return shader_op('DIVIDE', self, b)

    def __rtruediv__(self, b):
        return shader_op('DIVIDE', b, self)

    def __neg__(self):
        return shader_op('MULTIPLY', self, -1.0)

    def __abs__(self):
        return shader_op('ABSOLUTE', self)


class Builder:
    def __init__(self, name):
        global sb
        sb = self
        self.mat = bpy.data.materials.new(name)

        if self.mat.node_tree is None:
            self.mat.use_nodes = True

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.index = 0

    def node(self, node_type, label=""):
        node = self.nodes.new(node_type)
        k = self.index
        self.index += 1
        node.location = ((k // 32) * 220, -(k % 32) * 156)

        if label:
            node.label = label

        return node

    def put(self, socket, value):
        if isinstance(value, S):
            self.tree.links.new(value.s, socket)
        elif isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, (tuple, list, Vector)):
            v = tuple(value)

            if socket.type == 'RGBA' and len(v) == 3:
                v += (1.0,)

            socket.default_value = v
        else:
            socket.default_value = float(value)

    def finish(self, color, metallic, roughness, normal):
        bs = self.node('ShaderNodeBsdfPrincipled', "Wet catch and working gear")

        self.put(bs.inputs['Base Color'], color)
        self.put(bs.inputs['Metallic'], metallic)
        self.put(bs.inputs['Roughness'], roughness)
        self.put(bs.inputs['Normal'], normal)

        out = self.node('ShaderNodeOutputMaterial')
        self.tree.links.new(bs.outputs['BSDF'], out.inputs['Surface'])

        x = (self.index // 32 + 2) * 220
        bs.location = (x, 0)
        out.location = (x + 320, 0)

        return self.mat


def shader_op(kind, a, b=None, c=None):
    node = sb.node('ShaderNodeMath')
    node.operation = kind
    sb.put(node.inputs[0], a)

    if b is not None:
        sb.put(node.inputs[1], b)

    if c is not None:
        sb.put(node.inputs[2], c)

    return S(node.outputs[0])


def mx(a, b):
    return shader_op('MAXIMUM', a, b)


def mn(a, b):
    return shader_op('MINIMUM', a, b)


def sat(x):
    return mn(mx(x, 0.0), 1.0)


def ramp(a, b, x):
    node = sb.node('ShaderNodeMapRange')
    node.data_type = 'FLOAT'
    node.interpolation_type = 'SMOOTHSTEP'
    node.clamp = True

    sb.put(node.inputs[0], x)
    sb.put(node.inputs[1], a)
    sb.put(node.inputs[2], b)
    sb.put(node.inputs[3], 0.0)
    sb.put(node.inputs[4], 1.0)

    return S(node.outputs[0])


def frac(x):
    return shader_op('FRACT', x)


def flr(x):
    return shader_op('FLOOR', x)


def sn(x):
    return shader_op('SINE', x)


def shader_sqrt(x):
    return shader_op('SQRT', mx(x, 0.0))


def power(x, y):
    return shader_op('POWER', mx(x, 0.0), y)


def gt(x, y):
    return shader_op('GREATER_THAN', x, y)


def select(a, b, t):
    return a + (b - a) * t


def xyz(x, y, z):
    node = sb.node('ShaderNodeCombineXYZ')

    sb.put(node.inputs[0], x)
    sb.put(node.inputs[1], y)
    sb.put(node.inputs[2], z)

    return node.outputs[0]


def split(v):
    node = sb.node('ShaderNodeSeparateXYZ')
    sb.put(node.inputs[0], v)
    return tuple(S(node.outputs[i]) for i in range(3))


def position():
    return sb.node('ShaderNodeNewGeometry').outputs['Position']


def attr(name):
    node = sb.node('ShaderNodeAttribute', name)
    node.attribute_type = 'GEOMETRY'
    node.attribute_name = name
    return node.outputs['Vector']


def noise(v, scale, detail=3.0, rough=0.60, distortion=0.0):
    node = sb.node('ShaderNodeTexNoise')
    node.noise_dimensions = '3D'

    sb.put(node.inputs['Vector'], v)
    sb.put(node.inputs['Scale'], scale)
    sb.put(node.inputs['Detail'], detail)
    sb.put(node.inputs['Roughness'], rough)
    sb.put(node.inputs['Distortion'], distortion)

    return S(node.outputs['Fac'])


def voronoi(v, scale):
    node = sb.node('ShaderNodeTexVoronoi')
    node.voronoi_dimensions = '3D'
    node.feature = 'F1'
    node.distance = 'EUCLIDEAN'

    sb.put(node.inputs['Vector'], v)
    sb.put(node.inputs['Scale'], scale)

    return S(node.outputs['Distance'])


def mix(a, b, fac, mode='MIX'):
    node = sb.node('ShaderNodeMix')
    node.data_type = 'RGBA'
    node.blend_type = mode
    node.clamp_factor = True
    node.clamp_result = False

    sb.put(node.inputs[0], fac)
    sb.put(node.inputs[6], a)
    sb.put(node.inputs[7], b)

    return node.outputs[2]


def vec_mix(a, b, fac):
    node = sb.node('ShaderNodeMix')
    node.data_type = 'VECTOR'
    node.factor_mode = 'UNIFORM'

    sb.put(node.inputs[0], fac)
    sb.put(node.inputs[4], a)
    sb.put(node.inputs[5], b)

    return node.outputs[1]


def tint(color, factor):
    return mix(color, xyz(factor, factor, factor), 1.0, 'MULTIPLY')


def bump(height, strength, distance, normal=None):
    node = sb.node('ShaderNodeBump')

    sb.put(node.inputs['Height'], height)
    sb.put(node.inputs['Strength'], strength)
    sb.put(node.inputs['Distance'], distance)

    if normal is not None:
        sb.put(node.inputs['Normal'], normal)

    return node.outputs['Normal']


def circle(x, y):
    return shader_sqrt(x * x + y * y)


def region(value, code):
    return 1.0 - ramp(0.08, 0.35, abs(value - code))


# ========================================================================
# Shared material
# ========================================================================

def make_material():
    builder = Builder("CodEnd | Atlantic catch and weathered net gear")

    pos = position()
    px, py, pz = split(pos)
    a, b, lower = split(attr("Loom"))
    kind, aux, unused = split(attr("Surface"))

    weather = noise(pos, 4.9, 4.0, 0.65, 0.18)
    stain = noise(pos, 22.0, 3.5, 0.67, 0.26)
    grain = noise(pos, 183.0, 2.5, 0.62)
    fine = noise(pos, 630.0, 2.0, 0.55)

    buried_a = (
        a * 0.696 + b * 0.174
        + 0.34 * sn(b * 0.83 + a * 0.24)
        + 0.52 * (weather - 0.5)
    )

    buried_row = flr(buried_a)
    buried_y = 2.0 * frac(buried_a) - 1.0

    buried_x = frac(
        b * 0.203 + a * 0.057 + buried_row * 0.618
        + 0.07 * sn(a * 0.71 + b * 0.33)
    )

    buried_seed = frac(buried_row * 0.371 + flr(b * 0.203) * 0.247)

    buried_width = 0.54 + 0.46 * shader_sqrt(
        4.0 * buried_x * (1.0 - buried_x)
    )

    buried_round = shader_sqrt(1.0 - buried_y * buried_y)
    buried_round *= 0.63 + 0.37 * buried_width

    buried_color = mix(
        (0.012, 0.033, 0.041),
        (0.131, 0.181, 0.185),
        buried_round
    )

    buried_color = mix(
        buried_color, (0.008, 0.028, 0.036),
        ramp(0.02, 0.83, buried_y) * 0.73
    )

    buried_color = tint(
        buried_color,
        0.68 + 0.28 * stain + 0.17 * buried_seed
    )

    chosen = xyz(buried_x, buried_y, buried_seed + 7.0)
    info = xyz(buried_width, 0.4, 0.0)
    clearance = 1.0
    coverage = 0.0

    for i in reversed(range(FISH_SLOTS)):
        x, raw_y, code = split(attr("Catch_%02d" % i))
        seed = frac(code)

        y = raw_y + (seed - 0.5) * 2.45 * (x - 0.112) * (0.93 - x)

        p = sat(x / 0.854)

        width = (
            shader_sqrt(4.0 * p * (1.0 - p))
            * (1.27 - 0.81 * p) + 0.045
        )

        width = mx(width, sat((x - 0.784) * 4.24))

        d = mn(
            mn(x * 7.5, (0.889 + 0.134 * abs(y) - x) * 8.5),
            mn((1.0 - x) * 8.5, width - abs(y))
        )

        take = gt(d, 0.0)
        chosen = vec_mix(chosen, xyz(x, y, code), take)
        info = vec_mix(info, xyz(width, d, 1.0), take)
        clearance = select(mn(clearance, abs(d)), d, take)
        coverage = mx(coverage, take)

    fx, fy, code = split(chosen)
    fw, fd, projected = split(info)

    fr = frac(code)
    layer = flr(code * 0.5)
    rolled = flr(code) - 2.0 * layer
    depth = sat(1.0 - layer * 0.215)

    yn = fy / mx(fw, 0.145)
    species = ramp(0.40, 0.54, fr)

    roll_shift = rolled * (0.28 + 0.32 * frac(fr * 8.91))
    dorsal_y = yn + roll_shift + 0.038 * (stain - 0.5)

    flank_round = shader_sqrt(1.0 - mn(1.0, yn * yn))
    body_round = shader_sqrt(fw * fw - fy * fy)

    back = ramp(-0.05, 0.87, dorsal_y)
    belly = ramp(0.12, 0.96, -dorsal_y)

    silver = mix(
        (0.238, 0.314, 0.333),
        (0.509, 0.564, 0.561),
        sat(0.12 + 0.69 * frac(fr * 5.31) + 0.18 * weather)
    )

    silver = mix(silver, (0.178, 0.296, 0.308), species * 0.16)

    dorsal = mix(
        (0.008, 0.036, 0.077),
        (0.008, 0.101, 0.096),
        species
    )

    dorsal = tint(dorsal, 0.70 + 0.50 * stain)

    skin = mix(silver, dorsal, back)
    skin = mix(skin, (0.521, 0.516, 0.452), belly * 0.69)

    tissue = noise(
        xyz(fx * 4.4, fy * 1.8, fr * 14.0),
        1.0, 3.0, 0.62, 0.19
    )

    blush = ramp(0.39, 0.76, tissue)
    blush *= (1.0 - back) * (0.34 + 0.66 * belly)

    skin = mix(skin, (0.445, 0.280, 0.253), blush * 0.39)

    skin = mix(
        skin, (0.148, 0.175, 0.180),
        ramp(0.57, 0.76, stain) * 0.24
    )

    bar_phase = (
        fx * 124.0
        + 3.1 * sn(fy * 4.8 + fx * 11.3 + 23.0 * fr)
        + fy * 3.4 + 37.0 * fr
    )

    bars = ramp(-0.19, 0.69, sn(bar_phase))
    bars *= species * ramp(0.055, 0.48, dorsal_y)
    bars *= ramp(0.153, 0.268, fx) * (1.0 - ramp(0.69, 0.84, fx))
    bars *= 0.68 + 0.31 * stain

    skin = mix(skin, (0.0038, 0.014, 0.022), bars * 0.87)

    scale_row = fy * 13.2 + 0.51 * sn(7.3 * fx + 2.0 * fr)
    scx = frac(fx * 91.0 + 0.5 * flr(scale_row)) - 0.5
    scy = frac(scale_row) - 0.5

    crescent = abs(scx + 0.254 - scy * scy * 1.19)
    scales = 1.0 - ramp(0.022, 0.137, crescent)
    scales *= ramp(0.175, 0.255, fx) * (1.0 - ramp(0.745, 0.858, fx))

    scuff = noise(
        xyz(fx * 15.0, fy * 3.2, fr * 19.0),
        1.0, 3.5, 0.69, 0.31
    )

    missing = ramp(0.552, 0.708, 0.75 * scuff + 0.25 * grain)
    missing *= ramp(0.17, 0.31, fx) * (1.0 - back * 0.67)
    scales *= (0.43 + 0.57 * grain) * (1.0 - 0.94 * missing)

    skin = tint(skin, 0.910 + 0.117 * grain + 0.165 * scales)
    skin = mix(skin, (0.312, 0.277, 0.262), missing * 0.47)

    line = abs(fy + 0.042 + 0.042 * sn(fx * 6.3 + fr))
    line = (1.0 - ramp(0.008, 0.035, line)) * ramp(0.18, 0.28, fx)
    line *= 1.0 - ramp(0.74, 0.85, fx)

    skin = mix(skin, (0.483, 0.536, 0.498), line * 0.43)

    head = 1.0 - ramp(0.162, 0.253, fx)
    skin = mix(skin, (0.118, 0.170, 0.179), head * 0.46)

    gill_curve = fx - 0.223 + 0.064 * fy * fy + 0.018 * fy
    gill = 1.0 - ramp(0.001, 0.015, abs(gill_curve))
    gill *= 1.0 - ramp(0.50, 0.82, abs(fy))

    gill_rim = 1.0 - ramp(0.002, 0.018, abs(gill_curve + 0.015))
    gill_rim *= 1.0 - ramp(0.48, 0.76, abs(fy))

    skin = mix(skin, (0.039, 0.051, 0.051), gill * 0.78)
    skin = mix(skin, (0.393, 0.412, 0.380), gill_rim * 0.59)

    skin = mix(
        skin, (0.296, 0.174, 0.152),
        gill * ramp(0.0, 0.58, -fy) * 0.25
    )

    mouth = abs(fy + 0.108 - 0.57 * fx + 2.3 * fx * fx)
    mouth = (
        (1.0 - ramp(0.009, 0.039, mouth))
        * (1.0 - ramp(0.09, 0.16, fx))
    )

    skin = mix(skin, (0.024, 0.035, 0.035), mouth * 0.67)

    finx = (fx - 0.212) / 0.197
    finy = abs(fy + 0.067 + finx * 0.271)

    fin = ramp(0.0, 0.105, finx) * (1.0 - ramp(0.83, 1.0, finx))
    fin *= 1.0 - ramp(0.008, 0.049, finy - 0.15 * (1.0 - finx))
    fin *= 1.0 - 0.56 * rolled

    fin_rays = 0.5 + 0.5 * sn(finy * 118.0 + fx * 49.0)

    skin = mix(
        skin, (0.097, 0.151, 0.142),
        fin * (0.11 + 0.26 * fin_rays)
    )

    caudal = ramp(0.777, 0.866, fx)

    rays = 0.5 + 0.5 * sn(
        fy * 47.0 / mx(0.44, (fx - 0.755) * 8.1)
    )

    tail_color = mix(
        (0.034, 0.066, 0.068),
        (0.136, 0.171, 0.146),
        rays
    )

    skin = mix(skin, tail_color, caudal * 0.83)

    ex = (fx - 0.112) * 7.36
    ey = fy - 0.132
    eye_distance = circle(ex, ey)

    eye_visible = (1.0 - rolled) * coverage
    eye_visible *= 1.0 - ramp(2.1, 2.9, layer)

    eye = (1.0 - ramp(0.157, 0.193, eye_distance)) * eye_visible
    pupil = (1.0 - ramp(0.134, 0.162, eye_distance)) * eye_visible

    iris_color = mix(
        (0.123, 0.151, 0.150),
        (0.186, 0.208, 0.197),
        grain
    )

    cloudy_pupil = mix(
        (0.014, 0.025, 0.029),
        (0.050, 0.069, 0.071),
        sat(0.59 * stain + 0.41 * grain)
    )

    cloudy_pupil = mix(
        cloudy_pupil, (0.075, 0.090, 0.088),
        (1.0 - ramp(0.015, 0.126, eye_distance)) * 0.23
    )

    skin = mix(skin, iris_color, eye * 0.82)
    skin = mix(skin, cloudy_pupil, pupil * 0.98)

    edge = ramp(0.0, 0.185, fd)
    contact = ramp(0.0, 0.161, clearance)
    bevel = 0.58 + 0.42 * flank_round

    skin = tint(
        skin,
        bevel * (0.51 + 0.49 * edge) * (0.59 + 0.41 * depth)
    )

    local_shadow = mix(
        (0.015, 0.032, 0.038),
        (0.055, 0.083, 0.087),
        stain
    )

    skin = mix(local_shadow, skin, ramp(0.0, 0.092, fd))
    fish_color = mix(buried_color, skin, coverage)
    fish_color = mix(local_shadow, fish_color, 0.35 + 0.65 * contact)

    fish_height = (
        0.76 * body_round * (1.0 - 0.82 * caudal)
        + 0.10 * flank_round
    )

    fish_height *= (0.66 + 0.34 * depth) * edge
    fish_height += 0.044 * eye - 0.040 * gill + 0.019 * fin
    fish_height += 0.009 * scales - 0.011 * missing + 0.004 * grain
    fish_height = select(0.22 * buried_round, fish_height, coverage)
    fish_height *= 0.58 + 0.42 * contact

    drops = voronoi(pos, 43.0)
    bead = (1.0 - ramp(0.034, 0.129, drops)) * ramp(0.48, 0.69, stain)
    bead *= bead

    slime = ramp(0.47, 0.72, 0.70 * weather + 0.30 * stain)

    fish_color = mix(fish_color, (0.440, 0.537, 0.502), bead * 0.12)
    fish_height += 0.048 * bead

    # Net chart shared by the relief and the physical twine.
    rear = ramp(32.0, 34.85, b)
    front = 1.0 - ramp(0.45, 4.4, b)

    u = a + b
    v = a - b

    du = frac(u + 0.5) - 0.5
    dv = frac(v + 0.5) - 0.5

    rear_du = frac(0.50 * a + b * 1.05 + 0.5) - 0.5
    rear_dv = frac(0.50 * a - b * 1.05 + 0.5) - 0.5

    au, av = abs(du), abs(dv)
    dist = mn(au, av)
    gather = mx(front, ramp(29.8, 35.0, b))

    cord_width = 0.069 + 0.039 * gather + 0.012 * (grain - 0.5)
    strand = 1.0 - ramp(cord_width - 0.013, cord_width + 0.015, dist)

    knot_distance = circle(du * 0.89, dv * 1.10)

    knot = 1.0 - ramp(
        0.137 + 0.020 * gather,
        0.180 + 0.031 * gather,
        knot_distance
    )

    rear_dist = mn(abs(rear_du), abs(rear_dv))
    rear_strand = 1.0 - ramp(0.063, 0.101, rear_dist)
    rear_knot = 1.0 - ramp(0.120, 0.177, circle(rear_du, rear_dv))

    net_mask = select(mx(strand, knot), mx(rear_strand, rear_knot), rear)

    contact_dist = mn(abs(du - 0.019), abs(dv + 0.023))
    shadow = 1.0 - ramp(cord_width * 0.62, cord_width * 2.72, contact_dist)
    knot_shadow = 1.0 - ramp(0.121, 0.333, knot_distance)

    fish_color = tint(
        fish_color, 1.0 - 0.41 * mx(shadow, 0.92 * knot_shadow)
    )

    which = gt(au, av)
    across = select(du, dv, which)
    along = select(v, u, which)

    braid = 0.5 + 0.5 * sn(
        TAU * (along * 3.82 + across * 5.4 + 0.16 * grain)
    )

    wrapping = 0.5 + 0.5 * sn(TAU * (du * 12.1 - dv * 8.3))
    salt = ramp(0.58, 0.753, stain * 0.60 + grain * 0.40)

    green = mix(
        (0.0035, 0.025, 0.012),
        (0.019, 0.105, 0.048),
        weather
    )

    green = mix(green, (0.084, 0.156, 0.087), salt * 0.59)

    green = tint(
        green,
        0.72 + 0.27 * braid + 0.17 * fine + 0.16 * knot * wrapping
    )

    green = mix(
        green, (0.146, 0.191, 0.111),
        ramp(0.75, 0.87, fine) * salt * 0.60
    )

    folded = mx(1.0 - ramp(0.65, 3.35, b), ramp(32.35, 35.6, b))

    under_u = frac(a * 0.75 + b * 1.47 + 0.27) - 0.5
    under_v = frac(a * 0.75 - b * 1.31 + 0.13) - 0.5

    under_cord = 1.0 - ramp(
        0.053, 0.120, mn(abs(under_u), abs(under_v))
    )

    fold_color = mix(
        (0.0017, 0.010, 0.005),
        (0.012, 0.048, 0.023),
        stain
    )

    fold_color = mix(
        fold_color,
        tint(green, 0.48 + 0.20 * grain),
        under_cord * 0.96
    )

    fish_color = mix(fish_color, fold_color, folded)

    inner_fold = 1.0 - ramp(-0.95, -0.08, b)
    net_mask *= 1.0 - 0.64 * inner_fold
    fish_color = tint(fish_color, 1.0 - 0.29 * inner_fold)

    catch_color = mix(fish_color, green, net_mask)

    radius = dist / cord_width
    tube_height = shader_sqrt(1.0 - radius * radius)

    knot_radius = knot_distance / 0.178
    knot_height = shader_sqrt(1.0 - knot_radius * knot_radius)

    net_height = mx(tube_height, 1.41 * knot_height)

    rear_radius = rear_dist / 0.109
    rear_height = shader_sqrt(1.0 - rear_radius * rear_radius)
    rear_height = mx(rear_height, rear_knot * 1.25)

    net_height = select(net_height, rear_height, rear)

    net_height += net_mask * (
        0.073 * braid + 0.046 * fine + 0.060 * knot * wrapping
    )

    net_height *= 1.0 - 0.45 * inner_fold

    pressure = ramp(0.08, 0.46, au) * ramp(0.08, 0.46, av)
    surface_height = fish_height + 0.065 * pressure

    surface_height = select(
        surface_height,
        0.146 * under_cord + 0.052 * grain,
        folded
    )

    catch_rough = (
        0.219 + 0.078 * grain + 0.066 * stain
        - 0.098 * bead - 0.029 * slime + 0.041 * missing
    )

    catch_rough = select(catch_rough, 0.268 + 0.04 * grain, eye)

    catch_rough = select(
        catch_rough,
        0.372 + 0.164 * grain + 0.067 * salt,
        net_mask
    )

    catch_rough = mx(catch_rough, folded * 0.415)

    catch_metal = 0.105 + 0.149 * (1.0 - back) + 0.049 * scales
    catch_metal *= 1.0 - net_mask
    catch_metal *= (1.0 - folded) * (1.0 - pupil)
    catch_metal *= 0.52 + 0.48 * coverage

    # Fine yarn caught against the net behind each physical hank.
    # Each projection belongs to a specific mesh hitch.
    drape_mask = 0.0
    drape_shadow = 0.0
    drape_info = xyz(0.0, 0.0, 0.5)
    drape_relief = 0.0

    for i in reversed(range(CHAFE_SLOTS)):
        lateral, progress, seed = split(attr("Chafe_%02d" % i))

        t = sat(progress)
        angle = seed * TAU

        drift = (
            0.041 * sn(angle) * t
            + 0.011 * sn(3.0 * angle + 4.5 * t) * t
        )

        spread = (
            0.0060
            + (0.027 + 0.013 * frac(seed * 7.41))
            * ramp(0.015, 0.78, t)
        )

        transverse = (lateral - drift) / spread
        transverse += 0.048 * sn(angle * 4.0 + t * 8.1)
        transverse += 0.047 * (stain - 0.5)

        comb = transverse * 8.8 + seed * 19.5
        comb += 0.18 * sn(t * 7.2 + angle)

        tooth = abs(frac(comb) - 0.5) * 2.0
        tooth_round = shader_sqrt(1.0 - tooth * tooth)
        comb_id = flr(comb)

        comb_seed = frac(
            sn(comb_id * 12.17 + seed * 19.36) * 3719.21
        )

        ragged = (
            0.64 + 0.29 * comb_seed
            + 0.055 * sn(transverse * 5.3 + angle)
        )

        extent = (
            ramp(-0.040, 0.035, progress)
            * (1.0 - ramp(ragged - 0.08, ragged, progress))
        )

        margin = (
            0.91 + 0.085 * sn(t * 12.0 + angle)
            + 0.15 * (comb_seed - 0.5)
        )

        envelope = 1.0 - ramp(
            margin - 0.085, margin + 0.055, abs(transverse)
        )

        individual = 1.0 - ramp(
            0.71 + 0.18 * comb_seed,
            0.98,
            tooth
        )

        separation = ramp(0.13, 0.72, t)

        yarn_mask = extent * envelope * (
            1.0 - separation * (1.0 - individual)
        )

        hitch_dist = circle(
            lateral / 0.012,
            progress / 0.067
        )

        local_hitch = 1.0 - ramp(0.68, 1.10, hitch_dist)
        mask = mx(yarn_mask, local_hitch)

        shadow_mask = (
            extent
            * (1.0 - ramp(0.84, 1.30, abs(transverse)))
        )

        drape_shadow = mx(drape_shadow, shadow_mask)

        drape_info = vec_mix(
            drape_info,
            xyz(t * 0.19, transverse * 1.28 + 1.30, seed),
            mask
        )

        drape_relief = mx(
            drape_relief,
            mask * (0.55 + 0.44 * tooth_round + 0.035 * grain)
        )

        drape_mask = mx(drape_mask, mask)

    drape_length, drape_u, drape_seed = split(drape_info)

    catch_color = tint(
        catch_color,
        1.0 - 0.24 * drape_shadow * (1.0 - drape_mask)
    )

    # Working rope and hardware.
    is_rope = gt(kind, 0.5)
    is_orange = region(kind, 2.0)
    is_lacing = region(kind, 3.0)
    is_tan = region(kind, 4.0)
    is_metal = region(kind, 5.0)
    is_blue = region(kind, 6.0)
    is_split = region(kind, 7.0)
    is_dark = region(kind, 8.0)
    is_olive = region(kind, 9.0)
    is_hitch = region(kind, 10.0)

    polyethylene = mx(
        mx(mx(is_orange, is_split), mx(is_blue, is_olive)),
        mx(is_dark, is_hitch)
    )

    length = a
    turn = b
    variation = lower

    dirt = noise(pos, 8.2, 4.0, 0.65, 0.32)
    rope_weather = noise(pos, 46.0, 3.5, 0.66, 0.14)

    pitch = 0.0092 + 0.0228 * is_lacing + 0.0268 * is_tan
    pitch += 0.0148 * is_orange + 0.0038 * is_split + 0.0198 * is_dark

    strands = 3.0 + is_orange

    twist = TAU * (
        turn * strands - length / pitch
        + (rope_weather - 0.5) * 0.16
    )

    ridges = 0.5 + 0.5 * sn(twist)

    counter = 0.5 + 0.5 * sn(
        TAU * (turn * strands * 3.0 + length / (pitch * 0.41))
    )

    grooves = power(1.0 - ridges, 2.65)

    fibre = noise(
        xyz(length * 28.0, turn * 15.0, variation * 4.0),
        2.85, 3.0, 0.58, 0.22
    )

    rope_salt = ramp(
        0.51, 0.77,
        0.47 * rope_weather + 0.31 * dirt + 0.22 * variation
    )

    chafe = ramp(0.65, 0.83, fine) * ramp(0.40, 0.69, rope_weather)

    dark = (0.003, 0.020, 0.010)
    light = (0.019, 0.105, 0.046)
    faded = (0.116, 0.176, 0.097)

    dark = mix(dark, (0.007, 0.029, 0.014), is_lacing)
    light = mix(light, (0.049, 0.148, 0.071), is_lacing)
    faded = mix(faded, (0.196, 0.224, 0.124), is_lacing)

    dark = mix(dark, (0.087, 0.055, 0.021), is_tan)
    light = mix(light, (0.339, 0.245, 0.116), is_tan)
    faded = mix(faded, (0.520, 0.432, 0.254), is_tan)

    rope_color = mix(dark, light, sat(0.69 * dirt + 0.35 * variation))
    rope_color = mix(rope_color, faded, 0.64 * rope_salt)

    rope_color = tint(
        rope_color,
        0.70 + 0.24 * fibre + 0.22 * ridges
        + 0.11 * counter - 0.17 * grooves
    )

    rope_color = mix(rope_color, faded, chafe * 0.87)

    # Shared individual-fibre treatment on the physical and pressed strands.
    yarn_length = select(drape_length, length, is_rope)
    yarn_turn = select(drape_u, turn, is_rope)
    yarn_variation = select(drape_seed, variation, is_rope)

    waviness = noise(
        xyz(yarn_turn * 3.3, yarn_length * 7.2, yarn_variation * 13.0),
        1.0, 2.0, 0.54, 0.04
    )

    path_u = (
        yarn_turn
        + 0.030 * (waviness - 0.5)
        + 0.010 * sn(yarn_length * 38.0 + yarn_variation * 17.0)
        + 0.004 * sn(yarn_length * 105.0 + yarn_turn * 8.0)
    )

    yarn_phase = path_u * 6.0 + yarn_variation * 13.8
    yarn_id = flr(yarn_phase)
    yarn_d = abs(frac(yarn_phase) - 0.5) * 2.0
    yarn_round = shader_sqrt(1.0 - yarn_d * yarn_d)

    fibre_phase = (
        path_u * 16.0
        + 0.087 * sn(yarn_length * 66.0 + yarn_variation * 8.5)
        + 0.09 * (rope_weather - 0.5)
    )

    fibre_id = flr(fibre_phase)
    fibre_d = abs(frac(fibre_phase) - 0.5) * 2.0
    fibre_round = shader_sqrt(1.0 - fibre_d * fibre_d)

    fine_phase = (
        path_u * 39.0
        + 0.13 * sn(yarn_length * 79.0 + yarn_variation * 18.4)
    )

    fine_d = abs(frac(fine_phase) - 0.5) * 2.0
    fine_round = shader_sqrt(1.0 - fine_d * fine_d)

    yarn_seed = frac(
        sn(yarn_id * 12.9898 + yarn_variation * 41.7) * 3179.23
    )

    fibre_seed = frac(
        sn(fibre_id * 7.319 + yarn_variation * 24.1) * 1453.17
    )

    lengthwise = noise(
        xyz(path_u * 24.0, yarn_length * 5.0, yarn_variation * 21.0),
        1.0, 2.5, 0.55, 0.04
    )

    fuzz = noise(
        xyz(path_u * 73.0, yarn_length * 27.0, yarn_variation * 36.0),
        1.0, 2.0, 0.53, 0.05
    )

    orange_tone = sat(
        0.49 * yarn_variation
        + 0.22 * yarn_seed
        + 0.12 * fibre_seed
        + 0.10 * lengthwise
        + 0.07 * dirt
        + 0.18 * is_split
        - 0.22 * is_dark
    )

    orange_color = mix(
        (0.143, 0.038, 0.013),
        (0.460, 0.112, 0.032),
        ramp(0.015, 0.47, orange_tone)
    )

    orange_color = mix(
        orange_color,
        (0.637, 0.218, 0.086),
        ramp(0.39, 0.75, orange_tone)
    )

    orange_color = mix(
        orange_color,
        (0.696, 0.349, 0.201),
        ramp(0.68, 0.98, orange_tone) * 0.89
    )

    blue_color = mix(
        (0.024, 0.067, 0.094),
        (0.112, 0.213, 0.252),
        0.58 * yarn_seed + 0.42 * yarn_variation
    )

    olive_color = mix(
        (0.030, 0.070, 0.036),
        (0.115, 0.204, 0.109),
        0.55 * yarn_seed + 0.45 * yarn_variation
    )

    blue_tracer = ramp(0.970, 0.993, fibre_seed)
    olive_tracer = 1.0 - ramp(0.010, 0.027, fibre_seed)

    orange_color = mix(
        orange_color, blue_color,
        mx(is_blue, blue_tracer * 0.69)
    )

    orange_color = mix(
        orange_color, olive_color,
        mx(is_olive, olive_tracer * 0.66)
    )

    filament_light = (
        0.49 + 0.21 * yarn_round
        + 0.20 * fibre_round + 0.085 * fine_round
        + 0.092 * lengthwise + 0.072 * fuzz
    )

    orange_color = tint(orange_color, 1.08 * filament_light)

    deck_wet = 1.0 - ramp(0.004, 0.060, pz)

    deck_dirt = ramp(
        0.40, 0.69,
        0.47 * dirt + 0.30 * rope_weather + 0.23 * lengthwise
    )

    orange_color = mix(
        orange_color,
        (0.158, 0.145, 0.126),
        deck_dirt * (0.10 + 0.28 * deck_wet)
    )

    orange_color = tint(
        orange_color,
        1.0 - deck_wet * (0.11 + 0.16 * (1.0 - dirt))
    )

    loose_hair = ramp(0.63, 0.80, fuzz) * ramp(0.47, 0.72, grain)

    orange_color = mix(
        orange_color,
        (0.614, 0.353, 0.207),
        loose_hair * 0.31 * (1.0 - mx(is_blue, is_olive))
    )

    # Loose strands: one faded orange each, slow light and dark along it, grime only at the deck.
    slow = noise(xyz(yarn_variation * 37.0, yarn_length * 8.0, 0.0), 1.0, 1.0, 0.4, 0.0)
    strand_color = mix((0.370, 0.130, 0.058), (0.520, 0.238, 0.125), ramp(0.05, 0.55, yarn_variation))
    strand_color = mix(strand_color, (0.570, 0.350, 0.230), ramp(0.55, 1.0, yarn_variation))
    strand_color = mix(strand_color, (0.085, 0.170, 0.205), is_blue)
    strand_color = mix(strand_color, (0.088, 0.160, 0.085), is_olive)
    strand_color = tint(strand_color, (0.92 + 0.52 * slow) * (0.60 + 0.55 * yarn_seed) * (0.40 + 0.38 * yarn_round + 0.34 * fibre_round))  # dark gaps between the yarns of each rope end
    grime = (1.0 - ramp(0.002, 0.022, pz)) * (0.08 + 0.26 * ramp(0.35, 0.65, dirt))
    orange_color = mix(strand_color, (0.135, 0.120, 0.100), grime)

    hitch_color = mix(
        (0.155, 0.044, 0.015),
        (0.496, 0.163, 0.057),
        variation * 0.67 + 0.33 * rope_weather
    )

    hitch_color = tint(
        hitch_color,
        0.71 + 0.23 * ridges + 0.16 * fibre
    )

    orange_color = mix(orange_color, hitch_color, is_hitch)

    catch_color = mix(
        catch_color,
        tint(orange_color, 0.76 + 0.14 * grain),
        drape_mask
    )

    rope_color = mix(rope_color, orange_color, polyethylene)

    rope_height = (
        0.58 * ridges + 0.14 * counter + 0.22 * fibre + 0.084 * fine
    )

    orange_height = (
        0.32 * yarn_round
        + 0.35 * fibre_round
        + 0.14 * fine_round
        + 0.12 * lengthwise
        + 0.085 * fuzz
        + 0.040 * loose_hair
    )

    orange_height = select(
        orange_height,
        0.58 * ridges + 0.21 * counter + 0.16 * fibre,
        is_hitch
    )

    rope_height = select(rope_height, orange_height, polyethylene)

    rope_rough = 0.393 + 0.121 * rope_weather + 0.083 * chafe - 0.049 * dirt
    rope_rough += 0.027 * is_tan

    yarn_rough = (
        0.445 + 0.096 * fuzz + 0.057 * deck_dirt
        + 0.048 * loose_hair - 0.092 * deck_wet
    )

    rope_rough = select(rope_rough, yarn_rough, polyethylene)
    catch_rough = select(catch_rough, yarn_rough, drape_mask)
    catch_metal *= 1.0 - drape_mask

    net_height = select(
        net_height,
        0.91 * drape_relief + 0.46 * orange_height,
        drape_mask
    )

    surface_height += 0.13 * drape_relief

    metal_grain = noise(pos, 278.0, 2.8, 0.61)
    tarnish = noise(pos, 48.0, 4.0, 0.66, 0.26)
    oxidation = ramp(0.58, 0.75, 0.72 * tarnish + 0.28 * metal_grain)

    metal_color = mix(
        (0.108, 0.132, 0.137),
        (0.363, 0.390, 0.379),
        metal_grain
    )

    metal_color = mix(
        metal_color,
        (0.109, 0.047, 0.016),
        oxidation * 0.86
    )

    color = mix(catch_color, rope_color, is_rope)
    color = mix(color, metal_color, is_metal)

    roughness = select(catch_rough, rope_rough, is_rope)
    roughness = select(roughness, 0.246 + 0.18 * tarnish, is_metal)

    metallic = select(catch_metal, 0.0, is_rope)
    metallic = select(metallic, 0.85 - 0.49 * oxidation, is_metal)

    macro_height = select(surface_height, 0.0, is_rope)

    detail_height = select(
        net_height,
        rope_height * (0.39 + 0.22 * polyethylene),
        is_rope
    )

    detail_height = select(detail_height, 0.095 * metal_grain, is_metal)

    normal = bump(macro_height, 0.68, 0.0137)
    normal = bump(detail_height, 0.85, 0.00410, normal)
    normal = bump(fine, 0.15, 0.00024, normal)

    return builder.finish(color, metallic, roughness, normal)


shared_material = make_material()


# ========================================================================
# Mesh assembly
# ========================================================================

class Assembly:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.kinds = []
        self.smooth = []
        self.loom = []
        self.projections = []
        self.chafe_projections = {}
        self.open_faces = 0
        self.triangles = 0

    def vertex(self, p):
        self.verts.append(Vector(p))
        return len(self.verts) - 1

    def face(self, indices, kind, coords=None, smooth_face=True,
             projections=None):
        indices = tuple(indices)

        assert len(indices) >= 3
        assert len(set(indices)) == len(indices)

        self.faces.append(indices)
        self.kinds.append(kind)
        self.smooth.append(smooth_face)

        if coords is None:
            coords = [(0.0, 0.0, 0.5)] * len(indices)

        assert len(coords) == len(indices)

        self.loom.append(tuple(coords))
        self.projections.append(projections)
        self.triangles += len(indices) - 2

    def build(self, name, origin, transform, material):
        me = bpy.data.meshes.new(name + "_Mesh")

        used = sorted({
            i for face in self.faces for i in face
        })

        remap = {old: new for new, old in enumerate(used)}

        vertices = [
            tuple(transform(self.verts[i]) - origin) for i in used
        ]

        faces = [
            tuple(remap[i] for i in face) for face in self.faces
        ]

        me.from_pydata(vertices, [], faces)
        me.materials.append(material)
        me.update()

        loom = me.attributes.new(
            name="Loom", type='FLOAT_VECTOR', domain='CORNER'
        )

        values = []

        for face_coords in self.loom:
            for co in face_coords:
                values.extend(co)

        loom.data.foreach_set("vector", values)

        surface = me.attributes.new(
            name="Surface", type='FLOAT_VECTOR', domain='CORNER'
        )

        values = []

        for face, kind in zip(self.faces, self.kinds):
            values.extend([float(kind), 0.0, 0.0] * len(face))

        surface.data.foreach_set("vector", values)

        for k in range(FISH_SLOTS):
            attribute = me.attributes.new(
                name="Catch_%02d" % k,
                type='FLOAT_VECTOR',
                domain='CORNER'
            )

            values = []

            for face, projections in zip(self.faces, self.projections):
                if projections is not None and k < len(projections):
                    for co in projections[k]:
                        values.extend(co)
                else:
                    values.extend([-3.0, 3.0, 0.5] * len(face))

            attribute.data.foreach_set("vector", values)

        for k in range(CHAFE_SLOTS):
            attribute = me.attributes.new(
                name="Chafe_%02d" % k,
                type='FLOAT_VECTOR',
                domain='CORNER'
            )

            values = []

            for index, face in enumerate(self.faces):
                projections = self.chafe_projections.get(index)

                if projections is not None and k < len(projections):
                    for co in projections[k]:
                        values.extend(co)
                else:
                    values.extend([1.0, -3.0, 0.5] * len(face))

            attribute.data.foreach_set("vector", values)

        for poly, smooth_face in zip(me.polygons, self.smooth):
            poly.material_index = 0
            poly.use_smooth = smooth_face

        me.update()

        bm = bmesh.new()
        bm.from_mesh(me)
        # Loose strands are thin open ribbons, already facing outward; all else must be closed.
        closed = [f for f in bm.faces if all(e.is_manifold for e in f.edges)]
        assert len(bm.faces) - len(closed) == self.open_faces, (
            name + " has an open or non-manifold edge"
        )
        bmesh.ops.recalc_face_normals(bm, faces=closed)
        bm.normal_update()

        unseen = set(closed)

        while unseen:
            first = unseen.pop()
            component = [first]
            stack = [first]

            while stack:
                current = stack.pop()

                for edge in current.edges:
                    for neighbour in edge.link_faces:
                        if neighbour in unseen:
                            unseen.remove(neighbour)
                            stack.append(neighbour)
                            component.append(neighbour)

            reference = component[0].verts[0].co.copy()
            volume = 0.0

            for face in component:
                coords = [v.co - reference for v in face.verts]
                p0 = coords[0]

                for k in range(1, len(coords) - 1):
                    volume += p0.dot(coords[k].cross(coords[k + 1]))

            if volume < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.update()

        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin

        return obj


body = Assembly()
tie = Assembly()


def available():
    return MAX_TRIANGLES - 8 - body.triangles - tie.triangles


def tube(assembly, points, radii, sides, kind, variation=0.5,
         closed=False, first_axis=None, axes=None, flatten=1.0,
         phase=0.0, floor_contact=False):

    pts = [Vector(p) for p in points]
    count = len(pts)

    if count < 2:
        return

    if isinstance(radii, (int, float)):
        radii = [radii] * count

    if isinstance(flatten, (int, float)):
        flatten = [flatten] * count

    assert len(radii) == count
    assert len(flatten) == count
    assert axes is None or len(axes) == count

    tangents = []
    lengths = [0.0]

    for j in range(count):
        if closed:
            tangent = pts[(j + 1) % count] - pts[(j - 1) % count]
        elif j == 0:
            tangent = pts[1] - pts[0]
        elif j == count - 1:
            tangent = pts[-1] - pts[-2]
        else:
            tangent = pts[j + 1] - pts[j - 1]

        tangents.append(unit(tangent))

        if j:
            lengths.append(lengths[-1] + (pts[j] - pts[j - 1]).length)

    tube_rings = []
    axis = Vector(first_axis) if first_axis is not None else UP.copy()
    previous_axis = None

    for j, (p, tangent) in enumerate(zip(pts, tangents)):
        if axes is not None:
            axis = Vector(axes[j])

        axis = axis - tangent * axis.dot(tangent)

        if axis.length_squared < 1.0e-10:
            axis = tangent.cross(Vector((1, 0, 0)))

            if axis.length_squared < 1.0e-10:
                axis = tangent.cross(Vector((0, 1, 0)))

        axis.normalize()

        if previous_axis is not None and axis.dot(previous_axis) < 0.0:
            axis.negate()

        previous_axis = axis.copy()
        side = unit(tangent.cross(axis))
        ring_points = []

        for k in range(sides):
            angle = TAU * k / sides + phase
            offset = axis * (cos(angle) * flatten[j]) + side * sin(angle)
            ring_points.append(p + offset * radii[j])

        if floor_contact:
            bottom = min(q.z for q in ring_points)

            if bottom < 0.00035:
                lift = 0.00035 - bottom

                for q in ring_points:
                    q.z += lift

        tube_rings.append([assembly.vertex(q) for q in ring_points])

    segments = count if closed else count - 1

    for j in range(segments):
        nxt = (j + 1) % count
        l0 = lengths[j]

        l1 = lengths[nxt] if nxt else (
            lengths[-1] + (pts[0] - pts[-1]).length
        )

        for k in range(sides):
            kn = (k + 1) % sides
            v0, v1 = k / sides, (k + 1) / sides

            assembly.face(
                (tube_rings[j][k], tube_rings[j][kn],
                 tube_rings[nxt][kn], tube_rings[nxt][k]),
                kind,
                ((l0, v0, variation), (l0, v1, variation),
                 (l1, v1, variation), (l1, v0, variation))
            )

    if not closed:
        assembly.face(
            list(reversed(tube_rings[0])), kind,
            [(0.0, k / sides, variation) for k in reversed(range(sides))],
            False
        )

        assembly.face(
            tube_rings[-1], kind,
            [(lengths[-1], k / sides, variation) for k in range(sides)],
            False
        )


def compact_knot(assembly, centre, axis, normal, half_length,
                 half_width, half_height, kind, variation, phase=0.21):
    n = unit(Vector(normal))
    axis = Vector(axis)
    axis -= n * axis.dot(n)

    if axis.length_squared < 1.0e-10:
        axis = n.cross(Vector((0.0, 1.0, 0.0)))

        if axis.length_squared < 1.0e-10:
            axis = n.cross(Vector((1.0, 0.0, 0.0)))

    axis.normalize()
    side = unit(n.cross(axis))
    centre = Vector(centre)

    points = [
        centre - axis * half_length,
        centre + axis * half_length
    ]

    for k in range(4):
        angle = TAU * k / 4.0 + phase

        points.append(
            centre + side * (cos(angle) * half_width)
            + n * (sin(angle) * half_height)
        )

    low = min(p.z for p in points)

    if low < 0.00035:
        for p in points:
            p.z += 0.00035 - low

    indices = [assembly.vertex(p) for p in points]
    poles = indices[:2]
    equator = indices[2:]

    for k in range(4):
        kn = (k + 1) % 4

        assembly.face(
            (poles[0], equator[kn], equator[k]), kind,
            ((0.0, (k + 0.5) / 4.0, variation),
             (half_length, (k + 1) / 4.0, variation),
             (half_length, k / 4.0, variation))
        )

        assembly.face(
            (poles[1], equator[k], equator[kn]), kind,
            ((2.0 * half_length, (k + 0.5) / 4.0, variation),
             (half_length, k / 4.0, variation),
             (half_length, (k + 1) / 4.0, variation))
        )


# ========================================================================
# Closed catch sculpt
# ========================================================================

lookup = {}
rings = []


def build_catch_vertices():
    for b in range(36):
        ring = []

        for j in range(COUNT):
            a = 2 * j + (b & 1)
            index = body.vertex(sculpt_point(a, b))
            lookup[(a % PERIOD, b)] = index
            ring.append(index)

        rings.append(ring)

        for j in range(COUNT):
            a = 2 * j + (b & 1)

            if refined_edge(a, b):
                lookup[((a + 1) % PERIOD, b)] = body.vertex(
                    sculpt_point(a + 1, b)
                )


build_catch_vertices()


def index_at(a, b):
    return lookup[(int(a) % PERIOD, int(b))]


def surface_at(a, b):
    return body.verts[index_at(a, b)]


def lower_value(a, b):
    p = base_point(a, b)
    down = smooth(-0.19, 0.20, -cos(theta_at(a, b)))
    return clamp((0.182 - p.z) / 0.111) * down


def loom_at(a, b):
    return float(a), float(b), lower_value(a, b)


def build_catch_faces():
    bottom_start = 8
    bottom_end = 28

    def in_contact_patch(a, b):
        t = a % PERIOD
        return bottom_start <= b <= bottom_end and 30 <= t <= 50

    for key, chart in chart_faces.items():
        if all(in_contact_patch(a, b) for a, b in chart):
            continue

        indices = [index_at(a, b) for a, b in chart]
        corner_coords = [loom_at(a, b) for a, b in chart]

        projections = [
            [fish.coords(a, b) for a, b in chart]
            for fish in fish_lists[key]
        ]

        body.face(indices, 0, corner_coords, True, projections)

    boundary = {}

    for row in range(bottom_start, bottom_end + 1):
        left = 30 + (row & 1)
        right = 50 - (row & 1)

        if row in (bottom_start, bottom_end):
            boundary[row] = list(range(left, right + 1, 2))
        else:
            boundary[row] = [left, 40, right]

        if (40, row) not in lookup:
            p = sculpt_point(40, row)
            p.z = 0.00035
            lookup[(40, row)] = body.vertex(p)
        else:
            body.verts[index_at(40, row)].z = 0.00035

    def bottom_face(points):
        body.face(
            [index_at(a, b) for a, b in points],
            0,
            [(float(a), float(b), 1.0) for a, b in points]
        )

    for row in range(bottom_start, bottom_end):
        lo = boundary[row]
        hi = boundary[row + 1]

        if row == bottom_start:
            for j in range(len(lo) - 1):
                bottom_face((
                    (lo[j], row),
                    (lo[j + 1], row),
                    (40, row + 1)
                ))

            bottom_face((
                (lo[0], row),
                (40, row + 1),
                (hi[0], row + 1)
            ))

            bottom_face((
                (lo[-1], row),
                (hi[-1], row + 1),
                (40, row + 1)
            ))

        elif row == bottom_end - 1:
            for j in range(len(hi) - 1):
                bottom_face((
                    (40, row),
                    (hi[j + 1], row + 1),
                    (hi[j], row + 1)
                ))

            bottom_face((
                (lo[0], row),
                (40, row),
                (hi[0], row + 1)
            ))

            bottom_face((
                (40, row),
                (lo[-1], row),
                (hi[-1], row + 1)
            ))

        else:
            for j in range(2):
                bottom_face((
                    (lo[j], row),
                    (lo[j + 1], row),
                    (hi[j + 1], row + 1)
                ))

                bottom_face((
                    (lo[j], row),
                    (hi[j + 1], row + 1),
                    (hi[j], row + 1)
                ))

    end_pole = body.vertex(base_point(0, 36))

    for j in range(COUNT):
        a = 2 * j + 1

        body.face(
            (index_at(a, 35), index_at(a + 2, 35), end_pole),
            0,
            (loom_at(a, 35), loom_at(a + 2, 35), (a + 1.0, 36.0, 0.0))
        )

    return end_pole


pole = build_catch_faces()
catch_face_count = len(body.faces)


def horizontal_sample(left, row, u):
    left = int(left)
    row = int(row)
    u = clamp(u, 0.0, 2.0)

    p0 = surface_at(left, row)
    p1 = surface_at(left + 2, row)

    mid_key = ((left + 1) % PERIOD, row)

    if mid_key in lookup:
        mid = body.verts[lookup[mid_key]]

        if u <= 1.0:
            return p0.lerp(mid, u)

        return mid.lerp(p1, u - 1.0)

    return p0.lerp(p1, u * 0.5)


def ring_sample(a, row):
    row = max(0, min(35, int(row)))
    parity = row & 1
    left = 2 * floor((a - parity) * 0.5) + parity
    return horizontal_sample(left, row, a - left)


def mesh_sample(a, b):
    if b <= 0.0:
        return ring_sample(a, 0)

    if b >= 36.0:
        return body.verts[pole].copy()

    if b >= 35.0:
        return ring_sample(a, 35).lerp(body.verts[pole], b - 35.0)

    row = int(floor(b))
    v = b - row
    parity = row & 1
    left = 2 * floor((a - parity) * 0.5) + parity
    u = a - left

    if v < 1.0e-10:
        return horizontal_sample(left, row, u)

    if u < v:
        apex = surface_at(left, row)
        upper = horizontal_sample(left - 1, row + 1, 1.0 + u / v)
        return apex.lerp(upper, v)

    if u > 2.0 - v:
        apex = surface_at(left + 2, row)
        upper = horizontal_sample(
            left + 1, row + 1, 1.0 + (u - 2.0) / v
        )
        return apex.lerp(upper, v)

    apex = surface_at(left + 1, row + 1)

    base = horizontal_sample(
        left, row,
        1.0 + (u - 1.0) / max(1.0 - v, 1.0e-10)
    )

    return base.lerp(apex, v)


def surface_normal(a, b):
    if b > 34.7:
        return base_normal(a, b)

    da = mesh_sample(a + 0.27, b) - mesh_sample(a - 0.27, b)

    db = (
        mesh_sample(a, min(35.0, b + 0.25))
        - mesh_sample(a, max(0.0, b - 0.25))
    )

    n = unit(da.cross(db))

    return unit(n * 0.76 + base_normal(a, b) * 0.24)


# ========================================================================
# Closed gathering and genuinely open folded twine
# ========================================================================

CORE_PROFILE = [
    (-0.802, 0.105, 0.090, 0.132, -0.001, 0.005),
    (-0.821, 0.096, 0.067, 0.098, -0.007, 0.014),
    (-0.839, 0.082, 0.044, 0.062, -0.019, 0.017),
    (-0.853, 0.065, 0.027, 0.036, -0.029, 0.014),
    (-0.866, 0.044, 0.012, 0.017, -0.037, 0.008),
]


def gathered_point(j, k):
    y, w, h, zc, shift, amplitude = CORE_PROFILE[k]
    t = TAU * j / 20.0
    f = (k + 1.0) / 5.0

    angle = t + 0.23 * f + 0.06 * sin(3.0 * t + f)

    pleat = amplitude * (
        0.64 * sin(6.0 * t + 0.32 * k)
        + 0.36 * cos(4.0 * t - 0.55 * k)
    )

    x = shift + (w + pleat) * sin(angle)
    z = zc + (h + 0.55 * pleat) * cos(angle)

    z += 0.004 * f * sin(3.0 * t + 0.7)
    y += 0.004 * f * sin(5.0 * t + 0.3 * k)

    return Vector((x, y, max(0.003, z)))


def core_coord(j, k):
    return (float(j), -0.55 - k * 0.94, 0.0)


def build_loose_net():
    start_vertex = len(body.verts)

    for unused in range(7):
        rng.choice((-1, 1))

        for unused_draw in range(6):
            rng.random()

    core = []

    for k in range(len(CORE_PROFILE)):
        core.append([
            body.vertex(gathered_point(j, k)) for j in range(20)
        ])

    for j in range(20):
        jn = (j + 1) % 20
        a = 2 * j

        p = rings[0][a]
        q = rings[0][(a + 1) % 40]
        r = rings[0][(a + 2) % 40]
        s = core[0][j]
        t = core[0][jn]

        body.face(
            (p, s, q), 0,
            ((float(j), 0.0, 0.0),
             core_coord(j, 0),
             (j + 0.5, 0.0, 0.0))
        )

        body.face(
            (q, s, t, r), 0,
            ((j + 0.5, 0.0, 0.0),
             core_coord(j, 0),
             core_coord(j + 1, 0),
             (j + 1.0, 0.0, 0.0))
        )

    for k in range(len(core) - 1):
        for j in range(20):
            jn = (j + 1) % 20

            body.face(
                (core[k][j], core[k + 1][j],
                 core[k + 1][jn], core[k][jn]),
                0,
                (core_coord(j, k), core_coord(j, k + 1),
                 core_coord(j + 1, k + 1), core_coord(j + 1, k))
            )

    closed_end = body.vertex((-0.039, -0.873, 0.016))

    for j in range(20):
        body.face(
            (core[-1][j], closed_end, core[-1][(j + 1) % 20]),
            0,
            (core_coord(j, 4),
             (j + 0.5, -5.13, 0.0),
             core_coord(j + 1, 4))
        )

    web_rows = 7
    web_span = 18
    web = {}
    web_normals = {}

    web_y = (-0.799, -0.829, -0.852, -0.871, -0.891, -0.916, -0.943)
    web_w = (0.119, 0.131, 0.149, 0.159, 0.166, 0.163, 0.157)
    web_z = (0.246, 0.208, 0.164, 0.113, 0.064, 0.028, 0.009)
    web_side_z = (0.115, 0.086, 0.058, 0.032, 0.015, 0.007, 0.005)
    web_shift = (0.0, -0.003, -0.011, -0.021, -0.030, -0.038, -0.041)

    def web_point(i, k):
        r = (i - 9.0) / 9.0
        f = k / 6.0
        t = r * 1.48

        c = max(0.0, cos(t))
        s = sin(t)

        fold = (
            0.68 * sin(3.1 * pi * r + 0.40 * k + 0.4)
            + 0.32 * sin(5.55 * pi * r - 0.51 * k)
        )

        x = web_shift[k] + web_w[k] * s
        x += f * (
            0.014 * sin(2.55 * pi * r + k * 0.56)
            + 0.009 * cos(4.2 * pi * r - 0.21 * k)
        )

        y = web_y[k] + 0.018 * (1.0 - c)
        y += (0.007 + 0.016 * f) * fold
        y += 0.007 * f * sin(r * 5.4 + 1.9)
        y += 0.007 * f * s

        height = (
            web_side_z[k]
            + (web_z[k] - web_side_z[k]) * (c ** 0.76)
        )

        height += (0.004 + 0.017 * f) * sin(
            2.7 * pi * r + 0.72 * k + 0.44
        )

        height += 0.012 * f * fold
        height += 0.005 * f * s

        if k == 0:
            neck = mesh_sample(r * 19.0, 0.0)

            return Vector((
                neck.x * 1.014,
                -0.798 + 0.0018 * sin(i * 1.23),
                neck.z + 0.001
            ))

        if k == 6:
            y += skirt_rng.uniform(-0.015, 0.012)
            x += skirt_rng.uniform(-0.009, 0.009)

            height = (
                0.0044 + 0.007 * max(0.0, fold)
                + skirt_rng.uniform(-0.001, 0.003)
            )

        elif k == 5:
            height -= 0.016 * max(0.0, -fold)

        x += skirt_rng.uniform(-0.003, 0.003)
        y += skirt_rng.uniform(-0.003, 0.003)
        height += skirt_rng.uniform(-0.002, 0.002)

        return Vector((x, y, max(0.0042, height)))

    for k in range(web_rows):
        for i in range(k & 1, web_span + 1, 2):
            web[(i, k)] = web_point(i, k)

            r = (i - 9.0) / 9.0
            f = k / 6.0

            web_normals[(i, k)] = unit(Vector((
                sin(1.47 * r) * (0.75 - 0.32 * f),
                -0.43 - 0.42 * sin(pi * f),
                0.68 * cos(1.47 * r) * (1.0 - f) + 0.88 * f
            )))

    for direction in (-1, 1):
        for intercept in range(-web_rows, web_span + web_rows + 1):
            run = []

            for k in range(web_rows):
                i = intercept + direction * k

                if (i, k) in web:
                    run.append((i, k))

            if len(run) < 2:
                continue

            pts = []
            axes = []
            radii = []

            for i, k in run:
                n = web_normals[(i, k)]
                over = ((i + k) // 2 + (direction > 0)) % 2
                lift = 0.0013 if over else -0.0004

                if k == 0:
                    lift = -0.0022

                pts.append(web[(i, k)] + n * lift)
                axes.append(n)

                radii.append(
                    skirt_rng.uniform(0.00355, 0.00435)
                    * (0.92 if k == 6 else 1.0)
                )

            tube(
                body, pts, radii, 3, 1,
                skirt_rng.uniform(0.29, 0.79),
                axes=axes, floor_contact=True
            )

    knot_sites = [
        (i, k) for i, k in web
        if 1 <= k <= 6 and 1 <= i <= 17
    ]

    knot_sites.sort(
        key=lambda item: (
            -int(item[1] in (3, 4, 5, 6)),
            skirt_rng.random()
        )
    )

    for i, k in knot_sites[:22]:
        p = web[(i, k)]
        n = web_normals[(i, k)]

        sideways = Vector((
            1.0,
            0.18 * sin(i * 1.8 + k),
            -0.24 * (i - 9.0) / 9.0
        ))

        scale = skirt_rng.uniform(0.87, 1.13)

        compact_knot(
            body, p + n * 0.0018, sideways, n,
            0.0082 * scale, 0.0065 * scale, 0.0056 * scale,
            1, skirt_rng.uniform(0.33, 0.81),
            skirt_rng.uniform(-0.4, 0.5)
        )

    for path in (
        [(2, 4), (3, 5), (4, 6), (5, 5), (6, 4)],
        [(10, 4), (11, 5), (12, 6), (13, 5), (14, 4)],
        [(6, 4), (7, 5), (8, 6), (9, 5), (10, 4)]
    ):
        pts = []

        for j, site in enumerate(path):
            p = web[site].copy()
            p.x += 0.005 * sin(j * 1.9)
            p.y += 0.006 * sin(j * 1.2 + 0.8)
            p.z += (0.0, 0.009, 0.014, 0.008, 0.0)[j]
            pts.append(p)

        tube(
            body, pts, [0.0035, 0.0040, 0.0042, 0.0039, 0.0035],
            3, 1, skirt_rng.uniform(0.30, 0.76),
            first_axis=UP, floor_contact=True
        )

    for index, i in enumerate((0, 2, 4, 8, 10, 14, 16, 18)):
        p = web[(i, 6)].copy()
        sense = -1.0 if index % 3 == 0 else 1.0

        dx = skirt_rng.uniform(0.010, 0.031) * sense
        dy = skirt_rng.uniform(0.008, 0.024)

        middle = p + Vector((0.55 * dx, -0.56 * dy, 0.0))
        middle.z = max(0.0036, p.z * 0.45)

        tip = p + Vector((dx, -dy, 0.0))
        tip.z = skirt_rng.uniform(0.0017, 0.0034)
        tip.y = max(-0.972, tip.y)

        tube(
            body, [p, middle, tip],
            [0.0038, 0.0030, 0.0017],
            3, 1, skirt_rng.uniform(0.30, 0.84),
            axes=[web_normals[(i, 6)], UP, UP],
            floor_contact=True
        )

    for i in range(start_vertex, len(body.verts)):
        p = body.verts[i]

        if p.y < -0.935:
            p.y = -0.935 - 0.039 * math.tanh((-0.935 - p.y) / 0.039)


build_loose_net()


# ========================================================================
# Longitudinal lacing and rear gathering
# ========================================================================

def build_lacing():
    for sign in (-1, 1):
        pts, axes, radii = [], [], []

        for b in range(36):
            a = sign * (
                9.5 + 6.0 * smooth(0.0, 10.0, b)
                + 0.56 * sin(0.39 * b + sign)
                - 4.5 * smooth(26.0, 35.0, b)
            )

            n = surface_normal(a, min(34.94, b))
            p = mesh_sample(a, b)

            lift = 0.0079 + 0.0013 * sin(b * 2.07 + sign)

            if b == 0:
                lift = -0.002

            pts.append(p + n * lift)
            axes.append(n)
            radii.append(0.0109 + 0.0009 * sin(b * 1.23 + sign))

        pts.append(Vector((0.007 + sign * 0.024, 0.956, 0.218)))
        axes.append(Vector((0.0, 1.0, 0.15)))
        radii.append(0.0108)

        tube(
            body, pts, radii, 4, 3, 0.48 + 0.16 * sign,
            axes=axes, phase=0.15
        )

    rear_knot_path = [
        (-0.017, 0.949, 0.218),
        (-0.040, 0.953, 0.204),
        (-0.043, 0.962, 0.176),
        (-0.024, 0.969, 0.156),
        ( 0.006, 0.969, 0.156),
        ( 0.029, 0.961, 0.178),
        ( 0.031, 0.956, 0.208),
        ( 0.009, 0.963, 0.225),
        (-0.016, 0.971, 0.213),
        (-0.016, 0.976, 0.184),
        ( 0.005, 0.977, 0.175),
        ( 0.026, 0.972, 0.192),
        ( 0.037, 0.956, 0.219),
        ( 0.048, 0.938, 0.234),
    ]

    tube(body, rear_knot_path, 0.0124, 4, 3, 0.83)

    rear_tail = [
        (0.011, 0.956, 0.220),
        (0.025, 0.970, 0.207),
        (0.042, 0.966, 0.186),
        (0.054, 0.955, 0.158),
        (0.064, 0.941, 0.136),
        (0.062, 0.930, 0.120),
    ]

    tube(
        body, rear_tail,
        [0.0109, 0.0104, 0.0103, 0.0093, 0.0087, 0.0062],
        4, 3, 0.76
    )

    for a0 in (-20, -13, -6, 2, 10, 18):
        pts, axes = [], []

        for j in range(5):
            b = 31 + j
            a = a0 + 0.66 * j

            n = surface_normal(a, min(34.91, b))
            p = mesh_sample(a, b)

            pts.append(p + n * (0.0042 if j else -0.001))
            axes.append(n)

        pts.append(Vector((
            0.007 + a0 * 0.0008,
            0.956,
            0.193 + 0.0006 * a0
        )))

        axes.append(Vector((0.0, 1.0, 0.05)))

        tube(
            body, pts,
            [0.0042, 0.0046, 0.0050, 0.0051, 0.0055, 0.0044],
            3, 1, rng.uniform(0.25, 0.75), axes=axes
        )


build_lacing()


# ========================================================================
# Moving tan closure
# ========================================================================

hinge = Vector((0.0, -0.773, 0.139))


def build_tie():
    coil_pts, coil_axes, coil_radii = [], [], []

    for j in range(49):
        angle = TAU * j / 16.0 - 0.22
        f = j / 48.0

        r = (
            0.1200 + 0.0022 * sin(angle * 3.0 + f * 2.1)
            + 0.0011 * cos(angle * 7.0)
        )

        x = r * sin(angle)
        y = -0.773 + (f - 0.5) * 0.074 + 0.0021 * sin(angle * 2.0)
        z = 0.139 + r * 0.950 * cos(angle)

        coil_pts.append(Vector((x, y, z)))
        coil_axes.append(Vector((sin(angle), 0.0, cos(angle))))
        coil_radii.append(0.0146 + 0.0006 * sin(angle * 3.3))

    tube(tie, coil_pts, coil_radii, 5, 4, 0.57, axes=coil_axes)

    knot_path = [
        (-0.026, -0.810, 0.245),
        (-0.048, -0.815, 0.260),
        (-0.059, -0.791, 0.277),
        (-0.048, -0.761, 0.275),
        (-0.020, -0.747, 0.266),
        ( 0.008, -0.749, 0.268),
        ( 0.031, -0.770, 0.275),
        ( 0.028, -0.798, 0.275),
        ( 0.007, -0.813, 0.266),
        (-0.018, -0.800, 0.266),
        (-0.012, -0.772, 0.285),
        ( 0.012, -0.760, 0.287),
        ( 0.038, -0.748, 0.269),
        ( 0.058, -0.745, 0.248),
        ( 0.079, -0.753, 0.233),
        ( 0.096, -0.769, 0.218),
        ( 0.112, -0.788, 0.201),
        ( 0.127, -0.800, 0.186),
    ]

    tube(
        tie, knot_path,
        [0.014, 0.0145, 0.0146, 0.0144, 0.0145, 0.014,
         0.0144, 0.0146, 0.0144, 0.0142, 0.0145, 0.014,
         0.0137, 0.0134, 0.0129, 0.0122, 0.0118, 0.0104],
        5, 4, 0.68
    )

    ring_centre = Vector((-0.085, -0.813, 0.291))
    ring_horizontal = unit(Vector((0.91, 0.414, 0.0)))
    ring_up = Vector((0.0, 0.0, 1.0))

    ring_pts, ring_axes = [], []

    for j in range(14):
        angle = TAU * j / 14
        radial = ring_horizontal * cos(angle) + ring_up * sin(angle)

        ring_pts.append(ring_centre + radial * 0.0315)
        ring_axes.append(radial)

    tube(
        tie, ring_pts, 0.0057, 5, 5, 0.5,
        closed=True, axes=ring_axes
    )

    hitch_path = [
        (-0.027, -0.740, 0.245),
        (-0.039, -0.760, 0.261),
        (-0.058, -0.780, 0.283),
        (-0.078, -0.791, 0.295),
        (-0.088, -0.812, 0.292),
        (-0.084, -0.835, 0.279),
        (-0.071, -0.846, 0.261),
        (-0.053, -0.840, 0.248),
        (-0.041, -0.820, 0.250),
        (-0.037, -0.800, 0.262),
        (-0.026, -0.782, 0.273),
    ]

    tube(tie, hitch_path, 0.0115, 5, 4, 0.40)

    for k in range(3):
        start_point = Vector(knot_path[-1])

        offset = Vector((
            0.0018 * k,
            (k - 1) * 0.003,
            (k - 1) * 0.002
        ))

        tip = start_point + Vector((
            0.018 + 0.004 * k,
            -0.012 + 0.009 * k,
            -0.019 - 0.007 * k
        ))

        tube(
            tie,
            [start_point + offset,
             start_point.lerp(tip, 0.54) + Vector((0.003, 0.001, 0.003)),
             tip],
            [0.0044, 0.0033, 0.0012],
            3, 4, 0.34 + k * 0.2
        )


build_tie()


# ========================================================================
# Raised physical green twine
# ========================================================================

def build_raised_net():
    for unused in range(88 * 6):
        rng.random()

    for unused in range(91 * 23):
        rng.random()

    legacy_order = list(range(91))
    rng.shuffle(legacy_order)

    for unused in range(34):
        rng.random()
        rng.choice((-1.0, 1.0))

        for unused_draw in range(8):
            rng.random()

        rng.choice((2, 7, 7, 8))
        rng.random()

    runs = []

    for direction in (-1, 1):
        for intercept in range(0, PERIOD, 2):
            start = 2

            while start < 33:
                stop = min(33, start + rng.randint(6, 11))
                current = []

                for b in range(start, stop + 1):
                    a = intercept + direction * b
                    aa = abs(wrap(a))
                    visible = aa <= 24.0 and 2 <= b <= 33

                    if visible:
                        current.append((a, b))

                    if (not visible or b == stop) and len(current) >= 3:
                        weights = []

                        for ca, cb in current:
                            side = abs(wrap(ca))
                            outline = gaussian(side - 19.8, 3.45)
                            crown = gaussian(side - 4.0, 6.1)
                            shoulder = gaussian(side - 12.0, 5.0)
                            forward = gaussian(cb - 8.0, 5.2)

                            weights.append(
                                0.43 + 1.58 * outline + 1.02 * crown
                                + 0.54 * shoulder + 0.35 * forward
                            )

                        score = sum(weights) / len(weights)
                        score *= rng.uniform(0.78, 1.31)
                        score += 0.055 * min(len(current), 9)

                        runs.append((score, direction, list(current)))
                        current = []

                    elif not visible:
                        current = []

                start = stop

    runs.sort(key=lambda item: item[0], reverse=True)

    net_start_triangles = body.triangles
    net_allowance = 1510

    def net_available():
        return min(
            available(),
            net_allowance - (body.triangles - net_start_triangles)
        )

    knot_reserve = min(420, int(net_available() * 0.204))
    raised_vertices = {}
    occupied_edges = set()

    for score, direction, path in runs:
        cost = 6 * (len(path) - 1) + 2

        if net_available() - cost < knot_reserve:
            continue

        edge_ids = [
            (direction, path[k][0] % PERIOD, path[k][1])
            for k in range(len(path) - 1)
        ]

        if any(edge in occupied_edges for edge in edge_ids):
            continue

        pts, axes, radii = [], [], []
        variation = rng.uniform(0.24, 0.80)

        for j, (a, b) in enumerate(path):
            n = surface_normal(a, b)
            p = mesh_sample(a, b)

            over = 1.0 if (
                ((a + b) // 2 + (1 if direction > 0 else 0)) % 2
            ) else 0.0

            lift = 0.00175 + 0.00145 * over

            if j == 0 or j == len(path) - 1:
                lift = -0.0014

            radius = 0.00415 + 0.00043 * sin(a * 1.31 + b * 0.74)

            pts.append(p + n * lift)
            axes.append(n)
            radii.append(radius)

            if 0 < j < len(path) - 1:
                raised_vertices.setdefault(
                    (a % PERIOD, b), set()
                ).add(direction)

        tube(body, pts, radii, 3, 1, variation, axes=axes)
        occupied_edges.update(edge_ids)

    knot_candidates = []

    for (a, b), directions in raised_vertices.items():
        side = abs(wrap(a))
        score = rng.random() + 0.92 * (len(directions) - 1)
        score += 0.39 * gaussian(side - 19.0, 4.0)
        score += 0.28 * gaussian(side - 5.0, 7.0)
        knot_candidates.append((score, a, b))

    knot_candidates.sort(reverse=True)

    for score, a, b in knot_candidates:
        if net_available() < 8:
            break

        p = mesh_sample(a, b)
        normal = surface_normal(a, b)

        along = unit(
            mesh_sample(a + 0.25, b) - mesh_sample(a - 0.25, b)
        )

        across = unit(normal.cross(along))
        theta = rng.uniform(-0.77, 0.77)
        axis = unit(along * cos(theta) + across * sin(theta))
        scale = rng.uniform(0.91, 1.16)

        compact_knot(
            body, p + normal * 0.0038,
            axis, normal,
            0.00865 * scale,
            0.0067 * scale,
            0.0059 * scale,
            1, rng.uniform(0.29, 0.86)
        )


build_raised_net()


# ========================================================================
# Numerical collision sections through the loaded catch
# ========================================================================

SECTION_LEVELS = [
    0.008, 0.016, 0.028, 0.043, 0.061, 0.082,
    0.105, 0.132, 0.159, 0.185, 0.214, 0.243, 0.270
]

SECTION_SAMPLES = 192
SECTION_CENTRE = Vector((0.0, 0.065, 0.0))

section_directions = [
    Vector((
        sin(TAU * j / SECTION_SAMPLES),
        -cos(TAU * j / SECTION_SAMPLES),
        0.0
    ))
    for j in range(SECTION_SAMPLES)
]

catch_triangles = []

for face_indices in body.faces[:catch_face_count]:
    for triangle_index in range(1, len(face_indices) - 1):
        catch_triangles.append((
            body.verts[face_indices[0]],
            body.verts[face_indices[triangle_index]],
            body.verts[face_indices[triangle_index + 1]]
        ))

neck_centre = Vector((0.0, -0.773, 0.139))

for j in range(COUNT):
    catch_triangles.append((
        body.verts[rings[0][j]],
        body.verts[rings[0][(j + 1) % COUNT]],
        neck_centre
    ))


def section_segments(height):
    segments = []

    for tri in catch_triangles:
        if min(q.z for q in tri) > height:
            continue

        if max(q.z for q in tri) < height:
            continue

        intersections = []

        for k in range(3):
            p = tri[k]
            q = tri[(k + 1) % 3]

            if (p.z <= height < q.z) or (q.z <= height < p.z):
                t = (height - p.z) / (q.z - p.z)
                v = p.lerp(q, t)

                intersections.append((
                    v.x - SECTION_CENTRE.x,
                    v.y - SECTION_CENTRE.y
                ))

        if len(intersections) == 2:
            p, q = intersections
            vx = q[0] - p[0]
            vy = q[1] - p[1]

            if vx * vx + vy * vy > 1.0e-16:
                segments.append((p[0], p[1], vx, vy))

    return segments


def radial_section(height):
    segments = section_segments(height)
    radii = []

    for d in section_directions:
        dx, dy = d.x, d.y
        radius = 0.0

        for ax, ay, vx, vy in segments:
            denominator = dx * vy - dy * vx

            if abs(denominator) < 1.0e-12:
                continue

            r = (ax * vy - ay * vx) / denominator
            t = (ax * dy - ay * dx) / denominator

            if -1.0e-6 <= t <= 1.000001 and r > radius:
                radius = r

        radii.append(radius)

    valid = [j for j, r in enumerate(radii) if r > 0.2]

    if not valid:
        return [0.62] * SECTION_SAMPLES

    for j in range(SECTION_SAMPLES):
        if radii[j] <= 0.2:
            for step in range(1, SECTION_SAMPLES):
                left = (j - step) % SECTION_SAMPLES

                if radii[left] > 0.2:
                    break

            for step in range(1, SECTION_SAMPLES):
                right = (j + step) % SECTION_SAMPLES

                if radii[right] > 0.2:
                    break

            radii[j] = 0.5 * (radii[left] + radii[right])

    return radii


section_radii = [radial_section(h) for h in SECTION_LEVELS]


def radius_at_angle(angle, level_index):
    x = (angle / TAU * SECTION_SAMPLES) % SECTION_SAMPLES
    i = int(floor(x))
    f = x - i
    row = section_radii[level_index]

    return lerp(row[i], row[(i + 1) % SECTION_SAMPLES], f)


def envelope_radius(angle, height):
    if height <= SECTION_LEVELS[0]:
        return radius_at_angle(angle, 0)

    if height >= SECTION_LEVELS[-1]:
        return radius_at_angle(angle, len(SECTION_LEVELS) - 1)

    for j in range(len(SECTION_LEVELS) - 1):
        low = SECTION_LEVELS[j]
        high = SECTION_LEVELS[j + 1]

        if low <= height <= high:
            f = (height - low) / (high - low)

            return lerp(
                radius_at_angle(angle, j),
                radius_at_angle(angle, j + 1),
                f
            )

    return radius_at_angle(angle, 0)


def envelope_point(angle, height, offset=0.0):
    radius = envelope_radius(angle, height)
    d = Vector((sin(angle), -cos(angle), 0.0))

    p = SECTION_CENTRE + d * (radius + offset)
    p.z = height

    return p


def point_angle(p):
    return math.atan2(
        p.x - SECTION_CENTRE.x,
        -(p.y - SECTION_CENTRE.y)
    ) % TAU


def horizontal_direction(p):
    return unit(Vector((
        p.x - SECTION_CENTRE.x,
        p.y - SECTION_CENTRE.y,
        0.0
    )))


def horizontal_radius(p):
    return sqrt(
        (p.x - SECTION_CENTRE.x) ** 2
        + (p.y - SECTION_CENTRE.y) ** 2
    )


footprint_points = [
    envelope_point(TAU * j / SECTION_SAMPLES, 0.105)
    for j in range(SECTION_SAMPLES)
]

footprint_lengths = [0.0]

for j in range(SECTION_SAMPLES):
    section_delta = (
        footprint_points[(j + 1) % SECTION_SAMPLES]
        - footprint_points[j]
    )

    footprint_lengths.append(
        footprint_lengths[-1] + section_delta.length
    )

footprint_length = footprint_lengths[-1]


def angle_at_distance(distance):
    d = distance % footprint_length

    lo = 0
    hi = SECTION_SAMPLES

    while hi - lo > 1:
        mid = (lo + hi) // 2

        if footprint_lengths[mid] <= d:
            lo = mid
        else:
            hi = mid

    span = footprint_lengths[lo + 1] - footprint_lengths[lo]
    f = (d - footprint_lengths[lo]) / max(span, 1.0e-10)

    return TAU * (lo + f) / SECTION_SAMPLES


def distance_at_angle(angle):
    t = (angle % TAU) * SECTION_SAMPLES / TAU
    j = int(floor(t)) % SECTION_SAMPLES
    f = t - floor(t)

    return lerp(footprint_lengths[j], footprint_lengths[j + 1], f)


def circular_distance(a, b):
    d = abs(a - b) % footprint_length
    return min(d, footprint_length - d)


# ========================================================================
# Individual lower-mesh hitch positions
# ========================================================================

def choose_hitch_sites(target_count):
    candidates = []

    for row in range(2, 71):
        b = row * 0.5

        for column in range(-79, 81):
            if (column - row) & 1:
                continue

            a = column * 0.5

            if b >= 33.0:
                a = round(a * 0.5 + b * 1.05) * 2.0 - b * 2.10

            p = mesh_sample(a, b)

            if p.z < 0.062 or p.z > 0.252:
                continue

            if abs(wrap(a)) < 13.5 and b < 32.0:
                continue

            angle = point_angle(p)
            radial = horizontal_direction(p)
            dr = horizontal_radius(p)
            outer = envelope_radius(angle, p.z)

            if dr < outer - 0.012:
                continue

            n = surface_normal(a, b)

            if n.dot(radial) < 0.18:
                continue

            if p.y < -0.713 and abs(p.x) < 0.117:
                continue

            candidates.append({
                "a": a,
                "b": b,
                "p": p.copy(),
                "n": n,
                "radial": radial,
                "angle": angle,
                "s": distance_at_angle(angle),
                "bias": gear_rng.uniform(0.0, 0.006)
            })

    sites = []
    targets = []

    intervals = [
        gear_rng.uniform(0.61, 1.37)
        for unused in range(target_count)
    ]

    total = sum(intervals)
    accumulated = 0.0
    phase = gear_rng.uniform(0.0, 1.0)

    for j in range(target_count):
        s = (
            footprint_length * (accumulated / total + phase)
        ) % footprint_length

        accumulated += intervals[j]
        angle = angle_at_distance(s)

        course = gear_rng.choices(
            (0, 1, 2), weights=(0.34, 0.42, 0.24), k=1
        )[0]

        height = (0.095, 0.153, 0.205)[course]

        height += 0.012 * sin(5.0 * angle + 0.71 * course)
        height += 0.009 * cos(9.0 * angle - 1.33 * course)
        height += gear_rng.uniform(-0.018, 0.018)

        throat = gaussian(
            math.atan2(sin(angle), cos(angle)), 0.38
        )

        rear = gaussian(
            math.atan2(sin(angle - pi), cos(angle - pi)), 0.35
        )

        height *= 1.0 - 0.23 * throat - 0.13 * rear
        height = clamp(height, 0.069, 0.227)

        targets.append((s, height, course))

    gear_rng.shuffle(targets)

    for s, height, course in targets:
        best = None
        best_score = 1.0e9

        for candidate in candidates:
            ds = circular_distance(candidate["s"], s)

            if ds > 0.115:
                continue

            p = candidate["p"]
            dz = abs(p.z - height)

            if dz > 0.073:
                continue

            if any(
                (p - other["p"]).length_squared < 0.030 ** 2
                for other in sites
            ):
                continue

            score = ds * 1.48 + dz * 0.93 + candidate["bias"]

            if score < best_score:
                best = candidate
                best_score = score

        if best is not None:
            record = dict(best)
            record["course"] = course
            sites.append(record)

    remaining = list(candidates)
    gear_rng.shuffle(remaining)

    while len(sites) < target_count and remaining:
        best = None
        best_score = -1.0

        for candidate in remaining:
            p = candidate["p"]

            if not sites:
                best = candidate
                break

            nearest = min(
                (p - other["p"]).length_squared for other in sites
            )

            if nearest < 0.030 ** 2:
                continue

            spacing = min(
                circular_distance(candidate["s"], other["s"])
                for other in sites
            )

            score = min(spacing, 0.16) + 0.43 * sqrt(nearest)

            if score > best_score:
                best = candidate
                best_score = score

        if best is None:
            break

        record = dict(best)

        record["course"] = (
            0 if best["p"].z < 0.110
            else 1 if best["p"].z < 0.165 else 2
        )

        sites.append(record)
        remaining.remove(best)

    sites.sort(key=lambda record: record["s"])

    return sites


fixed_points = body.verts + tie.verts

gear_x_min = min(p.x for p in fixed_points) - 0.023
gear_x_max = max(p.x for p in fixed_points) + 0.023
gear_y_min = min(p.y for p in fixed_points) + 0.003
gear_y_max = max(p.y for p in fixed_points) - 0.003


def gear_limit(p):
    q = p.copy()

    for axis, lo, hi in (
        (0, gear_x_min, gear_x_max),
        (1, gear_y_min, gear_y_max)
    ):
        band = 0.018

        if q[axis] < lo + band:
            d = lo + band - q[axis]
            q[axis] = lo + band - band * math.tanh(d / band)

        elif q[axis] > hi - band:
            d = q[axis] - (hi - band)
            q[axis] = hi - band + band * math.tanh(d / band)

    q.z = max(0.00035, q.z)
    return q


def outward_clearance(p, clearance):
    q = p.copy()
    angle = point_angle(q)
    radial = horizontal_direction(q)
    dr = horizontal_radius(q)
    limit = envelope_radius(angle, q.z) + clearance

    if dr < limit:
        q += radial * (limit - dr)

    return q


def polyethylene_kind(roll, cool=False):
    if cool and roll < 0.055:
        return 6

    if cool and roll < 0.110:
        return 9

    if roll < 0.28:
        return 8

    if roll > 0.74:
        return 7

    return 2


def hank_drift(seed, progress):
    t = clamp(progress)
    angle = seed * TAU

    return (
        0.041 * sin(angle) * t
        + 0.011 * sin(3.0 * angle + 4.5 * t) * t
    )


def hank_spread(seed, progress):
    return (
        0.0060
        + (0.027 + 0.013 * ((seed * 7.41) % 1.0))
        * smooth(0.015, 0.78, progress)
    )


# ========================================================================
# Loose curved polyethylene locks
# ========================================================================

def make_hitch(record, stub):
    p = record["p"].copy()
    radial = record["radial"].copy()
    n = record["n"].copy()
    s = record["s"]

    outward = Vector((n.x, n.y, 0.0))

    if outward.length_squared < 0.001:
        outward = radial.copy()

    outward.normalize()
    outward = unit(outward * 0.60 + radial * 0.40)
    tangent = unit(UP.cross(outward))

    variation = gear_rng.uniform(0.025, 0.975)
    centre = p + n * 0.0036 + outward * 0.0018

    knot_axis = unit(
        tangent + UP * gear_rng.uniform(-0.45, 0.45)
    )

    knot_scale = gear_rng.uniform(0.89, 1.16)

    compact_knot(
        body, centre, knot_axis, outward,
        0.0137 * knot_scale,
        0.0105 * knot_scale,
        0.0091 * knot_scale,
        10, variation,
        gear_rng.uniform(-0.57, 0.57)
    )

    prevailing = (
        0.62 * sin(s * 4.3 + 0.42)
        + 0.33 * cos(s * 8.7 + 1.15)
        + gear_rng.uniform(-0.38, 0.38)
    )

    sense = 1.0 if prevailing > 0.0 else -1.0

    if gear_rng.random() < 0.18:
        sense = -sense

    height = centre.z

    if stub:
        target_length = min(
            gear_rng.uniform(0.035, 0.079),
            height * 0.74
        )
    else:
        target_length = min(
            0.298,
            max(
                gear_rng.uniform(0.095, 0.295),
                height + gear_rng.uniform(0.038, 0.088)
            )
        )

    room = min(
        gear_x_max - centre.x,
        centre.x - gear_x_min,
        gear_y_max - centre.y,
        centre.y - gear_y_min
    )

    angle = gear_rng.uniform(0.46, 1.18)

    if room < 0.073:
        angle = max(
            angle,
            lerp(1.25, 0.73, clamp(room / 0.073))
        )

    lay = unit(
        outward * cos(angle)
        + tangent * (sense * sin(angle))
    )

    return {
        "centre": centre,
        "point": p,
        "outward": outward,
        "tangent": tangent,
        "normal": n,
        "height": height,
        "length": target_length,
        "lay": lay,
        "sense": sense,
        "variation": variation,
        "kind": polyethylene_kind(gear_rng.random()),
        "width": gear_rng.uniform(0.0125, 0.0178),
        "stub": stub,
        "phase": gear_rng.uniform(0.0, TAU),
        "paths": []
    }


def hanging_point(hank, progress, lane, separation, clearance):
    origin = hank["point"]
    seed = hank["variation"]
    tangent = hank["tangent"]
    outward = hank["outward"]

    t = clamp(progress)

    lateral = (
        hank_drift(seed, t)
        + lane * hank_spread(seed, t) * separation
    )

    p = origin + tangent * lateral
    p.z = origin.z * (1.0 - t)

    # The compressed yarn follows the actual lower contour.
    angle = point_angle(p)
    radial = horizontal_direction(p)
    distance = horizontal_radius(p)
    required = envelope_radius(angle, p.z) + clearance

    retreat = clamp(
        distance - required,
        -0.037,
        0.055 * smooth(0.0, 0.88, t)
    )

    p -= radial * retreat
    p += outward * (0.0015 * sin(t * pi))

    return p


def lay_strand(clump, root_s, root_z, heading, run, half_width, trapped, double):
    # One limp ribbon: sideways out of the lower net, down, then flat along the deck.
    r = gear_rng
    angle = angle_at_distance(root_s % footprint_length)
    start = envelope_point(angle, root_z, -0.020 if trapped else -0.004)
    outward = horizontal_direction(start)
    tangent = unit(UP.cross(outward))
    layer = r.uniform(0.0010, 0.0035) if trapped else r.uniform(0.0014, 0.0085)

    # Where the footprint leaves no room outward, the strand is swept along the bag instead.
    side = 1.0 if sin(heading) >= 0.0 else -1.0
    for step in range(9):
        way = unit(outward * cos(heading) + tangent * sin(heading))
        reach = start + way * (run + 0.045)
        if (gear_limit(reach) - reach).length < 0.010 or abs(heading) >= 1.50:
            break
        heading += side * 0.16

    curl = r.uniform(-0.75, 0.75)
    across = unit(UP.cross(way))
    drop = max(0.0, start.z - layer)
    leave = start + way * (0.012 + 0.10 * drop) + outward * 0.007 - UP * (0.10 * drop)
    sag = start + way * (0.024 + 0.38 * drop) + outward * 0.012 - UP * (0.72 * drop)
    touch = start + way * (0.042 + 0.62 * drop) + outward * 0.012
    touch.z = layer
    middle = touch + way * (0.50 * run) + across * (0.16 * curl * run)
    end = touch + way * (0.97 * run) + across * (0.52 * curl * run)
    middle.z = layer * r.uniform(0.35, 0.9) + 0.0006
    end.z = r.uniform(0.0007, 0.0028)
    path = [start, leave.lerp(sag, 0.55), touch, middle, end]
    if trapped or drop < 0.018:
        path = [start, touch, middle, end]
    path = [path[0]] + [outward_clearance(p, 0.003) for p in path[1:]]
    slope = unit(outward * 0.55 + UP * 0.85)
    guides = [slope] * (len(path) - 3) + [UP] * 3

    roll = r.random()
    kind = 2 if half_width > 0.0100 else 6 if roll < 0.03 else 9 if roll < 0.06 else 2
    variation = clamp(clump["tone"] + r.uniform(-0.22, 0.22))
    frays = [r.uniform(0.0, 0.70) for _ in range(3)]      # how far short of the end each point stops, 0 to 1
    sway = [r.uniform(-0.45, 0.45) for _ in range(3)]      # how far each point leans sideways, in rope widths
    rows, along = [], r.uniform(0.0, 3.0)      # a random start keeps light and dark from lining up

    for j, p in enumerate(path):
        axis = unit(path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)])
        guide = unit(guides[j] - axis * guides[j].dot(axis))
        flat = unit(axis.cross(guide)) * (half_width * (1.0 - 0.25 * j / (len(path) - 1)))
        if j:
            along += (path[j] - path[j - 1]).length
        rows.append(([p] if j == len(path) - 1 else [p - flat, p + flat], guide, along))

    for back in ((False, True) if double else (False,)):
        ids = [[body.vertex(q - g * 0.0007 if back else q) for q in pts] for pts, g, a in rows]
        for j in range(len(rows) - 1):
            low, high, a0, a1 = ids[j], ids[j + 1], rows[j][2], rows[j + 1][2]
            if len(high) == 1:                   # the rope's end has come apart into three points of unequal length
                (left, right), g = rows[j][0], rows[j][1]
                edge = [left, left.lerp(right, 0.36), left.lerp(right, 0.68), right]
                edge = [low[0]] + [body.vertex(q - g * 0.0007 if back else q) for q in edge[1:3]] + [low[1]]
                for k in range(3):
                    tip = path[-1].lerp(path[-2], frays[k]) + (right - left) * (0.30 * (k - 1) + sway[k])
                    tip.z = max(0.0007, tip.z)
                    face = [edge[k], edge[k + 1], body.vertex(tip - g * 0.0007 if back else tip)]
                    co = [(a0, k / 3.0, variation), (a0, (k + 1) / 3.0, variation), (a1, (k + 0.5) / 3.0, variation)]
                    if back:
                        face.reverse(); co.reverse()
                    body.face(face, kind, co)
                    body.open_faces += 1
                continue
            face = [low[0], low[1]] + list(reversed(high))
            co = [(a0, 0.0, variation), (a0, 1.0, variation), (a1, 1.0, variation), (a1, 0.0, variation)]
            if back:
                face.reverse(); co.reverse()
            body.face(face, kind, co)
            body.open_faces += 1
    clump["paths"].append(path)


def build_chafing_gear():
    r = gear_rng
    first_vertex = len(body.verts)
    clumps, s = [], 0.0

    while s < footprint_length:
        # Slow swells of thick and thin growth, never an even row.
        density = 0.62 + 0.38 * sin(s * 3.1 + 0.7) * cos(s * 1.7 + 2.1)
        clumps.append({
            "s": s, "root": r.uniform(0.022, 0.058), "z": r.uniform(0.024, 0.078),
            "heading": 0.75 * sin(s * 2.3 + 1.0) + r.uniform(-0.85, 0.85),
            "tone": r.uniform(0.15, 0.85), "share": density * r.uniform(0.5, 1.5),
            "run": r.uniform(0.055, 0.150), "paths": []
        })
        s += r.uniform(0.030, 0.082) / (0.55 + density)

    weights = [c["share"] for c in clumps]
    queue = clumps * 2                           # two each first, so no stretch stays bare
    for _ in range(STRANDS):
        if available() < 11:
            break
        clump = queue.pop() if queue else r.choices(clumps, weights=weights)[0]
        root_s = clump["s"] + clamp(r.gauss(0.0, 0.55), -1.3, 1.3) * clump["root"]
        trapped = r.random() < 0.14
        root_z = 0.004 if trapped else clamp(clump["z"] + r.uniform(-0.022, 0.022), 0.020, 0.090)
        spot = envelope_point(angle_at_distance(root_s % footprint_length), root_z, 0.0)
        if spot.y < -0.700 and abs(spot.x) < 0.125 and not trapped:
            root_z = 0.022                       # clear of the tie
        run = clump["run"] * r.uniform(0.55, 1.35)
        if r.random() < 0.07:
            run = r.uniform(0.19, 0.29)
        half_width = r.uniform(0.0070, 0.0100)       # 15 to 20 mm: thinner breaks into specks at 5 m in a 720p window
        if r.random() < 0.30:                    # matted tufts fill in under the single strands
            half_width = r.uniform(0.0100, 0.0130)
            run *= 0.72
        lay_strand(clump, root_s, root_z, clump["heading"] + r.gauss(0.0, 0.33), run,
                   half_width, trapped, not trapped and r.random() < DOUBLE_SHARE)

    for i in range(first_vertex, len(body.verts)):
        body.verts[i] = gear_limit(body.verts[i])

    print("GEAR clumps", len(clumps), "strands", sum(len(c["paths"]) for c in clumps), "left", available())
    return clumps


# The net keeps the triangles it had; only the chafing gear gets more.
MAX_TRIANGLES = 14000
STRANDS = 420            # wide enough to see from across the deck, so few are needed
DOUBLE_SHARE = 0.0       # they lie face up on the deck, so their undersides are never seen
hank_records = build_chafing_gear()


# ========================================================================
# Final dimensions, hierarchy and validation
# ========================================================================

def finish_model():
    for p in body.verts:
        p.z = max(0.00035, p.z)

    body_indices = {
        i for face in body.faces for i in face
    }

    tie_indices = {
        i for face in tie.faces for i in face
    }

    all_points = (
        [body.verts[i] for i in body_indices]
        + [tie.verts[i] for i in tie_indices]
    )

    low = Vector(tuple(
        min(p[i] for p in all_points) for i in range(3)
    ))

    high = Vector(tuple(
        max(p[i] for p in all_points) for i in range(3)
    ))

    centre_x = 0.5 * (low.x + high.x)
    centre_y = 0.5 * (low.y + high.y)

    sx = 1.700 / (high.x - low.x)
    sy = 1.900 / (high.y - low.y)
    sz = 0.900 / (high.z - low.z)

    def final_position(p):
        return Vector((
            (p.x - centre_x) * sx,
            (p.y - centre_y) * sy,
            (p.z - low.z) * sz
        ))

    assert body.triangles + tie.triangles <= MAX_TRIANGLES
    assert all(hank["paths"] for hank in hank_records)

    main_object = body.build(
        "CodEnd",
        Vector((0.0, 0.0, 0.0)),
        final_position,
        shared_material
    )

    tie_object = tie.build(
        "Move_Tie",
        final_position(hinge),
        final_position,
        shared_material
    )

    tie_object.parent = main_object

    main_object.data.calc_loop_triangles()
    tie_object.data.calc_loop_triangles()

    triangle_count = (
        len(main_object.data.loop_triangles)
        + len(tie_object.data.loop_triangles)
    )

    assert triangle_count <= MAX_TRIANGLES, (
        "CodEnd triangle budget exceeded"
    )

    assert triangle_count == body.triangles + tie.triangles

    assert len(main_object.data.uv_layers) == 0
    assert len(tie_object.data.uv_layers) == 0

    assert len(main_object.data.materials) == 1
    assert len(tie_object.data.materials) == 1
    assert main_object.data.materials[0] == tie_object.data.materials[0]

    assert sum(
        node.type == 'BSDF_PRINCIPLED'
        for node in shared_material.node_tree.nodes
    ) == 1

    assert tie_object.parent == main_object
    assert main_object.location.length < 0.000001
    assert (tie_object.location - final_position(hinge)).length < 0.000001

    final_points = [final_position(p) for p in all_points]

    final_low = Vector(tuple(
        min(p[i] for p in final_points) for i in range(3)
    ))

    final_high = Vector(tuple(
        max(p[i] for p in final_points) for i in range(3)
    ))

    assert abs(final_low.z) < 0.000001
    assert abs(final_high.z - 0.900) < 0.00001
    assert abs(final_low.x + 0.850) < 0.00001
    assert abs(final_high.x - 0.850) < 0.00001
    assert abs(final_low.y + 0.950) < 0.00001
    assert abs(final_high.y - 0.950) < 0.00001

    return main_object, tie_object


main_object, tie_object = finish_model()
