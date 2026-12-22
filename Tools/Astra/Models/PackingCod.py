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
sqrt = math.sqrt
exp = math.exp
Vector = mathutils.Vector

# Anatomical dimensions in millimetres.
# s increases from the snout toward the tail.
# d increases from the belly toward the dorsal margin.

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

def lerp(a, b, t):
    return a + (b - a) * t

def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)

def gauss(x, w):
    return exp(-(x / w) ** 2)

def curve(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    n = len(points)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    m = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    slopes = [m[0]]

    for i in range(1, n - 1):
        a, b = m[i - 1], m[i]
        if a * b <= 0.0:
            slopes.append(0.0)
        else:
            w1 = 2.0 * h[i] + h[i - 1]
            w2 = h[i] + 2.0 * h[i - 1]
            slopes.append((w1 + w2) / (w1 / a + w2 / b))
    slopes.append(m[-1])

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
    # Station, dorsal depth, belly depth, half breadth, resting centre height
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
    (0, -6.9), (8, -8.8), (18, -11.8), (30, -15.4),
    (43, -18.2), (54, -19.3), (61, -19.1), (68, -16.8),
    (78, -11.0), (96, -4.0), (118, 0.0), (480, 0.0)
])

lateral = curve([
    (0, 10.2), (60, 12.0), (90, 14.0), (112, 16.4),
    (134, 19.2), (153, 20.0), (171, 18.6), (190, 15.4),
    (214, 10.0), (237, 6.3), (263, 4.1), (290, 3.1),
    (330, 2.5), (370, 1.9), (404, 1.3), (434, 0.7), (480, 0.0)
])

operculum = curve([
    (-42, 78.0), (-38, 89.0), (-33, 102.5),
    (-26, 114.7), (-17, 123.0), (-8, 127.3),
    (1, 129.0), (10, 127.3), (18, 123.1),
    (25, 116.0), (31, 107.4), (36, 97.3), (41, 85.0)
])

EYE_S = 48.6
EYE_D = 15.9

def eye_radius(s, d):
    return math.hypot((s - EYE_S) * 0.984, (d - EYE_D) * 1.038)

def radial(s, d):
    middle = 0.5 * (D(s) - V(s))
    radius = 0.5 * (D(s) + V(s))
    return clamp((d - middle) / max(0.001, radius), -1.0, 1.0)

def bare_breadth(s, d):
    u = radial(s, d)
    shape = max(0.0, 1.0 - u * u)
    power = 0.474 + 0.071 * smooth(220.0, 407.0, s)
    cheek = 0.036 * gauss(s - 77.0, 30.0) * gauss(d + 6.0, 19.0)
    loin = 0.025 * gauss(s - 170.0, 68.0) * gauss(u - 0.38, 0.33)
    return W(s) * shape ** power * (
        1.0 + 0.072 * u - 0.043 * u * u + cheek + loin
    )

def breadth(s, d, socket=True):
    w = bare_breadth(s, d)
    if w < 0.000001:
        return 0.0
    u = radial(s, d)
    gate = smooth(0.0, 5.0, w) * (1.0 - abs(u) ** 8)
    relief = 0.0

    if s < 80.0:
        m = d - mouth(s)
        jaw = (1.0 - smooth(52.0, 68.0, s)) * smooth(0.0, 6.0, s)
        relief += jaw * (
            -1.65 * gauss(m, 0.95)
            + 0.93 * gauss(m - 1.77, 1.40)
            + 0.47 * gauss(m + 1.9, 1.38)
            + 0.86 * gauss(m + 6.6, 3.30)
            - 0.42 * gauss(m + 10.4, 2.4)
        )
        relief -= 0.62 * gauss(s - 29.5, 7.8) * gauss(d - 6.6, 4.0)
        if socket:
            r = eye_radius(s, d)
            relief += (
                -2.12 * (1.0 - smooth(7.4, 10.8, r))
                + 0.39 * gauss(r - 11.4, 1.85)
            )

    if 56.0 < s < 145.0:
        g = s - operculum(d)
        relief -= (
            0.50 * gauss(g - 0.4, 2.9)
            * smooth(-40, -28, d) * (1.0 - smooth(28, 39, d))
        )
        relief += 0.78 * gauss(s - 78, 20) * gauss(d + 10, 15)

    if s > 95.0:
        relief += (
            0.15 * gauss(d - lateral(s), 1.50)
            * smooth(95, 128, s) * (1.0 - smooth(408, 431, s))
        )

    return max(0.0, w + relief * gate)

def lower_clearance(s, d):
    orbit = 1.1 * (1.0 - smooth(11.0, 17.5, eye_radius(s, d)))
    fin = (
        1.24 * smooth(98, 122, s) * (1.0 - smooth(178, 210, s))
        * smooth(-35, -19, d) * (1.0 - smooth(7, 19, d))
    )
    cheek = (
        0.95 * smooth(65, 87, s) * (1.0 - smooth(122, 138, s))
        * smooth(-37, -29, d) * (1.0 - smooth(25, 35, d))
    )
    return max(orbit, fin, cheek)

def surface(s, d, side, socket=True):
    w = breadth(s, d, socket)
    return H(s) + w if side > 0 else max(lower_clearance(s, d), H(s) - w)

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
        self.out = self.node('ShaderNodeOutputMaterial')
        self.links.new(self.bsdf.outputs['BSDF'], self.out.inputs['Surface'])
        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind):
        n = self.nodes.new(kind)
        k = self.count
        self.count += 1
        n.location = ((k % 13) * 210 - 2000, -(k // 13) * 235)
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
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], x)
        self.put(n.inputs[2], y)
        return n.outputs[0]

    def tint(self, color, factor):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[1], color)
        self.put(n.inputs[2], self.combine(factor, factor, factor))
        return n.outputs[0]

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
        self.bsdf.location = (1150, 260)
        self.out.location = (1480, 260)


