import bpy
import bmesh
import math
import random
from mathutils import Vector

SEED = 824617
random.seed(SEED)
rng = random.Random(SEED)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
FLOOR = 0.65

verts = []
faces = []
mat_ids = []
details = []
fields = []
materials = []


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def mix(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, w):
    return exp(-((x / w) ** 2))


def angle_delta(a, b):
    return math.atan2(sin(a - b), cos(a - b))


def vertex(p, field=(0.0, 0.0, 0.0)):
    i = len(verts)
    verts.append(tuple(p))
    fields.append(tuple(field))
    return i


def face(ids, material, priority=1.0):
    faces.append(tuple(ids))
    mat_ids.append(material)
    details.append(float(priority))


def triangle_count():
    return sum(len(f) - 2 for f in faces)


def frame(t):
    t = Vector(t).normalized()
    reference = Vector((0.0, 0.0, 1.0))
    if abs(t.dot(reference)) > 0.91:
        reference = Vector((0.0, 1.0, 0.0))
    a = t.cross(reference).normalized()
    return a, t.cross(a).normalized()


def catmull(points, i, t):
    a = points[max(0, i - 1)]
    b = points[i]
    c = points[i + 1]
    d = points[min(len(points) - 1, i + 2)]
    return 0.5 * (
        2.0 * b
        + (c - a) * t
        + (2.0 * a - 5.0 * b + 4.0 * c - d) * t * t
        + (-a + 3.0 * b - 3.0 * c + d) * t ** 3
    )


def bezier(a, b, c, d, t):
    q = 1.0 - t
    return (
        a * (q ** 3)
        + b * (3.0 * q * q * t)
        + c * (3.0 * q * t * t)
        + d * (t ** 3)
    )


# ---------------------------------------------------------------------------
# Single-Principled materials using object space and continuous point fields.
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name, base):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.material.diffuse_color = (*base, 1.0)
        tree = self.material.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()
        self.counter = 0

        self.output = self.node('ShaderNodeOutputMaterial')
        self.bsdf = self.node('ShaderNodeBsdfPrincipled')
        self.links.new(self.bsdf.outputs['BSDF'],
                       self.output.inputs['Surface'])
        self.output.location = (2500, 0)
        self.bsdf.location = (2180, 0)

        self.xyz = self.node('ShaderNodeTexCoord').outputs['Object']

        attr = self.node('ShaderNodeAttribute')
        attr.attribute_name = 'NetFabric'
        separate = self.node('ShaderNodeSeparateXYZ')
        self.put(separate.inputs[0], attr.outputs['Vector'])
        self.a = separate.outputs[0]
        self.b = separate.outputs[1]
        self.c = separate.outputs[2]

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (
            -5000 + (self.counter % 24) * 290,
            2300 - (self.counter // 24) * 310
        )
        self.counter += 1
        return n

    def put(self, socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, Vector)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None, limit=False):
        n = self.node('ShaderNodeMath')
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        n.use_clamp = limit
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def power(self, a, b):
        return self.op('POWER', a, b)

    def limit(self, a):
        return self.op('ADD', a, 0.0, True)

    def band(self, a, low, high):
        return self.op(
            'MULTIPLY', self.sub(a, low),
            1.0 / (high - low), True
        )

    def color(self, a, b, factor):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def tint(self, color, factor):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MULTIPLY'
        self.put(n.inputs[0], 1.0)
        self.put(n.inputs[1], color)
        self.put(n.inputs[2], factor)
        return n.outputs[0]

    def vec(self, operation, a, b=None):
        n = self.node('ShaderNodeVectorMath')
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
            return n.outputs['Value']
        return n.outputs['Vector']

    def combine(self, a, b, c):
        n = self.node('ShaderNodeCombineXYZ')
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        self.put(n.inputs[2], c)
        return n.outputs[0]

    def separate(self, v):
        n = self.node('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def noise(self, scale, detail=3.0, rough=0.62,
              vector=None, distortion=0.0, color=False):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], self.xyz if vector is None else vector)
        self.put(n.inputs['Scale'], scale)
        self.put(n.inputs['Detail'], detail)
        self.put(n.inputs['Roughness'], rough)
        self.put(n.inputs['Distortion'], distortion)
        return n.outputs['Color'] if color else n.outputs['Fac']

    def cells(self, scale, vector=None, edge=False):
        n = self.node('ShaderNodeTexVoronoi')
        n.voronoi_dimensions = '3D'
        n.feature = 'DISTANCE_TO_EDGE' if edge else 'F1'
        if not edge:
            n.distance = 'EUCLIDEAN'
        self.put(n.inputs['Vector'], self.xyz if vector is None else vector)
        self.put(n.inputs['Scale'], scale)
        self.put(n.inputs['Randomness'], 1.0)
        return n.outputs['Distance']

    def patch(self, center, radii, breakup, softness=0.24):
        q = self.vec('SUBTRACT', self.xyz, center)
        q = self.vec('MULTIPLY', q, tuple(1.0 / r for r in radii))
        d = self.vec('LENGTH', q)
        d = self.add(d, self.mul(self.sub(breakup, 0.5), 0.83))
        return self.sub(1.0, self.band(d, 1.0 - softness, 1.0 + softness))

    def bump(self, height, strength, distance, normal=None):
        n = self.node('ShaderNodeBump')
        self.put(n.inputs['Height'], height)
        self.put(n.inputs['Strength'], strength)
        self.put(n.inputs['Distance'], distance)
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs['Normal']

    def finish(self, color, metallic, roughness, normal):
        self.put(self.bsdf.inputs['Base Color'], color)
        self.put(self.bsdf.inputs['Metallic'], metallic)
        self.put(self.bsdf.inputs['Roughness'], roughness)
        self.put(self.bsdf.inputs['Normal'], normal)
        materials.append(self.material)
        return len(materials) - 1


