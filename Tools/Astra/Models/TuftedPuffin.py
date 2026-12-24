import bpy
import bmesh
import mathutils
import math
import random

# Tufted puffin, adult breeding plumage, reshaped by hand from the finished Atlantic puffin.
# All anatomical dimensions are in millimetres.
# Object transforms and mesh coordinates are converted to metres.

SPECIES = {
    "name": "TuftedPuffin",
    "seed": 20771,
    "unit": 0.001357,
    "shoulder": (28.0, -45.0, 18.0),
    "sitting_origin": (0.0, 0.0, -320.0),
    "sitting_head_offset": 101.0,
    "body_segments": 24,

    # Dorsal Y/Z, ventral Y/Z, half breadth.
    "flight_start": (-103.0, 10.5),
    "flight_sections": [
        (-101, 23.0, -101,   0.5, 10.5),
        ( -98, 31.5,  -98,  -6.8, 18.0),
        ( -94, 38.5,  -94, -12.5, 24.5),
        ( -89, 44.0,  -89, -16.5, 29.0),
        ( -81, 48.5,  -81, -19.5, 32.9),
        ( -70, 49.0,  -70, -21.5, 34.0),
        ( -59, 46.8,  -59, -24.5, 34.5),
        ( -50, 44.0,  -50, -30.0, 36.0),
        ( -41, 43.0,  -41, -36.5, 39.0),
        ( -31, 43.5,  -31, -42.5, 42.1),
        ( -18, 44.0,  -18, -46.5, 43.5),
        (  -2, 43.0,   -2, -47.0, 43.0),
        (  16, 40.5,   16, -45.0, 41.4),
        (  34, 36.5,   34, -40.8, 38.7),
        (  51, 31.5,   51, -34.5, 34.2),
        (  66, 26.0,   66, -27.6, 29.6),
        (  79, 21.5,   79, -20.8, 25.0),
        (  90, 17.0,   90, -13.8, 20.6),
        ( 100, 13.0,  100,  -7.8, 15.3),
        ( 108, 10.5,  108,  -2.5,  9.0),
    ],
    "flight_end": (113.0, 4.0),
    "shoulder_swell": (3.1, -35.0, 25.0, 16.0, 19.0),

    # The section axes turn continuously from the raised head into the
    # breast and back of the floating bird.
    "sit_start": (-103.0, 111.5),
    "sit_sections": [
        (-101, 124.0, -101, 101.5, 10.5),
        ( -98, 132.5,  -98,  94.2, 18.0),
        ( -94, 139.5,  -94,  88.5, 24.5),
        ( -89, 145.0,  -89,  84.5, 29.0),
        ( -80, 149.0,  -86,  81.5, 33.0),
        ( -67, 150.0,  -85,  78.0, 34.5),
        ( -54, 147.0,  -85.5,73.5, 34.7),
        ( -43, 141.0,  -87,  67.5, 34.3),
        ( -34, 131.0,  -90,  60.5, 35.0),
        ( -28, 117.0,  -95,  53.5, 37.0),
        ( -23, 103.0, -102,  44.5, 39.5),
        ( -16,  89.0, -110,  34.5, 42.8),
        (  -6,  78.0, -117,  22.0, 45.5),
        (   7,  71.0, -120,   8.0, 48.1),
        (  21,  67.0, -116,  -6.0, 50.0),
        (  34,  65.5, -104, -18.0, 51.0),
        (  48,  64.0,  -83, -28.0, 51.6),
        (  63,  61.5,  -51, -33.0, 51.0),
        (  78,  56.5,  -15, -35.0, 48.3),
        (  91,  50.0,   22, -32.0, 43.5),
        ( 102,  43.0,   55, -25.0, 35.8),
        ( 110,  36.0,   82, -13.0, 26.5),
        ( 116,  29.0,  101,   2.0, 15.4),
    ],
    "sit_end": (120.0, 21.0),

    "face": {
        "centre": (-83.5, 16.0),
        "radius": (21.5, 16.5),
        "eye": (-85.6, 20.0),
        "eye_segments": 12,
        "eye_profile": [
            (4.45, -1.05),
            (4.38,  0.34),
            (3.03,  0.85),
            (1.78,  1.60),
        ],
        "eye_apex": 1.94,
        "eye_back": -2.0,
        "eye_aspect": 0.96,
        "upper_plate": [
            (-89.6, 23.1), (-82.3, 23.7), (-83.9, 28.1),
        ],
        "lower_plate": [
            (-88.5, 16.7), (-82.1, 16.8),
            (-81.7, 15.0), (-86.3, 13.6),
        ],
        "plate_depth": (-0.85, 0.55),
        "rosette": (-99.5, 5.1, 3.25, 4.35),
        "rosette_segments": 10,
    },

    # Gape Y, upper Z, gape Z, lower Z, half thickness, basal curvature.
    "bill_start": (-94.0, 9.0),
    "bill_sections": [
        ( -97.0, 28.0, 6.8, -3.5, 5.85, 4.25),
        (-101.0, 31.7, 6.4, -5.0, 6.15, 4.05),
        (-104.0, 32.0, 6.0, -5.2, 6.20, 3.65),
        (-109.0, 31.0, 5.6, -5.3, 6.00, 3.05),
        (-114.0, 29.3, 5.2, -5.1, 5.68, 2.40),
        (-119.0, 26.8, 4.8, -4.6, 5.20, 1.85),
        (-124.0, 23.7, 4.4, -3.7, 4.55, 1.15),
        (-129.0, 19.6, 4.1, -2.3, 3.85, 0.72),
        (-134.0, 14.8, 3.7, -0.2, 2.90, 0.32),
        (-137.2, 10.4, 3.4,  1.0, 1.95, 0.12),
        (-139.1,  6.3, 2.7,  1.1, 0.98, 0.00),
    ],
    "bill_end": (-140.0, 0.25),
    "bill_profile": [
        ( 0.000,  1.000),
        ( 0.610,  0.820),
        ( 0.914,  0.475),
        ( 1.000,  0.065),
        ( 0.920,  0.000),
        ( 0.998, -0.125),
        ( 0.755, -0.720),
        ( 0.000, -1.000),
        (-0.755, -0.720),
        (-0.998, -0.125),
        (-0.920,  0.000),
        (-1.000,  0.065),
        (-0.914,  0.475),
        (-0.610,  0.820),
    ],
    "bill_bands": (2.6, 13.5, 19.5, 25.5, 30.5),

    # Leading X/Y, trailing valley X/Y, camber datum, maximum thickness.
    # The shoulder and carpal leading edge remain behind the cheek.
    "wing_sections": [
        (  6, -43.0,   6, -32.0, 18.0,  7.0),
        ( 10, -48.5,  10, -18.0, 18.0, 10.9),
        ( 17, -53.0,  17,  -4.0, 18.0, 12.8),
        ( 26, -55.5,  26,  10.0, 18.0, 12.1),
        ( 36, -57.0,  36,  21.5, 18.0, 11.0),
        ( 49, -58.4,  49,  21.1, 18.5, 10.6),
        ( 61, -59.5,  63,  19.9, 19.1, 10.2),
        ( 73, -60.4,  77,  18.3, 19.6,  9.9),
        ( 85, -61.0,  91,  16.7, 20.1,  9.5),
        ( 97, -61.4, 105,  14.7, 20.6,  9.1),
        (109, -61.3, 119,  12.6, 21.0,  8.7),
        (121, -60.8, 133,  10.7, 21.3,  8.2),
        (131, -59.8, 144,  11.2, 21.3,  7.7),
        (142, -58.2, 155,  12.3, 21.0,  7.3),
        (153, -56.1, 167,  13.8, 20.5,  6.8),
        (163, -53.4, 180,  14.8, 20.0,  6.4),
        (174, -50.0, 194,  14.9, 19.3,  6.0),
        (186, -45.8, 208,  13.7, 18.7,  5.5),
        (199, -40.1, 222,  11.4, 18.2,  5.0),
        (214, -33.0, 237,   8.2, 18.0,  4.5),
        (231, -24.1, 252,   4.6, 18.2,  3.9),
        (251, -12.0, 268,   0.8, 19.0,  3.1),
    ],
    "wing_root": (3.5, -37.0, 18.0),
    "wing_tip": (275.0, 2.8, 19.6),
    "wing_profile": [
        (0.000,  0.000,  0.0),
        (0.038,  0.650,  1.0),
        (0.140,  0.955,  1.0),
        (0.320,  1.000,  1.0),
        (0.510,  0.770,  1.0),
        (0.680,  0.495,  1.0),
        (0.810,  0.280,  1.0),
        (1.000,  0.000,  1.0),
        (1.000,  0.000, -1.0),
        (0.810, -0.235, -1.0),
        (0.680, -0.385, -1.0),
        (0.420, -0.690, -1.0),
        (0.160, -0.920, -1.0),
        (0.038, -0.590, -1.0),
    ],
    "wing_camber": 4.15,
    "wing_edge_thickness": 1.46,
    "wing_scallop_start": 4,
    "wing_wrist": 11,
    "secondary_extensions": (1.1, 1.5, 1.4, 1.9, 1.7, 2.3, 2.6),
    "primary_extensions": (
        3.4, 4.1, 5.3, 6.6, 8.2,
        9.9, 11.6, 12.9, 12.8, 10.0,
    ),
    "secondary_shape": ((0.31, 0.87), (0.70, 1.00)),
    "primary_shape": ((0.22, 0.64), (0.56, 1.00), (0.85, 0.79)),

    "tail": {
        "flight": (86.0, 5.0, 140.0, 1.4),
        "sitting": (84.0, 20.0, 140.0, 29.6),
        "root_width": 15.8,
        "end_width": 21.6,
        "root_thickness": 5.8,
        "end_thickness": 1.8,
        "rounding": 8.0,
        "scallop": 2.6,
        "feathers": 6,
    },

    "foot": {
        "sections": [
            (13.1,  71.0, -13.2, 3.6, 3.0),
            (16.8,  93.0, -20.2, 3.8, 2.9),
            (20.7, 111.0, -18.7, 8.9, 2.1),
            (25.0, 141.0,  -6.0, 12.8, 1.5),
        ],
        "across": (-1.0, -0.85, -0.67, -0.36, 0.0,
                   0.36, 0.67, 0.85, 1.0),
        "end_offsets": (-5.0, 0.2, -2.5, -11.3, 2.0,
                        -10.5, -2.4, -0.6, -5.1),
    },

    # Coverts and secondaries conform to the actual sitting-body surface.
    # Each row contains Y, lower Z, upper Z and maximum feather thickness.
    "folded_coverts": {
        "kind": 0,
        "segments": 10,
        "start": (-72.0, 42.0),
        "end": (66.0, 34.5),
        "rows": [
            (-64.0, 28.0, 55.0, 4.7),
            (-47.0, 19.0, 60.0, 7.0),
            (-26.0, 14.0, 62.0, 8.8),
            ( -4.0, 12.5, 62.0, 9.2),
            ( 18.0, 13.0, 60.0, 8.8),
            ( 39.0, 17.0, 55.5, 7.5),
            ( 56.0, 23.0, 47.5, 5.0),
        ],
    },
    "folded_secondaries": {
        "kind": 1,
        "segments": 8,
        "start": (-31.0, 27.0),
        "end": (102.0, 30.5),
        "rows": [
            (-15.0, 13.5, 40.0, 4.0),
            ( 13.0,  9.5, 47.5, 5.8),
            ( 42.0, 10.0, 48.0, 6.7),
            ( 68.0, 13.0, 44.0, 6.6),
            ( 89.0, 21.5, 38.5, 5.3),
        ],
    },
    "folded_primaries": {
        "kind": 2,
        "segments": 8,
        "start": (38.0, 12.0, 43.0),
        "end": (-5.8, 133.0, 42.5),
        # Y, lateral X/Z, medial X/Z, convexity.
        "rows": [
            ( 34, 46.5, 31.0, 19.0, 61.0,  6.0),
            ( 61, 43.0, 26.0, 13.5, 59.5,  8.3),
            ( 84, 36.0, 24.0,  8.0, 53.5,  9.0),
            (105, 25.0, 26.0,  0.0, 46.5,  7.4),
            (122, 11.0, 33.5, -5.5, 44.0,  4.2),
        ],
    },

    "feathers": {
        "body_length": 7.6,
        "body_columns": 28.0,
        "head_length": 4.2,
        "head_columns": 42.0,
        "body_bump": 0.00075,
        "wing_bump": 0.00040,
        "bill_bump": 0.000065,
        "shaft_width": 0.104,
        "edge_width": 0.140,
    },

    "colours": {
        "tuft_dark": "#B08F42",
        "tuft": "#EBD694",
        "nostril": "#3B2A1E",
        "mantle":       "#1A1817",
        "mantle_light": "#453C36",
        "crown":        "#171514",
        "collar":       "#1B1917",
        "white":        "#332C28",
        "belly_shadow": "#211D1B",
        "thigh":        "#241F1D",
        "cheek":        "#DCDBD2",
        "cheek_light":  "#EFEDE4",
        "cheek_rear":   "#D3CDBB",
        "cheek_shadow": "#A9A698",
        "crease":       "#CDBE8C",
        "wing":         "#1E1C1C",
        "wing_light":   "#3F3732",
        "covert":       "#1B1919",
        "wing_edge":    "#4F453D",
        "wing_shaft":   "#756C5D",
        "wing_seam":    "#191B1D",
        "under_flight": "#4B4643",
        "under_light":  "#6B6560",
        "under_covert": "#3F3935",
        "under_shadow": "#2B2725",
        "under_edge":   "#7A736B",
        "under_lead":   "#241F1D",
        "tail":         "#1D1B1B",
        "tail_edge":    "#534F48",
        "eye":          "#090A0A",
        "iris":         "#E6DDB4",
        "orbital":      "#D24A22",
        "orbital_edge": "#A8412A",
        "plate":        "#4C565E",
        "plate_edge":   "#3F474D",
        "bill_slate":   "#A8A25C",
        "bill_dark":    "#85803F",
        "bill_ridge":   "#B9B06C",
        "bill_yellow":  "#D9692A",
        "bill_red":     "#D8401B",
        "bill_orange":  "#EC6325",
        "bill_groove":  "#F58A4B",
        "bill_seam":    "#482A22",
        "bill_tip":     "#C7401D",
        "rosette":      "#E2542A",
        "rosette_dark": "#A33A1C",
        "foot":         "#E0592A",
        "foot_light":   "#F18C37",
        "foot_web":     "#B94B23",
        "claw":         "#55473D",
    },
}

