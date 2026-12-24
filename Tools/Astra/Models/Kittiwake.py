import bpy
import bmesh
import mathutils
import math
import random

GULL = {
    "name": "Kittiwake",
    "seed": 17461,
    "shoulder": (0.050, -0.075, 0.030),
    "sitting_origin": (0.0, 0.0, -0.600),
    "sitting_head_offset": (0.0, 0.048, 0.189),
    "triangle_limit": 6400,

    "colours": {
        "white": (231, 232, 228),
        "white_shadow": (206, 210, 211),
        "mantle": (147, 155, 164),
        "mantle_shadow": (136, 145, 155),
        "underwing": (214, 217, 218),
        "black": (29, 30, 33),
        "black_under": (38, 40, 43),
        "bill": (206, 184, 86),
        "bill_top": (214, 194, 102),
        "bill_tip": (218, 200, 118),
        "spot": (206, 184, 86),
        "gape": (168, 112, 84),
        "nostril": (120, 100, 52),
        "orbital": (112, 48, 38),
        "iris": (34, 26, 23),
        "iris_inner": (26, 20, 18),
        "pupil": (10, 12, 12),
        "eyelid": (112, 70, 60),
        "feet": (38, 36, 36),
        "feet_light": (52, 49, 48),
        "claw": (24, 23, 23),
    },

    "surface": {
        "body_length": 0.019,
        "head_length": 0.008,
        "body_relief": 0.00080,
        "wing_relief": 0.00075,
        "tail_relief": 0.00031,
        "border": 0.005,
        "leading_white": 0.0055,
        "trailing_white": 0.020,
        "tip_white": 0.0090,
        "coverts_end": 0.565,
        "mantle_front": -0.125,
        "mantle_rear": 0.161,
        "mantle_sides": 1.13,
        "mantle_fade": 0.006,
    },

    "body_sides": 20,
    "crown_flattening": 0.115,
    "shoulder_swell": 0.0048,
    "head_pole": (0.0, -0.257, 0.022),

    # Y, centre height, half width, half depth.
    "head_sections": [
        (-0.251, 0.0230, 0.0130, 0.0115),
        (-0.244, 0.0240, 0.0210, 0.0190),
        (-0.235, 0.0255, 0.0278, 0.0260),
        (-0.224, 0.0270, 0.0318, 0.0310),
        (-0.211, 0.0270, 0.0332, 0.0340),
    ],

    # Y, height, half width, half depth, dorsal mantle angular extent.
    "flight_sections": [
        (-0.196, 0.0250, 0.0328, 0.0338, -0.40),
        (-0.178, 0.0210, 0.0330, 0.0347, -0.25),
        (-0.154, 0.0150, 0.0395, 0.0400,  0.60),
        (-0.130, 0.0090, 0.0500, 0.0490,  1.00),
        (-0.105, 0.0030, 0.0605, 0.0580,  1.12),
        (-0.080, 0.0000, 0.0650, 0.0638,  1.16),
        (-0.050,-0.0010, 0.0665, 0.0650,  1.16),
        (-0.018,-0.0020, 0.0650, 0.0640,  1.13),
        ( 0.017,-0.0015, 0.0610, 0.0590,  1.08),
        ( 0.052, 0.0000, 0.0555, 0.0520,  1.00),
        ( 0.083, 0.0015, 0.0490, 0.0440,  0.91),
        ( 0.114, 0.0030, 0.0425, 0.0360,  0.78),
        ( 0.140, 0.0040, 0.0380, 0.0290,  0.60),
        ( 0.164, 0.0050, 0.0340, 0.0220,  0.37),
        ( 0.190, 0.0055, 0.0280, 0.0145, -0.22),
        ( 0.210, 0.0060, 0.0180, 0.0080, -0.50),
    ],
    "flight_end": (0.0, 0.225, 0.006),

    # Ventral Y and Z, dorsal Y and Z, half width, mantle extent.
    # The changing section planes turn the spine through the neck.
    "sitting_sections": [
        (-0.151, 0.177, -0.147, 0.248, 0.0327, -0.40),
        (-0.145, 0.167, -0.129, 0.239, 0.0325, -0.35),
        (-0.144, 0.153, -0.116, 0.222, 0.0332, -0.30),
        (-0.150, 0.135, -0.108, 0.194, 0.0360, -0.24),
        (-0.166, 0.111, -0.093, 0.160, 0.0430, -0.14),
        (-0.181, 0.085, -0.064, 0.132, 0.0535,  0.15),
        (-0.185, 0.050, -0.034, 0.118, 0.0640,  0.58),
        (-0.175, 0.014,  0.000, 0.114, 0.0720,  0.86),
        (-0.150,-0.014,  0.032, 0.115, 0.0780,  1.01),
        (-0.108,-0.032,  0.060, 0.115, 0.0810,  1.10),
        (-0.060,-0.040,  0.090, 0.111, 0.0800,  1.12),
        (-0.005,-0.039,  0.116, 0.105, 0.0740,  1.10),
        ( 0.047,-0.031,  0.138, 0.098, 0.0660,  1.00),
        ( 0.094,-0.016,  0.155, 0.091, 0.0540,  0.80),
        ( 0.134, 0.006,  0.174, 0.083, 0.0430,  0.48),
        ( 0.164, 0.026,  0.194, 0.077, 0.0330,  0.10),
        ( 0.190, 0.040,  0.210, 0.071, 0.0240, -0.40),
    ],
    "sitting_end": (0.0, 0.224, 0.060),

    # Y, upper ridge, gape, lower ridge, half width.
    "bill_sections": [
        (-0.2990, 0.0138, 0.0112, 0.0101, 0.0019),
        (-0.2962, 0.0190, 0.0136, 0.0108, 0.0038),
        (-0.2915, 0.0238, 0.0164, 0.0104, 0.0055),
        (-0.2850, 0.0264, 0.0180, 0.0080, 0.0070),
        (-0.2790, 0.0280, 0.0185, 0.0093, 0.0074),
        (-0.2720, 0.0285, 0.0188, 0.0110, 0.0077),
        (-0.2640, 0.0290, 0.0190, 0.0117, 0.0081),
        (-0.2560, 0.0298, 0.0190, 0.0119, 0.0087),
        (-0.2490, 0.0310, 0.0188, 0.0112, 0.0098),
        (-0.2430, 0.0320, 0.0182, 0.0110, 0.0110),
    ],
    "bill_tip": (0.0, -0.300, 0.0104),
    "bill_root": (0.0, -0.238, 0.0210),
    "bill_profile": [
        (0.00, 1.00), (0.69, 0.78), (0.96, 0.32),
        (1.00, 0.00), (0.96,-0.35), (0.68,-0.80),
        (0.00,-1.00), (-0.68,-0.80), (-0.96,-0.35),
        (-1.00, 0.00), (-0.96, 0.32), (-0.69, 0.78),
    ],
    "bill_red": (-0.2841, 0.0134, 0.0056, 0.0053),
    "nostril": (-0.2615, 0.0245, 0.0043, 0.0014),
    "bill_line_halfwidth": 0.0010,
    "gape_path": [
        (0.0088,-0.2540, 0.0190, 0.00030),
        (0.0131,-0.2500, 0.0186, 0.00032),
        (0.0197,-0.2440, 0.0180, 0.00028),
        (0.0226,-0.2385, 0.0172, 0.00012),
    ],
    "eye_center": (0.03050,-0.2252, 0.0334),
    "eye_normal": (0.934,-0.300, 0.194),
    "eye_radius": 0.00590,
    "eye_depth": 0.00225,
    "eye_rings": [
        (0.99,-0.00185),
        (1.00, 0.00040),
        (0.69, 0.00155),
    ],
    "eye_pupil_fraction": 0.47,
    "eye_iris_fraction": 0.885,
    "eye_ring_fraction": 0.95,
    "brow_path": [
        (0.0252,-0.2353, 0.0372, 0.00090),
        (0.0293,-0.2250, 0.0392, 0.00135),
        (0.0302,-0.2152, 0.0402, 0.00070),
    ],

    "tail": {
        "count": 10,
        "flight": [
            (0.128, 0.0030, 0.0320, 0.0063),
            (0.219, 0.0055, 0.0560, 0.0036),
            (0.300, 0.0075, 0.0700, 0.0014),
        ],
        "sitting": [
            (0.119, 0.0500, 0.0350, 0.0080),
            (0.220, 0.0620, 0.0550, 0.0040),
            (0.293, 0.0790, 0.0610, 0.0016),
        ],
        "rounding": 0.004,
        "notch": 0.0038,
        "camber": 0.0032,
    },

    "feet": [
        (0.0190, 0.083,-0.0260, 0.0057, 0.0050),
        (0.0200, 0.112,-0.0240, 0.0057, 0.0049),
        (0.0205, 0.143,-0.0185, 0.0047, 0.0042),
        (0.0215, 0.164,-0.0130, 0.0055, 0.0040),
        (0.0230, 0.177,-0.0090, 0.0080, 0.0035),
        (0.0240, 0.194,-0.0055, 0.0088, 0.0028),
        (0.0245, 0.209,-0.0028, 0.0060, 0.0020),
    ],
    "foot_end": (0.0245, 0.217,-0.0015),

    # Leading X/Y, leading height, airfoil thickness, trailing X/Y,
    # and black pigment length measured along each flight feather.
    "wing_root_pole": (0.010,-0.074, 0.0260),
    "wing_stations": [
        (0.020,-0.105, 0.0260, 0.0200, 0.021,-0.043, 0.000),
        (0.032,-0.133, 0.0275, 0.0220, 0.034,-0.010, 0.000),
        (0.050,-0.150, 0.0300, 0.0210, 0.056, 0.014, 0.000),
        (0.075,-0.154, 0.0320, 0.0200, 0.084, 0.012, 0.000),
        (0.100,-0.159, 0.0340, 0.0190, 0.112, 0.009, 0.000),
        (0.125,-0.164, 0.0360, 0.0185, 0.140, 0.005, 0.000),
        (0.150,-0.169, 0.0380, 0.0180, 0.168, 0.000, 0.000),
        (0.175,-0.174, 0.0400, 0.0175, 0.196,-0.006, 0.000),
        (0.200,-0.179, 0.0420, 0.0170, 0.224,-0.012, 0.000),
        (0.225,-0.183, 0.0440, 0.0165, 0.252,-0.019, 0.000),
        (0.250,-0.187, 0.0460, 0.0160, 0.280,-0.025, 0.000),
        (0.275,-0.190, 0.0475, 0.0150, 0.308,-0.030, 0.000),
        (0.299,-0.192, 0.0485, 0.0145, 0.334,-0.033, 0.000),
        (0.321,-0.193, 0.0490, 0.0140, 0.360,-0.034, 0.000),
        (0.340,-0.192, 0.0485, 0.0135, 0.393,-0.027, 0.000),
        (0.358,-0.190, 0.0475, 0.0130, 0.426,-0.015, 0.000),
        (0.375,-0.188, 0.0460, 0.0120, 0.460,-0.002, 0.000),
        (0.392,-0.185, 0.0445, 0.0110, 0.494, 0.010, 0.000),
        (0.410,-0.181, 0.0425, 0.0100, 0.526, 0.022, 0.020),
        (0.429,-0.176, 0.0405, 0.0090, 0.557, 0.030, 0.046),
        (0.450,-0.169, 0.0380, 0.0080, 0.589, 0.035, 0.080),
        (0.474,-0.159, 0.0350, 0.0070, 0.618, 0.035, 0.124),
        (0.499,-0.146, 0.0310, 0.0055, 0.646, 0.023, 0.184),
        (0.530,-0.128, 0.0260, 0.0028, 0.700, 0.025, 0.290),
    ],
    "wing_profile": [
        (0.000, 0.000, 0.000),
        (0.055, 0.660, 0.420),
        (0.210, 1.000, 0.890),
        (0.450, 0.785, 1.000),
        (0.720, 0.390, 0.670),
        (1.000, 0.000, 0.000),
    ],
    "wing_camber": 0.0088,
    "wing_trailing_thickness": 0.0018,
    "wing_trailing_drop": 0.0035,
    "wing_secondary_scallop": 0.0025,
    "wing_primary_start": 17,
    "wing_arm_end": 0.348,
    "wing_outer_bow": 0.0090,

    # Three positions along the rounded end of each exposed primary.
    "primary_tips": [
        [(0.507, 0.024), (0.521, 0.032), (0.528, 0.030)],
        [(0.541, 0.039), (0.556, 0.046), (0.563, 0.042)],
        [(0.574, 0.049), (0.591, 0.055), (0.597, 0.048)],
        [(0.607, 0.054), (0.623, 0.059), (0.630, 0.051)],
        [(0.637, 0.053), (0.654, 0.055), (0.664, 0.044)],
        [(0.673, 0.041), (0.692, 0.039), (0.699, 0.031)],
    ],
    "primary_fractions": (0.32, 0.68, 0.88),
    "primary_white_lengths": (0.008, 0.009, 0.010, 0.011, 0.011, 0.010),
    "wing_spots": [
        (0.6560,-0.0040, 0.0175, 0.0098),
        (0.6235, 0.0125, 0.0100, 0.0058),
    ],

    # Y, upper-inner X/Z, lower-outer X/Z, bow and half thickness.
    "folded_sections": [
        (-0.105, 0.043, 0.098, 0.059, 0.073, 0.004, 0.0050),
        (-0.083, 0.033, 0.110, 0.071, 0.049, 0.008, 0.0080),
        (-0.050, 0.025, 0.115, 0.080, 0.035, 0.011, 0.0090),
        (-0.007, 0.021, 0.116, 0.084, 0.027, 0.013, 0.0090),
        ( 0.043, 0.019, 0.115, 0.080, 0.025, 0.013, 0.0088),
        ( 0.090, 0.017, 0.112, 0.071, 0.031, 0.012, 0.0080),
        ( 0.130, 0.014, 0.108, 0.060, 0.040, 0.010, 0.0068),
        ( 0.163, 0.013, 0.106, 0.049, 0.052, 0.008, 0.0058),
        ( 0.191, 0.013, 0.105, 0.038, 0.066, 0.005, 0.0048),
        ( 0.208, 0.014, 0.102, 0.027, 0.082, 0.003, 0.0030),
    ],
    "folded_front": (0.051,-0.116, 0.086),
    "folded_end": (0.019, 0.217, 0.095),

    # The three visible primary groups nest under the secondaries.
    # Four cross sections followed by each group's distal endpoint.
    "folded_primaries": [
        [
            (0.041, 0.126, 0.063, 0.0120, 0.0075),
            (0.037, 0.183, 0.069, 0.0140, 0.0080),
            (0.031, 0.230, 0.080, 0.0130, 0.0065),
            (0.021, 0.261, 0.089, 0.0080, 0.0042),
            (0.016, 0.273, 0.093),
        ],
        [
            (0.031, 0.133, 0.077, 0.0130, 0.0070),
            (0.025, 0.195, 0.083, 0.0150, 0.0075),
            (0.016, 0.251, 0.094, 0.0135, 0.0060),
            (0.006, 0.283, 0.104, 0.0080, 0.0040),
            (0.001, 0.296, 0.108),
        ],
        [
            (0.020, 0.143, 0.090, 0.0120, 0.0060),
            (0.014, 0.209, 0.096, 0.0145, 0.0060),
            (0.003, 0.272, 0.108, 0.0120, 0.0050),
            (-0.007,0.306, 0.118, 0.0070, 0.0035),
            (-0.012,0.318, 0.122),
        ],
    ],
    "folded_crossing_lift": 0.0040,
    "folded_crescent": 0.0180,
    "folded_black_start": 0.184,
    "folded_white_tip": -0.0200,
    "folded_mirror_distance": 0.033,
}

