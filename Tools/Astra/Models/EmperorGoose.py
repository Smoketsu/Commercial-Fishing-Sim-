import bpy
import bmesh
import mathutils
import math
import random


SPECIES = {
    "name": "EmperorGoose",
    "seed": 41793,
    "unit": 0.001,
    "length": 680.0,
    "span": 1190.0,
    "shoulder": (65.0, -45.0, 35.0),
    "sitting_origin": (0.0, 0.0, -750.0),
    "flight_head_offset": (0.0, 36.0),
    "sitting_head_offset": (78.0, 278.0),
    "flight_segments": 16,
    "sitting_segments": 20,

    "eye": {
        "y": -278.8,
        "z": 6.1,
        "radius": 4.65,
        "rise": 0.92,
        "inset": 0.20,
        "segments": 12,
    },

    "bill": {
        "length": 38.0,
        "depth": 26.0,
        "root_index": 6,
        "nostril_y": -316.8,
        "nostril_z": 3.3,
        "nostril_length": 3.9,
        "nostril_height": 1.65,
        "nail_end": -334.2,
    },

    "colors": {
        "white": (229, 228, 222),
        "white_shadow": (199, 204, 204),
        "white_warm": (223, 217, 205),
        "face_stain": (187, 151, 114),
        "black": (30, 28, 27),
        "throat_light": (45, 44, 43),
        "slate": (113, 127, 138),
        "slate_light": (142, 152, 159),
        "slate_dark": (82, 96, 108),
        "breast": (121, 132, 142),
        "belly": (148, 154, 156),
        "bar": (34, 35, 37),
        "bar_soft": (52, 56, 59),
        "edge": (222, 222, 216),
        "edge_dull": (187, 193, 192),
        "edge_shadow": (58, 66, 73),
        "brown_edge": (145, 140, 130),
        "quill": (151, 156, 157),
        "primary": (42, 47, 53),
        "primary_light": (67, 73, 79),
        "secondary": (38, 43, 48),
        "secondary_light": (60, 67, 72),
        "wing_under": (124, 134, 142),
        "wing_under_light": (151, 157, 159),
        "flight_under": (71, 78, 84),
        "flight_under_light": (98, 105, 111),
        "tail_shadow": (169, 178, 181),
        "bill_pink": (205, 135, 134),
        "bill_light": (225, 161, 155),
        "bill_blue": (139, 154, 172),
        "bill_dark": (42, 38, 40),
        "bill_nail": (220, 206, 185),
        "bill_nostril": (65, 55, 61),
        "eye_iris": (63, 43, 30),
        "eye_iris_dark": (39, 30, 25),
        "eye_pupil": (22, 21, 20),
        "foot": (215, 128, 43),
        "foot_light": (232, 164, 67),
        "foot_shadow": (151, 78, 31),
    },

    # Measurements are in millimetres.
    # Head sections use y, centre z, half width, half depth,
    # posterior cheek sweep and anatomical station.
    "head": [
        (-340.0, -4.9,  3.8,  1.85, 0.0, -15.00),
        (-338.0, -4.9,  7.8,  4.30, 0.0, -14.80),
        (-333.0, -4.3, 10.1,  6.50, 0.2, -14.45),
        (-324.0, -3.3, 11.4,  8.85, 0.5, -13.85),
        (-314.0, -2.0, 12.3, 11.15, 1.0, -13.15),
        (-306.0, -0.9, 13.0, 12.65, 2.4, -12.65),
        (-302.0, -0.2, 13.9, 13.60, 4.2, -12.35),
        (-298.0,  0.4, 18.1, 18.10, 3.3, -12.05),
        (-293.0,  1.4, 22.2, 22.90, 1.8, -11.70),
        (-287.0,  2.4, 25.7, 26.85, 0.5, -11.30),
        (-280.0,  3.0, 27.5, 28.00, 0.0, -10.85),
    ],

    # Flight sections use y, centre z, half width, half depth,
    # and anatomical station.
    "flight": [
        (-273, 38.6, 27.9, 28.10, -10.38),
        (-265, 37.7, 27.3, 26.95,  -9.90),
        (-257, 36.3, 25.9, 25.10,  -9.48),
        (-249, 34.9, 24.6, 23.40,  -9.05),
        (-240, 33.3, 23.7, 22.25,  -8.55),
        (-229, 31.8, 23.6, 21.85,  -7.90),
        (-217, 30.8, 24.1, 22.00,  -7.20),
        (-204, 30.0, 25.2, 22.80,  -6.43),
        (-191, 29.1, 26.6, 24.00,  -5.65),
        (-178, 28.1, 28.3, 25.70,  -4.85),
        (-165, 26.8, 30.5, 28.10,  -4.02),
        (-152, 25.0, 33.9, 31.20,  -3.20),
        (-139, 22.9, 38.3, 35.80,  -2.38),
        (-126, 20.4, 43.5, 41.20,  -1.54),
        (-113, 17.7, 49.4, 47.10,  -0.72),
        (-100, 14.8, 56.0, 53.80,   0.10),
        ( -87, 11.9, 62.5, 60.40,   0.89),
        ( -74,  9.0, 68.6, 66.30,   1.64),
        ( -61,  6.6, 73.2, 71.20,   2.35),
        ( -48,  4.4, 76.8, 74.80,   3.04),
        ( -32,  2.6, 80.1, 77.80,   3.86),
        ( -12,  1.2, 83.0, 79.50,   4.82),
        (  10,  0.4, 84.7, 80.10,   5.80),
        (  34,  0.0, 85.0, 79.60,   6.80),
        (  60,  0.3, 83.7, 77.90,   7.80),
        (  87,  1.1, 80.7, 74.10,   8.80),
        ( 114,  2.5, 76.1, 68.20,   9.80),
        ( 141,  4.7, 70.0, 60.00,  10.80),
        ( 166,  7.0, 62.9, 50.50,  11.76),
        ( 190,  9.8, 55.7, 40.80,  12.70),
        ( 211, 12.0, 49.3, 32.00,  13.55),
        ( 229, 14.2, 44.0, 24.50,  14.29),
        ( 244, 16.1, 40.0, 18.20,  14.96),
        ( 257, 17.9, 37.2, 12.50,  15.48),
        ( 273, 19.5, 36.1,  8.20,  16.04),
        ( 294, 21.4, 35.5,  5.70,  16.84),
        ( 315, 23.2, 34.0,  3.70,  17.62),
        ( 329, 24.2, 31.4,  2.30,  18.12),
        ( 340, 25.0, 27.9,  1.10,  18.50),
    ],

    # Sitting sections use independently shaped dorsal and ventral rails.
    # dorsal y,z, ventral y,z, half width, anatomical station.
    "sitting": [
        (-191, 310, -200, 251, 27.9, -10.30),
        (-180, 307, -198, 248, 27.6,  -9.85),
        (-170, 301, -197, 244, 26.9,  -9.35),
        (-162, 292, -197, 238, 26.1,  -8.82),
        (-156, 281, -197, 230, 25.5,  -8.24),
        (-151, 269, -196, 221, 25.1,  -7.62),
        (-146, 256, -194, 211, 25.0,  -6.93),
        (-141, 243, -192, 200, 25.4,  -6.18),
        (-136, 230, -190, 189, 26.3,  -5.42),
        (-131, 217, -188, 177, 27.9,  -4.62),
        (-126, 204, -187, 165, 30.2,  -3.80),
        (-121, 191, -188, 153, 33.8,  -2.95),
        (-116, 178, -190, 141, 38.1,  -2.10),
        (-111, 165, -193, 129, 43.4,  -1.20),
        (-105, 153, -197, 117, 49.5,  -0.29),
        ( -98, 142, -201, 104, 55.6,   0.51),
        ( -90, 134, -204,  90, 61.1,   1.19),
        ( -81, 129, -206,  75, 66.0,   1.83),
        ( -71, 126, -207,  58, 71.1,   2.44),
        ( -59, 125, -205,  41, 76.0,   3.04),
        ( -45, 125, -201,  24, 80.0,   3.65),
        ( -30, 126, -194,   7, 83.7,   4.27),
        ( -15, 128, -184,  -8, 87.2,   4.91),
        (   1, 130, -171, -22, 90.0,   5.55),
        (  17, 131, -155, -35, 92.0,   6.19),
        (  33, 132, -136, -46, 93.0,   6.83),
        (  49, 132, -115, -55, 93.5,   7.47),
        (  66, 131,  -91, -62, 93.1,   8.11),
        (  82, 129,  -65, -66, 92.0,   8.75),
        (  97, 127,  -38, -69, 90.1,   9.39),
        ( 111, 124,  -10, -70, 87.7,  10.03),
        ( 124, 121,   20, -69, 84.4,  10.67),
        ( 135, 118,   50, -65, 80.2,  11.31),
        ( 145, 115,   79, -57, 75.6,  11.91),
        ( 154, 112,  107, -47, 70.2,  12.44),
        ( 162, 110,  131, -34, 64.7,  12.91),
        ( 169, 108,  151, -18, 59.0,  13.34),
        ( 176, 106,  168,  -1, 53.5,  13.73),
        ( 183, 104,  180,  17, 48.5,  14.07),
        ( 190, 103,  190,  35, 44.0,  14.42),
        ( 198, 102,  199,  52, 40.4,  14.82),
        ( 207, 102,  208,  65, 37.5,  15.23),
        ( 219, 104,  219,  77, 35.2,  15.72),
        ( 232, 108,  232,  89, 34.4,  16.25),
        ( 246, 112,  246, 101, 33.4,  16.87),
        ( 259, 116,  259, 109, 31.6,  17.44),
        ( 270, 119,  270, 115, 29.1,  17.96),
        ( 280, 121,  280, 119, 26.5,  18.50),
    ],

    "shoulder_plumage": {
        "width": 7.2,
        "length": 52.0,
        "height": 34.0,
        "centre_y": -43.0,
        "centre_z": 33.0,
    },

    "tail": {
        "rounding": 13.5,
        "scallop": 3.8,
        "dorsal_start": 14.76,
        "ventral_start": 15.94,
    },

    "fold": {
        "start": -114.0,
        "end": 232.0,
        "bulge": 2.0,
        "lip": 0.4,
        "bottom": 20.0,
        "curve": 76.0,
        "rise": 7.0,
        "upper_angle": 0.095,
    },

    "feet": {
        "segments": 6,
        "rings": [
            (150, -39.0, 20.0,  5.8, 5.7),
            (176, -43.0, 22.5,  6.3, 5.3),
            (201, -35.3, 24.0,  8.5, 4.8),
            (226, -24.0, 26.5, 13.0, 3.5),
            (249, -14.0, 28.0, 12.3, 1.8),
        ],
        "toe_cut": 5.5,
    },

    # Each station specifies leading x,y, trailing x,y, half thickness,
    # vertical drift and continuous flight-feather coordinate.
    "wing_outline": [
        ( 16, -49,  16, -40,  3.4,  0.0, -1.00),
        ( 21, -67,  21, -15,  8.2,  0.0, -0.77),
        ( 31, -85,  31,  24, 12.5,  0.0, -0.51),
        ( 46, -97,  46,  56, 13.0,  0.0, -0.25),
        ( 65,-103,  65,  68, 12.5,  0.0,  0.00),
        ( 82,-101,  84,  75, 12.1,  0.3,  0.51),
        ( 99, -96, 104,  76, 11.8,  0.7,  1.00),
        (116, -90, 123,  82, 11.5,  1.1,  1.49),
        (133, -84, 142,  81, 11.2,  1.5,  2.00),
        (150, -79, 160,  85, 11.0,  1.8,  2.54),
        (168, -76, 179,  82, 10.8,  1.9,  3.00),
        (185, -75, 196,  85, 10.6,  1.8,  3.48),
        (202, -76, 212,  79, 10.4,  1.5,  4.00),
        (219, -79, 228,  79, 10.2,  1.1,  4.52),
        (236, -82, 243,  71, 10.0,  0.6,  5.00),
        (253, -85, 258,  69,  9.8,  0.1,  5.46),
        (270, -87, 273,  58,  9.6, -0.4,  6.00),
        (281, -88, 292,  62,  9.4, -0.7,  6.50),
        (292, -89, 311,  60,  9.1, -1.0,  7.00),
        (303, -89, 332,  66,  8.8, -1.3,  7.53),
        (314, -89, 351,  64,  8.5, -1.6,  8.00),
        (325, -88, 374,  71,  8.1, -1.8,  8.50),
        (336, -87, 387,  66,  7.7, -2.0,  9.00),
        (344, -86, 422,  73,  7.4, -2.2,  9.31),
        (351, -85, 438,  74,  7.1, -2.3,  9.55),
        (358, -84, 444,  71,  6.8, -2.4,  9.77),
        (365, -83, 439,  58,  6.5, -2.5, 10.00),
        (372, -82, 480,  72,  6.2, -2.6, 10.31),
        (379, -81, 494,  72,  5.9, -2.7, 10.56),
        (386, -80, 501,  67,  5.6, -2.8, 10.77),
        (393, -79, 490,  46,  5.3, -2.8, 11.00),
        (400, -78, 533,  59,  5.0, -2.8, 11.30),
        (407, -76, 546,  58,  4.8, -2.7, 11.55),
        (414, -74, 553,  53,  4.6, -2.6, 11.77),
        (421, -72, 534,  30,  4.4, -2.5, 12.00),
        (428, -70, 579,  42,  4.1, -2.3, 12.31),
        (435, -68, 591,  40,  3.9, -2.1, 12.54),
        (442, -66, 595,  34,  3.7, -1.9, 12.78),
        (449, -64, 565,   9,  3.5, -1.7, 13.00),
        (456, -62, 582,  10,  3.3, -1.5, 13.30),
        (463, -60, 589,   5,  3.1, -1.2, 13.55),
        (470, -58, 586,  -2,  2.9, -0.9, 13.78),
        (481, -55, 562, -17,  2.5, -0.5, 14.00),
        (501, -49, 549, -24,  1.8, -0.1, 14.57),
    ],

    # Chord fraction, thickness ordinate and dorsal surface weight.
    "wing_section": [
        (0.000,  0.00, 0.50),
        (0.053,  0.73, 1.00),
        (0.215,  1.00, 1.00),
        (0.490,  0.69, 1.00),
        (0.805,  0.27, 1.00),
        (1.000,  0.00, 1.00),
        (1.000,  0.00, 0.00),
        (0.590, -0.39, 0.00),
        (0.215, -0.83, 0.00),
        (0.053, -0.70, 0.00),
    ],

    "wing_camber": 7.5,
    "trailing_half_thickness": 0.95,

    "plumage": {
        "breast_pitch": 15.8,
        "back_pitch": 20.6,
        "flank_pitch": 18.8,
        "neck_pitch": 12.5,
        "covert_pitch": 20.0,
        "breast_columns": 37.0,
        "trunk_columns": 23.0,
        "neck_columns": 14.0,
        "tail_columns": 10.0,
        "throat_at_cheek": 0.755,
        "throat_at_neck": 0.496,
        "covert_rows": 3.25,
        "edge_width": 0.075,
        "bar_width": 0.130,
        "shaft_width": 0.043,
        "bump_distance": 0.00020,
    },
}


