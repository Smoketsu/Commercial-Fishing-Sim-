import bpy
import bmesh
import mathutils
import math
import random


# Long-tailed duck, adult winter drake.
# All design measurements are in millimetres.
# The meshes are converted to metres at construction.
SPECIES = {
    "name": "LongTailedDuck",
    "seed": 71431,
    "shoulder": (45.0, -85.0, 22.0),
    "sitting_origin": (0.0, 0.0, -550.0),

    "colours": {
        "white": (223, 223, 217),
        "white_limit": (229, 228, 222),
        "ivory": (216, 216, 209),
        "throat": (225, 224, 218),
        "face": (151, 145, 134),
        "face_light": (188, 183, 171),
        "cheek": (43, 37, 33),
        "cheek_light": (61, 51, 43),
        "breast": (44, 37, 32),
        "breast_light": (63, 51, 42),
        "mantle": (34, 31, 29),
        "mantle_light": (53, 46, 39),
        "scapular": (151, 156, 156),
        "scapular_light": (219, 220, 215),
        "scapular_dark": (88, 92, 91),
        "scapular_shaft": (196, 198, 194),
        "wing": (43, 37, 33),
        "wing_coverts": (55, 47, 40),
        "wing_tip": (32, 30, 29),
        "wing_under": (65, 62, 58),
        "wing_under_tip": (47, 45, 43),
        "wing_shaft": (91, 79, 66),
        "wing_edge": (83, 70, 58),
        "tail": (30, 28, 27),
        "tail_light": (46, 42, 37),
        "bill": (36, 33, 32),
        "bill_tip": (29, 28, 27),
        "bill_pink": (214, 140, 140),
        "bill_pink_lower": (177, 112, 113),
        "mouth": (30, 27, 27),
        "iris": (153, 83, 38),
        "iris_light": (192, 113, 54),
        "iris_rim": (61, 40, 29),
        "pupil": (23, 22, 21),
    },

    # Station, dorsal Y and Z, ventral Y and Z, half width.
    "flight": {
        "nose": (-228.0, 28.0),
        "head_sections": [
            (-226, -226, 35.0, -226, 21.0,  7.5),
            (-224, -224, 41.5, -224, 16.5, 12.0),
            (-220, -220, 49.5, -220, 12.5, 16.0),
            (-215, -215, 55.5, -215,  9.5, 19.7),
            (-209, -209, 59.5, -209,  7.5, 22.4),
            (-201, -201, 61.5, -201,  6.5, 23.9),
            (-194, -194, 61.0, -194,  6.3, 24.2),
            (-187, -187, 59.0, -187,  6.8, 23.7),
            (-180, -180, 55.0, -180,  7.0, 22.5),
            (-173, -173, 50.5, -173,  6.0, 21.6),
            (-166, -166, 46.5, -166,  3.0, 21.8),
            (-158, -158, 44.7, -158, -1.5, 23.3),
            (-150, -150, 44.6, -150, -7.0, 25.7),
            (-142, -142, 46.0, -142,-13.5, 29.0),
            (-134, -134, 48.8, -134,-20.5, 33.0),
        ],
        "trunk_sections": [
            (-126, -126, 52.0, -126,-27.7, 38.0),
            (-117, -117, 55.5, -117,-35.5, 44.0),
            (-105, -105, 58.5, -105,-44.0, 50.6),
            ( -92,  -92, 60.0,  -92,-50.8, 55.6),
            ( -78,  -78, 60.3,  -78,-54.2, 58.4),
            ( -63,  -63, 59.0,  -63,-55.7, 59.4),
            ( -47,  -47, 56.8,  -47,-55.2, 59.1),
            ( -31,  -31, 53.2,  -31,-52.7, 57.3),
            ( -15,  -15, 48.0,  -15,-48.2, 53.8),
            (   1,    1, 41.8,    1,-41.9, 49.0),
            (  16,   16, 35.7,   16,-34.2, 43.7),
            (  30,   30, 29.4,   30,-26.2, 38.7),
            (  42,   42, 24.3,   42,-18.9, 34.6),
            (  52,   52, 19.9,   52,-12.5, 31.9),
            (  60,   60, 16.3,   60, -7.7, 30.6),
        ],
        "tail_sections": [
            (68, 68, 13.0, 68, -3.5, 30.0),
            (78, 78, 10.4, 78,  0.3, 29.0),
        ],
        "head_segments": 16,
        "trunk_segments": 20,
        "eye_segments": 12,
        "bill_segments": 12,
        "eye": (-204.5, 37.2),
        "face_patch": (-205.0, 32.5, 21.3, 16.2, -0.12),
        "ear_patch": (-176.8, 22.2, 14.1, 15.3, -0.20),
        "bill_offset": (0.0, 0.0),
        "bill_pitch": 0.0,
        "tail_z": 5.5,
        "tail_y": 78.0,
        "tail_rise": 2.8,
        "streamer_start": (77.0, 6.8),
        "streamer_length": 173.0,
        "streamer_pitch": 5.0,
        "streamer_curve": 3.1,
    },

    # The neck turns through a continuous set of oblique sections.
    # The breast carries the waterline and the folded wing is part
    # of the lateral contour of the same closed surface.
    "sitting": {
        "nose": (-157.0, 139.0),
        "head_sections": [
            (-226, -155.0,146.0,-155.0,132.0, 7.5),
            (-224, -153.0,152.5,-153.0,127.5,12.0),
            (-220, -149.0,160.0,-149.0,123.0,16.0),
            (-215, -144.0,165.3,-144.0,120.0,19.7),
            (-209, -138.0,168.7,-138.0,117.8,22.4),
            (-201, -130.0,170.0,-130.0,116.7,23.9),
            (-194, -122.0,169.4,-125.0,115.8,24.2),
            (-187, -115.0,166.3,-122.0,113.3,24.0),
            (-180, -108.0,160.5,-121.0,109.2,23.4),
            (-173, -102.5,152.5,-122.0,103.8,23.0),
            (-170, -100.8,147.0,-123.3,100.7,23.1),
            (-166,  -99.6,141.0,-125.0, 97.0,23.7),
            (-162,  -99.1,135.5,-127.2, 93.2,24.5),
            (-158,  -98.9,129.5,-129.9, 89.3,25.7),
            (-150,  -98.3,118.5,-135.4, 81.5,29.0),
            (-142,  -97.1,108.3,-140.6, 73.1,33.2),
            (-134,  -95.1, 98.7,-144.4, 64.0,37.8),
        ],
        "trunk_sections": [
            (-126, -91.5,91.0,-146.0, 53.0,42.5),
            (-117, -85.0,85.4,-145.0, 39.5,47.5),
            (-105, -75.0,81.0,-141.0, 23.0,52.8),
            ( -92, -63.0,78.8,-131.0,  5.0,56.4),
            ( -78, -48.0,77.0,-115.0,-14.5,58.2),
            ( -63, -32.0,76.0, -91.0,-31.0,59.0),
            ( -47, -14.0,75.0, -62.0,-41.0,59.2),
            ( -31,   4.0,74.0, -33.0,-45.0,58.0),
            ( -15,  21.0,72.0,  -6.0,-45.0,55.5),
            (   1,  39.0,69.0,  18.0,-41.6,51.8),
            (  16,  55.0,65.0,  39.0,-34.0,47.1),
            (  30,  70.0,61.0,  57.0,-24.0,42.0),
            (  42,  82.0,57.0,  73.0,-12.0,37.1),
            (  52,  92.0,53.0,  85.0,  0.0,33.9),
            (  60, 100.0,50.5,  95.0, 10.0,31.5),
        ],
        "tail_sections": [
            (68, 110, 49.5, 107, 23.0, 30.0),
            (78, 120, 48.0, 119, 35.0, 29.0),
        ],
        "head_segments": 20,
        "trunk_segments": 36,
        "eye_segments": 14,
        "bill_segments": 14,
        "eye": (-133.5, 146.6),
        "face_patch": (-134.0, 142.3, 20.5, 16.0, -0.10),
        "ear_patch": (-113.8, 129.0, 11.8, 15.2, 0.24),
        "bill_offset": (71.0, 110.8),
        "bill_pitch": 0.035,
        "tail_z": 41.5,
        "tail_y": 120.0,
        "tail_rise": 6.5,
        "streamer_start": (119.0, 44.1),
        "streamer_length": 173.0,
        "streamer_pitch": 25.0,
        "streamer_curve": 3.5,
    },

    # Bill station, centre height, half width, upper and lower depth.
    "bill": [
        (-249.2, 17.5,  3.8, 2.15, 1.55),
        (-247.0, 17.9,  6.8, 3.10, 2.30),
        (-243.0, 18.7,  8.3, 3.70, 2.70),
        (-238.0, 19.8,  8.9, 4.35, 3.05),
        (-232.0, 21.0,  9.2, 5.10, 3.45),
        (-227.0, 22.5,  9.6, 6.30, 4.10),
        (-222.0, 24.4, 10.3, 7.50, 4.80),
        (-217.0, 26.0, 10.0, 8.10, 5.40),
    ],
    "bill_tip": (-250.0, 17.4),
    "bill_end": (-214.0, 26.5),
    "bill_band": (-243.5, -230.2),
    "eye_radius": 3.48,
    "eye_inner_radius": 2.50,
    "eye_burial": 0.19,
    "eye_height": 0.46,
    "eye_inner_height": 0.32,

    "tail_outline": [109.0, 102.0, 105.0, 98.0, 100.0,
                     93.0, 95.0, 86.5, 83.0],
    "tail_half_width": 27.6,
    "tail_edge_depth": 0.72,
    "streamer_stations": [0.0, 0.075, 0.165, 0.29, 0.43,
                          0.58, 0.73, 0.865, 0.957],
    "streamer_widths": [4.35, 4.25, 4.05, 3.9, 3.7,
                        3.35, 2.95, 2.32, 1.38],
    "streamer_depths": [1.32, 1.22, 1.10, 1.01, 0.94,
                        0.85, 0.75, 0.62, 0.48],
    "streamer_separation": (3.9, 4.5, 2.0),
    "streamer_segments": 6,

    # Leading X,Y, uncut trailing X,Y, section half depth,
    # camber and reference height.
    "wing_root": [
        (19.5, -94.0, 20.0, -76.0, 4.2, 0.7, 22.0),
        (23.5,-106.0, 24.0, -65.0, 6.4, 1.7, 22.0),
        (30.0,-118.0, 31.0, -51.0, 7.7, 2.8, 21.8),
        (40.0,-126.0, 41.0, -39.0, 8.0, 3.5, 21.5),
    ],
    "wing_arm": [
        ( 52.0,-130.0,  53.0,-33.0, 7.6, 4.2, 21.0),
        ( 65.0,-131.0,  67.0,-33.8, 7.2, 4.6, 20.5),
        ( 79.0,-132.0,  82.0,-35.1, 6.9, 5.0, 20.0),
        ( 92.0,-132.7,  96.0,-36.7, 6.7, 5.1, 19.8),
        (106.0,-133.4, 111.0,-38.2, 6.5, 5.2, 19.8),
        (120.0,-133.9, 126.0,-40.0, 6.3, 5.2, 20.0),
        (134.0,-134.0, 141.0,-42.0, 6.1, 5.1, 20.3),
        (148.0,-133.2, 156.0,-44.1, 6.0, 5.0, 20.6),
        (161.0,-131.7, 172.0,-45.1, 5.9, 4.8, 21.0),
        (176.0,-129.3, 189.0,-43.7, 5.7, 4.6, 21.5),
        (190.0,-126.0, 208.0,-40.0, 5.5, 4.5, 22.0),
    ],
    "wing_hand": [
        (190.0,-126.0, 208.0,-40.0, 5.5, 4.5, 22.0),
        (206.0,-120.6, 237.0,-33.0, 5.2, 4.2, 22.4),
        (225.0,-113.0, 265.0,-26.5, 4.9, 3.9, 22.9),
        (246.0,-103.2, 293.0,-20.5, 4.5, 3.6, 23.3),
        (269.0, -91.7, 319.0,-16.5, 4.0, 3.2, 23.6),
        (294.0, -78.3, 341.0,-16.7, 3.4, 2.7, 23.7),
        (322.0, -60.0, 354.0,-21.0, 2.5, 1.8, 23.5),
    ],
    "wing_notches": [0.985, 0.952, 0.918, 0.888,
                     0.847, 0.812, 0.882],
    "wing_tip_rail": (341.0, -44.0, 358.1, -23.0, 1.55, 0.9, 23.0),
    "wing_root_pole": (17.0, -85.0, 22.0),
    "wing_tip_pole": (360.0, -26.0, 22.6),
    "airfoil": [
        (0.000,  0.00, 0.50),
        (0.040,  0.73, 0.94),
        (0.155,  1.00, 1.00),
        (0.385,  0.88, 1.00),
        (0.660,  0.49, 1.00),
        (1.000,  0.00, 1.00),
        (1.000,  0.00, 0.00),
        (0.540, -0.49, 0.00),
        (0.170, -0.96, 0.00),
        (0.043, -0.72, 0.05),
    ],
    "trailing_half_depth": 0.94,
    "arm_scallop": (0.979, 0.991),
    "primary_tip_fractions": [0.989, 0.997, 0.985, 1.0, 0.995, 0.992],
    "primary_positions": [
        (0.30, 0.66), (0.32, 0.70), (0.28, 0.67),
        (0.34, 0.71), (0.32, 0.73), (0.36, 0.74),
    ],

    "breast_front": -121.0,
    "breast_back": -46.0,
    "mantle_front": -130.0,
    "mantle_limit": 0.329,
    "folded_start": -108.0,
    "folded_end": 73.0,
    "shoulder_swelling": 3.5,
    "folded_swelling": 3.5,
    "feather_head_pitch": 5.7,
    "feather_body_pitch": 12.5,
    "feather_head_width": 5.0,
    "feather_body_width": 10.3,
    "body_bump": 0.00022,
    "wing_bump": 0.00025,
    "bill_bump": 0.000033,

    # Start, end, root latitude, tip latitude, half width, bow, lightness.
    "scapulars": [
        (-99,   7, 0.302, 0.402, 0.029, -0.010, 0.33),
        (-82,  39, 0.298, 0.403, 0.027, -0.016, 0.66),
        (-97,  18, 0.261, 0.351, 0.033, -0.007, 0.43),
        (-77,  54, 0.249, 0.364, 0.030, -0.019, 0.77),
        (-91,  40, 0.212, 0.326, 0.031, -0.020, 0.72),
        (-105,  6, 0.180, 0.268, 0.037, -0.008, 0.39),
        (-85,  49, 0.165, 0.295, 0.029, -0.023, 0.86),
        (-68,  57, 0.137, 0.254, 0.026, -0.022, 0.67),
        (-94,  25, 0.117, 0.213, 0.031, -0.014, 0.74),
        (-75,  39, 0.091, 0.196, 0.025, -0.019, 0.57),
    ],
    "folded_feathers": [
        (-66, 72, 0.444, 0.312, 0.044, 0.052, 0.16),
        (-79, 64, 0.433, 0.340, 0.046, 0.050, 0.25),
        (-88, 52, 0.411, 0.360, 0.043, 0.040, 0.31),
        (-93, 39, 0.390, 0.368, 0.046, 0.034, 0.41),
        (-88, 24, 0.358, 0.354, 0.040, 0.030, 0.52),
    ],
}

