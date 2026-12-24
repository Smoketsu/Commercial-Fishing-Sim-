import bpy
import bmesh
import mathutils
import math
import random


# Great skua, Stercorarius skua
# All anatomical dimensions in this dictionary are millimetres.
# Coordinates are converted to metres when the meshes are built.
# RGB colours are specified in sRGB and converted to linear shader values.

SPECIES = {
    "name": "GreatSkua",
    "seed": 18743,
    "unit": 0.001,
    "shoulder": (60.0, -65.0, 28.0),
    "sitting_origin": (0.0, 0.0, -600.0),
    "flight_segments": 16,
    "sitting_segments": 24,

    # y, half width, crown, underside
    "face": [
        (-235,  6.0, 53.0, 38.0),
        (-233, 12.0, 60.0, 32.0),
        (-228, 18.5, 67.0, 25.0),
        (-221, 24.0, 73.0, 18.5),
        (-213, 28.0, 78.0, 13.0),
        (-204, 30.5, 80.5,  9.5),
    ],
    "flight_profile": [
        (-195, 31.5, 81.0,   7.0),
        (-186, 32.0, 80.0,   4.5),
        (-177, 32.7, 78.0,   0.0),
        (-168, 34.0, 75.0,  -5.5),
        (-159, 36.2, 72.8, -11.0),
        (-150, 39.0, 71.0, -17.5),
        (-141, 42.6, 70.0, -24.0),
        (-132, 47.0, 69.5, -30.0),
        (-123, 51.7, 69.5, -36.0),
        (-114, 56.5, 70.0, -41.5),
        (-105, 61.5, 71.0, -46.5),
        ( -96, 65.5, 72.5, -51.0),
        ( -86, 69.0, 74.0, -55.0),
        ( -76, 71.0, 75.0, -58.5),
        ( -65, 72.5, 75.3, -61.5),
        ( -51, 73.0, 75.0, -64.0),
        ( -34, 72.8, 74.0, -65.0),
        ( -14, 71.5, 72.0, -65.0),
        (   8, 69.0, 69.5, -63.0),
        (  30, 65.5, 66.0, -59.0),
        (  51, 61.5, 62.0, -53.0),
        (  70, 57.0, 58.0, -45.0),
        (  87, 52.0, 54.0, -35.0),
        ( 101, 48.0, 50.0, -25.0),
        ( 115, 44.5, 46.0, -15.0),
        ( 128, 41.0, 42.0,  -6.0),
        ( 140, 38.5, 38.0,   1.0),
        ( 151, 36.6, 34.5,   7.0),
        ( 163, 35.5, 31.5,  12.5),
        ( 175, 36.0, 29.0,  17.0),
    ],
    "face_pole": (-236.5, 45.0),
    "face_detail_end": 57.0,
    "shoulder_swell": (0.100, -65.0, 63.0),
    "flight_tail": {
        "band": (213.0, 45.0, 22.5, 2.6),
        "tip": (280.0, 55.0, 22.0, 0.95),
        "wedge": 15.0,
        "arch": 3.6,
    },
    "sitting_head_offset": (69.0, 154.0),

    # Dorsal y, dorsal z, ventral y, ventral z, half width.
    # These inclined sections carry the raised head through the throat,
    # into the breast and finally along the floating body.
    "sitting_profile": [
        (-126, 235.0, -130, 159.0, 31.5),
        (-117, 234.0, -127, 153.0, 32.0),
        (-108, 231.5, -126, 146.0, 32.8),
        (-100, 226.0, -127, 138.0, 33.7),
        ( -93, 219.0, -129, 129.0, 35.0),
        ( -88, 211.0, -132, 120.0, 36.5),
        ( -84, 202.0, -136, 111.0, 38.5),
        ( -81, 192.0, -140, 102.0, 41.0),
        ( -79, 182.0, -144,  93.0, 44.5),
        ( -77, 173.0, -148,  84.0, 48.0),
        ( -74, 164.0, -152,  75.0, 52.0),
        ( -71, 155.0, -155,  65.0, 56.0),
        ( -67, 146.0, -157,  54.0, 60.0),
        ( -61, 138.0, -158,  42.0, 64.0),
        ( -54, 130.0, -157,  30.0, 67.5),
        ( -45, 124.0, -154,  18.0, 70.0),
        ( -33, 120.0, -148,   6.0, 72.5),
        ( -18, 117.0, -135,  -8.0, 74.5),
        (   0, 115.5, -117, -20.0, 76.0),
        (  20, 115.0,  -94, -32.0, 77.0),
        (  40, 115.0,  -63, -41.0, 77.0),
        (  60, 115.0,  -30, -45.0, 76.0),
        (  80, 114.5,    6, -44.0, 73.0),
        (  98, 114.0,   41, -37.0, 69.0),
        ( 115, 113.0,   75, -22.0, 63.0),
        ( 130, 112.0,  104,  -2.0, 56.0),
        ( 144, 110.5,  131,  27.0, 49.0),
        ( 157, 109.0,  151,  54.0, 43.0),
        ( 169, 106.0,  169,  71.0, 38.0),
    ],
    "fold_start": -91.0,
    "fold_end": 286.0,
    "fold_relief": 4.3,
    "fold_terminal": [
        ( 0.0, 106.0),
        ( 9.0, 107.0),
        (18.0, 105.5),
        (27.0, 101.5),
        (33.0,  96.5),
        (37.0,  91.0),
        (38.0,  86.0),
        (36.0,  82.5),
        (33.0,  79.5),
        (28.0,  76.5),
        (20.0,  73.5),
        (10.0,  71.7),
        ( 0.0,  71.0),
    ],
    "fold_split_z": 86.0,

    # y, centre x, centre z, half width, half height, vertical crossover
    "fold_tips": [
        (181, 18.0, 96.0, 17.6, 7.6, 0.3),
        (198, 15.7, 97.5, 16.3, 6.3, 0.8),
        (218, 12.1, 99.5, 14.4, 5.0, 1.7),
        (238,  7.0,102.0, 12.0, 3.9, 2.9),
        (257,  1.5,104.8,  9.4, 3.0, 3.7),
        (273, -3.1,107.0,  6.2, 2.3, 4.0),
        (283, -6.4,108.7,  3.1, 1.5, 4.0),
    ],
    "fold_tip_pole": (-7.8, 287.0, 109.5, 4.0),
    "fold_tip_section": [
        (-0.98,  0.12),
        (-0.64,  0.77),
        ( 0.03,  1.00),
        ( 0.65,  0.86),
        ( 0.95,  0.44),
        ( 1.00, -0.27),
        ( 0.72, -0.83),
        (-0.70, -0.88),
    ],
    "sitting_tail": {
        "band": (202.0, 42.0, 82.0, 2.6),
        "tip": (249.0, 43.5, 91.0, 0.95),
        "wedge": 12.5,
        "arch": 3.0,
    },
    "tail_feathers": 12,
    "tail_notches": [
        0.0, 3.3, 3.8, 3.0, 4.2, 3.5, 2.1,
        3.3, 4.0, 3.2, 3.8, 3.0, 0.0,
    ],
    "tail_variation": [
        -1.0, 0.2, -0.8, 0.5, -0.4, 0.0,
        -0.3, 0.3, -0.5, 0.4, -0.7, -1.1,
    ],

    # Bill stations. The final stations turn down into the hooked tip.
    # y, half width, upper contour, lower contour
    "bill": [
        (-226.0,  8.0, 54.0, 37.5),
        (-231.0, 10.6, 56.5, 35.2),
        (-237.0, 10.3, 56.3, 35.1),
        (-245.0,  9.4, 55.2, 35.4),
        (-252.0,  8.8, 54.7, 36.0),
        (-259.0,  8.3, 55.0, 36.6),
        (-265.0,  7.8, 54.5, 37.2),
        (-270.0,  7.0, 52.7, 37.4),
        (-274.0,  5.8, 49.5, 35.0),
        (-277.0,  4.5, 45.0, 31.9),
        (-279.0,  3.0, 40.7, 31.5),
        (-279.7,  1.7, 37.8, 32.4),
    ],
    "bill_segments": 10,
    "bill_poles": [(-224.0, 45.0), (-280.0, 34.8)],
    "bill_base_y": -230.0,
    "bill_seam_z": 41.8,
    "bill_plate": 22.5,
    "nostril": (14.3, 50.2, 4.3, 1.25),

    "eye": {
        "y": -208.5,
        "z": 53.4,
        "radius": 4.10,
        "segments": 10,
        "rings": [(1.065, -0.32), (0.91, 0.22), (0.53, 0.66)],
        "height": 0.87,
        "back_depth": 1.1,
    },

    # Black webbed feet held closely against the underside of the rump.
    # y, centre x, centre z, half width, half depth
    "feet": [
        (102.0, 15.0, -18.0, 4.9, 3.9),
        (120.0, 16.8, -11.8, 5.5, 4.3),
        (142.0, 19.0,  -1.2, 9.6, 3.1),
        (159.0, 21.0,   6.0, 8.1, 2.0),
    ],
    "foot_poles": [(14.0, 97.0, -17.0), (21.5, 167.0, 9.0)],
    "foot_segments": 6,

    # Wing rays from the leading edge to the nominal trailing edge.
    # Leading x/y, trailing x/y, thickness multiplier,
    # terminal chord fraction, intermediate trailing-edge vertices.
    # The hand rays fan out from the wrist into the primary feathers.
    "wing_outline": [
        ( 17, -101,  17, -25, 0.67, 1.000, 1),
        ( 29, -126,  29,   2, 0.92, 0.997, 1),
        ( 47, -143,  47,  17, 1.08, 0.994, 1),
        ( 69, -149,  69,  21, 1.12, 0.988, 2),
        ( 91, -148,  91,  23, 1.10, 0.987, 2),
        (113, -146, 113,  25, 1.08, 0.989, 2),
        (135, -143, 135,  27, 1.06, 0.985, 2),
        (157, -140, 157,  28, 1.04, 0.988, 2),
        (179, -139, 179,  29, 1.01, 0.986, 2),
        (201, -140, 201,  27, 0.99, 0.987, 2),
        (223, -143, 223,  22, 0.97, 0.984, 2),
        (244, -147, 245,  15, 0.95, 0.986, 2),
        (264, -151, 267,   6, 0.94, 0.984, 2),
        (284, -154, 292,  -4, 0.93, 0.983, 3),
        (300, -157, 323,  -3, 0.91, 0.981, 3),
        (316, -158, 356,   0, 0.89, 0.978, 3),
        (333, -158, 391,   6, 0.86, 0.974, 3),
        (351, -157, 431,  11, 0.83, 0.963, 3),
        (370, -156, 474,  15, 0.79, 0.947, 3),
        (391, -154, 521,  14, 0.74, 0.924, 3),
        (415, -152, 567,  10, 0.69, 0.889, 3),
        (440, -150, 610,  -2, 0.62, 0.848, 3),
        (464, -146, 650, -28, 0.53, 0.855, 3),
        (494, -138, 670, -50, 0.38, 1.000, 3),
        (533, -124, 666, -63, 0.12, 1.000, 0),
    ],
    "wing_root_pole": (12.0, -63.0, 27.5),
    "wing_wrist_index": 13,
    "wing_profile": [
        (0.000, 0.00),
        (0.018, 0.59),
        (0.084, 0.91),
        (0.240, 1.00),
        (0.465, 0.73),
        (0.735, 0.33),
    ],
    "wing_half_thickness": 10.6,
    "wing_edge_half_thickness": 0.95,
    "wing_camber": 9.0,
    "wing_level": 27.0,
    "wing_leading_drop": 4.0,
    "wing_outer_bow": 8.5,
    "wing_tip_fractions": [0.18, 0.55, 0.84],
    "primary_tip_trim": [
        (0.008, 0.000, 0.005),
        (0.010, 0.000, 0.006),
        (0.011, 0.000, 0.009),
        (0.014, 0.000, 0.010),
        (0.018, 0.000, 0.012),
        (0.025, 0.000, 0.016),
        (0.034, 0.000, 0.023),
        (0.041, 0.000, 0.028),
        (0.053, 0.000, 0.034),
        (0.043, 0.000, 0.012),
        (0.000, 0.000, 0.000),
    ],

    "plumage": {
        "circumference_count": 28.0,
        "head_pitch": 9.5,
        "body_pitch": 17.0,
        "head_end": 68.0,
        "nape": (48.0, 101.0, 181.0),
        "cap": (19.0, 78.0),
        "wing_covert_pitch": 5.6,
        "flash_span": (1.05, 7.85),
        "flash_start": 0.305,
        "flash_end": 0.693,
        "fold_flash": (0.591, 0.740, 0.705, 0.919),
        "body_bump": 0.00048,
        "wing_bump": 0.00039,
        "tail_bump": 0.00032,
    },
    "colours": {
        "deep":       (47,  37,  31),
        "brown":      (75,  56,  42),
        "umber":      (96,  71,  49),
        "warm":       (119, 86,  57),
        "ginger":     (153,108,  66),
        "straw":      (192,151,  97),
        "buff":       (207,174, 124),
        "cap":        (52,  42,  35),
        "face":       (71,  55,  42),
        "belly_dark": (66,  55,  47),
        "belly":      (96,  80,  65),
        "belly_light":(123,103,  83),
        "flight_dark":(39,  34,  31),
        "flight":     (57,  46,  39),
        "flight_edge":(94,  74,  54),
        "underwing":  (61,  50,  42),
        "under_light":(96,  78,  61),
        "white":      (229,228,222),
        "white_shade":(192,190,178),
        "white_warm": (218,215,202),
        "bill_dark":  (30,  28,  27),
        "bill":       (43,  41,  38),
        "bill_plate": (57,  53,  47),
        "bill_edge":  (68,  63,  56),
        "eye":        (31,  28,  27),
        "iris":       (62,  43,  30),
        "eye_edge":   (40,  32,  27),
        "foot":       (38,  35,  32),
        "foot_light": (54,  48,  41),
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
# Shader construction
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
        n.location = (depth * 195.0, -row * 205.0)
        self.depth[n] = depth
        return n

    def level(self, *args):
        values = [
            self.depth.get(a.node, 0)
            for a in args if isinstance(a, bpy.types.NodeSocket)
        ]
        return 1 + max(values, default=-1)

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def op(self, operation, *args, saturate=False):
        n = self.node("ShaderNodeMath", self.level(*args))
        n.operation = operation
        n.use_clamp = saturate
        for i, v in enumerate(args):
            self.put(n.inputs[i], v)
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
        n = self.node("ShaderNodeMixRGB", self.level(a, b, t))
        n.blend_type = 'MIX'
        self.put(n.inputs[0], t)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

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
            self.attributes[name] = tuple(sep.outputs[i] for i in range(3))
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

    def finish(self, base, roughness, height=None, distance=0.0004,
               strength=0.43):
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

        out = self.node("ShaderNodeOutputMaterial", self.depth[bsdf] + 1)
        self.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
        return self.mat


def feather_cells(g, across, along, seed):
    # Two successive, staggered feather rows. Each rounded distal edge
    # reveals the following row underneath it.
    warp = g.noise(
        g.mul(across, 0.61), g.mul(along, 0.47), seed, 2.0
    )
    drift = g.noise(
        g.mul(across, 0.34), g.mul(along, 0.40), seed + 8.0, 2.0
    )
    x = g.add(across, g.centered(warp, 0.43))
    y = g.add(along, g.centered(drift, 0.42))
    row = g.floor(y)
    fy = g.fract(y)

    def one_row(k):
        offset = g.random_cell(0.0, k, seed + 2.0)
        u = g.add(x, g.add(g.mul(k, 0.517), g.mul(offset, 0.32)))
        cell = g.floor(u)
        dx = g.abs(g.mad(g.fract(u), 2.0, -1.0))
        tone = g.random_cell(cell, k, seed + 3.0)
        length = g.random_cell(cell, k, seed + 5.0)
        arc = g.inv(g.square(dx))
        end = g.mad(arc, g.mad(length, 0.24, 0.435), 0.225)
        side = g.ramp(dx, 0.55, 1.00)
        tone = g.blend(tone, 0.5, g.mul(side, 0.80))
        return tone, dx, end

    tone0, dx0, tip = one_row(row)
    tone1, dx1, _ = one_row(g.add(row, 1.0))
    edge_dist = g.sub(fy, tip)
    reveal = g.ramp(edge_dist, -0.080, 0.085)
    tone = g.blend(tone0, tone1, reveal)
    dx = g.blend(dx0, dx1, reveal)

    rim = g.mul(
        g.inv(g.ramp(g.abs(g.add(edge_dist, 0.075)), 0.025, 0.180)),
        g.inv(g.mul(g.ramp(dx0, 0.70, 1.0), 0.67))
    )
    shadow = g.mul(
        g.ramp(edge_dist, -0.025, 0.080),
        g.inv(g.ramp(edge_dist, 0.085, 0.275))
    )

    grain = g.noise(
        g.mul(x, 3.7), g.add(g.mul(y, 0.78), g.mul(dx, 0.29)),
        seed + 11.0, 1.3
    )
    streak_noise = g.noise(
        g.mul(x, 1.63), g.mul(y, 0.47), seed + 19.0, 2.6
    )
    streak = g.ramp(
        g.add(streak_noise, g.centered(tone, 0.23)), 0.49, 0.765
    )
    streak = g.mul(streak, g.mad(g.inv(dx), 0.40, 0.60))

    height = g.add(
        g.add(g.mul(tone, 0.22), g.mul(rim, 0.33)),
        g.add(
            g.mul(g.inv(shadow), 0.30),
            g.mul(grain, 0.15)
        )
    )
    return tone, rim, shadow, grain, streak, height


def body_feathers(g, length, angle, dorsal, seed):
    p = S["plumage"]
    head = g.inv(g.ramp(length, 33.0, p["head_end"]))
    n0, n1, n2 = p["nape"]
    nape = g.mul(
        g.ramp(length, n0, n1),
        g.inv(g.ramp(length, n1, n2))
    )
    upper = g.ramp(dorsal, -0.48, 0.45)
    belly = g.inv(g.ramp(dorsal, -0.76, -0.09))
    cap = g.mul(
        g.inv(g.ramp(length, *p["cap"])),
        g.ramp(dorsal, 0.16, 0.75)
    )

    # Integrating the pitch change avoids compressing successive rows
    # where the fine face feathers become longer mantle feathers.
    fine = g.minimum(length, p["head_end"])
    remainder = g.maximum(g.sub(length, p["head_end"]), 0.0)
    along = g.add(
        g.mul(fine, 1.0 / p["head_pitch"]),
        g.mul(remainder, 1.0 / p["body_pitch"])
    )
    across = g.mul(angle, p["circumference_count"])
    tone, rim, shadow, grain, streak, height = feather_cells(
        g, across, along, seed
    )

    patches = g.noise(
        g.mul(across, 0.285), g.mul(along, 0.235), seed + 31.0, 3.0
    )
    flecks = g.noise(
        g.mul(across, 0.89), g.mul(along, 0.38), seed + 36.0, 2.5
    )
    variation = g.sat(
        g.add(g.mul(patches, 0.84), g.mul(tone, 0.34))
    )
    base = g.mix(colour("deep"), colour("umber"), variation)
    base = g.mix(base, colour("warm"),
                 g.mul(g.ramp(flecks, 0.48, 0.76), 0.35))
    grey = g.mix(colour("belly_dark"), colour("belly"),
                 g.blend(patches, grain, 0.23))
    base = g.mix(base, grey, g.mul(belly, 0.92))
    base = g.mix(base, colour("face"), g.mul(head, 0.38))
    base = g.mix(base, colour("cap"), g.mul(cap, 0.80))

    golden = g.mix(
        colour("ginger"), colour("straw"),
        g.sat(g.add(g.mul(nape, 0.54), g.mul(tone, 0.58)))
    )
    golden = g.mix(
        golden, colour("buff"),
        g.mul(g.mul(nape, upper), g.ramp(flecks, 0.54, 0.76))
    )
    streak_power = g.mul(
        g.mad(upper, 0.54, 0.19),
        g.mad(nape, 0.37, 0.78)
    )
    streak_power = g.mul(streak_power, g.inv(g.mul(cap, 0.69)))
    streak_power = g.mul(streak_power, g.inv(g.mul(head, 0.30)))
    base = g.mix(base, golden, g.mul(streak, streak_power))

    edging = g.mul(
        rim,
        g.mul(
            g.mad(tone, 0.16, 0.065),
            g.inv(g.mul(head, 0.65))
        )
    )
    base = g.mix(base, colour("ginger"), g.mul(edging, upper))
    base = g.mix(base, colour("belly_light"),
                 g.mul(g.mul(edging, belly), 0.65))
    base = g.mix(base, colour("deep"),
                 g.mul(shadow, g.mad(upper, 0.12, 0.10)))
    base = g.mix(base, colour("warm"),
                 g.mul(g.ramp(grain, 0.40, 0.78), 0.075))
    height = g.mul(height, g.mad(g.inv(head), 0.65, 0.35))
    rough = g.mad(g.blend(grain, patches, 0.6), 0.135, 0.724)
    return base, height, rough


def long_feathers(g, across, along, seed, under=0.0):
    # Directional vanes with a narrow shaft, asymmetric overlap shading
    # and a slowly changing sheen along the feather.
    bend = g.noise(
        g.mul(across, 0.48), g.mul(along, 2.1), seed, 1.7
    )
    f = g.add(across, g.centered(bend, 0.095))
    ident = g.floor(f)
    u = g.fract(f)
    tone = g.random_cell(ident, 1.0, seed + 4.0)
    edge = g.minimum(u, g.inv(u))
    shadow = g.inv(g.ramp(edge, 0.005, 0.148))
    shaft_pos = g.mad(tone, 0.12, 0.425)
    shaft = g.inv(g.ramp(g.abs(g.sub(u, shaft_pos)), 0.012, 0.084))
    barb = g.noise(
        g.mul(f, 4.7),
        g.add(g.mul(along, 8.0),
              g.mul(g.abs(g.sub(u, shaft_pos)), 1.85)),
        seed + 6.0, 1.2
    )
    softside = g.ramp(u, 0.05, 0.93)
    light = g.sat(
        g.add(
            g.add(g.mul(tone, 0.32), g.mul(softside, 0.21)),
            g.mul(barb, 0.44)
        )
    )
    base = g.mix(colour("flight_dark"), colour("flight"), light)
    base = g.mix(base, colour("underwing"), g.mul(under, 0.56))
    base = g.mix(base, colour("flight_edge"), g.mul(shaft, 0.22))
    base = g.mix(base, colour("flight_dark"), g.mul(shadow, 0.40))
    base = g.mix(
        base, colour("flight_edge"),
        g.mul(g.ramp(u, 0.81, 0.985), 0.13)
    )
    height = g.add(
        g.add(g.mul(g.inv(shadow), 0.47), g.mul(shaft, 0.23)),
        g.add(g.mul(barb, 0.15), g.mul(softside, 0.15))
    )
    return base, height, barb, shaft, shadow, tone


def folded_feathers(g, body_base, body_height, body_rough):
    length, lateral, enabled = g.attr("fold")
    p = S["plumage"]
    t = g.mul(
        g.sub(length, S["fold_start"]),
        1.0 / (S["fold_end"] - S["fold_start"])
    )
    reach = g.ramp(t, 0.0, 0.30)
    upper = g.blend(2.45, 0.36, reach)
    lower = g.blend(3.25, 7.05, reach)
    lower = g.blend(lower, 6.02, g.ramp(t, 0.45, 0.70))
    border_noise = g.noise(g.mul(t, 12.0), g.mul(lateral, 0.66), 48.2)
    border = g.add(lateral, g.centered(border_noise, 0.27))
    mask = g.mul(
        g.ramp(g.sub(border, upper), -0.34, 0.40),
        g.inv(g.ramp(g.sub(border, lower), -0.36, 0.36))
    )
    mask = g.mul(mask, g.ramp(t, 0.0, 0.18))
    mask = g.mul(mask, enabled)
    mask = g.maximum(mask, g.mul(enabled, g.ramp(t, 0.65, 0.73)))

    v = g.sat(g.mul(lateral, 1.0 / 6.55))
    flow = g.add(g.mul(v, 7.2), g.mul(g.inv(t), 1.4))
    flow = g.add(flow, g.mul(g.square(g.inv(t)), 0.54))

    flight, hflight, barb, shaft, shadow, tone = long_feathers(
        g, flow, t, 53.0
    )
    cell, edge, shade, grain, streak, hc = feather_cells(
        g, g.mul(flow, 1.32), g.mul(t, 16.1), 57.0
    )
    cover = g.mix(
        colour("deep"), colour("umber"),
        g.sat(g.add(g.mul(cell, 0.47), g.mul(grain, 0.62)))
    )
    cover = g.mix(
        cover, colour("ginger"),
        g.mul(streak, g.mad(cell, 0.38, 0.18))
    )
    cover = g.mix(cover, colour("straw"),
                  g.mul(g.mul(streak, edge), 0.19))
    cover = g.mix(cover, colour("deep"), g.mul(shade, 0.22))
    end_noise = g.noise(g.mul(flow, 0.81), 3.0, 63.0)
    covert_end = g.add(
        g.mad(v, -0.143, 0.673),
        g.centered(end_noise, 0.11)
    )
    exposed = g.ramp(g.sub(t, covert_end), -0.035, 0.035)
    folded = g.mix(cover, flight, exposed)

    a, b, c, d = p["fold_flash"]
    flash = g.mul(
        g.band(g.add(t, g.centered(barb, 0.022)), a, b, 0.022),
        g.band(g.add(v, g.centered(tone, 0.058)), c, d, 0.045)
    )
    ivory = g.mix(colour("white_shade"), colour("white_warm"), barb)
    folded = g.mix(folded, ivory, g.mul(flash, 0.80))
    folded_height = g.blend(hc, hflight, exposed)
    return (
        g.mix(body_base, folded, mask),
        g.blend(body_height, folded_height, mask),
        g.blend(body_rough, g.mad(barb, 0.125, 0.736), mask),
    )


def feather_material(sitting_bird=False):
    name = "Skua_RestingPlumage" if sitting_bird else "Skua_Plumage"
    g = Shader(name)
    length, angle, dorsal = g.attr("plume")
    base, height, rough = body_feathers(g, length, angle, dorsal, 10.5)
    if sitting_bird:
        base, height, rough = folded_feathers(g, base, height, rough)
    return g.finish(
        base, rough, height, S["plumage"]["body_bump"], 0.43
    )


def wing_material():
    g = Shader("Skua_Primaries_and_Coverts")
    span, chord, under = g.attr("plume")
    side, _, _ = g.attr("fold")
    p = S["plumage"]

    # The side attribute offsets the small-scale plumage independently
    # while preserving the bilateral flight-feather pattern.
    local_span = g.add(span, g.mul(side, 0.022))
    flight, hf, barb, shaft, shadow, tone = long_feathers(
        g, local_span, chord, 71.0, under
    )
    hand = g.ramp(span, -1.5, 3.4)
    outer = g.ramp(span, 6.8, 10.6)
    ax = g.add(
        g.mul(span, 1.42),
        g.add(g.mul(chord, 0.65), g.mul(side, 6.5))
    )
    ay = g.add(
        g.mul(chord, p["wing_covert_pitch"]),
        g.mul(g.square(chord), 0.48)
    )
    cell, rim, shade, grain, streak, hc = feather_cells(g, ax, ay, 78.0)

    patch = g.noise(g.mul(ax, 0.27), g.mul(ay, 0.42), 81.0, 3.0)
    cover = g.mix(
        colour("deep"), colour("umber"),
        g.sat(g.add(g.mul(cell, 0.41), g.mul(patch, 0.70)))
    )
    cover = g.mix(cover, colour("warm"),
                  g.mul(g.ramp(grain, 0.43, 0.73), 0.30))
    warm_streak = g.mix(colour("ginger"), colour("straw"), cell)
    cover = g.mix(
        cover, warm_streak,
        g.mul(streak, g.mad(g.inv(hand), 0.31, 0.21))
    )
    cover = g.mix(cover, colour("ginger"), g.mul(rim, 0.155))
    cover = g.mix(cover, colour("deep"), g.mul(shade, 0.23))
    under_cover = g.mix(colour("underwing"), colour("under_light"),
                        g.blend(cell, patch, 0.52))
    under_cover = g.mix(under_cover, colour("deep"), g.mul(shade, 0.17))
    cover = g.mix(cover, under_cover, g.mul(under, 0.93))

    edge_noise = g.noise(g.mul(span, 0.83), 2.7, 83.0)
    curved_edge = g.mul(
        g.square(g.abs(g.mad(g.fract(ax), 2.0, -1.0))), 0.041
    )
    border = g.add(
        g.blend(0.584, 0.354, hand),
        g.centered(edge_noise, 0.095)
    )
    border = g.sub(border, curved_edge)
    border = g.sub(border, g.mul(outer, 0.136))
    border = g.add(border, g.mul(under, 0.035))
    reveal = g.ramp(g.sub(chord, border), -0.020, 0.025)

    base = g.mix(cover, flight, reveal)
    leading = g.inv(g.ramp(chord, 0.0, 0.105))
    base = g.mix(base, colour("deep"), g.mul(leading, 0.28))

    # Bold white bases to the primaries, visible on both surfaces.
    # Each feather carries a slightly different end to the white region.
    start, end = p["flash_span"]
    contrast = g.noise(g.mul(span, 1.1), g.mul(chord, 2.7), 86.0)
    ragged = g.add(
        g.centered(tone, 0.068),
        g.centered(contrast, 0.044)
    )
    fringe = g.mul(
        g.square(g.abs(g.mad(g.fract(local_span), 2.0, -1.0))),
        0.044
    )
    band_span = g.add(span, g.centered(contrast, 0.23))
    span_mask = g.band(band_span, start, end, 0.39)
    taper = g.add(
        g.mul(g.inv(g.ramp(span, 1.0, 3.15)), 0.115),
        g.mul(g.ramp(span, 5.1, 8.0), 0.215)
    )
    flash_start = g.add(
        p["flash_start"],
        g.add(g.mul(taper, 0.43), g.mul(ragged, 0.63))
    )
    flash_end = g.sub(
        g.add(p["flash_end"], ragged),
        g.add(taper, fringe)
    )
    flash = g.mul(
        span_mask,
        g.mul(
            g.ramp(g.sub(chord, flash_start), -0.020, 0.024),
            g.inv(g.ramp(g.sub(chord, flash_end), -0.020, 0.024))
        )
    )
    flash = g.mul(flash, g.ramp(g.sub(chord, border), -0.044, 0.015))
    white = g.mix(colour("white_shade"), colour("white"),
                  g.mad(barb, 0.53, 0.39))
    white = g.mix(white, colour("white_shade"), g.mul(shadow, 0.38))
    white = g.mix(white, colour("white_warm"), g.mul(shaft, 0.32))
    base = g.mix(base, white, flash)

    height = g.blend(hc, hf, reveal)
    height = g.mul(height, g.inv(g.mul(flash, 0.42)))
    rough = g.mad(g.blend(grain, barb, reveal), 0.135, 0.725)
    return g.finish(base, rough, height, p["wing_bump"], 0.42)


def tail_material():
    g = Shader("Skua_Rectrices")
    across, along, under = g.attr("plume")
    base, h, barb, shaft, shadow, tone = long_feathers(
        g, across, along, 92.0, under
    )
    base = g.mix(
        base, colour("brown"),
        g.mul(g.inv(g.ramp(along, 0.03, 0.64)), 0.52)
    )
    base = g.mix(
        base, colour("flight_edge"),
        g.mul(g.ramp(along, 0.82, 1.0), 0.13)
    )
    return g.finish(
        base, g.mad(barb, 0.12, 0.751), h,
        S["plumage"]["tail_bump"], 0.38
    )


def bill_material():
    g = Shader("Skua_Horn")
    d, z, flank = g.attr("plume")
    grain = g.noise(g.mul(d, 0.115), g.mul(z, 0.31), 101.0, 2.0)
    plate_line = g.add(d, g.mul(g.sub(z, 44.0), 0.32))
    plate = g.inv(g.ramp(plate_line, S["bill_plate"] - 1.5,
                         S["bill_plate"] + 1.5))
    base = g.mix(colour("bill_dark"), colour("bill"),
                 g.mad(grain, 0.63, 0.24))
    base = g.mix(base, colour("bill_plate"), g.mul(plate, 0.59))

    boundary = g.inv(g.ramp(
        g.abs(g.sub(plate_line, S["bill_plate"])), 0.42, 1.75
    ))
    base = g.mix(base, colour("bill_dark"), g.mul(boundary, 0.62))
    hook = g.ramp(d, 34.0, 50.0)
    seam_z = g.sub(
        g.add(S["bill_seam_z"], g.mul(d, 0.025)),
        g.mul(g.square(hook), 8.1)
    )
    seam = g.inv(g.ramp(g.abs(g.sub(z, seam_z)), 0.35, 1.16))
    seam = g.mul(seam, g.ramp(flank, 0.36, 0.84))
    base = g.mix(base, colour("bill_dark"), g.mul(seam, 0.92))

    nx, nz, nw, nh = S["nostril"]
    slit = g.add(
        g.square(g.mul(g.sub(d, nx), 1.0 / nw)),
        g.square(g.mul(g.sub(z, nz), 1.0 / nh))
    )
    nostril = g.mul(
        g.inv(g.ramp(slit, 0.30, 1.55)),
        g.ramp(flank, 0.36, 0.80)
    )
    base = g.mix(base, colour("bill_dark"), nostril)
    base = g.mix(
        base, colour("bill_edge"),
        g.mul(g.ramp(z, 50.0, 56.5), 0.115)
    )
    return g.finish(base, g.mad(grain, 0.11, 0.315))


def eye_material():
    g = Shader("Skua_DarkBrownEyes")
    r, _, _ = g.attr("plume")
    iris = g.mul(
        g.ramp(r, 0.37, 0.61),
        g.inv(g.ramp(r, 0.81, 1.0))
    )
    base = g.mix(colour("eye"), colour("iris"), g.mul(iris, 0.74))
    base = g.mix(base, colour("eye_edge"), g.ramp(r, 0.89, 1.0))
    return g.finish(base, 0.145)


def foot_material():
    g = Shader("Skua_TuckedFeet")
    x, y, z = g.attr("plume")
    grain = g.noise(g.mul(x, 0.21), g.mul(y, 0.13), g.mul(z, 0.18), 1.5)
    base = g.mix(colour("foot"), colour("foot_light"),
                 g.mul(grain, 0.68))
    return g.finish(base, g.mad(grain, 0.10, 0.60))


MATERIALS = {
    "body": feather_material(False),
    "sitting": feather_material(True),
    "wing": wing_material(),
    "tail": tail_material(),
    "bill": bill_material(),
    "eye": eye_material(),
    "foot": foot_material(),
}


# ----------------------------------------------------------------------
# Mesh assembly
# ----------------------------------------------------------------------

class MeshBuilder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = mathutils.Vector(origin)
        self.vertices = []
        self.plumes = []
        self.folds = []
        self.faces = []
        self.face_material = []
        self.face_detail = []
        self.face_smooth = []
        self.face_coordinates = []
        self.slots = []

    def vertex(self, xyz, plume=(0.0, 0.0, 0.0),
               fold=(0.0, 0.0, 0.0)):
        i = len(self.vertices)
        self.vertices.append(tuple(xyz))
        self.plumes.append(tuple(plume))
        self.folds.append(tuple(fold))
        return i

    def face(self, indices, material, detail=0.2, smooth_face=True,
             coordinates=None):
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

        detail_attr = mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE'
        )
        plume_attr = mesh.attributes.new(
            name="plume", type='FLOAT_VECTOR', domain='CORNER'
        )
        fold_attr = mesh.attributes.new(
            name="fold", type='FLOAT_VECTOR', domain='CORNER'
        )

        # Reacquire attributes after allocating all custom-data layers.
        detail_attr = mesh.attributes["detail"]
        plume_attr = mesh.attributes["plume"]
        fold_attr = mesh.attributes["fold"]

        for i, poly in enumerate(mesh.polygons):
            poly.material_index = self.face_material[i]
            poly.use_smooth = self.face_smooth[i]
            detail_attr.data[i].value = self.face_detail[i]
            material = self.slots[self.face_material[i]]
            indices = self.faces[i]

            if self.face_coordinates[i] is not None:
                coordinates = self.face_coordinates[i]
            else:
                coordinates = [self.plumes[v] for v in indices]

            # The body wraps once around its keel. Corner attributes permit
            # a continuous longitudinal feather field across this seam.
            if material in ("body", "sitting"):
                angles = [p[1] for p in coordinates]
                if max(angles) - min(angles) > 0.5:
                    coordinates = [
                        (p[0], p[1] + (1.0 if p[1] < 0.5 else 0.0), p[2])
                        for p in coordinates
                    ]

            for j, li in enumerate(poly.loop_indices):
                plume_attr.data[li].vector = coordinates[j]
                fold_attr.data[li].vector = self.folds[indices[j]]

        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)

        # Triangulation is final, so the budget is independent of the
        # triangulation policy of an exporter or game engine.
        bmesh.ops.triangulate(
            bm, faces=list(bm.faces),
            quad_method='BEAUTY', ngon_method='BEAUTY'
        )
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        if any(not e.is_manifold for e in bm.edges):
            bm.free()
            raise ValueError("Open or non-manifold surface in " + self.name)

        # Check each closed island independently, including the small
        # embedded eye, horn and foot components.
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
                         coordinate_function=None):
    # Join unequal closed rings by following the same perimeter parameter
    # on each. No duplicated edges or open seams are introduced.
    i = 0
    j = 0
    na = len(a)
    nb = len(b)

    def emit(ids):
        coords = None
        if coordinate_function is not None:
            coords = [coordinate_function(v) for v in ids]
        builder.face(ids, material, coordinates=coords)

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