def make_net():
    s = Surface('NetHeap | Crumpled tarred seine web',
                (0.015, 0.022, 0.017))

    large = s.noise(1.42, 5.0, 0.67, distortion=0.39)
    cloud = s.noise(4.35, 5.0, 0.69, distortion=0.46)
    medium = s.noise(16.7, 4.0, 0.66, distortion=0.31)
    fine = s.noise(89.0, 4.0, 0.66)
    grain = s.noise(325.0, 3.0, 0.63)

    # The two continuous fabric coordinates follow the slumped surface.
    # Three scales of displacement disturb both thread families.
    warp0 = s.noise(3.7, 4.0, 0.64, distortion=0.39, color=True)
    warp1 = s.noise(12.6, 4.0, 0.65, distortion=0.43, color=True)
    warp2 = s.noise(39.0, 3.0, 0.64, distortion=0.24, color=True)

    ax, ay, az = s.separate(warp0)
    bx, by, bz = s.separate(warp1)
    cx, cy, cz = s.separate(warp2)

    def shifted(value, sources):
        for noise_value, amount in sources:
            value = s.add(value, s.mul(s.sub(noise_value, 0.5), amount))
        return value

    u = shifted(s.a, ((ax, 0.105), (by, 0.035), (cx, 0.009)))
    v = shifted(s.b, ((ay, 0.091), (bx, 0.039), (cy, 0.010)))

    # Uneven, compressed 15–25 mm knotted diamonds.
    u1 = s.add(u, s.mul(s.sub(az, 0.5), 0.020))
    v1 = s.add(v, s.mul(s.sub(bz, 0.5), 0.013))
    u2 = s.add(u, s.mul(s.sub(by, 0.5), 0.016))
    v2 = s.add(v, s.mul(s.sub(cz, 0.5), 0.007))

    p1 = s.mul(s.add(s.mul(u1, 43.8), s.mul(v1, 54.1)), TAU)
    p2 = s.mul(s.sub(s.mul(u2, 47.7), s.mul(v2, 51.3)), TAU)

    def thread(phase, exponent):
        wave = s.add(0.5, s.mul(0.5, s.op('COSINE', phase)))
        return s.power(wave, exponent)

    web_a = thread(p1, 7.0)
    web_b = thread(p2, 8.0)
    knot = s.mul(web_a, web_b)

    interruption_a = s.band(
        s.add(s.mul(fine, 0.54), s.mul(medium, 0.46)), 0.31, 0.64
    )
    interruption_b = s.band(
        s.add(s.mul(grain, 0.37), s.mul(bz, 0.63)), 0.32, 0.68
    )
    web_a = s.mul(web_a, s.add(0.29, s.mul(interruption_a, 0.71)))
    web_b = s.mul(web_b, s.add(0.25, s.mul(interruption_b, 0.75)))

    web = s.maximum(web_a, web_b)
    web = s.add(s.mul(web, 0.76), s.mul(knot, 0.30))

    # Short crumples and tangled loose yarn interrupt the underlying web.
    crumple_coord = s.combine(
        s.mul(u, 1.04), s.mul(v, 1.17), s.mul(az, 0.107)
    )
    crumple_a = s.noise(13.5, 4.0, 0.65, crumple_coord, 0.62)
    crumple_b = s.noise(31.0, 3.0, 0.63, crumple_coord, 0.49)

    crease_a = s.sub(
        1.0, s.band(s.op('ABSOLUTE', s.sub(crumple_a, 0.465)),
                    0.007, 0.080)
    )
    crease_b = s.sub(
        1.0, s.band(s.op('ABSOLUTE', s.sub(crumple_b, 0.53)),
                    0.009, 0.073)
    )
    crease_a = s.mul(crease_a, s.band(bx, 0.32, 0.64))
    crease_b = s.mul(crease_b, s.band(ay, 0.34, 0.67))

    loose_coord = s.combine(
        s.mul(s.add(u, s.mul(v, 0.37)), 68.0),
        s.mul(s.sub(v, s.mul(u, 0.29)), 121.0),
        s.mul(az, 4.1)
    )
    loose = s.noise(1.0, 3.0, 0.63, loose_coord, 0.61)
    loose = s.band(loose, 0.43, 0.68)

    knot_coord = s.combine(u, v, s.mul(bz, 0.028))
    knot_flecks = s.sub(
        1.0, s.band(s.cells(58.0, knot_coord), 0.055, 0.186)
    )
    knot_flecks = s.mul(knot_flecks, s.band(fine, 0.36, 0.61))

    base = s.color(
        (0.0044, 0.0065, 0.0054),
        (0.0165, 0.0300, 0.0205),
        s.band(large, 0.23, 0.74)
    )
    base = s.color(
        base, (0.026, 0.028, 0.019),
        s.mul(s.band(cloud, 0.41, 0.72), 0.47)
    )

    exposure = s.limit(s.add(s.mul(s.c, 0.88), s.mul(cloud, 0.15)))
    upper = s.band(exposure, 0.36, 0.94)

    tannin_a = s.patch(
        (-1.28, -0.63, 1.15), (0.48, 0.37, 0.51), cloud, 0.42
    )
    tannin_b = s.patch(
        (1.19, 0.13, 1.35), (0.39, 0.32, 0.43), cloud, 0.44
    )
    tannin_c = s.patch(
        (0.34, -1.07, 0.84), (0.39, 0.27, 0.28), medium, 0.40
    )
    tannin = s.maximum(tannin_a, s.maximum(tannin_b, tannin_c))
    tannin = s.maximum(tannin, s.mul(s.band(large, 0.61, 0.79), 0.47))

    base = s.color(
        base, (0.047, 0.030, 0.015),
        s.mul(tannin, s.add(0.41, s.mul(upper, 0.43)))
    )

    shade = s.add(0.34, s.mul(exposure, 0.82))
    shade = s.mul(shade, s.add(0.74, s.mul(crumple_a, 0.46)))
    shade = s.mul(shade, s.sub(1.0, s.mul(crease_a, 0.36)))
    shade = s.mul(shade, s.sub(1.0, s.mul(crease_b, 0.19)))

    color = s.tint(base, shade)
    color = s.tint(color, s.add(0.79, s.mul(web, 0.47)))
    color = s.tint(color, s.add(0.88, s.mul(loose, 0.21)))

    dusty = s.mul(upper, s.band(medium, 0.31, 0.73))
    dusty = s.mul(dusty, s.add(s.mul(web, 0.56), s.mul(fine, 0.44)))
    color = s.color(color, (0.089, 0.084, 0.063), s.mul(dusty, 0.33))

    knot_light = s.mul(s.maximum(knot, knot_flecks), exposure)
    color = s.color(color, (0.069, 0.076, 0.057),
                    s.mul(knot_light, 0.29))

    # A small flat repair with greener replacement yarn and a ragged margin.
    repair = s.patch(
        (-0.66, -0.48, 1.49), (0.226, 0.162, 0.55), medium, 0.19
    )
    repair_phase_a = s.mul(
        s.add(s.mul(u, 41.7), s.mul(v, 55.3)), TAU
    )
    repair_phase_b = s.mul(
        s.sub(s.mul(u, 48.2), s.mul(v, 49.7)), TAU
    )
    repair_threads = s.maximum(
        thread(repair_phase_a, 5.0), thread(repair_phase_b, 5.5)
    )
    repair_threads = s.mul(
        repair_threads, s.add(0.39, s.mul(interruption_a, 0.61))
    )
    mend = s.mul(repair, repair_threads)
    color = s.color(color, (0.022, 0.082, 0.062), s.mul(mend, 0.83))

    # Entrained scraps and minute pale fish scales.
    weed_coord = s.combine(
        s.mul(s.add(u, s.mul(v, 0.54)), 19.0),
        s.mul(s.sub(v, s.mul(u, 0.51)), 75.0),
        s.mul(bz, 3.4)
    )
    weed_n = s.noise(1.0, 3.0, 0.65, weed_coord, 0.68)
    weed = s.mul(
        s.band(weed_n, 0.657, 0.756),
        s.maximum(tannin, s.band(cloud, 0.58, 0.73))
    )
    color = s.color(color, (0.143, 0.093, 0.024), s.mul(weed, 0.69))

    scale_coord = s.combine(
        s.mul(u, 0.93), s.mul(v, 1.37), s.mul(bz, 0.038)
    )
    scales = s.sub(
        1.0, s.band(s.cells(26.0, scale_coord), 0.051, 0.122)
    )
    scales = s.mul(scales, s.band(medium, 0.56, 0.70))
    scales = s.mul(scales, s.band(fine, 0.39, 0.65))
    color = s.color(color, (0.285, 0.322, 0.299), s.mul(scales, 0.75))

    salt = s.mul(s.band(grain, 0.684, 0.797),
                 s.band(cloud, 0.53, 0.72))
    color = s.color(color, (0.179, 0.183, 0.148), s.mul(salt, 0.24))

    yarn_height = s.add(s.mul(web, 0.58), s.mul(loose, 0.16))
    yarn_height = s.add(yarn_height, s.mul(knot_flecks, 0.19))
    yarn_height = s.add(yarn_height, s.mul(mend, 0.24))
    yarn_height = s.add(yarn_height, s.mul(scales, 0.19))
    yarn_height = s.add(yarn_height, s.mul(weed, 0.22))

    crumple_height = s.add(s.mul(crumple_a, 0.61),
                           s.mul(crumple_b, 0.39))
    crumple_height = s.sub(crumple_height, s.mul(crease_a, 0.22))
    crumple_height = s.sub(crumple_height, s.mul(crease_b, 0.12))

    normal = s.bump(grain, 0.23, 0.00055)
    normal = s.bump(yarn_height, 0.57, 0.00165, normal)
    normal = s.bump(crumple_height, 0.53, 0.0062, normal)

    roughness = s.add(0.853, s.mul(cloud, 0.085))
    roughness = s.add(roughness, s.mul(fine, 0.055))
    roughness = s.minimum(0.995, s.maximum(0.85, roughness))

    return s.finish(color, 0.0, roughness, normal)


def make_foam(name, base, faded, dirt):
    s = Surface(name, base)
    cloud = s.noise(4.1, 5.0, 0.63, distortion=0.36)
    wear = s.noise(21.0, 5.0, 0.67)
    fleck = s.noise(105.0, 4.0, 0.66)
    pores = s.sub(1.0, s.band(s.cells(207.0), 0.08, 0.25))
    gouges = s.sub(1.0, s.band(s.cells(46.0), 0.057, 0.182))

    erosion = s.mul(s.band(wear, 0.53, 0.69),
                    s.band(fleck, 0.31, 0.59))

    color = s.color(base, faded, s.band(cloud, 0.25, 0.73))
    color = s.color(color, dirt, s.mul(erosion, 0.65))

    radial = s.op('SQRT', s.add(s.mul(s.a, s.a), s.mul(s.b, s.b)))
    ends = s.band(s.op('ABSOLUTE', s.c), 0.59, 0.99)

    bore = s.mul(ends, s.sub(1.0, s.band(radial, 0.18, 0.30)))
    lip = s.mul(ends, s.sub(1.0, s.band(radial, 0.29, 0.54)))
    grime = s.mul(ends, s.add(0.23, s.mul(wear, 0.53)))

    color = s.color(color, dirt, s.mul(grime, 0.62))
    color = s.color(color, (0.105, 0.074, 0.039), s.mul(lip, 0.69))
    color = s.color(color, (0.020, 0.016, 0.011), s.mul(bore, 0.97))
    color = s.tint(color, s.add(0.76, s.mul(fleck, 0.40)))
    color = s.color(color, dirt, s.mul(pores, 0.37))
    color = s.color(color, dirt, s.mul(gouges, 0.49))

    scratches = s.noise(
        43.0, 3.0, 0.62,
        s.vec('MULTIPLY', s.xyz, (1.3, 1.7, 6.3)), 0.23
    )
    scratches = s.band(scratches, 0.66, 0.77)
    color = s.color(color, faded, s.mul(scratches, 0.45))

    chalk = s.mul(s.band(fleck, 0.64, 0.79),
                  s.band(cloud, 0.43, 0.65))
    color = s.color(color, (0.741, 0.726, 0.636), s.mul(chalk, 0.33))

    height = s.sub(s.mul(fleck, 0.56), s.mul(pores, 0.74))
    height = s.sub(height, s.mul(scratches, 0.38))
    normal = s.bump(height, 0.62, 0.0017)

    coarse = s.sub(cloud, s.add(s.mul(erosion, 0.32),
                                s.mul(gouges, 0.63)))
    coarse = s.sub(coarse, s.mul(bore, 0.91))
    normal = s.bump(coarse, 0.49, 0.0040, normal)

    rough = s.add(0.57, s.add(s.mul(wear, 0.22), s.mul(pores, 0.10)))
    return s.finish(color, 0.0, rough, normal)


