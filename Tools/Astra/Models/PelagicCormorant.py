import bpy
import bmesh
import mathutils
import math
import random

# All anatomical dimensions and feather coordinates are in millimetres.
# Mesh data is converted to metres when the objects are created.
SPECIES = {
    "name": "PelagicCormorant",
    "seed": 418207,
    "scale": 0.00085,
    "shoulder": (55.0, -35.0, 30.0),
    "sitting_origin": (0.0, 0.0, -850.0),
    "flight_head": (-340.0, 43.0, 0.0),
    "sitting_head": (-235.0, 272.0, -20.0),

    # Colours are specified in sRGB.
    "colors": {
        "black": (30, 28, 27),
        "deep": (22, 23, 23),
        "body": (24, 28, 28),
        "body_light": (34, 43, 41),
        "green": (23, 37, 33),
        "head": (26, 26, 38),
        "neck": (34, 25, 43),
        "bronze": (33, 39, 38),
        "bronze_light": (44, 54, 50),
        "bronze_dark": (31, 27, 36),
        "border": (17, 18, 21),
        "flight": (29, 31, 31),
        "flight_light": (41, 44, 43),
        "flight_edge": (44, 46, 44),
        "under": (31, 31, 31),
        "under_flight": (39, 39, 39),
        "shaft": (65, 63, 57),
        "tail": (27, 30, 30),
        "feet": (26, 26, 27),
        "feet_light": (40, 38, 37),
        "tuft": (25, 28, 27),
        "bill": (48, 49, 48),
        "bill_light": (72, 73, 69),
        "bill_tip": (32, 33, 33),
        "horn": (84, 78, 66),
        "horn_light": (112, 104, 86),
        "gape": (50, 40, 31),
        "skin": (142, 40, 34),
        "skin_light": (170, 62, 48),
        "skin_dark": (98, 24, 24),
        "eye_rim": (23, 34, 32),
        "iris": (44, 104, 74),
        "iris_light": (74, 138, 98),
        "iris_dark": (26, 64, 48),
        "pupil": (12, 17, 17),
    },

    # Upper and lower longitudinal positions, heights and half-width.
    # The foremost rings turn around the downcurved tip of the maxilla.
    "bill": [
        (-60.00, -6.30, -58.60, -7.65, 0.63),
        (-59.80, -1.80, -56.40, -4.86, 1.48),
        (-58.10, 2.61, -53.50, -3.24, 2.26),
        (-54.00, 4.00, -49.50, -3.85, 2.89),
        (-43.00, 4.51, -43.00, -4.29, 3.26),
        (-25.00, 4.74, -25.00, -4.44, 3.74),
        (-9.00, 5.11, -9.00, -4.96, 4.59),
    ],

    # Longitudinal position, crown, throat, half-width.
    "head": [
        (-2.00, 6.00, -6.72, 6.32),
        (4.00, 9.31, -10.37, 9.84),
        (11.00, 14.04, -13.57, 14.39),
        (18.00, 17.15, -15.63, 17.89),
        (24.00, 18.72, -16.86, 19.80),
        (31.00, 18.99, -17.20, 20.50),
        (39.00, 18.63, -17.11, 20.42),
        (48.00, 17.01, -16.60, 19.18),
    ],
    "head_flatness": 0.80,
    "eye": (19.6, 5.4, 4.75),
    "eye_segments": 12,
    "eye_profile": (
        (1.0, -0.40),
        (0.795, 0.38),
    ),
    "eye_centre_height": 0.88,
    "eye_back": 2.6,
    "pupil_radius": 0.415,
    "iris_radius": 0.825,
    "face": {
        "skin_start": -3.7,
        "skin_top": 6.4,
        "skin_back": 18.5,
        "skin_throat": 19.0,
        "gape_end": 18.0,
        "gape_height": -0.60,
        "gape_width": 0.82,
        "hook_start": -49.0,
    },

    # Tuft centre in local head space, transverse and vertical radii.
    "tuft": [
        (15.4, 30.5, 12.2, 2.25, 1.55),
        (19.8, 40.5, 14.3, 2.10, 1.25),
        (22.2, 51.0, 15.4, 1.45, 0.86),
        (23.0, 62.5, 15.9, 0.30, 0.23),
    ],

    # Flying neck and torso sections.
    # Y, centre Z, half-width, vertical radius, dorsal mantle strength.
    "flight_neck": [
        (-282.00, 39.20, 17.30, 15.79, 0.00),
        (-270.00, 35.00, 16.30, 15.12, 0.00),
        (-256.00, 29.40, 15.54, 14.36, 0.00),
        (-242.00, 23.40, 15.04, 14.03, 0.00),
        (-228.00, 17.00, 14.87, 13.86, 0.00),
        (-214.00, 10.80, 15.04, 14.20, 0.00),
        (-200.00, 5.20, 15.54, 14.70, 0.00),
        (-186.00, 0.40, 16.21, 15.12, 0.00),
        (-172.00, -3.40, 16.88, 15.79, 0.00),
        (-158.00, -5.70, 17.64, 16.63, 0.00),
        (-144.00, -6.20, 18.63, 17.95, 0.00),
        (-130.00, -4.70, 20.43, 19.83, 0.00),
        (-116.00, -1.80, 23.00, 23.00, 0.00),
        (-102.00, 2.00, 27.25, 27.60, 0.00),
        (-88.00, 5.60, 33.90, 33.99, 0.05),
    ],
    "flight_body": [
        (-74.00, 8.00, 43.52, 42.32, 0.16),
        (-60.00, 10.00, 53.66, 50.32, 0.44),
        (-46.00, 11.40, 61.66, 55.20, 0.76),
        (-32.00, 11.50, 66.22, 57.96, 0.94),
        (-16.00, 10.90, 67.89, 60.08, 1.00),
        (2.00, 9.00, 68.08, 61.64, 1.00),
        (24.00, 6.70, 66.96, 62.56, 1.00),
        (50.00, 4.60, 65.56, 62.10, 1.00),
        (77.00, 3.00, 63.89, 60.26, 1.00),
        (104.00, 2.20, 60.45, 56.49, 1.00),
        (131.00, 1.70, 55.34, 50.60, 1.00),
        (158.00, 1.40, 49.29, 43.79, 1.00),
        (183.00, 1.20, 43.06, 36.43, 0.96),
        (205.00, 0.50, 37.39, 28.70, 0.87),
        (224.00, -0.40, 33.95, 21.16, 0.76),
        (242.00, -1.40, 31.81, 13.98, 0.58),
        (261.00, -2.30, 30.88, 7.36, 0.26),
    ],

    # Sitting neck. Dorsal rail Y/Z, ventral rail Y/Z, half-width.
    "sitting_neck": [
        (-173.20, 264.44, -185.80, 237.56, 17.14),
        (-162.60, 257.60, -179.40, 232.40, 16.04),
        (-155.00, 247.92, -176.00, 226.08, 15.29),
        (-150.32, 236.24, -174.68, 217.76, 14.95),
        (-149.48, 224.40, -175.52, 207.60, 14.95),
        (-151.56, 211.64, -178.44, 197.36, 15.12),
        (-154.72, 199.64, -183.28, 185.36, 15.46),
        (-158.80, 187.64, -188.20, 173.36, 15.79),
        (-162.88, 175.64, -193.12, 161.36, 16.21),
        (-166.96, 163.64, -198.04, 149.36, 16.63),
        (-169.20, 151.64, -202.80, 137.36, 17.22),
        (-171.36, 139.56, -206.64, 124.44, 17.98),
        (-172.60, 127.40, -210.40, 110.60, 18.98),
        (-172.84, 115.16, -213.16, 95.84, 20.16),
        (-172.16, 102.84, -215.84, 80.16, 21.84),
        (-170.15, 90.63, -217.85, 63.37, 24.53),
        (-166.85, 78.63, -219.15, 46.37, 28.07),
        (-162.52, 67.64, -219.48, 29.36, 32.75),
    ],

    # Dorsal and ventral rails, width, mantle, folded-wing fullness.
    "sitting_body": [
        (-153.00, 59.17, -220.00, 8.55, 38.87, 0.02, 0.00),
        (-145.00, 52.38, -214.00, -9.50, 44.18, 0.12, 0.03),
        (-135.00, 47.53, -205.00, -25.65, 49.48, 0.35, 0.15),
        (-123.00, 43.65, -194.00, -40.85, 54.22, 0.62, 0.33),
        (-109.00, 41.71, -179.00, -53.20, 57.75, 0.83, 0.54),
        (-94.00, 40.74, -161.00, -62.70, 60.17, 0.95, 0.74),
        (-78.00, 40.74, -140.00, -70.30, 61.66, 1.00, 0.90),
        (-60.00, 41.71, -118.00, -76.00, 62.59, 1.00, 1.00),
        (-42.00, 42.68, -94.00, -78.85, 62.87, 1.00, 1.00),
        (-21.00, 42.68, -70.00, -80.75, 62.68, 1.00, 1.00),
        (0.00, 42.68, -46.00, -79.80, 62.12, 1.00, 1.00),
        (22.00, 41.71, -20.00, -76.95, 60.92, 1.00, 1.00),
        (44.00, 39.77, 5.00, -73.15, 58.87, 1.00, 1.00),
        (65.00, 37.83, 30.00, -67.45, 55.99, 1.00, 0.98),
        (85.00, 34.92, 54.00, -60.80, 52.36, 1.00, 0.95),
        (105.00, 32.01, 77.00, -52.25, 48.27, 1.00, 0.90),
        (123.00, 29.10, 99.00, -42.75, 44.18, 0.98, 0.83),
        (140.00, 26.19, 120.00, -33.25, 40.46, 0.95, 0.73),
        (156.00, 23.28, 140.00, -23.75, 36.92, 0.87, 0.60),
        (170.00, 20.37, 158.00, -15.20, 34.04, 0.75, 0.43),
        (184.00, 16.49, 176.00, -6.65, 32.27, 0.54, 0.24),
        (199.00, 12.61, 195.00, 0.00, 30.97, 0.26, 0.05),
    ],
    "shoulder_fullness": 4.0,
    "fold_fullness": 3.2,
    "fold_ridge": 3.1,

    # Start Y, start Z, start radius, widest radius, end Y, end Z.
    "flight_tail": (303.0, -4.4, 35.5, 42.0, 400.0, -12.0),
    "sitting_tail": (242.0, 4.7, 35.0, 40.5, 340.0, 1.0),
    "tail_feathers": 12,
    "tail_base_thickness": 7.2,
    "tail_tip_thickness": 2.2,
    "tail_sweep": 25.0,
    "tail_notch": 4.2,
    "tail_camber": 3.1,

    # Half-width, forward position, centre height, half-thickness.
    "foot_sections": [
        (5.7, 169.0, -36.0, 5.0),
        (6.4, 208.0, -31.0, 4.3),
        (9.5, 245.0, -24.5, 2.5),
    ],
    "foot_x": 20.0,
    "foot_end": [
        (-12.0, 281.0, -22.0),
        ( -8.5, 270.0, -21.3),
        ( -4.7, 292.0, -20.2),
        (  0.0, 275.0, -20.0),
        (  4.0, 295.0, -19.7),
        (  8.1, 271.0, -20.9),
        ( 12.3, 286.0, -21.6),
    ],
    "foot_tip_thickness": 1.65,

    # Span, leading edge, trailing edge, height, thickness, camber.
    # The short inboard sections form the rounded buried wing root.
    "wing_sections": [
        (  6, -39, -23, 30.0,  6.0, 0.5),
        ( 10, -47, -12, 30.0, 12.0, 1.0),
        ( 20, -58,  18, 30.0, 19.0, 2.8),
        ( 35, -70,  56, 29.8, 23.0, 5.0),
        ( 53, -80,  85, 29.5, 24.0, 6.6),
        ( 79, -73,  92, 29.4, 23.0, 7.6),
        (112, -62, 101, 30.0, 22.0, 8.0),
        (147, -52, 109, 31.6, 21.0, 8.4),
        (180, -50, 110, 32.2, 20.5, 8.6),
        (218, -67,  91, 31.5, 20.0, 8.0),
        (254, -88,  65, 29.4, 19.3, 7.2),
        (288,-103,  47, 27.8, 18.6, 6.8),
        (324,-102,  48, 27.1, 17.1, 6.1),
        (360, -96,  56, 27.0, 15.3, 5.3),
        (396, -87,  67, 27.6, 13.0, 4.6),
    ],
    "airfoil": [
        (0.000, 0.145, 0.000),
        (0.022, 0.720, 0.175),
        (0.083, 1.000, 0.520),
        (0.190, 0.940, 0.885),
        (0.350, 0.730, 1.000),
        (0.535, 0.485, 0.870),
        (0.745, 0.255, 0.515),
        (1.000, 0.000, 0.000),
    ],
    "trailing_thickness": 2.0,
    "trailing_scallop": 1.8,
    "hand_section": (453.0, 421.0, -69.0, 74.0, 28.0, 9.0, 3.4),
    "hand_samples": (0.0, 0.035, 0.10, 0.18, 0.28, 0.39,
                     0.51, 0.64, 0.77, 0.89, 1.0),
    "hand_base": [
        (514, -52, 29.2),
        (508, -33, 30.8),
        (503, -13, 31.2),
        (494,  10, 30.6),
        (480,  33, 29.5),
        (466,  55, 28.4),
        (441,  74, 27.6),
    ],
    "hand_valleys": [
        (560, -39, 30.0),
        (552, -18, 31.1),
        (540,   5, 31.0),
        (523,  27, 30.0),
        (502,  47, 28.9),
        (480,  64, 28.0),
        (454,  77, 27.3),
    ],
    # Outer contours of six primaries, running anterior to posterior.
    "primary_tips": [
        [(581,-32,30.7), (595,-26,31.2), (600,-21,31.5),
         (596,-17,31.6), (582,-16,31.5)],
        [(579,-13,31.7), (592, -8,32.0), (596, -3,32.2),
         (590,  2,32.0), (573,  3,31.7)],
        [(566,  8,31.5), (579, 13,31.8), (581, 18,31.7),
         (575, 22,31.3), (556, 24,30.8)],
        [(546, 29,30.6), (558, 34,30.9), (560, 39,30.7),
         (553, 43,30.2), (531, 45,29.7)],
        [(523, 49,29.4), (534, 54,29.5), (535, 58,29.4),
         (528, 62,29.1), (507, 63,28.6)],
        [(496, 66,28.3), (505, 70,28.4), (505, 74,28.2),
         (498, 78,27.9), (478, 79,27.6)],
    ],
    "hand_base_thickness": 5.6,
    "hand_end_thickness": 2.7,
    "primary_thickness": 1.9,
    "primary_arch": 0.85,
    "primary_overlap": 0.48,
    "secondary_pitch": 21.0,

    "plumage": {
        "body_rows": 16.5,
        "neck_rows": 12.0,
        "body_columns": 31.0,
        "neck_columns": 15.0,
        "head_rows": 8.0,
        "head_columns": 15.0,
        "coverts_width": 13.5,
        "coverts_length": 25.0,
        "fold_width": 17.0,
        "fold_length": 27.0,
        "fold_flights": 11.0,
        "shaft_width": 0.062,
        "border_width": 0.105,
        "feather_bump": 0.00030,
        "filament_bump": 0.00015,
        "body_roughness": 0.70,
        "coverts_roughness": 0.62,
        "flights_roughness": 0.625,
        "wing_under_roughness": 0.74,
    },
    "resolution": {
        "bill": 8,
        "head": 16,
        "flight_neck": 14,
        "flight_body": 16,
        "sitting_neck": 16,
        "sitting_body": 26,
    },
    "triangle_limit": 6600,
}

