# The loose netting on top is no part of the baked model: it stays behind as the hidden object `Net`,
# and Tools/Astra/net_heap.py writes it, with its see-through picture, beside the finished model.
import bpy
import bmesh
import math
import random
from mathutils import Matrix, Vector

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
TARGET_HEIGHT = 0.78      # of the bunched web inside; the loose sheets lie on top
TRIANGLE_LIMIT = 18000

# All construction coordinates are relative to the original dock elevation.
# The translation to the original world coordinates is applied to the mesh.
verts = []
faces = []
material_ids = []
priorities = []
fabric_data = []
relief_data = []
materials = []
shells = []
roll_checks = []


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def mix(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, width):
    return exp(-((x / width) ** 2))


def point(p, fabric=(0.0, 0.0, 0.0), relief=(0.0, 0.0, 0.0)):
    p = Vector(p)
    p.z = max(0.0, p.z)
    i = len(verts)
    verts.append(p)
    fabric_data.append(tuple(fabric))
    relief_data.append(tuple(relief))
    return i


def face(ids, mat, detail):
    faces.append(tuple(ids))
    material_ids.append(mat)
    priorities.append(float(detail))


def begin_shell():
    return len(verts), len(faces)


def end_shell(start, name):
    v0, f0 = start
    record = (name, v0, len(verts), f0, len(faces))
    shells.append(record)
    return record


def tris():
    return sum(len(f) - 2 for f in faces)


def frame(t):
    t = Vector(t).normalized()
    ref = Vector((0.0, 0.0, 1.0))
    if abs(t.dot(ref)) > 0.93:
        ref = Vector((0.0, 1.0, 0.0))
    a = t.cross(ref).normalized()
    return a, t.cross(a).normalized()


def join_rows(a, b, mat, detail):
    assert len(a) == len(b)
    for j in range(len(a)):
        k = (j + 1) % len(a)
        face((a[j], a[k], b[k], b[j]), mat, detail)


def catmull(points, i, t):
    a = points[max(0, i - 1)]
    b = points[i]
    c = points[i + 1]
    d = points[min(len(points) - 1, i + 2)]
    return 0.5 * (
        2.0 * b
        + (c - a) * t
        + (2.0 * a - 5.0 * b + 4.0 * c - d) * t * t
        + (-a + 3.0 * b - 3.0 * c + d) * t * t * t
    )


def bezier(a, b, c, d, t):
    q = 1.0 - t
    return (
        a * q ** 3
        + 3.0 * b * q * q * t
        + 3.0 * c * q * t * t
        + d * t ** 3
    )


def resample(points, count):
    lengths = [0.0]
    for a, b in zip(points[:-1], points[1:]):
        lengths.append(lengths[-1] + (b - a).length)

    result = []
    k = 0
    for i in range(count):
        d = lengths[-1] * i / (count - 1)
        while k < len(points) - 2 and lengths[k + 1] < d:
            k += 1
        f = (d - lengths[k]) / max(1.0e-9, lengths[k + 1] - lengths[k])
        result.append(points[k].lerp(points[k + 1], f))
    return result


def curved_path(controls, count):
    controls = [Vector((v[0], v[1], 0.0)) for v in controls]
    dense = []
    for i in range(len(controls) - 1):
        for j in range(18):
            dense.append(catmull(controls, i, j / 18.0))
    dense.append(controls[-1])
    return resample(dense, count)


def path_lengths(path):
    result = [0.0]
    for a, b in zip(path[:-1], path[1:]):
        result.append(result[-1] + (b - a).length)
    return result


# ---------------------------------------------------------------------------
# Bakeable, single-Principled materials.
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name, base):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*base, 1.0)
        tree = self.mat.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()
        self.index = 0

        self.output = self.node('ShaderNodeOutputMaterial')
        self.bsdf = self.node('ShaderNodeBsdfPrincipled')
        self.links.new(self.bsdf.outputs['BSDF'], self.output.inputs['Surface'])
        self.output.location = (3300, 0)
        self.bsdf.location = (2950, 0)

        self.xyz = self.node('ShaderNodeTexCoord').outputs['Object']
        self.normal = self.node('ShaderNodeNewGeometry').outputs['Normal']

        self.u, self.v, self.seed = self.attribute('NetFabric')
        self.crown, self.gather, self.repair = self.attribute('NetRelief')

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (
            -8500 + (self.index % 35) * 300,
            3300 - (self.index // 35) * 390
        )
        self.index += 1
        return n

    def put(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, Vector)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def attribute(self, name):
        n = self.node('ShaderNodeAttribute')
        n.attribute_name = name
        return self.split(n.outputs['Vector'])

    def split(self, v):
        n = self.node('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(self, a, b, c):
        n = self.node('ShaderNodeCombineXYZ')
        for i, x in enumerate((a, b, c)):
            self.put(n.inputs[i], x)
        return n.outputs[0]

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

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def power(self, a, b):
        return self.op('POWER', a, b)

    def limit(self, a):
        return self.op('ADD', a, 0.0, True)

    def band(self, a, low, high):
        return self.op('MULTIPLY', self.sub(a, low), 1.0 / (high - low), True)

    def inv(self, a):
        return self.sub(1.0, a)

    def color(self, a, b, factor):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def tint(self, a, factor):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MULTIPLY'
        self.put(n.inputs[0], 1.0)
        self.put(n.inputs[1], a)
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

    def noise(self, scale, detail=3.0, rough=0.64,
              vector=None, distortion=0.0, color=False):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], self.xyz if vector is None else vector)
        self.put(n.inputs['Scale'], scale)
        self.put(n.inputs['Detail'], detail)
        self.put(n.inputs['Roughness'], rough)
        self.put(n.inputs['Distortion'], distortion)
        return n.outputs['Color'] if color else n.outputs['Fac']

    def cells(self, scale, vector=None):
        n = self.node('ShaderNodeTexVoronoi')
        n.voronoi_dimensions = '3D'
        n.feature = 'F1'
        n.distance = 'EUCLIDEAN'
        self.put(n.inputs['Vector'], self.xyz if vector is None else vector)
        self.put(n.inputs['Scale'], scale)
        self.put(n.inputs['Randomness'], 1.0)
        return n.outputs['Distance']

    def centered(self, value, amount):
        return self.mul(self.sub(value, 0.5), amount)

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
        materials.append(self.mat)
        return len(materials) - 1


