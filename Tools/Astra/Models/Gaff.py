import bpy
import math
import random
from mathutils import Vector

random.seed(42871)

# Atlantic tuna gaff
# Metres, Z up, working end toward -Y.
# Origin on the shaft centreline at the after-hand position.
# One mesh, one downstream texture atlas, no UV coordinates.
#
# Geometry budget
#   Integrated shaft, grips, cap, channel and socket   1312
#   Main serving and heel whipping                     472
#   Tucked twine end                                     56
#   Retaining pin                                        64
#   Stainless hook and returned tang                   1090
#   Total                                               2994

PI = math.pi
TAU = 2.0 * PI
EPSILON = 0.000002

SHAFT_RADIUS = 0.015
SHAFT_SIDES = 20
WIRE_RADIUS = 0.0045
HOOK_SIDES = 14
BEND_STEPS = 28

SHANK_Z = -0.009
RETURN_Z = -0.094
BEND_RADIUS = 0.0425
BEND_FRONT_Y = -2.150
TANGENCY_Y = BEND_FRONT_Y + BEND_RADIUS + WIRE_RADIUS
BEND_CENTRE_Z = SHANK_Z - BEND_RADIUS

NOSE_Y = -1.9845
SOCKET_Y = NOSE_Y + 0.120
TANG_RADIUS = 0.0067
CHANNEL_Y = SOCKET_Y - TANG_RADIUS
BED_RADIUS = 0.00508
SOCKET_RADIUS = 0.00512

MAIN_REAR = -1.8535
MAIN_FRONT = -1.9680
HEEL_REAR = -1.8080
HEEL_FRONT = -1.8435

PIN_Y = -1.906
PIN_Z = SHANK_Z

POINT_SHOULDER_Y = -2.0570
POINT_TIP_Y = -1.9980


