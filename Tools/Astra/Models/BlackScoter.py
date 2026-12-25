import bpy
import bmesh
import mathutils
import math
import random


# Species measurements are in millimetres. Colours are given in sRGB.
SPECIES = {
    "name": "BlackScoter",
    "seed": 71983,
    "unit": 0.001,
    "shoulder": (52.0, -50.0, 25.0),
    "sitting_origin": (0.0, 0.0, -520.0),

    "colour": {
        "back": (30, 30, 35),
        "back_edge": (49, 48, 54),
        "flank": (32, 30, 30),
        "belly": (36, 32, 29),
        "body_edge": (55, 49, 44),
        "head": (28, 28, 32),
        "head_sheen": (39, 38, 48),
        "covert": (29, 29, 33),
        "covert_edge": (53, 51, 54),
        "under_covert": (34, 32, 32),
        "primary": (34, 33, 36),
        "primary_edge": (55, 52, 53),
        "primary_shaft": (64, 60, 58),
        "silver": (125, 126, 130),
        "silver_edge": (153, 152, 153),
        "silver_shaft": (163, 161, 158),
        "tail": (32, 31, 33),
        "bill": (24, 24, 23),
        "bill_upper": (38, 37, 35),
        "bill_tip": (42, 40, 37),
        "knob": (236, 150, 36),
        "knob_light": (247, 175, 48),
        "knob_root": (201, 105, 22),
        "iris": (53, 35, 23),
        "pupil": (15, 13, 12),
        "eye_edge": (29, 25, 23),
        "foot": (42, 37, 33),
    },

    "roughness": {
        "body": 0.805,
        "head": 0.735,
        "wing": 0.805,
        "flight_feathers": 0.775,
        "bill": 0.405,
        "knob": 0.437,
        "eye": 0.165,
        "foot": 0.66,
    },

    "plumage": {
        "circumference": 24.0,
        "head_pitch": 7.5,
        "body_pitch": 19.0,
        "body_bump": 0.00048,
        "wing_bump": 0.00039,
        "strand_bump": 0.000072,
        "covert_rows": 3.0,
        "covert_end": 0.545,
        "folded_covert_end": 0.575,
    },

    # Flight stations are (y, upper z, lower z, half-width).
    "flight": {
        "segments": 16,
        "nose": (-206.0, 25.0),
        "rings": [
            (-204.0, 34.0, 16.5, 8.2),
            (-201.0, 42.5, 10.2, 14.3),
            (-197.0, 49.5, 4.7, 19.3),
            (-191.0, 55.9, -0.4, 24.1),
            (-184.0, 60.0, -3.8, 27.3),
            (-176.0, 61.8, -5.7, 29.0),
            (-168.0, 61.0, -6.9, 29.3),
            (-160.0, 57.9, -8.2, 28.9),
            (-152.0, 53.6, -9.9, 27.8),
            (-144.0, 49.7, -12.4, 26.8),
            (-136.0, 46.8, -15.4, 26.9),
            (-128.0, 45.5, -19.1, 28.2),
            (-120.0, 45.5, -23.7, 30.7),
            (-112.0, 46.9, -29.0, 34.1),
            (-104.0, 49.0, -34.8, 38.5),
            (-96.0, 51.6, -40.8, 43.5),
            (-87.0, 54.7, -47.1, 49.0),
            (-76.0, 58.0, -53.7, 55.6),
            (-64.0, 61.1, -59.0, 61.8),
            (-50.0, 64.2, -63.2, 66.5),
            (-34.0, 66.3, -66.2, 70.3),
            (-14.0, 67.2, -67.8, 72.3),
            (7.0, 66.8, -67.5, 72.5),
            (30.0, 65.2, -65.2, 71.0),
            (52.0, 62.0, -60.9, 67.8),
            (74.0, 57.7, -54.4, 63.2),
            (94.0, 51.6, -46.2, 57.6),
            (112.0, 44.8, -37.2, 51.2),
            (128.0, 37.6, -28.3, 44.7),
            (141.0, 31.0, -20.6, 39.6),
            (153.0, 25.5, -14.0, 35.7),
            (165.0, 20.9, -8.0, 33.7),
            (179.0, 16.8, -2.0, 32.7),
            (197.0, 13.0, 3.7, 31.9),
        ],
        "shoulder_relief": (5.1, -48.0, 33.0, 1.01, 0.41),
        "head_range": (-147.0, -98.0),
        "eye": (-177.1, 32.9),
        "bill_offset": (0.0, 0.0),
        "tail": {
            "tip": 240.0,
            "width": 29.3,
            "outer_recession": 27.0,
            "base_z": 8.3,
            "rise": 4.5,
            "half_thickness": 1.05,
            "notch": 3.4,
        },
    },

    # Sitting stations are (upper y, upper z, lower y, lower z, half-width).
    # The changing cross-section planes form the head, tucked neck and breast.
    "sitting": {
        "segments": 24,
        "nose": (-165.0, 148.0),
        "rings": [
            (-163.0, 157.0, -163.0, 139.5, 8.2),
            (-160.0, 165.5, -160.0, 133.2, 14.3),
            (-156.0, 172.5, -156.0, 127.7, 19.3),
            (-150.0, 178.9, -150.0, 122.6, 24.1),
            (-143.0, 183.0, -143.0, 118.7, 27.3),
            (-135.0, 185.0, -137.0, 114.6, 29.0),
            (-127.0, 184.2, -133.0, 110.4, 29.3),
            (-119.0, 181.6, -131.0, 105.8, 29.0),
            (-111.0, 177.4, -131.0, 100.4, 28.7),
            (-104.0, 171.5, -132.4, 94.2, 28.3),
            (-98.0, 164.3, -134.7, 87.2, 28.0),
            (-94.0, 156.2, -138.0, 79.2, 28.2),
            (-92.0, 147.5, -142.0, 71.2, 29.2),
            (-92.0, 138.6, -146.5, 63.2, 31.0),
            (-93.0, 129.6, -151.0, 55.2, 33.9),
            (-93.0, 120.8, -155.0, 47.0, 37.5),
            (-91.0, 112.2, -158.0, 38.5, 41.9),
            (-86.0, 104.8, -159.0, 29.7, 47.0),
            (-78.0, 98.5, -158.0, 20.0, 52.1),
            (-66.0, 93.5, -154.7, 10.2, 57.0),
            (-51.0, 90.0, -148.0, -0.5, 61.5),
            (-34.0, 87.8, -136.0, -11.6, 65.5),
            (-15.0, 86.6, -119.0, -22.3, 69.0),
            (5.0, 86.0, -97.0, -32.5, 71.1),
            (25.0, 85.3, -70.0, -41.1, 72.6),
            (44.0, 83.9, -40.0, -47.4, 73.0),
            (62.0, 81.7, -8.0, -50.0, 72.5),
            (78.0, 78.1, 24.0, -48.7, 70.8),
            (93.0, 73.8, 54.0, -43.2, 67.0),
            (107.0, 69.2, 80.0, -35.0, 61.6),
            (120.0, 65.3, 102.0, -24.2, 55.1),
            (132.0, 62.7, 120.0, -12.3, 48.2),
            (143.0, 61.2, 135.0, 0.3, 41.8),
            (153.0, 61.4, 148.0, 13.0, 36.6),
            (162.0, 62.9, 160.0, 25.3, 33.3),
            (171.0, 65.2, 171.0, 37.3, 31.2),
            (181.0, 68.4, 181.0, 48.1, 29.9),
            (191.0, 72.0, 191.0, 57.2, 29.0),
            (201.0, 76.0, 201.0, 65.0, 28.2),
        ],
        "head_range": (10.0, 19.0),
        "eye": (-136.1, 155.9),
        "bill_offset": (41.0, 123.0),
        "tail": {
            "tip": 237.0,
            "width": 26.7,
            "outer_recession": 22.0,
            "base_z": 70.5,
            "rise": 15.5,
            "half_thickness": 1.1,
            "notch": 3.3,
        },
        # y, dorsal feather boundary, lower folded-wing boundary, relief
        "fold": [
            (-111.0, 0.91, 0.95, 0.0),
            (-94.0, 0.61, 1.24, 2.3),
            (-72.0, 0.41, 1.51, 4.5),
            (-43.0, 0.31, 1.67, 5.5),
            (-10.0, 0.25, 1.77, 6.1),
            (25.0, 0.23, 1.77, 6.0),
            (60.0, 0.22, 1.66, 5.6),
            (91.0, 0.21, 1.49, 5.0),
            (119.0, 0.20, 1.28, 4.3),
            (142.0, 0.19, 1.05, 3.6),
            (162.0, 0.18, 0.83, 2.8),
            (180.0, 0.19, 0.61, 2.0),
            (196.0, 0.21, 0.39, 1.0),
            (208.0, 0.24, 0.26, 0.0),
        ],
    },

    "bill": {
        "front": (-240.0, 8.3),
        "rear": (-185.0, 21.0),
        # y, half-width, underside, upper bill, swelling, orange coverage
        "stations": [
            (-239.2, 6.2, 7.0, 10.0, 0.0, 0.0),
            (-237.3, 11.5, 5.7, 11.7, 0.0, 0.0),
            (-233.4, 15.0, 5.0, 13.5, 0.0, 0.0),
            (-228.0, 16.3, 4.9, 15.0, 0.0, 0.0),
            (-222.0, 16.1, 5.0, 17.0, 0.2, 0.0),
            (-218.0, 15.8, 5.4, 18.8, 2.8, 0.15),
            (-215.0, 15.6, 5.8, 20.2, 10.2, 0.97),
            (-211.0, 15.5, 6.3, 21.8, 18.4, 1.0),
            (-207.0, 15.6, 6.9, 23.6, 22.2, 1.0),
            (-203.0, 15.8, 7.5, 25.8, 21.8, 1.0),
            (-199.0, 15.9, 8.3, 27.7, 16.8, 0.96),
            (-195.0, 15.3, 9.3, 29.2, 8.6, 0.38),
            (-189.0, 13.0, 11.0, 30.5, 1.0, 0.0),
        ],
        # x fraction, bill height fraction, knob curvature, pigmentation
        "profile": [
            (0.000, 1.000, 1.000, 1.00),
            (0.455, 0.984, 0.908, 1.00),
            (0.775, 0.920, 0.615, 0.93),
            (0.952, 0.768, 0.172, 0.21),
            (1.000, 0.475, 0.000, 0.00),
            (0.927, 0.177, 0.000, 0.00),
            (0.608, 0.036, 0.000, 0.00),
            (0.000, 0.000, 0.000, 0.00),
        ],
    },

    "eye": {
        "radius": 3.65,
        "segments": 12,
        "rings": [(1.08, -0.35), (0.80, 0.39)],
        "apex": 0.73,
        "back": 2.0,
    },

    "foot": {
        "start": (17.0, 112.0, -20.0),
        "rings": [
            (18.0, 120.0, -21.0, 5.4, 5.4),
            (20.0, 133.0, -22.2, 6.5, 5.1),
            (22.0, 146.0, -19.6, 7.0, 4.4),
            (24.0, 163.0, -14.2, 8.4, 2.9),
        ],
        "end_x": 25.0,
        "end_width": 9.4,
        "end_y": 180.0,
        "end_z": -8.4,
        "toe_lengths": (3.5, 0.5, 8.4, 2.2, 10.3, 2.5, 5.7),
        "tip_thickness": 0.83,
    },

    "wing": {
        "root_pole": (20.0, -39.0, 24.0),
        "tip_pole": (360.0, 10.0, 23.5),
        "leading": [
            (20.0, -39.0),
            (26.0, -56.0),
            (36.0, -72.0),
            (53.0, -82.5),
            (76.0, -87.0),
            (105.0, -88.0),
            (135.0, -86.5),
            (165.0, -82.0),
            (190.0, -79.8),
            (210.0, -76.5),
            (230.0, -71.8),
            (250.0, -65.0),
            (270.0, -56.0),
            (290.0, -45.4),
            (310.0, -33.6),
            (330.0, -20.1),
            (343.0, -9.3),
            (353.0, 0.8),
            (360.0, 10.0),
        ],
        # Leading x, trailing x, trailing y, feather reach, tract coordinate
        "roots": [
            (26.0, 26.0, -21.0, 1.0, -2.3),
            (36.0, 36.0, -4.0, 1.0, -1.7),
            (53.0, 54.0, 13.5, 1.0, -0.9),
            (76.0, 79.0, 23.0, 1.0, 0.0),
        ],
        "secondary": {
            "count": 6,
            "leading_start": 76.0,
            "leading_end": 165.0,
            "trailing_start": 79.0,
            "trailing_end": 182.0,
            "rear": [
                (79.0, 23.0),
                (104.0, 24.1),
                (132.0, 23.3),
                (156.0, 21.6),
                (182.0, 20.0),
            ],
            "scallop": (1.2, 2.0),
        },
        "primaries": [
            (170.0, 194.0, 21.1, 0.991, 6.55),
            (175.0, 205.0, 22.9, 1.000, 7.00),
            (180.0, 217.0, 24.7, 0.985, 7.53),
            (185.0, 230.0, 27.0, 1.000, 8.00),
            (190.0, 244.0, 30.0, 0.970, 8.52),
            (194.0, 254.0, 32.1, 0.997, 8.88),
            (198.0, 263.0, 34.1, 1.000, 9.16),
            (202.0, 268.0, 35.2, 0.958, 9.53),
            (206.0, 276.0, 37.0, 0.997, 9.89),
            (210.0, 285.0, 39.0, 1.000, 10.17),
            (214.0, 289.0, 40.0, 0.949, 10.53),
            (218.0, 298.0, 42.0, 0.999, 10.91),
            (222.0, 307.0, 44.0, 0.996, 11.15),
            (226.0, 311.0, 44.6, 0.936, 11.52),
            (230.0, 320.0, 45.3, 1.000, 11.90),
            (234.0, 329.0, 44.2, 0.997, 12.14),
            (238.0, 332.0, 43.0, 0.943, 12.52),
            (244.0, 342.0, 40.7, 0.999, 12.89),
            (250.0, 350.0, 36.0, 1.000, 13.13),
            (258.0, 353.0, 32.5, 0.954, 13.50),
            (271.0, 357.0, 26.2, 0.998, 13.84),
            (292.0, 359.0, 20.0, 1.000, 14.10),
            (323.0, 357.5, 15.4, 1.000, 14.37),
            (343.0, 356.5, 12.7, 1.000, 14.58),
        ],
        # Chord fraction, thickness fraction, underside weight
        "section": [
            (0.000, 0.000, 0.50),
            (0.057, 1.000, 0.00),
            (0.235, 0.940, 0.00),
            (0.515, 0.675, 0.00),
            (0.795, 0.350, 0.00),
            (1.000, 0.135, 0.00),
            (1.000, -0.135, 1.00),
            (0.795, -0.350, 1.00),
            (0.515, -0.675, 1.00),
            (0.235, -0.940, 1.00),
            (0.057, -1.000, 1.00),
        ],
        # Leading x, half-thickness, camber, leading z, trailing z
        "airfoil": [
            (20.0, 0.0, 0.0, 24.0, 24.0),
            (26.0, 8.3, 1.8, 24.0, 23.0),
            (36.0, 13.5, 3.1, 24.0, 22.0),
            (53.0, 14.5, 4.6, 24.5, 20.5),
            (76.0, 10.3, 6.0, 23.5, 19.8),
            (105.0, 8.0, 6.7, 23.0, 19.6),
            (165.0, 7.0, 6.4, 23.0, 20.0),
            (210.0, 6.4, 5.7, 23.4, 20.9),
            (250.0, 5.1, 4.8, 24.0, 21.6),
            (292.0, 3.6, 3.5, 24.2, 22.0),
            (323.0, 2.4, 2.0, 24.0, 22.5),
            (343.0, 1.5, 0.9, 23.8, 23.0),
            (360.0, 0.0, 0.0, 23.5, 23.5),
        ],
        "silver_start": (5.5, 7.6),
    },
}


