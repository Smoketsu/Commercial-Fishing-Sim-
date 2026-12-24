import bpy
import bmesh
import math
import random
from mathutils import Vector

# Steller's eider, adult male in breeding plumage.
# Dimensions in this dictionary are millimetres. Colours are sRGB bytes.
# Geometry is converted to metres when the meshes are built.
SPECIES = {
    "name": "StellersEider",
    "seed": 38147,
    "unit": 0.001,
    "bake_separation": 0.500,
    "shoulder": (47.0, -45.0, 24.0),
    "span": 730.0,
    "flight_segments": 18,
    "sitting_segments": 28,
    "head_lift": (44.0, 121.5),
    "front_pole": (-194.0, 34.0),

    # Station, half-width, dorsal height, ventral height.
    # The head is sampled particularly closely.
    "body_profile": [
        (-192,  6.5, 43.0,  27.0),
        (-189, 11.5, 49.0,  22.0),
        (-186, 15.0, 54.5,  18.0),
        (-182, 19.0, 59.0,  14.0),
        (-177, 22.5, 62.0,  11.0),
        (-172, 24.5, 63.0,   9.0),
        (-167, 25.5, 63.5,   8.0),
        (-161, 26.0, 63.5,   7.0),
        (-154, 26.2, 63.0,   6.0),
        (-147, 25.6, 62.2,   5.0),
        (-141, 24.1, 60.2,   4.0),
        (-136, 22.9, 57.5,   3.0),
        (-131, 22.0, 53.5,   1.5),
        (-126, 21.5, 50.0,  -0.5),
        (-121, 21.6, 47.5,  -3.0),
        (-116, 22.5, 45.5,  -6.0),
        (-110, 24.5, 44.5, -10.0),
        (-104, 27.5, 44.0, -15.0),
        ( -98, 31.5, 44.5, -21.0),
        ( -92, 36.5, 46.0, -27.0),
        ( -85, 42.0, 48.0, -34.0),
        ( -76, 48.0, 51.0, -41.0),
        ( -65, 54.0, 54.5, -48.0),
        ( -52, 58.5, 57.0, -53.0),
        ( -35, 61.0, 59.0, -57.0),
        ( -15, 62.0, 59.5, -58.5),
        (   6, 61.5, 58.0, -58.0),
        (  28, 59.0, 55.0, -55.0),
        (  50, 55.5, 50.5, -50.0),
        (  70, 51.0, 44.5, -43.0),
        (  88, 45.5, 37.0, -35.0),
        ( 104, 40.0, 29.5, -27.0),
        ( 118, 35.0, 23.0, -19.0),
        ( 130, 31.5, 17.5, -12.0),
        ( 141, 29.0, 13.0,  -6.0),
    ],

    # Seated profile from the lower cheek into the raised tail.
    # Station, dorsal Y/Z, ventral Y/Z, half-width.
    # Oblique rings allow the throat to turn down over the breast.
    "sitting_profile": [
        (-147, -103, 183.7, -104, 125.0, 25.6),
        (-141,  -97, 181.7, -101, 121.0, 24.1),
        (-136,  -92, 179.0, -100, 115.0, 22.9),
        (-131,  -87, 174.0, -100, 108.0, 22.0),
        (-126,  -83, 166.0, -102, 101.0, 21.7),
        (-121,  -81, 157.0, -105,  94.0, 22.0),
        (-116,  -80, 148.0, -109,  87.0, 23.0),
        (-110,  -79, 139.0, -113,  79.0, 25.0),
        (-104,  -78, 130.0, -118,  70.0, 28.0),
        ( -98,  -76, 121.0, -122,  61.0, 32.0),
        ( -92,  -73, 112.0, -126,  51.0, 37.0),
        ( -85,  -68, 104.0, -128,  39.0, 43.0),
        ( -76,  -61,  97.0, -128,  26.0, 49.0),
        ( -65,  -52,  91.0, -125,  11.0, 54.5),
        ( -52,  -41,  88.0, -117,  -5.0, 59.0),
        ( -35,  -27,  88.0, -101, -22.0, 62.0),
        ( -15,  -12,  89.0,  -79, -35.0, 63.0),
        (   6,    6,  90.0,  -52, -42.0, 62.5),
        (  28,   25,  88.0,  -22, -45.0, 61.5),
        (  50,   45,  85.0,    9, -43.0, 59.0),
        (  70,   65,  80.0,   39, -36.0, 55.0),
        (  88,   85,  75.0,   66, -21.0, 50.0),
        ( 104,  101,  71.0,   90,  -4.0, 44.0),
        ( 118,  117,  67.0,  111,  15.0, 38.0),
        ( 130,  130,  65.0,  129,  33.0, 33.0),
        ( 141,  141,  65.0,  141,  47.0, 29.0),
    ],

    # Y, half-width, flight centre Z, seated centre Z, half-thickness.
    "tail": [
        (157.0, 30.5,  4.0, 61.0, 5.0),
        (187.0, 28.5,  3.0, 71.0, 2.7),
        (225.0, 22.0,  3.5, 86.0, 0.8),
    ],
    "tail_sweep": 22.0,
    "tail_notch": 4.0,

    # Y, half-width, upper surface, lower surface, commissure height.
    "bill": [
        (-224.5,  7.0, 29.8, 26.9, 27.9),
        (-223.0, 10.2, 31.3, 25.5, 27.6),
        (-220.0, 11.1, 32.8, 24.2, 27.7),
        (-215.0, 11.5, 34.8, 22.9, 28.0),
        (-209.0, 11.8, 37.0, 21.5, 28.4),
        (-203.0, 12.0, 39.8, 20.2, 28.9),
        (-197.0, 12.7, 43.0, 19.1, 29.3),
        (-191.0, 13.7, 46.0, 18.0, 29.8),
        (-184.0, 14.3, 48.0, 17.5, 30.3),
    ],
    "bill_segments": 12,
    "bill_tip": (-225.0, 28.2),
    "bill_back": (-180.0, 32.0),
    "eye": (-167.0, 40.5, 3.5),
    "eye_segments": 10,
    "eye_rings": [(1.04, -0.38), (0.79, 0.48)],
    "eye_dome": 0.82,
    "eye_back": 2.2,
    "nostril": (-201.0, 8.1, 3.3, 1.15),
    "feet": [
        # Y, X, Z, half-width, half-depth.
        (106.0, 19.0, -21.0, 4.4, 4.7),
        (121.0, 19.5, -22.5, 5.0, 4.8),
        (144.0, 18.0, -15.5, 6.3, 3.5),
        (160.0, 15.0, -10.0, 4.5, 2.0),
    ],
    "foot_segments": 6,

    # Each station describes a feather boundary in plan view.
    # Leading X/Y, trailing X/Y, maximum section thickness.
    # The sweep of these ruling lines follows the flight feathers.
    "wing_outline": [
        ( 47.0, -86.0,  51.0,  14.0, 20.0),
        ( 57.0, -89.0,  67.0,  12.5, 19.0),
        ( 68.0, -92.0,  83.0,   9.0, 18.0),
        ( 80.0, -95.0, 100.0,   5.0, 17.0),
        ( 93.0, -98.0, 117.0,   0.5, 16.0),
        (106.0,-101.0, 134.0,  -5.0, 15.2),
        (120.0,-104.0, 151.0, -11.0, 14.6),
        (135.0,-106.0, 169.0, -16.0, 14.0),
        (150.0,-108.0, 187.0, -16.0, 13.8),
        (166.0,-109.0, 206.0, -12.0, 13.4),
        (183.0,-109.0, 225.0,  -6.0, 13.0),
        (201.0,-107.5, 251.0,   0.0, 12.2),
        (221.0,-103.0, 278.0,   5.0, 11.3),
        (242.0, -96.0, 305.0,   7.0, 10.0),
        (263.0, -87.0, 331.0,   5.0,  8.2),
        (283.0, -77.0, 352.0,  -3.0,  6.0),
        (301.0, -67.0, 365.0, -18.0,  2.0),
    ],
    "wing_root": [
        (22.0, -54.0, 22.0, -34.0,  8.0, -1.50),
        (27.0, -68.0, 28.0, -18.0, 15.0, -1.00),
        (35.0, -79.0, 38.0,   1.0, 19.0, -0.50),
    ],
    "wing_root_pole": (19.5, -44.0, 24.0),
    "wing_section": [
        # Chord coordinate, half-thickness factor, surface orientation.
        (0.000,  0.000,  0.0),
        (0.055,  0.840,  1.0),
        (0.215,  1.000,  1.0),
        (0.510,  0.680,  1.0),
        (0.820,  0.330,  1.0),
        (1.000,  0.145,  1.0),
        (1.000, -0.145, -1.0),
        (0.570, -0.520, -1.0),
        (0.230, -0.980, -1.0),
        (0.055, -0.840, -1.0),
    ],
    "wing_samples": [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4],
    "wing_notches": [
        0.0, 1.0, 1.4, 1.2, 1.6, 1.4, 1.7, 1.3, 1.8,
        2.0, 2.6, 5.0, 7.5, 9.0, 10.5, 8.5, 0.0
    ],
    "wing_camber": 4.6,
    "wing_trailing_thickness": 1.9,

    "markings": {
        "eye_patch": (6.9, 6.0),
        "fore_green": (-178.0, 43.0, 6.8, 5.0),
        "nape_green": (-138.0, 54.5, 10.5, 8.0),
        "collar": (-123.0, -92.0),
        "spot_flight": (-65.0, -13.0, 7.3),
        "spot_sitting": (-103.0, 3.0, 7.3),
        "head_pitch": 8.0,
        "body_pitch": 13.8,
        "feather_width_angle": 0.265,
        "scapular_start": -78.0,
        "scapular_end": 111.0,
        "rump": 104.0,
        "wing_speculum": 0.535,
        "wing_white_edge": 0.910,
        "wing_hand": 9.6,
    },
    "colors": {
        "white":       (229, 228, 222),
        "white_base":  (218, 218, 211),
        "ivory":       (206, 206, 197),
        "white_shade": (181, 187, 185),
        "green":       (128, 153,  97),
        "green_light": (166, 184, 133),
        "green_dark":  ( 91, 119,  76),
        "black":       ( 30,  28,  27),
        "throat":      ( 28,  30,  31),
        "collar":      ( 28,  35,  43),
        "navy":        ( 31,  43,  57),
        "speculum":    ( 33,  51,  70),
        "blue_edge":   ( 55,  70,  81),
        "rump":        ( 35,  34,  34),
        "tail":        ( 38,  35,  33),
        "tail_edge":   ( 67,  59,  51),
        "primary":     ( 49,  45,  42),
        "primary_tip": ( 38,  35,  34),
        "primary_edge":( 83,  74,  64),
        "underwing":   (133, 134, 130),
        "under_tip":   ( 98,  98,  95),
        "buff":        (224, 183, 127),
        "flank":       (226, 192, 145),
        "orange":      (200, 130,  72),
        "cinnamon":    (180, 103,  58),
        "chestnut":    (145,  76,  45),
        "bill":        ( 95, 118, 137),
        "bill_top":    (117, 139, 153),
        "bill_side":   ( 78,  99, 117),
        "bill_nail":   ( 73,  88, 101),
        "bill_line":   ( 46,  56,  64),
        "nostril":     ( 41,  50,  58),
        "iris":        ( 55,  36,  25),
        "iris_inner":  ( 39,  27,  22),
        "pupil":       ( 20,  18,  17),
        "eye_rim":     ( 32,  27,  24),
        "feet":        ( 55,  49,  43),
        "foot_edge":   ( 72,  62,  53),
    },
}

