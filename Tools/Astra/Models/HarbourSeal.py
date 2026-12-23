import bpy
import bmesh
import mathutils
import math
import random

random.seed(381946)

V = mathutils.Vector
pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
radians = math.radians

PIVOT = V((0.0, -0.450, 0.210))
YAW = radians(4.2)
HEAD_ROT = mathutils.Matrix.Rotation(YAW, 3, 'Z')


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x-a)/(b-a)))
    return t*t*(3.0-2.0*t)


# ---------------------------------------------------------------------
# Procedural surface materials
# ---------------------------------------------------------------------

class Shader:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()
        self.bs = self.nodes.new('ShaderNodeBsdfPrincipled')
        self.bs.inputs['Metallic'].default_value = 0.0
        self.bs.location = (1350, 0)
        out = self.nodes.new('ShaderNodeOutputMaterial')
        out.location = (1650, 0)
        self.links.new(self.bs.outputs['BSDF'], out.inputs['Surface'])
        self.index = 0

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (-3200 + 215*(self.index % 19),
                      1600 - 220*(self.index // 19))
        self.index += 1
        return n

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def attr(self, name):
        n = self.node('ShaderNodeAttribute')
        n.attribute_name = name
        return n.outputs['Vector']

    def xyz(self, vec):
        n = self.node('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], vec)
        return tuple(n.outputs[i] for i in range(3))

    def math(self, operation, a, b=None):
        n = self.node('ShaderNodeMath')
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def inv(self, a):
        return self.sub(1.0, a)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def max(self, a, b):
        return self.math('MAXIMUM', a, b)

    def min(self, a, b):
        return self.math('MINIMUM', a, b)

    def clamp(self, a):
        return self.min(1.0, self.max(0.0, a))

    def smooth(self, a, low, high):
        n = self.node('ShaderNodeMapRange')
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs['Value'], a)
        n.inputs['From Min'].default_value = low
        n.inputs['From Max'].default_value = high
        n.inputs['To Min'].default_value = 0.0
        n.inputs['To Max'].default_value = 1.0
        return n.outputs['Result']

    def band(self, a, low, high, feather):
        return self.mul(self.smooth(a, low-feather, low),
                        self.inv(self.smooth(a, high, high+feather)))

    def vm(self, op, a, b):
        n = self.node('ShaderNodeVectorMath')
        n.operation = op
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def scale(self, vec, factor):
        n = self.node('ShaderNodeVectorMath')
        n.operation = 'SCALE'
        self.put(n.inputs[0], vec)
        self.put(n.inputs['Scale'], factor)
        return n.outputs[0]

    def noise(self, vec, scale, detail=3.0, rough=0.60,
              distortion=0.0, color=False):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        if hasattr(n, 'normalize'):
            n.normalize = True
        self.put(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Color' if color else 'Fac']

    def warp(self, vec, frequency, amplitude, detail=3.0):
        n = self.noise(vec, frequency, detail, 0.61, 0.15, True)
        n = self.vm('SUBTRACT', n, (0.5, 0.5, 0.5))
        return self.vm('ADD', vec, self.scale(n, amplitude))

    def cells(self, vec, scale):
        n = self.node('ShaderNodeTexVoronoi')
        n.voronoi_dimensions = '3D'
        n.feature = 'F1'
        n.distance = 'EUCLIDEAN'
        self.put(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = 1.0
        return n.outputs['Distance'], n.outputs['Color']

    def mix(self, a, b, factor):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def ellipse(self, u, v, a, b):
        u = self.mul(u, 1.0/a)
        v = self.mul(v, 1.0/b)
        return self.math('SQRT', self.add(self.mul(u, u), self.mul(v, v)))

    def bump(self, height, distance, strength):
        n = self.node('ShaderNodeBump')
        n.inputs['Distance'].default_value = distance
        n.inputs['Strength'].default_value = strength
        self.put(n.inputs['Height'], height)
        self.put(self.bs.inputs['Normal'], n.outputs['Normal'])

    def finish(self, color, roughness):
        self.put(self.bs.inputs['Base Color'], color)
        self.put(self.bs.inputs['Roughness'], roughness)
        return self.mat


# By hand: where the whiskers start: side, distance from the middle, height.
ROOTS = [(1, 0.0138, 0.3159),
         (1, 0.0235, 0.3154),
         (1, 0.0326, 0.3145),
         (1, 0.0398, 0.3127),
         (1, 0.0515, 0.3122),
         (1, 0.0186, 0.3078),
         (1, 0.0266, 0.3071),
         (1, 0.036, 0.3068),
         (1, 0.0437, 0.3053),
         (1, 0.0537, 0.3056),
         (1, 0.0142, 0.3009),
         (1, 0.0235, 0.2999),
         (1, 0.0322, 0.299),
         (1, 0.0397, 0.2995),
         (1, 0.0495, 0.2974),
         (1, 0.0189, 0.2952),
         (1, 0.0261, 0.2944),
         (1, 0.036, 0.293),
         (1, 0.0443, 0.2926),
         (1, 0.0548, 0.2917),
         (1, 0.0146, 0.2871),
         (1, 0.0223, 0.286),
         (1, 0.0309, 0.2849),
         (-1, 0.0129, 0.3157),
         (-1, 0.0213, 0.3149),
         (-1, 0.0314, 0.3134),
         (-1, 0.042, 0.3128),
         (-1, 0.0498, 0.3119),
         (-1, 0.0181, 0.3077),
         (-1, 0.028, 0.3067),
         (-1, 0.0366, 0.3073),
         (-1, 0.0438, 0.3063),
         (-1, 0.0539, 0.305),
         (-1, 0.0121, 0.3007),
         (-1, 0.0218, 0.3014),
         (-1, 0.0311, 0.3002),
         (-1, 0.0423, 0.2996),
         (-1, 0.0499, 0.2976),
         (-1, 0.0176, 0.295),
         (-1, 0.0256, 0.294),
         (-1, 0.0367, 0.2933),
         (-1, 0.0438, 0.2926),
         (-1, 0.0532, 0.2906),
         (-1, 0.0138, 0.2883),
         (-1, 0.0223, 0.2874),
         (-1, 0.032, 0.2854)]


def make_coat():
    s = Shader('HarbourSeal | Atlantic wet pelage')
    p = s.attr('RestPosition')
    x, y, z = s.xyz(p)
    face = s.attr('FaceSpace')
    fx, fy, fz = s.xyz(face)
    ax = s.absolute(fx)
    mouth_d, orbit, fin = s.xyz(s.attr('SkinFields'))

    broad = s.noise(p, 4.8, 4.0, 0.63, 0.33)
    middle = s.noise(p, 14.2, 4.5, 0.64, 0.28)
    broken = s.noise(p, 39.0, 3.5, 0.68, 0.26)
    pigment = s.noise(p, 87.0, 2.8, 0.65, 0.17)
    moisture = s.noise(p, 8.1, 4.0, 0.65, 0.32)

    # A single rest-space pigmentation field crosses the neck joint.
    forward = s.mul(y, -1.0)
    head_level = s.smooth(forward, 0.385, 0.658)
    hip_level = s.smooth(y, 0.05, 0.55)
    level = s.sub(z, s.mul(0.150, head_level))
    level = s.add(level, s.mul(0.082, hip_level))
    level = s.add(level, s.mul(s.sub(broad, 0.5), 0.061))
    level = s.add(level, s.mul(s.sub(middle, 0.5), 0.039))

    dorsal = s.smooth(level, 0.090, 0.277)
    belly = s.inv(s.smooth(level, 0.060, 0.176))
    back = s.mul(s.smooth(level, 0.215, 0.329),
                 s.inv(s.smooth(forward, 0.390, 0.650)))
    headmask = s.smooth(forward, 0.480, 0.681)

    # Cool wet flanks, a warmer drier saddle, pale throat and underside.
    base = s.mix((0.078, 0.075, 0.067, 1.0),
                 (0.223, 0.192, 0.149, 1.0),
                 s.smooth(broad, 0.25, 0.74))
    base = s.mix(base, (0.092, 0.104, 0.106, 1.0),
                 s.mul(0.55, s.smooth(middle, 0.27, 0.73)))
    saddle = s.mix((0.171, 0.153, 0.124, 1.0),
                   (0.315, 0.271, 0.209, 1.0),
                   s.smooth(middle, 0.23, 0.78))
    base = s.mix(base, saddle, s.mul(0.78, back))
    pale = s.mix((0.190, 0.174, 0.148, 1.0),
                 (0.325, 0.298, 0.242, 1.0), broad)
    base = s.mix(base, pale, s.mul(0.91, belly))

    # Irregular pigment islands of several sizes with dissolved edges.
    q = s.warp(p, 8.6, 0.051, 3.5)
    q = s.warp(q, 32.0, 0.026, 3.0)
    q = s.vm('MULTIPLY', q, (1.0, 0.87, 1.13))
    dist, cell = s.cells(q, 33.0)
    cr, cg, cb = s.xyz(cell)
    dist = s.add(dist, s.mul(s.sub(broken, 0.5), 0.50))
    dist = s.add(dist, s.mul(s.sub(pigment, 0.5), 0.30))
    diameter = s.add(0.10, s.mul(0.36, cg))
    edge = s.sub(dist, diameter)

    coverage = s.add(0.40, s.mul(0.63, dorsal))
    coverage = s.add(coverage, s.mul(s.sub(middle, 0.5), 0.34))
    active = s.inv(s.smooth(s.sub(cr, coverage), -0.085, 0.083))
    active = s.mul(active, s.inv(s.mul(0.51, headmask)))
    active = s.mul(active, s.inv(s.mul(0.61, fin)))

    spot = s.mul(active, s.inv(s.smooth(edge, -0.19, 0.11)))
    spot = s.mul(spot, s.add(0.48, s.mul(0.46, cb)))
    spot_color = s.mix((0.020, 0.019, 0.018, 1.0),
                       (0.065, 0.056, 0.042, 1.0), middle)
    base = s.mix(base, spot_color, spot)

    breakup = s.add(broken, s.mul(s.sub(middle, 0.5), 0.53))
    rim = s.mul(s.band(edge, 0.04, 0.15, 0.13),
                s.smooth(breakup, 0.33, 0.64))
    rim = s.mul(rim, s.mul(active, s.smooth(cb, 0.10, 0.73)))
    base = s.mix(base, (0.407, 0.365, 0.293, 1.0), s.mul(rim, 0.40))

    # Secondary flecks cluster in patches instead of an even stipple.
    q2 = s.vm('ADD', q, (0.712, -0.135, 0.497))
    d2, c2 = s.cells(q2, 53.0)
    r2, g2, b2 = s.xyz(c2)
    d2 = s.add(d2, s.mul(s.sub(pigment, 0.5), 0.19))
    flecks = s.inv(s.smooth(s.sub(d2, s.mul(0.235, r2)), 0.018, 0.137))
    cluster = s.smooth(s.add(g2, s.mul(middle, 0.69)), 0.68, 1.10)
    flecks = s.mul(flecks, cluster)
    flecks = s.mul(flecks, s.add(0.22, s.mul(0.60, dorsal)))
    flecks = s.mul(flecks, s.inv(s.mul(0.69, fin)))
    base = s.mix(base, (0.041, 0.036, 0.030, 1.0), flecks)

    # Short, directional wet guard hairs and broader partially dried locks.
    flow = s.attr('FurSpace')
    flow = s.warp(flow, 9.5, 0.0102, 3.0)
    lock_coord = s.vm('MULTIPLY', flow, (1.0, 0.22, 1.0))
    locks = s.noise(lock_coord, 156.0, 3.0, 0.60, 0.27)
    lock_warp = s.noise(lock_coord, 134.0, 2.5, 0.58, 0.17, True)
    lock_warp = s.vm('SUBTRACT', lock_warp, (0.5, 0.5, 0.5))
    strands = s.vm('ADD', flow, s.scale(lock_warp, 0.00115))
    strands = s.vm('MULTIPLY', strands, (1.0, 0.145, 1.0))
    strand = s.noise(strands, 614.0, 2.5, 0.59, 0.15)
    fine = s.noise(s.vm('MULTIPLY', flow, (1.0, 0.205, 1.0)),
                   1340.0, 2.0, 0.54, 0.08)
    bundles = s.smooth(locks, 0.29, 0.68)
    hairs = s.smooth(strand, 0.30, 0.69)

    wet = s.add(s.mul(0.48, s.inv(back)), s.mul(0.44, moisture))
    wet = s.add(wet, s.mul(s.sub(bundles, 0.5), 0.40))
    wet = s.clamp(s.add(wet, s.add(s.mul(0.45, fin), s.mul(0.30, belly))))

    value = s.sub(1.13, s.mul(wet, 0.29))
    value = s.add(value, s.mul(s.sub(bundles, 0.5), 0.285))
    value = s.add(value, s.mul(s.sub(hairs, 0.5), 0.34))
    value = s.add(value, s.mul(s.sub(fine, 0.5), 0.22))
    value = s.add(value, s.mul(s.sub(broken, 0.5), 0.21))
    base = s.scale(base, value)
    base = s.mix(base, (0.061, 0.062, 0.056, 1.0),
                 s.mul(fin, 0.68))

    # Face pigmentation.
    muzzle = s.mul(s.smooth(fy, 0.661, 0.739),
                   s.inv(s.smooth(fz, 0.313, 0.355)))
    muzzle = s.mul(muzzle, s.inv(s.smooth(ax, 0.036, 0.093)))
    muzzle_col = s.mix((0.232, 0.201, 0.154, 1.0),
                       (0.428, 0.382, 0.300, 1.0), middle)
    base = s.mix(base, muzzle_col, s.mul(0.76, muzzle))

    eye_d = s.ellipse(s.sub(ax, 0.0805), s.sub(fz, 0.369),
                      0.043, 0.036)
    eye_shadow = s.mul(s.inv(s.smooth(eye_d, 0.58, 1.30)),
                       s.smooth(fy, 0.630, 0.692))
    eye_shadow = s.max(s.mul(0.62, eye_shadow), orbit)
    base = s.mix(base, (0.026, 0.023, 0.019, 1.0), eye_shadow)

    # Recessed pinna-free external ear opening.
    ear_u = s.sub(fy, 0.560)
    ear_v = s.sub(fz, 0.340)
    ear_u = s.add(ear_u, s.mul(ear_v, 0.42))
    ear_r = s.ellipse(ear_u, ear_v, 0.0072, 0.0046)
    ear_side = s.smooth(ax, 0.095, 0.121)
    ear = s.mul(ear_side, s.inv(s.smooth(ear_r, 0.44, 1.03)))
    ear_lip = s.mul(ear_side, s.band(ear_r, 0.89, 1.34, 0.38))
    base = s.mix(base, (0.076, 0.063, 0.047, 1.0),
                 s.mul(0.80, ear_lip))
    base = s.mix(base, (0.004, 0.0033, 0.0028, 1.0), ear)

    lip = s.mul(s.inv(s.smooth(mouth_d, 0.00035, 0.00225)),
                s.smooth(fy, 0.647, 0.704))
    groove = s.mul(s.inv(s.smooth(ax, 0.00035, 0.0019)),
                   s.band(fz, 0.282, 0.315, 0.0025))
    groove = s.mul(groove, s.smooth(fy, 0.732, 0.741))
    lip = s.max(lip, s.mul(0.60, groove))
    base = s.mix(base, (0.018, 0.014, 0.011, 1.0), lip)

    pores = 0.0
    for side, x0, z0 in ROOTS:
        spot_r = s.ellipse(s.sub(fx, side*x0), s.sub(fz, z0), 0.0021, 0.0018)
        pores = s.max(pores, s.inv(s.smooth(spot_r, 0.35, 1.35)))
    pores = s.mul(pores, s.smooth(fy, 0.690, 0.715))
    base = s.mix(base, (0.035, 0.028, 0.020, 1.0), s.mul(0.86, pores))

    rough = s.sub(0.696, s.mul(wet, 0.33))
    rough = s.add(rough, s.mul(s.sub(hairs, 0.5), 0.104))
    rough = s.add(rough, s.mul(s.sub(broken, 0.5), 0.077))
    rough = s.sub(rough, s.mul(0.096, orbit))
    rough = s.sub(rough, s.mul(0.045, lip))
    rough = s.min(0.713, s.max(0.27, rough))

    height = s.add(s.mul(hairs, 0.47), s.mul(bundles, 0.30))
    height = s.add(height, s.mul(fine, 0.23))
    height = s.sub(height, s.mul(0.48, lip))
    height = s.sub(height, s.mul(1.65, ear))
    height = s.add(height, s.mul(0.35, ear_lip))
    height = s.sub(height, s.mul(0.25, pores))
    s.bump(height, 0.00076, 0.58)
    return s.finish(base, rough)


def make_nose():
    s = Shader('HarbourSeal | damp rhinarium')
    p = s.attr('FaceSpace')
    n = s.noise(p, 565.0, 3.0, 0.59, 0.18)
    larger = s.noise(p, 180.0, 3.0, 0.61, 0.17)
    col = s.mix((0.092, 0.081, 0.066, 1.0),
                (0.215, 0.190, 0.150, 1.0), larger)
    h = s.add(s.mul(n, 0.69), s.mul(larger, 0.31))
    s.bump(h, 0.00031, 0.41)
    return s.finish(col, s.add(0.46, s.mul(0.24, n)))


def make_nostril():
    s = Shader('HarbourSeal | nostril recess')
    n = s.noise(s.attr('RestPosition'), 275.0, 2.0, 0.58, 0.0)
    c = s.mix((0.0011, 0.0009, 0.0008, 1.0),
              (0.0060, 0.0043, 0.0031, 1.0), n)
    return s.finish(c, 0.39)


def make_eye():
    s = Shader('HarbourSeal | dark wet cornea')
    u, v, side = s.xyz(s.attr('Optic'))
    r = s.ellipse(u, v, 1.0, 1.0)
    iris = s.mul(s.smooth(r, 0.39, 0.71),
                 s.inv(s.smooth(r, 0.78, 1.02)))
    col = s.mix((0.0018, 0.0021, 0.0025, 1.0),
                (0.005, 0.0038, 0.003, 1.0), iris)
    sky = s.mul(s.smooth(v, 0.02, 0.94),
                s.inv(s.smooth(r, 0.72, 1.03)))
    col = s.mix(col, (0.035, 0.045, 0.048, 1.0), s.mul(0.04, sky))
    shine = s.ellipse(s.add(u, s.mul(side, 0.23)),
                      s.sub(v, 0.43), 0.195, 0.135)
    shine = s.inv(s.smooth(shine, 0.08, 1.18))
    col = s.mix(col, (0.286, 0.331, 0.346, 1.0),
                s.mul(0.55, shine))
    return s.finish(col, 0.094)


def make_lid():
    s = Shader('HarbourSeal | eyelid skin')
    n = s.noise(s.attr('RestPosition'), 355.0, 2.5, 0.60, 0.12)
    c = s.mix((0.008, 0.007, 0.006, 1.0),
              (0.020, 0.016, 0.013, 1.0), n)
    s.bump(n, 0.00015, 0.25)
    return s.finish(c, s.add(0.17, s.mul(n, 0.10)))


def make_claw():
    s = Shader('HarbourSeal | worn natural horn')
    p = s.attr('RestPosition')
    n = s.noise(s.vm('MULTIPLY', p, (1.0, 0.21, 1.0)),
                640.0, 2.5, 0.59, 0.14)
    c = s.mix((0.070, 0.050, 0.032, 1.0),
              (0.250, 0.208, 0.142, 1.0), n)
    s.bump(n, 0.00017, 0.28)
    return s.finish(c, s.add(0.38, s.mul(n, 0.13)))


def make_whisker():
    s = Shader('HarbourSeal | ivory vibrissae')
    n = s.noise(s.attr('RestPosition'), 39.0, 2.5, 0.54, 0.07)
    c = s.mix((0.300, 0.270, 0.215, 1.0),
              (0.560, 0.520, 0.430, 1.0), n)
    return s.finish(c, 0.413)


MATERIALS = [
    make_coat(), make_nose(), make_eye(), make_lid(),
    make_claw(), make_whisker(), make_nostril()
]
COAT, NOSE, EYE, LID, CLAW, WHISKER, NOSTRIL = range(7)


# ---------------------------------------------------------------------
# Indexed mesh construction and winding validation
# ---------------------------------------------------------------------

class Surface:
    def __init__(self, head=False):
        self.head = head
        self.points = []
        self.fields = []
        self.optics = []
        self.faces = []
        self.materials = []

    def vertex(self, p, mouth=0.10, orbit=0.0, fin=0.0,
               optic=(0.0, 0.0, 0.0)):
        i = len(self.points)
        self.points.append(V(p))
        self.fields.append((float(mouth), float(orbit), float(fin)))
        self.optics.append(tuple(optic))
        return i

    def face(self, indices, mat=COAT):
        loop = []
        for i in indices:
            if not loop or loop[-1] != i:
                loop.append(i)
        if len(loop) > 1 and loop[0] == loop[-1]:
            loop.pop()
        if len(loop) >= 3 and len(set(loop)) == len(loop):
            self.faces.append(tuple(loop))
            self.materials.append(mat)

    def bridge(self, a, b, mat=COAT):
        na, nb = len(a), len(b)
        ia = ib = 0
        while ia < na or ib < nb:
            ta = (ia+1)*nb if ia < na else 10**9
            tb = (ib+1)*na if ib < nb else 10**9
            a0 = a[ia % na]
            b0 = b[ib % nb]
            if ta == tb:
                self.face((a0, a[(ia+1) % na], b[(ib+1) % nb], b0), mat)
                ia += 1
                ib += 1
            elif ta < tb:
                self.face((a0, a[(ia+1) % na], b0), mat)
                ia += 1
            else:
                self.face((a0, b[(ib+1) % nb], b0), mat)
                ib += 1

    def fan(self, ring, pole, mat=COAT):
        for j in range(len(ring)):
            self.face((ring[j], ring[(j+1) % len(ring)], pole), mat)

    def end_web(self, ring):
        n = len(ring)
        for j in range(n//2):
            self.face((ring[j], ring[j+1],
                       ring[(-j-1) % n], ring[-j % n]))

    def oriented_faces(self):
        edges = {}
        for fi, face in enumerate(self.faces):
            for a, b in zip(face, face[1:]+face[:1]):
                key = (min(a, b), max(a, b))
                edges.setdefault(key, []).append((fi, a < b))

        bad = [k for k, v in edges.items() if len(v) != 2]
        if bad:
            raise RuntimeError('Non-manifold surface: %d edges' % len(bad))

        adjacency = [[] for f in self.faces]
        for e in edges.values():
            (a, da), (b, db) = e
            adjacency[a].append((b, da == db))
            adjacency[b].append((a, da == db))

        flip = [None]*len(self.faces)
        result = list(self.faces)
        for seed in range(len(self.faces)):
            if flip[seed] is not None:
                continue
            flip[seed] = False
            stack = [seed]
            component = []
            while stack:
                i = stack.pop()
                component.append(i)
                for j, toggle in adjacency[i]:
                    wanted = flip[i] ^ toggle
                    if flip[j] is None:
                        flip[j] = wanted
                        stack.append(j)
                    elif flip[j] != wanted:
                        raise RuntimeError('Inconsistent surface winding')

            origin = self.points[self.faces[seed][0]]
            volume = 0.0
            for i in component:
                f = self.faces[i]
                if flip[i]:
                    f = tuple(reversed(f))
                result[i] = f
                a = self.points[f[0]] - origin
                for k in range(1, len(f)-1):
                    b = self.points[f[k]] - origin
                    c = self.points[f[k+1]] - origin
                    volume += a.dot(b.cross(c))
            if volume < 0.0:
                for i in component:
                    result[i] = tuple(reversed(result[i]))
        return result

    def build(self, name):
        faces = self.oriented_faces()
        used = sorted({i for f in faces for i in f})
        remap = {old: new for new, old in enumerate(used)}
        faces = [tuple(remap[i] for i in f) for f in faces]
        raw_points = [self.points[i].copy() for i in used]
        world = []

        if self.head:
            for raw in raw_points:
                p = raw.copy()
                f = -p.y

                # Lengthen the muzzle and soften the high cranial dome.
                skull = smoothstep(0.483, 0.603, f)
                skull *= 1.0-smoothstep(0.661, 0.746, f)
                upper = smoothstep(0.263, 0.389, p.z)
                p.y += 0.0140*skull*(0.59+0.41*upper)
                p.z -= 0.0030*skull*smoothstep(0.351, 0.471, p.z)
                p.x *= 1.0+0.050*skull
                p.y += 0.14*max(0.0, f-0.660)*smoothstep(0.660, 0.705, f)    # by hand: a young seal's short muzzle
                world.append(PIVOT + HEAD_ROT @ (p-PIVOT))

            nasal = {i for f, m in zip(faces, self.materials)
                     if m == NOSE for i in f}
            whiskers = {i for f, m in zip(faces, self.materials)
                        if m == WHISKER for i in f}
            front = min(world[i].y for i in nasal)
            scale = 0.300/(PIVOT.y-front)
            for i, p in enumerate(world):
                p.y = PIVOT.y + (p.y-PIVOT.y)*scale
                if i in whiskers:
                    p.y = max(-0.7497, p.y)
        else:
            world = [p.copy() for p in raw_points]

        local = [tuple(p-PIVOT) if self.head else tuple(p) for p in world]
        mesh = bpy.data.meshes.new(name+'_Mesh')
        mesh.from_pydata(local, [], faces)
        mesh.update()

        for material in MATERIALS:
            mesh.materials.append(material)
        for poly, mat in zip(mesh.polygons, self.materials):
            poly.material_index = mat
            poly.use_smooth = True

        rest_data = []
        face_data = []
        fur_data = []
        for p, raw, old in zip(world, raw_points, used):
            rest_data.append(tuple(p))
            face_data.append((raw.x, -raw.y, raw.z) if self.head
                             else (0.0, 0.0, 0.0))

            t = smoothstep(0.386, 0.655, -p.y)
            rear = smoothstep(0.030, 0.548, p.y)
            center_z = 0.177+0.152*t-0.103*rear
            cx = 0.010*sin((p.y+0.430)*5.1)
            fin = self.fields[old][2]
            comb_x = p.x-cx
            comb_z = p.z-center_z
            if fin > 0.0:
                comb_z = comb_z*(1.0-0.62*fin)+p.z*0.62*fin
            comb_x += 0.0021*sin(11.0*p.y+5.0*p.z)
            fur_data.append((comb_x, p.y, comb_z))

        def vector_attribute(label, values):
            attr = mesh.attributes.new(label, 'FLOAT_VECTOR', 'POINT')
            attr.data.foreach_set('vector', [a for v in values for a in v])

        vector_attribute('RestPosition', rest_data)
        vector_attribute('FaceSpace', face_data)
        vector_attribute('FurSpace', fur_data)
        vector_attribute('SkinFields', [self.fields[i] for i in used])
        vector_attribute('Optic', [self.optics[i] for i in used])
        mesh.update()

        # Blend the normals on the overlapping spherical neck surfaces.
        # The movable root retains a continuous round shading profile.
        normals = []
        axis = V((0.0, -cos(radians(27)), sin(radians(27))))
        for vert, p in zip(mesh.vertices, world):
            n = vert.normal.copy()
            delta = p-PIVOT
            radius = delta.length
            along = delta.dot(axis)
            if radius > 0.001:
                radial = delta/radius
                near_surface = 1.0-smoothstep(0.004, 0.015,
                                               abs(radius-0.176))
                front_band = 1.0-smoothstep(0.045, 0.085, abs(along))
                alignment = smoothstep(0.73, 0.94, n.dot(radial))
                weight = near_surface*front_band*alignment
                n = n.lerp(radial, 0.89*weight).normalized()
            normals.append(tuple(n))
        if hasattr(mesh, 'normals_split_custom_set_from_vertices'):
            mesh.normals_split_custom_set_from_vertices(normals)

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if self.head:
            obj.location = PIVOT
        return obj


body = Surface()
head = Surface(True)
N = 24
NECK_A = radians(27.0)
CA, SA = cos(NECK_A), sin(NECK_A)


def neck_point(theta, angle, radius):
    t = radius*sin(theta)
    r = radius*cos(theta)
    return V((r*sin(angle),
              PIVOT.y-t*CA+r*cos(angle)*SA,
              PIVOT.z+t*SA+r*cos(angle)*CA))


def neck_ring(surface, degrees, radius):
    return [surface.vertex(neck_point(radians(degrees), 2*pi*j/N, radius))
            for j in range(N)]


# ---------------------------------------------------------------------
# Loaded torso with a buried forward dome
# ---------------------------------------------------------------------

cap = [neck_ring(body, d, r) for d, r in (
    (72, 0.1635), (51, 0.1680), (34, 0.1720),
    (21, 0.1744), (9, 0.1758), (0, 0.1765)
)]
body.fan(cap[0], body.vertex(neck_point(pi/2, 0.0, 0.161)))
for a, b in zip(cap, cap[1:]):
    body.bridge(a, b)

# y, center x, half width, mid-height, crown, contact height, lean
trunk_profile = [
    (-0.390,  0.0000, 0.1880, 0.189, 0.371, 0.0090, 0.070),
    (-0.354,  0.0010, 0.1960, 0.184, 0.374, 0.0015, 0.052),
    (-0.323,  0.0020, 0.2020, 0.181, 0.376, 0.0000, 0.038),
    (-0.266,  0.0045, 0.2070, 0.177, 0.377, 0.0000, 0.022),
    (-0.207,  0.0070, 0.2100, 0.174, 0.375, 0.0000, 0.010),
    (-0.153,  0.0085, 0.2110, 0.170, 0.368, 0.0000, 0.004),
    (-0.096,  0.0100, 0.2070, 0.165, 0.357, 0.0000, 0.000),
    (-0.026,  0.0105, 0.2010, 0.159, 0.344, 0.0000, 0.000),
    ( 0.045,  0.0090, 0.1935, 0.149, 0.325, 0.0000, 0.000),
    ( 0.115,  0.0050, 0.1835, 0.138, 0.303, 0.0000, 0.000),
    ( 0.184,  0.0005, 0.1710, 0.127, 0.276, 0.0000, 0.000),
    ( 0.245, -0.0045, 0.1560, 0.115, 0.248, 0.0000, 0.000),
    ( 0.300, -0.0080, 0.1410, 0.102, 0.221, 0.0000, 0.000),
    ( 0.344, -0.0100, 0.1290, 0.093, 0.198, 0.0000, 0.000),
    ( 0.381, -0.0110, 0.1170, 0.085, 0.180, 0.0000, 0.000),
    ( 0.413, -0.0110, 0.1070, 0.080, 0.164, 0.0010, 0.000),
    ( 0.440, -0.0100, 0.0990, 0.076, 0.153, 0.0040, 0.000),
    ( 0.463, -0.0090, 0.0940, 0.073, 0.145, 0.0080, 0.000),
    ( 0.482, -0.0070, 0.0900, 0.071, 0.139, 0.0120, 0.000)
]

trunk = []
for row, (y, cx, rx, cz, top, bottom, lean) in enumerate(trunk_profile):
    ring = []
    for j in range(N):
        a = 2*pi*j/N
        ss, cc = sin(a), cos(a)
        asym = 1.0+0.015*ss*sin(5.4*y+1.7)
        x = cx+rx*ss*asym
        if cc >= 0.0:
            z = cz+(top-cz)*cc
        else:
            flatten = min(1.0, -cc*(1.0+0.104*min(1.0, row/3.0)))
            z = cz-(cz-bottom)*flatten
            x += 0.0105*ss*(-cc)*min(1.0, row/3.0)
        if z > bottom+0.005:
            z += 0.0021*ss*sin(4.7*y+0.1)*(1.0-cc*cc)
        yy = y+lean*cc+0.0028*ss*sin(y*6.3)
        ring.append(body.vertex((x, yy, max(0.0, z))))
    trunk.append(ring)

body.bridge(cap[-1], trunk[0])

for i in range(len(trunk)-1):
    for j in range(N):
        k = (j+1) % N

        # Shoulder openings.
        if 2 <= i < 5 and (6 <= j < 10 or 14 <= j < 18):
            continue

        # Dorsal opening for a continuous tail.
        if i >= len(trunk)-3 and j in (0, 23):
            continue

        body.face((trunk[i][j], trunk[i][k], trunk[i+1][k], trunk[i+1][j]))


# ---------------------------------------------------------------------
# Pectoral flippers and claws
# ---------------------------------------------------------------------

def claw(base, direction, length, radius):
    axis = V(direction).normalized()
    lateral = axis.cross(V((0, 0, 1))).normalized()
    up = lateral.cross(axis).normalized()
    rings = []
    for t, rf in ((0.0, 0.83), (0.42, 1.0), (0.80, 0.57)):
        center = base+axis*(length*t)
        center.z -= 0.0021*t*t
        ring = []
        for j in range(5):
            angle = 2*pi*j/5
            p = center+radius*rf*(lateral*cos(angle)+up*0.72*sin(angle))
            ring.append(body.vertex(p, fin=1.0))
        rings.append(ring)
    body.face(tuple(reversed(rings[0])), CLAW)
    for a, b in zip(rings, rings[1:]):
        body.bridge(a, b, CLAW)
    tip = base+axis*length
    tip.z -= 0.0031
    body.fan(rings[-1], body.vertex(tip, fin=1.0), CLAW)


def front_flipper(side):
    def idx(j):
        return (side*j) % N

    root = [
        trunk[2][idx(8)], trunk[2][idx(7)], trunk[2][idx(6)],
        trunk[3][idx(6)], trunk[4][idx(6)], trunk[5][idx(6)],
        trunk[5][idx(7)], trunk[5][idx(8)], trunk[5][idx(9)],
        trunk[5][idx(10)], trunk[4][idx(10)], trunk[3][idx(10)],
        trunk[2][idx(10)], trunk[2][idx(9)]
    ]
    previous = root

    profiles = [
        ((0.198,-0.330,0.107), (0.180,-0.163,0.068), 0.059,0.037),
        ((0.236,-0.306,0.066), (0.188,-0.143,0.043), 0.040,0.026),
        ((0.265,-0.253,0.038), (0.194,-0.120,0.025), 0.025,0.015),
        ((0.280,-0.184,0.024), (0.199,-0.093,0.017), 0.016,0.007)
    ]

    def adjust(p, progress):
        x, y, z = p
        if side < 0:
            y -= 0.020*progress
            z += 0.0025*progress*(0.5+0.5*sin(34*y))
        else:
            y += 0.004*progress
        return V((side*x, y, max(0.0008, z)))

    for ri, (a0, b0, height, bulge) in enumerate(profiles):
        a0, b0 = V(a0), V(b0)
        ring = []
        for j in range(14):
            a = 2*pi*j/14
            u = (1.0-cos(a))*0.5
            p = a0.lerp(b0, u)
            p.x += bulge*sin(a)
            p.z += height*sin(a)
            p.y += 0.005*sin(a)
            p = adjust(p, (ri+1)/5.0)
            ring.append(body.vertex(p, fin=0.24+ri*0.16))
        body.bridge(previous, ring)
        previous = ring

    tip_samples = {}
    tip_y = [
        -0.034, -0.015, -0.011, -0.017,
        -0.008, -0.007, -0.015,
        -0.011, -0.014, -0.023,
        -0.020, -0.023, -0.036,
        -0.034, -0.039, -0.054
    ]

    for ri, t in enumerate((0.0, 0.26, 0.51, 0.73, 0.925, 1.0)):
        half = 10 if ri < 2 else 15
        ring = []
        for j in range(2*half):
            k = j if j <= half else 2*half-j
            u = k/half
            dorsal = j <= half
            envelope = sin(pi*u)**0.58
            if half == 15:
                ridge = 0.0 if k % 3 == 0 else 1.0
                end_y = tip_y[k]
            else:
                ridge = 0.5-0.5*cos(10*pi*u)
                a = 15*u
                lo = min(14, int(a))
                end_y = tip_y[lo]+(tip_y[lo+1]-tip_y[lo])*(a-lo)

            start_x = 0.284-0.079*u
            start_y = -0.123+0.052*u
            end_x = 0.279-0.073*u-0.005*u*u
            x = start_x*(1-t)+end_x*t+0.0037*sin(pi*t)*(1-u)
            y = start_y*(1-t)+end_y*t
            h = (0.012*(1-t)+0.0033*t)*envelope
            zc = 0.0154-0.0047*t-0.0019*u
            if dorsal:
                z = zc+h+(0.0014+0.0028*t)*ridge*envelope
            else:
                z = zc-0.91*h
            if k in (0, half):
                z = zc

            p = adjust((x, y, z), 0.85+0.15*t)
            if k == 0 and ri == 1:
                p.x = side*0.285
            if abs(p.x) > 0.285:
                p.x = side*0.285
            vi = body.vertex(p, fin=0.88+0.12*t)
            ring.append(vi)

            if ri == 4 and dorsal and k % 3 in (1, 2):
                digit = k//3
                tip_samples.setdefault(digit, []).append(p.copy())

        body.bridge(previous, ring)
        previous = ring

    body.end_web(previous)
    for digit in range(5):
        p = (tip_samples[digit][0]+tip_samples[digit][1])*0.5
        p.y -= 0.0035
        p.z -= 0.0024
        length = (0.0138-0.00070*digit)*random.uniform(0.94, 1.06)
        direction = (side*(0.105-0.049*digit), 1.0, -0.065)
        claw(p, direction, length, (0.00265-0.00015*digit)*
             random.uniform(0.96, 1.04))


front_flipper(1)
front_flipper(-1)


# ---------------------------------------------------------------------
# Closely paired hind flippers
# ---------------------------------------------------------------------

last = trunk[-1]
seam = [
    last[0],
    body.vertex((-0.007, 0.486, 0.109), fin=0.15),
    body.vertex((-0.007, 0.490, 0.073), fin=0.22),
    body.vertex((-0.007, 0.486, 0.038), fin=0.15),
    last[12]
]

pelvic_rings = {}


def hind_flipper(side):
    root = [last[(side*j) % N] for j in range(6, -1, -1)]
    root += seam[1:4]
    root += [last[(side*j) % N] for j in range(12, 6, -1)]
    previous = root
    correction = 0.0 if side > 0 else -0.0055
    profiles = [
        (0.505, 0.091, 0.0015, 0.070, 0.052, 0.003),
        (0.536, 0.091, 0.0016, 0.067, 0.039, 0.006),
        (0.568, 0.092, 0.0018, 0.068, 0.030, 0.009),
        (0.600, 0.096, 0.0018, 0.072, 0.024, 0.012)
    ]

    for ri, (y, outer, inner, cz, thick, lift) in enumerate(profiles):
        ring = []
        for j in range(16):
            a = 2*pi*j/16
            u = (1.0-cos(a))*0.5
            x = outer*(1-u)+inner*u
            z = cz+thick*sin(a)+lift*(1-u)
            yy = y+0.006*(1-u)+correction*(ri+1)/4.0
            center = -0.007+0.004*(ri+1)/4.0
            x = center+side*x
            if side < 0:
                z += 0.0015*(ri+1)/4.0
            ring.append(body.vertex((x, yy, z), fin=0.31+ri*0.15))

        if ri == 0:
            pelvic_rings[side] = ring
            for j in range(16):
                if j in (5, 6):
                    continue
                body.face((previous[j], previous[(j+1) % 16],
                           ring[(j+1) % 16], ring[j]))
        else:
            body.bridge(previous, ring)
        previous = ring

    lengths = [
        0.725, 0.747, 0.750, 0.736,
        0.731, 0.730, 0.717,
        0.717, 0.715, 0.705,
        0.715, 0.718, 0.712,
        0.729, 0.731, 0.720
    ]

    for ri, t in enumerate((0.0, 0.20, 0.43, 0.64, 0.81, 0.935, 1.0)):
        half = 10 if ri < 2 else 15
        ring = []
        for j in range(2*half):
            k = j if j <= half else 2*half-j
            u = k/half
            dorsal = j <= half
            if half == 15:
                digit = 0.0 if k % 3 == 0 else 1.0
                end_y = lengths[k]
            else:
                digit = 0.5-0.5*cos(10*pi*u)
                a = 15*u
                lo = min(14, int(a))
                end_y = lengths[lo]+(lengths[lo+1]-lengths[lo])*(a-lo)

            envelope = sin(pi*u)**0.55
            outer = 0.101+0.014*sin(pi*t*0.84)
            inner = 0.0018-0.0009*t
            x = outer*(1-u)+inner*u
            x += 0.004*sin(pi*u)*sin(pi*t)
            center = -0.003+0.0025*t
            x = side*x+center

            y0 = 0.618+0.006*(1-u)
            y = y0*(1-t)+end_y*t+correction
            if side < 0:
                y -= (0.0018+0.0015*sin(k*1.7))*t*t

            cy = 0.078+0.015*(1-u)+0.020*t*t
            cy += 0.004*sin(2.8*u+side*0.35)*t
            if side < 0:
                cy += 0.003+0.004*t

            h = (0.020*(1-t)+0.0038*t)*envelope
            if dorsal:
                z = cy+h+digit*(0.004+0.0024*t)*envelope
                z -= (1.0-digit)*0.0022*envelope
            else:
                z = cy-0.86*h-digit*0.0016*envelope
            if k in (0, half):
                z = cy

            ring.append(body.vertex((x, y, z), fin=0.89+0.11*t))

        body.bridge(previous, ring)
        previous = ring

    body.end_web(previous)


hind_flipper(1)
hind_flipper(-1)

# Continuous dorsal tail root, grown from the pelvic saddle.
tail_boundary = [
    trunk[-3][0],
    trunk[-3][1],
    trunk[-2][1],
    trunk[-1][1],
    pelvic_rings[1][5],
    pelvic_rings[1][6],
    pelvic_rings[1][7],
    seam[1],
    pelvic_rings[-1][7],
    pelvic_rings[-1][6],
    pelvic_rings[-1][5],
    trunk[-1][-1],
    trunk[-2][-1],
    trunk[-3][-1]
]

previous = tail_boundary
for ri, (y, x, z, rx, rz, tilt) in enumerate((
    (0.483, -0.006, 0.136, 0.0220, 0.0170, 0.018),
    (0.501, -0.004, 0.140, 0.0188, 0.0140, 0.012),
    (0.520, -0.002, 0.135, 0.0135, 0.0100, 0.007),
    (0.534,  0.000, 0.129, 0.0070, 0.0055, 0.003)
)):
    ring = []
    for j in range(14):
        a = 2*pi*j/14
        p = V((x+rx*sin(a), y-tilt*cos(a), z+rz*cos(a)))
        if ri == 0:
            p = p.lerp(body.points[tail_boundary[j]], 0.18)
        ring.append(body.vertex(p, fin=0.21+0.035*ri))
    body.bridge(previous, ring)
    previous = ring
body.fan(previous, body.vertex((0.001, 0.541, 0.124), fin=0.36))


# ---------------------------------------------------------------------
# Movable head, rounded neck root and soft cervical folds
# ---------------------------------------------------------------------

root_rings = [neck_ring(head, d, r) for d, r in (
    (-73, 0.1520), (-54, 0.1610), (-35, 0.1685),
    (-21, 0.1720), (-9, 0.1740), (3, 0.1753), (17, 0.1769)
)]
head.fan(root_rings[0], head.vertex(neck_point(-pi/2, 0.0, 0.148)))
for a, b in zip(root_rings, root_rings[1:]):
    head.bridge(a, b)


def skull_ring(top_f, top_z, bottom_f, bottom_z, width,
               fold=0.0, phase=0.0):
    ring = []
    for j in range(N):
        a = 2*pi*j/N
        cc, ss = cos(a), sin(a)
        f = (top_f+bottom_f)*0.5+(top_f-bottom_f)*0.5*cc
        z = (top_z+bottom_z)*0.5+(top_z-bottom_z)*0.5*cc
        fold_weight = 0.12+0.88*abs(ss)
        fold_weight *= 1.0-0.32*cc
        ripple = fold*fold_weight*(0.82+0.18*sin(3*a+phase))
        x = (width-ripple)*ss
        z -= ripple*cc
        f += 0.0025*ss*sin(phase+0.5)
        f += 0.0018*sin(2*a+phase)*fold_weight
        ring.append(head.vertex((x, -f, z)))
    return ring


H1 = skull_ring(0.466, 0.406, 0.612, 0.126, 0.166, 0.0000, 0.2)
fold_a = skull_ring(0.477, 0.412, 0.621, 0.138, 0.162, 0.0008, 0.8)
fold_b = skull_ring(0.489, 0.419, 0.632, 0.151, 0.158, 0.0000, 1.1)
H2 = skull_ring(0.502, 0.426, 0.641, 0.166, 0.153, 0.0010, 1.4)
H3 = skull_ring(0.535, 0.445, 0.658, 0.204, 0.145, 0.0000, 1.8)
H4 = skull_ring(0.568, 0.460, 0.675, 0.225, 0.138, 0.0000, 2.0)

transition = [root_rings[-1], H1, fold_a, fold_b, H2, H3, H4]
for a, b in zip(transition, transition[1:]):
    head.bridge(a, b)


# Half contours from crown around cheek to chin.
face_profiles = [
    [
        (0.000,0.600,0.468), (0.035,0.602,0.464),
        (0.068,0.607,0.452), (0.096,0.616,0.434),
        (0.116,0.625,0.406), (0.130,0.632,0.374),
        (0.133,0.641,0.341), (0.127,0.651,0.310),
        (0.114,0.663,0.286), (0.096,0.672,0.267),
        (0.070,0.680,0.249), (0.037,0.686,0.237),
        (0.000,0.688,0.233)
    ],
    [
        (0.000,0.635,0.463), (0.033,0.637,0.459),
        (0.064,0.642,0.449), (0.091,0.649,0.425),
        (0.109,0.655,0.396), (0.118,0.660,0.366),
        (0.120,0.666,0.336), (0.116,0.675,0.306),
        (0.105,0.684,0.283), (0.089,0.687,0.269),
        (0.067,0.694,0.251), (0.035,0.697,0.241),
        (0.000,0.699,0.238)
    ],
    [
        (0.000,0.662,0.451), (0.030,0.664,0.447),
        (0.057,0.669,0.434), (0.081,0.677,0.413),
        (0.094,0.683,0.388), (0.102,0.686,0.362),
        (0.104,0.689,0.336), (0.103,0.695,0.308),
        (0.096,0.704,0.284), (0.084,0.701,0.269),
        (0.064,0.707,0.256), (0.034,0.711,0.246),
        (0.000,0.713,0.243)
    ],
    [
        (0.000,0.683,0.429), (0.024,0.685,0.425),
        (0.047,0.689,0.414), (0.065,0.695,0.397),
        (0.073,0.699,0.378), (0.080,0.704,0.357),
        (0.086,0.710,0.331), (0.089,0.715,0.305),
        (0.084,0.718,0.284), (0.075,0.714,0.269),
        (0.057,0.719,0.260), (0.030,0.722,0.251),
        (0.000,0.723,0.248)
    ],
    [
        (0.000,0.699,0.400), (0.018,0.700,0.398),
        (0.034,0.703,0.391), (0.047,0.708,0.381),
        (0.053,0.714,0.365), (0.058,0.721,0.346),
        (0.070,0.727,0.325), (0.075,0.730,0.304),
        (0.072,0.730,0.284), (0.063,0.726,0.2822),
        (0.049,0.729,0.263), (0.026,0.731,0.256),
        (0.000,0.732,0.253)
    ],
    [
        (0.000,0.718,0.367), (0.015,0.719,0.364),
        (0.030,0.720,0.358), (0.041,0.722,0.350),
        (0.048,0.729,0.337), (0.055,0.734,0.324),
        (0.061,0.738,0.311), (0.062,0.739,0.297),
        (0.058,0.737,0.285), (0.049,0.733,0.2796),
        (0.039,0.735,0.266), (0.021,0.736,0.260),
        (0.000,0.737,0.257)
    ],
    [
        (0.000,0.734,0.348), (0.014,0.735,0.347),
        (0.024,0.737,0.343), (0.037,0.736,0.329),
        (0.042,0.741,0.324), (0.047,0.744,0.316),
        (0.049,0.746,0.305), (0.048,0.745,0.296),
        (0.044,0.743,0.286), (0.037,0.739,0.2778),
        (0.029,0.741,0.269), (0.015,0.741,0.265),
        (0.000,0.741,0.263)
    ]
]


def lip_distance(j, row):
    if row < 6:
        return 0.08
    if j == 9:
        return 0.00012 if row > 8 else 0.0060
    if j == 8:
        return 0.009
    if j == 10:
        return 0.008
    return 0.030


# By hand: fuller, rounded whisker pads.
for row, amount in ((8, 0.35), (9, 0.75), (10, 1.0), (11, 1.0)):
    profile = face_profiles[row-5]
    for j, w in ((5, 0.35), (6, 0.85), (7, 1.0), (8, 0.7)):
        x, f, z = profile[j]
        profile[j] = (x+0.0070*w*amount, f+0.0076*w*amount, z+0.0010*w*amount)

facial = []
for row, profile in enumerate(face_profiles, start=5):
    ring = []
    for j in range(N):
        jj = j if j <= 12 else 24-j
        side = 1 if j <= 12 else -1
        x, f, z = profile[jj]
        if jj not in (0, 12):
            f += side*0.00065*sin(0.7*jj+row)
            z += side*0.00085*sin(0.4*jj+0.6*row)
        ring.append(head.vertex((side*x, -f, z),
                                mouth=lip_distance(jj, row)))
    facial.append(ring)

head.bridge(H4, facial[0])
for row in range(5, 11):
    a, b = facial[row-5], facial[row-4]
    for j in range(N):
        k = (j+1) % N
        if 6 <= row < 9 and (3 <= j < 6 or 18 <= j < 21):
            continue
        if row == 10 and (j < 3 or j >= 21):
            continue
        head.face((a[j], a[k], b[k], b[j]))


# ---------------------------------------------------------------------
# Continuous eye sockets and wet convex corneas
# ---------------------------------------------------------------------

def build_eye(side):
    def at(row, j):
        return facial[row-5][(side*j) % N]

    boundary = [
        at(6,3), at(7,3), at(8,3), at(9,3),
        at(9,4), at(9,5), at(9,6), at(8,6),
        at(7,6), at(6,6), at(6,5), at(6,4)
    ]
    center = V((side*0.0805, -0.7005, 0.3685+side*0.00065))
    normal = V((side*0.500, -0.845, 0.190)).normalized()
    center -= normal*0.0022    # by hand: eyes sunk into the head, a quarter smaller
    across = V((side*0.861, 0.509, 0.0)).normalized()
    up = normal.cross(across)*side
    up.normalize()

    angles = [54, 84, 117, 151, 182, 209, 235, 263, 294, 323, 355, 387]
    outer = []
    for j, degrees in enumerate(angles):
        a = radians(degrees)
        target = center+across*(0.0302*cos(a))+up*(0.0266*sin(a))
        target += normal*(0.0001+0.0018*max(0.0, sin(a)))
        p = target.lerp(head.points[boundary[j]], 0.12)
        outer.append(head.vertex(p, orbit=0.52))
    head.bridge(boundary, outer)
    previous = outer

    specifications = [
        (0.0264, 0.0228, 0.0014, 0.30, COAT),
        (0.0230, 0.0190, 0.0030, 0.75, COAT),
        (0.0204, 0.0164, 0.0032, 1.00, LID),
        (0.0187, 0.0147, 0.0016, 1.00, LID),
        (0.0136, 0.0107, 0.0049, 1.00, EYE),
        (0.0070, 0.0055, 0.0064, 1.00, EYE)
    ]
    for ri, (rx, rz, depth, shadow, mat) in enumerate(specifications):
        ring = []
        for j in range(18):
            a = radians(54)+2*pi*j/18
            u, v = cos(a), sin(a)
            vv = v*(1.0 if v >= 0.0 else 0.96)
            d = depth
            if ri < 3:
                d += 0.0014*max(v, 0.0)-0.00045*max(-v, 0.0)
            p = center+across*(rx*u)+up*(rz*vv)+normal*d
            ring.append(head.vertex(
                p, orbit=shadow, optic=(rx*u/0.0187, rz*vv/0.0147, side)))
        head.bridge(previous, ring, mat)
        previous = ring

    pole = head.vertex(center+normal*0.0068, orbit=1.0,
                       optic=(0.0, 0.0, side))
    head.fan(previous, pole, EYE)


build_eye(1)
build_eye(-1)


# ---------------------------------------------------------------------
# Paired muzzle pads and lip
# ---------------------------------------------------------------------

H10, H11 = facial[5], facial[6]

center_profile = {
    3: (0.7420, 0.3115),
    4: (0.7420, 0.3075),
    5: (0.7418, 0.3034),
    6: (0.7418, 0.2980),
    7: (0.7416, 0.2925),
    8: (0.7415, 0.2875),
    9: (0.7400, 0.2788),
    10:(0.7430, 0.2765),
    11:(0.7430, 0.2695)
}

mid_profile = {
    3: (0.0205, 0.7440, 0.3150),
    4: (0.0220, 0.7480, 0.3115),
    5: (0.0240, 0.7538, 0.3075),
    6: (0.0250, 0.7560, 0.3020),
    7: (0.0240, 0.7555, 0.2960),
    8: (0.0220, 0.7512, 0.2885),
    9: (0.0190, 0.7420, 0.2772),
    10:(0.0145, 0.7440, 0.2735),
    11:(0.0075, 0.7430, 0.2680)
}

mid = {1: {}, -1: {}}
central = {}
for j in range(3, 12):
    f, z = center_profile[j]
    central[j] = head.vertex((0.0, -f, z), mouth=lip_distance(j, 11))
    for side in (1, -1):
        x, f, z = mid_profile[j]
        mid[side][j] = head.vertex((side*x, -f, z+side*0.00035),
                                    mouth=lip_distance(j, 11))

central[12] = H11[12]
for side in (1, -1):
    mid[side][12] = H11[12]
    for j in range(3, 12):
        a = H11[(side*j) % N]
        b = H11[(side*(j+1)) % N]
        head.face((a, b, mid[side][j+1], mid[side][j]))
        head.face((mid[side][j], mid[side][j+1],
                   central[j+1], central[j]))


# ---------------------------------------------------------------------
# Rhinarium with two recessed, tapered V-shaped nostrils
# ---------------------------------------------------------------------

nose_boundary = [
    H10[0], H10[1], H10[2], H10[3], H11[3],
    mid[1][3], central[3], mid[-1][3], H11[-3],
    H10[-3], H10[-2], H10[-1]
]

nose_shape = [
    (0.0000, 0.7380, 0.3555),
    (0.0150, 0.7388, 0.3545),
    (0.0270, 0.7405, 0.3500),
    (0.0325, 0.7430, 0.3410),
    (0.0270, 0.7460, 0.3280),
    (0.0120, 0.7470, 0.3180),
    (0.0000, 0.7470, 0.3155)
]

# By hand: a smaller, duller nose.
def nose_plane(z):
    return 0.7418-0.20*(z-0.3368)


nose_shape = [(x*0.66, nose_plane(z)-0.0012, 0.3350+(z-0.3365)*0.80) for x, f, z in nose_shape]

nose_outer = []
for j in range(12):
    k = j if j <= 6 else 12-j
    side = 1 if j <= 6 else -1
    x, f, z = nose_shape[k]
    nose_outer.append(head.vertex((side*x, -f, z)))
head.bridge(nose_boundary, nose_outer)

nose_front = []
for j in range(12):
    k = j if j <= 6 else 12-j
    side = 1 if j <= 6 else -1
    x, f, z = nose_shape[k]
    x *= 0.90
    z = 0.3368+(z-0.3368)*0.91
    f = nose_plane(z)-0.0010*(x/0.018)**2
    nose_front.append(head.vertex((side*x, -f, z)))

head.bridge(nose_outer, nose_front, NOSE)

septum = [
    nose_front[0],
    head.vertex((0.0, -nose_plane(0.3453)-0.0004, 0.3453)),
    head.vertex((0.0, -nose_plane(0.3368)-0.0004, 0.3368)),
    head.vertex((0.0, -nose_plane(0.3276)-0.0004, 0.3276)),
    nose_front[6]
]

for side in (1, -1):
    boundary = [nose_front[(side*j) % 12] for j in range(7)]
    boundary += [septum[3], septum[2], septum[1]]
    previous = boundary
    for ri, (ru, rv, forward, mat) in enumerate((
        (0.0027, 0.0102, 0.0005, NOSE),
        (0.0015, 0.0092, -0.0004, NOSE),
        (0.0007, 0.0080, -0.0045, NOSTRIL)
    )):
        ring = []
        for j in range(10):
            a = radians(-36)+2*pi*j/10.0
            v = cos(a)
            u = sin(a)
            z = 0.3369+rv*v-0.0016*u
            taper = 0.89+0.11*v
            x = max(0.0006, 0.0082+0.0056*v+ru*u*taper)
            f = nose_plane(z)+forward
            ring.append(head.vertex((side*x, -f, z)))
        head.bridge(previous, ring, mat)
        previous = ring
    pole = head.vertex((side*0.0082, -0.7340, 0.3362))
    head.fan(previous, pole, NOSTRIL)


# ---------------------------------------------------------------------
# Pale, irregularly fanned tapered vibrissae
# ---------------------------------------------------------------------

def vibrissa(start, side, length, sweep, lift, sag, thickness, phase):
    def point(t):
        lateral = length*(0.925*t+0.075*sin(t*pi*0.5))
        aft = sweep*t*t-0.0047*sin(pi*t)
        height = lift*t-sag*t*t+0.0034*sin(pi*t)
        height += 0.00065*sin(2*pi*t+phase)*sin(pi*t)
        return start+V((side*lateral, aft, height))

    rings = []
    for t, rf in ((0.0, 1.0), (0.31, 0.86),
                  (0.64, 0.54), (0.89, 0.24)):
        p = point(t)
        tangent = (point(t+0.001)-point(t-0.001)).normalized()
        u = tangent.cross(V((0.0, 0.0, 1.0))).normalized()
        v = tangent.cross(u).normalized()
        ring = []
        for j in range(4):
            a = j*pi*0.5+0.37
            ring.append(head.vertex(p+thickness*rf*(u*cos(a)+v*sin(a))))
        rings.append(ring)

    head.face(tuple(reversed(rings[0])), WHISKER)
    for a, b in zip(rings, rings[1:]):
        head.bridge(a, b, WHISKER)
    head.fan(rings[-1], head.vertex(point(1.0)), WHISKER)


pad_points = [head.points[i] for i in
              list(H10)+list(H11)+list(mid[1].values())+list(mid[-1].values())+list(central.values())]
for n, (side, x0, z0) in enumerate(ROOTS):
    if n % 2 and n % 7:
        continue
    near = sorted(pad_points, key=lambda q: (q.x-side*x0)**2+(q.z-z0)**2)[:4]
    weights = [1.0/(1e-7+(q.x-side*x0)**2+(q.z-z0)**2) for q in near]
    y0 = sum(q.y*w for q, w in zip(near, weights))/sum(weights)
    out = (x0-0.012)/0.037
    vibrissa(V((side*x0, y0+0.0012, z0)), side,
             random.uniform(0.045, 0.105)*(0.70+0.30*out), random.uniform(0.000, 0.030)+0.012*out,
             random.uniform(-0.006, 0.010), random.uniform(0.016, 0.046),
             random.uniform(0.00030, 0.00044), random.uniform(0.0, 2*pi))


# By hand: two short pale whiskers over each eye.
face_points = [head.points[i] for ring in facial for i in ring]
for side in (1, -1):
    for x0, z0, length in ((0.0560, 0.4040, 0.036), (0.0640, 0.4075, 0.028)):
        near = sorted(face_points, key=lambda q: (q.x-side*x0)**2+(q.z-z0)**2)[:3]
        weights = [1.0/(1e-7+(q.x-side*x0)**2+(q.z-z0)**2) for q in near]
        y0 = sum(q.y*w for q, w in zip(near, weights))/sum(weights)
        vibrissa(V((side*x0, y0+0.0010, z0)), side, length, -0.006, 0.020, 0.014, 0.00036, x0*90)


# ---------------------------------------------------------------------
# Final two-object assembly
# ---------------------------------------------------------------------

triangle_count = sum(len(f)-2 for f in body.faces)
triangle_count += sum(len(f)-2 for f in head.faces)

if triangle_count > 6000:
    raise RuntimeError('Triangle budget exceeded: %d' % triangle_count)

seal = body.build('HarbourSeal')
moving_head = head.build('Move_Head')

moving_head.parent = seal
moving_head.matrix_parent_inverse = mathutils.Matrix.Identity(4)
moving_head.location = PIVOT
moving_head.rotation_mode = 'XYZ'

for obj in (seal, moving_head):
    obj.data.update()
    obj.data.calc_loop_triangles()

actual_triangles = sum(len(obj.data.loop_triangles)
                       for obj in (seal, moving_head))

assert actual_triangles <= 6000
assert abs(min(v.co.z for v in seal.data.vertices)) < 0.000001

seal['triangle_count_including_head'] = actual_triangles
seal['species'] = 'Phoca vitulina'
moving_head['joint_range_degrees'] = 20.0
