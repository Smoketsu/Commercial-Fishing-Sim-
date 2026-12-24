import bpy
import bmesh
import math
import mathutils
import random

# All anatomical dimensions in this dictionary are in millimetres.
# Colours are sRGB, 0..255. Mesh coordinates are converted to metres.
SPECIES = {
    "name": "Harlequin",
    "seed": 18437,
    "scale": 0.001,
    "shoulder": (43.0, -40.0, 22.0),
    "sitting_origin": (0.0, 0.0, -460.0),
    "sitting_head_offset": (32.0, 113.0),
    "head_pole": (-188.0, 29.0),
    "flight_tail_pole": (154.0, 12.0),
    "sitting_tail_pole": (153.0, 59.0),

    # Longitudinal station, flight half-width, dorsal and ventral Z,
    # sitting dorsal Y/Z, sitting ventral Y/Z, sitting half-width.
    # The two rails let the sitting neck turn down into the breast.
    "body_sections": [
        (-187,  5.0, 35.0, 23.0, -155,148.0,-155,136.0, 5.0),
        (-184, 10.5, 44.5, 17.5, -152,157.5,-152,130.5,10.5),
        (-180, 15.5, 52.5, 12.5, -148,165.5,-148,125.5,15.5),
        (-176, 19.2, 57.7,  9.5, -144,170.7,-144,122.5,19.2),
        (-171, 22.3, 60.9,  7.5, -139,173.9,-139,120.5,22.3),
        (-166, 23.5, 62.0,  6.6, -134,175.0,-134,119.6,23.5),
        (-160, 23.7, 61.8,  6.0, -128,174.8,-128,119.0,23.7),
        (-154, 23.1, 60.0,  5.8, -122,173.0,-122,118.8,23.1),
        (-148, 22.0, 56.8,  5.2, -116,169.8,-118,116.0,22.0),
        (-142, 20.9, 52.8,  4.3, -110,165.8,-117,111.0,20.9),
        (-136, 20.0, 48.7,  2.9, -105,160.0,-118,105.0,20.0),
        (-130, 19.7, 45.4,  0.8, -101,153.0,-121, 99.0,19.9),
        (-124, 20.6, 43.3, -2.4,  -99,146.0,-125, 92.0,21.0),
        (-118, 22.4, 42.2, -6.3,  -98,139.0,-129, 85.0,23.0),
        (-112, 24.9, 42.3,-10.8,  -97,132.0,-133, 78.0,25.9),
        (-106, 27.9, 43.1,-15.5,  -95,125.0,-136, 71.0,29.1),
        (-100, 31.5, 44.8,-20.4,  -92,118.0,-139, 64.0,32.8),
        ( -94, 35.4, 46.8,-25.5,  -88,111.5,-141, 57.0,36.8),
        ( -88, 39.5, 49.0,-30.4,  -83,105.4,-142, 49.5,41.0),
        ( -82, 43.5, 51.0,-35.0,  -77,100.0,-142, 41.0,45.3),
        ( -76, 47.0, 52.8,-39.0,  -70, 95.0,-140, 32.0,49.0),
        ( -66, 51.6, 55.2,-44.7,  -59, 89.8,-135, 19.0,54.0),
        ( -53, 55.6, 57.1,-49.6,  -46, 85.3,-125,  3.0,58.6),
        ( -38, 58.0, 58.0,-52.8,  -31, 82.4,-110,-13.0,62.0),
        ( -18, 59.0, 58.0,-54.0,  -12, 80.8, -88,-28.0,64.0),
        (   5, 58.3, 56.8,-53.8,   10, 79.5, -60,-39.0,64.4),
        (  29, 55.8, 53.6,-50.8,   32, 78.0, -29,-44.5,62.5),
        (  52, 51.6, 48.7,-45.5,   54, 76.4,   3,-45.0,58.7),
        (  74, 46.0, 42.8,-38.0,   74, 74.3,  36,-39.0,53.0),
        (  93, 39.4, 36.4,-29.1,   92, 72.0,  66,-28.0,45.0),
        ( 109, 32.7, 30.5,-19.6,  108, 69.6,  91,-12.0,36.8),
        ( 123, 26.4, 25.0,-10.2,  122, 67.0, 111,  7.0,29.1),
        ( 135, 20.0, 20.8, -1.3,  134, 64.8, 129, 27.0,22.0),
        ( 144, 13.2, 17.2,  5.2,  143, 62.9, 142, 43.0,14.0),
        ( 150,  7.0, 14.4,  9.4,  150, 61.0, 149, 54.0, 7.0),
    ],

    # Y, half-width, upper and lower bill surfaces.
    "bill": [
        (-209.6, 3.8, 26.4, 23.9),
        (-208.1, 6.5, 27.9, 22.8),
        (-204.5, 8.1, 29.0, 22.2),
        (-199.0, 8.6, 30.0, 22.4),
        (-193.0, 8.3, 32.0, 22.9),
        (-187.0, 8.8, 35.8, 23.2),
        (-181.0,10.6, 39.5, 23.7),
    ],
    "bill_tip": (-210.0, 25.0),
    "bill_back": (-178.5, 30.8),
    "eye": {
        "y": -165.8, "z": 37.1,
        "radius": 3.08, "rim_inset": 0.36,
        "dome": 0.66, "inner_radius": 0.68,
    },

    "tail": {
        "flight": (104.0, 13.0, 210.0, 18.0),
        "sitting": (91.0, 48.0, 194.0, 86.0),
        "widths": (26.0, 32.0, 29.5),
        "thickness": (8.0, 4.5, 1.6),
        "stations": (0.0, 0.56, 1.0),
        "sweep": 30.0,
        "notch": 4.1,
        "rays": 15,
    },
    "feet": [
        (104.0, 15.5, -12.4, 4.5, 4.2),
        (130.0, 17.0, -16.0, 6.8, 3.0),
        (158.0, 19.0, -15.0, 9.7, 1.65),
    ],
    "foot_end": (166.0, 19.0, -14.6),

    # X/Y at leading edge, X/Y at trailing edge, maximum thickness,
    # vertical offset, and continuous flight-feather index.
    # Re-entrant trailing-edge stations divide the outer primaries.
    "wing_outline": [
        ( 13.0,-43.0,  13.0,-30.0,  8.0, 0.0,-1.80),
        ( 19.0,-61.0,  19.0,-12.0, 15.0, 0.0,-1.20),
        ( 27.0,-72.0,  27.0,  2.0, 17.0, 0.0,-0.70),
        ( 36.0,-77.5,  36.0,  9.0, 16.0, 0.0,-0.30),
        ( 45.0,-80.0,  45.0, 12.0, 14.2, 0.0, 0.00),
        ( 53.0,-81.0,  54.0, 12.4, 13.8, 0.2, 0.50),
        ( 61.0,-82.0,  63.0, 11.1, 13.5, 0.4, 1.00),
        ( 69.0,-83.0,  72.0, 11.4, 13.1, 0.6, 1.50),
        ( 77.0,-84.0,  81.0,  9.7, 12.8, 0.8, 2.00),
        ( 85.0,-85.0,  90.0,  9.9, 12.5, 1.0, 2.50),
        ( 93.0,-85.8,  99.0,  8.3, 12.2, 1.2, 3.00),
        (102.0,-86.3, 109.0,  8.0, 12.0, 1.3, 3.50),
        (111.0,-86.7, 119.0,  6.2, 11.9, 1.4, 4.00),
        (120.0,-86.8, 130.0,  6.0, 11.8, 1.5, 4.60),
        (129.0,-86.5, 141.0,  3.9, 11.7, 1.6, 5.20),
        (138.0,-86.1, 152.0,  2.8, 11.6, 1.6, 5.90),
        (148.0,-85.3, 164.0,  0.8, 11.5, 1.5, 6.60),
        (154.0,-85.0, 178.0,  1.2, 11.3, 1.4, 7.30),
        (160.0,-84.7, 187.0, -0.6, 11.0, 1.2, 8.00),
        (168.0,-84.1, 202.0,  0.3, 10.6, 1.0, 8.55),
        (175.0,-83.4, 210.0, -1.3, 10.1, 0.8, 9.00),
        (182.0,-82.6, 227.0, -0.1,  9.5, 0.5, 9.67),
        (189.0,-81.4, 227.5, -3.9,  9.0, 0.2,10.00),
        (196.0,-80.0, 249.0, -2.0,  8.4,-0.1,10.65),
        (203.0,-78.8, 245.5, -7.0,  7.9,-0.4,11.00),
        (210.0,-77.3, 271.0, -5.6,  7.3,-0.7,11.67),
        (217.0,-75.9, 266.5,-12.7,  6.8,-0.9,12.00),
        (225.0,-74.1, 291.0,-11.8,  6.2,-1.1,12.67),
        (232.0,-72.3, 284.0,-19.8,  5.8,-1.2,13.00),
        (241.0,-70.0, 309.0,-20.5,  5.2,-1.3,13.68),
        (249.0,-68.0, 301.0,-28.8,  4.8,-1.5,14.00),
        (261.0,-65.0, 322.0,-29.8,  4.3,-1.7,14.66),
        (273.0,-62.0, 313.0,-37.5,  3.8,-1.9,15.00),
        (294.0,-56.6, 328.0,-40.5,  3.1,-2.0,15.64),
        (314.0,-51.0, 330.0,-44.0,  2.4,-2.0,15.91),
        (326.0,-47.5, 329.0,-45.7,  1.6,-2.0,16.00),
    ],

    # Chord fraction, signed half-thickness factor, side coordinate.
    "wing_section": [
        (0.000, 0.000, 0.0),
        (0.038, 0.710, 1.0),
        (0.155, 1.000, 1.0),
        (0.360, 0.875, 1.0),
        (0.615, 0.570, 1.0),
        (0.865, 0.270, 1.0),
        (1.000, 0.000, 1.0),
        (1.000, 0.000,-1.0),
        (0.820,-0.275,-1.0),
        (0.520,-0.600,-1.0),
        (0.205,-0.900,-1.0),
        (0.042,-0.660,-1.0),
    ],
    "wing_camber": 3.6,
    "trailing_thickness": 1.85,
    "shoulder_swelling": (2.8, -40.0, 31.0, 0.42, 0.43),
    "fold": {
        "start": -61.0, "end": 128.0,
        "height": 3.2, "centre": 0.55, "width": 0.43,
    },

    "pattern": {
        "crescent": (-180.1, 17.0, 7.7, -0.63, 1.015),
        "ear": (-145.0, 0.095, 4.65, 0.211),
        "neck_flash": (-132.8, -0.135, 2.8, 0.420),
        "collar": (-111.6, 2.75, 4.1),
        "breast": (-77.5, -0.035, 4.3, 0.660),
        "crown": (-183.0, -129.0, 1.270, 0.985),
        "flank": (34.0, -0.095, 78.0, 0.485),
        "rump_start": 92.0,
        "rump_end": 121.0,
        "tail_spot": (121.0, 0.035, 6.2, 0.205),
        "shoulder_1": (-7.0, 0.865, 58.0, 0.065),
        "shoulder_2": (23.0, 0.675, 50.0, 0.047),
        "edge": 1.65,
        "softness": 0.82,
        "ragged": 5.0,
        "edge_fade": 0.75,
    },
    "feathers": {
        "head_length": 6.8, "body_length": 14.2,
        "head_width": 6.4, "body_width": 12.8,
        "body_bump": 0.00032, "wing_bump": 0.00028,
        "tail_bump": 0.00024,
    },
    "colours": {
        "slate": (47, 60, 76),
        "head": (38, 50, 65),
        "back": (37, 47, 60),
        "belly": (55, 61, 68),
        "black": (30, 28, 27),
        "blue_black": (29, 37, 46),
        "white": (229, 228, 222),
        "chestnut": (98, 50, 35),
        "crown_rufous": (118, 62, 40),
        "feather_edge": (117, 117, 112),
        "covert": (50, 62, 77),
        "covert_dark": (36, 46, 58),
        "underwing": (65, 61, 57),
        "primary": (48, 46, 45),
        "primary_light": (74, 70, 65),
        "speculum": (31, 52, 79),
        "speculum_light": (39, 65, 93),
        "shaft": (108, 103, 94),
        "tail": (32, 40, 49),
        "tail_edge": (66, 69, 72),
        "bill": (98, 119, 133),
        "bill_side": (73, 91, 104),
        "bill_nail": (173, 178, 173),
        "bill_seam": (45, 51, 55),
        "nostril": (47, 56, 61),
        "iris": (64, 37, 28),
        "iris_dark": (42, 28, 25),
        "pupil": (19, 17, 16),
        "feet": (81, 88, 91),
        "feet_dark": (60, 68, 74),
    },
}

