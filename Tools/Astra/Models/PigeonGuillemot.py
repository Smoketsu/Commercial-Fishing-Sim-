import bpy
import bmesh
import mathutils
import math
import random


# Pigeon guillemot (Cepphus columba), breeding plumage.
# Anatomical coordinates are millimetres. Mesh coordinates are metres.

SPECIES = {
    "name": "PigeonGuillemot",
    "seed": 60317,
    "texture_size": 1024,
    "length": 330.0,
    "span": 580.0,
    "bill_length": 33.0,
    "shoulder": (38.0, -34.0, 19.0),
    "flight_offset": (0.0, -7.6, 48.0),
    "sitting_origin": (0.0, 0.0, -0.45),
    "flight_segments": 20,
    "sitting_segments": 24,

    "colours": {
        "mantle": (28, 26, 25),
        "mantle_low": (25, 23, 22),
        "mantle_high": (31, 29, 28),
        "sheen": (32, 34, 31),
        "breast": (34, 30, 29),
        "breast_low": (31, 28, 27),
        "breast_high": (36, 33, 31),
        "flank": (32, 30, 28),
        "belly": (31, 29, 28),
        "crown": (27, 26, 25),
        "face": (30, 28, 26),
        "throat": (33, 30, 28),
        "dark":         (25, 23, 22),
        "dark_brown":   (32, 28, 26),
        "feather_edge": (61, 54, 48),
        "feather_low":  (33, 29, 27),
        "feather_mid":  (42, 36, 33),
        "quill_low":    (40, 34, 31),
        "quill":        (47, 40, 36),
        "quill_high":   (54, 46, 41),
        "quill_worn":   (64, 55, 48),
        "shaft":        (70, 61, 54),
        "tail": (26, 23, 22),
        "tail_high": (32, 29, 27),
        "white":        (240, 239, 233),
        "white_mid":    (232, 231, 225),
        "white_low":    (216, 215, 210),
        "white_shaft":  (246, 245, 239),
        "wedge": (25, 23, 22),
        "underwing":    (96, 88, 82),
        "under_low":    (88, 81, 76),
        "under_high":   (104, 96, 90),
        "under_middle": (110, 102, 96),
        "under_quill":  (118, 110, 104),
        "under_worn":   (126, 117, 110),
        "under_shaft":  (136, 127, 118),
        "bill":         (27, 25, 24),
        "bill_light":   (41, 38, 36),
        "bill_dark":    (16, 15, 15),
        "gape":         (177, 43, 32),
        "gape_dark":    (109, 29, 23),
        "eye": (12, 11, 10),
        "iris": (24, 19, 15),
        "pupil":        (13, 12, 12),
        "lid":          (28, 25, 24),
        "foot":         (200, 46, 32),
        "foot_light":   (220, 63, 43),
        "foot_shadow":  (171, 37, 28),
        "joint":        (139, 35, 29),
        "claw":         (65, 48, 41),
        "claw_tip":     (43, 36, 33),
    },

    # y, crown, underside, half-width.
    "head_pole": (-132.0, 15.6),
    "head": [
        (-131.0, 20.1, 11.9,  4.10),
        (-129.0, 23.9,  9.1,  6.95),
        (-126.0, 27.9,  6.8,  9.95),
        (-122.0, 31.9,  4.8, 13.15),
        (-117.0, 35.2,  3.1, 15.95),
        (-111.0, 37.3,  1.9, 17.90),
        (-105.0, 38.0,  0.8, 18.95),
        ( -99.0, 37.7, -0.4, 19.40),
        ( -93.0, 36.7, -1.9, 19.75),
        ( -88.0, 35.8, -3.8, 20.15),
    ],

    # y, dorsal z, ventral z, half-width.
    "flight_profile": [
        (-82.0, 35.0,  -6.3, 20.95),
        (-76.0, 34.8,  -9.6, 22.20),
        (-64.0, 36.3, -18.5, 26.75),
        (-58.0, 38.0, -23.8, 30.05),
        (-51.0, 40.5, -29.6, 34.50),
        (-43.0, 43.5, -35.3, 39.35),
        (-34.0, 46.0, -40.1, 43.75),
        (-24.0, 47.8, -43.8, 47.10),
        (-12.0, 49.0, -46.6, 49.30),
        (  2.0, 49.5, -48.0, 50.45),
        ( 17.0, 49.1, -47.9, 50.65),
        ( 32.0, 48.0, -46.5, 49.70),
        ( 47.0, 46.0, -43.8, 47.85),
        ( 62.0, 43.3, -40.2, 45.10),
        ( 77.0, 39.5, -35.4, 41.60),
        ( 91.0, 35.0, -29.8, 37.65),
        (104.0, 30.2, -23.5, 33.55),
        (115.0, 25.3, -17.0, 29.55),
        (124.0, 20.8, -10.8, 26.00),
        (132.0, 17.1,  -5.1, 22.90),
        (139.0, 14.3,  -0.3, 20.40),
        (146.0, 12.5,   3.6, 18.75),
        (155.0, 11.3,   7.0, 17.00),
        (165.0, 10.2,   9.3, 11.50),
    ],

    "sitting_head_shift": (6.0, 70.0),
    "sitting_head_slope": -0.045,

    # Dorsal y,z, ventral y,z, half-width.
    # The floating pose has its waterline at local z = 0.
    "sitting_profile": [
        (-76.9, 102.5, -106.3, 50.6, 22.91),
        (-72.0, 99.8, -107.9, 48.4, 25.13),
        (-67.3, 96.8, -109.6, 46.2, 27.18),
        (-62.7, 93.5, -111.4, 44.0, 29.13),
        (-58.2, 90.0, -113.2, 41.9, 31.01),
        (-53.7, 86.5, -115.1, 39.8, 32.83),
        (-49.3, 82.9, -116.9, 37.7, 34.60),
        (-44.8, 79.3, -118.6, 35.5, 36.34),
        (-40.3, 75.9, -120.1, 33.3, 38.04),
        (-35.7, 72.6, -121.3, 30.9, 39.72),
        (-30.9, 69.6, -122.3, 28.5, 41.37),
        (-26.0,  66.9,-123.0,  25.9, 43.00),
        (-16.0,  62.5,-124.5,  17.0, 45.25),
        ( -5.0,  59.1,-124.0,   7.5, 47.20),
        (  7.0,  56.8,-120.8,  -3.0, 48.75),
        ( 20.0,  55.4,-113.8, -14.0, 49.95),
        ( 34.0,  54.4,-101.0, -25.4, 50.75),
        ( 49.0,  53.2, -81.0, -36.0, 51.05),
        ( 64.0,  51.6, -57.0, -43.3, 50.65),
        ( 78.0,  49.6, -30.0, -47.0, 49.55),
        ( 91.0,  47.1,  -1.0, -47.5, 47.65),
        (103.0,  44.3,  27.0, -44.3, 44.85),
        (115.0,  41.2,  53.0, -37.4, 41.20),
        (125.0,  38.1,  77.0, -27.7, 36.85),
        (134.0,  35.2,  98.0, -15.9, 31.95),
        (141.0,  32.9, 115.0,  -3.0, 27.15),
        (147.0,  31.5, 130.0,   9.4, 22.85),
        (152.0,  31.4, 142.0,  20.3, 19.65),
        (157.5,  32.4, 154.0,  28.8, 17.00),
        (165.0,  33.7, 165.0,  32.8, 11.50),
    ],

    "eye": {
        "y": -111.0,
        "z": 21.2,
        "radius": 3.35,
        "segments": 16,
        "height": 1.38,
    },

    # y, gape z, half-width, upper depth, lower depth.
    "bill": [
        (-164.4, 15.50, 0.38, 0.50, 0.37),
        (-161.0, 15.54, 0.87, 1.07, 0.86),
        (-155.5, 15.58, 1.42, 1.77, 1.41),
        (-149.0, 15.62, 2.01, 2.51, 1.98),
        (-142.5, 15.66, 2.67, 3.29, 2.59),
        (-135.6, 15.70, 3.47, 4.28, 3.42),
        (-128.0, 15.75, 4.52, 5.45, 4.33),
    ],
    "bill_tip": (-165.0, 15.48),
    "bill_back": (-123.5, 15.85),

    "wing": {
        "root_pole": (14.5, -33.0, 19.0),
        "root": [
            (17.0, -46.0, 17.0, -22.0, 11.0),
            (23.0, -55.0, 23.7, -10.0, 20.2),
            (33.0, -62.0, 34.0,   0.0, 23.4),
        ],

        # Leading x,y, trailing x,y, thickness, vane indentation.
        "outline": [
            ( 45.0, -65.0,  47.0,  4.5, 18.7, 0.0),
            ( 56.0, -66.1,  61.0,  4.9, 15.8, 0.7),
            ( 67.0, -66.7,  75.0,  4.5, 13.9, 0.9),
            ( 78.0, -67.0,  89.0,  3.8, 12.8, 0.8),
            ( 89.0, -67.2, 103.0,  3.0, 12.1, 1.0),
            (100.0, -67.1, 117.0,  2.0, 11.8, 0.9),
            (112.0, -66.8, 131.5,  1.4, 11.5, 1.1),
            (124.0, -66.2, 146.0,  1.1, 11.2, 1.3),
            (137.0, -65.1, 161.0,  2.9, 10.9, 1.6),
            (150.0, -63.3, 176.0,  6.4, 10.6, 1.9),
            (165.0, -60.5, 193.0, 11.8, 10.3, 2.8),
            (183.0, -55.0, 213.0, 19.3, 10.0, 4.3),
            (203.0, -46.4, 233.5, 27.2,  9.5, 5.9),
            (225.0, -33.3, 253.0, 34.4,  8.8, 6.4),
            (247.0, -16.3, 270.0, 39.0,  7.7, 5.0),
            (269.0,   5.8, 282.5, 40.0,  5.8, 2.8),
            (283.5,  23.0, 288.0, 37.5,  3.5, 0.0),
        ],

        "tip": (290.0, 32.5, 18.2),
        "camber": 4.6,
        "trailing_thickness": 1.28,

        # Chord fraction, thickness ordinate, surface side.
        "section": [
            (0.000,  0.00,  0.00),
            (0.044,  0.65,  1.00),
            (0.216,  1.00,  1.00),
            (0.530,  0.68,  1.00),
            (0.808,  0.31,  1.00),
            (1.000,  0.00,  1.00),
            (1.000,  0.00, -1.00),
            (0.650, -0.45, -1.00),
            (0.218, -0.84, -1.00),
            (0.048, -0.56, -1.00),
        ],
    },

    "feathers": {
        "body_bump": 0.000150,
        "wing_bump": 0.000140,
        "head_length": 6.4,
        "breast_length": 8.2,
        "back_length": 13.6,
        "rump_length": 17.8,
    },
}