def make_rope(name, dark, light, pitch, plies=3.0):
    s = Surface(name, dark)
    cloud = s.noise(5.4, 4.0, 0.67)
    variation = s.noise(38.0, 4.0, 0.64)
    fiber = s.noise(300.0, 3.0, 0.65)

    theta = s.op('ARCTAN2', s.b, s.a)
    phase = s.sub(s.mul(theta, plies), s.mul(s.c, TAU / pitch))
    phase = s.add(phase, s.mul(s.sub(variation, 0.5), 0.51))
    rope = s.power(
        s.add(0.5, s.mul(0.5, s.op('COSINE', phase))), 0.48
    )
    fine_phase = s.add(s.mul(phase, 5.0), s.mul(s.c, 107.0))
    braid = s.add(0.5, s.mul(0.5, s.op('COSINE', fine_phase)))

    color = s.color(
        dark, light,
        s.limit(s.add(s.mul(cloud, 0.49), s.mul(rope, 0.54)))
    )
    color = s.tint(color, s.add(0.71, s.mul(variation, 0.47)))
    color = s.color(
        color, (0.263, 0.227, 0.144),
        s.mul(s.band(fiber, 0.63, 0.78), s.mul(rope, 0.32))
    )
    color = s.color(
        color, (0.027, 0.037, 0.022),
        s.mul(s.band(cloud, 0.59, 0.74), 0.41)
    )

    normal = s.bump(
        s.add(s.mul(braid, 0.66), s.mul(fiber, 0.34)), 0.47, 0.0011
    )
    normal = s.bump(rope, 0.74, 0.0025, normal)

    return s.finish(color, 0.0, s.add(0.61, s.mul(variation, 0.24)), normal)


def make_metal(name, dark, bright, oxide, bronze):
    s = Surface(name, dark)
    cloud = s.noise(8.0, 5.0, 0.67)
    wear = s.noise(43.0, 4.0, 0.69)
    grain = s.noise(220.0, 3.0, 0.65)

    stain = s.band(
        s.add(s.mul(cloud, 0.68), s.mul(wear, 0.32)),
        0.37 if bronze else 0.46,
        0.625 if bronze else 0.68
    )
    color = s.color(dark, bright, s.band(wear, 0.25, 0.73))
    color = s.color(color, oxide, s.mul(stain, 0.89))

    pits = s.sub(1.0, s.band(s.cells(158.0), 0.07, 0.21))
    color = s.tint(color, s.sub(1.0, s.mul(pits, 0.47)))
    rub = s.mul(s.band(grain, 0.60, 0.73),
                s.sub(1.0, s.mul(stain, 0.76)))
    color = s.color(color, bright, s.mul(rub, 0.48))

    normal = s.bump(s.sub(grain, s.mul(pits, 0.86)), 0.42, 0.0012)
    normal = s.bump(wear, 0.28, 0.0017, normal)

    metal = s.sub(0.70 if bronze else 0.61, s.mul(stain, 0.50))
    rough = s.add(
        0.51 if bronze else 0.54,
        s.add(s.mul(stain, 0.23), s.mul(grain, 0.10))
    )
    return s.finish(color, metal, rough, normal)


def make_scrap(name, dark, light, wood=False):
    s = Surface(name, dark)
    v = s.combine(s.mul(s.c, 8.0), s.mul(s.a, 2.3), s.mul(s.b, 3.7))
    streak = s.noise(2.0, 4.0, 0.68, v, 0.28)
    age = s.noise(42.0, 4.0, 0.68)
    grain = s.noise(235.0, 3.0, 0.63)
    color = s.color(dark, light, s.band(streak, 0.26, 0.75))
    color = s.tint(color, s.add(0.62, s.mul(age, 0.63)))
    color = s.color(color, (0.193, 0.178, 0.112),
                    s.mul(s.band(grain, 0.63, 0.77), 0.26))
    normal = s.bump(grain, 0.34, 0.0008)
    normal = s.bump(streak, 0.43, 0.0016, normal)
    return s.finish(color, 0.0, 0.82 if wood else 0.77, normal)


NET = make_net()

WHITE = make_foam(
    'NetHeap | Salt-grey ivory foam',
    (0.458, 0.462, 0.410), (0.708, 0.704, 0.628),
    (0.174, 0.151, 0.104)
)
YELLOW = make_foam(
    'NetHeap | Yellowed cork floats',
    (0.389, 0.287, 0.125), (0.666, 0.548, 0.285),
    (0.155, 0.109, 0.047)
)
ORANGE = make_foam(
    'NetHeap | Sun-faded orange foam',
    (0.430, 0.087, 0.023), (0.690, 0.263, 0.084),
    (0.151, 0.063, 0.026)
)

CORK = make_rope(
    'NetHeap | Doubled cork-line rope',
    (0.034, 0.030, 0.017), (0.152, 0.133, 0.077), 0.043, 2.0
)
LEAD_ROPE = make_rope(
    'NetHeap | Weathered grey lead line',
    (0.022, 0.027, 0.026), (0.105, 0.117, 0.107), 0.038
)
STROP = make_rope(
    'NetHeap | Purse-ring bridles',
    (0.025, 0.029, 0.019), (0.108, 0.092, 0.052), 0.031
)
LASH = make_rope(
    'NetHeap | Tarred web lashings',
    (0.005, 0.011, 0.008), (0.039, 0.058, 0.039), 0.023
)
MENDING_GREEN = make_rope(
    'NetHeap | Replacement green twine',
    (0.008, 0.029, 0.025), (0.034, 0.107, 0.083), 0.021
)
BRONZE = make_metal(
    'NetHeap | Greened marine bronze',
    (0.088, 0.044, 0.017), (0.254, 0.133, 0.043),
    (0.028, 0.077, 0.051), True
)
LEAD = make_metal(
    'NetHeap | Oxidised lead',
    (0.043, 0.049, 0.052), (0.148, 0.161, 0.158),
    (0.087, 0.105, 0.099), False
)
WEED = make_scrap(
    'NetHeap | Dried bladderwrack',
    (0.030, 0.024, 0.008), (0.139, 0.093, 0.024)
)
WOOD = make_scrap(
    'NetHeap | Entrained timber fragments',
    (0.069, 0.043, 0.019), (0.239, 0.171, 0.081), True
)


# ---------------------------------------------------------------------------
# A continuous closed web surface.
#
# Each entry describes one curved, tapered return of heavy web.
# Centre, half-length, radius of the bunch, heading, curvature, loft.
# The independent curved returns blend into a common slumped core.
# ---------------------------------------------------------------------------

lobe_specs = [
    (-1.59, -1.052, 0.425, 0.186,  0.28,  0.091, 0.143),
    (-0.89, -1.225, 0.466, 0.193, -0.17, -0.085, 0.158),
    (-0.13, -1.188, 0.414, 0.219,  0.33,  0.106, 0.168),
    ( 0.59, -1.210, 0.441, 0.183, -0.28,  0.074, 0.132),
    ( 1.33, -1.072, 0.466, 0.206,  0.43, -0.109, 0.159),

    (-1.963, -0.561, 0.394, 0.215,  0.91, -0.089, 0.139),
    (-1.314, -0.707, 0.446, 0.223, -0.38,  0.120, 0.184),
    (-0.616, -0.759, 0.489, 0.196,  0.19, -0.087, 0.171),
    ( 0.108, -0.690, 0.422, 0.223, -0.49,  0.115, 0.186),
    ( 0.788, -0.760, 0.419, 0.203,  0.34, -0.077, 0.172),
    ( 1.563, -0.654, 0.492, 0.232, -0.32,  0.107, 0.154),

    (-1.750, -0.197, 0.430, 0.196,  0.07, -0.113, 0.162),
    (-1.072, -0.309, 0.368, 0.218,  0.79,  0.076, 0.178),
    (-0.435, -0.300, 0.514, 0.234, -0.13,  0.111, 0.196),
    ( 0.299, -0.246, 0.439, 0.205,  0.54, -0.084, 0.157),
    ( 0.999, -0.302, 0.465, 0.224, -0.61,  0.102, 0.181),
    ( 1.791, -0.188, 0.410, 0.196,  0.29, -0.091, 0.145),

    (-1.931,  0.309, 0.419, 0.214, -0.72,  0.103, 0.151),
    (-1.273,  0.163, 0.475, 0.227,  0.23, -0.082, 0.179),
    (-0.550,  0.207, 0.398, 0.211, -0.54,  0.104, 0.167),
    ( 0.130,  0.264, 0.456, 0.227,  0.13, -0.116, 0.186),
    ( 0.896,  0.185, 0.403, 0.198,  0.69,  0.091, 0.159),
    ( 1.552,  0.244, 0.477, 0.222, -0.22,  0.106, 0.166),

    (-1.525,  0.668, 0.463, 0.201,  0.37, -0.098, 0.145),
    (-0.783,  0.645, 0.425, 0.233, -0.25,  0.115, 0.176),
    (-0.067,  0.702, 0.472, 0.207,  0.42, -0.076, 0.165),
    ( 0.684,  0.661, 0.424, 0.225, -0.35, -0.098, 0.173),
    ( 1.419,  0.631, 0.463, 0.211,  0.28,  0.103, 0.153),

    (-1.288,  1.108, 0.405, 0.218, -0.29,  0.078, 0.134),
    (-0.536,  1.115, 0.462, 0.201,  0.18, -0.091, 0.144),
    ( 0.213,  1.139, 0.398, 0.219, -0.34,  0.099, 0.127),
    ( 0.927,  1.054, 0.463, 0.199,  0.43, -0.089, 0.139),
]

