import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(42871)

# Atlantic commercial fishing gear
# Hand-thrown giant-tuna harpoon with a detachable bronze lily.
# All construction dimensions below are in millimetres.
# Mesh coordinates, shader coordinates and object transforms are in metres.
# The throwing axis is -Y. The after-hand centre is the world origin.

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
ATLAS_RESOLUTION = 1024

X_AXIS = Vector((1.0, 0.0, 0.0))
Y_AXIS = Vector((0.0, 1.0, 0.0))
Z_AXIS = Vector((0.0, 0.0, 1.0))


# ---------------------------------------------------------------------
# Scalar, colour and vector field tools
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

        # Rest coordinates keep the finish attached to the moving dart.
        position = self.node("ShaderNodeAttribute", 0)
        position.attribute_type = 'GEOMETRY'
        position.attribute_name = "rest_position_m"
        self.position = position.outputs["Vector"]

        self.x, self.y, self.z = self.separate(self.position)

    def node(self, kind, column):
        n = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        n.location = (column * 215 - 3200, 1400 - row * 210)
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
        d = Vector(direction).normalized()
        p = self.vop('SUBTRACT', self.position, centre)
        along = self.vop('DOT_PRODUCT', p, tuple(d))

        axis = self.vec(along * d.x, along * d.y, along * d.z)
        perpendicular = self.vop('SUBTRACT', p, axis)

        radius = self.vop(
            'DISTANCE', perpendicular, (0.0, 0.0, 0.0)
        )

        end = abs(along).smooth(
            length * 0.22, length * 0.50, 1.0, 0.0
        )
        cross = radius.smooth(width * 0.13, width, 1.0, 0.0)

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
            abs(u - v * slope).smooth(width * 0.08, width, 1.0, 0.0) *
            abs(v).smooth(length * 0.23, length * 0.50, 1.0, 0.0)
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
# Weathered ivory glass-fibre pole
# ---------------------------------------------------------------------