def ray_fields(a, p, ray, v):
    grain = a.noise(p, 0.58, 2.2, 0.55)
    wandering = a.noise(p, 0.093, 2.6, 0.57, 0.13)
    phase = a.add(ray, a.mad(wandering, 0.20, -0.10))
    phase = a.add(phase, a.mad(grain, 0.057, -0.0285))
    wave = a.math('COSINE', a.mul(phase, TAU))
    ridge = a.ramp(wave, 0.39, 0.989)
    broad = a.ramp(wave, -0.74, 0.97)
    branch_phase = a.add(a.mul(phase, 2.0), a.mul(wandering, 0.19))
    split = a.math('COSINE', a.mul(branch_phase, TAU))
    branch = a.mul(a.ramp(split, 0.49, 0.99), a.ramp(v, 0.38, 0.91))
    rays = a.maximum(ridge, a.mul(branch, 0.56))
    rays = a.mul(rays, a.ramp(wandering, 0.15, 0.85, 0.61, 1.0))
    return rays, broad, grain


def make_body_material():
    a = Shader("PackingCod | Atlantic cod skin and caudal fan")
    p = a.attr("Anatomy")
    s, d, depth = a.split(p)
    tone, ll_distance, mouth_distance = a.split(a.attr("SkinField"))
    gdist, plate, rim_distance = a.split(a.attr("Features"))
    ray, tail_v, edge = a.split(a.attr("Web"))

    macro = a.noise(p, 0.022, 4.5, 0.63, 0.35)
    clouds = a.noise(p, 0.069, 3.8, 0.63, 0.41)
    fleck = a.noise(p, 0.26, 2.7, 0.58, 0.17)
    fine = a.noise(p, 1.62, 2.1, 0.55)

    irregular = a.add(
        tone,
        a.add(a.mad(macro, 0.34, -0.17), a.mad(clouds, 0.19, -0.095))
    )

    belly = a.mix(
        rgb(0.475, 0.440, 0.345),
        rgb(0.750, 0.692, 0.535),
        a.ramp(macro, 0.17, 0.83)
    )
    flank = a.mix(
        rgb(0.156, 0.160, 0.096),
        rgb(0.360, 0.326, 0.198),
        a.ramp(clouds, 0.16, 0.82)
    )
    dorsum = a.mix(
        rgb(0.033, 0.049, 0.022),
        rgb(0.134, 0.129, 0.061),
        a.ramp(macro, 0.17, 0.83)
    )

    color = a.mix(belly, flank, a.ramp(irregular, -0.76, -0.035))
    color = a.mix(color, dorsum, a.ramp(irregular, -0.09, 0.77))
    color = a.tint(color, a.mad(clouds, 0.54, 0.735))

    # Low-frequency olive-brown marbling continues beneath the freckles.
    cloud_mask = a.mul(
        a.inv(a.ramp(clouds, 0.28, 0.54)),
        a.ramp(irregular, -0.48, 0.28)
    )
    color = a.mix(color, rgb(0.063, 0.050, 0.021), a.mul(cloud_mask, 0.31))

    distortion = a.noise(p, 0.117, 2.7, 0.61, 0.20, True)
    warp = a.vmul(distortion, (3.2, 2.7, 2.4))
    spots_p = a.vector('ADD', p, warp)
    spots_p = a.vmul(spots_p, (0.89, 1.07, 0.98))

    large = a.cells(spots_p, 0.113)
    small = a.cells(spots_p, 0.216)
    pepper = a.cells(p, 0.485)

    large = a.add(large, a.mad(fleck, 0.207, -0.1035))
    small = a.add(small, a.mad(fine, 0.125, -0.0625))

    large = a.inv(a.ramp(large, 0.107, 0.382))
    small = a.inv(a.ramp(small, 0.083, 0.33))
    pepper = a.inv(a.ramp(pepper, 0.063, 0.228))

    large = a.mul(large, a.ramp(clouds, 0.17, 0.68, 0.38, 1.0))
    small = a.mul(small, a.ramp(fleck, 0.11, 0.77, 0.27, 0.96))
    pigment = a.ramp(irregular, -0.54, 0.16)
    pigment = a.mul(pigment, a.ramp(s, 5.0, 113.0, 0.58, 1.0))

    spots = a.mul(a.maximum(large, small), pigment)
    spot_color = a.mix(
        rgb(0.017, 0.011, 0.005),
        rgb(0.076, 0.046, 0.017),
        a.ramp(fleck, 0.14, 0.83)
    )
    color = a.mix(color, spot_color, a.mul(spots, 0.94))
    color = a.mix(
        color, rgb(0.040, 0.027, 0.010),
        a.mul(a.mul(pepper, pigment), 0.43)
    )

    ventral_jaw = a.mul(
        a.inv(a.ramp(s, 35.0, 107.0)),
        a.inv(a.ramp(tone, -0.76, -0.18))
    )
    color = a.mix(color, rgb(0.390, 0.284, 0.183), a.mul(ventral_jaw, 0.27))

    # Lateral line with softly feathered margins and slight raised relief.
    ll = a.add(ll_distance, a.mad(fleck, 0.46, -0.23))
    ll = a.absolute(ll)
    line_width = a.ramp(s, 145, 408, 1.10, 0.63)
    ld = a.math('DIVIDE', ll, line_width)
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

    # Soft occlusion under the overlapping operculum.
    g = a.add(gdist, a.mad(fleck, 0.45, -0.225))
    ggate = a.mul(a.ramp(d, -40.0, -29.0), a.inv(a.ramp(d, 29.0, 39.0)))
    ggate = a.mul(ggate, a.inv(plate))
    gshadow = a.mul(
        a.inv(a.ramp(a.absolute(a.sub(g, 0.88)), 0.10, 4.3)), ggate
    )
    color = a.mix(color, rgb(0.040, 0.031, 0.015), a.mul(gshadow, 0.52))

    plate_field = a.mul(plate, a.ramp(rim_distance, 0.0, 6.0))
    plate_rim = a.mul(plate, a.inv(a.ramp(rim_distance, 0.08, 1.30)))
    color = a.mix(color, rgb(0.294, 0.265, 0.151), a.mul(plate_field, 0.075))
    color = a.mix(color, rgb(0.124, 0.098, 0.053), a.mul(plate_rim, 0.28))

    fan_angle = a.math('ARCTAN2', a.add(d, 5.0), a.sub(s, 63.5))
    fan_wave = a.math(
        'SINE', a.add(a.mul(fan_angle, 27.5), a.mul(macro, 4.3))
    )
    fan = a.mul(a.mad(fan_wave, 0.5, 0.5), plate_field)

    preopercle = a.ellipse(s, d, 63.0, -2.0, 36.8, 30.0)
    preopercle = a.inv(
        a.ramp(a.absolute(a.sub(preopercle, 1.0)), 0.012, 0.105)
    )
    preopercle = a.mul(preopercle, a.ramp(s, 73.0, 91.0))
    preopercle = a.mul(preopercle, a.inv(a.ramp(s, 99.0, 111.0)))
    color = a.tint(color, a.mad(preopercle, -0.105, 1.0))

    # Closed mouth, fleshy upper lip and underlying mandibular ridge.
    mouth_gate = a.inv(a.ramp(s, 54.0, 67.0))
    m = a.add(mouth_distance, a.mad(fleck, 0.27, -0.135))
    ma = a.absolute(m)
    lip = a.mul(a.inv(a.ramp(ma, 0.56, 2.84)), mouth_gate)
    upper_lip = a.mul(
        a.inv(a.ramp(a.absolute(a.sub(m, 1.42)), 0.09, 1.22)),
        mouth_gate
    )
    lower_bone = a.mul(
        a.inv(a.ramp(a.absolute(a.add(m, 5.7)), 0.27, 3.2)),
        mouth_gate
    )
    seam = a.mul(a.inv(a.ramp(ma, 0.11, 0.88)), mouth_gate)

    color = a.mix(color, rgb(0.217, 0.137, 0.075), a.mul(lip, 0.59))
    color = a.mix(color, rgb(0.404, 0.318, 0.190), a.mul(upper_lip, 0.45))
    color = a.mix(color, rgb(0.546, 0.469, 0.323), a.mul(lower_bone, 0.23))
    color = a.mix(color, rgb(0.014, 0.008, 0.004), a.mul(seam, 0.96))

    # Paired nasal openings and the recessed orbital margin.
    n1 = a.ellipse(s, d, 26.3, 6.35, 1.84, 1.19)
    n2 = a.ellipse(s, d, 30.5, 7.82, 1.10, 1.42)
    nostril_dist = a.minimum(n1, n2)
    nostril = a.inv(a.ramp(nostril_dist, 0.24, 1.16))
    nasal_rim = a.inv(
        a.ramp(a.absolute(a.sub(nostril_dist, 1.13)), 0.05, 0.55)
    )
    color = a.mix(color, rgb(0.025, 0.017, 0.008), a.mul(nostril, 0.94))
    color = a.mix(color, rgb(0.251, 0.181, 0.094), a.mul(nasal_rim, 0.29))

    orbital = a.ellipse(s, d, EYE_S, EYE_D, 10.85, 10.15)
    socket = a.inv(a.ramp(orbital, 0.87, 1.28))
    color = a.mix(color, rgb(0.037, 0.030, 0.014), a.mul(socket, 0.69))

    # The caudal peduncle and fin share the same continuous surface.
    tail_gate = a.ramp(
        a.add(s, a.mul(a.absolute(tone), 11.0)), 405.0, 438.0
    )
    rays, ray_soft, web_grain = ray_fields(a, p, ray, tail_v)

    web = a.mix(
        rgb(0.058, 0.071, 0.036),
        rgb(0.206, 0.201, 0.121),
        a.ramp(clouds, 0.17, 0.80)
    )
    web = a.mix(web, rgb(0.184, 0.200, 0.126), a.mul(tail_v, 0.45))
    web = a.mix(web, rgb(0.038, 0.027, 0.012), a.mul(small, 0.54))
    web = a.mix(web, rgb(0.316, 0.291, 0.171), a.mul(ray_soft, 0.13))
    web = a.mix(web, rgb(0.345, 0.318, 0.190), a.mul(rays, 0.26))
    web = a.tint(web, a.mad(web_grain, 0.21, 0.897))
    web_rim = a.ramp(tail_v, 0.90, 1.0)
    web = a.mix(web, rgb(0.308, 0.306, 0.206), a.mul(web_rim, 0.19))
    color = a.mix(color, web, tail_gate)

    # Fine scale boundaries are confined to the normal channel.
    scales_p = a.vmul(p, (0.91, 1.23, 1.13))
    scale_edge = a.cells(scales_p, 0.68, True, 0.48)
    scales = a.ramp(scale_edge, 0.013, 0.162)
    scale_gate = a.mul(
        a.ramp(s, 63.0, 137.0, 0.045, 1.0),
        a.ramp(tone, -0.98, -0.39, 0.38, 1.0)
    )
    scale_gate = a.mul(scale_gate, a.inv(tail_gate))
    scales = a.mul(scales, scale_gate)
    fine_height = a.add(a.mul(scales, 0.78), a.mul(fine, 0.22))
    normal = a.bump(fine_height, 0.000058, 0.36)

    relief = a.add(a.mul(clouds, 0.19), a.mul(fleck, 0.105))
    relief = a.add(relief, a.mul(line, 0.78))
    relief = a.add(relief, a.mul(fan, 0.17))
    relief = a.add(relief, a.mul(upper_lip, 0.54))
    relief = a.add(relief, a.mul(lower_bone, 0.31))
    relief = a.sub(relief, a.mul(seam, 0.65))
    relief = a.sub(relief, a.mul(nostril, 0.75))
    relief = a.add(relief, a.mul(nasal_rim, 0.24))
    relief = a.add(relief, a.mul(a.mul(rays, tail_gate), 0.53))
    normal = a.bump(relief, 0.00027, 0.46, normal)

    slime = a.noise(p, 0.043, 3.4, 0.59, 0.14)
    rough = a.add(a.mad(slime, 0.105, 0.108), a.mul(fine, 0.031))
    rough = a.add(rough, a.mul(seam, 0.055))
    rough = a.add(rough, a.mul(gshadow, 0.032))
    rough = a.add(rough, a.mul(tail_gate, 0.024))

    a.finish(color, 0.0, rough, normal)
    return a.index


