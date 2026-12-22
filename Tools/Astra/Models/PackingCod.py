import bpy
import bmesh
import mathutils
import math
import random

# PackingCod
# Atlantic cod resting on its right flank.
# Anatomical dimensions are in millimetres until mesh construction.
# s increases toward the tail. d increases toward the dorsal margin.

SEED = 481973
random.seed(SEED)
rng = random.Random(SEED)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
Vector = mathutils.Vector


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gauss(x, w):
    return exp(-((x / w) ** 2))


def curve(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    n = len(points)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    sec = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    slopes = [sec[0]]

    for i in range(1, n - 1):
        a, b = sec[i - 1], sec[i]
        if a * b <= 0.0:
            slopes.append(0.0)
        else:
            wa = 2.0 * h[i] + h[i - 1]
            wb = h[i] + 2.0 * h[i - 1]
            slopes.append((wa + wb) / (wa / a + wb / b))

    slopes.append(sec[-1])

    def evaluate(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]

        lo, hi = 0, n - 1

        while hi - lo > 1:
            mid = (lo + hi) // 2
            if x >= xs[mid]:
                lo = mid
            else:
                hi = mid

        t = (x - xs[lo]) / h[lo]
        t2 = t * t
        t3 = t2 * t

        return (
            (2.0 * t3 - 3.0 * t2 + 1.0) * ys[lo]
            + (t3 - 2.0 * t2 + t) * h[lo] * slopes[lo]
            + (-2.0 * t3 + 3.0 * t2) * ys[lo + 1]
            + (t3 - t2) * h[lo] * slopes[lo + 1]
        )

    return evaluate


# -------------------------------------------------------------------------
# Resting silhouette and cranial proportions
# -------------------------------------------------------------------------

body_table = [
    (0,     5.8, 22.7,  0.0, 23.8),
    (1,     6.7, 23.1,  5.7, 23.9),
    (3,     8.3, 23.9,  9.4, 24.0),
    (6,    10.4, 25.2, 12.6, 24.2),
    (12,   14.2, 27.8, 16.5, 24.6),
    (20,   18.8, 30.6, 20.0, 25.1),
    (28,   22.8, 33.2, 22.9, 25.8),
    (37,   26.6, 35.4, 25.6, 26.6),
    (45,   29.4, 37.2, 27.8, 27.6),
    (53,   31.1, 38.8, 29.5, 28.6),
    (64,   33.0, 40.1, 31.4, 29.8),
    (76,   35.4, 41.5, 32.8, 30.8),
    (88,   38.7, 43.0, 34.0, 31.9),
    (107,  43.0, 45.3, 35.5, 33.6),
    (132,  46.7, 48.0, 36.8, 34.7),
    (157,  47.8, 50.4, 37.2, 35.0),
    (179,  47.0, 50.5, 36.4, 34.1),
    (202,  45.1, 48.1, 34.6, 32.4),
    (226,  42.0, 43.6, 32.0, 30.1),
    (250,  38.2, 38.6, 28.6, 27.0),
    (279,  33.4, 32.9, 24.7, 23.4),
    (307,  29.0, 28.0, 21.0, 20.0),
    (334,  24.6, 23.0, 17.6, 16.8),
    (357,  20.6, 19.0, 14.7, 14.0),
    (381,  16.6, 15.5, 12.0, 11.5),
    (397,  14.8, 14.0, 10.0,  9.6),
    (404,  14.4, 13.7,  8.9,  8.7),
    (410,  14.5, 13.8,  7.5,  7.7),
    (416,  15.5, 14.9,  5.8,  6.7),
    (422,  18.0, 17.2,  4.0,  5.8),
    (429,  22.0, 21.2,  2.4,  4.8),
    (438,  27.8, 26.8,  1.35, 3.8),
    (449,  34.8, 33.4,  0.69, 2.9),
    (459,  39.9, 38.4,  0.40, 2.2),
    (467,  42.3, 40.6,  0.27, 1.8),
    (474,  42.4, 40.7,  0.21, 1.55),
    (478,  42.5, 40.8,  0.16, 1.45),
    (480,  42.5, 40.8,  0.12, 1.40)
]

D, V, W, H = [
    curve([(row[0], row[i]) for row in body_table])
    for i in range(1, 5)
]

spine = curve([
    (0, 0.9), (47, 0.0), (112, -1.6), (180, -2.4),
    (236, -1.2), (290, 0.8), (342, 3.6), (395, 5.9),
    (426, 6.5), (456, 5.6), (480, 4.2)
])

mouth = curve([
    (0, -8.65), (6, -8.92), (14, -9.31),
    (23, -9.85), (31, -10.44), (37.0, -10.97),
    (43, -11.34), (54, -11.55), (76, -8.0),
    (110, -1.0), (150, 0.0), (480, 0.0)
])

lateral = curve([
    (0, 9.7), (60, 11.6), (90, 13.9), (112, 16.4),
    (134, 19.2), (153, 20.0), (171, 18.6), (190, 15.4),
    (214, 10.0), (237, 6.3), (263, 4.1), (290, 3.1),
    (330, 2.5), (370, 1.9), (404, 1.3),
    (434, 0.7), (480, 0.0)
])

# The posterior opercular margin has a sloping lower return,
# a short flexible lobe, and a buried upper hinge.
operculum = curve([
    (-42, 76.0), (-38, 86.0), (-33, 98.1),
    (-28, 108.7), (-23, 116.3), (-18, 121.2),
    (-13, 124.0), (-8, 126.8), (-4, 127.0),
    (1, 129.4), (6, 128.9), (11, 125.7),
    (17, 120.5), (23, 115.9), (30, 106.5),
    (36, 94.8), (41, 84.4)
])

cheek_edge = curve([
    (-37, 53.0), (-32, 59.2), (-28, 67.7),
    (-24, 78.5), (-20, 86.7), (-15, 91.6),
    (-9, 93.4), (-3, 94.2), (4, 93.3),
    (11, 90.7), (18, 84.1), (25, 75.2), (33, 65.0)
])

EYE_S = 48.7
EYE_D = 15.0


def eye_radius(s, d):
    return math.hypot((s - EYE_S) * 0.985, (d - EYE_D) * 1.055)


def radial(s, d):
    middle = 0.5 * (D(s) - V(s))
    radius = 0.5 * (D(s) + V(s))
    return clamp((d - middle) / max(radius, 0.001), -1.0, 1.0)


def gill_gate(d):
    return smooth(-37.0, -23.0, d) * (1.0 - smooth(8.5, 25.0, d))


def gill_edge(d, side=1):
    return (
        operculum(d)
        + 0.31 * side * sin(d * 0.179)
        + 0.55 * sin(d * 0.386 + 0.67) * gill_gate(d)
    )


def gill_opening(d, side=1):
    return gill_gate(d) * (
        0.23
        + 1.04 * gauss(d + 13.2, 7.2)
        + 0.37 * gauss(d + 1.5, 4.8)
        + 0.11 * sin(0.44 * d + side * 0.6)
    )


def bare_breadth(s, d):
    u = radial(s, d)
    shape = max(0.0, 1.0 - u * u)
    head = 1.0 - smooth(66.0, 129.0, s)

    power = (
        0.474
        + 0.071 * smooth(220.0, 407.0, s)
        - 0.121 * head * smooth(0.08, 0.73, u)
        + 0.025 * head * (1.0 - smooth(-0.75, -0.18, u))
    )

    cheek = 0.036 * gauss(s - 76.0, 28.0) * gauss(d + 8.0, 19.0)
    loin = 0.025 * gauss(s - 170.0, 68.0) * gauss(u - 0.38, 0.33)

    return W(s) * shape ** power * (
        1.0 + 0.064 * u - 0.042 * u * u + cheek + loin
    )


def breadth(s, d, side=1, socket=True):
    w = bare_breadth(s, d)

    if w < 0.000001:
        return 0.0

    u = radial(s, d)
    gate = smooth(0.0, 5.0, w) * (1.0 - abs(u) ** 9)
    relief = 0.0

    if s < 111.0:
        # The nasal bridge, preorbital hollow and frontal shelf form
        # distinct planes beneath a continuous skin surface.
        relief -= 2.96 * gauss(s - 31.8, 8.6) * gauss(d - 7.1, 6.4)
        relief += 1.38 * gauss(s - 28.1, 12.4) * gauss(d - 15.4, 3.7)
        relief += 1.02 * gauss(s - 23.0, 11.8) * gauss(d + 1.1, 3.6)

        brow_d = 24.3 + 0.135 * (s - 48.0)
        relief += 2.37 * gauss(s - 49.1, 15.2) * gauss(d - brow_d, 3.15)
        relief += 0.97 * gauss(s - 65.3, 16.9) * gauss(d - 24.4, 5.5)
        relief -= 0.92 * gauss(s - 68.0, 18.0) * gauss(d - 16.1, 5.3)
        relief -= 0.64 * gauss(s - 42.0, 16.3) * gauss(u - 0.86, 0.105)

        m = d - mouth(s)

        relief += 1.24 * gauss(s - 25.9, 15.7) * gauss(m + 5.7, 2.8)
        relief -= 0.94 * gauss(s - 30.9, 12.7) * gauss(m + 10.1, 3.3)
        relief -= 1.57 * gauss(s - 38.7, 3.7) * gauss(m + 0.43, 2.3)
        relief += 0.87 * gauss(s - 42.5, 5.0) * gauss(m + 3.6, 2.6)

        relief += 1.52 * gauss(s - 53.9, 13.8) * gauss(d - 2.1, 3.3)
        relief -= 2.26 * gauss(s - 58.1, 10.4) * gauss(d + 6.3, 6.2)
        relief += 1.85 * gauss(s - 62.1, 10.2) * gauss(d + 15.2, 5.1)
        relief -= 1.36 * gauss(s - 71.7, 10.4) * gauss(d + 20.6, 5.5)
        relief += 0.73 * gauss(s - 76.9, 17.5) * gauss(d + 8.3, 7.9)

        for ns, nd, rx, ry in (
            (25.5, 6.15, 1.68, 1.24),
            (30.5, 7.90, 1.43, 1.28)
        ):
            r = math.hypot((s - ns) / rx, (d - nd) / ry)
            relief += 0.43 * gauss(r - 1.13, 0.45)
            relief -= 1.64 * gauss(r, 0.78)

        if socket:
            r = eye_radius(s, d)
            hood = smooth(15.0, 24.0, d)
            relief -= 3.20 * (1.0 - smooth(7.3, 11.6, r))
            relief += (0.37 + 0.55 * hood) * gauss(r - 11.8, 2.05)

    if 43.0 < s < 148.0:
        g = s - gill_edge(d, side)
        c = s - cheek_edge(d)
        opening = gill_opening(d, side)

        relief -= (
            (1.37 + 0.74 * opening) * gauss(g + 1.1, 4.7)
            + 0.47 * gauss(g - 0.35, 8.5)
        ) * gill_gate(d)

        relief -= 0.61 * gauss(c - 0.32, 4.2) * gauss(d + 10.0, 18.0)
        relief += 1.08 * gauss(s - 84.5, 18.7) * gauss(d - 15.1, 5.5)
        relief -= 1.12 * gauss(s - 85.7, 18.1) * gauss(d - 6.1, 5.5)
        relief += 0.72 * gauss(s - 101.0, 13.4) * gauss(d + 14.3, 8.1)

    if 90.0 < s < 426.0:
        line_gate = smooth(95, 128, s) * (1.0 - smooth(403, 426, s))
        relief += 0.093 * gauss(d - lateral(s), 1.62) * line_gate

        muscle_gate = smooth(100, 148, s) * (1.0 - smooth(355, 415, s))
        phase = 0.264 * s + 1.31 * abs(u) + 0.17 * sin(s * 0.043)
        relief += 0.29 * sin(phase) * muscle_gate * gauss(u - 0.03, 0.81)

        belly_gate = smooth(78, 123, s) * (1.0 - smooth(248, 319, s))

        slack = (
            0.69 * sin(0.061 * s + 1.8)
            + 0.43 * sin(0.119 * s - 0.54)
            - 0.97 * gauss(s - 177.0, 12.0)
            - 0.86 * gauss(s - 213.0, 8.8)
            + 0.48 * gauss(s - 149.0, 12.7)
        )

        relief += slack * gauss(u + 0.69, 0.30) * belly_gate
        relief -= 0.95 * gauss(s - 145, 11.5) * gauss(u + 0.53, 0.16)
        relief -= 1.04 * gauss(s - 191, 14.0) * gauss(u + 0.72, 0.14)
        relief -= 0.68 * gauss(s - 249, 12.7) * gauss(u + 0.55, 0.17)

    relief += side * (
        0.21 * sin(s * 0.066 + u * 4.7)
        + 0.13 * sin(s * 0.133 - u * 2.24)
        + 0.14 * cos(s * 0.041 + u * 7.8)
    ) * (1.0 - smooth(360, 424, s))

    return max(0.0, w + relief * gate)


def lower_clearance(s, d):
    orbit = 3.15 * (1.0 - smooth(11.3, 17.0, eye_radius(s, d)))

    fin = (
        1.42 * smooth(98, 122, s) * (1.0 - smooth(178, 210, s))
        * smooth(-35, -19, d) * (1.0 - smooth(7, 19, d))
    )

    cheek = (
        1.18 * smooth(65, 87, s) * (1.0 - smooth(122, 138, s))
        * smooth(-37, -29, d) * (1.0 - smooth(25, 35, d))
    )

    return max(orbit, fin, cheek)


def surface(s, d, side, socket=True):
    w = breadth(s, d, side, socket)
    if side > 0:
        return H(s) + w
    return max(lower_clearance(s, d), H(s) - w)


def form_field(s, d):
    tone = d / max(0.001, D(s) if d > 0.0 else V(s))
    return (tone, d - lateral(s), d - mouth(s))


# -------------------------------------------------------------------------
# Single-Principled material construction
# -------------------------------------------------------------------------

materials = []


def rgb(r, g, b):
    return (r, g, b, 1.0)


class Shader:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.count = 0

        self.bsdf = self.node('ShaderNodeBsdfPrincipled')
        self.output = self.node('ShaderNodeOutputMaterial')
        self.links.new(self.bsdf.outputs['BSDF'], self.output.inputs['Surface'])

        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind):
        n = self.nodes.new(kind)
        k = self.count
        self.count += 1
        n.location = ((k % 22) * 220 - 4800, -(k // 22) * 290)
        return n

    def put(self, socket, value):
        if hasattr(value, 'is_output'):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def attr(self, name):
        n = self.node('ShaderNodeAttribute')
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs['Vector']

    def split(self, value):
        n = self.node('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], value)
        return tuple(n.outputs[i] for i in range(3))

    def combine(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def math(self, op, x, y=None, z=None):
        n = self.node('ShaderNodeMath')
        n.operation = op
        self.put(n.inputs[0], x)

        if y is not None:
            self.put(n.inputs[1], y)
        if z is not None:
            self.put(n.inputs[2], z)

        return n.outputs[0]

    def add(self, x, y):
        return self.math('ADD', x, y)

    def sub(self, x, y):
        return self.math('SUBTRACT', x, y)

    def mul(self, x, y):
        return self.math('MULTIPLY', x, y)

    def div(self, x, y):
        return self.math('DIVIDE', x, y)

    def mad(self, x, y, z):
        return self.math('MULTIPLY_ADD', x, y, z)

    def inv(self, x):
        return self.sub(1.0, x)

    def absolute(self, x):
        return self.math('ABSOLUTE', x)

    def maximum(self, x, y):
        return self.math('MAXIMUM', x, y)

    def minimum(self, x, y):
        return self.math('MINIMUM', x, y)

    def vector(self, op, x, y=None):
        n = self.node('ShaderNodeVectorMath')
        n.operation = op
        self.put(n.inputs[0], x)

        if y is not None:
            self.put(n.inputs[1], y)

        return n.outputs['Vector']

    def vmul(self, x, y):
        return self.vector('MULTIPLY', x, y)

    def ramp(self, value, a, b, low=0.0, high=1.0):
        n = self.node('ShaderNodeMapRange')
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHERSTEP'
        n.clamp = True

        for i, x in enumerate((value, a, b, low, high)):
            self.put(n.inputs[i], x)

        return n.outputs[0]

    def mix(self, x, y, factor):
        n = self.node('ShaderNodeMix')
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], x)
        self.put(n.inputs[7], y)
        return n.outputs[2]

    def tint(self, color, factor):
        n = self.node('ShaderNodeMix')
        n.data_type = 'RGBA'
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[6], color)
        self.put(n.inputs[7], self.combine(factor, factor, factor))
        return n.outputs[2]

    def noise(self, p, scale, detail=3.0, roughness=0.58,
              distortion=0.0, color=False):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], p)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = roughness
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Color' if color else 'Fac']

    def cells(self, p, scale, edge=False, randomness=1.0):
        n = self.node('ShaderNodeTexVoronoi')
        n.voronoi_dimensions = '3D'
        n.feature = 'DISTANCE_TO_EDGE' if edge else 'F1'
        if not edge:
            n.distance = 'EUCLIDEAN'
        self.put(n.inputs['Vector'], p)
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = randomness
        return n.outputs['Distance']

    def ellipse(self, x, y, cx, cy, rx, ry):
        a = self.mul(self.sub(x, cx), 1.0 / rx)
        b = self.mul(self.sub(y, cy), 1.0 / ry)
        return self.math('SQRT', self.add(self.mul(a, a), self.mul(b, b)))

    def bump(self, height, distance, strength, normal=None):
        n = self.node('ShaderNodeBump')
        self.put(n.inputs['Height'], height)
        n.inputs['Distance'].default_value = distance
        n.inputs['Strength'].default_value = strength

        if normal is not None:
            self.put(n.inputs['Normal'], normal)

        return n.outputs['Normal']

    def finish(self, color, metallic, roughness, normal=None):
        self.put(self.bsdf.inputs['Base Color'], color)
        self.put(self.bsdf.inputs['Metallic'], metallic)
        self.put(self.bsdf.inputs['Roughness'], roughness)

        if normal is not None:
            self.put(self.bsdf.inputs['Normal'], normal)

        self.bsdf.location = (900, 320)
        self.output.location = (1220, 320)


