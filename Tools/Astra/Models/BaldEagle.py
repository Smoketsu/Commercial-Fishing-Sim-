import bpy
import bmesh
import mathutils
import math
import random


SPECIES = {
    "name": "BaldEagle",
    "seed": 73149,
    "length": 0.850,
    "span": 2.050,
    "shoulder": (0.080, -0.110, 0.045),
    "triangle_limit": 5000,

    "colors": {
        "brown_dark": (42, 31, 24),
        "brown": (58, 42, 31),
        "brown_light": (84, 64, 47),
        "brown_edge": (96, 75, 56),
        "brown_shadow": (34, 25, 20),
        "flight_dark": (32, 26, 23),
        "flight": (49, 38, 31),
        "flight_light": (71, 57, 46),
        "flight_under": (83, 74, 64),
        "shaft": (101, 84, 67),
        "white": (228, 226, 218),
        "white_mid": (216, 214, 206),
        "white_shadow": (181, 182, 177),
        "white_deep": (151, 155, 153),
        "face_shadow": (130, 126, 112),
        "bill": (226, 160, 32),
        "bill_light": (244, 197, 90),
        "bill_dark": (166, 101, 17),
        "gape": (229, 167, 43),
        "mouth": (69, 42, 20),
        "nostril": (74, 48, 23),
        "iris": (218, 190, 103),
        "iris_light": (238, 218, 153),
        "iris_dark": (139, 112, 55),
        "eye_rim": (45, 34, 22),
        "pupil": (7, 7, 6),
        "foot": (215, 150, 35),
        "foot_light": (236, 182, 69),
        "foot_dark": (156, 96, 23),
        "talon": (21, 19, 17),
        "talon_light": (57, 51, 43),
    },

    "feathers": {
        "body_columns": 31.0,
        "head_columns": 38.0,
        "back_length": 0.030,
        "breast_length": 0.022,
        "exposure": 0.635,
        "head_length": 0.019,
        "neck_border": -0.218,
        "bib_extension": 0.031,
        "tail_border": 0.145,
        "border_softness": 0.006,
        "covert_width": 0.0265,
        "covert_rows": 7.10,
        "covert_end": 3.0,
        "body_bump": 0.00055,
        "white_bump": 0.00021,
        "wing_bump": 0.00032,
        "flight_bump": 0.00020,
        "tail_bump": 0.00023,
        "roughness": 0.795,
    },

    # Y, half-width, dorsal height, ventral height, brow influence.
    "head": [
        (-0.3710, 0.0140, 0.0360, -0.0040, 0.00),
        (-0.3600, 0.0265, 0.0490, -0.0115, 0.12),
        (-0.3500, 0.0350, 0.0600, -0.0160, 0.46),
        (-0.3400, 0.0415, 0.0670, -0.0210, 0.89),
        (-0.3330, 0.0450, 0.0695, -0.0240, 1.00),
        (-0.3260, 0.0470, 0.0710, -0.0260, 1.00),
        (-0.3180, 0.0480, 0.0718, -0.0280, 0.96),
        (-0.3070, 0.0485, 0.0720, -0.0300, 0.67),
        (-0.2940, 0.0487, 0.0718, -0.0315, 0.34),
        (-0.2800, 0.0492, 0.0714, -0.0330, 0.10),
        (-0.2660, 0.0505, 0.0718, -0.0350, 0.00),
        (-0.2520, 0.0530, 0.0730, -0.0375, 0.00),
        (-0.2380, 0.0575, 0.0750, -0.0405, 0.00),
    ],

    "head_front": (0.0, -0.3740, 0.0150),

    "head_profile": [
        (0.000,  1.000),
        (0.495,  0.961),
        (0.808,  0.795),
        (0.955,  0.550),
        (1.000,  0.352),
        (0.948,  0.196),
        (0.936,  0.018),
        (0.948, -0.328),
        (0.817, -0.675),
        (0.479, -0.912),
        (0.000, -1.000),
    ],

    "brow": {
        "center_y": -0.328,
        "slope": 0.245,
        "z_profile": {
            3: 0.0492,
            4: 0.0411,
            5: 0.0366,
            6: 0.0275,
            7: 0.0124,
        },
    },

    # Y, half-width, dorsal height, ventral height, shoulder fullness.
    "torso": [
        (-0.223, 0.0630, 0.0775, -0.0460, 0.00),
        (-0.206, 0.0710, 0.0810, -0.0540, 0.08),
        (-0.184, 0.0825, 0.0860, -0.0670, 0.30),
        (-0.160, 0.0940, 0.0910, -0.0780, 0.64),
        (-0.135, 0.1030, 0.0950, -0.0855, 0.94),
        (-0.110, 0.1070, 0.0970, -0.0880, 1.00),
        (-0.085, 0.1065, 0.0960, -0.0890, 0.93),
        (-0.055, 0.1030, 0.0920, -0.0880, 0.67),
        (-0.022, 0.0985, 0.0860, -0.0850, 0.35),
        ( 0.010, 0.0935, 0.0790, -0.0800, 0.15),
        ( 0.040, 0.0880, 0.0710, -0.0730, 0.00),
        ( 0.070, 0.0810, 0.0620, -0.0620, 0.00),
        ( 0.100, 0.0740, 0.0520, -0.0480, 0.00),
        ( 0.124, 0.0670, 0.0430, -0.0350, 0.00),
        ( 0.146, 0.0600, 0.0350, -0.0220, 0.00),
        ( 0.163, 0.0570, 0.0280, -0.0120, 0.00),
        ( 0.178, 0.0590, 0.0230, -0.0050, 0.00),
        ( 0.194, 0.0660, 0.0180,  0.0000, 0.00),
    ],

    "shoulder_fullness": 0.112,

    "tail": {
        "count": 12,
        "start": 0.165,
        "tip": 0.425,
        "half_width": 0.125,
        "rounding": 0.031,
        "notch": 0.0065,
        "tip_z": -0.0035,
        "tip_thickness": 0.0018,
        "arch": 0.0050,
        "rows": [
            (0.224, 0.0770, 0.0080, 0.0054, 12),
            (0.320, 0.1070, 0.0025, 0.0026, 12),
        ],
        "tip_samples": (0.0, 0.165, 0.5, 0.835),
        "tip_roundness": (0.0, 0.755, 1.0, 0.755),
        "tip_variation": (
            -0.0015, 0.0000, -0.0017, 0.0002,
            -0.0007, 0.0000, 0.0000, -0.0007,
            0.0002, -0.0017, 0.0000, -0.0015
        ),
    },

    # Upper Y/Z, lower Y/Z, half-width.
    "bill": [
        (-0.4250, -0.0115, -0.4200, -0.0130, 0.0026),
        (-0.4240, -0.0023, -0.4150, -0.0060, 0.0049),
        (-0.4210,  0.0085, -0.4110, -0.0005, 0.0071),
        (-0.4150,  0.0190, -0.4075,  0.0007, 0.0098),
        (-0.4070,  0.0270, -0.4030, -0.0020, 0.0130),
        (-0.3960,  0.0330, -0.3940, -0.0048, 0.0167),
        (-0.3820,  0.0370, -0.3810, -0.0070, 0.0194),
        (-0.3690,  0.0390, -0.3680, -0.0090, 0.0216),
        (-0.3560,  0.0380, -0.3550, -0.0100, 0.0228),
        (-0.3410,  0.0310, -0.3410, -0.0050, 0.0210),
    ],

    "bill_tip": (0.0, -0.4237, -0.0175),
    "bill_back": (0.0, -0.3350, 0.0130),
    "bill_sections": 10,
    "nostril": (-0.3765, 0.0234, 0.0056, 0.0025, 0.28),

    "mouth": {
        "z": 0.0067,
        "slope": 0.052,
        "start_y": -0.410,
        "end_y": -0.3190,
        "line_width": 0.00145,
        "gape_width": 0.0052,
        "cere_end": -0.347,
    },

    "eye": {
        "y": -0.328,
        "z": 0.0314,
        "radius": 0.00690,
        "pupil": 0.47,
        "rim": 0.875,
        "rings": [
            (1.070, -0.00048),
            (0.925,  0.00092),
            (0.510,  0.00193),
        ],
        "segments": 12,
        "dome": 0.00234,
        "back": -0.0050,
        "shadow_y": -0.3420,
        "shadow_z": 0.0290,
        "shadow_width": 0.0160,
        "shadow_height": 0.0110,
    },

    "feet": {
        "thigh": [
            (0.037, 0.031, -0.051, 0.0210, 0.0160),
            (0.039, 0.058, -0.057, 0.0260, 0.0210),
            (0.040, 0.085, -0.052, 0.0225, 0.0185),
            (0.040, 0.107, -0.042, 0.0145, 0.0135),
        ],
        "thigh_front": (0.035, 0.012, -0.046),
        "thigh_back": (0.040, 0.119, -0.036),
        "shank": [
            (0.0400, 0.094, -0.0460, 0.0120),
            (0.0405, 0.112, -0.0470, 0.0110),
            (0.0410, 0.129, -0.0430, 0.0118),
            (0.0410, 0.140, -0.0390, 0.0133),
        ],
        "shank_front": (0.040, 0.085, -0.044),
        "shank_back": (0.041, 0.148, -0.035),
        "toes": [
            (-0.0094, 0.0410, 0.0051),
            ( 0.0000, 0.0490, 0.0058),
            ( 0.0094, 0.0380, 0.0049),
        ],
        "toe_origin": (0.0410, 0.1330, -0.0410),
        "toe_path": [
            (0.00, 0.62, 0.0000, 0.89),
            (0.30, 0.95, 0.0005, 1.00),
            (0.60, 1.07, 0.0040, 0.87),
            (0.82, 0.99, 0.0080, 0.76),
            (0.98, 0.82, 0.0060, 0.57),
            (1.00, 0.58, 0.0000, 0.31),
        ],
        "toe_tip": (0.89, 0.36, -0.0055),
        "hallux": [
            (0.0380, 0.127, -0.0450, 0.0054),
            (0.0325, 0.133, -0.0485, 0.0057),
            (0.0290, 0.143, -0.0500, 0.0051),
            (0.0280, 0.151, -0.0490, 0.0041),
            (0.0300, 0.157, -0.0450, 0.0030),
            (0.0330, 0.159, -0.0400, 0.0017),
        ],
        "hallux_front": (0.040, 0.122, -0.042),
        "hallux_tip": (0.036, 0.155, -0.035),
    },

    # X, leading Y, trailing Y, Z, thickness, camber, trailing drop,
    # rearward span offset, number of feathers in the following interval.
    "wing_outline": [
        (0.031, -0.124, -0.096, 0.0420, 0.0090, 0.0005, 0.0005, 0.000, 0),
        (0.039, -0.149, -0.055, 0.0420, 0.0210, 0.0025, 0.0018, 0.000, 0),
        (0.054, -0.174,  0.034, 0.0430, 0.0330, 0.0080, 0.0050, 0.000, 0),
        (0.077, -0.188,  0.102, 0.0450, 0.0360, 0.0140, 0.0090, 0.000, 1),
        (0.105, -0.191,  0.111, 0.0450, 0.0340, 0.0160, 0.0100, 0.000, 2),
        (0.180, -0.189,  0.120, 0.0450, 0.0320, 0.0180, 0.0110, 0.002, 3),
        (0.290, -0.186,  0.125, 0.0450, 0.0300, 0.0185, 0.0120, 0.004, 3),
        (0.405, -0.190,  0.119, 0.0450, 0.0280, 0.0180, 0.0115, 0.007, 2),
        (0.505, -0.202,  0.101, 0.0450, 0.0250, 0.0160, 0.0100, 0.010, 1),
        (0.560, -0.208,  0.091, 0.0450, 0.0230, 0.0140, 0.0090, 0.014, 2),
        (0.631, -0.209,  0.090, 0.0450, 0.0200, 0.0120, 0.0080, 0.020, 2),
        (0.700, -0.205,  0.097, 0.0450, 0.0160, 0.0095, 0.0070, 0.026, 1),
        (0.750, -0.202,  0.105, 0.0450, 0.0120, 0.0070, 0.0060, 0.031, 1),
        (0.780, -0.200,  0.111, 0.0450, 0.0085, 0.0060, 0.0055, 0.037, 1),
        (0.805, -0.196,  0.113, 0.0450, 0.0034, 0.0050, 0.0050, 0.043, 0),
    ],

    "airfoil": [
        (0.000, 0.000),
        (0.032, 0.675),
        (0.135, 1.000),
        (0.320, 0.865),
        (0.540, 0.615),
        (0.750, 0.355),
        (0.900, 0.170),
    ],

    "wing_edge_thickness": 0.00195,
    "secondary_notch": 0.0058,
    "secondary_crown": 0.0008,
    "secondary_samples": (0.0, 0.17, 0.50, 0.83),
    "secondary_roundness": (0.0, 0.73, 1.0, 0.73),

    # Root X/Y, tip X/Y, width, rise, planform curvature, twist.
    "primaries": [
        (0.746, -0.1790, 0.970, -0.218, 0.0390, 0.0180, -0.0045, 0.0017),
        (0.754, -0.1480, 1.007, -0.168, 0.0400, 0.0260, -0.0040, 0.0021),
        (0.766, -0.1170, 1.025, -0.109, 0.0405, 0.0310, -0.0020, 0.0026),
        (0.760, -0.0860, 1.019, -0.046, 0.0400, 0.0250,  0.0010, 0.0023),
        (0.757, -0.0550, 0.995,  0.016, 0.0395, 0.0220,  0.0035, 0.0020),
        (0.750, -0.0240, 0.958,  0.078, 0.0390, 0.0150,  0.0065, 0.0017),
        (0.744,  0.0070, 0.913,  0.135, 0.0380, 0.0120,  0.0060, 0.0015),
    ],

    # Longitudinal station, full width fraction, thickness.
    "primary_profile": [
        (0.000, 0.895, 0.0060),
        (0.155, 1.045, 0.0057),
        (0.265, 1.010, 0.0049),
        (0.355, 0.802, 0.0040),
        (0.655, 0.862, 0.0030),
        (0.906, 0.682, 0.0023),
        (0.973, 0.394, 0.0020),
    ],

    "primary_arch": 0.0010,

    "primary_cross_section": [
        (-1.00,  0.00),
        (-0.53,  0.95),
        ( 0.47,  1.00),
        ( 1.00,  0.00),
        ( 0.47, -0.91),
        (-0.53, -0.87),
    ],

    "detail": {
        "eye": 1.0,
        "face": 0.5,
        "foot": 0.3,
        "general": 0.2,
        "face_end": -0.266,
    },
}


