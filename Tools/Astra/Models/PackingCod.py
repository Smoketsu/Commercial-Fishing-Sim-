import bpy
import bmesh
import mathutils
import math
import random

random.seed(481973)
rng = random.Random(481973)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
exp = math.exp
sqrt = math.sqrt
Vector = mathutils.Vector

# PackingCod
# Anatomical dimensions are in millimetres until final mesh construction.
# s increases toward the tail.
# d increases from the ventral margin toward the dorsal margin.

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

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
# Resting body profile
# -------------------------------------------------------------------------

body_table = [
    (0,    7.0, 18.8,  0.0, 24.4),
    (2,   11.1, 22.2, 10.3, 24.5),
    (5,   15.0, 25.6, 15.0, 24.6),
    (12,  20.0, 30.3, 20.0, 24.9),
    (23,  25.4, 34.6, 24.1, 25.5),
    (36,  30.4, 37.0, 27.3, 26.7),
    (51,  34.5, 39.0, 30.2, 28.5),
    (68,  38.0, 41.0, 32.1, 30.1),
    (87,  40.8, 43.1, 34.0, 31.9),
    (107, 43.7, 45.3, 35.5, 33.6),
    (132, 46.7, 48.0, 36.8, 34.7),
    (157, 47.8, 50.4, 37.2, 35.0),
    (179, 47.0, 50.5, 36.4, 34.1),
    (202, 45.1, 48.1, 34.6, 32.4),
    (226, 42.0, 43.6, 32.0, 30.1),
    (250, 38.2, 38.6, 28.6, 27.0),
    (279, 33.4, 32.9, 24.7, 23.4),
    (307, 29.0, 28.0, 21.0, 20.0),
    (334, 24.6, 23.0, 17.6, 16.8),
    (357, 20.6, 19.0, 14.7, 14.0),
    (381, 16.6, 15.5, 12.0, 11.5),
    (397, 14.8, 14.0, 10.0,  9.6),
    (404, 14.4, 13.7,  8.9,  8.7),
    (410, 14.5, 13.8,  7.5,  7.7),
    (416, 15.5, 14.9,  5.8,  6.7),
    (422, 18.0, 17.2,  4.0,  5.8),
    (429, 22.0, 21.2,  2.4,  4.8),
    (438, 27.8, 26.8,  1.35, 3.8),
    (449, 34.8, 33.4,  0.69, 2.9),
    (459, 39.9, 38.4,  0.40, 2.2),
    (467, 42.3, 40.6,  0.27, 1.8),
    (474, 42.4, 40.7,  0.21, 1.55),
    (478, 42.5, 40.8,  0.16, 1.45),
    (480, 42.5, 40.8,  0.0,  1.40)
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
    (0, -5.8), (5, -6.35), (12, -7.15),
    (20, -8.12), (28, -8.98), (34, -9.32),
    (38.5, -9.36), (44, -9.18), (55, -8.76),
    (72, -7.25), (95, -3.0), (117, 0.0), (480, 0.0)
])

lateral = curve([
    (0, 10.2), (60, 12.0), (90, 14.0), (112, 16.4),
    (134, 19.2), (153, 20.0), (171, 18.6), (190, 15.4),
    (214, 10.0), (237, 6.3), (263, 4.1), (290, 3.1),
    (330, 2.5), (370, 1.9), (404, 1.3),
    (434, 0.7), (480, 0.0)
])

operculum = curve([
    (-42, 78.0), (-38, 88.5), (-33, 100.8),
    (-27, 112.1), (-20, 120.5), (-13, 125.0),
    (-7, 126.3), (0, 128.9), (8, 127.1),
    (16, 123.6), (23, 116.7), (30, 105.8),
    (36, 94.1), (41, 85.0)
])

# The anterior cheek plate has an angular lower return and a buried crown.
cheek_edge = curve([
    (-37, 53.0), (-32, 59.2), (-28, 67.7),
    (-24, 78.5), (-20, 86.7), (-15, 91.6),
    (-9, 93.4), (-3, 94.2), (4, 93.3),
    (11, 90.7), (18, 84.1), (25, 75.2), (33, 65.0)
])

EYE_S = 48.6
EYE_D = 15.9

def eye_radius(s, d):
    return math.hypot((s - EYE_S) * 0.984, (d - EYE_D) * 1.038)

def radial(s, d):
    middle = 0.5 * (D(s) - V(s))
    radius = 0.5 * (D(s) + V(s))
    return clamp((d - middle) / max(radius, 0.001), -1.0, 1.0)

def bare_breadth(s, d):
    u = radial(s, d)
    shape = max(0.0, 1.0 - u * u)
    power = 0.474 + 0.071 * smooth(220.0, 407.0, s)

    cheek = 0.036 * gauss(s - 77.0, 30.0) * gauss(d + 6.0, 19.0)
    loin = 0.025 * gauss(s - 170.0, 68.0) * gauss(u - 0.38, 0.33)

    return W(s) * shape ** power * (
        1.0 + 0.072 * u - 0.043 * u * u + cheek + loin
    )

def breadth(s, d, side=1, socket=True):
    w = bare_breadth(s, d)

    if w < 0.000001:
        return 0.0

    u = radial(s, d)
    gate = smooth(0.0, 5.0, w) * (1.0 - abs(u) ** 8)
    relief = 0.0

    if s < 88.0:
        m = d - mouth(s)
        jaw = smooth(0.0, 4.8, s) * (1.0 - smooth(33.0, 39.2, s))

        relief += jaw * (
            -0.73 * gauss(m, 0.48)
            + 0.72 * gauss(m - 0.82, 0.69)
            + 0.38 * gauss(m + 0.98, 0.81)
            + 0.89 * gauss(m + 5.1, 2.6)
            - 0.59 * gauss(m + 9.8, 2.55)
        )

        # The lower jaw sits slightly inside the maxillary margin.
        relief -= (
            0.93 * smooth(0.8, 5.0, -m)
            * (1.0 - smooth(19.0, 42.0, s))
        )

        relief -= 1.93 * gauss(s - 31.2, 8.3) * gauss(d - 7.9, 6.2)
        relief += 1.09 * gauss(s - 29.5, 12.2) * gauss(d - 15.4, 3.7)
        relief += 0.77 * gauss(s - 25.0, 11.2) * gauss(d - 0.5, 3.3)

        for ns, nd, rx, ry in (
            (25.15, 6.15, 1.65, 1.19),
            (30.15, 7.92, 1.35, 1.30)
        ):
            r = math.hypot((s - ns) / rx, (d - nd) / ry)
            relief += 0.36 * gauss(r - 1.16, 0.43)
            relief -= 1.45 * gauss(r, 0.75)

        if socket:
            r = eye_radius(s, d)
            relief -= 2.48 * (1.0 - smooth(7.4, 10.65, r))
            relief += 0.54 * gauss(r - 11.55, 1.77)

        relief += 1.16 * gauss(s - 54.0, 14.0) * gauss(d - 2.4, 3.6)
        relief -= 0.92 * gauss(s - 45.4, 7.2) * gauss(d + 6.8, 4.4)
        relief += 1.38 * gauss(s - 56.5, 8.1) * gauss(d + 12.3, 5.9)
        relief -= 0.73 * gauss(s - 65.0, 6.8) * gauss(d + 19.0, 5.1)

    if 43.0 < s < 145.0:
        g = s - operculum(d)
        c = s - cheek_edge(d)

        relief -= (
            0.83 * gauss(g - 0.36, 2.65)
            * smooth(-40.0, -28.0, d)
            * (1.0 - smooth(28.0, 39.0, d))
        )

        relief += 1.10 * gauss(s - 74.5, 16.9) * gauss(d + 9.0, 15.8)
        relief -= 0.38 * gauss(c - 0.25, 3.25) * gauss(d + 9.0, 17.0)
        relief += 1.03 * gauss(s - 82.0, 20.0) * gauss(d - 15.1, 5.8)
        relief -= 0.78 * gauss(s - 83.0, 19.0) * gauss(d - 6.5, 4.9)

    if 90.0 < s < 420.0:
        line_gate = smooth(95, 128, s) * (1.0 - smooth(403, 426, s))
        relief += 0.17 * gauss(d - lateral(s), 1.48) * line_gate

        muscle_gate = smooth(100, 148, s) * (1.0 - smooth(355, 415, s))
        phase = 0.264 * s + 1.31 * abs(u) + 0.17 * sin(s * 0.043)
        relief += 0.27 * sin(phase) * muscle_gate * gauss(u - 0.03, 0.81)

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
    orbit = 1.22 * (1.0 - smooth(11.0, 17.5, eye_radius(s, d)))

    fin = (
        1.32 * smooth(98, 122, s) * (1.0 - smooth(178, 210, s))
        * smooth(-35, -19, d) * (1.0 - smooth(7, 19, d))
    )

    cheek = (
        1.16 * smooth(65, 87, s) * (1.0 - smooth(122, 138, s))
        * smooth(-37, -29, d) * (1.0 - smooth(25, 35, d))
    )

    return max(orbit, fin, cheek)

