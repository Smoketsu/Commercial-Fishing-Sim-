import bpy
import bmesh
import mathutils
import math
import random


# Dimensions are in millimetres. Colour swatches are sRGB.
SPECIES = {
    "name": "StellersEider",
    "seed": 38147,
    "unit": 0.001,
    "length": 450.0,
    "span": 730.0,
    "shoulder": (47.0, -45.0, 24.0),
    "separation": 0.500,
    "triangle_limit": 6600,

    "head_offset": (39.0, 81.5),
    "bill_segments": 14,
    "forehead_segments": (16, 20, 20, 24, 24),
    "head_segments": 28,
    "body_segments": 24,
    "mantle_segments": 30,

    # Y, half-width, upper and lower heights, seam, lateral and lower sweep.
    "bill": [
        (-224.48, 5.65, 28.20, 24.05, 25.90, 0.65, 0.13),
        (-222.72, 7.40, 30.05, 22.82, 26.18, 0.98, 0.24),
        (-218.65, 8.08, 31.68, 22.48, 27.06, 1.08, 0.39),
        (-211.40, 8.23, 33.55, 22.38, 28.24, 1.32, 0.65),
        (-203.55, 8.65, 35.98, 21.72, 29.20, 2.06, 1.03),
        (-197.10, 9.62, 39.03, 20.05, 29.98, 3.46, 1.78),
    ],
    "forehead": [
        (-193.30, 12.55, 44.40, 16.90, 30.70, 4.27, 2.03),
        (-190.05, 16.45, 51.80, 13.32, 31.55, 4.03, 1.82),
        (-186.02, 20.78, 58.90, 9.25, 32.55, 3.15, 1.43),
        (-181.55, 24.85, 63.05, 5.72, 33.45, 1.92, 0.88),
        (-176.55, 27.90, 65.12, 3.68, 34.25, 0.76, 0.32),
    ],
    "bill_tip": (-225.0, 26.05),
    "bill_boundary": -195.25,
    "bill_droop": 1.42,
    "bill_overhang": 0.58,
    "nail_length": 5.8,
    "nostril": (-207.6, 5.83, 2.38, 0.55),

    # Anatomical station, half-width, dorsal and ventral heights.
    "body_profile": [
        (-171, 29.45, 66.00, 2.60),
        (-164, 30.35, 66.84, 2.20),
        (-157, 30.70, 67.00, 1.90),
        (-150, 30.57, 66.82, 1.60),
        (-143, 30.12, 65.88, 1.05),
        (-135.5, 29.24, 63.27, 0.18),
        (-126.6, 27.48, 56.65, -1.66),
        (-122, 26.81, 52.57, -3.06),
        (-118, 26.62, 49.55, -4.70),
        (-112, 27.45, 46.90, -8.10),
        (-106, 29.30, 45.86, -12.42),
        (-100, 32.40, 45.94, -17.90),
        (-94, 36.40, 46.92, -24.10),
        (-87, 41.45, 48.66, -31.10),
        (-80, 46.55, 50.92, -37.88),
        (-72, 51.62, 53.57, -43.96),
        (-63, 55.76, 55.92, -48.82),
        (-52, 59.00, 57.81, -53.28),
        (-40, 60.83, 58.92, -56.28),
        (-25, 61.75, 59.52, -58.08),
        (-8, 62.00, 59.25, -58.60),
        (10, 61.22, 57.74, -57.85),
        (28, 59.32, 55.10, -55.47),
        (45, 56.55, 51.73, -51.51),
        (62, 53.02, 47.32, -46.32),
        (79, 48.32, 40.94, -39.01),
        (95, 43.12, 33.90, -31.52),
        (111, 37.61, 26.02, -23.00),
        (127, 32.54, 18.96, -13.73),
        (141, 29.00, 13.00, -6.00),
    ],

    # Anatomical station, dorsal Y/Z, ventral Y/Z and half-width.
    # The lower head merges continuously into the breast.
    "sitting_profile": [
        (-171, -132.0, 147.50, -132.0, 84.10, 29.45),
        (-164, -125.0, 148.36, -125.0, 83.70, 30.40),
        (-157, -118.0, 148.50, -119.2, 82.98, 30.94),
        (-150, -110.8, 148.40, -114.7, 81.48, 31.15),
        (-143, -103.4, 147.65, -111.6, 79.30, 31.22),
        (-135.5, -95.3, 145.00, -109.8, 76.36, 31.45),
        (-126.6, -86.7, 138.75, -109.2, 72.35, 31.90),
        (-122, -82.0, 131.40, -109.7, 69.64, 32.68),
        (-118, -77.1, 120.55, -110.9, 66.52, 34.02),
        (-112, -71.5, 106.08, -113.1, 62.06, 36.70),
        (-106, -65.3, 90.95, -116.4, 56.92, 40.12),
        (-100, -58.5, 78.60, -120.7, 51.08, 44.05),
        (-94, -51.1, 70.10, -125.7, 44.58, 47.82),
        (-87, -43.6, 65.55, -131.3, 37.02, 51.28),
        (-80, -36.2, 63.91, -136.6, 28.66, 54.36),
        (-72, -28.0, 63.39, -140.5, 19.33, 57.38),
        (-63, -19.6, 63.06, -141.7, 9.58, 60.18),
        (-52, -10.5, 62.70, -138.0, -0.72, 62.39),
        (-40, -1.2, 62.24, -129.3, -11.57, 64.13),
        (-25, 9.2, 61.70, -114.0, -22.80, 65.06),
        (-8, 20.1, 61.08, -93.0, -33.60, 65.52),
        (10, 32.0, 60.45, -69.5, -41.90, 65.66),
        (28, 45.0, 59.78, -42.6, -46.72, 65.21),
        (45, 58.5, 58.92, -13.8, -48.00, 64.12),
        (62, 72.4, 57.73, 16.1, -45.80, 61.66),
        (79, 87.0, 55.93, 46.4, -37.95, 56.92),
        (95, 102.0, 53.14, 74.2, -23.10, 50.36),
        (111, 116.9, 49.78, 100.5, -4.95, 42.90),
        (127, 131.2, 46.28, 124.8, 13.50, 35.10),
        (141, 145.0, 43.70, 145.0, 25.50, 29.00),
    ],

    "head_square": 0.183,
    "cheek_fullness": 0.82,

    "tuft": {
        "flight": (-135.5, -126.6),
        "seated": (-122, -118),
        "half_width": 11.15,
        "height": 6.0,
        "tip_heights": (
            2.70, 3.60, 3.20, 4.00,
            3.70, 3.30, 3.80, 2.80,
        ),
        "tip_lengths": (
            0.82, 0.94, 0.88, 0.96,
            0.87, 0.91, 0.97, 0.83,
        ),
        "tip_spacing": (
            -1.00, -0.90, -0.77, -0.64, -0.53, -0.39,
            -0.27, -0.13, -0.015, 0.12, 0.24, 0.38,
            0.51, 0.64, 0.765, 0.885, 1.00,
        ),
    },

    "eye": (-169.65, 40.15, 2.86),
    "eye_segments": 12,
    "eye_rings": [(1.060, -0.105), (0.775, 0.305)],
    "eye_dome": 0.555,
    "eye_back": 1.12,

    "tail": [
        (156.0, 28.10, 4.20, 5.10, 9),
        (185.0, 23.80, 3.30, 2.80, 13),
        (225.0, 20.35, 3.80, 0.78, 37),
    ],
    "tail_count": 12,
    "tail_sweep": 31.0,
    "tail_tip_offsets": (
        1.15, 0.44, 1.34, 0.27, 0.81, 0.00,
        0.48, 0.12, 1.15, 0.37, 0.88, 0.74,
    ),
    "tail_clefts": (
        1.01, 1.65, 2.07, 1.24, 1.73, 2.16, 1.38,
        1.91, 1.15, 1.86, 1.37, 1.74, 1.08,
    ),
    "tail_widths": (
        0.82, 0.93, 1.04, 1.01, 1.09, 1.11,
        1.08, 1.06, 1.00, 1.02, 0.95, 0.89,
    ),

    "sitting_tail": [
        (160.0, 27.10, 35.95, 5.48, 9),
        (184.0, 23.35, 40.65, 2.98, 15),
        (225.0, 18.85, 51.35, 0.88, 29),
    ],
    "sitting_tail_count": 7,
    "sitting_tail_widths": (
        0.87, 1.02, 1.08, 1.14, 1.06, 1.00, 0.91
    ),
    "sitting_tail_offsets": (
        1.1, 0.35, 1.55, 0.0, 0.78, 1.72, 0.65
    ),
    "sitting_tail_clefts": (
        2.3, 3.4, 4.3, 3.7, 4.1, 3.15, 3.9, 2.4
    ),
    "sitting_tail_sweep": 28.4,
    "sitting_tail_slope": 0.254,

    "feet": [
        (105.5, 17.0, -18.5, 4.1, 4.3),
        (128.0, 17.0, -12.7, 5.9, 4.0),
        (149.5, 14.3, -3.6, 5.8, 2.9),
    ],
    "foot_segments": 6,
    "foot_front": (16.0, 99.0, -14.0),
    "foot_end": (12.2, 162.0, -0.1),

    # Leading X/Y, trailing X/Y and maximum thickness.
    "wing_arm": [
        (47.0, -73.5, 51.0, 14.0, 14.6),
        (60.0, -84.8, 71.0, 12.0, 15.1),
        (74.0, -92.8, 92.0, 8.0, 15.6),
        (90.0, -98.0, 113.0, 2.0, 15.6),
        (106.0, -101.0, 134.0, -4.5, 15.2),
        (123.0, -104.0, 155.0, -10.5, 14.8),
        (141.0, -106.5, 176.0, -14.5, 14.0),
        (161.0, -108.0, 198.0, -13.5, 13.5),
        (181.0, -107.0, 219.0, -9.0, 13.0),
    ],
    "wing_arm_scallop": (
        1.1, 1.55, 1.25, 1.8, 1.35, 1.65, 1.9, 1.45
    ),
    "wing_root": [
        (22.0, -51.0, 22.0, -34.0, 6.0, -1.50),
        (27.0, -56.0, 28.0, -18.0, 10.9, -1.00),
        (35.0, -63.0, 38.0, 1.0, 13.8, -0.50),
    ],
    "wing_root_pole": (19.5, -44.0, 23.0),
    "wing_hand_leading": [
        (181.0, -107.0, 13.0),
        (202.0, -105.0, 12.3),
        (225.0, -100.0, 11.3),
        (250.0, -92.0, 10.0),
        (279.0, -80.0, 8.2),
        (313.0, -63.0, 5.7),
        (360.0, -27.0, 1.9),
    ],
    "wing_hand_trailing": [
        [
            (228.6, -5.35), (235.15, -3.98),
            (237.67, -4.08), (239.10, -5.06),
            (239.24, -6.75), (238.0, -10.2),
        ],
        [
            (249.5, -4.15), (256.70, -2.24),
            (259.16, -2.12), (260.83, -3.05),
            (261.04, -4.83), (259.6, -9.4),
        ],
        [
            (271.9, -2.16), (279.30, -0.95),
            (282.00, -0.91), (283.68, -1.88),
            (283.94, -3.86), (282.5, -8.9),
        ],
        [
            (295.7, -1.23), (304.40, -0.70),
            (307.70, -1.03), (309.62, -2.18),
            (309.89, -4.37), (308.2, -10.1),
        ],
        [
            (322.9, -3.75), (332.00, -4.42),
            (335.56, -5.13), (337.33, -6.65),
            (337.60, -9.05), (336.2, -15.4),
        ],
        [
            (348.5, -11.65), (357.20, -14.55),
            (360.62, -15.92), (363.10, -17.62),
            (364.52, -19.65), (365.0, -22.0),
        ],
    ],
    "wing_hand_fractions": (0.39, 0.720, 0.805, 0.875, 0.940, 1.0),
    "wing_section": [
        (0.000, 0.000, 0.0),
        (0.052, 0.820, 1.0),
        (0.210, 1.000, 1.0),
        (0.505, 0.700, 1.0),
        (0.810, 0.340, 1.0),
        (1.000, 0.145, 1.0),
        (1.000, -0.145, -1.0),
        (0.565, -0.515, -1.0),
        (0.220, -0.975, -1.0),
        (0.050, -0.820, -1.0),
    ],
    "wing_camber": 4.85,
    "trailing_thickness": 1.9,

    "folded_quills": [
        (99.0, 6.00, 29.5, 0.22, 2.30),
        (113.0, 4.75, 27.0, 0.78, 2.65),
        (127.0, 3.45, 24.1, 1.31, 2.70),
        (142.0, 1.76, 20.8, 1.63, 2.55),
        (157.0, 0.08, 17.4, 1.74, 2.30),
        (174.0, -1.75, 12.0, 1.52, 1.93),
        (189.0, -3.20, 5.85, 1.07, 1.48),
        (201.0, -3.88, -1.65, 0.34, 0.92),
    ],
    "fold_crossing": 0.76,
    "fold_section": [
        (0.000, -0.12),
        (0.190, 0.60),
        (0.480, 1.00),
        (0.790, 0.68),
        (1.000, -0.10),
        (0.720, -1.00),
        (0.260, -1.00),
    ],

    # Start Y, end Y, initial angle, terminal angle, bow,
    # vane width, pale inner vane width, longitudinal asymmetry.
    "flight_scapulars": [
        (-77.0, 123.0, 0.105, 0.320, 0.026, 12.6, 3.45, -0.013),
        (-76.0, 110.0, 0.190, 0.495, 0.062, 13.0, 3.65, 0.018),
        (-73.0, 97.0, 0.297, 0.656, 0.094, 13.4, 3.80, -0.012),
        (-70.0, 83.0, 0.397, 0.818, 0.117, 13.2, 3.70, 0.017),
        (-65.0, 66.0, 0.511, 0.982, 0.135, 12.9, 3.55, -0.015),
        (-57.0, 46.0, 0.638, 1.105, 0.147, 12.4, 3.40, 0.015),
    ],
    "sitting_scapulars": [
        (-30.5, 95.0, 0.026, 0.565, -0.016, 13.7, 4.03, -0.017),
        (-43.0, 108.5, 0.063, 0.795, 0.046, 14.2, 4.26, 0.012),
        (-54.0, 118.0, 0.120, 1.035, 0.112, 15.1, 4.54, -0.014),
        (-59.0, 102.0, 0.202, 1.228, 0.140, 15.8, 4.85, 0.018),
        (-52.5, 73.0, 0.302, 1.397, 0.134, 15.4, 4.72, -0.014),
        (-45.0, 41.0, 0.405, 1.485, 0.077, 14.9, 4.52, 0.012),
    ],
    "scapular_lift": 1.52,
    "scapular_starts": (0.171, 0.096, 0.204, 0.112, 0.231, 0.148),
    "scapular_start_lengths": (19.0, 23.0, 17.0, 25.0, 18.0, 21.0),

    "markings": {
        "eye_patch": (8.10, 6.70, -0.50, 4.30),
        "fore_green": (-182.60, 40.20, 4.1, 3.30),
        "bill_green": (-190.15, 38.52, 4.35, 3.25),
        "chin": (-194.5, 0.47, 0.83),
        "flight_collar": (-124.0, -91.5),
        "sitting_collar": (56.4, 88.4),
        "spot_flight": (-64.0, -12.0, 3.98, 3.94),
        "spot_sitting": (-98.0, 2.65, 4.05, 3.93),
        "head_pitch": 5.3,
        "body_pitch": 9.40,
        "head_width": 4.3,
        "body_width": 11.6,
        "rump": 110.0,
        "speculum": 0.535,
        "white_edge": 0.910,
        "hand": 8.05,
        "scapular_border": 1.15,
        "scapular_shadow": 1.40,
        "scapular_shaft": 0.78,
        "belly_transition": 40.0,
        "belly_angle": 2.70,
        "belly_ends": (-37.5, 79.5),
        "breast_transition": 40.0,
        "feather_widths": (9.0, 14.0),
        "feather_lengths": (10.5, 17.0),
        "feather_contrast": 0.100,
        "down_contrast": 0.085,
    },

    "colors": {
        "white": (229, 228, 222),
        "white_base": (219, 220, 215),
        "cream": (228, 224, 211),
        "ivory": (213, 213, 205),
        "silver": (202, 208, 206),
        "white_shade": (180, 186, 184),
        "head_white": (225, 224, 218),
        "head_cool": (184, 192, 194),
        "head_silk": (204, 210, 208),
        "cheek_cream": (227, 220, 201),
        "cheek_shadow": (174, 184, 185),
        "down_cream": (229, 224, 210),
        "down_grey": (187, 194, 194),
        "fore_olive": (116, 134, 92),
        "fore_silver": (156, 170, 136),
        "moss": (46, 60, 42),
        "moss_lower": (23, 30, 26),
        "moss_light": (84, 98, 66),
        "moss_black": (25, 29, 27),
        "black": (30, 28, 27),
        "throat": (27, 28, 30),
        "collar": (25, 31, 39),
        "navy": (29, 41, 55),
        "navy_sheen": (46, 64, 79),
        "collar_edge": (53, 78, 96),
        "speculum": (32, 52, 72),
        "blue_edge": (56, 72, 84),
        "shaft": (143, 150, 149),
        "scapular_base": (29, 38, 49),
        "scapular_blue": (33, 46, 60),
        "scapular_edge": (39, 51, 63),
        "scapular_white": (225, 224, 218),
        "folded_dark": (28, 39, 51),
        "folded_blue": (32, 46, 61),
        "rump": (34, 33, 33),
        "tail": (38, 34, 31),
        "tail_edge": (79, 69, 57),
        "primary": (49, 45, 42),
        "primary_tip": (37, 34, 33),
        "primary_edge": (84, 75, 65),
        "underwing": (139, 142, 139),
        "under_tip": (98, 101, 100),
        "shoulder_cream": (226, 214, 190),
        "flank_cream": (228, 218, 195),
        "light_flank": (227, 214, 188),
        "pale_buff": (225, 198, 159),
        "flank": (222, 188, 142),
        "buff": (218, 181, 137),
        "breast": (220, 169, 116),
        "warm_buff": (210, 150, 94),
        "orange_buff": (203, 134, 78),
        "cinnamon": (181, 111, 65),
        "chestnut": (132, 77, 50),
        "belly": (83, 52, 39),
        "bill": (98, 116, 130),
        "bill_top": (119, 135, 145),
        "bill_side": (78, 95, 109),
        "bill_lower": (70, 84, 96),
        "bill_nail": (82, 96, 106),
        "bill_nail_tip": (71, 83, 93),
        "bill_line": (40, 48, 55),
        "nostril": (34, 40, 46),
        "iris": (46, 26, 16),
        "iris_inner": (29, 18, 13),
        "pupil": (11, 10, 9),
        "eye_rim": (23, 19, 17),
        "eye_lid": (34, 27, 23),
        "eye_patch": (28, 27, 27),
        "eye_glint": (205, 214, 218),
        "feet": (50, 45, 40),
        "foot_edge": (71, 61, 53),
    },
}


