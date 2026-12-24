import bpy
import bmesh
import mathutils
import math
import random


# Great skua, Stercorarius skua.
# Anatomical measurements are in millimetres.
# Mesh coordinates are converted to metres at assembly.
# Colours are specified in sRGB.

SPECIES = {
    "name": "GreatSkua",
    "seed": 18743,
    "unit": 0.001,
    "triangle_limit": 6600,
    "shoulder": (60.0, -65.0, 28.0),
    "sitting_origin": (0.0, 0.0, -600.0),
    "flight_segments": 16,
    "sitting_segments": 18,

    # Axial position, half width, dorsal height, ventral height.
    "face": [
        (-219.50,  8.65, 54.20, 36.40),
        (-216.10, 14.20, 57.70, 31.80),
        (-211.00, 20.40, 63.65, 25.20),
        (-204.90, 25.95, 70.40, 18.60),
        (-197.30, 30.15, 76.25, 13.70),
        (-189.70, 32.50, 79.90,  9.80),
    ],
    "face_pole": (-222.65, 44.65),
    "face_feather_point": (2.95, 2.20, 1.18, 0.35),
    "face_detail_end": 65.0,
    "head_section_shift": 0.177,
    "crown_flattening": 0.31,
    "brow_relief": 1.02,
    "socket_depth": 0.83,

    # The skull retains its proportions. The shortened bill is set back
    # relative to the forehead. A rigid translation of the flying head
    # blends into the neck to retain the previous overall flight length.
    "flight_head_advance": 12.18,
    "head_blend_rows": (7.0, 21.0),
    "flight_length": 549.08,

    "flight_profile": [
        (-182.0, 33.2, 81.30,   6.8),
        (-174.5, 34.0, 81.05,   3.4),
        (-167.0, 35.2, 79.50,  -0.8),
        (-159.5, 36.9, 76.80,  -6.8),
        (-152.0, 39.2, 73.95, -13.4),
        (-144.5, 42.0, 72.00, -20.1),
        (-137.0, 45.2, 71.00, -27.1),
        (-129.0, 49.4, 70.70, -33.4),
        (-120.0, 54.0, 70.80, -39.0),
        (-111.0, 58.5, 71.30, -44.1),
        (-102.0, 63.1, 72.20, -49.3),
        ( -93.0, 66.9, 73.30, -53.0),
        ( -84.0, 69.6, 74.20, -56.5),
        ( -75.0, 71.5, 74.80, -59.2),
        ( -65.0, 72.5, 75.00, -61.4),
        ( -51.0, 73.0, 74.80, -63.5),
        ( -34.0, 72.7, 74.00, -64.7),
        ( -14.0, 71.4, 72.00, -65.0),
        (   8.0, 69.0, 69.50, -63.3),
        (  30.0, 65.4, 66.00, -59.0),
        (  51.0, 61.2, 62.00, -53.0),
        (  70.0, 56.8, 58.00, -45.0),
        (  87.0, 52.4, 53.50, -35.2),
        ( 101.0, 48.9, 49.50, -25.4),
        ( 115.0, 45.5, 45.50, -15.6),
        ( 128.0, 42.1, 41.50,  -6.9),
        ( 140.0, 39.8, 37.80,   0.4),
        ( 151.0, 38.0, 34.50,   6.8),
        ( 163.0, 37.2, 31.50,  12.5),
        ( 175.0, 37.5, 29.00,  17.0),
    ],

    "shoulder_swell": (0.112, -68.0, 67.0),
    "shoulder_fairing": (7.15, -126.0, 36.0, 27.0, 24.0),

    "flight_tail": {
        "band": (212.0, 46.5, 22.7, 2.9),
        "tip": (280.0, 55.5, 22.5, 1.05),
        "wedge": 13.0,
        "arch": 3.9,
        "notch_scale": 0.56,
        "variation_scale": 0.65,
        "corner": 3.2,
        "segments": 24,
    },

    "sitting_head_offset": (12.0, 121.0),

    # Dorsal y and z, ventral y and z, half width.
    "sitting_profile": [
        (-170.0, 202.10, -170.0, 127.8, 33.2),
        (-162.5, 201.85, -164.8, 125.0, 34.2),
        (-155.0, 200.00, -161.5, 121.9, 35.9),
        (-147.5, 196.80, -160.1, 118.0, 38.0),
        (-140.0, 192.20, -161.0, 113.4, 40.8),
        (-133.0, 186.40, -163.8, 107.9, 44.0),
        (-126.5, 179.80, -167.0, 102.0, 47.4),
        (-120.0, 172.80, -170.0,  95.5, 50.8),
        (-113.5, 165.60, -173.0,  88.3, 54.1),
        (-107.0, 158.50, -176.0,  80.8, 57.2),
        (-100.5, 151.60, -179.0,  72.5, 60.2),
        ( -93.0, 144.70, -181.0,  63.7, 63.1),
        ( -84.0, 138.00, -182.0,  54.3, 65.8),
        ( -75.0, 131.90, -182.0,  44.4, 68.2),
        ( -65.0, 126.30, -181.0,  34.0, 70.5),
        ( -54.0, 121.20, -178.0,  22.8, 72.5),
        ( -42.0, 116.80, -174.0,  11.0, 74.1),
        ( -28.0, 113.20, -168.0,  -1.0, 75.5),
        ( -12.0, 110.40, -159.0, -13.0, 76.7),
        (   6.0, 108.30, -145.0, -25.8, 77.6),
        (  29.0, 106.80, -123.0, -38.0, 78.0),
        (  53.0, 106.00,  -94.0, -47.0, 77.8),
        (  77.0, 105.70,  -55.0, -53.0, 76.1),
        (  98.0, 105.40,  -13.0, -55.0, 73.0),
        ( 116.0, 104.80,   30.0, -51.0, 68.7),
        ( 132.0, 103.10,   65.0, -41.0, 62.7),
        ( 145.0, 100.20,   98.0, -21.0, 56.0),
        ( 155.0,  96.50,  126.0,   8.0, 49.0),
        ( 164.0,  92.10,  150.0,  36.0, 43.0),
        ( 171.0,  87.80,  165.0,  55.0, 39.7),
        ( 178.0,  84.00,  178.0,  66.0, 37.5),
    ],

    "fold_stations": [
        (22, 3.74, 4.48, 0.20, 0.12),
        (23, 3.06, 5.10, 0.51, 0.34),
        (24, 2.47, 5.67, 0.76, 0.61),
        (25, 1.99, 6.05, 0.93, 0.84),
        (26, 1.59, 6.31, 1.04, 0.97),
        (27, 1.27, 6.47, 1.10, 1.00),
        (28, 1.02, 6.53, 1.10, 1.00),
        (29, 0.86, 6.45, 1.07, 1.00),
        (30, 0.76, 6.29, 1.03, 0.98),
        (31, 0.71, 6.10, 0.99, 0.96),
        (32, 0.67, 5.88, 0.94, 0.94),
        (33, 0.64, 5.54, 0.89, 0.92),
        (34, 0.62, 5.02, 0.84, 0.89),
    ],

    "fold_section": [
        (0.000, -2.10, 0.00),
        (0.115,  1.95, 0.00),
        (0.235,  4.55, 0.00),
        (0.335,  5.75, 0.00),
        (0.409,  4.76, 0.00),
        (0.512,  5.42, 0.18),
        (0.623,  5.75, 0.38),
        (0.702,  4.48, 0.50),
        (0.794,  4.85, 0.90),
        (0.904,  4.63, 1.40),
        (0.982,  3.52, 1.64),
        (1.023,  0.78, 0.75),
        (0.738, -6.20, 0.00),
        (0.244, -5.65, 0.00),
    ],

    "fold_terminal": [
        ( 1.0, 82.6),
        ( 7.0, 88.2),
        (16.5, 90.3),
        (27.3, 88.5),
        (36.4, 83.8),
        (40.2, 78.1),
        (36.4, 72.8),
        (27.3, 72.2),
        (16.5, 75.0),
        ( 7.0, 78.1),
    ],

    "fold_tip_section": [
        (-1.00,  0.00),
        (-0.79,  0.76),
        (-0.30,  1.00),
        ( 0.29,  0.92),
        ( 0.79,  0.67),
        ( 1.00,  0.00),
        ( 0.79, -0.63),
        ( 0.29, -0.91),
        (-0.30, -0.94),
        (-0.79, -0.63),
    ],

    "fold_tip_v": (
        0.00, 0.14, 0.345, 0.555, 0.785,
        1.00, 0.785, 0.555, 0.345, 0.14
    ),

    "fold_tips": [
        (195.0, 17.9, 81.6, 20.1, 7.10, 0.35),
        (216.0, 13.0, 83.1, 19.3, 5.90, 0.95),
        (237.0,  7.0, 85.7, 17.8, 5.05, 1.65),
        (256.0,  1.8, 89.0, 15.7, 4.40, 2.20),
        (272.0, -2.0, 92.0, 13.2, 3.75, 2.35),
        (282.0, -4.3, 93.7, 10.5, 3.05, 2.05),
        (286.0, -5.0, 94.2,  7.7, 1.85, 1.55),
    ],

    "fold_end_rounding": 3.25,
    "fold_start": -103.0,
    "fold_end": 286.0,

    "sitting_tail": {
        "band": (204.0, 42.5, 75.6, 4.5),
        "tip": (253.0, 44.0, 82.0, 1.65),
        "wedge": 7.8,
        "arch": 2.7,
        "notch_scale": 0.065,
        "variation_scale": 0.13,
        "corner": 3.6,
        "segments": 12,
    },

    "tail_feathers": 12,
    "tail_notches": [
        0.0, 3.2, 3.9, 3.0, 4.0, 3.6, 1.6,
        3.4, 4.1, 3.0, 3.7, 3.1, 0.0,
    ],
    "tail_variation": [
        -0.8, 0.1, -0.6, 0.5, -0.3, 0.5,
         0.3, 0.0, -0.6, 0.4, -0.7, -0.9,
    ],

    # Compact skua bill. Axial distances start at the forehead feathers.
    # Each station gives distance, half width, upper and lower heights.
    "bill_base_y": -220.90,
    "bill_length": 36.0,
    "bill_base_depth": 20.9,
    "bill_pre_hook_depth": 14.0,
    "bill_width": 11.0,
    "hook_overlap": 4.0,

    "upper_bill": [
        (-5.50, 7.20, 55.60, 41.94),
        ( 0.00, 7.70, 56.40, 41.95),
        ( 6.00, 7.05, 55.15, 41.91),
        (12.50, 6.10, 53.50, 41.84),
        (17.00, 5.62, 52.35, 41.79),
        (19.50, 5.34, 51.58, 41.75),
        (22.30, 5.43, 51.45, 41.53),
        (26.50, 5.35, 51.04, 40.94),
        (30.85, 4.83, 49.25, 38.78),
        (34.10, 3.79, 45.32, 34.30),
        (35.60, 2.06, 40.22, 33.22),
    ],

    "upper_section": [
        ( 0.000, 1.000),
        ( 0.595, 0.945),
        ( 0.915, 0.752),
        ( 1.000, 0.365),
        ( 0.905, 0.063),
        ( 0.000, 0.000),
        (-0.905, 0.063),
        (-1.000, 0.365),
        (-0.915, 0.752),
        (-0.595, 0.945),
    ],

    "upper_poles": [
        (-7.0, 47.8),
        (36.0, 36.15),
    ],

    "lower_bill": [
        (-5.00, 9.60, 43.02, 33.60),
        ( 0.00, 7.90, 42.94, 35.50),
        ( 7.50, 6.30, 42.85, 36.70),
        (15.00, 5.45, 42.76, 37.25),
        (22.30, 4.88, 42.46, 37.45),
        (27.30, 4.39, 41.75, 37.06),
        (30.80, 3.09, 40.08, 37.22),
    ],

    "lower_section": [
        ( 0.000, 1.000),
        ( 0.866, 0.978),
        ( 1.000, 0.680),
        ( 0.748, 0.145),
        ( 0.000, 0.000),
        (-0.748, 0.145),
        (-1.000, 0.680),
        (-0.866, 0.978),
    ],

    "lower_poles": [
        (-6.6, 39.3),
        (31.95, 38.52),
    ],

    "nostril": (13.9, 47.85, 2.84, 0.73),
    "gape": (6.0, 42.47, 42.83),
    "bill_plate": 19.6,
    "bill_plate_softness": 2.45,

    "eye": {
        "y": -191.6,
        "z": 53.4,
        "radius": 5.03,
        "segments": 14,
        "rings": [
            (1.055, -0.48),
            (0.916,  0.33),
            (0.540,  1.17),
        ],
        "height": 1.53,
        "back_depth": 1.80,
    },

    "feet": [
        (104.0, 14.0, -20.8, 4.9, 4.3),
        (120.0, 16.3, -10.5, 5.8, 4.6),
        (141.0, 18.5,   1.1, 9.6, 3.8),
        (157.0, 20.2,   9.2, 8.3, 2.7),
    ],

    "foot_poles": [
        (13.0, 98.0, -18.0),
        (21.5, 166.0, 13.0),
    ],
    "foot_segments": 6,

    # Leading x/y, trailing x/y, thickness, trailing division,
    # extra samples for the feather-tip silhouette.
    "wing_outline": [
        ( 12,  -91.0,  14, -29, 0.46, 1.000, 1),
        ( 18, -109.0,  23,  -3, 0.67, 0.998, 1),
        ( 27, -124.0,  34,  12, 0.85, 0.995, 1),
        ( 44, -138.5,  50,  18, 1.01, 0.991, 1),
        ( 70, -148.0,  70,  22, 1.15, 0.988, 1),
        ( 94, -147.0,  94,  24, 1.12, 0.991, 1),
        (119, -144.5, 119,  26, 1.09, 0.986, 1),
        (143, -142.0, 143,  27, 1.06, 0.989, 1),
        (167, -140.0, 167,  27, 1.03, 0.987, 1),
        (192, -140.5, 192,  26, 1.01, 0.988, 1),
        (216, -143.0, 216,  22, 0.99, 0.985, 1),
        (240, -147.5, 241,  14, 0.97, 0.988, 1),
        (262, -151.5, 266,   5, 0.95, 0.985, 1),
        (284, -155.0, 292,  -5, 0.94, 0.984, 3),
        (300, -157.0, 323,  -3, 0.92, 0.982, 3),
        (316, -158.0, 356,   2, 0.90, 0.979, 3),
        (333, -158.0, 391,   9, 0.87, 0.976, 3),
        (351, -157.0, 431,  17, 0.84, 0.967, 3),
        (370, -155.0, 474,  24, 0.80, 0.955, 5),
        (391, -152.0, 523,  30, 0.75, 0.934, 5),
        (415, -148.0, 572,  29, 0.70, 0.909, 5),
        (440, -142.0, 617,  17, 0.63, 0.878, 5),
        (466, -134.0, 649,  -2, 0.53, 0.892, 5),
        (500, -123.0, 670, -22, 0.37, 1.000, 3),
        (533, -106.0, 665, -35, 0.12, 1.000, 0),
    ],

    "wing_root_pole": (7.0, -65.0, 27.0),
    "wing_wrist_index": 13,
    "wing_profile": [
        (0.000, 0.00),
        (0.018, 0.59),
        (0.084, 0.91),
        (0.240, 1.00),
        (0.465, 0.72),
        (0.735, 0.32),
    ],

    "wing_root_taper": (28.0, 68.0, 0.135),
    "wing_root_chord_blend": (0.105, 0.425),
    "wing_root_coverts": (34.0, 121.0),
    "wing_half_thickness": 10.6,
    "wing_edge_half_thickness": 0.95,
    "wing_camber": 9.1,
    "wing_level": 27.0,
    "wing_leading_drop": 4.0,
    "wing_outer_bow": 5.2,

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
        "circumference_count": 29.0,
        "head_pitch": 10.5,
        "pitch_growth": 0.0165,
        "head_end": 70.0,
        "head_feather_pitch": 4.25,
        "head_feather_count": 49.0,
        "neck_streak_pitch": 13.2,
        "neck_streak_count": 48.0,
        "nape": (27.0, 85.0, 186.0),
        "cap": (36.0, 115.0),
        "wing_covert_pitch": 5.45,
        "buff_gain": 1.50,
        "buff_variation": 1.50,
        "flash_span": (0.82, 8.20),
        "flash_start": 0.325,
        "flash_end": 0.735,
        "fold_flash": (0.574, 0.674, 0.814, 0.956),
        "body_bump": 0.000235,
        "wing_bump": 0.000235,
        "fold_bump": 0.000255,
        "tail_bump": 0.000205,
    },

    "colours": {
        "deep":          (41,  31,  25),
        "brown":         (76,  55,  40),
        "umber":         (103, 75,  51),
        "warm":          (129, 92,  60),
        "ginger":        (160,116,  72),
        "straw":         (196,156, 103),
        "buff":          (209,176, 127),
        "buff_dark":     (147,110,  72),
        "tan":           (166,129,  87),
        "pale_tan":      (188,151, 104),
        "centre":        (48,  35,  27),
        "scap_dark":     (53,  38,  28),
        "scap_warm":     (114, 82,  54),
        "scap_edge":     (173,135,  88),
        "cap":           (39,  29,  23),
        "cap_warm":      (60,  43,  31),
        "face":          (76,  56,  42),
        "face_dark":     (54,  39,  29),
        "eye_surround":  (40,  30,  24),
        "cheek":         (109, 80,  57),
        "cheek_buff":    (166,128,  86),
        "belly_dark":    (66,  54,  45),
        "belly":         (99,  82,  68),
        "belly_light":   (130,109,  88),
        "breast_buff":   (177,144, 104),
        "breast_tip":    (158,130,  98),
        "flight_dark":   (33,  29,  27),
        "flight":        (61,  48,  39),
        "flight_edge":   (99,  77,  58),
        "shaft":         (82,  66,  52),
        "underwing":     (59,  48,  40),
        "under_light":   (94,  76,  60),
        "white":         (229,228,222),
        "white_shade":   (171,164,145),
        "white_warm":    (220,216,202),
        "cream":         (225,222,211),
        "cream_root":    (185,173,149),
        "bill_dark":     (31,  29,  28),
        "bill":          (49,  48,  46),
        "bill_edge":     (84,  81,  75),
        "bill_base":     (69,  68,  65),
        "bill_base_hi":  (88,  86,  80),
        "bill_nail":     (42,  40,  38),
        "gape":          (30,  28,  27),
        "gape_fold":     (48,  36,  29),
        "eye":           (30,  28,  27),
        "iris":          (58,  38,  26),
        "iris_dark":     (38,  29,  24),
        "lid":           (33,  27,  23),
        "foot":          (35,  32,  30),
        "foot_light":    (54,  48,  42),
    },
}