def make_net():
    s = Surface('NetHeap | Gathered knotted nylon', (0.013, 0.018, 0.014))

    large = s.noise(1.57, 5.0, 0.68, distortion=0.37)
    cloud = s.noise(5.1, 5.0, 0.67, distortion=0.42)
    medium = s.noise(22.0, 4.0, 0.66, distortion=0.28)
    fine = s.noise(108.0, 3.0, 0.66)
    grain = s.noise(347.0, 3.0, 0.65)

    # NetFabric contains actual distance along the roll, signed distance
    # across its section, and a constant random value for the whole roll.
    seed = s.mul(s.seed, 19.73)
    cloth = s.combine(s.u, s.v, seed)

    warp_a = s.noise(3.1, 4.0, 0.63, cloth, 0.36, True)
    warp_b = s.noise(11.8, 3.0, 0.65, cloth, 0.31, True)
    ax, ay, az = s.split(warp_a)
    bx, by, bz = s.split(warp_b)

    u = s.add(s.u, s.centered(ax, 0.079))
    u = s.add(u, s.centered(bx, 0.014))

    v = s.add(s.v, s.centered(ay, 0.035))
    v = s.add(v, s.centered(by, 0.009))

    # Narrow, wavering filament bundles follow the actual swept geometry.
    # The uneven spacing is made from stretched noise rather than a grid.
    bundle_coord = s.combine(
        s.mul(u, 5.7), s.mul(v, 46.0), seed
    )
    bundle = s.noise(1.0, 4.0, 0.66, bundle_coord, 0.28)

    yarn_v = s.add(v, s.centered(bundle, 0.0078))
    yarn_v = s.add(yarn_v, s.centered(bz, 0.0038))

    filament_a = s.combine(
        s.mul(u, 12.0), s.mul(yarn_v, 151.0), seed
    )
    filament_b = s.combine(
        s.mul(u, 19.0),
        s.mul(s.add(yarn_v, s.mul(u, 0.041)), 197.0),
        s.add(seed, 2.4)
    )

    filament_a = s.noise(1.0, 2.0, 0.58, filament_a, 0.19)
    filament_b = s.noise(1.0, 2.0, 0.56, filament_b, 0.22)

    strand_a = s.band(filament_a, 0.35, 0.62)
    strand_b = s.band(filament_b, 0.43, 0.68)
    strand = s.maximum(s.mul(strand_a, 0.83), s.mul(strand_b, 0.65))
    strand = s.mul(strand, s.add(0.49, s.mul(bundle, 0.79)))

    # More tightly gathered web in the lengthwise furrows.
    gathering = s.limit(
        s.add(s.mul(s.gather, 0.74), s.mul(az, 0.43))
    )
    spread = s.mul(
        s.band(s.crown, 0.43, 0.90),
        s.inv(s.band(gathering, 0.29, 0.79))
    )
    spread = s.mul(spread, s.band(cloud, 0.29, 0.61))

    # Opposed families of distorted, stretched 20–28 mm meshes.
    # An opaque dark backing supplies the appearance of depth in the gaps.
    du = s.add(u, s.centered(az, 0.018))
    dv = s.add(v, s.centered(bz, 0.008))
    du = s.add(du, s.centered(medium, 0.0043))
    dv = s.add(dv, s.centered(fine, 0.0012))

    p1 = s.mul(
        s.add(s.mul(du, 22.4), s.mul(dv, 42.3)), PI
    )
    p2 = s.mul(
        s.sub(s.mul(du, 24.1), s.mul(dv, 39.7)), PI
    )
    p2 = s.add(p2, s.mul(s.sub(bx, 0.5), 1.42))

    def thread(phase, low, high):
        d = s.absolute(s.op('SINE', phase))
        return s.inv(s.band(d, low, high))

    mesh_a = thread(p1, 0.095, 0.355)
    mesh_b = thread(p2, 0.088, 0.339)
    knots = s.mul(mesh_a, mesh_b)

    loose_a = s.add(0.42, s.mul(s.band(by, 0.29, 0.67), 0.58))
    loose_b = s.add(0.38, s.mul(s.band(az, 0.30, 0.69), 0.62))
    net = s.maximum(s.mul(mesh_a, loose_a), s.mul(mesh_b, loose_b))
    net = s.add(s.mul(net, 0.86), s.mul(knots, 0.26))

    fiber = s.add(
        s.mul(strand, s.inv(s.mul(spread, 0.86))),
        s.mul(net, spread)
    )

    # Narrow, irregular strands crossing the gathered yarn at low angles.
    drift = s.add(v, s.mul(u, -0.083))
    drift = s.add(drift, s.centered(ax, 0.022))
    crossing_coord = s.combine(s.mul(u, 15.0), s.mul(drift, 136.0), seed)
    crossing = s.noise(1.0, 3.0, 0.63, crossing_coord, 0.44)
    crossing = s.mul(
        s.band(crossing, 0.56, 0.69), s.band(medium, 0.38, 0.68)
    )
    fiber = s.maximum(fiber, s.mul(crossing, 0.72))

    # Distinct, subdued batches of old nylon.
    base = s.color(
        (0.0048, 0.0091, 0.0070),
        (0.0124, 0.0207, 0.0149),
        s.band(s.seed, 0.02, 0.26)
    )
    base = s.color(
        base, (0.0189, 0.0142, 0.0094),
        s.band(s.seed, 0.29, 0.34)
    )
    base = s.color(
        base, (0.0298, 0.0275, 0.0215),
        s.band(s.seed, 0.55, 0.62)
    )
    base = s.color(
        base, (0.0135, 0.0195, 0.0175),
        s.band(s.seed, 0.78, 0.84)
    )
    base = s.color(
        base, (0.0300, 0.0335, 0.0122),
        s.band(s.seed, 0.953, 0.970)
    )

    nx, ny, nz = s.split(s.normal)
    gx, gy, gz = s.split(s.xyz)

    upward = s.band(nz, -0.06, 0.83)
    altitude = s.band(gz, FLOOR + 0.025, FLOOR + 0.64)
    contact = s.mul(
        s.inv(s.band(gz, FLOOR + 0.012, FLOOR + 0.14)),
        s.inv(s.mul(upward, 0.55))
    )

    exposure = s.mul(upward, s.add(0.32, s.mul(s.crown, 0.68)))
    exposure = s.mul(exposure, s.inv(s.mul(s.gather, 0.61)))

    shade = s.add(0.57, s.mul(s.crown, 0.43))
    shade = s.mul(shade, s.add(0.64, s.mul(upward, 0.36)))
    shade = s.mul(shade, s.add(1.0, s.mul(exposure, 0.44)))
    shade = s.mul(shade, s.inv(s.mul(s.gather, 0.47)))
    shade = s.mul(shade, s.inv(s.mul(contact, 0.62)))
    shade = s.mul(shade, s.add(0.72, s.mul(large, 0.51)))
    shade = s.mul(shade, s.add(0.83, s.mul(altitude, 0.17)))

    fade = s.noise(0.9, 4.0, 0.62, distortion=0.5)
    base = s.color(base, (0.047, 0.041, 0.030), s.mul(s.band(fade, 0.44, 0.66), 0.75))
    base = s.color(base, (0.025, 0.034, 0.024), s.mul(s.band(fade, 0.50, 0.30), 0.60))
    base = s.tint(base, (2.7, 2.6, 2.5))
    base = s.color(base, (0.010, 0.040, 0.029), 0.86)       # green web, like the loose sheets above it
    color = s.tint(base, shade)
    color = s.tint(color, s.add(0.43, s.mul(fiber, 1.02)))

    # Hollow mesh appears dark between the yarns.
    openings = s.mul(spread, s.inv(s.limit(net)))
    color = s.tint(color, s.inv(s.mul(openings, 0.63)))

    silt = s.mul(exposure, s.band(cloud, 0.43, 0.73))
    silt = s.mul(silt, s.band(medium, 0.29, 0.66))
    silt = s.mul(silt, s.add(0.32, s.mul(fiber, 0.68)))
    color = s.color(color, (0.060, 0.080, 0.058), s.mul(silt, 0.20))

    dust = s.mul(s.band(fine, 0.46, 0.72), exposure)
    dust = s.mul(dust, s.maximum(fiber, s.mul(knots, spread)))
    color = s.color(color, (0.083, 0.082, 0.067), s.mul(dust, 0.23))

    knot_light = s.mul(s.mul(knots, spread), upward)
    color = s.color(
        color, (0.099, 0.102, 0.081), s.mul(knot_light, 0.39)
    )

    # One small repair, confined to the upper side of a single roll.
    repair_distance = s.add(
        s.absolute(s.sub(s.u, 0.92)),
        s.mul(s.absolute(s.v), 1.33)
    )
    repair_distance = s.add(repair_distance, s.centered(medium, 0.125))
    repair = s.mul(
        s.repair, s.inv(s.band(repair_distance, 0.13, 0.205))
    )
    repair = s.mul(repair, s.band(s.crown, 0.37, 0.76))
    repair_yarn = s.maximum(
        thread(s.mul(s.add(s.mul(u, 24.0), s.mul(v, 44.0)), PI), 0.13, 0.40),
        thread(s.mul(s.sub(s.mul(u, 23.0), s.mul(v, 41.0)), PI), 0.12, 0.38)
    )
    mend = s.mul(repair, repair_yarn)
    color = s.color(color, (0.018, 0.077, 0.052), s.mul(mend, 0.85))

    # Entrained weed, short fragments and scattered fish scales are flat.
    weed_vector = s.combine(
        s.mul(s.add(u, s.mul(v, 0.45)), 23.0),
        s.mul(s.sub(v, s.mul(u, 0.21)), 105.0),
        seed
    )
    weed = s.noise(1.0, 3.0, 0.66, weed_vector, 0.56)
    weed = s.mul(s.band(weed, 0.672, 0.759), s.band(cloud, 0.565, 0.72))
    weed = s.mul(weed, upward)
    color = s.color(color, (0.161, 0.101, 0.025), s.mul(weed, 0.74))

    scale_vector = s.combine(
        s.mul(s.u, 1.07), s.mul(s.v, 1.51),
        s.add(seed, s.mul(bz, 0.017))
    )
    scales = s.inv(s.band(s.cells(25.0, scale_vector), 0.044, 0.127))
    scales = s.mul(scales, s.band(medium, 0.57, 0.705))
    scales = s.mul(scales, s.band(fine, 0.37, 0.64))
    scales = s.mul(scales, upward)
    color = s.color(color, (0.307, 0.337, 0.314), s.mul(scales, 0.74))

    salt = s.mul(s.band(grain, 0.69, 0.795), s.band(cloud, 0.50, 0.72))
    color = s.color(color, (0.163, 0.165, 0.134), s.mul(salt, 0.18))

    crease_coord = s.combine(
        s.mul(u, 7.7), s.mul(v, 32.0), s.add(seed, 7.9)
    )
    creases = s.noise(1.0, 4.0, 0.67, crease_coord, 0.41)
    narrow = s.inv(s.band(s.absolute(s.sub(creases, 0.445)), 0.008, 0.064))
    narrow = s.mul(narrow, s.band(az, 0.27, 0.69))
    color = s.tint(color, s.inv(s.mul(narrow, 0.55)))

    yarn_height = s.add(s.mul(fiber, 0.68), s.mul(knots, 0.16))
    yarn_height = s.add(yarn_height, s.mul(mend, 0.30))
    yarn_height = s.add(yarn_height, s.mul(weed, 0.22))
    yarn_height = s.add(yarn_height, s.mul(scales, 0.17))

    coarse_height = s.add(s.mul(bundle, 0.58), s.mul(creases, 0.42))
    coarse_height = s.sub(coarse_height, s.mul(narrow, 0.23))

    normal = s.bump(grain, 0.29, 0.00052)
    normal = s.bump(yarn_height, 0.79, 0.0025, normal)
    normal = s.bump(coarse_height, 0.85, 0.024, normal)

    rough = s.add(0.868, s.add(s.mul(cloud, 0.075), s.mul(fine, 0.055)))
    rough = s.minimum(1.0, s.maximum(0.85, rough))
    return s.finish(color, 0.0, rough, normal)