def ray_fields(a, p, ray, v):
    grain = a.noise(p, 1.04, 2.7, 0.62)
    wandering = a.noise(p, 0.082, 3.2, 0.62, 0.30)

    stream = a.combine(ray, a.mul(v, 0.72), 0.73)
    individual = a.noise(stream, 0.91, 2.1, 0.57)
    intensity = a.ramp(individual, 0.21, 0.77, 0.35, 1.0)

    phase = a.add(ray, a.mad(wandering, 0.34, -0.17))
    phase = a.add(phase, a.mad(grain, 0.055, -0.0275))

    branch_start = a.mad(individual, 0.43, 0.14)
    fork = a.ramp(a.sub(v, branch_start), -0.025, 0.37)
    spacing = a.mul(fork, a.mad(wandering, 0.23, 0.085))

    width = a.add(
        a.mad(individual, -0.22, 0.922),
        a.mul(v, 0.051)
    )

    left = a.math('COSINE', a.mul(a.add(phase, spacing), TAU))
    right = a.math('COSINE', a.mul(a.sub(phase, spacing), TAU))

    left = a.ramp(left, width, 0.999)
    right = a.ramp(right, a.add(width, 0.018), 0.999)

    broad = a.ramp(a.math('COSINE', a.mul(phase, TAU)), -0.29, 0.99)
    rays = a.maximum(left, a.mul(right, 0.87))

    tertiary_phase = a.add(a.mul(phase, 2.95), a.mul(wandering, 0.32))
    tertiary = a.ramp(
        a.math('COSINE', a.mul(tertiary_phase, TAU)), 0.90, 0.999
    )
    tertiary = a.mul(tertiary, a.ramp(v, 0.59, 0.93))
    rays = a.maximum(rays, a.mul(tertiary, 0.38))

    reach = a.mad(individual, 0.37, 0.688)
    termination = a.inv(a.ramp(a.sub(v, reach), -0.076, 0.036))
    rays = a.mul(a.mul(rays, intensity), termination)

    return rays, broad, grain, individual