random.seed(SPECIES["seed"])

PI = math.pi
TAU = 2.0 * PI
MM = 0.001
V = mathutils.Vector
MATERIALS = {}


def clamp(x, lo=0.0, hi=1.0):
    return min(hi, max(lo, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gaussian(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def metres(p):
    return tuple(v * MM for v in p)


def head_transform(y, z, seated):
    if not seated:
        return y, z
    sy, sz = SPECIES["sitting_head_shift"]
    return (
        y + sy,
        z + sz + SPECIES["sitting_head_slope"]
        * (y - SPECIES["eye"]["y"]),
    )


# ---------------------------------------------------------------------
# Closed mesh construction and shared bake attributes
# ---------------------------------------------------------------------

class BirdMesh:
    def __init__(self, name, location=(0.0, 0.0, 0.0),
                 offset=(0.0, 0.0, 0.0)):
        self.name = name
        self.location = location
        self.offset = V(offset)
        self.points = []
        self.vertices = []
        self.faces = []
        self.flow = []
        self.region = []
        self.anatomy = []
        self.face_space = []
        self.material_keys = []
        self.detail = []
        self.smoothing = []

    def vertex(self, p, flow=(0.0, 0.0, 0.0),
               region=(0.0, 0.0, 0.0),
               anatomy=None, face_space=None):
        p = V(p)
        index = len(self.vertices)

        self.points.append(p.copy())
        self.vertices.append(metres(p + self.offset))
        self.flow.append(tuple(flow))
        self.region.append(tuple(region))
        self.anatomy.append(tuple(p if anatomy is None else anatomy))
        self.face_space.append(tuple(
            self.anatomy[-1] if face_space is None else face_space
        ))
        return index

    def face(self, vertices, material, detail=0.72, smooth_face=True):
        self.faces.append(tuple(vertices))
        self.material_keys.append(material)
        self.detail.append(float(detail))
        self.smoothing.append(bool(smooth_face))

    def bridge(self, a, b, material, detail=0.72):
        assert len(a) == len(b)
        for j in range(len(a)):
            k = (j + 1) % len(a)
            value = detail(j) if callable(detail) else detail
            self.face((a[j], a[k], b[k], b[j]), material, value)

    def cap(self, ring, pole, material, detail=0.72,
            reverse=False, smooth_face=True):
        for j in range(len(ring)):
            a = ring[j]
            b = ring[(j + 1) % len(ring)]
            face = (pole, b, a) if reverse else (pole, a, b)
            self.face(face, material, detail, smooth_face)

    def close_strip(self, ring, material, detail=0.72):
        n = len(ring)
        assert n % 2 == 0
        half = n // 2

        for i in range(half):
            a, b = ring[i], ring[i + 1]
            c, d = ring[(-i - 1) % n], ring[(-i) % n]

            if a == d:
                self.face((a, b, c), material, detail)
            elif b == c:
                self.face((a, b, d), material, detail)
            else:
                self.face((a, b, c, d), material, detail)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        slot_indices = {}
        for key, material in MATERIALS.items():
            slot_indices[key] = len(mesh.materials)
            mesh.materials.append(material)

        for i, poly in enumerate(mesh.polygons):
            poly.material_index = slot_indices[self.material_keys[i]]
            poly.use_smooth = self.smoothing[i]

        for name, values in (
            ("Flow", self.flow),
            ("Region", self.region),
            ("Anatomy", self.anatomy),
            ("FaceSpace", self.face_space),
        ):
            attr = mesh.attributes.new(name, 'FLOAT_VECTOR', 'POINT')
            for datum, value in zip(attr.data, values):
                datum.vector = value

        attr = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        for datum, value in zip(attr.data, self.detail):
            datum.value = value

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        assert all(e.is_manifold for e in bm.edges), self.name

        # Each connected component is a closed volume.
        remaining = set(bm.faces)

        while remaining:
            first = remaining.pop()
            stack = [first]
            island = [first]

            while stack:
                face = stack.pop()
                for edge in face.edges:
                    for other in edge.link_faces:
                        if other in remaining:
                            remaining.remove(other)
                            island.append(other)
                            stack.append(other)

            bmesh.ops.recalc_face_normals(bm, faces=island)
            bm.normal_update()

            ref = island[0].verts[0].co.copy()
            signed_volume = 0.0

            for face in island:
                vs = list(face.verts)
                a = vs[0].co - ref

                for i in range(1, len(vs) - 1):
                    b = vs[i].co - ref
                    c = vs[i + 1].co - ref
                    signed_volume += a.dot(b.cross(c))

            if signed_volume < 0.0:
                bmesh.ops.reverse_faces(bm, faces=island)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()

        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.location
        obj["texture_size"] = SPECIES["texture_size"]
        obj["texture_set"] = SPECIES["name"]

        return obj


# ---------------------------------------------------------------------
# Head, inset eyes and closed bill
# ---------------------------------------------------------------------

def head_surface_x(y, z, segments):
    stations = SPECIES["head"]
    a, b = stations[-2], stations[-1]

    for i in range(len(stations) - 1):
        if stations[i][0] <= y <= stations[i + 1][0]:
            a, b = stations[i], stations[i + 1]
            break

    def contour(row):
        _, upper, lower, radius = row
        mid = 0.5 * (upper + lower)
        h = 0.5 * (upper - lower)
        theta = math.acos(clamp((z - mid) / h, -1.0, 1.0))

        step = TAU / segments
        lo = math.floor(theta / step) * step
        hi = lo + step

        z0 = mid + math.cos(lo) * h
        z1 = mid + math.cos(hi) * h

        t = (
            clamp((z - z0) / (z1 - z0))
            if abs(z1 - z0) > 1e-8 else 0.0
        )
        return radius * lerp(math.sin(lo), math.sin(hi), t)

    return lerp(
        contour(a), contour(b),
        clamp((y - a[0]) / (b[0] - a[0])),
    )


def make_eyes(builder, seated, segments):
    eye = SPECIES["eye"]
    ey, ez = eye["y"], eye["z"]
    n = eye["segments"]

    for side in (-1.0, 1.0):
        rings = []

        # A narrow eyelid surrounds the convex cornea.
        for fraction, offset in (
            (1.115, -0.60),
            (0.960,  0.02),
            (0.680,  1.05),
        ):
            ring = []

            for j in range(n):
                a = TAU * j / n
                dy = eye["radius"] * fraction * math.cos(a)
                dz = eye["radius"] * fraction * math.sin(a)
                dz *= 0.965 if fraction > 0.80 else 1.0
                dz -= 0.055 * dy

                y, z = ey + dy, ez + dz
                x = head_surface_x(y, z, segments) + offset

                if fraction > 0.95:
                    x += 0.07 * max(0.0, math.sin(a))

                yy, zz = head_transform(y, z, seated)

                ring.append(builder.vertex(
                    (side * x, yy, zz),
                    (fraction, dy, dz),
                    (side, 0.0, 0.0),
                ))

            rings.append(ring)

        cheek = head_surface_x(ey, ez, segments)
        yy, zz = head_transform(ey, ez, seated)

        crown = builder.vertex(
            (side * (cheek + eye["height"]), yy, zz),
            (0.0, 0.0, 0.0),
        )
        back = builder.vertex(
            (side * (cheek - 2.4), yy, zz),
            (1.15, 0.0, 0.0),
        )

        for a, b in zip(rings, rings[1:]):
            builder.bridge(a, b, "Eye", 1.0)

        builder.cap(rings[-1], crown, "Eye", 1.0)
        builder.cap(rings[0], back, "Eye", 0.75, True, False)


def make_bill(builder, seated):
    section = [
        ( 0.00,  1.00),
        ( 0.62,  0.77),
        ( 0.94,  0.31),
        ( 1.00,  0.04),
        ( 0.96, -0.12),
        ( 0.68, -0.72),
        ( 0.00, -1.00),
        (-0.68, -0.72),
        (-0.96, -0.12),
        (-1.00,  0.04),
        (-0.94,  0.31),
        (-0.62,  0.77),
    ]

    rings = []

    for y, centre, width, upper, lower in SPECIES["bill"]:
        ring = []

        for sx, sz in section:
            height = sz * (upper if sz >= 0.0 else lower)
            x = sx * width
            z = centre + height
            yy, zz = head_transform(y, z, seated)

            ring.append(builder.vertex(
                (x, yy, zz),
                (y - SPECIES["bill_tip"][0], height, abs(sx)),
                (upper, lower, sz),
            ))

        rings.append(ring)

    def pole(coords):
        y, z = head_transform(coords[0], coords[1], seated)
        return builder.vertex(
            (0.0, y, z),
            (coords[0] - SPECIES["bill_tip"][0], 0.0, 0.0),
        )

    front = pole(SPECIES["bill_tip"])
    back = pole(SPECIES["bill_back"])

    builder.cap(rings[0], front, "Bill", 0.94, True)

    for a, b in zip(rings, rings[1:]):
        builder.bridge(a, b, "Bill", 0.94)

    builder.cap(rings[-1], back, "Bill", 0.76)


# ---------------------------------------------------------------------
# Continuous body loft and folded wings
# ---------------------------------------------------------------------

def body_sections(seated):
    rows = []

    for y, dorsal, ventral, width in SPECIES["head"]:
        dy, dz = head_transform(y, dorsal, seated)
        vy, vz = head_transform(y, ventral, seated)
        if seated:  # the throat runs into the breast without a jaw edge
            vy, vz = {-105.0: (-104.0, 69.5), -99.0: (-103.0, 65.0), -93.0: (-103.4, 59.0), -88.0: (-105.0, 53.0)}.get(y, (vy, vz))
        rows.append((dy, dz, vy, vz, width))

    if seated:
        rows.extend(SPECIES["sitting_profile"])
    else:
        rows.extend(
            (y, top, y, bottom, w)
            for y, top, bottom, w in SPECIES["flight_profile"]
        )

    return rows


def body_point(row, angle, seated, index, count):
    dy, dz, vy, vz, width = row

    ca = math.cos(angle)
    sa = math.sin(angle)
    t = 0.5 + 0.5 * ca

    x = width * sa
    y = lerp(vy, dy, t)
    z = lerp(vz, dz, t)

    theta = math.degrees(math.acos(clamp(ca, -1.0, 1.0)))

    if index >= len(SPECIES["head"]):
        if seated:
            support = (
                smooth(6.5, 13.0, index - len(SPECIES["head"]))
                * (1.0 - smooth(
                    23.5, 28.0, index - len(SPECIES["head"])
                ))
            )

            back_pad = gaussian(theta, 50.0, 25.0) * support
            flank_pad = gaussian(theta, 84.0, 13.0) * support
            low_breast = gaussian(theta, 116.0, 27.0) * support

            x += sa * (
                1.05 * back_pad
                + 1.76 * flank_pad
                + 0.53 * low_breast
            )
            z += ca * back_pad * 1.15 + 0.52 * flank_pad

        else:
            shoulder = (
                gaussian(y, -33.0, 34.0)
                * gaussian(theta, 62.0, 31.0)
            )
            breast = (
                gaussian(y, -25.0, 42.0)
                * gaussian(theta, 122.0, 31.0)
            )

            x += sa * (2.25 * shoulder + 0.68 * breast)
            z += abs(sa) * 1.65 * shoulder

    # Rounded tail with shallow separation between rectrices.
    end = smooth(count - 5.0, count - 1.0, index)

    if end > 0.0:
        outward = abs(sa)
        sector = math.asin(clamp(outward)) / (PI * 0.5)
        lateral = lerp(outward, sector, 0.24 * end)
        sign = -1.0 if sa < 0.0 else 1.0

        x = lerp(x, sign * width * lateral, end * end)

        notch = 0.5 - 0.5 * math.cos(PI * sector * 5.0)
        y -= end ** 2.6 * (
            7.9 * lateral ** 2.3 + 0.0 * notch
        )
        z += end * 0.28 * (1.0 - outward * outward)

    if abs(sa) < 1e-8:
        x = 0.0

    return V((x, y, z))


def close_tail(builder, ring):
    n = len(ring)
    quarter = n // 4

    upper = [
        ring[i % n] for i in range(-quarter, quarter + 1)
    ]
    lower = [
        ring[(n // 2 - i) % n]
        for i in range(-quarter, quarter + 1)
    ]

    for j in range(len(upper) - 1):
        a, b = upper[j], upper[j + 1]
        c, d = lower[j + 1], lower[j]

        if a == d:
            builder.face((a, b, c), "Body", 0.78)
        elif b == c:
            builder.face((a, b, d), "Body", 0.78)
        else:
            builder.face((a, b, c, d), "Body", 0.78)


# Sitting section, dorsal angle, flank angle, outer lift in mm.
# The front sinks under the breast feathers, the tips under the tail: last value.
FOLDED_WING = [
    (11.6, 40.0, 72.0, 1.20, -3.40),
    (12.6, 36.0, 75.0, 1.60, -1.90),
    (13.5, 32.0, 78.0, 2.40, -0.30),
    (14.6, 27.0, 80.5, 3.20, 0.00),
    (15.7, 23.0, 82.5, 3.60, 0.00),
    (17.2, 20.0, 82.0, 4.10, 0.00),
    (18.9, 18.0, 81.5, 4.20, 0.00),
    (20.5, 16.0, 80.0, 4.10, 0.00),
    (22.0, 14.0, 78.5, 3.86, 0.00),
    (23.5, 13.0, 77.0, 3.50, 0.00),
    (24.9, 12.0, 75.5, 3.10, 0.00),
    (25.8, 14.0, 72.0, 2.50, 0.00),
    (26.5, 20.0, 65.0, 1.70, -0.30),
    (27.1, 30.0, 54.0, 0.80, -1.00),
]


def folded_wing(builder, rings, first, side):
    n = len(rings[0])

    def ring_point(k, angle):
        u = clamp(angle / 360.0 * n, 0.0, n * 0.5)
        j = min(int(u), n // 2 - 1)

        a = builder.points[rings[k][(side * j) % n]]
        b = builder.points[rings[k][(side * (j + 1)) % n]]

        return a.lerp(b, u - j)

    def skin(t, angle):
        k = min(int(t), len(rings) - 2)
        return ring_point(k, angle).lerp(
            ring_point(k + 1, angle), t - k
        )

    shell = []

    profile = (
        (0.000, -0.45),
        (0.060,  0.48),
        (0.305,  0.86),
        (0.570,  0.98),
        (0.810,  1.04),
        (0.945,  0.92),
        (1.000,  0.05),
        (0.640, -0.62),
        (0.285, -0.61),
    )

    for row, high, low, lift, sink in FOLDED_WING:
        t = first + row
        ring = []

        for fraction, thickness in profile:
            angle = lerp(high, low, fraction)
            p = skin(t, angle)

            sideways = (
                skin(t, angle + 3.0)
                - skin(t, angle - 3.0)
            )
            longitudinal = (
                skin(t + 0.25, angle)
                - skin(t - 0.25, angle)
            )

            normal = sideways.cross(longitudinal).normalized()

            if normal.x * side < 0.0:
                normal.negate()

            q = p + normal * (thickness * lift + sink)

            if fraction > 0.92:
                q.x -= side * 0.28 * smooth(0.92, 1.0, fraction)

            ring.append(builder.vertex(
                q,
                (q.y, q.z, fraction),
                (float(side), row, thickness),
                tuple(q),
            ))

        shell.append(ring)

    for a, b in zip(shell, shell[1:]):
        builder.bridge(a, b, "Fold", 0.89)

    builder.face(shell[0], "Fold", 0.74)
    builder.face(shell[-1], "Fold", 0.80)


def make_body_surface(builder, seated):
    sections = body_sections(seated)
    n = SPECIES[
        "sitting_segments" if seated else "flight_segments"
    ]
    head_count = len(SPECIES["head"])
    count = len(sections)
    rings = []

    py, pz = head_transform(*SPECIES["head_pole"], seated)

    pole = builder.vertex(
        (0.0, py, pz),
        (0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0),
        (0.0, py, pz),
        (0.0, SPECIES["head_pole"][0], SPECIES["head_pole"][1]),
    )

    previous = [V((0.0, py, pz)) for _ in range(n)]
    physical_length = [0.0] * n
    feather_length = [0.0] * n
    feather_data = SPECIES["feathers"]

    for i, row in enumerate(sections):
        ring = []

        for j in range(n):
            a = TAU * j / n
            ca, sa = math.cos(a), math.sin(a)
            theta = math.acos(clamp(ca, -1.0, 1.0))

            p = body_point(row, a, seated, i, count)
            step_length = (p - previous[j]).length
            physical_length[j] += step_length
            previous[j] = p.copy()

            head = 1.0 - smooth(
                head_count - 2.0,
                head_count + (6.0 if seated else 5.0),
                i,
            )

            if seated:
                mature = smooth(6.0, 17.0, i - head_count)
                breast_end = smooth(13.0, 21.0, i - head_count)
            else:
                mature = smooth(-72.0, -24.0, p.y)
                breast_end = smooth(-35.0, 20.0, p.y)

            ventral = smooth(1.08, 2.40, theta)

            size = lerp(
                feather_data["head_length"],
                feather_data["back_length"],
                mature,
            )
            size = lerp(
                size,
                feather_data["breast_length"],
                ventral * (1.0 - breast_end) * (1.0 - head),
            )

            tail = smooth(count - 7.5, count - 3.0, i)
            size = lerp(size, feather_data["rump_length"], tail)

            feather_length[j] += step_length / max(5.0, size)

            if i < head_count:
                face_y = SPECIES["head"][i][0]
                face_z = p.z

                if seated:
                    face_z -= SPECIES["sitting_head_shift"][1]
                    face_z -= SPECIES["sitting_head_slope"] * (
                        face_y - SPECIES["eye"]["y"]
                    )
            else:
                face_y = -88.0 + (i - head_count + 1) * 6.0
                face_z = p.z - (70.0 if seated else 0.0)

            ring.append(builder.vertex(
                p,
                (feather_length[j], theta, sa),
                (head, tail, physical_length[j]),
                tuple(p),
                (abs(p.x), face_y, face_z),
            ))

        rings.append(ring)

    builder.cap(rings[0], pole, "Body", 0.90, True)

    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        def face_detail(j, index=i):
            theta = math.acos(clamp(
                math.cos(TAU * (j + 0.5) / n), -1.0, 1.0
            ))

            if index < head_count:
                return 0.95

            if seated:
                points = (
                    builder.points[rings[index][j]],
                    builder.points[rings[index][(j + 1) % n]],
                    builder.points[rings[index + 1][j]],
                    builder.points[rings[index + 1][(j + 1) % n]],
                )

                if max(p.z for p in points) < -8.0 and theta > 1.65:
                    return 0.36

            if index < head_count + 8:
                return 0.87

            return 0.77 if theta < 2.65 else 0.70

        builder.bridge(a, b, "Body", face_detail)

    close_tail(builder, rings[-1])

    if seated:
        for side in (1, -1):
            folded_wing(builder, rings, head_count, side)


# ---------------------------------------------------------------------
# Webbed feet and claws
# ---------------------------------------------------------------------

def make_claw(builder, side, x, y, z, spread):
    direction = V((side * spread, 1.0, -0.12)).normalized()
    transverse = V((
        direction.y, -direction.x, 0.0
    )).normalized()
    vertical = direction.cross(transverse).normalized()

    centre = V((side * x, y, z))

    root = builder.vertex(
        centre - direction * 1.65,
        (0.0, 0.0, 0.0),
    )

    ring = []

    for j in range(5):
        a = TAU * j / 5.0
        q = centre + transverse * (0.66 * math.cos(a))
        q += vertical * (0.51 * math.sin(a))
        ring.append(builder.vertex(q, (0.34, 0.0, 0.0)))

    tip = centre + direction * 3.15 + V((0.0, 0.0, -0.52))
    front = builder.vertex(tip, (1.0, 0.0, 0.0))

    builder.cap(ring, root, "Claw", 0.64, True)
    builder.cap(ring, front, "Claw", 0.64)


def make_feet(builder, seated):
    # Centre x,y,z, half-width, thickness, web development.
    if seated:
        stations = [
            (13.0,  76.0, -25.0, 3.70, 3.20, 0.00),
            (14.0,  87.0, -29.8, 4.10, 2.95, 0.10),
            (15.5,  99.0, -33.8, 5.65, 1.75, 0.62),
            (17.0, 111.0, -36.0, 7.45, 0.93, 1.00),
        ]
        pole_position = (12.0, 63.0, -19.0)

    else:
        stations = [
            (11.3, 106.0, -17.5, 3.65, 3.50, 0.00),
            (12.2, 123.0, -16.0, 3.94, 3.25, 0.04),
            (13.2, 139.0, -13.5, 3.68, 2.65, 0.16),
            (15.3, 155.0, -10.9, 5.85, 1.70, 0.62),
            (18.0, 177.0,  -7.0, 8.25, 0.95, 1.00),
        ]
        pole_position = (10.7, 92.0, -13.5)

    transverse = (-1.0, -0.88, -0.48, 0.0, 0.48, 0.88, 1.0)

    for side in (-1.0, 1.0):
        rings = []
        claws = []

        for i, station in enumerate(stations):
            cx, cy, cz, width, depth, web = station
            ring = []
            last = i == len(stations) - 1

            for j in range(12):
                dorsal = j <= 6
                column = j if dorsal else 12 - j
                t = transverse[column]

                toe = column in (1, 3, 5)
                valley = column in (2, 4)

                rounded = math.sqrt(max(0.0, 1.0 - t * t))

                section = lerp(
                    rounded,
                    0.91 if toe else (0.36 if valley else 0.0),
                    web,
                )

                x = cx + width * t
                y = cy
                z = cz + depth * section * (
                    1.0 if dorsal else -1.0
                )
                z -= 0.36 * web * abs(t)

                if last:
                    y -= 3.4 * abs(t) ** 1.7

                    if valley:
                        y -= 7.9

                    if abs(t) > 0.95:
                        y -= 1.65

                    if toe and dorsal:
                        z += 0.13
                        claws.append((
                            x, y, cz - 0.35 * abs(t), t
                        ))

                else:
                    y -= web * (
                        1.35 * abs(t)
                        + (1.2 if valley else 0.0)
                    )

                joint = gaussian(i, 1.0, 0.64)

                ring.append(builder.vertex(
                    (side * x, y, z),
                    (float(i), t, 1.0 if dorsal else -1.0),
                    (web, joint, 1.0 if toe else 0.0),
                ))

            rings.append(ring)

        px, py, pz = pole_position

        pole = builder.vertex(
            (side * px, py, pz),
            (-1.0, 0.0, 0.0),
        )

        density = 0.42 if seated else 0.72

        builder.cap(rings[0], pole, "Foot", density, True)

        for a, b in zip(rings, rings[1:]):
            builder.bridge(a, b, "Foot", density)

        builder.close_strip(rings[-1], "Foot", density)

        if not seated:
            for x, y, z, t in claws:
                make_claw(
                    builder, side, x, y - 0.25, z, 0.12 * t
                )


# ---------------------------------------------------------------------
# Shoulder-mounted closed wings
# ---------------------------------------------------------------------

def wing_stations():
    data = SPECIES["wing"]
    stations = []

    for i, row in enumerate(data["root"]):
        stations.append((*row, 0.0, float(i - 3)))

    outline = data["outline"]
    stations.append((*outline[0], 0.0))

    for i, (a, b) in enumerate(zip(outline, outline[1:])):
        if i < 9:
            fractions = (0.50, 1.0)
        elif i < 14:
            fractions = (0.29, 0.73, 1.0)
        elif i == 14:
            fractions = (0.53, 1.0)
        else:
            fractions = (1.0,)

        for t in fractions:
            values = [lerp(a[k], b[k], t) for k in range(5)]

            if t == 1.0:
                retreat = b[5]
            elif i < 9:
                retreat = 0.0
            else:
                retreat = a[5] * 0.075 if t < 0.35 else 0.0

            if i >= 9 and t != 1.0:
                bulge = math.sin(PI * t)
                values[1] -= 0.23 * bulge
                values[2] += 0.48 * bulge
                values[3] += (0.63 + 0.085 * (i - 9)) * bulge

            stations.append((*values, retreat, i + t))

    return stations


def wing(side):
    side = 1 if side > 0 else -1
    name = "Move_LeftWing" if side == 1 else "Move_RightWing"

    data = SPECIES["wing"]
    sx, sy, sz = SPECIES["shoulder"]

    hinge = V((side * sx, sy, sz))
    origin = metres(hinge + V(SPECIES["flight_offset"]))

    builder = BirdMesh(name, origin)
    rings = []

    def vertex(x, y, z, flow, region):
        p = V((side * x, y, z))
        return builder.vertex(
            p - hinge, flow, region, tuple(p), tuple(p)
        )

    for station in wing_stations():
        lx, ly, tx, ty, thickness, retreat, tract = station

        dx, dy = tx - lx, ty - ly
        chord = math.hypot(dx, dy)

        tip_fraction = smooth(221.0, 290.0, lx)
        root_fraction = 1.0 - smooth(17.0, 53.0, lx)

        ring = []

        for v, ordinate, surface in data["section"]:
            cut = retreat * smooth(0.79, 1.0, v)
            actual_v = v - cut / chord

            x = lx + dx * actual_v
            y = ly + dy * actual_v

            centre = (
                sz
                - 0.55 * smooth(62.0, 183.0, x)
                - 0.34 * tip_fraction
                + 0.45 * math.sin(
                    clamp((x - 38.0) / 252.0) * PI
                )
            )

            camber = (
                data["camber"]
                * (1.0 - 0.61 * tip_fraction)
                * (1.0 - 0.30 * root_fraction)
                * max(0.0, math.sin(PI * actual_v)) ** 1.12
            )

            incidence = (
                (0.31 - actual_v)
                * (3.6 - 1.51 * tip_fraction)
                * (1.0 - 0.55 * root_fraction)
            )

            z = centre + camber + incidence

            if v == 1.0:
                edge = min(
                    data["trailing_thickness"], thickness * 0.34
                )

                z += surface * edge * 0.5
                z += (
                    0.25 * smooth(8.0, 13.0, tract)
                    * math.sin(tract * TAU + 0.52)
                )
            else:
                z += ordinate * thickness * 0.5

            ring.append(vertex(
                x, y, z,
                (tract, actual_v, x),
                (actual_v * chord, float(side), surface),
            ))

        rings.append(ring)

    rx, ry, rz = data["root_pole"]
    root = vertex(
        rx, ry, rz,
        (-3.9, 0.46, rx),
        (5.0, float(side), 0.0),
    )

    tx, ty, tz = data["tip"]
    tip = vertex(
        tx, ty, tz,
        (16.65, 0.51, tx),
        (5.0, float(side), 0.0),
    )

    builder.cap(rings[0], root, "Wing", 0.67, True)

    for a, b in zip(rings, rings[1:]):
        builder.bridge(a, b, "Wing", 0.86)

    builder.cap(rings[-1], tip, "Wing", 0.84)

    return builder.finish()


# ---------------------------------------------------------------------
# Principled material graph helpers
# ---------------------------------------------------------------------

def srgb_channel(v):
    v /= 255.0
    if v <= 0.04045:
        return v / 12.92
    return ((v + 0.055) / 1.055) ** 2.4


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
        if isinstance(other, (float, int)):
            return self * (1.0 / other)
        return self.g.math('DIVIDE', self, other)

    def __rtruediv__(self, other):
        return self.g.math('DIVIDE', other, self)

    def __neg__(self):
        return self * -1.0

    def __abs__(self):
        return self.g.math('ABSOLUTE', self)


class ShaderGraph:
    def __init__(self, key):
        self.mat = bpy.data.materials.new(
            SPECIES["name"] + "_" + key
        )
        self.mat.use_nodes = True

        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()

        self.count = 0
        self.attributes = {}

        self.output = self.nodes.new("ShaderNodeOutputMaterial")
        self.output.location = (970, 40)

        self.bsdf = self.nodes.new("ShaderNodeBsdfPrincipled")
        self.bsdf.location = (650, 40)
        self.bsdf.inputs["Metallic"].default_value = 0.0

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"],
        )

    def node(self, kind, label=""):
        node = self.nodes.new(kind)
        node.label = label

        i = self.count
        node.location = (
            -6850.0 + (i % 26) * 264.0,
            1800.0 - (i // 26) * 330.0,
        )
        self.count += 1
        return node

    def assign(self, socket, value):
        if isinstance(value, Field):
            self.links.new(value.s, socket)

        elif isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)

        elif isinstance(value, (tuple, list)):
            if socket.type == 'VECTOR':
                socket.default_value = tuple(value[:3])
            elif socket.type == 'RGBA':
                rgba = tuple(value)
                if len(rgba) == 3:
                    rgba += (1.0,)
                socket.default_value = rgba
            else:
                socket.default_value = value

        else:
            socket.default_value = value

    def math(self, op, *args):
        node = self.node("ShaderNodeMath")
        node.operation = op

        for i, arg in enumerate(args):
            self.assign(node.inputs[i], arg)

        return Field(self, node.outputs[0])

    def floor(self, x):
        return self.math('FLOOR', x)

    def fract(self, x):
        return self.math('FRACT', x)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def power(self, a, b):
        return self.math('POWER', a, b)

    def saturate(self, x):
        return self.minimum(1.0, self.maximum(0.0, x))

    def step(self, lo, hi, x):
        node = self.node("ShaderNodeMapRange")
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHERSTEP'
        node.clamp = True

        self.assign(node.inputs["Value"], x)
        self.assign(node.inputs["From Min"], lo)
        self.assign(node.inputs["From Max"], hi)

        node.inputs["To Min"].default_value = 0.0
        node.inputs["To Max"].default_value = 1.0

        return Field(self, node.outputs["Result"])

    def band(self, x, centre, inner, outer):
        return 1.0 - self.step(inner, outer, abs(x - centre))

    def vector(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.assign(node.inputs[i], value)

        return node.outputs[0]

    def attr(self, name):
        if name in self.attributes:
            return self.attributes[name]

        node = self.node("ShaderNodeAttribute", name)
        node.attribute_type = 'GEOMETRY'
        node.attribute_name = name

        sep = self.node("ShaderNodeSeparateXYZ")
        self.links.new(
            node.outputs["Vector"], sep.inputs["Vector"]
        )

        result = tuple(
            Field(self, sep.outputs[i]) for i in range(3)
        )
        self.attributes[name] = result
        return result

    def noise(self, x, y, z=0.0, detail=1.8, roughness=0.48):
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

    def random_cell(self, x, y, seed):
        node = self.node("ShaderNodeTexWhiteNoise")
        node.noise_dimensions = '3D'

        self.links.new(
            self.vector(x, y, seed),
            node.inputs["Vector"],
        )

        return Field(self, node.outputs["Value"])

    def mix(self, factor, a, b):
        node = self.node("ShaderNodeMix")
        node.data_type = 'RGBA'
        node.blend_type = 'MIX'
        node.clamp_factor = True

        self.assign(node.inputs[0], factor)
        self.assign(node.inputs[6], a)
        self.assign(node.inputs[7], b)

        return node.outputs[2]

    def multiply(self, base, value):
        node = self.node("ShaderNodeVectorMath")
        node.operation = 'SCALE'

        self.assign(node.inputs[0], base)
        self.assign(node.inputs["Scale"], value)

        return node.outputs["Vector"]

    def finish(self, base, roughness, height=None,
               distance=0.00012, strength=0.55):
        self.assign(self.bsdf.inputs["Base Color"], base)
        self.assign(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node(
                "ShaderNodeBump", "Fine surface relief"
            )
            bump.location = (350, -230)

            bump.inputs["Distance"].default_value = min(
                distance, 0.00015
            )
            bump.inputs["Strength"].default_value = min(1.0, strength * 1.5)

            self.assign(
                bump.inputs["Height"], self.saturate(height)
            )

            self.links.new(
                bump.outputs["Normal"],
                self.bsdf.inputs["Normal"],
            )

        return self.mat


# ---------------------------------------------------------------------
# Fine overlapping feathers and directional barbs
# ---------------------------------------------------------------------

def feather_field(g, along, across, seed, long_vanes=False,
                  collect_centres=False):
    broad = g.noise(
        along * 0.34, across * 0.26, seed, 1.6
    )
    drift = g.noise(
        along * 0.51, across * 0.32, seed + 7.3, 1.8
    )
    irregular = g.noise(
        along * 0.89, across * 0.56, seed + 12.4, 1.4
    )

    u = (
        along
        + (broad - 0.5) * 0.65
        + (irregular - 0.5) * 0.17
    )
    v = (
        across
        + (drift - 0.5) * 0.69
        + (broad - 0.5) * 0.25
        + (irregular - 0.5) * 0.13
    )

    tone_sum = 0.0
    coverage_sum = 0.0
    lip = 0.0
    shade = 0.0
    shaft = 0.0
    centre_u = 0.0
    centre_v = 0.0

    for j in range(2):
        phase = 0.5 * j

        course = g.floor(u - phase + 0.46)
        stagger = phase + course * 0.139
        transverse = v + stagger

        cell = g.floor(transverse)
        local = g.fract(transverse) * 2.0 - 1.0

        variation = g.random_cell(
            cell, course, seed + j * 17.0
        )
        form = g.random_cell(
            cell + 7.0,
            course - 3.0,
            seed + 41.0 + j * 13.0,
        )

        lean = (form - 0.5) * 0.29
        local = local + lean * (u - course - phase)
        side = abs(local)

        arc = (0.105 + 0.075 * form) * g.power(side, 2.15)

        edge = (
            u - course - phase
            + arc
            + (variation - 0.5) * 0.19
            + (irregular - 0.5) * 0.033
        )

        fade = 1.0 - g.step(0.47, 1.03, side)
        strength = (0.50 + 0.50 * form) * fade

        tip = (
            g.band(edge, -0.024, 0.008, 0.054)
            * strength
        )
        shadow = (
            g.step(-0.014, 0.030, edge)
            * (1.0 - g.step(0.043, 0.121, edge))
            * strength
        )

        coverage = (
            g.step(-0.53, -0.31, edge)
            * (1.0 - g.step(-0.034, 0.081, edge))
            * (0.10 + 0.90 * fade)
        )

        tone_sum = tone_sum + variation * coverage
        coverage_sum = coverage_sum + coverage

        lip = g.maximum(lip, tip)
        shade = g.maximum(shade, shadow)

        if long_vanes:
            central = (
                g.band(local, 0.0, 0.013, 0.085)
                * g.step(-0.46, -0.26, edge)
                * (1.0 - g.step(-0.13, -0.012, edge))
            )
            shaft = g.maximum(shaft, central)

        if collect_centres:
            centre_u = centre_u + (
                course + phase - 0.18 - u
            ) * coverage

            centre_v = centre_v + (
                cell + 0.5 - stagger - v
            ) * coverage

    tone = (tone_sum + 0.055) / (coverage_sum + 0.11)

    # Directional barb bundles dominate the softer feather boundaries.
    fibre = g.noise(
        along * 1.02 + (drift - 0.5) * 0.23,
        across * 7.35 + (irregular - 0.5) * 0.95,
        seed + 23.4,
        1.55,
        0.43,
    )
    fine = g.noise(
        along * 1.85,
        across * 15.8 + (drift - 0.5) * 1.34,
        seed + 32.7,
        1.1,
        0.41,
    )

    barb = fibre * 0.72 + fine * 0.28

    tone = g.saturate(
        0.50
        + (tone - 0.5) * 0.83
        + (broad - 0.5) * 0.38
        + (barb - 0.5) * 0.48
    )

    height = (
        0.49
        + (barb - 0.5) * 0.57
        + (tone - 0.5) * 0.09
        + lip * 0.150
        - shade * 0.180
        + shaft * 0.082
    )

    result = {
        "tone": tone,
        "lip": lip,
        "shade": shade,
        "shaft": shaft,
        "barb": barb,
        "height": height,
        "warp": drift,
    }

    if collect_centres:
        result["du"] = centre_u / (coverage_sum + 0.045)
        result["dv"] = centre_v / (coverage_sum + 0.045)

    return result


def plumage_tone(g, base, feathers, long_vanes=False):
    factor = (
        1.0
        + (feathers["tone"] - 0.5) * 0.52
        + (feathers["barb"] - 0.5) * 0.42
        + feathers["lip"] * 0.42
        - feathers["shade"] * 0.34
    )

    result = g.multiply(base, factor)

    if long_vanes:
        result = g.mix(
            feathers["shaft"] * 0.133,
            result,
            colour("shaft"),
        )

    return result


def quill_field(g, across, along, seed):
    drift = g.noise(
        across * 0.43, along * 0.027, seed, 1.4
    )

    fan = across + (drift - 0.5) * 0.082
    index = g.floor(fan)
    vane = g.fract(fan)

    individual = g.random_cell(index, seed, 2.71)
    shift = 0.47 + (individual - 0.5) * 0.065

    shaft = g.band(vane, shift, 0.009, 0.052)
    shadow = 1.0 - g.step(0.006, 0.125, vane)
    lip = g.step(0.904, 0.992, vane)

    barb = g.noise(
        fan * 12.0,
        along * 0.21 + abs(vane - shift) * 2.06,
        seed + 7.2,
        1.5,
        0.45,
    )

    tone = g.saturate(
        0.48
        + (individual - 0.5) * 0.53
        + (barb - 0.5) * 0.44
        + (drift - 0.5) * 0.28
    )

    height = (
        0.48
        + (barb - 0.5) * 0.42
        + shaft * 0.116
        - shadow * 0.105
        + lip * 0.054
    )

    return tone, shaft, shadow, lip, barb, height


def quill_colour(g, field, low, high, shaft_colour, wear=0.0):
    tone, shaft, shadow, lip, barb, height = field

    base = g.mix(tone, colour(low), colour(high))

    base = g.multiply(
        base,
        1.0
        - shadow * 0.70
        + lip * 0.75
        + (barb - 0.5) * 0.087,
    )

    base = g.mix(
        shaft * 0.42, base, colour(shaft_colour)
    )

    if isinstance(wear, Field):
        base = g.mix(
            wear * 0.19, base, colour("quill_worn")
        )

    return base


# ---------------------------------------------------------------------
# Body plumage
# ---------------------------------------------------------------------

def body_feather_material():
    g = ShaderGraph("Body")

    s, angle, signed_sine = g.attr("Flow")
    head, tail, distance = g.attr("Region")
    x, y, z = g.attr("Anatomy")
    face_x, face_y, face_z = g.attr("FaceSpace")

    # The signed medial coordinate crosses the breast continuously.
    side_cross = angle * 7.25
    medial_cross = signed_sine * 7.25
    side_weight = g.step(0.21, 0.49, abs(signed_sine))

    side_field = feather_field(
        g, s, side_cross, 2.31
    )
    medial_field = feather_field(
        g, s, medial_cross, 8.47
    )

    feathers = {}

    for key in ("tone", "lip", "shade", "barb", "height", "warp"):
        feathers[key] = (
            medial_field[key] * (1.0 - side_weight)
            + side_field[key] * side_weight
        )

    mantle = g.mix(
        0.18 + (feathers["warp"] - 0.5) * 0.15,
        colour("mantle"),
        colour("sheen"),
    )

    ventral = g.step(0.98, 2.19, angle)

    flank = (
        g.step(0.95, 1.43, angle)
        * (1.0 - g.step(1.72, 2.23, angle))
    )

    warm = g.mix(
        g.step(2.42, 3.10, angle) * 0.38,
        colour("breast"),
        colour("belly"),
    )

    torso = g.mix(ventral, mantle, warm)
    torso = g.mix(flank * 0.53, torso, colour("flank"))

    facial = g.mix(
        g.step(0.44, 1.49, angle),
        colour("crown"),
        colour("face"),
    )

    facial = g.mix(
        g.step(1.76, 2.69, angle),
        facial,
        colour("throat"),
    )

    base = g.mix(head, torso, facial)
    base = plumage_tone(g, base, feathers)

    eye = SPECIES["eye"]
    eye_run = face_y - eye["y"]

    eye_line = (
        eye["z"]
        - eye_run * 0.124
        + (feathers["warp"] - 0.5) * 0.66
    )

    furrow = (
        g.step(2.4, 5.4, eye_run)
        * (1.0 - g.step(17.0, 30.0, eye_run))
        * g.band(face_z, eye_line, 0.22, 1.75)
        * g.step(10.0, 15.0, face_x)
        * head
    )

    base = g.mix(
        furrow * 0.115, base, colour("dark_brown")
    )

    shoulder_mask = (
        g.step(73.0, 112.0, distance)
        * (1.0 - g.step(162.0, 222.0, distance))
        * g.step(0.31, 0.61, angle)
        * (1.0 - g.step(1.22, 1.73, angle))
        * (1.0 - head)
    )

    shoulder = feather_field(
        g,
        distance / 21.6 + angle * 0.17,
        angle * 5.85 - distance * 0.0076,
        17.68,
        True,
    )

    shoulder_colour = plumage_tone(
        g, colour("mantle"), shoulder, True
    )

    base = g.mix(
        shoulder_mask * 0.82, base, shoulder_colour
    )

    tail_fan = x / 3.52 + 0.50
    tail_field = quill_field(g, tail_fan, y, 31.4)

    tail_colour = quill_colour(
        g, tail_field, "tail", "tail_high", "shaft"
    )

    base = g.mix(tail, base, tail_colour)

    height = (
        feathers["height"] * (1.0 - shoulder_mask)
        + shoulder["height"] * shoulder_mask
    )

    height = (
        height * (1.0 - tail)
        + tail_field[5] * tail
    )

    roughness = (
        0.735
        + (feathers["barb"] - 0.5) * 0.075
        + ventral * 0.036
        - head * 0.025
        - tail * 0.061
        - shoulder_mask * 0.033
    )

    roughness = g.minimum(
        0.85, g.maximum(0.60, roughness)
    )

    return g.finish(
        base,
        roughness,
        height,
        SPECIES["feathers"]["body_bump"],
        0.53,
    )


# ---------------------------------------------------------------------
# White covert patch and dark wedge
# ---------------------------------------------------------------------

def patch_mask(g, longitudinal, vertical, feathers, side, folded):
    # The white boundary follows overlapping covert feather centres.
    if folded:
        u = longitudinal
        v = vertical
    else:
        u = longitudinal
        v = vertical

    irregular = g.noise(
        u * 3.2 + side * 0.71,
        v * 2.35,
        46.3,
        1.45,
    )

    edge_jitter = (
        (irregular - 0.5) * 0.160
        + (feathers["warp"] - 0.5) * 0.050
        + (feathers["lip"] - feathers["shade"]) * 0.025
    )

    u = u + side * 0.012
    v = v + side * 0.017

    oval = (
        u * u
        + (v + 0.055 * u) * (v + 0.055 * u)
        + 0.035 * u * v
        + edge_jitter
    )

    # Rounded feather tips with narrow notches between them.
    around = g.math('ARCTAN2', v, u)
    tips = abs(g.math('SINE', around * 8.0 + (irregular - 0.5) * 9.0))
    white_area = 1.0 - g.step(0.86 + 0.11 * tips, 1.00 + 0.11 * tips, oval)

    # Broad anterior intrusion narrowing toward the patch centre.
    start = -0.87 + 0.025 * side
    end = 0.245 + 0.057 * side

    t = g.saturate((u - start) / (end - start))

    axis = (
        -0.780
        + 0.660 * t
        + 0.045 * t * (1.0 - t)
        + side * 0.026
        + (irregular - 0.5) * 0.020
    )

    half_width = (
        0.420 * g.power(1.0 - t, 0.90)
        + 0.023
        + (feathers["warp"] - 0.5) * 0.008
    )

    # The same rounded feather tips along both sides of the wedge.
    half_width = half_width * 0.86 + (1.0 - t * 0.7) * 0.085 * abs(
        g.math('SINE', t * 13.0 + v * 2.0 + (irregular - 0.5) * 6.0)
    )

    wedge = (
        g.step(start - 0.14, start + 0.09, u)
        * (1.0 - g.step(end - 0.045, end + 0.045, u))
        * (1.0 - g.step(
            half_width - 0.030,
            half_width + 0.030,
            abs(v - axis),
        ))
    )

    # Interrupted secondary dark bar with slight bilateral variation.
    bar_axis = -0.065 + 0.345 * (u + 0.63) + side * 0.031
    bar_axis = bar_axis + (feathers["warp"] - 0.5) * 0.072

    bar = (
        g.step(-0.89, -0.68, u)
        * (1.0 - g.step(
            -0.11 + side * 0.075,
            0.085 + side * 0.075,
            u,
        ))
        * g.band(v, bar_axis, 0.013, 0.073)
        * (0.38 + 0.62 * g.step(0.29, 0.61, irregular))
    )

    intrusion = g.maximum(wedge, bar * 0.0)

    return white_area, intrusion


def apply_patch(g, base, feathers, longitudinal, vertical,
                side, folded=False, exposure=1.0):
    area, wedge = patch_mask(
        g,
        longitudinal,
        vertical,
        feathers,
        side,
        folded,
    )

    white_tone = g.saturate(
        0.76
        + (feathers["tone"] - 0.5) * 0.30
        + (feathers["barb"] - 0.5) * 0.26
        + feathers["lip"] * 0.029
        - feathers["shade"] * 0.063
    )

    white = g.mix(
        white_tone,
        colour("white_low"),
        colour("white"),
    )

    white = g.mix(
        feathers["shaft"] * 0.17,
        white,
        colour("white_shaft"),
    )

    dark = plumage_tone(
        g, colour("wedge"), feathers, True
    )

    patch_colour = g.mix(wedge, white, dark)

    return g.mix(area * exposure, base, patch_colour)


# ---------------------------------------------------------------------
# Spread wing plumage and dusky underwing
# ---------------------------------------------------------------------

def wing_feather_material():
    g = ShaderGraph("Wing")

    tract, chord, span = g.attr("Flow")
    run, side, surface = g.attr("Region")

    underside = 1.0 - g.step(-0.48, -0.015, surface)
    outboard = g.step(6.8, 15.7, tract)

    patch_u = (
        (span - 109.0 - side * 0.8) / 55.5
        - 0.052 * (chord - 0.34)
    )

    patch_v = (
        (0.352 - chord) / 0.238
        + 0.055 * patch_u
        - 0.048 * patch_u * patch_u
    )

    coverts = feather_field(
        g,
        -patch_v * 2.53 + patch_u * 0.18,
        patch_u * 7.84 + chord * 0.24 + side * 0.17,
        5.17,
        True,
        True,
    )

    upper_covert = plumage_tone(
        g, colour("mantle"), coverts, True
    )

    fan = (
        tract
        + (1.0 - chord) * (0.17 + 0.16 * outboard)
        + 0.028 * side
    )

    quills = quill_field(g, fan, run, 14.76)

    wear = (
        g.step(0.59, 0.98, chord)
        * (0.48 + 0.52 * quills[4])
    )

    upper_flight = quill_colour(
        g,
        quills,
        "quill_low",
        "quill_high",
        "shaft",
        wear,
    )

    upper_edge = (
        0.599
        - 0.287 * outboard
        + (coverts["warp"] - 0.5) * 0.071
        + (coverts["lip"] - coverts["shade"]) * 0.018
    )

    flight_mask = g.step(
        -0.024, 0.032, chord - upper_edge
    )

    upper = g.mix(
        flight_mask, upper_covert, upper_flight
    )

    upper = apply_patch(
        g,
        upper,
        coverts,
        patch_u,
        patch_v,
        side,
        False,
        1.0 - g.step(0.59, 0.68, chord),
    )

    # Dusky grey-brown axillaries, coverts and flight feathers.
    under_covert = g.mix(
        coverts["tone"],
        colour("under_low"),
        colour("under_high"),
    )

    under_covert = g.mix(
        0.35, under_covert, colour("underwing")
    )

    under_covert = g.multiply(
        under_covert,
        1.0
        + (coverts["barb"] - 0.5) * 0.09
        + coverts["lip"] * 0.045
        - coverts["shade"] * 0.065,
    )

    middle = (
        g.step(46.0, 92.0, span)
        * (1.0 - g.step(143.0, 202.0, span))
        * g.step(0.10, 0.29, chord)
        * (1.0 - g.step(0.44, 0.63, chord))
    )

    under_covert = g.mix(
        middle * 0.48,
        under_covert,
        colour("under_middle"),
    )

    under_covert = g.mix(
        coverts["shaft"] * 0.11,
        under_covert,
        colour("under_shaft"),
    )

    under_flight = quill_colour(
        g,
        quills,
        "under_middle",
        "under_worn",
        "under_shaft",
    )

    under_flight = g.mix(
        0.34,
        under_flight,
        colour("under_quill"),
    )

    lower_edge = (
        0.604
        - outboard * 0.285
        + (coverts["warp"] - 0.5) * 0.066
    )

    lower_mask = g.step(
        -0.027, 0.034, chord - lower_edge
    )

    lower = g.mix(
        lower_mask, under_covert, under_flight
    )

    leading = 1.0 - g.step(0.0, 0.107, chord)

    lower = g.mix(
        leading * 0.36, lower, colour("under_low")
    )

    base = g.mix(underside, upper, lower)

    vane_mask = (
        flight_mask * (1.0 - underside)
        + lower_mask * underside
    )

    height = (
        coverts["height"] * (1.0 - vane_mask)
        + quills[5] * vane_mask
    )

    roughness = (
        0.724
        + (coverts["barb"] - 0.5) * 0.064
        + underside * 0.018
        - vane_mask * 0.076
    )

    roughness = g.minimum(
        0.85, g.maximum(0.60, roughness)
    )

    return g.finish(
        base,
        roughness,
        height,
        SPECIES["feathers"]["wing_bump"],
        0.56,
    )


# ---------------------------------------------------------------------
# Folded wing plumage
# ---------------------------------------------------------------------

def folded_feather_material():
    g = ShaderGraph("Fold")

    y, z, fraction = g.attr("Flow")
    side, section, lift = g.attr("Region")

    patch_u = (y - 6.0 - side * 0.56) / 41.5

    centre = (
        28.6
        - y * 0.094
        + 0.00051 * (y - 12.0) * (y - 12.0)
    )

    patch_v = (z - centre) / 14.5

    coverts = feather_field(
        g,
        patch_u * 2.93 - patch_v * 0.19,
        -patch_v * 3.73 + 0.16 * patch_u + side * 0.15,
        22.46,
        True,
        True,
    )

    covert = plumage_tone(
        g, colour("mantle"), coverts, True
    )

    cross = (
        -z
        + y * 0.071
        + 0.00057 * (y - 42.0) * (y - 42.0)
    )

    quills = quill_field(
        g,
        cross / 6.14 + y * 0.0027 + side * 0.023,
        y,
        27.81,
    )

    wear = g.step(52.0, 145.0, y)

    primary = quill_colour(
        g,
        quills,
        "quill_low",
        "quill_high",
        "shaft",
        wear,
    )

    primary_mask = (
        g.step(33.0, 89.0, y)
        * (0.53 + 0.47 * g.step(0.17, 0.68, fraction))
    )

    primary_mask = g.maximum(
        primary_mask, g.step(104.0, 140.0, y)
    )

    base = g.mix(primary_mask, covert, primary)

    # The lower covert tips disappear beneath the flank plumage.
    exposure = (
        g.step(0.06, 0.16, fraction)
        * (1.0 - g.step(0.88, 0.99, fraction))
        * g.step(-0.18, 0.40, lift)
        * (1.0 - g.step(0.43, 0.93, primary_mask))
    )

    base = apply_patch(
        g,
        base,
        coverts,
        patch_u,
        patch_v,
        side,
        True,
        exposure,
    )

    height = (
        coverts["height"] * (1.0 - primary_mask)
        + quills[5] * primary_mask
    )

    roughness = (
        0.728
        + (coverts["barb"] - 0.5) * 0.073
        - primary_mask * 0.071
    )

    roughness = g.minimum(
        0.85, g.maximum(0.60, roughness)
    )

    return g.finish(
        base,
        roughness,
        height,
        SPECIES["feathers"]["wing_bump"],
        0.56,
    )


# ---------------------------------------------------------------------
# Bill, eye, feet and claws
# ---------------------------------------------------------------------

def bill_material():
    g = ShaderGraph("Bill")

    length, height, lateral = g.attr("Flow")
    upper, lower, vertical = g.attr("Region")

    grain = g.noise(
        length / 12.4, height / 2.85, 4.13, 1.65
    )
    fine = g.noise(
        length / 4.6, height / 0.81, 6.21, 1.22
    )

    sheen = g.saturate(
        0.245
        + vertical * 0.21
        + (grain - 0.5) * 0.38
        + (fine - 0.5) * 0.11
    )

    base = g.mix(
        sheen, colour("bill"), colour("bill_light")
    )

    seam_height = -0.105 + (length - 18.0) * 0.0024

    seam = (
        g.band(height, seam_height, 0.055, 0.35)
        * g.step(0.65, 0.94, lateral)
        * g.step(2.4, 8.4, length)
    )

    base = g.mix(
        seam * 0.91, base, colour("bill_dark")
    )

    red = (
        g.band(height, seam_height, 0.045, 0.195)
        * g.step(0.78, 0.965, lateral)
        * g.step(15.0, 26.0, length)
        * (1.0 - g.step(35.5, 40.0, length))
    )

    mouth = g.mix(
        grain, colour("gape_dark"), colour("gape")
    )

    base = g.mix(red * 0.92, base, mouth)

    nostril = (
        g.band(length, 29.45, 0.69, 2.03)
        * g.band(height, 1.92, 0.135, 0.65)
        * g.step(0.43, 0.85, lateral)
    )

    base = g.mix(
        nostril * 0.89, base, colour("bill_dark")
    )

    base = g.mix(
        (1.0 - g.step(0.0, 5.0, length)) * 0.40,
        base,
        colour("bill_dark"),
    )

    return g.finish(
        base,
        0.455 + (grain - 0.5) * 0.078,
        0.50
        + (fine - 0.5) * 0.16
        - seam * 0.12
        - nostril * 0.18,
        0.000045,
        0.37,
    )


def eye_material():
    g = ShaderGraph("Eye")

    radius, dy, dz = g.attr("Flow")

    iris = (
        g.step(0.37, 0.53, radius)
        * (1.0 - g.step(0.75, 0.89, radius))
    )

    iris_grain = g.noise(
        dy / 1.5, dz / 1.5, 6.52, 1.2
    )

    base = g.mix(
        iris * (0.30 + iris_grain * 0.20),
        colour("pupil"),
        colour("iris"),
    )

    base = g.mix(
        g.step(0.73, 0.88, radius),
        base,
        colour("eye"),
    )

    lid = g.step(0.866, 0.957, radius)

    base = g.mix(lid, base, colour("lid"))

    # A convex low-roughness cornea supplies the natural catchlight.
    roughness = (
        (0.105 + radius * 0.042) * (1.0 - lid)
        + 0.665 * lid
    )

    return g.finish(base, roughness)


def foot_material():
    g = ShaderGraph("Foot")

    length, cross, vertical = g.attr("Flow")
    web, joint, digit = g.attr("Region")

    grain = g.noise(
        length * 2.3, cross * 5.4, 12.08, 1.7
    )

    fine = g.noise(
        length * 8.3, cross * 13.4, 15.77, 1.3
    )

    base = g.mix(
        g.saturate(
            0.23
            + (grain - 0.5) * 0.43
            + vertical * 0.073
            + digit * 0.14
        ),
        colour("foot"),
        colour("foot_light"),
    )

    base = g.mix(
        web * (1.0 - digit) * 0.57,
        base,
        colour("foot_shadow"),
    )

    base = g.mix(
        joint * (0.57 + grain * 0.20),
        base,
        colour("joint"),
    )

    distal = (
        g.step(0.72, 0.99, web)
        * g.step(0.62, 0.96, digit)
    )

    base = g.mix(
        distal * 0.32, base, colour("foot_shadow")
    )

    return g.finish(
        base,
        0.61 + (grain - 0.5) * 0.085,
        0.47
        + (fine - 0.5) * 0.21
        + digit * web * 0.08,
        0.000065,
        0.40,
    )


def claw_material():
    g = ShaderGraph("Claw")

    length, cross, vertical = g.attr("Flow")

    base = g.mix(
        g.step(0.16, 0.96, length),
        colour("claw"),
        colour("claw_tip"),
    )

    return g.finish(base, 0.51)


def make_materials():
    MATERIALS["Body"] = body_feather_material()
    MATERIALS["Wing"] = wing_feather_material()
    MATERIALS["Fold"] = folded_feather_material()
    MATERIALS["Eye"] = eye_material()
    MATERIALS["Bill"] = bill_material()
    MATERIALS["Foot"] = foot_material()
    MATERIALS["Claw"] = claw_material()

    previews = {
        "Body": "mantle",
        "Wing": "quill",
        "Fold": "mantle",
        "Eye": "eye",
        "Bill": "bill",
        "Foot": "foot",
        "Claw": "claw",
    }

    for key, material in MATERIALS.items():
        material.diffuse_color = colour(previews[key])
        material["texture_size"] = SPECIES["texture_size"]
        material["texture_set"] = SPECIES["name"]


# ---------------------------------------------------------------------
# Assembly and validation
# ---------------------------------------------------------------------

def body():
    builder = BirdMesh(
        SPECIES["name"],
        offset=SPECIES["flight_offset"],
    )

    make_body_surface(builder, False)
    make_bill(builder, False)
    make_eyes(builder, False, SPECIES["flight_segments"])
    make_feet(builder, False)

    return builder.finish()


def sitting():
    builder = BirdMesh(
        "Move_Sitting",
        SPECIES["sitting_origin"],
    )

    make_body_surface(builder, True)
    make_bill(builder, True)
    make_eyes(builder, True, SPECIES["sitting_segments"])
    make_feet(builder, True)

    obj = builder.finish()

    # Preserve the alternate-pose storage convention.
    obj["place"] = (0.0, 0.0, 0.0)
    obj["waterline"] = 0.0

    return obj


def build_bird():
    make_materials()

    main = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    for obj in (left, right, floating):
        obj.parent = main
        obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)

    objects = (main, left, right, floating)
    triangles = 0

    for obj in objects:
        mesh = obj.data
        mesh.update()
        mesh.calc_loop_triangles()

        count = len(mesh.loop_triangles)
        triangles += count

        attr = mesh.attributes.get("detail")

        assert attr is not None
        assert attr.domain == 'FACE'
        assert attr.data_type == 'FLOAT'
        assert len(mesh.uv_layers) == 0
        assert len(mesh.materials) == len(MATERIALS)
        assert len(obj.modifiers) == 0

        for name in ("Flow", "Region", "Anatomy", "FaceSpace"):
            attribute = mesh.attributes.get(name)

            assert attribute is not None
            assert attribute.domain == 'POINT'
            assert attribute.data_type == 'FLOAT_VECTOR'

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.normal_update()

        closed = all(edge.is_manifold for edge in bm.edges)
        consistent = all(edge.is_contiguous for edge in bm.edges)
        nondegenerate = all(
            face.calc_area() > 1e-14 for face in bm.faces
        )

        bm.free()

        assert closed, "Open surface in " + obj.name
        assert consistent, "Inconsistent normals in " + obj.name
        assert nondegenerate, "Degenerate face in " + obj.name

        obj["triangle_count"] = count

    for material in MATERIALS.values():
        shaders = [
            node for node in material.node_tree.nodes
            if node.type == 'BSDF_PRINCIPLED'
        ]

        assert len(shaders) == 1

    assert triangles <= 6600, (
        "Triangle budget exceeded: " + str(triangles)
    )

    main["total_triangles"] = triangles
    main["body_length_m"] = SPECIES["length"] * MM
    main["wingspan_m"] = SPECIES["span"] * MM
    main["bill_length_m"] = SPECIES["bill_length"] * MM
    main["atlas_resolution"] = SPECIES["texture_size"]

    return objects


build_bird()
