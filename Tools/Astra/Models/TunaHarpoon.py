import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(42871)

# TunaHarpoon
# Construction coordinates are millimetres.
# Mesh positions, object origins and shader coordinates are metres.
# Forward -Y, up +Z, throwing-hand centre at the world origin.

PI = math.pi
TAU = 2.0 * PI
MM = 0.001

POLE_RADIUS = 15.0
POLE_SIDES = 20
SHANK_RADIUS = 6.0
SHANK_SIDES = 12
ROPE_RADIUS = 5.5
ROPE_SIDES = 8

BUTT_Y = 700.0
POLE_END_Y = -660.0
DART_TIP_Y = -1200.0
DART_SEAT_Y = -1125.0
DART_LENGTH = 95.0

GRIP_REAR = (130.0, -130.0)
GRIP_FORWARD = (-200.0, -440.0)
TIE_POSITIONS = (-550.0, 620.0)

ATLAS_NAME = "TunaHarpoon"
ATLAS_RESOLUTION = 2048

X_AXIS = Vector((1.0, 0.0, 0.0))
Y_AXIS = Vector((0.0, 1.0, 0.0))
Z_AXIS = Vector((0.0, 0.0, 1.0))


# ---------------------------------------------------------------------
# Procedural surface tools
# ---------------------------------------------------------------------

class Field:
    def __init__(self, surface, socket):
        self.s = surface
        self.socket = socket

    def __add__(self, other):
        return self.s.op('ADD', self, other)

    def __radd__(self, other):
        return self.s.op('ADD', other, self)

    def __sub__(self, other):
        return self.s.op('SUBTRACT', self, other)

    def __rsub__(self, other):
        return self.s.op('SUBTRACT', other, self)

    def __mul__(self, other):
        return self.s.op('MULTIPLY', self, other)

    def __rmul__(self, other):
        return self.s.op('MULTIPLY', other, self)

    def __truediv__(self, other):
        return self.s.op('DIVIDE', self, other)

    def __rtruediv__(self, other):
        return self.s.op('DIVIDE', other, self)

    def __neg__(self):
        return self.s.op('MULTIPLY', self, -1.0)

    def __abs__(self):
        return self.s.op('ABSOLUTE', self)

    def maximum(self, other):
        return self.s.op('MAXIMUM', self, other)

    def minimum(self, other):
        return self.s.op('MINIMUM', self, other)

    def clamp(self):
        return self.maximum(0.0).minimum(1.0)

    def smooth(self, lo, hi, a=0.0, b=1.0):
        return self.s.remap(self, lo, hi, a, b)