def make_skin():
    a = Shader("PackingCod | Wet mottled skin and living tissue")

    p = a.attr("Anatomy")
    s, d, depth = a.split(p)
    tone, ll_distance, mouth_distance = a.split(a.attr("SkinField"))
    gdist, plate, rim = a.split(a.attr("Features"))
    ray, v, edge = a.split(a.attr("Web"))
    membrane, pale, paired = a.split(a.attr("Tissue"))
    arc, cheek_dist, layer_depth = a.split(a.attr("Dermis"))
    lip, cavity, fold = a.split(a.attr("MouthTissue"))

    macro = a.noise(p, 0.019, 5.0, 0.65, 0.57)
    clouds = a.noise(p, 0.063, 4.4, 0.67, 0.63)
    fleck = a.noise(p, 0.237, 3.5, 0.65, 0.43)
    grain = a.noise(p, 1.49, 2.8, 0.59, 0.14)

    head = a.inv(a.ramp(s, 74.0, 143.0))
    belly_gate = a.inv(a.ramp(tone, -0.92, -0.25))

    irregular = a.add(
        tone,
        a.add(
            a.mad(macro, 0.57, -0.285),
            a.add(
                a.mad(clouds, 0.66, -0.33),
                a.mad(fleck, 0.31, -0.155)
            )
        )
    )

    belly = a.mix(
        rgb(0.443, 0.405, 0.316),
        rgb(0.748, 0.698, 0.567),
        a.ramp(macro, 0.16, 0.84)
    )

    flank = a.mix(
        rgb(0.125, 0.135, 0.076),
        rgb(0.330, 0.291, 0.173),
        a.ramp(clouds, 0.15, 0.83)
    )

    dorsum = a.mix(
        rgb(0.026, 0.035, 0.016),
        rgb(0.116, 0.101, 0.045),
        a.ramp(macro, 0.17, 0.83)
    )

    color = a.mix(belly, flank, a.ramp(irregular, -0.89, -0.025))
    color = a.mix(color, dorsum, a.ramp(irregular, -0.105, 0.77))
    color = a.tint(color, a.mad(clouds, 0.62, 0.69))

    cloud_mask = a.mul(
        a.inv(a.ramp(clouds, 0.26, 0.55)),
        a.ramp(irregular, -0.67, 0.18)
    )

    color = a.mix(color, rgb(0.060, 0.042, 0.017), a.mul(cloud_mask, 0.43))

    # Irregular, overlapping pigment islands at four physical scales.
    warp_a = a.noise(p, 0.087, 3.8, 0.66, 0.54, True)
    warp_b = a.noise(p, 0.315, 3.2, 0.65, 0.43, True)

    spots_p = a.vector('ADD', p, a.vmul(warp_a, (7.4, 5.9, 6.5)))
    spots_p = a.vector('ADD', spots_p, a.vmul(warp_b, (1.75, 1.39, 1.81)))
    spots_p = a.vmul(spots_p, (0.87, 1.08, 0.97))

    big_noise = a.noise(spots_p, 0.106, 3.7, 0.65, 0.45)
    medium_noise = a.noise(spots_p, 0.237, 3.1, 0.63, 0.29)
    micro_noise = a.noise(spots_p, 0.565, 2.6, 0.60, 0.18)

    big = a.cells(spots_p, 0.099)
    medium = a.cells(spots_p, 0.199)
    small = a.cells(spots_p, 0.387)
    pepper = a.cells(spots_p, 0.749)

    big = a.add(big, a.mad(medium_noise, 0.46, -0.23))
    big = a.add(big, a.mad(fleck, 0.23, -0.115))
    medium = a.add(medium, a.mad(micro_noise, 0.31, -0.155))
    small = a.add(small, a.mad(grain, 0.26, -0.13))
    pepper = a.add(pepper, a.mad(grain, 0.17, -0.085))

    big = a.inv(a.ramp(big, 0.125, 0.448))
    medium = a.inv(a.ramp(medium, 0.103, 0.436))
    small = a.inv(a.ramp(small, 0.082, 0.370))
    pepper = a.inv(a.ramp(pepper, 0.063, 0.285))

    big = a.mul(big, a.ramp(big_noise, 0.17, 0.69, 0.33, 1.0))
    medium = a.mul(medium, a.ramp(fleck, 0.12, 0.79, 0.47, 1.0))
    small = a.mul(small, a.ramp(micro_noise, 0.11, 0.82, 0.40, 1.0))

    blotches = a.inv(a.ramp(big_noise, 0.26, 0.461))
    blotches = a.mul(blotches, a.ramp(clouds, 0.19, 0.75, 0.35, 0.94))

    pigment_tone = a.add(irregular, a.mul(head, 0.16))
    pigment_tone = a.add(pigment_tone, a.mad(big_noise, 0.47, -0.235))
    pigment = a.ramp(pigment_tone, -0.76, 0.035)
    pigment = a.mul(pigment, a.ramp(s, 0.0, 25.0, 0.75, 1.0))

    density = a.add(0.88, a.mul(head, 0.12))
    density = a.add(density, a.mul(a.ramp(tone, 0.20, 0.81), 0.12))

    large_marks = a.maximum(big, a.mul(blotches, 0.89))
    large_marks = a.maximum(large_marks, a.mul(medium, 0.97))

    spots = a.mul(a.mul(large_marks, pigment), density)
    fine_spots = a.mul(a.maximum(small, a.mul(pepper, 0.69)), pigment)

    spot_color = a.mix(
        rgb(0.011, 0.0065, 0.0025),
        rgb(0.064, 0.036, 0.012),
        a.ramp(fleck, 0.13, 0.84)
    )

    color = a.mix(color, spot_color, a.mul(spots, 0.97))
    color = a.mix(color, rgb(0.024, 0.014, 0.005), a.mul(fine_spots, 0.73))

    light_islands = a.mul(
        a.ramp(medium_noise, 0.626, 0.778),
        a.mul(pigment, a.inv(spots))
    )

    color = a.mix(color, rgb(0.344, 0.292, 0.171), a.mul(light_islands, 0.27))

    # Subtle muscle bands beneath the skin.
    band_phase = a.add(
        a.mul(s, 0.292),
        a.add(
            a.mul(a.absolute(a.sub(tone, 0.045)), 3.65),
            a.mad(macro, 2.1, -1.05)
        )
    )

    band_phase = a.add(band_phase, a.mul(clouds, 0.54))
    muscle_wave = a.math('COSINE', band_phase)
    muscle = a.ramp(muscle_wave, 0.32, 0.997)
    muscle_gate = a.mul(a.ramp(s, 91, 151), a.inv(a.ramp(s, 372, 427)))
    muscle = a.mul(muscle, muscle_gate)

    color = a.tint(color, a.mad(muscle, -0.067, 1.0))

    jaw_warm = a.mul(
        a.inv(a.ramp(s, 36, 105)),
        a.inv(a.ramp(tone, -0.82, -0.23))
    )

    color = a.mix(color, rgb(0.399, 0.300, 0.198), a.mul(jaw_warm, 0.22))

    # Interrupted lateral line with local variation in width and pigment.
    ll = a.absolute(
        a.add(
            ll_distance,
            a.add(a.mad(fleck, 0.57, -0.285), a.mad(clouds, 0.57, -0.285))
        )
    )

    line_width = a.ramp(s, 145, 408, 1.04, 0.57)
    ld = a.div(ll, line_width)
    line_gate = a.mul(a.ramp(s, 110, 141), a.inv(a.ramp(s, 414, 444)))

    line_noise = a.noise(a.vmul(p, (1.0, 0.24, 0.26)), 0.119, 2.8, 0.61)
    breaks = a.ramp(line_noise, 0.33, 0.61, 0.045, 1.0)
    breaks = a.mul(breaks, a.ramp(fleck, 0.16, 0.77, 0.58, 1.0))

    line = a.mul(a.inv(a.ramp(ld, 0.14, 1.51)), line_gate)
    line = a.mul(line, breaks)
    halo = a.mul(a.inv(a.ramp(ld, 0.22, 2.74)), line_gate)

    line_color = a.mix(
        rgb(0.277, 0.259, 0.151),
        rgb(0.480, 0.433, 0.270),
        a.ramp(clouds, 0.19, 0.78)
    )

    color = a.mix(color, line_color, a.mul(halo, 0.069))
    color = a.mix(color, line_color, a.mul(line, 0.48))

    main_plate = a.inv(a.ramp(a.absolute(a.sub(plate, 1.0)), 0.08, 0.48))
    cheek_plate = a.inv(a.ramp(a.absolute(a.sub(plate, 2.0)), 0.08, 0.48))
    maxilla = a.inv(a.ramp(a.absolute(a.sub(plate, 3.0)), 0.08, 0.48))
    eyelid = a.inv(a.ramp(a.absolute(a.sub(plate, 4.0)), 0.08, 0.48))
    body_only = a.inv(a.ramp(plate, 0.06, 0.46))

    # Recessed gill tissue and a soft, irregular free margin.
    g = a.add(gdist, a.mad(fleck, 0.77, -0.385))
    ggate = a.mul(a.ramp(d, -37.0, -23.0), a.inv(a.ramp(d, 7.0, 23.0)))

    gshadow = a.mul(
        a.inv(a.ramp(a.absolute(a.add(g, 0.51)), 0.25, 5.2)),
        a.mul(ggate, body_only)
    )

    color = a.tint(color, a.mad(gshadow, -0.29, 1.0))

    gill_window = a.mul(
        a.ramp(d, -26.0, -18.0),
        a.inv(a.ramp(d, -5.0, 3.0))
    )
    gill_window = a.mul(gill_window, a.ramp(clouds, 0.19, 0.74, 0.52, 1.0))

    gill_slit = a.mul(
        a.inv(a.ramp(a.absolute(a.add(g, 0.84)), 0.15, 2.0)),
        a.mul(body_only, gill_window)
    )

    gill_red = a.mix(
        rgb(0.072, 0.016, 0.010),
        rgb(0.150, 0.040, 0.024),
        fleck
    )

    color = a.mix(color, gill_red, a.mul(gill_slit, 0.59))

    plate_field = a.mul(main_plate, a.ramp(rim, 0.8, 8.6))
    plate_rim = a.mul(main_plate, a.inv(a.ramp(rim, 0.08, 3.8)))
    plate_rim = a.mul(plate_rim, ggate)

    fan_angle = a.math('ARCTAN2', a.add(d, 6.2), a.sub(s, 63.5))
    fan_wave = a.math('SINE', a.add(a.mul(fan_angle, 21.8), a.mul(macro, 3.7)))
    fan = a.mul(a.mad(fan_wave, 0.5, 0.5), plate_field)

    color = a.mix(color, rgb(0.250, 0.232, 0.148), a.mul(plate_field, 0.085))
    color = a.tint(color, a.mad(fan, -0.080, 1.0))

    membrane_color = a.mix(
        rgb(0.157, 0.133, 0.083),
        rgb(0.361, 0.318, 0.213),
        clouds
    )

    color = a.mix(color, membrane_color, a.mul(plate_rim, 0.37))

    inner_gill = a.mul(
        a.mul(plate_rim, gill_window),
        a.ramp(layer_depth, 0.22, 0.95)
    )

    color = a.mix(color, gill_red, a.mul(inner_gill, 0.70))

    cheek_gate = a.mul(
        a.ramp(d, -30.0, -19.0),
        a.inv(a.ramp(d, -4.0, 13.0))
    )

    cheek_shadow = a.mul(
        a.inv(a.ramp(a.absolute(a.sub(cheek_dist, 0.75)), 0.17, 4.3)),
        a.mul(a.inv(cheek_plate), cheek_gate)
    )

    color = a.tint(color, a.mad(cheek_shadow, -0.099, 1.0))

    cheek_margin = a.mul(
        a.mul(cheek_plate, cheek_gate),
        a.inv(a.ramp(rim, 0.11, 2.65))
    )

    color = a.mix(color, rgb(0.232, 0.203, 0.125), a.mul(cheek_margin, 0.14))

    cheek_sheen = a.mul(
        cheek_plate,
        a.mul(a.ramp(rim, 1.0, 9.0), a.inv(a.ramp(d, 3.0, 22.0)))
    )

    color = a.mix(color, rgb(0.297, 0.273, 0.182), a.mul(cheek_sheen, 0.12))

    # Fleshy lips and the folded interior of the mouth.
    lip_color = a.mix(
        rgb(0.268, 0.190, 0.119),
        rgb(0.523, 0.418, 0.286),
        a.ramp(clouds, 0.19, 0.79)
    )

    lip_color = a.mix(
        lip_color,
        rgb(0.550, 0.463, 0.330),
        a.mul(a.inv(a.ramp(mouth_distance, -1.8, 0.8)), 0.35)
    )

    lip_color = a.tint(lip_color, a.mad(fleck, 0.25, 0.875))
    color = a.mix(color, lip_color, a.mul(lip, 0.78))

    inner_color = a.mix(
        rgb(0.015, 0.0060, 0.0042),
        rgb(0.100, 0.036, 0.023),
        a.ramp(clouds, 0.21, 0.76)
    )

    inner_color = a.tint(inner_color, a.mad(cavity, -0.49, 1.09))
    color = a.mix(color, inner_color, a.ramp(cavity, 0.06, 0.83))
    color = a.tint(color, a.mad(fold, -0.22, 1.0))

    bone_color = a.mix(
        rgb(0.207, 0.158, 0.094),
        rgb(0.443, 0.361, 0.226),
        clouds
    )

    color = a.mix(color, bone_color, a.mul(maxilla, 0.60))

    n1 = a.ellipse(s, d, 25.5, 6.15, 1.68, 1.24)
    n2 = a.ellipse(s, d, 30.5, 7.90, 1.43, 1.28)
    nostril_dist = a.minimum(n1, n2)
    nostril = a.inv(a.ramp(nostril_dist, 0.25, 1.03))

    nasal_rim = a.inv(a.ramp(a.absolute(a.sub(nostril_dist, 1.14)), 0.05, 0.49))

    color = a.mix(color, rgb(0.013, 0.009, 0.004), a.mul(nostril, 0.94))
    color = a.mix(color, rgb(0.255, 0.195, 0.107), a.mul(nasal_rim, 0.29))

    orbital = a.ellipse(s, d, EYE_S, EYE_D, 10.9, 10.15)
    socket = a.inv(a.ramp(orbital, 0.90, 1.28))
    socket = a.mul(socket, a.inv(eyelid))
    color = a.mix(color, rgb(0.043, 0.031, 0.015), a.mul(socket, 0.36))

    lid_margin = a.mul(eyelid, a.inv(a.ramp(rim, 0.02, 1.58)))
    lid_margin = a.mul(lid_margin, a.ramp(fleck, 0.12, 0.82, 0.53, 1.0))

    color = a.mix(color, rgb(0.086, 0.063, 0.029), a.mul(lid_margin, 0.47))

    # Fin tissue with pale, low-contrast distal webbing.
    rays, ray_soft, web_grain, individual = ray_fields(a, p, ray, v)
    ventral = a.inv(a.ramp(tone, -0.38, 0.20))

    dorsal_web = a.mix(
        rgb(0.037, 0.046, 0.028),
        rgb(0.171, 0.166, 0.103),
        a.ramp(clouds, 0.16, 0.82)
    )

    anal_web = a.mix(
        rgb(0.142, 0.145, 0.103),
        rgb(0.346, 0.327, 0.229),
        a.ramp(clouds, 0.16, 0.82)
    )

    web_color = a.mix(dorsal_web, anal_web, a.mul(ventral, 0.85))

    pectoral_color = a.mix(
        rgb(0.053, 0.063, 0.036),
        rgb(0.206, 0.196, 0.121),
        clouds
    )

    web_color = a.mix(web_color, pectoral_color, paired)

    pale_web = a.mix(
        rgb(0.272, 0.255, 0.181),
        rgb(0.520, 0.484, 0.357),
        clouds
    )

    web_color = a.mix(web_color, pale_web, pale)

    grey = a.mix(
        rgb(0.191, 0.210, 0.189),
        rgb(0.421, 0.430, 0.374),
        a.ramp(macro, 0.16, 0.84)
    )

    grey = a.mix(grey, rgb(0.495, 0.476, 0.378), a.mul(pale, 0.74))

    web_light = a.mul(
        a.ramp(v, 0.31, 0.97),
        a.inv(a.mul(ray_soft, 0.31))
    )

    web_color = a.mix(web_color, grey, a.mul(web_light, 0.66))

    web_marks = a.mul(
        a.maximum(medium, a.mul(small, 0.68)),
        a.inv(a.mul(pale, 0.89))
    )

    web_marks = a.mul(web_marks, a.inv(a.mul(v, 0.78)))
    web_color = a.mix(web_color, rgb(0.032, 0.023, 0.009), a.mul(web_marks, 0.66))

    ray_color = a.mix(
        rgb(0.265, 0.244, 0.157),
        rgb(0.458, 0.423, 0.293),
        ventral
    )

    ray_color = a.mix(ray_color, rgb(0.605, 0.547, 0.389), pale)
    web_color = a.mix(web_color, ray_color, a.mul(ray_soft, 0.079))
    web_color = a.mix(web_color, ray_color, a.mul(rays, 0.51))

    margin = a.maximum(
        a.ramp(v, 0.825, 1.0),
        a.inv(a.ramp(edge, 0.0, 0.73))
    )

    margin = a.mul(margin, a.ramp(v, 0.16, 0.65))

    edge_color = a.mix(
        rgb(0.289, 0.308, 0.267),
        rgb(0.479, 0.470, 0.389),
        individual
    )

    web_color = a.mix(web_color, edge_color, a.mul(margin, 0.43))
    web_color = a.tint(web_color, a.mad(web_grain, 0.27, 0.865))

    color = a.mix(color, web_color, membrane)

    # Small overlapping scales in the normal channel only.
    scale_s = a.add(s, a.mad(fleck, 0.24, -0.12))
    scale_arc = a.add(arc, a.mad(clouds, 0.43, -0.215))
    scale_arc = a.add(scale_arc, a.mad(grain, 0.060, -0.030))

    row = a.mul(scale_arc, 0.854)
    row_index = a.math('FLOOR', row)
    row_y = a.sub(a.math('FRACT', row), 0.5)
    stagger = a.mul(row_index, 0.5)

    scale_x = a.add(a.mul(scale_s, 0.688), stagger)
    scallop = a.mul(a.mul(row_y, row_y), 1.33)
    scale_x = a.math('FRACT', a.add(scale_x, scallop))

    scale_rim = a.ramp(scale_x, 0.72, 0.991)
    rounded = a.math('SINE', a.mul(scale_x, PI))
    rounded = a.mul(rounded, a.inv(a.mul(a.absolute(row_y), 0.77)))

    scale_height = a.add(a.mul(rounded, 0.54), a.mul(scale_rim, 0.46))
    side_fade = a.inv(a.ramp(a.absolute(row_y), 0.32, 0.50))
    scale_height = a.mul(scale_height, a.mad(side_fade, 0.64, 0.36))

    tiny_cells = a.cells(a.vmul(p, (0.88, 1.12, 1.13)), 0.78, True, 0.46)
    tiny_cells = a.ramp(tiny_cells, 0.012, 0.147)
    scale_height = a.add(a.mul(scale_height, 0.85), a.mul(tiny_cells, 0.15))

    scale_gate = a.mul(
        a.ramp(s, 65.0, 136.0, 0.035, 1.0),
        a.ramp(tone, -0.99, -0.42, 0.43, 1.0)
    )

    scale_gate = a.mul(scale_gate, a.inv(membrane))
    scale_gate = a.mul(scale_gate, a.inv(maxilla))
    scale_gate = a.mul(scale_gate, a.inv(eyelid))
    scale_gate = a.mul(scale_gate, a.inv(cavity))
    scale_height = a.mul(scale_height, scale_gate)

    pores = a.noise(p, 2.39, 2.6, 0.63)
    fine_height = a.add(a.mul(scale_height, 0.87), a.mul(pores, 0.13))
    normal = a.bump(fine_height, 0.000125, 0.61)

    relief = a.add(a.mul(clouds, 0.17), a.mul(fleck, 0.085))
    relief = a.add(relief, a.mul(line, 0.37))
    relief = a.add(relief, a.mul(fan, 0.40))
    relief = a.add(relief, a.mul(lip, 0.19))
    relief = a.sub(relief, a.mul(fold, 0.30))
    relief = a.sub(relief, a.mul(nostril, 0.94))
    relief = a.add(relief, a.mul(nasal_rim, 0.32))
    relief = a.sub(relief, a.mul(muscle, 0.23))

    belly_folds = a.noise(
        a.vmul(p, (0.61, 1.71, 1.08)),
        0.090, 3.3, 0.64, 0.41
    )

    belly_folds = a.mul(belly_folds, a.mul(belly_gate, muscle_gate))
    relief = a.add(relief, a.mul(belly_folds, 0.37))

    web_height = a.add(a.mul(ray_soft, 0.28), a.mul(rays, 0.65))
    web_height = a.add(web_height, a.mul(web_grain, 0.07))

    relief = a.add(
        a.mul(relief, a.inv(membrane)),
        a.mul(a.mul(web_height, membrane), 0.78)
    )

    normal = a.bump(relief, 0.00029, 0.49, normal)

    # Uneven wet film with longitudinal streaks and smaller dry patches.
    film_p = a.vmul(p, (0.43, 1.38, 1.15))
    film = a.noise(film_p, 0.119, 4.1, 0.66, 0.58)
    film_small = a.noise(p, 0.54, 3.1, 0.64, 0.33)
    film_large = a.noise(p, 0.037, 3.9, 0.63, 0.31)

    wet = a.add(
        a.mul(film, 0.52),
        a.add(a.mul(film_small, 0.29), a.mul(film_large, 0.19))
    )

    wet_patch = a.ramp(wet, 0.372, 0.622)
    rough = a.mad(wet_patch, -0.185, 0.306)
    rough = a.add(rough, a.mul(grain, 0.024))
    rough = a.add(rough, a.mul(gshadow, 0.036))
    rough = a.add(rough, a.mul(cavity, 0.050))
    rough = a.add(rough, a.mul(membrane, 0.026))
    rough = a.sub(rough, a.mul(a.mul(rays, membrane), 0.019))
    rough = a.sub(rough, a.mul(lip, 0.014))

    film_height = a.add(a.mul(film, 0.66), a.mul(film_small, 0.34))
    normal = a.bump(film_height, 0.000052, 0.40, normal)

    a.finish(color, 0.0, rough, normal)
    return a.index