assert 25 <= len(lobe_specs) <= 35

lobes = []
lobe_rng = random.Random(SEED + 41)

for x, y, length, width, heading, bend, height in lobe_specs:
    lobes.append((
        x, y, length, width,
        cos(heading), sin(heading),
        bend, height,
        lobe_rng.uniform(-0.19, 0.19),
        lobe_rng.uniform(-0.15, 0.15),
        lobe_rng.uniform(0.0, TAU)
    ))


def lobe_field(x, y):
    total = 0.00000001
    weighted_height = 0.0
    weighted_fill = 0.0
    weighted_dx = 0.0
    weighted_dy = 0.0
    weighted_flow = 0.0
    coverage = 0.0

    for cx, cy, length, width, ca, sa, bend, loft, taper, lean, phase in lobes:
        dx = x - cx
        dy = y - cy

        if abs(dx) > 0.90 or abs(dy) > 0.83:
            continue

        along = (dx * ca + dy * sa) / length
        if abs(along) > 1.65:
            continue

        transverse = -dx * sa + dy * ca
        curved = bend * (along * along - 0.36)
        curved += 0.020 * sin(3.2 * along + phase)
        local_width = width * (1.0 + taper * clamp(along, -1.0, 1.0))
        cross = (transverse - curved) / local_width

        if abs(cross) > 2.85:
            continue

        # Rounded section with soft, folded-back ends.
        distance = (
            cross * cross * 0.99
            + (along * along) ** 2 * 0.96
        )
        fill = exp(-distance)
        if fill < 0.00012:
            continue

        q = fill ** 3.15
        crest = loft * fill * (
            0.96 + 0.055 * cos(3.4 * along + phase)
        )

        # Local drape follows the changing orientation of each return.
        roll = (0.029 + 0.018 * lean) * fill
        roll *= (0.46 + 0.54 * cos(1.36 * along))
        roll *= 1.0 if bend > 0.0 else -1.0

        total += q
        weighted_height += crest * q
        weighted_fill += fill * q
        weighted_dx += (-sa * roll + ca * lean * fill * 0.027) * q
        weighted_dy += (ca * roll + sa * lean * fill * 0.027) * q
        weighted_flow += (sa * 0.064 + bend * along) * q
        coverage += fill

    return (
        weighted_height / total,
        weighted_fill / total,
        weighted_dx / total,
        weighted_dy / total,
        weighted_flow / total,
        coverage
    )


def outline(s, angle):
    # Smooth, slightly squared elliptical footprint with unequal shoulders.
    ct = cos(angle)
    st = sin(angle)
    corner = 1.0 + 0.128 * sin(2.0 * angle) ** 2

    u = s * ct * corner
    v = s * st * corner

    outer = smooth(0.67, 1.0, s)

    scallop = (
        0.024 * sin(7.0 * angle + 0.63)
        + 0.020 * cos(11.0 * angle - 1.04)
        + 0.013 * sin(15.0 * angle + 0.36)
    )

    tongue = 0.0
    for direction, extent, spread in (
        (-2.66, 0.087, 0.126),
        (-2.12, 0.091, 0.127),
        (-1.69, 0.062, 0.128),
        (-1.27, 0.103, 0.123),
        (-0.82, 0.084, 0.134),
        (-0.34, 0.058, 0.115),
        ( 0.51, 0.066, 0.143),
        ( 1.23, 0.061, 0.140),
        ( 1.80, 0.079, 0.119),
        ( 2.78, 0.050, 0.142),
    ):
        tongue += extent * bell(angle_delta(angle, direction), spread)

    radial = 1.0 + outer * (scallop + tongue)
    x = 0.05 + 2.39 * u * radial
    y = -0.156 + 1.415 * v * radial

    # The long, loose end of web caught beneath the outer corks.
    rear_tongue = bell(angle_delta(angle, 2.305), 0.167)
    extension = smooth(0.70, 1.0, s) * rear_tongue

    x -= 0.462 * extension
    y += 0.495 * extension

    # Broaden the leading floor skirt around all three ring positions.
    if st < 0.0:
        y -= outer * (
            0.070 * bell(x + 1.06, 0.32)
            + 0.073 * bell(x + 0.36, 0.33)
            + 0.058 * bell(x - 0.63, 0.30)
        )

    return x, y, u, v, extension


def web_point(s, angle):
    x, y, u, v, extension = outline(s, angle)
    xf = 2.39 * u
    yf = 1.64 * v

    # Gentle shear breaks the symmetry of the laid cloth.
    flow = 1.0 - smooth(0.72, 1.0, s)
    x += flow * (
        -0.084 + 0.067 * sin(2.97 * yf + 0.71)
        + 0.036 * cos(3.41 * xf - 1.69 * yf)
    )
    y += flow * (
        -0.036 + 0.049 * sin(2.39 * xf + 0.35)
        + 0.024 * cos(4.06 * yf + 1.59 * xf)
    )

    # The broad core sags asymmetrically beneath the smaller returns.
    radial = clamp(s)
    core = max(0.0, 1.0 - radial ** 2.14) ** 1.49

    swell = (
        0.928
        + 0.079 * sin(2.24 * xf + 0.83 * yf - 0.65)
        + 0.046 * cos(3.72 * yf - 1.28 * xf + 0.51)
        + 0.048 * sin(3.49 * xf - 1.83 * yf + 1.37)
    )
    swell += 0.113 * bell(xf + 0.62, 0.54) * bell(yf + 0.18, 0.65)
    swell += 0.078 * bell(xf - 0.84, 0.55) * bell(yf - 0.29, 0.59)
    swell -= 0.072 * bell(xf - 0.13, 0.37) * bell(yf + 0.43, 0.63)

    h = core * swell
    h += 0.020 * (1.0 - smooth(0.90, 1.0, s))

    loft, fill, shift_x, shift_y, direction, coverage = lobe_field(xf, yf)

    support = 1.0 - smooth(0.79, 0.982, s)
    support *= 1.0 - 0.71 * extension

    # Lift the rounded bunches and ease their outer flanks downhill.
    h += loft * support
    h += 0.031 * min(1.0, coverage * 0.64) * support

    slope = smooth(0.22, 0.79, s)
    x += support * (shift_x + 0.046 * fill * slope * cos(angle))
    y += support * (shift_y + 0.062 * fill * slope * sin(angle))

    # Several low curls spread out to a softly rolled floor edge.
    hem = smooth(0.79, 0.955, s)
    hem_height = (
        0.027
        + 0.009 * sin(7.0 * angle + 0.74)
        + 0.007 * cos(12.0 * angle - 0.38)
        + 0.012 * bell(angle_delta(angle, -2.15), 0.20)
        + 0.009 * bell(angle_delta(angle, 0.63), 0.18)
    )

    h += hem * hem_height * (1.0 - smooth(0.955, 1.0, s))
    if s >= 0.953:
        t = smooth(0.953, 1.0, s)
        h = mix(h, 0.010 + 0.003 * sin(8.0 * angle + 0.34), t)

    exposure = (
        0.24 + 0.61 * fill
        + 0.095 * sin(2.3 * xf + 1.46 * yf + 0.81)
        + 0.054 * cos(3.16 * yf - 1.66 * xf)
    )
    exposure = mix(exposure, 0.48 + 0.14 * sin(angle * 7.0), hem)

    fu = xf + 0.096 * sin(2.34 * yf + 0.58 * xf)
    fv = yf + 0.122 * sin(1.83 * xf - 0.71 * yf)
    fu += direction * 0.29 + shift_x * 0.52
    fv += direction * 0.51 + shift_y * 0.61
    fv += 0.10 * h * sin(angle) * smooth(0.08, 0.35, s)
    fu += 0.06 * h * cos(angle) * smooth(0.08, 0.35, s)

    return (
        Vector((x, y, FLOOR + max(0.002, h))),
        Vector((fu, fv, clamp(exposure, 0.09, 0.99)))
    )


# Concentric sampling supplies 90 rounded silhouette steps.
# The interior has progressively fewer samples at smaller circumferences.
ring_counts = [6 * i for i in range(1, 16)] + [90] * 15
assert len(ring_counts) == 30

ring_radii = [0.0345 * i for i in range(1, 27)]
ring_radii.extend((0.932, 0.964, 0.991, 1.0))

raw_points = []
raw_fields = []
raw_rings = []

p, data = web_point(0.0, 0.0)
raw_points.append(p)
raw_fields.append(data)
top_center = 0

for k, (count, radius) in enumerate(zip(ring_counts, ring_radii)):
    ring = []
    phase = 0.22 * sin(0.70 * k + 0.28) / count

    for j in range(count):
        angle = TAU * j / count + phase
        p, data = web_point(radius, angle)

        # Turn the last two rows under the rounded hem.
        if k == 28:
            p.z = FLOOR + 0.0155 + 0.0028 * sin(7.0 * angle + 0.51)
            data.z = 0.43
        elif k == 29:
            p.x = mix(0.05, p.x, 0.992)
            p.y = mix(-0.15, p.y, 0.990)
            p.z = FLOOR
            data.z = 0.14

        ring.append(len(raw_points))
        raw_points.append(p)
        raw_fields.append(data)

    raw_rings.append(ring)


