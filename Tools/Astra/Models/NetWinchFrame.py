import bpy
import bmesh
import math
import random
from mathutils import Vector

# NetWinchFrame
# Metres, Z up, front -Y. Deck mounting plane at Z = 0.
# Clear drum envelope between Y = -0.305 and Y = +0.305.
# Upright inner faces at +/-0.310, outer faces at +/-0.365.
# Continuous 136 mm clear bore centred at Z = 0.840.
#
# Revised bearing topology uses independently sampled concentric seats
# and explicit planar face triangulation around the inner seal rings.
# The lower plate faces have continuous enamel with localized abrasion.
# Both hydraulic lines remain behind the rear upright.
# One mesh, closed solids, no UVs or unapplied modifiers.

random.seed(728431)
rng = random.Random(728431)

pi = math.pi
sin = math.sin
cos = math.cos
TAU = 2.0 * pi

MATERIALS = []
FAR = 0.080
LIMIT = 15000

INNER = 0.310
OUTER = 0.365
THICKNESS = 0.055
CENTRE = 0.3375
CLEARANCE = 0.305
AXIS_Z = 0.840
BORE_RADIUS = 0.068
ARCH_RADIUS = 0.135
ARCH_CENTRE_Z = 0.865
RING_SEGMENTS = 48

# Circumscribed bore ensures the clear diameter is maintained across
# the flats of the polygonal bore as well as at its vertices.
BORE_MESH_RADIUS = BORE_RADIUS / cos(pi / RING_SEGMENTS)
RING_PHASE = 0.37 * TAU / RING_SEGMENTS


