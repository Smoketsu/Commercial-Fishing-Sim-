import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(42871)

# TunaHarpoon
# Construction coordinates are millimetres.
# Mesh coordinates and procedural material coordinates are metres.
# The throwing-hand centre is the origin. Forward is -Y.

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
        self.mat["texture_set"] = ATLAS_NAME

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
        n.location = (column * 205 - 3600, 1800 - row * 210)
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
        return Field(self, n.outputs["Result"])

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
        p = self.vop(
            'MULTIPLY', p, tuple(1.0 / v for v in dimensions)
        )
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
        direction = Vector(direction).normalized()
        p = self.vop('SUBTRACT', self.position, centre)
        along = self.vop('DOT_PRODUCT', p, tuple(direction))
        axis = self.vec(
            along * direction.x,
            along * direction.y,
            along * direction.z
        )
        perpendicular = self.vop('SUBTRACT', p, axis)
        radius = self.vop(
            'DISTANCE', perpendicular, (0.0, 0.0, 0.0)
        )
        end = abs(along).smooth(
            length * 0.26, length * 0.50, 1.0, 0.0
        )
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
            abs(u - v * slope).smooth(
                width * 0.12, width, 1.0, 0.0
            ) *
            abs(v).smooth(length * 0.29, length * 0.50, 1.0, 0.0)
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
        arc = self.op(
            'SQRT', (1.0 - distance * distance).maximum(0.0)
        )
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
# Fine yellowed fibreglass, satin resin and longitudinal abrasion
# ---------------------------------------------------------------------

def make_fibreglass():
    s = Surface(
        "Weathered ivory fibreglass",
        (0.467, 0.420, 0.298), 0.0, 0.535
    )

    aged = s.noise(
        (31, 4.2, 34), 0.95, 0.40, 0.03,
        (0.183, -0.27, 0.091)
    )
    weather = s.noise(
        (96, 23, 89), 1.05, 0.42, 0.055,
        (0.27, -0.086, -0.15)
    )
    dirt = s.noise(
        (219, 87, 231), 1.1, 0.41, 0.075,
        (-0.083, 0.176, 0.219)
    )
    resin = s.noise(
        (674, 341, 612), 0.53, 0.35, 0.018,
        (0.024, 0.179, -0.026)
    )

    drift_x = s.noise(
        (24, 6.1, 27), 0.42, 0.34, 0.01,
        (0.31, -0.24, 0.087)
    )
    drift_z = s.noise(
        (25, 5.7, 23), 0.42, 0.34, 0.01,
        (-0.13, 0.216, 0.042)
    )

    fibres_position = s.vec(
        s.x + (drift_x - 0.5) * 0.00029,
        s.y,
        s.z + (drift_z - 0.5) * 0.00033
    )

    bundles = s.noise(
        (694, 5.4, 728), 0.38, 0.31, 0.004,
        (-0.056, 0.16, 0.132), fibres_position
    )
    rovings = s.noise(
        (1670, 7.3, 1780), 0.26, 0.29, 0.002,
        (0.042, -0.051, 0.013), fibres_position
    )
    filaments = s.noise(
        (2820, 13.1, 2680), 0.17, 0.28, 0.002,
        (-0.031, 0.037, 0.083), fibres_position
    )

    base = s.mix(
        aged.smooth(0.25, 0.74),
        (0.386, 0.338, 0.224),
        (0.552, 0.512, 0.388)
    )

    warm = s.mix(
        weather.smooth(0.29, 0.72),
        (0.343, 0.275, 0.149),
        (0.556, 0.476, 0.319)
    )
    base = s.mix(0.13 + aged * 0.16, base, warm)

    pale_fibres = (
        rovings.smooth(0.49, 0.638) *
        bundles.smooth(0.24, 0.72, 0.40, 0.88)
    )
    deep_fibres = (
        rovings.smooth(0.322, 0.481, 0.38, 0.0) *
        bundles.smooth(0.22, 0.71, 0.48, 1.0)
    )

    base = s.mix(
        pale_fibres * 0.54, base, (0.718, 0.696, 0.586)
    )
    base = s.mix(
        deep_fibres, base, (0.206, 0.180, 0.117)
    )
    base = s.mix(
        filaments.smooth(0.50, 0.662, 0.0, 0.19),
        base, (0.765, 0.738, 0.645)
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
        rovings.smooth(0.32, 0.67),
        (0.171, 0.176, 0.163),
        (0.497, 0.498, 0.454)
    )

    rail_mask = (
        rail * weather.smooth(0.22, 0.68, 0.56, 1.0)
    )
    base = s.mix(rail_mask * 0.79, base, rubbed)

    grey_transfer = (
        rail * bundles.smooth(0.38, 0.65) *
        dirt.smooth(0.30, 0.68, 0.22, 0.79)
    )
    base = s.mix(
        grey_transfer, base, (0.072, 0.078, 0.073)
    )

    wander = (resin - 0.5) * 0.000105
    scratch = None

    for angle, y, length, slope, width in (
        (-0.77, 0.435, 0.122, 0.047, 0.00033),
        (-1.29, 0.212, 0.064, -0.071, 0.00027),
        (-2.62, 0.561, 0.083, 0.057, 0.00035),
        (0.18, -0.483, 0.054, 0.084, 0.00029),
        (2.15, -0.167, 0.047, -0.103, 0.00023),
        (1.84, 0.374, 0.091, 0.071, 0.00032),
        (0.53, -0.548, 0.038, -0.097, 0.00037),
        (2.94, 0.318, 0.079, 0.069, 0.00026),
        (-1.09, 0.524, 0.037, -0.13, 0.00034),
        (0.54, 0.250, 0.118, 0.043, 0.00031),
        (-2.34, -0.565, 0.067, 0.047, 0.00026),
        (2.89, -0.523, 0.101, -0.027, 0.00033),
        (1.33, -0.509, 0.083, 0.019, 0.00028),
        (-0.21, -0.164, 0.046, 0.046, 0.00034),
        (0.69, 0.462, 0.072, -0.031, 0.00024),
        (-2.11, 0.317, 0.093, 0.015, 0.00029),
        (2.49, 0.238, 0.052, -0.039, 0.00032)
    ):
        f = s.cylindrical_line(
            angle, y, 0.015, length, slope, width, wander
        )
        scratch = f if scratch is None else scratch.maximum(f)

    scratch = scratch * resin.smooth(0.20, 0.69, 0.63, 1.0)
    base = s.mix(scratch * 0.84, base, (0.749, 0.730, 0.639))

    rubbed_lines = s.strokes([
        ((0.0139, -0.505, -0.0052), (0.015, 1.0, 0.042), 0.093, 0.0011),
        ((-0.0134, 0.505, -0.0067), (0.018, 1.0, -0.035), 0.106, 0.0009),
        ((0.0076, 0.353, -0.0128), (-0.057, 1.0, -0.032), 0.141, 0.0010),
        ((-0.0145, 0.276, 0.0034), (-0.014, 1.0, -0.061), 0.052, 0.0008),
        ((-0.0080, -0.164, 0.0126), (0.081, 1.0, 0.048), 0.032, 0.0007)
    ])
    base = s.mix(
        rubbed_lines * dirt.smooth(0.25, 0.68, 0.38, 0.74),
        base, (0.084, 0.089, 0.082)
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

    damage = damage * resin.smooth(0.33, 0.65, 0.30, 1.0)

    base = s.mix(
        damage,
        base,
        s.mix(
            rovings.smooth(0.29, 0.67),
            (0.148, 0.127, 0.077),
            (0.486, 0.423, 0.279)
        )
    )

    edge = s.edge_distance((
        0.661, 0.130, -0.130, -0.200,
        -0.440, -0.605, -0.550, 0.620
    ))

    contact = edge.smooth(0.001, 0.032, 1.0, 0.0)
    immediate = edge.smooth(0.0003, 0.0085, 1.0, 0.0)

    grime = (
        contact * weather.smooth(0.27, 0.68, 0.20, 0.74) *
        dirt.smooth(0.22, 0.69, 0.52, 1.0)
    )
    grime = grime.maximum(
        immediate * dirt.smooth(0.27, 0.63, 0.34, 0.87)
    )

    line_contact = (
        s.z.smooth(-0.0148, -0.0100, 1.0, 0.0) *
        abs(s.x).smooth(0.0005, 0.0065, 1.0, 0.0)
    )

    grime = grime.maximum(line_contact * dirt * 0.64)
    base = s.mix(grime, base, (0.043, 0.038, 0.026))

    salt = (
        immediate * resin.smooth(0.49, 0.68, 0.0, 0.53) *
        weather.smooth(0.25, 0.67, 0.31, 1.0)
    )
    base = s.mix(salt, base, (0.662, 0.647, 0.569))

    tea = (
        abs(s.y + 0.605).smooth(0.001, 0.024, 1.0, 0.0) *
        weather.smooth(0.31, 0.67, 0.11, 0.57)
    )
    base = s.mix(tea, base, (0.161, 0.084, 0.033))

    rough = 0.483 + resin * 0.076 + weather * 0.025
    rough = rough + rail_mask * 0.035 + damage * 0.041
    rough = rough - grime * 0.046 + salt * 0.047
    rough = rough.maximum(0.45).minimum(0.60)

    height = (
        rovings * 0.29 + filaments * 0.19 +
        bundles * 0.075 + resin * 0.10
    )
    height = height + rail * (rovings - 0.5) * 0.21
    height = height - scratch * 0.66 - damage * 0.60
    height = height - rubbed_lines * 0.28 + salt * 0.19

    return s.finish(
        base, rough, height=height,
        strength=0.39, distance=0.00019
    )


# ---------------------------------------------------------------------
# Wound cord grips
# ---------------------------------------------------------------------

def make_grip():
    s = Surface(
        "Worn wound black cord",
        (0.023, 0.026, 0.025), 0.0, 0.62
    )

    wear = s.noise(
        (26, 11, 31), 1.35, 0.43, 0.12,
        (-0.37, 0.15, 0.235)
    )
    slow = s.noise(
        (12, 6.3, 13), 0.75, 0.36, 0.035,
        (0.51, -0.24, 0.19)
    )
    variation = s.noise(
        (14, 33, 16), 0.60, 0.34, 0.025,
        (0.177, -0.09, 0.043)
    )
    yarn = s.noise(
        (346, 182, 333), 0.65, 0.37, 0.06,
        (-0.13, 0.27, 0.072)
    )
    dirt = s.noise(
        (112, 61, 107), 1.15, 0.42, 0.13,
        (0.14, 0.059, -0.133)
    )
    torn = s.noise(
        (284, 73, 258), 0.75, 0.37, 0.085,
        (0.18, 0.22, -0.12)
    )

    drift = (slow - 0.5) * 0.42 + (variation - 0.5) * 0.125
    phase, fraction, wave, crown = s.winding(0.00565, drift, 0.17)

    valley = wave.smooth(-0.995, -0.52, 1.0, 0.0)
    overlap = (
        fraction.smooth(0.045, 0.19) *
        fraction.smooth(0.19, 0.43, 1.0, 0.0)
    )

    turn_pressure = s.noise(
        (10, 79, 12), 0.60, 0.37, 0.025,
        (-0.08, 0.057, 0.19)
    )

    angle = s.angle()

    twist = s.op(
        'SINE',
        phase * (TAU * 2.0) + angle * 9.0 + (yarn - 0.5) * 1.1
    ).smooth(-0.92, 0.91)

    fine = s.noise(
        (217, 469, 203), 0.55, 0.35, 0.06,
        (-0.053, -0.14, 0.08)
    )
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
    flattened = (
        pressure * turn_pressure.smooth(0.29, 0.67, 0.34, 1.0)
    )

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
        flattened * crown * 0.25,
        base, burnished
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
        (0.0098, -0.437, 0.0111),
        (0.025, 0.031, 0.023)
    )
    end_wear = edge.smooth(0.0003, 0.0125, 1.0, 0.0)
    fray = (
        end_wear * torn.smooth(0.28, 0.68, 0.13, 1.0) *
        damaged_end
    )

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
    height = height + fray * 0.55 + loose * 0.47
    height = height + salt * 0.14 + glue * 0.13

    return s.finish(
        base, rough, height=height * cord_mask,
        strength=0.36, distance=0.00124
    )


