import bpy
import bmesh
import mathutils
import math
import random


# Anatomical dimensions are in millimetres.
# Mesh coordinates and object transforms are converted to metres.
SPECIES = {
    "name": "BlackGuillemot",
    "seed": 60317,
    "shoulder": (45.0, -40.0, 22.0),
    "sitting_origin": (0.0, 0.0, -0.45),
    "flight_segments": 16,
    "sitting_segments": 24,

    "colours": {
        "mantle":       (29, 29, 30),
        "chocolate":    (27, 27, 28),
        "face":         (33, 32, 32),
        "throat":       (27, 26, 27),
        "dark":         (19, 19, 20),
        "black":        (20, 20, 21),
        "feather_edge": (54, 53, 52),
        "feather_mid":  (38, 38, 38),
        "feather_low":  (25, 25, 26),
        "white":        (229, 228, 222),
        "white_mid":    (223, 222, 216),
        "white_low":    (202, 202, 198),
        "flank":        (107, 94, 82),
        "underwing":    (113, 105, 96),
        "under_low":    (66, 63, 61),
        "under_high":   (104, 100, 96),
        "shaft":        (60, 58, 56),
        "bill":         (28, 28, 28),
        "bill_light":   (44, 44, 43),
        "bill_dark":    (17, 17, 17),
        "eye":          (28, 22, 19),
        "iris":         (44, 32, 25),
        "pupil":        (28, 25, 24),
        "foot":         (186, 40, 30),
        "foot_light":   (218, 70, 50),
    },

    # Shared head profile, y, crown, underside, half-width.
    "head_pole": (-170.0, 16.8),
    "head": [
        (-169.00, 19.40, 13.90, 4.27),
        (-167.00, 21.90, 11.70, 6.89),
        (-164.00, 24.70, 9.40, 9.60),
        (-160.00, 27.80, 7.20, 12.42),
        (-155.00, 30.90, 5.30, 15.04),
        (-149.00, 33.40, 3.40, 17.27),
        (-143.00, 35.10, 1.60, 18.91),
        (-137.00, 36.00, -0.30, 20.08),
        (-131.00, 36.40, -1.90, 20.86),
        (-125.00, 36.20, -3.30, 21.44),
        (-119.00, 35.70, -4.60, 22.12),
    ],

    # Flight profile, y, dorsal z, ventral z, half-width,
    # angular position of the brown-white boundary.
    "flight_profile": [
        (-113, 35.8,  -6.9, 23.6, 209),
        (-107, 35.4,  -9.1, 24.5, 197),
        (-101, 35.4, -11.8, 25.7, 182),
        ( -95, 35.9, -15.3, 27.3, 164),
        ( -89, 37.0, -19.5, 29.4, 147),
        ( -83, 38.6, -24.1, 32.1, 134),
        ( -77, 40.6, -28.9, 35.4, 123),
        ( -71, 42.8, -33.7, 39.0, 115),
        ( -64, 45.4, -38.8, 43.2, 109),
        ( -57, 47.9, -43.0, 47.2, 105),
        ( -50, 50.2, -46.3, 50.7, 102),
        ( -42, 52.4, -49.0, 53.4, 100),
        ( -33, 54.2, -51.2, 55.3,  99),
        ( -21, 55.6, -53.1, 56.7,  98),
        (  -7, 56.2, -54.1, 57.4,  97),
        (   9, 56.0, -54.5, 57.5,  96),
        (  25, 55.3, -54.0, 56.8,  96),
        (  41, 53.9, -52.4, 55.3,  97),
        (  57, 51.6, -50.0, 53.1,  98),
        (  73, 48.5, -46.4, 50.2, 100),
        (  88, 44.7, -41.9, 46.6, 103),
        ( 102, 40.3, -36.3, 42.4, 107),
        ( 115, 35.4, -30.0, 38.0, 113),
        ( 126, 30.9, -24.0, 34.2, 121),
        ( 136, 26.7, -18.1, 30.9, 131),
        ( 145, 22.5, -12.1, 28.0, 143),
        ( 153, 19.0,  -6.8, 25.6, 158),
        ( 159, 16.5,  -2.8, 23.9, 175),
        ( 165, 14.6,   0.6, 22.5, 195),
        ( 171, 13.5,   3.3, 21.7, 211),
        ( 180, 12.7,   5.6, 21.0, 216),
        ( 192, 12.1,   7.8, 20.1, 220),
        ( 210, 11.7,   9.2, 18.0, 220),
    ],

    "sitting_head_shift": (-1.5, 128.0),
    "sitting_head_slope": -0.067,

    # Independently sculpted floating pose.
    # Dorsal y,z, ventral y,z, half-width, colour boundary.
    "sitting_profile": [
        (-113, 160.4, -118, 118.4, 23.6, 211),
        (-106, 157.7, -117, 113.0, 24.4, 201),
        (-100, 153.6, -117, 107.0, 25.2, 188),
        ( -95, 148.0, -118, 100.5, 26.1, 171),
        ( -91, 141.5, -120,  94.0, 27.3, 151),
        ( -88, 134.5, -123,  87.0, 28.8, 134),
        ( -85, 127.5, -127,  80.0, 30.6, 120),
        ( -82, 120.5, -131,  73.0, 32.8, 109),
        ( -78, 113.5, -135,  66.0, 35.3, 100),
        ( -73, 106.5, -138,  59.0, 38.0,  92),
        ( -67,  99.6, -141,  52.0, 41.0,  86),
        ( -60,  93.0, -143,  45.0, 44.0,  81),
        ( -52,  86.8, -144,  38.0, 46.9,  77),
        ( -43,  81.0, -145,  30.0, 49.5,  74),
        ( -33,  75.7, -145,  22.0, 51.9,  72),
        ( -23,  71.0, -144,  14.0, 54.0,  71),
        ( -13,  67.6, -142,   6.0, 55.7,  71),
        (  -3,  65.5, -139,  -2.0, 57.0,  72),
        (   8,  64.1, -135, -11.0, 58.0,  73),
        (  20,  63.2, -125, -22.0, 58.7,  74),
        (  34,  62.4, -110, -33.0, 59.1,  75),
        (  49,  61.1,  -89, -43.0, 59.1,  76),
        (  65,  59.4,  -64, -50.8, 58.4,  77),
        (  81,  57.2,  -36, -54.6, 57.1,  78),
        (  96,  54.7,   -5, -55.0, 54.9,  78),
        ( 110,  51.8,   27, -52.1, 51.8,  79),
        ( 123,  48.6,   57, -45.6, 47.8,  80),
        ( 135,  45.3,   84, -35.5, 43.0,  83),
        ( 146,  42.1,  106, -23.1, 37.5,  90),
        ( 155,  39.3,  125,  -9.3, 31.8, 104),
        ( 163,  37.2,  141,   3.9, 26.9, 127),
        ( 170,  35.9,  154,  15.0, 23.2, 160),
        ( 177,  35.6,  166,  23.3, 21.3, 193),
        ( 186,  36.4,  180,  30.0, 19.5, 212),
        ( 199,  38.4,  199,  35.9, 16.8, 220),
    ],

    "flight_tail": {
        "start": 164.0,
        "tip": 210.0,
        "rounding": 11.0,
        "notch": 2.1,
    },
    "sitting_tail": {
        "start": 161.0,
        "tip": 199.0,
        "rounding": 10.0,
        "notch": 1.9,
    },

    "shoulder_feather": {
        "centre_y": -41.0,
        "length": 39.0,
        "angle": 64.0,
        "spread": 29.0,
        "width": 3.5,
        "height": 2.6,
    },

    "fold": {
        "start": -99.0,
        "full": -43.0,
        "end_start": 117.0,
        "end": 168.0,
        "swelling": 1.8,
        "centre": 15.0,
        "spread": 19.5,
        "stripe_start": -23.0,
        "stripe_end": 136.0,
        "stripe_width": 3.0,
    },

    "eye": {
        "y": -143.0,
        "z": 21.5,
        "radius": 3.55,
        "height": 0.63,
        "segments": 12,
        "furrow_length": 37.0,
        "furrow_drop": 4.5,
    },

    # y, centre z, half-width, upper and lower depths.
    "bill": [
        (-199.60, 16.05, 0.45, 0.53, 0.40),
        (-196.80, 16.35, 0.93, 1.12, 0.93),
        (-191.60, 16.55, 1.50, 1.85, 1.51),
        (-185.20, 16.70, 2.15, 2.67, 2.16),
        (-178.80, 16.87, 2.80, 3.56, 2.79),
        (-172.40, 17.03, 3.61, 4.62, 3.63),
        (-166.80, 17.11, 4.60, 6.03, 4.82),
        (-162.00, 17.18, 5.46, 6.64, 5.61),
    ],
    "bill_tip": (-200.6, 15.94),
    "bill_back": (-158.0, 17.1),
    "bill_segments": 8,

    "feet": {
        "pole": (11.0, 137.0, -7.5),
        "profile": [
            (11.8, 155.0, -5.4, 4.7, 4.0),
            (13.7, 178.0, -3.3, 6.1, 3.1),
            (15.7, 205.0, -1.4, 7.0, 1.7),
        ],
        "tip": (16.6, 217.0, -0.7),
    },

    "wing": {
        "root_pole": (17.5, -38.0, 22.0),
        "root": [
            (20.0, -50.0, 20.0, -26.0, 11.0),
            (26.0, -64.0, 26.5, -11.0, 21.6),
            (38.0, -72.5, 39.0,   0.5, 25.8),
        ],

        # Leading x,y, trailing x,y, section thickness, tip indentation.
        "outline": [
            ( 53.0, -76.0,  55.0,  5.0, 20.0, 0.0),
            ( 66.0, -77.2,  71.3,  5.4, 16.9, 0.8),
            ( 79.0, -77.5,  87.8,  4.9, 14.7, 1.1),
            ( 92.0, -77.8, 104.4,  4.0, 13.7, 0.9),
            (105.0, -78.0, 121.0,  3.0, 13.1, 1.2),
            (118.0, -78.1, 138.0,  2.0, 12.7, 0.9),
            (131.5, -78.0, 155.0,  1.0, 12.3, 1.3),
            (145.0, -77.7, 172.0,  0.4, 12.1, 1.5),
            (159.0, -77.1, 189.5,  2.7, 11.9, 1.7),
            (173.0, -76.0, 207.0,  7.0, 11.6, 2.1),
            (188.0, -73.8, 225.0, 12.8, 11.3, 3.1),
            (206.0, -69.8, 246.0, 21.5, 11.0, 5.3),
            (225.0, -63.4, 268.0, 31.7, 10.6, 7.1),
            (246.0, -52.4, 290.0, 41.6, 10.0, 8.4),
            (269.0, -37.0, 310.0, 49.1,  9.1, 7.3),
            (294.0, -16.8, 327.0, 52.0,  7.8, 5.9),
            (319.0,   8.0, 338.0, 47.2,  5.7, 0.0),
        ],
        "last_rib": (330.0, 22.0, 340.0, 40.5, 3.9),
        "tip": (338.3, 33.0, 20.8),
        "secondary_count": 7.0,
        "primary_start": 10,
        "trailing_thickness": 1.85,
        "camber": 5.25,

        # Chord fraction, signed thickness ordinate, surface indicator.
        "section": [
            (0.000,  0.00,  0.00),
            (0.041,  0.63,  1.00),
            (0.205,  1.00,  1.00),
            (0.525,  0.69,  1.00),
            (0.809,  0.33,  1.00),
            (1.000,  0.00,  1.00),
            (1.000,  0.00, -1.00),
            (0.658, -0.43, -1.00),
            (0.225, -0.83, -1.00),
            (0.048, -0.55, -1.00),
        ],
    },

    "feathers": {
        "body_length": 25.5,
        "body_width": 11.3,
        "covert_length": 30.5,
        "covert_width": 13.4,
        "body_bump": 0.00046,
        "wing_bump": 0.00048,
        "secondary_white": -9.0,
    },
}