S = SPECIES
U = S["unit"]
TAU = math.tau
random.seed(S["seed"])
MATERIALS = {}
FLYING_BODY = None


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gaussian(x):
    return math.exp(-x * x)


def rgb(name):
    def linear(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(linear(c) for c in S["colors"][name]) + (1.0,)


class MeshBuilder:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.materials = []
        self.details = []
        self.slots = []
        self.data = {
            "plumage": [],
            "surface": [],
            "region": [],
            "flow": [],
            "variation": [],
        }

    def vertex(self, p, plumage=(0, 0, 0), surface=(0, 0, 0),
               region=(0, 0, 0), flow=(0, 0, 0), variation=(0, 0, 0)):
        index = len(self.vertices)
        self.vertices.append(tuple(float(a) for a in p))
        for key, value in (
            ("plumage", plumage),
            ("surface", surface),
            ("region", region),
            ("flow", flow),
            ("variation", variation),
        ):
            self.data[key].append(tuple(float(a) for a in value))
        return index

    def face(self, vertices, material, detail=0.2):
        clean = []
        for i in vertices:
            if not clean or clean[-1] != i:
                clean.append(i)
        if len(clean) > 1 and clean[0] == clean[-1]:
            clean.pop()
        if len(clean) < 3:
            return
        if material not in self.slots:
            self.slots.append(material)
        self.faces.append(tuple(clean))
        self.materials.append(self.slots.index(material))
        self.details.append(float(detail))

    def bridge(self, ring_a, ring_b, material, detail=0.2, reverse=False):
        count = len(ring_a)
        for j in range(count):
            k = (j + 1) % count
            f = (ring_a[j], ring_a[k], ring_b[k], ring_b[j])
            self.face(f[::-1] if reverse else f, material, detail)

    def finish(self, name, location=(0, 0, 0), parent=None):
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(
            [(v[0] * U, v[1] * U, v[2] * U) for v in self.vertices],
            [],
            self.faces,
        )
        mesh.update()

        for slot in self.slots:
            mesh.materials.append(MATERIALS[slot])

        for polygon, material in zip(mesh.polygons, self.materials):
            polygon.material_index = material
            polygon.use_smooth = True

        for key, vectors in self.data.items():
            attr = mesh.attributes.new(name=key, type='FLOAT_VECTOR', domain='POINT')
            attr.data.foreach_set("vector", [a for v in vectors for a in v])

        detail = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
        detail.data.foreach_set("value", self.details)

        # The transverse coordinate is continuous across the back.
        # Its sole periodic seam lies under the belly.
        around = mesh.attributes.new(name="around", type='FLOAT', domain='CORNER')
        values = [0.0] * len(mesh.loops)
        for polygon in mesh.polygons:
            loops = list(polygon.loop_indices)
            coords = [
                self.data["flow"][mesh.loops[k].vertex_index][2]
                for k in loops
            ]
            if max(coords) - min(coords) > 0.7:
                coords = [v + 1.0 if v < 0.0 else v for v in coords]
            for k, value in zip(loops, coords):
                values[k] = value
        around.data.foreach_set("value", values)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()
        assert all(e.is_manifold for e in bm.edges), name + " has an open edge"
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
            obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        obj.location = tuple(a * U for a in location)
        return obj


def section(y, z, w, h, station, sweep=0.0):
    return (y, z + h, y, z - h, w, station, sweep)


def head_sections(sit):
    oy, oz = S["sitting_head_offset"] if sit else S["flight_head_offset"]
    return [
        section(y + oy, z + oz, w, h, station, sweep)
        for y, z, w, h, sweep, station in S["head"]
    ]


def folded_bottom(y):
    f = S["fold"]
    q = clamp((y - f["start"]) / (f["end"] - f["start"]))
    return f["bottom"] + f["curve"] * (2.0 * q - 1.0) ** 2 + f["rise"] * q


def folded_relief(y, z, angle):
    f = S["fold"]
    lower = folded_bottom(y)
    fade = smooth(f["start"], -32.0, y) * (1.0 - smooth(175.0, f["end"], y))
    dorsal = smooth(f["upper_angle"] - 0.035, f["upper_angle"] + 0.09, angle)
    field = smooth(lower - 9.0, lower + 12.0, z)
    lip = gaussian((z - lower - 6.0) / 12.5)
    scapular = gaussian((z - lower - 34.0) / 19.0)
    return fade * dorsal * (
        f["bulge"] * field + f["lip"] * lip + 1.0 * scapular
    )


# Along the bird, upper edge (0 back, 1 belly), lower edge above the fold line, lift.
FOLDED_WING = [
    (-93, .205, 16, 1.2), (-82, .155, 8, 3.4), (-64, .125, 3, 5.2), (-38, .108, 1.5, 6.2), (-8, .100, 1, 6.6),
    (26, .096, 1, 6.6), (60, .092, 1, 6.4), (92, .088, 1.5, 6.0), (122, .083, 2.5, 5.4), (148, .077, 4, 4.8),
    (170, .070, 6, 4.2), (190, .062, 9, 3.6), (206, .054, 12, 3.0), (220, .046, 15, 2.4),
]


def folded_wing(builder, rings, side):
    """A closed shell that hugs the back, so that the folded wing has a real edge and tip."""
    count = len(rings[0])
    middle = [builder.vertices[ring[count // 4]][1] for ring in rings]
    keys = ("plumage", "surface", "region", "flow", "variation")

    def skin(y, a):
        k = max(i for i in range(len(rings) - 1) if i == 0 or middle[i] <= y)
        f = clamp((y - middle[k]) / (middle[k + 1] - middle[k]), 0.0, 1.6)
        j = min(int(a * count / 2), count // 2 - 1)
        g = a * count / 2 - j
        out = []
        for table in [builder.vertices] + [builder.data[key] for key in keys]:
            p, q = [
                [u + (v - u) * g for u, v in zip(table[ring[(side * j) % count]], table[ring[(side * (j + 1)) % count]])]
                for ring in rings[k:k + 2]
            ]
            out.append([u + (v - u) * f for u, v in zip(p, q)])
        return out

    shell = []
    for y, high, above, lift in FOLDED_WING:
        low = high + 0.05
        while low < 0.60:
            p = skin(y, low + 0.01)[0]
            if p[2] < folded_bottom(p[1]) + above:
                break
            low += 0.01
        ring = []
        for along, height in ((0.0, -.35), (.05, .62), (.24, 1.0), (.50, 1.06), (.76, 1.0), (.95, .72),
                              (1.0, -.10), (.62, -.55), (.28, -.55)):
            a = high + (low - high) * along
            p, plumage, surface, region, flow, variation = skin(y, a)
            V = mathutils.Vector
            normal = (V(skin(y, a + .02)[0]) - V(skin(y, a - .02)[0])).cross(V(skin(y + 5, a)[0]) - V(p)).normalized()
            if normal.x * side < 0:
                normal = -normal
            q = V(p) + normal * lift * height
            ring.append(builder.vertex(q, plumage, (q.x, q.y, p[2]), region, flow, variation))
        shell.append(ring)
    for a, b in zip(shell, shell[1:]):
        builder.bridge(a, b, "body")
    builder.face(shell[0][::-1], "body")
    builder.face(shell[-1], "body")


def make_trunk(builder, sit):
    count = S["sitting_segments"] if sit else S["flight_segments"]
    sections = head_sections(sit)
    if sit:
        sections.extend(tuple(row) + (0.0,) for row in S["sitting"])
    else:
        sections.extend(section(*row) for row in S["flight"])

    oy, oz = S["sitting_head_offset"] if sit else S["flight_head_offset"]
    head_count = len(S["head"])
    root = S["bill"]["root_index"]
    p = S["plumage"]
    rings = []
    positions = []
    centres = []
    arcs = []
    cumulative = 0.0

    for i, (dy, dz, vy, vz, width, station, sweep) in enumerate(sections):
        centre = ((dy + vy) * 0.5, (dz + vz) * 0.5)
        if centres:
            cumulative += math.hypot(
                centre[0] - centres[-1][0],
                centre[1] - centres[-1][1],
            )
        centres.append(centre)
        arcs.append(cumulative)
        row = []
        tail = smooth(16.60, 18.50, station)

        for j in range(count):
            t = TAU * j / count
            st, ct = math.sin(t), math.cos(t)
            a = math.acos(clamp(ct, -1.0, 1.0)) / math.pi
            x = width * st
            y = 0.5 * (dy + vy) + 0.5 * (dy - vy) * ct + sweep * st * st
            z = 0.5 * (dz + vz) + 0.5 * (dz - vz) * ct

            if i <= root:
                x *= 1.0 - 0.060 * ct
                z += 0.36 * st * st * smooth(0.0, 4.0, i)

            if i >= head_count:
                if sit:
                    lift = folded_relief(y, z, a) * smooth(-2.0, 2.3, station)
                    x += lift * st
                    z += lift * ct * 0.53
                else:
                    sp = S["shoulder_plumage"]
                    lift = sp["width"]
                    lift *= gaussian((y - sp["centre_y"]) / sp["length"])
                    lift *= gaussian((z - sp["centre_z"]) / sp["height"])
                    x += lift * st

            if tail > 0.0:
                edge = min(j, count - j)
                reflected = min(edge, count // 2 - edge)
                cut = (reflected % 2) * S["tail"]["scallop"]
                cut *= 0.93 + 0.09 * math.cos(2.41 * reflected)
                rounding = S["tail"]["rounding"] * abs(st) ** 2.75
                y -= tail * (rounding + cut)
                z += tail * 1.20 * (1.0 - 2.0 * st * st)

            row.append((x, y, z))
        positions.append(row)

    # Integrate feather pitch over the actual curved skin.
    # The ventral and dorsal paths have different lengths on the seated bird.
    anchor = min(range(len(sections)), key=lambda i: abs(sections[i][5]))
    courses = [[0.0] * count for _ in sections]

    for j in range(count):
        t = TAU * j / count
        ct = math.cos(t)
        for direction in (1, -1):
            i = anchor + direction
            while 0 <= i < len(sections):
                previous = i - direction
                local_length = math.dist(positions[i][j], positions[previous][j])
                centre_length = math.dist(centres[i], centres[previous])
                travelled = 0.66 * local_length + 0.34 * centre_length
                station = 0.5 * (sections[i][5] + sections[previous][5])
                trunk_pitch = p["flank_pitch"] + (
                    p["back_pitch"] - p["flank_pitch"]
                ) * max(0.0, ct)
                pitch = p["breast_pitch"] + (
                    trunk_pitch - p["breast_pitch"]
                ) * smooth(1.0, 6.5, station)
                pitch = p["neck_pitch"] + (
                    pitch - p["neck_pitch"]
                ) * smooth(-5.0, -0.5, station)
                pitch *= 1.0 + 0.066 * math.sin(station * 1.34 + 0.79 * ct)
                courses[i][j] = courses[previous][j] + direction * travelled / pitch
                i += direction

    for i, row in enumerate(positions):
        ring = []
        station = sections[i][5]
        for j, (x, y, z) in enumerate(row):
            t = TAU * j / count
            st, ct = math.sin(t), math.cos(t)
            a = math.acos(clamp(ct, -1.0, 1.0)) / math.pi
            signed = t if t <= math.pi else t - TAU
            around = signed / TAU - 0.024 * math.sin(signed)
            course = courses[i][j]
            course += (
                0.31 * abs(st) - 0.18 * ct + 0.065 * st
            ) * smooth(-5.0, 1.5, station)
            arc = arcs[i]
            ring.append(builder.vertex(
                (x, y, z),
                plumage=(course, a, station),
                surface=(x, y, z),
                region=(y - oy, z - oz, float(sit)),
                flow=(st, ct, around),
                variation=(
                    arc,
                    math.sin(arc * 0.026 + 2.1 * st),
                    math.cos(arc * 0.034 - 2.4 * ct),
                ),
            ))
        rings.append(ring)

    builder.face(rings[0][::-1], "bill", 0.45)

    for i in range(len(rings) - 1):
        material = "bill" if i < root else "body"
        for j in range(count):
            k = (j + 1) % count
            f = (rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j])
            angle = 0.5 * (
                builder.data["plumage"][rings[i][j]][1]
                + builder.data["plumage"][rings[i][k]][1]
            )
            detail = 0.2
            if material == "bill":
                detail = 0.45
            elif i <= head_count + 3 and 0.12 < angle < 0.82:
                detail = 0.45
            builder.face(f, material, detail)

    last = rings[-1]
    quarter = count // 4
    for j in range(-quarter, quarter):
        builder.face((
            last[j % count],
            last[(j + 1) % count],
            last[(count // 2 - j - 1) % count],
            last[(count // 2 - j) % count],
        ), "body")

    return rings


def head_surface_x(builder, rings, y, z, side):
    best = None
    count = len(rings[0])
    start = S["bill"]["root_index"] - 1
    stop = min(len(rings) - 1, len(S["head"]) + 5)

    for i in range(start, stop):
        for j in range(count):
            k = (j + 1) % count
            q = (rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j])
            for ia, ib, ic in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                a, b, c = (builder.vertices[v] for v in (ia, ib, ic))
                den = (
                    (b[2] - c[2]) * (a[1] - c[1])
                    + (c[1] - b[1]) * (a[2] - c[2])
                )
                if abs(den) < 1.0e-10:
                    continue
                wa = (
                    (b[2] - c[2]) * (y - c[1])
                    + (c[1] - b[1]) * (z - c[2])
                ) / den
                wb = (
                    (c[2] - a[2]) * (y - c[1])
                    + (a[1] - c[1]) * (z - c[2])
                ) / den
                wc = 1.0 - wa - wb
                if min(wa, wb, wc) >= -1.0e-6:
                    x = side * (wa * a[0] + wb * b[0] + wc * c[0])
                    if x > 0.0 and (best is None or x > best):
                        best = x
    return best if best is not None else 26.5


def add_eyes(builder, rings, sit):
    e = S["eye"]
    oy, oz = S["sitting_head_offset"] if sit else S["flight_head_offset"]
    cy = e["y"] + oy
    cz = e["z"] + oz
    count = e["segments"]

    for side in (-1, 1):
        eye_rings = []
        for radius, lift in ((1.0, -e["inset"]), (0.755, e["rise"] * 0.63)):
            ring = []
            for j in range(count):
                t = TAU * j / count
                u = radius * math.cos(t)
                v = radius * math.sin(t)
                y = cy + e["radius"] * u
                z = cz + e["radius"] * (0.955 * v - 0.048 * u)
                x = side * (head_surface_x(builder, rings, y, z, side) + lift)
                ring.append(builder.vertex(
                    (x, y, z),
                    region=(u, v, radius),
                    surface=(x, y, z),
                ))
            eye_rings.append(ring)

        x = side * (head_surface_x(builder, rings, cy, cz, side) + e["rise"])
        centre = builder.vertex((x, cy, cz), region=(0, 0, 0))
        outer, inner = eye_rings
        builder.face(outer[::-1], "eye", 1.0)
        builder.bridge(outer, inner, "eye", 1.0)
        for j in range(count):
            builder.face((inner[j], inner[(j + 1) % count], centre), "eye", 1.0)


def add_feet(builder):
    f = S["feet"]
    count = f["segments"]

    for side in (-1, 1):
        rings = []
        for i, (y, z, cx, w, h) in enumerate(f["rings"]):
            ring = []
            for j in range(count):
                t = TAU * j / count
                st, ct = math.sin(t), math.cos(t)
                x = side * (cx + w * st)
                yy = y
                zz = z + h * ct
                if i == len(f["rings"]) - 1:
                    yy -= f["toe_cut"] * (1.0 - abs(st)) + 1.4 * st
                    zz += 0.8 * st
                ring.append(builder.vertex(
                    (x, yy, zz),
                    plumage=(i / (len(f["rings"]) - 1), st, ct),
                    surface=(x, yy, zz),
                    region=(st, ct, i),
                ))
            rings.append(ring)
        builder.face(rings[0][::-1], "foot")
        for a, b in zip(rings, rings[1:]):
            builder.bridge(a, b, "foot")
        builder.face(rings[-1], "foot")


def body():
    global FLYING_BODY
    builder = MeshBuilder()
    rings = make_trunk(builder, False)
    add_eyes(builder, rings, False)
    add_feet(builder)
    FLYING_BODY = builder.finish(S["name"])
    return FLYING_BODY


def wing(side):
    assert side in (-1, 1)
    builder = MeshBuilder()
    sx, sy, sz = S["shoulder"]
    rings = []
    outline = S["wing_outline"]

    for i, (fx, fy, tx, ty, thick, drift, feather) in enumerate(outline):
        ring = []
        length = math.hypot(tx - fx, ty - fy)
        root = smooth(0.0, 4.0, i)
        hand = smooth(255.0, 455.0, fx)
        span = (fx - sx) / (S["span"] * 0.5 - sx)
        camber = S["wing_camber"] * (0.34 + 0.66 * root)
        camber *= 1.0 - 0.77 * hand

        # The covert boundary follows a smooth curve through the wrist.
        # Deep cuts at the primary tips do not pull it into a zigzag.
        cover_length = 91.0 - 11.0 * smooth(125.0, 275.0, fx)
        cover_length -= 39.0 * smooth(315.0, 488.0, fx)
        cover_length = min(cover_length, 0.76 * length)
        cover_length = max(7.0, cover_length)

        for j, (t, ordinate, upper) in enumerate(S["wing_section"]):
            x = fx + (tx - fx) * t
            y = fy + (ty - fy) * t
            distance = length * t
            z = sz + drift
            z += camber * (math.sin(math.pi * t) ** 0.90 - 0.32)
            z += thick * ordinate

            trailing = S["trailing_half_thickness"] * min(1.0, thick / 2.0)
            if j == 5:
                z += trailing
            elif j == 6:
                z -= trailing

            z += (
                0.57 * math.sin(feather * TAU + 0.31)
                + 0.32 * math.sin(feather * 3.68)
            ) * t ** 3 * root
            z += 0.72 * math.sin(math.pi * span) * (0.58 - t)
            z += 0.46 * (1.0 - upper) * math.sin(math.pi * t) * hand

            q = distance / cover_length
            transverse = (fx + 0.39 * (x - fx) - 65.0) / S["plumage"]["covert_pitch"]
            transverse += 0.10 * math.sin(0.038 * fx)
            normalized_length = distance / max(80.0, 164.0 - 48.0 * hand)
            local = (side * (x - sx), y - sy, z - sz)

            ring.append(builder.vertex(
                local,
                plumage=(q, transverse, feather),
                surface=(x, y, distance),
                region=(upper, normalized_length, t),
                flow=(hand, root, 0.0),
                variation=(
                    0.71 if side > 0 else 3.19,
                    math.sin(0.029 * fx + 0.23 * side),
                    span,
                ),
            ))
        rings.append(ring)

    builder.face(rings[0][::-1], "wing")
    for a, b in zip(rings, rings[1:]):
        builder.bridge(a, b, "wing", reverse=(side > 0))
    builder.face(rings[-1], "wing")

    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    return builder.finish(name, (side * sx, sy, sz), FLYING_BODY)


def sitting():
    builder = MeshBuilder()
    rings = make_trunk(builder, True)
    for side in (1, -1):
        folded_wing(builder, rings[len(S["head"]):], side)
    add_eyes(builder, rings, True)
    obj = builder.finish("Move_Sitting", S["sitting_origin"], FLYING_BODY)
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Material graph utilities
# ---------------------------------------------------------------------------

class Scalar:
    def __init__(self, graph, socket):
        self.g = graph
        self.s = socket

    def __add__(self, b):
        return self.g.op('ADD', self, b)

    def __radd__(self, a):
        return self.g.op('ADD', a, self)

    def __sub__(self, b):
        return self.g.op('SUBTRACT', self, b)

    def __rsub__(self, a):
        return self.g.op('SUBTRACT', a, self)

    def __mul__(self, b):
        return self.g.op('MULTIPLY', self, b)

    def __rmul__(self, a):
        return self.g.op('MULTIPLY', a, self)

    def __truediv__(self, b):
        return self.g.op('DIVIDE', self, b)

    def __rtruediv__(self, a):
        return self.g.op('DIVIDE', a, self)

    def __neg__(self):
        return self.g.op('MULTIPLY', self, -1.0)

    def __abs__(self):
        return self.g.op('ABSOLUTE', self)


class Graph:
    def __init__(self, name, viewport):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = rgb(viewport)
        self.mat.metallic = 0.0
        self.mat.roughness = 0.79
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.cache = {}
        self.sequence = 0

    def node(self, kind, label=""):
        node = self.nodes.new(kind)
        if label:
            node.label = label
        i = self.sequence
        self.sequence += 1
        node.location = ((i // 14) * 235.0, -(i % 14) * 232.0)
        return node

    def put(self, socket, value):
        if isinstance(value, Scalar):
            self.links.new(value.s, socket)
        elif isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def attr(self, name):
        if name not in self.cache:
            attr = self.node("ShaderNodeAttribute", name)
            attr.attribute_type = 'GEOMETRY'
            attr.attribute_name = name
            sep = self.node("ShaderNodeSeparateXYZ")
            self.links.new(attr.outputs["Vector"], sep.inputs[0])
            self.cache[name] = tuple(Scalar(self, s) for s in sep.outputs)
        return self.cache[name]

    def scalar_attr(self, name):
        attr = self.node("ShaderNodeAttribute", name)
        attr.attribute_type = 'GEOMETRY'
        attr.attribute_name = name
        return Scalar(self, attr.outputs["Fac"])

    def op(self, operation, a, b=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return Scalar(self, node.outputs[0])

    def floor(self, a):
        return self.op('FLOOR', a)

    def fract(self, a):
        return self.op('FRACT', a)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def sqrt(self, a):
        return self.op('SQRT', self.maximum(a, 0.0))

    def sin(self, a):
        return self.op('SINE', a)

    def cos(self, a):
        return self.op('COSINE', a)

    def saturate(self, a):
        return self.minimum(self.maximum(a, 0.0), 1.0)

    def smooth(self, lo, hi, value):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs[0], value)
        self.put(n.inputs[1], lo)
        self.put(n.inputs[2], hi)
        self.put(n.inputs[3], 0.0)
        self.put(n.inputs[4], 1.0)
        return Scalar(self, n.outputs[0])

    def band(self, value, lo, hi, softness):
        return self.smooth(lo - softness, lo + softness, value) * (
            1.0 - self.smooth(hi - softness, hi + softness, value)
        )

    def mixf(self, factor, first, second):
        return first + factor * (second - first)

    def vector(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def noise(self, x, y, z, scale=1.0, detail=2.0, roughness=0.52):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.vector(x, y, z))
        self.put(n.inputs["Scale"], scale)
        self.put(n.inputs["Detail"], detail)
        self.put(n.inputs["Roughness"], roughness)
        if n.inputs.get("Distortion") is not None:
            n.inputs["Distortion"].default_value = 0.0
        return Scalar(self, n.outputs["Fac"])

    def mix(self, factor, first, second, label=""):
        n = self.node("ShaderNodeMixRGB", label)
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], rgb(first) if isinstance(first, str) else first)
        self.put(n.inputs[2], rgb(second) if isinstance(second, str) else second)
        return n.outputs[0]

    def finish(self, base, roughness, height=None, strength=0.19, distance=None):
        bs = self.node("ShaderNodeBsdfPrincipled", "Surface")
        out = self.node("ShaderNodeOutputMaterial")
        self.put(bs.inputs["Base Color"], rgb(base) if isinstance(base, str) else base)
        self.put(bs.inputs["Metallic"], 0.0)
        self.put(bs.inputs["Roughness"], roughness)
        if height is not None:
            bump = self.node("ShaderNodeBump", "Shallow feather relief")
            self.put(bump.inputs["Strength"], strength)
            self.put(
                bump.inputs["Distance"],
                S["plumage"]["bump_distance"] if distance is None else distance,
            )
            self.put(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
        self.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
        right = ((self.sequence // 14) + 2) * 235.0
        bs.location = (right, 0.0)
        out.location = (right + 330.0, 0.0)
        return self.mat


def feather_tiles(g, course, transverse, warp, broad, seed,
                  body_density=False, seated=0.0):
    p = S["plumage"]

    # A slowly distorted feather tract carries short overlapping rows.
    # Row phase, width and curvature vary independently.
    if body_density:      # small feathers on neck and breast, larger ones on the back
        low = g.minimum(course, 8.0)
        course = low * 1.40 + (course - low) * 0.88
    u = course + 0.42 * (warp - 0.5) + 0.95 * (broad - 0.5)
    row = g.floor(u)
    along = g.fract(u)
    phase = g.noise(row * 1.271, seed, 8.41, detail=1.0)
    size = g.noise(row * 1.683, seed + 2.41, 1.73, detail=1.0)

    if body_density:
        density = g.mixf(
            g.smooth(-7.0, 2.1, row),
            p["neck_columns"],
            p["breast_columns"] + 2.0 * seated,
        )
        density = g.mixf(
            g.smooth(5.6, 13.0, row),
            density,
            p["trunk_columns"] + 2.0 * seated,
        )
        density = g.mixf(
            g.smooth(16.5 + 2.6 * seated, 22.6 + 3.5 * seated, row),
            density,
            p["tail_columns"],
        )
        columns = g.floor(density + 4.6 * (size - 0.5) + 0.5)
        span = transverse * columns
    else:
        columns = None
        span = transverse * (0.935 + 0.13 * size)

    span += row * 0.473 + (phase - 0.5) * 1.24
    span += 0.51 * (warp - 0.5) + 0.34 * (broad - 0.5)
    col = g.floor(span)
    v = g.fract(span)
    centre = (v - 0.5) * 2.0

    if body_density:
        cyclic = g.fract(col / columns) * TAU
        tone = g.noise(
            row * 1.51, g.sin(cyclic) * 4.7 + seed,
            g.cos(cyclic) * 4.7, detail=1.0,
        )
        shape = g.noise(
            row * 1.93, g.cos(cyclic) * 5.2,
            g.sin(cyclic) * 5.2 + seed, detail=1.0,
        )
    else:
        tone = g.noise(row * 1.51, col * 1.37, seed + 1.91, detail=1.0)
        shape = g.noise(row * 1.93, col * 1.17, seed + 5.32, detail=1.0)

    rounded = g.sqrt(1.0 - 0.93 * centre * centre)
    curve = 0.62 + 0.20 * (shape - 0.5)
    tip = 0.17 + curve * rounded
    tip += 0.52 * (tone - 0.5) + 0.03 * (warp - 0.5)
    tip += 0.20 * centre * (shape - 0.5)
    d = tip - along

    width = p["edge_width"] + 0.040 * (tone - 0.5)
    bar_width = p["bar_width"] + 0.075 * (shape - 0.5)
    edge = g.smooth(-0.010, 0.035, d) * (1.0 - g.smooth(width - 0.030, width + 0.070, d))
    bar = g.smooth(width - 0.015, width + 0.085, d) * (1.0 - g.smooth(width + 0.13, width + 0.42 + bar_width, d))

    # The lateral vanes feather out into their neighbours.
    vane = 1.0 - 0.72 * g.smooth(0.50, 0.98, abs(centre))
    edge *= vane * (0.22 + 0.78 * g.smooth(0.36, 0.60, shape))      # some tips are worn away
    bar *= 0.72 + 0.28 * g.smooth(0.34, 0.58, tone)
    bar *= 0.45 + 0.55 * vane
    shadow = g.band(d, -0.165, -0.022, 0.067)
    lip = g.band(d, -0.013, 0.12, 0.064)

    # Restrict individual colour changes to the visible portion of the vane.
    visible = g.smooth(-0.055, 0.055, d)
    local_tone = 0.5 + (tone - 0.5) * visible
    relief = 0.012 * lip - 0.006 * shadow + 0.009 * local_tone

    return {
        "row": row,
        "along": along,
        "tip": tip,
        "distance": d,
        "tone": local_tone,
        "edge": edge,
        "bar": bar,
        "shadow": shadow,
        "height": relief,
    }


def barred_plumage(g, ground, tiles, fibers, strength, edge_strength):
    tone = tiles["tone"]
    base = g.mix(0.52 * tone, ground, "slate_light")
    base = g.mix(0.40 * (1.0 - tone), base, "slate_dark")
    base = g.mix(0.065 * fibers, base, "edge_dull")
    base = g.mix(0.04 * tiles["shadow"] * strength, base, "edge_shadow")
    dark = g.mix(0.63 * tone, "bar", "bar_soft")
    bar_mix = tiles["bar"] * strength * (0.86 + 0.13 * tone)
    base = g.mix(bar_mix, base, dark, "Subterminal feather bars")
    feather_edge = g.mix(0.34 + 0.53 * tone, "edge_dull", "edge")
    edge_mix = tiles["edge"] * edge_strength * (0.82 + 0.16 * fibers)
    return g.mix(edge_mix, base, feather_edge, "Soft pale feather tips")


def flight_feathers(g, across, length, hand, underside, noise, end, seed,
                    folded=False):
    p = S["plumage"]
    bent = across + (noise - 0.5) * 0.075
    bent += 0.051 * g.sin(length * 4.6 + across * 0.73)
    vane = g.fract(bent)
    feather = g.floor(bent)
    tone = g.noise(feather * 1.51, 4.25, seed + 2.14, detail=1.0)
    shaft_at = 0.43 + 0.11 * (tone - 0.5) + 0.045 * hand
    shaft_at += 0.045 * (length - 0.5)
    shaft_distance = abs(vane - shaft_at)
    width = p["shaft_width"] * (1.05 - 0.27 * g.saturate(length))
    shaft = 1.0 - g.smooth(width * 0.30, width * 1.45, shaft_distance)
    shaft *= g.smooth(0.10, 0.40, length)
    shaft *= 1.0 - g.smooth(0.86, 1.02, end)

    shadow = 1.0 - g.smooth(0.0, 0.19, vane)
    rim = g.smooth(0.78, 0.98, vane)
    strand = g.noise(across * 9.8, length * 2.9, seed + 6.25, detail=1.4)
    barb = g.noise(
        across * 5.0 + length * 8.0,
        length * 2.1, seed + 2.13, detail=1.0,
    )

    primary = g.mix(0.20 + 0.62 * tone, "primary", "primary_light")
    secondary = g.mix(0.19 + 0.60 * tone, "secondary", "secondary_light")
    upper = g.mix(hand, secondary, primary)
    lower = g.mix(0.20 + 0.68 * tone, "flight_under", "flight_under_light")
    base = g.mix(underside, upper, lower)
    base = g.mix(0.058 * strand + 0.034 * barb, base, "quill")
    base = g.mix(0.38 * shadow, base, "black")
    base = g.mix(0.105 * rim, base, "brown_edge")

    shaft_strength = (0.21 + 0.26 * hand) * (1.0 - 0.47 * underside)
    base = g.mix(shaft * shaft_strength, base, "quill", "Pale tapered shafts")

    terminal = g.smooth(0.966, 0.995, end + 0.012 * (noise - 0.5))
    terminal *= (1.0 - hand) * (1.0 - 0.70 * underside)
    if folded:
        terminal *= 0.62
    base = g.mix(0.86 * terminal, base, "edge")
    height = 0.12 * shaft - 0.13 * shadow + 0.06 * rim
    height += 0.075 * strand + 0.035 * barb
    return base, height


def feather_material():
    g = Graph("EmperorGoose_Plumage", "slate")
    course, angle, station = g.attr("plumage")
    x, y, z = g.attr("surface")
    head_y, head_z, seated = g.attr("region")
    st, ct, unused = g.attr("flow")
    arc, drift_a, drift_b = g.attr("variation")
    around = g.scalar_attr("around")
    p = S["plumage"]

    # All noise is embedded in the local directions of the plumage.
    broad = g.noise(arc * 0.024, st * 2.67, ct * 2.67, detail=2.0)
    warp = g.noise(arc * 0.048, st * 5.7, ct * 5.7, detail=2.1)
    tract = g.noise(arc * 0.031, st * 3.7 + 3.2, ct * 3.7, detail=1.7)
    silk = g.noise(
        arc * 0.046, st * 25.0, ct * 25.0,
        detail=1.5, roughness=0.43,
    )
    barbs = g.noise(
        arc * 0.094, st * 34.0, ct * 34.0,
        detail=1.0, roughness=0.42,
    )
    fibers = 0.68 * silk + 0.32 * barbs

    angular_warp = 0.0085 * drift_a + 0.017 * (tract - 0.5)
    transverse = around + angular_warp
    u = course + 0.14 * drift_b + 0.46 * (tract - 0.5)
    tiles = feather_tiles(g, u, transverse, warp, broad, 2.51, True, seated)

    slate = g.mix(0.15 + 0.65 * broad, "slate_dark", "slate_light")
    breast = 1.0 - g.smooth(1.5, 7.0, station)
    slate = g.mix(0.32 * breast, slate, "breast")
    belly = g.smooth(0.59, 0.97, angle)
    slate = g.mix(0.42 * belly, slate, "belly")
    slate = g.mix(0.11 * tract, slate, "slate")

    strength = 0.93 - 0.66 * belly
    strength *= 1.0 - 0.19 * g.smooth(11.6, 15.9, station)
    strength *= 0.91 + 0.14 * warp
    edge_strength = (0.80 - 0.58 * belly) * (0.85 + 0.2 * tract)
    scaled = barred_plumage(g, slate, tiles, fibers, strength, edge_strength)
    scaled_height = tiles["height"] + 0.095 * fibers

    # The black throat climbs under the cheeks and narrows into the chin.
    cheek = g.smooth(-11.25, -6.35, station)
    limit = g.mixf(cheek, p["throat_at_cheek"], p["throat_at_neck"])
    limit += 0.019 * (warp - 0.5) + 0.006 * drift_a
    limit += 0.018 * g.sin(station * 0.83)
    throat = g.smooth(-0.017, 0.017, angle - limit)
    throat *= g.smooth(-12.73, -11.95, station)
    throat_color = g.mix(0.18 + 0.61 * fibers, "black", "throat_light")

    white = g.mix(0.73 + 0.24 * silk, "white_shadow", "white")
    warmth = g.noise(arc * 0.030, st * 4.1, ct * 4.1, detail=1.65)
    face = 1.0 - g.smooth(-10.35, -7.9, station)
    stain = 0.14 * face * g.smooth(0.48, 0.82, warmth) * (1.0 - throat)
    white = g.mix(stain, white, "face_stain")
    white = g.mix(0.045 * (1.0 - fibers), white, "white_warm")
    head = g.mix(throat, white, throat_color, "White crown and black throat")

    # Rounded nape and bib boundaries with fine feather-scale variation.
    nape_end = -0.58 + 0.95 * ct * ct + 0.18 * st
    bib_end = 0.14 + 0.92 * (angle - 0.48) + 0.24 * abs(st)
    neck_end = g.mixf(throat, nape_end, bib_end)
    neck_end += 0.42 * (warp - 0.5) + 0.18 * (broad - 0.5)
    neck_end += 0.24 * (tiles["tip"] - 0.5)
    neck = 1.0 - g.smooth(-0.15, 0.15, station - neck_end)
    base = g.mix(neck, scaled, head)
    height = g.mixf(neck, scaled_height, 0.145 * fibers + 0.028 * warp)

    # Rectrices emerge behind the grey under-tail coverts.
    tail_start = g.mixf(
        g.smooth(0.33, 0.74, angle),
        S["tail"]["dorsal_start"],
        S["tail"]["ventral_start"],
    )
    tail_start += 0.23 * (warp - 0.5) + 0.12 * drift_b
    tail_mask = g.smooth(-0.16, 0.16, station - tail_start)
    tail_phase = x / (10.5 + 0.65 * g.smooth(15.0, 18.5, station))
    tail_phase += 0.055 * (warp - 0.5)
    tail_v = g.fract(tail_phase)
    tail_shadow = 1.0 - g.smooth(0.01, 0.22, tail_v)
    tail_fiber = g.noise(x * 0.36, arc * 0.038, 7.21, detail=1.35)
    tail = g.mix(0.71 + 0.25 * tail_fiber, "white_shadow", "white")
    tail = g.mix(0.24 * tail_shadow, tail, "tail_shadow")
    base = g.mix(tail_mask, base, tail, "White rectrices")
    height = g.mixf(tail_mask, height, 0.10 * tail_fiber - 0.12 * tail_shadow)

    # Folded wing tracts follow the sculpted lateral contour of the bird.
    f = S["fold"]
    q = g.saturate((y - f["start"]) / (f["end"] - f["start"]))
    curve = 2.0 * q - 1.0
    lower = f["bottom"] + f["curve"] * curve * curve + f["rise"] * q
    lower += 2.3 * (warp - 0.5)
    elevation = z - lower
    fold_mask = g.smooth(-3.5, 4.5, elevation)
    fold_mask *= g.smooth(f["upper_angle"] - 0.025,
                          f["upper_angle"] + 0.045, angle)
    fold_mask *= g.smooth(f["start"], -30.0, y)
    fold_mask *= 1.0 - g.smooth(190.0, f["end"], y)
    fold_mask *= g.smooth(-1.5, 2.0, station) * seated

    fold_u = (y + 104.0) / 22.7 - elevation / 73.0
    fold_u += 0.19 * drift_a + 0.2 * (tract - 0.5)
    fold_v = elevation / 20.2 + 0.13 * drift_b
    fold_tiles = feather_tiles(g, fold_u, fold_v, warp, tract, 4.73)
    cover_ground = g.mix(0.25 + 0.60 * broad, "slate_dark", "slate")
    cover = barred_plumage(g, cover_ground, fold_tiles, fibers, 0.91, 0.79)

    # Long tertials and primaries are exposed in a tapering band below
    # the scapulars. Each vane has its own swept trajectory.
    fold_length = g.saturate((y + 25.0) / 247.0)
    fan = elevation / 9.9 + 0.74 * fold_length
    fan += 0.075 * (warp - 0.5) + 0.24 * q * q
    primaries = g.smooth(77.0, 163.0, y)
    remiges, remige_height = flight_feathers(
        g, fan, fold_length, primaries, 0.0, warp, fold_length, 2.73, True
    )

    remige_width = 7.0 + 24.0 * g.smooth(-22.0, 128.0, y)
    remige_width *= 1.0 - 0.44 * g.smooth(155.0, 232.0, y)
    remige_width += 4.0 * (fold_tiles["tip"] - 0.5)
    remige_width += 3.2 * (broad - 0.5)
    exposed = 1.0 - g.smooth(remige_width - 2.7, remige_width + 2.7, elevation)
    exposed *= g.smooth(-47.0, 43.0, y)

    fold_color = g.mix(exposed, cover, remiges)
    fold_height = g.mixf(
        exposed, fold_tiles["height"] + 0.08 * fibers, remige_height
    )
    lip_shadow = g.band(elevation, -7.0, 0.0, 3.0)
    lip_shadow *= g.smooth(-70.0, 20.0, y)
    lip_shadow *= (1.0 - g.smooth(179.0, 232.0, y)) * seated
    base = g.mix(0.21 * lip_shadow, base, "edge_shadow")
    base = g.mix(fold_mask, base, fold_color, "Folded scapulars and flight feathers")
    height = g.mixf(fold_mask, height, fold_height)
    height -= 0.07 * lip_shadow

    roughness = 0.736 + 0.112 * broad + 0.028 * silk
    return g.finish(base, roughness, height, 0.20)


def wing_material():
    g = Graph("EmperorGoose_WingFeathers", "slate")
    q, transverse, remex = g.attr("plumage")
    x, y, distance = g.attr("surface")
    upper, length, t = g.attr("region")
    hand, root, unused = g.attr("flow")
    seed, wave, span = g.attr("variation")

    warp = g.noise(transverse * 0.84, q * 3.1, seed + 2.45, detail=2.1)
    broad = g.noise(transverse * 0.29, q * 1.27, seed + 7.35, detail=1.9)
    fibers = g.noise(transverse * 5.9, q * 2.34, seed + 5.15, detail=1.5)
    tract = g.noise(transverse * 0.43, q * 1.85, seed + 1.62, detail=1.8)

    along = q * S["plumage"]["covert_rows"] - 0.68
    along += 0.13 * wave + 0.20 * (tract - 0.5)
    across = transverse + 0.08 * wave + 0.15 * (warp - 0.5)
    tiles = feather_tiles(g, along, across, warp, broad, seed + 5.26)

    upper_ground = g.mix(0.20 + 0.66 * broad, "slate_dark", "slate_light")
    upper_cover = barred_plumage(
        g, upper_ground, tiles, fibers,
        0.80 - 0.10 * hand,
        0.69 - 0.11 * hand,
    )

    lower_cover = g.mix(0.23 + 0.59 * broad, "wing_under", "wing_under_light")
    lower_cover = g.mix(0.085 * tiles["shadow"], lower_cover, "edge_shadow")
    lower_cover = g.mix(0.075 * fibers, lower_cover, "white_shadow")
    cover = g.mix(upper, lower_cover, upper_cover)

    boundary = 2.0 - tiles["row"] + tiles["tip"] - tiles["along"]
    cover_mask = g.smooth(-0.105, 0.105, boundary)
    cover_mask = g.maximum(cover_mask, 1.0 - root)
    cover_mask *= 1.0 - g.smooth(0.71, 0.88, span) * g.smooth(0.05, 0.53, t)

    feather_noise = g.noise(remex * 1.8, length * 4.3, seed + 9.7, detail=1.8)
    primary = g.smooth(5.7, 9.2, remex)
    flight_color, flight_height = flight_feathers(
        g, remex, length, primary, 1.0 - upper,
        feather_noise, t, seed,
    )

    base = g.mix(cover_mask, flight_color, cover, "Greater covert boundary")
    overlap = g.band(boundary, -0.25, -0.01, 0.09)
    base = g.mix(0.19 * overlap * upper, base, "black")

    leading = 1.0 - g.smooth(0.012, 0.145, t)
    leading_color = g.mix(0.27 + 0.54 * fibers, "slate_dark", "slate")
    leading_color = g.mix(1.0 - upper, leading_color, lower_cover)
    base = g.mix(leading * 0.66, base, leading_color)

    cover_height = tiles["height"] * (0.29 + 0.71 * upper) + 0.09 * fibers
    height = g.mixf(cover_mask, flight_height, cover_height)
    height -= 0.065 * overlap
    roughness = 0.745 + 0.097 * broad + 0.028 * fibers
    return g.finish(base, roughness, height, 0.20, 0.00026)


def bill_material():
    g = Graph("EmperorGoose_Bill", "bill_pink")
    y, z, pose = g.attr("region")
    x, actual_y, actual_z = g.attr("surface")
    st, ct, unused = g.attr("flow")
    lateral = abs(st)
    b = S["bill"]

    grain = g.noise(y * 0.12, x * 0.21, z * 0.19, detail=1.45)
    wash = g.noise(y * 0.061, x * 0.082, z * 0.085, detail=1.8)
    pink = g.mix(0.16 + 0.66 * wash, "bill_pink", "bill_light")
    blue = g.smooth(-331.0, -318.0, y) * (1.0 - g.smooth(-311.0, -299.0, y))
    blue *= g.smooth(-2.0, 4.7, z)
    pink = g.mix(0.68 * blue, pink, "bill_blue")
    pink = g.mix(0.055 * grain, pink, "bill_nail")

    seam = -4.16 + 0.095 * (y + 333.0) - 0.28 * lateral
    seam += 0.18 * (grain - 0.5)
    lower = 1.0 - g.smooth(-0.56, 0.56, z - seam)
    lower_color = g.mix(0.43 * wash, "black", "bill_dark")
    base = g.mix(lower, pink, lower_color, "Black lower mandible")
    mouth = 1.0 - g.smooth(0.16, 0.84, abs(z - seam))
    base = g.mix(0.78 * mouth * lateral, base, "black")

    nail = 1.0 - g.smooth(
        b["nail_end"] - 1.15, b["nail_end"] + 1.20, y + 2.7 * lateral
    )
    nail *= g.smooth(-7.0, -3.5, z)
    base = g.mix(0.94 * nail, base, "bill_nail")

    u = (y - b["nostril_y"]) / b["nostril_length"]
    v = (z - b["nostril_z"] - 0.11 * (y - b["nostril_y"])) / b["nostril_height"]
    nostril = 1.0 - g.smooth(0.46, 1.35, u * u + v * v)
    nostril *= g.smooth(0.44, 0.78, lateral)
    base = g.mix(0.93 * nostril, base, "bill_nostril")

    roughness = 0.36 + 0.095 * wash + 0.028 * grain
    return g.finish(base, roughness, 0.10 * grain, 0.13, 0.00010)


def eye_material():
    g = Graph("EmperorGoose_Eye", "eye_iris_dark")
    u, v, radius = g.attr("region")
    r = g.sqrt(u * u + v * v)
    grain = g.noise(u * 3.8, v * 3.8, 0.83, detail=1.0)
    iris = g.mix(0.25 + 0.57 * grain, "eye_iris_dark", "eye_iris")
    pupil = 1.0 - g.smooth(0.46, 0.60, r)
    base = g.mix(pupil, iris, "eye_pupil")
    base = g.mix(g.smooth(0.77, 0.96, r), base, "eye_iris_dark")
    return g.finish(base, 0.135 + 0.045 * r)


def foot_material():
    g = Graph("EmperorGoose_TuckedFeet", "foot")
    along, across, top = g.attr("plumage")
    x, y, z = g.attr("surface")
    texture = g.noise(y * 0.055, x * 0.12, z * 0.11, detail=1.8)
    base = g.mix(0.23 + 0.59 * texture, "foot", "foot_light")
    underside = 1.0 - g.smooth(-0.94, 0.30, top)
    base = g.mix(0.31 * underside, base, "foot_shadow")
    web = g.smooth(0.5, 0.95, along)
    toe = g.fract((across + 1.0) * 1.55)
    toe = 1.0 - g.smooth(0.02, 0.23, abs(toe - 0.5))
    base = g.mix(0.19 * web * toe, base, "foot_light")
    return g.finish(
        base, 0.65 + 0.09 * texture,
        0.12 * texture + 0.13 * web * toe, 0.16, 0.00022,
    )


def build_materials():
    MATERIALS["body"] = feather_material()
    MATERIALS["wing"] = wing_material()
    MATERIALS["bill"] = bill_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["foot"] = foot_material()


def triangle_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def build():
    build_materials()
    flying = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()
    objects = (flying, left, right, floating)

    total = sum(triangle_count(obj) for obj in objects)
    assert total <= 6600, "Triangle budget exceeded: %d" % total

    for obj in objects:
        mesh = obj.data
        detail = mesh.attributes.get("detail")
        assert detail is not None
        assert detail.domain == 'FACE'
        assert detail.data_type == 'FLOAT'
        assert len(detail.data) == len(mesh.polygons)
        assert all(p.material_index < len(mesh.materials) for p in mesh.polygons)
        assert len(mesh.uv_layers) == 0

    assert abs(left.location.x - S["shoulder"][0] * U) < 1.0e-7
    assert abs(right.location.x + S["shoulder"][0] * U) < 1.0e-7
    assert abs(floating.location.z + 0.75) < 1.0e-7

    return objects


build()