# ---------------------------------------------------------------------
# Rubber cap with a scuffed grey perimeter
# ---------------------------------------------------------------------

def make_rubber():
    s = Surface(
        "Scuffed black rubber",
        (0.017, 0.020, 0.019), 0.0, 0.61
    )

    rubber = s.noise(
        (382, 347, 394), 0.68, 0.38, 0.045
    )
    wear = s.noise(
        (74, 52, 83), 1.12, 0.40, 0.08,
        (0.14, -0.11, 0.28)
    )
    abrasion = s.noise(
        (361, 174, 331), 0.72, 0.38, 0.05,
        (-0.08, 0.045, 0.19)
    )

    base = s.mix(
        rubber.smooth(0.28, 0.72),
        (0.0060, 0.0070, 0.0072),
        (0.024, 0.027, 0.026)
    )

    radius = s.op('SQRT', s.x * s.x + s.z * s.z)
    end = s.y.smooth(0.689, 0.699)

    rim = (
        end * radius.smooth(0.0106, 0.0154) *
        wear.smooth(0.24, 0.69, 0.41, 1.0)
    )
    lip = abs(s.y - 0.665).smooth(
        0.0003, 0.005, 1.0, 0.0
    )

    worn = rim.maximum(lip * wear * 0.74)

    grey_rubber = s.mix(
        abrasion.smooth(0.29, 0.69),
        (0.041, 0.044, 0.043),
        (0.125, 0.128, 0.121)
    )
    base = s.mix(worn, base, grey_rubber)

    side_scuffs = s.strokes([
        ((0.0172, 0.6860, -0.0052), (-0.09, 0.96, -0.25), 0.021, 0.0011),
        ((-0.0120, 0.6650, -0.0141), (0.64, 0.59, -0.53), 0.009, 0.0010),
        ((-0.0174, 0.6921, -0.0048), (-0.08, 0.92, 0.27), 0.010, 0.0012)
    ])

    side_scuffs = (
        side_scuffs * abrasion.smooth(0.22, 0.71, 0.42, 1.0)
    )
    base = s.mix(
        side_scuffs * 0.68, base, (0.098, 0.100, 0.094)
    )

    recess = abs(s.y - 0.669).smooth(
        0.0003, 0.0037, 1.0, 0.0
    )
    seat = s.y.smooth(0.661, 0.665, 1.0, 0.0)

    salt = (
        seat.maximum(recess * 0.72) *
        rubber.smooth(0.49, 0.71, 0.0, 0.37)
    )
    base = s.mix(salt, base, (0.306, 0.296, 0.258))

    rough = 0.53 + rubber * 0.13 + worn * 0.10
    rough = rough - side_scuffs * 0.05 + salt * 0.13

    height = (
        rubber * 0.22 - side_scuffs * 0.47 +
        salt * 0.21 - worn * abrasion * 0.13
    )

    return s.finish(
        base, rough, height=height,
        strength=0.40, distance=0.00030
    )


# ---------------------------------------------------------------------
# Galvanised ferrule, physical rivets and subdued zinc grain
# ---------------------------------------------------------------------

def make_galvanised(rivet=False):
    s = Surface(
        "Peened steel rivets" if rivet else "Dull galvanised ferrule",
        (0.296, 0.310, 0.315), 0.93, 0.51
    )

    zinc = s.noise(
        (307, 235, 318), 0.66, 0.38, 0.025,
        (0.027, 0.116, -0.193)
    )
    weather = s.noise(
        (92, 43, 97), 0.75, 0.38, 0.035,
        (-0.081, 0.230, 0.107)
    )
    grain = s.noise(
        (865, 721, 837), 0.37, 0.33, 0.012,
        (0.131, -0.052, 0.037)
    )
    oxide = s.noise(
        (389, 216, 365), 0.72, 0.39, 0.045,
        (-0.013, -0.073, 0.245)
    )

    p = s.vop('MULTIPLY', s.position, (423, 397, 431))
    cells = s.node("ShaderNodeTexVoronoi", s.depth(p))
    cells.voronoi_dimensions = '3D'
    cells.feature = 'F1'
    cells.distance = 'EUCLIDEAN'
    s.connect(p, cells.inputs["Vector"])
    cells.inputs["Scale"].default_value = 1.0
    cells.inputs["Randomness"].default_value = 0.97
    facets = s.separate(cells.outputs["Color"])[0]

    base = s.mix(
        zinc.smooth(0.24, 0.75),
        (0.267, 0.280, 0.287),
        (0.328, 0.343, 0.346)
    )
    spangle = s.mix(
        facets,
        (0.252, 0.265, 0.270),
        (0.356, 0.370, 0.371)
    )
    base = s.mix(0.12 + weather * 0.10, base, spangle)

    turning = s.noise(
        (51, 970, 57), 0.22, 0.31, 0.006,
        (-0.04, 0.024, 0.037)
    )
    scrape = s.noise(
        (817, 25, 776), 0.35, 0.33, 0.01,
        (0.103, -0.21, 0.174)
    )

    chafe = (
        (s.x * 49.0 + s.z * 17.0).smooth(0.28, 0.88) *
        weather.smooth(0.27, 0.68, 0.34, 1.0) *
        scrape.smooth(0.25, 0.66, 0.17, 0.78)
    )

    scores = s.strokes([
        ((0.0171, -0.636, 0.0026), (-0.035, 1, 0.075), 0.044, 0.00055),
        ((-0.0152, -0.626, 0.0081), (0.112, 1, 0.223), 0.019, 0.00060),
        ((0.0046, -0.646, 0.0166), (-0.21, 1, 0.046), 0.028, 0.00053),
        ((-0.0081, -0.668, 0.0151), (0.26, 1, 0.15), 0.013, 0.00059),
        ((0.0093, -0.633, -0.0144), (-0.10, 1, -0.069), 0.028, 0.00052),
        ((0.0164, -0.657, 0.0053), (-0.09, 1, 0.16), 0.023, 0.00057)
    ])

    pin_distance = None

    for yy in (-0.622, -0.657):
        d = s.op(
            'SQRT',
            (s.y - yy) * (s.y - yy) + s.z * s.z
        )
        pin_distance = (
            d if pin_distance is None
            else pin_distance.minimum(d)
        )

    flank = abs(s.x).smooth(0.0135, 0.0162)
    seat = (
        abs(pin_distance - 0.00350).smooth(
            0.00008, 0.00071, 1.0, 0.0
        ) * flank
    )

    if rivet:
        seat = (
            pin_distance.smooth(0.00265, 0.00348) * flank
        )

    edge = s.edge_distance((-0.605, -0.6065, -0.695))
    rim = edge.smooth(0.0002, 0.0027, 1.0, 0.0)

    bright = chafe.maximum(scores * 0.77)
    bright = bright.maximum(rim * grain * 0.30)

    if rivet:
        bright = bright.maximum(
            grain.smooth(0.28, 0.70, 0.12, 0.39)
        )

    base = s.mix(bright, base, (0.441, 0.457, 0.454))

    welding = abs(s.y + 0.695).smooth(
        0.001, 0.011, 1.0, 0.0
    )

    underneath = (
        abs(s.x).smooth(0.0008, 0.0054, 1.0, 0.0) *
        s.z.smooth(-0.012, -0.004, 1.0, 0.0)
    )

    corrosion = (
        welding.maximum(seat * 0.94).maximum(rim * 0.39)
        .maximum(underneath * 0.48)
    )

    corrosion = (
        corrosion * oxide.smooth(0.27, 0.70, 0.35, 0.80)
    )

    tea_color = s.mix(
        oxide.smooth(0.30, 0.70),
        (0.053, 0.028, 0.012),
        (0.181, 0.087, 0.032)
    )

    base = s.mix(corrosion, base, tea_color)

    shadow = seat * (0.57 + oxide * 0.32)
    base = s.mix(shadow, base, (0.034, 0.026, 0.018))

    salt = (
        rim.maximum(seat) * grain.smooth(0.56, 0.71) *
        zinc.smooth(0.32, 0.69, 0.05, 0.30)
    )
    base = s.mix(salt, base, (0.491, 0.501, 0.465))

    rough = 0.483 + zinc * 0.055
    rough = rough - bright * 0.065 + corrosion * 0.091
    rough = rough + shadow * 0.072 + salt * 0.10

    if not rivet:
        cone = s.y.smooth(-0.677, -0.673, 1.0, 0.0)
        rough = s.lerp(
            cone, rough, 0.491 + grain * 0.025 + welding * 0.025
        )

    metallic = (
        (0.95 - corrosion * 0.61) *
        (1.0 - shadow * 0.53) *
        (1.0 - salt * 0.74)
    )

    height = (
        grain * 0.19 + facets * 0.046 + turning * 0.12 -
        scores * 0.54 + corrosion * 0.17 +
        salt * 0.22 - shadow * 0.34
    )

    return s.finish(
        base, rough, metallic, height, 0.39, 0.00020
    )


# ---------------------------------------------------------------------
# Even dull steel with a longitudinal tea stain at the weld
# ---------------------------------------------------------------------

