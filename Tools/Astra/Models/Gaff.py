import bpy
import math
import random
from mathutils import Vector

random.seed(42871)

# GAFF
# Metres, Z up, forward -Y.
# The object origin is on the centreline of the after-hand grip.
#
# Finished triangle allocation
#   Ash pole, grips, rounded rubber cap and grooved nose    814
#   Tarred serving and epoxy bedding                       248
#   Forged stainless hook                                  378
#   Peened transverse retaining pin                          48
#   Total                                                 1488
#
# One mesh, one downstream 1024 texture set.
# Chart seams are marked without generating UV coordinates.

PI = math.pi
TAU = 2.0 * PI
EPSILON = 0.000002

SHAFT_RADIUS = 0.015
SHAFT_SIDES = 14

WIRE_RADIUS = 0.0045
SHANK_Z = -0.009
RETURN_Z = -0.094

NOSE_Y = -1.9845
GROOVE_LENGTH = 0.120
GROOVE_Y = NOSE_Y + GROOVE_LENGTH

BEND_RADIUS = 0.0425
BEND_FRONT_Y = -2.150
TANGENCY_Y = BEND_FRONT_Y + BEND_RADIUS + WIRE_RADIUS

PIN_Y = -1.906
PIN_Z = SHANK_Z


# ---------------------------------------------------------------------
# Procedural material helpers
# ---------------------------------------------------------------------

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

        self.output = self.node("ShaderNodeOutputMaterial", 24)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 23)

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"]
        )

        tex = self.node("ShaderNodeTexCoord", 0)
        self.position = tex.outputs["Object"]

        separate = self.node("ShaderNodeSeparateXYZ", 1)
        self.connect(self.position, separate.inputs[0])

        self.x = separate.outputs["X"]
        self.y = separate.outputs["Y"]
        self.z = separate.outputs["Z"]

        self.default_metal = metallic
        self.default_rough = roughness

    def node(self, kind, column=5):
        node = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        node.location = (column * 235 - 2650, 1100 - row * 215)
        self.rows[column] = row + 1
        return node

    def connect(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            socket.default_value = value

    def math(self, operation, a, b=None, col=6):
        node = self.node("ShaderNodeMath", col)
        node.operation = operation
        self.connect(a, node.inputs[0])

        if b is not None:
            self.connect(b, node.inputs[1])

        return node.outputs[0]

    def add(self, a, b, col=7):
        return self.math('ADD', a, b, col)

    def sub(self, a, b, col=7):
        return self.math('SUBTRACT', a, b, col)

    def mul(self, a, b, col=8):
        return self.math('MULTIPLY', a, b, col)

    def minimum(self, a, b, col=8):
        return self.math('MINIMUM', a, b, col)

    def maximum(self, a, b, col=8):
        return self.math('MAXIMUM', a, b, col)

    def absolute(self, value, col=6):
        return self.math('ABSOLUTE', value, col=col)

    def invert(self, value, col=10):
        return self.sub(1.0, value, col)

    def remap(self, value, lo, hi, a=0.0, b=1.0, col=9):
        node = self.node("ShaderNodeMapRange", col)
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True

        self.connect(value, node.inputs["Value"])
        node.inputs["From Min"].default_value = lo
        node.inputs["From Max"].default_value = hi
        node.inputs["To Min"].default_value = a
        node.inputs["To Max"].default_value = b

        return node.outputs[0]

    def mix(self, factor, a, b, col=13):
        node = self.node("ShaderNodeMix", col)
        node.data_type = 'RGBA'
        node.blend_type = 'MIX'
        node.clamp_factor = True

        self.connect(factor, node.inputs[0])
        self.connect(a, node.inputs[6])
        self.connect(b, node.inputs[7])

        return node.outputs[2]

    def lerp(self, factor, a, b, col=14):
        return self.add(
            a,
            self.mul(factor, self.sub(b, a, col - 2), col - 1),
            col
        )

    def vector(self, x, y, z, col=3):
        node = self.node("ShaderNodeCombineXYZ", col)
        self.connect(x, node.inputs["X"])
        self.connect(y, node.inputs["Y"])
        self.connect(z, node.inputs["Z"])
        return node.outputs[0]

    def vector_math(self, operation, a, b, col=3):
        node = self.node("ShaderNodeVectorMath", col)
        node.operation = operation
        self.connect(a, node.inputs[0])
        self.connect(b, node.inputs[1])

        if operation in {'DISTANCE', 'DOT_PRODUCT'}:
            return node.outputs["Value"]

        return node.outputs[0]

    def noise(self, scales, detail=1.0, roughness=0.42,
              distortion=0.0, offset=None, vector=None, col=5):
        if vector is None:
            vector = self.position

        if offset is not None:
            vector = self.vector_math(
                'ADD', vector, offset, max(1, col - 3)
            )

        vector = self.vector_math(
            'MULTIPLY', vector, scales, max(2, col - 1)
        )

        node = self.node("ShaderNodeTexNoise", col)
        node.noise_dimensions = '3D'

        self.connect(vector, node.inputs["Vector"])

        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        node.inputs["Distortion"].default_value = distortion

        return node.outputs["Fac"]

    def distance(self, point):
        return self.vector_math(
            'DISTANCE', self.position, point, 4
        )

    def edge_distance(self, positions):
        result = None

        for p in positions:
            d = self.absolute(self.sub(self.y, p, 3), 4)

            if result is None:
                result = d
            else:
                result = self.minimum(result, d, 5)

        return result

    def patch(self, centre, dimensions, softness=1.0):
        vector = self.vector_math(
            'SUBTRACT', self.position, centre, 3
        )

        scaled = self.vector_math(
            'MULTIPLY',
            vector,
            tuple(1.0 / d for d in dimensions),
            4
        )

        distance = self.vector_math(
            'DISTANCE', scaled, (0.0, 0.0, 0.0), 5
        )

        return self.remap(
            distance, 0.05, softness, 1.0, 0.0, 7
        )

    def winding(self, pitch, wander, breakup,
                wander_strength, breakup_strength):
        # Continuous helical coordinates around the pole.
        angle = self.math('ARCTAN2', self.z, self.x, 3)

        phase = self.add(
            self.mul(self.y, 1.0 / pitch, 3),
            self.mul(angle, 1.0 / TAU, 4),
            5
        )

        phase = self.add(
            phase,
            self.mul(self.sub(wander, 0.5), wander_strength),
            7
        )

        phase = self.add(
            phase,
            self.mul(self.sub(breakup, 0.5), breakup_strength),
            8
        )

        fraction = self.math('FRACT', phase, col=9)

        wave = self.math(
            'COSINE',
            self.mul(phase, TAU, 9),
            col=10
        )

        return fraction, wave

    def finish(self, color, roughness=None, metallic=None,
               height=None, strength=0.25, distance=0.0003):
        if metallic is None:
            metallic = self.default_metal

        if roughness is None:
            roughness = self.default_rough

        self.connect(color, self.bsdf.inputs["Base Color"])
        self.connect(metallic, self.bsdf.inputs["Metallic"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])

        if height is not None:
            bump = self.node("ShaderNodeBump", 22)
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance

            self.connect(height, bump.inputs["Height"])
            self.connect(
                bump.outputs["Normal"],
                self.bsdf.inputs["Normal"]
            )

        return self.mat


# ---------------------------------------------------------------------
# Weathered ash
# ---------------------------------------------------------------------

def ash_layers(s):
    growth = s.noise(
        (54.0, 2.3, 61.0),
        1.1, 0.39, 0.13,
        (0.041, -0.13, 0.075)
    )

    wander_x = s.noise(
        (28.0, 3.8, 24.0),
        1.1, 0.41, 0.16,
        (-0.31, 0.22, 0.14)
    )

    wander_z = s.noise(
        (34.0, 4.1, 29.0),
        1.0, 0.39, 0.13,
        (0.14, 0.38, -0.11)
    )

    # Gently wandering fibres retain a strong longitudinal direction.
    fibre_position = s.vector(
        s.add(
            s.x,
            s.mul(s.sub(wander_x, 0.5), 0.0071),
            5
        ),
        s.y,
        s.add(
            s.z,
            s.mul(s.sub(wander_z, 0.5), 0.0056),
            5
        ),
        6
    )

    grain = s.noise(
        (182.0, 5.2, 169.0),
        1.0, 0.38, 0.08,
        vector=fibre_position,
        col=8
    )

    fibres = s.noise(
        (286.0, 12.0, 252.0),
        0.5, 0.35, 0.06,
        (0.019, -0.075, -0.033),
        fibre_position,
        8
    )

    weather = s.noise(
        (32.0, 5.6, 36.0),
        1.5, 0.43, 0.19,
        (-0.38, 0.15, 0.18)
    )

    abrasion = s.noise(
        (116.0, 16.0, 125.0),
        0.9, 0.39, 0.12,
        (0.037, 0.27, 0.054)
    )

    deposits = s.noise(
        (67.0, 41.0, 62.0),
        1.1, 0.41, 0.14,
        (0.12, -0.32, -0.08)
    )

    grain_color = s.mix(
        s.remap(grain, 0.30, 0.69),
        (0.100, 0.059, 0.028),
        (0.354, 0.245, 0.137),
        10
    )

    wood = s.mix(
        s.remap(growth, 0.30, 0.70, 0.06, 0.43),
        grain_color,
        (0.409, 0.318, 0.198),
        11
    )

    # Exposed fibres remain visible through the bleached areas.
    grey_wood = s.mix(
        s.remap(grain, 0.29, 0.72),
        (0.140, 0.129, 0.104),
        (0.382, 0.357, 0.296),
        11
    )

    grey = s.remap(weather, 0.34, 0.69, 0.10, 0.79)
    wood = s.mix(grey, wood, grey_wood, 12)

    fine_grain = s.remap(fibres, 0.27, 0.69, 0.0, 0.23)

    wood = s.mix(
        fine_grain,
        wood,
        (0.449, 0.348, 0.219),
        13
    )

    rub = s.mul(
        s.remap(abrasion, 0.43, 0.69),
        s.remap(growth, 0.29, 0.65, 0.03, 0.68)
    )

    wood = s.mix(
        rub,
        wood,
        (0.464, 0.371, 0.244),
        14
    )

    # Deep, interrupted checks follow the wandering ash fibres.
    check_field = s.noise(
        (135.0, 4.3, 148.0),
        0.65, 0.37, 0.08,
        (-0.073, 0.365, 0.082),
        fibre_position,
        8
    )

    check_break = s.noise(
        (49.0, 9.4, 46.0),
        1.1, 0.41, 0.17,
        (0.14, -0.03, 0.21)
    )

    checks = s.mul(
        s.remap(check_field, 0.545, 0.728),
        s.remap(check_break, 0.42, 0.68)
    )

    checks = s.mul(
        checks,
        s.remap(grain, 0.27, 0.61, 1.0, 0.26)
    )

    wood = s.mix(
        checks,
        wood,
        (0.032, 0.021, 0.012),
        15
    )

    # Local compressions and broad, irregular deck knocks.
    dents = [
        ((0.0132, -0.287, 0.0062), (0.006, 0.012, 0.008)),
        ((-0.0125, -0.476, -0.0071), (0.007, 0.019, 0.005)),
        ((0.0047, -1.148, 0.0140), (0.009, 0.014, 0.005)),
        ((-0.0144, -1.292, 0.0036), (0.005, 0.024, 0.007)),
        ((0.0110, -1.575, -0.0094), (0.007, 0.017, 0.006)),
        ((-0.0032, -1.739, 0.0143), (0.006, 0.011, 0.005))
    ]

    dent = 0.0

    for centre, scale in dents:
        dent = s.maximum(dent, s.patch(centre, scale))

    dent = s.mul(
        dent,
        s.remap(abrasion, 0.26, 0.69, 0.49, 1.0)
    )

    wood = s.mix(
        s.mul(dent, 0.78),
        wood,
        (0.103, 0.068, 0.035),
        16
    )

    edges = s.edge_distance((
        0.207,
        0.140,
        -0.140,
        -0.650,
        -0.950,
        -1.820,
        NOSE_Y
    ))

    grime = s.mul(
        s.remap(edges, 0.001, 0.033, 1.0, 0.0),
        s.remap(deposits, 0.24, 0.69, 0.19, 0.83)
    )

    wood = s.mix(
        grime,
        wood,
        (0.049, 0.034, 0.019),
        17
    )

    salt = s.mul(
        s.remap(edges, 0.000, 0.017, 1.0, 0.0),
        s.remap(deposits, 0.40, 0.70, 0.0, 0.66)
    )

    salt = s.maximum(
        salt,
        s.mul(
            checks,
            s.remap(deposits, 0.45, 0.69, 0.0, 0.43)
        )
    )

    wood = s.mix(
        salt,
        wood,
        (0.534, 0.513, 0.444),
        18
    )

    # Torn end grain and darkened bedding around the hook channel.
    nose = s.remap(s.y, -1.9844, -1.966, 1.0, 0.0)

    end_fibres = s.noise(
        (186.0, 36.0, 174.0),
        0.8, 0.40, 0.12,
        (0.024, 0.0, -0.038)
    )

    end_color = s.mix(
        s.remap(end_fibres, 0.29, 0.72),
        (0.093, 0.050, 0.022),
        (0.394, 0.272, 0.126),
        16
    )

    wood = s.mix(
        s.mul(nose, 0.69),
        wood,
        end_color,
        19
    )

    channel = s.mul(
        s.remap(s.z, -0.010, -0.0035, 1.0, 0.0),
        s.remap(
            s.absolute(s.x),
            0.0035, 0.0100, 1.0, 0.0
        )
    )

    channel = s.mul(
        channel,
        s.remap(s.y, NOSE_Y, -1.958, 1.0, 0.0)
    )

    wood = s.mix(
        s.mul(channel, 0.76),
        wood,
        (0.066, 0.033, 0.013),
        20
    )

    rough = s.remap(weather, 0.24, 0.72, 0.62, 0.81)
    rough = s.sub(rough, s.mul(rub, 0.09), 12)
    rough = s.add(rough, s.mul(checks, 0.085), 13)
    rough = s.sub(rough, s.mul(grime, 0.070), 14)
    rough = s.add(rough, s.mul(salt, 0.085), 15)
    rough = s.sub(rough, s.mul(channel, 0.16), 16)

    height = s.add(
        s.mul(grain, 0.55),
        s.mul(fibres, 0.24),
        12
    )

    height = s.add(height, s.mul(growth, 0.17), 13)
    height = s.sub(height, s.mul(checks, 0.61), 14)
    height = s.sub(height, s.mul(dent, 0.87), 15)
    height = s.sub(height, s.mul(rub, 0.12), 16)
    height = s.add(height, s.mul(salt, 0.23), 17)
    height = s.add(
        height,
        s.mul(nose, s.mul(end_fibres, 0.32)),
        18
    )

    return wood, rough, height


def make_ash():
    s = Surface(
        "Gaff | Salt-weathered ash",
        (0.260, 0.184, 0.106),
        0.0,
        0.71
    )

    color, roughness, height = ash_layers(s)

    return s.finish(
        color,
        roughness,
        height=height,
        strength=0.55,
        distance=0.00052
    )


# ---------------------------------------------------------------------
# Worn spiral cloth tape
# ---------------------------------------------------------------------

def make_tape():
    s = Surface(
        "Gaff | Frayed tar-black cloth tape",
        (0.025, 0.028, 0.027),
        0.0,
        0.64
    )

    cloth = s.noise(
        (186.0, 119.0, 174.0),
        0.8, 0.40, 0.08,
        (-0.13, 0.27, 0.072)
    )

    wear = s.noise(
        (35.0, 13.0, 31.0),
        1.4, 0.43, 0.17,
        (-0.37, 0.15, 0.235)
    )

    wander = s.noise(
        (19.0, 6.9, 23.0),
        1.1, 0.39, 0.12,
        (0.51, -0.24, 0.19)
    )

    torn = s.noise(
        (128.0, 38.0, 114.0),
        0.9, 0.41, 0.18,
        (0.18, 0.22, -0.12)
    )

    dried_glue = s.noise(
        (91.0, 53.0, 83.0),
        1.1, 0.42, 0.14,
        (-0.052, -0.163, 0.047)
    )

    # A continuous slanted overlap with a raised leading edge.
    phase, wave = s.winding(
        0.0208,
        wander,
        torn,
        0.47,
        0.093
    )

    seam_distance = s.minimum(
        phase,
        s.sub(1.0, phase),
        10
    )

    seam = s.remap(
        seam_distance,
        0.005, 0.098,
        1.0, 0.0,
        11
    )

    raised = s.mul(
        s.remap(phase, 0.012, 0.104, 0.0, 1.0, 11),
        s.remap(phase, 0.104, 0.350, 1.0, 0.0, 11),
        12
    )

    pressure_variation = s.remap(
        wear, 0.26, 0.72, 0.44, 1.0
    )

    raised = s.mul(raised, pressure_variation, 13)
    seam = s.mul(
        seam,
        s.remap(torn, 0.23, 0.71, 0.58, 1.0),
        13
    )

    # Two broken fibre directions suggest the compressed cloth weave.
    weave_a = s.noise(
        (218.0, 55.0, 207.0),
        0.6, 0.37, 0.09,
        (0.09, -0.11, 0.15)
    )

    weave_b = s.noise(
        (67.0, 208.0, 76.0),
        0.6, 0.37, 0.10,
        (-0.11, 0.24, 0.065)
    )

    weave = s.add(
        s.mul(weave_a, 0.55),
        s.mul(weave_b, 0.45)
    )

    base = s.mix(
        s.remap(cloth, 0.29, 0.72),
        (0.0050, 0.0065, 0.0070),
        (0.035, 0.039, 0.038),
        11
    )

    base = s.mix(
        s.remap(weave, 0.32, 0.68, 0.0, 0.24),
        base,
        (0.066, 0.064, 0.056),
        12
    )

    base = s.mix(
        s.mul(seam, 0.86),
        base,
        (0.0028, 0.0034, 0.0036),
        14
    )

    base = s.mix(
        s.mul(raised, 0.42),
        base,
        (0.056, 0.054, 0.046),
        15
    )

    # Irregular tape terminations are entirely material-driven.
    rear_signed = s.sub(
        0.140,
        s.absolute(s.y)
    )

    front_signed = s.sub(
        0.150,
        s.absolute(s.add(s.y, 0.800))
    )

    signed_edge = s.maximum(rear_signed, front_signed)

    angle = s.math('ARCTAN2', s.z, s.x, 4)

    end_slant = s.math(
        'SINE',
        s.add(angle, s.mul(s.y, 7.7)),
        col=7
    )

    irregular_edge = s.add(
        s.mul(s.sub(torn, 0.5), 0.0094),
        s.mul(end_slant, 0.00165)
    )

    irregular_edge = s.add(
        irregular_edge,
        s.mul(s.sub(wander, 0.5), 0.0040)
    )

    signed_edge = s.add(signed_edge, irregular_edge, 10)

    edge = s.absolute(signed_edge, 11)

    tape_mask = s.remap(
        signed_edge, -0.0031, 0.0015, 0.0, 1.0, 12
    )

    fray = s.mul(
        s.remap(edge, 0.0005, 0.0115, 1.0, 0.0, 12),
        s.remap(cloth, 0.27, 0.70, 0.20, 0.93),
        13
    )

    lifted = s.mul(
        s.remap(edge, 0.0002, 0.0072, 1.0, 0.0, 12),
        s.remap(torn, 0.36, 0.68, 0.07, 1.0),
        13
    )

    adhesive = s.mul(
        s.remap(edge, 0.001, 0.014, 1.0, 0.0, 12),
        s.remap(dried_glue, 0.38, 0.69, 0.0, 0.80),
        13
    )

    hand = s.mul(
        s.remap(signed_edge, 0.014, 0.104),
        s.remap(wear, 0.24, 0.70, 0.44, 1.0),
        13
    )

    palm = s.remap(
        s.add(
            s.mul(s.z, 31.0),
            s.mul(s.x, -18.0)
        ),
        -0.55, 0.52, 0.67, 1.0
    )

    hand = s.mul(hand, palm, 14)

    # Compressed cloth is grey and burnished in the palm areas.
    base = s.mix(
        s.mul(hand, 0.78),
        base,
        (0.078, 0.081, 0.076),
        16
    )

    dry_rub = s.mul(
        s.remap(torn, 0.46, 0.72),
        s.remap(wander, 0.37, 0.67, 0.0, 0.41)
    )

    base = s.mix(
        dry_rub,
        base,
        (0.115, 0.105, 0.085),
        17
    )

    loose_fibres = s.mix(
        s.remap(weave_a, 0.31, 0.72),
        (0.063, 0.058, 0.043),
        (0.243, 0.211, 0.153),
        15
    )

    base = s.mix(fray, base, loose_fibres, 18)

    base = s.mix(
        s.mul(adhesive, 0.67),
        base,
        (0.104, 0.069, 0.030),
        19
    )

    dirt = s.mul(
        s.maximum(
            s.mul(seam, 0.45),
            s.remap(edge, 0.002, 0.019, 1.0, 0.0)
        ),
        s.remap(wear, 0.31, 0.67, 0.13, 0.67)
    )

    base = s.mix(
        dirt,
        base,
        (0.021, 0.017, 0.011),
        20
    )

    exposed_ash = s.mix(
        s.remap(torn, 0.26, 0.71),
        (0.071, 0.044, 0.022),
        (0.239, 0.170, 0.092),
        17
    )

    base = s.mix(tape_mask, exposed_ash, base, 21)

    rough = s.remap(cloth, 0.24, 0.74, 0.64, 0.82)
    rough = s.sub(rough, s.mul(hand, 0.35), 14)
    rough = s.add(rough, s.mul(fray, 0.095), 15)
    rough = s.sub(rough, s.mul(adhesive, 0.19), 16)
    rough = s.add(rough, s.mul(seam, 0.050), 17)
    rough = s.lerp(tape_mask, 0.72, rough, 19)

    cloth_height = s.add(
        s.mul(weave, 0.35),
        s.mul(cloth, 0.23),
        13
    )

    cloth_height = s.mul(
        cloth_height,
        s.sub(1.0, s.mul(hand, 0.52)),
        14
    )

    height = s.add(cloth_height, s.mul(raised, 0.57), 15)
    height = s.sub(height, s.mul(seam, 0.29), 16)
    height = s.add(height, s.mul(fray, 0.42), 17)
    height = s.add(height, s.mul(lifted, 0.65), 18)
    height = s.add(height, s.mul(adhesive, 0.12), 19)
    height = s.mul(height, tape_mask, 20)

    return s.finish(
        base,
        rough,
        height=height,
        strength=0.69,
        distance=0.00068
    )


# ---------------------------------------------------------------------
# Rounded black rubber end cap
# ---------------------------------------------------------------------

def make_rubber():
    s = Surface(
        "Gaff | Scuffed rolled-lip rubber",
        (0.018, 0.021, 0.020),
        0.0,
        0.61
    )

    rubber = s.noise(
        (135.0, 104.0, 128.0),
        0.9, 0.40, 0.10
    )

    scuff = s.noise(
        (51.0, 26.0, 43.0),
        1.3, 0.43, 0.21,
        (0.14, -0.11, 0.28)
    )

    ground = s.noise(
        (110.0, 57.0, 81.0),
        0.8, 0.39, 0.14,
        (-0.08, 0.045, 0.19)
    )

    base = s.mix(
        s.remap(rubber, 0.29, 0.72),
        (0.0055, 0.0070, 0.0075),
        (0.031, 0.034, 0.032),
        10
    )

    end = s.remap(s.y, 0.223, 0.249, 0.07, 1.0)

    worn = s.mul(
        end,
        s.remap(scuff, 0.32, 0.69, 0.13, 0.84)
    )

    lip = s.remap(
        s.absolute(s.sub(s.y, 0.2122)),
        0.0004, 0.0052, 1.0, 0.0
    )

    worn = s.maximum(
        worn,
        s.mul(
            lip,
            s.remap(ground, 0.36, 0.69, 0.04, 0.61)
        )
    )

    base = s.mix(
        worn,
        base,
        (0.102, 0.096, 0.079),
        12
    )

    scrape = s.mul(
        s.remap(ground, 0.47, 0.71),
        s.remap(scuff, 0.37, 0.68, 0.05, 0.61)
    )

    base = s.mix(
        scrape,
        base,
        (0.144, 0.133, 0.107),
        13
    )

    recess = s.remap(
        s.absolute(s.sub(s.y, 0.2160)),
        0.0003, 0.0046, 1.0, 0.0
    )

    seat = s.remap(s.y, 0.207, 0.214, 1.0, 0.0)

    salt = s.mul(
        s.maximum(seat, s.mul(recess, 0.71)),
        s.remap(rubber, 0.41, 0.70, 0.0, 0.57)
    )

    base = s.mix(
        salt,
        base,
        (0.318, 0.294, 0.236),
        14
    )

    rough = s.remap(rubber, 0.27, 0.72, 0.51, 0.68)
    rough = s.add(rough, s.mul(worn, 0.14), 12)
    rough = s.sub(rough, s.mul(scrape, 0.11), 13)

    height = s.sub(
        s.mul(rubber, 0.37),
        s.mul(scrape, 0.47)
    )

    height = s.add(height, s.mul(salt, 0.29), 13)

    return s.finish(
        base,
        rough,
        height=height,
        strength=0.38,
        distance=0.00037
    )


# ---------------------------------------------------------------------
# Tarred twine, consolidated serving and chipped amber epoxy
# ---------------------------------------------------------------------

def make_binding():
    s = Surface(
        "Gaff | Tarred twine and chipped amber epoxy",
        (0.074, 0.046, 0.021),
        0.0,
        0.43
    )

    resin = s.noise(
        (62.0, 32.0, 57.0),
        1.4, 0.43, 0.18
    )

    cord = s.noise(
        (169.0, 93.0, 154.0),
        0.8, 0.39, 0.10,
        (0.22, -0.28, 0.045)
    )

    wander = s.noise(
        (22.0, 11.0, 24.0),
        1.0, 0.38, 0.12,
        (-0.27, 0.19, 0.22)
    )

    staining = s.noise(
        (73.0, 42.0, 66.0),
        1.1, 0.41, 0.15,
        (0.093, 0.118, -0.073)
    )

    chips = s.noise(
        (107.0, 75.0, 96.0),
        0.9, 0.41, 0.13,
        (-0.115, -0.18, 0.214)
    )

    phase, wave = s.winding(
        0.00455,
        wander,
        cord,
        0.51,
        0.105
    )

    cord_round = s.remap(
        wave, -0.97, 0.96, 0.0, 1.0, 11
    )

    valley = s.remap(
        wave, -0.98, -0.22, 1.0, 0.0, 11
    )

    cord_round = s.mul(
        cord_round,
        s.remap(cord, 0.23, 0.72, 0.72, 1.0),
        12
    )

    twine = s.mix(
        s.remap(cord, 0.26, 0.71),
        (0.010, 0.008, 0.005),
        (0.089, 0.055, 0.025),
        11
    )

    twine = s.mix(
        s.mul(cord_round, 0.70),
        twine,
        (0.138, 0.092, 0.045),
        13
    )

    twine = s.mix(
        s.mul(valley, 0.88),
        twine,
        (0.008, 0.006, 0.004),
        14
    )

    boundaries = s.edge_distance((-1.820, -1.967))

    edge = s.remap(
        boundaries, 0.001, 0.015, 1.0, 0.0
    )

    epoxy = s.mix(
        s.remap(staining, 0.28, 0.70),
        (0.048, 0.024, 0.008),
        (0.270, 0.151, 0.044),
        13
    )

    epoxy_coverage = s.remap(
        resin, 0.27, 0.71, 0.20, 0.74
    )

    epoxy_coverage = s.maximum(
        epoxy_coverage,
        s.mul(edge, 0.76)
    )

    chip = s.mul(
        s.remap(chips, 0.50, 0.68),
        s.remap(resin, 0.29, 0.65, 0.92, 0.25)
    )

    chip = s.maximum(
        chip,
        s.mul(
            edge,
            s.remap(chips, 0.39, 0.69, 0.0, 0.85)
        )
    )

    epoxy_coverage = s.mul(
        epoxy_coverage,
        s.invert(s.mul(chip, 0.92)),
        14
    )

    base = s.mix(epoxy_coverage, twine, epoxy, 15)

    chip_lip = s.mul(
        s.remap(chips, 0.41, 0.55),
        s.remap(chips, 0.55, 0.67, 1.0, 0.0)
    )

    chip_lip = s.mul(
        chip_lip,
        s.remap(resin, 0.29, 0.63, 0.53, 0.07)
    )

    base = s.mix(
        chip_lip,
        base,
        (0.313, 0.201, 0.084),
        16
    )

    pin_left = s.distance((-0.0135, PIN_Y, PIN_Z))
    pin_right = s.distance((0.0135, PIN_Y, PIN_Z))

    pin_distance = s.minimum(pin_left, pin_right)

    pin_stain = s.mul(
        s.remap(pin_distance, 0.003, 0.018, 1.0, 0.0),
        s.remap(staining, 0.26, 0.67, 0.21, 0.88)
    )

    base = s.mix(
        pin_stain,
        base,
        (0.115, 0.044, 0.011),
        17
    )

    residue = s.mul(
        s.maximum(
            edge,
            s.remap(pin_distance, 0.0027, 0.009, 1.0, 0.0)
        ),
        s.remap(staining, 0.42, 0.73, 0.0, 0.73)
    )

    base = s.mix(
        residue,
        base,
        (0.401, 0.363, 0.270),
        18
    )

    rough = s.remap(cord, 0.24, 0.73, 0.51, 0.69)
    rough = s.sub(rough, s.mul(epoxy_coverage, 0.35), 14)
    rough = s.add(rough, s.mul(chip, 0.12), 15)
    rough = s.add(rough, s.mul(residue, 0.16), 16)

    winding_height = s.sub(
        s.mul(cord_round, 0.79),
        s.mul(valley, 0.21)
    )

    winding_height = s.mul(
        winding_height,
        s.sub(1.0, s.mul(epoxy_coverage, 0.57)),
        14
    )

    height = s.add(
        winding_height,
        s.mul(cord, 0.19),
        15
    )

    height = s.add(
        height,
        s.mul(epoxy_coverage, 0.31),
        16
    )

    height = s.sub(height, s.mul(chip, 0.38), 17)
    height = s.add(height, s.mul(chip_lip, 0.16), 18)
    height = s.add(height, s.mul(residue, 0.24), 19)

    return s.finish(
        base,
        rough,
        height=height,
        strength=0.72,
        distance=0.00084
    )


# ---------------------------------------------------------------------
# Worked marine stainless
# ---------------------------------------------------------------------

def make_stainless():
    s = Surface(
        "Gaff | Dull marine stainless and satin ground point",
        (0.407, 0.443, 0.457),
        1.0,
        0.35
    )

    steel = s.noise(
        (57.0, 24.0, 61.0),
        1.1, 0.41, 0.12
    )

    lengthwise = s.noise(
        (193.0, 15.0, 178.0),
        0.65, 0.38, 0.07,
        (0.093, 0.054, -0.071)
    )

    crosswise = s.noise(
        (152.0, 143.0, 20.0),
        0.7, 0.39, 0.07,
        (-0.056, 0.129, 0.094)
    )

    oxide = s.noise(
        (83.0, 49.0, 78.0),
        1.1, 0.41, 0.17,
        (0.148, -0.094, 0.186)
    )

    abrasion = s.noise(
        (136.0, 41.0, 144.0),
        0.9, 0.39, 0.11,
        (-0.072, 0.042, 0.139)
    )

    bend = s.remap(s.y, -2.145, -2.098, 1.0, 0.0)

    finish = s.lerp(
        bend, lengthwise, crosswise, 9
    )

    metal_color = s.mix(
        s.remap(steel, 0.26, 0.73),
        (0.263, 0.293, 0.306),
        (0.483, 0.511, 0.522),
        10
    )

    burnish = s.remap(finish, 0.32, 0.73, 0.0, 0.31)

    metal_color = s.mix(
        burnish,
        metal_color,
        (0.555, 0.586, 0.600),
        11
    )

    root = s.distance((0.0, NOSE_Y, SHANK_Z))

    tea_zone = s.remap(root, 0.004, 0.082, 1.0, 0.0)

    pin_zone = s.remap(
        s.y, -1.952, -1.906, 0.0, 0.78
    )

    tarnish_zone = s.maximum(tea_zone, pin_zone)

    tea = s.mul(
        tarnish_zone,
        s.remap(oxide, 0.26, 0.66, 0.24, 0.96)
    )

    stain_color = s.mix(
        s.remap(oxide, 0.32, 0.71),
        (0.077, 0.030, 0.009),
        (0.261, 0.113, 0.029),
        11
    )

    metal_color = s.mix(
        tea, metal_color, stain_color, 12
    )

    root_salt = s.mul(
        s.remap(root, 0.003, 0.024, 1.0, 0.0),
        s.remap(oxide, 0.42, 0.72, 0.0, 0.68)
    )

    metal_color = s.mix(
        root_salt,
        metal_color,
        (0.532, 0.513, 0.437),
        13
    )

    lower_leg = s.remap(
        s.z, -0.084, -0.059, 1.0, 0.0
    )

    point = s.mul(
        lower_leg,
        s.remap(s.y, -2.069, -2.012)
    )

    satin = s.noise(
        (246.0, 28.0, 213.0),
        0.5, 0.36, 0.055,
        (0.041, -0.071, 0.024)
    )

    satin_color = s.mix(
        s.remap(satin, 0.29, 0.73),
        (0.446, 0.477, 0.490),
        (0.650, 0.675, 0.681),
        13
    )

    metal_color = s.mix(
        s.mul(point, 0.92),
        metal_color,
        satin_color,
        14
    )

    rub = s.mul(
        s.remap(abrasion, 0.46, 0.70),
        s.remap(steel, 0.33, 0.67, 0.02, 0.34)
    )

    metal_color = s.mix(
        rub,
        metal_color,
        (0.540, 0.573, 0.582),
        15
    )

    rough = s.remap(finish, 0.24, 0.76, 0.30, 0.43)
    rough = s.add(rough, s.mul(tea, 0.204), 12)
    rough = s.add(rough, s.mul(root_salt, 0.23), 13)
    rough = s.sub(rough, s.mul(rub, 0.13), 14)

    point_rough = s.remap(
        satin, 0.24, 0.74, 0.165, 0.255
    )

    rough = s.lerp(point, rough, point_rough, 16)

    metallic = s.sub(1.0, s.mul(tea, 0.51), 12)

    metallic = s.mul(
        metallic,
        s.sub(1.0, s.mul(root_salt, 0.95)),
        13
    )

    height = s.lerp(point, finish, satin, 13)
    height = s.mul(height, 0.39)
    height = s.add(height, s.mul(tea, 0.31), 14)
    height = s.add(height, s.mul(root_salt, 0.48), 15)
    height = s.sub(height, s.mul(rub, 0.17), 16)

    return s.finish(
        metal_color,
        rough,
        metallic,
        height,
        strength=0.31,
        distance=0.00016
    )


materials = [
    make_ash(),
    make_tape(),
    make_rubber(),
    make_binding(),
    make_stainless()
]

ASH, TAPE, RUBBER, BINDING, STEEL = range(5)


# ---------------------------------------------------------------------
# Indexed mesh assembly
# ---------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_normals = []
face_smooth = []
seam_edges = set()


def unit(value):
    n = Vector(value)

    if n.length_squared < 1.0e-20:
        return Vector((0.0, 0.0, 1.0))

    n.normalize()
    return n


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


def face(indices, material, normals=None):
    indices = tuple(indices)

    assert len(indices) >= 3
    assert len(set(indices)) == len(indices)

    faces.append(indices)
    face_materials.append(material)

    if normals is None:
        # Newell normal supports the concave end of the carved channel.
        n = Vector((0.0, 0.0, 0.0))

        for i, a in enumerate(indices):
            p = position(a)
            q = position(indices[(i + 1) % len(indices)])

            n.x += (p.y - q.y) * (p.z + q.z)
            n.y += (p.z - q.z) * (p.x + q.x)
            n.z += (p.x - q.x) * (p.y + q.y)

        assert n.length_squared > 1.0e-20

        normal = tuple(unit(n))

        face_normals.append([normal] * len(indices))
        face_smooth.append(False)

    else:
        assert len(normals) == len(indices)

        face_normals.append([
            tuple(unit(n)) for n in normals
        ])

        face_smooth.append(True)


def bridge(a, b, material, normals_a, normals_b, seam_index=0):
    count = len(a)
    assert len(b) == count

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
            )
        )

    if seam_index is not None:
        seam(a[seam_index % count], b[seam_index % count])