def surface(s, d, side, socket=True):
    w = breadth(s, d, side, socket)
    if side > 0:
        return H(s) + w
    return max(lower_clearance(s, d), H(s) - w)

def form_field(s, d, seam=None):
    tone = d / max(0.001, D(s) if d > 0.0 else V(s))
    if seam is None:
        seam = d - mouth(s)
    return (tone, d - lateral(s), seam)


# -------------------------------------------------------------------------
# Single-Principled procedural surface construction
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
        n.location = ((k % 19) * 224 - 3800, -(k // 19) * 264)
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

    def split(self, vector):
        n = self.node('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], vector)
        return tuple(n.outputs[i] for i in range(3))

    def combine(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)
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
        self.bsdf.location = (950, 340)
        self.output.location = (1270, 340)


def ray_fields(a, p, ray, v):
    grain = a.noise(p, 0.92, 2.8, 0.62)
    wandering = a.noise(p, 0.086, 3.2, 0.62, 0.25)

    stream = a.combine(ray, a.mul(v, 1.9), 0.73)
    individual = a.noise(stream, 0.67, 2.3, 0.57)
    intensity = a.ramp(individual, 0.19, 0.77, 0.43, 1.0)

    phase = a.add(ray, a.mad(wandering, 0.28, -0.14))
    phase = a.add(phase, a.mad(grain, 0.055, -0.0275))

    branch_start = a.mad(individual, 0.39, 0.19)
    fork = a.ramp(a.sub(v, branch_start), -0.055, 0.36)
    spacing = a.mul(fork, a.mad(wandering, 0.19, 0.11))

    left = a.math('COSINE', a.mul(a.add(phase, spacing), TAU))
    right = a.math('COSINE', a.mul(a.sub(phase, spacing), TAU))
    left = a.ramp(left, 0.80, 0.999)
    right = a.ramp(right, 0.85, 0.999)

    rays = a.maximum(left, a.mul(right, 0.88))
    broad = a.ramp(a.math('COSINE', a.mul(phase, TAU)), -0.33, 0.99)

    tertiary = a.add(a.mul(phase, 3.0), a.mul(wandering, 0.36))
    tertiary = a.ramp(a.math('COSINE', a.mul(tertiary, TAU)), 0.88, 0.999)
    tertiary = a.mul(tertiary, a.ramp(v, 0.56, 0.94))

    rays = a.maximum(rays, a.mul(tertiary, 0.43))
    rays = a.mul(rays, intensity)

    return rays, broad, grain


def make_skin():
    a = Shader("PackingCod | Atlantic cod skin and fin tissue")

    p = a.attr("Anatomy")
    s, d, depth = a.split(p)
    tone, ll_distance, mouth_distance = a.split(a.attr("SkinField"))
    gdist, plate, rim = a.split(a.attr("Features"))
    ray, v, edge = a.split(a.attr("Web"))
    membrane, pale, paired = a.split(a.attr("Tissue"))
    arc, cheek_dist, layer_depth = a.split(a.attr("Dermis"))

    macro = a.noise(p, 0.020, 5.0, 0.65, 0.47)
    clouds = a.noise(p, 0.067, 4.3, 0.67, 0.59)
    fleck = a.noise(p, 0.236, 3.6, 0.64, 0.39)
    grain = a.noise(p, 1.47, 2.8, 0.59, 0.13)

    head = a.inv(a.ramp(s, 74.0, 143.0))
    belly_gate = a.inv(a.ramp(tone, -0.92, -0.25))

    irregular = a.add(
        tone,
        a.add(
            a.mad(macro, 0.45, -0.225),
            a.add(
                a.mad(clouds, 0.52, -0.26),
                a.mad(fleck, 0.23, -0.115)
            )
        )
    )

    belly = a.mix(
        rgb(0.463, 0.426, 0.332),
        rgb(0.750, 0.692, 0.535),
        a.ramp(macro, 0.17, 0.83)
    )

    flank = a.mix(
        rgb(0.148, 0.153, 0.089),
        rgb(0.360, 0.326, 0.198),
        a.ramp(clouds, 0.16, 0.82)
    )

    dorsum = a.mix(
        rgb(0.030, 0.043, 0.020),
        rgb(0.134, 0.129, 0.061),
        a.ramp(macro, 0.17, 0.83)
    )

    color = a.mix(belly, flank, a.ramp(irregular, -0.79, -0.06))
    color = a.mix(color, dorsum, a.ramp(irregular, -0.07, 0.73))
    color = a.tint(color, a.mad(clouds, 0.60, 0.70))

    cloud_mask = a.mul(
        a.inv(a.ramp(clouds, 0.275, 0.535)),
        a.ramp(irregular, -0.56, 0.22)
    )

    color = a.mix(color, rgb(0.057, 0.042, 0.017), a.mul(cloud_mask, 0.41))

    # Multiscale pigment islands with variable size, edge and density.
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
    pigment = a.ramp(pigment_tone, -0.69, 0.04)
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

    # Very faint muscle bands and disturbed lower-flank pigmentation.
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

    color = a.tint(color, a.mad(muscle, -0.071, 1.0))

    jaw_warm = a.mul(
        a.inv(a.ramp(s, 36, 105)),
        a.inv(a.ramp(tone, -0.82, -0.23))
    )

    color = a.mix(color, rgb(0.399, 0.300, 0.198), a.mul(jaw_warm, 0.24))

    # Pale raised lateral line.
    ll = a.absolute(a.add(ll_distance, a.mad(fleck, 0.43, -0.215)))
    line_width = a.ramp(s, 145, 408, 1.10, 0.63)
    ld = a.div(ll, line_width)
    line_gate = a.mul(a.ramp(s, 106, 132), a.inv(a.ramp(s, 418, 447)))

    line = a.mul(a.inv(a.ramp(ld, 0.21, 1.25)), line_gate)
    line_halo = a.mul(a.inv(a.ramp(ld, 0.20, 2.40)), line_gate)

    line_color = a.mix(
        rgb(0.385, 0.357, 0.208),
        rgb(0.666, 0.598, 0.380),
        a.ramp(clouds, 0.19, 0.78)
    )

    color = a.mix(color, line_color, a.mul(line_halo, 0.17))
    color = a.mix(color, line_color, a.mul(line, 0.78))

    # Overlapping head plates and the recessed branchial opening.
    main_plate = a.inv(a.ramp(a.absolute(a.sub(plate, 1.0)), 0.08, 0.48))
    cheek_plate = a.inv(a.ramp(a.absolute(a.sub(plate, 2.0)), 0.08, 0.48))
    maxilla = a.inv(a.ramp(a.absolute(a.sub(plate, 3.0)), 0.08, 0.48))
    body_only = a.inv(a.ramp(plate, 0.06, 0.46))

    g = a.add(gdist, a.mad(fleck, 0.52, -0.26))
    ggate = a.mul(
        a.ramp(d, -39.0, -26.0),
        a.inv(a.ramp(d, 21.0, 35.0))
    )

    gshadow = a.mul(
        a.inv(a.ramp(a.absolute(a.sub(g, 0.83)), 0.12, 3.9)),
        a.mul(ggate, body_only)
    )

    color = a.mix(color, rgb(0.047, 0.032, 0.018), a.mul(gshadow, 0.39))

    gill_window = a.mul(
        a.ramp(d, -28.0, -19.0),
        a.inv(a.ramp(d, -2.0, 7.0))
    )

    gill_window = a.mul(gill_window, a.ramp(clouds, 0.19, 0.74, 0.56, 1.0))

    gill_slit = a.mul(
        a.inv(a.ramp(a.absolute(a.sub(g, 0.72)), 0.12, 1.58)),
        a.mul(body_only, gill_window)
    )

    gill_red = a.mix(
        rgb(0.075, 0.012, 0.008),
        rgb(0.181, 0.041, 0.024),
        fleck
    )

    color = a.mix(color, gill_red, a.mul(gill_slit, 0.82))

    plate_field = a.mul(main_plate, a.ramp(rim, 0.6, 8.1))
    plate_rim = a.mul(main_plate, a.inv(a.ramp(rim, 0.08, 3.2)))

    fan_angle = a.math('ARCTAN2', a.add(d, 6.2), a.sub(s, 63.5))
    fan_wave = a.math(
        'SINE',
        a.add(a.mul(fan_angle, 23.3), a.mul(macro, 3.7))
    )

    fan = a.mul(a.mad(fan_wave, 0.5, 0.5), plate_field)

    color = a.mix(color, rgb(0.283, 0.261, 0.153), a.mul(plate_field, 0.11))
    color = a.tint(color, a.mad(fan, -0.085, 1.0))
    color = a.mix(color, rgb(0.242, 0.213, 0.133), a.mul(plate_rim, 0.34))

    inner_gill = a.mul(
        a.mul(plate_rim, gill_window),
        a.ramp(layer_depth, 0.35, 0.97)
    )

    color = a.mix(color, gill_red, a.mul(inner_gill, 0.82))

    cheek_gate = a.mul(
        a.ramp(d, -30.0, -19.0),
        a.inv(a.ramp(d, -4.0, 13.0))
    )

    cheek_shadow = a.mul(
        a.inv(a.ramp(a.absolute(a.sub(cheek_dist, 0.75)), 0.17, 4.3)),
        a.mul(a.inv(cheek_plate), cheek_gate)
    )

    color = a.tint(color, a.mad(cheek_shadow, -0.125, 1.0))

    cheek_margin = a.mul(
        a.mul(cheek_plate, cheek_gate),
        a.inv(a.ramp(rim, 0.11, 2.65))
    )

    color = a.mix(color, rgb(0.232, 0.203, 0.125), a.mul(cheek_margin, 0.18))

    cheek_sheen = a.mul(
        cheek_plate,
        a.mul(a.ramp(rim, 1.0, 9.0), a.inv(a.ramp(d, 3.0, 22.0)))
    )

    color = a.mix(color, rgb(0.313, 0.290, 0.196), a.mul(cheek_sheen, 0.15))

    # Closed mouth, pale lip margins and slim upper jaw.
    mouth_gate = a.inv(a.ramp(s, 34.1, 39.1))
    mouth_gate = a.mul(mouth_gate, a.ramp(s, 0.7, 5.3, 0.36, 1.0))
    mouth_gate = a.mul(mouth_gate, a.inv(maxilla))

    m = a.add(mouth_distance, a.mad(grain, 0.115, -0.0575))
    ma = a.absolute(m)

    lip = a.mul(a.inv(a.ramp(ma, 0.29, 1.64)), mouth_gate)

    upper_lip = a.mul(
        a.inv(a.ramp(a.absolute(a.sub(m, 0.76)), 0.04, 0.70)),
        mouth_gate
    )

    lower_lip = a.mul(
        a.inv(a.ramp(a.absolute(a.add(m, 0.72)), 0.06, 0.68)),
        mouth_gate
    )

    seam = a.mul(a.inv(a.ramp(ma, 0.09, 0.49)), mouth_gate)

    color = a.mix(color, rgb(0.420, 0.344, 0.227), a.mul(lip, 0.59))
    color = a.mix(color, rgb(0.573, 0.483, 0.331), a.mul(upper_lip, 0.65))
    color = a.mix(color, rgb(0.605, 0.518, 0.349), a.mul(lower_lip, 0.58))
    color = a.mix(color, rgb(0.069, 0.041, 0.022), a.mul(seam, 0.82))

    bone_color = a.mix(
        rgb(0.248, 0.199, 0.120),
        rgb(0.449, 0.383, 0.250),
        clouds
    )

    color = a.mix(color, bone_color, a.mul(maxilla, 0.65))

    n1 = a.ellipse(s, d, 25.15, 6.15, 1.65, 1.19)
    n2 = a.ellipse(s, d, 30.15, 7.92, 1.35, 1.30)
    nostril_dist = a.minimum(n1, n2)
    nostril = a.inv(a.ramp(nostril_dist, 0.28, 1.02))

    nasal_rim = a.inv(
        a.ramp(a.absolute(a.sub(nostril_dist, 1.14)), 0.05, 0.48)
    )

    color = a.mix(color, rgb(0.013, 0.009, 0.004), a.mul(nostril, 0.96))
    color = a.mix(color, rgb(0.255, 0.195, 0.107), a.mul(nasal_rim, 0.36))

    orbital = a.ellipse(s, d, EYE_S, EYE_D, 10.85, 10.15)
    socket = a.inv(a.ramp(orbital, 0.89, 1.28))
    color = a.mix(color, rgb(0.037, 0.030, 0.014), a.mul(socket, 0.68))

    # Thin membranes with branching, uneven rays.
    rays, ray_soft, web_grain = ray_fields(a, p, ray, v)
    ventral = a.inv(a.ramp(tone, -0.38, 0.20))

    dorsal_web = a.mix(
        rgb(0.031, 0.040, 0.022),
        rgb(0.158, 0.155, 0.092),
        a.ramp(clouds, 0.16, 0.82)
    )

    anal_web = a.mix(
        rgb(0.128, 0.133, 0.089),
        rgb(0.333, 0.310, 0.206),
        a.ramp(clouds, 0.16, 0.82)
    )

    web_color = a.mix(dorsal_web, anal_web, a.mul(ventral, 0.85))

    pectoral_color = a.mix(
        rgb(0.046, 0.055, 0.029),
        rgb(0.193, 0.187, 0.107),
        clouds
    )

    web_color = a.mix(web_color, pectoral_color, paired)

    pale_web = a.mix(
        rgb(0.262, 0.243, 0.167),
        rgb(0.505, 0.465, 0.331),
        clouds
    )

    web_color = a.mix(web_color, pale_web, pale)

    grey = a.mix(
        rgb(0.135, 0.152, 0.130),
        rgb(0.308, 0.313, 0.248),
        a.ramp(macro, 0.16, 0.84)
    )

    grey = a.mix(grey, rgb(0.445, 0.430, 0.330), a.mul(pale, 0.76))

    web_light = a.mul(
        a.ramp(v, 0.24, 0.98),
        a.inv(a.mul(ray_soft, 0.43))
    )

    web_color = a.mix(web_color, grey, a.mul(web_light, 0.54))

    web_marks = a.mul(
        a.maximum(medium, a.mul(small, 0.68)),
        a.inv(a.mul(pale, 0.89))
    )

    web_marks = a.mul(web_marks, a.inv(a.mul(v, 0.52)))
    web_color = a.mix(web_color, rgb(0.032, 0.023, 0.009), a.mul(web_marks, 0.70))

    ray_color = a.mix(
        rgb(0.265, 0.246, 0.150),
        rgb(0.459, 0.420, 0.276),
        ventral
    )

    ray_color = a.mix(ray_color, rgb(0.614, 0.554, 0.380), pale)
    web_color = a.mix(web_color, ray_color, a.mul(ray_soft, 0.072))
    web_color = a.mix(web_color, ray_color, a.mul(rays, 0.50))

    margin = a.maximum(
        a.ramp(v, 0.945, 1.0),
        a.inv(a.ramp(edge, 0.0, 0.54))
    )

    web_color = a.mix(web_color, rgb(0.303, 0.300, 0.222), a.mul(margin, 0.12))
    web_color = a.tint(web_color, a.mad(web_grain, 0.29, 0.855))

    color = a.mix(color, web_color, membrane)

    # Small staggered cycloid scales contribute only to the normal channel.
    scale_s = a.add(s, a.mad(fleck, 0.22, -0.11))
    scale_arc = a.add(arc, a.mad(clouds, 0.40, -0.20))
    scale_arc = a.add(scale_arc, a.mad(grain, 0.065, -0.0325))

    row = a.mul(scale_arc, 0.815)
    row_index = a.math('FLOOR', row)
    row_y = a.sub(a.math('FRACT', row), 0.5)
    stagger = a.mul(row_index, 0.5)

    scale_x = a.add(a.mul(scale_s, 0.654), stagger)
    scallop = a.mul(a.mul(row_y, row_y), 1.22)
    scale_x = a.math('FRACT', a.add(scale_x, scallop))

    scale_rim = a.ramp(scale_x, 0.68, 0.985)
    rounded = a.math('SINE', a.mul(scale_x, PI))
    rounded = a.mul(rounded, a.inv(a.mul(a.absolute(row_y), 0.78)))

    scale_height = a.add(a.mul(rounded, 0.52), a.mul(scale_rim, 0.48))

    tiny_cells = a.cells(a.vmul(p, (0.88, 1.12, 1.13)), 0.72, True, 0.46)
    tiny_cells = a.ramp(tiny_cells, 0.012, 0.147)
    scale_height = a.add(a.mul(scale_height, 0.82), a.mul(tiny_cells, 0.18))

    scale_gate = a.mul(
        a.ramp(s, 62.0, 135.0, 0.045, 1.0),
        a.ramp(tone, -0.99, -0.42, 0.46, 1.0)
    )

    scale_gate = a.mul(scale_gate, a.inv(membrane))
    scale_gate = a.mul(scale_gate, a.inv(maxilla))
    scale_height = a.mul(scale_height, scale_gate)

    pores = a.noise(p, 2.37, 2.6, 0.63)
    fine_height = a.add(a.mul(scale_height, 0.84), a.mul(pores, 0.16))
    normal = a.bump(fine_height, 0.000098, 0.53)

    relief = a.add(a.mul(clouds, 0.16), a.mul(fleck, 0.082))
    relief = a.add(relief, a.mul(line, 0.73))
    relief = a.add(relief, a.mul(fan, 0.37))
    relief = a.add(relief, a.mul(upper_lip, 0.27))
    relief = a.add(relief, a.mul(lower_lip, 0.20))
    relief = a.sub(relief, a.mul(seam, 0.28))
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

    normal = a.bump(relief, 0.00031, 0.51, normal)

    # Broken, directionally stretched slime film.
    film_p = a.vmul(p, (0.43, 1.38, 1.15))
    film = a.noise(film_p, 0.119, 4.1, 0.66, 0.58)
    film_small = a.noise(p, 0.54, 3.1, 0.64, 0.33)
    film_large = a.noise(p, 0.037, 3.9, 0.63, 0.31)

    wet = a.add(
        a.mul(film, 0.52),
        a.add(a.mul(film_small, 0.29), a.mul(film_large, 0.19))
    )

    wet_patch = a.ramp(wet, 0.37, 0.626)
    rough = a.mad(wet_patch, -0.183, 0.291)
    rough = a.add(rough, a.mul(grain, 0.026))
    rough = a.add(rough, a.mul(gshadow, 0.043))
    rough = a.add(rough, a.mul(seam, 0.027))
    rough = a.add(rough, a.mul(membrane, 0.027))
    rough = a.sub(rough, a.mul(a.mul(rays, membrane), 0.019))

    film_height = a.add(a.mul(film, 0.66), a.mul(film_small, 0.34))
    normal = a.bump(film_height, 0.000045, 0.36, normal)

    a.finish(color, 0.0, rough, normal)
    return a.index


def make_eye():
    a = Shader("PackingCod | Clear cornea and mottled metallic iris")
    p = a.attr("Anatomy")
    ex, ey, radius = a.split(a.attr("Features"))

    direction = a.vector('NORMALIZE', a.combine(ex, ey, 0.0))

    striae = a.noise(direction, 32.0, 2.9, 0.59, 0.13)
    sectors = a.noise(direction, 5.8, 3.1, 0.61, 0.36)
    grain = a.noise(p, 1.73, 2.2, 0.55)
    mottled = a.noise(p, 0.47, 2.8, 0.59, 0.20)

    r = a.add(radius, a.mad(mottled, 0.27, -0.135))
    r = a.add(r, a.mad(sectors, 0.18, -0.09))

    pupil = a.inv(a.ramp(r, 6.67, 6.94))
    outer = a.inv(a.ramp(r, 8.34, 8.81))
    cornea = a.inv(a.ramp(r, 9.05, 10.18))

    iris = a.mix(
        rgb(0.043, 0.037, 0.016),
        rgb(0.352, 0.257, 0.091),
        a.ramp(striae, 0.16, 0.84)
    )

    iris = a.mix(iris, rgb(0.208, 0.214, 0.137), a.mul(mottled, 0.55))
    iris = a.tint(iris, a.mad(sectors, 0.86, 0.57))

    inner = a.inv(a.ramp(a.absolute(a.sub(r, 7.08)), 0.04, 0.25))
    iris = a.mix(iris, rgb(0.408, 0.301, 0.113), a.mul(inner, 0.37))
    iris = a.tint(iris, a.mad(grain, 0.24, 0.88))

    limbus = a.mix(rgb(0.007, 0.009, 0.005), rgb(0.036, 0.031, 0.013), grain)
    lid = a.mix(rgb(0.045, 0.038, 0.016), rgb(0.137, 0.114, 0.059), mottled)

    color = a.mix(lid, limbus, cornea)
    color = a.mix(color, iris, outer)
    color = a.mix(color, rgb(0.0014, 0.0019, 0.0017), pupil)

    metallic = a.mul(a.mul(outer, a.inv(pupil)), 0.37)
    rough = a.add(0.064, a.mul(grain, 0.021))
    rough = a.add(rough, a.mul(a.inv(cornea), 0.135))

    a.finish(color, metallic, rough)
    return a.index


def make_barbel():
    a = Shader("PackingCod | Soft chin barbel")
    p = a.attr("Anatomy")
    t, unused_a, unused_b = a.split(a.attr("Features"))
    grain = a.noise(p, 0.72, 2.8, 0.60)

    color = a.mix(
        rgb(0.351, 0.283, 0.173),
        rgb(0.659, 0.595, 0.420),
        a.ramp(t, 0.01, 0.79)
    )

    color = a.tint(color, a.mad(grain, 0.20, 0.90))

    a.finish(
        color, 0.0,
        a.mad(grain, 0.059, 0.126),
        a.bump(grain, 0.000025, 0.22)
    )

    return a.index


SKIN = make_skin()
EYE = make_eye()
BARBEL = make_barbel()


# -------------------------------------------------------------------------
# Indexed geometry and anatomical attributes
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

def vertex(s, d, z, form=None, features=None, web=None,
           tissue=None, layer_depth=0.0):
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
# Continuous sculpt from upper jaw to caudal margin
# -------------------------------------------------------------------------

stations = [
    0.0, 0.65, 2.0, 4.5, 8.0, 12.0, 17.0, 21.0,
    23.0, 25.0, 27.0, 28.5, 30.0, 31.6, 34.0, 37.0,
    40.0, 43.0, 46.0, 49.0, 52.0, 55.0, 58.0, 61.0,
    65.0, 70.0, 76.0, 83.0, 90.0, 97.0, 104.0, 111.0,
    117.0, 123.0, 129.0, 135.0, 142.0, 151.0, 161.0,
    172.0, 184.0, 190.0, 197.0, 211.0, 225.0, 240.0,
    255.0, 270.0, 285.0, 300.0, 315.0, 330.0, 345.0,
    358.0, 370.0, 380.0, 389.0, 397.0, 404.0, 410.0,
    416.0, 422.0, 429.0, 438.0, 449.0, 459.0, 467.0,
    474.0, 478.0, 480.0
]

levels = [
    -1.0, -0.950, -0.805, -0.610, -0.390, -0.210,
    -0.102, -0.038, 0.0, 0.022, 0.054, 0.105,
    0.18, 0.27, 0.36, 0.438, 0.49, 0.54,
    0.59, 0.65, 0.715, 0.78, 0.845, 0.908,
    0.96, 0.99, 1.0
]

nose = curve([
    (-1.0, 12.30), (-0.80, 9.55), (-0.61, 7.78),
    (-0.39, 5.85), (-0.21, 4.67), (-0.102, 3.83),
    (-0.038, 3.36), (0.0, 3.78),
    (0.022, 1.38), (0.054, 0.31), (0.105, 0.0),
    (0.18, 0.17), (0.36, 1.02), (0.59, 2.53),
    (0.845, 4.96), (1.0, 7.5)
])

tail_trim = curve([
    (0.0, 1.04), (0.20, 0.85), (0.42, 0.37),
    (0.62, 0.0), (0.74, 0.33), (0.84, 1.56),
    (0.92, 4.5), (0.97, 8.35), (1.0, 12.0)
])

tail_edge_s = []
tail_ripple = []
tail_ray = []

for j in range(len(levels)):
    u = 2.0 * j / (len(levels) - 1) - 1.0
    value = 480.0 - tail_trim(abs(u)) + rng.uniform(-0.75, 0.15)

    if j in (5, 14, 19):
        value -= rng.uniform(1.4, 2.75)

    tail_edge_s.append(min(480.0, value))
    tail_ripple.append(rng.uniform(-0.25, 0.25))
    tail_ray.append(j * 0.84 + rng.uniform(-0.087, 0.087))

tail_edge_s[21] = 480.0
body = [[], []]

for i, station in enumerate(stations):
    upper, lower = [], []

    ordinary = smooth(42.0, 106.0, station)
    front_fade = (1.0 - clamp(station / 48.0)) ** 2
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

    seam_d = mouth(station)
    tail_blend = smooth(397.0, 435.0, station)
    tail_v = clamp((station - 397.0) / 83.0)

    for j, q in enumerate(levels):
        t = j / (len(levels) - 1)
        u = 2.0 * t - 1.0
        circular = -cos(PI * t)
        cross = lerp(circular, u, tail_blend)

        regular_d = (
            0.5 * (top_d + bottom_d)
            + 0.5 * (top_d - bottom_d) * cross
        )

        if q <= 0.0:
            lip_d = lerp(seam_d, bottom_d, -q)
        else:
            lip_d = lerp(seam_d, top_d, q)

        lip_fit = smooth(4.0, 13.0, station) * (1.0 - smooth(37.0, 48.0, station))

        lip_targets = {
            6: seam_d - 2.55,
            7: seam_d - 0.87,
            9: seam_d + 0.76,
            10: seam_d + 1.67,
            11: seam_d + 3.20
        }

        if j in lip_targets:
            lip_d = lerp(lip_d, lip_targets[j], lip_fit)

        d = lerp(lip_d, regular_d, ordinary)
        s = station + front_fade * nose(q)

        nasal_fit = (
            smooth(18.5, 23.0, station)
            * (1.0 - smooth(32.0, 37.5, station))
        )

        nasal_targets = {
            14: 2.58,
            15: 4.53,
            16: 6.15,
            17: 7.92,
            18: 9.65,
            19: 11.68
        }

        if j in nasal_targets:
            d = lerp(d, nasal_targets[j], nasal_fit)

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
                0.095
                + 0.30 * (1.0 - tail_v) ** 1.32
                + 0.038 * sin(4.5 * PI * u + 0.28) ** 2
            )

            thickness *= smooth(0.0, 0.125, 1.0 - abs(u))
            thickness *= 1.0 - smooth(478.0, 480.0, station)

            caudal_width = max(stock, thickness)
            wa = lerp(wa, caudal_width, smooth(397, 416, station))
            wb = lerp(wb, caudal_width, smooth(397, 416, station))
            h = max(wb + 0.018, h)

        border = (
            i == 0 or i == len(stations) - 1
            or j == 0 or j == len(levels) - 1
        )

        if border:
            wa = 0.0
            wb = 0.0

        form = form_field(station, d, d - mouth(station))
        features = (s - operculum(d), 0.0, 0.0)

        web = (
            tail_ray[j],
            tail_v,
            float(min(j, len(levels) - 1 - j))
        )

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

    body[0].append(upper)
    body[1].append(lower)

for i in range(len(stations) - 1):
    bridge(body[0][i], body[0][i + 1], SKIN)
    bridge(body[1][i], body[1][i + 1], SKIN, reverse=True)


# -------------------------------------------------------------------------
# Local body-surface interpolation for overlapping anatomy
# -------------------------------------------------------------------------

surface_bins = [{}, {}]

for side_id in range(2):
    grid = body[side_id]

    for i in range(len(grid) - 1):
        if stations[i] > 225.0:
            break

        for j in range(len(levels) - 1):
            ids = (
                grid[i][j],
                grid[i][j + 1],
                grid[i + 1][j + 1],
                grid[i + 1][j]
            )

            for a_id, b_id, c_id in (
                (ids[0], ids[1], ids[2]),
                (ids[0], ids[2], ids[3])
            ):
                a = anatomy_values[a_id]
                b = anatomy_values[b_id]
                c = anatomy_values[c_id]

                ax, ay = a[0], a[1]
                bx, by = b[0], b[1]
                cx, cy = c[0], c[1]

                den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)

                if abs(den) < 1.0e-9:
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

    for tri in surface_bins[side_id].get(bucket, ()):
        ax, ay, bx, by, cx, cy, den, za, zb, zc = tri

        a = ((by - cy) * (s - cx) + (cx - bx) * (d - cy)) / den
        b = ((cy - ay) * (s - cx) + (ax - cx) * (d - cy)) / den
        c = 1.0 - a - b

        if min(a, b, c) >= -0.00001:
            return a * za + b * zb + c * zc

    return surface(s, d, side)


# -------------------------------------------------------------------------
# Hinged operculum and partly buried anterior cheek plate
# -------------------------------------------------------------------------

def opercular_rise(s, d):
    opening = (
        smooth(-39.0, -25.0, d)
        * (1.0 - smooth(20.0, 36.7, d))
    )

    end_s = operculum(d)
    origin = 64.1 + 0.013 * (d + 4.0) ** 2
    length = max(6.0, (end_s - origin) * (0.49 + 0.51 * opening))
    t = clamp(1.0 - (end_s - s) / length)

    angular = math.atan2(d + 6.2, max(1.0, s - 63.5))
    ridges = (
        0.41 * sin(angular * 12.8 + 0.43)
        + 0.18 * sin(angular * 23.6 + 0.71)
    )

    emerge = smooth(0.045, 0.48, t)
    convexity = sin(PI * t) ** 0.92
    lift_zone = gauss(d + 12.0, 10.4)
    hinge = gauss(d - 18.5, 7.0)

    return (
        -1.42 * (1.0 - emerge)
        + opening * (
            0.47 * emerge
            + 1.38 * convexity
            + 0.46 * gauss(t - 0.86, 0.10)
            + ridges * convexity
            + (0.18 + 1.17 * lift_zone) * smooth(0.84, 1.0, t)
            - 0.51 * hinge * smooth(0.68, 1.0, t)
        )
        - 1.12 * (1.0 - opening)
    )

def build_operculum(side):
    rows = [
        -37.4, -34.0, -29.6, -24.0, -18.4,
        -12.5, -6.3, 0.2, 6.5, 12.5,
        18.2, 23.4, 27.9, 31.5, 34.1
    ]

    columns = [0.0, 0.25, 0.51, 0.74, 0.88, 0.958, 1.0]
    sheets = [[], []]

    for d0 in rows:
        front, back = [], []

        opening = (
            smooth(-39.0, -25.0, d0)
            * (1.0 - smooth(20.0, 36.7, d0))
        )

        end_s = operculum(d0) + side * 0.28 * sin(d0 * 0.197)
        end_s += 0.49 * sin(d0 * 0.39 + 0.61) * opening

        origin = 64.1 + 0.013 * (d0 + 4.0) ** 2
        length = max(6.0, (end_s - origin) * (0.49 + 0.51 * opening))

        for t in columns:
            s = end_s - length * (1.0 - t)

            d = d0 + 1.05 * sin(PI * t) * sin((d0 + 8.0) * 0.067)
            d += side * 0.21 * sin(d0 * 0.18 + 2.1 * t)

            base = sampled_surface(s, d, side)
            rise = opercular_rise(s, d)

            membrane_edge = smooth(0.86, 1.0, t)

            thickness = (
                0.25 + 0.69 * (1.0 - t)
                + 0.24 * sin(PI * t)
                - 0.115 * membrane_edge
            )

            # The supporting plate meets the head beneath its crown.
            thickness += (
                max(0.0, rise - 0.14)
                * (1.0 - smooth(0.66, 0.94, t))
            )

            if side > 0:
                za = base + rise
                zb = za - thickness
            else:
                za = max(0.024, base - rise * smooth(0.0, 4.1, base))
                zb = za + thickness

            features = (s - operculum(d), 1.0, max(0.0, end_s - s))

            front.append(vertex(s, d, za, features=features))
            back.append(vertex(s, d, zb, features=features, layer_depth=1.0))

        sheets[0].append(front)
        sheets[1].append(back)

    solid_grid(sheets, SKIN)


def build_cheek(side):
    rows = [
        -31.0, -27.0, -23.0, -18.5, -13.2, -7.1,
        -0.6, 5.8, 11.6, 17.3, 22.4
    ]

    columns = [0.0, 0.29, 0.59, 0.87, 1.0]
    sheets = [[], []]

    for d0 in rows:
        front, back = [], []

        opening = (
            smooth(-31.5, -21.5, d0)
            * (1.0 - smooth(0.5, 18.0, d0))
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

            under_plate = max(0.0, opercular_rise(s, d))

            rise = (
                -1.37 * (1.0 - emerge)
                + opening * (
                    0.31 * emerge
                    + 1.28 * crown
                    + 0.29 * gauss(t - 0.83, 0.15)
                    + 0.27 * sin(0.25 * d + 0.8) * crown
                    + under_plate * emerge
                )
                - 1.20 * (1.0 - opening)
            )

            thickness = 0.24 + 0.53 * (1.0 - t)
            thickness += max(0.0, rise - 0.11) * (1.0 - smooth(0.73, 1.0, t))

            if side > 0:
                za = base + rise
                zb = za - thickness
            else:
                za = max(0.032, base - rise * smooth(0.0, 4.5, base))
                zb = za + thickness

            features = (s - operculum(d), 2.0, max(0.0, end_s - s))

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
        4.7, 7.5, 12.0, 17.8, 23.4,
        29.0, 33.2, 36.4, 38.5
    ]

    transverse = [0.0, 0.30, 0.68, 1.0]

    for s0 in longitudinal:
        front, back = [], []

        u = (s0 - longitudinal[0]) / (longitudinal[-1] - longitudinal[0])
        taper = sin(PI * u) ** 0.62

        width = 0.43 + 1.47 * taper + 0.63 * gauss(u - 0.78, 0.17)
        centre = mouth(s0) + 1.98 + 0.64 * u + 0.13 * side * sin(PI * u)

        for t in transverse:
            s = s0 + (t - 0.5) * 0.40 * u
            d = centre + (t - 0.5) * width

            base = sampled_surface(s, d, side)

            rise = (
                -0.48 * (1.0 - taper)
                + taper * (
                    0.15 + 0.46 * sin(PI * t)
                    + 0.24 * gauss(u - 0.79, 0.17)
                )
                - 0.22 * abs(t - 0.5)
            )

            thickness = 0.29 + 0.23 * taper

            if side > 0:
                za = base + rise
                zb = za - thickness
            else:
                za = max(0.032, base - rise * smooth(0.0, 3.0, base))
                zb = za + thickness

            features = (s - operculum(d), 3.0, width * min(t, 1.0 - t))

            front.append(vertex(s, d, za, features=features))
            back.append(vertex(s, d, zb, features=features, layer_depth=1.0))

        sheets[0].append(front)
        sheets[1].append(back)

    solid_grid(sheets, SKIN)

for side in (1, -1):
    build_maxilla(side)


# -------------------------------------------------------------------------
# Recessed, slightly domed corneal discs
# -------------------------------------------------------------------------

eye_segments = 26

eye_rings = [
    (3.85, 0.72),
    (6.70, 0.48),
    (8.63, 0.11),
    (9.34, -0.14),
    (9.96, -0.29),
    (11.31, -1.27)
]

for side in (1, -1):
    def eye_z(s, d, relief):
        ideal = H(s) + side * breadth(s, d, side, False)
        if side > 0:
            return ideal + relief
        return max(0.075, ideal - relief * 0.61)

    center_idx = vertex(
        EYE_S, EYE_D, eye_z(EYE_S, EYE_D, 0.84),
        features=(0.0, 0.0, 0.0)
    )

    previous = None

    for radius, relief in eye_rings:
        ring = []

        for j in range(eye_segments):
            angle = TAU * j / eye_segments
            ex = radius * cos(angle)
            ey = radius * sin(angle)

            s = EYE_S + ex / 0.984
            d = EYE_D + ey / 1.038

            variation = (
                0.074 * sin(3.0 * angle + side * 0.24)
                * smooth(8.3, 11.3, radius)
            )

            z = eye_z(s, d, relief + variation)
            ring.append(vertex(s, d, z, features=(ex, ey, radius)))

        if previous is None:
            for j in range(eye_segments):
                face((center_idx, ring[j], ring[(j + 1) % eye_segments]), EYE)
        else:
            bridge(previous, ring, EYE, closed=True)

        previous = ring

    rear_z = H(EYE_S) + side * (bare_breadth(EYE_S, EYE_D) - 6.3)
    rear = vertex(EYE_S, EYE_D, rear_z, features=(0.0, 0.0, 12.0))

    for j in range(eye_segments):
        face((previous[(j + 1) % eye_segments], previous[j], rear), EYE)


# -------------------------------------------------------------------------
# Variable-resolution, closed fin membranes
# -------------------------------------------------------------------------

def paired_curves(points):
    return (
        curve([(u, s) for u, s, d in points]),
        curve([(u, d) for u, s, d in points])
    )

def build_fin_sheet(count, v_steps, evaluator, cuts):
    spacing = [0.0]

    for i in range(1, count):
        spacing.append(spacing[-1] + rng.uniform(0.81, 1.20))

    spacing = [x / spacing[-1] for x in spacing]

    ray_roll = [rng.uniform(-0.39, 0.39) for _ in range(count)]
    ray_reach = [rng.uniform(0.975, 1.0) for _ in range(count)]

    grid = [[], []]
    outer = [[], []]

    for i, u in enumerate(spacing):
        top, bottom = [], []

        for v in v_steps:
            reach = v * ray_reach[i]

            a, b = evaluator(
                u, float(i), reach, v, ray_roll[i]
            )

            top.append(a)
            bottom.append(b)

        grid[0].append(top)
        grid[1].append(bottom)

    for i in range(count - 1):
        if i in cuts:
            fractions = (0.37, 0.55)
            reaches = (cuts[i], rng.uniform(0.963, 0.991))
        else:
            fractions = (
                rng.uniform(0.24, 0.40),
                rng.uniform(0.61, 0.77)
            )

            if rng.random() < 0.32:
                depth = rng.uniform(0.012, 0.032)
            else:
                depth = rng.uniform(0.001, 0.009)

            reaches = (
                lerp(ray_reach[i], ray_reach[i + 1], fractions[0]) - depth,
                lerp(ray_reach[i], ray_reach[i + 1], fractions[1])
                - depth * rng.uniform(0.25, 0.86)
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
            m, n = outer[layer][i]

            for f in (
                (a, d, m),
                (a, m, b),
                (b, m, n),
                (b, n, c)
            ):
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

        skew = 0.71 * sin(PI * u) * sin(phase + 3.3 * u)

        s = lerp(s0, s1, v)
        s -= (2.57 * lead + 0.39) * bow
        s += (1.19 * trailing + skew) * bow
        s += 0.34 * sin(4.5 * PI * u + phase) * v ** 2

        outline_here = D(s) if sign > 0 else V(s)
        outline_tip = D(s1) if sign > 0 else V(s1)

        extension = d1 - outline_tip
        offset = lerp(-5.65, extension, v)

        offset += (1.22 * lead + 0.32 - 0.42 * trailing) * bow
        offset += 0.57 * sin(3.1 * PI * u + phase) * v ** 1.7

        d = sign * (outline_here + offset)
        shallow = 1.0 - smooth(0.5, 13.0, extension)

        tip_z = (
            0.31
            + 0.68 * (0.5 + 0.5 * cos(PI * u + phase))
            + 0.24 * sin(3.1 * PI * u + phase)
            + 0.36 * (0.5 + 0.5 * sin(6.7 * PI * u - phase))
        )

        tip_z += 1.63 * gauss(u - 0.12, 0.13)
        tip_z = lerp(tip_z, H(s1) * 0.82, shallow)

        root_z = H(s0) + 3.02 + 0.45 * sin(phase + 4.2 * u)
        fall = smooth(0.0, 1.0, v ** (0.73 + 0.07 * sin(phase + 3.2 * u)))

        z = lerp(root_z, tip_z, fall)

        z += (
            0.41 * bow
            + (1.34 * sin(2.7 * PI * u + phase)
               + 0.77 * sin(5.31 * PI * u + phase)) * bow
            + ripple * v
            + 0.38 * sin(6.15 * PI * u + 0.69) * v ** 1.6
        )

        ray_ridge = 0.5 + 0.5 * cos(TAU * ray_id)
        z += 0.095 * ray_ridge * smooth(0.14, 0.79, v)

        half = (
            0.075
            + 1.49 * (1.0 - v) ** 2.34
            + 0.22 * lead * (1.0 - v)
            + 0.036 * ray_ridge
        )

        offset_d = sign * half * (0.56 + 0.24 * bow)
        offset_z = half * (0.88 + 0.10 * v)
        z = max(offset_z + 0.014, z)

        ray = ray_id + 0.066 * sin(ray_id * 4.12 + phase)

        web = (
            ray, web_v,
            max(0.0, min(ray_id, count - 1 - ray_id))
        )

        tissue = (smooth(0.065, 0.53, v), 0.0, 0.0)

        return (
            vertex(
                s, d + offset_d, z + offset_z,
                web=web, tissue=tissue
            ),
            vertex(
                s, d - offset_d, z - offset_z,
                web=web, tissue=tissue
            )
        )

    build_fin_sheet(count, v_steps, sample, cuts)


# Three rounded, swept and independently folded dorsal fins.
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
    {3: 0.884, 8: 0.796, 12: 0.907}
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
    {2: 0.920, 7: 0.848, 14: 0.793}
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
    {4: 0.824, 10: 0.872, 13: 0.908}
)

# Two softer ventral anal fins.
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
    {3: 0.892, 8: 0.819, 12: 0.884}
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
    {2: 0.889, 6: 0.811, 11: 0.901}
)