def make_shank():
    s = Surface(
        "Dull galvanised shank",
        (0.296, 0.308, 0.313), 0.94, 0.53
    )

    satin = s.noise(
        (183, 18, 194), 0.49, 0.35, 0.015,
        (0.025, -0.019, 0.074)
    )
    brush = s.noise(
        (913, 12, 871), 0.32, 0.32, 0.005,
        (0.093, 0.054, -0.071)
    )
    fine = s.noise(
        (1031, 863, 994), 0.32, 0.33, 0.012,
        (0.083, -0.038, 0.057)
    )
    wear = s.noise(
        (101, 24, 109), 0.60, 0.36, 0.02,
        (-0.072, 0.042, 0.139)
    )

    steel = s.mix(
        satin.smooth(0.24, 0.75),
        (0.273, 0.286, 0.292),
        (0.318, 0.332, 0.337)
    )
    steel = s.mix(
        brush.smooth(0.30, 0.70, 0.025, 0.16),
        steel, (0.375, 0.388, 0.391)
    )

    scratch_a = s.vec(
        s.x + s.y * 0.021, s.y, s.z - s.y * 0.014
    )
    scratch_b = s.vec(
        s.x - s.y * 0.091, s.y, s.z + s.y * 0.073
    )

    groove_a = s.noise(
        (935, 17, 897), 0.26, 0.31, 0.006,
        (0.023, -0.041, 0.061), scratch_a
    )
    groove_b = s.noise(
        (821, 42, 867), 0.28, 0.32, 0.009,
        (-0.067, 0.113, 0.078), scratch_b
    )

    score_a = (
        groove_a.smooth(0.578, 0.706) *
        wear.smooth(0.27, 0.66, 0.19, 0.80)
    )
    score_b = (
        groove_b.smooth(0.615, 0.720) *
        satin.smooth(0.31, 0.70, 0.09, 0.65)
    )

    crossing = score_a.maximum(score_b)
    shoulder = (
        groove_a.smooth(0.48, 0.567) *
        groove_a.smooth(0.567, 0.642, 1.0, 0.0)
    )

    steel = s.mix(
        crossing * 0.39, steel, (0.158, 0.172, 0.179)
    )
    steel = s.mix(
        shoulder * 0.12, steel, (0.427, 0.440, 0.443)
    )

    individual = s.strokes([
        ((0.0055, -0.759, 0.0020), (-0.012, 1, 0.029), 0.071, 0.00053),
        ((-0.0046, -0.886, -0.0036), (0.026, 1, -0.032), 0.047, 0.00051),
        ((0.0027, -0.948, 0.0052), (0.063, 1, -0.031), 0.044, 0.00058),
        ((0.0059, -1.009, -0.0004), (0.003, 1, 0.027), 0.064, 0.00050),
        ((-0.0035, -1.073, 0.0047), (0.042, 1, 0.032), 0.039, 0.00052),
        ((0.0043, -0.818, -0.0040), (0.032, 1, 0.036), 0.051, 0.00053),
        ((0.0050, -0.911, 0.0030), (0.16, 1, -0.26), 0.013, 0.00055),
        ((-0.0058, -0.793, 0.0006), (0.05, 1, 0.32), 0.012, 0.00051)
    ])

    individual = (
        individual * wear.smooth(0.22, 0.70, 0.49, 1.0)
    )
    steel = s.mix(
        individual * 0.51, steel, (0.436, 0.451, 0.453)
    )

    nicks = s.patches([
        ((0.0058, -0.744, -0.0008), (0.00085, 0.0013, 0.00091)),
        ((-0.0033, -0.857, 0.0049), (0.00092, 0.0016, 0.00081)),
        ((0.0012, -0.974, 0.0058), (0.0011, 0.0009, 0.00073)),
        ((-0.0057, -1.061, -0.0014), (0.00089, 0.0013, 0.00095)),
        ((0.0044, -0.831, -0.0038), (0.00075, 0.0011, 0.00091))
    ])

    pits = fine.smooth(0.667, 0.758)
    steel = s.mix(nicks * 0.68, steel, (0.112, 0.117, 0.113))
    steel = s.mix(pits * 0.35, steel, (0.117, 0.122, 0.120))

    root = abs(s.y + 0.697).smooth(
        0.0005, 0.050, 1.0, 0.0
    )
    root = root * root

    stain_fibres = s.noise(
        (518, 9.0, 488), 0.38, 0.35, 0.011,
        (0.148, -0.094, 0.186)
    )

    underneath = (
        s.z.smooth(-0.0059, -0.0031, 1.0, 0.0) *
        abs(s.x).smooth(0.0008, 0.0042, 1.0, 0.0)
    )

    tea = (
        root * (0.43 + stain_fibres * 0.43) +
        underneath * (0.035 + stain_fibres * 0.076)
    ).clamp()

    tea_color = s.mix(
        stain_fibres.smooth(0.28, 0.70),
        (0.111, 0.058, 0.026),
        (0.218, 0.125, 0.056)
    )
    steel = s.mix(tea, steel, tea_color)

    ground = s.y.smooth(-1.101, -1.0975, 1.0, 0.0)

    file_position = s.vec(
        s.x, s.y + s.x * 0.35 - s.z * 0.21, s.z
    )

    file_mark = s.noise(
        (72, 904, 70), 0.23, 0.31, 0.008,
        (0.031, -0.071, 0.014), file_position
    )
    cuts = file_mark.smooth(0.53, 0.685)

    ground_steel = s.mix(
        brush.smooth(0.25, 0.72),
        (0.296, 0.315, 0.324),
        (0.381, 0.398, 0.404)
    )
    ground_steel = s.mix(
        cuts * 0.30, ground_steel, (0.226, 0.243, 0.250)
    )
    steel = s.mix(ground, steel, ground_steel)

    rough = 0.491 + brush * 0.061 + crossing * 0.026
    rough = rough - shoulder * 0.012 - individual * 0.017
    rough = rough + tea * 0.061 + nicks * 0.034
    rough = s.lerp(ground, rough, 0.472 + cuts * 0.061)
    rough = rough.maximum(0.45).minimum(0.60)

    metallic = 0.958 - tea * 0.58 - pits * 0.094
    metallic = s.lerp(ground, metallic, 0.965)

    height = brush * 0.18 - crossing * 0.39
    height = height + shoulder * 0.081 - individual * 0.51
    height = height - nicks * 0.79 - pits * 0.47
    height = height + stain_fibres * root * 0.11
    height = s.lerp(ground, height, brush * 0.11 - cuts * 0.38)

    return s.finish(
        steel, rough, metallic, height, 0.43, 0.00019
    )


def make_weld():
    s = Surface(
        "Heat-coloured weld bead",
        (0.205, 0.192, 0.164), 0.90, 0.54
    )

    cast = s.noise(
        (407, 356, 399), 0.75, 0.41, 0.07,
        (0.112, -0.037, 0.041)
    )
    heat = s.noise(
        (166, 221, 151), 0.83, 0.41, 0.06,
        (-0.088, 0.073, -0.043)
    )
    oxide = s.noise((713, 635, 694), 0.37, 0.35, 0.025)

    ripple = s.op(
        'COSINE',
        s.angle() * 17.0 + s.y * 735.0 +
        (cast - 0.5) * 3.9 + (heat - 0.5) * 2.3
    ).smooth(-0.90, 0.92)

    base = s.mix(
        cast, (0.129, 0.136, 0.142), (0.310, 0.314, 0.303)
    )

    blue = heat.smooth(0.28, 0.50, 0.57, 0.0)
    base = s.mix(blue, base, (0.072, 0.094, 0.125))

    tea = heat.smooth(0.44, 0.69, 0.12, 0.73)
    base = s.mix(tea, base, (0.156, 0.078, 0.032))
    base = s.mix(ripple * 0.11, base, (0.365, 0.378, 0.369))

    return s.finish(
        base, 0.473 + cast * 0.11 + tea * 0.084,
        0.94 - tea * 0.45,
        ripple * 0.36 + cast * 0.39 + oxide * 0.16,
        0.46, 0.00039
    )


# ---------------------------------------------------------------------
# Hard-laid rope
# rope_frame.xy is the transported radial direction.
# rope_frame.z is continuous accumulated length in metres.
# ---------------------------------------------------------------------

def make_rope():
    s = Surface(
        "Hard-laid three-strand tarred line",
        (0.029, 0.021, 0.014), 0.0, 0.56
    )

    u, v, arc = s.separate(s.attribute("rope_frame"))
    angle = s.op('ARCTAN2', v, u)
    local = s.vec(u * 0.0055, arc, v * 0.0055)

    slow = s.noise(
        (22, 5.7, 23), 0.65, 0.36, 0.015,
        (0.124, 0.051, -0.093), local
    )
    hemp = s.noise(
        (437, 83, 418), 0.42, 0.34, 0.018,
        (-0.063, 0.184, 0.022), local
    )
    tar = s.noise(
        (61, 19, 57), 0.73, 0.38, 0.027,
        (0.072, -0.232, 0.139), local
    )
    fine = s.noise(
        (871, 347, 843), 0.34, 0.33, 0.014,
        (0.147, -0.089, 0.038), local
    )

    turn = angle - arc * (TAU / 0.030)
    lay = turn * 3.0 + (slow - 0.5) * 0.28

    wave = s.op('COSINE', lay)
    fraction = s.op('FRACT', lay / TAU + 0.5)
    d = abs(fraction - 0.5) * 2.0

    arc_crown = s.op(
        'SQRT', (1.0 - d * d).maximum(0.0)
    )

    crown = arc_crown * 0.65 + (wave * 0.5 + 0.5) * 0.35
    groove = wave.smooth(-0.996, -0.46, 1.0, 0.0)
    strand = s.op('SINE', turn + 0.32)

    yarn = s.op(
        'COSINE',
        lay * 6.0 + arc * 351.0 + (hemp - 0.5) * 0.62
    ).smooth(-0.96, 0.94)

    fibre = s.op(
        'SINE',
        lay * 11.0 + arc * 689.0 + (fine - 0.5) * 1.15
    ).smooth(-0.93, 0.94)

    base = s.mix(
        tar.smooth(0.23, 0.75),
        (0.0100, 0.0078, 0.0058),
        (0.0195, 0.0148, 0.0101)
    )

    crown_color = s.mix(
        hemp.smooth(0.24, 0.73),
        (0.034, 0.024, 0.015),
        (0.052, 0.038, 0.024)
    )

    base = s.mix(
        crown * (0.79 + strand * 0.065),
        base, crown_color
    )

    base = s.mix(
        groove * 0.95, base, (0.0030, 0.0023, 0.0017)
    )

    base = s.mix(
        yarn * crown * 0.11, base, (0.076, 0.055, 0.034)
    )

    polished = crown * (0.33 + slow * 0.49)
    surface_wear = (
        hemp.smooth(0.57, 0.71) *
        tar.smooth(0.39, 0.72) * crown
    )
    base = s.mix(
        surface_wear * 0.16, base, (0.089, 0.067, 0.041)
    )

    tie_zone = s.edge_distance((-0.550, 0.620)).smooth(
        0.001, 0.008, 1.0, 0.0
    )
    end_zone = s.edge_distance((-1.100, 0.700)).smooth(
        0.003, 0.018, 1.0, 0.0
    )

    salt = (
        tie_zone.maximum(end_zone * 0.51) *
        fine.smooth(0.59, 0.73) *
        tar.smooth(0.28, 0.69, 0.03, 0.19)
    )
    base = s.mix(salt, base, (0.259, 0.249, 0.207))

    rough = 0.526 + hemp * 0.10 + groove * 0.10
    rough = rough - polished * 0.16
    rough = rough + surface_wear * 0.063 + salt * 0.12

    height = crown * 0.98 - groove * 0.31
    height = height + yarn * 0.076 + fibre * 0.034
    height = height + (hemp - 0.5) * 0.070 + salt * 0.10

    return s.finish(
        base, rough, height=height,
        strength=0.53, distance=0.00117
    )