def make_core():
    s = Surface('NetHeap | Deep compressed web', (0.004, 0.006, 0.005))
    cloud = s.noise(4.1, 5.0, 0.68, distortion=0.52)
    tangled = s.noise(37.0, 4.0, 0.68, distortion=0.53)
    fine = s.noise(178.0, 3.0, 0.65)
    color = s.color(
        (0.0017, 0.0024, 0.0020),
        (0.0080, 0.0110, 0.0082),
        s.band(cloud, 0.19, 0.81)
    )
    color = s.tint(color, s.add(0.48, s.mul(tangled, 0.77)))
    normal = s.bump(fine, 0.48, 0.0018)
    normal = s.bump(tangled, 0.71, 0.006, normal)
    return s.finish(color, 0.0, 0.98, normal)


def make_foam(name, base, faded, dirt):
    s = Surface(name, base)
    cloud = s.noise(5.3, 5.0, 0.64, distortion=0.35)
    wear = s.noise(25.0, 4.0, 0.67)
    fine = s.noise(118.0, 4.0, 0.65)
    pores = s.inv(s.band(s.cells(203.0), 0.067, 0.239))
    bites = s.inv(s.band(s.cells(44.0), 0.051, 0.195))

    radial = s.op('SQRT', s.add(s.mul(s.u, s.u), s.mul(s.v, s.v)))
    end = s.band(s.absolute(s.seed), 0.61, 0.98)
    bore = s.mul(end, s.inv(s.band(radial, 0.14, 0.255)))
    lip = s.mul(end, s.inv(s.band(radial, 0.25, 0.56)))

    erosion = s.mul(s.band(wear, 0.51, 0.71), s.band(fine, 0.32, 0.65))
    color = s.color(base, faded, s.band(cloud, 0.22, 0.78))
    color = s.tint(color, s.add(0.77, s.mul(s.crown, 0.34)))
    color = s.color(color, dirt, s.mul(erosion, 0.63))
    color = s.color(color, dirt, s.mul(end, s.mul(wear, 0.49)))
    color = s.color(color, (0.093, 0.083, 0.066), s.mul(lip, 0.76))
    color = s.color(color, (0.016, 0.015, 0.012), s.mul(bore, 0.98))
    color = s.tint(color, s.add(0.77, s.mul(fine, 0.40)))
    color = s.color(color, dirt, s.mul(pores, 0.39))
    color = s.color(color, dirt, s.mul(bites, 0.58))

    scratches = s.noise(
        43.0, 3.0, 0.61,
        s.vec('MULTIPLY', s.xyz, (1.5, 1.1, 5.7)), 0.29
    )
    scratches = s.band(scratches, 0.65, 0.76)
    color = s.color(color, faded, s.mul(scratches, 0.50))

    chalk = s.mul(s.band(fine, 0.625, 0.77), s.band(cloud, 0.44, 0.66))
    color = s.color(color, (0.745, 0.723, 0.629), s.mul(chalk, 0.35))

    h = s.sub(s.mul(fine, 0.53), s.mul(pores, 0.73))
    h = s.sub(h, s.mul(scratches, 0.39))
    normal = s.bump(h, 0.61, 0.0016)
    h2 = s.sub(cloud, s.add(s.mul(erosion, 0.36), s.mul(bites, 0.63)))
    h2 = s.sub(h2, s.mul(bore, 0.91))
    normal = s.bump(h2, 0.56, 0.0042, normal)

    rough = s.add(0.59, s.add(s.mul(wear, 0.22), s.mul(pores, 0.10)))
    return s.finish(color, 0.0, rough, normal)


def make_rope(name, dark, light, pitch, plies):
    s = Surface(name, dark)
    cloud = s.noise(5.4, 4.0, 0.67)
    variation = s.noise(42.0, 4.0, 0.65)
    fiber = s.noise(302.0, 3.0, 0.65)

    theta = s.op('ARCTAN2', s.v, s.u)
    phase = s.sub(s.mul(theta, plies), s.mul(s.seed, TAU / pitch))
    phase = s.add(phase, s.centered(variation, 0.53))
    lay = s.power(s.add(0.5, s.mul(0.5, s.op('COSINE', phase))), 0.45)
    fine_phase = s.add(s.mul(phase, 5.0), s.mul(s.seed, 113.0))
    filaments = s.add(0.5, s.mul(0.5, s.op('COSINE', fine_phase)))

    color = s.color(
        dark, light,
        s.limit(s.add(s.mul(cloud, 0.46), s.mul(lay, 0.57)))
    )
    color = s.tint(color, s.add(0.70, s.mul(variation, 0.49)))
    color = s.color(
        color, (0.267, 0.228, 0.155),
        s.mul(s.band(fiber, 0.64, 0.78), s.mul(lay, 0.32))
    )
    color = s.color(
        color, (0.028, 0.035, 0.021),
        s.mul(s.band(cloud, 0.59, 0.74), 0.38)
    )

    normal = s.bump(
        s.add(s.mul(filaments, 0.61), s.mul(fiber, 0.39)), 0.48, 0.0011
    )
    normal = s.bump(lay, 0.75, 0.0027, normal)
    return s.finish(color, 0.0, s.add(0.65, s.mul(variation, 0.21)), normal)