S = SPECIES
MM = S["unit"]
PI = math.pi
TAU = 2.0 * PI
random.seed(S["seed"])
MATERIALS = {}


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def interpolate(table, x):
    if x <= table[0][0]:
        return tuple(table[0][1:])
    if x >= table[-1][0]:
        return tuple(table[-1][1:])
    for a, b in zip(table, table[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return tuple(lerp(u, v, t) for u, v in zip(a[1:], b[1:]))
    return tuple(table[-1][1:])


def colour(name):
    def linear(c):
        v = c / 255.0
        if v <= 0.04045:
            return v / 12.92
        return ((v + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in S["colour"][name]) + (1.0,)


class Builder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = mathutils.Vector(origin)
        self.points = []
        self.faces = []
        self.detail = []
        self.material_names = []
        self.material_indices = []
        self.attributes = {
            "flow": [],
            "field": [],
            "fold": [],
            "tract": [],
        }

    def vertex(self, p, flow=(0.0, 0.0, 0.0),
               field=(0.0, 0.0, 0.0),
               fold=(0.0, 0.0, 0.0),
               tract=(0.0, 0.0, 0.0)):
        index = len(self.points)
        self.points.append(tuple(p))
        self.attributes["flow"].append(tuple(flow))
        self.attributes["field"].append(tuple(field))
        self.attributes["fold"].append(tuple(fold))
        self.attributes["tract"].append(tuple(tract))
        return index

    def face(self, vertices, material, detail=0.2):
        ids = tuple(vertices)
        if len(ids) < 3 or len(set(ids)) != len(ids):
            raise ValueError("Invalid face in " + self.name)
        if material not in self.material_names:
            self.material_names.append(material)
        self.faces.append(ids)
        self.detail.append(detail)
        self.material_indices.append(self.material_names.index(material))

    def bridge(self, a, b, material, detail=0.2):
        if len(a) != len(b):
            raise ValueError("Mismatched rings")
        for j in range(len(a)):
            k = (j + 1) % len(a)
            self.face((a[j], a[k], b[k], b[j]), material, detail)

    def fan(self, pole, ring, material, detail=0.2):
        for j in range(len(ring)):
            self.face(
                (pole, ring[j], ring[(j + 1) % len(ring)]),
                material, detail
            )

    def orient(self):
        # Establish consistent winding, then use signed volume to orient
        # every closed component independently.
        edges = {}
        for fi, face in enumerate(self.faces):
            for a, b in zip(face, face[1:] + face[:1]):
                key = (min(a, b), max(a, b))
                edges.setdefault(key, []).append((fi, a < b))

        neighbours = [[] for _ in self.faces]
        for edge, links in edges.items():
            if len(links) != 2:
                raise ValueError("Non-manifold edge in " + self.name)
            (a, da), (b, db) = links
            flip = da == db
            neighbours[a].append((b, flip))
            neighbours[b].append((a, flip))

        winding = {}
        for seed in range(len(self.faces)):
            if seed in winding:
                continue

            winding[seed] = False
            stack = [seed]
            component = []

            while stack:
                f = stack.pop()
                component.append(f)
                for g, invert in neighbours[f]:
                    value = winding[f] ^ invert
                    if g in winding:
                        if winding[g] != value:
                            raise ValueError("Inconsistent surface winding")
                    else:
                        winding[g] = value
                        stack.append(g)

            volume = 0.0
            origin = mathutils.Vector(self.points[self.faces[seed][0]])
            for fi in component:
                ids = self.faces[fi]
                if winding[fi]:
                    ids = ids[::-1]
                a = mathutils.Vector(self.points[ids[0]]) - origin
                for j in range(1, len(ids) - 1):
                    b = mathutils.Vector(self.points[ids[j]]) - origin
                    c = mathutils.Vector(self.points[ids[j + 1]]) - origin
                    volume += a.dot(b.cross(c))

            if abs(volume) < 1.0e-8:
                raise ValueError("Zero-volume component")

            for fi in component:
                if winding[fi] ^ (volume < 0.0):
                    self.faces[fi] = self.faces[fi][::-1]

    def finish(self, world_origin=None):
        self.orient()
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        positions = [
            tuple((mathutils.Vector(p) - self.origin) * MM)
            for p in self.points
        ]
        mesh.from_pydata(positions, [], self.faces)
        mesh.update()

        for name in self.material_names:
            mesh.materials.append(MATERIALS[name])

        for p in mesh.polygons:
            p.material_index = self.material_indices[p.index]
            p.use_smooth = True

        for name, values in self.attributes.items():
            attr = mesh.attributes.new(name, "FLOAT_VECTOR", "POINT")
            for i, value in enumerate(values):
                attr.data[i].vector = value

        detail = mesh.attributes.new("detail", "FLOAT", "FACE")
        for i, value in enumerate(self.detail):
            detail.data[i].value = value

        mesh.update()
        mesh.calc_loop_triangles()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        if world_origin is None:
            obj.location = self.origin * MM
        else:
            obj.location = mathutils.Vector(world_origin) * MM
        return obj


def folded_wing(y, angle, station_index):
    table = S["sitting"]["fold"]
    lo, hi, maximum = interpolate(table, y)
    width = max(hi - lo, 0.20)
    relative = (angle - lo) / width
    start = smooth(-111.0, -66.0, y)
    end = 1.0 - smooth(173.0, 208.0, y)
    active = start * end * smooth(14.0, 21.0, float(station_index))

    dorsal = smooth(-0.13, 0.16, angle - lo)
    lower = 1.0 - smooth(-0.11, 0.075, angle - hi)
    coverage = active * dorsal * lower

    rounded = math.sin(PI * clamp(relative))
    lower_roll = math.exp(-((relative - 0.80) / 0.19) ** 2)
    relief = 0.35 * maximum * coverage * (
        0.60 + 0.27 * rounded + 0.25 * lower_roll
    )

    # A shallow hollow below the folded coverts is part of the body surface.
    crease = math.exp(-((angle - hi - 0.095) / 0.115) ** 2)
    relief -= maximum * 0.20 * active * crease

    t = clamp((y + 104.0) / 305.0, -0.25, 1.15)
    convergence = smooth(92.0, 198.0, y)
    fan = relative * lerp(8.4, 5.5, convergence)
    fan += 0.58 * t + 0.17 * math.sin(PI * t)
    fan += 0.12 * math.sin(3.9 * t + 0.61 * relative)
    t += 0.065 * relative * (1.0 - convergence)
    return relief, (fan, t, coverage), (relative, active, crease * active)


def body_surface(builder, pose):
    cfg = S[pose]
    seated = pose == "sitting"
    n = cfg["segments"]
    material = "SittingPlumage" if seated else "Plumage"
    plumage = S["plumage"]
    y0, z0 = cfg["nose"]

    front = builder.vertex(
        (0.0, y0, z0),
        (0.0, 0.0, 1.0),
        (1.0, 0.0, 0.0),
    )

    rings = []
    previous_top = (y0, z0)
    previous_bottom = (y0, z0)
    previous_head = 1.0
    distance = 0.0

    for ri, station in enumerate(cfg["rings"]):
        if seated:
            yt, zt, yb, zb, width = station
            head = 1.0 - smooth(*cfg["head_range"], float(ri))
        else:
            yt, zt, zb, width = station
            yb = yt
            head = 1.0 - smooth(*cfg["head_range"], yt)

        ds = 0.5 * (
            math.hypot(yt - previous_top[0], zt - previous_top[1])
            + math.hypot(yb - previous_bottom[0], zb - previous_bottom[1])
        )
        pitch = lerp(
            plumage["body_pitch"], plumage["head_pitch"],
            0.5 * (head + previous_head)
        )
        distance += ds / pitch
        previous_top = (yt, zt)
        previous_bottom = (yb, zb)
        previous_head = head

        ring = []

        for j in range(n):
            theta = TAU * (j + 0.5) / n
            signed = (theta + PI) % TAU - PI
            angle = abs(signed)

            # Concentrate part of the sitting cross-section around the
            # lower edge of the folded wing while keeping a continuous skin.
            if seated:
                centre_y = 0.5 * (yt + yb)
                lo, hi, strength = interpolate(cfg["fold"], centre_y)
                influence = (
                    smooth(15.0, 23.0, float(ri))
                    * (1.0 - smooth(30.0, 36.0, float(ri)))
                )
                delta = (hi - angle) * math.exp(
                    -((angle - hi) / 0.48) ** 2
                )
                angle += delta * 0.30 * influence
                signed = math.copysign(angle, signed)

            ss = math.sin(signed)
            cc = math.cos(signed)
            f = 0.5 * (cc + 1.0)
            y = lerp(yb, yt, f)
            z = lerp(zb, zt, f)
            x = width * ss * (1.0 - 0.032 * cc * (1.0 - head))

            fold = (0.0, 0.0, 0.0)
            tract = (0.0, 0.0, 0.0)

            if seated:
                relief, fold, tract = folded_wing(y, angle, ri)
                x += ss * relief
                z += cc * relief * 0.88
            else:
                amp, yc, spread, ac, aw = cfg["shoulder_relief"]
                swelling = amp * math.exp(
                    -((y - yc) / spread) ** 2
                    - ((angle - ac) / aw) ** 2
                )
                x += ss * swelling
                z += cc * swelling

            tail = smooth(151.0, 201.0, y)
            k = n // 2
            top_index = j if j < n // 4 else j - n
            if cc < 0.0:
                top_index = (n // 2 - 1 - j) % n
                if top_index >= n // 4:
                    top_index -= n
            linear_x = (top_index + 0.5) / (k * 0.5 - 0.5)

            if tail > 0.0:
                x = lerp(x, width * linear_x, tail * 0.84)

            lane = (linear_x + 1.0) * 0.5 * (k - 1)
            longitudinal = distance
            longitudinal += 0.17 * math.cos(2.0 * signed) * (1.0 - head)
            longitudinal += 0.066 * ss * math.sin(distance * 0.91)

            ring.append(builder.vertex(
                (x, y, z),
                (longitudinal, ss, cc),
                (head, lane, tail),
                fold,
                tract,
            ))

        if not rings:
            builder.fan(front, ring, material, 0.45)
        else:
            detail = 0.45 if ri <= (9 if seated else 8) else 0.2
            builder.bridge(rings[-1], ring, material, detail)
        rings.append(ring)

    append_tail(builder, rings[-1], cfg["tail"], distance, material)
    return rings


def append_tail(builder, old_ring, cfg, distance, material):
    n = len(old_ring)
    k = n // 2
    source_top = []
    source_bottom = []

    for j in range(-n // 4, n // 4):
        source_top.append(old_ring[j % n])
        source_bottom.append(old_ring[(n // 2 - 1 - j) % n])

    upper = []
    lower = []
    old_y = max(builder.points[i][1] for i in old_ring)
    rng = random.Random(S["seed"] + n * 17)

    for j in range(2 * k - 1):
        u = j / (2.0 * (k - 1))
        s = 2.0 * u - 1.0
        a = abs(s)
        y = cfg["tip"] - cfg["outer_recession"] * a ** 1.68

        if j % 2:
            y -= cfg["notch"] * rng.uniform(0.75, 1.15)
        else:
            y -= rng.uniform(0.0, 0.95) * a

        if j == 2 * (k // 2):
            y = cfg["tip"]

        x = cfg["width"] * s * (1.0 - 0.025 * a)
        q = (y - old_y) / max(1.0, cfg["tip"] - old_y)
        z = cfg["base_z"] + cfg["rise"] * q - 1.8 * s * s
        z += 0.24 * math.sin(4.0 * PI * u)
        thickness = cfg["half_thickness"] * (1.0 - 0.12 * a)
        along = distance + (y - old_y) / 22.0
        lane = j * 0.5

        upper.append(builder.vertex(
            (x, y, z + thickness),
            (along, s * 0.60, 0.95),
            (0.0, lane, 1.0),
        ))
        lower.append(builder.vertex(
            (x, y, z - thickness),
            (along, s * 0.60, -0.95),
            (0.0, lane, 1.0),
        ))

    for j in range(k - 1):
        e = j * 2
        for source, edge in ((source_top, upper), (source_bottom, lower)):
            builder.face((source[j], edge[e], edge[e + 1]), material)
            builder.face((source[j], edge[e + 1], source[j + 1]), material)
            builder.face((source[j + 1], edge[e + 1], edge[e + 2]), material)

    builder.face(
        (source_top[0], source_bottom[0], lower[0], upper[0]), material
    )
    builder.face(
        (source_top[-1], source_bottom[-1], lower[-1], upper[-1]), material
    )

    for j in range(len(upper) - 1):
        builder.face(
            (upper[j], upper[j + 1], lower[j + 1], lower[j]), material
        )


def append_bill(builder, pose):
    cfg = S["bill"]
    dy, dz = S[pose]["bill_offset"]
    profile = cfg["profile"]
    half = len(profile) - 1
    n = 2 * half
    y, z = cfg["front"]

    nose = builder.vertex(
        (0.0, y + dy, z + dz),
        (0.0, 0.0, 0.0),
        (0.0, 0.5, 0.0),
    )

    rings = []
    for y, width, low, high, swelling, orange in cfg["stations"]:
        ring = []
        along = (y - cfg["front"][0]) / (cfg["rear"][0] - cfg["front"][0])

        for j in range(n):
            jj = j if j <= half else n - j
            xn, zn, knob, mask = profile[jj]
            side = 1.0 if j <= half else -1.0
            x = width * xn * side
            z = low + zn * (high - low) + knob * swelling

            ring.append(builder.vertex(
                (x, y + dy, z + dz),
                (along, xn * side, zn),
                (orange * mask, zn, swelling / 22.2),
            ))

        if not rings:
            builder.fan(nose, ring, "Bill", 0.45)
        else:
            builder.bridge(rings[-1], ring, "Bill", 0.45)
        rings.append(ring)

    y, z = cfg["rear"]
    rear = builder.vertex(
        (0.0, y + dy, z + dz),
        (1.0, 0.0, 0.5),
        (0.0, 0.5, 0.0),
    )
    builder.fan(rear, rings[-1], "Bill", 0.45)


def cheek_x(builder, rings, y, z):
    result = None

    def test(a, b, c):
        nonlocal result
        ax, ay, az = builder.points[a]
        bx, by, bz = builder.points[b]
        cx, cy, cz = builder.points[c]
        den = (by - cy) * (az - cz) + (cz - bz) * (ay - cy)
        if abs(den) < 1.0e-10:
            return

        u = ((by - cy) * (z - cz) + (cz - bz) * (y - cy)) / den
        v = ((cy - ay) * (z - cz) + (az - cz) * (y - cy)) / den
        w = 1.0 - u - v
        if min(u, v, w) >= -1.0e-6:
            x = u * ax + v * bx + w * cx
            if x > 0.0 and (result is None or x > result):
                result = x

    n = len(rings[0])
    for a, b in zip(rings[:14], rings[1:15]):
        for j in range(n):
            k = (j + 1) % n
            test(a[j], a[k], b[k])
            test(a[j], b[k], b[j])

    if result is None:
        raise ValueError("Eye placement lies outside cheek")
    return result


def append_eyes(builder, rings, pose):
    cfg = S["eye"]
    yc, zc = S[pose]["eye"]
    r = cfg["radius"]
    centre_x = cheek_x(builder, rings, yc, zc)

    for side in (-1.0, 1.0):
        eye_rings = []
        for radius, lift in cfg["rings"]:
            ring = []
            for j in range(cfg["segments"]):
                a = TAU * j / cfg["segments"]
                u = radius * math.cos(a)
                v = radius * math.sin(a)
                y = yc + r * u
                z = zc + r * v * 0.95 - 0.11 * u
                x = cheek_x(builder, rings, y, z)
                ring.append(builder.vertex(
                    (side * (x + lift), y, z),
                    (u, v, radius),
                ))
            eye_rings.append(ring)

        builder.bridge(eye_rings[0], eye_rings[1], "Eye", 1.0)
        apex = builder.vertex(
            (side * (centre_x + cfg["apex"]), yc, zc),
            (0.0, 0.0, 0.0),
        )
        back = builder.vertex(
            (side * (centre_x - cfg["back"]), yc, zc),
            (0.0, 0.0, 1.1),
        )
        builder.fan(apex, eye_rings[-1], "Eye", 1.0)
        builder.fan(back, eye_rings[0], "Eye", 1.0)


def append_feet(builder):
    cfg = S["foot"]
    n = 8

    for side in (-1.0, 1.0):
        x, y, z = cfg["start"]
        pole = builder.vertex((side * x, y, z))
        rings = []

        for ri, (cx, cy, cz, width, depth) in enumerate(cfg["rings"]):
            ring = []
            for j in range(n):
                a = TAU * (j + 0.5) / n
                ss, cc = math.sin(a), math.cos(a)
                ring.append(builder.vertex(
                    (side * (cx + ss * width), cy, cz + cc * depth),
                    (ri / 4.0, ss, cc),
                ))
            if not rings:
                builder.fan(pole, ring, "Foot")
            else:
                builder.bridge(rings[-1], ring, "Foot")
            rings.append(ring)

        upper = []
        lower = []
        for j, extension in enumerate(cfg["toe_lengths"]):
            s = (j - 3.0) / 3.0
            x = cfg["end_x"] + s * cfg["end_width"]
            y = cfg["end_y"] + extension
            z = cfg["end_z"] + extension * 0.23 - 0.4 * s * s
            h = cfg["tip_thickness"]
            upper.append(builder.vertex(
                (side * x, y, z + h), (1.0, s, 1.0)
            ))
            lower.append(builder.vertex(
                (side * x, y, z - h), (1.0, s, -1.0)
            ))

        source_top = [rings[-1][j % n] for j in range(-2, 2)]
        source_bottom = [
            rings[-1][(3 - j) % n] for j in range(-2, 2)
        ]

        for j in range(3):
            e = j * 2
            for source, edge in ((source_top, upper), (source_bottom, lower)):
                builder.face((source[j], edge[e], edge[e + 1]), "Foot")
                builder.face((source[j], edge[e + 1], source[j + 1]), "Foot")
                builder.face((source[j + 1], edge[e + 1], edge[e + 2]), "Foot")

        builder.face(
            (source_top[0], source_bottom[0], lower[0], upper[0]), "Foot"
        )
        builder.face(
            (source_top[-1], source_bottom[-1], lower[-1], upper[-1]), "Foot"
        )
        for j in range(6):
            builder.face(
                (upper[j], upper[j + 1], lower[j + 1], lower[j]), "Foot"
            )


def body():
    builder = Builder(S["name"])
    rings = body_surface(builder, "flight")
    append_bill(builder, "flight")
    append_eyes(builder, rings, "flight")
    append_feet(builder)
    return builder.finish()


def wing(side):
    cfg = S["wing"]
    sx, sy, sz = S["shoulder"]
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    builder = Builder(name, (side * sx, sy, sz))
    stations = list(cfg["roots"])
    secondary = cfg["secondary"]
    rng = random.Random(S["seed"] + 304)

    for i in range(1, 2 * secondary["count"] + 1):
        u = i / (2.0 * secondary["count"])
        lx = lerp(secondary["leading_start"], secondary["leading_end"], u)
        tx = lerp(secondary["trailing_start"], secondary["trailing_end"], u)
        ty = interpolate(secondary["rear"], tx)[0]

        if i % 2:
            ty += rng.uniform(*secondary["scallop"])
        else:
            ty += rng.uniform(-0.25, 0.25)

        stations.append((lx, tx, ty, 1.0, i * 0.5))

    stations.extend(cfg["primaries"])

    x, y, z = cfg["root_pole"]
    root = builder.vertex(
        (side * x, y, z),
        (-2.7, 0.5, 0.5),
    )

    rings = []
    for lx, tx, ty, reach, fan in stations:
        ly = interpolate(cfg["leading"], lx)[0]
        thickness, camber, leading_z, trailing_z = interpolate(
            cfg["airfoil"], lx
        )
        ring = []

        for t, section_height, underside in cfg["section"]:
            end_weight = smooth(0.72, 1.0, t)
            q = t - (1.0 - reach) * end_weight
            x = lerp(lx, tx, q)
            y = lerp(ly, ty, q)

            z = lerp(leading_z, trailing_z, q)
            z += camber * math.sin(PI * q) ** 1.22
            z += section_height * thickness

            distal = smooth(0.51, 0.97, q)
            z += distal * (
                0.49 * math.sin(fan * TAU + 0.39)
                + 0.20 * math.sin(fan * 3.71)
            ) * smooth(48.0, 96.0, lx)

            # Remiges diverge from the wrist toward their actual tips.
            tract = fan + 0.10 * (1.0 - q) * math.sin(0.59 * fan)
            tract -= 0.30 * (1.0 - q) * smooth(5.8, 12.0, fan)

            ring.append(builder.vertex(
                (side * x, y, z),
                (tract, q, underside),
                (lx / 360.0, reach, 0.0),
            ))

        if not rings:
            builder.fan(root, ring, "Wing")
        else:
            builder.bridge(rings[-1], ring, "Wing")
        rings.append(ring)

    x, y, z = cfg["tip_pole"]
    tip = builder.vertex(
        (side * x, y, z),
        (14.76, 0.92, 0.5),
        (1.0, 1.0, 0.0),
    )
    builder.fan(tip, rings[-1], "Wing")
    return builder.finish()


def sitting():
    builder = Builder("Move_Sitting")
    rings = body_surface(builder, "sitting")
    append_bill(builder, "sitting")
    append_eyes(builder, rings, "sitting")
    obj = builder.finish(S["sitting_origin"])
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------
# Procedural materials. All patterns use the feather coordinates stored
# on the mesh and feed a single Principled surface.
# ---------------------------------------------------------------------

class Shader:
    def __init__(self, name):
        self.material = bpy.data.materials.new(S["name"] + "_" + name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.tree.nodes.clear()
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.counter = 0
        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.links.new(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])

    def node(self, kind):
        node = self.nodes.new(kind)
        i = self.counter
        self.counter += 1
        node.location = (
            -3600.0 + (i % 16) * 235.0,
            -260.0 * (i // 16),
        )
        return node

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def attr(self, name):
        node = self.node("ShaderNodeAttribute")
        node.attribute_name = name
        split = self.node("ShaderNodeSeparateXYZ")
        self.links.new(node.outputs["Vector"], split.inputs[0])
        return tuple(split.outputs[i] for i in range(3))

    def vector(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ")
        self.put(node.inputs[0], x)
        self.put(node.inputs[1], y)
        self.put(node.inputs[2], z)
        return node.outputs[0]

    def calc(self, operation, a, b=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return node.outputs[0]

    def add(self, a, b):
        return self.calc("ADD", a, b)

    def sub(self, a, b):
        return self.calc("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.calc("MULTIPLY", a, b)

    def absolute(self, a):
        return self.calc("ABSOLUTE", a)

    def floor(self, a):
        return self.calc("FLOOR", a)

    def fract(self, a):
        return self.calc("FRACT", a)

    def square(self, a):
        return self.mul(a, a)

    def invert(self, a):
        return self.sub(1.0, a)

    def saturate(self, a):
        return self.calc("MINIMUM", 1.0, self.calc("MAXIMUM", 0.0, a))

    def blend(self, a, b, t):
        return self.add(a, self.mul(self.sub(b, a), t))

    def smooth(self, a, b, x):
        node = self.node("ShaderNodeMapRange")
        node.data_type = "FLOAT"
        node.interpolation_type = "SMOOTHSTEP"
        node.clamp = True
        self.put(node.inputs["Value"], x)
        self.put(node.inputs["From Min"], a)
        self.put(node.inputs["From Max"], b)
        self.put(node.inputs["To Min"], 0.0)
        self.put(node.inputs["To Max"], 1.0)
        return node.outputs["Result"]

    def mix(self, a, b, t):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = "MIX"
        node.use_clamp = False
        self.put(node.inputs[0], t)
        self.put(node.inputs[1], a)
        self.put(node.inputs[2], b)
        return node.outputs[0]

    def tint(self, base, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = "MULTIPLY"
        node.use_clamp = False
        node.inputs[0].default_value = 1.0
        self.put(node.inputs[1], base)
        self.put(node.inputs[2], factor)
        return node.outputs[0]

    def noise(self, x, y, z, scale=1.0, detail=2.0):
        node = self.node("ShaderNodeTexNoise")
        node.noise_dimensions = "3D"
        self.put(node.inputs["Vector"], self.vector(x, y, z))
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = 0.52
        return node.outputs["Fac"]

    def bump(self, height, distance, strength, normal=None):
        node = self.node("ShaderNodeBump")
        node.inputs["Distance"].default_value = distance
        node.inputs["Strength"].default_value = strength
        self.put(node.inputs["Height"], height)
        if normal is not None:
            self.put(node.inputs["Normal"], normal)
        return node.outputs["Normal"]

    def finish(self, base, roughness, normal=None):
        self.put(self.bsdf.inputs["Base Color"], base)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)

        depth = {}

        def visit(node, level):
            key = node.as_pointer()
            if depth.get(key, -1) >= level:
                return
            depth[key] = level
            for socket in node.inputs:
                for link in socket.links:
                    visit(link.from_node, level + 1)

        visit(self.output, 0)
        rows = {}
        for node in self.nodes:
            d = depth.get(node.as_pointer(), 0)
            row = rows.get(d, 0)
            rows[d] = row + 1
            node.location = (1500.0 - d * 235.0, 300.0 - row * 255.0)

        self.bsdf.width = 250.0
        self.material.diffuse_color = colour("flank")
        return self.material


def feather_rows(g, along, across, seed):
    # Irregular, overlapping vanes with rounded distal ends. The next
    # row becomes visible progressively beneath the previous row's tips.
    warp = g.noise(
        g.mul(along, 0.37), g.mul(across, 0.29),
        seed, detail=2.1
    )
    lateral = g.noise(
        g.mul(along, 0.29), g.mul(across, 0.40),
        seed + 19.0, detail=1.8
    )

    a = g.add(along, g.mul(g.sub(warp, 0.5), 0.62))
    v = g.add(across, g.mul(g.sub(lateral, 0.5), 0.73))
    row = g.floor(a)
    phase = g.fract(a)

    def layer(index):
        row_jitter = g.noise(
            g.mul(index, 2.71), seed + 2.0, 3.7, detail=0.0
        )
        stagger = g.add(
            g.mul(index, 0.478),
            g.mul(g.sub(row_jitter, 0.5), 0.85)
        )
        local = g.add(v, stagger)
        cell = g.floor(local)
        u = g.mul(g.sub(g.fract(local), 0.5), 2.0)
        tone = g.noise(
            g.mul(index, 2.37), g.mul(cell, 2.91),
            seed + 11.0, detail=0.0
        )
        length = g.noise(
            g.mul(index, 3.13), g.mul(cell, 2.19),
            seed + 28.0, detail=0.0
        )
        asymmetry = g.noise(
            g.mul(index, 1.97), g.mul(cell, 2.63),
            seed + 4.4, detail=0.0
        )

        curve = g.sub(1.0, g.square(u))
        curve = g.mul(
            curve,
            g.add(1.0, g.mul(g.mul(u, g.sub(asymmetry, 0.5)), 0.43))
        )
        tip = g.add(
            g.add(0.245, g.mul(curve, 0.395)),
            g.mul(g.sub(length, 0.5), 0.29)
        )
        variation = g.add(
            g.mul(g.sub(tone, 0.5), 0.59),
            g.mul(curve, 0.055)
        )
        return tip, variation, curve

    tip, current, roundness = layer(row)
    next_tip, following, next_roundness = layer(g.add(row, 1.0))
    signed = g.sub(phase, tip)
    expose = g.smooth(-0.085, 0.105, signed)
    tone = g.blend(current, following, expose)
    fullness = g.blend(roundness, next_roundness, expose)

    # Broad soft edges survive the common 1024-pixel atlas.
    edge = g.invert(g.smooth(
        0.020, 0.190, g.absolute(g.add(signed, 0.085))
    ))
    shadow = g.invert(g.smooth(
        0.025, 0.215, g.absolute(g.sub(signed, 0.110))
    ))

    edge_variation = g.add(
        0.78,
        g.mul(g.sub(g.noise(
            g.mul(along, 0.69), g.mul(across, 0.65),
            seed + 33.0, detail=1.0
        ), 0.5), 0.73)
    )
    edge = g.mul(edge, edge_variation)
    shadow = g.mul(shadow, g.add(0.69, g.mul(fullness, 0.31)))

    height = g.add(
        g.mul(fullness, 0.22),
        g.sub(g.mul(edge, 0.53), g.mul(shadow, 0.36))
    )
    height = g.add(height, g.mul(tone, 0.47))
    return tone, edge, shadow, height, row, expose


def paint_feathers(g, base, edge_colour, tone, edge, shadow, strength):
    tone_gain = g.add(1.0, g.mul(tone, strength))
    painted = g.tint(base, tone_gain)
    painted = g.mix(
        painted, edge_colour,
        g.saturate(g.mul(g.mul(edge, strength), 0.36))
    )
    shadow_gain = g.sub(1.0, g.mul(g.mul(shadow, strength), 0.31))
    return g.tint(painted, shadow_gain)


def remiges(g, fan, chord, underside, folded=False):
    cfg = S["plumage"]

    wobble = g.noise(
        g.mul(fan, 0.49), g.mul(chord, 3.9),
        37.4 if folded else 33.2, detail=1.8
    )
    v = g.add(fan, g.mul(g.sub(wobble, 0.5), 0.14))
    v = g.add(v, g.mul(g.square(g.sub(chord, 0.54)), 0.17))

    local = g.sub(g.fract(g.add(v, 0.5)), 0.5)
    cell = g.floor(g.add(v, 0.5))
    variation = g.noise(
        g.mul(cell, 2.653), 12.7, 4.3, detail=0.0
    )
    tone = g.mul(g.sub(variation, 0.5), 0.44)

    shaft_distance = g.absolute(g.add(local, 0.062))
    shaft = g.invert(g.smooth(0.030 if folded else 0.020, 0.200 if folded else 0.102, shaft_distance))
    shaft = g.mul(shaft, g.invert(g.smooth(0.88, 1.015, chord)))

    edge = g.mul(
        g.smooth(0.255, 0.398, g.absolute(local)),
        g.invert(g.smooth(0.415, 0.50, g.absolute(local)))
    )
    shadow = g.mul(
        g.smooth(0.245, 0.418, local),
        g.invert(g.smooth(0.444, 0.518, local))
    )

    # Directional barb grain bends away from the central shaft.
    grain = g.noise(
        g.mul(v, 2.6 if folded else 7.3),
        g.add(g.mul(chord, 6.4), g.mul(g.absolute(local), 2.3)),
        61.2, detail=2.1
    )
    grain_delta = g.sub(grain, 0.5)

    primary = colour("primary")
    edge_colour = colour("primary_edge")
    shaft_colour = colour("primary_shaft")

    if not folded:
        start, finish = S["wing"]["silver_start"]
        silver = g.mul(
            g.smooth(start, finish, fan),
            g.smooth(0.41, 0.78, underside)
        )
        primary = g.mix(primary, colour("silver"), silver)
        edge_colour = g.mix(edge_colour, colour("silver_edge"), silver)
        shaft_colour = g.mix(shaft_colour, colour("silver_shaft"), silver)

    flight = g.tint(primary, g.add(1.0, tone))
    flight = g.mix(flight, edge_colour, g.mul(edge, 0.38))
    flight = g.mix(flight, shaft_colour, g.mul(shaft, 0.24 if folded else 0.36))
    flight = g.tint(flight, g.sub(1.0, g.mul(shadow, 0.34)))
    flight = g.tint(flight, g.add(1.0, g.mul(grain_delta, 0.24)))

    flight_height = g.add(
        g.sub(g.mul(shaft, 0.50), g.mul(shadow, 0.46)),
        g.add(g.mul(edge, 0.31), g.mul(grain_delta, 0.23))
    )

    end = cfg["folded_covert_end"] if folded else cfg["covert_end"]
    row_count = cfg["covert_rows"]
    row_coord = g.mul(chord, (row_count - 0.45) / end)
    covert_fan = g.add(
        g.mul(fan, 1.13 if folded else 1.24),
        g.mul(chord, 0.42)
    )

    tone_c, edge_c, shadow_c, height_c, row, expose = feather_rows(
        g, row_coord, covert_fan, 78.2 if folded else 47.4
    )

    cover = g.mix(colour("covert"), colour("under_covert"), underside)
    cover = paint_feathers(
        g, cover, colour("covert_edge"),
        tone_c, edge_c, shadow_c, 1.04
    )
    cover = g.tint(cover, g.add(1.0, g.mul(grain_delta, 0.14)))

    # The final row of coverts defines the irregular border over the
    # flight feathers, including the silver-grey underside.
    visible = g.saturate(g.sub(g.add(row, expose), row_count - 1.0))
    visible = g.mul(visible, g.smooth(0.25, 0.43, chord))

    base = g.mix(cover, flight, visible)
    height = g.blend(height_c, flight_height, visible)
    return base, height, grain, visible


def feather_material(seated=False):
    g = Shader("SittingPlumage" if seated else "Plumage")
    along, sine, cosine = g.attr("flow")
    head, tail_lane, tail = g.attr("field")
    cfg = S["plumage"]

    # The interpolated circular coordinates avoid a projected seam.
    angle = g.calc("ARCTAN2", sine, cosine)
    around = g.mul(angle, cfg["circumference"] / TAU)
    around = g.add(
        around,
        g.mul(
            g.calc("SINE", g.add(g.mul(along, 0.47), g.mul(angle, 2.0))),
            0.19
        )
    )

    tone, edge, shadow, height, row, expose = feather_rows(
        g, along, around, 6.4
    )

    dorsal = g.smooth(-0.19, 0.78, cosine)
    belly = g.invert(g.smooth(-0.90, -0.12, cosine))
    base = g.mix(colour("flank"), colour("back"), dorsal)
    base = g.mix(base, colour("belly"), belly)
    edge_colour = g.mix(colour("body_edge"), colour("back_edge"), dorsal)

    sheen = g.noise(
        g.mul(along, 0.23), g.mul(around, 0.17),
        18.1, detail=2.1
    )
    head_colour = g.mix(
        colour("head"), colour("head_sheen"),
        g.mul(g.smooth(0.18, 0.79, sheen), 0.49)
    )
    base = g.mix(base, head_colour, head)

    fine = g.noise(
        g.mul(along, 1.53),
        g.add(g.mul(around, 5.55), g.mul(along, 0.39)),
        17.7, detail=2.4
    )
    coarse = g.noise(
        g.mul(along, 0.43), g.mul(around, 0.39),
        25.0, detail=2.0
    )

    strength = g.blend(1.08, 0.155, head)
    strength = g.mul(strength, g.blend(1.0, 0.15, tail))

    # Fade the angular seam underneath the keel.
    seam = g.smooth(-1.0, -0.855, cosine)
    strength = g.mul(strength, g.blend(0.22, 1.0, seam))

    base = paint_feathers(
        g, base, edge_colour, tone, edge, shadow, strength
    )
    fine_delta = g.sub(fine, 0.5)
    natural_variation = g.add(
        g.mul(fine_delta, 0.235),
        g.mul(g.sub(coarse, 0.5), 0.168)
    )
    base = g.tint(base, g.add(1.0, natural_variation))
    height = g.mul(height, strength)

    # Rectrices run toward the corresponding cuts in the tail outline.
    lane = g.sub(g.fract(g.add(tail_lane, 0.5)), 0.5)
    vane_edge = g.smooth(0.27, 0.485, g.absolute(lane))
    shaft = g.invert(g.smooth(0.025, 0.13, g.absolute(lane)))
    vane_tone = g.noise(
        g.mul(g.floor(g.add(tail_lane, 0.5)), 2.8),
        12.1, 7.1, detail=0.0
    )

    rectrix = g.tint(
        colour("tail"),
        g.add(1.0, g.mul(g.sub(vane_tone, 0.5), 0.35))
    )
    rectrix = g.mix(
        rectrix, colour("primary_shaft"), g.mul(shaft, 0.27)
    )
    rectrix = g.tint(
        rectrix,
        g.add(
            g.sub(1.0, g.mul(vane_edge, 0.22)),
            g.mul(fine_delta, 0.23)
        )
    )
    base = g.mix(base, rectrix, tail)
    height = g.add(
        height,
        g.mul(tail, g.sub(g.mul(shaft, 0.39), g.mul(vane_edge, 0.27)))
    )

    if seated:
        fan, chord, coverage = g.attr("fold")
        relative, active, crease = g.attr("tract")
        folded, folded_height, folded_grain, visible = remiges(
            g, fan, chord, 0.0, True
        )
        boundary_noise = g.noise(
            g.mul(fan, 1.36), g.mul(chord, 13.7),
            17.4, detail=1.6
        )
        folded_mask = g.smooth(
            0.105, 0.83,
            g.add(coverage, g.mul(g.sub(boundary_noise, 0.5), 0.28))
        )

        # A narrow, softly shadowed lower edge reads as overlapping
        # folded plumage while remaining part of the same body skin.
        lip = g.mul(
            active,
            g.invert(g.smooth(
                0.018, 0.125,
                g.absolute(g.sub(relative, 0.89))
            ))
        )
        folded = g.mix(
            folded, colour("covert_edge"), g.mul(lip, 0.27)
        )
        base = g.mix(base, folded, folded_mask)
        base = g.tint(base, g.sub(1.0, g.mul(crease, 0.30)))
        height = g.blend(height, folded_height, folded_mask)
        height = g.add(height, g.mul(lip, 0.28))
        height = g.sub(height, g.mul(crease, 0.32))
        fine = g.blend(fine, folded_grain, folded_mask)

    roughness = g.blend(S["roughness"]["body"], S["roughness"]["head"], head)
    roughness = g.add(roughness, g.mul(g.sub(coarse, 0.5), 0.095))
    roughness = g.add(roughness, g.mul(g.sub(fine, 0.5), 0.065))
    roughness = g.sub(roughness, g.mul(g.mul(edge, strength), 0.034))

    fine_normal = g.bump(fine, cfg["strand_bump"], 0.31)
    normal = g.bump(height, cfg["body_bump"], 0.54, fine_normal)
    return g.finish(base, roughness, normal)


def wing_material():
    g = Shader("Wing")
    fan, chord, underside = g.attr("flow")
    base, height, grain, visible = remiges(
        g, fan, chord, underside, False
    )
    roughness = g.blend(
        S["roughness"]["wing"],
        S["roughness"]["flight_feathers"],
        visible
    )
    roughness = g.add(roughness, g.mul(g.sub(grain, 0.5), 0.10))

    fine = g.bump(grain, S["plumage"]["strand_bump"], 0.30)
    normal = g.bump(height, S["plumage"]["wing_bump"], 0.52, fine)
    return g.finish(base, roughness, normal)


def bill_material():
    g = Shader("Bill")
    along, across, vertical = g.attr("flow")
    crown, profile, swelling = g.attr("field")

    texture = g.noise(
        g.mul(along, 6.8), g.mul(across, 3.2),
        g.mul(vertical, 3.1), detail=2.3
    )
    grain = g.noise(
        g.mul(along, 14.0), g.mul(across, 8.0),
        g.mul(vertical, 5.4), detail=2.0
    )

    irregular = g.mul(g.sub(texture, 0.5), 0.105)
    mask = g.smooth(0.20, 0.71, g.add(crown, irregular))

    black = g.mix(
        colour("bill"), colour("bill_upper"),
        g.mul(g.smooth(0.18, 0.92, profile), 0.54)
    )
    black = g.mix(
        black, colour("bill_tip"),
        g.mul(g.invert(g.smooth(0.02, 0.15, along)), 0.48)
    )

    # Pigment alone indicates the meeting of the bill halves.
    mouth = g.invert(g.smooth(
        0.014, 0.105,
        g.absolute(g.sub(profile, 0.295))
    ))
    mouth = g.mul(mouth, g.smooth(0.69, 0.96, g.absolute(across)))
    mouth = g.mul(mouth, g.invert(g.smooth(0.63, 0.95, along)))
    black = g.tint(black, g.sub(1.0, g.mul(mouth, 0.29)))

    yellow = g.mix(
        colour("knob_root"), colour("knob"),
        g.smooth(0.13, 0.73, crown)
    )
    top = g.mul(
        g.smooth(0.48, 1.0, swelling),
        g.smooth(0.60, 1.0, profile)
    )
    yellow = g.mix(yellow, colour("knob_light"), g.mul(top, 0.40))
    yellow = g.tint(yellow, g.add(1.0, g.mul(g.sub(texture, 0.5), 0.095)))

    base = g.mix(black, yellow, mask)
    base = g.tint(base, g.add(1.0, g.mul(g.sub(grain, 0.5), 0.06)))
    roughness = g.blend(S["roughness"]["bill"], S["roughness"]["knob"], mask)
    roughness = g.add(roughness, g.mul(g.sub(texture, 0.5), 0.085))
    normal = g.bump(grain, 0.000041, 0.16)
    return g.finish(base, roughness, normal)


def eye_material():
    g = Shader("Eye")
    x, y, radius = g.attr("flow")
    radial = g.calc("SQRT", g.add(g.square(x), g.square(y)))
    iris = g.smooth(0.37, 0.55, radial)
    rim = g.smooth(0.77, 1.01, radial)
    base = g.mix(colour("pupil"), colour("iris"), iris)
    base = g.mix(base, colour("eye_edge"), rim)
    roughness = g.add(S["roughness"]["eye"], g.mul(rim, 0.115))
    return g.finish(base, roughness)


def foot_material():
    g = Shader("Foot")
    along, across, upper = g.attr("flow")
    grain = g.noise(
        g.mul(along, 6.1), g.mul(across, 3.6),
        g.mul(upper, 1.7), detail=2.0
    )
    base = g.tint(
        colour("foot"), g.add(1.0, g.mul(g.sub(grain, 0.5), 0.26))
    )
    normal = g.bump(grain, 0.000095, 0.24)
    return g.finish(base, S["roughness"]["foot"], normal)


def build():
    MATERIALS["Plumage"] = feather_material(False)
    MATERIALS["SittingPlumage"] = feather_material(True)
    MATERIALS["Wing"] = wing_material()
    MATERIALS["Bill"] = bill_material()
    MATERIALS["Eye"] = eye_material()
    MATERIALS["Foot"] = foot_material()

    flying = body()
    left = wing(1)
    right = wing(-1)
    resting = sitting()

    for child in (left, right, resting):
        child.parent = flying
        child.matrix_parent_inverse = mathutils.Matrix.Identity(4)

    objects = (flying, left, right, resting)
    triangle_count = 0

    for obj in objects:
        mesh = obj.data
        mesh.update()
        mesh.calc_loop_triangles()
        triangle_count += len(mesh.loop_triangles)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        if any(not e.is_manifold for e in bm.edges):
            bm.free()
            raise RuntimeError("Open surface in " + obj.name)
        if any(f.calc_area() < 1.0e-13 for f in bm.faces):
            bm.free()
            raise RuntimeError("Degenerate face in " + obj.name)
        bm.free()

        detail = mesh.attributes.get("detail")
        if (
            detail is None
            or detail.domain != "FACE"
            or detail.data_type != "FLOAT"
        ):
            raise RuntimeError("Missing face detail on " + obj.name)

    if triangle_count > 6000:
        raise RuntimeError("Triangle limit exceeded: %d" % triangle_count)

    return objects


BLACK_SCOTER = build()


# Folded wings: a closed shell on each side of the sitting bird that hugs its back, so that the wing has a real edge and tip.
# Colour and feathers carry on from the body below it, as every attribute is taken from the skin there.
def folded_wing_shells(stations, lift, upper=0.0):
    from mathutils.bvhtree import BVHTree
    V = mathutils.Vector
    mesh = bpy.data.objects["Move_Sitting"].data
    mesh.update()
    mesh.calc_loop_triangles()
    points = [v.co.copy() for v in mesh.vertices]
    corners = [tuple(t.vertices) for t in mesh.loop_triangles]
    owner = [t.polygon_index for t in mesh.loop_triangles]
    slots = [p.material_index for p in mesh.polygons]
    body = max(set(slots), key=slots.count)                      # the plumage has the most faces
    chosen = [i for i, p in enumerate(owner) if slots[p] == body]
    corners = [corners[i] for i in chosen]
    skin_tree = BVHTree.FromPolygons(points, corners)
    layers = {a.name: [tuple(d.vector) for d in a.data] for a in mesh.attributes
              if a.data_type == "FLOAT_VECTOR" and a.domain == "POINT" and a.name != "position"}

    def skin(y, degrees, side):
        top = skin_tree.ray_cast(V((0, y, 2)), V((0, 0, -1)))[0]
        bottom = skin_tree.ray_cast(V((0, y, -2)), V((0, 0, 1)))[0]
        middle = V((0, y, (top.z + bottom.z) / 2))
        a = math.radians(degrees)
        out = V((side * math.sin(a), 0, math.cos(a)))
        hit, normal, index, _ = skin_tree.ray_cast(middle + out, -out)
        tri = corners[index]
        p, q, r = (points[i] for i in tri)
        area = (q - p).cross(r - p)
        w = [max(0.0, (b - hit).cross(c - hit).dot(area)) for b, c in ((q, r), (r, p), (p, q))]
        w = [k / sum(w) for k in w]
        if normal.dot(out) < 0:
            normal = -normal
        return hit, normal, {n: tuple(sum(w[k] * table[tri[k]][c] for k in range(3)) for c in range(3)) for n, table in layers.items()}

    new, extra, faces = [], [], []
    for side in (1, -1):
        rings = []
        for y, high, low, height in stations:
            ring = []
            for along, rise in ((0, -.35), (.05, .62), (.24, 1), (.5, 1.06), (.76, 1), (.95, .72), (1, -.1), (.62, -.55), (.28, -.55)):
                p, _, data = skin(y, high + (low - high) * along, side)
                n = sum((skin(y + dy, high + (low - high) * along + da, side)[1] for dy, da in ((0, 0), (0, 6), (0, -6), (.006, 0), (-.006, 0))), V())
                ring.append(len(points) + len(new))
                new.append(p + n.normalized() * height * rise * lift)
                extra.append(data)
            if rings:
                a = rings[-1]
                for i in range(9):
                    j = (i + 1) % 9
                    faces += [(a[i], a[j], ring[j]), (a[i], ring[j], ring[i])]
            rings.append(ring)
        for ring in (rings[0], rings[-1]):
            faces += [(ring[0], ring[i], ring[i + 1]) for i in range(1, 8)]

    first_v, first_l, first_p = len(mesh.vertices), len(mesh.loops), len(mesh.polygons)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    vector = {n: bm.verts.layers.float_vector[n] for n in layers}
    detail = bm.faces.layers.float["detail"]
    made = []
    for co, data in zip(new, extra):
        v = bm.verts.new(co)
        for n, value in data.items():
            v[vector[n]] = value
        made.append(v)
    shell = []
    for tri in faces:
        f = bm.faces.new([made[i - first_v] for i in tri])
        f.material_index, f.smooth, f[detail] = body, True, .2
        shell.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=shell[:len(shell) // 2])
    bmesh.ops.recalc_face_normals(bm, faces=shell[len(shell) // 2:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


folded_wing_shells([(-0.106, 50, 66, 0.25), (-0.0952, 34, 82, 0.6), (-0.0782, 25, 92, 0.85), (-0.0535, 20, 98, 1), (-0.0226, 18, 100, 1.05), (0.0114, 17, 99, 1.05), (0.0454, 16, 96, 1), (0.0794, 15, 91, 0.95), (0.1134, 14, 83, 0.88), (0.1443, 13, 72, 0.8), (0.1721, 12, 58, 0.7), (0.1906, 11, 42, 0.6), (0.203, 10, 26, 0.5)], .0055)