S = SPECIES
V = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI
MATERIALS = {}
random.seed(S["seed"])


def lerp(a, b, t):
    return a + (b - a) * t


def saturate(x):
    return min(1.0, max(0.0, x))


def smoothstep(a, b, x):
    t = saturate((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def rgb_linear(rgb):
    def component(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return tuple(component(v) for v in rgb) + (1.0,)


COL = {key: rgb_linear(value) for key, value in S["colors"].items()}


class MeshBuilder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = V(origin)
        self.vertices = []
        self.rest = []
        self.flow = []
        self.aux = []
        self.faces = []
        self.material_names = []
        self.details = []
        self.sharp = set()

    def point(self, co, flow=(0.0, 0.0, 0.0), aux=(0.0, 0.0, 0.0)):
        p = V(co)
        index = len(self.vertices)
        self.vertices.append(tuple(p - self.origin))
        self.rest.append(tuple(p))
        self.flow.append(tuple(flow))
        self.aux.append(tuple(aux))
        return index

    def tri(self, a, b, c, material, detail=None):
        if len({a, b, c}) != 3:
            return
        self.faces.append((a, b, c))
        self.material_names.append(material)
        self.details.append(
            S["detail"]["general"] if detail is None else detail
        )

    def quad(self, a, b, c, d, material, detail=None):
        if a == d:
            self.tri(a, b, c, material, detail)
            return
        if b == c:
            self.tri(a, b, d, material, detail)
            return
        va, vb, vc, vd = (V(self.vertices[i]) for i in (a, b, c, d))
        if (va - vc).length_squared <= (vb - vd).length_squared:
            self.tri(a, b, c, material, detail)
            self.tri(a, c, d, material, detail)
        else:
            self.tri(a, b, d, material, detail)
            self.tri(b, c, d, material, detail)

    def edge(self, a, b):
        self.sharp.add(tuple(sorted((a, b))))

    def bridge(self, a, b, material, detail=None, closed=True):
        aa, bb = list(a), list(b)
        if closed:
            aa.append(aa[0])
            bb.append(bb[0])
        na, nb = len(aa) - 1, len(bb) - 1
        i = j = 0
        while i < na or j < nb:
            ta = (i + 1) / na if i < na else 2.0
            tb = (j + 1) / nb if j < nb else 2.0
            if abs(ta - tb) < 1.0e-9:
                self.quad(
                    aa[i], aa[i + 1], bb[j + 1], bb[j],
                    material, detail
                )
                i += 1
                j += 1
            elif ta < tb:
                self.tri(aa[i], aa[i + 1], bb[j], material, detail)
                i += 1
            else:
                self.tri(aa[i], bb[j + 1], bb[j], material, detail)
                j += 1

    def cap(self, ring, pole, material, detail=None):
        for i in range(len(ring)):
            self.tri(
                ring[i], ring[(i + 1) % len(ring)], pole,
                material, detail
            )

    def orient(self):
        edges = {}
        for fi, face in enumerate(self.faces):
            for i in range(3):
                a, b = face[i], face[(i + 1) % 3]
                key = (min(a, b), max(a, b))
                edges.setdefault(key, []).append((fi, a < b))

        neighbors = [[] for _ in self.faces]
        for edge, uses in edges.items():
            if len(uses) != 2:
                raise RuntimeError(
                    self.name + " has a non-manifold edge " + str(edge)
                )
            (a, da), (b, db) = uses
            neighbors[a].append((b, da == db))
            neighbors[b].append((a, da == db))

        flip = [None] * len(self.faces)
        for start in range(len(self.faces)):
            if flip[start] is not None:
                continue

            flip[start] = False
            stack = [start]
            component = []
            while stack:
                current = stack.pop()
                component.append(current)
                for other, change in neighbors[current]:
                    desired = flip[current] ^ change
                    if flip[other] is None:
                        flip[other] = desired
                        stack.append(other)
                    elif flip[other] != desired:
                        raise RuntimeError("Inconsistent shell winding")

            reference = V(self.vertices[self.faces[start][0]])
            volume = 0.0
            for fi in component:
                a, b, c = (
                    V(self.vertices[index]) - reference
                    for index in self.faces[fi]
                )
                value = a.dot(b.cross(c))
                volume += -value if flip[fi] else value

            if abs(volume) < 1.0e-15:
                raise RuntimeError("Degenerate closed shell")

            invert = volume < 0.0
            for fi in component:
                if flip[fi] ^ invert:
                    a, b, c = self.faces[fi]
                    self.faces[fi] = (a, c, b)

    def build(self):
        self.orient()
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        slots = {}
        for name in self.material_names:
            if name not in slots:
                slots[name] = len(mesh.materials)
                mesh.materials.append(MATERIALS[name])

        for polygon, name in zip(mesh.polygons, self.material_names):
            polygon.material_index = slots[name]
            polygon.use_smooth = True

        for name, values in (
            ("plume", self.flow),
            ("plume_aux", self.aux),
            ("rest_position_bird", self.rest),
        ):
            attribute = mesh.attributes.new(
                name=name, type='FLOAT_VECTOR', domain='POINT'
            )
            attribute.data.foreach_set(
                "vector", [float(c) for value in values for c in value]
            )

        detail = mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE'
        )
        detail.data.foreach_set("value", self.details)

        for edge in mesh.edges:
            if tuple(sorted(edge.vertices)) in self.sharp:
                edge.use_edge_sharp = True

        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin
        return obj


def head_section(y, width, top, bottom, brow_weight, k):
    a = PI * k / 10.0
    px, pz = S["head_profile"][k]
    crown = smoothstep(-0.370, -0.341, y)
    crown *= 1.0 - smoothstep(-0.285, -0.238, y)
    weight = max(brow_weight, crown * 0.86)

    x = width * lerp(math.sin(a), px, weight)
    z = (top + bottom) * 0.5
    z += (top - bottom) * 0.5 * lerp(math.cos(a), pz, weight)

    brow = S["brow"]
    if k in brow["z_profile"]:
        target = brow["z_profile"][k]
        target += (y - brow["center_y"]) * brow["slope"]
        z = lerp(z, target, brow_weight)

    return x, z


def head_radius_at(y, z):
    sections = S["head"]
    i = 0
    for j in range(len(sections) - 1):
        if y >= sections[j][0]:
            i = j

    a, b = sections[i], sections[i + 1]
    t = saturate((y - a[0]) / (b[0] - a[0]))
    profile = []

    for k in range(11):
        xa, za = head_section(*a, k)
        xb, zb = head_section(*b, k)
        profile.append((lerp(xa, xb, t), lerp(za, zb, t)))

    for k in range(10):
        xa, za = profile[k]
        xb, zb = profile[k + 1]
        if za >= z >= zb and za != zb:
            return lerp(xa, xb, (za - z) / (za - zb))
    return 0.0


def make_eyes(m):
    eye = S["eye"]
    detail = S["detail"]["eye"]
    n = eye["segments"]

    for side in (-1, 1):
        rings = []
        for radius, projection in eye["rings"]:
            ring = []
            for i in range(n):
                angle = TAU * i / n
                u = radius * math.cos(angle)
                v = radius * math.sin(angle)
                y = eye["y"] + eye["radius"] * u
                z = eye["z"] + eye["radius"] * v
                x = head_radius_at(y, z) + projection
                ring.append(m.point(
                    (side * x, y, z),
                    (u, v, 0.0),
                    (float(side), projection, 0.0)
                ))
            rings.append(ring)

        x = head_radius_at(eye["y"], eye["z"])
        front = m.point(
            (side * (x + eye["dome"]), eye["y"], eye["z"]),
            (0.0, 0.0, 0.0)
        )
        back = m.point(
            (side * (x + eye["back"]), eye["y"], eye["z"]),
            (0.0, 0.0, 0.0)
        )

        m.cap(rings[0], back, "Eye", detail)
        for a, b in zip(rings, rings[1:]):
            m.bridge(a, b, "Eye", detail)
        m.cap(rings[-1], front, "Eye", detail)


def make_bill(m):
    n = S["bill_sections"]
    detail = S["detail"]["face"]
    rings = []

    for number, (yt, zt, yb, zb, width) in enumerate(S["bill"]):
        ring = []
        for i in range(n):
            angle = TAU * i / n
            c, s = math.cos(angle), math.sin(angle)
            t = 0.5 + 0.5 * c
            x = s * width * (1.0 - 0.105 * c)
            y = lerp(yb, yt, t)
            z = lerp(zb, zt, t)
            ring.append(m.point(
                (x, y, z),
                (s, c, number / (len(S["bill"]) - 1)),
                (x, y, z)
            ))
        rings.append(ring)

    tip = m.point(S["bill_tip"], (0.0, 0.0, 0.0))
    back = m.point(S["bill_back"], (0.0, 0.0, 1.0))
    m.cap(rings[0], tip, "Bill", detail)
    for a, b in zip(rings, rings[1:]):
        m.bridge(a, b, "Bill", detail)
    m.cap(rings[-1], back, "Bill", detail)


def make_tail(m, last_ring):
    tail = S["tail"]
    count = tail["count"]
    upper = [last_ring[i % 16] for i in range(-4, 5)]
    lower = [last_ring[i % 16] for i in range(12, 3, -1)]

    for i, index in enumerate(last_ring):
        angle = TAU * i / 16
        m.aux[index] = (
            0.5 * (math.sin(angle) + 1.0) * count,
            (S["torso"][-1][0] - tail["start"]) /
            (tail["tip"] - tail["start"]),
            math.cos(angle)
        )

    def create_row(y, width, center, half, subdivisions, final=False):
        up, down = [], []

        for i in range(subdivisions + 1):
            if final:
                feather = min(i // 4, count - 1)
                sample = i % 4
                phase = i // 4 + tail["tip_samples"][sample]
                scallop = tail["tip_roundness"][sample]
                if i == subdivisions:
                    phase = float(count)
                    scallop = 0.0
            else:
                phase = count * i / subdivisions
                scallop = math.sin(PI * phase) ** 2

            t = phase / count
            span = 2.0 * t - 1.0
            xx = width * span
            yy = y

            if final:
                yy -= tail["rounding"] * max(
                    0.0, span * span - (1.0 / count) ** 2
                )
                yy -= tail["notch"] * (1.0 - scallop)
                yy += tail["tip_variation"][feather] * scallop
                xx *= 1.0 - 0.010 * (1.0 - scallop)

            arch = tail["arch"] * span * span
            zz = center - arch + 0.00052 * scallop
            thickness = half * (1.0 - 0.24 * span * span)
            along = (yy - tail["start"]) / (tail["tip"] - tail["start"])

            up.append(m.point(
                (xx, yy, zz + thickness),
                (span, 1.0, yy),
                (phase, along, 1.0)
            ))
            down.append(m.point(
                (xx, yy, zz - thickness),
                (span, -1.0, yy),
                (phase, along, -1.0)
            ))

        return up, down

    rows = [
        create_row(y, width, z, half, n)
        for y, width, z, half, n in tail["rows"]
    ]

    rows.append(create_row(
        tail["tip"], tail["half_width"], tail["tip_z"],
        tail["tip_thickness"] * 0.5, count * 4, True
    ))

    for up, down in rows:
        m.bridge(upper, up, "Tail", closed=False)
        m.bridge(lower, down, "Tail", closed=False)
        m.quad(upper[0], up[0], down[0], lower[0], "Tail")
        m.quad(upper[-1], up[-1], down[-1], lower[-1], "Tail")

        for a, b in (
            (upper[0], up[0]), (lower[0], down[0]),
            (upper[-1], up[-1]), (lower[-1], down[-1])
        ):
            m.edge(a, b)

        upper, lower = up, down

    for i in range(len(upper) - 1):
        m.quad(
            upper[i], upper[i + 1],
            lower[i + 1], lower[i], "Tail"
        )
        m.edge(upper[i], upper[i + 1])
        m.edge(lower[i], lower[i + 1])


def make_thigh(m, side):
    feet = S["feet"]
    rings = []
    n = 6

    for j, (x, y, z, rx, rz) in enumerate(feet["thigh"]):
        ring = []
        for i in range(n):
            a = TAU * i / n
            sn, cs = math.sin(a), math.cos(a)
            ring.append(m.point(
                (side * (x + rx * sn), y, z + rz * cs),
                (sn, cs, y),
                (j / 3.0, sn, cs)
            ))
        rings.append(ring)

    def pole(key):
        x, y, z = feet[key]
        return m.point((side * x, y, z), (0.0, -1.0, y))

    m.cap(rings[0], pole("thigh_front"), "Thigh")
    for a, b in zip(rings, rings[1:]):
        m.bridge(a, b, "Thigh")
    m.cap(rings[-1], pole("thigh_back"), "Thigh")


def make_tube(m, side, path, start, end, sides, talon_from=None):
    detail = S["detail"]["foot"]
    centers = [V((side * p[0], p[1], p[2])) for p in path]
    start = V((side * start[0], start[1], start[2]))
    end = V((side * end[0], end[1], end[2]))
    previous_axis = V((1.0, 0.0, 0.0))
    rings = []
    lengths = [0.0]

    for a, b in zip(centers, centers[1:]):
        lengths.append(lengths[-1] + (b - a).length)

    for j, center in enumerate(centers):
        before = centers[j - 1] if j else start
        after = centers[j + 1] if j + 1 < len(centers) else end
        tangent = (after - before).normalized()
        axis = previous_axis - tangent * previous_axis.dot(tangent)
        if axis.length_squared < 1.0e-10:
            axis = tangent.orthogonal()
        axis.normalize()
        second = tangent.cross(axis).normalized()
        previous_axis = axis

        radius = path[j][3]
        ring = []
        for i in range(sides):
            a = TAU * (i + 0.5) / sides
            ca, sa = math.cos(a), math.sin(a)
            position = center + radius * (ca * axis + sa * second)
            ring.append(m.point(
                position,
                (ca, sa, lengths[j]),
                (j / max(1, len(path) - 1), radius, 0.0)
            ))
        rings.append(ring)

    p0 = m.point(start, (0.0, 0.0, 0.0))
    p1 = m.point(
        end, (0.0, 0.0, lengths[-1] + (end - centers[-1]).length)
    )
    m.cap(rings[0], p0, "Foot", detail)

    for j in range(len(rings) - 1):
        claw = talon_from is not None and j >= talon_from
        m.bridge(
            rings[j], rings[j + 1],
            "Talon" if claw else "Foot", detail
        )

    m.cap(
        rings[-1], p1,
        "Talon" if talon_from is not None else "Foot", detail
    )


def make_feet(m):
    feet = S["feet"]

    for side in (-1, 1):
        make_thigh(m, side)
        make_tube(
            m, side, feet["shank"],
            feet["shank_front"], feet["shank_back"], 6
        )

        ox, oy, oz = feet["toe_origin"]

        for offset, length, radius in feet["toes"]:
            path = []
            for t, spread, rise, r in feet["toe_path"]:
                path.append((
                    ox + offset * spread,
                    oy + t * length,
                    oz + rise - abs(offset) * 0.12,
                    radius * r
                ))

            tip_t, tip_spread, tip_z = feet["toe_tip"]
            start = (ox + 0.48 * offset, oy - radius, oz)
            end = (
                ox + offset * tip_spread,
                oy + tip_t * length,
                oz + tip_z - abs(offset) * 0.12
            )
            make_tube(m, side, path, start, end, 4, 3)

        make_tube(
            m, side, feet["hallux"],
            feet["hallux_front"], feet["hallux_tip"], 4, 3
        )


def body():
    m = MeshBuilder(S["name"])
    rings = []
    ring_y = []

    for data in S["head"]:
        y, width, top, bottom, weight = data
        ring = []
        for i in range(20):
            k = i if i <= 10 else 20 - i
            x, z = head_section(*data, k)
            if i > 10:
                x = -x

            a = TAU * i / 20
            ring.append(m.point(
                (x, y, z),
                (math.sin(a), math.cos(a), y),
                (x, y, z)
            ))

        rings.append(ring)
        ring_y.append(y)

    for y, width, top, bottom, fullness in S["torso"]:
        ring = []
        center = (top + bottom) * 0.5
        height = (top - bottom) * 0.5

        for i in range(16):
            a = TAU * i / 16
            sn, cs = math.sin(a), math.cos(a)
            shoulder = math.exp(-((cs - 0.53) / 0.36) ** 2)
            x = width * sn * (
                1.0 + S["shoulder_fullness"] * fullness * shoulder
            )
            z = center + height * cs
            z += 0.0025 * fullness * sn * sn * max(cs, 0.0)

            ring.append(m.point(
                (x, y, z), (sn, cs, y), (x, y, z)
            ))

        rings.append(ring)
        ring_y.append(y)

    front = m.point(
        S["head_front"], (0.0, 0.0, S["head_front"][1])
    )
    m.cap(rings[0], front, "Body", S["detail"]["face"])

    for j in range(len(rings) - 1):
        detail = (
            S["detail"]["face"]
            if ring_y[j] < S["detail"]["face_end"]
            else S["detail"]["general"]
        )
        m.bridge(rings[j], rings[j + 1], "Body", detail)

    make_tail(m, rings[-1])
    make_bill(m)
    make_eyes(m)
    make_feet(m)
    return m.build()


def wing_center(section, chord):
    return (
        section[3]
        + section[5] * 4.0 * chord * (1.0 - chord)
        - section[6] * chord
    )


def interpolate_section(x):
    outline = S["wing_outline"]
    if x <= outline[0][0]:
        return outline[0]
    if x >= outline[-1][0]:
        return outline[-1]

    for a, b in zip(outline, outline[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return tuple(lerp(a[k], b[k], t) for k in range(8))

    return outline[-1]


def wing_feather_phase(x, chord, phase):
    hand = smoothstep(0.435, 0.805, x)
    fan = 0.32 + 7.55 * hand * hand
    return phase + (1.0 - chord) * fan


def make_primary(m, side, index, specification):
    x0, y0, x1, y1, width, rise, bend, twist = specification
    width *= 1.20
    profile = S["primary_profile"]
    cross = S["primary_cross_section"]
    rings = []

    def base_height(x, y):
        section = interpolate_section(x)
        chord = saturate((y - section[1]) / (section[2] - section[1]))
        return wing_center(section, chord)

    def centerline(t):
        x = lerp(x0, x1, t)
        y = lerp(y0, y1, t) + bend * 4.0 * t * (1.0 - t)

        root = base_height(min(x, S["wing_outline"][-1][0]), y)
        source = base_height(x0, y0)
        z = lerp(root, source, smoothstep(0.12, 0.49, t))
        z += rise * t * t * (0.48 + 0.52 * t)
        z -= 0.0026 * math.sin(PI * t)
        z += 0.00045 * (3 - index) * (1.0 - t) ** 2
        return x, y, z

    for station, (t, width_ratio, thickness) in enumerate(profile):
        x, y, z = centerline(t)
        dx = x1 - x0
        dy = y1 - y0 + 4.0 * bend * (1.0 - 2.0 * t)
        length = math.hypot(dx, dy)
        nx, ny = -dy / length, dx / length
        ring = []

        for u, h in cross:
            asymmetric = 1.0
            if station == 3:
                asymmetric = 0.89 if u < 0.0 else 1.055
            elif station == 4:
                asymmetric = 0.975 if u < 0.0 else 1.025

            offset = width * 0.5 * width_ratio * u * asymmetric
            px = x + nx * offset
            py = y + ny * offset

            root_z = base_height(
                min(px, S["wing_outline"][-1][0]), py
            )
            local_root = base_height(
                min(x, S["wing_outline"][-1][0]), y
            )
            pz = z + (root_z - local_root) * (
                1.0 - smoothstep(0.12, 0.44, t)
            )
            pz += thickness * 0.5 * h
            pz += S["primary_arch"] * (1.0 - u * u) * t
            pz -= twist * u * t

            ring.append(m.point(
                (side * px, py, pz),
                ((u + 1.0) * 0.5, t, h),
                (float(index), t, u)
            ))

        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        m.bridge(a, b, "Primary")
        m.edge(a[0], b[0])
        m.edge(a[3], b[3])

    root = rings[0]
    m.quad(root[0], root[1], root[4], root[5], "Primary")
    m.quad(root[1], root[2], root[3], root[4], "Primary")

    for i in range(len(root)):
        m.edge(root[i], root[(i + 1) % len(root)])

    x, y, z = centerline(1.0)
    tip = m.point(
        (side * x, y, z),
        (0.5, 1.0, 0.0),
        (float(index), 1.0, 0.0)
    )
    m.cap(rings[-1], tip, "Primary")
    m.edge(rings[-1][0], tip)
    m.edge(rings[-1][3], tip)


def wing(side):
    sx, sy, sz = S["shoulder"]
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    m = MeshBuilder(name, (side * sx, sy, sz))
    outline = S["wing_outline"]

    phases = [0.0]
    for section in outline[:-1]:
        phases.append(phases[-1] + section[8])

    above, below = [], []

    for j, section in enumerate(outline):
        x, front, back, z, thick, camber, drop, sweep, count = section
        up, down = [], []

        for k, (t, thickness_ratio) in enumerate(S["airfoil"]):
            px = x + sweep * t * t
            py = lerp(front, back, t)
            pz = wing_center(section, t)
            half = 0.5 * thick * thickness_ratio
            phase = wing_feather_phase(x, t, phases[j])

            if k == 0:
                p = m.point(
                    (side * px, py, pz),
                    (x, t, 0.0),
                    (phase, py, 0.0)
                )
                up.append(p)
                down.append(p)
            else:
                up.append(m.point(
                    (side * px, py, pz + half),
                    (x, t, 1.0),
                    (phase, py, 1.0)
                ))
                down.append(m.point(
                    (side * px, py, pz - half),
                    (x, t, -1.0),
                    (phase, py, -1.0)
                ))

        above.append(up)
        below.append(down)

    for j in range(len(outline) - 1):
        m.bridge(above[j], above[j + 1], "Wing", closed=False)
        m.bridge(below[j], below[j + 1], "Wing", closed=False)

    trailing_up = []
    trailing_down = []
    station_edges = []

    def trailing_pair(section, phase, scallop, depth):
        x, front, rear, z, thick, camber, drop, sweep = section[:8]
        yy = rear - depth * (1.0 - scallop)
        xx = x + sweep
        chord = (yy - front) / (rear - front)
        zz = wing_center(section, chord)
        zz += S["secondary_crown"] * scallop
        half = 0.5 * S["wing_edge_thickness"]

        up = m.point(
            (side * xx, yy, zz + half),
            (x, chord, 1.0), (phase, yy, 1.0)
        )
        down = m.point(
            (side * xx, yy, zz - half),
            (x, chord, -1.0), (phase, yy, -1.0)
        )
        return up, down

    for j, section in enumerate(outline):
        station_edges.append(len(trailing_up))

        if j == len(outline) - 1:
            up, down = trailing_pair(
                section, phases[j], 0.0, S["secondary_notch"]
            )
            trailing_up.append(up)
            trailing_down.append(down)
            break

        next_section = outline[j + 1]
        count = section[8]
        steps = 4 * count if count else 1

        for k in range(steps):
            if count:
                local = S["secondary_samples"][k % 4]
                t = (k // 4 + local) / count
                scallop = S["secondary_roundness"][k % 4]
            else:
                t = 0.0
                scallop = 1.0

            values = tuple(
                lerp(section[q], next_section[q], t) for q in range(8)
            )
            phase = phases[j] + count * t
            amplitude = 0.0

            if count:
                amplitude = S["secondary_notch"]
                amplitude *= 0.92 + 0.08 * math.cos(
                    1.73 * math.floor(phase)
                )
                amplitude *= smoothstep(0.055, 0.120, values[0])

            up, down = trailing_pair(values, phase, scallop, amplitude)
            trailing_up.append(up)
            trailing_down.append(down)

    for j in range(len(outline) - 1):
        first = station_edges[j]
        last = station_edges[j + 1]

        for surface, edge in (
            (above, trailing_up), (below, trailing_down)
        ):
            a = surface[j][-1]
            b = surface[j + 1][-1]
            midpoint = (first + last) // 2

            for i in range(first, midpoint):
                m.tri(a, edge[i], edge[i + 1], "Wing")

            m.tri(a, edge[midpoint], b, "Wing")

            for i in range(midpoint, last):
                m.tri(b, edge[i], edge[i + 1], "Wing")

    for i in range(len(trailing_up) - 1):
        m.quad(
            trailing_up[i], trailing_up[i + 1],
            trailing_down[i + 1], trailing_down[i], "Wing"
        )
        m.edge(trailing_up[i], trailing_up[i + 1])
        m.edge(trailing_down[i], trailing_down[i + 1])

    for j, edge_id in ((0, 0), (-1, -1)):
        up = above[j] + [trailing_up[edge_id]]
        down = below[j] + [trailing_down[edge_id]]

        for k in range(len(up) - 1):
            m.quad(up[k], up[k + 1], down[k + 1], down[k], "Wing")
            if j == -1:
                m.edge(up[k], up[k + 1])
                m.edge(down[k], down[k + 1])

    for i, primary in enumerate(S["primaries"]):
        make_primary(m, side, i, primary)

    return m.build()


# Shader construction helpers.

class Scalar:
    def __init__(self, graph, value):
        self.g = graph
        self.value = value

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

    def power(self, exponent):
        return self.g.math("POWER", self, exponent)

    def sqrt(self):
        return self.g.math("SQRT", self)

    def floor(self):
        return self.g.math("FLOOR", self)

    def fract(self):
        return self.g.math("FRACT", self)

    def sin(self):
        return self.g.math("SINE", self)

    def clamp(self):
        return self.g.math(
            "MINIMUM", self.g.math("MAXIMUM", self, 0.0), 1.0
        )


class Graph:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(S["name"] + "_" + name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.links = self.tree.links
        self.column = 0
        self.row = 0
        self.attributes = {}
        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.output.location = (1800, 0)
        self.bsdf.location = (1460, 0)
        self.links.new(
            self.bsdf.outputs["BSDF"], self.output.inputs["Surface"]
        )
        self.bsdf.inputs["Metallic"].default_value = 0.0

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        n.location = (-6400 + self.column * 205, -self.row * 210)
        if label:
            n.label = label
        self.row += 1
        if self.row >= 18:
            self.row = 0
            self.column += 1
        return n

    def put(self, socket, value):
        if isinstance(value, Scalar):
            value = value.value
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return Scalar(self, n.outputs[0])

    def vector(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def attribute(self, name):
        if name in self.attributes:
            return self.attributes[name]
        a = self.node("ShaderNodeAttribute", name)
        a.attribute_name = name
        split = self.node("ShaderNodeSeparateXYZ")
        self.links.new(a.outputs["Vector"], split.inputs[0])
        result = tuple(Scalar(self, split.outputs[i]) for i in range(3))
        self.attributes[name] = result
        return result

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.53):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.vector(x, y, z))
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        return Scalar(self, n.outputs["Fac"])

    def random(self, x, y, seed):
        n = self.node("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.vector(x, y, seed))
        return Scalar(self, n.outputs["Value"])

    def smooth(self, x, low, high):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs["Value"], x)
        self.put(n.inputs["From Min"], low)
        self.put(n.inputs["From Max"], high)
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return Scalar(self, n.outputs[0])

    def mix(self, a, b, factor):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def blend(self, a, b, factor):
        return a + (b - a) * factor

    def finish(self, color, roughness, height=None,
               distance=0.0, strength=0.55):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        if height is not None and distance > 0.0:
            n = self.node("ShaderNodeBump", "Plumage relief")
            self.put(n.inputs["Height"], height)
            n.inputs["Strength"].default_value = strength
            n.inputs["Distance"].default_value = distance
            self.links.new(n.outputs["Normal"], self.bsdf.inputs["Normal"])
            n.location = (1150, -480)

        return self.mat


def feather_field(g, across, along, seed, softness=0.22):
    """
    Two overlapping, independently varied feather courses.
    Relaxed cell boundaries, rounded shoulders and offset tips break
    the repetitive diamond pattern of a regular staggered grid.
    """
    drift = g.noise(across * 0.285, along * 0.310, seed, 1.8)
    bend = g.noise(across * 0.760, along * 0.385, seed + 7.4, 1.4)
    length_warp = g.noise(
        across * 0.48, along * 0.26, seed + 13.2, 1.6
    )
    width_warp = g.noise(
        across * 0.57, along * 0.48, seed + 26.1, 1.3
    )

    u = across + (drift - 0.5) * 0.85 + (width_warp - 0.5) * 0.33
    v = along + (length_warp - 0.5) * 0.85 + (bend - 0.5) * 0.36

    row = v.floor()
    f = v.fract()

    def cell(r):
        offset = g.random(r, seed, 12.7)
        q = u + r * 0.5 + (offset - 0.5) * 0.57
        index = q.floor()
        lateral = q.fract() * 2.0 - 1.0

        individual = g.random(index, r, seed + 1.1)
        length = g.random(index, r, seed + 3.2)
        skew = g.random(index, r, seed + 7.6)
        form = g.random(index, r, seed + 11.4)

        bent = lateral + (skew - 0.5) * 0.31 * (
            1.0 - lateral * lateral
        )
        d = abs(bent).clamp()

        shoulder = d.power(1.40) * (0.39 + 0.13 * form)
        shoulder += d.power(3.75) * (0.61 - 0.13 * form)
        tip_length = 0.790 + (length - 0.5) * 0.22
        tip = 0.115 + (tip_length - 0.115) * (1.0 - shoulder)

        side = g.smooth(d, 0.72, 1.0)
        center = 1.0 - g.smooth(d, 0.0, 0.98)

        vane = g.noise(
            u * 2.8 + (skew - 0.5) * 0.29,
            v * 0.70 + d * 0.67, seed + 31.1, 1.45
        )
        value = 0.46 + (individual - 0.5) * (
            0.42 + center * 0.20
        )
        value += (vane - 0.5) * 0.25
        value += (drift - 0.5) * 0.17

        return tip, value, side, center, vane

    tip0, tone0, side0, center0, grain0 = cell(row)
    tip1, tone1, side1, center1, grain1 = cell(row + 1.0)

    distance = f - tip0
    gate = g.smooth(distance, -softness * 0.5, softness * 0.5)

    tone = g.blend(tone0, tone1, gate)
    side = g.blend(side0, side1, gate)
    center = g.blend(center0, center1, gate)
    grain = g.blend(grain0, grain1, gate)

    edge = (
        g.smooth(distance, -0.28, -0.065)
        * (1.0 - g.smooth(distance, -0.04, 0.095))
    )
    shadow = (
        g.smooth(distance, -0.03, 0.105)
        * (1.0 - g.smooth(distance, 0.105, 0.34))
    )

    edge = (edge * 0.89 + side * 0.11).clamp()
    tone = (tone + edge * 0.065 - shadow * 0.087).clamp()

    height = (
        0.40 + tone * 0.10 + center * 0.13
        + edge * 0.20 - shadow * 0.21
        + (grain - 0.5) * 0.16
    )

    return {
        "tone": tone,
        "edge": edge,
        "shadow": shadow,
        "height": height,
        "grain": grain,
        "row": row + gate,
        "tip": tip0,
        "distance": distance,
        "gate": gate,
        "drift": drift,
    }


def brown_feathers(g, field, lift=0.0):
    tone = (field["tone"] + lift).clamp()
    lower = g.mix(
        COL["brown_dark"], COL["brown"],
        (tone * 2.0).clamp()
    )
    upper = g.mix(
        COL["brown"], COL["brown_light"],
        ((tone - 0.50) * 2.0).clamp()
    )
    color = g.mix(lower, upper, g.smooth(tone, 0.37, 0.63))
    color = g.mix(color, COL["brown_edge"], field["edge"] * 0.42)
    return g.mix(color, COL["brown_shadow"], field["shadow"] * 0.45)


def white_feathers(g, field, silk):
    tone = (
        0.53 + field["tone"] * 0.38
        + (silk - 0.5) * 0.30
        + field["edge"] * 0.09
    ).clamp()

    color = g.mix(COL["white_shadow"], COL["white"], tone)
    return g.mix(
        color, COL["white_deep"], field["shadow"] * 0.26
    )


def mouth_coordinates(g, y, z):
    mouth = S["mouth"]
    line_z = mouth["z"] + (y + 0.380) * mouth["slope"]
    line_z += 0.0017 * g.smooth(y, -0.351, -0.320)
    line_z += 0.0010 * (
        1.0 - g.smooth(y, mouth["start_y"], -0.390)
    )

    distance = abs(z - line_z)
    end = 1.0 - g.smooth(
        y, mouth["end_y"] - 0.004, mouth["end_y"] + 0.001
    )
    start = g.smooth(
        y, mouth["start_y"] - 0.001, mouth["start_y"] + 0.004
    )
    width = mouth["line_width"]
    line = (
        1.0 - g.smooth(distance, width * 0.35, width)
    ) * end * start
    return distance, end, line


def body_material():
    g = Graph("Body")
    f = S["feathers"]
    sn, cs, y = g.attribute("plume")
    x, py, z = g.attribute("rest_position_bird")
    angle = g.math("ARCTAN2", sn, cs)

    around = angle * (f["body_columns"] / TAU)
    dorsal = g.smooth(cs, -0.64, 0.60)
    ventral = 1.0 - dorsal

    neck_end = f["neck_border"] + f["bib_extension"] * ventral
    neck_end += 0.0032 * (around * 1.26).sin()
    neck_end += (
        g.noise(around * 0.48, 1.8, 9.3, 1.5) - 0.5
    ) * 0.024

    pitch = g.blend(
        f["breast_length"], f["back_length"], dorsal
    ) * f["exposure"]

    v = (y - neck_end) / pitch
    u = around + 0.30 * (y * 12.0) * sn
    field = feather_field(g, u, v, 17.0, 0.27)

    head_v = (y - neck_end) / (
        f["head_length"] * f["exposure"]
    )
    head_u = angle * (f["head_columns"] / TAU) + sn * 0.26
    head_field = feather_field(g, head_u, head_v, 39.0, 0.30)

    silk = g.noise(
        head_u * 1.83, head_v * 0.38, cs * 0.61, 1.65
    )
    white = white_feathers(g, head_field, silk)
    brown = brown_feathers(g, field)

    # The transition uses a continuous distance in metres, preserving
    # narrow feather points without a sawtooth step between material rows.
    border_noise = g.noise(
        head_u * 0.73, 0.41, 36.1, 1.4
    )
    border_phase = (
        head_u + (border_noise - 0.5) * 1.30
    ).fract()
    border_d = abs(border_phase * 2.0 - 1.0)
    border_shape = 1.0 - border_d.power(1.72)
    border = neck_end + (
        0.0015 + border_noise * 0.0135
    ) * border_shape

    neck = 1.0 - g.smooth(
        y - border,
        -f["border_softness"] * 0.5,
        f["border_softness"] * 0.5
    )

    tail_noise = g.noise(around * 0.59, 3.2, 21.5, 1.6)
    tail_boundary = (
        f["tail_border"]
        + 0.010 * (tail_noise - 0.5)
        + 0.0065 * (field["tip"] - 0.5)
        + 0.008 * dorsal
    )

    tail_mask = g.smooth(
        y - tail_boundary,
        -f["border_softness"] * 0.5,
        f["border_softness"] * 0.5
    )

    tail_silk = g.noise(around * 1.15, v * 0.54, 73.0, 1.4)
    tail_white = white_feathers(g, field, tail_silk)

    color = g.mix(brown, white, neck)
    color = g.mix(color, tail_white, tail_mask)

    eye = S["eye"]
    oy = (py - eye["shadow_y"]) / eye["shadow_width"]
    oz = (z - eye["shadow_z"]) / eye["shadow_height"]
    orbital_distance = (oy * oy + oz * oz).sqrt()
    orbital = 1.0 - g.smooth(orbital_distance, 0.28, 1.18)
    orbital *= g.smooth(abs(x), 0.016, 0.033)
    color = g.mix(color, COL["face_shadow"], orbital * 0.43)

    ey = (py - eye["y"]) / eye["radius"]
    ez = (z - eye["z"]) / eye["radius"]
    eye_distance = (ey * ey + ez * ez).sqrt()
    surround = 1.0 - g.smooth(eye_distance, 0.88, 1.40)
    surround *= g.smooth(abs(x), 0.030, 0.041)
    color = g.mix(color, COL["face_shadow"], surround * 0.66)

    distance, end, mouth_line = mouth_coordinates(g, py, z)
    mouth = S["mouth"]
    taper = 1.0 - 0.48 * g.smooth(py, -0.349, mouth["end_y"])

    gape = (
        1.0 - g.smooth(
            distance,
            mouth["gape_width"] * 0.36 * taper,
            mouth["gape_width"] * taper
        )
    ) * end
    gape *= g.smooth(py, -0.370, -0.355)
    gape *= g.smooth(abs(x), 0.012, 0.025)

    cere_y = 1.0 - g.smooth(
        py, mouth["cere_end"] - 0.014, mouth["cere_end"] + 0.002
    )
    cere_z = 1.0 - g.smooth(abs(z - 0.014), 0.012, 0.024)
    cere = cere_y * cere_z

    skin = (gape + cere).clamp()
    skin_color = g.mix(COL["bill"], COL["gape"], silk * 0.68)
    color = g.mix(color, skin_color, skin)
    color = g.mix(color, COL["mouth"], mouth_line * skin * 0.62)

    height = g.blend(
        field["height"],
        head_field["height"] * 0.55 + silk * 0.15,
        neck
    )
    height = g.blend(height, field["height"] * 0.64, tail_mask)
    height = g.blend(height, 0.50, skin)

    roughness = f["roughness"] + (field["grain"] - 0.5) * 0.14
    roughness = g.blend(roughness, 0.47, skin)

    return g.finish(
        color, roughness, height, f["body_bump"], 0.57
    )


def thigh_material():
    g = Graph("Thigh")
    sn, cs, y = g.attribute("plume")
    angle = g.math("ARCTAN2", sn, cs)
    u = angle * (10.0 / TAU)
    v = y / (S["feathers"]["breast_length"] * 0.63)

    field = feather_field(g, u, v, 58.0, 0.25)
    color = brown_feathers(g, field, -0.055)

    return g.finish(
        color, 0.82, field["height"],
        S["feathers"]["body_bump"], 0.46
    )


def flight_pattern(g, phase, along, upper, feather_id, primary=False):
    if primary:
        local = phase
        identity = feather_id
    else:
        local = phase.fract()
        identity = phase.floor()

    center = 0.465 + (
        g.random(identity, 2.1, 33.7) - 0.5
    ) * 0.10
    d = abs(local - center)
    edge = g.smooth(abs(local - 0.5), 0.30, 0.50)
    shadow = 1.0 - g.smooth(local, 0.035, 0.22)

    shaft_width = 0.055 if primary else 0.058
    shaft = 1.0 - g.smooth(
        d, shaft_width * 0.43, shaft_width * 1.49
    )
    shaft *= 1.0 - g.smooth(along, 0.78, 0.995)

    grain = g.noise(
        local * 3.15 + identity * 3.13,
        along * 12.0 + d * 2.75,
        identity * 0.64, 1.65
    )
    fine = g.noise(
        local * 4.8 + identity * 1.93,
        along * 21.0 + d * 4.4, 16.0, 1.0
    )
    value = g.random(identity, 4.7, 61.0)

    tone = (
        0.28 + 0.39 * value
        + (grain - 0.5) * 0.24
        + (fine - 0.5) * 0.10
        + 0.08 * edge - 0.13 * shadow
    ).clamp()

    top = g.mix(COL["flight_dark"], COL["flight_light"], tone)
    under = g.mix(
        COL["flight"], COL["flight_under"],
        (tone * 0.79 + 0.18).clamp()
    )
    under = g.mix(
        under, COL["flight_dark"], g.smooth(along, 0.61, 1.0) * 0.42
    )

    color = g.mix(under, top, upper)
    wear = g.smooth(along, 0.88, 1.0)
    color = g.mix(color, COL["brown_edge"], wear * upper * 0.21)
    color = g.mix(color, COL["shaft"], shaft * 0.31)

    height = (
        0.43 + 0.15 * shaft - 0.13 * shadow
        + (grain - 0.5) * 0.23
        + (fine - 0.5) * 0.085 + 0.073 * edge
    )

    roughness = 0.715 + upper * 0.076 + (grain - 0.5) * 0.115
    return color, height, roughness


def wing_material():
    g = Graph("Wing")
    f = S["feathers"]
    span, chord, face = g.attribute("plume")
    phase, py, side = g.attribute("plume_aux")
    upper = g.smooth(face, -0.40, 0.40)

    hand = g.smooth(span, 0.47, 0.81)
    sweep = chord * (0.013 + 0.055 * hand)
    u = (span - sweep) / f["covert_width"]

    # Unequal covert lengths and a gently bowed tract boundary.
    v = chord * f["covert_rows"]
    v += 0.19 * (span * 11.7).sin()
    v += 0.29 * hand
    v += 0.18 * (chord * 3.4).sin()

    field = feather_field(g, u, v, 81.0, 0.205)

    leading = 1.0 - g.smooth(chord, 0.07, 0.55)
    lift = 0.061 * leading * upper - 0.041 * (1.0 - upper)
    covert = brown_feathers(g, field, lift)

    covert = g.mix(
        covert, COL["brown_edge"],
        leading * upper * (0.025 + 0.050 * field["grain"])
    )

    # A continuous feather coordinate is established by the wing loft.
    # Secondary shafts gradually rotate into the primary tract.
    along = g.blend(
        chord, ((span - 0.46) / 0.57).clamp(),
        hand * (1.0 - g.smooth(chord, 0.55, 1.0))
    )

    flight, flight_height, flight_rough = flight_pattern(
        g, phase, along, upper, 0.0
    )

    boundary = g.smooth(
        field["row"], f["covert_end"], f["covert_end"] + 1.0
    )

    hand_transition = g.smooth(span, 0.690, 0.795)
    boundary = (
        boundary + hand_transition * (1.0 - boundary)
    ).clamp()

    color = g.mix(covert, flight, boundary)
    height = g.blend(
        field["height"],
        flight_height * (f["flight_bump"] / f["wing_bump"]),
        boundary
    )
    roughness = g.blend(
        0.805 + (field["grain"] - 0.5) * 0.13,
        flight_rough, boundary
    )

    return g.finish(
        color, roughness, height, f["wing_bump"], 0.52
    )


def primary_material():
    g = Graph("Primary")
    across, along, face = g.attribute("plume")
    identity, unused, signed_across = g.attribute("plume_aux")
    upper = g.smooth(face, -0.42, 0.42)

    color, height, roughness = flight_pattern(
        g, across, along, upper, identity + 27.0, True
    )

    return g.finish(
        color, roughness, height,
        S["feathers"]["flight_bump"], 0.51
    )


def tail_material():
    g = Graph("Tail")
    phase, along, face = g.attribute("plume_aux")
    local = phase.fract()
    identity = phase.floor()
    d = abs(local - 0.50)

    shaft = (
        1.0 - g.smooth(d, 0.03, 0.103)
    ) * (1.0 - g.smooth(along, 0.75, 1.0))

    shadow = 1.0 - g.smooth(local, 0.02, 0.25)
    shadow *= g.smooth(along, 0.10, 0.65)

    grain = g.noise(
        phase * 2.5, along * 14.0 + d * 2.5, 51.0, 1.65
    )
    tone = g.random(identity, 25.0, 42.0)

    feather = (
        0.61 + 0.23 * tone
        + (grain - 0.5) * 0.26
        + 0.085 * shaft - shadow * 0.16
    ).clamp()

    color = g.mix(COL["white_shadow"], COL["white"], feather)
    color = g.mix(color, COL["white_deep"], shadow * 0.095)

    height = (
        0.46 + shaft * 0.18 - shadow * 0.15
        + (grain - 0.5) * 0.21
    )

    return g.finish(
        color, 0.765 + (grain - 0.5) * 0.12,
        height, S["feathers"]["tail_bump"], 0.46
    )


def bill_material():
    g = Graph("Bill")
    x, y, z = g.attribute("rest_position_bird")
    sx, sh, along = g.attribute("plume")

    grain = g.noise(x * 96.0, y * 66.0, z * 112.0, 1.8)
    streak = g.noise(x * 165.0, y * 33.0, z * 110.0, 1.3)

    color = g.mix(
        COL["bill_dark"], COL["bill"],
        (0.73 + 0.24 * grain + 0.10 * sh).clamp()
    )

    pale = (1.0 - g.smooth(y, -0.423, -0.386)) * 0.61
    color = g.mix(
        color, COL["bill_light"],
        (pale + 0.10 * streak).clamp()
    )

    distance, end, line = mouth_coordinates(g, y, z)
    color = g.mix(color, COL["mouth"], line * 0.94)

    ny, nz, ry, rz, slope = S["nostril"]
    dy = y - ny
    dz = z - nz - dy * slope
    uy, uz = dy / ry, dz / rz
    oval = (uy * uy + uz * uz).sqrt()
    side = g.smooth(abs(x), 0.009, 0.015)

    nostril = (1.0 - g.smooth(oval, 0.70, 1.07)) * side
    rim = (
        g.smooth(oval, 0.73, 1.04)
        * (1.0 - g.smooth(oval, 1.03, 1.48))
        * side
    )

    color = g.mix(color, COL["bill_light"], rim * 0.33)
    color = g.mix(color, COL["nostril"], nostril)

    height = (
        0.50 + (grain - 0.5) * 0.17
        - 0.58 * nostril + 0.08 * rim
    )

    return g.finish(
        color, 0.365 + grain * 0.085,
        height, 0.00030, 0.46
    )


def eye_material():
    g = Graph("Eye")
    u, v, spare = g.attribute("plume")

    radius = (u * u + v * v).sqrt()
    angle = g.math("ARCTAN2", v, u)

    iris_grain = g.noise(
        (angle * 3.8).sin() * 1.5,
        radius * 2.5, (angle * 5.0).sin(), 1.5
    )

    iris = g.mix(
        COL["iris"], COL["iris_light"],
        (0.20 + iris_grain * 0.69).clamp()
    )
    iris = g.mix(
        iris, COL["iris_dark"],
        g.smooth(radius, 0.69, 0.93) * 0.54
    )

    pupil = 1.0 - g.smooth(
        radius,
        S["eye"]["pupil"] - 0.036,
        S["eye"]["pupil"] + 0.030
    )
    rim = g.smooth(
        radius,
        S["eye"]["rim"] - 0.030,
        S["eye"]["rim"] + 0.054
    )

    color = g.mix(iris, COL["pupil"], pupil)
    color = g.mix(color, COL["eye_rim"], rim)
    shade = g.smooth(v - u * 0.34, -0.10, 0.42)
    color = g.mix(color, COL["eye_rim"], shade * 0.72)
    lid = g.smooth(v - u * 0.34, 0.40, 0.52)
    color = g.mix(color, COL["face_shadow"], lid)

    return g.finish(color, 0.115 + rim * 0.055)


def foot_material():
    g = Graph("Foot")
    sn, cs, distance = g.attribute("plume")
    x, y, z = g.attribute("rest_position_bird")

    variation = g.noise(x * 123.0, y * 103.0, z * 137.0, 1.7)
    band = (
        distance / 0.0068 + (variation - 0.5) * 0.36
    ).fract()

    fold = (
        1.0 - g.smooth(band, 0.035, 0.26)
    ) * g.smooth(abs(cs), 0.12, 0.86)

    color = g.mix(
        COL["foot"], COL["foot_light"],
        (variation * 0.73).clamp()
    )
    color = g.mix(color, COL["foot_dark"], fold * 0.43)

    height = 0.45 + (variation - 0.5) * 0.24 - fold * 0.28
    return g.finish(color, 0.59, height, 0.00031, 0.39)


def talon_material():
    g = Graph("Talon")
    sn, cs, distance = g.attribute("plume")

    grain = g.noise(sn * 2.7, cs * 2.7, distance * 38.0, 1.4)
    color = g.mix(
        COL["talon"], COL["talon_light"],
        (0.16 + grain * 0.46 + 0.10 * cs).clamp()
    )

    return g.finish(color, 0.315 + grain * 0.073)


def make_materials():
    factories = {
        "Body": body_material,
        "Thigh": thigh_material,
        "Tail": tail_material,
        "Wing": wing_material,
        "Primary": primary_material,
        "Bill": bill_material,
        "Eye": eye_material,
        "Foot": foot_material,
        "Talon": talon_material,
    }

    for name, factory in factories.items():
        MATERIALS[name] = factory()


def build_eagle():
    make_materials()

    bird = body()
    left = wing(1)
    right = wing(-1)

    for obj in (left, right):
        obj.parent = bird
        obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        obj.rotation_mode = 'XYZ'

    objects = (bird, left, right)
    total = 0
    bounds = []

    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        total += len(mesh.loop_triangles)

        detail = mesh.attributes.get("detail")
        if detail is None or detail.domain != 'FACE':
            raise RuntimeError("Missing face detail attribute")

        if detail.data_type != 'FLOAT':
            raise RuntimeError("Incorrect detail attribute type")

        if len(mesh.uv_layers):
            raise RuntimeError("Unexpected UV layer")

        if not all(p.loop_total == 3 for p in mesh.polygons):
            raise RuntimeError("Unexpected non-triangular face")

        if not mesh.materials:
            raise RuntimeError("Missing material")

        bounds.extend(
            tuple(vertex.co + obj.location)
            for vertex in mesh.vertices
        )

    if total > S["triangle_limit"]:
        raise RuntimeError(
            "BaldEagle exceeds triangle budget: " + str(total)
        )

    width = max(p[0] for p in bounds) - min(p[0] for p in bounds)
    length = max(p[1] for p in bounds) - min(p[1] for p in bounds)

    if abs(width - S["span"]) > 0.0005:
        raise RuntimeError("Unexpected wingspan")

    if abs(length - S["length"]) > 0.0005:
        raise RuntimeError("Unexpected body length")

    return objects


build_eagle()