def close_ring(ring, material, reverse=False):
    indices = list(ring)

    if reverse:
        indices.reverse()

    face(indices, material)
    mark_ring(ring)


def triangle_total():
    return sum(len(f) - 2 for f in faces)


def ring_normals(rings, row, split_corners=None):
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


def circular_normals(count, axial_bias=0.0):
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


# ---------------------------------------------------------------------
# Integrated ash pole, tape thickness and rolled rubber butt
# ---------------------------------------------------------------------

# Each shoulder is a real radius transition.
# Ragged tape cuts, overlap edges, weave and damage remain in the shader.
#
# Y, radius, material of the span ending at this profile

profiles = [
    ( 0.25000, 0.01260, None),
    ( 0.24935, 0.01525, RUBBER),
    ( 0.24760, 0.01730, RUBBER),
    ( 0.24500, 0.01820, RUBBER),
    ( 0.24100, 0.01845, RUBBER),
    ( 0.21600, 0.01765, RUBBER),
    ( 0.21440, 0.01845, RUBBER),
    ( 0.21220, 0.01898, RUBBER),
    ( 0.20990, 0.01848, RUBBER),
    ( 0.20830, 0.01715, RUBBER),
    ( 0.20700, 0.01500, RUBBER),

    ( 0.14000, 0.01500, ASH),
    ( 0.13650, 0.01635, TAPE),
    (-0.13650, 0.01635, TAPE),
    (-0.14000, 0.01500, TAPE),

    (-0.39500, 0.01500, ASH),

    (-0.65000, 0.01500, ASH),
    (-0.65350, 0.01640, TAPE),
    (-0.94650, 0.01640, TAPE),
    (-0.95000, 0.01500, TAPE),

    (-1.24000, 0.01500, ASH),
    (-1.53000, 0.01500, ASH),
    (-1.82000, 0.01500, ASH),
    (-1.84600, 0.01500, ASH),
    (GROOVE_Y, 0.01500, ASH)
]

