import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector
from math import sin, cos, sqrt, pi, floor, exp

random.seed(476192)
rng = random.Random(476192)

TAU = 2.0 * pi
PERIOD = 80
COUNT = 40
FISH_SLOTS = 11
MAX_TRIANGLES = 12000

# CodEnd
# Metres, Z up, forward along -Y.
# One shared procedural material, one static mesh and one moving closure.
# All projections use floating-point corner attributes.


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

    return p


# ========================================================================
# Shader construction helpers
# ========================================================================

class S:
    def __init__(self, socket):
        self.s = socket

    def __add__(self, b):
        return op('ADD', self, b)

    def __radd__(self, b):
        return op('ADD', b, self)

    def __sub__(self, b):
        return op('SUBTRACT', self, b)

    def __rsub__(self, b):
        return op('SUBTRACT', b, self)

    def __mul__(self, b):
        return op('MULTIPLY', self, b)

    def __rmul__(self, b):
        return op('MULTIPLY', b, self)

    def __truediv__(self, b):
        return op('DIVIDE', self, b)

    def __rtruediv__(self, b):
        return op('DIVIDE', b, self)

    def __neg__(self):
        return op('MULTIPLY', self, -1.0)

    def __abs__(self):
        return op('ABSOLUTE', self)

class Builder:
    def __init__(self, name):
        global sb
        sb = self
        self.mat = bpy.data.materials.new(name)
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

def op(kind, a, b=None, c=None):
    node = sb.node('ShaderNodeMath')
    node.operation = kind
    sb.put(node.inputs[0], a)

    if b is not None:
        sb.put(node.inputs[1], b)

    if c is not None:
        sb.put(node.inputs[2], c)

    return S(node.outputs[0])

def mx(a, b):
    return op('MAXIMUM', a, b)

def mn(a, b):
    return op('MINIMUM', a, b)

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
    return op('FRACT', x)

def flr(x):
    return op('FLOOR', x)

def sn(x):
    return op('SINE', x)

def root(x):
    return op('SQRT', mx(x, 0.0))

def power(x, y):
    return op('POWER', mx(x, 0.0), y)

def gt(x, y):
    return op('GREATER_THAN', x, y)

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
    return root(x * x + y * y)

def region(value, code):
    return 1.0 - ramp(0.08, 0.35, abs(value - code))