P = SPECIES


def reshape(wing, breadth, head, bill_up, bill_down, bill_wide, bill_long):
    """All in the Atlantic puffin's millimetres: outer wing, body breadth, head size and bill."""
    out = lambda x: x if x <= 28.0 else 28.0 + (x - 28.0) * wing
    chord = lambda lead, trail: (lead, lead + (trail - lead) * (0.72 + 0.28 * wing))
    P["wing_sections"] = [(out(a), b, out(c), chord(b, d)[1], e, f) for a, b, c, d, e, f in P["wing_sections"]]
    P["wing_tip"] = (out(P["wing_tip"][0]),) + P["wing_tip"][1:]
    for key in ("flight_sections", "sit_sections"):
        rows = P[key]
        P[key] = [(a, b, c, d, w * (head if i < 8 else head + (breadth - head) * min(1.0, (i - 7) / 4.0)))
                  for i, (a, b, c, d, w) in enumerate(rows)]
    first = P["bill_sections"][0][0]
    long = lambda y: first + (y - first) * bill_long
    P["bill_sections"] = [(long(y), g + (t - g) * bill_up, g, g + (b - g) * bill_down, w * bill_wide, k)
                          for y, t, g, b, w, k in P["bill_sections"]]
    P["bill_end"] = (long(P["bill_end"][0]), P["bill_end"][1])


