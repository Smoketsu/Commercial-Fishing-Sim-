import bpy
import bmesh
import mathutils
import math
import random


# Marbled murrelet, Brachyramphus marmoratus, breeding plumage.
# Anatomical coordinates are in millimetres. Colours are sRGB.
SPECIES = {
    "name": "MarbledMurrelet",
    "seed": 38417,
    "unit": 0.001,
    "triangle_limit": 6600,

    "shoulder": (28.0, -22.0, 13.0),
    "sitting_origin": (0.0, 0.0, -0.300),
    "sitting_head_offset": (30.0, 40.0),
    "sitting_head_angle": -6.0,
    "head_pivot": (-94.0, 17.5),
    "nose": (-108.05, 16.9),

    # Y, half width, ventral Z, dorsal Z, circumference samples.
    "head": [
        (-107.50,  4.40, 13.50, 20.35, 12),
        (-105.60,  8.55, 10.00, 22.80, 16),
        (-102.30, 12.50,  6.45, 26.00, 20),
        ( -98.10, 15.65,  3.45, 29.50, 24),
        ( -94.00, 17.22,  1.60, 32.52, 24),
        ( -89.00, 18.20,  0.10, 35.45, 24),
        ( -84.00, 18.60, -0.90, 36.90, 24),
    ],

    "flight": [
        (-80.5, 18.65,  -1.60, 37.15, 24),
        (-77.0, 18.72,  -2.85, 36.45, 20),
        (-72.0, 19.20,  -5.20, 35.10, 20),
        (-67.0, 20.65,  -8.65, 34.25, 20),
        (-62.0, 22.95, -13.15, 33.95, 20),
        (-56.0, 26.25, -18.90, 34.30, 20),
        (-50.0, 29.65, -24.10, 35.10, 20),
        (-43.0, 33.05, -28.85, 36.00, 24),
        (-36.0, 35.55, -32.20, 36.90, 24),
        (-29.0, 37.05, -34.55, 37.45, 24),
        (-22.0, 37.85, -36.05, 37.65, 24),
        (-14.0, 38.55, -37.00, 37.50, 24),
        ( -5.0, 38.95, -37.40, 37.00, 24),
        (  5.0, 38.85, -37.15, 36.00, 24),
        ( 16.0, 37.95, -35.95, 34.55, 24),
        ( 28.0, 35.95, -33.40, 32.35, 24),
        ( 40.0, 32.90, -29.65, 29.40, 24),
        ( 51.0, 29.55, -25.10, 26.15, 24),
        ( 61.0, 26.05, -20.10, 22.95, 20),
        ( 70.0, 22.95, -15.30, 19.65, 20),
        ( 78.0, 20.30, -10.65, 16.55, 20),
        ( 85.0, 18.40,  -6.10, 13.90, 20),
        ( 91.0, 17.20,  -2.20, 11.95, 20),
        ( 97.0, 16.45,   1.20, 10.65, 20),
        (104.0, 16.10,   3.75,  9.95, 24),
        (111.0, 15.20,   5.45,  9.65, 24),
        (118.0, 13.00,   6.65,  9.55, 32),
        (124.0,  8.60,   8.20,  9.00, 32),
    ],

    # Dorsal Y,Z, ventral Y,Z, half width, circumference samples.
    # Optional final five entries describe the folded wing tract:
    # upper latitude, lower latitude, fullness, tip lift, longitudinal progress.
    "sitting": [
        (-48.40, 73.57, -62.12, 29.57, 20.19, 20),
        (-44.96, 72.30, -62.75, 28.43, 21.47, 20),
        (-41.66, 70.68, -63.37, 27.28, 22.65, 20),
        (-38.47, 68.75, -63.97, 26.11, 23.77, 20),
        (-35.37, 66.61, -64.54, 24.94, 24.85, 20),
        (-32.32, 64.30, -65.09, 23.75, 25.90, 20),
        (-29.29, 61.91, -65.59, 22.56, 26.92, 20),
        (-26.27, 59.51, -66.05, 21.34, 27.92, 20),
        (-23.21, 57.16, -66.44, 20.12, 28.90, 20),
        (-20.10, 54.93, -66.77, 18.88, 29.86, 20),
        (-16.91, 52.89, -67.03, 17.62, 30.81, 24),
        (-13.60, 51.12, -67.20,  16.35, 31.75, 28),
        ( -9.00, 47.75, -66.20,   9.43, 33.80, 32),

        ( -4.00, 44.85, -63.90,   2.10, 35.40, 36,
          0.168, 0.585, 0.10, 0.00, 0.015),
        (  2.00, 42.40, -59.75,  -5.60, 36.65, 36,
          0.172, 0.582, 0.32, 0.00, 0.062),
        (  9.00, 40.50, -52.50, -14.20, 37.65, 36,
          0.177, 0.578, 0.62, 0.00, 0.122),
        ( 17.00, 39.28, -42.00, -21.75, 38.30, 36,
          0.180, 0.573, 0.88, 0.00, 0.190),
        ( 26.00, 38.65, -29.00, -27.00, 38.65, 36,
          0.177, 0.564, 1.00, 0.00, 0.270),
        ( 35.00, 38.05, -14.00, -29.65, 38.50, 36,
          0.170, 0.552, 1.00, 0.00, 0.352),
        ( 44.00, 37.35,   3.00, -30.00, 37.85, 36,
          0.162, 0.536, 1.00, 0.00, 0.435),
        ( 52.00, 36.55,  18.50, -28.65, 36.35, 36,
          0.151, 0.514, 0.98, 0.05, 0.510),
        ( 60.00, 35.45,  32.00, -25.60, 34.30, 36,
          0.140, 0.488, 0.95, 0.18, 0.582),
        ( 67.00, 33.95,  44.50, -21.15, 31.80, 36,
          0.128, 0.458, 0.92, 0.42, 0.645),
        ( 73.00, 32.30,  55.50, -15.65, 29.05, 36,
          0.116, 0.425, 0.90, 0.80, 0.703),
        ( 79.00, 30.75,  65.50,  -9.30, 26.15, 36,
          0.105, 0.395, 0.88, 1.25, 0.758),
        ( 84.00, 29.60,  74.00,  -2.60, 23.60, 36,
          0.095, 0.365, 0.86, 1.80, 0.806),
        ( 89.00, 28.85,  81.50,   4.15, 21.25, 36,
          0.088, 0.340, 0.83, 2.45, 0.850),
        ( 94.00, 28.60,  88.50,  10.15, 19.20, 36,
          0.083, 0.317, 0.80, 3.10, 0.890),
        ( 99.00, 28.90,  95.00,  15.55, 17.55, 36,
          0.080, 0.294, 0.75, 3.05, 0.928),
        (103.50, 29.65, 100.50,  19.95, 16.45, 36,
          0.082, 0.278, 0.66, 2.50, 0.959),
        (108.00, 30.70, 106.40,  23.45, 15.85, 36,
          0.095, 0.262, 0.42, 1.50, 0.982),
        (112.50, 31.85, 112.00,  26.70, 14.60, 32,
          0.110, 0.250, 0.12, 0.35, 1.000),
        (117.00, 33.00, 117.00,  30.60, 12.40, 32),
        (122.00, 33.90, 122.00,  33.10,  8.20, 32),
    ],

    "shoulder_swell": {
        "amplitude": 3.30,
        "centre": -24.0,
        "length": 24.5,
        "latitude": 0.385,
        "width": 0.151,
        "mantle": 1.15,
    },

    "folded": {
        "swell": 3.90,
        "lip": 1.70,
        "mantle_swell": 0.85,
        "quill_relief": 0.24,
        "lower_lip": 0.875,
        "lip_width": 0.105,
        "tract_count": 7.15,
        "tip_count": 3.15,
    },

    "tail": {
        "flight_flat": (96.0, 118.0),
        "sitting_flat": (103.0, 117.0),
        "flight_begin": 93.0,
        "sitting_begin": 98.0,
        "tip_offsets": [
            -4.30, -2.99, -1.85, -0.89, -0.10, 0.51, 0.95, 1.21, 1.30, 1.21, 0.95, 0.51, -0.10, -0.89, -1.85, -2.99, -4.30
        ],
        "feather_count": 8.0,
    },

    "eye": {
        "y": -94.55,
        "z": 20.45,
        "radius_y": 2.65,
        "radius_z": 2.47,
        "dome": 1.25,
        "back_depth": 2.60,
        "segments": 16,
        "rings": [
            (0.66,  1.000),
            (0.93, -0.050),
            (1.11, -0.900),
        ],
    },

    # Y, half width, lower Z, gape Z, upper Z.
    "bill": [
        (-124.55, 0.32, 15.72, 15.98, 16.39),
        (-122.80, 0.71, 15.52, 16.23, 17.29),
        (-119.50, 1.04, 15.27, 16.42, 17.93),
        (-114.40, 1.53, 14.88, 16.61, 18.69),
        (-109.60, 2.12, 14.31, 16.80, 19.42),
        (-104.70, 2.91, 13.72, 17.02, 20.55),
    ],
    "bill_tip": (-125.0, 15.88),
    "bill_back": (-103.20, 17.12),
    "bill_segments": 8,

    # Y, lateral centre, Z, half width, vertical half depth.
    "feet": {
        "root": (8.15, 55.5, -16.3),
        "sections": [
            (59.0,  8.30, -17.30, 1.65, 1.48),
            (66.0,  8.55, -15.16, 2.05, 1.68),
            (75.0,  8.95, -10.81, 3.25, 1.41),
            (86.0,  9.60,  -4.36, 4.05, 1.03),
            (96.0, 10.15,   1.05, 3.77, 0.68),
        ],
        "tip_offsets": (-2.20, -0.20, -1.70, 0.55, -1.45, -0.30, -2.45),
        "segments": 12,
        "cross_slope": 0.19,
    },

    # Leading X,Y, trailing X,Y, depth, camber, feather coordinate.
    "wing_root": (8.0, -17.5, 13.0),
    "wing_tip": (205.0, 3.54, 12.85),
    "wing_outline": [
        ( 10.0, -25.00,  10.5, -10.50,  6.20, 0.65, -2.00),
        ( 13.0, -31.50,  13.8,  -5.50,  9.40, 1.15, -1.70),
        ( 19.0, -36.00,  20.6,   1.15, 12.15, 1.80, -1.30),
        ( 27.0, -39.00,  28.7,   5.25, 12.60, 2.25, -0.70),
        ( 35.0, -40.40,  36.7,   7.05, 11.10, 2.65,  0.00),
        ( 41.0, -40.95,  43.0,   7.05, 10.05, 2.80,  0.52),
        ( 47.0, -41.35,  49.2,   6.05,  9.35, 2.85,  1.00),
        ( 53.0, -41.70,  55.6,   6.00,  8.95, 2.90,  1.52),
        ( 59.0, -42.05,  61.7,   4.95,  8.65, 2.95,  2.00),
        ( 65.0, -42.40,  68.0,   4.90,  8.40, 2.95,  2.51),
        ( 71.0, -42.75,  74.6,   3.55,  8.20, 2.90,  3.00),
        ( 77.0, -43.05,  81.2,   3.35,  8.10, 2.85,  3.51),
        ( 83.0, -43.35,  88.0,   1.60,  8.00, 2.75,  4.00),
        ( 89.0, -43.40,  96.5,   1.45,  7.90, 2.65,  4.52),
        ( 96.0, -43.00, 106.0,   1.15,  7.60, 2.55,  5.00),
        (102.0, -42.15, 117.5,   1.90,  7.20, 2.40,  5.55),
        (109.0, -41.00, 129.0,   1.15,  6.90, 2.30,  6.00),
        (115.0, -39.80, 142.0,   4.10,  6.55, 2.15,  6.76),
        (122.0, -38.65, 141.6,   1.50,  6.20, 2.05,  7.00),
        (129.0, -37.00, 156.6,   6.20,  5.85, 1.95,  7.77),
        (135.0, -35.35, 156.0,   3.05,  5.55, 1.85,  8.00),
        (143.0, -33.20, 170.8,   8.00,  5.20, 1.75,  8.77),
        (150.0, -31.25, 170.25,  4.50,  4.85, 1.65,  9.00),
        (157.0, -28.70, 184.0,   9.00,  4.50, 1.55,  9.77),
        (164.0, -25.70, 183.55,  5.20,  4.10, 1.45, 10.00),
        (171.0, -22.30, 195.4,   9.00,  3.75, 1.30, 10.78),
        (178.0, -18.55, 195.0,   5.10,  3.35, 1.15, 11.00),
        (185.0, -14.25, 202.0,   7.85,  2.95, 1.00, 11.75),
        (192.0,  -9.40, 201.5,   4.50,  2.55, 0.82, 12.00),
        (198.1,  -4.10, 204.1,   7.05,  2.10, 0.62, 12.58),
        (202.3,  -0.30, 204.7,   5.72,  1.60, 0.36, 12.90),
    ],

    # Additional solid trailing-edge stations on the primary tips.
    # X, Y, interpolation fraction.
    "primary_edges": {
        16: [(136.00, 3.78, 0.54), (140.55, 4.46, 0.89)],
        18: [(149.55, 5.48, 0.53), (155.00, 6.49, 0.89)],
        20: [(163.85, 7.14, 0.53), (169.15, 8.29, 0.89)],
        22: [(177.35, 8.15, 0.52), (182.40, 9.25, 0.88)],
        24: [(189.80, 8.38, 0.53), (194.00, 9.26, 0.88)],
        26: [(199.90, 7.65, 0.70)],
    },

    # Chord fraction, signed thickness coefficient, dorsal interpolation.
    "wing_section": [
        (0.000,  0.000, 0.50),
        (0.030,  0.291, 0.93),
        (0.135,  0.470, 1.00),
        (0.290,  0.500, 1.00),
        (0.475,  0.415, 1.00),
        (0.665,  0.285, 1.00),
        (0.905,  0.156, 1.00),
        (1.000,  0.104, 0.92),
        (1.000, -0.104, 0.08),
        (0.905, -0.132, 0.00),
        (0.665, -0.174, 0.00),
        (0.290, -0.335, 0.00),
        (0.135, -0.422, 0.00),
        (0.030, -0.280, 0.07),
    ],

    "wing": {
        "plane_z": 12.10,
        "root_z": 13.00,
        "trailing_half_depth": 0.94,
        "trailing_min_half_depth": 0.43,
        "root_rounding": (8.0, 31.0),
        "outer_taper": (109.0, 205.0),
        "span_wave": 0.52,
        "primary_relief": 0.26,
        "wave_length": 85.0,
    },

    "feather": {
        "circumference_count": 48,
        "head_pitch": 4.6,
        "neck_pitch": 5.0,
        "breast_pitch": 5.0,
        "back_pitch": 11.80,
        "flank_pitch": 8.2,
        "rump_pitch": 15.25,
        "shoulder_pitch": 16.20,
        "covert_pitch": 9.45,
        "covert_width": 8.85,
        "body_bump": 0.000145,
        "wing_bump": 0.000135,
        "bill_bump": 0.000018,
        "foot_bump": 0.000035,
        "head_transition": (25.0, 55.0),
        "breast_transition": (43.0, 110.0),
        "rump_transition": (145.0, 202.0),
        "flight_shoulder": (-48.0, -22.0, 30.0, 68.0),
        "sitting_shoulder": (-28.0, -5.0, 40.0, 77.0),
    },

    "colours": {
        "crown_dark":       ( 49,  40,  35),
        "crown":            ( 60,  48,  40),
        "face_dark":        ( 57,  46,  39),
        "face":             ( 70,  56,  46),
        "back_dark":        ( 62,  50,  42),
        "back":             ( 71,  57,  47),
        "back_light":       ( 78,  62,  50),
        "rust_dark":        (101,  68,  47),
        "cinnamon":         (120,  80,  52),
        "cinnamon_light":   (133,  94,  67),
        "shoulder_grey":    (130, 117, 101),
        "shoulder_buff":    (153, 137, 114),
        "shoulder_shaft":   (118,  97,  77),
        "neck_dark":        ( 58,  46,  39),
        "breast_dark":      ( 67,  53,  44),
        "flank_dark":       ( 75,  60,  49),
        "marble_shadow":    (116, 100, 81),
        "marble_mid":       (143, 126, 102),
        "marble_buff":      (160, 143, 116),
        "marble_light":     (170, 155, 130),
        "undertail":        (158, 145, 122),
        "tip_brown":        (105,  84,  65),
        "tip_buff":         (168, 147, 123),
        "wing_dark":        ( 39,  34,  31),
        "wing_mid":         ( 49,  42,  37),
        "wing_light":       ( 60,  51,  44),
        "wing_edge":        ( 79,  68,  57),
        "wing_under_dark":  ( 48,  45,  42),
        "wing_under":       ( 67,  63,  57),
        "covert_dark":      ( 46,  39,  34),
        "covert_mid":       ( 59,  49,  42),
        "covert_light":     ( 72,  60,  49),
        "shaft":            ( 93,  82,  70),
        "shaft_under":      ( 99,  92,  82),
        "tail_dark":        ( 43,  36,  32),
        "tail_mid":         ( 57,  47,  40),
        "tail_light":       ( 73,  60,  49),
        "tail_shaft":       ( 99,  84,  68),
        "eye":              ( 29,  24,  22),
        "iris":             ( 43,  32,  25),
        "eye_rim":          ( 39,  31,  27),
        "lid":              ( 47,  38,  32),
        "bill":             ( 36,  34,  33),
        "bill_tip":         ( 28,  27,  26),
        "bill_lower":       ( 44,  42,  40),
        "gape":             ( 25,  24,  23),
        "foot_dark":        ( 50,  43,  41),
        "foot_web":         ( 65,  55,  52),
        "foot_pink":        (139, 111, 105),
        "foot_grey":        (112, 101,  98),
        "foot_tip":         ( 67,  59,  56),
    },
}