def make_bronze():
    s = Surface('NetHeap | Worn steel-bronze purse rings',
                (0.102, 0.067, 0.034))
    cloud = s.noise(9.0, 5.0, 0.65)
    wear = s.noise(49.0, 4.0, 0.68)
    grain = s.noise(231.0, 3.0, 0.64)
    pits = s.inv(s.band(s.cells(171.0), 0.068, 0.212))

    stain = s.band(s.add(s.mul(cloud, 0.63), s.mul(wear, 0.37)), 0.39, 0.63)
    color = s.color(
        (0.067, 0.045, 0.024),
        (0.244, 0.147, 0.062),
        s.band(wear, 0.23, 0.75)
    )
    color = s.color(color, (0.028, 0.075, 0.055), s.mul(stain, 0.88))
    color = s.tint(color, s.inv(s.mul(pits, 0.53)))
    rub = s.mul(s.band(grain, 0.58, 0.72), s.inv(s.mul(stain, 0.76)))
    color = s.color(color, (0.252, 0.204, 0.129), s.mul(rub, 0.50))

    normal = s.bump(s.sub(grain, s.mul(pits, 0.91)), 0.48, 0.0010)
    normal = s.bump(wear, 0.32, 0.0015, normal)
    metal = s.sub(0.73, s.mul(stain, 0.51))
    rough = s.add(0.53, s.add(s.mul(stain, 0.23), s.mul(grain, 0.09)))
    return s.finish(color, metal, rough, normal)


NET = make_net()
CORE = make_core()

WHITE = make_foam(
    'NetHeap | Worn grey-white foam',
    (0.389, 0.399, 0.364), (0.657, 0.660, 0.605),
    (0.147, 0.137, 0.103)
)
YELLOW = make_foam(
    'NetHeap | Faded yellow foam',
    (0.359, 0.269, 0.116), (0.644, 0.539, 0.271),
    (0.147, 0.105, 0.047)
)
CORK = make_rope(
    'NetHeap | Heavy cork-line rope',
    (0.038, 0.032, 0.019), (0.164, 0.140, 0.081), 0.049, 3.0
)
LEAD_ROPE = make_rope(
    'NetHeap | Grey-brown sinking rope',
    (0.025, 0.027, 0.022), (0.122, 0.116, 0.091), 0.064, 3.0
)
LIGHT_ROPE = make_rope(
    'NetHeap | Chafed pale hauling rope',
    (0.098, 0.084, 0.053), (0.337, 0.291, 0.195), 0.043, 3.0
)
LASH = make_rope(
    'NetHeap | Tarred cork lashings',
    (0.006, 0.011, 0.008), (0.049, 0.061, 0.039), 0.024, 2.0
)
BRONZE = make_bronze()


# ---------------------------------------------------------------------------
# A spatial index of the triangles already laid.
# The height test uses the actual swept sections and the actual core.
# ---------------------------------------------------------------------------

class Support:
    def __init__(self):
        self.bins = {}
        self.scale = 10.0

    def add_triangle(self, ia, ib, ic):
        a = verts[ia]
        b = verts[ib]
        c = verts[ic]

        det = (
            (b.y - c.y) * (a.x - c.x)
            + (c.x - b.x) * (a.y - c.y)
        )
        if abs(det) < 1.0e-12:
            return

        xmin = math.floor(min(a.x, b.x, c.x) * self.scale)
        xmax = math.floor(max(a.x, b.x, c.x) * self.scale)
        ymin = math.floor(min(a.y, b.y, c.y) * self.scale)
        ymax = math.floor(max(a.y, b.y, c.y) * self.scale)

        record = (a, b, c, 1.0 / det)
        for ix in range(xmin, xmax + 1):
            for iy in range(ymin, ymax + 1):
                self.bins.setdefault((ix, iy), []).append(record)

    def add_shell(self, shell):
        for f in faces[shell[3]:shell[4]]:
            for k in range(1, len(f) - 1):
                self.add_triangle(f[0], f[k], f[k + 1])

    def height(self, x, y):
        key = (math.floor(x * self.scale), math.floor(y * self.scale))
        result = 0.0

        for a, b, c, inv in self.bins.get(key, ()):
            wa = (
                (b.y - c.y) * (x - c.x)
                + (c.x - b.x) * (y - c.y)
            ) * inv
            wb = (
                (c.y - a.y) * (x - c.x)
                + (a.x - c.x) * (y - c.y)
            ) * inv
            wc = 1.0 - wa - wb
            if min(wa, wb, wc) >= -0.00001:
                result = max(result, wa * a.z + wb * b.z + wc * c.z)
        return result

    def normal(self, x, y, step=0.032):
        dx = self.height(x + step, y) - self.height(x - step, y)
        dy = self.height(x, y + step) - self.height(x, y - step)
        return Vector((-dx, -dy, 2.0 * step)).normalized()


support = Support()


def horizontal_axes(path):
    result = []
    for i in range(len(path)):
        a = path[max(0, i - 1)]
        b = path[min(len(path) - 1, i + 1)]
        t = Vector((b.x - a.x, b.y - a.y, 0.0)).normalized()
        result.append(Vector((-t.y, t.x, 0.0)))
    return result


def tube(path, radius, sides, mat, name, detail=0.6, phase=0.0,
         irregularity=0.015, floor_clearance=True):
    path = [Vector(p) for p in path]
    assert len(path) >= 2

    radii = (
        list(radius) if isinstance(radius, (list, tuple))
        else [radius] * len(path)
    )
    assert len(radii) == len(path)

    for i in range(1, len(path)):
        if (path[i] - path[i - 1]).length < 0.00001:
            path[i].x += 0.0001

    lengths = path_lengths(path)
    directions = [
        (b - a).normalized() for a, b in zip(path[:-1], path[1:])
    ]
    tangents = []

    for i in range(len(path)):
        if i == 0:
            t = directions[0].copy()
        elif i == len(path) - 1:
            t = directions[-1].copy()
        else:
            t = directions[i - 1] + directions[i]
            if t.length < 0.001:
                t = directions[i].copy()
        tangents.append(t.normalized())

    a, b = frame(tangents[0])
    start = begin_shell()
    rows = []

    for i, (p, t) in enumerate(zip(path, tangents)):
        if i:
            a = tangents[i - 1].rotation_difference(t) @ a
            a -= t * a.dot(t)
            if a.length < 0.0001:
                a, b = frame(t)
            else:
                a.normalize()
                b = t.cross(a).normalized()

        row = []
        for j in range(sides):
            angle = TAU * j / sides + phase
            r = radii[i] * (
                1.0 + irregularity * sin(2.0 * angle + 22.0 * lengths[i])
                + 0.45 * irregularity * cos(3.0 * angle - 17.0 * lengths[i])
            )
            q = p + r * (a * cos(angle) + b * sin(angle))
            if floor_clearance:
                q.z = max(0.00005, q.z)

            row.append(point(q, (cos(angle), sin(angle), lengths[i])))
        rows.append(row)

    for x, y in zip(rows[:-1], rows[1:]):
        join_rows(x, y, mat, detail)
    face(tuple(reversed(rows[0])), mat, detail)
    face(tuple(rows[-1]), mat, detail)

    return end_shell(start, name)


def connect_four_eight(small, large, mat, reverse=False):
    for j in range(4):
        k = (j + 1) % 4
        a = small[j]
        b = small[k]
        c = large[(2 * j) % 8]
        d = large[(2 * j + 1) % 8]
        e = large[(2 * j + 2) % 8]

        for tri in ((a, c, d), (a, d, b), (b, d, e)):
            face(tuple(reversed(tri)) if reverse else tri, mat, 0.7)