def make_eye():
    a = Shader("PackingCod | Clouded cornea and irregular brown-gold iris")

    p = a.attr("Anatomy")
    ex, ey, radius = a.split(a.attr("EyeField"))

    direction = a.vector('NORMALIZE', a.combine(ex, ey, 0.001))

    striae = a.noise(direction, 31.6, 2.9, 0.59, 0.17)
    sectors = a.noise(direction, 4.6, 3.2, 0.61, 0.40)
    grain = a.noise(p, 1.67, 2.3, 0.56)
    mottled = a.noise(p, 0.47, 3.2, 0.61, 0.28)

    cloud_p = a.vmul(p, (0.83, 1.07, 0.78))
    cloud = a.noise(cloud_p, 0.146, 4.0, 0.64, 0.48)
    cloud_small = a.noise(cloud_p, 0.67, 2.9, 0.59, 0.22)

    pupil_x = a.add(ex, 0.40)
    pupil_y = a.sub(ey, 0.26)

    pupil_radius = a.math(
        'SQRT',
        a.add(
            a.mul(pupil_x, pupil_x),
            a.mul(a.mul(pupil_y, pupil_y), 1.043)
        )
    )

    pupil_radius = a.add(pupil_radius, a.mad(mottled, 0.38, -0.19))
    pupil_radius = a.add(pupil_radius, a.mad(sectors, 0.38, -0.19))

    pupil = a.inv(a.ramp(pupil_radius, 5.91, 6.38))

    r = a.add(radius, a.mad(mottled, 0.42, -0.21))
    r = a.add(r, a.mad(sectors, 0.43, -0.215))

    outer = a.inv(a.ramp(r, 7.94, 8.91))
    cornea = a.inv(a.ramp(r, 8.54, 9.72))

    brown = a.mix(
        rgb(0.022, 0.014, 0.006),
        rgb(0.154, 0.083, 0.024),
        a.ramp(sectors, 0.17, 0.76)
    )

    gold = a.mix(
        rgb(0.076, 0.049, 0.017),
        rgb(0.327, 0.206, 0.062),
        a.ramp(striae, 0.18, 0.82)
    )

    iris = a.mix(brown, gold, a.ramp(mottled, 0.26, 0.76))
    iris = a.tint(iris, a.mad(sectors, 1.01, 0.48))
    iris = a.tint(iris, a.mad(grain, 0.31, 0.845))

    inner = a.inv(a.ramp(a.absolute(a.sub(pupil_radius, 6.45)), 0.05, 0.30))
    inner = a.mul(inner, a.ramp(sectors, 0.30, 0.70, 0.05, 1.0))

    iris = a.mix(iris, rgb(0.280, 0.175, 0.057), a.mul(inner, 0.34))

    limbus = a.mix(
        rgb(0.008, 0.009, 0.006),
        rgb(0.047, 0.034, 0.017),
        mottled
    )

    cloud_mask = a.ramp(
        a.add(a.mul(cloud, 0.77), a.mul(cloud_small, 0.23)),
        0.28, 0.73
    )

    pupil_color = a.mix(
        rgb(0.0038, 0.0050, 0.0051),
        rgb(0.030, 0.037, 0.037),
        cloud_mask
    )

    pupil_color = a.tint(pupil_color, a.mad(grain, 0.19, 0.905))

    color = a.mix(limbus, iris, outer)
    color = a.mix(color, pupil_color, pupil)

    haze = a.mul(cloud_mask, a.mul(cornea, 0.079))
    color = a.mix(color, rgb(0.100, 0.110, 0.105), haze)

    # No painted highlight. Reflections come from the corneal curvature.
    upper_shadow = a.mul(
        a.ramp(ey, 3.0, 7.2),
        a.ramp(radius, 3.5, 8.0)
    )

    color = a.tint(color, a.mad(upper_shadow, -0.49, 1.0))

    metallic = a.mul(a.mul(outer, a.inv(pupil)), 0.27)
    metallic = a.mul(metallic, a.ramp(sectors, 0.13, 0.81, 0.40, 1.0))

    rough = a.add(0.079, a.mul(grain, 0.020))
    rough = a.add(rough, a.mul(cloud_mask, 0.029))
    rough = a.add(rough, a.mul(a.inv(cornea), 0.086))

    a.finish(color, metallic, rough)
    return a.index


def make_barbel():
    a = Shader("PackingCod | Soft tapered chin barbel")

    p = a.attr("Anatomy")
    t, unused_a, unused_b = a.split(a.attr("Features"))

    grain = a.noise(p, 0.72, 2.8, 0.60)
    mottled = a.noise(p, 0.22, 3.0, 0.61)

    color = a.mix(
        rgb(0.311, 0.232, 0.141),
        rgb(0.628, 0.561, 0.404),
        a.ramp(t, 0.01, 0.77)
    )

    color = a.tint(color, a.mad(grain, 0.20, 0.90))
    color = a.tint(color, a.mad(mottled, 0.18, 0.91))

    a.finish(
        color, 0.0,
        a.mad(grain, 0.061, 0.133),
        a.bump(grain, 0.000025, 0.22)
    )

    return a.index


SKIN = make_skin()
EYE = make_eye()
BARBEL = make_barbel()


# -------------------------------------------------------------------------
# Indexed geometry and anatomical material fields
# -------------------------------------------------------------------------

verts = []
faces = []
material_ids = []
smooth_flags = []

anatomy_values = []
skin_values = []
feature_values = []
web_values = []
tissue_values = []
dermis_values = []
mouth_values = []
eye_values = []


def vertex(s, d, z, form=None, features=None, web=None, tissue=None,
           layer_depth=0.0, oral=None, eye=None):
    z = max(0.0, z)
    idx = len(verts)

    verts.append((spine(s) - d, s - 240.0, z))
    anatomy_values.append((s, d, z - H(s)))

    skin_values.append(form_field(s, d) if form is None else form)

    feature_values.append(
        (s - operculum(d), 0.0, 0.0) if features is None else features
    )

    web_values.append((0.0, 0.0, 0.0) if web is None else web)
    tissue_values.append((0.0, 0.0, 0.0) if tissue is None else tissue)
    mouth_values.append((0.0, 0.0, 0.0) if oral is None else oral)
    eye_values.append((0.0, 0.0, 0.0) if eye is None else eye)

    u = radial(s, d)
    radius = 0.5 * (D(s) + V(s))
    arc = radius * math.asin(clamp(u, -1.0, 1.0))

    dermis_values.append((arc, s - cheek_edge(d), layer_depth))

    return idx