shaft = [
    round_ring(y, radius)
    for y, radius, material in profiles
]

# The underside of the ash is pared flat at the start of the channel.
# The serving covers this transition.
channel_radius = 0.00436
last_shaft_ring = shaft[-1]

for i in range(SHAFT_SIDES):
    index = last_shaft_ring[i]
    x, y, z = vertices[index]

    if i == 0:
        x, z = 0.0, SHANK_Z

    elif i == 1:
        x, z = channel_radius, SHANK_Z

    elif i == SHAFT_SIDES - 1:
        x, z = -channel_radius, SHANK_Z

    elif i == 2:
        x, z = 0.01035, SHANK_Z

    elif i == SHAFT_SIDES - 2:
        x, z = -0.01035, SHANK_Z

    vertices[index] = (x, y, z)


close_ring(shaft[0], RUBBER, reverse=True)

# Rounded end-cap profile, including the rolled lip.
cap_rows = shaft[:11]

cap_normals = [
    ring_normals(cap_rows, k)
    for k in range(len(cap_rows))
]

cap_normals[0] = circular_normals(SHAFT_SIDES, 5.3)
cap_normals[-1] = circular_normals(SHAFT_SIDES, -1.7)

for k in range(1, 11):
    bridge(
        shaft[k - 1],
        shaft[k],
        RUBBER,
        cap_normals[k - 1],
        cap_normals[k],
        0
    )