# Uniform triangular connections with no non-planar surface quads.
surface_tris = []
underside_tris = []


def connect_web_rings(a, b):
    na = len(a)
    nb = len(b)
    ia = 0
    ib = 0

    while ia < na or ib < nb:
        fa = (ia + 1) / na if ia < na else 2.0
        fb = (ib + 1) / nb if ib < nb else 2.0

        a0 = a[ia % na]
        b0 = b[ib % nb]

        if abs(fa - fb) < 1.0e-8:
            a1 = a[(ia + 1) % na]
            b1 = b[(ib + 1) % nb]

            ac = (raw_points[a0] - raw_points[b1]).length_squared
            bd = (raw_points[a1] - raw_points[b0]).length_squared

            if ac <= bd:
                surface_tris.append((a0, b0, b1))
                surface_tris.append((a0, b1, a1))
            else:
                surface_tris.append((a0, b0, a1))
                surface_tris.append((a1, b0, b1))

            ia += 1
            ib += 1
        elif fa < fb:
            a1 = a[(ia + 1) % na]
            surface_tris.append((a0, b0, a1))
            ia += 1
        else:
            b1 = b[(ib + 1) % nb]
            surface_tris.append((a0, b0, b1))
            ib += 1


for j in range(len(raw_rings[0])):
    surface_tris.append((
        top_center, raw_rings[0][j],
        raw_rings[0][(j + 1) % len(raw_rings[0])]
    ))

for k in range(len(raw_rings) - 1):
    connect_web_rings(raw_rings[k], raw_rings[k + 1])


# Relax local sampling noise without flattening the lobes or their creases.
neighbours = [set() for _ in raw_points]

for a, b, c in surface_tris:
    neighbours[a].update((b, c))
    neighbours[b].update((a, c))
    neighbours[c].update((a, b))

fixed = set(raw_rings[-1]) | set(raw_rings[-2])

for iteration, factor in enumerate((0.24, 0.15)):
    before = [p.copy() for p in raw_points]
    previous_fields = [p.copy() for p in raw_fields]

    for i, adjacent in enumerate(neighbours):
        if i in fixed or not adjacent:
            continue

        average = Vector((0.0, 0.0, 0.0))
        field_average = Vector((0.0, 0.0, 0.0))
        total = 0.0

        for j in adjacent:
            d = (before[j] - before[i]).length
            w = 1.0 / max(0.045, d)
            average += before[j] * w
            field_average += previous_fields[j] * w
            total += w

        average /= total
        field_average /= total

        raw_points[i].x = mix(before[i].x, average.x, factor * 0.54)
        raw_points[i].y = mix(before[i].y, average.y, factor * 0.54)
        raw_points[i].z = mix(before[i].z, average.z, factor)

        raw_fields[i] = previous_fields[i].lerp(field_average, factor * 0.42)


# Preserve the source model's location and overall height.
xmin = min(p.x for p in raw_points)
xmax = max(p.x for p in raw_points)
ymin = min(p.y for p in raw_points)
ymax = max(p.y for p in raw_points)
height = max(p.z - FLOOR for p in raw_points)

for p in raw_points:
    p.x = -2.34 + (p.x - xmin) * 4.78 / (xmax - xmin)

    if p.y < 0.0:
        p.y *= -1.61 / ymin
    else:
        p.y *= 1.535 / ymax

    p.z = FLOOR + (p.z - FLOOR) * 1.20 / height


# The underside lies flat on the original dock elevation.
bottom_center = len(raw_points)
raw_points.append(Vector((0.05, -0.135, FLOOR)))
raw_fields.append(Vector((0.0, 0.0, 0.08)))

edge_ring = raw_rings[-1]
for j in range(len(edge_ring)):
    underside_tris.append((
        bottom_center,
        edge_ring[(j + 1) % len(edge_ring)],
        edge_ring[j]
    ))


net_ids = [
    vertex(p, data) for p, data in zip(raw_points, raw_fields)
]

surface_bins = {}
bin_scale = 8.0


def register_surface(a, b, c):
    pa = Vector(verts[a])
    pb = Vector(verts[b])
    pc = Vector(verts[c])

    det = (
        (pb.y - pc.y) * (pa.x - pc.x)
        + (pc.x - pb.x) * (pa.y - pc.y)
    )

    if abs(det) < 1.0e-12:
        return

    xmin = min(pa.x, pb.x, pc.x)
    xmax = max(pa.x, pb.x, pc.x)
    ymin = min(pa.y, pb.y, pc.y)
    ymax = max(pa.y, pb.y, pc.y)

    item = (pa, pb, pc, 1.0 / det)

    for ix in range(math.floor(xmin * bin_scale),
                    math.floor(xmax * bin_scale) + 1):
        for iy in range(math.floor(ymin * bin_scale),
                        math.floor(ymax * bin_scale) + 1):
            surface_bins.setdefault((ix, iy), []).append(item)


hem_ids = set(raw_rings[-1]) | set(raw_rings[-2])

for tri in surface_tris:
    ids = tuple(net_ids[i] for i in tri)
    priority = 0.58 if any(i in hem_ids for i in tri) else 1.0
    face(ids, NET, priority)
    register_surface(*ids)

for tri in underside_tris:
    face(tuple(net_ids[i] for i in tri), NET, 0.15)

assert triangle_count() == 4140


def surface_height(x, y):
    key = (math.floor(x * bin_scale), math.floor(y * bin_scale))
    h = FLOOR

    for a, b, c, inv in surface_bins.get(key, ()):
        alpha = (
            (b.y - c.y) * (x - c.x)
            + (c.x - b.x) * (y - c.y)
        ) * inv
        beta = (
            (c.y - a.y) * (x - c.x)
            + (a.x - c.x) * (y - c.y)
        ) * inv
        gamma = 1.0 - alpha - beta

        if min(alpha, beta, gamma) >= -0.00001:
            h = max(h, alpha * a.z + beta * b.z + gamma * c.z)

    return h


def surface_normal(x, y, step=0.032):
    dx = surface_height(x + step, y) - surface_height(x - step, y)
    dy = surface_height(x, y + step) - surface_height(x, y - step)
    return Vector((-dx, -dy, 2.0 * step)).normalized()


def contact_point(x, y, offset=0.0):
    return Vector((x, y, max(FLOOR, surface_height(x, y) + offset)))


# ---------------------------------------------------------------------------
# Closed low-poly sweeps with parallel-transported cross sections.
# ---------------------------------------------------------------------------

def join_rows(a, b, material, priority=1.0):
    count = len(a)
    assert len(b) == count

    for j in range(count):
        k = (j + 1) % count
        face((a[j], a[k], b[k], b[j]), material, priority)


def tube(points, radius, sides, material, priority=1.0,
         phase=0.0, irregular=0.0, segment_materials=None,
         flatten=1.0):

    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return

    n = len(pts)
    radii = list(radius) if isinstance(radius, (list, tuple)) else [radius] * n
    assert len(radii) == n

    distances = [0.0]
    directions = []

    for i in range(n - 1):
        delta = pts[i + 1] - pts[i]
        if delta.length < 0.00001:
            delta = Vector((0.00002, 0.0, 0.0))
            pts[i + 1] = pts[i] + delta
        directions.append(delta.normalized())
        distances.append(distances[-1] + delta.length)

    tangents = []
    for i in range(n):
        if i == 0:
            t = directions[0].copy()
        elif i == n - 1:
            t = directions[-1].copy()
        else:
            t = directions[i - 1] + directions[i]
            if t.length < 0.001:
                t = directions[i].copy()

        tangents.append(t.normalized())

    a, b = frame(tangents[0])
    rows = []

    for i, p in enumerate(pts):
        t = tangents[i]

        if i:
            a = tangents[i - 1].rotation_difference(t) @ a
            a -= t * a.dot(t)

            if a.length < 0.00001:
                a, b = frame(t)
            else:
                a.normalize()
                b = t.cross(a).normalized()

        row = []
        for j in range(sides):
            angle = TAU * j / sides + phase
            r = radii[i] * (
                1.0
                + irregular * sin(2.0 * angle + distances[i] * 31.0)
                + irregular * 0.43 * cos(3.0 * angle - distances[i] * 16.0)
            )

            q = p + (a * cos(angle) + b * (sin(angle) * flatten)) * r
            q.z = max(FLOOR + 0.00008, q.z)
            row.append(vertex(q, (cos(angle), sin(angle), distances[i])))

        rows.append(row)

    for i in range(n - 1):
        mat = material if segment_materials is None else segment_materials[i]
        join_rows(rows[i], rows[i + 1], mat, priority)

    first = material if segment_materials is None else segment_materials[0]
    last = material if segment_materials is None else segment_materials[-1]

    face(tuple(reversed(rows[0])), first, 0.26)
    face(tuple(rows[-1]), last, 0.26)


# ---------------------------------------------------------------------------
# Five closely packed portions of a folded cork line.
# The turns lie slack against the web between groups.
# ---------------------------------------------------------------------------