def face(indices, mat, smooth_face=True):
    clean = []

    for idx in indices:
        if not clean or idx != clean[-1]:
            clean.append(idx)

    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()

    if len(set(clean)) < 3:
        return

    faces.append(tuple(clean))
    material_ids.append(mat)
    smooth_flags.append(smooth_face)


def bridge(a, b, mat, closed=False, reverse=False, smooth_face=True):
    assert len(a) == len(b)

    count = len(a)

    for j in range(count if closed else count - 1):
        k = (j + 1) % count
        f = (a[j], a[k], b[k], b[j])
        face(f[::-1] if reverse else f, mat, smooth_face)


def solid_grid(layers, mat):
    front, back = layers
    rows, columns = len(front), len(front[0])

    for i in range(rows - 1):
        bridge(front[i], front[i + 1], mat)
        bridge(back[i], back[i + 1], mat, reverse=True)

    boundary = (
        [(i, 0) for i in range(rows)]
        + [(rows - 1, j) for j in range(1, columns)]
        + [(i, columns - 1) for i in range(rows - 2, -1, -1)]
        + [(0, j) for j in range(columns - 2, 0, -1)]
    )

    above = [front[i][j] for i, j in boundary]
    below = [back[i][j] for i, j in boundary]

    bridge(above, below, mat, closed=True, smooth_face=False)


# -------------------------------------------------------------------------
# Continuous cranial and body surface
# -------------------------------------------------------------------------

head_stations = [
    0.0, 0.9, 2.8, 5.8, 8.0, 10.0, 15.0, 20.0,
    23.5, 25.5, 28.0, 30.5, 32.5, 35.0, 37.5, 40.0,
    43.0, 46.0, 49.0, 52.0, 55.0, 58.0, 62.0, 65.0,
    68.0, 73.0
]

trunk_stations = [
    80.0, 87.0, 94.0, 101.0, 108.0, 115.0, 121.0,
    126.0, 131.0, 138.0, 146.0, 155.0, 165.0, 177.0,
    188.0, 199.0, 211.0, 225.0, 240.0, 255.0, 270.0,
    285.0, 300.0, 315.0, 330.0, 345.0, 358.0, 370.0,
    380.0, 389.0, 397.0, 404.0, 410.0, 416.0, 422.0,
    429.0, 438.0, 449.0, 459.0, 467.0, 474.0, 478.0, 480.0
]

# The sagittal contour folds into the mouth and out over the upper lip.
# The upper lip projects ahead of the mandibular tip.

nose_profile = [
    # anterior offset, lateral relief, lip pigment, oral depth
    (14.60,  0.00, 0.00, 0.00),
    (10.82, -0.38, 0.00, 0.00),
    ( 7.67, -0.57, 0.00, 0.00),
    ( 5.72, -0.61, 0.04, 0.00),
    ( 4.82, -0.50, 0.09, 0.00),
    ( 4.39, -0.34, 0.21, 0.00),
    ( 4.12,  0.07, 0.49, 0.00),
    ( 4.05,  0.49, 0.85, 0.00),
    ( 4.47,  0.64, 1.00, 0.01),
    ( 5.48,  0.01, 0.78, 0.13),
    ( 8.12, -2.11, 0.21, 0.67),
    (12.83, -5.32, 0.00, 1.00),
    (12.55, -5.20, 0.00, 1.00),
    ( 6.98, -2.52, 0.14, 0.71),
    ( 2.04, -0.31, 0.68, 0.18),
    ( 0.41,  0.83, 1.00, 0.02),
    ( 0.00,  1.29, 0.92, 0.00),
    ( 0.32,  0.97, 0.67, 0.00),
    ( 0.84,  0.25, 0.30, 0.00),
    ( 1.31, -0.38, 0.10, 0.00),
    ( 1.80,  0.01, 0.02, 0.00),
    ( 2.17,  0.05, 0.00, 0.00),
    ( 2.63,  0.00, 0.00, 0.00),
    ( 2.99,  0.00, 0.00, 0.00),
    ( 3.36,  0.00, 0.00, 0.00),
    ( 3.75,  0.00, 0.00, 0.00),
    ( 4.14,  0.00, 0.00, 0.00),
    ( 4.55,  0.00, 0.00, 0.00),
    ( 4.98,  0.00, 0.00, 0.00),
    ( 5.42,  0.00, 0.00, 0.00),
    ( 5.91,  0.00, 0.00, 0.00),
    ( 6.47,  0.00, 0.00, 0.00),
    ( 7.12,  0.00, 0.00, 0.00),
    ( 7.86,  0.00, 0.00, 0.00)
]

assert len(nose_profile) == 34


def head_levels(s):
    m = mouth(s)
    bottom = -V(s)
    top = D(s)

    aperture = lerp(0.88, 0.16, smooth(11.0, 36.8, s))

    levels = [
        bottom,
        lerp(bottom, m - 4.1, 0.16),
        lerp(bottom, m - 4.1, 0.38),
        lerp(bottom, m - 4.1, 0.62),
        lerp(bottom, m - 4.1, 0.84),
        m - 4.10,
        m - 3.10,
        m - 2.28,
        m - 1.18 * aperture - 0.39,
        m - 1.01 * aperture - 0.14,
        m - 0.80 * aperture - 0.07,
        m - 0.49 * aperture - 0.04,
        m + 0.49 * aperture + 0.04,
        m + 0.81 * aperture + 0.07,
        m + 1.03 * aperture + 0.17,
        m + 1.26 * aperture + 0.55,
        m + 2.62,
        m + 3.59,
        m + 4.53,
        m + 5.76,
        m + 7.30
    ]

    nasal_target = [2.57, 4.51, 6.15, 7.90, 9.66, 11.71, 13.97, 16.65]
    nasal_fit = smooth(9.0, 22.0, s)
    start = levels[-1]

    high_targets = [
        top - (top - start) * (1.0 - i / 13.0) ** 1.44
        for i in range(1, 14)
    ]

    nasal = [lerp(start, 2.57, 0.51)] + nasal_target

    for j in range(9):
        levels.append(lerp(high_targets[j], nasal[j], nasal_fit))

    crown_start = levels[-1]

    for f in (0.38, 0.70, 0.916, 1.0):
        levels.append(lerp(crown_start, top, f))

    spread = smooth(37.5, 58.0, s)

    for j in range(1, 21):
        target = lerp(bottom, levels[21], 1.0 - cos(0.5 * PI * j / 21.0))
        levels[j] = lerp(levels[j], target, spread)

    ordinary = smooth(57.0, 73.0, s)

    for j in range(34):
        regular = lerp(bottom, top, 0.5 - 0.5 * cos(PI * j / 33.0))
        levels[j] = lerp(levels[j], regular, ordinary)

    return levels


tail_trim = curve([
    (0.0, 1.04), (0.20, 0.85), (0.42, 0.37),
    (0.62, 0.0), (0.74, 0.33), (0.84, 1.56),
    (0.92, 4.5), (0.97, 8.35), (1.0, 12.0)
])

tail_edge_s = []
tail_ripple = []
tail_ray = []

for j in range(23):
    u = 2.0 * j / 22.0 - 1.0
    value = 480.0 - tail_trim(abs(u)) + rng.uniform(-0.75, 0.15)

    if j in (4, 12, 16):
        value -= rng.uniform(1.4, 2.75)

    tail_edge_s.append(min(480.0, value))
    tail_ripple.append(rng.uniform(-0.25, 0.25))
    tail_ray.append(j * 0.99 + rng.uniform(-0.095, 0.095))

tail_edge_s[18] = 480.0

head_body = [[], []]
trunk_body = [[], []]

for i, station in enumerate(head_stations):
    upper, lower = [], []
    levels = head_levels(station)

    front_fade = (1.0 - clamp(station / 42.0)) ** 2
    mouth_gate = 1.0 - smooth(31.7, 38.2, station)
    recess_gate = 1.0 - smooth(25.0, 36.7, station)
    base_gate = smooth(0.0, 7.0, W(station))

    for j, d in enumerate(levels):
        nose_s, lip_relief, lip, cavity = nose_profile[j]

        s = station + front_fade * nose_s
        h = H(station)

        local_gate = recess_gate if cavity > 0.05 else mouth_gate

        wa = breadth(station, d, 1)
        wb = breadth(station, d, -1)

        correction = lip_relief * local_gate * base_gate
        wa = max(0.0, wa + correction)
        wb = max(0.0, wb + correction * 0.97)

        m = d - mouth(station)

        fold = gauss(station - 37.2, 3.55) * gauss(m + 0.32, 2.02)
        fold += 0.42 * gauss(station - 39.8, 3.6) * gauss(m + 2.86, 1.9)
        fold = clamp(fold)

        oral = (
            lip * mouth_gate,
            cavity * recess_gate,
            fold
        )

        form = (
            d / max(0.001, D(station) if d > 0 else V(station)),
            d - lateral(station),
            d - mouth(station)
        )

        features = (s - operculum(d), 0.0, 0.0)
        border = i == 0 or j == 0 or j == 33

        if border:
            idx = vertex(s, d, h, form=form, features=features, oral=oral)
            upper.append(idx)
            lower.append(idx)
        else:
            za = h + wa
            zb = max(lower_clearance(s, d), h - wb)

            upper.append(vertex(s, d, za, form=form, features=features, oral=oral))
            lower.append(vertex(s, d, zb, form=form, features=features, oral=oral))

    head_body[0].append(upper)
    head_body[1].append(lower)


for station in trunk_stations:
    upper, lower = [], []

    top_d = D(station)
    bottom_d = -V(station)

    bottom_d -= (
        smooth(83.0, 128.0, station)
        * (1.0 - smooth(224.0, 281.0, station))
        * (
            0.44 * sin(station * 0.087)
            + 0.23 * sin(station * 0.157)
        )
    )

    tail_blend = smooth(397.0, 435.0, station)
    tail_v = clamp((station - 397.0) / 83.0)

    for j in range(23):
        t = j / 22.0
        u = 2.0 * t - 1.0
        circular = -cos(PI * t)
        cross = lerp(circular, u, tail_blend)

        d = 0.5 * (top_d + bottom_d) + 0.5 * (top_d - bottom_d) * cross
        s = station
        h = H(station)

        wa = breadth(station, d, 1)
        wb = breadth(station, d, -1)

        if station >= 397.0:
            trim = 480.0 - tail_edge_s[j]
            s = station - trim * smooth(424.0, 480.0, station)

            d += (
                0.49 * sin(PI * tail_v) * (1.0 - abs(u))
                + 0.57 * u * sin(PI * tail_v)
                + 0.29 * sin(4.3 * u + 0.41) * tail_blend
            )

            fold = (
                0.53 * sin(3.15 * PI * u + 0.24)
                + 0.63 * u
                + tail_ripple[j]
                + 0.23 * sin(6.03 * PI * u + 0.91)
            )

            h += tail_blend * (
                fold * (0.46 + 0.54 * tail_v)
                + 0.38 * sin(PI * tail_v)
                - 0.32 * tail_v
            )

            section = max(0.0, 1.0 - cross * cross)
            stock = W(station) * section ** 0.69

            thickness = (
                0.079
                + 0.30 * (1.0 - tail_v) ** 1.32
                + 0.031 * sin(4.5 * PI * u + 0.28) ** 2
            )

            thickness *= smooth(0.0, 0.125, 1.0 - abs(u))
            caudal_width = max(stock, thickness)

            wa = lerp(wa, caudal_width, smooth(397, 416, station))
            wb = lerp(wb, caudal_width, smooth(397, 416, station))
            h = max(wb + 0.018, h)

        border = j == 0 or j == 22
        form = form_field(station, d)
        features = (s - operculum(d), 0.0, 0.0)
        web = (tail_ray[j], tail_v, float(min(j, 22 - j)))
        caudal_mix = smooth(405.0, 438.0, station + abs(u) * 10.5)
        tissue = (caudal_mix, 0.0, 0.0)

        if border:
            idx = vertex(s, d, h, form, features, web, tissue)
            upper.append(idx)
            lower.append(idx)
        else:
            za = h + wa
            zb = max(lower_clearance(s, d), h - wb)

            upper.append(vertex(s, d, za, form, features, web, tissue))
            lower.append(vertex(s, d, zb, form, features, web, tissue))

    trunk_body[0].append(upper)
    trunk_body[1].append(lower)