random.seed(GULL["seed"])
V = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI
ZERO = (0.0, 0.0, 0.0)

OBJECTS = []
MATERIALS = []
MAT = {}


def lerp(a, b, t):
    return a + (b - a) * t


def saturate(x):
    return max(0.0, min(1.0, x))


def mirrored(p, side):
    return V((side * p[0], p[1], p[2]))


def linear_colour(name):
    def channel(x):
        x /= 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return tuple(channel(x) for x in GULL["colours"][name]) + (1.0,)


SHAPE = {'length': 0.4, 'span': 0.98, 'body': (0.98, 0.98), 'head': (1.05, 0.9, 1.08), 'bill': (0.92, 0.8, 0.86), 'neck': -0.05, 'chord': 0.93, 'tail': 1.0}
FIT = {}


def ease(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def reshape(name, points):
    """Turn the herring gull's points into this gull's: body, neck, head, bill and wings each by their own measure."""
    if name.startswith("Move_L") or name.startswith("Move_R"):
        return [(x * FIT["wing"], y * FIT["scale"] * SHAPE["chord"], z * FIT["scale"]) for x, y, z in points]
    seated = name == "Move_Sitting"
    ox, oy, oz = GULL["sitting_head_offset"] if seated else ZERO
    bw, bh = SHAPE["body"]
    out = []
    for x, y, z in points:
        qy, qz = y - oy, z - oz
        high = ease(.135, .200, z) if seated else 1.0
        head = high * (1.0 - ease(-.200, -.155, qy))
        beak = high * (1.0 - ease(-.264, -.237, qy))
        if beak:
            a, b, c = (1.0 + (k - 1.0) * beak for k in SHAPE["bill"])
            x, qy, qz = x * a, -.238 + (qy + .238) * (b if qy < -.238 else 1.0), .0195 + (qz - .0195) * c
        a, b, c = SHAPE["head"]
        hx, hy, hz = x * a, -.215 + (qy + .215) * b, .024 + (qz - .024) * c
        px, py, pz = x * bw, y, z * bh
        if y > .16:
            py = .16 + (y - .16) * SHAPE["tail"]
        near = math.exp(-((z - .150) / .034) ** 2) * (1.0 - ease(-.10, -.06, y)) if seated else math.exp(-((y + .165) / .030) ** 2)
        px *= 1.0 + SHAPE["neck"] * near
        if not seated:
            pz = .018 * near + (pz - .018 * near) * (1.0 + SHAPE["neck"] * near)
        lift = oz * (bh - 1.0) * .5 if seated else 0.0
        out.append((px + (hx - px) * head, py + (hy + oy - py) * head, pz + (hz + oz + lift - pz) * head))
    if "scale" not in FIT:                                  # the flying body comes first and sets the size
        front, back = min(p[1] for p in out), max(p[1] for p in out)
        FIT["scale"] = SHAPE["length"] / (back - front)
        FIT["shift"] = -(back + front) / 2
        FIT["wing"] = (SHAPE["span"] / 2 - GULL["shoulder"][0] * bw * FIT["scale"]) / (.700 - GULL["shoulder"][0])
    k, dy = FIT["scale"], 0.0 if seated else FIT["shift"]
    return [(x * k, (y + dy) * k, z * k) for x, y, z in out]


class BirdMesh:
    def __init__(self, name, origin=ZERO):
        self.name = name
        self.origin = V(origin)
        self.vertices = []
        self.faces = []
        self.materials = []
        self.smooth = []
        self.flow = []
        self.field = []
        self.point = []
        self.detail = []

    def vertex(self, p, flow=ZERO, field=ZERO, point=None, detail=ZERO):
        p = V(p)
        i = len(self.vertices)
        self.vertices.append(tuple(p))
        self.flow.append(tuple(flow))
        self.field.append(tuple(field))
        self.point.append(tuple(p if point is None else point))
        self.detail.append(tuple(detail))
        return i

    def tri(self, a, b, c, mat, smooth=True):
        if a == b or a == c or b == c:
            return
        self.faces.append((a, b, c))
        self.materials.append(MAT[mat])
        self.smooth.append(smooth)

    def quad(self, a, b, c, d, mat, smooth=True):
        pa, pb, pc, pd = (V(self.vertices[k]) for k in (a, b, c, d))
        if (pa - pc).length_squared <= (pb - pd).length_squared:
            self.tri(a, b, c, mat, smooth)
            self.tri(a, c, d, mat, smooth)
        else:
            self.tri(a, b, d, mat, smooth)
            self.tri(b, c, d, mat, smooth)

    def tube(self, rings, first, last, mat):
        for a, b in zip(rings[:-1], rings[1:]):
            for i in range(len(a)):
                j = (i + 1) % len(a)
                self.quad(a[i], a[j], b[j], b[i], mat)
        for i in range(len(rings[0])):
            j = (i + 1) % len(rings[0])
            self.tri(first, rings[0][j], rings[0][i], mat)
            self.tri(last, rings[-1][i], rings[-1][j], mat)

    def strip(self, a, b, mat, reverse=False, smooth=True):
        i = 0
        j = 0

        def triangle(x, y, z):
            if reverse:
                self.tri(x, z, y, mat, smooth)
            else:
                self.tri(x, y, z, mat, smooth)

        while i < len(a) - 1 or j < len(b) - 1:
            ta = a[i + 1][0] if i + 1 < len(a) else 1.0e20
            tb = b[j + 1][0] if j + 1 < len(b) else 1.0e20
            x = a[i][1]
            y = b[j][1]
            if abs(ta - tb) < 1.0e-8:
                ax = a[i + 1][1]
                by = b[j + 1][1]
                if reverse:
                    self.quad(x, y, by, ax, mat, smooth)
                else:
                    self.quad(x, ax, by, y, mat, smooth)
                i += 1
                j += 1
            elif ta < tb:
                triangle(x, a[i + 1][1], y)
                i += 1
            else:
                triangle(x, b[j + 1][1], y)
                j += 1

    def finish(self, location=None):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(reshape(self.name, self.vertices), [], self.faces)
        if "Wing" in self.name:
            k = FIT["scale"]
            self.origin = V((self.origin.x * SHAPE["body"][0] * k, (self.origin.y + FIT["shift"]) * k, self.origin.z * SHAPE["body"][1] * k))
        mesh.update()

        used = sorted(set(self.materials))
        slots = {m: i for i, m in enumerate(used)}
        for m in used:
            mesh.materials.append(MATERIALS[m])

        for i, poly in enumerate(mesh.polygons):
            poly.material_index = slots[self.materials[i]]
            poly.use_smooth = self.smooth[i]

        for name, data in (
            ("FeatherFlow", self.flow),
            ("FeatherField", self.field),
            ("Anatomy", self.point),
            ("FeatherDetail", self.detail),
        ):
            attr = mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT')
            attr.data.foreach_set("vector", [x for v in data for x in v])

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        pending = set(bm.faces)
        while pending:
            first = pending.pop()
            component = [first]
            stack = [first]
            while stack:
                face = stack.pop()
                for edge in face.edges:
                    for linked in edge.link_faces:
                        if linked in pending:
                            pending.remove(linked)
                            component.append(linked)
                            stack.append(linked)

            centre = component[0].verts[0].co.copy()
            volume = 0.0
            for face in component:
                a, b, c = [v.co - centre for v in face.verts]
                volume += a.dot(b.cross(c))
            if volume < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()

        if any(not edge.is_manifold for edge in bm.edges):
            bm.free()
            raise RuntimeError("Open surface in " + self.name)

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        share = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
        fine = {MAT["eye"], MAT["bill"], MAT["gape"]}
        share.data.foreach_set("value", [1.0 if used[p.material_index] == MAT["eye"] else 0.42 if used[p.material_index] in fine else 0.2 for p in mesh.polygons])

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin if location is None else V(location)
        OBJECTS.append(obj)
        return obj


def add_body_shell(g, seated=False):
    offset = V(GULL["sitting_head_offset"]) if seated else V(ZERO)
    spec = GULL["surface"]
    sections = []

    for y, z, rx, rz in GULL["head_sections"]:
        sections.append((
            V((0.0, y, z)) + offset,
            V((0.0, 0.0, rz)),
            rx, -0.70,
        ))

    if seated:
        rows = GULL["sitting_sections"]
        full = []
        for k, row in enumerate(rows):
            full.append(row)
            if k < 9:
                a, d = rows[max(0, k - 1)], rows[k + 2]
                b = rows[k + 1]
                full.append(tuple((9 * (p + q) - o - e) / 16 for o, p, q, e in zip(a, row, b, d)))
        for vy, vz, dy, dz, rx, mantle in full:
            sections.append((
                V((0.0, (vy + dy) * 0.5, (vz + dz) * 0.5)),
                V((0.0, (dy - vy) * 0.5, (dz - vz) * 0.5)),
                rx, mantle,
            ))
    else:
        for y, z, rx, rz, mantle in GULL["flight_sections"]:
            sections.append((
                V((0.0, y, z)), V((0.0, 0.0, rz)), rx, mantle
            ))

    sides = GULL["body_sides"]
    head = V(GULL["head_pole"]) + offset
    end = V(GULL["sitting_end"] if seated else GULL["flight_end"])
    previous = [head.copy() for _ in range(sides)]
    distances = [0.0] * sides
    rings = []

    for k, (centre, up, rx, mantle) in enumerate(sections):
        maturity = saturate((k - 4.0) / 5.0)
        feather_length = lerp(spec["head_length"], spec["body_length"], maturity)
        ring = []

        for j in range(sides):
            theta = TAU * j / sides
            a = min(theta, TAU - theta)
            sn = math.sin(theta)
            cs = math.cos(theta)

            if k < 6 and cs > 0.0:
                cs += GULL["crown_flattening"] * cs * (1.0 - cs * cs)

            x = rx * sn
            if not seated:
                swell = math.exp(-((centre.y + 0.075) / 0.045) ** 2)
                swell *= math.exp(-((a - 1.04) / 0.50) ** 2)
                x += GULL["shoulder_swell"] * sn * swell

            p = centre + up * cs + V((x, 0.0, 0.0))
            distances[j] += (p - previous[j]).length / feather_length
            previous[j] = p

            u = a * (5.75 + 0.75 * maturity)
            v = distances[j] + 0.21 * (1.0 - math.cos(a))
            border = (mantle - a) * max(0.026, rx)

            if not seated:
                front = p.y - spec["mantle_front"] + 0.51 * abs(x)
                rear = spec["mantle_rear"] - p.y - 0.27 * abs(x)
                border = min(border, front, rear)
            else:
                border = min(border, p.y + 0.061 + 0.44 * abs(x))

            ring.append(g.vertex(
                p, (u, v, maturity),
                (border, maturity, rx),
                detail=(a, p.y, p.z)
            ))
        rings.append(ring)

    first = g.vertex(head, ZERO, (-0.1, 0.0, 0.0))
    last = g.vertex(
        end, (0.0, sum(distances) / sides + 1.0, 1.0),
        (-0.1, 1.0, 0.0)
    )
    g.tube(rings, first, last, "body")


def add_bill(g, offset):
    rings = []
    for y, top, seam, bottom, radius in GULL["bill_sections"]:
        ring = []
        for x, z in GULL["bill_profile"]:
            h = top - seam if z >= 0.0 else seam - bottom
            local = V((x * radius, y, seam + z * h))
            ring.append(g.vertex(
                local + offset,
                (y, local.z - seam, local.z),
                (abs(x), z, 0.0), local
            ))
        rings.append(ring)

    tip = V(GULL["bill_tip"])
    root = V(GULL["bill_root"])
    first = g.vertex(tip + offset, (tip.y, 0.0, tip.z), ZERO, tip)
    last = g.vertex(root + offset, (root.y, 0.0, root.z), ZERO, root)
    g.tube(rings, first, last, "bill")


def add_face_ridge(g, path, side, offset, mat, sides, flatten):
    centres = [mirrored(p[:3], side) for p in path]
    rings = []

    for i, row in enumerate(path):
        tangent = (
            centres[min(i + 1, len(path) - 1)] -
            centres[max(0, i - 1)]
        ).normalized()
        outward = V((side, 0.0, 0.0))
        axis_a = (outward - tangent * outward.dot(tangent)).normalized()
        axis_b = tangent.cross(axis_a).normalized()
        ring = []

        for j in range(sides):
            a = TAU * j / sides
            p = centres[i] + row[3] * (
                math.cos(a) * axis_a * flatten + math.sin(a) * axis_b
            )
            ring.append(g.vertex(
                p + offset,
                (abs(math.sin(a)), i * 0.65, 0.0),
                (-0.10, 0.0, 0.0), p
            ))
        rings.append(ring)

    p0 = centres[0] - (centres[1] - centres[0]).normalized() * path[0][3] * 1.5
    p1 = centres[-1] + (centres[-1] - centres[-2]).normalized() * path[-1][3] * 2.0
    first = g.vertex(p0 + offset, ZERO, (-0.10, 0.0, 0.0), p0)
    last = g.vertex(p1 + offset, ZERO, (-0.10, 0.0, 0.0), p1)
    g.tube(rings, first, last, mat)


def add_eye(g, side, offset):
    centre = mirrored(GULL["eye_center"], side)
    normal = mirrored(GULL["eye_normal"], side).normalized()
    up = V((0.0, 0.0, 1.0))
    vertical = (up - normal * up.dot(normal)).normalized()
    horizontal = vertical.cross(normal).normalized()
    radius = GULL["eye_radius"]
    rings = []

    for r, depth in GULL["eye_rings"]:
        ring = []
        for j in range(12):
            angle = TAU * j / 12.0
            u, v = r * math.cos(angle), r * math.sin(angle)
            p = centre + normal * depth + radius * (
                horizontal * u + vertical * v
            )
            ring.append(g.vertex(p + offset, (u, v, depth), ZERO, p))
        rings.append(ring)

    back = centre - normal * (radius * 0.62)
    front = centre + normal * GULL["eye_depth"]
    first = g.vertex(back + offset, (0.0, 0.0, -radius), ZERO, back)
    last = g.vertex(front + offset, (0.0, 0.0, GULL["eye_depth"]), ZERO, front)
    g.tube(rings, first, last, "eye")


def add_face(g, seated=False):
    offset = V(GULL["sitting_head_offset"]) if seated else V(ZERO)
    add_bill(g, offset)

    for side in (-1, 1):
        add_face_ridge(g, GULL["gape_path"], side, offset, "gape", 5, 0.90)
        add_eye(g, side, offset)


def add_tail(g, seated=False):
    spec = GULL["tail"]
    sections = spec["sitting"] if seated else spec["flight"]
    count = spec["count"]
    top = []
    bottom = []

    for k, (y, z, width, thick) in enumerate(sections):
        n = count * (4 if k == 2 else 1)
        rows = [[], []]
        for i in range(n + 1):
            f = i / n
            across = 2.0 * f - 1.0
            feather = f * count
            scallop = 0.5 + 0.5 * math.cos(TAU * feather)
            curve = (k / 2.0) ** 2
            yy = y - spec["rounding"] * across * across * curve

            if k == 2:
                yy -= spec["notch"] * scallop
                yy += 0.00022

            zz = z + spec["camber"] * (1.0 - across * across)
            if k == 2:
                zz += 0.0006 * math.sin(TAU * feather)

            half = thick * (1.0 - 0.27 * abs(across))
            for r, sign in enumerate((1, -1)):
                p = (across * width, yy, zz + sign * half)
                idx = g.vertex(
                    p,
                    (feather, k * 0.5, sections[-1][0] - yy),
                    (sign, across, 0.0)
                )
                rows[r].append((f, idx))

        top.append(rows[0])
        bottom.append(rows[1])

    for k in range(2):
        g.strip(top[k], top[k + 1], "tail")
        g.strip(bottom[k], bottom[k + 1], "tail", reverse=True)
        g.quad(
            top[k][0][1], top[k + 1][0][1],
            bottom[k + 1][0][1], bottom[k][0][1],
            "tail", False
        )
        g.quad(
            top[k][-1][1], bottom[k][-1][1],
            bottom[k + 1][-1][1], top[k + 1][-1][1],
            "tail", False
        )

    for k in (0, 2):
        for i in range(len(top[k]) - 1):
            a, b = top[k][i][1], top[k][i + 1][1]
            c, d = bottom[k][i + 1][1], bottom[k][i][1]
            if k == 0:
                g.quad(b, a, d, c, "tail", False)
            else:
                g.quad(a, b, c, d, "tail", False)


def add_feet(g):
    for side in (-1, 1):
        rings = []
        for i, (x, y, z, rx, rz) in enumerate(GULL["feet"]):
            ring = []
            for j in range(6):
                angle = TAU * j / 6.0
                across = math.sin(angle)
                p = (
                    side * (x + rx * across),
                    y - 0.0015 * across * across * saturate((i - 3) / 3.0),
                    z + rz * math.cos(angle)
                )
                ring.append(g.vertex(
                    p, (across, i / 6.0, math.cos(angle)), (y, rx, rz)
                ))
            rings.append(ring)

        x, y, z, rx, rz = GULL["feet"][0]
        first = g.vertex((side * x, y - rx, z), ZERO)
        last = g.vertex(mirrored(GULL["foot_end"], side), (0.0, 1.0, 0.0))
        g.tube(rings, first, last, "feet")


def body():
    g = BirdMesh(GULL["name"])
    add_body_shell(g)
    add_tail(g)
    add_feet(g)
    add_face(g)
    return g.finish()


def wing(side):
    origin = mirrored(GULL["shoulder"], side)
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    g = BirdMesh(name, origin)
    stations = GULL["wing_stations"]
    profile = GULL["wing_profile"]
    surf = GULL["surface"]
    start = GULL["wing_primary_start"]
    n = len(stations)

    def airfoil_vertex(i, fraction, row, sign, tip_index=None):
        a = stations[i]
        b = stations[min(n - 1, i + 1)]
        lx, ly, h, thickness, tx, ty, black_length = [
            lerp(a[j], b[j], fraction) for j in range(7)
        ]

        t, thickness_factor, camber_factor = profile[row]
        dx, dy = tx - lx, ty - ly
        chord = math.sqrt(dx * dx + dy * dy)
        q = i + fraction
        primary = saturate((q - 13.0) / 10.0)

        x = lerp(lx, tx, t)
        y = lerp(ly, ty, t)
        extension = 0.0

        # Curve the distal leading edge and let the neighbouring
        # primary shafts follow it progressively less strongly.
        outer = saturate((q - 20.0) / 3.0)
        bow = GULL["wing_outer_bow"] * outer * outer * math.sin(PI * t)
        x += bow * 0.40
        y -= bow

        cap_distance = -0.040
        cap_weight = 0.0

        if row == 5:
            if i >= start and i < n - 1 and tip_index is not None:
                primary_index = i - start
                tip = GULL["primary_tips"][primary_index][tip_index]
                extension = math.hypot(tip[0] - x, tip[1] - y)
                x, y = tip
                cap_weight = (0.52, 1.0, 0.72)[tip_index]
                cap_distance = GULL["primary_white_lengths"][primary_index] * cap_weight
            elif i < start and fraction > 0.0:
                extension = GULL["wing_secondary_scallop"]
                if i < 2:
                    extension *= 0.25
                x += dx / chord * extension
                y += dy / chord * extension
            elif i >= start:
                cap_distance = -0.008

        if q >= start and row < 5:
            cap_distance = -(1.0 - t) * chord
        if q >= n - 1:
            cap_distance = 0.009 - math.hypot(0.700 - x, 0.025 - y)

        outward = max(0.0, x - lx)
        droop = outward * (0.032 + 0.046 * primary)
        root_blend = saturate((lx - 0.018) / 0.047)

        camber = GULL["wing_camber"] * camber_factor
        camber *= min(1.0, chord / 0.145)
        camber *= min(1.0, thickness / 0.011)
        camber *= 0.34 + 0.66 * root_blend

        z = h + camber - GULL["wing_trailing_drop"] * t - droop
        half = 0.5 * thickness * thickness_factor
        half += 0.5 * GULL["wing_trailing_thickness"] * t ** 3
        if row == 0:
            half = 0.0

        z += sign * half
        if row == 5 and q >= start:
            z += 0.0013 * math.sin(PI * fraction)
            z -= extension * 0.035

        anatomical = V((x, y, z))
        p = mirrored(anatomical, side) - origin
        distance = (1.0 - t) * chord

        black_field = black_length - distance
        if q < start:
            black_field = -0.10

        leading_field = min(
            surf["leading_white"] - t * chord,
            GULL["wing_arm_end"] - lx
        )

        trailing_field = surf["trailing_white"] - distance
        if q > start:
            trailing_field -= min(0.055, (q - start) * 0.042)

        if q < 2.0:
            trailing_field = min(trailing_field, -0.015)
            leading_field = min(leading_field, -0.015)

        return g.vertex(
            p,
            (q, t, distance),
            (black_field, leading_field, trailing_field),
            anatomical,
            (cap_distance, primary, cap_weight)
        )

    rows = []
    row_defs = [
        (0, 0), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1),
        (5,-1), (4,-1), (3,-1), (2,-1), (1,-1),
    ]

    for row, sign in row_defs:
        line = []
        for i in range(n):
            line.append((float(i), airfoil_vertex(i, 0.0, row, sign)))

            if i == n - 1:
                continue

            if row in (3, 4):
                line.append((
                    i + 0.5, airfoil_vertex(i, 0.5, row, sign)
                ))

            if row == 5:
                if i >= start:
                    for j, fraction in enumerate(GULL["primary_fractions"]):
                        line.append((
                            i + fraction,
                            airfoil_vertex(i, fraction, row, sign, j)
                        ))
                else:
                    line.append((
                        i + 0.5, airfoil_vertex(i, 0.5, row, sign)
                    ))
        rows.append(line)

    for j in range(len(rows)):
        k = (j + 1) % len(rows)
        if j < 5:
            mat = "wing_top"
        elif j == 5:
            mat = "wing_rim"
        else:
            mat = "wing_under"
        g.strip(rows[j], rows[k], mat, smooth=(j != 5))

    root = V(GULL["wing_root_pole"])
    pole = g.vertex(
        mirrored(root, side) - origin,
        (-1.0, 0.48, 0.046),
        (-0.10,-0.03,-0.03),
        root, (-0.10, 0.0, 0.0)
    )

    for j in range(len(rows)):
        k = (j + 1) % len(rows)
        g.tri(
            pole, rows[j][0][1], rows[k][0][1],
            "wing_top" if j < 5 else "wing_under"
        )

    top = [rows[i][-1][1] for i in (0, 1, 2, 3, 4, 5)]
    bot = [rows[i][-1][1] for i in (0, 10, 9, 8, 7, 6)]
    g.tri(top[0], bot[1], top[1], "wing_rim", False)

    for i in range(1, 5):
        g.quad(
            top[i], bot[i], bot[i + 1], top[i + 1],
            "wing_rim", False
        )

    obj = g.finish()
    obj.rotation_mode = 'XYZ'
    return obj