group_specs = [
    (
        9,
        [
            (-2.326, 1.511),
            (-2.194, 1.336),
            (-2.080, 1.147),
            (-1.922, 0.970),
            (-1.690, 0.845),
            (-1.492, 0.844),
            (-1.322, 0.941),
        ]
    ),
    (
        10,
        [
            (-1.095, 1.004),
            (-0.881, 0.995),
            (-0.675, 0.916),
            (-0.437, 0.828),
            (-0.166, 0.813),
            ( 0.038, 0.846),
            ( 0.236, 0.808),
            ( 0.436, 0.733),
        ]
    ),
    (
        10,
        [
            (0.675, 0.773),
            (0.839, 0.821),
            (1.054, 0.837),
            (1.263, 0.785),
            (1.472, 0.684),
            (1.683, 0.629),
            (1.909, 0.606),
            (2.119, 0.630),
        ]
    ),
    (
        8,
        [
            (2.119, 0.366),
            (1.961, 0.303),
            (1.795, 0.322),
            (1.602, 0.403),
            (1.413, 0.448),
            (1.237, 0.466),
            (1.087, 0.424),
            (0.984, 0.351),
        ]
    ),
    (
        8,
        [
            ( 0.758, 0.185),
            ( 0.587, 0.107),
            ( 0.415, 0.102),
            ( 0.237, 0.178),
            ( 0.057, 0.212),
            (-0.117, 0.166),
            (-0.277, 0.078),
            (-0.391, 0.068),
        ]
    ),
]

assert sum(count for count, path in group_specs) == 45


def sample_cork_group(count, controls, group_number):
    controls = [Vector(v) for v in controls]
    dense = []

    for i in range(len(controls) - 1):
        for j in range(12):
            dense.append(catmull(controls, i, j / 12.0))
    dense.append(controls[-1].copy())

    heights = [surface_height(p.x, p.y) for p in dense]
    route = []

    for i, p in enumerate(dense):
        total = 0.0
        value = 0.0

        for j in range(max(0, i - 7), min(len(dense), i + 8)):
            w = exp(-((i - j) / 4.2) ** 2)
            value += heights[j] * w
            total += w

        route.append(Vector((p.x, p.y, value / total + 0.039)))

    distances = [0.0]
    for i in range(1, len(route)):
        delta = route[i] - route[i - 1]
        length = sqrt(delta.x ** 2 + delta.y ** 2 + 0.77 * delta.z ** 2)
        distances.append(distances[-1] + length)

    weights = [
        1.0 + 0.031 * sin(i * 2.04 + group_number)
        + rng.uniform(-0.021, 0.021)
        for i in range(count - 1)
    ]

    target = [0.0]
    for w in weights:
        target.append(target[-1] + w)

    target = [t * distances[-1] / target[-1] for t in target]

    result = []
    for j, d in enumerate(target):
        k = 0
        while k < len(route) - 2 and distances[k + 1] < d:
            k += 1

        f = (d - distances[k]) / max(
            0.000001, distances[k + 1] - distances[k]
        )
        p = route[k].lerp(route[k + 1], f)

        tangent = (
            route[min(len(route) - 1, k + 4)]
            - route[max(0, k - 3)]
        ).normalized()

        lateral = Vector((-tangent.y, tangent.x, 0.0))
        if lateral.length > 0.00001 and j not in (0, count - 1):
            lateral.normalize()
            p += lateral * (
                0.009 * sin(2.18 * j + group_number * 1.24)
                + rng.uniform(-0.004, 0.004)
            )

        result.append(p)

    return result


float_groups = []
float_centers = []
group_ids = []
group_starts = []

for group_index, (count, controls) in enumerate(group_specs):
    group_starts.append(len(float_centers))
    group = sample_cork_group(count, controls, group_index)
    float_groups.append(list(range(len(float_centers),
                                   len(float_centers) + count)))
    float_centers.extend(group)
    group_ids.extend([group_index] * count)


def current_axes(centers):
    result = [None] * len(centers)

    for group in float_groups:
        for j, index in enumerate(group):
            a = centers[group[max(0, j - 1)]]
            b = centers[group[min(len(group) - 1, j + 1)]]
            axis = (b - a).normalized()

            yaw = (
                0.090 * sin(index * 2.317 + 0.43)
                + 0.043 * cos(index * 1.376 + 0.18)
            )
            if j in (0, len(group) - 1):
                yaw *= 0.53

            tx = axis.x * cos(yaw) - axis.y * sin(yaw)
            ty = axis.x * sin(yaw) + axis.y * cos(yaw)
            tz = clamp(axis.z + 0.045 * sin(index * 1.91), -0.79, 0.79)

            result[index] = Vector((tx, ty, tz)).normalized()

    return result


float_parameters = []
for i in range(45):
    float_parameters.append((
        rng.uniform(0.0768, 0.0817),
        rng.uniform(0.0524, 0.0562),
        rng.uniform(0.947, 0.998),
        rng.uniform(0.0, TAU),
        rng.uniform(0.0, TAU),
        rng.uniform(-0.53, 0.54),
        rng.uniform(0.060, 0.146),
    ))


def egg_offsets(index, axis):
    length, radius, squash, roll, dent_angle, dent_z, dent_depth = (
        float_parameters[index]
    )
    a, b = frame(axis)
    offsets = []

    # Six axial intervals and twelve vertices around each latitude.
    for k in range(1, 6):
        latitude = -PI * 0.5 + PI * k / 6.0
        axial = sin(latitude)
        radial = cos(latitude)

        row = []
        for j in range(12):
            angle = TAU * j / 12.0 + roll
            delta = angle_delta(angle, dent_angle)

            dent = dent_depth * bell(delta, 0.69) * bell(axial - dent_z, 0.43)
            dent += 0.039 * bell(angle_delta(angle, dent_angle + 2.26), 0.59) \
                * bell(axial + 0.41, 0.47)

            irregular = (
                0.013 * sin(3.0 * angle + 1.2 * axial + index)
                + 0.007 * cos(5.0 * angle - axial + index * 0.79)
            )

            rr = radius * radial * (1.0 + 0.043 * axial)
            rr *= 1.0 + irregular - dent

            p = (
                axis * (length * axial)
                + a * (rr * cos(angle))
                + b * (rr * squash * sin(angle))
            )
            data = (rr * cos(angle) / radius,
                    rr * sin(angle) / radius, axial)
            row.append((p, data))

        offsets.append(row)

    return offsets


def seat_eggs(centers, axes):
    for i, (center, axis) in enumerate(zip(centers, axes)):
        rows = egg_offsets(i, axis)
        length, radius = float_parameters[i][:2]
        offsets = [p for row in rows for p, data in row]
        offsets.extend((-axis * length, axis * length))

        lower = min(p.z for p in offsets)
        upper = max(p.z for p in offsets)

        support = FLOOR - lower

        for p in offsets:
            if p.z <= 0.018:
                z = surface_height(center.x + p.x, center.y + p.y)
                support = max(support, z - p.z)

        for k in (-0.65, -0.32, 0.0, 0.32, 0.65):
            q = center + axis * (length * k)
            z = surface_height(q.x, q.y)
            support = max(
                support,
                z + radius * sqrt(1.0 - k * k) - axis.z * length * k
            )

        burial = 0.008 + 0.004 * (0.5 + 0.5 * sin(1.94 * i + 0.49))
        if i in (2, 6, 11, 15, 21, 25, 29, 32, 36, 39, 43):
            burial += 0.017

        center.z = max(FLOOR - lower, support - burial)
        center.z = min(center.z, 1.85 - upper)


for iteration in range(3):
    float_axes = current_axes(float_centers)
    seat_eggs(float_centers, float_axes)

    # Ease neighbouring eggs into contact along each laid run.
    for group in float_groups:
        for j in range(len(group) - 1):
            ia = group[j]
            ib = group[j + 1]
            a = float_centers[ia]
            b = float_centers[ib]
            delta = b - a

            if delta.length < 0.0001:
                continue

            direction = delta.normalized()
            contact = 0.0

            for index in (ia, ib):
                length, radius = float_parameters[index][:2]
                d = float_axes[index].dot(direction)
                contact += sqrt(
                    (length * d) ** 2
                    + radius ** 2 * (1.0 - d * d)
                )

            desired = contact + 0.002
            error = clamp(delta.length - desired, -0.018, 0.015)
            shift = Vector((direction.x, direction.y, 0.0)) * (error * 0.32)

            if j > 0:
                float_centers[ia] += shift
            if j + 1 < len(group) - 1:
                float_centers[ib] -= shift


float_axes = current_axes(float_centers)
seat_eggs(float_centers, float_axes)

float_palette = [WHITE] * 45
for i in (3, 8, 13, 19, 26, 32, 38, 43):
    float_palette[i] = YELLOW
for i in (6, 16, 28, 40):
    float_palette[i] = ORANGE

float_ends = []