body_face_ranges = [[], []]


def body_face(ids, side_id):
    if side_id == 1:
        ids = tuple(reversed(ids))

    before = len(faces)
    face(ids, SKIN)

    if len(faces) > before:
        body_face_ranges[side_id].append(len(faces) - 1)


def body_bridge(a, b, side_id):
    for j in range(len(a) - 1):
        body_face((a[j], a[j + 1], b[j + 1], b[j]), side_id)


for side_id in range(2):
    head_grid = head_body[side_id]
    trunk_grid = trunk_body[side_id]

    for i in range(len(head_grid) - 1):
        body_bridge(head_grid[i], head_grid[i + 1], side_id)

    # Reduce cross-sectional resolution behind the sculpted head.
    a = head_grid[-1]
    b = trunk_grid[0]

    for k in range(11):
        i = 3 * k
        j = 2 * k

        body_face((a[i], a[i + 1], b[j + 1], b[j]), side_id)
        body_face((a[i + 1], a[i + 2], b[j + 1]), side_id)
        body_face((a[i + 2], a[i + 3], b[j + 2], b[j + 1]), side_id)

    for i in range(len(trunk_grid) - 1):
        body_bridge(trunk_grid[i], trunk_grid[i + 1], side_id)

bridge(
    trunk_body[0][-1],
    trunk_body[1][-1],
    SKIN,
    smooth_face=False
)


# -------------------------------------------------------------------------
# Interpolation against the actual polygonal body surface
# -------------------------------------------------------------------------

surface_bins = [{}, {}]

for side_id in range(2):
    for fi in body_face_ranges[side_id]:
        ids = faces[fi]

        if min(anatomy_values[idx][0] for idx in ids) > 230.0:
            continue

        for k in range(1, len(ids) - 1):
            a_id, b_id, c_id = ids[0], ids[k], ids[k + 1]

            a = anatomy_values[a_id]
            b = anatomy_values[b_id]
            c = anatomy_values[c_id]

            ax, ay = a[0], a[1]
            bx, by = b[0], b[1]
            cx, cy = c[0], c[1]

            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)

            if abs(den) < 1.0e-10:
                continue

            tri = (
                ax, ay, bx, by, cx, cy, den,
                verts[a_id][2], verts[b_id][2], verts[c_id][2]
            )

            lo = int(math.floor(min(ax, bx, cx) / 5.0))
            hi = int(math.floor(max(ax, bx, cx) / 5.0))

            for bucket in range(lo, hi + 1):
                surface_bins[side_id].setdefault(bucket, []).append(tri)


def sampled_surface(s, d, side):
    side_id = 0 if side > 0 else 1
    bucket = int(math.floor(s / 5.0))
    result = None

    for tri in surface_bins[side_id].get(bucket, ()):
        ax, ay, bx, by, cx, cy, den, za, zb, zc = tri

        a = ((by - cy) * (s - cx) + (cx - bx) * (d - cy)) / den
        b = ((cy - ay) * (s - cx) + (ax - cx) * (d - cy)) / den
        c = 1.0 - a - b

        if min(a, b, c) >= -0.00001:
            z = a * za + b * zb + c * zc

            if result is None:
                result = z
            elif side > 0:
                result = max(result, z)
            else:
                result = min(result, z)

    if result is not None:
        return result

    return surface(s, d, side)


# -------------------------------------------------------------------------
# Operculum and partly buried cheek plate
# -------------------------------------------------------------------------

def opercular_rise(s, d, side):
    opening = gill_gate(d)
    end_s = gill_edge(d, side)
    origin = 64.1 + 0.013 * (d + 4.0) ** 2
    length = max(6.0, (end_s - origin) * (0.49 + 0.51 * opening))
    t = clamp(1.0 - (end_s - s) / length)

    angular = math.atan2(d + 6.2, max(1.0, s - 63.5))

    ridges = (
        0.46 * sin(angular * 12.8 + 0.43)
        + 0.18 * sin(angular * 23.6 + 0.71)
    )

    emergence = smooth(0.035, 0.43, t)
    crown = sin(PI * t) ** 0.94
    free_edge = smooth(0.84, 1.0, t)

    return (
        -1.57 * (1.0 - emergence)
        + opening * (
            0.24 * emergence
            + 1.64 * crown
            + 0.44 * gauss(t - 0.72, 0.12)
            + ridges * crown
            - 0.42 * gauss(t - 0.92, 0.046)
        )
        + gill_opening(d, side) * free_edge
        - 1.32 * (1.0 - opening)
    )


def build_operculum(side):
    rows = [
        -36.7, -33.1, -29.0, -24.3, -19.6, -15.7,
        -11.9, -8.0, -4.1, 0.1, 4.3, 8.6,
        13.0, 17.4, 21.9, 26.5
    ]

    columns = [0.0, 0.24, 0.48, 0.69, 0.825, 0.916, 0.969, 1.0]
    sheets = [[], []]

    for d0 in rows:
        front, back = [], []

        opening = gill_gate(d0)
        end_s = gill_edge(d0, side)

        origin = 64.1 + 0.013 * (d0 + 4.0) ** 2
        length = max(6.0, (end_s - origin) * (0.49 + 0.51 * opening))

        for t in columns:
            s = end_s - length * (1.0 - t)

            d = d0 + 1.04 * sin(PI * t) * sin((d0 + 8.0) * 0.067)
            d += side * 0.19 * sin(d0 * 0.18 + 2.1 * t) * sin(PI * t)

            base = sampled_surface(s, d, side)
            rise = opercular_rise(s, d, side)

            membrane_edge = smooth(0.82, 1.0, t)
            edge_wave = 0.12 * sin(d * 0.49 + side * 0.6) * membrane_edge
            rise += edge_wave * opening

            thickness = (
                0.179
                + 0.74 * (1.0 - t)
                + 0.24 * sin(PI * t)
                - 0.058 * membrane_edge
            )

            # The margin separates only over the branchial opening.
            thickness += (
                max(0.0, rise + 0.25)
                * (1.0 - smooth(0.65, 0.91, t))
            )

            if side > 0:
                za = base + rise
                zb = za - thickness
            else:
                za = max(0.025, base - rise * smooth(0.0, 4.2, base))
                zb = za + thickness

            features = (s - gill_edge(d, side), 1.0, max(0.0, end_s - s))

            front.append(vertex(s, d, za, features=features))
            back.append(vertex(s, d, zb, features=features, layer_depth=1.0))

        sheets[0].append(front)
        sheets[1].append(back)

    solid_grid(sheets, SKIN)


def build_cheek(side):
    rows = [
        -31.0, -27.0, -22.4, -17.6, -12.1,
        -6.1, 0.0, 6.0, 12.0, 19.5
    ]

    columns = [0.0, 0.29, 0.59, 0.87, 1.0]
    sheets = [[], []]

    for d0 in rows:
        front, back = [], []

        opening = (
            smooth(-30.5, -20.5, d0)
            * (1.0 - smooth(-1.5, 14.5, d0))
        )

        end_s = cheek_edge(d0) + 0.38 * side * sin(d0 * 0.22)
        origin = 49.0 + 0.012 * (d0 + 4.5) ** 2
        length = max(4.8, (end_s - origin) * (0.68 + 0.32 * opening))

        for t in columns:
            s = end_s - length * (1.0 - t)

            d = d0 - 1.37 * sin(PI * t) * cos(d0 * 0.091)
            d += 0.23 * side * sin(t * PI)

            base = sampled_surface(s, d, side)
            emerge = smooth(0.08, 0.56, t)
            crown = sin(PI * t)

            under_plate = max(0.0, opercular_rise(s, d, side))

            rise = (
                -1.39 * (1.0 - emerge)
                + opening * (
                    0.21 * emerge
                    + 1.31 * crown
                    + 0.32 * gauss(t - 0.83, 0.15)
                    + 0.30 * sin(0.25 * d + 0.8) * crown
                    + under_plate * emerge
                    - 0.72 * gauss(s - 67.0, 8.9) * gauss(d + 7.3, 6.0)
                )
                - 1.20 * (1.0 - opening)
            )

            thickness = 0.23 + 0.53 * (1.0 - t)
            thickness += max(0.0, rise + 0.12) * (1.0 - smooth(0.73, 1.0, t))

            if side > 0:
                za = base + rise
                zb = za - thickness
            else:
                za = max(0.032, base - rise * smooth(0.0, 4.5, base))
                zb = za + thickness

            features = (s - gill_edge(d, side), 2.0, max(0.0, end_s - s))

            front.append(vertex(s, d, za, features=features))
            back.append(vertex(s, d, zb, features=features, layer_depth=1.0))

        sheets[0].append(front)
        sheets[1].append(back)

    solid_grid(sheets, SKIN)


for side in (1, -1):
    build_operculum(side)
    build_cheek(side)


# -------------------------------------------------------------------------
# Slim maxillary bones
# -------------------------------------------------------------------------

def build_maxilla(side):
    sheets = [[], []]

    longitudinal = [
        3.8, 6.5, 10.6, 15.4, 20.6,
        25.7, 30.0, 33.5, 36.0, 38.0
    ]

    transverse = [0.0, 0.22, 0.50, 0.79, 1.0]

    for s0 in longitudinal:
        front, back = [], []

        u = (s0 - longitudinal[0]) / (longitudinal[-1] - longitudinal[0])
        taper = sin(PI * u) ** 0.58

        width = 0.51 + 1.61 * taper + 0.83 * gauss(u - 0.78, 0.17)
        centre = mouth(s0) + 3.63 + 0.55 * u + 0.15 * side * sin(PI * u)

        for t in transverse:
            s = s0 + (t - 0.5) * 0.57 * u
            d = centre + (t - 0.5) * width

            base = sampled_surface(s, d, side)

            rise = (
                -0.64 * (1.0 - taper)
                + taper * (
                    0.045
                    + 0.74 * sin(PI * t)
                    + 0.40 * gauss(u - 0.79, 0.17)
                )
                - 0.48 * abs(t - 0.5)
            )

            thickness = 0.32 + 0.47 * taper
            thickness += 0.34 * sin(PI * t) * taper

            if side > 0:
                za = base + rise
                zb = za - thickness
            else:
                za = max(0.032, base - rise * smooth(0.0, 3.0, base))
                zb = za + thickness

            features = (s - gill_edge(d, side), 3.0, width * min(t, 1.0 - t))

            front.append(vertex(s, d, za, features=features))
            back.append(vertex(s, d, zb, features=features, layer_depth=1.0))

        sheets[0].append(front)
        sheets[1].append(back)

    solid_grid(sheets, SKIN)


for side in (1, -1):
    build_maxilla(side)


# -------------------------------------------------------------------------
# Recessed corneal domes and asymmetric orbital skin
# -------------------------------------------------------------------------