def make_fibreglass():
    s = Surface(
        "Weathered ivory fibreglass",
        (0.520, 0.466, 0.325), 0.0, 0.65
    )

    oxidation = s.noise(
        (23.0, 2.6, 27.0), 1.6, 0.44, 0.14,
        (0.183, -0.27, 0.091)
    )
    exposure = s.noise(
        (14.0, 3.7, 18.0), 1.3, 0.43, 0.12,
        (-0.32, 0.17, 0.261)
    )
    weather = s.noise(
        (54.0, 12.0, 49.0), 1.35, 0.43, 0.17,
        (0.27, -0.086, -0.15)
    )
    dirt = s.noise(
        (109.0, 48.0, 98.0), 1.1, 0.40, 0.12,
        (-0.083, 0.176, 0.219)
    )
    resin = s.noise(
        (154.0, 82.0, 147.0), 0.75, 0.38, 0.08,
        (0.024, 0.179, -0.026)
    )

    drift_x = s.noise(
        (17.0, 3.4, 19.0), 0.7, 0.35, 0.04,
        (0.31, -0.24, 0.087)
    )
    drift_z = s.noise(
        (21.0, 4.4, 18.0), 0.7, 0.35, 0.05,
        (-0.13, 0.216, 0.042)
    )

    fibre_position = s.vec(
        s.x + (drift_x - 0.5) * 0.0013,
        s.y,
        s.z + (drift_z - 0.5) * 0.0015
    )

    rovings = s.noise(
        (246.0, 4.2, 257.0), 0.65, 0.35, 0.025,
        (0.042, -0.051, 0.013), fibre_position
    )
    filaments = s.noise(
        (455.0, 7.5, 427.0), 0.40, 0.32, 0.016,
        (-0.031, 0.037, 0.083), fibre_position
    )
    bundles = s.noise(
        (105.0, 6.5, 111.0), 0.70, 0.37, 0.045,
        (-0.056, 0.16, 0.132), fibre_position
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

    base = s.mix(
        oxidation.smooth(0.31, 0.71, 0.06, 0.72),
        ivory, yellowed
    )

    chalk = (
        exposure.smooth(0.40, 0.69) *
        weather.smooth(0.28, 0.70, 0.14, 0.65)
    )

    base = s.mix(chalk, base, (0.724, 0.697, 0.600))

    groups = bundles.smooth(0.27, 0.71, 0.29, 0.93)

    bright_fibres = (
        rovings.smooth(0.45, 0.69) * groups *
        weather.smooth(0.21, 0.72, 0.28, 0.71)
    )

    base = s.mix(bright_fibres, base, (0.772, 0.752, 0.641))

    dark_fibres = (
        rovings.smooth(0.28, 0.48, 0.38, 0.0) *
        bundles.smooth(0.24, 0.68, 0.39, 1.0)
    )

    base = s.mix(dark_fibres, base, (0.198, 0.173, 0.113))

    fine_glass = filaments.smooth(0.40, 0.68) * groups * 0.23
    base = s.mix(fine_glass, base, (0.818, 0.799, 0.701))

    rail_contact = s.patches([
        ((0.0105, 0.410, -0.0100), (0.014, 0.148, 0.012)),
        ((0.0048, 0.184, -0.0138), (0.011, 0.056, 0.008)),
        ((-0.0114, 0.590, -0.0090), (0.010, 0.079, 0.009)),
        ((0.0136, -0.491, -0.0044), (0.011, 0.088, 0.015)),
        ((-0.0040, -0.165, 0.0138), (0.012, 0.032, 0.008)),
        ((-0.0139, 0.279, 0.0030), (0.009, 0.065, 0.011)),
        ((-0.0138, -0.515, 0.0035), (0.009, 0.081, 0.013))
    ])

    rail = rail_contact * weather.smooth(0.23, 0.70, 0.55, 1.0)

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
    base = s.mix(transfer, base, (0.066, 0.073, 0.069))

    scrape = s.strokes([
        ((0.0107, 0.435, -0.0104), (0.038, 1.0, 0.034), 0.122, 0.0019),
        ((0.0042, 0.212, -0.0143), (-0.071, 1.0, -0.020), 0.064, 0.0017),
        ((-0.0129, 0.561, -0.0074), (0.031, 1.0, -0.055), 0.083, 0.0020),
        ((0.0146, -0.483, 0.0027), (-0.008, 1.0, 0.083), 0.054, 0.0018),
        ((-0.0081, -0.167, 0.0125), (0.103, 1.0, 0.065), 0.042, 0.0016),
        ((-0.0040, 0.374, 0.0144), (-0.071, 1.0, -0.017), 0.091, 0.0017),
        ((0.0129, -0.548, 0.0075), (0.057, 1.0, -0.097), 0.033, 0.0020),
        ((-0.0146, 0.318, 0.0029), (0.012, 1.0, 0.071), 0.079, 0.0016),
        ((0.0069, 0.524, -0.0131), (-0.13, 1.0, -0.069), 0.037, 0.0019),
        ((0.0128, 0.250, 0.0076), (-0.026, 1.0, 0.043), 0.118, 0.0017),
        ((-0.0104, -0.579, -0.0106), (0.049, 1.0, -0.047), 0.073, 0.0018)
    ])

    scrape = scrape * resin.smooth(0.22, 0.70, 0.61, 1.0)
    base = s.mix(scrape * 0.91, base, (0.761, 0.752, 0.668))

    rub_lines = s.strokes([
        ((0.0139, -0.505, -0.0052), (0.015, 1.0, 0.042), 0.093, 0.0022),
        ((-0.0134, 0.505, -0.0067), (0.018, 1.0, -0.035), 0.106, 0.0018),
        ((0.0076, 0.353, -0.0128), (-0.057, 1.0, -0.032), 0.141, 0.0021),
        ((-0.0145, 0.276, 0.0034), (-0.014, 1.0, -0.061), 0.052, 0.0019)
    ])

    base = s.mix(
        rub_lines * weather.smooth(0.24, 0.71, 0.41, 0.87),
        base, (0.105, 0.113, 0.107)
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

    damage = damage * resin.smooth(0.26, 0.65, 0.42, 1.0)

    laminate = s.mix(
        rovings.smooth(0.26, 0.70),
        (0.131, 0.109, 0.057),
        (0.478, 0.412, 0.268)
    )
    base = s.mix(damage, base, laminate)

    edge = s.edge_distance((
        0.661, 0.130, -0.130, -0.200, -0.440,
        -0.605, -0.550, 0.620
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

    line_contact = (
        s.z.smooth(-0.0148, -0.0100, 1.0, 0.0) *
        abs(s.x).smooth(0.0005, 0.0065, 1.0, 0.0)
    )
    grime = grime.maximum(line_contact * dirt * 0.57)
    base = s.mix(grime, base, (0.050, 0.044, 0.029))

    salt = (
        immediate *
        resin.smooth(0.41, 0.70, 0.0, 0.74) *
        weather.smooth(0.24, 0.65, 0.34, 1.0)
    )
    salt = salt.maximum(damage * dirt.smooth(0.43, 0.70, 0.0, 0.48))
    base = s.mix(salt, base, (0.695, 0.683, 0.611))

    ferrule_stain = (
        abs(s.y + 0.605).smooth(0.001, 0.024, 1.0, 0.0) *
        weather.smooth(0.33, 0.70, 0.09, 0.61)
    )
    base = s.mix(ferrule_stain, base, (0.151, 0.089, 0.033))

    rough = weather.smooth(0.25, 0.75, 0.55, 0.71)
    rough = rough + chalk * 0.09 + rail * 0.14
    rough = rough + damage * 0.12 - grime * 0.12
    rough = rough - transfer * 0.10 + salt * 0.14

    height = (
        rovings * 0.29 + filaments * 0.13 +
        bundles * 0.11 + resin * 0.12 + weather * 0.09
    )

    height = height + rail * (rovings - 0.5) * 0.37
    height = height - scrape * 0.68 - damage * 0.92
    height = height - rub_lines * 0.24 + salt * 0.35

    return s.finish(
        base, rough, height=height,
        strength=0.58, distance=0.00045
    )


def make_cut_glass():
    s = Surface(
        "Cut and sealed laminate",
        (0.276, 0.229, 0.145), 0.0, 0.56
    )

    bundles = s.noise(
        (224.0, 49.0, 240.0), 0.75, 0.38, 0.07,
        (0.074, -0.027, 0.013)
    )
    glass = s.noise(
        (486.0, 113.0, 461.0), 0.65, 0.37, 0.06,
        (-0.017, 0.042, 0.091)
    )
    weather = s.noise(
        (76.0, 55.0, 83.0), 1.15, 0.43, 0.13,
        (0.105, 0.162, -0.072)
    )

    base = s.mix(
        weather.smooth(0.20, 0.80),
        (0.215, 0.180, 0.118), (0.345, 0.300, 0.208)
    )
    base = s.mix(
        glass.smooth(0.37, 0.68, 0.0, 0.10),
        base, (0.638, 0.588, 0.435)
    )

    radius = s.op('SQRT', s.x * s.x + s.z * s.z)
    worn = radius.smooth(0.0114, 0.0148) * weather * 0.42
    base = s.mix(worn, base, (0.581, 0.546, 0.424))

    return s.finish(
        base, weather.smooth(0.25, 0.72, 0.40, 0.60),
        height=bundles * 0.12 + glass * 0.14 + weather * 0.10,
        strength=0.52, distance=0.00031
    )


# ---------------------------------------------------------------------
# Overlapped black fishing cord with worn palm contact
# ---------------------------------------------------------------------

def make_grip():
    s = Surface(
        "Worn wound black cord",
        (0.023, 0.026, 0.025), 0.0, 0.62
    )

    wear = s.noise(
        (26.0, 11.0, 31.0), 1.35, 0.43, 0.12,
        (-0.37, 0.15, 0.235)
    )
    slow = s.noise(
        (12.0, 6.3, 13.0), 0.75, 0.36, 0.035,
        (0.51, -0.24, 0.19)
    )
    variation = s.noise(
        (14.0, 33.0, 16.0), 0.60, 0.34, 0.025,
        (0.177, -0.09, 0.043)
    )
    yarn = s.noise(
        (316.0, 152.0, 303.0), 0.65, 0.37, 0.06,
        (-0.13, 0.27, 0.072)
    )
    dirt = s.noise(
        (92.0, 51.0, 87.0), 1.15, 0.42, 0.13,
        (0.14, 0.059, -0.133)
    )
    torn = s.noise(
        (244.0, 53.0, 228.0), 0.75, 0.37, 0.085,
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
        (10.0, 79.0, 12.0), 0.60, 0.37, 0.025,
        (-0.08, 0.057, 0.19)
    )

    angle = s.angle()

    twist = s.op(
        'SINE',
        phase * (TAU * 2.0) + angle * 9.0 + (yarn - 0.5) * 1.1
    ).smooth(-0.92, 0.91)

    fine = s.noise(
        (149.0, 351.0, 143.0), 0.55, 0.35, 0.06,
        (-0.053, -0.14, 0.08)
    )

    fibres = yarn * 0.55 + fine * 0.31 + twist * 0.14

    rear = 0.130 - abs(s.y)
    forward = 0.120 - abs(s.y + 0.320)

    edge_signed = rear.maximum(forward)
    slant = s.op('SINE', angle + s.y * 8.7)

    edge_signed = (
        edge_signed + slant * 0.00135 +
        (torn - 0.5) * 0.0041 + (slow - 0.5) * 0.0022
    )

    edge = abs(edge_signed)
    cord_mask = edge_signed.smooth(-0.0022, 0.0015)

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
        (0.034, 0.038, 0.039),
        (0.111, 0.116, 0.109)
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

    fray = end_wear * torn.smooth(0.28, 0.68, 0.13, 1.0) * damaged_end

    yarn_ends = s.mix(
        fibres.smooth(0.27, 0.69),
        (0.054, 0.050, 0.041),
        (0.295, 0.259, 0.194)
    )
    base = s.mix(fray, base, yarn_ends)

    lifted = (
        edge.smooth(0.0003, 0.0089, 1.0, 0.0) *
        torn.smooth(0.36, 0.68) * damaged_end
    )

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

    exposed_pole = s.mix(
        torn.smooth(0.28, 0.71),
        (0.124, 0.106, 0.063), (0.380, 0.333, 0.211)
    )
    base = s.mix(cord_mask, exposed_pole, base)

    rough = yarn.smooth(0.25, 0.74, 0.62, 0.79)
    rough = rough - pressure * 0.25 - flattened * 0.24
    rough = rough + valley * 0.105 + fray * 0.13
    rough = rough - glue * 0.20 + salt * 0.09
    rough = s.lerp(cord_mask, 0.68, rough)

    height = crown * 0.93 + overlap * 0.15 - valley * 0.13
    height = height * (1.0 - pressure * 0.14 - flattened * 0.36)
    height = height + (fibres - 0.5) * (0.23 - pressure * 0.11)
    height = height + fray * 0.43 + lifted * 0.64
    height = height + loose * 0.47 + salt * 0.14 + glue * 0.13

    return s.finish(
        base, rough, height=height * cord_mask,
        strength=0.36, distance=0.00124
    )


# ---------------------------------------------------------------------
# Rolled black rubber butt
# ---------------------------------------------------------------------

def make_rubber():
    s = Surface(
        "Scuffed black rubber",
        (0.017, 0.020, 0.019), 0.0, 0.61
    )

    rubber = s.noise((217.0, 186.0, 204.0), 0.80, 0.39, 0.08)
    wear = s.noise(
        (49.0, 33.0, 53.0), 1.3, 0.42, 0.16,
        (0.14, -0.11, 0.28)
    )
    abrasion = s.noise(
        (141.0, 79.0, 139.0), 0.85, 0.40, 0.10,
        (-0.08, 0.045, 0.19)
    )

    base = s.mix(
        rubber.smooth(0.28, 0.72),
        (0.0045, 0.0057, 0.0060),
        (0.026, 0.029, 0.028)
    )

    radius = s.op('SQRT', s.x * s.x + s.z * s.z)
    end = s.y.smooth(0.685, 0.699)
    end_rim = end * radius.smooth(0.007, 0.0165, 0.15, 1.0)
    lip = abs(s.y - 0.666).smooth(0.0003, 0.0050, 1.0, 0.0)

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
        ((0.0091, 0.6993, -0.0081), (0.56, -0.04, 0.83), 0.016, 0.0017),
        ((-0.0128, 0.6988, 0.0068), (0.35, 0.13, 0.91), 0.013, 0.0016),
        ((0.0172, 0.6860, -0.0052), (-0.09, 0.96, -0.25), 0.021, 0.0018),
        ((-0.0120, 0.6650, -0.0141), (0.64, 0.59, -0.53), 0.009, 0.0015),
        ((0.0032, 0.6999, 0.0067), (0.83, 0.0, -0.36), 0.012, 0.0016),
        ((-0.0174, 0.6921, -0.0048), (-0.08, 0.92, 0.27), 0.010, 0.0017)
    ])

    scuffs = scuffs * abrasion.smooth(0.20, 0.70, 0.51, 1.0)
    base = s.mix(scuffs * 0.89, base, (0.194, 0.184, 0.158))

    staining = (
        abrasion.smooth(0.45, 0.72) *
        wear.smooth(0.32, 0.68, 0.04, 0.36)
    )
    base = s.mix(staining, base, (0.106, 0.100, 0.081))

    recess = abs(s.y - 0.669).smooth(0.0003, 0.0037, 1.0, 0.0)
    seat = s.y.smooth(0.661, 0.665, 1.0, 0.0)
    salt = seat.maximum(recess * 0.81) * rubber.smooth(0.43, 0.69, 0, 0.55)

    base = s.mix(salt, base, (0.363, 0.348, 0.296))

    rough = rubber.smooth(0.25, 0.72, 0.49, 0.66)
    rough = rough + worn * 0.15 - scuffs * 0.11 + salt * 0.16

    height = rubber * 0.26 - scuffs * 0.65 + salt * 0.26 - staining * 0.11

    return s.finish(
        base, rough, height=height,
        strength=0.43, distance=0.00036
    )


# ---------------------------------------------------------------------
# Hot-dip galvanised ferrule and flush fasteners
# ---------------------------------------------------------------------

def make_galvanised(rivet=False):
    s = Surface(
        "Peened galvanised rivets" if rivet else "Turned galvanised ferrule",
        (0.335, 0.358, 0.361), 0.95, 0.47
    )

    zinc = s.noise(
        (121.0, 103.0, 129.0), 1.8, 0.46, 0.21,
        (0.027, 0.116, -0.193)
    )
    bloom = s.noise(
        (45.0, 32.0, 49.0), 1.25, 0.43, 0.13,
        (-0.081, 0.230, 0.107)
    )
    grain = s.noise(
        (394.0, 326.0, 411.0), 0.8, 0.39, 0.08,
        (0.131, -0.052, 0.037)
    )
    oxide = s.noise(
        (208.0, 153.0, 194.0), 1.1, 0.45, 0.17,
        (-0.013, -0.073, 0.245)
    )

    p = s.vop(
        'MULTIPLY', s.position, (252.0, 237.0, 269.0)
    )
    cells = s.node("ShaderNodeTexVoronoi", s.depth(p))
    cells.voronoi_dimensions = '3D'
    cells.feature = 'F1'
    cells.distance = 'EUCLIDEAN'
    s.connect(p, cells.inputs["Vector"])
    cells.inputs["Scale"].default_value = 1.0
    cells.inputs["Randomness"].default_value = 0.94

    facets = s.separate(cells.outputs["Color"])[0]

    base = s.mix(
        zinc.smooth(0.25, 0.76),
        (0.199, 0.220, 0.231),
        (0.432, 0.460, 0.463)
    )

    spangle = s.mix(
        facets,
        (0.245, 0.259, 0.265),
        (0.477, 0.495, 0.484)
    )

    base = s.mix(bloom * 0.41, base, spangle)

    turning = s.noise(
        (46.0, 1180.0, 46.0), 0.45, 0.35, 0.03,
        (-0.04, 0.024, 0.037)
    )

    scratches = s.strokes([
        ((0.0169, -0.636, 0.0031), (-0.035, 1.0, 0.075), 0.036, 0.00076),
        ((-0.0151, -0.626, 0.0081), (0.112, 1.0, 0.223), 0.019, 0.00083),
        ((0.0046, -0.646, 0.0165), (-0.21, 1.0, 0.046), 0.021, 0.00063),
        ((-0.0081, -0.667, 0.0121), (0.26, 1.0, -0.40), 0.013, 0.00080),
        ((0.0093, -0.633, -0.0142), (-0.10, 1.0, -0.069), 0.028, 0.00068)
    ])

    edge = s.edge_distance((-0.605, -0.657, -0.685, -0.695))
    rim = edge.smooth(0.00015, 0.0038, 1.0, 0.0)

    pin_dist = None
    for yy in (-0.619, -0.645):
        for xx in (-0.01735, 0.01735):
            d = s.distance((xx, yy, 0.0))
            pin_dist = d if pin_dist is None else pin_dist.minimum(d)

    pin_seat = abs(pin_dist - 0.0032).smooth(
        0.0001, 0.00128, 1.0, 0.0
    )

    bright = (
        rim * grain.smooth(0.25, 0.69, 0.13, 0.74)
    ).maximum(scratches * 0.85)

    if rivet:
        bright = bright.maximum(
            grain.smooth(0.25, 0.70, 0.27, 0.77)
        )

    base = s.mix(bright, base, (0.539, 0.557, 0.558))

    welding = abs(s.y + 0.695).smooth(0.001, 0.015, 1.0, 0.0)
    tea_zone = welding.maximum(pin_seat).maximum(rim * 0.32)

    tea = (
        tea_zone *
        oxide.smooth(0.34, 0.69, 0.14, 0.90) *
        bloom.smooth(0.21, 0.71, 0.44, 1.0)
    )

    tea_color = s.mix(
        oxide.smooth(0.30, 0.68),
        (0.067, 0.036, 0.013),
        (0.284, 0.136, 0.039)
    )
    base = s.mix(tea, base, tea_color)

    white_rust = (
        (rim * 0.56).maximum(pin_seat * 0.71).maximum(bloom * 0.32) *
        grain.smooth(0.48, 0.69) *
        zinc.smooth(0.25, 0.72)
    )

    base = s.mix(white_rust, base, (0.664, 0.674, 0.618))

    rough = zinc.smooth(0.26, 0.72, 0.37, 0.54)
    rough = rough - bright * 0.15 + tea * 0.26 + white_rust * 0.19

    metallic = (0.98 - tea * 0.73) * (1.0 - white_rust * 0.90)

    height = (
        grain * 0.18 + facets * 0.075 +
        turning * 0.11 - scratches * 0.52 +
        tea * 0.32 + white_rust * 0.42
    )

    return s.finish(
        base, rough, metallic, height,
        strength=0.46, distance=0.00024
    )


# ---------------------------------------------------------------------
# Longitudinally brushed steel and ground detachable-dart seat
# ---------------------------------------------------------------------

def make_shank():
    s = Surface(
        "Salt-worn satin stainless shank",
        (0.362, 0.389, 0.399), 1.0, 0.36
    )

    satin = s.noise(
        (97.0, 19.0, 101.0), 1.1, 0.40, 0.09,
        (0.025, -0.019, 0.074)
    )
    brush = s.noise(
        (618.0, 16.0, 593.0), 0.60, 0.36, 0.033,
        (0.093, 0.054, -0.071)
    )
    oxide = s.noise(
        (143.0, 69.0, 137.0), 1.1, 0.41, 0.14,
        (0.148, -0.094, 0.186)
    )
    crust = s.noise(
        (477.0, 319.0, 454.0), 0.70, 0.38, 0.085,
        (0.083, -0.038, 0.057)
    )
    wear = s.noise(
        (87.0, 23.0, 91.0), 1.0, 0.42, 0.10,
        (-0.072, 0.042, 0.139)
    )

    steel = s.mix(
        satin.smooth(0.26, 0.73),
        (0.212, 0.237, 0.250),
        (0.388, 0.416, 0.429)
    )

    steel = s.mix(
        brush.smooth(0.28, 0.71, 0.03, 0.38),
        steel, (0.512, 0.533, 0.541)
    )

    scratch_a = s.vec(
        s.x + s.y * 0.027, s.y, s.z - s.y * 0.016
    )
    scratch_b = s.vec(
        s.x - s.y * 0.041, s.y, s.z + s.y * 0.022
    )
    scratch_c = s.vec(
        s.x + s.y * 0.012, s.y, s.z + s.y * 0.067
    )

    groove_a = s.noise(
        (623.0, 21.0, 552.0), 0.50, 0.35, 0.025,
        (0.023, -0.041, 0.061), scratch_a
    )
    groove_b = s.noise(
        (479.0, 29.0, 581.0), 0.55, 0.36, 0.032,
        (-0.067, 0.113, 0.078), scratch_b
    )
    groove_c = s.noise(
        (551.0, 51.0, 446.0), 0.45, 0.34, 0.035,
        (0.144, -0.026, -0.084), scratch_c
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

    steel = s.mix(crossing * 0.58, steel, (0.166, 0.185, 0.197))
    steel = s.mix(shoulder * 0.62, steel, (0.622, 0.643, 0.650))

    individual = s.strokes([
        ((0.0055, -0.759, 0.0020), (-0.012, 1.0, 0.029), 0.071, 0.00068),
        ((-0.0046, -0.886, -0.0036), (0.026, 1.0, -0.032), 0.047, 0.00062),
        ((0.0027, -0.948, 0.0052), (0.063, 1.0, -0.031), 0.044, 0.00072),
        ((0.0059, -1.009, -0.0004), (0.003, 1.0, 0.027), 0.064, 0.00059),
        ((-0.0035, -1.073, 0.0047), (0.042, 1.0, 0.032), 0.039, 0.00062),
        ((0.0043, -0.818, -0.0040), (0.032, 1.0, 0.036), 0.051, 0.00061)
    ])

    individual = individual * wear.smooth(0.22, 0.70, 0.54, 1.0)
    steel = s.mix(individual * 0.73, steel, (0.634, 0.650, 0.658))

    root = abs(s.y + 0.697).smooth(0.001, 0.047, 1.0, 0.0)

    tea = (
        root * oxide.smooth(0.27, 0.68, 0.15, 0.88) *
        satin.smooth(0.20, 0.71, 0.66, 1.0)
    )

    tea_color = s.mix(
        oxide.smooth(0.30, 0.71),
        (0.093, 0.048, 0.018), (0.271, 0.153, 0.061)
    )
    steel = s.mix(tea, steel, tea_color)

    salt_zone = s.patches([
        ((0.0021, -0.718, 0.0054), (0.006, 0.015, 0.009)),
        ((-0.0025, -0.838, -0.0050), (0.006, 0.012, 0.009)),
        ((0.0031, -0.983, 0.0041), (0.006, 0.017, 0.006)),
        ((-0.0022, -1.026, -0.0051), (0.006, 0.012, 0.006)),
        ((0.0037, -0.763, -0.0046), (0.005, 0.009, 0.005))
    ]).maximum(root * 0.82)

    salt = (
        salt_zone * crust.smooth(0.39, 0.67) *
        oxide.smooth(0.23, 0.66, 0.39, 0.94)
    )

    steel = s.mix(salt, steel, (0.705, 0.706, 0.654))

    ground = s.y.smooth(-1.108, -1.097, 1.0, 0.0)

    file_pos = s.vec(
        s.x, s.y + s.x * 0.35 - s.z * 0.21, s.z
    )
    file_mark = s.noise(
        (72.0, 845.0, 70.0), 0.41, 0.34, 0.024,
        (0.031, -0.071, 0.014), file_pos
    )

    cuts = file_mark.smooth(0.49, 0.68) * wear.smooth(0.25, 0.73, 0.35, 1.0)
    bright = s.mix(
        brush.smooth(0.25, 0.72),
        (0.345, 0.373, 0.387), (0.598, 0.616, 0.624)
    )
    bright = s.mix(cuts * 0.56, bright, (0.225, 0.254, 0.269))

    rubbed_seat = abs(s.y + 1.125).smooth(0.002, 0.017, 1.0, 0.0)
    bright = s.mix(rubbed_seat * 0.45, bright, (0.610, 0.629, 0.634))

    steel = s.mix(ground, steel, bright)

    rough = brush.smooth(0.23, 0.76, 0.326, 0.457)
    rough = rough + crossing * 0.09 - shoulder * 0.072
    rough = rough - individual * 0.11 + tea * 0.22 + salt * 0.39
    rough = s.lerp(ground, rough, 0.245 + cuts * 0.11 - rubbed_seat * 0.06)

    metallic = (1.0 - tea * 0.56) * (1.0 - salt * 0.98)
    metallic = s.lerp(ground, metallic, 1.0)

    height = brush * 0.24 - crossing * 0.55 + shoulder * 0.19
    height = height - individual * 0.64 + tea * 0.21 + salt * 0.91
    height = s.lerp(ground, height, brush * 0.12 - cuts * 0.42)

    return s.finish(
        steel, rough, metallic, height,
        strength=0.57, distance=0.000215
    )


def make_weld():
    s = Surface(
        "Weathered circumferential weld",
        (0.237, 0.226, 0.191), 0.92, 0.46
    )

    rough_cast = s.noise(
        (272.0, 212.0, 264.0), 1.4, 0.44, 0.16,
        (0.112, -0.037, 0.041)
    )
    heat = s.noise(
        (121.0, 164.0, 116.0), 1.1, 0.47, 0.12,
        (-0.088, 0.073, -0.043)
    )

    ripple = s.op(
        'COSINE',
        s.angle() * 23.0 + s.y * 670.0 + (rough_cast - 0.5) * 3.1
    ).smooth(-0.88, 0.92)

    base = s.mix(
        rough_cast,
        (0.132, 0.141, 0.145), (0.389, 0.384, 0.355)
    )
    tea = heat.smooth(0.38, 0.69, 0.09, 0.79)
    base = s.mix(tea, base, (0.176, 0.085, 0.029))
    base = s.mix(ripple * 0.12, base, (0.462, 0.469, 0.453))

    return s.finish(
        base,
        0.36 + rough_cast * 0.14 + tea * 0.17,
        0.97 - tea * 0.56,
        ripple * 0.39 + rough_cast * 0.52 + heat * 0.15,
        strength=0.49, distance=0.00052
    )


# ---------------------------------------------------------------------
# Hard-laid three-strand tarred rope
#
# The first two components of rope_frame hold section coordinates.
# The third holds accumulated centreline length in metres.
# A full revolution of each strand advances thirty millimetres.
# ---------------------------------------------------------------------

def make_rope():
    s = Surface(
        "Hard-laid three-strand tarred line",
        (0.032, 0.023, 0.014), 0.0, 0.56
    )

    u, v, arc = s.separate(s.attribute("rope_frame"))
    angle = s.op('ARCTAN2', v, u)

    local = s.vec(u * 0.0055, arc, v * 0.0055)

    slow = s.noise(
        (34.0, 7.0, 31.0), 1.1, 0.40, 0.08,
        (0.124, 0.051, -0.093), local
    )
    hemp = s.noise(
        (375.0, 123.0, 353.0), 0.70, 0.37, 0.06,
        (-0.063, 0.184, 0.022), local
    )
    tar = s.noise(
        (82.0, 31.0, 91.0), 1.35, 0.43, 0.11,
        (0.072, -0.232, 0.139), local
    )
    fine = s.noise(
        (659.0, 330.0, 648.0), 0.55, 0.35, 0.05,
        (0.147, -0.089, 0.038), local
    )

    lay = (
        angle * 3.0 - arc * (TAU * 3.0 / 0.030) +
        (slow - 0.5) * 0.56
    )

    wave = s.op('COSINE', lay)
    phase = s.op('FRACT', lay / TAU + 0.5)
    d = abs(phase - 0.5) * 2.0

    crown = s.op('SQRT', (1.0 - d * d).maximum(0.0))
    crown = crown * 0.76 + (wave * 0.5 + 0.5) * 0.24

    groove = wave.smooth(-0.992, -0.56, 1.0, 0.0)
    strand = s.op('SINE', angle - arc * (TAU / 0.030))

    yarn = s.op(
        'COSINE',
        lay * 7.0 + arc * 440.0 +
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

    base = s.mix(
        yarn * crown * 0.16, base, (0.104, 0.078, 0.043)
    )

    polished = (
        crown * slow.smooth(0.34, 0.68) *
        tar.smooth(0.26, 0.70, 0.24, 0.81)
    )

    surface_wear = (
        hemp.smooth(0.50, 0.70) *
        tar.smooth(0.37, 0.71) * crown
    )

    base = s.mix(
        surface_wear * 0.47, base, (0.144, 0.108, 0.063)
    )

    tie_contact = s.edge_distance((-0.550, 0.620))
    tie_zone = tie_contact.smooth(0.001, 0.009, 1.0, 0.0)

    eye_zone = s.y.smooth(-1.130, -1.095, 1.0, 0.0)

    cut_contact = s.edge_distance((-1.100, 0.700))
    end_zone = cut_contact.smooth(0.003, 0.026, 1.0, 0.0)

    salt = (
        tie_zone.maximum(end_zone * 0.79).maximum(eye_zone * 0.48) *
        fine.smooth(0.48, 0.71) *
        tar.smooth(0.27, 0.69, 0.12, 0.67)
    )

    base = s.mix(salt, base, (0.408, 0.394, 0.331))

    rough = 0.53 + hemp * 0.15 + groove * 0.12
    rough = rough - polished * 0.24 + surface_wear * 0.11 + salt * 0.18

    height = crown * 0.91 - groove * 0.31
    height = height + yarn * 0.097 + fibre * 0.041
    height = height + (hemp - 0.5) * 0.16 + salt * 0.17

    return s.finish(
        base, rough, height=height,
        strength=0.53, distance=0.00127
    )


def make_serving():
    s = Surface(
        "Tarred seine-twine serving",
        (0.017, 0.013, 0.009), 0.0, 0.43
    )

    u, v, arc = s.separate(s.attribute("rope_frame"))
    angle = s.op('ARCTAN2', v, u)
    local = s.vec(u * 0.0055, arc, v * 0.0055)

    cord = s.noise(
        (344.0, 211.0, 326.0), 0.65, 0.36, 0.055,
        (0.22, -0.28, 0.045), local
    )
    coat = s.noise(
        (53.0, 33.0, 57.0), 1.15, 0.41, 0.09,
        (0.09, -0.047, 0.132), local
    )
    slow = s.noise(
        (13.0, 12.0, 15.0), 0.80, 0.36, 0.04,
        (-0.27, 0.19, 0.22), local
    )
    tension = s.noise(
        (22.0, 72.0, 25.0), 0.65, 0.36, 0.025,
        (0.093, 0.118, -0.073), local
    )
    fine = s.noise(
        (438.0, 310.0, 422.0), 0.55, 0.36, 0.045,
        (-0.035, 0.04, 0.119), local
    )

    phase = (
        arc / 0.00142 - angle / TAU +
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
    tar = s.mix(crown * 0.70, tar, (0.026, 0.021, 0.015))
    tar = s.mix(twist * crown * 0.095, tar, (0.051, 0.043, 0.032))
    tar = s.mix(valley * 0.93, tar, (0.0016, 0.0015, 0.0012))

    resin = s.mix(
        coat.smooth(0.26, 0.72),
        (0.012, 0.010, 0.007), (0.033, 0.026, 0.017)
    )

    cover = coat.smooth(0.26, 0.72, 0.17, 0.38) + valley * 0.10
    base = s.mix(cover, tar, resin)

    edge = s.edge_distance((-1.110, -1.100, -1.081, 0.681, 0.700))
    edge = edge.smooth(0.0002, 0.0055, 1.0, 0.0)

    salt = (
        edge * fine.smooth(0.46, 0.71, 0.0, 0.39) *
        cord.smooth(0.29, 0.69, 0.35, 1.0)
    )
    base = s.mix(salt, base, (0.295, 0.285, 0.244))

    rough = coat.smooth(0.25, 0.73, 0.39, 0.56)
    rough = rough + cord * 0.046 - crown * 0.044
    rough = rough + valley * 0.048 + salt * 0.20

    height = (crown * 0.93 - valley * 0.14) * (1.0 - cover * 0.32)
    height = height + (cord - 0.5) * 0.12 + (twist - 0.5) * 0.065
    height = height + fine * 0.055 + cover * 0.13 + salt * 0.19

    return s.finish(
        base, rough, height=height,
        strength=0.39, distance=0.00062
    )


def make_rope_cut():
    s = Surface(
        "Whipped cut rope end",
        (0.075, 0.051, 0.028), 0.0, 0.68
    )

    u, v, arc = s.separate(s.attribute("rope_frame"))

    fibre = s.noise(
        (951.0, 135.0, 883.0), 0.8, 0.39, 0.07
    )
    tar = s.noise((311.0, 71.0, 307.0), 1.2, 0.42, 0.07)

    angle = s.op('ARCTAN2', v, u)
    radius = s.op('SQRT', u * u + v * v)

    separation = (
        s.op('COSINE', angle * 3.0 - arc * (TAU * 3.0 / 0.030))
        .smooth(-0.99, -0.73, 1.0, 0.0)
    )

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
# Pale temporary ties, two compressed turns per tie
# ---------------------------------------------------------------------

def make_pale_twine(knot=False):
    s = Surface(
        "Pale twine knot" if knot else "Pale temporary double tie",
        (0.376, 0.315, 0.211), 0.0, 0.70
    )

    fibre = s.noise(
        (545.0, 413.0, 531.0), 0.70, 0.37, 0.07,
        (0.04, -0.031, -0.24)
    )
    damp = s.noise(
        (86.0, 184.0, 107.0), 1.20, 0.44, 0.11,
        (-0.11, 0.104, 0.061)
    )
    dirt = s.noise(
        (287.0, 264.0, 275.0), 0.85, 0.38, 0.08,
        (0.069, 0.372, -0.094)
    )

    if knot:
        u, v, arc = s.separate(s.attribute("rope_frame"))
        angle = s.op('ARCTAN2', v, u)
        twist = s.op('COSINE', angle * 3.0 - arc * 2800.0)
        crown = twist.smooth(-1.0, 1.0, 0.47, 0.91)
        valley = twist.smooth(-0.99, -0.61, 0.40, 0.0)
    else:
        offset = s.op('SINE', s.angle() + 0.36) * 0.00010
        local_y = s.y - offset
        a = abs(local_y + 0.550)
        b = abs(local_y - 0.620)
        distance = a.minimum(b)

        across = abs(distance - 0.00072) / 0.00075
        crown = s.op('SQRT', (1.0 - across * across).maximum(0.0))
        valley = distance.smooth(0.00002, 0.00031, 1.0, 0.0)

        twist = s.op(
            'SINE', s.angle() * 29.0 + local_y * 4110.0 +
            (fibre - 0.5) * 1.5
        )

    base = s.mix(
        fibre.smooth(0.25, 0.72),
        (0.207, 0.170, 0.102), (0.591, 0.513, 0.365)
    )

    base = s.mix(crown * 0.28, base, (0.653, 0.575, 0.411))
    base = s.mix(valley * 0.72, base, (0.089, 0.068, 0.037))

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
        crown * 0.82 - valley * 0.19 +
        fibre * 0.16 + twist * 0.055 + salt * 0.095
    )

    return s.finish(
        base, 0.62 + fibre * 0.18 - stain * 0.14,
        height=height, strength=0.43,
        distance=0.00029 if knot else 0.00071
    )


# ---------------------------------------------------------------------
# Salt-darkened cast bronze lily
# ---------------------------------------------------------------------

def make_bronze(ground=False, bore=False):
    if ground:
        name = "Hand-ground bronze cutting edges"
    elif bore:
        name = "Worn bronze socket bore"
    else:
        name = "Black-brown cast bronze"

    s = Surface(name, (0.215, 0.116, 0.045), 0.87, 0.46)

    cast = s.noise(
        (185.0, 157.0, 196.0), 1.45, 0.45, 0.14,
        (0.063, 0.104, -0.071)
    )
    pits = s.noise(
        (594.0, 527.0, 619.0), 0.85, 0.41, 0.12,
        (-0.014, 0.086, 0.024)
    )
    patina = s.noise(
        (67.0, 53.0, 84.0), 1.6, 0.46, 0.18,
        (0.131, -0.193, 0.072)
    )
    verdigris = s.noise(
        (239.0, 211.0, 251.0), 1.35, 0.43, 0.15,
        (0.074, 0.016, -0.039)
    )

    base_metal = s.mix(
        cast.smooth(0.25, 0.73),
        (0.202, 0.098, 0.034), (0.445, 0.260, 0.094)
    )
    blackened = s.mix(
        patina.smooth(0.25, 0.73),
        (0.015, 0.010, 0.0065), (0.102, 0.054, 0.020)
    )

    oxide = (
        patina.smooth(0.22, 0.75, 0.38, 0.94) *
        cast.smooth(0.20, 0.72, 0.73, 1.0)
    )

    base = s.mix(oxide, base_metal, blackened)

    hole_radius = s.op(
        'SQRT',
        (s.y + 1.1635) * (s.y + 1.1635) + s.z * s.z
    )

    hole = abs(hole_radius - 0.0064).smooth(
        0.0003, 0.0020, 1.0, 0.0
    )

    waist = abs(s.y + 1.1635).smooth(0.007, 0.014, 1.0, 0.0)
    hole = hole * waist

    mouth = abs(s.y + 1.125).smooth(0.0003, 0.0045, 1.0, 0.0)
    mouth = mouth * abs(s.z).smooth(0.006, 0.010, 1.0, 0.0)

    recesses = s.patches([
        ((0.0045, -1.1550, 0.0053), (0.0065, 0.010, 0.0052)),
        ((-0.0040, -1.1530, 0.0042), (0.0067, 0.009, 0.0050)),
        ((0.0000, -1.1440, 0.0064), (0.0075, 0.013, 0.0043)),
        ((0.0069, -1.1762, 0.0010), (0.0052, 0.005, 0.0040)),
        ((-0.0076, -1.1750, -0.0011), (0.0055, 0.005, 0.0041)),
        ((0.0000, -1.1475, -0.0058), (0.0054, 0.009, 0.0035))
    ])

    green_zone = recesses.maximum(hole * 0.52).maximum(mouth * 0.43)

    green = (
        green_zone * verdigris.smooth(0.45, 0.68) *
        pits.smooth(0.25, 0.73, 0.19, 0.81)
    )

    rubbed = (
        hole * cast.smooth(0.22, 0.70, 0.51, 1.0)
    ).maximum(
        mouth * patina.smooth(0.22, 0.72, 0.12, 0.53)
    )

    rope_rub = s.patches([
        ((0.0047, -1.1615, -0.0049), (0.0025, 0.0068, 0.0045)),
        ((-0.0047, -1.1610, -0.0047), (0.0025, 0.0060, 0.0044))
    ])

    rubbed = rubbed.maximum(rope_rub * 0.89)

    polished = s.mix(
        cast.smooth(0.24, 0.72),
        (0.352, 0.190, 0.062), (0.654, 0.413, 0.146)
    )

    base = s.mix(rubbed, base, polished)

    green_color = s.mix(
        verdigris.smooth(0.30, 0.70),
        (0.022, 0.063, 0.044), (0.104, 0.235, 0.163)
    )
    base = s.mix(green, base, green_color)

    casting_pits = (
        pits.smooth(0.61, 0.76) *
        patina.smooth(0.26, 0.69, 0.28, 0.86)
    )

    rough = 0.33 + oxide * 0.26 + cast * 0.09
    rough = rough - rubbed * 0.23 + green * 0.18

    metallic = (
        (0.98 - oxide * 0.44) * (1.0 - green * 0.94) +
        rubbed * 0.19
    )

    height = (
        cast * 0.22 + pits * 0.13 -
        casting_pits * 0.47 + green * 0.41
    )

    if ground:
        file_pos_a = s.vec(
            s.x, s.y + s.x * 0.79 - s.z * 0.33, s.z
        )
        file_pos_b = s.vec(
            s.x, s.y - s.x * 0.63 + s.z * 0.69, s.z
        )

        file_a = s.noise(
            (61.0, 738.0, 76.0), 0.44, 0.34, 0.027,
            (0.031, -0.071, 0.014), file_pos_a
        )
        file_b = s.noise(
            (83.0, 593.0, 69.0), 0.47, 0.35, 0.034,
            (-0.028, 0.045, 0.035), file_pos_b
        )

        cuts_a = file_a.smooth(0.488, 0.658) * cast
        cuts_b = file_b.smooth(0.507, 0.669) * patina
        cuts = cuts_a.maximum(cuts_b)

        base = s.mix(
            file_a.smooth(0.24, 0.72),
            (0.339, 0.164, 0.045), (0.661, 0.406, 0.138)
        )
        base = s.mix(cuts * 0.61, base, (0.214, 0.105, 0.032))
        base = s.mix(patina.smooth(0.49, 0.71, 0.0, 0.21), base, blackened)

        rough = 0.214 + file_b * 0.094 + cuts * 0.13
        metallic = 0.97 - casting_pits * 0.17
        height = file_a * 0.16 - cuts_a * 0.49 - cuts_b * 0.38

    if bore:
        burnish = cast.smooth(0.24, 0.72, 0.24, 0.67)
        base = s.mix(burnish, base, (0.301, 0.158, 0.046))
        base = s.mix(green * 0.82, base, green_color)
        rough = 0.34 + patina * 0.17
        metallic = 0.88 - green * 0.65
        height = cast * 0.10 + pits * 0.08

    return s.finish(
        base, rough, metallic, height,
        strength=0.48 if ground else 0.51,
        distance=0.00017 if ground else 0.00029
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

DENSITY = {
    GLASS: 990.0,
    CUT_GLASS: 1200.0,
    GRIP: 2200.0,
    RUBBER: 1750.0,
    ZINC: 2410.0,
    RIVET: 2750.0,
    STEEL: 2930.0,
    WELD: 3260.0,
    ROPE: 2530.0,
    SERVING: 3300.0,
    ROPE_CUT: 3100.0,
    TIE: 3380.0,
    KNOT: 3400.0,
    BRONZE: 3850.0,
    GROUND: 4180.0,
    BORE: 2730.0
}

for index, material in enumerate(materials):
    material["texture_set"] = ATLAS_NAME
    material["target_texels_per_metre"] = DENSITY[index]


# ---------------------------------------------------------------------
# Indexed mesh construction and closed-shell validation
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
    def __init__(self):
        self.vertices = []
        self.frames = []
        self.faces = []
        self.materials = []
        self.smooth = []
        self.normals = []
        self.density = []
        self.seams = set()
        self.sharp = set()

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

    def face(self, indices, material, smooth=True,
             normals=None, density=None):
        indices = tuple(indices)

        assert len(indices) >= 3
        assert len(indices) == len(set(indices))

        self.faces.append(indices)
        self.materials.append(material)
        self.smooth.append(smooth)
        self.density.append(
            DENSITY[material] if density is None else density
        )

        if normals is None:
            self.normals.append(None)
        else:
            assert len(normals) == len(indices)
            self.normals.append([tuple(unit(n)) for n in normals])

    def bridge(self, a, b, material, na=None, nb=None,
               seam_index=0, smooth=True, density=None):
        assert len(a) == len(b)
        count = len(a)

        for i in range(count):
            j = (i + 1) % count

            normals = None
            if na is not None and nb is not None:
                normals = (na[i], na[j], nb[j], nb[i])

            self.face(
                (a[i], a[j], b[j], b[i]),
                material, smooth, normals, density
            )

        if seam_index is not None:
            k = seam_index % count
            self.seam(a[k], b[k])

    def cap(self, ring, material, reverse=False, density=None):
        indices = list(ring)
        if reverse:
            indices.reverse()

        self.face(indices, material, smooth=False, density=density)
        self.mark_ring(ring, sharp=True)

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)

    def validate(self):
        edge_use = {}
        adjacency = [[] for _ in self.vertices]

        for fi, face in enumerate(self.faces):
            for i, a in enumerate(face):
                b = face[(i + 1) % len(face)]
                assert a != b

                key = edge_key(a, b)
                edge_use.setdefault(key, []).append(
                    (fi, 1 if a < b else -1)
                )

                adjacency[a].append(b)
                adjacency[b].append(a)

        assert all(
            len(uses) == 2 for uses in edge_use.values()
        ), "Open or non-manifold shell"

        assert all(
            uses[0][1] + uses[1][1] == 0
            for uses in edge_use.values()
        ), "Inconsistent face winding"

        assert self.seams.issubset(set(edge_use))
        assert self.sharp.issubset(set(edge_use))

        components = [-1] * len(self.vertices)
        origins = []

        for start in range(len(self.vertices)):
            if components[start] != -1:
                continue

            cid = len(origins)
            origins.append(self.position(start))
            components[start] = cid
            stack = [start]

            while stack:
                a = stack.pop()
                for b in adjacency[a]:
                    if components[b] == -1:
                        components[b] = cid
                        stack.append(b)

        volumes = [0.0] * len(origins)

        for face in self.faces:
            cid = components[face[0]]
            origin = origins[cid]
            a = self.position(face[0]) - origin

            for i in range(1, len(face) - 1):
                b = self.position(face[i]) - origin
                c = self.position(face[i + 1]) - origin
                volumes[cid] += a.dot(b.cross(c)) / 6.0

        for cid, volume in enumerate(volumes):
            assert abs(volume) > 1.0e-5, "Zero-volume component"

            if volume < 0.0:
                for fi, face in enumerate(self.faces):
                    if components[face[0]] == cid:
                        self.faces[fi] = tuple(reversed(face))
                        if self.normals[fi] is not None:
                            self.normals[fi].reverse()

        return len(origins)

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

        used = sorted(set(self.materials))
        slots = {}

        for index in used:
            slots[index] = len(mesh.materials)
            mesh.materials.append(materials[index])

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
            "vector",
            [c * MM for co in self.vertices for c in co]
        )

        frame = mesh.attributes.new(
            name="rope_frame", type='FLOAT_VECTOR', domain='POINT'
        )
        frame.data.foreach_set(
            "vector",
            [c for co in self.frames for c in co]
        )

        density = mesh.attributes.new(
            name="target_texels_per_metre", type='FLOAT', domain='FACE'
        )
        density.data.foreach_set("value", self.density)

        mesh.update()
        assert len(loop_normals) == len(mesh.loops)
        mesh.normals_split_custom_set(loop_normals)
        mesh.update()
        mesh.calc_loop_triangles()

        assert len(mesh.loop_triangles) == self.triangles()
        assert len(mesh.uv_layers) == 0

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        obj.location = (0.0, origin_y * MM, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)

        obj["texture_set"] = ATLAS_NAME
        obj["texture_set_count"] = 1
        obj["bake_resolution"] = ATLAS_RESOLUTION
        obj["texel_density_attribute"] = "target_texels_per_metre"
        obj["triangle_count"] = len(mesh.loop_triangles)
        obj["closed_shell_count"] = component_count

        return obj


main = Builder()
dart = Builder()


def radial_ring(builder, y, radius, sides, phase=0.0):
    ring = []
    for i in range(sides):
        a = TAU * i / sides + phase
        ring.append(builder.vertex((
            radius * math.sin(a),
            y,
            -radius * math.cos(a)
        )))
    return ring


def radial_normals(sides, y_bias=0.0, phase=0.0):
    return [
        unit((
            math.sin(TAU * i / sides + phase),
            y_bias,
            -math.cos(TAU * i / sides + phase)
        ))
        for i in range(sides)
    ]


def axial_profile(builder, profile, sides,
                  start_material, end_material,
                  phase=0.0, seam_index=0):
    # Profile entries are y, radius, preceding segment material,
    # and the axial bias of the surface normal.
    rows = [
        radial_ring(builder, y, r, sides, phase)
        for y, r, material, bias in profile
    ]

    normals = [
        radial_normals(sides, bias, phase)
        for y, r, material, bias in profile
    ]

    builder.cap(rows[0], start_material, reverse=True)

    for k in range(1, len(rows)):
        previous = profile[k - 1]
        current = profile[k]

        na = normals[k - 1]
        nb = normals[k]

        if current[2] == GLASS:
            na = radial_normals(sides, 0.0, phase)
            nb = radial_normals(sides, 0.0, phase)

        builder.bridge(
            rows[k - 1], rows[k],
            current[2], na, nb, seam_index
        )

        if previous[2] != current[2]:
            builder.mark_ring(rows[k - 1])

    builder.cap(rows[-1], end_material)
    return rows


# ---------------------------------------------------------------------
# Integrated pole, grips and rolled rubber butt
# ---------------------------------------------------------------------

pole_profile = [
    (700.00, 13.60, RUBBER, 4.25),
    (699.70, 15.40, RUBBER, 2.31),
    (698.50, 17.10, RUBBER, 0.98),
    (696.00, 18.40, RUBBER, 0.20),
    (671.00, 17.70, RUBBER, -0.030),
    (669.00, 17.62, RUBBER, 0.14),
    (666.00, 18.93, RUBBER, 0.055),
    (663.50, 18.35, RUBBER, -0.72),
    (661.00, 15.00, RUBBER, -1.63),

    (130.00, 15.00, GLASS, 0.72),
    (126.20, 17.13, GRIP, 0.13),
    (-126.20, 17.13, GRIP, -0.13),
    (-130.00, 15.00, GRIP, -0.72),

    (-200.00, 15.00, GLASS, 0.72),
    (-204.10, 17.18, GRIP, 0.14),
    (-435.90, 17.18, GRIP, -0.14),
    (-440.00, 15.00, GRIP, -0.72),

    (-660.00, 15.00, GLASS, 0.0)
]

pole_rows = axial_profile(
    main, pole_profile, POLE_SIDES, RUBBER, CUT_GLASS
)

for k in (8, 9, 12, 13, 16):
    main.mark_ring(pole_rows[k])

pole_triangles = main.triangles()
assert pole_triangles == 716


# ---------------------------------------------------------------------
# Turned 90 mm galvanised ferrule
# ---------------------------------------------------------------------

ferrule_profile = [
    (-605.00, 16.00, ZINC, 1.55),
    (-606.60, 17.40, ZINC, 0.23),
    (-657.00, 17.40, ZINC, -0.022),
    (-662.00, 16.70, ZINC, -0.28),
    (-681.00, 8.90, ZINC, -0.36),
    (-685.00, 8.00, ZINC, -0.11),
    (-693.90, 8.00, ZINC, -0.08),
    (-695.00, 7.25, ZINC, -1.04)
]

ferrule_rows = axial_profile(
    main, ferrule_profile, 16, ZINC, ZINC
)
main.mark_ring(ferrule_rows[2])
main.mark_ring(ferrule_rows[5])

assert main.triangles() - pole_triangles == 252


# ---------------------------------------------------------------------
# Two transverse, nearly flush peened rivets
# ---------------------------------------------------------------------

def make_rivet(y):
    rows = []
    normals = []
    sides = 8

    # Follow the actual polygonal ferrule flank.
    # Each end has a shallow, compressed peened shoulder.
    for side, radius, lift, outward_weight in (
        (-1.0, 2.52, 0.18, 0.30),
        (-1.0, 3.25, -0.31, 1.95),
        (1.0, 3.25, -0.31, 1.95),
        (1.0, 2.52, 0.18, 0.30)
    ):
        ring = []
        row_n = []

        for i in range(sides):
            a = TAU * i / sides + 0.16
            c, sn = math.cos(a), math.sin(a)

            yy = y + radius * c
            zz = radius * sn

            surface_x = 17.40 - abs(zz) * math.tan(PI / 16.0)
            xx = side * (surface_x + lift)

            ring.append(main.vertex((xx, yy, zz)))

            outward = unit((
                side, 0.0,
                math.copysign(math.tan(PI / 16.0), zz)
            ))
            radial = Vector((0.0, c, sn))
            tangent = unit(radial - outward * radial.dot(outward))
            row_n.append(unit(outward + tangent * outward_weight))

        rows.append(ring)
        normals.append(row_n)

    main.cap(rows[0], RIVET, reverse=True)

    main.bridge(
        rows[0], rows[1], RIVET, normals[0], normals[1], 4
    )

    stem = [
        unit((0.0, math.cos(TAU * i / sides + 0.16),
              math.sin(TAU * i / sides + 0.16)))
        for i in range(sides)
    ]

    main.bridge(
        rows[1], rows[2], RIVET, stem, stem, 4, density=650.0
    )

    main.bridge(
        rows[2], rows[3], RIVET, normals[2], normals[3], 4
    )

    main.cap(rows[3], RIVET)
    main.mark_ring(rows[1])
    main.mark_ring(rows[2])


make_rivet(-619.0)
make_rivet(-645.0)

assert main.triangles() == 1088


# ---------------------------------------------------------------------
# Welded rod and finished, rounded 50 mm ground seat
# ---------------------------------------------------------------------

shank_profile = [
    (-694.00, 7.72, WELD, 0.71),
    (-695.40, 8.08, WELD, -0.045),
    (-697.80, 7.10, WELD, -0.51),
    (-699.00, 6.00, WELD, -0.73),

    (-1099.50, 6.00, STEEL, -0.038),
    (-1145.80, 1.95, STEEL, -0.114),
    (-1148.40, 1.55, STEEL, -0.46),
    (-1149.50, 0.65, STEEL, -1.32)
]

shank_rows = [
    radial_ring(main, y, radius, SHANK_SIDES)
    for y, radius, material, bias in shank_profile
]

main.cap(shank_rows[0], WELD, reverse=True, density=850.0)

for k in range(1, len(shank_profile)):
    y, radius, material, bias = shank_profile[k]
    previous_bias = shank_profile[k - 1][3]

    if k == 4:
        previous_bias = 0.0

    main.bridge(
        shank_rows[k - 1], shank_rows[k],
        material,
        radial_normals(SHANK_SIDES, previous_bias),
        radial_normals(SHANK_SIDES, bias),
        0
    )

main.mark_ring(shank_rows[3])
main.mark_ring(shank_rows[4])
main.cap(shank_rows[-1], STEEL)

assert main.triangles() == 1276


# ---------------------------------------------------------------------
# Centreline-following rope tubes
# ---------------------------------------------------------------------

def transported_frames(points, first_u, tangent_overrides=None):
    tangents = []
    frames = []

    if tangent_overrides is None:
        tangent_overrides = {}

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


def make_tube(builder, path, sides, material,
              first_u, phase=0.0, arc_start=0.0,
              cap_material=None, tangent_overrides=None):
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

        ring = []
        normal_row = []

        for i in range(sides):
            a = TAU * i / sides + phase
            c, sn = math.cos(a), math.sin(a)
            radial = unit(u * c + v * sn)

            ring.append(builder.vertex(
                p + radial * radius,
                (c, sn, arc)
            ))

            normal_row.append(radial)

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
#
# The upper generator follows the underside of the hardware.
# The lower generator has a gentler path through abrupt shoulders.
# The resulting slight section compression is confined to contact bends.
# ---------------------------------------------------------------------

line_profile = [
    # y, supporting radius, effective lower-side radius
    (-1100.00, 6.00, 6.00),
    (-1081.00, 6.00, 6.00),

    (-704.00, 6.00, 6.00),
    (-699.00, 6.00, 6.56),
    (-697.80, 7.10, 7.03),
    (-695.40, 8.08, 7.72),
    (-693.90, 8.00, 7.99),
    (-685.00, 8.00, 8.30),
    (-681.00, 8.90, 9.17),
    (-662.00, 16.70, 16.45),
    (-657.00, 17.40, 17.28),
    (-606.60, 17.40, 17.13),
    (-605.00, 16.00, 16.59),
    (-602.50, 15.00, 15.68),
    (-598.00, 15.00, 15.00),

    (-445.00, 15.00, 15.00),
    (-440.00, 15.00, 15.36),
    (-435.90, 17.18, 16.94),
    (-204.10, 17.18, 16.94),
    (-200.00, 15.00, 15.36),
    (-195.00, 15.00, 15.00),

    (-135.00, 15.00, 15.00),
    (-130.00, 15.00, 15.34),
    (-126.20, 17.13, 16.91),
    (126.20, 17.13, 16.91),
    (130.00, 15.00, 15.34),
    (135.00, 15.00, 15.00),

    (656.00, 15.00, 15.00),
    (661.00, 15.00, 15.67),
    (663.50, 18.35, 17.43),
    (666.00, 18.93, 18.34),
    (669.00, 17.62, 18.04),
    (671.00, 17.70, 17.77),
    (681.00, 17.98, 17.98),
    (696.00, 18.40, 18.40),
    (698.50, 17.10, 18.15),
    (700.00, 16.20, 17.83)
]

assert len(line_profile) == 37

# At a convex bend the outside of the rope is supported by its
# neighbouring section. Limit the resulting local ovalisation.
line_rows = []
line_normals = []
line_centres = []
line_arc = 0.0

for k, (y, support, free) in enumerate(line_profile):
    # A very small compression clearance prevents coincident surfaces.
    support += 0.018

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

        # The ring runs clockwise in XZ when viewed from +Y.
        # Its top vertex is the exact contact generator.
        x = rx * sn
        z = centre_z + rz * c

        ring.append(main.vertex(
            (x, y, z), (c, sn, line_arc)
        ))

        row_normals.append(unit((sn / rx, 0.0, c / rz)))

    line_rows.append(ring)
    line_normals.append(row_normals)

# Correct longitudinal normals along the short contact transitions.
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
    material = ROPE

    if k == 1 or line_profile[k - 1][0] >= 681.0:
        material = SERVING

    main.bridge(
        line_rows[k - 1], line_rows[k],
        material, line_normals[k - 1], line_normals[k], 0
    )

    if k in (1, 8, 14, 20, 26, 33):
        main.mark_ring(line_rows[k])

main.cap(line_rows[-1], ROPE_CUT)

line_triangles = main.triangles() - 1276
assert line_triangles == 588


# ---------------------------------------------------------------------
# Two light securing ties
#
# Each closed belt follows the combined convex section of the pole
# and the line. Its two actual turns are resolved by the twine material.
# ---------------------------------------------------------------------

def tie_contour(offset):
    contour = []

    # Upper arc over the twenty-sided pole.
    for k in range(13):
        a = math.radians(-18.0 + 18.0 * k)
        radius = 15.12 + offset

        if k in (0, 12):
            radius += 0.16

        contour.append((
            radius * math.cos(a),
            radius * math.sin(a)
        ))

    # Lower arc around the rope.
    for degrees in (225.0, 270.0, 315.0):
        a = math.radians(degrees)
        radius = 5.65 + offset
        contour.append((
            radius * math.cos(a),
            -20.51 + radius * math.sin(a)
        ))

    assert len(contour) == 16
    return contour


def make_tie(y, flip=False):
    rows = []

    # Closed rounded strap cross-section with a real inner surface.
    for dy, offset in (
        (-1.32, -0.08),
        (-1.04, 1.16),
        (1.04, 1.16),
        (1.32, -0.08)
    ):
        contour = tie_contour(offset)
        ring = []

        for i, (x, z) in enumerate(contour):
            drift = 0.082 * math.sin(TAU * i / 16.0 + 0.37)
            if flip:
                drift *= -1.0

            ring.append(main.vertex((x, y + dy + drift, z)))

        rows.append(ring)

    for k in range(4):
        next_k = (k + 1) % 4
        main.bridge(
            rows[k], rows[next_k], TIE,
            seam_index=14,
            density=1050.0 if k == 3 else DENSITY[TIE]
        )

    main.mark_ring(rows[0])

    # A compact overhand knot crossing the tangent leg of the tie.
    side = -1.0 if flip else 1.0

    knot_data = [
        (13.34, -1.22, -7.75, 0.69),
        (13.65, -2.05, -8.46, 0.78),
        (14.65, -0.94, -9.43, 0.84),
        (14.44, 0.89, -9.98, 0.86),
        (13.12, 1.78, -9.44, 0.79),
        (12.94, 0.30, -8.62, 0.77),
        (13.46, -0.80, -9.91, 0.67)
    ]

    path = [
        (side * x, y + (-dy if flip else dy), z, r)
        for x, dy, z, r in knot_data
    ]

    make_tube(
        main, path, 5, KNOT,
        (side, 0.0, 0.0), phase=0.23
    )


make_tie(TIE_POSITIONS[0], False)
make_tie(TIE_POSITIONS[1], True)

main_triangles = main.triangles()
assert main_triangles == 2252


# ---------------------------------------------------------------------
# Bronze lily
#
# t is measured rearward from the dart tip, increasing along +Y.
# The blade lies in XY. Both tail leaves cant towards +Z.
# ---------------------------------------------------------------------

def dart_point(x, t, z):
    return (x, DART_TIP_Y + t, z)


def dv(x, t, z):
    return dart.vertex(dart_point(x, t, z))


# ---------------------------------------------------------------------
# Ridged arrow point, two ground bevels and swept-back barbs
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

# Outer cutting edge, inset cutting bevel and cast barb root.
blade_coords = {
    'B': (7.50, 11.00, 0.17),
    'C': (13.00, 20.50, 0.20),
    'D': (16.00, 30.50, 0.22),
    'E': (7.40, 24.50, 0.59),
    'F': (4.40, 24.50, 2.86),
    'G': (4.40, 27.80, 3.72),

    'b': (5.50, 11.40, 1.40),
    'c': (10.80, 21.20, 1.14),
    'd': (14.10, 27.60, 0.74),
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

# Real edge thickness and fully closed rear faces.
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

        material = GROUND if k < 3 else BRONZE

        dart.face(indices, material, smooth=False)
        dart.seam(top[a], top[b])
        dart.seam(bottom[a], bottom[b])

blade_triangles = dart.triangles()
assert blade_triangles == 94


# ---------------------------------------------------------------------
# Thick cast waist with a true transverse rope hole
# ---------------------------------------------------------------------

WAIST_CENTRE_T = 36.5
WAIST_HOLE_RADIUS = 6.15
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


def waist_outer_ring(x, scale):
    result = []

    for t, z in outer_waist:
        t = WAIST_CENTRE_T + (t - WAIST_CENTRE_T) * scale
        result.append(dv(x, t, z * scale))

    return result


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
    waist_outer_ring(-3.78, 1.0),
    waist_outer_ring(3.78, 1.0),
    waist_outer_ring(4.70, 0.932),
    waist_hole_ring(4.70, 6.67),
    waist_hole_ring(4.04, WAIST_HOLE_RADIUS),
    waist_hole_ring(-4.04, WAIST_HOLE_RADIUS),
    waist_hole_ring(-4.70, 6.67),
    waist_outer_ring(-4.70, 0.932)
]

for k in range(len(waist_rows)):
    next_k = (k + 1) % len(waist_rows)
    material = BRONZE

    # Keep the side cheeks flat, with rounded cast edges and hole lips.
    smooth = k not in (2, 6)

    dart.bridge(
        waist_rows[k], waist_rows[next_k],
        material, seam_index=9, smooth=smooth
    )

for k in (2, 3, 6, 7):
    dart.mark_ring(waist_rows[k])

waist_triangles = dart.triangles() - blade_triangles
assert waist_triangles == 192


# ---------------------------------------------------------------------
# Closed-front, open-back, tapered bronze socket
#
# The bore floor sits just beyond the rounded shank end.
# Its mouth lies at the detachable object's origin.
# ---------------------------------------------------------------------

socket_profile = [
    # t, radius, material of preceding span
    (45.00, 4.78, BRONZE),
    (49.00, 6.30, BRONZE),
    (72.80, 6.35, BRONZE),
    (75.00, 5.90, BRONZE),
    (75.00, 3.82, BRONZE),
    (51.60, 2.10, BORE),
    (50.25, 1.35, BORE)
]

socket_rows = []

for t, radius, material in socket_profile:
    row = []

    for i in range(12):
        a = TAU * i / 12.0
        row.append(dv(
            radius * math.cos(a),
            t,
            -radius * math.sin(a)
        ))

    socket_rows.append(row)

dart.cap(socket_rows[0], BRONZE, reverse=True)

for k in range(1, len(socket_rows)):
    material = socket_profile[k][2]

    dart.bridge(
        socket_rows[k - 1], socket_rows[k],
        material, seam_index=3,
        smooth=(k != 4)
    )

dart.cap(socket_rows[-1], BORE)

dart.mark_ring(socket_rows[3], sharp=True)
dart.mark_ring(socket_rows[4], sharp=True)
dart.mark_ring(socket_rows[5])

socket_triangles = dart.triangles() - blade_triangles - waist_triangles
assert socket_triangles == 164


# ---------------------------------------------------------------------
# Forked, leaf-section tail fins
# ---------------------------------------------------------------------

FIN_ANGLE = math.radians(12.0)

# t, lateral centre, half-width, half-thickness, local crown correction
fin_sections = [
    (42.10, 2.95, 2.72, 2.26, -0.70),
    (49.30, 4.42, 4.01, 2.17, -0.05),
    (60.60, 8.52, 5.82, 1.87, 0.16),
    (73.80, 12.78, 5.90, 1.51, 0.30),
    (85.50, 16.24, 3.59, 1.04, 0.16),
    (92.00, 18.57, 1.28, 0.51, 0.04)
]


def fin_height(t):
    return 4.76 + (t - 42.10) * math.tan(FIN_ANGLE)


def make_fin(side):
    rows = []

    for t, centre, width, thickness, correction in fin_sections:
        h = fin_height(t) + correction

        # Thickened median crest and rolled cast margins.
        section = [
            (centre - width * 0.07, h + thickness),
            (centre + width * 0.92, h + thickness * 0.36),
            (centre + width, h - thickness * 0.25),
            (centre + width * 0.05, h - thickness),
            (centre - width, h - thickness * 0.29),
            (centre - width * 0.95, h + thickness * 0.32)
        ]

        row = [
            dv(side * x, t, z)
            for x, z in section
        ]

        if side < 0:
            row.reverse()

        rows.append(row)

    dart.cap(rows[0], BRONZE, reverse=True, density=1450.0)

    for k in range(1, len(rows)):
        dart.bridge(
            rows[k - 1], rows[k],
            BRONZE, seam_index=3, smooth=True
        )

    # Slightly asymmetric casting at the two terminal leaf tips.
    tip_t = 95.0 if side > 0 else 94.55
    tip = dv(
        side * (19.74 if side > 0 else 19.60),
        tip_t,
        fin_height(tip_t) - 0.16
    )

    last = rows[-1]

    for i in range(6):
        j = (i + 1) % 6
        dart.face((last[i], last[j], tip), BRONZE, smooth=True)

    dart.seam(last[3], tip)
    dart.mark_ring(rows[1])


make_fin(-1)
make_fin(1)

fin_triangles = (
    dart.triangles() - blade_triangles -
    waist_triangles - socket_triangles
)

assert fin_triangles == 140


# ---------------------------------------------------------------------
# Spliced eye of the same tarred line
#
# One continuous rope tube passes through the transverse bore.
# Its two legs curve down beside the waist and converge below the
# socket. The splice and its served end travel with the detachable lily.
# ---------------------------------------------------------------------

eye_half = [
    # x, rearward distance from dart tip, z, compressed radius
    (2.30, 99.00, -11.52, 2.61),
    (3.35, 92.00, -11.52, 3.46),
    (4.78, 84.00, -11.54, 4.84),
    (5.68, 72.00, -11.64, 5.43),
    (8.40, 55.00, -11.52, 5.50),
    (10.95, 47.00, -10.00, 5.50),
    (11.62, 41.00, -5.80, 5.48),
    (9.52, 37.72, -1.90, 5.41),
    (5.02, 36.50, 0.00, 5.35)
]

eye_path = []

for x, t, z, radius in eye_half:
    eye_path.append((-x, DART_TIP_Y + t, z, radius))

for x, t, z, radius in reversed(eye_half):
    eye_path.append((x, DART_TIP_Y + t, z, radius))

eye_rows = make_tube(
    dart, eye_path, ROPE_SIDES, ROPE,
    first_u=(1.0, 0.0, 0.0),
    phase=0.0,
    arc_start=0.013,
    cap_material=SERVING,
    tangent_overrides={
        0: (0.0, -1.0, 0.0),
        8: (1.0, 0.0, 0.0),
        9: (1.0, 0.0, 0.0),
        17: (0.0, 1.0, 0.0)
    }
)

for k in (3, 8, 9, 14):
    dart.mark_ring(eye_rows[k])

eye_triangles = (
    dart.triangles() - blade_triangles -
    waist_triangles - socket_triangles - fin_triangles
)

assert eye_triangles == 284


# ---------------------------------------------------------------------
# Neatly served splice immediately behind the fork
# ---------------------------------------------------------------------

splice_profile = [
    # t, horizontal and vertical radii
    (90.0, 7.68, 5.24),
    (95.5, 6.42, 5.38),
    (101.0, 5.60, 5.47)
]

splice_rows = []
splice_normals = []

for t, rx, rz in splice_profile:
    ring = []
    normals = []

    for i in range(10):
        a = TAU * i / 10.0
        c, sn = math.cos(a), math.sin(a)

        ring.append(dart.vertex(
            dart_point(rx * sn, t, -11.53 + rz * c),
            (c, sn, (t - 90.0) * MM)
        ))

        normals.append(unit((sn / rx, 0.0, c / rz)))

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
assert dart_triangles == 930


# ---------------------------------------------------------------------
# Dimensional and topology checks
# ---------------------------------------------------------------------

all_vertices = main.vertices + dart.vertices

min_y = min(co[1] for co in all_vertices)
max_y = max(co[1] for co in all_vertices)

max_radius = max(
    math.sqrt(co[0] * co[0] + co[2] * co[2])
    for co in all_vertices
)

assert math.isclose(min_y, DART_TIP_Y, abs_tol=0.0001)
assert math.isclose(max_y, BUTT_Y, abs_tol=0.0001)
assert math.isclose(max_y - min_y, 1900.0, abs_tol=0.0001)
assert max_radius <= 40.0

assert math.isclose(
    GRIP_REAR[0] - GRIP_REAR[1], 260.0, abs_tol=0.0001
)
assert math.isclose(
    (GRIP_REAR[0] + GRIP_REAR[1]) * 0.5,
    0.0, abs_tol=0.0001
)
assert math.isclose(
    GRIP_FORWARD[0] - GRIP_FORWARD[1], 240.0, abs_tol=0.0001
)
assert math.isclose(
    (GRIP_FORWARD[0] + GRIP_FORWARD[1]) * 0.5,
    -320.0, abs_tol=0.0001
)

assert math.isclose(
    ferrule_profile[0][0] - ferrule_profile[-1][0],
    90.0, abs_tol=0.0001
)

assert math.isclose(
    shank_profile[4][0] - shank_profile[-1][0],
    50.0, abs_tol=0.0001
)

assert math.isclose(
    DART_TIP_Y + socket_profile[3][0],
    DART_SEAT_Y, abs_tol=0.0001
)

assert WAIST_HOLE_RADIUS > ROPE_RADIUS
assert POLE_SIDES == 20
assert SHANK_SIDES == 12
assert ROPE_SIDES == 8

total_triangles = main_triangles + dart_triangles

assert total_triangles == 3182
assert total_triangles <= 3200

for material in materials:
    assert sum(
        1 for n in material.node_tree.nodes
        if n.bl_idname == "ShaderNodeBsdfPrincipled"
    ) == 1

    output_nodes = [
        n for n in material.node_tree.nodes
        if n.bl_idname == "ShaderNodeOutputMaterial"
    ]

    assert len(output_nodes) == 1
    assert output_nodes[0].inputs["Surface"].is_linked
    assert not output_nodes[0].inputs["Displacement"].is_linked


# ---------------------------------------------------------------------
# Exactly two game objects sharing one downstream texture atlas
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
harpoon["minimum_atlas_occupancy"] = 0.60
harpoon["texel_density_pole"] = DENSITY[GLASS]
harpoon["texel_density_grips"] = DENSITY[GRIP]
harpoon["texel_density_shank"] = DENSITY[STEEL]
harpoon["texel_density_rope"] = DENSITY[ROPE]
harpoon["texel_density_dart"] = DENSITY[BRONZE]

move_dart["origin_description"] = "Bronze socket mouth on shank seat"
move_dart["seat_y_metres"] = DART_SEAT_Y * MM
move_dart["bronze_length_metres"] = DART_LENGTH * MM
move_dart["tail_cant_degrees"] = 12.0
move_dart["forward_axis"] = "-Y"
move_dart["includes_spliced_eye"] = True

assert len(harpoon.data.uv_layers) == 0
assert len(move_dart.data.uv_layers) == 0
assert len(harpoon.modifiers) == 0
assert len(move_dart.modifiers) == 0

assert (
    len(harpoon.data.loop_triangles) +
    len(move_dart.data.loop_triangles)
) <= 3200
