import bpy
import bmesh
import mathutils
import math
import random


# Great skua, Stercorarius skua.
# Anatomical measurements are in millimetres.
# Colours are specified in sRGB and converted to scene-linear values.
# Mesh coordinates and object transforms are in metres.

SPECIES = {
    "name": "GreatSkua",
    "seed": 18743,
    "unit": 0.001,
    "triangle_limit": 6600,
    "shoulder": (60.0, -65.0, 28.0),
    "sitting_origin": (0.0, 0.0, -600.0),
    "flight_segments": 16,
    "sitting_segments": 20,

    # y, half width, dorsal height, ventral height
    "face": [
        (-233.0,  8.9, 55.6, 36.0),
        (-229.8, 13.9, 61.8, 30.9),
        (-224.5, 21.0, 70.2, 22.8),
        (-218.0, 26.7, 76.8, 16.5),
        (-210.0, 30.5, 80.0, 11.9),
        (-201.0, 32.1, 81.1,  8.9),
    ],
    "face_feather_point": (6.4, 2.8, 0.7),
    "face_detail_end": 62.0,
    "head_section_shift": 0.197,
    "brow_relief": 1.15,
    "socket_depth": 0.70,
    "flight_profile": [
        (-192, 33.0, 81.3,   6.0),
        (-183, 33.8, 81.0,   2.4),
        (-174, 34.9, 79.0,  -2.0),
        (-165, 36.7, 75.7,  -8.0),
        (-156, 39.0, 73.0, -14.5),
        (-147, 42.0, 71.7, -20.9),
        (-138, 45.2, 71.0, -27.2),
        (-129, 49.4, 70.7, -33.4),
        (-120, 54.0, 70.8, -39.0),
        (-111, 58.5, 71.3, -44.1),
        (-102, 63.1, 72.2, -49.3),
        ( -93, 66.9, 73.3, -53.0),
        ( -84, 69.6, 74.2, -56.5),
        ( -75, 71.5, 74.8, -59.2),
        ( -65, 72.5, 75.0, -61.4),
        ( -51, 73.0, 74.8, -63.5),
        ( -34, 72.7, 74.0, -64.7),
        ( -14, 71.4, 72.0, -65.0),
        (   8, 69.0, 69.5, -63.3),
        (  30, 65.4, 66.0, -59.0),
        (  51, 61.2, 62.0, -53.0),
        (  70, 56.8, 58.0, -45.0),
        (  87, 52.4, 53.5, -35.2),
        ( 101, 48.9, 49.5, -25.4),
        ( 115, 45.5, 45.5, -15.6),
        ( 128, 42.1, 41.5,  -6.9),
        ( 140, 39.8, 37.8,   0.4),
        ( 151, 38.0, 34.5,   6.8),
        ( 163, 37.2, 31.5,  12.5),
        ( 175, 37.5, 29.0,  17.0),
    ],
    "shoulder_swell": (0.112, -68.0, 67.0),

    "flight_tail": {
        "band": (212.0, 46.5, 22.7, 2.9),
        "tip": (280.0, 55.5, 22.5, 0.95),
        "wedge": 14.0,
        "arch": 3.9,
        "notch_scale": 1.0,
        "variation_scale": 1.0,
    },

    "sitting_head_offset": (12.0, 154.0),

    # Dorsal y/z, ventral y/z and half width
    "sitting_profile": [
        (-180, 235.0, -180, 162.0, 33.0),
        (-171, 234.7, -172, 159.9, 33.9),
        (-162, 232.6, -166, 156.8, 35.0),
        (-153, 228.5, -162, 152.4, 36.4),
        (-145, 222.6, -159, 147.0, 38.0),
        (-138, 215.2, -157, 140.7, 39.7),
        (-132, 207.0, -156, 134.0, 41.8),
        (-127, 199.0, -156, 126.0, 44.2),
        (-122, 191.0, -158, 118.0, 46.9),
        (-117, 183.0, -160, 110.0, 49.8),
        (-111, 175.0, -163, 102.0, 52.7),
        (-105, 167.0, -166,  93.0, 56.0),
        ( -98, 159.0, -169,  83.0, 59.3),
        ( -91, 151.0, -172,  73.0, 62.5),
        ( -82, 143.0, -174,  61.0, 65.2),
        ( -73, 136.0, -175,  49.0, 67.8),
        ( -62, 130.0, -175,  37.0, 70.2),
        ( -51, 125.0, -173,  24.0, 72.4),
        ( -35, 120.0, -168,  10.0, 74.4),
        ( -16, 117.0, -159,  -4.0, 76.0),
        (   5, 115.0, -145, -17.0, 77.3),
        (  30, 114.5, -122, -29.0, 78.0),
        (  55, 114.5,  -92, -38.0, 78.0),
        (  80, 114.5,  -53, -44.0, 76.5),
        ( 101, 114.0,  -10, -45.0, 73.0),
        ( 120, 113.5,   34, -41.0, 68.7),
        ( 135, 112.0,   69, -31.0, 62.7),
        ( 147, 109.5,  102, -10.0, 56.0),
        ( 156, 106.0,  128,  19.0, 49.0),
        ( 164, 101.4,  151,  47.0, 43.0),
        ( 174,  96.0,  174,  70.0, 37.5),
    ],

    # Torso ring, upper angular position, lower angular position,
    # shoulder fullness, lower feather lip fullness.
    # Angular positions use a twelve-step dorsal-to-ventral scale.
    "fold_stations": [
        (23, 3.50, 4.54, 0.30, 0.22),
        (24, 2.86, 5.08, 0.60, 0.48),
        (25, 2.26, 5.53, 0.85, 0.76),
        (26, 1.76, 5.84, 1.00, 0.93),
        (27, 1.35, 6.00, 1.04, 1.00),
        (28, 1.06, 6.06, 1.06, 1.00),
        (29, 0.89, 6.02, 1.04, 1.00),
        (30, 0.79, 5.95, 1.00, 0.98),
        (31, 0.73, 5.83, 0.97, 0.96),
        (32, 0.69, 5.72, 0.92, 0.94),
        (33, 0.67, 5.62, 0.87, 0.92),
        (34, 0.65, 5.50, 0.82, 0.90),
        (35, 0.63, 5.32, 0.78, 0.86),
    ],

    # Fraction across folded wing, outward distance, lip contribution
    "fold_section": [
        (0.000, -1.80,  0.00),
        (0.145,  2.20,  0.00),
        (0.330,  3.80,  0.00),
        (0.505,  4.45,  0.00),
        (0.695,  4.80,  0.35),
        (0.880,  4.80,  1.40),
        (0.988,  3.95,  1.75),
        (1.032,  1.25,  0.85),
        (0.966, -3.70, -0.25),
        (0.680, -6.50,  0.00),
        (0.360, -6.50,  0.00),
        (0.095, -5.30,  0.00),
    ],

    "fold_terminal": [
        ( 2.0,  93.2),
        ( 7.0,  98.2),
        (14.0,  99.6),
        (22.0,  99.0),
        (30.0,  96.8),
        (36.0,  92.5),
        (39.0,  87.6),
        (38.5,  84.8),
        (34.0,  82.8),
        (25.0,  84.4),
        (14.0,  87.8),
        ( 5.0,  90.4),
    ],

    # y, centre x, centre z, half width, half depth, crossover
    "fold_tips": [
        (185, 18.5, 92.8, 18.8, 7.9, 0.25),
        (200, 16.4, 93.0, 17.8, 6.4, 0.60),
        (219, 12.6, 94.3, 16.0, 5.3, 1.10),
        (237,  7.5, 96.4, 13.6, 4.1, 1.85),
        (254,  2.1, 99.3, 10.8, 3.3, 2.70),
        (270, -2.6,102.0,  7.2, 2.4, 3.15),
        (282, -6.0,104.0,  3.5, 1.5, 3.50),
    ],
    "fold_tip_pole": (-7.5, 286.0, 104.8, 3.5),
    "fold_tip_section": [
        (-1.00, -0.12),
        (-0.86,  0.53),
        (-0.56,  0.87),
        (-0.14,  1.00),
        ( 0.32,  0.91),
        ( 0.72,  0.65),
        ( 0.97,  0.26),
        ( 1.00, -0.17),
        ( 0.78, -0.59),
        ( 0.29, -0.88),
        (-0.37, -0.91),
        (-0.83, -0.65),
    ],
    "fold_start": -100.0,
    "fold_end": 286.0,

    "sitting_tail": {
        "band": (204.0, 42.5, 85.6, 4.5),
        "tip": (253.0, 44.0, 92.0, 1.45),
        "wedge": 10.0,
        "arch": 2.7,
        "notch_scale": 0.29,
        "variation_scale": 0.38,
    },
    "tail_feathers": 12,
    "tail_notches": [
        0.0, 3.2, 3.9, 3.0, 4.0, 3.6, 2.0,
        3.4, 4.1, 3.0, 3.7, 3.1, 0.0,
    ],
    "tail_variation": [
        -0.8, 0.1, -0.6, 0.5, -0.3, 0.5,
         0.3, 0.0, -0.6, 0.4, -0.7, -0.9,
    ],

    # The first horn section joins the feathered face directly.
    # The hook occupies the distal quarter of the bill.
    "bill": [
        (-241.0, 8.05, 54.6, 36.5),
        (-246.0, 7.70, 53.7, 37.0),
        (-251.0, 7.30, 53.0, 37.4),
        (-256.0, 6.95, 52.5, 37.8),
        (-261.0, 6.65, 52.2, 38.2),
        (-266.0, 6.35, 52.0, 38.4),
        (-270.0, 5.90, 51.0, 37.9),
        (-274.0, 5.05, 48.1, 35.0),
        (-277.0, 3.85, 43.8, 31.7),
        (-279.0, 2.45, 39.3, 30.5),
        (-279.7, 1.25, 36.3, 31.2),
    ],
    "bill_segments": 10,
    "bill_pole": (-280.0, 33.2),
    "bill_base_y": -230.0,
    "bill_seam_z": 41.0,
    "bill_plate": 23.8,
    "nostril": (15.8, 49.2, 3.65, 1.20),

    "eye": {
        "y": -207.6,
        "z": 53.6,
        "radius": 5.5,
        "segments": 14,
        "rings": [
            (1.060, -0.44),
            (0.930,  0.34),
            (0.570,  0.98),
        ],
        "height": 1.27,
        "back_depth": 1.65,
    },

    "feet": [
        (104.0, 14.0, -20.8, 4.9, 4.3),
        (120.0, 16.3, -10.5, 5.8, 4.6),
        (141.0, 18.5,   1.1, 9.6, 3.8),
        (157.0, 20.2,   9.2, 8.3, 2.7),
    ],
    "foot_poles": [(13.0, 98.0, -18.0), (21.5, 166.0, 13.0)],
    "foot_segments": 6,

    # Leading x/y, trailing x/y, thickness, feather division,
    # and the number of supplementary trailing-edge samples.
    "wing_outline": [
        ( 17, -101,  17, -25, 0.70, 1.000, 1),
        ( 29, -126,  29,   2, 0.97, 0.998, 1),
        ( 47, -143,  47,  17, 1.12, 0.995, 1),
        ( 69, -148,  69,  22, 1.15, 0.990, 1),
        ( 91, -147,  91,  24, 1.12, 0.988, 1),
        (113, -145, 113,  26, 1.09, 0.991, 1),
        (135, -143, 135,  27, 1.07, 0.986, 1),
        (157, -141, 157,  27, 1.05, 0.989, 1),
        (179, -140, 179,  27, 1.02, 0.987, 1),
        (201, -141, 201,  25, 1.00, 0.988, 1),
        (223, -144, 223,  20, 0.98, 0.985, 1),
        (244, -148, 245,  13, 0.96, 0.988, 1),
        (264, -152, 267,   4, 0.95, 0.985, 1),
        (284, -155, 292,  -5, 0.94, 0.984, 3),
        (300, -157, 323,  -3, 0.92, 0.982, 3),
        (316, -158, 356,   2, 0.90, 0.979, 3),
        (333, -158, 391,   9, 0.87, 0.976, 3),
        (351, -157, 431,  17, 0.84, 0.967, 3),
        (370, -155, 474,  24, 0.80, 0.955, 5),
        (391, -152, 523,  30, 0.75, 0.934, 5),
        (415, -148, 572,  29, 0.70, 0.909, 5),
        (440, -142, 617,  17, 0.63, 0.878, 5),
        (466, -134, 649,  -2, 0.53, 0.892, 5),
        (500, -123, 670, -22, 0.37, 1.000, 3),
        (533, -106, 665, -35, 0.12, 1.000, 0),
    ],
    "wing_root_pole": (12.0, -63.0, 27.5),
    "wing_wrist_index": 13,
    "wing_profile": [
        (0.000, 0.00),
        (0.018, 0.59),
        (0.084, 0.91),
        (0.240, 1.00),
        (0.465, 0.72),
        (0.735, 0.32),
    ],
    "wing_half_thickness": 10.6,
    "wing_edge_half_thickness": 0.95,
    "wing_camber": 9.1,
    "wing_level": 27.0,
    "wing_leading_drop": 4.0,
    "wing_outer_bow": 7.2,
    "wing_tip_fractions": {
        1: (0.51,),
        3: (0.19, 0.54, 0.84),
        5: (0.105, 0.285, 0.565, 0.805, 0.947),
    },
    "primary_tip_trim": [
        (0.008, 0.000, 0.005),
        (0.009, 0.000, 0.006),
        (0.010, 0.000, 0.008),
        (0.012, 0.000, 0.010),
        (0.015, 0.000, 0.012),
        (0.020, 0.004, 0.000, 0.008, 0.025),
        (0.027, 0.005, 0.000, 0.010, 0.033),
        (0.037, 0.008, 0.000, 0.013, 0.043),
        (0.044, 0.009, 0.000, 0.016, 0.048),
        (0.039, 0.008, 0.000, 0.006, 0.013),
        (0.000, 0.000, 0.000),
    ],

    "plumage": {
        "circumference_count": 28.0,
        "head_pitch": 10.8,
        "body_pitch": 17.4,
        "head_end": 67.0,
        "nape": (37.0, 91.0, 176.0),
        "cap": (27.0, 94.0),
        "wing_covert_pitch": 5.35,
        "flash_span": (1.08, 8.05),
        "flash_start": 0.315,
        "flash_end": 0.720,
        "fold_flash": (0.568, 0.704, 0.762, 0.936),
        "body_bump": 0.000165,
        "wing_bump": 0.000135,
        "fold_bump": 0.000145,
        "tail_bump": 0.000110,
    },

    "colours": {
        "deep":         (45,  35,  29),
        "brown":        (77,  57,  42),
        "umber":        (101, 74,  51),
        "warm":         (124, 89,  57),
        "ginger":       (158,111,  67),
        "straw":        (197,155,  99),
        "buff":         (211,177, 126),
        "cap":          (48,  37,  31),
        "face":         (77,  58,  44),
        "cheek":        (111, 82,  58),
        "eye_surround": (92,  68,  49),
        "belly_dark":   (65,  54,  46),
        "belly":        (98,  81,  66),
        "belly_light":  (121,101,  81),
        "flight_dark":  (37,  32,  29),
        "flight":       (60,  48,  40),
        "flight_edge":  (99,  78,  58),
        "underwing":    (62,  50,  42),
        "under_light":  (96,  78,  61),
        "white":        (229,228,222),
        "white_shade":  (173,164,143),
        "white_warm":   (220,215,198),
        "cream":        (225,220,205),
        "cream_root":   (191,178,150),
        "bill_dark":    (30,  28,  27),
        "bill":         (42,  40,  37),
        "bill_edge":    (67,  63,  55),
        "cere_dark":    (80,  77,  68),
        "cere":         (124,119,105),
        "cere_light":   (150,144,126),
        "eye":          (30,  28,  27),
        "iris":         (62,  40,  26),
        "iris_outer":   (44,  31,  23),
        "eye_edge":     (30,  28,  27),
        "foot":         (37,  34,  31),
        "foot_light":   (55,  49,  42),
    },
}

