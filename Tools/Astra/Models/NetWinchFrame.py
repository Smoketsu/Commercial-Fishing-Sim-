import bpy
import bmesh
import math
import random
from mathutils import Vector

# NetWinchFrame
# Blender 5.3, metres, Z up, front -Y.
# Deck mounting plane at Z = 0.
# Upright inner faces at +/-0.310 m.
# Upright outer faces at +/-0.365 m.
# Clear drum envelope between Y = -0.305 and Y = +0.305.
# Bearing bores are 136 mm across at Z = 0.840 m.
# The hydraulic motor has a shallow closed outboard cover.
# One mesh containing closed fabricated components.
# No UVs, lights, cameras, external resources or modifiers.

random.seed(728431)
rng = random.Random(728431)
cover_rng = random.Random(930271)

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
MOTOR_END = 0.539
COVER_LIMIT = MOTOR_END + 0.012

BORE_MESH_RADIUS = BORE_RADIUS / cos(pi / RING_SEGMENTS)
RING_PHASE = 0.37 * TAU / RING_SEGMENTS


# ===========================================================================
# Procedural surface construction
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
        n.location = ((i % 24) * 185 - 3900, -(i // 24) * 230)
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

    def square(self, a):
        return self.mul(a, a)

    def clamp(self, a):
        return self.minimum(1.0, self.maximum(0.0, a))

    def length2(self, x, y):
        return self.op('SQRT', self.add(self.square(x), self.square(y)))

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

    def band(self, value, lo, hi, feather):
        return self.mul(
            self.ramp(value, lo - feather, lo),
            self.invert(self.ramp(value, hi, hi + feather))
        )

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

    def vector(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.connect(x, n.inputs[0])
        self.connect(y, n.inputs[1])
        self.connect(z, n.inputs[2])
        return n.outputs[0]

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

    def directional(self, scale, offset=(0.0, 0.0, 0.0),
                    detail=3.0, distortion=0.12):
        p = self.vector_scale(self.p, scale)
        p = self.vector_op('ADD', p, offset)
        return self.noise(1.0, detail, 0.63, distortion, p)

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

    def patch(self, centre, radii, strength=1.0):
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

        self.out.location = (1500, 420)
        self.bsdf.location = (1130, 420)
        return self.index


# ===========================================================================
# Localized fabrication wear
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
    (( 0.250, -0.348, 0.387), (0.029, 0.015, 0.050), 0.83),
    ((-0.177, -0.349, 0.520), (0.021, 0.013, 0.041), 0.94),
    (( 0.408, -0.225, 0.178), (0.027, 0.067, 0.012), 0.91),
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
    ((-0.083, -0.386, 0.928), (0.044, 0.018, 0.040), 1.18),
    (( 0.113, -0.375, 0.866), (0.019, 0.016, 0.055), 1.06),
    ((-0.029, -0.386, 0.722), (0.057, 0.015, 0.020), 1.04),
    (( 0.050, -0.387, 0.904), (0.025, 0.011, 0.019), 0.89),
    ((-0.111,  0.376, 0.795), (0.017, 0.016, 0.033), 0.99),
    (( 0.018,  0.376, 0.961), (0.046, 0.021, 0.018), 0.93),
    (( 0.079,  0.535, 0.881), (0.018, 0.011, 0.029), 0.91),
    (( 0.064, -0.387, 0.739), (0.027, 0.013, 0.017), 0.90),
    ((-0.117, -0.381, 0.814), (0.014, 0.018, 0.030), 0.98),
    (( 0.008, -0.380, 0.961), (0.030, 0.019, 0.012), 0.94),
]

MOTOR_WEAR = [
    (( 0.137, 0.450, 0.891), (0.021, 0.041, 0.013), 0.95),
    (( 0.139, 0.429, 0.798), (0.015, 0.024, 0.022), 0.88),
    ((-0.107, 0.471, 0.816), (0.019, 0.029, 0.031), 0.77),
]

COVER_WEAR = [
    ((-0.072, 0.542, 0.889), (0.024, 0.012, 0.028), 1.14),
    (( 0.082, 0.542, 0.814), (0.016, 0.011, 0.035), 1.03),
    ((-0.025, 0.541, 0.757), (0.037, 0.012, 0.014), 1.10),
    (( 0.026, 0.544, 0.905), (0.027, 0.009, 0.012), 0.91),
    (( 0.008, 0.547, 0.784), (0.018, 0.009, 0.015), 0.96),
]


# ===========================================================================
# Localized gravity-driven staining
# ===========================================================================

def bolt_runoff(s, rain, fine_rain):
    wander = s.directional(
        (19.0, 27.0, 13.0), (0.31, 1.47, -0.82), 2.2
    )
    drift = s.mul(s.sub(wander, 0.5), 0.0092)
    flowing_x = s.add(s.x, drift)

    front = s.invert(s.ramp(s.y, -0.359, -0.325))
    rear = s.ramp(s.y, 0.325, 0.359)

    def drip(x, z, length, width, strength, lean=0.0):
        fall = s.sub(z, s.z)

        active = s.mul(
            s.ramp(fall, 0.001, 0.008),
            s.invert(s.ramp(fall, length * 0.41, length))
        )

        taper = s.mul(
            width,
            s.sub(1.0, s.mul(0.63, s.ramp(fall, 0.0, length)))
        )

        centerline = s.add(x, s.mul(fall, lean))
        dx = s.absolute(s.sub(flowing_x, centerline))

        core = s.invert(s.ramp(dx, s.mul(taper, 0.10), taper))
        stain = s.invert(
            s.ramp(dx, s.mul(taper, 0.71), s.mul(taper, 2.15))
        )
        streak = s.maximum(core, s.mul(0.27, stain))

        return s.mul(strength, s.mul(active, streak))

    front_tracks = [
        drip(-0.09655, 0.80001, 0.238, 0.0107, 0.91, -0.011),
        drip(-0.03999, 0.74345, 0.139, 0.0048, 0.64, 0.008),
        drip( 0.03999, 0.74345, 0.325, 0.0085, 1.00, 0.018),
        drip( 0.04600, 0.72400, 0.201, 0.0033, 0.70, 0.008),
        drip( 0.09655, 0.80001, 0.107, 0.0067, 0.63, -0.009),
        drip(-0.09655, 0.87999, 0.072, 0.0051, 0.70),
        drip( 0.03999, 0.93655, 0.054, 0.0043, 0.77),
        drip(-0.19300, 0.11800, 0.080, 0.0072, 0.86),
        drip( 0.00000, 0.11800, 0.064, 0.0045, 0.68),
        drip( 0.19300, 0.06200, 0.039, 0.0083, 0.91),
        drip( 0.30500, 0.06500, 0.045, 0.0120, 0.96),
    ]

    rear_tracks = [
        drip(-0.09959, 0.78250, 0.180, 0.0080, 0.82),
        drip( 0.00000, 0.72500, 0.245, 0.0098, 0.93, -0.016),
        drip( 0.09959, 0.78250, 0.123, 0.0065, 0.72),
        drip( 0.22100, 0.13600, 0.102, 0.0068, 0.93),
        drip( 0.35900, 0.13600, 0.087, 0.0081, 0.80),
    ]

    tracks = s.maximum(
        s.mul(front, s.union(front_tracks)),
        s.mul(rear, s.union(rear_tracks))
    )

    variation = s.add(
        0.37,
        s.mul(
            0.63,
            s.ramp(
                s.weighted([(rain, 0.69), (fine_rain, 0.31)]),
                0.295, 0.657
            )
        )
    )
    return s.mul(tracks, variation)


# ===========================================================================
# Worked deck surface
# ===========================================================================

def deck_wear(s, broad, weather, patches, flake, chips, grit):
    top = s.band(s.z, 0.17995, 0.18005, 0.00016)

    x = s.x
    y = s.y
    ax = s.absolute(x)
    ay = s.absolute(y)

    granular = s.weighted([
        (patches, 0.34), (flake, 0.31),
        (chips, 0.25), (grit, 0.10)
    ])

    coarse = s.directional(
        (13.1, 16.4, 5.7), (3.63, -7.27, 1.41), 3.4, 0.35
    )
    broken = s.directional(
        (64.0, 49.0, 11.0), (-4.32, 2.67, 0.33), 3.8, 0.29
    )
    debris = s.directional(
        (193.0, 171.0, 21.0), (1.81, -2.57, 4.19), 2.7, 0.18
    )

    # Each dragging pass has its own local coordinates. The damage follows
    # changing pressure, individual strand tracks and breaks in contact.
    def drag(cx, cy, angle, half_length, width, curve, seed, strength):
        dx = s.sub(x, cx)
        dy = s.sub(y, cy)

        u = s.add(
            s.mul(dx, cos(angle)),
            s.mul(dy, sin(angle))
        )
        v = s.sub(
            s.mul(dy, cos(angle)),
            s.mul(dx, sin(angle))
        )
        t = s.mul(u, 1.0 / half_length)

        trajectory = s.add(
            s.mul(s.square(t), curve),
            s.mul(
                s.op('SINE', s.add(s.mul(t, 2.7), seed)),
                width * 0.125
            )
        )

        wander = s.add(
            s.mul(s.sub(coarse, 0.5), width * 0.36),
            s.mul(s.sub(broken, 0.5), width * 0.095)
        )

        v = s.sub(v, s.add(trajectory, wander))

        taper = s.invert(
            s.ramp(
                s.add(
                    s.absolute(t),
                    s.mul(s.sub(broken, 0.5), 0.16)
                ),
                0.54, 1.03
            )
        )

        pressure_vec = s.vector(
            s.add(s.mul(u, 11.5), seed),
            s.mul(v, 41.0),
            seed * 2.3
        )
        pressure = s.noise(1.0, 3.1, 0.61, 0.23, pressure_vec)

        grain_vec = s.vector(
            s.add(s.mul(u, 21.0), seed * 2.0),
            s.mul(v, 432.0),
            seed
        )
        strands = s.noise(1.0, 2.8, 0.62, 0.10, grain_vec)

        micro_vec = s.vector(
            s.mul(u, 42.0),
            s.add(s.mul(v, 923.0), seed),
            seed * 0.37
        )
        fines = s.noise(1.0, 2.0, 0.55, 0.05, micro_vec)

        variable_width = s.mul(
            width,
            s.add(
                0.38,
                s.mul(0.87, s.ramp(pressure, 0.29, 0.68))
            )
        )

        envelope = s.mul(
            taper,
            s.invert(
                s.ramp(
                    s.absolute(v),
                    s.mul(variable_width, 0.15),
                    variable_width
                )
            )
        )

        contact = s.ramp(
            s.weighted([
                (pressure, 0.48),
                (coarse, 0.20),
                (broken, 0.20),
                (debris, 0.12)
            ]),
            0.372, 0.614
        )

        fibers = s.ramp(
            s.weighted([
                (strands, 0.60),
                (fines, 0.23),
                (debris, 0.17)
            ]),
            0.477, 0.633
        )

        wear = s.mul(
            strength,
            s.mul(
                envelope,
                s.mul(
                    s.add(0.13, s.mul(contact, 0.87)),
                    s.add(0.12, s.mul(fibers, 0.88))
                )
            )
        )

        # Narrow gouges sit inside the broader abraded strip. Their edges
        # and continuity vary with the local grain and strand pressure.
        center = s.add(
            s.mul(s.sub(pressure, 0.5), width * 0.41),
            s.mul(s.sub(debris, 0.5), 0.00125)
        )

        cut_distance = s.absolute(s.sub(v, center))

        cut_width = s.mul(
            width * 0.161,
            s.add(0.36, s.mul(0.97, broken))
        )

        cut = s.mul(
            taper,
            s.invert(
                s.ramp(
                    cut_distance,
                    s.mul(cut_width, 0.11),
                    cut_width
                )
            )
        )

        cut = s.mul(
            cut,
            s.ramp(
                s.weighted([
                    (pressure, 0.37),
                    (strands, 0.24),
                    (broken, 0.25),
                    (chips, 0.14)
                ]),
                0.401, 0.590
            )
        )

        scuff = s.mul(
            taper,
            s.invert(
                s.ramp(
                    s.absolute(v),
                    s.mul(variable_width, 0.24),
                    s.mul(variable_width, 1.72)
                )
            )
        )

        scuff = s.mul(
            scuff,
            s.add(0.17, s.mul(0.83, contact))
        )

        return (
            s.maximum(wear, s.mul(cut, strength)),
            s.mul(scuff, strength),
            s.mul(cut, strength)
        )

    passes = [
        drag(-0.036, -0.077, 0.287, 0.304, 0.022, -0.043, 1.17, 1.16),
        drag(-0.019, -0.059, 0.305, 0.229, 0.009, -0.025, 3.62, 0.91),
        drag( 0.084, -0.162, 0.131, 0.189, 0.018,  0.017, 5.19, 1.03),
        drag(-0.163,  0.102, 0.451, 0.158, 0.014, -0.021, 8.33, 0.82),
        drag( 0.253,  0.038, 1.327, 0.192, 0.021,  0.025, 4.75, 0.98),
        drag( 0.274,  0.015, 1.367, 0.125, 0.008,  0.008, 6.81, 0.77),
    ]

    scratches = s.union([p[0] for p in passes])
    scuff = s.union([p[1] for p in passes])
    cuts = s.union([p[2] for p in passes])

    # Foot traffic creates a diffuse, uneven sheen across the accessible
    # front and right edges. The leading lips receive the deepest abrasion.
    front_route = s.add(
        -0.253,
        s.add(
            s.mul(s.square(s.add(x, 0.070)), 0.149),
            s.mul(s.sub(weather, 0.5), 0.044)
        )
    )

    front_path = s.mul(
        s.invert(
            s.ramp(s.absolute(s.sub(y, front_route)), 0.019, 0.088)
        ),
        s.band(x, -0.314, 0.349, 0.064)
    )

    right_route = s.add(
        0.339,
        s.add(
            s.mul(s.square(s.sub(y, 0.042)), 0.206),
            s.mul(s.sub(coarse, 0.5), 0.041)
        )
    )

    right_path = s.mul(
        s.invert(
            s.ramp(s.absolute(s.sub(x, right_route)), 0.014, 0.076)
        ),
        s.band(y, -0.261, 0.252, 0.064)
    )

    outer_lip = s.maximum(
        s.mul(
            s.ramp(x, 0.391, 0.417),
            s.band(y, -0.312, 0.249, 0.060)
        ),
        s.mul(
            s.invert(s.ramp(y, -0.368, -0.339)),
            s.band(x, -0.352, 0.370, 0.052)
        )
    )

    boot_pressure = s.union([
        s.patch((-0.174, -0.194, 0.180), (0.122, 0.081, 0.008), 0.81),
        s.patch(( 0.183, -0.158, 0.180), (0.088, 0.118, 0.008), 0.92),
        s.patch(( 0.290,  0.099, 0.180), (0.071, 0.148, 0.009), 0.78),
        s.patch((-0.058,  0.071, 0.180), (0.104, 0.056, 0.008), 0.54),
    ])

    rubbed = s.union([
        front_path, right_path, outer_lip, boot_pressure, scuff
    ])

    polish = s.mul(
        rubbed,
        s.add(
            0.29,
            s.mul(
                0.71,
                s.ramp(
                    s.weighted([(coarse, 0.41), (granular, 0.59)]),
                    0.301, 0.650
                )
            )
        )
    )

    abrasion = s.mul(
        s.union([
            s.mul(front_path, 0.84),
            s.mul(right_path, 0.91),
            outer_lip
        ]),
        s.ramp(
            s.weighted([
                (coarse, 0.31), (patches, 0.28),
                (broken, 0.24), (debris, 0.17)
            ]),
            0.442, 0.637
        )
    )

    # Oil-darkened grime is strongest immediately against the foot plates.
    distance_to_foot = s.absolute(s.sub(ay, 0.3055))
    dirty_joint = s.mul(
        s.invert(
            s.ramp(
                s.add(
                    distance_to_foot,
                    s.mul(s.sub(coarse, 0.5), 0.031)
                ),
                0.003, 0.078
            )
        ),
        s.invert(s.ramp(ax, 0.352, 0.407))
    )

    foot_corners = s.union([
        s.patch((-0.324, -0.300, 0.180), (0.097, 0.086, 0.009), 1.0),
        s.patch(( 0.317, -0.297, 0.180), (0.111, 0.069, 0.009), 0.94),
        s.patch((-0.326,  0.300, 0.180), (0.137, 0.095, 0.009), 1.0),
        s.patch(( 0.338,  0.299, 0.180), (0.083, 0.105, 0.009), 1.0),
        s.patch((-0.119,  0.300, 0.180), (0.088, 0.069, 0.009), 0.79),
    ])

    dirt = s.maximum(s.mul(dirty_joint, 0.91), foot_corners)
    dirt = s.mul(
        dirt,
        s.add(
            0.43,
            s.mul(
                0.57,
                s.ramp(
                    s.weighted([
                        (weather, 0.28), (coarse, 0.29),
                        (patches, 0.23), (chips, 0.20)
                    ]),
                    0.293, 0.593
                )
            )
        )
    )

    # Wind-disturbed evaporation leaves incomplete, lobed mineral tide
    # marks with a soft interior stain and localized fine crust.
    def salt_deposit(cx, cy, rx, ry, angle, seed, strength):
        dx = s.sub(x, cx)
        dy = s.sub(y, cy)

        u = s.mul(
            s.add(s.mul(dx, cos(angle)), s.mul(dy, sin(angle))),
            1.0 / rx
        )
        v = s.mul(
            s.sub(s.mul(dy, cos(angle)), s.mul(dx, sin(angle))),
            1.0 / ry
        )

        warp_vec = s.vector(
            s.add(s.mul(u, 1.46), seed),
            s.mul(v, 1.63), seed * 0.81
        )
        warp = s.noise(1.0, 3.6, 0.65, 0.34, warp_vec)

        radial = s.length2(
            s.add(u, s.mul(s.sub(warp, 0.5), 0.35)),
            s.add(v, s.mul(s.sub(broken, 0.5), 0.25))
        )

        radial = s.add(
            radial,
            s.add(
                s.mul(s.sub(warp, 0.5), 0.51),
                s.mul(s.sub(debris, 0.5), 0.115)
            )
        )

        localized = s.ramp(
            s.weighted([
                (warp, 0.43),
                (broken, 0.24),
                (flake, 0.19),
                (chips, 0.14)
            ]),
            0.449, 0.621
        )

        crust = s.invert(
            s.ramp(
                s.absolute(s.sub(radial, 0.94)),
                0.022, 0.157
            )
        )

        crust = s.mul(
            crust,
            s.mul(
                localized,
                s.add(0.35, s.mul(0.65, debris))
            )
        )

        interior = s.mul(
            0.19,
            s.mul(
                s.invert(s.ramp(radial, 0.58, 1.15)),
                s.ramp(warp, 0.29, 0.65)
            )
        )

        return s.mul(strength, s.maximum(interior, crust))

    mineral = s.union([
        salt_deposit(-0.247, 0.174, 0.038, 0.024, -0.37, 2.81, 0.91),
        salt_deposit(-0.198, 0.191, 0.014, 0.010,  0.51, 4.31, 0.65),
        salt_deposit( 0.098, 0.177, 0.029, 0.020,  0.26, 7.03, 0.84),
        salt_deposit(-0.287,-0.130, 0.024, 0.015,  0.64, 8.91, 0.72),
    ])

    return {
        "scratches": s.mul(top, scratches),
        "cuts": s.mul(top, cuts),
        "scuff": s.mul(top, scuff),
        "rub": s.mul(top, polish),
        "abrasion": s.mul(top, abrasion),
        "dirt": s.mul(top, dirt),
        "salt": s.mul(top, mineral),
    }


# ===========================================================================
# Serviced safety-yellow bearing housings
# ===========================================================================

def bearing_weather(s, weather, patches, flake, chips, grit):
    front = s.invert(s.ramp(s.y, -0.381, -0.366))
    radial = s.length2(s.x, s.sub(s.z, AXIS_Z))

    uneven_radius = s.add(
        radial,
        s.add(
            s.mul(s.sub(flake, 0.5), 0.0049),
            s.mul(s.sub(chips, 0.5), 0.0021)
        )
    )

    rim = s.absolute(s.sub(uneven_radius, 0.1205))
    rim_zone = s.invert(s.ramp(rim, 0.0016, 0.0115))

    rim_contact = s.union([
        s.patch((-0.086, -0.386, 0.925), (0.047, 0.020, 0.043), 1.17),
        s.patch(( 0.117, -0.383, 0.865), (0.019, 0.025, 0.049), 1.05),
        s.patch((-0.039, -0.386, 0.726), (0.058, 0.017, 0.020), 1.16),
        s.patch(( 0.040, -0.386, 0.954), (0.021, 0.020, 0.018), 0.88),
        s.patch((-0.119, -0.382, 0.822), (0.012, 0.017, 0.023), 0.79),
    ])

    rim_damage = s.mul(rim_zone, rim_contact)

    def washer_scar(index, reach, dx, dz, intensity, bias):
        angle = pi / 8.0 + TAU * index / 8.0
        bx = 0.1045 * cos(angle)
        bz = AXIS_Z + 0.1045 * sin(angle)

        px = s.sub(s.x, bx)
        pz = s.sub(s.z, bz)
        r = s.length2(px, pz)

        irregular_r = s.add(
            r,
            s.add(
                s.mul(s.sub(flake, 0.5), 0.0061),
                s.mul(s.sub(chips, 0.5), 0.0032)
            )
        )

        proximity = s.invert(s.ramp(irregular_r, 0.0107, reach))

        asymmetric = s.patch(
            (bx + dx, -0.388, bz + dz),
            (reach * 0.90, 0.012, reach * bias),
            1.0
        )

        rough_edge = s.add(
            s.mul(s.sub(flake, 0.5), 0.91),
            s.mul(s.sub(chips, 0.5), 0.68)
        )

        influence = s.add(
            s.add(s.mul(proximity, 0.64), s.mul(asymmetric, 0.86)),
            rough_edge
        )

        guard = s.invert(s.ramp(r, reach * 0.91, reach * 1.30))

        return s.mul(
            intensity,
            s.mul(guard, s.ramp(influence, 0.406, 0.902))
        )

    fasteners = s.union([
        washer_scar(0, 0.0225, 0.006, -0.008, 1.15, 0.70),
        washer_scar(2, 0.0265, -0.011, 0.004, 1.22, 0.79),
        washer_scar(4, 0.0185, 0.004, -0.006, 0.90, 1.14),
        washer_scar(6, 0.0250, 0.008, -0.010, 1.18, 0.95),
    ])

    def finger(cx, cz, rx, rz, angle, strength):
        dx = s.sub(s.x, cx)
        dz = s.sub(s.z, cz)

        u = s.add(s.mul(dx, cos(angle)), s.mul(dz, sin(angle)))
        v = s.sub(s.mul(dz, cos(angle)), s.mul(dx, sin(angle)))

        r = s.length2(s.mul(u, 1.0 / rx), s.mul(v, 1.0 / rz))

        broken = s.add(
            r,
            s.add(
                s.mul(s.sub(flake, 0.5), 0.49),
                s.mul(s.sub(chips, 0.5), 0.33)
            )
        )

        pad = s.invert(s.ramp(broken, 0.28, 1.13))

        ridge_phase = s.add(
            s.mul(
                s.add(v, s.mul(s.square(u), 27.0)),
                10200.0
            ),
            s.mul(patches, 7.0)
        )

        ridge = s.add(0.5, s.mul(0.5, s.op('SINE', ridge_phase)))
        transfer = s.add(
            0.36,
            s.add(s.mul(0.23, ridge), s.mul(0.41, grit))
        )

        return s.mul(strength, s.mul(pad, transfer))

    fingerprints = s.union([
        finger(-0.0205, 0.9465, 0.0095, 0.0170, -0.46, 1.22),
        finger(-0.0050, 0.9493, 0.0080, 0.0148, -0.29, 1.13),
        finger( 0.0096, 0.9478, 0.0078, 0.0133, -0.19, 0.96),
        finger( 0.0251, 0.9384, 0.0064, 0.0105, 0.12, 0.76),
        finger(-0.0370, 0.9280, 0.0122, 0.0080, 0.69, 0.73),
    ])

    nipple_grease = s.patch(
        (0.0, -0.377, 0.962),
        (0.023, 0.022, 0.013),
        0.98
    )

    grease = s.maximum(
        s.mul(front, fingerprints),
        s.mul(
            nipple_grease,
            s.add(0.52, s.mul(0.48, s.ramp(chips, 0.306, 0.627)))
        )
    )

    fall = s.sub(0.74345, s.z)
    drift = s.add(
        s.mul(s.sub(patches, 0.5), 0.0035),
        s.mul(fall, 0.048)
    )
    dx = s.absolute(s.sub(s.x, s.add(0.03999, drift)))

    run = s.mul(
        s.band(fall, 0.004, 0.068, 0.007),
        s.invert(s.ramp(dx, 0.0012, 0.0078))
    )
    run = s.mul(
        front,
        s.mul(
            run,
            s.add(0.44, s.mul(0.56, s.ramp(flake, 0.28, 0.63)))
        )
    )

    return (
        s.mul(front, s.maximum(rim_damage, fasteners)),
        grease,
        run
    )


# ===========================================================================
# Enamel, primer, oxidation, steel and accumulated marine deposits
# ===========================================================================

def enamel(name, fresh, faded, regions, yellow=False, cast=False,
           bolt_stains=True, deck=False, cover=False):
    s = Surface(name)

    broad = s.noise(3.13, 3.4, 0.59, 0.17)
    weather = s.noise(8.7, 3.4, 0.62, 0.23)
    patches = s.noise(29.8, 3.8, 0.67, 0.31)
    flake = s.noise(83.0, 3.2, 0.69, 0.25)
    chips = s.noise(217.0, 3.0, 0.68, 0.12)
    grit = s.noise(543.0, 2.5, 0.63)
    fine = s.noise(1127.0, 2.1, 0.58)

    rain = s.directional((115.0, 107.0, 4.1), detail=3.8, distortion=0.21)
    fine_rain = s.directional((327.0, 291.0, 8.8), detail=2.5)
    rain_cloud = s.directional(
        (30.0, 24.0, 4.7), (1.931, -4.617, 2.191), 3.1, 0.36
    )

    oxide_vec = s.vector_scale(s.p, (1.91, 1.37, 1.61))
    oxide_vec = s.vector_op('ADD', oxide_vec, (3.431, -1.739, 6.277))
    corrosion = s.noise(36.5, 4.1, 0.71, 0.46, oxide_vec)

    rub_vec = s.vector_scale(s.p, (1.10, 2.60, 0.68))
    rub_vec = s.vector_op('ADD', rub_vec, (-4.617, 2.091, 1.853))
    burnish = s.noise(56.0, 3.1, 0.67, 0.21, rub_vec)

    d = s.edge_distance()
    xabs = s.absolute(s.x)
    yabs = s.absolute(s.y)

    fade_raw = s.ramp(
        s.weighted([(broad, 0.69), (weather, 0.25), (patches, 0.06)]),
        0.224, 0.775
    )
    exposure = s.ramp(s.z, 0.081, 0.986)

    fade = s.add(
        0.091,
        s.add(s.mul(0.706, fade_raw), s.mul(0.119, exposure))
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

    if yellow:
        bleaching = s.add(
            0.18,
            s.mul(
                0.27,
                s.ramp(
                    s.weighted([(broad, 0.57), (patches, 0.43)]),
                    0.291, 0.708
                )
            )
        )
        color = s.mix(bleaching, color, (0.591, 0.439, 0.153))

        old_oil = s.mul(
            s.ramp(patches, 0.478, 0.713),
            s.ramp(corrosion, 0.401, 0.653)
        )
        color = s.mix(s.mul(old_oil, 0.19), color, (0.113, 0.068, 0.016))

    outer_face = s.ramp(yabs, 0.325, 0.359)
    source_radius = s.add(0.093, s.mul(0.030, outer_face))

    radius_z = s.op(
        'SQRT',
        s.maximum(
            0.0,
            s.sub(s.square(source_radius), s.square(xabs))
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
        bearing_runoff, lower_joint, s.mul(0.57, knee_runoff)
    ])

    rain_pattern = s.weighted([
        (rain, 0.58), (fine_rain, 0.19), (rain_cloud, 0.23)
    ])

    salt = s.mul(
        s.ramp(rain_pattern, 0.501, 0.678),
        s.add(0.013, s.mul(0.987, runoff))
    )

    salt = s.mul(
        salt,
        s.ramp(
            s.weighted([(weather, 0.46), (rain_cloud, 0.54)]),
            0.354, 0.629
        )
    )

    tracks = bolt_runoff(s, rain, fine_rain) if bolt_stains else 0.0
    salt = s.maximum(salt, s.mul(0.23, tracks))

    color = s.mix(
        s.mul(0.29 if not yellow else 0.131, salt),
        color, (0.315, 0.344, 0.291)
    )

    wash = s.mul(
        s.mul(runoff, s.ramp(rain, 0.588, 0.708)),
        s.ramp(weather, 0.450, 0.695)
    )
    wash = s.maximum(s.mul(0.27, wash), s.mul(0.82, tracks))

    grease = 0.0
    extra_loss = 0.0
    rub = 0.0
    scratches = 0.0
    cuts = 0.0
    scuff = 0.0
    abrasion = 0.0
    dirt = 0.0
    mineral = 0.0

    if yellow:
        extra_loss, grease, rust_run = bearing_weather(
            s, weather, patches, flake, chips, grit
        )
        wash = s.maximum(wash, s.mul(rust_run, 0.94))

    if deck:
        masks = deck_wear(s, broad, weather, patches, flake, chips, grit)
        scratches = masks["scratches"]
        cuts = masks["cuts"]
        scuff = masks["scuff"]
        rub = masks["rub"]
        abrasion = masks["abrasion"]
        dirt = masks["dirt"]
        mineral = masks["salt"]

        rubbed_green = s.mix(
            s.ramp(patches, 0.304, 0.681),
            (0.018, 0.046, 0.028),
            (0.081, 0.129, 0.082)
        )
        color = s.mix(s.mul(rub, 0.37), color, rubbed_green)
        color = s.mix(
            s.mul(scuff, 0.17),
            color, (0.091, 0.119, 0.090)
        )

    if cover:
        radial = s.length2(s.x, s.sub(s.z, AXIS_Z))

        rim = s.invert(
            s.ramp(s.absolute(s.sub(radial, 0.089)), 0.0013, 0.0077)
        )
        shoulder = s.invert(
            s.ramp(s.absolute(s.sub(radial, 0.070)), 0.0016, 0.0063)
        )
        zone = s.union([
            s.patch(c, r, v) for c, r, v in COVER_WEAR
        ])
        extra_loss = s.mul(zone, s.maximum(rim, shoulder))

        cover_bolts = []

        for i in (0, 2, 5):
            a = i * TAU / 6.0 + pi / 6.0
            bx = 0.0804 * cos(a)
            bz = AXIS_Z + 0.0804 * sin(a)

            cover_bolts.append(
                s.patch(
                    (bx + (0.003 if i == 2 else -0.002),
                     0.5428, bz - 0.003),
                    (0.013 if i == 0 else 0.010,
                     0.007,
                     0.009 if i == 2 else 0.013),
                    1.02 if i == 2 else 0.89
                )
            )

        plug_zone = s.patch(
            (0.008, 0.546, 0.783),
            (0.015, 0.007, 0.013),
            0.94
        )

        extra_loss = s.maximum(
            extra_loss,
            s.maximum(s.union(cover_bolts), plug_zone)
        )

        oil_dx = s.absolute(
            s.sub(s.x, s.add(0.008, s.mul(s.sub(flake, 0.5), 0.003)))
        )
        grease = s.mul(
            s.invert(s.ramp(oil_dx, 0.001, 0.006)),
            s.band(s.z, 0.752, 0.785, 0.008)
        )
        grease = s.mul(grease, 0.77)

    rust_wash = s.mix(
        s.ramp(patches, 0.287, 0.708),
        (0.038, 0.011, 0.004),
        (0.171, 0.045, 0.010)
    )
    color = s.mix(wash, color, rust_wash)

    contact = s.union([
        s.patch(centre, radii, strength)
        for centre, radii, strength in regions
    ])

    fracture = s.weighted([
        (patches, 0.29), (flake, 0.31),
        (chips, 0.25), (grit, 0.15)
    ])

    broken_boundary = s.mul(s.sub(fracture, 0.5), 1.24)
    soft_boundary = s.mul(s.sub(weather, 0.5), 0.29)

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

    edge_width = s.mul(
        edge_width,
        s.add(0.66, s.mul(contact, 0.52))
    )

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

    loss = s.mul(allowed, s.ramp(damage, 0.643, 0.755))

    if yellow or cover:
        service_damage = s.add(
            extra_loss,
            s.add(
                s.mul(s.sub(flake, 0.5), 0.91),
                s.mul(s.sub(chips, 0.5), 0.69)
            )
        )

        service_loss = s.mul(
            s.ramp(extra_loss, 0.075, 0.29),
            s.ramp(service_damage, 0.382, 0.678)
        )
        loss = s.maximum(loss, service_loss)

    if deck:
        scrape_loss = s.mul(
            s.ramp(
                s.add(
                    scratches,
                    s.mul(s.sub(chips, 0.5), 0.19)
                ),
                0.146, 0.536
            ),
            s.ramp(scratches, 0.037, 0.173)
        )

        path_loss = s.mul(
            s.ramp(
                s.add(abrasion, s.mul(s.sub(grit, 0.5), 0.21)),
                0.259, 0.709
            ),
            s.ramp(abrasion, 0.054, 0.240)
        )
        loss = s.union([loss, scrape_loss, path_loss])

    # Partition each paint fracture with independent corrosion and abrasive
    # fields. No nested distance thresholds define the exposed materials.
    oxide_pattern = s.weighted([
        (corrosion, 0.46),
        (patches, 0.17),
        (chips, 0.22),
        (weather, 0.15)
    ])

    oxidation = s.ramp(
        s.add(
            oxide_pattern,
            s.mul(s.sub(grit, 0.5), 0.17)
        ),
        0.430, 0.596
    )

    cutting = s.ramp(
        s.weighted([
            (burnish, 0.49),
            (flake, 0.19),
            (grit, 0.16),
            (broad, 0.16)
        ]),
        0.449, 0.617
    )

    edge_polish = s.invert(s.ramp(d, 0.0024, 0.0120))
    polishing = s.add(0.16, s.mul(edge_polish, 0.81))

    if deck:
        dragged = s.ramp(cuts, 0.205, 0.711)
        polishing = s.maximum(
            polishing,
            s.maximum(
                s.mul(dragged, 0.96),
                s.mul(rub, 0.67)
            )
        )
        oxidation = s.mul(
            oxidation,
            s.invert(
                s.maximum(s.mul(dragged, 0.83), s.mul(rub, 0.43))
            )
        )

    if yellow:
        polishing = s.maximum(polishing, s.mul(extra_loss, 0.54))

    if cover:
        polishing = s.maximum(polishing, s.mul(extra_loss, 0.51))

    steel_fraction = s.clamp(
        s.mul(
            cutting,
            s.mul(polishing, s.invert(s.mul(oxidation, 0.78)))
        )
    )

    oxide_fraction = s.mul(
        oxidation, s.invert(s.mul(steel_fraction, 0.87))
    )

    primer_color = s.mix(
        s.ramp(
            s.weighted([(chips, 0.52), (corrosion, 0.48)]),
            0.284, 0.716
        ),
        (0.043, 0.055, 0.052),
        (0.155, 0.171, 0.152)
    )

    rust_color = s.mix(
        s.ramp(
            s.weighted([
                (corrosion, 0.46), (flake, 0.27),
                (patches, 0.15), (grit, 0.12)
            ]),
            0.302, 0.715
        ),
        (0.021, 0.005, 0.002),
        (0.183, 0.046, 0.009)
    )

    steel_color = s.mix(
        s.ramp(
            s.weighted([
                (grit, 0.31), (burnish, 0.47), (chips, 0.22)
            ]),
            0.303, 0.713
        ),
        (0.107, 0.126, 0.119),
        (0.405, 0.436, 0.411)
    )

    exposed = s.mix(oxide_fraction, primer_color, rust_color)
    exposed = s.mix(steel_fraction, exposed, steel_color)
    color = s.mix(loss, color, exposed)

    steel = s.mul(loss, steel_fraction)
    oxide = s.mul(loss, oxide_fraction)

    wet_height = s.add(s.z, s.mul(s.sub(weather, 0.5), 0.123))

    wet = s.mul(
        s.invert(s.ramp(wet_height, 0.039, 0.293)),
        s.add(0.44, s.mul(0.56, s.ramp(patches, 0.257, 0.625)))
    )

    color = s.mix(
        s.mul(wet, 0.67),
        color, (0.515, 0.584, 0.552), 'MULTIPLY'
    )

    rough = s.add(0.347 if not cast else 0.403, s.mul(broad, 0.172))
    rough = s.add(rough, s.mul(0.041, chalk))
    rough = s.add(rough, s.mul(oxide, 0.177))
    rough = s.sub(rough, s.mul(steel, 0.237))
    rough = s.sub(rough, s.mul(wet, 0.253))

    metallic = s.add(0.007, s.mul(steel, 0.936))

    height = s.weighted([
        (fine, 0.100 if not cast else 0.201),
        (grit, 0.135 if not cast else 0.267),
        (chips, 0.059)
    ])

    height = s.sub(height, s.mul(loss, 0.438))
    height = s.add(
        height,
        s.mul(oxide, s.mul(s.sub(grit, 0.38), 0.391))
    )
    height = s.add(height, s.mul(salt, 0.055))

    if deck:
        dirty_color = s.mix(
            s.ramp(
                s.weighted([(patches, 0.64), (grit, 0.36)]),
                0.301, 0.695
            ),
            (0.0032, 0.0050, 0.0030),
            (0.0230, 0.0230, 0.0110)
        )

        color = s.mix(s.mul(dirt, 0.86), color, dirty_color)

        deposit_color = s.mix(
            s.ramp(grit, 0.302, 0.700),
            (0.109, 0.135, 0.106),
            (0.318, 0.348, 0.297)
        )

        color = s.mix(s.mul(mineral, 0.48), color, deposit_color)

        rough = s.sub(rough, s.mul(rub, 0.090))
        rough = s.add(rough, s.mul(scuff, 0.051))
        rough = s.add(rough, s.mul(dirt, 0.091))
        rough = s.add(rough, s.mul(mineral, 0.219))

        metallic = s.mul(
            metallic,
            s.invert(s.maximum(s.mul(dirt, 0.83), mineral))
        )

        height = s.add(height, s.mul(mineral, 0.198))
        height = s.add(height, s.mul(dirt, s.mul(grit, 0.189)))
        height = s.sub(height, s.mul(cuts, 0.189))

    if yellow or cover:
        grease_color = s.mix(
            s.ramp(grit, 0.276, 0.683),
            (0.0016, 0.0021, 0.0016),
            (0.013, 0.014, 0.007)
        )

        grease = s.clamp(grease)
        color = s.mix(grease, color, grease_color)
        rough = s.sub(rough, s.mul(grease, 0.267))
        metallic = s.mul(metallic, s.invert(s.mul(grease, 0.92)))
        height = s.add(height, s.mul(grease, 0.074))

    rough = s.minimum(0.89, s.maximum(0.141, rough))

    return s.finish(
        color, metallic, rough, height,
        0.00042 if cast else 0.00032, 0.30
    )


GREEN = enamel(
    "01 | Deep Atlantic green - weathered enamel",
    (0.0055, 0.0320, 0.0195),
    (0.0390, 0.1190, 0.0710),
    GREEN_WEAR, deck=True
)

GREEN_DARK = enamel(
    "02 | Dark green - reinforced steel",
    (0.0045, 0.0205, 0.0140),
    (0.0240, 0.0720, 0.0460),
    DARK_WEAR, cast=True
)

YELLOW = enamel(
    "03 | Faded safety yellow - serviced bearing housings",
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

COVER = enamel(
    "05 | Chipped Atlantic green - cast motor end cover",
    (0.0055, 0.0320, 0.0195),
    (0.0390, 0.1190, 0.0710),
    COVER_WEAR, cast=True, bolt_stains=False, cover=True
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
        radius = s.length2(s.x, s.sub(s.z, AXIS_Z))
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
    "06 | Weathered plated fasteners",
    (0.071, 0.081, 0.076),
    (0.315, 0.334, 0.303),
    0.271
)

BRIGHT = metal_surface(
    "07 | Burnished net runners and entry lips",
    (0.232, 0.259, 0.247),
    (0.630, 0.661, 0.612),
    0.173, polished=True
)

DARK_STEEL = metal_surface(
    "08 | Blackened steel and tie rods",
    (0.017, 0.022, 0.021),
    (0.102, 0.116, 0.107),
    0.283
)

BRASS = metal_surface(
    "09 | Tarnished grease nipples",
    (0.157, 0.074, 0.013),
    (0.485, 0.283, 0.067),
    0.248, brass=True
)

BORE = metal_surface(
    "10 | Oil-wet machined bearing bore",
    (0.018, 0.024, 0.023),
    (0.089, 0.106, 0.098),
    0.246, bore=True
)

MACHINED = metal_surface(
    "11 | Flush turned steel seal faces",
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


RUBBER = rubber_surface("12 | Reinforced hydraulic hose")
SEAL = rubber_surface("13 | Oil seals and compressed gaskets", True)


def weld_surface():
    s = Surface("14 | Irregular enamelled fillet weld")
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
# Mesh construction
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
    verts.append(tuple(float(v) for v in p))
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
# Rounded pierced uprights and open bearing seats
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
    inner_profile = [
        (0.0000, 0.0930, SEAL,        0.0005),
        (0.0000, 0.0905, MACHINED,   0.0004),
        (0.0000, 0.0760, SEAL,        0.0004),
        (0.0000, 0.0735, BRIGHT,      0.0003),
        (0.0000, 0.0705, BRIGHT,      0.0003),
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
# Foot plates and welded reinforcement knees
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
# Shallow domed rear motor closure
# ===========================================================================

cover_vertex_start = len(verts)
cover_face_start = len(faces)


def motor_end_cover():
    segments = 36
    axis = Vector((0.0, 1.0, 0.0))
    phase = pi / 36.0

    profile = [
        (0.53840, 0.07830, DARK_STEEL, 0.0060, False),
        (0.53580, 0.08300, SEAL,       0.0004, True),
        (0.53565, 0.08830, SEAL,       0.0003, False),
        (0.53745, 0.08930, SEAL,       0.0004, True),
        (0.53840, 0.09050, COVER,      0.0001, True),
        (0.54100, 0.09050, COVER,      0.0001, True),
        (0.54280, 0.08870, COVER,      0.0003, False),
        (0.54280, 0.07220, COVER,      0.0004, True),
        (0.54410, 0.06900, COVER,      0.0002, True),
        (0.54615, 0.05800, COVER,      0.0070, True),
        (0.54845, 0.04300, COVER,      0.0220, True),
        (0.55005, 0.02300, COVER,      0.0380, True),
        (0.55055, 0.00800, COVER,      0.0520, True),
    ]

    rings = [
        circle_ring(
            (0.0, row[0], AXIS_Z),
            axis, row[1], segments, phase
        )
        for row in profile
    ]

    face(tuple(reversed(rings[0])), DARK_STEEL, False, FAR)

    for k in range(len(profile) - 1):
        a = profile[k]
        b = profile[k + 1]

        distance = math.sqrt(
            (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
        )

        wa = (a[3], distance + b[3], FAR, FAR)
        wb = (distance + a[3], b[3], FAR, FAR)

        bridge(rings[k], rings[k + 1], a[2], a[4], wa, wb)

    crown = vertex((0.0, 0.55060, AXIS_Z))

    for i in range(segments):
        j = (i + 1) % segments

        face(
            (rings[-1][i], rings[-1][j], crown),
            COVER, True, (0.052, 0.052, FAR)
        )

    for i in range(6):
        a = pi / 6.0 + TAU * i / 6.0
        x = 0.0804 * cos(a)
        z = AXIS_Z + 0.0804 * sin(a)

        bolt(
            (x, 0.5428, z), (0, 1, 0),
            0.00625, 0.00550, True, STEEL,
            angle=cover_rng.uniform(0.0, pi / 3.0)
        )

    plug_x = 0.008
    plug_z = 0.783

    cylinder(
        (plug_x, 0.54465, plug_z),
        (plug_x, 0.54795, plug_z),
        0.0090, DARK_STEEL, 12, True, 0.18
    )

    bolt(
        (plug_x, 0.54785, plug_z),
        (0, 1, 0),
        0.00685, 0.00295, False, STEEL, angle=0.29
    )


motor_end_cover()

cover_vertex_end = len(verts)
cover_face_end = len(faces)


# ===========================================================================
# Allocate the remaining triangle budget to low irregular fillet welds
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

for index, (x, y, z) in enumerate(verts):
    if z < -epsilon:
        raise RuntimeError("Geometry below the deck mounting plane")

    if z > 1.0 + epsilon:
        raise RuntimeError("Geometry exceeds the specified overall height")

    if z > 0.180 + epsilon and abs(y) < CLEARANCE - epsilon:
        raise RuntimeError(
            "Drum clearance violation at "
            + str((round(x, 6), round(y, 6), round(z, 6)))
        )

    is_cover = cover_vertex_start <= index < cover_vertex_end

    if is_cover:
        if y > COVER_LIMIT + epsilon:
            raise RuntimeError("Motor cover exceeds 12 mm projection")

        if y < 0.5355 - epsilon:
            raise RuntimeError("Motor cover extends too far inboard")

    if z > 0.690 and not is_cover:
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


for face_index, indices in enumerate(faces):
    if cover_face_start <= face_index < cover_face_end:
        continue

    for i, index in enumerate(indices):
        p = verts[index]
        q = verts[indices[(i + 1) % len(indices)]]

        if max(p[2], q[2]) < AXIS_Z - BORE_RADIUS:
            continue

        if min(p[2], q[2]) > AXIS_Z + BORE_RADIUS:
            continue

        if minimum_axis_distance(p, q) < BORE_RADIUS - epsilon:
            raise RuntimeError("A mesh edge crosses the clear bearing bore")

cover_projection = max(
    verts[i][1] for i in range(cover_vertex_start, cover_vertex_end)
) - MOTOR_END

if cover_projection > 0.012 + epsilon:
    raise RuntimeError("Excessive motor cover projection")

if abs(min(p[2] for p in verts)) > epsilon:
    raise RuntimeError("Mounting plane is not at Z = 0")

if abs(max(p[2] for p in verts) - 1.0) > epsilon:
    raise RuntimeError("Incorrect assembled height")

if abs(max(p[0] for p in verts) - 0.480) > epsilon:
    raise RuntimeError("Incorrect starboard base extent")

if abs(min(p[0] for p in verts) + 0.480) > epsilon:
    raise RuntimeError("Incorrect port base extent")


# ===========================================================================
# Assemble one mesh and orient every closed component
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

if len(mesh.uv_layers) != 0:
    raise RuntimeError("Unexpected UV layer")

for mat in MATERIALS:
    principled = [
        node for node in mat.node_tree.nodes
        if node.bl_idname == "ShaderNodeBsdfPrincipled"
    ]

    if len(principled) != 1:
        raise RuntimeError("Material must contain one Principled BSDF")

    outputs = [
        node for node in mat.node_tree.nodes
        if node.bl_idname == "ShaderNodeOutputMaterial"
    ]

    if len(outputs) != 1 or not outputs[0].inputs["Surface"].is_linked:
        raise RuntimeError("Invalid material surface connection")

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
obj["open_inboard_bearing_seats"] = True
obj["base_width_m"] = 0.960
obj["base_depth_m"] = 0.740
obj["base_height_m"] = 0.180
obj["overall_height_m"] = 1.000
obj["motor_end_cover"] = True
obj["motor_cover_bolt_count"] = 6
obj["motor_cover_projection_m"] = cover_projection
obj["motor_cover_drain_plug"] = True

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
