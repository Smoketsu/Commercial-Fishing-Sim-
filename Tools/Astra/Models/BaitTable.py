import bpy
import bmesh
import math
import random
from mathutils import Vector

# BaitTable
# Dimensions are in metres. The operator stands on the negative Y side.
# All components are built directly into a single mesh.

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
PLATE_Z = 0.9875
OVERALL_Z = 0.988

# ---------------------------------------------------------------------------
# Procedural material construction
# ---------------------------------------------------------------------------

materials = []


class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.columns = {}
        self.depths = {}

        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.coord = self.node("ShaderNodeTexCoord").outputs["Object"]

        self.index = len(materials)
        materials.append(self.mat)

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
        else:
            if socket.type == 'RGBA':
                socket.default_value = (value, value, value, 1.0)
            elif socket.type == 'VECTOR':
                socket.default_value = (value, value, value)
            else:
                socket.default_value = value

    def math(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.plug(a, n.inputs[0])
        if b is not None:
            self.plug(b, n.inputs[1])
        if c is not None:
            self.plug(c, n.inputs[2])
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def invert(self, a):
        return self.sub(1.0, a)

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

    def vector(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = op
        self.plug(a, n.inputs[0])
        if b is not None:
            self.plug(b, n.inputs[1])
        if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
            return n.outputs['Value']
        return n.outputs['Vector']

    def scaled(self, p, scale):
        return self.vector('MULTIPLY', p, scale)

    def shifted(self, p, shift):
        return self.vector('ADD', p, shift)

    def rotate(self, p, angle):
        n = self.node("ShaderNodeVectorRotate")
        n.rotation_type = 'Z_AXIS'
        self.plug(p, n.inputs['Vector'])
        n.inputs['Angle'].default_value = angle
        return n.outputs['Vector']

    def split(self, p=None):
        n = self.node("ShaderNodeSeparateXYZ")
        self.plug(self.coord if p is None else p, n.inputs[0])
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def noise(self, scale, detail=4.0, rough=0.62, distortion=0.0,
              p=None, offset=None):
        p = self.coord if p is None else p
        if offset is not None:
            p = self.shifted(p, offset)
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.plug(p, n.inputs['Vector'])
        self.plug(scale, n.inputs['Scale'])
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def voronoi_edge(self, p, randomness=0.85):
        n = self.node("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = '3D'
        n.feature = 'DISTANCE_TO_EDGE'
        self.plug(p, n.inputs['Vector'])
        n.inputs['Scale'].default_value = 1.0
        n.inputs['Randomness'].default_value = randomness
        return n.outputs['Distance']

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs['Fac']

    def ellipse(self, x, y, rx, ry, angle=0.0):
        p = self.shifted(self.coord, (-x, -y, 0.0))
        if angle:
            p = self.rotate(p, angle)
        p = self.scaled(p, (1.0 / rx, 1.0 / ry, 0.0))
        return self.vector('LENGTH', p)

    def bump(self, height, strength, distance, normal=None):
        n = self.node("ShaderNodeBump")
        self.plug(strength, n.inputs['Strength'])
        self.plug(distance, n.inputs['Distance'])
        self.plug(height, n.inputs['Height'])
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

        # Arrange the node graph by its dependencies.
        memo = {}

        def depth(n):
            k = n.as_pointer()
            if k in memo:
                return memo[k]
            incoming = [link.from_node for inp in n.inputs
                        for link in inp.links]
            d = 0 if not incoming else 1 + max(depth(q) for q in incoming)
            memo[k] = d
            return d

        counts = {}
        for n in self.nodes:
            d = depth(n)
            row = counts.get(d, 0)
            n.location = (d * 225, -row * 290)
            counts[d] = row + 1
        return self.index


# ---------------------------------------------------------------------------
# Stainless steel cutting surface
# ---------------------------------------------------------------------------

s = Surface("BaitTable | 316 steel | scored working surface")

x, y, z = s.split()
macro = s.noise(3.8, 5.0, 0.68, 0.19, offset=(2.76, 8.33, 1.4))
cloud = s.noise(12.0, 5.0, 0.65, 0.28, offset=(-4.7, 1.8, 3.2))
fine = s.noise(245.0, 3.0, 0.61)
grain = s.noise(1.0, 2.5, 0.55,
                p=s.scaled(s.coord, (920.0, 19.0, 37.0)))

steel = s.mix(s.remap(macro, 0.22, 0.78),
              (0.275, 0.313, 0.325),
              (0.475, 0.499, 0.490))
steel = s.mix(s.mul(grain, 0.18), steel, (0.64, 0.67, 0.66))

# Broad polishing and rubbing where bait is normally cut.
rub1 = s.ellipse(-0.090, -0.238, 0.295, 0.335, -0.32)
rub2 = s.ellipse(0.052, 0.185, 0.205, 0.292, 0.37)
rub_dist = s.minimum(rub1, rub2)
rub_dist = s.add(rub_dist, s.mul(s.sub(cloud, 0.5), 0.74))
rub = s.remap(rub_dist, 1.21, 0.43)
steel = s.mix(s.mul(rub, 0.39), steel, (0.405, 0.417, 0.397))

# Several independent, strongly directional groups of knife scoring.
# All scoring is in the material.
def knife_group(surface, cx, cy, rx, ry, angle, length, pitch, shift):
    p = surface.shifted(surface.coord, (shift, -0.37 * shift, 0.13))
    p = surface.rotate(p, angle)
    p = surface.scaled(p, (1.0 / length, 1.0 / pitch, 0.17))
    edge = surface.voronoi_edge(p, 0.94)
    line = surface.remap(edge, 0.042, 0.006)
    local = surface.ellipse(cx, cy, rx, ry, angle * 0.42)
    local = surface.add(local, surface.mul(
        surface.sub(cloud, 0.5), 0.70))
    local = surface.remap(local, 1.08, 0.39)
    broken = surface.noise(18.0, 2.5, 0.57,
                           offset=(shift, 4.72, -2.83))
    broken = surface.remap(broken, 0.37, 0.59)
    return surface.mul(line, surface.mul(local, broken))


cuts = knife_group(s, -0.114, -0.250, 0.304, 0.205,
                   0.29, 0.225, 0.016, 3.205)
cuts = s.maximum(cuts, knife_group(
    s, -0.006, -0.068, 0.232, 0.313, -0.67, 0.165, 0.012, 7.98))
cuts = s.maximum(cuts, knife_group(
    s, 0.084, 0.285, 0.158, 0.224, 1.16, 0.185, 0.020, -6.52))
cuts = s.maximum(cuts, knife_group(
    s, -0.243, 0.095, 0.162, 0.104, -0.19, 0.112, 0.009, 15.71))

steel = s.mix(s.mul(cuts, 0.65), steel, (0.195, 0.216, 0.219))

# Irregular residues with darker drying boundaries.
bait_no = s.noise(27.0, 5.0, 0.71, 0.62,
                  offset=(8.1, -3.5, 2.3))
bait_micro = s.noise(113.0, 3.0, 0.68, 0.15,
                     offset=(-2.4, 1.2, 6.5))

stain_dist = None
for cx, cy, rx, ry, angle in [
    (-0.301, -0.494, 0.078, 0.043, 0.41),
    (-0.245, -0.462, 0.047, 0.026, -0.38),
    (0.187, 0.258, 0.046, 0.095, -0.26),
    (0.249, 0.401, 0.018, 0.041, 0.53),
    (-0.358, 0.594, 0.054, 0.076, 0.19),
    (-0.137, 0.148, 0.083, 0.021, -0.68),
    (0.102, -0.380, 0.035, 0.019, 0.65),
    (0.374, -0.590, 0.029, 0.068, -0.11)
]:
    d = s.ellipse(cx, cy, rx, ry, angle)
    stain_dist = d if stain_dist is None else s.minimum(stain_dist, d)

stain_dist = s.add(stain_dist, s.mul(s.sub(bait_no, 0.5), 1.36))
stain_dist = s.add(stain_dist, s.mul(s.sub(bait_micro, 0.5), 0.46))
stain_inside = s.remap(stain_dist, 1.11, 0.74)
stain_ring = s.remap(s.absolute(s.sub(stain_dist, 0.89)), 0.20, 0.025)
stain = s.maximum(s.mul(stain_inside, 0.57), s.mul(stain_ring, 0.81))
stain = s.mul(stain, s.remap(bait_no, 0.21, 0.61, 0.31, 1.0))

bait_color = s.mix(s.remap(bait_micro, 0.27, 0.76),
                   (0.065, 0.032, 0.019),
                   (0.245, 0.125, 0.061))
steel = s.mix(stain, steel, bait_color)

# Salt collects along the inside of the rolled flange and the rubber rail.
edge_x = s.remap(s.absolute(x), 0.357, 0.424)
edge_y = s.remap(s.absolute(y), 0.599, 0.698)
rail_dist = s.absolute(s.sub(x, RAIL_X))
rail_deposit = s.remap(rail_dist, 0.066, 0.024)
rail_deposit = s.mul(rail_deposit, s.remap(s.absolute(y), 0.7, 0.64))
edge_mask = s.maximum(s.maximum(edge_x, edge_y), rail_deposit)
salt_n = s.add(s.mul(cloud, 0.53), s.mul(bait_micro, 0.47))
salt = s.mul(edge_mask, s.remap(salt_n, 0.509, 0.682))
steel = s.mix(s.mul(salt, 0.64), steel, (0.676, 0.692, 0.614))

wet = s.noise(6.1, 4.2, 0.68, 0.49,
              offset=(-8.0, 2.3, 11.2))
wet = s.remap(s.add(wet, s.mul(cloud, 0.18)), 0.48, 0.68)

rough = s.add(0.278, s.mul(grain, 0.116))
rough = s.add(rough, s.mul(rub, 0.135))
rough = s.sub(rough, s.mul(wet, 0.185))
rough = s.add(rough, s.mul(stain, 0.24))
rough = s.add(rough, s.mul(salt, 0.20))
rough = s.add(rough, s.mul(cuts, 0.12))
rough = s.remap(rough, 0.105, 0.83, 0.105, 0.83)

metal = s.sub(0.948, s.mul(s.maximum(stain, salt), 0.85))
normal = s.bump(grain, 0.17, 0.000035)
normal = s.bump(fine, 0.105, 0.000026, normal)
normal = s.bump(s.invert(cuts), 0.43, 0.000105, normal)
normal = s.bump(s.add(stain_ring, salt), 0.25, 0.000095, normal)

M_WORK = s.finish(steel, metal, rough, normal, (0.43, 0.47, 0.47))


# ---------------------------------------------------------------------------
# Folded steel, exposed fasteners, and galvanised metal
# ---------------------------------------------------------------------------

def stainless_material(name, dark=False, polished=False):
    s = Surface(name)
    x, y, z = s.split()
    broad = s.noise(5.1, 4.0, 0.65, 0.26,
                    offset=(2.8, 1.7, -3.3))
    spots = s.noise(42.0, 4.3, 0.68, 0.38)
    grain = s.noise(1.0, 3.0, 0.61,
                    p=s.scaled(s.coord, (102.0, 105.0, 760.0)))
    runs = s.noise(1.0, 3.2, 0.63, 0.2,
                   p=s.scaled(s.coord, (94.0, 88.0, 7.0)))
    wet = s.remap(broad, 0.43, 0.66)

    if dark:
        low = (0.114, 0.142, 0.148)
        high = (0.284, 0.319, 0.323)
        base_rough = 0.43
    elif polished:
        low = (0.275, 0.308, 0.310)
        high = (0.542, 0.565, 0.548)
        base_rough = 0.256
    else:
        low = (0.236, 0.270, 0.282)
        high = (0.455, 0.483, 0.484)
        base_rough = 0.347

    steel = s.mix(s.remap(broad, 0.20, 0.78), low, high)
    steel = s.mix(s.mul(grain, 0.16), steel, high)
    runoff = s.mul(s.remap(runs, 0.54, 0.71),
                   s.remap(spots, 0.38, 0.60))
    steel = s.mix(s.mul(runoff, 0.30), steel, (0.161, 0.160, 0.128))
    salt = s.remap(s.add(s.mul(spots, 0.67), s.mul(runs, 0.33)),
                   0.601, 0.748)
    steel = s.mix(s.mul(salt, 0.49), steel, (0.644, 0.653, 0.595))

    rough = s.add(base_rough, s.mul(grain, 0.133))
    rough = s.sub(rough, s.mul(wet, 0.157))
    rough = s.add(rough, s.mul(salt, 0.28))
    metal = s.sub(0.935, s.mul(salt, 0.62))

    normal = s.bump(grain, 0.21, 0.000044)
    normal = s.bump(spots, 0.12, 0.000039, normal)
    return s.finish(steel, metal, rough, normal, high)


M_APRON = stainless_material("BaitTable | folded marine stainless")
M_UNDER = stainless_material("BaitTable | sheltered underside", dark=True)
M_BRIGHT = stainless_material("BaitTable | burnished fasteners",
                              polished=True)


s = Surface("BaitTable | galvanised anchors and nuts")
x, y, z = s.split()
zinc = s.noise(71.0, 3.5, 0.72, 0.12)
crystal = s.noise(235.0, 2.5, 0.71)
weather = s.noise(12.0, 5.0, 0.67, 0.33,
                  offset=(3.7, 10.2, 0.1))
low = s.remap(z, 0.12, 0.014)
oxide = s.remap(s.add(s.mul(zinc, 0.50),
                      s.mul(weather, 0.50)), 0.54, 0.69)
oxide = s.mul(oxide, s.add(0.25, s.mul(low, 0.75)))

zinc_color = s.mix(s.remap(zinc, 0.27, 0.72),
                   (0.161, 0.186, 0.193),
                   (0.411, 0.434, 0.425))
zinc_color = s.mix(s.mul(crystal, 0.19), zinc_color,
                   (0.534, 0.549, 0.536))
rust_color = s.mix(crystal, (0.048, 0.022, 0.011),
                   (0.300, 0.095, 0.027))
zinc_color = s.mix(oxide, zinc_color, rust_color)
zinc_rough = s.add(0.267, s.mul(crystal, 0.22))
zinc_rough = s.add(zinc_rough, s.mul(oxide, 0.24))
zinc_metal = s.sub(0.86, s.mul(oxide, 0.78))
zn = s.bump(crystal, 0.28, 0.000068)
zn = s.bump(oxide, 0.30, 0.00013, zn)
M_ZINC = s.finish(zinc_color, zinc_metal, zinc_rough, zn,
                  (0.30, 0.33, 0.33))


# ---------------------------------------------------------------------------
# Marine enamel with geometry-informed, spatially broken edge wear
# ---------------------------------------------------------------------------

s = Surface("BaitTable | worn Atlantic blue enamel")
x, y, z = s.split()

edge = s.attribute("EdgeExposure")
weld = s.attribute("WeldExposure")

large = s.noise(3.35, 4.4, 0.69, 0.32,
                offset=(-3.2, 6.4, 1.75))
middle = s.noise(18.5, 5.1, 0.71, 0.55,
                 offset=(1.32, -5.72, 2.41))
small = s.noise(91.0, 4.0, 0.68, 0.32,
                offset=(8.26, 2.17, -4.81))
micro = s.noise(510.0, 2.3, 0.60)
drips = s.noise(1.0, 4.5, 0.68, 0.15,
                p=s.scaled(s.coord, (105.0, 97.0, 8.7)))
floor = s.remap(z, 0.157, 0.005)

# Correlated fields produce long abrasions, compact chips and intact stretches.
damage = s.add(s.mul(large, 0.35), s.mul(middle, 0.43))
damage = s.add(damage, s.mul(small, 0.22))
damage = s.add(damage, s.mul(edge, 0.228))
damage = s.add(damage, s.mul(floor, 0.093))
damage = s.add(damage, s.mul(weld, 0.080))

exposed = s.remap(damage, 0.703, 0.744)
undercoat = s.remap(damage, 0.668, 0.726)
edge_polish = s.mul(edge, s.remap(middle, 0.31, 0.65))

blue = s.mix(s.remap(large, 0.25, 0.75),
             (0.010, 0.061, 0.114),
             (0.023, 0.154, 0.257))
blue = s.mix(s.mul(middle, 0.23), blue, (0.034, 0.142, 0.204))
blue = s.mix(s.mul(edge_polish, 0.27), blue, (0.079, 0.190, 0.241))
blue = s.mix(undercoat, blue, (0.105, 0.157, 0.170))

bare = s.mix(s.remap(small, 0.28, 0.70),
             (0.148, 0.179, 0.181),
             (0.442, 0.471, 0.454))
blue = s.mix(exposed, blue, bare)

rust_field = s.add(s.mul(middle, 0.37), s.mul(small, 0.29))
rust_field = s.add(rust_field, s.mul(large, 0.34))
rust_field = s.add(rust_field, s.mul(floor, 0.154))
rust_field = s.add(rust_field, s.mul(weld, 0.207))
rust_gate = s.maximum(exposed, s.mul(weld, 0.89))
rust = s.mul(rust_gate, s.remap(rust_field, 0.585, 0.738))

orange = s.mix(s.remap(small, 0.29, 0.78),
               (0.045, 0.016, 0.007),
               (0.326, 0.091, 0.020))
orange = s.mix(s.mul(micro, 0.22), orange, (0.195, 0.059, 0.019))
blue = s.mix(rust, blue, orange)

runoff = s.mul(s.remap(drips, 0.57, 0.735),
               s.remap(large, 0.33, 0.62))
runoff = s.mul(runoff, s.add(0.21, s.mul(floor, 0.63)))
blue = s.mix(runoff, blue, (0.093, 0.059, 0.032))

salt_field = s.add(s.mul(drips, 0.40), s.mul(small, 0.60))
salt = s.mul(s.remap(salt_field, 0.585, 0.733),
             s.remap(large, 0.29, 0.65))
blue = s.mix(s.mul(salt, 0.47), blue, (0.471, 0.513, 0.466))

wet = s.remap(s.add(large, s.mul(middle, 0.23)), 0.475, 0.726)
rough = s.add(0.355, s.mul(small, 0.164))
rough = s.sub(rough, s.mul(wet, 0.206))
rough = s.add(rough, s.mul(rust, 0.294))
rough = s.add(rough, s.mul(salt, 0.187))
metal = s.add(0.018, s.mul(exposed, 0.849))
metal = s.mul(metal, s.invert(s.mul(rust, 0.938)))
metal = s.mul(metal, s.invert(s.mul(salt, 0.78)))

normal = s.bump(micro, 0.18, 0.000043)
normal = s.bump(s.invert(exposed), 0.39, 0.000145, normal)
normal = s.bump(s.mul(rust, small), 0.41, 0.000218, normal)

M_BLUE = s.finish(blue, metal, rough, normal, (0.023, 0.117, 0.205))


# ---------------------------------------------------------------------------
# Weld metal
# ---------------------------------------------------------------------------

s = Surface("BaitTable | oxidised weld fillets")
x, y, z = s.split()
wide = s.noise(18.0, 4.0, 0.68, 0.49)
pits = s.noise(126.0, 3.7, 0.72, 0.26)
fine = s.noise(540.0, 2.3, 0.65)
floor = s.remap(z, 0.149, 0.014)

rust = s.add(s.mul(wide, 0.55), s.mul(pits, 0.45))
rust = s.remap(s.add(rust, s.mul(floor, 0.132)), 0.465, 0.68)
seam = s.mix(wide, (0.035, 0.078, 0.102),
             (0.227, 0.270, 0.269))
oxide = s.mix(pits, (0.055, 0.019, 0.008),
              (0.265, 0.073, 0.015))
seam = s.mix(rust, seam, oxide)
rough = s.add(0.339, s.mul(rust, 0.352))
metal = s.sub(0.725, s.mul(rust, 0.663))
normal = s.bump(pits, 0.45, 0.00031)
normal = s.bump(fine, 0.20, 0.000064, normal)
M_WELD = s.finish(seam, metal, rough, normal, (0.155, 0.092, 0.050))


# ---------------------------------------------------------------------------
# Moulded black hook rail
# ---------------------------------------------------------------------------

s = Surface("BaitTable | aged black marine rubber")
x, y, z = s.split()
broad = s.noise(7.5, 4.0, 0.69, 0.32,
                offset=(0.75, -2.11, 6.14))
grain = s.noise(255.0, 4.0, 0.65, 0.12)
pores = s.noise(930.0, 2.1, 0.63)
streak = s.noise(1.0, 3.0, 0.65,
                 p=s.scaled(s.coord, (280.0, 12.0, 127.0)))
top = s.remap(z, 0.953, 0.970)
base = s.remap(z, 0.939, 0.911)

rubber = s.mix(s.remap(broad, 0.27, 0.75),
               (0.006, 0.009, 0.010),
               (0.026, 0.034, 0.035))
rubber = s.mix(s.mul(s.mul(streak, top), 0.30),
               rubber, (0.058, 0.064, 0.061))
residue = s.mul(s.remap(s.add(s.mul(grain, 0.50),
                              s.mul(broad, 0.50)), 0.55, 0.705),
                s.add(0.17, s.mul(base, 0.83)))
rubber = s.mix(s.mul(residue, 0.61), rubber, (0.257, 0.234, 0.179))
rough = s.add(0.419, s.mul(grain, 0.186))
rough = s.sub(rough, s.mul(s.remap(broad, 0.40, 0.67), 0.256))
rough = s.sub(rough, s.mul(top, 0.068))
normal = s.bump(grain, 0.29, 0.000085)
normal = s.bump(pores, 0.21, 0.000034, normal)
M_RUBBER = s.finish(rubber, 0.0, rough, normal, (0.018, 0.026, 0.027))


# ---------------------------------------------------------------------------
# Aged brass slot plates
# ---------------------------------------------------------------------------

s = Surface("BaitTable | seawater worn brass")
x, y, z = s.split()
patina = s.noise(27.0, 4.0, 0.71, 0.50,
                 offset=(-4.34, 1.81, 7.49))
speck = s.noise(187.0, 4.3, 0.67, 0.28)
grain = s.noise(1.0, 2.8, 0.57,
                p=s.scaled(s.coord, (770.0, 99.0, 103.0)))
low = s.remap(z, 0.982, 0.970)

brass = s.mix(s.remap(patina, 0.19, 0.79),
              (0.260, 0.140, 0.042),
              (0.643, 0.427, 0.155))
brass = s.mix(s.mul(grain, 0.18), brass, (0.745, 0.528, 0.232))
oxidation = s.add(s.mul(patina, 0.57), s.mul(speck, 0.43))
oxidation = s.remap(s.add(oxidation, s.mul(low, 0.113)), 0.527, 0.724)
tarnish = s.mix(speck, (0.048, 0.041, 0.019),
               (0.068, 0.163, 0.130))
brass = s.mix(oxidation, brass, tarnish)
metal = s.sub(0.955, s.mul(oxidation, 0.696))
rough = s.add(0.237, s.mul(grain, 0.165))
rough = s.add(rough, s.mul(oxidation, 0.254))
normal = s.bump(grain, 0.16, 0.000032)
normal = s.bump(speck, 0.24, 0.000056, normal)
M_BRASS = s.finish(brass, metal, rough, normal, (0.53, 0.32, 0.10))


# ---------------------------------------------------------------------------
# A few opaque, adhering fish scales
# ---------------------------------------------------------------------------

s = Surface("BaitTable | adhering fish scales")
mottle = s.noise(201.0, 3.0, 0.66, 0.38)
grain = s.noise(1080.0, 2.0, 0.54)
scale_color = s.mix(mottle, (0.116, 0.184, 0.167),
                    (0.570, 0.609, 0.508))
scale_color = s.mix(s.mul(grain, 0.30), scale_color,
                    (0.686, 0.659, 0.533))
normal = s.bump(grain, 0.25, 0.000029)
M_SCALE = s.finish(scale_color, 0.32,
                   s.add(0.158, s.mul(mottle, 0.182)),
                   normal, (0.39, 0.46, 0.40))


# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_materials = []
smooth_faces = []
edge_values = []
weld_values = []

EX = Vector((1.0, 0.0, 0.0))
EY = Vector((0.0, 1.0, 0.0))
EZ = Vector((0.0, 0.0, 1.0))

# Right-handed local cross-section bases.
AXIS_Z = (EX, EY, EZ)
AXIS_X = (EY, EZ, EX)
AXIS_Y = (EZ, EX, EY)
AXIS_FRONT = (EX, EZ, -EY)
AXIS_BACK = (-EX, EZ, EY)
AXIS_LEFT = (-EY, EZ, -EX)
AXIS_RIGHT = (EY, EZ, EX)


def vertex(p, edge=0.0, weld=0.0):
    i = len(verts)
    verts.append((float(p[0]), float(p[1]), float(p[2])))
    edge_values.append(float(edge))
    weld_values.append(float(weld))
    return i


def face(indices, mat, smooth=False):
    faces.append(tuple(indices))
    face_materials.append(mat)
    smooth_faces.append(bool(smooth))


def bridge(a, b, mat, smooth=True):
    assert len(a) == len(b)
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), mat, smooth)


def solid_loft(rings, mat, side_mats=None, bottom=None, top=None,
               smooth=True):
    face(reversed(rings[0]), mat if bottom is None else bottom, False)
    for i in range(len(rings) - 1):
        material = mat if side_mats is None else side_mats[i]
        shading = smooth if isinstance(smooth, bool) else smooth[i]
        bridge(rings[i], rings[i + 1], material, shading)
    face(rings[-1], mat if top is None else top, False)


def local_point(origin, axes, u, v, w):
    return (Vector(origin) + axes[0] * u + axes[1] * v + axes[2] * w)


def round_rect_points(a, b, r, segments=3, guards=False,
                      guard_size=0.009):
    # Half dimensions a and b. Counter-clockwise perimeter.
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
               smooth=smooth)