S = SPECIES
P = S["plumage"]
C = S["colors"]
V = mathutils.Vector
TAU = math.pi * 2.0
random.seed(S["seed"])


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, f):
    return a + (b - a) * f


def signed_power(x, exponent):
    return math.copysign(abs(x) ** exponent, x)


def linear_color(rgb):
    def convert(v):
        x = v / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return tuple(convert(v) for v in rgb) + (1.0,)


def head_transform(pose, x, y, z):
    py, pz, angle = pose
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    return V((x, py + y * ca - z * sa, pz + y * sa + z * ca))


class MeshBuilder:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.flow = []
        self.field = []
        self.coat = []
        self.material_index = []
        self.detail = []
        self.sharp = set()

    def vertex(self, point, flow=(0.0, 0.0, 0.0),
               field=(0.0, 0.0, 0.0), coat=(0.0, 0.0, 0.0)):
        i = len(self.vertices)
        self.vertices.append(V(point))
        self.flow.append(tuple(flow))
        self.field.append(tuple(field))
        self.coat.append(tuple(coat))
        return i

    def triangle(self, a, b, c, mat=0, detail=0.2):
        if a == b or b == c or c == a:
            raise ValueError("Repeated vertex in triangle")
        ab = self.vertices[b] - self.vertices[a]
        ac = self.vertices[c] - self.vertices[a]
        if ab.cross(ac).length_squared < 1.0e-13:
            raise ValueError("Degenerate triangle")
        self.faces.append((a, b, c))
        self.material_index.append(mat)
        self.detail.append(detail)

    def quad(self, a, b, c, d, mat=0, detail=0.2):
        ac = (self.vertices[a] - self.vertices[c]).length_squared
        bd = (self.vertices[b] - self.vertices[d]).length_squared
        if ac <= bd:
            self.triangle(a, b, c, mat, detail)
            self.triangle(a, c, d, mat, detail)
        else:
            self.triangle(a, b, d, mat, detail)
            self.triangle(b, c, d, mat, detail)

    def crease(self, a, b):
        self.sharp.add(tuple(sorted((a, b))))

    def bridge(self, a, b, mat=0, detail=0.2, closed=True,
               ua=None, ub=None):
        na = len(a)
        nb = len(b)
        ea = na if closed else na - 1
        eb = nb if closed else nb - 1
        if ua is None:
            ua = [i / ea for i in range(ea + 1)]
        if ub is None:
            ub = [i / eb for i in range(eb + 1)]
        i = j = 0
        while i < ea or j < eb:
            ta = ua[i + 1] if i < ea else 2.0
            tb = ub[j + 1] if j < eb else 2.0
            ai = a[i % na]
            bj = b[j % nb]
            if abs(ta - tb) < 1.0e-7:
                self.quad(ai, a[(i + 1) % na],
                          b[(j + 1) % nb], bj, mat, detail)
                i += 1
                j += 1
            elif ta < tb:
                self.triangle(ai, a[(i + 1) % na], bj, mat, detail)
                i += 1
            else:
                self.triangle(ai, b[(j + 1) % nb], bj, mat, detail)
                j += 1

    def cap(self, ring, mat=0, detail=0.2):
        for i in range(1, len(ring) - 1):
            self.triangle(ring[0], ring[i], ring[i + 1], mat, detail)

    def finish(self, name, materials, origin=(0.0, 0.0, 0.0),
               local_points=False):
        origin = V(origin)
        scale = S["scale"]
        offset = V((0.0, 0.0, 0.0)) if local_points else origin
        coords = [tuple((v - offset) * scale) for v in self.vertices]
        mesh = bpy.data.meshes.new(name + "_Geometry")
        mesh.from_pydata(coords, [], self.faces)
        mesh.update()

        for material in materials:
            mesh.materials.append(material)

        for i, poly in enumerate(mesh.polygons):
            poly.material_index = self.material_index[i]
            poly.use_smooth = True

        for attr_name, values in (
            ("flow", self.flow),
            ("field", self.field),
            ("coat", self.coat),
        ):
            attr = mesh.attributes.new(attr_name, "FLOAT_VECTOR", "POINT")
            attr.data.foreach_set("vector", [n for v in values for n in v])

        detail = mesh.attributes.new("detail", "FLOAT", "FACE")
        detail.data.foreach_set("value", self.detail)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()

        for edge in bm.edges:
            if not edge.is_manifold:
                bm.free()
                raise ValueError(name + " has an open or non-manifold edge")
            key = tuple(sorted((edge.verts[0].index, edge.verts[1].index)))
            if key in self.sharp:
                edge.smooth = False

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        # Check the signed volume of each disconnected closed component.
        unvisited = set(bm.faces)
        while unvisited:
            seed = unvisited.pop()
            component = [seed]
            pending = [seed]
            while pending:
                face = pending.pop()
                for edge in face.edges:
                    for adjacent in edge.link_faces:
                        if adjacent in unvisited:
                            unvisited.remove(adjacent)
                            pending.append(adjacent)
                            component.append(adjacent)
            reference = component[0].verts[0].co.copy()
            volume = 0.0
            for face in component:
                a, b, c = [v.co - reference for v in face.verts]
                volume += a.dot(b.cross(c))
            if volume < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin * scale
        return obj