random.seed(SPECIES["seed"])
V = mathutils.Vector
PI = math.pi
TAU = math.tau
MM = 0.001
MATERIALS = {}


def lerp(a, b, t):
    return a + (b - a) * t


def sat(x):
    return min(1.0, max(0.0, x))


def smooth(a, b, x):
    t = sat((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def row_lerp(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def rgb(key):
    def linear(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in SPECIES["colours"][key]) + (1.0,)


class MeshBuilder:
    def __init__(self):
        self.vertices = []
        self.tract = []
        self.grain = []
        self.faces = []
        self.face_material = []
        self.details = []
        self.sharp = set()

    def vertex(self, position, tract, grain=(0.0, 0.0, 0.0)):
        self.vertices.append(V(position))
        self.tract.append(tuple(float(v) for v in tract))
        self.grain.append(tuple(float(v) for v in grain))
        return len(self.vertices) - 1

    def triangle(self, a, b, c, material):
        if len({a, b, c}) < 3:
            return

        detail = 0.2
        if material == "eye":
            detail = 1.0
        elif material == "bill":
            detail = 0.45
        elif material in ("body", "sitting"):
            station = sum(self.tract[i][0] for i in (a, b, c)) / 3.0
            latitude = sum(self.tract[i][1] for i in (a, b, c)) / 3.0
            if station < -170.0 and 0.16 < latitude < 0.86:
                detail = 0.45

        self.faces.append((a, b, c))
        self.face_material.append(material)
        self.details.append(detail)

    def quad(self, a, b, c, d, material):
        if a == d:
            self.triangle(a, b, c, material)
            return
        if b == c:
            self.triangle(a, b, d, material)
            return

        ac = (self.vertices[a] - self.vertices[c]).length_squared
        bd = (self.vertices[b] - self.vertices[d]).length_squared
        if ac <= bd:
            self.triangle(a, b, c, material)
            self.triangle(a, c, d, material)
        else:
            self.triangle(a, b, d, material)
            self.triangle(b, c, d, material)

    def join_rings(self, first, second, material):
        n, m = len(first), len(second)
        i = j = 0
        while i < n or j < m:
            a = first[i % n]
            b = second[j % m]
            ta = (i + 1) * m
            tb = (j + 1) * n
            if ta == tb:
                self.quad(
                    a, first[(i + 1) % n],
                    second[(j + 1) % m], b, material
                )
                i += 1
                j += 1
            elif ta < tb:
                self.triangle(a, first[(i + 1) % n], b, material)
                i += 1
            else:
                self.triangle(a, second[(j + 1) % m], b, material)
                j += 1

    def cap(self, ring, pole, material, start=False):
        for i, a in enumerate(ring):
            b = ring[(i + 1) % len(ring)]
            if start:
                self.triangle(pole, b, a, material)
            else:
                self.triangle(pole, a, b, material)

    def mark_sharp(self, a, b):
        self.sharp.add(tuple(sorted((a, b))))

    def orient(self, start):
        origin = self.vertices[self.faces[start][0]]
        volume = 0.0
        for a, b, c in self.faces[start:]:
            pa = self.vertices[a] - origin
            pb = self.vertices[b] - origin
            pc = self.vertices[c] - origin
            volume += pa.dot(pb.cross(pc))
        if volume < 0:
            for i in range(start, len(self.faces)):
                a, b, c = self.faces[i]
                self.faces[i] = (a, c, b)

    def skin_x(self, y, z, start, end):
        best = -1.0
        for tri in self.faces[start:end]:
            a, b, c = (self.vertices[i] for i in tri)
            if max(a.x, b.x, c.x) < 0.0:
                continue

            dy1, dz1 = b.y - a.y, b.z - a.z
            dy2, dz2 = c.y - a.y, c.z - a.z
            det = dy1 * dz2 - dy2 * dz1
            if abs(det) < 1.0e-9:
                continue

            u = ((y - a.y) * dz2 - (z - a.z) * dy2) / det
            v = (dy1 * (z - a.z) - dz1 * (y - a.y)) / det
            if u >= -1.0e-5 and v >= -1.0e-5 and u + v <= 1.00001:
                x = a.x + u * (b.x - a.x) + v * (c.x - a.x)
                best = max(best, x)

        if best < 0:
            raise RuntimeError("Eye placement is outside the cheek")
        return best

    def finish(self, name, origin=(0.0, 0.0, 0.0),
               offset=(0.0, 0.0, 0.0)):
        origin = V(origin)
        offset = V(offset)
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(
            [tuple((p - origin) * MM) for p in self.vertices],
            [], self.faces
        )
        mesh.update()

        slots = list(dict.fromkeys(self.face_material))
        for key in slots:
            mesh.materials.append(MATERIALS[key])
        indices = {key: i for i, key in enumerate(slots)}

        for poly, key in zip(mesh.polygons, self.face_material):
            poly.material_index = indices[key]
            poly.use_smooth = True

        for name_attr, values in (
            ("tract", self.tract),
            ("grain", self.grain),
            ("anatomy", self.vertices),
        ):
            attr = mesh.attributes.new(name_attr, "FLOAT_VECTOR", "POINT")
            attr.data.foreach_set(
                "vector", [float(v) for p in values for v in p]
            )

        detail = mesh.attributes.new("detail", "FLOAT", "FACE")
        detail.data.foreach_set("value", self.details)

        if self.sharp:
            sharp = mesh.attributes.get("sharp_edge")
            if sharp is None:
                sharp = mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
            for edge in mesh.edges:
                if tuple(sorted(edge.vertices)) in self.sharp:
                    sharp.data[edge.index].value = True

        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = (origin + offset) * MM
        return obj


def body_section(builder, section, count, perched, dorsal_u, ventral_u):
    s, yd, zd, yv, zv, radius = section
    ring = []
    trunk = smooth(-167.0, -92.0, s)
    feather_width = lerp(
        SPECIES["feather_head_width"],
        SPECIES["feather_body_width"], trunk
    )

    for i in range(count):
        angle = TAU * i / count
        sn, cs = math.sin(angle), math.cos(angle)
        a = math.acos(max(-1.0, min(1.0, cs))) / PI
        side = 1.0 if sn >= 0.0 else -1.0
        blend = 0.5 + 0.5 * cs
        y = lerp(yv, yd, blend)
        z = lerp(zv, zd, blend)
        x = radius * sn

        shoulder = (
            SPECIES["shoulder_swelling"] *
            bell(s, -86.0, 33.0) * bell(a, 0.352, 0.139)
        )
        x += side * shoulder * abs(sn)
        z += shoulder * cs * 0.57

        if perched:
            envelope = (
                smooth(-126.0, -88.0, s)
                * (1.0 - smooth(35.0, 77.0, s))
            )
            f = sat((s + 108.0) / 181.0)
            arch = 4.0 * f * (1.0 - f)
            mid = 0.327 + 0.059 * arch - 0.037 * f
            bulge = (
                SPECIES["folded_swelling"] * envelope *
                bell(a, mid, 0.145)
            )
            fold = 0.79 * envelope * bell(a, mid + 0.147, 0.033)
            x += side * (bulge - fold) * abs(sn)
            z += (0.79 * bulge - 0.53 * fold) * cs

            for data in SPECIES["scapulars"] + SPECIES["folded_feathers"]:
                start, end, a0, a1, width, bow, light = data
                t = (s - start) / (end - start)
                if 0.0 < t < 1.0:
                    curve = 4.0 * t * (1.0 - t)
                    centre = lerp(a0, a1, t) + bow * curve
                    if data in SPECIES["scapulars"]:
                        centre += 0.017 * t
                    w = width * (0.55 + 0.45 * math.sin(PI * t))
                    lift = (
                        0.43 * curve ** 0.75 *
                        bell(a, centre, max(w, 0.009))
                    )
                    x += side * lift * abs(sn)
                    z += lift * cs

        else:
            fullness = (
                1.15 * bell(s, -85.0, 38.0)
                * bell(a, 0.421, 0.085)
            )
            x += side * fullness * abs(sn)

        depth = 0.5 * math.hypot(yd - yv, zd - zv)
        actual_radius = 0.61 * radius + 0.39 * depth
        reference_radius = lerp(23.0, 52.5, trunk)
        effective_radius = lerp(reference_radius, actual_radius, 0.57)
        effective_radius *= 1.0 - 0.37 * smooth(32.0, 82.0, s)

        across = a * PI * effective_radius / feather_width
        along = lerp(ventral_u, dorsal_u, blend)
        along += 0.13 * math.sin(a * PI)
        along += trunk * 0.14 * math.sin(a * PI * 2.0)

        ring.append(builder.vertex(
            (x, y, z),
            (s, a, x),
            (along, across, x * 0.028)
        ))

    return ring


def close_short_tail(builder, previous, pose, material, u):
    ring = []
    n = 32
    width = SPECIES["tail_half_width"]
    depth = SPECIES["tail_edge_depth"]

    for i in range(n):
        angle = TAU * i / n
        cs = math.cos(angle)
        k = i if i <= 8 else 16 - i if i <= 24 else i - 32
        station = SPECIES["tail_outline"][abs(k)]
        f = (station - 78.0) / 32.0
        xf = math.sin(k * PI / 16.0)

        x = width * xf
        y = pose["tail_y"] + station - 78.0
        z = (
            pose["tail_z"] + pose["tail_rise"] * f
            - 1.6 * abs(xf) ** 1.7 + cs * depth
        )
        a = math.acos(max(-1.0, min(1.0, cs))) / PI

        ring.append(builder.vertex(
            (x, y, z), (station, a, x),
            (u + (station - 78.0) / 12.0, a * 5.0, x * 0.028)
        ))

    builder.join_rings(previous, ring, material)
    for k in range(-8, 8):
        a = ring[k % n]
        b = ring[(k + 1) % n]
        c = ring[(16 - k - 1) % n]
        d = ring[(16 - k) % n]
        builder.quad(a, b, c, d, material)
        builder.mark_sharp(a, b)
        builder.mark_sharp(c, d)


def make_core(builder, pose, perched):
    material = "sitting" if perched else "body"
    start = len(builder.faces)
    ny, nz = pose["nose"]
    nose = builder.vertex((0.0, ny, nz), (-228.0, 0.5, 0.0))

    sections = (
        [(r, pose["head_segments"]) for r in pose["head_sections"]]
        + [(r, pose["trunk_segments"]) for r in pose["trunk_sections"]]
        + [(pose["tail_sections"][0], 20),
           (pose["tail_sections"][1], 32)]
    )

    previous = None
    last = None
    dorsal_u = ventral_u = 0.0

    for section, count in sections:
        if last is not None:
            pitch = lerp(
                SPECIES["feather_head_pitch"],
                SPECIES["feather_body_pitch"],
                smooth(-167.0, -92.0, section[0])
            )
            da = math.hypot(section[1] - last[1], section[2] - last[2])
            db = math.hypot(section[3] - last[3], section[4] - last[4])
            mean = 0.5 * (da + db)
            dorsal_u += lerp(mean, da, 0.40) / pitch
            ventral_u += lerp(mean, db, 0.40) / pitch

        ring = body_section(
            builder, section, count, perched, dorsal_u, ventral_u
        )
        if previous is None:
            builder.cap(ring, nose, material, start=True)
        else:
            builder.join_rings(previous, ring, material)
        previous = ring
        last = section

    close_short_tail(
        builder, previous, pose, material,
        0.5 * (dorsal_u + ventral_u)
    )
    builder.orient(start)
    return start, len(builder.faces)


def make_bill(builder, pose):
    start = len(builder.faces)
    n = pose["bill_segments"]
    oy, oz = pose["bill_offset"]

    def position(x, y, z):
        return (x, y + oy, z + oz + (y + 220.0) * pose["bill_pitch"])

    sy, sz = SPECIES["bill_tip"]
    front = builder.vertex(position(0.0, sy, sz), (sy, 0.05, 0.0))
    previous = None

    for station, centre, width, upper, lower in SPECIES["bill"]:
        ring = []
        for i in range(n):
            a = TAU * i / n
            sn, cs = math.sin(a), math.cos(a)
            x = width * math.copysign(abs(sn) ** 0.82, sn)
            depth = upper if cs >= 0.0 else lower
            height = math.copysign(abs(cs) ** 0.78, cs)
            z = centre + depth * height
            y = station + 0.65 * sn * sn
            ring.append(builder.vertex(
                position(x, y, z),
                (station, height, x / width),
                ((station + 250.0) * 0.45, x * 0.5, height * 2.0)
            ))

        if previous is None:
            builder.cap(ring, front, "bill", start=True)
        else:
            builder.join_rings(previous, ring, "bill")
        previous = ring

    ey, ez = SPECIES["bill_end"]
    end = builder.vertex(
        position(0.0, ey, ez), (ey, 0.0, 0.0), (16.2, 0.0, 0.0)
    )
    builder.cap(previous, end, "bill")
    builder.orient(start)


def make_eye(builder, pose, side, skin_range):
    start = len(builder.faces)
    y0, z0 = pose["eye"]
    n = pose["eye_segments"]
    radius = SPECIES["eye_radius"]
    inner = SPECIES["eye_inner_radius"]

    def eye_point(dy, dz, relief, radial):
        y, z = y0 + dy, z0 + dz
        x = builder.skin_x(y, z, *skin_range) + relief
        return builder.vertex(
            (side * x, y, z),
            (radial, dy / radius, dz / radius),
            (dy * 0.3, dz * 0.3, float(side))
        )

    back = eye_point(0.0, 0.0, -1.25, 1.2)
    outer_ring = []
    inner_ring = []

    for i in range(n):
        a = TAU * i / n
        dy, dz = math.sin(a), math.cos(a) * 0.97
        outer_ring.append(eye_point(
            radius * dy, radius * dz,
            -SPECIES["eye_burial"], 1.0
        ))
        inner_ring.append(eye_point(
            inner * dy, inner * dz,
            SPECIES["eye_inner_height"], inner / radius
        ))

    centre = eye_point(0.0, 0.0, SPECIES["eye_height"], 0.0)
    builder.cap(outer_ring, back, "eye", start=True)
    builder.join_rings(outer_ring, inner_ring, "eye")
    builder.cap(inner_ring, centre, "eye")
    builder.orient(start)


def make_streamer(builder, pose, side):
    start = len(builder.faces)
    y0, z0 = pose["streamer_start"]
    length = pose["streamer_length"] - (1.65 if side < 0 else 0.0)
    pitch = math.radians(pose["streamer_pitch"])
    curve = pose["streamer_curve"]
    separation = SPECIES["streamer_separation"]
    count = SPECIES["streamer_segments"]

    def spine(t):
        q = max(0.0, t)
        sep = lerp(separation[0], separation[1], smooth(0.0, 0.4, q))
        sep = lerp(sep, separation[2], smooth(0.46, 1.0, q))
        x = side * sep + 0.70 * math.sin(PI * q)
        y = y0 + length * math.cos(pitch) * t
        z = z0 + length * math.sin(pitch) * t
        z += curve * (t * t - t) * 2.0
        z += side * 0.46 * math.sin(PI * q)
        return V((x, y, z))

    root = builder.vertex(
        spine(-0.026), (-0.026, 0.0, float(side)),
        (-0.2, 0.0, float(side))
    )
    previous = None

    for t, width, depth in zip(
        SPECIES["streamer_stations"],
        SPECIES["streamer_widths"],
        SPECIES["streamer_depths"]
    ):
        centre = spine(t)
        tangent = (spine(t + 0.001) - spine(t - 0.001)).normalized()
        across = V((1.0, 0.0, 0.0))
        across = (across - tangent * across.dot(tangent)).normalized()
        normal = across.cross(tangent).normalized()
        twist = side * (0.035 + 0.10 * t)
        horizontal = across * math.cos(twist) + normal * math.sin(twist)
        vertical = normal * math.cos(twist) - across * math.sin(twist)
        ring = []

        for i in range(count):
            a = TAU * i / count
            sn, cs = math.sin(a), math.cos(a)
            p = centre + horizontal * (width * sn)
            p += vertical * (depth * cs - 0.20 * sn * sn)
            ring.append(builder.vertex(
                p, (t, sn, float(side)),
                (t * 12.0, sn * 2.5, float(side))
            ))

        if previous is None:
            builder.cap(ring, root, "streamer", start=True)
        else:
            builder.join_rings(previous, ring, "streamer")
        previous = ring

    tip = builder.vertex(
        spine(1.0), (1.0, 0.0, float(side)), (12.0, 0.0, float(side))
    )
    builder.cap(previous, tip, "streamer")
    builder.orient(start)


def body():
    pose = SPECIES["flight"]
    builder = MeshBuilder()
    skin_range = make_core(builder, pose, False)
    make_bill(builder, pose)

    for side in (1, -1):
        make_eye(builder, pose, side, skin_range)
        make_streamer(builder, pose, side)

    return builder.finish(SPECIES["name"])


def wing(side):
    builder = MeshBuilder()
    shoulder = SPECIES["shoulder"]
    pivot = (side * shoulder[0], shoulder[1], shoulder[2])
    rng = random.Random(SPECIES["seed"] + 67)
    stations = []

    for i, rail in enumerate(SPECIES["wing_root"]):
        stations.append((rail, 1.0, -1.35 + i * 0.325))

    arm = SPECIES["wing_arm"]
    for i in range(len(arm) - 1):
        cutoff = rng.uniform(*SPECIES["arm_scallop"])
        stations.append((arm[i], cutoff, float(i)))
        t = rng.uniform(0.43, 0.58)
        stations.append((
            row_lerp(arm[i], arm[i + 1], t),
            1.0, i + 0.5
        ))

    hand = SPECIES["wing_hand"]
    notches = SPECIES["wing_notches"]
    stations.append((hand[0], notches[0], 10.0))

    for i in range(len(hand) - 1):
        a, b = hand[i], hand[i + 1]
        t1, t2 = SPECIES["primary_positions"][i]
        length = SPECIES["primary_tip_fractions"][i]
        stations.append((
            row_lerp(a, b, t1), length - 0.027, 10.0 + i + t1
        ))
        stations.append((
            row_lerp(a, b, t2), length, 10.0 + i + t2
        ))
        stations.append((b, notches[i + 1], 11.0 + i))

    stations.append((SPECIES["wing_tip_rail"], 0.994, 16.57))

    root = SPECIES["wing_root_pole"]
    root_index = builder.vertex(
        (side * root[0], root[1], root[2]),
        (-1.8, 0.4, 0.5), (-1.8, 1.6, float(side))
    )
    previous = None

    for rail, cutoff, rank in stations:
        lx, ly, tx, ty, thickness, camber, zref = rail
        ring = []

        for index, (chord, height, upper) in enumerate(SPECIES["airfoil"]):
            f = cutoff if chord >= 0.999 else chord
            x = lerp(lx, tx, f)
            y = lerp(ly, ty, f)
            hand_factor = smooth(180.0, 335.0, lx)
            arch = 4.0 * f * (1.0 - f)
            z = zref + camber * arch

            if index in (5, 6):
                depth = min(
                    SPECIES["trailing_half_depth"], 0.47 * thickness
                )
                z += depth if index == 5 else -depth
                z += 0.21 * math.sin(rank * TAU + 0.5)
            else:
                z += thickness * height

            z -= hand_factor * (f - 0.35) * 1.9
            z += 0.24 * math.sin(PI * f) * math.sin(rank * 1.16)

            ring.append(builder.vertex(
                (side * x, y, z),
                (rank, f, upper),
                (rank, f * 7.5, side * 0.65 + upper * 0.25)
            ))

        if previous is None:
            builder.cap(ring, root_index, "wing", start=True)
        else:
            builder.join_rings(previous, ring, "wing")
            builder.mark_sharp(previous[5], ring[5])
            builder.mark_sharp(previous[6], ring[6])
        previous = ring

    end = SPECIES["wing_tip_pole"]
    tip = builder.vertex(
        (side * end[0], end[1], end[2]),
        (17.0, 0.91, 0.5), (17.0, 6.8, float(side))
    )
    builder.cap(previous, tip, "wing")
    builder.orient(0)

    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    return builder.finish(name, origin=pivot)


def sitting():
    pose = SPECIES["sitting"]
    builder = MeshBuilder()
    skin_range = make_core(builder, pose, True)
    make_bill(builder, pose)

    for side in (1, -1):
        make_eye(builder, pose, side, skin_range)
        make_streamer(builder, pose, side)

    obj = builder.finish("Move_Sitting", offset=SPECIES["sitting_origin"])
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Shader construction.
# All feather coordinates are carried by persistent mesh attributes.
# ---------------------------------------------------------------------------

class Scalar:
    def __init__(self, graph, socket):
        self.g = graph
        self.socket = socket

    def __add__(self, b):
        return self.g.math("ADD", self, b)

    def __radd__(self, b):
        return self.g.math("ADD", b, self)

    def __sub__(self, b):
        return self.g.math("SUBTRACT", self, b)

    def __rsub__(self, b):
        return self.g.math("SUBTRACT", b, self)

    def __mul__(self, b):
        return self.g.math("MULTIPLY", self, b)

    def __rmul__(self, b):
        return self.g.math("MULTIPLY", b, self)

    def __truediv__(self, b):
        return self.g.math("DIVIDE", self, b)

    def __rtruediv__(self, b):
        return self.g.math("DIVIDE", b, self)

    def __neg__(self):
        return self.g.math("MULTIPLY", self, -1.0)

    def __abs__(self):
        return self.g.math("ABSOLUTE", self)

    def square(self):
        return self * self

    def floor(self):
        return self.g.math("FLOOR", self)

    def fract(self):
        return self.g.math("FRACT", self)

    def sin(self):
        return self.g.math("SINE", self)

    def maximum(self, value):
        return self.g.math("MAXIMUM", self, value)

    def minimum(self, value):
        return self.g.math("MINIMUM", self, value)

    def power(self, value):
        return self.g.math("POWER", self, value)

    def clamp(self):
        return self.maximum(0.0).minimum(1.0)


class Graph:
    def __init__(self, name, diffuse):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = rgb(diffuse)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()

    def node(self, node_type, label=""):
        n = self.nodes.new(node_type)
        if label:
            n.label = label
        return n

    def bind(self, socket, source):
        if isinstance(source, Scalar):
            source = source.socket
        if isinstance(source, (int, float)):
            socket.default_value = float(source)
        elif isinstance(source, (tuple, list)):
            socket.default_value = source
        else:
            self.links.new(source, socket)

    def math(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.bind(n.inputs[0], a)
        if b is not None:
            self.bind(n.inputs[1], b)
        return Scalar(self, n.outputs[0])

    def smooth(self, low, high, value):
        n = self.node("ShaderNodeMapRange")
        n.data_type = "FLOAT"
        n.interpolation_type = "SMOOTHSTEP"
        n.clamp = True
        self.bind(n.inputs[0], value)
        self.bind(n.inputs[1], low)
        self.bind(n.inputs[2], high)
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return Scalar(self, n.outputs[0])

    def vector(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, value in enumerate((x, y, z)):
            self.bind(n.inputs[i], value)
        return n.outputs[0]

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_type = "GEOMETRY"
        n.attribute_name = name
        split = self.node("ShaderNodeSeparateXYZ")
        self.bind(split.inputs[0], n.outputs["Vector"])
        return tuple(Scalar(self, split.outputs[i]) for i in range(3))

    def noise(self, x, y, z, scale=1.0, detail=2.0, roughness=0.53):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        self.bind(n.inputs["Vector"], self.vector(x, y, z))
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        if "Distortion" in n.inputs:
            n.inputs["Distortion"].default_value = 0.0
        return Scalar(self, n.outputs["Fac"])

    def hash(self, x, y, z=0.0):
        n = self.node("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = "3D"
        self.bind(n.inputs["Vector"], self.vector(x, y, z))
        return Scalar(self, n.outputs["Value"])

    def mix(self, factor, a, b):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        n.use_clamp = False
        self.bind(n.inputs[0], factor)
        self.bind(n.inputs[1], rgb(a) if isinstance(a, str) else a)
        self.bind(n.inputs[2], rgb(b) if isinstance(b, str) else b)
        return n.outputs[0]

    def scale_colour(self, colour, amount):
        n = self.node("ShaderNodeVectorMath")
        n.operation = "SCALE"
        if isinstance(colour, str):
            colour = rgb(colour)[:3]
        self.bind(n.inputs[0], colour)
        self.bind(n.inputs["Scale"], amount)
        return n.outputs[0]

    def limit_colour(self, colour):
        n = self.node("ShaderNodeVectorMath")
        n.operation = "MINIMUM"
        self.bind(n.inputs[0], colour)
        self.bind(n.inputs[1], rgb("white_limit")[:3])
        return n.outputs[0]

    def finish(self, colour, roughness, height=None, distance=0.0):
        shader = self.node("ShaderNodeBsdfPrincipled", "Opaque surface")
        shader.inputs["Metallic"].default_value = 0.0
        self.bind(shader.inputs["Base Color"], colour)
        self.bind(shader.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump", "Feather and vane relief")
            bump.inputs["Strength"].default_value = 0.63
            bump.inputs["Distance"].default_value = distance
            self.bind(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], shader.inputs["Normal"])

        output = self.node("ShaderNodeOutputMaterial")
        self.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
        self.layout()
        return self.mat

    def layout(self):
        cache = {}

        def depth(node):
            key = node.as_pointer()
            if key in cache:
                return cache[key]
            cache[key] = 0
            upstream = [
                depth(link.from_node)
                for socket in node.inputs if socket.is_linked
                for link in socket.links
            ]
            result = 1 + max(upstream) if upstream else 0
            cache[key] = result
            return result

        rows = {}
        for n in self.nodes:
            d = depth(n)
            i = rows.get(d, 0)
            n.location = (d * 210.0, -i * 245.0)
            rows[d] = i + 1


def surface_feathers(g, u, v, seed):
    # Distorted, staggered rows of overlapping rounded contour feathers.
    drift = g.noise(
        u * 0.29, v * 0.35, seed, detail=2.0
    ) - 0.5
    skew = g.noise(
        u * 0.49, v * 0.31, seed + 3.7, detail=2.0
    ) - 0.5
    soft = g.noise(
        u * 1.08, v * 1.12, seed + 5.1, detail=1.8
    ) - 0.5

    length = u + 0.62 * drift + 0.15 * skew + 0.07 * soft
    across = v + 0.58 * skew + 0.19 * drift
    row = length.floor()
    local = length.fract()

    def row_data(number):
        offset = g.hash(number, 19.7, 4.3)
        lateral = across + offset * 0.83 + number * 0.37
        cell = lateral.floor()
        q = lateral.fract() - 0.5
        tone = g.hash(number, cell, 1.74)
        size = g.hash(cell, number, 7.11)
        width = 0.91 + 0.18 * size
        shaped = ((q * 2.0 / width).square()).minimum(1.12)
        tip = 0.67 - 0.345 * shaped + 0.18 * (tone - 0.5)
        side = 1.0 - g.smooth(0.31, 0.51, abs(q))
        return tone, size, tip, side

    tone, size, tip, width = row_data(row)
    next_tone, next_size, next_tip, next_width = row_data(row + 1.0)

    d = local - tip
    transition = g.smooth(-0.085, 0.105, d)
    fade = (
        g.smooth(0.0, 0.12, local) *
        (1.0 - g.smooth(0.88, 1.0, local))
    )
    shadow = (
        g.smooth(-0.025, 0.085, d) *
        (1.0 - g.smooth(0.085, 0.29, d)) * fade
    )
    lip = (
        g.smooth(-0.245, -0.070, d) *
        (1.0 - g.smooth(-0.070, 0.075, d)) * fade
    )
    variation = (
        (tone - 0.5) * width * (1.0 - transition) +
        (next_tone - 0.5) * next_width * transition
    )
    curl = (lip * 0.58 - shadow * 0.39) * (0.70 + 0.30 * size)
    strands = g.noise(
        u * 0.62,
        (v + 0.13 * drift + 0.095 * u) * 3.65,
        seed * 0.77,
        detail=1.35, roughness=0.46
    ) - 0.5
    under = g.noise(
        u * 0.46, v * 0.54, seed + 6.1, detail=2.2
    ) - 0.5
    border = (tip - 0.49) * fade + 0.54 * drift + 0.20 * soft

    return {
        "tone": variation,
        "shadow": shadow,
        "lip": lip,
        "strands": strands,
        "under": under,
        "border": border,
        "height": curl + variation * 0.23 + strands * 0.26,
    }


def face_mask(g, x, y, z, patch, irregularity, softness):
    cy, cz, ry, rz, tilt = patch
    dy = (y - cy + (z - cz) * tilt) / ry
    dz = (z - cz) / rz
    shape = dy.square() + dz.square() + irregularity
    side = g.smooth(7.0, 15.0, abs(x))
    return (1.0 - g.smooth(1.0 - softness, 1.0 + softness, shape)) * side


def long_feather(g, station, latitude, data, irregularity, perched=False):
    start, end, a0, a1, width, bow, light = data
    t = (station - start) / (end - start)
    f = t.clamp()
    arch = 4.0 * f * (1.0 - f)
    centre = a0 + (a1 - a0) * f + bow * arch
    if perched:
        centre += 0.017 * f

    root = g.smooth(0.0, 0.24, f)
    taper = 1.0 - g.smooth(0.25, 1.0, f)
    w = width * (0.19 + 0.81 * root) * (0.055 + 0.945 * taper)
    signed = latitude - centre + irregularity * 0.005
    distance = abs(signed)
    span = (
        g.smooth(-0.01, 0.14, t) *
        (1.0 - g.smooth(0.945, 1.0, t))
    )
    mask = (
        (1.0 - g.smooth(-0.007, 0.007, distance - w)) * span
    )
    shaft = (
        (1.0 - g.smooth(0.001, 0.007, distance)) *
        span * (1.0 - g.smooth(0.63, 0.93, f))
    )
    shadow = (
        (1.0 - g.smooth(-0.003, 0.014, abs(signed - 0.008) - w))
        * span
    )
    vane = (1.0 - (distance / (w + 0.006)).clamp()) * mask
    return mask, shaft, shadow, vane, f, signed


def feather_material(perched=False):
    pose = SPECIES["sitting"] if perched else SPECIES["flight"]
    name = "Winter drake | afloat" if perched else "Winter drake | flight"
    g = Graph(name, "white")

    s, a, x = g.attribute("tract")
    u, v, seed = g.attribute("grain")
    px, py, pz = g.attribute("anatomy")

    feathers = surface_feathers(g, u, v, seed)
    irregularity = feathers["border"]
    under = feathers["under"]
    strands = feathers["strands"]

    ws = s + irregularity * 4.6
    wa = a + irregularity * 0.014
    head = 1.0 - g.smooth(-156.0, -122.0, s)

    colour = g.mix(g.smooth(-160.0, -42.0, s), "throat", "ivory")
    flank = g.smooth(0.34, 0.67, a) * g.smooth(-115.0, -50.0, s)
    colour = g.mix(flank, colour, "white")

    # Both poses use the actual surface position for the facial pattern.
    face = face_mask(
        g, px, py, pz, pose["face_patch"],
        irregularity * 0.18 + under * 0.12, 0.39
    )
    face_colour = g.mix(
        g.smooth(0.33, 0.71, a), "face_light", "face"
    )
    colour = g.mix(face, colour, face_colour)

    cheek = face_mask(
        g, px, py, pz, pose["ear_patch"],
        irregularity * 0.14 + under * 0.11, 0.21
    )
    cheek_colour = g.mix(
        g.smooth(0.39, 0.78, a), "cheek", "cheek_light"
    )
    colour = g.mix(cheek, colour, cheek_colour)

    front = (
        SPECIES["breast_front"] +
        (0.64 - wa) * 27.0 +
        6.0 * (wa * PI).sin()
    )
    rear = (
        SPECIES["breast_back"] -
        18.0 * g.smooth(0.51, 0.97, wa) +
        5.5 * ((wa - 0.38) * PI * 2.0).sin()
    )
    breast = (
        g.smooth(-4.0, 4.0, ws - front) *
        (1.0 - g.smooth(-4.2, 4.2, ws - rear)) *
        g.smooth(0.24, 0.41, wa)
    )
    breast_colour = g.mix(
        (0.34 + under * 0.67 + feathers["tone"] * 0.33).clamp(),
        "breast", "breast_light"
    )
    colour = g.mix(breast, colour, breast_colour)

    mantle_edge = (
        SPECIES["mantle_limit"] +
        0.061 * g.smooth(-129.0, -84.0, ws) -
        0.083 * g.smooth(-60.0, 42.0, ws)
    )
    mantle = (
        g.smooth(SPECIES["mantle_front"] - 7.0,
                 SPECIES["mantle_front"] + 13.0, ws) *
        (1.0 - g.smooth(-0.017, 0.017, wa - mantle_edge))
    )
    mantle_colour = g.mix(
        (0.39 + under * 0.63).clamp(), "mantle", "mantle_light"
    )
    colour = g.mix(mantle, colour, mantle_colour)
    dark = breast.maximum(mantle).maximum(cheek)

    long_noise = g.noise(
        s * 0.035, a * 31.0, seed + 1.1,
        detail=2.1, roughness=0.48
    ) - 0.5

    long_relief = None
    pale_region = None

    if perched:
        f = (
            (ws - SPECIES["folded_start"]) /
            (SPECIES["folded_end"] - SPECIES["folded_start"])
        ).clamp()
        arch = 4.0 * f * (1.0 - f)
        lower = 0.348 + 0.169 * arch - 0.038 * f
        upper = 0.244 - 0.087 * arch + 0.046 * f
        wing_mask = (
            g.smooth(-115.0, -86.0, ws) *
            (1.0 - g.smooth(54.0, 76.0, ws)) *
            g.smooth(-0.022, 0.022, wa - upper) *
            (1.0 - g.smooth(-0.019, 0.019, wa - lower))
        )
        folded_colour = g.mix(
            (0.31 + 0.40 * under + 0.24 * arch).clamp(),
            "wing_tip", "wing_coverts"
        )
        colour = g.mix(wing_mask, colour, folded_colour)
        dark = dark.maximum(wing_mask)

        for data in SPECIES["folded_feathers"]:
            mask, shaft, shadow, vane, t, signed = long_feather(
                g, s, a, data, long_noise
            )
            mask *= wing_mask
            shadow *= wing_mask
            feather = g.mix(
                (data[6] + 0.27 * vane + 0.15 * long_noise).clamp(),
                "wing_tip", "wing_coverts"
            )
            feather = g.mix(shaft * 0.29, feather, "wing_shaft")
            colour = g.scale_colour(colour, 1.0 - shadow * 0.15)
            colour = g.mix(mask, colour, feather)

            relief = (
                mask * (vane * 0.57 + shaft * 0.14) - shadow * 0.16
            )
            long_relief = relief if long_relief is None else long_relief + relief

    # Long pearl-grey scapulars have dark insertions, asymmetric vanes,
    # narrow shafts and soft contact shadows.
    for data in SPECIES["scapulars"]:
        mask, shaft, shadow, vane, t, signed = long_feather(
            g, s, a, data, long_noise, perched
        )
        root = g.smooth(0.065, 0.35, t)
        asymmetry = g.smooth(-0.025, 0.025, signed)
        light = (
            data[6] + 0.18 * vane - 0.15 * t +
            0.12 * long_noise + 0.07 * (asymmetry - 0.5)
        ).clamp()

        pearl = g.mix(light, "scapular", "scapular_light")
        pearl = g.mix(root, "scapular_dark", pearl)
        pearl = g.mix(shaft * 0.34, pearl, "scapular_shaft")
        pearl = g.scale_colour(
            pearl, 1.0 + 0.087 * long_noise + 0.047 * strands
        )

        colour = g.scale_colour(colour, 1.0 - shadow * 0.18)
        colour = g.mix(mask, colour, pearl)

        relief = (
            mask * (0.36 + 0.35 * vane + 0.15 * shaft) -
            0.19 * shadow
        )
        long_relief = relief if long_relief is None else long_relief + relief
        pale_region = mask if pale_region is None else pale_region.maximum(mask)

    tail = g.smooth(57.0, 84.0, ws)
    central = 1.0 - g.smooth(8.0, 20.5, abs(x) + 1.6 * irregularity)
    tail_top = 1.0 - g.smooth(0.39, 0.61, a)
    black_tail = central * (0.63 + 0.37 * tail_top)
    colour = g.mix(tail, colour, g.mix(black_tail, "ivory", "tail"))
    dark = dark.maximum(black_tail * tail)

    strength = (
        (0.41 + 0.59 * dark) *
        (1.0 - 0.45 * head) *
        (1.0 - 0.82 * pale_region)
    )
    tonal = (
        1.0 +
        (feathers["tone"] * 0.245 +
         feathers["lip"] * 0.121 -
         feathers["shadow"] * 0.205) * strength +
        0.065 * under +
        strands * (0.055 + dark * 0.048)
    )

    colour = g.scale_colour(colour, tonal)
    colour = g.limit_colour(colour)

    height = (
        feathers["height"] * (0.46 + 0.54 * strength) *
        (1.0 - pale_region * 0.75) +
        long_relief * 0.65 + strands * 0.07
    )
    roughness = (
        0.809 + 0.088 * under + 0.073 * feathers["tone"] -
        0.038 * pale_region - 0.030 * head
    ).maximum(0.705).minimum(0.895)

    return g.finish(colour, roughness, height, SPECIES["body_bump"])


def wing_material():
    g = Graph("Flight feathers | chocolate brown", "wing")
    rank, chord, upper = g.attribute("tract")
    gu, gv, seed = g.attribute("grain")

    top = g.smooth(0.18, 0.82, upper)
    hand = g.smooth(8.8, 13.0, rank)
    drift = g.noise(
        gu * 0.48, gv * 0.35, seed, detail=2.0
    ) - 0.5
    grain = g.noise(
        gu * 3.55, gv * 0.59, seed + 3.3, detail=1.55
    ) - 0.5
    broad = g.noise(
        gu * 0.27, gv * 0.32, seed + 7.1, detail=2.0
    ) - 0.5

    # Long remiges follow the individual swept feather tips.
    sweep = (1.0 - chord) * (0.24 + 0.86 * hand)
    curved = rank + sweep + 0.045 * drift
    cell = curved.floor()
    q = curved.fract()
    individual = g.hash(cell, 2.2, 0.42)
    variation = g.hash(cell, 8.1, 0.73)

    shaft_pos = 0.46 + 0.10 * (individual - 0.5) + 0.10 * hand
    distance = abs(q - shaft_pos)
    shaft = (
        (1.0 - g.smooth(0.025, 0.085, distance)) *
        g.smooth(0.25, 0.45, chord) *
        (1.0 - g.smooth(0.84, 1.0, chord))
    )
    overlap = (
        g.smooth(0.72, 0.91, q) *
        (1.0 - g.smooth(0.91, 1.0, q))
    )
    edge = (
        g.smooth(0.57, 0.80, q) *
        (1.0 - g.smooth(0.80, 0.96, q))
    )
    vane = 1.0 - g.smooth(0.04, 0.52, distance)

    flight_tone = (
        0.27 + 0.28 * chord + 0.21 * hand +
        0.24 * (individual - 0.5) + 0.12 * broad
    ).clamp()
    upper_flight = g.mix(flight_tone, "wing", "wing_tip")
    under_flight = g.mix(flight_tone, "wing_under", "wing_under_tip")
    flight = g.mix(top, under_flight, upper_flight)
    flight = g.scale_colour(
        flight,
        1.0 + 0.14 * (variation - 0.5) - 0.21 * overlap +
        0.09 * vane + 0.080 * grain
    )
    flight = g.mix(shaft * 0.29, flight, "wing_shaft")
    flight = g.mix(edge * 0.115, flight, "wing_edge")

    coverts = g.mix(top, "wing_under", "wing_coverts")
    colour = flight
    covert_height = None
    exposed = None

    rows = [
        (1.03, 0.535, 0.078, 0.49, 0.11),
        (1.39, 0.394, 0.067, 0.18, 0.18),
        (1.74, 0.256, 0.055, 0.68, 0.24),
    ]

    for density, end, rounding, offset, phase in rows:
        lateral = (
            (rank + 0.46 * (1.0 - chord) * hand) * density +
            offset + drift * 0.23 + broad * 0.11
        )
        index = lateral.floor()
        local = lateral.fract() - 0.5
        value = g.hash(index, phase, 9.06)
        value2 = g.hash(index, phase, 3.7)
        width = 0.92 + 0.16 * value2
        rounded = (local * 2.0 / width).square().minimum(1.15)
        tip = (
            end - rounding * rounded +
            (value - 0.5) * 0.063 +
            0.041 * drift + 0.034 * broad - hand * 0.023
        )
        d = chord - tip
        mask = 1.0 - g.smooth(-0.023, 0.024, d)
        shadow = (
            g.smooth(-0.008, 0.023, d) *
            (1.0 - g.smooth(0.023, 0.068, d))
        )
        lip = (
            g.smooth(-0.061, -0.021, d) *
            (1.0 - g.smooth(-0.021, 0.015, d))
        )
        raised = (
            (1.0 - g.smooth(0.17, 0.50, abs(local))) *
            (1.0 - g.smooth(0.0, 0.05, d))
        )
        row_colour = g.mix(
            (0.50 + 0.45 * value + 0.18 * broad).clamp(),
            flight, coverts
        )
        row_colour = g.scale_colour(
            row_colour,
            1.0 + (value2 - 0.5) * 0.16 +
            grain * 0.074 + lip * 0.087 + raised * 0.045
        )

        colour = g.scale_colour(colour, 1.0 - 0.15 * shadow)
        colour = g.mix(mask, colour, row_colour)

        row_height = (
            lip * 0.41 - shadow * 0.33 + raised * 0.14 +
            mask * (value - 0.5) * 0.13
        )
        covert_height = (
            row_height if covert_height is None
            else covert_height + row_height
        )
        exposed = mask if exposed is None else exposed.maximum(mask)

    leading = 1.0 - g.smooth(0.045, 0.218, chord)
    small = surface_feathers(
        g, chord * 8.1 + rank * 0.11,
        rank * 1.77 + chord * 0.57, seed
    )
    leading_colour = g.scale_colour(
        coverts,
        0.98 + small["tone"] * 0.15 +
        small["lip"] * 0.067 - small["shadow"] * 0.098 +
        0.053 * grain
    )
    colour = g.mix(leading, colour, leading_colour)

    height = (
        (1.0 - exposed) *
        (0.25 * shaft - 0.36 * overlap + 0.19 * vane + 0.09 * edge) +
        covert_height * 0.77 + grain * 0.20 +
        leading * small["height"] * 0.47
    )
    roughness = (
        0.785 + 0.066 * drift + 0.039 * (individual - 0.5)
        + 0.028 * leading - 0.035 * shaft
    ).maximum(0.70).minimum(0.87)

    return g.finish(colour, roughness, height, SPECIES["wing_bump"])


def streamer_material():
    g = Graph("Central rectrices | black", "tail")
    t, lateral, side = g.attribute("tract")
    u, v, seed = g.attribute("grain")
    grain = g.noise(u * 0.51, v * 2.0, seed, detail=1.8) - 0.5
    shaft = 1.0 - g.smooth(0.055, 0.26, abs(lateral))
    edge = g.smooth(0.61, 0.98, abs(lateral))
    light = (
        0.23 + 0.14 * shaft + 0.16 * edge +
        0.18 * grain + 0.04 * side
    ).clamp()
    colour = g.mix(light, "tail", "tail_light")
    colour = g.scale_colour(colour, 1.0 + 0.068 * grain)
    height = 0.34 * shaft + 0.14 * grain
    roughness = 0.745 + 0.045 * grain
    return g.finish(colour, roughness, height, 0.00010)


def bill_material():
    g = Graph("Bill | dusky rose band", "bill")
    station, height, lateral = g.attribute("tract")
    u, v, seed = g.attribute("grain")

    texture = g.noise(u * 0.68, v * 0.66, seed, detail=2.0) - 0.5
    fine = g.noise(u * 1.45, v * 1.42, seed, detail=1.4) - 0.5
    band_start, band_end = SPECIES["bill_band"]

    arched_station = (
        station - 1.55 * lateral.square() +
        0.62 * height + texture * 0.48
    )
    band = (
        g.smooth(band_start - 0.88, band_start + 0.88, arched_station) *
        (1.0 - g.smooth(band_end - 0.94, band_end + 0.94, arched_station))
    )
    upper = g.smooth(-0.32, 0.18, height)
    pink = g.mix(upper, "bill_pink_lower", "bill_pink")
    base = g.mix(g.smooth(-245.0, -234.0, station), "bill_tip", "bill")
    colour = g.mix(band, base, pink)

    mouth_height = -0.24 + 0.048 * g.smooth(-249.0, -222.0, station)
    mouth = (
        (1.0 - g.smooth(0.037, 0.16, abs(height - mouth_height))) *
        g.smooth(0.60, 0.93, abs(lateral)) *
        g.smooth(-249.7, -246.5, station)
    )
    colour = g.mix(mouth * 0.82, colour, "mouth")
    colour = g.scale_colour(colour, 1.0 + 0.045 * texture + 0.021 * fine)
    roughness = 0.375 + 0.044 * texture + 0.055 * height.square()
    return g.finish(colour, roughness, 0.20 * fine, SPECIES["bill_bump"])


def eye_material():
    g = Graph("Eye | warm brown iris", "iris")
    radial, dy, dz = g.attribute("tract")
    grain = g.noise(dy * 2.8, dz * 2.8, 0.73, detail=1.3) - 0.5
    brown = g.mix(
        (0.40 + 0.13 * dz + 0.25 * grain).clamp(),
        "iris", "iris_light"
    )
    rim = g.smooth(0.735, 0.875, radial)
    colour = g.mix(rim, brown, "iris_rim")
    pupil = 1.0 - g.smooth(0.395, 0.485, radial)
    colour = g.mix(pupil, colour, "pupil")
    roughness = 0.145 + 0.036 * rim
    return g.finish(colour, roughness)


def create_materials():
    MATERIALS["body"] = feather_material(False)
    MATERIALS["sitting"] = feather_material(True)
    MATERIALS["wing"] = wing_material()
    MATERIALS["streamer"] = streamer_material()
    MATERIALS["bill"] = bill_material()
    MATERIALS["eye"] = eye_material()


def check_mesh(obj):
    mesh = obj.data
    bm = bmesh.new()

    try:
        bm.from_mesh(mesh)
        if any(not edge.is_manifold for edge in bm.edges):
            raise RuntimeError(obj.name + " has a non-manifold edge")
        if any(not edge.is_contiguous for edge in bm.edges):
            raise RuntimeError(obj.name + " has inconsistent face winding")
        if any(face.calc_area() < 1.0e-14 for face in bm.faces):
            raise RuntimeError(obj.name + " has a degenerate triangle")
    finally:
        bm.free()

    detail = mesh.attributes.get("detail")
    if detail is None or detail.domain != "FACE" or detail.data_type != "FLOAT":
        raise RuntimeError(obj.name + " has an invalid detail attribute")

    for key in ("tract", "grain", "anatomy"):
        attr = mesh.attributes.get(key)
        if attr is None or attr.domain != "POINT":
            raise RuntimeError(obj.name + " is missing " + key)

    mesh.calc_loop_triangles()
    return len(mesh.loop_triangles)


def build_long_tailed_duck():
    create_materials()

    flight = body()
    left = wing(1)
    right = wing(-1)
    afloat = sitting()

    for child in (left, right, afloat):
        child.parent = flight
        child.matrix_parent_inverse = mathutils.Matrix.Identity(4)

    objects = (flight, left, right, afloat)
    counts = [check_mesh(obj) for obj in objects]
    total = sum(counts)

    if total > 6000:
        raise RuntimeError("Triangle budget exceeded: " + str(total))

    if len(objects) != 4:
        raise RuntimeError("The asset requires exactly four meshes")

    return objects


LONG_TAILED_DUCK = build_long_tailed_duck()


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


folded_wing_shells([(-0.1, 50, 66, 0.25), (-0.0928, 34, 82, 0.6), (-0.0816, 25, 92, 0.85), (-0.0651, 20, 98, 1), (-0.0446, 18, 100, 1.05), (-0.0221, 17, 99, 1.05), (0.0005, 16, 96, 1), (0.023, 15, 91, 0.95), (0.0456, 14, 83, 0.88), (0.0661, 13, 72, 0.8), (0.0845, 12, 58, 0.7), (0.0968, 11, 42, 0.6), (0.105, 10, 26, 0.5)], 0.0052)