S = SPECIES
U = S["unit"]
PI = math.pi
TAU = 2.0 * PI
random.seed(S["seed"])


def clamp(x, lo=0.0, hi=1.0):
    return min(hi, max(lo, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def linear_channel(v):
    c = v / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def colour(name):
    return tuple(linear_channel(v) for v in S["colours"][name]) + (1.0,)


# ----------------------------------------------------------------------
# Material graph utilities
# ----------------------------------------------------------------------

class Shader:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.depth = {}
        self.rows = {}
        self.attributes = {}

    def node(self, kind, depth=0):
        n = self.nodes.new(kind)
        row = self.rows.get(depth, 0)
        self.rows[depth] = row + 1
        n.location = (depth * 196.0, -row * 212.0)
        self.depth[n] = depth
        return n

    def level(self, *args):
        return 1 + max(
            (self.depth.get(a.node, 0)
             for a in args if isinstance(a, bpy.types.NodeSocket)),
            default=-1
        )

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def op(self, operation, *args, saturate=False):
        n = self.node("ShaderNodeMath", self.level(*args))
        n.operation = operation
        n.use_clamp = saturate
        for i, value in enumerate(args):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def mad(self, a, b, c):
        return self.op('MULTIPLY_ADD', a, b, c)

    def inv(self, a):
        return self.sub(1.0, a)

    def sat(self, a):
        return self.op('MULTIPLY', a, 1.0, saturate=True)

    def abs(self, a):
        return self.op('ABSOLUTE', a)

    def fract(self, a):
        return self.op('FRACT', a)

    def floor(self, a):
        return self.op('FLOOR', a)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def square(self, a):
        return self.mul(a, a)

    def ramp(self, x, a, b):
        t = self.sat(self.mad(x, 1.0 / (b - a), -a / (b - a)))
        return self.mul(self.square(t), self.mad(t, -2.0, 3.0))

    def band(self, x, a, b, softness):
        return self.mul(
            self.ramp(x, a - softness, a + softness),
            self.inv(self.ramp(x, b - softness, b + softness))
        )

    def blend(self, a, b, t):
        return self.mad(self.sub(b, a), t, a)

    def mix(self, a, b, t):
        n = self.node("ShaderNodeMix", self.level(a, b, t))
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n.inputs[0], t)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def combine(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ", self.level(x, y, z))
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def attr(self, name):
        if name not in self.attributes:
            n = self.node("ShaderNodeAttribute")
            n.attribute_type = 'GEOMETRY'
            n.attribute_name = name
            n.label = name
            sep = self.node("ShaderNodeSeparateXYZ", 1)
            self.links.new(n.outputs['Vector'], sep.inputs[0])
            self.attributes[name] = tuple(
                sep.outputs[i] for i in range(3)
            )
        return self.attributes[name]

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.54):
        v = self.combine(x, y, z)
        n = self.node("ShaderNodeTexNoise", self.level(v))
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], v)
        n.inputs['Scale'].default_value = 1.0
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = roughness
        if 'Distortion' in n.inputs:
            n.inputs['Distortion'].default_value = 0.0
        if hasattr(n, "normalize"):
            n.normalize = True
        return n.outputs['Fac']

    def random_cell(self, x, y, seed):
        v = self.combine(x, y, seed)
        n = self.node("ShaderNodeTexWhiteNoise", self.level(v))
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], v)
        return n.outputs['Value']

    def centered(self, x, amplitude):
        return self.mad(x, amplitude, -0.5 * amplitude)

    def finish(self, base, roughness, height=None,
               distance=0.00014, strength=0.35):
        normal = None
        if height is not None:
            bump = self.node("ShaderNodeBump", self.level(height))
            bump.inputs['Distance'].default_value = distance
            bump.inputs['Strength'].default_value = strength
            self.put(bump.inputs['Height'], height)
            normal = bump.outputs['Normal']

        bsdf = self.node(
            "ShaderNodeBsdfPrincipled",
            self.level(base, roughness, normal)
        )
        self.put(bsdf.inputs['Base Color'], base)
        bsdf.inputs['Metallic'].default_value = 0.0
        self.put(bsdf.inputs['Roughness'], roughness)
        if normal is not None:
            self.put(bsdf.inputs['Normal'], normal)

        out = self.node(
            "ShaderNodeOutputMaterial", self.depth[bsdf] + 1
        )
        self.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
        return self.mat


