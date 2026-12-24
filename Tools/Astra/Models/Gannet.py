import bpy
import bmesh
import mathutils
import math
import random

# All dimensions are in metres. Positive X is the bird's left.
# The sitting measurements are relative to the waterline.
GANNET = {
    "name": "Gannet",
    "seed": 731905,
    "shoulder": (0.065, -0.080, 0.035),
    "sitting_origin": (0.0, 0.0, -0.900),
    "bill_base": (0.0, -0.365, 0.014),
    "sitting_bill_base": (0.0, -0.326, 0.295),
    "sitting_head_pitch": 0.115,
    "bill_tip": (-0.100, -0.0155),

    # Distance aft of feather junction, half-width, centre height, half-depth.
    "bill": [
        (-0.096, 0.0018, -0.0130, 0.0020),
        (-0.085, 0.0047, -0.0090, 0.0050),
        (-0.063, 0.0082, -0.0058, 0.0090),
        (-0.039, 0.0115, -0.0030, 0.0130),
        (-0.016, 0.0146, -0.0010, 0.0178),
    ],
    "head": [
        (0.000, 0.0166, 0.0000, 0.0210),
        (0.011, 0.0211, 0.0024, 0.0253),
        (0.022, 0.0251, 0.0042, 0.0291),
        (0.031, 0.0278, 0.0055, 0.0314),
        (0.042, 0.0300, 0.0064, 0.0333),
        (0.055, 0.0312, 0.0067, 0.0342),
    ],
    "flight_body": [
        (0.069, 0.0315, 0.0060, 0.0343),
        (0.085, 0.0308, 0.0045, 0.0334),
        (0.102, 0.0303, 0.0027, 0.0328),
        (0.119, 0.0305, 0.0008, 0.0329),
        (0.136, 0.0318, -0.0012, 0.0342),
        (0.153, 0.0345, -0.0030, 0.0369),
        (0.170, 0.0380, -0.0045, 0.0405),
        (0.187, 0.0422, -0.0060, 0.0450),
        (0.204, 0.0474, -0.0073, 0.0505),
        (0.221, 0.0539, -0.0084, 0.0560),
        (0.238, 0.0605, -0.0091, 0.0614),
        (0.255, 0.0672, -0.0097, 0.0660),
        (0.271, 0.0725, -0.0100, 0.0700),
        (0.285, 0.0757, -0.0104, 0.0722),
        (0.302, 0.0775, -0.0109, 0.0730),
        (0.320, 0.0774, -0.0116, 0.0735),
        (0.346, 0.0755, -0.0124, 0.0725),
        (0.380, 0.0715, -0.0132, 0.0690),
        (0.418, 0.0665, -0.0130, 0.0637),
        (0.458, 0.0607, -0.0120, 0.0568),
        (0.500, 0.0545, -0.0101, 0.0482),
        (0.540, 0.0490, -0.0080, 0.0387),
        (0.574, 0.0450, -0.0068, 0.0285),
        (0.600, 0.0428, -0.0062, 0.0198),
        (0.617, 0.0425, -0.0058, 0.0144),
        (0.630, 0.0429, -0.0055, 0.0104),
    ],

    # Anatomical distance, half-width, dorsal Y/Z, ventral Y/Z.
    "sitting_body": [
        (0.069, 0.0317, -0.261, 0.3390, -0.259, 0.2645),
        (0.083, 0.0324, -0.245, 0.3350, -0.253, 0.2540),
        (0.099, 0.0332, -0.230, 0.3280, -0.250, 0.2410),
        (0.115, 0.0343, -0.217, 0.3160, -0.250, 0.2260),
        (0.131, 0.0355, -0.208, 0.3010, -0.256, 0.2100),
        (0.147, 0.0370, -0.202, 0.2850, -0.265, 0.1950),
        (0.163, 0.0390, -0.198, 0.2680, -0.274, 0.1810),
        (0.179, 0.0420, -0.194, 0.2510, -0.283, 0.1670),
        (0.195, 0.0454, -0.189, 0.2350, -0.291, 0.1520),
        (0.211, 0.0491, -0.183, 0.2190, -0.297, 0.1360),
        (0.227, 0.0535, -0.176, 0.2040, -0.301, 0.1190),
        (0.243, 0.0586, -0.168, 0.1905, -0.303, 0.1015),
        (0.259, 0.0643, -0.158, 0.1785, -0.302, 0.0835),
        (0.275, 0.0707, -0.146, 0.1680, -0.299, 0.0655),
        (0.291, 0.0770, -0.132, 0.1600, -0.293, 0.0475),
        (0.307, 0.0828, -0.116, 0.1540, -0.283, 0.0300),
        (0.341, 0.0898, -0.084, 0.1505, -0.256, 0.0010),
        (0.381, 0.0957, -0.046, 0.1500, -0.217, -0.0240),
        (0.431, 0.0994, 0.002, 0.1500, -0.166, -0.0420),
        (0.483, 0.1000, 0.055, 0.1490, -0.103, -0.0500),
        (0.538, 0.0968, 0.108, 0.1455, -0.031, -0.0480),
        (0.593, 0.0910, 0.159, 0.1415, 0.041, -0.0350),
        (0.646, 0.0820, 0.205, 0.1375, 0.111, -0.0110),
        (0.694, 0.0718, 0.242, 0.1350, 0.176, 0.0210),
        (0.734, 0.0618, 0.269, 0.1345, 0.229, 0.0550),
        (0.766, 0.0549, 0.290, 0.1375, 0.268, 0.0840),
        (0.790, 0.0490, 0.305, 0.1410, 0.296, 0.1060),
        (0.808, 0.0454, 0.318, 0.1450, 0.318, 0.1210),
    ],
    "head_segments": 20,
    "body_segments": 16,
    "bill_segments": 12,
    "head_flattening": 0.115,
    "shoulder_fullness": 0.0072,
    "shoulder_length": 0.068,
    "shoulder_height": 0.032,
    "shoulder_lift": 0.0035,

    "eye": {
        "distance": 0.0277,
        "z_offset": -0.0017,
        "segments": 14,
        "rings": [
            (0.00705, -0.00063),
            (0.00642, 0.00017),
            (0.00465, 0.00069),
            (0.00212, 0.00104),
        ],
        "height": 0.00117,
        "inner_depth": 0.0028,
        "iris_radius": 0.00478,
        "pupil_radius": 0.00235,
        "blue_radius": 0.00591,
        "pupil_forward": 0.00042,
        "pupil_down": 0.00019,
    },

    "tail": {
        # Half-outline. Each inset is the division between two rectrices.
        "outline": [
            (0.0000, 0.0000),
            (0.0036, 0.0003),
            (0.0076, 0.0058),
            (0.0088, 0.0205),
            (0.0160, 0.0194),
            (0.0176, 0.0396),
            (0.0250, 0.0385),
            (0.0267, 0.0630),
            (0.0343, 0.0617),
            (0.0360, 0.0870),
            (0.0445, 0.1080),
        ],
        "flying": {
            "start_y": 0.306,
            "tip_y": 0.465,
            "start_z": 0.0095,
            "tip_z": 0.0125,
            "radius": 0.0063,
            "start_s": 0.671,
            "width": 1.0,
        },
        "sitting": {
            "start_y": 0.354,
            "tip_y": 0.500,
            "start_z": 0.1430,
            "tip_z": 0.1840,
            "radius": 0.0072,
            "start_s": 0.844,
            "width": 1.04,
        },
        "edge_radius": 0.00085,
        "crown": 0.0022,
    },

    "foot": {
        # Medial edge, heel, outer toe and intervening webbing.
        "outline": [
            (0.0090, 0.1740),
            (0.0140, 0.1660),
            (0.0210, 0.1780),
            (0.0250, 0.2130),
            (0.0310, 0.2460),
            (0.0260, 0.2400),
            (0.0230, 0.2650),
            (0.0180, 0.2520),
            (0.0130, 0.2740),
            (0.0110, 0.2460),
            (0.0060, 0.2540),
            (0.0080, 0.2200),
        ],
        "thickness": 0.0028,
        "base_z": -0.0322,
        "slope": 0.295,
    },

    "wing": {
        "root_pole": (0.0190, -0.0770, 0.0320),
        "tip": (0.8750, 0.0210, 0.0320),
        # Leading X/Y, trailing X/Y, leading height, thickness, camber.
        # The oblique outer sections form the five tapered primary tips.
        "stations": [
            (0.025, -0.1010, 0.025, -0.0530, 0.0320, 0.0160, 0.0020),
            (0.033, -0.1270, 0.033, -0.0280, 0.0310, 0.0260, 0.0035),
            (0.044, -0.1460, 0.044, -0.0105, 0.0300, 0.0320, 0.0052),
            (0.059, -0.1570, 0.059, 0.0000, 0.0290, 0.0325, 0.0063),
            (0.077, -0.1630, 0.077, 0.0020, 0.0290, 0.0300, 0.0074),
            (0.096, -0.1660, 0.096, -0.0005, 0.0295, 0.0270, 0.0083),
            (0.116, -0.1686, 0.116, -0.0050, 0.0300, 0.0250, 0.0090),
            (0.136, -0.1710, 0.136, -0.0058, 0.0305, 0.0240, 0.0094),
            (0.156, -0.1733, 0.156, -0.0108, 0.0310, 0.0230, 0.0097),
            (0.176, -0.1757, 0.176, -0.0120, 0.0312, 0.0224, 0.0100),
            (0.196, -0.1781, 0.196, -0.0166, 0.0314, 0.0218, 0.0101),
            (0.216, -0.1805, 0.216, -0.0181, 0.0315, 0.0213, 0.0101),
            (0.236, -0.1831, 0.236, -0.0231, 0.0316, 0.0209, 0.0101),
            (0.256, -0.1858, 0.256, -0.0244, 0.0316, 0.0206, 0.0100),
            (0.276, -0.1884, 0.276, -0.0297, 0.0315, 0.0203, 0.0098),
            (0.296, -0.1911, 0.296, -0.0319, 0.0313, 0.0200, 0.0096),
            (0.316, -0.1939, 0.316, -0.0370, 0.0310, 0.0196, 0.0093),
            (0.336, -0.1967, 0.336, -0.0390, 0.0308, 0.0192, 0.0090),
            (0.356, -0.1994, 0.356, -0.0443, 0.0306, 0.0187, 0.0086),
            (0.376, -0.2018, 0.376, -0.0470, 0.0304, 0.0183, 0.0081),
            (0.396, -0.2037, 0.396, -0.0520, 0.0303, 0.0177, 0.0076),
            (0.420, -0.2040, 0.420, -0.0540, 0.0302, 0.0170, 0.0072),
            (0.452, -0.1990, 0.455, -0.0509, 0.0301, 0.0160, 0.0069),
            (0.492, -0.1875, 0.502, -0.0436, 0.0300, 0.0147, 0.0065),
            (0.534, -0.1725, 0.553, -0.0340, 0.0299, 0.0135, 0.0060),
            (0.578, -0.1540, 0.610, -0.0232, 0.0297, 0.0121, 0.0055),
            (0.620, -0.1345, 0.665, -0.0110, 0.0295, 0.0106, 0.0050),
            (0.648, -0.1215, 0.702, 0.0007, 0.0294, 0.0095, 0.0045),
            (0.669, -0.1118, 0.700, -0.0086, 0.0294, 0.0089, 0.0040),
            (0.699, -0.0962, 0.763, 0.0132, 0.0295, 0.0078, 0.0037),
            (0.717, -0.0868, 0.759, -0.0006, 0.0297, 0.0071, 0.0032),
            (0.752, -0.0660, 0.814, 0.0226, 0.0299, 0.0062, 0.0029),
            (0.766, -0.0577, 0.810, 0.0100, 0.0301, 0.0056, 0.0025),
            (0.806, -0.0315, 0.853, 0.0268, 0.0305, 0.0045, 0.0020),
            (0.820, -0.0200, 0.848, 0.0150, 0.0308, 0.0038, 0.0016),
            (0.853, 0.0030, 0.869, 0.0240, 0.0312, 0.0030, 0.0011),
            (0.866, 0.0125, 0.873, 0.0227, 0.0316, 0.0020, 0.0005),
        ],
        # Chord fraction, thickness coefficient, dorsal exposure.
        "section": [
            (0.000, 0.000, 0.00),
            (0.022, 0.278, 0.66),
            (0.095, 0.465, 0.98),
            (0.270, 0.500, 1.00),
            (0.510, 0.371, 1.00),
            (0.775, 0.167, 1.00),
            (1.000, 0.000, 0.90),
            (1.000, 0.000, -0.90),
            (0.700, -0.133, -1.00),
            (0.350, -0.308, -1.00),
            (0.115, -0.405, -0.95),
            (0.022, -0.242, -0.63),
        ],
        "edge_thickness": 0.0018,
        "trailing_drop": 0.0024,
        "wrist": (0.420, -0.204),
        "black_slant": 0.620,
        "primary_sweep": 0.145,
        "secondary_sweep": 0.016,
    },

    "folded": {
        # Y, dorsal X/Z, ventral X/Z, lateral and dorsal fullness.
        # The white mantle is deeply embedded in the body. The distal
        # feathers flatten against the rump and then cross over the tail.
        "stations": [
            (-0.169, 0.032, 0.110, 0.058, 0.056, 0.008, 0.004),
            (-0.143, 0.031, 0.124, 0.066, 0.038, 0.022, 0.009),
            (-0.107, 0.027, 0.134, 0.074, 0.021, 0.034, 0.017),
            (-0.058, 0.024, 0.139, 0.079, 0.012, 0.043, 0.022),
            (0.000, 0.023, 0.140, 0.082, 0.014, 0.047, 0.023),
            (0.064, 0.024, 0.139, 0.081, 0.021, 0.045, 0.022),
            (0.125, 0.025, 0.136, 0.077, 0.034, 0.040, 0.021),
            (0.180, 0.024, 0.133, 0.070, 0.054, 0.036, 0.018),
            (0.228, 0.021, 0.132, 0.061, 0.076, 0.030, 0.015),
            (0.273, 0.015, 0.135, 0.053, 0.099, 0.023, 0.013),
            (0.313, 0.007, 0.143, 0.045, 0.119, 0.017, 0.011),
            (0.350, 0.001, 0.151, 0.038, 0.136, 0.012, 0.009),
            (0.385, -0.005, 0.160, 0.027, 0.150, 0.009, 0.007),
            (0.414, -0.011, 0.169, 0.018, 0.160, 0.006, 0.006),
            (0.450, -0.018, 0.180, 0.007, 0.172, 0.004, 0.005),
            (0.475, -0.024, 0.188, -0.006, 0.182, 0.002, 0.004),
            (0.490, -0.027, 0.193, -0.018, 0.189, 0.001, 0.002),
        ],
        "section": [
            (0.000, 0.00),
            (0.085, 0.34),
            (0.225, 0.70),
            (0.410, 0.96),
            (0.605, 1.00),
            (0.795, 0.72),
            (0.945, 0.28),
            (1.000, 0.00),
            (0.855, -0.14),
            (0.585, -0.26),
            (0.300, -0.23),
            (0.095, -0.10),
        ],
        "root": (0.045, -0.186, 0.084),
        "tip": (-0.028, 0.498, 0.196),
        "cross_height": 0.0075,
        "black_start": 0.176,
        "black_slant": 0.083,
    },

    "feathers": {
        "circumference_scale": 0.058,
        "body_length": 0.0255,
        "body_width": 0.0168,
        "covert_width": 0.0215,
        "covert_rows": 4.85,
        "flight_width": 0.0285,
        "tail_width": 0.0088,
        "folded_width": 0.0185,
        "folded_length": 0.0460,
        "border_softness": 0.0052,
        "body_bump": 0.00038,
        "wing_bump": 0.00044,
        "nape_start": 0.044,
        "nape_end": 0.216,
        "body_start": 0.115,
        "body_end": 0.228,
    },
    "face": {
        "gape_height": -0.185,
        "gape_width": 0.00235,
        "bill_border": 0.0029,
        "skin_length": 0.0440,
        "skin_width": 0.0045,
        "throat_length": 0.052,
        "throat_width": 0.0032,
    },

    # Display-referred sRGB values. Converted to scene-linear below.
    "colors": {
        "white": (229, 228, 222),
        "white_shadow": (178, 181, 182),
        "white_under": (210, 212, 211),
        "buff": (222, 194, 136),
        "buff_light": (229, 218, 190),
        "black": (30, 28, 27),
        "black_shadow": (20, 20, 21),
        "black_edge": (66, 58, 52),
        "black_shaft": (78, 71, 65),
        "bill": (188, 199, 206),
        "bill_light": (212, 219, 221),
        "bill_shadow": (146, 160, 170),
        "skin": (30, 33, 37),
        "iris": (196, 206, 208),
        "iris_inner": (168, 184, 190),
        "cobalt": (62, 88, 114),
        "pupil": (5, 7, 9),
        "foot": (48, 51, 53),
        "foot_shadow": (31, 34, 36),
    },
    "roughness": {
        "body": 0.825,
        "wing": 0.795,
        "head": 0.810,
        "black": 0.755,
        "bill": 0.365,
        "eye": 0.145,
        "foot": 0.685,
    },
}