S = SPECIES
U = S["unit"]
PI = math.pi
TAU = PI * 2.0
random.seed(S["seed"])


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smooth(a, b, x):
    if a == b:
        return float(x >= b)
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def gaussian(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def linear_colour(rgb):
    def channel(x):
        x /= 255.0
        if x <= 0.04045:
            return x / 12.92
        return ((x + 0.055) / 1.055) ** 2.4

    return tuple(channel(x) for x in rgb) + (1.0,)


COL = {
    key: linear_colour(value)
    for key, value in S["colours"].items()
}

ATTRIBUTE_NAMES = (
    "plume",
    "pigment",
    "pinion",
    "vane",
    "mantle",
    "rectrix",
)

MATERIALS = {}


# -------------------------------------------------------------------------
# Closed mesh construction
# -------------------------------------------------------------------------

class BirdMesh:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = origin
        self.vertices = []
        self.faces = []
        self.face_material = []
        self.detail = []
        self.smoothing = []
        self.slots = []
        self.attributes = {name: [] for name in ATTRIBUTE_NAMES}

    def point(self, xyz,
              plume=(0.0, 0.0, 0.0),
              pigment=(0.0, 0.0, 0.0),
              pinion=(0.0, 0.0, 0.0),
              vane=(0.0, 0.0, 0.0),
              mantle=(0.0, 0.0, 0.0),
              rectrix=(0.0, 0.0, 0.0)):

        index = len(self.vertices)
        self.vertices.append(tuple(float(x) * U for x in xyz))

        values = (plume, pigment, pinion, vane, mantle, rectrix)
        for key, value in zip(ATTRIBUTE_NAMES, values):
            self.attributes[key].append(tuple(float(x) for x in value))

        return index

    def face(self, indices, material="body", detail=0.55,
             smooth_face=True):

        ids = tuple(dict.fromkeys(indices))
        if len(ids) < 3:
            return

        if material not in self.slots:
            self.slots.append(material)

        self.faces.append(ids)
        self.face_material.append(self.slots.index(material))
        self.detail.append(float(detail))
        self.smoothing.append(bool(smooth_face))

    def bridge(self, a, b, material="body", detail=0.55):
        na = len(a)
        nb = len(b)
        i = 0
        j = 0

        while i < na or j < nb:
            p = (i + 1) * nb
            q = (j + 1) * na

            if i < na and j < nb and p == q:
                self.face(
                    (a[i % na], a[(i + 1) % na],
                     b[(j + 1) % nb], b[j % nb]),
                    material, detail
                )
                i += 1
                j += 1

            elif i < na and (j >= nb or p < q):
                self.face(
                    (a[i % na], a[(i + 1) % na], b[j % nb]),
                    material, detail
                )
                i += 1

            else:
                self.face(
                    (a[i % na], b[(j + 1) % nb], b[j % nb]),
                    material, detail
                )
                j += 1

    def cap(self, pole, ring, start=True, material="body",
            detail=0.55, smooth_face=True):

        for i, a in enumerate(ring):
            b = ring[(i + 1) % len(ring)]
            ids = (pole, b, a) if start else (pole, a, b)
            self.face(ids, material, detail, smooth_face)

    def flat_end(self, ring, material="body", detail=0.55):
        n = len(ring)
        quarter = n // 4

        for j in range(-quarter, quarter):
            a = ring[j % n]
            b = ring[(j + 1) % n]
            c = ring[(n // 2 - j - 1) % n]
            d = ring[(n // 2 - j) % n]
            self.face((a, b, c, d), material, detail, False)

    def orient_components(self, bm):
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        remaining = set(bm.faces)

        while remaining:
            first = next(iter(remaining))
            remaining.remove(first)
            stack = [first]
            component = []

            while stack:
                face = stack.pop()
                component.append(face)

                for edge in face.edges:
                    for adjacent in edge.link_faces:
                        if adjacent in remaining:
                            remaining.remove(adjacent)
                            stack.append(adjacent)

            reference = component[0].verts[0].co.copy()
            signed_volume = 0.0

            for face in component:
                coords = [v.co - reference for v in face.verts]
                for i in range(1, len(coords) - 1):
                    signed_volume += coords[0].dot(
                        coords[i].cross(coords[i + 1])
                    )

            if signed_volume < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        for material_name in self.slots:
            mesh.materials.append(MATERIALS[material_name])

        for poly, slot, sm in zip(
                mesh.polygons, self.face_material, self.smoothing):
            poly.material_index = slot
            poly.use_smooth = sm

        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        detail.data.foreach_set("value", self.detail)

        for key, values in self.attributes.items():
            layer = mesh.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
            layer.data.foreach_set(
                "vector", [c for value in values for c in value]
            )

        bm = bmesh.new()
        bm.from_mesh(mesh)

        if any(not edge.is_manifold for edge in bm.edges):
            bm.free()
            raise RuntimeError("Unclosed surface in " + self.name)

        self.orient_components(bm)

        if any(not edge.is_contiguous for edge in bm.edges):
            bm.free()
            raise RuntimeError("Inconsistent winding in " + self.name)

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin

        return obj


# -------------------------------------------------------------------------
# Head, eye, bill and tucked feet
# -------------------------------------------------------------------------

def transform_head(y, z, sit):
    if not sit:
        return y, z

    py, pz = S["head_pivot"]
    dy, dz = S["sitting_head_offset"]
    angle = math.radians(S["sitting_head_angle"])
    cs = math.cos(angle)
    sn = math.sin(angle)

    local_y = y - py
    local_z = z - pz

    return (
        py + dy + cs * local_y - sn * local_z,
        pz + dz + sn * local_y + cs * local_z
    )


def common_head(sit):
    rows = []

    for y, width, lo, hi, count in S["head"]:
        ty, tz = transform_head(y, hi, sit)
        by, bz = transform_head(y, lo, sit)
        if sit:  # the throat runs into the breast without a jaw edge
            dy, dz = {-89.0: (-2.0, -2.5), -84.0: (-5.5, -7.5)}.get(y, (0.0, 0.0))
            by, bz = by + dy, bz + dz
            tz += {-94.0: 0.9, -89.0: -0.2, -84.0: -1.4}.get(y, 0.0)  # flat crown
        rows.append((ty, tz, by, bz, width, count))

    return rows


def head_skin_x(y, z):
    rows = S["head"]

    for i in range(len(rows) - 1):
        a = rows[i]
        b = rows[i + 1]

        if a[0] <= y <= b[0]:
            f = (y - a[0]) / (b[0] - a[0])

            width = lerp(a[1], b[1], f)
            lo = lerp(a[2], b[2], f)
            hi = lerp(a[3], b[3], f)

            k = clamp((2.0 * z - hi - lo) / (hi - lo), -1.0, 1.0)

            n = min(a[4], b[4])
            step = TAU / n
            angle = math.acos(k)
            q = min(int(angle / step), n // 2 - 1)

            t0 = q * step
            t1 = (q + 1) * step

            c0 = math.cos(t0)
            c1 = math.cos(t1)
            blend = clamp((k - c0) / (c1 - c0))

            return width * lerp(math.sin(t0), math.sin(t1), blend)

    return 0.0


def add_eyes(m, sit):
    eye = S["eye"]
    n = eye["segments"]

    for side in (-1, 1):
        def eye_point(radius, angle, depth):
            horizontal = math.cos(angle)
            vertical = math.sin(angle)

            y = eye["y"] + eye["radius_y"] * radius * horizontal
            z = eye["z"] + eye["radius_z"] * radius * vertical

            # The slightly narrower upper opening belongs to the lid.
            z -= 0.10 * radius * radius * max(0.0, vertical)

            x = head_skin_x(y, z) + depth
            yy, zz = transform_head(y, z, sit)

            return m.point(
                (side * x, yy, zz),
                plume=(radius, radius * horizontal, radius * vertical)
            )

        centre = eye_point(0.0, 0.0, eye["dome"])
        previous = None

        for radius, depth in eye["rings"]:
            ring = []

            for i in range(n):
                t = TAU * i / n
                ring.append(eye_point(radius, t, depth))

            if previous is None:
                m.cap(centre, ring, True, "eye", 1.0)
            else:
                m.bridge(previous, ring, "eye", 1.0)

            previous = ring

        back = eye_point(0.0, 0.0, -eye["back_depth"])
        m.cap(back, previous, False, "eye", 1.0, False)


def add_bill(m, sit):
    tip_y, tip_z = S["bill_tip"]
    tip_yy, tip_zz = transform_head(tip_y, tip_z, sit)

    tip = m.point(
        (0.0, tip_yy, tip_zz),
        plume=(0.0, 0.0, 0.0)
    )

    previous = None
    length = S["bill_back"][0] - tip_y
    n = S["bill_segments"]

    for y, width, lower, seam, upper in S["bill"]:
        ring = []

        for i in range(n):
            t = TAU * i / n
            sn = math.sin(t)
            cs = math.cos(t)

            h = upper - seam if cs >= 0.0 else seam - lower
            z = seam + h * cs
            x = width * sn * (1.0 - 0.080 * max(0.0, cs))

            yy, zz = transform_head(y, z, sit)

            ring.append(m.point(
                (x, yy, zz),
                plume=((y - tip_y) / length, cs, sn),
                pigment=(y - tip_y, z - seam, x)
            ))

        if previous is None:
            m.cap(tip, ring, True, "bill", 0.45)
        else:
            m.bridge(previous, ring, "bill", 0.45)

        previous = ring

    y, z = S["bill_back"]
    yy, zz = transform_head(y, z, sit)

    back = m.point(
        (0.0, yy, zz),
        plume=(1.0, 0.0, 0.0)
    )

    m.cap(back, previous, False, "bill", 0.45)


def add_feet(m):
    foot = S["feet"]
    n = foot["segments"]

    for side in (-1, 1):
        root_x, root_y, root_z = foot["root"]
        root = m.point(
            (side * root_x, root_y, root_z),
            plume=(0.0, 0.0, 1.0)
        )

        previous = None
        sections = foot["sections"]

        for j, (y, x0, z0, width, depth) in enumerate(sections):
            progress = j / (len(sections) - 1)
            last = j == len(sections) - 1
            ring = []

            for i in range(n):
                t = TAU * i / n
                sn = math.sin(t)
                cs = math.cos(t)

                fan = (2.0 / PI) * math.asin(clamp(sn, -1.0, 1.0))
                sx = lerp(sn, fan, smooth(0.15, 0.95, progress))
                x = x0 + width * sx

                web = smooth(0.17, 0.82, progress)
                toe = max(
                    gaussian(sx, -0.66, 0.19),
                    gaussian(sx, 0.0, 0.17),
                    gaussian(sx, 0.66, 0.19)
                )

                z = z0 + depth * cs
                z += foot["cross_slope"] * width * sx
                z -= 0.21 * web * toe * max(0.0, -cs)

                yy = y

                if last:
                    k = max(0, min(6, int(round((fan + 1.0) * 3.0))))
                    yy += foot["tip_offsets"][k]

                ring.append(m.point(
                    (side * x, yy, z),
                    plume=(progress, sx, cs),
                    pigment=(yy, x, z)
                ))

            if previous is None:
                m.cap(root, ring, True, "feet", 0.2)
            else:
                m.bridge(previous, ring, "feet", 0.2)

            previous = ring

        m.flat_end(previous, "feet", 0.2)


# -------------------------------------------------------------------------
# Continuous body surface and feather coordinates
# -------------------------------------------------------------------------

def folded_latitude(index, count, upper, lower, amount):
    half = count // 2
    j = min(index, count - index)
    uniform = j / half

    if half == 18:
        if j <= 3:
            a = upper * (0.0, 0.405, 0.755, 1.0)[j]
        elif j <= 11:
            fractions = (
                0.0, 0.100, 0.240, 0.390, 0.550,
                0.700, 0.825, 0.930, 1.0
            )
            a = lerp(upper, lower, fractions[j - 3])
        else:
            fractions = (
                0.0, 0.085, 0.225, 0.385,
                0.545, 0.705, 0.860, 1.0
            )
            a = lerp(lower, 1.0, fractions[j - 11])
    else:
        a = uniform

    return lerp(uniform, a, amount)


def folded_profile(a, tract):
    if tract is None:
        return 0.0, 0.0, 0.0, 0.0, 0.0

    upper, lower, amount, tip_lift, progress = tract
    settings = S["folded"]

    v = (a - upper) / max(0.075, lower - upper)
    inside = clamp(v)

    front = smooth(0.0, 0.20, progress)
    taper = smooth(0.64, 1.0, progress)

    contour = max(0.0, math.sin(PI * inside)) ** 0.80
    lip = gaussian(v, settings["lower_lip"], settings["lip_width"])

    mask = smooth(-0.085, 0.085, v)
    mask *= 1.0 - smooth(0.895, 1.095, v)
    mask *= smooth(0.01, 0.19, progress)
    mask *= smooth(0.015, 0.55, amount)

    thickness = settings["swell"] * contour
    thickness += settings["lip"] * lip
    thickness *= amount

    mantle = settings["mantle_swell"] * amount
    mantle *= gaussian(v, 0.18, 0.22)
    thickness += mantle

    feather_count = lerp(
        settings["tract_count"],
        settings["tip_count"],
        taper
    )

    track = 0.48 + feather_count * v
    track += 1.35 * progress
    track += 0.16 * math.sin(PI * progress) * (v - 0.5)

    quill_relief = settings["quill_relief"]
    quill_relief *= math.sin(TAU * (track + 0.12))
    quill_relief *= contour * taper * amount

    thickness += quill_relief

    lift = tip_lift * contour
    lift += 0.28 * thickness * front

    chord = progress
    chord += 0.095 * (v - 0.50)
    chord -= 0.042 * math.sin(PI * progress)
    chord = clamp(chord)

    return thickness, lift, mask, chord, track


def shoulder_weight(y, latitude, sit):
    f = S["feather"]

    if sit:
        a, b, c, d = f["sitting_shoulder"]
        centre = 0.235
        width = 0.137
    else:
        a, b, c, d = f["flight_shoulder"]
        centre = 0.302
        width = 0.139

    longitudinal = smooth(a, b, y) * (1.0 - smooth(c, d, y))
    return longitudinal * gaussian(latitude, centre, width)


def surface_position(row, a, side, sit, last=False):
    ty, tz, by, bz, width, count = row[:6]

    mid_y = 0.5 * (ty + by)
    mid_z = 0.5 * (tz + bz)

    t = PI * a
    sn = math.sin(t)
    cs = math.cos(t)

    if a == 0.0 or a == 1.0:
        sn = 0.0

    tail = S["tail"]
    flatten = tail["sitting_flat"] if sit else tail["flight_flat"]
    rect = smooth(flatten[0], flatten[1], mid_y)

    tri_x = (2.0 / PI) * math.asin(clamp(sn, -1.0, 1.0))

    fan_z = math.copysign(
        max(0.0, 1.0 - abs(tri_x) ** 5) ** 0.40,
        cs
    )

    sx = lerp(sn, tri_x, rect)
    cz = lerp(cs, fan_z, rect)

    x = width * sx
    y = mid_y + 0.5 * (ty - by) * cz
    z = mid_z + 0.5 * (tz - bz) * cz

    wing_mask = 0.0
    chord = 0.0
    track = 0.0

    if sit:
        tract = row[6:] if len(row) > 6 else None

        thickness, lift, wing_mask, chord, track = folded_profile(
            a, tract
        )

        x += thickness * sn
        z += 0.56 * thickness * cs + lift
        y += 0.46 * thickness * smooth(49.0, 102.0, mid_y)

    else:
        sh = S["shoulder_swell"]

        root = gaussian(y, sh["centre"], sh["length"])
        bulge = sh["amplitude"] * root
        bulge *= gaussian(a, sh["latitude"], sh["width"])

        mantle = sh["mantle"] * root * gaussian(a, 0.245, 0.16)

        x += sn * (bulge + mantle)
        z += cs * (0.58 * bulge + mantle)

    if last:
        signed_x = side * tri_x
        j = int(round((signed_x + 1.0) * 8.0))
        j = max(0, min(16, j))

        y += tail["tip_offsets"][j]
        z += 0.0

    return (
        (side * x, y, z),
        wing_mask, chord, track, sx, cs
    )


def feather_pitch(distance, a, shoulder):
    f = S["feather"]

    neck = smooth(18.0, 48.0, distance)
    body = smooth(45.0, 102.0, distance)
    rump = smooth(*f["rump_transition"], distance)

    pitch = lerp(f["head_pitch"], f["neck_pitch"], neck)

    flank = smooth(0.23, 0.54, a)
    belly = smooth(0.52, 0.88, a)

    body_pitch = lerp(f["back_pitch"], f["flank_pitch"], flank)
    body_pitch = lerp(body_pitch, f["breast_pitch"], belly)
    pitch = lerp(pitch, body_pitch, body)

    pitch = lerp(pitch, f["shoulder_pitch"], shoulder * 0.76)
    pitch = lerp(pitch, f["rump_pitch"], rump)

    return pitch


def add_trunk(m, sit):
    rows = common_head(sit)

    if sit:
        rows.extend(S["sitting"])
    else:
        rows.extend(
            (y, hi, y, lo, width, n)
            for y, width, lo, hi, n in S["flight"]
        )

    first_y, first_z = transform_head(*S["nose"], sit)

    pole = m.point(
        (0.0, first_y, first_z),
        plume=(0.0, 0.0, 1.0),
        pigment=(1.0, 0.0, 0.0),
        vane=(0.0, 0.0, 1.0)
    )

    tail = S["tail"]
    f = S["feather"]

    tail_start = tail["sitting_begin"] if sit else tail["flight_begin"]

    # Sample continuous meridians independently of the mesh tessellation.
    # The signed circular basis remains continuous across the breast.
    sample_count = 40
    previous_positions = [
        mathutils.Vector((0.0, first_y, first_z))
        for _ in range(sample_count + 1)
    ]
    distances = [0.0] * (sample_count + 1)
    pitches = [0.0] * (sample_count + 1)

    previous = None
    previous_mean = 0.0
    mean_distance = 0.0

    def interpolate_table(table, a):
        pos = clamp(a) * sample_count
        j = min(sample_count - 1, int(pos))
        return lerp(table[j], table[j + 1], pos - j)

    for row_index, row in enumerate(rows):
        ty, tz, by, bz, width, count = row[:6]
        mid_y = 0.5 * (ty + by)
        last = row_index == len(rows) - 1

        previous_mean = mean_distance
        segment_lengths = []
        current_positions = []

        for j in range(sample_count + 1):
            a = j / sample_count
            p = surface_position(row, a, 1.0, sit, False)[0]
            p = mathutils.Vector(p)
            current_positions.append(p)
            segment_lengths.append((p - previous_positions[j]).length)

        mean_step = sum(segment_lengths) / len(segment_lengths)
        mean_distance += mean_step

        for j in range(sample_count + 1):
            a = j / sample_count

            # A shared component keeps the neck and breast tracts aligned.
            local_step = lerp(mean_step, segment_lengths[j], 0.46)

            if row_index == 0:
                local_step = min(local_step, 3.75)

            longitudinal = current_positions[j].y
            shoulder = shoulder_weight(longitudinal, a, sit)

            d = distances[j] + 0.5 * local_step
            pitch = feather_pitch(d, a, shoulder)

            pitches[j] += local_step / pitch
            distances[j] += local_step

        previous_positions = current_positions

        ring = []

        if sit and len(row) > 6:
            upper, lower, fullness, lift, progress = row[6:]
            distribution = smooth(0.03, 0.55, fullness)
            distribution *= 1.0 - smooth(0.92, 1.0, progress)
        else:
            upper = 0.0
            lower = 0.0
            distribution = 0.0

        for i in range(count):
            if distribution > 0.0:
                a = folded_latitude(
                    i, count, upper, lower, distribution
                )
            else:
                a = min(i, count - i) * 2.0 / count

            side = 1.0 if i <= count // 2 else -1.0
            angle = PI * a
            sn = side * math.sin(angle)
            cs = math.cos(angle)

            if i == 0 or i == count // 2:
                sn = 0.0

            position, wing_mask, chord, track, sx, _ = surface_position(
                row, a, side, sit, last
            )

            x, y, z = position
            distance = interpolate_table(distances, a)
            along = interpolate_table(pitches, a)

            head = 1.0 - smooth(*f["head_transition"], distance)
            breast = smooth(*f["breast_transition"], distance)

            shoulder = shoulder_weight(y, a, sit)
            shoulder *= 1.0 - 0.73 * wing_mask

            # Slight changes of natural feather sweep between tracts.
            along += 0.080 * math.sin(2.0 * angle) * (1.0 - head)
            along += 0.044 * sn * math.sin(distance * 0.036)

            tail_weight = smooth(
                tail_start - 4.0, tail_start + 16.0, mid_y
            )

            under_tail = smooth(tail_start - 31.0, tail_start, mid_y)
            under_tail *= smooth(0.48, 0.73, a)
            under_tail *= 1.0 - smooth(
                tail_start + 1.0, tail_start + 18.0, mid_y
            )

            tail_track = (
                0.5 * tail["feather_count"] * (1.0 + side * sx)
            )

            tail_progress = smooth(tail_start - 4.0, rows[-1][0], mid_y)

            shoulder_progress = smooth(
                -33.0 if sit else -51.0,
                75.0 if sit else 67.0,
                y
            )

            shoulder_track = 5.65 * a
            shoulder_track += 0.70 * shoulder_progress
            shoulder_track += 0.12 * sn

            wing_span = 142.0 * chord
            wing_lateral = track * 8.45

            ring.append(m.point(
                position,
                plume=(along, sn, cs),
                pigment=(head, breast, distance),
                pinion=(track, chord, wing_mask),
                vane=(wing_span, wing_lateral, 1.0),
                mantle=(shoulder, shoulder_track, shoulder_progress),
                rectrix=(tail_weight, tail_track, under_tail)
            ))

        if previous is None:
            m.cap(pole, ring, True, "body", 0.65)
        else:
            start = len(m.faces)
            m.bridge(previous, ring, "body", 0.58)

            for face_index in range(start, len(m.faces)):
                ids = m.faces[face_index]
                n = len(ids)

                head_level = sum(
                    m.attributes["pigment"][v][0] for v in ids
                ) / n

                face_z = sum(m.vertices[v][2] for v in ids) / n

                latitude = sum(
                    math.acos(clamp(
                        m.attributes["plume"][v][2], -1.0, 1.0
                    )) / PI
                    for v in ids
                ) / n

                if head_level > 0.54:
                    m.detail[face_index] = 0.68
                elif sit and face_z < -0.006 and latitude > 0.61:
                    m.detail[face_index] = 0.2
                else:
                    m.detail[face_index] = 0.58

        previous = ring

    m.flat_end(previous, "body", 0.55)


def body():
    m = BirdMesh(S["name"])
    add_trunk(m, False)
    add_eyes(m, False)
    add_bill(m, False)
    add_feet(m)
    return m.finish()


# -------------------------------------------------------------------------
# Spread wings with closed roots, camber and individual primary tips
# -------------------------------------------------------------------------

def wing(side):
    shoulder = S["shoulder"]

    origin = (
        side * shoulder[0] * U,
        shoulder[1] * U,
        shoulder[2] * U
    )

    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    m = BirdMesh(name, origin)

    wd = S["wing"]
    outline = S["wing_outline"]

    def point(x, y, z, k, fraction, upper):
        return m.point(
            (
                side * (x - shoulder[0]),
                y - shoulder[1],
                z - shoulder[2]
            ),
            plume=(x, fraction, side * upper),
            pinion=(k, fraction, 1.0),
            vane=(x, y, upper)
        )

    def station_height(lx, k, fraction):
        outer = smooth(*wd["outer_taper"], lx)
        root = smooth(*wd["root_rounding"], lx)

        z = lerp(wd["root_z"], wd["plane_z"], root)
        z += wd["span_wave"] * math.sin(
            (lx - 26.0) * PI / wd["wave_length"]
        )

        z += 0.70 * outer
        z += (
            wd["primary_relief"] * outer
            * math.sin(PI * (k + 0.12))
            * smooth(0.38, 0.98, fraction)
        )

        return z

    def trailing_depth(lx):
        outer = smooth(*wd["outer_taper"], lx)
        root = smooth(*wd["root_rounding"], lx)

        return lerp(
            wd["trailing_half_depth"],
            wd["trailing_min_half_depth"],
            outer
        ) * lerp(0.70, 1.0, root)

    def connect_primary(a, b, station, controls):
        for i in range(len(a)):
            if i in (6, 7, 8):
                continue

            j = (i + 1) % len(a)
            m.face((a[i], a[j], b[j], b[i]), "wing", 0.2)

        s0 = outline[station]
        s1 = outline[station + 1]

        tops = [a[7]]
        bottoms = [a[8]]

        for x, y, fraction in controls:
            lx = lerp(s0[0], s1[0], fraction)
            k = lerp(s0[6], s1[6], fraction)

            z = station_height(lx, k, 1.0)
            h = trailing_depth(lx)

            tops.append(point(x, y, z + h, k, 1.0, 0.92))
            bottoms.append(point(x, y, z - h, k, 1.0, 0.08))

        tops.append(b[7])
        bottoms.append(b[8])

        for j in range(len(tops) - 1):
            m.face(
                (tops[j], bottoms[j], bottoms[j + 1], tops[j + 1]),
                "wing", 0.2, False
            )

        pivot = 1

        for j in range(pivot):
            m.face((a[6], tops[j], tops[j + 1]), "wing", 0.2)
            m.face((a[9], bottoms[j + 1], bottoms[j]), "wing", 0.2)

        m.face((a[6], tops[pivot], b[6]), "wing", 0.2)
        m.face((a[9], b[9], bottoms[pivot]), "wing", 0.2)

        for j in range(pivot, len(tops) - 1):
            m.face((b[6], tops[j], tops[j + 1]), "wing", 0.2)
            m.face((b[9], bottoms[j + 1], bottoms[j]), "wing", 0.2)

    root = point(*S["wing_root"], -2.25, 0.45, 0.50)
    previous = None

    for index, row in enumerate(outline):
        lx, ly, tx, ty, depth, camber, k = row

        ring = []
        outer = smooth(*wd["outer_taper"], lx)

        for fraction, profile, upper in S["wing_section"]:
            x = lerp(lx, tx, fraction)
            y = lerp(ly, ty, fraction)

            arch = camber * max(
                0.0, math.sin(PI * fraction)
            ) ** 1.12

            arch *= 1.0 - 0.16 * fraction
            dz = profile * depth

            if fraction > 0.89:
                dz = math.copysign(
                    lerp(
                        abs(dz), trailing_depth(lx),
                        smooth(0.89, 1.0, fraction)
                    ),
                    profile
                )

            z = station_height(lx, k, fraction) + arch + dz

            feather = k + (1.0 - fraction) * (0.25 + 0.48 * outer)
            feather += (
                0.082 * math.sin(PI * fraction) * math.sin(k * 0.71)
            )

            ring.append(point(x, y, z, feather, fraction, upper))

        if previous is None:
            m.cap(root, ring, True, "wing", 0.2)

        elif index - 1 in S["primary_edges"]:
            connect_primary(
                previous, ring, index - 1,
                S["primary_edges"][index - 1]
            )

        else:
            m.bridge(previous, ring, "wing", 0.2)

        previous = ring

    tip = point(*S["wing_tip"], 13.0, 0.88, 0.50)
    m.cap(tip, previous, False, "wing", 0.2)

    return m.finish()


def sitting():
    m = BirdMesh("Move_Sitting", S["sitting_origin"])

    add_trunk(m, True)
    add_eyes(m, True)
    add_bill(m, True)

    obj = m.finish()
    obj["place"] = (0.0, 0.0, 0.0)

    return obj


# -------------------------------------------------------------------------
# Procedural surface graph helpers
# -------------------------------------------------------------------------

class Signal:
    def __init__(self, graph, socket):
        self.g = graph
        self.socket = socket

    def __add__(self, other):
        return self.g.math("ADD", self, other)

    def __radd__(self, other):
        return self.g.math("ADD", other, self)

    def __sub__(self, other):
        return self.g.math("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.g.math("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.g.math("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self.g.math("MULTIPLY", other, self)

    def __truediv__(self, other):
        return self.g.math("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.g.math("DIVIDE", other, self)

    def __neg__(self):
        return self.g.math("MULTIPLY", self, -1.0)


class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.links = self.tree.links

        self.count = 0
        self.attributes = {}

        self.out = self.node("ShaderNodeOutputMaterial", "Surface")
        self.bsdf = self.node(
            "ShaderNodeBsdfPrincipled", "Natural surface"
        )

        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.connect(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

    def node(self, kind, label=""):
        node = self.nodes.new(kind)

        if label:
            node.label = label

        index = self.count
        self.count += 1

        node.location = (
            (index // 18) * 235.0,
            -(index % 18) * 205.0
        )

        return node

    def connect(self, source, target):
        if isinstance(source, Signal):
            self.links.new(source.socket, target)
        elif isinstance(source, (int, float)):
            target.default_value = float(source)
        elif isinstance(source, (tuple, list)):
            target.default_value = source
        else:
            self.links.new(source, target)

    def attribute(self, name):
        if name in self.attributes:
            return self.attributes[name]

        attr = self.node("ShaderNodeAttribute", name)
        attr.attribute_name = name

        sep = self.node("ShaderNodeSeparateXYZ", name + " components")
        self.connect(attr.outputs["Vector"], sep.inputs[0])

        result = tuple(Signal(self, sep.outputs[i]) for i in range(3))
        self.attributes[name] = result

        return result

    def math(self, operation, a, b=None, c=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation

        self.connect(a, node.inputs[0])

        if b is not None:
            self.connect(b, node.inputs[1])

        if c is not None:
            self.connect(c, node.inputs[2])

        return Signal(self, node.outputs[0])

    def abs(self, x):
        return self.math("ABSOLUTE", x)

    def sin(self, x):
        return self.math("SINE", x)

    def cos(self, x):
        return self.math("COSINE", x)

    def atan2(self, y, x):
        return self.math("ARCTAN2", y, x)

    def floor(self, x):
        return self.math("FLOOR", x)

    def fract(self, x):
        return self.math("FRACT", x)

    def maximum(self, x, y):
        return self.math("MAXIMUM", x, y)

    def minimum(self, x, y):
        return self.math("MINIMUM", x, y)

    def saturate(self, x):
        return self.minimum(self.maximum(x, 0.0), 1.0)

    def blend(self, a, b, factor):
        return self.math("MULTIPLY_ADD", b - a, factor, a)

    def smooth(self, x, a, b):
        node = self.node("ShaderNodeMapRange")
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True

        self.connect(x, node.inputs["Value"])
        self.connect(a, node.inputs["From Min"])
        self.connect(b, node.inputs["From Max"])

        node.inputs["To Min"].default_value = 0.0
        node.inputs["To Max"].default_value = 1.0

        return Signal(self, node.outputs["Result"])

    def band(self, x, a, b, c, d):
        return self.smooth(x, a, b) * (1.0 - self.smooth(x, c, d))

    def vector(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.connect(value, node.inputs[i])

        return node.outputs[0]

    def noise(self, x, y, z=0.0, detail=2.0,
              roughness=0.52, label=""):

        node = self.node("ShaderNodeTexNoise", label)
        node.noise_dimensions = '3D'

        self.connect(self.vector(x, y, z), node.inputs["Vector"])

        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness

        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = 0.0

        if hasattr(node, "normalize"):
            node.normalize = True

        return Signal(self, node.outputs["Fac"])

    def random_cell(self, x, y, seed):
        node = self.node(
            "ShaderNodeTexWhiteNoise", "Individual feather variation"
        )
        node.noise_dimensions = '3D'

        self.connect(self.vector(x, y, seed), node.inputs["Vector"])

        sep = self.node("ShaderNodeSeparateXYZ")
        self.connect(node.outputs["Color"], sep.inputs[0])

        return tuple(Signal(self, sep.outputs[i]) for i in range(3))

    def mix(self, a, b, factor):
        node = self.node("ShaderNodeMix")
        node.data_type = 'RGBA'
        node.blend_type = 'MIX'
        node.clamp_factor = True

        self.connect(factor, node.inputs[0])
        self.connect(a, node.inputs[6])
        self.connect(b, node.inputs[7])

        return node.outputs[2]

    def tone(self, colour, factor):
        node = self.node("ShaderNodeVectorMath")
        node.operation = 'SCALE'

        self.connect(colour, node.inputs[0])
        self.connect(factor, node.inputs["Scale"])

        return node.outputs["Vector"]

    def finish(self, colour, roughness, height=None,
               distance=0.0001, strength=0.5):

        self.connect(colour, self.bsdf.inputs["Base Color"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])

        if height is not None:
            bump = self.node(
                "ShaderNodeBump", "Soft feather and barb relief"
            )

            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance

            self.connect(self.saturate(height), bump.inputs["Height"])
            self.connect(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        x = ((self.count // 18) + 2) * 235.0
        self.bsdf.location = (x, 0.0)
        self.out.location = (x + 370.0, 0.0)

        return self.mat


# -------------------------------------------------------------------------
# Feather field
# -------------------------------------------------------------------------

def feather_bed(g, along, across, axis_y, axis_z,
                period=0, seed=4.0, covert=False):
    # The longitudinal coordinate is accumulated in local feather pitches.
    # The circular body coordinates keep the throat and belly continuous.
    drift = g.noise(
        along * 0.43,
        axis_y * 0.52 + seed,
        axis_z * 0.52 + 3.11,
        2.0, 0.52, "Feather sweep"
    )

    wander = g.noise(
        along * 0.61 + 7.2,
        axis_y * 0.39,
        axis_z * 0.39 + seed,
        1.8, 0.51, "Tract spacing"
    )

    broken = g.noise(
        along * 1.69 + drift * 0.72,
        axis_y * 1.10 + 11.7,
        axis_z * 1.10 + seed,
        1.65, 0.49, "Broken pigment bars"
    )

    broad = g.noise(
        along * 0.42 + 3.8,
        axis_y * 0.54 - 5.2,
        axis_z * 0.54 + seed * 2.1,
        2.0, 0.52, "Regional plumage variation"
    )

    u = along + (drift - 0.5) * (0.90 if covert else 1.46)
    u += (wander - 0.5) * 0.48

    v = across + (wander - 0.5) * 1.12
    v += (drift - 0.5) * 0.32

    row = g.floor(u)
    phase = g.fract(u)

    def sample(r, local):
        stagger = r * 0.487 + g.sin(r * 1.873 + 0.67) * 0.228
        transverse = v + stagger

        cell = g.floor(transverse)

        if period:
            cell = g.fract(cell / float(period)) * float(period)
            cell = g.floor(cell + 0.5)

        h1, h2, h3 = g.random_cell(cell, r, seed)

        dx = 2.0 * g.fract(transverse) - 1.0

        initial_shape = 1.0 - dx * dx
        dx += initial_shape * (h2 - 0.5) * 0.31

        absolute_x = g.abs(dx)
        shape = g.maximum(1.0 - dx * dx, 0.0)

        edge = 0.205 + shape * (0.465 + (h1 - 0.5) * 0.205)
        edge += (wander - 0.5) * 0.11
        edge += shape * (broken - 0.5) * 0.125

        delta = local - edge

        individual = (h1 - 0.5) * (0.42 + 0.58 * shape)
        individual += (h3 - 0.5) * 0.14

        # The off-centre pale interior can open into a transverse bar.
        # Its incomplete margins retain a dark distal feather edge.
        centre_shift = (h2 - 0.5) * 0.38
        centre_shift += (broken - 0.5) * 0.47

        bar_distance = g.abs(delta + 0.53 + centre_shift)

        pigment = 0.365 + 0.335 * shape
        pigment -= bar_distance * (0.55 + h3 * 0.20)
        pigment += (h1 - 0.5) * 0.22
        pigment += (broken - 0.5) * 0.80
        pigment += (broad - 0.5) * 0.34

        pigment -= 0.36 * g.smooth(delta, -0.420, 0.020)
        pigment -= 0.105 * g.smooth(absolute_x, 0.76, 1.0)

        cinnamon_position = delta + 0.19
        cinnamon_position += (h2 - 0.5) * 0.16
        cinnamon_position += (broken - 0.5) * 0.22

        cinnamon = 1.0 - g.smooth(
            g.abs(cinnamon_position), 0.015, 0.100
        )

        cinnamon *= 0.25 + 0.75 * shape
        cinnamon *= g.smooth(
            broken * 0.55 + h3 * 0.45, 0.32, 0.68
        )

        shaft = 1.0 - g.smooth(absolute_x, 0.035, 0.205)
        shaft *= 1.0 - g.smooth(delta, -0.26, -0.015)

        # Fine anisotropic variations follow the vane and its local shaft.
        barb_coordinate = dx * (1.0 - delta * 0.21)
        barb_coordinate += (h2 - 0.5) * 0.65

        barbs = g.noise(
            local * 1.12 + h1 * 4.8,
            barb_coordinate * 3.60,
            h3 * 11.7 + seed,
            1.15, 0.43, "Silky feather barbs"
        )

        barbs = (barbs - 0.5) * (0.65 + 0.35 * shape)

        return {
            "delta": delta,
            "shape": shape,
            "tone": individual,
            "pigment": pigment,
            "rust": cinnamon,
            "shaft": shaft,
            "barb": barbs,
            "variation": h3,
        }

    current = sample(row, phase)
    following = sample(row + 1.0, phase - 1.0)

    delta = current["delta"]
    transition = g.smooth(delta, -0.082, 0.090)

    def combine(key):
        return g.blend(current[key], following[key], transition)

    shape = current["shape"]

    tip = g.band(delta, -0.185, -0.095, -0.060, 0.035)
    tip *= 0.26 + 0.74 * shape

    shadow = g.band(delta, -0.025, 0.050, 0.076, 0.194)
    shadow *= 0.30 + 0.70 * shape

    tone = combine("tone")
    shaft = combine("shaft")
    barb = combine("barb")

    relief = 0.48 + barb * 1.23
    relief += 0.095 * tip - 0.083 * shadow
    relief += 0.050 * combine("shape")
    relief += 0.036 * tone

    return {
        "tone": tone,
        "tip": tip,
        "shadow": shadow,
        "shaft": shaft,
        "barb": barb,
        "height": relief,
        "pigment": combine("pigment"),
        "rust": combine("rust"),
        "variation": combine("variation"),
        "drift": drift,
        "broken": broken,
        "broad": broad,
    }


def quill_field(g, track, chord, along, cross, upper,
                tail=False, folded=False):
    # Long overlapping vanes are mapped in their own anatomical coordinates.
    drift = g.noise(
        along * 0.044,
        cross * 0.056 + 8.25,
        22.10,
        1.8, 0.49, "Long feather sweep"
    )

    k = track + (drift - 0.5) * (0.075 if tail else 0.110)
    k += g.sin(chord * PI) * (0.035 if tail else 0.057)

    phase = g.fract(k)
    feather = g.floor(k)

    centre = g.abs(phase - 0.465)
    margin = g.minimum(phase, 1.0 - phase)

    shaft = 1.0 - g.smooth(centre, 0.018, 0.102)
    shaft *= g.smooth(chord, 0.08 if tail else 0.17, 0.39)
    shaft *= 1.0 - g.smooth(chord, 0.86, 1.035)

    shade = 1.0 - g.smooth(margin, 0.012, 0.135)
    shade *= g.smooth(chord, 0.08 if tail else 0.20, 0.50)

    edge = 1.0 - g.smooth(g.abs(phase - 0.835), 0.028, 0.135)
    edge *= g.smooth(chord, 0.35, 0.78)

    fine = g.noise(
        k * (4.20 if folded else 5.15),
        chord * 3.35 + centre * 1.10,
        drift * 0.31 + 8.23,
        1.20, 0.44, "Long vane barbs"
    )

    vane_tone = g.noise(
        feather * 2.17,
        chord * 0.73,
        11.93,
        0.80, 0.44, "Individual quill tone"
    )

    variation = 0.47 + (vane_tone - 0.5) * 0.93
    variation += (fine - 0.5) * 0.32
    variation -= shade * 0.24

    if tail:
        colour = g.mix(
            COL["tail_dark"], COL["tail_light"], variation
        )

        colour = g.mix(
            colour, COL["tail_shaft"], shaft * 0.34
        )

        colour = g.mix(
            colour, COL["tail_light"], edge * 0.12
        )

    else:
        dorsal = g.mix(
            COL["wing_dark"], COL["wing_light"], variation
        )

        ventral = g.mix(
            COL["wing_under_dark"], COL["wing_under"],
            0.51 + variation * 0.35
        )

        colour = g.mix(ventral, dorsal, upper)

        shaft_colour = g.mix(
            COL["shaft_under"], COL["shaft"], upper
        )

        colour = g.mix(colour, shaft_colour, shaft * (0.55 if folded else 0.36))
        colour = g.mix(
            colour, COL["wing_edge"], edge * upper * (0.62 if folded else 0.20)
        )
        if folded:
            colour = g.tone(colour, 1.0 - shade * 0.50)

    height = 0.47 + (fine - 0.5) * 0.95
    height += shaft * 0.125
    height -= shade * 0.104
    height += edge * 0.030

    roughness = 0.697 + (fine - 0.5) * 0.108
    roughness -= shaft * 0.094
    roughness += shade * 0.037

    return colour, height, roughness, drift


def flight_feathers(g, track, chord, span, lateral, upper,
                    folded=False):
    f = S["feather"]

    quills, quill_height, quill_roughness, drift = quill_field(
        g, track, chord, span, lateral, upper,
        tail=False, folded=folded
    )

    if folded:
        along = chord * 5.85 + 0.53
        across = track * 0.93 + 0.28
        distal = g.smooth(chord, 0.53, 0.985)
    else:
        along = chord * (46.50 / f["covert_pitch"])
        across = span / f["covert_width"]
        distal = g.smooth(span, 97.0, 201.0)

    bed = feather_bed(
        g, along, across,
        across, upper * 1.25 + 4.50,
        period=0,
        seed=13.65 if folded else 8.15,
        covert=True
    )

    covert_ground = g.mix(
        COL["covert_dark"], COL["covert_mid"],
        0.48 + (bed["broad"] - 0.5) * 1.22
    )

    covert_ground = g.mix(
        covert_ground, COL["covert_light"],
        g.smooth(
            bed["variation"] * 0.48 + bed["broken"] * 0.52,
            0.54, 0.84
        ) * 0.36
    )

    covert_ground = g.tone(
        covert_ground,
        1.0 + bed["tone"] * 0.215 + bed["barb"] * 0.145
    )

    coverts = g.mix(
        covert_ground, COL["wing_edge"], bed["tip"] * (0.60 if folded else 0.18)
    )

    coverts = g.mix(
        coverts, COL["wing_dark"], bed["shadow"] * (0.75 if folded else 0.20)
    )

    coverts = g.mix(
        coverts, COL["shaft"], bed["shaft"] * 0.14
    )

    if folded:
        boundary = 0.635 - 0.15 * distal
    else:
        root = 1.0 - g.smooth(span, 32.0, 73.0)
        boundary = 0.535 - 0.245 * distal + 0.175 * root

    boundary += (bed["drift"] - 0.5) * 0.135
    boundary += (drift - 0.5) * 0.075
    boundary += bed["tip"] * 0.031

    cover = 1.0 - g.smooth(chord - boundary, -0.058, 0.064)
    cover *= g.smooth(upper, 0.20, 0.82)

    colour = g.mix(quills, coverts, cover)

    covert_height = bed["height"] + bed["shaft"] * 0.052

    height = g.blend(quill_height, covert_height, cover)

    covert_roughness = 0.748 + bed["barb"] * 0.105
    covert_roughness -= bed["shaft"] * 0.038

    roughness = g.blend(quill_roughness, covert_roughness, cover)

    return colour, height, roughness


# -------------------------------------------------------------------------
# Breeding plumage
# -------------------------------------------------------------------------

def feather_material():
    g = Surface(S["name"] + "_Plumage")
    f = S["feather"]

    along, sn, cs = g.attribute("plume")
    head, breast, distance = g.attribute("pigment")
    track, chord, folded = g.attribute("pinion")
    span, lateral, upper = g.attribute("vane")
    shoulder, shoulder_track, shoulder_progress = g.attribute("mantle")
    tail, tail_track, undertail = g.attribute("rectrix")

    count = f["circumference_count"]
    angular_scale = count / TAU

    # A periodic angular field avoids a mirrored seam down the breast.
    angle = g.atan2(sn, cs)
    latitude = g.abs(angle) / PI

    across = angle * angular_scale
    axis_y = sn * angular_scale
    axis_z = cs * angular_scale

    bed = feather_bed(
        g, along, across, axis_y, axis_z,
        period=count, seed=4.735, covert=False
    )

    broad = bed["broad"]
    broken = bed["broken"]
    drift = bed["drift"]
    variation = bed["variation"]
    barb = bed["barb"]

    ground_noise = g.noise(
        distance * 0.036,
        axis_y * 0.49 + 9.17,
        axis_z * 0.49 + 3.70,
        2.05, 0.51, "Sooty brown ground"
    )

    uninterrupted_grain = g.noise(
        distance * 0.142,
        axis_y * 3.20 + 4.17,
        axis_z * 3.20 + 7.10,
        1.18, 0.43, "Fine continuous plumage grain"
    )

    grain = barb * 0.74 + (uninterrupted_grain - 0.5) * 0.26

    latitude_irregular = latitude
    latitude_irregular += (broad - 0.5) * 0.100
    latitude_irregular += (broken - 0.5) * 0.051
    latitude_irregular += (variation - 0.5) * 0.024

    crown = head * (1.0 - g.smooth(latitude_irregular, 0.17, 0.36))

    dorsal = g.mix(
        COL["back_dark"], COL["back_light"],
        g.smooth(ground_noise, 0.22, 0.75)
    )

    dorsal = g.mix(
        dorsal, COL["back"],
        0.20 + 0.18 * broad
    )

    face = g.mix(
        COL["face_dark"], COL["face"],
        g.smooth(broad, 0.24, 0.76)
    )

    dorsal = g.mix(dorsal, face, head)

    crown_colour = g.mix(
        COL["crown_dark"], COL["crown"],
        g.smooth(ground_noise, 0.24, 0.68)
    )

    dorsal = g.mix(dorsal, crown_colour, crown)

    # Narrow irregular cinnamon terminal marks and broken scapular edges.
    rust_colour = g.mix(
        COL["rust_dark"], COL["cinnamon"],
        g.smooth(broad, 0.22, 0.72)
    )

    rust_amount = bed["rust"] * (0.73 + 0.22 * shoulder)
    rust_break = g.noise(along * 1.9 + 8.0, axis_y * 2.3 + 2.0, axis_z * 2.3, 2.0, 0.60, "Broken rusty bars")
    rust_amount *= g.smooth(rust_break, 0.34, 0.52)
    rust_amount *= 1.0 - 0.88 * head

    dorsal = g.mix(dorsal, rust_colour, rust_amount)

    edge_amount = bed["tip"] * (0.095 + 0.095 * variation)
    edge_amount *= 1.0 - head * 0.64

    dorsal = g.mix(
        dorsal, COL["cinnamon_light"], edge_amount
    )

    # Long scapulars have their own pigment and shaft coordinate.
    scapular_wave = g.noise(
        shoulder_progress * 5.65,
        shoulder_track * 1.75 + 2.90,
        sn * 1.55 + 10.40,
        1.65, 0.50, "Broken buff-grey shoulder tract"
    )

    scapular_break = g.noise(
        shoulder_progress * 11.40,
        shoulder_track * 2.45 + 9.20,
        sn * 2.70 + 4.30,
        1.45, 0.47, "Scapular pigment breaks"
    )

    scapular_field = (
        scapular_wave * 0.54
        + scapular_break * 0.26
        + variation * 0.20
    )

    scapular_mask = shoulder * g.smooth(
        scapular_field, 0.455, 0.685
    )

    scapular_mask *= 0.46 + 0.46 * g.smooth(
        bed["pigment"], 0.15, 0.62
    )

    scapular_mask *= 0.12  # no pale smears

    scapular_colour = g.mix(
        COL["shoulder_grey"], COL["shoulder_buff"],
        g.smooth(broad, 0.34, 0.73)
    )

    dorsal = g.mix(dorsal, scapular_colour, scapular_mask)

    scapular_shaft = bed["shaft"] * shoulder
    dorsal = g.mix(
        dorsal, COL["shoulder_shaft"], scapular_shaft * 0.31
    )

    # Dark face extends just below the eye. The throat and the entire
    # ventral surface carry marbled feather interiors.
    border = g.blend(0.350, 0.552, head)
    border += (ground_noise - 0.5) * 0.085
    border += (drift - 0.5) * 0.044

    ventral = g.smooth(
        latitude_irregular - border, -0.085, 0.088
    )

    openness = 0.05 + breast * 0.12
    openness += g.smooth(latitude_irregular, 0.50, 0.95) * 0.30
    openness += (broad - 0.5) * 0.17

    openness *= 1.0 - head * 0.34
    openness = g.saturate(openness + undertail * 0.22)

    neck_ground = g.mix(
        COL["neck_dark"], COL["breast_dark"],
        g.smooth(broad, 0.22, 0.75)
    )

    underside_ground = g.mix(
        neck_ground, COL["flank_dark"], openness * 0.62
    )

    marble = bed["pigment"]
    marble += (ground_noise - 0.5) * 0.16
    marble += (drift - 0.5) * 0.095

    low = 0.505 - 0.315 * openness
    high = 1.020 - 0.300 * openness

    # Many small irregular flecks and short cross bars, not one patch a feather.
    fleck = g.noise(along * 2.2 + (drift - 0.5) * 1.6, axis_y * 1.45 + 3.3, axis_z * 1.45 + 6.1, 2.0, 0.60, "Flecks")
    bars = g.noise(along * 3.3 + 5.0, axis_y * 0.95 + 1.7, axis_z * 0.95 - 4.0, 1.6, 0.55, "Short bars")
    marble = fleck * 0.52 + bars * 0.40 + bed["pigment"] * 0.08
    low = 0.500 - 0.085 * openness
    high = low + 0.150
    centre_mask = g.smooth(marble, low, high)
    centre_mask *= 0.52 + 0.42 * openness

    buff_field = 0.41 * broad + 0.35 * broken + 0.24 * variation

    pale = g.mix(
        COL["marble_shadow"], COL["marble_mid"],
        g.smooth(buff_field, 0.22, 0.56)
    )

    pale = g.mix(
        pale, COL["marble_buff"],
        g.smooth(buff_field + openness * 0.19, 0.37, 0.72)
    )

    pale = g.mix(
        pale, COL["marble_light"],
        g.smooth(buff_field, 0.65, 0.87) * openness * 0.30
    )

    pale = g.mix(pale, COL["undertail"], undertail * 0.66)

    underside = g.mix(underside_ground, pale, centre_mask)

    # The feather margins remain dark even on the pale belly.
    underside = g.mix(
        underside, COL["breast_dark"],
        bed["shadow"] * 0.050
    )

    colour = g.mix(dorsal, underside, ventral)

    tip_colour = g.mix(
        COL["tip_brown"], COL["tip_buff"], ventral
    )

    colour = g.mix(
        colour, tip_colour,
        bed["tip"] * (0.057 + 0.026 * broad)
    )

    colour = g.tone(
        colour,
        1.0
        + bed["tone"] * 0.235
        + grain * 0.245
        - bed["shadow"] * 0.030
    )

    height = bed["height"]
    height += (uninterrupted_grain - 0.5) * 0.18
    height += scapular_shaft * 0.070

    roughness = 0.747 + grain * 0.118
    roughness += (ground_noise - 0.5) * 0.080
    roughness -= scapular_shaft * 0.036

    # All rectrices remain dark, including the outermost tail feathers.
    tail_progress = g.saturate(tail * 0.77 + 0.23)

    tail_colour, tail_height, tail_rough, _ = quill_field(
        g,
        tail_track,
        tail_progress,
        distance,
        tail_track * 4.0,
        1.0,
        tail=True
    )

    tail_mask = g.smooth(tail, 0.045, 0.935)

    colour = g.mix(colour, tail_colour, tail_mask)
    height = g.blend(height, tail_height, tail_mask)
    roughness = g.blend(roughness, tail_rough, tail_mask)

    # The folded flight feathers occupy a shaped tract on the sitting
    # body surface and share the spread wing's feather treatment.
    folded_colour, folded_height, folded_rough = flight_feathers(
        g, track, chord, span, lateral, upper, True
    )

    fold_border = folded + (broken - 0.5) * 0.065
    fold_mask = g.smooth(fold_border, 0.070, 0.870)

    colour = g.mix(colour, folded_colour, fold_mask)
    # Shadow where the wing lies on the flank feathers.
    colour = g.tone(colour, 1.0 - 0.52 * g.band(fold_border, 0.03, 0.22, 0.45, 0.85) * g.smooth(latitude, 0.24, 0.34))
    height = g.blend(height, folded_height, fold_mask)
    roughness = g.blend(roughness, folded_rough, fold_mask)

    roughness = g.minimum(g.maximum(roughness, 0.60), 0.85)

    return g.finish(
        colour, roughness, height,
        f["body_bump"], 0.58
    )


def wing_material():
    g = Surface(S["name"] + "_FlightFeathers")

    track, chord, mask = g.attribute("pinion")
    span, lateral, upper = g.attribute("vane")

    colour, height, roughness = flight_feathers(
        g, track, chord, span, lateral, upper, False
    )

    roughness = g.minimum(g.maximum(roughness, 0.60), 0.85)

    return g.finish(
        colour, roughness, height,
        S["feather"]["wing_bump"], 0.55
    )


def eye_material():
    g = Surface(S["name"] + "_Eyes")

    radius, horizontal, vertical = g.attribute("plume")

    iris = g.band(radius, 0.40, 0.65, 0.78, 0.875)
    rim = g.smooth(radius, 0.755, 0.935)
    lid = g.smooth(radius, 0.865, 1.005)

    colour = g.mix(COL["eye"], COL["iris"], iris * 0.72)
    colour = g.mix(colour, COL["eye_rim"], rim)
    colour = g.mix(colour, COL["lid"], lid)

    # A low-roughness corneal dome produces the small environmental glint.
    cornea_roughness = 0.105 + radius * 0.034
    roughness = g.blend(cornea_roughness, 0.635, lid)

    return g.finish(colour, roughness)


def bill_material():
    g = Surface(S["name"] + "_Bill")

    longitudinal, vertical, lateral = g.attribute("plume")
    distance, seam_height, transverse = g.attribute("pigment")

    grain = g.noise(
        distance * 0.18,
        transverse * 0.72,
        seam_height * 0.68,
        1.30, 0.44, "Fine keratin grain"
    )

    underside = 1.0 - g.smooth(vertical, -0.34, 0.12)
    colour = g.mix(COL["bill"], COL["bill_lower"], underside)

    tip = 1.0 - g.smooth(longitudinal, 0.055, 0.59)
    colour = g.mix(colour, COL["bill_tip"], tip * 0.84)

    # The gape is pigment only.
    seam = 1.0 - g.smooth(g.abs(seam_height), 0.065, 0.33)
    seam *= g.smooth(g.abs(lateral), 0.36, 0.83)
    seam *= g.smooth(longitudinal, 0.035, 0.165)

    colour = g.mix(colour, COL["gape"], seam * 0.91)
    colour = g.tone(colour, 1.0 + (grain - 0.5) * 0.095)

    roughness = 0.375 + grain * 0.115

    return g.finish(
        colour, roughness, grain,
        S["feather"]["bill_bump"], 0.14
    )


def feet_material():
    g = Surface(S["name"] + "_Feet")

    progress, across, vertical = g.attribute("plume")
    longitudinal, lateral, height = g.attribute("pigment")

    grain = g.noise(
        longitudinal * 0.32,
        lateral * 0.57,
        height * 0.48,
        1.40, 0.47, "Tucked foot skin"
    )

    web = g.mix(
        COL["foot_dark"], COL["foot_web"],
        g.smooth(grain, 0.22, 0.78)
    )

    skin = g.mix(
        COL["foot_grey"], COL["foot_pink"],
        g.smooth(grain, 0.25, 0.74)
    )

    inner_toe = g.abs(across)
    outer_toes = g.abs(g.abs(across) - 0.665)
    toe_distance = g.minimum(inner_toe, outer_toes)

    toes = 1.0 - g.smooth(toe_distance, 0.055, 0.22)
    webbing = g.smooth(progress, 0.20, 0.65)

    skin_amount = g.blend(1.0, toes, webbing)
    skin_amount *= 0.91 - 0.14 * g.smooth(vertical, 0.30, 0.95)

    colour = g.mix(web, skin, skin_amount)

    tips = g.smooth(progress, 0.92, 1.00) * toes
    colour = g.mix(colour, COL["foot_tip"], tips * 0.70)

    roughness = 0.605 + grain * 0.155

    return g.finish(
        colour, roughness, grain,
        S["feather"]["foot_bump"], 0.22
    )


# -------------------------------------------------------------------------
# Assemble the four animation parts
# -------------------------------------------------------------------------

def build():
    MATERIALS["body"] = feather_material()
    MATERIALS["wing"] = wing_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["bill"] = bill_material()
    MATERIALS["feet"] = feet_material()

    bird = body()
    left = wing(1)
    right = wing(-1)
    swimmer = sitting()

    for obj in (left, right, swimmer):
        obj.parent = bird
        obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        obj.rotation_mode = 'XYZ'

    objects = (bird, left, right, swimmer)

    total = 0

    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        total += len(mesh.loop_triangles)

        detail = mesh.attributes.get("detail")

        if (
            detail is None
            or detail.domain != 'FACE'
            or detail.data_type != 'FLOAT'
        ):
            raise RuntimeError(
                "Missing face detail attribute on " + obj.name
            )

        for name in ATTRIBUTE_NAMES:
            attr = mesh.attributes.get(name)
            if (
                attr is None
                or attr.domain != 'POINT'
                or attr.data_type != 'FLOAT_VECTOR'
            ):
                raise RuntimeError(
                    "Missing feather coordinates on " + obj.name
                )

        if not mesh.materials:
            raise RuntimeError("Missing material on " + obj.name)

        if any(
            polygon.material_index >= len(mesh.materials)
            for polygon in mesh.polygons
        ):
            raise RuntimeError("Invalid material slot on " + obj.name)

    if total > S["triangle_limit"]:
        raise RuntimeError("Triangle limit exceeded: " + str(total))

    return objects


build()
