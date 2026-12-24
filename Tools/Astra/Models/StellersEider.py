import bpy
import bmesh
import mathutils
import math
import random


# Anatomical dimensions are in millimetres. Palette entries are sRGB.
SPECIES = {
    "name": "StellersEider",
    "seed": 38147,
    "unit": 0.001,
    "length": 450.0,
    "span": 730.0,
    "shoulder": (47.0, -45.0, 24.0),
    "separation": 0.500,
    "triangle_limit": 6600,

    "head_offset": (39.0, 118.5),
    "bill_segments": 14,
    "head_segments": 20,
    "body_segments": 16,

    # Station, half-width, dorsal height, ventral height,
    # mandibular seam, lateral sweep and ventral sweep.
    "bill": [
        (-224.48, 5.65, 28.20, 24.05, 25.90, 0.65, 0.13),
        (-222.72, 7.40, 30.05, 22.82, 26.18, 0.98, 0.24),
        (-218.65, 8.08, 31.68, 22.48, 27.06, 1.08, 0.39),
        (-211.40, 8.23, 33.55, 22.38, 28.24, 1.32, 0.65),
        (-203.55, 8.65, 35.98, 21.72, 29.20, 2.06, 1.03),
        (-197.10, 9.62, 39.03, 20.05, 29.98, 3.46, 1.78),
    ],
    "forehead": [
        (-193.30, 11.95, 43.50, 17.45, 30.65, 4.27, 2.03),
        (-190.05, 15.18, 49.62, 14.15, 31.46, 4.03, 1.82),
        (-186.02, 18.95, 55.75, 10.89, 32.53, 3.15, 1.43),
        (-181.55, 22.06, 60.12, 8.52, 33.72, 1.92, 0.88),
        (-176.55, 24.18, 62.48, 7.12, 34.57, 0.76, 0.32),
    ],
    "bill_tip": (-225.0, 26.05),
    "bill_boundary": -195.25,
    "bill_droop": 1.42,
    "bill_overhang": 0.58,
    "nail_length": 5.8,
    "nostril": (-207.6, 5.83, 2.38, 0.55),

    # Station, half-width, dorsal and ventral heights.
    "body_profile": [
        (-171, 25.33, 63.55, 6.55),
        (-164, 26.02, 64.00, 6.02),
        (-157, 26.13, 63.76, 5.38),
        (-150, 25.76, 62.52, 4.66),
        (-143, 24.91, 60.01, 3.82),
        (-136, 23.56, 55.91, 2.30),
        (-133, 23.06, 54.18, 1.54),
        (-129, 22.68, 51.90, 0.25),
        (-122, 22.80, 48.13, -2.67),
        (-115, 24.04, 45.88, -6.61),
        (-108, 26.72, 44.78, -11.63),
        (-101, 30.49, 44.94, -17.88),
        (-94, 35.35, 46.17, -24.69),
        (-86, 41.80, 48.50, -32.80),
        (-78, 47.40, 51.35, -39.70),
        (-68, 53.00, 54.65, -46.45),
        (-55, 57.90, 57.05, -52.15),
        (-40, 60.70, 58.75, -56.25),
        (-22, 61.85, 59.50, -58.30),
        (-2, 62.00, 58.95, -58.50),
        (19, 60.30, 56.50, -56.85),
        (39, 57.60, 53.00, -53.00),
        (58, 54.00, 48.50, -47.70),
        (75, 49.50, 42.50, -40.75),
        (91, 44.40, 35.80, -33.60),
        (105, 39.50, 29.00, -26.55),
        (118, 35.00, 23.00, -19.00),
        (130, 31.65, 17.45, -12.00),
        (141, 29.00, 13.00, -6.00),
    ],

    # Station, dorsal Y/Z, ventral Y/Z, half-width.
    "sitting_profile": [
        (-150, -111.0, 181.02, -111.8, 122.12, 25.94),
        (-143, -103.7, 178.51, -108.4, 116.68, 25.96),
        (-136, -95.7, 174.41, -108.3, 109.81, 26.13),
        (-133, -92.04, 172.04, -109.07, 106.76, 26.32),
        (-129, -87.0, 168.30, -111.0, 102.55, 26.75),
        (-122, -78.3, 160.47, -116.3, 94.88, 28.10),
        (-115, -70.4, 151.55, -122.2, 86.58, 30.32),
        (-108, -63.7, 142.02, -127.8, 77.76, 33.25),
        (-101, -57.6, 132.26, -132.6, 68.12, 36.84),
        (-94, -51.8, 122.77, -136.2, 57.65, 41.05),
        (-86, -46.0, 113.80, -138.2, 46.00, 45.85),
        (-78, -40.5, 106.80, -138.7, 34.75, 50.10),
        (-68, -34.0, 100.90, -136.8, 21.65, 54.75),
        (-55, -26.0, 96.00, -131.0, 6.50, 58.90),
        (-40, -16.5, 92.85, -118.5, -11.60, 61.85),
        (-22, -5.5, 90.60, -99.0, -28.60, 63.25),
        (-2, 7.0, 88.65, -73.0, -41.00, 63.60),
        (19, 21.0, 86.45, -43.0, -48.35, 62.85),
        (39, 37.5, 83.45, -13.5, -50.00, 61.20),
        (58, 55.5, 79.40, 16.0, -46.00, 58.70),
        (75, 72.5, 74.85, 43.0, -36.50, 54.70),
        (91, 89.0, 69.95, 68.0, -22.40, 49.50),
        (105, 103.0, 65.60, 90.0, -6.40, 43.90),
        (118, 117.0, 62.45, 111.0, 10.70, 38.05),
        (130, 130.0, 60.90, 129.0, 27.80, 33.10),
        (141, 141.0, 60.30, 141.0, 42.00, 29.00),
    ],

    "tuft": (-137.1, 6.70, 0.302, 4.30, 4.20),
    "eye": (-169.65, 40.15, 2.91),
    "eye_segments": 10,
    "eye_rings": [(1.075, -0.20), (0.745, 0.305)],
    "eye_dome": 0.515,
    "eye_back": 1.72,

    "tail": [
        (156.0, 30.15, 4.20, 56.20, 5.10, 9),
        (185.0, 28.20, 3.30, 67.80, 2.80, 13),
        (225.0, 21.65, 3.80, 82.00, 0.85, 25),
    ],
    "tail_count": 12,
    "tail_sweep": 19.8,
    "tail_tip_offsets": (
        0.35, 0.12, 0.27, 0.10, 0.20, 0.00,
        0.09, 0.18, 0.08, 0.24, 0.18, 0.34,
    ),
    "tail_clefts": (
        1.02, 1.42, 1.30, 1.50, 1.28, 1.38, 1.46,
        1.31, 1.42, 1.34, 1.37, 1.26, 1.05,
    ),

    "feet": [
        (105.5, 17.0, -18.5, 4.1, 4.3),
        (128.0, 17.0, -12.7, 5.9, 4.0),
        (149.5, 14.3, -3.6, 5.8, 2.9),
    ],
    "foot_segments": 6,
    "foot_front": (16.0, 99.0, -14.0),
    "foot_end": (12.2, 162.0, -0.1),

    # Leading X/Y, trailing X/Y, thickness.
    "wing_arm": [
        (47.0, -79.5, 51.0, 14.0, 20.0),
        (60.0, -88.0, 71.0, 12.0, 18.8),
        (74.0, -94.0, 92.0, 8.0, 17.7),
        (90.0, -98.0, 113.0, 2.0, 16.5),
        (106.0, -101.0, 134.0, -4.5, 15.5),
        (123.0, -104.0, 155.0, -10.5, 14.8),
        (141.0, -106.5, 176.0, -14.5, 14.0),
        (161.0, -108.0, 198.0, -13.5, 13.5),
        (181.0, -107.0, 219.0, -9.0, 13.0),
    ],
    "wing_arm_scallop": (1.1, 1.55, 1.25, 1.8, 1.35, 1.65, 1.9, 1.45),
    "wing_root": [
        (22.0, -52.0, 22.0, -34.0, 7.5, -1.50),
        (27.0, -60.0, 28.0, -18.0, 13.8, -1.00),
        (35.0, -69.0, 38.0, 1.0, 18.0, -0.50),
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
        [(229.5, -5.0), (237.8, -3.9), (239.3, -5.5), (238.0, -10.2)],
        [(250.5, -3.7), (259.6, -1.8), (261.1, -3.5), (259.6, -9.4)],
        [(272.8, -1.7), (282.4, -0.6), (284.0, -2.6), (282.5, -8.9)],
        [(296.8, -0.7), (308.3, -0.8), (310.0, -3.0), (308.2, -10.1)],
        [(323.5, -3.5), (336.2, -4.9), (337.7, -7.1), (336.2, -15.4)],
        [(350.0, -11.2), (361.0, -15.8), (364.0, -18.9), (365.0, -22.0)],
    ],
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

    "folded_body": [
        (-66.0, 0.53, 1.025, 0.30),
        (-52.0, 0.36, 1.255, 2.10),
        (-36.0, 0.25, 1.450, 3.55),
        (-16.0, 0.19, 1.585, 4.45),
        (6.0, 0.16, 1.680, 4.95),
        (29.0, 0.15, 1.705, 5.10),
        (52.0, 0.14, 1.650, 4.80),
        (74.0, 0.13, 1.565, 4.35),
        (94.0, 0.12, 1.430, 3.95),
        (111.0, 0.11, 1.305, 3.50),
        (126.0, 0.10, 1.175, 3.05),
    ],
    "folded_tail": [
        (141.0, 2.6, 60.60, 29.0, 53.95, 2.65, 2.50),
        (158.0, 0.2, 64.55, 25.2, 61.80, 1.55, 1.95),
        (182.0, -3.3, 73.70, 15.4, 72.90, 0.85, 1.35),
        (204.0, -6.0, 83.30, 0.4, 82.80, 0.25, 0.72),
    ],
    "fold_top": (0.0, 0.145, 0.315, 0.495, 0.690, 0.875, 0.992),
    "fold_bottom": (1.0, 0.720, 0.405, 0.125),
    "fold_crossing": 1.08,
    "fold_inner_depth": 3.65,
    "fold_lip_depth": 0.92,

    # Root, tip, transverse coordinates, droop, half-width,
    # convexity and longitudinal sections.
    "flight_plumes": [
        (-83.0, 123.0, 0.285, 0.405, 0.085, 0.151, 2.25, 7),
        (-79.0, 111.0, 0.490, 0.650, 0.120, 0.154, 2.38, 7),
        (-75.0, 96.0, 0.700, 0.895, 0.155, 0.155, 2.40, 7),
        (-69.0, 80.0, 0.910, 1.128, 0.172, 0.151, 2.28, 7),
        (-61.0, 63.0, 1.113, 1.345, 0.150, 0.143, 2.12, 6),
    ],
    "sitting_plumes": [
        (-58.0, 124.0, 0.112, 0.277, 0.047, 0.109, 2.26, 7),
        (-54.0, 111.0, 0.272, 0.462, 0.068, 0.112, 2.40, 7),
        (-49.0, 96.0, 0.435, 0.643, 0.096, 0.111, 2.42, 7),
        (-44.0, 80.0, 0.598, 0.795, 0.103, 0.108, 2.31, 7),
        (-38.0, 63.0, 0.754, 0.923, 0.083, 0.101, 2.14, 6),
    ],
    "plume_sections": {
        7: (0.045, 0.185, 0.355, 0.535, 0.712, 0.856, 0.951),
        6: (0.055, 0.220, 0.415, 0.620, 0.807, 0.945),
    },
    "plume_burial": 3.15,
    "plume_underside": 1.20,
    "plume_clearance": 1.55,

    "markings": {
        "eye_patch": (5.39, 5.27),
        "fore_green": (2.48, 40.05, 4.15, 2.05),
        "nape_green": (-137.1, 9.45, 0.398),
        "nape_extension": (-136.0, -123.5, 0.137),
        "chin": (-167.5, 24.0, 0.685),
        "collar": (-126.0, -91.5),
        "spot_flight": (-64.0, -12.0, 4.67, 4.58),
        "spot_sitting": (-96.0, 3.80, 4.72, 4.62),
        "head_pitch": 4.45,
        "body_pitch": 9.60,
        "head_width": 4.15,
        "body_width": 9.85,
        "rump": 105.0,
        "speculum": 0.535,
        "white_edge": 0.910,
        "hand": 8.05,

        # Physical widths of the revised pigmentation.
        "scapular_border": 1.3,
        "scapular_white_fraction": 0.325,
        "scapular_white_width": (3.0, 4.8),
        "scapular_shaft_width": 0.68,
        "scapular_tip_taper": (0.68, 0.985),
        "belly_transition": 25.0,
        "belly_angle": 2.61,
        "belly_ends": (-42.5, 87.0),
        "folded_patch": (65.0, 0.803, 34.0, 0.174),
    },

    "colors": {
        "white": (229, 228, 222),
        "white_base": (219, 220, 215),
        "cream": (228, 225, 215),
        "cream_shade": (209, 208, 201),
        "ivory": (209, 212, 209),
        "silver": (202, 209, 210),
        "pearl": (193, 201, 201),
        "white_shade": (177, 185, 185),
        "green": (82, 98, 59),
        "green_light": (158, 161, 119),
        "olive_faint": (177, 180, 146),
        "green_dark": (48, 67, 40),
        "tuft_dark": (34, 47, 31),
        "tuft_light": (85, 102, 64),
        "tuft_link": (29, 40, 31),
        "black": (30, 28, 27),
        "throat": (29, 30, 31),
        "collar": (28, 35, 43),
        "navy": (29, 41, 55),
        "speculum": (32, 52, 72),
        "blue_edge": (56, 72, 84),
        "shaft": (143, 150, 149),
        "folded_dark": (28, 39, 51),
        "folded_blue": (32, 46, 61),
        "rump": (34, 33, 33),
        "tail": (37, 34, 32),
        "tail_edge": (70, 62, 54),
        "primary": (49, 45, 42),
        "primary_tip": (37, 34, 33),
        "primary_edge": (84, 75, 65),
        "underwing": (139, 142, 139),
        "under_tip": (98, 101, 100),
        "buff": (218, 181, 137),
        "flank": (225, 196, 155),
        "breast": (220, 175, 128),
        "pale_buff": (225, 198, 159),
        "warm_buff": (209, 157, 108),
        "cinnamon": (183, 116, 72),
        "chestnut": (132, 77, 50),
        "belly": (83, 55, 43),
        "bill": (98, 116, 130),
        "bill_top": (119, 135, 145),
        "bill_side": (78, 95, 109),
        "bill_lower": (70, 84, 96),
        "bill_nail": (82, 96, 106),
        "bill_nail_tip": (71, 83, 93),
        "bill_line": (40, 48, 55),
        "nostril": (34, 40, 46),
        "iris": (49, 28, 20),
        "iris_inner": (32, 21, 17),
        "pupil": (16, 15, 14),
        "eye_rim": (26, 23, 21),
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


def rgb(name):
    def linear(c):
        c /= 255.0
        if c <= 0.04045:
            return c / 12.92
        return ((c + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in S["colors"][name]) + (1.0,)


def mirror(p, side):
    return V((side * p[0], p[1], p[2]))


def safe_unit(v, fallback):
    if v.length_squared > 1.0e-14:
        return v.normalized()
    return V(fallback).normalized()


def interpolate(rows, q):
    if q <= rows[0][0]:
        return rows[0]
    if q >= rows[-1][0]:
        return rows[-1]

    for a, b in zip(rows, rows[1:]):
        if a[0] <= q <= b[0]:
            t = (q - a[0]) / (b[0] - a[0])
            return tuple(lerp(x, y, t) for x, y in zip(a, b))

    return rows[-1]


def curved_interpolate(rows, q):
    if q <= rows[0][0]:
        return rows[0]
    if q >= rows[-1][0]:
        return rows[-1]

    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]

        if a[0] <= q <= b[0]:
            previous = rows[max(0, i - 1)]
            following = rows[min(len(rows) - 1, i + 2)]
            length = b[0] - a[0]
            t = (q - a[0]) / length
            t2 = t * t
            t3 = t2 * t
            values = [q]

            for k in range(1, len(a)):
                ma = (b[k] - previous[k]) / (b[0] - previous[0])
                mb = (following[k] - a[k]) / (following[0] - a[0])

                value = (2.0 * t3 - 3.0 * t2 + 1.0) * a[k]
                value += (t3 - 2.0 * t2 + t) * length * ma
                value += (-2.0 * t3 + 3.0 * t2) * b[k]
                value += (t3 - t2) * length * mb
                values.append(value)

            return tuple(values)

    return rows[-1]


# ---------------------------------------------------------------------------
# Closed geometry, anatomical attributes and face detail weights.
# ---------------------------------------------------------------------------

class Geometry:
    def __init__(self):
        self.vertices = []
        self.form = []
        self.flow = []
        self.extra = []
        self.tract = []
        self.guides = []
        self.faces = []
        self.materials = []
        self.detail = []
        self.guided_faces = []

    def vertex(self, co, form, flow, extra=(0.0, 20.0, 0.0),
               guide=None, tract=(0.0, 0.0, 0.0)):
        index = len(self.vertices)

        self.vertices.append(tuple(float(v) for v in co))
        self.form.append(tuple(float(v) for v in form))
        self.flow.append(tuple(float(v) for v in flow))
        self.extra.append(tuple(float(v) for v in extra))
        self.tract.append(tuple(float(v) for v in tract))

        if guide is not None:
            guide = V(guide)
            if guide.length_squared > 1.0e-14:
                guide = tuple(guide.normalized())
            else:
                guide = None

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
            use_guide = guided(i, j) if callable(guided) else guided

            self.face(
                (a[i], a[j], b[j], b[i]),
                material, d, use_guide
            )

    def bridge_different(self, a, b, material, detail=0.2, guided=False):
        na, nb = len(a), len(b)
        i, j = 0, 0

        while i < na or j < nb:
            ca = (i + 1) * nb if i < na else 10 ** 9
            cb = (j + 1) * na if j < nb else 10 ** 9
            ai, bj = a[i % na], b[j % nb]

            if ca == cb:
                self.face(
                    (ai, a[(i + 1) % na], b[(j + 1) % nb], bj),
                    material, detail, guided
                )
                i += 1
                j += 1
            elif ca < cb:
                self.face(
                    (ai, a[(i + 1) % na], bj),
                    material, detail, guided
                )
                i += 1
            else:
                self.face(
                    (ai, b[(j + 1) % nb], bj),
                    material, detail, guided
                )
                j += 1

    def fan(self, ring, pole, material, detail=0.2, guided=False):
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            use_guide = guided(i, j) if callable(guided) else guided

            self.face(
                (pole, ring[i], ring[j]),
                material, detail, use_guide
            )

    def orient_closed_shells(self):
        edge_faces = {}
        adjacency = [[] for _ in self.faces]

        for fi, face in enumerate(self.faces):
            for i, a in enumerate(face):
                b = face[(i + 1) % len(face)]
                key = (min(a, b), max(a, b))
                direction = 1 if a < b else -1
                edge_faces.setdefault(key, []).append((fi, direction))

        for edge, uses in edge_faces.items():
            assert len(uses) == 2, "Nonmanifold edge %s" % (edge,)
            (a, da), (b, db) = uses
            relation = -da * db
            adjacency[a].append((b, relation))
            adjacency[b].append((a, relation))

        coords = [V(p) for p in self.vertices]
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
                    sign = signs[fi] * relation

                    if not signs[other]:
                        signs[other] = sign
                        stack.append(other)
                    else:
                        assert signs[other] == sign

            reference = coords[self.faces[start][0]]
            volume = 0.0

            for fi in component:
                face = self.faces[fi]
                a = coords[face[0]] - reference

                for j in range(1, len(face) - 1):
                    b = coords[face[j]] - reference
                    c = coords[face[j + 1]] - reference
                    volume += signs[fi] * a.dot(b.cross(c))

            assert abs(volume) > 1.0e-8

            if volume < 0.0:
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

        # bird_space preserves the physical anatomical coordinates.
        # Interpolating a Cartesian position remains affine over every
        # triangle, independently of the long scapular triangulation.
        for attr_name, values in (
            ("bird_form", self.form),
            ("bird_flow", self.flow),
            ("bird_extra", self.extra),
            ("bird_tract", self.tract),
            ("bird_space", self.vertices),
        ):
            attr = mesh.attributes.new(attr_name, 'FLOAT_VECTOR', 'POINT')
            attr.data.foreach_set("vector", [v for p in values for v in p])

        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        detail.data.foreach_set("value", self.detail)
        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        assert all(e.is_manifold for e in bm.edges)
        assert all(e.is_contiguous for e in bm.edges)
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

                    if guide is not None and V(guide).dot(pn) > 0.01:
                        normals[li] = guide

            mesh.normals_split_custom_set(normals)

        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = location
        return obj


# ---------------------------------------------------------------------------
# Continuous head, bill, neck and trunk.
# ---------------------------------------------------------------------------

def profile_rows(seated):
    replacements = {row[0]: row[1:] for row in S["sitting_profile"]}
    dy, dz = S["head_offset"]
    rows = []
    previous = None
    travel = 23.0 / P["head_pitch"]

    for q, width, top, bottom in S["body_profile"]:
        if seated and q in replacements:
            ty, tz, by, bz, width = replacements[q]
        elif seated:
            ty, tz = q + dy, top + dz
            by, bz = q + dy, bottom + dz
        else:
            ty, tz, by, bz = q, top, q, bottom

        if previous is not None:
            ay, az, cy, cz = previous
            dorsal = math.hypot(ty - ay, tz - az)
            ventral = math.hypot(by - cy, bz - cz)
            pitch = lerp(
                P["head_pitch"], P["body_pitch"],
                smooth(-147.0, -72.0, q)
            )
            travel += (dorsal + ventral) * 0.5 / pitch

        rows.append((q, width, ty, tz, by, bz, travel))
        previous = (ty, tz, by, bz)

    return rows


def body_surface(row, angle, seated):
    q, width, ty, tz, by, bz, travel = row
    sn, cs = math.sin(angle), math.cos(angle)
    a = abs(math.atan2(sn, cs))

    head = 1.0 - smooth(-148.0, -115.0, q)
    squareness = 0.104 * head

    sx = sn * (1.0 + squareness * cs * cs)
    cz = cs * (1.0 + squareness * sn * sn)

    x = width * sx
    y = lerp(ty, by, 0.5 * (1.0 - cz))
    z = lerp(tz, bz, 0.5 * (1.0 - cz))

    cheek = gaussian(q, -160.0, 18.0) * gaussian(a, 1.72, 0.77)
    x += 0.52 * sn * cheek
    z -= 0.18 * cheek

    shoulder = gaussian(q, -46.0, 37.0) * gaussian(a, 1.075, 0.545)

    if seated:
        mantle = smooth(-80.0, -33.0, q)
        mantle *= 1.0 - smooth(85.0, 150.0, q)
        contour = gaussian(a, 1.02, 0.68)

        x += sn * (1.30 * shoulder + 1.12 * mantle * contour)
        z += 0.72 * mantle * contour

        neck = gaussian(q, -110.0, 24.0)
        neck *= gaussian(a, 1.45, 0.83)
        x += 1.20 * sn * neck

        breast = gaussian(q, -81.0, 26.0)
        breast *= gaussian(a, 2.35, 0.62)
        y -= 1.85 * breast
        z += 1.45 * breast

        fullness = smooth(-90.0, -44.0, q)
        fullness *= 1.0 - smooth(75.0, 128.0, q)
        x += 0.60 * sn * fullness * gaussian(z, 4.0, 23.0)
    else:
        x += 3.55 * sn * shoulder
        z += 2.65 * shoulder

        coverts = gaussian(q, -68.0, 24.0)
        coverts *= gaussian(a, 1.12, 0.38)
        x += 1.15 * sn * coverts
        z += 0.60 * coverts

    tq, tw, aw, lift, sweep = S["tuft"]

    tuft = gaussian(q, tq, tw) * gaussian(a, 0.0, aw)
    tuft += 0.23 * gaussian(q, tq - 2.4, tw * 0.86) * gaussian(
        a, 0.30, aw * 0.65
    )
    tuft *= 0.95 + 0.05 * math.cos(angle * 6.0)

    y += sweep * tuft
    z += lift * tuft
    x += 0.38 * sn * tuft

    return V((x, y, z)), (y, q, z), (travel, sn, cs)


def surface_point(rows, q, angle, seated):
    row = curved_interpolate(rows, q)
    return body_surface(row, angle, seated)[0]


def surface_normal(rows, q, angle, seated):
    da = (
        surface_point(rows, q, angle + 0.016, seated) -
        surface_point(rows, q, angle - 0.016, seated)
    )
    dq = (
        surface_point(rows, q + 0.7, angle, seated) -
        surface_point(rows, q - 0.7, angle, seated)
    )
    return safe_unit(
        da.cross(dq),
        (math.sin(angle), 0.0, math.cos(angle))
    )


def tract_coordinates(row, angle, seated):
    q, width, ty, tz, by, bz, travel = row
    sn, cs = math.sin(angle), math.cos(angle)
    a = abs(math.atan2(sn, cs))
    body_blend = smooth(-146.0, -74.0, q)

    feather_width = lerp(
        P["head_width"], P["body_width"], body_blend
    )

    section_radius = 0.51 * width
    section_radius += 0.245 * math.hypot(ty - by, tz - bz)
    section_radius = max(12.0, section_radius)

    angular_scale = section_radius / feather_width
    angular_scale = lerp(5.75, angular_scale, 0.72)

    longitudinal = travel

    if seated:
        longitudinal += (
            0.070 * (by - ty) * (1.0 - cs) * 0.5
            * smooth(-152.0, -105.0, q)
        )

    longitudinal += 0.36 * math.sin(a * 1.25) * body_blend
    transverse = a * angular_scale
    transverse += 0.24 * math.sin(travel * 0.38) * math.sin(a)
    transverse += 0.12 * sn * math.sin(a)

    return longitudinal, transverse, angular_scale


def bill_section(station, angle, seated):
    q, width, top, bottom, seam, sweep, lower_sweep = station
    sn, cs = math.sin(angle), math.cos(angle)
    dy, dz = S["head_offset"] if seated else (0.0, 0.0)

    face = smooth(-197.5, -177.0, q)
    bill = 1.0 - smooth(-199.0, -188.5, q)
    square = lerp(0.210, 0.104, face)
    rounding = lerp(0.154, 0.105, face)

    x = width * sn * (1.0 + square * cs * cs)

    lip = gaussian(cs, 0.095, 0.34)
    lower = smooth(0.025, -0.70, cs)
    x += sn * bill * (S["bill_overhang"] * lip - 0.41 * lower)

    if cs >= 0.0:
        z = seam + (top - seam) * cs * (1.0 + rounding * sn * sn)
    else:
        z = seam + (seam - bottom) * cs * (1.0 + 0.105 * sn * sn)

    droop = S["bill_droop"] * sn * sn * bill
    droop *= 0.34 + 0.66 * gaussian(q, -220.0, 8.6)
    droop *= 0.69 + 0.31 * lip

    z -= droop
    y = q + sweep * sn * sn
    y += lower_sweep * max(0.0, -cs) ** 2
    y += 0.25 * gaussian(q, -195.0, 5.6) * sn ** 4

    return V((x, y + dy, z + dz)), sn, cs, z - seam + droop


def sample_ring(g, ring, turn):
    n = len(ring)
    position = (turn % 1.0) * n
    i = int(math.floor(position))
    t = position - i
    a = V(g.vertices[ring[i % n]])
    b = V(g.vertices[ring[(i + 1) % n]])
    return a.lerp(b, t)


def set_skin_normals(g, rings, tip):
    fields = []

    for k, ring in enumerate(rings):
        n = len(ring)
        normals = []

        for i, vi in enumerate(ring):
            turn = i / n
            p = V(g.vertices[vi])
            pa = V(g.vertices[ring[(i - 1) % n]])
            pb = V(g.vertices[ring[(i + 1) % n]])

            angular = (
                safe_unit(p - pa, (1.0, 0.0, 0.0)) +
                safe_unit(pb - p, (1.0, 0.0, 0.0))
            )

            if k == 0:
                before = V(g.vertices[tip])
            else:
                before = sample_ring(g, rings[k - 1], turn)

            if k == len(rings) - 1:
                after = p + (p - before)
            else:
                after = sample_ring(g, rings[k + 1], turn)

            along = (
                safe_unit(p - before, (0.0, 1.0, 0.0)) +
                safe_unit(after - p, (0.0, 1.0, 0.0))
            )

            angle = TAU * turn
            normal = safe_unit(
                angular.cross(along),
                (math.sin(angle), 0.0, math.cos(angle))
            )
            normals.append(normal)

        fields.append(normals)

    for k, ring in enumerate(rings):
        n = len(ring)

        for i, vi in enumerate(ring):
            normal = fields[k][i]

            if 4 <= k <= 16:
                adjacent = (
                    fields[k][(i - 1) % n] +
                    fields[k][(i + 1) % n]
                )
                normal = normal * 0.78 + adjacent * 0.11

                if (
                    0 < k < len(rings) - 1 and
                    len(rings[k - 1]) == n and
                    len(rings[k + 1]) == n
                ):
                    normal = (
                        normal * 0.80 +
                        fields[k - 1][i] * 0.10 +
                        fields[k + 1][i] * 0.10
                    )

            g.set_guide(vi, normal)

    g.set_guide(tip, V((0.0, -1.0, -0.045)))


def add_tail(g, last_ring, rows, seated, material):
    previous = last_ring
    tail_travel = rows[-1][-1]
    final_upper = []
    final_lower = []

    for k, (q, width, zf, zs, depth, count) in enumerate(S["tail"]):
        upper = []
        lower = []
        zc = zs if seated else zf

        for j in range(count):
            s = -1.0 + 2.0 * j / (count - 1)
            span = lerp(
                math.sin(s * math.pi * 0.5),
                s,
                (0.68, 0.86, 1.0)[k]
            )

            if k == 2:
                if j % 2:
                    feather = j // 2
                    centre = abs(feather - 5.5) - 0.5
                    sweep = S["tail_sweep"] * (centre / 5.5) ** 1.65
                    y = q - sweep - S["tail_tip_offsets"][feather]
                else:
                    cleft = j // 2
                    centre = max(0.0, abs(cleft - 6.0) - 0.5)
                    sweep = S["tail_sweep"] * (centre / 5.5) ** 1.65
                    y = q - sweep - S["tail_clefts"][cleft]

                if j in (0, count - 1):
                    y -= 0.42
            else:
                y = q - (2.1 + 3.0 * k) * s * s

            x = width * span
            centre_height = zc + 1.75 * (1.0 - s * s)

            if seated:
                centre_height -= (q - y) * 0.235

            if k == 2 and j % 2:
                centre_height += 0.13

            for is_upper, destination in ((True, upper), (False, lower)):
                sign = 1.0 if is_upper else -1.0
                zz = centre_height + sign * depth * (
                    1.0 - 0.245 * s * s
                )
                sn = 0.98 * s
                cs = sign * math.sqrt(max(0.0, 1.0 - sn * sn))
                travel = tail_travel + (q - 141.0) / P["body_pitch"]

                guide = V((
                    0.105 * s,
                    (-0.345 if seated else 0.025) * sign,
                    sign
                )).normalized()

                vi = g.vertex(
                    (x, y, zz),
                    (y, q, zz),
                    (travel, sn, cs),
                    (x, 100.0, 0.0),
                    guide,
                    (
                        travel,
                        (s + 1.0) * S["tail_count"] * 0.5,
                        1.0
                    )
                )
                destination.append(vi)

        mid = count // 2
        ring = upper[mid:] + list(reversed(lower)) + upper[:mid]

        g.bridge_different(previous, ring, material, 0.2, True)
        previous = ring
        final_upper, final_lower = upper, lower

    for j in range(len(final_upper) - 1):
        g.face((
            final_upper[j],
            final_upper[j + 1],
            final_lower[j + 1],
            final_lower[j]
        ), material)


def add_trunk(g, seated):
    rows = profile_rows(seated)
    material = "seated" if seated else "flight"
    dy, dz = S["head_offset"] if seated else (0.0, 0.0)
    rings = []
    cheek_rings = []

    qtip, ztip = S["bill_tip"]
    tip = g.vertex(
        (0.0, qtip + dy, ztip + dz),
        (qtip + dy, qtip, ztip + dz),
        (-7.0, 0.0, 0.0),
        (0.0, qtip - S["bill_boundary"], 0.0),
        tract=(-7.0, 0.0, 5.75)
    )

    stations = S["bill"] + S["forehead"]

    for index, station in enumerate(stations):
        q = station[0]
        n = (
            S["bill_segments"]
            if index < len(S["bill"])
            else S["head_segments"]
        )
        ring = []

        for i in range(n):
            angle = TAU * i / n
            p, sn, cs, seam = bill_section(station, angle, seated)
            a = abs(math.atan2(sn, cs))

            boundary = q - S["bill_boundary"]
            boundary += 0.32 * cs - 0.34 * sn * sn
            boundary += 0.20 * max(0.0, -cs)

            travel = (q + 194.0) / P["head_pitch"]

            ring.append(g.vertex(
                p,
                (p.y, p.y - dy, p.z),
                (travel, sn, cs),
                (p.x, boundary, seam),
                tract=(travel, a * 5.75, 5.75)
            ))

        if not rings:
            g.fan(ring, tip, material, 0.45, True)
        elif len(rings[-1]) == n:
            g.bridge(rings[-1], ring, material, 0.45, True)
        else:
            g.bridge_different(rings[-1], ring, material, 0.45, True)

        rings.append(ring)

        if q >= -187.0:
            cheek_rings.append(ring)

    for row in rows:
        q = row[0]
        n = S["head_segments"] if q <= -129.0 else S["body_segments"]
        ring = []

        for i in range(n):
            angle = TAU * i / n
            p, form, flow = body_surface(row, angle, seated)

            ring.append(g.vertex(
                p, form, flow,
                (p.x, max(20.0, q - S["bill_boundary"]), 0.0),
                tract=tract_coordinates(row, angle, seated)
            ))

        def region_detail(i, j):
            angle = TAU * (i + 0.5) / n
            a = abs(math.atan2(math.sin(angle), math.cos(angle)))
            if q <= -143.0 and 0.42 < a < 2.55:
                return 0.45
            return 0.2

        if len(rings[-1]) == n:
            g.bridge(rings[-1], ring, material, region_detail, True)
        else:
            g.bridge_different(rings[-1], ring, material, 0.2, True)

        rings.append(ring)

        if q <= -143.0:
            cheek_rings.append(ring)

    set_skin_normals(g, rings, tip)

    cheek = []

    for a, b in zip(cheek_rings, cheek_rings[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)

            for ids in (
                (a[i], a[j], b[j]),
                (a[i], b[j], b[i])
            ):
                cheek.append([
                    (g.vertices[k], g.guides[k]) for k in ids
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

        u = ((y - a[1]) * z2 - (z - a[2]) * y2) / determinant
        v = (y1 * (z - a[2]) - z1 * (y - a[1])) / determinant

        if u >= -1.0e-6 and v >= -1.0e-6 and u + v <= 1.000001:
            x = a[0] + u * (b[0] - a[0]) + v * (c[0] - a[0])
            normal = (
                V(na) * (1.0 - u - v) +
                V(nb) * u +
                V(nc) * v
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
                z = ez + radius * v * 0.971

                x, skin_normal = cheek_surface(triangles, side, y, z)
                dome_normal = (
                    skin_normal + V((0.0, 0.34 * u, 0.35 * v))
                ).normalized()

                ring.append(g.vertex(
                    (side * (x + height), y, z),
                    (u, v, height),
                    (u, v, side),
                    guide=dome_normal
                ))

            rings.append(ring)

        x, centre_normal = cheek_surface(triangles, side, ey, ez)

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
                a = TAU * i / n
                sn, cs = math.sin(a), math.cos(a)

                ring.append(g.vertex(
                    (side * (x + width * sn), y, z + height * cs),
                    (sn, k / 2.0, cs),
                    (sn, cs, k)
                ))

            rings.append(ring)

        for a, b in zip(rings, rings[1:]):
            g.bridge(a, b, "feet")

        for ring, xyz, t in (
            (rings[0], S["foot_front"], 0.0),
            (rings[-1], S["foot_end"], 1.0)
        ):
            x, y, z = xyz
            pole = g.vertex(
                (side * x, y, z),
                (0.0, t, 0.0),
                (0.0, 0.0, t)
            )
            g.fan(ring, pole, "feet")


# ---------------------------------------------------------------------------
# Spread wings with buried rounded roots and closed primary outlines.
# ---------------------------------------------------------------------------

def wing_sections():
    sections = list(S["wing_root"])
    arm = S["wing_arm"]
    sections.append((*arm[0], 0.0))

    for i, (a, b) in enumerate(zip(arm, arm[1:])):
        if i != 0:
            mid = [lerp(a[j], b[j], 0.5) for j in range(5)]
            scallop = S["wing_arm_scallop"][i]
            mid[3] += scallop
            mid[2] += scallop * 0.31
            sections.append((*mid, i + 0.5))

        sections.append((*b, float(i + 1)))

    leading = S["wing_hand_leading"]

    for i, outline in enumerate(S["wing_hand_trailing"]):
        a, b = leading[i], leading[i + 1]

        for j, sample in enumerate((0, 1, 3)):
            tx, ty = outline[sample]
            f = (0.39, 0.755, 1.0)[j]

            sections.append((
                lerp(a[0], b[0], f),
                lerp(a[1], b[1], f),
                tx, ty,
                lerp(a[2], b[2], f),
                8.0 + i + f
            ))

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
        slope = 4.0 * camber * (1.0 - 2.0 * t) - 0.72
        slope /= max(12.0, math.hypot(tx - lx, ty - ly))

        guide = V((
            -side * slope * 0.40 * orientation,
            -slope * orientation,
            orientation
        )).normalized()

    distance = math.hypot(tx - lx, ty - ly)
    around_leading = t * distance
    around_leading += abs(hf) * thickness * 0.32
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
            distance
        )
    )


def rounded_primary_bridge(g, a, b, side, index):
    leading = S["wing_hand_leading"]
    la, lb = leading[index], leading[index + 1]
    tx, ty = S["wing_hand_trailing"][index][2]
    f = 0.865

    section = (
        lerp(la[0], lb[0], f),
        lerp(la[1], lb[1], f),
        tx, ty,
        lerp(la[2], lb[2], f),
        8.0 + index + f
    )

    top = wing_vertex(g, side, section, 1.0, 0.145, 1.0)
    bottom = wing_vertex(g, side, section, 1.0, -0.145, -1.0)

    for i in range(10):
        j = (i + 1) % 10

        if i == 4:
            g.face((a[4], a[5], top), "wing", 0.2, True)
            g.face((a[4], top, b[5], b[4]), "wing", 0.2, True)
        elif i == 5:
            g.face((a[5], a[6], bottom, top), "wing")
            g.face((top, bottom, b[6], b[5]), "wing")
        elif i == 6:
            g.face((a[6], a[7], bottom), "wing", 0.2, True)
            g.face((bottom, a[7], b[7], b[6]), "wing", 0.2, True)
        else:
            g.face(
                (a[i], a[j], b[j], b[i]),
                "wing", 0.2, i == 3
            )


def wing(side):
    assert side in (-1, 1)

    g = Geometry()
    sections = wing_sections()
    rings = []

    for section in sections:
        rings.append([
            wing_vertex(g, side, section, t, hf, orientation)
            for t, hf, orientation in S["wing_section"]
        ])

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

    return g.finish(name, origin, tuple(v * U for v in origin))


# ---------------------------------------------------------------------------
# Folded wings.
# ---------------------------------------------------------------------------

def fold_surface(rows, q, t):
    _, top, lower, lift = curved_interpolate(S["folded_body"], q)
    angle = lerp(top, lower, t)

    base = surface_point(rows, q, angle, True)
    normal = surface_normal(rows, q, angle, True)
    root_burial = 2.55 * (1.0 - smooth(-66.0, -43.0, q))

    dorsal = smooth(0.0, 0.175, t)
    ventral = 1.0 - 0.60 * smooth(0.835, 1.0, t)

    offset = lift * dorsal * ventral
    offset -= 1.25 * (1.0 - smooth(0.0, 0.090, t))
    offset += 0.62 * gaussian(t, 0.902, 0.090)
    offset *= 0.95 + 0.05 * smooth(-60.0, -23.0, q)
    offset -= root_burial

    return base + normal * offset, normal, offset


def fold_section_vertex(g, rows, side, index, t, upper):
    q, top, lower, lift = S["folded_body"][index]

    if upper:
        p, normal, offset = fold_surface(rows, q, t)

        if t > 0.98:
            tangent = (
                surface_point(rows, q, lower, True) -
                surface_point(rows, q, lower - 0.045, True)
            ).normalized()
            normal = (normal + tangent * 0.32).normalized()
    else:
        angle = lerp(top, lower, t)
        p = surface_point(rows, q, angle, True)
        normal = surface_normal(rows, q, angle, True)
        offset = -S["fold_inner_depth"]

        if t > 0.98:
            offset = -S["fold_lip_depth"]

        offset -= 2.55 * (1.0 - smooth(-66.0, -43.0, q))
        p += normal * offset

    width = interpolate(rows, q)[1]

    return g.vertex(
        mirror(p, side),
        (q, t, 1.0 if upper else -1.0),
        (t * 6.0, p.y, p.z),
        (side, offset, float(index)),
        mirror(normal, side) if upper else None,
        (
            (q + 66.0) / 10.7,
            t * (lower - top) * width / 10.3,
            width
        )
    )


def folded_tail_vertex(g, side, index, t, upper):
    y, x0, z0, x1, z1, bow, thickness = S["folded_tail"][index]

    x = lerp(x0, x1, t)
    z = lerp(z0, z1, t) + bow * 4.0 * t * (1.0 - t)
    crossing = smooth(155.0, 193.0, y)
    z += side * S["fold_crossing"] * crossing

    slope = (z1 - z0) + 4.0 * bow * (1.0 - 2.0 * t)
    normal = V((
        -slope / max(0.5, x1 - x0),
        -0.315,
        1.0
    )).normalized()

    if upper:
        offset = thickness * (0.41 + 0.59 * math.sin(math.pi * t))

        if t < 0.001:
            offset = 0.08 * thickness
        if t > 0.98:
            offset = 0.23 * thickness
    else:
        offset = -thickness * (0.45 + 0.31 * math.sin(math.pi * t))

    p = V((x, y, z)) + normal * offset

    if index == len(S["folded_tail"]) - 1:
        p.y -= 2.25 * (2.0 * t - 1.0) ** 2
        p.y -= 0.80 * math.sin(t * math.pi * 3.0) ** 2
        p.z -= 0.22 * (y - p.y)

    return g.vertex(
        mirror(p, side),
        (y, t, 1.0 if upper else -1.0),
        (t * 6.0, p.y, p.z),
        (side, offset, float(index + len(S["folded_body"]))),
        mirror(normal, side) if upper else None,
        ((y + 66.0) / 10.7, t * 3.3, 25.0)
    )


def cap_folded_section(g, ring):
    blocks = (
        (0, 2, 10),
        (2, 3, 9),
        (3, 5, 8),
        (5, 6, 7),
    )

    for index, (first, last, bottom) in enumerate(blocks):
        for j in range(first, last):
            g.face((ring[bottom], ring[j], ring[j + 1]), "folded")

        if index < len(blocks) - 1:
            next_bottom = blocks[index + 1][2]
            g.face(
                (ring[bottom], ring[last], ring[next_bottom]),
                "folded"
            )


def add_folded_wing(g, rows, side):
    rings = []
    samples = [(t, True) for t in S["fold_top"]]
    samples += [(t, False) for t in S["fold_bottom"]]

    for index in range(len(S["folded_body"])):
        rings.append([
            fold_section_vertex(g, rows, side, index, t, upper)
            for t, upper in samples
        ])

    for index in range(len(S["folded_tail"])):
        rings.append([
            folded_tail_vertex(g, side, index, t, upper)
            for t, upper in samples
        ])

    for a, b in zip(rings, rings[1:]):
        g.bridge(a, b, "folded", 0.2, lambda i, j: i < 6)

    cap_folded_section(g, rings[0])
    cap_folded_section(g, rings[-1])


# ---------------------------------------------------------------------------
# Individual closed scapular feathers.
# ---------------------------------------------------------------------------

def plume_position(rows, seated, definition, u, across):
    start, end, a0, a1, bow, width, height, count = definition
    q = lerp(start, end, u)

    centre = lerp(a0, a1, smooth(0.0, 1.0, u))
    centre += bow * math.sin(math.pi * u)

    expansion = 0.57 + 0.43 * smooth(0.0, 0.285, u)
    taper = 1.0 - smooth(0.545, 1.035, u) ** 1.20
    taper *= 1.0 - 0.12 * smooth(0.62, 0.97, u)

    if u >= 1.0:
        taper = 0.0

    span_factor = expansion * taper
    transverse = centre + width * span_factor * across
    emergence = smooth(0.015, 0.245, u)
    burial = S["plume_burial"] * (1.0 - emergence)

    if seated:
        transverse = clamp(transverse, 0.006, 0.991)
        p, normal, offset = fold_surface(rows, q, transverse)
        _, top, lower, lift = curved_interpolate(S["folded_body"], q)
        angle = lerp(top, lower, transverse)
    else:
        angle = transverse
        p = surface_point(rows, q, angle, False)
        normal = surface_normal(rows, q, angle, False)

    tangent = safe_unit(
        surface_point(rows, q, angle + 0.025, seated) -
        surface_point(rows, q, angle - 0.025, seated),
        (1.0, 0.0, 0.0)
    )

    depth = height * (0.68 + 0.32 * math.sin(math.pi * u))
    depth *= 1.0 - 0.15 * smooth(0.78, 1.0, u)

    return p, normal, tangent, depth, burial, span_factor, emergence


def plume_material_key(seated, index):
    return ("sitting_plume_" if seated else "flight_plume_") + str(index)


def add_scapular(g, rows, seated, side, index):
    definitions = S["sitting_plumes"] if seated else S["flight_plumes"]
    definition = definitions[index]
    start, end, a0, a1, bow, width, height, count = definition
    rings = []
    material = plume_material_key(seated, index)

    layer = 0.27 * (len(definitions) - 1 - index)

    for u in S["plume_sections"][count]:
        ring = []

        for across, ridge, upper in (
            (-1.0, 0.56, True),
            (0.0, 1.00, True),
            (1.0, 0.86, True),
            (0.0, -0.40, False),
        ):
            p, normal, tangent, depth, burial, span, emergence = (
                plume_position(rows, seated, definition, u, across)
            )

            clearance = S["plume_clearance"] * emergence
            clearance += 0.37 * math.sin(math.pi * u)

            if upper:
                offset = clearance + ridge * depth + layer - burial
                guide = (
                    normal + tangent * across * 0.095
                ).normalized()
            else:
                offset = clearance - S["plume_underside"]
                offset += layer - burial
                offset -= depth * 0.34
                guide = None

            p += normal * offset

            ring.append(g.vertex(
                mirror(p, side),
                (u, across * span, 1.0 if upper else -1.0),
                (float(index), lerp(start, end, u), side),
                (span, offset, 1.0 if seated else 0.0),
                mirror(guide, side) if guide is not None else None,
                (u * (end - start), across * span, float(index))
            ))

        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        g.bridge(
            a, b, material, 1.0,
            lambda i, j: i in (0, 1)
        )

    for u, ring in ((0.0, rings[0]), (1.0, rings[-1])):
        p, normal, tangent, depth, burial, span, emergence = (
            plume_position(rows, seated, definition, u, 0.0)
        )

        if u == 0.0:
            p -= normal * (burial + 0.85)
        else:
            p += normal * (
                S["plume_clearance"] + depth * 0.76 + layer
            )

        pole = g.vertex(
            mirror(p, side),
            (u, 0.0, 1.0),
            (float(index), lerp(start, end, u), side),
            (0.0, 0.0, 1.0 if seated else 0.0),
            mirror(normal, side),
            (u * (end - start), 0.0, float(index))
        )

        g.fan(
            ring, pole, material, 1.0,
            lambda i, j: i in (0, 1)
        )


def add_scapulars(g, rows, seated):
    definitions = S["sitting_plumes"] if seated else S["flight_plumes"]

    for side in (-1.0, 1.0):
        for index in reversed(range(len(definitions))):
            add_scapular(g, rows, seated, side, index)


def body():
    g = Geometry()
    triangles, rows = add_trunk(g, False)
    add_eyes(g, triangles, False)
    add_feet(g)
    add_scapulars(g, rows, False)
    return g.finish(S["name"])


def sitting():
    g = Geometry()
    triangles, rows = add_trunk(g, True)
    add_eyes(g, triangles, True)

    for side in (-1.0, 1.0):
        add_folded_wing(g, rows, side)

    add_scapulars(g, rows, True)

    obj = g.finish(
        "Move_Sitting",
        location=(0.0, 0.0, -S["separation"])
    )
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Principled material graph helpers.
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
        self.mat = bpy.data.materials.new(S["name"] + "_" + name)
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
            (self.count // 28) * 220,
            -(self.count % 28) * 190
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

    def attr(self, name):
        if name not in self.attributes:
            attr = self.node("ShaderNodeAttribute", name)
            attr.attribute_type = 'GEOMETRY'
            attr.attribute_name = name
            separate = self.node("ShaderNodeSeparateXYZ")
            self.links.new(attr.outputs["Vector"], separate.inputs[0])

            self.attributes[name] = tuple(
                Scalar(self, separate.outputs[i]) for i in range(3)
            )

        return self.attributes[name]

    def vector(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.put(node.inputs[i], value)

        return node.outputs[0]

    def separate(self, vector):
        node = self.node("ShaderNodeSeparateXYZ")
        self.put(node.inputs[0], vector)
        return tuple(Scalar(self, node.outputs[i]) for i in range(3))

    def vector_math(self, operation, a, b=None, scale=None):
        node = self.node("ShaderNodeVectorMath")
        node.operation = operation
        self.put(node.inputs[0], a)

        if b is not None:
            self.put(node.inputs[1], b)
        if scale is not None:
            self.put(node.inputs["Scale"], scale)

        if operation in {'DOT_PRODUCT', 'DISTANCE', 'LENGTH'}:
            return Scalar(self, node.outputs["Value"])

        return node.outputs["Vector"]

    def vadd(self, a, b):
        return self.vector_math('ADD', a, b)

    def vsub(self, a, b):
        return self.vector_math('SUBTRACT', a, b)

    def vscale(self, a, scale):
        return self.vector_math('SCALE', a, scale=scale)

    def vdot(self, a, b):
        return self.vector_math('DOT_PRODUCT', a, b)

    def normalize(self, a):
        return self.vector_math('NORMALIZE', a)

    def noise(self, x, y, z=0.0, detail=1.4, roughness=0.45):
        node = self.node("ShaderNodeTexNoise", "Directional plumage")
        node.noise_dimensions = '3D'
        self.put(node.inputs["Vector"], self.vector(x, y, z))
        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness

        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = 0.0

        return Scalar(self, node.outputs["Fac"])

    def hash(self, x, y, z=0.0):
        node = self.node("ShaderNodeTexWhiteNoise", "Individual feather")
        node.noise_dimensions = '3D'
        self.put(node.inputs["Vector"], self.vector(x, y, z))
        return Scalar(self, node.outputs["Value"])

    def floor(self, x):
        return self.math("FLOOR", x)

    def fract(self, x):
        return self.math("FRACT", x)

    def sin(self, x):
        return self.math("SINE", x)

    def cos(self, x):
        return self.math("COSINE", x)

    def sqrt(self, x):
        return self.math("SQRT", self.maximum(0.0, x))

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def saturate(self, x):
        return self.minimum(1.0, self.maximum(0.0, x))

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
            u * u + v * v, 1.0 + softness, 1.0 - softness
        )

    def mix(self, a, b, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MIX'
        self.put(node.inputs[0], factor)
        self.put(node.inputs[1], rgb(a) if isinstance(a, str) else a)
        self.put(node.inputs[2], rgb(b) if isinstance(b, str) else b)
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
               strength=0.28, distance=0.00042):
        color = self.limit_white(color)
        bsdf = self.node("ShaderNodeBsdfPrincipled", "Living plumage")
        self.put(bsdf.inputs["Base Color"], color)
        self.put(bsdf.inputs["Roughness"], roughness)
        bsdf.inputs["Metallic"].default_value = 0.0

        if height is not None:
            bump = self.node("ShaderNodeBump", "Soft feather relief")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.put(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        output = self.node("ShaderNodeOutputMaterial")
        self.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
        return self.mat


# ---------------------------------------------------------------------------
# Anatomical feather fields.
# ---------------------------------------------------------------------------

def silky_flow(g, travel, sn, cs, seed):
    broad = g.noise(
        travel * 0.22, sn * 3.15 + seed, cs * 3.15, 1.55, 0.44
    )
    sweep = g.noise(
        travel * 0.39, sn * 5.95, cs * 5.95 + seed, 1.35, 0.42
    )
    bend = (sweep - 0.5) * 0.71 + (broad - 0.5) * 0.48

    fine = g.noise(
        travel * 0.73 + bend * 0.18,
        sn * 15.2 + bend * cs + seed,
        cs * 15.2 - bend * sn,
        1.10, 0.40
    )
    secondary = g.noise(
        travel * 0.56 + 3.7,
        sn * 10.25 + bend * 0.75,
        cs * 10.25 + seed + 6.5,
        1.20, 0.43
    )
    soft = g.noise(
        travel * 0.92 + 8.8,
        sn * 7.10 + seed,
        cs * 7.10,
        1.35, 0.44
    )

    strand = (fine - 0.5) * 0.52
    strand += (secondary - 0.5) * 0.31
    strand += (soft - 0.5) * 0.17

    fringe = (sweep - 0.5) * 1.92
    fringe += strand * 1.42 + (soft - 0.5) * 0.69

    return {
        "broad": broad,
        "sweep": sweep,
        "soft": soft,
        "strand": strand,
        "fringe": fringe,
        "height": 0.50 + strand * 0.064 + (soft - 0.5) * 0.029,
    }


def feather_candidates(g, row, v, seed):
    shift = g.hash(row, seed, 1.71)
    spacing = 0.91 + g.hash(row, seed, 7.62) * 0.19

    coordinate = v * spacing + shift * 0.77
    coordinate += row * 0.382

    cell = g.floor(coordinate)
    f = g.fract(coordinate)

    left = cell
    right = cell + 1.0

    lsize = g.hash(left, row, seed + 2.51)
    rsize = g.hash(right, row, seed + 2.51)
    lshape = g.hash(left, row, seed + 11.47)
    rshape = g.hash(right, row, seed + 11.47)
    ltone = g.hash(left, row, seed + 25.60)
    rtone = g.hash(right, row, seed + 25.60)
    lop = g.hash(left, row, seed + 35.16)
    rop = g.hash(right, row, seed + 35.16)

    dl = f + (lshape - 0.5) * 0.105
    dr = f - 1.0 + (rshape - 0.5) * 0.105

    cap_l = 0.659 + (lsize - 0.5) * 0.255
    cap_l -= (0.83 + lshape * 0.43) * dl * dl

    cap_r = 0.659 + (rsize - 0.5) * 0.255
    cap_r -= (0.83 + rshape * 0.43) * dr * dr

    choose = g.ramp(cap_r - cap_l, -0.085, 0.085)
    cap = g.blend(cap_l, cap_r, choose)
    tone = g.blend(ltone, rtone, choose)
    opacity = g.blend(lop, rop, choose)
    offset = g.blend(dl, dr, choose) / spacing
    curvature = g.blend(lshape, rshape, choose)

    return cap, tone, opacity, offset, curvature


def feather_rows(g, along, across, seed):
    broad = g.noise(
        along * 0.235, across * 0.215, seed, 1.50, 0.43
    )
    drift = g.noise(
        along * 0.415, across * 0.365, seed + 6.23, 1.38, 0.43
    )
    size = g.noise(
        along * 0.315, across * 0.58, seed + 9.70, 1.30, 0.42
    )

    u = along + (broad - 0.5) * 1.30 + (drift - 0.5) * 0.58
    v = across + (drift - 0.5) * 0.92 + (size - 0.5) * 0.37
    v += 0.105 * g.sin(along * 0.83 + across * 0.34)

    row = g.floor(u)
    local = g.fract(u)

    cap, tone0, opacity0, offset0, shape = feather_candidates(
        g, row, v, seed
    )
    cap1, tone1, opacity1, offset1, shape1 = feather_candidates(
        g, row + 1.0, v, seed
    )

    fibre = g.noise(
        u * 0.92 + drift * 0.15,
        v * 2.56 + u * 0.13,
        seed + 31.60, 1.12, 0.41
    )

    gap = local - cap + (fibre - 0.5) * 0.033
    change = g.ramp(gap, -0.083, 0.094)

    individual = g.blend(tone0, tone1, change)
    offset = g.blend(offset0, offset1, change)
    longitudinal = change - local + 0.025

    exposure = 0.44 + 0.56 * opacity0
    exposure *= 0.47 + 0.53 * g.ramp(drift, 0.20, 0.72)
    exposure *= 0.74 + 0.26 * g.ramp(size, 0.15, 0.75)

    shadow = g.ramp(gap, -0.050, 0.067)
    shadow *= g.ramp(gap, 0.245, 0.055)
    shadow *= exposure

    rim = g.ramp(gap, -0.263, -0.089)
    rim *= g.ramp(gap, 0.062, -0.049)
    rim *= exposure

    rounded = g.ramp(gap, -0.41, -0.10)
    rounded *= g.ramp(gap, 0.13, -0.045)
    rounded *= exposure

    row_window = g.band(local, 0.075, 0.925, 0.070)
    shadow *= row_window
    rim *= row_window
    rounded *= row_window

    variation = individual - 0.5
    variation += (size - 0.5) * 0.23

    height = 0.50 + rounded * 0.107 + rim * 0.112
    height -= shadow * 0.188
    height += (fibre - 0.5) * 0.046
    height += variation * 0.036

    warp = (drift - 0.5) * 0.65
    warp += (size - 0.5) * 0.39
    warp += (fibre - 0.5) * 0.14
    warp += (rim - shadow) * 0.085

    return {
        "tone": 0.5 + variation,
        "individual": individual,
        "shadow": shadow,
        "rim": rim,
        "height": height,
        "warp": warp,
        "fibres": fibre,
        "broad": broad,
        "face": rounded,
        "offset": offset,
        "longitudinal": longitudinal,
        "shape": g.blend(shape, shape1, change),
        "opacity": g.blend(opacity0, opacity1, change),
    }


def flight_feathers(g, index, along, seed):
    drift = g.noise(
        index * 0.51, along * 1.36, seed, 1.15, 0.42
    )
    coord = index + (drift - 0.5) * 0.062
    cell = g.floor(coord)
    fraction = g.fract(coord)
    tone = g.hash(cell, seed, 3.1)
    bend = g.hash(cell, seed, 13.4)

    offset = (tone - 0.5) * 0.077
    offset += (bend - 0.5) * 0.061 * g.sin(along * math.pi)

    signed = fraction - 0.455 - offset
    centre = abs(signed)
    shaft = g.ramp(centre, 0.115, 0.024)

    overlap = g.ramp(fraction, 0.0, 0.064)
    overlap *= g.ramp(fraction, 0.262, 0.071)

    edge = g.ramp(fraction, 0.74, 0.915)
    edge *= g.ramp(fraction, 1.0, 0.954)

    grain = g.noise(
        index * 2.05 + along * 0.48,
        along * 4.75 + centre * 2.05,
        seed + 10.6, 1.2, 0.40
    )

    light_vane = g.ramp(signed, -0.18, 0.21)
    continuity = g.band(fraction, 0.10, 0.90, 0.10)

    value = 1.0 + (tone - 0.5) * 0.145 * continuity
    value += shaft * 0.105 + edge * 0.083 - overlap * 0.187
    value += (grain - 0.5) * 0.063
    value += (light_vane - 0.5) * 0.034 * continuity

    height = 0.50 + shaft * 0.115 + edge * 0.059
    height -= overlap * 0.153
    height += (grain - 0.5) * 0.064
    height += (tone - 0.5) * 0.031 * continuity

    return value, height, edge, shaft


# ---------------------------------------------------------------------------
# Horn and facial markings.
# ---------------------------------------------------------------------------

def bill_surface_material(g, q, x, seam, sn, cs, boundary):
    tone = g.noise(
        q * 0.125, x * 0.17, seam * 0.16, 1.2, 0.43
    )
    grain = g.noise(
        q * 0.155, x * 0.46, seam * 0.31, 1.25, 0.41
    )

    top = g.ramp(cs, -0.10, 0.94)
    color = g.mix("bill_side", "bill", top)
    color = g.mix(color, "bill_top", top * 0.48)

    lower = g.ramp(seam, 0.35, -1.68)
    color = g.mix(color, "bill_lower", lower * 0.54)

    nail_boundary = q - (S["bill_tip"][0] + S["nail_length"])
    nail_boundary += 0.071 * x * x

    nail = g.ramp(nail_boundary, 0.91, -1.04)
    nail *= g.ramp(abs(x), 7.1, 4.25)
    nail *= g.ramp(cs, -0.49, 0.27)

    color = g.mix(color, "bill_nail", nail * 0.83)

    nail_tip = g.ramp(q, -222.0, -224.67)
    color = g.mix(color, "bill_nail_tip", nail_tip * 0.46)

    line_coordinate = seam + 0.11 * g.sin((q + 222.0) * 0.15)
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


def nape_tuft_material(g, q, sn, cs, strand, face_noise):
    nq, nr, na = P["nape_green"]
    link_start, link_end, link_width = P["nape_extension"]

    transverse = sn / na
    along = (q - nq) / nr

    slant = transverse * (1.0 + 0.15 * along)
    slant += 0.045 * g.sin(along * 3.2 + transverse * 1.4)

    stroke_coord = slant * 3.65
    stroke_coord += (face_noise - 0.5) * 0.18
    cell = g.floor(stroke_coord)
    local = g.fract(stroke_coord) - 0.5

    length = g.hash(cell, 61.7, 8.4)
    tone = g.hash(cell, 67.2, 9.5)

    stroke_tip = 0.69 + length * 0.39 - 0.72 * local * local
    tip = along - stroke_tip

    width = g.ramp(abs(transverse), 1.16, 0.65)
    width *= g.ramp(cs, 0.56, 0.84)

    envelope = along * along + transverse * transverse * 0.91
    envelope += (face_noise - 0.5) * 0.092

    base = g.ramp(envelope, 1.43, 0.71)
    base *= g.ramp(cs, 0.52, 0.84)

    fringe = g.ramp(tip, 0.13, -0.11)
    fringe *= g.ramp(along, -1.10, -0.38)
    fringe *= width

    mask = g.maximum(base * 0.88, fringe)
    mask *= g.ramp(along, -1.28, -0.81)

    feather = g.ramp(abs(local), 0.47, 0.13)
    feather *= g.ramp(along, -0.98, -0.36)
    feather *= g.ramp(tip, 0.14, -0.18)

    dark_edge = g.ramp(along + abs(transverse) * 0.22, 0.20, 0.83)
    dark_edge *= g.ramp(tip, 0.15, -0.05)
    dark_edge = g.maximum(
        dark_edge,
        g.ramp(abs(transverse), 0.61, 0.97) * 0.70
    )

    dark_color = g.mix("tuft_dark", "green_dark", 0.35 + tone * 0.50)
    color = g.mix(
        dark_color, "tuft_light",
        feather * (0.11 + tone * 0.20)
    )
    color = g.mix(color, "throat", dark_edge * 0.87)
    color = g.multiply(color, 1.0 + strand * 0.12)

    # A narrowing, feathered black-green tract joins the nape to
    # the dorsal collar. Its centre follows the anatomical midline.
    link_progress = g.ramp(q, link_start, link_end)
    link_fibres = g.noise(
        (q - nq) * 0.105,
        sn * 30.0 + 7.3,
        cs * 4.5,
        1.25, 0.42
    )

    link_radius = link_width * (1.48 - 0.48 * link_progress)
    link_radius += (link_fibres - 0.5) * 0.044
    link_radius += strand * 0.025

    link_distance = abs(sn) - link_radius
    link = g.ramp(link_distance, 0.058, -0.038)
    link *= g.ramp(q, link_start - 3.0, link_start + 2.0)
    link *= g.ramp(q, link_end + 4.5, link_end - 0.5)
    link *= g.ramp(cs, 0.76, 0.94)

    link_color = g.mix(
        "tuft_link", "green_dark",
        0.12 + 0.30 * link_fibres
    )
    link_color = g.mix(
        link_color, "throat",
        link_progress * 0.34
    )

    color = g.mix(color, link_color, link * (0.66 + 0.34 * link_progress))
    mask = g.maximum(mask, link)

    height = feather * 0.092 - dark_edge * 0.032
    return mask, color, height


# ---------------------------------------------------------------------------
# Continuous ventral pigmentation in physical millimetres.
# ---------------------------------------------------------------------------

def smooth_minimum(g, a, b, radius):
    h = g.saturate(0.5 + 0.5 * (b - a) / radius)
    return g.blend(b, a, h) - radius * h * (1.0 - h)


def belly_pigment(g, color, q, z, a, scale, feathers, silk, seated):
    # Recover the local section radius used by the tract coordinates.
    # This converts angular distance around the belly into millimetres.
    radius = (scale - 5.75 * 0.28) * (P["body_width"] / 0.72)
    radius = g.maximum(28.0, g.minimum(68.0, radius))

    front, rear = P["belly_ends"]
    half_transition = 0.5 * P["belly_transition"]

    centre_angle = P["belly_angle"]
    centre_angle += 0.24 * g.ramp(q, -5.0, -63.0)
    centre_angle += 0.15 * g.ramp(q, 51.0, 94.0)

    lateral_distance = (a - centre_angle) * radius
    front_distance = q - front
    rear_distance = rear - q

    # Rounded junctions keep a single continuous pigment field across
    # the side boundaries and the front and rear of the belly.
    distance = smooth_minimum(
        g, lateral_distance, front_distance, 16.0
    )
    distance = smooth_minimum(
        g, distance, rear_distance, 16.0
    )

    if seated:
        distance = smooth_minimum(
            g, distance, -z - 17.0, 12.0
        )

    # Only soft tip relief and continuous fibre drift disturb the field.
    # No cell identifier or discrete feather-centre coordinate enters
    # the position of the belly boundary.
    soft_tips = feathers["face"] * 1.10
    soft_tips += feathers["rim"] * 0.54
    soft_tips -= feathers["shadow"] * 0.68
    soft_tips += (feathers["broad"] - 0.5) * 1.75
    soft_tips += (feathers["fibres"] - 0.5) * 0.56
    soft_tips += silk["strand"] * 0.65

    distance += soft_tips

    belly = g.ramp(
        distance, -half_transition, half_transition
    )

    warm_depth = g.ramp(a, 2.03, 2.88)
    warm_depth *= g.band(q, -66.0, 91.0, 30.0)

    if seated:
        warm_depth *= g.ramp(z, 20.0, -17.0)

    # The adjacent cinnamon also changes continuously, preventing
    # the underlying discrete flank colours from outlining the patch.
    continuous_cinnamon = g.mix(
        "cinnamon", "chestnut",
        warm_depth * 0.66
    )
    cinnamon_influence = g.ramp(
        distance, -half_transition - 13.0, -half_transition + 2.5
    )
    color = g.mix(color, continuous_cinnamon, cinnamon_influence)

    belly_color = g.mix(
        "chestnut", "belly",
        0.845 + (feathers["broad"] - 0.5) * 0.10
    )
    color = g.mix(color, belly_color, belly * 0.96)

    return color, belly


def body_material(seated):
    g = Graph("FloatingPlumage" if seated else "FlightPlumage")

    y, q, z = g.attr("bird_form")
    travel, sn, cs = g.attr("bird_flow")
    x, bill_boundary, seam = g.attr("bird_extra")
    along, across, scale = g.attr("bird_tract")

    angle = g.math("ARCTAN2", sn, cs)
    a = abs(angle)

    silk = silky_flow(g, travel, sn, cs, 12.8)
    broad = silk["broad"]
    strand = silk["strand"]
    fringe = silk["fringe"]

    feathers = feather_rows(g, along, across, 15.7)

    head = g.ramp(q, -115.0, -143.0)
    face_region = g.ramp(q, -127.0, -150.0)
    neck = g.band(q, -133.0, -91.0, 13.0)

    feather_tone = feathers["individual"] - 0.5
    feather_side = feathers["offset"]
    feather_along = feathers["longitudinal"]
    safe_scale = g.maximum(scale, 3.0)

    edge_variation = fringe * 1.80 + (broad - 0.5) * 1.67
    edge_variation += feathers["warp"] * 1.35
    edge_variation += feather_along * (1.65 - head * 0.94)

    qf = q - edge_variation

    af = a + (silk["sweep"] - 0.5) * 0.050
    af += strand * 0.038 + (silk["soft"] - 0.5) * 0.021
    af += feathers["warp"] * 0.021

    feather_angle = af - feather_side / safe_scale * 0.87
    feather_angle += feather_tone * 0.065
    feather_q = qf + feather_along * 7.85 + feather_tone * 2.15

    if seated:
        breast_depth = (43.0 - z) / 84.0
        breast_depth += feather_along * 0.065
        breast_depth -= feather_side * 0.052
        breast_depth += feather_tone * 0.070

        flank_depth = (feather_angle - 1.32) / 1.62
        depth = g.blend(
            breast_depth, flank_depth,
            g.ramp(q, -68.0, 22.0)
        )
        depth *= 0.91
    else:
        depth = (feather_angle - 1.18) / 1.80
        depth += feather_along * 0.019

    depth += (feathers["broad"] - 0.5) * 0.064
    depth += (feathers["shape"] - 0.5) * 0.037

    top_buff = g.mix(
        "pale_buff", "flank",
        0.30 + broad * 0.44
    )
    warm = g.mix(
        "buff", "breast",
        g.ramp(feather_q, 25.0, -80.0) * 0.69
    )

    color = g.mix(top_buff, warm, g.ramp(depth, 0.10, 0.58))
    color = g.mix(color, "warm_buff", g.ramp(depth, 0.40, 0.76) * 0.82)
    color = g.mix(color, "cinnamon", g.ramp(depth, 0.57, 0.98) * 0.95)

    underside = g.ramp(a, 2.03, 2.88)
    underside *= g.band(q, -66.0, 91.0, 30.0)

    if seated:
        underside *= g.ramp(z, 20.0, -17.0)

    color = g.mix(color, "chestnut", underside * 0.66)

    color, belly = belly_pigment(
        g, color, q, z, a, scale, feathers, silk, seated
    )

    back_width = 0.335 + 0.17 * g.ramp(qf, -70.0, 59.0)
    back = g.ramp(af - back_width, 0.115, -0.105)
    color = g.mix(color, "collar", back)

    rump_boundary = P["rump"] - 19.0 * g.ramp(af, 1.5, 2.95)
    rump_boundary -= 15.0 * g.ramp(af, 0.90, 0.15)
    rump = g.ramp(
        qf + feather_along * 3.0 - rump_boundary, -8.5, 8.5
    )
    color = g.mix(color, "rump", rump)

    shoulder_t = g.saturate((qf + 93.0) / 184.0)
    shoulder_lower = 1.34 - 0.42 * shoulder_t
    shoulder_lower += 0.18 * g.sin(shoulder_t * math.pi)

    if seated:
        shoulder_lower += 0.075

    shoulder = g.ramp(qf, -109.0, -87.0)
    shoulder *= g.ramp(qf, 110.0, 52.0)
    shoulder *= g.ramp(af, 0.185, 0.348)
    shoulder *= g.ramp(
        af - shoulder_lower - feather_side * 0.034,
        0.115, -0.105
    )

    mantle_white = g.mix(
        "ivory", "white_base",
        0.48 + feathers["broad"] * 0.45
    )

    # Preserve the white shoulder at its origin. A blue-black mantle
    # beneath the long feathers prevents exposed white slivers between
    # overlapping vanes farther down the back.
    if seated:
        dark_mantle = g.ramp(q, -58.0, -23.0)
    else:
        dark_mantle = g.ramp(q, -72.0, -32.0)

    dark_mantle *= g.ramp(q, 126.0, 91.0)

    mantle_under = g.mix(
        "collar", "navy",
        0.35 + 0.32 * feathers["broad"]
    )
    mantle_color = g.mix(
        mantle_white, mantle_under, dark_mantle
    )

    color = g.mix(color, mantle_color, shoulder)

    if seated:
        fold_rows = S["folded_body"]
        lower = fold_rows[0][2]

        for first, second in zip(fold_rows, fold_rows[1:]):
            lower += (second[2] - first[2]) * g.ramp(
                q, first[0], second[0]
            )

        contact_distance = af - lower
        contact = g.ramp(contact_distance, -0.065, 0.014)
        contact *= g.ramp(contact_distance, 0.145, 0.020)
        contact *= g.ramp(q, -65.0, -32.0)
        contact *= g.ramp(q, 130.0, 104.0)
        color = g.multiply(color, 1.0 - contact * 0.165)

    sy, sz, rx, rz = (
        P["spot_sitting"] if seated else P["spot_flight"]
    )

    spot_noise = g.noise(
        y * 0.27, z * 0.29, sn * 4.2 + 43.7, 1.30, 0.44
    )
    spot_u = (y - sy + strand * 0.67) / rx
    spot_v = (z - sz + (silk["sweep"] - 0.5) * 0.74) / rz

    spot_distance = g.sqrt(spot_u * spot_u + spot_v * spot_v)
    spot_distance += (spot_noise - 0.5) * 0.238
    spot_distance += strand * 0.086
    spot_distance += feathers["warp"] * 0.074
    spot_distance += feather_tone * 0.048
    spot_distance += feathers["rim"] * 0.050

    spot = g.ramp(spot_distance, 1.255, 0.705)
    spot *= g.ramp(af, 0.76, 1.18)
    spot *= g.ramp(af, 3.05, 2.68)
    color = g.mix(color, "black", spot)

    ey, ez, radius = S["eye"]
    zh = z - (S["head_offset"][1] if seated else 0.0)

    face_noise = g.noise(
        q * 0.137, zh * 0.154, sn * 3.7, 1.45, 0.44
    )
    face_q = q + (face_noise - 0.5) * 0.86 + strand * 0.53
    face_z = zh + fringe * 0.36

    crown = g.ramp(af, 1.68, 0.26)
    cheek = g.ramp(af, 1.34, 2.54)

    face_color = g.mix(
        "white_base", "cream",
        0.46 + crown * 0.34
    )
    face_color = g.mix(
        face_color, "white",
        crown * 0.20 + 0.095 * broad
    )
    face_color = g.mix(
        face_color, "cream_shade",
        cheek * 0.115 + (1.0 - broad) * 0.038
    )

    silver = g.ramp(qf, -163.0, -135.0)
    silver *= g.ramp(af, 0.54, 1.31)
    silver *= g.ramp(af, 3.05, 2.50)
    face_color = g.mix(face_color, "silver", silver * 0.53)

    green_noise = g.noise(
        q * 0.171, zh * 0.17, sn * 3.25, 1.40, 0.43
    )
    gx, gz, grx, grz = P["fore_green"]

    green_x = bill_boundary + 0.25 * (face_z - gz)
    green_x += (green_noise - 0.5) * 0.86

    green_y = face_z - 0.095 * bill_boundary
    green_y += strand * 0.43

    fore_green = g.ellipse(
        green_x, green_y,
        gx, gz, grx, grz, 0.94
    )
    fore_green *= g.ramp(af, 0.47, 0.88)
    fore_green *= g.ramp(bill_boundary, -1.0, 0.45)
    fore_green *= 0.28 + 0.18 * green_noise

    olive = g.mix(
        "green_light", "olive_faint",
        0.39 + 0.44 * green_noise
    )
    face_color = g.mix(face_color, olive, fore_green)

    nape, tuft_color, tuft_height = nape_tuft_material(
        g, q, sn, cs, strand, face_noise
    )
    face_color = g.mix(face_color, tuft_color, nape)

    ex, ezr = P["eye_patch"]
    eye_u = (face_q - ey) / ex
    eye_v = (face_z - ez) / ezr

    eye_distance = g.sqrt(eye_u * eye_u + eye_v * eye_v)
    eye_distance += (face_noise - 0.5) * 0.11 + strand * 0.047

    eye_patch = g.ramp(eye_distance, 1.29, 0.715)
    eye_patch *= g.ramp(af, 0.68, 1.06)
    face_color = g.mix(face_color, "black", eye_patch)

    chin_q, chin_length, chin_width = P["chin"]
    chin_u = (qf - chin_q) / chin_length
    chin_v = (math.pi - af) / chin_width
    # Narrow and shorten the rear end: no hook up the cheek when the neck bends.
    rear = g.ramp(qf, -170.0, -152.0)
    chin_u *= 1.0 + rear * 0.45
    chin_v *= 1.0 + rear * 0.70
    chin_distance = chin_u * chin_u + chin_v * chin_v

    chin = g.ramp(chin_distance, 1.27, 0.75)
    chin *= g.ramp(qf, -144.0, -154.0)
    face_color = g.mix(face_color, "throat", chin)

    c0, c1 = P["collar"]

    collar_front = c0 - 3.35 * g.ramp(af, 1.28, 2.63)
    collar_back = c1 + 6.5 * g.ramp(af, 1.80, 2.90)

    if seated:
        collar_front -= 1.20 * g.ramp(af, 1.25, 2.50)
        collar_back += 2.60 * g.ramp(af, 1.40, 2.70)

    into_collar = g.ramp(qf - collar_front, -3.55, 3.55)
    out_of_collar = g.ramp(qf - collar_back, -4.85, 4.85)
    collar = into_collar * (1.0 - out_of_collar)
    face_mask = 1.0 - into_collar

    collar_color = g.mix(
        "collar", "navy",
        g.ramp(af, 2.70, 0.30)
    )
    collar_color = g.mix(
        collar_color, "throat",
        g.ramp(af, 2.00, 3.00) * 0.46
    )

    throat_color = g.mix(face_color, collar_color, into_collar)
    color = g.mix(throat_color, color, out_of_collar)

    mantle = g.ramp(af, 1.59, 0.86)
    mantle *= g.ramp(q, -104.0, -67.0)
    mantle *= g.ramp(q, 145.0, 112.0)

    dark = g.maximum(back * (1.0 - shoulder), rump)
    dark = g.maximum(dark, collar)
    dark = g.maximum(dark, chin * face_mask)
    dark = g.maximum(dark, spot)
    dark = g.maximum(dark, belly)
    dark = g.maximum(dark, shoulder * dark_mantle)

    feather_visibility = 0.88 + 0.12 * mantle
    feather_visibility *= 1.0 - 0.82 * face_region
    feather_visibility *= 1.0 - 0.20 * neck
    feather_visibility *= 1.0 - 0.48 * eye_patch

    variation = 1.0 + strand * (0.105 - face_region * 0.033)
    variation += (broad - 0.5) * (0.053 - head * 0.017)
    variation += (silk["sweep"] - 0.5) * 0.029
    variation += (silk["soft"] - 0.5) * 0.032

    individual_value = (feathers["tone"] - 0.5) * 0.065
    individual_value -= feathers["shadow"] * (0.079 + dark * 0.043)
    individual_value += feathers["rim"] * (0.035 + dark * 0.031)
    individual_value += (feathers["fibres"] - 0.5) * 0.037

    variation += individual_value * feather_visibility
    color = g.multiply(color, variation)

    warm_edge = feathers["rim"] * dark * feather_visibility * 0.048
    color = g.mix(color, "tail_edge", warm_edge)

    tail = g.ramp(q, 135.0, 156.0)
    tail_index = (sn / 0.98 + 1.0) * S["tail_count"] * 0.5
    tail_along = (q - 132.0) / 93.0

    tv, th, te, ts = flight_feathers(
        g, tail_index, tail_along, 83.0
    )
    tail_color = g.mix(
        "tail", "tail_edge",
        te * 0.26 + ts * 0.092
    )
    tail_color = g.multiply(tail_color, tv)
    color = g.mix(color, tail_color, tail)

    relief = 0.91 + mantle * 0.08
    relief *= 1.0 - head * 0.81
    relief *= 1.0 - neck * 0.17
    relief *= 1.0 - shoulder * 0.18
    relief *= 1.0 - eye_patch * 0.58

    height = silk["height"]
    height += (feathers["height"] - 0.50) * relief
    height += tuft_height * nape * face_mask
    height = g.blend(height, th, tail)

    roughness = 0.827 + strand * 0.044
    roughness += (broad - 0.5) * 0.035
    roughness += feather_tone * 0.019 * feather_visibility
    roughness -= collar * 0.111
    roughness -= tail * 0.054
    roughness = g.maximum(0.70, g.minimum(0.89, roughness))

    bill_color, bill_roughness, bill_height = bill_surface_material(
        g, q, x, seam, sn, cs, bill_boundary
    )

    bill_edge = bill_boundary + (face_noise - 0.5) * 0.71
    bill_edge += strand * 0.43
    bill_mask = g.ramp(bill_edge, 1.13, -0.97)

    color = g.mix(color, bill_color, bill_mask)
    roughness = g.blend(roughness, bill_roughness, bill_mask)
    height = g.blend(height, bill_height, bill_mask)

    return g.finish(color, roughness, height, 0.43, 0.00069)


# ---------------------------------------------------------------------------
# Spread wing plumage.
# ---------------------------------------------------------------------------

def wing_material():
    g = Graph("SpreadWingPlumage")

    s, t, orientation = g.attr("bird_form")
    x, y, chord = g.attr("bird_flow")
    side, thickness, distal = g.attr("bird_extra")
    leading_u, leading_v, chord_length = g.attr("bird_tract")

    upper = g.ramp(orientation, -0.32, 0.32)

    drift = g.noise(
        s * 0.39, t * 2.65,
        side * 0.22 + 53.1, 1.40, 0.44
    )

    along = t * (4.95 + distal * 0.92)
    along += 0.25 * g.sin(s * 0.61)
    along += distal * 0.31
    across = s * 1.33 - t * (0.39 + distal * 0.63)

    cover = feather_rows(g, along, across, 27.6)

    little = feather_rows(
        g,
        leading_u * 0.96 + leading_v * 0.11,
        leading_v - leading_u * 0.14,
        37.2
    )

    marginal = g.ramp(t, 0.39, 0.105)
    marginal *= g.ramp(s, 10.25, 7.55)
    marginal = g.maximum(
        marginal,
        g.ramp(s, 2.80, 0.35) * g.ramp(t, 0.61, 0.21)
    )

    warp_t = cover["warp"] * 0.045 + (drift - 0.5) * 0.022
    tc = t - warp_t

    vane_index = s + (1.0 - t) * 0.071 * g.sin(s * 1.31)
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
        "navy", "speculum",
        g.ramp(t, 0.47, 0.85)
    )
    secondary = g.mix(
        secondary, "blue_edge",
        edge * 0.33 + shaft * 0.14
    )

    white_boundary = P["white_edge"]
    white_boundary += 0.010 * g.sin(vane_index * TAU)
    white_boundary += (drift - 0.5) * 0.014

    white_edge = g.ramp(tc - white_boundary, -0.023, 0.023)
    secondary = g.mix(secondary, "white_base", white_edge)

    primary = g.mix(
        "primary", "primary_tip",
        g.ramp(t, 0.54, 0.99)
    )
    primary = g.mix(
        primary, "primary_edge",
        edge * 0.32 + shaft * 0.135
    )

    upper_vanes = g.mix(secondary, primary, quill_hand)
    upper_vanes = g.multiply(upper_vanes, value)

    lower_vanes = g.mix(
        "underwing", "under_tip",
        g.ramp(t + quill_hand * 0.18, 0.55, 1.08)
    )
    lower_vanes = g.multiply(lower_vanes, 0.23 + value * 0.77)
    vanes = g.mix(lower_vanes, upper_vanes, upper)

    forewing = g.mix(
        "white_base", "white",
        0.20 + 0.43 * cover["broad"]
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
    terminal_length = g.hash(terminal_row, 43.2, 6.7)
    terminal_curve = g.hash(terminal_row, 19.7, 5.2)

    terminal_cap = 0.26 + terminal_length * 0.32
    terminal_cap -= (
        terminal_local * terminal_local *
        (1.15 + terminal_curve * 0.85)
    )
    terminal_fade = g.ramp(abs(terminal_local), 0.50, 0.33)

    distal_boundary = 9.18 - 1.38 * t - 0.84 * t * t
    distal_boundary += terminal_cap * terminal_fade
    distal_boundary += 0.15 * g.sin(t * 7.85 + 0.47)
    distal_boundary += cover["warp"] * 0.265

    cover_hand = g.ramp(
        s - distal_boundary, -0.175, 0.185
    )
    # No thread of white where the last cover row meets the vanes.
    cover_hand = g.maximum(
        cover_hand,
        g.ramp(t, 0.375, 0.42) * g.ramp(s, 8.15, 8.45)
    )

    cover_color = g.mix(under_cover, forewing, upper)

    hand_cover = g.mix(
        "primary", "primary_tip",
        g.ramp(s, 9.15, 13.90) * 0.56
    )
    hand_cover = g.mix(
        hand_cover, "primary_edge",
        edge * 0.21 + shaft * 0.105
    )

    cover_color = g.mix(cover_color, hand_cover, cover_hand * upper)
    cover_color = g.mix(
        cover_color, "white_shade",
        cover_hand * (1.0 - upper) * 0.69
    )

    white_cover = (1.0 - cover_hand) * upper

    cover_value = 1.0 + (cover["tone"] - 0.5) * 0.076
    cover_value += (cover["fibres"] - 0.5) * 0.047
    cover_value -= cover["shadow"] * (0.106 - 0.038 * white_cover)
    cover_value += cover["rim"] * (0.044 - 0.016 * white_cover)

    little_value = 1.0 + (little["tone"] - 0.5) * 0.063
    little_value += (little["fibres"] - 0.5) * 0.043
    little_value -= little["shadow"] * 0.073
    little_value += little["rim"] * 0.031

    cover_value = g.blend(cover_value, little_value, marginal)
    cover_color = g.multiply(cover_color, cover_value)

    boundary = P["speculum"] + 0.092 * (1.0 - upper)
    boundary -= 0.19 * g.ramp(s, 7.9, 13.8)
    boundary += 0.027 * g.sin(s * 0.72)
    boundary += (cover["face"] - 0.35) * 0.026

    cover_mask = g.ramp(tc - boundary, 0.032, -0.032)
    cover_mask = g.maximum(cover_mask, g.ramp(s, 0.45, -0.75))

    contact = g.band(tc - boundary, -0.010, 0.054, 0.027)
    contact *= g.ramp(s, -0.55, 0.80)

    color = g.mix(vanes, cover_color, cover_mask)
    color = g.multiply(color, 1.0 - contact * 0.090)

    cover_height = 0.50 + (
        cover["height"] - 0.50
    ) * (0.72 - white_cover * 0.31)

    little_height = 0.50 + (little["height"] - 0.50) * 0.68
    cover_height = g.blend(cover_height, little_height, marginal)

    height = g.blend(vane_height, cover_height, cover_mask)
    height -= contact * 0.038

    roughness = 0.755 + cover_mask * 0.076
    roughness += (cover["tone"] - 0.5) * 0.036
    roughness -= upper * (1.0 - quill_hand) * (1.0 - cover_mask) * 0.042
    roughness = g.maximum(0.70, g.minimum(0.89, roughness))

    return g.finish(color, roughness, height, 0.37, 0.00059)


# ---------------------------------------------------------------------------
# Folded wing pigmentation.
# A single white speculum patch lies within the dark blue-black wing.
# ---------------------------------------------------------------------------

def folded_wing_material():
    g = Graph("FoldedWingAndCoverts")

    q, t, orientation = g.attr("bird_form")
    across, y, z = g.attr("bird_flow")
    side, depth, station = g.attr("bird_extra")
    tract_u, tract_v, width = g.attr("bird_tract")

    u = (q + 66.0) / 270.0
    upper = g.ramp(orientation, -0.42, 0.45)

    drift = g.noise(
        u * 3.45, t * 4.85,
        side * 0.71 + 39.5, 1.50, 0.44
    )

    quill_index = (t + 0.082 * u) * 7.35
    quill_index += 0.38 * g.sin(u * 2.5)
    quill_index += (drift - 0.5) * 0.075

    value, vane_height, edge, shaft = flight_feathers(
        g, quill_index, u, 67.2
    )

    cover = feather_rows(
        g,
        tract_u * 0.78 + t * 0.63,
        tract_v * 0.95 - u * 0.64,
        46.2
    )

    tc = t + cover["warp"] * 0.033
    uc = u + (drift - 0.5) * 0.025

    # Keep the original feather tracts and their normal response.
    cover_boundary = uc + 0.176 * tc
    cover_boundary -= cover["warp"] * 0.055
    cover_boundary -= cover["face"] * 0.020

    cover_mask = g.ramp(cover_boundary, 0.495, 0.305)
    cover_mask = g.maximum(cover_mask, g.ramp(u, 0.18, 0.045))

    cover_color = g.mix(
        "folded_dark", "folded_blue",
        0.23 + cover["broad"] * 0.57
    )

    cover_value = 1.0 + (cover["tone"] - 0.5) * 0.076
    cover_value += (cover["fibres"] - 0.5) * 0.047
    cover_value -= cover["shadow"] * 0.093
    cover_value += cover["rim"] * 0.043

    cover_color = g.multiply(cover_color, cover_value)

    quills = g.mix(
        "navy", "folded_blue",
        0.16 + 0.38 * drift
    )

    # Restrained differences between flight feathers retain the vane
    # structure without adding pale parallel markings to the folded wing.
    quills = g.multiply(quills, 0.48 + value * 0.52)

    distal = g.ramp(u, 0.66, 0.94)
    primary = g.mix(
        "primary", "primary_tip",
        g.ramp(u, 0.61, 0.96)
    )
    primary = g.multiply(primary, 0.42 + value * 0.58)
    quills = g.mix(quills, primary, distal * 0.84)

    color = g.mix(quills, cover_color, cover_mask)

    # One connected white patch, broadest near the exposed secondaries.
    patch_q, patch_t, patch_length, patch_width = P["folded_patch"]

    pu = (q - patch_q) / patch_length
    centre = patch_t - 0.039 * pu - 0.037 * pu * pu

    pv = (t - centre) / patch_width
    patch_distance = pu * pu + pv * pv
    patch_distance += (drift - 0.5) * 0.075
    patch_distance += (cover["fibres"] - 0.5) * 0.027
    patch_distance += cover["rim"] * 0.022

    patch = g.ramp(patch_distance, 1.15, 0.83)
    patch *= g.ramp(orientation, -0.05, 0.46)

    patch_color = g.mix(
        "ivory", "white_base",
        0.64 + cover["broad"] * 0.30
    )
    patch_color = g.multiply(
        patch_color,
        0.65 + cover_value * 0.35
    )
    color = g.mix(color, patch_color, patch)

    lip = g.ramp(t, 0.91, 1.0)
    shade = 1.0 - lip * 0.123
    shade -= (1.0 - upper) * 0.225

    cross_shadow = g.ramp(u, 0.76, 0.94)
    cross_shadow *= g.ramp(t, 0.45, 0.0)
    cross_shadow *= g.ramp(side, 0.0, -1.0)
    shade -= cross_shadow * 0.15

    plume_shadow = g.ramp(tc, 0.56, 0.95)
    plume_shadow *= g.band(uc, 0.23, 0.57, 0.16)
    shade -= plume_shadow * 0.075
    color = g.multiply(color, shade)

    cover_height = 0.50 + (cover["height"] - 0.50) * 0.73
    height = g.blend(vane_height, cover_height, cover_mask)
    height -= lip * 0.034

    roughness = 0.751 + cover_mask * 0.073
    roughness += (cover["tone"] - 0.5) * 0.036
    roughness += (1.0 - upper) * 0.035
    roughness = g.maximum(0.70, g.minimum(0.89, roughness))

    return g.finish(color, roughness, height, 0.37, 0.00059)


# ---------------------------------------------------------------------------
# Physical centre curves for the long scapular feathers.
#
# Each mirrored pair receives a material containing its own continuous
# centreline and transverse frame. All colour boundaries are evaluated
# from Cartesian positions in millimetres.
#
# Mesh topology, feather placement and silhouette remain unchanged.
# ---------------------------------------------------------------------------

def plume_control_points(rows, seated, index):
    definitions = S["sitting_plumes"] if seated else S["flight_plumes"]
    definition = definitions[index]
    count = definition[-1]

    layer = 0.27 * (len(definitions) - 1 - index)
    stations = (0.0,) + S["plume_sections"][count] + (1.0,)
    samples = []

    for u in stations:
        points = []

        for across, ridge in (
            (-1.0, 0.56),
            (0.0, 1.00),
            (1.0, 0.86),
        ):
            p, normal, tangent, depth, burial, span, emergence = (
                plume_position(rows, seated, definition, u, across)
            )

            if u == 0.0:
                p -= normal * (burial + 0.85)
            elif u == 1.0:
                p += normal * (
                    S["plume_clearance"] + depth * 0.76 + layer
                )
            else:
                clearance = S["plume_clearance"] * emergence
                clearance += 0.37 * math.sin(math.pi * u)
                offset = clearance + ridge * depth + layer - burial
                p += normal * offset

            points.append(p)

        samples.append((u, points[0], points[1], points[2]))

    return samples


def curve_derivatives(parameters, values, monotone=False):
    count = len(parameters)
    derivatives = []

    for i in range(count):
        if i == 0:
            slope = (
                (values[1] - values[0]) /
                (parameters[1] - parameters[0])
            )
        elif i == count - 1:
            slope = (
                (values[-1] - values[-2]) /
                (parameters[-1] - parameters[-2])
            )
        else:
            ha = parameters[i] - parameters[i - 1]
            hb = parameters[i + 1] - parameters[i]
            sa = (values[i] - values[i - 1]) / ha
            sb = (values[i + 1] - values[i]) / hb

            if monotone:
                if sa * sb <= 0.0:
                    slope = 0.0
                else:
                    wa = 2.0 * hb + ha
                    wb = hb + 2.0 * ha
                    slope = (wa + wb) / (wa / sa + wb / sb)
            else:
                slope = (sa * hb + sb * ha) / (ha + hb)

        derivatives.append(slope)

    return derivatives


def plume_curve_data(seated, index):
    rows = profile_rows(seated)
    samples = plume_control_points(rows, seated, index)

    centres = [p[2].copy() for p in samples]

    # The shaft's overall direction supplies a stable physical
    # longitudinal coordinate for the entire curved feather.
    axis = safe_unit(centres[-1] - centres[0], (0.0, 1.0, 0.0))
    origin = centres[0].copy()

    parameters = [(p - origin).dot(axis) for p in centres]

    if any(
        b <= a + 0.10
        for a, b in zip(parameters, parameters[1:])
    ):
        axis = V((0.0, 1.0, 0.0))
        parameters = [(p - origin).dot(axis) for p in centres]

    assert all(
        b > a for a, b in zip(parameters, parameters[1:])
    )

    centre_slopes = curve_derivatives(parameters, centres)

    frames = []
    widths = []

    for i, (u, inner, centre, outer) in enumerate(samples):
        tangent = safe_unit(
            centre_slopes[i], (0.0, 1.0, 0.0)
        )

        if i == 0:
            transverse = samples[1][3] - samples[1][1]
        elif i == len(samples) - 1:
            transverse = samples[-2][3] - samples[-2][1]
        else:
            transverse = outer - inner

        transverse -= tangent * transverse.dot(tangent)
        transverse = safe_unit(transverse, (1.0, 0.0, 0.0))

        if frames and transverse.dot(frames[-1]) < 0.0:
            transverse.negate()

        frames.append(transverse)

        inner_width = max(0.0, (centre - inner).dot(transverse))
        outer_width = max(0.0, (outer - centre).dot(transverse))

        # The colour boundary is measured from the inner geometric
        # margin toward the outer vane in real millimetres.
        total_width = inner_width + outer_width

        if i == 0 or i == len(samples) - 1:
            inner_width = 0.0
            total_width = 0.0

        widths.append((inner_width, total_width))

    # Constant frame orientation at the poles avoids a frame reversal
    # as the physical vanes meet at their pointed ends.
    frames[0] = frames[1].copy()
    frames[-1] = frames[-2].copy()

    # Fit widths and longitudinal progress together as a vector curve.
    dimensions = [
        V((w[0], w[1], samples[i][0]))
        for i, w in enumerate(widths)
    ]

    dimension_slopes = [V((0.0, 0.0, 0.0)) for _ in dimensions]

    for component in range(3):
        values = [v[component] for v in dimensions]
        slopes = curve_derivatives(
            parameters, values, monotone=True
        )

        for i, slope in enumerate(slopes):
            dimension_slopes[i][component] = slope

    frame_slopes = curve_derivatives(parameters, frames)

    return {
        "axis": axis,
        "origin": origin,
        "parameters": parameters,
        "centres": centres,
        "centre_slopes": centre_slopes,
        "frames": frames,
        "frame_slopes": frame_slopes,
        "dimensions": dimensions,
        "dimension_slopes": dimension_slopes,
    }


def hermite_basis(g, coordinate, parameters):
    # Each segment contributes its accumulated change. Outside its
    # interval the contribution is constant, giving a continuous
    # first derivative at every interior knot.
    result = []

    for a, b in zip(parameters, parameters[1:]):
        length = b - a
        t = g.saturate((coordinate - a) / length)
        t2 = t * t
        t3 = t2 * t

        h01 = 3.0 * t2 - 2.0 * t3
        h10 = (t3 - 2.0 * t2 + t) * length
        h11 = (t3 - t2) * length

        result.append((h01, h10, h11))

    return result


def hermite_vector_field(g, basis, points, slopes):
    result = tuple(points[0])

    for i, (h01, h10, h11) in enumerate(basis):
        change = tuple(points[i + 1] - points[i])
        start_slope = tuple(slopes[i])
        end_slope = tuple(slopes[i + 1])

        delta = g.vscale(change, h01)
        delta = g.vadd(delta, g.vscale(start_slope, h10))
        delta = g.vadd(delta, g.vscale(end_slope, h11))

        result = g.vadd(result, delta)

    return result


def scapular_material(seated, index):
    name = (
        "FloatingScapular" if seated else "FlightScapular"
    ) + "_%02d" % (index + 1)

    g = Graph(name)
    data = plume_curve_data(seated, index)

    x, y, z = g.attr("bird_space")
    source_u, transverse, orientation = g.attr("bird_form")
    source_index, station, side = g.attr("bird_flow")
    source_width, offset, pose = g.attr("bird_extra")

    # Reflection is applied only to the coordinate system. Both sides
    # share exactly the same physical pigment width and curve.
    position = g.vector(abs(x), y, z)
    relative = g.vsub(position, tuple(data["origin"]))
    coordinate = g.vdot(relative, tuple(data["axis"]))

    basis = hermite_basis(g, coordinate, data["parameters"])

    centre = hermite_vector_field(
        g, basis,
        data["centres"], data["centre_slopes"]
    )
    frame = hermite_vector_field(
        g, basis,
        data["frames"], data["frame_slopes"]
    )
    frame = g.normalize(frame)

    dimensions = hermite_vector_field(
        g, basis,
        data["dimensions"], data["dimension_slopes"]
    )
    inner_width, total_width, u = g.separate(dimensions)

    u = g.saturate(u)
    inner_width = g.maximum(0.0, inner_width)
    total_width = g.maximum(0.0, total_width)

    # Signed physical distance across the smooth object-space shaft.
    # This field contains no quantization, cell selection, index lookup,
    # noise threshold or normalized transverse mesh attribute.
    delta = g.vsub(position, centre)
    signed_distance = g.vdot(delta, frame)
    distance_from_inner = signed_distance + inner_width

    minimum_white, maximum_white = P["scapular_white_width"]
    white_fraction = P["scapular_white_fraction"]

    fraction_width = total_width * white_fraction

    # A smooth lower-width shoulder allows the exposed portions to
    # carry a 3-5 mm white vane while retaining a pointed termination.
    target_width = g.blend(
        fraction_width,
        g.maximum(minimum_white, fraction_width),
        g.ramp(total_width, 5.0, 9.0)
    )
    target_width = g.minimum(maximum_white, target_width)
    target_width = g.minimum(target_width, total_width * 0.40)

    taper_start, taper_end = P["scapular_tip_taper"]
    taper = 1.0 - g.ramp(u, taper_start, taper_end)
    white_width = target_width * (0.70 + 0.30 * taper)

    # A single smooth transition with 0.84 mm total physical width.
    # Pigment noise is applied after this calculation and cannot
    # introduce separate islands along the border.
    half_border = 0.5 * P["scapular_border"]
    border_distance = distance_from_inner - white_width

    white_vane = g.ramp(
        border_distance, half_border, -half_border
    )

    white_vane *= g.ramp(u, 0.035, 0.155)
    white_vane *= g.ramp(u, 0.993, 0.930)
    white_vane *= g.ramp(total_width, 0.22, 1.25)

    black_vane = 1.0 - white_vane

    # Fine tonal variations are independent of the vane boundary.
    upper = g.ramp(orientation, -0.60, 0.65)
    seed = float(index) * 7.7 + side * 0.41

    v = transverse / g.maximum(source_width, 0.035)

    broad = g.noise(
        source_u * 2.45, v * 0.88, seed + 8.2, 1.30, 0.43
    )
    grain = g.noise(
        source_u * 5.10, v * 3.05, seed + 3.3, 1.15, 0.41
    )

    pale = g.mix(
        "white_base", "white",
        0.23 + 0.37 * broad
    )
    dark = g.mix(
        "navy", "speculum",
        0.11 + 0.32 * broad
    )

    color = g.mix(dark, pale, white_vane)

    # The pale shaft follows the same centre curve in the dark vane.
    # Its physical width remains independent of triangle aspect ratio.
    shaft_centre = total_width * (0.146 - 0.043 * u)
    shaft_distance = abs(signed_distance - shaft_centre)
    shaft_radius = P["scapular_shaft_width"] * 0.5

    shaft = g.ramp(
        shaft_distance,
        shaft_radius + 0.21,
        shaft_radius * 0.17
    )
    shaft *= g.ramp(u, 0.115, 0.260)
    shaft *= g.ramp(u, 0.985, 0.855)
    shaft *= g.ramp(total_width, 0.70, 3.0)
    shaft *= black_vane

    edge = g.ramp(abs(v), 0.72, 0.995)
    lower_edge = g.ramp(v, 0.72, 0.995)

    barb = g.noise(
        source_u * 6.55 + abs(v) * 1.72,
        v * 1.93 + source_u * 0.63,
        seed + 25.2, 1.10, 0.42
    )

    value = 1.0 + (grain - 0.5) * 0.053
    value += (barb - 0.5) * 0.047
    value += (broad - 0.5) * 0.033
    value -= edge * 0.042 + lower_edge * 0.029
    value -= (1.0 - upper) * 0.205

    color = g.multiply(color, value)
    color = g.mix(color, "shaft", shaft * 0.0)

    # Preserve the existing fine feather relief and roughness.
    original_split = 0.026 * g.sin(
        float(index) * 1.53 + source_u * 2.85
    )
    original_split += 0.018 * g.sin(source_u * math.pi)

    original_distance = transverse - original_split * source_width
    original_boundary = 0.047 + 0.021 * source_width

    original_dark = g.ramp(
        original_distance / original_boundary, -1.0, 1.0
    )
    original_dark *= g.ramp(source_u, 0.035, 0.160)

    original_shaft_centre = original_split + 0.315 - 0.105 * source_u
    original_shaft_coordinate = (
        transverse - original_shaft_centre * source_width
    )

    original_shaft = g.ramp(
        abs(original_shaft_coordinate) / original_boundary,
        1.45, 0.20
    )
    original_shaft *= g.ramp(source_u, 0.115, 0.260)
    original_shaft *= g.ramp(source_u, 0.985, 0.855)
    original_shaft *= g.ramp(source_width, 0.035, 0.19)
    original_shaft *= original_dark

    height = 0.50 + (grain - 0.5) * 0.047
    height += (barb - 0.5) * 0.042
    height += original_shaft * 0.080
    height -= edge * 0.036

    roughness = 0.806 - original_dark * 0.091
    roughness += (grain - 0.5) * 0.026
    roughness += (1.0 - upper) * 0.042
    roughness = g.maximum(0.70, g.minimum(0.87, roughness))

    return g.finish(color, roughness, height, 0.29, 0.00043)


def eye_material():
    g = Graph("WetChestnutEye")

    u, v, height = g.attr("bird_form")
    radius = g.sqrt(u * u + v * v)

    iris_tone = g.noise(
        u * 2.35, v * 2.35, 5.7, 1.05, 0.38
    )

    iris = g.mix(
        "iris_inner", "iris",
        g.ramp(radius, 0.50, 0.79)
    )
    iris = g.multiply(iris, 0.94 + iris_tone * 0.115)

    color = g.mix(
        "pupil", iris,
        g.ramp(radius, 0.51, 0.69)
    )
    color = g.mix(
        color, "eye_rim",
        g.ramp(radius, 0.825, 0.975)
    )

    roughness = 0.092 + g.ramp(radius, 0.81, 1.0) * 0.145
    roughness += (iris_tone - 0.5) * 0.009

    return g.finish(color, roughness)


def feet_material():
    g = Graph("TuckedFeet")
    x, t, z = g.attr("bird_form")

    tone = g.noise(
        x * 1.55, t * 4.35, z * 1.40, 1.3, 0.44
    )
    color = g.mix("feet", "foot_edge", tone * 0.61)
    return g.finish(color, 0.73, tone, 0.085, 0.00017)


def make_materials():
    MATERIALS["flight"] = body_material(False)
    MATERIALS["seated"] = body_material(True)
    MATERIALS["wing"] = wing_material()
    MATERIALS["folded"] = folded_wing_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["feet"] = feet_material()

    for seated in (False, True):
        definitions = (
            S["sitting_plumes"] if seated else S["flight_plumes"]
        )

        for index in range(len(definitions)):
            key = plume_material_key(seated, index)
            MATERIALS[key] = scapular_material(seated, index)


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
            "bird_form", "bird_flow", "bird_extra",
            "bird_tract", "bird_space"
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
            assert principled[0].inputs["Metallic"].default_value == 0.0

    assert total <= S["triangle_limit"], (
        "Triangle budget exceeded: %d" % total
    )

    assert len(objects) == 4

    sx, sy, sz = S["shoulder"]
    expected_left = V((sx * U, sy * U, sz * U))
    expected_right = V((-sx * U, sy * U, sz * U))
    expected_sitting = V((0.0, 0.0, -S["separation"]))

    assert bird.location.length < 0.000001
    assert (left.location - expected_left).length < 0.000001
    assert (right.location - expected_right).length < 0.000001
    assert (afloat.location - expected_sitting).length < 0.000001

    body_y = [v.co.y for v in bird.data.vertices]

    assert abs(min(body_y) + S["length"] * U * 0.5) < 0.000001
    assert abs(max(body_y) - S["length"] * U * 0.5) < 0.000001

    left_tip = max(v.co.x for v in left.data.vertices) + left.location.x
    right_tip = min(v.co.x for v in right.data.vertices) + right.location.x

    assert abs(left_tip - right_tip - S["span"] * U) < 0.000001

    left_root = min(v.co.x for v in left.data.vertices)
    right_root = max(v.co.x for v in right.data.vertices)

    assert left_root <= -0.020
    assert right_root >= 0.020

    waterline_belly = min(v.co.z for v in afloat.data.vertices)
    sitting_crown = max(v.co.z for v in afloat.data.vertices)

    assert abs(waterline_belly + 0.050) < 0.002
    assert abs(sitting_crown - 0.1825) < 0.003

    return objects


build()
