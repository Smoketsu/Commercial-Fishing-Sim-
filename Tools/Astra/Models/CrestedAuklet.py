import bpy
import math
import random
from mathutils import Vector, Quaternion


# All dimensions are in millimetres. Colours are sRGB.
SPECIES = {
    "name": "CrestedAuklet",
    "unit": 0.001,
    "seed": 27831,
    "length": 240.0,
    "span": 440.0,
    "triangle_limit": 6600,
    "shoulder": (29.0, -22.0, 14.0),
    "sitting_origin": (0.0, 0.0, -300.0),
    "sitting_sink": 3.2,

    "head_sides": 16,
    "body_sides": 20,
    "tail_sides": 16,

    # Y, half breadth, dorsal Z, ventral Z.
    "head": [
        (-105.50,  5.55, 17.70,  4.65),
        (-103.70, 10.23, 25.32,  0.28),
        (-101.25, 13.62, 29.85, -2.87),
        ( -98.25, 16.23, 33.14, -5.19),
        ( -94.95, 17.95, 35.01, -6.65),
        ( -91.05, 18.76, 35.83, -7.64),
        ( -87.00, 19.13, 36.03, -8.42),
    ],

    "flight_sections": [
        (-83.0, 19.47, 35.89,  -9.42),
        (-79.0, 20.02, 35.15, -10.64),
        (-74.0, 21.10, 33.83, -12.39),
        (-69.0, 22.71, 32.50, -14.91),
        (-64.0, 24.80, 31.78, -17.94),
        (-58.0, 27.81, 31.90, -21.79),
        (-52.0, 31.12, 32.87, -26.11),
        (-46.0, 34.30, 34.37, -30.40),
        (-39.0, 37.05, 36.00, -34.30),
        (-31.0, 39.45, 37.70, -37.50),
        (-22.0, 40.65, 39.00, -39.40),
        (-10.0, 41.55, 39.70, -40.10),
        (  3.0, 41.45, 39.35, -39.70),
        ( 17.0, 39.70, 37.90, -37.00),
        ( 31.0, 36.75, 35.05, -32.50),
        ( 45.0, 32.85, 31.20, -26.00),
        ( 58.0, 28.10, 26.50, -18.90),
        ( 69.0, 23.70, 21.65, -12.60),
        ( 78.0, 19.80, 17.15,  -7.10),
        ( 85.0, 17.10, 13.30,  -2.10),
        ( 90.0, 15.60, 10.40,   0.50),
        ( 94.0, 15.25,  8.35,   2.30),
        ( 99.0, 15.75,  7.10,   3.50),
        (110.0, 16.80,  6.20,   4.00),
        (120.0, 16.85,  5.85,   4.10),
    ],

    "sitting_head": {
        "y_scale": 1.12,
        "z_scale": 1.12,
        "x_scale": 1.145,
        "y_offset": 39.16,
        "z_offset": 63.15,
        "ventral": [
            (-79.00, 68.95),
            (-76.98, 64.51),
            (-74.20, 60.91),
            (-71.71, 57.88),
            (-70.35, 55.40),
            (-69.96, 52.90),
            (-70.30, 50.10),
        ],
    },

    # Dorsal Y and Z, half breadth, ventral Y and Z.
    "sitting_sections": [
        (-53.8, 103.25, 22.65, -71.20,  46.95),
        (-49.1, 102.62, 23.58, -72.35,  43.45),
        (-44.5, 101.03, 24.65, -73.95,  39.48),
        (-40.2,  98.42, 25.91, -75.90,  35.01),
        (-36.6,  94.88, 27.47, -77.86,  30.05),
        (-33.7,  90.47, 29.36, -79.37,  24.89),
        (-31.4,  85.31, 31.57, -80.23,  19.52),
        (-29.4,  79.77, 33.78, -80.16,  14.10),
        (-27.2,  73.98, 35.89, -79.13,   8.55),
        (-24.4,  68.32, 37.67, -77.08,   3.00),
        (-20.7,  63.13, 39.17, -74.05,  -2.50),
        (-16.1,  58.67, 40.49, -70.00,  -8.00),
        (-10.5,  54.90, 41.47, -64.95, -13.00),
        ( -4.1,  52.03, 42.16, -58.95, -18.00),
        (  3.0,  49.83, 42.55, -51.50, -22.00),
        ( 11.0,  48.20, 42.75, -43.30, -25.60),
        ( 20.0,  46.85, 42.45, -34.00, -28.25),
        ( 29.2,  45.45, 41.85, -23.70, -29.70),
        ( 38.4,  43.90, 40.75, -13.00, -30.00),
        ( 46.7,  42.15, 39.35,  -2.00, -29.70),
        ( 54.0,  40.40, 37.55,   9.00, -28.00),
        ( 60.4,  38.95, 35.20,  20.00, -25.25),
        ( 66.0,  37.85, 32.35,  31.00, -21.00),
        ( 71.0,  37.20, 29.10,  41.00, -15.75),
        ( 75.0,  37.00, 25.65,  50.00,  -9.65),
        ( 79.0,  37.25, 22.35,  58.00,  -2.45),
        ( 82.0,  37.70, 19.45,  65.00,   5.45),
        ( 85.0,  38.35, 17.15,  71.00,  13.00),
        ( 88.0,  39.25, 15.60,  77.00,  20.20),
        ( 91.0,  40.35, 14.65,  83.00,  27.35),
        ( 94.0,  41.55, 14.25,  89.00,  34.15),
        ( 99.0,  43.35, 14.60,  98.00,  40.15),
        (106.0,  46.50, 14.85, 106.00,  44.50),
    ],

    "cheek": (-89.8, 8.60, 12.2, 9.20, 1.03),
    "shoulder_swelling": (2.45, -22.0, 15.8, 27.5, 17.3),
    "tail_rounding": 4.45,
    "tail_scallop": 0.42,

    "bill": {
        "base": -105.50,
        "tip": (-120.0, 6.72),
        "base_shape": (-0.45, 0.43, -0.12),
        "sections": [
            (-119.48, 1.10,  8.85, 5.67, 12),
            (-118.26, 2.18, 12.10, 4.75, 12),
            (-115.70, 3.48, 15.38, 4.15, 12),
            (-112.05, 4.48, 17.25, 4.02, 16),
            (-108.35, 5.15, 17.93, 4.22, 16),
        ],
        "gape_origin": -120.0,
        "gape_z": 6.72,
        "gape_slope": 0.053,
        "gape_curve": 0.00615,
        "tip_end": -118.36,

        # Anatomical station, plate progression, centre height,
        # half height and outward relief.
        "plate_sections": [
            (0.00, 0.00, 8.89, 1.12, 0.12),
            (0.48, 0.32, 8.99, 1.13, 0.59),
            (1.00, 0.65, 9.33, 0.98, 0.53),
            (2.00, 1.15, 10.72, 0.72, 0.00),
        ],
        "plate_samples": (2.0, 1.0, 0.0, -1.0, -2.0),
    },

    "eye": {
        "y": -91.15,
        "z": 15.47,
        "iris_radius": 2.50,
        "pupil_radius": 1.25,
        "socket_width": 4.65,
        "socket_depth": 0.40,
        "rise": 0.315,
        "sides": 12,
        "rings": (2.92, 2.49, 1.25),
        "flight_station": 5,
        "sitting_station": 6,
    },

    "postocular": {
        "start": 2.48,
        "length": 25.0,
        "drop": 5.85,
        "arch": 1.01,
        "width": 0.77,
        "fibres": [
            (-0.20, 0.82, -0.45, -0.12, 0.62),
            (-0.08, 0.94, -0.23,  0.08, 0.85),
            ( 0.04, 1.00,  0.04,  0.13, 0.98),
            ( 0.17, 0.91,  0.29, -0.06, 0.78),
            ( 0.25, 0.76,  0.41,  0.05, 0.48),
        ],
    },

    "crest": {
        "root_z": 21.90,
        "root_sink": 3.0,
        "max_edge": 9.0,
        "section_count": 8,
        "section_sides": 3,
        "widths": (2.50, 2.90, 3.05, 2.95, 2.65, 2.15, 1.45, 0.40),
        "thickness_ratio": 0.42,
    },

    "foot": [
        (4.80,  72.0, -2.45, 2.30, 2.30),
        (4.86,  84.7, -1.55, 2.80, 1.95),
        (4.91,  97.0,  2.19, 4.27, 1.54),
        (4.86, 109.4,  2.78, 4.42, 0.92),
    ],

    # Leading X and Y, trailing X and Y, remex coordinate.
    "wing_outline": [
        ( 15.0, -35.70,  15.0, -12.00, -2.60),
        ( 19.0, -44.10,  19.0,  -1.00, -2.05),
        ( 25.0, -49.10,  25.0,   5.90, -1.40),
        ( 29.0, -47.35,  29.0,   8.15, -1.02),
        ( 34.0, -45.48,  34.0,  10.10, -0.57),
        ( 41.0, -44.10,  41.0,  11.65,  0.00),
        ( 54.0, -43.50,  54.0,  11.24,  1.00),
        ( 66.0, -43.70,  66.0,  11.65,  2.00),
        ( 72.0, -44.20,  72.0,   9.95,  2.50),
        ( 78.0, -44.90,  78.0,   9.70,  3.00),
        ( 84.0, -45.55,  84.0,   7.65,  3.50),
        ( 89.0, -45.95,  90.0,   7.10,  4.00),
        ( 94.0, -46.05,  96.0,   5.20,  4.50),
        ( 97.0, -46.04, 102.0,   5.90,  5.00),
        ( 99.0, -46.01, 109.0,   5.55,  5.50),
        (101.0, -45.96, 116.0,   7.45,  6.00),
        (102.5, -45.91, 123.0,   7.85,  6.50),
        (104.0, -45.85, 130.0,  10.10,  7.00),
        (105.0, -45.81, 136.0,  10.10,  7.50),
        (106.0, -45.76, 145.0,  12.20,  8.00),
        (107.0, -45.71, 150.0,  11.10,  8.31),
        (108.0, -45.65, 147.8,   6.80,  8.50),
        (110.0, -45.51, 160.0,  11.00,  8.93),
        (111.3, -45.42, 164.2,  11.20,  9.08),
        (112.6, -45.31, 167.0,  10.25,  9.30),
        (114.0, -45.19, 163.8,   5.65,  9.50),
        (116.0, -45.00, 178.0,   9.30,  9.93),
        (117.4, -44.86, 182.0,   9.50, 10.09),
        (119.0, -44.68, 185.0,   8.20, 10.30),
        (120.5, -44.50, 180.6,   3.40, 10.50),
        (123.0, -44.18, 195.0,   6.00, 10.95),
        (125.0, -43.91, 199.0,   5.70, 11.10),
        (127.0, -43.61, 201.0,   4.40, 11.30),
        (129.0, -43.30, 195.0,  -0.65, 11.50),
        (133.0, -42.61, 209.0,   0.25, 11.98),
        (136.5, -41.95, 212.0,  -1.40, 12.29),
        (139.0, -41.44, 205.5,  -6.05, 12.50),
        (148.0, -39.36, 216.0,  -6.00, 12.87),
        (163.0, -35.04, 219.0,  -6.90, 13.04),
        (185.0, -26.77, 220.0,  -8.40, 13.23),
        (209.0, -15.11, 218.0, -10.20, 13.43),
    ],

    "wing_root_pole": (12.0, -22.0, 14.0),
    "wing_tip_pole": (214.0, -13.05, 13.10),

    "wing_section": [
        (0.000,  0.00),
        (0.032,  0.69),
        (0.140,  1.00),
        (0.363,  0.84),
        (0.680,  0.48),
        (1.000,  0.19),
        (1.000, -0.19),
        (0.680, -0.39),
        (0.290, -0.76),
        (0.046, -0.68),
    ],

    "wing_heights": [
        ( 15.0, 3.75, 0.20),
        ( 19.0, 6.15, 0.56),
        ( 25.0, 8.35, 1.09),
        ( 29.0, 8.05, 1.31),
        ( 34.0, 7.30, 1.62),
        ( 41.0, 6.36, 2.05),
        ( 54.0, 5.65, 2.45),
        ( 79.0, 5.00, 2.75),
        ( 95.0, 4.75, 2.85),
        (110.0, 4.15, 2.65),
        (130.0, 3.55, 2.20),
        (150.0, 2.95, 1.70),
        (180.0, 2.10, 1.05),
        (200.0, 1.40, 0.55),
        (209.0, 0.95, 0.24),
    ],

    "wing_level": 14.0,
    "wing_outer_drop": 1.15,
    "wing_trailing_half_depth": 0.94,
    "wing_root_blend": (26.0, 55.0),

    "fold_sections": [
        (17.65, 65.0, 76.0, 0.13),
        (18.45, 52.0, 84.0, 0.42),
        (19.45, 40.0, 90.5, 0.72),
        (20.65, 32.0, 95.0, 0.92),
        (22.25, 24.0, 97.0, 1.00),
        (24.15, 18.0, 96.0, 1.00),
        (26.00, 14.0, 92.0, 0.98),
        (27.85, 11.0, 86.0, 0.95),
        (29.45,  8.0, 81.0, 0.91),
        (30.85,  5.5, 75.0, 0.87),
        (32.00,  3.0, 68.0, 0.81),
        (33.00,  1.0, 60.0, 0.74),
        (34.65, -4.0, 49.0, 0.68),
        (36.10, -8.5, 37.0, 0.60),
        (37.35,-14.0, 24.0, 0.51),
        (38.60,-18.0, 10.0, 0.39),
    ],

    "fold_section": [
        (0.000, -0.78),
        (0.132,  0.72),
        (0.335,  1.82),
        (0.551,  2.62),
        (0.762,  2.83),
        (0.916,  2.41),
        (1.000,  0.79),
        (0.982, -1.10),
        (0.615, -1.78),
        (0.175, -1.39),
    ],

    "fold_root": (16.95, 71.0, -1.35),
    "fold_tip": (-2.30, 107.85, 47.83),
    "fold_crossing_height": 0.93,
    "fold_lip_drop": 0.61,
    "fold_quills": 6.35,

    "feathers": {
        "head_length": 3.72,
        "head_width": 3.70,
        "body_length": 8.55,
        "body_width": 7.85,
        "covert_length": 8.85,
        "covert_width": 7.42,
        "tail_width": 6.55,
        "body_bump": 0.00043,
        "wing_bump": 0.00048,
        "fine_bump": 0.000047,
        "crest_bump": 0.000052,
        "body_strength": 0.57,
        "wing_strength": 0.59,
    },

    "colours": {
        "back":          ( 40,  38,  37),
        "mantle":        ( 48,  45,  43),
        "scapular":      ( 54,  50,  47),
        "breast":        ( 76,  73,  71),
        "belly":         ( 84,  80,  77),
        "head":          ( 38,  36,  35),
        "cheek":         ( 45,  42,  40),
        "throat":        ( 56,  52,  49),
        "wing":          ( 44,  42,  41),
        "wing_under":    ( 62,  59,  57),
        "covert":        ( 51,  48,  46),
        "flight":        ( 39,  38,  38),
        "primary":       ( 35,  34,  35),
        "tail":          ( 40,  38,  37),
        "edge":          ( 83,  77,  71),
        "under_edge":    (104,  99,  93),
        "shaft":         ( 71,  67,  63),
        "crest":         ( 40,  38,  36),
        "crest_light":   ( 62,  58,  54),
        "dark":          ( 30,  28,  27),
        "eye_rim":       ( 34,  31,  29),
        "iris":          (225, 222, 209),
        "iris_outer":    (192, 188, 169),
        "white":         (229, 228, 222),
        "plume_shadow":  (171, 172, 166),
        "bill":          (209,  77,  34),
        "bill_upper":    (223,  94,  42),
        "bill_lower":    (178,  59,  30),
        "bill_side":     (199,  67,  32),
        "bill_base":     (189,  63,  30),
        "horn":          (220, 182, 104),
        "gape":          ( 72,  34,  26),
        "plate":         (203,  71,  32),
        "plate_light":   (219,  87,  39),
        "foot":          ( 94, 100, 102),
        "foot_shadow":   ( 66,  72,  76),
    },
}