for i, (center, axis) in enumerate(zip(float_centers, float_axes)):
    material = float_palette[i]
    length, radius = float_parameters[i][:2]
    offsets = egg_offsets(i, axis)

    if i == 0:
        all_offsets = [p for row in offsets for p, data in row]
        all_offsets.extend((-axis * length, axis * length))
        center.y = min(center.y, 1.604 - max(p.y for p in all_offsets))
        center.x = max(center.x, -2.426 - min(p.x for p in all_offsets))

    rows = []
    for row in offsets:
        rows.append([
            vertex(center + p, data) for p, data in row
        ])

    lower = vertex(center - axis * length, (0.0, 0.0, -1.0))
    upper = vertex(center + axis * length, (0.0, 0.0, 1.0))

    for j in range(12):
        k = (j + 1) % 12
        face((lower, rows[0][k], rows[0][j]), material, 0.92)
        face((upper, rows[-1][j], rows[-1][k]), material, 0.92)

    for k in range(4):
        join_rows(rows[k], rows[k + 1], material)

    float_ends.append((
        center - axis * (length * 0.855),
        center + axis * (length * 0.855),
        axis.copy()
    ))

assert triangle_count() == 9540


# ---------------------------------------------------------------------------
# Soft cork rope.
# Hidden portions terminate inside the solid foam, preserving the budget
# for the rope turns, exposed lashings and rounded float silhouettes.
# ---------------------------------------------------------------------------

group_breaks = {group[-1] for group in float_groups[:-1]}

gap_records = []
for i in range(44):
    start = float_ends[i][1]
    finish = float_ends[i + 1][0]
    gap = (finish - start).length
    gap_records.append((gap, i))

extra_gap_samples = {
    i for distance, i in sorted(
        (item for item in gap_records if item[1] not in group_breaks),
        reverse=True
    )[:6]
}


def seat_rope_point(p, amount=0.007):
    h = surface_height(p.x, p.y)
    p.z = max(FLOOR + 0.0125, max(p.z, h + amount))
    return p


rope_midpoints = {}

for i in range(44):
    a = float_ends[i][1].copy()
    d = float_ends[i + 1][0].copy()
    ta = float_ends[i][2]
    td = float_ends[i + 1][2]
    delta = d - a
    gap = delta.length

    if i in group_breaks:
        reach = min(0.128, max(0.052, gap * 0.49))
        b = a + ta * reach
        c = d - td * reach

        if i == float_groups[2][-1]:
            b.x += 0.071
            c.x += 0.070
        elif i == float_groups[3][-1]:
            b.y -= 0.045
            c.y -= 0.049
        else:
            b.y += 0.038 * sin(1.37 * i)
            c.y += 0.046 * sin(1.37 * i)

        path = [a]

        for k in range(1, 6):
            t = k / 6.0
            p = bezier(a, b, c, d, t)
            sag = sin(PI * t)
            support = surface_height(p.x, p.y)

            p.z = mix(p.z, support + 0.008, sag * 0.78)
            p.z -= 0.012 * sag
            p.z = max(FLOOR + 0.013, p.z, support + 0.0015)

            path.append(p)

        path.append(d)
        rope_midpoints[i] = path[3].copy()

    elif i in extra_gap_samples:
        reach = min(0.032, 0.35 * gap)
        b = a + ta * reach
        c = d - td * reach
        p = bezier(a, b, c, d, 0.5)
        p.z -= min(0.010, gap * 0.13)
        p.z = max(p.z, FLOOR + 0.0125)
        path = [a, p, d]
        rope_midpoints[i] = p.copy()

    else:
        path = [a, d]
        rope_midpoints[i] = a.lerp(d, 0.5)

    tube(
        path, 0.0121, 5, CORK,
        1.0, 0.22 + 0.17 * i, 0.023
    )


# Both ends curve down and disappear into the gathered web.
first_entry, _, first_axis = float_ends[0]

outer_tail = [
    first_entry.copy(),
    first_entry - first_axis * 0.028 + Vector((0.003, -0.006, -0.006)),
    Vector((-2.404, 1.571, FLOOR + 0.029)),
    Vector((-2.326, 1.498, FLOOR + 0.018)),
    contact_point(-2.200, 1.383, -0.012),
]
for p in outer_tail:
    p.x = max(-2.423, p.x)
    p.y = min(1.590, p.y)
    p.z = max(FLOOR + 0.0125, p.z)

tube(outer_tail, 0.0121, 5, CORK, 1.0, 0.27, 0.022)

_, final_exit, final_axis = float_ends[-1]
inner_tail = [
    final_exit.copy(),
    final_exit + final_axis * 0.045,
    contact_point(-0.543, 0.101, 0.009),
    contact_point(-0.589, 0.148, -0.017),
]
inner_tail[1].z = max(
    FLOOR + 0.0125,
    inner_tail[1].z - 0.013
)
tube(inner_tail, 0.0121, 5, CORK, 1.0, 0.19, 0.023)


# ---------------------------------------------------------------------------
# Grey lead rope with six integral swaged weights.
# A smooth support curve keeps the lead line against the low front folds.
# ---------------------------------------------------------------------------

def lead_y(x):
    return (
        -1.232
        + 0.032 * sin(2.85 * x + 0.06)
        + 0.018 * sin(6.52 * x + 0.82)
        - 0.026 * bell(x + 0.41, 0.27)
        + 0.023 * bell(x - 0.87, 0.32)
    )


weight_centers = (-1.316, -0.956, -0.578, -0.102, 0.398, 0.972)

lead_stations = [
    (-1.537, 0.0113, False),
    (-1.450, 0.0123, False),
]

for i, x in enumerate(weight_centers):
    length = (0.085, 0.091, 0.080, 0.096, 0.083, 0.089)[i]
    radius = (0.023, 0.025, 0.024, 0.026, 0.024, 0.023)[i]

    lead_stations.extend((
        (x - length * 0.57, 0.0125, True),
        (x - length * 0.34, radius, True),
        (x + length * 0.33, radius * 0.97, True),
        (x + length * 0.56, 0.0125, False),
    ))

    if i < len(weight_centers) - 1:
        next_x = weight_centers[i + 1]
        lead_stations.append((mix(x, next_x, 0.36), 0.0122, False))
        lead_stations.append((mix(x, next_x, 0.67), 0.0121, False))

lead_stations.extend((
    (1.158, 0.0120, False),
    (1.317, 0.0112, False),
))

lead_stations.sort(key=lambda item: item[0])
assert len(lead_stations) == 38


def lead_support(x, y):
    h = 0.0
    total = 0.0
    for offset, weight in (
        (-0.080, 0.10),
        (-0.038, 0.22),
        ( 0.000, 0.36),
        ( 0.038, 0.22),
        ( 0.080, 0.10),
    ):
        qx = x + offset
        qy = y + lead_y(qx) - lead_y(x)
        h += surface_height(qx, qy) * weight
        total += weight
    return h / total


lead_points = []
lead_radii = []
lead_materials = []

for i, (x, radius, is_weight) in enumerate(lead_stations):
    y = lead_y(x)
    if i == 0:
        y += 0.064
    elif i == 1:
        y += 0.022
    elif i == len(lead_stations) - 2:
        y += 0.025
    elif i == len(lead_stations) - 1:
        y += 0.082

    direct = surface_height(x, y)
    support = lead_support(x, y)
    burial = 0.004 + 0.002 * (0.5 + 0.5 * sin(1.65 * i))

    z = max(support + 0.010, direct + 0.004) - burial

    if i in (0, len(lead_stations) - 1):
        z = direct - 0.012

    lead_points.append(Vector((x, y, max(FLOOR + radius, z))))
    lead_radii.append(radius)

    if i < len(lead_stations) - 1:
        lead_materials.append(LEAD if is_weight else LEAD_ROPE)


# Swaged weights remain straight and sit partly inside the soft web.
for i in range(len(lead_stations) - 3):
    if (
        lead_stations[i][2]
        and lead_stations[i + 1][2]
        and lead_stations[i + 2][2]
        and not lead_stations[i + 3][2]
    ):
        first = lead_points[i].copy()
        last = lead_points[i + 3].copy()

        lift = max(
            0.0,
            max(
                surface_height(lead_points[k].x, lead_points[k].y)
                + 0.61 * lead_radii[k]
                - first.lerp(last, (k - i) / 3.0).z
                for k in range(i, i + 4)
            )
        )

        first.z += min(lift, 0.016)
        last.z += min(lift, 0.016)

        for k in range(4):
            lead_points[i + k] = first.lerp(last, k / 3.0)

tube(
    lead_points, lead_radii, 6, LEAD_ROPE,
    1.0, 0.42, 0.019, lead_materials
)


def line_point(x):
    for a, b in zip(lead_points[:-1], lead_points[1:]):
        if a.x <= x <= b.x:
            return a.lerp(b, (x - a.x) / (b.x - a.x))
    return min(lead_points, key=lambda p: abs(p.x - x)).copy()


# ---------------------------------------------------------------------------
# Three dull bronze purse rings fitted to the actual contact surface.
# ---------------------------------------------------------------------------