# ---------------------------------------------------------------------
# Scalar and colour node helpers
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
        self.mat = bpy.data.materials.new(name)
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

        coord = self.node("ShaderNodeTexCoord", 0)
        self.position = coord.outputs["Object"]

        sep = self.node("ShaderNodeSeparateXYZ", 1)
        self.connect(self.position, sep.inputs[0])

        self.x = Field(self, sep.outputs["X"])
        self.y = Field(self, sep.outputs["Y"])
        self.z = Field(self, sep.outputs["Z"])

    def node(self, kind, column):
        n = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        n.location = (column * 215 - 3350, 1450 - row * 205)
        self.rows[column] = row + 1
        self.depths[n.as_pointer()] = column
        return n

    def raw(self, value):
        if isinstance(value, Field):
            return value.socket
        return value

    def depth(self, *values):
        d = 1
        for value in values:
            value = self.raw(value)
            if isinstance(value, bpy.types.NodeSocket):
                d = max(d, self.depths.get(value.node.as_pointer(), 1))
        return d + 1

    def connect(self, value, socket):
        value = self.raw(value)

        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        elif isinstance(value, (list, tuple)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            socket.default_value = value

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
        p = self.vop(
            'MULTIPLY',
            p,
            tuple(1.0 / v for v in dimensions)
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
        d = Vector(direction).normalized()

        p = self.vop('SUBTRACT', self.position, centre)
        along = self.vop('DOT_PRODUCT', p, tuple(d))

        axis = self.vec(
            along * d.x,
            along * d.y,
            along * d.z
        )

        perpendicular = self.vop('SUBTRACT', p, axis)

        radius = self.vop(
            'DISTANCE',
            perpendicular,
            (0.0, 0.0, 0.0)
        )

        end = abs(along).smooth(
            length * 0.22,
            length * 0.50,
            1.0, 0.0
        )

        cross = radius.smooth(
            width * 0.13,
            width,
            1.0, 0.0
        )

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

        d = abs(u - v * slope)

        return (
            d.smooth(width * 0.08, width, 1.0, 0.0) *
            abs(v).smooth(length * 0.23, length * 0.5, 1.0, 0.0)
        )

    def winding(self, pitch, drift, phase_offset, handedness=1.0):
        # The angle contributes exactly one revolution to the phase.
        # Cosine keeps the relief continuous across the angle branch.
        phase = (
            self.y * (1.0 / pitch) +
            self.angle() * (handedness / TAU) +
            drift +
            phase_offset
        )

        wave = self.op('COSINE', phase * TAU)
        fraction = self.op('FRACT', phase + 0.5)
        distance = abs(fraction - 0.5) * 2.0

        # Rounded compressed strand cross-section.
        arc = self.op(
            'SQRT',
            (1.0 - distance * distance).maximum(0.0)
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
# Yellowed glass-fibre pole
# ---------------------------------------------------------------------

def make_fibreglass():
    s = Surface(
        "Gaff | Weathered ivory fibreglass",
        (0.520, 0.466, 0.325),
        0.0, 0.65
    )

    oxidation = s.noise(
        (23.0, 2.6, 27.0),
        1.6, 0.44, 0.14,
        (0.183, -0.27, 0.091)
    )

    exposure = s.noise(
        (14.0, 3.7, 18.0),
        1.3, 0.43, 0.12,
        (-0.32, 0.17, 0.261)
    )

    weather = s.noise(
        (54.0, 12.0, 49.0),
        1.35, 0.43, 0.17,
        (0.27, -0.086, -0.15)
    )

    dirt = s.noise(
        (109.0, 48.0, 98.0),
        1.1, 0.40, 0.12,
        (-0.083, 0.176, 0.219)
    )

    resin = s.noise(
        (154.0, 82.0, 147.0),
        0.75, 0.38, 0.08,
        (0.024, 0.179, -0.026)
    )

    drift_x = s.noise(
        (17.0, 3.4, 19.0),
        0.7, 0.35, 0.04,
        (0.31, -0.24, 0.087)
    )

    drift_z = s.noise(
        (21.0, 4.4, 18.0),
        0.7, 0.35, 0.05,
        (-0.13, 0.216, 0.042)
    )

    fibre_position = s.vec(
        s.x + (drift_x - 0.5) * 0.0013,
        s.y,
        s.z + (drift_z - 0.5) * 0.0015
    )

    rovings = s.noise(
        (246.0, 4.2, 257.0),
        0.65, 0.35, 0.025,
        (0.042, -0.051, 0.013),
        fibre_position
    )

    filaments = s.noise(
        (455.0, 7.5, 427.0),
        0.40, 0.32, 0.016,
        (-0.031, 0.037, 0.083),
        fibre_position
    )

    bundles = s.noise(
        (105.0, 6.5, 111.0),
        0.70, 0.37, 0.045,
        (-0.056, 0.16, 0.132),
        fibre_position
    )

    ivory = s.mix(
        exposure.smooth(0.28, 0.72),
        (0.418, 0.371, 0.261),
        (0.693, 0.651, 0.516)
    )

    yellowed = s.mix(
        weather.smooth(0.30, 0.72),
        (0.302, 0.234, 0.111),
        (0.605, 0.487, 0.259)
    )

    amber = oxidation.smooth(0.31, 0.71, 0.06, 0.72)
    base = s.mix(amber, ivory, yellowed)

    chalk = (
        exposure.smooth(0.40, 0.69) *
        weather.smooth(0.28, 0.70, 0.14, 0.65)
    )

    base = s.mix(
        chalk,
        base,
        (0.724, 0.697, 0.600)
    )

    groups = bundles.smooth(0.27, 0.71, 0.29, 0.93)

    bright_fibres = (
        rovings.smooth(0.45, 0.69) *
        groups *
        weather.smooth(0.21, 0.72, 0.28, 0.71)
    )

    base = s.mix(
        bright_fibres,
        base,
        (0.772, 0.752, 0.641)
    )

    dark_fibres = (
        rovings.smooth(0.28, 0.48, 0.38, 0.0) *
        bundles.smooth(0.24, 0.68, 0.39, 1.0)
    )

    base = s.mix(
        dark_fibres,
        base,
        (0.198, 0.173, 0.113)
    )

    fine_glass = (
        filaments.smooth(0.40, 0.68) *
        groups * 0.23
    )

    base = s.mix(
        fine_glass,
        base,
        (0.818, 0.799, 0.701)
    )

    rail_contact = s.patches([
        ((0.0105, -1.410, -0.0100), (0.014, 0.248, 0.012)),
        ((0.0048, -1.184, -0.0138), (0.011, 0.136, 0.008)),
        ((-0.0114, -1.690, -0.0090), (0.010, 0.139, 0.009)),
        ((0.0136, -0.451, -0.0044), (0.011, 0.148, 0.015)),
        ((-0.0040, -0.301, 0.0138), (0.012, 0.093, 0.008)),
        ((-0.0139, 0.179, 0.0030), (0.009, 0.035, 0.011)),
        ((-0.0138, -1.315, 0.0035), (0.009, 0.181, 0.013))
    ])

    rail = (
        rail_contact *
        weather.smooth(0.23, 0.70, 0.55, 1.0)
    )

    abraded = s.mix(
        rovings.smooth(0.30, 0.69),
        (0.275, 0.274, 0.235),
        (0.687, 0.681, 0.602)
    )

    base = s.mix(rail * 0.87, base, abraded)

    transfer = (
        rail_contact *
        bundles.smooth(0.37, 0.67) *
        dirt.smooth(0.28, 0.67, 0.32, 0.93)
    )

    base = s.mix(
        transfer,
        base,
        (0.066, 0.073, 0.069)
    )

    scrape = s.strokes([
        ((0.0107, -1.435, -0.0104), (0.038, 1.0, 0.034), 0.122, 0.0019),
        ((0.0042, -1.212, -0.0143), (-0.071, 1.0, -0.020), 0.064, 0.0017),
        ((-0.0129, -1.661, -0.0074), (0.031, 1.0, -0.055), 0.083, 0.0020),
        ((0.0146, -0.483, 0.0027), (-0.008, 1.0, 0.083), 0.054, 0.0018),
        ((-0.0081, -0.367, 0.0125), (0.103, 1.0, 0.065), 0.042, 0.0016),
        ((-0.0040, -1.074, 0.0144), (-0.071, 1.0, -0.017), 0.091, 0.0017),
        ((0.0129, -1.748, 0.0075), (0.057, 1.0, -0.097), 0.033, 0.0020),
        ((-0.0146, -1.318, 0.0029), (0.012, 1.0, 0.071), 0.079, 0.0016),
        ((0.0069, -0.224, -0.0131), (-0.13, 1.0, -0.069), 0.037, 0.0019),
        ((0.0128, -1.550, 0.0076), (-0.026, 1.0, 0.043), 0.118, 0.0017),
        ((-0.0104, -0.579, -0.0106), (0.049, 1.0, -0.047), 0.073, 0.0018)
    ])

    scrape = scrape * resin.smooth(0.22, 0.70, 0.61, 1.0)

    base = s.mix(
        scrape * 0.91,
        base,
        (0.761, 0.752, 0.668)
    )

    rub_lines = s.strokes([
        ((0.0139, -0.405, -0.0052), (0.015, 1.0, 0.042), 0.093, 0.0022),
        ((-0.0134, -1.705, -0.0067), (0.018, 1.0, -0.035), 0.106, 0.0018),
        ((0.0076, -1.353, -0.0128), (-0.057, 1.0, -0.032), 0.141, 0.0021),
        ((-0.0145, -1.276, 0.0034), (-0.014, 1.0, -0.061), 0.052, 0.0019)
    ])

    base = s.mix(
        rub_lines * weather.smooth(0.24, 0.71, 0.41, 0.87),
        base,
        (0.105, 0.113, 0.107)
    )

    damage = s.patches([
        ((-0.0138, -0.512, -0.0054), (0.006, 0.012, 0.005)),
        ((0.0055, -1.134, 0.0137), (0.009, 0.010, 0.004)),
        ((0.0121, -1.573, -0.0084), (0.005, 0.019, 0.006)),
        ((-0.0091, -1.739, 0.0115), (0.006, 0.014, 0.006)),
        ((0.0147, -0.272, -0.0020), (0.005, 0.008, 0.007)),
        ((-0.0141, -1.290, 0.0042), (0.005, 0.023, 0.007)),
        ((0.0029, -1.801, -0.0145), (0.008, 0.012, 0.005))
    ])

    damage = damage * resin.smooth(0.26, 0.65, 0.42, 1.0)

    laminate = s.mix(
        rovings.smooth(0.26, 0.70),
        (0.131, 0.109, 0.057),
        (0.478, 0.412, 0.268)
    )

    base = s.mix(damage, base, laminate)

    edge = s.edge_distance((
        0.207, 0.140, -0.140,
        -0.650, -0.950,
        HEEL_REAR, HEEL_FRONT,
        MAIN_REAR, MAIN_FRONT
    ))

    contact = edge.smooth(0.001, 0.042, 1.0, 0.0)
    immediate = edge.smooth(0.0003, 0.0095, 1.0, 0.0)

    grime = (
        contact *
        weather.smooth(0.27, 0.70, 0.19, 0.75) *
        dirt.smooth(0.21, 0.71, 0.52, 1.0)
    )

    grime = grime.maximum(
        immediate * dirt.smooth(0.26, 0.64, 0.24, 0.83)
    )

    base = s.mix(grime, base, (0.050, 0.044, 0.029))

    salt = (
        immediate *
        resin.smooth(0.41, 0.70, 0.0, 0.74) *
        weather.smooth(0.24, 0.65, 0.34, 1.0)
    )

    salt = salt.maximum(
        damage * dirt.smooth(0.43, 0.70, 0.0, 0.48)
    )

    base = s.mix(salt, base, (0.695, 0.683, 0.611))

    nose = s.y.smooth(NOSE_Y, -1.968, 1.0, 0.0)
    cut_edge = s.y.smooth(NOSE_Y, NOSE_Y + 0.0022, 1.0, 0.0)

    seal = s.mix(
        resin.smooth(0.28, 0.71),
        (0.129, 0.101, 0.055),
        (0.423, 0.359, 0.223)
    )

    base = s.mix(nose * 0.53 + cut_edge * 0.33, base, seal)

    nose_scuffs = s.strokes([
        ((0.0145, -1.9788, 0.0017), (0.04, 1.0, -0.19), 0.012, 0.0014),
        ((-0.0090, -1.9808, 0.0116), (0.23, 1.0, 0.17), 0.009, 0.0015),
        ((0.0091, -1.9791, -0.0116), (-0.14, 1.0, -0.11), 0.010, 0.0013)
    ])

    base = s.mix(nose_scuffs * 0.85, base, (0.652, 0.610, 0.470))

    rough = weather.smooth(0.25, 0.75, 0.55, 0.71)
    rough = rough + chalk * 0.09 + rail * 0.14
    rough = rough + damage * 0.12 - grime * 0.12
    rough = rough - transfer * 0.10 + salt * 0.14
    rough = rough - cut_edge * 0.16

    height = (
        rovings * 0.29 +
        filaments * 0.13 +
        bundles * 0.11 +
        resin * 0.12 +
        weather * 0.09
    )

    height = height + rail * (rovings - 0.5) * 0.37
    height = height - scrape * 0.68 - damage * 0.92
    height = height - rub_lines * 0.24 + salt * 0.35
    height = height - nose_scuffs * 0.63
    height = height + nose * (resin - 0.5) * 0.35

    return s.finish(
        base, rough,
        height=height,
        strength=0.58,
        distance=0.00045
    )


# ---------------------------------------------------------------------
# Cut laminate end and recessed hook bed
# ---------------------------------------------------------------------

def make_cut_glass():
    s = Surface(
        "Gaff | Cut and sealed laminate",
        (0.276, 0.229, 0.145),
        0.0, 0.56
    )

    bundles = s.noise(
        (224.0, 49.0, 240.0),
        0.75, 0.38, 0.07,
        (0.074, -0.027, 0.013)
    )

    glass = s.noise(
        (486.0, 113.0, 461.0),
        0.65, 0.37, 0.06,
        (-0.017, 0.042, 0.091)
    )

    weather = s.noise(
        (76.0, 55.0, 83.0),
        1.15, 0.43, 0.13,
        (0.105, 0.162, -0.072)
    )

    base = s.mix(
        weather.smooth(0.20, 0.80),
        (0.215, 0.180, 0.118),
        (0.345, 0.300, 0.208)
    )

    base = s.mix(
        glass.smooth(0.37, 0.68, 0.0, 0.10),
        base,
        (0.638, 0.588, 0.435)
    )

    radius = s.op('SQRT', s.x * s.x + s.z * s.z)

    edge = radius.smooth(0.0114, 0.0148)
    worn = edge * weather.smooth(0.31, 0.69, 0.20, 0.45)

    base = s.mix(worn, base, (0.581, 0.546, 0.424))

    shank_distance = s.op(
        'SQRT',
        s.x * s.x + (s.z - SHANK_Z) * (s.z - SHANK_Z)
    )

    bedding = shank_distance.smooth(0.0046, 0.0082, 1.0, 0.0)

    base = s.mix(
        bedding * 0.80,
        base,
        (0.029, 0.023, 0.014)
    )

    rough = weather.smooth(0.25, 0.72, 0.40, 0.60)
    rough = rough + worn * 0.16 - bedding * 0.07

    height = bundles * 0.12 + glass * 0.14 + weather * 0.10
    height = height - worn * 0.24

    return s.finish(
        base, rough,
        height=height,
        strength=0.52, distance=0.00031
    )


def make_bedding():
    s = Surface(
        "Gaff | Dark recessed shank bedding",
        (0.029, 0.024, 0.015),
        0.0, 0.47
    )

    resin = s.noise(
        (117.0, 63.0, 131.0),
        1.0, 0.40, 0.12,
        (0.033, 0.082, -0.014)
    )

    fibre = s.noise(
        (355.0, 31.0, 327.0),
        0.75, 0.38, 0.055,
        (-0.052, -0.116, 0.033)
    )

    base = s.mix(
        resin.smooth(0.24, 0.72),
        (0.007, 0.006, 0.004),
        (0.055, 0.043, 0.025)
    )

    exposed = s.z.smooth(-0.0131, -0.0097, 1.0, 0.0)
    lip = exposed * fibre.smooth(0.31, 0.68, 0.03, 0.51)

    base = s.mix(lip, base, (0.238, 0.206, 0.129))

    socket = abs(s.y - SOCKET_Y).smooth(
        0.0025, 0.0103, 1.0, 0.0
    )

    deep = s.z.smooth(-0.011, -0.002)
    base = s.mix(socket * deep * 0.83, base, (0.003, 0.003, 0.002))

    rough = resin.smooth(0.23, 0.74, 0.32, 0.55)
    rough = rough + lip * 0.17

    height = resin * 0.23 + fibre * 0.18 + lip * 0.22

    return s.finish(
        base, rough,
        height=height,
        strength=0.37, distance=0.00029
    )


# ---------------------------------------------------------------------
# Overlapped black cord grips
# ---------------------------------------------------------------------

def make_grip():
    s = Surface(
        "Gaff | Worn wound black cord",
        (0.023, 0.026, 0.025),
        0.0, 0.62
    )

    wear = s.noise(
        (26.0, 11.0, 31.0),
        1.35, 0.43, 0.12,
        (-0.37, 0.15, 0.235)
    )

    slow_drift = s.noise(
        (12.0, 6.3, 13.0),
        0.75, 0.36, 0.035,
        (0.51, -0.24, 0.19)
    )

    winding_variation = s.noise(
        (14.0, 33.0, 16.0),
        0.60, 0.34, 0.025,
        (0.177, -0.09, 0.043)
    )

    yarn = s.noise(
        (316.0, 152.0, 303.0),
        0.65, 0.37, 0.06,
        (-0.13, 0.27, 0.072)
    )

    dirt = s.noise(
        (92.0, 51.0, 87.0),
        1.15, 0.42, 0.13,
        (0.14, 0.059, -0.133)
    )

    torn = s.noise(
        (244.0, 53.0, 228.0),
        0.75, 0.37, 0.085,
        (0.18, 0.22, -0.12)
    )

    drift = (
        (slow_drift - 0.5) * 0.42 +
        (winding_variation - 0.5) * 0.125
    )

    phase, fraction, wave, crown = s.winding(
        0.00565, drift, 0.17
    )

    valley = wave.smooth(-0.995, -0.52, 1.0, 0.0)

    overlap = (
        fraction.smooth(0.045, 0.19) *
        fraction.smooth(0.19, 0.43, 1.0, 0.0)
    )

    turn_pressure = s.noise(
        (10.0, 79.0, 12.0),
        0.60, 0.37, 0.025,
        (-0.08, 0.057, 0.19)
    )

    angle = s.angle()

    # Fine yarn is subordinate to the continuous helical cord relief.
    yarn_twist = s.op(
        'SINE',
        phase * (TAU * 2.0) +
        angle * 9.0 +
        (yarn - 0.5) * 1.1
    ).smooth(-0.92, 0.91)

    fibre_noise = s.noise(
        (149.0, 351.0, 143.0),
        0.55, 0.35, 0.06,
        (-0.053, -0.14, 0.08)
    )

    fibres = (
        yarn * 0.55 +
        fibre_noise * 0.31 +
        yarn_twist * 0.14
    )

    rear = 0.140 - abs(s.y)
    forward = 0.150 - abs(s.y + 0.800)
    edge_signed = rear.maximum(forward)

    slant = s.op('SINE', angle + s.y * 8.7)

    edge_signed = (
        edge_signed +
        slant * 0.0016 +
        (torn - 0.5) * 0.0055 +
        (slow_drift - 0.5) * 0.0022
    )

    edge = abs(edge_signed)
    cord_mask = edge_signed.smooth(-0.0022, 0.0015)

    palm_side = (
        s.z * 31.0 -
        s.x * 18.0 +
        (slow_drift - 0.5) * 0.31
    ).smooth(-0.62, 0.48, 0.43, 1.0)

    pressure = (
        edge_signed.smooth(0.012, 0.089) *
        wear.smooth(0.20, 0.68, 0.47, 1.0) *
        palm_side
    )

    hot_spots = s.patches([
        ((0.0123, -0.034, 0.0091), (0.018, 0.069, 0.016)),
        ((-0.0078, 0.043, 0.0140), (0.016, 0.051, 0.012)),
        ((0.0126, -0.784, 0.0089), (0.017, 0.085, 0.016)),
        ((-0.0132, -0.851, -0.0060), (0.014, 0.055, 0.013)),
        ((0.0084, -0.890, -0.0140), (0.015, 0.031, 0.011))
    ])

    pressure = pressure.maximum(
        hot_spots * wear.smooth(0.23, 0.68, 0.56, 1.0)
    )

    flattened = (
        pressure *
        turn_pressure.smooth(0.29, 0.67, 0.34, 1.0)
    )

    base = s.mix(
        fibres.smooth(0.28, 0.70),
        (0.0041, 0.0050, 0.0051),
        (0.024, 0.028, 0.027)
    )

    base = s.mix(
        crown * 0.46,
        base,
        (0.041, 0.044, 0.041)
    )

    base = s.mix(
        overlap * 0.22,
        base,
        (0.057, 0.055, 0.047)
    )

    base = s.mix(
        valley * 0.89,
        base,
        (0.0021, 0.0024, 0.0023)
    )

    burnished = s.mix(
        fibres.smooth(0.28, 0.69),
        (0.034, 0.038, 0.039),
        (0.111, 0.116, 0.109)
    )

    base = s.mix(
        pressure * (0.67 - valley * 0.41) +
        flattened * crown * 0.25,
        base,
        burnished
    )

    dry_rub = (
        torn.smooth(0.50, 0.72) *
        wear.smooth(0.34, 0.68, 0.0, 0.40) *
        crown
    )

    base = s.mix(dry_rub, base, (0.129, 0.119, 0.098))

    edge_band = edge.smooth(0.001, 0.018, 1.0, 0.0)

    trapped_dirt = (
        (valley * 0.39).maximum(edge_band) *
        dirt.smooth(0.29, 0.67, 0.11, 0.77)
    )

    base = s.mix(
        trapped_dirt,
        base,
        (0.024, 0.018, 0.011)
    )

    damaged_end = s.patch(
        (0.0098, -0.947, 0.0111),
        (0.025, 0.031, 0.023)
    )

    end_wear = edge.smooth(0.0003, 0.0125, 1.0, 0.0)

    fray = (
        end_wear *
        torn.smooth(0.28, 0.68, 0.13, 1.0) *
        damaged_end
    )

    yarn_ends = s.mix(
        fibres.smooth(0.27, 0.69),
        (0.054, 0.050, 0.041),
        (0.295, 0.259, 0.194)
    )

    base = s.mix(fray, base, yarn_ends)

    lifted = (
        edge.smooth(0.0003, 0.0089, 1.0, 0.0) *
        torn.smooth(0.36, 0.68) *
        damaged_end
    )

    loose_strands = s.strokes([
        ((0.0103, -0.9455, 0.0132), (0.19, 1.0, -0.14), 0.012, 0.00085),
        ((0.0143, -0.9450, 0.0087), (-0.14, 1.0, 0.23), 0.009, 0.00081),
        ((0.0066, -0.9440, 0.0155), (-0.24, 1.0, 0.095), 0.014, 0.00086)
    ])

    base = s.mix(
        loose_strands * 0.76,
        base,
        (0.210, 0.188, 0.140)
    )

    salt = (
        edge_band *
        yarn.smooth(0.45, 0.71) *
        dirt.smooth(0.38, 0.69, 0.0, 0.39)
    )

    base = s.mix(salt, base, (0.351, 0.338, 0.283))

    glue = (
        end_wear *
        dirt.smooth(0.43, 0.70) *
        wear.smooth(0.25, 0.68, 0.17, 0.61)
    )

    base = s.mix(glue, base, (0.095, 0.065, 0.029))

    exposed_pole = s.mix(
        torn.smooth(0.28, 0.71),
        (0.124, 0.106, 0.063),
        (0.380, 0.333, 0.211)
    )

    base = s.mix(cord_mask, exposed_pole, base)

    rough = yarn.smooth(0.25, 0.74, 0.62, 0.79)
    rough = rough - pressure * 0.25 - flattened * 0.24
    rough = rough + valley * 0.105 + fray * 0.13
    rough = rough - glue * 0.20 + salt * 0.09
    rough = s.lerp(cord_mask, 0.68, rough)

    cord_height = (
        crown * 0.93 +
        overlap * 0.15 -
        valley * 0.13
    )

    cord_height = cord_height * (
        1.0 - pressure * 0.14 - flattened * 0.36
    )

    height = cord_height
    height = height + (fibres - 0.5) * (0.23 - pressure * 0.11)
    height = height + fray * 0.43 + lifted * 0.64
    height = height + loose_strands * 0.47
    height = height + salt * 0.14 + glue * 0.13
    height = height * cord_mask

    return s.finish(
        base, rough,
        height=height,
        strength=0.36,
        distance=0.00124
    )


# ---------------------------------------------------------------------
# Black rubber butt with a worn rolled rim
# ---------------------------------------------------------------------

def make_rubber():
    s = Surface(
        "Gaff | Scuffed black rubber",
        (0.017, 0.020, 0.019),
        0.0, 0.61
    )

    rubber = s.noise(
        (217.0, 186.0, 204.0),
        0.80, 0.39, 0.08
    )

    wear = s.noise(
        (49.0, 33.0, 53.0),
        1.3, 0.42, 0.16,
        (0.14, -0.11, 0.28)
    )

    abrasion = s.noise(
        (141.0, 79.0, 139.0),
        0.85, 0.40, 0.10,
        (-0.08, 0.045, 0.19)
    )

    base = s.mix(
        rubber.smooth(0.28, 0.72),
        (0.0045, 0.0057, 0.0060),
        (0.026, 0.029, 0.028)
    )

    radius = s.op('SQRT', s.x * s.x + s.z * s.z)

    end = s.y.smooth(0.235, 0.249)
    end_rim = end * radius.smooth(0.007, 0.0165, 0.15, 1.0)

    lip = abs(s.y - 0.2117).smooth(
        0.0003, 0.0050, 1.0, 0.0
    )

    worn = (
        end_rim.maximum(lip * 0.73) *
        wear.smooth(0.25, 0.68, 0.18, 0.98)
    )

    edge_rubber = s.mix(
        abrasion.smooth(0.29, 0.69),
        (0.053, 0.055, 0.052),
        (0.141, 0.140, 0.126)
    )

    base = s.mix(worn, base, edge_rubber)

    scuffs = s.strokes([
        ((0.0091, 0.2493, -0.0081), (0.56, -0.04, 0.83), 0.016, 0.0017),
        ((-0.0128, 0.2488, 0.0068), (0.35, 0.13, 0.91), 0.013, 0.0016),
        ((0.0172, 0.2360, -0.0052), (-0.09, 0.96, -0.25), 0.021, 0.0018),
        ((-0.0120, 0.2110, -0.0141), (0.64, 0.59, -0.53), 0.009, 0.0015),
        ((0.0032, 0.2499, 0.0067), (0.83, 0.0, -0.36), 0.012, 0.0016),
        ((-0.0174, 0.2421, -0.0048), (-0.08, 0.92, 0.27), 0.010, 0.0017)
    ])

    scuffs = scuffs * abrasion.smooth(0.20, 0.70, 0.51, 1.0)

    base = s.mix(
        scuffs * 0.89,
        base,
        (0.194, 0.184, 0.158)
    )

    staining = (
        abrasion.smooth(0.45, 0.72) *
        wear.smooth(0.32, 0.68, 0.04, 0.36)
    )

    base = s.mix(staining, base, (0.106, 0.100, 0.081))

    recess = abs(s.y - 0.2161).smooth(
        0.0003, 0.0037, 1.0, 0.0
    )

    seat = s.y.smooth(0.207, 0.211, 1.0, 0.0)

    salt = (
        seat.maximum(recess * 0.81) *
        rubber.smooth(0.43, 0.69, 0.0, 0.55)
    )

    base = s.mix(salt, base, (0.363, 0.348, 0.296))

    rough = rubber.smooth(0.25, 0.72, 0.49, 0.66)
    rough = rough + worn * 0.15 - scuffs * 0.11 + salt * 0.16

    height = rubber * 0.26 - scuffs * 0.65
    height = height + salt * 0.26 - staining * 0.11

    return s.finish(
        base, rough,
        height=height,
        strength=0.43,
        distance=0.00036
    )


# ---------------------------------------------------------------------
# Two-millimetre tarred seine twine beneath thin satin epoxy
# ---------------------------------------------------------------------

def make_binding(tucked=False):
    s = Surface(
        "Gaff | Tucked black seine twine" if tucked else
        "Gaff | Tarred seine twine under satin epoxy",
        (0.017, 0.013, 0.009),
        0.0, 0.40
    )

    coat = s.noise(
        (33.0, 23.0, 37.0),
        1.15, 0.41, 0.09,
        (0.09, -0.047, 0.132)
    )

    cord = s.noise(
        (344.0, 211.0, 326.0),
        0.65, 0.36, 0.055,
        (0.22, -0.28, 0.045)
    )

    slow = s.noise(
        (13.0, 12.0, 15.0),
        0.80, 0.36, 0.04,
        (-0.27, 0.19, 0.22)
    )

    tension = s.noise(
        (22.0, 72.0, 25.0),
        0.65, 0.36, 0.025,
        (0.093, 0.118, -0.073)
    )

    damage = s.noise(
        (192.0, 139.0, 183.0),
        0.80, 0.39, 0.10,
        (-0.115, -0.18, 0.214)
    )

    fine = s.noise(
        (438.0, 310.0, 422.0),
        0.55, 0.36, 0.045,
        (-0.035, 0.04, 0.119)
    )

    drift = (
        (slow - 0.5) * 0.37 +
        (tension - 0.5) * 0.15
    )

    phase, fraction, wave, arc = s.winding(
        0.0020, drift, 0.27, -1.0
    )

    if tucked:
        crown = cord.smooth(0.26, 0.72, 0.38, 0.88)
        valley = cord.smooth(0.25, 0.47, 0.21, 0.0)
        twist = fine
    else:
        crown = arc * tension.smooth(0.23, 0.72, 0.89, 1.0)
        valley = wave.smooth(-0.996, -0.50, 1.0, 0.0)

        twist = s.op(
            'SINE',
            phase * (TAU * 2.0) +
            s.angle() * 7.0 +
            (cord - 0.5) * 1.6
        ).smooth(-0.95, 0.95)

    tar = s.mix(
        cord.smooth(0.27, 0.72),
        (0.0031, 0.0027, 0.0020),
        (0.0165, 0.0138, 0.0103)
    )

    tar = s.mix(
        crown * 0.70,
        tar,
        (0.026, 0.021, 0.015)
    )

    tar = s.mix(
        twist * crown * 0.095,
        tar,
        (0.051, 0.043, 0.032)
    )

    tar = s.mix(
        valley * 0.93,
        tar,
        (0.0016, 0.0015, 0.0012)
    )

    edge_d = s.edge_distance((
        MAIN_REAR, MAIN_FRONT, HEEL_REAR, HEEL_FRONT
    ))

    edge = edge_d.smooth(0.0005, 0.0075, 1.0, 0.0)

    # A thin dark translucent-looking film, represented entirely by
    # colour, roughness and normal variations.
    resin_tint = s.mix(
        coat.smooth(0.26, 0.72),
        (0.012, 0.010, 0.007),
        (0.033, 0.026, 0.017)
    )

    coverage = coat.smooth(0.26, 0.72, 0.17, 0.38)
    coverage = coverage + valley * 0.10 + edge * 0.055

    # One broken patch on the exposed right flank.
    patch = s.patch(
        (0.0153, -1.9348, 0.0066),
        (0.0062, 0.0104, 0.0068)
    )

    broken = patch + (damage - 0.5) * 0.30
    chip = broken.smooth(0.25, 0.61) * patch.smooth(0.03, 0.19)
    chip_lip = (
        broken.smooth(0.14, 0.32) *
        broken.smooth(0.32, 0.50, 1.0, 0.0) *
        patch.smooth(0.04, 0.20)
    )

    # Three isolated hairline fractures with individually chosen paths.
    # No cellular crack field is used.
    crack_wander = (
        (damage - 0.5) * 0.00054 +
        (coat - 0.5) * 0.00064
    )

    crack_a = s.cylindrical_line(
        0.62, -1.9178, 0.01695,
        0.0142, -0.34, 0.00046, crack_wander
    )

    crack_b = s.cylindrical_line(
        2.57, -1.9516, 0.01695,
        0.0096, 0.71, 0.00043, crack_wander * 0.72
    )

    crack_c = s.cylindrical_line(
        -0.46, -1.8374, 0.01680,
        0.0087, 0.26, 0.00044, crack_wander * 0.83
    )

    fractures = crack_a.maximum(crack_b).maximum(crack_c)
    fractures = fractures * tension.smooth(0.22, 0.72, 0.58, 1.0)

    chip = chip * 0.0
    chip_lip = chip_lip * 0.0
    fractures = fractures * 0.0

    if tucked:
        coverage = coverage * 0.54
        fractures = fractures * 0.0

    coverage = coverage * (1.0 - chip * 0.94)

    base = s.mix(coverage, tar, resin_tint)

    exposed_twine = s.mix(
        fine.smooth(0.28, 0.70),
        (0.009, 0.008, 0.006),
        (0.049, 0.043, 0.033)
    )

    base = s.mix(chip * 0.84, base, exposed_twine)

    base = s.mix(
        chip_lip * 0.48,
        base,
        (0.089, 0.078, 0.058)
    )

    base = s.mix(
        fractures * 0.86,
        base,
        (0.0021, 0.0019, 0.0014)
    )

    pin_left = s.distance((-0.0140, PIN_Y, PIN_Z))
    pin_right = s.distance((0.0140, PIN_Y, PIN_Z))
    pin_dist = pin_left.minimum(pin_right)

    seat = pin_dist.smooth(0.0001, 0.0002, 0.0, 0.0)

    old_tar = (
        seat *
        coat.smooth(0.25, 0.69, 0.18, 0.70)
    )

    base = s.mix(old_tar, base, (0.024, 0.018, 0.011))

    salt = (
        edge.maximum(seat * 0.84).maximum(chip_lip * 0.47) *
        damage.smooth(0.46, 0.71, 0.0, 0.42) *
        cord.smooth(0.29, 0.69, 0.35, 1.0)
    )

    base = s.mix(salt, base, (0.295, 0.285, 0.244))

    rough = coat.smooth(0.25, 0.73, 0.50, 0.63)
    rough = rough + cord * 0.046 - crown * 0.044
    rough = rough + valley * 0.048
    rough = rough + chip * 0.24 + fractures * 0.14
    rough = rough + salt * 0.20

    cord_height = crown * 0.93 - valley * 0.14
    cord_height = cord_height * (1.0 - coverage * 0.32)

    if tucked:
        cord_height = cord_height * 0.22

    height = cord_height
    height = height + (cord - 0.5) * 0.12
    height = height + (twist - 0.5) * 0.065
    height = height + (fine - 0.5) * 0.055
    height = height + coverage * 0.13
    height = height - chip * 0.39 - fractures * 0.25
    height = height + chip_lip * 0.18 + salt * 0.19

    return s.finish(
        base, rough,
        height=height,
        strength=0.34 if not tucked else 0.30,
        distance=0.00065 if not tucked else 0.00032
    )


# ---------------------------------------------------------------------
# Marine stainless with brushed bar, crossing scratches and filed point
# ---------------------------------------------------------------------

def make_stainless():
    s = Surface(
        "Gaff | Salt-worn satin stainless",
        (0.362, 0.389, 0.399),
        1.0, 0.36
    )

    # Develop the bar's longitudinal coordinate continuously around
    # the bend. Scratch direction follows the steel through the crown.
    dy = TANGENCY_Y - s.y
    dz = s.z - BEND_CENTRE_Z

    bend_y = dy.maximum(0.0)
    straight_y = (-dy).maximum(0.0)

    theta = s.op('ARCTAN2', bend_y, dz)

    lower = dz.smooth(-0.003, 0.003, 1.0, 0.0)

    along = (
        theta * BEND_RADIUS +
        straight_y * (lower * 2.0 - 1.0)
    )

    radial = s.op(
        'SQRT',
        bend_y * bend_y + dz * dz
    ) - BEND_RADIUS

    developed = s.vec(s.x, along, radial)

    satin = s.noise(
        (97.0, 31.0, 101.0),
        1.1, 0.40, 0.09,
        (0.025, -0.019, 0.074),
        developed
    )

    brush = s.noise(
        (518.0, 24.0, 493.0),
        0.60, 0.36, 0.033,
        (0.093, 0.054, -0.071),
        developed
    )

    oxide = s.noise(
        (143.0, 69.0, 137.0),
        1.1, 0.41, 0.14,
        (0.148, -0.094, 0.186)
    )

    salt_field = s.noise(
        (251.0, 162.0, 244.0),
        0.85, 0.39, 0.12,
        (-0.057, 0.092, 0.112)
    )

    crust = s.noise(
        (477.0, 319.0, 454.0),
        0.70, 0.38, 0.085,
        (0.083, -0.038, 0.057)
    )

    wear = s.noise(
        (87.0, 40.0, 91.0),
        1.0, 0.42, 0.10,
        (-0.072, 0.042, 0.139),
        developed
    )

    steel = s.mix(
        satin.smooth(0.26, 0.73),
        (0.222, 0.247, 0.260),
        (0.408, 0.436, 0.449)
    )

    steel = s.mix(
        brush.smooth(0.28, 0.71, 0.03, 0.38),
        steel,
        (0.532, 0.553, 0.561)
    )

    # Unequal crossing directions produce individual oblique scores.
    # Both fields turn with the hook.
    scratch_pos_a = s.vec(
        s.x + along * 0.077,
        along,
        radial - along * 0.046
    )

    scratch_pos_b = s.vec(
        s.x - along * 0.116,
        along,
        radial + along * 0.082
    )

    scratch_pos_c = s.vec(
        s.x + along * 0.029,
        along,
        radial + along * 0.142
    )

    groove_a = s.noise(
        (623.0, 34.0, 552.0),
        0.50, 0.35, 0.025,
        (0.023, -0.041, 0.061),
        scratch_pos_a
    )

    groove_b = s.noise(
        (479.0, 47.0, 581.0),
        0.55, 0.36, 0.032,
        (-0.067, 0.113, 0.078),
        scratch_pos_b
    )

    groove_c = s.noise(
        (551.0, 66.0, 446.0),
        0.45, 0.34, 0.035,
        (0.144, -0.026, -0.084),
        scratch_pos_c
    )

    score_a = (
        groove_a.smooth(0.545, 0.683) *
        wear.smooth(0.27, 0.66, 0.22, 0.97)
    )

    score_b = (
        groove_b.smooth(0.55, 0.694) *
        satin.smooth(0.31, 0.70, 0.17, 0.91)
    )

    score_c = (
        groove_c.smooth(0.56, 0.705) *
        wear.smooth(0.28, 0.69, 0.77, 0.08)
    )

    crossing = score_a.maximum(score_b).maximum(score_c * 0.76)

    shoulder = (
        groove_a.smooth(0.46, 0.55) *
        groove_a.smooth(0.55, 0.64, 1.0, 0.0) *
        wear.smooth(0.31, 0.68, 0.15, 0.64)
    )

    steel = s.mix(
        crossing * 0.58,
        steel,
        (0.166, 0.185, 0.197)
    )

    steel = s.mix(
        shoulder * 0.62,
        steel,
        (0.622, 0.643, 0.650)
    )

    individual = s.strokes([
        ((0.0041, -2.059, -0.0076), (-0.018, 1.0, -0.031), 0.041, 0.00079),
        ((-0.0037, -2.086, -0.0113), (0.043, 1.0, -0.058), 0.027, 0.00076),
        ((0.0027, -2.1482, -0.0530), (0.10, -0.02, 1.0), 0.014, 0.00082),
        ((0.0039, -2.089, -0.0922), (-0.056, 1.0, 0.074), 0.024, 0.00074),
        ((-0.0035, -2.113, -0.0909), (0.042, 0.98, -0.19), 0.018, 0.00082),
        ((0.0043, -2.018, -0.0097), (0.012, 1.0, 0.084), 0.021, 0.00073),
        ((-0.0040, -2.073, -0.0921), (0.038, 1.0, 0.081), 0.017, 0.00078),
        ((0.0007, -2.032, -0.0047), (0.15, 1.0, -0.027), 0.019, 0.00080)
    ])

    individual = individual * wear.smooth(0.22, 0.70, 0.54, 1.0)

    steel = s.mix(
        individual * 0.73,
        steel,
        (0.634, 0.650, 0.658)
    )

    rubbed_bend = (
        s.y.smooth(-2.146, -2.102, 1.0, 0.0) *
        radial.smooth(-0.0037, 0.0034, 0.25, 1.0) *
        wear.smooth(0.24, 0.69, 0.46, 0.98)
    )

    rubbed_bend = rubbed_bend.maximum(
        s.patch(
            (0.0031, -2.132, -0.0815),
            (0.007, 0.021, 0.019)
        ) * 0.69
    )

    steel = s.mix(
        rubbed_bend * 0.76,
        steel,
        (0.572, 0.596, 0.607)
    )

    root = s.distance((0.0, NOSE_Y, SHANK_Z))
    entry = root.smooth(0.003, 0.053, 1.0, 0.0)

    socket_zone = s.distance(
        (0.0, SOCKET_Y, SHANK_Z)
    ).smooth(0.002, 0.019, 1.0, 0.0)

    pin_zone = abs(s.y - PIN_Y).smooth(
        0.0015, 0.0051, 1.0, 0.0
    )

    tea_zone = entry.maximum(socket_zone).maximum(pin_zone * 0.76)

    tea = (
        tea_zone *
        oxide.smooth(0.27, 0.68, 0.15, 0.84) *
        satin.smooth(0.20, 0.71, 0.66, 1.0)
    )

    tea_color = s.mix(
        oxide.smooth(0.30, 0.71),
        (0.093, 0.048, 0.018),
        (0.271, 0.153, 0.061)
    )

    steel = s.mix(tea, steel, tea_color)

    salt_zone = s.patches([
        ((0.0021, -2.118, -0.0144), (0.006, 0.015, 0.009)),
        ((-0.0025, -2.138, -0.0710), (0.006, 0.012, 0.013)),
        ((0.0031, -2.083, -0.0931), (0.006, 0.017, 0.006)),
        ((-0.0022, -2.026, -0.0101), (0.006, 0.012, 0.006)),
        ((0.0037, -2.063, -0.0066), (0.005, 0.009, 0.005)),
        ((-0.0032, -2.142, -0.0363), (0.005, 0.011, 0.010)),
        ((0.0018, -2.100, -0.0976), (0.005, 0.010, 0.005)),
        ((-0.0029, -2.008, -0.0062), (0.005, 0.007, 0.005))
    ])

    salt_zone = salt_zone.maximum(
        root.smooth(0.003, 0.023, 1.0, 0.0)
    )

    salt_zone = salt_zone.maximum(socket_zone * 0.77)
    salt_zone = salt_zone.maximum(pin_zone * 0.54)

    salt_body = (
        salt_field.smooth(0.39, 0.64) *
        crust.smooth(0.24, 0.70, 0.43, 1.0)
    )

    salt = (
        salt_zone *
        salt_body *
        oxide.smooth(0.23, 0.66, 0.52, 1.0)
    ).clamp()

    salt_color = s.mix(
        crust.smooth(0.29, 0.70),
        (0.430, 0.438, 0.408),
        (0.810, 0.802, 0.719)
    )

    steel = s.mix(salt, steel, salt_color)

    point = (
        lower *
        s.y.smooth(-2.063, -2.032)
    )

    # Two irregular, crossing file directions on the tapered return.
    # The directional fields use metre coordinates and soft coverage.
    file_pos_a = s.vec(
        s.x,
        s.y + s.x * 0.84 - (s.z - RETURN_Z) * 0.48,
        s.z
    )

    file_pos_b = s.vec(
        s.x,
        s.y - s.x * 0.67 + (s.z - RETURN_Z) * 0.81,
        s.z
    )

    file_a = s.noise(
        (61.0, 618.0, 76.0),
        0.44, 0.34, 0.027,
        (0.031, -0.071, 0.014),
        file_pos_a
    )

    file_b = s.noise(
        (83.0, 473.0, 69.0),
        0.47, 0.35, 0.034,
        (-0.028, 0.045, 0.035),
        file_pos_b
    )

    cuts_a = (
        file_a.smooth(0.488, 0.658) *
        wear.smooth(0.23, 0.68, 0.54, 1.0)
    )

    cuts_b = (
        file_b.smooth(0.507, 0.669) *
        oxide.smooth(0.23, 0.69, 0.40, 0.94)
    )

    cuts = cuts_a.maximum(cuts_b)

    file_shoulders = (
        file_a.smooth(0.32, 0.45) *
        file_a.smooth(0.45, 0.57, 1.0, 0.0)
    )

    bright_steel = s.mix(
        brush.smooth(0.25, 0.72),
        (0.405, 0.433, 0.447),
        (0.648, 0.666, 0.674)
    )

    bright_steel = s.mix(
        cuts * 0.72,
        bright_steel,
        (0.205, 0.234, 0.249)
    )

    bright_steel = s.mix(
        file_shoulders * 0.46,
        bright_steel,
        (0.733, 0.746, 0.750)
    )

    tip_polish = lower * s.y.smooth(-2.016, -1.999)

    bright_steel = s.mix(
        tip_polish * 0.43,
        bright_steel,
        (0.655, 0.681, 0.690)
    )

    steel = s.mix(point, steel, bright_steel)

    rough = brush.smooth(0.23, 0.76, 0.306, 0.447)
    rough = rough + crossing * 0.09 - shoulder * 0.072
    rough = rough - individual * 0.11 - rubbed_bend * 0.15
    rough = rough + tea * 0.22 + salt * 0.39

    filed_roughness = (
        0.204 +
        file_a * 0.071 +
        cuts * 0.131 -
        file_shoulders * 0.052 -
        tip_polish * 0.044
    )

    rough = s.lerp(point, rough, filed_roughness)

    metallic = (1.0 - tea * 0.47) * (1.0 - salt * 0.98)
    metallic = s.lerp(point, metallic, 1.0)

    height = brush * 0.24
    height = height - crossing * 0.55 + shoulder * 0.19
    height = height - individual * 0.64
    height = height + tea * 0.21 + salt * 0.91
    height = height + crust * salt * 0.24

    file_height = (
        brush * 0.12 -
        cuts_a * 0.54 -
        cuts_b * 0.46 +
        file_shoulders * 0.30
    )

    height = s.lerp(point, height, file_height)

    return s.finish(
        steel, rough, metallic,
        height=height,
        strength=0.57,
        distance=0.000215
    )


materials = [
    make_fibreglass(),
    make_grip(),
    make_rubber(),
    make_binding(False),
    make_binding(True),
    make_stainless(),
    make_cut_glass(),
    make_bedding()
]

GLASS, GRIP, RUBBER, BINDING, TUCK, STEEL, CUT, BED = range(8)

# Linear density hints for the subsequent one-atlas bake.
# These are face-domain values in texels per metre.
DENSITY = {
    GLASS: 1080.0,
    GRIP: 2180.0,
    RUBBER: 1820.0,
    BINDING: 3320.0,
    TUCK: 3200.0,
    STEEL: 3380.0,
    CUT: 2450.0,
    BED: 2350.0
}

for i, material in enumerate(materials):
    material["target_texels_per_metre"] = DENSITY[i]
    material["texture_set"] = "Gaff"


# ---------------------------------------------------------------------
# Indexed mesh construction
# ---------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_normals = []
face_smooth = []
face_density = []
seam_edges = set()


def unit(value):
    v = Vector(value)

    if v.length_squared < 1.0e-20:
        raise ValueError("Degenerate direction")

    v.normalize()
    return v


def vertex(co):
    index = len(vertices)
    vertices.append(tuple(float(v) for v in co))
    return index


def position(index):
    return Vector(vertices[index])


def seam(a, b):
    seam_edges.add((min(a, b), max(a, b)))


def mark_ring(ring):
    for i, a in enumerate(ring):
        seam(a, ring[(i + 1) % len(ring)])


def face(indices, material, normals=None, density=None):
    indices = tuple(indices)

    assert len(indices) >= 3
    assert len(indices) == len(set(indices))

    faces.append(indices)
    face_materials.append(material)
    face_density.append(DENSITY[material] if density is None else density)

    if normals is None:
        origin = position(indices[0])
        n = Vector((0.0, 0.0, 0.0))

        for i in range(1, len(indices) - 1):
            a = position(indices[i]) - origin
            b = position(indices[i + 1]) - origin
            n += a.cross(b)

        n = tuple(unit(n))

        face_normals.append([n] * len(indices))
        face_smooth.append(False)

    else:
        assert len(normals) == len(indices)
        face_normals.append([tuple(unit(n)) for n in normals])
        face_smooth.append(True)


def bridge(a, b, material, normals_a, normals_b,
           seam_index=0, density=None):
    count = len(a)

    assert len(b) == count
    assert len(normals_a) == count
    assert len(normals_b) == count

    for i in range(count):
        j = (i + 1) % count

        face(
            (a[i], a[j], b[j], b[i]),
            material,
            (
                normals_a[i],
                normals_a[j],
                normals_b[j],
                normals_b[i]
            ),
            density=density
        )

    if seam_index is not None:
        seam(a[seam_index % count], b[seam_index % count])


def close_ring(ring, material, reverse=False, density=None):
    indices = list(ring)

    if reverse:
        indices.reverse()

    face(indices, material, density=density)
    mark_ring(ring)


def triangle_total():
    return sum(len(f) - 2 for f in faces)


def ring_normals(rings, row):
    ring = rings[row]
    count = len(ring)
    result = []

    for i in range(count):
        p = position(ring[i])
        prev = position(ring[(i - 1) % count])
        nxt = position(ring[(i + 1) % count])

        circumferential = unit(p - prev) + unit(nxt - p)

        if row == 0:
            axial = unit(position(rings[1][i]) - p)

        elif row == len(rings) - 1:
            axial = unit(p - position(rings[row - 1][i]))

        else:
            axial = (
                unit(p - position(rings[row - 1][i])) +
                unit(position(rings[row + 1][i]) - p)
            )

        result.append(unit(circumferential.cross(axial)))

    return result


def radial_normals(count, axial_bias=0.0):
    return [
        unit((
            math.sin(TAU * i / count),
            axial_bias,
            -math.cos(TAU * i / count)
        ))
        for i in range(count)
    ]


def round_ring(y, radius, count=SHAFT_SIDES):
    return [
        vertex((
            radius * math.sin(TAU * i / count),
            y,
            -radius * math.cos(TAU * i / count)
        ))
        for i in range(count)
    ]


def profile_normals(profile):
    result = []

    for k, (y, r) in enumerate(profile):
        if k == 0:
            d = Vector((0.0, 1.0))

        elif k == len(profile) - 1:
            py, pr = profile[k - 1]
            d = Vector((py - y, r - pr)).normalized()

        else:
            py, pr = profile[k - 1]
            ny, nr = profile[k + 1]

            a = Vector((py - y, r - pr)).normalized()
            b = Vector((y - ny, nr - r)).normalized()
            d = (a + b).normalized()

        row = []

        for i in range(SHAFT_SIDES):
            angle = TAU * i / SHAFT_SIDES

            row.append(unit((
                math.sin(angle) * d.x,
                d.y,
                -math.cos(angle) * d.x
            )))

        result.append(row)

    return result


# ---------------------------------------------------------------------
# Integrated twenty-sided pole, grips and rolled rubber cap
# ---------------------------------------------------------------------

cap_profile = [
    (0.25000, 0.01290),
    (0.24975, 0.01470),
    (0.24883, 0.01648),
    (0.24736, 0.01772),
    (0.24560, 0.01828),
    (0.24360, 0.01840),
    (0.21780, 0.01770),
    (0.21600, 0.01762),
    (0.21430, 0.01845),
    (0.21230, 0.01893),
    (0.21045, 0.01880),
    (0.20880, 0.01814),
    (0.20765, 0.01705),
    (0.20700, 0.01500)
]

profiles = [
    (y, r, RUBBER)
    for y, r in cap_profile
]

profiles.extend([
    (0.14000, 0.01500, GLASS),
    (0.13620, 0.01713, GRIP),
    (-0.13620, 0.01713, GRIP),
    (-0.14000, 0.01500, GRIP),

    (-0.65000, 0.01500, GLASS),
    (-0.65410, 0.01718, GRIP),
    (-0.94590, 0.01718, GRIP),
    (-0.95000, 0.01500, GRIP),

    (-1.38500, 0.01500, GLASS),
    (-1.84600, 0.01500, GLASS),
    (SOCKET_Y + 0.00595, 0.01500, GLASS)
])

assert len(profiles) == 25

shaft = [
    round_ring(y, radius)
    for y, radius, material in profiles
]

cap_normals = profile_normals(cap_profile)
cap_normals[-1] = radial_normals(SHAFT_SIDES, -2.15)

close_ring(shaft[0], RUBBER, reverse=True)

for k in range(1, len(cap_profile)):
    bridge(
        shaft[k - 1], shaft[k], RUBBER,
        cap_normals[k - 1], cap_normals[k],
        0
    )

mark_ring(shaft[13])

straight = radial_normals(SHAFT_SIDES)

for k in range(14, 24):
    material = profiles[k][2]

    na = straight
    nb = straight

    if k in (15, 19):
        na = radial_normals(SHAFT_SIDES, 0.72)
        nb = radial_normals(SHAFT_SIDES, 0.14)

    elif k in (17, 21):
        na = radial_normals(SHAFT_SIDES, -0.14)
        nb = radial_normals(SHAFT_SIDES, -0.72)

    bridge(
        shaft[k - 1], shaft[k], material,
        na, nb, 0
    )

for k in (14, 17, 18, 21, 22, 23):
    mark_ring(shaft[k])

assert triangle_total() == 938


# ---------------------------------------------------------------------
# Exposed underside of the returned tang socket
# ---------------------------------------------------------------------

# The short heel whipping and the main serving leave a serviceable
# opening around the bent end of the stainless shank.
# The socket has real walls, a rounded rear mouth and a blind floor.

back = shaft[-1]
previous = shaft[-2]

MOUTH_RADIUS = 0.00595
LIP_X = 0.00595
LIP_Z = -0.01376

vertices[back[0]] = (
    0.0,
    SOCKET_Y + MOUTH_RADIUS,
    -0.01500
)

vertices[back[1]] = (
    LIP_X, SOCKET_Y, LIP_Z
)

vertices[back[19]] = (
    -LIP_X, SOCKET_Y, LIP_Z
)

half = MOUTH_RADIUS / math.sqrt(2.0)
half_z = -math.sqrt(SHAFT_RADIUS ** 2 - half ** 2)

mouth_left = vertex((
    -half,
    SOCKET_Y + half,
    half_z
))

mouth_right = vertex((
    half,
    SOCKET_Y + half,
    half_z
))


def pole_normal(index):
    x, y, z = vertices[index]
    return unit((x, 0.0, z))


def glass_face(indices):
    face(
        indices,
        GLASS,
        tuple(pole_normal(i) for i in indices)
    )


for i in range(SHAFT_SIDES):
    j = (i + 1) % SHAFT_SIDES

    if i == 19:
        m = mouth_left

    elif i == 0:
        m = mouth_right

    else:
        glass_face((
            previous[i], previous[j],
            back[j], back[i]
        ))
        continue

    glass_face((previous[i], previous[j], m))
    glass_face((previous[j], back[j], m))
    glass_face((previous[i], m, back[i]))

seam(previous[0], back[0])

assert triangle_total() == 980


# ---------------------------------------------------------------------
# Recessed 120 mm shank channel and crisp cut end
# ---------------------------------------------------------------------

# Each section has nineteen outer vertices and eleven inner vertices.
# The lower slot opens onto the underside of the pole.
# The wire is smaller than the bed, leaving a visible dark margin.

def channel_ring(y, outer_radius, lip_x, lip_z,
                 bed_radius, wall_z, edge_variation=0.0):

    outer = []

    variations = {
        2: -0.00009,
        3: 0.00004,
        4: -0.00013,
        5: -0.00004,
        6: -0.00019,
        7: 0.00003,
        8: -0.00008,
        9: 0.00005,
        10: -0.00014,
        11: 0.00002,
        12: -0.00007,
        13: -0.00016,
        14: 0.00003,
        15: -0.00006,
        16: -0.00012,
        17: 0.00002,
        18: -0.00008
    }

    for i in range(1, 20):
        a = TAU * i / SHAFT_SIDES

        if i == 1:
            x, z = lip_x, lip_z

        elif i == 19:
            x, z = -lip_x, lip_z

        else:
            r = outer_radius + edge_variation * variations[i]
            x = r * math.sin(a)
            z = -r * math.cos(a)

        outer.append(vertex((x, y, z)))

    inner = [vertex((-bed_radius, y, wall_z))]

    for k in range(9):
        a = PI * k / 8.0

        inner.append(vertex((
            -bed_radius * math.cos(a),
            y,
            SHANK_Z + bed_radius * math.sin(a)
        )))

    inner.append(vertex((bed_radius, y, wall_z)))

    assert len(outer) == 19
    assert len(inner) == 11

    return outer + inner


channel_rows = [
    channel_ring(
        CHANNEL_Y, 0.01500,
        LIP_X, LIP_Z,
        BED_RADIUS, -0.01292
    ),
    channel_ring(
        -1.98270, 0.01500,
        LIP_X, LIP_Z,
        BED_RADIUS, -0.01292
    ),
    channel_ring(
        -1.98402, 0.01486,
        0.00598, -0.01351,
        0.00515, -0.01283,
        0.35
    ),
    channel_ring(
        NOSE_Y, 0.01435,
        0.00608, -0.01299,
        0.00541, -0.01262,
        1.0
    )
]

channel_start = channel_rows[0]

for i in range(18):
    a0 = back[i + 1]
    a1 = back[i + 2]
    b0 = channel_start[i]
    b1 = channel_start[i + 1]

    face(
        (a0, a1, b1, b0),
        GLASS,
        (
            pole_normal(a0), pole_normal(a1),
            pole_normal(b1), pole_normal(b0)
        ),
        density=1800.0
    )

seam(back[1], channel_start[0])
seam(back[19], channel_start[18])

assert triangle_total() == 1016

# Clockwise when viewed from +Z, giving inward-facing socket walls.
socket_mouth = [
    back[19], mouth_left,
    back[0], mouth_right, back[1]
] + list(reversed(
    [channel_start[18]] +
    channel_start[19:] +
    [channel_start[0]]
))

assert len(socket_mouth) == 18

socket_angles = [
    -85.0, -43.0, 0.0, 43.0, 85.0,
    101.0, 110.0, 119.0, 130.0,
    144.0, 161.0, 180.0,
    199.0, 216.0, 230.0,
    241.0, 250.0, 259.0
]

socket_throat = []
socket_floor = []
socket_top_normals = []
socket_normals = []

for idx, degrees in zip(socket_mouth, socket_angles):
    a = math.radians(degrees)
    x = SOCKET_RADIUS * math.sin(a)
    y = SOCKET_Y + SOCKET_RADIUS * math.cos(a)

    socket_throat.append(vertex((
        x, y, SHANK_Z + TANG_RADIUS
    )))

    socket_floor.append(vertex((x, y, 0.00740)))

    mx, my, mz = vertices[idx]

    n = unit((-x, SOCKET_Y - y, 0.0))
    socket_normals.append(n)

    mouth_n = unit((-mx, SOCKET_Y - my, 0.0))

    socket_top_normals.append(
        unit(mouth_n * 0.71 + n * 0.29)
    )

bridge(
    socket_mouth, socket_throat, BED,
    socket_top_normals, socket_normals,
    0
)

bridge(
    socket_throat, socket_floor, BED,
    socket_normals, socket_normals,
    0
)

mark_ring(socket_mouth)
close_ring(socket_floor, BED)

assert triangle_total() == 1104

# Normal directions for the outside, the slot bevels and the
# semicircular recessed shank bed are treated independently.

def channel_normal(row, index, region):
    ring = channel_rows[row]
    x, y, z = vertices[ring[index]]

    if region == 'OUTER':
        n = unit((x, 0.0, z))

    elif region == 'LEFT_BEVEL':
        n = unit((0.78, 0.0, -0.62))

    elif region == 'RIGHT_BEVEL':
        n = unit((-0.78, 0.0, -0.62))

    elif region == 'LEFT_WALL':
        n = Vector((1.0, 0.0, 0.0))

    elif region == 'RIGHT_WALL':
        n = Vector((-1.0, 0.0, 0.0))

    else:
        n = unit((-x, 0.0, SHANK_Z - z))

    if row == 2:
        n = unit(n + Vector((0.0, -0.22, 0.0)))

    elif row == 3:
        n = unit(n + Vector((0.0, -1.06, 0.0)))

    return n


for row in range(1, len(channel_rows)):
    a = channel_rows[row - 1]
    b = channel_rows[row]

    for i in range(30):
        j = (i + 1) % 30

        if i < 18:
            material = GLASS
            region = 'OUTER'

        elif i == 18:
            material = CUT
            region = 'LEFT_BEVEL'

        elif i == 19:
            material = BED
            region = 'LEFT_WALL'

        elif 20 <= i <= 27:
            material = BED
            region = 'BED'

        elif i == 28:
            material = BED
            region = 'RIGHT_WALL'

        else:
            material = CUT
            region = 'RIGHT_BEVEL'

        normals = (
            channel_normal(row - 1, i, region),
            channel_normal(row - 1, j, region),
            channel_normal(row, j, region),
            channel_normal(row, i, region)
        )

        density = DENSITY[material]

        if material == GLASS:
            density = 2050.0

        face(
            (a[i], a[j], b[j], b[i]),
            material,
            normals,
            density=density
        )

    for i in (0, 18, 19, 29):
        seam(a[i], b[i])

mark_ring(channel_start)

# The end face is a planar, open-slotted cut through the laminate.
close_ring(channel_rows[-1], CUT)

shaft_triangle_count = triangle_total()
assert shaft_triangle_count == 1312


# ---------------------------------------------------------------------
# Main tarred serving and heel whipping
# ---------------------------------------------------------------------

BIND_SIDES = 20

main_profiles = [
    (MAIN_REAR, 0.01463),
    (-1.85525, 0.01578),
    (-1.85930, 0.01691),
    (-1.96180, 0.01703),
    (-1.96610, 0.01594),
    (MAIN_FRONT, 0.01461)
]

heel_profiles = [
    (HEEL_REAR, 0.01470),
    (-1.80970, 0.01576),
    (-1.81320, 0.01669),
    (-1.83800, 0.01683),
    (-1.84180, 0.01586),
    (HEEL_FRONT, 0.01472)
]


def dressed_binding_xz(i, radius, relieved):
    a = TAU * i / BIND_SIDES

    x = radius * math.sin(a)
    z = -radius * math.cos(a)

    if not relieved:
        return x, z

    # Compressed underside over the wire and both channel shoulders.
    # These broad changes describe the mounting section only.
    # All individual turns and wear remain in the material.
    low = {
        0:  (0.00000, -0.01289),
        1:  (0.00604, -0.01318),
        2:  (0.00861, -0.01176),
        18: (-0.00861, -0.01176),
        19: (-0.00604, -0.01318)
    }

    high = {
        0:  (0.00000, -0.01555),
        1:  (0.00608, -0.01509),
        2:  (0.01012, -0.01356),
        18: (-0.01012, -0.01356),
        19: (-0.00608, -0.01509)
    }

    if i in low:
        t = max(0.0, min(1.0, (radius - 0.01461) / 0.00242))

        x0, z0 = low[i]
        x1, z1 = high[i]

        x = x0 + (x1 - x0) * t
        z = z0 + (z1 - z0) * t

    return x, z


def make_serving(profile, relieved):
    rows = []

    for y, radius in profile:
        ring = []

        for i in range(BIND_SIDES):
            x, z = dressed_binding_xz(i, radius, relieved and y < SOCKET_Y)
            ring.append(vertex((x, y, z)))

        rows.append(ring)

    normals = [
        ring_normals(rows, k)
        for k in range(len(rows))
    ]

    close_ring(rows[0], BINDING, reverse=True, density=950.0)

    for k in range(1, len(rows)):
        bridge(
            rows[k - 1], rows[k],
            BINDING,
            normals[k - 1], normals[k],
            0
        )

    close_ring(rows[-1], BINDING, density=950.0)

    return rows


main_serving = make_serving(main_profiles, True)
heel_serving = make_serving(heel_profiles, False)

binding_triangle_count = triangle_total() - shaft_triangle_count
assert binding_triangle_count == 472


# ---------------------------------------------------------------------
# Short twine end tucked under the main serving
# ---------------------------------------------------------------------

TUCK_SIDES = 6

# fully under the serving: proud of it, the end read as a gash
tuck_path_data = [
    (0.078, -1.9420, 0.01380, 0.00087),
    (0.246, -1.9451, 0.01380, 0.00102),
    (0.444, -1.9487, 0.01380, 0.00103),
    (0.674, -1.9532, 0.01380, 0.00099),
    (0.887, -1.9575, 0.01380, 0.00084)
]

tuck_centres = [
    Vector((
        radius * math.cos(angle),
        y,
        radius * math.sin(angle)
    ))
    for angle, y, radius, cord_radius in tuck_path_data
]

tuck_rings = []
tuck_normals = []

for k, (angle, y, radius, cord_radius) in enumerate(tuck_path_data):
    centre = tuck_centres[k]

    if k == 0:
        tangent = unit(tuck_centres[1] - centre)

    elif k == len(tuck_centres) - 1:
        tangent = unit(centre - tuck_centres[k - 1])

    else:
        tangent = unit(
            unit(centre - tuck_centres[k - 1]) +
            unit(tuck_centres[k + 1] - centre)
        )

    radial = Vector((math.cos(angle), 0.0, math.sin(angle)))

    u = unit(radial - tangent * radial.dot(tangent))
    v = unit(tangent.cross(u))

    ring = []
    normals = []

    for i in range(TUCK_SIDES):
        a = TAU * i / TUCK_SIDES + 0.12

        n = unit(u * math.cos(a) + v * math.sin(a))

        ring.append(vertex(centre + n * cord_radius))
        normals.append(n)

    tuck_rings.append(ring)
    tuck_normals.append(normals)

close_ring(tuck_rings[0], TUCK, reverse=True, density=900.0)

for k in range(1, len(tuck_rings)):
    bridge(
        tuck_rings[k - 1], tuck_rings[k],
        TUCK,
        tuck_normals[k - 1], tuck_normals[k],
        3
    )

close_ring(tuck_rings[-1], TUCK, density=900.0)

tuck_triangle_count = (
    triangle_total() -
    shaft_triangle_count -
    binding_triangle_count
)

assert tuck_triangle_count == 56


# ---------------------------------------------------------------------
# Forged stainless hook, including the returned tang
# ---------------------------------------------------------------------

HOOK_SEAM = 10

hook = []
hook_normals = []


def add_hook_ring(y, z, angle, radius, taper=0.0):
    ring = []
    normals = []

    sa = math.sin(angle)
    ca = math.cos(angle)

    tangent = Vector((0.0, -ca, -sa))
    centre = Vector((0.0, y, z))

    for i in range(HOOK_SIDES):
        a = TAU * i / HOOK_SIDES + PI / HOOK_SIDES

        c = math.cos(a)
        sn = math.sin(a)

        radial = Vector((
            c,
            -sa * sn,
            ca * sn
        ))

        ring.append(vertex(centre + radial * radius))
        normals.append(unit(radial + tangent * taper))

    hook.append(ring)
    hook_normals.append(normals)


# Blind socket engagement.
add_hook_ring(
    SOCKET_Y,
    0.00685,
    PI * 0.5,
    WIRE_RADIUS
)

# Four-step return in the exposed mounting recess.
for step in range(5):
    angle = PI * 0.5 * (1.0 - step / 4.0)

    y = (
        SOCKET_Y -
        TANG_RADIUS +
        TANG_RADIUS * math.sin(angle)
    )

    z = (
        SHANK_Z +
        TANG_RADIUS -
        TANG_RADIUS * math.cos(angle)
    )

    add_hook_ring(y, z, angle, WIRE_RADIUS)

assert len(hook) == 6

# A section at the cut end separates the covered and exposed steel
# for the subsequent texture packing stage.
add_hook_ring(
    NOSE_Y,
    SHANK_Z,
    0.0,
    WIRE_RADIUS
)

nose_hook_index = len(hook) - 1
bend_start_index = len(hook)

# Twenty-eight equal angular spans through the semicircular bend.
for step in range(BEND_STEPS + 1):
    angle = PI * step / BEND_STEPS

    y = TANGENCY_Y - BEND_RADIUS * math.sin(angle)

    z = (
        SHANK_Z -
        BEND_RADIUS * (1.0 - math.cos(angle))
    )

    add_hook_ring(y, z, angle, WIRE_RADIUS)

bend_end_index = len(hook) - 1
crown_index = bend_start_index + BEND_STEPS // 2

# Long hand-ground needle with a gentle change in taper.
grind_profile = [
    (POINT_SHOULDER_Y, WIRE_RADIUS),
    (-2.0350, 0.00304),
    (-2.0140, 0.00140),
    (POINT_TIP_Y, 0.0)
]

grind_slopes = [
    (
        (grind_profile[k][1] - grind_profile[k + 1][1]) /
        (grind_profile[k + 1][0] - grind_profile[k][0])
    )
    for k in range(3)
]

for k in range(3):
    y, radius = grind_profile[k]

    if k == 0:
        taper = grind_slopes[0] * 0.43

    else:
        taper = (grind_slopes[k - 1] + grind_slopes[k]) * 0.5

    add_hook_ring(
        y, RETURN_Z, PI, radius, taper
    )

assert len(hook) == 39

close_ring(hook[0], STEEL, reverse=True, density=1000.0)

for k in range(1, len(hook)):
    density = DENSITY[STEEL]

    if k == 1:
        density = 1550.0

    elif k == nose_hook_index:
        density = 1980.0

    elif k > bend_end_index:
        density = 3740.0

    bridge(
        hook[k - 1], hook[k],
        STEEL,
        hook_normals[k - 1], hook_normals[k],
        HOOK_SEAM,
        density=density
    )

    if bend_start_index < k <= bend_end_index:
        seam(hook[k - 1][3], hook[k][3])

mark_ring(hook[5])
mark_ring(hook[nose_hook_index])
mark_ring(hook[bend_start_index])
mark_ring(hook[crown_index])
mark_ring(hook[bend_end_index])

tip = vertex((0.0, POINT_TIP_Y, RETURN_Z))
last_ring = hook[-1]

for i in range(HOOK_SIDES):
    j = (i + 1) % HOOK_SIDES

    mid_angle = (
        TAU * (i + 0.5) / HOOK_SIDES +
        PI / HOOK_SIDES
    )

    apex_normal = unit((
        math.cos(mid_angle),
        grind_slopes[-1],
        -math.sin(mid_angle)
    ))

    face(
        (last_ring[i], last_ring[j], tip),
        STEEL,
        (
            hook_normals[-1][i],
            hook_normals[-1][j],
            apex_normal
        ),
        density=3740.0
    )

seam(last_ring[HOOK_SEAM], tip)

hook_triangle_count = (
    triangle_total() -
    shaft_triangle_count -
    binding_triangle_count -
    tuck_triangle_count
)

assert hook_triangle_count == 1090


# ---------------------------------------------------------------------
# Peened stainless retaining pin
# ---------------------------------------------------------------------

PIN_SIDES = 8


def binding_section_at(y):
    for k in range(1, len(main_profiles)):
        y0, r0 = main_profiles[k - 1]
        y1, r1 = main_profiles[k]

        if y1 <= y <= y0:
            t = (y - y0) / (y1 - y0)
            section = []

            for i in range(BIND_SIDES):
                x0, z0 = dressed_binding_xz(i, r0, True)
                x1, z1 = dressed_binding_xz(i, r1, True)

                section.append((
                    x0 + (x1 - x0) * t,
                    z0 + (z1 - z0) * t
                ))

            return section

    raise ValueError("Retaining pin outside serving")


def binding_surface_x(y, z):
    section = binding_section_at(y)
    hits = []

    for i, (x0, z0) in enumerate(section):
        x1, z1 = section[(i + 1) % BIND_SIDES]

        if abs(z1 - z0) < 1.0e-12:
            continue

        t = (z - z0) / (z1 - z0)

        if -1.0e-8 <= t <= 1.0 + 1.0e-8:
            hits.append(x0 + (x1 - x0) * t)

    assert hits
    return max(hits)


def binding_outward(side, y, z):
    h = 0.000065

    dx_dz = (
        binding_surface_x(y, z + h) -
        binding_surface_x(y, z - h)
    ) / (2.0 * h)

    dx_dy = (
        binding_surface_x(y + h, z) -
        binding_surface_x(y - h, z)
    ) / (2.0 * h)

    return unit((side, -dx_dy, -dx_dz))


def pin_ring(side, radius, lift, radial_weight):
    ring = []
    normals = []

    for i in range(PIN_SIDES):
        angle = TAU * i / PIN_SIDES + 0.19

        c = math.cos(angle)
        sn = math.sin(angle)

        y = PIN_Y + radius * c
        z = PIN_Z + radius * sn * 0.84

        x = side * (binding_surface_x(y, z) + lift - 0.0060)   # under the twine: proud of it, the ends read as stuck-on beans

        outward = binding_outward(side, y, z)
        radial = Vector((0.0, c, sn))

        tangent = unit(radial - outward * radial.dot(outward))
        n = unit(outward + tangent * radial_weight)

        ring.append(vertex((x, y, z)))
        normals.append(n)

    return ring, normals


pin_outer_left, pin_outer_left_n = pin_ring(
    -1.0, 0.00245, 0.00091, 0.31
)

pin_seat_left, pin_seat_left_n = pin_ring(
    -1.0, 0.00335, -0.00075, 2.14
)

pin_seat_right, pin_seat_right_n = pin_ring(
    1.0, 0.00335, -0.00075, 2.14
)

pin_outer_right, pin_outer_right_n = pin_ring(
    1.0, 0.00245, 0.00091, 0.31
)

bridge(
    pin_outer_left, pin_seat_left,
    STEEL,
    pin_outer_left_n, pin_seat_left_n,
    4, density=2880.0
)

stem_normals = [
    unit((
        0.0,
        math.cos(TAU * i / PIN_SIDES + 0.19),
        math.sin(TAU * i / PIN_SIDES + 0.19) / 0.84
    ))
    for i in range(PIN_SIDES)
]

bridge(
    pin_seat_left, pin_seat_right,
    STEEL,
    stem_normals, stem_normals,
    4, density=850.0
)

bridge(
    pin_seat_right, pin_outer_right,
    STEEL,
    pin_seat_right_n, pin_outer_right_n,
    4, density=2880.0
)

mark_ring(pin_seat_left)
mark_ring(pin_seat_right)

for side, ring, normals in (
    (-1.0, pin_outer_left, pin_outer_left_n),
    (1.0, pin_outer_right, pin_outer_right_n)
):
    x = side * (binding_surface_x(PIN_Y, PIN_Z) + 0.00140 - 0.0060)

    centre = vertex((x, PIN_Y, PIN_Z))
    centre_normal = binding_outward(side, PIN_Y, PIN_Z)

    for i in range(PIN_SIDES):
        j = (i + 1) % PIN_SIDES

        if side < 0.0:
            face(
                (centre, ring[j], ring[i]),
                STEEL,
                (centre_normal, normals[j], normals[i]),
                density=2880.0
            )

        else:
            face(
                (centre, ring[i], ring[j]),
                STEEL,
                (centre_normal, normals[i], normals[j]),
                density=2880.0
            )


# ---------------------------------------------------------------------
# Topology, dimensions and triangle budget
# ---------------------------------------------------------------------

triangle_count = triangle_total()

pin_triangle_count = (
    triangle_count -
    shaft_triangle_count -
    binding_triangle_count -
    tuck_triangle_count -
    hook_triangle_count
)

assert pin_triangle_count == 64
assert triangle_count == 2994
assert triangle_count <= 3000

edge_use = {}
edge_direction = {}

for f in faces:
    for i, a in enumerate(f):
        b = f[(i + 1) % len(f)]

        assert a != b

        key = (min(a, b), max(a, b))

        edge_use[key] = edge_use.get(key, 0) + 1

        edge_direction[key] = (
            edge_direction.get(key, 0) +
            (1 if a < b else -1)
        )

assert all(
    count == 2 for count in edge_use.values()
), "Open or non-manifold mesh boundary"

assert all(
    direction == 0 for direction in edge_direction.values()
), "Inconsistent surface winding"

assert seam_edges.issubset(set(edge_use.keys()))

# Closed components overlap at their physical mounting interfaces.
adjacency = {i: set() for i in range(len(vertices))}

for a, b in edge_use:
    adjacency[a].add(b)
    adjacency[b].add(a)

component_for_vertex = {}
component_count = 0
component_origins = []

for start in range(len(vertices)):
    if start in component_for_vertex:
        continue

    stack = [start]
    component_for_vertex[start] = component_count
    component_origins.append(vertices[start])

    while stack:
        a = stack.pop()

        for b in adjacency[a]:
            if b not in component_for_vertex:
                component_for_vertex[b] = component_count
                stack.append(b)

    component_count += 1

assert component_count == 6

component_volumes = [0.0] * component_count


def subtract_tuple(a, b):
    return (
        a[0] - b[0],
        a[1] - b[1],
        a[2] - b[2]
    )


def signed_tetra_volume(a, b, c):
    return (
        a[0] * (b[1] * c[2] - b[2] * c[1]) +
        a[1] * (b[2] * c[0] - b[0] * c[2]) +
        a[2] * (b[0] * c[1] - b[1] * c[0])
    ) / 6.0


for f in faces:
    component = component_for_vertex[f[0]]
    origin = component_origins[component]

    a = subtract_tuple(vertices[f[0]], origin)

    for i in range(1, len(f) - 1):
        b = subtract_tuple(vertices[f[i]], origin)
        c = subtract_tuple(vertices[f[i + 1]], origin)

        component_volumes[component] += signed_tetra_volume(a, b, c)

assert all(
    volume > 0.0 for volume in component_volumes
), "Inward-facing component"

min_y = min(p[1] for p in vertices)
max_y = max(p[1] for p in vertices)

assert math.isclose(
    min_y, -2.150,
    rel_tol=0.0, abs_tol=EPSILON
)

assert math.isclose(
    max_y, 0.250,
    rel_tol=0.0, abs_tol=EPSILON
)

assert math.isclose(
    max_y - min_y, 2.400,
    rel_tol=0.0, abs_tol=EPSILON
)

assert math.isclose(
    SHANK_Z - RETURN_Z, 0.085,
    rel_tol=0.0, abs_tol=EPSILON
)

assert math.isclose(
    SOCKET_Y - NOSE_Y, 0.120,
    rel_tol=0.0, abs_tol=EPSILON
)

assert math.isclose(
    profiles[14][0] - profiles[17][0], 0.280,
    rel_tol=0.0, abs_tol=EPSILON
)

assert math.isclose(
    profiles[18][0] - profiles[21][0], 0.300,
    rel_tol=0.0, abs_tol=EPSILON
)

assert math.isclose(
    (profiles[18][0] + profiles[21][0]) * 0.5, -0.800,
    rel_tol=0.0, abs_tol=EPSILON
)

assert SHAFT_SIDES >= 20
assert HOOK_SIDES >= 10
assert BEND_STEPS >= 20
assert BED_RADIUS > WIRE_RADIUS
assert SOCKET_RADIUS > WIRE_RADIUS
assert MAIN_REAR > SOCKET_Y + MOUTH_RADIUS
assert HEEL_FRONT > MAIN_REAR


# ---------------------------------------------------------------------
# Single finished game mesh
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("Gaff")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

assert len(mesh.polygons) == len(faces)

loop_normals = []

for poly, material_index, smooth, normals in zip(
    mesh.polygons,
    face_materials,
    face_smooth,
    face_normals
):
    poly.material_index = material_index
    poly.use_smooth = smooth

    assert poly.loop_total == len(normals)

    loop_normals.extend(normals)

for edge in mesh.edges:
    a, b = edge.vertices

    if (min(a, b), max(a, b)) in seam_edges:
        edge.use_seam = True

assert len(loop_normals) == len(mesh.loops)

mesh.normals_split_custom_set(loop_normals)

# Preserve relative texel-density requirements without unwrapping.
# Actual island scaling and occupancy belong to the downstream packer.
density_attribute = mesh.attributes.new(
    name="target_texels_per_metre",
    type='FLOAT',
    domain='FACE'
)

density_attribute.data.foreach_set("value", face_density)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangle_count
assert len(mesh.loop_triangles) <= 3000
assert len(mesh.uv_layers) == 0

for material in materials:
    assert sum(
        1 for n in material.node_tree.nodes
        if n.bl_idname == "ShaderNodeBsdfPrincipled"
    ) == 1

gaff = bpy.data.objects.new("Gaff", mesh)
bpy.context.scene.collection.objects.link(gaff)

gaff.location = (0.0, 0.0, 0.0)
gaff.rotation_euler = (0.0, 0.0, 0.0)
gaff.scale = (1.0, 1.0, 1.0)

gaff["bake_resolution"] = 1024
gaff["minimum_atlas_occupancy"] = 0.60
gaff["texture_set_count"] = 1
gaff["texture_set"] = "Gaff"

gaff["texel_density_attribute"] = "target_texels_per_metre"
gaff["texel_density_pole"] = DENSITY[GLASS]
gaff["texel_density_grips"] = DENSITY[GRIP]
gaff["texel_density_binding"] = DENSITY[BINDING]
gaff["texel_density_hook"] = DENSITY[STEEL]
gaff["texel_density_point"] = 3740.0

gaff["triangle_count"] = len(mesh.loop_triangles)
gaff["length_metres"] = 2.400
gaff["shaft_diameter_metres"] = 0.030
gaff["wire_diameter_metres"] = 0.009
gaff["hook_throat_metres"] = 0.085
gaff["groove_length_metres"] = 0.120
gaff["rear_grip_length_metres"] = 0.280
gaff["forward_grip_length_metres"] = 0.300
gaff["binding_pitch_metres"] = 0.002
gaff["shaft_sides"] = SHAFT_SIDES
gaff["hook_sides"] = HOOK_SIDES
gaff["hook_bend_steps"] = BEND_STEPS
gaff["origin_description"] = "After-hand grip centre"