# ----------------------------------------------------------------------
# Feather fields
# ----------------------------------------------------------------------

def feather_cells(g, across, along, seed):
    # The row spacing and transverse width drift independently.
    # Broad colour variation breaks up the visibility of individual vanes.
    width_noise = g.noise(
        g.mul(across, 0.21), g.mul(along, 0.23), seed, 2.3
    )
    length_noise = g.noise(
        g.mul(across, 0.31), g.mul(along, 0.24), seed + 3.4, 2.1
    )
    drift = g.noise(
        g.mul(across, 0.58), g.mul(along, 0.38), seed + 7.2, 1.8
    )
    x = g.add(across, g.centered(width_noise, 1.32))
    x = g.add(x, g.centered(drift, 0.32))
    y = g.add(along, g.centered(length_noise, 1.44))
    y = g.add(y, g.centered(drift, 0.23))

    row = g.floor(y)
    fy = g.fract(y)

    def vane(k):
        offset = g.random_cell(0.0, k, seed + 2.0)
        stagger = g.noise(
            g.mul(x, 0.47), k, seed + 4.0, 1.2
        )
        u = g.add(
            x,
            g.add(
                g.mul(k, 0.516),
                g.add(g.mul(offset, 0.65), g.centered(stagger, 0.47))
            )
        )
        cell = g.floor(u)
        lateral = g.mad(g.fract(u), 2.0, -1.0)
        dx = g.abs(lateral)
        tone = g.random_cell(cell, k, seed + 11.0)
        length = g.random_cell(cell, k, seed + 14.0)
        shape = g.random_cell(cell, k, seed + 18.0)
        arc = g.inv(g.square(dx))
        end = g.add(
            g.mad(arc, g.mad(shape, 0.225, 0.210), 0.235),
            g.centered(length, 0.205)
        )
        end = g.add(end, g.mul(lateral, g.centered(tone, 0.125)))
        side_fade = g.ramp(dx, 0.53, 1.0)
        tone = g.blend(tone, 0.5, g.mul(side_fade, 0.90))
        return tone, dx, end

    tone0, dx0, tip = vane(row)
    tone1, dx1, _ = vane(g.add(row, 1.0))

    edge_dist = g.sub(fy, tip)
    reveal = g.ramp(edge_dist, -0.14, 0.14)
    tone = g.blend(tone0, tone1, reveal)
    dx = g.blend(dx0, dx1, reveal)

    visibility = g.noise(
        g.mul(x, 0.58), g.mul(y, 0.48), seed + 20.0, 2.2
    )
    visibility = g.ramp(visibility, 0.32, 0.72)
    visibility = g.mul(
        visibility, g.inv(g.mul(g.ramp(dx0, 0.57, 1.0), 0.89))
    )

    rim = g.mul(
        g.inv(g.ramp(
            g.abs(g.add(edge_dist, 0.104)), 0.024, 0.218
        )),
        visibility
    )
    shadow = g.mul(
        g.mul(
            g.ramp(edge_dist, -0.04, 0.105),
            g.inv(g.ramp(edge_dist, 0.105, 0.31))
        ),
        visibility
    )

    grain = g.noise(
        g.mul(x, 3.05),
        g.add(g.mul(y, 0.66), g.mul(dx, 0.19)),
        seed + 23.0, 1.35
    )
    streak_noise = g.noise(
        g.mul(x, 1.62), g.mul(y, 0.37), seed + 27.0, 2.1
    )
    streak = g.ramp(
        g.add(streak_noise, g.centered(tone, 0.22)), 0.47, 0.765
    )
    streak = g.mul(streak, g.mad(g.inv(dx), 0.29, 0.71))

    height = g.add(
        g.add(g.mul(tone, 0.12), g.mul(rim, 0.25)),
        g.add(g.mul(g.inv(shadow), 0.30), g.mul(grain, 0.22))
    )
    return tone, rim, shadow, grain, streak, height


def body_feathers(g, length, angle, dorsal):
    p = S["plumage"]
    head = g.inv(g.ramp(length, 36.0, p["head_end"]))
    n0, n1, n2 = p["nape"]
    nape = g.mul(
        g.ramp(length, n0, n1),
        g.inv(g.ramp(length, n1, n2))
    )
    upper = g.ramp(dorsal, -0.48, 0.43)
    belly = g.inv(g.ramp(dorsal, -0.72, -0.055))
    cap = g.mul(
        g.inv(g.ramp(length, *p["cap"])),
        g.ramp(dorsal, 0.17, 0.70)
    )

    fine = g.minimum(length, p["head_end"])
    remainder = g.maximum(g.sub(length, p["head_end"]), 0.0)
    along = g.add(
        g.mul(fine, 1.0 / p["head_pitch"]),
        g.mul(remainder, 1.0 / p["body_pitch"])
    )
    across = g.mul(angle, p["circumference_count"])

    flow = g.noise(
        g.mul(across, 0.24), g.mul(along, 0.17), 8.0, 2.0
    )
    flowing_x = g.add(across, g.centered(flow, 0.65))

    tone, rim, shadow, grain, streak, height = feather_cells(
        g, flowing_x, along, 10.5
    )

    patches = g.noise(
        g.mul(flowing_x, 0.24), g.mul(along, 0.21), 41.5, 2.8
    )
    flecks = g.noise(
        g.mul(flowing_x, 0.86), g.mul(along, 0.31), 46.5, 2.3
    )
    slender = g.noise(
        g.mul(flowing_x, 2.42), g.mul(along, 0.32), 49.8, 1.7
    )
    silk = g.noise(
        g.mul(flowing_x, 3.15), g.mul(along, 0.37), 51.4, 1.25
    )

    mantle = g.mul(
        g.ramp(length, 94.0, 169.0),
        g.ramp(dorsal, -0.10, 0.53)
    )
    mantle = g.mul(
        mantle, g.inv(g.ramp(length, 374.0, 465.0))
    )

    variation = g.sat(
        g.add(
            g.mul(patches, 0.83),
            g.mul(g.blend(flecks, tone, mantle), 0.34)
        )
    )
    base = g.mix(colour("deep"), colour("umber"), variation)
    base = g.mix(
        base, colour("warm"),
        g.mul(g.ramp(flecks, 0.48, 0.76), 0.33)
    )

    grey = g.mix(
        colour("belly_dark"), colour("belly"),
        g.blend(patches, silk, 0.22)
    )
    grey = g.mix(
        grey, colour("belly_light"),
        g.mul(g.ramp(slender, 0.51, 0.80), 0.105)
    )
    base = g.mix(base, grey, g.mul(belly, 0.95))
    base = g.mix(base, colour("face"), g.mul(head, 0.48))
    base = g.mix(base, colour("cap"), g.mul(cap, 0.83))

    golden = g.mix(
        colour("ginger"), colour("straw"),
        g.sat(g.add(g.mul(nape, 0.65), g.mul(flecks, 0.42)))
    )
    golden = g.mix(
        golden, colour("buff"),
        g.mul(g.mul(nape, upper), g.ramp(flecks, 0.52, 0.76))
    )

    fine_gold = g.mul(
        g.ramp(slender, 0.50, 0.755),
        g.ramp(flecks, 0.37, 0.69)
    )
    neck_gold = g.mul(
        g.ramp(silk, 0.51, 0.75),
        g.ramp(flecks, 0.40, 0.67)
    )
    hair = g.sat(
        g.add(g.mul(fine_gold, 0.83), g.mul(neck_gold, 0.42))
    )
    markings = g.blend(
        hair,
        g.sat(g.add(g.mul(streak, 0.82), g.mul(fine_gold, 0.41))),
        mantle
    )
    streak_power = g.mul(
        g.mad(upper, 0.57, 0.12),
        g.mad(nape, 0.58, 0.82)
    )
    streak_power = g.mul(streak_power, g.inv(g.mul(cap, 0.75)))
    streak_power = g.mul(streak_power, g.inv(g.mul(head, 0.45)))
    base = g.mix(base, golden, g.mul(markings, streak_power))

    edging = g.mul(
        mantle, g.mul(rim, g.mad(tone, 0.14, 0.065))
    )
    base = g.mix(base, colour("ginger"), edging)
    base = g.mix(
        base, colour("deep"),
        g.mul(g.mul(shadow, mantle), 0.19)
    )
    base = g.mix(
        base, colour("warm"),
        g.mul(g.ramp(silk, 0.43, 0.78), 0.067)
    )

    facial_y, facial_z, _ = g.attr("anatomy")
    eye = S["eye"]
    dy = g.mul(g.sub(facial_y, eye["y"]), 1.0 / 16.5)
    dz = g.mul(g.sub(facial_z, eye["z"]), 1.0 / 11.8)
    dist = g.add(g.square(dy), g.square(dz))

    cheek = g.mul(
        g.inv(g.ramp(dist, 0.15, 1.86)),
        g.inv(g.ramp(dorsal, 0.35, 0.84))
    )
    base = g.mix(base, colour("cheek"), g.mul(cheek, 0.44))
    surround = g.inv(g.ramp(dist, 0.13, 0.57))
    base = g.mix(
        base, colour("eye_surround"), g.mul(surround, 0.55)
    )
    brow = g.mul(
        g.inv(g.ramp(g.abs(dy), 0.18, 0.86)),
        g.band(dz, 0.43, 0.92, 0.25)
    )
    base = g.mix(base, colour("deep"), g.mul(brow, 0.38))

    fine_height = g.mad(silk, 0.065, 0.37)
    height = g.blend(fine_height, height, mantle)
    rough = g.mad(g.blend(silk, patches, 0.6), 0.135, 0.729)
    return base, height, rough