def painted_member(origin, axes, width, height, length, radius=0.004,
                   bevel=0.0013, segments=1, kind="frame"):
    a = width * 0.5
    b = height * 0.5
    t = length * 0.5
    guard = min(0.012, length * 0.2)
    cap_guard = min(0.0055, a * 0.24, b * 0.24)
    side_guard = min(0.009, a * 0.35, b * 0.35)

    # Endpoint rings carry separate paint-loss and weld masks.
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
    solid_loft(rings, M_BLUE, smooth=shading)


# ---------------------------------------------------------------------------
# Folded stainless top, closed lower return and continuous rounded bead
# ---------------------------------------------------------------------------

top_origin = (0.0, 0.0, 0.0)
half_w = WIDTH * 0.5
half_d = DEPTH * 0.5

# The first ring closes the underside. The final ring bounds the perfectly
# flat cutting plane. The intermediate rings describe the folded outer skin.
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
           smooth=top_shading)

# Low flush rivet heads on the inset skirt stay inside the overall envelope.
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
# Four square legs and independently bolted mounting feet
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

        # A broad fillet connects the leg to the deck plate.
        seam_origin = (px, py, 0.0)
        seam_rings = [
            rect_ring(seam_origin, AXIS_Z, 0.0390, 0.0390,
                      0.0064, 0.01375, 2),
            rect_ring(seam_origin, AXIS_Z, 0.0370, 0.0370,
                      0.0058, 0.01665, 2),
            rect_ring(seam_origin, AXIS_Z, 0.03325, 0.03325,
                      0.0043, 0.02025, 2)
        ]
        solid_loft(seam_rings, M_WELD)

        # Four deck anchors per foot, with galvanised washers and hex heads.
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
# Upper support frame and low longitudinal side rails
# ---------------------------------------------------------------------------