S = SPECIES
random.seed(S["seed"])
PI = math.pi
TAU = 2.0 * PI
V = mathutils.Vector


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gauss(x):
    return math.exp(-x * x)


def srgb_component(x):
    x = x / 255.0
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def colour(key):
    return tuple(srgb_component(v) for v in S["colours"][key]) + (1.0,)


# ---------------------------------------------------------------------------
# Closed mesh assembly. Coordinates remain in anatomical millimetres until
# the final mesh is created. Each connected component is a closed volume.
# ---------------------------------------------------------------------------

class BirdMesh:
    def __init__(self):
        self.vertices = []
        self.coords = []
        self.tracts = []
        self.faces = []
        self.face_materials = []
        self.face_details = []
        self.face_smooth = []

    def vert(self, p, coord=(0, 0, 0), tract=(0, 0, 0)):
        self.vertices.append(tuple(p))
        self.coords.append(tuple(coord))
        self.tracts.append(tuple(tract))
        return len(self.vertices) - 1

    def face(self, indices, mat, detail=0.2, smooth_face=True):
        self.faces.append(tuple(indices))
        self.face_materials.append(mat)
        self.face_details.append(float(detail))
        self.face_smooth.append(smooth_face)

    def bridge(self, a, b, mat, detail=0.2):
        # Merge successive angular samples, including unequal ring sizes.
        na, nb = len(a), len(b)
        i = j = 0
        while i < na or j < nb:
            left = (i + 1) * nb
            right = (j + 1) * na
            ai, bj = a[i % na], b[j % nb]
            if left == right:
                self.face((ai, a[(i + 1) % na],
                           b[(j + 1) % nb], bj), mat, detail)
                i += 1
                j += 1
            elif left < right:
                self.face((ai, a[(i + 1) % na], bj), mat, detail)
                i += 1
            else:
                self.face((ai, b[(j + 1) % nb], bj), mat, detail)
                j += 1

    def cap_pole(self, ring, pole, mat, detail=0.2):
        for i in range(len(ring)):
            self.face((ring[i], ring[(i + 1) % len(ring)], pole),
                      mat, detail)

    def make(self, name, origin=(0, 0, 0), local_origin=False):
        scale = S["scale"]
        o = V(origin)
        vertices = [
            tuple((V(p) if local_origin else V(p) - o) * scale)
            for p in self.vertices
        ]
        mesh = bpy.data.meshes.new(name + "_Geometry")
        mesh.from_pydata(vertices, [], self.faces)
        mesh.update()

        keys = list(dict.fromkeys(self.face_materials))
        indices = {key: i for i, key in enumerate(keys)}
        for key in keys:
            mesh.materials.append(MATERIALS[key])

        for i, poly in enumerate(mesh.polygons):
            poly.material_index = indices[self.face_materials[i]]
            poly.use_smooth = self.face_smooth[i]

        coord = mesh.attributes.new("bird_coord", 'FLOAT_VECTOR', 'POINT')
        coord.data.foreach_set(
            "vector", [float(x) for p in self.coords for x in p])
        tract = mesh.attributes.new("feather_tract", 'FLOAT_VECTOR', 'POINT')
        tract.data.foreach_set(
            "vector", [float(x) for p in self.tracts for x in p])
        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        detail.data.foreach_set("value", self.face_details)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        # Explicit signed-volume check for every disconnected closed shell.
        remaining = set(bm.faces)
        while remaining:
            first = remaining.pop()
            component = [first]
            pending = [first]
            while pending:
                f = pending.pop()
                for edge in f.edges:
                    if len(edge.link_faces) != 2:
                        raise RuntimeError(name + " contains an open edge")
                    for other in edge.link_faces:
                        if other in remaining:
                            remaining.remove(other)
                            component.append(other)
                            pending.append(other)
            volume6 = 0.0
            for f in component:
                vs = [v.co for v in f.verts]
                a = vs[0]
                for k in range(1, len(vs) - 1):
                    volume6 += a.dot(vs[k].cross(vs[k + 1]))
            if volume6 < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = o * scale
        return obj