mark_ring(shaft[10])

# Straight sections use exact radial normals.
straight_normals = circular_normals(SHAFT_SIDES)

for k in range(11, len(shaft)):
    material = profiles[k][2]
    na = straight_normals
    nb = straight_normals

    if k in (12, 17):
        na = circular_normals(SHAFT_SIDES, 0.57)
        nb = circular_normals(SHAFT_SIDES, 0.13)

    elif k in (14, 19):
        na = circular_normals(SHAFT_SIDES, -0.13)
        nb = circular_normals(SHAFT_SIDES, -0.57)

    elif k == 24:
        na = ring_normals(shaft[22:25], 1)
        nb = ring_normals(shaft[22:25], 2)

    bridge(
        shaft[k - 1],
        shaft[k],
        material,
        na,
        nb,
        0
    )

# Existing profile rings divide the long pole into compact charts.
# All vertices remain welded along these seams.

for k in (11, 14, 15, 16, 19, 20, 21, 22, 24):
    mark_ring(shaft[k])


# ---------------------------------------------------------------------
# Carved 120 mm hook channel and rounded ash nose
# ---------------------------------------------------------------------

# The groove is an open semicircular channel cut into the underside.
# Its radius gives the wire a small interference fit in the bedding.

channel_start = []

for k in range(7):
    if k == 0:
        channel_start.append(last_shaft_ring[13])

    elif k == 6:
        channel_start.append(last_shaft_ring[1])

    else:
        angle = PI * k / 6.0

        channel_start.append(vertex((
            -channel_radius * math.cos(angle),
            GROOVE_Y,
            SHANK_Z + channel_radius * math.sin(angle)
        )))