def long_feathers(g, across, along, seed, under=0.0):
    bend = g.noise(
        g.mul(across, 0.47), g.mul(along, 1.95), seed, 1.7
    )
    f = g.add(across, g.centered(bend, 0.105))
    ident = g.floor(f)
    u = g.fract(f)
    tone = g.random_cell(ident, 1.0, seed + 4.0)
    edge = g.minimum(u, g.inv(u))
    shadow = g.inv(g.ramp(edge, 0.008, 0.145))
    shaft_pos = g.mad(tone, 0.115, 0.425)
    shaft_distance = g.abs(g.sub(u, shaft_pos))
    shaft = g.inv(g.ramp(shaft_distance, 0.017, 0.087))
    barb = g.noise(
        g.mul(f, 4.0),
        g.add(g.mul(along, 6.7), g.mul(shaft_distance, 1.78)),
        seed + 6.0, 1.25
    )
    softside = g.ramp(u, 0.04, 0.94)
    light = g.sat(
        g.add(
            g.add(g.mul(tone, 0.39), g.mul(softside, 0.26)),
            g.mul(barb, 0.36)
        )
    )
    base = g.mix(colour("flight_dark"), colour("flight"), light)
    base = g.mix(base, colour("underwing"), g.mul(under, 0.58))
    base = g.mix(base, colour("flight_edge"), g.mul(shaft, 0.235))
    base = g.mix(base, colour("flight_dark"), g.mul(shadow, 0.42))
    base = g.mix(
        base, colour("flight_edge"),
        g.mul(g.ramp(u, 0.79, 0.985), 0.145)
    )
    height = g.add(
        g.add(g.mul(g.inv(shadow), 0.41), g.mul(shaft, 0.20)),
        g.add(g.mul(barb, 0.14), g.mul(softside, 0.15))
    )
    return base, height, barb, shaft, shadow, tone


def feather_material(sitting_bird=False):
    g = Shader("Skua_RestingPlumage" if sitting_bird else "Skua_Plumage")
    length, angle, dorsal = g.attr("plume")
    base, height, rough = body_feathers(g, length, angle, dorsal)

    if sitting_bird:
        _, lateral, lip_shadow = g.attr("fold")
        soft_shadow = g.mul(
            lip_shadow,
            g.ramp(lateral, 3.2, 5.3)
        )
        base = g.mix(base, colour("deep"), g.mul(soft_shadow, 0.34))

    return g.finish(
        base, rough, height, S["plumage"]["body_bump"], 0.39
    )


def folded_wing_material():
    g = Shader("Skua_FoldedScapulars_Coverts_Quills")
    t, v, tucked = g.attr("plume")
    side, lip, _ = g.attr("fold")
    p = S["plumage"]

    curve = g.mul(g.square(g.inv(t)), 0.78)
    sweep = g.add(g.mul(g.inv(t), 1.32), curve)
    flow = g.add(g.mul(v, 7.55), sweep)
    flow = g.add(flow, g.mul(side, 0.027))

    flight, hf, barb, shaft, shadow, tone = long_feathers(
        g, flow, t, 53.0, tucked
    )

    ax = g.add(
        g.mul(flow, 1.36),
        g.mul(side, 4.17)
    )
    ay = g.add(
        g.mul(t, 17.2), g.mul(g.square(t), 1.2)
    )
    cell, rim, shade, grain, streak, hc = feather_cells(
        g, ax, ay, 57.0
    )

    patch = g.noise(
        g.mul(ax, 0.27), g.mul(ay, 0.30), 59.6, 2.6
    )
    cover = g.mix(
        colour("deep"), colour("umber"),
        g.sat(g.add(g.mul(cell, 0.43), g.mul(patch, 0.68)))
    )
    cover = g.mix(
        cover, colour("warm"),
        g.mul(g.ramp(grain, 0.44, 0.74), 0.29)
    )
    cover = g.mix(
        cover, colour("ginger"),
        g.mul(streak, g.mad(cell, 0.37, 0.21))
    )
    cover = g.mix(
        cover, colour("straw"),
        g.mul(g.mul(streak, rim), 0.24)
    )
    cover = g.mix(cover, colour("deep"), g.mul(shade, 0.21))

    scap_x = g.add(
        g.mul(v, 12.0),
        g.mul(g.inv(t), 1.48)
    )
    scap_y = g.mul(t, 23.0)
    sc, sr, ss, sg, sl, sh = feather_cells(
        g, scap_x, scap_y, 62.1
    )
    scapular = g.mix(
        colour("brown"), colour("umber"),
        g.blend(sc, patch, 0.54)
    )
    scapular = g.mix(
        scapular, colour("straw"),
        g.mul(sl, g.mad(sg, 0.32, 0.16))
    )
    scapular = g.mix(
        scapular, colour("ginger"), g.mul(sr, 0.153)
    )
    scapular = g.mix(
        scapular, colour("deep"), g.mul(ss, 0.17)
    )

    scap_end = g.add(
        g.mad(t, -0.57, 0.625),
        g.centered(patch, 0.14)
    )
    scap_mask = g.mul(
        g.inv(g.ramp(g.sub(v, scap_end), -0.066, 0.067)),
        g.inv(g.ramp(t, 0.34, 0.62))
    )
    cover = g.mix(cover, scapular, scap_mask)
    hc = g.blend(hc, sh, scap_mask)

    end_noise = g.noise(
        g.mul(flow, 0.82), g.mul(t, 1.4), 63.0, 1.8
    )
    covert_end = g.add(
        g.mad(v, -0.207, 0.703),
        g.centered(end_noise, 0.125)
    )
    curved_end = g.mul(
        g.square(g.mad(g.fract(flow), 2.0, -1.0)), 0.025
    )
    covert_end = g.sub(covert_end, curved_end)
    exposed = g.ramp(g.sub(t, covert_end), -0.045, 0.045)

    base = g.mix(cover, flight, exposed)

    a, b, c, d = p["fold_flash"]
    flash_t = g.add(
        t, g.add(g.centered(barb, 0.029), g.centered(tone, 0.046))
    )
    flash_v = g.add(v, g.centered(end_noise, 0.067))
    flash = g.mul(
        g.band(flash_t, a, b, 0.028),
        g.band(flash_v, c, d, 0.053)
    )
    flash = g.mul(flash, exposed)
    flash = g.mul(flash, g.inv(g.mul(shadow, 0.47)))
    ivory = g.mix(
        colour("white_shade"), colour("white_warm"), barb
    )
    base = g.mix(base, ivory, g.mul(flash, 0.69))

    base = g.mix(base, colour("deep"), g.mul(lip, 0.31))
    base = g.mix(base, colour("underwing"), g.mul(tucked, 0.73))

    height = g.blend(hc, hf, exposed)
    height = g.mul(height, g.inv(g.mul(flash, 0.57)))
    rough = g.mad(g.blend(grain, barb, exposed), 0.125, 0.739)
    return g.finish(base, rough, height, p["fold_bump"], 0.37)


def wing_material():
    g = Shader("Skua_Primaries_and_Coverts")
    span, chord, under = g.attr("plume")
    side, _, _ = g.attr("fold")
    p = S["plumage"]
    local_span = g.add(span, g.mul(side, 0.022))

    flight, hf, barb, shaft, shadow, tone = long_feathers(
        g, local_span, chord, 71.0, under
    )

    hand = g.ramp(span, -1.7, 3.4)
    outer = g.ramp(span, 6.8, 10.6)
    ax = g.add(
        g.mul(span, 1.48),
        g.add(g.mul(chord, 0.69), g.mul(side, 6.5))
    )
    ay = g.add(
        g.mul(chord, p["wing_covert_pitch"]),
        g.mul(g.square(chord), 0.42)
    )
    cell, rim, shade, grain, streak, hc = feather_cells(
        g, ax, ay, 78.0
    )

    patch = g.noise(
        g.mul(ax, 0.26), g.mul(ay, 0.42), 81.0, 2.8
    )
    cover = g.mix(
        colour("deep"), colour("umber"),
        g.sat(g.add(g.mul(cell, 0.43), g.mul(patch, 0.68)))
    )
    cover = g.mix(
        cover, colour("warm"),
        g.mul(g.ramp(grain, 0.43, 0.73), 0.30)
    )
    warm_streak = g.mix(colour("ginger"), colour("straw"), cell)
    cover = g.mix(
        cover, warm_streak,
        g.mul(streak, g.mad(g.inv(hand), 0.29, 0.23))
    )
    cover = g.mix(cover, colour("ginger"), g.mul(rim, 0.154))
    cover = g.mix(cover, colour("deep"), g.mul(shade, 0.22))

    under_cover = g.mix(
        colour("underwing"), colour("under_light"),
        g.blend(cell, patch, 0.52)
    )
    under_cover = g.mix(
        under_cover, colour("deep"), g.mul(shade, 0.16)
    )
    cover = g.mix(cover, under_cover, g.mul(under, 0.94))

    edge_noise = g.noise(g.mul(span, 0.78), 2.7, 83.0)
    curved_edge = g.mul(
        g.square(g.mad(g.fract(ax), 2.0, -1.0)), 0.030
    )
    border = g.add(
        g.blend(0.577, 0.350, hand),
        g.centered(edge_noise, 0.115)
    )
    border = g.sub(border, curved_edge)
    border = g.sub(border, g.mul(outer, 0.133))
    border = g.add(border, g.mul(under, 0.030))
    reveal = g.ramp(g.sub(chord, border), -0.029, 0.033)

    base = g.mix(cover, flight, reveal)
    leading = g.inv(g.ramp(chord, 0.0, 0.10))
    base = g.mix(base, colour("deep"), g.mul(leading, 0.26))

    # Each primary carries a different extent of pale vane.
    # The borders break into tapered cream barbs along the feather flow.
    start, end = p["flash_span"]
    primary = g.floor(local_span)
    vane = g.fract(local_span)
    vane_side = g.mad(vane, 2.0, -1.0)
    vane_edge = g.square(vane_side)
    primary_tone = g.random_cell(primary, 2.0, 85.4)
    primary_length = g.random_cell(primary, 4.0, 86.7)

    contrast = g.noise(
        g.mul(span, 0.97), g.mul(chord, 2.45), 86.0, 2.0
    )
    filaments = g.noise(
        g.mul(local_span, 6.4),
        g.add(g.mul(chord, 2.45), g.mul(vane_edge, 0.82)),
        87.6, 1.4
    )
    barb_flow = g.noise(
        g.mul(local_span, 3.4),
        g.add(g.mul(chord, 3.3), g.mul(vane_side, 0.94)),
        88.7, 1.7
    )

    ragged = g.add(
        g.centered(primary_length, 0.119),
        g.add(
            g.centered(contrast, 0.065),
            g.centered(filaments, 0.071)
        )
    )
    fringe = g.mul(vane_edge, 0.048)
    band_span = g.add(
        span,
        g.add(
            g.centered(contrast, 0.32),
            g.centered(barb_flow, 0.18)
        )
    )
    span_mask = g.band(band_span, start, end, 0.42)

    inner_taper = g.mul(
        g.inv(g.ramp(span, 1.0, 2.65)), 0.118
    )
    outer_taper = g.mul(
        g.ramp(span, 5.8, 8.15), 0.22
    )
    taper = g.add(inner_taper, outer_taper)
    flash_start = g.add(
        p["flash_start"],
        g.add(
            g.mul(taper, 0.38),
            g.add(
                g.centered(primary_tone, 0.083),
                g.centered(barb_flow, 0.058)
            )
        )
    )
    flash_end = g.sub(
        g.add(p["flash_end"], ragged),
        g.add(taper, fringe)
    )
    start_distance = g.sub(chord, flash_start)
    end_distance = g.sub(flash_end, chord)
    inside = g.minimum(start_distance, end_distance)

    flash = g.mul(
        span_mask,
        g.ramp(inside, -0.030, 0.038)
    )
    flash = g.mul(
        flash,
        g.ramp(g.sub(chord, border), -0.049, 0.032)
    )

    feather_fringe = g.inv(
        g.ramp(g.abs(inside), 0.015, 0.102)
    )
    feather_fringe = g.mul(
        feather_fringe, g.mul(g.inv(filaments), 0.34)
    )
    flash = g.mul(flash, g.inv(feather_fringe))
    flash = g.mul(flash, g.inv(g.mul(shadow, 0.20)))

    white = g.mix(
        colour("white_warm"), colour("white"),
        g.mad(barb, 0.51, 0.20)
    )
    white = g.mix(
        white, colour("cream"),
        g.mad(primary_tone, 0.30, 0.18)
    )
    white = g.mix(
        white, colour("white_shade"), g.mul(shadow, 0.36)
    )
    white = g.mix(
        white, colour("cream_root"),
        g.mul(
            g.inv(g.ramp(start_distance, 0.0, 0.105)), 0.34
        )
    )
    white = g.mix(
        white, colour("white_warm"), g.mul(shaft, 0.27)
    )
    base = g.mix(base, white, flash)

    height = g.blend(hc, hf, reveal)
    height = g.mul(height, g.inv(g.mul(flash, 0.52)))
    rough = g.mad(g.blend(grain, barb, reveal), 0.135, 0.725)
    return g.finish(base, rough, height, p["wing_bump"], 0.38)