# ========================================================================
# Single shared material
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

    # Deep shadowed catch.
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
    buried_width = 0.54 + 0.46 * root(4.0 * buried_x * (1.0 - buried_x))
    buried_round = root(1.0 - buried_y * buried_y)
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
        width = root(4.0 * p * (1.0 - p)) * (1.27 - 0.81 * p) + 0.045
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

    flank_round = root(1.0 - mn(1.0, yn * yn))
    body_round = root(fw * fw - fy * fy)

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

    # Clouded pupils and thin subdued silver-grey irises.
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
    fish = mix(buried_color, skin, coverage)
    fish = mix(local_shadow, fish, 0.35 + 0.65 * contact)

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

    fish = mix(fish, (0.440, 0.537, 0.502), bead * 0.12)
    fish_height += 0.048 * bead

    # Physical and shaded diamond net share the same chart.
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

    fish = tint(fish, 1.0 - 0.41 * mx(shadow, 0.92 * knot_shadow))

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
        fold_color, tint(green, 0.48 + 0.20 * grain),
        under_cord * 0.96
    )

    fish = mix(fish, fold_color, folded)

    # Dark matted fibres beneath the loose orange protection.
    bottom_mask = ramp(
        0.28, 0.71,
        lower + 0.23 * (stain - 0.5) + 0.12 * (grain - 0.5)
    )

    bottom_mask *= ramp(0.7, 2.8, b)

    base_fibre = noise(
        xyz(
            px * 91.0 + 2.0 * weather,
            py * 116.0 + 1.7 * stain,
            pz * 12.0
        ),
        1.0, 3.0, 0.65, 0.19
    )

    under_mat = mix(
        (0.028, 0.006, 0.002),
        (0.245, 0.053, 0.012),
        base_fibre
    )

    under_mat = tint(under_mat, 0.58 + 0.45 * grain + 0.17 * weather)
    fish = mix(fish, under_mat, bottom_mask)
    net_mask *= 1.0 - 0.81 * bottom_mask

    catch_color = mix(fish, green, net_mask)

    radius = dist / cord_width
    tube_height = root(1.0 - radius * radius)

    knot_radius = knot_distance / 0.178
    knot_height = root(1.0 - knot_radius * knot_radius)

    net_height = mx(tube_height, 1.41 * knot_height)

    rear_radius = rear_dist / 0.109
    rear_height = root(1.0 - rear_radius * rear_radius)
    rear_height = mx(rear_height, rear_knot * 1.25)

    net_height = select(net_height, rear_height, rear)

    net_height += net_mask * (
        0.073 * braid + 0.046 * fine + 0.060 * knot * wrapping
    )

    net_height *= 1.0 - 0.74 * bottom_mask

    pressure = ramp(0.08, 0.46, au) * ramp(0.08, 0.46, av)
    surface_height = fish_height + 0.065 * pressure

    surface_height = select(
        surface_height,
        0.146 * under_cord + 0.052 * grain,
        folded
    )

    surface_height = select(
        surface_height,
        0.47 * base_fibre + 0.11 * fine,
        bottom_mask
    )

    catch_rough = (
        0.219 + 0.078 * grain + 0.066 * stain
        - 0.098 * bead - 0.029 * slime + 0.041 * missing
    )

    catch_rough = select(catch_rough, 0.268 + 0.04 * grain, eye)
    catch_rough = select(catch_rough, 0.46 + 0.16 * base_fibre, bottom_mask)

    catch_rough = select(
        catch_rough,
        0.372 + 0.164 * grain + 0.067 * salt,
        net_mask
    )

    catch_rough = mx(catch_rough, folded * 0.415)

    catch_metal = 0.105 + 0.149 * (1.0 - back) + 0.049 * scales
    catch_metal *= (1.0 - net_mask) * (1.0 - bottom_mask)
    catch_metal *= (1.0 - folded) * (1.0 - pupil)
    catch_metal *= 0.52 + 0.48 * coverage

    # Physical rope and metal regions.
    is_rope = gt(kind, 0.5)
    is_orange = region(kind, 2.0)
    is_lacing = region(kind, 3.0)
    is_tan = region(kind, 4.0)
    is_metal = region(kind, 5.0)
    is_mat = region(kind, 6.0)
    is_split = region(kind, 7.0)
    is_dark = region(kind, 8.0)

    orange_family = mx(mx(is_orange, is_split), mx(is_mat, is_dark))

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

    # Directional filaments run continuously over each hanging bundle.
    # The continuous compressed mat carries the same fibre treatment.
    fibre_u = select(turn * 0.062, length, is_mat)
    fibre_v = select(length, turn, is_mat)

    loose_wave = noise(
        xyz(
            fibre_u * 19.0,
            fibre_v * 5.0,
            variation * 3.8
        ),
        1.0, 2.6, 0.58, 0.13
    )

    drift = (
        0.010 * (loose_wave - 0.5)
        + 0.0034 * sn(fibre_v * 38.0 + variation * 7.3)
    )

    strand_u = fibre_u + drift

    bundle_phase = (
        strand_u * 112.0
        + 0.32 * sn(fibre_v * 28.0 + dirt * 5.0)
    )

    bundle_index = flr(bundle_phase)
    bundle_distance = abs(frac(bundle_phase) - 0.5) * 2.0
    bundle_round = root(1.0 - bundle_distance * bundle_distance)

    bundle_seed = frac(
        sn(bundle_index * 12.9898 + variation * 2.1) * 3179.23
    )

    filament_phase = (
        strand_u * 390.0
        + 0.24 * sn(fibre_v * 43.0 + loose_wave * 4.7)
        + 0.23 * rope_weather
    )

    filament_distance = abs(frac(filament_phase) - 0.5) * 2.0
    filament = root(1.0 - filament_distance * filament_distance)

    along_fibre = noise(
        xyz(
            strand_u * 214.0 + 0.36 * rope_weather,
            fibre_v * 5.4,
            variation * 7.1
        ),
        1.0, 3.0, 0.67, 0.12
    )

    hair = noise(
        xyz(
            strand_u * 630.0 + 0.72 * along_fibre,
            fibre_v * 12.1,
            variation * 16.0
        ),
        1.0, 2.3, 0.61, 0.11
    )

    orange_tone = sat(
        0.43 * variation + 0.18 * dirt
        + 0.17 * along_fibre + 0.22 * bundle_seed
        + 0.18 * is_split - 0.20 * is_dark - 0.075 * is_mat
    )

    orange_color = mix(
        (0.033, 0.007, 0.0025),
        (0.338, 0.063, 0.012),
        ramp(0.05, 0.54, orange_tone)
    )

    orange_color = mix(
        orange_color,
        (0.544, 0.163, 0.061),
        ramp(0.43, 0.83, orange_tone)
    )

    orange_color = mix(
        orange_color,
        (0.596, 0.272, 0.151),
        ramp(0.67, 0.98, orange_tone) * 0.84
    )

    orange_color = tint(
        orange_color,
        0.22 + 0.25 * along_fibre + 0.16 * hair
        + 0.24 * filament + 0.28 * bundle_round + 0.08 * grain
    )

    orange_color = mix(
        orange_color,
        (0.494, 0.230, 0.123),
        0.24 * rope_salt + 0.29 * chafe
    )

    wet_bottom = 1.0 - ramp(0.010, 0.088, pz)

    orange_color = tint(
        orange_color,
        1.0 - 0.34 * wet_bottom * (1.0 - dirt)
    )

    rope_color = mix(rope_color, orange_color, orange_family)

    rope_height = (
        0.58 * ridges + 0.14 * counter + 0.22 * fibre + 0.084 * fine
    )

    orange_height = (
        0.32 * along_fibre + 0.13 * hair
        + 0.27 * filament + 0.35 * bundle_round
        + 0.065 * fine
    )

    rope_height = select(rope_height, orange_height, orange_family)

    rope_rough = 0.393 + 0.121 * rope_weather + 0.083 * chafe - 0.049 * dirt
    rope_rough += 0.027 * is_tan + 0.057 * orange_family
    rope_rough += 0.039 * is_split - 0.046 * wet_bottom * orange_family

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
        rope_height * (0.39 + 0.27 * orange_family),
        is_rope
    )

    detail_height = select(detail_height, 0.095 * metal_grain, is_metal)

    normal = bump(macro_height, 0.68, 0.0137)
    normal = bump(detail_height, 0.85, 0.00410, normal)
    normal = bump(fine, 0.15, 0.00024, normal)

    return builder.finish(color, metallic, roughness, normal)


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
        vertices = [tuple(transform(v) - origin) for v in self.verts]

        me.from_pydata(vertices, [], self.faces)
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

        for poly, smooth_face in zip(me.polygons, self.smooth):
            poly.material_index = 0
            poly.use_smooth = smooth_face

        me.update()

        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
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
    axis = Vector(first_axis) if first_axis is not None else Vector((0, 0, 1))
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

            if bottom < 0.0004:
                lift = 0.0004 - bottom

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