def make_serving():
    s = Surface(
        "Fine tarred seine-twine serving",
        (0.020, 0.016, 0.011), 0.0, 0.48
    )

    u, v, arc = s.separate(s.attribute("rope_frame"))
    angle = s.op('ARCTAN2', v, u)
    local = s.vec(u * 0.0055, arc, v * 0.0055)

    cord = s.noise(
        (417, 266, 396), 0.55, 0.36, 0.045,
        (0.22, -0.28, 0.045), local
    )
    coat = s.noise(
        (53, 33, 57), 1.0, 0.40, 0.06,
        (0.09, -0.047, 0.132), local
    )
    slow = s.noise(
        (13, 12, 15), 0.69, 0.36, 0.03,
        (-0.27, 0.19, 0.22), local
    )
    tension = s.noise(
        (22, 72, 25), 0.58, 0.36, 0.017,
        (0.093, 0.118, -0.073), local
    )
    fine = s.noise(
        (642, 493, 673), 0.42, 0.35, 0.022,
        (-0.035, 0.04, 0.119), local
    )

    phase = (
        arc / 0.00127 - angle / TAU +
        (slow - 0.5) * 0.31 + (tension - 0.5) * 0.16
    )

    wave = s.op('COSINE', phase * TAU)
    d = abs(s.op('FRACT', phase + 0.5) - 0.5) * 2.0
    crown = s.op('SQRT', (1.0 - d * d).maximum(0.0))
    valley = wave.smooth(-0.996, -0.50, 1.0, 0.0)

    twist = s.op(
        'SINE',
        phase * TAU * 2.0 + angle * 7.0 + (cord - 0.5) * 1.6
    ).smooth(-0.95, 0.95)

    base = s.mix(
        cord.smooth(0.27, 0.72),
        (0.0031, 0.0027, 0.0020),
        (0.0165, 0.0138, 0.0103)
    )
    base = s.mix(crown * 0.70, base, (0.031, 0.024, 0.016))
    base = s.mix(twist * crown * 0.095, base, (0.051, 0.043, 0.032))
    base = s.mix(valley * 0.93, base, (0.0016, 0.0015, 0.0012))

    resin = s.mix(
        coat.smooth(0.26, 0.72),
        (0.012, 0.010, 0.007), (0.033, 0.026, 0.017)
    )
    cover = coat.smooth(0.26, 0.72, 0.17, 0.38) + valley * 0.10
    base = s.mix(cover, base, resin)

    edge = s.edge_distance((-1.113, -1.100, -1.081, 0.681, 0.700))
    edge = edge.smooth(0.0002, 0.0055, 1.0, 0.0)

    salt = (
        edge * fine.smooth(0.51, 0.71, 0.0, 0.27) *
        cord.smooth(0.29, 0.69, 0.35, 1.0)
    )
    base = s.mix(salt, base, (0.238, 0.229, 0.196))

    rough = coat.smooth(0.25, 0.73, 0.39, 0.56)
    rough = rough + cord * 0.046 - crown * 0.044
    rough = rough + valley * 0.048 + salt * 0.20

    height = (crown * 0.93 - valley * 0.14) * (1.0 - cover * 0.32)
    height = height + (cord - 0.5) * 0.12 + (twist - 0.5) * 0.065
    height = height + fine * 0.055 + cover * 0.13 + salt * 0.19

    return s.finish(
        base, rough, height=height,
        strength=0.39, distance=0.00058
    )


def make_rope_cut():
    s = Surface(
        "Whipped cut rope end",
        (0.075, 0.051, 0.028), 0.0, 0.68
    )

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
        (0.025, 0.017, 0.009),
        (0.169, 0.123, 0.071)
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
# Four close pale twine turns, knots and short ends
# ---------------------------------------------------------------------

def make_pale_twine(knot=False):
    s = Surface(
        "Pale twine knot and ends" if knot else "Four-turn pale ties",
        (0.376, 0.315, 0.211), 0.0, 0.70
    )

    fibre = s.noise(
        (545, 413, 531), 0.70, 0.37, 0.07,
        (0.04, -0.031, -0.24)
    )
    damp = s.noise(
        (86, 184, 107), 1.20, 0.44, 0.11,
        (-0.11, 0.104, 0.061)
    )
    dirt = s.noise(
        (287, 264, 275), 0.85, 0.38, 0.08,
        (0.069, 0.372, -0.094)
    )

    if knot:
        u, v, arc = s.separate(s.attribute("rope_frame"))
        angle = s.op('ARCTAN2', v, u)
        twist = s.op('COSINE', angle * 3.0 - arc * 2800.0)
        crown = twist.smooth(-1.0, 1.0, 0.47, 0.91)
        valley = twist.smooth(-0.99, -0.61, 0.40, 0.0)
    else:
        angle = s.angle()
        front = abs(s.y + 0.550).smooth(
            0.005, 0.020, 1.0, 0.0
        )

        local_y = s.y - s.lerp(front, 0.620, -0.550)

        drift = (
            s.op('SINE', angle + 0.38) * 0.000105 +
            (damp - 0.5) * 0.00021
        )
        drift = drift * (front * 2.0 - 1.0)
        local_y = local_y - drift

        nearest = None

        for i, centre in enumerate(
            (-0.00191, -0.00065, 0.00059, 0.00191)
        ):
            deviation = s.op(
                'SINE', angle * (2.0 + i) + i * 1.71
            ) * (0.000029 + 0.000007 * i)

            dist = abs(local_y - centre - deviation)
            nearest = dist if nearest is None else nearest.minimum(dist)

        across = nearest / 0.000675

        crown = s.op(
            'SQRT', (1.0 - across * across).maximum(0.0)
        )
        valley = nearest.smooth(0.00040, 0.000655)

        twist = s.op(
            'SINE',
            angle * 29.0 + local_y * 4110.0 +
            (fibre - 0.5) * 1.5
        )

    base = s.mix(
        fibre.smooth(0.25, 0.72),
        (0.207, 0.170, 0.102),
        (0.591, 0.513, 0.365)
    )
    base = s.mix(crown * 0.32, base, (0.653, 0.575, 0.411))
    base = s.mix(valley * 0.80, base, (0.076, 0.058, 0.030))

    stain = (
        damp.smooth(0.32, 0.70) *
        dirt.smooth(0.23, 0.71, 0.25, 0.78)
    )
    base = s.mix(stain, base, (0.115, 0.088, 0.049))

    salt = (
        fibre.smooth(0.54, 0.73) *
        damp.smooth(0.29, 0.67, 0.05, 0.48)
    )
    base = s.mix(salt, base, (0.717, 0.680, 0.557))

    height = (
        crown * 0.89 - valley * 0.23 +
        fibre * 0.16 + twist * 0.055 + salt * 0.095
    )

    return s.finish(
        base, 0.62 + fibre * 0.18 - stain * 0.14,
        height=height, strength=0.46,
        distance=0.00029 if knot else 0.00076
    )


# ---------------------------------------------------------------------
# Cast bronze and actual filed facets
# ---------------------------------------------------------------------

def make_bronze(ground=False, bore=False):
    name = (
        "Filed pale bronze cutting facets" if ground else
        "Patinated bronze bore" if bore else
        "Black-brown cast bronze lily"
    )

    preview = (
        (0.446, 0.371, 0.211) if ground
        else (0.130, 0.085, 0.045)
    )

    s = Surface(name, preview, 0.89, 0.56)

    cast = s.noise(
        (491, 446, 483), 0.60, 0.38, 0.032,
        (0.063, 0.104, -0.071)
    )
    pits = s.noise(
        (917, 843, 898), 0.33, 0.34, 0.019,
        (-0.014, 0.086, 0.024)
    )
    patina = s.noise(
        (106, 81, 113), 0.89, 0.40, 0.048,
        (0.131, -0.193, 0.072)
    )
    verdigris = s.noise(
        (378, 345, 396), 0.66, 0.38, 0.047,
        (0.074, 0.016, -0.039)
    )

    base = s.mix(
        cast.smooth(0.26, 0.73),
        (0.099, 0.064, 0.034),
        (0.161, 0.106, 0.057)
    )

    blackened = s.mix(
        patina.smooth(0.28, 0.72),
        (0.010, 0.007, 0.004),
        (0.059, 0.038, 0.020)
    )

    oxide = (
        patina.smooth(0.40, 0.71, 0.035, 0.35) *
        cast.smooth(0.23, 0.70, 0.61, 1.0)
    )

    base = s.mix(oxide, base, blackened)

    hole_radius = s.op(
        'SQRT',
        (s.y + 1.154) * (s.y + 1.154) + s.z * s.z
    )

    hole = abs(hole_radius - 0.00425).smooth(
        0.00015, 0.00125, 1.0, 0.0
    )
    hole = hole * abs(s.y + 1.154).smooth(
        0.0050, 0.0090, 1.0, 0.0
    )

    radial = s.op('SQRT', s.x * s.x + s.z * s.z)
    mouth = (
        abs(s.y + 1.125).smooth(0.0003, 0.0030, 1.0, 0.0) *
        radial.smooth(0.0062, 0.0081, 1.0, 0.0)
    )

    recesses = s.patches([
        ((0.0044, -1.1400, 0.0051), (0.0060, 0.008, 0.0042)),
        ((-0.0047, -1.1390, 0.0050), (0.0062, 0.009, 0.0041)),
        ((0.0000, -1.1305, 0.0088), (0.0068, 0.008, 0.0043)),
        ((0.0069, -1.1715, 0.0010), (0.0045, 0.005, 0.0038)),
        ((-0.0076, -1.1710, -0.0011), (0.0048, 0.005, 0.0038)),
        ((0.0000, -1.1450, -0.0054), (0.0054, 0.008, 0.0034)),
        ((0.0015, -1.1360, 0.0064), (0.0044, 0.008, 0.0035))
    ])

    hollow = recesses.maximum(hole * 0.74).maximum(mouth * 0.39)
    hollow = hollow * patina.smooth(0.18, 0.68, 0.65, 1.0)

    base = s.mix(hollow * 0.88, base, (0.009, 0.006, 0.0035))

    green = (
        hollow * verdigris.smooth(0.53, 0.694) *
        pits.smooth(0.28, 0.69, 0.13, 0.56)
    )
    green_color = s.mix(
        verdigris.smooth(0.30, 0.70),
        (0.014, 0.039, 0.026),
        (0.063, 0.138, 0.094)
    )

    base = s.mix(green, base, green_color)

    rope_rub = s.patches([
        ((0.0053, -1.1520, -0.0036), (0.0026, 0.0058, 0.0039)),
        ((-0.0053, -1.1515, -0.0038), (0.0026, 0.0058, 0.0039))
    ])

    rubbed = (
        rope_rub.maximum(hole * 0.43) *
        cast.smooth(0.23, 0.70, 0.41, 0.82)
    )
    base = s.mix(rubbed, base, (0.225, 0.156, 0.082))

    casting_pits = (
        pits.smooth(0.614, 0.735) *
        patina.smooth(0.25, 0.70, 0.33, 0.91)
    )

    base = s.mix(
        casting_pits * 0.42, base, (0.038, 0.024, 0.012)
    )

    rough = 0.507 + cast * 0.112 + oxide * 0.059
    rough = rough + hollow * 0.041 - rubbed * 0.047 + green * 0.054
    rough = rough.maximum(0.50).minimum(0.65)

    metallic = (
        (0.94 - oxide * 0.31 - hollow * 0.18) *
        (1.0 - green * 0.87) + rubbed * 0.08
    )

    height = (
        cast * 0.37 + pits * 0.28 -
        casting_pits * 0.59 + green * 0.30
    )

    if ground:
        file_position_a = s.vec(
            s.x, s.y + s.x * 0.79 - s.z * 0.33, s.z
        )
        file_position_b = s.vec(
            s.x, s.y - s.x * 0.63 + s.z * 0.69, s.z
        )

        file_a = s.noise(
            (44, 946, 59), 0.22, 0.31, 0.006,
            (0.031, -0.071, 0.014), file_position_a
        )
        file_b = s.noise(
            (54, 781, 62), 0.24, 0.32, 0.009,
            (-0.028, 0.045, 0.035), file_position_b
        )

        cuts_a = file_a.smooth(0.515, 0.676)
        cuts_b = file_b.smooth(0.551, 0.689)
        cuts = cuts_a.maximum(cuts_b * 0.73)

        base = s.mix(
            file_a.smooth(0.25, 0.72),
            (0.360, 0.299, 0.166),
            (0.526, 0.451, 0.277)
        )

        base = s.mix(
            cuts * 0.34, base, (0.244, 0.199, 0.119)
        )

        back = s.y.smooth(-1.187, -1.164)
        dirty = back * (0.18 + patina * 0.37)

        base = s.mix(dirty, base, (0.135, 0.091, 0.046))

        rough = 0.397 + file_b * 0.076
        rough = rough + cuts * 0.048 + dirty * 0.108

        metallic = 0.966 - dirty * 0.27
        height = file_a * 0.10 - cuts_a * 0.43 - cuts_b * 0.30

    elif bore:
        base = s.mix(
            cast.smooth(0.23, 0.69),
            (0.021, 0.014, 0.007),
            (0.102, 0.067, 0.034)
        )

        base = s.mix(
            mouth * 0.48, base, (0.166, 0.113, 0.059)
        )
        base = s.mix(green * 0.63, base, green_color)

        rough = 0.50 + patina * 0.13
        metallic = 0.82 - green * 0.54
        height = cast * 0.19 + pits * 0.14

    return s.finish(
        base, rough, metallic, height,
        strength=0.42 if ground else 0.50,
        distance=0.00015 if ground else 0.00024
    )