FRAME_BOTTOM = 0.7885
FRAME_TOP = APRON_Z
FRAME_Z = (FRAME_BOTTOM + FRAME_TOP) * 0.5

# The transverse members are directly under the top.
for sy in (-1, 1):
    painted_member((0.0, sy * LEG_Y, FRAME_Z),
                   AXIS_X, 0.059, FRAME_TOP - FRAME_BOTTOM,
                   0.684, radius=0.0038, bevel=0.00125,
                   segments=1)

# Longitudinal upper supports and the two low side rails.
for sx in (-1, 1):
    painted_member((sx * LEG_X, 0.0, FRAME_Z),
                   AXIS_Y, FRAME_TOP - FRAME_BOTTOM, 0.059,
                   1.234, radius=0.0038, bevel=0.00125,
                   segments=1)

    painted_member((sx * LEG_X, 0.0, 0.165),
                   AXIS_Y, 0.044, 0.045, 1.234,
                   radius=0.004, bevel=0.00125, segments=1)

# Short weld fillets at the longitudinal rail joints.
for sx in (-1, 1):
    for sy in (-1, 1):
        for pz, half_z, half_x in [
            (0.165, 0.022, 0.0225),
            (FRAME_Z, 0.022, 0.0295)
        ]:
            # The local longitudinal axis points from the rail into the leg.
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
            solid_loft(rings, M_WELD)