yellow_indices = set(rng.sample(range(87), 17))
corks = []


def make_cork(center, axis, index):
    start = begin_shell()
    a, b = frame(axis)
    roll = rng.uniform(0.0, TAU)
    radius = rng.uniform(0.0563, 0.0580)
    half_length = rng.uniform(0.0694, 0.0701)
    dent = rng.uniform(0.0, TAU)
    dent_height = rng.uniform(-0.53, 0.53)
    depth = rng.uniform(0.044, 0.129)
    fading = rng.uniform(0.28, 0.91)

    mat = YELLOW if index in yellow_indices else WHITE
    rows = []

    for k, (count, axial, radial) in enumerate((
        (4, -1.000, 0.420),
        (8, -0.594, 0.980),
        (8,  0.594, 1.000),
        (4,  1.000, 0.433),
    )):
        row = []
        for j in range(count):
            angle = TAU * j / count + roll
            delta = math.atan2(sin(angle - dent), cos(angle - dent))
            bite = depth * bell(delta, 0.61) * bell(axial - dent_height, 0.72)
            irregularity = (
                0.014 * sin(3.0 * angle + index + 1.3 * axial)
                + 0.008 * cos(5.0 * angle - 0.6 * index)
            )
            r = radius * radial * (1.0 + irregularity - bite)
            along = half_length * axial
            if k in (1, 2):
                along += 0.0011 * sin(2.0 * angle + index * 1.3)

            q = center + axis * along
            q += a * (r * cos(angle))
            q += b * (r * sin(angle) * 0.988)
            row.append(point(
                q,
                (r * cos(angle) / radius, r * sin(angle) / radius, axial),
                (fading, 0.0, 0.0)
            ))
        rows.append(row)

    face(tuple(reversed(rows[0])), mat, 0.7)
    connect_four_eight(rows[0], rows[1], mat)
    join_rows(rows[1], rows[2], mat, 0.7)
    connect_four_eight(rows[3], rows[2], mat, True)
    face(tuple(rows[3]), mat, 0.7)

    record = end_shell(start, 'Foam cork %03d' % index)
    return record



# ---------------------------------------------------------------------------
# The heap, laid the way a power block drops a seine: long limp strands of
# gathered web in zigzags, layer on layer, each draped over what is below.
# ---------------------------------------------------------------------------

def make_core_geometry():
    start = begin_shell()
    n = 28
    rows = []
    for k, (r, h) in enumerate(((0.76, 0.0), (0.80, 0.10), (0.72, 0.25), (0.60, 0.42), (0.36, 0.55), (0.15, 0.62))):
        row = []
        for j in range(n):
            a = TAU * j / n
            w = 1.0 + 0.05 * sin(3.0 * a + 0.4) + 0.035 * sin(5.0 * a + k)
            x, y = outline(a, r * w)
            z = h * (1.0 + 0.10 * sin(2.3 * x + 1.7 * y + 0.5)) if k else 0.0
            row.append(point((x, y, z), (0.30 * k, 0.17 * j, 0.31), (0.35, 0.8, 0.0)))
        rows.append(row)
    bottom = point((CX, 0.0, 0.0), (0, 0, 0.31), (0.2, 0.9, 0))
    top = point((CX - 0.1, 0.05, 0.64), (2.0, 0.5, 0.31), (0.4, 0.7, 0))
    for j in range(n):
        k = (j + 1) % n
        face((bottom, rows[0][k], rows[0][j]), CORE, 0.1)
        face((top, rows[-1][j], rows[-1][k]), CORE, 0.3)
    for a, b in zip(rows[:-1], rows[1:]):
        join_rows(a, b, CORE, 0.3)
    support.add_shell(end_shell(start, 'Inner mound'))


CX, HALF_X, HALF_Y = 0.16, 2.24, 1.56


def outline(a, r=1.0):
    c, s = cos(a), sin(a)
    p = 0.86
    return (
        CX + HALF_X * r * math.copysign(abs(c) ** p, c),
        HALF_Y * r * math.copysign(abs(s) ** p, s),
    )


def fingers(first, last, count, outer, inner):
    # Loops that hang out over the edge all round the foot of the heap.
    result = []
    step = (last - first) / (2 * count)
    lean = rng.uniform(0.3, 0.7)
    for i in range(2 * count + 1):
        a = first + step * (i + rng.uniform(-0.16, 0.16))
        if i % 2:
            r = outer * rng.uniform(0.93, 1.02)
            result += [outline(a - 0.30 * step, r), outline(a + 0.36 * step, r * rng.uniform(0.97, 1.0))]
        else:
            r = inner * rng.uniform(0.84, 1.12)
            a += lean * step
            result += [outline(a - 0.25 * step, r), outline(a + 0.25 * step, r)]
    return result


def zigzag(cx, cy, sx, sy, turn, pitch):
    count = max(2, int(round(2.0 * sx / pitch)))
    result = []
    for i in range(count + 1):
        x = -sx + 2.0 * sx * i / count
        reach = sy * sqrt(max(0.12, 1.0 - 0.80 * (x / sx) ** 2))
        side = 1.0 if i % 2 else -1.0
        tilt = rng.uniform(-0.13, 0.13)
        for y, dx in ((-side * reach * rng.uniform(0.80, 1.05), -0.16 * pitch), (0.0, rng.uniform(-0.10, 0.10)), (side * reach * rng.uniform(0.80, 1.05), 0.16 * pitch)):
            px, py = x + dx + tilt * y, y
            result.append((cx + px * cos(turn) - py * sin(turn), cy + px * sin(turn) + py * cos(turn)))
    return result


#           lateral, height, crown, gathering
LIMP = (
    ( 1.00, 0.30, 0.50, 0.40), ( 0.80, 0.80, 0.88, 0.12), ( 0.50, 0.74, 0.62, 0.86),
    ( 0.16, 1.00, 1.00, 0.05), (-0.14, 0.72, 0.60, 0.90), (-0.48, 0.96, 0.95, 0.08),
    (-0.78, 0.66, 0.72, 0.60), (-1.00, 0.26, 0.45, 0.46), (-0.62, 0.00, 0.10, 0.85),
    ( 0.62, 0.00, 0.10, 0.85),
)


def stations_along(controls, straight, bend, hidden):
    # More sections in the visible bends than along straight or buried web.
    dense = curved_path(controls, 700)
    weight = [0.0]
    for i in range(1, len(dense)):
        a = dense[i] - dense[i - 1]
        b = dense[min(i + 1, len(dense) - 1)] - dense[min(i, len(dense) - 2)]
        turn = abs(math.atan2(a.x * b.y - a.y * b.x, a.x * b.x + a.y * b.y))
        far = math.hypot((dense[i].x - CX) / HALF_X, dense[i].y / HALF_Y)
        share = smooth(hidden - 0.12, hidden + 0.05, far) if hidden else 1.0
        weight.append(weight[-1] + a.length / straight + turn / bend * mix(0.30, 1.0, share))
    count = max(8, int(round(weight[-1])) + 1)
    result, k = [], 0
    for i in range(count):
        w = weight[-1] * i / (count - 1)
        while k < len(dense) - 2 and weight[k + 1] < w:
            k += 1
        result.append(dense[k].lerp(dense[k + 1], clamp((w - weight[k]) / max(1e-9, weight[k + 1] - weight[k]))))
    return result