def purse_ring(cx, cy, major, minor, angle, tilt_x, tilt_y, index):
    count = 16
    section = 6
    samples = []

    for i in range(count):
        angle_i = TAU * i / count + angle
        dx = major * cos(angle_i)
        dy = major * sin(angle_i)
        z = surface_height(cx + dx, cy + dy)
        samples.append((dx, dy, z))

    best = None

    for ix in range(-5, 6):
        for iy in range(-5, 6):
            dx = ix * 0.057 + tilt_x
            dy = iy * 0.057 + tilt_y

            contacts = [
                h - dx * x - dy * y
                for x, y, h in samples
            ]
            level = max(contacts)
            floor_level = FLOOR + major * sqrt(dx * dx + dy * dy)
            level = max(floor_level, level - 0.0045)

            error = sum(max(0.0, level - c) ** 2 for c in contacts)
            error += 0.0011 * (dx * dx + dy * dy)

            if best is None or error < best[0]:
                best = (error, dx, dy)

    dx, dy = best[1], best[2]

    normal = Vector((-dx, -dy, 1.0)).normalized()
    east = Vector((cos(angle), sin(angle), 0.0))
    east = (east - normal * east.dot(normal)).normalized()
    north = normal.cross(east).normalized()

    local = []

    for i in range(count):
        a = TAU * i / count
        radius = major * (1.0 + 0.009 * sin(3.0 * a + index))
        p = (
            east * (radius * cos(a))
            + north * (radius * 0.973 * sin(a))
        )
        p += normal * (0.0017 * sin(2.0 * a + index))
        local.append(p)

    cz = max(
        surface_height(cx + p.x, cy + p.y) + minor - p.z
        for p in local
    ) - 0.0045

    cz = max(cz, FLOOR + minor - min(p.z for p in local))

    center = Vector((cx, cy, cz))
    rows = []

    for i, offset in enumerate(local):
        a = TAU * i / count
        radial = (east * cos(a) + north * sin(a)).normalized()
        row = []

        for j in range(section):
            b = TAU * j / section
            r = minor * (1.0 + 0.017 * sin(
                3.0 * a + 2.0 * b + index
            ))
            q = center + offset + (
                radial * cos(b) + normal * sin(b)
            ) * r

            q.z = max(FLOOR + 0.0001, q.z)
            row.append(vertex(q, (cos(b), sin(b), major * a)))

        rows.append(row)

    for i in range(count):
        ni = (i + 1) % count
        for j in range(section):
            nj = (j + 1) % section
            face((
                rows[i][j], rows[ni][j],
                rows[ni][nj], rows[i][nj]
            ), BRONZE, 1.0)

    anchor = center + max(local, key=lambda p: p.y)
    return center, anchor, normal


ring_specs = [
    (-1.072, -1.374, 0.111, 0.0170, -0.27,  0.037, -0.021),
    (-0.362, -1.393, 0.116, 0.0177,  0.32, -0.046,  0.054),
    ( 0.636, -1.343, 0.109, 0.0172, -0.49,  0.028, -0.051),
]

for index, spec in enumerate(ring_specs):
    center, anchor, normal = purse_ring(*spec, index)
    x = anchor.x + (0.025 if index == 1 else -0.022)
    rear = line_point(x)

    side = Vector((1.0, 0.0, 0.0))
    side = (side - normal * normal.dot(side)).normalized()
    outward = (anchor - center).normalized()

    # Doubled bridle passes over the ring, through the eye and underneath.
    path = [
        rear - side * 0.010,
        rear.lerp(anchor, 0.42) - side * 0.015 + normal * 0.014,
        anchor - side * 0.011 + outward * 0.008 + normal * 0.024,
        anchor - side * 0.008 - outward * 0.022 + normal * 0.015,
        anchor - outward * 0.026 - normal * 0.009,
        anchor + side * 0.008 - outward * 0.004 - normal * 0.023,
        anchor + side * 0.013 + outward * 0.021 + normal * 0.002,
        rear + side * 0.010,
    ]

    for p in path:
        p.z = max(FLOOR + 0.0106, p.z)

    tube(path, 0.0106, 5, STROP, 1.0, 0.18 + index, 0.022)


# ---------------------------------------------------------------------------
# Web lashings, loose mending yarn and small caught scraps.
# ---------------------------------------------------------------------------

for i in (4, 13, 23, 33):
    p = rope_midpoints[i].copy()

    axis = (float_centers[i + 1] - float_centers[i]).normalized()
    normal = surface_normal(p.x, p.y)
    side = normal.cross(axis)

    if side.length < 0.0001:
        side = Vector((-axis.y, axis.x, 0.0))

    side.normalize()

    a = p - side * 0.045
    d = p + side * 0.042
    a.z = max(FLOOR + 0.005, surface_height(a.x, a.y) - 0.008)
    d.z = max(FLOOR + 0.005, surface_height(d.x, d.y) - 0.009)

    lash_path = [
        a,
        p - side * 0.016 + normal * 0.007,
        p + normal * 0.014,
        p + side * 0.016 + normal * 0.006,
        d,
    ]
    tube(lash_path, 0.0055, 4, LASH, 1.0, 0.28, 0.045)


def caught_path(x, y, offsets):
    path = []
    for dx, dy, lift in offsets:
        p = contact_point(x + dx, y + dy, lift)
        p.z = max(FLOOR + 0.003, p.z)
        path.append(p)
    return path


mend_path = caught_path(
    -0.675, -0.473,
    (
        (-0.060, -0.009, -0.007),
        (-0.016,  0.004,  0.006),
        ( 0.032,  0.013,  0.007),
        ( 0.078,  0.001, -0.003),
    )
)
tube(mend_path, [0.0053, 0.0056, 0.0049, 0.0035],
     4, MENDING_GREEN, 1.0, 0.25, 0.043)


weed_path = caught_path(
    -1.254, -0.702,
    (
        (-0.070, -0.013, -0.005),
        (-0.022,  0.008,  0.007),
        ( 0.023,  0.023,  0.010),
        ( 0.063,  0.012,  0.002),
    )
)
tube(weed_path, [0.0044, 0.0091, 0.0070, 0.0024],
     3, WEED, 1.0, 0.27, 0.063, flatten=0.34)


def splinter(x, y, angle, length, width):
    axis = Vector((cos(angle), sin(angle), 0.0))
    side = Vector((-sin(angle), cos(angle), 0.0))

    a = Vector((x, y, 0.0)) - axis * (length * 0.5)
    b = Vector((x, y, 0.0)) + axis * (length * 0.5)

    a.z = max(FLOOR + 0.002, surface_height(a.x, a.y) - 0.003)
    b.z = max(FLOOR + 0.002, surface_height(b.x, b.y) + 0.005)

    up = Vector((0.0, 0.0, 1.0))

    row_a = [
        vertex(a - side * width, (-1.0, 0.0, 0.0)),
        vertex(a + side * width, (1.0, 0.0, 0.0)),
        vertex(a + up * 0.0058, (0.0, 1.0, 0.0)),
    ]
    row_b = [
        vertex(b - side * width * 0.23, (-1.0, 0.0, length)),
        vertex(b + side * width * 0.34, (1.0, 0.0, length)),
        vertex(b + up * 0.0025, (0.0, 1.0, length)),
    ]

    join_rows(row_a, row_b, WOOD)
    face(tuple(reversed(row_a)), WOOD, 0.65)
    face(tuple(row_b), WOOD, 0.85)


splinter(-1.754, -0.653, 0.24, 0.081, 0.0062)
splinter(0.344, -0.374, -0.42, 0.094, 0.0053)


# ---------------------------------------------------------------------------
# One static joined mesh. Every component is closed.
# Recalculate each connected shell and verify its signed volume.
# ---------------------------------------------------------------------------

assert len(verts) == len(fields)
assert len(faces) == len(mat_ids) == len(details)
assert triangle_count() <= 12000, "NetHeap exceeds the triangle budget"

mesh = bpy.data.meshes.new('NetHeap')
mesh.from_pydata(verts, [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

fabric = mesh.attributes.new(
    name='NetFabric', type='FLOAT_VECTOR', domain='POINT'
)
fabric.data.foreach_set(
    'vector', [value for data in fields for value in data]
)

detail = mesh.attributes.new(
    name='detail', type='FLOAT', domain='FACE'
)
detail.data.foreach_set('value', details)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = mat_ids[i]
    poly.use_smooth = True

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges), (
    "Unexpected open edge in NetHeap"
)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

remaining = set(bm.faces)

while remaining:
    start = remaining.pop()
    shell = [start]
    pending = [start]

    while pending:
        current = pending.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in remaining:
                    remaining.remove(neighbour)
                    shell.append(neighbour)
                    pending.append(neighbour)

    origin = shell[0].verts[0].co.copy()
    volume6 = 0.0

    for f in shell:
        points = [v.co - origin for v in f.verts]
        for k in range(1, len(points) - 1):
            volume6 += points[0].dot(points[k].cross(points[k + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=shell)

# Continuous smooth shading across the entire web and all rounded fittings.
for edge in bm.edges:
    edge.smooth = True

for f in bm.faces:
    f.smooth = f.material_index != WOOD

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 12000
assert mesh.attributes.get('detail') is not None
assert mesh.attributes.get('NetFabric') is not None
assert min(v.co.z for v in mesh.vertices) >= FLOOR - 0.00001
assert abs(max(v.co.z for v in mesh.vertices) - 1.85) < 0.015

obj = bpy.data.objects.new('NetHeap', mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-3.44, -7.61, 1.2), (3.44, -2.01, 2.7), 1), ((-8.44, -1.61, 1.2), (-2.83, 1.61, 2.7), 1), ((-3.44, 2.01, 1.2), (3.44, 7.61, 2.7), 1), ((2.83, -1.61, 1.2), (8.44, 1.61, 2.7), 1), ((-4.44, -3.61, 6.5), (4.44, 3.61, 8), 0.7)]