def tail_material():
    g = Shader("Skua_Rectrices")
    across, along, under = g.attr("plume")
    base, h, barb, shaft, shadow, tone = long_feathers(
        g, across, along, 92.0, under
    )
    rump = g.noise(
        g.mul(across, 0.75), g.mul(along, 3.0), 93.5, 2.0
    )
    warm = g.mix(colour("brown"), colour("umber"), rump)
    root = g.inv(
        g.ramp(g.add(along, g.centered(rump, 0.11)), 0.025, 0.535)
    )
    base = g.mix(base, warm, g.mul(root, 0.70))
    base = g.mix(
        base, colour("flight_edge"),
        g.mul(g.ramp(along, 0.82, 1.0), 0.13)
    )
    return g.finish(
        base, g.mad(barb, 0.12, 0.751), h,
        S["plumage"]["tail_bump"], 0.35
    )


def bill_material():
    g = Shader("Skua_Horn_and_Cere")
    d, z, flank = g.attr("plume")
    feather, _, _ = g.attr("fold")

    grain = g.noise(
        g.mul(d, 0.11), g.mul(z, 0.28), 101.0, 1.8
    )
    horn_grain = g.noise(
        g.mul(d, 0.19), g.mul(z, 0.36), 103.0, 1.4
    )
    plate_line = g.add(d, g.mul(g.sub(z, 44.0), 0.31))
    plate_line = g.add(plate_line, g.centered(grain, 1.35))
    plate = g.inv(
        g.ramp(plate_line, S["bill_plate"] - 2.4,
               S["bill_plate"] + 2.6)
    )

    base = g.mix(
        colour("bill_dark"), colour("bill"),
        g.mad(grain, 0.60, 0.23)
    )
    cere = g.mix(
        colour("cere_dark"), colour("cere"),
        g.mad(grain, 0.60, 0.28)
    )
    cere = g.mix(
        cere, colour("cere_light"),
        g.mul(g.ramp(z, 44.0, 54.5), 0.30)
    )
    cere = g.mix(
        cere, colour("bill"),
        g.mul(g.inv(g.ramp(z, 38.0, 43.5)), 0.53)
    )
    base = g.mix(base, cere, plate)

    boundary = g.inv(
        g.ramp(g.abs(g.sub(plate_line, S["bill_plate"])), 0.30, 1.72)
    )
    base = g.mix(
        base, colour("bill_dark"), g.mul(boundary, 0.39)
    )

    hook = g.ramp(d, 36.0, 50.0)
    seam_z = g.sub(
        g.add(S["bill_seam_z"], g.mul(d, 0.044)),
        g.mul(g.square(hook), 9.2)
    )
    seam = g.inv(g.ramp(g.abs(g.sub(z, seam_z)), 0.30, 1.09))
    seam = g.mul(seam, g.ramp(flank, 0.37, 0.83))
    base = g.mix(base, colour("bill_dark"), g.mul(seam, 0.94))

    nx, nz, nw, nh = S["nostril"]
    slit = g.add(
        g.square(g.mul(g.sub(d, nx), 1.0 / nw)),
        g.square(g.mul(g.sub(z, nz), 1.0 / nh))
    )
    nostril = g.mul(
        g.inv(g.ramp(slit, 0.30, 1.51)),
        g.ramp(flank, 0.35, 0.80)
    )
    base = g.mix(base, colour("bill_dark"), nostril)

    crest = g.mul(
        g.ramp(z, 48.0, 53.0), g.inv(plate)
    )
    base = g.mix(
        base, colour("bill_edge"), g.mul(crest, 0.15)
    )

    feather_noise = g.noise(
        g.mul(d, 0.32), g.mul(z, 0.65), 106.0, 1.5
    )
    feather_mask = g.ramp(
        g.add(feather, g.centered(feather_noise, 0.23)),
        0.37, 0.96
    )
    feather_base = g.mix(
        colour("deep"), colour("face"),
        g.mad(feather_noise, 0.58, 0.28)
    )
    base = g.mix(base, feather_base, feather_mask)
    rough = g.mad(horn_grain, 0.10, 0.295)
    rough = g.add(rough, g.mul(plate, 0.092))
    rough = g.blend(rough, 0.789, feather_mask)
    return g.finish(base, rough)


def eye_material():
    g = Shader("Skua_WetDarkBrownEyes")
    r, x, y = g.attr("plume")

    iris_mask = g.mul(
        g.ramp(r, 0.31, 0.48),
        g.inv(g.ramp(r, 0.77, 0.94))
    )
    iris_grain = g.noise(
        g.mul(x, 2.8), g.mul(y, 2.8), 116.0, 1.0
    )
    iris = g.mix(
        colour("iris_outer"), colour("iris"),
        g.mad(iris_grain, 0.53, 0.29)
    )
    base = g.mix(colour("eye"), iris, iris_mask)
    rim = g.ramp(r, 0.82, 0.95)
    base = g.mix(base, colour("eye_edge"), rim)

    # The highlight comes from the glossy corneal surface.
    rough = g.blend(0.092, 0.165, rim)
    return g.finish(base, rough)


def foot_material():
    g = Shader("Skua_TuckedFeet")
    x, y, z = g.attr("plume")
    grain = g.noise(
        g.mul(x, 0.17), g.mul(y, 0.12), g.mul(z, 0.17), 1.4
    )
    base = g.mix(
        colour("foot"), colour("foot_light"), g.mul(grain, 0.68)
    )
    return g.finish(base, g.mad(grain, 0.10, 0.60))


MATERIALS = {
    "body": feather_material(False),
    "sitting": feather_material(True),
    "folded": folded_wing_material(),
    "wing": wing_material(),
    "tail": tail_material(),
    "bill": bill_material(),
    "eye": eye_material(),
    "foot": foot_material(),
}


# ----------------------------------------------------------------------
# Mesh construction
# ----------------------------------------------------------------------