# ---------------------------------------------------------------------------
# Punched, chamfered steel knee gussets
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
    # A pierced plate. The local vertical coordinate increases downwards.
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

    # A closed annular cross-section preserves the through-hole.
    for i in range(len(rings)):
        bridge(rings[i], rings[(i + 1) % len(rings)], M_BLUE, False)

    # Small fillet against the leg, on the exposed face of the brace.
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
# Rubber hook rail and its stainless mounting shoe
# ---------------------------------------------------------------------------

rail_origin = (RAIL_X, 0.0, 0.0)

shoe_profile = [
    (0.0015, WORK_Z),
    (0.0000, 0.9038),
    (0.0000, 0.9108),
    (0.0014, 0.9122)
]
shoe_rings = [
    rect_ring(rail_origin, AXIS_Z, 0.0275 - inset,
              0.670 - inset, 0.0095 - inset, height, 3)
    for inset, height in shoe_profile
]
solid_loft(shoe_rings, M_APRON, bottom=M_UNDER)

# Continuous moulded strip with recessed longitudinal relief grooves.
rubber_profile = [
    (0.0026, 0.9108),
    (0.0009, 0.9122),
    (0.0000, 0.9143),
    (0.0000, 0.9180),
    (0.0012, 0.9193),
    (0.0012, 0.9210),
    (0.0000, 0.9225),
    (0.0000, 0.9568),
    (0.0009, 0.9581),
    (0.0009, 0.9595),
    (0.0000, 0.9609),
    (0.0000, 0.9655),
    (0.0011, 0.9680),
    (0.0032, 0.9695),
    (0.0051, RAIL_Z)
]
rubber_rings = [
    rect_ring(rail_origin, AXIS_Z, 0.0275 - inset,
              0.670 - inset, 0.0098 - inset, height, 3)
    for inset, height in rubber_profile
]
rubber_shade = [True] * (len(rubber_rings) - 1)
rubber_shade[6] = False
solid_loft(rubber_rings, M_RUBBER, smooth=rubber_shade)