# ===========================================================================
# Material node helpers
# ===========================================================================

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.counter = 0

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

        tex = self.node("ShaderNodeTexCoord")
        self.p = tex.outputs["Object"]

        xyz = self.node("ShaderNodeSeparateXYZ")
        self.connect(self.p, xyz.inputs[0])
        self.x = xyz.outputs[0]
        self.y = xyz.outputs[1]
        self.z = xyz.outputs[2]

        attr = self.node("ShaderNodeAttribute")
        attr.attribute_name = "Fabrication"

        sep = self.node("ShaderNodeSeparateXYZ")
        self.connect(attr.outputs["Color"], sep.inputs[0])

        self.a = sep.outputs[0]
        self.b = sep.outputs[1]
        self.c = sep.outputs[2]
        self.d = attr.outputs["Alpha"]

        self.index = len(MATERIALS)
        MATERIALS.append(self.mat)

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.counter
        self.counter += 1
        n.location = ((i % 16) * 195 - 2600, -(i // 16) * 235)
        return n

    def connect(self, value, socket):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.connect(a, n.inputs[0])

        if b is not None:
            self.connect(b, n.inputs[1])

        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def invert(self, a):
        return self.sub(1.0, a)

    def ramp(self, value, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.connect(value, n.inputs[0])
        self.connect(lo, n.inputs[1])
        self.connect(hi, n.inputs[2])
        self.connect(0.0, n.inputs[3])
        self.connect(1.0, n.inputs[4])
        return n.outputs[0]

    def mix(self, factor, first, second, blend='MIX'):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = blend
        n.use_clamp = False
        self.connect(factor, n.inputs[0])
        self.connect(first, n.inputs[1])
        self.connect(second, n.inputs[2])
        return n.outputs[0]

    def vector_op(self, operation, first, second=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.connect(first, n.inputs[0])

        if second is not None:
            self.connect(second, n.inputs[1])

        return n.outputs["Value"] if operation == 'LENGTH' else n.outputs[0]

    def vector_scale(self, p, scale):
        return self.vector_op('MULTIPLY', p, scale)

    def noise(self, scale, detail=3.0, roughness=0.63,
              distortion=0.0, vector=None):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.connect(self.p if vector is None else vector, n.inputs["Vector"])
        self.connect(scale, n.inputs["Scale"])
        self.connect(detail, n.inputs["Detail"])
        self.connect(roughness, n.inputs["Roughness"])
        self.connect(distortion, n.inputs["Distortion"])
        return n.outputs["Fac"]

    def edge_distance(self):
        return self.minimum(
            self.minimum(self.a, self.b),
            self.minimum(self.c, self.d)
        )

    def weighted(self, terms):
        result = self.mul(terms[0][0], terms[0][1])

        for value, weight in terms[1:]:
            result = self.add(result, self.mul(value, weight))

        return result

    def union(self, values):
        if not values:
            return 0.0

        result = values[0]

        for item in values[1:]:
            result = self.maximum(result, item)

        return result

    def patch(self, centre, radii, strength):
        offset = self.vector_op('SUBTRACT', self.p, centre)
        q = self.vector_scale(
            offset, tuple(1.0 / radius for radius in radii)
        )
        distance = self.vector_op('LENGTH', q)
        mask = self.invert(self.ramp(distance, 0.19, 1.08))
        return self.mul(mask, strength)

    def finish(self, color, metal, roughness, height=None,
               distance=0.0002, strength=0.25):
        self.connect(color, self.bsdf.inputs["Base Color"])
        self.connect(metal, self.bsdf.inputs["Metallic"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])

        if height is not None:
            bump = self.node("ShaderNodeBump")
            self.connect(height, bump.inputs["Height"])
            self.connect(distance, bump.inputs["Distance"])
            self.connect(strength, bump.inputs["Strength"])
            self.connect(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        self.out.location = (1650, 420)
        self.bsdf.location = (1280, 420)

        return self.index


# ===========================================================================
# Deliberately placed impact scars and contact areas
# ===========================================================================

GREEN_WEAR = [
    ((-0.112, -0.353, 0.935), (0.041, 0.028, 0.063), 1.08),
    (( 0.039, -0.315, 0.993), (0.071, 0.019, 0.023), 0.92),
    (( 0.133, -0.326, 0.648), (0.018, 0.027, 0.108), 0.96),
    ((-0.134, -0.313, 0.393), (0.015, 0.016, 0.043), 0.76),
    ((-0.132, -0.353, 0.222), (0.058, 0.042, 0.049), 1.07),
    (( 0.307, -0.347, 0.230), (0.062, 0.019, 0.041), 0.98),
    (( 0.087,  0.359, 0.968), (0.046, 0.024, 0.034), 0.87),
    ((-0.135,  0.316, 0.724), (0.017, 0.017, 0.073), 0.99),
    (( 0.134,  0.344, 0.294), (0.027, 0.036, 0.076), 0.86),
    ((-0.291,  0.329, 0.260), (0.041, 0.020, 0.055), 0.79),
    ((-0.455, -0.352, 0.016), (0.091, 0.050, 0.025), 1.12),
    (( 0.477, -0.143, 0.019), (0.024, 0.112, 0.018), 0.89),
    (( 0.419, -0.331, 0.171), (0.044, 0.075, 0.024), 1.08),
    ((-0.417,  0.068, 0.175), (0.021, 0.146, 0.016), 0.99),
    ((-0.257, -0.366, 0.175), (0.081, 0.019, 0.022), 0.85),
    (( 0.176, -0.344, 0.026), (0.048, 0.021, 0.026), 0.80),
    (( 0.391,  0.323, 0.131), (0.023, 0.029, 0.055), 0.92),
    ((-0.470,  0.285, 0.022), (0.039, 0.073, 0.020), 0.84),
]

DARK_WEAR = [
    ((-0.365, -0.342, 0.198), (0.047, 0.036, 0.019), 1.06),
    (( 0.382, -0.326, 0.192), (0.038, 0.029, 0.016), 0.89),
    ((-0.185, -0.351, 0.134), (0.054, 0.012, 0.017), 0.94),
    (( 0.209, -0.349, 0.073), (0.019, 0.012, 0.027), 0.85),
    (( 0.361,  0.355, 0.200), (0.056, 0.027, 0.024), 0.97),
    ((-0.291,  0.307, 0.196), (0.040, 0.013, 0.015), 0.76),
    ((-0.086,  0.532, 0.923), (0.037, 0.018, 0.035), 0.88),
    (( 0.121,  0.392, 0.804), (0.022, 0.022, 0.043), 0.80),
    (( 0.359,  0.397, 0.150), (0.035, 0.020, 0.017), 0.91),
]

YELLOW_WEAR = [
    ((-0.083, -0.386, 0.928), (0.040, 0.018, 0.039), 1.12),
    (( 0.113, -0.375, 0.866), (0.018, 0.016, 0.048), 0.96),
    ((-0.029, -0.386, 0.722), (0.055, 0.015, 0.018), 0.88),
    (( 0.050, -0.387, 0.904), (0.025, 0.011, 0.019), 0.89),
    ((-0.111,  0.376, 0.795), (0.017, 0.016, 0.033), 0.99),
    (( 0.018,  0.376, 0.961), (0.046, 0.021, 0.018), 0.83),
    (( 0.079,  0.535, 0.881), (0.018, 0.011, 0.029), 0.91),
]

MOTOR_WEAR = [
    (( 0.137, 0.450, 0.891), (0.021, 0.041, 0.013), 0.95),
    (( 0.139, 0.429, 0.798), (0.015, 0.024, 0.022), 0.88),
    ((-0.107, 0.471, 0.816), (0.019, 0.029, 0.031), 0.77),
]


def bolt_runoff(s, rain, fine_rain):
    wander_coord = s.vector_scale(s.p, (19.0, 27.0, 13.0))
    wander = s.noise(1.0, 2.2, 0.57, 0.12, wander_coord)
    drift = s.mul(s.sub(wander, 0.5), 0.0072)
    flowing_x = s.add(s.x, drift)

    front = s.invert(s.ramp(s.y, -0.359, -0.325))
    rear = s.ramp(s.y, 0.325, 0.359)

    def drip(x, z, length, width, strength):
        fall = s.sub(z, s.z)

        active = s.mul(
            s.ramp(fall, 0.001, 0.009),
            s.invert(s.ramp(fall, length * 0.38, length))
        )

        taper = s.mul(
            width,
            s.sub(1.0, s.mul(0.54, s.ramp(fall, 0.0, length)))
        )

        dx = s.absolute(s.sub(flowing_x, x))
        narrow = s.invert(s.ramp(dx, s.mul(taper, 0.14), taper))

        return s.mul(strength, s.mul(active, narrow))

    front_tracks = [
        drip(-0.09655, 0.80001, 0.238, 0.0118, 0.94),
        drip(-0.03999, 0.74345, 0.167, 0.0061, 0.83),
        drip( 0.03999, 0.74345, 0.325, 0.0090, 0.98),
        drip( 0.09655, 0.80001, 0.144, 0.0067, 0.78),
        drip(-0.09655, 0.87999, 0.072, 0.0051, 0.70),
        drip( 0.03999, 0.93655, 0.054, 0.0043, 0.77),
        drip(-0.19300, 0.11800, 0.080, 0.0072, 0.86),
        drip( 0.00000, 0.11800, 0.064, 0.0045, 0.68),
        drip( 0.19300, 0.06200, 0.039, 0.0083, 0.91),
        drip( 0.30500, 0.06500, 0.045, 0.0120, 0.96),
    ]

    rear_tracks = [
        drip(-0.09959, 0.78250, 0.180, 0.0080, 0.82),
        drip( 0.00000, 0.72500, 0.245, 0.0098, 0.93),
        drip( 0.09959, 0.78250, 0.123, 0.0065, 0.72),
        drip( 0.22100, 0.13600, 0.102, 0.0068, 0.93),
        drip( 0.35900, 0.13600, 0.087, 0.0081, 0.80),
    ]

    tracks = s.maximum(
        s.mul(front, s.union(front_tracks)),
        s.mul(rear, s.union(rear_tracks))
    )

    variation = s.add(
        0.32,
        s.mul(
            0.68,
            s.ramp(s.weighted([(rain, 0.69), (fine_rain, 0.31)]),
                   0.295, 0.657)
        )
    )

    return s.mul(tracks, variation)


def enamel(name, fresh, faded, regions, yellow=False, cast=False,
           bolt_stains=True):
    s = Surface(name)

    broad = s.noise(3.13, 3.4, 0.59, 0.17)
    weather = s.noise(8.7, 3.4, 0.62, 0.23)
    patches = s.noise(29.8, 3.8, 0.67, 0.31)
    flake = s.noise(83.0, 3.2, 0.69, 0.25)
    chips = s.noise(217.0, 3.0, 0.68, 0.12)
    grit = s.noise(543.0, 2.5, 0.63)
    fine = s.noise(1127.0, 2.1, 0.58)

    rainvec = s.vector_scale(s.p, (115.0, 107.0, 4.1))
    rain = s.noise(1.0, 3.8, 0.66, 0.21, rainvec)

    thinvec = s.vector_scale(s.p, (327.0, 291.0, 8.8))
    fine_rain = s.noise(1.0, 2.5, 0.64, 0.13, thinvec)

    d = s.edge_distance()
    xabs = s.absolute(s.x)
    yabs = s.absolute(s.y)

    # Broad, restrained oxidation and uneven sun bleaching.
    fade_raw = s.ramp(
        s.weighted([(broad, 0.69), (weather, 0.25), (patches, 0.06)]),
        0.224, 0.775
    )

    exposure = s.ramp(s.z, 0.081, 0.986)

    fade = s.add(
        0.091,
        s.add(
            s.mul(0.706, fade_raw),
            s.mul(0.119, exposure)
        )
    )

    color = s.mix(fade, fresh, faded)

    chalk = s.mul(
        s.ramp(weather, 0.463, 0.718),
        s.ramp(broad, 0.399, 0.714)
    )

    color = s.mix(
        s.mul(0.069 if not yellow else 0.056, chalk),
        color, (0.225, 0.265, 0.203)
    )

    # Gravity-driven runoff beneath the housing and flush inner seals.
    outer_face = s.ramp(yabs, 0.325, 0.359)
    source_radius = s.add(0.093, s.mul(0.030, outer_face))

    radius_z = s.op(
        'SQRT',
        s.maximum(
            0.0,
            s.sub(
                s.mul(source_radius, source_radius),
                s.mul(xabs, xabs)
            )
        )
    )

    drop = s.sub(s.sub(AXIS_Z, radius_z), s.z)

    bearing_runoff = s.mul(
        s.mul(
            s.ramp(drop, 0.001, 0.020),
            s.invert(s.ramp(drop, 0.082, 0.430))
        ),
        s.invert(
            s.ramp(
                xabs,
                s.sub(source_radius, 0.008),
                s.add(source_radius, 0.006)
            )
        )
    )

    lower_joint = s.mul(
        s.ramp(s.z, 0.013, 0.082),
        s.invert(s.ramp(s.z, 0.145, 0.162))
    )

    knee_runoff = s.mul(
        s.ramp(s.z, 0.199, 0.223),
        s.invert(s.ramp(s.z, 0.258, 0.536))
    )

    knee_runoff = s.mul(knee_runoff, s.ramp(xabs, 0.085, 0.138))

    runoff = s.union([
        bearing_runoff,
        lower_joint,
        s.mul(0.57, knee_runoff)
    ])

    rain_pattern = s.weighted([(rain, 0.78), (fine_rain, 0.22)])

    salt = s.mul(
        s.ramp(rain_pattern, 0.509, 0.679),
        s.add(0.016, s.mul(0.984, runoff))
    )

    salt = s.mul(salt, s.ramp(weather, 0.252, 0.599))

    if bolt_stains:
        tracks = bolt_runoff(s, rain, fine_rain)
    else:
        tracks = 0.0

    salt = s.maximum(salt, s.mul(0.34, tracks))

    color = s.mix(
        s.mul(0.31 if not yellow else 0.142, salt),
        color, (0.365, 0.396, 0.332)
    )

    wash = s.mul(
        s.mul(runoff, s.ramp(rain, 0.588, 0.708)),
        s.ramp(weather, 0.450, 0.695)
    )

    wash = s.maximum(s.mul(0.32, wash), s.mul(0.77, tracks))

    rust_wash = s.mix(
        s.ramp(patches, 0.287, 0.708),
        (0.048, 0.013, 0.004),
        (0.214, 0.063, 0.012)
    )

    color = s.mix(wash, color, rust_wash)

    # Paint loss is restricted to chosen areas and eligible edges.
    contact = s.union([
        s.patch(centre, radii, strength)
        for centre, radii, strength in regions
    ])

    fracture = s.weighted([
        (patches, 0.46),
        (flake, 0.32),
        (chips, 0.16),
        (grit, 0.06)
    ])

    broken_boundary = s.mul(s.sub(fracture, 0.5), 0.75)
    soft_boundary = s.mul(s.sub(weather, 0.5), 0.24)

    edge_width = s.add(
        0.0055,
        s.mul(
            0.0135,
            s.ramp(
                s.weighted([(weather, 0.66), (patches, 0.34)]),
                0.323, 0.708
            )
        )
    )

    edge_width = s.mul(edge_width, s.add(0.66, s.mul(contact, 0.52)))

    edge_region = s.invert(
        s.ramp(d, s.mul(edge_width, 0.13), edge_width)
    )

    allowed = s.mul(
        s.ramp(contact, 0.075, 0.250),
        s.invert(s.ramp(d, 0.013, 0.022))
    )

    damage = s.add(
        s.add(s.mul(contact, 0.83), s.mul(edge_region, 0.35)),
        s.add(broken_boundary, soft_boundary)
    )

    primer = s.mul(allowed, s.ramp(damage, 0.622, 0.683))
    oxide = s.mul(allowed, s.ramp(damage, 0.756, 0.828))

    age = s.ramp(
        s.weighted([(broad, 0.51), (weather, 0.36), (flake, 0.13)]),
        0.346, 0.644
    )

    fresh_contact = s.mul(
        s.ramp(damage, 0.906, 1.050),
        s.invert(s.ramp(d, 0.0024, 0.0095))
    )

    steel = s.mul(
        allowed,
        s.mul(
            fresh_contact,
            s.add(0.16, s.mul(0.84, age))
        )
    )

    primer_color = s.mix(
        s.ramp(chips, 0.261, 0.722),
        (0.069, 0.082, 0.079),
        (0.251, 0.269, 0.241)
    )

    rust_color = s.mix(
        s.ramp(
            s.weighted([(patches, 0.59), (flake, 0.29), (grit, 0.12)]),
            0.303, 0.699
        ),
        (0.024, 0.006, 0.002),
        (0.236, 0.063, 0.012)
    )

    steel_color = s.mix(
        s.ramp(grit, 0.302, 0.710),
        (0.141, 0.154, 0.148),
        (0.476, 0.497, 0.472)
    )

    color = s.mix(primer, color, primer_color)
    color = s.mix(oxide, color, rust_color)
    color = s.mix(steel, color, steel_color)

    # Broken drying boundaries and wet enamel near deck level.
    wet_height = s.add(s.z, s.mul(s.sub(weather, 0.5), 0.123))

    wet = s.mul(
        s.invert(s.ramp(wet_height, 0.039, 0.293)),
        s.add(0.44, s.mul(0.56, s.ramp(patches, 0.257, 0.625)))
    )

    color = s.mix(
        s.mul(wet, 0.67), color, (0.515, 0.584, 0.552), 'MULTIPLY'
    )

    rough = s.add(0.347 if not cast else 0.403, s.mul(broad, 0.172))
    rough = s.add(rough, s.mul(0.041, chalk))
    rough = s.add(rough, s.mul(oxide, 0.177))
    rough = s.sub(rough, s.mul(steel, 0.237))
    rough = s.sub(rough, s.mul(wet, 0.253))
    rough = s.maximum(0.141, rough)

    metallic = s.add(0.007, s.mul(steel, 0.936))

    height = s.weighted([
        (fine, 0.100 if not cast else 0.201),
        (grit, 0.135 if not cast else 0.267),
        (chips, 0.059)
    ])

    height = s.sub(height, s.mul(primer, 0.403))
    height = s.sub(height, s.mul(oxide, 0.174))
    height = s.add(height, s.mul(oxide, s.mul(grit, 0.259)))
    height = s.add(height, s.mul(salt, 0.055))

    return s.finish(
        color, metallic, rough, height,
        0.00042 if cast else 0.00032, 0.30
    )


GREEN = enamel(
    "01 | Deep Atlantic green - weathered enamel",
    (0.0055, 0.0320, 0.0195),
    (0.0390, 0.1190, 0.0710),
    GREEN_WEAR
)

GREEN_DARK = enamel(
    "02 | Dark green - reinforced steel",
    (0.0045, 0.0205, 0.0140),
    (0.0240, 0.0720, 0.0460),
    DARK_WEAR, cast=True
)

YELLOW = enamel(
    "03 | Worn safety yellow - external bearing housings",
    (0.615, 0.312, 0.006),
    (0.890, 0.565, 0.054),
    YELLOW_WEAR, yellow=True
)

MOTOR = enamel(
    "04 | Graphite green - hydraulic motor casting",
    (0.0060, 0.0115, 0.0100),
    (0.0360, 0.0500, 0.0420),
    MOTOR_WEAR, cast=True, bolt_stains=False
)


def metal_surface(name, dark, light, rough,
                  polished=False, brass=False, bore=False, radial=False):
    s = Surface(name)

    old = s.noise(17.5, 3.8, 0.63, 0.21)
    pits = s.noise(174.0, 3.1, 0.68)
    grain = s.noise(907.0, 2.0, 0.58)

    if bore:
        direction = s.vector_scale(s.p, (9.0, 790.0, 9.0))
    elif polished:
        direction = s.vector_scale(s.p, (624.0, 15.0, 725.0))
    else:
        direction = s.vector_scale(s.p, (299.0, 337.0, 103.0))

    scuff = s.noise(1.0, 2.8, 0.59, 0.09, direction)

    if radial:
        dz = s.sub(s.z, AXIS_Z)
        radius = s.op(
            'SQRT',
            s.add(s.mul(s.x, s.x), s.mul(dz, dz))
        )
        phase = s.add(s.mul(radius, 12600.0), s.mul(grain, 0.69))
        turning = s.add(0.5, s.mul(0.5, s.op('SINE', phase)))
        scuff = s.weighted([(turning, 0.50), (scuff, 0.50)])

    edge = s.invert(s.ramp(s.edge_distance(), 0.0003, 0.0062))

    tone = s.ramp(
        s.weighted([(old, 0.65), (pits, 0.35)]),
        0.254, 0.739
    )

    color = s.mix(tone, dark, light)

    color = s.mix(
        s.mul(0.14, s.ramp(scuff, 0.305, 0.704)),
        color, light
    )

    oxidation = s.mul(
        s.ramp(
            s.weighted([(old, 0.68), (pits, 0.32)]),
            0.586 if not polished else 0.676, 0.755
        ),
        s.invert(s.mul(edge, 0.72))
    )

    if brass:
        oxide_color = (0.035, 0.064, 0.036)
    elif polished or bore:
        oxide_color = (0.089, 0.067, 0.039)
    else:
        oxide_color = (0.122, 0.041, 0.010)

    if bore:
        oxidation = s.mul(oxidation, 0.10)

    color = s.mix(oxidation, color, oxide_color)
    color = s.mix(s.mul(edge, 0.17), color, light)

    wet = s.invert(s.ramp(s.z, 0.041, 0.310))

    roughness = s.add(rough, s.mul(0.123, pits))
    roughness = s.add(roughness, s.mul(0.213, oxidation))
    roughness = s.sub(roughness, s.mul(0.053, wet))
    roughness = s.sub(roughness, s.mul(0.032, edge))
    roughness = s.maximum(0.117, roughness)

    metal = s.sub(0.931 if not bore else 0.815, s.mul(0.68, oxidation))

    relief = s.weighted([(grain, 0.38), (scuff, 0.34)])
    relief = s.add(relief, s.mul(0.34, oxidation))

    return s.finish(
        color, metal, roughness, relief,
        0.000061 if polished or bore else 0.000148, 0.23
    )


STEEL = metal_surface(
    "05 | Weathered plated fasteners",
    (0.071, 0.081, 0.076),
    (0.315, 0.334, 0.303),
    0.271
)

BRIGHT = metal_surface(
    "06 | Burnished net runners and entry lips",
    (0.232, 0.259, 0.247),
    (0.630, 0.661, 0.612),
    0.173, polished=True
)

DARK_STEEL = metal_surface(
    "07 | Blackened steel and tie rods",
    (0.017, 0.022, 0.021),
    (0.102, 0.116, 0.107),
    0.283
)

BRASS = metal_surface(
    "08 | Tarnished grease nipples",
    (0.157, 0.074, 0.013),
    (0.485, 0.283, 0.067),
    0.248, brass=True
)

BORE = metal_surface(
    "09 | Oil-wet machined bearing bore",
    (0.018, 0.024, 0.023),
    (0.089, 0.106, 0.098),
    0.246, bore=True
)

MACHINED = metal_surface(
    "10 | Flush turned steel seal faces",
    (0.108, 0.127, 0.125),
    (0.404, 0.435, 0.408),
    0.221, polished=True, radial=True
)


def rubber_surface(name, seal=False):
    s = Surface(name)
    cloud = s.noise(23.5, 3.0, 0.65)
    micro = s.noise(872.0, 2.5, 0.60)
    grain = s.noise(284.0, 3.0, 0.66)

    color = s.mix(
        s.ramp(cloud, 0.272, 0.709),
        (0.0028, 0.0038, 0.0035),
        (0.0165, 0.0210, 0.0185)
        if not seal else (0.0080, 0.0100, 0.0090)
    )

    rough = s.add(0.235 if seal else 0.375, s.mul(0.139, grain))
    rough = s.sub(rough, s.mul(0.055, s.invert(s.ramp(s.z, 0.0, 0.4))))
    relief = s.weighted([(micro, 0.72), (grain, 0.28)])

    return s.finish(
        color, 0.0, rough, relief,
        0.000052 if seal else 0.000124, 0.23
    )


RUBBER = rubber_surface("11 | Reinforced hydraulic hose")
SEAL = rubber_surface("12 | Oil seals and compressed gaskets", True)


def weld_surface():
    s = Surface("13 | Irregular enamelled fillet weld")
    cloud = s.noise(38.0, 3.2, 0.64, 0.17)
    grain = s.noise(443.0, 2.5, 0.68)

    phase = s.add(
        s.mul(s.a, 1010.0),
        s.add(s.mul(cloud, 5.7), s.mul(s.b, 1.21))
    )

    ripple = s.add(0.5, s.mul(0.5, s.op('SINE', phase)))
    ripple = s.mul(ripple, s.add(0.37, s.mul(0.63, grain)))

    crown = s.ramp(s.b, 0.09, 0.89)

    hot = s.ramp(
        s.weighted([(cloud, 0.77), (grain, 0.23)]),
        0.575, 0.729
    )

    oxide = s.mul(hot, s.invert(s.mul(0.47, crown)))

    color = s.mix(
        crown,
        (0.0055, 0.0160, 0.0100),
        (0.0280, 0.0820, 0.0480)
    )

    color = s.mix(s.mul(0.11, ripple), color, (0.066, 0.115, 0.075))
    color = s.mix(s.mul(0.71, oxide), color, (0.139, 0.038, 0.010))

    wet = s.invert(s.ramp(s.z, 0.031, 0.278))

    rough = s.sub(
        s.add(0.425, s.mul(grain, 0.101)),
        s.mul(wet, 0.183)
    )

    height = s.weighted([(ripple, 0.67), (grain, 0.33)])

    return s.finish(color, s.mul(0.13, hot), rough, height, 0.00031, 0.27)


WELD = weld_surface()


# ===========================================================================
# Geometry helpers
# ===========================================================================

verts = []
faces = []
face_materials = []
face_smooth = []
corner_fields = []
weld_jobs = []
triangles = 0


def field(value):
    if isinstance(value, (int, float)):
        return (float(value), FAR, FAR, FAR)

    if len(value) == 2:
        return (float(value[0]), float(value[1]), FAR, FAR)

    return tuple(float(x) for x in value)


def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, mat, smooth=False, weights=None):
    global triangles

    indices = tuple(indices)

    if len(indices) < 3 or len(set(indices)) != len(indices):
        raise ValueError("Invalid face")

    faces.append(indices)
    face_materials.append(mat)
    face_smooth.append(smooth)
    triangles += len(indices) - 2

    if weights is None:
        corner_fields.extend([(FAR, FAR, FAR, FAR)] * len(indices))
    elif isinstance(weights, (float, int)):
        corner_fields.extend([field(weights)] * len(indices))
    else:
        if len(weights) != len(indices):
            raise ValueError("Invalid corner attributes")

        corner_fields.extend(field(v) for v in weights)


def bridge(a, b, mat, smooth=False, da=FAR, db=FAR):
    if len(a) != len(b):
        raise ValueError("Mismatched profile rings")

    for i in range(len(a)):
        j = (i + 1) % len(a)

        face(
            (a[i], a[j], b[j], b[i]),
            mat, smooth, (da, da, db, db)
        )


def planar_bridge(a, b, mat, da=FAR, db=FAR):
    # Explicitly triangulate coplanar annuli using the diagonal that
    # preserves the greatest minimum triangle area. This avoids crossed
    # sectors and thin interpolation wedges at the bearing seats.

    if len(a) != len(b):
        raise ValueError("Mismatched planar rings")

    def cross2(i, j, k):
        p = verts[i]
        q = verts[j]
        r = verts[k]

        return (
            (q[0] - p[0]) * (r[2] - p[2])
            - (q[2] - p[2]) * (r[0] - p[0])
        )

    for i in range(len(a)):
        j = (i + 1) % len(a)
        v0, v1, v2, v3 = a[i], a[j], b[j], b[i]

        first = (
            cross2(v0, v1, v2),
            cross2(v0, v2, v3)
        )

        second = (
            cross2(v0, v1, v3),
            cross2(v1, v2, v3)
        )

        quality_a = (
            min(abs(first[0]), abs(first[1]))
            if first[0] * first[1] > 0.0 else -1.0
        )

        quality_b = (
            min(abs(second[0]), abs(second[1]))
            if second[0] * second[1] > 0.0 else -1.0
        )

        if max(quality_a, quality_b) < 1.0e-12:
            raise ValueError("Degenerate bearing-seat sector")

        if quality_a >= quality_b:
            face((v0, v1, v2), mat, False, (da, da, db))
            face((v0, v2, v3), mat, False, (da, db, db))
        else:
            face((v0, v1, v3), mat, False, (da, da, db))
            face((v1, v2, v3), mat, False, (da, db, db))


def signed_area(p):
    return 0.5 * sum(
        p[i][0] * p[(i + 1) % len(p)][1]
        - p[(i + 1) % len(p)][0] * p[i][1]
        for i in range(len(p))
    )


def normalized_poly(poly):
    p = [Vector((float(x), float(y))) for x, y in poly]

    if signed_area(p) < 0.0:
        p.reverse()

    return p


def inset_poly(poly, amount):
    result = []
    n = len(poly)

    for i, p in enumerate(poly):
        before = (p - poly[i - 1]).normalized()
        after = (poly[(i + 1) % n] - p).normalized()

        a = Vector((-before.y, before.x))
        b = Vector((-after.y, after.x))
        denominator = 1.0 + a.dot(b)

        if denominator < 1.0e-8:
            raise ValueError("Invalid polygon corner")

        result.append(p + (a + b) * (amount / denominator))

    return result


def safe_inset(poly, requested):
    amount = requested

    for _ in range(24):
        candidate = inset_poly(poly, amount)
        valid = signed_area(candidate) > 1.0e-10

        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            original = poly[j] - poly[i]
            reduced = candidate[j] - candidate[i]

            if reduced.dot(original) <= 1.0e-9:
                valid = False
                break

        if valid:
            return candidate, amount

        amount *= 0.77

    raise ValueError("Could not safely inset a steel profile")


def coordinate(p, t, axis):
    if axis == 'Z':
        return Vector((p[0], p[1], t))

    if axis == 'Y':
        return Vector((p[0], t, p[1]))

    return Vector((t, p[0], p[1]))


def poly_ring(poly, t, axis):
    return [vertex(coordinate(p, t, axis)) for p in poly]


def rect(x0, x1, y0, y1, clip=0.0):
    if clip <= 0.0:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    c = min(clip, (x1 - x0) * 0.42, (y1 - y0) * 0.42)

    return [
        (x0 + c, y0), (x1 - c, y0),
        (x1, y0 + c), (x1, y1 - c),
        (x1 - c, y1), (x0 + c, y1),
        (x0, y1 - c), (x0, y0 + c)
    ]


def prism(poly, lo, hi, mat, axis='Z', bevel=0.002,
          margin=0.014, cap_mat=None):
    p = normalized_poly(poly)
    bevel = min(bevel, (hi - lo) * 0.40)
    cap_mat = mat if cap_mat is None else cap_mat

    inner, bevel = safe_inset(p, bevel)

    l0 = poly_ring(inner, lo, axis)
    l1 = poly_ring(p, lo + bevel, axis)
    h1 = poly_ring(p, hi - bevel, axis)
    h0 = poly_ring(inner, hi, axis)

    bridge(l0, l1, mat, False, 0.0010, 0.0)
    bridge(h1, h0, mat, False, 0.0, 0.0010)

    thickness = hi - lo - 2.0 * bevel

    for i in range(len(p)):
        j = (i + 1) % len(p)
        length = (p[j] - p[i]).length

        face(
            (l1[i], l1[j], h1[j], h1[i]), mat, False,
            (
                (0.0, length, 0.0, thickness),
                (length, 0.0, 0.0, thickness),
                (length, 0.0, thickness, 0.0),
                (0.0, length, thickness, 0.0)
            )
        )

    if margin > 0.0001:
        cap, cap_offset = safe_inset(p, bevel + margin)

        if cap_offset <= bevel + 0.00015:
            face(tuple(reversed(l0)), cap_mat, False, FAR)
            face(h0, cap_mat, False, FAR)
            return

        lc = poly_ring(cap, lo, axis)
        hc = poly_ring(cap, hi, axis)

        protected = max(0.022, cap_offset)

        bridge(l0, lc, cap_mat, False, 0.0010, protected)
        bridge(h0, hc, cap_mat, False, 0.0010, protected)

        face(tuple(reversed(lc)), cap_mat, False, protected)
        face(hc, cap_mat, False, protected)

    else:
        face(tuple(reversed(l0)), cap_mat, False, FAR)
        face(h0, cap_mat, False, FAR)


def basis(axis):
    w = Vector(axis).normalized()
    ref = Vector((0.0, 0.0, 1.0))

    if abs(w.dot(ref)) > 0.95:
        ref = Vector((1.0, 0.0, 0.0))

    u = w.cross(ref).normalized()
    v = w.cross(u).normalized()

    return u, v, w


def circle_ring(center, axis, radius, count, phase=0.0):
    u, v, _ = basis(axis)
    c = Vector(center)

    return [
        vertex(c + radius * (
            u * cos(phase + TAU * i / count)
            + v * sin(phase + TAU * i / count)
        ))
        for i in range(count)
    ]


def lathe(origin, axis, profile, count=24, closed=False,
          phase=0.0, smooth=True, cap_material=None):
    o = Vector(origin)
    w = Vector(axis).normalized()

    rings = [
        circle_ring(o + w * row[0], w, row[1], count, phase)
        for row in profile
    ]

    segments = len(profile) if closed else len(profile) - 1

    for k in range(segments):
        j = (k + 1) % len(profile)
        row = profile[k]
        nxt = profile[j]

        dz = abs(nxt[0] - row[0])
        dr = abs(nxt[1] - row[1])
        length = math.sqrt(dz * dz + dr * dr)

        if length < 1.0e-8:
            raise ValueError("Coincident lathe profile rings")

        sm = smooth and dz > 0.000001 and dr < dz * 2.4

        start = (row[3], length + nxt[3], FAR, FAR)
        end = (length + row[3], nxt[3], FAR, FAR)

        bridge(rings[k], rings[j], row[2], sm, start, end)

    if not closed:
        m0 = profile[0][2] if cap_material is None else cap_material
        m1 = profile[-1][2] if cap_material is None else cap_material

        face(tuple(reversed(rings[0])), m0, False, FAR)
        face(rings[-1], m1, False, FAR)


def cylinder(start, end, radius, mat, count=12, smooth=True, phase=0.0):
    p = Vector(start)
    q = Vector(end)
    direction = q - p

    lathe(
        p, direction,
        [
            (0.0, radius, mat, 0.0008),
            (direction.length, radius, mat, 0.0008)
        ],
        count, False, phase, smooth
    )


def bolt(position, normal, radius=0.015, height=0.012,
         washer=True, mat=STEEL, angle=None):
    p = Vector(position)
    w = Vector(normal).normalized()
    angle = rng.uniform(0.0, pi / 3.0) if angle is None else angle

    offset = 0.0

    if washer:
        thickness = min(0.0037, radius * 0.225)

        cylinder(
            p - w * 0.00055, p + w * thickness,
            radius * 1.31, DARK_STEEL, 10, True, angle * 0.35
        )

        offset = thickness * 0.88

    chamfer = min(height * 0.23, radius * 0.175)

    lathe(
        p + w * offset, w,
        [
            (-0.0003, radius, mat, 0.0005),
            (height - chamfer, radius, mat, 0.0002),
            (height, radius - chamfer * 0.82, mat, 0.0007)
        ],
        6, False, angle, False
    )


def weld(start, end, first, second, width=0.007):
    weld_jobs.append((
        Vector(start), Vector(end),
        Vector(first).normalized(), Vector(second).normalized(), width
    ))


def build_weld(job, count):
    start, end, u, v, width = job

    along = end - start
    length = along.length
    phase = rng.uniform(0.006, 0.387)

    loops = []
    values = []

    for i in range(count + 1):
        t = i / count
        p = start + along * t
        w = width * rng.uniform(0.886, 1.106)

        if i == 0 or i == count:
            w *= rng.uniform(0.72, 0.925)

        off = rng.uniform(-0.00028, 0.00028)
        crown = rng.uniform(0.488, 0.567)

        section = [
            (-0.00065, -0.00065),
            (w, -0.00024),
            (w * crown + off, w * crown - off),
            (-0.00024, w * rng.uniform(0.91, 1.075))
        ]

        loops.append([
            vertex(p + u * a + v * b) for a, b in section
        ])

        d = phase + length * t

        values.append([
            (d, 0.00, 0.0, 1.0),
            (d, 0.06, 0.0, 1.0),
            (d, 1.00, 0.0, 1.0),
            (d, 0.04, 0.0, 1.0)
        ])

    for k in range(count):
        a = loops[k]
        b = loops[k + 1]
        wa = values[k]
        wb = values[k + 1]

        for i in range(4):
            j = (i + 1) % 4

            face(
                (a[i], a[j], b[j], b[i]), WELD, i in (1, 2),
                (wa[i], wa[j], wb[j], wb[i])
            )

    face(
        tuple(reversed(loops[0])), WELD, False,
        tuple(reversed(values[0]))
    )

    face(loops[-1], WELD, False, values[-1])


# ===========================================================================
# Deck-mounted pedestal
# ===========================================================================

prism(
    rect(-0.480, 0.480, -0.370, 0.370, 0.023),
    0.000, 0.024, GREEN, bevel=0.0032, margin=0.018
)

prism(
    rect(-0.400, 0.400, -0.342, 0.342, 0.015),
    0.022, 0.157, GREEN, bevel=0.0030, margin=0.015
)


def pedestal_cap():
    w = 0.420
    d = 0.370
    c = 0.017
    lo = 0.154
    hi = 0.180
    bevel = 0.0033

    outline = normalized_poly([
        (0.0, -d),
        (w - c, -d),
        (w, -d + c),
        (w, d - c),
        (w - c, d),
        (0.0, d),
        (-w + c, d),
        (-w, d - c),
        (-w, -d + c),
        (-w + c, -d)
    ])

    lip = inset_poly(outline, bevel)
    cap = inset_poly(outline, 0.0080)

    lower = poly_ring(lip, lo, 'Z')
    lower_side = poly_ring(outline, lo + bevel, 'Z')
    upper_side = poly_ring(outline, hi - bevel, 'Z')
    upper = poly_ring(lip, hi, 'Z')
    inner = poly_ring(cap, hi, 'Z')

    bridge(lower, lower_side, GREEN, False, 0.001, 0.0)
    bridge(upper_side, upper, GREEN, False, 0.0, 0.001)
    bridge(upper, inner, GREEN, False, 0.001, 0.023)

    n = len(outline)
    h = hi - lo - 2.0 * bevel

    for i in range(n):
        j = (i + 1) % n
        length = (outline[j] - outline[i]).length

        face(
            (lower_side[i], lower_side[j], upper_side[j], upper_side[i]),
            GREEN, False,
            (
                (0.0, length, 0.0, h),
                (length, 0.0, 0.0, h),
                (length, 0.0, h, 0.0),
                (0.0, length, h, 0.0)
            )
        )

    face(tuple(reversed(lower)), GREEN, False, FAR)

    pattern = [
        (0.375, -0.226),
        (0.396, -0.226),
        (0.410, -0.226),
        (0.410, 0.226),
        (0.396, 0.226),
        (0.375, 0.226)
    ]

    for sign in (1.0, -1.0):
        if sign > 0:
            outer_section = [inner[i] for i in (0, 1, 2, 3, 4, 5)]
        else:
            outer_section = [inner[i] for i in (5, 6, 7, 8, 9, 0)]

        pocket = [(sign * x, sign * y) for x, y in pattern]

        rim = poly_ring(pocket, hi, 'Z')
        floor = poly_ring(pocket, 0.1715, 'Z')

        bridge(outer_section, rim, GREEN, False, 0.023, 0.018)
        bridge(rim, floor, GREEN_DARK, False, 0.001, 0.004)
        face(floor, GREEN_DARK, False, FAR)


pedestal_cap()

for z, vertical in ((0.024, 1.0), (0.154, -1.0)):
    for sign in (-1.0, 1.0):
        weld(
            (-0.383, sign * 0.342, z),
            (0.383, sign * 0.342, z),
            (0, sign, 0), (0, 0, vertical), 0.0075
        )

        weld(
            (sign * 0.400, -0.325, z),
            (sign * 0.400, 0.325, z),
            (sign, 0, 0), (0, 0, vertical), 0.0072
        )

# Six deck anchors with seated washers and exposed stud ends.
for sx in (-1.0, 1.0):
    for y in (-0.294, 0.0, 0.294):
        x = sx * 0.447

        bolt(
            (x, y, 0.024), (0, 0, 1),
            0.0185, 0.0148, True, STEEL
        )

        cylinder(
            (x, y, 0.0413), (x, y, 0.0466),
            0.0101, DARK_STEEL, 10
        )

# Front maintenance cover and drain plug.
prism(
    rect(-0.218, 0.218, 0.041, 0.139, 0.012),
    -0.3455, -0.3412, SEAL, 'Y', 0.0008, 0.0
)

prism(
    rect(-0.214, 0.214, 0.044, 0.136, 0.010),
    -0.3530, -0.3450, GREEN_DARK, 'Y', 0.0016, 0.009
)

for x in (-0.193, 0.0, 0.193):
    for z in (0.062, 0.118):
        bolt(
            (x, -0.353, z), (0, -1, 0),
            0.0077, 0.0058, False, STEEL
        )

cylinder(
    (0.305, -0.340, 0.065), (0.305, -0.347, 0.065),
    0.023, DARK_STEEL, 12
)

bolt(
    (0.305, -0.347, 0.065), (0, -1, 0),
    0.016, 0.009, False, STEEL
)

# Recessed net runners, including their fasteners, stay below Z = 0.180.
for sx in (-1.0, 1.0):
    xc = sx * 0.3925

    prism(
        rect(xc - 0.0165, xc + 0.0165, -0.224, 0.224, 0.007),
        0.1713, 0.1778, BRIGHT, 'Z', 0.0016, 0.004
    )

    for y in (-0.192, 0.192):
        bolt(
            (xc, y, 0.17775), (0, 0, 1),
            0.0069, 0.00215, False, DARK_STEEL
        )


# ===========================================================================
# Rounded pierced uprights and integrated open bearing housings
# ===========================================================================

def bearing_ring(sign, axial, radius):
    y = sign * (INNER + axial)

    return [
        vertex((
            radius * cos(RING_PHASE + TAU * i / RING_SEGMENTS),
            y,
            AXIS_Z + radius * sin(RING_PHASE + TAU * i / RING_SEGMENTS)
        ))
        for i in range(RING_SEGMENTS)
    ]


def arch_outline(inset):
    radius = ARCH_RADIUS - inset
    bottom = 0.199 + inset
    result = []

    bottom_index = 3 * RING_SEGMENTS // 4

    for i in range(RING_SEGMENTS):
        base_angle = TAU * i / RING_SEGMENTS

        # The crown apex and the bottom corners are exact. Around the
        # bearing equator the outer contour follows the phase of the seat.
        a = base_angle + RING_PHASE * cos(base_angle) ** 4

        dx = cos(a)
        dz = sin(a)

        if i == bottom_index:
            x = 0.0
            z = bottom

        elif i == bottom_index - 1:
            x = -radius
            z = bottom

        elif i == bottom_index + 1:
            x = radius
            z = bottom

        else:
            side_t = radius / max(abs(dx), 1.0e-10)
            side_z = AXIS_Z + dz * side_t

            if dz > 0.0 and side_z >= ARCH_CENTRE_Z:
                offset = ARCH_CENTRE_Z - AXIS_Z
                radicand = radius * radius - offset * offset * dx * dx
                t = offset * dz + math.sqrt(max(0.0, radicand))

                x = dx * t
                z = AXIS_Z + dz * t
            else:
                x = radius if dx > 0.0 else -radius
                z = max(bottom, side_z)

        result.append(Vector((x, z)))

    return result


def bearing_profile(sign):
    # Profile starts on the flush inboard seat. A narrow gasket separates
    # the turned steel ring from the painted upright. All inboard face
    # positions are exactly coplanar with the plate face.

    inner_profile = [
        (0.0000, 0.0930, SEAL,       0.0005),
        (0.0000, 0.0905, MACHINED,  0.0004),
        (0.0000, 0.0760, SEAL,       0.0004),
        (0.0000, 0.0735, BRIGHT,     0.0003),
        (0.0000, 0.0705, BRIGHT,     0.0003),
        (0.0025, BORE_MESH_RADIUS, BORE, 0.0008),
        (0.0090, BORE_MESH_RADIUS, BORE, 0.0050),
    ]

    if sign < 0.0:
        exterior = [
            (0.0680, BORE_MESH_RADIUS, BORE,   0.0040),
            (0.0740, BORE_MESH_RADIUS, BRIGHT, 0.0005),
            (0.0780, 0.0720, BRIGHT,     0.0004),
            (0.0780, 0.0780, BRIGHT,     0.0002),
            (0.0750, 0.0800, SEAL,       0.0004),
            (0.0750, 0.0850, SEAL,       0.0010),
            (0.0780, 0.0870, YELLOW,     0.0003),
            (0.0780, 0.1180, YELLOW,     0.0006),
            (0.0740, 0.1230, YELLOW,     0.0000),
            (0.0590, 0.1230, YELLOW,     0.0000),
            (0.0550, 0.1190, GREEN,      0.0010),
        ]

    else:
        # The hollow-shaft motor and rear carrier share the bore wall.
        exterior = [
            (0.2080, BORE_MESH_RADIUS, BORE,   0.0060),
            (0.2250, BORE_MESH_RADIUS, BRIGHT, 0.0004),
            (0.2290, 0.0720, BRIGHT,     0.0002),
            (0.2290, 0.0790, SEAL,       0.0004),
            (0.2260, 0.0820, YELLOW,     0.0004),
            (0.2260, 0.0910, YELLOW,     0.0005),
            (0.2220, 0.0950, GREEN_DARK, 0.0010),
            (0.2220, 0.1200, GREEN_DARK, 0.0005),
            (0.2180, 0.1250, GREEN_DARK, 0.0002),
            (0.2000, 0.1250, GREEN_DARK, 0.0000),
            (0.1960, 0.1220, GREEN_DARK, 0.0010),
            (0.1960, 0.1090, MOTOR,      0.0015),
            (0.1900, 0.1090, MOTOR,      0.0015),
            (0.1860, 0.1060, DARK_STEEL, 0.0010),
            (0.1780, 0.1060, MOTOR,      0.0010),
            (0.1750, 0.1090, MOTOR,      0.0010),
            (0.1150, 0.1090, MOTOR,      0.0010),
            (0.1110, 0.1050, DARK_STEEL, 0.0010),
            (0.1050, 0.1050, GREEN_DARK, 0.0010),
            (0.1050, 0.1230, GREEN_DARK, 0.0006),
            (0.1010, 0.1270, GREEN_DARK, 0.0000),
            (0.0870, 0.1270, GREEN_DARK, 0.0000),
            (0.0830, 0.1230, DARK_STEEL, 0.0005),
            (0.0800, 0.1190, YELLOW,     0.0002),
            (0.0760, 0.1230, YELLOW,     0.0000),
            (0.0590, 0.1230, YELLOW,     0.0000),
            (0.0550, 0.1190, GREEN,      0.0010),
        ]

    return inner_profile + exterior


def upright(sign):
    y_inner = sign * INNER
    y_outer = sign * OUTER
    bevel = 0.0038

    outline = arch_outline(0.0)
    lip = arch_outline(bevel)
    margin = arch_outline(0.0120)

    r0 = poly_ring(lip, y_inner, 'Y')
    r1 = poly_ring(outline, sign * (INNER + bevel), 'Y')
    r2 = poly_ring(outline, sign * (OUTER - bevel), 'Y')
    r3 = poly_ring(lip, y_outer, 'Y')

    c0 = poly_ring(margin, y_inner, 'Y')
    c1 = poly_ring(margin, y_outer, 'Y')

    bridge(r0, r1, GREEN, False, 0.001, 0.0)
    bridge(r2, r3, GREEN, False, 0.0, 0.001)

    planar_bridge(r0, c0, GREEN, 0.001, 0.022)
    planar_bridge(r3, c1, GREEN, 0.001, 0.022)

    n = RING_SEGMENTS
    t = THICKNESS - 2.0 * bevel
    bottom_index = 3 * n // 4

    for i in range(n):
        j = (i + 1) % n
        length = (outline[j] - outline[i]).length

        left = FAR
        right = FAR

        if i == bottom_index - 2:
            left, right = length, 0.0
        elif i == bottom_index - 1:
            left, right = 0.0, length
        elif i == bottom_index:
            left, right = length, 0.0
        elif i == bottom_index + 1:
            left, right = 0.0, length

        smooth = i not in (bottom_index - 1, bottom_index)

        face(
            (r1[i], r1[j], r2[j], r2[i]), GREEN, smooth,
            (
                (left, FAR, 0.0, t),
                (right, FAR, 0.0, t),
                (right, FAR, t, 0.0),
                (left, FAR, t, 0.0)
            )
        )

    profile = bearing_profile(sign)

    rings = [
        bearing_ring(sign, row[0], row[1])
        for row in profile
    ]

    # A concentric transition isolates the seal from the long radial
    # sectors of the lower upright. All vertices share the face plane.
    transition = bearing_ring(sign, 0.0, 0.1110)

    planar_bridge(c0, transition, GREEN, 0.022, 0.032)
    planar_bridge(transition, rings[0], GREEN, 0.032, 0.026)
    planar_bridge(c1, rings[-1], GREEN, 0.022, 0.024)

    for k in range(len(profile) - 1):
        row = profile[k]
        nxt = profile[k + 1]

        axial_length = abs(nxt[0] - row[0])
        radial_length = abs(nxt[1] - row[1])

        length = math.sqrt(
            axial_length * axial_length + radial_length * radial_length
        )

        if length < 1.0e-9:
            raise ValueError("Duplicate bearing profile ring")

        start = (row[3], length + nxt[3], FAR, FAR)
        end = (length + row[3], nxt[3], FAR, FAR)

        if axial_length < 0.0000001:
            planar_bridge(
                rings[k], rings[k + 1], row[2], start, end
            )
        else:
            sm = radial_length < axial_length * 2.4

            bridge(
                rings[k], rings[k + 1], row[2], sm, start, end
            )


# ===========================================================================
# Foot plates and transverse welded knees
# ===========================================================================

for sign in (-1.0, 1.0):
    cy = sign * CENTRE

    foot_lo = min(sign * 0.3055, sign * 0.3695)
    foot_hi = max(sign * 0.3055, sign * 0.3695)

    prism(
        rect(-0.394, 0.394, foot_lo, foot_hi, 0.010),
        0.1792, 0.201, GREEN_DARK, 'Z', 0.0026, 0.010
    )

    upright(sign)

    for side in (-1.0, 1.0):
        bolt(
            (side * 0.365, cy, 0.201), (0, 0, 1),
            0.0148, 0.012, True, STEEL
        )

        knee = [
            (side * 0.133, 0.200),
            (side * 0.337, 0.200),
            (side * 0.337, 0.226),
            (side * 0.157, 0.561),
            (side * 0.133, 0.561)
        ]

        prism(
            knee, cy - 0.012, cy + 0.012,
            GREEN, 'Y', 0.0021, 0.0075
        )

        for sy in (-1.0, 1.0):
            y = cy + sy * 0.012

            weld(
                (side * 0.135, y, 0.205),
                (side * 0.135, y, 0.554),
                (side, 0, 0), (0, sy, 0), 0.0080
            )

            weld(
                (side * 0.138, y, 0.201),
                (side * 0.331, y, 0.201),
                (0, sy, 0), (0, 0, 1), 0.0074
            )

    # The shallow inner toes are entirely outside the drum envelope.
    weld(
        (-0.129, sign * INNER, 0.201),
        (0.129, sign * INNER, 0.201),
        (0, -sign, 0), (0, 0, 1), 0.0040
    )

    weld(
        (-0.129, sign * OUTER, 0.201),
        (0.129, sign * OUTER, 0.201),
        (0, sign, 0), (0, 0, 1), 0.0036
    )

    # Side return fillets joining foot plates to the pedestal top.
    for side in (-1.0, 1.0):
        weld(
            (side * 0.394, sign * 0.316, 0.180),
            (side * 0.394, sign * 0.359, 0.180),
            (side, 0, 0), (0, 0, 1), 0.0047
        )


# ===========================================================================
# External bearing hardware
# ===========================================================================

for i in range(8):
    a = TAU * i / 8.0 + pi / 8.0

    bolt(
        (
            0.1045 * cos(a),
            -(INNER + 0.078),
            AXIS_Z + 0.1045 * sin(a)
        ),
        (0, -1, 0), 0.0088, 0.0074, True, STEEL
    )

# Brass grease nipples threaded into the housing crowns.
for sign in (-1.0, 1.0):
    p = Vector((0.0, sign * 0.3765, 0.9615))

    cylinder(
        p, p + Vector((0, 0, 0.0088)),
        0.0090, BRASS, 6, False, pi / 6.0
    )

    lathe(
        p, (0, 0, 1),
        [
            (0.0070, 0.0064, BRASS, 0.0005),
            (0.0110, 0.0064, BRASS, 0.0005),
            (0.0140, 0.0040, BRASS, 0.0004),
            (0.0185, 0.0043, BRASS, 0.0003),
            (0.0220, 0.0064, STEEL, 0.0002),
            (0.0255, 0.0056, STEEL, 0.0003),
            (0.0275, 0.0036, STEEL, 0.0002)
        ], 8, False
    )


# ===========================================================================
# Rear hydraulic motor
# ===========================================================================

for i in range(6):
    a = pi / 6.0 + i * pi / 3.0
    x = 0.1150 * cos(a)
    z = AXIS_Z + 0.1150 * sin(a)

    cylinder(
        (x, 0.4135, z), (x, 0.5075, z),
        0.0064, DARK_STEEL, 8
    )

    bolt(
        (x, 0.532, z), (0, 1, 0),
        0.0088, 0.0077, True, STEEL
    )

# Cast pressure and return port boss, seated into the motor barrel.
prism(
    rect(0.420, 0.493, 0.789, 0.891, 0.008),
    0.093, 0.141, MOTOR, 'X', 0.0030, 0.008
)


# ===========================================================================
# Hydraulic plumbing
# ===========================================================================

def crimp(origin, direction, length, radius, phase):
    p = Vector(origin)
    w = Vector(direction).normalized()

    cylinder(
        p - w * 0.001, p + w * (length * 0.346),
        radius * 1.315, STEEL, 6, False, phase
    )

    rows = [
        (length * 0.315, radius * 1.03, DARK_STEEL, 0.0004),
        (length * 0.390, radius * 1.03, STEEL,      0.0005),
        (length * 0.435, radius * 1.23, STEEL,      0.0002),
        (length * 0.560, radius * 1.23, STEEL,      0.0003),
        (length * 0.590, radius * 1.15, DARK_STEEL, 0.0002),
        (length * 0.640, radius * 1.15, STEEL,      0.0003),
        (length * 0.675, radius * 1.23, STEEL,      0.0003),
        (length * 0.930, radius * 1.23, STEEL,      0.0005),
        (length,         radius * 1.11, STEEL,      0.0003)
    ]

    lathe(p, w, rows, 10, False, phase)

    return p + w * (length - 0.001)


def bezier(a, b, c, d, t):
    u = 1.0 - t

    return (
        a * (u ** 3)
        + b * (3.0 * u * u * t)
        + c * (3.0 * u * t * t)
        + d * (t ** 3)
    )


def tube(points, radius, mat, sides=12,
         first_tangent=None, last_tangent=None):
    tangents = []

    for i in range(len(points)):
        if i == 0:
            tangent = (
                Vector(first_tangent)
                if first_tangent is not None
                else points[1] - points[0]
            )
        elif i == len(points) - 1:
            tangent = (
                Vector(last_tangent)
                if last_tangent is not None
                else points[-1] - points[-2]
            )
        else:
            tangent = points[i + 1] - points[i - 1]

        tangents.append(tangent.normalized())

    u, v, _ = basis(tangents[0])
    loops = []

    for i, p in enumerate(points):
        tangent = tangents[i]

        if i > 0:
            rotation = tangents[i - 1].rotation_difference(tangent)
            u = rotation @ u
            u = (u - tangent * u.dot(tangent)).normalized()
            v = tangent.cross(u).normalized()

        r = radius * (1.0 + 0.0035 * sin(i * 0.71))

        loops.append([
            vertex(p + r * (
                u * cos(TAU * j / sides)
                + v * sin(TAU * j / sides)
            ))
            for j in range(sides)
        ])

    for a, b in zip(loops[:-1], loops[1:]):
        bridge(a, b, mat, True)

    face(tuple(reversed(loops[0])), mat)
    face(loops[-1], mat)


# Bolted rear-wall manifold connecting to the under-deck hydraulics.
prism(
    rect(0.198, 0.382, 0.028, 0.152, 0.011),
    0.3415, 0.3530, DARK_STEEL, 'Y', 0.0020, 0.009
)

prism(
    rect(0.207, 0.373, 0.036, 0.152, 0.009),
    0.3525, 0.4070, GREEN_DARK, 'Y', 0.0026, 0.009
)

for x in (0.221, 0.359):
    for z in (0.052, 0.136):
        bolt(
            (x, 0.407, z), (0, 1, 0),
            0.0070, 0.0056, False, STEEL
        )

hose_specs = [
    {
        "motor_z": 0.812,
        "motor_y": 0.451,
        "base_x": 0.251,
        "base_y": 0.381,
        "radius": 0.0158,
        "middle": (0.304, 0.432, 0.586),
        "first": (0.320, 0.451, 0.812),
        "second": (0.320, 0.454, 0.727),
        "third": (0.284, 0.406, 0.446),
        "fourth": (0.251, 0.381, 0.348),
        "length": 0.065
    },
    {
        "motor_z": 0.868,
        "motor_y": 0.460,
        "base_x": 0.331,
        "base_y": 0.381,
        "radius": 0.0178,
        "middle": (0.408, 0.462, 0.594),
        "first": (0.370, 0.460, 0.868),
        "second": (0.426, 0.484, 0.780),
        "third": (0.390, 0.425, 0.421),
        "fourth": (0.331, 0.381, 0.336),
        "length": 0.074
    }
]

for spec in hose_specs:
    radius = spec["radius"]

    start = crimp(
        (0.141, spec["motor_y"], spec["motor_z"]),
        (1, 0, 0), spec["length"], radius, rng.random()
    )

    end = crimp(
        (spec["base_x"], spec["base_y"], 0.152),
        (0, 0, 1), 0.071, radius, rng.random()
    )

    middle = Vector(spec["middle"])
    c1 = Vector(spec["first"])
    c2 = Vector(spec["second"])
    c3 = Vector(spec["third"])
    c4 = Vector(spec["fourth"])

    tangent = (c3 - c2).normalized()
    c2 = middle - tangent * (middle - c2).length
    c3 = middle + tangent * (c3 - middle).length

    points = [
        bezier(start, c1, c2, middle, i / 12.0)
        for i in range(13)
    ]

    points.extend(
        bezier(middle, c3, c4, end, i / 13.0)
        for i in range(1, 14)
    )

    tube(
        points, radius, RUBBER, 12,
        first_tangent=(1, 0, 0),
        last_tangent=(0, 0, -1)
    )


# ===========================================================================
# Allocate remaining silhouette geometry to the welded fillets
# ===========================================================================

TARGET = 14928
remaining = TARGET - triangles
minimum = len(weld_jobs) * 12

if remaining < minimum:
    raise RuntimeError(
        "Insufficient triangle budget for closed welds: "
        + str(triangles)
    )

lengths = [(job[1] - job[0]).length for job in weld_jobs]
total_length = sum(lengths)

available_segments = (remaining - len(weld_jobs) * 4) // 8
allocation = [1] * len(weld_jobs)
additional = available_segments - len(weld_jobs)

if additional > 0:
    ideal = [additional * length / total_length for length in lengths]
    extra = [int(value) for value in ideal]

    allocation = [1 + value for value in extra]
    unassigned = additional - sum(extra)

    order = sorted(
        range(len(ideal)),
        key=lambda i: ideal[i] - extra[i],
        reverse=True
    )

    for i in order[:unassigned]:
        allocation[i] += 1

for job, count in zip(weld_jobs, allocation):
    build_weld(job, count)


# ===========================================================================
# Dimensional and clearance validation
# ===========================================================================

if triangles > LIMIT:
    raise RuntimeError("Triangle budget exceeded")

epsilon = 0.000001

for x, y, z in verts:
    if z < -epsilon:
        raise RuntimeError("Geometry below the deck mounting plane")

    if z > 1.0 + epsilon:
        raise RuntimeError("Geometry exceeds the specified overall height")

    if z > 0.180 + epsilon and abs(y) < CLEARANCE - epsilon:
        raise RuntimeError(
            "Drum clearance violation at "
            + str((round(x, 6), round(y, 6), round(z, 6)))
        )

    if z > 0.690:
        bore_distance = math.sqrt(x * x + (z - AXIS_Z) ** 2)

        if bore_distance < BORE_RADIUS - epsilon:
            raise RuntimeError("Geometry intrudes into the bearing bore")

for indices in faces:
    points = [verts[index] for index in indices]

    if max(p[2] for p in points) > 0.180 + epsilon:
        ys = [p[1] for p in points]

        if min(ys) < -CLEARANCE and max(ys) > CLEARANCE:
            raise RuntimeError("Surface crosses the drum envelope")


def minimum_axis_distance(p, q):
    ax = p[0]
    az = p[2] - AXIS_Z

    dx = q[0] - ax
    dz = q[2] - p[2]

    length_squared = dx * dx + dz * dz

    if length_squared < 1.0e-20:
        return math.sqrt(ax * ax + az * az)

    t = -(ax * dx + az * dz) / length_squared
    t = max(0.0, min(1.0, t))

    x = ax + dx * t
    z = az + dz * t

    return math.sqrt(x * x + z * z)


# Check actual polygon edges against the clear cylindrical bore.
for indices in faces:
    for i, index in enumerate(indices):
        p = verts[index]
        q = verts[indices[(i + 1) % len(indices)]]

        if max(p[2], q[2]) < AXIS_Z - BORE_RADIUS:
            continue

        if min(p[2], q[2]) > AXIS_Z + BORE_RADIUS:
            continue

        if minimum_axis_distance(p, q) < BORE_RADIUS - epsilon:
            raise RuntimeError("A mesh edge crosses the clear bearing bore")


# ===========================================================================
# Assemble one mesh and verify every closed shell
# ===========================================================================

mesh = bpy.data.meshes.new("NetWinchFrame")
mesh.from_pydata(verts, [], faces)
mesh.update()

for mat in MATERIALS:
    mesh.materials.append(mat)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_materials[i]
    polygon.use_smooth = face_smooth[i]

if len(corner_fields) != len(mesh.loops):
    raise RuntimeError("Corner attribute count does not match topology")

fabrication = mesh.color_attributes.new(
    name="Fabrication", type='FLOAT_COLOR', domain='CORNER'
)

for item, values in zip(fabrication.data, corner_fields):
    item.color = values

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError("Non-manifold edge in fabricated steel assembly")

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

unvisited = set(bm.faces)
shell_count = 0

while unvisited:
    seed = unvisited.pop()
    stack = [seed]
    shell = [seed]

    while stack:
        current = stack.pop()

        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    stack.append(neighbour)
                    shell.append(neighbour)

    origin = shell[0].verts[0].co.copy()
    signed_volume = 0.0

    for f in shell:
        points = [v.co - origin for v in f.verts]
        a = points[0]

        for k in range(1, len(points) - 1):
            signed_volume += a.dot(
                points[k].cross(points[k + 1])
            ) / 6.0

    if abs(signed_volume) < 1.0e-13:
        bm.free()
        raise RuntimeError("Zero-volume component in winch frame")

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=shell)

    shell_count += 1

bm.normal_update()

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        edge.smooth = False
        continue

    a, b = edge.link_faces
    alignment = a.normal.dot(b.normal)

    # Coplanar subdivisions share shading across their diagonals.
    # Cylinder walls remain smooth and machined shoulders stay crisp.
    if alignment > 0.999999:
        edge.smooth = True
    elif not a.smooth or not b.smooth:
        edge.smooth = False
    elif a.material_index != b.material_index:
        edge.smooth = False
    else:
        edge.smooth = alignment > 0.78

for f in bm.faces:
    if f.calc_area() < 1.0e-12:
        bm.free()
        raise RuntimeError("Degenerate surface in assembled mesh")

    # Check the orientation of exposed, planar inner bearing surfaces.
    coordinates = [v.co for v in f.verts]

    if min(p.z for p in coordinates) > 0.690:
        for sign in (-1.0, 1.0):
            if all(
                abs(p.y - sign * INNER) < 0.0000005
                for p in coordinates
            ):
                if f.normal.y * sign > -0.999:
                    bm.free()
                    raise RuntimeError("Incorrect inner bearing face normal")

if any(not edge.is_contiguous for edge in bm.edges):
    bm.free()
    raise RuntimeError("Inconsistent face winding")

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final mesh exceeds the 15000 triangle limit")

if mesh.color_attributes.get("Fabrication") is None:
    raise RuntimeError("Missing fabrication material attributes")

if any(
    not math.isfinite(component)
    for v in mesh.vertices
    for component in v.co
):
    raise RuntimeError("Non-finite vertex coordinate")

obj = bpy.data.objects.new("NetWinchFrame", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = len(mesh.loop_triangles)
obj["closed_shell_count"] = shell_count
obj["bearing_axis_height_m"] = AXIS_Z
obj["bearing_clear_bore_m"] = 2.0 * BORE_RADIUS
obj["upright_width_m"] = 0.270
obj["upright_thickness_m"] = THICKNESS
obj["upright_inner_face_offset_m"] = INNER
obj["upright_outer_face_offset_m"] = OUTER
obj["upright_center_spacing_m"] = 2.0 * CENTRE
obj["upright_clear_spacing_m"] = 2.0 * INNER
obj["drum_clearance_half_width_m"] = CLEARANCE
obj["drum_clearance_width_m"] = 2.0 * CLEARANCE
obj["flush_inner_seal_faces"] = True
obj["base_width_m"] = 0.960
obj["base_depth_m"] = 0.740
obj["base_height_m"] = 0.180
obj["overall_height_m"] = 1.000

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