def add_folded_wing(g, side):
    rings = []
    sections = GULL["folded_sections"]
    end_y = GULL["folded_end"][1]

    for k, (y, ix, iz, ox, oz, bow, thick) in enumerate(sections):
        normal = V((iz - oz, 0.0, ox - ix)).normalized()
        ring = []

        for j in range(12):
            angle = TAU * j / 12.0
            s = 0.5 - 0.5 * math.cos(angle)
            arch = 4.0 * s * (1.0 - s)
            p = V((lerp(ix, ox, s), y, lerp(iz, oz, s)))
            p += normal * (bow * arch + thick * math.sin(angle))

            t = (y - sections[0][0]) / (end_y - sections[0][0])
            p.y -= 0.012 * s * s * t * t

            feather = 7.5 * s + 1.1 * (1.0 - t)
            distance = end_y - y
            crescent = GULL["folded_crescent"] - distance
            crescent += 0.065 * s ** 2.25
            crescent += 0.006 * math.sin(PI * s)

            anatomical = p.copy()
            p.x *= side

            ring.append(g.vertex(
                p, (feather, t, distance),
                (-0.12, -0.10, crescent),
                anatomical,
                (s, math.sin(angle), t)
            ))
        rings.append(ring)

    front = V(GULL["folded_front"])
    end = V(GULL["folded_end"])

    first = g.vertex(
        mirrored(front, side), (3.5, 0.0, 0.3),
        (-0.10,-0.10,-0.30), front
    )
    last = g.vertex(
        mirrored(end, side), (3.5, 1.0, 0.0),
        (-0.10,-0.10, 0.02), end
    )
    g.tube(rings, first, last, "folded")

    for index, primary in enumerate(GULL["folded_primaries"]):
        rings = []
        end = V(primary[-1])
        lift = GULL["folded_crossing_lift"] if side > 0 else 0.0

        for k, (x, y, z, rx, rz) in enumerate(primary[:-1]):
            t = k / 3.0
            ring = []

            for j in range(6):
                angle = TAU * j / 6.0
                across = math.sin(angle)
                p = V((
                    x + rx * across,
                    y - 0.0025 * across * across,
                    z + rz * math.cos(angle) + lift * t * t
                ))
                p.z -= 0.32 * rx * across
                p.z += 0.0012 * (1.0 - across * across)

                distance = end.y - p.y
                flow = (across * 0.5 + 0.5, t, distance)
                field = (
                    p.y - GULL["folded_black_start"] + 0.006 * index,
                    float(index), across
                )

                ring.append(g.vertex(
                    mirrored(p, side), flow, field, p,
                    (across, t, float(index))
                ))
            rings.append(ring)

        start = V(primary[0][:3])
        start.y -= 0.012
        end.z += lift

        first = g.vertex(
            mirrored(start, side),
            (0.5, 0.0, end.y - start.y),
            (-0.10, float(index), 0.0), start
        )
        last = g.vertex(
            mirrored(end, side), (0.5, 1.0, 0.0),
            (0.10, float(index), 0.0), end
        )
        g.tube(rings, first, last, "folded_primary")