# Recessed through-fastenings between selected slot plates.
for py in (-0.60, -0.30, 0.0, 0.30):
    origin = (RAIL_X, py, 0.0)
    turned(origin, AXIS_Z,
           [(0.96955, 0.0082),
            (0.97095, 0.0082),
            (0.97145, 0.00745)],
           10, M_UNDER, 0.09, True)
    turned(origin, AXIS_Z,
           [(0.9712, 0.00585),
            (0.9751, 0.00585),
            (0.9758, 0.00495)],
           6, M_BRIGHT, random.uniform(0.0, PI / 3.0), False)

# Rounded terminal retaining nut. Its crown establishes the overall height.
end_origin = (RAIL_X, 0.641, 0.0)
turned(end_origin, AXIS_Z,
       [(0.9696, 0.0124),
        (0.9715, 0.0124),
        (0.9724, 0.0117)],
       12, M_APRON, 0.0, True)
turned(end_origin, AXIS_Z,
       [(0.97215, 0.0100),
        (0.9787, 0.0100),
        (0.9800, 0.0086)],
       6, M_ZINC, 0.19, False)
turned(end_origin, AXIS_Z,
       [(0.9794, 0.00815),
        (0.9817, 0.00795),
        (0.9845, 0.00685),
        (0.9866, 0.00495),
        (OVERALL_Z, 0.00220)],
       12, M_BRIGHT, 0.0, True)