def lay_strand(controls, batch, width, thick, spacing, name, sink=0.045):
    path = stations_along(controls, *spacing)
    sides = horizontal_axes(path)
    lengths = path_lengths(path)
    f1, f2, f3 = (rng.uniform(0.0, TAU) for _ in range(3))
    start = begin_shell()
    rows = []
    pending = []
    seats = []
    unders = [0.0] * len(LIMP)
    for i, (p, side, d) in enumerate(zip(path, sides, lengths)):
        end = smooth(0.0, 0.42, min(d, lengths[-1] - d))
        swell = 0.55 * sin(2.1 * d + f1) + 0.45 * sin(4.7 * d + f2)
        w = 0.5 * width * (1.0 + 0.26 * swell) * (0.45 + 0.55 * end)
        h = thick * (1.0 - 0.24 * swell + 0.16 * sin(6.1 * d + f3)) * (0.35 + 0.65 * end)
        here = [support.height(p.x + side.x * w * s, p.y + side.y * w * s) for s in (-0.8, -0.4, 0.0, 0.4, 0.8)]
        seat = 0.5 * (sum(here) / 5.0 + here[2])
        if seats:
            seat = min(max(seat, seats[-1] - 0.17), seats[-1] + 0.12)
        seats.append(seat)
        row = []
        lean = 0.20 * sin(1.7 * d + f2)
        for j, (sx, sz, crown, gather) in enumerate(LIMP):
            pleat = 0.13 * sin(3.4 * d + 2.3 * j + f1) + 0.10 * sin(7.3 * d - 1.7 * j + f3)
            x = sx * (1.0 + 0.10 * sin(5.3 * d + j + f2)) + lean * sz * 0.5 + pleat * 0.45 * sz
            q = p + side * (w * x)
            under = support.height(q.x, q.y)
            if rows:
                under = mix(under, unders[j], 0.45)
            unders[j] = under
            base = mix(seat, clamp(under, seat - 0.16, seat + 0.09), 0.62)
            if sz == 0.0:
                z = max(0.0, base - sink)
            else:
                z = base - 0.4 * sink + h * max(0.12, sz + pleat * smooth(0.3, 0.7, sz)) - (1.0 - end) * 0.6 * thick
                z = max(z, base - sink + 0.012)
            q.z = max(0.0, z)
            row.append(point(q, (d, sx * w, batch), (clamp(crown + 0.6 * pleat), clamp(gather - 0.5 * pleat), 0.0)))
        rows.append(row)
        if i:
            f0 = len(faces)
            join_rows(rows[-2], rows[-1], NET, 0.8)
            pending.append((f0, len(faces)))
        # The strand settles on its own earlier bends too.
        if len(pending) > 4:
            a, b = pending.pop(0)
            support.add_shell((None, 0, 0, a, b))
    face(tuple(reversed(rows[0])), NET, 0.8)
    face(tuple(rows[-1]), NET, 0.8)
    for a, b in pending:
        support.add_shell((None, 0, 0, a, b))
    end_shell(start, name)


make_core_geometry()
S = (0.13, 0.30, 0.0)      # spacing of the sections: straight, in bends, hidden share
# controls, batch (colour of the web), width, thickness, spacing, name, sink into what lies below
lay_strand(fingers(0.25, 3.45, 10, 0.92, 0.62), 0.31, 0.40, 0.17, S, 'Foot strand 1')
lay_strand(fingers(3.38, 6.60, 10, 0.92, 0.60), 0.14, 0.38, 0.17, S, 'Foot strand 2')
lay_strand(fingers(0.90, 7.10, 17, 0.79, 0.45), 0.58, 0.36, 0.16, S, 'Second ring')
lay_strand(zigzag(-0.72, 0.02, 1.02, 1.14, 0.20, 0.30), 0.60, 0.32, 0.15, S, 'Second layer west')
lay_strand(zigzag(0.92, 0.00, 0.98, 1.08, -0.28, 0.30), 0.08, 0.32, 0.15, S, 'Second layer east')
lay_strand(zigzag(-0.10, 0.04, 1.10, 0.84, 0.95, 0.29), 0.82, 0.31, 0.15, S, 'Third layer')
lay_strand(zigzag(-0.38, 0.02, 0.72, 0.60, -0.35, 0.28), 0.33, 0.30, 0.14, S, 'Top layer')

# Bring the net to its measured outer size, then lay the gear on it.
net_x = (min(p.x for p in verts), max(p.x for p in verts))
net_y = (min(p.y for p in verts), max(p.y for p in verts))
net_z = max(p.z for p in verts)
for p in verts:
    p.x = -2.13 + (p.x - net_x[0]) * (2.435 + 2.13) / (net_x[1] - net_x[0])
    p.y = -1.605 + (p.y - net_y[0]) * 3.21 / (net_y[1] - net_y[0])
    p.z *= TARGET_HEIGHT / net_z


def slump(voxel, passes, keep):
    """Melt the strands into one closed, soft surface and thin it out.
    voxel: grid in metres; passes: rounds of smoothing; keep: triangles left."""
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform
    tri = [(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)]
    tree = BVHTree.FromPolygons(verts, tri)
    raw = bpy.data.meshes.new('raw')
    raw.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new('raw', raw)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new('melt', 'REMESH')
    m.mode, m.voxel_size = 'VOXEL', voxel
    # Small slack wrinkles that a gathered web has all over, about 10 cm apart.
    wrinkle = bpy.data.textures.new('wrinkle', 'CLOUDS')
    wrinkle.noise_type, wrinkle.noise_scale, wrinkle.noise_depth = 'HARD_NOISE', 0.13, 1
    m = ob.modifiers.new('wrinkle', 'DISPLACE')
    m.texture, m.strength, m.mid_level = wrinkle, -0.075, 0.35
    m = ob.modifiers.new('soft', 'SMOOTH')
    m.factor, m.iterations = 0.5, passes
    m = ob.modifiers.new('thin', 'DECIMATE')
    m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    whole = len(ob.evaluated_get(dg).data.loop_triangles) or 1
    total = sum(len(p.vertices) - 2 for p in ob.evaluated_get(dg).data.polygons)
    m.ratio = min(1.0, keep / total)
    dg.update()
    bm = bmesh.new()
    bm.from_mesh(ob.evaluated_get(dg).data)
    # Only the outer skin: pockets shut inside the heap are their own islands.
    left, best = set(bm.faces), []
    while left:
        group = [left.pop()]
        for g in group:
            for e in g.edges:
                for n in e.link_faces:
                    if n in left:
                        left.remove(n)
                        group.append(n)
        best = max(best, group, key=len)
    best = set(best)
    bmesh.ops.delete(bm, geom=[g for g in bm.faces if g not in best], context='FACES')
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.verts.index_update()
    skin = BVHTree.FromBMesh(bm)
    # How much sky each point sees, 0 to 1: deep folds stay dark.
    sky = []
    dirs = [Vector((cos(TAU * i / 12) * r, sin(TAU * i / 12) * r, z)) for z, r in ((0.25, 0.97), (0.6, 0.8), (0.92, 0.39)) for i in range(12)]
    for v in bm.verts:
        o = v.co + v.normal * 0.012
        sky.append(sum(skin.ray_cast(o, d, 0.45)[0] is None for d in dirs) / len(dirs))
    new, looks = [], []
    for g in bm.faces:
        where, _, hit, _ = tree.find_nearest(g.calc_center_median())
        t = tri[hit]
        ids = []
        for v in g.verts:
            # The web runs on in a straight line from the strand under this face.
            fab = barycentric_transform(v.co, *(verts[i] for i in t), *(Vector(fabric_data[i]) for i in t))
            rel = barycentric_transform(where, *(verts[i] for i in t), *(Vector(relief_data[i]) for i in t))
            mid = barycentric_transform(where, *(verts[i] for i in t), *(Vector(fabric_data[i]) for i in t))
            fab = [clamp(fab[i], mid[i] - 0.12, mid[i] + 0.12) for i in range(2)] + [mid[2]]
            open_ = smooth(0.12, 0.62, sky[v.index])
            looks.append((tuple(fab), (clamp(rel[0] * (0.25 + 0.75 * open_)), clamp(max(rel[1] * 0.6, 1.0 - 1.1 * open_)), 0.0)))
            ids.append(v.index)
        new.append(tuple(ids))
    points = [v.co.copy() for v in bm.verts]
    low = min(p.z for p in points)
    for p in points:
        p.z = 0.0 if p.z - low < 0.02 else p.z - low
    bm.free()
    bpy.data.objects.remove(ob)
    return points, new, looks


