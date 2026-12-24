import bpy
import bmesh
import mathutils
import math
import random


# Dimensional design data are in millimetres.
# Palette values are in sRGB. Mesh coordinates are written in metres.
SPECIES = {
    "name": "ArcticTern",
    "seed": 713905,
    "unit": 0.001,
    "shoulder": (24.0, -45.0, 12.0),

    "palette": {
        "cap": (30, 28, 27),
        "cap_lustre": (43, 41, 39),
        "back": (173, 181, 188),
        "breast": (190, 195, 198),
        "cheek": (229, 228, 222),
        "rump": (225, 225, 220),
        "tail": (225, 225, 220),
        "tail_edge": (82, 86, 89),
        "wing": (176, 184, 190),
        "primary": (215, 218, 217),
        "underwing": (225, 225, 220),
        "secondary_tip": (227, 226, 221),
        "trailing": (68, 73, 78),
        "bill": (150, 28, 30),
        "bill_light": (165, 35, 34),
        "bill_seam": (103, 22, 24),
        "foot": (150, 29, 30),
        "foot_light": (168, 42, 36),
        "eye": (22, 20, 19),
        "iris": (39, 33, 29),
        "glint": (181, 186, 183),
    },

    # y, half breadth, centre height, half depth, cap boundary height.
    "body_sections": [
        (-145.0,  3.0, 14.20,  3.40, 12.95),
        (-144.0,  5.5, 14.70,  5.80, 13.20),
        (-142.0,  8.8, 15.25,  8.90, 13.60),
        (-139.0, 12.0, 15.80, 12.00, 14.00),
        (-135.0, 14.6, 16.10, 14.30, 14.30),
        (-131.0, 16.3, 16.20, 15.70, 14.55),
        (-127.0, 17.0, 16.10, 16.30, 14.70),
        (-123.0, 17.1, 15.80, 16.35, 14.75),
        (-119.0, 16.9, 15.20, 16.00, 14.55),
        (-114.0, 16.3, 14.10, 15.25, 14.35),
        (-109.0, 15.7, 12.70, 14.35, 14.40),
        (-104.0, 15.4, 11.10, 13.85, 14.90),
        ( -98.0, 15.8,  9.35, 14.10, 16.15),
        ( -92.0, 16.9,  7.55, 15.40, 19.15),
        ( -86.0, 18.6,  5.85, 17.30, 24.70),
        ( -80.0, 20.7,  4.10, 19.55, 32.00),
        ( -74.0, 23.1,  2.60, 21.85, 40.00),
        ( -68.0, 25.5,  1.25, 24.10, 50.00),
        ( -61.0, 27.8,  0.35, 26.30, 55.00),
        ( -54.0, 29.2, -0.25, 28.00, 55.00),
        ( -46.0, 30.0, -0.55, 29.00, 55.00),
        ( -38.0, 30.2, -0.80, 28.90, 55.00),
        ( -28.0, 29.5, -0.95, 27.85, 55.00),
        ( -17.0, 28.0, -0.85, 25.60, 55.00),
        (  -5.0, 25.4, -0.30, 22.30, 55.00),
        (   8.0, 22.0,  0.20, 18.50, 55.00),
        (  20.0, 18.6,  0.65, 14.60, 55.00),
        (  31.0, 15.5,  1.05, 10.80, 55.00),
        (  41.0, 12.7,  1.35,  7.65, 55.00),
        (  50.0, 10.1,  1.55,  5.00, 55.00),
        (  57.0,  7.8,  1.65,  3.05, 55.00),
        (  62.0,  5.6,  1.70,  1.85, 55.00),
        (  65.0,  2.7,  1.75,  1.05, 55.00),
    ],
    "body_front": (0.0, -145.65, 14.15),
    "body_end": (0.0, 67.0, 1.8),
    "body_sides": 16,
    "shoulder_swelling": (2.45, -46.0, 17.5, 11.0, 10.8),

    # y, half width, centre height, half depth.
    "bill_sections": [
        (-140.0, 3.95, 14.05, 4.15),
        (-144.0, 3.80, 14.10, 4.00),
        (-149.0, 3.20, 14.10, 3.45),
        (-156.0, 2.48, 13.98, 2.78),
        (-164.0, 1.67, 13.65, 1.92),
        (-171.0, 0.72, 13.12, 0.85),
    ],
    "bill_base": (0.0, -138.8, 14.0),
    "bill_tip": (0.0, -175.0, 12.65),
    "bill_sides": 8,

    "eye": {
        "y": -127.4,
        "z": 17.15,
        "radius_y": 2.50,
        "radius_z": 2.35,
        "rise": 0.35,
        "inset": 0.45,
        "sides": 12,
        "glint": (-0.67, 0.73, 0.43),
    },
    "face_detail": (-139.0, -114.0, 8.0, 25.0),

    # y, lateral centre, half width, centre height, half thickness.
    "streamer": [
        ( 27.0,  9.5, 5.80,  2.20, 1.65),
        ( 43.0, 13.8, 7.85,  2.25, 1.55),
        ( 62.0, 18.1, 8.00,  2.10, 1.35),
        ( 85.0, 22.7, 7.05,  1.65, 1.13),
        (111.0, 27.8, 5.95,  0.95, 0.94),
        (139.0, 33.4, 4.20,  0.05, 0.73),
        (162.0, 37.6, 2.10, -0.82, 0.48),
    ],
    "streamer_base": (8.0, 24.5, 2.0),
    "streamer_tip": (40.0, 175.0, -1.35),

    # Root x, tip x, tip y, stacking height, maximum half width.
    "rectrices": [
        (0.85,  1.35,  86.0, 1.13, 4.65),
        (2.50,  5.65,  89.4, 1.32, 4.95),
        (4.15, 10.70,  94.4, 1.51, 5.35),
        (5.95, 16.35, 101.6, 1.70, 5.65),
        (7.80, 22.20, 111.3, 1.89, 5.85),
    ],
    "rectrix_base_y": 29.0,
    "rectrix_sections": [
        (0.08, 0.66, 1.40),
        (0.52, 1.00, 1.14),
        (0.90, 0.70, 0.78),
    ],
    "tail_profile": [
        (-1.00, -0.02),
        (-0.42,  0.83),
        ( 0.42,  0.98),
        ( 1.00,  0.03),
        ( 0.42, -0.66),
        (-0.42, -0.75),
    ],

    # Tarsus follows the rising underside of the rump.
    "ankle": [
        (6.30, 12.0, -13.65, 1.65, 1.60),
        (6.65, 21.5, -13.15, 1.40, 1.38),
        (6.95, 29.5, -10.45, 1.21, 1.15),
    ],
    "ankle_start": (6.1, 8.0, -12.2),
    "ankle_end": (7.0, 33.5, -8.65),
    "foot_outline": [
        (-1.10, 28.9),
        (-2.70, 35.8),
        (-3.40, 43.2),
        (-0.85, 41.7),
        ( 0.10, 46.1),
        ( 1.80, 42.3),
        ( 3.85, 44.4),
        ( 3.05, 36.5),
        ( 1.15, 28.9),
    ],
    "foot_centre": (7.0, 37.0, -7.60),
    "foot_slope": 0.405,
    "foot_edge_depth": 0.35,
    "foot_mid_depth": 0.84,

    # Leading x,y, trailing x,y, feather index, wing centre height.
    # The recessed trailing stations cut the primary silhouettes directly.
    "wing_sections": [
        (  6.0,-56.0,   6.0,-34.0, -1.50,12.00),
        (  9.0,-64.0,   9.0,-25.0, -1.15,12.00),
        ( 14.0,-71.8,  14.0,-13.0, -0.75,12.00),
        ( 19.0,-76.5,  19.0, -4.0, -0.35,12.00),
        ( 24.0,-79.0,  24.0,  1.0,  0.00,12.00),
        ( 32.0,-78.1,  32.3,  1.65, 0.51,12.10),
        ( 40.0,-77.1,  40.0,  0.65, 1.00,12.24),
        ( 48.0,-76.1,  48.5,  1.10, 1.54,12.37),
        ( 56.0,-75.5,  56.0,  0.05, 2.00,12.46),
        ( 64.0,-75.3,  64.5,  0.32, 2.48,12.50),
        ( 72.0,-75.7,  72.0, -0.80, 3.00,12.46),
        ( 81.0,-77.3,  81.5, -1.15, 3.55,12.32),
        ( 89.0,-79.7,  89.0, -3.05, 4.00,12.15),
        ( 98.0,-83.0,  98.5, -4.05, 4.52,11.98),
        (107.0,-86.5, 107.0, -6.85, 5.00,11.83),
        (116.0,-89.1, 116.5, -9.00, 5.53,11.73),
        (125.0,-90.0, 125.0,-11.50, 6.00,11.65),

        (127.0,-89.9, 136.0,-10.25, 6.54,11.63),
        (129.0,-89.5, 146.0, -9.50, 7.00,11.60),
        (131.0,-89.0, 158.0, -6.95, 7.56,11.55),
        (133.5,-88.4, 169.0, -6.10, 8.00,11.50),
        (136.0,-87.7, 181.0, -2.50, 8.53,11.46),
        (139.0,-86.9, 193.0, -1.15, 9.00,11.42),
        (142.0,-86.0, 206.0,  2.95, 9.58,11.40),
        (145.0,-85.0, 219.0,  4.45,10.00,11.36),
        (149.0,-83.5, 234.0,  9.25,10.59,11.34),
        (154.0,-81.8, 246.0, 11.10,11.00,11.32),

        (160.0,-79.7, 274.0, 18.80,11.80,11.30),
        (164.0,-78.2, 271.0, 14.50,12.00,11.28),
        (172.0,-75.2, 303.0, 24.50,12.81,11.26),
        (177.0,-73.2, 299.0, 20.20,13.00,11.25),
        (187.0,-69.3, 332.0, 28.00,13.82,11.28),
        (193.0,-66.9, 327.0, 23.40,14.00,11.32),
        (205.0,-62.1, 356.0, 29.00,14.82,11.38),
        (214.0,-58.4, 350.0, 24.00,15.00,11.45),
        (230.0,-51.9, 375.0, 27.00,15.82,11.55),
        (243.0,-46.5, 369.0, 22.50,16.00,11.65),
        (260.0,-39.5, 388.0, 24.00,16.80,11.78),
        (279.0,-31.4, 383.0, 20.00,17.00,11.90),
        (313.0,-17.0, 393.0, 22.00,17.55,12.00),
        (356.0,  2.4, 394.5, 20.80,17.83,12.05),
    ],

    "wing_root": (4.0, -45.0, 12.0),
    "wing_tip": (395.0, 20.0, 12.1),

    # Chord fraction, surface sign, thickness multiplier.
    "wing_profile": [
        (0.000,  0.0, 0.000),
        (0.032,  1.0, 0.680),
        (0.155,  1.0, 1.000),
        (0.430,  1.0, 0.760),
        (0.730,  1.0, 0.430),
        (0.920,  1.0, 0.280),
        (1.000,  1.0, 0.215),
        (1.000, -1.0, 0.215),
        (0.820, -1.0, 0.350),
        (0.450, -1.0, 0.730),
        (0.160, -1.0, 0.970),
        (0.034, -1.0, 0.670),
    ],
    "wing_half_depth": 4.60,
    "wing_camber": 2.25,
    "wing_twist": 1.10,
    "wing_depth_curve": [
        (4.0, 0.0),
        (6.0, 0.56),
        (9.0, 0.88),
        (14.0, 1.05),
        (19.0, 1.10),
        (27.0, 1.07),
        (90.0, 1.00),
        (125.0, 0.97),
        (175.0, 0.87),
        (225.0, 0.74),
        (275.0, 0.60),
        (320.0, 0.45),
        (355.0, 0.29),
        (380.0, 0.16),
        (390.0, 0.075),
        (395.0, 0.0),
    ],
    "trailing_envelope": [
        (4.0,-45.0),
        (6.0,-34.0),
        (9.0,-25.0),
        (14.0,-13.0),
        (19.0,-4.0),
        (24.0,1.0),
        (48.0,1.1),
        (72.0,-0.1),
        (98.0,-4.0),
        (116.0,-9.0),
        (125.0,-11.5),
        (146.0,-9.0),
        (169.0,-5.3),
        (193.0,-0.3),
        (219.0,5.5),
        (246.0,12.0),
        (274.0,18.8),
        (303.0,24.5),
        (332.0,28.0),
        (356.0,29.0),
        (375.0,27.0),
        (388.0,24.0),
        (393.0,22.0),
        (395.0,20.0),
    ],

    # Origin of the primary fan and its intersections with feather notches.
    "primary_focus": (125.0, -96.0),
    "primary_divisions": [
        (125.0,-11.50, 6.0),
        (146.0, -9.50, 7.0),
        (169.0, -6.10, 8.0),
        (193.0, -1.15, 9.0),
        (219.0,  4.45,10.0),
        (246.0, 11.10,11.0),
        (271.0, 14.50,12.0),
        (299.0, 20.20,13.0),
        (327.0, 23.40,14.0),
        (350.0, 24.00,15.0),
        (369.0, 22.50,16.0),
        (383.0, 20.00,17.0),
        (395.0, 20.00,18.0),
    ],

    "feathers": {
        "body_pitch": 10.8,
        "head_pitch": 5.9,
        "body_count": 21.0,
        "cheek_depth": 9.5,
        "rump_start": 3.0,
        "rump_end": 39.0,
        "primary_start": 130.0,
        "primary_end": 245.0,
        "stripe_start": 214.0,
        "stripe_full": 248.0,
        "stripe_width": 4.0,
        "secondary_tip_width": 5.4,
        "streamer_edge_width": 1.85,
        "shaft_width": 1.05,
        "body_bump": 0.00019,
        "wing_bump": 0.00022,
        "tail_bump": 0.00016,
        "covert_pitch": 14.3,
        "covert_depth": 40.0,
    },
}