def make_eye_material():
    a = Shader("PackingCod | Recessed clear eye")
    p = a.attr("Anatomy")
    ex, ey, radius = a.split(a.attr("Features"))
    direction = a.vector('NORMALIZE', a.combine(ex, ey, 0.0))
    striae = a.noise(direction, 31.0, 2.7, 0.56, 0.11)
    grain = a.noise(p, 1.73, 2.2, 0.55)
    mottled = a.noise(p, 0.47, 2.8, 0.59, 0.20)

    r = a.add(radius, a.mad(mottled, 0.22, -0.11))
    pupil = a.inv(a.ramp(r, 6.53, 6.80))
    outer = a.inv(a.ramp(r, 8.43, 8.89))
    cornea = a.inv(a.ramp(r, 9.11, 10.20))

    iris = a.mix(
        rgb(0.059, 0.050, 0.020),
        rgb(0.409, 0.295, 0.093),
        a.ramp(striae, 0.16, 0.84)
    )
    iris = a.mix(iris, rgb(0.234, 0.232, 0.117), a.mul(mottled, 0.49))
    inner = a.inv(a.ramp(a.absolute(a.sub(r, 6.97)), 0.03, 0.30))
    iris = a.mix(iris, rgb(0.501, 0.355, 0.110), a.mul(inner, 0.51))
    iris = a.tint(iris, a.mad(grain, 0.24, 0.88))

    limbus = a.mix(rgb(0.009, 0.011, 0.005), rgb(0.040, 0.034, 0.014), grain)
    lid = a.mix(rgb(0.052, 0.043, 0.019), rgb(0.149, 0.122, 0.063), mottled)
    color = a.mix(lid, limbus, cornea)
    color = a.mix(color, iris, outer)
    color = a.mix(color, rgb(0.0015, 0.0020, 0.0018), pupil)

    metallic = a.mul(a.mul(outer, a.inv(pupil)), 0.37)
    rough = a.add(0.066, a.mul(grain, 0.021))
    rough = a.add(rough, a.mul(a.inv(cornea), 0.128))

    a.finish(color, metallic, rough)
    return a.index