class Surface:
    def __init__(self, name, preview, metallic, roughness):
        self.mat = bpy.data.materials.new("Harpoon | " + name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)
        self.mat.metallic = metallic
        self.mat.roughness = roughness

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()

        self.rows = {}
        self.depths = {}
        self.metallic = metallic
        self.roughness = roughness

        self.position = self.attribute("rest_position_m")
        self.x, self.y, self.z = self.separate(self.position)

    def node(self, kind, column):
        n = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        n.location = (column * 210 - 3600, 1700 - row * 205)
        self.rows[column] = row + 1
        self.depths[n.as_pointer()] = column
        return n

    def raw(self, value):
        return value.socket if isinstance(value, Field) else value

    def depth(self, *values):
        d = 0
        for value in values:
            value = self.raw(value)
            if isinstance(value, bpy.types.NodeSocket):
                d = max(d, self.depths.get(value.node.as_pointer(), 0))
        return d + 1

    def connect(self, value, socket):
        value = self.raw(value)
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            socket.default_value = value

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", 0)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs["Vector"]

    def separate(self, vector):
        n = self.node("ShaderNodeSeparateXYZ", self.depth(vector))
        self.connect(vector, n.inputs[0])
        return tuple(Field(self, n.outputs[k]) for k in ("X", "Y", "Z"))

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath", self.depth(a, b))
        n.operation = operation
        self.connect(a, n.inputs[0])
        if b is not None:
            self.connect(b, n.inputs[1])
        return Field(self, n.outputs[0])

    def remap(self, value, lo, hi, a=0.0, b=1.0):
        n = self.node("ShaderNodeMapRange", self.depth(value))
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.connect(value, n.inputs["Value"])
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = a
        n.inputs["To Max"].default_value = b
        return Field(self, n.outputs[0])

    def mix(self, factor, a, b):
        n = self.node("ShaderNodeMix", self.depth(factor, a, b))
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.connect(factor, n.inputs[0])
        self.connect(a, n.inputs[6])
        self.connect(b, n.inputs[7])
        return n.outputs[2]

    def lerp(self, factor, a, b):
        return a + factor * (b - a)

    def vec(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ", self.depth(x, y, z))
        self.connect(x, n.inputs["X"])
        self.connect(y, n.inputs["Y"])
        self.connect(z, n.inputs["Z"])
        return n.outputs[0]

    def vop(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath", self.depth(a, b))
        n.operation = operation
        self.connect(a, n.inputs[0])
        self.connect(b, n.inputs[1])
        if operation in {'DISTANCE', 'DOT_PRODUCT'}:
            return Field(self, n.outputs["Value"])
        return n.outputs[0]

    def noise(self, scales, detail=1.0, rough=0.40,
              distortion=0.0, offset=None, vector=None):
        if vector is None:
            vector = self.position
        if offset is not None:
            vector = self.vop('ADD', vector, offset)
        vector = self.vop('MULTIPLY', vector, scales)

        n = self.node("ShaderNodeTexNoise", self.depth(vector))
        n.noise_dimensions = '3D'
        self.connect(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        if hasattr(n, "normalize"):
            n.normalize = True
        return Field(self, n.outputs["Fac"])

    def distance(self, point):
        return self.vop('DISTANCE', self.position, point)

    def patch(self, centre, dimensions):
        p = self.vop('SUBTRACT', self.position, centre)
        p = self.vop('MULTIPLY', p, tuple(1.0 / v for v in dimensions))
        d = self.vop('DISTANCE', p, (0.0, 0.0, 0.0))
        return d.smooth(0.06, 1.0, 1.0, 0.0)

    def patches(self, items):
        result = None
        for centre, dimensions in items:
            f = self.patch(centre, dimensions)
            result = f if result is None else result.maximum(f)
        return result

    def edge_distance(self, positions):
        result = None
        for p in positions:
            d = abs(self.y - p)
            result = d if result is None else result.minimum(d)
        return result

    def stroke(self, centre, direction, length, width):
        d = Vector(direction).normalized()
        p = self.vop('SUBTRACT', self.position, centre)
        along = self.vop('DOT_PRODUCT', p, tuple(d))
        axis = self.vec(along * d.x, along * d.y, along * d.z)
        perpendicular = self.vop('SUBTRACT', p, axis)
        radius = self.vop('DISTANCE', perpendicular, (0.0, 0.0, 0.0))
        end = abs(along).smooth(length * 0.26, length * 0.50, 1.0, 0.0)
        cross = radius.smooth(width * 0.14, width, 1.0, 0.0)
        return cross * end

    def strokes(self, items):
        result = None
        for centre, direction, length, width in items:
            f = self.stroke(centre, direction, length, width)
            result = f if result is None else result.maximum(f)
        return result

    def angle(self):
        return self.op('ARCTAN2', self.z, self.x)

    def cylindrical_line(self, angle, y, radius,
                         length, slope, width, wander=None):
        c = math.cos(angle)
        sn = math.sin(angle)
        local_angle = self.op(
            'ARCTAN2',
            self.z * c - self.x * sn,
            self.x * c + self.z * sn
        )
        u = local_angle * radius
        v = self.y - y
        if wander is not None:
            u = u + wander
        return (
            abs(u - v * slope).smooth(width * 0.15, width, 1.0, 0.0) *
            abs(v).smooth(length * 0.28, length * 0.50, 1.0, 0.0)
        )

    def winding(self, pitch, drift, phase_offset, handedness=1.0):
        phase = (
            self.y / pitch +
            self.angle() * (handedness / TAU) +
            drift + phase_offset
        )
        wave = self.op('COSINE', phase * TAU)
        fraction = self.op('FRACT', phase + 0.5)
        distance = abs(fraction - 0.5) * 2.0
        arc = self.op('SQRT', (1.0 - distance * distance).maximum(0.0))
        crown = arc * 0.71 + (wave * 0.5 + 0.5) * 0.29
        return phase, fraction, wave, crown

    def finish(self, color, roughness=None, metallic=None,
               height=None, strength=0.35, distance=0.0003):
        if roughness is None:
            roughness = self.roughness
        if metallic is None:
            metallic = self.metallic
        if isinstance(roughness, Field):
            roughness = roughness.clamp()
        if isinstance(metallic, Field):
            metallic = metallic.clamp()

        d = self.depth(color, roughness, metallic, height)
        bsdf = self.node("ShaderNodeBsdfPrincipled", d + 1)
        output = self.node("ShaderNodeOutputMaterial", d + 2)
        self.connect(color, bsdf.inputs["Base Color"])
        self.connect(roughness, bsdf.inputs["Roughness"])
        self.connect(metallic, bsdf.inputs["Metallic"])

        if height is not None:
            bump = self.node("ShaderNodeBump", d)
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.connect(height, bump.inputs["Height"])
            self.connect(bump.outputs["Normal"], bsdf.inputs["Normal"])

        self.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
        return self.mat


# ---------------------------------------------------------------------
# Yellowed glass-fibre shaft with exposed rovings and rail damage
# ---------------------------------------------------------------------

def make_fibreglass():
    s = Surface("Weathered ivory fibreglass", (0.46, 0.403, 0.274), 0.0, 0.64)

    oxidation = s.noise(
        (27, 3.8, 32), 1.4, 0.43, 0.09, (0.183, -0.27, 0.091)
    )
    weather = s.noise(
        (71, 16, 66), 1.25, 0.43, 0.12, (0.27, -0.086, -0.15)
    )
    dirt = s.noise(
        (176, 69, 163), 1.15, 0.40, 0.10, (-0.083, 0.176, 0.219)
    )
    resin = s.noise(
        (378, 171, 354), 0.7, 0.38, 0.04, (0.024, 0.179, -0.026)
    )

    drift_x = s.noise((28, 5.8, 24), 0.65, 0.35, 0.03, (0.31, -0.24, 0.087))
    drift_z = s.noise((21, 6.1, 22), 0.65, 0.35, 0.03, (-0.13, 0.216, 0.042))

    fibre_position = s.vec(
        s.x + (drift_x - 0.5) * 0.00075,
        s.y,
        s.z + (drift_z - 0.5) * 0.00088
    )

    bundles = s.noise(
        (147, 5.2, 151), 0.60, 0.34, 0.025,
        (-0.056, 0.16, 0.132), fibre_position
    )
    rovings = s.noise(
        (375, 6.3, 393), 0.48, 0.34, 0.017,
        (0.042, -0.051, 0.013), fibre_position
    )
    filaments = s.noise(
        (694, 10, 658), 0.30, 0.32, 0.012,
        (-0.031, 0.037, 0.083), fibre_position
    )

    base = s.mix(
        oxidation.smooth(0.29, 0.70),
        (0.325, 0.273, 0.159),
        (0.601, 0.555, 0.411)
    )
    yellowed = s.mix(
        weather.smooth(0.28, 0.71),
        (0.266, 0.207, 0.094),
        (0.563, 0.458, 0.244)
    )
    base = s.mix(
        oxidation.smooth(0.33, 0.69, 0.12, 0.48),
        base, yellowed
    )

    chalk = (
        weather.smooth(0.47, 0.68) *
        dirt.smooth(0.28, 0.67, 0.16, 0.48)
    )
    base = s.mix(chalk, base, (0.690, 0.665, 0.565))

    bright = (
        rovings.smooth(0.48, 0.655) *
        bundles.smooth(0.28, 0.68, 0.28, 0.90)
    )
    dark = (
        rovings.smooth(0.31, 0.475, 0.54, 0.0) *
        bundles.smooth(0.25, 0.70, 0.43, 1.0)
    )

    base = s.mix(bright * 0.64, base, (0.760, 0.730, 0.603))
    base = s.mix(dark, base, (0.147, 0.124, 0.074))
    base = s.mix(
        filaments.smooth(0.495, 0.66, 0.0, 0.27),
        base, (0.786, 0.764, 0.672)
    )

    rail = s.patches([
        ((0.0105, 0.410, -0.0100), (0.014, 0.148, 0.012)),
        ((0.0048, 0.184, -0.0138), (0.011, 0.056, 0.008)),
        ((-0.0114, 0.590, -0.0090), (0.010, 0.079, 0.009)),
        ((0.0136, -0.491, -0.0044), (0.011, 0.088, 0.015)),
        ((-0.0040, -0.165, 0.0138), (0.012, 0.032, 0.008)),
        ((-0.0139, 0.279, 0.0030), (0.009, 0.065, 0.011)),
        ((-0.0138, -0.515, 0.0035), (0.009, 0.081, 0.013)),
        ((0.0062, -0.568, 0.0133), (0.010, 0.046, 0.007))
    ])

    rubbed = s.mix(
        rovings.smooth(0.34, 0.67),
        (0.158, 0.164, 0.151), (0.532, 0.536, 0.491)
    )
    rail_mask = rail * weather.smooth(0.23, 0.69, 0.58, 1.0)
    base = s.mix(rail_mask * 0.89, base, rubbed)

    transfer = (
        rail * bundles.smooth(0.36, 0.62) *
        dirt.smooth(0.30, 0.64, 0.34, 0.95)
    )
    base = s.mix(transfer, base, (0.050, 0.058, 0.055))

    wander = (resin - 0.5) * 0.00025
    scratch = None

    for angle, y, length, slope, width in (
        (-0.77, 0.435, 0.122, 0.047, 0.00093),
        (-1.29, 0.212, 0.064, -0.071, 0.00074),
        (-2.62, 0.561, 0.083, 0.057, 0.00092),
        (0.18, -0.483, 0.054, 0.084, 0.00077),
        (2.15, -0.167, 0.047, -0.103, 0.00070),
        (1.84, 0.374, 0.091, 0.071, 0.00079),
        (0.53, -0.548, 0.038, -0.097, 0.00087),
        (2.94, 0.318, 0.079, 0.069, 0.00068),
        (-1.09, 0.524, 0.037, -0.13, 0.00081),
        (0.54, 0.250, 0.118, 0.043, 0.00086),
        (-2.34, -0.565, 0.067, 0.047, 0.00078),
        (2.89, -0.523, 0.101, -0.027, 0.00087),
        (1.33, -0.509, 0.083, 0.019, 0.00069),
        (-0.21, -0.164, 0.046, 0.046, 0.00082)
    ):
        f = s.cylindrical_line(
            angle, y, 0.015, length, slope, width, wander
        )
        scratch = f if scratch is None else scratch.maximum(f)

    scratch = scratch * resin.smooth(0.20, 0.69, 0.58, 1.0)
    base = s.mix(scratch * 0.93, base, (0.757, 0.744, 0.647))

    rub_lines = s.strokes([
        ((0.0139, -0.505, -0.0052), (0.015, 1.0, 0.042), 0.093, 0.0017),
        ((-0.0134, 0.505, -0.0067), (0.018, 1.0, -0.035), 0.106, 0.0014),
        ((0.0076, 0.353, -0.0128), (-0.057, 1.0, -0.032), 0.141, 0.0016),
        ((-0.0145, 0.276, 0.0034), (-0.014, 1.0, -0.061), 0.052, 0.0015),
        ((-0.0080, -0.164, 0.0126), (0.081, 1.0, 0.048), 0.032, 0.0011)
    ])
    base = s.mix(
        rub_lines * dirt.smooth(0.25, 0.68, 0.42, 0.86),
        base, (0.074, 0.081, 0.076)
    )

    damage = s.patches([
        ((-0.0138, -0.512, -0.0054), (0.006, 0.012, 0.005)),
        ((0.0055, 0.154, 0.0137), (0.009, 0.010, 0.004)),
        ((0.0121, 0.573, -0.0084), (0.005, 0.019, 0.006)),
        ((-0.0091, 0.439, 0.0115), (0.006, 0.014, 0.006)),
        ((0.0147, 0.272, -0.0020), (0.005, 0.008, 0.007)),
        ((-0.0141, 0.390, 0.0042), (0.005, 0.023, 0.007)),
        ((0.0029, -0.581, -0.0145), (0.008, 0.012, 0.005))
    ])
    damage = damage * resin.smooth(0.34, 0.64, 0.31, 1.0)

    laminate = s.mix(
        rovings.smooth(0.29, 0.67),
        (0.114, 0.095, 0.045), (0.446, 0.385, 0.245)
    )
    base = s.mix(damage, base, laminate)

    edge = s.edge_distance((
        0.661, 0.130, -0.130, -0.200, -0.440,
        -0.605, -0.550, 0.620
    ))
    contact = edge.smooth(0.001, 0.034, 1.0, 0.0)
    immediate = edge.smooth(0.0003, 0.009, 1.0, 0.0)

    grime = (
        contact * weather.smooth(0.27, 0.68, 0.25, 0.83) *
        dirt.smooth(0.22, 0.69, 0.52, 1.0)
    )
    grime = grime.maximum(
        immediate * dirt.smooth(0.27, 0.63, 0.38, 0.91)
    )

    line_contact = (
        s.z.smooth(-0.0148, -0.0100, 1.0, 0.0) *
        abs(s.x).smooth(0.0005, 0.0065, 1.0, 0.0)
    )
    grime = grime.maximum(line_contact * dirt * 0.67)
    base = s.mix(grime, base, (0.037, 0.032, 0.021))

    salt = (
        immediate * resin.smooth(0.44, 0.67, 0.0, 0.75) *
        weather.smooth(0.24, 0.65, 0.34, 1.0)
    )
    salt = salt.maximum(damage * dirt.smooth(0.48, 0.68, 0.0, 0.46))
    base = s.mix(salt, base, (0.695, 0.683, 0.611))

    tea = (
        abs(s.y + 0.605).smooth(0.001, 0.028, 1.0, 0.0) *
        weather.smooth(0.31, 0.67, 0.12, 0.67)
    )
    base = s.mix(tea, base, (0.146, 0.074, 0.028))

    rough = weather.smooth(0.25, 0.75, 0.54, 0.70)
    rough = rough + chalk * 0.09 + rail_mask * 0.12
    rough = rough + damage * 0.12 - grime * 0.11
    rough = rough - transfer * 0.09 + salt * 0.13

    height = (
        rovings * 0.35 + filaments * 0.17 +
        bundles * 0.12 + resin * 0.12 + weather * 0.05
    )
    height = height + rail * (rovings - 0.5) * 0.31
    height = height - scratch * 0.76 - damage * 0.81
    height = height - rub_lines * 0.29 + salt * 0.29

    return s.finish(
        base, rough, height=height,
        strength=0.49, distance=0.00038
    )


def make_cut_glass():
    s = Surface("Sealed cut laminate", (0.30, 0.264, 0.169), 0.0, 0.57)
    glass = s.noise((491, 117, 470), 0.62, 0.38, 0.04)
    resin = s.noise((138, 73, 151), 0.95, 0.40, 0.07)
    base = s.mix(
        resin.smooth(0.26, 0.71),
        (0.219, 0.183, 0.112), (0.414, 0.358, 0.231)
    )
    base = s.mix(glass.smooth(0.43, 0.68, 0.0, 0.24),
                 base, (0.608, 0.568, 0.431))
    return s.finish(
        base, 0.48 + resin * 0.16,
        height=glass * 0.31 + resin * 0.10,
        strength=0.41, distance=0.00024
    )


# ---------------------------------------------------------------------
# Wound black fishing cord
# ---------------------------------------------------------------------

def make_grip():
    s = Surface("Worn wound black cord", (0.023, 0.026, 0.025), 0.0, 0.62)

    wear = s.noise((26, 11, 31), 1.35, 0.43, 0.12, (-0.37, 0.15, 0.235))
    slow = s.noise((12, 6.3, 13), 0.75, 0.36, 0.035, (0.51, -0.24, 0.19))
    variation = s.noise((14, 33, 16), 0.60, 0.34, 0.025, (0.177, -0.09, 0.043))
    yarn = s.noise((346, 182, 333), 0.65, 0.37, 0.06, (-0.13, 0.27, 0.072))
    dirt = s.noise((112, 61, 107), 1.15, 0.42, 0.13, (0.14, 0.059, -0.133))
    torn = s.noise((284, 73, 258), 0.75, 0.37, 0.085, (0.18, 0.22, -0.12))

    drift = (slow - 0.5) * 0.42 + (variation - 0.5) * 0.125
    phase, fraction, wave, crown = s.winding(0.00565, drift, 0.17)
    valley = wave.smooth(-0.995, -0.52, 1.0, 0.0)
    overlap = (
        fraction.smooth(0.045, 0.19) *
        fraction.smooth(0.19, 0.43, 1.0, 0.0)
    )
    turn_pressure = s.noise((10, 79, 12), 0.60, 0.37, 0.025, (-0.08, 0.057, 0.19))
    angle = s.angle()

    twist = s.op(
        'SINE', phase * (TAU * 2.0) + angle * 9.0 + (yarn - 0.5) * 1.1
    ).smooth(-0.92, 0.91)
    fine = s.noise((217, 469, 203), 0.55, 0.35, 0.06, (-0.053, -0.14, 0.08))
    fibres = yarn * 0.55 + fine * 0.31 + twist * 0.14

    rear = 0.130 - abs(s.y)
    forward = 0.120 - abs(s.y + 0.320)
    edge_signed = rear.maximum(forward)
    slant = s.op('SINE', angle + s.y * 8.7)
    edge_signed = (
        edge_signed + slant * 0.0011 +
        (torn - 0.5) * 0.0034 + (slow - 0.5) * 0.0018
    )

    edge = abs(edge_signed)
    cord_mask = edge_signed.smooth(-0.0019, 0.0013)

    palm_side = (
        s.z * 31.0 - s.x * 18.0 + (slow - 0.5) * 0.31
    ).smooth(-0.62, 0.48, 0.43, 1.0)

    pressure = (
        edge_signed.smooth(0.012, 0.082) *
        wear.smooth(0.20, 0.68, 0.47, 1.0) * palm_side
    )
    hot_spots = s.patches([
        ((0.0123, -0.034, 0.0091), (0.018, 0.069, 0.016)),
        ((-0.0078, 0.043, 0.0140), (0.016, 0.051, 0.012)),
        ((0.0126, -0.304, 0.0089), (0.017, 0.068, 0.016)),
        ((-0.0132, -0.351, -0.0060), (0.014, 0.048, 0.013)),
        ((0.0084, -0.390, -0.0140), (0.015, 0.031, 0.011))
    ])
    pressure = pressure.maximum(
        hot_spots * wear.smooth(0.23, 0.68, 0.56, 1.0)
    )
    flattened = pressure * turn_pressure.smooth(0.29, 0.67, 0.34, 1.0)

    base = s.mix(
        fibres.smooth(0.28, 0.70),
        (0.0041, 0.0050, 0.0051),
        (0.024, 0.028, 0.027)
    )
    base = s.mix(crown * 0.46, base, (0.041, 0.044, 0.041))
    base = s.mix(overlap * 0.22, base, (0.057, 0.055, 0.047))
    base = s.mix(valley * 0.89, base, (0.0021, 0.0024, 0.0023))

    burnished = s.mix(
        fibres.smooth(0.28, 0.69),
        (0.034, 0.038, 0.039), (0.111, 0.116, 0.109)
    )
    base = s.mix(
        pressure * (0.67 - valley * 0.41) +
        flattened * crown * 0.25, base, burnished
    )

    dry_rub = (
        torn.smooth(0.50, 0.72) *
        wear.smooth(0.34, 0.68, 0.0, 0.40) * crown
    )
    base = s.mix(dry_rub, base, (0.129, 0.119, 0.098))

    edge_band = edge.smooth(0.001, 0.018, 1.0, 0.0)
    trapped_dirt = (
        (valley * 0.39).maximum(edge_band) *
        dirt.smooth(0.29, 0.67, 0.11, 0.77)
    )
    base = s.mix(trapped_dirt, base, (0.024, 0.018, 0.011))

    damaged_end = s.patch(
        (0.0098, -0.437, 0.0111), (0.025, 0.031, 0.023)
    )
    end_wear = edge.smooth(0.0003, 0.0125, 1.0, 0.0)
    fray = end_wear * torn.smooth(0.28, 0.68, 0.13, 1.0) * damaged_end

    yarn_ends = s.mix(
        fibres.smooth(0.27, 0.69),
        (0.054, 0.050, 0.041), (0.295, 0.259, 0.194)
    )
    base = s.mix(fray, base, yarn_ends)

    loose = s.strokes([
        ((0.0103, -0.4355, 0.0132), (0.19, 1.0, -0.14), 0.012, 0.00085),
        ((0.0143, -0.4350, 0.0087), (-0.14, 1.0, 0.23), 0.009, 0.00081),
        ((0.0066, -0.4340, 0.0155), (-0.24, 1.0, 0.095), 0.014, 0.00086)
    ])
    base = s.mix(loose * 0.76, base, (0.210, 0.188, 0.140))

    salt = (
        edge_band * yarn.smooth(0.45, 0.71) *
        dirt.smooth(0.38, 0.69, 0.0, 0.39)
    )
    base = s.mix(salt, base, (0.351, 0.338, 0.283))

    glue = (
        end_wear * dirt.smooth(0.43, 0.70) *
        wear.smooth(0.25, 0.68, 0.17, 0.61)
    )
    base = s.mix(glue, base, (0.095, 0.065, 0.029))

    exposed = s.mix(
        torn.smooth(0.28, 0.71),
        (0.124, 0.106, 0.063), (0.380, 0.333, 0.211)
    )
    base = s.mix(cord_mask, exposed, base)

    rough = yarn.smooth(0.25, 0.74, 0.62, 0.79)
    rough = rough - pressure * 0.25 - flattened * 0.24
    rough = rough + valley * 0.105 + fray * 0.13
    rough = rough - glue * 0.20 + salt * 0.09
    rough = s.lerp(cord_mask, 0.68, rough)

    height = crown * 0.93 + overlap * 0.15 - valley * 0.13
    height = height * (1.0 - pressure * 0.14 - flattened * 0.36)
    height = height + (fibres - 0.5) * (0.23 - pressure * 0.11)
    height = height + fray * 0.55 + loose * 0.47 + salt * 0.14 + glue * 0.13

    return s.finish(
        base, rough, height=height * cord_mask,
        strength=0.36, distance=0.00124
    )


def make_rubber():
    s = Surface("Scuffed black rubber", (0.017, 0.020, 0.019), 0.0, 0.61)

    rubber = s.noise((247, 206, 234), 0.80, 0.39, 0.08)
    wear = s.noise((49, 33, 53), 1.3, 0.42, 0.16, (0.14, -0.11, 0.28))
    abrasion = s.noise((187, 103, 163), 0.85, 0.40, 0.10, (-0.08, 0.045, 0.19))

    base = s.mix(
        rubber.smooth(0.28, 0.72),
        (0.0045, 0.0057, 0.0060), (0.026, 0.029, 0.028)
    )

    radius = s.op('SQRT', s.x * s.x + s.z * s.z)
    end = s.y.smooth(0.685, 0.699)
    rim = end * radius.smooth(0.007, 0.0165, 0.15, 1.0)
    lip = abs(s.y - 0.665).smooth(0.0003, 0.005, 1.0, 0.0)
    worn = rim.maximum(lip * 0.73) * wear.smooth(0.25, 0.68, 0.18, 0.98)

    edge_rubber = s.mix(
        abrasion.smooth(0.29, 0.69),
        (0.053, 0.055, 0.052), (0.141, 0.140, 0.126)
    )
    base = s.mix(worn, base, edge_rubber)

    scuffs = s.strokes([
        ((0.0091, 0.6993, -0.0081), (0.56, -0.04, 0.83), 0.016, 0.0017),
        ((-0.0128, 0.6988, 0.0068), (0.35, 0.13, 0.91), 0.013, 0.0016),
        ((0.0172, 0.6860, -0.0052), (-0.09, 0.96, -0.25), 0.021, 0.0018),
        ((-0.0120, 0.6650, -0.0141), (0.64, 0.59, -0.53), 0.009, 0.0015),
        ((0.0032, 0.6999, 0.0067), (0.83, 0.0, -0.36), 0.012, 0.0016),
        ((-0.0174, 0.6921, -0.0048), (-0.08, 0.92, 0.27), 0.010, 0.0017)
    ])
    scuffs = scuffs * abrasion.smooth(0.20, 0.70, 0.51, 1.0)
    base = s.mix(scuffs * 0.89, base, (0.194, 0.184, 0.158))

    staining = abrasion.smooth(0.45, 0.72) * wear.smooth(0.32, 0.68, 0.04, 0.36)
    base = s.mix(staining, base, (0.106, 0.100, 0.081))

    recess = abs(s.y - 0.669).smooth(0.0003, 0.0037, 1.0, 0.0)
    seat = s.y.smooth(0.661, 0.665, 1.0, 0.0)
    salt = seat.maximum(recess * 0.81) * rubber.smooth(0.43, 0.69, 0.0, 0.55)
    base = s.mix(salt, base, (0.363, 0.348, 0.296))

    rough = rubber.smooth(0.25, 0.72, 0.49, 0.66)
    rough = rough + worn * 0.15 - scuffs * 0.11 + salt * 0.16
    height = rubber * 0.26 - scuffs * 0.65 + salt * 0.26 - staining * 0.11

    return s.finish(
        base, rough, height=height,
        strength=0.43, distance=0.00036
    )


# ---------------------------------------------------------------------
# Galvanised metal, local corrosion and ground steel
# ---------------------------------------------------------------------

def make_galvanised(rivet=False):
    s = Surface(
        "Low-domed peened rivets" if rivet else "Straight galvanised ferrule",
        (0.302, 0.318, 0.320), 0.95, 0.54
    )

    zinc = s.noise((238, 213, 247), 0.85, 0.40, 0.045, (0.027, 0.116, -0.193))
    bloom = s.noise((84, 69, 92), 1.0, 0.40, 0.07, (-0.081, 0.230, 0.107))
    grain = s.noise((690, 587, 711), 0.43, 0.36, 0.02, (0.131, -0.052, 0.037))
    oxide = s.noise((327, 271, 286), 0.9, 0.42, 0.09, (-0.013, -0.073, 0.245))

    p = s.vop('MULTIPLY', s.position, (332, 311, 347))
    cells = s.node("ShaderNodeTexVoronoi", s.depth(p))
    cells.voronoi_dimensions = '3D'
    cells.feature = 'F1'
    cells.distance = 'EUCLIDEAN'
    s.connect(p, cells.inputs["Vector"])
    cells.inputs["Scale"].default_value = 1.0
    cells.inputs["Randomness"].default_value = 0.93
    facets = s.separate(cells.outputs["Color"])[0]

    base = s.mix(
        zinc.smooth(0.25, 0.75),
        (0.247, 0.263, 0.272), (0.349, 0.365, 0.363)
    )
    spangle = s.mix(
        facets, (0.251, 0.269, 0.273), (0.375, 0.391, 0.384)
    )
    base = s.mix(0.18 + bloom * 0.17, base, spangle)

    turning = s.noise((58, 910, 62), 0.28, 0.32, 0.014, (-0.04, 0.024, 0.037))
    scrape = s.noise((626, 36, 581), 0.5, 0.35, 0.02, (0.103, -0.21, 0.174))

    wear_side = (
        (s.x * 49.0 + s.z * 17.0).smooth(0.28, 0.88) *
        bloom.smooth(0.27, 0.68, 0.34, 1.0)
    )
    wear_side = wear_side * scrape.smooth(0.25, 0.66, 0.19, 0.93)

    scores = s.strokes([
        ((0.0171, -0.636, 0.0026), (-0.035, 1, 0.075), 0.044, 0.00069),
        ((-0.0152, -0.626, 0.0081), (0.112, 1, 0.223), 0.019, 0.00076),
        ((0.0046, -0.646, 0.0166), (-0.21, 1, 0.046), 0.028, 0.00064),
        ((-0.0081, -0.668, 0.0151), (0.26, 1, 0.15), 0.013, 0.00074),
        ((0.0093, -0.633, -0.0144), (-0.10, 1, -0.069), 0.028, 0.00065),
        ((0.0164, -0.657, 0.0053), (-0.09, 1, 0.16), 0.023, 0.00072)
    ])

    edge = s.edge_distance((-0.605, -0.6065, -0.675, -0.695))
    rim = edge.smooth(0.0002, 0.0028, 1.0, 0.0)

    pin_dist = None
    for yy in (-0.622, -0.657):
        for xx in (-0.0175, 0.0175):
            d = s.distance((xx, yy, 0.0))
            pin_dist = d if pin_dist is None else pin_dist.minimum(d)

    seat = abs(pin_dist - 0.00335).smooth(0.0002, 0.0016, 1.0, 0.0)
    bright = wear_side.maximum(scores * 0.91)
    bright = bright.maximum(rim * grain.smooth(0.26, 0.68, 0.10, 0.55))

    if rivet:
        bright = bright.maximum(grain.smooth(0.28, 0.70, 0.16, 0.57))

    base = s.mix(bright, base, (0.493, 0.512, 0.508))

    welding = abs(s.y + 0.695).smooth(0.001, 0.014, 1.0, 0.0)
    rope_contact = (
        abs(s.x).smooth(0.0007, 0.0059, 1.0, 0.0) *
        s.z.smooth(-0.012, -0.004, 1.0, 0.0)
    )
    tea_zone = welding.maximum(seat).maximum(rim * 0.34)
    tea_zone = tea_zone.maximum(rope_contact * 0.72)

    tea = (
        tea_zone * oxide.smooth(0.30, 0.66, 0.21, 0.96) *
        bloom.smooth(0.20, 0.69, 0.56, 1.0)
    )
    tea_color = s.mix(
        oxide.smooth(0.32, 0.68),
        (0.041, 0.021, 0.009), (0.236, 0.101, 0.031)
    )
    base = s.mix(tea, base, tea_color)

    dark_seat = seat * oxide.smooth(0.27, 0.61, 0.26, 0.78)
    base = s.mix(dark_seat, base, (0.033, 0.024, 0.015))

    white_rust = (
        (rim * 0.60).maximum(seat * 0.73).maximum(bloom * 0.22) *
        grain.smooth(0.49, 0.67) * zinc.smooth(0.29, 0.67)
    )
    base = s.mix(white_rust, base, (0.632, 0.643, 0.586))

    rough = zinc.smooth(0.24, 0.74, 0.48, 0.59)
    rough = rough - bright * 0.14 + tea * 0.18 + white_rust * 0.17
    metallic = (0.97 - tea * 0.69) * (1.0 - white_rust * 0.88)
    metallic = metallic * (1.0 - dark_seat * 0.39)

    height = (
        grain * 0.24 + facets * 0.071 + turning * 0.13 -
        scores * 0.64 + tea * 0.26 + white_rust * 0.43 -
        dark_seat * 0.36
    )
    return s.finish(base, rough, metallic, height, 0.48, 0.00024)


def make_shank():
    s = Surface("Dull galvanised shank", (0.292, 0.308, 0.312), 0.95, 0.53)

    satin = s.noise((146, 32, 152), 0.85, 0.38, 0.05, (0.025, -0.019, 0.074))
    brush = s.noise((708, 16, 677), 0.40, 0.34, 0.018, (0.093, 0.054, -0.071))
    oxide = s.noise((224, 103, 216), 1.0, 0.41, 0.09, (0.148, -0.094, 0.186))
    crust = s.noise((618, 488, 594), 0.52, 0.36, 0.04, (0.083, -0.038, 0.057))
    wear = s.noise((92, 29, 104), 0.9, 0.41, 0.08, (-0.072, 0.042, 0.139))

    steel = s.mix(
        satin.smooth(0.25, 0.74),
        (0.242, 0.258, 0.266), (0.336, 0.352, 0.357)
    )
    steel = s.mix(
        brush.smooth(0.30, 0.70, 0.04, 0.23),
        steel, (0.387, 0.401, 0.404)
    )

    scratch_a = s.vec(s.x + s.y * 0.027, s.y, s.z - s.y * 0.016)
    scratch_b = s.vec(s.x - s.y * 0.094, s.y, s.z + s.y * 0.071)
    scratch_c = s.vec(s.x + s.y * 0.188, s.y, s.z - s.y * 0.131)

    groove_a = s.noise(
        (716, 21, 652), 0.36, 0.34, 0.016,
        (0.023, -0.041, 0.061), scratch_a
    )
    groove_b = s.noise(
        (597, 37, 651), 0.37, 0.34, 0.019,
        (-0.067, 0.113, 0.078), scratch_b
    )
    groove_c = s.noise(
        (611, 61, 556), 0.34, 0.34, 0.021,
        (0.144, -0.026, -0.084), scratch_c
    )

    score_a = groove_a.smooth(0.54, 0.675) * wear.smooth(0.27, 0.66, 0.23, 0.95)
    score_b = groove_b.smooth(0.57, 0.694) * satin.smooth(0.31, 0.70, 0.12, 0.78)
    score_c = groove_c.smooth(0.59, 0.70) * wear.smooth(0.28, 0.69, 0.68, 0.07)
    crossing = score_a.maximum(score_b).maximum(score_c)

    shoulder = (
        groove_a.smooth(0.45, 0.54) *
        groove_a.smooth(0.54, 0.63, 1.0, 0.0) *
        wear.smooth(0.31, 0.68, 0.15, 0.55)
    )
    steel = s.mix(crossing * 0.63, steel, (0.137, 0.153, 0.157))
    steel = s.mix(shoulder * 0.48, steel, (0.468, 0.481, 0.482))

    individual = s.strokes([
        ((0.0055, -0.759, 0.0020), (-0.012, 1, 0.029), 0.071, 0.00068),
        ((-0.0046, -0.886, -0.0036), (0.026, 1, -0.032), 0.047, 0.00062),
        ((0.0027, -0.948, 0.0052), (0.063, 1, -0.031), 0.044, 0.00072),
        ((0.0059, -1.009, -0.0004), (0.003, 1, 0.027), 0.064, 0.00059),
        ((-0.0035, -1.073, 0.0047), (0.042, 1, 0.032), 0.039, 0.00062),
        ((0.0043, -0.818, -0.0040), (0.032, 1, 0.036), 0.051, 0.00061),
        ((0.0050, -0.911, 0.0030), (0.16, 1, -0.26), 0.013, 0.00067),
        ((-0.0058, -0.793, 0.0006), (0.05, 1, 0.32), 0.012, 0.00061)
    ])
    individual = individual * wear.smooth(0.22, 0.70, 0.53, 1.0)
    steel = s.mix(individual * 0.69, steel, (0.481, 0.497, 0.499))

    nicks = s.patches([
        ((0.0058, -0.744, -0.0008), (0.0011, 0.0017, 0.0013)),
        ((-0.0033, -0.857, 0.0049), (0.0012, 0.0022, 0.0011)),
        ((0.0012, -0.974, 0.0058), (0.0015, 0.0012, 0.0010)),
        ((-0.0057, -1.061, -0.0014), (0.0012, 0.0018, 0.0013)),
        ((0.0044, -0.831, -0.0038), (0.0010, 0.0016, 0.0013))
    ])
    nicks = nicks * crust.smooth(0.22, 0.69, 0.55, 1.0)
    steel = s.mix(nicks * 0.84, steel, (0.084, 0.087, 0.079))

    root = abs(s.y + 0.697).smooth(0.001, 0.046, 1.0, 0.0)
    underneath = (
        s.z.smooth(-0.0058, -0.0028, 1.0, 0.0) *
        abs(s.x).smooth(0.0007, 0.0047, 1.0, 0.0)
    )
    tea_zone = root.maximum(underneath * wear.smooth(0.26, 0.68, 0.21, 0.81))
    tea_zone = tea_zone.maximum(nicks * 0.65)
    tea = (
        tea_zone * oxide.smooth(0.27, 0.68, 0.19, 0.91) *
        satin.smooth(0.20, 0.71, 0.64, 1.0)
    )
    tea_color = s.mix(
        oxide.smooth(0.30, 0.71),
        (0.066, 0.033, 0.012), (0.232, 0.116, 0.037)
    )
    steel = s.mix(tea, steel, tea_color)

    salt_zone = s.patches([
        ((0.0021, -0.718, 0.0054), (0.006, 0.015, 0.009)),
        ((-0.0025, -0.838, -0.0050), (0.006, 0.012, 0.009)),
        ((0.0031, -0.983, 0.0041), (0.006, 0.017, 0.006)),
        ((-0.0022, -1.026, -0.0051), (0.006, 0.012, 0.006)),
        ((0.0037, -0.763, -0.0046), (0.005, 0.009, 0.005))
    ]).maximum(root * 0.78).maximum(underneath * 0.37)

    salt = (
        salt_zone * crust.smooth(0.43, 0.66) *
        oxide.smooth(0.23, 0.66, 0.39, 0.94)
    )
    steel = s.mix(salt, steel, (0.648, 0.659, 0.604))

    ground = s.y.smooth(-1.104, -1.099, 1.0, 0.0)
    file_pos = s.vec(s.x, s.y + s.x * 0.35 - s.z * 0.21, s.z)
    file_mark = s.noise(
        (72, 861, 70), 0.30, 0.32, 0.015,
        (0.031, -0.071, 0.014), file_pos
    )

    cuts = file_mark.smooth(0.49, 0.67) * wear.smooth(0.25, 0.73, 0.35, 1.0)
    bright = s.mix(
        brush.smooth(0.25, 0.72),
        (0.282, 0.306, 0.319), (0.405, 0.424, 0.431)
    )
    bright = s.mix(cuts * 0.53, bright, (0.198, 0.216, 0.224))
    seat = abs(s.y + 1.125).smooth(0.002, 0.014, 1.0, 0.0)
    bright = s.mix(seat * 0.29, bright, (0.458, 0.474, 0.477))
    steel = s.mix(ground, steel, bright)

    rough = brush.smooth(0.24, 0.74, 0.474, 0.561)
    rough = rough + crossing * 0.034 - shoulder * 0.023
    rough = rough - individual * 0.022 + tea * 0.045 + salt * 0.054
    rough = rough + nicks * 0.037
    rough = s.lerp(ground, rough, 0.471 + cuts * 0.074 - seat * 0.016)
    rough = rough.maximum(0.45).minimum(0.60)

    metallic = (0.97 - tea * 0.69) * (1.0 - salt * 0.95)
    metallic = s.lerp(ground, metallic, 0.97)

    height = brush * 0.23 - crossing * 0.47 + shoulder * 0.16
    height = height - individual * 0.57 + tea * 0.24 + salt * 0.72
    height = height - nicks * 0.96
    height = s.lerp(ground, height, brush * 0.13 - cuts * 0.43)

    return s.finish(steel, rough, metallic, height, 0.51, 0.00022)


def make_weld():
    s = Surface("Heat-coloured weld bead", (0.205, 0.192, 0.164), 0.90, 0.54)
    cast = s.noise((407, 356, 399), 0.85, 0.43, 0.10, (0.112, -0.037, 0.041))
    heat = s.noise((166, 221, 151), 1.0, 0.43, 0.08, (-0.088, 0.073, -0.043))
    oxide = s.noise((633, 540, 606), 0.45, 0.36, 0.03)

    ripple = s.op(
        'COSINE',
        s.angle() * 17.0 + s.y * 735.0 +
        (cast - 0.5) * 3.9 + (heat - 0.5) * 2.3
    ).smooth(-0.90, 0.92)

    base = s.mix(
        cast, (0.115, 0.121, 0.129), (0.332, 0.335, 0.319)
    )
    blue = heat.smooth(0.28, 0.50, 0.70, 0.0)
    base = s.mix(blue, base, (0.067, 0.091, 0.124))
    tea = heat.smooth(0.44, 0.69, 0.09, 0.83)
    base = s.mix(tea, base, (0.167, 0.078, 0.027))
    base = s.mix(ripple * 0.14, base, (0.395, 0.407, 0.396))

    return s.finish(
        base, 0.46 + cast * 0.13 + tea * 0.10,
        0.96 - tea * 0.47,
        ripple * 0.39 + cast * 0.46 + oxide * 0.19,
        0.48, 0.00043
    )


# ---------------------------------------------------------------------
# Three-strand tarred rope
# The third rope-frame component is accumulated length in metres.
# ---------------------------------------------------------------------

def make_rope():
    s = Surface("Hard-laid three-strand tarred line", (0.032, 0.023, 0.014), 0.0, 0.56)

    u, v, arc = s.separate(s.attribute("rope_frame"))
    angle = s.op('ARCTAN2', v, u)
    local = s.vec(u * 0.0055, arc, v * 0.0055)

    slow = s.noise((34, 7, 31), 1.1, 0.40, 0.08, (0.124, 0.051, -0.093), local)
    hemp = s.noise((375, 123, 353), 0.70, 0.37, 0.06, (-0.063, 0.184, 0.022), local)
    tar = s.noise((82, 31, 91), 1.35, 0.43, 0.11, (0.072, -0.232, 0.139), local)
    fine = s.noise((659, 330, 648), 0.55, 0.35, 0.05, (0.147, -0.089, 0.038), local)

    lay = angle * 3.0 - arc * (TAU * 3.0 / 0.030) + (slow - 0.5) * 0.56
    wave = s.op('COSINE', lay)
    phase = s.op('FRACT', lay / TAU + 0.5)
    d = abs(phase - 0.5) * 2.0
    crown = s.op('SQRT', (1.0 - d * d).maximum(0.0))
    crown = crown * 0.76 + (wave * 0.5 + 0.5) * 0.24
    groove = wave.smooth(-0.992, -0.56, 1.0, 0.0)
    strand = s.op('SINE', angle - arc * (TAU / 0.030))

    yarn = s.op(
        'COSINE', lay * 7.0 + arc * 440.0 +
        (hemp - 0.5) * 1.36 + (tar - 0.5) * 0.77
    ).smooth(-0.96, 0.94)
    fibre = s.op(
        'SINE', lay * 14.0 + arc * 895.0 + (fine - 0.5) * 2.3
    ).smooth(-0.93, 0.94)

    base = s.mix(
        tar.smooth(0.25, 0.72),
        (0.0055, 0.0042, 0.0029), (0.043, 0.030, 0.017)
    )
    crown_color = s.mix(
        hemp.smooth(0.24, 0.69),
        (0.030, 0.020, 0.011), (0.087, 0.061, 0.032)
    )
    uneven = 0.51 + strand * 0.095 + slow * 0.17
    base = s.mix(crown * uneven, base, crown_color)
    base = s.mix(groove * 0.91, base, (0.0026, 0.0020, 0.0014))
    base = s.mix(yarn * crown * 0.16, base, (0.104, 0.078, 0.043))

    polished = crown * slow.smooth(0.34, 0.68) * tar.smooth(0.26, 0.70, 0.24, 0.81)
    surface_wear = hemp.smooth(0.50, 0.70) * tar.smooth(0.37, 0.71) * crown
    base = s.mix(surface_wear * 0.47, base, (0.144, 0.108, 0.063))

    tie_zone = s.edge_distance((-0.550, 0.620)).smooth(0.001, 0.009, 1.0, 0.0)
    eye_zone = s.y.smooth(-1.130, -1.095, 1.0, 0.0)
    end_zone = s.edge_distance((-1.100, 0.700)).smooth(0.003, 0.026, 1.0, 0.0)

    salt = (
        tie_zone.maximum(end_zone * 0.79).maximum(eye_zone * 0.48) *
        fine.smooth(0.48, 0.71) * tar.smooth(0.27, 0.69, 0.12, 0.67)
    )
    base = s.mix(salt, base, (0.408, 0.394, 0.331))

    rough = 0.53 + hemp * 0.15 + groove * 0.12
    rough = rough - polished * 0.24 + surface_wear * 0.11 + salt * 0.18
    height = crown * 0.91 - groove * 0.31
    height = height + yarn * 0.097 + fibre * 0.041
    height = height + (hemp - 0.5) * 0.16 + salt * 0.17

    return s.finish(base, rough, height=height, strength=0.53, distance=0.00127)


def make_serving():
    s = Surface("Fine tarred seine-twine serving", (0.020, 0.016, 0.011), 0.0, 0.48)
    u, v, arc = s.separate(s.attribute("rope_frame"))
    angle = s.op('ARCTAN2', v, u)
    local = s.vec(u * 0.0055, arc, v * 0.0055)

    cord = s.noise((417, 266, 396), 0.55, 0.36, 0.045, (0.22, -0.28, 0.045), local)
    coat = s.noise((53, 33, 57), 1.15, 0.41, 0.09, (0.09, -0.047, 0.132), local)
    slow = s.noise((13, 12, 15), 0.8, 0.36, 0.04, (-0.27, 0.19, 0.22), local)
    tension = s.noise((22, 72, 25), 0.65, 0.36, 0.025, (0.093, 0.118, -0.073), local)
    fine = s.noise((558, 429, 547), 0.48, 0.36, 0.035, (-0.035, 0.04, 0.119), local)

    phase = (
        arc / 0.00127 - angle / TAU +
        (slow - 0.5) * 0.31 + (tension - 0.5) * 0.16
    )
    wave = s.op('COSINE', phase * TAU)
    d = abs(s.op('FRACT', phase + 0.5) - 0.5) * 2.0
    crown = s.op('SQRT', (1.0 - d * d).maximum(0.0))
    valley = wave.smooth(-0.996, -0.50, 1.0, 0.0)

    twist = s.op(
        'SINE', phase * TAU * 2.0 + angle * 7.0 + (cord - 0.5) * 1.6
    ).smooth(-0.95, 0.95)

    tar = s.mix(
        cord.smooth(0.27, 0.72),
        (0.0031, 0.0027, 0.0020), (0.0165, 0.0138, 0.0103)
    )
    tar = s.mix(crown * 0.70, tar, (0.031, 0.024, 0.016))
    tar = s.mix(twist * crown * 0.095, tar, (0.051, 0.043, 0.032))
    tar = s.mix(valley * 0.93, tar, (0.0016, 0.0015, 0.0012))

    resin = s.mix(
        coat.smooth(0.26, 0.72),
        (0.012, 0.010, 0.007), (0.033, 0.026, 0.017)
    )
    cover = coat.smooth(0.26, 0.72, 0.17, 0.38) + valley * 0.10
    base = s.mix(cover, tar, resin)

    edge = s.edge_distance((-1.113, -1.100, -1.081, 0.681, 0.700))
    edge = edge.smooth(0.0002, 0.0055, 1.0, 0.0)
    salt = (
        edge * fine.smooth(0.46, 0.71, 0.0, 0.39) *
        cord.smooth(0.29, 0.69, 0.35, 1.0)
    )
    base = s.mix(salt, base, (0.295, 0.285, 0.244))

    rough = coat.smooth(0.25, 0.73, 0.39, 0.56)
    rough = rough + cord * 0.046 - crown * 0.044 + valley * 0.048 + salt * 0.20

    height = (crown * 0.93 - valley * 0.14) * (1.0 - cover * 0.32)
    height = height + (cord - 0.5) * 0.12 + (twist - 0.5) * 0.065
    height = height + fine * 0.055 + cover * 0.13 + salt * 0.19

    return s.finish(base, rough, height=height, strength=0.39, distance=0.00058)


def make_rope_cut():
    s = Surface("Whipped cut rope end", (0.075, 0.051, 0.028), 0.0, 0.68)
    u, v, arc = s.separate(s.attribute("rope_frame"))
    fibre = s.noise((911, 135, 883), 0.6, 0.39, 0.05)
    tar = s.noise((311, 71, 307), 1.2, 0.42, 0.07)
    angle = s.op('ARCTAN2', v, u)
    radius = s.op('SQRT', u * u + v * v)

    separation = s.op(
        'COSINE', angle * 3.0 - arc * (TAU * 3.0 / 0.030)
    ).smooth(-0.99, -0.73, 1.0, 0.0)

    base = s.mix(
        fibre.smooth(0.26, 0.73),
        (0.025, 0.017, 0.009), (0.169, 0.123, 0.071)
    )
    base = s.mix(
        separation * 0.66 + radius.smooth(0.75, 0.96) * 0.48,
        base, (0.009, 0.006, 0.004)
    )
    return s.finish(
        base, 0.55 + tar * 0.24,
        height=fibre * 0.47 - separation * 0.35,
        strength=0.45, distance=0.00042
    )


# ---------------------------------------------------------------------
# Four close, uneven twine turns on each compressed tie
# ---------------------------------------------------------------------

def make_pale_twine(knot=False):
    s = Surface(
        "Pale twine knot and ends" if knot else "Four-turn pale temporary ties",
        (0.376, 0.315, 0.211), 0.0, 0.70
    )
    fibre = s.noise((545, 413, 531), 0.70, 0.37, 0.07, (0.04, -0.031, -0.24))
    damp = s.noise((86, 184, 107), 1.20, 0.44, 0.11, (-0.11, 0.104, 0.061))
    dirt = s.noise((287, 264, 275), 0.85, 0.38, 0.08, (0.069, 0.372, -0.094))

    if knot:
        u, v, arc = s.separate(s.attribute("rope_frame"))
        angle = s.op('ARCTAN2', v, u)
        twist = s.op('COSINE', angle * 3.0 - arc * 2800.0)
        crown = twist.smooth(-1.0, 1.0, 0.47, 0.91)
        valley = twist.smooth(-0.99, -0.61, 0.40, 0.0)
    else:
        angle = s.angle()
        front = abs(s.y + 0.550).smooth(0.005, 0.020, 1.0, 0.0)
        local_y = s.y - s.lerp(front, 0.620, -0.550)
        drift = (
            s.op('SINE', angle + 0.38) * 0.000105 +
            (damp - 0.5) * 0.00021
        )
        drift = drift * (front * 2.0 - 1.0)
        local_y = local_y - drift

        nearest = None
        for i, centre in enumerate((-0.00191, -0.00065, 0.00059, 0.00191)):
            deviation = s.op(
                'SINE', angle * (2.0 + i) + i * 1.71
            ) * (0.000029 + 0.000007 * i)
            dist = abs(local_y - centre - deviation)
            nearest = dist if nearest is None else nearest.minimum(dist)

        across = nearest / 0.000675
        crown = s.op('SQRT', (1.0 - across * across).maximum(0.0))
        valley = nearest.smooth(0.00040, 0.000655)
        twist = s.op(
            'SINE', angle * 29.0 + local_y * 4110.0 +
            (fibre - 0.5) * 1.5
        )

    base = s.mix(
        fibre.smooth(0.25, 0.72),
        (0.207, 0.170, 0.102), (0.591, 0.513, 0.365)
    )
    base = s.mix(crown * 0.32, base, (0.653, 0.575, 0.411))
    base = s.mix(valley * 0.80, base, (0.076, 0.058, 0.030))

    stain = damp.smooth(0.32, 0.70) * dirt.smooth(0.23, 0.71, 0.25, 0.78)
    base = s.mix(stain, base, (0.115, 0.088, 0.049))

    salt = fibre.smooth(0.54, 0.73) * damp.smooth(0.29, 0.67, 0.05, 0.48)
    base = s.mix(salt, base, (0.717, 0.680, 0.557))

    height = crown * 0.89 - valley * 0.23 + fibre * 0.16 + twist * 0.055 + salt * 0.095
    return s.finish(
        base, 0.62 + fibre * 0.18 - stain * 0.14,
        height=height, strength=0.46,
        distance=0.00029 if knot else 0.00076
    )


# ---------------------------------------------------------------------
# Black-brown cast bronze with restrained verdigris and filed bevels
# ---------------------------------------------------------------------

def make_bronze(ground=False, bore=False):
    name = (
        "Freshly filed bronze bevels" if ground else
        "Dark bronze socket bore" if bore else
        "Weathered cast bronze lily"
    )
    preview = (0.54, 0.345, 0.093) if ground else (0.130, 0.085, 0.045)
    s = Surface(name, preview, 0.89, 0.56)

    cast = s.noise((386, 342, 402), 0.76, 0.40, 0.062, (0.063, 0.104, -0.071))
    pits = s.noise((782, 696, 771), 0.36, 0.36, 0.035, (-0.014, 0.086, 0.024))
    patina = s.noise((103, 88, 116), 1.12, 0.43, 0.09, (0.131, -0.193, 0.072))
    verdigris = s.noise((361, 321, 373), 0.78, 0.40, 0.07, (0.074, 0.016, -0.039))

    base = s.mix(
        cast.smooth(0.26, 0.73),
        (0.097, 0.061, 0.031), (0.163, 0.108, 0.058)
    )
    blackened = s.mix(
        patina.smooth(0.28, 0.72),
        (0.010, 0.007, 0.004), (0.061, 0.037, 0.017)
    )
    oxide = (
        patina.smooth(0.40, 0.71, 0.04, 0.44) *
        cast.smooth(0.23, 0.70, 0.56, 1.0)
    )
    base = s.mix(oxide, base, blackened)

    hole_radius = s.op(
        'SQRT', (s.y + 1.1635) * (s.y + 1.1635) + s.z * s.z
    )
    hole = abs(hole_radius - 0.00635).smooth(0.00025, 0.0018, 1.0, 0.0)
    hole = hole * abs(s.y + 1.1635).smooth(0.007, 0.013, 1.0, 0.0)

    mouth = abs(s.y + 1.125).smooth(0.0003, 0.0036, 1.0, 0.0)
    mouth = mouth * abs(s.z).smooth(0.006, 0.010, 1.0, 0.0)

    recesses = s.patches([
        ((0.0045, -1.1550, 0.0053), (0.0065, 0.010, 0.0052)),
        ((-0.0040, -1.1530, 0.0042), (0.0067, 0.009, 0.0050)),
        ((0.0000, -1.1440, 0.0064), (0.0075, 0.013, 0.0043)),
        ((0.0069, -1.1762, 0.0010), (0.0052, 0.005, 0.0040)),
        ((-0.0076, -1.1750, -0.0011), (0.0055, 0.005, 0.0041)),
        ((0.0000, -1.1475, -0.0058), (0.0054, 0.009, 0.0035)),
        ((0.0015, -1.1505, 0.0080), (0.0044, 0.008, 0.0045))
    ])

    hollow = recesses.maximum(hole * 0.74).maximum(mouth * 0.37)
    hollow = hollow * patina.smooth(0.18, 0.68, 0.59, 1.0)
    base = s.mix(hollow * 0.88, base, (0.009, 0.006, 0.0035))

    green = (
        hollow * verdigris.smooth(0.515, 0.683) *
        pits.smooth(0.28, 0.69, 0.15, 0.61)
    )
    green_color = s.mix(
        verdigris.smooth(0.30, 0.70),
        (0.014, 0.039, 0.026), (0.063, 0.138, 0.094)
    )
    base = s.mix(green, base, green_color)

    rope_rub = s.patches([
        ((0.0047, -1.1615, -0.0049), (0.0025, 0.0068, 0.0045)),
        ((-0.0047, -1.1610, -0.0047), (0.0025, 0.0060, 0.0044))
    ])
    rubbed = rope_rub.maximum(hole * 0.42) * cast.smooth(0.23, 0.70, 0.36, 0.87)
    base = s.mix(rubbed, base, (0.203, 0.132, 0.063))

    casting_pits = (
        pits.smooth(0.585, 0.716) *
        patina.smooth(0.25, 0.70, 0.33, 0.91)
    )
    base = s.mix(casting_pits * 0.46, base, (0.038, 0.024, 0.012))

    rough = 0.507 + cast * 0.112 + oxide * 0.059
    rough = rough + hollow * 0.041 - rubbed * 0.047 + green * 0.054
    rough = rough.maximum(0.50).minimum(0.65)

    metallic = (
        (0.94 - oxide * 0.31 - hollow * 0.18) *
        (1.0 - green * 0.87) + rubbed * 0.08
    )
    height = cast * 0.39 + pits * 0.29 - casting_pits * 0.64 + green * 0.33

    if ground:
        file_pos_a = s.vec(s.x, s.y + s.x * 0.79 - s.z * 0.33, s.z)
        file_pos_b = s.vec(s.x, s.y - s.x * 0.63 + s.z * 0.69, s.z)

        file_a = s.noise(
            (61, 853, 76), 0.29, 0.33, 0.014,
            (0.031, -0.071, 0.014), file_pos_a
        )
        file_b = s.noise(
            (83, 682, 69), 0.33, 0.34, 0.019,
            (-0.028, 0.045, 0.035), file_pos_b
        )
        cuts_a = file_a.smooth(0.49, 0.658) * cast
        cuts_b = file_b.smooth(0.51, 0.67) * patina
        cuts = cuts_a.maximum(cuts_b)

        base = s.mix(
            file_a.smooth(0.26, 0.71),
            (0.388, 0.241, 0.066), (0.664, 0.466, 0.158)
        )
        base = s.mix(cuts * 0.62, base, (0.257, 0.153, 0.044))
        base = s.mix(patina.smooth(0.51, 0.71, 0.0, 0.13), base, blackened)
        rough = 0.293 + file_b * 0.084 + cuts * 0.11
        metallic = 0.98 - casting_pits * 0.09
        height = file_a * 0.16 - cuts_a * 0.56 - cuts_b * 0.39

    elif bore:
        base = s.mix(
            cast.smooth(0.23, 0.69),
            (0.021, 0.014, 0.007), (0.119, 0.078, 0.037)
        )
        base = s.mix(mouth * 0.48, base, (0.167, 0.109, 0.051))
        base = s.mix(green * 0.63, base, green_color)
        rough = 0.50 + patina * 0.13
        metallic = 0.82 - green * 0.54
        height = cast * 0.19 + pits * 0.14

    return s.finish(
        base, rough, metallic, height,
        strength=0.48 if ground else 0.54,
        distance=0.00017 if ground else 0.00028
    )


materials = [
    make_fibreglass(),
    make_cut_glass(),
    make_grip(),
    make_rubber(),
    make_galvanised(False),
    make_galvanised(True),
    make_shank(),
    make_weld(),
    make_rope(),
    make_serving(),
    make_rope_cut(),
    make_pale_twine(False),
    make_pale_twine(True),
    make_bronze(False, False),
    make_bronze(True, False),
    make_bronze(False, True)
]

(
    GLASS, CUT_GLASS, GRIP, RUBBER,
    ZINC, RIVET, STEEL, WELD,
    ROPE, SERVING, ROPE_CUT,
    TIE, KNOT, BRONZE, GROUND, BORE
) = range(len(materials))

DETAIL = {
    GLASS: 0.50,
    CUT_GLASS: 0.70,
    GRIP: 0.95,
    RUBBER: 0.50,
    ZINC: 1.00,
    RIVET: 1.00,
    STEEL: 0.95,
    WELD: 1.00,
    ROPE: 0.75,
    SERVING: 1.00,
    ROPE_CUT: 1.00,
    TIE: 1.00,
    KNOT: 1.00,
    BRONZE: 1.00,
    GROUND: 1.00,
    BORE: 1.00
}

for material in materials:
    material["texture_set"] = ATLAS_NAME


# ---------------------------------------------------------------------
# Indexed construction, shell orientation and atlas attributes
# ---------------------------------------------------------------------

def unit(value):
    v = Vector(value)
    if v.length_squared < 1.0e-18:
        raise ValueError("Degenerate direction")
    v.normalize()
    return v


def edge_key(a, b):
    return (min(a, b), max(a, b))


class Builder:
    def __init__(self, all_detail=None):
        self.vertices = []
        self.frames = []
        self.faces = []
        self.materials = []
        self.smooth = []
        self.normals = []
        self.detail = []
        self.seams = set()
        self.sharp = set()
        self.all_detail = all_detail

    def vertex(self, co, frame=(0.0, 0.0, 0.0)):
        index = len(self.vertices)
        self.vertices.append(tuple(float(v) for v in co))
        self.frames.append(tuple(float(v) for v in frame))
        return index

    def position(self, index):
        return Vector(self.vertices[index])

    def seam(self, a, b):
        self.seams.add(edge_key(a, b))

    def sharp_edge(self, a, b):
        self.sharp.add(edge_key(a, b))

    def mark_ring(self, ring, sharp=False):
        for i, a in enumerate(ring):
            b = ring[(i + 1) % len(ring)]
            self.seam(a, b)
            if sharp:
                self.sharp_edge(a, b)

    def face(self, indices, material, smooth=True, normals=None, detail=None):
        indices = tuple(indices)
        assert len(indices) >= 3
        assert len(indices) == len(set(indices))

        self.faces.append(indices)
        self.materials.append(material)
        self.smooth.append(smooth)

        if self.all_detail is not None:
            value = self.all_detail
        elif detail is not None:
            value = detail
        else:
            value = DETAIL[material]

        assert 0.1 <= value <= 1.0
        self.detail.append(float(value))

        if normals is None:
            self.normals.append(None)
        else:
            assert len(normals) == len(indices)
            self.normals.append([tuple(unit(n)) for n in normals])

    def bridge(self, a, b, material, na=None, nb=None,
               seam_index=0, smooth=True, detail=None):
        assert len(a) == len(b)
        count = len(a)

        for i in range(count):
            j = (i + 1) % count
            normals = None
            if na is not None and nb is not None:
                normals = (na[i], na[j], nb[j], nb[i])

            self.face(
                (a[i], a[j], b[j], b[i]),
                material, smooth, normals, detail
            )

        if seam_index is not None:
            k = seam_index % count
            self.seam(a[k], b[k])

    def cap(self, ring, material, reverse=False, detail=None):
        indices = list(ring)
        if reverse:
            indices.reverse()
        self.face(indices, material, smooth=False, detail=detail)
        self.mark_ring(ring, sharp=True)

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)

    def reverse_face(self, fi):
        self.faces[fi] = tuple(reversed(self.faces[fi]))
        if self.normals[fi] is not None:
            self.normals[fi].reverse()

    def validate(self):
        edge_use = {}

        for fi, face in enumerate(self.faces):
            for i, a in enumerate(face):
                b = face[(i + 1) % len(face)]
                assert a != b
                key = edge_key(a, b)
                edge_use.setdefault(key, []).append(
                    (fi, 1 if a < b else -1)
                )

        assert all(len(v) == 2 for v in edge_use.values()), "Open shell"
        assert self.seams.issubset(set(edge_use))
        assert self.sharp.issubset(set(edge_use))

        adjacency = [[] for _ in self.faces]
        for uses in edge_use.values():
            (a, sa), (b, sb) = uses
            flip = int(sa == sb)
            adjacency[a].append((b, flip))
            adjacency[b].append((a, flip))

        parity = [-1] * len(self.faces)
        components = []

        for start in range(len(self.faces)):
            if parity[start] != -1:
                continue

            parity[start] = 0
            stack = [start]
            group = []

            while stack:
                fi = stack.pop()
                group.append(fi)

                for other, flip in adjacency[fi]:
                    wanted = parity[fi] ^ flip
                    if parity[other] == -1:
                        parity[other] = wanted
                        stack.append(other)
                    else:
                        assert parity[other] == wanted, "Non-orientable shell"

            components.append(group)

        for fi, flip in enumerate(parity):
            if flip:
                self.reverse_face(fi)

        for group in components:
            origin = self.position(self.faces[group[0]][0])
            volume = 0.0

            for fi in group:
                face = self.faces[fi]
                a = self.position(face[0]) - origin
                for i in range(1, len(face) - 1):
                    b = self.position(face[i]) - origin
                    c = self.position(face[i + 1]) - origin
                    volume += a.dot(b.cross(c)) / 6.0

            assert abs(volume) > 1.0e-6, "Zero-volume component"
            if volume < 0.0:
                for fi in group:
                    self.reverse_face(fi)

        return len(components)

    def build(self, name, origin_y):
        component_count = self.validate()
        origin = Vector((0.0, origin_y, 0.0))
        local = [tuple((Vector(co) - origin) * MM) for co in self.vertices]

        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(local, [], self.faces)
        mesh.update(calc_edges=True)

        slots = {}
        for material in sorted(set(self.materials)):
            slots[material] = len(mesh.materials)
            mesh.materials.append(materials[material])

        loop_normals = []

        for fi, poly in enumerate(mesh.polygons):
            poly.material_index = slots[self.materials[fi]]
            poly.use_smooth = self.smooth[fi]

            ns = self.normals[fi]
            if ns is None:
                loop_normals.extend([(0.0, 0.0, 0.0)] * poly.loop_total)
            else:
                assert len(ns) == poly.loop_total
                loop_normals.extend(ns)

        for edge in mesh.edges:
            key = edge_key(*edge.vertices)
            if key in self.seams:
                edge.use_seam = True
            if key in self.sharp:
                edge.use_edge_sharp = True

        rest = mesh.attributes.new(
            name="rest_position_m", type='FLOAT_VECTOR', domain='POINT'
        )
        rest.data.foreach_set(
            "vector", [c * MM for co in self.vertices for c in co]
        )

        frame = mesh.attributes.new(
            name="rope_frame", type='FLOAT_VECTOR', domain='POINT'
        )
        frame.data.foreach_set(
            "vector", [c for co in self.frames for c in co]
        )

        detail = mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE'
        )
        detail.data.foreach_set("value", self.detail)

        mesh.update()
        assert len(loop_normals) == len(mesh.loops)
        mesh.normals_split_custom_set(loop_normals)
        mesh.update()
        mesh.calc_loop_triangles()

        assert len(mesh.loop_triangles) == self.triangles()
        assert len(mesh.uv_layers) == 0
        assert mesh.attributes["detail"].domain == 'FACE'
        assert mesh.attributes["detail"].data_type == 'FLOAT'

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = (0.0, origin_y * MM, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)

        obj["texture_set"] = ATLAS_NAME
        obj["texture_set_count"] = 1
        obj["bake_resolution"] = ATLAS_RESOLUTION
        obj["triangle_count"] = len(mesh.loop_triangles)
        obj["closed_shell_count"] = component_count

        return obj


main = Builder()
dart = Builder(all_detail=1.0)


def radial_ring(builder, y, radius, sides, phase=0.0):
    return [
        builder.vertex((
            radius * math.sin(TAU * i / sides + phase),
            y,
            -radius * math.cos(TAU * i / sides + phase)
        ))
        for i in range(sides)
    ]


def radial_normals(sides, y_bias=0.0, phase=0.0):
    return [
        unit((
            math.sin(TAU * i / sides + phase),
            y_bias,
            -math.cos(TAU * i / sides + phase)
        ))
        for i in range(sides)
    ]


def mark_axial_cuts(builder, rows, profile, cuts, limit):
    indices = [0]

    for k, entry in enumerate(profile):
        if entry[0] in cuts:
            builder.mark_ring(rows[k])
            if k != 0:
                indices.append(k)

    if indices[-1] != len(rows) - 1:
        indices.append(len(rows) - 1)

    for a, b in zip(indices, indices[1:]):
        assert abs(profile[a][0] - profile[b][0]) <= limit + 0.001


# ---------------------------------------------------------------------
# Pole, wound grips and rubber butt
# The underside generator at index zero is the longitudinal seam.
# ---------------------------------------------------------------------

pole_profile = [
    # y, radius, material of preceding segment, axial normal bias
    (-660.00, 15.00, GLASS, 0.0),
    (-550.00, 15.00, GLASS, 0.0),
    (-440.00, 15.00, GLASS, -0.67),
    (-435.90, 17.18, GRIP, -0.12),
    (-320.00, 17.18, GRIP, 0.0),
    (-204.10, 17.18, GRIP, 0.12),
    (-200.00, 15.00, GRIP, 0.67),
    (-130.00, 15.00, GLASS, -0.69),
    (-126.20, 17.13, GRIP, -0.11),
    (0.00, 17.13, GRIP, 0.0),
    (126.20, 17.13, GRIP, 0.11),
    (130.00, 15.00, GRIP, 0.69),
    (290.00, 15.00, GLASS, 0.0),
    (450.00, 15.00, GLASS, 0.0),
    (610.00, 15.00, GLASS, 0.0),
    (661.00, 15.00, GLASS, -1.13),
    (665.00, 18.75, RUBBER, -0.11),
    (669.00, 17.70, RUBBER, 0.105),
    (696.00, 18.40, RUBBER, 0.14),
    (699.00, 16.85, RUBBER, 0.99),
    (700.00, 13.80, RUBBER, 3.20)
]

pole_rows = [
    radial_ring(main, y, r, POLE_SIDES)
    for y, r, material, bias in pole_profile
]

main.cap(pole_rows[0], CUT_GLASS, reverse=True)

for k in range(1, len(pole_profile)):
    y, r, material, bias = pole_profile[k]
    previous_y, previous_r, previous_material, previous_bias = pole_profile[k - 1]

    if material == GLASS:
        na = radial_normals(POLE_SIDES)
        nb = radial_normals(POLE_SIDES)
        detail = 0.70 if (previous_y + y) * 0.5 < -205.0 else 0.50
    else:
        na = radial_normals(POLE_SIDES, previous_bias)
        nb = radial_normals(POLE_SIDES, bias)
        detail = DETAIL[material]

    main.bridge(
        pole_rows[k - 1], pole_rows[k],
        material, na, nb, seam_index=0, detail=detail
    )

main.cap(pole_rows[-1], RUBBER)

pole_cuts = {
    -550.0, -440.0, -320.0, -200.0, -130.0,
    0.0, 130.0, 290.0, 450.0, 610.0, 661.0
}
mark_axial_cuts(main, pole_rows, pole_profile, pole_cuts, 160.0)

pole_triangles = main.triangles()
assert pole_triangles == 836


# ---------------------------------------------------------------------
# Straight 35 mm ferrule with a 20 mm reducing cone
# ---------------------------------------------------------------------

ferrule_profile = [
    (-605.0, 16.52),
    (-606.5, 17.50),
    (-675.0, 17.50),
    (-695.0, 7.50)
]

ferrule_rows = [
    radial_ring(main, y, r, 16)
    for y, r in ferrule_profile
]

main.cap(ferrule_rows[0], ZINC, reverse=True)

main.bridge(
    ferrule_rows[0], ferrule_rows[1], ZINC,
    radial_normals(16, 1.15), radial_normals(16, 0.21), 0
)
main.bridge(
    ferrule_rows[1], ferrule_rows[2], ZINC,
    radial_normals(16), radial_normals(16), 0
)
main.bridge(
    ferrule_rows[2], ferrule_rows[3], ZINC,
    radial_normals(16, -0.47), radial_normals(16, -0.51), 0
)

main.cap(ferrule_rows[3], ZINC)
main.mark_ring(ferrule_rows[2])

assert main.triangles() - pole_triangles == 124


# ---------------------------------------------------------------------
# Two through-rivets with shallow domed heads on both flanks
# ---------------------------------------------------------------------

def make_rivet(y, radius, phase):
    sides = 8
    rings = []
    radial = []
    head_normals = []

    for side in (-1.0, 1.0):
        ring = []
        row = []
        for i in range(sides):
            a = TAU * i / sides + phase
            c, sn = math.cos(a), math.sin(a)
            yy = y + radius * c
            zz = radius * sn

            flank = 17.50 - abs(zz) * math.tan(PI / 16.0)
            xx = side * (flank + 0.075)
            ring.append(main.vertex((xx, yy, zz)))

            row.append(unit((
                side, c * 0.40,
                sn * 0.40 + math.copysign(0.10, zz)
            )))

            if side < 0.0:
                radial.append(unit((0.0, c, sn)))

        rings.append(ring)
        head_normals.append(row)

    main.bridge(rings[0], rings[1], RIVET, radial, radial, 4)

    for k, side in enumerate((-1.0, 1.0)):
        ring = rings[k]
        centre = main.vertex((side * 18.24, y, 0.0))
        centre_n = (side, 0.0, 0.0)

        for i in range(sides):
            j = (i + 1) % sides
            main.face(
                (ring[i], ring[j], centre), RIVET, True,
                (head_normals[k][i], head_normals[k][j], centre_n)
            )

        main.mark_ring(ring, sharp=True)


make_rivet(-622.0, 3.38, 0.13)
make_rivet(-657.0, 3.31, 0.31)

assert main.triangles() == 1024


# ---------------------------------------------------------------------
# Uneven weld bead, galvanised rod and closed 50 mm ground seat
# ---------------------------------------------------------------------

shank_profile = [
    (-694.00, 7.56, WELD, 0.56),
    (-696.00, 7.91, WELD, -0.085),
    (-698.00, 6.96, WELD, -0.49),
    (-699.50, 6.00, WELD, -0.66),
    (-802.50, 6.00, STEEL, 0.0),
    (-905.00, 6.00, STEEL, 0.0),
    (-1008.00, 6.00, STEEL, 0.0),
    (-1099.50, 6.00, STEEL, -0.042),
    (-1146.00, 1.91, STEEL, -0.118),
    (-1148.50, 1.48, STEEL, -0.47),
    (-1149.50, 0.63, STEEL, -1.42)
]

shank_rows = []

for k, (y, radius, material, bias) in enumerate(shank_profile):
    ring = []
    for i in range(SHANK_SIDES):
        a = TAU * i / SHANK_SIDES
        r = radius
        yy = y

        if k in (1, 2) and i != 0:
            r += (
                0.105 * math.sin(3.0 * a + 0.71 * k) +
                0.068 * math.cos(5.0 * a + 0.19)
            )
            yy += 0.125 * math.sin(4.0 * a + 0.43 * k)

        ring.append(main.vertex((r * math.sin(a), yy, -r * math.cos(a))))
    shank_rows.append(ring)

main.cap(shank_rows[0], WELD, reverse=True)

for k in range(1, len(shank_profile)):
    y, radius, material, bias = shank_profile[k]
    previous_bias = shank_profile[k - 1][3]

    if k == 4:
        previous_bias = 0.0

    main.bridge(
        shank_rows[k - 1], shank_rows[k], material,
        radial_normals(SHANK_SIDES, previous_bias),
        radial_normals(SHANK_SIDES, bias), 0
    )

main.cap(shank_rows[-1], STEEL)

shank_cuts = {-699.5, -802.5, -905.0, -1008.0, -1099.5}
mark_axial_cuts(main, shank_rows, shank_profile, shank_cuts, 110.0)

assert main.triangles() == 1284


# ---------------------------------------------------------------------
# Parallel-transported tube frames
# ---------------------------------------------------------------------

def transported_frames(points, first_u, tangent_overrides=None):
    tangents = []
    frames = []
    tangent_overrides = tangent_overrides or {}

    for k, p in enumerate(points):
        if k in tangent_overrides:
            tangent = unit(tangent_overrides[k])
        elif k == 0:
            tangent = unit(points[1] - p)
        elif k == len(points) - 1:
            tangent = unit(p - points[k - 1])
        else:
            tangent = unit(
                unit(p - points[k - 1]) +
                unit(points[k + 1] - p)
            )
        tangents.append(tangent)

    u = Vector(first_u)
    u = unit(u - tangents[0] * u.dot(tangents[0]))

    for k, tangent in enumerate(tangents):
        if k > 0:
            rotation = tangents[k - 1].rotation_difference(tangent)
            u = rotation @ u
            u = unit(u - tangent * u.dot(tangent))
        v = unit(tangent.cross(u))
        frames.append((u.copy(), v.copy(), tangent.copy()))

    return frames


def make_tube(builder, path, sides, material, first_u,
              phase=0.0, arc_start=0.0, cap_material=None,
              tangent_overrides=None):
    points = [Vector(item[:3]) for item in path]
    frames = transported_frames(points, first_u, tangent_overrides)

    rows = []
    normals = []
    arc = arc_start

    for k, (p, item, frame) in enumerate(zip(points, path, frames)):
        u, v, tangent = frame
        radius = item[3]

        if k:
            arc += (p - points[k - 1]).length * MM

        if k == 0:
            slope = (path[1][3] - radius) / (points[1] - p).length
        elif k == len(points) - 1:
            slope = (radius - path[k - 1][3]) / (p - points[k - 1]).length
        else:
            slope = (path[k + 1][3] - path[k - 1][3]) / (
                (points[k + 1] - p).length + (p - points[k - 1]).length
            )

        ring = []
        normal_row = []

        for i in range(sides):
            a = TAU * i / sides + phase
            c, sn = math.cos(a), math.sin(a)
            radial = unit(u * c + v * sn)
            ring.append(builder.vertex(p + radial * radius, (c, sn, arc)))
            normal_row.append(unit(radial - tangent * slope))

        rows.append(ring)
        normals.append(normal_row)

    if cap_material is None:
        cap_material = material

    builder.cap(rows[0], cap_material, reverse=True)
    for k in range(1, len(rows)):
        builder.bridge(
            rows[k - 1], rows[k], material,
            normals[k - 1], normals[k], 0
        )
    builder.cap(rows[-1], cap_material)
    return rows


# ---------------------------------------------------------------------
# Main line
# The upper generator tracks the supporting hardware.
# The lower generator rounds the local changes of section.
# ---------------------------------------------------------------------

line_profile = [
    # y, contact radius, lower-envelope radius
    (-1100.00, 6.00, 6.00),
    (-1081.00, 6.00, 6.00),
    (-975.00, 6.00, 6.00),
    (-869.00, 6.00, 6.00),
    (-763.00, 6.00, 6.00),
    (-699.50, 6.00, 6.42),
    (-698.00, 6.96, 6.94),
    (-696.00, 7.91, 7.63),
    (-695.00, 7.74, 7.94),
    (-675.00, 17.50, 17.10),
    (-606.50, 17.50, 17.24),
    (-605.00, 16.52, 16.62),
    (-602.00, 15.00, 15.00),
    (-520.00, 15.00, 15.00),
    (-440.00, 15.00, 15.34),
    (-435.90, 17.18, 16.96),
    (-320.00, 17.18, 17.18),
    (-204.10, 17.18, 16.96),
    (-200.00, 15.00, 15.34),
    (-130.00, 15.00, 15.34),
    (-126.20, 17.13, 16.92),
    (-40.00, 17.13, 17.13),
    (40.00, 17.13, 17.13),
    (126.20, 17.13, 16.92),
    (130.00, 15.00, 15.34),
    (245.00, 15.00, 15.00),
    (360.00, 15.00, 15.00),
    (475.00, 15.00, 15.00),
    (590.00, 15.00, 15.00),
    (661.00, 15.00, 15.51),
    (665.00, 18.75, 18.11),
    (669.00, 17.70, 17.99),
    (681.00, 18.011111, 18.011111),
    (696.00, 18.40, 18.40),
    (699.00, 16.85, 18.04),
    (700.00, 15.90, 17.75)
]

assert len(line_profile) == 36

line_rows = []
line_normals = []
line_centres = []
line_arc = 0.0

for k, (y, support, free) in enumerate(line_profile):
    support += 0.020

    centre_z = -(support + free) * 0.5 - ROPE_RADIUS
    rz = ROPE_RADIUS + (free - support) * 0.5
    rx = ROPE_RADIUS
    centre = Vector((0.0, y, centre_z))

    if line_centres:
        line_arc += (centre - line_centres[-1]).length * MM
    line_centres.append(centre)

    ring = []
    row_normals = []

    for i in range(ROPE_SIDES):
        a = TAU * i / ROPE_SIDES
        c, sn = math.cos(a), math.sin(a)
        ring.append(main.vertex(
            (rx * sn, y, centre_z + rz * c), (c, sn, line_arc)
        ))
        row_normals.append(unit((sn / rx, 0.0, c / rz)))

    line_rows.append(ring)
    line_normals.append(row_normals)

for k, ring in enumerate(line_rows):
    for i, index in enumerate(ring):
        p = main.position(index)

        if k == 0:
            axial = unit(main.position(line_rows[1][i]) - p)
        elif k == len(line_rows) - 1:
            axial = unit(p - main.position(line_rows[k - 1][i]))
        else:
            axial = unit(
                unit(p - main.position(line_rows[k - 1][i])) +
                unit(main.position(line_rows[k + 1][i]) - p)
            )

        radial = line_normals[k][i]
        line_normals[k][i] = unit(radial - axial * radial.dot(axial))

main.cap(line_rows[0], ROPE_CUT, reverse=True)

for k in range(1, len(line_rows)):
    material = SERVING if k == 1 or line_profile[k - 1][0] >= 681.0 else ROPE
    main.bridge(
        line_rows[k - 1], line_rows[k], material,
        line_normals[k - 1], line_normals[k], 0
    )

main.cap(line_rows[-1], ROPE_CUT)

line_cuts = {
    -1081.0, -975.0, -869.0, -763.0, -675.0,
    -606.5, -520.0, -435.9, -320.0, -204.1,
    -130.0, -40.0, 40.0, 130.0, 245.0,
    360.0, 475.0, 590.0, 681.0
}
mark_axial_cuts(main, line_rows, line_profile, line_cuts, 120.0)

assert main.triangles() == 1856


# ---------------------------------------------------------------------
# Two compressed four-turn twine bindings
# Each binding has thickness, a small knot and two loose cut ends.
# ---------------------------------------------------------------------

def tie_contour(offset):
    contour = []

    for k in range(9):
        a = math.radians(-27.0 + 29.25 * k)
        radius = 15.53 + offset
        contour.append((
            radius * math.cos(a),
            radius * math.sin(a)
        ))

    for degrees in (225.0, 270.0, 315.0):
        a = math.radians(degrees)
        radius = 5.66 + offset
        contour.append((
            radius * math.cos(a),
            -20.51 + radius * math.sin(a)
        ))

    return contour


def make_tie(y, flip=False):
    rows = []
    side = -1.0 if flip else 1.0

    for dy, offset in (
        (-2.56, -0.08),
        (-2.27, 1.08),
        (2.27, 1.08),
        (2.56, -0.08)
    ):
        ring = []
        contour = tie_contour(offset)

        for i, (x, z) in enumerate(contour):
            drift = (
                0.095 * math.sin(TAU * i / 12.0 + 0.37) +
                0.033 * math.sin(TAU * i / 6.0 + 1.13)
            )
            drift *= side
            ring.append(main.vertex((x, y + dy + drift, z)))

        rows.append(ring)

    for k in range(4):
        main.bridge(rows[k], rows[(k + 1) % 4], TIE, seam_index=10)

    main.mark_ring(rows[0])
    main.mark_ring(rows[3])

    # Coordinates in the tangent plane of the right or left tie leg.
    centre = Vector((side * 10.62, y, -14.05))
    along = Vector((-side * 0.46, 0.0, -0.888))
    outside = Vector((side * 0.888, 0.0, -0.46))

    knot_data = [
        (-5.45, -3.78, 1.08, 0.58),
        (-1.78, -1.51, 1.20, 0.69),
        (-1.10, 0.58, 1.94, 0.76),
        (0.48, 1.78, 2.12, 0.77),
        (1.65, 0.40, 1.66, 0.76),
        (0.71, -1.40, 1.14, 0.75),
        (-0.61, -0.48, 0.79, 0.70),
        (0.55, 1.31, 1.04, 0.67),
        (4.12, 4.13, 1.42, 0.57)
    ]

    path = []
    for a, dy, out, r in knot_data:
        p = centre + along * a + outside * out + Y_AXIS * (dy * side)
        path.append((p.x, p.y, p.z, r))

    make_tube(
        main, path, 4, KNOT, first_u=outside,
        phase=0.64, cap_material=KNOT
    )


make_tie(TIE_POSITIONS[0], False)
make_tie(TIE_POSITIONS[1], True)

main_triangles = main.triangles()
assert main_triangles == 2184


# ---------------------------------------------------------------------
# Detachable bronze lily
# Local construction parameter t increases rearward from the tip.
# ---------------------------------------------------------------------

def dart_point(x, t, z):
    return (x, DART_TIP_Y + t, z)


def dv(x, t, z):
    return dart.vertex(dart_point(x, t, z))


# ---------------------------------------------------------------------
# Ridged arrow point, filed cutting bevels and swept barbs
# ---------------------------------------------------------------------

blade_tip = dv(0.0, 0.0, 0.0)
spines = {}

for top in (-1, 1):
    spines[top] = {
        'A': blade_tip,
        'P': dv(0.0, 9.0, top * 2.65),
        'Q': dv(0.0, 19.0, top * 4.85),
        'R': dv(0.0, 24.3, top * 5.95),
        'H': dv(0.0, 27.8, top * 6.28)
    }

blade_halves = {}

blade_coords = {
    'B': (7.50, 11.00, 0.17),
    'C': (13.00, 20.50, 0.20),
    'D': (16.00, 30.50, 0.22),
    'E': (7.40, 24.50, 0.59),
    'F': (4.40, 24.50, 2.86),
    'G': (4.40, 27.80, 3.72),
    'b': (5.72, 11.40, 1.40),
    'c': (11.13, 21.20, 1.14),
    'd': (14.28, 27.60, 0.74),
    'I': (7.70, 22.90, 2.12)
}

blade_panels = [
    (('A', 'B', 'b'), GROUND),
    (('A', 'b', 'P'), BRONZE),
    (('B', 'C', 'c', 'b'), GROUND),
    (('b', 'c', 'Q', 'P'), BRONZE),
    (('C', 'D', 'd', 'c'), GROUND),
    (('c', 'd', 'I'), BRONZE),
    (('D', 'E', 'I', 'd'), BRONZE),
    (('E', 'F', 'I'), BRONZE),
    (('c', 'I', 'Q'), BRONZE),
    (('Q', 'I', 'F', 'R'), BRONZE),
    (('R', 'F', 'G', 'H'), BRONZE)
]

for side in (-1, 1):
    for top in (-1, 1):
        ids = dict(spines[top])

        for key, (x, t, z) in blade_coords.items():
            ids[key] = dv(side * x, t, top * z)

        blade_halves[(side, top)] = ids

        for keys, material in blade_panels:
            indices = [ids[key] for key in keys]
            if side * top < 0:
                indices.reverse()
            dart.face(indices, material, smooth=False)

        for a, b in (('A', 'b'), ('b', 'c'), ('c', 'd')):
            dart.sharp_edge(ids[a], ids[b])

        for a, b in (('A', 'P'), ('P', 'Q'), ('Q', 'R'), ('R', 'H')):
            dart.sharp_edge(ids[a], ids[b])

outline = ('A', 'B', 'C', 'D', 'E', 'F', 'G', 'H')

for side in (-1, 1):
    top = blade_halves[(side, 1)]
    bottom = blade_halves[(side, -1)]

    for k in range(len(outline) - 1):
        a, b = outline[k], outline[k + 1]

        if a == 'A':
            indices = [top[a], bottom[b], top[b]]
        else:
            indices = [top[a], bottom[a], bottom[b], top[b]]

        if side < 0:
            indices.reverse()

        dart.face(indices, GROUND if k < 3 else BRONZE, smooth=False)
        dart.seam(top[a], top[b])
        dart.seam(bottom[a], bottom[b])

blade_triangles = dart.triangles()
assert blade_triangles == 94


# ---------------------------------------------------------------------
# Thick waist with a real transverse hole and rounded hole lips
# ---------------------------------------------------------------------

WAIST_CENTRE_T = 36.5
WAIST_HOLE_RADIUS = 6.22
WAIST_SIDES = 12

outer_waist = [
    (48.50, 0.00),
    (47.40, 5.90),
    (42.00, 8.00),
    (36.50, 8.15),
    (30.00, 7.90),
    (24.00, 4.60),
    (23.00, 0.00),
    (24.00, -4.60),
    (30.00, -7.90),
    (36.50, -8.15),
    (42.00, -8.00),
    (47.40, -5.90)
]


def waist_outer_ring(x):
    return [dv(x, t, z) for t, z in outer_waist]


def waist_hole_ring(x, radius):
    return [
        dv(
            x,
            WAIST_CENTRE_T + radius * math.cos(TAU * i / WAIST_SIDES),
            radius * math.sin(TAU * i / WAIST_SIDES)
        )
        for i in range(WAIST_SIDES)
    ]


waist_rows = [
    waist_outer_ring(-4.62),
    waist_outer_ring(4.62),
    waist_hole_ring(4.62, 6.80),
    waist_hole_ring(3.92, WAIST_HOLE_RADIUS),
    waist_hole_ring(-3.92, WAIST_HOLE_RADIUS),
    waist_hole_ring(-4.62, 6.80)
]

outer_normals = []
for i in range(WAIST_SIDES):
    previous = outer_waist[(i - 1) % WAIST_SIDES]
    following = outer_waist[(i + 1) % WAIST_SIDES]
    dt = following[0] - previous[0]
    dz = following[1] - previous[1]
    outer_normals.append(unit((0.0, dz, -dt)))

def waist_normals(side, outer_weight, inward=False):
    result = []
    for i in range(WAIST_SIDES):
        a = TAU * i / WAIST_SIDES
        direction = (
            Vector((0.0, -math.cos(a), -math.sin(a)))
            if inward else outer_normals[i]
        )
        result.append(unit(X_AXIS * side + direction * outer_weight))
    return result


bore_n = [
    unit((0.0, -math.cos(TAU * i / WAIST_SIDES),
          -math.sin(TAU * i / WAIST_SIDES)))
    for i in range(WAIST_SIDES)
]

dart.bridge(
    waist_rows[0], waist_rows[1], BRONZE,
    waist_normals(-0.18, 1.0), waist_normals(0.18, 1.0), 9
)
dart.bridge(
    waist_rows[1], waist_rows[2], BRONZE,
    waist_normals(1.0, 0.20), waist_normals(1.0, 0.09, True), 9
)
dart.bridge(
    waist_rows[2], waist_rows[3], BRONZE,
    waist_normals(1.0, 0.40, True), waist_normals(0.26, 1.0, True), 9
)
dart.bridge(waist_rows[3], waist_rows[4], BRONZE, bore_n, bore_n, 9)
dart.bridge(
    waist_rows[4], waist_rows[5], BRONZE,
    waist_normals(-0.26, 1.0, True), waist_normals(-1.0, 0.40, True), 9
)
dart.bridge(
    waist_rows[5], waist_rows[0], BRONZE,
    waist_normals(-1.0, 0.09, True), waist_normals(-1.0, 0.20), 9
)

for k in (0, 1, 2, 5):
    dart.mark_ring(waist_rows[k])

waist_triangles = dart.triangles() - blade_triangles
assert waist_triangles == 144


# ---------------------------------------------------------------------
# Round bronze socket with a tapered internal bore and solid floor
# ---------------------------------------------------------------------

socket_profile = [
    (45.00, 4.78, BRONZE),
    (49.00, 6.30, BRONZE),
    (75.00, 6.35, BRONZE),
    (75.00, 4.04, BRONZE),
    (51.55, 2.18, BORE),
    (50.15, 1.34, BORE)
]

SOCKET_SIDES = 10
socket_rows = []

for t, radius, material in socket_profile:
    row = []
    for i in range(SOCKET_SIDES):
        a = TAU * i / SOCKET_SIDES
        row.append(dv(radius * math.cos(a), t, -radius * math.sin(a)))
    socket_rows.append(row)


def socket_normals(bias=0.0, inward=False):
    sign = -1.0 if inward else 1.0
    return [
        unit((
            sign * math.cos(TAU * i / SOCKET_SIDES),
            bias,
            -sign * math.sin(TAU * i / SOCKET_SIDES)
        ))
        for i in range(SOCKET_SIDES)
    ]


dart.cap(socket_rows[0], BRONZE, reverse=True)
dart.bridge(
    socket_rows[0], socket_rows[1], BRONZE,
    socket_normals(-0.47), socket_normals(-0.11), 2
)
dart.bridge(
    socket_rows[1], socket_rows[2], BRONZE,
    socket_normals(), socket_normals(0.075), 2
)
dart.bridge(socket_rows[2], socket_rows[3], BRONZE, seam_index=2, smooth=False)
dart.bridge(
    socket_rows[3], socket_rows[4], BORE,
    socket_normals(0.11, True), socket_normals(0.08, True), 2
)
dart.bridge(
    socket_rows[4], socket_rows[5], BORE,
    socket_normals(0.19, True), socket_normals(0.67, True), 2
)
dart.cap(socket_rows[-1], BORE)

dart.mark_ring(socket_rows[2], sharp=True)
dart.mark_ring(socket_rows[3], sharp=True)

socket_triangles = dart.triangles() - blade_triangles - waist_triangles
assert socket_triangles == 116


# ---------------------------------------------------------------------
# Broad leaf tails with radiused edges and a shared 12-degree bend
# ---------------------------------------------------------------------

FIN_ANGLE = math.radians(12.0)

# t, lateral centre, half-width, half-thickness, crown correction
fin_sections = [
    (42.10, 2.85, 2.56, 2.31, -0.71),
    (48.70, 4.58, 4.42, 2.23, -0.12),
    (57.60, 7.98, 6.52, 1.93, 0.11),
    (71.30, 11.93, 7.62, 1.82, 0.20),
    (84.10, 14.28, 5.69, 1.71, 0.12),
    (91.75, 15.89, 3.85, 1.59, 0.03),
    (94.82, 16.37, 2.18, 1.46, -0.04)
]


def fin_height(t):
    return 4.76 + (t - 42.10) * math.tan(FIN_ANGLE)


def make_fin(side):
    rows = []
    normals = []

    for k, (t, centre, width, thickness, correction) in enumerate(fin_sections):
        h = fin_height(t) + correction

        # A broad face, rolled shoulders and a rounded cast edge.
        section = [
            (-0.04, 1.00),
            (0.91, 0.79),
            (1.00, -0.56),
            (0.03, -1.00),
            (-1.00, -0.56),
            (-0.91, 0.79)
        ]

        row = []
        ns = []

        for i, (sx, sz) in enumerate(section):
            tt = t
            zz = h + thickness * sz

            if k == len(fin_sections) - 1:
                # Pull the corners forward for blunt, rounded ends.
                tt = 95.0 if i in (0, 3) else 94.04
                if side < 0:
                    tt -= 0.21
                zz += (tt - t) * math.tan(FIN_ANGLE)

            row.append(dv(side * (centre + width * sx), tt, zz))

            nx = (0.0, 0.62, 0.89, 0.0, -0.89, -0.62)[i]
            nz = (1.0, 0.78, -0.46, -1.0, -0.46, 0.78)[i]

            if k == 0:
                ny = -0.48
            elif k == 1:
                ny = -0.18
            elif k == len(fin_sections) - 1:
                ny = 0.81
            elif k == len(fin_sections) - 2:
                ny = 0.28
            else:
                ny = 0.0

            ns.append(unit((
                side * nx,
                ny - nz * math.tan(FIN_ANGLE),
                nz
            )))

        if side < 0:
            row.reverse()
            ns.reverse()

        rows.append(row)
        normals.append(ns)

    dart.cap(rows[0], BRONZE, reverse=True)

    for k in range(1, len(rows)):
        dart.bridge(
            rows[k - 1], rows[k], BRONZE,
            normals[k - 1], normals[k], 3, True
        )

    last = rows[-1]
    # Split the terminal cap along the leaf's median line.
    a, b, c, d, e, f = last
    dart.face((a, b, c, d), BRONZE, smooth=True)
    dart.face((a, d, e, f), BRONZE, smooth=True)

    dart.mark_ring(last)
    dart.mark_ring(rows[1])


make_fin(-1)
make_fin(1)

fin_triangles = (
    dart.triangles() - blade_triangles -
    waist_triangles - socket_triangles
)
assert fin_triangles == 160


# ---------------------------------------------------------------------
# Smooth spliced eye through the transverse hole
# Ten sampled intervals around each curved shoulder.
# ---------------------------------------------------------------------

EYE_BEND_STEPS = 10
eye_half = []

bend_radius = 9.60
bend_angle = math.radians(115.0)
bend_start_x = 4.97
bend_direction_t = 0.795
bend_direction_z = math.sqrt(1.0 - bend_direction_t * bend_direction_t)

for i in range(EYE_BEND_STEPS + 1):
    u = i / EYE_BEND_STEPS
    a = bend_angle * u
    x = bend_start_x + bend_radius * math.sin(a)
    drop = bend_radius * (1.0 - math.cos(a))
    t = WAIST_CENTRE_T + drop * bend_direction_t
    z = -drop * bend_direction_z
    radius = 5.29 + 0.21 * (u * u * (3.0 - 2.0 * u))
    eye_half.append((x, t, z, radius))

eye_half.extend([
    (10.76, 55.60, -11.38, 5.50),
    (5.82, 73.20, -11.62, 5.37),
    (2.92, 94.20, -11.53, 2.98)
])

assert len(eye_half) == 14

eye_path = []

for x, t, z, radius in reversed(eye_half):
    eye_path.append((-x, DART_TIP_Y + t, z, radius))

for x, t, z, radius in eye_half:
    eye_path.append((x, DART_TIP_Y + t, z, radius))

eye_rows = make_tube(
    dart, eye_path, ROPE_SIDES, ROPE,
    first_u=(1.0, 0.0, 0.0),
    phase=0.0,
    arc_start=0.013,
    cap_material=SERVING,
    tangent_overrides={
        0: (0.0, -1.0, 0.0),
        13: (1.0, 0.0, 0.0),
        14: (1.0, 0.0, 0.0),
        27: (0.0, 1.0, 0.0)
    }
)

for k in (3, 13, 14, 24):
    dart.mark_ring(eye_rows[k])

eye_triangles = (
    dart.triangles() - blade_triangles -
    waist_triangles - socket_triangles - fin_triangles
)
assert eye_triangles == 444


# ---------------------------------------------------------------------
# Tapered fine-twine splice closing the two eye legs
# ---------------------------------------------------------------------

splice_profile = [
    # t, horizontal radius, vertical radius
    (86.45, 8.22, 5.24),
    (94.85, 6.36, 5.37),
    (100.40, 5.52, 5.48)
]

splice_rows = []
splice_normals = []

for t, rx, rz in splice_profile:
    ring = []
    normals = []

    for i in range(ROPE_SIDES):
        a = TAU * i / ROPE_SIDES
        c, sn = math.cos(a), math.sin(a)
        ring.append(dart.vertex(
            dart_point(rx * sn, t, -11.53 + rz * c),
            (c, sn, (t - 86.45) * MM)
        ))
        radial = unit((sn / rx, 0.0, c / rz))
        normals.append(unit(radial + Y_AXIS * (0.17 * sn * sn)))

    splice_rows.append(ring)
    splice_normals.append(normals)

dart.cap(splice_rows[0], SERVING, reverse=True)

for k in range(1, len(splice_rows)):
    dart.bridge(
        splice_rows[k - 1], splice_rows[k],
        SERVING, splice_normals[k - 1], splice_normals[k], 0
    )

dart.cap(splice_rows[-1], SERVING)

dart_triangles = dart.triangles()
assert dart_triangles == 1002


# ---------------------------------------------------------------------
# Geometry, material and detail checks
# ---------------------------------------------------------------------

all_vertices = main.vertices + dart.vertices

min_y = min(co[1] for co in all_vertices)
max_y = max(co[1] for co in all_vertices)
max_radius = max(math.hypot(co[0], co[2]) for co in all_vertices)

assert math.isclose(min_y, DART_TIP_Y, abs_tol=0.0001)
assert math.isclose(max_y, BUTT_Y, abs_tol=0.0001)
assert math.isclose(max_y - min_y, 1900.0, abs_tol=0.0001)
assert max_radius <= 40.0

assert math.isclose(GRIP_REAR[0] - GRIP_REAR[1], 260.0, abs_tol=0.0001)
assert math.isclose(sum(GRIP_REAR) * 0.5, 0.0, abs_tol=0.0001)
assert math.isclose(GRIP_FORWARD[0] - GRIP_FORWARD[1], 240.0, abs_tol=0.0001)
assert math.isclose(sum(GRIP_FORWARD) * 0.5, -320.0, abs_tol=0.0001)

assert math.isclose(ferrule_profile[0][0] - ferrule_profile[-1][0], 90.0)
assert math.isclose(ferrule_profile[2][0] - ferrule_profile[3][0], 20.0)
assert math.isclose(ferrule_profile[1][1] * 2.0, 35.0)
assert math.isclose(shank_profile[7][0] - shank_profile[-1][0], 50.0)
assert math.isclose(DART_TIP_Y + socket_profile[2][0], DART_SEAT_Y)

assert WAIST_HOLE_RADIUS > ROPE_RADIUS
assert 14.0 <= max(row[2] * 2.0 for row in fin_sections) <= 16.0
assert 3.0 <= fin_sections[3][3] * 2.0 <= 4.0

assert POLE_SIDES == 20
assert SHANK_SIDES == 12
assert ROPE_SIDES == 8

assert len(main.detail) == len(main.faces)
assert len(dart.detail) == len(dart.faces)
assert all(v == 1.0 for v in dart.detail)
assert all(0.1 <= v <= 1.0 for v in main.detail)

for fi, material in enumerate(main.materials):
    if material == GLASS:
        centre_y = sum(main.vertices[i][1] for i in main.faces[fi]) / len(main.faces[fi])
        expected = 0.70 if centre_y < -205.0 else 0.50
        assert main.detail[fi] == expected
    else:
        assert main.detail[fi] == DETAIL[material]

total_triangles = main_triangles + dart_triangles
assert total_triangles == 3186
assert total_triangles <= 3200

for material in materials:
    assert sum(
        1 for n in material.node_tree.nodes
        if n.bl_idname == "ShaderNodeBsdfPrincipled"
    ) == 1

    outputs = [
        n for n in material.node_tree.nodes
        if n.bl_idname == "ShaderNodeOutputMaterial"
    ]
    assert len(outputs) == 1
    assert outputs[0].inputs["Surface"].is_linked
    assert not outputs[0].inputs["Displacement"].is_linked


# ---------------------------------------------------------------------
# Two game objects sharing the downstream 2048 texture set
# ---------------------------------------------------------------------

harpoon = main.build("TunaHarpoon", 0.0)
move_dart = dart.build("Move_Dart", DART_SEAT_Y)

move_dart.parent = harpoon
move_dart.matrix_parent_inverse.identity()
move_dart.location = (0.0, DART_SEAT_Y * MM, 0.0)

harpoon["length_metres"] = 1.900
harpoon["butt_y_metres"] = 0.700
harpoon["dart_tip_y_metres"] = -1.200
harpoon["dart_seat_y_metres"] = -1.125
harpoon["shaft_diameter_metres"] = 0.030
harpoon["shank_diameter_metres"] = 0.012
harpoon["shank_ground_length_metres"] = 0.050
harpoon["ferrule_length_metres"] = 0.090
harpoon["ferrule_diameter_metres"] = 0.035
harpoon["ferrule_cone_length_metres"] = 0.020
harpoon["after_grip_length_metres"] = 0.260
harpoon["forward_grip_length_metres"] = 0.240
harpoon["forward_grip_centre_y_metres"] = -0.320
harpoon["rope_diameter_metres"] = 0.011
harpoon["rope_lay_pitch_metres"] = 0.030
harpoon["rope_strands"] = 3
harpoon["shaft_sides"] = POLE_SIDES
harpoon["shank_sides"] = SHANK_SIDES
harpoon["rope_sides"] = ROPE_SIDES
harpoon["assembled_triangle_count"] = total_triangles
harpoon["maximum_axis_radius_metres"] = max_radius * MM
harpoon["origin_description"] = "After-hand grip centre"
harpoon["forward_axis"] = "-Y"
harpoon["up_axis"] = "+Z"
harpoon["target_atlas_occupancy"] = 0.60

move_dart["origin_description"] = "Bronze socket mouth on shank seat"
move_dart["seat_y_metres"] = DART_SEAT_Y * MM
move_dart["bronze_length_metres"] = DART_LENGTH * MM
move_dart["tail_cant_degrees"] = 12.0
move_dart["forward_axis"] = "-Y"
move_dart["includes_spliced_eye"] = True

for obj in (harpoon, move_dart):
    assert len(obj.data.uv_layers) == 0
    assert len(obj.modifiers) == 0
    assert obj.data.attributes["detail"].domain == 'FACE'
    assert obj.data.attributes["detail"].data_type == 'FLOAT'
    assert len(obj.data.attributes["detail"].data) == len(obj.data.polygons)
    assert any(edge.use_seam for edge in obj.data.edges)

assert (
    len(harpoon.data.loop_triangles) +
    len(move_dart.data.loop_triangles)
) == total_triangles

assert len(harpoon.data.loop_triangles) + len(move_dart.data.loop_triangles) <= 3200