# ---------------------------------------------------------------------------
# Material construction
# ---------------------------------------------------------------------------

class Graph:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.counter = 0
        self.attributes = {}
        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.connect(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.counter
        self.counter += 1
        n.location = ((i % 14) * 205.0, -(i // 14) * 225.0)
        return n

    def connect(self, value, socket):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.connect(a, n.inputs[0])
        if b is not None:
            self.connect(b, n.inputs[1])
        if c is not None:
            self.connect(c, n.inputs[2])
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def div(self, a, b):
        return self.math("DIVIDE", a, b)

    def mn(self, a, b):
        return self.math("MINIMUM", a, b)

    def mx(self, a, b):
        return self.math("MAXIMUM", a, b)

    def abs(self, a):
        return self.math("ABSOLUTE", a)

    def floor(self, a):
        return self.math("FLOOR", a)

    def fract(self, a):
        return self.math("FRACT", a)

    def inv(self, a):
        return self.sub(1.0, a)

    def sat(self, a):
        return self.mn(1.0, self.mx(0.0, a))

    def square(self, a):
        return self.mul(a, a)

    def sqrt(self, a):
        return self.math("SQRT", self.mx(a, 0.0))

    def smooth(self, value, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.data_type = "FLOAT"
        n.interpolation_type = "SMOOTHSTEP"
        n.clamp = True
        self.connect(value, n.inputs[0])
        self.connect(lo, n.inputs[1])
        self.connect(hi, n.inputs[2])
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def blend(self, a, b, f):
        return self.add(a, self.mul(self.sub(b, a), f))

    def vec(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        self.connect(x, n.inputs[0])
        self.connect(y, n.inputs[1])
        self.connect(z, n.inputs[2])
        return n.outputs[0]

    def attr(self, name):
        if name not in self.attributes:
            n = self.node("ShaderNodeAttribute")
            n.attribute_type = "GEOMETRY"
            n.attribute_name = name
            separate = self.node("ShaderNodeSeparateXYZ")
            self.connect(n.outputs["Vector"], separate.inputs[0])
            self.attributes[name] = tuple(separate.outputs[i] for i in range(3))
        return self.attributes[name]

    def noise(self, x, y, z=0.0, frequency=1.0, detail=2.0, roughness=0.5):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        self.connect(self.vec(x, y, z), n.inputs["Vector"])
        n.inputs["Scale"].default_value = frequency
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        return n.outputs["Fac"]

    def color(self, value):
        if isinstance(value, str):
            return linear_color(C[value])
        return value

    def mix(self, a, b, factor):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        n.use_clamp = False
        self.connect(factor, n.inputs[0])
        self.connect(self.color(a), n.inputs[1])
        self.connect(self.color(b), n.inputs[2])
        return n.outputs[0]

    def tint(self, color, factor):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = "MULTIPLY"
        n.inputs[0].default_value = 1.0
        self.connect(self.color(color), n.inputs[1])
        self.connect(self.vec(factor, factor, factor), n.inputs[2])
        return n.outputs[0]

    def bump(self, height, distance, strength=0.36, normal=None):
        n = self.node("ShaderNodeBump")
        n.inputs["Distance"].default_value = distance
        n.inputs["Strength"].default_value = strength
        self.connect(height, n.inputs["Height"])
        if normal is not None:
            self.connect(normal, n.inputs["Normal"])
        return n.outputs["Normal"]

    def finish(self, color, roughness, normal=None):
        self.connect(self.color(color), self.bsdf.inputs["Base Color"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])
        if normal is not None:
            self.connect(normal, self.bsdf.inputs["Normal"])
        right = 15 * 205.0
        self.bsdf.location = (right, 0.0)
        self.output.location = (right + 330.0, 0.0)
        return self.material


def shingle_pattern(g, across, along, seed):
    # Staggered, overlapping rounded contours in the local feather tract.
    # The visible row is selected independently for each point.
    low = g.noise(g.mul(across, 0.39), g.mul(along, 0.31), seed,
                  detail=2.0)
    warp = g.noise(g.mul(across, 0.84), g.mul(along, 0.63), seed + 7.4,
                   detail=1.4)
    u = g.add(across, g.mul(g.sub(low, 0.5), 0.95))
    v = g.add(along, g.mul(g.sub(warp, 0.5), 0.39))
    row = g.floor(v)
    phase = g.fract(v)

    def contour(k):
        shift = g.mul(g.math("SINE", g.add(g.mul(k, 4.713), seed)), 0.085)
        xx = g.add(g.add(u, g.mul(k, 0.5)), shift)
        cell = g.floor(xx)
        offset = g.sub(g.fract(xx), 0.5)
        tone = g.noise(cell, k, seed + 2.0, frequency=1.793, detail=1.0)
        roundness = g.sqrt(g.sub(1.0, g.mul(g.square(offset), 4.0)))
        tip = g.add(0.06, g.mul(g.inv(g.mul(g.abs(offset), 1.72)), 0.50))
        tip = g.add(tip, g.mul(roundness, 0.24))
        tip = g.add(tip, g.mul(g.sub(tone, 0.5), 0.34))
        tip = g.add(tip, g.mul(g.sub(warp, 0.5), 0.07))
        return tip, offset, tone

    tip0, dx0, tone0 = contour(row)
    tip1, dx1, tone1 = contour(g.add(row, 1.0))
    distance0 = g.sub(tip0, phase)
    distance1 = g.sub(g.add(1.0, tip1), phase)
    visible = g.smooth(distance0, -0.025, 0.025)
    dx = g.blend(dx1, dx0, visible)
    tone = g.blend(tone1, tone0, visible)
    distance = g.blend(distance1, distance0, visible)

    side = g.mul(g.sub(0.5, g.abs(dx)), 1.7)
    edge_distance = g.mn(g.mx(distance, 0.0), g.mx(side, 0.0))
    edge = g.inv(g.smooth(edge_distance, 0.018, P["border_width"]))
    tip_shadow = g.mul(
        g.inv(g.smooth(g.abs(distance0), 0.018, 0.16)),
        g.inv(visible)
    )
    shoulder = g.mul(
        g.smooth(edge_distance, 0.055, 0.13),
        g.inv(g.smooth(edge_distance, 0.13, 0.24))
    )
    vane = g.noise(
        g.add(g.mul(dx, 10.0), g.mul(distance, 1.75)),
        g.mul(distance, 1.85),
        g.mul(tone, 5.0),
        frequency=1.25, detail=1.3
    )
    height = g.mul(g.smooth(edge_distance, 0.0, 0.18), 0.54)
    height = g.add(height, g.mul(g.inv(g.abs(g.mul(dx, 1.6))), 0.22))
    height = g.sub(height, g.mul(tip_shadow, 0.10))
    height = g.add(height, g.mul(vane, 0.08))
    return {
        "tone": tone, "edge": edge, "shadow": tip_shadow,
        "shoulder": shoulder, "vane": vane, "height": height,
        "warp": warp,
    }


def shingle_color(g, pattern, bronze=False):
    tone = pattern["tone"]
    edge = pattern["edge"]
    shadow = pattern["shadow"]
    shoulder = pattern["shoulder"]
    vane = pattern["vane"]
    if bronze:
        color = g.mix("bronze", "bronze_light", g.sat(g.mul(tone, 0.88)))
        color = g.mix(color, "bronze_dark", g.mul(g.inv(tone), 0.47))
        color = g.mix(color, "border", g.mul(edge, g.add(0.30, g.mul(vane, 0.30))))
        color = g.mix(color, "bronze_light", g.mul(shoulder, 0.14))
        color = g.tint(color, g.sub(1.0, g.mul(shadow, 0.24)))
    else:
        color = g.mix("body", "body_light", g.mul(tone, 0.55))
        color = g.mix(color, "green", g.mul(pattern["warp"], 0.34))
        color = g.mix(color, "flight_edge", g.mul(edge, 0.11))
        color = g.mix(color, "body_light", g.mul(shoulder, 0.125))
        color = g.tint(color, g.sub(1.0, g.mul(shadow, 0.20)))
    return g.tint(color, g.add(0.94, g.mul(vane, 0.12)))


def flight_pattern(g, index, length, seed):
    warp = g.noise(g.mul(index, 0.65), g.mul(length, 0.014),
                   seed, detail=1.5)
    index = g.add(index, g.mul(g.sub(warp, 0.5), 0.085))
    cell = g.floor(index)
    phase = g.fract(index)
    dx = g.sub(phase, 0.50)
    tone = g.noise(cell, seed, 3.8, frequency=2.17, detail=1.0)
    angle = g.mul(g.abs(dx), 1.55)
    strands = g.noise(
        g.add(g.mul(phase, 9.5), g.mul(length, 0.035)),
        g.add(angle, g.mul(length, 0.055)),
        g.mul(tone, 3.0), frequency=1.12, detail=1.6
    )
    seam = g.inv(g.smooth(phase, 0.012, 0.15))
    lip = g.smooth(phase, 0.875, 0.992)
    shaft = g.inv(g.smooth(g.abs(dx), 0.012, P["shaft_width"]))
    shaft = g.mul(shaft, g.add(0.52, g.mul(tone, 0.32)))
    color = g.mix("flight", "flight_light", g.mul(tone, 0.85))
    color = g.mix(color, "flight_edge", g.mul(lip, 0.32))
    color = g.mix(color, "shaft", g.mul(shaft, 0.48))
    color = g.tint(color, g.sub(1.0, g.mul(seam, 0.32)))
    color = g.tint(color, g.add(0.93, g.mul(strands, 0.14)))
    height = g.add(g.mul(g.inv(seam), 0.48), g.mul(shaft, 0.24))
    height = g.add(height, g.mul(lip, 0.13))
    height = g.add(height, g.mul(strands, 0.08))
    return color, height, strands, seam, tone


def feather_material():
    g = Graph(S["name"] + "_Plumage")
    s, sine, cosine = g.attr("flow")
    local_y, local_z, tail_index = g.attr("field")
    mantle_amount, folded_amount, tail_amount = g.attr("coat")

    angle = g.div(g.math("ARCTAN2", sine, cosine), TAU)
    side_angle = g.abs(angle)
    neck_to_body = g.smooth(s, 159.0, 285.0)
    head_to_neck = g.smooth(s, 28.0, 86.0)
    columns = g.blend(P["neck_columns"], P["body_columns"], neck_to_body)
    columns = g.blend(P["head_columns"], columns, head_to_neck)
    row_length = g.blend(P["neck_rows"], P["body_rows"], neck_to_body)
    row_length = g.blend(P["head_rows"], row_length, head_to_neck)
    across = g.mul(angle, columns)
    along = g.div(s, row_length)
    along = g.add(along, g.mul(g.square(side_angle), 1.9))

    pattern = shingle_pattern(g, across, along, 12.8)
    black = shingle_color(g, pattern)
    bronze = shingle_color(g, pattern, True)

    silky = g.noise(g.mul(across, 7.2), g.mul(s, 0.055),
                    g.mul(cosine, 2.5), frequency=1.15, detail=1.6)
    throat_color = g.mix("head", "neck", head_to_neck)
    throat_color = g.tint(throat_color, g.add(0.92, g.mul(silky, 0.16)))
    black = g.mix(throat_color, black, g.smooth(s, 34.0, 158.0))

    boundary_noise = g.sub(pattern["warp"], 0.5)
    dorsal = g.add(cosine, g.mul(boundary_noise, 0.12))
    mantle = g.mul(mantle_amount, g.smooth(dorsal, 0.19, 0.57))
    mantle = g.sat(mantle)
    color = g.mix(black, bronze, mantle)
    roughness = g.blend(P["body_roughness"], P["coverts_roughness"], mantle)
    height = g.mul(pattern["height"], g.smooth(s, 20.0, 140.0))
    height = g.add(height, g.mul(silky, 0.10))

    # Folded primaries run aft along the sides of the swimming bird.
    outer = g.smooth(side_angle, 0.035, 0.145)
    lower = g.inv(g.smooth(side_angle, 0.283, 0.355))
    fold = g.mul(folded_amount, g.mul(outer, lower))
    fold = g.mx(fold, g.smooth(folded_amount, 1.5, 2.5))
    fold = g.sat(fold)
    fold_u = g.add(g.mul(side_angle, 33.0), g.mul(s, -0.0058))
    fold_v = g.add(g.div(s, P["fold_length"]), g.mul(side_angle, 2.5))
    folded = shingle_pattern(g, fold_u, fold_v, 38.6)
    folded_color = shingle_color(g, folded, True)
    folded_index = g.add(g.mul(side_angle, P["fold_flights"] * 3.3),
                         g.mul(s, -0.0094))
    ff_color, ff_height, ff_strand, _, _ = flight_pattern(
        g, folded_index, s, 42.3
    )
    folded_end = g.add(g.mul(side_angle, 180.0), g.mul(boundary_noise, 13.0))
    folded_end = g.add(folded_end, s)
    folded_flights = g.smooth(folded_end, 502.0, 579.0)
    folded_color = g.mix(folded_color, ff_color, folded_flights)
    folded_height = g.blend(folded["height"], ff_height, folded_flights)
    color = g.mix(color, folded_color, fold)
    height = g.blend(height, folded_height, fold)
    roughness = g.blend(
        roughness,
        g.blend(P["coverts_roughness"], P["flights_roughness"], folded_flights),
        fold
    )

    tail_color, tail_height, tail_strands, _, _ = flight_pattern(
        g, tail_index, s, 64.3
    )
    tail_color = g.mix(tail_color, "tail", 0.23)
    tail_mask = g.smooth(tail_amount, 0.07, 0.93)
    color = g.mix(color, tail_color, tail_mask)
    height = g.blend(height, tail_height, tail_mask)
    roughness = g.blend(roughness, P["flights_roughness"], tail_mask)

    # Bare facial skin and the gular pouch use head-space coordinates.
    f = S["face"]
    skin_noise = g.noise(g.mul(local_y, 0.17), g.mul(local_z, 0.20),
                         g.mul(sine, 1.4), detail=2.2)
    fine_skin = g.noise(g.mul(local_y, 0.48), g.mul(local_z, 0.48),
                        g.mul(sine, 3.0), detail=1.2)
    variation = g.mul(g.sub(skin_noise, 0.5), 1.65)
    skin_y = g.add(local_y, variation)
    skin_z = g.add(local_z, g.mul(variation, 0.65))
    skin_from_bill = g.smooth(skin_y, f["skin_start"] - 0.6,
                              f["skin_start"] + 0.6)
    lores_top = g.add(f["skin_top"], g.mul(local_y, -0.115))
    lores_top = g.sub(lores_top,
                      g.mul(g.mx(g.sub(local_y, 20.0), 0.0), 0.91))
    upper_skin = g.inv(g.smooth(skin_z, g.sub(lores_top, 0.65),
                               g.add(lores_top, 0.65)))
    throat_factor = g.smooth(g.mul(skin_z, -1.0), 2.0, 18.0)
    back_edge = g.blend(f["skin_back"], f["skin_throat"], throat_factor)
    back_edge = g.sub(back_edge, g.mul(g.mx(skin_z, 0.0), 0.20))
    skin_back = g.inv(g.smooth(skin_y, g.sub(back_edge, 0.8),
                              g.add(back_edge, 0.8)))
    skin_mask = g.mul(skin_from_bill, g.mul(upper_skin, skin_back))

    eye_y, eye_z, eye_radius = S["eye"]
    eye_dist = g.sqrt(g.add(g.square(g.sub(local_y, eye_y)),
                            g.square(g.sub(local_z, eye_z))))
    orbital = g.inv(g.smooth(eye_dist, eye_radius + 0.5, eye_radius + 1.9))
    orbital = g.mul(orbital, g.smooth(g.abs(sine), 0.56, 0.91))
    skin_mask = g.mx(skin_mask, orbital)
    face_zone = g.inv(g.smooth(s, 47.0, 58.0))
    skin_mask = g.mul(skin_mask, face_zone)
    skin = g.mix("skin_dark", "skin", g.add(0.35, g.mul(skin_noise, 0.63)))
    skin = g.mix(skin, "skin_light", g.mul(fine_skin, 0.42))
    skin = g.mix(skin, "skin_dark", g.mul(orbital, 0.19))
    color = g.mix(color, skin, skin_mask)
    height = g.blend(height, g.mul(fine_skin, 0.15), skin_mask)
    roughness = g.blend(roughness, 0.61, skin_mask)

    # The mandible division is entirely material based.
    bill_mask = g.inv(g.smooth(local_y, -4.7, -2.0))
    bill_mask = g.mul(bill_mask, face_zone)
    hook = g.inv(g.smooth(local_y, -55.0, f["hook_start"]))
    seam_height = g.sub(f["gape_height"], g.mul(hook, 5.8))
    seam_height = g.add(seam_height, g.mul(g.sub(skin_noise, 0.5), 0.36))
    jaw = g.smooth(g.sub(local_z, seam_height), -0.42, 0.48)
    horn = g.mix("horn", "horn_light", skin_noise)
    horn = g.tint(horn, g.add(0.86, g.mul(fine_skin, 0.22)))
    upper_bill = g.mix("bill", "bill_light", g.mul(skin_noise, 0.77))
    upper_bill = g.mix(upper_bill, "bill_tip", g.mul(hook, 0.85))
    bill = g.mix(horn, upper_bill, jaw)
    bill = g.mix(bill, "bill_tip", g.mul(hook, 0.65))
    color = g.mix(color, bill, bill_mask)
    roughness = g.blend(roughness, 0.37, bill_mask)
    height = g.blend(height, g.mul(fine_skin, 0.065), bill_mask)

    gape = g.inv(g.smooth(g.abs(g.sub(local_z, seam_height)),
                          0.14, f["gape_width"]))
    gape = g.mul(gape, g.inv(g.smooth(local_y, 12.0, f["gape_end"])))
    gape = g.mul(gape, g.smooth(local_y, -55.5, -50.0))
    gape = g.mul(gape, g.smooth(g.abs(sine), 0.70, 0.96))
    gape = g.mul(gape, face_zone)
    color = g.mix(color, "gape", g.mul(gape, 0.90))

    fine = g.blend(pattern["vane"], silky, g.inv(head_to_neck))
    fine = g.blend(fine, ff_strand, g.mul(fold, folded_flights))
    fine = g.blend(fine, tail_strands, tail_mask)
    fine = g.blend(fine, fine_skin, g.mx(bill_mask, skin_mask))
    roughness = g.add(roughness, g.mul(g.sub(fine, 0.5), 0.062))
    normal = g.bump(height, P["feather_bump"], 0.32)
    normal = g.bump(fine, P["filament_bump"], 0.16, normal)
    return g.finish(color, roughness, normal)


def wing_material():
    g = Graph(S["name"] + "_WingPlumage")
    span, chord, upper = g.attr("flow")
    index, length, hand = g.attr("field")
    camber_coord, _, _ = g.attr("coat")

    u = g.div(span, P["coverts_width"])
    u = g.sub(u, g.mul(chord, 0.86))
    v = g.div(camber_coord, P["coverts_length"])
    v = g.add(v, g.mul(hand, 0.42))
    pattern = shingle_pattern(g, u, v, 23.6)
    coverts = shingle_color(g, pattern, True)
    flights, flight_height, strands, overlap, tone = flight_pattern(
        g, index, length, 31.9
    )

    # A soft, feather-shaped boundary separates the covert rows.
    edge_wave = g.mul(g.sub(pattern["warp"], 0.5), 0.105)
    cell_wave = g.mul(g.math("SINE", g.mul(u, TAU)), 0.020)
    boundary = g.add(0.568, g.add(edge_wave, cell_wave))
    boundary = g.sub(boundary, g.mul(hand, 0.38))
    boundary = g.sub(boundary, g.mul(g.smooth(span, 397.0, 504.0), 0.23))
    flight_mask = g.smooth(g.sub(chord, boundary), -0.035, 0.047)
    flight_mask = g.mx(flight_mask, g.smooth(hand, 0.73, 0.98))
    upper_color = g.mix(coverts, flights, flight_mask)

    under_coverts = g.mix("under", "body_light", g.mul(pattern["tone"], 0.23))
    under_coverts = g.tint(under_coverts,
                           g.sub(1.0, g.mul(pattern["shadow"], 0.13)))
    under_flight = g.mix("under_flight", "flight_light", g.mul(tone, 0.64))
    under_flight = g.tint(under_flight, g.sub(1.0, g.mul(overlap, 0.22)))
    under_flight = g.tint(under_flight, g.add(0.94, g.mul(strands, 0.12)))
    lower_color = g.mix(under_coverts, under_flight, flight_mask)
    top = g.smooth(upper, 0.12, 0.88)
    color = g.mix(lower_color, upper_color, top)

    leading = g.inv(g.smooth(chord, 0.02, 0.105))
    leading = g.mul(leading, g.inv(hand))
    color = g.mix(color, "body", g.mul(leading, 0.51))
    height = g.blend(pattern["height"], flight_height, flight_mask)
    height = g.mul(height, g.blend(0.65, 1.0, top))
    upper_roughness = g.blend(P["coverts_roughness"],
                             P["flights_roughness"], flight_mask)
    roughness = g.blend(P["wing_under_roughness"], upper_roughness, top)
    grain = g.blend(pattern["vane"], strands, flight_mask)
    roughness = g.add(roughness, g.mul(g.sub(grain, 0.5), 0.06))
    normal = g.bump(height, P["feather_bump"], 0.36)
    normal = g.bump(grain, P["filament_bump"], 0.18, normal)
    return g.finish(color, roughness, normal)


def eye_material():
    g = Graph(S["name"] + "_Eyes")
    x, y, _ = g.attr("flow")
    r = g.sqrt(g.add(g.square(x), g.square(y)))
    angle = g.math("ARCTAN2", y, x)
    radial = g.noise(g.mul(angle, 3.0), g.mul(r, 1.7), 14.2,
                     frequency=1.2, detail=1.0)
    color = g.mix("iris", "iris_light", radial)
    color = g.mix(color, "iris_dark", g.mul(g.smooth(r, 0.58, 0.84), 0.65))
    pupil = g.inv(g.smooth(r, S["pupil_radius"] - 0.035,
                           S["pupil_radius"] + 0.035))
    rim = g.smooth(r, S["iris_radius"] - 0.035, S["iris_radius"] + 0.035)
    color = g.mix(color, "pupil", pupil)
    color = g.mix(color, "eye_rim", rim)
    rough = g.blend(0.135, 0.28, rim)
    return g.finish(color, rough)


def foot_material():
    g = Graph(S["name"] + "_Webbing")
    x, y, z = g.attr("flow")
    variation = g.noise(g.mul(x, 0.17), g.mul(y, 0.09),
                        g.mul(z, 0.24), detail=1.6)
    color = g.mix("feet", "feet_light", g.mul(variation, 0.65))
    normal = g.bump(variation, 0.00018, 0.23)
    return g.finish(color, 0.695, normal)


def tuft_material():
    g = Graph(S["name"] + "_CrestFeathers")
    x, y, z = g.attr("flow")
    fibre = g.noise(g.mul(x, 2.3), g.mul(y, 0.055),
                    g.mul(z, 1.4), detail=1.3)
    color = g.mix("tuft", "neck", g.mul(fibre, 0.55))
    return g.finish(color, 0.68, g.bump(fibre, 0.00010, 0.14))


# ---------------------------------------------------------------------------
# Body, neck, head and tail
# ---------------------------------------------------------------------------

BODY_MAT = 0
EYE_MAT = 1
TUFT_MAT = 2
FOOT_MAT = 3


def make_head(builder, pose):
    last = None
    head_surfaces = []

    for yt, zt, yb, zb, width in S["bill"]:
        ring = []
        n = S["resolution"]["bill"]
        for i in range(n):
            a = -math.pi + TAU * i / n
            sn, cs = math.sin(a), math.cos(a)
            f = 0.5 + 0.5 * cs
            y = lerp(yb, yt, f)
            z = lerp(zb, zt, f)
            x = width * sn * (1.0 - 0.09 * cs)
            ring.append(builder.vertex(
                head_transform(pose, x, y, z),
                (y, sn, cs), (y, z, 0.0)
            ))
        if last is None:
            builder.cap(ring, BODY_MAT, 0.45)
        else:
            builder.bridge(last, ring, BODY_MAT, 0.45)
        last = ring

    for y, crown, throat, width in S["head"]:
        n = S["resolution"]["head"]
        ring = []
        for i in range(n):
            a = -math.pi + TAU * i / n
            sn, cs = math.sin(a), math.cos(a)
            vertical = signed_power(cs, S["head_flatness"])
            z = lerp(throat, crown, 0.5 + 0.5 * vertical)
            x = width * sn * (1.0 + 0.025 * cs)
            ring.append(builder.vertex(
                head_transform(pose, x, y, z),
                (y, sn, cs), (y, z, 0.0)
            ))
        start_faces = len(builder.faces)
        builder.bridge(last, ring, BODY_MAT, 0.45)
        head_surfaces.extend(builder.faces[start_faces:])
        last = ring

    return last, head_surfaces


def add_eyes(builder, pose, head_surfaces):
    ey, ez, radius = S["eye"]
    count = S["eye_segments"]

    # Intersect the actual triangulated cheek with a transverse ray.
    # This keeps the low corneal dome flush even on the tilted head.
    def sample_cheek(side, y, z):
        best = None
        for ia, ib, ic in head_surfaces:
            a = builder.field[ia]
            b = builder.field[ib]
            c = builder.field[ic]
            den = ((b[1] - c[1]) * (a[0] - c[0]) +
                   (c[0] - b[0]) * (a[1] - c[1]))
            if abs(den) < 1.0e-9:
                continue
            u = ((b[1] - c[1]) * (y - c[0]) +
                 (c[0] - b[0]) * (z - c[1])) / den
            v = ((c[1] - a[1]) * (y - c[0]) +
                 (a[0] - c[0]) * (z - c[1])) / den
            w = 1.0 - u - v
            if min(u, v, w) < -1.0e-5:
                continue
            x = (builder.vertices[ia].x * u +
                 builder.vertices[ib].x * v +
                 builder.vertices[ic].x * w) * side
            if x > 0.0 and (best is None or x > best):
                best = x
        if best is None:
            raise ValueError("Eye placement lies outside the cheek")
        return best

    for side in (-1.0, 1.0):
        rings = []
        for frac, projection in S["eye_profile"]:
            ring = []
            for i in range(count):
                angle = TAU * i / count
                dy = math.cos(angle) * frac
                dz = math.sin(angle) * frac
                y = ey + dy * radius
                z = ez + dz * radius
                x = side * (sample_cheek(side, y, z) + projection)
                ring.append(builder.vertex(
                    head_transform(pose, x, y, z),
                    (dy, dz, 0.0)
                ))
            rings.append(ring)

        x = sample_cheek(side, ey, ez)
        centre = builder.vertex(
            head_transform(pose, side * (x + S["eye_centre_height"]), ey, ez),
            (0.0, 0.0, 0.0)
        )
        back = builder.vertex(
            head_transform(pose, side * (x - S["eye_back"]), ey, ez),
            (0.0, 0.0, 0.0)
        )
        builder.bridge(rings[0], rings[1], EYE_MAT, 1.0)
        for i in range(count):
            j = (i + 1) % count
            builder.triangle(rings[1][i], rings[1][j], centre, EYE_MAT, 1.0)
            builder.triangle(rings[0][j], rings[0][i], back, EYE_MAT, 1.0)
            builder.crease(rings[0][i], rings[0][j])


def add_tufts(builder, pose):
    for side in (-1.0, 1.0):
        last = None
        for x, y, z, rx, rz in S["tuft"]:
            ring = []
            for i in range(4):
                a = TAU * i / 4.0
                dx = math.cos(a) * rx
                dz = math.sin(a) * rz
                point = head_transform(pose, side * (x + dx), y, z + dz)
                ring.append(builder.vertex(point, (dx, y, dz)))
            if last is None:
                builder.cap(ring, TUFT_MAT)
            else:
                builder.bridge(last, ring, TUFT_MAT)
            last = ring
        builder.cap(last, TUFT_MAT)


def anatomy_ring(builder, top, bottom, width, n, distance, mantle=0.0,
                 folded=0.0, shoulder=0.0, tail=0.0):
    ring = []
    centre_y = (top[0] + bottom[0]) * 0.5
    centre_z = (top[1] + bottom[1]) * 0.5
    dy = (top[0] - bottom[0]) * 0.5
    dz = (top[1] - bottom[1]) * 0.5

    for i in range(n):
        a = -math.pi + TAU * i / n
        sn, cs = math.sin(a), math.cos(a)
        lateral = abs(sn)
        shoulder_lobe = math.exp(-((cs - 0.39) / 0.39) ** 2)
        folded_lobe = math.exp(-((cs - 0.30) / 0.49) ** 2)
        extra = S["shoulder_fullness"] * shoulder * shoulder_lobe
        extra += S["fold_fullness"] * folded * folded_lobe
        x = sn * (width + extra)
        y = centre_y + dy * cs
        z = centre_z + dz * cs
        z += folded * S["fold_ridge"] * lateral * math.exp(
            -((cs - 0.69) / 0.28) ** 2
        )
        z += shoulder * lateral * shoulder_lobe * 1.65
        idx = (sn * 0.5 + 0.5) * S["tail_feathers"]
        ring.append(builder.vertex(
            (x, y, z),
            (distance, sn, cs),
            (distance, z, idx),
            (mantle, folded, tail)
        ))
    return ring


def add_tail(builder, last_ring, distance, previous_centre, swimming):
    y0, z0, w0, w1, y1, z1 = S["sitting_tail" if swimming else "flight_tail"]
    n = S["tail_feathers"] * 2
    mid = n // 2
    root_distance = distance + math.hypot(
        y0 - previous_centre[0], z0 - previous_centre[1]
    )

    def make_section(end):
        upper = []
        lower = []
        for i in range(n + 1):
            u = (i - mid) / mid
            abs_u = abs(u)
            feather = i * 0.5
            valley = (i % 2 == 0)
            if end:
                width = w1
                y = y1 - S["tail_sweep"] * abs_u ** 1.55
                if valley:
                    y -= S["tail_notch"] * (0.84 + 0.16 * abs_u)
                else:
                    y += 0.46 * math.sin(i * 3.17)
                if i in (mid - 1, mid + 1):
                    y = y1
                z = z1 + S["tail_camber"] * (1.0 - u * u)
                z += 0.30 * math.cos(i * math.pi)
                thick = S["tail_tip_thickness"] * (1.0 - 0.15 * abs_u)
                s = root_distance + y - y0
                amount = 1.0
            else:
                width = w0
                y = y0 + 2.0 * u * u
                z = z0 + S["tail_camber"] * (1.0 - u * u)
                thick = S["tail_base_thickness"] * (1.0 - 0.63 * abs_u ** 2)
                s = root_distance + y - y0
                amount = 0.84

            x = width * u
            cs = math.sqrt(max(0.0, 1.0 - u * u))
            for sign, row in ((1.0, upper), (-1.0, lower)):
                row.append(builder.vertex(
                    (x, y, z + sign * thick * 0.5),
                    (s, u, sign * cs),
                    (s, z, feather),
                    (0.08 if not end else 0.0, 0.0, amount)
                ))
        ordered = (
            [lower[i] for i in range(mid, -1, -1)] +
            upper +
            [lower[i] for i in range(n, mid, -1)]
        )
        return upper, lower, ordered

    top0, bot0, ring0 = make_section(False)
    top1, bot1, ring1 = make_section(True)
    builder.bridge(last_ring, ring0, BODY_MAT)
    builder.bridge(ring0, ring1, BODY_MAT)

    for i in range(n):
        builder.quad(top1[i], top1[i + 1], bot1[i + 1], bot1[i], BODY_MAT)
        builder.crease(top1[i], top1[i + 1])
        builder.crease(bot1[i], bot1[i + 1])
    for i in (0, n):
        builder.crease(top0[i], top1[i])
        builder.crease(bot0[i], bot1[i])
        builder.crease(top1[i], bot1[i])


def add_feet(builder):
    for side in (-1.0, 1.0):
        sections = []
        for width, y, z, thickness in S["foot_sections"]:
            top = []
            bottom = []
            for u in (-1.0, 0.0, 1.0):
                x = side * (S["foot_x"] + width * u)
                for sign, row in ((1.0, top), (-1.0, bottom)):
                    h = thickness * (1.0 - 0.48 * abs(u))
                    zz = z + sign * h
                    row.append(builder.vertex(
                        (x, y, zz), (width * u, y, zz)
                    ))
            sections.append((top, bottom))

        top = []
        bottom = []
        for x, y, z in S["foot_end"]:
            for sign, row in ((1.0, top), (-1.0, bottom)):
                zz = z + sign * S["foot_tip_thickness"] * 0.5
                row.append(builder.vertex(
                    (side * (S["foot_x"] + x), y, zz), (x, y, zz)
                ))
        sections.append((top, bottom))

        for k in range(len(sections) - 1):
            a, b = sections[k]
            c, d = sections[k + 1]
            builder.bridge(a, c, FOOT_MAT, closed=False)
            builder.bridge(b, d, FOOT_MAT, closed=False)
            for i in (0, -1):
                builder.quad(a[i], c[i], d[i], b[i], FOOT_MAT)

        for top, bottom in (sections[0], sections[-1]):
            for i in range(len(top) - 1):
                builder.quad(top[i], top[i + 1], bottom[i + 1],
                             bottom[i], FOOT_MAT)
                builder.crease(top[i], top[i + 1])
                builder.crease(bottom[i], bottom[i + 1])


def body():
    builder = MeshBuilder()
    pose = S["flight_head"]
    last, cheek = make_head(builder, pose)
    anchor = S["head"][-1]
    centre = head_transform(pose, 0.0, anchor[0],
                            (anchor[1] + anchor[2]) * 0.5)
    centre = (centre.y, centre.z)
    distance = anchor[0]

    for group, n in (
        ("flight_neck", S["resolution"]["flight_neck"]),
        ("flight_body", S["resolution"]["flight_body"]),
    ):
        for y, z, width, height, mantle in S[group]:
            distance += math.hypot(y - centre[0], z - centre[1])
            shoulder = math.exp(-((y - S["shoulder"][1]) / 49.0) ** 2)
            tail = clamp((y - 225.0) / 105.0)
            ring = anatomy_ring(
                builder, (y, z + height), (y, z - height),
                width, n, distance, mantle, 0.0, shoulder, tail
            )
            builder.bridge(last, ring, BODY_MAT)
            last = ring
            centre = (y, z)

    add_tail(builder, last, distance, centre, False)
    add_eyes(builder, pose, cheek)
    add_tufts(builder, pose)
    add_feet(builder)
    return builder.finish(S["name"], BODY_MATERIALS)


# Ring number along the swimming body, upper and lower edge as parts of a turn from the back, lift.
FOLDED_WING = [
    (2.0, .165, .205, 1.5), (2.7, .125, .240, 4.0), (3.7, .095, .268, 6.4), (5.0, .078, .286, 7.8),
    (6.6, .068, .294, 8.4), (8.4, .062, .295, 8.4), (10.2, .058, .288, 8.0), (12.0, .055, .274, 7.4),
    (13.8, .052, .254, 6.8), (15.5, .049, .230, 6.2), (17.0, .046, .204, 5.6), (18.5, .043, .176, 5.0),
    (20.0, .040, .146, 4.6), (21.4, .036, .112, 4.2), (22.6, .032, .076, 3.6),
]


def folded_wing(builder, rings, side):
    def skin(t, turn):
        """A point of the body's skin, its distance along the bird; the last ring runs on straight."""
        k = min(int(t), len(rings) - 2)
        f = t - k
        out = []
        for ring, _ in rings[k:k + 2]:
            n = len(ring)
            p = ((0.5 + side * turn) % 1.0) * n
            i = int(p)
            out.append(builder.vertices[ring[i % n]].lerp(builder.vertices[ring[(i + 1) % n]], p - i))
        return out[0] + (out[1] - out[0]) * f, rings[k][1] + (rings[k + 1][1] - rings[k][1]) * f

    sections = []
    for t, high, low, lift in FOLDED_WING:
        section = []
        for along, height in ((0.0, -.35), (.05, .62), (.24, 1.0), (.50, 1.06), (.76, 1.0), (.95, .72),
                              (1.0, -.10), (.62, -.55), (.28, -.55)):
            turn = high + (low - high) * along
            point, distance = skin(t, turn)
            a, _ = skin(t, turn - .012)
            b, _ = skin(t, turn + .012)
            c, _ = skin(t + .4, turn)
            normal = (b - a).cross(c - point).normalized() * side
            if normal.x * side < 0 and normal.z < 0:
                normal = -normal
            section.append(builder.vertex(
                point + normal * lift * height,
                (distance, side * math.sin(TAU * turn), math.cos(TAU * turn)),
                (distance, point.z, 0.0), (1.0, 3.0, 0.0)))
        if sections:
            builder.bridge(sections[-1], section, BODY_MAT)
        else:
            builder.cap(section, BODY_MAT)
        sections.append(section)
    builder.cap(sections[-1], BODY_MAT)
    for a, b in zip(sections, sections[1:]):
        builder.crease(a[6], b[6])


def sitting():
    builder = MeshBuilder()
    pose = S["sitting_head"]
    last, cheek = make_head(builder, pose)
    anchor = S["head"][-1]
    centre = head_transform(pose, 0.0, anchor[0],
                            (anchor[1] + anchor[2]) * 0.5)
    centre = (centre.y, centre.z)
    distance = anchor[0]

    for yt, zt, yb, zb, width in S["sitting_neck"]:
        current = ((yt + yb) * 0.5, (zt + zb) * 0.5)
        distance += math.hypot(current[0] - centre[0], current[1] - centre[1])
        ring = anatomy_ring(
            builder, (yt, zt), (yb, zb), width,
            S["resolution"]["sitting_neck"], distance
        )
        builder.bridge(last, ring, BODY_MAT)
        last = ring
        centre = current

    rings = []
    for yt, zt, yb, zb, width, mantle, folded in S["sitting_body"]:
        current = ((yt + yb) * 0.5, (zt + zb) * 0.5)
        distance += math.hypot(current[0] - centre[0], current[1] - centre[1])
        tail = clamp((yt - 164.0) / 105.0)
        ring = anatomy_ring(
            builder, (yt, zt), (yb, zb), width,
            S["resolution"]["sitting_body"], distance,
            mantle, folded, 0.0, tail
        )
        builder.bridge(last, ring, BODY_MAT)
        last = ring
        centre = current
        rings.append((ring, distance))

    for ring, _ in rings:                 # the colour of the folded wing lives on the shells below
        for i in ring:
            m, _, t = builder.coat[i]
            builder.coat[i] = (m, 0.0, t)
    for side in (-1, 1):
        folded_wing(builder, rings, side)
    add_tail(builder, last, distance, centre, True)
    add_eyes(builder, pose, cheek)
    add_tufts(builder, pose)
    obj = builder.finish(
        "Move_Sitting", BODY_MATERIALS[:3],
        S["sitting_origin"], local_points=True
    )
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Continuous, closed airfoil wings
# ---------------------------------------------------------------------------

def airfoil_sample(t):
    profile = S["airfoil"]
    for i in range(len(profile) - 1):
        a, b = profile[i], profile[i + 1]
        if t <= b[0]:
            f = (t - a[0]) / (b[0] - a[0])
            return lerp(a[1], b[1], f), lerp(a[2], b[2], f)
    return 0.0, 0.0


def wing(side):
    side = 1.0 if side > 0 else -1.0
    builder = MeshBuilder()
    rng = random.Random(S["seed"] + 19)
    sx, sy, sz = S["shoulder"]

    def feather_vertex(x, y, z, t, upper, index, length, hand, across):
        return builder.vertex(
            (side * x, y, z),
            (x, t, upper),
            (index, length, hand),
            (across, 0.0, 0.0)
        )

    def rib_at_station(data):
        x, lead, trail, z, thickness, camber = data
        top, bottom, params = [], [], []
        chord_length = trail - lead
        hand = clamp((x - 290.0) / 215.0)
        for t, profile, bow in S["airfoil"]:
            y = lerp(lead, trail, t)
            centre = z + camber * bow - t * 2.2
            half = max(S["trailing_thickness"] * 0.5,
                       thickness * 0.5 * profile)
            index = (x / S["secondary_pitch"] -
                     t * lerp(0.80, 2.80, clamp(x / 396.0)))
            length = t * chord_length + hand * 84.0
            across = t * chord_length
            for sign, upper, row in ((1.0, 1.0, top), (-1.0, 0.0, bottom)):
                row.append(feather_vertex(
                    x, y, centre + sign * half, t,
                    upper, index, length, hand, across
                ))
            params.append(t)
        return top, bottom, params

    def hand_rib():
        xf, xb, lead, trail, z, thickness, camber = S["hand_section"]
        top, bottom, params = [], [], []
        for t in S["hand_samples"]:
            profile, bow = airfoil_sample(t)
            x = lerp(xf, xb, t) + 3.0 * math.sin(math.pi * t)
            y = lerp(lead, trail, t)
            centre = z + camber * bow - 1.0 * t
            half = max(S["trailing_thickness"] * 0.5,
                       thickness * 0.5 * profile)
            index = lerp(21.7, 17.0, t)
            for sign, upper, row in ((1.0, 1.0, top), (-1.0, 0.0, bottom)):
                row.append(feather_vertex(
                    x, y, centre + sign * half, t, upper,
                    index, 105.0 + t * 113.0, 0.69, t * 143.0
                ))
            params.append(t)
        return top, bottom, params

    def distal_rib(points, distal):
        top, bottom, params = [], [], []
        n = len(points) - 1
        for j in range(2 * n + 1):
            i = min(j // 2, n - 1)
            f = j * 0.5 - i
            p = V(points[i]).lerp(V(points[i + 1]), f)
            t = j / (2.0 * n)
            if j % 2:
                p.x += 1.05 if distal else 1.65
                p.z += 0.32 if distal else 0.48
            thickness = (S["hand_end_thickness"] if distal
                         else S["hand_base_thickness"])
            thickness *= 0.80 + 0.20 * math.sin(math.pi * t)
            half = thickness * 0.5
            index = 24.0 - j * 0.5
            hand = 1.0 if distal else 0.94
            length = (181.0 if distal else 144.0) + 83.0 * t
            for sign, upper, row in ((1.0, 1.0, top), (-1.0, 0.0, bottom)):
                row.append(feather_vertex(
                    p.x, p.y, p.z + sign * half, t, upper,
                    index, length, hand, 142.0 * t
                ))
            params.append(t)
        return top, bottom, params

    def close_end(rib):
        top, bottom, _ = rib
        for i in range(len(top) - 1):
            builder.quad(top[i], top[i + 1], bottom[i + 1], bottom[i])

    def bridge_ribs(a, b, scallop=False):
        at, ab, au = a
        bt, bb, bu = b

        if not scallop:
            builder.bridge(at, bt, closed=False, ua=au, ub=bu)
            builder.bridge(ab, bb, closed=False, ua=au, ub=bu)
            builder.quad(at[-1], bt[-1], bb[-1], ab[-1])
            builder.crease(at[-1], bt[-1])
            builder.crease(ab[-1], bb[-1])
        else:
            # Additional outline vertices are confined to the trailing edge.
            # They give the secondaries a shallow, irregular scallop.
            builder.bridge(at[:-1], bt[:-1], closed=False)
            builder.bridge(ab[:-1], bb[:-1], closed=False)
            top_edge = [at[-1]]
            bottom_edge = [ab[-1]]
            for step, f in enumerate((0.34, 0.68)):
                scallop_depth = S["trailing_scallop"] * (
                    rng.uniform(0.76, 1.06) if step == 0
                    else rng.uniform(-0.46, -0.15)
                )
                for ai, bi, row in (
                    (at[-1], bt[-1], top_edge),
                    (ab[-1], bb[-1], bottom_edge),
                ):
                    p = builder.vertices[ai].lerp(builder.vertices[bi], f)
                    p.y += scallop_depth
                    p.z += scallop_depth * 0.14
                    flow = tuple(lerp(x, y, f) for x, y in
                                 zip(builder.flow[ai], builder.flow[bi]))
                    field = tuple(lerp(x, y, f) for x, y in
                                  zip(builder.field[ai], builder.field[bi]))
                    coat = tuple(lerp(x, y, f) for x, y in
                                 zip(builder.coat[ai], builder.coat[bi]))
                    row.append(builder.vertex(p, flow, field, coat))
            top_edge.append(bt[-1])
            bottom_edge.append(bb[-1])

            for arow, brow, edge in ((at, bt, top_edge), (ab, bb, bottom_edge)):
                builder.triangle(arow[-2], edge[0], edge[1])
                builder.quad(arow[-2], edge[1], edge[2], brow[-2])
                builder.triangle(brow[-2], edge[2], edge[3])

            for k in range(3):
                builder.quad(top_edge[k], top_edge[k + 1],
                             bottom_edge[k + 1], bottom_edge[k])
                builder.crease(top_edge[k], top_edge[k + 1])
                builder.crease(bottom_edge[k], bottom_edge[k + 1])

        builder.quad(at[0], ab[0], bb[0], bt[0])

    ribs = [rib_at_station(station) for station in S["wing_sections"]]
    close_end(ribs[0])
    for i in range(len(ribs) - 1):
        bridge_ribs(ribs[i], ribs[i + 1], scallop=(i >= 4))

    transition = hand_rib()
    base = distal_rib(S["hand_base"], False)
    valleys = distal_rib(S["hand_valleys"], True)
    bridge_ribs(ribs[-1], transition)
    bridge_ribs(transition, base)
    bridge_ribs(base, valleys)

    # The tips share their entire proximal boundary with the hand.
    # Each tip is a crowned solid continuation of the same closed surface.
    vt, vb, _ = valleys
    for feather_id, outline in enumerate(S["primary_tips"]):
        k = feather_id * 2
        t0 = feather_id / 6.0
        t1 = (feather_id + 1) / 6.0
        upper_outline = [vt[k]]
        lower_outline = [vb[k]]
        inner = V(S["hand_valleys"][feather_id]).lerp(
            V(S["hand_valleys"][feather_id + 1]), 0.5
        )
        tip = V(outline[2])
        centre = inner.lerp(tip, 0.445)
        centre.z += S["primary_arch"]
        centre.z += (0.5 - feather_id / 5.0) * S["primary_overlap"]

        for j, xyz in enumerate(outline):
            p = V(xyz)
            f = (j + 1) / (len(outline) + 1.0)
            t = lerp(t0, t1, f)
            index = 24.0 - feather_id - f
            length = 210.0 + 85.0 * t + (p.x - inner.x)
            for sign, upper, row in (
                (1.0, 1.0, upper_outline), (-1.0, 0.0, lower_outline)
            ):
                row.append(feather_vertex(
                    p.x, p.y, p.z + sign * S["primary_thickness"] * 0.5,
                    t, upper, index, length, 1.0, 142.0 * t
                ))

        upper_outline.append(vt[k + 2])
        lower_outline.append(vb[k + 2])

        for sign, upper, contour, middle in (
            (1.0, 1.0, upper_outline, vt[k + 1]),
            (-1.0, 0.0, lower_outline, vb[k + 1]),
        ):
            t = 0.5 * (t0 + t1)
            centre_vertex = feather_vertex(
                centre.x, centre.y,
                centre.z + sign * S["primary_thickness"] * 0.60,
                t, upper, 23.5 - feather_id,
                215.0 + 85.0 * t, 1.0, 142.0 * t
            )
            perimeter = contour + [middle]
            for j in range(len(perimeter)):
                builder.triangle(
                    perimeter[j], perimeter[(j + 1) % len(perimeter)],
                    centre_vertex
                )

        for j in range(len(upper_outline) - 1):
            builder.quad(
                upper_outline[j], upper_outline[j + 1],
                lower_outline[j + 1], lower_outline[j]
            )
            builder.crease(upper_outline[j], upper_outline[j + 1])
            builder.crease(lower_outline[j], lower_outline[j + 1])

    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    return builder.finish(name, [WING_MATERIAL], (side * sx, sy, sz))


# ---------------------------------------------------------------------------
# Assemble exactly four objects, with shared materials and no UV layers.
# ---------------------------------------------------------------------------

BODY_MATERIALS = [
    feather_material(),
    eye_material(),
    tuft_material(),
    foot_material(),
]
WING_MATERIAL = wing_material()

flight_body = body()
left_wing = wing(1)
right_wing = wing(-1)
floating_bird = sitting()

for moving in (left_wing, right_wing, floating_bird):
    moving.parent = flight_body
    moving.matrix_parent_inverse = mathutils.Matrix.Identity(4)

objects = (flight_body, left_wing, right_wing, floating_bird)
triangle_count = sum(len(obj.data.polygons) for obj in objects)

if triangle_count > S["triangle_limit"]:
    raise RuntimeError(
        "Triangle budget exceeded: " + str(triangle_count)
    )

for obj in objects:
    if any(len(poly.vertices) != 3 for poly in obj.data.polygons):
        raise RuntimeError("Non-triangular geometry in " + obj.name)
    detail = obj.data.attributes.get("detail")
    if detail is None or detail.domain != "FACE" or detail.data_type != "FLOAT":
        raise RuntimeError("Missing face detail attribute on " + obj.name)
    if len(obj.data.uv_layers):
        raise RuntimeError("Unexpected UV layer on " + obj.name)