# ---------------------------------------------------------------------------
# Anatomical surface construction
# ---------------------------------------------------------------------------

def body_ring_count(i, seated):
    if seated:
        return 32 if 21 <= i <= 26 else 28
    return 16 if i < 4 or 9 <= i < 18 or i >= 32 else 20


def folded_envelope(s, a):
    fold = S["fold"]
    u = clamp((s - fold["start"]) / (fold["end"] - fold["start"]))
    envelope = math.sin(PI * u) ** 0.72
    centre = fold["centre"] + 0.15 * u
    width = fold["width"] * (1.0 - 0.30 * u)
    return envelope * gauss((a - centre) / width)


def body_surface(m, seated):
    rings = []
    rows = S["body_sections"]
    fy, fz = S["sitting_head_offset"] if seated else (0.0, 0.0)
    lengths = [0.0]

    for i in range(1, len(rows)):
        r0, r1 = rows[i - 1], rows[i]
        if seated:
            dy = 0.5 * ((r1[4] + r1[6]) - (r0[4] + r0[6]))
            dz = 0.5 * ((r1[5] + r1[7]) - (r0[5] + r0[7]))
        else:
            dy = r1[0] - r0[0]
            dz = 0.5 * ((r1[2] + r1[3]) - (r0[2] + r0[3]))
        lengths.append(lengths[-1] + math.hypot(dy, dz))

    for i, row in enumerate(rows):
        s, w, top, bottom, sy1, sz1, sy0, sz0, sw = row
        if seated:
            top_y, top_z = sy1, sz1
            bot_y, bot_z = sy0, sz0
            width = sw
        else:
            top_y, top_z = s, top
            bot_y, bot_z = s, bottom
            width = w

        n = body_ring_count(i, seated)
        ring = []
        for j in range(n):
            theta = TAU * j / n
            h = math.sin(theta)
            c = math.cos(theta)
            a = math.asin(clamp(h, -1.0, 1.0))
            t = (h + 1.0) * 0.5
            y = bot_y + (top_y - bot_y) * t
            z = bot_z + (top_z - bot_z) * t

            # Slight fullness below the cheek and along the breast.
            cheek = 0.040 * gauss((s + 160.0) / 14.0) * gauss(
                (a + 0.24) / 0.42)
            breast = 0.023 * gauss((s + 65.0) / 38.0) * gauss(
                (a + 0.30) / 0.61)
            local_width = width * (1.0 + cheek + breast)

            if seated:
                fold = folded_envelope(s, a)
                local_width += S["fold"]["height"] * fold
                z += 1.65 * fold * max(0.0, h)
                # Integrated shallow break under the folded remiges.
                u = clamp((s + 61.0) / 189.0)
                local_width -= (
                    0.80 * math.sin(PI * u) ** 2
                    * gauss((a - 0.185 - 0.17 * u) / 0.12)
                )
            else:
                amount, centre, length, angle, angular_width = (
                    S["shoulder_swelling"])
                fullness = amount * gauss((s - centre) / length) * gauss(
                    (a - angle) / angular_width)
                local_width += fullness
                z += fullness * 0.35

            x = local_width * c
            # S is a common anatomical station for both poses.
            # A is the signed side angle, mirrored exactly across the bird.
            # Tract coordinates follow the length and circumference.
            arc_radius = 0.5 * (
                width + 0.5 * math.hypot(top_y - bot_y, top_z - bot_z))
            arc = a * (0.62 * arc_radius + 0.38 * min(46.0, width))
            stream = lengths[i] + 2.1 * math.cos(a * 2.0)
            ring.append(m.vert(
                (x, y, z),
                (s, a, float(seated)),
                (stream, arc, abs(x)),
            ))
        rings.append(ring)

    front_y, front_z = S["head_pole"]
    front = m.vert(
        (0.0, front_y + fy, front_z + fz),
        (front_y, 0.0, float(seated)),
        (-1.0, 0.0, 0.0))
    m.cap_pole(rings[0], front, "Body", 0.45)

    for i in range(len(rings) - 1):
        detail = 0.45 if rows[i][0] < -139.0 else 0.2
        m.bridge(rings[i], rings[i + 1], "Body", detail)

    py, pz = S["sitting_tail_pole"] if seated else S["flight_tail_pole"]
    pole = m.vert(
        (0.0, py, pz),
        (154.0, 0.0, float(seated)),
        (lengths[-1] + 4.0, 0.0, 0.0))
    m.cap_pole(rings[-1], pole, "Body")
    return rings