def make_fin_material(name, kind):
    a = Shader(name)
    p = a.attr("Anatomy")
    ray, v, edge = a.split(a.attr("Web"))
    tone, ll, unused = a.split(a.attr("SkinField"))
    broad = a.noise(p, 0.053, 3.8, 0.62, 0.34)
    pigment = a.noise(p, 0.177, 3.0, 0.61, 0.23)
    rays, soft, grain = ray_fields(a, p, ray, v)

    if kind == 'pelvic':
        dark = rgb(0.235, 0.201, 0.122)
        light = rgb(0.505, 0.461, 0.308)
        membrane = rgb(0.439, 0.420, 0.298)
        bone = rgb(0.615, 0.556, 0.368)
        spot_strength = 0.07
        ray_strength = 0.32
    elif kind == 'pectoral':
        dark = rgb(0.055, 0.063, 0.029)
        light = rgb(0.208, 0.201, 0.109)
        membrane = rgb(0.176, 0.188, 0.115)
        bone = rgb(0.300, 0.276, 0.157)
        spot_strength = 0.39
        ray_strength = 0.27
    elif kind == 'anal':
        dark = rgb(0.128, 0.132, 0.068)
        light = rgb(0.322, 0.298, 0.163)
        membrane = rgb(0.234, 0.251, 0.169)
        bone = rgb(0.406, 0.376, 0.238)
        spot_strength = 0.26
        ray_strength = 0.31
    else:
        dark = rgb(0.033, 0.045, 0.019)
        light = rgb(0.156, 0.148, 0.069)
        membrane = rgb(0.136, 0.155, 0.088)
        bone = rgb(0.241, 0.220, 0.115)
        spot_strength = 0.60
        ray_strength = 0.27

    color = a.mix(dark, light, a.ramp(broad, 0.16, 0.82))
    web = a.mul(a.ramp(v, 0.04, 0.93), a.inv(a.mul(soft, 0.23)))
    color = a.mix(color, membrane, a.mul(web, 0.68))
    color = a.tint(color, a.mad(pigment, 0.44, 0.779))

    cells = a.cells(p, 0.164)
    dots = a.inv(a.ramp(a.add(cells, a.mad(grain, 0.143, -0.0715)), 0.08, 0.348))
    dots = a.mul(dots, a.ramp(pigment, 0.15, 0.72, 0.35, 1.0))
    color = a.mix(color, rgb(0.027, 0.019, 0.007), a.mul(dots, spot_strength))

    color = a.mix(color, bone, a.mul(soft, 0.105))
    color = a.mix(color, bone, a.mul(rays, ray_strength))

    margin = a.maximum(a.ramp(v, 0.90, 1.0), a.inv(a.ramp(edge, 0.0, 0.53)))
    color = a.mix(color, rgb(0.282, 0.275, 0.177), a.mul(margin, 0.17))
    color = a.tint(color, a.mad(grain, 0.18, 0.91))

    if kind == 'pectoral':
        attachment = a.inv(a.ramp(v, 0.025, 0.29))
        root_color = a.mix(
            rgb(0.205, 0.189, 0.108),
            rgb(0.325, 0.285, 0.173), broad
        )
        color = a.mix(color, root_color, a.mul(attachment, 0.46))

    if kind == 'anal':
        root = a.inv(a.ramp(v, 0.0, 0.24))
        color = a.mix(color, rgb(0.328, 0.299, 0.199), a.mul(root, 0.39))

    height = a.add(a.mul(soft, 0.40), a.mul(rays, 0.50))
    height = a.add(height, a.mul(grain, 0.10))
    normal = a.bump(height, 0.000145, 0.45)
    rough = a.add(a.mad(broad, 0.086, 0.137), a.mul(grain, 0.035))
    rough = a.sub(rough, a.mul(rays, 0.021))

    a.finish(color, 0.0, rough, normal)
    return a.index