materials = [
    make_fibreglass(),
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
    GLASS, GRIP, RUBBER,
    ZINC, RIVET, STEEL, WELD,
    ROPE, SERVING, ROPE_CUT,
    TIE, KNOT, BRONZE, GROUND, BORE
) = range(len(materials))

DETAIL = {
    GLASS: 0.50,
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


# ---------------------------------------------------------------------
# Indexed geometry and validation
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

    def chain(self, indices, sharp=False):
        for a, b in zip(indices, indices[1:]):
            self.seam(a, b)
            if sharp:
                self.sharp_edge(a, b)

    def face(self, indices, material, smooth=True,
             normals=None, detail=None):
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

    def transition(self, a, b, material, smooth=True):
        # Join two aligned rings with different vertex counts.
        n = len(a)
        m = len(b)
        i = 0
        j = 0

        while i < n or j < m:
            pa = (i + 1) * m if i < n else 10 ** 9
            pb = (j + 1) * n if j < m else 10 ** 9

            if pa == pb:
                self.face(
                    (a[i % n], a[(i + 1) % n],
                     b[(j + 1) % m], b[j % m]),
                    material, smooth
                )
                i += 1
                j += 1
            elif pa < pb:
                self.face(
                    (a[i % n], a[(i + 1) % n], b[j % m]),
                    material, smooth
                )
                i += 1
            else:
                self.face(
                    (a[i % n], b[(j + 1) % m], b[j % m]),
                    material, smooth
                )
                j += 1

        self.seam(a[0], b[0])

    def cap(self, ring, material, reverse=False,
            detail=None, smooth=False):
        indices = list(ring)
        if reverse:
            indices.reverse()

        self.face(
            indices, material, smooth=smooth, detail=detail
        )
        self.mark_ring(ring, sharp=not smooth)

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

        bad = [
            (edge, uses) for edge, uses in edge_use.items()
            if len(uses) != 2
        ]

        if bad:
            raise ValueError(
                "Open or non-manifold edges: " + str(bad[:12])
            )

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
                    elif parity[other] != wanted:
                        raise ValueError("Non-orientable shell")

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
        local = [
            tuple((Vector(co) - origin) * MM)
            for co in self.vertices
        ]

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
                loop_normals.extend(
                    [(0.0, 0.0, 0.0)] * poly.loop_total
                )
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
            name="rest_position_m",
            type='FLOAT_VECTOR',
            domain='POINT'
        )
        rest.data.foreach_set(
            "vector", [c * MM for co in self.vertices for c in co]
        )

        frame = mesh.attributes.new(
            name="rope_frame",
            type='FLOAT_VECTOR',
            domain='POINT'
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
# Pole, grips and rubber butt
# The pole and forward hardware share a single continuous outer shell.
# ---------------------------------------------------------------------

pole_profile = [
    (-605.00, 15.00, GLASS, 0.0),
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
    (696.00, 18.40, RUBBER, 0.21),
    (700.00, 14.20, RUBBER, 2.65)
]

pole_rows = [
    radial_ring(main, y, r, POLE_SIDES)
    for y, r, material, bias in pole_profile
]

for k in range(1, len(pole_profile)):
    y, r, material, bias = pole_profile[k]
    previous_y, previous_r, previous_material, previous_bias = (
        pole_profile[k - 1]
    )

    if material == GLASS:
        na = radial_normals(POLE_SIDES)
        nb = radial_normals(POLE_SIDES)

        detail = (
            0.70 if (previous_y + y) * 0.5 < -205.0
            else 0.50
        )
    else:
        na = radial_normals(POLE_SIDES, previous_bias)
        nb = radial_normals(POLE_SIDES, bias)
        detail = DETAIL[material]

    main.bridge(
        pole_rows[k - 1], pole_rows[k],
        material, na, nb, seam_index=0, detail=detail
    )

main.cap(pole_rows[-1], RUBBER)
main.mark_ring(pole_rows[0], sharp=True)

pole_cuts = {
    -550.0, -440.0, -320.0, -200.0, -130.0,
    0.0, 130.0, 290.0, 450.0, 610.0, 661.0
}

mark_axial_cuts(
    main, pole_rows, pole_profile, pole_cuts, 160.0
)


# ---------------------------------------------------------------------
# Straight ferrule with a rounded transition into the reducing cone
# ---------------------------------------------------------------------

FERRULE_SIDES = 14

ferrule_profile = [
    (-605.0, 16.52, 1.17),
    (-606.5, 17.50, 0.10),
    (-673.5, 17.50, -0.035),
    (-676.5, 16.75, -0.405),
    (-695.0, 7.50, -0.50)
]

ferrule_rows = [
    radial_ring(main, y, r, FERRULE_SIDES)
    for y, r, bias in ferrule_profile
]

main.transition(
    pole_rows[0], ferrule_rows[0], ZINC, smooth=False
)

main.mark_ring(ferrule_rows[0], sharp=True)

for k in range(1, len(ferrule_profile)):
    main.bridge(
        ferrule_rows[k - 1],
        ferrule_rows[k],
        ZINC,
        radial_normals(
            FERRULE_SIDES, ferrule_profile[k - 1][2]
        ),
        radial_normals(
            FERRULE_SIDES, ferrule_profile[k][2]
        ),
        seam_index=0
    )

main.mark_ring(ferrule_rows[2])
main.mark_ring(ferrule_rows[-1])


# ---------------------------------------------------------------------
# Two physical through-rivets with eight-sided, low-domed heads
# ---------------------------------------------------------------------

def make_rivet(y, phase):
    sides = 8
    radius = 3.5
    rings = []
    radial = []
    head_normals = []

    # The two adjacent longitudinal generators of the ferrule make
    # a flat supporting facet at each flank.
    flank = 17.5 * math.cos(PI / FERRULE_SIDES)

    for side in (-1.0, 1.0):
        ring = []
        ns = []

        for i in range(sides):
            a = TAU * i / sides + phase
            c = math.cos(a)
            sn = math.sin(a)

            yy = y + radius * c
            zz = radius * sn
            xx = side * (flank + 0.028)

            ring.append(main.vertex((xx, yy, zz)))
            ns.append(unit((side, c * 0.69, sn * 0.69)))

            if side < 0:
                radial.append(unit((0.0, c, sn)))

        rings.append(ring)
        head_normals.append(ns)

    main.bridge(
        rings[0], rings[1], RIVET,
        radial, radial, seam_index=4
    )

    for k, side in enumerate((-1.0, 1.0)):
        ring = rings[k]

        centre = main.vertex(
            (side * (flank + 1.20), y, 0.0)
        )

        for i in range(sides):
            j = (i + 1) % sides

            main.face(
                (ring[i], ring[j], centre),
                RIVET, True,
                (
                    head_normals[k][i],
                    head_normals[k][j],
                    (side, 0.0, 0.0)
                )
            )

        main.mark_ring(ring, sharp=True)


make_rivet(-622.0, 0.13)
make_rivet(-657.0, 0.31)


# ---------------------------------------------------------------------
# Weld and closed ground shank
# The shoulder is 50 mm behind the rounded end of the seat.
# ---------------------------------------------------------------------

shank_profile = [
    (-696.00, 7.91, WELD, -0.085),
    (-698.00, 6.96, WELD, -0.49),
    (-699.50, 6.00, WELD, -0.66),
    (-802.50, 6.00, STEEL, 0.0),
    (-905.00, 6.00, STEEL, 0.0),
    (-1008.00, 6.00, STEEL, 0.0),
    (-1097.50, 6.00, STEEL, -0.039),
    (-1145.60, 1.91, STEEL, -0.126),
    (-1147.50, 0.68, STEEL, -1.49)
]

shank_rows = []

for k, (y, radius, material, bias) in enumerate(shank_profile):
    ring = []

    for i in range(SHANK_SIDES):
        a = TAU * i / SHANK_SIDES
        r = radius
        yy = y

        if k in (0, 1) and i != 0:
            r += (
                0.105 * math.sin(3.0 * a + 0.71 * k) +
                0.068 * math.cos(5.0 * a + 0.19)
            )
            yy += 0.125 * math.sin(4.0 * a + 0.43 * k)

        ring.append(main.vertex((
            r * math.sin(a), yy, -r * math.cos(a)
        )))

    shank_rows.append(ring)

main.transition(ferrule_rows[-1], shank_rows[0], WELD)

for k in range(1, len(shank_profile)):
    y, radius, material, bias = shank_profile[k]
    previous_bias = shank_profile[k - 1][3]

    if k == 3:
        previous_bias = 0.0

    main.bridge(
        shank_rows[k - 1], shank_rows[k], material,
        radial_normals(SHANK_SIDES, previous_bias),
        radial_normals(SHANK_SIDES, bias), 0
    )

main.cap(shank_rows[-1], STEEL)

shank_cuts = {
    -699.5, -802.5, -905.0, -1008.0, -1097.5
}

mark_axial_cuts(
    main, shank_rows, shank_profile, shank_cuts, 110.0
)


# ---------------------------------------------------------------------
# Parallel-transported frames for bent rope and knots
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
              phase=0.0, arc_start=0.0,
              cap_material=None, tangent_overrides=None):
    points = [Vector(item[:3]) for item in path]
    frames = transported_frames(
        points, first_u, tangent_overrides
    )

    rows = []
    normals = []
    arc = arc_start

    for k, (p, item, frame) in enumerate(
        zip(points, path, frames)
    ):
        u, v, tangent = frame
        radius = item[3]

        if k:
            arc += (p - points[k - 1]).length * MM

        if k == 0:
            slope = (
                (path[1][3] - radius) /
                (points[1] - p).length
            )
        elif k == len(points) - 1:
            slope = (
                (radius - path[k - 1][3]) /
                (p - points[k - 1]).length
            )
        else:
            slope = (
                (path[k + 1][3] - path[k - 1][3]) /
                (
                    (points[k + 1] - p).length +
                    (p - points[k - 1]).length
                )
            )

        ring = []
        normal_row = []

        for i in range(sides):
            a = TAU * i / sides + phase
            c = math.cos(a)
            sn = math.sin(a)
            radial = unit(u * c + v * sn)

            ring.append(builder.vertex(
                p + radial * radius,
                (c, sn, arc)
            ))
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
# Main tarred line
# Four additional support stations soften the ferrule transitions.
# ---------------------------------------------------------------------

