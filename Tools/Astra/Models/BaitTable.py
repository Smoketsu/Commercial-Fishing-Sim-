import bpy
import bmesh
import math
import random
from mathutils import Vector

# BaitTable
# Metres, Z up, working side facing negative Y.
# One mesh, closed components, object-space procedural materials.
# The original envelope, frame, working plane and hook channel are retained.

random.seed(724631)

PI = math.pi
TAU = 2.0 * PI

WIDTH = 0.890
DEPTH = 1.440
WORK_Z = 0.9025
APRON_Z = 0.8325
RIM_Z = 0.920
RAIL_X = 0.320
RAIL_Z = 0.970
RAIL_HALF_WIDTH = 0.0275
RAIL_HALF_LENGTH = 0.670
CHANNEL_X = 0.330
CHANNEL_WIDTH = 0.014
CHANNEL_LEFT = CHANNEL_X - CHANNEL_WIDTH * 0.5
CHANNEL_RIGHT = CHANNEL_X + CHANNEL_WIDTH * 0.5
CHANNEL_FLOOR = 0.960
OVERALL_Z = 0.988

materials = []


# ---------------------------------------------------------------------------
# Material utilities
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.index = len(materials)
        materials.append(self.mat)

        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.p = self.node("ShaderNodeTexCoord").outputs["Object"]
        self.x, self.y, self.z = self.split(self.p)

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        if label:
            n.label = label
        return n

    def plug(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        elif isinstance(value, (tuple, list, Vector)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        elif socket.type == 'RGBA':
            socket.default_value = (value, value, value, 1.0)
        elif socket.type == 'VECTOR':
            socket.default_value = (value, value, value)
        else:
            socket.default_value = value

    def op(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.plug(a, n.inputs[0])
        if b is not None:
            self.plug(b, n.inputs[1])
        if c is not None:
            self.plug(c, n.inputs[2])
        return n.outputs[0]

    def add(self, *values):
        result = values[0]
        for v in values[1:]:
            result = self.op('ADD', result, v)
        return result

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, *values):
        result = values[0]
        for v in values[1:]:
            result = self.op('MULTIPLY', result, v)
        return result

    def mad(self, a, b, c):
        return self.op('MULTIPLY_ADD', a, b, c)

    def div(self, a, b):
        return self.op('DIVIDE', a, b)

    def maximum(self, *values):
        result = values[0]
        for v in values[1:]:
            result = self.op('MAXIMUM', result, v)
        return result

    def minimum(self, *values):
        result = values[0]
        for v in values[1:]:
            result = self.op('MINIMUM', result, v)
        return result

    def absolute(self, value):
        return self.op('ABSOLUTE', value)

    def inv(self, value):
        return self.sub(1.0, value)

    def clamp(self, value, low=0.0, high=1.0):
        return self.minimum(high, self.maximum(low, value))

    def remap(self, value, a, b, lo=0.0, hi=1.0):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'LINEAR'
        n.clamp = True
        self.plug(value, n.inputs[0])
        self.plug(a, n.inputs[1])
        self.plug(b, n.inputs[2])
        self.plug(lo, n.inputs[3])
        self.plug(hi, n.inputs[4])
        return n.outputs[0]

    def mix(self, factor, a, b):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.plug(factor, n.inputs[0])
        self.plug(a, n.inputs[6])
        self.plug(b, n.inputs[7])
        return n.outputs[2]

    def vec(self, operation, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.plug(a, n.inputs[0])
        if b is not None:
            self.plug(b, n.inputs[1])
        if operation in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
            return n.outputs['Value']
        return n.outputs['Vector']

    def scale(self, p, factors):
        return self.vec('MULTIPLY', p, factors)

    def shift(self, p, offset):
        return self.vec('ADD', p, offset)

    def rotate(self, p, angle):
        n = self.node("ShaderNodeVectorRotate")
        n.rotation_type = 'Z_AXIS'
        self.plug(p, n.inputs['Vector'])
        n.inputs['Angle'].default_value = angle
        return n.outputs['Vector']

    def split(self, p):
        n = self.node("ShaderNodeSeparateXYZ")
        self.plug(p, n.inputs[0])
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def noise(self, scale, detail=4.0, rough=0.62, distortion=0.0,
              p=None, offset=None):
        p = self.p if p is None else p
        if offset is not None:
            p = self.shift(p, offset)
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.plug(p, n.inputs['Vector'])
        self.plug(scale, n.inputs['Scale'])
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def directional(self, factors, angle=0.0, detail=3.0,
                    rough=0.60, distortion=0.0, offset=None):
        p = self.rotate(self.p, angle) if angle else self.p
        p = self.scale(p, factors)
        return self.noise(1.0, detail, rough, distortion, p, offset)

    def white(self, value):
        n = self.node("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = '1D'
        self.plug(value, n.inputs['W'])
        return self.split(n.outputs['Color'])

    def cells(self, p, scale):
        n = self.node("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = '2D'
        n.feature = 'F1'
        n.distance = 'EUCLIDEAN'
        self.plug(p, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = 1.0
        return n.outputs['Distance'], n.outputs['Color']

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs['Fac']

    def ellipse(self, cx, cy, rx, ry, angle=0.0):
        p = self.shift(self.p, (-cx, -cy, 0.0))
        if angle:
            p = self.rotate(p, angle)
        return self.vec('LENGTH',
                        self.scale(p, (1.0 / rx, 1.0 / ry, 0.0)))

    def bump(self, height, strength, distance, normal=None):
        n = self.node("ShaderNodeBump")
        self.plug(height, n.inputs['Height'])
        self.plug(strength, n.inputs['Strength'])
        self.plug(distance, n.inputs['Distance'])
        if normal is not None:
            self.plug(normal, n.inputs['Normal'])
        return n.outputs['Normal']

    def finish(self, color, metal, rough, normal=None,
               preview=(0.2, 0.2, 0.2)):
        self.plug(color, self.bsdf.inputs['Base Color'])
        self.plug(metal, self.bsdf.inputs['Metallic'])
        self.plug(rough, self.bsdf.inputs['Roughness'])
        if normal is not None:
            self.plug(normal, self.bsdf.inputs['Normal'])
        self.links.new(self.bsdf.outputs['BSDF'],
                       self.output.inputs['Surface'])
        self.mat.diffuse_color = (*preview, 1.0)

        dependencies = {n.as_pointer(): [] for n in self.nodes}
        for link in self.links:
            dependencies[link.to_node.as_pointer()].append(link.from_node)

        memo = {}

        def depth(n):
            key = n.as_pointer()
            if key not in memo:
                incoming = dependencies[key]
                memo[key] = (1 + max(depth(q) for q in incoming)
                             if incoming else 0)
            return memo[key]

        rows = {}
        for n in self.nodes:
            d = depth(n)
            row = rows.get(d, 0)
            n.location = (d * 220.0, -row * 255.0)
            rows[d] = row + 1

        return self.index


# ---------------------------------------------------------------------------
# Cutting surface
# ---------------------------------------------------------------------------

def scratch_family(s, cx, cy, angle, length, breadth, pitch, width, seed):
    width = max(width * 2.0, 0.0021)  # Wider than a texture pixel (1.3 mm), or the cut breaks into dashes.
    p = s.rotate(s.shift(s.p, (-cx, -cy, 0.0)), -angle)
    u, v, unused = s.split(p)

    row_coord = s.mul(v, 1.0 / pitch)
    row = s.op('FLOOR', row_coord)
    r0, r1, r2 = s.white(s.add(row, seed))

    transverse = s.sub(s.op('FRACT', row_coord),
                       s.mad(r0, 0.66, 0.17))
    transverse = s.mul(transverse, pitch)

    longitudinal = s.sub(u, s.mad(r1, length * 0.79,
                                  -length * 0.395))
    extent = s.mad(r2, length * 0.46, length * 0.075)
    longitudinal = s.div(s.absolute(longitudinal), extent)

    taper = s.remap(longitudinal, 1.0, 0.74)
    patch = s.remap(s.absolute(v), breadth, breadth * 0.44)
    selection = s.remap(r1, 0.23, 0.34)
    mask = s.mul(taper, patch, selection)

    cut_width = s.mul(width, s.mad(r2, 0.52, 0.74))
    distance = s.div(transverse, cut_width)
    core = s.remap(s.absolute(distance), 1.0, 0.12)
    glint = s.remap(s.absolute(s.sub(distance, 1.12)), 0.91, 0.08)

    return (s.mul(core, mask),
            s.mul(glint, mask, s.mad(r0, 0.62, 0.38)))


def individual_score(s, ax, ay, bx, by, width):
    width = max(width * 2.0, 0.0021)
    dx = bx - ax
    dy = by - ay
    length = math.sqrt(dx * dx + dy * dy)
    dx /= length
    dy /= length

    p = s.shift(s.p, (-ax, -ay, 0.0))
    u = s.vec('DOT_PRODUCT', p, (dx, dy, 0.0))
    v = s.vec('DOT_PRODUCT', p, (-dy, dx, 0.0))

    ends = s.minimum(u, s.sub(length, u))
    taper = s.remap(ends, 0.0, length * 0.115)
    core = s.remap(s.absolute(v), width, width * 0.08)
    rim = s.remap(s.absolute(s.sub(v, width * 1.10)),
                  width * 0.85, width * 0.07)
    return s.mul(taper, core), s.mul(taper, rim)


s = Surface("BaitTable | scored and stained 316 working steel")
x, y, z = s.x, s.y, s.z

macro = s.noise(3.8, 4.5, 0.65, 0.17, offset=(2.76, 8.33, 1.4))
cloud = s.noise(12.4, 4.2, 0.65, 0.24, offset=(-4.7, 1.8, 3.2))
fine = s.noise(327.0, 2.4, 0.59)

grain_a = s.directional((1120.0, 12.0, 34.0), detail=2.0, rough=0.53)
grain_b = s.directional((510.0, 22.0, 23.0), 0.013, 2.4, 0.54)
grain_c = s.directional((218.0, 8.7, 19.0), -0.008, 2.2, 0.56)

grain = s.add(s.mul(grain_a, 0.44), s.mul(grain_b, 0.35),
              s.mul(grain_c, 0.21))

steel = s.mix(s.remap(macro, 0.22, 0.78),
              (0.286, 0.315, 0.326),
              (0.428, 0.452, 0.450))
steel = s.mix(s.mul(s.remap(grain, 0.29, 0.71), 0.25),
              steel, (0.593, 0.618, 0.604))

rub_a = s.ellipse(-0.112, -0.242, 0.292, 0.325, -0.35)
rub_b = s.ellipse(0.041, 0.184, 0.194, 0.299, 0.38)
rub_c = s.ellipse(-0.207, 0.165, 0.175, 0.105, -0.57)
rub_distance = s.minimum(rub_a, rub_b, rub_c)
rub_distance = s.add(rub_distance, s.mul(s.sub(cloud, 0.5), 1.05))
rub = s.remap(rub_distance, 1.19, 0.37)

steel = s.mix(s.mul(rub, 0.42), steel, (0.355, 0.365, 0.352))

# Different cutting actions leave distinct crossed groups.
# The larger scores retain a readable edge after texture filtering.
dark_cuts = 0.0
bright_cuts = 0.0

for params in [
    (-0.143, -0.284, 0.23, 0.285, 0.146, 0.0127, 0.00089, 73.3),
    (0.011, -0.205, -0.63, 0.245, 0.114, 0.0107, 0.00074, 122.7),
    (-0.217, 0.041, 1.12, 0.195, 0.107, 0.0105, 0.00065, 41.6),
    (0.065, 0.263, -0.29, 0.235, 0.130, 0.0154, 0.00082, 9.4),
    (-0.083, 0.360, 0.77, 0.182, 0.084, 0.0135, 0.00067, 184.8),
    (0.141, -0.061, 1.48, 0.156, 0.069, 0.0098, 0.00063, 32.7),
    (-0.269, -0.383, -0.93, 0.130, 0.066, 0.0092, 0.00076, 296.1),
    (-0.035, -0.080, 0.07, 0.226, 0.078, 0.0127, 0.00061, 64.2),
    (-0.194, -0.119, 0.54, 0.129, 0.055, 0.0074, 0.00047, 347.6),
]:
    a, b = scratch_family(s, *params)
    dark_cuts = s.maximum(dark_cuts, a)
    bright_cuts = s.maximum(bright_cuts, b)

for params in [
    (-0.346, -0.237, -0.017, -0.121, 0.00115),
    (-0.278, 0.124, 0.112, -0.165, 0.00096),
    (-0.065, -0.481, 0.161, -0.234, 0.00102),
    (-0.122, -0.382, -0.044, -0.062, 0.00082),
    (0.023, 0.066, 0.231, 0.209, 0.00089),
    (-0.154, 0.285, 0.074, 0.406, 0.00108),
    (-0.356, 0.434, -0.224, 0.332, 0.00084),
    (0.144, -0.343, 0.236, -0.362, 0.00087),
    (-0.236, -0.039, -0.073, 0.202, 0.00091),
    (0.055, 0.348, 0.181, 0.297, 0.00082),
    (-0.302, -0.308, -0.148, -0.369, 0.00087),
    (-0.241, 0.208, -0.103, 0.126, 0.00077),
    (-0.058, -0.171, 0.168, -0.098, 0.00103),
]:
    a, b = individual_score(s, *params)
    dark_cuts = s.maximum(dark_cuts, a)
    bright_cuts = s.maximum(bright_cuts, b)

steel = s.mix(s.mul(dark_cuts, 0.26), steel, (0.043, 0.057, 0.061))
steel = s.mix(s.mul(bright_cuts, 0.16), steel, (0.815, 0.842, 0.810))

# Sparse shallow impacts with a bright compressed lip.
dent_p = s.scale(s.rotate(s.p, 0.35), (1.0, 1.24, 1.0))
dent_dist, dent_id = s.cells(dent_p, 13.5)
dent_random, dent_size, dent_depth = s.split(dent_id)
dent_gate = s.remap(dent_random, 0.904, 0.947)
dent_radius = s.mad(dent_size, 0.069, 0.038)
dent_d = s.div(dent_dist, dent_radius)
dent = s.mul(dent_gate, s.remap(dent_d, 1.0, 0.07),
             s.mad(dent_depth, 0.50, 0.50))
dent_lip = s.mul(dent_gate,
                 s.remap(s.absolute(s.sub(dent_d, 0.92)), 0.31, 0.04))
steel = s.mix(s.mul(dent, 0.54), steel, (0.136, 0.155, 0.157))
steel = s.mix(s.mul(dent_lip, 0.43), steel, (0.652, 0.667, 0.634))

# ---------------------------------------------------------------------------
# Bait residue
# ---------------------------------------------------------------------------

bait_coarse = s.noise(19.8, 5.2, 0.71, 0.78,
                      offset=(8.1, -3.5, 2.3))
bait_fleck = s.noise(87.0, 4.3, 0.72, 0.42,
                     offset=(-2.4, 1.2, 6.5))
bait_micro = s.noise(293.0, 3.0, 0.68, 0.22,
                     offset=(4.3, -2.1, 3.9))

absx = s.absolute(x)
absy = s.absolute(y)

edge_x = s.remap(absx, 0.367, 0.423)
edge_y = s.remap(absy, 0.626, 0.698)
edge_mask = s.maximum(edge_x, edge_y)

corner = s.mul(s.remap(absx, 0.302, 0.417),
               s.remap(absy, 0.520, 0.688))

rail_d = s.absolute(s.sub(x, RAIL_X))
rail_end = s.remap(absy, 0.698, 0.648)
rail_bank = s.mul(s.remap(rail_d, 0.107, 0.026), rail_end)
rail_seam = s.mul(s.remap(rail_d, 0.051, 0.027), rail_end)

# Deposits collect in particular sheltered lengths of the rail.
bank_variation = s.directional((36.0, 5.1, 19.0),
                               detail=4.3, rough=0.69,
                               distortion=0.54,
                               offset=(7.3, -1.6, 4.2))

rail_bank = s.mul(rail_bank,
                  s.remap(bank_variation, 0.32, 0.66, 0.24, 1.0))

collection = s.maximum(s.mul(rail_bank, 0.93),
                       s.mul(corner, 0.97),
                       s.mul(edge_mask, 0.39))

# Wiped streaks have fragmented, directional outlines.
wipe = s.directional((8.7, 78.0, 15.0), -0.42, 3.8, 0.68, 0.44)
wipe_fine = s.directional((18.0, 211.0, 21.0), -0.42, 3.0, 0.64, 0.19)
wipe_gate = s.remap(s.noise(6.8, 4.3, 0.69, 0.71,
                            offset=(23.8, 15.1, -4.6)), 0.43, 0.65)

wipe_mask = s.mul(wipe_gate, s.remap(wipe, 0.45, 0.66),
                  s.remap(wipe_fine, 0.25, 0.69, 0.34, 1.0))

drip_noise = s.directional((114.0, 12.5, 18.0), 0.065, 4.1, 0.70, 0.36)
drips = s.mul(s.remap(drip_noise, 0.50, 0.68),
              s.remap(bait_coarse, 0.33, 0.60),
              s.maximum(rail_bank, s.mul(edge_mask, 0.77)))

# Unevenly merged patches guide the drying juice.
# Several frequencies erode each outline before the film is evaluated.
deposit_distances = []

for params in [
    (-0.328, -0.493, 0.076, 0.035, 0.28),
    (-0.265, -0.471, 0.066, 0.021, -0.46),
    (-0.304, -0.448, 0.039, 0.020, 0.92),
    (0.226, 0.295, 0.044, 0.111, -0.19),
    (0.261, 0.391, 0.032, 0.066, 0.41),
    (0.251, 0.226, 0.025, 0.057, -0.37),
    (0.235, -0.377, 0.046, 0.091, 0.21),
    (0.274, -0.455, 0.021, 0.054, -0.26),
    (0.356, -0.599, 0.043, 0.069, -0.15),
    (-0.375, 0.615, 0.051, 0.073, 0.25),
    (-0.317, 0.644, 0.084, 0.026, -0.20),
    (-0.127, 0.155, 0.102, 0.020, -0.64),
    (-0.057, 0.196, 0.051, 0.015, -0.52),
    (0.075, -0.390, 0.074, 0.018, 0.68),
    (0.157, 0.496, 0.041, 0.029, 0.42),
]:
    deposit_distances.append(s.ellipse(*params))

deposit_d = s.minimum(*deposit_distances)

ragged = s.add(s.mul(s.sub(bait_coarse, 0.5), 1.68),
               s.mul(s.sub(bait_fleck, 0.5), 0.91),
               s.mul(s.sub(bait_micro, 0.5), 0.34),
               s.mul(s.sub(wipe, 0.5), 0.52))

deposit_d = s.add(deposit_d, ragged)

deposit = s.remap(deposit_d, 1.24, 0.48)
deposit = s.mul(deposit,
                s.remap(bait_coarse, 0.24, 0.67, 0.42, 1.0),
                s.remap(bait_fleck, 0.22, 0.66, 0.47, 1.0))

tide = s.remap(s.absolute(s.sub(deposit_d, 0.88)), 0.19, 0.015)
tide = s.mul(tide,
             s.remap(bait_micro, 0.30, 0.66),
             s.remap(bait_fleck, 0.31, 0.61))

bank_field = s.add(s.mul(bait_coarse, 0.48),
                   s.mul(bait_fleck, 0.28),
                   s.mul(bank_variation, 0.24))

bank_film = s.mul(collection, s.remap(bank_field, 0.35, 0.62))
seam_dirt = s.mul(rail_seam,
                  s.remap(bank_field, 0.29, 0.59, 0.30, 1.0))

film = s.add(s.mul(deposit, 0.72),
             s.mul(tide, 0.21),
             s.mul(bank_film, 0.60),
             s.mul(seam_dirt, 0.37),
             s.mul(drips, 0.29),
             s.mul(wipe_mask, 0.23))

# Isolated droplets survive outside the main streaks.
speck_d, speck_id = s.cells(s.shift(s.p, (3.817, 1.417, 0.0)), 57.0)
speck_pick, speck_size, speck_dark = s.split(speck_id)
speck_radius = s.mad(speck_size, 0.118, 0.046)
speck = s.remap(s.div(speck_d, speck_radius), 1.10, 0.50)

splash_zone = s.maximum(s.remap(deposit_d, 1.95, 0.75),
                        collection, s.mul(wipe_gate, 0.59))

speck = s.mul(speck, s.remap(speck_pick, 0.66, 0.80),
              splash_zone, s.mad(speck_dark, 0.48, 0.52))

tiny_d, tiny_id = s.cells(s.shift(s.p, (-8.27, 3.87, 0.0)), 123.0)
tiny_pick, tiny_size, unused = s.split(tiny_id)
tiny = s.remap(tiny_d, 0.132, 0.036)
tiny = s.mul(tiny, s.remap(tiny_pick, 0.82, 0.94), splash_zone)

film = s.maximum(film, s.mul(speck, 0.89), s.mul(tiny, 0.64))
film = s.minimum(film, 0.88)

bait_color = s.mix(s.remap(bait_fleck, 0.25, 0.73),
                   (0.047, 0.019, 0.010),
                   (0.264, 0.125, 0.056))
bait_color = s.mix(s.mul(collection, 0.57), bait_color,
                   (0.059, 0.022, 0.010))

steel = s.mix(film, steel, bait_color)

# Salt blooms follow seams and alternate with darker residue.
salt_field = s.add(s.mul(cloud, 0.27),
                   s.mul(bait_fleck, 0.43),
                   s.mul(bait_micro, 0.30))
salt = s.mul(s.remap(salt_field, 0.521, 0.663),
             s.maximum(edge_mask, rail_bank))
salt = s.mul(salt, s.remap(bait_coarse, 0.25, 0.65, 0.33, 1.0))
steel = s.mix(s.mul(salt, 0.65), steel, (0.634, 0.655, 0.591))

# Restrained wetness prevents the working face washing out in reflections.
wet = s.noise(7.6, 4.0, 0.65, 0.46,
              offset=(-8.0, 2.3, 11.2))
wet = s.remap(s.add(wet, s.mul(cloud, 0.15)), 0.49, 0.69)

rough = s.add(0.298, s.mul(grain, 0.128),
              s.mul(rub, 0.114), s.mul(film, 0.232),
              s.mul(salt, 0.172), s.mul(dark_cuts, 0.148),
              s.mul(dent, 0.071))
rough = s.sub(rough, s.mul(wet, 0.119))
rough = s.sub(rough, s.mul(bright_cuts, 0.098))
rough = s.clamp(rough, 0.198, 0.84)

metal = s.sub(0.939, s.mul(s.maximum(film, salt), 0.92))

normal = s.bump(grain, 0.22, 0.000066)
normal = s.bump(fine, 0.12, 0.000029, normal)
knife_height = s.sub(s.mul(bright_cuts, 0.29), dark_cuts)
normal = s.bump(knife_height, 0.13, 0.000247, normal)
dent_height = s.sub(s.mul(dent_lip, 0.17), dent)
normal = s.bump(dent_height, 0.56, 0.00083, normal)
normal = s.bump(s.add(film, s.mul(salt, 0.71)), 0.29, 0.000124, normal)

M_WORK = s.finish(steel, metal, rough, normal, (0.40, 0.43, 0.43))


# ---------------------------------------------------------------------------
# Folded stainless, underside and bright hardware
# ---------------------------------------------------------------------------

def stainless_material(name, dark=False, polished=False):
    s = Surface(name)
    broad = s.noise(5.1, 4.0, 0.65, 0.26,
                    offset=(2.8, 1.7, -3.3))
    spots = s.noise(42.0, 4.3, 0.68, 0.38)
    grain = s.directional((102.0, 105.0, 680.0), detail=3.0, rough=0.61)
    runs = s.directional((74.0, 70.0, 5.8), detail=3.2,
                         rough=0.63, distortion=0.2)
    wet = s.remap(broad, 0.43, 0.66)

    if dark:
        low = (0.104, 0.128, 0.133)
        high = (0.242, 0.273, 0.276)
        base_rough = 0.46
    elif polished:
        low = (0.275, 0.308, 0.310)
        high = (0.542, 0.565, 0.548)
        base_rough = 0.267
    else:
        low = (0.218, 0.249, 0.258)
        high = (0.420, 0.449, 0.451)
        base_rough = 0.353

    steel = s.mix(s.remap(broad, 0.20, 0.78), low, high)
    steel = s.mix(s.mul(grain, 0.16), steel, high)

    runoff = s.mul(s.remap(runs, 0.49, 0.68),
                   s.remap(spots, 0.34, 0.59))
    steel = s.mix(s.mul(runoff, 0.43), steel, (0.143, 0.139, 0.107))

    salt = s.remap(s.add(s.mul(spots, 0.64), s.mul(runs, 0.36)),
                   0.566, 0.714)
    steel = s.mix(s.mul(salt, 0.52), steel, (0.625, 0.638, 0.575))

    rough = s.add(base_rough, s.mul(grain, 0.123), s.mul(salt, 0.24))
    rough = s.sub(rough, s.mul(wet, 0.123))
    metal = s.sub(0.935, s.mul(salt, 0.62))

    normal = s.bump(grain, 0.21, 0.000052)
    normal = s.bump(spots, 0.12, 0.000046, normal)
    return s.finish(steel, metal, rough, normal, high)


M_APRON = stainless_material("BaitTable | folded marine stainless")
M_UNDER = stainless_material("BaitTable | sheltered underside", dark=True)
M_BRIGHT = stainless_material("BaitTable | burnished fasteners", polished=True)

s = Surface("BaitTable | galvanised anchors and nuts")

zinc = s.noise(71.0, 3.5, 0.72, 0.12)
crystal = s.noise(235.0, 2.5, 0.71)
weather = s.noise(12.0, 5.0, 0.67, 0.33,
                  offset=(3.7, 10.2, 0.1))
low = s.remap(s.z, 0.12, 0.014)
oxide = s.remap(s.add(s.mul(zinc, 0.50),
                      s.mul(weather, 0.50)), 0.515, 0.656)
oxide = s.mul(oxide, s.mad(low, 0.75, 0.25))

zinc_color = s.mix(s.remap(zinc, 0.27, 0.72),
                   (0.161, 0.186, 0.193),
                   (0.411, 0.434, 0.425))
zinc_color = s.mix(s.mul(crystal, 0.19), zinc_color,
                   (0.534, 0.549, 0.536))
rust_color = s.mix(crystal, (0.048, 0.022, 0.011),
                   (0.300, 0.095, 0.027))
zinc_color = s.mix(oxide, zinc_color, rust_color)
zinc_rough = s.add(0.267, s.mul(crystal, 0.22), s.mul(oxide, 0.24))
zinc_metal = s.sub(0.86, s.mul(oxide, 0.78))
zn = s.bump(crystal, 0.28, 0.000068)
zn = s.bump(oxide, 0.30, 0.00013, zn)
M_ZINC = s.finish(zinc_color, zinc_metal, zinc_rough, zn,
                  (0.30, 0.33, 0.33))


# ---------------------------------------------------------------------------
# Atlantic blue enamel
# ---------------------------------------------------------------------------

s = Surface("BaitTable | weathered Atlantic blue enamel")
x, y, z = s.x, s.y, s.z

edge = s.attribute("EdgeExposure")
weld = s.attribute("WeldExposure")

large = s.noise(3.35, 4.4, 0.69, 0.32,
                offset=(-3.2, 6.4, 1.75))
middle = s.noise(17.5, 5.1, 0.71, 0.55,
                 offset=(1.32, -5.72, 2.41))
small = s.noise(79.0, 4.0, 0.68, 0.32,
                offset=(8.26, 2.17, -4.81))
micro = s.noise(419.0, 2.3, 0.60)

drips = s.directional((83.0, 78.0, 6.7), detail=4.5,
                      rough=0.68, distortion=0.15)
thin_runs = s.directional((181.0, 167.0, 9.0), detail=3.2,
                          rough=0.68, distortion=0.24)

floor = s.remap(z, 0.137, 0.006)
foot_band = s.remap(z, 0.059, 0.016)

side = s.remap(x, -0.15, 0.15)
back = s.remap(y, -0.33, 0.33)

# The four legs receive independent contact heights and intensities.
knee_center = s.add(0.418, s.mul(side, 0.099), s.mul(back, 0.066),
                    s.mul(s.sub(large, 0.5), 0.124))

knee = s.remap(s.absolute(s.sub(z, knee_center)), 0.139, 0.024)
knee = s.mul(knee, s.remap(large, 0.28, 0.62, 0.44, 1.0))

inner_face = s.remap(s.absolute(x), 0.379, 0.342)
tub_center = s.add(0.193, s.mul(back, 0.090),
                   s.mul(s.sub(middle, 0.5), 0.094))
tub_band = s.remap(s.absolute(s.sub(z, tub_center)), 0.105, 0.018)
tub_band = s.mul(tub_band, inner_face)

tub_scrapes = s.directional((33.0, 8.5, 121.0), detail=3.4,
                            rough=0.67, distortion=0.26)
tub_band = s.mul(tub_band, s.remap(tub_scrapes, 0.27, 0.64, 0.37, 1.0))

upper_corner = s.mul(s.remap(z, 0.661, 0.785),
                     s.remap(s.absolute(y), 0.508, 0.639))

patch = s.directional((22.0, 16.0, 7.2), detail=4.3,
                      rough=0.72, distortion=0.46,
                      offset=(4.61, 11.24, -7.56))
breakup = s.remap(patch, 0.39, 0.635)

contact = s.maximum(knee, s.mul(tub_band, 1.19),
                    s.mul(floor, 0.98),
                    s.mul(upper_corner, 0.70),
                    s.mul(weld, 0.71))

edge_contact = s.mul(edge, contact, s.mad(breakup, 0.84, 0.16))

# A small number of broad abrasions reach onto the painted flats.
abrasion_noise = s.directional((34.0, 31.0, 61.0), detail=4.7,
                               rough=0.72, distortion=0.59)
abrasion = s.mul(s.maximum(knee, tub_band),
                 s.remap(abrasion_noise, 0.455, 0.675),
                 s.remap(patch, 0.33, 0.63))

damage = s.add(s.mul(large, 0.21), s.mul(middle, 0.35),
               s.mul(small, 0.31), s.mul(micro, 0.13),
               s.mul(edge_contact, 0.390),
               s.mul(tub_band, 0.162),
               s.mul(foot_band, 0.115),
               s.mul(weld, 0.082),
               s.mul(abrasion, 0.228))

exposed = s.remap(damage, 0.694, 0.743)
undercoat = s.remap(damage, 0.650, 0.715)
edge_polish = s.mul(edge_contact, s.remap(middle, 0.31, 0.65))

blue = s.mix(s.remap(large, 0.25, 0.75),
             (0.009, 0.047, 0.094),
             (0.020, 0.126, 0.220))
blue = s.mix(s.mul(middle, 0.19), blue, (0.031, 0.127, 0.189))
blue = s.mix(s.mul(edge_polish, 0.32), blue, (0.072, 0.168, 0.218))
blue = s.mix(undercoat, blue, (0.095, 0.137, 0.142))

bare = s.mix(s.remap(small, 0.28, 0.70),
             (0.152, 0.187, 0.189),
             (0.468, 0.497, 0.482))
bare = s.mix(s.mul(micro, 0.13), bare, (0.563, 0.584, 0.554))
blue = s.mix(exposed, blue, bare)

# Corrosion descending from the gusset welds.
below_gusset = s.mul(s.remap(z, 0.444, 0.685),
                     s.remap(z, 0.811, 0.718),
                     s.remap(s.absolute(y), 0.541, 0.637),
                     s.remap(s.absolute(x), 0.295, 0.342))

rust_tracks = s.mul(s.remap(drips, 0.456, 0.626),
                    s.remap(thin_runs, 0.341, 0.590),
                    below_gusset,
                    s.remap(large, 0.23, 0.62, 0.37, 1.0))

rust_field = s.add(s.mul(middle, 0.37), s.mul(small, 0.29),
                   s.mul(large, 0.34), s.mul(floor, 0.149),
                   s.mul(weld, 0.207))

rust_gate = s.maximum(exposed, s.mul(weld, 0.89))
rust = s.mul(rust_gate, s.remap(rust_field, 0.558, 0.716))
rust = s.maximum(rust, s.mul(rust_tracks, 0.85))

orange = s.mix(s.remap(small, 0.29, 0.78),
               (0.045, 0.016, 0.007),
               (0.315, 0.083, 0.017))
orange = s.mix(s.mul(micro, 0.22), orange, (0.189, 0.056, 0.017))
blue = s.mix(rust, blue, orange)

runoff = s.mul(s.remap(drips, 0.51, 0.695),
               s.remap(large, 0.31, 0.62),
               s.add(0.13, s.mul(floor, 0.52),
                     s.mul(below_gusset, 0.57)))
blue = s.mix(runoff, blue, (0.093, 0.053, 0.026))

salt_field = s.add(s.mul(drips, 0.39), s.mul(small, 0.35),
                   s.mul(thin_runs, 0.26))
salt = s.mul(s.remap(salt_field, 0.546, 0.681),
             s.remap(large, 0.29, 0.65),
             s.mad(small, 0.55, 0.45))
blue = s.mix(s.mul(salt, 0.55), blue, (0.456, 0.494, 0.457))

wet = s.remap(s.add(large, s.mul(middle, 0.23)), 0.475, 0.726)
rough = s.add(0.365, s.mul(small, 0.154),
              s.mul(rust, 0.294), s.mul(salt, 0.187))
rough = s.clamp(s.sub(rough, s.mul(wet, 0.166)), 0.205, 0.86)

metal = s.mul(s.mad(exposed, 0.849, 0.018),
              s.inv(s.mul(rust, 0.938)),
              s.inv(s.mul(salt, 0.78)))

normal = s.bump(micro, 0.18, 0.000053)
normal = s.bump(s.inv(exposed), 0.45, 0.000184, normal)
normal = s.bump(s.mul(rust, small), 0.42, 0.000238, normal)
normal = s.bump(salt, 0.19, 0.000088, normal)

M_BLUE = s.finish(blue, metal, rough, normal, (0.019, 0.103, 0.188))


# ---------------------------------------------------------------------------
# Weld fillets
# ---------------------------------------------------------------------------

s = Surface("BaitTable | oxidised weld fillets")
wide = s.noise(18.0, 4.0, 0.68, 0.49)
pits = s.noise(126.0, 3.7, 0.72, 0.26)
fine = s.noise(540.0, 2.3, 0.65)
floor = s.remap(s.z, 0.149, 0.014)

rust = s.add(s.mul(wide, 0.55), s.mul(pits, 0.45), s.mul(floor, 0.132))
rust = s.remap(rust, 0.445, 0.665)
seam = s.mix(wide, (0.035, 0.078, 0.102), (0.227, 0.270, 0.269))
oxide = s.mix(pits, (0.055, 0.019, 0.008), (0.265, 0.073, 0.015))
seam = s.mix(rust, seam, oxide)
rough = s.mad(rust, 0.352, 0.339)
metal = s.sub(0.725, s.mul(rust, 0.663))
normal = s.bump(pits, 0.45, 0.00031)
normal = s.bump(fine, 0.20, 0.000064, normal)
M_WELD = s.finish(seam, metal, rough, normal, (0.155, 0.092, 0.050))


# ---------------------------------------------------------------------------
# Moulded marine rubber
# ---------------------------------------------------------------------------

s = Surface("BaitTable | aged black marine rubber")
x, y, z = s.x, s.y, s.z

broad = s.noise(7.5, 4.0, 0.69, 0.32,
                offset=(0.75, -2.11, 6.14))
grain = s.noise(222.0, 3.4, 0.63, 0.12)
pores = s.noise(680.0, 2.1, 0.61)
streak = s.directional((240.0, 11.0, 115.0), detail=3.0, rough=0.65)
top = s.remap(z, 0.953, 0.970)
base = s.remap(z, 0.939, 0.911)

rubber = s.mix(s.remap(broad, 0.27, 0.75),
               (0.005, 0.008, 0.009),
               (0.024, 0.031, 0.032))
rubber = s.mix(s.mul(streak, top, 0.32),
               rubber, (0.054, 0.060, 0.057))

residue = s.mul(s.remap(s.add(s.mul(grain, 0.50),
                              s.mul(broad, 0.50)), 0.532, 0.681),
                s.mad(base, 0.83, 0.17))
rubber = s.mix(s.mul(residue, 0.55), rubber, (0.224, 0.201, 0.151))

channel = s.mul(s.remap(s.absolute(s.sub(x, CHANNEL_X)),
                        0.0072, 0.0068),
                s.remap(z, 0.961, CHANNEL_FLOOR))
rubber = s.mix(s.mul(channel, 0.72), rubber, (0.003, 0.005, 0.005))

rough = s.mad(grain, 0.174, 0.439)
rough = s.sub(rough, s.mul(s.remap(broad, 0.40, 0.67), 0.203))
rough = s.sub(rough, s.mul(top, 0.058))
rough = s.sub(rough, s.mul(channel, 0.052))
normal = s.bump(grain, 0.24, 0.000073)
normal = s.bump(pores, 0.16, 0.000028, normal)

M_RUBBER = s.finish(rubber, 0.0, rough, normal, (0.018, 0.026, 0.027))


# ---------------------------------------------------------------------------
# Brass channel liners
# ---------------------------------------------------------------------------

s = Surface("BaitTable | scored and tarnished brass liners")
x, y, z = s.x, s.y, s.z

patina = s.noise(12.6, 5.0, 0.72, 0.55,
                 offset=(-4.34, 1.81, 7.49))
speck = s.noise(163.0, 4.3, 0.67, 0.28)
grain = s.directional((940.0, 25.0, 360.0), detail=2.8, rough=0.57)
wear = s.directional((112.0, 6.3, 112.0), detail=4.0,
                     rough=0.66, distortion=0.32)
score = s.directional((1040.0, 16.0, 290.0), 0.008, 2.1, 0.55)
score = s.mul(s.remap(score, 0.568, 0.694),
              s.remap(wear, 0.27, 0.63))

channel_depth = s.remap(z, 0.969, 0.960)
channel_edge = s.remap(s.absolute(s.sub(x, CHANNEL_X)), 0.0125, 0.007)

brass = s.mix(s.remap(patina, 0.19, 0.79),
              (0.218, 0.107, 0.029),
              (0.610, 0.388, 0.126))
brass = s.mix(s.mul(grain, 0.18), brass, (0.745, 0.528, 0.232))

oxidation = s.add(s.mul(patina, 0.48), s.mul(speck, 0.25),
                  s.mul(wear, 0.27), s.mul(channel_depth, 0.093))
oxidation = s.remap(oxidation, 0.435, 0.642)

tarnish = s.mix(speck, (0.041, 0.029, 0.011),
               (0.060, 0.125, 0.097))
brass = s.mix(oxidation, brass, tarnish)

burnish = s.mul(channel_edge, s.remap(wear, 0.30, 0.66))
brass = s.mix(s.mul(burnish, 0.52), brass, (0.651, 0.437, 0.160))
brass = s.mix(s.mul(score, 0.72), brass, (0.132, 0.067, 0.019))

metal = s.sub(0.955, s.mul(oxidation, 0.696))
metal = s.add(metal, s.mul(oxidation, burnish, 0.34))
rough = s.add(0.251, s.mul(grain, 0.155),
              s.mul(oxidation, 0.254), s.mul(score, 0.10))
rough = s.sub(rough, s.mul(burnish, 0.115))

normal = s.bump(grain, 0.20, 0.000035)
normal = s.bump(speck, 0.24, 0.000056, normal)
normal = s.bump(s.inv(score), 0.42, 0.00012, normal)
M_BRASS = s.finish(brass, metal, rough, normal, (0.49, 0.29, 0.09))


# ---------------------------------------------------------------------------
# Adhering fish scales and dried scraps
# ---------------------------------------------------------------------------

s = Surface("BaitTable | adhering Atlantic fish scales")
mottle = s.noise(171.0, 3.0, 0.66, 0.38)
grain = s.noise(820.0, 2.0, 0.54)
scale_color = s.mix(mottle, (0.115, 0.193, 0.177),
                    (0.610, 0.659, 0.581))
scale_color = s.mix(s.mul(grain, 0.33), scale_color,
                    (0.760, 0.742, 0.629))
normal = s.bump(grain, 0.25, 0.000034)
M_SCALE = s.finish(scale_color, 0.40,
                   s.mad(mottle, 0.163, 0.148),
                   normal, (0.43, 0.49, 0.44))

s = Surface("BaitTable | dried bait fragments")
flesh = s.noise(251.0, 4.0, 0.73, 0.56)
fibres = s.directional((310.0, 1080.0, 510.0), 0.42, 3.0, 0.65, 0.30)
crust = s.noise(690.0, 2.8, 0.68)
scrap = s.mix(s.remap(flesh, 0.26, 0.74),
              (0.040, 0.012, 0.007), (0.282, 0.100, 0.043))
scrap = s.mix(s.mul(s.remap(fibres, 0.49, 0.70), 0.45),
              scrap, (0.396, 0.247, 0.155))
scrap = s.mix(s.mul(s.remap(crust, 0.55, 0.73), 0.24),
              scrap, (0.486, 0.376, 0.252))
normal = s.bump(fibres, 0.41, 0.00012)
normal = s.bump(crust, 0.28, 0.00007, normal)
M_BAIT = s.finish(scrap, 0.0, s.mad(flesh, 0.25, 0.39),
                  normal, (0.17, 0.072, 0.033))


# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_materials = []
smooth_faces = []
edge_values = []
weld_values = []
density_values = []

EX = Vector((1.0, 0.0, 0.0))
EY = Vector((0.0, 1.0, 0.0))
EZ = Vector((0.0, 0.0, 1.0))

AXIS_Z = (EX, EY, EZ)
AXIS_X = (EY, EZ, EX)
AXIS_Y = (EZ, EX, EY)
AXIS_FRONT = (EX, EZ, -EY)
AXIS_BACK = (-EX, EZ, EY)
AXIS_LEFT = (-EY, EZ, -EX)
AXIS_RIGHT = (EY, EZ, EX)

# Relative linear texel-density priorities for downstream atlas packing.
# The later UV packer determines the actual allocation.
# No UV coordinates or external texture files are created.
density_by_material = {
    M_WORK: 6.0,
    M_APRON: 1.1,
    M_UNDER: 0.12,
    M_BRIGHT: 1.25,
    M_ZINC: 0.72,
    M_BLUE: 0.95,
    M_WELD: 0.82,
    M_RUBBER: 1.85,
    M_BRASS: 3.2,
    M_SCALE: 3.6,
    M_BAIT: 3.4,
}


def vertex(p, edge=0.0, weld=0.0):
    i = len(verts)
    verts.append((float(p[0]), float(p[1]), float(p[2])))
    edge_values.append(float(edge))
    weld_values.append(float(weld))
    return i


def face(indices, mat, smooth=False, density=None):
    indices = tuple(indices)
    assert len(indices) >= 3
    faces.append(indices)
    face_materials.append(mat)
    smooth_faces.append(bool(smooth))
    if density is None:
        density = density_by_material.get(mat, 1.0)
    density_values.append(float(density))


def bridge(a, b, mat, smooth=True, density=None):
    assert len(a) == len(b)
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), mat, smooth, density)


def solid_loft(rings, mat, side_mats=None, bottom=None, top=None,
               smooth=True, bottom_density=None, top_density=None):
    face(reversed(rings[0]), mat if bottom is None else bottom,
         False, bottom_density)
    for i in range(len(rings) - 1):
        material = mat if side_mats is None else side_mats[i]
        shading = smooth if isinstance(smooth, bool) else smooth[i]
        bridge(rings[i], rings[i + 1], material, shading)
    face(rings[-1], mat if top is None else top, False, top_density)


def local_point(origin, axes, u, v, w):
    return Vector(origin) + axes[0] * u + axes[1] * v + axes[2] * w


def round_rect_points(a, b, r, segments=3, guards=False,
                      guard_size=0.009):
    r = max(0.00005, min(r, a * 0.96, b * 0.96))
    result = []
    centers = ((a - r, b - r), (-a + r, b - r),
               (-a + r, -b + r), (a - r, -b + r))

    for k, (cx, cy) in enumerate(centers):
        start = k * PI * 0.5
        for j in range(segments + 1):
            angle = start + 0.5 * PI * j / segments
            result.append((cx + r * math.cos(angle),
                           cy + r * math.sin(angle), 1.0))
        if guards:
            if k == 0:
                d = min(guard_size, (a - r) * 0.75)
                result.extend(((a - r - d, b, 0.0),
                               (-a + r + d, b, 0.0)))
            elif k == 1:
                d = min(guard_size, (b - r) * 0.75)
                result.extend(((-a, b - r - d, 0.0),
                               (-a, -b + r + d, 0.0)))
            elif k == 2:
                d = min(guard_size, (a - r) * 0.75)
                result.extend(((-a + r + d, -b, 0.0),
                               (a - r - d, -b, 0.0)))
            else:
                d = min(guard_size, (b - r) * 0.75)
                result.extend(((a, -b + r + d, 0.0),
                               (a, b - r - d, 0.0)))
    return result


def rect_ring(origin, axes, a, b, r, w, segments=3, guards=False,
              edge=0.0, corner=0.0, weld=0.0, guard_size=0.009):
    points = round_rect_points(a, b, r, segments, guards, guard_size)
    return [vertex(local_point(origin, axes, u, v, w),
                   max(edge, corner * exposure), weld)
            for u, v, exposure in points]


def circular_ring(origin, axes, radius, w, sides=12, rot=0.0,
                  edge=0.0, weld=0.0):
    return [vertex(local_point(origin, axes,
                               radius * math.cos(rot + TAU * i / sides),
                               radius * math.sin(rot + TAU * i / sides),
                               w), edge, weld)
            for i in range(sides)]


def turned(origin, axes, profile, sides, mat, rotation=0.0,
           smooth=True, side_mats=None, top=None, bottom=None):
    rings = [circular_ring(origin, axes, radius, w, sides, rotation)
             for w, radius in profile]
    solid_loft(rings, mat, side_mats=side_mats, top=top, bottom=bottom,
               smooth=smooth, bottom_density=0.16)


def painted_member(origin, axes, width, height, length, radius=0.004,
                   bevel=0.0013, segments=1, kind="frame"):
    a = width * 0.5
    b = height * 0.5
    t = length * 0.5
    guard = min(0.012, length * 0.2)
    cap_guard = min(0.0055, a * 0.24, b * 0.24)
    side_guard = min(0.009, a * 0.35, b * 0.35)

    if kind == "leg":
        profile = [
            (-t, bevel + cap_guard, 0.0, 0.0, 0.83),
            (-t, bevel, 0.92, 0.96, 0.94),
            (-t + bevel, 0.0, 0.90, 1.0, 1.0),
            (-t + 0.013, 0.0, 0.08, 1.0, 0.69),
            (-t + 0.052, 0.0, 0.0, 1.0, 0.05),
            (t - 0.030, 0.0, 0.0, 1.0, 0.13),
            (t - bevel, 0.0, 0.47, 1.0, 0.94),
            (t, bevel, 0.73, 1.0, 0.86),
            (t, bevel + cap_guard, 0.0, 0.0, 0.36)
        ]
    elif kind == "foot":
        profile = [
            (-t, bevel + cap_guard, 0.0, 0.0, 0.36),
            (-t, bevel, 0.90, 1.0, 0.69),
            (-t + bevel, 0.0, 0.70, 1.0, 0.54),
            (t - bevel, 0.0, 0.60, 1.0, 0.24),
            (t, bevel, 1.0, 1.0, 0.27),
            (t, bevel + cap_guard, 0.0, 0.0, 0.11)
        ]
    else:
        profile = [
            (-t, bevel + cap_guard, 0.0, 0.0, 0.64),
            (-t, bevel, 0.93, 1.0, 0.95),
            (-t + bevel, 0.0, 0.93, 1.0, 0.92),
            (-t + guard, 0.0, 0.0, 1.0, 0.13),
            (t - guard, 0.0, 0.0, 1.0, 0.13),
            (t - bevel, 0.0, 0.93, 1.0, 0.92),
            (t, bevel, 0.93, 1.0, 0.95),
            (t, bevel + cap_guard, 0.0, 0.0, 0.64)
        ]

    rings = []
    for w, inset, edge, corner, seam in profile:
        rings.append(rect_ring(origin, axes, a - inset, b - inset,
                               max(0.0006, radius - 0.63 * inset),
                               w, segments=segments, guards=True,
                               edge=edge, corner=corner, weld=seam,
                               guard_size=side_guard))

    shading = [True] * (len(rings) - 1)
    shading[0] = False
    shading[-1] = False

    solid_loft(rings, M_BLUE, smooth=shading,
               bottom_density=0.16,
               top_density=0.75 if kind == "foot" else 0.16)


# ---------------------------------------------------------------------------
# Folded stainless top with low continuous rolled edge
# ---------------------------------------------------------------------------

top_origin = (0.0, 0.0, 0.0)
half_w = WIDTH * 0.5
half_d = DEPTH * 0.5

top_profile = [
    (0.0190, APRON_Z),
    (0.0070, APRON_Z),
    (0.0039, 0.8330),
    (0.0018, 0.8345),
    (0.0011, 0.8361),
    (0.0012, 0.8373),
    (0.0026, 0.8390),
    (0.0030, 0.8410),
    (0.0030, 0.8956),
    (0.0024, 0.8990),
    (0.0007, 0.9031),
    (0.0000, 0.9087),
    (0.0000, 0.9111),
    (0.0007, 0.9145),
    (0.0027, 0.9175),
    (0.0056, 0.9194),
    (0.0089, RIM_Z),
    (0.0122, 0.9194),
    (0.0151, 0.9176),
    (0.0173, 0.9148),
    (0.0182, 0.9114),
    (0.0188, 0.9077),
    (0.0201, 0.9050),
    (0.0220, 0.9031),
    (0.0243, WORK_Z)
]

top_rings = [
    rect_ring(top_origin, AXIS_Z, half_w - inset, half_d - inset,
              0.035 - inset, height, segments=5)
    for inset, height in top_profile
]

top_side_mats = [M_APRON] * (len(top_rings) - 1)
top_side_mats[0] = M_UNDER
top_side_mats[1] = M_UNDER
top_side_mats[-1] = M_WORK
top_side_mats[-2] = M_WORK

top_shading = [True] * (len(top_rings) - 1)
top_shading[0] = False
top_shading[7] = False

solid_loft(top_rings, M_APRON,
           side_mats=top_side_mats,
           bottom=M_UNDER, top=M_WORK,
           smooth=top_shading,
           bottom_density=0.10, top_density=6.0)

apron_rivet = [(-0.00025, 0.0047),
               (0.00105, 0.0047),
               (0.00205, 0.00315)]

for sy in (-1, 1):
    axes = AXIS_FRONT if sy < 0 else AXIS_BACK
    for px in (-0.375, -0.308, 0.308, 0.375):
        turned((px, sy * 0.717, 0.8655), axes, apron_rivet, 8,
               M_BRIGHT, smooth=True)

for sx in (-1, 1):
    axes = AXIS_LEFT if sx < 0 else AXIS_RIGHT
    for py in (-0.650, -0.575, 0.575, 0.650):
        turned((sx * 0.442, py, 0.8655), axes, apron_rivet, 8,
               M_BRIGHT, smooth=True)


# ---------------------------------------------------------------------------
# Four square legs and bolted mounting feet
# ---------------------------------------------------------------------------

LEG_SIDE = 0.067
LEG_HALF = LEG_SIDE * 0.5
LEG_X = 0.375
LEG_Y = 0.650
FOOT_TOP = 0.014
LEG_BOTTOM = 0.0137
LEG_TOP = APRON_Z

for sx in (-1, 1):
    for sy in (-1, 1):
        px = sx * LEG_X
        py = sy * LEG_Y

        painted_member((px, py, (LEG_BOTTOM + LEG_TOP) * 0.5),
                       AXIS_Z, LEG_SIDE, LEG_SIDE,
                       LEG_TOP - LEG_BOTTOM, radius=0.0045,
                       bevel=0.0014, segments=2, kind="leg")

        painted_member((px, py, FOOT_TOP * 0.5),
                       AXIS_Z, 0.128, 0.138, FOOT_TOP,
                       radius=0.009, bevel=0.00155,
                       segments=2, kind="foot")

        seam_origin = (px, py, 0.0)
        seam_rings = [
            rect_ring(seam_origin, AXIS_Z, 0.0390, 0.0390,
                      0.0064, 0.01375, 2),
            rect_ring(seam_origin, AXIS_Z, 0.0370, 0.0370,
                      0.0058, 0.01665, 2),
            rect_ring(seam_origin, AXIS_Z, 0.03325, 0.03325,
                      0.0043, 0.02025, 2)
        ]
        solid_loft(seam_rings, M_WELD, bottom_density=0.12)

        for dx in (-0.044, 0.044):
            for dy in (-0.048, 0.048):
                bolt_origin = (px + dx, py + dy, 0.0)
                rotation = random.uniform(0.0, PI / 3.0)
                turned(bolt_origin, AXIS_Z,
                       [(0.01380, 0.0106),
                        (0.01625, 0.0106),
                        (0.01685, 0.0098)],
                       10, M_ZINC, rotation, True)
                turned(bolt_origin, AXIS_Z,
                       [(0.01665, 0.00825),
                        (0.02410, 0.00825),
                        (0.02520, 0.0070)],
                       6, M_ZINC, rotation, False)


# ---------------------------------------------------------------------------
# Upper supports and low longitudinal side rails
# ---------------------------------------------------------------------------

FRAME_BOTTOM = 0.7885
FRAME_TOP = APRON_Z
FRAME_Z = (FRAME_BOTTOM + FRAME_TOP) * 0.5

for sy in (-1, 1):
    painted_member((0.0, sy * LEG_Y, FRAME_Z),
                   AXIS_X, 0.059, FRAME_TOP - FRAME_BOTTOM,
                   0.684, radius=0.0038, bevel=0.00125,
                   segments=1)

for sx in (-1, 1):
    painted_member((sx * LEG_X, 0.0, FRAME_Z),
                   AXIS_Y, FRAME_TOP - FRAME_BOTTOM, 0.059,
                   1.234, radius=0.0038, bevel=0.00125,
                   segments=1)

    painted_member((sx * LEG_X, 0.0, 0.165),
                   AXIS_Y, 0.044, 0.045, 1.234,
                   radius=0.004, bevel=0.00125, segments=1)

for sx in (-1, 1):
    for sy in (-1, 1):
        for pz, half_z, half_x in [
            (0.165, 0.022, 0.0225),
            (FRAME_Z, 0.022, 0.0295)
        ]:
            axes = (EZ, EX, EY) if sy > 0 else (EZ, -EX, -EY)
            origin = (sx * LEG_X, sy * 0.6165, pz)
            rings = [
                rect_ring(origin, axes, half_z - 0.0003,
                          half_x - 0.0003, 0.0036, -0.0048, 2),
                rect_ring(origin, axes, half_z + 0.0022,
                          half_x + 0.0022, 0.0048, -0.0017, 2),
                rect_ring(origin, axes, half_z + 0.0031,
                          half_x + 0.0031, 0.0053, 0.0003, 2)
            ]
            solid_loft(rings, M_WELD, bottom_density=0.16,
                       top_density=0.16)


# ---------------------------------------------------------------------------
# Punched steel knee gussets
# ---------------------------------------------------------------------------

def inset_polygon(points, distance):
    if distance == 0.0:
        return list(points)
    out = []
    n = len(points)
    for i, p in enumerate(points):
        prev = Vector(points[(i - 1) % n])
        here = Vector(p)
        nextp = Vector(points[(i + 1) % n])
        d0 = (here - prev).normalized()
        d1 = (nextp - here).normalized()
        n0 = Vector((-d0.y, d0.x))
        n1 = Vector((-d1.y, d1.x))
        bisector = n0 + n1
        denom = max(0.12, bisector.dot(n0))
        shift = bisector * (distance / denom)
        if shift.length > distance * 3.0:
            shift.normalize()
            shift *= distance * 3.0
        p2 = here + shift
        out.append((p2.x, p2.y))
    return out


def knee_gusset(origin, along):
    u = Vector(along).normalized()
    v = -EZ
    w = u.cross(v).normalized()
    axes = (u, v, w)

    outer = [
        (0.0000, 0.0000),
        (0.0220, 0.0000),
        (0.0370, 0.0000),
        (0.0550, 0.0000),
        (0.1240, 0.0000),
        (0.1240, 0.0090),
        (0.0760, 0.0290),
        (0.0510, 0.0480),
        (0.0270, 0.0740),
        (0.0210, 0.0830),
        (0.0000, 0.0830),
        (0.0000, 0.0340)
    ]

    inset = inset_polygon(outer, 0.00075)
    hole_angles = [-137, -108, -78, -49, -23, -6,
                   12, 46, 85, 107, 126, 167]

    hole = [(0.029 + 0.0132 * math.cos(math.radians(a)),
             0.025 + 0.0132 * math.sin(math.radians(a)))
            for a in hole_angles]

    def make_ring(points, thickness, edge, inner=False):
        result = []
        for du, dv in points:
            heat = 0.0 if inner else max(
                0.0, 1.0 - min(du, dv) / 0.013)
            result.append(vertex(local_point(origin, axes,
                                             du, dv, thickness),
                                 edge, heat))
        return result

    rings = [
        make_ring(inset, -0.0050, 0.85),
        make_ring(outer, -0.00425, 1.0),
        make_ring(outer, 0.00425, 1.0),
        make_ring(inset, 0.0050, 0.85),
        make_ring(hole, 0.0050, 0.13, True),
        make_ring(hole, -0.0050, 0.13, True)
    ]

    for i in range(len(rings)):
        bridge(rings[i], rings[(i + 1) % len(rings)], M_BLUE, False)

    center = Vector(origin) + u * 0.0008 + w * 0.0044
    center.z -= 0.0818
    turned(center, AXIS_Z, [(0.0, 0.0026), (0.080, 0.0026)],
           6, M_WELD, smooth=True)


for sx in (-1, 1):
    for sy in (-1, 1):
        knee_gusset((sx * 0.3417, sy * 0.667, 0.7890),
                    (-sx, 0.0, 0.0))
        knee_gusset((sx * 0.392, sy * 0.6167, 0.7890),
                    (0.0, -sy, 0.0))


# ---------------------------------------------------------------------------
# Stainless rail mounting shoe
# ---------------------------------------------------------------------------

rail_origin = (RAIL_X, 0.0, 0.0)
rail_geometry_start = len(verts)

shoe_profile = [
    (0.0015, WORK_Z),
    (0.0000, 0.9038),
    (0.0000, 0.9108),
    (0.0014, 0.9122)
]

shoe_rings = [
    rect_ring(rail_origin, AXIS_Z, RAIL_HALF_WIDTH - inset,
              RAIL_HALF_LENGTH - inset, 0.0095 - inset, height, 3)
    for inset, height in shoe_profile
]

solid_loft(shoe_rings, M_APRON, bottom=M_UNDER,
           bottom_density=0.10, top_density=0.25)


# ---------------------------------------------------------------------------
# Continuous 14 mm open channel
# ---------------------------------------------------------------------------

BRASS_WIDTH = 0.006
BRASS_LEFT = CHANNEL_LEFT - BRASS_WIDTH
BRASS_RIGHT = CHANNEL_RIGHT + BRASS_WIDTH

RAIL_MIN_X = RAIL_X - RAIL_HALF_WIDTH
RAIL_MAX_X = RAIL_X + RAIL_HALF_WIDTH

rail_stations = [
    (-0.6700, 0.00350),
    (-0.66898, 0.00103),
    (-0.6665, 0.00000),
    (-0.5600, 0.00000),
    (-0.4000, 0.00000),
    (-0.2400, 0.00000),
    (-0.0800, 0.00000),
    (0.0800, 0.00000),
    (0.2400, 0.00000),
    (0.4000, 0.00000),
    (0.5600, 0.00000),
    (0.6665, 0.00000),
    (0.66898, 0.00103),
    (0.6700, 0.00350),
]

screw_y = [-0.615, -0.480, -0.320, -0.160, 0.0,
           0.160, 0.320, 0.480, 0.615]


def rail_section(py, inset):
    left = RAIL_MIN_X + inset
    right = RAIL_MAX_X - inset
    corner = min(0.0026, (right - BRASS_RIGHT) * 0.72)
    corner = max(0.00030, corner)
    end_scale = max(0.15, 1.0 - inset / 0.0043)

    section = [
        (left + 0.0024 * end_scale, 0.9108, M_RUBBER, False),
        (right - 0.0024 * end_scale, 0.9108, M_RUBBER, True),
        (right - 0.0008 * end_scale, 0.9121, M_RUBBER, True),
        (right, 0.9143, M_RUBBER, True),
        (right, 0.9180, M_RUBBER, True),
        (right - 0.0012 * end_scale, 0.9193, M_RUBBER, True),
        (right - 0.0012 * end_scale, 0.9210, M_RUBBER, True),
        (right, 0.9225, M_RUBBER, False),
        (right, 0.9568, M_RUBBER, True),
        (right - 0.0009 * end_scale, 0.9581, M_RUBBER, True),
        (right - 0.0009 * end_scale, 0.9595, M_RUBBER, True),
        (right, 0.9609, M_RUBBER, True),
        (right, 0.9670, M_RUBBER, True),
        (right - corner * 0.30, 0.9691, M_RUBBER, True),
        (right - corner, RAIL_Z, M_RUBBER, False),
        (BRASS_RIGHT, RAIL_Z, M_BRASS, False),
        (CHANNEL_RIGHT, RAIL_Z, M_BRASS, False),
        (CHANNEL_RIGHT, CHANNEL_FLOOR, M_RUBBER, False),
        (CHANNEL_LEFT, CHANNEL_FLOOR, M_BRASS, False),
        (CHANNEL_LEFT, RAIL_Z, M_BRASS, False),
        (BRASS_LEFT, RAIL_Z, M_RUBBER, False),
        (left + 0.0051 * end_scale, RAIL_Z, M_RUBBER, True),
        (left + 0.0032 * end_scale, 0.9695, M_RUBBER, True),
        (left + 0.0011 * end_scale, 0.9680, M_RUBBER, True),
        (left, 0.9655, M_RUBBER, True),
        (left, 0.9609, M_RUBBER, True),
        (left + 0.0009 * end_scale, 0.9595, M_RUBBER, True),
        (left + 0.0009 * end_scale, 0.9581, M_RUBBER, True),
        (left, 0.9568, M_RUBBER, False),
        (left, 0.9225, M_RUBBER, True),
        (left + 0.0012 * end_scale, 0.9210, M_RUBBER, True),
        (left + 0.0012 * end_scale, 0.9193, M_RUBBER, True),
        (left, 0.9180, M_RUBBER, True),
        (left, 0.9143, M_RUBBER, True),
        (left + 0.0009 * end_scale, 0.9122, M_RUBBER, True),
    ]

    ring = [vertex((px, py, pz)) for px, pz, mat, smooth in section]
    return ring, section


rail_rings = []
rail_sections = []

for py, inset in rail_stations:
    ring, section = rail_section(py, inset)
    rail_rings.append(ring)
    rail_sections.append(section)

face(rail_rings[0], M_RUBBER, False, 1.2)
face(reversed(rail_rings[-1]), M_RUBBER, False, 1.2)


def flush_screw_patch(corners, cx, cy, rotation):
    # Integral countersunk seats keep the heads flush with the liners.
    sides = 16
    angles = [
        7.0, 29.0, 53.0, 77.0,
        103.0, 127.0, 151.0, 173.0,
        187.0, 209.0, 233.0, 257.0,
        283.0, 307.0, 331.0, 353.0
    ]
    angles = [math.radians(a) + rotation for a in angles]

    def screw_ring(radius, height):
        return [vertex((cx + radius * math.cos(a),
                        cy + radius * math.sin(a),
                        height)) for a in angles]

    rim = screw_ring(0.00223, RAIL_Z)
    seat = screw_ring(0.00207, RAIL_Z - 0.00024)
    head = screw_ring(0.00189, RAIL_Z)

    targets = (225.0, 315.0, 405.0, 495.0)

    def nearest_index(degrees):
        target = math.radians(degrees)
        return min(range(sides),
                   key=lambda i: abs(math.atan2(
                       math.sin(angles[i] - target),
                       math.cos(angles[i] - target))))

    corner_indices = [nearest_index(a) for a in targets]

    for i in range(4):
        j = (i + 1) % 4
        start = corner_indices[i]
        end = corner_indices[j]
        amount = (end - start) % sides
        assert 1 <= amount <= 7
        arc = [rim[(start + k) % sides] for k in range(amount + 1)]
        face([corners[i], corners[j]] + list(reversed(arc)),
             M_BRASS, False, 3.2)

    bridge(rim, seat, M_UNDER, False, 2.7)
    bridge(seat, head, M_BRIGHT, False, 3.1)

    face(head[:8], M_BRIGHT, False, 3.2)
    face(head[8:], M_BRIGHT, False, 3.2)

    c = math.cos(rotation)
    sn = math.sin(rotation)

    def slot_vertex(u, v):
        return vertex((cx + c * u - sn * v,
                       cy + sn * u + c * v,
                       RAIL_Z - 0.00053))

    slot_bottom = [
        slot_vertex(0.00153, 0.000155),
        slot_vertex(-0.00153, 0.000155),
        slot_vertex(-0.00153, -0.000155),
        slot_vertex(0.00153, -0.000155),
    ]

    slot_top = [head[0], head[7], head[8], head[15]]
    bridge(slot_top, slot_bottom, M_UNDER, False, 2.3)
    face(slot_bottom, M_UNDER, False, 2.3)


for k in range(len(rail_rings) - 1):
    a = rail_rings[k]
    b = rail_rings[k + 1]
    section = rail_sections[k]
    n = len(a)
    screw_interval = 2 <= k <= 10

    for i in range(n):
        j = (i + 1) % n
        material = section[i][2]
        shading = section[i][3]

        if screw_interval and i in (15, 19):
            corners = (a[j], a[i], b[i], b[j])
            cx = ((CHANNEL_RIGHT + BRASS_RIGHT) * 0.5 if i == 15
                  else (BRASS_LEFT + CHANNEL_LEFT) * 0.5)
            cy = screw_y[k - 2]
            flush_screw_patch(corners, cx, cy,
                              random.uniform(-PI, PI))
        else:
            density = density_by_material[material]
            if i == 0:
                density = 0.14
            elif i == 17:
                density = 2.8
            face((a[i], b[i], b[j], a[j]),
                 material, shading, density)

rail_geometry_end = len(verts)


# ---------------------------------------------------------------------------
# Two low stainless end stops
# ---------------------------------------------------------------------------

stop_geometry_start = len(verts)

STOP_CENTER_Y = 0.6560
STOP_HALF_Y = 0.0100
STOP_CENTER_X = 0.3200

for sy in (-1, 1):
    origin = (STOP_CENTER_X, sy * STOP_CENTER_Y, 0.0)
    stop_profile = [
        (0.00125, 0.96965),
        (0.00000, 0.97110),
        (0.00000, 0.97950),
        (0.00065, 0.98280),
        (0.00225, 0.98565),
        (0.00410, 0.98730),
        (0.00590, OVERALL_Z)
    ]
    rings = [
        rect_ring(origin, AXIS_Z,
                  0.0250 - inset, STOP_HALF_Y - inset,
                  max(0.0015, 0.0069 - inset * 0.77),
                  height, segments=3)
        for inset, height in stop_profile
    ]
    solid_loft(rings, M_APRON,
               side_mats=[M_UNDER, M_APRON, M_APRON,
                          M_BRIGHT, M_BRIGHT, M_BRIGHT],
               bottom=M_UNDER, top=M_BRIGHT,
               smooth=[True, False, True, True, True, True],
               bottom_density=0.18, top_density=2.4)

stop_geometry_end = len(verts)


# ---------------------------------------------------------------------------
# Thin, slightly curled fish scales adhering to the steel
# ---------------------------------------------------------------------------

def fish_scale(px, py, length, width, angle, lift):
    count = 8
    c = math.cos(angle)
    si = math.sin(angle)
    boundary = []

    for i in range(count):
        a = TAU * i / count
        variation = random.uniform(0.91, 1.07)
        u = 0.5 * length * math.cos(a) * variation
        v = 0.5 * width * math.sin(a) * variation
        v *= 0.86 + 0.22 * math.cos(a)
        boundary.append((u, v))

    rings = []
    for scale, height, dome in [
        (0.91, WORK_Z - 0.000012, 0.0),
        (1.00, WORK_Z + 0.000085, 0.000025),
        (0.54, WORK_Z + lift, 0.000014)
    ]:
        ring = []
        for i, (u, v) in enumerate(boundary):
            a = TAU * i / count
            du = scale * u
            dv = scale * v
            ring.append(vertex((px + c * du - si * dv,
                                py + si * du + c * dv,
                                height + dome * math.cos(a))))
        rings.append(ring)

    solid_loft(rings, M_SCALE, smooth=True, bottom_density=0.12)


for scale_data in [
    (-0.4010, 0.6590, 0.0115, 0.0079, 0.56, 0.00027),
    (-0.3935, 0.6641, 0.0081, 0.0060, -0.91, 0.00021),
    (-0.4061, 0.6470, 0.0097, 0.0075, 1.81, 0.00028),
    (-0.3825, 0.6759, 0.0068, 0.0054, 0.14, 0.00019),
    (0.3652, -0.6255, 0.0107, 0.0073, -0.66, 0.00024),
    (0.3577, -0.6208, 0.0077, 0.0059, 0.99, 0.00022),
    (0.3624, -0.6021, 0.0063, 0.0050, -1.41, 0.00018),
    (-0.3982, -0.6295, 0.0090, 0.0058, -0.15, 0.00024),
    (0.2764, 0.3480, 0.0094, 0.0063, 0.78, 0.00023),
    (0.2688, 0.3437, 0.0062, 0.0046, -0.42, 0.00018),
]:
    fish_scale(*scale_data)


# ---------------------------------------------------------------------------
# Small irregular dried bait fragments
# ---------------------------------------------------------------------------

def dried_scrap(px, py, length, width, angle, height, count):
    c = math.cos(angle)
    sn = math.sin(angle)
    boundary = []
    irregularity = []

    for i in range(count):
        a = TAU * i / count
        radial = random.uniform(0.69, 1.10)
        u = math.cos(a) * length * 0.5 * radial
        v = math.sin(a) * width * 0.5 * radial
        v *= 0.87 + 0.23 * math.cos(a)
        boundary.append((u, v))
        irregularity.append(random.uniform(0.56, 1.10))

    def point(u, v, pz):
        return vertex((px + c * u - sn * v,
                       py + sn * u + c * v, pz))

    base = []
    middle = []
    upper = []

    for i, (u, v) in enumerate(boundary):
        f = irregularity[i]
        base.append(point(u * 0.88, v * 0.88, WORK_Z - 0.000015))
        middle.append(point(u, v, WORK_Z + height * 0.28 * f))
        upper.append(point(u * 0.65, v * 0.65,
                           WORK_Z + height * 0.76 * f))

    face(reversed(base), M_BAIT, False, 0.12)
    bridge(base, middle, M_BAIT, False)
    bridge(middle, upper, M_BAIT, True)

    apex = point(length * 0.035, -width * 0.047,
                 WORK_Z + height)
    for i in range(count):
        j = (i + 1) % count
        face((upper[i], upper[j], apex), M_BAIT, True)


for scrap_data in [
    (0.2841, -0.4328, 0.0164, 0.0058, 1.32, 0.00149, 9),
    (0.2826, -0.4221, 0.0074, 0.0043, 0.85, 0.00081, 7),
    (0.3565, 0.3809, 0.0107, 0.0052, -1.07, 0.00122, 8),
    (-0.3970, 0.6791, 0.0129, 0.0061, 0.38, 0.00151, 9),
    (-0.3882, 0.6820, 0.0055, 0.0037, -0.42, 0.00064, 7),
    (0.3968, -0.6635, 0.0089, 0.0053, 1.72, 0.00107, 8),
    (0.2804, 0.1530, 0.0059, 0.0034, -0.31, 0.00061, 7),
    (-0.3210, -0.4860, 0.0098, 0.0041, 0.54, 0.00089, 8),
    (0.2736, 0.3057, 0.0076, 0.0038, 1.21, 0.00076, 7),
]:
    dried_scrap(*scrap_data)


# ---------------------------------------------------------------------------
# Final mesh and material assignments
# ---------------------------------------------------------------------------

assert len(faces) == len(face_materials)
assert len(faces) == len(smooth_faces)
assert len(faces) == len(density_values)
assert len(verts) == len(edge_values)
assert len(verts) == len(weld_values)

mesh = bpy.data.meshes.new("BaitTable")
mesh.from_pydata(verts, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for poly, mat_index, smooth in zip(mesh.polygons,
                                    face_materials, smooth_faces):
    poly.material_index = mat_index
    poly.use_smooth = smooth

edge_attribute = mesh.attributes.new(
    name="EdgeExposure", type='FLOAT', domain='POINT')
edge_attribute.data.foreach_set("value", edge_values)

weld_attribute = mesh.attributes.new(
    name="WeldExposure", type='FLOAT', domain='POINT')
weld_attribute.data.foreach_set("value", weld_values)

density_attribute = mesh.attributes.new(
    name="BakeTexelDensity", type='FLOAT', domain='FACE')
density_attribute.data.foreach_set("value", density_values)


# ---------------------------------------------------------------------------
# Closed shells and outward normals
# ---------------------------------------------------------------------------

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

unvisited = set(bm.faces)

while unvisited:
    seed = unvisited.pop()
    component = [seed]
    stack = [seed]

    while stack:
        current = stack.pop()
        for e in current.edges:
            for other in e.link_faces:
                if other in unvisited:
                    unvisited.remove(other)
                    component.append(other)
                    stack.append(other)

    reference = component[0].verts[0].co.copy()
    volume6 = 0.0

    for f in component:
        points = [v.co - reference for v in f.verts]
        a = points[0]
        for i in range(1, len(points) - 1):
            volume6 += a.dot(points[i].cross(points[i + 1]))

    if abs(volume6) < 1.0e-15:
        raise RuntimeError("BaitTable contains a zero-volume shell")

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

for e in bm.edges:
    if not e.is_manifold:
        raise RuntimeError("BaitTable contains an open mesh boundary")
    if not e.is_contiguous:
        raise RuntimeError("BaitTable contains inconsistent face winding")

    f0, f1 = e.link_faces
    if not f0.smooth or not f1.smooth:
        e.smooth = False
    else:
        e.smooth = e.calc_face_angle(0.0) < math.radians(48.0)

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)
if triangle_count > 15000:
    raise RuntimeError("Triangle budget exceeded: %d" % triangle_count)


# ---------------------------------------------------------------------------
# Dimension, channel and clearance validation
# ---------------------------------------------------------------------------

tolerance = 0.000002
coords = [v.co for v in mesh.vertices]

xmin = min(p.x for p in coords)
xmax = max(p.x for p in coords)
ymin = min(p.y for p in coords)
ymax = max(p.y for p in coords)
zmin = min(p.z for p in coords)
zmax = max(p.z for p in coords)

assert abs(xmin + 0.445) < tolerance
assert abs(xmax - 0.445) < tolerance
assert abs(ymin + 0.720) < tolerance
assert abs(ymax - 0.720) < tolerance
assert abs(zmin) < tolerance
assert abs(zmax - OVERALL_Z) < tolerance

assert abs(WORK_Z - APRON_Z - 0.070) < tolerance
assert all(abs(verts[i][2] - WORK_Z) < tolerance
           for i in top_rings[-1])
assert max(verts[i][2] for ring in top_rings for i in ring) <= (
    RIM_Z + tolerance)

rail_points = verts[rail_geometry_start:rail_geometry_end]

assert abs(min(p[0] for p in rail_points) - RAIL_MIN_X) < tolerance
assert abs(max(p[0] for p in rail_points) - RAIL_MAX_X) < tolerance
assert abs(min(p[1] for p in rail_points) + RAIL_HALF_LENGTH) < tolerance
assert abs(max(p[1] for p in rail_points) - RAIL_HALF_LENGTH) < tolerance
assert max(p[2] for p in rail_points) <= RAIL_Z + tolerance

for ring in rail_rings:
    right_lip = verts[ring[16]]
    right_floor = verts[ring[17]]
    left_floor = verts[ring[18]]
    left_lip = verts[ring[19]]

    assert abs(right_lip[0] - CHANNEL_RIGHT) < tolerance
    assert abs(left_lip[0] - CHANNEL_LEFT) < tolerance
    assert abs(right_floor[0] - CHANNEL_RIGHT) < tolerance
    assert abs(left_floor[0] - CHANNEL_LEFT) < tolerance
    assert abs(right_floor[2] - CHANNEL_FLOOR) < tolerance
    assert abs(left_floor[2] - CHANNEL_FLOOR) < tolerance
    assert abs(right_lip[2] - RAIL_Z) < tolerance
    assert abs(left_lip[2] - RAIL_Z) < tolerance
    assert abs(right_lip[0] - left_lip[0] - CHANNEL_WIDTH) < tolerance
    assert abs((right_lip[0] + left_lip[0]) * 0.5 - CHANNEL_X) < tolerance

for px, py, pz in rail_points:
    if CHANNEL_LEFT + tolerance < px < CHANNEL_RIGHT - tolerance:
        assert pz <= CHANNEL_FLOOR + tolerance

for px, py, pz in verts[stop_geometry_start:stop_geometry_end]:
    assert abs(py) > 0.640
    assert pz <= OVERALL_Z + tolerance

for p in coords:
    if p.z > RAIL_Z + tolerance:
        assert abs(p.y) > 0.640
        assert RAIL_MIN_X - tolerance <= p.x <= RAIL_MAX_X + tolerance

for poly in mesh.polygons:
    points = [mesh.vertices[i].co for i in poly.vertices]

    if min(p.z for p in points) < 0.70 - tolerance:
        face_xmin = min(p.x for p in points)
        face_xmax = max(p.x for p in points)
        assert (face_xmin >= 0.29 - tolerance or
                face_xmax <= -0.29 + tolerance)

assert len(mesh.uv_layers) == 0
assert mesh.attributes.get("BakeTexelDensity") is not None
assert mesh.attributes.get("EdgeExposure") is not None
assert mesh.attributes.get("WeldExposure") is not None

obj = bpy.data.objects.new("BaitTable", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