def make_barbel_material():
    a = Shader("PackingCod | Pale chin barbel")
    p = a.attr("Anatomy")
    t, unused1, unused2 = a.split(a.attr("Features"))
    grain = a.noise(p, 0.52, 2.5, 0.58)
    color = a.mix(
        rgb(0.351, 0.283, 0.173),
        rgb(0.659, 0.595, 0.420),
        a.ramp(t, 0.01, 0.79)
    )
    color = a.tint(color, a.mad(grain, 0.20, 0.90))
    a.finish(color, 0.0, a.mad(grain, 0.043, 0.145),
             a.bump(grain, 0.000025, 0.22))
    return a.index


SKIN = make_body_material()
EYE = make_eye_material()
DORSAL = make_fin_material("PackingCod | Dorsal membranes", 'dorsal')
ANAL = make_fin_material("PackingCod | Anal membranes", 'anal')
PECTORAL = make_fin_material("PackingCod | Pectoral membranes", 'pectoral')
PELVIC = make_fin_material("PackingCod | Pelvic membranes", 'pelvic')
BARBEL = make_barbel_material()


# -------------------------------------------------------------------------
# Indexed geometry and anatomical data
# -------------------------------------------------------------------------

verts = []
faces = []
material_ids = []
smooth_flags = []
anatomy_values = []
skin_values = []
feature_values = []
web_values = []

def vertex(s, d, z, form=None, features=None, web=None):
    z = max(0.0, z)
    idx = len(verts)
    verts.append((spine(s) - d, s - 240.0, z))
    anatomy_values.append((s, d, z - H(s)))
    skin_values.append(form_field(s, d) if form is None else form)
    feature_values.append(
        (s - operculum(d), 0.0, 0.0) if features is None else features
    )
    web_values.append((0.0, 0.0, 0.0) if web is None else web)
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

def bridge(row_a, row_b, mat, closed=False, reverse=False, smooth_face=True):
    assert len(row_a) == len(row_b)
    count = len(row_a)
    for j in range(count if closed else count - 1):
        k = (j + 1) % count
        f = (row_a[j], row_a[k], row_b[k], row_b[j])
        face(f[::-1] if reverse else f, mat, smooth_face)

def solid_grid(layers, mat):
    top, bottom = layers
    rows, columns = len(top), len(top[0])

    for i in range(rows - 1):
        bridge(top[i], top[i + 1], mat)
        bridge(bottom[i], bottom[i + 1], mat, reverse=True)

    boundary = (
        [(i, 0) for i in range(rows)]
        + [(rows - 1, j) for j in range(1, columns)]
        + [(i, columns - 1) for i in range(rows - 2, -1, -1)]
        + [(0, j) for j in range(columns - 2, 0, -1)]
    )
    above = [top[i][j] for i, j in boundary]
    below = [bottom[i][j] for i, j in boundary]
    bridge(above, below, mat, closed=True, smooth_face=False)


# -------------------------------------------------------------------------
# Continuous sculpt from upper lip through the caudal edge
# -------------------------------------------------------------------------

stations = [
    0.0, 0.65, 2.0, 4.5, 8.0, 12.0, 17.0, 22.0,
    27.0, 32.0, 36.0, 39.0, 42.0, 45.0, 48.0, 51.0,
    54.0, 57.0, 60.0, 63.0, 67.0, 72.0, 78.0, 85.0,
    92.0, 99.0, 106.0, 113.0, 119.0, 124.0, 129.0,
    134.0, 141.0, 150.0, 160.0, 172.0, 185.0, 198.0,
    211.0, 225.0, 240.0, 255.0, 270.0, 285.0, 300.0,
    315.0, 330.0, 345.0, 358.0, 370.0, 380.0, 389.0,
    397.0, 404.0, 410.0, 416.0, 422.0, 429.0, 438.0,
    449.0, 459.0, 467.0, 474.0, 478.0, 480.0
]

levels = [
    -1.0, -0.963, -0.87, -0.735, -0.59, -0.445, -0.30,
    -0.19, -0.11, -0.055, -0.024, 0.0, 0.022, 0.052,
    0.097, 0.16, 0.24, 0.335, 0.43, 0.515, 0.59, 0.66,
    0.735, 0.81, 0.89, 0.95, 0.987, 1.0
]

nose = curve([
    (-1.0, 12.3), (-0.735, 9.4), (-0.445, 7.5),
    (-0.19, 6.4), (-0.11, 6.05), (-0.055, 5.78),
    (-0.024, 6.11), (0.0, 6.58), (0.022, 1.11),
    (0.052, 0.0), (0.097, 0.08), (0.16, 0.40),
    (0.335, 1.11), (0.59, 2.61), (0.81, 4.49), (1.0, 7.5)
])

tail_trim = curve([
    (0.0, 1.04), (0.20, 0.85), (0.42, 0.37),
    (0.62, 0.0), (0.74, 0.33), (0.84, 1.56),
    (0.92, 4.5), (0.97, 8.35), (1.0, 12.0)
])

tail_edge_s = []
for j in range(len(levels)):
    u = 2.0 * j / (len(levels) - 1) - 1.0
    value = 480.0 - tail_trim(abs(u))
    value += rng.uniform(-0.51, 0.23)
    tail_edge_s.append(min(480.0, value))

tail_edge_s[22] = 480.0
tail_ripple = [rng.uniform(-0.145, 0.145) for _ in levels]
tail_ray_offset = [rng.uniform(-0.075, 0.075) for _ in levels]
body = [[], []]