S = GANNET
random.seed(S["seed"])

PI = math.pi
TAU = 2.0 * PI
V = mathutils.Vector

BODY = 0
FLIGHT = 1
FOLDED = 2
BILL = 3
EYE = 4
FOOT = 5

MATERIALS = {}
OBJECTS = []


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def signed_angle(a):
    return (a + PI) % TAU - PI


def color(key):
    def channel(n):
        v = n / 255.0
        if v <= 0.04045:
            return v / 12.92
        return ((v + 0.055) / 1.055) ** 2.4

    return tuple(channel(c) for c in S["colors"][key]) + (1.0,)


class BirdMesh:
    def __init__(self, name, origin):
        self.name = name
        self.origin = V(origin)
        self.points = []
        self.tract = []
        self.field = []
        self.faces = []
        self.materials = []
        self.details = []
        self.smoothing = []

    def vertex(self, p, tract=(0.0, 0.0, 0.0), field=(0.0, 0.0, 0.0)):
        i = len(self.points)
        self.points.append(V(p))
        self.tract.append(tuple(tract))
        self.field.append(tuple(field))
        return i

    def face(self, indices, material, detail=0.2, smooth_face=True):
        indices = tuple(indices)
        if len(indices) < 3 or len(set(indices)) != len(indices):
            return
        self.faces.append(indices)
        self.materials.append(material)
        self.details.append(detail)
        self.smoothing.append(smooth_face)

    def begin(self):
        return len(self.faces)

    def finish(self, start):
        end = len(self.faces)
        if end <= start:
            return

        # Calculate each closed component's signed volume independently.
        # This also corrects the winding of mirrored geometry.
        origin = self.points[self.faces[start][0]]
        volume6 = 0.0
        for f in self.faces[start:end]:
            a = self.points[f[0]] - origin
            for j in range(1, len(f) - 1):
                b = self.points[f[j]] - origin
                c = self.points[f[j + 1]] - origin
                volume6 += a.dot(b.cross(c))

        if volume6 < 0.0:
            for k in range(start, end):
                self.faces[k] = tuple(reversed(self.faces[k]))

    def bridge(self, a, b, material, detail=0.2, flat_edges=()):
        # Monotone perimeter zipper between rings of differing resolution.
        n, m = len(a), len(b)
        i = j = 0
        while i < n or j < m:
            ai = a[i % n]
            bj = b[j % m]
            left = (i + 1) * m if i < n else 10**12
            right = (j + 1) * n if j < m else 10**12
            si = i % n

            if left == right:
                f = (ai, a[(i + 1) % n], b[(j + 1) % m], bj)
                i += 1
                j += 1
            elif left < right:
                f = (ai, a[(i + 1) % n], bj)
                i += 1
            else:
                f = (ai, b[(j + 1) % m], bj)
                j += 1

            self.face(f, material, detail, si not in flat_edges)

    def cap(self, ring, pole, material, start=False, detail=0.2):
        for i in range(len(ring)):
            a = ring[i]
            b = ring[(i + 1) % len(ring)]
            f = (pole, b, a) if start else (a, b, pole)
            self.face(f, material, detail)

    def build(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(
            [tuple(p - self.origin) for p in self.points],
            [],
            self.faces,
        )
        mesh.update()

        lookup = {}
        for mid in sorted(set(self.materials)):
            lookup[mid] = len(mesh.materials)
            mesh.materials.append(MATERIALS[mid])

        mesh.attributes.new("detail", "FLOAT", "FACE")
        mesh.attributes.new("tract", "FLOAT_VECTOR", "CORNER")
        mesh.attributes.new("field", "FLOAT_VECTOR", "CORNER")

        details = mesh.attributes["detail"]
        tracts = mesh.attributes["tract"]
        fields = mesh.attributes["field"]
        seam = TAU * S["feathers"]["circumference_scale"]

        for polygon in mesh.polygons:
            k = polygon.index
            polygon.material_index = lookup[self.materials[k]]
            polygon.use_smooth = self.smoothing[k]
            details.data[k].value = self.details[k]

            indices = [
                mesh.loops[li].vertex_index
                for li in polygon.loop_indices
            ]
            angular = self.materials[k] in (BODY, BILL)
            lateral = [self.tract[v][1] for v in indices]
            wrap = angular and max(lateral) - min(lateral) > seam * 0.5

            for li, vi in zip(polygon.loop_indices, indices):
                u, t, h = self.tract[vi]
                if wrap and t < 0.0:
                    t += seam
                tracts.data[li].vector = (u, t, h)
                fields.data[li].vector = self.field[vi]

        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin
        OBJECTS.append(obj)
        return obj


def head_point(s, x, z, seated):
    if seated:
        base = S["sitting_bill_base"]
        angle = S["sitting_head_pitch"]
        cp = math.cos(angle)
        sp = math.sin(angle)
        return (
            x,
            base[1] + s * cp - z * sp,
            base[2] + s * sp + z * cp,
        )
    base = S["bill_base"]
    return (x, base[1] + s, base[2] + z)


def crown_shape(c):
    if c <= 0.0:
        return c
    return c + S["head_flattening"] * c * (1.0 - c * c)


def anatomy_vertex(mesh, p, s, a, h, flight_x=0.0, tail_mix=0.0):
    t = signed_angle(a) * S["feathers"]["circumference_scale"]
    return mesh.vertex(
        p, (s, t, h), (flight_x, tail_mix, 0.0)
    )


def head_ring(mesh, row, seated, count, bill=False):
    s, rx, zc, rz = row
    ring = []

    for i in range(count):
        a = TAU * i / count
        c = math.cos(a)
        sn = math.sin(a)

        if bill:
            x = rx * sn * (1.0 - 0.085 * max(0.0, -c))
            z = zc + rz * c
        else:
            x = rx * sn
            z = zc + rz * crown_shape(c)

        ring.append(anatomy_vertex(
            mesh, head_point(s, x, z, seated), s, a, c
        ))

    return ring


def add_head(mesh, seated):
    tip_s, tip_z = S["bill_tip"]
    pole = mesh.vertex(
        head_point(tip_s, 0.0, tip_z, seated),
        (tip_s, 0.0, -0.12),
    )

    previous = None
    for row in S["bill"]:
        ring = head_ring(mesh, row, seated, S["bill_segments"], True)
        if previous is None:
            mesh.cap(ring, pole, BILL, True, 0.5)
        else:
            mesh.bridge(previous, ring, BILL, 0.5)
        previous = ring

    for i, row in enumerate(S["head"]):
        ring = head_ring(mesh, row, seated, S["head_segments"])
        mesh.bridge(previous, ring, BILL if i == 0 else BODY, 0.5)
        previous = ring

    return previous


def head_profile(s):
    rows = S["head"]
    for a, b in zip(rows[:-1], rows[1:]):
        if a[0] <= s <= b[0]:
            f = (s - a[0]) / (b[0] - a[0])
            return tuple(lerp(a[k], b[k], f) for k in (1, 2, 3))
    return rows[-1][1:]


def eye_skin_x(s, z):
    rx, zc, rz = head_profile(s)
    n = S["head_segments"]
    target = (z - zc) / rz

    for i in range(n // 2):
        a = TAU * i / n
        b = TAU * (i + 1) / n
        h0 = crown_shape(math.cos(a))
        h1 = crown_shape(math.cos(b))
        if h1 <= target <= h0:
            f = (target - h0) / (h1 - h0)
            return rx * lerp(math.sin(a), math.sin(b), f)

    return rx * 0.8


def add_eye(mesh, side, seated):
    e = S["eye"]
    start = mesh.begin()
    s0 = e["distance"]
    _, zc, _ = head_profile(s0)
    z0 = zc + e["z_offset"]
    rings = []

    def eye_vertex(u, v, lift):
        s = s0 + u
        z = z0 + v
        x = side * (eye_skin_x(s, z) + lift)
        return mesh.vertex(
            head_point(s, x, z, seated),
            (u, v, 0.0),
            (float(side), 0.0, 0.0),
        )

    for radius, lift in e["rings"]:
        ring = []
        for j in range(e["segments"]):
            a = TAU * j / e["segments"]
            ring.append(eye_vertex(
                radius * math.cos(a),
                radius * math.sin(a),
                lift,
            ))
        rings.append(ring)

    back = eye_vertex(0.0, 0.0, -e["inner_depth"])
    mesh.cap(rings[0], back, EYE, True, 1.0)

    for a, b in zip(rings[:-1], rings[1:]):
        mesh.bridge(a, b, EYE, 1.0)

    front = eye_vertex(
        -e["pupil_forward"] * 0.45,
        -e["pupil_down"] * 0.45,
        e["height"],
    )
    mesh.cap(rings[-1], front, EYE, False, 1.0)
    mesh.finish(start)


def add_tail(mesh, previous, seated):
    spec = S["tail"]
    pose = spec["sitting" if seated else "flying"]
    outline = spec["outline"]
    half = len(outline) - 1
    n = 4 * half

    start_ring = []
    tip_ring = []

    for i in range(n):
        if i <= half:
            j, side, upper = i, 1.0, 1.0
        elif i <= 2 * half:
            j, side, upper = 2 * half - i, 1.0, -1.0
        elif i <= 3 * half:
            j, side, upper = i - 2 * half, -1.0, -1.0
        else:
            j, side, upper = 4 * half - i, -1.0, 1.0

        x0, setback = outline[j]
        x = side * x0 * pose["width"]
        f = x0 / outline[-1][0]
        a = TAU * i / n
        section = math.sqrt(max(0.0, 1.0 - f * f))

        y0 = pose["start_y"]
        y1 = pose["tip_y"] - setback
        progression = (y1 - y0) / (pose["tip_y"] - y0)

        z0 = (
            pose["start_z"]
            - spec["crown"] * f * f
            + upper * pose["radius"] * section
        )
        z1 = (
            lerp(pose["start_z"], pose["tip_z"], progression)
            - spec["crown"] * f * f
            + upper * spec["edge_radius"] * section
        )

        start_ring.append(anatomy_vertex(
            mesh,
            (x, y0, z0),
            pose["start_s"],
            a,
            upper * section,
            x,
            0.80,
        ))
        tip_ring.append(anatomy_vertex(
            mesh,
            (x, y1, z1),
            pose["start_s"] + y1 - y0,
            a,
            upper * section,
            x,
            1.0,
        ))

    mesh.bridge(previous, start_ring, BODY)
    mesh.bridge(start_ring, tip_ring, BODY)

    for k in range(-half, half):
        indices = (
            tip_ring[k % n],
            tip_ring[(k + 1) % n],
            tip_ring[(2 * half - k - 1) % n],
            tip_ring[(2 * half - k) % n],
        )
        polygon = []
        for v in indices:
            if v not in polygon:
                polygon.append(v)
        mesh.face(polygon, BODY, 0.2, False)


def add_foot(mesh, side):
    spec = S["foot"]
    start = mesh.begin()
    top = []
    bottom = []

    for x, y in spec["outline"]:
        f = clamp((y - 0.174) / 0.100)
        z = spec["base_z"] + spec["slope"] * (y - 0.174)
        z -= 0.0014 * math.sin(f * PI)
        z += 0.16 * (x - 0.015)
        thickness = spec["thickness"] * (1.0 - 0.55 * f)

        top.append(mesh.vertex(
            (side * x, y, z + thickness),
            (y, x, 1.0),
        ))
        bottom.append(mesh.vertex(
            (side * x, y, z - thickness),
            (y, x, -1.0),
        ))

    mesh.bridge(bottom, top, FOOT)
    mesh.face(tuple(reversed(bottom)), FOOT)
    mesh.face(tuple(top), FOOT)
    mesh.finish(start)


def body():
    mesh = BirdMesh(S["name"], (0.0, 0.0, 0.0))
    start = mesh.begin()
    previous = add_head(mesh, False)
    base = S["bill_base"]

    for index, row in enumerate(S["flight_body"]):
        s, rx, zc, rz = row
        high_resolution = index < 2 or 0.271 <= s <= 0.320
        n = S["head_segments"] if high_resolution else S["body_segments"]
        ring = []
        y = base[1] + s

        for i in range(n):
            a = TAU * i / n
            sn = math.sin(a)
            c = math.cos(a)
            z = base[2] + zc + rz * c

            if s < 0.115:
                z += rz * (crown_shape(c) - c) * (
                    1.0 - smooth(0.055, 0.115, s)
                )

            fullness = math.exp(
                -((y - S["shoulder"][1]) / S["shoulder_length"]) ** 2
                -((z - S["shoulder"][2]) / S["shoulder_height"]) ** 2
            )

            x = sn * (
                rx + S["shoulder_fullness"] * fullness * abs(sn)
            )
            z += S["shoulder_lift"] * fullness * sn * sn

            tail_mix = smooth(0.565, 0.685, s) * 0.65
            ring.append(anatomy_vertex(
                mesh, (x, y, z), s, a, c, x, tail_mix
            ))

        mesh.bridge(
            previous, ring, BODY, 0.5 if index == 0 else 0.2
        )
        previous = ring

    add_tail(mesh, previous, False)
    mesh.finish(start)

    for side in (1, -1):
        add_eye(mesh, side, False)
        add_foot(mesh, side)

    return mesh.build()


def wing(side):
    spec = S["wing"]
    joint = S["shoulder"]
    origin = (side * joint[0], joint[1], joint[2])
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"

    mesh = BirdMesh(name, origin)
    start = mesh.begin()
    wrist_x, wrist_y = spec["wrist"]

    def wing_vertex(x, y, z, fraction, exposure):
        hand = smooth(0.350, 0.820, x)
        sweep = lerp(
            spec["secondary_sweep"],
            spec["primary_sweep"],
            hand,
        )

        # Coordinates run along the feather shafts and across the fan.
        across = x - fraction * sweep
        length = fraction * lerp(0.157, 0.112, hand)
        boundary = (
            x - wrist_x - spec["black_slant"] * (y - wrist_y)
        )

        return mesh.vertex(
            (side * x, y, z),
            (length, across, exposure),
            (fraction, boundary, x),
        )

    root = wing_vertex(*spec["root_pole"], 0.50, 0.0)
    previous = None

    for station in spec["stations"]:
        xf, yf, xr, yr, z0, thickness, camber = station
        ring = []
        edge = min(spec["edge_thickness"], thickness * 0.68)

        for i, (f, coefficient, exposure) in enumerate(spec["section"]):
            x = lerp(xf, xr, f)
            y = lerp(yf, yr, f)

            arch = math.sin(PI * (f ** 0.84))
            z = z0 + camber * arch
            z -= spec["trailing_drop"] * f * min(1.0, thickness / 0.009)
            z += thickness * coefficient

            if i == 6:
                z += edge * 0.5
            elif i == 7:
                z -= edge * 0.5

            ring.append(wing_vertex(x, y, z, f, exposure))

        if previous is None:
            mesh.cap(ring, root, FLIGHT, True)
        else:
            mesh.bridge(previous, ring, FLIGHT, flat_edges=(6,))

        previous = ring

    tip = wing_vertex(*spec["tip"], 0.97, 0.0)
    mesh.cap(previous, tip, FLIGHT)
    mesh.finish(start)
    return mesh.build()


def add_folded_wing(mesh, side):
    spec = S["folded"]
    start = mesh.begin()

    def folded_vertex(x, y, z, f, exposure):
        crossing = smooth(0.337, 0.416, y)

        # One wing lies over the other at their crossing.
        if side > 0:
            z += spec["cross_height"] * crossing

        along = y + 0.186 - f * 0.042
        across = f * 0.153 + 0.013 * smooth(-0.05, 0.36, y)
        boundary = y - spec["black_start"] - spec["black_slant"] * f

        return mesh.vertex(
            (side * x, y, z),
            (along, across, exposure),
            (f, boundary, y),
        )

    root = folded_vertex(*spec["root"], 0.50, 0.1)
    previous = None

    for y, xa, za, xb, zb, bx, bz in spec["stations"]:
        ring = []

        for i, (f, bulge) in enumerate(spec["section"]):
            x = lerp(xa, xb, f) + bx * bulge
            z = lerp(za, zb, f) + bz * bulge
            exposure = 1.0 - 1.1 * f if i <= 7 else -0.70
            ring.append(folded_vertex(x, y, z, f, exposure))

        if previous is None:
            mesh.cap(ring, root, FOLDED, True)
        else:
            mesh.bridge(previous, ring, FOLDED)

        previous = ring

    tip = folded_vertex(*spec["tip"], 0.50, 0.35)
    mesh.cap(previous, tip, FOLDED)
    mesh.finish(start)


def sitting():
    mesh = BirdMesh("Move_Sitting", (0.0, 0.0, 0.0))
    start = mesh.begin()
    previous = add_head(mesh, True)

    for index, row in enumerate(S["sitting_body"]):
        s, rx, yd, zd, yv, zv = row
        n = S["head_segments"] if index < 6 else S["body_segments"]
        ring = []

        for i in range(n):
            a = TAU * i / n
            sn = math.sin(a)
            c = math.cos(a)
            q = 0.5 + 0.5 * c

            y = lerp(yv, yd, q)
            z = lerp(zv, zd, q)

            breast = math.exp(-((s - 0.405) / 0.148) ** 2)
            x = rx * sn * (1.0 - breast * 0.065 * c)

            tail_mix = smooth(0.713, 0.862, s) * 0.65
            ring.append(anatomy_vertex(
                mesh, (x, y, z), s, a, c, x, tail_mix
            ))

        mesh.bridge(
            previous, ring, BODY, 0.5 if index == 0 else 0.2
        )
        previous = ring

    add_tail(mesh, previous, True)
    mesh.finish(start)

    for side in (1, -1):
        add_eye(mesh, side, True)
        add_folded_wing(mesh, side)

    obj = mesh.build()
    obj.location = S["sitting_origin"]
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# --------------------------------------------------------------------------
# Procedural materials. All detail is evaluated in anatomical coordinates.
# --------------------------------------------------------------------------

class Shader:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        tree = self.material.node_tree
        tree.nodes.clear()
        self.nodes = tree.nodes
        self.links = tree.links
        self.counter = 0

        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.output = self.node("ShaderNodeOutputMaterial")
        self.links.new(
            self.bsdf.outputs["BSDF"], self.output.inputs["Surface"]
        )
        self.bsdf.location = (1150, 350)
        self.output.location = (1450, 350)

    def node(self, kind):
        node = self.nodes.new(kind)
        k = self.counter
        self.counter += 1
        node.location = (
            -3600 + (k % 16) * 275,
            1700 - (k // 16) * 255,
        )
        return node

    def put(self, socket, value):
        if hasattr(value, "is_output"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return node.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def div(self, a, b):
        return self.math("DIVIDE", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def floor(self, a):
        return self.math("FLOOR", a)

    def fract(self, a):
        return self.math("FRACT", a)

    def clamp(self, a):
        return self.minimum(1.0, self.maximum(0.0, a))

    def invert(self, a):
        return self.sub(1.0, a)

    def blend(self, a, b, factor):
        return self.add(a, self.mul(self.sub(b, a), factor))

    def ramp(self, a, b, value):
        node = self.node("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        node.clamp = True
        self.put(node.inputs[0], value)
        node.inputs[1].default_value = a
        node.inputs[2].default_value = b
        node.inputs[3].default_value = 0.0
        node.inputs[4].default_value = 1.0
        return node.outputs[0]

    def narrow(self, value, inside, outside):
        return self.invert(
            self.ramp(inside, outside, self.absolute(value))
        )

    def mix(self, a, b, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = "MIX"
        self.put(node.inputs[0], factor)
        self.put(node.inputs[1], a)
        self.put(node.inputs[2], b)
        return node.outputs[0]

    def vector(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ")
        self.put(node.inputs[0], x)
        self.put(node.inputs[1], y)
        self.put(node.inputs[2], z)
        return node.outputs[0]

    def split(self, vector):
        node = self.node("ShaderNodeSeparateXYZ")
        self.put(node.inputs[0], vector)
        return tuple(node.outputs[i] for i in range(3))

    def attribute(self, name):
        node = self.node("ShaderNodeAttribute")
        node.attribute_type = "GEOMETRY"
        node.attribute_name = name
        return self.split(node.outputs["Vector"])

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.5):
        node = self.node("ShaderNodeTexNoise")
        node.noise_dimensions = "3D"
        self.put(node.inputs["Vector"], self.vector(x, y, z))
        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        return node.outputs["Fac"]

    def hash(self, x, y, seed):
        node = self.node("ShaderNodeTexWhiteNoise")
        node.noise_dimensions = "3D"
        self.put(node.inputs["Vector"], self.vector(x, y, seed))
        return node.outputs["Value"]

    def finish(self, base, roughness, height=None,
               distance=0.0003, strength=0.20):
        self.put(self.bsdf.inputs["Base Color"], base)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.put(bump.inputs["Height"], height)
            self.links.new(
                bump.outputs["Normal"], self.bsdf.inputs["Normal"]
            )

        return self.material


def feather_material(kind):
    cfg = S["feathers"]
    roughness = S["roughness"]
    names = {
        "body": "Gannet_Plumage",
        "wing": "Gannet_FlightFeathers",
        "folded": "Gannet_FoldedPlumage",
    }

    g = Shader(names[kind])
    s, t, h = g.attribute("tract")
    f0, boundary, station = g.attribute("field")

    is_body = kind == "body"
    is_folded = kind == "folded"

    # Low-frequency variation changes the length and width of the feathers
    # while preserving the natural direction of each tract.
    broad = g.noise(
        g.mul(s, 13.0), g.mul(t, 17.0), 2.31, 2.0, 0.48
    )
    local = g.noise(
        g.mul(s, 35.0), g.mul(t, 32.0), 7.63, 1.8, 0.44
    )
    drift = g.sub(broad, 0.5)
    jitter = g.sub(local, 0.5)

    if is_body:
        row_coordinate = g.add(
            g.div(s, cfg["body_length"]),
            g.add(g.mul(drift, 0.92), g.mul(jitter, 0.28)),
        )
        across = g.add(
            g.div(t, cfg["body_width"]),
            g.add(g.mul(drift, 0.71), g.mul(jitter, 0.25)),
        )
        contour_strength = g.ramp(
            cfg["body_start"], cfg["body_end"], s
        )
        flight_coordinate = g.div(f0, cfg["tail_width"])
        flight_mix = g.ramp(0.13, 0.83, boundary)

    elif is_folded:
        row_coordinate = g.add(
            g.div(s, cfg["folded_length"]),
            g.add(g.mul(drift, 0.75), g.mul(jitter, 0.23)),
        )
        across = g.add(
            g.div(t, cfg["folded_width"]),
            g.mul(drift, 0.62),
        )
        contour_strength = 1.0
        flight_coordinate = g.div(
            g.add(t, g.mul(s, 0.053)),
            cfg["covert_width"],
        )
        flight_mix = g.ramp(0.090, 0.252, station)

    else:
        row_coordinate = g.add(
            g.mul(f0, cfg["covert_rows"]),
            g.add(g.mul(drift, 0.52), g.mul(jitter, 0.20)),
        )
        across = g.add(
            g.div(t, cfg["covert_width"]),
            g.add(g.mul(drift, 0.51), g.mul(jitter, 0.19)),
        )
        contour_strength = 1.0
        flight_coordinate = g.div(t, cfg["flight_width"])
        flight_mix = None

    # Offset each row separately. The parabolic terminal edge is followed
    # by a broad, partially interrupted occlusion shadow on the next vane.
    row = g.floor(row_coordinate)
    if kind == "wing":
        row = g.minimum(row, 2.0)

    row_phase = g.add(
        g.mul(row, 0.473),
        g.mul(g.hash(row, 1.0, 17.0), 0.38),
    )
    cell_coordinate = g.add(across, row_phase)
    cell = g.floor(cell_coordinate)
    local_x = g.sub(g.fract(cell_coordinate), 0.5)
    edge = g.absolute(local_x)
    rounded = g.mul(edge, edge)

    tone = g.hash(cell, row, 22.0)
    variation = g.hash(cell, row, 47.0)
    softness = g.hash(cell, row, 68.0)

    tip_depth = g.add(0.72, g.mul(variation, 0.61))
    tip_position = g.sub(
        g.add(0.800, g.mul(g.sub(tone, 0.5), 0.18)),
        g.mul(rounded, tip_depth),
    )

    d = g.sub(g.sub(row_coordinate, row), tip_position)
    passed = g.ramp(-0.083, 0.095, d)

    after_tip = g.mul(
        g.ramp(-0.075, 0.067, d),
        g.invert(g.ramp(0.052, 0.310, d)),
    )
    occlusion = g.mul(
        after_tip,
        g.add(0.12, g.mul(softness, 0.88)),
    )

    next_row = g.add(row, 1.0)
    next_phase = g.add(
        g.mul(next_row, 0.473),
        g.mul(g.hash(next_row, 1.0, 17.0), 0.38),
    )
    next_coordinate = g.add(across, next_phase)
    next_cell = g.floor(next_coordinate)
    next_tone = g.hash(next_cell, next_row, 22.0)

    feather_tone = g.blend(tone, next_tone, passed)
    current_edge = g.blend(
        edge,
        g.absolute(g.sub(g.fract(next_coordinate), 0.5)),
        passed,
    )

    if kind == "wing":
        flight_mix = g.mul(g.ramp(1.80, 2.00, row), passed)
        flight_mix = g.maximum(
            flight_mix, g.ramp(0.605, 0.710, f0)
        )

    # Longer flight feathers have asymmetrical vane shadows and a fine
    # shaft that bends with the outer hand.
    flight_warp = g.mul(drift, 0.115 if not is_body else 0.030)
    q = g.add(flight_coordinate, flight_warp)
    q_cell = g.floor(q)
    q_local = g.sub(g.fract(q), 0.5)
    q_abs = g.absolute(q_local)
    q_tone = g.hash(q_cell, 8.0, 31.0)

    vane_edge = g.ramp(0.300, 0.495, q_abs)
    shaft = g.narrow(
        q_local,
        0.016,
        0.105 if not is_body else 0.20,
    )
    vane_shadow = g.mul(
        vane_edge,
        g.add(
            0.29,
            g.mul(g.ramp(-0.25, 0.41, q_local), 0.71),
        ),
    )

    # The strands run largely along the feather with a slight divergence
    # on each side of the shaft.
    barb_side = g.blend(current_edge, q_abs, flight_mix)

    barb_noise = g.noise(
        g.add(g.mul(s, 79.0), g.mul(barb_side, 1.85)),
        g.mul(t, 203.0),
        1.74,
        1.25,
        0.40,
    )
    velvet = g.noise(
        g.mul(s, 68.0),
        g.mul(t, 225.0),
        8.24,
        1.25,
        0.40,
    )
    strand = g.blend(velvet, barb_noise, contour_strength)

    contour_shadow = g.add(
        g.mul(occlusion, 0.33),
        g.mul(g.ramp(0.33, 0.50, current_edge), 0.031),
    )
    contour_shadow = g.add(
        contour_shadow, g.mul(g.invert(feather_tone), 0.15)
    )

    flight_shadow = g.add(
        g.mul(vane_shadow, 0.32),
        g.mul(g.invert(q_tone), 0.15),
    )

    shadow = g.mul(
        g.blend(contour_shadow, flight_shadow, flight_mix),
        contour_strength,
    )
    shadow = g.add(shadow, g.mul(g.invert(strand), 0.20))
    shadow = g.clamp(
        g.add(shadow, g.mul(g.invert(broad), 0.036))
    )

    under = g.invert(g.ramp(-0.80, 0.50, h))
    base_white = g.mix(
        color("white"),
        color("white_under"),
        g.mul(under, 0.35 if is_body else 0.60),
    )
    white = g.mix(base_white, color("white_shadow"), shadow)
    white = g.mix(
        white,
        color("white"),
        g.mul(g.mul(shaft, flight_mix), 0.56),
    )

    # Low relief keeps the plumage silky at grazing angles.
    relief = g.sub(
        g.mul(g.invert(g.mul(current_edge, 1.50)), 0.24),
        g.mul(occlusion, 0.49),
    )
    flight_relief = g.add(
        g.mul(g.invert(vane_edge), 0.28),
        g.mul(shaft, 0.22),
    )
    height = g.mul(
        g.blend(relief, flight_relief, flight_mix),
        contour_strength,
    )
    height = g.add(height, g.mul(strand, 0.30))

    if is_body:
        crown = g.ramp(-0.60, 0.79, h)
        nape = g.invert(
            g.ramp(cfg["nape_start"], cfg["nape_end"], s)
        )
        yellow = g.mul(
            nape,
            g.add(0.19, g.mul(crown, 0.81)),
        )
        yellow = g.mul(
            yellow,
            g.add(0.945, g.mul(local, 0.055)),
        )

        buff = g.mix(
            color("buff_light"),
            color("buff"),
            g.ramp(-0.42, 0.67, h),
        )
        base = g.mix(white, buff, yellow)

        face = S["face"]
        eye = S["eye"]

        # Bare facial skin, gape continuation and throat pigmentation.
        # These features are exclusively in the base colour.
        junction_distance = g.sub(
            s,
            g.mul(0.00155, g.sub(1.0, g.mul(h, h))),
        )
        junction = g.narrow(
            junction_distance,
            face["bill_border"] * 0.16,
            face["bill_border"] * 0.62,
        )

        eye_center_h = eye["z_offset"] / 0.0300
        eye_fraction = g.ramp(0.0, eye["distance"], s)
        stripe_height = g.blend(
            face["gape_height"],
            eye_center_h - 0.055,
            eye_fraction,
        )
        stripe_height = g.sub(
            stripe_height,
            g.mul(
                g.ramp(0.028, face["skin_length"], s),
                0.104,
            ),
        )

        stripe_dist = g.mul(
            g.absolute(g.sub(h, stripe_height)), 0.0285
        )
        stripe = g.narrow(
            stripe_dist,
            face["skin_width"] * 0.12,
            face["skin_width"] * 0.62,
        )
        stripe = g.mul(
            stripe,
            g.invert(g.ramp(0.034, face["skin_length"], s)),
        )

        eye_s = g.sub(s, eye["distance"])
        eye_z = g.mul(g.sub(h, eye_center_h), 0.0300)
        eye_dist = g.math(
            "SQRT",
            g.add(g.mul(eye_s, eye_s), g.mul(eye_z, eye_z)),
        )
        surround = g.invert(g.ramp(0.0050, 0.0072, eye_dist))

        tc = cfg["circumference_scale"]
        ventral_distance = g.mul(
            g.absolute(g.sub(g.absolute(t), PI * tc)),
            0.40,
        )
        throat = g.narrow(
            ventral_distance,
            face["throat_width"] * 0.26,
            face["throat_width"] * 0.78,
        )
        throat = g.mul(
            throat,
            g.invert(g.ramp(0.030, face["throat_length"], s)),
        )

        face_mask = g.maximum(
            g.maximum(junction, stripe),
            g.maximum(surround, throat),
        )
        base = g.mix(base, color("skin"), face_mask)

        rough = g.blend(
            roughness["head"],
            roughness["body"],
            contour_strength,
        )
        rough = g.add(
            rough, g.mul(g.sub(local, 0.5), 0.045)
        )

        return g.finish(
            base, rough, height, cfg["body_bump"] * 1.7, 0.45
        )

    # Identical anatomical pigment boundaries on the dorsal and ventral
    # skins. Only the outer hand and folded primaries are dark.
    irregular = g.add(
        g.mul(jitter, 0.0035),
        g.mul(g.sub(rounded, 0.095), 0.0060),
    )
    steps = g.blend(
        g.add(g.mul(g.sub(feather_tone, 0.5), 0.016), g.mul(g.sub(strand, 0.5), 0.010)),
        g.add(g.mul(g.sub(q_tone, 0.5), 0.024), g.mul(g.sub(strand, 0.5), 0.012)),
        flight_mix,
    )
    irregular = g.add(irregular, steps)
    border_value = g.add(boundary, irregular)
    half = cfg["border_softness"] * 0.5
    dark = g.ramp(-half, half, border_value)

    black_tone = g.blend(feather_tone, q_tone, flight_mix)
    black = g.mix(
        color("black_shadow"),
        color("black"),
        g.add(0.40, g.mul(black_tone, 0.55)),
    )
    black = g.mix(
        black,
        color("black_edge"),
        g.mul(g.blend(current_edge, vane_edge, flight_mix), 0.75),
    )
    black = g.mix(
        black,
        color("black_shaft"),
        g.mul(g.mul(shaft, flight_mix), 0.50),
    )
    black = g.mix(
        black,
        color("black_shadow"),
        g.add(g.mul(occlusion, 0.12), g.mul(under, 0.10)),
    )
    black = g.mix(
        black, color("black_edge"), g.mul(strand, 0.30)
    )

    base = g.mix(white, black, dark)
    rough = g.blend(
        roughness["wing"], roughness["black"], dark
    )
    rough = g.add(
        rough, g.mul(g.sub(strand, 0.5), 0.055)
    )
    return g.finish(
        base, rough, height, cfg["wing_bump"] * 1.2, 0.35
    )


def bill_material():
    g = Shader("Gannet_Bill")
    s, t, h = g.attribute("tract")
    face = S["face"]
    length = -S["bill_tip"][0]

    along = g.ramp(-length, 0.0, s)
    grain = g.noise(
        g.mul(s, 45.0), g.mul(t, 180.0), 4.2, 1.4
    )

    light = g.ramp(-0.77, 0.68, h)
    base = g.mix(color("bill_shadow"), color("bill"), light)
    frost = g.add(
        g.mul(g.invert(along), 0.38),
        g.mul(grain, 0.235),
    )
    base = g.mix(base, color("bill_light"), frost)

    radial = g.add(0.0035, g.mul(along, 0.0175))
    gape_h = g.add(
        face["gape_height"],
        g.mul(g.invert(along), 0.078),
    )
    gape_dist = g.mul(
        g.absolute(g.sub(h, gape_h)), radial
    )
    gape = g.narrow(
        gape_dist,
        face["gape_width"] * 0.14,
        face["gape_width"] * 0.66,
    )
    gape = g.mul(gape, g.ramp(-0.099, -0.086, s))

    junction = g.mul(g.ramp(-0.0017, -0.0002, s), 0.85)
    ink = g.maximum(g.mul(gape, g.add(0.50, g.mul(along, 0.35))), junction)
    base = g.mix(base, color("skin"), ink)

    rough = g.add(
        S["roughness"]["bill"],
        g.mul(g.sub(grain, 0.5), 0.060),
    )

    return g.finish(base, rough, grain, 0.000075, 0.11)


def eye_material():
    g = Shader("Gannet_Eye")
    u, v, _ = g.attribute("tract")
    e = S["eye"]

    radius = g.math(
        "SQRT",
        g.add(g.mul(u, u), g.mul(v, v)),
    )

    du = g.add(u, e["pupil_forward"])
    dv = g.add(v, e["pupil_down"])
    pupil_distance = g.math(
        "SQRT",
        g.add(g.mul(du, du), g.mul(dv, dv)),
    )

    iris_gradient = g.ramp(0.0016, e["iris_radius"], radius)
    base = g.mix(
        color("iris_inner"), color("iris"), iris_gradient
    )

    blue = g.ramp(
        e["iris_radius"] - 0.00025,
        e["iris_radius"] + 0.00021,
        radius,
    )
    base = g.mix(base, color("cobalt"), blue)

    black_skin = g.ramp(
        e["blue_radius"] - 0.00020,
        e["blue_radius"] + 0.00021,
        radius,
    )
    base = g.mix(base, color("skin"), black_skin)

    pupil = g.invert(g.ramp(
        e["pupil_radius"] - 0.00017,
        e["pupil_radius"] + 0.00017,
        pupil_distance,
    ))
    base = g.mix(base, color("pupil"), pupil)

    rough = g.blend(
        S["roughness"]["eye"], 0.355, black_skin
    )
    return g.finish(base, rough)


def foot_material():
    g = Shader("Gannet_Feet")
    s, t, h = g.attribute("tract")
    grain = g.noise(
        g.mul(s, 75.0), g.mul(t, 155.0), 6.53, 1.6
    )
    base = g.mix(color("foot_shadow"), color("foot"), grain)
    return g.finish(
        base,
        S["roughness"]["foot"],
        grain,
        0.00018,
        0.13,
    )


def make_materials():
    MATERIALS[BODY] = feather_material("body")
    MATERIALS[FLIGHT] = feather_material("wing")
    MATERIALS[FOLDED] = feather_material("folded")
    MATERIALS[BILL] = bill_material()
    MATERIALS[EYE] = eye_material()
    MATERIALS[FOOT] = foot_material()


def verify_mesh(obj):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)

    try:
        if any(not edge.is_manifold for edge in bm.edges):
            raise RuntimeError(
                obj.name + " contains an open perimeter"
            )
        if any(not edge.is_contiguous for edge in bm.edges):
            raise RuntimeError(
                obj.name + " contains inconsistent winding"
            )
    finally:
        bm.free()

    attr = mesh.attributes.get("detail")
    if (
        attr is None
        or attr.domain != "FACE"
        or attr.data_type != "FLOAT"
    ):
        raise RuntimeError(
            obj.name + " has invalid detail attributes"
        )

    mesh.calc_loop_triangles()
    return len(mesh.loop_triangles)


def main():
    make_materials()

    bird = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    for part in (left, right, floating):
        part.parent = bird
        part.matrix_parent_inverse = mathutils.Matrix.Identity(4)

    if len(OBJECTS) != 4:
        raise RuntimeError(
            "The gannet must consist of four mesh objects"
        )

    total = sum(verify_mesh(obj) for obj in OBJECTS)

    if total > 6000:
        raise RuntimeError(
            "Gannet exceeds the 6000-triangle limit"
        )


main()
