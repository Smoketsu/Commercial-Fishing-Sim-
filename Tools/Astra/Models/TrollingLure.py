import bpy
import bmesh
import mathutils
import math
import random

random.seed(48329)

V = mathutils.Vector
X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))
TAU = 2.0 * math.pi
sin = math.sin
cos = math.cos
pi = math.pi
rng = random.Random(48329)

# Geometry is constructed in millimetres and converted to metres once.
vertices = []
faces = []
face_materials = []
face_weights = []
face_smooth = []
corner_normals = []
vertex_normals = {}
materials = []


def unit(v):
    v = V(v)
    return v.normalized() if v.length_squared > 1.0e-16 else Z.copy()


def vertex(p, normal=None):
    i = len(vertices)
    vertices.append(V(p))
    if normal is not None:
        vertex_normals[i] = unit(normal)
    return i


def triangle(a, b, c, material, weight=0.7, smooth=True, normals=None):
    faces.append((a, b, c))
    face_materials.append(material)
    face_weights.append(weight)
    face_smooth.append(smooth)
    if normals is not None:
        corner_normals.append(tuple(unit(n) for n in normals))
    elif smooth:
        corner_normals.append(tuple(vertex_normals.get(i) for i in (a, b, c)))
    else:
        corner_normals.append((None, None, None))


def bridge(a, b, material, weight=0.7, smooth=True):
    # Both sections wind clockwise when viewed along their travel direction.
    m, n = len(a), len(b)
    if m == 1:
        for j in range(n):
            triangle(a[0], b[j], b[(j + 1) % n],
                     material, weight, smooth)
        return
    if n == 1:
        for i in range(m):
            triangle(a[i], b[0], a[(i + 1) % m],
                     material, weight, smooth)
        return
    i = j = 0
    while i < m or j < n:
        ai = a[i % m]
        bj = b[j % n]
        if j == n or (i < m and (2 * i + 1) * n <= (2 * j + 1) * m):
            triangle(ai, bj, a[(i + 1) % m], material, weight, smooth)
            i += 1
        else:
            triangle(ai, bj, b[(j + 1) % n], material, weight, smooth)
            j += 1


def cap(section, material, front=False, weight=0.3):
    ids = list(section)
    if not front:
        ids.reverse()
    for i in range(1, len(ids) - 1):
        triangle(ids[0], ids[i], ids[i + 1], material, weight, False)


# -------------------------------------------------------------------------
# Procedural surface construction.
# All coordinates used by the material functions below are in millimetres.
# Only the four requested Principled inputs are driven.
# -------------------------------------------------------------------------