S = SPECIES
MM = S["unit"]
TAU = math.tau
ZERO = (0.0, 0.0, 0.0)
MATERIALS = {}
OBJECTS = []
CREST_REPORT = []

random.seed(S["seed"])


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lookup(rows, x, column):
    if x <= rows[0][0]:
        return rows[0][column]

    for a, b in zip(rows, rows[1:]):
        if x <= b[0]:
            return lerp(
                a[column],
                b[column],
                (x - a[0]) / (b[0] - a[0]),
            )

    return rows[-1][column]


def colour(name):
    def linear(c):
        c /= 255.0

        if c <= 0.04045:
            return c / 12.92

        return ((c + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in S["colours"][name]) + (1.0,)


def head_position(y, z, seated):
    if not seated:
        return y, z

    h = S["sitting_head"]

    return (
        h["y_offset"] + y * h["y_scale"],
        h["z_offset"] + z * h["z_scale"],
    )


def face_coordinates(y, z, seated):
    if not seated:
        return y, z

    h = S["sitting_head"]

    return (
        (y - h["y_offset"]) / h["y_scale"],
        (z - h["z_offset"]) / h["z_scale"],
    )


def bill_translation(seated):
    if not seated:
        return Vector(ZERO)

    y, z = head_position(S["bill"]["base"], 10.0, True)

    return Vector((
        0.0,
        y - S["bill"]["base"],
        z - 10.0,
    ))


def gape_height(y):
    b = S["bill"]
    d = y - b["gape_origin"]

    return (
        b["gape_z"]
        + b["gape_slope"] * d
        + b["gape_curve"] * d * d
    )


def bill_base_position(angle, seated):
    b = S["bill"]

    sn = math.sin(angle)
    cs = math.cos(angle)

    y, width, top, bottom = S["head"][0]
    upper, side, lower = b["base_shape"]

    x = width * sn * (1.0 - 0.076 * cs)

    y += side * sn * sn
    y += upper * max(0.0, cs) ** 2
    y += lower * max(0.0, -cs) ** 2

    z = lerp(bottom, top, 0.5 + 0.5 * cs)

    return Vector((x, y, z)) + bill_translation(seated)


class Geometry:
    ATTRIBUTES = (
        "quill",
        "anatomy",
        "layer",
        "zones",
        "pose",
        "tract",
        "facial",
        "horn",
    )

    def __init__(self, name, origin=ZERO):
        self.name = name
        self.origin = Vector(origin)
        self.points = []
        self.faces = []
        self.slots = []
        self.surface = []
        self.details = []
        self.attributes = {key: [] for key in self.ATTRIBUTES}
        self.normal_targets = {}

    def vertex(self, position, quill=ZERO, anatomy=ZERO,
               layer=ZERO, zones=ZERO, pose=ZERO,
               tract=ZERO, facial=ZERO,
               horn=(2.0, 0.0, 0.0)):
        index = len(self.points)
        self.points.append(Vector(position))

        for key, value in (
            ("quill", quill),
            ("anatomy", anatomy),
            ("layer", layer),
            ("zones", zones),
            ("pose", pose),
            ("tract", tract),
            ("facial", facial),
            ("horn", horn),
        ):
            self.attributes[key].append(tuple(value))

        return index

    def face(self, indices, material, detail=0.2):
        poly = []

        for index in indices:
            if not poly or poly[-1] != index:
                poly.append(index)

        if len(poly) > 1 and poly[0] == poly[-1]:
            poly.pop()

        if len(poly) < 3:
            return

        assert len(set(poly)) == len(poly)

        if material not in self.slots:
            self.slots.append(material)

        self.faces.append(tuple(poly))
        self.surface.append(self.slots.index(material))
        self.details.append(float(detail))

    def orient_component(self, start):
        reference = self.points[self.faces[start][0]]
        volume = 0.0

        for face in self.faces[start:]:
            a = self.points[face[0]] - reference

            for j in range(1, len(face) - 1):
                b = self.points[face[j]] - reference
                c = self.points[face[j + 1]] - reference
                volume += a.dot(b.cross(c))

        assert abs(volume) > 1.0e-10

        if volume < 0.0:
            for i in range(start, len(self.faces)):
                self.faces[i] = tuple(reversed(self.faces[i]))

        return abs(volume) / 6.0

    def bridge(self, a, b, material, detail=0.2,
               angles_a=None, angles_b=None):
        na = len(a)
        nb = len(b)

        if angles_a is None:
            angles_a = [TAU * i / na for i in range(na)]

        if angles_b is None:
            angles_b = [TAU * i / nb for i in range(nb)]

        aa = list(angles_a) + [TAU]
        bb = list(angles_b) + [TAU]

        ia = 0
        ib = 0

        def put(indices):
            d = detail(indices) if callable(detail) else detail
            self.face(indices, material, d)

        while ia < na or ib < nb:
            next_a = aa[ia + 1] if ia < na else 1.0e12
            next_b = bb[ib + 1] if ib < nb else 1.0e12

            va = a[ia % na]
            vb = b[ib % nb]

            if abs(next_a - next_b) < 1.0e-6:
                put((
                    va,
                    a[(ia + 1) % na],
                    b[(ib + 1) % nb],
                    vb,
                ))

                ia += 1
                ib += 1

            elif next_a < next_b:
                put((va, a[(ia + 1) % na], vb))
                ia += 1

            else:
                put((va, b[(ib + 1) % nb], vb))
                ib += 1

    def flat_end(self, ring, material, detail=0.2):
        n = len(ring)
        assert n % 4 == 0

        q = n // 4

        for j in range(-q, q):
            k = j + 1

            self.face((
                ring[j % n],
                ring[k % n],
                ring[(n // 2 - k) % n],
                ring[(n // 2 - j) % n],
            ), material, detail)

    def loft(self, rings, material, first=None, last=None,
             detail=0.2, flat_end=False):
        start = len(self.faces)

        def put(indices):
            d = detail(indices) if callable(detail) else detail
            self.face(indices, material, d)

        if first is None:
            put(tuple(reversed(rings[0])))
        else:
            ring = rings[0]

            for j in range(len(ring)):
                put((
                    first,
                    ring[(j + 1) % len(ring)],
                    ring[j],
                ))

        for a, b in zip(rings, rings[1:]):
            self.bridge(a, b, material, detail)

        ring = rings[-1]

        if flat_end:
            self.flat_end(ring, material, detail)
        elif last is None:
            put(ring)
        else:
            for j in range(len(ring)):
                put((
                    last,
                    ring[j],
                    ring[(j + 1) % len(ring)],
                ))

        self.orient_component(start)

        return start

    def normal_target(self, index, direction, amount):
        v = Vector(direction)

        if v.length_squared > 1.0e-12:
            self.normal_targets[index] = (
                v.normalized(),
                clamp(amount),
            )

    def check_closed_component(self, start, max_edge=None):
        edges = {}
        vertices = set()
        longest = 0.0
        triangles = 0

        for face in self.faces[start:]:
            vertices.update(face)
            triangles += len(face) - 2

            for a, b in zip(face, face[1:] + face[:1]):
                key = (min(a, b), max(a, b))
                count, direction = edges.get(key, (0, 0))

                edges[key] = (
                    count + 1,
                    direction + (1 if a < b else -1),
                )

                length = (self.points[a] - self.points[b]).length

                assert length > 1.0e-7

                longest = max(longest, length)

        assert all(
            count == 2 and direction == 0
            for count, direction in edges.values()
        )

        assert (
            len(vertices)
            - len(edges)
            + len(self.faces[start:])
        ) == 2

        if max_edge is not None:
            assert longest <= max_edge + 1.0e-6, (
                self.name, longest, max_edge
            )

        return len(vertices), triangles, longest

    def finish(self):
        used = sorted({
            i
            for face in self.faces
            for i in face
        })

        remap = {old: new for new, old in enumerate(used)}

        vertices = [
            tuple((self.points[i] - self.origin) * MM)
            for i in used
        ]

        faces = [
            tuple(remap[i] for i in face)
            for face in self.faces
        ]

        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(vertices, [], faces)
        mesh.update()

        for key in self.slots:
            mesh.materials.append(MATERIALS[key])

        for polygon, slot in zip(mesh.polygons, self.surface):
            polygon.material_index = slot
            polygon.use_smooth = True

        for key, values in self.attributes.items():
            attr = mesh.attributes.new(
                name=key,
                type='FLOAT_VECTOR',
                domain='POINT',
            )

            attr.data.foreach_set(
                "vector",
                [float(c) for i in used for c in values[i]],
            )

        detail = mesh.attributes.new(
            name="detail",
            type='FLOAT',
            domain='FACE',
        )

        detail.data.foreach_set("value", self.details)

        mesh.update()

        if self.normal_targets:
            normals = [Vector(v.normal) for v in mesh.vertices]

            for old, (target, amount) in self.normal_targets.items():
                if old not in remap:
                    continue

                index = remap[old]
                original = normals[index]

                if original.dot(target) > 0.001:
                    direction = original.lerp(target, amount)

                    if direction.length_squared > 1.0e-12:
                        normals[index] = direction.normalized()

            mesh.normals_split_custom_set_from_vertices(
                [tuple(n) for n in normals]
            )

        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        obj.location = self.origin * MM

        OBJECTS.append(obj)

        return obj


def trunk_sections(seated):
    sections = []

    for i, (y, width, top, bottom) in enumerate(S["head"]):
        yt, zt = head_position(y, top, seated)
        yb, zb = head_position(y, bottom, seated)

        if seated:
            yb, zb = S["sitting_head"]["ventral"][i]

            width *= lerp(
                1.0,
                S["sitting_head"]["x_scale"],
                smooth(0.0, 3.0, i),
            )

        sections.append((yt, zt, width, yb, zb))

    if seated:
        sections.extend(S["sitting_sections"])
    else:
        sections.extend(
            (y, top, width, y, bottom)
            for y, width, top, bottom in S["flight_sections"]
        )

    return sections


def trunk_position(section, angle, index, count, seated):
    if index == 0:
        return bill_base_position(angle, seated)

    yt, zt, width, yb, zb = section

    sn = math.sin(angle)
    cs = math.cos(angle)

    x = width * sn
    y = lerp(yb, yt, 0.5 + 0.5 * cs)
    z = lerp(zb, zt, 0.5 + 0.5 * cs)

    ly, lz = face_coordinates(y, z, seated)

    if index < 18:
        cy, cz, wy, wz, amount = S["cheek"]

        cheek = amount * math.exp(
            -((ly - cy) / wy) ** 2
            - ((lz - cz) / wz) ** 2
        )

        e = S["eye"]

        socket = e["socket_depth"] * math.exp(
            -((ly - e["y"]) / e["socket_width"]) ** 2
            - ((lz - e["z"]) / e["socket_width"]) ** 2
        )

        x += math.copysign(
            (cheek - socket) * sn * sn,
            sn,
        )

        cranial = smooth(0.0, 3.0, index)
        cranial *= 1.0 - smooth(8.0, 13.0, index)

        x *= 1.0 + 0.041 * cranial * cs * cs

        x *= (
            1.0
            - 0.073 * cs
            * (1.0 - smooth(0.0, 2.0, index))
        )

        z += (
            0.79 * cranial
            * smooth(0.32, 0.93, cs)
            * sn * sn
        )

        if seated:
            throat = math.exp(-((index - 8.9) / 3.7) ** 2)
            x *= 1.0 + 0.042 * throat * (1.0 - cs) * 0.5

    if not seated:
        depth, sy, sz, wy, wz = S["shoulder_swelling"]

        swelling = depth * math.exp(
            -((y - sy) / wy) ** 2
            - ((z - sz) / wz) ** 2
        )

        x += math.copysign(swelling * sn * sn, sn)
        z += 0.49 * swelling * smooth(0.04, 0.79, cs)

    tail = smooth(count - 5.0, count - 1.0, index)

    if tail > 0.0:
        lateral = math.asin(
            clamp(sn, -1.0, 1.0)
        ) / (math.pi * 0.5)

        x = lerp(x, width * lateral, tail)

        middle = (zt + zb) * 0.5

        profile = math.sqrt(
            max(0.0, 1.0 - abs(lateral) ** 4)
        )

        flat = middle + math.copysign(
            0.5 * (zt - zb) * profile,
            cs,
        )

        z = lerp(z, flat, tail)
        z += tail * 0.56 * lateral * lateral

        if index == count - 1:
            a = abs(lateral)

            rounding = S["tail_rounding"] * a ** 2.65

            scallop = (
                S["tail_scallop"]
                * math.sin(2.0 * math.pi * lateral) ** 2
                * (1.0 - a * 0.50)
            )

            y -= rounding + scallop

            if seated:
                z -= 0.26 * rounding

    return Vector((x, y, z))


def surface_position(sections, station, angle, seated):
    count = len(sections)

    ia = min(count - 1, int(math.floor(station)))
    ib = min(count - 1, ia + 1)

    a = trunk_position(
        sections[ia], angle, ia, count, seated
    )

    if ia == ib or abs(station - ia) < 1.0e-8:
        return a

    b = trunk_position(
        sections[ib], angle, ib, count, seated
    )

    t = station - ia

    p = a.lerp(b, t)

    if station < 1.0:
        p.y -= (
            0.18 * math.sin(math.pi * t)
            * math.sin(angle) ** 2
        )

    return p


def plate_ring_angles(sections, station, seated):
    b = S["bill"]
    profile = b["plate_sections"]
    move = bill_translation(seated)

    centre = lookup(profile, station, 2) + move.z
    width = lookup(profile, station, 3)

    a3 = TAU * 3.0 / 16.0
    a6 = TAU * 6.0 / 16.0

    high = surface_position(
        sections, station, a3, seated
    ).z

    low = surface_position(
        sections, station, a6, seated
    ).z

    positive = [
        0.0,
        TAU / 16.0,
        TAU * 2.0 / 16.0,
        a3,
    ]

    previous = a3

    for j, sample in enumerate(b["plate_samples"]):
        value = centre + sample * width

        value = clamp(
            value,
            low + 0.18 + 0.05 * (4 - j),
            high - 0.18 - 0.05 * j,
        )

        lo = previous + 0.003
        hi = a6 - 0.003 * (5 - j)

        for iteration in range(24):
            mid = 0.5 * (lo + hi)

            z = surface_position(
                sections, station, mid, seated
            ).z

            if z > value:
                lo = mid
            else:
                hi = mid

        angle = 0.5 * (lo + hi)

        positive.append(angle)
        previous = angle

    positive.extend((
        a6,
        TAU * 7.0 / 16.0,
        math.pi,
    ))

    angles = positive + [
        TAU - a for a in reversed(positive[1:-1])
    ]

    assert len(angles) == 22

    assert all(
        b > a
        for a, b in zip(angles, angles[1:])
    )

    return angles


def regular_ring_angles(station, n, seated):
    result = []

    for j in range(n):
        a = TAU * j / n

        if seated and 3 <= station <= 12:
            shift = (
                0.205
                * smooth(2.5, 8.0, station)
                * (1.0 - smooth(8.0, 12.0, station))
            )

            a -= shift * math.sin(a)

        result.append(a)

    return result


def add_bill(g, seated):
    b = S["bill"]
    move = bill_translation(seated)

    rings = []

    for i, (y, width, top, bottom, n) in enumerate(b["sections"]):
        ring = []

        for j in range(n):
            a = TAU * j / n
            sn = math.sin(a)
            cs = math.cos(a)

            x = width * sn * (1.0 - 0.105 * cs)
            z = lerp(bottom, top, 0.5 + 0.5 * cs)

            hook = 1.0 - smooth(-119.8, -116.10, y)

            yy = y - 0.24 * hook * max(0.0, cs)
            zz = z - 0.31 * hook * max(0.0, cs)

            point = Vector((x, yy, zz)) + move

            ring.append(g.vertex(
                point,
                (yy, zz, cs),
                (yy, zz, abs(x)),
                (zz - gape_height(yy), abs(sn), 0.0),
                (0.0, 0.0, 0.0),
                (float(i), 0.0, 0.0),
                horn=(-1.0, zz - gape_height(yy), 0.0),
            ))

        rings.append(ring)

    y, z = b["tip"]

    pole = g.vertex(
        Vector((0.0, y, z)) + move,
        (y, z, 0.0),
        (y, z, 0.0),
        (0.0, 0.0, 0.0),
        horn=(-1.0, 0.0, 0.0),
    )

    return rings, pole


def projected_surface(triangles, y, z):
    best = -1.0e12
    result = None

    for p, q, r, indices in triangles:
        dy1 = q.y - p.y
        dz1 = q.z - p.z
        dy2 = r.y - p.y
        dz2 = r.z - p.z

        determinant = dy1 * dz2 - dz1 * dy2

        if abs(determinant) < 1.0e-10:
            continue

        u = (
            (y - p.y) * dz2 - (z - p.z) * dy2
        ) / determinant

        v = (
            dy1 * (z - p.z) - dz1 * (y - p.y)
        ) / determinant

        if u >= -1.0e-5 and v >= -1.0e-5 and u + v <= 1.00001:
            x = p.x + u * (q.x - p.x) + v * (r.x - p.x)

            if x > best:
                best = x
                result = (
                    x,
                    indices,
                    (1.0 - u - v, u, v),
                )

    return result


def preliminary_head_triangles(g, rings):
    triangles = []

    for i in range(3, min(12, len(rings) - 1)):
        a = rings[i]
        b = rings[i + 1]

        assert len(a) == len(b)

        for j in range(len(a) // 2):
            for indices in (
                (a[j], a[j + 1], b[j + 1]),
                (a[j], b[j + 1], b[j]),
            ):
                triangles.append((
                    g.points[indices[0]],
                    g.points[indices[1]],
                    g.points[indices[2]],
                    indices,
                ))

    return triangles


def interpolated_attributes(g, indices, weights):
    result = {}

    for key, values in g.attributes.items():
        result[key] = tuple(
            sum(
                values[index][axis] * weight
                for index, weight in zip(indices, weights)
            )
            for axis in range(3)
        )

    return result


def add_integrated_eyes(g, rings, triangles, seated):
    e = S["eye"]

    station = (
        e["sitting_station"]
        if seated else e["flight_station"]
    )

    y0, z0 = head_position(e["y"], e["z"], seated)

    n = S["head_sides"]

    centre_sample = projected_surface(triangles, y0, z0)
    assert centre_sample is not None

    x0, centre_indices, centre_weights = centre_sample

    def sample_x(y, z):
        result = projected_surface(triangles, y, z)
        return result[0] if result is not None else x0

    slope_y = (
        sample_x(y0 + 1.75, z0)
        - sample_x(y0 - 1.75, z0)
    ) / 3.50

    slope_z = (
        sample_x(y0, z0 + 1.75)
        - sample_x(y0, z0 - 1.75)
    ) / 3.50

    outer_radius = e["rings"][0]

    for side in (1, -1):
        j0 = n // 4 if side > 0 else 3 * n // 4

        boundary = [
            rings[station - 2][j0],
            rings[station - 2][j0 + 1],
            rings[station - 1][j0 + 1],
            rings[station][j0 + 1],
            rings[station + 1][j0 + 1],
            rings[station + 2][j0 + 1],
            rings[station + 2][j0],
            rings[station + 2][j0 - 1],
            rings[station + 1][j0 - 1],
            rings[station][j0 - 1],
            rings[station - 1][j0 - 1],
            rings[station - 2][j0 - 1],
        ]

        eye_rings = []

        for number, radius in enumerate(e["rings"]):
            ring = []

            for j in range(e["sides"]):
                a = TAU * j / e["sides"]

                u = -radius * math.cos(a)
                v = -side * radius * math.sin(a)

                y = y0 + u
                z = z0 + v

                sample = projected_surface(triangles, y, z)

                if sample is None:
                    sample = centre_sample

                skin_x, indices, weights = sample
                attrs = interpolated_attributes(g, indices, weights)

                tangent_x = (
                    x0 + slope_y * u + slope_z * v
                    - 0.016 * radius * radius
                )

                blend = (0.48, 0.16, 0.035)[number]
                x = lerp(tangent_x, skin_x, blend)

                dome = e["rise"] * (
                    1.0 - (radius / outer_radius) ** 2
                )

                x += dome

                if number == 0:
                    x -= 0.036

                ly, lz = face_coordinates(y, z, seated)

                attrs["anatomy"] = (ly, lz, abs(x))
                attrs["facial"] = (u, v, 1.0)
                attrs["horn"] = (2.0, 0.0, 0.0)

                zone = attrs["zones"]

                attrs["zones"] = (
                    zone[0], zone[1], side * abs(zone[2])
                )

                index = g.vertex((side * x, y, z), **attrs)

                curvature = (
                    0.032
                    + 2.0 * e["rise"] / (outer_radius ** 2)
                )

                normal = Vector((
                    side,
                    -slope_y + curvature * u,
                    -slope_z + curvature * v,
                )).normalized()

                g.normal_target(
                    index,
                    normal,
                    (0.40, 0.91, 0.99)[number],
                )

                ring.append(index)

            eye_rings.append(ring)

        attrs = interpolated_attributes(
            g, centre_indices, centre_weights
        )

        attrs["facial"] = (0.0, 0.0, 1.0)
        attrs["anatomy"] = (e["y"], e["z"], x0)
        attrs["horn"] = (2.0, 0.0, 0.0)

        centre = g.vertex(
            (side * (x0 + e["rise"]), y0, z0),
            **attrs,
        )

        g.normal_target(
            centre,
            (side, -slope_y, -slope_z),
            1.0,
        )

        g.bridge(boundary, eye_rings[0], "body", 1.0)

        for a, b in zip(eye_rings, eye_rings[1:]):
            g.bridge(a, b, "eye", 1.0)

        inner = eye_rings[-1]

        for j in range(len(inner)):
            g.face((
                inner[j],
                inner[(j + 1) % len(inner)],
                centre,
            ), "eye", 1.0)


def add_trunk(g, seated):
    start = len(g.faces)

    sections = trunk_sections(seated)
    count = len(sections)

    raw = []
    rings = []
    angles = []

    f = S["feathers"]
    e = S["eye"]
    b = S["bill"]
    plate_profile = b["plate_sections"]

    eye_y, eye_z = head_position(e["y"], e["z"], seated)

    eye_station = (
        e["sitting_station"]
        if seated else e["flight_station"]
    )

    bill_rings, pole = add_bill(g, seated)

    transition = 17 if seated else 13
    move = bill_translation(seated)

    def section_size(i):
        return lerp(
            f["head_length"],
            f["body_length"],
            smooth(5.5, 16.0 if seated else 13.5, i),
        )

    def along_surface(station, angle):
        distance = 0.0
        coordinate = 0.0

        previous = surface_position(
            sections, 0, angle, seated
        )

        for k in range(1, int(math.floor(station)) + 1):
            current = surface_position(
                sections, k, angle, seated
            )

            length = (current - previous).length

            coordinate += length / section_size(k - 0.5)
            distance += length
            previous = current

        if station != math.floor(station):
            current = surface_position(
                sections, station, angle, seated
            )

            length = (current - previous).length

            coordinate += length / section_size(station)
            distance += length

        return distance, coordinate

    def make_ring(station, ring_angles):
        ring = []
        positions = []

        ia = int(math.floor(station))
        ib = min(count - 1, ia + 1)
        fraction = station - ia

        section = tuple(
            lerp(a, b, fraction)
            for a, b in zip(sections[ia], sections[ib])
        )

        for angle in ring_angles:
            sn = math.sin(angle)
            cs = math.cos(angle)

            point = surface_position(
                sections, station, angle, seated
            )

            horn = (2.0, 0.0, 0.0)

            # The breeding plate is a continuous part of the cheek.
            # Its raised surface shares all boundary vertices with
            # the bill and the surrounding facial plumage.
            if station <= 2.0:
                progress = lookup(plate_profile, station, 1)
                centre = lookup(plate_profile, station, 2)
                width = lookup(plate_profile, station, 3)
                relief = lookup(plate_profile, station, 4)

                vertical = (
                    point.z - move.z - centre
                ) / width

                exposed = smooth(
                    0.35, 0.78, abs(sn)
                )

                roll = (
                    1.0 - smooth(0.10, 1.95, abs(vertical))
                )

                amount = relief * roll * exposed

                point.x += math.copysign(
                    0.59 * amount, sn
                )

                point.y -= 0.73 * amount

                horn = (
                    progress,
                    vertical,
                    exposed,
                )

            positions.append(point)

            x, y, z = point

            travel, feather_u = along_surface(station, angle)

            head = 1.0 - smooth(
                6.0,
                17.5 if seated else 14.0,
                station,
            )

            tail = smooth(
                count - 5.7,
                count - 2.6,
                station,
            )

            arc = math.acos(clamp(cs, -1.0, 1.0))

            width = lerp(
                f["body_width"],
                f["head_width"],
                head,
            )

            yt, zt, rx, yb, zb = section
            rz = 0.5 * math.hypot(yt - yb, zt - zb)

            radius = 0.54 * rx + 0.46 * rz

            nominal_radius = lerp(37.0, 19.2, head)

            effective_radius = lerp(
                nominal_radius,
                clamp(radius, 12.0, 43.0),
                0.29,
            )

            ratio = effective_radius / width

            across = arc * ratio
            across += 0.24 * sn
            across += 0.13 * math.sin(2.0 * angle)

            across += (
                0.11 * sn
                * math.sin(0.43 * feather_u + angle)
            )

            u = feather_u

            u += 0.16 * math.sin(2.0 * angle)

            u += 0.12 * math.sin(
                3.0 * angle + 0.22 * feather_u
            )

            mantle_v = (
                ratio * sn * (1.0 + 0.25 * sn * sn)
            )

            mantle_v += (
                0.13 * math.sin(0.28 * u + 1.85 * sn)
            )

            mantle_u = u + 0.42 * sn * sn
            mantle_u += 0.13 * math.sin(0.41 * u + 2.65 * sn)

            ly, lz = face_coordinates(y, z, seated)

            if station == 0:
                ly = y - move.y
                lz = z - move.z

            if seated:
                low = lookup(
                    S["fold_sections"], station, 2
                )

                margin = (
                    math.radians(math.degrees(arc) - low)
                    * max(9.0, section[2])
                )

                coverage = smooth(17.0, 20.5, station)
                coverage *= 1.0 - smooth(33.0, 37.5, station)

            else:
                margin = 50.0
                coverage = 0.0

            facial_zone = (
                1.0 - smooth(11.5, 18.5, station)
            ) * smooth(0.11, 0.59, abs(sn))

            side = sn * smooth(0.03, 0.35, abs(sn))

            index = g.vertex(
                point,
                (u, across, cs),
                (ly, lz, abs(x)),
                (lz - gape_height(ly), abs(sn), margin),
                (head, tail, side),
                (travel, station, coverage),
                (mantle_u, mantle_v, x / f["tail_width"]),
                (y - eye_y, z - eye_z, facial_zone),
                horn,
            )

            ring.append(index)

        return ring, positions

    for i in range(count):
        if i < transition:
            n = S["head_sides"]
        elif i >= count - 6:
            n = S["tail_sides"]
        else:
            n = S["body_sides"]

        if i <= 2:
            ring_angles = plate_ring_angles(
                sections, float(i), seated
            )
        else:
            ring_angles = regular_ring_angles(
                i, n, seated
            )

        ring, positions = make_ring(float(i), ring_angles)

        rings.append(ring)
        angles.append(ring_angles)
        raw.append(positions)

    intermediate_angles = plate_ring_angles(
        sections, 0.48, seated
    )

    intermediate, unused = make_ring(
        0.48, intermediate_angles
    )

    n = len(bill_rings[0])

    for j in range(n):
        g.face((
            pole,
            bill_rings[0][(j + 1) % n],
            bill_rings[0][j],
        ), "bill", 0.45)

    for a, b_ring in zip(bill_rings, bill_rings[1:]):
        g.bridge(a, b_ring, "bill", 0.45)

    g.bridge(
        bill_rings[-1],
        rings[0],
        "bill",
        0.45,
        angles_b=angles[0],
    )

    triangles = preliminary_head_triangles(g, rings)

    def face_detail(indices):
        attrs = [g.attributes["facial"][k] for k in indices]

        u = sum(a[0] for a in attrs) / len(attrs)
        v = sum(a[1] for a in attrs) / len(attrs)

        if u < -6.5:
            return 0.45

        if -18.0 < u < 29.0 and -14.0 < v < 14.0:
            return 1.0

        return 0.2

    g.bridge(rings[0], intermediate, "body", 0.45)
    g.bridge(intermediate, rings[1], "body", 0.45)
    g.bridge(rings[1], rings[2], "body", 0.45)

    g.bridge(
        rings[2],
        rings[3],
        "body",
        0.45,
        angles_a=angles[2],
        angles_b=angles[3],
    )

    for i in range(3, count - 1):
        a = rings[i]
        b_ring = rings[i + 1]

        if eye_station - 2 <= i < eye_station + 2:
            n = len(a)

            assert len(a) == len(b_ring) == S["head_sides"]

            skip = {
                n // 4 - 1,
                n // 4,
                3 * n // 4 - 1,
                3 * n // 4,
            }

            for j in range(n):
                if j in skip:
                    continue

                k = (j + 1) % n

                face = (
                    a[j],
                    a[k],
                    b_ring[k],
                    b_ring[j],
                )

                g.face(face, "body", face_detail(face))
        else:
            g.bridge(a, b_ring, "body", face_detail)

    add_integrated_eyes(g, rings, triangles, seated)

    g.flat_end(rings[-1], "body")
    g.orient_component(start)

    return raw


def hermite_tangents(points):
    tangents = []

    for i, p in enumerate(points):
        if i == 0:
            tangent = points[1] - p

        elif i == len(points) - 1:
            tangent = p - points[i - 1]

        else:
            a = p - points[i - 1]
            b = points[i + 1] - p

            direction = (
                a.normalized() + b.normalized()
            ).normalized()

            tangent = direction * (
                2.0 * a.length * b.length
                / (a.length + b.length)
            )

        tangents.append(tangent)

    return tangents


def hermite_point(a, b, da, db, t):
    t2 = t * t
    t3 = t2 * t

    return (
        a * (2.0 * t3 - 3.0 * t2 + 1.0)
        + da * (t3 - 2.0 * t2 + t)
        + b * (-2.0 * t3 + 3.0 * t2)
        + db * (t3 - t2)
    )


def transported_frames(tangents):
    axis = tangents[0].normalized()

    lateral = Vector((1.0, 0.0, 0.0))

    lateral = (
        lateral - axis * lateral.dot(axis)
    ).normalized()

    frames = []

    for i, tangent in enumerate(tangents):
        new_axis = tangent.normalized()

        if i:
            rotation = axis.rotation_difference(new_axis)

            lateral = rotation @ lateral

            lateral = (
                lateral - new_axis * lateral.dot(new_axis)
            ).normalized()

        normal = new_axis.cross(lateral).normalized()

        frames.append((lateral.copy(), normal.copy()))
        axis = new_axis

    return frames


def curve_distances(points, tangents):
    distances = [0.0]

    for i in range(len(points) - 1):
        previous = points[i]
        length = 0.0

        for step in range(1, 17):
            t = step / 16.0

            p = hermite_point(
                points[i],
                points[i + 1],
                tangents[i],
                tangents[i + 1],
                t,
            )

            length += (p - previous).length
            previous = p

        distances.append(distances[-1] + length)

    return distances


def add_crest(g, raw, seated):
    c = S["crest"]
    move = bill_translation(seated)

    root_z = c["root_z"] + move.z

    skin_a = raw[0][0]
    skin_b = raw[1][0]

    fraction = clamp(
        (root_z - skin_a.z)
        / (skin_b.z - skin_a.z)
    )

    skin_y = lerp(skin_a.y, skin_b.y, fraction)

    root = Vector((
        0.0,
        skin_y + c["root_sink"],
        root_z,
    ))

    # A loose tuft of narrow plumes, each with its own length and curl.
    plumes = (
        # root x, root back, tip x, length, first heading, total turn
        (-1.5,  0.6, -5.2, 26.0,  92.0, 180.0),
        (-1.1, -0.5, -3.1, 30.4,  84.0, 172.0),
        (-0.8,  1.0, -4.0, 21.8, 100.0, 161.0),
        (-0.4, -0.2, -1.2, 34.9,  88.0, 188.0),
        (-0.1,  0.8,  0.5, 28.6,  96.0, 193.0),
        ( 0.2, -0.6,  1.5, 30.2,  81.0, 166.0),
        ( 0.6,  0.4,  2.4, 30.7,  90.0, 183.0),
        ( 0.9,  1.1,  4.4, 23.9,  98.0, 155.0),
        ( 1.2, -0.3,  3.6, 32.8,  86.0, 178.0),
        ( 1.6,  0.5,  5.6, 27.3,  94.0, 171.0),
    )
    count = c["section_count"]
    sides = c["section_sides"]

    for blade_index, (x0, back, x1, length, heading, turn) in enumerate(plumes):
        steps = 64
        path = [root + Vector((x0, back, 0.0))]

        for k in range(steps):
            t = (k + 0.5) / steps
            a = math.radians(heading - turn * t ** 1.45)
            ds = length / steps
            path.append(path[-1] + Vector((
                0.78 * (x1 - x0) * (smooth(0.0, 1.0, (k + 1) / steps) - smooth(0.0, 1.0, k / steps)),
                -math.cos(a) * ds,
                math.sin(a) * ds,
            )))

        # Closer together where the plume curls.
        centres = [path[round(steps * (i / (count - 1)) ** 0.80)] for i in range(count)]
        tangents = hermite_tangents(centres)
        distances = curve_distances(centres, tangents)
        frames = transported_frames(tangents)
        rings = []

        for i, centre in enumerate(centres):
            t = i / (count - 1)
            wide, thin = frames[i]
            axis = tangents[i].normalized()
            radius = 0.5 * c["widths"][i]
            depth = radius * c["thickness_ratio"]
            ring = []

            for j in range(sides):
                a = TAU * j / sides + math.pi / 2.0
                ca = math.cos(a)
                sa = math.sin(a)

                index = g.vertex(
                    centre + wide * (radius * ca) + thin * (depth * sa),
                    (distances[i], ca, sa),
                    (float(blade_index), t, radius),
                    (0.5 + 0.5 * ca, sa, t),
                )

                normal = (wide * ca + thin * sa).normalized()

                if i == count - 1:
                    normal = (normal + 0.19 * axis).normalized()

                g.normal_target(index, normal, 0.97)
                ring.append(index)

            rings.append(ring)

        start = g.loft(rings, "crest")

        vertices, triangles, longest = g.check_closed_component(
            start, c["max_edge"]
        )

        assert vertices == count * sides
        assert triangles == 2 * sides * (count - 1) + 2 * (sides - 2)

        CREST_REPORT.append((
            g.name,
            blade_index,
            distances[-1],
            longest,
        ))


def add_feet(g):
    n = 6

    for side in (-1.0, 1.0):
        rings = []

        for i, (cx, y, z, width, depth) in enumerate(S["foot"]):
            ring = []

            for j in range(n):
                a = TAU * j / n

                sn = math.sin(a)
                cs = math.cos(a)

                x = cx + width * sn
                yy = y
                zz = z + depth * cs

                if i == len(S["foot"]) - 1:
                    yy -= 1.12 * sn * sn
                    zz -= 0.17 * abs(sn)

                ring.append(g.vertex(
                    (side * x, yy, zz),
                    (yy, sn, cs),
                    (yy, zz, x),
                ))

            rings.append(ring)

        first = g.vertex(
            (side * 4.75, 67.5, -1.10),
            (67.5, 0.0, 0.0),
        )

        g.loft(
            rings,
            "foot",
            first=first,
        )


def sampled_skin(raw, station, degrees):
    a = max(
        0,
        min(len(raw) - 2, int(math.floor(station)))
    )

    b = a + 1
    t = clamp(station - a)

    def angular_sample(ring):
        n = len(ring)

        angular = degrees * n / 360.0

        j = math.floor(angular)
        k = j + 1

        return ring[j % n].lerp(
            ring[k % n],
            angular - j,
        )

    return angular_sample(raw[a]).lerp(
        angular_sample(raw[b]), t
    )


def skin_normal(raw, station, degrees):
    a = sampled_skin(raw, station, degrees - 8.5)
    b = sampled_skin(raw, station, degrees + 8.5)
    c = sampled_skin(raw, station - 0.45, degrees)
    d = sampled_skin(raw, station + 0.45, degrees)

    cross = (b - a).cross(d - c)

    angle = math.radians(degrees)

    reference = Vector((
        math.sin(angle),
        0.0,
        math.cos(angle),
    ))

    if cross.length_squared < 1.0e-10:
        return reference

    normal = cross.normalized()

    if normal.dot(reference) < 0.0:
        normal.negate()

    return normal


def add_folded_wings(g, raw):
    profile = S["fold_sections"]
    shape = S["fold_section"]

    centres = [
        sampled_skin(
            raw, station, 0.5 * (upper + lower)
        )
        for station, upper, lower, fullness in profile
    ]

    distances = [0.0]

    for a, b in zip(centres, centres[1:]):
        distances.append(
            distances[-1] + (b - a).length
        )

    total = distances[-1]

    for side in (-1.0, 1.0):
        rings = []

        for row, (station, upper, lower, fullness) in enumerate(profile):
            progression = distances[row] / total

            distal = smooth(9.5, 14.5, row)
            crossing = smooth(11.0, 15.0, row)

            ring = []

            for j, (v, elevation) in enumerate(shape):
                degrees = lerp(upper, lower, v)
                outward = j <= 6

                skin = sampled_skin(raw, station, degrees)
                normal = skin_normal(raw, station, degrees)

                lift = elevation * fullness

                if outward:
                    lift += (
                        0.20 * math.sin(math.pi * v)
                        * (1.0 - distal)
                    )

                    lift += (
                        0.12
                        * math.sin(
                            4.35 * math.pi * v
                            + 0.84 * progression
                        )
                        * smooth(0.18, 0.66, progression)
                        * (1.0 - distal)
                    )

                    distal_lift = (
                        0.31 + 0.89 * math.sin(math.pi * v)
                    ) * (0.71 + 0.44 * fullness)

                    lift = lerp(lift, distal_lift, distal)

                    if j == 0:
                        lift = lerp(-0.78, -0.31, distal)

                    if j == 6:
                        lift = lerp(
                            0.75 * fullness, 0.16, distal
                        )

                else:
                    lift = min(
                        lift - 0.40,
                        -0.87 - 0.28 * distal,
                    )

                point = skin + normal * lift

                lip = smooth(0.80, 1.0, v)

                point.z -= (
                    S["fold_lip_drop"]
                    * lip
                    * fullness
                    * (1.0 - 0.79 * distal)
                )

                if side > 0.0 and outward:
                    crossing_lift = (
                        S["fold_crossing_height"]
                        * crossing
                        * (0.63 + 0.37 * math.sin(math.pi * v))
                    )

                    if j == 0:
                        crossing_lift *= 0.36

                    if j == 6:
                        crossing_lift *= 0.55

                    point.z += crossing_lift

                point.x *= side

                phase = S["fold_quills"] * v
                phase += 0.37 * progression
                phase += 0.48 * progression * progression

                phase += 0.10 * math.sin(
                    3.36 * progression + 2.35 * v
                )

                phase += 0.045 * side

                longitudinal = (
                    distances[row]
                    / S["feathers"]["covert_length"]
                )

                longitudinal += 1.12 * v
                longitudinal += 0.29 * math.sin(3.65 * v)

                transverse = 5.42 * v + 0.51 * progression

                transverse += 0.17 * math.sin(
                    3.27 * progression + v
                )

                transverse += 0.32 * side

                dorsal = 1.0 if outward else -1.0

                index = g.vertex(
                    point,
                    (longitudinal, transverse, dorsal),
                    (point.y, point.z, abs(point.x)),
                    (phase, progression, v),
                    (fullness, distal, side),
                    (station, degrees, float(outward)),
                    (
                        distances[row],
                        v * (lower - upper),
                        progression,
                    ),
                )

                ring.append(index)

                if outward:
                    target = Vector((
                        side * normal.x,
                        normal.y,
                        normal.z,
                    ))

                    blend = (
                        0.65
                        * (1.0 - smooth(0.03, 0.46, v))
                        * (1.0 - 0.63 * distal)
                    )

                    if blend > 0.0:
                        g.normal_target(index, target, blend)

            rings.append(ring)

        station, degrees, depth = S["fold_root"]

        root = sampled_skin(raw, station, degrees)
        root += skin_normal(raw, station, degrees) * depth
        root.x *= side

        first = g.vertex(
            root,
            (0.0, 2.6, 0.0),
            (root.y, root.z, abs(root.x)),
            (3.4, 0.0, 0.5),
            (0.0, 0.0, side),
        )

        tx, ty, tz = S["fold_tip"]

        if side > 0.0:
            tz += S["fold_crossing_height"] * 0.76
        else:
            tz -= 0.12

        tip = Vector((side * tx, ty, tz))

        last = g.vertex(
            tip,
            (
                total / S["feathers"]["covert_length"] + 1.15,
                3.2,
                0.0,
            ),
            (ty, tz, abs(tx)),
            (4.04, 1.0, 0.5),
            (0.0, 1.0, side),
        )

        g.loft(
            rings,
            "fold",
            first=first,
            last=last,
        )


def body():
    g = Geometry(S["name"])

    raw = add_trunk(g, False)

    add_crest(g, raw, False)
    add_feet(g)

    return g.finish()


def wing(side):
    sx, sy, sz = S["shoulder"]

    name = (
        "Move_LeftWing"
        if side > 0 else "Move_RightWing"
    )

    g = Geometry(name, (side * sx, sy, sz))

    rings = []

    for i, (lx, ly, tx, ty, phase) in enumerate(S["wing_outline"]):
        depth = lookup(S["wing_heights"], lx, 1)
        camber = lookup(S["wing_heights"], lx, 2)

        chord = math.hypot(tx - lx, ty - ly)

        ring = []

        for j, (t, coefficient) in enumerate(S["wing_section"]):
            x = lerp(lx, tx, t)
            y = lerp(ly, ty, t)

            outer = smooth(110.0, 215.0, x)
            tip_fade = 1.0 - smooth(190.0, 221.0, x)

            thickness = depth * coefficient

            leading_blend = (
                (1.0 - smooth(0.0, 0.35, t))
                * (1.0 - smooth(24.0, 46.0, lx))
            )

            thickness *= 1.0 - 0.39 * leading_blend

            if t >= 0.94:
                target = S["wing_trailing_half_depth"]

                target *= 0.55 + 0.45 * tip_fade
                target *= 0.70 + 0.30 * smooth(15.0, 32.0, lx)

                thickness = math.copysign(
                    target, coefficient
                )

            bow = 4.0 * t * (1.0 - t) * camber

            z = S["wing_level"] + bow + thickness

            z -= S["wing_outer_drop"] * outer
            z -= 0.50 * t * smooth(33.0, 88.0, lx)

            z += 0.32 * math.sin(
                (x - 27.0) * 0.032
            )

            z += (
                0.23
                * math.cos(TAU * phase)
                * t ** 3
                * tip_fade
            )

            if i < 5:
                z += (
                    (1.0 - smooth(15.0, 35.0, lx))
                    * 0.71 * (0.5 - t)
                )

            dorsal = (
                0.0 if j == 0
                else (1.0 if j <= 5 else -1.0)
            )

            sweep = smooth(85.0, 177.0, x)

            covert_u = t * lerp(51.0, 43.0, sweep)

            covert_u += 2.64 * math.sin(
                0.051 * x + 0.91 * t
            )

            covert_u += (
                0.84 * side * math.sin(0.092 * x)
            )

            covert_v = lerp(lx, x, 0.63)
            covert_v -= 0.14 * t * chord

            covert_v += 1.71 * math.sin(
                0.048 * lx + t
            )

            covert_v += 2.85 * side

            feather_phase = phase

            feather_phase += (
                0.105 * (1.0 - t)
                * math.sin(phase * 1.73)
            )

            feather_phase += (
                0.045 * side * (1.0 - t)
            )

            root_blend = 1.0 - smooth(
                S["wing_root_blend"][0],
                S["wing_root_blend"][1],
                x,
            )

            index = g.vertex(
                (side * x, y, z),
                (covert_u, covert_v, dorsal),
                (x, y, z),
                (feather_phase, t, chord),
                (sweep, tip_fade, float(side)),
                (root_blend, y, z),
                (lx, tx, t * chord),
            )

            ring.append(index)

            if root_blend > 0.0 and i >= 2:
                target = Vector((
                    side * 0.82,
                    (y + 19.0) / 35.0,
                    (z + 1.5) / 35.0,
                )).normalized()

                weight = (
                    0.71 * root_blend
                    * (1.0 - 0.39 * smooth(0.64, 1.0, t))
                )

                if j == 0:
                    weight *= 0.78

                g.normal_target(index, target, weight)

        rings.append(ring)

    x, y, z = S["wing_root_pole"]

    first = g.vertex(
        (side * x, y, z),
        (25.0, x, 0.0),
        (x, y, z),
        (-3.0, 0.5, 0.0),
        (0.0, 1.0, float(side)),
        (1.0, y, z),
    )

    x, y, z = S["wing_tip_pole"]

    last = g.vertex(
        (side * x, y, z),
        (17.0, x, 0.0),
        (x, y, z),
        (13.49, 0.43, 1.0),
        (1.0, 0.0, float(side)),
    )

    g.loft(
        rings,
        "wing",
        first=first,
        last=last,
    )

    return g.finish()


def sitting():
    g = Geometry("Move_Sitting")

    raw = add_trunk(g, True)

    add_crest(g, raw, True)
    add_folded_wings(g, raw)

    for point in g.points:
        point.z -= S["sitting_sink"]

    obj = g.finish()

    obj.location = Vector(S["sitting_origin"]) * MM
    obj["place"] = (0.0, 0.0, 0.0)

    return obj


class Field:
    def __init__(self, graph, socket):
        self.graph = graph
        self.socket = socket

    def __add__(self, other):
        return self.graph.math('ADD', self, other)

    def __radd__(self, other):
        return self.graph.math('ADD', other, self)

    def __sub__(self, other):
        return self.graph.math('SUBTRACT', self, other)

    def __rsub__(self, other):
        return self.graph.math('SUBTRACT', other, self)

    def __mul__(self, other):
        return self.graph.math('MULTIPLY', self, other)

    def __rmul__(self, other):
        return self.graph.math('MULTIPLY', other, self)

    def __truediv__(self, other):
        return self.graph.math('DIVIDE', self, other)

    def __rtruediv__(self, other):
        return self.graph.math('DIVIDE', other, self)

    def __neg__(self):
        return self.graph.math('MULTIPLY', self, -1.0)

    def __abs__(self):
        return self.graph.math('ABSOLUTE', self)

    def sq(self):
        return self * self


class Shader:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(
            S["name"] + "_" + name
        )

        self.mat.use_nodes = True

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links

        self.nodes.clear()

        self.counts = {}
        self.depths = {}
        self.cache = {}

    def unwrap(self, value):
        return value.socket if isinstance(value, Field) else value

    def node(self, kind, label="", depth=0):
        node = self.nodes.new(kind)

        if label:
            node.label = label

        row = self.counts.get(depth, 0)
        self.counts[depth] = row + 1

        node.location = (
            depth * 194.0,
            -row * 158.0,
        )

        self.depths[node.as_pointer()] = depth

        return node

    def depth(self, *values):
        result = 0

        for value in values:
            value = self.unwrap(value)

            if hasattr(value, "node"):
                result = max(
                    result,
                    1 + self.depths.get(
                        value.node.as_pointer(), 0
                    ),
                )

        return result

    def put(self, socket, value):
        value = self.unwrap(value)

        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def separate(self, vector):
        node = self.node(
            "ShaderNodeSeparateXYZ",
            depth=self.depth(vector),
        )

        self.put(node.inputs[0], vector)

        return tuple(
            Field(self, node.outputs[i])
            for i in range(3)
        )

    def attr(self, name):
        if name in self.cache:
            return self.cache[name]

        source = self.node("ShaderNodeAttribute", name)
        source.attribute_type = 'GEOMETRY'
        source.attribute_name = name

        result = self.separate(source.outputs["Vector"])
        self.cache[name] = result

        return result

    def math(self, operation, a, b=None, c=None):
        node = self.node(
            "ShaderNodeMath",
            depth=self.depth(a, b, c),
        )

        node.operation = operation

        self.put(node.inputs[0], a)

        if b is not None:
            self.put(node.inputs[1], b)

        if c is not None:
            self.put(node.inputs[2], c)

        return Field(self, node.outputs[0])

    def floor(self, a):
        return self.math('FLOOR', a)

    def fract(self, a):
        return self.math('FRACT', a)

    def sin(self, a):
        return self.math('SINE', a)

    def cos(self, a):
        return self.math('COSINE', a)

    def sqrt(self, a):
        return self.math(
            'SQRT', self.maximum(a, 0.0)
        )

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def saturate(self, a):
        return self.maximum(
            0.0,
            self.minimum(1.0, a),
        )

    def mix(self, a, b, factor):
        return self.math(
            'MULTIPLY_ADD',
            factor,
            b - a,
            a,
        )

    def ramp(self, x, a, b):
        if a > b:
            return 1.0 - self.ramp(x, b, a)

        node = self.node(
            "ShaderNodeMapRange",
            depth=self.depth(x),
        )

        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True

        self.put(node.inputs[0], x)

        node.inputs[1].default_value = a
        node.inputs[2].default_value = b
        node.inputs[3].default_value = 0.0
        node.inputs[4].default_value = 1.0

        return Field(self, node.outputs[0])

    def window(self, x, a, b, c, d):
        return (
            self.ramp(x, a, b)
            * self.ramp(x, d, c)
        )

    def vector(self, x, y, z=0.0):
        node = self.node(
            "ShaderNodeCombineXYZ",
            depth=self.depth(x, y, z),
        )

        self.put(node.inputs[0], x)
        self.put(node.inputs[1], y)
        self.put(node.inputs[2], z)

        return node.outputs[0]

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.50):
        vector = self.vector(x, y, z)

        node = self.node(
            "ShaderNodeTexNoise",
            depth=self.depth(vector),
        )

        node.noise_dimensions = '3D'

        self.put(node.inputs["Vector"], vector)

        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness

        if node.inputs.get("Distortion") is not None:
            node.inputs["Distortion"].default_value = 0.0

        return Field(self, node.outputs["Fac"])

    def cell(self, x, y, seed):
        vector = self.vector(x, y, float(seed))

        node = self.node(
            "ShaderNodeTexWhiteNoise",
            depth=self.depth(vector),
        )

        node.noise_dimensions = '3D'

        self.put(node.inputs["Vector"], vector)

        return Field(self, node.outputs["Value"])

    def random_triplet(self, x, y, seed):
        vector = self.vector(x, y, float(seed))

        node = self.node(
            "ShaderNodeTexWhiteNoise",
            depth=self.depth(vector),
        )

        node.noise_dimensions = '3D'

        self.put(node.inputs["Vector"], vector)

        return self.separate(node.outputs["Color"])

    def colour(self, a, b, factor):
        node = self.node(
            "ShaderNodeMixRGB",
            depth=self.depth(a, b, factor),
        )

        node.blend_type = 'MIX'

        self.put(node.inputs[0], factor)
        self.put(node.inputs[1], a)
        self.put(node.inputs[2], b)

        return node.outputs[0]

    def tint(self, base, value):
        node = self.node(
            "ShaderNodeMixRGB",
            depth=self.depth(base, value),
        )

        node.blend_type = 'MULTIPLY'
        node.inputs[0].default_value = 1.0

        self.put(node.inputs[1], base)

        if isinstance(value, Field) or hasattr(value, "node"):
            self.put(node.inputs[2], value)
        else:
            node.inputs[2].default_value = (
                value, value, value, 1.0
            )

        return node.outputs[0]

    def bump(self, height, distance, strength, normal=None):
        node = self.node(
            "ShaderNodeBump",
            "Feather relief",
            self.depth(height, normal),
        )

        node.inputs["Strength"].default_value = strength
        node.inputs["Distance"].default_value = distance

        self.put(node.inputs["Height"], height)

        if normal is not None:
            self.put(node.inputs["Normal"], normal)

        return node.outputs["Normal"]

    def finish(self, base, roughness, height=None,
               distance=0.0, strength=0.0, normal=None):
        if height is not None:
            normal = self.bump(
                height, distance, strength, normal
            )

        depth = self.depth(base, roughness, normal)

        shader = self.node(
            "ShaderNodeBsdfPrincipled",
            "Surface",
            depth,
        )

        self.put(shader.inputs["Base Color"], base)
        self.put(shader.inputs["Roughness"], roughness)

        shader.inputs["Metallic"].default_value = 0.0

        if normal is not None:
            self.put(shader.inputs["Normal"], normal)

        output = self.node(
            "ShaderNodeOutputMaterial",
            depth=depth + 1,
        )

        self.links.new(
            shader.outputs["BSDF"],
            output.inputs["Surface"],
        )

        return self.mat


def silky_down(h, u, v, seed):
    bend = h.noise(
        u * 0.35,
        v * 0.41,
        seed + 0.37,
        1.73,
        0.46,
    )

    flow = (
        v * 3.75
        + (bend - 0.5) * 1.24
        + u * 0.11
    )

    soft = h.noise(
        u * 0.81,
        flow,
        seed + 2.82,
        1.55,
        0.43,
    )

    fine = h.noise(
        u * 1.28,
        flow * 1.35 + bend * 0.35,
        seed + 5.26,
        1.22,
        0.42,
    )

    return h.mix(soft, fine, 0.34)


def overlapping_feathers(h, u, v, seed):
    flow = h.noise(
        u * 0.235,
        v * 0.318,
        seed + 0.43,
        1.96,
        0.48,
    )

    drift = h.noise(
        u * 0.219,
        v * 0.251,
        seed + 3.16,
        1.87,
        0.46,
    )

    breakup = h.noise(
        u * 0.74,
        v * 0.97,
        seed + 6.83,
        1.62,
        0.46,
    )

    uu = (
        u
        + (flow - 0.5) * 1.86
        + (breakup - 0.5) * 0.17
    )

    vv = (
        v
        + (drift - 0.5) * 1.45
        + 0.064 * u
    )

    row = h.floor(uu)
    along = h.fract(uu)

    pigment = 1.0
    raised = 0.0
    shadow = 0.0
    worn = 0.0
    convex = 0.0

    for offset in (1, 0):
        row_id = row + float(offset)
        t = along - float(offset)

        row_shift = h.cell(row_id, 0.0, seed + 31)

        across = (
            vv + 0.463 * row_id
            + 0.67 * row_shift
        )

        column = h.floor(across)
        local = h.fract(across)

        for neighbour in (0, 1):
            cell_id = column + float(neighbour)
            q = local - float(neighbour)

            length, breadth, shift = h.random_triplet(
                row_id, cell_id, seed + 11
            )

            tone, exposure, cant = h.random_triplet(
                row_id, cell_id, seed + 19
            )

            lateral = (
                q
                - (shift - 0.5) * 0.145
                - (cant - 0.5) * 0.19 * (t + 0.18)
            )

            width = 0.555 + 0.195 * breadth
            d = lateral / width
            ad = abs(d)

            tip_curve = h.sqrt(
                1.0 - h.minimum(1.0, d.sq())
            )

            end = (
                -0.144
                + (length - 0.5) * 0.245
                + (0.305 + 0.122 * breadth) * tip_curve
                + (breakup - 0.5) * 0.075
            )

            distance = t - end

            side_fade = h.ramp(ad, 1.00, 0.67)
            root_fade = h.ramp(t, -0.96, -0.43)

            visible = (
                side_fade * root_fade
                * h.ramp(distance, 0.110, -0.092)
            )

            identity = 0.880 + 0.240 * tone

            exposure = (
                0.30 + 0.70 * h.ramp(exposure, 0.06, 0.91)
            )

            exposure *= (
                0.54 + 0.46 * h.ramp(breakup, 0.19, 0.72)
            )

            exposure *= side_fade * root_fade

            rim = h.window(
                distance,
                -0.255, -0.129, -0.041, 0.084,
            ) * exposure

            cast = h.window(
                distance,
                -0.023, 0.075, 0.121, 0.275,
            ) * exposure

            roll = h.window(
                distance,
                -0.42, -0.19, -0.072, 0.098,
            ) * exposure

            pigment = h.mix(
                pigment, identity, visible * 0.77
            )

            shadow = h.maximum(
                shadow * (1.0 - 0.84 * visible),
                cast,
            )

            worn = h.maximum(
                worn * (1.0 - 0.81 * visible),
                rim,
            )

            raised = h.maximum(
                raised * (1.0 - 0.82 * visible),
                roll,
            )

            convex = h.mix(
                convex,
                tip_curve * side_fade,
                visible * 0.76,
            )

    silk = silky_down(h, u, v, seed + 47.3)

    pigment *= 1.0 - 0.162 * shadow
    pigment *= 1.0 + 0.046 * worn
    pigment *= 0.933 + 0.134 * silk

    height = (
        0.47
        + 0.093 * convex
        + 0.235 * raised
        - 0.176 * shadow
        + 0.062 * (silk - 0.5)
    )

    return pigment, worn, shadow, height, silk


def flight_feathers(h, phase, along, seed):
    bend = h.sin(along * 3.65 + 0.41) * 0.035

    p = phase + bend

    index = h.floor(p + 0.5)
    local = h.fract(p + 0.5) - 0.5

    variation, cant, wear = h.random_triplet(
        index, 1.0, seed
    )

    local += (
        (cant - 0.5)
        * 0.046
        * h.ramp(abs(local), 0.49, 0.27)
    )

    d = abs(local)

    shaft = h.ramp(d, 0.118, 0.026)
    shaft *= h.ramp(along, 1.06, 0.77)

    edge = h.ramp(d, 0.34, 0.49)
    edge *= 0.47 + 0.53 * wear

    overlap = h.window(
        local,
        0.221, 0.379, 0.432, 0.523,
    )

    exposed = h.ramp(local, -0.30, -0.50)
    interior = h.ramp(d, 0.50, 0.33)

    tone = h.mix(
        0.97,
        0.885 + 0.230 * variation,
        interior,
    )

    tone *= 1.0 - 0.185 * overlap
    tone *= 1.0 + 0.074 * exposed

    barb = h.noise(
        p * 4.31 + along * 1.42,
        along * 4.20 + d * 1.86,
        seed + 0.52,
        1.43,
        0.44,
    )

    silk = h.noise(
        p * 3.19,
        along * 1.73,
        seed + 4.12,
        1.35,
        0.42,
    )

    tone *= 0.941 + 0.118 * barb
    tone *= 0.949 + 0.102 * silk

    height = (
        0.50
        + 0.058 * h.cos(TAU * p)
        + 0.106 * shaft
        - 0.159 * overlap
        + 0.076 * (barb - 0.5)
    )

    return tone, shaft, edge, height


def tract_boundary(h, phase, progression, centre, width, seed):
    drift = h.noise(
        phase * 0.36,
        progression * 2.15,
        seed + 0.1,
        1.77,
        0.46,
    )

    q = phase + (drift - 0.5) * 0.62

    index = h.floor(q + 0.5)
    local = h.fract(q + 0.5) - 0.5

    length, wear, skew = h.random_triplet(
        index, 0.0, seed + 2
    )

    fade = h.ramp(abs(local), 0.24, 0.50)

    local += (
        (skew - 0.5) * 0.115 * (1.0 - fade)
    )

    cap = h.sqrt(1.0 - 3.91 * local.sq())
    cap = h.mix(cap, 0.23, fade)

    variation = (
        (length - 0.5)
        * 0.065
        * (1.0 - fade)
    )

    boundary = (
        centre
        + (cap - 0.5) * width
        + variation
        + (drift - 0.5) * 0.079
    )

    d = progression - boundary

    reveal = h.ramp(d, -0.045, 0.055)

    exposure = 0.34 + 0.66 * wear
    exposure *= 1.0 - 0.52 * fade

    shadow = h.window(
        d, -0.018, 0.023, 0.046, 0.106
    )

    worn = h.window(
        d, -0.094, -0.043, -0.015, 0.028
    )

    return (
        reveal,
        shadow * exposure,
        worn * exposure,
    )


def postocular_plumes(h, base):
    u, v, facial = h.attr("facial")

    eye_radius = h.sqrt(u.sq() + v.sq())

    socket = h.ramp(eye_radius, 4.65, 2.72)
    socket *= facial

    base = h.tint(base, 1.0 - 0.15 * socket)

    p = S["postocular"]

    t = (u - p["start"]) / p["length"]
    tc = h.saturate(t)

    centre = (
        p["arch"] * h.sin(math.pi * tc)
        - p["drop"] * (0.32 * tc + 0.68 * tc.sq())
    )

    flow = h.noise(
        u * 0.117,
        (v - centre) * 0.52,
        38.27,
        1.43,
        0.44,
    )

    centre += (flow - 0.5) * 0.29

    envelope = h.window(
        t, -0.012, 0.037, 0.70, 1.012
    )

    width = (
        p["width"]
        * (0.64 + 0.43 * h.sin(math.pi * tc))
        * (1.0 - 0.76 * h.ramp(tc, 0.58, 1.0))
    )

    feather = (
        h.ramp(
            abs(v - centre) - width,
            0.41,
            -0.17,
        )
        * 0.26
        * envelope
    )

    for i, settings in enumerate(p["fibres"]):
        root, length, spread, bow, opacity = settings

        fibre_centre = (
            centre
            + root
            + spread * tc
            + bow * h.sin(math.pi * tc)
        )

        breakage = h.noise(
            u * 0.38,
            (v - fibre_centre) * 0.83,
            52.7 + i * 3.9,
            1.47,
            0.42,
        )

        fibre_centre += (breakage - 0.5) * 0.19

        fibre_width = (
            0.285
            * (1.0 - 0.60 * h.ramp(tc, 0.42, length))
        )

        strand = h.ramp(
            abs(v - fibre_centre) - fibre_width,
            0.32,
            -0.13,
        )

        strand *= h.window(
            t, -0.017, 0.032, length - 0.20, length
        )

        strand *= (
            0.36 + 0.64 * h.ramp(breakage, 0.23, 0.68)
        )

        strand *= opacity

        feather = h.maximum(feather, strand)

    feather *= facial
    feather *= h.ramp(eye_radius, 2.40, 2.85)

    light = h.colour(
        colour("plume_shadow"),
        colour("white"),
        0.54 + 0.45 * flow,
    )

    return h.colour(base, light, feather), feather


def integrated_plate(h, base):
    t, vertical, exposed = h.attr("horn")

    tc = h.saturate(t)

    grain = h.noise(
        tc * 3.3,
        vertical * 0.61,
        31.27,
        1.42,
        0.43,
    )

    half_width = (
        1.16
        - 0.24 * tc
        - 0.49 * h.ramp(tc, 0.59, 1.0)
    )

    mask = h.ramp(
        abs(vertical) - half_width,
        0.26,
        -0.23,
    )

    mask *= h.ramp(t, 1.035, 0.78)
    mask *= exposed

    plate = h.colour(
        colour("plate"),
        colour("plate_light"),
        0.25 + 0.48 * h.ramp(vertical, -0.75, 0.80),
    )

    plate = h.tint(
        plate,
        0.957 + 0.086 * grain,
    )

    seam = h.ramp(
        abs(vertical + 0.075),
        0.41,
        0.105,
    )

    seam *= h.ramp(tc, 0.79, 0.14)

    plate = h.colour(
        plate,
        colour("gape"),
        seam * 0.76,
    )

    base = h.colour(base, plate, mask)

    return base, mask, grain


def body_material():
    h = Shader("ContourPlumage")
    f = S["feathers"]

    u, v, dorsal = h.attr("quill")
    ly, lz, lateral = h.attr("anatomy")

    gape, side_abs, margin = h.attr("layer")
    head, tail, side = h.attr("zones")
    travel, station, coverage = h.attr("pose")

    mantle_u, mantle_v, tail_phase = h.attr("tract")

    cloud = h.noise(
        u * 0.245,
        v * 0.305,
        23.8 + side * 0.36,
        2.01,
        0.47,
    )

    border = (
        dorsal
        + (cloud - 0.5) * 0.29
        + 0.038 * h.sin(0.63 * u + 0.61)
    )

    back = h.ramp(border, -0.40, 0.53)
    belly = h.ramp(border, -0.21, -0.96)

    under = h.colour(
        colour("breast"),
        colour("belly"),
        belly,
    )

    upper = h.colour(
        colour("mantle"),
        colour("back"),
        h.ramp(border, 0.12, 0.86),
    )

    base = h.colour(under, upper, back)

    head_colour = h.colour(
        colour("throat"),
        colour("cheek"),
        h.ramp(dorsal, -0.85, -0.10),
    )

    head_colour = h.colour(
        head_colour,
        colour("head"),
        h.ramp(dorsal, -0.21, 0.46),
    )

    base = h.colour(base, head_colour, head)

    scapular = h.window(
        border, -0.025, 0.22, 0.67, 0.97
    )

    scapular *= 1.0 - head
    scapular *= 1.0 - tail

    base = h.colour(
        base,
        colour("scapular"),
        scapular * 0.27,
    )

    feather_u = u + 0.31 * scapular

    feather_v = (
        v
        + 0.18 * side * scapular
        + 0.055 * h.sin(0.72 * u + side)
    )

    tone, rim, shade, height, silk = overlapping_feathers(
        h, feather_u, feather_v, 17
    )

    clarity = (
        0.77 + 0.23 * back
    ) * (1.0 - 0.34 * head)

    clarity *= 1.0 - 0.90 * tail

    base = h.tint(
        base,
        h.mix(1.0, tone, clarity),
    )

    base = h.tint(
        base,
        0.927 + 0.146 * cloud,
    )

    edge_colour = h.colour(
        colour("under_edge"),
        colour("edge"),
        back,
    )

    base = h.colour(
        base,
        edge_colour,
        rim * clarity * 0.179,
    )

    fine = silky_down(
        h, feather_u * 1.07, feather_v * 1.02, 73.1
    )

    base = h.tint(
        base,
        0.949 + 0.102 * fine,
    )

    relief = (
        0.75 + 0.25 * back
    ) * (1.0 - 0.51 * head)

    relief *= 1.0 - 0.93 * tail

    height = h.mix(0.5, height, relief)

    disturbed_margin = (
        margin + (cloud - 0.5) * 1.32
    )

    contact = h.window(
        disturbed_margin,
        -1.45, 0.42, 1.65, 5.22,
    )

    contact *= coverage

    base = h.tint(
        base,
        1.0 - 0.20 * contact,
    )

    tail_tone, shaft, edge, tail_height = flight_feathers(
        h, tail_phase, tail, 59
    )

    rectrices = h.tint(colour("tail"), tail_tone)

    rectrices = h.colour(
        rectrices,
        colour("shaft"),
        shaft * 0.151,
    )

    rectrices = h.colour(
        rectrices,
        colour("edge"),
        edge * 0.081,
    )

    base = h.colour(base, rectrices, tail)
    height = h.mix(height, tail_height, tail)

    base, plume = postocular_plumes(h, base)
    base, plate, horn_grain = integrated_plate(h, base)

    roughness = (
        0.728 + 0.098 * silk
        + 0.021 * (1.0 - back)
        - 0.031 * rim
    )

    roughness = h.mix(roughness, 0.759, plume)

    roughness = h.mix(
        roughness,
        0.408 + 0.073 * horn_grain,
        plate,
    )

    fine = h.mix(fine, 0.5, plate)

    height = h.mix(
        height,
        0.48 + 0.035 * horn_grain,
        plate,
    )

    normal = h.bump(
        fine,
        f["fine_bump"],
        0.25,
    )

    normal = h.bump(
        height,
        f["body_bump"],
        f["body_strength"],
        normal,
    )

    return h.finish(
        base,
        roughness,
        normal=normal,
    )


def folded_wing_material():
    h = Shader("FoldedPlumage")
    f = S["feathers"]

    u, v, dorsal = h.attr("quill")
    phase, progression, across = h.attr("layer")
    fullness, distal, side = h.attr("zones")

    outside = h.ramp(dorsal, -0.42, 0.42)

    tone, rim, shade, ch, silk = overlapping_feathers(
        h, u, v, 89
    )

    ft, shaft, edge, fh = flight_feathers(
        h, phase, progression, 41
    )

    scap_noise = h.noise(
        u * 0.45,
        v * 0.63,
        side * 0.27 + 21.4,
        1.75,
        0.46,
    )

    scap_progress = progression + across * 0.29

    scap_boundary = (
        0.425 + (scap_noise - 0.5) * 0.13
    )

    reveal, scap_shadow, scap_edge = tract_boundary(
        h,
        v * 1.06 + 0.43,
        scap_progress,
        scap_boundary,
        0.066,
        112,
    )

    scapular = 1.0 - reveal

    covert = h.colour(
        colour("covert"),
        colour("scapular"),
        scapular * 0.84,
    )

    covert = h.tint(covert, tone)

    covert = h.colour(
        covert,
        colour("edge"),
        rim * 0.188,
    )

    covert = h.tint(
        covert,
        1.0 - scap_shadow * 0.168,
    )

    covert = h.colour(
        covert,
        colour("edge"),
        scap_edge * 0.091,
    )

    long_boundary = (
        0.666
        - across * 0.296
        + (scap_noise - 0.5) * 0.089
    )

    long_mask, long_shadow, long_edge = tract_boundary(
        h,
        phase * 0.92 + 0.16,
        progression,
        long_boundary,
        0.063,
        134,
    )

    primary = h.ramp(progression, 0.55, 0.93)

    long_colour = h.colour(
        colour("flight"),
        colour("primary"),
        primary,
    )

    long_colour = h.tint(long_colour, ft)

    long_colour = h.colour(
        long_colour,
        colour("shaft"),
        shaft * 0.205,
    )

    long_colour = h.colour(
        long_colour,
        colour("edge"),
        edge * 0.101,
    )

    base = h.colour(
        covert, long_colour, long_mask
    )

    base = h.tint(
        base,
        1.0 - long_shadow * 0.206,
    )

    base = h.colour(
        base,
        colour("edge"),
        long_edge * 0.109,
    )

    height = h.mix(ch, fh, long_mask)

    height -= long_shadow * 0.153
    height += long_edge * 0.113
    height -= scap_shadow * 0.104
    height += scap_edge * 0.085

    lip = h.ramp(across, 0.87, 1.0)
    underside = 1.0 - outside

    base = h.tint(
        base,
        1.0 - underside * 0.172,
    )

    base = h.tint(
        base,
        1.0 + lip * outside * 0.035,
    )

    height = h.mix(0.5, height, outside)

    roughness = (
        0.716
        + 0.107 * silk
        + underside * 0.038
        - 0.018 * shaft * long_mask
    )

    return h.finish(
        base,
        roughness,
        height,
        f["wing_bump"],
        f["wing_strength"],
    )


def spread_wing_material():
    h = Shader("FlightPlumage")
    f = S["feathers"]

    u, v, dorsal = h.attr("quill")
    x, y, z = h.attr("anatomy")
    phase, along, chord = h.attr("layer")
    sweep, tip_fade, side = h.attr("zones")
    root, local_y, local_z = h.attr("pose")

    upper = h.ramp(dorsal, -0.42, 0.42)

    base = h.colour(
        colour("wing_under"),
        colour("wing"),
        upper,
    )

    cu = u / f["covert_length"]
    cv = v / f["covert_width"]

    tone, rim, shade, ch, silk = overlapping_feathers(
        h, cu, cv, 27
    )

    lesser_boundary = 0.268 - sweep * 0.081

    lesser_reveal, lesser_shadow, lesser_edge = tract_boundary(
        h,
        cv * 0.95 + 0.21,
        along,
        lesser_boundary,
        0.066,
        153,
    )

    lesser = 1.0 - lesser_reveal

    covert = h.colour(
        base,
        colour("covert"),
        lesser * upper * 0.45,
    )

    covert = h.tint(
        covert,
        h.mix(
            1.0,
            tone,
            h.mix(0.28, 1.0, upper),
        ),
    )

    covert = h.colour(
        covert,
        colour("edge"),
        rim * h.mix(0.025, 0.18, upper),
    )

    covert = h.tint(
        covert,
        1.0 - lesser_shadow * upper * 0.105,
    )

    covert = h.colour(
        covert,
        colour("edge"),
        lesser_edge * upper * 0.064,
    )

    ft, shaft, edge, fh = flight_feathers(
        h, phase, along, 73
    )

    primary = h.ramp(x, 101.0, 177.0)

    flight_base = h.colour(
        colour("flight"),
        colour("primary"),
        primary,
    )

    exposed = h.colour(
        colour("wing_under"),
        flight_base,
        upper,
    )

    exposed = h.tint(
        exposed,
        h.mix(
            1.0,
            ft,
            h.mix(0.36, 1.0, upper),
        ),
    )

    exposed = h.colour(
        exposed,
        colour("shaft"),
        shaft * h.mix(0.051, 0.187, upper),
    )

    exposed = h.colour(
        exposed,
        colour("edge"),
        edge * h.mix(0.022, 0.102, upper),
    )

    variation = h.noise(
        phase * 0.67,
        along * 1.52,
        side * 0.23 + 25.3,
        1.73,
        0.47,
    )

    boundary = (
        0.496
        - sweep * 0.157
        + (variation - 0.5) * 0.13
    )

    transition, overlap_shadow, worn_end = tract_boundary(
        h,
        phase * 1.085 + 0.35,
        along,
        boundary,
        0.084,
        177,
    )

    outer_tip = h.ramp(x, 142.0, 186.0)

    transition = h.maximum(transition, outer_tip)

    overlap_shadow *= 1.0 - outer_tip
    worn_end *= 1.0 - outer_tip

    base = h.colour(covert, exposed, transition)

    base = h.tint(
        base,
        1.0 - overlap_shadow
        * h.mix(0.28, 1.0, upper) * 0.178,
    )

    base = h.colour(
        base,
        colour("edge"),
        worn_end * upper * 0.085,
    )

    shoulder_colour = h.colour(
        colour("mantle"),
        colour("back"),
        h.ramp(local_z, 4.0, 29.0),
    )

    shoulder_colour = h.tint(
        shoulder_colour,
        0.903 + 0.194 * silk,
    )

    base = h.colour(
        base,
        shoulder_colour,
        root * 0.76,
    )

    height = h.mix(ch, fh, transition)

    height -= overlap_shadow * 0.153
    height += worn_end * 0.103
    height -= lesser_shadow * 0.071
    height += lesser_edge * 0.057

    height = h.mix(
        0.5,
        height,
        h.mix(0.36, 1.0, upper),
    )

    height = h.mix(height, 0.5, root * 0.16)

    roughness = (
        0.724
        + 0.103 * silk
        + (1.0 - upper) * 0.035
        - 0.018 * shaft * transition
    )

    return h.finish(
        base,
        roughness,
        height,
        f["wing_bump"],
        f["wing_strength"],
    )


def feather_material(kind):
    return {
        "body": body_material,
        "wing": spread_wing_material,
        "fold": folded_wing_material,
    }[kind]()


def bill_material():
    h = Shader("WornHorn")
    b = S["bill"]

    y, z, x = h.attr("anatomy")
    gap_attribute, lateral, reserved = h.attr("layer")

    d = y - b["gape_origin"]

    gape = (
        z
        - b["gape_z"]
        - b["gape_slope"] * d
        - b["gape_curve"] * d.sq()
    )

    grain = h.noise(
        y * 0.27,
        z * 0.34,
        x * 0.23,
        1.65,
        0.45,
    )

    horn_flow = (
        y + 0.19 * gape
        + 0.023 * gape.sq()
        + 0.065 * x
        + (grain - 0.5) * 0.42
    )

    growth = h.noise(
        horn_flow * 1.31,
        z * 0.17,
        x * 0.21,
        1.55,
        0.43,
    )

    striation = h.ramp(growth, 0.44, 0.76)

    upper = h.ramp(gape, -0.31, 0.49)

    base = h.colour(
        colour("bill_lower"),
        colour("bill"),
        upper,
    )

    crown = h.ramp(gape, 1.75, 8.20)

    base = h.colour(
        base,
        colour("bill_upper"),
        crown * 0.77,
    )

    basal = h.ramp(
        y + gape * 0.13,
        -110.3,
        -105.68,
    )

    base = h.colour(
        base,
        colour("bill_base"),
        basal * 0.37,
    )

    cheek_side = (
        h.ramp(y + gape * 0.29, -114.7, -109.8)
        * h.ramp(lateral, 0.41, 0.91)
        * h.ramp(gape, -0.35, 1.10)
    )

    base = h.colour(
        base,
        colour("bill_side"),
        cheek_side * 0.47,
    )

    base = h.tint(
        base,
        0.958 + 0.084 * grain,
    )

    base = h.tint(
        base,
        1.0 - 0.048 * striation,
    )

    horn_limit = (
        y
        + 0.105 * gape
        + (grain - 0.5) * 0.17
    )

    tip = h.ramp(
        horn_limit,
        b["tip_end"] + 0.82,
        b["tip_end"] - 1.22,
    )

    base = h.colour(
        base,
        colour("horn"),
        tip * 0.91,
    )

    seam = h.ramp(abs(gape), 0.53, 0.12)

    seam *= h.ramp(lateral, 0.27, 0.74)
    seam *= h.ramp(y, -120.0, -118.95)

    base = h.colour(
        base,
        colour("gape"),
        seam * 0.94,
    )

    basal_y = (
        b["base"]
        + 0.43 * lateral.sq()
        - 0.45 * h.ramp(z, 12.0, 17.45)
    )

    feather_limit = (
        y - basal_y
        + (grain - 0.5) * 0.22
    )

    fringe = h.ramp(feather_limit, -0.47, 0.18)
    fringe *= h.ramp(abs(gape), 1.05, 2.20)

    base = h.colour(
        base,
        colour("cheek"),
        fringe * 0.31,
    )

    roughness = (
        0.392
        + 0.078 * grain
        + 0.038 * striation
        + 0.028 * seam
    )

    height = (
        0.44
        + 0.17 * growth
        + 0.065 * grain
        - 0.085 * seam
    )

    return h.finish(
        base,
        roughness,
        height,
        0.000063,
        0.31,
    )


def eye_material():
    h = Shader("WetEye")
    e = S["eye"]

    u, v, facial = h.attr("facial")

    radius = h.sqrt(u.sq() + v.sq())

    pigment = h.noise(
        u * 0.87,
        v * 0.87,
        17.2,
        1.35,
        0.42,
    )

    iris = h.colour(
        colour("iris_outer"),
        colour("iris"),
        0.79 + 0.20 * pigment,
    )

    radial_falloff = h.ramp(
        radius,
        e["iris_radius"] - 0.47,
        e["iris_radius"] + 0.04,
    )

    iris = h.colour(
        iris,
        colour("iris_outer"),
        radial_falloff * 0.28,
    )

    lid_shadow = h.ramp(v, 1.37, 2.65)

    iris = h.tint(
        iris,
        1.0 - lid_shadow * 0.14,
    )

    pupil = h.ramp(
        radius,
        e["pupil_radius"] + 0.30,
        e["pupil_radius"] - 0.34,
    )

    base = h.colour(
        iris,
        colour("dark"),
        pupil,
    )

    edge = h.ramp(
        radius,
        e["iris_radius"] - 0.42,
        e["iris_radius"] + 0.30,
    )

    base = h.colour(
        base,
        colour("eye_rim"),
        edge,
    )

    lid = h.ramp(radius, 2.55, 2.91)

    base = h.colour(
        base,
        colour("head"),
        lid * 0.88,
    )

    roughness = h.mix(0.128, 0.095, pupil)
    roughness = h.mix(roughness, 0.712, lid)

    return h.finish(base, roughness)


def crest_material():
    h = Shader("CrestPlumage")

    distance, across, depth = h.attr("quill")
    blade, progression, radius = h.attr("anatomy")

    curvature = h.noise(
        distance * 0.079,
        across * 0.74,
        blade + 6.1,
        1.38,
        0.43,
    )

    fibre = h.noise(
        distance * 0.137,
        across * 2.46 + (curvature - 0.5) * 0.24,
        blade + 19.4,
        1.47,
        0.43,
    )

    rachis = h.ramp(abs(across), 0.33, 0.035)
    rachis *= h.ramp(progression, 1.02, 0.54)

    tone = (
        0.12
        + 0.22 * fibre
        + 0.075 * rachis
    )

    base = h.colour(
        colour("crest"),
        colour("crest_light"),
        tone,
    )

    base = h.tint(
        base,
        0.963 + 0.071 * progression,
    )

    height = (
        0.45
        + 0.16 * fibre
        + 0.073 * rachis
    )

    return h.finish(
        base,
        0.77 + 0.076 * fibre,
        height,
        S["feathers"]["crest_bump"],
        0.22,
    )


def foot_material():
    h = Shader("WebbedFeet")

    y, across, dorsal = h.attr("quill")

    skin = h.noise(
        y * 0.24,
        across * 2.4,
        27.0,
        1.76,
        0.46,
    )

    value = (
        0.47
        + dorsal * 0.17
        + (skin - 0.5) * 0.25
    )

    base = h.colour(
        colour("foot_shadow"),
        colour("foot"),
        value,
    )

    return h.finish(
        base,
        0.724,
        skin,
        0.000031,
        0.12,
    )


def make_materials():
    MATERIALS["body"] = feather_material("body")
    MATERIALS["wing"] = feather_material("wing")
    MATERIALS["fold"] = feather_material("fold")

    MATERIALS["bill"] = bill_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["crest"] = crest_material()
    MATERIALS["foot"] = foot_material()


def verify_geometry():
    assert len(OBJECTS) == 4
    assert len(CREST_REPORT) == 20

    for name, blade, length, longest in CREST_REPORT:
        assert longest <= S["crest"]["max_edge"] + 1.0e-6
        assert 0 <= blade < 10
        assert 20.0 <= length <= 38.0

    total = 0

    for obj in OBJECTS:
        mesh = obj.data

        mesh.calc_loop_triangles()
        total += len(mesh.loop_triangles)

        assert len(mesh.materials) > 0
        assert len(mesh.uv_layers) == 0
        assert len(obj.modifiers) == 0

        assert mesh.attributes["detail"].domain == 'FACE'
        assert mesh.attributes["detail"].data_type == 'FLOAT'

        for name in Geometry.ATTRIBUTES:
            assert mesh.attributes[name].domain == 'POINT'
            assert mesh.attributes[name].data_type == 'FLOAT_VECTOR'

        edges = {}
        used = set()
        adjacency = {}

        for polygon in mesh.polygons:
            indices = tuple(polygon.vertices)

            used.update(indices)

            assert len(set(indices)) == len(indices)

            for a, b in zip(
                indices,
                indices[1:] + indices[:1],
            ):
                key = (min(a, b), max(a, b))

                if key not in edges:
                    edges[key] = [0, 0]

                edges[key][0] += 1
                edges[key][1] += 1 if a < b else -1

                adjacency.setdefault(a, set()).add(b)
                adjacency.setdefault(b, set()).add(a)

        assert len(used) == len(mesh.vertices), obj.name

        assert all(
            count == 2 and winding == 0
            for count, winding in edges.values()
        ), obj.name

        components = 0
        remaining = set(used)

        while remaining:
            components += 1
            first = remaining.pop()
            stack = [first]

            while stack:
                current = stack.pop()

                for neighbour in adjacency[current]:
                    if neighbour in remaining:
                        remaining.remove(neighbour)
                        stack.append(neighbour)

        expected_components = {
            S["name"]: 13,
            "Move_LeftWing": 1,
            "Move_RightWing": 1,
            "Move_Sitting": 13,
        }

        assert components == expected_components[obj.name], (
            obj.name, components
        )

        assert all(
            math.isfinite(c)
            for vertex in mesh.vertices
            for c in vertex.co
        )

        for material in mesh.materials:
            shaders = [
                node
                for node in material.node_tree.nodes
                if node.type == 'BSDF_PRINCIPLED'
            ]

            assert len(shaders) == 1

            shader = shaders[0]

            assert shader.inputs["Metallic"].default_value == 0.0
            assert not shader.inputs["Metallic"].is_linked
            assert shader.inputs["Base Color"].is_linked

            outputs = [
                node
                for node in material.node_tree.nodes
                if node.type == 'OUTPUT_MATERIAL'
            ]

            assert len(outputs) == 1

            surface = outputs[0].inputs["Surface"]

            assert len(surface.links) == 1
            assert surface.links[0].from_node == shader

            assert not outputs[0].inputs["Displacement"].is_linked

        for value in mesh.attributes["detail"].data:
            assert any(
                abs(value.value - target) < 1.0e-5
                for target in (0.2, 0.45, 1.0)
            )

    assert total <= S["triangle_limit"], (
        "Triangle budget exceeded: %d" % total
    )

    flying, left, right, floating = OBJECTS

    assert flying.name == S["name"]
    assert left.name == "Move_LeftWing"
    assert right.name == "Move_RightWing"
    assert floating.name == "Move_Sitting"

    sx, sy, sz = S["shoulder"]

    assert flying.location.length < 1.0e-8

    assert (
        left.location - Vector((sx, sy, sz)) * MM
    ).length < 1.0e-7

    assert (
        right.location - Vector((-sx, sy, sz)) * MM
    ).length < 1.0e-7

    assert (
        floating.location
        - Vector(S["sitting_origin"]) * MM
    ).length < 1.0e-7

    assert tuple(floating["place"]) == (
        0.0, 0.0, 0.0
    )

    left_extent = (
        max(v.co.x for v in left.data.vertices)
        + left.location.x
    )

    right_extent = (
        min(v.co.x for v in right.data.vertices)
        + right.location.x
    )

    assert abs(
        (left_extent - right_extent) - S["span"] * MM
    ) < 1.0e-6

    forward = min(
        v.co.y for v in flying.data.vertices
    )

    aft = max(
        v.co.y for v in flying.data.vertices
    )

    assert abs(
        (aft - forward) - S["length"] * MM
    ) < 0.005, (aft - forward)

    lowest = min(
        v.co.z for v in floating.data.vertices
    )

    highest = max(
        v.co.z for v in floating.data.vertices
    )

    assert -0.0345 < lowest < -0.0320
    assert 0.097 < highest < 0.108, highest

    for part in (left, right, floating):
        assert part.parent == flying

    for part, side in ((left, 1.0), (right, -1.0)):
        inner = min(
            side * v.co.x
            for v in part.data.vertices
        )

        assert inner < -0.011

        pole = Vector(S["wing_root_pole"])
        pole.x *= side

        joint = Vector((side * sx, sy, sz))

        for degrees in (-45.0, 0.0, 45.0):
            rotation = Quaternion(
                (0.0, 1.0, 0.0),
                math.radians(degrees),
            )

            position = joint + rotation @ (pole - joint)

            assert abs(position.x) < 22.0
            assert abs(position.z) < 28.0


def build():
    make_materials()

    flying = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    for part in (left, right, floating):
        part.parent = flying
        part.rotation_mode = 'XYZ'

    verify_geometry()


build()