# Close the recessed starting wall using the old central shaft vertex.
# The tang penetrates this wall beneath the serving.

back_centre = last_shaft_ring[0]

for k in range(6):
    face(
        (
            back_centre,
            channel_start[k + 1],
            channel_start[k]
        ),
        ASH
    )

    seam(channel_start[k], channel_start[k + 1])

groove_start = channel_start + last_shaft_ring[2:13]

assert len(groove_start) == 18

groove_rows = [groove_start]

# Slight asymmetry on the exposed wood gives the nose a worked edge.
# The channel remains accurately seated against the steel.

nose_profiles = [
    (-1.97830, 1.000, 0.000),
    (-1.98255, 0.938, 0.115),
    (NOSE_Y,   0.804, 0.305)
]

nose_edge_variation = {
    2: 0.00015,
    3: -0.00028,
    4: 0.00009,
    5: -0.00018,
    6: -0.00056,
    7: 0.00013,
    8: -0.00012,
    9: 0.00008,
    10: -0.00037,
    11: 0.00012,
    12: -0.00020
}

for row_number, (y, scale, inset_angle) in enumerate(nose_profiles):
    ring = []

    for k in range(7):
        angle = (
            inset_angle +
            (PI - 2.0 * inset_angle) * k / 6.0
        )

        ring.append(vertex((
            -channel_radius * math.cos(angle),
            y,
            SHANK_Z + channel_radius * math.sin(angle)
        )))

    for i in range(2, 13):
        x, unused_y, z = vertices[last_shaft_ring[i]]

        radial = Vector((x, 0.0, z))
        radial_length = radial.length
        direction = unit(radial)

        variation = (
            nose_edge_variation[i] *
            (0.0, 0.28, 1.0)[row_number]
        )

        target_length = radial_length * scale + variation

        x = direction.x * target_length
        z = direction.z * target_length

        ring.append(vertex((x, y, z)))

    assert len(ring) == 18
    groove_rows.append(ring)