# -------------------------------------------------------------------------
# Pectoral fins draped against the curved flanks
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
        s0 = operculum(d0) - 3.1 + 1.12 * sin(PI * u)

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
        half = 0.068 + 1.41 * (1.0 - v) ** 2.21 + 0.031 * ray_ridge
        camber = bow ** 0.91
        emerge = smooth(0.018, 0.226, v)

        if side > 0:
            lift = (
                -2.55 * (1.0 - emerge)
                + 0.36 * emerge
                + (1.09 + fold) * camber
                + 0.14 * v
                + 0.28 * sin(5.73 * PI * u + 0.25) * v
                + 0.12 * ray_ridge * emerge
            )

            z = base + lift
        else:
            z = max(
                half + 0.014,
                base - 0.62 - 0.20 * camber + 0.075 * ripple
            )

            z += 1.16 * (1.0 - smooth(0.0, 0.18, v))

        z = max(half + 0.014, z)

        ray = ray_id + 0.071 * sin(ray_id * 5.1 + side)
        web = (ray, web_v, max(0.0, min(ray_id, count - 1 - ray_id)))
        tissue = (smooth(0.055, 0.42, v), 0.0, 1.0)

        return (
            vertex(s, d, z + half, web=web, tissue=tissue),
            vertex(s, d, z - half, web=web, tissue=tissue)
        )

    build_fin_sheet(count, v_steps, sample, cuts)