# ========================================================================
# Closed catch sculpt
# ========================================================================

lookup = {}
rings = []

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

for key, chart in chart_faces.items():
    indices = [index_at(a, b) for a, b in chart]
    corner_coords = [loom_at(a, b) for a, b in chart]

    projections = [
        [fish.coords(a, b) for a, b in chart]
        for fish in fish_lists[key]
    ]

    body.face(indices, 0, corner_coords, True, projections)

pole = body.vertex(base_point(0, 36))

for j in range(COUNT):
    a = 2 * j + 1

    body.face(
        (index_at(a, 35), index_at(a + 2, 35), pole),
        0,
        (loom_at(a, 35), loom_at(a + 2, 35), (a + 1.0, 36.0, 0.0))
    )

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
# Crumpled, folded-shut skirt
# ========================================================================

SKIRT_PROFILE = [
    (-0.805, 0.106, 0.096, 0.136, 0.006, 0.015,  0.000),
    (-0.839, 0.129, 0.085, 0.106, 0.019, 0.083, -0.006),
    (-0.873, 0.146, 0.066, 0.077, 0.024, 0.145, -0.015),
    (-0.905, 0.142, 0.045, 0.057, 0.023, 0.213, -0.023),
    (-0.932, 0.119, 0.026, 0.043, 0.016, 0.277, -0.035),
    (-0.950, 0.087, 0.013, 0.038, 0.008, 0.321, -0.046),
]

def skirt_point(a, k):
    if k < 0:
        return mesh_sample(a, 0.0)

    y, w, h, zc, fold, twist, shift = SKIRT_PROFILE[k]

    t = TAU * a / PERIOD
    f = (k + 1.0) / len(SKIRT_PROFILE)
    angle = t + twist + 0.038 * sin(3.0 * t + 0.6 * k)

    s, c = sin(angle), cos(angle)

    pleat = (
        0.58 * sin(7.0 * t + 0.23 * k)
        + 0.30 * cos(11.0 * t - 0.43 * k)
        + 0.12 * sin(4.0 * t + 0.52)
    )

    radial = fold * pleat
    x = shift + (w + radial) * s
    x += 0.009 * f * sin(2.0 * t + 0.26 * k)

    z = zc + (h + radial * 0.59) * c

    z += f * (
        0.012 * sin(2.0 * t + 0.48)
        + 0.005 * cos(5.0 * t - 0.31 * k)
    )

    z += 0.008 * f * s

    y += f * (
        0.008 * sin(5.0 * t + 0.2 * k)
        + 0.004 * cos(8.0 * t - 0.3)
        + 0.009 * s
    )

    d = z - 0.0035
    z = 0.0035 + 0.5 * (d + sqrt(d * d + 0.000055))

    return Vector((x, y, z))