S = SPECIES
P = S["markings"]
U = S["unit"]
V = mathutils.Vector
TAU = 2.0 * math.pi
MATERIALS = {}

random.seed(S["seed"])


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gaussian(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def safe_unit(v, fallback):
    if v.length_squared > 1.0e-14:
        return v.normalized()
    return V(fallback).normalized()


def rgb(name):
    def linear(c):
        c /= 255.0
        if c <= 0.04045:
            return c / 12.92
        return ((c + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in S["colors"][name]) + (1.0,)


# ---------------------------------------------------------------------------
# Closed meshes and anatomical coordinates.
# ---------------------------------------------------------------------------

class Geometry:
    def __init__(self):
        self.vertices = []
        self.form = []
        self.flow = []
        self.extra = []
        self.tract = []
        self.brush = []
        self.guides = []
        self.faces = []
        self.materials = []
        self.detail = []
        self.guided_faces = []

    def vertex(self, co, form, flow, extra=(0.0, 20.0, 0.0),
               guide=None, tract=(0.0, 0.0, 0.0),
               brush=(0.0, 0.0, 0.0)):
        index = len(self.vertices)

        self.vertices.append(tuple(float(v) for v in co))
        self.form.append(tuple(float(v) for v in form))
        self.flow.append(tuple(float(v) for v in flow))
        self.extra.append(tuple(float(v) for v in extra))
        self.tract.append(tuple(float(v) for v in tract))
        self.brush.append(tuple(float(v) for v in brush))

        if guide is not None:
            normal = V(guide)
            guide = (
                tuple(normal.normalized())
                if normal.length_squared > 1.0e-14 else None
            )

        self.guides.append(guide)
        return index

    def set_guide(self, index, normal):
        if normal.length_squared > 1.0e-14:
            self.guides[index] = tuple(normal.normalized())

    def face(self, ids, material, detail=0.2, guided=False):
        assert len(ids) >= 3
        assert len(set(ids)) == len(ids)

        self.faces.append(tuple(ids))
        self.materials.append(material)
        self.detail.append(float(detail))
        self.guided_faces.append(bool(guided))

    def bridge(self, a, b, material, detail=0.2, guided=False):
        assert len(a) == len(b)

        for i in range(len(a)):
            j = (i + 1) % len(a)

            d = detail(i, j) if callable(detail) else detail
            use = guided(i, j) if callable(guided) else guided

            self.face((a[i], a[j], b[j], b[i]), material, d, use)

    def bridge_different(self, a, b, material, detail=0.2,
                         guided=False, angles_a=None, angles_b=None):
        na, nb = len(a), len(b)

        if angles_a is None:
            angles_a = [TAU * i / na for i in range(na)]

        if angles_b is None:
            angles_b = [TAU * i / nb for i in range(nb)]

        i = 0
        j = 0

        while i < na or j < nb:
            aa = (
                angles_a[i + 1] if i + 1 < na
                else TAU if i < na else 100.0
            )
            ab = (
                angles_b[j + 1] if j + 1 < nb
                else TAU if j < nb else 100.0
            )

            ai = a[i % na]
            bj = b[j % nb]

            d = detail(i % na, j % nb) if callable(detail) else detail

            if abs(aa - ab) < 1.0e-7:
                self.face(
                    (ai, a[(i + 1) % na], b[(j + 1) % nb], bj),
                    material, d, guided
                )
                i += 1
                j += 1

            elif aa < ab:
                self.face(
                    (ai, a[(i + 1) % na], bj),
                    material, d, guided
                )
                i += 1

            else:
                self.face(
                    (ai, b[(j + 1) % nb], bj),
                    material, d, guided
                )
                j += 1

    def open_strip(self, a, b, material, detail=0.45, guided=False):
        na = len(a) - 1
        nb = len(b) - 1

        i = 0
        j = 0

        while i < na or j < nb:
            aa = (i + 1) / na if i < na else 10.0
            bb = (j + 1) / nb if j < nb else 10.0

            if abs(aa - bb) < 1.0e-8:
                self.face(
                    (a[i], a[i + 1], b[j + 1], b[j]),
                    material, detail, guided
                )
                i += 1
                j += 1

            elif aa < bb:
                self.face(
                    (a[i], a[i + 1], b[j]),
                    material, detail, guided
                )
                i += 1

            else:
                self.face(
                    (a[i], b[j + 1], b[j]),
                    material, detail, guided
                )
                j += 1

    def fan(self, ring, pole, material, detail=0.2, guided=False):
        for i in range(len(ring)):
            j = (i + 1) % len(ring)

            use = guided(i, j) if callable(guided) else guided

            self.face(
                (pole, ring[i], ring[j]),
                material, detail, use
            )

    def orient_closed_shells(self):
        edges = {}
        adjacency = [[] for _ in self.faces]

        for fi, face in enumerate(self.faces):
            for j, a in enumerate(face):
                b = face[(j + 1) % len(face)]
                key = (min(a, b), max(a, b))

                edges.setdefault(key, []).append(
                    (fi, 1 if a < b else -1)
                )

        for edge, uses in edges.items():
            assert len(uses) == 2, "Nonmanifold edge %s" % (edge,)

            (a, da), (b, db) = uses
            relation = -da * db

            adjacency[a].append((b, relation))
            adjacency[b].append((a, relation))

        points = [V(p) for p in self.vertices]
        signs = [0] * len(self.faces)

        for start in range(len(self.faces)):
            if signs[start]:
                continue

            stack = [start]
            signs[start] = 1
            component = []

            while stack:
                fi = stack.pop()
                component.append(fi)

                for other, relation in adjacency[fi]:
                    expected = signs[fi] * relation

                    if not signs[other]:
                        signs[other] = expected
                        stack.append(other)
                    else:
                        assert signs[other] == expected

            reference = points[self.faces[start][0]]
            volume = 0.0

            for fi in component:
                face = self.faces[fi]
                a = points[face[0]] - reference

                for j in range(1, len(face) - 1):
                    b = points[face[j]] - reference
                    c = points[face[j + 1]] - reference
                    volume += signs[fi] * a.dot(b.cross(c))

            assert abs(volume) > 1.0e-8

            if volume < 0:
                for fi in component:
                    signs[fi] *= -1

        for fi, sign in enumerate(signs):
            if sign < 0:
                self.faces[fi] = tuple(reversed(self.faces[fi]))

    def finish(self, name, origin=(0.0, 0.0, 0.0),
               location=(0.0, 0.0, 0.0)):
        self.orient_closed_shells()

        mesh = bpy.data.meshes.new(name + "_Mesh")

        points = [
            tuple((v[k] - origin[k]) * U for k in range(3))
            for v in self.vertices
        ]

        mesh.from_pydata(points, [], self.faces)
        mesh.update()

        keys = list(dict.fromkeys(self.materials))
        slots = {key: i for i, key in enumerate(keys)}

        for key in keys:
            mesh.materials.append(MATERIALS[key])

        for polygon, key in zip(mesh.polygons, self.materials):
            polygon.material_index = slots[key]
            polygon.use_smooth = True

        for name_attr, values in (
            ("bird_form", self.form),
            ("bird_flow", self.flow),
            ("bird_extra", self.extra),
            ("bird_tract", self.tract),
            ("bird_space", self.vertices),
            ("bird_brush", self.brush),
        ):
            attr = mesh.attributes.new(
                name_attr, 'FLOAT_VECTOR', 'POINT'
            )

            attr.data.foreach_set(
                "vector", [c for p in values for c in p]
            )

        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        detail.data.foreach_set("value", self.detail)

        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)

        assert all(e.is_manifold for e in bm.edges)
        assert all(e.is_contiguous for e in bm.edges)
        assert all(len(v.link_faces) > 0 for v in bm.verts)

        bm.free()

        if any(self.guided_faces):
            normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

            for polygon in mesh.polygons:
                if not self.guided_faces[polygon.index]:
                    continue

                pn = polygon.normal

                for li in polygon.loop_indices:
                    vi = mesh.loops[li].vertex_index
                    guide = self.guides[vi]

                    if guide is not None and V(guide).dot(pn) > 0.005:
                        normals[li] = guide

            mesh.normals_split_custom_set(normals)

        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = location

        return obj


# ---------------------------------------------------------------------------
# Continuous anatomical loft.
# ---------------------------------------------------------------------------

def profile_rows(seated):
    replacements = {
        row[0]: row[1:] for row in S["sitting_profile"]
    }

    rows = []
    previous = None
    travel = 23.0 / P["head_pitch"]

    for q, width, top, bottom in S["body_profile"]:
        if seated:
            ty, tz, by, bz, width = replacements[q]
        else:
            ty, tz, by, bz = q, top, q, bottom

        if previous is not None:
            ay, az, cy, cz = previous

            dorsal = math.hypot(ty - ay, tz - az)
            ventral = math.hypot(by - cy, bz - cz)

            pitch = lerp(
                P["head_pitch"], P["body_pitch"],
                smooth(-138.0, -82.0, q)
            )

            travel += (dorsal + ventral) * 0.5 / pitch

        rows.append((q, width, ty, tz, by, bz, travel))
        previous = (ty, tz, by, bz)

    return rows


def mantle_axis(y, seated):
    if seated:
        rear = max(0.0, y - 30.0)
        front = max(0.0, -y - 33.0)

        return (
            7.0 + 0.00230 * rear * rear +
            0.0021 * front * front
        )

    front = max(0.0, -y - 28.0)

    return 1.55 + 0.00160 * front * front


def scapular_sample(y, angle, radius, definition):
    y0, y1, a0, a1, bow, full_width, stripe_width, twist = definition

    if y <= y0 or y >= y1:
        return 0.0

    u = clamp((y - y0) / (y1 - y0))
    arch = 4.0 * u * (1.0 - u)

    curve = a0 + (a1 - a0) * u + bow * arch
    curve += twist * arch * (2.0 * u - 1.0)

    derivative = a1 - a0 + bow * (4.0 - 8.0 * u)

    derivative += twist * (
        (4.0 - 8.0 * u) * (2.0 * u - 1.0) + 2.0 * arch
    )

    slope = derivative * radius / (y1 - y0)

    distance = (
        (angle - curve) * radius /
        math.sqrt(1.0 + slope * slope)
    )

    growth = smooth(0.0, 0.20, u)
    decline = clamp((u - 0.45) / 0.55)
    taper = 1.0 - decline * (0.60 + 0.40 * decline)

    half_width = 0.5 * full_width * growth * taper

    coverage = smooth(
        half_width + 3.0,
        max(0.0, half_width - 2.0),
        abs(distance)
    )

    coverage *= smooth(0.0, 1.1, half_width)
    coverage *= smooth(0.02, 0.20, u)
    coverage *= smooth(1.0, 0.91, u)

    roll = gaussian(
        distance, 0.20 * half_width, half_width + 1.9
    )

    return coverage * (0.57 + 0.43 * roll) * (
        0.58 + 0.42 * smooth(0.32, 0.73, u)
    )


def body_surface(row, angle, seated):
    q, width, ty, tz, by, bz, travel = row

    sn = math.sin(angle)
    cs = math.cos(angle)
    a = abs(math.atan2(sn, cs))

    head = 1.0 - smooth(-144.0, -112.0, q)
    squareness = S["head_square"] * head

    sx = sn * (1.0 + squareness * cs * cs)
    cz = cs * (1.0 + squareness * sn * sn)

    if seated:
        hull = smooth(-101.0, -44.0, q)
        hull *= 1.0 - smooth(94.0, 141.0, q)

        cz -= 0.165 * hull * sn * sn
        sx *= 1.0 + 0.049 * hull * cs * cs

    x = width * sx
    y = lerp(ty, by, 0.5 * (1.0 - cz))
    z = lerp(tz, bz, 0.5 * (1.0 - cz))

    cheek = gaussian(q, -156.0, 20.5)
    cheek *= gaussian(a, 1.79, 0.70)

    x += S["cheek_fullness"] * sn * cheek
    z -= 0.30 * cheek

    throat = gaussian(q, -119.0, 23.0)
    throat *= gaussian(a, 1.65, 0.84)

    x += sn * throat * (0.86 if seated else 0.63)

    if seated:
        mantle = smooth(-77.0, -36.0, q)
        mantle *= 1.0 - smooth(102.0, 141.0, q)

        x += sn * 1.06 * mantle * gaussian(a, 0.94, 0.74)
        z += 0.55 * mantle * gaussian(a, 0.57, 0.72)

        if -80.0 < y < 133.0 and a < 2.10:
            axis = mantle_axis(y, True)
            vertical = z - axis
            radius = clamp(math.hypot(x, vertical), 20.0, 79.0)
            polar = math.atan2(abs(x), vertical)

            lift = max(
                scapular_sample(y, polar, radius, definition)
                for definition in S["sitting_scapulars"]
            )

            lift *= S["scapular_lift"]
            lift *= smooth(-76.0, -38.0, q)
            lift *= 1.0 - smooth(120.0, 141.0, q)

            x += math.copysign(math.sin(polar) * lift, x)
            z += math.cos(polar) * lift

        ruffle = (
            0.38 * gaussian(q, -25.0, 11.2) +
            0.52 * gaussian(q, 27.0, 12.1) +
            0.43 * gaussian(q, 78.0, 10.0)
        )

        ruffle *= gaussian(a, 1.60, 0.40)
        ruffle *= 0.89 + 0.11 * math.sin(q * 0.16 + sn)

        x += sn * ruffle
        z += 0.16 * ruffle

        covert_lift = gaussian(q, 112.0, 13.1)
        covert_lift *= gaussian(a, 0.65, 0.48)

        x += sn * 0.34 * covert_lift
        z += 0.38 * covert_lift

    else:
        shoulder = gaussian(q, -49.0, 37.0)
        shoulder *= gaussian(a, 1.075, 0.545)

        x += 3.30 * sn * shoulder
        z += 2.42 * shoulder

        fairing = gaussian(q, -71.5, 22.0)
        fairing *= gaussian(a, 1.16, 0.42)

        x += 1.36 * sn * fairing
        z += 0.68 * fairing

        ruffle = (
            0.49 * gaussian(q, -25.0, 10.5) +
            0.53 * gaussian(q, 43.0, 11.6) +
            0.76 * gaussian(q, 110.5, 12.2)
        )

        x += sn * ruffle * gaussian(a, 1.48, 0.45)
        z += 0.72 * ruffle * gaussian(a, 0.56, 0.45)

    return V((x, y, z)), (y, q, z), (travel, sn, cs)


def tract_coordinates(rows, row_index, angle, seated):
    q, width, ty, tz, by, bz, travel = rows[row_index]

    sn = math.sin(angle)
    cs = math.cos(angle)
    a = abs(math.atan2(sn, cs))

    blend = smooth(-139.0, -78.0, q)

    pitch = lerp(
        P["head_width"], P["body_width"], blend
    )

    radius = 0.51 * width
    radius += 0.245 * math.hypot(ty - by, tz - bz)
    radius = max(12.0, radius)

    scale = lerp(5.90, radius / pitch, 0.82)

    longitudinal = 23.0 / P["head_pitch"]

    previous = body_surface(rows[0], angle, seated)[0]

    for k in range(1, row_index + 1):
        current = body_surface(rows[k], angle, seated)[0]

        middle_q = 0.5 * (
            rows[k - 1][0] + rows[k][0]
        )

        local_pitch = lerp(
            P["head_pitch"], P["body_pitch"],
            smooth(-139.0, -78.0, middle_q)
        )

        longitudinal += (
            current - previous
        ).length / local_pitch

        previous = current

    # A common longitudinal reference prevents the tilted sitting
    # sections from stretching the contour feathers down the flank.
    longitudinal = lerp(
        longitudinal, travel, blend * 0.63
    )

    longitudinal += 0.16 * math.sin(a * 1.18) * blend

    # Feathers grow longer from the breast to the tail.
    longitudinal -= 5.0e-5 * max(0.0, q + 60.0) ** 2

    transverse = (a - math.pi * 0.5) * scale
    transverse += math.pi * 0.5 * 5.25

    transverse += (
        0.16 * math.sin(travel * 0.30) * math.sin(a)
    )

    transverse += 0.12 * sn * math.sin(a)

    if seated:
        hull = smooth(-94.0, -46.0, q)
        hull *= 1.0 - smooth(96.0, 141.0, q)

        p = previous

        local_axis = (
            6.5 + 0.0017 * max(0.0, p.y - 30.0) ** 2
        )

        polar = math.atan2(
            abs(p.x), p.z - local_axis
        )

        transverse_hull = (
            (polar - math.pi * 0.5) * 4.84 +
            math.pi * 0.5 * 5.25
        )

        transverse_hull += (
            0.10 * math.sin(p.y * 0.036 + 0.4) +
            0.12 * sn
        )

        transverse = lerp(
            transverse, transverse_hull, hull * 0.62
        )

    return longitudinal, transverse, scale


def bill_section(station, angle, seated):
    q, width, top, bottom, seam, sweep, lower_sweep = station

    sn = math.sin(angle)
    cs = math.cos(angle)

    dy, dz = S["head_offset"] if seated else (0.0, 0.0)

    face = smooth(-197.5, -177.0, q)
    bill = 1.0 - smooth(-199.0, -188.5, q)

    square = lerp(0.210, 0.168, face)
    rounding = lerp(0.154, 0.168, face)

    x = width * sn * (1.0 + square * cs * cs)

    lip = gaussian(cs, 0.095, 0.34)
    lower = smooth(0.025, -0.70, cs)

    x += sn * bill * (
        S["bill_overhang"] * lip - 0.41 * lower
    )

    if cs >= 0.0:
        z = seam + (top - seam) * cs * (
            1.0 + rounding * sn * sn
        )
    else:
        z = seam + (seam - bottom) * cs * (
            1.0 + lerp(0.105, 0.168, face) * sn * sn
        )

    droop = S["bill_droop"] * sn * sn * bill
    droop *= 0.34 + 0.66 * gaussian(q, -220.0, 8.6)
    droop *= 0.69 + 0.31 * lip

    z -= droop

    y = q + sweep * sn * sn
    y += lower_sweep * max(0.0, -cs) ** 2
    y += 0.25 * gaussian(q, -195.0, 5.6) * sn ** 4

    return V((x, y + dy, z + dz)), sn, cs, z - seam + droop


def sample_angular(values, angles, angle):
    angle %= TAU
    n = len(angles)

    for i in range(n):
        next_angle = angles[i + 1] if i + 1 < n else TAU

        if angle <= next_angle + 1.0e-10:
            t = clamp(
                (angle - angles[i]) /
                (next_angle - angles[i])
            )

            return V(values[i]).lerp(
                V(values[(i + 1) % n]), t
            )

    return V(values[0])


def set_skin_normals(g, rings, angle_sets, tip):
    positions = [
        [V(g.vertices[k]) for k in ring] for ring in rings
    ]

    fields = []

    for k, ring in enumerate(rings):
        angles = angle_sets[k]
        n = len(ring)
        normals = []

        for i, vi in enumerate(ring):
            angle = angles[i]
            p = positions[k][i]

            pa = positions[k][(i - 1) % n]
            pb = positions[k][(i + 1) % n]

            angular = (
                safe_unit(p - pa, (1.0, 0.0, 0.0)) +
                safe_unit(pb - p, (1.0, 0.0, 0.0))
            )

            if k:
                before = sample_angular(
                    positions[k - 1], angle_sets[k - 1], angle
                )
            else:
                before = V(g.vertices[tip])

            if k + 1 < len(rings):
                after = sample_angular(
                    positions[k + 1], angle_sets[k + 1], angle
                )
            else:
                after = p + (p - before)

            along = (
                safe_unit(p - before, (0.0, 1.0, 0.0)) +
                safe_unit(after - p, (0.0, 1.0, 0.0))
            )

            normal = safe_unit(
                angular.cross(along),
                (math.sin(angle), 0.0, math.cos(angle))
            )

            normals.append(normal)

        fields.append(normals)

    for k, ring in enumerate(rings):
        n = len(ring)

        for i, vi in enumerate(ring):
            angle = angle_sets[k][i]
            normal = fields[k][i]

            if 4 <= k <= 29:
                adjacent = (
                    fields[k][(i - 1) % n] +
                    fields[k][(i + 1) % n]
                )

                normal = normal * 0.78 + adjacent * 0.11

                if 0 < k < len(rings) - 1:
                    before = sample_angular(
                        fields[k - 1], angle_sets[k - 1], angle
                    )

                    after = sample_angular(
                        fields[k + 1], angle_sets[k + 1], angle
                    )

                    throat = smooth(
                        1.83, 2.85,
                        abs(math.atan2(
                            math.sin(angle), math.cos(angle)
                        ))
                    )

                    weight = 0.115 if 13 <= k <= 25 else 0.085

                    if 10 <= k <= 24:
                        weight += 0.064 * throat

                    normal = normal * (1.0 - 2.0 * weight)
                    normal += (before + after) * weight

            g.set_guide(vi, normal)

    g.set_guide(tip, V((0.0, -1.0, -0.045)))


# ---------------------------------------------------------------------------
# Integrated eight-point nape brush.
# ---------------------------------------------------------------------------

def integrated_nape(g, ring_a, ring_b, row_a, row_b,
                    tract_a, tract_b, seated, material):
    spec = S["tuft"]

    n = len(ring_a)
    assert n == len(ring_b)

    front = [ring_a[i % n] for i in range(-2, 3)]
    rear = [ring_b[i % n] for i in range(-2, 3)]

    for i in range(n):
        if i in (n - 2, n - 1, 0, 1):
            continue

        j = (i + 1) % n

        g.face(
            (ring_a[i], ring_a[j], ring_b[j], ring_b[i]),
            material, 0.45, True
        )

    tangent = V((
        0.0,
        row_b[2] - row_a[2],
        row_b[3] - row_a[3],
    )).normalized()

    outward = V((0.0, -tangent.z, tangent.y)).normalized()

    arc_length = math.hypot(
        row_b[2] - row_a[2],
        row_b[3] - row_a[3]
    )

    def interpolate_row(u):
        return tuple(
            lerp(row_a[k], row_b[k], u)
            for k in range(len(row_a))
        )

    def angle_for_x(row, desired):
        lo = 0.0
        hi = 0.70

        for _ in range(20):
            mid = (lo + hi) * 0.5
            actual = body_surface(row, mid, seated)[0].x

            if actual < abs(desired):
                lo = mid
            else:
                hi = mid

        return math.copysign(
            (lo + hi) * 0.5, desired
        )

    def make_brush_row(stage):
        row_ids = []

        for j, fraction in enumerate(spec["tip_spacing"]):
            is_tip = bool(j % 2)
            tuft_index = min(7, j // 2)
            envelope = 1.0 - abs(fraction) ** 3.8

            if stage == 0:
                u = 0.215 + 0.022 * math.sin(j * 1.73)

                lift = envelope * (
                    0.93 + 0.23 * math.sin(j * 1.16)
                )

            elif stage == 1:
                u = 0.472 + 0.026 * math.cos(j * 1.31)

                lift = envelope * (
                    2.05 + (0.40 if is_tip else -0.25) +
                    0.20 * math.sin(j * 1.37)
                )

            else:
                if is_tip:
                    u = spec["tip_lengths"][tuft_index]
                    lift = spec["tip_heights"][tuft_index]
                    lift *= 0.73 + 0.27 * envelope
                else:
                    u = 0.682 + 0.027 * math.sin(j * 1.57)

                    lift = envelope * (
                        1.45 + 0.25 * math.cos(j * 1.37)
                    )

            if j in (0, 16):
                u = (0.21, 0.46, 0.74)[stage]
                lift = 0.12

            row = interpolate_row(u)

            desired_x = fraction * spec["half_width"]
            desired_x *= 0.94 + stage * 0.03

            angle = angle_for_x(row, desired_x)
            p, form, flow = body_surface(row, angle, seated)

            lateral_normal = V((
                0.11 * fraction, outward.y, outward.z
            )).normalized()

            p += lateral_normal * lift

            if stage == 2 and is_tip:
                p += tangent * (
                    0.22 + 0.16 * math.sin(j)
                )

            q = row[0]
            sn = math.sin(angle)
            cs = math.cos(angle)

            scale = lerp(tract_a[2], tract_b[2], u)

            tract = (
                lerp(tract_a[0], tract_b[0], u),
                (abs(angle) - math.pi * 0.5) * scale +
                math.pi * 0.5 * 5.25,
                scale
            )

            level = (0.47, 0.90, 1.0)[stage]

            if j in (0, 16):
                level *= 0.15

            row_ids.append(g.vertex(
                p,
                (p.y, q, p.z),
                (flow[0], sn, cs),
                (p.x, 70.0, 0.0),
                tract=tract,
                brush=(
                    level,
                    u * arc_length,
                    fraction * spec["half_width"]
                )
            ))

        return row_ids

    first = make_brush_row(0)
    middle = make_brush_row(1)
    tips = make_brush_row(2)

    g.open_strip(front, first, material, 0.45)
    g.open_strip(first, middle, material, 0.45)

    for j in range(len(middle) - 1):
        if j % 2 == 0:
            g.face(
                (middle[j], middle[j + 1], tips[j]),
                material, 0.45
            )

            g.face(
                (middle[j + 1], tips[j + 1], tips[j]),
                material, 0.45
            )

        else:
            g.face(
                (middle[j], middle[j + 1], tips[j + 1]),
                material, 0.45
            )

            g.face(
                (middle[j], tips[j + 1], tips[j]),
                material, 0.45
            )

    g.open_strip(tips, rear, material, 0.45)

    for endpoint in (0, -1):
        a = front[endpoint]
        b = first[endpoint]
        c = middle[endpoint]
        d = tips[endpoint]
        e = rear[endpoint]

        g.face((a, b, c), material, 0.45)
        g.face((a, c, e), material, 0.45)
        g.face((c, d, e), material, 0.45)


# ---------------------------------------------------------------------------
# Closed tail with separate rectrix ends.
# ---------------------------------------------------------------------------

def tail_sample(j, count, seated):
    if seated:
        n = S["sitting_tail_count"]
        widths = S["sitting_tail_widths"]
        offsets = S["sitting_tail_offsets"]
        clefts = S["sitting_tail_clefts"]
        sweep = S["sitting_tail_sweep"]
        subdivisions = 4
    else:
        n = S["tail_count"]
        widths = S["tail_widths"]
        offsets = S["tail_tip_offsets"]
        clefts = S["tail_clefts"]
        sweep = S["tail_sweep"]
        subdivisions = 3

    if j == count - 1:
        feather = n - 1
        phase = 1.0
    else:
        feather = min(n - 1, j // subdivisions)
        phase = (j % subdivisions) / subdivisions

    fraction = (
        sum(widths[:feather]) + phase * widths[feather]
    ) / sum(widths)

    span = 2.0 * fraction - 1.0

    if j % subdivisions == 0:
        cleft = min(n, j // subdivisions)
        left = max(0, cleft - 1)
        right = min(n - 1, cleft)

        setback = (
            clefts[cleft] +
            0.5 * (offsets[left] + offsets[right])
        )

    elif seated:
        lateral = abs(2.0 * phase - 1.0)

        setback = (
            offsets[feather] + 2.25 * lateral ** 1.85
        )

        setback += (
            0.15 * math.sin(feather * 1.72) *
            (phase - 0.5)
        )

    else:
        asymmetry = 0.17 * math.sin(feather * 2.13)

        setback = offsets[feather] + 0.22
        setback += asymmetry if phase > 0.5 else -asymmetry

    distance = sweep * abs(span) ** (
        1.82 if seated else 1.72
    )

    distance += setback

    return span, feather + phase, distance, feather, phase


def add_tail(g, last_ring, rows, seated, material):
    previous = last_ring
    tail_travel = rows[-1][-1]

    sections = S["sitting_tail"] if seated else S["tail"]

    feather_count = (
        S["sitting_tail_count"] if seated else S["tail_count"]
    )

    end_count = sections[-1][-1]

    end_samples = [
        tail_sample(j, end_count, seated)
        for j in range(end_count)
    ]

    nearest_tip = min(
        sample[2] for sample in end_samples
    )

    final_upper = []
    final_lower = []

    for k, (q, width, zc, depth, count) in enumerate(sections):
        upper = []
        lower = []

        for j in range(count):
            s = -1.0 + 2.0 * j / (count - 1)

            span = lerp(
                math.sin(s * math.pi * 0.5),
                s, (0.68, 0.86, 1.0)[k]
            )

            feather_coordinate = (
                (span + 1.0) * feather_count * 0.5
            )

            tip_lift = 0.0

            if k == 2:
                span, feather_coordinate, distance, feather, phase = (
                    end_samples[j]
                )

                s = span
                y = q - distance + nearest_tip

                tip_lift = 0.23 * math.sin(math.pi * phase)
                tip_lift += 0.14 * math.sin(feather * 1.35)

            else:
                y = q - (2.1 + 3.0 * k) * s * s

            x = width * span

            centre_height = (
                zc + 1.68 * (1.0 - s * s)
            )

            if seated:
                centre_height -= (
                    (q - y) * S["sitting_tail_slope"]
                )

            centre_height += tip_lift

            for is_upper, destination in ((True, upper), (False, lower)):
                sign = 1.0 if is_upper else -1.0

                zz = centre_height + sign * depth * (
                    1.0 - 0.245 * s * s
                )

                sn = 0.98 * s

                cs = sign * math.sqrt(
                    max(0.0, 1.0 - sn * sn)
                )

                travel = tail_travel + (
                    q - 141.0
                ) / P["body_pitch"]

                slope = (
                    (0.08, -0.145, -0.251)[k]
                    if seated else 0.018
                )

                guide = V((
                    0.12 * s, slope * sign, sign
                )).normalized()

                destination.append(g.vertex(
                    (x, y, zz),
                    (y, q, zz),
                    (travel, sn, cs),
                    (x, 100.0, 0.0),
                    guide,
                    (travel, feather_coordinate, 1.0)
                ))

        mid = count // 2

        ring = (
            upper[mid:] +
            list(reversed(lower)) +
            upper[:mid]
        )

        g.bridge_different(
            previous, ring, material, 0.2, True
        )

        previous = ring
        final_upper = upper
        final_lower = lower

    for j in range(len(final_upper) - 1):
        g.face((
            final_upper[j],
            final_upper[j + 1],
            final_lower[j + 1],
            final_lower[j],
        ), material)


def add_trunk(g, seated):
    rows = profile_rows(seated)
    material = "seated" if seated else "flight"

    dy, dz = S["head_offset"] if seated else (0.0, 0.0)

    rings = []
    angle_sets = []

    qtip, ztip = S["bill_tip"]

    tip = g.vertex(
        (0.0, qtip + dy, ztip + dz),
        (qtip + dy, qtip, ztip + dz),
        (-7.0, 0.0, 0.0),
        (0.0, qtip - S["bill_boundary"], 0.0),
        tract=(-7.0, 0.0, 5.90)
    )

    stations = S["bill"] + S["forehead"]

    for index, station in enumerate(stations):
        q = station[0]

        if index < len(S["bill"]):
            n = S["bill_segments"]
        else:
            n = S["forehead_segments"][
                index - len(S["bill"])
            ]

        angles = [TAU * i / n for i in range(n)]
        ring = []

        for angle in angles:
            p, sn, cs, seam = bill_section(
                station, angle, seated
            )

            a = abs(math.atan2(sn, cs))

            boundary = q - S["bill_boundary"]
            boundary += 0.32 * cs - 0.34 * sn * sn
            boundary += 0.20 * max(0.0, -cs)

            travel = (q + 194.0) / P["head_pitch"]

            transverse = (
                (a - math.pi * 0.5) * 5.90 +
                math.pi * 0.5 * 5.25
            )

            ring.append(g.vertex(
                p,
                (p.y, p.y - dy, p.z),
                (travel, sn, cs),
                (p.x, boundary, seam),
                tract=(travel, transverse, 5.90)
            ))

        if not rings:
            g.fan(ring, tip, material, 0.45, True)
        else:
            g.bridge_different(
                rings[-1], ring, material, 0.45, True,
                angle_sets[-1], angles
            )

        rings.append(ring)
        angle_sets.append(angles)

    tuft_a, tuft_b = S["tuft"][
        "seated" if seated else "flight"
    ]

    for row_index, row in enumerate(rows):
        q = row[0]

        if q <= -118.0:
            n = S["head_segments"]

        elif seated:
            if q <= -87.0:
                n = 22
            elif q <= -72.0:
                n = 24
            elif q <= 111.0:
                n = S["mantle_segments"]
            elif q <= 127.0:
                n = 24
            else:
                n = 22

        else:
            if q <= -87.0:
                n = 20
            elif q <= 95.0:
                n = S["body_segments"]
            else:
                n = 18

        angles = [TAU * i / n for i in range(n)]
        ring = []

        for angle in angles:
            p, form, flow = body_surface(row, angle, seated)

            ring.append(g.vertex(
                p, form, flow,
                (p.x, max(20.0, q - S["bill_boundary"]), 0.0),
                tract=tract_coordinates(
                    rows, row_index, angle, seated
                )
            ))

        previous_angles = angle_sets[-1]

        def region_detail(i, j):
            angle = 0.5 * (
                previous_angles[i] + angles[j]
            )

            a = abs(math.atan2(
                math.sin(angle), math.cos(angle)
            ))

            if q <= -143.0 and 0.40 < a < 2.58:
                return 0.45

            if -80.0 <= q <= 127.0 and a < (
                1.65 if seated else 1.20
            ):
                return 0.76 if seated else 0.62

            if -143.0 <= q <= -106.0 and a < 0.72:
                return 0.45

            return 0.15 if seated and a > 2.65 else 0.55

        if q == tuft_b:
            assert rows[row_index - 1][0] == tuft_a

            integrated_nape(
                g,
                rings[-1], ring,
                rows[row_index - 1], row,
                g.tract[rings[-1][0]], g.tract[ring[0]],
                seated, material
            )

        else:
            g.bridge_different(
                rings[-1], ring, material,
                region_detail, True,
                previous_angles, angles
            )

        rings.append(ring)
        angle_sets.append(angles)

    set_skin_normals(g, rings, angle_sets, tip)

    cheek = []

    for face in g.faces:
        qs = [g.form[k][1] for k in face]

        if min(qs) < -190.0 or max(qs) > -139.0:
            continue

        for j in range(1, len(face) - 1):
            ids = (face[0], face[j], face[j + 1])

            if all(g.guides[k] is not None for k in ids):
                cheek.append([
                    (g.vertices[k], g.guides[k])
                    for k in ids
                ])

    add_tail(g, rings[-1], rows, seated, material)

    return cheek, rows


def cheek_surface(triangles, side, y, z):
    hits = []

    for triangle in triangles:
        (a, na), (b, nb), (c, nc) = triangle

        if max(side * p[0] for p in (a, b, c)) <= 0.0:
            continue

        y1, z1 = b[1] - a[1], b[2] - a[2]
        y2, z2 = c[1] - a[1], c[2] - a[2]

        determinant = y1 * z2 - z1 * y2

        if abs(determinant) < 1.0e-12:
            continue

        u = (
            (y - a[1]) * z2 - (z - a[2]) * y2
        ) / determinant

        v = (
            y1 * (z - a[2]) - z1 * (y - a[1])
        ) / determinant

        if u >= -1.0e-6 and v >= -1.0e-6 and u + v <= 1.000001:
            x = (
                a[0] + u * (b[0] - a[0]) +
                v * (c[0] - a[0])
            )

            normal = (
                V(na) * (1.0 - u - v) +
                V(nb) * u + V(nc) * v
            ).normalized()

            hits.append((side * x, normal))

    assert hits, "Eye outside cheek surface"

    return max(hits, key=lambda hit: hit[0])


def add_eyes(g, triangles, seated):
    ey, ez, radius = S["eye"]

    dy, dz = S["head_offset"] if seated else (0.0, 0.0)

    ey += dy
    ez += dz

    for side in (-1.0, 1.0):
        rings = []
        n = S["eye_segments"]

        for scale, height in S["eye_rings"]:
            ring = []

            for i in range(n):
                angle = TAU * i / n

                u = math.cos(angle) * scale
                v = math.sin(angle) * scale

                y = ey + radius * u
                z = ez + radius * v * 0.982

                x, skin_normal = cheek_surface(
                    triangles, side, y, z
                )

                dome_normal = (
                    skin_normal +
                    V((0.0, 0.438 * u, 0.447 * v))
                ).normalized()

                ring.append(g.vertex(
                    (side * (x + height), y, z),
                    (u, v, height),
                    (u, v, side),
                    guide=dome_normal
                ))

            rings.append(ring)

        x, centre_normal = cheek_surface(
            triangles, side, ey, ez
        )

        front = g.vertex(
            (side * (x + S["eye_dome"]), ey, ez),
            (0.0, 0.0, S["eye_dome"]),
            (0.0, 0.0, side),
            guide=centre_normal
        )

        back = g.vertex(
            (side * (x - S["eye_back"]), ey, ez),
            (0.0, 0.0, -S["eye_back"]),
            (0.0, 0.0, side)
        )

        g.fan(rings[0], back, "eye", 1.0)
        g.bridge(rings[0], rings[1], "eye", 1.0, True)
        g.fan(rings[1], front, "eye", 1.0, True)


def add_feet(g):
    n = S["foot_segments"]

    for side in (-1.0, 1.0):
        rings = []

        for k, (y, x, z, width, height) in enumerate(S["feet"]):
            ring = []

            for i in range(n):
                angle = TAU * i / n
                sn = math.sin(angle)
                cs = math.cos(angle)

                ring.append(g.vertex(
                    (side * (x + width * sn), y, z + height * cs),
                    (sn, k / 2.0, cs),
                    (sn, cs, k)
                ))

            rings.append(ring)

        for first, second in zip(rings, rings[1:]):
            g.bridge(first, second, "feet")

        for ring, xyz, t in (
            (rings[0], S["foot_front"], 0.0),
            (rings[-1], S["foot_end"], 1.0),
        ):
            x, y, z = xyz

            pole = g.vertex(
                (side * x, y, z),
                (0.0, t, 0.0),
                (0.0, 0.0, t)
            )

            g.fan(ring, pole, "feet")


# ---------------------------------------------------------------------------
# Closed spread wings.
# ---------------------------------------------------------------------------

def hand_section(index, sample):
    leading = S["wing_hand_leading"]
    a, b = leading[index], leading[index + 1]

    f = S["wing_hand_fractions"][sample]
    tx, ty = S["wing_hand_trailing"][index][sample]

    return (
        lerp(a[0], b[0], f),
        lerp(a[1], b[1], f),
        tx, ty,
        lerp(a[2], b[2], f),
        8.0 + index + f
    )


def wing_sections():
    sections = list(S["wing_root"])
    arm = S["wing_arm"]

    sections.append((*arm[0], 0.0))

    for i, (a, b) in enumerate(zip(arm, arm[1:])):
        if i != 0:
            mid = [
                lerp(a[j], b[j], 0.5)
                for j in range(5)
            ]

            scallop = S["wing_arm_scallop"][i]

            mid[3] += scallop
            mid[2] += scallop * 0.31

            sections.append((*mid, i + 0.5))

        sections.append((*b, float(i + 1)))

    for i in range(len(S["wing_hand_trailing"])):
        for sample in (0, 1, 5):
            sections.append(hand_section(i, sample))

    return sections


def wing_vertex(g, side, section, t, hf, orientation):
    lx, ly, tx, ty, thickness, s = section

    hand = smooth(7.8, 14.0, s)

    camber = S["wing_camber"] * (1.0 - 0.84 * hand)
    camber *= smooth(-1.6, 0.0, s)

    x = lerp(lx, tx, t)
    y = lerp(ly, ty, t)

    arch = camber * 4.0 * t * (1.0 - t)

    base = S["shoulder"][2] - 1.85
    base += 1.25 * math.sin(s * 0.38) - 0.80 * hand
    base -= 0.72 * (t - 0.45)

    root_blend = 1.0 - smooth(-0.8, 2.0, s)

    base += 1.18 * root_blend * (1.0 - t)

    offset = hf * thickness * 0.5

    if t == 1.0:
        edge = S["trailing_thickness"] * 0.5
        offset = orientation * edge * lerp(1.0, 0.57, hand)

    relief = math.sin(math.pi * s) ** 2
    relief *= smooth(0.39, 0.95, t) * (0.32 + 0.31 * hand)
    relief *= 1.0 - 0.75 * smooth(13.0, 14.0, s)

    z = base + arch + offset + relief

    guide = None

    if t >= 0.80:
        slope = (
            4.0 * camber * (1.0 - 2.0 * t) - 0.72
        )

        slope /= max(12.0, math.hypot(tx - lx, ty - ly))

        guide = V((
            -side * slope * 0.40 * orientation,
            -slope * orientation,
            orientation,
        )).normalized()

    distance = math.hypot(tx - lx, ty - ly)

    around_leading = (
        t * distance + abs(hf) * thickness * 0.32
    )

    around_leading *= 1.0 if orientation >= 0.0 else -1.0

    return g.vertex(
        (side * x, y, z),
        (s, t, orientation),
        (x, y, t),
        (side, thickness, hand),
        guide,
        (
            around_leading / 9.6,
            (lx + 0.20 * (ly + 90.0)) / 10.1,
            distance,
        )
    )


def rounded_primary_bridge(g, a, b, side, index):
    upper = [a[5]]
    lower = [a[6]]

    for sample in (2, 3, 4):
        section = hand_section(index, sample)

        upper.append(
            wing_vertex(g, side, section, 1.0, 0.145, 1.0)
        )

        lower.append(
            wing_vertex(g, side, section, 1.0, -0.145, -1.0)
        )

    upper.append(b[5])
    lower.append(b[6])

    for i in range(10):
        if i in (4, 5, 6):
            continue

        j = (i + 1) % 10

        g.face(
            (a[i], a[j], b[j], b[i]),
            "wing", 0.2, i == 3
        )

    for j in range(2):
        g.face(
            (a[4], upper[j], upper[j + 1]),
            "wing", 0.2, True
        )

        g.face(
            (a[7], lower[j + 1], lower[j]),
            "wing", 0.2, True
        )

    g.face((a[4], upper[2], b[4]), "wing", 0.2, True)
    g.face((a[7], b[7], lower[2]), "wing", 0.2, True)

    for j in range(2, 4):
        g.face(
            (b[4], upper[j], upper[j + 1]),
            "wing", 0.2, True
        )

        g.face(
            (b[7], lower[j + 1], lower[j]),
            "wing", 0.2, True
        )

    for j in range(4):
        g.face((
            upper[j], lower[j],
            lower[j + 1], upper[j + 1],
        ), "wing")


def wing(side):
    assert side in (-1, 1)

    g = Geometry()
    sections = wing_sections()

    rings = [
        [
            wing_vertex(g, side, section, t, hf, orientation)
            for t, hf, orientation in S["wing_section"]
        ]
        for section in sections
    ]

    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        s0 = sections[i][-1]
        s1 = sections[i + 1][-1]

        if s0 > 8.0 and abs(s1 - round(s1)) < 1.0e-7:
            rounded_primary_bridge(
                g, a, b, side, int(round(s1)) - 9
            )
        else:
            g.bridge(
                a, b, "wing", 0.2,
                lambda k, j: k in (3, 4, 6)
            )

    px, py, pz = S["wing_root_pole"]

    pole = g.vertex(
        (side * px, py, pz),
        (-1.75, 0.5, 0.0),
        (px, py, 0.5),
        (side, 5.0, 0.0),
        tract=(0.0, px / 10.1, 20.0)
    )

    g.fan(rings[0], pole, "wing")

    r = rings[-1]

    g.face((r[0], r[1], r[9]), "wing")
    g.face((r[1], r[2], r[8], r[9]), "wing")
    g.face((r[2], r[3], r[7], r[8]), "wing")
    g.face((r[3], r[4], r[6], r[7]), "wing")
    g.face((r[4], r[5], r[6]), "wing")

    sx, sy, sz = S["shoulder"]

    origin = (side * sx, sy, sz)

    name = "Move_LeftWing" if side > 0 else "Move_RightWing"

    return g.finish(
        name, origin, tuple(v * U for v in origin)
    )


# ---------------------------------------------------------------------------
# Closed folded primary tips fitted to the dorsal surface.
# ---------------------------------------------------------------------------

def dorsal_triangles(g):
    triangles = []

    for face in g.faces:
        points = [V(g.vertices[i]) for i in face]

        if max(p.y for p in points) < 85.0:
            continue

        if max(p.z for p in points) < 20.0:
            continue

        for j in range(1, len(points) - 1):
            a, b, c = points[0], points[j], points[j + 1]

            ax, ay = b.x - a.x, b.y - a.y
            bx, by = c.x - a.x, c.y - a.y

            determinant = ax * by - ay * bx

            if abs(determinant) > 1.0e-6:
                triangles.append((
                    a, b, c, ax, ay, bx, by, determinant
                ))

    return triangles


def dorsal_height(triangles, x, y):
    hits = []

    for a, b, c, ax, ay, bx, by, determinant in triangles:
        u = (
            (x - a.x) * by - (y - a.y) * bx
        ) / determinant

        v = (
            ax * (y - a.y) - ay * (x - a.x)
        ) / determinant

        if u >= -1.0e-5 and v >= -1.0e-5 and u + v <= 1.00001:
            hits.append(
                a.z + u * (b.z - a.z) + v * (c.z - a.z)
            )

    assert hits, "Folded primary outside supporting tail"

    return max(hits)


def add_folded_primaries(g, side, dorsal):
    sections = S["folded_quills"]
    rings = []

    for index, (y, x0, x1, exposed, embedded) in enumerate(sections):
        ring = []

        for t, height in S["fold_section"]:
            x = lerp(x0, x1, t)
            yy = y

            if index == len(sections) - 1:
                yy -= 2.15 * (2.0 * t - 1.0) ** 2

            support = dorsal_height(dorsal, side * x, yy)

            cross = smooth(155.0, 190.0, y)
            cross *= smooth(9.0, 0.0, abs(x))

            lift = S["fold_crossing"] * cross
            lift *= 1.0 if side > 0.0 else -0.58

            if height > 0.0:
                zz = support + (exposed + lift) * height
                zz -= 0.18 * (1.0 - height)
            else:
                zz = support + embedded * height - 0.31

            if index == 0:
                zz -= 0.48
            elif index == len(sections) - 1:
                zz -= 0.13

            guide = None

            if height > 0.0:
                delta = 0.45

                zx1 = dorsal_height(dorsal, side * x + delta, yy)
                zx0 = dorsal_height(dorsal, side * x - delta, yy)
                zy1 = dorsal_height(dorsal, side * x, yy + delta)
                zy0 = dorsal_height(dorsal, side * x, yy - delta)

                dx = (zx1 - zx0) / (2.0 * delta)
                dy = (zy1 - zy0) / (2.0 * delta)

                dx += (
                    side * (1.0 - 2.0 * t) *
                    exposed * 2.5 / max(3.0, x1 - x0)
                )

                guide = V((-dx, -dy, 1.0)).normalized()

            ring.append(g.vertex(
                (side * x, yy, zz),
                (yy, t, height),
                (t * 4.1, yy, zz),
                (side, exposed, float(index)),
                guide,
                ((yy - 83.0) / 12.0, t * 4.5, exposed)
            ))

        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        g.bridge(a, b, "folded", 0.2, True)

    for r in (rings[0], rings[-1]):
        g.face((r[0], r[1], r[6]), "folded")
        g.face((r[1], r[2], r[5], r[6]), "folded")
        g.face((r[2], r[3], r[4], r[5]), "folded")


def body():
    g = Geometry()

    triangles, rows = add_trunk(g, False)

    add_eyes(g, triangles, False)
    add_feet(g)

    return g.finish(S["name"])


def sitting():
    g = Geometry()

    triangles, rows = add_trunk(g, True)

    dorsal = dorsal_triangles(g)

    add_eyes(g, triangles, True)

    for side in (-1.0, 1.0):
        add_folded_primaries(g, side, dorsal)

    obj = g.finish(
        "Move_Sitting",
        location=(0.0, 0.0, -S["separation"])
    )

    obj["place"] = (0.0, 0.0, 0.0)

    return obj


# ---------------------------------------------------------------------------
# Material graph helpers.
# ---------------------------------------------------------------------------

class Scalar:
    def __init__(self, graph, socket):
        self.g = graph
        self.s = socket

    def __add__(self, other):
        return self.g.math("ADD", self, other)

    def __radd__(self, other):
        return self + other

    def __sub__(self, other):
        return self.g.math("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.g.math("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.g.math("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self * other

    def __truediv__(self, other):
        return self.g.math("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.g.math("DIVIDE", other, self)

    def __neg__(self):
        return self * -1.0

    def __abs__(self):
        return self.g.math("ABSOLUTE", self)


class Graph:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(
            S["name"] + "_" + name
        )

        self.mat.use_nodes = True

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links

        self.nodes.clear()

        self.attributes = {}
        self.count = 0

    def node(self, kind, label=""):
        node = self.nodes.new(kind)

        node.location = (
            (self.count // 42) * 228,
            -(self.count % 42) * 196
        )

        self.count += 1

        if label:
            node.label = label

        return node

    def put(self, socket, value):
        if isinstance(value, Scalar):
            self.links.new(value.s, socket)
        elif isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None, c=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation

        self.put(node.inputs[0], a)

        if b is not None:
            self.put(node.inputs[1], b)

        if c is not None:
            self.put(node.inputs[2], c)

        return Scalar(self, node.outputs[0])

    def split(self, vector):
        node = self.node("ShaderNodeSeparateXYZ")
        self.put(node.inputs[0], vector)

        return tuple(
            Scalar(self, node.outputs[i]) for i in range(3)
        )

    def attr(self, name):
        if name not in self.attributes:
            attr = self.node("ShaderNodeAttribute", name)
            attr.attribute_type = 'GEOMETRY'
            attr.attribute_name = name

            self.attributes[name] = self.split(
                attr.outputs["Vector"]
            )

        return self.attributes[name]

    def vector(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.put(node.inputs[i], value)

        return node.outputs[0]

    def noise(self, x, y, z=0.0, detail=1.4, roughness=0.45):
        node = self.node(
            "ShaderNodeTexNoise", "Directional feather grain"
        )

        node.noise_dimensions = '3D'

        self.put(
            node.inputs["Vector"], self.vector(x, y, z)
        )

        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness

        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = 0.0

        return Scalar(self, node.outputs["Fac"])

    def hash(self, x, y, z=0.0):
        node = self.node(
            "ShaderNodeTexWhiteNoise", "Individual feather tone"
        )

        node.noise_dimensions = '3D'

        self.put(
            node.inputs["Vector"], self.vector(x, y, z)
        )

        return Scalar(self, node.outputs["Value"])

    def hash3(self, x, y, z=0.0):
        node = self.node(
            "ShaderNodeTexWhiteNoise", "Individual vane variation"
        )

        node.noise_dimensions = '3D'

        self.put(
            node.inputs["Vector"], self.vector(x, y, z)
        )

        return self.split(node.outputs["Color"])

    def floor(self, x):
        return self.math("FLOOR", x)

    def fract(self, x):
        return self.math("FRACT", x)

    def sin(self, x):
        return self.math("SINE", x)

    def cos(self, x):
        return self.math("COSINE", x)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def sqrt(self, x):
        return self.math(
            "SQRT", self.maximum(0.0, x)
        )

    def saturate(self, x):
        return self.minimum(
            1.0, self.maximum(0.0, x)
        )

    def blend(self, a, b, factor):
        return a + (b - a) * factor

    def ramp(self, x, lo, hi):
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
            if lo > hi:
                return 1.0 - self.ramp(x, hi, lo)

        node = self.node("ShaderNodeMapRange")

        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True

        self.put(node.inputs["Value"], x)
        self.put(node.inputs["From Min"], lo)
        self.put(node.inputs["From Max"], hi)

        node.inputs["To Min"].default_value = 0.0
        node.inputs["To Max"].default_value = 1.0

        return Scalar(self, node.outputs["Result"])

    def band(self, x, lo, hi, softness):
        return self.ramp(x, lo - softness, lo + softness) * (
            1.0 - self.ramp(x, hi - softness, hi + softness)
        )

    def ellipse(self, x, y, cx, cy, rx, ry, softness=0.25):
        u = (x - cx) / rx
        v = (y - cy) / ry

        return self.ramp(
            u * u + v * v,
            1.0 + softness, 1.0 - softness
        )

    def mix(self, a, b, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MIX'

        self.put(node.inputs[0], factor)

        self.put(
            node.inputs[1],
            rgb(a) if isinstance(a, str) else a
        )

        self.put(
            node.inputs[2],
            rgb(b) if isinstance(b, str) else b
        )

        return node.outputs[0]

    def multiply(self, color, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MULTIPLY'

        node.inputs[0].default_value = 1.0

        self.put(
            node.inputs[1],
            rgb(color) if isinstance(color, str) else color
        )

        self.put(node.inputs[2], factor)

        return node.outputs[0]

    def limit_white(self, color):
        node = self.node("ShaderNodeMixRGB")

        node.blend_type = 'DARKEN'
        node.inputs[0].default_value = 1.0

        self.put(node.inputs[1], color)

        node.inputs[2].default_value = rgb("white")

        return node.outputs[0]

    def finish(self, color, roughness, height=None,
               strength=0.35, distance=0.00058):
        color = self.limit_white(color)

        bsdf = self.node(
            "ShaderNodeBsdfPrincipled", "Living plumage"
        )

        self.put(bsdf.inputs["Base Color"], color)
        self.put(bsdf.inputs["Roughness"], roughness)

        bsdf.inputs["Metallic"].default_value = 0.0

        if height is not None:
            bump = self.node(
                "ShaderNodeBump", "Fine feather relief"
            )

            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance

            self.put(bump.inputs["Height"], height)

            self.links.new(
                bump.outputs["Normal"], bsdf.inputs["Normal"]
            )

        output = self.node("ShaderNodeOutputMaterial")

        self.links.new(
            bsdf.outputs["BSDF"], output.inputs["Surface"]
        )

        return self.mat


# ---------------------------------------------------------------------------
# Short directional down.
# ---------------------------------------------------------------------------

def silky_flow(g, travel, sn, cs, seed):
    broad = g.noise(
        travel * 0.245,
        sn * 3.15 + seed,
        cs * 3.15,
        1.40, 0.40
    )

    sweep = g.noise(
        travel * 0.44,
        sn * 5.75,
        cs * 5.75 + seed,
        1.24, 0.40
    )

    bend = (
        (sweep - 0.5) * 1.18 +
        (broad - 0.5) * 0.67
    )

    fine = g.noise(
        travel * 0.835 + bend * 0.13,
        sn * 19.8 + bend * cs + seed,
        cs * 19.8 - bend * sn,
        1.02, 0.35
    )

    medium = g.noise(
        travel * 0.658 + 3.7,
        sn * 13.45 + bend * 0.75,
        cs * 13.45 + seed + 6.5,
        1.06, 0.36
    )

    short = g.noise(
        travel * 1.14 + 8.8,
        sn * 15.3 + seed,
        cs * 15.3 + bend * 0.43,
        1.02, 0.34
    )

    soft = g.noise(
        travel * 0.76 + 2.4,
        sn * 7.75 + seed,
        cs * 7.75,
        1.25, 0.40
    )

    long_fibres = g.ramp(fine, 0.265, 0.735) - 0.5
    medium_fibres = g.ramp(medium, 0.25, 0.75) - 0.5
    short_fibres = g.ramp(short, 0.24, 0.76) - 0.5

    strand = long_fibres * 0.46
    strand += medium_fibres * 0.29
    strand += short_fibres * 0.25

    fringe = (sweep - 0.5) * 1.62
    fringe += strand * 1.45
    fringe += (soft - 0.5) * 0.65

    return {
        "broad": broad,
        "sweep": sweep,
        "soft": soft,
        "strand": strand,
        "short": short_fibres,
        "long": long_fibres,
        "fringe": fringe,
    }


# ---------------------------------------------------------------------------
# Irregular contour feather tracts.
#
# Pigment variation is restricted to rounded vane interiors. Every random
# per-feather contribution reaches zero before a cell boundary. Adjacent
# layers overlap in the direction of growth.
# ---------------------------------------------------------------------------

def contour_vane(g, u, v, row, seed):
    phase = g.hash(row, seed + 2.47, 17.9)
    spacing = g.hash(row, seed + 7.13, 8.2)

    coord = v * (0.91 + 0.15 * spacing)
    coord += phase * 0.92

    cell = g.floor(coord)
    lateral = g.fract(coord) - 0.5

    tone, size, length = g.hash3(
        row, cell, seed
    )

    lean, warm, opacity = g.hash3(
        row + 43.2, cell + 71.8, seed + 12.15
    )

    longitudinal = u - row

    # The lateral centre varies gradually along a feather.
    centre = (lean - 0.5) * 0.076
    centre += (tone - 0.5) * longitudinal * 0.039

    width = (
        P["feather_widths"][0] +
        (P["feather_widths"][1] - P["feather_widths"][0]) *
        size
    )

    transverse = (
        (lateral - centre) *
        (2.0 * P["body_width"]) / width
    )

    x2 = transverse * transverse

    length_mm = (
        P["feather_lengths"][0] +
        (P["feather_lengths"][1] - P["feather_lengths"][0]) *
        length
    )

    tip = 0.79 + (length_mm - 13.75) * 0.054
    tip += (tone - 0.5) * 0.13
    tip += (lean - 0.5) * transverse * 0.12

    # Curved distal edge with a gently asymmetric crown.
    edge = longitudinal - tip
    edge += (0.30 + 0.16 * size) * x2
    edge += 0.15 * x2 * x2

    # An elliptical interior prevents rectangular pigment islands.
    axial = (longitudinal - 0.22) / 0.94
    radial = x2 + axial * axial

    interior = g.ramp(radial, 1.18, 0.23)

    cell_fade = g.ramp(
        abs(lateral), 0.499, 0.351
    )

    root_fade = g.ramp(
        longitudinal, -0.68, 0.075
    )

    end_fade = g.ramp(
        longitudinal, 1.47, 1.19
    )

    support = cell_fade * root_fade * end_fade
    support *= 0.66 + opacity * 0.34

    lateral_fade = g.ramp(
        abs(transverse), 1.065, 0.50
    )

    support *= lateral_fade

    face = g.ramp(edge, 0.092, -0.115)
    face *= support

    rim = g.ramp(edge, -0.272, -0.094)
    rim *= g.ramp(edge, 0.061, -0.032)
    rim *= support

    shadow = g.ramp(edge, -0.031, 0.086)
    shadow *= g.ramp(edge, 0.260, 0.092)
    shadow *= support

    base = g.ramp(edge, -0.93, -0.56)
    base *= g.ramp(edge, -0.19, -0.48)
    base *= support * interior

    bevel = g.ramp(edge, -0.52, -0.13)
    bevel *= g.ramp(edge, 0.092, -0.048)
    bevel *= support

    shaft = g.ramp(
        abs(transverse), 0.173, 0.036
    )

    shaft *= g.ramp(edge, -0.69, -0.38)
    shaft *= g.ramp(edge, -0.045, -0.21)
    shaft *= support

    vane_pigment = (
        interior * 0.70 +
        g.ramp(edge, -0.49, -0.12) * 0.30
    )

    vane_pigment *= face

    return {
        "face": face,
        "rim": rim,
        "shadow": shadow,
        "base": base,
        "shaft": shaft,
        "bevel": bevel,
        "tone": (tone - 0.5) * vane_pigment,
        "warmth": (warm - 0.5) * vane_pigment,
        "tip_pigment": (warm - 0.5) * rim,
    }


def feather_field(g, along, across, seed):
    broad = g.noise(
        along * 0.175, across * 0.201,
        seed + 0.2, 1.29, 0.41
    )

    drift = g.noise(
        along * 0.326 + 2.1, across * 0.371,
        seed + 8.74, 1.19, 0.39
    )

    curl = g.noise(
        along * 0.395, across * 0.263 + 5.6,
        seed + 13.31, 1.12, 0.39
    )

    # The warp is continuous, moderate and free from sharp cellular edges.
    u = along + (broad - 0.5) * 1.19
    u += (drift - 0.5) * 0.62
    u += 0.143 * g.sin(across * 1.16 + along * 0.27)

    v = across + (curl - 0.5) * 0.66
    v += (drift - 0.5) * 0.30
    v += 0.111 * g.sin(along * 0.64 + across * 0.44)

    row = g.floor(u)

    layers = [
        contour_vane(g, u, v, row + 1.0, seed),
        contour_vane(g, u, v, row, seed),
        contour_vane(g, u, v, row - 1.0, seed),
    ]

    def composite(key):
        result = layers[0][key]

        for layer in layers[1:]:
            result = (
                result * (1.0 - layer["face"] * 0.77) +
                layer[key]
            )

        return result

    rim = g.saturate(composite("rim"))
    shadow = g.saturate(composite("shadow"))
    face = g.saturate(composite("face"))
    base = g.saturate(composite("base"))
    shaft = g.saturate(composite("shaft"))
    bevel = g.saturate(composite("bevel"))

    variation = composite("tone")
    warmth = composite("warmth")
    tip_pigment = composite("tip_pigment")

    bend = (
        (curl - 0.5) * 0.72 +
        (broad - 0.5) * 0.55
    )

    soft_barbs = g.noise(
        along * 0.69 + across * 0.088,
        across * 3.22 + bend,
        seed + 34.76, 1.04, 0.36
    )

    fine_barbs = g.noise(
        along * 1.05 + 2.4,
        across * 4.82 + bend * 1.37,
        seed + 41.23, 1.03, 0.36
    )

    fibre = (soft_barbs - 0.5) * 0.61
    fibre += (fine_barbs - 0.5) * 0.39

    illumination = rim * 1.03
    illumination -= shadow * 0.55
    illumination -= base * 0.71
    illumination += variation * 1.15
    illumination += bevel * 0.16
    illumination += shaft * 0.075

    illumination = g.maximum(
        -1.0, g.minimum(1.0, illumination)
    )

    value = illumination * P["feather_contrast"]

    relief = face * 0.067
    relief += bevel * 0.084 + rim * 0.064
    relief -= shadow * 0.086 + base * 0.035
    relief += shaft * 0.012

    warp = (broad - 0.5) * 0.79
    warp += (drift - 0.5) * 0.65
    warp += (curl - 0.5) * 0.30
    warp += (rim - shadow) * 0.38
    warp += variation * 0.44

    return {
        "value": value,
        "height": 0.50 + relief * 0.62 + fibre * 0.42,
        "rim": rim,
        "shadow": shadow,
        "base": base,
        "face": face,
        "shaft": shaft,
        "bevel": bevel,
        "variation": variation,
        "warmth": warmth,
        "tip_pigment": tip_pigment,
        "fibres": fibre,
        "warp": warp,
        "broad": broad,
        "drift": drift,
        "curl": curl,
    }


def body_down(g, along, across, sn, cs, silk, q):
    field = feather_field(g, along, across, 17.41)

    # Where the breast turns under, the two halves meet and the pattern would swirl.
    middle = 1.0 - 0.92 * g.ramp(cs, -0.930, -0.985) * g.band(q, -84.0, -40.0, 9.0)

    for key in ("value", "rim", "shadow", "base", "shaft", "bevel",
                "variation", "warmth", "tip_pigment", "warp"):
        field[key] = field[key] * middle

    field["height"] = 0.50 + (field["height"] - 0.50) * middle

    field["fringe"] = field["warp"] * 1.24
    field["fringe"] += field["fibres"] * 1.02
    field["fringe"] += silk["strand"] * 0.43

    field["height"] += silk["strand"] * 0.025

    field["grain"] = field["fibres"] * 0.300
    field["grain"] += silk["strand"] * 0.037
    field["grain"] += (field["broad"] - 0.5) * 0.029
    field["grain"] += (field["drift"] - 0.5) * 0.013

    field["edge_blue"] = g.saturate(
        field["rim"] * 1.16 +
        field["bevel"] * 0.16 +
        field["shaft"] * 0.24
    )

    return field


def flight_feathers(g, index, along, seed):
    drift = g.noise(
        index * 0.51, along * 1.36,
        seed, 1.15, 0.42
    )

    coord = index + (drift - 0.5) * 0.052

    cell = g.floor(coord)
    fraction = g.fract(coord)

    tone, bend, length = g.hash3(cell, seed, 3.1)

    offset = (tone - 0.5) * 0.077
    offset += (
        (bend - 0.5) * 0.061 *
        g.sin(along * math.pi)
    )

    signed = fraction - 0.455 - offset
    centre = abs(signed)

    shaft = g.ramp(centre, 0.088, 0.019)

    overlap = g.ramp(fraction, 0.0, 0.061)
    overlap *= g.ramp(fraction, 0.245, 0.068)

    edge = g.ramp(fraction, 0.75, 0.919)
    edge *= g.ramp(fraction, 1.0, 0.951)

    grain = g.noise(
        index * 2.15 + along * 0.48,
        along * 5.15 + centre * 2.32,
        seed + 10.6, 1.2, 0.40
    )

    light_vane = g.ramp(signed, -0.18, 0.21)
    continuity = g.band(fraction, 0.10, 0.90, 0.10)

    value = 1.0 + (tone - 0.5) * 0.164 * continuity
    value += shaft * 0.119 + edge * 0.101 - overlap * 0.203
    value += (grain - 0.5) * 0.081
    value += (light_vane - 0.5) * 0.043 * continuity

    height = 0.50 + shaft * 0.113 + edge * 0.062
    height -= overlap * 0.153
    height += (grain - 0.5) * 0.072
    height += (tone - 0.5) * 0.031 * continuity

    return value, height, edge, shaft


# ---------------------------------------------------------------------------
# Bill horn.
# ---------------------------------------------------------------------------

def bill_surface_material(g, q, x, seam, sn, cs, boundary):
    tone = g.noise(
        q * 0.125, x * 0.17, seam * 0.16,
        1.2, 0.43
    )

    grain = g.noise(
        q * 0.155, x * 0.46, seam * 0.31,
        1.25, 0.41
    )

    top = g.ramp(cs, -0.10, 0.94)

    color = g.mix("bill_side", "bill", top)
    color = g.mix(color, "bill_top", top * 0.48)

    lower = g.ramp(seam, 0.35, -1.68)

    color = g.mix(color, "bill_lower", lower * 0.54)

    nail_boundary = (
        q - (S["bill_tip"][0] + S["nail_length"])
    )

    nail_boundary += 0.071 * x * x

    nail = g.ramp(nail_boundary, 0.91, -1.04)
    nail *= g.ramp(abs(x), 7.1, 4.25)
    nail *= g.ramp(cs, -0.49, 0.27)

    color = g.mix(color, "bill_nail", nail * 0.83)

    nail_tip = g.ramp(q, -222.0, -224.67)

    color = g.mix(
        color, "bill_nail_tip", nail_tip * 0.46
    )

    line_coordinate = (
        seam + 0.11 * g.sin((q + 222.0) * 0.15)
    )

    line = g.ramp(abs(line_coordinate), 1.02, 0.17)
    line *= g.ramp(abs(sn), 0.48, 0.88)
    line *= g.ramp(q, -224.75, -221.30)
    line *= g.ramp(boundary, 0.36, -2.0)

    color = g.mix(color, "bill_line", line * 0.94)

    ny, nx, ry, rx = S["nostril"]

    longitudinal = (q - ny) / ry
    lateral = abs(x) - nx + (q - ny) * 0.155
    lateral += 0.075 * longitudinal * longitudinal

    slit = g.ramp(abs(longitudinal), 1.17, 0.68)

    slit_width = rx * (
        1.0 - 0.40 * g.saturate(longitudinal * longitudinal)
    )

    slit *= g.ramp(abs(lateral) / slit_width, 1.55, 0.25)
    slit *= g.ramp(cs, 0.18, 0.48)

    color = g.mix(color, "nostril", slit * 0.97)

    value = 1.0 + (tone - 0.5) * 0.075
    value += (grain - 0.5) * 0.048

    color = g.multiply(color, value)

    roughness = 0.555 + (tone - 0.5) * 0.069
    roughness += (grain - 0.5) * 0.039
    roughness -= nail * 0.035 + nail_tip * 0.019

    height = 0.50 + (grain - 0.5) * 0.017

    return color, roughness, height


# ---------------------------------------------------------------------------
# Facial velvet, orbital patch and nape brush.
# ---------------------------------------------------------------------------

def nape_pigment(g, q, x, cs, silk, seated):
    brush, brush_along, brush_across = g.attr("bird_brush")

    qa, qb = S["tuft"][
        "seated" if seated else "flight"
    ]

    centre = 0.5 * (qa + qb)

    longitudinal = (
        (q - centre) * (2.81 if seated else 1.28)
    )

    tuft_flow = g.noise(
        longitudinal * 0.128, x * 0.182,
        74.13, 1.10, 0.39
    )

    strokes = g.noise(
        longitudinal * 0.154 + 0.11 * tuft_flow,
        x * 0.62 + longitudinal * 0.045,
        81.72, 1.04, 0.36
    )

    fine = g.noise(
        longitudinal * 0.24 + 3.5,
        x * 0.415 + 0.14 * tuft_flow,
        42.19, 1.03, 0.37
    )

    fibre = (
        (strokes - 0.5) * 0.66 +
        (fine - 0.5) * 0.34
    )

    u = x / S["tuft"]["half_width"]

    width = abs(u)
    shape = width * width

    tips = g.noise(
        x * 0.365 + 12.1,
        longitudinal * 0.078,
        62.7, 1.02, 0.36
    )

    front_edge = -5.45 + shape * 2.05
    front_edge += (tuft_flow - 0.5) * 1.9
    front_edge += fibre * 3.60

    back_edge = 5.78 - shape * 1.48
    back_edge += (tips - 0.5) * 4.18
    back_edge += fibre * 4.60

    front = g.ramp(
        longitudinal - front_edge, -1.85, 1.60
    )

    back = g.ramp(
        longitudinal - back_edge, 1.55, -1.35
    )

    side = g.ramp(
        width + fibre * 0.55, 1.10, 0.55
    )

    mask = front * back * side

    mask = g.maximum(
        mask, g.ramp(brush, 0.035, 0.65)
    )

    mask *= g.ramp(cs, 0.52, 0.80)

    # Separate short feathers: thin locks that fray out over the white nape.
    locks = g.noise(
        x * 1.15 + 0.35 * tuft_flow, longitudinal * 0.055,
        29.4, 1.05, 0.40
    )

    fray = g.ramp(abs(longitudinal), 1.0, 6.0)
    mask *= g.ramp(locks, 0.30 + 0.20 * fray, 0.46 + 0.20 * fray)

    pigment = g.mix(
        "moss_lower", "moss",
        0.50 + 0.44 * tuft_flow
    )

    bright_locks = g.ramp(
        strokes + (fine - 0.5) * 0.35,
        0.29, 0.77
    )

    pigment = g.mix(
        pigment, "moss_light",
        bright_locks * (0.31 + brush * 0.25)
    )

    lower = g.ramp(
        longitudinal - fibre * 2.45,
        1.18, 5.55
    )

    pigment = g.mix(
        pigment, "moss_black", lower * 0.91
    )

    pigment = g.multiply(
        pigment,
        1.0 + fibre * 0.40 +
        (tuft_flow - 0.5) * 0.13
    )

    return mask, pigment, fibre * 0.12


def head_pigment(g, q, zh, x, sn, cs, a,
                 boundary, silk, seated):
    ey, ez, radius = S["eye"]

    broad = silk["broad"]
    strand = silk["strand"]
    fringe = silk["fringe"]

    face_noise = g.noise(
        q * 0.137, zh * 0.154,
        sn * 3.7, 1.35, 0.42
    )

    face_q = q + (face_noise - 0.5) * 0.42 + strand * 0.34
    face_z = zh + fringe * 0.23

    crown = g.ramp(a, 1.68, 0.26)
    cheek = g.ramp(a, 1.18, 2.57)

    rear_cheek = g.ellipse(
        q, zh, -149.5, 30.8, 23.0, 20.0, 0.86
    )

    rear_cheek *= g.ramp(abs(sn), 0.24, 0.87)

    behind_eye = g.ellipse(
        q, zh, -157.4, 39.2, 12.3, 10.2, 1.02
    )

    behind_eye *= g.ramp(abs(sn), 0.48, 0.90)

    warm_cheek = g.ellipse(
        q, zh, -169.0, 26.1, 20.8, 13.6, 1.05
    )

    warm_cheek *= g.ramp(abs(sn), 0.23, 0.78)

    bend = g.noise(
        q * 0.083, sn * 4.5,
        cs * 4.5 + 24.7, 1.05, 0.40
    )

    strokes = g.noise(
        q * 0.196 + 0.14 * bend,
        sn * 20.6 + cs * (bend - 0.5) * 1.15,
        cs * 20.6 - sn * (bend - 0.5) * 1.15,
        1.03, 0.35
    )

    down = g.noise(
        q * 0.142 + 4.72,
        sn * 13.9 + 8.5,
        cs * 13.9 + 0.31 * bend,
        1.06, 0.37
    )

    hair = (g.ramp(strokes, 0.26, 0.74) - 0.5) * 0.57
    hair += (g.ramp(down, 0.25, 0.75) - 0.5) * 0.25
    hair += strand * 0.18

    color = g.mix(
        "white_base", "head_white",
        0.57 + crown * 0.26
    )

    color = g.mix(
        color, "cream", 0.13 + 0.10 * broad
    )

    cool = 0.038 + 0.087 * cheek
    cool += rear_cheek * 0.17
    cool += behind_eye * 0.265
    cool += crown * 0.135
    cool += (1.0 - broad) * 0.035

    color = g.mix(
        color, "head_cool", g.saturate(cool)
    )

    color = g.mix(
        color, "cheek_cream", warm_cheek * 0.58
    )

    color = g.mix(
        color, "cheek_shadow",
        behind_eye * (0.064 + 0.087 * bend)
    )

    silk_color = g.mix(
        "down_grey", "down_cream",
        g.ramp(hair + (broad - 0.5) * 0.15, -0.33, 0.32)
    )

    silk_weight = (
        0.173 + crown * 0.075 + behind_eye * 0.066
    )

    color = g.mix(color, silk_color, silk_weight)

    velvet = 1.0 + hair * (P["down_contrast"] * 2.23)
    velvet += strand * 0.107
    velvet += (bend - 0.5) * 0.036

    color = g.multiply(color, velvet)

    silver = g.ramp(q, -166.0, -135.0)
    silver *= g.ramp(a, 0.54, 1.31)
    silver *= g.ramp(a, 3.05, 2.50)

    color = g.mix(color, "silver", silver * 0.20)

    gx, gz, grx, grz = P["fore_green"]
    bx, bz, brx, brz = P["bill_green"]

    green_noise = g.noise(
        q * 0.151, zh * 0.224,
        sn * 3.25 + 15.6, 1.20, 0.40
    )

    green_strokes = g.noise(
        q * 0.164 + 17.8,
        zh * 0.575 + q * 0.064,
        sn * 5.3 + 43.2,
        1.03, 0.36
    )

    green_hair = (
        (green_strokes - 0.5) * 1.61 +
        hair * 0.86
    )

    green_y = face_z - 0.061 * (face_q - gx)
    green_y += green_hair + (green_noise - 0.5) * 0.91

    green_x = face_q + (green_noise - 0.5) * 1.05
    green_x += green_hair * 0.71

    fore_green = g.ellipse(
        green_x, green_y,
        gx, gz, grx, grz, 0.82
    )

    bill_green = g.ellipse(
        green_x, face_z + green_hair,
        bx, bz, brx, brz, 0.92
    )

    green = g.maximum(fore_green, bill_green * 0.42)
    green *= g.ramp(abs(sn), 0.14, 0.57)
    green *= g.ramp(boundary, -1.2, 0.42)
    green *= 0.44 + 0.34 * green_noise
    green *= 0.81 + 0.34 * green_strokes

    olive = g.mix(
        "fore_olive", "fore_silver",
        0.29 + 0.43 * green_noise
    )

    color = g.mix(color, olive, green)

    nape, nape_color, nape_height = nape_pigment(
        g, q, x, cs, silk, seated
    )

    color = g.mix(color, nape_color, nape)

    rx, rz, forward, edge_width = P["eye_patch"]

    orbital_fibres = g.noise(
        q * 0.251, zh * 0.514,
        sn * 2.75 + 51.4, 1.08, 0.39
    )

    orbital_groups = g.noise(
        q * 0.134, zh * 0.189,
        sn * 3.50 + 26.7, 1.10, 0.40
    )

    eye_dx = face_q - ey - forward

    behind = g.ramp(eye_dx, -3.4, 5.8)
    ahead = g.ramp(eye_dx, 0.7, -5.7)

    eye_u = eye_dx / (
        rx + ahead * 0.78 - behind * 0.34
    )

    eye_dz = face_z - ez + behind * 0.78 - ahead * 0.26
    eye_dz -= 0.19
    eye_dz += (orbital_groups - 0.5) * 0.58

    eye_v = eye_dz / (rz + 0.24 * behind)

    eye_distance = (
        g.sqrt(eye_u * eye_u + eye_v * eye_v) - 1.0
    ) * rz

    eye_distance += (orbital_fibres - 0.5) * 3.00
    eye_distance += (orbital_groups - 0.5) * 0.87
    eye_distance += (face_noise - 0.5) * 0.48
    eye_distance += hair * 2.60

    patch = g.ramp(
        eye_distance, edge_width * 0.5, -edge_width * 0.5
    )

    patch *= g.ramp(a, 0.60, 0.94)

    black = g.mix(
        "eye_patch", "throat",
        0.27 + 0.43 * orbital_fibres
    )

    black = g.multiply(
        black, 1.0 + hair * 0.116 + strand * 0.052
    )

    color = g.mix(color, black, patch * (0.90 + hair * 0.25))

    eye_y = q - ey
    eye_z = (zh - ez) / 0.982

    lid_distance = g.sqrt(
        eye_y * eye_y + eye_z * eye_z
    )

    lid = g.ramp(
        lid_distance, radius + 0.43, radius - 0.06
    )

    lid *= g.ramp(a, 0.74, 1.03)

    color = g.mix(color, "eye_lid", lid * 0.86)

    chin_start, chin_width, throat_width = P["chin"]

    spread = g.ramp(q, -190.0, -132.0)

    width = (
        chin_width + (throat_width - chin_width) * spread
    )

    chin_distance = (math.pi - a - width) * 28.0
    chin_distance += fringe * 0.49 + hair * 0.37

    chin = g.ramp(chin_distance, 1.48, -1.48)

    chin *= g.ramp(
        q, chin_start - 3.0, chin_start + 4.8
    )

    throat_color = g.mix(
        "throat", "collar",
        g.ramp(q, -167.0, -119.0) * 0.62
    )

    throat_color = g.multiply(
        throat_color,
        1.0 + hair * 0.13 + strand * 0.082
    )

    color = g.mix(color, throat_color, chin)

    height = 0.50 + strand * 0.070 + hair * 0.105
    height += nape_height * nape

    return color, height, patch, chin, face_noise


# ---------------------------------------------------------------------------
# Long scapular vanes with smooth analytical boundaries.
# ---------------------------------------------------------------------------

def scapular_coordinates(g, seated):
    x, y, z = g.attr("bird_space")

    if seated:
        rear = g.maximum(0.0, y - 30.0)
        front = g.maximum(0.0, -y - 33.0)

        axis_z = (
            7.0 + 0.00230 * rear * rear +
            0.0021 * front * front
        )
    else:
        front = g.maximum(0.0, -y - 28.0)
        axis_z = 1.55 + 0.00160 * front * front

    vertical = z - axis_z

    angle = g.math("ARCTAN2", abs(x), vertical)

    radius = g.sqrt(x * x + vertical * vertical)
    radius = g.maximum(20.0, g.minimum(79.0, radius))

    return x, y, z, angle, radius


def painted_scapulars(g, seated, color, height, roughness, down):
    x, y, z, angle, radius = scapular_coordinates(g, seated)

    definitions = (
        S["sitting_scapulars"]
        if seated else S["flight_scapulars"]
    )

    side_variation = g.noise(
        y * 0.026, x * 0.021,
        z * 0.019 + 37.5,
        1.15, 0.39
    )

    undercoat = g.mix(
        "scapular_base", "scapular_blue",
        0.19 + 0.38 * side_variation
    )

    undercoat = g.mix(
        undercoat, "collar_edge",
        down["edge_blue"] * 0.35
    )

    undercoat = g.multiply(
        undercoat,
        1.0 + down["grain"] + down["value"] * 0.85
    )

    if seated:
        root_swell = g.ramp(y, -78.0, -42.0)
        root_swell *= g.ramp(y, 28.0, -15.0)

        width_angle = 0.108 + 0.31 * g.ramp(y, -71.0, 6.0)
        width_angle += 0.178 * root_swell
        width_angle += 0.066 * g.ramp(y, 21.0, 71.0)
        width_angle -= 0.085 * g.ramp(y, 91.0, 133.0)

        start = g.ramp(y, -79.0, -51.0)
        end = g.ramp(y, 143.0, 123.0)

    else:
        width_angle = 0.155 + 0.60 * g.ramp(y, -84.0, -1.0)
        width_angle += 0.095 * g.ramp(y, 19.0, 92.0)

        start = g.ramp(y, -106.0, -80.0)
        end = g.ramp(y, 137.0, 111.0)

    under_distance = (angle - width_angle) * radius
    under_distance += (side_variation - 0.5) * 1.2

    if seated:
        under_distance += (
            down["fringe"] * 0.84 *
            g.ramp(y, 7.0, -36.0)
        )

    back_mask = g.ramp(
        under_distance, 5.5, -5.5
    )

    back_mask *= start * end

    color = g.mix(color, undercoat, back_mask)

    roughness = g.blend(
        roughness,
        0.666 - down["edge_blue"] * 0.083,
        back_mask
    )

    if seated:
        u = g.saturate((y - 67.0) / 57.0)

        lower_curve = 1.035 - 0.17 * u
        lower_curve += 0.063 * g.sin(u * math.pi)

        margin = (angle - lower_curve) * radius
        margin += down["fringe"] * 0.73

        reach = g.ramp(y, 61.0, 82.0)
        reach *= g.ramp(y, 132.0, 113.0)

        exposed = g.ramp(margin, 1.85, -1.75)
        exposed *= g.ramp(margin, -13.0, -8.5)
        exposed *= reach

        secondary = g.mix(
            "folded_dark", "speculum",
            0.32 + 0.36 * side_variation
        )

        tips = g.ramp(abs(margin + 1.85), 2.12, 0.55)
        tips *= g.ramp(y, 71.0, 87.0)
        tips *= g.ramp(y, 124.0, 110.0)

        secondary = g.mix(
            secondary, "white_base", tips * 0.82
        )

        secondary = g.multiply(
            secondary,
            1.0 + down["grain"] * 0.71 +
            down["value"] * 0.48
        )

        color = g.mix(color, secondary, exposed)

        roughness = g.blend(
            roughness, 0.712 + tips * 0.093, exposed
        )

    half_border = P["scapular_border"] * 0.5
    shadow_width = P["scapular_shadow"]

    root_overlays = []

    for index, definition in enumerate(definitions):
        y0, y1, a0, a1, bow, full_width, stripe_width, twist = definition

        u = g.saturate((y - y0) / (y1 - y0))
        arch = 4.0 * u * (1.0 - u)

        curve = a0 + (a1 - a0) * u + bow * arch
        curve += twist * arch * (2.0 * u - 1.0)

        derivative = a1 - a0 + bow * (4.0 - 8.0 * u)

        derivative += twist * (
            (4.0 - 8.0 * u) * (2.0 * u - 1.0) +
            2.0 * arch
        )

        slope = derivative * radius / (y1 - y0)
        projection = g.sqrt(1.0 + slope * slope)

        signed = (angle - curve) * radius / projection

        root_length = S["scapular_start_lengths"][index]

        if not seated:
            root_length *= 1.19

        root_progress = g.saturate(
            (y - y0) / root_length
        )

        growth = root_progress * (
            1.30 - 0.30 * root_progress
        )

        if seated:
            decline = g.saturate((u - 0.45) / 0.55)

            taper = 1.0 - decline * (
                0.60 + 0.40 * decline
            )
        else:
            decline = g.saturate((u - 0.305) / 0.695)

            taper = 1.0 - decline * (
                0.69 + 0.31 * decline
            )

        width = full_width * growth * taper
        half_width = width * 0.5

        inner = signed + half_width
        outer = half_width - signed

        root = g.ramp(y - y0, -0.32, 1.06)
        termination = g.ramp(y - y1, 0.25, -1.06)

        envelope = (
            root * termination *
            g.ramp(width, 0.0, 0.68)
        )

        upper_boundary = g.ramp(
            inner, -half_border, half_border
        )

        lower_boundary = g.ramp(
            outer, -half_border, half_border
        )

        vane_mask = (
            upper_boundary * lower_boundary * envelope
        )

        start_fraction = S["scapular_starts"][index]

        if not seated:
            start_fraction *= 0.74

        stripe_start_y = (
            y0 + (y1 - y0) * start_fraction
        )

        start_distance = y - stripe_start_y

        stripe_growth = g.saturate(
            start_distance / (27.0 + index * 1.60)
        )

        stripe_growth *= 1.23 - 0.23 * stripe_growth

        white_width = stripe_width * growth * taper
        white_width *= 0.87 + 0.13 * arch
        white_width *= stripe_growth
        white_width *= 1.0 - 0.80 * g.ramp(u, 0.42, 0.97)

        white = g.ramp(
            inner - white_width,
            half_border, -half_border
        )

        white *= g.ramp(white_width, 0.025, 0.72)
        white *= g.ramp(start_distance, -0.20, 0.81)
        white *= g.ramp(u, 0.985, 0.800)

        seed = 13.72 + 8.43 * index

        grain = g.noise(
            y * 0.047 + signed * 0.071,
            signed * 0.32,
            seed, 1.14, 0.39
        )

        barbs = g.noise(
            y * 0.125 + abs(signed) * 0.177,
            signed * 0.56 + u * 0.35,
            seed + 7.82, 1.05, 0.37
        )

        tone = (
            0.31 + 0.19 * grain +
            0.14 * side_variation
        )

        dark = g.mix(
            "scapular_base", "scapular_blue", tone
        )

        blue_edge = g.ramp(outer, 2.6, 0.08)

        dark = g.mix(
            dark, "scapular_edge",
            blue_edge * 0.23
        )

        dark = g.mix(
            dark, "collar_edge",
            blue_edge * (0.16 + grain * 0.12)
        )

        pale = g.mix(
            "white_base", "scapular_white",
            0.59 + 0.32 * grain
        )

        vane_color = g.mix(dark, pale, white)

        value = 1.0 + (grain - 0.5) * 0.152
        value += (barbs - 0.5) * 0.121
        value += (side_variation - 0.5) * 0.031

        vane_color = g.multiply(vane_color, value)

        shaft_position = width * (
            0.075 - 0.031 * u
        )

        shaft_distance = abs(signed - shaft_position)

        shaft = g.ramp(
            shaft_distance,
            P["scapular_shaft"] * 0.79,
            P["scapular_shaft"] * 0.12
        )

        shaft *= g.ramp(u, 0.18, 0.34)
        shaft *= g.ramp(u, 0.96, 0.78)
        shaft *= g.ramp(width, 1.2, 5.5)
        shaft *= 1.0 - white

        vane_color = g.mix(
            vane_color, "shaft", shaft * 0.049
        )

        overlap = g.ramp(
            inner, -shadow_width - 0.48, -0.16
        )

        overlap *= g.ramp(inner, 0.62, -0.21)
        overlap *= envelope

        outer_shadow = g.ramp(outer, -1.95, 0.08)
        outer_shadow *= g.ramp(outer, 0.84, -0.09)
        outer_shadow *= envelope

        shadow = overlap * 0.070 + outer_shadow * 0.074

        color = g.multiply(color, 1.0 - shadow)
        color = g.mix(color, vane_color, vane_mask)

        section = signed / g.maximum(half_width, 0.48)
        convex = g.saturate(1.0 - section * section)

        vane_height = 0.50 + convex * 0.071
        vane_height += shaft * 0.032
        vane_height += (grain - 0.5) * 0.036
        vane_height += (barbs - 0.5) * 0.055

        height -= overlap * 0.039 + outer_shadow * 0.043
        height = g.blend(height, vane_height, vane_mask)

        vane_roughness = 0.676 + white * 0.146
        vane_roughness += (grain - 0.5) * 0.026
        vane_roughness += (barbs - 0.5) * 0.014
        vane_roughness -= blue_edge * (1.0 - white) * 0.064

        roughness = g.blend(
            roughness, vane_roughness, vane_mask
        )

        # Each pale shoulder covert has an individual curved tip.
        root_centre = signed - (
            0.18 * full_width +
            0.52 * math.sin(index * 1.39)
        )

        root_width = full_width * (
            0.64 + 0.045 * math.sin(index * 2.07)
        )

        cover_end = stripe_start_y + (
            2.5 + 2.2 * math.cos(index * 1.73)
        )

        root_along = cover_end - y

        root_taper = g.saturate(
            root_along / (13.0 + index * 0.91)
        )

        root_taper *= 1.28 - 0.28 * root_taper

        root_distance = (
            abs(root_centre) - root_width * root_taper
        )

        root_mask = g.ramp(
            root_distance + down["fringe"] * 1.10, 1.90, -1.50
        )

        root_mask *= g.ramp(root_along + down["fringe"] * 1.4, -0.60, 5.00)
        root_mask *= g.ramp(root_along, 37.0, 25.0)
        root_mask *= g.ramp(angle, 0.070, 0.215)

        # Keep the white coverts behind the collar.
        root_mask *= g.ramp(
            y,
            -63.0 if seated else -89.0,
            -49.0 if seated else -74.0
        )

        if index == 0:
            root_mask *= 0.50

        root_rim = g.ramp(
            abs(root_distance + 0.46), 1.19, 0.16
        )

        root_overlays.append((
            root_mask, root_rim, grain, barbs
        ))

    for root_mask, root_rim, grain, barbs in root_overlays:
        root_color = g.mix(
            "white_base", "cream",
            0.29 + 0.33 * grain
        )

        root_color = g.mix(
            root_color, "white", root_rim * 0.35
        )

        root_color = g.multiply(
            root_color,
            1.0 + down["value"] * 0.74 +
            (barbs - 0.5) * 0.092
        )

        color = g.mix(color, root_color, root_mask)

        height = g.blend(
            height,
            0.50 + root_rim * 0.063 +
            (down["height"] - 0.50) * 0.61,
            root_mask
        )

        roughness = g.blend(
            roughness, 0.835, root_mask
        )

    return color, height, roughness


# ---------------------------------------------------------------------------
# Feather-broken breast and belly pigmentation.
# ---------------------------------------------------------------------------

def smooth_minimum(g, a, b, radius):
    h = g.saturate(
        0.5 + 0.5 * (b - a) / radius
    )

    return (
        g.blend(b, a, h) -
        radius * h * (1.0 - h)
    )


def feather_transition(g, distance, down, width, reverse=False):
    # Continuous pigment depth carries the broad anatomical transition.
    # Only rounded feather faces and distal tips exchange local pigment.
    half = width * 0.5

    base_distance = distance
    base_distance += (down["broad"] - 0.5) * 3.8
    base_distance += (down["drift"] - 0.5) * 2.7

    base = g.ramp(
        base_distance, -half, half
    )

    envelope = g.ramp(
        abs(base_distance), half + 5.0, half * 0.26
    )

    local = down["warmth"] * 0.48
    local += down["tip_pigment"] * 0.38
    local += down["variation"] * 0.044
    local += (down["rim"] - down["shadow"]) * 0.029

    result = g.saturate(
        base + envelope * local
    )

    if reverse:
        return 1.0 - result

    return result


def breast_pigment(g, q, y, z, a, scale, down, silk, seated):
    region = down["broad"]

    shift = down["warp"] * 3.25
    shift += down["warmth"] * 3.1
    shift += (down["rim"] - down["shadow"]) * 1.4
    shift += silk["strand"] * 0.58

    transition = P["breast_transition"]

    if seated:
        # A broad continuous cream-to-buff transition follows the flank.
        front_boundary = -76.0 + 0.42 * (z - 4.0)

        front_distance = (
            y - front_boundary + shift * 0.38
        )

        front = feather_transition(
            g, front_distance, down, transition, True
        )

        upper = g.ramp(
            z + shift * 0.35, 1.0, 53.0
        )

        lower = g.ramp(
            z + shift * 0.53, 62.0, 8.0
        )

        rear = feather_transition(
            g, y - 46.0, down, 47.0
        )

        rear *= g.ramp(y, 124.0, 95.0)
        rear *= g.ramp(z + shift * 0.61, 31.0, -7.0)

        submerged = g.ramp(
            z + shift * 0.65, 8.0, -29.0
        )

        cream = g.mix(
            "light_flank", "cream",
            upper * (0.46 + region * 0.22)
        )

        cream = g.mix(
            cream, "flank_cream",
            g.ramp(z, 51.0, 12.0) * 0.63
        )

        warm = g.mix(
            "pale_buff", "breast", lower * 0.83
        )

        warm = g.mix(
            warm, "warm_buff",
            g.ramp(z + shift * 0.55, 50.0, 8.0) * 0.90
        )

        warm = g.mix(
            warm, "orange_buff",
            g.ramp(z + shift * 0.46, 30.0, -4.0) * 0.85
        )

        color = g.mix(
            cream, warm, front * (0.72 + lower * 0.28)
        )

        color = g.mix(color, "flank", rear * 0.75)

        low_buff = feather_transition(
            g, 13.0 - z, down, 38.0
        )

        low_buff *= 1.0 - front * 0.50

        color = g.mix(
            color, "warm_buff", low_buff * 0.70
        )

        color = g.mix(
            color, "cinnamon",
            submerged * (
                0.48 + 0.40 * g.ramp(a, 1.65, 2.57)
            )
        )

        chestnut = g.ramp(
            z + shift * 0.38, -4.0, -37.0
        )

        chestnut *= g.ramp(a, 1.89, 2.63)
        chestnut *= g.band(q, -76.0, 101.0, 35.0)

    else:
        depth = (a - 0.79) / 2.29
        depth += shift * 0.0036

        front_distance = (
            q + 48.0 - (a - 1.60) * 19.0
        )

        front_distance += shift * 0.38

        front = feather_transition(
            g, front_distance, down, transition, True
        )

        lower = g.ramp(depth, 0.16, 0.72)

        rear = feather_transition(
            g, q - 51.0, down, 48.0
        )

        rear *= g.ramp(q, 121.0, 93.0)
        rear *= g.ramp(a, 1.42, 2.19)
        rear *= g.ramp(a, 2.78, 2.21)

        upper = g.ramp(a, 2.06, 1.12)

        cream = g.mix(
            "flank_cream", "cream",
            upper * (0.51 + region * 0.21)
        )

        warm = g.mix(
            "pale_buff", "breast",
            g.ramp(depth, 0.07, 0.42)
        )

        warm = g.mix(
            warm, "warm_buff",
            g.ramp(depth, 0.25, 0.58)
        )

        warm = g.mix(
            warm, "orange_buff",
            g.ramp(depth, 0.48, 0.73)
        )

        color = g.mix(
            cream, warm, front * (0.69 + lower * 0.31)
        )

        color = g.mix(color, "flank", rear * 0.70)

        low_buff = feather_transition(
            g, (a - 2.10) * 56.0,
            down, 38.0
        )

        color = g.mix(
            color, "buff", low_buff * 0.62
        )

        cinnamon = g.ramp(depth, 0.58, 0.91)

        color = g.mix(color, "cinnamon", cinnamon)

        chestnut = g.ramp(depth, 0.75, 1.04)
        chestnut *= g.band(q, -76.0, 101.0, 35.0)

    color = g.mix(
        color, "chestnut", chestnut * 0.88
    )

    # Only the buff parts carry darker feather centres, the white flank stays white.
    belly_free = g.ramp(z, 22.0, 44.0) if seated else g.ramp(a, 1.75, 1.35)

    warm_vanes = g.saturate(
        down["base"] * 0.25 +
        down["warmth"] * 0.21 + 0.042
    )

    color = g.mix(
        color, "warm_buff", warm_vanes * 0.22 * (1.0 - belly_free)
    )

    color = g.mix(
        color, "cream", down["rim"] * 0.05
    )

    radius = (
        (scale - 5.90 * 0.18) *
        (P["body_width"] / 0.82)
    )

    radius = g.maximum(
        28.0, g.minimum(72.0, radius)
    )

    front_end, rear_end = P["belly_ends"]

    centre_angle = P["belly_angle"]
    centre_angle += 0.19 * g.ramp(q, -6.0, -63.0)
    centre_angle += 0.18 * g.ramp(q, 45.0, 95.0)

    lateral_distance = (a - centre_angle) * radius

    distance = smooth_minimum(
        g, lateral_distance, q - front_end, 20.0
    )

    distance = smooth_minimum(
        g, distance, rear_end - q, 20.0
    )

    if seated:
        distance = smooth_minimum(
            g, distance, -z - 22.0, 13.5
        )

    distance += (down["curl"] - 0.5) * 3.2
    distance += down["fringe"] * 0.74

    belly = feather_transition(
        g, distance, down, P["belly_transition"]
    )

    belly_color = g.mix(
        "chestnut", "belly",
        0.80 + (region - 0.5) * 0.10
    )

    color = g.mix(
        color, belly_color, belly * 0.95
    )

    return color, belly


def breast_spot(g, y, z, a, sn, down, silk, seated):
    sy, sz, rx, rz = (
        P["spot_sitting"] if seated else P["spot_flight"]
    )

    edge_flow = g.noise(
        y * 0.21, z * 0.34,
        sn * 4.2 + 43.7, 1.15, 0.40
    )

    fine_flow = g.noise(
        y * 0.19 + z * 0.04,
        z * 0.55,
        sn * 3.73 + 14.32, 1.05, 0.37
    )

    u = (
        y - sy + silk["strand"] * 0.48
    ) / rx

    v = (
        z - sz + (silk["sweep"] - 0.5) * 0.54
    ) / rz

    distance = g.sqrt(u * u + v * v)

    distance += (edge_flow - 0.5) * 1.05
    distance += (fine_flow - 0.5) * 0.85
    distance += down["fringe"] * 0.13 - down["rim"] * 0.10

    spot = g.ramp(distance, 1.60, 0.35) * 0.90

    spot *= g.ramp(a, 0.76, 1.18)
    spot *= g.ramp(a, 3.08, 2.70)

    return spot


def neck_and_collar(g, seated, q, y, z, x, a, edge,
                    face_color, face_height, face_roughness,
                    body_color, body_height, body_roughness,
                    down, silk):
    strand = silk["strand"]

    if seated:
        lower, upper = P["sitting_collar"]

        rise = 0.93 * g.ramp(y, -125.0, -72.0)
        level = z - rise + edge * 0.48

        upper_mask = g.ramp(
            level - upper, 1.92, -1.92
        )

        lower_mask = g.ramp(
            level - lower, 2.10, -2.10
        )

        neck_region = g.ramp(q, -154.0, -131.0)

        into_collar = upper_mask * neck_region

        dorsal = g.ramp(a, 0.85, 0.16)
        dorsal *= g.ramp(q, -115.0, -94.0)

        into_collar = g.maximum(
            into_collar,
            dorsal * g.ramp(z, 106.0, 84.0)
        )

        out_of_collar = (
            lower_mask * g.ramp(q, -128.0, -108.0)
        )

        out_of_collar = g.maximum(
            out_of_collar, g.ramp(q, -95.0, -73.0)
        )

    else:
        front, rear = P["flight_collar"]

        qf = q - edge * 0.61

        collar_front = (
            front - 1.15 * g.ramp(a, 1.31, 2.65)
        )

        collar_back = (
            rear + 0.94 * g.ramp(a, 1.80, 2.90)
        )

        into_collar = g.ramp(
            qf - collar_front, -2.12, 2.12
        )

        out_of_collar = g.ramp(
            qf - collar_back, -2.36, 2.36
        )

    collar_color = g.mix(
        "collar", "navy", g.ramp(a, 2.70, 0.30)
    )

    collar_color = g.mix(
        collar_color, "throat",
        g.ramp(a, 2.00, 3.00) * 0.47
    )

    blue = down["edge_blue"] * (
        0.36 + 0.18 * down["broad"]
    )

    blue += g.ramp(
        silk["long"], 0.15, 0.46
    ) * 0.046

    collar_color = g.mix(
        collar_color, "collar_edge",
        g.saturate(blue)
    )

    collar_value = 1.0 + down["value"] * 0.87
    collar_value += down["grain"] * 0.76
    collar_value += strand * 0.135
    collar_value += (silk["sweep"] - 0.5) * 0.044

    collar_color = g.multiply(
        collar_color, collar_value
    )

    collar_height = (
        0.50 + (down["height"] - 0.50) * 0.62
    )

    collar_height += strand * 0.053

    collar_roughness = 0.667 + strand * 0.034
    collar_roughness -= down["edge_blue"] * 0.110

    throat_color = g.mix(
        face_color, collar_color, into_collar
    )

    throat_roughness = g.blend(
        face_roughness, collar_roughness, into_collar
    )

    color = g.mix(
        throat_color, body_color, out_of_collar
    )

    roughness = g.blend(
        throat_roughness, body_roughness, out_of_collar
    )

    # Anatomical relief stays independent of the black pigment boundary.
    neck_blend = g.ramp(q, -147.0, -116.0)
    trunk_blend = g.ramp(q, -115.0, -76.0)

    throat_height = g.blend(
        face_height, collar_height, neck_blend
    )

    height = g.blend(
        throat_height, body_height, trunk_blend
    )

    return color, height, roughness


def body_material(seated):
    g = Graph(
        "FloatingPlumage" if seated else "FlightPlumage"
    )

    y, q, z = g.attr("bird_form")
    travel, sn, cs = g.attr("bird_flow")
    x, bill_boundary, seam = g.attr("bird_extra")
    along, across, scale = g.attr("bird_tract")

    a = abs(g.math("ARCTAN2", sn, cs))

    silk = silky_flow(g, travel, sn, cs, 12.8)

    down = body_down(
        g, along, across, sn, cs, silk, q
    )

    broad = silk["broad"]
    strand = silk["strand"]
    fringe = silk["fringe"]

    edge_variation = (
        fringe * 0.93 +
        (broad - 0.5) * 1.14
    )

    edge_variation += down["fringe"] * 0.98

    qf = q - edge_variation

    af = a + (silk["sweep"] - 0.5) * 0.031
    af += strand * 0.021
    af += (silk["soft"] - 0.5) * 0.016
    af += down["fringe"] * 0.009

    color, belly = breast_pigment(
        g, q, y, z, a, scale, down, silk, seated
    )

    if seated:
        shoulder = g.ramp(y, -102.0, -64.0)
        shoulder *= g.ramp(y, 135.0, 106.0)
        shoulder *= g.ramp(af, 2.03, 1.24)

        shoulder *= g.ramp(
            z + down["fringe"] * 1.60,
            9.0, 34.0
        )

    else:
        shoulder_t = g.saturate(
            (qf + 92.0) / 172.0
        )

        shoulder_lower = 1.48 - 0.29 * shoulder_t

        shoulder_lower += (
            0.145 * g.sin(shoulder_t * math.pi)
        )

        shoulder = g.ramp(qf, -111.0, -86.0)
        shoulder *= g.ramp(qf, 116.0, 57.0)

        shoulder *= g.ramp(
            af - shoulder_lower, 0.235, -0.19
        )

    mantle_white = g.mix(
        "white_base", "cream",
        0.36 + down["broad"] * 0.39
    )

    mantle_white = g.mix(
        mantle_white, "white",
        0.16 + 0.22 * down["drift"]
    )

    mantle_white = g.mix(
        mantle_white, "white_shade",
        down["shadow"] * 0.12
    )

    if seated:
        shoulder_cream = g.mix(
            mantle_white, "shoulder_cream",
            g.ramp(y, -40.0, -97.0) * 0.52
        )
    else:
        shoulder_cream = g.mix(
            mantle_white, "shoulder_cream",
            g.ramp(af, 0.86, 1.65) * 0.34
        )

    color = g.mix(
        color, shoulder_cream, shoulder
    )

    if seated:
        dorsal_width = (
            8.6 + 4.1 * g.ramp(y, -65.0, 17.0)
        )

        dorsal_distance = abs(x) - dorsal_width

        back = g.ramp(
            dorsal_distance + edge_variation * 0.34,
            2.95, -2.45
        )

        back *= g.ramp(y, -85.0, -66.0)
        back *= g.ramp(cs, 0.15, 0.68)

    else:
        back_width = (
            0.191 + 0.151 * g.ramp(qf, -86.0, 53.0)
        )

        back = g.ramp(
            af - back_width, 0.12, -0.106
        )

    back_color = g.mix(
        "scapular_base", "scapular_blue",
        0.24 + 0.27 * down["broad"]
    )

    back_color = g.mix(
        back_color, "collar_edge",
        down["edge_blue"] * 0.38
    )

    color = g.mix(color, back_color, back)

    rump_boundary = (
        P["rump"] - 15.0 * g.ramp(af, 1.5, 2.95)
    )

    rump_boundary -= 13.0 * g.ramp(af, 0.90, 0.15)

    if seated:
        rump_boundary += (
            15.0 * g.ramp(af, 0.81, 1.62)
        )

    rump = g.ramp(
        qf - rump_boundary, -8.5, 8.5
    )

    rump_color = g.mix(
        "rump", "tail_edge",
        down["rim"] * 0.095
    )

    color = g.mix(color, rump_color, rump)

    spot = breast_spot(
        g, y, z, af, sn, down, silk, seated
    )

    color = g.mix(color, "black", spot)

    value = 1.0 + down["value"] + down["grain"]
    value += strand * 0.022
    value += (broad - 0.5) * 0.023

    color = g.multiply(color, value)

    height = down["height"]

    roughness = 0.845 + strand * 0.031
    roughness += (broad - 0.5) * 0.027
    roughness += down["fibres"] * 0.022

    roughness -= back * (
        0.142 + down["edge_blue"] * 0.085
    )

    roughness -= rump * 0.032
    roughness -= down["rim"] * 0.019

    color, height, roughness = painted_scapulars(
        g, seated, color, height, roughness, down
    )

    zh = z - (
        S["head_offset"][1] if seated else 0.0
    )

    face_color, face_height, eye_patch, chin, face_noise = (
        head_pigment(
            g, q, zh, x, sn, cs, a,
            bill_boundary, silk, seated
        )
    )

    face_roughness = 0.838 + strand * 0.036
    face_roughness -= eye_patch * 0.019
    face_roughness -= chin * 0.042

    color, height, roughness = neck_and_collar(
        g, seated, q, y, z, x, af, edge_variation,
        face_color, face_height, face_roughness,
        color, height, roughness, down, silk
    )

    tail = g.ramp(q, 135.0, 156.0)

    tail_index = across
    tail_along = (q - 132.0) / 93.0

    tv, th, te, ts = flight_feathers(
        g, tail_index, tail_along, 83.0
    )

    if seated:
        tail_fraction = g.fract(tail_index)

        edge_distance = g.minimum(
            tail_fraction, 1.0 - tail_fraction
        )

        pale_edge = g.ramp(
            edge_distance, 0.19, 0.025
        )

        pale_edge *= g.ramp(q, 149.0, 177.0)

        tail_color = g.mix(
            "tail", "tail_edge",
            te * 0.24 + pale_edge * 0.17 + ts * 0.095
        )
    else:
        tail_color = g.mix(
            "tail", "tail_edge",
            te * 0.26 + ts * 0.090
        )

    tail_color = g.multiply(tail_color, tv)

    color = g.mix(color, tail_color, tail)
    height = g.blend(height, th, tail)

    tail_roughness = 0.803 + strand * 0.039
    tail_roughness += (broad - 0.5) * 0.031

    roughness = g.blend(
        roughness, tail_roughness, tail
    )

    roughness = g.maximum(
        0.54, g.minimum(0.89, roughness)
    )

    bill_color, bill_roughness, bill_height = (
        bill_surface_material(
            g, q, x, seam, sn, cs, bill_boundary
        )
    )

    bill_edge = bill_boundary + (face_noise - 0.5) * 0.71
    bill_edge += strand * 0.38

    bill_mask = g.ramp(
        bill_edge, 1.13, -0.97
    )

    color = g.mix(color, bill_color, bill_mask)

    roughness = g.blend(
        roughness, bill_roughness, bill_mask
    )

    height = g.blend(
        height, 0.50 + (bill_height - 0.50) * 0.55, bill_mask
    )

    return g.finish(
        color, roughness, height,
        strength=0.50,
        distance=0.00085
    )


# ---------------------------------------------------------------------------
# Spread wing coverts, secondaries and hand feathers.
# ---------------------------------------------------------------------------

def wing_material():
    g = Graph("SpreadWingPlumage")

    s, t, orientation = g.attr("bird_form")
    x, y, chord = g.attr("bird_flow")
    side, thickness, distal = g.attr("bird_extra")

    leading_u, leading_v, chord_length = g.attr(
        "bird_tract"
    )

    upper = g.ramp(orientation, -0.32, 0.32)

    drift = g.noise(
        s * 0.39, t * 2.65,
        side * 0.22 + 53.1,
        1.40, 0.44
    )

    along = t * (4.95 + distal * 0.92)
    along += 0.25 * g.sin(s * 0.61)
    along += distal * 0.31

    across = (
        s * 1.33 - t * (0.39 + distal * 0.63)
    )

    cover = feather_field(g, along, across, 27.6)

    little = feather_field(
        g,
        leading_u * 0.96 + leading_v * 0.11,
        leading_v - leading_u * 0.14,
        37.2
    )

    marginal = g.ramp(t, 0.39, 0.105)
    marginal *= g.ramp(s, 10.25, 7.55)

    marginal = g.maximum(
        marginal,
        g.ramp(s, 2.80, 0.35) *
        g.ramp(t, 0.61, 0.21)
    )

    warp_t = (
        cover["warp"] * 0.032 +
        (drift - 0.5) * 0.022
    )

    tc = t - warp_t

    vane_index = (
        s + (1.0 - t) * 0.071 *
        g.sin(s * 1.31)
    )

    vane_index += (1.0 - t) * distal * 0.20

    value, vane_height, edge, shaft = flight_feathers(
        g, vane_index, t, 19.4
    )

    quill_hand = g.ramp(
        vane_index + (drift - 0.5) * 0.075,
        P["hand"] - 0.145,
        P["hand"] + 0.165
    )

    secondary = g.mix(
        "navy", "speculum", g.ramp(t, 0.47, 0.85)
    )

    secondary = g.mix(
        secondary, "blue_edge",
        edge * 0.33 + shaft * 0.14
    )

    white_boundary = P["white_edge"]

    white_boundary += 0.010 * g.sin(vane_index * TAU)
    white_boundary += (drift - 0.5) * 0.014

    white_edge = g.ramp(
        tc - white_boundary, -0.023, 0.023
    )

    secondary = g.mix(
        secondary, "white_base", white_edge
    )

    primary = g.mix(
        "primary", "primary_tip",
        g.ramp(t, 0.54, 0.99)
    )

    primary = g.mix(
        primary, "primary_edge",
        edge * 0.32 + shaft * 0.135
    )

    upper_vanes = g.mix(
        secondary, primary, quill_hand
    )

    upper_vanes = g.multiply(upper_vanes, value)

    lower_vanes = g.mix(
        "underwing", "under_tip",
        g.ramp(t + quill_hand * 0.18, 0.55, 1.08)
    )

    lower_vanes = g.multiply(
        lower_vanes, 0.23 + value * 0.77
    )

    vanes = g.mix(
        lower_vanes, upper_vanes, upper
    )

    forewing = g.mix(
        "white_base", "cream",
        0.31 + 0.48 * cover["broad"]
    )

    under_cover = g.mix(
        "ivory", "white_base",
        0.61 + cover["broad"] * 0.30
    )

    terminal_coordinate = (
        t * 5.65 +
        (s - 8.15) * 0.27 +
        (drift - 0.5) * 0.20
    )

    terminal_row = g.floor(terminal_coordinate)
    terminal_local = g.fract(terminal_coordinate) - 0.5

    terminal_length = g.hash(
        terminal_row, 43.2, 6.7
    )

    terminal_curve = g.hash(
        terminal_row, 19.7, 5.2
    )

    terminal_cap = 0.26 + terminal_length * 0.32

    terminal_cap -= (
        terminal_local * terminal_local *
        (1.15 + terminal_curve * 0.85)
    )

    terminal_fade = g.ramp(
        abs(terminal_local), 0.50, 0.33
    )

    distal_boundary = 9.18 - 1.38 * t - 0.84 * t * t

    distal_boundary += terminal_cap * terminal_fade
    distal_boundary += 0.15 * g.sin(t * 7.85 + 0.47)
    distal_boundary += cover["warp"] * 0.195

    cover_hand = g.ramp(
        s - distal_boundary, -0.175, 0.185
    )

    cover_hand = g.maximum(
        cover_hand,
        g.ramp(t, 0.375, 0.42) *
        g.ramp(s, 8.15, 8.45)
    )

    cover_color = g.mix(
        under_cover, forewing, upper
    )

    hand_cover = g.mix(
        "primary", "primary_tip",
        g.ramp(s, 9.15, 13.90) * 0.56
    )

    hand_cover = g.mix(
        hand_cover, "primary_edge",
        edge * 0.21 + shaft * 0.105
    )

    cover_color = g.mix(
        cover_color, hand_cover, cover_hand * upper
    )

    cover_color = g.mix(
        cover_color, "white_shade",
        cover_hand * (1.0 - upper) * 0.69
    )

    white_cover = (1.0 - cover_hand) * upper

    margin_shadow = g.blend(
        cover["shadow"], little["shadow"], marginal
    )

    margin_rim = g.blend(
        cover["rim"], little["rim"], marginal
    )

    margin_shaft = g.blend(
        cover["shaft"], little["shaft"], marginal
    )

    margin_fibres = g.blend(
        cover["fibres"], little["fibres"], marginal
    )

    cover_color = g.mix(
        cover_color, "white_shade",
        margin_shadow * white_cover * 0.078
    )

    cover_color = g.mix(
        cover_color, "white",
        margin_shaft * white_cover * 0.12
    )

    cover_value = g.blend(
        cover["value"], little["value"], marginal
    )

    cover_value *= 0.65 - white_cover * 0.22
    cover_value += margin_rim * 0.009
    cover_value += margin_shaft * 0.015
    cover_value += margin_fibres * 0.103
    cover_value += (cover["broad"] - 0.5) * 0.034

    cover_color = g.multiply(
        cover_color, 1.0 + cover_value
    )

    boundary = P["speculum"] + 0.092 * (1.0 - upper)
    boundary -= 0.19 * g.ramp(s, 7.9, 13.8)
    boundary += 0.027 * g.sin(s * 0.72)
    boundary += (cover["face"] - 0.35) * 0.021

    cover_mask = g.ramp(
        tc - boundary, 0.032, -0.032
    )

    cover_mask = g.maximum(
        cover_mask, g.ramp(s, 0.45, -0.75)
    )

    contact = g.band(
        tc - boundary, -0.010, 0.054, 0.027
    )

    contact *= g.ramp(s, -0.55, 0.80)

    color = g.mix(
        vanes, cover_color, cover_mask
    )

    color = g.multiply(
        color, 1.0 - contact * 0.083
    )

    cover_height = g.blend(
        cover["height"], little["height"], marginal
    )

    cover_height = 0.50 + (
        cover_height - 0.50
    ) * (0.52 - white_cover * 0.29)

    cover_height += margin_fibres * 0.032

    height = g.blend(
        vane_height, cover_height, cover_mask
    )

    height -= contact * 0.033

    roughness = 0.755 + cover_mask * 0.076
    roughness += cover["variation"] * 0.041

    roughness -= (
        upper * (1.0 - quill_hand) *
        (1.0 - cover_mask) * 0.052
    )

    roughness = g.maximum(
        0.68, g.minimum(0.89, roughness)
    )

    return g.finish(
        color, roughness, height, 0.36, 0.00055
    )


# ---------------------------------------------------------------------------
# Folded quills, glossy recessed eyes and tucked feet.
# ---------------------------------------------------------------------------

def folded_wing_material():
    g = Graph("CrossedPrimaryTips")

    y, t, orientation = g.attr("bird_form")
    side, thickness, station = g.attr("bird_extra")

    u = (y - 99.0) / 102.0

    drift = g.noise(
        u * 3.15, t * 4.85,
        side * 0.71 + 39.5,
        1.35, 0.41
    )

    quill_index = t * 3.6 + 0.21 * u
    quill_index += 0.13 * g.sin(u * 2.5)
    quill_index += (drift - 0.5) * 0.044

    value, vane_height, edge, shaft = flight_feathers(
        g, quill_index, u, 67.2
    )

    base = g.mix(
        "folded_dark", "folded_blue",
        0.23 + drift * 0.41
    )

    primary = g.mix(
        "primary", "primary_tip",
        g.ramp(u, 0.41, 0.96)
    )

    primary = g.mix(
        primary, "primary_edge",
        edge * 0.21 + shaft * 0.088
    )

    distal = g.ramp(u, 0.15, 0.82)

    color = g.mix(base, primary, distal)

    color = g.multiply(
        color, 0.29 + value * 0.71
    )

    underside = g.ramp(
        orientation, 0.25, -0.55
    )

    shade = 1.0 - underside * 0.115

    crossing = g.ramp(u, 0.64, 0.88)
    crossing *= g.ramp(t, 0.53, 0.0)
    crossing *= g.ramp(side, 0.0, -1.0)

    shade -= crossing * 0.10

    color = g.multiply(color, shade)

    roughness = 0.774 + distal * 0.035
    roughness += (drift - 0.5) * 0.041
    roughness += underside * 0.025

    return g.finish(
        color, roughness, vane_height, 0.32, 0.00048
    )


def eye_material():
    g = Graph("WetDarkChestnutEye")

    u, v, height = g.attr("bird_form")

    radius = g.sqrt(u * u + v * v)

    iris_tone = g.noise(
        u * 2.35, v * 2.35,
        5.7, 1.05, 0.38
    )

    iris = g.mix(
        "iris_inner", "iris",
        g.ramp(radius, 0.43, 0.80)
    )

    iris = g.multiply(
        iris, 0.91 + iris_tone * 0.148
    )

    color = g.mix(
        "pupil", iris,
        g.ramp(radius, 0.49, 0.65)
    )

    lid = g.ramp(radius, 0.848, 0.969)

    color = g.mix(color, "eye_rim", lid)

    outer_lid = g.ramp(radius, 0.96, 1.055)

    color = g.mix(
        color, "eye_lid", outer_lid * 0.54
    )

    highlight_u = (u + 0.265) / 0.112
    highlight_v = (v - 0.365) / 0.103

    highlight = g.ramp(
        highlight_u * highlight_u +
        highlight_v * highlight_v,
        1.68, 0.105
    )

    highlight *= g.ramp(height, 0.12, 0.32)

    color = g.mix(
        color, "eye_glint", highlight * 0.51
    )

    roughness = 0.05 + outer_lid * 0.108

    return g.finish(color, roughness)


def feet_material():
    g = Graph("TuckedFeet")

    x, t, z = g.attr("bird_form")

    tone = g.noise(
        x * 1.55, t * 4.35, z * 1.40,
        1.3, 0.44
    )

    color = g.mix(
        "feet", "foot_edge", tone * 0.61
    )

    return g.finish(
        color, 0.73, tone, 0.085, 0.00017
    )


def make_materials():
    MATERIALS["flight"] = body_material(False)
    MATERIALS["seated"] = body_material(True)
    MATERIALS["wing"] = wing_material()
    MATERIALS["folded"] = folded_wing_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["feet"] = feet_material()


# ---------------------------------------------------------------------------
# Assembly and validation.
# ---------------------------------------------------------------------------

def build():
    make_materials()

    bird = body()
    left = wing(1)
    right = wing(-1)
    afloat = sitting()

    left.parent = bird
    right.parent = bird
    afloat.parent = bird

    objects = (bird, left, right, afloat)

    total = 0

    for obj in objects:
        mesh = obj.data

        mesh.calc_loop_triangles()

        total += len(mesh.loop_triangles)

        assert mesh.attributes["detail"].domain == 'FACE'
        assert mesh.attributes["detail"].data_type == 'FLOAT'

        for name in (
            "bird_form",
            "bird_flow",
            "bird_extra",
            "bird_tract",
            "bird_space",
            "bird_brush",
        ):
            assert mesh.attributes[name].domain == 'POINT'
            assert mesh.attributes[name].data_type == 'FLOAT_VECTOR'

        assert len(mesh.uv_layers) == 0
        assert len(mesh.materials) > 0
        assert len(mesh.polygons) > 0
        assert len(obj.modifiers) == 0

        for material in mesh.materials:
            nodes = material.node_tree.nodes

            principled = [
                node for node in nodes
                if node.type == 'BSDF_PRINCIPLED'
            ]

            assert len(principled) == 1

            assert (
                principled[0].inputs["Metallic"].default_value
                == 0.0
            )

    assert total <= S["triangle_limit"], (
        "Triangle budget exceeded: %d" % total
    )

    assert len(objects) == 4

    assert bird.name == S["name"]
    assert left.name == "Move_LeftWing"
    assert right.name == "Move_RightWing"
    assert afloat.name == "Move_Sitting"

    sx, sy, sz = S["shoulder"]

    expected_left = V((sx * U, sy * U, sz * U))
    expected_right = V((-sx * U, sy * U, sz * U))

    expected_sitting = V((
        0.0, 0.0, -S["separation"]
    ))

    assert bird.location.length < 0.000001

    assert (
        left.location - expected_left
    ).length < 0.000001

    assert (
        right.location - expected_right
    ).length < 0.000001

    assert (
        afloat.location - expected_sitting
    ).length < 0.000001

    body_y = [
        v.co.y for v in bird.data.vertices
    ]

    assert abs(
        min(body_y) + S["length"] * U * 0.5
    ) < 0.000001

    assert abs(
        max(body_y) - S["length"] * U * 0.5
    ) < 0.000001

    left_tip = (
        max(v.co.x for v in left.data.vertices) +
        left.location.x
    )

    right_tip = (
        min(v.co.x for v in right.data.vertices) +
        right.location.x
    )

    assert abs(
        left_tip - right_tip - S["span"] * U
    ) < 0.000001

    left_root = min(
        v.co.x for v in left.data.vertices
    )

    right_root = max(
        v.co.x for v in right.data.vertices
    )

    assert left_root <= -0.020
    assert right_root >= 0.020

    waterline_belly = min(
        v.co.z for v in afloat.data.vertices
    )

    sitting_crown = max(
        v.co.z for v in afloat.data.vertices
    )

    assert abs(waterline_belly + 0.048) < 0.002
    assert abs(sitting_crown - 0.1485) < 0.003

    assert tuple(afloat["place"]) == (0.0, 0.0, 0.0)

    return objects


build()