# ---------------------------------------------------------------------------
# Thirteen laminated brass and steel slotted guide plates
# ---------------------------------------------------------------------------

# The narrow open throat has a rounded root and flared upper shoulders.
# Its outline is a single concave polygon extruded across the rubber strip.
plate_outline = [
    (-0.0235, 0.9683),
    (0.0235, 0.9683),
    (0.0254, 0.9705),
    (0.0254, 0.9836),
    (0.0245, 0.9858),
    (0.0220, PLATE_Z),
    (0.0090, PLATE_Z),
    (0.0071, 0.98635),
    (0.0030, 0.9804),
    (0.0030, 0.9772),
    (0.0021, 0.9751),
    (0.0000, 0.97425),
    (-0.0021, 0.9751),
    (-0.0030, 0.9772),
    (-0.0030, 0.9804),
    (-0.0071, 0.98635),
    (-0.0090, PLATE_Z),
    (-0.0220, PLATE_Z),
    (-0.0245, 0.9858),
    (-0.0254, 0.9836),
    (-0.0254, 0.9705)
]

plate_inset = inset_polygon(plate_outline, 0.00065)
plate_bevel = inset_polygon(plate_outline, 0.00102)

plate_locations = [
    -0.65, -0.55, -0.45, -0.35, -0.25, -0.15, -0.05,
    0.05, 0.15, 0.25, 0.35, 0.45, 0.55
]