def make_bill(builder, dy=0.0, dz=0.0):
    rings = []
    count = S["bill_segments"]
    base_y = S["bill_base_y"]

    for y, width, top, bottom in S["bill"]:
        ring = []
        center = (top + bottom) * 0.5
        height = (top - bottom) * 0.5
        for j in range(count):
            a = TAU * j / count
            c = math.cos(a)
            s = math.sin(a)
            # A full culmen and a slightly narrower lower mandible.
            x = width * s * (0.94 + 0.12 * c)
            z = center + height * c
            ring.append(builder.vertex(
                (x, y + dy, z + dz),
                (base_y - y, z, abs(s))
            ))
        if rings:
            builder.bridge(rings[-1], ring, "bill", 0.45)
        rings.append(ring)

    for ring, (y, z) in zip((rings[0], rings[-1]), S["bill_poles"]):
        pole = builder.vertex(
            (0.0, y + dy, z + dz),
            (base_y - y, z, 0.0)
        )
        builder.pole(ring, pole, "bill", 0.45)


def horizontal_face_width(y, z, count):
    # Intersect the visible cheek facets at a requested height. This keeps
    # the lower edge of each eye embedded even on the coarser flight head.
    rows = S["face"]
    if y <= rows[0][0]:
        lo = hi = rows[0]
        t = 0.0
    elif y >= rows[-1][0]:
        lo = hi = rows[-1]
        t = 0.0
    else:
        for a, b in zip(rows[:-1], rows[1:]):
            if a[0] <= y <= b[0]:
                lo, hi = a, b
                t = (y - a[0]) / (b[0] - a[0])
                break

    width = lerp(lo[1], hi[1], t)
    top = lerp(lo[2], hi[2], t)
    bottom = lerp(lo[3], hi[3], t)
    center = (top + bottom) * 0.5
    h = (top - bottom) * 0.5
    cs = clamp((z - center) / h, -1.0, 1.0)
    a = math.acos(cs)
    step = TAU / count
    j = min(count // 2 - 1, int(a / step))
    a0 = j * step
    a1 = (j + 1) * step
    c0 = math.cos(a0)
    c1 = math.cos(a1)
    q = clamp((cs - c0) / (c1 - c0))
    return width * lerp(math.sin(a0), math.sin(a1), q)


def make_eyes(builder, count, dy=0.0, dz=0.0):
    e = S["eye"]
    for side in (-1.0, 1.0):
        rings = []
        for radial, relief in e["rings"]:
            ring = []
            for j in range(e["segments"]):
                a = TAU * j / e["segments"]
                y = e["y"] + math.cos(a) * e["radius"] * radial
                z = e["z"] + math.sin(a) * e["radius"] * radial
                x = horizontal_face_width(y, z, count)
                ring.append(builder.vertex(
                    (side * (x + relief), y + dy, z + dz),
                    (radial, math.cos(a), math.sin(a))
                ))
            if rings:
                builder.bridge(rings[-1], ring, "eye", 1.0)
            rings.append(ring)

        x = horizontal_face_width(e["y"], e["z"], count)
        front = builder.vertex(
            (side * (x + e["height"]), e["y"] + dy, e["z"] + dz),
            (0.0, 0.0, 0.0)
        )
        back = builder.vertex(
            (side * (x - e["back_depth"]), e["y"] + dy, e["z"] + dz),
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
                ring.append(builder.vertex((x, y, z), (x, y, z)))
            if rings:
                builder.bridge(rings[-1], ring, "foot")
            rings.append(ring)
        for ring, (x, y, z) in zip(
            (rings[0], rings[-1]), S["foot_poles"]
        ):
            p = (side * x, y, z)
            builder.pole(ring, builder.vertex(p, p), "foot")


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
            y -= settings["wedge"] * abs(v) ** 1.46
            if j % 2 == 0:
                y -= S["tail_notches"][j // 2]
            else:
                y += S["tail_variation"][j // 2]
            z += 0.47 * math.sin(q * PI * 3.0)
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


def make_tail(builder, root, root_params, settings):
    band, bp, _, _ = tail_ring(builder, settings, False)
    end, ep, upper, lower = tail_ring(builder, settings, True)
    root_set = set(root)
    max_x = max(abs(builder.vertices[v][0]) for v in root)
    z_mid = sum(builder.vertices[v][2] for v in root) / len(root)

    def root_flow(v):
        if v not in root_set:
            return builder.plumes[v]
        x, y, z = builder.vertices[v]
        return (
            (0.5 + 0.5 * x / max_x) * S["tail_feathers"],
            0.0,
            clamp(0.5 + (z_mid - z) / 12.0)
        )

    bridge_parameterized(
        builder, root, root_params, band, bp, "tail", root_flow
    )
    bridge_parameterized(builder, band, bp, end, ep, "tail")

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
    distance = 0.0
    previous = None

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
            c = math.cos(angle)
            s = math.sin(angle)
            across = min(j, count - j)
            a = (c + 1.0) * 0.5
            y = lerp(yb, yt, a)
            z = lerp(zb, zt, a)
            x = width * s

            if seated:
                # The folded surface is part of the torso topology.
                # Its lower margin has a soft roll into the flank.
                if index >= len(S["face"]):
                    growth = smooth(-98.0, -8.0, y)
                    fade = 1.0 - smooth(128.0, 169.0, y)
                    edge = lerp(4.0, 7.0, growth)
                    edge -= smooth(64.0, 155.0, y)
                    v = across - edge
                    relief = S["fold_relief"] * growth * fade
                    roll = math.exp(-((v + 1.0) / 1.78) ** 2)
                    tuck = math.exp(-((v - 0.62) / 0.88) ** 2)
                    x += math.copysign(
                        relief * (0.91 * roll - 0.28 * tuck)
                        * abs(s), s
                    )
                    z += relief * 0.40 * roll

                    end_blend = smooth(120.0, 169.0, yt)
                    if end_blend > 0.0:
                        end_x, end_z = S["fold_terminal"][across]
                        target_x = math.copysign(end_x, s)
                        x = lerp(x, target_x, end_blend ** 2)
                        z = lerp(z, end_z, end_blend ** 2)

                fold = (y, float(across), 1.0)
            else:
                amplitude, shoulder_y, spread = S["shoulder_swell"]
                swell = math.exp(-((y - shoulder_y) / spread) ** 2)
                x *= 1.0 + amplitude * swell * c
                fold = (0.0, 0.0, 0.0)

            # A ventral seam leaves the crown and nape uninterrupted.
            wrap = (j / count + 0.5) % 1.0
            arc = distance + (1.0 - c * c) * 0.75
            ring.append(builder.vertex(
                (x, y, z), (arc, wrap, c), fold
            ))

        if rings:
            detail = 0.45 if distances[-2] < S["face_detail_end"] else 0.2
            builder.bridge(rings[-1], ring, material, detail)
        rings.append(ring)

    pole_y, pole_z = S["face_pole"]
    pole = builder.vertex(
        (0.0, pole_y + dy, pole_z + dz),
        (0.0, 0.5, 0.0),
        (pole_y + dy, 6.0, 1.0 if seated else 0.0)
    )
    builder.pole(rings[0], pole, material, 0.45)

    make_bill(builder, dy, dz)
    make_eyes(builder, count, dy, dz)
    return rings[-1], distance


def body():
    builder = MeshBuilder(S["name"])
    root, _ = torso(builder, False)
    params = [j / len(root) for j in range(len(root))]
    make_tail(builder, root, params, S["flight_tail"])
    make_feet(builder)
    return builder.finish()


# ----------------------------------------------------------------------
# Wings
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
    y -= S["wing_outer_bow"] * outer_curve * 4.0 * u * (1.0 - u)

    camber = S["wing_camber"] * thickness
    centre = S["wing_level"]
    centre -= S["wing_leading_drop"] * (1.0 - u)
    centre += camber * math.sin(PI * (u ** 0.82))
    centre += 0.85 * math.sin(x * 0.013) * thickness

    if edge:
        h = S["wing_edge_half_thickness"] * (0.75 + 0.25 * thickness)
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

    def vertex_at(ray, number, u, profile_height, direction,
                  edge=False):
        position = wing_point(
            side, ray, u, profile_height, direction, number, edge
        )
        lower = 0.5 if direction == 0 else (0.0 if direction > 0 else 1.0)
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

        # The leading edge, cambered upper surface and hollow underside
        # form a continuous closed aerofoil.
        for j in (0, 1, 2, 3, 4, 8, 9, 10, 11, 12):
            k = (j + 1) % 13
            builder.face((a[j], b[j], b[k], a[k]), "wing")

        extra = ra[6]
        top = [a[6]]
        bottom = [a[7]]
        if extra == 3:
            fractions = S["wing_tip_fractions"]
        elif extra == 2:
            fractions = (0.33, 0.69)
        else:
            fractions = (0.51,)

        for q, t in enumerate(fractions):
            ray = tuple(lerp(ra[k], rb[k], t) for k in range(7))
            if i >= wrist:
                trim = S["primary_tip_trim"][i - wrist][q]
                u = 1.0 - trim
            else:
                u = 1.0 - 0.0018 * (1.0 + math.sin(i * 2.37 + q))

            top.append(vertex_at(ray, i + t, u, 0.0, 1, True))
            bottom.append(vertex_at(ray, i + t, u, 0.0, -1, True))

        top.append(b[6])
        bottom.append(b[7])

        # Fan the final chord interval directly into the cut outline.
        # The separate primary tips share solid material farther forward.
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

    # Close the narrow outer leading margin without a flat projecting cap.
    last = rings[-1]
    builder.face((last[0], last[1], last[12]), "wing")
    for j in range(1, 6):
        builder.face(
            (last[j], last[j + 1], last[12 - j], last[13 - j]),
            "wing", smooth_face=False
        )

    return builder.finish()


# ----------------------------------------------------------------------
# Sitting pose
# ----------------------------------------------------------------------

def folded_tips(builder, terminal, centre, distance):
    template = S["fold_tip_section"]
    segments = S["sitting_segments"]
    tips = S["fold_tips"]

    for side in (1, -1):
        previous = [
            terminal[(side * j) % segments] for j in range(7)
        ] + [centre]

        for y, cx, cz, w, h, crossover in tips:
            ring = []
            for j, (sx, sz) in enumerate(template):
                x = side * (cx + sx * w)
                z = cz + sz * h + side * crossover
                local_lateral = float(j) if j < 7 else 3.2
                wrap = (0.5 + side * local_lateral / segments) % 1.0
                ring.append(builder.vertex(
                    (x, y, z),
                    (distance + y - 169.0, wrap, 0.61),
                    (y, local_lateral, 1.0)
                ))
            builder.bridge(previous, ring, "sitting")
            previous = ring

        x, y, z, cross = S["fold_tip_pole"]
        # The farthest primary of one side extends slightly farther.
        y -= 3.2 if side < 0 else 0.0
        pole = builder.vertex(
            (side * x, y, z + side * cross),
            (distance + y - 169.0, 0.5, 0.53),
            (y, 3.25, 1.0)
        )
        builder.pole(previous, pole, "sitting")


def sitting():
    # Build in local waterline coordinates. The final object transform
    # supplies the separate baking position.
    builder = MeshBuilder("Move_Sitting")
    terminal, distance = torso(builder, True)
    centre = builder.vertex(
        (0.0, 169.0, S["fold_split_z"]),
        (distance, 0.5, 0.13),
        (169.0, 3.25, 1.0)
    )

    # Three closed continuations share the last rump section. The upper
    # two continue directly into the folded primary tracts. The lower
    # continuation becomes the broad, short tail.
    folded_tips(builder, terminal, centre, distance)

    tail_root = [centre] + terminal[6:19]
    tail_params = [0.0] + [
        0.25 + 0.50 * j / 12.0 for j in range(13)
    ]
    make_tail(builder, tail_root, tail_params, S["sitting_tail"])

    obj = builder.finish()
    obj.location = mathutils.Vector(S["sitting_origin"]) * U
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ----------------------------------------------------------------------
# Assemble the four game meshes.
# ----------------------------------------------------------------------

great_skua = body()
left_wing = wing(1)
right_wing = wing(-1)
resting_skua = sitting()

for part in (left_wing, right_wing, resting_skua):
    part.parent = great_skua

objects = (great_skua, left_wing, right_wing, resting_skua)

triangle_count = 0
for obj in objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangle_count += len(mesh.loop_triangles)

    detail = mesh.attributes.get("detail")
    if detail is None or detail.domain != 'FACE' or detail.data_type != 'FLOAT':
        raise RuntimeError("Missing face detail attribute on " + obj.name)
    if not mesh.materials:
        raise RuntimeError("Missing material on " + obj.name)
    if any(len(p.vertices) != 3 for p in mesh.polygons):
        raise RuntimeError("Untriangulated geometry on " + obj.name)

if triangle_count > 6000:
    raise RuntimeError(
        "GreatSkua exceeds the triangle budget: " + str(triangle_count)
    )