groove_normals = [
    ring_normals(groove_rows, k)
    for k in range(len(groove_rows))
]

# Give the channel inward-facing radial normals.
# These point out of the solid ash and into the wire recess.

for row_number, ring in enumerate(groove_rows):
    for k in range(7):
        x, y, z = vertices[ring[k]]

        channel_normal = unit((
            -x,
            0.0,
            SHANK_Z - z
        ))

        if k in (0, 6):
            underside = Vector((0.0, 0.0, -1.0))

            channel_normal = unit(
                channel_normal * 0.69 +
                underside * 0.31
            )

        if row_number == len(groove_rows) - 1:
            channel_normal = unit(
                channel_normal +
                Vector((0.0, -0.53, 0.0))
            )

        groove_normals[row_number][k] = channel_normal


for k in range(1, len(groove_rows)):
    bridge(
        groove_rows[k - 1],
        groove_rows[k],
        ASH,
        groove_normals[k - 1],
        groove_normals[k],
        3
    )

    # Open the recessed channel as a separate narrow chart.
    seam(groove_rows[k - 1][0], groove_rows[k][0])
    seam(groove_rows[k - 1][6], groove_rows[k][6])

close_ring(groove_rows[-1], ASH)

shaft_triangle_count = triangle_total()

assert shaft_triangle_count == 814