reshape(0.841, 1.06, 1.03, 1.03, 1.30, 1.22, 0.93)
random.seed(P["seed"])
PI = math.pi
TAU = math.tau
V = mathutils.Vector


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def linear_colour(value):
    s = value.lstrip("#")
    rgb = [int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def linear(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in rgb) + (1.0,)


C = {key: linear_colour(value) for key, value in P["colours"].items()}


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

class MeshBuilder:
    def __init__(self):
        self.points = []
        self.faces = []
        self.face_materials = []
        self.face_smooth = []
        self.attrs = {"Flow": [], "Field": [], "Anatomy": []}
        self.materials = []
        self.material_index = {}
        self.current = 0
        self.skin_triangles = []

    def material(self, material):
        if material.name not in self.material_index:
            self.material_index[material.name] = len(self.materials)
            self.materials.append(material)
        self.current = self.material_index[material.name]

    def vertex(self, point, flow=(0.0, 0.0, 0.0),
               field=(0.0, 0.0, 0.0), anatomy=None):
        i = len(self.points)
        self.points.append(tuple(point))
        self.attrs["Flow"].append(tuple(flow))
        self.attrs["Field"].append(tuple(field))
        self.attrs["Anatomy"].append(
            tuple(point) if anatomy is None else tuple(anatomy)
        )
        return i

    def face(self, indices, smooth=True):
        if len(set(indices)) != len(indices):
            raise ValueError("Repeated mesh vertex")
        self.faces.append(tuple(indices))
        self.face_materials.append(self.current)
        self.face_smooth.append(smooth)

    def quad(self, a, b, c, d, smooth=True):
        self.face((a, b, c, d), smooth)

    def link_rings(self, a, b):
        assert len(a) == len(b)
        for j in range(len(a)):
            k = (j + 1) % len(a)
            self.quad(a[j], a[k], b[k], b[j])

    def closed_loft(self, first, rings, last):
        n = len(rings[0])
        for j in range(n):
            k = (j + 1) % n
            self.face((first, rings[0][k], rings[0][j]))
        for a, b in zip(rings, rings[1:]):
            self.link_rings(a, b)
        for j in range(n):
            k = (j + 1) % n
            self.face((rings[-1][j], rings[-1][k], last))

    def remember_skin(self, first_face):
        for poly in self.faces[first_face:]:
            for i in range(1, len(poly) - 1):
                a, b, c = poly[0], poly[i], poly[i + 1]
                self.skin_triangles.append(
                    (self.points[a], self.points[b], self.points[c])
                )

    def surface_x(self, y, z):
        result = -1.0
        for a, b, c in self.skin_triangles:
            if max(a[0], b[0], c[0]) < -0.0001:
                continue
            ay, az = a[1], a[2]
            by, bz = b[1], b[2]
            cy, cz = c[1], c[2]

            if y < min(ay, by, cy) - 0.001:
                continue
            if y > max(ay, by, cy) + 0.001:
                continue
            if z < min(az, bz, cz) - 0.001:
                continue
            if z > max(az, bz, cz) + 0.001:
                continue

            det = (bz - cz) * (ay - cy) + (cy - by) * (az - cz)
            if abs(det) < 1.0e-10:
                continue

            u = ((bz - cz) * (y - cy) + (cy - by) * (z - cz)) / det
            v = ((cz - az) * (y - cy) + (ay - cy) * (z - cz)) / det
            w = 1.0 - u - v
            if min(u, v, w) >= -0.0001:
                result = max(result, u * a[0] + v * b[0] + w * c[0])

        return max(0.0, result)

    def finish(self, name, origin=(0.0, 0.0, 0.0),
               location=(0.0, 0.0, 0.0)):
        unit = P["unit"]
        vertices = [
            tuple((p[k] - origin[k]) * unit for k in range(3))
            for p in self.points
        ]
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(vertices, [], self.faces)

        for material in self.materials:
            mesh.materials.append(material)

        for poly, mi, smooth in zip(
                mesh.polygons, self.face_materials, self.face_smooth):
            poly.material_index = mi
            poly.use_smooth = smooth

        for name_attr, values in self.attrs.items():
            attr = mesh.attributes.new(
                name=name_attr, type='FLOAT_VECTOR', domain='POINT'
            )
            attr.data.foreach_set(
                "vector", [float(x) for v in values for x in v]
            )

        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)

        invalid = [edge for edge in bm.edges if len(edge.link_faces) != 2]
        if invalid:
            count = len(invalid)
            bm.free()
            raise RuntimeError("%s has %d open edges" % (name, count))

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        # Resolve orientation independently for every closed component.
        remaining = set(bm.faces)
        while remaining:
            seed = remaining.pop()
            component = [seed]
            pending = [seed]
            while pending:
                face = pending.pop()
                for edge in face.edges:
                    for other in edge.link_faces:
                        if other in remaining:
                            remaining.remove(other)
                            pending.append(other)
                            component.append(other)

            reference = component[0].verts[0].co.copy()
            volume6 = 0.0
            for face in component:
                coords = [v.co - reference for v in face.verts]
                for j in range(1, len(coords) - 1):
                    volume6 += coords[0].dot(
                        coords[j].cross(coords[j + 1])
                    )
            if volume6 < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = tuple(c * unit for c in location)
        return obj


def close_double_surface(builder, upper, lower, polygons):
    edges = {}
    for poly in polygons:
        builder.face(tuple(upper[i] for i in poly))
        builder.face(tuple(lower[i] for i in reversed(poly)))
        for j, a in enumerate(poly):
            b = poly[(j + 1) % len(poly)]
            key = (min(a, b), max(a, b))
            if key in edges:
                edges.pop(key)
            else:
                edges[key] = (a, b)

    for a, b in edges.values():
        builder.quad(upper[b], upper[a], lower[a], lower[b])


# ---------------------------------------------------------------------------
# Attribute-driven Principled material construction
# ---------------------------------------------------------------------------