class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.index = len(materials)
        materials.append(self.mat)
        self.count = 0
        self.output = self.node('ShaderNodeOutputMaterial')
        self.bsdf = self.node('ShaderNodeBsdfPrincipled')
        self.links.new(self.bsdf.outputs['BSDF'], self.output.inputs['Surface'])
        tex = self.node('ShaderNodeTexCoord')
        self.p = self.vec('SCALE', tex.outputs['Object'], scale=1000.0)
        sep = self.node('ShaderNodeSeparateXYZ')
        self.feed(sep.inputs[0], self.p)
        self.x, self.y, self.z = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (-240 * (self.count % 12), -200 * (self.count // 12))
        self.count += 1
        return n

    def feed(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, V)):
            value = tuple(value)
            if socket.type == 'RGBA' and len(value) == 3:
                value = (*value, 1.0)
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None, clamp=False):
        n = self.node('ShaderNodeMath')
        n.operation = operation
        n.use_clamp = clamp
        self.feed(n.inputs[0], a)
        if b is not None:
            self.feed(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def vec(self, operation, a, b=None, scale=None):
        n = self.node('ShaderNodeVectorMath')
        n.operation = operation
        self.feed(n.inputs[0], a)
        if b is not None:
            self.feed(n.inputs[1], b)
        if scale is not None:
            self.feed(n.inputs['Scale'], scale)
        if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
            return n.outputs['Value']
        return n.outputs['Vector']

    def noise(self, scale, detail=3.0, rough=0.6, p=None, distortion=0.0):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self.feed(n.inputs['Vector'], self.p if p is None else p)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def remap(self, value, lo, hi, a=0.0, b=1.0, smooth=True):
        n = self.node('ShaderNodeMapRange')
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
        for k, val in enumerate((value, lo, hi, a, b)):
            self.feed(n.inputs[k], val)
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.feed(n.inputs[0], fac)
        self.feed(n.inputs[1], a)
        self.feed(n.inputs[2], b)
        return n.outputs['Color']

    def palette(self, value, stops):
        n = self.node('ShaderNodeValToRGB')
        cr = n.color_ramp
        cr.interpolation = 'EASE'
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (*stops[0][1], 1.0)
        cr.elements[1].position = stops[-1][0]
        cr.elements[1].color = (*stops[-1][1], 1.0)
        for pos, color in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = (*color, 1.0)
        self.feed(n.inputs[0], value)
        return n.outputs['Color']

    def distance2(self, a, b):
        return self.op('SQRT', self.add(self.mul(a, a), self.mul(b, b)))

    def finish(self, color, metallic, roughness, height=None,
               strength=0.2, distance=0.0001):
        self.feed(self.bsdf.inputs['Base Color'], color)
        self.feed(self.bsdf.inputs['Metallic'], metallic)
        self.feed(self.bsdf.inputs['Roughness'], roughness)
        if height is not None:
            bump = self.node('ShaderNodeBump')
            bump.inputs['Strength'].default_value = strength
            bump.inputs['Distance'].default_value = distance
            self.feed(bump.inputs['Height'], height)
            self.links.new(bump.outputs['Normal'], self.bsdf.inputs['Normal'])
        self.bsdf.location = (280, 0)
        self.output.location = (620, 0)
        return self.index


def head_material():
    s = Surface("Resin | worn vermilion and nacre", (0.73, 0.30, 0.23))
    fine = s.noise(2.6, 3.2, 0.66)
    grain = s.noise(0.39, 4.0, 0.63)
    cloud = s.noise(0.044, 4.0, 0.61, distortion=0.32)

    # Folded nacre platelets represented entirely by pigment and roughness.
    stretched = s.vec('MULTIPLY', s.p, (0.9, 0.31, 1.45))
    pearl = s.noise(0.18, 3.5, 0.55, stretched, 0.75)
    nacre = s.palette(pearl, [
        (0.20, (0.36, 0.40, 0.43)),
        (0.34, (0.55, 0.66, 0.65)),
        (0.43, (0.76, 0.75, 0.64)),
        (0.50, (0.76, 0.78, 0.77)),
        (0.57, (0.67, 0.65, 0.74)),
        (0.65, (0.64, 0.76, 0.75)),
        (0.79, (0.87, 0.82, 0.70)),
    ])
    red = s.palette(cloud, [
        (0.19, (0.195, 0.006, 0.008)),
        (0.42, (0.43, 0.012, 0.012)),
        (0.60, (0.61, 0.022, 0.014)),
        (0.84, (0.71, 0.052, 0.026)),
    ])
    red = s.mix(s.mul(pearl, 0.085), red, (0.82, 0.32, 0.22))

    paint_line = s.add(s.y, s.mul(s.z, 0.105))
    paint_line = s.add(paint_line, s.mul(s.sub(grain, 0.5), 0.72))
    nose_red = s.remap(paint_line, -137.8, -136.9, 1.0, 0.0)
    rear_red = s.remap(s.y, -85.0, -84.35)
    red_mask = s.maximum(nose_red, rear_red)
    color = s.mix(red_mask, nacre, red)

    radial = s.distance2(s.x, s.z)
    socket = s.distance2(s.add(s.y, 158.0), s.sub(s.z, 3.2))
    eye_edge = s.remap(s.absolute(s.sub(socket, 13.3)), 0.15, 3.3, 1, 0)
    rear_edge = s.remap(s.y, -83.0, -71.0)
    bore_edge = s.mul(s.remap(radial, 5.0, 12.0, 1, 0),
                      s.remap(s.y, -183, -176, 1, 0))
    crevice = s.maximum(eye_edge, s.maximum(rear_edge, bore_edge))
    dirt = s.mul(crevice, s.remap(grain, 0.28, 0.75, 0.07, 0.47))
    color = s.mix(dirt, color, (0.075, 0.046, 0.023))

    slant = s.add(s.y, s.mul(s.z, 0.32))
    lip = s.mul(s.remap(slant, -198.5, -192.8, 1, 0),
                s.remap(radial, 30.0, 36.0))
    salt = s.mul(s.maximum(crevice, lip), s.remap(fine, 0.54, 0.79))
    salt = s.mul(salt, s.remap(cloud, 0.3, 0.68, 0.15, 0.74))
    color = s.mix(salt, color, (0.70, 0.72, 0.64))

    # Localized tooth scores. Each stroke has its own orientation,
    # tapered ends, width, length and broken pigment coverage.
    scratch = 0.0
    scratch_rng = random.Random(802)
    for side, cy, cz, angle, count in [
        (1, -178.0, -10.0, 0.78, 3),
        (-1, -119.0, 13.0, -0.49, 4),
        (1, -108.0, 8.0, -0.87, 3),
        (-1, -175.0, -15.0, 0.37, 2),
    ]:
        side_mask = s.remap(s.mul(s.x, side), 9.0, 23.0)
        for j in range(count):
            a = angle + scratch_rng.uniform(-0.135, 0.135)
            yy = cy + scratch_rng.uniform(-2.6, 2.6)
            zz = cz + (j - count * 0.5) * scratch_rng.uniform(1.65, 2.8)
            dy = s.sub(s.y, yy)
            dz = s.sub(s.z, zz)
            longitudinal = s.add(s.mul(dy, cos(a)), s.mul(dz, sin(a)))
            transverse = s.sub(s.mul(dz, cos(a)), s.mul(dy, sin(a)))
            length = scratch_rng.uniform(5.5, 14.2)
            width = scratch_rng.uniform(0.12, 0.31)
            bow = s.mul(s.mul(longitudinal, longitudinal),
                        scratch_rng.uniform(-0.006, 0.006))
            transverse = s.add(transverse, bow)
            transverse = s.add(transverse, s.mul(s.sub(fine, 0.5), 0.14))
            taper = s.remap(s.absolute(longitudinal), length * 0.36, length, 1, 0)
            cut = s.remap(s.absolute(transverse), width * 0.18, width, 1, 0)
            cut = s.mul(s.mul(cut, taper), side_mask)
            scratch = s.maximum(scratch, cut)

    scratch = s.mul(scratch, s.remap(grain, 0.19, 0.56, 0.45, 1.0))
    color = s.mix(s.mul(scratch, 0.88), color, (0.73, 0.65, 0.52))
    rub = s.mul(lip, s.remap(grain, 0.38, 0.73, 0.0, 0.42))
    color = s.mix(rub, color, (0.78, 0.66, 0.54))
    rough = s.remap(fine, 0.18, 0.85, 0.135, 0.245)
    rough = s.add(rough, s.mul(dirt, 0.39))
    rough = s.add(rough, s.mul(salt, 0.29))
    rough = s.add(rough, s.mul(scratch, 0.38))
    height = s.sub(s.add(s.mul(fine, 0.13), s.mul(salt, 0.3)), scratch)
    metal = s.mix(red_mask, (0.115, 0.115, 0.115), (0.034, 0.034, 0.034))
    return s.finish(color, metal, rough, height, 0.28, 0.00012)


def eye_material():
    s = Surface("Eyes | recessed silver and black glass", (0.16, 0.17, 0.17))
    fine = s.noise(3.7, 2.5, 0.62)
    cloud = s.noise(0.44, 3.0, 0.53)
    yy = s.add(s.y, 158.0)
    zz = s.sub(s.z, 3.2)
    d = s.distance2(yy, zz)
    pupil_d = s.distance2(s.add(yy, 1.25), s.add(zz, 0.42))

    silver = s.mix(cloud, (0.31, 0.34, 0.35), (0.75, 0.78, 0.77))
    iris = s.mix(cloud, (0.37, 0.39, 0.34), (0.72, 0.71, 0.60))
    pupil = s.remap(pupil_d, 6.9, 7.15, 1.0, 0.0)
    rim = s.remap(d, 10.25, 10.5)
    gasket = s.maximum(s.remap(d, 12.75, 13.08),
                       s.remap(s.absolute(s.x), 36.4, 37.85, 1, 0))
    inset = s.remap(s.absolute(s.sub(d, 10.04)), 0.13, 0.42, 1, 0)
    color = s.mix(pupil, iris, (0.0033, 0.0045, 0.0055))
    color = s.mix(rim, color, silver)
    color = s.mix(inset, color, (0.026, 0.022, 0.017))
    color = s.mix(gasket, color, (0.022, 0.014, 0.011))
    grime = s.mul(gasket, s.remap(fine, 0.45, 0.77, 0.0, 0.36))
    color = s.mix(grime, color, (0.31, 0.28, 0.20))
    rough = s.add(0.102, s.mul(fine, 0.062))
    rough = s.add(rough, s.mul(rim, 0.105))
    rough = s.add(rough, s.mul(gasket, 0.27))
    metallic = s.mul(s.sub(1.0, gasket),
                     s.add(s.mul(rim, 0.63), s.mul(s.sub(1.0, pupil), 0.25)))
    return s.finish(color, metallic, rough, fine, 0.085, 0.000025)


def skirt_material(outer):
    name = "Skirt | aged crimson silicone" if outer else "Skirt | ivory pearl silicone"
    preview = (0.60, 0.025, 0.018) if outer else (0.74, 0.71, 0.61)
    s = Surface(name, preview)
    fine = s.noise(3.7, 2.0, 0.62)
    long_p = s.vec('MULTIPLY', s.p, (1.0, 0.13, 1.0))
    grain = s.noise(0.72, 3.0, 0.55, long_p)
    cloud = s.noise(0.065, 4.0, 0.67)
    if outer:
        color = s.palette(cloud, [
            (0.18, (0.25, 0.004, 0.006)),
            (0.38, (0.42, 0.009, 0.009)),
            (0.54, (0.56, 0.017, 0.013)),
            (0.68, (0.65, 0.033, 0.022)),
            (0.84, (0.69, 0.070, 0.044)),
        ])
        color = s.mix(s.mul(grain, 0.115), color, (0.88, 0.12, 0.066))
        fade_color = (0.72, 0.108, 0.069)
    else:
        color = s.palette(cloud, [
            (0.18, (0.43, 0.42, 0.35)),
            (0.37, (0.61, 0.61, 0.52)),
            (0.55, (0.75, 0.74, 0.65)),
            (0.69, (0.76, 0.80, 0.76)),
            (0.84, (0.84, 0.80, 0.68)),
        ])
        color = s.mix(s.mul(grain, 0.11), color, (0.58, 0.72, 0.73))
        fade_color = (0.78, 0.72, 0.58)

    fading = s.mul(s.remap(s.y, 65.0, 198.0), s.mul(cloud, 0.44))
    color = s.mix(fading, color, fade_color)
    root = s.remap(s.y, -54.0, -31.0, 1, 0)
    dirt = s.mul(root, s.remap(grain, 0.26, 0.71, 0.14, 0.52))
    color = s.mix(dirt, color, (0.096, 0.055, 0.026))
    salt = s.mul(s.remap(fine, 0.645, 0.80), s.mul(root, 0.43))
    color = s.mix(salt, color, (0.74, 0.72, 0.61))

    flakes = s.node('ShaderNodeTexVoronoi')
    flakes.voronoi_dimensions = '3D'
    flakes.feature = 'F1'
    flakes.distance = 'EUCLIDEAN'
    s.feed(flakes.inputs['Vector'], s.p)
    flakes.inputs['Scale'].default_value = 0.40
    flakes.inputs['Randomness'].default_value = 1.0
    fleck = s.remap(flakes.outputs['Distance'], 0.052, 0.14, 1, 0)
    fleck = s.mul(fleck, s.remap(grain, 0.43, 0.59))
    flake_color = s.mix(cloud, (0.52, 0.66, 0.69), (0.88, 0.79, 0.53))
    color = s.mix(fleck, color, flake_color)
    rough = s.remap(grain, 0.15, 0.84, 0.23, 0.36)
    rough = s.add(rough, s.mul(dirt, 0.32))
    rough = s.sub(rough, s.mul(fleck, 0.145))
    metal = s.add(0.012, s.mul(fleck, 0.80))
    h = s.add(s.mul(fine, 0.28), s.mul(grain, 0.47))
    h = s.add(h, s.mul(salt, 0.36))
    return s.finish(color, metal, rough, h, 0.18, 0.000065)


def binding_material():
    s = Surface("Collar | tarred burgundy whipping", (0.085, 0.015, 0.012))
    fine = s.noise(3.2, 3.0, 0.6)
    cloud = s.noise(0.38, 3.5, 0.62)
    angle = s.op('ARCTAN2', s.z, s.x)
    phase = s.add(s.mul(s.y, TAU / 1.04), angle)
    phase = s.add(phase, s.mul(s.sub(cloud, 0.5), 0.29))
    rib = s.add(0.5, s.mul(s.op('COSINE', phase), 0.5))
    groove = s.remap(rib, 0.02, 0.28, 1, 0)
    color = s.mix(cloud, (0.042, 0.004, 0.003), (0.145, 0.015, 0.009))
    color = s.mix(s.mul(groove, 0.76), color, (0.009, 0.006, 0.004))
    salt = s.mul(groove, s.remap(fine, 0.54, 0.81, 0, 0.62))
    color = s.mix(salt, color, (0.57, 0.51, 0.38))
    rough = s.add(0.34, s.mul(fine, 0.18))
    return s.finish(color, 0.015, rough,
                    s.add(rib, s.mul(fine, 0.23)), 0.52, 0.00026)


def metal_material(name, low, high, base_rough, kind):
    s = Surface(name, high)
    fine = s.noise(4.8, 2.5, 0.58)
    cloud = s.noise(0.24, 4.0, 0.63)
    p = s.vec('MULTIPLY', s.p, (1.2, 0.17, 1.2))
    grind = s.noise(2.6, 2.7, 0.58, p)
    color = s.mix(cloud, low, high)
    color = s.mix(s.mul(grind, 0.15), color, (0.73, 0.74, 0.70))
    rough = s.add(base_rough, s.mul(grind, 0.12))
    if kind == 'brass':
        radius = s.distance2(s.x, s.z)
        edge = s.remap(radius, 3.7, 5.0)
        oxide = s.mul(s.maximum(edge, 0.22), s.remap(cloud, 0.47, 0.72))
        color = s.mix(s.mul(oxide, 0.73), color, (0.036, 0.105, 0.078))
        rough = s.add(rough, s.mul(oxide, 0.29))
    elif kind == 'wire':
        strand_phase = s.add(s.mul(s.y, 5.1),
                             s.mul(s.op('ARCTAN2', s.z, s.x), 5.0))
        twist = s.add(0.5, s.mul(s.op('SINE', strand_phase), 0.5))
        color = s.mix(s.mul(twist, 0.27), color, (0.095, 0.105, 0.105))
        grind = s.add(grind, s.mul(twist, 0.6))
    elif kind == 'hook':
        tarnish = s.mul(s.remap(cloud, 0.58, 0.79),
                        s.remap(fine, 0.38, 0.71))
        color = s.mix(s.mul(tarnish, 0.46), color, (0.19, 0.108, 0.048))
        rough = s.add(rough, s.mul(tarnish, 0.21))
    else:
        groove1 = s.remap(s.absolute(s.sub(s.y, 77.5)), 0.1, 0.55, 1, 0)
        groove2 = s.remap(s.absolute(s.sub(s.y, 83.4)), 0.1, 0.58, 1, 0)
        groove = s.maximum(groove1, groove2)
        color = s.mix(s.mul(groove, 0.46), color, (0.082, 0.083, 0.071))
        grind = s.sub(grind, s.mul(groove, 0.85))
    h = s.add(s.mul(fine, 0.5), s.mul(grind, 0.37))
    return s.finish(color, 0.94, rough, h, 0.19, 0.000045)


RESIN = head_material()
EYE = eye_material()
RED = skirt_material(True)
WHITE = skirt_material(False)
BIND = binding_material()

BRASS = metal_material(
    "Line tube | seawater-aged brass",
    (0.29, 0.145, 0.036), (0.64, 0.405, 0.115), 0.235, 'brass')
HOOK = metal_material(
    "Hooks | polished marine stainless",
    (0.31, 0.34, 0.35), (0.65, 0.69, 0.69), 0.145, 'hook')
WIRE = metal_material(
    "Leader | stranded stainless wire",
    (0.13, 0.15, 0.15), (0.40, 0.43, 0.42), 0.225, 'wire')
CRIMP = metal_material(
    "Swage | worn aluminium",
    (0.27, 0.28, 0.26), (0.57, 0.58, 0.54), 0.245, 'crimp')

s = Surface("Line tube | dark inner wall", (0.055, 0.030, 0.008))
n = s.noise(1.8, 2.5, 0.65)
BORE = s.finish(s.mix(n, (0.016, 0.009, 0.004), (0.11, 0.058, 0.014)),
                0.75, 0.39, n, 0.13, 0.00004)

# -------------------------------------------------------------------------
# Cast head. Continuous closed annular shell, including the brass liner.
# The sloping face has a shallow concave dish and a rounded perimeter.
# 404 triangles.
# -------------------------------------------------------------------------

def head_ring(count, radius, y, slope=0.0, radial=1.0,
              axial=0.0, vertical=0.0):
    ring = []
    for j in range(count):
        a = TAU * j / count
        rr = X * cos(a) + Z * sin(a)
        p = rr * radius + Y * (y + slope * radius * sin(a))
        normal = rr * radial + Y * axial + Z * vertical
        ring.append(vertex(p, normal))
    return ring


head_sections = [
    head_ring(9, 2.15, -194.10, -0.32, -0.68, -0.82, -0.25),
    head_ring(12, 4.32, -194.10, -0.32, 0.48, -0.92, -0.29),
    head_ring(12, 4.93, -192.67, -0.32, 0.45, -0.86, -0.27),
    head_ring(20, 21.0, -194.68, -0.32, -0.201, -1.0, -0.32),
    head_ring(20, 35.5, -198.64, -0.32, 0.10, -1.0, -0.32),
    head_ring(20, 37.5, -195.93, -0.32, 0.99, -0.18, -0.055),
    head_ring(20, 37.35, -76.1, 0.0, 1.0, 0.12),
    head_ring(20, 35.35, -73.15, 0.0, 0.61, 0.79),
    head_ring(20, 31.35, -71.20, 0.0, 0.80, 0.62),
    head_ring(20, 31.85, -56.25, 0.0, 1.0, 0.12),
    head_ring(20, 30.25, -54.0, 0.0, 0.56, 0.83),
    head_ring(9, 2.15, -54.0, 0.0, -0.68, 0.78),
]

head_surfaces = [
    (BRASS, 1.0), (BRASS, 0.95),
    (RESIN, 1.0), (RESIN, 1.0), (RESIN, 1.0),
    (RESIN, 1.0), (RESIN, 0.95), (RESIN, 0.85),
    (BIND, 0.88), (BIND, 0.84), (BIND, 0.38),
    (BORE, 0.30),
]

for i, (material, weight) in enumerate(head_surfaces):
    a = head_sections[i]
    b = head_sections[(i + 1) % len(head_sections)]
    start = len(faces)
    bridge(a, b, material, weight)
    if i == 11:
        for k in range(start, len(faces)):
            corner_normals[k] = tuple(
                unit(V((-vertices[v].x, 0, -vertices[v].z)))
                for v in faces[k])
    elif i == 10:
        for k in range(start, len(faces)):
            corner_normals[k] = (Y.copy(), Y.copy(), Y.copy())

# -------------------------------------------------------------------------
# Two individually domed eyes. The silver bezels and dark seats wrap
# into the resin, with the iris and pupil painted by the eye material.
# 236 triangles.
# -------------------------------------------------------------------------

def build_eye(side):
    axis = X * side
    center = Y * -158.0 + Z * 3.2
    u = Y.copy()
    v = -side * Z

    def ring(count, radius, depth, radial, axial):
        ids = []
        for i in range(count):
            a = TAU * i / count
            r = u * cos(a) + v * sin(a)
            ids.append(vertex(center + r * radius + axis * depth,
                              r * radial + axis * axial))
        return ids

    back = [vertex(center + axis * 31.65, -axis)]
    seat = ring(20, 13.42, 32.0, 1.0, -0.12)
    bezel = ring(20, 13.05, 38.05, 0.82, 0.57)
    dome = ring(12, 9.60, 40.22, 0.47, 0.88)
    crown = ring(7, 5.05, 41.91, 0.27, 0.97)
    apex = [vertex(center + axis * 42.60, axis)]
    bridge(back, seat, EYE, 0.30, False)
    bridge(seat, bezel, EYE, 0.85)
    bridge(bezel, dome, EYE, 1.0)
    bridge(dome, crown, EYE, 1.0)
    bridge(crown, apex, EYE, 1.0)


build_eye(-1)
build_eye(1)

# -------------------------------------------------------------------------
# Two interleaved skirts, fourteen outer ribbons and ten inner ribbons.
# The closed triangular cross-sections have a broad face, a shallow
# underside ridge, flexible twist, and tapered solid ends.
# 24 closed ribbons at 24 triangles each = 576 triangles.
# -------------------------------------------------------------------------

skirt_start = len(vertices)
ribbon_groups = []

outer_lengths = [
    201.5, 174.3, 192.6, 160.8, 210.0, 184.4, 168.7,
    197.2, 154.5, 188.0, 205.5, 170.2, 193.9, 181.6,
]
inner_lengths = [
    182.8, 151.2, 177.5, 195.4, 161.8,
    188.5, 146.4, 179.6, 170.7, 200.3,
]


def build_ribbon(index, count, outer, end_y):
    angle0 = TAU * (index + (0.12 if outer else 0.57)) / count
    angle0 += rng.uniform(-0.018, 0.018)
    root_r = 28.25 if outer else 23.45
    spread = rng.uniform(0.87, 1.08)
    if outer:
        radius_profile = [
            root_r, rng.uniform(43.0, 57.0),
            rng.uniform(65.0, 84.0),
            rng.uniform(82.0, 104.0),
            rng.uniform(78.0, 106.0),
        ]
        half_width = rng.uniform(6.05, 6.46)
        material = RED
    else:
        radius_profile = [
            root_r, rng.uniform(32.0, 43.0),
            rng.uniform(46.0, 59.0),
            rng.uniform(54.0, 75.0),
            rng.uniform(48.0, 78.0),
        ]
        half_width = rng.uniform(6.19, 6.90)
        material = WHITE

    phase = rng.uniform(0.0, TAU)
    bend = rng.uniform(-0.13, 0.13)
    wave = rng.uniform(0.085, 0.205)
    twist = rng.uniform(-0.81, 0.81)
    twist_phase = rng.uniform(0.0, TAU)
    ripple = rng.uniform(3.1, 8.6)
    root_y = -55.45
    fractions = [
        0.0,
        rng.uniform(0.19, 0.265),
        rng.uniform(0.445, 0.525),
        rng.uniform(0.715, 0.815),
        1.0,
    ]
    width_scales = [
        1.0, rng.uniform(1.04, 1.23),
        rng.uniform(1.02, 1.33), rng.uniform(0.73, 1.04),
    ]
    sections = []
    rr0 = X * cos(angle0) + Z * sin(angle0)
    start = vertex(Y * rng.uniform(-66.0, -62.0) + rr0 * (root_r - 0.43))
    sections.append([start])

    controls = []
    for k, t in enumerate(fractions):
        y = root_y + (end_y - root_y) * t
        if k == 0:
            r = root_r
            angle = angle0
            rot = rng.uniform(-0.08, 0.08)
        else:
            r = root_r + (radius_profile[k] - root_r) * spread
            r += ripple * sin(TAU * 1.12 * t + phase) * sin(pi * t * 0.86)
            angle = angle0 + bend * t + wave * sin(TAU * t + phase) * (0.35 + 0.65 * t)
            rot = twist * t + 0.49 * sin(2.0 * pi * t + twist_phase) * t
        w = half_width * width_scales[k] if k < 4 else half_width * 0.05
        controls.append((y, r, angle, rot, w, rng.uniform(1.24, 1.78) * (1.0 - 0.16 * t)))

    # Soft rubber bends in curves: run a smooth curve through the five control sections.
    steps = 8
    for n in range(steps + 1):
        s_at = 4.0 * n / steps
        k = min(3, int(s_at))
        f = s_at - k
        p0, p1, p2, p3 = (controls[max(0, min(4, k + d))] for d in (-1, 0, 1, 2))
        y, r, angle, rot, w, thickness = (
            0.5 * (2.0 * b1 + (b2 - b0) * f + (2.0 * b0 - 5.0 * b1 + 4.0 * b2 - b3) * f * f
                   + (3.0 * b1 - b0 - 3.0 * b2 + b3) * f * f * f)
            for b0, b1, b2, b3 in zip(p0, p1, p2, p3)
        )
        radial = X * cos(angle) + Z * sin(angle)
        tangent = -X * sin(angle) + Z * cos(angle)
        center = Y * y + radial * r

        if n == steps:
            sections.append([vertex(center)])
            break

        u = tangent * cos(rot) + radial * sin(rot)
        inward = -radial * cos(rot) + tangent * sin(rot)
        section = [
            vertex(center - u * w),
            vertex(center + u * w),
            vertex(center + inward * thickness),
        ]
        sections.append(section)

    # Separate custom corner normals preserve the thin longitudinal edges.
    # Both underside panels share a smooth ridge.
    local_faces = []
    for k in range(len(sections) - 1):
        a, b = sections[k], sections[k + 1]
        importance = (0.70 if outer else 0.54)
        if k == 0:
            importance = 0.3
        for j in range(3):
            q = (j + 1) % 3
            group = 0 if j == 0 else 1
            if len(a) == 1:
                tris = [(a[0], b[j], b[q])]
            elif len(b) == 1:
                tris = [(a[j], b[0], a[q])]
            else:
                tris = [(a[j], b[j], a[q]), (a[q], b[j], b[q])]
            for tri in tris:
                fi = len(faces)
                triangle(*tri, material, importance, True)
                local_faces.append((fi, group))
    ribbon_groups.append(local_faces)


for i, end_y in enumerate(outer_lengths):
    build_ribbon(i, len(outer_lengths), True, end_y)
for i, end_y in enumerate(inner_lengths):
    build_ribbon(i, len(inner_lengths), False, end_y)

skirt_end = len(vertices)

# Fit the spread precisely to the specified envelope. Each side is fitted
# independently with a progressive adjustment that leaves every root fixed.
for axis, bound in ((0, 110.0), (2, 100.0)):
    for side in (-1.0, 1.0):
        candidates = []
        for i in range(skirt_start, skirt_end):
            p = vertices[i]
            value = side * p[axis]
            if value <= 0.0:
                continue
            t = max(0.0, min(1.0, (p.y + 51.0) / 146.0))
            t = t * t * (3.0 - 2.0 * t)
            if t > 1.0e-6:
                candidates.append(((bound / value - 1.0) / t, i))
        gain = min(candidates)[0]
        for i in range(skirt_start, skirt_end):
            p = vertices[i]
            if side * p[axis] <= 0.0:
                continue
            t = max(0.0, min(1.0, (p.y + 51.0) / 146.0))
            t = t * t * (3.0 - 2.0 * t)
            p[axis] *= 1.0 + gain * t

# Use angle-weighted normals separately on each broad side of each ribbon.
for ribbon in ribbon_groups:
    accumulated = {}
    for fi, group in ribbon:
        ids = faces[fi]
        a, b, c = (vertices[i] for i in ids)
        fn = unit((b - a).cross(c - a))
        for j, vi in enumerate(ids):
            p = vertices[vi]
            e1 = unit(vertices[ids[(j + 1) % 3]] - p)
            e2 = unit(vertices[ids[(j + 2) % 3]] - p)
            angle = math.acos(max(-1.0, min(1.0, e1.dot(e2))))
            key = (vi, group)
            accumulated[key] = accumulated.get(key, V((0, 0, 0))) + fn * angle
    for fi, group in ribbon:
        ids = faces[fi]
        a, b, c = (vertices[i] for i in ids)
        fn = unit((b - a).cross(c - a))
        result = []
        for vi in ids:
            n = unit(accumulated[(vi, group)])
            if n.dot(fn) < 0.22:
                n = unit(n + fn * (0.5 - n.dot(fn)))
            result.append(n)
        corner_normals[fi] = tuple(result)

# -------------------------------------------------------------------------
# Terminal tackle. Forged double hook, continuous hook eye, doubled wire
# loop through the eye and a compressed sleeve around both wire ends.
# 284 triangles.
# -------------------------------------------------------------------------

def round_section(center, u, v, radius, count=4, phase=0.0):
    ids = []
    for j in range(count):
        angle = phase + TAU * j / count
        r = u * cos(angle) + v * sin(angle)
        ids.append(vertex(center + r * radius, r))
    return ids


# The eye is a closed torus with a 19.4 mm outside diameter.
# Its plane bisects the two hook bends.
hook_angle = math.radians(24.0)
eye_direction = X * cos(hook_angle) + Z * sin(hook_angle)
eye_cross = unit(eye_direction.cross(Y))
eye_center = Y * 108.0
eye_rings = []

for i in range(9):
    a = TAU * i / 9
    radial = -Y * cos(a) + eye_direction * sin(a)
    center = eye_center + radial * 7.22
    eye_rings.append(round_section(center, radial, eye_cross, 2.48, 4))

for i in range(9):
    bridge(eye_rings[i], eye_rings[(i + 1) % 9], HOOK, 0.85)


def solid_tetra(points, material, weight):
    ids = [vertex(p) for p in points]
    center = sum((vertices[i] for i in ids), V((0, 0, 0))) * 0.25
    for a, b, c in ((0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)):
        ia, ib, ic = ids[a], ids[b], ids[c]
        pa, pb, pc = vertices[ia], vertices[ib], vertices[ic]
        if (pb - pa).cross(pc - pa).dot(pa - center) < 0.0:
            ib, ic = ic, ib
        triangle(ia, ib, ic, material, weight, False)


def build_hook(side):
    a = math.radians(24.0 + side * 61.0)
    outward = X * cos(a) + Z * sin(a)
    normal = unit(outward.cross(Y))
    offset = eye_cross * (-side * 1.73)
    radius = 23.3 if side > 0 else 22.6
    bend_y = 163.4 if side > 0 else 162.1
    sections = []

    def add_section(center, transverse, thickness):
        sections.append(round_section(center, transverse, normal,
                                      thickness, 4, 0.0))

    add_section(Y * 113.15 + offset, outward, 2.48)
    add_section(Y * bend_y + offset, outward, 2.87)

    for j in range(1, 6):
        theta = pi * j / 5.0
        center = (Y * (bend_y + radius * sin(theta))
                  + outward * (radius * (1.0 - cos(theta))) + offset)
        u = outward * cos(theta) - Y * sin(theta)
        add_section(center, u, 2.86 - 0.115 * j)

    point_base_y = 155.2 if side > 0 else 154.0
    point_base = Y * point_base_y + outward * (2.0 * radius - 0.72) + offset
    add_section(point_base, -outward, 1.93)
    point = (Y * (139.9 if side > 0 else 138.4)
             + outward * (2.0 * radius - 4.8) + offset)
    tip = vertex(point, unit(-Y - outward * 0.25))

    cap(sections[0], HOOK, True, 0.38)
    for j in range(len(sections) - 1):
        bridge(sections[j], sections[j + 1], HOOK, 0.88)
    bridge(sections[-1], [tip], HOOK, 0.98)

    # A swept-back forged barb seated inside the tapered point.
    root = point_base.lerp(point, 0.28)
    solid_tetra([
        root - normal * 0.72,
        root + normal * 0.72,
        root - Y * 2.1 - outward * 0.86,
        root + Y * 5.35 - outward * 4.82,
    ], HOOK, 0.95)


build_hook(-1)
build_hook(1)

# The wire loop is perpendicular to the hook eye and passes through it.
# Four-sided small wire sections receive analytic radial shading.
wire_path = [
    Y * -82.0 + eye_cross * 1.30,
    Y * 88.0 + eye_cross * 1.30,
    Y * 98.9 + eye_cross * 4.72,
    Y * 105.15 + eye_cross * 2.42,
    Y * 105.15 - eye_cross * 2.42,
    Y * 98.9 - eye_cross * 4.72,
    Y * 88.0 - eye_cross * 1.30,
    Y * 70.75 - eye_cross * 1.30,
]

wire_sections = []
for i, center in enumerate(wire_path):
    if i == 0:
        tangent = unit(wire_path[1] - center)
    elif i == len(wire_path) - 1:
        tangent = unit(center - wire_path[i - 1])
    else:
        tangent = unit(unit(center - wire_path[i - 1])
                       + unit(wire_path[i + 1] - center))
    u = unit(eye_direction.cross(tangent))
    v = unit(u.cross(tangent))
    wire_sections.append(round_section(center, u, v, 1.12, 4, pi * 0.25))

cap(wire_sections[0], WIRE, True, 0.30)
for i in range(len(wire_sections) - 1):
    bridge(wire_sections[i], wire_sections[i + 1], WIRE, 0.58)
cap(wire_sections[-1], WIRE, False, 0.52)

# Closed, slightly flattened six-sided swage sleeve.
crimp_sections = []
for y in (73.25, 87.35):
    section = []
    for i in range(6):
        a = TAU * i / 6
        p = Y * y + eye_cross * (3.83 * cos(a)) - eye_direction * (2.52 * sin(a))
        n = eye_cross * (cos(a) / 3.83) - eye_direction * (sin(a) / 2.52)
        section.append(vertex(p, n))
    crimp_sections.append(section)

bridge(crimp_sections[0], crimp_sections[1], CRIMP, 0.72)
cap(crimp_sections[0], CRIMP, True, 0.54)
cap(crimp_sections[1], CRIMP, False, 0.54)

# -------------------------------------------------------------------------
# Final mesh. Every component is a closed solid in a single mesh object.
# Check winding, manifold edges, non-degenerate triangles and dimensions.
# -------------------------------------------------------------------------

assert len(faces) <= 2100, "Triangle budget exceeded"

# Enforce consistently outward winding on every disconnected closed shell.
# Retain the deliberately split shading normals at thin ribbon edges.
edge_faces = {}
for fi, f in enumerate(faces):
    for j in range(3):
        a, b = f[j], f[(j + 1) % 3]
        key = (min(a, b), max(a, b))
        edge_faces.setdefault(key, []).append((fi, a < b))

for key, entries in edge_faces.items():
    assert len(entries) == 2, "Open or non-manifold edge"

neighbors = [[] for _ in faces]
for entries in edge_faces.values():
    (a, da), (b, db) = entries
    flip = da == db
    neighbors[a].append((b, flip))
    neighbors[b].append((a, flip))

seen = set()
for start in range(len(faces)):
    if start in seen:
        continue
    todo = [start]
    flips = {start: False}
    component = []
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        component.append(f)
        for other, relative in neighbors[f]:
            expected = flips[f] ^ relative
            if other not in flips:
                flips[other] = expected
                todo.append(other)
            else:
                assert flips[other] == expected, "Inconsistent shell winding"

    volume6 = 0.0
    for fi in component:
        a, b, c = (vertices[i] for i in faces[fi])
        volume6 += (-1.0 if flips[fi] else 1.0) * a.dot(b.cross(c))
    assert abs(volume6) > 1.0e-8, "Zero-volume component"

    for fi in component:
        reverse = flips[fi] ^ (volume6 < 0.0)
        if reverse:
            a, b, c = faces[fi]
            faces[fi] = (a, c, b)
            na, nb, nc = corner_normals[fi]
            corner_normals[fi] = (na, nc, nb)

# Orient authored normals into the outward hemisphere of each triangle.
final_normals = []
for fi, f in enumerate(faces):
    a, b, c = (vertices[i] for i in f)
    cross = (b - a).cross(c - a)
    assert cross.length_squared > 1.0e-13, "Degenerate triangle"
    fn = unit(cross)
    for n in corner_normals[fi]:
        if n is None or not face_smooth[fi]:
            final_normals.append(tuple(fn))
        else:
            n = unit(n)
            if n.dot(fn) < 0.0:
                n = -n
            if n.dot(fn) < 0.08:
                n = unit(n + fn * 0.10)
            final_normals.append(tuple(n))

bounds_min = [min(p[i] for p in vertices) for i in range(3)]
bounds_max = [max(p[i] for p in vertices) for i in range(3)]
for i, half_size in enumerate((110.0, 210.0, 100.0)):
    assert abs(bounds_min[i] + half_size) < 0.0001
    assert abs(bounds_max[i] - half_size) < 0.0001

mesh = bpy.data.meshes.new("TrollingLure")
mesh.from_pydata([tuple(p * 0.001) for p in vertices], [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

detail = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_materials[i]
    polygon.use_smooth = face_smooth[i]
    detail.data[i].value = face_weights[i]

mesh.normals_split_custom_set(final_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 2100
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("TrollingLure", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