for side in (1, -1):
    build_pectoral(side)


# -------------------------------------------------------------------------
# Paired slender pelvic fins following the throat and abdomen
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
        half = 0.064 + 0.74 * (1.0 - v) ** 1.96 + 0.023 * ray_ridge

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

        ray = ray_id + 0.048 * sin(ray_id * 3.46 + side)
        web = (ray, web_v, max(0.0, min(ray_id, count - 1 - ray_id)))
        tissue = (smooth(0.045, 0.39, v), 1.0, 1.0)

        return (
            vertex(s, d, z + half, web=web, tissue=tissue),
            vertex(s, d, z - half, web=web, tissue=tissue)
        )

    build_fin_sheet(count, v_steps, sample, cuts)

for side in (1, -1):
    build_pelvic(side)


# -------------------------------------------------------------------------
# Single soft tapered chin barbel
# -------------------------------------------------------------------------

barbel = [
    (25.5, -32.0, 25.8, 1.02),
    (25.6, -33.9, 25.6, 0.91),
    (25.8, -35.9, 25.3, 0.78),
    (26.2, -37.8, 24.9, 0.65),
    (26.9, -39.6, 24.2, 0.54),
    (27.9, -41.2, 23.3, 0.44),
    (29.2, -42.6, 22.3, 0.35),
    (30.7, -43.7, 21.2, 0.26),
    (32.3, -44.4, 20.2, 0.17),
    (33.6, -44.6, 19.4, 0.085)
]