for i, station in enumerate(stations):
    upper, lower = [], []
    ordinary = smooth(62.0, 117.0, station)
    front_fade = (1.0 - clamp(station / 62.0)) ** 2
    top_d, bottom_d = D(station), -V(station)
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

        d = lerp(lip_d, regular_d, ordinary)
        s = station + front_fade * nose(q)
        h = H(station)
        w = breadth(station, d)

        if station >= 397.0:
            trim = 480.0 - tail_edge_s[j]
            s = station - trim * smooth(424.0, 480.0, station)
            d += (
                0.49 * sin(PI * tail_v) * (1.0 - abs(u))
                + 0.57 * u * sin(PI * tail_v)
            )

            fold = (
                0.55 * sin(3.15 * PI * u + 0.24)
                + 0.65 * u
                + tail_ripple[j]
            )
            h += tail_blend * (
                fold * (0.46 + 0.54 * tail_v)
                + 0.48 * sin(PI * tail_v)
            )

            section = max(0.0, 1.0 - cross * cross)
            caudal_stock = W(station) * section ** 0.69
            membrane = (
                0.13 + 0.33 * (1.0 - tail_v) ** 1.32
                + 0.05 * sin(4.5 * PI * u + 0.28) ** 2
            )
            membrane *= smooth(0.0, 0.125, 1.0 - abs(u))
            membrane *= 1.0 - smooth(478.0, 480.0, station)
            caudal_width = max(caudal_stock, membrane)
            w = lerp(w, caudal_width, smooth(397, 416, station))
            h = max(w + 0.025, h)

        border = (
            i == 0 or i == len(stations) - 1
            or j == 0 or j == len(levels) - 1
        )
        if border:
            w = 0.0

        if station < 75.0:
            seam_field = lerp(q * 32.5, d - mouth(s), ordinary)
        else:
            seam_field = d - mouth(s)

        form = form_field(station, d, seam_field)
        features = (s - operculum(d), 0.0, 0.0)
        web = (
            j * 0.81 + tail_ray_offset[j],
            tail_v,
            min(j, len(levels) - 1 - j)
        )

        if w == 0.0:
            idx = vertex(s, d, h, form, features, web)
            upper.append(idx)
            lower.append(idx)
        else:
            za = h + w
            zb = max(lower_clearance(s, d), h - w)
            upper.append(vertex(s, d, za, form, features, web))
            lower.append(vertex(s, d, zb, form, features, web))

    body[0].append(upper)
    body[1].append(lower)

for i in range(len(stations) - 1):
    bridge(body[0][i], body[0][i + 1], SKIN)
    bridge(body[1][i], body[1][i + 1], SKIN, reverse=True)


# -------------------------------------------------------------------------
# Broad, thin overlapping gill covers
# -------------------------------------------------------------------------

gill_rows = [
    -37.7, -35.1, -31.6, -27.1, -21.8, -15.8, -9.3,
    -2.8, 3.7, 9.8, 15.0, 19.9, 24.1, 27.9, 30.8, 32.8, 34.1
]
gill_columns = [0.0, 0.22, 0.46, 0.69, 0.86, 0.956, 1.0]

for side in (1, -1):
    layers = [[], []]

    for d0 in gill_rows:
        front, back = [], []
        end_s = operculum(d0)
        opening = (
            smooth(-40.0, -26.0, d0)
            * (1.0 - smooth(23.5, 37.3, d0))
        )
        origin = 62.0 + 0.014 * (d0 + 4.0) ** 2
        length = max(6.0, (end_s - origin) * (0.47 + 0.53 * opening))

        for t in gill_columns:
            s = end_s - length * (1.0 - t)
            d = d0 + 1.13 * sin(PI * t) * sin((d0 + 8.0) * 0.067)
            base = surface(s, d, side)
            emerge = smooth(0.055, 0.53, t)
            convexity = sin(PI * t) ** 0.88
            rolled = gauss(t - 0.933, 0.083)

            rise = (
                -1.12 * (1.0 - emerge)
                + opening * (
                    0.25 * emerge + 0.87 * convexity
                    + 0.58 * rolled + 0.35 * smooth(0.82, 1.0, t)
                )
                - 0.74 * (1.0 - opening)
            )
            thickness = 0.38 + 0.36 * (1.0 - t) + 0.12 * convexity

            if side > 0:
                za = base + rise
                zb = za - thickness
            else:
                za = max(0.035, base - rise * smooth(0, 4, base))
                zb = za + thickness

            features = (s - operculum(d), 1.0, end_s - s)
            front.append(vertex(s, d, za, form_field(s, d), features))
            back.append(vertex(s, d, zb, form_field(s, d), features))

        layers[0].append(front)
        layers[1].append(back)

    solid_grid(layers, SKIN)


# -------------------------------------------------------------------------
# Flush corneal discs with modeled curvature
# -------------------------------------------------------------------------

eye_segments = 32
eye_rings = [
    (3.40, 0.81),
    (6.60, 0.56),
    (8.35, 0.21),
    (9.13, -0.02),
    (9.83, -0.31),
    (10.46, -0.12),
    (11.34, -1.16)
]