class MeshBuilder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = mathutils.Vector(origin)
        self.vertices = []
        self.plumes = []
        self.folds = []
        self.anatomy = []
        self.faces = []
        self.face_material = []
        self.face_detail = []
        self.face_smooth = []
        self.face_coordinates = []
        self.face_fold_coordinates = []
        self.slots = []

    def vertex(self, xyz, plume=(0.0, 0.0, 0.0),
               fold=(0.0, 0.0, 0.0), anatomy=None):
        i = len(self.vertices)
        self.vertices.append(tuple(xyz))
        self.plumes.append(tuple(plume))
        self.folds.append(tuple(fold))
        if anatomy is None:
            anatomy = (xyz[1], xyz[2], xyz[0])
        self.anatomy.append(tuple(anatomy))
        return i

    def face(self, indices, material, detail=0.2, smooth_face=True,
             coordinates=None, fold_coordinates=None):
        indices = tuple(indices)
        if len(indices) < 3 or len(set(indices)) != len(indices):
            raise ValueError("Degenerate face in " + self.name)
        if material not in self.slots:
            self.slots.append(material)
        self.faces.append(indices)
        self.face_material.append(self.slots.index(material))
        self.face_detail.append(detail)
        self.face_smooth.append(smooth_face)
        self.face_coordinates.append(coordinates)
        self.face_fold_coordinates.append(fold_coordinates)

    def bridge(self, ring_a, ring_b, material, detail=0.2,
               smooth_face=True):
        if len(ring_a) != len(ring_b):
            raise ValueError("Section lengths differ")
        n = len(ring_a)
        for j in range(n):
            k = (j + 1) % n
            self.face(
                (ring_a[j], ring_b[j], ring_b[k], ring_a[k]),
                material, detail, smooth_face
            )

    def pole(self, ring, centre, material, detail=0.2):
        for j in range(len(ring)):
            k = (j + 1) % len(ring)
            self.face((centre, ring[j], ring[k]), material, detail)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        local = [
            tuple((mathutils.Vector(p) - self.origin) * U)
            for p in self.vertices
        ]
        mesh.from_pydata(local, [], self.faces)

        for key in self.slots:
            mesh.materials.append(MATERIALS[key])

        mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE'
        )
        for name in ("plume", "fold", "anatomy"):
            mesh.attributes.new(
                name=name, type='FLOAT_VECTOR', domain='CORNER'
            )

        detail_attr = mesh.attributes["detail"]
        plume_attr = mesh.attributes["plume"]
        fold_attr = mesh.attributes["fold"]
        anatomy_attr = mesh.attributes["anatomy"]

        for i, poly in enumerate(mesh.polygons):
            poly.material_index = self.face_material[i]
            poly.use_smooth = self.face_smooth[i]
            detail_attr.data[i].value = self.face_detail[i]
            material = self.slots[self.face_material[i]]
            indices = self.faces[i]
            coordinates = self.face_coordinates[i]
            fold_coordinates = self.face_fold_coordinates[i]

            if coordinates is None:
                coordinates = [self.plumes[v] for v in indices]
            if fold_coordinates is None:
                fold_coordinates = [self.folds[v] for v in indices]

            if material in ("body", "sitting"):
                angles = [p[1] for p in coordinates]
                if max(angles) - min(angles) > 0.5:
                    coordinates = [
                        (p[0], p[1] + (1.0 if p[1] < 0.5 else 0.0), p[2])
                        for p in coordinates
                    ]

            for j, li in enumerate(poly.loop_indices):
                plume_attr.data[li].vector = coordinates[j]
                fold_attr.data[li].vector = fold_coordinates[j]
                anatomy_attr.data[li].vector = self.anatomy[indices[j]]

        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)

        bmesh.ops.triangulate(
            bm, faces=list(bm.faces),
            quad_method='BEAUTY', ngon_method='BEAUTY'
        )

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        if any(not e.is_manifold for e in bm.edges):
            bm.free()
            raise ValueError(
                "Open or non-manifold surface in " + self.name
            )

        remaining = set(bm.faces)
        while remaining:
            first = remaining.pop()
            island = [first]
            stack = [first]
            while stack:
                face = stack.pop()
                for edge in face.edges:
                    for other in edge.link_faces:
                        if other in remaining:
                            remaining.remove(other)
                            island.append(other)
                            stack.append(other)

            volume6 = 0.0
            centre = island[0].verts[0].co.copy()
            for f in island:
                a, b, c = [v.co - centre for v in f.verts]
                volume6 += a.dot(b.cross(c))
            if volume6 < 0.0:
                bmesh.ops.reverse_faces(bm, faces=island)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin * U
        return obj


def bridge_parameterized(builder, a, pa, b, pb, material,
                         coordinate_function=None, detail=0.2,
                         fold_function=None):
    i = 0
    j = 0
    na = len(a)
    nb = len(b)

    def emit(ids):
        coords = None
        folds = None
        if coordinate_function is not None:
            coords = [coordinate_function(v) for v in ids]
        if fold_function is not None:
            folds = [fold_function(v) for v in ids]
        builder.face(
            ids, material, detail,
            coordinates=coords, fold_coordinates=folds
        )

    while i < na or j < nb:
        ai = a[i % na]
        bj = b[j % nb]
        next_a = pa[i + 1] if i + 1 < na else 1.0
        next_b = pb[j + 1] if j + 1 < nb else 1.0
        if i >= na:
            next_a = 2.0
        if j >= nb:
            next_b = 2.0

        if abs(next_a - next_b) < 1.0e-7:
            emit((ai, bj, b[(j + 1) % nb], a[(i + 1) % na]))
            i += 1
            j += 1
        elif next_a < next_b:
            emit((ai, bj, a[(i + 1) % na]))
            i += 1
        else:
            emit((ai, bj, b[(j + 1) % nb]))
            j += 1


# ----------------------------------------------------------------------
# Head, integrated bill, eyes and feet
# ----------------------------------------------------------------------

def shorter(y):                  # a stouter bill, the picture keeps its place on it
    return -241.0 + 0.72 * (y + 241.0)


def make_bill(builder, face_ring, dy=0.0, dz=0.0):
    rings = []
    count = S["bill_segments"]
    base_y = S["bill_base_y"]

    for y, width, top, bottom in S["bill"]:
        ring = []
        centre = (top + bottom) * 0.5
        height = (top - bottom) * 0.56
        hook = smooth(-266.0, -280.0, y)

        for j in range(count):
            a = TAU * j / count
            c = math.cos(a)
            s = math.sin(a)
            breadth = 0.965 + 0.105 * c
            breadth *= 1.0 - 0.075 * hook * max(0.0, -c)
            x = width * s * breadth
            z = centre + height * c

            ring.append(builder.vertex(
                (x * 1.07, shorter(y) + dy, z + dz),
                (base_y - y, z, abs(s)),
                (0.0, 0.0, 0.0)
            ))

        if rings:
            builder.bridge(rings[-1], ring, "bill", 0.45)
        rings.append(ring)

    face_set = set(face_ring)

    def horn_coordinates(v):
        if v not in face_set:
            return builder.plumes[v]
        x, y, z = builder.vertices[v]
        flank = clamp(abs(x) / S["face"][0][1])
        return (base_y - (y - dy), z - dz, flank)

    def feather_coordinates(v):
        if v in face_set:
            return (1.0, 0.0, 0.0)
        return (0.0, 0.0, 0.0)

    bridge_parameterized(
        builder,
        face_ring,
        [j / len(face_ring) for j in range(len(face_ring))],
        rings[0],
        [j / count for j in range(count)],
        "bill",
        coordinate_function=horn_coordinates,
        detail=0.45,
        fold_function=feather_coordinates
    )

    y, z = S["bill_pole"]
    pole = builder.vertex(
        (0.0, shorter(y) + dy, z + dz),
        (base_y - y, z, 0.0)
    )
    builder.pole(rings[-1], pole, "bill", 0.45)


def head_surface_x(builder, triangles, y, z, side):
    # Intersect the actual triangulated facial surface in the YZ plane.
    # This keeps the eye rim seated on both head resolutions.
    best = None
    for tri in triangles:
        a, b, c = [builder.vertices[v] for v in tri]
        if max(side * a[0], side * b[0], side * c[0]) <= 0.0:
            continue

        ay, az = a[1], a[2]
        by, bz = b[1], b[2]
        cy, cz = c[1], c[2]

        det = (bz - cz) * (ay - cy) + (cy - by) * (az - cz)
        if abs(det) < 1.0e-10:
            continue

        wa = ((bz - cz) * (y - cy) + (cy - by) * (z - cz)) / det
        wb = ((cz - az) * (y - cy) + (ay - cy) * (z - cz)) / det
        wc = 1.0 - wa - wb

        if min(wa, wb, wc) >= -1.0e-6:
            x = side * (wa * a[0] + wb * b[0] + wc * c[0])
            if x > 0.0 and (best is None or x > best):
                best = x

    if best is None:
        raise ValueError("Eye position falls outside the head surface")
    return best


def make_eyes(builder, face_triangles, dy=0.0, dz=0.0):
    e = S["eye"]
    for side in (-1.0, 1.0):
        rings = []
        cy = e["y"] + dy
        cz = e["z"] + dz
        centre_x = head_surface_x(
            builder, face_triangles, cy, cz, side
        )

        for radial, relief in e["rings"]:
            ring = []
            for j in range(e["segments"]):
                a = TAU * j / e["segments"]
                ca = math.cos(a)
                sa = math.sin(a)
                y = cy + ca * e["radius"] * radial
                z = cz + sa * e["radius"] * radial
                surface_x = head_surface_x(
                    builder, face_triangles, y, z, side
                )
                lid = 0.15 * max(0.0, sa) ** 2 * radial
                x = surface_x + relief - lid

                ring.append(builder.vertex(
                    (side * x, y, z),
                    (radial, ca * radial, sa * radial)
                ))

            if rings:
                builder.bridge(rings[-1], ring, "eye", 1.0)
            rings.append(ring)

        front = builder.vertex(
            (side * (centre_x + e["height"]), cy, cz),
            (0.0, 0.0, 0.0)
        )
        back = builder.vertex(
            (side * (centre_x - e["back_depth"]), cy, cz),
            (1.0, 0.0, 0.0)
        )
        builder.pole(rings[-1], front, "eye", 1.0)
        builder.pole(rings[0], back, "eye", 1.0)


def make_feet(builder):
    for side in (-1.0, 1.0):
        rings = []
        n = S["foot_segments"]
        for y, cx, cz, w, h in S["feet"]:
            ring = []
            for j in range(n):
                a = TAU * j / n
                x = side * (cx + w * math.sin(a))
                z = cz + h * math.cos(a)
                sweep = 0.0
                if y > 150.0:
                    sweep = 2.1 * abs(math.sin(a))
                ring.append(builder.vertex(
                    (x, y + sweep, z), (x, y, z)
                ))
            if rings:
                builder.bridge(rings[-1], ring, "foot")
            rings.append(ring)

        for ring, (x, y, z) in zip(
            (rings[0], rings[-1]), S["foot_poles"]
        ):
            p = (side * x, y, z)
            builder.pole(ring, builder.vertex(p, p), "foot")


# ----------------------------------------------------------------------
# Tail and torso
# ----------------------------------------------------------------------