def build_eye(side):
    segments = 28

    center_surface = surface(EYE_S, EYE_D, side, False)

    slope_s = (
        surface(EYE_S + 2.5, EYE_D, side, False)
        - surface(EYE_S - 2.5, EYE_D, side, False)
    ) / 5.0

    slope_d = (
        surface(EYE_S, EYE_D + 2.5, side, False)
        - surface(EYE_S, EYE_D - 2.5, side, False)
    ) / 5.0

    def dome(s, d, r):
        tangent = (
            center_surface
            + slope_s * (s - EYE_S)
            + slope_d * (d - EYE_D)
        )

        sag = 1.18 - 0.0285 * r * r - 0.000033 * r ** 4
        z = tangent + side * sag

        if side < 0:
            z = max(0.32, z)

        return z

    center_idx = vertex(
        EYE_S, EYE_D, dome(EYE_S, EYE_D, 0.0),
        eye=(0.0, 0.0, 0.0),
        features=(0.0, 4.0, 0.0)
    )

    rings = [[] for _ in range(8)]

    for j in range(segments):
        angle = TAU * j / segments
        ca = cos(angle)
        sa = sin(angle)

        upper = max(0.0, sa)
        lower = max(0.0, -sa)

        hood = upper ** 1.72
        droop = 3.63 * hood * (1.0 + 0.15 * ca)

        visible_r = (
            9.36
            - droop
            - 0.37 * lower ** 2
            + 0.19 * sin(3.0 * angle + side * 0.39)
            + 0.11 * cos(5.0 * angle + 0.61)
        )

        visible_r = max(5.40, visible_r)

        profile = [
            2.83,
            0.79 * visible_r,
            visible_r,
            visible_r - 0.08 - 0.39 * hood,
            visible_r + 0.39 + 0.25 * hood,
            visible_r + 1.24 + 0.86 * hood,
            visible_r + 2.32 + 1.67 * hood,
            visible_r + 3.84 + 2.52 * hood
        ]

        for k, radius in enumerate(profile):
            ex = radius * ca
            ey = radius * sa

            s = EYE_S + ex / 0.985
            d = EYE_D + ey / 1.055

            spherical = dome(s, d, radius)
            underlying = sampled_surface(s, d, side)

            if k <= 2:
                z = spherical
                rim = 0.0

            elif k == 3:
                z = spherical + side * (0.19 + 0.43 * hood)
                rim = 0.08

            elif k == 4:
                z = spherical + side * (0.46 + 0.84 * hood)
                rim = 0.49

            elif k == 5:
                crown = spherical + side * (0.49 + 1.02 * hood)
                z = lerp(crown, underlying + side * (0.28 + 0.63 * hood), 0.38)
                rim = 1.32

            elif k == 6:
                crown = spherical + side * (0.27 + 0.62 * hood)
                z = lerp(crown, underlying + side * (0.12 + 0.22 * hood), 0.82)
                rim = 2.57

            else:
                z = underlying - side * (0.84 + 0.17 * lower)
                rim = 4.2

            if side < 0:
                z = max(0.045, z)

            rings[k].append(
                vertex(
                    s, d, z,
                    features=(s - operculum(d), 4.0, rim),
                    eye=(ex, ey, radius)
                )
            )

    for j in range(segments):
        face((center_idx, rings[0][j], rings[0][(j + 1) % segments]), EYE)

    for k in range(1, len(rings)):
        bridge(
            rings[k - 1], rings[k],
            EYE if k <= 2 else SKIN,
            closed=True
        )

    rear_z = center_surface - side * 7.6

    rear = vertex(
        EYE_S, EYE_D, rear_z,
        features=(0.0, 4.0, 5.0),
        eye=(0.0, 0.0, 12.0)
    )

    for j in range(segments):
        face((rings[-1][(j + 1) % segments], rings[-1][j], rear), SKIN)


for side in (1, -1):
    build_eye(side)


# -------------------------------------------------------------------------
# Closed, flexible fin membranes with uneven ray lengths
# -------------------------------------------------------------------------

def paired_curves(points):
    return (
        curve([(u, s) for u, s, d in points]),
        curve([(u, d) for u, s, d in points])
    )


def build_fin_sheet(count, v_steps, evaluator, cuts):
    spacing = [0.0]

    for i in range(1, count):
        spacing.append(spacing[-1] + rng.uniform(0.73, 1.28))

    spacing = [x / spacing[-1] for x in spacing]

    ray_roll = [rng.uniform(-0.43, 0.43) for _ in range(count)]
    ray_reach = [rng.uniform(0.945, 1.0) for _ in range(count)]

    grid = [[], []]
    outer = [[], []]

    for i, u in enumerate(spacing):
        top, bottom = [], []

        for v in v_steps:
            reach = v * ray_reach[i]
            a, b = evaluator(u, float(i), reach, v, ray_roll[i])

            top.append(a)
            bottom.append(b)

        grid[0].append(top)
        grid[1].append(bottom)

    for i in range(count - 1):
        if i in cuts:
            fractions = (0.36, 0.58)
            reaches = (
                max(v_steps[-2] + 0.025, cuts[i]),
                rng.uniform(0.945, 0.990)
            )
        else:
            fractions = (rng.uniform(0.35, 0.66),)

            if rng.random() < 0.38:
                depth = rng.uniform(0.015, 0.043)
            else:
                depth = rng.uniform(0.002, 0.016)

            reaches = (
                lerp(ray_reach[i], ray_reach[i + 1], fractions[0]) - depth,
            )

        pair_a, pair_b = [], []

        for f, reach in zip(fractions, reaches):
            u = lerp(spacing[i], spacing[i + 1], f)
            roll = lerp(ray_roll[i], ray_roll[i + 1], f)
            roll += rng.uniform(-0.052, 0.052)

            a, b = evaluator(u, i + f, reach, 1.0, roll)

            pair_a.append(a)
            pair_b.append(b)

        outer[0].append(pair_a)
        outer[1].append(pair_b)

    for layer in range(2):
        rows = grid[layer]

        for i in range(count - 1):
            for j in range(len(v_steps) - 2):
                f = (
                    rows[i][j], rows[i][j + 1],
                    rows[i + 1][j + 1], rows[i + 1][j]
                )
                face(f if layer == 0 else f[::-1], SKIN)

            a = rows[i][-2]
            b = rows[i + 1][-2]
            c = rows[i + 1][-1]
            d = rows[i][-1]
            extra = outer[layer][i]

            if len(extra) == 2:
                m, n = extra
                patches = (
                    (a, d, m),
                    (a, m, b),
                    (b, m, n),
                    (b, n, c)
                )
            else:
                m = extra[0]
                patches = (
                    (a, d, m),
                    (a, m, b),
                    (b, m, c)
                )

            for f in patches:
                face(f if layer == 0 else f[::-1], SKIN)

    boundaries = [[], []]

    for layer in range(2):
        rows = grid[layer]
        boundary = [rows[i][0] for i in range(count)]
        boundary.extend(rows[-1][1:])

        for i in range(count - 2, -1, -1):
            boundary.extend(reversed(outer[layer][i]))
            boundary.append(rows[i][-1])

        boundary.extend(reversed(rows[0][1:-1]))
        boundaries[layer] = boundary

    bridge(
        boundaries[0], boundaries[1], SKIN,
        closed=True, smooth_face=False
    )


def median_fin(sign, start, end, outline, count, phase, cuts):
    end_s, end_d = paired_curves(outline)
    v_steps = [0.0, 0.143, 0.345, 0.552, 0.714, 1.0]

    def sample(u, ray_id, v, web_v, ripple):
        s0 = lerp(start, end, u)
        s1 = end_s(u)
        d1 = end_d(u)

        lead = (1.0 - u) ** 4.2
        trailing = u ** 4.4
        bow = sin(PI * v)

        skew = 0.79 * sin(PI * u) * sin(phase + 3.3 * u)

        s = lerp(s0, s1, v)
        s -= (2.57 * lead + 0.39) * bow
        s += (1.19 * trailing + skew) * bow
        s += 0.41 * sin(4.5 * PI * u + phase) * v ** 2

        outline_here = D(s) if sign > 0 else V(s)
        outline_tip = D(s1) if sign > 0 else V(s1)

        extension = d1 - outline_tip
        offset = lerp(-6.65, extension, v)

        offset += (1.22 * lead + 0.32 - 0.42 * trailing) * bow
        offset += 0.76 * sin(3.1 * PI * u + phase) * v ** 1.7
        offset += 0.31 * sin(7.4 * PI * u + phase) * v ** 2.0

        d = sign * (outline_here + offset)
        shallow = 1.0 - smooth(0.5, 13.0, extension)

        tip_z = (
            0.25
            + 0.59 * (0.5 + 0.5 * cos(PI * u + phase))
            + 0.24 * sin(3.1 * PI * u + phase)
            + 0.34 * (0.5 + 0.5 * sin(6.7 * PI * u - phase))
        )

        tip_z += 1.17 * gauss(u - 0.12, 0.13)
        tip_z = lerp(tip_z, H(s1) * 0.82, shallow)

        root_z = H(s0) + 2.86 + 0.45 * sin(phase + 4.2 * u)
        fall = smooth(0.0, 1.0, v ** (0.71 + 0.07 * sin(phase + 3.2 * u)))

        z = lerp(root_z, tip_z, fall)

        z += (
            0.41 * bow
            + (1.47 * sin(2.7 * PI * u + phase)
               + 0.85 * sin(5.31 * PI * u + phase)) * bow
            + ripple * v
            + 0.41 * sin(6.15 * PI * u + 0.69) * v ** 1.6
        )

        ray_ridge = 0.5 + 0.5 * cos(TAU * ray_id)
        ray_weight = 0.83 + 0.17 * sin(ray_id * 3.71 + phase)

        z += 0.095 * ray_ridge * ray_weight * smooth(0.14, 0.79, v)

        half = (
            0.054
            + 2.01 * (1.0 - v) ** 2.56
            + 0.32 * lead * (1.0 - v)
            + 0.037 * ray_ridge * ray_weight
        )

        offset_d = sign * half * (0.56 + 0.24 * bow)
        offset_z = half * (0.88 + 0.10 * v)
        z = max(offset_z + 0.014, z)

        ray = ray_id + 0.079 * sin(ray_id * 4.12 + phase)

        web = (
            ray, web_v,
            max(0.0, min(ray_id, count - 1 - ray_id))
        )

        tissue = (smooth(0.095, 0.55, v), 0.0, 0.0)

        return (
            vertex(s, d + offset_d, z + offset_z, web=web, tissue=tissue),
            vertex(s, d - offset_d, z - offset_z, web=web, tissue=tissue)
        )

    build_fin_sheet(count, v_steps, sample, cuts)


# Three rounded, separately folded dorsal fins.
median_fin(
    1, 131.0, 192.0,
    [
        (0.00, 150.4, 65.3),
        (0.10, 157.9, 71.8),
        (0.24, 167.2, 76.5),
        (0.36, 175.3, 76.1),
        (0.49, 183.9, 72.4),
        (0.63, 192.6, 65.8),
        (0.76, 199.1, 58.9),
        (0.88, 203.1, 52.5),
        (0.95, 204.0, 48.5),
        (1.00, 203.8, 45.2)
    ],
    16, 0.53,
    {3: 0.871, 8: 0.780, 12: 0.899}
)

median_fin(
    1, 209.0, 286.0,
    [
        (0.00, 225.1, 56.2),
        (0.12, 233.3, 61.0),
        (0.26, 244.7, 63.8),
        (0.39, 256.1, 62.6),
        (0.55, 269.8, 57.7),
        (0.70, 282.6, 50.7),
        (0.83, 292.6, 43.1),
        (0.93, 298.5, 36.5),
        (1.00, 299.7, 30.6)
    ],
    19, 1.58,
    {2: 0.918, 7: 0.832, 14: 0.782}
)

median_fin(
    1, 305.0, 376.0,
    [
        (0.00, 321.2, 39.9),
        (0.13, 330.8, 44.8),
        (0.28, 341.8, 46.3),
        (0.43, 353.2, 43.8),
        (0.58, 365.3, 38.8),
        (0.74, 377.8, 31.8),
        (0.87, 385.6, 24.9),
        (0.95, 389.1, 20.2),
        (1.00, 390.1, 16.7)
    ],
    17, 2.50,
    {4: 0.810, 10: 0.865, 13: 0.898}
)

# Two anal fins.
median_fin(
    -1, 201.0, 283.0,
    [
        (0.00, 216.5, 56.4),
        (0.13, 226.4, 61.1),
        (0.27, 238.3, 62.8),
        (0.44, 252.6, 59.4),
        (0.61, 267.3, 52.7),
        (0.76, 281.7, 45.2),
        (0.89, 292.3, 37.9),
        (0.96, 296.4, 33.1),
        (1.00, 296.6, 30.0)
    ],
    17, 2.95,
    {3: 0.883, 8: 0.807, 12: 0.873}
)

median_fin(
    -1, 302.5, 374.0,
    [
        (0.00, 318.0, 37.5),
        (0.13, 328.2, 42.2),
        (0.29, 340.0, 43.6),
        (0.45, 352.5, 40.7),
        (0.62, 365.9, 35.2),
        (0.78, 378.7, 27.7),
        (0.91, 386.4, 20.7),
        (1.00, 388.1, 15.7)
    ],
    16, 0.24,
    {2: 0.878, 6: 0.797, 11: 0.888}
)


# -------------------------------------------------------------------------
# Pectoral fins draped against the body
# -------------------------------------------------------------------------