skirt_rings = [rings[0]]

for k in range(len(SKIRT_PROFILE)):
    skirt_rings.append([
        body.vertex(skirt_point(2 * j, k))
        for j in range(COUNT)
    ])

skirt_b = [0.0, -0.68, -1.41, -2.09, -2.75, -3.32, -3.78]

for k in range(len(SKIRT_PROFILE)):
    for j in range(COUNT):
        jn = (j + 1) % COUNT
        a = 2.0 * j

        body.face(
            (skirt_rings[k][j], skirt_rings[k + 1][j],
             skirt_rings[k + 1][jn], skirt_rings[k][jn]),
            0,
            ((a, skirt_b[k], 0.0), (a, skirt_b[k + 1], 0.0),
             (a + 2, skirt_b[k + 1], 0.0), (a + 2, skirt_b[k], 0.0))
        )

terminal = skirt_rings[-1]
left_end = 28

upper_lip = [(left_end + j) % COUNT for j in range(21)]
lower_lip = [(left_end - j) % COUNT for j in range(21)]

seam_indices = [terminal[upper_lip[0]]]

for j in range(1, 20):
    p = body.verts[terminal[upper_lip[j]]]
    q = body.verts[terminal[lower_lip[j]]]

    m = (p + q) * 0.5
    m.y -= 0.0065 + 0.0021 * sin(j * 1.91)
    m.z += 0.0018 * sin(j * 1.37)

    seam_indices.append(body.vertex(m))

seam_indices.append(terminal[upper_lip[20]])

def close_skirt_face(indices, coords):
    unique = []
    chart = []

    for idx, co in zip(indices, coords):
        if idx not in unique:
            unique.append(idx)
            chart.append(co)

    if len(unique) >= 3:
        body.face(unique, 0, chart)

for j in range(20):
    p0 = terminal[upper_lip[j]]
    p1 = terminal[upper_lip[j + 1]]
    q0 = terminal[lower_lip[j]]
    q1 = terminal[lower_lip[j + 1]]

    s0 = seam_indices[j]
    s1 = seam_indices[j + 1]

    u0 = 2.0 * (left_end + j)
    u1 = u0 + 2.0
    v0 = 2.0 * (left_end - j)
    v1 = v0 - 2.0

    close_skirt_face(
        (p0, s0, s1, p1),
        ((u0, -3.78, 0), (u0, -4.12, 0),
         (u1, -4.12, 0), (u1, -3.78, 0))
    )

    close_skirt_face(
        (q1, s1, s0, q0),
        ((v1, -3.78, 0), (v1, -4.12, 0),
         (v0, -4.12, 0), (v0, -3.78, 0))
    )

for initial in (-16, -10, -5, 0, 6, 12, 17):
    pts = []
    axes = []
    direction = rng.choice((-1, 1))

    for k in range(6):
        a = initial + direction * (-skirt_b[k + 1])
        p = skirt_point(a, k)

        da = (
            skirt_point(a + 0.22, k)
            - skirt_point(a - 0.22, k)
        )

        dk = (
            skirt_point(a, min(5, k + 1))
            - skirt_point(a, max(-1, k - 1))
        )

        n = unit(dk.cross(da))

        centre = Vector((
            SKIRT_PROFILE[k][6],
            SKIRT_PROFILE[k][0],
            SKIRT_PROFILE[k][3]
        ))

        if n.dot(p - centre) < 0.0:
            n.negate()

        lift = -0.001 if k == 0 else rng.uniform(0.001, 0.004)

        pts.append(p + n * lift)
        axes.append(n)

    tube(
        body, pts,
        [0.0037, 0.0042, 0.0040, 0.0043, 0.0037, 0.0032],
        3, 1, rng.uniform(0.34, 0.78),
        axes=axes, floor_contact=True
    )


# ========================================================================
# Longitudinal lacing and rear gathering
# ========================================================================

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


# ========================================================================
# Moving tan closure
# ========================================================================

hinge = Vector((0.0, -0.773, 0.139))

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