def tail_ring(builder, settings, terminal):
    feathers = S["tail_feathers"]
    if terminal:
        y0, width, centre, thickness = settings["tip"]
        segments = feathers * 2
        along = 1.0
    else:
        y0, width, centre, thickness = settings["band"]
        segments = 8
        along = 0.365

    upper = []
    lower = []
    for j in range(segments + 1):
        q = j / segments
        v = 2.0 * q - 1.0
        y = y0
        z = centre - settings["arch"] * v * v

        if terminal:
            y -= settings["wedge"] * abs(v) ** 1.48
            if j % 2 == 0:
                y -= (
                    S["tail_notches"][j // 2]
                    * settings["notch_scale"]
                )
            else:
                y += (
                    S["tail_variation"][j // 2]
                    * settings["variation_scale"]
                )
            z += (
                0.45 * math.sin(q * PI * 3.0)
                * settings["variation_scale"]
            )
        else:
            y -= 2.5 * v * v

        h = thickness * (1.0 - 0.17 * v * v)
        x = width * v

        upper.append(builder.vertex(
            (x, y, z + h), (q * feathers, along, 0.0)
        ))
        lower.append(builder.vertex(
            (x, y, z - h), (q * feathers, along, 1.0)
        ))

    mid = segments // 2
    ring = upper[mid:] + list(reversed(lower)) + upper[:mid]
    params = []

    for j in range(mid, segments + 1):
        params.append(0.24 * (j - mid) / mid)
    for j in range(segments, -1, -1):
        params.append(0.26 + 0.48 * (segments - j) / segments)
    for j in range(mid):
        params.append(0.76 + 0.24 * j / mid)

    return ring, params, upper, lower


def make_tail(builder, root, settings):
    root_params = [j / len(root) for j in range(len(root))]
    band, bp, _, _ = tail_ring(builder, settings, False)
    end, ep, upper, lower = tail_ring(builder, settings, True)

    root_set = set(root)
    max_x = max(abs(builder.vertices[v][0]) for v in root)
    z_mid = sum(builder.vertices[v][2] for v in root) / len(root)
    z_range = max(
        abs(builder.vertices[v][2] - z_mid) for v in root
    )

    def root_flow(v):
        if v not in root_set:
            return builder.plumes[v]
        x, y, z = builder.vertices[v]
        return (
            (0.5 + 0.5 * x / max_x) * S["tail_feathers"],
            0.0,
            clamp(0.5 + 0.5 * (z_mid - z) / max(z_range, 0.1))
        )

    bridge_parameterized(
        builder, root, root_params, band, bp, "tail", root_flow
    )
    bridge_parameterized(
        builder, band, bp, end, ep, "tail"
    )

    for j in range(len(upper) - 1):
        builder.face(
            (upper[j], upper[j + 1], lower[j + 1], lower[j]),
            "tail", smooth_face=False
        )


def torso(builder, seated):
    count = S["sitting_segments"] if seated else S["flight_segments"]
    dy, dz = S["sitting_head_offset"] if seated else (0.0, 0.0)
    material = "sitting" if seated else "body"

    rows = [
        (y + dy, top + dz, y + dy, bottom + dz, width)
        for y, width, top, bottom in S["face"]
    ]
    if seated:
        rows.extend(S["sitting_profile"])
    else:
        rows.extend(
            (y, top, y, bottom, width)
            for y, width, top, bottom in S["flight_profile"]
        )

    rings = []
    distances = []
    face_triangles = []
    distance = 0.0
    previous = None
    e = S["eye"]

    fold_station_map = {
        row[0]: row for row in S["fold_stations"]
    }

    for index, (yt, zt, yb, zb, width) in enumerate(rows):
        if previous is not None:
            ad = math.hypot(yt - previous[0], zt - previous[1])
            av = math.hypot(yb - previous[2], zb - previous[3])
            distance += 0.5 * (ad + av)

        previous = (yt, zt, yb, zb)
        distances.append(distance)
        ring = []

        for j in range(count):
            angle = TAU * j / count
            original_s = math.sin(angle)

            # Redistribute the side vertices around the eye and cheek.
            # The brow remains part of the continuous head surface.
            facial_weight = smooth(0.0, 3.0, index)
            facial_weight *= 1.0 - smooth(7.0, 12.0, index)
            shift = S["head_section_shift"] * facial_weight
            angle -= shift * original_s ** 3

            c = math.cos(angle)
            s = math.sin(angle)
            across = min(j, count - j) * 24.0 / count

            a = (c + 1.0) * 0.5
            y = lerp(yb, yt, a)
            z = lerp(zb, zt, a)
            x = width * s

            if index < len(S["face_feather_point"]):
                point = S["face_feather_point"][index]
                point_shape = math.exp(-((c - 0.13) / 0.51) ** 2)
                y -= point * point_shape * abs(s)

            if index <= 11:
                local_y = y - dy
                local_z = z - dz

                face_weight = math.exp(
                    -((local_y - e["y"]) / 16.2) ** 2
                )
                brow = S["brow_relief"] * math.exp(
                    -((local_z - e["z"] - 8.8) / 5.5) ** 2
                )
                socket = S["socket_depth"] * math.exp(
                    -((local_z - e["z"]) / 5.8) ** 2
                )
                cheek = 0.58 * math.exp(
                    -((local_z - e["z"] + 10.0) / 8.7) ** 2
                )
                x += s * face_weight * (brow - socket + cheek)

                crown_weight = smooth(1.0, 4.0, index)
                crown_weight *= 1.0 - smooth(8.0, 13.0, index)
                x *= 1.0 + 0.045 * crown_weight * max(c, 0.0)

            if seated:
                mantle = smooth(-112.0, -34.0, y)
                mantle *= 1.0 - smooth(105.0, 165.0, y)
                x *= 1.0 + 0.035 * mantle * max(0.0, c)

                lip_shadow = 0.0
                if index in fold_station_map:
                    _, top, bottom, fullness, lip = fold_station_map[index]
                    lip_shadow = lip * math.exp(
                        -((across - bottom - 0.30) / 0.67) ** 2
                    )
                    lip_shadow *= smooth(23.0, 26.0, index)

                fold = (y, across, lip_shadow)
            else:
                amplitude, shoulder_y, spread = S["shoulder_swell"]
                swell = math.exp(-((y - shoulder_y) / spread) ** 2)
                x *= 1.0 + amplitude * swell * c
                fold = (0.0, 0.0, 0.0)

            wrap = (j / count + 0.5) % 1.0
            arc = distance + (1.0 - c * c) * 0.75

            ring.append(builder.vertex(
                (x, y, z),
                (arc, wrap, c),
                fold,
                (y - dy, z - dz, x)
            ))

        if rings:
            detail = (
                0.45 if distances[-2] < S["face_detail_end"] else 0.2
            )
            if index <= 10:
                old = rings[-1]
                for j in range(count):
                    k = (j + 1) % count
                    a, b, c, d = old[j], ring[j], ring[k], old[k]

                    va = mathutils.Vector(builder.vertices[a])
                    vb = mathutils.Vector(builder.vertices[b])
                    vc = mathutils.Vector(builder.vertices[c])
                    vd = mathutils.Vector(builder.vertices[d])

                    if (va - vc).length_squared <= (vb - vd).length_squared:
                        triangles = ((a, b, c), (a, c, d))
                    else:
                        triangles = ((a, b, d), (b, c, d))

                    for tri in triangles:
                        builder.face(tri, material, detail)
                        face_triangles.append(tri)
            else:
                builder.bridge(rings[-1], ring, material, detail)

        rings.append(ring)

    make_bill(builder, rings[0], dy, dz)
    make_eyes(builder, face_triangles, dy, dz)
    return rings, distances


def body():
    builder = MeshBuilder(S["name"])
    rings, _ = torso(builder, False)
    make_tail(builder, rings[-1], S["flight_tail"])
    make_feet(builder)
    return builder.finish()


# ----------------------------------------------------------------------
# Spread wings
# ----------------------------------------------------------------------

def wing_point(side, ray, u, profile, above, ray_number, edge=False):
    lx, ly, tx, ty, thickness, _, _ = ray
    x = lerp(lx, tx, u)
    y = lerp(ly, ty, u)

    outer_curve = smooth(
        len(S["wing_outline"]) - 3.0,
        len(S["wing_outline"]) - 1.0,
        ray_number
    )
    y -= (
        S["wing_outer_bow"] * outer_curve * 4.0 * u * (1.0 - u)
    )

    camber = S["wing_camber"] * thickness
    centre = S["wing_level"]
    centre -= S["wing_leading_drop"] * (1.0 - u)
    centre += camber * math.sin(PI * (u ** 0.82))
    centre += 0.85 * math.sin(x * 0.013) * thickness

    distal = smooth(0.72, 1.0, u)
    hand = smooth(14.0, 21.0, ray_number)
    centre += distal * hand * 0.68 * math.sin(PI * ray_number)

    if edge:
        h = (
            S["wing_edge_half_thickness"]
            * (0.75 + 0.25 * thickness)
        )
    else:
        h = S["wing_half_thickness"] * thickness * profile

    return (side * x, y, centre + above * h)


def wing(side):
    side = 1 if side > 0 else -1
    shoulder = S["shoulder"]
    origin = (side * shoulder[0], shoulder[1], shoulder[2])
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    builder = MeshBuilder(name, origin)

    outline = S["wing_outline"]
    wrist = S["wing_wrist_index"]
    profile = S["wing_profile"]
    rings = []

    def vertex_at(ray, number, u, profile_height, direction, edge=False):
        position = wing_point(
            side, ray, u, profile_height, direction, number, edge
        )
        lower = (
            0.5 if direction == 0
            else (0.0 if direction > 0 else 1.0)
        )
        return builder.vertex(
            position,
            (number - wrist, u, lower),
            (float(side), 0.0, 0.0)
        )

    for i, ray in enumerate(outline):
        ring = [vertex_at(ray, i, 0.0, 0.0, 0)]

        for u, h in profile[1:]:
            ring.append(vertex_at(ray, i, u, h, 1))

        ring.append(vertex_at(ray, i, ray[5], 0.0, 1, True))
        ring.append(vertex_at(ray, i, ray[5], 0.0, -1, True))

        for u, h in reversed(profile[1:]):
            ring.append(vertex_at(ray, i, u, h, -1))

        rings.append(ring)

    root = S["wing_root_pole"]
    pole = builder.vertex(
        (side * root[0], root[1], root[2]),
        (-wrist - 0.6, 0.47, 0.5),
        (float(side), 0.0, 0.0)
    )
    builder.pole(rings[0], pole, "wing")

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]
        ra = outline[i]
        rb = outline[i + 1]

        for j in (0, 1, 2, 3, 4, 8, 9, 10, 11, 12):
            k = (j + 1) % 13
            builder.face((a[j], b[j], b[k], a[k]), "wing")

        extra = ra[6]
        top = [a[6]]
        bottom = [a[7]]
        fractions = S["wing_tip_fractions"][extra]

        for q, t in enumerate(fractions):
            ray = tuple(lerp(ra[k], rb[k], t) for k in range(7))

            if i >= wrist:
                trim = S["primary_tip_trim"][i - wrist][q]
                u = 1.0 - trim
            else:
                u = 1.0 - 0.0016 * (1.0 + math.sin(i * 2.37))

            top.append(vertex_at(ray, i + t, u, 0.0, 1, True))
            bottom.append(vertex_at(ray, i + t, u, 0.0, -1, True))

        top.append(b[6])
        bottom.append(b[7])

        for edge_row, left, right in (
            (top, a[5], b[5]), (bottom, a[8], b[8])
        ):
            middle = len(edge_row) // 2

            for k in range(middle):
                builder.face(
                    (left, edge_row[k], edge_row[k + 1]), "wing"
                )

            builder.face((left, edge_row[middle], right), "wing")

            for k in range(middle, len(edge_row) - 1):
                builder.face(
                    (right, edge_row[k], edge_row[k + 1]), "wing"
                )

        for k in range(len(top) - 1):
            builder.face(
                (top[k], top[k + 1], bottom[k + 1], bottom[k]),
                "wing", smooth_face=False
            )

    last = rings[-1]
    builder.face((last[0], last[1], last[12]), "wing")

    for j in range(1, 6):
        builder.face(
            (last[j], last[j + 1], last[12 - j], last[13 - j]),
            "wing", smooth_face=False
        )

    return builder.finish()


# ----------------------------------------------------------------------
# Floating pose
# ----------------------------------------------------------------------

def torso_sample(builder, ring, side, lateral):
    # Interpolate directly on the existing torso section.
    # The folded wing follows the same changing chest and rump curvature.
    count = len(ring)
    position = clamp(lateral, 0.0, 12.0) * count / 24.0
    j = min(count // 2 - 1, int(math.floor(position)))
    k = j + 1
    fraction = position - j

    ia = ring[(side * j) % count]
    ib = ring[(side * k) % count]

    a = mathutils.Vector(builder.vertices[ia])
    b = mathutils.Vector(builder.vertices[ib])
    return a.lerp(b, fraction)


def folded_wing(builder, torso_rings, side):
    section = S["fold_section"]
    stations = S["fold_stations"]
    template = S["fold_tip_section"]
    terminal_y = S["sitting_profile"][-1][0]
    rings = []

    def longitudinal(y):
        return clamp(
            (y - S["fold_start"]) / (S["fold_end"] - S["fold_start"])
        )

    def wing_vertex(position, j, t, lip_weight=1.0):
        q = section[j][0]
        v = clamp(q)
        tucked = 0.0
        lip = 0.0

        if j == 6:
            lip = 0.12
        elif j == 7:
            lip = 0.75
            tucked = 0.27
        elif j == 8:
            lip = 1.0
            tucked = 0.85
        elif j >= 9:
            tucked = 1.0
            lip = 0.50 if j == 9 else 0.12

        return builder.vertex(
            position,
            (t, v, tucked),
            (float(side), lip * lip_weight, 1.0)
        )

    for station_index, station in enumerate(stations):
        row, upper, lower, fullness, lip_strength = station
        surface_ring = torso_rings[row]
        ring = []

        for j, (q, offset, lip) in enumerate(section):
            lateral = lerp(upper, lower, q)
            p = torso_sample(
                builder, surface_ring, side, lateral
            )

            angle = lateral * PI / 12.0
            nx = side * math.sin(angle)
            nz = math.cos(angle)

            # The upper feather margin enters the mantle.
            # The ventral margin rolls outward before returning into it.
            if offset >= 0.0:
                relief = offset * fullness + lip * lip_strength
            else:
                relief = offset * (0.74 + 0.26 * fullness)

            if station_index == 0:
                relief -= 1.55
            elif station_index == 1:
                relief -= 0.55

            x = p.x + nx * relief
            y = p.y
            z = p.z + nz * relief

            if j in (5, 6, 7):
                z -= lip_strength * (0.47, 1.23, 1.42)[j - 5]

            if j >= 8:
                z -= 0.35 * lip_strength

            t = longitudinal(y)
            ring.append(
                wing_vertex((x, y, z), j, t, lip_strength)
            )

        if rings:
            builder.bridge(rings[-1], ring, "folded")
        rings.append(ring)

    # Close the buried shoulder with a rounded end.
    first_station = stations[0]
    first_ring = torso_rings[first_station[0]]
    shoulder_centre = torso_sample(
        builder, first_ring, side,
        (first_station[1] + first_station[2]) * 0.5
    )
    shoulder_centre.x -= side * 4.8
    shoulder_centre.y -= 5.7
    shoulder_centre.z += 0.8

    shoulder_pole = builder.vertex(
        tuple(shoulder_centre),
        (longitudinal(shoulder_centre.y), 0.48, 0.38),
        (float(side), 0.0, 1.0)
    )
    builder.pole(rings[0], shoulder_pole, "folded")

    terminal = []
    for j, (x, z) in enumerate(S["fold_terminal"]):
        terminal.append(
            wing_vertex(
                (side * x, terminal_y, z),
                j, longitudinal(terminal_y), 0.75
            )
        )
    builder.bridge(rings[-1], terminal, "folded")
    previous = terminal

    # The exposed quills continue the same closed wing surface.
    # Their decreasing lateral separation produces the crossed tips.
    for y, cx, cz, width, height, crossover in S["fold_tips"]:
        ring = []
        t = longitudinal(y)

        for j, (sx, sz) in enumerate(template):
            x = side * (cx + sx * width)
            z = cz + sz * height + side * crossover

            ring.append(
                wing_vertex(
                    (x, y, z), j, t,
                    0.65 * (1.0 - smooth(216.0, 276.0, y))
                )
            )

        builder.bridge(previous, ring, "folded")
        previous = ring

    x, y, z, cross = S["fold_tip_pole"]
    y -= 3.0 if side < 0 else 0.0

    terminal_pole = builder.vertex(
        (side * x, y, z + side * cross),
        (longitudinal(y), 0.49, 0.25),
        (float(side), 0.0, 1.0)
    )
    builder.pole(previous, terminal_pole, "folded")


def sitting():
    builder = MeshBuilder("Move_Sitting")
    rings, _ = torso(builder, True)

    # One continuous broad tail grows from the entire closed rump.
    # Both folded wings are closed volumes belonging to this same mesh.
    make_tail(builder, rings[-1], S["sitting_tail"])

    folded_wing(builder, rings, 1)
    folded_wing(builder, rings, -1)

    obj = builder.finish()
    obj.location = mathutils.Vector(S["sitting_origin"]) * U
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ----------------------------------------------------------------------
# Assemble and validate the four game meshes
# ----------------------------------------------------------------------

great_skua = body()
left_wing = wing(1)
right_wing = wing(-1)
resting_skua = sitting()

for part in (left_wing, right_wing, resting_skua):
    part.parent = great_skua

objects = (
    great_skua,
    left_wing,
    right_wing,
    resting_skua,
)

triangle_count = 0

for obj in objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangle_count += len(mesh.loop_triangles)

    detail = mesh.attributes.get("detail")
    if (
        detail is None
        or detail.domain != 'FACE'
        or detail.data_type != 'FLOAT'
    ):
        raise RuntimeError(
            "Missing face detail attribute on " + obj.name
        )

    for attribute_name in ("plume", "fold", "anatomy"):
        attr = mesh.attributes.get(attribute_name)
        if (
            attr is None
            or attr.domain != 'CORNER'
            or attr.data_type != 'FLOAT_VECTOR'
        ):
            raise RuntimeError(
                "Missing feather coordinates on " + obj.name
            )

    if not mesh.materials:
        raise RuntimeError("Missing material on " + obj.name)

    if any(len(p.vertices) != 3 for p in mesh.polygons):
        raise RuntimeError(
            "Untriangulated geometry on " + obj.name
        )

    if any(p.material_index >= len(mesh.materials) for p in mesh.polygons):
        raise RuntimeError(
            "Invalid material assignment on " + obj.name
        )

    for material in mesh.materials:
        principled = [
            node for node in material.node_tree.nodes
            if node.type == 'BSDF_PRINCIPLED'
        ]
        if len(principled) != 1:
            raise RuntimeError(
                "Invalid Principled surface on " + material.name
            )

if triangle_count > S["triangle_limit"]:
    raise RuntimeError(
        "GreatSkua exceeds the triangle budget: "
        + str(triangle_count)
    )

if len(objects) != 4:
    raise RuntimeError("GreatSkua requires exactly four meshes")

for obj, expected in (
    (great_skua, (0.0, 0.0, 0.0)),
    (left_wing, S["shoulder"]),
    (right_wing, (
        -S["shoulder"][0],
        S["shoulder"][1],
        S["shoulder"][2]
    )),
    (resting_skua, S["sitting_origin"]),
):
    target = mathutils.Vector(expected) * U
    if (obj.location - target).length > 1.0e-7:
        raise RuntimeError("Incorrect origin on " + obj.name)

flight_y = [v.co.y for v in great_skua.data.vertices]
flight_length = max(flight_y) - min(flight_y)

if abs(flight_length - 0.549) > 0.002:
    raise RuntimeError("Incorrect flying body length")

left_extent = max(
    v.co.x + left_wing.location.x
    for v in left_wing.data.vertices
)
right_extent = min(
    v.co.x + right_wing.location.x
    for v in right_wing.data.vertices
)

if abs((left_extent - right_extent) - 1.340) > 0.0001:
    raise RuntimeError("Incorrect wingspan")

sitting_z = [v.co.z for v in resting_skua.data.vertices]

if abs(min(sitting_z) + 0.045) > 0.001:
    raise RuntimeError("Incorrect floating belly depth")

if abs(max(sitting_z) - 0.235) > 0.001:
    raise RuntimeError("Incorrect floating crown height")