line_profile = [
    # y, supporting radius, free underside envelope
    (-1100.00, 6.00, 6.00),
    (-1081.00, 6.00, 6.00),
    (-975.00, 6.00, 6.00),
    (-869.00, 6.00, 6.00),
    (-763.00, 6.00, 6.00),
    (-705.00, 6.00, 6.06),
    (-699.50, 6.00, 6.47),
    (-698.00, 6.96, 6.90),
    (-696.00, 7.91, 7.65),
    (-695.00, 7.50, 8.04),
    (-676.50, 16.75, 16.55),
    (-675.00, 17.125, 16.99),
    (-673.50, 17.50, 17.31),
    (-610.00, 17.50, 17.48),
    (-606.50, 17.50, 17.14),
    (-605.00, 16.52, 16.54),
    (-602.00, 15.00, 15.27),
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
    (699.00, 15.25, 17.31),
    (700.00, 14.20, 16.92)
]

assert len(line_profile) == 40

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
        c = math.cos(a)
        sn = math.sin(a)

        ring.append(main.vertex(
            (rx * sn, y, centre_z + rz * c),
            (c, sn, line_arc)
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
        line_normals[k][i] = unit(
            radial - axial * radial.dot(axial)
        )

main.cap(line_rows[0], ROPE_CUT, reverse=True)

for k in range(1, len(line_rows)):
    material = (
        SERVING
        if k == 1 or line_profile[k - 1][0] >= 681.0
        else ROPE
    )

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

mark_axial_cuts(
    main, line_rows, line_profile, line_cuts, 120.0
)


# ---------------------------------------------------------------------
# Two compressed bindings and their loose ends
# ---------------------------------------------------------------------

def tie_contour(offset):
    contour = []

    for k in range(9):
        a = math.radians(-27.0 + 29.25 * k)
        radius = 15.57 + offset

        contour.append((
            radius * math.cos(a),
            radius * math.sin(a)
        ))

    for degrees in (225.0, 270.0, 315.0):
        a = math.radians(degrees)
        radius = 5.97 + offset

        contour.append((
            radius * math.cos(a),
            -20.51 + radius * math.sin(a)
        ))

    return contour


def make_tie(y, flip=False):
    rows = []
    side = -1.0 if flip else 1.0

    for dy, offset in (
        (-2.56, 0.0),
        (0.00, 1.11),
        (2.56, 0.0)
    ):
        ring = []

        for i, (x, z) in enumerate(tie_contour(offset)):
            drift = (
                0.095 * math.sin(TAU * i / 12.0 + 0.37) +
                0.033 * math.sin(TAU * i / 6.0 + 1.13)
            ) * side

            ring.append(main.vertex((x, y + dy + drift, z)))

        rows.append(ring)

    for k in range(3):
        main.bridge(
            rows[k], rows[(k + 1) % 3],
            TIE, seam_index=10
        )

    main.mark_ring(rows[0])
    main.mark_ring(rows[2])

    centre = Vector((side * 10.62, y, -14.05))
    along = Vector((-side * 0.46, 0.0, -0.888))
    outside = Vector((side * 0.888, 0.0, -0.46))

    knot_data = [
        (-5.45, -3.78, 1.08, 0.58),
        (-1.78, -1.51, 1.20, 0.69),
        (-1.10, 0.58, 1.94, 0.76),
        (0.65, 1.65, 2.16, 0.77),
        (1.59, -0.16, 1.53, 0.76),
        (-0.45, -0.64, 0.83, 0.70),
        (4.12, 4.13, 1.42, 0.57)
    ]

    path = []

    for a, dy, out, r in knot_data:
        p = (
            centre + along * a + outside * out +
            Y_AXIS * (dy * side)
        )
        path.append((p.x, p.y, p.z, r))

    make_tube(
        main, path, 4, KNOT,
        first_u=outside, phase=0.64, cap_material=KNOT
    )


make_tie(TIE_POSITIONS[0], False)
make_tie(TIE_POSITIONS[1], True)

main_triangles = main.triangles()


# ---------------------------------------------------------------------
# Single continuous bronze casting
#
# t measures distance rearward from the piercing tip.
# Shared vertices connect the blade, perforated waist, socket and tail.
# The only through-opening is the transverse rope hole.
# ---------------------------------------------------------------------

def dart_point(x, t, z):
    return (x, DART_TIP_Y + t, z)


def dv(x, t, z):
    return dart.vertex(dart_point(x, t, z))


def bronze_face(ids, material=BRONZE, normals=None):
    dart.face(ids, material, smooth=True, normals=normals)


def casting_section(t, rx, rz):
    row = []

    for i in range(12):
        a = TAU * i / 12.0
        row.append(dv(
            rx * math.sin(a),
            t,
            rz * math.cos(a)
        ))

    return row


def section_index(side, top, index):
    if top > 0:
        return (side * index) % 12
    return (6 - side * index) % 12


# The two full sections terminate the 20 mm waist.

waist_front = casting_section(36.0, 6.50, 5.65)
waist_rear = casting_section(56.0, 6.50, 6.00)


# ---------------------------------------------------------------------
# Flat 36 mm arrow head with straight, 2.5 mm filed bevels
# ---------------------------------------------------------------------

BLADE_LENGTH = 36.0
BLADE_HALF_WIDTH = 15.0
BEVEL_WIDTH = 2.50

edge_slope = BLADE_HALF_WIDTH / BLADE_LENGTH
edge_offset = BEVEL_WIDTH * math.sqrt(1.0 + edge_slope ** 2)
bevel_start = edge_offset / edge_slope

return_slope = (15.0 - 7.60) / (36.0 - 28.0)
bevel_end = (
    return_slope * 36.0 - 15.0 - edge_offset
) / (return_slope - edge_slope)


def bevel_x(t):
    return t * edge_slope - edge_offset


blade_tip = dv(0.0, 0.0, 0.0)

outer_edges = {}
blade_spine = {}
blade_parts = {}

for side in (-1, 1):
    outer_edges[side] = {
        'A': blade_tip,
        'B': dv(side * 7.50, 18.0, 0.0),
        'C': dv(side * 11.25, 27.0, 0.0),
        'D': dv(side * 15.00, 36.0, 0.0),
        'e': dv(side * 7.60, 28.00, 0.0),
        'f': dv(side * 6.93, 29.35, 0.0),
        'g': dv(side * 6.53, 32.00, 0.0)
    }

for top in (-1, 1):
    blade_spine[top] = {
        'P': dv(0.0, bevel_start, top * 0.78),
        'Q': dv(0.0, 18.00, top * 1.89),
        'R': dv(0.0, 26.00, top * 2.68),
        'S': dv(0.0, 31.00, top * 4.10)
    }

blade_panels = [
    (('A', 'B', 'b', 'P'), GROUND),
    (('B', 'C', 'c', 'b'), GROUND),
    (('C', 'D', 'd', 'c'), GROUND),

    (('P', 'b', 'U'), BRONZE),
    (('P', 'U', 'Q'), BRONZE),
    (('Q', 'U', 'V', 'R'), BRONZE),
    (('U', 'b', 'c', 'V'), BRONZE),

    (('c', 'd', 'E'), BRONZE),
    (('V', 'c', 'E', 'F'), BRONZE),
    (('V', 'F', 'G', 'W'), BRONZE),

    (('R', 'V', 'W', 'S'), BRONZE),
    (('S', 'W', 'N1', 'N0'), BRONZE),
    (('W', 'G', 'N2', 'N1'), BRONZE),

    (('D', 'd', 'E', 'e'), BRONZE),
    (('e', 'E', 'F', 'f'), BRONZE),
    (('f', 'F', 'G', 'g'), BRONZE),
    (('g', 'G', 'N2', 'N3'), BRONZE)
]

for side in (-1, 1):
    for top in (-1, 1):
        ids = dict(outer_edges[side])
        ids.update(blade_spine[top])

        ids['b'] = dv(side * bevel_x(18.0), 18.0, top * 0.78)
        ids['c'] = dv(side * bevel_x(27.0), 27.0, top * 0.78)
        ids['d'] = dv(
            side * bevel_x(bevel_end), bevel_end, top * 0.78
        )

        ids['U'] = dv(side * 2.18, 18.00, top * 1.51)
        ids['V'] = dv(side * 3.45, 26.00, top * 2.01)
        ids['W'] = dv(side * 3.35, 31.00, top * 3.42)

        ids['E'] = dv(side * 7.60, 28.00, top * 0.85)
        ids['F'] = dv(side * 6.44, 29.35, top * 1.62)
        ids['G'] = dv(side * 5.97, 32.00, top * 2.54)

        for j in range(4):
            ids["N" + str(j)] = waist_front[
                section_index(side, top, j)
            ]

        blade_parts[(side, top)] = ids

        bevel_normal = unit((
            side * 0.78 / edge_offset,
            -0.78 * edge_slope / edge_offset,
            top
        ))

        for keys, material in blade_panels:
            face = [ids[key] for key in keys]

            if material == GROUND:
                bronze_face(
                    face, GROUND,
                    [bevel_normal] * len(face)
                )
            else:
                bronze_face(face)

        dart.chain(
            [ids['P'], ids['b'], ids['c'], ids['d']],
            sharp=True
        )
        dart.chain(
            [ids['A'], ids['B'], ids['C'], ids['D']],
            sharp=True
        )

        dart.sharp_edge(ids['A'], ids['P'])
        dart.sharp_edge(ids['D'], ids['d'])

        dart.chain([
            ids['D'], ids['e'], ids['f'], ids['g'], ids['N3']
        ])

        dart.sharp_edge(ids['P'], ids['Q'])
        dart.sharp_edge(ids['Q'], ids['R'])

# The waist shares the blade's complete rear perimeter.
dart.mark_ring(waist_front)


# ---------------------------------------------------------------------
# Oval waist and rounded twelve-sided transverse aperture
# ---------------------------------------------------------------------

WAIST_CENTRE_T = 46.0
WAIST_HOLE_RADIUS = 4.25
WAIST_SIDES = 12

# Three intermediate longitudinal sections.
# The upper and lower shoulders become the outside of the hole patch.

waist_mid = {}

for t, z_shoulder, x_shoulder, z_centre in (
    (41.0, 4.64, 4.12, 5.93),
    (46.0, 5.36, 2.92, 6.00),
    (51.0, 4.67, 4.08, 6.00)
):
    for top in (-1, 1):
        waist_mid[(t, 0, top)] = dv(
            0.0, t, top * z_centre
        )

        for side in (-1, 1):
            waist_mid[(t, side, top)] = dv(
                side * x_shoulder, t, top * z_shoulder
            )

# Broad uninterrupted upper and lower surfaces.

for side in (-1, 1):
    for top in (-1, 1):
        f0 = waist_front[section_index(side, top, 0)]
        f1 = waist_front[section_index(side, top, 1)]
        f2 = waist_front[section_index(side, top, 2)]

        r0 = waist_rear[section_index(side, top, 0)]
        r1 = waist_rear[section_index(side, top, 1)]
        r2 = waist_rear[section_index(side, top, 2)]

        a0 = waist_mid[(41.0, 0, top)]
        a1 = waist_mid[(41.0, side, top)]

        b0 = waist_mid[(46.0, 0, top)]
        b1 = waist_mid[(46.0, side, top)]

        c0 = waist_mid[(51.0, 0, top)]
        c1 = waist_mid[(51.0, side, top)]

        bronze_face((f0, f1, a1, a0))
        bronze_face((f1, f2, a1))
        bronze_face((a0, a1, b1, b0))
        bronze_face((b0, b1, c1, c0))
        bronze_face((c0, c1, r1, r0))
        bronze_face((c1, r2, r1))


def waist_patch_boundary(side):
    return [
        waist_rear[section_index(side, 1, 3)],
        waist_rear[section_index(side, 1, 2)],
        waist_mid[(51.0, side, 1)],
        waist_mid[(46.0, side, 1)],
        waist_mid[(41.0, side, 1)],
        waist_front[section_index(side, 1, 2)],
        waist_front[section_index(side, 1, 3)],
        waist_front[section_index(side, -1, 2)],
        waist_mid[(41.0, side, -1)],
        waist_mid[(46.0, side, -1)],
        waist_mid[(51.0, side, -1)],
        waist_rear[section_index(side, -1, 2)]
    ]


def aperture_ring(side, radius, inset):
    ring = []

    for i in range(WAIST_SIDES):
        a = TAU * i / WAIST_SIDES
        t = WAIST_CENTRE_T + radius * math.cos(a)
        z = radius * math.sin(a)

        x = (
            6.50 * math.sqrt(
                max(0.001, 1.0 - (z / 6.0) ** 2)
            ) - inset
        )

        ring.append(dv(side * x, t, z))

    return ring


def aperture_normals(side, radius, blend):
    ns = []

    for i in range(WAIST_SIDES):
        a = TAU * i / WAIST_SIDES
        z = radius * math.sin(a)

        x = 6.50 * math.sqrt(
            max(0.001, 1.0 - (z / 6.0) ** 2)
        )

        shell = unit((
            side * x / (6.50 * 6.50),
            0.0,
            z / (6.0 * 6.0)
        ))

        inward = unit((
            0.0, -math.cos(a), -math.sin(a)
        ))

        ns.append(unit(shell * (1.0 - blend) + inward * blend))

    return ns


aperture_rows = {}

for side in (-1, 1):
    outer = waist_patch_boundary(side)

    lip = aperture_ring(side, 4.77, 0.025)
    roll = aperture_ring(side, 4.385, 0.185)
    bore = aperture_ring(side, WAIST_HOLE_RADIUS, 0.68)

    aperture_rows[side] = (lip, roll, bore)

    dart.bridge(outer, lip, BRONZE, seam_index=None)

    dart.bridge(
        lip, roll, BRONZE,
        aperture_normals(side, 4.77, 0.08),
        aperture_normals(side, 4.385, 0.47),
        seam_index=9
    )

    dart.bridge(
        roll, bore, BRONZE,
        aperture_normals(side, 4.385, 0.47),
        aperture_normals(side, WAIST_HOLE_RADIUS, 0.96),
        seam_index=9
    )

    dart.mark_ring(lip)

bore_normals = [
    unit((
        0.0,
        -math.cos(TAU * i / WAIST_SIDES),
        -math.sin(TAU * i / WAIST_SIDES)
    ))
    for i in range(WAIST_SIDES)
]

dart.bridge(
    aperture_rows[-1][2],
    aperture_rows[1][2],
    BORE,
    bore_normals, bore_normals,
    seam_index=9
)

dart.mark_ring(aperture_rows[-1][2])
dart.mark_ring(aperture_rows[1][2])


# ---------------------------------------------------------------------
# Socket and the broad root of the flukes
# A continuous patch is left in the top of the socket for the tail.
# ---------------------------------------------------------------------

socket_mid = {}

for j in range(2, 11):
    a = TAU * j / 12.0

    x = 6.48 * math.sin(a)
    z = 6.19 * math.cos(a)

    if j == 2:
        x, z = 7.37, 4.12
    elif j == 10:
        x, z = -7.37, 4.12

    socket_mid[j] = dv(x, 60.0, z)

socket_64 = casting_section(64.0, 6.38, 6.27)
socket_74 = casting_section(74.15, 6.35, 6.35)
socket_75 = casting_section(75.0, 6.03, 6.03)

# The lower eight sectors continue directly from the waist.

for j in range(2, 10):
    bronze_face((
        waist_rear[j],
        waist_rear[j + 1],
        socket_mid[j + 1],
        socket_mid[j]
    ))
    bronze_face((
        socket_mid[j],
        socket_mid[j + 1],
        socket_64[j + 1],
        socket_64[j]
    ))

dart.chain([
    waist_rear[6], socket_mid[6], socket_64[6]
])

dart.bridge(
    socket_64, socket_74,
    BRONZE, seam_index=6
)
dart.bridge(
    socket_74, socket_75,
    BRONZE, seam_index=6
)

# The bore terminates against a solid bronze floor immediately behind
# the cross hole, with clearance around the ground steel seat.

socket_mouth = casting_section(75.0, 4.37, 4.37)
socket_inner = casting_section(74.10, 4.19, 4.19)
socket_throat = casting_section(54.15, 2.36, 2.36)
socket_floor = casting_section(51.60, 1.48, 1.48)

dart.bridge(
    socket_75, socket_mouth, BRONZE,
    seam_index=6
)
dart.bridge(
    socket_mouth, socket_inner, BORE,
    seam_index=6
)
dart.bridge(
    socket_inner, socket_throat, BORE,
    seam_index=6
)
dart.bridge(
    socket_throat, socket_floor, BORE,
    seam_index=6
)
dart.cap(socket_floor, BORE, smooth=True)

dart.mark_ring(socket_75)
dart.mark_ring(socket_mouth)
dart.mark_ring(socket_inner)
dart.mark_ring(socket_64)

# Boundary of the opening shared by socket and tail.
# Index 0 is the upper median and index 6 is the lower median.

tail_boundary = [
    waist_rear[0],
    waist_rear[1],
    waist_rear[2],
    socket_mid[2],
    socket_64[2],
    socket_64[1],
    socket_64[0],
    socket_64[11],
    socket_64[10],
    socket_mid[10],
    waist_rear[10],
    waist_rear[11]
]


def mirrored_tail_row(half):
    assert len(half) == 7

    row = [dv(x, t, z) for x, t, z in half]

    for x, t, z in reversed(half[1:6]):
        row.append(dv(-x, t, z))

    return row


tail_root = mirrored_tail_row([
    (0.00, 62.05, 8.85),
    (4.47, 62.18, 8.60),
    (7.82, 63.00, 7.83),
    (9.23, 64.28, 6.98),
    (8.63, 66.00, 5.81),
    (4.62, 66.00, 6.48),
    (0.00, 66.00, 6.94)
])

tail_fork = mirrored_tail_row([
    (0.00, 69.00, 10.78),
    (5.36, 69.00, 10.91),
    (10.64, 69.00, 10.19),
    (11.62, 69.00, 8.99),
    (10.72, 69.00, 7.64),
    (5.37, 69.00, 7.16),
    (0.00, 69.00, 7.32)
])

dart.bridge(
    tail_boundary, tail_root, BRONZE, seam_index=6
)
dart.bridge(
    tail_root, tail_fork, BRONZE, seam_index=6
)

dart.mark_ring(tail_boundary)

# A shared rounded crotch closes the two inner fluke surfaces.

fork_centre = dv(0.0, 69.86, 9.03)

FIN_ANGLE = math.radians(12.0)
FIN_SLOPE = math.tan(FIN_ANGLE)


def fluke_height(t):
    # Gentle increasing curvature through the root.
    d = t - 69.0
    if d < 8.0:
        return 9.02 + FIN_SLOPE * (
            d * 0.72 + 0.0175 * d * d
        )
    return 9.02 + FIN_SLOPE * (d - 1.12)


# t, inside edge, outside edge, half thickness, terminal setback
fluke_sections = [
    (71.55, 2.82, 13.41, 1.98, 0.00),
    (77.30, 4.40, 16.78, 1.90, 0.00),
    (86.10, 4.96, 19.96, 1.79, 0.00),
    (91.60, 5.63, 19.77, 1.68, 0.00),
    (95.00, 7.76, 17.92, 1.34, 1.07)
]


def make_fluke(side):
    if side > 0:
        previous = [
            tail_fork[0],
            tail_fork[1],
            tail_fork[2],
            tail_fork[3],
            tail_fork[4],
            tail_fork[5],
            tail_fork[6],
            fork_centre
        ]
    else:
        previous = [
            tail_fork[0],
            tail_fork[11],
            tail_fork[10],
            tail_fork[9],
            tail_fork[8],
            tail_fork[7],
            tail_fork[6],
            fork_centre
        ]

    rows = [previous]

    for k, (t, inner, outer, thickness, setback) in enumerate(
        fluke_sections
    ):
        width = outer - inner
        centre = (outer + inner) * 0.5

        section = [
            (inner + width * 0.074, 0.733, 0.60),
            (centre, 1.000, 0.00),
            (outer - width * 0.074, 0.733, 0.60),
            (outer, 0.000, 1.00),
            (outer - width * 0.074, -0.733, 0.60),
            (centre, -1.000, 0.00),
            (inner + width * 0.074, -0.733, 0.60),
            (inner, 0.000, 1.00)
        ]

        row = []

        for i, (x, z_fraction, end_factor) in enumerate(section):
            tt = t - setback * end_factor

            # A shallow spoon across each broad fluke.
            lateral = (x - centre) / max(width * 0.5, 0.001)
            spoon = 0.13 * lateral * lateral

            zz = (
                fluke_height(tt) +
                thickness * z_fraction + spoon
            )

            row.append(dv(side * x, tt, zz))

        dart.bridge(
            previous, row, BRONZE,
            seam_index=5
        )

        rows.append(row)
        previous = row

    # The terminal surface is explicitly closed in four strips.
    # Its curved outline leaves a blunt cast end without a planar fan.

    a, b, c, d, e, f, g, h = rows[-1]

    bronze_face((a, b, f, g))
    bronze_face((b, c, e, f))
    bronze_face((c, d, e))
    bronze_face((g, h, a))

    dart.mark_ring(rows[-1])

    # Inside notch and outer rolled edge.
    for k in range(1, len(rows)):
        dart.seam(rows[k - 1][7], rows[k][7])
        dart.seam(rows[k - 1][3], rows[k][3])

    return rows


left_fluke = make_fluke(-1)
right_fluke = make_fluke(1)

dart.seam(tail_fork[0], fork_centre)
dart.seam(fork_centre, tail_fork[6])

casting_triangles = dart.triangles()
casting_vertex_count = len(dart.vertices)
casting_face_count = len(dart.faces)

# Check the bronze casting before adding any rope.
# One closed connected shell with a single transverse tunnel.

assert dart.validate() == 1
assert casting_triangles == 2 * casting_vertex_count


# ---------------------------------------------------------------------
# Small smooth spliced eye
# The eye is compressed locally through the 8.5 mm aperture.
# Ten equal angular intervals form each curved shoulder.
# ---------------------------------------------------------------------

EYE_BEND_STEPS = 10
EYE_SIDES = 6

eye_half = []

bend_radius = 8.20
bend_angle = math.radians(124.0)
bend_start_x = 6.72

bend_direction_t = 0.755
bend_direction_z = math.sqrt(
    1.0 - bend_direction_t * bend_direction_t
)

for i in range(EYE_BEND_STEPS + 1):
    u = i / EYE_BEND_STEPS
    a = bend_angle * u

    x = bend_start_x + bend_radius * math.sin(a)
    drop = bend_radius * (1.0 - math.cos(a))

    t = WAIST_CENTRE_T + drop * bend_direction_t
    z = -drop * bend_direction_z

    ease = u * u * (3.0 - 2.0 * u)
    radius = 3.83 + 0.57 * ease

    eye_half.append((x, t, z, radius))

eye_half.extend([
    (5.14, 74.00, -11.79, 4.49),
    (2.54, 94.20, -11.54, 2.47)
])

assert len(eye_half) == 13

eye_path = []

for x, t, z, radius in reversed(eye_half):
    eye_path.append((
        -x, DART_TIP_Y + t, z, radius
    ))

for x, t, z, radius in eye_half:
    eye_path.append((
        x, DART_TIP_Y + t, z, radius
    ))

eye_rows = make_tube(
    dart,
    eye_path,
    EYE_SIDES,
    ROPE,
    first_u=(1.0, 0.0, 0.0),
    phase=0.0,
    arc_start=0.013,
    cap_material=SERVING,
    tangent_overrides={
        0: (0.0, -1.0, 0.0),
        12: (1.0, 0.0, 0.0),
        13: (1.0, 0.0, 0.0),
        25: (0.0, 1.0, 0.0)
    }
)

for k in (2, 12, 13, 23):
    dart.mark_ring(eye_rows[k])


# ---------------------------------------------------------------------
# Tapered serving joining the eye legs to the main line
# ---------------------------------------------------------------------

splice_profile = [
    (86.45, 7.40, 4.58),
    (94.85, 6.19, 5.23),
    (100.40, 5.52, 5.48)
]

splice_rows = []
splice_normals = []

for t, rx, rz in splice_profile:
    ring = []
    normals = []

    for i in range(ROPE_SIDES):
        a = TAU * i / ROPE_SIDES
        c = math.cos(a)
        sn = math.sin(a)

        ring.append(dart.vertex(
            dart_point(rx * sn, t, -11.53 + rz * c),
            (c, sn, (t - 86.45) * MM)
        ))

        radial = unit((sn / rx, 0.0, c / rz))

        normals.append(unit(
            radial + Y_AXIS * (0.14 * sn * sn - 0.04 * c * c)
        ))

    splice_rows.append(ring)
    splice_normals.append(normals)

dart.cap(splice_rows[0], SERVING, reverse=True)

for k in range(1, len(splice_rows)):
    dart.bridge(
        splice_rows[k - 1], splice_rows[k], SERVING,
        splice_normals[k - 1], splice_normals[k], 0
    )

dart.cap(splice_rows[-1], SERVING)

dart_triangles = dart.triangles()
total_triangles = main_triangles + dart_triangles


# ---------------------------------------------------------------------
# Dimensional, topology, material and atlas checks
# ---------------------------------------------------------------------

all_vertices = main.vertices + dart.vertices

min_y = min(co[1] for co in all_vertices)
max_y = max(co[1] for co in all_vertices)
max_radius = max(math.hypot(co[0], co[2]) for co in all_vertices)

assert math.isclose(min_y, DART_TIP_Y, abs_tol=0.0001)
assert math.isclose(max_y, BUTT_Y, abs_tol=0.0001)
assert math.isclose(max_y - min_y, 1900.0, abs_tol=0.0001)
assert max_radius <= 40.0

assert math.isclose(
    GRIP_REAR[0] - GRIP_REAR[1],
    260.0, abs_tol=0.0001
)
assert math.isclose(
    sum(GRIP_REAR) * 0.5,
    0.0, abs_tol=0.0001
)
assert math.isclose(
    GRIP_FORWARD[0] - GRIP_FORWARD[1],
    240.0, abs_tol=0.0001
)
assert math.isclose(
    sum(GRIP_FORWARD) * 0.5,
    -320.0, abs_tol=0.0001
)

assert math.isclose(
    ferrule_profile[0][0] - ferrule_profile[-1][0],
    90.0
)
assert math.isclose(
    ferrule_profile[1][1] * 2.0,
    35.0
)
assert math.isclose(
    shank_profile[6][0] - shank_profile[-1][0],
    50.0
)

assert math.isclose(DART_TIP_Y + 75.0, DART_SEAT_Y)
assert math.isclose(WAIST_HOLE_RADIUS * 2.0, 8.50)
assert math.isclose(BLADE_HALF_WIDTH * 2.0, 30.0)
assert math.isclose(BLADE_LENGTH, 36.0)

assert math.isclose(
    edge_offset / math.sqrt(1.0 + edge_slope ** 2),
    BEVEL_WIDTH, abs_tol=0.000001
)

assert WAIST_SIDES == 12
assert POLE_SIDES == 20
assert SHANK_SIDES == 12
assert ROPE_SIDES == 8
assert EYE_BEND_STEPS == 10

assert math.isclose(
    fluke_sections[2][2] - fluke_sections[2][1],
    15.0, abs_tol=0.0001
)
assert 3.0 <= fluke_sections[2][3] * 2.0 <= 4.0

bronze_vertices = dart.vertices[:casting_vertex_count]

assert math.isclose(
    min(p[1] for p in bronze_vertices),
    DART_TIP_Y, abs_tol=0.0001
)
assert math.isclose(
    max(p[1] for p in bronze_vertices) - DART_TIP_Y,
    DART_LENGTH, abs_tol=0.0001
)
assert max(abs(p[0]) for p in bronze_vertices) <= 20.0

assert len(main.detail) == len(main.faces)
assert len(dart.detail) == len(dart.faces)
assert all(v == 1.0 for v in dart.detail)
assert all(0.1 <= v <= 1.0 for v in main.detail)

for fi, material in enumerate(main.materials):
    if material == GLASS:
        centre_y = (
            sum(main.vertices[i][1] for i in main.faces[fi]) /
            len(main.faces[fi])
        )
        expected = 0.70 if centre_y < -205.0 else 0.50
        assert main.detail[fi] == expected
    else:
        assert main.detail[fi] == DETAIL[material]

assert total_triangles <= 3200, (
    "Triangle budget exceeded: " + str(total_triangles)
)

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
harpoon["rivet_head_diameter_metres"] = 0.007
harpoon["rivet_head_height_metres"] = 0.0012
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

# Actual atlas occupancy is determined by the downstream packer.
# The meshes provide face density attributes and short seam-bounded strips.

harpoon["target_atlas_occupancy"] = 0.60
harpoon["atlas_resolution"] = ATLAS_RESOLUTION

move_dart["origin_description"] = "Bronze socket mouth on shank seat"
move_dart["seat_y_metres"] = DART_SEAT_Y * MM
move_dart["bronze_length_metres"] = DART_LENGTH * MM
move_dart["bronze_casting_shells"] = 1
move_dart["bronze_casting_triangles"] = casting_triangles
move_dart["blade_length_metres"] = 0.036
move_dart["blade_width_metres"] = 0.030
move_dart["cutting_bevel_width_metres"] = 0.0025
move_dart["waist_width_metres"] = 0.013
move_dart["waist_height_metres"] = 0.012
move_dart["waist_length_metres"] = 0.020
move_dart["cross_hole_diameter_metres"] = 0.0085
move_dart["cross_hole_sides"] = WAIST_SIDES
move_dart["tail_cant_degrees"] = 12.0
move_dart["tail_width_metres"] = 0.03992
move_dart["fluke_width_metres"] = 0.015
move_dart["forward_axis"] = "-Y"
move_dart["includes_spliced_eye"] = True
move_dart["eye_bend_steps"] = EYE_BEND_STEPS

for obj in (harpoon, move_dart):
    assert len(obj.data.uv_layers) == 0
    assert len(obj.modifiers) == 0
    assert obj.data.attributes["detail"].domain == 'FACE'
    assert obj.data.attributes["detail"].data_type == 'FLOAT'
    assert len(obj.data.attributes["detail"].data) == len(
        obj.data.polygons
    )
    assert any(edge.use_seam for edge in obj.data.edges)

assert (
    len(harpoon.data.loop_triangles) +
    len(move_dart.data.loop_triangles)
) == total_triangles

assert total_triangles <= 3200