S = SPECIES
P = S["palette"]
F = S["feathers"]
V = mathutils.Vector
TAU = math.tau
MATERIALS = {}

random.seed(S["seed"])


def clamp(value, lo=0.0, hi=1.0):
    return max(lo, min(hi, value))


def interp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for (a, u), (b, v) in zip(table, table[1:]):
        if x <= b:
            return u + (v - u) * (x - a) / (b - a)
    return table[-1][1]


def rgb(c):
    def linear(v):
        v = v / 255.0
        if v <= 0.04045:
            return v / 12.92
        return ((v + 0.055) / 1.055) ** 2.4

    return tuple(linear(v) for v in c) + (1.0,)


def col(name):
    return rgb(P[name])


class Field:
    def __init__(self, graph, socket):
        self.g = graph
        self.s = socket

    def __add__(self, other):
        return self.g.op("ADD", self, other)

    def __radd__(self, other):
        return self + other

    def __sub__(self, other):
        return self.g.op("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.g.op("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.g.op("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self * other

    def __truediv__(self, other):
        return self.g.op("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.g.op("DIVIDE", other, self)

    def __neg__(self):
        return self * -1.0

    def __abs__(self):
        return self.g.op("ABSOLUTE", self)

    def floor(self):
        return self.g.op("FLOOR", self)

    def fract(self):
        return self.g.op("FRACT", self)

    def maximum(self, v):
        return self.g.op("MAXIMUM", self, v)

    def minimum(self, v):
        return self.g.op("MINIMUM", self, v)

    def sat(self):
        return self.maximum(0.0).minimum(1.0)

    def smooth(self, a, b):
        q = ((self - a) / (b - a)).sat()
        return q * q * (3.0 - 2.0 * q)

    def band(self, centre, inner, outer):
        return 1.0 - abs(self - centre).smooth(inner, outer)


class Graph:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(S["name"] + "_" + name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.count = 0

        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.output = self.node("ShaderNodeOutputMaterial")
        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"],
        )
        self.bsdf.location = (1450, 0)
        self.output.location = (1770, 0)

    def node(self, kind):
        node = self.nodes.new(kind)
        i = self.count
        self.count += 1
        node.location = (
            -5900 + (i // 16) * 225,
            1800 - (i % 16) * 225,
        )
        return node

    def feed(self, socket, value):
        if isinstance(value, Field):
            self.links.new(value.s, socket)
        elif isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, *values):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        for i, v in enumerate(values):
            self.feed(node.inputs[i], v)
        return Field(self, node.outputs[0])

    def attr(self, name):
        node = self.node("ShaderNodeAttribute")
        node.attribute_type = "GEOMETRY"
        node.attribute_name = name

        sep = self.node("ShaderNodeSeparateXYZ")
        self.links.new(node.outputs["Vector"], sep.inputs[0])
        return tuple(Field(self, sep.outputs[i]) for i in range(3))

    def scalar_attr(self, name):
        node = self.node("ShaderNodeAttribute")
        node.attribute_type = "GEOMETRY"
        node.attribute_name = name
        return Field(self, node.outputs["Fac"])

    def vector(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.feed(node.inputs[i], v)
        return node.outputs[0]

    def noise(self, x, y, z, detail=2.0, rough=0.53):
        node = self.node("ShaderNodeTexNoise")
        node.noise_dimensions = "3D"
        self.feed(node.inputs["Vector"], self.vector(x, y, z))
        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = rough

        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = 0.0

        return Field(self, node.outputs["Fac"])

    def mix(self, a, b, weight):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = "MIX"
        self.feed(node.inputs[0], weight)
        self.feed(node.inputs[1], a)
        self.feed(node.inputs[2], b)
        return node.outputs[0]

    def tint(self, color, amount):
        node = self.node("ShaderNodeVectorMath")
        node.operation = "SCALE"
        self.feed(node.inputs[0], color)
        self.feed(node.inputs["Scale"], amount)
        return node.outputs["Vector"]

    def finish(self, color, roughness, height=None,
               distance=0.0, strength=0.3):
        self.feed(self.bsdf.inputs["Base Color"], color)
        self.feed(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump")
            bump.inputs["Distance"].default_value = distance
            bump.inputs["Strength"].default_value = strength
            self.feed(bump.inputs["Height"], height)
            self.links.new(
                bump.outputs["Normal"],
                self.bsdf.inputs["Normal"],
            )

        return self.mat


def shingles(g, along, across, warp, seed):
    # Staggered, irregular feather rows. Their trailing lobes have
    # independent lengths and widths with fading lateral boundaries.
    longitudinal = along + warp * 0.28
    row = longitudinal.floor()

    row_shift = g.noise(row * 0.721, seed, 3.15, 1.0) - 0.5
    lateral = (
        across + row * 0.483
        + row_shift * 1.12
        + warp * 0.27
    )

    cell = lateral.floor()
    u = lateral.fract() * 2.0 - 1.0
    v = longitudinal.fract()

    individual = g.noise(
        cell * 1.83, row * 1.39, seed, 1.0
    ) - 0.5

    skew = g.noise(
        cell * 1.03, row * 1.71, seed + 8.4, 1.0
    ) - 0.5

    u = u + skew * 0.22
    edge = (
        v - 0.755
        - individual * 0.20
        + u * u * (0.305 + skew * 0.15)
    )

    lip = edge.band(-0.061, 0.015, 0.122)
    shade = edge.band(0.078, 0.014, 0.170)

    fade = 1.0 - abs(u).smooth(0.78, 1.08)
    tip = lip * fade
    shadow = shade * fade
    variation = individual * (0.38 + 0.62 * fade)

    height = (
        0.50
        + tip * 0.22
        - shadow * 0.28
        + variation * 0.09
    )

    return tip, shadow, variation, height


def primary_coordinate(g, span, y):
    # Piecewise angular interpolation keeps the long primary shafts
    # aligned with their actual tips, even over the swept outer hand.
    fx, fy = S["primary_focus"]
    slope = (span - fx) / (y - fy).maximum(4.0)

    table = [
        ((x - fx) / (yy - fy), index)
        for x, yy, index in S["primary_divisions"]
    ]

    first_slope = (
        (table[1][1] - table[0][1])
        / (table[1][0] - table[0][0])
    )

    value = table[0][1] + (slope - table[0][0]) * first_slope
    previous = first_slope

    for i in range(1, len(table) - 1):
        a, u = table[i]
        b, v = table[i + 1]
        gradient = (v - u) / (b - a)
        value += (slope - a).maximum(0.0) * (gradient - previous)
        previous = gradient

    return value.minimum(17.985)


def feather_material(kind):
    g = Graph(kind)

    if kind == "Plumage":
        y, sn, cs = g.attr("tract")
        cap_distance, radius, local_z = g.attr("vane")

        # The angular coordinates follow the changing cross section
        # from the crown through the breast and into the rump.
        angle = g.op("ARCTAN2", sn, -cs)
        head = 1.0 - y.smooth(-108.0, -77.0)

        warp = g.noise(
            y * 0.064, sn * 3.25, cs * 3.25, 2.1
        ) - 0.5

        fine = g.noise(
            y * 0.245, sn * 10.0, cs * 10.0, 1.3
        ) - 0.5

        clouds = g.noise(
            y * 0.023, sn * 1.55, cs * 1.55, 2.2
        ) - 0.5

        along = y / F["body_pitch"]
        along += (y + 94.0).minimum(0.0) * (
            1.0 / F["head_pitch"] - 1.0 / F["body_pitch"]
        )
        along += cs * 0.49 + clouds * 0.55

        across = angle * (F["body_count"] / TAU)
        across += sn * 0.24 + clouds * 0.18

        tip, shadow, individual, height = shingles(
            g, along, across, warp + fine * 0.19, 11.7
        )

        strands = g.noise(
            y * 0.089 + cs * 0.43,
            sn * 19.0 + warp * 0.87,
            cs * 19.0 + fine * 0.39,
            1.1,
        ) - 0.5

        cap_edge = (
            cap_distance
            + warp * 1.05
            + fine * 0.49
            + tip * 0.22
        )

        cap_mask = cap_edge.smooth(-0.45, 0.50)
        cap_mask *= 1.0 - y.smooth(-93.0, -85.0)

        cheek = (
            cap_edge + F["cheek_depth"] + warp * 1.55
        ).smooth(-1.25, 1.50)

        cheek *= 1.0 - y.smooth(-106.0, -85.0)
        cheek *= 1.0 - cap_mask

        back_mask = (
            cs + clouds * 0.13
        ).smooth(-0.30, 0.48)

        rump = (
            y + clouds * 8.0 + tip * 1.6
        ).smooth(F["rump_start"], F["rump_end"])

        base = g.mix(col("breast"), col("back"), back_mask)
        base = g.mix(base, col("rump"), rump)
        base = g.mix(base, col("cheek"), cheek)

        cap_color = g.mix(
            col("cap"),
            col("cap_lustre"),
            (0.09 + tip * 0.29 + clouds * 0.16).sat(),
        )
        base = g.mix(base, cap_color, cap_mask)

        clarity = (1.0 - head * 0.48) * (1.0 - rump * 0.46)
        clarity *= 1.0 - cheek * 0.48

        texture = (
            (
                tip * 0.061
                - shadow * 0.119
                + individual * 0.130
            ) * clarity
            + strands * 0.038
            + clouds * 0.033
            + fine * 0.014
        )

        texture += cap_mask * (
            strands * 0.068 + tip * 0.025
        )

        # Preserve the natural off-white end of the palette.
        limit = 1.065 - rump * 0.031 - cheek * 0.065
        color = g.tint(base, (1.0 + texture).minimum(limit))

        roughness = (
            0.807
            + fine * 0.073
            + shadow * 0.032
            - cap_mask * 0.045
        )

        relief = (
            0.5
            + (height - 0.5) * clarity
            + strands * 0.15
            + fine * 0.045
        )

        return g.finish(
            color, roughness, relief,
            F["body_bump"], 0.42,
        )

    if kind == "FlightFeathers":
        mesh_index, t, span = g.attr("tract")
        edge_mm, surface, y = g.attr("vane")
        front_mm, pitch, longitudinal = g.attr("flow")
        top = g.scalar_attr("dorsal")
        underside = 1.0 - top

        primary = (
            span + t * 13.0
        ).smooth(F["primary_start"], F["primary_end"])

        # Sweep the primary shafts out from the wrist. On the arm the
        # feather coordinate is taken directly from the section layout.
        polar = primary_coordinate(g, span, y)
        hand = span.smooth(119.0, 153.0)

        feather = mesh_index * (1.0 - hand) + polar * hand

        variation = g.noise(
            feather * 0.66,
            longitudinal * 0.022,
            5.3,
            2.2,
        ) - 0.5

        fine = g.noise(
            feather * 4.1,
            longitudinal * 0.125,
            13.8,
            1.25,
        ) - 0.5

        bend = (
            0.095 * (1.0 - t)
            * (0.45 + primary * 0.55)
        )

        swept = (
            feather + bend
            + variation * 0.054
            + fine * 0.017
        )

        vane_id = swept.floor()
        f = swept.fract()

        vane_tone = g.noise(
            vane_id * 1.49, 7.72, 19.1, 1.0
        ) - 0.5

        # Slightly asymmetric vanes are characteristic of flight feathers.
        shaft_position = 0.435 + primary * 0.173 * t
        shaft_mm = abs(f - shaft_position) * pitch

        shaft = 1.0 - shaft_mm.smooth(
            F["shaft_width"] * 0.23,
            F["shaft_width"] * 0.99,
        )

        seam_mm = f.minimum(1.0 - f) * pitch
        overlap = 1.0 - seam_mm.smooth(0.18, 2.15)

        pale_lip = (
            f * pitch
        ).band(1.38, 0.15, 1.07)

        shaft *= front_mm.smooth(3.0, 15.0)
        shaft *= 1.0 - t.smooth(0.925, 1.025)

        side = (
            (f - shaft_position).smooth(-0.055, 0.055)
            * 2.0 - 1.0
        )

        barbs = g.noise(
            feather * 4.30,
            longitudinal * 0.34
            + abs(f - shaft_position) * 3.65,
            side * 0.43 + vane_id * 0.21,
            1.0,
        ) - 0.5

        # Three soft covert rows follow the arm and recede progressively
        # along the leading edge of the hand.
        covert_extent = (
            F["covert_depth"]
            * (1.0 - span.smooth(118.0, 294.0) * 0.92)
        )
        covert_extent += variation * 3.25

        row_along = (
            front_mm / F["covert_pitch"]
            + span * 0.0021
            + variation * 0.29
        )

        row_across = (
            span / 11.8
            - front_mm * 0.019
            + variation * 0.21
        )

        ctip, cshade, ctone, cheight = shingles(
            g, row_along, row_across,
            variation + fine * 0.19, 27.8,
        )

        covert_edge = (
            front_mm - covert_extent
            + ctip * 1.7
            + variation * 1.9
        )

        covert_mask = 1.0 - covert_edge.smooth(-2.7, 3.0)
        covert_mask *= 1.0 - span.smooth(250.0, 325.0)

        boundary = covert_edge.band(1.45, 0.23, 2.50)
        boundary *= 1.0 - span.smooth(218.0, 319.0)

        exposed = 1.0 - covert_mask

        dorsal = g.mix(
            col("wing"), col("primary"), primary
        )
        base = g.mix(
            col("underwing"), dorsal, top
        )

        tip_distance = edge_mm + variation * 0.90 + fine * 0.37

        secondary_tip = 1.0 - tip_distance.smooth(
            F["secondary_tip_width"] - 1.52,
            F["secondary_tip_width"] + 1.15,
        )
        secondary_tip *= 1.0 - span.smooth(145.0, 229.0)

        base = g.mix(
            base, col("secondary_tip"), secondary_tip
        )

        # Face-domain skin separation keeps the underside line from
        # interpolating onto the upper surface at the trailing rim.
        stripe_distance = (
            edge_mm + variation * 0.36 + fine * 0.20
        )

        stripe = 1.0 - stripe_distance.smooth(
            F["stripe_width"] - 0.45,
            F["stripe_width"] + 0.45,
        )

        stripe *= span.smooth(
            F["stripe_start"], F["stripe_full"]
        )
        stripe *= underside

        base = g.mix(base, col("trailing"), stripe)

        covert_tone = (
            ctip * 0.061
            - cshade * 0.110
            + ctone * 0.104
        )

        flight_tone = (
            shaft * 0.055
            + pale_lip * 0.035
            - overlap * 0.100
            + vane_tone * 0.078
            + barbs * 0.035
        )

        modulation = (
            covert_tone * covert_mask
            + flight_tone * exposed
            + fine * 0.018
            + variation * 0.026
            - boundary * 0.072
        )

        modulation *= 0.68 + top * 0.32

        limit = 1.053 - underside * 0.021
        limit -= secondary_tip * 0.016

        color = g.tint(
            base, (1.0 + modulation).minimum(limit)
        )

        roughness = (
            0.797 + variation * 0.078 + fine * 0.045
        )

        relief = (
            0.5
            + (cheight - 0.5) * covert_mask
            + (
                shaft * 0.25
                - overlap * 0.26
                + pale_lip * 0.13
            ) * exposed
            + barbs * 0.13
            - boundary * 0.18
        )

        return g.finish(
            color, roughness, relief,
            F["wing_bump"], 0.44,
        )

    if kind == "TailFeathers":
        y, across, index = g.attr("tract")
        edge_distance, streamer, fraction = g.attr("vane")
        length, lateral, vertical = g.attr("flow")

        warp = g.noise(
            y * 0.055, across * 0.16, index, 2.0
        ) - 0.5

        fibres = g.noise(
            y * 0.27 + abs(across) * 0.43,
            across * 0.78,
            index * 2.1,
            1.2,
        ) - 0.5

        shaft = 1.0 - abs(
            across + warp * 0.24
        ).smooth(0.20, 0.94)

        shaft *= 1.0 - fraction.smooth(0.86, 1.0)

        margin = 1.0 - (
            edge_distance + warp * 0.22
        ).smooth(
            F["streamer_edge_width"] - 0.39,
            F["streamer_edge_width"] + 0.40,
        )

        margin *= streamer * fraction.smooth(0.04, 0.23)
        margin *= lateral.smooth(-0.22, 0.58)

        base = g.mix(
            col("tail"), col("tail_edge"), margin
        )

        tone = g.noise(
            index * 2.9, 4.8, 2.7, 1.0
        ) - 0.5

        overlap = abs(lateral).smooth(0.65, 1.0)

        tint = (
            1.0
            + fibres * 0.040
            + warp * 0.030
            + tone * 0.041
            + shaft * 0.029
            - overlap * 0.039
        ).minimum(1.029)

        relief = (
            0.5
            + shaft * 0.23
            + fibres * 0.16
            + warp * 0.065
            - overlap * 0.105
        )

        return g.finish(
            g.tint(base, tint),
            0.814 + fibres * 0.055,
            relief,
            F["tail_bump"],
            0.37,
        )

    if kind == "Bill":
        y, z, lateral = g.attr("tract")

        top = z.smooth(-1.8, 2.7)
        base = g.mix(
            col("bill"), col("bill_light"), top * 0.47
        )

        seam = 1.0 - abs(z + 0.30).smooth(0.08, 0.46)
        seam *= abs(lateral).smooth(0.39, 0.86)
        seam *= y.smooth(-174.1, -167.0)

        base = g.mix(
            base, col("bill_seam"), seam * 0.64
        )

        grain = g.noise(
            y * 0.13, z * 0.30, lateral * 0.9, 1.4
        ) - 0.5

        return g.finish(
            g.tint(base, 1.0 + grain * 0.039),
            0.337 + grain * 0.041,
        )

    if kind == "Eye":
        u, v, radius = g.attr("tract")
        gx, gz, softness = S["eye"]["glint"]

        dx = u - gx
        dz = v - gz
        d2 = dx * dx + dz * dz

        glint = 1.0 - d2.smooth(
            0.0, softness * softness * 3.1
        )

        iris = radius.smooth(0.48, 0.98)

        base = g.mix(
            col("eye"), col("iris"), iris * 0.54
        )
        base = g.mix(
            base, col("glint"), glint * 0.72
        )

        return g.finish(
            base, 0.125 + radius * 0.046
        )

    if kind == "Feet":
        x, y, dorsal = g.attr("tract")

        base = g.mix(
            col("foot"),
            col("foot_light"),
            dorsal.smooth(-1.0, 1.0),
        )

        grain = g.noise(
            x * 0.38, y * 0.31, dorsal * 0.3, 1.4
        ) - 0.5

        return g.finish(
            g.tint(base, 1.0 + grain * 0.059),
            0.58 + grain * 0.06,
        )

    raise ValueError(kind)


class Builder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = V(origin)
        self.verts = []
        self.faces = []
        self.face_materials = []
        self.details = []
        self.dorsal = []
        self.sharp_edges = set()
        self.attributes = {
            "tract": [],
            "vane": [],
            "flow": [],
        }
        self.slots = []

    def vertex(self, p,
               tract=(0.0, 0.0, 0.0),
               vane=(0.0, 0.0, 0.0),
               flow=(0.0, 0.0, 0.0)):
        i = len(self.verts)
        self.verts.append(V(p))

        for key, value in (
            ("tract", tract),
            ("vane", vane),
            ("flow", flow),
        ):
            self.attributes[key].append(
                tuple(float(v) for v in value)
            )

        return i

    def sharp(self, a, b):
        self.sharp_edges.add(
            (min(a, b), max(a, b))
        )

    def commit(self, faces, material,
               detail=0.2, dorsal=None):
        if material not in self.slots:
            self.slots.append(material)

        slot = self.slots.index(material)
        reference = self.verts[faces[0][0]]
        volume6 = 0.0

        for a, b, c in faces:
            p = self.verts[a] - reference
            q = self.verts[b] - reference
            r = self.verts[c] - reference
            volume6 += p.dot(q.cross(r))

        if abs(volume6) < 1.0e-8:
            raise ValueError(
                "Degenerate closed component in " + self.name
            )

        reverse = volume6 < 0.0

        for i, face in enumerate(faces):
            if reverse:
                face = (face[0], face[2], face[1])

            self.faces.append(face)
            self.face_materials.append(slot)

            value = detail(face) if callable(detail) else detail
            self.details.append(float(value))

            self.dorsal.append(
                float(dorsal[i]) if dorsal is not None else 1.0
            )

    def loft(self, rings, start, end, material,
             detail=0.2, wing_surface=False):
        faces = []
        skins = []
        n = len(rings[0])

        def add(face, strip):
            faces.append(face)

            if wing_surface:
                # The rear rim shares the upper feather colour.
                # The lower skin alone carries the terminal stripe.
                skins.append(0.0 if strip >= 7 else 1.0)

        for i in range(n):
            j = (i + 1) % n
            add((start, rings[0][j], rings[0][i]), i)

        for a, b in zip(rings, rings[1:]):
            if len(a) != n or len(b) != n:
                raise ValueError("Mismatched section resolution")

            for i in range(n):
                j = (i + 1) % n

                d0 = (
                    self.verts[a[i]] - self.verts[b[j]]
                ).length_squared

                d1 = (
                    self.verts[a[j]] - self.verts[b[i]]
                ).length_squared

                if d0 <= d1:
                    add((a[i], a[j], b[j]), i)
                    add((a[i], b[j], b[i]), i)
                else:
                    add((a[i], a[j], b[i]), i)
                    add((a[j], b[j], b[i]), i)

            if wing_surface:
                self.sharp(a[6], b[6])
                self.sharp(a[7], b[7])

        for i in range(n):
            j = (i + 1) % n
            add((end, rings[-1][i], rings[-1][j]), i)

        if wing_surface:
            self.sharp(start, rings[0][6])
            self.sharp(start, rings[0][7])
            self.sharp(end, rings[-1][6])
            self.sharp(end, rings[-1][7])

        self.commit(
            faces,
            material,
            detail,
            skins if wing_surface else None,
        )
        return faces

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        scale = S["unit"]

        coords = [
            tuple((p - self.origin) * scale)
            for p in self.verts
        ]

        mesh.from_pydata(coords, [], self.faces)

        for mat in self.slots:
            mesh.materials.append(MATERIALS[mat])

        for poly, index in zip(
            mesh.polygons, self.face_materials
        ):
            poly.material_index = index
            poly.use_smooth = True

        for name, values in self.attributes.items():
            attr = mesh.attributes.new(
                name=name,
                type="FLOAT_VECTOR",
                domain="POINT",
            )
            attr.data.foreach_set(
                "vector",
                [v for xyz in values for v in xyz],
            )

        detail = mesh.attributes.new(
            name="detail", type="FLOAT", domain="FACE"
        )
        detail.data.foreach_set("value", self.details)

        dorsal = mesh.attributes.new(
            name="dorsal", type="FLOAT", domain="FACE"
        )
        dorsal.data.foreach_set("value", self.dorsal)

        if self.sharp_edges:
            for edge in mesh.edges:
                a, b = edge.vertices
                if (min(a, b), max(a, b)) in self.sharp_edges:
                    edge.use_edge_sharp = True

        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)

        if any(
            not e.is_manifold or not e.is_contiguous
            for e in bm.edges
        ):
            bm.free()
            raise RuntimeError(
                "Invalid closed shell in " + self.name
            )

        if any(
            f.calc_area() < 1.0e-14
            for f in bm.faces
        ):
            bm.free()
            raise RuntimeError(
                "Degenerate triangle in " + self.name
            )

        bm.free()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin * scale

        return obj


def torso(builder):
    rings = []
    sides = S["body_sides"]

    swelling, sy, spread_y, sz, spread_z = (
        S["shoulder_swelling"]
    )

    for y, width, centre, depth, cap in S["body_sections"]:
        ring = []

        for i in range(sides):
            theta = TAU * i / sides
            sn = math.sin(theta)
            cs = math.cos(theta)

            z = centre + depth * cs

            swell = swelling * math.exp(
                -0.5 * ((y - sy) / spread_y) ** 2
                -0.5 * ((z - sz) / spread_z) ** 2
            )

            x = sn * (width + swell * sn * sn)

            ring.append(builder.vertex(
                (x, y, z),
                (y, sn, cs),
                (z - cap, width, z),
                (x, y, z),
            ))

        rings.append(ring)

    front = S["body_front"]
    rear = S["body_end"]

    start = builder.vertex(
        front,
        (front[1], 0.0, 0.0),
        (1.2, 0.0, front[2]),
        front,
    )

    end = builder.vertex(
        rear,
        (rear[1], 0.0, 0.0),
        (-54.0, 0.0, rear[2]),
        rear,
    )

    def detail(face):
        centre = sum(
            (builder.verts[i] for i in face),
            V((0.0, 0.0, 0.0)),
        ) / 3.0

        ya, yb, za, zb = S["face_detail"]

        if ya <= centre.y <= yb and za <= centre.z <= zb:
            return 0.45

        return 0.2

    return builder.loft(
        rings, start, end, "Plumage", detail
    )


def head_surface_x(builder, torso_faces, y, z):
    # Project onto the triangulated head so the eye follows the actual
    # cheek surface with a fraction of a millimetre of exposed curvature.
    result = None

    for face in torso_faces:
        p, q, r = (builder.verts[i] for i in face)

        if max(p.x, q.x, r.x) <= 0.0:
            continue

        if not (
            min(p.y, q.y, r.y) - 1.0e-6
            <= y <=
            max(p.y, q.y, r.y) + 1.0e-6
        ):
            continue

        if not (
            min(p.z, q.z, r.z) - 1.0e-6
            <= z <=
            max(p.z, q.z, r.z) + 1.0e-6
        ):
            continue

        ay, az = q.y - p.y, q.z - p.z
        by, bz = r.y - p.y, r.z - p.z
        det = ay * bz - by * az

        if abs(det) < 1.0e-10:
            continue

        u = ((y - p.y) * bz - (z - p.z) * by) / det
        v = (ay * (z - p.z) - az * (y - p.y)) / det

        if u >= -1.0e-6 and v >= -1.0e-6 and u + v <= 1.000001:
            x = (
                p.x + u * (q.x - p.x) + v * (r.x - p.x)
            )

            if x >= 0.0:
                result = x if result is None else max(result, x)

    if result is None:
        raise RuntimeError("Eye lies outside the head")

    return result


def eye(builder, torso_faces, side):
    e = S["eye"]

    def point(u, v, depth, radius):
        y = e["y"] + u
        z = e["z"] + v

        x = head_surface_x(
            builder, torso_faces, y, z
        )

        return builder.vertex(
            (side * (x + depth), y, z),
            (u, v, radius),
            (side, depth, 0.0),
        )

    pole = point(0.0, 0.0, e["rise"], 0.0)
    rings = []

    for radius, depth in (
        (0.59, 0.255),
        (1.035, -0.055),
    ):
        ring = []

        for i in range(e["sides"]):
            angle = TAU * i / e["sides"]
            u = math.cos(angle) * e["radius_y"] * radius
            v = math.sin(angle) * e["radius_z"] * radius

            ring.append(point(u, v, depth, radius))

        rings.append(ring)

    back = point(0.0, 0.0, -e["inset"], 0.0)

    builder.loft(
        rings, pole, back, "Eye", 1.0
    )


def bill(builder):
    rings = []

    for y, width, centre, depth in S["bill_sections"]:
        ring = []

        for i in range(S["bill_sides"]):
            theta = TAU * i / S["bill_sides"]
            sn = math.sin(theta)
            cs = math.cos(theta)

            x = width * sn * (1.0 - 0.065 * cs)
            dz = depth * cs

            ring.append(builder.vertex(
                (x, y, centre + dz),
                (y, dz, sn),
                (width, depth, cs),
            ))

        rings.append(ring)

    base = S["bill_base"]
    tip = S["bill_tip"]

    start = builder.vertex(
        base, (base[1], 0.0, 0.0)
    )

    end = builder.vertex(
        tip, (tip[1], 0.0, 0.0)
    )

    builder.loft(
        rings, start, end, "Bill", 0.45
    )


def tail_feather(builder, side, sections,
                 root, tip, index, streamer):
    rings = []
    length = tip[1] - root[1]

    for y, x, width, centre, depth in sections:
        ring = []
        fraction = (y - root[1]) / length

        for lateral, vertical in S["tail_profile"]:
            across = width * lateral

            z = (
                centre
                + depth * vertical
                + lateral * 0.12
            )

            ring.append(builder.vertex(
                (side * (x + across), y, z),
                (y, across, index),
                (
                    width - across,
                    float(streamer),
                    fraction,
                ),
                (
                    length,
                    lateral,
                    vertical,
                ),
            ))

        rings.append(ring)

    start = builder.vertex(
        (side * root[0], root[1], root[2]),
        (root[1], 0.0, index),
        (3.0, float(streamer), 0.0),
        (length, 0.0, 0.0),
    )

    end = builder.vertex(
        (side * tip[0], tip[1], tip[2]),
        (tip[1], 0.0, index),
        (0.0, float(streamer), 1.0),
        (length, 0.78 if streamer else 0.0, 0.0),
    )

    builder.loft(
        rings, start, end, "TailFeathers"
    )


def tail(builder):
    for side in (-1, 1):
        for i, data in enumerate(S["rectrices"]):
            root_x, tip_x, end_y, level, max_width = data
            start_y = S["rectrix_base_y"]

            sections = []

            for fraction, width_factor, depth in S["rectrix_sections"]:
                y = start_y + (end_y - start_y) * fraction
                curve = fraction * (1.0 + 0.08 * (1.0 - fraction))
                x = root_x + (tip_x - root_x) * curve

                z = (
                    level
                    + 0.33 * math.sin(math.pi * fraction)
                    - 0.68 * fraction
                )

                sections.append((
                    y, x, max_width * width_factor, z, depth
                ))

            root = (root_x, start_y, level)
            tip = (tip_x, end_y, level - 0.68)

            tail_feather(
                builder, side, sections, root, tip,
                float(i + 1), False,
            )

        tail_feather(
            builder,
            side,
            S["streamer"],
            S["streamer_base"],
            S["streamer_tip"],
            6.0,
            True,
        )


def feet(builder):
    for side in (-1, 1):
        rings = []

        for x, y, z, rx, rz in S["ankle"]:
            ring = []

            for i in range(6):
                theta = TAU * i / 6.0
                sn = math.sin(theta)
                cs = math.cos(theta)

                ring.append(builder.vertex(
                    (side * (x + rx * sn), y, z + rz * cs),
                    (rx * sn, y, cs),
                ))

            rings.append(ring)

        a = S["ankle_start"]
        b = S["ankle_end"]

        start = builder.vertex(
            (side * a[0], a[1], a[2]),
            (0.0, a[1], 0.0),
        )

        end = builder.vertex(
            (side * b[0], b[1], b[2]),
            (0.0, b[1], 0.0),
        )

        builder.loft(
            rings, start, end, "Feet"
        )

        cx, cy, cz = S["foot_centre"]
        rings = []

        for surface in (1.0, -1.0):
            ring = []

            for dx, y in S["foot_outline"]:
                z = (
                    cz
                    + (y - cy) * S["foot_slope"]
                    + surface * S["foot_edge_depth"]
                )

                ring.append(builder.vertex(
                    (side * (cx + dx), y, z),
                    (dx, y, surface),
                ))

            rings.append(ring)

        top = builder.vertex(
            (side * cx, cy, cz + S["foot_mid_depth"]),
            (0.0, cy, 1.0),
        )

        bottom = builder.vertex(
            (side * cx, cy, cz - S["foot_mid_depth"]),
            (0.0, cy, -1.0),
        )

        builder.loft(
            rings, top, bottom, "Feet"
        )


def body():
    builder = Builder(S["name"])

    torso_faces = torso(builder)
    bill(builder)

    for side in (-1, 1):
        eye(builder, torso_faces, side)

    tail(builder)
    feet(builder)

    return builder.finish()


def wing(side):
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"

    sx, sy, sz = S["shoulder"]
    builder = Builder(name, (side * sx, sy, sz))

    sections = S["wing_sections"]
    rings = []

    leading = [
        (S["wing_root"][0], S["wing_root"][1])
    ]
    leading.extend(
        (section[0], section[1])
        for section in sections
    )
    leading.append((
        S["wing_tip"][0], S["wing_tip"][1]
    ))

    # A fully rounded root extends 20 mm inboard of the shoulder pivot.
    # Its early sections are enclosed by the swollen shoulder plumage.
    for index, section in enumerate(sections):
        lx, ly, tx, ty, feather, centre_z = section
        ray_length = math.hypot(tx - lx, ty - ly)
        ring = []

        before = sections[max(0, index - 1)]
        after = sections[min(len(sections) - 1, index + 1)]
        df = max(0.01, after[4] - before[4])

        for t, surface, profile in S["wing_profile"]:
            x = lx + (tx - lx) * t
            y = ly + (ty - ly) * t

            thickness_factor = interp(
                S["wing_depth_curve"], x
            )

            half_depth = (
                S["wing_half_depth"] * thickness_factor
            )

            camber = (
                S["wing_camber"]
                * math.sin(math.pi * t)
                * thickness_factor
            )

            twist = (
                S["wing_twist"]
                * (0.32 - t)
                * thickness_factor
            )

            z = (
                centre_z
                + camber
                + twist
                + surface * half_depth * profile
            )

            # Both front and rear distances travel with the wing mesh.
            # These are physical distances in the local planform.
            front_mm = max(0.0, y - interp(leading, x))
            envelope = interp(S["trailing_envelope"], x)
            setback = interp(S["trailing_envelope"], tx) - ty

            edge_mm = max(
                0.0, envelope - y - setback * t ** 4
            )

            if t >= 0.99999:
                edge_mm = 0.0

            if t <= 0.00001:
                front_mm = 0.0

            bx = before[0] + (before[2] - before[0]) * t
            by = before[1] + (before[3] - before[1]) * t
            ax = after[0] + (after[2] - after[0]) * t
            ay = after[1] + (after[3] - after[1]) * t

            spacing = abs(
                (ax - bx) * (ty - ly)
                - (ay - by) * (tx - lx)
            ) / max(0.001, ray_length * df)

            spacing = clamp(spacing, 6.0, 23.0)

            fx, fy = S["primary_focus"]
            fan_distance = math.hypot(x - fx, y - fy)

            hand = clamp((x - 120.0) / 55.0)
            hand = hand * hand * (3.0 - 2.0 * hand)

            longitudinal = (
                ray_length * t * (1.0 - hand)
                + fan_distance * hand
            )

            ring.append(builder.vertex(
                (side * x, y, z),
                (feather, t, x),
                (edge_mm, surface, y),
                (front_mm, spacing, longitudinal),
            ))

        rings.append(ring)

    a = S["wing_root"]
    b = S["wing_tip"]

    start = builder.vertex(
        (side * a[0], a[1], a[2]),
        (-1.85, 0.5, a[0]),
        (10.0, 0.0, a[1]),
        (0.0, 10.0, 0.5),
    )

    fx, fy = S["primary_focus"]

    end = builder.vertex(
        (side * b[0], b[1], b[2]),
        (18.0, 1.0, b[0]),
        (0.0, 0.0, b[1]),
        (
            0.0,
            6.0,
            math.hypot(b[0] - fx, b[1] - fy),
        ),
    )

    builder.loft(
        rings,
        start,
        end,
        "FlightFeathers",
        0.2,
        wing_surface=True,
    )

    return builder.finish()


def build():
    for kind in (
        "Plumage",
        "FlightFeathers",
        "TailFeathers",
        "Bill",
        "Eye",
        "Feet",
    ):
        MATERIALS[kind] = feather_material(kind)

    bird = body()
    left = wing(1)
    right = wing(-1)

    for moving in (left, right):
        moving.parent = bird
        moving.rotation_mode = "XYZ"
        moving.rotation_euler = (0.0, 0.0, 0.0)

    objects = (bird, left, right)
    triangle_count = 0
    points = []

    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()

        triangle_count += len(mesh.loop_triangles)

        assert mesh.attributes["detail"].domain == "FACE"
        assert mesh.attributes["detail"].data_type == "FLOAT"
        assert len(mesh.uv_layers) == 0
        assert len(obj.modifiers) == 0

        assert all(
            polygon.material_index < len(mesh.materials)
            for polygon in mesh.polygons
        )

        points.extend(
            vertex.co + obj.location
            for vertex in mesh.vertices
        )

    width = max(p.x for p in points) - min(p.x for p in points)
    length = max(p.y for p in points) - min(p.y for p in points)

    assert triangle_count <= 4000
    assert abs(width - 0.790) < 0.00001
    assert abs(length - 0.350) < 0.00001

    assert (
        left.location
        - V((0.024, -0.045, 0.012))
    ).length < 0.000001

    assert (
        right.location
        - V((-0.024, -0.045, 0.012))
    ).length < 0.000001

    return objects


build()