for plate_index, py in enumerate(plate_locations):
    origin = (RAIL_X, py, 0.0)

    def plate_ring(points, thickness):
        return [vertex(local_point(origin, AXIS_FRONT,
                                   u, height, thickness))
                for u, height in points]

    rings = [
        plate_ring(plate_outline, -0.00300),
        plate_ring(plate_outline, -0.00060),
        plate_ring(plate_inset, -0.00025),
        plate_ring(plate_inset, 0.00255),
        plate_ring(plate_bevel, 0.00300)
    ]

    solid_loft(rings, M_BRASS,
               side_mats=[M_BRIGHT, M_BRIGHT, M_BRASS, M_BRASS],
               bottom=M_BRIGHT, top=M_BRASS, smooth=False)

    for dx in (-0.0165, 0.0165):
        # Slightly domed steel joining pins pass through both laminations.
        pin_origin = (RAIL_X + dx, py, 0.9783)
        turned(pin_origin, AXIS_FRONT,
               [(-0.00330, 0.00235),
                (0.00325, 0.00235),
                (0.00395, 0.00165)],
               7, M_BRIGHT, 0.15 + plate_index * 0.31, True)


# ---------------------------------------------------------------------------
# A few irregular, adhered fish scales in sheltered corners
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
        (0.91, WORK_Z + 0.000006, 0.0),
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

    solid_loft(rings, M_SCALE, smooth=True)