tube(tie, ring_pts, 0.0057, 5, 5, 0.5, closed=True, axes=ring_axes)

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
    root_point = Vector(knot_path[-1])

    offset = Vector((
        0.0018 * k,
        (k - 1) * 0.003,
        (k - 1) * 0.002
    ))

    tip = root_point + Vector((
        0.018 + 0.004 * k,
        -0.012 + 0.009 * k,
        -0.019 - 0.007 * k
    ))

    tube(
        tie,
        [root_point + offset,
         root_point.lerp(tip, 0.54) + Vector((0.003, 0.001, 0.003)),
         tip],
        [0.0044, 0.0033, 0.0012],
        3, 4, 0.34 + k * 0.2
    )


# ========================================================================
# Horizontal sections through the compressed bag
# ========================================================================

SECTION_LEVELS = [
    0.011, 0.021, 0.035, 0.052, 0.071,
    0.093, 0.116, 0.143, 0.173, 0.207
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

catch_triangles = [
    tuple(body.verts[i] for i in face)
    for face in body.faces[:catch_face_count]
]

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
    r = envelope_radius(angle, height)
    d = Vector((sin(angle), -cos(angle), 0.0))

    p = SECTION_CENTRE + d * (r + offset)
    p.z = height

    return p

footprint_points = [
    envelope_point(TAU * j / SECTION_SAMPLES, 0.076)
    for j in range(SECTION_SAMPLES)
]

footprint_lengths = [0.0]

for j in range(SECTION_SAMPLES):
    d = (
        footprint_points[(j + 1) % SECTION_SAMPLES]
        - footprint_points[j]
    )

    footprint_lengths.append(footprint_lengths[-1] + d.length)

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


# ========================================================================
# Continuous compressed chafing mat
#
# The upper edge enters the net. The lower layers roll outward and
# flatten onto the deck. Surface coordinates follow the fibre direction.
# ========================================================================

UP = Vector((0.0, 0.0, 1.0))
MAT_COUNT = 88
MAT_SECTIONS = 6
NET_RESERVE = 1940

mat_columns = []
mat_coordinates = []
mat_essential = []
mat_variation = []

def chafe_top(angle):
    h = (
        0.147
        + 0.017 * sin(5.0 * angle + 0.73)
        + 0.014 * cos(9.0 * angle - 0.64)
        + 0.008 * sin(17.0 * angle + 0.91)
    )

    throat = gaussian(math.atan2(sin(angle), cos(angle)), 0.34)

    rear = gaussian(
        math.atan2(sin(angle - pi), cos(angle - pi)), 0.42
    )

    return max(0.048, h * (1.0 - 0.59 * throat - 0.27 * rear))

for j in range(MAT_COUNT):
    s = footprint_length * j / MAT_COUNT
    angle = angle_at_distance(s)
    direction = Vector((sin(angle), -cos(angle), 0.0))

    h = chafe_top(angle) + rng.uniform(-0.011, 0.011)

    r0 = envelope_radius(angle, h)
    r1 = envelope_radius(angle, h * 0.72)
    r2 = envelope_radius(angle, max(0.028, h * 0.36))
    r3 = envelope_radius(angle, 0.022)

    rounded = max(r1, r2, r3)

    ripple = (
        0.0037 * sin(j * 1.81 + 0.7)
        + 0.0026 * cos(j * 0.89)
        + rng.uniform(-0.0025, 0.0025)
    )

    end_amount = 0.72 + 0.28 * smooth(0.052, 0.125, h)

    radii = [
        r0 - 0.017,
        r1 + 0.004 + ripple * 0.35,
        max(r2, rounded - 0.008) + 0.011 + ripple,
        rounded + 0.019 * end_amount + ripple,
        rounded + rng.uniform(0.025, 0.047) * end_amount + ripple,
        min(r0, r1, r2, r3) - 0.042,
    ]

    heights = [
        h,
        h * 0.72,
        max(0.026, h * 0.36),
        rng.uniform(0.010, 0.016),
        rng.uniform(0.0011, 0.0030),
        0.0035,
    ]

    column = []

    for k in range(MAT_SECTIONS):
        p = SECTION_CENTRE + direction * radii[k]
        p.z = heights[k]
        column.append(p)

    mat_essential.append(column)
    mat_variation.append(
        clamp(0.40 + 0.16 * sin(j * 0.71) + rng.uniform(-0.14, 0.14))
    )

# A light circumferential relaxation preserves the irregular outline
# and removes abrupt changes where the underlying contour is compressed.
for unused in range(2):
    old_columns = mat_essential
    mat_essential = []

    for j in range(MAT_COUNT):
        column = []

        for k in range(MAT_SECTIONS):
            p = old_columns[j][k]
            previous = old_columns[(j - 1) % MAT_COUNT][k]
            following = old_columns[(j + 1) % MAT_COUNT][k]

            weight = 0.12 if k != 4 else 0.065
            q = p * (1.0 - 2.0 * weight) + (previous + following) * weight

            if k == 0:
                q.z = p.z

            if k == 4:
                q.z = max(0.0008, p.z)

            column.append(q)

        mat_essential.append(column)

for j in range(MAT_COUNT):
    column = mat_essential[j]

    mat_columns.append([body.vertex(p) for p in column])

    cumulative = [0.0]

    for k in range(1, MAT_SECTIONS):
        cumulative.append(
            cumulative[-1] + (column[k] - column[k - 1]).length
        )

    mat_coordinates.append(cumulative)

for j in range(MAT_COUNT):
    jn = (j + 1) % MAT_COUNT

    s0 = footprint_length * j / MAT_COUNT
    s1 = footprint_length * (j + 1) / MAT_COUNT

    for k in range(MAT_SECTIONS):
        kn = (k + 1) % MAT_SECTIONS

        v00 = mat_coordinates[j][k]
        v10 = mat_coordinates[jn][k]

        if kn == 0:
            v01 = v00 + (mat_essential[j][0] - mat_essential[j][k]).length
            v11 = v10 + (mat_essential[jn][0] - mat_essential[jn][k]).length
        else:
            v01 = mat_coordinates[j][kn]
            v11 = mat_coordinates[jn][kn]

        body.face(
            (mat_columns[j][k], mat_columns[j][kn],
             mat_columns[jn][kn], mat_columns[jn][k]),
            6,
            (
                (s0, v00, mat_variation[j]),
                (s0, v01, mat_variation[j]),
                (s1, v11, mat_variation[jn]),
                (s1, v10, mat_variation[jn])
            )
        )

def mat_sample(distance, section):
    x = (distance / footprint_length * MAT_COUNT) % MAT_COUNT
    j = int(floor(x))
    jn = (j + 1) % MAT_COUNT
    u = x - j

    section = clamp(section, 0.0, 4.0)
    k = min(3, int(floor(section)))
    v = section - k

    p0 = mat_essential[j][k].lerp(mat_essential[j][k + 1], v)
    p1 = mat_essential[jn][k].lerp(mat_essential[jn][k + 1], v)

    return p0.lerp(p1, u)

def mat_frame(distance, section):
    p = mat_sample(distance, section)

    tangent = unit(
        mat_sample(distance + 0.009, section)
        - mat_sample(distance - 0.009, section)
    )

    downward = unit(
        mat_sample(distance, min(4.0, section + 0.12))
        - mat_sample(distance, max(0.0, section - 0.12))
    )

    normal = unit(downward.cross(tangent))

    radial = unit(Vector((
        p.x - SECTION_CENTRE.x,
        p.y - SECTION_CENTRE.y,
        0.0
    )))

    expected = unit(
        radial * (1.0 - smooth(2.0, 3.9, section))
        + UP * smooth(2.0, 3.9, section)
    )

    if normal.dot(expected) < 0.0:
        normal.negate()

    normal = unit(normal * 0.65 + expected * 0.35)

    return p, tangent, normal


# ========================================================================
# Limp overlapping chafe bundles
#
# Each bundle is a flattened solid with a buried root, a rounded bend
# and a low, blunt, separated end lying along the deck.
# ========================================================================

def fibre_bundle(points, widths, thicknesses, normals, kind, variation):
    count = len(points)
    lengths = [0.0]
    section_indices = []
    previous_side = None

    for j in range(count):
        if j == 0:
            tangent = unit(points[1] - points[0])
        elif j == count - 1:
            tangent = unit(points[j] - points[j - 1])
        else:
            tangent = unit(points[j + 1] - points[j - 1])

        if j:
            lengths.append(
                lengths[-1] + (points[j] - points[j - 1]).length
            )

        normal = Vector(normals[j])
        normal -= tangent * normal.dot(tangent)

        if normal.length_squared < 1.0e-12:
            normal = tangent.cross(Vector((1.0, 0.0, 0.0)))

            if normal.length_squared < 1.0e-12:
                normal = tangent.cross(Vector((0.0, 1.0, 0.0)))

        normal.normalize()
        side = unit(tangent.cross(normal))

        if previous_side is not None and side.dot(previous_side) < 0.0:
            side.negate()
            normal.negate()

        previous_side = side.copy()

        width = widths[j]
        thickness = thicknesses[j]
        centre = points[j]

        # Broad upper face and narrow underside.
        cross_section = [
            centre - side * width + normal * (thickness * 0.17),
            centre + side * width + normal * (thickness * 0.17),
            centre - normal * thickness
        ]

        minimum = min(p.z for p in cross_section)

        if minimum < 0.00035:
            for p in cross_section:
                p.z += 0.00035 - minimum

        section_indices.append([body.vertex(p) for p in cross_section])

    for j in range(count - 1):
        for k in range(3):
            kn = (k + 1) % 3

            # The broad face receives longitudinal rather than twisted fibres.
            across0 = (0.0, 0.76, 0.88)[k]
            across1 = (0.76, 0.88, 1.0)[k]

            body.face(
                (
                    section_indices[j][k],
                    section_indices[j][kn],
                    section_indices[j + 1][kn],
                    section_indices[j + 1][k]
                ),
                kind,
                (
                    (lengths[j], across0, variation),
                    (lengths[j], across1, variation),
                    (lengths[j + 1], across1, variation),
                    (lengths[j + 1], across0, variation)
                )
            )

    body.face(
        tuple(reversed(section_indices[0])), kind,
        ((0.0, 0.88, variation),
         (0.0, 0.76, variation),
         (0.0, 0.0, variation)),
        False
    )

    body.face(
        section_indices[-1], kind,
        ((lengths[-1], 0.0, variation),
         (lengths[-1], 0.76, variation),
         (lengths[-1], 0.88, variation)),
        False
    )

fringe_budget = max(0, available() - NET_RESERVE)
hank_count = min(103, max(55, int(fringe_budget * 0.83 / 26.0)))

hank_records = []

for j in range(hank_count):
    if available() < NET_RESERVE + 26:
        break

    s = footprint_length * (j + rng.uniform(-0.32, 0.32)) / hank_count

    # Neighbouring fibres share a prevailing lay, with local deviations.
    flow = 0.031 * sin(s * 5.7 + 0.34) + 0.019 * cos(s * 2.8)
    drift = flow + rng.uniform(-0.016, 0.019)

    if abs(drift) < 0.007:
        drift += 0.010 if flow >= 0.0 else -0.010

    end_lay = drift * rng.uniform(1.12, 1.65)
    section_start = rng.uniform(0.04, 0.58)

    width = rng.uniform(0.014, 0.027)
    variation = rng.uniform(0.11, 0.93)

    choice = rng.random()

    if choice < 0.22:
        kind = 8
    elif choice > 0.79:
        kind = 7
    else:
        kind = 2

    sections = [
        section_start,
        rng.uniform(1.00, 1.38),
        rng.uniform(1.93, 2.30),
        rng.uniform(2.91, 3.28),
        rng.uniform(3.75, 4.0)
    ]

    distances = [
        s,
        s + drift * 0.14,
        s + drift * 0.39,
        s + drift * 0.79,
        s + end_lay
    ]

    lifts = [
        -0.011,
        rng.uniform(0.001, 0.004),
        rng.uniform(0.003, 0.008),
        rng.uniform(0.002, 0.005),
        0.001
    ]

    pts = []
    axes = []

    for k in range(5):
        p, tangent, normal = mat_frame(distances[k], sections[k])
        p += normal * lifts[k]

        if k == 4:
            outward = unit(Vector((
                p.x - SECTION_CENTRE.x,
                p.y - SECTION_CENTRE.y,
                0.0
            )))

            p += outward * rng.uniform(0.002, 0.019)
            p += tangent * rng.uniform(-0.009, 0.009)
            p.z = rng.uniform(0.0011, 0.0039)
            normal = UP.copy()

        elif k == 3:
            normal = unit(normal * 0.58 + UP * 0.42)

        pts.append(p)
        axes.append(normal)

    fibre_bundle(
        pts,
        [
            width * 0.53,
            width * 0.91,
            width,
            width * rng.uniform(0.71, 0.95),
            width * rng.uniform(0.36, 0.69)
        ],
        [
            0.0041,
            rng.uniform(0.0041, 0.0068),
            rng.uniform(0.0040, 0.0072),
            rng.uniform(0.0020, 0.0041),
            rng.uniform(0.0007, 0.0016)
        ],
        axes, kind, variation
    )

    hank_records.append((s, drift, end_lay, width, variation, pts, axes))

rng.shuffle(hank_records)

# Smaller split fibres separate from the bunches near their lower ends.
for record in hank_records:
    if available() < NET_RESERVE + 14:
        break

    s, drift, end_lay, width, variation, pts, axes = record

    root_point = pts[1].lerp(pts[2], rng.uniform(0.13, 0.84))
    root_point -= axes[1] * 0.0017

    offset = rng.choice((-1.0, 1.0)) * rng.uniform(0.006, 0.018)

    bend, tangent, normal = mat_frame(
        s + drift * 0.83 + offset,
        rng.uniform(2.62, 3.23)
    )

    bend += normal * rng.uniform(0.003, 0.007)

    end, tangent_end, normal_end = mat_frame(
        s + end_lay + offset * 1.9,
        rng.uniform(3.72, 4.0)
    )

    radial = unit(Vector((
        end.x - SECTION_CENTRE.x,
        end.y - SECTION_CENTRE.y,
        0.0
    )))

    end += radial * rng.uniform(0.005, 0.024)
    end += tangent_end * rng.uniform(-0.014, 0.014)
    end.z = rng.uniform(0.0009, 0.0030)

    w = width * rng.uniform(0.17, 0.38)

    fibre_bundle(
        [root_point, bend, end],
        [w * 0.65, w, w * rng.uniform(0.30, 0.64)],
        [0.0024, 0.0020, 0.00075],
        [axes[1], unit(normal + UP * 0.38), UP],
        rng.choice((2, 7, 7, 8)),
        clamp(variation + rng.uniform(-0.09, 0.24))
    )


# ========================================================================
# Raised physical net strands and knots
# ========================================================================

assert available() > 0, "Fixed geometry exceeds the triangle budget"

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

                        weight = (
                            0.43 + 1.58 * outline + 1.02 * crown
                            + 0.54 * shoulder + 0.35 * forward
                        )

                        weights.append(weight)

                    score = sum(weights) / len(weights)
                    score *= rng.uniform(0.78, 1.31)
                    score += 0.055 * min(len(current), 9)

                    runs.append((score, direction, list(current)))
                    current = []

                elif not visible:
                    current = []

            start = stop

runs.sort(key=lambda item: item[0], reverse=True)

knot_reserve = min(520, int(available() * 0.204))
raised_vertices = {}
occupied_edges = set()

for score, direction, path in runs:
    cost = 6 * (len(path) - 1) + 2

    if available() - cost < knot_reserve:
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

def add_knot(a, b):
    p = mesh_sample(a, b)
    normal = surface_normal(a, b)

    along = unit(
        mesh_sample(a + 0.25, b) - mesh_sample(a - 0.25, b)
    )

    across = unit(normal.cross(along))
    theta = rng.uniform(-0.77, 0.77)

    axis = unit(along * cos(theta) + across * sin(theta))
    side = unit(normal.cross(axis))

    scale = rng.uniform(0.91, 1.16)
    centre = p + normal * 0.0038

    poles = [
        body.vertex(centre - axis * (0.0088 * scale)),
        body.vertex(centre + axis * (0.0085 * scale))
    ]

    equator = []

    for k in range(4):
        t = TAU * k / 4.0 + 0.21

        offset = (
            side * (cos(t) * 0.0067 * scale)
            + normal * (sin(t) * 0.0059 * scale)
        )

        equator.append(body.vertex(centre + offset))

    variation = rng.uniform(0.29, 0.86)

    for k in range(4):
        kn = (k + 1) % 4

        body.face(
            (poles[0], equator[kn], equator[k]), 1,
            ((0.0, (k + 0.5) / 4, variation),
             (0.008, (k + 1) / 4, variation),
             (0.008, k / 4, variation))
        )

        body.face(
            (poles[1], equator[k], equator[kn]), 1,
            ((0.016, (k + 0.5) / 4, variation),
             (0.008, k / 4, variation),
             (0.008, (k + 1) / 4, variation))
        )

knot_candidates = []

for (a, b), directions in raised_vertices.items():
    side = abs(wrap(a))
    score = rng.random() + 0.92 * (len(directions) - 1)
    score += 0.39 * gaussian(side - 19.0, 4.0)
    score += 0.28 * gaussian(side - 5.0, 7.0)

    knot_candidates.append((score, a, b))

knot_candidates.sort(reverse=True)

for score, a, b in knot_candidates:
    if available() < 8:
        break

    add_knot(a, b)


# ========================================================================
# Final dimensions, shared material and object hierarchy
# ========================================================================

for p in body.verts:
    if p.z < 0.00035:
        p.z = 0.00035

all_points = body.verts + tie.verts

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

shared_material = make_material()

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

assert triangle_count <= MAX_TRIANGLES, "CodEnd triangle budget exceeded"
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
assert (tie_object.location - final_position(hinge)).length < 0.000001
