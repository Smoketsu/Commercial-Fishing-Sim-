import bpy
import bmesh
import mathutils
import math
import random


# All anatomical dimensions are in millimetres. Colours are 8-bit sRGB.
SPECIES = {
    "name": "ManxShearwater",
    "seed": 17291,
    "unit": 0.001,
    "shoulder": (30.0, -35.0, 14.0),
    "sitting_origin": (0.0, 0.0, -400.0),
    "sitting_head_offset": (22.0, 76.0),
    "colours": {
        "mantle": (30, 28, 27),
        "mantle_warm": (52, 46, 41),
        "feather_edge": (82, 73, 64),
        "cap": (26, 25, 25),
        "white": (229, 228, 222),
        "white_shadow": (199, 201, 198),
        "remiges": (33, 31, 30),
        "shaft": (67, 61, 55),
        "bill": (34, 34, 35),
        "bill_light": (55, 55, 54),
        "bill_seam": (20, 20, 21),
        "nostril": (15, 15, 16),
        "eye": (7, 6, 6),
        "iris": (22, 16, 12),
        "foot": (139, 112, 106),
        "foot_light": (170, 139, 129),
        "foot_dark": (78, 68, 66),
    },

    # Straight sections are (Y, half width, dorsal Z, ventral Z,
    # height of the black/white boundary).
    "head_start": (-139.0, 5.3),
    "head": [
        (-137.5,  5.7, 11.2,  -0.6, 4.7),
        (-135.0,  8.8, 14.1,  -3.0, 4.9),
        (-131.0, 11.9, 17.8,  -5.1, 5.1),
        (-126.0, 14.5, 20.5,  -6.9, 5.2),
        (-121.0, 16.3, 22.0,  -7.9, 5.15),
        (-118.0, 16.9, 22.5,  -8.35, 5.05),
        (-115.0, 17.2, 22.7,  -8.8, 4.95),
        (-110.0, 17.3, 22.5,  -9.5, 4.65),
    ],
    "neck": [
        (-105.0, 17.1, 21.9, -10.1, 4.45),
        (-100.0, 16.6, 20.7, -10.9, 3.95),
        ( -94.0, 16.3, 19.7, -12.1, 2.75),
        ( -88.0, 16.9, 19.8, -13.7, 1.5),
        ( -82.0, 18.5, 20.9, -16.1, 0.5),
        ( -76.0, 21.0, 22.9, -18.9, 0.0),
        ( -70.0, 23.9, 25.4, -21.5, 0.3),
        ( -64.0, 27.1, 28.0, -24.1, 0.8),
        ( -58.0, 30.0, 30.3, -26.7, 1.3),
    ],
    "trunk": [
        (-52.0, 32.6, 32.1, -29.0, 1.7),
        (-44.0, 35.2, 33.6, -31.7, 1.9),
        (-35.0, 36.6, 34.6, -33.6, 2.1),
        (-26.0, 37.4, 35.0, -34.7, 2.3),
        (-14.0, 37.9, 34.9, -35.0, 2.7),
        (  0.0, 38.0, 34.0, -34.8, 3.0),
        ( 15.0, 36.9, 32.6, -33.7, 3.3),
        ( 30.0, 35.0, 30.0, -31.3, 3.15),
        ( 45.0, 32.7, 26.7, -28.1, 2.8),
        ( 58.0, 30.4, 23.1, -24.6, 2.0),
        ( 70.0, 28.1, 19.8, -20.9, 1.3),
        ( 80.0, 26.0, 16.3, -17.0, 0.65),
        ( 89.0, 24.4, 12.9, -13.0, 0.25),
        ( 97.0, 23.1,  9.8,  -9.3, 0.0),
        (104.0, 22.2,  6.9,  -6.2, -0.35),
        (111.0, 21.8,  4.7,  -3.7, -0.8),
    ],
    "shoulder_swell": (2.9, -35.0, 23.0, 0.43, 0.38),
    "thigh": (73.0, 19.0, -0.48, 0.29, 13.5),
    "cheek": (-104.5, 5.9, 4.5, 3.0),
    "eye": {
        "y": -118.0,
        "z": 8.75,
        "radius": 2.55,
        "rise": 0.52,
        "rim_inset": 0.18,
        "segments": 10,
    },

    # Bill stations are (Y, half width, top, bottom, gape height).
    "bill": [
        (-132.0, 4.30, 9.6, 0.70, 4.05),
        (-135.5, 4.15, 9.4, 0.75, 3.97),
        (-139.0, 3.60, 8.9, 0.90, 3.85),
        (-143.0, 2.95, 7.7, 1.25, 3.75),
        (-148.0, 2.45, 6.9, 1.50, 3.65),
        (-153.0, 2.20, 6.6, 1.60, 3.55),
        (-158.0, 2.10, 6.65, 1.50, 3.40),
        (-162.0, 2.00, 6.75, 1.10, 3.1),
        (-165.0, 1.75, 6.3, 0.20, 2.4),
        (-167.5, 1.30, 4.9, -1.10, 1.1),
        (-169.1, 0.70, 2.9, -1.95, -0.3),
    ],
    "bill_end": (-170.0, -2.65),
    "bill_segments": 10,
    "tubes": [
        (-136.6, 1.35, 8.62, 0.90, 0.62),
        (-139.2, 1.30, 8.30, 0.95, 0.72),
        (-142.1, 1.20, 7.52, 0.80, 0.62),
        (-142.55, 1.18, 7.40, 0.48, 0.36),
    ],
    "tube_segments": 6,

    # Tail outline runs from the lateral feather to the centre and back.
    "tail": {
        "transition_y": 135.0,
        "transition_width": 26.1,
        "transition_z": -0.2,
        "transition_half_depth": 2.25,
        "width": 27.2,
        "z": -1.2,
        "edge_half_depth": 0.72,
        "arch": 1.55,
        "outline": [
            149.4, 154.8, 153.1, 159.7, 158.4,
            164.2, 162.6, 167.6, 166.4, 170.0,
            166.8, 168.0, 162.9, 164.7, 158.1,
            160.0, 153.4, 155.2, 149.7,
        ],
    },
    "feet": {
        "sections": [
            (72.0, 10.5, -16.1, 2.6, 2.8),
            (83.0, 11.1, -15.0, 3.3, 2.5),
            (94.0, 11.9, -12.8, 3.1, 2.0),
            (104.0, 12.8, -10.4, 5.5, 1.5),
        ],
        "tips_y": [113.0, 123.0, 117.0, 127.0, 117.8, 122.0, 112.5],
        "tips_x": [6.6, 8.1, 10.1, 12.8, 15.3, 17.4, 18.4],
        "tips_z": -8.1,
        "half_depth": 0.52,
    },

    # Sitting loft stations describe oblique cross sections:
    # dorsal Y,Z, ventral Y,Z, radius, boundary cosine, folded-wing weight.
    "sit_neck": [
        (-82.0, 97.4, -84.0, 65.3, 17.1, -0.16, 0.0),
        (-76.0, 94.6, -82.0, 63.5, 16.8, -0.13, 0.0),
        (-70.7, 90.3, -81.5, 61.0, 16.6, -0.06, 0.0),
        (-66.7, 85.3, -82.8, 57.8, 16.8,  0.04, 0.0),
        (-63.7, 80.0, -85.4, 53.8, 17.6,  0.15, 0.0),
        (-61.0, 74.6, -88.7, 49.4, 19.0,  0.25, 0.0),
        (-58.4, 69.0, -92.0, 44.2, 21.1,  0.36, 0.0),
        (-55.5, 63.7, -94.6, 38.5, 23.7,  0.48, 0.0),
        (-51.6, 59.0, -96.0, 32.6, 26.7,  0.57, 0.0),
        (-46.8, 55.1, -96.0, 25.8, 29.7,  0.62, 0.08),
    ],
    "sit_trunk": [
        (-41.0, 52.6, -94.0, 17.6, 32.8,  0.59, 0.22),
        (-34.0, 51.1, -90.0,  9.0, 35.5,  0.48, 0.46),
        (-25.0, 50.2, -83.5,  1.2, 38.0,  0.34, 0.72),
        (-15.0, 50.0, -74.0, -6.2, 39.8,  0.20, 0.90),
        ( -4.0, 50.1, -60.0,-13.2, 41.1,  0.08, 1.00),
        (  8.0, 50.0, -43.0,-19.8, 41.9, -0.015,1.00),
        ( 20.0, 49.5, -24.0,-23.5, 42.1, -0.075,1.00),
        ( 32.0, 48.3,  -3.0,-25.0, 41.7, -0.10, 1.00),
        ( 44.0, 46.9,  17.0,-24.1, 40.5, -0.10, 1.00),
        ( 56.0, 45.0,  35.0,-20.9, 38.9, -0.075,1.00),
        ( 66.0, 43.2,  51.0,-16.7, 36.5, -0.025,1.00),
        ( 76.0, 41.0,  65.0,-11.3, 33.4,  0.045,1.00),
        ( 85.0, 38.6,  77.0, -5.2, 30.5,  0.11, 0.96),
        ( 93.0, 35.8,  87.0,  1.5, 27.7,  0.16, 0.88),
        (100.0, 32.3,  97.0,  8.1, 24.8,  0.18, 0.72),
        (106.0, 29.2, 105.0, 14.8, 22.6,  0.14, 0.45),
        (112.0, 26.9, 112.0, 19.0, 21.4,  0.04, 0.25),
    ],
    "fold_bulge": 2.75,
    "sit_tail": {
        "transition_y": 134.0,
        "transition_width": 24.3,
        "transition_z": 24.3,
        "transition_half_depth": 2.2,
        "width": 24.8,
        "z": 25.8,
        "edge_half_depth": 0.7,
        "arch": 1.4,
        "length_scale": 0.88,
    },

    # The overlapping outer folds emerge gradually from the mantle.
    # Y, centre X, Z, lateral radius, dorsoventral radius, bank.
    "folded": [
        ( 46.0, 23.0, 31.2,  6.5, 4.2, 0.52),
        ( 60.0, 23.7, 32.0,  9.4, 5.3, 0.47),
        ( 74.0, 22.0, 32.4, 10.5, 5.3, 0.40),
        ( 88.0, 19.5, 32.9, 11.4, 4.9, 0.34),
        (102.0, 16.4, 33.0, 11.5, 4.1, 0.29),
        (116.0, 12.7, 33.5, 11.0, 3.5, 0.24),
        (130.0,  8.4, 34.6, 10.0, 2.9, 0.18),
        (144.0,  3.8, 36.0,  8.8, 2.35,0.13),
        (156.0, -0.7, 37.4,  6.9, 1.8, 0.08),
        (166.0, -4.2, 38.5,  4.2, 1.3, 0.04),
        (173.0, -6.4, 39.1,  1.9, 0.9, 0.02),
    ],
    "folded_tip": (177.0, -7.4, 39.4),
    "folded_overlap": 1.55,

    # Each wing station is a leading point, a trailing point, then
    # the fraction of the primary omitted at an inter-feather notch.
    "wing": [
        ( 10.0, -45.0,  10.0, -25.0, 0.0),
        ( 15.0, -57.0,  16.0, -10.0, 0.0),
        ( 23.0, -64.0,  23.0,   3.0, 0.0),
        ( 32.0, -67.5,  34.0,  10.5, 0.0),
        ( 45.0, -66.7,  49.0,  11.6, 0.0),
        ( 61.0, -63.8,  65.0,  13.3, 0.0),
        ( 78.0, -60.8,  81.0,  15.0, 0.0),
        ( 94.0, -59.0,  99.0,  15.2, 0.0),
        (110.0, -60.2, 116.0,  12.8, 0.0),
        (125.0, -63.1, 132.0,   8.6, 0.0),
        (139.0, -67.1, 149.0,   3.6, 0.0),
        (153.0, -70.8, 166.0,  -1.8, 0.0),
        (166.0, -73.0, 184.0,  -5.8, 0.0),
        (179.0, -73.8, 203.0,  -8.0, 0.0),
        (191.0, -73.9, 222.0,  -9.1, 0.0),
        (205.0, -73.5, 242.0, -10.1, 0.0),
        (220.0, -72.8, 263.0, -11.2, 0.0),
        (236.0, -71.6, 284.0, -12.0, 0.0),
        (252.0, -70.1, 306.0, -13.0, 0.0),
        (262.0, -69.1, 322.0, -13.9, 0.078),
        (274.0, -67.7, 338.0, -14.8, 0.0),
        (285.0, -66.0, 348.5, -15.7, 0.105),
        (297.0, -63.8, 360.0, -16.5, 0.0),
        (308.0, -61.5, 370.5, -17.4, 0.125),
        (320.0, -58.9, 380.0, -18.4, 0.0),
        (333.0, -55.8, 388.0, -19.4, 0.145),
        (346.0, -52.3, 396.0, -20.5, 0.0),
        (359.0, -48.4, 401.0, -21.5, 0.156),
        (372.0, -44.2, 405.0, -22.8, 0.0),
        (383.0, -40.3, 407.3, -24.0, 0.143),
        (395.0, -35.6, 409.0, -25.3, 0.0),
        (402.5, -32.0, 409.7, -26.3, 0.0),
        (407.0, -29.8, 409.93,-27.0, 0.0),
    ],
    "wing_root": (7.0, -35.0, 14.0),
    "wing_tip": (410.0, -27.8, 13.3),
    "wing_section": [
        (0.000,  0.00),
        (0.032,  0.63),
        (0.135,  0.98),
        (0.345,  0.91),
        (0.610,  0.63),
        (0.845,  0.36),
        (1.000,  0.20),
        (1.000, -0.20),
        (0.760, -0.39),
        (0.370, -0.73),
        (0.125, -0.94),
        (0.026, -0.55),
    ],
    "wing_half_depth": [
        (7.0, 0.0), (10.0, 3.2), (15.0, 5.0),
        (23.0, 5.7), (32.0, 5.4), (48.0, 4.9),
        (100.0, 4.7), (170.0, 4.45), (240.0, 4.0),
        (305.0, 3.35), (350.0, 2.65), (385.0, 1.9),
        (402.0, 1.25), (408.0, 0.60), (410.0, 0.0),
    ],
    "wing_height": [
        (7.0, 14.0), (32.0, 14.0), (95.0, 13.1),
        (170.0, 14.1), (255.0, 13.6), (330.0, 13.0),
        (410.0, 13.3),
    ],
    "wing_camber": 3.0,
    "wing_scallops": [
        0.55, 0.85, 0.68, 1.04, 0.81, 1.15, 0.76, 1.08,
        0.82, 1.23, 1.03, 1.43, 1.15, 1.62, 1.42,
    ],
    "wing_primary_start": 18,
    "wing_scallop_start": 3,
    "feathers": {
        "body_pitch": 9.8,
        "body_width": 8.0,
        "head_pitch": 5.1,
        "head_width": 4.2,
        "covert_rows": 5.7,
        "covert_width": 10.2,
        "leading_border": 3.5,
        "trailing_border": 4.7,
        "tip_begin": 299.0,
        "tip_end": 383.0,
        "body_bump": 0.00042,
        "wing_bump": 0.00036,
    },
    "segments": {
        "body": 16,
        "sitting": 24,
        "fold": 10,
        "foot": 6,
    },
}