def sitting():
    g = BirdMesh("Move_Sitting")
    add_body_shell(g, seated=True)
    add_tail(g, seated=True)
    for side in (-1, 1):
        add_folded_wing(g, side)
    add_face(g, seated=True)
    obj = g.finish(location=GULL["sitting_origin"])
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# Procedural materials. All anatomical fields are stored on the mesh.
# The shaders have one Principled BSDF and use only bakeable channels.

class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new("Kittiwake_" + name)
        self.material.use_nodes = True
        self.nodes = self.material.node_tree.nodes
        self.links = self.material.node_tree.links
        self.nodes.clear()
        self.count = 0
        self.cache = {}
        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.bsdf.inputs["Roughness"].default_value = 0.8
        self.links.new(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])
        self.output.location = (1800, 150)
        self.bsdf.location = (1450, 150)

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (
            -4000 + 210 * (self.count // 14),
            1450 - 240 * (self.count % 14),
        )
        self.count += 1
        return n

    def put(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, mathutils.Vector)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def div(self, a, b):
        return self.math('DIVIDE', a, b)

    def abs(self, a):
        return self.math('ABSOLUTE', a)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def clamp(self, a):
        return self.math('MULTIPLY', a, 1.0, True)

    def invert(self, a):
        return self.sub(1.0, a)

    def fract(self, a):
        return self.math('FRACT', a)

    def cos(self, a):
        return self.math('COSINE', a)

    def square(self, a):
        return self.mul(a, a)

    def ramp(self, value, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs[0], value)
        self.put(n.inputs[1], lo)
        self.put(n.inputs[2], hi)
        self.put(n.inputs[3], 0.0)
        self.put(n.inputs[4], 1.0)
        return n.outputs[0]

    def mix(self, a, b, factor):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def tint(self, base, amount):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[1], base)
        self.put(n.inputs[2], amount)
        return n.outputs[0]

    def combine(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def attribute(self, name):
        if name not in self.cache:
            n = self.node("ShaderNodeAttribute")
            n.attribute_type = 'GEOMETRY'
            n.attribute_name = name
            split = self.node("ShaderNodeSeparateXYZ")
            self.links.new(n.outputs["Vector"], split.inputs[0])
            self.cache[name] = (
                n.outputs["Vector"],
                split.outputs["X"],
                split.outputs["Y"],
                split.outputs["Z"],
            )
        return self.cache[name]

    def noise(self, vector, scale, detail=2.0, roughness=0.55):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], vector)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        return n.outputs["Fac"]

    def ellipse(self, x, y, cx, cy, rx, ry, softness=0.12):
        xx = self.div(self.sub(x, cx), rx)
        yy = self.div(self.sub(y, cy), ry)
        d = self.add(self.square(xx), self.square(yy))
        return self.invert(self.ramp(d, 1.0 - softness, 1.0 + softness))

    def finish(self, base, roughness, height=None, distance=0.0003, strength=0.25):
        self.put(self.bsdf.inputs["Base Color"], base)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        self.bsdf.inputs["Metallic"].default_value = 0.0

        if height is not None:
            bump = self.node("ShaderNodeBump")
            bump.inputs["Distance"].default_value = distance
            bump.inputs["Strength"].default_value = strength
            self.put(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        return self.material


def feather_cells(s, u, v, variation):
    """Feathers laid like shingles, round tips toward the tail. Returns tone (about .46 is neutral) and relief."""
    v = s.add(v, s.mul(s.sub(variation, 0.5), 0.55))
    row = s.math('FLOOR', v)
    phase = s.sub(v, row)

    def tip(line):
        shift = s.add(u, s.fract(s.mul(line, 0.5)))
        column = s.math('FLOOR', shift)
        w = s.sub(s.sub(shift, column), 0.5)
        own = s.math('SINE', s.add(s.mul(line, 12.99), s.mul(column, 78.23)))
        own = s.fract(s.mul(own, 437.58))
        reach = s.sub(0.62, s.mul(s.square(w), 1.7))
        return s.add(reach, s.mul(s.sub(own, 0.5), 0.17)), own

    reach, tone = tip(s.sub(row, 1.0))
    reach_own, tone_own = tip(row)
    gap = s.sub(reach, phase)
    covered = s.ramp(gap, -0.07, 0.07)
    left = s.add(s.mul(gap, covered), s.mul(s.sub(s.add(reach_own, 1.0), phase), s.invert(covered)))
    tone = s.add(s.mul(tone, covered), s.mul(tone_own, s.invert(covered)))
    fringe = s.invert(s.ramp(left, 0.03, 0.26))
    shadow = s.mul(s.invert(covered), s.ramp(gap, -0.30, 0.0))
    shade = s.add(0.44, s.mul(s.sub(tone, 0.5), 0.50))
    shade = s.add(shade, s.sub(s.mul(fringe, 0.26), s.mul(shadow, 0.62)))
    relief = s.sub(s.sub(1.0, s.mul(left, 0.55)), s.mul(shadow, 0.35))
    return shade, relief


def body_material():
    s = Surface("Summer_plumage")
    _, u, v, size = s.attribute("FeatherFlow")
    _, border, maturity, radius = s.attribute("FeatherField")
    spec = GULL["surface"]

    tract = s.combine(u, v, s.mul(size, 0.5))
    variation = s.noise(tract, 0.68, 2.0)
    grain = s.noise(
        s.combine(s.mul(u, 2.1), s.mul(v, 0.67), size),
        1.55, 2.0
    )

    cells, relief = feather_cells(s, u, v, variation)
    border = s.add(border, s.mul(s.sub(variation, 0.5), 0.0080))
    border = s.add(border, s.mul(s.sub(cells, 0.5), 0.0040))
    width = spec["mantle_fade"] * 0.5
    grey = s.ramp(border, -width, width)

    pale = s.mix(linear_colour("white_shadow"), linear_colour("white"), 0.94)
    base = s.mix(pale, linear_colour("mantle"), grey)

    strength = s.add(0.045, s.mul(grey, 0.205))
    tonal = s.mul(s.sub(cells, 0.46), strength)
    tonal = s.add(tonal, s.mul(s.sub(grain, 0.5), 0.13))
    tonal = s.add(tonal, s.mul(s.sub(variation, 0.5), 0.14))
    base = s.tint(base, s.add(1.0, tonal))

    feather_height = s.add(s.mul(relief, 0.76), s.mul(grain, 0.24))
    strands = s.noise(s.combine(s.mul(u, 5.0), s.mul(v, 0.9), size), 1.4, 3.0)
    feather_height = s.add(s.mul(feather_height, s.add(0.10, s.mul(grey, 0.90))), s.mul(strands, 0.35))
    base = s.tint(base, s.add(0.94, s.mul(strands, 0.12)))
    roughness = s.add(0.765, s.mul(variation, 0.095))

    return s.finish(
        base, roughness, feather_height,
        spec["body_relief"], 0.60
    )


def flight_feather_pattern(s, u, t, variation):
    bend = s.mul(s.mul(t, s.invert(t)), 0.20)
    fi = s.add(u, bend)
    cross = s.sub(s.fract(fi), 0.5)
    centre = s.abs(cross)

    shaft = s.invert(s.ramp(centre, 0.030, 0.098))
    shaft = s.mul(shaft, s.ramp(t, 0.28, 0.53))
    shaft = s.mul(shaft, s.invert(s.ramp(t, 0.93, 1.0)))

    seam = s.ramp(centre, 0.365, 0.50)
    rounded = s.cos(s.mul(cross, PI))
    grain_coordinates = s.combine(
        s.mul(fi, 2.7),
        s.add(s.mul(t, 8.0), s.mul(centre, 2.1)),
        0.0
    )
    grain = s.noise(grain_coordinates, 1.18, 2.0)
    vane = s.add(s.mul(rounded, 0.60), s.mul(grain, 0.22))
    vane = s.add(vane, s.mul(shaft, 0.18))
    return shaft, seam, vane, grain


def wing_material(underside=False, folded=False, rim=False):
    suffix = "Folded_coverts" if folded else (
        "Feather_edges" if rim else (
            "Underwing" if underside else "Upperwing"
        )
    )

    s = Surface(suffix)
    _, u, t, distance = s.attribute("FeatherFlow")
    _, black_field, leading_field, trailing_field = s.attribute("FeatherField")
    _, x, y, z = s.attribute("Anatomy")
    _, cap_distance, primary, cap_weight = s.attribute("FeatherDetail")
    spec = GULL["surface"]

    tract = s.combine(u, s.mul(t, 5.6), 0.0)
    variation = s.noise(tract, 1.05, 2.0)
    irregularity = s.mul(s.sub(variation, 0.5), 0.0048)

    shaft, seam, vane, grain = flight_feather_pattern(s, u, t, variation)

    covert_u = s.add(s.mul(u, 1.58), s.mul(t, 0.37))
    covert_v = s.mul(t, 5.20 if not folded else 4.20)
    covert_v = s.add(covert_v, s.mul(s.cos(s.mul(u, 0.53)), 0.13))
    cells, relief = feather_cells(s, covert_u, covert_v, variation)

    limit = 0.655 if folded else spec["coverts_end"]
    boundary = s.add(t, s.mul(s.sub(cells, 0.5), 0.066))
    coverts = s.invert(s.ramp(boundary, limit - 0.042, limit + 0.042))

    if underside:
        flight_colour = linear_colour("underwing")
        covert_colour = linear_colour("white")
    else:
        flight_colour = linear_colour("mantle")
        covert_colour = linear_colour("mantle")

    base = s.mix(flight_colour, covert_colour, coverts)

    vane_tone = s.add(
        s.mul(s.sub(grain, 0.5), 0.20),
        s.mul(shaft, 0.07)
    )
    vane_tone = s.sub(vane_tone, s.mul(seam, 0.24))

    covert_tone = s.mul(s.sub(cells, 0.44), 0.10 if underside else 0.24)
    tone = s.add(
        s.mul(vane_tone, s.invert(coverts)),
        s.mul(covert_tone, coverts)
    )
    tone = s.add(tone, s.mul(s.sub(variation, 0.5), 0.15))
    base = s.tint(base, s.add(1.0, tone))
    if not folded and not underside:
        base = s.mix(base, linear_colour("white"), s.mul(s.ramp(x, 0.330, 0.560), 0.42))

    w = spec["border"] * 0.5
    trailing = s.ramp(s.add(trailing_field, irregularity), -w, w)

    if folded:
        white = trailing
    else:
        leading = s.ramp(s.add(leading_field, irregularity), -w, w)
        white = s.maximum(trailing, leading)

    white_plumage = s.tint(
        linear_colour("white"),
        s.add(0.993, s.mul(s.sub(grain, 0.5), 0.024))
    )
    base = s.mix(base, white_plumage, white)

    if not folded:
        cut = s.sub(s.add(x, s.mul(y, 0.30)), 0.5750)
        black_field = s.mul(s.add(cut, s.mul(irregularity, 1.5)), 0.55)
        black_field = s.add(
            black_field,
            s.add(s.mul(s.sub(seam, 0.45), 0.004), s.mul(s.sub(s.abs(s.sub(s.fract(u), 0.5)), 0.25), -0.016))
        )
        black = s.ramp(black_field, -w, w)

        dark = linear_colour("black_under" if underside else "black")
        pigment = s.add(0.99, s.mul(s.sub(grain, 0.5), 0.55))
        pigment = s.add(pigment, s.mul(shaft, 0.35))
        pigment = s.sub(pigment, s.mul(seam, 0.35))
        dark = s.tint(dark, pigment)
        base = s.mix(base, dark, black)

        tip = s.ramp(cap_distance, -0.0018, 0.0018)
        tip = s.maximum(tip, s.ramp(x, 0.690, 0.695))

        spot_noise = s.noise(s.combine(s.mul(x, 95.0), s.mul(y, 95.0), 2.0), 1.0, 2.0)
        spot_shift = s.mul(s.sub(spot_noise, 0.5), 0.0065)
        slant = s.add(s.sub(y, s.mul(x, 0.34)), spot_shift)
        reach = s.add(x, spot_shift)
        mirrors = []
        for cx, cy, rx, ry in GULL["wing_spots"]:
            mirrors.append(s.ellipse(reach, slant, cx, cy - 0.34 * cx, rx, ry, 0.30))

        mirror = s.maximum(mirrors[0], mirrors[1])
        mirror = s.mul(mirror, s.invert(s.mul(seam, 0.55)))
        white_pattern = s.maximum(tip, mirror)
        base = s.mix(base, white_plumage, s.mul(s.mul(black, white_pattern), 0.0))

    height = s.add(
        s.mul(relief, coverts),
        s.mul(vane, s.invert(coverts))
    )
    roughness = s.add(0.755, s.mul(variation, 0.095))

    if rim:
        return s.finish(base, roughness)

    return s.finish(
        base, roughness, height,
        spec["wing_relief"], 0.60
    )


def folded_primary_material():
    s = Surface("Folded_primaries")
    _, u, t, distance = s.attribute("FeatherFlow")
    _, black_field, index, across = s.attribute("FeatherField")

    variation = s.noise(s.combine(u, s.mul(t, 4.0), index), 1.65, 2.0)
    shaft = s.invert(s.ramp(s.abs(across), 0.065, 0.24))
    black = s.ramp(
        s.add(black_field, s.mul(s.sub(variation, 0.5), 0.004)),
        -0.0025, 0.0025
    )

    dark = s.tint(
        linear_colour("black"),
        s.add(0.96, s.mul(shaft, 0.11))
    )
    base = s.mix(linear_colour("mantle"), dark, black)

    edge = s.add(distance, s.mul(s.square(across), 0.0045))
    tip = s.invert(s.ramp(
        edge,
        GULL["folded_white_tip"] - 0.002,
        GULL["folded_white_tip"] + 0.002
    ))

    mirror = s.ellipse(
        across, distance, 0.0, GULL["folded_mirror_distance"],
        0.76, 0.0100, 0.25
    )
    mirror = s.mul(mirror, 0.0)
    base = s.mix(base, linear_colour("white"), s.maximum(tip, mirror))

    height = s.add(s.mul(shaft, 0.37), s.mul(variation, 0.63))
    return s.finish(base, 0.79, height, 0.00029, 0.29)


def tail_material():
    s = Surface("Tail_rectrices")
    _, u, t, distance = s.attribute("FeatherFlow")
    variation = s.noise(s.combine(u, s.mul(t, 4.0), 0.0), 1.2, 2.0)
    shaft, seam, vane, grain = flight_feather_pattern(s, u, t, variation)

    subtle = s.add(0.995, s.mul(s.sub(grain, 0.5), 0.025))
    subtle = s.sub(subtle, s.mul(seam, 0.026))
    subtle = s.add(subtle, s.mul(shaft, 0.015))
    base = s.tint(linear_colour("white"), subtle)

    return s.finish(
        base, 0.805, vane, GULL["surface"]["tail_relief"], 0.31
    )


def bill_material():
    s = Surface("Summer_bill")
    _, y, seam, z = s.attribute("FeatherFlow")
    _, side, profile, unused = s.attribute("FeatherField")

    upper = s.ramp(seam, -0.0025, 0.0060)
    base = s.mix(linear_colour("bill"), linear_colour("bill_top"), upper)
    tip = s.invert(s.ramp(y, -0.2980, -0.2885))
    base = s.mix(base, linear_colour("bill_tip"), tip)

    cy, cz, ry, rz = GULL["bill_red"]
    red = s.ellipse(y, z, cy, cz, ry, rz, 0.20)
    red = s.mul(red, s.invert(s.ramp(seam, -0.0010, 0.0003)))
    base = s.mix(base, linear_colour("spot"), red)

    cy, cz, ry, rz = GULL["nostril"]
    nostril_z = s.add(z, s.mul(s.sub(y, cy), 0.082))
    nostril = s.ellipse(y, nostril_z, cy, cz, ry, rz, 0.33)
    nostril = s.mul(nostril, s.ramp(side, 0.42, 0.78))
    base = s.mix(base, linear_colour("nostril"), nostril)

    width = GULL["bill_line_halfwidth"]
    line = s.invert(s.ramp(s.abs(seam), width * 0.42, width * 1.65))
    line = s.mul(line, s.ramp(y, -0.2980, -0.2930))
    line = s.mul(line, s.ramp(side, 0.45, 0.83))
    base = s.mix(base, linear_colour("gape"), line)

    texture = s.noise(
        s.combine(s.mul(y, 48.0), s.mul(z, 110.0), side),
        1.7, 2.0
    )
    base = s.tint(base, s.add(0.86, s.mul(texture, 0.26)))
    height = s.sub(s.mul(texture, 0.20), s.mul(line, 0.32))
    height = s.sub(height, s.mul(nostril, 0.55))

    return s.finish(base, s.add(0.36, s.mul(texture, 0.16)), height, 0.00030, 0.45)


def eye_material():
    s = Surface("Pale_iris_and_cornea")
    _, x, y, depth = s.attribute("FeatherFlow")
    radius = s.math('SQRT', s.add(s.square(x), s.square(y)))

    variation = s.noise(s.combine(x, y, 0.0), 4.8, 2.0)
    iris = s.mix(
        linear_colour("iris_inner"), linear_colour("iris"),
        s.ramp(radius, 0.32, 0.74)
    )
    iris = s.tint(iris, s.add(0.973, s.mul(variation, 0.054)))

    pupil = GULL["eye_pupil_fraction"]
    base = s.mix(
        linear_colour("pupil"), iris,
        s.ramp(radius, pupil - 0.035, pupil + 0.035)
    )

    iris_edge = GULL["eye_iris_fraction"]
    base = s.mix(
        base, linear_colour("orbital"),
        s.ramp(radius, iris_edge - 0.035, iris_edge + 0.035)
    )

    ring_edge = GULL["eye_ring_fraction"]
    base = s.mix(
        base, linear_colour("eyelid"),
        s.ramp(radius, ring_edge - 0.035, ring_edge + 0.025)
    )

    roughness = s.add(0.135, s.mul(s.ramp(radius, 0.76, 0.96), 0.25))
    return s.finish(base, roughness)


def feet_material():
    s = Surface("Tucked_pink_feet")
    _, u, t, z = s.attribute("FeatherFlow")
    variation = s.noise(s.combine(u, s.mul(t, 5.0), z), 1.9, 2.0)

    base = s.mix(linear_colour("feet"), linear_colour("feet_light"), variation)
    folds = s.cos(s.mul(u, 3.0 * PI))
    folds = s.mul(s.add(0.5, s.mul(folds, 0.5)), s.ramp(t, 0.53, 0.80))
    base = s.tint(base, s.add(0.965, s.mul(folds, 0.065)))
    base = s.mix(base, linear_colour("claw"), s.ramp(t, 0.965, 1.0))

    return s.finish(base, 0.59, folds, 0.00032, 0.30)


def feather_material():
    def install(key, material):
        MAT[key] = len(MATERIALS)
        MATERIALS.append(material)

    install("body", body_material())
    install("wing_top", wing_material())
    install("wing_under", wing_material(underside=True))
    install("wing_rim", wing_material(rim=True))
    install("folded", wing_material(folded=True))
    install("folded_primary", folded_primary_material())
    install("tail", tail_material())
    install("bill", bill_material())
    install("eye", eye_material())
    install("feet", feet_material())

    gape = Surface("Gape")
    install("gape", gape.finish(linear_colour("gape"), 0.49))


def build_gull():
    feather_material()

    main = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    for obj in (left, right, floating):
        obj.parent = main

    triangles = 0
    for obj in OBJECTS:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)

        check = bmesh.new()
        check.from_mesh(mesh)
        bad_edges = sum(1 for edge in check.edges if not edge.is_manifold)
        check.free()

        if bad_edges:
            raise RuntimeError(
                "%s contains %d non-manifold edges" % (obj.name, bad_edges)
            )

    if len(OBJECTS) != 4:
        raise RuntimeError("Expected four separate meshes.")

    if triangles > GULL["triangle_limit"]:
        raise RuntimeError(
            "Triangle budget exceeded (%d of %d)" %
            (triangles, GULL["triangle_limit"])
        )

    bpy.context.view_layer.update()
    return main, left, right, floating


build_gull()