def bill_geometry(m, seated):
    dy, dz = S["sitting_head_offset"] if seated else (0.0, 0.0)
    rings = []
    for i, (y, w, top, bottom) in enumerate(S["bill"]):
        ring = []
        u = (y + 210.0) / 29.0
        for j in range(12):
            theta = TAU * j / 12.0
            h, c = math.sin(theta), math.cos(theta)
            # Flattened lower mandible and softly rounded culmen.
            profile = math.copysign(abs(h) ** (0.78 if h >= 0 else 0.64), h)
            centre = bottom + (top - bottom) * 0.39
            z = centre + profile * (
                top - centre if h >= 0 else centre - bottom)
            x = w * c * (1.0 - 0.08 * max(h, 0.0))
            ring.append(m.vert(
                (x, y + dy, z + dz),
                (u, h, abs(c)),
                (y + 210.0, x, z - 25.0)))
        rings.append(ring)

    y, z = S["bill_tip"]
    p = m.vert((0.0, y + dy, z + dz),
               (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    m.cap_pole(rings[0], p, "Bill", 0.45)
    for a, b in zip(rings, rings[1:]):
        m.bridge(a, b, "Bill", 0.45)
    y, z = S["bill_back"]
    p = m.vert((0.0, y + dy, z + dz),
               (1.09, 0.0, 0.0), (31.5, 0.0, 5.8))
    m.cap_pole(rings[-1], p, "Bill", 0.45)


def head_surface_x(m, y, z):
    # Intersect a lateral ray with the actual polygonal cheek.
    # This seats the eyes on both resolutions of the head.
    best = 0.0
    for face, key in zip(m.faces, m.face_materials):
        if key != "Body":
            continue
        v0 = m.vertices[face[0]]
        for k in range(1, len(face) - 1):
            a, b, c = v0, m.vertices[face[k]], m.vertices[face[k + 1]]
            if max(a[0], b[0], c[0]) < 0.0:
                continue
            d = ((b[1] - a[1]) * (c[2] - a[2])
                 - (c[1] - a[1]) * (b[2] - a[2]))
            if abs(d) < 1.0e-10:
                continue
            u = ((y - a[1]) * (c[2] - a[2])
                 - (c[1] - a[1]) * (z - a[2])) / d
            v = ((b[1] - a[1]) * (z - a[2])
                 - (y - a[1]) * (b[2] - a[2])) / d
            if u >= -0.0001 and v >= -0.0001 and u + v <= 1.0001:
                best = max(best, a[0] + u * (b[0] - a[0])
                           + v * (c[0] - a[0]))
    if best == 0.0:
        raise RuntimeError("Eye position is outside the cheek")
    return best


def eyes_geometry(m, seated):
    eye = S["eye"]
    dy, dz = S["sitting_head_offset"] if seated else (0.0, 0.0)
    yc, zc = eye["y"] + dy, eye["z"] + dz
    xc = head_surface_x(m, yc, zc)
    count = 12 if seated else 10

    samples = []
    for r in (1.0, eye["inner_radius"]):
        row = []
        for j in range(count):
            theta = TAU * j / count
            u, v = r * math.cos(theta), r * math.sin(theta)
            y = yc + eye["radius"] * u
            z = zc + eye["radius"] * v
            x = head_surface_x(m, y, z)
            x += (-eye["rim_inset"] if r == 1.0
                  else eye["dome"] * (1.0 - r * r))
            row.append((x, y, z, u, v))
        samples.append(row)

    for side in (-1.0, 1.0):
        rings = []
        for row in samples:
            rings.append([
                m.vert((side * x, y, z), (u, v, 0.0), (u, v, 0.0))
                for x, y, z, u, v in row])
        m.bridge(rings[0], rings[1], "Eye", 1.0)
        front = m.vert(
            (side * (xc + eye["dome"]), yc, zc),
            (0.0, 0.0, 0.0))
        back = m.vert(
            (side * (xc - 1.6), yc, zc),
            (0.0, 0.0, 1.0))
        m.cap_pole(rings[1], front, "Eye", 1.0)
        m.cap_pole(rings[0], back, "Eye", 1.0)


def tail_geometry(m, seated):
    cfg = S["tail"]
    y0, z0, y1, z1 = cfg["sitting"] if seated else cfg["flight"]
    n = cfg["rays"]
    layers = []
    for k, t in enumerate(cfg["stations"]):
        upper, lower = [], []
        for j in range(n):
            r = j / (n - 1) * 2.0 - 1.0
            notch = cfg["notch"] if j % 2 == 0 else 0.0
            irregular = 0.75 * math.sin(2.74 * abs(j - (n - 1) / 2))
            end_y = y1 - cfg["sweep"] * r * r - notch - irregular
            x = cfg["widths"][k] * r
            y = y0 + (end_y - y0) * t
            z = z0 + (z1 - z0) * t - (3.0 + 1.6 * t) * r * r
            z += 0.42 * math.cos(PI * j) * t
            thick = cfg["thickness"][k] * (1.0 - 0.24 * r * r)
            for sign, target in ((1.0, upper), (-1.0, lower)):
                target.append(m.vert(
                    (x, y, z + sign * thick * 0.5),
                    (j * 0.5, t, sign),
                    (j * 0.5, (y - y0) * 0.1, sign)))
        layers.append((upper, lower))

    for k in range(len(layers) - 1):
        u0, l0 = layers[k]
        u1, l1 = layers[k + 1]
        for j in range(n - 1):
            m.face((u0[j], u0[j + 1], u1[j + 1], u1[j]), "Tail")
            m.face((l0[j], l1[j], l1[j + 1], l0[j + 1]), "Tail")
        for j in (0, n - 1):
            m.face((u0[j], u1[j], l1[j], l0[j]), "Tail", 0.2, False)

    for upper, lower in (layers[0], layers[-1]):
        for j in range(n - 1):
            m.face((upper[j], upper[j + 1], lower[j + 1], lower[j]),
                   "Tail", 0.2, False)


def feet_geometry(m):
    for side in (-1.0, 1.0):
        rings = []
        for k, (y, x, z, w, h) in enumerate(S["feet"]):
            ring = []
            for j in range(8):
                a = TAU * j / 8.0
                c, sn = math.cos(a), math.sin(a)
                web = (1.8 * abs(c) if k == 2 else 0.0)
                ring.append(m.vert(
                    (side * (x + w * c), y - web, z + h * sn),
                    (k / 2.0, c, sn),
                    (y * 0.1, c, sn)))
            rings.append(ring)
        for a, b in zip(rings, rings[1:]):
            m.bridge(a, b, "Feet")
        p = m.vert((side * 15.0, 99.0, -10.0), (0.0, 0.0, 0.0))
        m.cap_pole(rings[0], p, "Feet")
        y, x, z = S["foot_end"]
        p = m.vert((side * x, y, z), (1.1, 0.0, 0.0))
        m.cap_pole(rings[-1], p, "Feet")


def body():
    m = BirdMesh()
    body_surface(m, False)
    bill_geometry(m, False)
    eyes_geometry(m, False)
    tail_geometry(m, False)
    feet_geometry(m)
    return m.make(S["name"])


def wing(side):
    m = BirdMesh()
    shoulder = S["shoulder"]
    rings = []
    section = S["wing_section"]

    for i, (lx, ly, tx, ty, thickness, lift, index) in enumerate(
            S["wing_outline"]):
        ring = []
        for j, (t, profile, surface) in enumerate(section):
            # The spanwise sweep grows through the chord, giving the
            # outer remiges a fan-shaped path from wrist to individual tip.
            sweep = t * (0.33 + 0.67 * t)
            x = lx + (tx - lx) * sweep
            y = ly + (ty - ly) * t
            chord = max(0.0, ty - ly)
            camber = S["wing_camber"] * min(1.0, chord / 65.0)
            camber *= min(1.0, thickness / 8.0)
            arch = camber * math.sin(PI * t) * (1.13 - 0.32 * t)
            edge = min(S["trailing_thickness"], thickness * 0.68)
            trailing = surface * edge * 0.5 * t ** 4
            z = shoulder[2] + lift + arch
            z += profile * thickness * 0.5 + trailing
            # Subtle displacement of the feather tips, wholly within
            # the closed cross section.
            z += 0.37 * math.sin(index * PI) * t ** 4 * min(
                1.0, thickness / 3.0)
            ring.append(m.vert(
                (side * x, y, z),
                (index, t, surface),
                (x, t * max(chord, 25.0), index)))
        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        for j in range(len(section)):
            k = (j + 1) % len(section)
            m.face((a[j], a[k], b[k], b[j]), "Wing", 0.2, j != 6)

    # Fan triangulation across the two end sections. These are closed
    # rounded roots, extending 30 mm inboard of the shoulder pivot.
    for ring in (rings[0], rings[-1]):
        for j in range(1, len(ring) - 1):
            m.face((ring[0], ring[j], ring[j + 1]), "Wing", 0.2, False)

    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    return m.make(name, (side * shoulder[0], shoulder[1], shoulder[2]))


def sitting():
    m = BirdMesh()
    body_surface(m, True)
    bill_geometry(m, True)
    eyes_geometry(m, True)
    tail_geometry(m, True)
    obj = m.make("Move_Sitting", S["sitting_origin"], local_origin=True)
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Shader construction helpers. All variation is evaluated in the anatomical
# attributes, without generated coordinates, UVs or object-space mapping.
# ---------------------------------------------------------------------------

class Shader:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(S["name"] + "_" + name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.counter = 0
        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.tree.links.new(self.bsdf.outputs["BSDF"],
                            self.out.inputs["Surface"])
        self.attr_cache = {}

    def node(self, typename, label=""):
        n = self.nodes.new(typename)
        n.label = label
        i = self.counter
        self.counter += 1
        n.location = ((i % 16) * 230.0, -(i // 16) * 315.0)
        return n

    def set(self, socket, value):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            self.tree.links.new(value, socket)

    def math(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        if c is not None:
            self.set(n.inputs[2], c)
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def div(self, a, b):
        return self.math('DIVIDE', a, b)

    def mad(self, a, b, c):
        return self.math('MULTIPLY_ADD', a, b, c)

    def abs(self, a):
        return self.math('ABSOLUTE', a)

    def floor(self, a):
        return self.math('FLOOR', a)

    def frac(self, a):
        return self.math('FRACT', a)

    def sin(self, a):
        return self.math('SINE', a)

    def sqrt(self, a):
        return self.math('SQRT', self.maximum(a, 0.0))

    def power(self, a, b):
        return self.math('POWER', self.maximum(a, 0.0), b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def square(self, a):
        return self.mul(a, a)

    def union(self, *fields):
        v = fields[0]
        for f in fields[1:]:
            v = self.minimum(v, f)
        return v

    def intersection(self, *fields):
        v = fields[0]
        for f in fields[1:]:
            v = self.maximum(v, f)
        return v

    def smooth(self, lo, hi, value):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.set(n.inputs["Value"], value)
        self.set(n.inputs["From Min"], lo)
        self.set(n.inputs["From Max"], hi)
        self.set(n.inputs["To Min"], 0.0)
        self.set(n.inputs["To Max"], 1.0)
        return n.outputs[0]

    def inverse(self, v):
        return self.sub(1.0, v)

    def mask(self, sdf, softness):
        return self.inverse(self.smooth(-softness, softness, sdf))

    def interval(self, value, lo, hi, softness):
        return self.mul(
            self.smooth(lo - softness, lo + softness, value),
            self.inverse(self.smooth(hi - softness, hi + softness, value)))

    def lerp(self, a, b, factor):
        return self.mad(self.sub(b, a), factor, a)

    def mix(self, a, b, factor, blend='MIX'):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = blend
        n.use_clamp = False
        self.set(n.inputs[0], factor)
        self.set(n.inputs[1], a)
        self.set(n.inputs[2], b)
        return n.outputs[0]

    def tint(self, col, scalar):
        return self.mix(col, scalar, 1.0, 'MULTIPLY')

    def vector(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.set(n.inputs[i], v)
        return n.outputs[0]

    def attr(self, name):
        if name in self.attr_cache:
            return self.attr_cache[name]
        attr = self.node("ShaderNodeAttribute", name)
        attr.attribute_type = 'GEOMETRY'
        attr.attribute_name = name
        sep = self.node("ShaderNodeSeparateXYZ")
        self.set(sep.inputs[0], attr.outputs["Vector"])
        result = tuple(sep.outputs[i] for i in range(3))
        self.attr_cache[name] = result
        return result

    def noise(self, x, y, z=0.0, detail=2.0):
        n = self.node("ShaderNodeTexNoise", "Anatomical grain")
        n.noise_dimensions = '3D'
        self.set(n.inputs["Vector"], self.vector(x, y, z))
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.58
        return n.outputs["Fac"]

    def random_cell(self, x, y):
        n = self.node("ShaderNodeTexWhiteNoise", "Per-feather variation")
        n.noise_dimensions = '2D'
        self.set(n.inputs["Vector"], self.vector(x, y))
        return n.outputs["Value"]

    def ellipse(self, x, y, cx, cy, rx, ry, scale=None):
        u = self.div(self.sub(x, cx), rx)
        v = self.div(self.sub(y, cy), ry)
        d = self.sub(self.sqrt(self.add(self.square(u), self.square(v))), 1.0)
        return self.mul(d, rx if scale is None else scale)

    def finish(self, col, roughness, height=None, distance=0.00025,
               strength=0.32):
        self.set(self.bsdf.inputs["Base Color"], col)
        self.set(self.bsdf.inputs["Roughness"], roughness)
        if height is not None:
            bump = self.node("ShaderNodeBump", "Feather relief")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.set(bump.inputs["Height"], height)
            self.set(self.bsdf.inputs["Normal"], bump.outputs["Normal"])
        self.bsdf.location = (3900.0, 300.0)
        self.out.location = (4250.0, 300.0)
        return self.mat


def feather_field(g, along, across, seed):
    # Rounded, overlapping tips. Each row has an independently displaced
    # lateral phase and each individual feather has its own tip position.
    # The next row is sampled underneath the visible edge of this row.
    drift = g.noise(g.mul(along, 0.36), g.mul(across, 0.40), seed)
    q = g.add(along, g.mul(g.sub(drift, 0.5), 0.44))
    row = g.floor(q)
    f = g.frac(q)
    lateral = g.add(across, g.mul(g.sub(drift, 0.5), 0.31))

    def cell(r):
        phase = g.random_cell(r, seed)
        v = g.add(lateral, g.add(g.mul(r, 0.47), g.mul(phase, 0.69)))
        ident = g.floor(v)
        dx = g.sub(g.frac(v), 0.5)
        rnd = g.random_cell(ident, g.add(r, seed))
        return dx, rnd

    dx, rnd = cell(row)
    dx_next, rnd_next = cell(g.add(row, 1.0))
    crown = g.sqrt(g.sub(1.0, g.mul(g.square(dx), 3.65)))
    tip = g.add(0.19, g.add(g.mul(crown, 0.50),
                            g.mul(g.sub(rnd, 0.5), 0.19)))
    edge = g.sub(f, tip)
    exposed = g.smooth(-0.055, 0.075, edge)
    tone = g.lerp(rnd, rnd_next, exposed)
    local_x = g.lerp(dx, dx_next, exposed)

    shadow = g.mul(
        g.smooth(-0.025, 0.080, edge),
        g.inverse(g.smooth(0.080, 0.275, edge)))
    light = g.mul(
        g.smooth(-0.205, -0.065, edge),
        g.inverse(g.smooth(-0.065, 0.025, edge)))
    # Reduce edge contrast at the corners of adjoining vanes.
    taper = g.inverse(g.smooth(0.32, 0.50, g.abs(dx)))
    shadow = g.mul(shadow, g.mad(taper, 0.65, 0.35))
    light = g.mul(light, g.mad(taper, 0.76, 0.24))

    fibre = g.noise(
        g.add(g.mul(q, 0.85), g.mul(g.abs(local_x), 1.25)),
        g.add(g.mul(across, 5.3), g.mul(drift, 0.42)),
        seed + 4.0, 1.6)
    height = g.add(
        g.add(g.mul(light, 0.33), g.mul(shadow, -0.48)),
        g.add(g.mul(tone, 0.17), g.mul(fibre, 0.23)))
    return tone, shadow, light, fibre, height, drift


def flight_vanes(g, index, chord, seed):
    # Continuous shafts run along the wing's swept station coordinates.
    waviness = g.noise(g.mul(index, 0.63), g.mul(chord, 2.1), seed)
    u = g.add(index, g.mul(g.sub(waviness, 0.5),
                           g.mul(g.inverse(chord), 0.12)))
    f = g.frac(u)
    cell = g.floor(u)
    tone = g.random_cell(cell, seed)
    shaft_pos = g.mad(g.sub(tone, 0.5), 0.15, 0.47)
    shaft = g.inverse(g.smooth(0.012, 0.095, g.abs(g.sub(f, shaft_pos))))
    shaft = g.mul(shaft, g.smooth(0.25, 0.64, chord))
    overlap = g.mul(g.smooth(0.0, 0.045, f),
                    g.inverse(g.smooth(0.045, 0.235, f)))
    edge = g.smooth(0.81, 1.0, f)
    fibres = g.noise(
        g.add(g.mul(chord, 11.0),
              g.mul(g.abs(g.sub(f, shaft_pos)), 2.9)),
        g.mul(index, 3.1), seed + 1.0, 1.4)
    height = g.add(
        g.add(g.mul(shaft, 0.32), g.mul(overlap, -0.46)),
        g.add(g.mul(edge, 0.14), g.mul(fibres, 0.21)))
    return tone, shaft, overlap, edge, fibres, height


def feather_material():
    g = Shader("Living_Plumage")
    C = colour
    p = S["pattern"]
    cfg = S["feathers"]
    s, a, seated = g.attr("bird_coord")
    length, arc, lateral = g.attr("feather_tract")

    body_mix = g.smooth(-146.0, -68.0, s)
    head_mix = g.inverse(g.smooth(-144.0, -102.0, s))
    # Continuous progression from cheek down to mantle and flank.
    length_head = g.minimum(length, 58.0)
    length_body = g.maximum(g.sub(length, 58.0), 0.0)
    q = g.add(g.div(length_head, cfg["head_length"]),
              g.div(length_body, cfg["body_length"]))
    across = g.div(arc, g.lerp(
        cfg["head_width"], cfg["body_width"], body_mix))
    q = g.add(q, g.mul(g.sin(g.mul(a, 2.2)), 0.30))
    tone, shadow, rim, silk, height, drift = feather_field(g, q, across, 8.7)

    # Mild feather-edge raggedness applied to the painted pattern itself.
    grain = g.noise(g.mul(length, 0.135), g.mul(arc, 0.31), 7.0, 2.0)
    perturb = g.add(
        g.mul(g.sub(grain, 0.5), 1.35),
        g.mul(g.sub(drift, 0.5), 1.15))
    ss = g.add(s, perturb)
    aa = g.add(a, g.mul(g.sub(grain, 0.5), 0.035))

    col = g.mix(C("slate"), C("head"), head_mix)
    dorsal = g.mul(g.smooth(0.52, 1.38, aa), body_mix)
    col = g.mix(col, C("back"), dorsal)
    belly = g.mul(g.inverse(g.smooth(-1.32, -0.40, aa)), body_mix)
    col = g.mix(col, C("belly"), g.mul(belly, 0.78))

    # Rust-red flank, tucked under the lower edge of the folded wing.
    cx, cy, rx, ry = p["flank"]
    flank_centre = g.add(cy, g.mul(seated, 0.076))
    flank_angle = g.sub(aa, g.mul(g.sub(ss, 13.0), 0.00128))
    flank = g.ellipse(ss, flank_angle, cx, flank_centre, rx, ry, 24.0)
    # The rust ends in single feather tips, not in a clean oval.
    flank = g.add(flank, g.mul(g.sub(g.noise(
        g.mul(length, 0.30), g.mul(arc, 0.16), 47.0, 3.0), 0.5), 17.0))
    flank_mask = g.mask(flank, 2.6)
    col = g.mix(col, C("chestnut"), flank_mask)

    rump = g.smooth(p["rump_start"], p["rump_end"], ss)
    col = g.mix(col, C("blue_black"), rump)

    # The two chestnut crown borders converge at the bill and nape.
    c0, c1, black_a, rufous_a = p["crown"]
    crown_extent = g.interval(ss, c0, c1, 3.5)
    crown_taper = g.add(
        g.mul(g.inverse(g.smooth(-184.0, -174.0, ss)), 0.27),
        g.mul(g.smooth(-143.0, -128.0, ss), 0.29))
    crown_outer = g.add(rufous_a, crown_taper)
    crown_inner = g.add(black_a, g.mul(crown_taper, 0.45))
    red_crown = g.mul(crown_extent, g.smooth(
        g.sub(crown_outer, 0.040), g.add(crown_outer, 0.040), aa))
    black_crown = g.mul(crown_extent, g.smooth(
        g.sub(crown_inner, 0.037), g.add(crown_inner, 0.037), aa))
    col = g.mix(col, C("crown_rufous"), red_crown)
    col = g.mix(col, C("black"), black_crown)

    # Folded-wings are part of the sitting bird's uninterrupted skin.
    # The surface relief and colour tracts share the same anatomical path.
    fold = S["fold"]
    fold_u = g.smooth(fold["start"], fold["end"], ss)
    fold_centre = g.mad(fold_u, 0.15, fold["centre"])
    envelope = g.power(g.maximum(g.sin(g.mul(fold_u, PI)), 0.0), 0.62)
    fold_width = g.mul(
        g.mul(envelope, fold["width"]),
        g.mad(fold_u, -0.30, 1.0))
    fold_dist = g.sub(g.abs(g.sub(aa, fold_centre)), fold_width)
    fold_mask = g.mul(seated, g.mul(
        g.mask(fold_dist, 0.056),
        g.interval(ss, fold["start"], fold["end"], 4.0)))
    fold_t = g.mad(g.sub(aa, fold_centre), -1.1, 0.5)
    fold_index = g.add(g.mul(fold_t, 5.6), g.mul(fold_u, 0.76))
    ft, fs, fo, fe, ff, fh = flight_vanes(g, fold_index, fold_u, 46.0)
    folded_col = g.mix(C("covert"), C("covert_dark"), fold_t)
    folded_col = g.mix(folded_col, C("speculum"),
                       g.mul(g.interval(fold_u, 0.42, 0.79, 0.10),
                             g.smooth(0.39, 0.80, fold_t)))
    folded_col = g.mix(folded_col, C("primary"),
                       g.smooth(0.65, 0.91, fold_u))
    folded_col = g.tint(folded_col, g.add(
        g.mad(ft, 0.105, 0.94), g.mul(fo, -0.20)))
    folded_col = g.mix(folded_col, C("shaft"), g.mul(fs, 0.15))
    col = g.mix(col, folded_col, fold_mask)
    fold_vanes = g.mul(fold_mask, g.smooth(0.25, 0.65, fold_u))
    height = g.lerp(height, fh, fold_vanes)

    # Common signed-distance plumage markings. Distances are approximately
    # millimetres along the local skin, including the narrow black edging.
    y0, sweep, halfwidth, amin, amax = p["crescent"]
    pos_a = g.maximum(aa, 0.0)
    centre = g.add(y0, g.mul(sweep, g.power(pos_a, 2.52)))
    low_round = g.sqrt(g.sub(1.0, g.square(
        g.div(g.minimum(aa, 0.0), abs(amin)))))
    upper_taper = g.mad(g.smooth(0.04, 1.035, aa), -0.77, 1.0)
    cres_width = g.mul(halfwidth, g.mul(low_round, upper_taper))
    crescent = g.intersection(
        g.sub(g.abs(g.sub(ss, centre)), cres_width),
        g.mul(g.sub(amin, aa), 21.5),
        g.mul(g.sub(aa, amax), 21.5))

    ey, ea, erw, erh = p["ear"]
    ear = g.ellipse(ss, aa, ey, ea, erw, erh, erw)

    ny, na, nr, nh = p["neck_flash"]
    neck_y = g.add(ny, g.mul(g.sub(aa, na), 2.1))
    neck_flash = g.ellipse(ss, aa, neck_y, na, nr, nh, nr)

    collar_y, collar_w, slope = p["collar"]
    collar_cent = g.add(collar_y, g.mul(g.sin(aa), slope))
    collar = g.sub(g.abs(g.sub(ss, collar_cent)), collar_w)

    by, ba, bw, bh = p["breast"]
    breast_centre = g.add(by, g.add(g.mul(aa, 13.5),
                                    g.mul(g.square(aa), 6.5)))
    breast = g.ellipse(ss, aa, breast_centre, ba, bw, bh, bw)

    ty, ta, tw, th = p["tail_spot"]
    tail_spot = g.ellipse(ss, aa, ty, ta, tw, th, 5.0)

    def shoulder_flash(values, shift):
        cy, ca, half_len, half_angle = values
        path = g.add(ca, g.add(
            g.mul(g.sub(ss, cy), 0.00125),
            g.mul(seated, shift)))
        return g.ellipse(ss, aa, cy, path, half_len, half_angle, 3.4)

    shoulder_a = shoulder_flash(p["shoulder_1"], 0.045)
    shoulder_b = shoulder_flash(p["shoulder_2"], 0.023)
    markings = g.union(crescent, ear, neck_flash, collar, breast,
                       shoulder_a, shoulder_b, tail_spot)
    # Feather tips cut into the white marks: "ragged" is how far, "edge_fade"
    # how much of the black border is lost in places. No drawn outline.
    tips = g.noise(g.mul(length, 0.95), g.mul(arc, 0.40), 21.0, 3.0)
    wear = g.noise(g.mul(length, 0.21), g.mul(arc, 0.17), 33.0, 2.0)
    markings = g.add(markings, g.add(
        g.mul(g.sub(silk, 0.5), 0.53),
        g.mul(g.sub(tips, 0.5), p["ragged"])))
    white = g.mask(markings, p["softness"])
    border = g.mul(p["edge"], g.mad(
        g.smooth(0.34, 0.62, wear), -p["edge_fade"], 1.0))
    black = g.mask(g.sub(markings, border), 1.5)
    col = g.mix(col, C("black"), black)
    col = g.mix(col, C("white"), white)

    # On the white patches and face the colour variation is predominantly
    # the fine, directional grain. Dark tracts retain visible overlapping tips.
    visibility = g.mul(
        g.mad(head_mix, -0.58, 1.0),
        g.mad(white, -0.77, 1.0))
    visibility = g.mul(visibility, g.mad(fold_vanes, -0.84, 1.0))
    variability = g.add(
        g.mul(g.sub(tone, 0.5), 0.135),
        g.add(g.mul(shadow, -0.195), g.mul(rim, 0.065)))
    brightness = g.add(
        g.add(0.985, g.mul(variability, visibility)),
        g.mul(g.sub(silk, 0.5), 0.105))
    col = g.tint(col, brightness)
    col = g.mix(col, C("feather_edge"),
                g.mul(g.mul(rim, visibility), 0.054))
    col = g.mix(col, C("white"), 1.0, 'DARKEN')
    height = g.mul(height, g.mad(visibility, 0.74, 0.26))
    height = g.add(height, g.mul(silk, 0.11))
    rough = g.add(g.mad(tone, 0.072, 0.758),
                  g.mul(g.sub(silk, 0.5), 0.073))
    rough = g.sub(rough, g.mul(fold_vanes, 0.055))
    return g.finish(col, rough, height, cfg["body_bump"], 0.33)


def wing_material():
    g = Shader("Spread_Wing")
    C = colour
    index, t, surface = g.attr("bird_coord")
    x, length, tract_index = g.attr("feather_tract")
    upper = g.smooth(-0.50, 0.50, surface)
    outer = g.smooth(7.0, 11.4, index)
    tone, shaft, overlap, edge, fibres, vane_h = flight_vanes(
        g, index, t, 21.0)

    # Two to three irregular rows of rounded coverts grow out over the
    # bases of the secondaries and the longer outer primaries.
    across = g.add(g.mul(x, 0.084), g.mul(t, -0.65))
    along = g.add(g.mul(t, 5.1), g.mul(g.sin(g.mul(index, 0.72)), 0.12))
    ct, shadow, rim, silk, covert_h, drift = feather_field(
        g, along, across, 31.0)
    edge_wave = g.add(g.mul(g.sub(drift, 0.5), 0.103),
                      g.mul(g.sub(silk, 0.5), 0.038))
    covert_end = g.add(g.mad(outer, -0.155, 0.585), edge_wave)
    coverts = g.inverse(g.smooth(
        g.sub(covert_end, 0.034), g.add(covert_end, 0.034), t))

    primary = g.mix(C("primary"), C("primary_light"),
                    g.mad(tone, 0.28, 0.07))
    primary = g.tint(primary, g.add(
        g.mad(overlap, -0.225, 0.97),
        g.add(g.mul(edge, 0.11), g.mul(g.sub(fibres, 0.5), 0.10))))
    primary = g.mix(primary, C("shaft"), g.mul(shaft, 0.25))

    spec = g.mul(g.interval(index, 2.15, 8.48, 0.35),
                 g.interval(t, 0.42, 0.925, 0.039))
    spec_colour = g.mix(C("speculum"), C("speculum_light"), tone)
    spec_colour = g.tint(spec_colour, g.mad(overlap, -0.165, 1.0))
    spec_colour = g.mix(spec_colour, C("shaft"), g.mul(shaft, 0.115))
    remiges = g.mix(primary, spec_colour, spec)

    # Inner tertials retain long, clean pale vanes with dark separations.
    tertial = g.mul(g.interval(index, 0.05, 2.42, 0.22),
                    g.interval(t, 0.48, 0.965, 0.035))
    tertial = g.mul(tertial, g.mad(overlap, -0.36, 1.0))
    remiges = g.mix(remiges, C("white"), g.mul(tertial, 0.93))

    cov = g.mix(C("covert"), C("covert_dark"),
                g.add(g.mul(outer, 0.55), g.mul(t, 0.26)))
    cov = g.tint(cov, g.add(
        g.mad(ct, 0.125, 0.93),
        g.add(g.mul(shadow, -0.18), g.mul(rim, 0.072))))
    cov = g.mix(cov, C("feather_edge"), g.mul(rim, 0.040))
    cov = g.tint(cov, g.mad(g.sub(silk, 0.5), 0.11, 1.0))

    spot1 = g.ellipse(index, t, 4.32, 0.355, 0.39, 0.066, 5.0)
    spot2 = g.ellipse(index, t, 5.26, 0.387, 0.26, 0.046, 3.5)
    spots = g.add(g.union(spot1, spot2), g.mul(g.sub(drift, 0.5), 1.1))
    cov = g.mix(cov, C("black"), g.mask(g.sub(spots, 1.30), 0.78))
    cov = g.mix(cov, C("white"), g.mask(spots, 0.80))
    top = g.mix(remiges, cov, coverts)

    # The lower wing has the same feather structure with a subdued,
    # continuous grey-brown colour.
    under = g.tint(C("underwing"), g.add(
        g.mad(tone, 0.100, 0.92),
        g.add(g.mul(overlap, -0.13), g.mul(shaft, 0.064))))
    under_cov = g.tint(C("underwing"), g.add(
        g.mad(ct, 0.085, 0.965),
        g.add(g.mul(shadow, -0.13), g.mul(rim, 0.043))))
    under = g.mix(under, under_cov, coverts)
    col = g.mix(under, top, upper)
    col = g.mix(col, C("white"), 1.0, 'DARKEN')
    height = g.lerp(vane_h, covert_h, coverts)
    rough = g.lerp(g.mad(tone, 0.070, 0.705),
                   g.mad(ct, 0.075, 0.766), coverts)
    rough = g.sub(rough, g.mul(
        g.mul(upper, spec), g.mul(g.inverse(coverts), 0.155)))
    return g.finish(col, rough, height, S["feathers"]["wing_bump"], 0.32)


def tail_material():
    g = Shader("Rectrices")
    C = colour
    index, t, surface = g.attr("bird_coord")
    tone, shaft, overlap, edge, fibres, height = flight_vanes(
        g, index, t, 54.0)
    col = g.tint(C("tail"), g.add(
        g.mad(tone, 0.14, 0.92),
        g.add(g.mul(overlap, -0.20), g.mul(g.sub(fibres, 0.5), 0.09))))
    col = g.mix(col, C("tail_edge"), g.mul(edge, 0.13))
    col = g.mix(col, C("shaft"), g.mul(shaft, 0.115))
    return g.finish(col, g.mad(tone, 0.065, 0.735),
                    height, S["feathers"]["tail_bump"], 0.31)


def bill_material():
    g = Shader("Blue_Grey_Bill")
    C = colour
    u, h, side = g.attr("bird_coord")
    length, width, z = g.attr("feather_tract")
    grain = g.noise(g.mul(length, 0.36), g.mul(width, 0.62),
                    g.mul(z, 0.45), 2.0)
    col = g.mix(C("bill_side"), C("bill"), g.smooth(-0.39, 0.75, h))
    col = g.tint(col, g.mad(g.sub(grain, 0.5), 0.125, 1.0))

    nail_limit = g.sub(0.188, g.mul(g.square(side), 0.064))
    nail = g.inverse(g.smooth(
        g.sub(nail_limit, 0.026), g.add(nail_limit, 0.026), u))
    col = g.mix(col, C("bill_nail"), nail)

    # The mandible junction and nostrils are pigment only.
    seam_h = g.add(-0.085, g.mul(g.sin(g.mul(u, PI)), 0.050))
    seam = g.inverse(g.smooth(0.025, 0.145, g.abs(g.sub(h, seam_h))))
    seam = g.mul(seam, g.mul(g.smooth(0.55, 0.95, side),
                             g.interval(u, 0.045, 0.95, 0.04)))
    col = g.mix(col, C("bill_seam"), g.mul(seam, 0.82))
    nostril = g.ellipse(u, h, 0.636, 0.645, 0.082, 0.145, 1.65)
    col = g.mix(col, C("nostril"), g.mul(g.mask(nostril, 0.45), 0.86))
    rough = g.sub(g.mad(grain, 0.065, 0.408), g.mul(nail, 0.075))
    return g.finish(col, rough, grain, 0.000065, 0.12)


def eye_material():
    g = Shader("Living_Eye")
    C = colour
    u, v, back = g.attr("bird_coord")
    r = g.sqrt(g.add(g.square(u), g.square(v)))
    col = g.mix(C("iris"), C("iris_dark"), g.smooth(0.59, 0.97, r))
    pupil = g.inverse(g.smooth(0.40, 0.535, r))
    col = g.mix(col, C("pupil"), pupil)
    col = g.mix(col, C("iris_dark"), g.smooth(0.79, 0.98, r))
    return g.finish(col, g.mad(g.smooth(0.65, 1.0, r), 0.085, 0.145))


def feet_material():
    g = Shader("Tucked_Feet")
    C = colour
    u, across, h = g.attr("bird_coord")
    grain = g.noise(g.mul(u, 7.0), g.mul(across, 3.0), h, 1.5)
    col = g.mix(C("feet_dark"), C("feet"), g.smooth(-0.8, 0.72, h))
    col = g.tint(col, g.mad(g.sub(grain, 0.5), 0.15, 1.0))
    return g.finish(col, 0.67, grain, 0.00012, 0.18)


# ---------------------------------------------------------------------------
# Build exactly four objects, with the two poses sharing the same materials.
# ---------------------------------------------------------------------------

MATERIALS = {
    "Body": feather_material(),
    "Wing": wing_material(),
    "Tail": tail_material(),
    "Bill": bill_material(),
    "Eye": eye_material(),
    "Feet": feet_material(),
}

bird = body()
left_wing = wing(1.0)
right_wing = wing(-1.0)
floating_bird = sitting()

for part in (left_wing, right_wing, floating_bird):
    part.parent = bird
    part.matrix_parent_inverse = mathutils.Matrix.Identity(4)

objects = (bird, left_wing, right_wing, floating_bird)
triangle_count = 0

for obj in objects:
    obj.data.calc_loop_triangles()
    triangle_count += len(obj.data.loop_triangles)
    detail = obj.data.attributes.get("detail")
    if detail is None or detail.domain != 'FACE' or detail.data_type != 'FLOAT':
        raise RuntimeError("Missing face detail attribute on " + obj.name)

if triangle_count > 6000:
    raise RuntimeError("Triangle budget exceeded: " + str(triangle_count))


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


folded_wing_shells([(-0.095, 50, 66, 0.25), (-0.0874, 34, 71, 0.6), (-0.0755, 25, 71, 0.85), (-0.0581, 20, 71, 1), (-0.0364, 18, 71, 1.05), (-0.0125, 17, 71, 1.05), (0.0113, 16, 71, 1), (0.0352, 15, 71, 0.95), (0.0591, 14, 71, 0.88), (0.0808, 13, 71, 0.8), (0.1003, 12, 58, 0.7), (0.1133, 11, 42, 0.6), (0.122, 10, 26, 0.5)], 0.005)