# ---------------------------------------------------------------------
# Tarred serving and epoxy bedding
# ---------------------------------------------------------------------

# The outer profile follows the dressed wood and the steel tang.
# The serving's ends overlap the wood and the embedded shank.
# Individual twine turns are supplied by the material.

BIND_SIDES = 14

binding_profiles = [
    (-1.8200, 0.01472, 0.00),
    (-1.8218, 0.01584, 0.00),
    (-1.8248, 0.01654, 0.00),
    (-1.8460, 0.01656, 0.08),
    (-1.8730, 0.01651, 1.00),
    (-1.9550, 0.01651, 1.00),
    (-1.9627, 0.01643, 1.00),
    (-1.9656, 0.01591, 1.00),
    (-1.9670, 0.01452, 1.00)
]


def dressed_binding_xz(i, radius, amount):
    a = TAU * i / BIND_SIDES
    x = radius * math.sin(a)
    z = -radius * math.cos(a)

    # Compressed underside where the lashing passes over the tang.
    # The central low point follows the round wire.
    lower = {
        0: (0.00000, -0.01522),
        1: (0.00703, -0.01340),
        2: (0.01265, -0.01068),
        12: (-0.01265, -0.01068),
        13: (-0.00703, -0.01340)
    }

    if i in lower:
        tx, tz = lower[i]

        scale = radius / 0.01651

        tx *= scale
        tz *= scale

        x = x * (1.0 - amount) + tx * amount
        z = z * (1.0 - amount) + tz * amount

    return x, z


binding = []

for y, radius, amount in binding_profiles:
    ring = []

    for i in range(BIND_SIDES):
        x, z = dressed_binding_xz(i, radius, amount)
        ring.append(vertex((x, y, z)))

    binding.append(ring)

binding_normals = [
    ring_normals(binding, k)
    for k in range(len(binding))
]

close_ring(binding[0], BINDING, reverse=True)

for k in range(1, len(binding)):
    bridge(
        binding[k - 1],
        binding[k],
        BINDING,
        binding_normals[k - 1],
        binding_normals[k],
        0
    )

close_ring(binding[-1], BINDING)

binding_triangle_count = triangle_total() - shaft_triangle_count

assert binding_triangle_count == 248


# ---------------------------------------------------------------------
# Forged ten-sided stainless hook
# ---------------------------------------------------------------------

HOOK_SIDES = 10
BEND_RINGS = 16
HOOK_SEAM = 7


def hook_ring(y, z, angle, radius, taper=0.0):
    ring = []
    normals = []

    sa = math.sin(angle)
    ca = math.cos(angle)

    for i in range(HOOK_SIDES):
        a = TAU * i / HOOK_SIDES

        # One radial vertex is exactly on the outside of the crown.
        a += PI / HOOK_SIDES

        c = math.cos(a)
        sn = math.sin(a)

        radial = Vector((
            c,
            -sa * sn,
            ca * sn
        ))

        tangent = Vector((
            0.0,
            -ca,
            -sa
        ))

        p = Vector((0.0, y, z)) + radial * radius
        n = unit(radial + tangent * taper)

        ring.append(vertex(p))
        normals.append(n)

    return ring, normals


hook = []
hook_normals = []


def add_hook_ring(y, z, angle, radius, taper=0.0):
    ring, normals = hook_ring(y, z, angle, radius, taper)
    hook.append(ring)
    hook_normals.append(normals)


# The rear tang penetrates the shoulder behind the carved channel.
add_hook_ring(
    GROOVE_Y + 0.0025,
    SHANK_Z,
    0.0,
    WIRE_RADIUS
)

# Sixteen cross-sections through the semicircle.
# The small angular redistribution places one section at the exact crown
# while retaining tangent sections at both ends of the bend.

crown_step = 8
crown_offset = PI * crown_step / (BEND_RINGS - 1) - PI * 0.5

for step in range(BEND_RINGS):
    t = step / (BEND_RINGS - 1)

    angle = (
        PI * t -
        crown_offset *
        math.sin(PI * t) /
        math.sin(PI * crown_step / (BEND_RINGS - 1))
    )

    if step == 0:
        angle = 0.0

    elif step == crown_step:
        angle = PI * 0.5

    elif step == BEND_RINGS - 1:
        angle = PI

    y = TANGENCY_Y - BEND_RADIUS * math.sin(angle)

    z = (
        SHANK_Z -
        BEND_RADIUS * (1.0 - math.cos(angle))
    )

    add_hook_ring(y, z, angle, WIRE_RADIUS)

# Two ground sections make a long, progressively narrowing needle.
# The full-diameter shoulder blends into the ground point.

POINT_SHOULDER_Y = -2.0570
POINT_GRIND_Y = -2.0260
POINT_TIP_Y = -1.9980
POINT_GRIND_RADIUS = 0.00236

first_slope = (
    (WIRE_RADIUS - POINT_GRIND_RADIUS) /
    (POINT_GRIND_Y - POINT_SHOULDER_Y)
)

last_slope = (
    POINT_GRIND_RADIUS /
    (POINT_TIP_Y - POINT_GRIND_Y)
)

add_hook_ring(
    POINT_SHOULDER_Y,
    RETURN_Z,
    PI,
    WIRE_RADIUS,
    first_slope * 0.48
)

add_hook_ring(
    POINT_GRIND_Y,
    RETURN_Z,
    PI,
    POINT_GRIND_RADIUS,
    (first_slope + last_slope) * 0.5
)

assert len(hook) == 19

close_ring(hook[0], STEEL, reverse=True)

for k in range(1, len(hook)):
    bridge(
        hook[k - 1],
        hook[k],
        STEEL,
        hook_normals[k - 1],
        hook_normals[k],
        HOOK_SEAM
    )

# Separate the long tang and the curved return for automatic packing.
mark_ring(hook[1])
mark_ring(hook[1 + crown_step])
mark_ring(hook[16])

tip = vertex((0.0, POINT_TIP_Y, RETURN_Z))

last = hook[-1]

for i in range(HOOK_SIDES):
    j = (i + 1) % HOOK_SIDES

    mid_angle = (
        TAU * (i + 0.5) / HOOK_SIDES +
        PI / HOOK_SIDES
    )

    apex_normal = unit((
        math.cos(mid_angle),
        last_slope,
        -math.sin(mid_angle)
    ))

    face(
        (last[i], last[j], tip),
        STEEL,
        (
            hook_normals[-1][i],
            hook_normals[-1][j],
            apex_normal
        )
    )

seam(last[HOOK_SEAM], tip)

hook_triangle_count = (
    triangle_total() -
    shaft_triangle_count -
    binding_triangle_count
)

assert hook_triangle_count == 378