class Scalar:
    def __init__(self, graph, socket):
        self.g = graph
        self.socket = socket

    def __add__(self, other):
        return self.g.math("ADD", self, other)

    def __radd__(self, other):
        return self.g.math("ADD", other, self)

    def __sub__(self, other):
        return self.g.math("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.g.math("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.g.math("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self.g.math("MULTIPLY", other, self)

    def __truediv__(self, other):
        return self.g.math("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.g.math("DIVIDE", other, self)

    def __neg__(self):
        return self.g.math("MULTIPLY", self, -1.0)

    def __abs__(self):
        return self.g.math("ABSOLUTE", self)


class ShaderGraph:
    def __init__(self, name, base, roughness):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = C[base]
        self.mat.metallic = 0.0
        self.mat.roughness = roughness
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.count = 0
        self.attributes = {}
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.bsdf.inputs["Roughness"].default_value = roughness
        self.bsdf.inputs["Base Color"].default_value = C[base]
        self.out = self.node("ShaderNodeOutputMaterial")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

    def node(self, kind):
        node = self.nodes.new(kind)
        i = self.count
        self.count += 1
        node.location = ((i // 15) * 215, -(i % 15) * 155)
        return node

    def put(self, socket, value):
        if isinstance(value, Scalar):
            self.links.new(value.socket, socket)
        elif isinstance(value, str):
            socket.default_value = C[value]
        elif isinstance(value, (float, int)):
            if socket.type == 'RGBA':
                socket.default_value = (value, value, value, 1.0)
            else:
                socket.default_value = float(value)
        elif isinstance(value, (list, tuple)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, do_clamp=False):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        node.use_clamp = do_clamp
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return Scalar(self, node.outputs[0])

    def sat(self, a):
        return self.math("ADD", a, 0.0, True)

    def sin(self, x):
        return self.math("SINE", x)

    def cos(self, x):
        return self.math("COSINE", x)

    def fract(self, x):
        return self.math("FRACT", x)

    def sqrt(self, x):
        return self.math("SQRT", x)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def smooth(self, a, b, x):
        t = self.sat((x - a) / (b - a))
        return t * t * (3.0 - 2.0 * t)

    def band(self, value, centre, half_width, softness):
        return 1.0 - self.smooth(
            half_width - softness * 0.5,
            half_width + softness * 0.5,
            abs(value - centre)
        )

    def mix(self, a, b, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MIX'
        self.put(node.inputs[0], factor)
        self.put(node.inputs[1], a)
        self.put(node.inputs[2], b)
        return node.outputs[0]

    def multiply(self, colour, value, strength=1.0):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MULTIPLY'
        self.put(node.inputs[0], strength)
        self.put(node.inputs[1], colour)
        self.put(node.inputs[2], value)
        return node.outputs[0]

    def vector(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")
        for i, value in enumerate((x, y, z)):
            self.put(node.inputs[i], value)
        return node.outputs[0]

    def attr(self, name):
        if name not in self.attributes:
            attr = self.node("ShaderNodeAttribute")
            attr.attribute_name = name
            split = self.node("ShaderNodeSeparateXYZ")
            self.links.new(attr.outputs["Vector"], split.inputs[0])
            self.attributes[name] = tuple(
                Scalar(self, split.outputs[i]) for i in range(3)
            )
        return self.attributes[name]

    def noise(self, x, y, z, scale=1.0, detail=2.0, roughness=0.55):
        node = self.node("ShaderNodeTexNoise")
        node.noise_dimensions = '3D'
        self.put(node.inputs["Vector"], self.vector(x, y, z))
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = 0.09
        return Scalar(self, node.outputs["Fac"])

    def finish(self, colour, roughness=None, height=None,
               distance=0.00015, strength=0.35):
        self.put(self.bsdf.inputs["Base Color"], colour)
        if roughness is not None:
            self.put(self.bsdf.inputs["Roughness"], roughness)
        if height is not None:
            bump = self.node("ShaderNodeBump")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.put(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], self.bsdf.inputs["Normal"])
        right = (self.count // 15 + 1) * 215
        self.bsdf.location = (right + 230, 0)
        self.out.location = (right + 590, 0)
        return self.mat


def feather_rows(g, along, across, warp, length, width):
    """Overlapping body feathers, laid like shingles with round tips toward the tail.

    Returns pale fringe, height, shadow under each tip and one random tone per feather.
    """
    s = along / length + warp * 0.55
    q = across / width + warp * 0.10
    row = g.math("FLOOR", s)
    v = s - row

    def tip(line):
        shift = q + 0.5 * g.fract(line * 0.5) * 2.0
        column = g.math("FLOOR", shift)
        u = shift - column - 0.5
        jitter = g.fract(g.sin(line * 12.99 + column * 78.23) * 437.58)
        return 0.62 - 1.75 * u * u + 0.16 * (jitter - 0.5), jitter, u

    reach, tone, u = tip(row - 1.0)
    reach_own, tone_own, u_own = tip(row)
    covered = g.smooth(-0.07, 0.07, reach - v)
    left = (reach - v) * covered + (1.0 + reach_own - v) * (1.0 - covered)
    middle = abs(u) * covered + abs(u_own) * (1.0 - covered)
    fringe = 1.0 - g.smooth(0.03, 0.26, left)
    shadow = (1.0 - covered) * (1.0 - g.smooth(0.0, 0.30, v - reach))
    shaft = 1.0 - g.smooth(0.0, 0.075, middle)
    relief = 1.0 - left * 0.55 + shaft * 0.10
    return fringe, relief, shadow, tone * covered + tone_own * (1.0 - covered)


def feather_material():
    g = ShaderGraph("TuftedPuffin | Contour plumage", "mantle", 0.80)
    f = P["feathers"]
    arc, sn, cs = g.attr("Flow")
    collar, flank, head_weight = g.attr("Field")
    x, y, z = g.attr("Anatomy")

    angle = g.math("ARCTAN2", sn, cs)
    circum = angle / TAU
    broad = g.noise(arc / 26.0, sn * 5.2, cs * 5.2, detail=2.4)
    fine = g.noise(arc / 8.0, sn * 15.0, cs * 15.0, detail=1.8)
    grain = g.noise(arc / 7.8, sn * 32.0, cs * 32.0, detail=1.3)
    warp = broad * 1.15 + fine * 0.85 - 1.0

    body_edge, body_relief, body_shade, body_tone = feather_rows(
        g, arc, circum * f["body_columns"], warp,
        f["body_length"], 1.0
    )
    head_edge, head_relief, head_shade, head_tone = feather_rows(
        g, arc, circum * f["head_columns"], warp,
        f["head_length"], 1.0
    )
    head = g.sat(head_weight)
    edge = body_edge * (1.0 - head) + head_edge * head
    relief = body_relief * (1.0 - head) + 0.6 * head
    shade = body_shade * (1.0 - head)
    own = body_tone * (1.0 - head) + (0.35 + head_tone * 0.3) * head
    # feathers lie in soft clumps, and fine barbs run along them
    clump = g.noise(arc / 34.0, sn * 7.5, cs * 7.5, detail=2.6)
    barbs = g.noise(arc / 6.0, sn * 46.0, cs * 46.0, detail=1.6)

    mantle = g.mix(
        "mantle", "mantle_light",
        g.sat(edge * 0.34 + (own - 0.35) * 0.42 + (clump - 0.42) * 1.1 + (barbs - 0.5) * 0.35)
    )
    mantle = g.multiply(mantle, 1.0 - shade * 0.62)
    mantle = g.mix(mantle, "crown", head * 0.55)
    mantle = g.mix(
        mantle, "collar",
        (1.0 - g.smooth(-8.0, 12.0, collar)) * (1.0 - head) * 0.50
    )

    border_noise = (
        (fine - 0.5) * 3.8 + (broad - 0.5) * 2.7
        + (body_tone - 0.5) * 2.6 + (barbs - 0.5) * 3.0
    )

    # A rounded meeting of the collar and flank avoids a rigid bib corner.
    difference = collar - flank
    signed_border = (
        0.5 * (collar + flank)
        - 0.5 * g.sqrt(difference * difference + 16.0)
    )
    softness = 1.18 + 0.77 * g.smooth(-35.0, 28.0, y)
    white_mask = g.smooth(
        -1.0, 1.0, (signed_border + border_noise) / softness
    )

    thigh = (
        g.smooth(34.0, 77.0, y)
        * (1.0 - g.smooth(2.5, 17.0, flank))
        * g.smooth(-6.0, 4.5, flank)
    )
    belly = g.mix(
        "belly_shadow", "white",
        g.sat(0.30 + clump * 0.75 + own * 0.14 - shade * 0.22 + (barbs - 0.5) * 0.45)
    )
    belly = g.mix(belly, "thigh", thigh * 0.54)
    colour = g.mix(mantle, belly, white_mask)

    # Facial shield, crown boundary and a recess behind the orbital plates.
    face = P["face"]
    cy, cz = face["centre"]
    ry, rz = face["radius"]
    fy = (y - cy) / ry
    rear_shift = g.maximum(y + 78.0, 0.0)
    fz = (z - cz + rear_shift * 0.155) / rz

    shape = g.sqrt(fy * fy + fz * fz)
    shield = (1.0 - shape) * 23.5
    shield = shield + 1.65 * g.cos((y + 85.0) * 0.16) * g.smooth(10.0, 29.0, z)
    shield = shield + 0.55 * (fine - 0.5) + 0.85 * (broad - 0.5)
    face_mask = g.smooth(-1.65, 1.65, shield)
    face_mask = face_mask * g.smooth(3.8, 7.3, abs(x))
    face_mask = face_mask * g.smooth(-39.0, -46.0, y)

    rear = g.smooth(-89.0, -51.0, y)
    cheek = g.mix("cheek_light", "cheek", 0.22 + fine * 0.49)
    cheek = g.mix(cheek, "cheek_rear", rear * 0.77)
    cheek = g.mix(
        "cheek_shadow", cheek,
        g.smooth(-0.5, 8.0, shield) * 0.32 + 0.68
    )

    ey, ez = face["eye"]
    eye_dy = y - ey
    eye_dz = z - ez
    eye_dist = g.sqrt(eye_dy * eye_dy + eye_dz * eye_dz)
    orbit = 1.0 - g.smooth(3.5, 7.8, eye_dist)
    cheek = g.mix(cheek, "cheek_shadow", orbit * 0.76)

    crease_line = (
        ez - 0.31 * eye_dy - 0.0043 * eye_dy * eye_dy
        + 0.40 * g.sin(eye_dy * 0.29)
    )
    crease = (
        g.band(z, crease_line, 0.76, 1.12)
        * g.smooth(2.0, 5.0, eye_dy)
        * (1.0 - g.smooth(17.0, 29.0, eye_dy))
    )
    cheek = g.mix(cheek, "crease", crease * 0.70)
    colour = g.mix(colour, cheek, face_mask)

    tone = (
        0.90 + fine * 0.07 + grain * 0.07 + barbs * 0.07
    )
    colour = g.multiply(colour, tone)
    rough = g.sat(
        0.60 + own * 0.14 + barbs * 0.14 + shade * 0.10
        + white_mask * 0.14 - head * 0.02
    )
    height = (
        (0.85 * relief - 0.45 * shade) * (1.0 - white_mask * 0.72) * (1.0 - face_mask) + barbs * 0.40 * (1.0 - face_mask * 0.6) + clump * 1.1 + fine * 0.12
        - crease * face_mask * 0.24
    )
    return g.finish(colour, rough, height, f["body_bump"], 0.75)


def wing_material():
    g = ShaderGraph("TuftedPuffin | Flight feathers", "wing", 0.76)
    f = P["feathers"]
    across, chord, side = g.attr("Flow")
    span, _, _ = g.attr("Field")
    lower = 1.0 - g.smooth(-0.35, 0.35, side)

    mottling = g.noise(across * 0.86, chord * 4.7, span / 55.0, detail=2.2)
    grain = g.noise(across * 6.7, chord * 4.0, span / 83.0, detail=1.5)
    curl = (mottling - 0.5) * 0.045
    q = across + 0.065 * g.sin(chord * PI) + curl
    unit = g.fract(q)
    margin = g.minimum(unit, 1.0 - unit)

    edge = 1.0 - g.smooth(0.01, f["edge_width"], margin)
    shadow = 1.0 - g.smooth(0.01, 0.105, unit)
    shaft = 1.0 - g.smooth(
        0.012, f["shaft_width"], abs(unit - 0.54)
    )

    primary = g.smooth(6.0, 8.0, across)
    feather_tone = g.noise(
        g.math("FLOOR", q) * 1.73, 0.9, 1.1, detail=1.0
    )

    # A slight asymmetric vane tone gives each feather its own orientation.
    vane = g.smooth(0.12, 0.83, unit)
    flight = g.mix(
        "wing", "wing_light",
        g.sat(0.07 + 0.34 * feather_tone + 0.13 * mottling + vane * 0.09)
    )
    flight = g.mix(flight, "wing_edge", edge * 0.20)
    flight = g.mix(flight, "wing_seam", shadow * 0.58)
    flight = g.mix(flight, "wing_shaft", shaft * 0.16)

    underflight = g.mix(
        "under_flight", "under_light",
        g.sat(0.09 + feather_tone * 0.46 + mottling * 0.16 + vane * 0.06)
    )
    underflight = g.mix(underflight, "under_edge", edge * 0.28)
    underflight = g.mix(
        underflight, "under_shadow", g.sat(shaft * 0.44 + shadow * 0.34)
    )
    flight = g.mix(flight, underflight, lower)

    greater_end = (
        0.609 - primary * 0.114
        + 0.044 * g.cos(TAU * (across + 0.46))
        + 0.028 * (mottling - 0.5)
    )
    median_end = (
        0.410 - primary * 0.067
        + 0.035 * g.cos(TAU * (across * 1.43 + 0.13))
        + 0.018 * (mottling - 0.5)
    )
    lesser_end = (
        0.241 - primary * 0.028
        + 0.024 * g.cos(TAU * (across * 2.05 + 0.58))
    )

    greater = 1.0 - g.smooth(-0.015, 0.015, chord - greater_end)
    median = 1.0 - g.smooth(-0.017, 0.017, chord - median_end)
    lesser = 1.0 - g.smooth(-0.019, 0.019, chord - lesser_end)

    def covert_course(freq, shift, end):
        local = g.fract(across * freq + shift + curl)
        seam = 1.0 - g.smooth(
            0.018, 0.15, g.minimum(local, 1.0 - local)
        )
        lip = g.band(chord, end, 0.014, 0.022)
        shade = g.band(chord, end + 0.024, 0.013, 0.024)
        return seam, lip, shade

    s0, e0, h0 = covert_course(1.00, 0.00, greater_end)
    s1, e1, h1 = covert_course(1.43, 0.63, median_end)
    s2, e2, h2 = covert_course(2.05, 0.08, lesser_end)
    seams = s0 * (1.0 - median) + s1 * median * (1.0 - lesser) + s2 * lesser
    lips = g.sat(e0 + e1 + e2)
    course_shadow = g.sat(h0 + h1 + h2)

    rows, row_relief, row_shade, row_tone = feather_rows(
        g, chord, across * 1.35, mottling - 0.5, 0.135, 1.0
    )
    cover = g.mix(
        "covert", "wing_light",
        g.sat((row_tone - 0.3) * 0.40 + mottling * 0.28 + rows * 0.30)
    )
    cover = g.multiply(cover, 1.0 - row_shade * 0.55 - h0 * 0.35)

    undercover = g.mix(
        "under_shadow", "under_covert",
        g.sat((mottling - 0.35) * 1.5 + (row_tone - 0.4) * 0.45 + rows * 0.30)
    )
    undercover = g.multiply(undercover, 1.0 - row_shade * 0.35 - h0 * 0.25)
    cover = g.mix(cover, undercover, lower)
    colour = g.mix(flight, cover, greater)

    scales, scale_relief, scale_shade, scale_tone = feather_rows(
        g, chord * 80.0, across * 2.5, mottling - 0.5, 6.5, 1.0
    )
    leading = 1.0 - g.smooth(0.072, 0.226, chord)
    leading_colour = g.mix("wing", "under_lead", lower)
    leading_colour = g.mix(leading_colour, "wing_light", scales * 0.22 + scale_tone * 0.12)
    colour = g.mix(colour, leading_colour, leading)
    colour = g.multiply(colour, 0.925 + 0.126 * grain + 0.037 * mottling)

    flight_height = 0.47 + shaft * 0.33 - shadow * 0.23 + edge * 0.09
    cover_height = (
        row_relief * 0.70 - row_shade * 0.40 - h0 * 0.30
    )
    height = (
        flight_height * (1.0 - greater)
        + cover_height * greater + grain * 0.20
        + leading * (scales * 0.12 + scale_relief * 0.14)
    )
    rough = 0.71 + 0.095 * grain + 0.045 * lower
    return g.finish(colour, rough, height, f["wing_bump"], 0.39)


def folded_material():
    g = ShaderGraph("TuftedPuffin | Folded feather tracts", "wing", 0.78)
    along, across, kind = g.attr("Flow")
    actual_y, _, _ = g.attr("Field")
    secondary = g.smooth(0.2, 0.8, kind)
    primary = g.smooth(1.2, 1.8, kind)

    noise = g.noise(along / 23.0, across * 5.7, kind * 3.0, detail=2.0)
    fibre = g.noise(along / 14.0, across * 23.0, kind * 1.5, detail=1.6)

    q = (
        across * (7.8 - primary * 2.3)
        + 0.006 * actual_y + 0.065 * (noise - 0.5)
    )
    fraction = g.fract(q)
    feather_edge = 1.0 - g.smooth(
        0.015, 0.16, g.minimum(fraction, 1.0 - fraction)
    )
    seam = 1.0 - g.smooth(0.01, 0.095, fraction)
    shaft = 1.0 - g.smooth(0.018, 0.13, abs(fraction - 0.53))

    long_colour = g.mix("wing", "wing_light", 0.10 + noise * 0.41)
    long_colour = g.mix(long_colour, "wing_edge", feather_edge * 0.24)
    long_colour = g.mix(long_colour, "wing_seam", seam * 0.58)
    long_colour = g.mix(long_colour, "wing_shaft", shaft * 0.24)

    rows, relief, shade, tone = feather_rows(
        g, along + across * 16.0, across * 4.6,
        noise - 0.5, 12.5, 1.0
    )
    short_colour = g.mix(
        "covert", "wing_light",
        g.sat((tone - 0.3) * 0.40 + noise * 0.25 + rows * 0.34)
    )
    short_colour = g.multiply(short_colour, 1.0 - shade * 0.60)

    tracts = g.maximum(secondary, g.smooth(100.0, 135.0, along))
    colour = g.mix(short_colour, long_colour, tracts)
    colour = g.multiply(colour, 0.925 + fibre * 0.15)
    height = (
        (relief * 0.75 - shade * 0.45) * (1.0 - tracts)
        + (shaft * 0.29 + (1.0 - seam) * 0.23) * tracts
        + fibre * 0.22
    )
    return g.finish(
        colour, 0.735 + fibre * 0.095, height,
        P["feathers"]["wing_bump"], 0.36
    )


def tail_material():
    g = ShaderGraph("TuftedPuffin | Tail feathers", "tail", 0.78)
    across, along, _ = g.attr("Flow")
    fibre = g.noise(across * 5.8, along * 3.3, 0.6, detail=1.7)
    q = g.fract(across + 0.035 * (fibre - 0.5))
    edge = 1.0 - g.smooth(0.02, 0.15, g.minimum(q, 1.0 - q))
    shaft = 1.0 - g.smooth(0.02, 0.13, abs(q - 0.50))
    colour = g.mix("tail", "tail_edge", 0.09 + 0.36 * edge + 0.22 * shaft)
    colour = g.multiply(colour, 0.90 + fibre * 0.20)
    return g.finish(
        colour, 0.74 + fibre * 0.09,
        fibre * 0.38 + shaft * 0.34 - edge * 0.18,
        0.00014, 0.33
    )


def bill_material():
    g = ShaderGraph("TuftedPuffin | Breeding bill", "bill_red", 0.37)
    length, level, seam_distance = g.attr("Flow")
    x, y, z = g.attr("Anatomy")
    bands = P["bill_bands"]

    texture = g.noise(length / 5.2, level * 4.1, x / 4.8, detail=1.8)
    striation = g.noise(length / 2.8, level * 1.5, x / 6.2, detail=1.3)

    upper = g.smooth(-0.08, 0.09, level)
    bend = 3.25 * level * level - 1.55 * level
    u = length + bend + (texture - 0.5) * 0.29

    slate = g.mix(
        "bill_dark", "bill_slate",
        g.sat(0.47 + texture * 0.49 + level * 0.14)
    )
    red = g.mix(
        "bill_red", "bill_orange",
        g.sat(0.18 + texture * 0.36 + level * 0.27)
    )
    colour = g.mix(
        slate, red, g.smooth(bands[1] - 0.8, bands[1] + 0.8, u)
    )

    basal = g.band(u, bands[0], 1.55, 1.12)
    yellow = g.band(u, bands[1], 1.57, 1.04)
    colour = g.mix(colour, "bill_ridge", basal)
    colour = g.mix(colour, "bill_yellow", yellow)

    grooves = g.maximum(
        g.band(u, bands[2], 0.80, 0.91),
        g.band(u, bands[3], 0.78, 0.91)
    )
    grooves = g.maximum(grooves, g.band(u, bands[4], 0.75, 0.92))
    grooves = grooves * (0.28 + upper * 0.72)
    colour = g.mix(colour, "bill_groove", grooves * 0.68)
    colour = g.mix(colour, "bill_tip", g.smooth(35.8, 39.5, length) * 0.70)

    nostril_x = (u - 7.6) / 2.45
    nostril_z = (level - 0.54 + (u - 7.6) * 0.018) / 0.061
    nostril = (
        1.0 - g.smooth(
            0.48, 1.12,
            g.sqrt(nostril_x * nostril_x + nostril_z * nostril_z)
        )
    )
    colour = g.mix(colour, "nostril", nostril * 0.85)

    seam = 1.0 - g.smooth(0.28, 1.12, seam_distance)
    seam = seam * (1.0 - g.smooth(36.0, 39.0, length))
    colour = g.mix(colour, "bill_seam", seam * 0.96)
    colour = g.multiply(colour, 0.967 + striation * 0.068)
    height = (
        striation * 0.12 + texture * 0.10
        + basal * 0.51 + yellow * 0.35
        - grooves * 0.37 - seam * 0.52 - nostril * 0.50
    )
    return g.finish(
        colour, 0.40 + texture * 0.16,
        height, P["feathers"]["bill_bump"], 0.42
    )


def eye_material():
    g = ShaderGraph("TuftedPuffin | Eye and orbital skin", "eye", 0.15)
    radius, _, _ = g.attr("Flow")
    iris = g.smooth(1.0, 2.80, radius)
    ring = g.smooth(3.35, 3.60, radius)
    outer = g.smooth(3.70, 4.05, radius)
    colour = g.mix("eye", "iris", g.smooth(1.75, 2.15, radius) * 0.95)
    orbital = g.mix("orbital", "orbital_edge", outer * 0.95)
    colour = g.mix(colour, orbital, ring)
    return g.finish(colour, 0.105 + 0.302 * ring)


def plate_material():
    g = ShaderGraph("TuftedPuffin | Orbital plates", "plate", 0.48)
    rim, _, _ = g.attr("Flow")
    return g.finish(g.mix("plate_edge", "plate", g.sat(rim)), 0.45)


def rosette_material():
    g = ShaderGraph("TuftedPuffin | Gape rosette", "rosette", 0.42)
    radial, sn, cs = g.attr("Flow")
    angle = g.math("ARCTAN2", sn, cs)
    ridges = 0.5 + 0.5 * g.cos(angle * 5.0 + 0.55 * radial)
    folds = g.smooth(0.20, 0.82, ridges)
    colour = g.mix(
        "rosette_dark", "rosette", 0.42 + folds * 0.49 + radial * 0.063
    )
    return g.finish(
        colour, 0.375 + folds * 0.09,
        folds * radial, 0.00017, 0.51
    )


def foot_material():
    g = ShaderGraph("TuftedPuffin | Wet webbed feet", "foot", 0.40)
    across, length, toe = g.attr("Flow")
    n = g.noise(across * 5.0, length / 7.0, 1.0, detail=1.7)
    scales = 0.5 + 0.5 * g.cos(length * 1.92 + n * 0.8)
    web = g.smooth(29.0, 47.0, length) * (1.0 - toe)
    colour = g.mix(
        "foot", "foot_light", 0.13 + n * 0.37 + scales * toe * 0.15
    )
    colour = g.mix(colour, "foot_web", web * 0.75)
    claw = g.smooth(67.0, 70.0, length) * g.smooth(0.42, 0.90, toe)
    colour = g.mix(colour, "claw", claw * 0.89)
    return g.finish(
        colour, 0.315 + n * 0.135,
        0.52 * toe + 0.14 * n + 0.15 * scales * toe,
        0.00013, 0.38
    )


def tuft_material():
    g = ShaderGraph("TuftedPuffin | Head plumes", "tuft", 0.62)
    along, across, _ = g.attr("Flow")
    strands = g.noise(across * 11.0, along * 1.1, 0.3, detail=1.8)
    colour = g.mix("tuft_dark", "tuft", g.smooth(0.30, 0.62, strands + along * 0.10))
    return g.finish(colour, 0.58 + strands * 0.16, strands, 0.00025, 0.45)


M = {
    "tuft": tuft_material(),
    "body": feather_material(),
    "wing": wing_material(),
    "folded": folded_material(),
    "tail": tail_material(),
    "bill": bill_material(),
    "eye": eye_material(),
    "plate": plate_material(),
    "rosette": rosette_material(),
    "foot": foot_material(),
}


# ---------------------------------------------------------------------------
# Continuous flight and floating body skins
# ---------------------------------------------------------------------------

def body_skin(builder, seated):
    builder.material(M["body"])
    prefix = "sit" if seated else "flight"
    sections = P[prefix + "_sections"]
    start_y, start_z = P[prefix + "_start"]
    end_y, end_z = P[prefix + "_end"]
    n = P["body_segments"]
    head_offset = P["sitting_head_offset"] if seated else 0.0
    first_face = len(builder.faces)

    front = builder.vertex(
        (0.0, start_y, start_z),
        (0.0, 0.0, 1.0),
        (-76.0, -32.0, 1.0),
        (0.0, start_y, start_z - head_offset)
    )

    previous = [V((0.0, start_y, start_z)) for _ in range(n)]
    distances = [0.0] * n
    rings = []

    for i, row in enumerate(sections):
        yd, zd, yv, zv, width = row
        ring = []

        for j in range(n):
            angle = TAU * j / n
            sn = math.sin(angle)
            cs = math.cos(angle)
            t = 0.5 * (1.0 + cs)
            y = lerp(yv, yd, t)
            z = lerp(zv, zd, t)
            x = width * sn

            if not seated:
                amp, centre_y, sy, centre_z, sz = P["shoulder_swell"]
                swell = amp * math.exp(
                    -((y - centre_y) / sy) ** 2
                    -((z - centre_z) / sz) ** 2
                )
                x += swell * sn
                z += 0.32 * swell * max(cs, 0.0)
            elif z < 0.0:
                x *= 1.0 + 0.040 * min(1.0, -z / 21.0)

            point = V((x, y, z))
            distances[j] += (point - previous[j]).length
            previous[j] = point

            if seated:
                # The white breast rises naturally into the black neck.
                front_curve = max(0.0, -y - 32.0)
                boundary = (
                    12.4 - 0.064 * (y + 5.0)
                    + 0.00665 * front_curve * front_curve
                    - 13.5 * clamp((y - 70.0) / 37.0)
                )
                boundary += 1.1 * math.sin(y * 0.056) * abs(sn)
                flank = boundary - z
                collar = 75.0 - z + 0.080 * (-y - 50.0)
                head = 1.0 - clamp((i - 5.0) / 5.8)
            else:
                # Curved ventral collar and a soft taper toward the rump.
                collar = y + 39.5 - 0.37 * z - 0.038 * abs(x)
                boundary = (
                    -1.0 - 0.040 * max(y, 0.0)
                    - 0.00205 * max(0.0, y - 28.0) ** 2
                )
                boundary += 1.15 * math.sin(0.080 * y + 0.45) * abs(sn)
                flank = boundary - z
                head = 1.0 - clamp((i - 4.4) / 4.3)

            ring.append(builder.vertex(
                point,
                (distances[j], sn, cs),
                (collar, flank, head),
                (x, y, z - head_offset)
            ))
        rings.append(ring)

    rear = builder.vertex(
        (0.0, end_y, end_z),
        (sum(distances) / n + 7.0, 0.0, 1.0),
        (110.0, -33.0, 0.0),
        (0.0, end_y, end_z - head_offset)
    )
    builder.closed_loft(front, rings, rear)
    builder.remember_skin(first_face)


# ---------------------------------------------------------------------------
# Bill, orbital details and gape
# ---------------------------------------------------------------------------

def add_bill(builder, offset):
    builder.material(M["bill"])
    sy, sz = P["bill_start"]
    ey, ez = P["bill_end"]
    first = builder.vertex(
        (0.0, sy, sz + offset), (-7.0, 0.0, 5.0),
        anatomy=(0.0, sy, sz)
    )
    rings = []

    for y0, top, gape, bottom, width, rake in P["bill_sections"]:
        ring = []
        for rx, v in P["bill_profile"]:
            z = gape + v * ((top - gape) if v >= 0.0 else (gape - bottom))
            y = y0 + rake * abs(v) ** 1.6
            x = width * rx
            if v > 0.0:
                x *= 1.0 - 0.057 * v * v
            ring.append(builder.vertex(
                (x, y, z + offset),
                (-101.0 - y0, v, abs(z - gape)),
                anatomy=(x, y, z)
            ))
        rings.append(ring)

    last = builder.vertex(
        (0.0, ey, ez + offset),
        (39.0, 0.21, 2.0),
        anatomy=(0.0, ey, ez)
    )
    builder.closed_loft(first, rings, last)


def add_orbital_plate(builder, side, polygon, offset):
    builder.material(M["plate"])
    back, front = P["face"]["plate_depth"]
    layers = []

    for k, height in enumerate((back, front)):
        ring = []
        for y, z0 in polygon:
            z = z0 + offset
            x = builder.surface_x(y, z)
            ring.append(builder.vertex(
                (side * (x + height), y, z),
                (float(k), 0.0, 0.0)
            ))
        layers.append(ring)

    builder.face(tuple(reversed(layers[0])), False)
    builder.face(tuple(layers[1]), False)
    builder.link_rings(layers[0], layers[1])


def add_eye(builder, side, offset):
    f = P["face"]
    cy, cz = f["eye"]
    cz += offset
    centre_x = builder.surface_x(cy, cz)

    dy = (
        builder.surface_x(cy + 1.0, cz)
        - builder.surface_x(cy - 1.0, cz)
    ) * 0.5
    dz = (
        builder.surface_x(cy, cz + 1.0)
        - builder.surface_x(cy, cz - 1.0)
    ) * 0.5

    normal = V((side, -dy, -dz)).normalized()
    tangent_y = V((side * dy, 1.0, 0.0)).normalized()
    tangent_z = normal.cross(tangent_y).normalized() * side
    centre = V((side * centre_x, cy, cz))

    builder.material(M["eye"])
    start = builder.vertex(
        centre + normal * f["eye_back"], (4.55, 0.0, 0.0)
    )
    rings = []

    for radius, proud in f["eye_profile"]:
        ring = []
        for j in range(f["eye_segments"]):
            angle = TAU * j / f["eye_segments"]
            ca, sa = math.cos(angle), math.sin(angle)
            point = (
                centre + tangent_y * (radius * ca)
                + tangent_z * (radius * f["eye_aspect"] * sa)
                + normal * proud
            )
            ring.append(builder.vertex(point, (radius, ca, sa)))
        rings.append(ring)

    end = builder.vertex(
        centre + normal * f["eye_apex"], (0.0, 0.0, 0.0)
    )
    builder.closed_loft(start, rings, end)
    add_ornament(builder, side, offset)


def lock(builder, points, widths, thickness, side):
    """One closed flattened lock of plumes or horn along a curve; points are (x, y, z) for the left side."""
    builder.material(M["tuft"])
    pts = [V((side * x, y, z)) for x, y, z in points]
    rings, n = [], (4 if len(points) > 5 else 5)
    for k, (p, w) in enumerate(zip(pts, widths)):
        if k == len(pts) - 1:
            break
        ahead = (pts[k + 1] - pts[max(0, k - 1)]).normalized()
        out = V((side, 0.0, 0.25))
        out = (out - ahead * out.dot(ahead)).normalized()
        wide = ahead.cross(out).normalized()
        ring = []
        for j in range(n):
            a = TAU * j / n
            q = p + wide * (w * math.cos(a)) + out * (thickness * min(1.0, 0.35 + w / max(widths)) * math.sin(a))
            ring.append(builder.vertex(q, (k / (len(pts) - 1.0), math.cos(a), 0.0)))
        rings.append(ring)
    root = builder.vertex(pts[0] - (pts[1] - pts[0]) * 0.25, (0.0, 0.0, 0.0))
    builder.closed_loft(root, rings, builder.vertex(pts[-1], (1.0, 0.0, 0.0)))


def add_ornament(builder, side, offset):
    ey, ez = P["face"]["eye"]
    surface = lambda y, z: builder.surface_x(y, z + offset)
    # long pale plumes from behind the eye, hanging back over the nape and curling at the end
    for lift, length, width, fan in ((3.2, 50.0, 3.6, 0.0), (4.4, 42.0, 2.6, 5.5), (2.2, 38.0, 2.4, -5.0)):
        points, widths = [], []
        for k in range(6):
            t = k / 5.0
            y = ey + 3.0 + length * t
            z = ez + lift + fan * t * t + 3.5 * math.sin(PI * min(1.0, t * 1.2)) - 15.0 * t * t * t
            x = max(surface(y, z), surface(y, ez) * 0.55) - 0.35 + (0.12 * abs(fan) + 1.1) * t
            points.append((x, y, z + offset))
            widths.append(width * (0.30 + 0.85 * math.sin(PI * min(1.0, 0.10 + 0.72 * t))) * (1.0 - 0.75 * t ** 4))
        lock(builder, points, widths, 0.95, side)


def add_rosette(builder, side, offset):
    builder.material(M["rosette"])
    f = P["face"]
    cy, cz, ry, rz = f["rosette"]
    cz += offset
    n = f["rosette_segments"]
    cx = builder.surface_x(cy, cz)

    start = builder.vertex(
        (side * (cx - 4.0), cy, cz), (1.0, 0.0, 1.0)
    )
    rings = []

    for radius, proud in ((1.0, -0.76), (0.80, 1.48)):
        ring = []
        for j in range(n):
            angle = TAU * j / n
            sn, cs = math.sin(angle), math.cos(angle)
            lobes = 1.0 + 0.082 * math.cos(5.0 * angle)
            y = cy + radius * ry * cs * lobes
            z = cz + radius * rz * sn * lobes
            surface = max(builder.surface_x(y, z), 5.0)
            x = surface + proud + 0.25 * math.cos(5.0 * angle)
            ring.append(builder.vertex(
                (side * x, y, z), (radius, sn, cs)
            ))
        rings.append(ring)

    end = builder.vertex(
        (side * (cx + 2.17), cy, cz), (0.0, 0.0, 1.0)
    )
    builder.closed_loft(start, rings, end)


def head_details(builder, seated):
    offset = P["sitting_head_offset"] if seated else 0.0
    add_bill(builder, offset)
    for side in (-1, 1):
        add_eye(builder, side, offset)
        add_rosette(builder, side, offset)


# ---------------------------------------------------------------------------
# Tail fan and closed webbed feet
# ---------------------------------------------------------------------------

def add_tail(builder, seated):
    builder.material(M["tail"])
    t = P["tail"]
    y0, z0, y1, z1 = t["sitting" if seated else "flight"]
    n = t["feathers"]

    samples, root, edge, extras = [], [], [], []

    for j in range(n + 1):
        root.append(len(samples))
        samples.append((j / n, 0.0, 0.0))

    for j in range(n + 1):
        edge.append(len(samples))
        samples.append((j / n, 1.0, 0.0))

    for j in range(n):
        pair = []
        for u, scallop in ((0.30, 0.84), (0.67, 1.0)):
            pair.append(len(samples))
            samples.append(((j + u) / n, 1.0, scallop))
        extras.append(pair)

    upper, lower = [], []
    for q, s, scallop in samples:
        a = 2.0 * q - 1.0
        x = a * lerp(t["root_width"], t["end_width"], s)
        y = lerp(y0, y1 - t["scallop"], s)
        y += s * (t["scallop"] * scallop - t["rounding"] * a * a)
        z = lerp(z0, z1, s) + 1.65 * (1.0 - a * a)
        z += 0.29 * math.cos(TAU * q * n) * s
        thick = lerp(t["root_thickness"], t["end_thickness"], s)
        for array, sign in ((upper, 1.0), (lower, -1.0)):
            array.append(builder.vertex(
                (x, y, z + sign * thick * 0.5),
                (q * n, s, sign)
            ))

    polygons = []
    for j in range(n):
        a, b = root[j], root[j + 1]
        c, d = edge[j], edge[j + 1]
        e, f = extras[j]
        polygons.extend(((a, b, f), (b, d, f), (a, f, e), (a, e, c)))

    close_double_surface(builder, upper, lower, polygons)


def add_foot(builder, side):
    builder.material(M["foot"])
    foot = P["foot"]
    samples = foot["across"]
    rows = foot["sections"]
    upper, lower, polygons = [], [], []

    for i, (cx, cy, cz, width, thickness) in enumerate(rows):
        for j, a in enumerate(samples):
            extension = foot["end_offsets"][j] if i == len(rows) - 1 else 0.0
            toe = max(
                math.exp(-((a - centre) / 0.164) ** 2)
                for centre in (-0.85, 0.0, 0.85)
            )

            spread = i / (len(rows) - 1)
            y = cy + extension
            x = cx + a * width + a * extension * 0.068
            z = cz + extension * 0.425
            z += 0.62 * (1.0 - a * a) - 1.0 * a * spread
            z += 0.56 * toe * spread

            h = thickness * (1.0 - 0.46 * spread + 0.50 * toe * spread)
            h *= 1.0 - 0.33 * abs(a) ** 4

            for array, sign in ((upper, 1.0), (lower, -1.0)):
                array.append(builder.vertex(
                    (side * x, y - sign * h * 0.39, z + sign * h),
                    (a, y - rows[0][1], toe)
                ))

    width = len(samples)
    for i in range(len(rows) - 1):
        for j in range(width - 1):
            a = i * width + j
            polygons.append((a, a + 1, a + width + 1, a + width))

    close_double_surface(builder, upper, lower, polygons)


def body():
    builder = MeshBuilder()
    body_skin(builder, False)
    head_details(builder, False)
    add_tail(builder, False)
    add_foot(builder, 1)
    add_foot(builder, -1)
    return builder.finish(P["name"])


# ---------------------------------------------------------------------------
# Spread cambered wings with continuous feathered outlines
# ---------------------------------------------------------------------------

def wing(side):
    builder = MeshBuilder()
    builder.material(M["wing"])
    sections = P["wing_sections"]
    profile = P["wing_profile"]
    scallop_start = P["wing_scallop_start"]
    wrist = P["wing_wrist"]
    edge_half = P["wing_edge_thickness"] * 0.5
    rings = []

    def make_point(section, fraction, multiplier, surface, index):
        lx, ly, tx, ty, base, thickness = section
        chord = math.hypot(tx - lx, ty - ly)
        x = lerp(lx, tx, fraction)
        y = lerp(ly, ty, fraction)

        camber = (
            P["wing_camber"] * min(1.0, chord / 72.0)
            * math.sin(PI * fraction) * (1.1 - 0.35 * fraction)
        )
        z = base + camber
        z -= 0.85 * fraction * min(1.0, chord / 45.0)

        if fraction >= 0.9999:
            z += surface * edge_half
        else:
            z += multiplier * thickness * 0.5
            z += surface * edge_half * fraction ** 4

        return builder.vertex(
            (side * x, y, z),
            (index - scallop_start, fraction, surface),
            (x, y, z)
        )

    for i, section in enumerate(sections):
        ring = [
            make_point(section, fraction, multiplier, surface, float(i))
            for fraction, multiplier, surface in profile
        ]
        rings.append(ring)

    rx, ry, rz = P["wing_root"]
    root = builder.vertex(
        (side * rx, ry, rz),
        (-5.0, 0.43, 0.0), (rx, ry, rz)
    )
    n = len(profile)
    for j in range(n):
        k = (j + 1) % n
        builder.face((root, rings[0][k], rings[0][j]))

    for i in range(len(sections) - 1):
        a, b = rings[i], rings[i + 1]

        if i < scallop_start:
            builder.link_rings(a, b)
            continue

        for j in range(n):
            if j in (6, 7, 8):
                continue
            k = (j + 1) % n
            builder.quad(a[j], a[k], b[k], b[j])

        if i < wrist:
            extension = P["secondary_extensions"][i - scallop_start]
            shape = P["secondary_shape"]
        else:
            extension = P["primary_extensions"][i - wrist]
            shape = P["primary_shape"]

        upper = [a[7]]
        lower = [a[8]]
        sec_a = sections[i]
        sec_b = sections[i + 1]

        for u, factor in shape:
            lx, ly, tx, ty, datum, thickness = [
                lerp(sec_a[k], sec_b[k], u) for k in range(6)
            ]
            dx = tx - lx
            dy = ty - ly
            chord = max(0.01, math.hypot(dx, dy))
            reach = extension * factor

            # The vanes fan backwards and outwards with increasing span.
            x = tx + dx / chord * reach
            y = ty + dy / chord * reach
            z = datum - 0.85
            z += 0.33 * math.sin(PI * u)
            z += 0.18 * math.sin((i + u) * 1.85)
            z -= 0.022 * reach

            for array, sign in ((upper, 1.0), (lower, -1.0)):
                array.append(builder.vertex(
                    (side * x, y, z + sign * edge_half),
                    (i + u - scallop_start, 1.0 + reach / chord, sign),
                    (x, y, z)
                ))

        upper.append(b[7])
        lower.append(b[8])
        mid = len(upper) // 2

        for j in range(len(upper) - 1):
            anchor = a[6] if j < mid else b[6]
            builder.face((anchor, upper[j], upper[j + 1]))
            anchor_low = a[9] if j < mid else b[9]
            builder.face((anchor_low, lower[j + 1], lower[j]))
            builder.quad(
                upper[j], lower[j], lower[j + 1], upper[j + 1]
            )

        builder.face((a[6], upper[mid], b[6]))
        builder.face((a[9], b[9], lower[mid]))

    tx, ty, tz = P["wing_tip"]
    tip = builder.vertex(
        (side * tx, ty, tz),
        (17.30, 0.78, 0.0), (tx, ty, tz)
    )

    last = rings[-1]
    for j in range(n):
        k = (j + 1) % n
        builder.face((last[j], last[k], tip))

    sx, sy, sz = P["shoulder"]
    pivot = (side * sx, sy, sz)
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    return builder.finish(name, origin=pivot, location=pivot)


# ---------------------------------------------------------------------------
# Folded wing layers, fitted independently to the floating bird
# ---------------------------------------------------------------------------

def add_conforming_fold(builder, side, fold):
    builder.material(M["folded"])
    kind = fold["kind"]
    segments = fold["segments"]
    sy, sz = fold["start"]
    ey, ez = fold["end"]

    sx = max(1.0, builder.surface_x(sy, sz) - 2.5)
    ex = max(1.0, builder.surface_x(ey, ez) - 2.4)
    start = builder.vertex(
        (side * sx, sy, sz),
        (0.0, 0.50, float(kind)),
        (sy, 0.0, 0.0)
    )
    rings = []

    for y, low_z, high_z, thickness in fold["rows"]:
        ring = []
        for j in range(segments):
            angle = TAU * j / segments
            sn, cs = math.sin(angle), math.cos(angle)
            t = (1.0 + cs) * 0.5
            z = lerp(low_z, high_z, t)
            surface = builder.surface_x(y, z)

            # Both margins penetrate the body. The exposed centre follows
            # its curvature and the concealed half closes inside the skin.
            if sn >= 0.0:
                protrusion = thickness * sn - 1.1
            else:
                protrusion = thickness * sn * 0.63 - 1.1

            x = max(0.8, surface + protrusion)
            ring.append(builder.vertex(
                (side * x, y, z),
                (y - sy, t, float(kind)),
                (y, sn, cs)
            ))
        rings.append(ring)

    end = builder.vertex(
        (side * ex, ey, ez),
        (ey - sy, 0.50, float(kind)),
        (ey, 0.0, 0.0)
    )
    builder.closed_loft(start, rings, end)


def add_folded_primaries(builder, side):
    builder.material(M["folded"])
    fold = P["folded_primaries"]
    segments = fold["segments"]
    sx, sy, sz = fold["start"]
    ex, ey, ez = fold["end"]

    crossing = 1.54 if side > 0 else -1.54
    start = builder.vertex(
        (side * sx, sy, sz),
        (0.0, 0.50, 2.0),
        (sy, 0.0, 0.0)
    )
    rings = []

    for y, xl, zl, xh, zh, bulge in fold["rows"]:
        ring = []
        dx = xh - xl
        dz = zh - zl
        length = max(0.001, math.hypot(dx, dz))
        nx = dz / length
        nz = -dx / length
        rear_weight = clamp((y - 74.0) / 49.0)

        for j in range(segments):
            angle = TAU * j / segments
            sn, cs = math.sin(angle), math.cos(angle)
            t = (1.0 + cs) * 0.5

            # Long curved primaries arch over the rump and cross at the tip.
            convexity = bulge * sn * (1.0 if sn >= 0.0 else 0.33)
            x = lerp(xl, xh, t) + convexity * nx
            z = lerp(zl, zh, t) + convexity * nz
            z += crossing * rear_weight

            ring.append(builder.vertex(
                (side * x, y, z),
                (y - sy, t, 2.0),
                (y, sn, cs)
            ))
        rings.append(ring)

    end = builder.vertex(
        (side * ex, ey, ez + crossing),
        (ey - sy, 0.54, 2.0),
        (ey, 0.0, 0.0)
    )
    builder.closed_loft(start, rings, end)


def sitting():
    builder = MeshBuilder()
    body_skin(builder, True)
    head_details(builder, True)
    add_tail(builder, True)

    for side in (1, -1):
        add_conforming_fold(builder, side, P["folded_secondaries"])
        add_folded_primaries(builder, side)
        add_conforming_fold(builder, side, P["folded_coverts"])

    obj = builder.finish(
        "Move_Sitting", location=P["sitting_origin"]
    )
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Assemble the four meshes, preserving local animation pivots.
# ---------------------------------------------------------------------------

puffin = body()
left_wing = wing(1)
right_wing = wing(-1)
floating = sitting()

parts = (puffin, left_wing, right_wing, floating)

for obj in (left_wing, right_wing, floating):
    obj.parent = puffin
    obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
    obj.rotation_mode = 'XYZ'

triangle_count = 0
for obj in parts:
    obj.data.calc_loop_triangles()
    triangle_count += len(obj.data.loop_triangles)
    assert len(obj.data.uv_layers) == 0
    assert len(obj.data.materials) > 0

assert len(parts) == 4
assert triangle_count <= 6500, (
    "TuftedPuffin triangle budget exceeded: %d" % triangle_count
)