S = SPECIES
P = S["markings"]
U = S["unit"]
TAU = math.pi * 2.0
random.seed(S["seed"])


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def gaussian(x, centre, spread):
    return math.exp(-((x - centre) / spread) ** 2)


def rgb(name):
    def linear(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(linear(c) for c in S["colors"][name]) + (1.0,)


MATERIALS = {}


class Geometry:
    """Closed mesh components with two anatomical vector attributes."""

    def __init__(self):
        self.vertices = []
        self.form = []
        self.flow = []
        self.faces = []
        self.face_materials = []
        self.details = []

    def vertex(self, xyz, form, flow):
        i = len(self.vertices)
        self.vertices.append(tuple(float(c) for c in xyz))
        self.form.append(tuple(float(c) for c in form))
        self.flow.append(tuple(float(c) for c in flow))
        return i

    def face(self, indices, material, detail=0.2):
        self.faces.append(tuple(indices))
        self.face_materials.append(material)
        self.details.append(float(detail))

    def bridge(self, a, b, material, detail=0.2):
        n = len(a)
        assert len(b) == n
        for i in range(n):
            j = (i + 1) % n
            d = detail(i, j) if callable(detail) else detail
            self.face((a[i], a[j], b[j], b[i]), material, d)

    def fan(self, ring, pole, material, detail=0.2):
        for i in range(len(ring)):
            self.face((pole, ring[i], ring[(i + 1) % len(ring)]),
                      material, detail)

    def finish(self, name, origin_mm=(0.0, 0.0, 0.0),
               location=(0.0, 0.0, 0.0)):
        mesh = bpy.data.meshes.new(name + "_Mesh")
        verts = [
            tuple((v[k] - origin_mm[k]) * U for k in range(3))
            for v in self.vertices
        ]
        mesh.from_pydata(verts, [], self.faces)
        mesh.update()

        keys = list(dict.fromkeys(self.face_materials))
        for key in keys:
            mesh.materials.append(MATERIALS[key])

        slots = {key: i for i, key in enumerate(keys)}
        for poly, key in zip(mesh.polygons, self.face_materials):
            poly.material_index = slots[key]
            poly.use_smooth = True

        for name_attr, values in (
            ("bird_form", self.form),
            ("bird_flow", self.flow),
        ):
            attr = mesh.attributes.new(name_attr, 'FLOAT_VECTOR', 'POINT')
            attr.data.foreach_set("vector", [c for v in values for c in v])

        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        detail.data.foreach_set("value", self.details)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        assert all(e.is_manifold for e in bm.edges), name + " is not closed"
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = location
        return obj


def profile_rows(seated):
    replacements = {r[0]: r[1:] for r in S["sitting_profile"]}
    dy, dz = S["head_lift"]
    rows = []
    distance = 0.0
    previous = None

    for q, w, top, bottom in S["body_profile"]:
        if seated and q in replacements:
            ty, tz, by, bz, w = replacements[q]
        elif seated:
            ty, tz, by, bz = q + dy, top + dz, q + dy, bottom + dz
        else:
            ty, tz, by, bz = q, top, q, bottom

        if previous is not None:
            pty, ptz, pby, pbz = previous
            dorsal = math.hypot(ty - pty, tz - ptz)
            ventral = math.hypot(by - pby, bz - pbz)
            pitch = lerp(P["head_pitch"], P["body_pitch"],
                         smooth(-135.0, -65.0, q))
            distance += 0.5 * (dorsal + ventral) / pitch

        rows.append((q, w, ty, tz, by, bz, distance))
        previous = ty, tz, by, bz

    return rows


def body_surface(row, angle, seated):
    q, width, ty, tz, by, bz, travel = row
    sn, cs = math.sin(angle), math.cos(angle)
    a = abs(math.atan2(sn, cs))

    head = 1.0 - smooth(-144.0, -116.0, q)
    square = 0.245 * head
    sx = sn * (1.0 + square * cs * cs)
    cz = cs * (1.0 + square * sn * sn)
    f = 0.5 * (1.0 - cz)

    x = width * sx
    y = lerp(ty, by, f)
    z = lerp(tz, bz, f)

    # Broad, continuous volumes beneath the shoulder joints.
    shoulder = gaussian(q, -43.0, 37.0) * gaussian(a, 1.15, 0.49)
    if not seated:
        x += sn * 3.2 * shoulder
        z += 2.1 * shoulder
    else:
        # The folded wing is sculpted into the flank itself.
        length = smooth(-79.0, -24.0, q) * (1.0 - smooth(88.0, 148.0, q))
        centre = 1.08 + 0.22 * gaussian(q, 8.0, 65.0)
        fullness = gaussian(a, centre, 0.52)
        overlap = gaussian(a, centre + 0.32, 0.16)
        x += sn * length * (3.0 * fullness + 0.65 * overlap)
        z += length * (1.6 * fullness - 0.75 * overlap)
        x += sn * 1.5 * shoulder

    # A restrained nape tuft, continuous with the crown.
    tuft = gaussian(q, -139.0, 7.0) * gaussian(a, 0.37, 0.58)
    z += 1.05 * tuft
    y += 0.8 * tuft

    return (x, y, z), (y, q, z), (travel, sn, cs)


def add_trunk(g, seated):
    n = S["sitting_segments"] if seated else S["flight_segments"]
    rows = profile_rows(seated)
    mat = "seated" if seated else "flight"
    dy, dz = S["head_lift"] if seated else (0.0, 0.0)
    rings = []

    for row in rows:
        ring = []
        for i in range(n):
            angle = TAU * i / n
            xyz, form, flow = body_surface(row, angle, seated)
            ring.append(g.vertex(xyz, form, flow))
        rings.append(ring)

    py, pz = S["front_pole"]
    pole = g.vertex((0.0, py + dy, pz + dz),
                    (py + dy, py, pz + dz),
                    (-0.25, 0.0, 0.0))
    g.fan(rings[0], pole, mat, 0.45)

    for k in range(len(rings) - 1):
        q = 0.5 * (rows[k][0] + rows[k + 1][0])

        def face_detail(i, j):
            a = TAU * (i + 0.5) / n
            a = abs(math.atan2(math.sin(a), math.cos(a)))
            if -191.0 <= q <= -144.0 and 0.56 < a < 2.35:
                return 0.45
            return 0.2

        g.bridge(rings[k], rings[k + 1], mat, face_detail)

    # Preserve just the head triangles for the flush eye placement.
    head_triangles = []
    for k in range(2, 11):
        a, b = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            for ids in ((a[i], a[j], b[j]), (a[i], b[j], b[i])):
                head_triangles.append([g.vertices[v] for v in ids])

    # Map the circular rump to matching upper and lower tail outlines.
    # The terminal ring is closed directly across its thickness.
    prev = rings[-1]
    half = n // 2
    start = -(half // 2)
    cols = list(range(half))
    top_ids = [(start + i) % n for i in cols]
    bottom_ids = [(start - 1 - i) % n for i in cols]
    tail_travel = rows[-1][-1]

    for k, (q, w, zf, zs, depth) in enumerate(S["tail"]):
        ring = [None] * n
        zc = zs if seated else zf
        for j in cols:
            s = -1.0 + 2.0 * j / (half - 1)
            # Feather valleys cut the actual terminal silhouette.
            if k == 2:
                notch = S["tail_notch"] * (j % 2)
                y = q - S["tail_sweep"] * abs(s) ** 1.7 - notch
                if abs(s) < 0.001:
                    y = q
            else:
                y = q - (2.0 + 3.0 * k) * s * s
            x = w * s
            centre = zc + 1.9 * (1.0 - s * s)
            for upper, idx in ((True, top_ids[j]), (False, bottom_ids[j])):
                sign = 1.0 if upper else -1.0
                z = centre + sign * depth * (1.0 - 0.23 * s * s)
                sn = 0.98 * s
                cs = sign * math.sqrt(max(0.0, 1.0 - sn * sn))
                travel = tail_travel + (q - 141.0) / P["body_pitch"]
                ring[idx] = g.vertex(
                    (x, y, z), (y, q, z), (travel, sn, cs)
                )
        g.bridge(prev, ring, mat)
        prev = ring

    for j in range(half - 1):
        g.face((prev[top_ids[j]], prev[top_ids[j + 1]],
                prev[bottom_ids[j + 1]], prev[bottom_ids[j]]), mat)

    return head_triangles


def head_surface_x(triangles, side, y, z):
    # Intersect a ray parallel to X with the polygonal cheek.
    hits = []
    for tri in triangles:
        a, b, c = tri
        if max(side * v[0] for v in tri) <= 0.0:
            continue
        dy1, dz1 = b[1] - a[1], b[2] - a[2]
        dy2, dz2 = c[1] - a[1], c[2] - a[2]
        det = dy1 * dz2 - dz1 * dy2
        if abs(det) < 1.0e-9:
            continue
        u = ((y - a[1]) * dz2 - (z - a[2]) * dy2) / det
        v = (dy1 * (z - a[2]) - dz1 * (y - a[1])) / det
        if u >= -1.0e-6 and v >= -1.0e-6 and u + v <= 1.000001:
            x = a[0] + u * (b[0] - a[0]) + v * (c[0] - a[0])
            hits.append(side * x)
    if not hits:
        raise ValueError("Eye lies outside the cheek profile")
    return max(hits)


def add_eyes(g, triangles, seated):
    ey, ez, radius = S["eye"]
    dy, dz = S["head_lift"] if seated else (0.0, 0.0)
    ey += dy
    ez += dz
    n = S["eye_segments"]

    for side in (-1.0, 1.0):
        rings = []
        for scale, height in S["eye_rings"]:
            ring = []
            for i in range(n):
                a = TAU * i / n
                u = math.cos(a) * scale
                v = math.sin(a) * scale
                y = ey + radius * u
                z = ez + radius * v
                x = head_surface_x(triangles, side, y, z)
                ring.append(g.vertex(
                    (side * (x + height), y, z),
                    (u, v, height), (u, v, side)
                ))
            rings.append(ring)

        x0 = head_surface_x(triangles, side, ey, ez)
        front = g.vertex(
            (side * (x0 + S["eye_dome"]), ey, ez),
            (0.0, 0.0, S["eye_dome"]), (0.0, 0.0, side)
        )
        back = g.vertex(
            (side * (x0 - S["eye_back"]), ey, ez),
            (0.0, 0.0, -S["eye_back"]), (0.0, 0.0, side)
        )
        g.fan(rings[0], back, "eye", 1.0)
        g.bridge(rings[0], rings[1], "eye", 1.0)
        g.fan(rings[1], front, "eye", 1.0)


def add_bill(g, seated):
    dy, dz = S["head_lift"] if seated else (0.0, 0.0)
    n = S["bill_segments"]
    rings = []

    for q, w, top, bottom, seam in S["bill"]:
        ring = []
        for i in range(n):
            a = TAU * i / n
            sn, cs = math.sin(a), math.cos(a)
            x = w * sn * (1.0 + 0.20 * cs * cs)
            if cs >= 0.0:
                z = seam + (top - seam) * cs ** 0.79
            else:
                z = seam + (seam - bottom) * cs
            droop = 1.25 * sn * sn * (0.6 + 0.4 * smooth(-225, -200, q))
            z -= droop
            # Sweep the feather junction back slightly at the lower mandible.
            y = q + 2.6 * smooth(-198.0, -184.0, q) * (1.0 - cs)
            ring.append(g.vertex(
                (x, y + dy, z + dz),
                (x, q, z - seam + droop),
                (sn, cs, (q + 225.0) / 41.0)
            ))
        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        g.bridge(a, b, "bill", 0.45)

    q, z = S["bill_tip"]
    tip = g.vertex((0.0, q + dy, z + dz),
                   (0.0, q, 0.3), (0.0, 0.0, 0.0))
    g.fan(rings[0], tip, "bill", 0.45)

    q, z = S["bill_back"]
    back = g.vertex((0.0, q + dy, z + dz),
                    (0.0, q, 1.0), (0.0, 0.0, 1.0))
    g.fan(rings[-1], back, "bill", 0.45)


def add_feet(g):
    n = S["foot_segments"]
    for side in (-1.0, 1.0):
        rings = []
        for k, (y, x, z, w, h) in enumerate(S["feet"]):
            ring = []
            for i in range(n):
                a = TAU * i / n
                sn, cs = math.sin(a), math.cos(a)
                ring.append(g.vertex(
                    (side * (x + w * sn), y, z + h * cs),
                    (sn, k / 3.0, cs), (sn, cs, k)
                ))
            rings.append(ring)

        for a, b in zip(rings, rings[1:]):
            g.bridge(a, b, "feet")

        for ring, xyz, t in (
            (rings[0], (side * 18.0, 101.0, -18.0), 0.0),
            (rings[-1], (side * 14.0, 166.0, -8.0), 1.0),
        ):
            p = g.vertex(xyz, (0.0, t, 0.0), (0.0, 0.0, t))
            g.fan(ring, p, "feet")


def body():
    g = Geometry()
    triangles = add_trunk(g, False)
    add_bill(g, False)
    add_eyes(g, triangles, False)
    add_feet(g)
    return g.finish(S["name"])


def wing(side):
    assert side in (-1, 1)
    g = Geometry()
    outline = S["wing_outline"]
    sections = []

    for lx, ly, tx, ty, thickness, s in S["wing_root"]:
        sections.append((lx, ly, tx, ty, thickness, s, 0.0))

    sections.append((*outline[0], 0.0, 0.0))
    for i, count in enumerate(S["wing_samples"]):
        for j in range(1, count + 1):
            f = j / count
            values = [
                lerp(outline[i][k], outline[i + 1][k], f)
                for k in range(5)
            ]
            s = i + f
            depth = lerp(S["wing_notches"][i],
                         S["wing_notches"][i + 1], f)
            scallop = depth * abs(math.cos(math.pi * f)) ** 2.2
            sections.append((*values, s, scallop))

    rings = []
    for lx, ly, tx, ty, thickness, s, notch in sections:
        chord = math.hypot(tx - lx, ty - ly)
        shortening = notch / max(chord, 1.0)
        hand = smooth(9.0, 16.0, s)
        camber = S["wing_camber"] * (1.0 - 0.74 * hand)
        camber *= smooth(-1.6, 0.0, s)
        ring = []

        for t, hf, face_side in S["wing_section"]:
            # Only the distal part of each feather is cut back.
            u = t - shortening * smooth(0.52, 1.0, t)
            x = lerp(lx, tx, u)
            y = lerp(ly, ty, u)
            arch = camber * 4.0 * u * (1.0 - u)
            base = S["shoulder"][2] - 1.6
            base += 1.55 * math.sin(0.34 * s) - 1.0 * hand
            base -= 0.9 * (u - 0.45)
            offset = hf * thickness * 0.5

            if t == 1.0:
                edge = S["wing_trailing_thickness"] * 0.5
                edge *= lerp(1.0, 0.62, hand)
                offset = face_side * edge

            # A small continuous overlap relief along the flight feathers.
            relief = 0.42 * math.sin(math.pi * s) ** 2
            relief *= smooth(0.5, 0.98, u)
            z = base + arch + offset + relief

            ring.append(g.vertex(
                (side * x, y, z),
                (s, u, face_side),
                (x, y, t)
            ))
        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        g.bridge(a, b, "wing")

    px, py, pz = S["wing_root_pole"]
    pole = g.vertex((side * px, py, pz),
                    (-1.75, 0.5, 0.0), (px, py, 0.5))
    g.fan(rings[0], pole, "wing")

    # Close the narrow outside edge along the outermost primary.
    r = rings[-1]
    g.face((r[0], r[1], r[9]), "wing")
    g.face((r[1], r[2], r[8], r[9]), "wing")
    g.face((r[2], r[3], r[7], r[8]), "wing")
    g.face((r[3], r[4], r[6], r[7]), "wing")
    g.face((r[4], r[5], r[6]), "wing")

    sx, sy, sz = S["shoulder"]
    origin = (side * sx, sy, sz)
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    return g.finish(name, origin, tuple(c * U for c in origin))


def sitting():
    g = Geometry()
    triangles = add_trunk(g, True)
    add_bill(g, True)
    add_eyes(g, triangles, True)
    obj = g.finish("Move_Sitting", location=(0.0, 0.0, -S["bake_separation"]))
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Procedural plumage material construction.
# All pattern coordinates come from the mesh's anatomical attributes.
# Each material terminates in exactly one Principled BSDF.
# ---------------------------------------------------------------------------

class Scalar:
    def __init__(self, graph, socket):
        self.g = graph
        self.s = socket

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


class Graph:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(S["name"] + "_" + name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.count = 0
        self.attr_cache = {}

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        n.location = ((self.count // 15) * 215, -(self.count % 15) * 185)
        self.count += 1
        if label:
            n.label = label
        return n

    def put(self, socket, value):
        if isinstance(value, Scalar):
            self.links.new(value.s, socket)
        elif isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if c is not None:
            self.put(n.inputs[2], c)
        return Scalar(self, n.outputs[0])

    def attr(self, name):
        if name not in self.attr_cache:
            n = self.node("ShaderNodeAttribute", name)
            n.attribute_type = 'GEOMETRY'
            n.attribute_name = name
            sep = self.node("ShaderNodeSeparateXYZ")
            self.links.new(n.outputs["Vector"], sep.inputs[0])
            self.attr_cache[name] = tuple(
                Scalar(self, sep.outputs[k]) for k in range(3)
            )
        return self.attr_cache[name]

    def vector(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def noise(self, x, y, z=0.0, detail=1.5, roughness=0.48):
        n = self.node("ShaderNodeTexNoise", "Feather variation")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.vector(x, y, z))
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        if "Distortion" in n.inputs:
            n.inputs["Distortion"].default_value = 0.0
        return Scalar(self, n.outputs["Fac"])

    def hash(self, x, y, z=0.0):
        n = self.node("ShaderNodeTexWhiteNoise", "One tone per feather")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.vector(x, y, z))
        return Scalar(self, n.outputs["Value"])

    def floor(self, x):
        return self.math("FLOOR", x)

    def fract(self, x):
        return self.math("FRACT", x)

    def sin(self, x):
        return self.math("SINE", x)

    def sqrt(self, x):
        return self.math("SQRT", x)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def saturate(self, x):
        return self.minimum(1.0, self.maximum(0.0, x))

    def ramp(self, x, lo, hi):
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
            if lo > hi:
                return 1.0 - self.ramp(x, hi, lo)
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs["Value"], x)
        self.put(n.inputs["From Min"], lo)
        self.put(n.inputs["From Max"], hi)
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return Scalar(self, n.outputs["Result"])

    def band(self, x, a, b, soft):
        return self.ramp(x, a - soft, a + soft) * self.ramp(x, b + soft, b - soft)

    def ellipse(self, x, y, cx, cy, rx, ry, softness=0.20):
        u = (x - cx) / rx
        v = (y - cy) / ry
        return self.ramp(u * u + v * v, 1.0 + softness, 1.0 - softness)

    def mix(self, a, b, f):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        self.put(n.inputs[0], f)
        self.put(n.inputs[1], rgb(a) if isinstance(a, str) else a)
        self.put(n.inputs[2], rgb(b) if isinstance(b, str) else b)
        return n.outputs[0]

    def multiply(self, color, factor):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[1], rgb(color) if isinstance(color, str) else color)
        self.put(n.inputs[2], factor)
        return n.outputs[0]

    def limit_white(self, color):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'DARKEN'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[1], color)
        n.inputs[2].default_value = rgb("white")
        return n.outputs[0]

    def finish(self, color, roughness, height=None,
               strength=0.24, distance=0.00045):
        color = self.limit_white(color)
        bsdf = self.node("ShaderNodeBsdfPrincipled", "Nonmetallic surface")
        self.put(bsdf.inputs["Base Color"], color)
        bsdf.inputs["Metallic"].default_value = 0.0
        self.put(bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump", "Baked feather relief")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.put(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        output = self.node("ShaderNodeOutputMaterial")
        self.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
        return self.mat


def feather_rows(g, along, across, seed):
    """Irregular, overlapping rounded tips in anatomical coordinates."""
    broad = g.noise(along * 0.39, across * 0.43, seed, 2.0)
    drift = g.noise(along * 0.66, across * 0.55, seed + 9.7, 1.5)
    u = along + (broad - 0.5) * 0.61
    v = across + (drift - 0.5) * 0.55

    row = g.floor(u)
    local = g.fract(u)
    stagger = row * 0.47 + (g.hash(row, 13.0, seed) - 0.5) * 0.37
    cell_v = v + stagger
    col = g.floor(cell_v)
    lateral = abs(g.fract(cell_v) - 0.5) * 2.0
    individual = g.hash(row, col, seed + 2.1)
    length = g.hash(row, col, seed + 5.1)

    # A soft rounded end with slightly different length in each feather.
    end = 0.77 - 0.40 * lateral * lateral + (length - 0.5) * 0.15
    d = local - end
    under = g.ramp(d, -0.055, 0.090)

    next_row = row + 1.0
    next_offset = next_row * 0.47 + (
        g.hash(next_row, 13.0, seed) - 0.5
    ) * 0.37
    next_col = g.floor(v + next_offset)
    next_tone = g.hash(next_row, next_col, seed + 2.1)
    tone = individual * (1.0 - under) + next_tone * under

    shadow = g.ramp(d, -0.025, 0.075) * g.ramp(d, 0.275, 0.065)
    rim = g.ramp(d, -0.20, -0.065) * g.ramp(d, 0.035, -0.045)
    roll = g.ramp(d, -0.44, -0.045) * g.ramp(d, 0.095, -0.020)
    window = g.ramp(local, 0.02, 0.22) * g.ramp(local, 0.98, 0.84)
    warp = (end - 0.56) * window + (broad - 0.5) * 0.25

    # Directional barb grain rather than isotropic surface speckle.
    fibres = g.noise(
        u * 1.12 + lateral * 0.66,
        v * 4.4 + u * 0.68,
        seed + 22.0, 1.2, 0.43
    )
    height = 0.42 + 0.21 * roll - 0.18 * shadow
    height += (fibres - 0.5) * 0.13 + (tone - 0.5) * 0.065

    return {
        "tone": tone,
        "shadow": shadow,
        "rim": rim,
        "height": height,
        "warp": warp,
        "fibres": fibres,
        "broad": broad,
    }


def flight_feathers(g, index, along, seed):
    """Long vanes, soft overlap, and a restrained central shaft."""
    drift = g.noise(index * 0.65, along * 1.8, seed, 1.0)
    coord = index + (drift - 0.5) * 0.090
    cell = g.floor(coord)
    frac = g.fract(coord)
    tone = g.hash(cell, seed, 3.1)
    offset = (tone - 0.5) * 0.11
    centre = abs(frac - 0.48 - offset)
    shaft = g.ramp(centre, 0.105, 0.018)
    shadow = g.ramp(frac, 0.0, 0.055) * g.ramp(frac, 0.21, 0.055)
    edge = g.ramp(frac, 0.79, 0.965) * g.ramp(frac, 1.0, 0.97)
    grain = g.noise(index * 4.0, along * 4.5 + centre * 2.2,
                    seed + 11.0, 1.0, 0.4)
    height = 0.43 + shaft * 0.14 + edge * 0.075 - shadow * 0.22
    height += (grain - 0.5) * 0.10 + (tone - 0.5) * 0.055
    value = 1.0 + (tone - 0.5) * 0.17
    value += shaft * 0.10 + edge * 0.065 - shadow * 0.16
    value += (grain - 0.5) * 0.10
    return value, height, edge, shaft


def scapular_pattern(g, q, a, noise, seated):
    # Long, curved scapulars flowing back and down over the flank.
    t = g.saturate((q - P["scapular_start"]) /
                   (P["scapular_end"] - P["scapular_start"]))
    bend = 0.48 * t - 0.31 * t * t
    if seated:
        bend += 0.23 * g.sin(t * math.pi)

    upper = 0.23 + 0.09 * t
    lower = 0.95 + bend + (0.23 if seated else 0.08)
    envelope = g.ramp(q, -82.0, -54.0) * g.ramp(q, 121.0, 83.0)
    envelope *= g.ramp(a, upper - 0.10, upper + 0.06)
    envelope *= g.ramp(a, lower + 0.10, lower - 0.06)

    track = (a - bend + (noise - 0.5) * 0.048) * 4.05
    track += 0.12 * g.sin(t * 4.3)
    cell = g.floor(track)
    phase = g.fract(track)
    variation = g.hash(cell, 41.0, 9.8)
    width = 0.22 + 0.11 * variation
    taper = g.ramp(t + variation * 0.095, 0.92, 0.56)
    stripe = g.ramp(abs(phase - 0.47), width + 0.075, width - 0.065)
    stripe *= 0.44 + 0.56 * taper
    stripe *= g.ramp(q + variation * 12.0, -65.0, -30.0)
    overlap = g.ramp(phase, 0.87, 0.98) * g.ramp(phase, 1.0, 0.97)
    stripe_color = g.mix("navy", "collar", variation)
    color = g.mix("white_base", stripe_color, stripe)
    color = g.multiply(color, 1.0 - overlap * 0.13)
    return color, envelope, overlap, stripe


def body_material(seated):
    g = Graph("FloatingPlumage" if seated else "FlightPlumage")
    y, q, z = g.attr("bird_form")
    travel, sn, cs = g.attr("bird_flow")
    angle = g.math("ARCTAN2", sn, cs)
    a = abs(angle)
    across = angle / P["feather_width_angle"]

    rows = feather_rows(g, travel, across, 12.8)
    noise = rows["broad"]
    head = g.ramp(q, -115.0, -139.0)
    feather_warp = rows["warp"] * 3.6 + (noise - 0.5) * 1.7
    qf = q - feather_warp
    af = a + (noise - 0.5) * 0.045 + rows["warp"] * 0.027

    # Warm breast, pale flanks, chestnut underbelly.
    belly = g.ramp(af, 1.52, 2.92)
    breast = g.ramp(qf, -98.0, -25.0)
    breast_color = g.mix("buff", "orange", g.ramp(af, 1.38, 2.37))
    abdomen = g.mix("flank", "cinnamon", belly)
    deep = g.band(qf, -31.0, 73.0, 34.0) * g.ramp(af, 2.14, 3.04)
    abdomen = g.mix(abdomen, "chestnut", deep)
    color = g.mix(breast_color, abdomen, breast)

    # Glossy mantle continues directly from the neck band.
    back_width = 0.36 + 0.15 * g.ramp(qf, -75.0, 56.0)
    back = g.ramp(af, back_width + 0.11, back_width - 0.09)
    color = g.mix(color, "collar", back)

    # Dark rump and vent wrap around the tail insertion.
    rump_boundary = P["rump"] - 18.0 * g.ramp(af, 1.5, 2.95)
    rump_boundary -= 15.0 * g.ramp(af, 0.9, 0.15)
    rump = g.ramp(qf - rump_boundary, -10.0, 10.0)
    color = g.mix(color, "rump", rump)

    folded_mask = 0.0
    folded_height = 0.0
    if seated:
        # The feather tracts follow the continuous surface of the folded wing.
        t = g.saturate((q + 65.0) / 213.0)
        top_edge = 0.37 + 0.22 * t
        lower_edge = 1.16 + 0.57 * g.sin(t * math.pi) - 0.30 * t
        lower_edge += (noise - 0.5) * 0.055
        folded_mask = g.ramp(qf, -74.0, -35.0) * g.ramp(qf, 154.0, 129.0)
        folded_mask *= g.ramp(af, top_edge - 0.11, top_edge + 0.07)
        folded_mask *= g.ramp(af, lower_edge + 0.07, lower_edge - 0.07)

        fraction = (a - top_edge) / g.maximum(0.25, lower_edge - top_edge)
        fan = (fraction - 0.20 * t) * 7.2 + t * 1.4
        value, folded_height, edge, shaft = flight_feathers(g, fan, t, 67.2)
        primary = g.mix("primary", "primary_tip", g.ramp(t, 0.71, 0.97))
        primary = g.mix(primary, "primary_edge", edge * 0.30)
        folded = g.mix("navy", "speculum", g.ramp(fraction, 0.3, 0.8))
        folded = g.mix(folded, primary, g.ramp(t + 0.13 * fraction, 0.59, 0.75))
        border = g.band(fraction + 0.12 * t, 0.80, 0.935, 0.055)
        border *= g.ramp(t, 0.80, 0.60)
        folded = g.mix(folded, "white_base", border)
        folded = g.multiply(folded, value)
        coverts = g.ramp(t + fraction * 0.16 - rows["warp"] * 0.035,
                         0.53, 0.31)
        folded = g.mix(folded, "white_base", coverts)
        color = g.mix(color, folded, folded_mask)

    scap, scap_mask, scap_overlap, scap_dark = scapular_pattern(
        g, qf, af, noise, seated
    )
    color = g.mix(color, scap, scap_mask)

    # A single round black breast spot on each side.
    sy, sz, sr = P["spot_sitting"] if seated else P["spot_flight"]
    spot = g.ellipse(y + (noise - 0.5) * 0.8,
                     z + rows["warp"] * 0.8,
                     sy, sz, sr, sr, 0.22)
    spot *= g.ramp(af, 0.74, 1.18) * g.ramp(af, 3.05, 2.66)
    color = g.mix(color, "black", spot)

    # White face and crown, a black chin widening into the neck collar.
    ey, ez, er = S["eye"]
    zh = z - (S["head_lift"][1] if seated else 0.0)
    face_q = q + (noise - 0.5) * 0.65
    face_z = zh + rows["warp"] * 0.65

    face_color = g.mix("white_base", "white",
                       0.28 + 0.48 * g.ramp(af, 2.1, 0.3))
    green_noise = g.noise(q * 0.22, zh * 0.20, sn * 3.0, 1.6)
    green = g.mix("green", "green_light", green_noise)

    gx, gz, grx, grz = P["fore_green"]
    front_green = g.ellipse(face_q + 0.45 * (face_z - gz), face_z,
                            gx, gz, grx, grz, 0.65)
    front_green *= g.ramp(af, 0.52, 0.98)
    face_color = g.mix(face_color, green, front_green * 0.90)

    gx, gz, grx, grz = P["nape_green"]
    nape = g.ellipse(face_q - 0.25 * (face_z - gz), face_z,
                     gx, gz, grx, grz, 0.65)
    nape *= g.ramp(af, 1.59, 0.92)
    nape_color = g.mix("green_dark", "green_light",
                       0.25 + green_noise * 0.65)
    face_color = g.mix(face_color, nape_color, nape)

    ex, ezr = P["eye_patch"]
    patch = g.ellipse(face_q, face_z, ey, ez, ex, ezr, 0.38)
    patch *= g.ramp(af, 0.76, 1.13)
    face_color = g.mix(face_color, "black", patch)

    chin_limit = 2.63 - 0.50 * g.ramp(qf, -185.0, -134.0)
    chin_limit -= 0.43 * g.ramp(qf, -144.0, -120.0)
    chin = g.ramp(af, chin_limit - 0.09, chin_limit + 0.09)
    face_color = g.mix(face_color, "throat", chin)

    c0, c1 = P["collar"]
    collar_front = c0 - 6.0 * g.ramp(af, 1.28, 2.63)
    collar_back = c1 + 6.0 * g.ramp(af, 1.8, 2.9)
    collar = g.ramp(qf - collar_front, -2.9, 2.9)
    collar *= g.ramp(qf - collar_back, 3.8, -3.8)
    face_mask = g.ramp(qf - collar_front, 2.9, -2.9)
    color = g.mix(color, face_color, face_mask)
    collar_color = g.mix("collar", "navy", g.ramp(af, 2.7, 0.3))
    color = g.mix(color, collar_color, collar)

    # Rectrices use long vane coordinates in place of body shingles.
    tail = g.ramp(q, 126.0, 157.0)
    tail_index = sn * 5.3 + 5.5
    tail_along = (q - 132.0) / 93.0
    tv, th, te, ts = flight_feathers(g, tail_index, tail_along, 83.0)
    tail_color = g.mix("tail", "tail_edge", te * 0.32 + ts * 0.085)
    tail_color = g.multiply(tail_color, tv)

    dark = g.maximum(back, rump)
    dark = g.maximum(dark, collar)
    dark = g.maximum(dark, chin * face_mask)
    dark = g.maximum(dark, scap_dark * scap_mask)
    if seated:
        dark = g.maximum(dark, folded_mask * 0.65)

    # Lower contrast on the fine white facial feathering.
    contrast = (0.105 + 0.095 * dark) * (1.0 - 0.66 * head)
    variation = 1.0 + (rows["tone"] - 0.5) * contrast
    variation += (rows["fibres"] - 0.5) * (0.066 - 0.018 * head)
    variation -= rows["shadow"] * (0.095 + dark * 0.055) * (1.0 - head * 0.67)
    variation += rows["rim"] * (0.046 + dark * 0.075) * (1.0 - head * 0.60)
    variation += (noise - 0.5) * 0.03
    color = g.multiply(color, variation)

    softer_edge = rows["rim"] * dark * 0.075
    color = g.mix(color, "tail_edge", softer_edge)
    color = g.mix(color, tail_color, tail)

    height = rows["height"] - scap_overlap * scap_mask * 0.07
    if seated:
        height = height * (1.0 - folded_mask) + folded_height * folded_mask
    height = height * (1.0 - tail) + th * tail
    height = 0.5 + (height - 0.5) * (1.0 - 0.48 * head)

    rough = 0.814 + (rows["tone"] - 0.5) * 0.062
    rough += (rows["fibres"] - 0.5) * 0.035
    rough -= collar * 0.095 + scap_mask * 0.045
    rough -= tail * 0.044
    rough = g.maximum(0.70, g.minimum(0.89, rough))
    return g.finish(color, rough, height, 0.27, 0.00055)


def wing_material():
    g = Graph("SpreadWingPlumage")
    s, t, orientation = g.attr("bird_form")
    x, y, original_t = g.attr("bird_flow")
    upper = g.ramp(orientation, -0.32, 0.32)

    # Three irregular covert rows run across the swept inner forewing.
    drift = g.noise(s * 0.41, t * 3.4, 53.1, 1.5)
    along = t * 5.35 + 0.10 * g.sin(s * 0.83)
    across = s * 1.27 - 0.31 * t
    cover = feather_rows(g, along, across, 27.6)
    warp_t = cover["warp"] * 0.035 + (drift - 0.5) * 0.016
    tc = t - warp_t

    value, vane_height, edge, shaft = flight_feathers(g, s, t, 19.4)
    hand = g.ramp(s + 0.78 * t + (drift - 0.5) * 0.18,
                  P["wing_hand"] - 0.35, P["wing_hand"] + 0.85)

    # Upper secondaries and their white trailing border.
    secondary = g.mix("navy", "speculum", g.ramp(t, 0.48, 0.84))
    secondary = g.mix(secondary, "blue_edge", edge * 0.32 + shaft * 0.14)
    white_edge = g.ramp(tc, P["wing_white_edge"] - 0.018,
                        P["wing_white_edge"] + 0.018)
    secondary = g.mix(secondary, "white_base", white_edge)

    primary = g.mix("primary", "primary_tip", g.ramp(t, 0.62, 1.0))
    primary = g.mix(primary, "primary_edge", edge * 0.33 + shaft * 0.12)
    upper_vanes = g.mix(secondary, primary, hand)
    upper_vanes = g.multiply(upper_vanes, value)

    lower_vanes = g.mix("underwing", "under_tip",
                        g.ramp(t + hand * 0.16, 0.58, 1.09))
    lower_vanes = g.multiply(lower_vanes, 0.4 + value * 0.60)
    vanes = g.mix(lower_vanes, upper_vanes, upper)

    forewing = g.mix("white_base", "white",
                     0.22 + 0.48 * cover["broad"])
    under_cover = g.mix("ivory", "white_base", 0.65 + cover["broad"] * 0.28)
    cover_color = g.mix(under_cover, forewing, upper)
    cover_color = g.mix(cover_color, "primary", hand * upper)
    cover_color = g.mix(cover_color, "white_shade",
                        hand * (1.0 - upper) * 0.77)

    cover_value = 1.0 + (cover["tone"] - 0.5) * 0.105
    cover_value += (cover["fibres"] - 0.5) * 0.060
    cover_value -= cover["shadow"] * 0.090
    cover_value += cover["rim"] * 0.041
    cover_color = g.multiply(cover_color, cover_value)

    boundary = P["wing_speculum"] + 0.09 * (1.0 - upper)
    boundary -= 0.18 * g.ramp(s, 9.5, 15.8)
    boundary += 0.023 * g.sin(s * 0.68)
    cover_mask = g.ramp(tc - boundary, 0.025, -0.025)
    cover_mask = g.maximum(cover_mask, g.ramp(s, 0.4, -0.7))
    color = g.mix(vanes, cover_color, cover_mask)

    height = vane_height * (1.0 - cover_mask) + cover["height"] * cover_mask
    rough = 0.758 + cover_mask * 0.064
    rough += (cover["tone"] - 0.5) * 0.045
    rough -= upper * (1.0 - hand) * (1.0 - cover_mask) * 0.042
    return g.finish(color, rough, height, 0.28, 0.00052)


def bill_material():
    g = Graph("SlateBill")
    x, q, seam = g.attr("bird_form")
    sn, cs, length = g.attr("bird_flow")
    top = g.ramp(cs, -0.15, 0.95)
    tone = g.noise(q * 0.13, x * 0.16, seam * 0.15, 1.3)
    color = g.mix("bill_side", "bill", top)
    color = g.mix(color, "bill_top", top * 0.47)
    nail = g.ramp(q, -217.5, -223.0)
    nail *= g.ramp(abs(x), 9.0, 5.0)
    color = g.mix(color, "bill_nail", nail * 0.77)

    # The commissure and nostrils exist only in the baked colour.
    line = g.ramp(abs(seam), 1.30, 0.30)
    line *= g.ramp(abs(sn), 0.48, 0.93)
    color = g.mix(color, "bill_line", line * 0.90)

    ny, nx, ry, rx = S["nostril"]
    nostril = g.ellipse(q, abs(x) + (q - ny) * 0.13,
                        ny, nx, ry, rx, 0.48)
    nostril *= g.ramp(cs, 0.13, 0.46)
    color = g.mix(color, "nostril", nostril)
    color = g.multiply(color, 1.0 + (tone - 0.5) * 0.085)
    rough = 0.43 + (tone - 0.5) * 0.055 - nail * 0.045
    return g.finish(color, rough, tone, 0.085, 0.00012)


def eye_material():
    g = Graph("BrownEye")
    u, v, height = g.attr("bird_form")
    radius = g.sqrt(u * u + v * v)
    iris = g.mix("iris_inner", "iris", g.ramp(radius, 0.35, 0.76))
    color = g.mix("pupil", iris, g.ramp(radius, 0.39, 0.53))
    color = g.mix(color, "eye_rim", g.ramp(radius, 0.80, 0.975))
    rough = 0.185 + g.ramp(radius, 0.80, 1.0) * 0.115
    return g.finish(color, rough)


def feet_material():
    g = Graph("TuckedFeet")
    x, t, z = g.attr("bird_form")
    tone = g.noise(x * 1.8, t * 5.6, z * 1.5, 1.5)
    color = g.mix("feet", "foot_edge", tone * 0.65)
    return g.finish(color, 0.67, tone, 0.10, 0.00018)


def make_materials():
    MATERIALS["flight"] = body_material(False)
    MATERIALS["seated"] = body_material(True)
    MATERIALS["wing"] = wing_material()
    MATERIALS["bill"] = bill_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["feet"] = feet_material()


def build():
    make_materials()
    bird = body()
    left = wing(1)
    right = wing(-1)
    afloat = sitting()

    # Identity transform on the flight body preserves the joint coordinates.
    left.parent = bird
    right.parent = bird

    objects = (bird, left, right, afloat)
    total = 0
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        total += len(mesh.loop_triangles)
        assert mesh.attributes["detail"].domain == 'FACE'
        assert mesh.attributes["detail"].data_type == 'FLOAT'
        assert len(mesh.uv_layers) == 0
        assert all(len(p.vertices) >= 3 for p in mesh.polygons)

    assert total <= 6000, "Triangle budget exceeded: %d" % total
    return objects


build()