random.seed(SPECIES["seed"])
PI = math.pi
TAU = 2.0 * PI
MATERIALS = {}


def clamp(x, lo=0.0, hi=1.0):
    return min(hi, max(lo, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def gaussian(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def head_transform(y, z, seated):
    if not seated:
        return y, z
    sy, sz = SPECIES["sitting_head_shift"]
    slope = SPECIES["sitting_head_slope"]
    return y + sy, z + sz + slope * (y - SPECIES["eye"]["y"])


# ---------------------------------------------------------------------
# Mesh builder
# ---------------------------------------------------------------------

class BirdMesh:
    def __init__(self, name, location=(0.0, 0.0, 0.0)):
        self.name = name
        self.location = location
        self.vertices = []
        self.faces = []
        self.flow = []
        self.region = []
        self.anatomy = []
        self.face_space = []
        self.materials = []
        self.detail = []
        self.smooth_faces = []
        self.raw = []

    def vertex(self, p, flow=(0.0, 0.0, 0.0),
               region=(0.0, 0.0, 0.0), anatomy=None, face_space=None):
        index = len(self.vertices)
        self.raw.append((p, flow, region, anatomy, face_space))
        self.vertices.append(tuple(c * 0.000795 for c in p))
        self.flow.append(tuple(flow))
        self.region.append(tuple(region))

        if anatomy is None:
            anatomy = (abs(p[0]), p[1], p[2])
        if face_space is None:
            face_space = anatomy

        self.anatomy.append(tuple(anatomy))
        self.face_space.append(tuple(face_space))
        return index

    def face(self, indices, material, detail=0.2, smooth_face=True):
        self.faces.append(tuple(indices))
        self.materials.append(material)
        self.detail.append(detail)
        self.smooth_faces.append(smooth_face)

    def bridge(self, a, b, material, detail=0.2):
        for j in range(len(a)):
            k = (j + 1) % len(a)
            value = detail(j) if callable(detail) else detail
            self.face((a[j], a[k], b[k], b[j]), material, value)

    def cap(self, ring, pole, material, detail=0.2,
            reverse=False, smooth_face=True):
        for j, v in enumerate(ring):
            w = ring[(j + 1) % len(ring)]
            indices = (pole, w, v) if reverse else (pole, v, w)
            self.face(indices, material, detail, smooth_face)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        slots = []
        for key in self.materials:
            if key not in slots:
                slots.append(key)
                mesh.materials.append(MATERIALS[key])

        for i, poly in enumerate(mesh.polygons):
            poly.material_index = slots.index(self.materials[i])
            poly.use_smooth = self.smooth_faces[i]

        for name, values in (
            ("Flow", self.flow),
            ("Region", self.region),
            ("Anatomy", self.anatomy),
            ("FaceSpace", self.face_space),
        ):
            attr = mesh.attributes.new(name, 'FLOAT_VECTOR', 'POINT')
            for datum, value in zip(attr.data, values):
                datum.vector = value

        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        for datum, value in zip(detail.data, self.detail):
            datum.value = value

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        # Every geometric component is a closed volume, including the
        # buried portions of the eyes, bill, feet and shoulder roots.
        remaining = set(bm.faces)
        while remaining:
            first = remaining.pop()
            island = [first]
            stack = [first]

            while stack:
                face = stack.pop()
                for edge in face.edges:
                    for neighbour in edge.link_faces:
                        if neighbour in remaining:
                            remaining.remove(neighbour)
                            island.append(neighbour)
                            stack.append(neighbour)

            bmesh.ops.recalc_face_normals(bm, faces=island)
            bm.normal_update()

            reference = island[0].verts[0].co.copy()
            volume6 = 0.0

            for face in island:
                verts = list(face.verts)
                a = verts[0].co - reference
                for k in range(1, len(verts) - 1):
                    b = verts[k].co - reference
                    c = verts[k + 1].co - reference
                    volume6 += a.dot(b.cross(c))

            if volume6 < 0.0:
                bmesh.ops.reverse_faces(bm, faces=island)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.location
        return obj


# ---------------------------------------------------------------------
# Shared head, eyes and bill
# ---------------------------------------------------------------------

def head_surface_x(y, z, segments):
    stations = SPECIES["head"]
    a, b = stations[0], stations[1]

    for i in range(len(stations) - 1):
        if stations[i][0] <= y <= stations[i + 1][0]:
            a, b = stations[i], stations[i + 1]
            break

    def section_x(row):
        _, top, bottom, radius = row
        centre = (top + bottom) * 0.5
        height = (top - bottom) * 0.5
        angle = math.acos(clamp((z - centre) / height, -1.0, 1.0))
        step = TAU / segments
        low = math.floor(angle / step) * step
        high = low + step
        z0 = centre + height * math.cos(low)
        z1 = centre + height * math.cos(high)
        t = clamp((z - z0) / (z1 - z0)) if abs(z1 - z0) > 1e-7 else 0.0
        return radius * lerp(math.sin(low), math.sin(high), t)

    t = clamp((y - a[0]) / (b[0] - a[0]))
    return lerp(section_x(a), section_x(b), t)


def make_eyes(builder, seated, segments):
    eye = SPECIES["eye"]
    ey, ez = eye["y"], eye["z"]
    n = eye["segments"]

    for side in (-1.0, 1.0):
        rings = []
        for radius_fraction, offset in ((1.0, -0.22), (0.755, 0.32)):
            ring = []
            for j in range(n):
                a = TAU * j / n
                dy = eye["radius"] * radius_fraction * math.cos(a)
                dz = eye["radius"] * radius_fraction * math.sin(a)
                y, z = ey + dy, ez + dz
                x = head_surface_x(y, z, segments) + offset
                yy, zz = head_transform(y, z, seated)
                ring.append(builder.vertex(
                    (side * x, yy, zz),
                    (radius_fraction, dy, dz),
                    (side, 0.0, 0.0),
                ))
            rings.append(ring)

        yy, zz = head_transform(ey, ez, seated)
        cheek = head_surface_x(ey, ez, segments)

        crown = builder.vertex(
            (side * (cheek + eye["height"]), yy, zz),
            (0.0, 0.0, 0.0),
        )
        back = builder.vertex(
            (side * (cheek - 2.7), yy, zz),
            (1.0, 0.0, 0.0),
        )

        builder.bridge(rings[0], rings[1], "Eye", 1.0)
        builder.cap(rings[1], crown, "Eye", 1.0)
        builder.cap(rings[0], back, "Eye", 1.0, True, False)


def make_bill(builder, seated):
    rings = []
    n = SPECIES["bill_segments"]

    for y, centre, width, upper, lower in SPECIES["bill"]:
        ring = []
        for j in range(n):
            a = TAU * j / n
            ca, sa = math.cos(a), math.sin(a)
            h = upper if ca >= 0.0 else lower
            z = centre + ca * h
            x = width * sa * (1.0 - 0.075 * ca)
            yy, zz = head_transform(y, z, seated)
            length = y - SPECIES["bill_tip"][0]

            ring.append(builder.vertex(
                (x, yy, zz),
                (length, z - centre, abs(sa)),
                (upper, lower, ca),
            ))
        rings.append(ring)

    def make_pole(coords, length):
        y, z = head_transform(coords[0], coords[1], seated)
        return builder.vertex((0.0, y, z), (length, 0.0, 0.0))

    tip = make_pole(SPECIES["bill_tip"], 0.0)
    back = make_pole(SPECIES["bill_back"], 52.0)
    builder.cap(rings[0], tip, "Bill", 0.45, True)

    for a, b in zip(rings, rings[1:]):
        builder.bridge(a, b, "Bill", 0.45)

    builder.cap(rings[-1], back, "Bill", 0.45)


def make_feet(builder):
    data = SPECIES["feet"]

    for side in (-1.0, 1.0):
        rings = []
        for index, (cx, y, cz, width, depth) in enumerate(data["profile"]):
            ring = []
            for j in range(8):
                a = TAU * j / 8.0
                sa, ca = math.sin(a), math.cos(a)
                x = cx + width * sa
                yy = y
                if index == 2:
                    yy += 2.5 * abs(sa) - 1.4 * abs(ca)
                z = cz + depth * ca - 0.45 * abs(sa)
                ring.append(builder.vertex(
                    (side * x, yy, z),
                    (yy, sa * width, ca),
                ))
            rings.append(ring)

        px, py, pz = data["pole"]
        tx, ty, tz = data["tip"]
        front = builder.vertex((side * px, py, pz), (py, 0.0, 0.0))
        rear = builder.vertex((side * tx, ty, tz), (ty, 0.0, 0.0))

        builder.cap(rings[0], front, "Foot", reverse=True)
        for a, b in zip(rings, rings[1:]):
            builder.bridge(a, b, "Foot")
        builder.cap(rings[-1], rear, "Foot")


# ---------------------------------------------------------------------
# Continuous body surfaces
# ---------------------------------------------------------------------

def body_sections(seated):
    sections = []

    for y, dorsal, ventral, width in SPECIES["head"]:
        dy, dz = head_transform(y, dorsal, seated)
        vy, vz = head_transform(y, ventral, seated)
        sections.append((dy, dz, vy, vz, width, 224.0))

    if seated:
        sections.extend(SPECIES["sitting_profile"])
    else:
        for y, dorsal, ventral, width, boundary in SPECIES["flight_profile"]:
            sections.append((y, dorsal, y, ventral, width, boundary))

    return sections


def close_tail(builder, ring):
    n = len(ring)
    quarter = n // 4
    upper = [ring[j % n] for j in range(-quarter, quarter + 1)]
    lower = [
        ring[(n // 2 - j) % n]
        for j in range(-quarter, quarter + 1)
    ]

    for j in range(len(upper) - 1):
        a, b = upper[j], upper[j + 1]
        c, d = lower[j + 1], lower[j]
        if a == d:
            builder.face((a, b, c), "Body")
        elif b == c:
            builder.face((a, b, d), "Body")
        else:
            builder.face((a, b, c, d), "Body")


# Row of the sitting profile, upper edge (degrees from the back), lower edge (degrees above the white), lift.
FOLDED_WING = [
    (12.6, 44, 22.0, 1.0), (13.4, 34, 12.0, 2.4), (14.6, 27, 5.0, 3.6), (16.4, 22, 2.2, 4.3), (18.6, 19, 1.6, 4.6),
    (21.0, 17, 1.6, 4.6), (23.0, 16, 1.6, 4.5), (25.0, 15, 1.8, 4.3), (26.8, 14, 3.0, 4.0), (28.4, 13, 7.0, 3.6),
    (30.0, 12, 15.0, 3.2), (31.4, 11, 26.0, 2.9), (32.8, 10, 42.0, 2.6), (33.5, 9, 56.0, 2.2),
]


def folded_wing(builder, rings, sections, first, side):
    """A closed shell that hugs the back, so that the folded wing has a real edge and tip."""
    def on_ring(k, angle):
        ring, boundary = rings[k], sections[k][5]
        n = len(ring)
        half = [builder.raw[ring[(side * j) % n]] for j in range(n // 2 + 1)]
        angles = [v[1][2] / 0.82 + boundary for v in half]
        j = max(i for i in range(len(half) - 1) if i == 0 or angles[i] <= angle)
        f = clamp((angle - angles[j]) / max(1e-6, angles[j + 1] - angles[j]))
        return [tuple(lerp(p, q, f) for p, q in zip(u, v)) for u, v in zip(half[j], half[j + 1])]

    def skin(t, angle):
        k = min(int(t), len(rings) - 2)
        a, b = on_ring(k, angle), on_ring(k + 1, angle)
        return [tuple(lerp(p, q, t - k) for p, q in zip(u, v)) for u, v in zip(a, b)]

    shell = []
    for row, high, above, lift in FOLDED_WING:
        t = first + row
        low = lerp(sections[int(t)][5], sections[int(t) + 1][5], t - int(t)) - above
        ring = []
        for along, height in ((0.0, -.35), (.05, .62), (.24, 1.0), (.50, 1.06), (.76, 1.0), (.95, .72),
                              (1.0, -.10), (.62, -.55), (.28, -.55)):
            angle = lerp(high, low, along)
            p, flow, region, anatomy, face_space = skin(t, angle)
            V = mathutils.Vector
            normal = (V(skin(t, angle + 4)[0]) - V(skin(t, angle - 4)[0])).cross(V(skin(t + .4, angle)[0]) - V(p)).normalized()
            if normal.x * side < 0:
                normal = -normal
            q = V(p) + normal * lift * height
            ring.append(builder.vertex(tuple(q), flow, (0.0, 0.0, 1.0), (abs(q.x), q.y, q.z), face_space))
        shell.append(ring)
    for a, b in zip(shell, shell[1:]):
        builder.bridge(a, b, "Body")
    builder.face(shell[0], "Body")
    builder.face(shell[-1], "Body")


def make_body_surface(builder, seated):
    sections = body_sections(seated)
    n = SPECIES["sitting_segments" if seated else "flight_segments"]
    tail = SPECIES["sitting_tail" if seated else "flight_tail"]
    shoulder = SPECIES["shoulder_feather"]
    folded = SPECIES["fold"]
    head_count = len(SPECIES["head"])
    rings = []

    py, pz = head_transform(*SPECIES["head_pole"], seated)
    pole = builder.vertex(
        (0.0, py, pz),
        (0.0, 0.0, -170.0),
        (1.0, 0.0, 0.0),
        (0.0, py, pz),
        (0.0, SPECIES["head_pole"][0], SPECIES["head_pole"][1]),
    )

    distance = 0.0
    head_distance = 0.0
    previous = (py, pz, py, pz, 0.0, 224.0)

    for i, row in enumerate(sections):
        dy, dz, vy, vz, width, boundary = row
        dorsal_step = math.hypot(dy - previous[0], dz - previous[1])
        ventral_step = math.hypot(vy - previous[2], vz - previous[3])
        distance += 0.5 * (dorsal_step + ventral_step)
        previous = row
        ring = []

        for j in range(n):
            original_angle = TAU * j / n
            ca0, sa0 = math.cos(original_angle), math.sin(original_angle)
            angle = math.degrees(math.acos(clamp(ca0, -1.0, 1.0)))
            side = 1.0 if sa0 >= 0.0 else -1.0

            # Concentrate some of the sitting mesh's existing vertices
            # around the folded secondary edge and flank transition.
            if seated and i >= head_count:
                centre_y = (dy + vy) * 0.5
                fold_support = (
                    smooth(-100.0, -59.0, centre_y)
                    * (1.0 - smooth(100.0, 149.0, centre_y))
                )
                target_angle = angle
                if abs(angle - 60.0) < 0.01:
                    target_angle = boundary - 17.0
                elif abs(angle - 75.0) < 0.01:
                    target_angle = boundary - 4.2
                elif abs(angle - 90.0) < 0.01:
                    target_angle = boundary + 5.7
                elif abs(angle - 105.0) < 0.01:
                    target_angle = boundary + 22.0

                angle = lerp(
                    angle,
                    clamp(target_angle, angle - 9.0, angle + 9.0),
                    fold_support,
                )

            a = math.radians(angle)
            ca = math.cos(a)
            sa = math.sin(a) * side

            if j == 0 or j == n // 2:
                sa = 0.0

            t = 0.5 + 0.5 * ca
            y = lerp(vy, dy, t)
            z = lerp(vz, dz, t)
            x = width * sa
            fold_amount = 0.0

            if seated:
                if i >= head_count:
                    fold_amount = (
                        smooth(folded["start"], folded["full"], y)
                        * (1.0 - smooth(
                            folded["end_start"], folded["end"], y
                        ))
                        * smooth(8.0, 41.0, angle)
                        * (1.0 - smooth(91.0, 118.0, angle))
                    )

                    pad = (
                        gaussian(
                            angle,
                            boundary - folded["centre"],
                            folded["spread"],
                        )
                        * fold_amount
                    )
                    edge_pad = (
                        gaussian(angle, boundary - 5.5, 7.2)
                        * fold_amount
                    )
                    flank_recess = (
                        gaussian(angle, boundary + 8.5, 8.7)
                        * fold_amount
                    )

                    x += sa * (
                        folded["swelling"] * pad
                        + 1.05 * edge_pad
                        - 0.64 * flank_recess
                    )
                    z += (
                        1.55 * pad * ca
                        + 0.54 * edge_pad
                        - 0.33 * flank_recess
                    )

                    folded_tip = (
                        smooth(76.0, 119.0, y)
                        * (1.0 - smooth(146.0, 173.0, y))
                    )
                    x += (
                        1.5 * sa * folded_tip
                        * gaussian(angle, 56.0, 25.0)
                    )
            else:
                pad = (
                    gaussian(
                        y, shoulder["centre_y"], shoulder["length"]
                    )
                    * gaussian(
                        angle, shoulder["angle"], shoulder["spread"]
                    )
                )
                x += shoulder["width"] * sa * pad
                z += shoulder["height"] * abs(sa) * pad

            # Rounded, shallowly divided rectrices.
            end_weight = smooth(tail["start"], tail["tip"], y)
            if end_weight > 0.0:
                sector = abs(math.asin(clamp(sa, -1.0, 1.0))) / (PI * 0.5)
                count = n // 4
                notch = 0.5 - 0.5 * math.cos(PI * sector * count)
                lateral = lerp(abs(sa), sector, 0.34 * end_weight)
                x = lerp(
                    x, side * width * lateral,
                    end_weight * end_weight
                )
                rounding = tail["rounding"] * lateral ** 2.35
                y -= end_weight ** 3 * (
                    rounding + tail["notch"] * notch
                )
                z += end_weight * 0.38 * (1.0 - sa * sa)

            if i < head_count:
                face_y = SPECIES["head"][i][0]
                face_z = z
                if seated:
                    face_z -= SPECIES["sitting_head_shift"][1]
                    face_z -= SPECIES["sitting_head_slope"] * (
                        face_y - SPECIES["eye"]["y"]
                    )
            else:
                face_y = -119.0 + distance - head_distance
                if seated:
                    face_z = (
                        z - SPECIES["sitting_head_shift"][1]
                        - SPECIES["sitting_head_slope"]
                        * (face_y - SPECIES["eye"]["y"])
                    )
                else:
                    face_z = z

            head_amount = 1.0 - smooth(45.0, 91.0, distance)
            tail_amount = smooth(
                tail["start"] - 20.0,
                tail["start"] + 13.0,
                y,
            )

            # Feather flow follows the dorsal and ventral section paths.
            # The transverse coordinate narrows naturally on the head.
            transverse = angle * 0.805
            transverse += (
                sa * 2.15
                + math.sin(2.0 * a) * side * 0.74
            )
            border = (angle - boundary) * 0.82

            if i < head_count:
                border = min(border, -18.0)

            flow_distance = distance
            flow_distance += (
                3.0 * math.sin(a) ** 2
                * smooth(58.0, 140.0, distance)
            )

            ring.append(builder.vertex(
                (x, y, z),
                (flow_distance, transverse, border),
                (head_amount, tail_amount, fold_amount),
                (abs(x), y, z),
                (abs(x), face_y, face_z),
            ))

        rings.append(ring)
        if i == head_count - 1:
            head_distance = distance

    builder.cap(rings[0], pole, "Body", 0.45, True)

    for i in range(len(rings) - 1):
        def face_detail(j, index=i):
            a = TAU * (j + 0.5) / n
            angle = math.degrees(
                math.acos(clamp(math.cos(a), -1.0, 1.0))
            )
            if index < head_count - 1:
                y0 = SPECIES["head"][index][0]
                y1 = SPECIES["head"][index + 1][0]
                if -163.0 <= (y0 + y1) * 0.5 <= -124.0:
                    if 32.0 <= angle <= 142.0:
                        return 0.45
            return 0.2

        builder.bridge(rings[i], rings[i + 1], "Body", face_detail)

    close_tail(builder, rings[-1])
    if seated:
        for side in (1, -1):
            folded_wing(builder, rings, sections, head_count, side)


def body():
    builder = BirdMesh(SPECIES["name"])
    make_body_surface(builder, False)
    make_bill(builder, False)
    make_eyes(builder, False, SPECIES["flight_segments"])
    make_feet(builder)
    return builder.finish()


def sitting():
    builder = BirdMesh("Move_Sitting", SPECIES["sitting_origin"])
    make_body_surface(builder, True)
    make_bill(builder, True)
    make_eyes(builder, True, SPECIES["sitting_segments"])
    obj = builder.finish()
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------
# Closed, articulated wings
# ---------------------------------------------------------------------

def wing_stations():
    data = SPECIES["wing"]
    stations = []

    for i, row in enumerate(data["root"]):
        stations.append((*row, 0.0, -3.0 + i))

    outline = data["outline"]
    stations.append((*outline[0], 0.0))

    for i, (a, b) in enumerate(zip(outline, outline[1:])):
        if i < data["primary_start"]:
            fractions = (0.50, 1.0)
        elif i < 13:
            fractions = (0.32, 0.73, 1.0)
        else:
            fractions = (0.22, 0.52, 0.81, 1.0)

        for t in fractions:
            vals = [lerp(a[k], b[k], t) for k in range(5)]
            if t == 1.0:
                retreat = b[5]
            elif i < data["primary_start"]:
                retreat = 0.0
            else:
                # Each primary has a broad, asymmetric rounded end.
                # A shallow indentation reveals the adjacent vane.
                retreat = 0.0
                if t < 0.35:
                    retreat = a[5] * (0.19 if t < 0.25 else 0.085)
                elif t > 0.78:
                    retreat = b[5] * 0.11

            if i >= data["primary_start"] and t != 1.0:
                bulge = math.sin(PI * t)
                vals[1] -= 0.34 * bulge
                vals[2] += 0.65 * bulge
                vals[3] += (0.64 + (i - 10) * 0.095) * bulge

            stations.append((*vals, retreat, i + t))

    stations.append((*data["last_rib"], 0.0, 16.64))
    return stations


def wing(side):
    side = 1 if side > 0 else -1
    name = "Move_LeftWing" if side == 1 else "Move_RightWing"
    data = SPECIES["wing"]
    sx, sy, sz = SPECIES["shoulder"]
    origin = (side * sx * 0.000795, sy * 0.000795, sz * 0.000795)
    builder = BirdMesh(name, origin)
    rings = []

    def local(x, y, z):
        return (side * (x - sx), y - sy, z - sz)

    for lx, ly, tx, ty, thickness, retreat, tract in wing_stations():
        dx, dy = tx - lx, ty - ly
        chord = math.hypot(dx, dy)
        tip_fraction = smooth(258.0, 340.0, lx)
        root_fraction = 1.0 - smooth(20.0, 62.0, lx)
        ring = []

        for v, ordinate, face_side in data["section"]:
            cut = retreat * smooth(0.78, 1.0, v)
            actual_v = v - cut / chord
            x = lx + dx * actual_v
            y = ly + dy * actual_v

            centre = (
                sz - 0.75 * smooth(70.0, 210.0, x)
                - 0.45 * tip_fraction
                + 0.45 * math.sin(
                    clamp((x - 45.0) / 295.0) * PI
                )
            )

            camber = (
                data["camber"]
                * (1.0 - 0.58 * tip_fraction)
                * (1.0 - 0.32 * root_fraction)
                * max(0.0, math.sin(PI * actual_v)) ** 1.1
            )
            incidence = (
                (0.31 - actual_v)
                * (4.1 - 1.75 * tip_fraction)
                * (1.0 - 0.55 * root_fraction)
            )
            z = centre + camber + incidence

            if v == 1.0:
                edge_depth = min(
                    data["trailing_thickness"],
                    thickness * 0.37,
                )
                z += face_side * edge_depth * 0.5
                z += (
                    0.37 * smooth(9.0, 13.0, tract)
                    * math.sin(tract * TAU + 0.55)
                )
            else:
                z += ordinate * thickness * 0.5

            run = actual_v * chord
            remaining = max(0.0, chord - retreat - run)

            ring.append(builder.vertex(
                local(x, y, z),
                (tract, actual_v, x),
                (run, remaining, face_side),
                (x, y, z),
            ))

        rings.append(ring)

    rx, ry, rz = data["root_pole"]
    root = builder.vertex(
        local(rx, ry, rz),
        (-3.9, 0.48, rx),
        (6.0, 6.0, 0.0),
        (rx, ry, rz),
    )

    tipx, tipy, tipz = data["tip"]
    tip = builder.vertex(
        local(tipx, tipy, tipz),
        (17.0, 0.42, tipx),
        (4.0, 1.2, 0.0),
        (tipx, tipy, tipz),
    )

    builder.cap(rings[0], root, "Wing", reverse=True)
    for a, b in zip(rings, rings[1:]):
        builder.bridge(a, b, "Wing")
    builder.cap(rings[-1], tip, "Wing")

    return builder.finish()


# ---------------------------------------------------------------------
# Principled material graph helpers
# ---------------------------------------------------------------------

def srgb_channel(value):
    c = value / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def colour(key):
    return tuple(
        srgb_channel(v) for v in SPECIES["colours"][key]
    ) + (1.0,)


class Field:
    def __init__(self, graph, socket):
        self.g = graph
        self.s = socket

    def __add__(self, other):
        return self.g.math('ADD', self, other)

    def __radd__(self, other):
        return self.g.math('ADD', other, self)

    def __sub__(self, other):
        return self.g.math('SUBTRACT', self, other)

    def __rsub__(self, other):
        return self.g.math('SUBTRACT', other, self)

    def __mul__(self, other):
        return self.g.math('MULTIPLY', self, other)

    def __rmul__(self, other):
        return self.g.math('MULTIPLY', other, self)

    def __truediv__(self, other):
        if isinstance(other, (int, float)):
            return self * (1.0 / other)
        return self.g.math('DIVIDE', self, other)

    def __neg__(self):
        return self * -1.0

    def __abs__(self):
        return self.g.math('ABSOLUTE', self)


class ShaderGraph:
    def __init__(self, key):
        self.mat = bpy.data.materials.new(SPECIES["name"] + "_" + key)
        self.mat.use_nodes = True
        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()
        self.count = 0
        self.attributes = {}

        self.output = self.nodes.new("ShaderNodeOutputMaterial")
        self.output.location = (940, 40)

        self.bsdf = self.nodes.new("ShaderNodeBsdfPrincipled")
        self.bsdf.location = (610, 40)
        self.bsdf.inputs["Metallic"].default_value = 0.0

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"],
        )

    def node(self, kind, label=""):
        node = self.nodes.new(kind)
        if label:
            node.label = label

        index = self.count
        node.location = (
            -4700.0 + (index % 18) * 260.0,
            1500.0 - (index // 18) * 330.0,
        )
        self.count += 1
        return node

    def assign(self, socket, value):
        if isinstance(value, Field):
            self.links.new(value.s, socket)
        elif isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, *args):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        for i, arg in enumerate(args):
            self.assign(n.inputs[i], arg)
        return Field(self, n.outputs[0])

    def floor(self, x):
        return self.math('FLOOR', x)

    def fract(self, x):
        return self.math('FRACT', x)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def power(self, x, p):
        return self.math('POWER', x, p)

    def saturate(self, x):
        return self.minimum(1.0, self.maximum(0.0, x))

    def step(self, a, b, x):
        node = self.node("ShaderNodeMapRange")
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHERSTEP'
        node.clamp = True

        self.assign(node.inputs["Value"], x)
        self.assign(node.inputs["From Min"], a)
        self.assign(node.inputs["From Max"], b)
        node.inputs["To Min"].default_value = 0.0
        node.inputs["To Max"].default_value = 1.0

        return Field(self, node.outputs["Result"])

    def band(self, x, centre, inner, outer):
        return 1.0 - self.step(inner, outer, abs(x - centre))

    def vector(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")
        for i, val in enumerate((x, y, z)):
            self.assign(node.inputs[i], val)
        return node.outputs[0]

    def attr(self, name):
        if name in self.attributes:
            return self.attributes[name]

        node = self.node("ShaderNodeAttribute", name)
        node.attribute_type = 'GEOMETRY'
        node.attribute_name = name

        sep = self.node("ShaderNodeSeparateXYZ")
        self.links.new(node.outputs["Vector"], sep.inputs["Vector"])
        result = tuple(Field(self, sep.outputs[i]) for i in range(3))
        self.attributes[name] = result
        return result

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.53):
        node = self.node("ShaderNodeTexNoise")
        node.noise_dimensions = '3D'
        self.links.new(
            self.vector(x, y, z),
            node.inputs["Vector"],
        )
        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness

        return Field(self, node.outputs["Fac"])

    def mix(self, factor, a, b):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MIX'
        node.use_clamp = False
        self.assign(node.inputs[0], factor)
        self.assign(node.inputs[1], a)
        self.assign(node.inputs[2], b)
        return node.outputs[0]

    def finish(self, base, roughness, height=None,
               distance=0.0002, strength=0.32):
        self.assign(self.bsdf.inputs["Base Color"], base)
        self.assign(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump", "Feather relief")
            bump.location = (330, -260)
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.assign(bump.inputs["Height"], height)

            self.links.new(
                bump.outputs["Normal"],
                self.bsdf.inputs["Normal"],
            )

        return self.mat


# ---------------------------------------------------------------------
# Irregular feather courses
# ---------------------------------------------------------------------

def feather_field(g, along, across, length, width, seed):
    broad = g.noise(
        along / 46.0, across / 34.0, seed, 2.0
    )
    warp = g.noise(
        along / 25.0, across / 21.0, seed + 5.2, 2.2
    )
    drift = g.noise(
        along / 43.0, across / 17.0, seed + 11.8, 1.8
    )
    breakup = g.noise(
        along / 16.0, across / 11.0, seed + 22.0, 1.5
    )

    u = (
        along / length
        + (broad - 0.5) * 0.94
        + (warp - 0.5) * 0.38
    )
    v = (
        across / width
        + (drift - 0.5) * 0.89
        + (broad - 0.5) * 0.43
        + (breakup - 0.5) * 0.16
    )

    lip = None
    shadow = None
    tone_sum = None
    weight_sum = None

    for j in range(2):
        phase = 0.5 * j
        course = g.floor(u - phase + 0.48)
        transverse = v + phase + course * 0.183

        cell = g.floor(transverse)
        local = g.fract(transverse) * 2.0 - 1.0
        side = abs(local)

        individual = g.noise(
            cell * 3.27 + 0.31,
            course * 3.71 + 0.13,
            seed + j * 9.6,
            0.0,
        )
        individual_width = g.noise(
            cell * 2.19 + 2.3,
            course * 4.31 + 1.9,
            seed + j * 12.7 + 6.2,
            0.0,
        )

        curvature = (
            0.20 + (individual_width - 0.5) * 0.16
        )
        arc = curvature * g.power(side, 2.35)
        edge = (
            u - course - phase
            + arc
            + (individual - 0.5) * 0.29
            + (breakup - 0.5) * 0.042
        )

        fade = 1.0 - g.step(0.50, 1.0, side)
        edge_strength = (
            0.41 + 0.59 * individual_width
        ) * fade

        edge_light = (
            g.band(edge, -0.038, 0.015, 0.083)
            * edge_strength
        )
        edge_shadow = (
            g.step(-0.018, 0.035, edge)
            * (1.0 - g.step(0.052, 0.155, edge))
            * edge_strength
        )

        coverage = (
            g.step(-0.47, -0.29, edge)
            * (1.0 - g.step(-0.035, 0.081, edge))
            * (0.14 + 0.86 * fade)
        )

        if lip is None:
            lip = edge_light
            shadow = edge_shadow
            tone_sum = individual * coverage
            weight_sum = coverage
        else:
            lip = g.maximum(lip, edge_light)
            shadow = g.maximum(shadow, edge_shadow)
            tone_sum = tone_sum + individual * coverage
            weight_sum = weight_sum + coverage

    variation = (tone_sum + 0.09) / (weight_sum + 0.18)

    # Anisotropic barb bundles run with the feather flow.
    fibre = g.noise(
        along / 14.6,
        across / 2.85 + (warp - 0.5) * 0.72,
        seed + 28.0,
        1.6,
        0.47,
    )

    tone = g.saturate(
        0.47
        + (variation - 0.5) * 0.91
        + (broad - 0.5) * 0.61
        + (fibre - 0.5) * 0.45
    )

    height = (
        0.42 + tone * 0.18
        + lip * 0.18
        - shadow * 0.27
        + (fibre - 0.5) * 0.19
    )

    return tone, lip, shadow, fibre, height, warp


# ---------------------------------------------------------------------
# Body, face, flank, folded wing and tail material
# ---------------------------------------------------------------------

def body_feather_material():
    g = ShaderGraph("Body")
    feathers = SPECIES["feathers"]
    fold = SPECIES["fold"]
    eye = SPECIES["eye"]

    s, cross, border = g.attr("Flow")
    head, tail, folded = g.attr("Region")
    x, y, z = g.attr("Anatomy")
    face_x, face_y, face_z = g.attr("FaceSpace")

    across = cross * (1.0 - head * 0.36)

    tone, lip, shadow, fibre, relief, warp = feather_field(
        g,
        s,
        across,
        feathers["body_length"],
        feathers["body_width"],
        2.27,
    )

    mantle = g.mix(
        tone, colour("feather_low"), colour("feather_mid")
    )
    mantle = g.mix(0.28, mantle, colour("mantle"))
    mantle = g.mix(
        lip * 0.44, mantle, colour("feather_edge")
    )
    mantle = g.mix(
        shadow * 0.52, mantle, colour("dark")
    )

    face_grain = g.noise(
        s / 12.7, across / 2.92, 9.18, 1.8
    )
    face_light = g.noise(
        s / 30.0, across / 18.0, 4.87, 1.4
    )

    face_tone = g.saturate(
        0.49
        + (face_grain - 0.5) * 0.46
        + (face_light - 0.5) * 0.58
    )

    warm_face = g.mix(
        face_tone, colour("chocolate"), colour("face")
    )
    face_throat = g.step(85.0, 131.0, cross)
    warm_face = g.mix(
        face_throat * 0.57, warm_face, colour("throat")
    )
    dark = g.mix(head, mantle, warm_face)

    # Subtle, unmodelled postocular feather furrow.
    eye_distance = face_y - eye["y"]
    furrow_height = (
        eye["z"]
        - eye["furrow_drop"] * eye_distance / eye["furrow_length"]
        + (face_grain - 0.5) * 0.68
    )
    furrow = (
        g.step(1.8, 5.8, eye_distance)
        * (1.0 - g.step(
            23.0, eye["furrow_length"], eye_distance
        ))
        * g.band(face_z, furrow_height, 0.42, 2.06)
        * g.step(11.0, 17.0, face_x)
        * head
    )

    dark = g.mix(furrow * 0.10, dark, colour("dark"))

    # Rectrices.
    tail_phase = cross / 15.8 + (warp - 0.5) * 0.14
    tail_vane = g.fract(tail_phase)
    tail_shadow = 1.0 - g.step(0.018, 0.16, tail_vane)
    tail_shaft = g.band(tail_vane, 0.52, 0.014, 0.094)

    tail_colour = g.mix(
        fibre, colour("feather_low"), colour("chocolate")
    )
    tail_colour = g.mix(
        tail_shadow * 0.36, tail_colour, colour("dark")
    )
    tail_colour = g.mix(
        tail_shaft * 0.21, tail_colour, colour("shaft")
    )
    dark = g.mix(tail, dark, tail_colour)

    # The folded vanes use true longitudinal and vertical coordinates.
    fold_across = (
        -z + y * 0.068
        + 0.00055 * (y - 49.0) * (y - 49.0)
    )
    fold_run = y + 0.18 * fold_across

    ft, fl, fs, ff, fh, fw = feather_field(
        g,
        fold_run,
        fold_across,
        feathers["covert_length"] * 1.13,
        feathers["covert_width"] * 0.87,
        19.24,
    )

    fold_colour = g.mix(
        ft, colour("feather_low"), colour("feather_mid")
    )
    fold_colour = g.mix(
        fl * 0.46, fold_colour, colour("feather_edge")
    )
    fold_colour = g.mix(
        fs * 0.52, fold_colour, colour("dark")
    )

    primary_amount = g.step(34.0, 121.0, y)
    folded_phase = (
        fold_across / 9.1
        + (fw - 0.5) * 0.15
        + 0.0011 * y
    )
    folded_vane = g.fract(folded_phase)
    folded_shade = 1.0 - g.step(0.0, 0.19, folded_vane)
    folded_shaft = g.band(folded_vane, 0.49, 0.024, 0.114)

    folded_primary = g.mix(
        ff, colour("feather_low"), colour("chocolate")
    )
    folded_primary = g.mix(
        folded_shade * 0.58,
        folded_primary,
        colour("dark"),
    )
    folded_primary = g.mix(
        folded_shaft * 0.34,
        folded_primary,
        colour("shaft"),
    )

    fold_colour = g.mix(
        primary_amount, fold_colour, folded_primary
    )
    fold_mask = folded * (1.0 - tail)
    dark = g.mix(fold_mask, dark, fold_colour)

    # The white margin sits within the folded secondary tract.
    stripe_centre = (
        -5.8
        - 0.054 * (y - 6.0)
        + 0.00028 * (y - 48.0) * (y - 48.0)
        + (fw - 0.5) * 1.42
    )
    along = (y - 14.0) / 50.0
    down = (z - 38.0 + y * 0.10) / 12.5
    # Coverts overlap the patch from the front and its rear breaks into feather
    # tips (tips: noise stretched along the feathers), so it is not a clean oval.
    tips = g.noise(fold_run * 0.055, fold_across * 0.42, 71.0, 3.0)
    along = along * (1.0 + 0.22 * g.step(-0.6, 0.6, along))
    down = down + 0.20 * along
    rim = along * along + down * down + (fw - 0.5) * 0.9 + (fl - fs) * 0.30 + (tips - 0.5) * 0.8
    stripe = (1.0 - g.step(0.86, 1.10, rim)) * fold_mask
    patch_tone = g.saturate(0.80 + (ft - 0.5) * 0.34 - fs * 0.16 + (ff - 0.5) * 0.24)
    dark = g.mix(stripe * 0.97, dark, g.mix(patch_tone, colour("white_low"), colour("white")))

    # The breast boundary moves up into a narrow central throat point.
    boundary_noise = g.noise(
        s / 14.8, cross / 9.7, 7.75, 1.6
    )
    edge = (
        border
        + (boundary_noise - 0.5) * 3.3
        + (warp - 0.5) * 1.55
        + (lip - shadow) * 0.48
    )
    white_mask = 0.0 * edge

    silk = g.noise(
        s / 19.4,
        across / 3.44 + (warp - 0.5) * 0.62,
        42.0,
        1.8,
    )
    white_tone = g.saturate(
        0.79
        + (silk - 0.5) * 0.35
        + (tone - 0.5) * 0.21
        - shadow * 0.09
        + lip * 0.03
    )
    white = g.mix(
        white_tone, colour("white_low"), colour("white")
    )

    flank_zone = (
        g.step(2.0, 8.0, edge)
        * (1.0 - g.step(13.0, 37.0, edge))
        * g.step(69.0, 119.0, s)
        * (1.0 - tail)
    )
    streak = g.noise(
        s / 36.0,
        cross / 5.4 + (warp - 0.5) * 0.42,
        16.6,
        1.75,
    )
    streak = g.step(0.534, 0.756, streak) * flank_zone
    white = g.mix(streak * 0.35, white, colour("flank"))

    base = g.mix(white_mask, dark, white)

    height = (
        relief * (1.0 - head)
        + (0.41 + face_grain * 0.13) * head
    )
    height = (
        height * (1.0 - fold_mask)
        + (fh - folded_shade * primary_amount * 0.14) * fold_mask
    )
    height = (
        height * (1.0 - white_mask)
        + (0.44 + silk * 0.095 + relief * 0.11) * white_mask
    )

    roughness = g.saturate(
        0.79
        + (fibre - 0.5) * 0.13
        + white_mask * 0.037
        - head * 0.025
    )

    return g.finish(
        base, roughness, height,
        feathers["body_bump"], 0.32,
    )


# ---------------------------------------------------------------------
# Wing material
# ---------------------------------------------------------------------

def wing_feather_material():
    g = ShaderGraph("Wing")
    feathers = SPECIES["feathers"]
    data = SPECIES["wing"]

    tract, chord, span = g.attr("Flow")
    run, remaining, side = g.attr("Region")

    underside = 1.0 - g.step(-0.54, 0.02, side)
    outboard = g.step(6.5, 15.9, tract)

    covert_across = (
        span * 0.97 - run * 0.14
        + 0.0011 * (span - 155.0) * (span - 155.0)
    )
    covert_along = run + 0.021 * span

    tone, lip, shadow, fibre, relief, warp = feather_field(
        g,
        covert_along,
        covert_across,
        feathers["covert_length"],
        feathers["covert_width"],
        5.16,
    )

    covert = g.mix(
        tone, colour("feather_low"), colour("feather_mid")
    )
    covert = g.mix(0.23, covert, colour("chocolate"))
    covert = g.mix(
        lip * 0.44, covert, colour("feather_edge")
    )
    covert = g.mix(
        shadow * 0.50, covert, colour("dark")
    )

    fan_drift = g.noise(
        tract / 2.65, run / 45.0, 15.4, 1.4
    )
    fan = (
        tract
        + (fan_drift - 0.5) * 0.085
        + (1.0 - chord) * (0.19 + 0.16 * outboard)
    )
    vane = g.fract(fan)
    vane_index = g.floor(fan)
    vane_tone = g.noise(vane_index * 3.17, 6.8, 3.1, 0.0)
    broad = g.noise(tract / 4.2, run / 55.0, 14.8, 1.5)

    barb = g.noise(
        fan * 6.2,
        run / 9.1 + abs(vane - 0.48) * 1.26,
        13.6,
        1.45,
        0.47,
    )

    shaft_position = (
        0.45
        + (1.0 - chord) * 0.074
        + (vane_tone - 0.5) * 0.054
    )
    shaft = (
        g.band(vane, shaft_position, 0.014, 0.083)
        * g.step(0.26, 0.57, chord)
        * (1.0 - g.step(0.89, 1.0, chord) * 0.77)
    )
    vane_shadow = (
        (1.0 - g.step(0.012, 0.182, vane))
        * g.step(0.23, 0.53, chord)
    )
    vane_lip = (
        g.step(0.85, 0.985, vane)
        * g.step(0.36, 0.57, chord)
    )

    flight_tone = g.saturate(
        0.45
        + (vane_tone - 0.5) * 0.76
        + (barb - 0.5) * 0.39
        + (broad - 0.5) * 0.48
    )
    flight = g.mix(
        flight_tone, colour("feather_low"), colour("feather_mid")
    )
    flight = g.mix(
        vane_shadow * 0.52, flight, colour("dark")
    )
    flight = g.mix(
        vane_lip * 0.17, flight, colour("feather_edge")
    )
    flight = g.mix(
        shaft * 0.29, flight, colour("shaft")
    )

    under_flight = g.mix(
        flight_tone, colour("under_low"), colour("under_high")
    )
    under_flight = g.mix(
        vane_shadow * 0.40,
        under_flight,
        colour("under_low"),
    )
    under_flight = g.mix(
        shaft * 0.30,
        under_flight,
        colour("under_high"),
    )

    covert_edge = (
        0.565 - outboard * 0.285
        + (warp - 0.5) * 0.084
        + (lip - shadow) * 0.024
    )
    outer_flight = g.step(
        -0.028, 0.029, chord - covert_edge
    )
    upper = g.mix(outer_flight, covert, flight)
    along = (span - 128.0) / 66.0
    down = (chord - 0.335) / 0.235
    rim = along * along + down * down + (warp - 0.5) * 0.50 + (lip - shadow) * 0.15
    patch = 1.0 - g.step(0.84, 1.10, rim)
    patch_tone = g.saturate(0.80 + (tone - 0.5) * 0.34 - shadow * 0.18 + (fibre - 0.5) * 0.24)
    upper = g.mix(patch * 0.97, upper, g.mix(patch_tone, colour("white_low"), colour("white")))

    white_covert_tone = g.saturate(
        0.76
        + (tone - 0.5) * 0.31
        + (fibre - 0.5) * 0.32
        - shadow * 0.14
    )
    white_covert = g.mix(
        white_covert_tone, colour("white_low"), colour("white")
    )

    axilla = (
        (1.0 - g.step(53.0, 117.0, span))
        * g.step(0.06, 0.29, chord)
        * (1.0 - g.step(0.62, 0.89, chord))
    )
    smudge = g.noise(span / 13.7, run / 22.0, 24.0, 2.3)

    white_covert = g.mix(
        axilla * g.step(0.32, 0.73, smudge) * 0.20,
        white_covert,
        colour("flank"),
    )

    under_edge = (
        0.62 - outboard * 0.31
        + (warp - 0.5) * 0.10
        + (lip - shadow) * 0.021
    )
    under_flight_mask = g.step(
        -0.028, 0.028, chord - under_edge
    )
    lower = g.mix(
        under_flight_mask, white_covert, under_flight
    )

    # Dark leading-edge feathering wraps onto the underside.
    lower_leading = (
        1.0 - g.step(
            0.022, 0.098 + outboard * 0.037, chord
        )
    )
    lower = g.mix(lower_leading, lower, covert)

    secondary = (
        g.step(-0.65, 0.12, tract)
        * (1.0 - g.step(
            data["secondary_count"] - 0.17,
            data["secondary_count"] + 0.12,
            tract,
        ))
    )

    white_depth = (
        feathers["secondary_white"]
        + (vane_tone - 0.5) * 0.92
        + (barb - 0.5) * 0.49
    )
    white_edge = secondary * (
        1.0 - g.step(
            -0.67, 0.72, remaining - white_depth
        )
    )

    upper = g.mix(white_edge, upper, colour("white"))
    lower = g.mix(white_edge, lower, colour("white_mid"))

    base = g.mix(underside, upper, lower)
    flight_mask = (
        outer_flight * (1.0 - underside)
        + under_flight_mask * underside
    )

    flight_height = (
        0.43
        + shaft * 0.15
        + vane_lip * 0.09
        - vane_shadow * 0.18
        + (barb - 0.5) * 0.14
    )
    height = (
        relief * (1.0 - flight_mask)
        + flight_height * flight_mask
    )

    roughness = (
        0.79
        + (fibre - 0.5) * 0.11
        + underside * 0.038
        - flight_mask * 0.024
    )

    return g.finish(
        base, roughness, height,
        feathers["wing_bump"], 0.33,
    )


# ---------------------------------------------------------------------
# Keratin, eyes and feet
# ---------------------------------------------------------------------

def bill_material():
    g = ShaderGraph("Bill")
    length, height, side = g.attr("Flow")
    upper, lower, vertical = g.attr("Region")

    grain = g.noise(length / 16.0, height / 3.8, 4.1, 1.6)
    sheen = g.saturate(
        0.35 + vertical * 0.22 + (grain - 0.5) * 0.46
    )
    base = g.mix(
        sheen, colour("bill"), colour("bill_light")
    )

    gape = (
        g.band(height, -0.35 + length * 0.003, 0.24, 0.88)
        * g.step(0.48, 0.90, side)
        * g.step(4.0, 12.0, length)
    )
    base = g.mix(gape * 0.91, base, colour("bill_dark"))

    nostril = (
        g.band(length, 36.8, 1.25, 3.3)
        * g.band(height, 2.45, 0.24, 1.12)
        * g.step(0.43, 0.85, side)
    )
    base = g.mix(nostril * 0.74, base, colour("bill_dark"))
    base = g.mix(
        (1.0 - g.step(0.0, 8.0, length)) * 0.46,
        base,
        colour("bill_dark"),
    )

    return g.finish(
        base, 0.365 + (grain - 0.5) * 0.075
    )


def eye_material():
    g = ShaderGraph("Eye")
    radius, dy, dz = g.attr("Flow")

    iris_amount = (
        g.step(0.39, 0.64, radius)
        * (1.0 - g.step(0.79, 0.98, radius))
    )
    iris_grain = g.noise(dy / 2.8, dz / 2.8, 6.5, 1.1)

    base = g.mix(
        iris_amount * (0.68 + iris_grain * 0.26),
        colour("pupil"),
        colour("iris"),
    )
    base = g.mix(
        g.step(0.82, 1.0, radius), base, colour("eye")
    )

    return g.finish(base, 0.145 + radius * 0.055)


def foot_material():
    g = ShaderGraph("Foot")
    length, cross, vertical = g.attr("Flow")
    grain = g.noise(length / 12.0, cross / 4.8, 12.0, 1.7)

    base = g.mix(
        g.saturate(
            0.36 + (grain - 0.5) * 0.45 + vertical * 0.10
        ),
        colour("foot"),
        colour("foot_light"),
    )
    return g.finish(
        base, 0.73 + (grain - 0.5) * 0.10
    )


def feather_material():
    MATERIALS["Body"] = body_feather_material()
    MATERIALS["Wing"] = wing_feather_material()
    MATERIALS["Eye"] = eye_material()
    MATERIALS["Bill"] = bill_material()
    MATERIALS["Foot"] = foot_material()


# ---------------------------------------------------------------------
# Assembly and topology validation
# ---------------------------------------------------------------------

def build_bird():
    feather_material()

    main = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    for obj in (left, right, floating):
        obj.parent = main
        obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)

    objects = (main, left, right, floating)
    triangle_count = 0

    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangle_count += len(mesh.loop_triangles)

        attribute = mesh.attributes.get("detail")
        assert attribute is not None
        assert attribute.domain == 'FACE'
        assert attribute.data_type == 'FLOAT'
        assert len(mesh.uv_layers) == 0
        assert len(mesh.materials) > 0

        bm = bmesh.new()
        bm.from_mesh(mesh)
        closed = all(edge.is_manifold for edge in bm.edges)
        bm.free()

        assert closed, "Open surface in " + obj.name

    assert triangle_count <= 6600, (
        "Triangle budget exceeded: " + str(triangle_count)
    )

    return objects


build_bird()