for side in (1, -1):
    def eye_z(s, d, relief):
        ideal = H(s) + side * breadth(s, d, False)
        if side > 0:
            return ideal + relief
        return max(0.085, ideal - relief * 0.61)

    center_idx = vertex(
        EYE_S, EYE_D, eye_z(EYE_S, EYE_D, 0.91),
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
            z = eye_z(s, d, relief)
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
# Five separately rooted median fins
# -------------------------------------------------------------------------

def paired_curves(points):
    return (
        curve([(u, s) for u, s, d in points]),
        curve([(u, d) for u, s, d in points])
    )

def median_fin(sign, start, end, outline, count, material, phase, folding):
    end_s, end_d = paired_curves(outline)
    v_steps = [0.0, 0.082, 0.204, 0.385, 0.593, 0.775, 0.916, 1.0]
    spacing = [0.0]
    for i in range(1, count):
        spacing.append(spacing[-1] + rng.uniform(0.83, 1.18))
    spacing = [x / spacing[-1] for x in spacing]
    sheets = [[], []]

    for i, u in enumerate(spacing):
        s0 = lerp(start, end, u)
        base_d = D(s0) if sign > 0 else V(s0)
        d0 = base_d - 4.25
        s1 = end_s(u)
        d1 = end_d(u)

        ragged = rng.uniform(-0.92, 0.47)
        if i == 0 or i == count - 1:
            ragged *= 0.18
        if i % 4 == 2:
            ragged -= 0.38

        d1 += ragged
        s1 += rng.uniform(-0.39, 0.42)
        ray = i + rng.uniform(-0.075, 0.075)
        ray_fold = rng.uniform(-0.40, 0.40)
        upper, lower = [], []

        for v in v_steps:
            bow = sin(PI * v)
            lead = (1.0 - u) ** 4.3
            trailing = u ** 4.6

            s = lerp(s0, s1, v)
            s -= (3.9 * lead + 0.59) * bow
            s += 1.15 * trailing * bow
            depth = lerp(d0, d1, v)
            depth += (2.13 * lead + 0.55 - 0.76 * trailing) * bow
            d = sign * depth

            tip_z = (
                1.05 + 1.46 * (0.5 + 0.5 * cos(PI * u + phase))
                + 0.46 * sin(3.0 * PI * u + phase)
            )
            fall = v ** (1.30 - 0.16 * u)
            z = lerp(H(s), tip_z, fall * folding)
            z += (
                0.97 * bow
                + 0.82 * sin(2.65 * PI * u + phase) * v
                + ray_fold * v
                + 0.39 * sin(5.35 * PI * u + phase) * bow
            )

            half = lerp(0.91, 0.145, v ** 0.69)
            half += 0.14 * lead * (1.0 - v)
            z = max(half + 0.035, z)

            web = (ray, v, float(min(i, count - 1 - i)))
            upper.append(vertex(s, d, z + half, web=web))
            lower.append(vertex(s, d, z - half, web=web))

        sheets[0].append(upper)
        sheets[1].append(lower)

    solid_grid(sheets, material)


median_fin(
    1, 131.0, 192.0,
    [
        (0.00, 152.4, 67.0),
        (0.10, 159.3, 72.8),
        (0.24, 168.0, 76.5),
        (0.38, 176.4, 76.4),
        (0.53, 185.1, 72.5),
        (0.69, 193.3, 65.6),
        (0.83, 199.3, 56.6),
        (0.93, 202.3, 50.0),
        (1.00, 202.5, 45.7)
    ],
    16, DORSAL, 0.53, 0.93
)

median_fin(
    1, 209.0, 286.0,
    [
        (0.00, 225.8, 57.2),
        (0.12, 234.1, 61.6),
        (0.26, 245.5, 63.8),
        (0.42, 258.5, 62.5),
        (0.59, 272.1, 57.6),
        (0.75, 284.1, 50.6),
        (0.89, 293.6, 41.3),
        (0.96, 297.2, 35.5),
        (1.00, 297.5, 31.0)
    ],
    19, DORSAL, 1.58, 0.97
)

median_fin(
    1, 305.0, 376.0,
    [
        (0.00, 321.6, 40.8),
        (0.13, 330.8, 45.0),
        (0.28, 341.8, 46.3),
        (0.46, 354.7, 44.1),
        (0.64, 368.0, 38.5),
        (0.80, 379.7, 31.0),
        (0.92, 386.9, 23.5),
        (1.00, 389.1, 17.0)
    ],
    17, DORSAL, 2.50, 0.985
)

median_fin(
    -1, 201.0, 283.0,
    [
        (0.00, 216.7, 57.3),
        (0.13, 226.7, 61.4),
        (0.27, 238.4, 62.8),
        (0.44, 252.0, 60.3),
        (0.62, 267.0, 54.4),
        (0.79, 281.7, 46.1),
        (0.92, 292.1, 37.7),
        (1.00, 295.3, 30.5)
    ],
    17, ANAL, 2.95, 0.975
)

median_fin(
    -1, 302.5, 374.0,
    [
        (0.00, 318.4, 38.4),
        (0.13, 328.2, 42.4),
        (0.29, 340.0, 43.6),
        (0.47, 353.4, 41.5),
        (0.66, 367.2, 35.7),
        (0.82, 379.3, 28.0),
        (0.94, 385.8, 20.8),
        (1.00, 386.7, 15.9)
    ],
    16, ANAL, 0.24, 0.99
)


# -------------------------------------------------------------------------
# Pectoral fins conforming to the convex flank
# -------------------------------------------------------------------------

pectoral_s, pectoral_d = paired_curves([
    (0.00, 182.8, 6.2),
    (0.09, 193.7, 4.1),
    (0.19, 199.1, 0.1),
    (0.30, 199.4, -4.8),
    (0.44, 193.3, -11.3),
    (0.60, 182.4, -17.3),
    (0.75, 169.2, -22.0),
    (0.89, 155.5, -24.5),
    (1.00, 143.5, -24.2)
])

pectoral_count = 16
pectoral_steps = [0.0, 0.070, 0.18, 0.35, 0.56, 0.755, 0.91, 1.0]

for side in (1, -1):
    sheets = [[], []]

    for i in range(pectoral_count):
        u = i / (pectoral_count - 1)
        d0 = lerp(5.3, -17.7, u)
        s0 = operculum(d0) - 3.1 + 1.06 * sin(PI * u)
        s1 = pectoral_s(u) + rng.uniform(-0.65, 0.43)
        d1 = pectoral_d(u) + rng.uniform(-0.49, 0.40)
        if side < 0:
            s1 -= 5.1 + 1.8 * u
            d1 -= 4.2 + 2.0 * u

        fold = 0.39 * sin(3.8 * PI * u + 0.25)
        fold += rng.uniform(-0.13, 0.13)
        ray = i + rng.uniform(-0.073, 0.073)
        upper, lower = [], []

        for v in pectoral_steps:
            s = lerp(s0, s1, v) + 1.2 * sin(PI * v)
            d = lerp(d0, d1, v)
            d += (1.67 - 1.39 * u) * sin(PI * v)
            base = surface(s, d, side)

            half = lerp(0.74, 0.135, v ** 0.71)
            camber = sin(PI * v) ** 0.83
            emerge = smooth(0.015, 0.205, v)
            lift = (
                -1.83 * (1.0 - emerge)
                + 0.42 * emerge
                + (1.08 + fold) * camber
                + 0.12 * v
            )

            if side > 0:
                z = base + lift
            else:
                z = max(half + 0.015, base - 0.54 - 0.24 * camber)
                z += 0.85 * (1.0 - smooth(0.0, 0.13, v))

            web = (ray, v, float(min(i, pectoral_count - 1 - i)))
            upper.append(vertex(s, d, z + half, web=web))
            lower.append(vertex(s, d, z - half, web=web))

        sheets[0].append(upper)
        sheets[1].append(lower)

    solid_grid(sheets, PECTORAL)


# -------------------------------------------------------------------------
# Paired throat fins, the lower one pressed against the resting plane
# -------------------------------------------------------------------------

pelvic_count = 8
pelvic_steps = [0.0, 0.115, 0.285, 0.49, 0.69, 0.87, 1.0]

pelvic_length = curve([
    (0.0, 51.0), (0.14, 54.0), (0.30, 50.4),
    (0.52, 42.0), (0.77, 33.8), (1.0, 25.5)
])

for side in (1, -1):
    sheets = [[], []]

    for i in range(pelvic_count):
        u = i / (pelvic_count - 1)
        s0 = 94.0 + 8.4 * u
        s1 = s0 + pelvic_length(u) + rng.uniform(-0.60, 0.43)
        if side < 0:
            s1 -= 3.1

        upper, lower = [], []
        ray = i + rng.uniform(-0.06, 0.06)

        for v in pelvic_steps:
            s = lerp(s0, s1, v)
            middle = 0.5 * (D(s) - V(s))
            radius = 0.5 * (D(s) + V(s))
            initial_angle = 0.54 + 0.245 * u
            final_angle = 0.105 + 0.27 * u
            angle = lerp(initial_angle, final_angle, v ** 0.90)
            base_d = middle - radius * cos(angle)
            emerge = smooth(0.0, 0.24, v)

            extension = (
                -1.45 * (1.0 - emerge)
                + (5.7 - 4.1 * u) * v ** 1.34
                + 0.57 * sin(PI * v)
            )
            if side < 0:
                extension += 2.0 * v

            d = base_d - extension * cos(angle)
            follow = surface(s, base_d, side)
            half = lerp(0.55, 0.12, v ** 0.72)
            pleat = 0.30 * sin(PI * v) * cos(3.0 * PI * u)

            if side > 0:
                z = follow + 0.44 * emerge + pleat
                z -= 1.52 * (1.0 - emerge)
                z -= (3.0 + 1.75 * (1.0 - u)) * v ** 2
            else:
                z = lerp(follow + 0.65 * (1.0 - emerge),
                         0.37 + 0.23 * u, v ** 0.80)
                z += 0.14 * sin(PI * v)

            z = max(half + 0.012, z)
            web = (ray, v, float(min(i, pelvic_count - 1 - i)))
            upper.append(vertex(s, d, z + half, web=web))
            lower.append(vertex(s, d, z - half, web=web))

        sheets[0].append(upper)
        sheets[1].append(lower)

    solid_grid(sheets, PELVIC)


# -------------------------------------------------------------------------
# Short, naturally curved single chin barbel
# -------------------------------------------------------------------------

barbel = [
    (26.1, -30.4, 25.6, 1.41),
    (26.3, -32.3, 25.4, 1.33),
    (26.6, -34.1, 25.1, 1.14),
    (27.1, -35.9, 24.7, 0.97),
    (27.9, -37.7, 24.1, 0.81),
    (29.0, -39.3, 23.3, 0.69),
    (30.4, -40.8, 22.4, 0.56),
    (31.9, -42.0, 21.4, 0.43),
    (33.5, -42.8, 20.4, 0.30),
    (34.5, -43.1, 19.7, 0.16)
]

barbel_segments = 8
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
        offset = radius * (normal * cos(angle) + binormal * sin(angle))
        p = center + offset
        ring.append(vertex(p.x, p.y, p.z, features=(t, 0.0, 0.0)))

    if barbel_rings:
        bridge(barbel_rings[-1], ring, BARBEL, closed=True)
    barbel_rings.append(ring)

start_barbel = vertex(25.9, -29.9, 25.7, features=(0.0, 0.0, 0.0))
end_barbel = vertex(34.8, -43.2, 19.5, features=(1.0, 0.0, 0.0))

for j in range(barbel_segments):
    k = (j + 1) % barbel_segments
    face((start_barbel, barbel_rings[0][k], barbel_rings[0][j]), BARBEL)
    face((end_barbel, barbel_rings[-1][j], barbel_rings[-1][k]), BARBEL)


# -------------------------------------------------------------------------
# Closed-shell orientation and scale verification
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
                assert flips[other] == expected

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

min_x = min(p[0] for p in verts)
max_x = max(p[0] for p in verts)
min_y = min(p[1] for p in verts)
max_y = max(p[1] for p in verts)
min_z = min(p[2] for p in verts)

center_x = 0.5 * (min_x + max_x)
center_y = 0.5 * (min_y + max_y)

assert abs(max_y - min_y - 480.0) < 0.0001
assert sum(len(f) - 2 for f in faces) <= 14000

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
    ("Web", web_values)
):
    attribute = mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT')
    attribute.data.foreach_set("vector", [c for triplet in values for c in triplet])

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 14000

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()
assert all(edge.is_manifold for edge in bm.edges)
bm.free()

fish = bpy.data.objects.new("PackingCod", mesh)
bpy.context.scene.collection.objects.link(fish)
fish.location = (0.0, 0.0, 0.0)
fish.rotation_euler = (0.0, 0.0, 0.0)
fish.scale = (1.0, 1.0, 1.0)