soft, soft_faces, corner_looks = slump(0.022, 4, 4000)
verts[:] = soft
faces[:] = soft_faces
material_ids[:] = [NET] * len(faces)
priorities[:] = [0.8] * len(faces)
fabric_data[:] = [(0.0, 0.0, 0.0)] * len(verts)
relief_data[:] = [(0.0, 0.0, 0.0)] * len(verts)
shells[:] = [('Net', 0, len(verts), 0, len(faces))]
# The smoothing drew the heap in a little: back to its measured size.
for axis, (lo, hi) in enumerate(((-1.78, 2.435), (-1.605, 1.605), (0.0, TARGET_HEIGHT))):
    a, b = min(p[axis] for p in verts), max(p[axis] for p in verts)
    for p in verts:
        p[axis] = lo + (p[axis] - a) * (hi - lo) / (b - a)
print('NET', tris(), len(verts))



def drape(length, width, squeeze, waves, at, turn, name, solids):
    """Lets a loose sheet of netting fall on the heap and settle. Returns its points, faces and uv.
    length, width: of the sheet, metres; squeeze: how far it is gathered; waves: number of gathers;
    at, turn: where it falls; solids: objects it lands on."""
    nx, ny = int(length / 0.055), int(width / 0.055)
    pts, quads = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx - 0.5, j / ny - 0.5
            wave = TAU * waves * u + 1.3 * sin(5.0 * v + turn)
            x = u * length * squeeze + 0.05 * sin(7.0 * v + 2.0 * u)
            y = v * width * mix(squeeze, 1.0, 0.45) + 0.09 * sin(wave * 0.5)
            z = at[2] + 0.13 * sin(wave) + 0.07 * sin(9.0 * v + 3.0 * u)
            pts.append((at[0] + x * cos(turn) - y * sin(turn), at[1] + x * sin(turn) + y * cos(turn), z))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            quads.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], quads)
    layer = me.uv_layers.new(name='UVMap')
    for loop in me.loops:
        j, i = divmod(loop.vertex_index, nx + 1)
        layer.data[loop.index].uv = (i / nx * length / TILE, j / ny * width / TILE)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new('cloth', 'CLOTH')
    c = m.settings
    c.quality, c.mass = 7, 0.25
    c.tension_stiffness = c.compression_stiffness = 12.0
    c.shear_stiffness, c.bending_stiffness = 1.5, 0.04
    c.air_damping = 2.5
    k = m.collision_settings
    k.use_collision, k.collision_quality, k.distance_min = True, 3, 0.012
    k.use_self_collision, k.self_distance_min = True, 0.012
    m.point_cache.frame_start, m.point_cache.frame_end = 1, FRAMES
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, FRAMES
    for frame in range(1, FRAMES + 1):
        scene.frame_set(frame)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    done = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.clear()
    ob.data = done
    return ob


def collider(ob):
    ob.modifiers.new('solid', 'COLLISION')
    ob.collision.thickness_outer = 0.012
    ob.collision.cloth_friction = 25.0


TILE = 0.30        # metres of netting that one picture covers
FRAMES = 90        # moments the falling netting gets to settle
solid = bpy.data.meshes.new('solid')
solid.from_pydata(verts, [], faces)
solid = bpy.data.objects.new('solid', solid)
ground = bpy.data.meshes.new('ground')
ground.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
ground = bpy.data.objects.new('ground', ground)
for ob in (solid, ground):
    bpy.context.scene.collection.objects.link(ob)
    collider(ob)
sheets = []
for args in ((7.4, 5.0, 0.50, 12, (0.30, 0.0, 1.05), 0.12, 'Sheet 1'), (6.0, 3.2, 0.46, 11, (-0.10, 0.05, 1.35), 0.95, 'Sheet 2'), (4.6, 2.4, 0.42, 9, (0.25, -0.10, 1.60), -0.45, 'Sheet 3')):
    sheet = drape(*args, None)
    collider(sheet)
    sheets.append(sheet)
for ob in (solid, ground):
    bpy.data.objects.remove(ob)
sheet_points = []
for ob in sheets:
    ob.modifiers.clear()
    print('SHEET', ob.name, len(ob.data.polygons), [round(v, 2) for v in ob.dimensions], round(max(v.co.z for v in ob.data.vertices), 2))

support = Support()
for ob in sheets:
    first = len(verts)
    verts.extend(v.co.copy() for v in ob.data.vertices)
    for f in ob.data.polygons:
        q = f.vertices
        support.add_triangle(first + q[0], first + q[1], first + q[2])
        support.add_triangle(first + q[0], first + q[2], first + q[3])
    del verts[first:]
for f in faces:
    for k in range(1, len(f) - 1):
        support.add_triangle(f[0], f[k], f[k + 1])
net_tris = tris()

# ---------------------------------------------------------------------------
# Corks: one line dropped in zigzags on the eastern end, slumped on itself.
# ---------------------------------------------------------------------------

controls = []
for cx, reach, count, way in ((1.10, 0.52, 6, 1.0), (1.72, 0.40, 4, -1.0)):
    for i in range(count):
        x = cx + way * 0.128 * i
        side = 1.0 if i % 2 else -1.0
        slant = rng.uniform(-0.17, 0.17)
        for y in (-side, 0.0, side):
            controls.append((x + slant * y + way * 0.045 * side * y + rng.uniform(-0.02, 0.02), -0.10 + reach * y * rng.uniform(0.84, 1.10)))
cork_length = path_lengths(curved_path(controls, 600))[-1]
cork_total = min(90, int(cork_length / 0.1455))
cork_path = curved_path(controls, cork_total)
yellow_indices = set(rng.sample(range(cork_total), cork_total // 6))
placed = []
for i, p in enumerate(cork_path):
    ground = max(support.height(p.x + dx, p.y + dy) for dx, dy in ((0, 0), (0.03, 0), (-0.03, 0), (0, 0.03), (0, -0.03)))
    z = ground + 0.022
    for q in placed[:-2]:
        d2 = (q.x - p.x) ** 2 + (q.y - p.y) ** 2
        if d2 < 0.112 ** 2:
            z = max(z, q.z + sqrt(0.112 ** 2 - d2))
    if placed:
        z = max(z, placed[-1].z - 0.138)
    placed.append(Vector((p.x, p.y, z)))
for i in range(cork_total - 2, -1, -1):
    placed[i].z = max(placed[i].z, placed[i + 1].z - 0.138)
corks = []
for i, p in enumerate(placed):
    axis = (placed[min(i + 1, cork_total - 1)] - placed[max(i - 1, 0)]).normalized()
    corks.append(make_cork(p, axis, i))
tube([placed[0] + Vector((-0.12, 0.10, -0.10))] + placed + [placed[-1] + Vector((-0.10, 0.06, -0.12))], 0.013, 4, CORK, 'Cork line', 0.6)

# ---------------------------------------------------------------------------
# Lead line in slack turns and the dropped purse rings at the western foot.
# ---------------------------------------------------------------------------

def rest(x, y, r):
    return max(support.height(x + dx, y + dy) for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)))


gear = Support()
coil = []
for i in range(52):
    a = TAU * i / 15.0 + 0.6
    r = 0.33 + 0.030 * sin(a * 0.37 + 1.0) - 0.0011 * i
    x = max(-2.415, -2.08 + 0.03 * sin(0.9 * a) + r * cos(a))
    y = -0.42 + 0.04 * cos(0.7 * a) + 1.15 * r * sin(a)
    z = rest(x, y, 0.02) + 0.017 + 0.0009 * i
    for q in coil[:-6]:
        d2 = (q.x - x) ** 2 + (q.y - y) ** 2
        if d2 < 0.030 ** 2:
            z = max(z, q.z + sqrt(0.030 ** 2 - d2))
    coil.append(Vector((x, y, z)))