barbel_segments = 7
barbel_points = [Vector(item[:3]) for item in barbel]
barbel_rings = []

normal = Vector((0.0, 0.0, 1.0))

for i, point in enumerate(barbel):
    center = barbel_points[i]
    radius = point[3]

    tangent = (
        barbel_points[min(i + 1, len(barbel_points) - 1)]
        - barbel_points[max(i - 1, 0)]
    ).normalized()

    normal = (normal - tangent * normal.dot(tangent)).normalized()
    binormal = tangent.cross(normal).normalized()

    ring = []
    t = i / (len(barbel) - 1)

    for j in range(barbel_segments):
        angle = TAU * j / barbel_segments

        offset = radius * (
            normal * cos(angle)
            + binormal * sin(angle) * (0.93 + 0.04 * t)
        )

        p = center + offset
        ring.append(vertex(p.x, p.y, p.z, features=(t, 0.0, 0.0)))

    if barbel_rings:
        bridge(barbel_rings[-1], ring, BARBEL, closed=True)

    barbel_rings.append(ring)

start_barbel = vertex(25.4, -31.35, 25.9, features=(0.0, 0.0, 0.0))
end_barbel = vertex(33.86, -44.61, 19.24, features=(1.0, 0.0, 0.0))

for j in range(barbel_segments):
    k = (j + 1) % barbel_segments

    face((start_barbel, barbel_rings[0][k], barbel_rings[0][j]), BARBEL)
    face((end_barbel, barbel_rings[-1][j], barbel_rings[-1][k]), BARBEL)


# -------------------------------------------------------------------------
# Consistent winding and outward orientation for every closed component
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

    if volume < 0.0:
        for fi in component:
            faces[fi] = faces[fi][::-1]


# -------------------------------------------------------------------------
# Real-world dimensions, contact plane and final joined mesh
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
    ("Dermis", dermis_values)
):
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