S = SPECIES
U = S["unit"]
PI = math.pi
TAU = 2.0 * PI
V = mathutils.Vector
random.seed(S["seed"])


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def linear_channel(v):
    v /= 255.0
    if v <= 0.04045:
        return v / 12.92
    return ((v + 0.055) / 1.055) ** 2.4


def colour(name):
    return tuple(linear_channel(v) for v in S["colours"][name]) + (1.0,)


# ----------------------------------------------------------------------
# Material graph helpers
# ----------------------------------------------------------------------

class Field:
    def __init__(self, graph, socket):
        self.graph = graph
        self.socket = socket

    def __add__(self, other):
        return self.graph.math("ADD", self, other)

    def __radd__(self, other):
        return self.graph.math("ADD", other, self)

    def __sub__(self, other):
        return self.graph.math("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.graph.math("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.graph.math("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self.graph.math("MULTIPLY", other, self)

    def __truediv__(self, other):
        if isinstance(other, (int, float)):
            return self.graph.math("MULTIPLY", self, 1.0 / other)
        return self.graph.math("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.graph.math("DIVIDE", other, self)

    def __neg__(self):
        return self.graph.math("MULTIPLY", self, -1.0)

    def __abs__(self):
        return self.graph.math("ABSOLUTE", self)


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

    def socket(self, value):
        return value.socket if isinstance(value, Field) else value

    def level(self, *values):
        result = -1
        for value in values:
            socket = self.socket(value)
            if isinstance(socket, bpy.types.NodeSocket):
                result = max(result, self.depth.get(socket.node, 0))
        return result + 1

    def node(self, kind, level=0):
        node = self.nodes.new(kind)
        row = self.rows.get(level, 0)
        self.rows[level] = row + 1
        node.location = (level * 195.0, -row * 225.0)
        self.depth[node] = level
        return node

    def put(self, destination, value):
        value = self.socket(value)
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, destination)
        else:
            destination.default_value = value

    def math(self, operation, *values, saturate=False):
        node = self.node("ShaderNodeMath", self.level(*values))
        node.operation = operation
        node.use_clamp = saturate

        for i, value in enumerate(values):
            self.put(node.inputs[i], value)

        return Field(self, node.outputs[0])

    def sat(self, x):
        return self.math("MULTIPLY", x, 1.0, saturate=True)

    def floor(self, x):
        return self.math("FLOOR", x)

    def fract(self, x):
        return self.math("FRACT", x)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def power(self, x, p):
        return self.math("POWER", x, p)

    def sq(self, x):
        return x * x

    def ramp(self, x, a, b):
        node = self.node("ShaderNodeMapRange", self.level(x, a, b))
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True

        self.put(node.inputs[0], x)
        self.put(node.inputs[1], a)
        self.put(node.inputs[2], b)
        node.inputs[3].default_value = 0.0
        node.inputs[4].default_value = 1.0

        return Field(self, node.outputs[0])

    def band(self, x, start, end, softness):
        return (
            self.ramp(x, start - softness, start + softness)
            * (1.0 - self.ramp(x, end - softness, end + softness))
        )

    def blend(self, a, b, t):
        return a + (b - a) * t

    def mix(self, a, b, t):
        if isinstance(a, str):
            a = colour(a)
        if isinstance(b, str):
            b = colour(b)

        node = self.node("ShaderNodeMix", self.level(a, b, t))
        node.data_type = 'RGBA'
        node.blend_type = 'MIX'
        node.clamp_factor = True

        self.put(node.inputs[0], t)
        self.put(node.inputs[6], a)
        self.put(node.inputs[7], b)

        return node.outputs[2]

    def combine(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ", self.level(x, y, z))
        self.put(node.inputs[0], x)
        self.put(node.inputs[1], y)
        self.put(node.inputs[2], z)
        return node.outputs[0]

    def split(self, vector):
        node = self.node("ShaderNodeSeparateXYZ", self.level(vector))
        self.put(node.inputs[0], vector)
        return tuple(Field(self, node.outputs[i]) for i in range(3))

    def attr(self, name):
        if name not in self.attributes:
            node = self.node("ShaderNodeAttribute")
            node.attribute_type = 'GEOMETRY'
            node.attribute_name = name
            node.label = name
            self.attributes[name] = self.split(node.outputs["Vector"])

        return self.attributes[name]

    def noise(self, x, y, z=0.0, detail=2.0, rough=0.52):
        vector = self.combine(x, y, z)
        node = self.node("ShaderNodeTexNoise", self.level(vector))
        node.noise_dimensions = '3D'

        self.put(node.inputs["Vector"], vector)

        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = rough

        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = 0.0

        if hasattr(node, "normalize"):
            node.normalize = True

        return Field(self, node.outputs["Fac"])

    def random_cell(self, x, y, seed):
        vector = self.combine(x, y, seed)
        node = self.node("ShaderNodeTexWhiteNoise", self.level(vector))
        node.noise_dimensions = '3D'
        self.put(node.inputs["Vector"], vector)
        return Field(self, node.outputs["Value"])

    def random_triplet(self, x, y, seed):
        vector = self.combine(x, y, seed)
        node = self.node("ShaderNodeTexWhiteNoise", self.level(vector))
        node.noise_dimensions = '3D'
        self.put(node.inputs["Vector"], vector)
        return self.split(node.outputs["Color"])

    def centred(self, x, amplitude):
        return (x - 0.5) * amplitude

    def finish(self, base, roughness, height=None,
               distance=0.0002, strength=0.4):
        normal = None

        if height is not None:
            bump = self.node("ShaderNodeBump", self.level(height))
            bump.inputs["Distance"].default_value = distance
            bump.inputs["Strength"].default_value = strength
            self.put(bump.inputs["Height"], height)
            normal = bump.outputs["Normal"]

        bsdf = self.node(
            "ShaderNodeBsdfPrincipled",
            self.level(base, roughness, normal)
        )

        self.put(bsdf.inputs["Base Color"], base)
        self.put(bsdf.inputs["Roughness"], roughness)
        bsdf.inputs["Metallic"].default_value = 0.0

        if normal is not None:
            self.put(bsdf.inputs["Normal"], normal)

        output = self.node(
            "ShaderNodeOutputMaterial",
            self.depth[bsdf] + 1
        )
        self.links.new(bsdf.outputs[0], output.inputs["Surface"])

        return self.mat


# ----------------------------------------------------------------------
# Anatomically directed contour feathers
# ----------------------------------------------------------------------

def contour_feathers(g, across, along, seed):
    broad = g.noise(across * 0.16, along * 0.17, seed, 2.4)
    pitch = g.noise(across * 0.25, along * 0.19, seed + 2.1, 2.0)
    width = g.noise(across * 0.43, along * 0.23, seed + 4.2, 1.7)
    sweep = g.noise(across * 0.28, along * 0.40, seed + 6.1, 1.6)

    x = across + g.centred(broad, 1.54) + g.centred(width, 0.57)
    y = along + g.centred(pitch, 1.96) + g.centred(sweep, 0.64)

    row = g.floor(y)
    fy = g.fract(y)

    # Pigment breakup follows the feather flow. It is shared across
    # adjacent rows so the mottling forms natural groups.
    cluster = g.noise(x * 0.36, y * 0.41, seed + 38.5, 2.15)
    pigment_noise = g.noise(x * 1.20, y * 1.47, seed + 40.5, 1.65)
    barb_noise = g.noise(x * 2.36, y * 0.91, seed + 42.5, 1.35)

    def vane(k, local_y):
        stagger, row_width, row_lean = g.random_triplet(
            k, 0.0, seed + 8.0
        )

        stretch = g.noise(x * 0.36, k * 0.73, seed + 11.0, 1.4)
        movement = g.noise(x * 0.67, k * 0.41, seed + 12.0, 1.3)

        u = (
            x + k * 0.467 + stagger * 0.76
            + g.centred(stretch, 0.67)
            + g.centred(movement, 0.18)
            + g.centred(row_lean, 0.115) * local_y
        )

        ident = g.floor(u)
        lateral = g.fract(u) * 2.0 - 1.0
        dx = abs(lateral)

        tone, length, shape = g.random_triplet(
            ident, k, seed + 15.0
        )
        pigment, lean, wear = g.random_triplet(
            ident, k, seed + 17.0
        )

        richness, patch_width, offset = g.random_triplet(
            ident, k, seed + 44.0
        )
        patch_length, asymmetry, hue = g.random_triplet(
            ident, k, seed + 46.0
        )

        roundness = g.power(
            g.maximum(1.0 - dx * dx, 0.0),
            0.57 + shape * 0.34
        )

        end = (
            0.166
            + roundness * (0.343 + length * 0.256)
            + g.centred(row_width, 0.085)
            + lateral * g.centred(lean, 0.115)
        )

        tip_distance = end - local_y
        flank_distance = (1.0 - dx) * (0.55 + shape * 0.16)
        outline_distance = g.minimum(tip_distance, flank_distance)

        seam = g.ramp(dx, 0.72, 1.0)
        tone_soft = g.blend(tone, 0.47, seam * 0.91)
        pigment_soft = g.blend(pigment, 0.48, seam * 0.92)

        centre_shift = (
            g.centred(lean, 0.215)
            * (0.48 + g.ramp(tip_distance, 0.0, 0.61) * 0.52)
        )

        shaft_distance = abs(lateral - centre_shift)

        centre = (
            (1.0 - g.ramp(shaft_distance, 0.07, 0.72))
            * g.ramp(tip_distance, 0.015, 0.19)
        )

        margin_width = 0.074 + wear * 0.070

        margin = (
            (1.0 - g.ramp(
                abs(outline_distance - margin_width * 0.75),
                0.009, margin_width
            ))
            * g.ramp(outline_distance, -0.04, 0.035)
            * (1.0 - g.ramp(tip_distance, 0.55, 1.18))
            * (1.0 - seam * 0.82)
        )

        side_light = g.blend(
            g.ramp(lateral, -0.78, 0.59),
            1.0 - g.ramp(lateral, -0.59, 0.78),
            lean
        )

        margin *= 0.63 + side_light * 0.37

        streak = (
            (1.0 - g.ramp(
                abs(lateral - g.centred(lean, 0.73)),
                0.035, 0.33
            ))
            * g.ramp(tip_distance, 0.02, 0.20)
            * (1.0 - g.ramp(tip_distance, 0.69, 1.19))
        )

        # Broad, asymmetric deposits of buff pigment on the distal vane.
        # Some occupy most of a feather while others are small fragments.
        patch_axis = (
            g.centred(offset, 0.91)
            + g.centred(asymmetry, 0.41) * tip_distance
            + g.centred(pigment_noise, 0.31)
        )

        patch_distance = abs(lateral - patch_axis)
        width_limit = 0.32 + patch_width * 0.72

        lateral_mask = 1.0 - g.ramp(
            patch_distance,
            width_limit * 0.33,
            width_limit
        )

        patch_depth = (
            0.112 + patch_length * 0.425
            + g.centred(pigment_noise, 0.18)
            + g.centred(barb_noise, 0.085)
            + lateral * g.centred(asymmetry, 0.17)
        )

        distal_mask = (
            g.ramp(tip_distance, -0.092, 0.039)
            * (1.0 - g.ramp(
                tip_distance, patch_depth * 0.48, patch_depth + 0.12
            ))
        )

        patch_strength = g.ramp(
            richness * 0.72 + cluster * 0.28,
            0.18, 0.87
        )

        patch_strength = g.sat(
            0.5 + (patch_strength - 0.5)
            * S["plumage"]["buff_variation"]
        )

        irregularity = (
            0.42
            + g.ramp(
                pigment_noise * 0.72 + barb_noise * 0.28,
                0.28, 0.69
            ) * 0.58
        )

        patch = (
            lateral_mask * distal_mask
            * (0.055 + patch_strength * 0.945)
            * irregularity
            * (1.0 - seam * 0.83)
        )

        pale_vane = (
            g.ramp(richness, 0.79, 0.98)
            * g.ramp(cluster, 0.29, 0.69)
            * (1.0 - g.ramp(dx, 0.40, 1.0))
            * (1.0 - g.ramp(tip_distance, 0.42, 1.02))
            * g.ramp(tip_distance, -0.09, 0.07)
        )

        return {
            "tone": tone_soft,
            "pigment": pigment_soft,
            "end": end,
            "dx": dx,
            "centre": centre,
            "margin": margin,
            "streak": streak,
            "shaft_distance": shaft_distance,
            "wear": wear,
            "patch": patch,
            "pale": pale_vane,
            "hue": hue,
            "richness": patch_strength,
        }

    front = vane(row, fy)
    rear = vane(row + 1.0, fy - 1.0)

    boundary = fy - front["end"]
    reveal = g.ramp(boundary, -0.094, 0.119)

    def visible(key):
        return g.blend(front[key], rear[key], reveal)

    tone = visible("tone")
    pigment = visible("pigment")
    dx = visible("dx")
    margin = visible("margin")
    centre = visible("centre")
    shaft_distance = visible("shaft_distance")
    wear = visible("wear")

    exposure = g.noise(x * 0.49, y * 0.42, seed + 22.0, 2.0)
    edge_break = g.noise(x * 1.24, y * 0.83, seed + 24.0, 1.6)
    longitudinal = g.noise(x * 1.73, y * 0.33, seed + 27.0, 1.5)
    separation = g.noise(x * 0.77, y * 0.61, seed + 28.0, 1.7)

    edge_visibility = (
        (0.23 + g.ramp(exposure, 0.31, 0.70) * 0.77)
        * (0.39 + g.ramp(edge_break, 0.29, 0.71) * 0.61)
        * (1.0 - g.ramp(front["dx"], 0.67, 1.0) * 0.84)
    )

    rim = (
        (1.0 - g.ramp(abs(boundary + 0.089), 0.018, 0.165))
        * edge_visibility
    )

    shadow = (
        g.ramp(boundary, -0.059, 0.065)
        * (1.0 - g.ramp(boundary, 0.065, 0.257))
        * edge_visibility
    )

    margin *= (
        (0.29 + g.ramp(edge_break, 0.27, 0.70) * 0.71)
        * (0.43 + g.ramp(exposure, 0.24, 0.69) * 0.57)
    )

    grain = g.noise(
        x * 2.32, y * 1.04 - dx * 0.71, seed + 31.0, 1.25
    )
    filament = g.noise(
        x * 3.05, y * 0.62 - dx * 0.35, seed + 32.0, 1.1
    )

    streak = (
        visible("streak")
        * g.ramp(pigment * 0.54 + longitudinal * 0.46, 0.36, 0.81)
        * (0.27 + g.ramp(separation, 0.29, 0.66) * 0.73)
    )

    shaft = (
        (1.0 - g.ramp(shaft_distance, 0.026, 0.17))
        * (0.25 + pigment * 0.75)
    )

    height = (
        0.405
        + tone * 0.045
        + (1.0 - dx * dx) * 0.047
        + rim * 0.17
        + margin * 0.145
        - shadow * 0.31
        + shaft * 0.032
        + grain * 0.067
        + filament * 0.042
    )

    return {
        "tone": tone,
        "pigment": pigment,
        "centre": centre,
        "margin": margin,
        "rim": rim,
        "shadow": shadow,
        "grain": grain,
        "filament": filament,
        "shaft": shaft,
        "streak": streak,
        "height": height,
        "broad": broad,
        "exposure": exposure,
        "longitudinal": longitudinal,
        "wear": wear,
        "dx": dx,
        "patch": visible("patch"),
        "pale": visible("pale"),
        "hue": visible("hue"),
        "richness": visible("richness"),
        "cluster": cluster,
        "breakup": pigment_noise,
    }


def mottled_colour(g, base, f, intensity=1.0, breast=False):
    gain = S["plumage"]["buff_gain"]

    if breast:
        low = "breast_tip"
        high = "breast_buff"
        light = "straw"
    else:
        low = "buff_dark"
        high = "pale_tan"
        light = "buff"

    hue = g.sat(
        f["hue"] * 0.59
        + f["pigment"] * 0.23
        + f["cluster"] * 0.31
        - 0.055
    )

    pigment_colour = g.mix(low, high, hue)
    pigment_colour = g.mix(
        pigment_colour, light,
        g.ramp(f["hue"], 0.60, 0.97)
        * (0.22 + f["richness"] * 0.45)
    )

    patch = g.sat(
        (
            f["patch"] * 0.78
            + f["pale"] * 0.38
            + f["rim"] * f["richness"] * 0.105
        )
        * gain * intensity
    )

    return g.mix(base, pigment_colour, patch)


def warm_contour_colour(g, f, scapular=False):
    dark = "scap_dark" if scapular else "deep"
    middle = "scap_warm" if scapular else "umber"

    tone = g.sat(
        f["tone"] * 0.48
        + f["broad"] * 0.36
        + f["grain"] * 0.13
        + f["longitudinal"] * 0.18
        - 0.074
    )

    base = g.mix(dark, middle, tone)

    dark_centre = (
        f["centre"]
        * (0.61 if scapular else 0.42)
        * (0.64 + (1.0 - f["pigment"]) * 0.36)
    )

    base = g.mix(base, "centre", dark_centre)

    margin_colour = g.mix(
        "scap_edge" if scapular else "buff_dark",
        "straw",
        g.ramp(f["pigment"], 0.43, 0.96) * 0.54
    )

    margin_strength = (
        f["margin"]
        * (0.23 if scapular else 0.14)
        * (0.20 + f["wear"] * 0.80)
        * (0.16 + f["richness"] * 0.84)
    )

    tip_strength = (
        f["rim"]
        * (0.15 if scapular else 0.10)
        * (0.24 + f["tone"] * 0.76)
        * (0.19 + f["richness"] * 0.81)
    )

    base = g.mix(base, margin_colour, margin_strength + tip_strength)

    streak_colour = g.mix("ginger", "buff", f["pigment"] * 0.63)

    base = g.mix(
        base, streak_colour,
        f["streak"] * (0.14 if scapular else 0.16)
    )

    base = g.mix(
        base, "warm",
        g.ramp(f["grain"], 0.47, 0.75) * 0.082
    )

    base = mottled_colour(
        g, base, f, 1.02 if scapular else 0.88
    )

    base = g.mix(
        base, "deep",
        f["shadow"] * (0.34 if scapular else 0.30)
    )

    return base


def short_feathers(g, x, y, seed):
    drift = g.noise(x * 0.24, y * 0.26, seed, 1.9)
    compression = g.noise(x * 0.33, y * 0.31, seed + 1.2, 1.6)

    u = x + g.centred(drift, 0.66)
    v = y + g.centred(compression, 0.76)

    row = g.floor(v)
    fy = g.fract(v)

    def layer(k, local_y):
        offset = g.random_cell(k, 1.0, seed + 2.3)
        s = u + k * 0.419 + offset * 0.80
        column = g.floor(s)
        lateral = g.fract(s) * 2.0 - 1.0

        tone, length, lean = g.random_triplet(
            column, k, seed + 4.5
        )
        pigment, width, curl = g.random_triplet(
            column, k, seed + 6.1
        )

        centre = lateral - g.centred(lean, 0.26) * (local_y + 0.2)
        distance = abs(centre)

        end = (
            0.40 + length * 0.25
            - g.sq(lateral) * (0.16 + curl * 0.12)
        )

        distal = end - local_y

        soft = 1.0 - g.ramp(abs(lateral), 0.67, 1.0)
        light = g.blend(0.48, tone, soft)

        taper = (
            g.ramp(distal, -0.025, 0.20)
            * (1.0 - g.ramp(distal, 0.72, 1.10))
        )

        streak = (
            (1.0 - g.ramp(
                distance, 0.045, 0.30 + width * 0.18
            ))
            * taper
            * (0.22 + pigment * 0.78)
        )

        central = (
            (1.0 - g.ramp(distance, 0.13, 0.75))
            * g.ramp(distal, 0.02, 0.19)
            * soft
        )

        fleck = (
            (1.0 - g.ramp(
                abs(centre - g.centred(curl, 0.48)),
                0.08, 0.40 + width * 0.47
            ))
            * g.ramp(distal, -0.075, 0.08)
            * (1.0 - g.ramp(
                distal, 0.13 + length * 0.18, 0.37 + length * 0.29
            ))
            * g.ramp(pigment, 0.21, 0.91)
            * soft
        )

        return {
            "tone": light,
            "pigment": pigment,
            "streak": streak,
            "end": end,
            "centre": central,
            "soft": soft,
            "fleck": fleck,
        }

    a = layer(row, fy)
    b = layer(row + 1.0, fy - 1.0)

    gap = fy - a["end"]
    reveal = g.ramp(gap, -0.12, 0.13)

    def visible(name):
        return g.blend(a[name], b[name], reveal)

    grain = g.noise(u * 1.32, v * 0.74, seed + 8.3, 1.3)
    strands = g.noise(u * 2.05, v * 0.57, seed + 9.6, 1.2)

    visibility = (
        (0.27 + a["soft"] * 0.73)
        * (0.43 + g.ramp(grain, 0.32, 0.68) * 0.57)
    )

    tip = (
        (1.0 - g.ramp(abs(gap + 0.095), 0.012, 0.195))
        * visibility
    )

    shadow = (
        g.ramp(gap, -0.055, 0.075)
        * (1.0 - g.ramp(gap, 0.075, 0.265))
        * visibility
    )

    return {
        "tone": visible("tone"),
        "pigment": visible("pigment"),
        "streak": visible("streak"),
        "centre": visible("centre"),
        "fleck": visible("fleck"),
        "tip": tip,
        "shadow": shadow,
        "grain": grain,
        "strands": strands,
        "height": (
            0.435 + visible("tone") * 0.045
            + grain * 0.060 + strands * 0.048
            + tip * 0.092 - shadow * 0.108
        ),
    }


def long_feathers(g, across, along, seed, under=0.0):
    bend = g.noise(across * 0.42, along * 1.50, seed, 1.5)
    f = across + g.centred(bend, 0.085)
    ident = g.floor(f)
    u = g.fract(f)

    tone, slope, wear = g.random_triplet(ident, 1.0, seed + 4.0)

    shaft_pos = 0.423 + tone * 0.105 + g.centred(slope, 0.041)
    shaft_distance = abs(u - shaft_pos)
    edge = g.minimum(u, 1.0 - u)

    overlap = (
        (1.0 - g.ramp(edge, 0.015, 0.147))
        * (0.60 + 0.40 * (1.0 - g.ramp(u, 0.24, 0.74)))
    )

    shaft = 1.0 - g.ramp(shaft_distance, 0.017, 0.079)
    broad_shaft = 1.0 - g.ramp(shaft_distance, 0.022, 0.119)

    barb = g.noise(
        f * 3.75,
        along * 8.7 - shaft_distance * 2.27,
        seed + 11.0, 1.2
    )

    filaments = g.noise(
        f * 5.2,
        along * 5.1 - shaft_distance * 1.55,
        seed + 13.0, 1.1
    )

    vane_light = g.ramp(u, 0.035, 0.97)

    light = g.sat(
        tone * 0.43 + vane_light * 0.28
        + barb * 0.28 + filaments * 0.10
    )

    base = g.mix("flight_dark", "flight", light)
    base = g.mix(base, "underwing", under * 0.50)
    base = g.mix(base, "shaft", shaft * 0.31)
    base = g.mix(base, "flight_dark", overlap * 0.58)

    base = g.mix(
        base, "flight_edge",
        g.ramp(u, 0.79, 0.986) * (0.095 + wear * 0.096)
    )

    height = (
        0.285 + (1.0 - overlap) * 0.22
        + shaft * 0.20 + broad_shaft * 0.046
        + barb * 0.105 + filaments * 0.052
        + vane_light * 0.081
    )

    return {
        "base": base,
        "height": height,
        "barb": barb,
        "filaments": filaments,
        "shaft": shaft,
        "broad_shaft": broad_shaft,
        "shadow": overlap,
        "tone": tone,
        "wear": wear,
        "ident": ident,
        "u": u,
        "f": f,
        "edge": edge,
        "shaft_distance": shaft_distance,
    }


# ----------------------------------------------------------------------
# Head, neck, breast and mantle
# ----------------------------------------------------------------------

def feather_material():
    g = Shader("Skua_Head_Down_Breast_and_Mantle")
    p = S["plumage"]

    length, angle, dorsal = g.attr("plume")
    facial_y, facial_z, lateral_x = g.attr("anatomy")
    _, _, lip_shadow = g.attr("fold")
    surface_arc, _, _ = g.attr("fine")

    head = 1.0 - g.ramp(length, 37.0, p["head_end"])
    n0, n1, n2 = p["nape"]

    nape = (
        g.ramp(length, n0, n1)
        * (1.0 - g.ramp(length, n1, n2))
    )

    upper = g.ramp(dorsal, -0.36, 0.49)
    belly = 1.0 - g.ramp(dorsal, -0.60, 0.095)

    breast = (
        g.band(length, 72.0, 237.0, 53.0)
        * (1.0 - g.ramp(dorsal, -0.20, 0.52))
    )

    along = length / (p["head_pitch"] + length * p["pitch_growth"])
    girdle = angle - 0.5
    widening = g.ramp(length, 123.0, 385.0)

    across = girdle * (
        p["circumference_count"] - widening * 3.15
    )

    drift = g.noise(across * 0.21, along * 0.16, 5.8, 2.0)

    flow = (
        across + g.centred(drift, 0.67)
        + g.centred(dorsal, 0.56) * g.ramp(length, 48.0, 173.0)
    )

    silk = g.noise(flow * 2.62, along * 0.67, 8.2, 1.5)
    down = g.noise(flow * 1.58, along * 1.27, 9.1, 1.8)

    fine_down = g.noise(
        lateral_x * 0.192, facial_y * 0.083,
        facial_z * 0.19, 1.4
    )

    patches = g.noise(flow * 0.236, along * 0.27, 11.3, 2.3)
    f = contour_feathers(g, flow, along, 17.5)

    mantle = (
        g.ramp(length, 70.0, 133.0)
        * g.ramp(dorsal, -0.22, 0.43)
        * (1.0 - g.ramp(length, 393.0, 481.0))
    )

    scapular = (
        g.band(length, 126.0, 346.0, 52.0)
        * g.band(dorsal, 0.22, 0.97, 0.24)
    )

    base = g.mix(
        "deep", "umber",
        g.sat(patches * 0.71 + down * 0.38)
    )

    breast_base = g.mix(
        "belly_dark", "belly",
        g.sat(
            patches * 0.46 + fine_down * 0.23
            + f["tone"] * 0.29 + 0.086
        )
    )

    breast_base = g.mix(
        breast_base, "belly_light",
        g.ramp(silk, 0.42, 0.745) * 0.13
    )

    soft_tip = (
        f["rim"] * 0.55 + f["margin"] * 0.24
    ) * (0.29 + f["pigment"] * 0.71)

    breast_base = g.mix(
        breast_base, "breast_tip",
        soft_tip * (0.16 + breast * 0.22)
    )

    breast_base = g.mix(
        breast_base, "belly_dark",
        f["shadow"] * 0.14 + f["centre"] * 0.076
    )

    breast_base = mottled_colour(
        g, breast_base, f,
        0.12 + breast * 0.62,
        breast=True
    )

    base = g.mix(base, breast_base, belly * 0.98)
    base = g.mix(base, breast_base, breast * 0.48)

    mantle_colour = warm_contour_colour(g, f, False)
    scapular_colour = warm_contour_colour(g, f, True)

    base = g.mix(base, mantle_colour, mantle * 0.97)
    base = g.mix(base, scapular_colour, scapular * 0.91)

    # Preserve the fine feather pitch over the curved skull.
    head_x = (
        girdle * p["head_feather_count"]
        + g.centred(drift, 0.32)
    )

    head_y = surface_arc / p["head_feather_pitch"]
    hf = short_feathers(g, head_x, head_y, 141.5)

    head_tone = g.sat(
        hf["tone"] * 0.39 + hf["grain"] * 0.24
        + hf["strands"] * 0.19 + patches * 0.25
    )

    face = g.mix("face_dark", "cheek", head_tone * 0.72)
    face = g.mix(face, "face", 0.24)

    face = g.mix(
        face, "cheek_buff",
        hf["tip"] * 0.091 + hf["streak"] * 0.084
    )

    face = g.mix(
        face, "face_dark",
        hf["shadow"] * 0.26 + hf["centre"] * 0.105
    )

    base = g.mix(base, face, head * 0.94)

    cap_variation = (
        g.centred(hf["tone"], 0.13)
        + g.centred(hf["grain"], 0.080)
        + hf["tip"] * 0.045
        - hf["shadow"] * 0.040
    )

    cap_end = (
        length
        + g.centred(hf["pigment"], 9.4)
        + g.centred(patches, 15.0)
    )

    cap = (
        (1.0 - g.ramp(cap_end, *p["cap"]))
        * g.ramp(dorsal + cap_variation, 0.245, 0.525)
    )

    cap_colour = g.mix(
        "cap", "cap_warm",
        hf["tone"] * 0.56 + hf["strands"] * 0.34
    )

    cap_colour = g.mix(
        cap_colour, "brown",
        hf["tip"] * 0.135 + hf["streak"] * 0.12
    )

    cap_colour = g.mix(
        cap_colour, "deep", hf["shadow"] * 0.19
    )

    base = g.mix(base, cap_colour, cap * 0.96)

    eye = S["eye"]

    eye_y = (facial_y - eye["y"]) / 17.2
    eye_z = (facial_z - eye["z"]) / 13.4

    cheek = (
        (1.0 - g.ramp(
            g.sq(eye_y * 0.79) + g.sq(eye_z + 0.31),
            0.12, 2.17
        ))
        * (1.0 - g.ramp(dorsal, 0.32, 0.83))
    )

    cheek_strands = (
        hf["streak"] * 0.82 + hf["tip"] * 0.16
    ) * (0.35 + hf["pigment"] * 0.65)

    base = g.mix(base, "cheek", cheek * 0.25)

    base = g.mix(
        base, "cheek_buff",
        cheek_strands * cheek * 0.41
    )

    # A diffuse dark feather tract around the eye follows the lores.
    # There is no circular pigment border.
    orbital_y = (
        facial_y - eye["y"] + 1.65
        + g.centred(hf["grain"], 1.38)
    ) / 12.8

    orbital_z = (
        facial_z - eye["z"] - 0.73
        - orbital_y * 1.55
        + g.centred(hf["tone"], 1.30)
    ) / 8.35

    orbital = (
        (1.0 - g.ramp(
            g.sq(orbital_y) + g.sq(orbital_z),
            0.075, 1.63
        ))
        * head
        * g.ramp(abs(lateral_x), 13.0, 24.0)
    )

    orbital_colour = g.mix(
        "eye_surround", "face_dark",
        hf["tone"] * 0.43 + hf["strands"] * 0.24
    )

    base = g.mix(base, orbital_colour, orbital * 0.87)

    streak_x = (
        girdle * p["neck_streak_count"]
        + g.centred(drift, 0.44)
        + g.centred(dorsal, 0.38)
    )

    streak_y = surface_arc / p["neck_streak_pitch"]
    nf = short_feathers(g, streak_x, streak_y, 151.0)

    gold_group = g.noise(
        streak_x * 0.32, streak_y * 0.54, 158.4, 1.65
    )

    individual_gold = (
        (nf["streak"] * 0.68 + nf["fleck"] * 0.67)
        * (0.20 + g.ramp(nf["pigment"], 0.14, 0.81) * 0.80)
        * (0.28 + g.ramp(gold_group, 0.30, 0.66) * 0.72)
    )

    neck_mask = (
        g.ramp(length, 25.0, 59.0)
        * (1.0 - g.ramp(length, 118.0, 213.0))
        * (1.0 - cap * 0.69)
        * (1.0 - orbital * 0.91)
    )

    gold = g.mix(
        "ginger", "straw",
        g.sat(nape * 0.52 + nf["tone"] * 0.46)
    )

    gold = g.mix(
        gold, "buff",
        nape * g.ramp(nf["pigment"], 0.48, 0.92) * 0.38
    )

    base = g.mix(
        base, gold,
        individual_gold * neck_mask
        * (0.36 + upper * 0.34 + nape * 0.24)
    )

    neck_mottle = (
        neck_mask * (0.19 + upper * 0.41)
        * (1.0 - mantle * 0.76)
    )

    base = mottled_colour(g, base, f, neck_mottle)

    breast_streak = (
        nf["streak"] * 0.37
        + nf["fleck"] * 0.87
        + nf["tip"] * 0.07
    ) * (0.28 + nf["pigment"] * 0.72)

    ventral_fade = 1.0 - g.ramp(length, 147.0, 330.0)

    base = g.mix(
        base, "breast_buff",
        breast_streak * ventral_fade
        * (0.035 + breast * 0.43)
        * (1.0 - head)
    )

    base = g.mix(
        base, "warm",
        g.ramp(silk, 0.43, 0.76) * 0.057
    )

    base = g.mix(
        base, "belly_light",
        g.ramp(fine_down, 0.49, 0.77) * 0.045
    )

    ventral = 1.0 - g.ramp(dorsal, -0.998, -0.915)

    belly_silk = g.noise(
        lateral_x * 0.16, length * 0.061, 49.0, 1.6
    )

    ventral_colour = g.mix(
        "belly_dark", "belly",
        0.27 + fine_down * 0.39 + belly_silk * 0.30
    )

    ventral_colour = g.mix(
        ventral_colour, "breast_tip",
        g.ramp(belly_silk, 0.47, 0.73)
        * (0.065 + breast * 0.095)
    )

    ventral_colour = g.mix(
        ventral_colour, "breast_buff",
        nf["fleck"] * breast * 0.26
    )

    base = g.mix(
        base, ventral_colour,
        ventral * (1.0 - head) * 0.78
    )

    base = g.mix(base, "deep", lip_shadow * 0.40)

    # Six millimetres of soft feather fold behind the bill.
    # A continuous anatomical coordinate prevents broken cheek marks.
    fold_length, fold_front_z, fold_back_z = S["gape"]

    mouth_distance = facial_y - S["bill_base_y"]
    mouth_t = g.sat(mouth_distance / fold_length)

    mouth_z = (
        g.blend(fold_front_z, fold_back_z, mouth_t)
        - mouth_t * (1.0 - mouth_t) * 0.42
    )

    fold_width = g.blend(1.02, 0.66, mouth_t)

    facial_gape = (
        (1.0 - g.ramp(
            abs(facial_z - mouth_z),
            fold_width * 0.12, fold_width
        ))
        * (1.0 - g.ramp(
            mouth_distance, fold_length * 0.41, fold_length
        ))
        * g.ramp(abs(lateral_x), 3.3, 5.4)
        * (1.0 - g.ramp(length, 12.0, 22.0))
    )

    base = g.mix(base, "gape_fold", facial_gape * 0.78)

    fine_height = (
        0.43 + silk * 0.044
        + down * 0.029 + fine_down * 0.036
    )

    ventral_height = (
        fine_height + f["rim"] * 0.049
        + f["margin"] * 0.033 - f["shadow"] * 0.061
        + nf["tip"] * 0.023 - nf["shadow"] * 0.027
    )

    height = g.blend(fine_height, ventral_height, belly)

    height = g.blend(
        height, f["height"],
        g.sat(mantle * 0.79 + scapular * 0.21)
    )

    height = g.blend(
        height, 0.46 + fine_down * 0.04,
        ventral * (1.0 - head)
    )

    head_relief = 1.0 - g.ramp(length, 51.0, 94.0)

    height = g.blend(
        height, hf["height"], head_relief * 0.91
    )

    height += (
        nf["tip"] * 0.033 - nf["shadow"] * 0.036
    ) * neck_mask

    rough = 0.741 + (
        silk * 0.34 + patches * 0.36 + down * 0.30
    ) * 0.134

    rough = g.blend(
        rough, 0.755 + hf["grain"] * 0.115,
        head_relief
    )

    return g.finish(
        base, rough, height, p["body_bump"], 0.39
    )


# ----------------------------------------------------------------------
# Folded feather tracts
# ----------------------------------------------------------------------

def folded_wing_material():
    g = Shader("Skua_Folded_Feather_Tracts")

    t, v, tucked = g.attr("plume")
    side, lip, _ = g.attr("fold")
    p = S["plumage"]

    curve = g.sq(1.0 - t)

    primary_flow = (
        v * 6.65 + (1.0 - t) * 0.82
        + curve * 0.46 + side * 0.019
    )

    primary = long_feathers(g, primary_flow, t, 52.0, tucked)

    small_x = (
        v * 11.6 + (1.0 - t) * 1.66
        + side * 4.17
    )

    small_y = t * 19.1 + v * 0.75 - t * t * 2.35

    small_f = contour_feathers(g, small_x, small_y, 56.5)
    small = warm_contour_colour(g, small_f, True)

    large_x = (
        v * 7.55 + (1.0 - t) * 1.23
        + side * 3.51
    )

    large_y = t * 12.0 + v * 0.87 - t * t * 1.15

    large_f = contour_feathers(g, large_x, large_y, 64.5)
    large = warm_contour_colour(g, large_f, False)

    large = g.mix(
        large, "centre",
        large_f["centre"] * 0.21
        * (1.0 - large_f["patch"] * 0.72)
    )

    large = g.mix(
        large, "scap_edge",
        (
            large_f["margin"] * 0.092
            + large_f["rim"] * 0.070
        ) * large_f["richness"]
    )

    tertial_flow = (
        v * 5.85 + (1.0 - t) * 0.73 + side * 2.17
    )

    tertial = long_feathers(g, tertial_flow, t, 71.5, tucked)

    tertial_colour = g.mix(
        "scap_dark", "umber",
        tertial["tone"] * 0.34 + tertial["barb"] * 0.39
    )

    tertial_colour = g.mix(
        tertial_colour, "centre",
        (1.0 - g.ramp(
            tertial["shaft_distance"], 0.05, 0.31
        )) * 0.36
    )

    tertial_margin = (
        (1.0 - g.ramp(tertial["edge"], 0.028, 0.158))
        * (0.39 + tertial["wear"] * 0.61)
    )

    tertial_colour = g.mix(
        tertial_colour, "buff_dark", tertial_margin * 0.32
    )

    tertial_colour = g.mix(
        tertial_colour, "flight_dark",
        tertial["shadow"] * 0.53
    )

    tertial_colour = g.mix(
        tertial_colour, "shaft", tertial["shaft"] * 0.20
    )

    group_noise = g.noise(
        primary_flow * 0.71, t * 3.8, 76.5, 1.8
    )

    fine_noise = g.noise(
        primary_flow * 1.97, t * 7.8, 77.5, 1.3
    )

    def rounded_end(across, seed, amplitude):
        column = g.floor(across)
        pos = g.fract(across) * 2.0 - 1.0

        length, curve_amount, lean = g.random_triplet(
            column, 0.0, seed
        )

        return (
            g.centred(length, amplitude * 1.23)
            - pos * pos * amplitude * (0.53 + curve_amount * 0.47)
            + pos * g.centred(lean, amplitude * 0.33)
        )

    small_end = (
        0.548 - v * 0.213 - v * v * 0.066
        + rounded_end(small_x, 78.1, 0.033)
        + g.centred(group_noise, 0.069)
        + g.centred(fine_noise, 0.021)
    )

    large_end = (
        0.745 - v * 0.177 - v * v * 0.061
        + rounded_end(large_x, 79.2, 0.046)
        + g.centred(group_noise, 0.073)
        + g.centred(fine_noise, 0.027)
    )

    tertial_end = (
        0.888 - v * 0.238
        + rounded_end(tertial_flow, 80.4, 0.049)
        + g.centred(group_noise, 0.052)
    )

    small_distance = t - small_end
    large_distance = t - large_end
    tertial_distance = t - tertial_end

    small_mask = 1.0 - g.ramp(small_distance, -0.034, 0.042)
    large_mask = 1.0 - g.ramp(large_distance, -0.035, 0.045)

    tertial_mask = (
        (1.0 - g.ramp(tertial_distance, -0.034, 0.045))
        * (1.0 - g.ramp(
            v + g.centred(group_noise, 0.062), 0.47, 0.72
        ))
    )

    def overlap_shadow(distance, width):
        return (
            g.ramp(distance, -width * 0.48, width * 0.26)
            * (1.0 - g.ramp(
                distance, width * 0.26, width * 1.53
            ))
            * (0.56 + group_noise * 0.44)
        )

    small_shadow = overlap_shadow(small_distance, 0.027)
    large_shadow = overlap_shadow(large_distance, 0.032)
    tertial_shadow = overlap_shadow(tertial_distance, 0.032)

    base = primary["base"]
    height = primary["height"]

    exposed = g.ramp(t, 0.61, 0.91)

    quill_margin = (
        g.ramp(primary["u"], 0.76, 0.98)
        * (0.33 + primary["wear"] * 0.67)
    )

    base = g.mix(
        base, "flight_edge", quill_margin * exposed * 0.17
    )

    base = g.mix(
        base, "flight_dark",
        primary["shadow"] * exposed * 0.25
    )

    base = g.mix(
        base, "flight_dark",
        tertial_shadow * 0.28 * (1.0 - g.ramp(v, 0.48, 0.70))
    )

    base = g.mix(base, tertial_colour, tertial_mask)
    height = g.blend(height, tertial["height"], tertial_mask)
    height -= tertial_shadow * tertial_mask * 0.11

    base = g.mix(base, "deep", large_shadow * 0.38)
    base = g.mix(base, large, large_mask)
    height = g.blend(height, large_f["height"], large_mask)
    height -= large_shadow * 0.15

    base = g.mix(base, "deep", small_shadow * 0.36)
    base = g.mix(base, small, small_mask)
    height = g.blend(height, small_f["height"], small_mask)
    height -= small_shadow * 0.13

    a, b, c, d = p["fold_flash"]

    flash_t = (
        t + g.centred(primary["barb"], 0.023)
        + g.centred(primary["tone"], 0.049)
    )

    flash_v = (
        v + g.centred(group_noise, 0.057)
        + g.centred(fine_noise, 0.029)
    )

    broken = g.ramp(primary["wear"], 0.12, 0.74) * 0.68 + 0.32

    flash = (
        g.band(flash_t, a, b, 0.025)
        * g.band(flash_v, c, d, 0.040)
        * (1.0 - large_mask)
        * (1.0 - tertial_mask)
        * (1.0 - primary["shadow"] * 0.71)
        * (1.0 - primary["shaft"] * 0.70)
        * broken
    )

    ivory = g.mix("white_shade", "white_warm", primary["barb"])

    base = g.mix(base, ivory, flash * 0.64)
    base = g.mix(base, "deep", lip * 0.36)
    base = g.mix(base, "underwing", tucked * 0.72)

    height = g.blend(height, 0.47, flash * 0.36)
    height = g.blend(height, 0.46, tucked * 0.65)

    grain = g.blend(
        primary["barb"], large_f["grain"], large_mask
    )

    grain = g.blend(grain, small_f["grain"], small_mask)

    return g.finish(
        base, 0.738 + grain * 0.131,
        height, p["fold_bump"], 0.42
    )


# ----------------------------------------------------------------------
# Spread wing feather tracts and individual pale primary bases
# ----------------------------------------------------------------------

def wing_material():
    g = Shader("Skua_Spread_Coverts_and_Primaries")

    span, chord, under = g.attr("plume")
    side, root_weight, _ = g.attr("fold")

    p = S["plumage"]

    local_span = span + side * 0.015
    flight = long_feathers(g, local_span, chord, 86.0, under)

    hand = g.ramp(span, -1.7, 3.4)
    outer = g.ramp(span, 6.8, 10.6)

    drift = g.noise(span * 0.32, chord * 1.83, 89.2, 1.7)

    ax = (
        span * 1.46 + chord * 0.66 + side * 6.5
        + g.centred(drift, 0.55)
    )

    ay = (
        chord * p["wing_covert_pitch"]
        + chord * chord * 0.41
        + g.centred(drift, 0.32)
    )

    f = contour_feathers(g, ax, ay, 92.0)
    cover = warm_contour_colour(g, f, False)

    small = g.noise(ax * 1.62, ay * 1.47, 95.0, 1.5)

    lesser = g.mix(
        "brown", "umber",
        g.sat(f["broad"] * 0.56 + small * 0.49)
    )

    lesser = g.mix(
        lesser, "ginger",
        f["streak"] * 0.14 + f["rim"] * 0.065
    )

    lesser = mottled_colour(
        g, lesser, f, 0.84
    )

    small_mask = 1.0 - g.ramp(chord, 0.045, 0.255)

    cover = g.mix(cover, lesser, small_mask * 0.58)

    greater_mask = (
        g.ramp(chord, 0.25, 0.49)
        * (1.0 - hand * 0.67)
    )

    greater = g.mix(
        "brown", "umber",
        f["tone"] * 0.40 + f["longitudinal"] * 0.42
    )

    greater = g.mix(
        greater, "buff_dark",
        f["streak"] * 0.16
        + f["margin"] * f["richness"] * 0.12
    )

    greater = g.mix(
        greater, "centre", f["centre"] * 0.24
    )

    greater = mottled_colour(g, greater, f, 0.99)
    cover = g.mix(cover, greater, greater_mask * 0.45)

    # Thicker dark centres and irregular buff distal fields are strongest
    # on the inner wing and fade into the primary coverts.
    inner_cover = warm_contour_colour(g, f, True)

    cover = g.mix(
        cover, inner_cover,
        (1.0 - hand) * 0.46
    )

    under_cover = g.mix(
        "underwing", "under_light",
        f["tone"] * 0.34 + f["broad"] * 0.51
    )

    under_cover = g.mix(
        under_cover, "deep", f["shadow"] * 0.25
    )

    under_cover = g.mix(
        under_cover, "flight_edge",
        f["rim"] * 0.084 + f["margin"] * 0.080
    )

    cover = g.mix(cover, under_cover, under * 0.95)

    edge_noise = g.noise(
        span * 0.73, chord * 1.60, 96.5, 1.7
    )

    edge_fine = g.noise(
        ax * 1.28, chord * 6.0, 97.4, 1.25
    )

    curved_edge = g.sq(g.fract(ax) * 2.0 - 1.0) * 0.038

    border = (
        g.blend(0.581, 0.337, hand)
        + g.centred(edge_noise, 0.108)
        + g.centred(edge_fine, 0.036)
        - curved_edge
        - outer * 0.131
        + under * 0.026
    )

    reveal = g.ramp(chord - border, -0.034, 0.041)
    base = g.mix(cover, flight["base"], reveal)

    overlap = 1.0 - g.ramp(
        abs(chord - border - 0.014), 0.006, 0.046
    )

    base = g.mix(base, "flight_dark", overlap * 0.28)

    leading = 1.0 - g.ramp(chord, 0.0, 0.10)
    base = g.mix(base, "deep", leading * 0.15)

    start, end = p["flash_span"]
    primary = flight["ident"]
    vane = flight["u"]
    lateral = vane * 2.0 - 1.0
    vane_edge = lateral * lateral

    primary_tone, primary_length, asymmetry = g.random_triplet(
        primary, 2.0, 101.2
    )

    base_length = g.random_cell(primary, 8.0, 106.4)

    pigment = g.noise(
        flight["f"] * 1.14, chord * 2.74, 107.0, 1.7
    )

    fringe = g.noise(
        flight["f"] * 5.15,
        chord * 3.05 - vane_edge * 1.08,
        109.0, 1.3
    )

    barb_flow = g.noise(
        flight["f"] * 3.14,
        chord * 3.37 - abs(lateral) * 1.08,
        111.0, 1.5
    )

    span_mask = g.band(
        span + g.centred(pigment, 0.22)
        + g.centred(barb_flow, 0.13),
        start, end, 0.34
    )

    inner_taper = (1.0 - g.ramp(span, 0.8, 2.55)) * 0.151
    outer_taper = g.ramp(span, 5.68, 8.24) * 0.244
    taper = inner_taper + outer_taper

    uneven_vane = (
        lateral * g.centred(asymmetry, 0.087)
        + vane_edge * (0.035 + 0.038 * primary_tone)
    )

    flash_start = (
        p["flash_start"] + taper * 0.40
        + g.centred(base_length, 0.124)
        + g.centred(barb_flow, 0.057)
        + uneven_vane * 0.43
    )

    flash_end = (
        p["flash_end"] - taper
        + g.centred(primary_length, 0.175)
        + g.centred(pigment, 0.056)
        + g.centred(fringe, 0.081)
        - uneven_vane
    )

    first_distance = chord - flash_start
    last_distance = flash_end - chord
    inside = g.minimum(first_distance, last_distance)

    flash = (
        span_mask
        * g.ramp(inside, -0.037, 0.049)
        * g.ramp(chord - border, -0.052, 0.034)
    )

    feather_fringe = (
        (1.0 - g.ramp(abs(inside), 0.010, 0.094))
        * (1.0 - fringe) * 0.49
    )

    flash *= 1.0 - feather_fringe

    quill_break = (
        flight["shaft"] * 0.69
        + flight["broad_shaft"] * 0.11
    )

    flash *= (
        (1.0 - g.sat(quill_break))
        * (1.0 - flight["shadow"] * 0.54)
    )

    ivory = g.mix(
        "white_warm", "white", 0.19 + flight["barb"] * 0.53
    )

    ivory = g.mix(
        ivory, "cream", 0.15 + primary_tone * 0.30
    )

    ivory = g.mix(
        ivory, "white_shade", flight["shadow"] * 0.42
    )

    ivory = g.mix(
        ivory, "cream_root",
        (1.0 - g.ramp(first_distance, 0.0, 0.124)) * 0.40
    )

    ivory = g.mix(
        ivory, "white_warm", flight["filaments"] * 0.28
    )

    base = g.mix(base, ivory, flash)

    # The feathered root carries the same brown and buff pigmentation
    # as the adjacent scapulars, with finer coverts at the leading edge.
    root_f = short_feathers(
        g,
        span * 2.45 + chord * 1.28 + side * 4.4,
        chord * 13.8 + span * 0.16,
        168.0
    )

    root_colour = g.mix(
        "brown", "umber",
        0.12 + f["tone"] * 0.37 + f["broad"] * 0.27
    )

    root_colour = g.mix(
        root_colour, "centre",
        root_f["centre"] * 0.18 + root_f["shadow"] * 0.20
    )

    root_colour = mottled_colour(g, root_colour, f, 0.93)

    root_buff = g.mix(
        "buff_dark", "pale_tan",
        root_f["pigment"] * 0.71
    )

    root_colour = g.mix(
        root_colour, root_buff,
        root_f["fleck"] * 0.38
        + root_f["tip"] * root_f["pigment"] * 0.10
    )

    root_colour = g.mix(
        root_colour, "belly_dark", under * 0.60
    )

    base = g.mix(base, root_colour, root_weight * 0.88)

    height = (
        g.blend(f["height"], flight["height"], reveal)
        - overlap * 0.125
    )

    height = g.blend(height, 0.47, flash * 0.34)

    height = g.blend(
        height, root_f["height"], root_weight * 0.67
    )

    rough = 0.724 + g.blend(
        f["grain"], flight["barb"], reveal
    ) * 0.145

    return g.finish(
        base, rough, height, p["wing_bump"], 0.40
    )


def tail_material():
    g = Shader("Skua_Overlapping_Rectrices")
    across, along, under = g.attr("plume")

    flight = long_feathers(g, across, along, 117.0, under)

    rump = g.noise(across * 0.79, along * 3.1, 120.0, 1.9)
    warm = g.mix("brown", "umber", rump)

    end_shape = g.sq(flight["u"] * 2.0 - 1.0)

    root_end = (
        0.38 + g.centred(flight["tone"], 0.14)
        - end_shape * 0.073
        + g.centred(rump, 0.090)
    )

    root = 1.0 - g.ramp(along - root_end, -0.075, 0.093)

    base = g.mix(flight["base"], warm, root * 0.76)

    base = g.mix(
        base, "flight_edge",
        g.ramp(along, 0.84, 1.0) * 0.14
    )

    base = g.mix(
        base, "flight_dark",
        flight["shadow"] * (1.0 - root) * 0.28
    )

    height = flight["height"] + root * 0.064

    return g.finish(
        base, 0.743 + flight["barb"] * 0.124,
        height, S["plumage"]["tail_bump"], 0.39
    )


# ----------------------------------------------------------------------
# Compact horn bill, nasal plate and rounded nail
# ----------------------------------------------------------------------

def bill_material():
    g = Shader("Skua_Dull_Horn_Cere_and_Hooked_Nail")

    d, z, flank = g.attr("plume")
    upper, seam_distance, crown = g.attr("fold")

    grain = g.noise(d * 0.135, z * 0.225, 125.0, 1.65)
    fine = g.noise(d * 0.29, z * 0.41, 127.0, 1.25)

    horn = g.mix(
        "bill_dark", "bill", 0.57 + grain * 0.42
    )

    root_horn = g.mix(
        "bill_base", "bill_base_hi", 0.12 + grain * 0.55
    )

    # The plate has a curved, softly stepped distal boundary.
    plate_position = (
        d + (z - 45.0) * 0.19
        + g.sq(1.0 - flank) * 0.73
        + g.centred(grain, 0.78)
    )

    plate_centre = S["bill_plate"]
    transition = S["bill_plate_softness"]

    plate = 1.0 - g.ramp(
        plate_position,
        plate_centre - transition,
        plate_centre + transition
    )

    plate_weight = plate * (0.44 + upper * 0.56)

    base = g.mix(horn, root_horn, plate_weight * 0.93)

    nail = (
        g.ramp(plate_position, 18.3, 24.6)
        * upper
    )

    base = g.mix(base, "bill_nail", nail * 0.84)

    # Worn keratin highlights are broad and subdued.
    crest = (
        g.ramp(crown, 0.59, 0.98)
        * upper
        * (1.0 - g.ramp(d, 28.4, 35.8))
    )

    worn = (
        g.ramp(fine * 0.58 + grain * 0.42, 0.41, 0.76)
        * (0.29 + crest * 0.71)
    )

    base = g.mix(
        base, "bill_edge",
        crest * 0.11 + worn * 0.21
    )

    lower_light = (
        (1.0 - upper)
        * (1.0 - g.ramp(crown, 0.16, 0.60))
    )

    base = g.mix(
        base, "bill_base", lower_light * 0.18
    )

    # Gape pigment follows the separate mandibles.
    gape = (
        (1.0 - g.ramp(abs(seam_distance), 0.17, 0.91))
        * g.ramp(flank, 0.32, 0.73)
        * (1.0 - g.ramp(d, 29.4, 32.5))
    )

    hook_join = (
        (1.0 - g.ramp(abs(seam_distance), 0.06, 0.68))
        * upper
        * g.band(d, 28.0, 33.2, 1.0)
        * g.ramp(flank, 0.27, 0.72)
    )

    base = g.mix(
        base, "gape",
        g.sat(gape * 0.96 + hook_join * 0.63)
    )

    nx, nz, nw, nh = S["nostril"]

    slit_distance = (
        g.sq((d - nx) / nw)
        + g.sq((z - nz + (d - nx) * 0.108) / nh)
    )

    nostril = (
        (1.0 - g.ramp(slit_distance, 0.13, 1.42))
        * g.ramp(flank, 0.36, 0.77)
        * upper
    )

    base = g.mix(base, "bill_dark", nostril * 0.96)

    plate_seam = (
        (1.0 - g.ramp(
            abs(plate_position - plate_centre),
            0.18, 1.12
        ))
        * upper
        * g.ramp(z, 43.8, 47.0)
        * g.ramp(flank, 0.20, 0.79)
    )

    base = g.mix(base, "bill_dark", plate_seam * 0.18)

    root_noise = g.noise(
        d * 0.35, z * 0.49, 129.0, 1.4
    )

    feather_extension = (
        -0.20
        + g.sq(1.0 - flank) * 0.50
        + g.ramp(abs(z - 44.2), 3.0, 9.0) * 0.32
        + g.centred(root_noise, 1.05)
    )

    feather_mask = 1.0 - g.ramp(
        d - feather_extension, -0.78, 0.93
    )

    root_colour = g.mix(
        "face_dark", "face", 0.31 + root_noise * 0.62
    )

    root_colour = g.mix(
        root_colour, "cheek_buff",
        g.ramp(root_noise, 0.47, 0.76) * 0.095
    )

    base = g.mix(base, root_colour, feather_mask)

    rough = (
        0.484 + fine * 0.103
        + plate * 0.040
        - nail * 0.026
        - worn * 0.055
    )

    rough = g.blend(rough, 0.796, feather_mask)

    height = (
        0.48 + grain * 0.045 + fine * 0.029
        - nostril * 0.27
        + plate * upper * 0.082
        - plate_seam * 0.033
        + feather_mask * root_noise * 0.095
    )

    return g.finish(base, rough, height, 0.000115, 0.30)


def eye_material():
    g = Shader("Skua_Wet_Dark_Brown_Cornea")

    radial, x, y = g.attr("plume")

    radius_squared = x * x + y * y
    variation = g.noise(x * 2.4, y * 2.4, 133.0, 1.0)

    iris = g.mix(
        "iris_dark", "iris", 0.20 + variation * 0.54
    )

    pupil_transition = g.ramp(radius_squared, 0.155, 0.51)

    iris_visibility = (
        pupil_transition
        * (0.32 + (1.0 - g.ramp(y, -0.70, 0.76)) * 0.37)
    )

    base = g.mix("eye", iris, iris_visibility)

    lid = g.ramp(radial, 0.925, 1.038)
    base = g.mix(base, "lid", lid)

    rough = g.blend(
        0.057 + variation * 0.014,
        0.49,
        lid
    )

    return g.finish(base, rough)


def foot_material():
    g = Shader("Skua_Tucked_Feet")
    x, y, z = g.attr("plume")
    grain = g.noise(x * 0.17, y * 0.12, z * 0.17, 1.4)
    base = g.mix("foot", "foot_light", grain * 0.66)
    return g.finish(base, 0.605 + grain * 0.095)


# ----------------------------------------------------------------------
# Closed triangle mesh construction
# ----------------------------------------------------------------------

class MeshBuilder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = V(origin)
        self.vertices = []
        self.plumes = []
        self.folds = []
        self.anatomy = []
        self.fine = []
        self.faces = []
        self.records = []
        self.slots = []
        self.face_keys = set()

    def vertex(self, xyz, plume=(0.0, 0.0, 0.0),
               fold=(0.0, 0.0, 0.0), anatomy=None, fine=None):
        index = len(self.vertices)
        xyz = tuple(xyz)

        self.vertices.append(xyz)
        self.plumes.append(tuple(plume))
        self.folds.append(tuple(fold))

        if anatomy is None:
            anatomy = (xyz[1], xyz[2], xyz[0])

        if fine is None:
            fine = (0.0, 0.0, 0.0)

        self.anatomy.append(tuple(anatomy))
        self.fine.append(tuple(fine))

        return index

    def face(self, indices, material, detail=0.2, smooth_face=True,
             coordinates=None, fold_coordinates=None):
        ids = tuple(indices)

        if len(ids) < 3 or len(set(ids)) != len(ids):
            raise ValueError("Invalid face on " + self.name)

        if material not in self.slots:
            self.slots.append(material)

        if coordinates is None:
            coordinates = [self.plumes[v] for v in ids]

        if fold_coordinates is None:
            fold_coordinates = [self.folds[v] for v in ids]

        if material == "body":
            angles = [p[1] for p in coordinates]

            if max(angles) - min(angles) > 0.5:
                coordinates = [
                    (
                        p[0],
                        p[1] + (1.0 if p[1] < 0.5 else 0.0),
                        p[2]
                    )
                    for p in coordinates
                ]

        values = {
            v: (tuple(coordinates[j]), tuple(fold_coordinates[j]))
            for j, v in enumerate(ids)
        }

        def triangle(a, b, c):
            key = tuple(sorted((a, b, c)))

            if key in self.face_keys:
                raise ValueError("Duplicate face on " + self.name)

            self.face_keys.add(key)
            self.faces.append((a, b, c))

            self.records.append((
                self.slots.index(material),
                float(detail),
                bool(smooth_face),
                values
            ))

        if len(ids) == 3:
            triangle(*ids)

        elif len(ids) == 4:
            a, b, c, d = ids
            va, vb, vc, vd = [V(self.vertices[v]) for v in ids]

            def area2(p, q, r):
                return (q - p).cross(r - p).length

            score_ac = min(
                area2(va, vb, vc), area2(va, vc, vd)
            ) / max((va - vc).length, 1.0e-8)

            score_bd = min(
                area2(va, vb, vd), area2(vb, vc, vd)
            ) / max((vb - vd).length, 1.0e-8)

            if score_ac >= score_bd:
                triangle(a, b, c)
                triangle(a, c, d)
            else:
                triangle(a, b, d)
                triangle(b, c, d)

        else:
            for j in range(1, len(ids) - 1):
                triangle(ids[0], ids[j], ids[j + 1])

    def bridge(self, a, b, material, detail=0.2, smooth_face=True):
        if len(a) != len(b):
            raise ValueError("Incompatible section sizes")

        for j in range(len(a)):
            k = (j + 1) % len(a)
            self.face(
                (a[j], b[j], b[k], a[k]),
                material, detail, smooth_face
            )

    def pole(self, ring, centre, material, detail=0.2):
        for j in range(len(ring)):
            k = (j + 1) % len(ring)
            self.face(
                (centre, ring[j], ring[k]), material, detail
            )

    def orient_outward(self):
        edges = {}

        for i, tri in enumerate(self.faces):
            for j in range(3):
                a = tri[j]
                b = tri[(j + 1) % 3]
                key = (min(a, b), max(a, b))
                edges.setdefault(key, []).append((i, a < b))

        adjacency = [[] for _ in self.faces]

        for pair in edges.values():
            if len(pair) != 2:
                raise RuntimeError(
                    "Open or non-manifold geometry on " + self.name
                )

            (a, da), (b, db) = pair
            opposite = da == db
            adjacency[a].append((b, opposite))
            adjacency[b].append((a, opposite))

        flip = [None] * len(self.faces)

        for start in range(len(self.faces)):
            if flip[start] is not None:
                continue

            flip[start] = False
            stack = [start]
            island = []

            while stack:
                i = stack.pop()
                island.append(i)

                for j, opposite in adjacency[i]:
                    expected = flip[i] != opposite

                    if flip[j] is None:
                        flip[j] = expected
                        stack.append(j)

                    elif flip[j] != expected:
                        raise RuntimeError(
                            "Non-orientable geometry on " + self.name
                        )

            origin = V(self.vertices[self.faces[start][0]])
            volume6 = 0.0

            for i in island:
                a, b, c = [
                    V(self.vertices[v]) - origin
                    for v in self.faces[i]
                ]

                value = a.dot(b.cross(c))
                volume6 += -value if flip[i] else value

            if abs(volume6) < 1.0e-7:
                raise RuntimeError(
                    "Zero-volume component on " + self.name
                )

            if volume6 < 0.0:
                for i in island:
                    flip[i] = not flip[i]

        for i, reverse in enumerate(flip):
            if reverse:
                a, b, c = self.faces[i]
                self.faces[i] = (a, c, b)

    def finish(self):
        self.orient_outward()

        mesh = bpy.data.meshes.new(self.name + "_Mesh")

        local = [
            tuple((V(p) - self.origin) * U)
            for p in self.vertices
        ]

        mesh.from_pydata(local, [], self.faces)
        mesh.update()

        for key in self.slots:
            mesh.materials.append(MATERIALS[key])

        mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE'
        )

        for name in ("plume", "fold", "anatomy", "fine"):
            mesh.attributes.new(
                name=name, type='FLOAT_VECTOR', domain='CORNER'
            )

        detail_attr = mesh.attributes["detail"]
        plume_attr = mesh.attributes["plume"]
        fold_attr = mesh.attributes["fold"]
        anatomy_attr = mesh.attributes["anatomy"]
        fine_attr = mesh.attributes["fine"]

        for poly in mesh.polygons:
            material, detail, smooth_face, values = self.records[poly.index]

            poly.material_index = material
            poly.use_smooth = smooth_face
            detail_attr.data[poly.index].value = detail

            for li in poly.loop_indices:
                v = mesh.loops[li].vertex_index
                plume, fold = values[v]

                plume_attr.data[li].vector = plume
                fold_attr.data[li].vector = fold
                anatomy_attr.data[li].vector = self.anatomy[v]
                fine_attr.data[li].vector = self.fine[v]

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

    def emit(indices):
        coords = None
        folds = None

        if coordinate_function is not None:
            coords = [coordinate_function(v) for v in indices]

        if fold_function is not None:
            folds = [fold_function(v) for v in indices]

        builder.face(
            indices, material, detail,
            coordinates=coords,
            fold_coordinates=folds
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
# Separate overlapping upper and lower mandibles
# ----------------------------------------------------------------------

def make_bill(builder, dy=0.0, dz=0.0):
    base_y = S["bill_base_y"]

    def upper_seam(d):
        stations = S["upper_bill"]

        if d <= stations[0][0]:
            return stations[0][3] + 0.52

        for a, b in zip(stations, stations[1:]):
            if d <= b[0]:
                t = (d - a[0]) / (b[0] - a[0])
                return lerp(a[3], b[3], t) + 0.52

        return stations[-1][3] + 0.52

    def mandible(is_upper):
        if is_upper:
            stations = S["upper_bill"]
            section = S["upper_section"]
            poles = S["upper_poles"]
        else:
            stations = S["lower_bill"]
            section = S["lower_section"]
            poles = S["lower_poles"]

        flag = 1.0 if is_upper else 0.0
        rings = []

        for d, width, top, bottom in stations:
            ring = []

            hook = smooth(22.3, 35.6, d)

            for sx, vertical in section:
                x = sx * width

                if is_upper:
                    x *= 1.0 - 0.025 * hook * (1.0 - vertical)
                else:
                    x *= 1.0 - 0.025 * (1.0 - vertical)

                z = lerp(bottom, top, vertical)

                if is_upper:
                    z += (
                        0.15 * (1.0 - hook)
                        * vertical * (1.0 - vertical)
                    )

                # Preserve a full, blunt nail with a rounded anterior
                # surface and a short projection below the lower bill.
                forward = d

                if is_upper:
                    forward += (
                        0.16 * hook
                        * (1.0 - vertical)
                        * (1.0 - smooth(33.5, 35.6, d))
                    )

                y = base_y - forward

                ring.append(builder.vertex(
                    (x, y + dy, z + dz),
                    (forward, z, abs(sx)),
                    (flag, z - upper_seam(forward), vertical),
                    (y, z, x)
                ))

            if rings:
                builder.bridge(rings[-1], ring, "bill", 0.45)

            rings.append(ring)

        for ring, (d, z) in zip(
            (rings[0], rings[-1]), poles
        ):
            y = base_y - d

            pole = builder.vertex(
                (0.0, y + dy, z + dz),
                (d, z, 0.0),
                (flag, z - upper_seam(d), 0.50),
                (y, z, 0.0)
            )

            builder.pole(ring, pole, "bill", 0.45)

    mandible(True)
    mandible(False)


# ----------------------------------------------------------------------
# Recessed glossy eyes
# ----------------------------------------------------------------------

def head_surface_x(builder, triangles, y, z, side):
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
        raise ValueError("Eye position falls outside the head")

    return best


def make_eyes(builder, face_triangles, dy=0.0, dz=0.0):
    e = S["eye"]

    for side in (-1.0, 1.0):
        rings = []

        cy = e["y"] + dy
        cz = e["z"] + dz

        def surface(y, z):
            return head_surface_x(
                builder, face_triangles, y, z, side
            )

        centre_x = surface(cy, cz)
        probe = 3.7

        slope_y = (
            surface(cy + probe, cz) - surface(cy - probe, cz)
        ) / (2.0 * probe)

        slope_z = (
            surface(cy, cz + probe) - surface(cy, cz - probe)
        ) / (2.0 * probe)

        for radial, relief in e["rings"]:
            ring = []

            for j in range(e["segments"]):
                a = TAU * j / e["segments"]
                ca = math.cos(a)
                sa = math.sin(a)

                y = cy + ca * e["radius"] * radial
                z = cz + sa * e["radius"] * radial * 0.933

                actual_x = surface(y, z)

                tangent_x = (
                    centre_x + slope_y * (y - cy)
                    + slope_z * (z - cz)
                )

                blend = smooth(0.42, 1.035, radial)
                surface_x = lerp(tangent_x, actual_x, blend)

                lid = (
                    0.37 * max(0.0, sa) ** 2
                    * smooth(0.42, 1.00, radial)
                )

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

                sweep = (
                    2.1 * abs(math.sin(a))
                    if y > 150.0 else 0.0
                )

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
# Continuous wedge-shaped tail
# ----------------------------------------------------------------------

def tail_ring(builder, settings, terminal):
    feathers = S["tail_feathers"]

    if terminal:
        y0, width, centre, thickness = settings["tip"]
        segments = settings["segments"]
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
            y -= settings["wedge"] * abs(v) ** 1.53
            y -= settings["corner"] * abs(v) ** 10.0

            if segments == feathers * 2:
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
            else:
                y -= (
                    S["tail_notches"][j]
                    * settings["notch_scale"]
                )

            z += (
                0.35 * math.sin(q * PI * 3.0)
                * settings["variation_scale"]
            )

            z += (
                (0.17 if j % 2 else -0.11)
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
        builder, root, root_params, band, bp,
        "tail", root_flow
    )

    bridge_parameterized(
        builder, band, bp, end, ep, "tail"
    )

    for j in range(len(upper) - 1):
        builder.face(
            (upper[j], upper[j + 1], lower[j + 1], lower[j]),
            "tail", smooth_face=False
        )


# ----------------------------------------------------------------------
# Continuous feathered head, neck, breast, mantle and rump
# ----------------------------------------------------------------------

def torso(builder, seated):
    count = S["sitting_segments"] if seated else S["flight_segments"]

    if seated:
        dy, dz = S["sitting_head_offset"]
    else:
        dy = -S["flight_head_advance"]
        dz = 0.0

    rows = [
        (y + dy, top + dz, y + dy, bottom + dz, width)
        for y, width, top, bottom in S["face"]
    ]

    if seated:
        rows.extend(S["sitting_profile"])
    else:
        start, end = S["head_blend_rows"]

        for i, (y, width, top, bottom) in enumerate(
            S["flight_profile"], start=len(S["face"])
        ):
            translation = dy * (1.0 - smooth(start, end, i))
            yy = y + translation
            rows.append((yy, top, yy, bottom, width))

    rings = []
    distances = []
    face_triangles = []

    previous = None
    distance = 0.0
    dorsal_length = 0.0
    ventral_length = 0.0

    true_arc = [0.0] * count
    previous_positions = [None] * count

    e = S["eye"]

    fold_station_map = {
        station[0]: station for station in S["fold_stations"]
    }

    for index, (yt, zt, yb, zb, width) in enumerate(rows):
        if previous is not None:
            ad = math.hypot(yt - previous[0], zt - previous[1])
            av = math.hypot(yb - previous[2], zb - previous[3])

            dorsal_length += ad
            ventral_length += av
            distance += 0.5 * (ad + av)

        previous = (yt, zt, yb, zb)
        distances.append(distance)
        ring = []

        facial_weight = (
            smooth(0.0, 3.0, index)
            * (1.0 - smooth(7.0, 12.0, index))
        )

        crown_weight = (
            smooth(1.0, 4.4, index)
            * (1.0 - smooth(8.0, 13.0, index))
        )

        for j in range(count):
            angle = TAU * j / count
            original_s = math.sin(angle)

            shift = S["head_section_shift"]

            if seated:
                shift *= 0.50

            angle -= shift * facial_weight * original_s ** 3

            c = math.cos(angle)
            s = math.sin(angle)

            across = min(j, count - j) * 24.0 / count
            a = (c + 1.0) * 0.5

            y = lerp(yb, yt, a)
            z = lerp(zb, zt, a)
            x = width * s

            if c > 0.0 and crown_weight > 0.0:
                z += (
                    (zt - zb) * 0.5
                    * S["crown_flattening"]
                    * c * (1.0 - c * c)
                    * crown_weight
                )

                x *= 1.0 + 0.052 * crown_weight * c

            if index < len(S["face_feather_point"]):
                point = S["face_feather_point"][index]

                cheek_point = (
                    math.exp(-((c - 0.12) / 0.47) ** 2)
                    * abs(s)
                )

                forehead_point = max(c, 0.0) ** 3
                chin_point = max(-c, 0.0) ** 3

                point_shape = (
                    cheek_point * 0.88
                    + forehead_point * 0.47
                    + chin_point * 0.58
                )

                irregular = (
                    1.0 + 0.085 * math.sin(angle * 5.0 + 0.75)
                    + 0.045 * math.sin(angle * 3.0 - 0.35)
                )

                y -= point * point_shape * irregular

            if index <= 11:
                local_y = y - dy
                local_z = z - dz

                face_weight = math.exp(
                    -((local_y - e["y"]) / 14.5) ** 2
                )

                brow = S["brow_relief"] * math.exp(
                    -((local_z - e["z"] - 7.0) / 5.35) ** 2
                )

                socket = S["socket_depth"] * math.exp(
                    -((local_z - e["z"]) / 5.50) ** 2
                )

                cheek = 0.66 * math.exp(
                    -((local_z - e["z"] + 10.0) / 8.6) ** 2
                )

                x += s * face_weight * (brow - socket + cheek)

            if seated:
                mantle = (
                    smooth(-125.0, -38.0, y)
                    * (1.0 - smooth(105.0, 167.0, y))
                )

                x *= 1.0 + 0.036 * mantle * max(0.0, c)

                neck_fullness = (
                    smooth(7.0, 14.0, index)
                    * (1.0 - smooth(17.0, 24.0, index))
                )

                x *= 1.0 + 0.037 * neck_fullness * abs(s)

                lip_shadow = 0.0

                if index in fold_station_map:
                    _, top, bottom, fullness, lip = fold_station_map[index]

                    lip_shadow = lip * math.exp(
                        -((across - bottom - 0.26) / 0.69) ** 2
                    )

                    lip_shadow *= smooth(22.0, 26.0, index)

                fold = (y, across, lip_shadow)

            else:
                amplitude, shoulder_y, spread = S["shoulder_swell"]

                swell = math.exp(
                    -((y - shoulder_y) / spread) ** 2
                )

                x *= 1.0 + amplitude * swell * c

                amount, centre_y, ry, centre_z, rz = S["shoulder_fairing"]

                fairing = math.exp(
                    -((y - centre_y) / ry) ** 2
                    -((z - centre_z) / rz) ** 2
                )

                x += s * amount * fairing
                z += 1.15 * fairing * abs(s) * max(c, 0.0)

                fold = (0.0, 0.0, 0.0)

            wrap = (j / count + 0.5) % 1.0

            surface_distance = lerp(
                ventral_length, dorsal_length, a
            )

            if seated:
                arc = lerp(distance, surface_distance, 0.67)
            else:
                arc = lerp(distance, surface_distance, 0.29)

            arc += (1.0 - c * c) * 0.75

            position = V((x, y, z))

            if previous_positions[j] is not None:
                true_arc[j] += (
                    position - previous_positions[j]
                ).length

            previous_positions[j] = position

            ring.append(builder.vertex(
                (x, y, z),
                (arc, wrap, c),
                fold,
                (y - dy, z - dz, x),
                (true_arc[j], width, c)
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

                    va = V(builder.vertices[a])
                    vb = V(builder.vertices[b])
                    vc = V(builder.vertices[c])
                    vd = V(builder.vertices[d])

                    if (va - vc).length_squared <= (vb - vd).length_squared:
                        triangles = ((a, b, c), (a, c, d))
                    else:
                        triangles = ((a, b, d), (b, c, d))

                    for tri in triangles:
                        builder.face(tri, "body", detail)
                        face_triangles.append(tri)

            else:
                builder.bridge(rings[-1], ring, "body", detail)

        rings.append(ring)

    py, pz = S["face_pole"]

    face_pole = builder.vertex(
        (0.0, py + dy, pz + dz),
        (0.0, 0.5, 0.0),
        (0.0, 0.0, 0.0),
        (py, pz, 0.0),
        (0.0, 0.0, 0.0)
    )

    first = rings[0]

    for j in range(count):
        k = (j + 1) % count

        pa = builder.plumes[first[j]]
        pb = builder.plumes[first[k]]

        wa = pa[1]
        wb = pb[1]

        if abs(wa - wb) > 0.5:
            if wa < wb:
                wa += 1.0
            else:
                wb += 1.0

        builder.face(
            (face_pole, first[j], first[k]),
            "body", 0.45,
            coordinates=[
                (0.0, (wa + wb) * 0.5, (pa[2] + pb[2]) * 0.5),
                (pa[0], wa, pa[2]),
                (pb[0], wb, pb[2]),
            ]
        )

    make_bill(builder, dy, dz)
    make_eyes(builder, face_triangles, dy, dz)

    return rings, distances


def body():
    builder = MeshBuilder(S["name"])

    rings, _ = torso(builder, False)

    make_tail(builder, rings[-1], S["flight_tail"])
    make_feet(builder)

    return builder.finish()


# ----------------------------------------------------------------------
# Spread wing geometry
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
        S["wing_outer_bow"] * outer_curve
        * 4.0 * u * (1.0 - u)
        * smooth(0.0, 0.23, u)
    )

    root_start, root_end, minimum_depth = S["wing_root_taper"]
    chord_start, chord_end = S["wing_root_chord_blend"]

    root_growth = smooth(root_start, root_end, x)
    leading_weight = 1.0 - smooth(chord_start, chord_end, u)
    root_weight = (1.0 - root_growth) * leading_weight

    # The leading feather tract starts as a thin wedge inside the
    # shoulder. It reaches its complete section over forty millimetres.
    # The deeper chord remains full around the rotation axis.
    root_taper = lerp(minimum_depth, 1.0, root_growth)
    depth_factor = lerp(1.0, root_taper, leading_weight)

    camber = S["wing_camber"] * thickness
    centre = S["wing_level"]

    centre -= S["wing_leading_drop"] * (1.0 - u)

    centre += (
        camber * math.sin(PI * (u ** 0.82))
        * (1.0 - root_weight * 0.69)
    )

    centre += (
        0.85 * math.sin(x * 0.013) * thickness
        * (1.0 - root_weight * 0.72)
    )

    # The thin proximal nose follows the shoulder surface.
    centre += 4.10 * root_weight * (1.0 - u)

    distal = smooth(0.72, 1.0, u)
    hand = smooth(14.0, 21.0, ray_number)

    centre += distal * hand * 0.68 * math.sin(PI * ray_number)

    if edge:
        h = (
            S["wing_edge_half_thickness"]
            * (0.75 + 0.25 * thickness)
        )
    else:
        h = (
            S["wing_half_thickness"]
            * thickness * profile * depth_factor
        )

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

        root_low, root_high = S["wing_root_coverts"]

        root_weight = (
            (1.0 - smooth(root_low, root_high, abs(position[0])))
            * (1.0 - smooth(0.29, 0.82, u))
        )

        return builder.vertex(
            position,
            (number - wrist, u, lower),
            (float(side), root_weight, 0.0)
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
        (float(side), 1.0, 0.0)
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
            (top, a[5], b[5]),
            (bottom, a[8], b[8])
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
# Floating pose and folded wings
# ----------------------------------------------------------------------

def torso_sample(builder, ring, side, lateral):
    count = len(ring)

    position = clamp(lateral, 0.0, 12.0) * count / 24.0

    j = min(count // 2 - 1, int(math.floor(position)))
    k = j + 1

    fraction = position - j

    ia = ring[(side * j) % count]
    ib = ring[(side * k) % count]

    a = V(builder.vertices[ia])
    b = V(builder.vertices[ib])

    return a.lerp(b, fraction)


def torso_normal(builder, torso_rings, row, side, lateral):
    a = torso_sample(
        builder, torso_rings[row], side, lateral - 0.27
    )

    b = torso_sample(
        builder, torso_rings[row], side, lateral + 0.27
    )

    c = torso_sample(
        builder, torso_rings[max(0, row - 1)], side, lateral
    )

    d = torso_sample(
        builder, torso_rings[min(len(torso_rings) - 1, row + 1)],
        side, lateral
    )

    tangent = b - a
    longitudinal = d - c

    normal = tangent.cross(longitudinal) * side

    angle = lateral * PI / 12.0

    reference = V((
        side * math.sin(angle),
        0.0,
        math.cos(angle)
    ))

    if normal.length_squared < 1.0e-12:
        return reference

    normal.normalize()

    if normal.dot(reference) < 0.0:
        normal.negate()

    result = normal.lerp(reference, 0.32)
    result.normalize()

    return result


def folded_wing(builder, torso_rings, side):
    section = S["fold_section"]
    stations = S["fold_stations"]
    template = S["fold_tip_section"]
    terminal_y = S["sitting_profile"][-1][0]

    rings = []

    def longitudinal(y):
        return clamp(
            (y - S["fold_start"])
            / (S["fold_end"] - S["fold_start"])
        )

    def main_vertex(position, j, t, lip_weight):
        v = clamp(section[j][0])
        tucked = 0.0
        lip = 0.0

        if j == 10:
            lip = 0.17
        elif j == 11:
            lip = 0.78
            tucked = 0.28
        elif j == 12:
            lip = 0.83
            tucked = 0.94
        elif j == 13:
            tucked = 1.0
            lip = 0.15

        return builder.vertex(
            position,
            (t, v, tucked),
            (float(side), lip * lip_weight, 1.0)
        )

    def tip_vertex(position, j, t, lip_weight):
        v = S["fold_tip_v"][j]

        tucked = 0.0
        lip = 0.0

        if j == 0:
            tucked = 0.18
        elif j == 5:
            lip = 0.45
            tucked = 0.32
        elif j == 6:
            lip = 0.79
            tucked = 0.85
        elif j >= 7:
            lip = 0.30
            tucked = 1.0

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

            normal = torso_normal(
                builder, torso_rings, row, side, lateral
            )

            if offset >= 0.0:
                relief = offset * fullness + lip * lip_strength
            else:
                relief = offset * (0.74 + 0.26 * fullness)

            if station_index == 0:
                relief -= 1.75
            elif station_index == 1:
                relief -= 0.66

            if 1 <= j <= 10:
                t0 = longitudinal(p.y)
                v0 = clamp(q)

                small_end = 0.548 - v0 * 0.213 - v0 * v0 * 0.066
                large_end = 0.745 - v0 * 0.177 - v0 * v0 * 0.061

                small_loft = math.exp(
                    -((t0 - small_end + 0.072) / 0.108) ** 2
                )

                large_loft = math.exp(
                    -((t0 - large_end + 0.068) / 0.102) ** 2
                )

                blending = (
                    smooth(22.0, 26.0, row)
                    * (1.0 - smooth(32.0, 35.0, row))
                )

                relief += (
                    small_loft * 1.15
                    + large_loft * 0.94
                    + 0.42 * math.sin(PI * v0)
                ) * blending

                if j in (4, 7):
                    relief -= 0.29 * blending

            point = p + normal * relief

            if j in (9, 10, 11):
                point.z -= lip_strength * (0.43, 1.15, 1.33)[j - 9]

            if j >= 12:
                point.z -= 0.34 * lip_strength

            t = longitudinal(point.y)

            ring.append(main_vertex(
                tuple(point), j, t, lip_strength
            ))

        if rings:
            builder.bridge(rings[-1], ring, "folded")

        rings.append(ring)

    first_station = stations[0]
    first_ring = torso_rings[first_station[0]]

    shoulder_centre = torso_sample(
        builder, first_ring, side,
        (first_station[1] + first_station[2]) * 0.5
    )

    shoulder_centre.x -= side * 5.2
    shoulder_centre.y -= 5.7
    shoulder_centre.z += 0.7

    shoulder_pole = builder.vertex(
        tuple(shoulder_centre),
        (longitudinal(shoulder_centre.y), 0.48, 0.38),
        (float(side), 0.0, 1.0)
    )

    builder.pole(rings[0], shoulder_pole, "folded")

    terminal = []

    for j, (x, z) in enumerate(S["fold_terminal"]):
        terminal.append(tip_vertex(
            (side * x, terminal_y, z),
            j, longitudinal(terminal_y), 0.75
        ))

    main_params = (
        0.000, 0.065, 0.134, 0.193, 0.238,
        0.300, 0.365, 0.414, 0.471, 0.537,
        0.586, 0.625, 0.792, 0.923
    )

    tip_params = (
        0.000, 0.100, 0.215, 0.337, 0.454,
        0.610, 0.692, 0.774, 0.858, 0.951
    )

    bridge_parameterized(
        builder,
        rings[-1], main_params,
        terminal, tip_params,
        "folded"
    )

    previous = terminal

    # Both overlapping primary bundles retain a closed flattened section.
    for y, cx, cz, width, height, crossover in S["fold_tips"]:
        ring = []

        for j, (sx, sz) in enumerate(template):
            x = side * (cx + sx * width)
            z = cz + sz * height + side * crossover

            if 1 <= j <= 4:
                z += (
                    0.28 * math.sin((j - 0.5) * PI / 4.0)
                    * (1.0 - smooth(254.0, 286.0, y))
                )

            rounded = smooth(268.0, 286.0, y)

            end_trim = (
                S["fold_end_rounding"]
                * abs(sx) ** 2.4
                * rounded
            )

            if side < 0:
                end_trim += 1.4 * rounded

            yy = y - end_trim

            ring.append(tip_vertex(
                (x, yy, z), j, longitudinal(yy),
                0.64 * (1.0 - smooth(216.0, 276.0, y))
            ))

        builder.bridge(previous, ring, "folded")
        previous = ring

    r = previous

    builder.face((r[0], r[1], r[9]), "folded")

    for j in range(1, 4):
        builder.face(
            (r[j], r[j + 1], r[9 - j], r[10 - j]),
            "folded"
        )

    builder.face((r[4], r[5], r[6]), "folded")


def sitting():
    builder = MeshBuilder("Move_Sitting")

    rings, _ = torso(builder, True)

    make_tail(builder, rings[-1], S["sitting_tail"])

    folded_wing(builder, rings, 1)
    folded_wing(builder, rings, -1)

    obj = builder.finish()
    obj.location = V(S["sitting_origin"]) * U
    obj["place"] = (0.0, 0.0, 0.0)

    return obj


# ----------------------------------------------------------------------
# Assemble the shared materials and four game meshes
# ----------------------------------------------------------------------

MATERIALS = {
    "body": feather_material(),
    "folded": folded_wing_material(),
    "wing": wing_material(),
    "tail": tail_material(),
    "bill": bill_material(),
    "eye": eye_material(),
    "foot": foot_material(),
}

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


# ----------------------------------------------------------------------
# Geometry, topology, materials and dimensional validation
# ----------------------------------------------------------------------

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

    for attribute_name in ("plume", "fold", "anatomy", "fine"):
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

    if any(
        p.material_index >= len(mesh.materials)
        for p in mesh.polygons
    ):
        raise RuntimeError(
            "Invalid material assignment on " + obj.name
        )

    if any(
        not math.isfinite(component)
        for vertex in mesh.vertices
        for component in vertex.co
    ):
        raise RuntimeError(
            "Invalid coordinates on " + obj.name
        )

    if any(p.area <= 1.0e-14 for p in mesh.polygons):
        raise RuntimeError(
            "Degenerate triangle on " + obj.name
        )

    if len(mesh.uv_layers) != 0:
        raise RuntimeError(
            "Unexpected UV coordinates on " + obj.name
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

        if principled[0].inputs["Metallic"].default_value != 0.0:
            raise RuntimeError(
                "Unexpected metallic plumage on " + material.name
            )

    check = bmesh.new()

    try:
        check.from_mesh(mesh)

        if any(not edge.is_manifold for edge in check.edges):
            raise RuntimeError(
                "Open surface on " + obj.name
            )

        if any(not edge.is_contiguous for edge in check.edges):
            raise RuntimeError(
                "Inconsistent orientation on " + obj.name
            )

    finally:
        check.free()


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
    target = V(expected) * U

    if (obj.location - target).length > 1.0e-7:
        raise RuntimeError(
            "Incorrect origin on " + obj.name
        )


flight_y = [v.co.y for v in great_skua.data.vertices]
flight_length = max(flight_y) - min(flight_y)

if abs(flight_length - S["flight_length"] * U) > 0.002:
    raise RuntimeError("Incorrect flying body length")


# Check both bills independently using their anatomical coordinates.
for obj, head_y in (
    (great_skua, -S["flight_head_advance"]),
    (resting_skua, S["sitting_head_offset"][0]),
):
    mesh = obj.data

    bill_vertices = {
        vertex
        for polygon in mesh.polygons
        if mesh.materials[polygon.material_index] == MATERIALS["bill"]
        for vertex in polygon.vertices
    }

    if not bill_vertices:
        raise RuntimeError("Missing bill on " + obj.name)

    foremost = min(
        mesh.vertices[index].co.y for index in bill_vertices
    )

    forehead = (S["bill_base_y"] + head_y) * U
    visible_bill = forehead - foremost

    if abs(visible_bill - S["bill_length"] * U) > 0.0001:
        raise RuntimeError(
            "Incorrect bill length on " + obj.name
        )


base_depth = S["upper_bill"][1][2] - S["lower_bill"][1][3]

if abs(base_depth - S["bill_base_depth"]) > 0.05:
    raise RuntimeError("Incorrect bill base depth")

pre_hook_depth = S["upper_bill"][6][2] - S["lower_bill"][4][3]

if abs(pre_hook_depth - S["bill_pre_hook_depth"]) > 0.05:
    raise RuntimeError("Incorrect bill depth before the hook")

hook_depth = S["lower_bill"][-1][3] - S["upper_bill"][-1][3]

if abs(hook_depth - S["hook_overlap"]) > 0.05:
    raise RuntimeError("Incorrect hook overlap")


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


# Check that the deeply buried root remains inside the torso at the
# joint extremes. The wing transforms themselves remain at rest.
def torso_contains_point(mesh, point):
    direction = V((1.0, 0.000173, 0.000097))
    direction.normalize()

    hits = []

    for poly in mesh.polygons:
        if mesh.materials[poly.material_index] != MATERIALS["body"]:
            continue

        a, b, c = [mesh.vertices[i].co for i in poly.vertices]

        hit = mathutils.geometry.intersect_ray_tri(
            a, b, c, direction, point, True
        )

        if hit is None:
            continue

        distance = (hit - point).dot(direction)

        if distance <= 1.0e-8:
            continue

        if all(abs(distance - previous) > 1.0e-7 for previous in hits):
            hits.append(distance)

    return len(hits) % 2 == 1


for wing_obj, side in (
    (left_wing, 1.0),
    (right_wing, -1.0),
):
    root = S["wing_root_pole"]

    root_world = V((
        side * root[0],
        root[1],
        root[2]
    )) * U

    relative_root = root_world - wing_obj.location

    if abs(relative_root.x) < 0.025:
        raise RuntimeError("Insufficient buried wing root")

    for degrees in (-45.0, 0.0, 45.0):
        rotation = mathutils.Matrix.Rotation(
            math.radians(degrees), 3, 'Y'
        )

        test_point = wing_obj.location + rotation @ relative_root

        if not torso_contains_point(great_skua.data, test_point):
            raise RuntimeError(
                "Wing root leaves torso on " + wing_obj.name
            )


sitting_z = [v.co.z for v in resting_skua.data.vertices]

if abs(min(sitting_z) + 0.055) > 0.001:
    raise RuntimeError("Incorrect floating belly depth")

if abs(max(sitting_z) - 0.2021) > 0.0015:
    raise RuntimeError("Incorrect floating crown height")

if tuple(resting_skua["place"]) != (0.0, 0.0, 0.0):
    raise RuntimeError("Incorrect floating placement")