for scale_data in [
    (-0.4010, 0.6590, 0.0101, 0.0069, 0.56, 0.00021),
    (-0.3935, 0.6641, 0.0073, 0.0054, -0.91, 0.00017),
    (-0.4061, 0.6470, 0.0086, 0.0067, 1.81, 0.00023),
    (-0.3825, 0.6759, 0.0060, 0.0048, 0.14, 0.00016),
    (0.3652, -0.6255, 0.0096, 0.0066, -0.66, 0.00019),
    (0.3577, -0.6208, 0.0068, 0.0053, 0.99, 0.00018),
    (0.3624, -0.6021, 0.0057, 0.0045, -1.41, 0.00015),
    (-0.3982, -0.6295, 0.0081, 0.0051, -0.15, 0.00020)
]:
    fish_scale(*scale_data)


# ---------------------------------------------------------------------------
# Final mesh, material slots, paint masks and validation
# ---------------------------------------------------------------------------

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

# Every component has a closed boundary. Recalculate each separate shell and
# explicitly check its signed volume so even small fasteners face outwards.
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

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

# Preserve hard folds and machined faces while smoothing rolled profiles.
for e in bm.edges:
    if not e.is_manifold:
        raise RuntimeError("BaitTable contains an open mesh boundary")
    if len(e.link_faces) == 2:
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

# The table is already a single object with its origin at deck level.
obj = bpy.data.objects.new("BaitTable", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

# Check the actual geometry, independently of the nominal dimensions.
coords = [v.co for v in mesh.vertices]
xmin = min(p.x for p in coords)
xmax = max(p.x for p in coords)
ymin = min(p.y for p in coords)
ymax = max(p.y for p in coords)
zmin = min(p.z for p in coords)
zmax = max(p.z for p in coords)

tolerance = 0.000002
assert abs(xmin + 0.445) < tolerance
assert abs(xmax - 0.445) < tolerance
assert abs(ymin + 0.720) < tolerance
assert abs(ymax - 0.720) < tolerance
assert abs(zmin) < tolerance
assert abs(zmax - OVERALL_Z) < tolerance

# No low component may enter or cross the protected tub clearance.
for poly in mesh.polygons:
    points = [mesh.vertices[i].co for i in poly.vertices]
    if min(p.z for p in points) < 0.70 - tolerance:
        face_xmin = min(p.x for p in points)
        face_xmax = max(p.x for p in points)
        assert face_xmin >= 0.29 - tolerance or face_xmax <= -0.29 + tolerance

assert len(plate_locations) == 13
assert len(mesh.uv_layers) == 0