for sweep in range(3):
    for i in range(1, len(coil) - 1):
        coil[i].z = max(coil[i].z, 0.5 * (coil[i - 1].z + coil[i + 1].z))
tube(coil, 0.0165, 6, LEAD_ROPE, 'Lead line', 0.6)

for i in range(8):
    start = begin_shell()
    x = -2.20 + 0.135 * (i % 2) + rng.uniform(-0.02, 0.02)
    y = 0.14 + 0.066 * i + rng.uniform(-0.02, 0.02)
    tilt, yaw = rng.uniform(0.04, 0.22), rng.uniform(0.0, TAU)
    normal = Vector((sin(tilt) * cos(yaw), sin(tilt) * sin(yaw), cos(tilt)))
    east = normal.cross(Vector((0.0, 1.0, 0.02))).normalized()
    north = normal.cross(east).normalized()
    ring = []
    lift = 0.0
    for j in range(12):
        a = TAU * j / 12.0
        radial = (east * cos(a) + north * sin(a)).normalized()
        section = []
        for k in range(5):
            b = TAU * k / 5.0
            q = Vector((x, y, 0.0)) + radial * (0.058 + 0.0075 * cos(b)) + normal * (0.0075 * sin(b))
            q.x = max(-2.433, q.x)
            section.append((q, a, b))
        lift = max(lift, support.height(section[0][0].x, section[0][0].y) - min(q.z for q, a, b in section) - 0.004)
        ring.append(section)
    lift = min(lift, 0.02 + 0.006 * (i % 3))        # the netting under a ring gives way
    rows = [[point(q + Vector((0.0, 0.0, lift)), (cos(b), sin(b), 0.058 * a)) for q, a, b in section] for section in ring]
    for j in range(12):
        join_rows(rows[j], rows[(j + 1) % 12], BRONZE, 0.6)
    support.add_shell(end_shell(start, 'Purse ring %02d' % i))

# A pale hauling rope thrown over the heap; it follows every fold it crosses.
line = curved_path([(-1.35, -1.50), (-1.05, -1.05), (-1.12, -0.55), (-0.80, -0.10), (-0.30, 0.30), (-0.42, 0.85), (-0.10, 1.25), (0.02, 1.55)], 90)
line = [Vector((p.x, p.y, rest(p.x, p.y, 0.012) + 0.010)) for p in line]
for sweep in range(14):
    for i in range(1, len(line) - 1):
        line[i].z = max(line[i].z, 0.5 * (line[i - 1].z + line[i + 1].z) - 0.0015)
line = [Vector((p.x, p.y, max(p.z, rest(p.x, p.y, 0.03) + 0.010))) for p in line]
tube(line, 0.012, 5, LIGHT_ROPE, 'Pale hauling rope', 0.6)

world_verts = [(p.x, p.y, p.z + FLOOR) for p in verts]
assert tris() <= TRIANGLE_LIMIT

mesh = bpy.data.meshes.new('NetHeap')
mesh.from_pydata(world_verts, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = material_ids[i]
    polygon.use_smooth = True

fabric = mesh.attributes.new(name='NetFabric', type='FLOAT_VECTOR', domain='CORNER')
fabric_values = [look[0] for look in corner_looks] + [fabric_data[l.vertex_index] for l in mesh.loops][len(corner_looks):]
fabric.data.foreach_set('vector', [x for values in fabric_values for x in values])

relief = mesh.attributes.new(name='NetRelief', type='FLOAT_VECTOR', domain='CORNER')
relief_values = [look[1] for look in corner_looks] + [relief_data[l.vertex_index] for l in mesh.loops][len(corner_looks):]
relief.data.foreach_set('vector', [x for values in relief_values for x in values])

# Separate named scalar attributes also expose the measured roll coordinates
# for the asset pipeline without requiring a UV parameterisation.
along_attr = mesh.attributes.new(
    name='roll_length', type='FLOAT', domain='POINT'
)
along_attr.data.foreach_set('value', [v[0] for v in fabric_data])

across_attr = mesh.attributes.new(
    name='roll_width', type='FLOAT', domain='POINT'
)
across_attr.data.foreach_set('value', [v[1] for v in fabric_data])

batch_attr = mesh.attributes.new(
    name='roll_random', type='FLOAT', domain='POINT'
)
batch_attr.data.foreach_set('value', [v[2] for v in fabric_data])

detail = mesh.attributes.new(
    name='detail', type='FLOAT', domain='FACE'
)
detail.data.foreach_set('value', priorities)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

assert all(e.is_manifold for e in bm.edges), 'Open or non-manifold shell'

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

remaining = set(bm.faces)
verified_shells = 0

while remaining:
    first = remaining.pop()
    connected = [first]
    stack = [first]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in remaining:
                    remaining.remove(neighbour)
                    connected.append(neighbour)
                    stack.append(neighbour)

    origin = connected[0].verts[0].co.copy()
    volume6 = 0.0

    for f in connected:
        pts = [v.co - origin for v in f.verts]
        for k in range(1, len(pts) - 1):
            volume6 += pts[0].dot(pts[k].cross(pts[k + 1]))

    assert abs(volume6) > 1.0e-12, 'Zero-volume component'
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=connected)

    verified_shells += 1

assert verified_shells == len(shells)

for e in bm.edges:
    e.smooth = True

for f in bm.faces:
    f.smooth = True

bm.normal_update()

assert all(e.is_contiguous for e in bm.edges), 'Inconsistent face winding'

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == tris()
assert len(mesh.loop_triangles) <= TRIANGLE_LIMIT
assert len(mesh.uv_layers) == 0

for name in (
    'detail', 'NetFabric', 'NetRelief',
    'roll_length', 'roll_width', 'roll_random'
):
    assert mesh.attributes.get(name) is not None

assert mesh.attributes['detail'].domain == 'FACE'
assert mesh.attributes['detail'].data_type == 'FLOAT'

assert min(v.co.z for v in mesh.vertices) >= FLOOR - 0.00001
assert abs(min(v.co.z for v in mesh.vertices) - FLOOR) < 0.00001

final_dimensions = Vector((
    max(v.co.x for v in mesh.vertices) - min(v.co.x for v in mesh.vertices),
    max(v.co.y for v in mesh.vertices) - min(v.co.y for v in mesh.vertices),
    max(v.co.z for v in mesh.vertices) - min(v.co.z for v in mesh.vertices),
))

obj = bpy.data.objects.new('NetHeap', mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj['texture_resolution'] = 2048
obj['texture_sets'] = 1
obj['texture_coverage_target'] = 0.65
obj['triangles_before_hidden_face_removal'] = len(mesh.loop_triangles)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# The loose sheets become one thinned object that the bake leaves out.
bpy.ops.object.select_all(action='DESELECT')
for sheet in sheets:
    sheet.select_set(True)
net = bpy.context.view_layer.objects.active = sheets[0]
bpy.ops.object.join()
thin = net.modifiers.new('thin', 'DECIMATE')
thin.ratio = 0.30
bpy.ops.object.modifier_apply(modifier='thin')
net.data.transform(Matrix.Translation((0.0, 0.0, FLOOR)))
net.data.polygons.foreach_set('use_smooth', [True] * len(net.data.polygons))
net.name = net.data.name = 'Net'
net.hide_render = True
net.select_set(False)
bpy.context.scene.frame_set(1)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-3.44, -7.61, 1.2), (3.44, -2.01, 2.7), 1), ((-8.44, -1.61, 1.2), (-2.83, 1.61, 2.7), 1), ((-3.44, 2.01, 1.2), (3.44, 7.61, 2.7), 1), ((2.83, -1.61, 1.2), (8.44, 1.61, 2.7), 1), ((-4.44, -3.61, 6.5), (4.44, 3.61, 8), 0.7)]