S = SPECIES
random.seed(S["seed"])
PI = math.pi
TAU = 2.0 * PI
V = mathutils.Vector
MATERIALS = {}
OBJECTS = []


def clamp(x, lo=0.0, hi=1.0):
    return min(hi, max(lo, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, f):
    return a + f * (b - a)


def sample(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for p, q in zip(table, table[1:]):
        if x <= q[0]:
            return lerp(p[1], q[1], (x - p[0]) / (q[0] - p[0]))
    return table[-1][1]


def gaussian(x, centre, radius):
    return math.exp(-((x - centre) / radius) ** 2)


def srgb(rgb):
    def channel(c):
        a = c / 255.0
        return a / 12.92 if a <= 0.04045 else ((a + 0.055) / 1.055) ** 2.4
    return tuple(channel(c) for c in rgb) + (1.0,)


class MeshBuilder:
    """Closed component construction with point-domain feather coordinates."""

    def __init__(self, name, origin):
        self.name = name
        self.origin = V(origin)
        self.vertices = []
        self.faces = []
        self.flow = []
        self.pattern = []
        self.tract = []
        self.face_material = []
        self.details = []
        self.sharp = set()
        self.slots = []

    def vertex(self, p, flow=(0, 0, 0), pattern=(0, 0, 0), tract=(0, 0, 0)):
        i = len(self.vertices)
        self.vertices.append(tuple((V(p) - self.origin) * S["unit"]))
        self.flow.append(tuple(flow))
        self.pattern.append(tuple(pattern))
        self.tract.append(tuple(tract))
        return i

    def face(self, ids, mat, detail=0.2):
        ids = tuple(ids)
        if len(set(ids)) != len(ids):
            raise ValueError("Repeated vertex in a face")
        if mat not in self.slots:
            self.slots.append(mat)
        self.faces.append(ids)
        self.face_material.append(self.slots.index(mat))
        self.details.append(detail)

    def edge(self, a, b):
        self.sharp.add(tuple(sorted((a, b))))

    def ring_edge(self, ring):
        for a, b in zip(ring, ring[1:] + ring[:1]):
            self.edge(a, b)

    def join(self, a, b, mat, detail=0.2):
        # Walk the two perimeter parameterizations together. This also
        # handles the change in resolution at the breast and tail.
        n, m = len(a), len(b)
        i = j = 0
        while i < n or j < m:
            u = (i + 1) * m
            v = (j + 1) * n
            if u == v:
                self.face((a[i % n], a[(i + 1) % n],
                           b[(j + 1) % m], b[j % m]), mat, detail)
                i += 1
                j += 1
            elif u < v:
                self.face((a[i % n], a[(i + 1) % n], b[j % m]),
                          mat, detail)
                i += 1
            else:
                self.face((a[i % n], b[(j + 1) % m], b[j % m]),
                          mat, detail)
                j += 1

    def cap(self, ring, pole, mat, detail=0.2, start=False):
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            self.face((pole, b, a) if start else (pole, a, b),
                      mat, detail)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        for key in self.slots:
            mesh.materials.append(MATERIALS[key])

        # Recalculate each connected closed volume independently.
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bm.verts.ensure_lookup_table()

        detail_layer = bm.faces.layers.float.new("detail")
        flow_layer = bm.verts.layers.float_vector.new("feather_flow")
        pattern_layer = bm.verts.layers.float_vector.new("plumage")
        tract_layer = bm.verts.layers.float_vector.new("feather_tract")

        for i, vert in enumerate(bm.verts):
            vert[flow_layer] = self.flow[i]
            vert[pattern_layer] = self.pattern[i]
            vert[tract_layer] = self.tract[i]

        for i, face in enumerate(bm.faces):
            face.material_index = self.face_material[i]
            face[detail_layer] = self.details[i]
            face.smooth = True

        for edge in bm.edges:
            a, b = edge.verts
            edge.smooth = tuple(sorted((a.index, b.index))) not in self.sharp
            if not edge.is_manifold:
                bm.free()
                raise ValueError(self.name + " has an open or non-manifold edge")

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        # Explicit volume check avoids ambiguity on very thin vanes.
        seen = set()
        for seed_face in bm.faces:
            if seed_face in seen:
                continue
            stack = [seed_face]
            component = []
            seen.add(seed_face)
            while stack:
                f = stack.pop()
                component.append(f)
                for e in f.edges:
                    for other in e.link_faces:
                        if other not in seen:
                            seen.add(other)
                            stack.append(other)

            reference = component[0].verts[0].co.copy()
            volume6 = 0.0
            for f in component:
                p = f.verts[0].co - reference
                for k in range(1, len(f.verts) - 1):
                    q = f.verts[k].co - reference
                    r = f.verts[k + 1].co - reference
                    volume6 += p.dot(q.cross(r))
            if volume6 < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin * S["unit"]
        OBJECTS.append(obj)
        return obj


def add_tail(builder, previous, sitting_pose=False):
    base = S["tail"]
    cfg = S["sit_tail"] if sitting_pose else base
    outline = base["outline"]
    n = len(outline)
    middle = n // 2
    previous_ring = previous

    for row in range(2):
        upper, lower = [], []
        for i, end_y in enumerate(outline):
            u = (i - middle) / middle
            if row == 0:
                x = u * cfg["transition_width"]
                y = cfg["transition_y"]
                z = cfg["transition_z"]
                d = cfg["transition_half_depth"]
            else:
                x = u * cfg["width"]
                y = end_y
                if sitting_pose:
                    y = cfg["transition_y"] + (
                        end_y - base["transition_y"]
                    ) * cfg["length_scale"]
                z = cfg["z"]
                d = cfg["edge_half_depth"]

            z += cfg["arch"] * (1.0 - u * u)
            d *= 1.0 - 0.32 * abs(u) ** 4
            for sign, target in ((1, upper), (-1, lower)):
                target.append(builder.vertex(
                    (x, y, z + sign * d),
                    (y + 140.0, x, 0.0),
                    (15.0, y, 0.0),
                    ((i - middle) * 0.5 + 0.47, 0.68 + row * 0.32, 1.0)
                ))

        ring = upper[middle:] + lower[::-1] + upper[:middle]
        builder.join(previous_ring, ring, "body")
        previous_ring = ring

        if row == 1:
            for i in range(n - 1):
                builder.face((upper[i], upper[i + 1],
                              lower[i + 1], lower[i]), "body")
                builder.edge(upper[i], upper[i + 1])
                builder.edge(lower[i], lower[i + 1])
            builder.edge(upper[0], lower[0])
            builder.edge(upper[-1], lower[-1])


def make_body_surface(builder, sitting_pose):
    dy, dz = S["sitting_head_offset"] if sitting_pose else (0.0, 0.0)
    n = S["segments"]["body"]
    start_y, start_z = S["head_start"]
    pole = builder.vertex(
        (0.0, start_y + dy, start_z + dz),
        (0.0, 0.0, 1.0),
        (0.2, start_y, 0.0),
    )

    prev = None
    distance = 0.0
    last_centre = V((0.0, start_y + dy, start_z + dz))
    sections = []

    straight_sections = list(S["head"])
    if not sitting_pose:
        straight_sections += S["neck"] + S["trunk"]

    for y, r, top, bottom, border in straight_sections:
        sections.append((
            y + dy, top + dz, y + dy, bottom + dz, r,
            (border - (top + bottom) * 0.5) / ((top - bottom) * 0.5),
            0.0, n, y,
        ))

    if sitting_pose:
        for i, section in enumerate(S["sit_neck"]):
            sections.append((*section, n, -105.0 + i * 5.5))
        for i, section in enumerate(S["sit_trunk"]):
            sections.append((*section, S["segments"]["sitting"],
                             -48.0 + i * 10.0))

    for index, section in enumerate(sections):
        yt, zt, yb, zb, radius, border, fold, count, anatomical_y = section
        cy, cz = (yt + yb) * 0.5, (zt + zb) * 0.5
        hy, hz = (yt - yb) * 0.5, (zt - zb) * 0.5
        centre = V((0.0, cy, cz))
        distance += (centre - last_centre).length
        last_centre = centre
        cross_radius = math.sqrt(hy * hy + hz * hz)
        quiet = 1.0 - smooth(-108.0, -70.0, anatomical_y)
        ring = []

        for j in range(count):
            a = TAU * j / count
            si, co = math.sin(a), math.cos(a)
            y = cy + hy * co
            z = cz + hz * co
            r = radius

            if not sitting_pose:
                swell, sy, sw, sc, sh = S["shoulder_swell"]
                r += swell * gaussian(y, sy, sw) * gaussian(co, sc, sh)
            else:
                # A soft break in the contour at the lower covert edge.
                panel = smooth(border - 0.075, border + 0.23, co)
                r += S["fold_bulge"] * fold * panel * (
                    0.34 + 0.66 * gaussian(co, border + 0.23, 0.48)
                )

            x = si * r
            arc = min(a, TAU - a)
            transverse = arc * (0.62 * radius + 0.38 * cross_radius)
            if si < -1.0e-8:
                transverse += 1.7 * math.sin(a) ** 2

            # Linear signed distance keeps the face boundary independent
            # of the resolution used for the cross section.
            dark_distance = (co - border) * max(cross_radius, 8.0)
            if not sitting_pose:
                ty, tw, tc, tr, td = S["thigh"]
                dark_distance += (
                    td * gaussian(y, ty, tw) * gaussian(co, tc, tr)
                )
                if y > 94.0:
                    dark_distance = lerp(
                        dark_distance, 9.0,
                        smooth(96.0, 120.0, y) * smooth(-1.1, -0.2, co)
                    )

            if sitting_pose:
                wing_mask = fold * smooth(border - 0.04, border + 0.13, co)
                wing_mask *= 1.0 - smooth(0.78, 1.0, co)
                feather_number = (
                    0.10 * transverse + 0.018 * y
                    + 0.28 * math.sin(arc * 1.6)
                )
                feather_length = smooth(-45.0, 116.0, y)
            else:
                wing_mask = 0.0
                feather_number = 0.0
                feather_length = 0.0

            ring.append(builder.vertex(
                (x, y, z),
                (distance, transverse, quiet),
                (dark_distance, anatomical_y, fold),
                (feather_number, feather_length, wing_mask),
            ))

        if prev is None:
            builder.cap(ring, pole, "body", 0.45, start=True)
        else:
            face_detail = 0.45 if anatomical_y <= -105.0 else 0.2
            builder.join(prev, ring, "body", face_detail)
        prev = ring

    add_tail(builder, prev, sitting_pose)


def head_surface_x(y, z):
    """Evaluate the actual polygonal head section beneath the eye."""
    head = S["head"]
    low, high = head[0], head[-1]
    for a, b in zip(head, head[1:]):
        if a[0] <= y <= b[0]:
            low, high = a, b
            break
    f = clamp((y - low[0]) / (high[0] - low[0]))

    def section_x(p):
        _, radius, top, bottom, _ = p
        c = (top + bottom) * 0.5
        h = (top - bottom) * 0.5
        angle = math.acos(clamp((z - c) / h, -1.0, 1.0))
        step = TAU / S["segments"]["body"]
        a = math.floor(angle / step) * step
        b = a + step
        za, zb = c + h * math.cos(a), c + h * math.cos(b)
        t = clamp((z - za) / (zb - za))
        return radius * lerp(math.sin(a), math.sin(b), t)

    return lerp(section_x(low), section_x(high), f)


def add_eyes(builder, dy, dz):
    e = S["eye"]
    count = e["segments"]

    for side in (-1, 1):
        rings = []
        for fraction, offset in (
            (1.0, -e["rim_inset"]),
            (0.66, e["rise"] * 0.64),
        ):
            ring = []
            for i in range(count):
                a = TAU * i / count
                y = e["y"] + e["radius"] * fraction * math.cos(a)
                z = e["z"] + e["radius"] * fraction * math.sin(a)
                x = head_surface_x(y, z) + offset
                ring.append(builder.vertex(
                    (side * x, y + dy, z + dz),
                    (fraction * math.cos(a), fraction * math.sin(a), 0.0),
                    (fraction, 0.0, 0.0),
                ))
            rings.append(ring)

        cx = head_surface_x(e["y"], e["z"])
        back = builder.vertex(
            (side * (cx - 0.85), e["y"] + dy, e["z"] + dz),
            pattern=(1.0, 0.0, 0.0),
        )
        front = builder.vertex(
            (side * (cx + e["rise"]), e["y"] + dy, e["z"] + dz),
            pattern=(0.0, 0.0, 0.0),
        )
        builder.cap(rings[0], back, "eye", 1.0, start=True)
        builder.join(rings[0], rings[1], "eye", 1.0)
        builder.cap(rings[1], front, "eye", 1.0)
        builder.ring_edge(rings[0])


def add_bill(builder, dy, dz):
    n = S["bill_segments"]
    stations = S["bill"]
    prev = None

    for y, w, top, bottom, seam in stations:
        zc = (top + bottom) * 0.5
        depth = (top - bottom) * 0.5
        ring = []
        for j in range(n):
            a = TAU * j / n
            si, co = math.sin(a), math.cos(a)
            x = w * si * (1.0 - 0.08 * max(0.0, co))
            z = zc + depth * co
            ring.append(builder.vertex(
                (x, y + dy, z + dz),
                (-y, x, z),
                (z - seam, abs(si), co),
                (0.0, 0.0, 0.0),
            ))

        if prev is None:
            root = builder.vertex(
                (0.0, y + dy + 1.5, zc + dz),
                (-y, 0.0, zc),
                (0.0, 0.0, 0.0),
            )
            builder.cap(ring, root, "bill", 0.45, start=True)
        else:
            builder.join(prev, ring, "bill", 0.45)
        prev = ring

    end_y, end_z = S["bill_end"]
    tip = builder.vertex(
        (0.0, end_y + dy, end_z + dz),
        (-end_y, 0.0, end_z),
        (0.0, 0.0, -1.0),
    )
    builder.cap(prev, tip, "bill", 0.45)

    # The small nasal tubes have rounded lips and recessed dark ends.
    for side in (-1, 1):
        prev = None
        for k, (y, x, z, rx, rz) in enumerate(S["tubes"]):
            ring = []
            for j in range(S["tube_segments"]):
                a = TAU * j / S["tube_segments"]
                px = side * x + rx * math.sin(a)
                pz = z + rz * math.cos(a)
                ring.append(builder.vertex(
                    (px, y + dy, pz + dz),
                    (-y, px, pz),
                    (4.0, 0.0, 1.0),
                    (1.0 if k == 3 else 0.0, 1.0, 0.0),
                ))
            if prev is None:
                cap = builder.vertex(
                    (side * x, y + dy + 0.8, z + dz - 0.2),
                    pattern=(4.0, 0.0, 1.0),
                )
                builder.cap(ring, cap, "bill", 0.45, start=True)
            else:
                builder.join(prev, ring, "bill", 0.45)
            prev = ring

        y, x, z, _, _ = S["tubes"][-1]
        recess = builder.vertex(
            (side * x, y + dy + 0.52, z + dz),
            (-y, side * x, z),
            (4.0, 0.0, 1.0),
            (1.0, 1.0, 0.0),
        )
        builder.cap(prev, recess, "bill", 0.45)


def add_feet(builder):
    cfg = S["feet"]
    n = S["segments"]["foot"]

    for side in (-1, 1):
        previous = None
        for k, (y, cx, cz, w, h) in enumerate(cfg["sections"]):
            ring = []
            for j in range(n):
                a = TAU * j / n
                u = math.sin(a)
                ring.append(builder.vertex(
                    (side * (cx + w * u), y, cz + h * math.cos(a)),
                    (y, u * w, 0.0),
                    (k / 4.0, abs(u), 0.0),
                ))
            if previous is None:
                p = builder.vertex((side * cx, y - 3.0, cz + 1.5))
                builder.cap(ring, p, "foot", start=True)
            else:
                builder.join(previous, ring, "foot")
            previous = ring

        upper, lower = [], []
        for i, (x, y) in enumerate(zip(cfg["tips_x"], cfg["tips_y"])):
            z = cfg["tips_z"] + 0.22 * math.cos(i * PI)
            for sign, row in ((1, upper), (-1, lower)):
                row.append(builder.vertex(
                    (side * x, y, z + sign * cfg["half_depth"]),
                    (y, x, 0.0),
                    (1.0, float(i % 2), 0.0),
                ))

        ring = upper[3:] + lower[::-1] + upper[:3]
        builder.join(previous, ring, "foot")
        for j in range(len(upper) - 1):
            builder.face((upper[j], upper[j + 1],
                          lower[j + 1], lower[j]), "foot")
            builder.edge(upper[j], upper[j + 1])
            builder.edge(lower[j], lower[j + 1])


def body():
    builder = MeshBuilder(S["name"], (0.0, 0.0, 0.0))
    make_body_surface(builder, False)
    add_bill(builder, 0.0, 0.0)
    add_eyes(builder, 0.0, 0.0)
    add_feet(builder)
    return builder.finish()


def wing(side):
    shoulder = S["shoulder"]
    origin = (side * shoulder[0], shoulder[1], shoulder[2])
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    builder = MeshBuilder(name, origin)
    stations = S["wing"]
    profile = S["wing_section"]
    primary = S["wing_primary_start"]
    rings = []

    def feather_index(i):
        return float(i) if i <= primary else primary + (i - primary) * 0.5

    def wing_vertex(station, fraction, height, k, trim=0.0):
        lx, ly, tx, ty, cut = station
        t = fraction * (1.0 - cut)
        reach = t * (0.55 + 0.45 * t)
        x = lerp(lx, tx, reach)
        y = lerp(ly, ty, t) - trim
        chord = ty - ly
        thick = sample(S["wing_half_depth"], x)
        centre = sample(S["wing_height"], x)
        camber = S["wing_camber"] * clamp(chord / 65.0)
        camber *= smooth(7.0, 27.0, x)
        z = centre + camber * (math.sin(PI * t) - 0.48)
        z += thick * height
        if fraction > 0.99:
            z += 0.12 * math.sin(k * 2.52) * clamp(thick / 2.0)

        front_distance = t * chord
        rear_distance = max(0.0, (1.0 - fraction) * chord)
        return builder.vertex(
            (side * x, y, z),
            (x, t, k),
            (front_distance, rear_distance, height),
            (k, t, chord),
        )

    for i, st in enumerate(stations):
        ring = [
            wing_vertex(st, t, h, feather_index(i))
            for t, h in profile
        ]
        rings.append(ring)

    root = S["wing_root"]
    root_pole = builder.vertex(
        (side * root[0], root[1], root[2]),
        (root[0], 0.5, -0.4),
        (10.0, 10.0, 0.0),
        (-0.4, 0.5, 20.0),
    )
    builder.cap(rings[0], root_pole, "wing", start=True)

    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        scallop_i = i - S["wing_scallop_start"]
        use_mid = 0 <= scallop_i < len(S["wing_scallops"])

        for j in range(len(profile)):
            if use_mid and j in (5, 6, 7):
                continue
            h = (j + 1) % len(profile)
            builder.face((a[j], a[h], b[h], b[j]), "wing")

        if use_mid:
            st = tuple((p + q) * 0.5
                       for p, q in zip(stations[i], stations[i + 1]))
            k = (feather_index(i) + feather_index(i + 1)) * 0.5
            indentation = S["wing_scallops"][scallop_i]
            u = wing_vertex(st, 1.0, 0.20, k, indentation)
            l = wing_vertex(st, 1.0, -0.20, k, indentation)

            builder.face((a[5], a[6], u), "wing")
            builder.face((a[5], u, b[5]), "wing")
            builder.face((b[5], u, b[6]), "wing")

            builder.face((a[6], a[7], l, u), "wing")
            builder.face((u, l, b[7], b[6]), "wing")

            builder.face((a[7], a[8], l), "wing")
            builder.face((a[8], b[8], l), "wing")
            builder.face((b[8], b[7], l), "wing")

            builder.edge(a[6], u)
            builder.edge(u, b[6])
            builder.edge(a[7], l)
            builder.edge(l, b[7])
        else:
            builder.edge(a[6], b[6])
            builder.edge(a[7], b[7])

    tip = S["wing_tip"]
    last_k = feather_index(len(stations) - 1)
    pole = builder.vertex(
        (side * tip[0], tip[1], tip[2]),
        (tip[0], 0.60, last_k + 0.15),
        (0.0, 0.0, 0.0),
        (last_k + 0.15, 0.60, 1.0),
    )
    builder.cap(rings[-1], pole, "wing")
    builder.edge(rings[-1][6], pole)
    builder.edge(rings[-1][7], pole)
    return builder.finish()


def add_folded_primaries(builder, side):
    n = S["segments"]["fold"]
    prev = None
    for k, (y, cx, z, w, h, bank) in enumerate(S["folded"]):
        overlap = side * S["folded_overlap"] * smooth(103.0, 154.0, y)
        ring = []
        for j in range(n):
            a = TAU * j / n
            si, co = math.sin(a), math.cos(a)
            ox = w * si
            px = side * (cx + ox)
            pz = z + h * co - bank * ox + overlap
            # Lateral edges of the vanes curl down toward the flank.
            pz -= 0.38 * si * si * smooth(55.0, 100.0, y)
            f = (si + 1.0) * 0.5
            shaft = 3.6 * f + 0.15 * math.sin(a) + 0.0025 * y
            extension = smooth(40.0, 178.0, y)
            ring.append(builder.vertex(
                (px, y, pz),
                (y + 145.0, f * 27.0, 0.0),
                (18.0, y, 1.0),
                (shaft, 0.47 + extension * 0.53, 1.0),
            ))

        if prev is None:
            p = builder.vertex(
                (side * cx, y - 7.0, z - 1.5),
                (y + 138.0, 12.0, 0.0),
                (18.0, y, 1.0),
                (1.8, 0.34, 1.0),
            )
            builder.cap(ring, p, "body", start=True)
        else:
            builder.join(prev, ring, "body")
        prev = ring

    y, cx, z = S["folded_tip"]
    tip = builder.vertex(
        (side * cx, y, z + side * S["folded_overlap"]),
        (y + 145.0, 12.0, 0.0),
        (18.0, y, 1.0),
        (1.85, 1.0, 1.0),
    )
    builder.cap(prev, tip, "body")


def sitting():
    # Construct in waterline-local coordinates, then separate the finished
    # mesh for baking without changing its anatomical point attributes.
    builder = MeshBuilder("Move_Sitting", (0.0, 0.0, 0.0))
    make_body_surface(builder, True)
    dy, dz = S["sitting_head_offset"]
    add_bill(builder, dy, dz)
    add_eyes(builder, dy, dz)
    add_folded_primaries(builder, 1)
    add_folded_primaries(builder, -1)
    obj = builder.finish()
    obj.location = V(S["sitting_origin"]) * S["unit"]
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ----------------------------------------------------------------------
# Materials. All spatial inputs come from the anatomical point attributes.
# The small node construction helpers keep the feather equations readable.
# ----------------------------------------------------------------------

class Shader:
    def __init__(self, name, colour):
        self.mat = bpy.data.materials.new(S["name"] + "_" + name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = srgb(S["colours"][colour])
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.links = self.tree.links
        self.columns = {}
        self.depth = {}
        self.bsdf = self.nodes.new("ShaderNodeBsdfPrincipled")
        self.bsdf.location = (600, 0)
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.bsdf.inputs["Roughness"].default_value = 0.8
        self.output = self.nodes.new("ShaderNodeOutputMaterial")
        self.output.location = (920, 0)
        self.links.new(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def node(self, kind, args=(), label=""):
        n = self.nodes.new(kind)
        d = 0
        for value in args:
            if isinstance(value, bpy.types.NodeSocket):
                d = max(d, self.depth.get(value.node.as_pointer(), 0) + 1)
        self.depth[n.as_pointer()] = d
        r = self.columns.get(d, 0)
        self.columns[d] = r + 1
        n.location = (d * 200 - 3600, 600 - r * 190)
        if label:
            n.label = label
        return n

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", label=name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        xyz = self.node("ShaderNodeSeparateXYZ", (n.outputs["Vector"],))
        self.put(xyz.inputs[0], n.outputs["Vector"])
        return tuple(xyz.outputs[i] for i in range(3))

    def xyz(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ", (x, y, z))
        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def op(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath", (a, b, c))
        n.operation = operation
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def div(self, a, b):
        return self.op('DIVIDE', a, b)

    def abs(self, a):
        return self.op('ABSOLUTE', a)

    def floor(self, a):
        return self.op('FLOOR', a)

    def fract(self, a):
        return self.op('FRACT', a)

    def sin(self, a):
        return self.op('SINE', a)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def saturate(self, a):
        return self.minimum(1.0, self.maximum(0.0, a))

    def invert(self, a):
        return self.sub(1.0, a)

    def mix(self, f, a, b):
        return self.add(a, self.mul(f, self.sub(b, a)))

    def smooth(self, a, b, x):
        n = self.node("ShaderNodeMapRange", (a, b, x))
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        for i, value in enumerate((x, a, b, 0.0, 1.0)):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.55):
        vector = self.xyz(x, y, z)
        n = self.node("ShaderNodeTexNoise", (vector,))
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], vector)
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        return n.outputs["Fac"]

    def white(self, x, y, z):
        vector = self.xyz(x, y, z)
        n = self.node("ShaderNodeTexWhiteNoise", (vector,))
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], vector)
        return n.outputs["Value"]

    def colour(self, key):
        return srgb(S["colours"][key])

    def mix_colour(self, factor, a, b):
        n = self.node("ShaderNodeMixRGB", (factor, a, b))
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def finish(self, colour, roughness, height=None, distance=0.0, strength=0.0):
        self.put(self.bsdf.inputs["Base Color"], colour)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        if height is not None:
            bump = self.node("ShaderNodeBump", (height,), "Feather relief")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.put(bump.inputs["Height"], height)
            self.put(self.bsdf.inputs["Normal"], bump.outputs["Normal"])

        right = max(n.location.x for n in self.nodes if n != self.output)
        self.bsdf.location = (right + 280, 0)
        self.output.location = (right + 600, 0)
        return self.mat


def feather_field(g, longitudinal, transverse, seed):
    # Two successive rows are evaluated at each shading point. The rounded
    # end of the nearer feather occludes the feather beneath it.
    warp = g.noise(g.mul(longitudinal, 0.39),
                   g.mul(transverse, 0.45), seed, 2.0)
    warp2 = g.noise(g.mul(longitudinal, 0.58),
                    g.mul(transverse, 0.30), seed + 7.1, 2.0)
    u = g.add(longitudinal, g.mul(g.sub(warp, 0.5), 0.61))
    v = g.add(transverse, g.mul(g.sub(warp2, 0.5), 0.82))
    row = g.floor(u)
    progress = g.fract(u)

    def cell(r):
        stagger = g.white(r, seed + 1.8, 3.7)
        offset = g.add(v, g.add(g.mul(r, 0.473),
                                g.mul(stagger, 0.43)))
        column = g.floor(offset)
        lateral = g.sub(g.fract(offset), 0.5)
        tone = g.white(column, r, seed)
        length = g.white(column, r, seed + 11.3)
        curve = g.mul(lateral, lateral)
        tip = g.sub(g.add(0.70, g.mul(length, 0.20)),
                    g.mul(curve, 1.17))
        side_fade = g.smooth(0.31, 0.50, g.abs(lateral))
        tone = g.mix(side_fade, tone, 0.5)
        return tip, tone, lateral

    tip0, tone0, lateral0 = cell(row)
    tip1, tone1, lateral1 = cell(g.add(row, 1.0))
    distance0 = g.sub(tip0, progress)
    distance1 = g.add(g.sub(tip1, progress), 1.0)
    visible = g.smooth(-0.055, 0.065, distance0)
    tone = g.mix(visible, tone1, tone0)
    local = g.mix(visible, lateral1, lateral0)
    dist = g.mix(visible, distance1, distance0)

    # Pale keratin at the lip, a much softer shadow immediately beyond it.
    lip = g.mul(g.smooth(-0.055, 0.025, distance0),
                g.invert(g.smooth(0.025, 0.18, distance0)))
    shadow = g.mul(g.smooth(-0.24, -0.075, distance0),
                   g.invert(g.smooth(-0.075, 0.035, distance0)))
    lip = g.mul(lip, g.add(0.50, g.mul(tone0, 0.50)))
    shadow = g.mul(shadow, g.add(0.58, g.mul(tone0, 0.42)))

    # Oblique, softly converging barbs follow the feather's own axis.
    grain_x = g.add(g.mul(v, 4.2), g.mul(g.abs(local), 1.45))
    grain_y = g.add(g.mul(u, 1.05), g.mul(g.abs(local), 0.66))
    grain = g.noise(grain_x, grain_y, seed + 19.0, 1.4, 0.46)

    relief = g.add(
        g.mul(g.invert(g.smooth(0.0, 0.92, dist)), 0.30),
        g.add(g.mul(tone, 0.11), g.mul(grain, 0.16)),
    )
    relief = g.add(relief, g.sub(g.mul(lip, 0.34), g.mul(shadow, 0.18)))
    return tone, lip, shadow, grain, relief


def flight_feather_field(g, k, along, seed):
    # k is a continuous feather number. Integer values coincide with
    # feather tips and half-integers with the overlapping vane margins.
    sweep = g.mul(g.sin(g.mul(along, PI)), 0.085)
    drift = g.mul(g.sub(g.noise(g.mul(k, 0.33),
                                 g.mul(along, 1.6), seed), 0.5), 0.10)
    coord = g.add(k, g.add(sweep, drift))
    central = g.sub(g.fract(g.add(coord, 0.5)), 0.5)
    index = g.floor(g.add(coord, 0.5))
    lateral = g.abs(central)
    individuality = g.white(index, seed, 5.4)
    shaft_width = g.mix(along, 0.069, 0.035)
    shaft = g.invert(g.smooth(g.mul(shaft_width, 0.38),
                              shaft_width, lateral))
    shaft = g.mul(shaft, g.invert(g.smooth(0.83, 1.0, along)))
    shadow = g.smooth(0.32, 0.495, central)
    lip = g.invert(g.smooth(-0.49, -0.38, central))
    barbs = g.noise(
        g.add(g.mul(along, 24.0), g.mul(lateral, 5.2)),
        g.mul(coord, 2.3), seed + 8.4, 1.4, 0.48
    )
    relief = g.add(
        g.mul(individuality, 0.10),
        g.add(g.mul(barbs, 0.15),
              g.sub(g.add(g.mul(shaft, 0.31), g.mul(lip, 0.12)),
                    g.mul(shadow, 0.23))),
    )
    return individuality, shaft, shadow, lip, barbs, relief


def plumage_colours(g, field, quiet):
    tone, lip, shadow, grain, relief = field
    amplitude = g.mix(quiet, 1.0, 0.33)
    variation = g.add(
        g.mul(tone, 0.34),
        g.mul(g.sub(grain, 0.5), 0.24),
    )
    dark = g.mix_colour(g.saturate(g.mul(variation, amplitude)),
                        g.colour("mantle"), g.colour("mantle_warm"))
    dark = g.mix_colour(g.mul(quiet, 0.66), dark, g.colour("cap"))
    dark = g.mix_colour(g.mul(g.mul(lip, amplitude), 0.46),
                        dark, g.colour("feather_edge"))
    dark = g.mix_colour(g.mul(g.mul(shadow, amplitude), 0.60),
                        dark, g.colour("cap"))

    white_factor = g.add(
        0.055,
        g.add(g.mul(g.invert(tone), 0.10),
              g.add(g.mul(g.invert(grain), 0.075),
                    g.mul(shadow, 0.23))),
    )
    white = g.mix_colour(g.mul(white_factor, g.mix(quiet, 1.0, 0.74)),
                         g.colour("white"), g.colour("white_shadow"))
    return dark, white, relief


def remige_colours(g, field):
    tone, shaft, shadow, lip, grain, relief = field
    dark = g.mix_colour(g.mul(tone, 0.35),
                        g.colour("remiges"), g.colour("mantle_warm"))
    dark = g.mix_colour(g.mul(shadow, 0.61), dark, g.colour("cap"))
    dark = g.mix_colour(g.mul(lip, 0.34), dark, g.colour("feather_edge"))
    dark = g.mix_colour(g.mul(shaft, 0.36), dark, g.colour("shaft"))
    dark = g.mix_colour(g.mul(g.invert(grain), 0.17),
                        dark, g.colour("mantle"))

    white = g.mix_colour(
        g.add(g.mul(shadow, 0.33),
              g.add(g.mul(g.invert(tone), 0.13), g.mul(grain, 0.09))),
        g.colour("white"), g.colour("white_shadow"),
    )
    white = g.mix_colour(g.mul(shaft, 0.48), white, g.colour("white"))
    return dark, white, relief


def feather_material():
    g = Shader("Plumage", "mantle")
    cfg = S["feathers"]
    length, arc, quiet = g.attribute("feather_flow")
    boundary, y, fold = g.attribute("plumage")
    k, extension, tract = g.attribute("feather_tract")

    # Changing local pitch without compressing the rows at the nape.
    longitudinal = g.add(
        g.div(length, cfg["body_pitch"]),
        g.mul(g.minimum(length, 43.0),
              1.0 / cfg["head_pitch"] - 1.0 / cfg["body_pitch"]),
    )
    transverse = g.div(arc, g.mix(quiet, cfg["body_width"],
                                 cfg["head_width"]))
    longitudinal = g.add(
        longitudinal, g.mul(g.sin(g.mul(transverse, 0.7)), 0.16)
    )

    field = feather_field(g, longitudinal, transverse, 3.71)
    dark, white, height = plumage_colours(g, field, quiet)

    variation = g.noise(g.mul(length, 0.23), g.mul(arc, 0.31), 4.23, 2.0)
    fine = g.noise(g.mul(length, 0.46), g.mul(arc, 0.56), 19.2, 1.5)
    cy, cw, rise, depth = S["cheek"]

    # The pale crescent rises into the rear of the auricular patch.
    cheek_x = g.div(g.sub(y, cy), cw)
    cheek_shape = g.invert(g.smooth(0.08, 1.18, g.abs(cheek_x)))
    crescent = g.mul(cheek_shape, rise)
    cheek_band = g.invert(g.smooth(
        depth, depth + 4.5, g.abs(g.sub(boundary, 2.5))
    ))
    crescent = g.mul(crescent, cheek_band)
    cheek_zone = g.mul(
        g.smooth(-121.0, -110.0, y),
        g.invert(g.smooth(-99.0, -87.0, y)),
    )
    irregular = g.add(
        g.mul(g.sub(variation, 0.5), 2.7),
        g.mul(g.sub(fine, 0.5), g.add(0.80, g.mul(cheek_zone, 3.2))),
    )
    irregular = g.add(irregular, g.mul(g.sub(field[0], 0.5), 0.85))
    border = g.add(g.sub(boundary, crescent), irregular)
    softness = g.add(0.75, g.mul(cheek_zone, 1.32))
    is_dark = g.smooth(g.mul(softness, -1.0), softness, border)

    # The same coordinate field becomes elongated remiges on the tail
    # and the posterior part of the folded wing.
    remiges = flight_feather_field(g, k, extension, 8.25)
    rem_dark, rem_white, rem_height = remige_colours(g, remiges)
    rem_weight = g.mul(tract, g.smooth(0.25, 0.65, extension))
    dark = g.mix_colour(rem_weight, dark, rem_dark)
    white = g.mix_colour(g.mul(rem_weight, 0.46), white, rem_white)
    height = g.mix(rem_weight, height, rem_height)

    colour = g.mix_colour(is_dark, white, dark)
    roughness = g.add(0.765, g.mul(field[3], 0.105))
    roughness = g.sub(roughness, g.mul(rem_weight, 0.035))
    height = g.mul(height, g.mix(quiet, 1.0, 0.43))
    height = g.mul(height, g.mix(is_dark, 0.65, 1.0))
    return g.finish(colour, roughness, height, cfg["body_bump"], 0.37)


def wing_material():
    g = Shader("FlightFeathers", "mantle")
    cfg = S["feathers"]
    span, t, k = g.attribute("feather_flow")
    front, rear, surface = g.attribute("plumage")
    _, _, chord = g.attribute("feather_tract")

    covert_length = g.add(g.mul(t, cfg["covert_rows"]),
                          g.mul(g.sin(g.mul(k, 0.63)), 0.13))
    covert_width = g.add(g.div(span, cfg["covert_width"]),
                         g.mul(t, 0.47))
    covert = feather_field(g, covert_length, covert_width, 12.85)
    c_dark, c_white, c_height = plumage_colours(g, covert, 0.16)

    flight = flight_feather_field(g, k, t, 24.3)
    f_dark, f_white, f_height = remige_colours(g, flight)
    mottling = g.noise(g.mul(k, 0.66), g.mul(t, 3.6), 6.7, 2.0)
    hand = g.smooth(154.0, 270.0, span)
    covert_end = g.sub(0.57, g.mul(hand, 0.18))
    covert_end = g.add(
        covert_end,
        g.add(g.mul(g.sub(mottling, 0.5), 0.15),
              g.mul(g.sub(covert[0], 0.5), 0.06)),
    )
    remige = g.smooth(g.sub(covert_end, 0.035),
                      g.add(covert_end, 0.045), t)
    dark = g.mix_colour(remige, c_dark, f_dark)
    white = g.mix_colour(remige, c_white, f_white)
    height = g.mix(remige, c_height, f_height)

    # Distances in millimetres keep the underside border narrow on the
    # arm, with the dark primary tips expanding toward the outer hand.
    edge_noise = g.noise(g.mul(k, 1.21), g.mul(t, 7.1), 11.3, 1.6)
    offset = g.add(g.mul(g.sub(edge_noise, 0.5), 2.25),
                   g.mul(g.sub(flight[0], 0.5), 1.6))
    tip = g.smooth(cfg["tip_begin"], cfg["tip_end"], span)
    leading_width = g.add(cfg["leading_border"],
                          g.add(g.mul(hand, 1.35), g.mul(tip, 4.6)))
    trailing_width = g.add(
        cfg["trailing_border"],
        g.add(g.mul(hand, 2.5),
              g.mul(tip, g.mul(chord, 0.56))),
    )
    leading = g.invert(g.smooth(
        -0.95, 1.0, g.add(g.sub(front, leading_width), offset)
    ))
    trailing = g.invert(g.smooth(
        -1.10, 1.20, g.add(g.sub(rear, trailing_width), offset)
    ))
    terminal = g.smooth(
        g.add(cfg["tip_end"] - 9.0, g.mul(offset, 2.5)),
        cfg["tip_end"] + 1.0, span,
    )
    margin = g.maximum(g.maximum(leading, trailing), terminal)
    above = g.smooth(-0.17, 0.025, surface)
    dark_mask = g.maximum(above, margin)
    colour = g.mix_colour(dark_mask, white, dark)
    roughness = g.sub(g.add(0.77, g.mul(covert[3], 0.085)),
                      g.mul(remige, 0.046))
    return g.finish(colour, roughness, height, cfg["wing_bump"], 0.39)


def bill_material():
    g = Shader("Bill", "bill")
    length, lateral, vertical = g.attribute("feather_flow")
    gape, side, up = g.attribute("plumage")
    nostril, tube, _ = g.attribute("feather_tract")
    grain = g.noise(g.mul(length, 0.14), g.mul(lateral, 0.68),
                    g.mul(vertical, 0.70), 1.8, 0.48)
    tone = g.add(g.mul(grain, 0.27),
                 g.mul(g.smooth(-0.4, 0.95, up), 0.23))
    colour = g.mix_colour(tone, g.colour("bill"), g.colour("bill_light"))

    # The gape is entirely a colour transition.
    seam = g.invert(g.smooth(0.16, 0.65, g.abs(gape)))
    seam = g.mul(seam, g.smooth(0.62, 0.91, side))
    seam = g.mul(seam, g.invert(g.smooth(165.0, 169.7, length)))
    seam = g.mul(seam, g.invert(tube))
    colour = g.mix_colour(g.mul(seam, 0.78), colour, g.colour("bill_seam"))
    colour = g.mix_colour(g.smooth(0.38, 0.93, nostril),
                          colour, g.colour("nostril"))
    roughness = g.add(0.60, g.mul(grain, 0.14))
    return g.finish(colour, roughness, grain, 0.000055, 0.12)


def eye_material():
    g = Shader("Eyes", "eye")
    radius, _, _ = g.attribute("plumage")
    iris = g.mul(g.smooth(0.46, 0.71, radius),
                 g.invert(g.smooth(0.81, 0.99, radius)))
    colour = g.mix_colour(g.mul(iris, 0.60),
                          g.colour("eye"), g.colour("iris"))
    # a small wet shine high in front; forward is minus along
    along, up, _ = g.attribute("feather_flow")
    dx, dz = g.div(g.add(along, 0.26), 0.21), g.div(g.sub(up, 0.36), 0.17)
    shine = g.invert(g.smooth(0.45, 1.15, g.add(g.mul(dx, dx), g.mul(dz, dz))))
    colour = g.mix_colour(g.mul(shine, 0.80), colour, g.colour("white"))
    return g.finish(colour, 0.09)


def foot_material():
    g = Shader("TuckedFeet", "foot")
    length, across, _ = g.attribute("feather_flow")
    end, toe, _ = g.attribute("plumage")
    skin = g.noise(g.mul(length, 0.33), g.mul(across, 0.50),
                   4.7, 1.8, 0.55)
    colour = g.mix_colour(g.add(g.mul(skin, 0.42), g.mul(toe, 0.16)),
                          g.colour("foot"), g.colour("foot_light"))
    colour = g.mix_colour(
        g.mul(g.smooth(0.75, 1.0, end), g.mul(toe, 0.49)),
        colour, g.colour("foot_dark"),
    )
    return g.finish(colour, 0.64, skin, 0.00009, 0.15)


def build():
    MATERIALS["body"] = feather_material()
    MATERIALS["wing"] = wing_material()
    MATERIALS["bill"] = bill_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["foot"] = foot_material()

    main = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    # Parenting preserves the anatomical shoulder origins and the
    # separate waterline origin. The parent has an identity transform.
    for obj in (left, right, floating):
        obj.parent = main
        obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        obj.rotation_mode = 'XYZ'

    triangles = 0
    for obj in OBJECTS:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        detail = mesh.attributes.get("detail")
        if detail is None or detail.domain != 'FACE' or detail.data_type != 'FLOAT':
            raise RuntimeError("Missing face detail on " + obj.name)
        if len(mesh.uv_layers) != 0:
            raise RuntimeError("Unexpected UV coordinates on " + obj.name)
        if not mesh.materials:
            raise RuntimeError("Missing material on " + obj.name)

    if len(OBJECTS) != 4:
        raise RuntimeError("The bird requires exactly four meshes")
    if triangles > 6000:
        raise RuntimeError("Triangle budget exceeded: " + str(triangles))


build()


# Folded wings: a closed shell on each side of the sitting bird that hugs its back, so that the wing has a real edge and tip.
# Colour and feathers carry on from the body below it, as every attribute is taken from the skin there.
def folded_wing_shells(stations, lift, force=None):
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
                if force:                                        # the whole wing keeps the wing's colour
                    name, channel, value = force
                    data[name] = tuple(value if c == channel else k for c, k in enumerate(data[name]))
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


folded_wing_shells([(-0.05, 50, 66, 0.25), (-0.0448, 34, 82, 0.6), (-0.0367, 25, 92, 0.85), (-0.0248, 20, 98, 1), (-0.01, 18, 100, 1.05), (0.0062, 17, 99, 1.05), (0.0225, 16, 96, 1), (0.0388, 15, 91, 0.95), (0.0551, 14, 83, 0.88), (0.0699, 13, 72, 0.8), (0.0832, 12, 58, 0.7), (0.0921, 11, 42, 0.6), (0.098, 10, 26, 0.5)], .0036, ('plumage', 0, 12.0))