pectoral_s, pectoral_d = paired_curves([
    (0.00, 177.0, 6.2),
    (0.09, 190.2, 4.6),
    (0.19, 197.6, 1.8),
    (0.29, 200.1, -2.0),
    (0.40, 196.3, -6.7),
    (0.53, 186.2, -12.0),
    (0.67, 173.5, -16.6),
    (0.81, 160.8, -20.1),
    (0.92, 150.2, -21.7),
    (1.00, 141.7, -21.1)
])


def build_pectoral(side):
    count = 16
    v_steps = [0.0, 0.090, 0.230, 0.435, 0.652, 0.813, 1.0]

    cuts = (
        {3: 0.935, 7: 0.884, 11: 0.926}
        if side > 0 else
        {2: 0.917, 8: 0.940, 12: 0.905}
    )

    def sample(u, ray_id, v, web_v, ripple):
        d0 = lerp(4.2, -14.1, u)
        s0 = gill_edge(d0, side) - 4.05 + 1.12 * sin(PI * u)

        s1 = pectoral_s(u)
        d1 = pectoral_d(u)

        if side < 0:
            s1 -= 6.3 + 1.8 * u
            d1 -= 4.6 + 1.9 * u
        else:
            d1 -= 1.39 * sin(PI * u)

        bow = sin(PI * v)
        fold = 0.62 * sin(3.8 * PI * u + 0.25) + ripple

        s = lerp(s0, s1, v) + 1.42 * bow
        d = lerp(d0, d1, v)
        d += (1.67 - 1.52 * u) * bow
        d += 0.54 * sin(4.6 * PI * u + side) * v ** 1.75

        base = sampled_surface(s, d, side)

        ray_ridge = 0.5 + 0.5 * cos(TAU * ray_id)
        ray_weight = 0.84 + 0.16 * cos(ray_id * 3.04 + side)

        half = (
            0.053
            + 1.79 * (1.0 - v) ** 2.43
            + 0.03 * ray_ridge * ray_weight
        )

        camber = bow ** 0.91
        emerge = smooth(0.022, 0.242, v)

        if side > 0:
            lift = (
                -3.04 * (1.0 - emerge)
                + 0.32 * emerge
                + (0.87 + 0.84 * fold) * camber
                + 0.13 * v
                + 0.25 * sin(5.73 * PI * u + 0.25) * v
                + 0.10 * ray_ridge * emerge
            )

            z = base + lift

        else:
            z = max(
                half + 0.014,
                base - 0.62 - 0.20 * camber + 0.075 * ripple
            )

            z += 1.16 * (1.0 - smooth(0.0, 0.18, v))

        z = max(half + 0.014, z)

        ray = ray_id + 0.081 * sin(ray_id * 5.1 + side)
        web = (ray, web_v, max(0.0, min(ray_id, count - 1 - ray_id)))
        tissue = (smooth(0.080, 0.48, v), 0.0, 1.0)

        return (
            vertex(s, d, z + half, web=web, tissue=tissue),
            vertex(s, d, z - half, web=web, tissue=tissue)
        )

    build_fin_sheet(count, v_steps, sample, cuts)


for side in (1, -1):
    build_pectoral(side)


# -------------------------------------------------------------------------
# Slender pelvic fins lying against the throat
# -------------------------------------------------------------------------

pelvic_length = curve([
    (0.0, 45.5), (0.14, 49.4), (0.30, 45.2),
    (0.52, 37.2), (0.77, 29.6), (1.0, 22.9)
])


def build_pelvic(side):
    count = 8
    v_steps = [0.0, 0.145, 0.345, 0.575, 0.797, 1.0]
    cuts = {3: 0.91} if side > 0 else {4: 0.926}

    def sample(u, ray_id, v, web_v, ripple):
        s0 = 93.6 + 8.3 * u
        s1 = s0 + pelvic_length(u) - (2.7 if side < 0 else 0.0)

        s = lerp(s0, s1, v)
        middle = 0.5 * (D(s) - V(s))
        radius = 0.5 * (D(s) + V(s))

        initial_angle = 0.56 + 0.235 * u
        final_angle = 0.326 + 0.236 * u

        if side < 0:
            final_angle -= 0.055

        angle = lerp(initial_angle, final_angle, v ** 0.89)
        angle += 0.048 * sin(PI * v) * sin(3.7 * u + side)

        base_d = middle - radius * cos(angle)
        emerge = smooth(0.0, 0.29, v)

        d = base_d + 0.63 * (1.0 - emerge)
        d -= (0.26 + 0.12 * (1.0 - u)) * emerge
        d += 0.30 * sin(PI * v) * sin(5.4 * u + side)

        follow = sampled_surface(s, d, side)

        ray_ridge = 0.5 + 0.5 * cos(TAU * ray_id)
        half = 0.052 + 0.89 * (1.0 - v) ** 2.07 + 0.023 * ray_ridge

        pleat = (
            0.23 * cos(3.0 * PI * u) + ripple * 0.24
        ) * sin(PI * v)

        if side > 0:
            z = follow + 0.38 * emerge + pleat
            z -= 1.53 * (1.0 - emerge)
            z -= 0.16 * v ** 2
        else:
            z = follow - 0.26 * emerge - 0.13 * sin(PI * v)
            z += 0.84 * (1.0 - emerge)

        z = max(half + 0.012, z)

        ray = ray_id + 0.059 * sin(ray_id * 3.46 + side)
        web = (ray, web_v, max(0.0, min(ray_id, count - 1 - ray_id)))
        tissue = (smooth(0.052, 0.39, v), 1.0, 1.0)

        return (
            vertex(s, d, z + half, web=web, tissue=tissue),
            vertex(s, d, z - half, web=web, tissue=tissue)
        )

    build_fin_sheet(count, v_steps, sample, cuts)


for side in (1, -1):
    build_pelvic(side)


# -------------------------------------------------------------------------
# Single soft chin barbel with an embedded fleshy root
# -------------------------------------------------------------------------

chin_row = 3
chin_idx = head_body[0][0][chin_row]

chin_s, chin_d, unused_depth = anatomy_values[chin_idx]
chin_z = verts[chin_idx][2]

barbel_profile = [
    ( 1.47,  0.83,  0.03, 1.34),
    ( 0.49,  0.22,  0.01, 1.23),
    (-0.46, -0.57, -0.12, 1.06),
    (-1.19, -1.83, -0.34, 0.88),
    (-1.66, -3.43, -0.71, 0.72),
    (-1.78, -5.15, -1.16, 0.58),
    (-1.50, -6.91, -1.72, 0.46),
    (-0.87, -8.57, -2.40, 0.35),
    ( 0.04, -10.04, -3.16, 0.255),
    ( 1.20, -11.24, -3.88, 0.168),
    ( 2.50, -12.05, -4.51, 0.081)
]

barbel_points = [
    Vector((chin_s + x, chin_d + y, chin_z + z))
    for x, y, z, radius in barbel_profile
]

barbel_segments = 8
barbel_rings = []
normal = Vector((0.0, 0.0, 1.0))

for i, item in enumerate(barbel_profile):
    center = barbel_points[i]
    radius = item[3]

    tangent = (
        barbel_points[min(i + 1, len(barbel_points) - 1)]
        - barbel_points[max(i - 1, 0)]
    ).normalized()

    normal = (normal - tangent * normal.dot(tangent)).normalized()
    binormal = tangent.cross(normal).normalized()

    ring = []
    t = i / (len(barbel_profile) - 1)

    for j in range(barbel_segments):
        angle = TAU * j / barbel_segments

        offset = radius * (
            normal * cos(angle)
            + binormal * sin(angle) * (0.91 + 0.06 * t)
        )

        p = center + offset
        ring.append(vertex(p.x, p.y, p.z, features=(t, 0.0, 0.0)))

    if barbel_rings:
        bridge(barbel_rings[-1], ring, BARBEL, closed=True)

    barbel_rings.append(ring)

root = barbel_points[0] + (barbel_points[0] - barbel_points[1]).normalized() * 0.47
tip = barbel_points[-1] + (barbel_points[-1] - barbel_points[-2]).normalized() * 0.39

start_barbel = vertex(root.x, root.y, root.z, features=(0.0, 0.0, 0.0))
end_barbel = vertex(tip.x, tip.y, tip.z, features=(1.0, 0.0, 0.0))

for j in range(barbel_segments):
    k = (j + 1) % barbel_segments

    face((start_barbel, barbel_rings[0][k], barbel_rings[0][j]), BARBEL)
    face((end_barbel, barbel_rings[-1][j], barbel_rings[-1][k]), BARBEL)

barbel_length = sum(
    (barbel_points[i + 1] - barbel_points[i]).length
    for i in range(len(barbel_points) - 1)
)

assert barbel_length + 0.39 < 19.0


# -------------------------------------------------------------------------
# Consistent outward winding for every closed component
# -------------------------------------------------------------------------

edge_users = {}

for fi, f in enumerate(faces):
    for j, a in enumerate(f):
        b = f[(j + 1) % len(f)]
        key = (min(a, b), max(a, b))
        edge_users.setdefault(key, []).append((fi, a < b))

adjacency = [[] for _ in faces]

for key, users in edge_users.items():
    assert len(users) == 2, "PackingCod contains an open or nonmanifold edge"

    (fa, da), (fb, db) = users
    relative = da == db

    adjacency[fa].append((fb, relative))
    adjacency[fb].append((fa, relative))

flips = [None] * len(faces)
components = []

for first in range(len(faces)):
    if flips[first] is not None:
        continue

    flips[first] = False
    stack = [first]
    component = []

    while stack:
        current = stack.pop()
        component.append(current)

        for other, relative in adjacency[current]:
            expected = flips[current] ^ relative

            if flips[other] is None:
                flips[other] = expected
                stack.append(other)
            else:
                assert flips[other] == expected, "Inconsistent surface winding"

    components.append(component)

for i, flip in enumerate(flips):
    if flip:
        faces[i] = faces[i][::-1]

for component in components:
    origin = Vector(verts[faces[component[0]][0]])
    volume = 0.0

    for fi in component:
        f = faces[fi]
        a = Vector(verts[f[0]]) - origin

        for j in range(1, len(f) - 1):
            b = Vector(verts[f[j]]) - origin
            c = Vector(verts[f[j + 1]]) - origin
            volume += a.dot(b.cross(c))

    assert abs(volume) > 1.0e-7, "PackingCod contains a zero-volume component"

    if volume < 0.0:
        for fi in component:
            faces[fi] = faces[fi][::-1]


# -------------------------------------------------------------------------
# True metre dimensions, ground contact and final joined mesh
# -------------------------------------------------------------------------

min_x = min(p[0] for p in verts)
max_x = max(p[0] for p in verts)
min_y = min(p[1] for p in verts)
max_y = max(p[1] for p in verts)
min_z = min(p[2] for p in verts)

center_x = 0.5 * (min_x + max_x)
center_y = 0.5 * (min_y + max_y)

assert abs(max_y - min_y - 480.0) < 0.0001, "Incorrect fish length"

triangle_count = sum(len(f) - 2 for f in faces)
assert triangle_count <= 14000, "PackingCod exceeds triangle budget"

world_vertices = [
    (
        (x - center_x) * 0.001,
        (y - center_y) * 0.001,
        (z - min_z) * 0.001
    )
    for x, y, z in verts
]

mesh = bpy.data.meshes.new("PackingCod")
mesh.from_pydata(world_vertices, [], faces)

for material in materials:
    mesh.materials.append(material)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = material_ids[i]
    polygon.use_smooth = smooth_flags[i]

for name, values in (
    ("Anatomy", anatomy_values),
    ("SkinField", skin_values),
    ("Features", feature_values),
    ("Web", web_values),
    ("Tissue", tissue_values),
    ("Dermis", dermis_values),
    ("MouthTissue", mouth_values),
    ("EyeField", eye_values)
):
    assert len(values) == len(world_vertices)

    attribute = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )

    attribute.data.foreach_set(
        "vector",
        [component for triplet in values for component in triplet]
    )

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 14000
assert len(mesh.vertices) == len(anatomy_values)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges)
assert all(edge.is_contiguous for edge in bm.edges)

bm.free()

fish = bpy.data.objects.new("PackingCod", mesh)
bpy.context.scene.collection.objects.link(fish)

fish.location = (0.0, 0.0, 0.0)
fish.rotation_euler = (0.0, 0.0, 0.0)
fish.scale = (1.0, 1.0, 1.0)