# ---------------------------------------------------------------------
# Conforming peened stainless retaining pin
# ---------------------------------------------------------------------

PIN_SIDES = 6


def binding_surface_x(z):
    # Intersect a horizontal line with the actual polygonal serving.
    # The seat and pin heads follow its sloping underside.

    profile = [
        dressed_binding_xz(i, 0.01651, 1.0)
        for i in range(BIND_SIDES)
    ]

    hits = []

    for i, (x0, z0) in enumerate(profile):
        x1, z1 = profile[(i + 1) % BIND_SIDES]

        if abs(z1 - z0) < 1.0e-12:
            continue

        t = (z - z0) / (z1 - z0)

        if -1.0e-8 <= t <= 1.0 + 1.0e-8:
            hits.append(x0 + (x1 - x0) * t)

    assert hits
    return max(hits)


def binding_outward(side, z):
    h = 0.00008

    dx_dz = (
        binding_surface_x(z + h) -
        binding_surface_x(z - h)
    ) / (2.0 * h)

    return unit((
        side,
        0.0,
        -dx_dz
    ))


def pin_ring(side, radius, lift, radial_weight):
    ring = []
    normals = []

    for i in range(PIN_SIDES):
        angle = TAU * i / PIN_SIDES + 0.19

        c = math.cos(angle)
        sn = math.sin(angle)

        y = PIN_Y + radius * c
        z = PIN_Z + radius * sn

        x = side * (binding_surface_x(z) + lift)

        outward = binding_outward(side, z)
        radial = Vector((0.0, c, sn))

        tangent = unit(
            radial - outward * radial.dot(outward)
        )

        n = unit(outward + tangent * radial_weight)

        ring.append(vertex((x, y, z)))
        normals.append(n)

    return ring, normals


pin_outer_left, pin_outer_left_n = pin_ring(
    -1.0, 0.00265, 0.00110, 0.31
)

pin_seat_left, pin_seat_left_n = pin_ring(
    -1.0, 0.00385, -0.00062, 2.10
)

pin_seat_right, pin_seat_right_n = pin_ring(
    1.0, 0.00385, -0.00062, 2.10
)

pin_outer_right, pin_outer_right_n = pin_ring(
    1.0, 0.00265, 0.00110, 0.31
)

bridge(
    pin_outer_left,
    pin_seat_left,
    STEEL,
    pin_outer_left_n,
    pin_seat_left_n,
    3
)

stem_normals = [
    unit((
        0.0,
        math.cos(TAU * i / PIN_SIDES + 0.19),
        math.sin(TAU * i / PIN_SIDES + 0.19)
    ))
    for i in range(PIN_SIDES)
]

bridge(
    pin_seat_left,
    pin_seat_right,
    STEEL,
    stem_normals,
    stem_normals,
    3
)

bridge(
    pin_seat_right,
    pin_outer_right,
    STEEL,
    pin_seat_right_n,
    pin_outer_right_n,
    3
)

mark_ring(pin_seat_left)
mark_ring(pin_seat_right)

for side, ring, normals in (
    (-1.0, pin_outer_left, pin_outer_left_n),
    (1.0, pin_outer_right, pin_outer_right_n)
):
    x = side * (binding_surface_x(PIN_Z) + 0.00158)

    centre = vertex((x, PIN_Y, PIN_Z))
    centre_normal = binding_outward(side, PIN_Z)

    for i in range(PIN_SIDES):
        j = (i + 1) % PIN_SIDES

        if side < 0.0:
            face(
                (centre, ring[j], ring[i]),
                STEEL,
                (centre_normal, normals[j], normals[i])
            )

        else:
            face(
                (centre, ring[i], ring[j]),
                STEEL,
                (centre_normal, normals[i], normals[j])
            )


# ---------------------------------------------------------------------
# Geometry validation
# ---------------------------------------------------------------------

triangle_count = triangle_total()

pin_triangle_count = (
    triangle_count -
    shaft_triangle_count -
    binding_triangle_count -
    hook_triangle_count
)

assert pin_triangle_count == 48
assert triangle_count == 1488
assert triangle_count <= 1500

# Each intersecting physical component is individually closed.
# The pole and its carved channel share actual welded boundaries.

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

# Confirm outward orientation of every closed component.
adjacency = {i: set() for i in range(len(vertices))}

for a, b in edge_use:
    adjacency[a].add(b)
    adjacency[b].add(a)

component_for_vertex = {}
component_count = 0

for start in range(len(vertices)):
    if start in component_for_vertex:
        continue

    stack = [start]
    component_for_vertex[start] = component_count

    while stack:
        a = stack.pop()

        for b in adjacency[a]:
            if b not in component_for_vertex:
                component_for_vertex[b] = component_count
                stack.append(b)

    component_count += 1

assert component_count == 4

component_volumes = [0.0] * component_count

for f in faces:
    component = component_for_vertex[f[0]]
    a = position(f[0])

    for i in range(1, len(f) - 1):
        b = position(f[i])
        c = position(f[i + 1])

        component_volumes[component] += (
            a.dot(b.cross(c)) / 6.0
        )

assert all(
    volume > 0.0 for volume in component_volumes
), "Inward-facing closed component"

minimum_y = min(v[1] for v in vertices)
maximum_y = max(v[1] for v in vertices)

assert math.isclose(
    maximum_y,
    0.250,
    rel_tol=0.0,
    abs_tol=EPSILON
)

assert math.isclose(
    minimum_y,
    -2.150,
    rel_tol=0.0,
    abs_tol=EPSILON
)

assert math.isclose(
    maximum_y - minimum_y,
    2.400,
    rel_tol=0.0,
    abs_tol=EPSILON
)

assert math.isclose(
    SHANK_Z - RETURN_Z,
    0.085,
    rel_tol=0.0,
    abs_tol=EPSILON
)

assert math.isclose(
    GROOVE_Y - NOSE_Y,
    0.120,
    rel_tol=0.0,
    abs_tol=EPSILON
)


# ---------------------------------------------------------------------
# Single finished game mesh
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("Gaff")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

loop_normals = []

for poly, material_index, smooth, normals in zip(
    mesh.polygons,
    face_materials,
    face_smooth,
    face_normals
):
    poly.material_index = material_index
    poly.use_smooth = smooth
    loop_normals.extend(normals)

for edge in mesh.edges:
    a, b = edge.vertices
    key = (min(a, b), max(a, b))

    if key in seam_edges:
        edge.use_seam = True

assert len(loop_normals) == len(mesh.loops)

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangle_count
assert len(mesh.loop_triangles) <= 1500
assert len(mesh.uv_layers) == 0

gaff = bpy.data.objects.new("Gaff", mesh)
bpy.context.scene.collection.objects.link(gaff)

gaff.location = (0.0, 0.0, 0.0)
gaff.rotation_euler = (0.0, 0.0, 0.0)
gaff.scale = (1.0, 1.0, 1.0)

# Downstream bake and packing requirements.
# Actual atlas occupancy is determined by the downstream UV packer.

gaff["bake_resolution"] = 1024
gaff["minimum_atlas_occupancy"] = 0.60
gaff["texture_set_count"] = 1
gaff["triangle_count"] = len(mesh.loop_triangles)
gaff["length_metres"] = 2.400
gaff["shaft_diameter_metres"] = 0.030
gaff["wire_diameter_metres"] = 0.009
gaff["hook_throat_metres"] = 0.085
gaff["groove_length_metres"] = 0.120
gaff["origin_description"] = "After-hand grip centre"
