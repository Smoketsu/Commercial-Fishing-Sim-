import bpy
import bmesh
import mathutils
import math
import random


# All anatomical measurements are in millimetres.
# Colours are specified in sRGB.
SPECIES = {
    "name": "KittlitzsMurrelet",
    "seed": 27419,
    "unit": 0.001,
    "shoulder": (28.0, -22.0, 13.0),
    "sitting_origin": (0.0, 0.0, -0.300),
    "sitting_head_offset": (36.0, 59.5),
    "sitting_last_head_bottom": -54.0,
    "nose": (-110.65, 16.25),

    # Y, half width, ventral Z, dorsal Z, circumference samples.
    "head": [
        (-110.0,  4.60, 12.20, 20.80, 12),
        (-108.0,  8.95,  8.70, 25.15, 16),
        (-105.0, 12.65,  5.60, 29.05, 20),
        (-101.0, 15.40,  3.00, 32.45, 24),
        ( -97.0, 17.05,  1.25, 34.60, 24),
        ( -93.0, 17.90,  0.20, 35.55, 24),
        ( -88.0, 18.25, -0.60, 35.65, 24),
    ],
    "flight": [
        (-83.0, 18.35,  -2.00, 35.15, 24),
        (-78.0, 18.50,  -4.25, 34.30, 20),
        (-73.0, 19.05,  -7.10, 33.70, 20),
        (-68.0, 20.30, -10.75, 33.45, 20),
        (-63.0, 22.50, -15.10, 33.55, 20),
        (-57.0, 25.65, -20.30, 34.00, 20),
        (-51.0, 29.00, -24.95, 34.70, 24),
        (-44.0, 32.35, -29.00, 35.60, 24),
        (-36.0, 35.00, -32.30, 36.45, 24),
        (-28.0, 36.45, -34.60, 37.00, 24),
        (-21.0, 37.20, -35.90, 37.20, 24),
        (-14.0, 37.95, -36.65, 37.15, 24),
        ( -5.0, 38.40, -37.00, 36.75, 24),
        (  5.0, 38.55, -36.65, 35.90, 24),
        ( 16.0, 37.75, -35.50, 34.40, 24),
        ( 28.0, 35.55, -33.15, 32.20, 24),
        ( 40.0, 32.25, -29.20, 29.20, 24),
        ( 51.0, 28.80, -24.60, 25.90, 24),
        ( 61.0, 25.30, -19.70, 22.60, 24),
        ( 70.0, 22.20, -14.90, 19.15, 20),
        ( 78.0, 19.65, -10.00, 15.95, 20),
        ( 85.0, 17.70,  -5.30, 13.30, 20),
        ( 91.0, 16.55,  -1.20, 11.45, 20),
        ( 98.0, 15.95,   2.35, 10.00, 24),
        (105.0, 15.90,   4.70,  9.40, 32),
        (113.0, 15.70,   6.15,  9.15, 32),
        (119.0, 15.05,   7.00,  9.00, 32),
    ],

    # Dorsal Y,Z, ventral Y,Z, half width, circumference samples.
    # The oblique ring planes carry the head back into a full nape
    # and a high, rounded breast.
    "sitting": [
        (-47.2, 94.65, -51.60,  57.90, 18.45, 20),
        (-42.5, 93.25, -50.30,  56.50, 18.60, 20),
        (-38.2, 90.80, -49.95,  54.80, 18.65, 20),
        (-34.8, 87.40, -50.40,  52.80, 18.85, 20),
        (-32.1, 83.30, -51.30,  50.40, 19.20, 20),
        (-29.9, 78.60, -52.80,  47.40, 19.85, 20),
        (-27.9, 73.30, -54.95,  44.10, 20.85, 20),
        (-26.0, 68.20, -57.60,  40.20, 22.30, 20),
        (-23.8, 63.30, -60.55,  35.80, 24.10, 20),
        (-21.5, 58.70, -63.45,  30.60, 26.25, 20),
        (-18.6, 54.40, -65.55,  24.60, 28.70, 24),
        (-15.0, 50.65, -66.30,  17.80, 31.10, 28),
        (-10.7, 47.35, -65.45,  10.00, 33.15, 32),
        ( -5.8, 44.35, -63.15,   2.60, 34.90, 36),
        (  0.0, 41.95, -59.00,  -5.80, 36.35, 36),
        (  7.0, 40.05, -52.00, -14.10, 37.45, 36),
        ( 16.0, 38.85, -41.00, -21.40, 38.20, 36),
        ( 25.0, 38.15, -28.00, -26.60, 38.65, 36),
        ( 34.0, 37.65, -13.00, -29.50, 38.55, 36),
        ( 43.0, 36.95,   4.00, -30.00, 37.65, 36),
        ( 51.0, 36.10,  19.00, -28.40, 36.15, 36),
        ( 58.0, 34.95,  32.00, -25.20, 34.00, 36),
        ( 65.0, 33.40,  44.00, -20.70, 31.45, 36),
        ( 71.0, 31.60,  55.00, -15.40, 28.75, 36),
        ( 77.0, 29.80,  65.00,  -9.20, 25.90, 36),
        ( 82.0, 28.35,  73.50,  -2.60, 23.35, 36),
        ( 87.0, 27.20,  81.00,   4.00, 20.95, 36),
        ( 92.0, 26.65,  88.00,   9.90, 18.95, 36),
        ( 97.0, 26.55,  94.50,  15.15, 17.20, 36),
        (101.5, 26.90, 100.20,  19.15, 16.10, 32),
        (106.0, 27.70, 105.60,  22.65, 15.55, 32),
        (111.0, 29.05, 111.00,  25.95, 15.15, 32),
        (116.0, 30.50, 116.00,  28.35, 14.60, 32),
    ],

    "shoulder_swell": {
        "amplitude": 3.15,
        "centre": -24.0,
        "length": 23.5,
        "latitude": 0.384,
        "width": 0.145,
        "mantle": 1.05,
    },

    "tail": {
        "flight_flat": (91.0, 113.0),
        "sitting_flat": (95.0, 111.0),
        "flight_begin": 88.0,
        "sitting_begin": 92.0,
        "tip_offsets": [
            -4.80, -2.65, -3.05, -1.12, -1.85, 0.05, -0.83, 0.96,
            -0.24, 0.82, -0.90, 0.25, -1.65, -0.98, -3.10, -2.40,
            -4.65
        ],
    },

    "eye": {
        "y": -97.75,
        "z": 20.50,
        "radius_y": 2.91,
        "radius_z": 2.80,
        "dome": 0.54,
        "rim_depth": 0.14,
        "back_depth": 1.35,
        "segments": 12,
    },

    # Y, half width, lower Z, meeting Z, upper Z.
    "bill": [
        (-119.65, 0.42, 15.62, 15.89, 16.20),
        (-118.10, 0.94, 15.24, 15.94, 16.93),
        (-115.45, 1.46, 14.80, 16.06, 17.74),
        (-112.10, 2.06, 14.18, 16.20, 18.75),
        (-108.05, 2.72, 13.75, 16.38, 19.62),
    ],
    "bill_tip": (-120.0, 15.83),
    "bill_back": (-106.70, 16.60),
    "bill_segments": 8,

    # Leading X,Y, trailing X,Y, depth, camber, feather coordinate.
    "wing_root": (8.0, -17.0, 13.0),
    "wing_tip": (215.0, 5.15, 12.85),
    "wing_outline": [
        ( 10.0, -25.00,  10.5, -10.00,  6.20, 0.65, -2.00),
        ( 13.0, -31.80,  13.8,  -4.50,  9.40, 1.15, -1.70),
        ( 19.0, -36.80,  20.6,   2.40, 12.15, 1.80, -1.30),
        ( 27.0, -39.50,  28.7,   7.20, 12.60, 2.25, -0.70),
        ( 36.0, -41.10,  37.6,   9.00, 11.10, 2.65,  0.00),
        ( 42.0, -41.65,  44.0,   9.00, 10.05, 2.80,  0.52),
        ( 48.0, -42.05,  50.4,   8.05,  9.35, 2.85,  1.00),
        ( 54.0, -42.40,  57.0,   8.00,  8.95, 2.90,  1.52),
        ( 60.0, -42.80,  63.5,   6.95,  8.65, 2.95,  2.00),
        ( 66.0, -43.20,  70.2,   6.90,  8.40, 2.95,  2.51),
        ( 72.0, -43.50,  77.1,   5.45,  8.20, 2.90,  3.00),
        ( 78.0, -43.80,  84.1,   5.30,  8.10, 2.85,  3.51),
        ( 84.0, -44.05,  91.4,   3.30,  8.00, 2.75,  4.00),
        ( 92.0, -44.10, 100.3,   3.35,  7.90, 2.65,  4.52),
        ( 99.0, -43.90, 110.4,   3.05,  7.60, 2.55,  5.00),
        (106.0, -43.40, 122.8,   4.65,  7.20, 2.40,  5.55),
        (113.0, -42.55, 135.0,   4.45,  6.90, 2.30,  6.00),
        (120.0, -41.30, 148.5,   7.25,  6.55, 2.15,  6.76),
        (127.0, -40.05, 148.0,   4.80,  6.20, 2.05,  7.00),
        (134.0, -38.45, 164.0,   9.15,  5.85, 1.95,  7.77),
        (141.0, -36.65, 163.4,   6.20,  5.55, 1.85,  8.00),
        (149.0, -34.40, 179.0,  10.75,  5.20, 1.75,  8.77),
        (156.0, -32.00, 178.3,   7.35,  4.85, 1.65,  9.00),
        (164.0, -29.05, 193.0,  11.65,  4.50, 1.55,  9.77),
        (171.0, -25.90, 192.2,   7.80,  4.10, 1.45, 10.00),
        (179.0, -22.00, 205.0,  11.15,  3.75, 1.30, 10.78),
        (186.0, -18.20, 204.2,   7.05,  3.35, 1.15, 11.00),
        (194.0, -13.55, 212.0,   9.15,  2.95, 1.00, 11.75),
        (201.0,  -8.30, 211.4,   5.35,  2.55, 0.82, 12.00),
        (208.0,  -3.00, 214.2,   8.65,  2.10, 0.62, 12.58),
        (212.7,   1.00, 214.8,   7.15,  1.60, 0.36, 12.90),
    ],

    # Extra trailing-edge pairs soften the projecting primary tips.
    # Keys identify the station at the beginning of each edge interval.
    # Each tuple contains X,Y and the interpolation fraction for shading.
    "primary_edges": {
        16: [(142.5, 7.22, 0.56), (147.0, 7.72, 0.89)],
        18: [(156.5, 8.53, 0.53), (162.3, 9.52, 0.89)],
        20: [(171.6, 9.95, 0.53), (177.2, 11.02, 0.88)],
        22: [(186.0, 10.90, 0.52), (191.3, 11.88, 0.88)],
        24: [(199.0, 10.72, 0.53), (203.5, 11.42, 0.88)],
        26: [(209.8, 9.40, 0.70)],
    },

    # Chord fraction, signed thickness factor, dorsal interpolation.
    "wing_section": [
        (0.000,  0.000, 0.50),
        (0.030,  0.291, 0.93),
        (0.135,  0.470, 1.00),
        (0.290,  0.500, 1.00),
        (0.475,  0.415, 1.00),
        (0.665,  0.285, 1.00),
        (0.905,  0.156, 1.00),
        (1.000,  0.104, 0.92),
        (1.000, -0.104, 0.08),
        (0.905, -0.132, 0.00),
        (0.665, -0.174, 0.00),
        (0.290, -0.335, 0.00),
        (0.135, -0.422, 0.00),
        (0.030, -0.280, 0.07),
    ],

    "wing": {
        "plane_z": 12.10,
        "root_z": 13.00,
        "trailing_half_depth": 0.96,
        "trailing_min_half_depth": 0.48,
        "root_rounding": (8.0, 31.0),
        "outer_taper": (115.0, 215.0),
        "span_wave": 0.56,
        "primary_relief": 0.28,
    },

    "folded": {
        "start": -38.0,
        "full": -10.0,
        "taper": 48.0,
        "finish": 111.0,
        "upper_front": 0.155,
        "lower_front": 0.575,
        "upper_rear": 0.070,
        "lower_rear": 0.292,
        "swell": 3.10,
        "lip": 0.80,
        "tip_lift": 4.80,
    },

    "feather": {
        "head_pitch": 3.45,
        "body_pitch": 7.15,
        "head_width": 3.65,
        "body_width": 7.05,
        "head_arc": 55.0,
        "body_arc": 115.0,
        "covert_pitch": 8.25,
        "covert_width": 8.80,
        "body_bump": 0.000135,
        "wing_bump": 0.000130,
        "bill_bump": 0.000023,
    },

    "colours": {
        "dark":         (48,  40,  32),
        "brown":        (88,  70,  50),
        "grey_brown":   (117, 105,  87),
        "ochre":        (158, 129,  88),
        "buff":         (190, 163, 119),
        "sand":         (206, 184, 146),
        "cream":        (221, 208, 182),
        "face":         (212, 194, 162),
        "face_shadow":  (116,  96,  70),
        "throat":       (222, 211, 190),
        "belly_shadow": (198, 195, 184),
        "white":        (229, 228, 222),
        "wing_dark":    (58,  53,  47),
        "wing_mid":     (85,  77,  66),
        "wing_light":   (116, 105,  89),
        "wing_edge":    (151, 134, 110),
        "wing_under":   (78,  72,  64),
        "covert_dark":  (76,  65,  51),
        "covert_buff":  (185, 157, 113),
        "shaft":        (143, 129, 106),
        "eye":          (30,  28,  27),
        "eye_rim":      (48,  41,  34),
        "bill":         (48,  45,  40),
        "bill_tip":     (33,  31,  29),
        "bill_lower":   (65,  59,  49),
        "gape":         (31,  29,  27),
    },
}


S = SPECIES
U = S["unit"]
TAU = math.pi * 2.0
random.seed(S["seed"])


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smooth(a, b, x):
    if a == b:
        return float(x >= b)
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def gaussian(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def linear_colour(rgb):
    def channel(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return tuple(channel(v) for v in rgb) + (1.0,)


COL = {key: linear_colour(value) for key, value in S["colours"].items()}
ATTRIBUTE_NAMES = ("plume", "pigment", "pinion", "vane")
MATERIALS = {}


class BirdMesh:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = origin
        self.vertices = []
        self.faces = []
        self.face_material = []
        self.detail = []
        self.smoothing = []
        self.attributes = {key: [] for key in ATTRIBUTE_NAMES}
        self.slots = []

    def point(self, xyz, plume=(0.0, 0.0, 0.0),
              pigment=(0.0, 0.0, 0.0), pinion=(0.0, 0.0, 0.0),
              vane=(0.0, 0.0, 0.0)):
        index = len(self.vertices)
        self.vertices.append(tuple(v * U for v in xyz))
        for key, value in zip(ATTRIBUTE_NAMES, (plume, pigment, pinion, vane)):
            self.attributes[key].append(tuple(float(v) for v in value))
        return index

    def face(self, indices, material="body", detail=0.2, smooth_face=True):
        ids = tuple(dict.fromkeys(indices))
        if len(ids) < 3:
            return
        if material not in self.slots:
            self.slots.append(material)
        self.faces.append(ids)
        self.face_material.append(self.slots.index(material))
        self.detail.append(float(detail))
        self.smoothing.append(smooth_face)

    def bridge(self, a, b, material="body", detail=0.2):
        na, nb = len(a), len(b)
        i = j = 0
        while i < na or j < nb:
            p = (i + 1) * nb
            q = (j + 1) * na
            if i < na and j < nb and p == q:
                self.face((a[i % na], a[(i + 1) % na],
                           b[(j + 1) % nb], b[j % nb]), material, detail)
                i += 1
                j += 1
            elif i < na and (j >= nb or p < q):
                self.face((a[i % na], a[(i + 1) % na],
                           b[j % nb]), material, detail)
                i += 1
            else:
                self.face((a[i % na], b[(j + 1) % nb],
                           b[j % nb]), material, detail)
                j += 1

    def cap(self, pole, ring, start=True, material="body",
            detail=0.2, smooth_face=True):
        for i, a in enumerate(ring):
            b = ring[(i + 1) % len(ring)]
            ids = (pole, b, a) if start else (pole, a, b)
            self.face(ids, material, detail, smooth_face)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)

        for key in self.slots:
            mesh.materials.append(MATERIALS[key])
        mesh.update()

        for poly, slot, sm in zip(mesh.polygons, self.face_material,
                                  self.smoothing):
            poly.material_index = slot
            poly.use_smooth = sm

        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        detail.data.foreach_set("value", self.detail)

        for key, values in self.attributes.items():
            layer = mesh.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
            layer.data.foreach_set("vector", [c for v in values for c in v])

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        if any(not e.is_manifold for e in bm.edges):
            bm.free()
            raise RuntimeError("Unclosed surface in " + self.name)

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin
        return obj


def common_head(sit):
    dy, dz = S["sitting_head_offset"] if sit else (0.0, 0.0)
    rows = []
    for i, (y, w, lo, hi, n) in enumerate(S["head"]):
        bottom_y = y + dy
        if sit and i == len(S["head"]) - 1:
            bottom_y = S["sitting_last_head_bottom"]
        rows.append((y + dy, hi + dz, bottom_y, lo + dz, w, n))
    return rows


def head_skin_x(y, z):
    rows = S["head"]
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        if a[0] <= y <= b[0]:
            f = (y - a[0]) / (b[0] - a[0])
            width = lerp(a[1], b[1], f)
            lo = lerp(a[2], b[2], f)
            hi = lerp(a[3], b[3], f)
            k = clamp((2.0 * z - hi - lo) / (hi - lo), -1.0, 1.0)
            n = min(a[4], b[4])
            step = TAU / n
            angle = math.acos(k)
            q = min(int(angle / step), n // 2 - 1)
            a0, a1 = q * step, (q + 1) * step
            c0, c1 = math.cos(a0), math.cos(a1)
            mix = clamp((k - c0) / (c1 - c0))
            return width * lerp(math.sin(a0), math.sin(a1), mix)
    return 0.0


def add_eyes(m, sit):
    dy, dz = S["sitting_head_offset"] if sit else (0.0, 0.0)
    eye = S["eye"]
    n = eye["segments"]

    for side in (-1, 1):
        def eye_point(r, angle, depth):
            yy = eye["y"] + eye["radius_y"] * r * math.cos(angle)
            zz = eye["z"] + eye["radius_z"] * r * math.sin(angle)
            xx = head_skin_x(yy, zz) + depth
            return m.point(
                (side * xx, yy + dy, zz + dz),
                plume=(r, r * math.cos(angle), r * math.sin(angle)),
            )

        centre = eye_point(0.0, 0.0, eye["dome"])
        inner = []
        outer = []

        for i in range(n):
            t = TAU * i / n
            inner.append(eye_point(0.64, t, eye["dome"] * 0.65))
            outer.append(eye_point(1.055, t, -eye["rim_depth"]))

        back = eye_point(0.0, 0.0, -eye["back_depth"])
        m.cap(centre, inner, True, "eye", 1.0)
        m.bridge(inner, outer, "eye", 1.0)
        m.cap(back, outer, False, "eye", 1.0, False)


def add_bill(m, sit):
    dy, dz = S["sitting_head_offset"] if sit else (0.0, 0.0)
    tip_y, tip_z = S["bill_tip"]
    tip = m.point((0.0, tip_y + dy, tip_z + dz))
    previous = None
    length = S["bill_back"][0] - tip_y
    n = S["bill_segments"]

    for y, w, lower, seam, upper in S["bill"]:
        ring = []
        for i in range(n):
            t = TAU * i / n
            sn, cs = math.sin(t), math.cos(t)
            h = upper - seam if cs >= 0.0 else seam - lower
            z = seam + h * cs
            x = w * sn * (1.0 - 0.085 * max(0.0, cs))
            ring.append(m.point(
                (x, y + dy, z + dz),
                plume=((y - tip_y) / length, cs, sn),
                pigment=(y - tip_y, z - seam, x),
            ))

        if previous is None:
            m.cap(tip, ring, True, "bill", 0.45)
        else:
            m.bridge(previous, ring, "bill", 0.45)
        previous = ring

    y, z = S["bill_back"]
    back = m.point((0.0, y + dy, z + dz), plume=(1.0, 0.0, 0.0))
    m.cap(back, previous, False, "bill", 0.45)


def folded_profile(y, mid_y, a):
    f = S["folded"]
    along = 0.42 * y + 0.58 * mid_y
    progress = clamp((along - f["start"]) / (f["finish"] - f["start"]))
    distal = smooth(f["taper"], f["finish"], along)

    upper = lerp(f["upper_front"], f["upper_rear"], distal)
    lower = lerp(f["lower_front"], f["lower_rear"], distal)
    upper += 0.036 * math.sin(math.pi * progress)
    lower -= 0.018 * progress

    v = (a - upper) / max(0.085, lower - upper)
    front = f["start"] + 10.5 * (2.0 * v - 0.90) ** 2
    active = smooth(front, f["full"], along)
    active *= 1.0 - smooth(f["finish"] - 9.5, f["finish"], along)

    blend = smooth(-0.075, 0.105, v)
    blend *= 1.0 - smooth(0.87, 1.085, v)

    contour = max(0.0, math.sin(math.pi * clamp(v))) ** 0.80
    lip = gaussian(v, 0.81, 0.145)
    thickness = active * (f["swell"] * contour + f["lip"] * lip)
    thickness *= 1.0 - 0.28 * distal

    lift = f["tip_lift"] * active * distal * contour
    mask = active * blend

    chord = clamp(
        0.035 + 0.995 * progress
        + 0.125 * (v - 0.48)
        - 0.055 * math.sin(math.pi * progress)
    )
    feather_index = 0.55 + 7.65 * v + 1.40 * progress
    return thickness, lift, mask, chord, feather_index


def add_trunk(m, sit):
    rows = common_head(sit)

    if sit:
        rows.extend(S["sitting"])
    else:
        rows.extend((y, top, y, bottom, w, n)
                    for y, w, bottom, top, n in S["flight"])

    dy, dz = S["sitting_head_offset"] if sit else (0.0, 0.0)
    nose_y, nose_z = S["nose"]
    first_y = nose_y + dy
    first_z = nose_z + dz

    pole = m.point(
        (0.0, first_y, first_z),
        plume=(0.0, 0.48, 0.0),
        pigment=(1.0, 0.0, 0.0),
    )

    previous = None
    last_mid = (first_y, first_z)
    distance = 0.0
    tail = S["tail"]
    flatten = tail["sitting_flat"] if sit else tail["flight_flat"]
    tail_start = tail["sitting_begin"] if sit else tail["flight_begin"]

    for row_index, (ty, tz, by, bz, width, n) in enumerate(rows):
        mid_y = 0.5 * (ty + by)
        mid_z = 0.5 * (tz + bz)
        distance += math.hypot(mid_y - last_mid[0], mid_z - last_mid[1])
        last_mid = (mid_y, mid_z)

        head_weight = 1.0 - smooth(25.0, 53.0, distance)
        tail_weight = smooth(tail_start - 8.0, tail_start + 12.0, mid_y)
        rect = smooth(flatten[0], flatten[1], mid_y)
        last = row_index == len(rows) - 1
        ring = []

        for i in range(n):
            t = TAU * i / n
            sn, cs = math.sin(t), math.cos(t)
            a = min(i, n - i) * 2.0 / n
            side = 1.0 if sn >= 0.0 else -1.0

            tri_x = (2.0 / math.pi) * math.asin(clamp(sn, -1.0, 1.0))
            fan_z = math.copysign(
                max(0.0, 1.0 - abs(tri_x) ** 5) ** 0.40, cs
            )

            sx = lerp(sn, tri_x, rect)
            cz = lerp(cs, fan_z, rect)

            x = width * sx
            y = mid_y + 0.5 * (ty - by) * cz
            z = mid_z + 0.5 * (tz - bz) * cz

            wing_mask = 0.0
            chord = 0.0
            feather_index = 0.0

            if sit:
                thickness, lift, wing_mask, chord, feather_index = (
                    folded_profile(y, mid_y, a)
                )
                x += side * thickness * abs(sn)
                z += 0.55 * thickness * cs + lift
                y += 0.55 * thickness * smooth(55.0, 100.0, mid_y)
            else:
                sh = S["shoulder_swell"]
                root = gaussian(y, sh["centre"], sh["length"])
                bulge = sh["amplitude"] * root
                bulge *= gaussian(a, sh["latitude"], sh["width"])
                mantle = sh["mantle"] * root * gaussian(a, 0.25, 0.15)
                x += sn * (bulge + mantle)
                z += cs * (0.60 * bulge + mantle)

            if last:
                j = int(round((tri_x + 1.0) * 8.0))
                j = max(0, min(16, j))
                y += tail["tip_offsets"][j]
                z += 0.12 * math.cos(j * math.pi) * (1.0 - abs(tri_x))

            outer = smooth(0.44, 0.74, abs(sx))
            ventral = smooth(0.445, 0.66, a)
            tail_white = tail_weight * max(outer, ventral)

            local_length = distance
            local_length += 0.90 * math.sin(2.0 * t) * (1.0 - head_weight)
            local_length += 0.42 * math.sin(3.0 * t + distance * 0.039)

            ring.append(m.point(
                (x, y, z),
                plume=(local_length, a, sn),
                pigment=(head_weight, tail_weight, tail_white),
                pinion=(feather_index, chord, wing_mask),
                vane=(y, a * 108.0, 1.0),
            ))

        if previous is None:
            m.cap(pole, ring, True, "body", 0.45)
        else:
            start_face = len(m.faces)
            m.bridge(previous, ring, "body", 0.2)

            if distance < 35.0:
                for fi in range(start_face, len(m.faces)):
                    indices = m.faces[fi]
                    lat = sum(m.attributes["plume"][v][1]
                              for v in indices) / len(indices)
                    if 0.18 < lat < 0.82:
                        m.detail[fi] = 0.45

        previous = ring

    n = len(previous)
    quarter = n // 4
    for j in range(-quarter, quarter):
        top0 = previous[j % n]
        top1 = previous[(j + 1) % n]
        bottom0 = previous[(n // 2 - j) % n]
        bottom1 = previous[(n // 2 - j - 1) % n]
        m.face((top0, top1, bottom1, bottom0), "body", 0.2, False)


def body():
    mesh = BirdMesh(S["name"])
    add_trunk(mesh, False)
    add_eyes(mesh, False)
    add_bill(mesh, False)
    return mesh.finish()


def wing(side):
    shoulder = S["shoulder"]
    origin = (side * shoulder[0] * U, shoulder[1] * U, shoulder[2] * U)
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    m = BirdMesh(name, origin)
    wd = S["wing"]
    outline = S["wing_outline"]

    def point(x, y, z, k, fraction, upper):
        return m.point(
            (side * (x - shoulder[0]), y - shoulder[1], z - shoulder[2]),
            plume=(x, fraction, side * upper),
            pinion=(k, fraction, 1.0),
            vane=(x, y, upper),
        )

    def station_height(lx, k, f):
        outer = smooth(*wd["outer_taper"], lx)
        root = smooth(*wd["root_rounding"], lx)
        z = lerp(wd["root_z"], wd["plane_z"], root)
        z += wd["span_wave"] * math.sin((lx - 26.0) * math.pi / 88.0)
        z += 0.70 * outer
        z += (wd["primary_relief"] * outer
              * math.sin(math.pi * (k + 0.12))
              * smooth(0.38, 0.98, f))
        return z

    def trailing_depth(lx):
        outer = smooth(*wd["outer_taper"], lx)
        root = smooth(*wd["root_rounding"], lx)
        return lerp(wd["trailing_half_depth"],
                    wd["trailing_min_half_depth"], outer) * lerp(0.70, 1.0, root)

    def connect_primary(a, b, station, controls):
        for i in range(len(a)):
            if i in (6, 7, 8):
                continue
            j = (i + 1) % len(a)
            m.face((a[i], a[j], b[j], b[i]), "wing")

        s0 = outline[station]
        s1 = outline[station + 1]
        tops = [a[7]]
        bottoms = [a[8]]

        for x, y, f in controls:
            lx = lerp(s0[0], s1[0], f)
            k = lerp(s0[6], s1[6], f)
            z = station_height(lx, k, 1.0)
            h = trailing_depth(lx)
            tops.append(point(x, y, z + h, k, 1.0, 0.92))
            bottoms.append(point(x, y, z - h, k, 1.0, 0.08))

        tops.append(b[7])
        bottoms.append(b[8])

        for j in range(len(tops) - 1):
            m.face((tops[j], bottoms[j], bottoms[j + 1], tops[j + 1]),
                   "wing", 0.2, False)

        # Split the dorsal and ventral strips at the intermediate tip
        # vertices while retaining a continuous solid trailing edge.
        pivot = 1
        for j in range(pivot):
            m.face((a[6], tops[j], tops[j + 1]), "wing")
            m.face((a[9], bottoms[j + 1], bottoms[j]), "wing")

        m.face((a[6], tops[pivot], b[6]), "wing")
        m.face((a[9], b[9], bottoms[pivot]), "wing")

        for j in range(pivot, len(tops) - 1):
            m.face((b[6], tops[j], tops[j + 1]), "wing")
            m.face((b[9], bottoms[j + 1], bottoms[j]), "wing")

    root = point(*S["wing_root"], -2.25, 0.45, 0.50)
    previous = None

    for index, (lx, ly, tx, ty, depth, camber, k) in enumerate(outline):
        ring = []
        outer = smooth(*wd["outer_taper"], lx)

        for f, profile, upper in S["wing_section"]:
            x = lerp(lx, tx, f)
            y = lerp(ly, ty, f)

            arch = camber * max(0.0, math.sin(math.pi * f)) ** 1.12
            arch *= 1.0 - 0.16 * f
            dz = profile * depth

            if f > 0.89:
                dz = math.copysign(
                    lerp(abs(dz), trailing_depth(lx), smooth(0.89, 1.0, f)),
                    profile
                )

            z = station_height(lx, k, f) + arch + dz
            feather = k + (1.0 - f) * (0.24 + 0.20 * outer)
            feather += 0.074 * math.sin(math.pi * f) * math.sin(k * 0.71)

            ring.append(point(x, y, z, feather, f, upper))

        if previous is None:
            m.cap(root, ring, True, "wing")
        elif index - 1 in S["primary_edges"]:
            connect_primary(previous, ring, index - 1,
                            S["primary_edges"][index - 1])
        else:
            m.bridge(previous, ring, "wing")

        previous = ring

    tip = point(*S["wing_tip"], 13.0, 0.88, 0.50)
    m.cap(tip, previous, False, "wing")
    return m.finish()


def sitting():
    mesh = BirdMesh("Move_Sitting", S["sitting_origin"])
    add_trunk(mesh, True)
    add_eyes(mesh, True)
    add_bill(mesh, True)
    obj = mesh.finish()
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# -------------------------------------------------------------------------
# Feather materials
# -------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.links = self.tree.links
        self.count = 0
        self.attributes = {}

        self.out = self.node("ShaderNodeOutputMaterial", "Surface")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", "Surface finish")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.connect(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

    def node(self, kind, label=""):
        node = self.nodes.new(kind)
        if label:
            node.label = label
        i = self.count
        self.count += 1
        node.location = ((i // 15) * 218.0, -(i % 15) * 185.0)
        return node

    def connect(self, source, target):
        if isinstance(source, (int, float)):
            target.default_value = float(source)
        elif isinstance(source, (tuple, list)):
            target.default_value = source
        else:
            self.links.new(source, target)

    def attribute(self, name):
        if name in self.attributes:
            return self.attributes[name]
        node = self.node("ShaderNodeAttribute", name)
        node.attribute_name = name
        sep = self.node("ShaderNodeSeparateXYZ", name + " components")
        self.connect(node.outputs["Vector"], sep.inputs[0])
        result = tuple(sep.outputs[i] for i in range(3))
        self.attributes[name] = result
        return result

    def math(self, operation, a, b=None, c=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        self.connect(a, node.inputs[0])
        if b is not None:
            self.connect(b, node.inputs[1])
        if c is not None:
            self.connect(c, node.inputs[2])
        return node.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def mad(self, a, b, c):
        return self.math('MULTIPLY_ADD', a, b, c)

    def div(self, a, b):
        return self.math('DIVIDE', a, b)

    def abs(self, x):
        return self.math('ABSOLUTE', x)

    def fract(self, x):
        return self.math('FRACT', x)

    def floor(self, x):
        return self.math('FLOOR', x)

    def sin(self, x):
        return self.math('SINE', x)

    def maximum(self, x, y):
        return self.math('MAXIMUM', x, y)

    def minimum(self, x, y):
        return self.math('MINIMUM', x, y)

    def saturate(self, x):
        return self.minimum(self.maximum(x, 0.0), 1.0)

    def invert(self, x):
        return self.sub(1.0, x)

    def blend(self, a, b, factor):
        return self.mad(self.sub(b, a), factor, a)

    def smooth(self, x, a, b):
        t = self.saturate(self.div(self.sub(x, a), self.sub(b, a)))
        return self.mul(self.mul(t, t), self.mad(t, -2.0, 3.0))

    def vector(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ")
        for index, value in enumerate((x, y, z)):
            self.connect(value, node.inputs[index])
        return node.outputs[0]

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.55, label=""):
        node = self.node("ShaderNodeTexNoise", label)
        node.noise_dimensions = '3D'
        self.connect(self.vector(x, y, z), node.inputs["Vector"])
        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = 0.0
        return node.outputs["Fac"]

    def mix(self, a, b, factor):
        node = self.node("ShaderNodeMix")
        node.data_type = 'RGBA'
        node.blend_type = 'MIX'
        node.clamp_factor = True
        self.connect(factor, node.inputs[0])
        self.connect(a, node.inputs[6])
        self.connect(b, node.inputs[7])
        return node.outputs[2]

    def finish(self, colour, roughness, height=None,
               distance=0.0001, strength=0.25):
        self.connect(colour, self.bsdf.inputs["Base Color"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])

        if height is not None:
            bump = self.node("ShaderNodeBump", "Soft vane relief")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.connect(height, bump.inputs["Height"])
            self.connect(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        x = ((self.count // 15) + 2) * 218.0
        self.bsdf.location = (x, 0.0)
        self.out.location = (x + 365.0, 0.0)
        return self.mat


def feather_rows(g, along, across, side, irregularity):
    # Staggered overlapping feather rows. Both neighbouring rows are
    # evaluated so the colour changes at the curved end of each vane.
    drift = g.noise(
        g.mul(along, 0.48), g.mul(across, 0.61),
        g.mad(side, 2.35, 8.10), 2.0, 0.53, "Feather direction"
    )
    wander = g.noise(
        g.mul(along, 0.74), g.mul(across, 0.43),
        g.mad(side, 1.90, 19.40), 2.0, 0.54, "Uneven feather spacing"
    )

    u = g.add(along, g.mul(g.sub(drift, 0.50), irregularity))
    v = g.add(across, g.mul(g.sub(wander, 0.50), 0.94))
    row = g.floor(u)
    phase = g.fract(u)

    def row_data(r):
        stagger = g.add(
            g.mul(r, 0.495),
            g.mul(g.sin(g.mad(r, 1.873, 0.67)), 0.165)
        )
        transverse = g.add(v, stagger)
        cell = g.floor(transverse)
        dx = g.mul(g.sub(g.fract(transverse), 0.50), 2.0)

        variation = g.noise(
            g.mad(cell, 2.47, 4.2),
            g.mad(r, 2.03, 15.6),
            g.mad(side, 0.18, 5.2),
            0.5, 0.5, "Individual feather"
        )
        curve = g.maximum(g.sub(1.0, g.mul(dx, dx)), 0.0)
        edge = g.mad(curve, 0.49, 0.105)
        edge = g.add(edge, g.mul(g.sub(variation, 0.50), 0.29))
        edge = g.add(edge, g.mul(g.sub(wander, 0.50), 0.125))
        tone = g.mul(g.sub(variation, 0.5), g.mad(curve, 0.76, 0.24))
        return edge, tone, curve, variation

    edge, tone_a, centre_a, variation_a = row_data(row)
    _, tone_b, centre_b, variation_b = row_data(g.add(row, 1.0))

    delta = g.sub(phase, edge)
    next_row = g.smooth(delta, -0.090, 0.105)
    tone = g.blend(tone_a, tone_b, next_row)
    centre = g.blend(centre_a, centre_b, next_row)
    individual = g.blend(variation_a, variation_b, next_row)

    shadow = g.mul(
        g.smooth(delta, -0.035, 0.065),
        g.invert(g.smooth(delta, 0.065, 0.255))
    )
    shadow = g.mul(shadow, g.mad(centre_a, 0.76, 0.24))

    pale = g.mul(
        g.smooth(delta, -0.290, -0.105),
        g.invert(g.smooth(delta, -0.105, 0.060))
    )
    pale = g.mul(pale, g.mad(centre_a, 0.65, 0.35))

    relief = g.add(g.mul(centre, 0.13), g.mul(pale, 0.32))
    relief = g.sub(relief, g.mul(shadow, 0.35))
    relief = g.add(relief, g.mul(tone, 0.32))

    return tone, pale, shadow, relief, drift, centre, individual


def flight_feathers(g, k, chord, span, lateral, upper, folded=False):
    f = S["feather"]

    drift = g.noise(
        g.mul(span, 0.050), g.mul(lateral, 0.065),
        22.10, 2.0, 0.50, "Vane sweep"
    )
    track = g.add(k, g.mul(g.sub(drift, 0.5), 0.115))
    track = g.add(track, g.mul(g.sin(g.mul(chord, math.pi)), 0.048))
    phase = g.fract(track)

    centre = g.abs(g.sub(phase, 0.46))
    seam_distance = g.minimum(phase, g.invert(phase))

    shaft = g.invert(g.smooth(centre, 0.018, 0.092))
    shaft = g.mul(shaft, g.smooth(chord, 0.22, 0.53))
    shaft = g.mul(shaft, g.invert(g.smooth(chord, 0.83, 1.04)))

    overlap = g.invert(g.smooth(seam_distance, 0.015, 0.145))
    overlap = g.mul(overlap, g.smooth(chord, 0.24, 0.56))

    strand = g.noise(
        g.mul(track, 5.20), g.mul(chord, 3.5),
        g.mad(drift, 0.32, 8.2), 1.2, 0.45, "Flight feather grain"
    )
    vane_tone = g.noise(
        g.mul(g.floor(track), 2.17), g.mul(chord, 0.73),
        11.93, 0.8, 0.45, "Primary tone"
    )

    shade = g.add(g.mad(vane_tone, 0.94, 0.025),
                  g.mul(g.sub(strand, 0.5), 0.30))
    shade = g.sub(shade, g.mul(overlap, 0.31))

    above = g.mix(COL["wing_dark"], COL["wing_light"], shade)
    below = g.mix(COL["wing_dark"], COL["wing_under"],
                  g.mad(shade, 0.40, 0.42))
    flights = g.mix(below, above, upper)
    flights = g.mix(flights, COL["shaft"], g.mul(shaft, 0.31))

    # A restrained pale vane margin on the dorsal flight feathers.
    fringe = g.mul(
        g.invert(g.smooth(g.abs(g.sub(phase, 0.84)), 0.025, 0.125)),
        g.smooth(chord, 0.45, 0.76)
    )
    flights = g.mix(flights, COL["wing_edge"],
                    g.mul(g.mul(fringe, upper), 0.18))

    if folded:
        cu = g.mad(chord, 6.15, 0.57)
        cv = g.mad(k, 0.94, 0.35)
        distal = g.smooth(chord, 0.54, 0.99)
    else:
        cu = g.mul(chord, 50.0 / f["covert_pitch"])
        cv = g.div(span, f["covert_width"])
        distal = g.smooth(span, 101.0, 210.0)

    tone, pale, shadow, relief, warp, centre, individual = feather_rows(
        g, cu, cv, g.mul(upper, 0.74), 0.76
    )

    fleck = g.noise(
        g.add(g.mul(cu, 1.44), g.mul(warp, 0.56)),
        g.mul(cv, 1.18), g.mad(drift, 1.30, 4.3),
        1.8, 0.51, "Buff covert markings"
    )
    marks = g.add(g.mul(fleck, 0.57), g.mul(individual, 0.43))
    marks = g.add(marks, g.mul(pale, 0.085))
    buff = g.smooth(marks, 0.465, 0.650)

    if folded:
        buff = g.mul(buff, g.mad(distal, -0.51, 0.90))
    else:
        buff = g.mul(buff, g.mad(distal, -0.47, 0.85))

    base_tone = g.add(g.mad(tone, 1.65, 0.48),
                      g.mul(g.sub(drift, 0.50), 0.48))
    coverts = g.mix(COL["covert_dark"], COL["wing_light"], base_tone)
    coverts = g.mix(coverts, COL["covert_buff"], buff)

    edge_strength = g.mul(pale, g.mad(individual, 0.27, 0.15))
    coverts = g.mix(coverts, COL["wing_edge"], edge_strength)
    coverts = g.mix(coverts, COL["wing_dark"], g.mul(shadow, 0.26))

    if folded:
        boundary = g.mad(distal, -0.145, 0.645)
    else:
        root = g.invert(g.smooth(span, 34.0, 74.0))
        boundary = g.add(g.mad(distal, -0.24, 0.525), g.mul(root, 0.19))

    boundary = g.add(boundary, g.mul(g.sub(warp, 0.5), 0.14))
    boundary = g.add(boundary, g.mul(g.sub(drift, 0.5), 0.070))
    boundary = g.add(boundary, g.mul(pale, 0.042))

    cover = g.invert(g.smooth(g.sub(chord, boundary), -0.055, 0.066))
    cover = g.mul(cover, g.smooth(upper, 0.18, 0.87))
    colour = g.mix(flights, coverts, cover)

    shaft_height = g.sub(g.mul(shaft, 0.23), g.mul(overlap, 0.31))
    shaft_height = g.add(shaft_height, g.mul(g.sub(strand, 0.5), 0.20))
    height = g.blend(shaft_height, relief, cover)
    roughness = g.add(g.mad(strand, 0.090, 0.725), g.mul(cover, 0.045))
    return colour, height, roughness


def feather_material():
    g = Surface(S["name"] + "_Plumage")
    length, latitude, side = g.attribute("plume")
    head, tail, tail_white = g.attribute("pigment")
    k, chord, folded = g.attribute("pinion")
    span, lateral, upper = g.attribute("vane")
    f = S["feather"]

    arc = g.blend(f["body_arc"], f["head_arc"], head)
    width = g.blend(f["body_width"], f["head_width"], head)
    across_mm = g.mul(latitude, arc)

    head_length = g.minimum(length, 28.0)
    rest_length = g.maximum(g.sub(length, 28.0), 0.0)
    along = g.add(g.div(head_length, f["head_pitch"]),
                  g.div(rest_length, f["body_pitch"]))
    across = g.div(across_mm, width)

    tone, pale, shadow, relief, drift, centre, individual = feather_rows(
        g, along, across, side, 0.90
    )

    broad = g.noise(
        g.mul(length, 0.066), g.mul(across_mm, 0.082),
        g.mad(side, 2.55, 13.40), 2.2, 0.53,
        "Golden buff and grey-brown ground"
    )
    broken = g.noise(
        g.add(g.mul(length, 0.265), g.mul(drift, 1.05)),
        g.add(g.mul(across_mm, 0.135), g.mul(broad, 0.80)),
        g.mad(side, 1.80, 6.75), 1.65, 0.50,
        "Irregular crosswise bars"
    )
    mottling = g.noise(
        g.add(g.mul(along, 0.91), g.mul(drift, 0.63)),
        g.mul(across, 1.23), g.mad(side, 2.20, 3.40),
        1.9, 0.53, "Broken feather pigmentation"
    )
    grain = g.noise(
        g.mul(length, 0.155), g.mul(across_mm, 0.47),
        g.mad(side, 1.65, 10.10), 1.25, 0.44,
        "Fine feather barbs"
    )

    ground = g.mix(COL["grey_brown"], COL["ochre"],
                   g.smooth(broad, 0.265, 0.69))
    ground = g.mix(
        ground, COL["buff"],
        g.smooth(g.add(broad, g.mul(tone, 0.79)), 0.405, 0.71)
    )

    # Pigment follows the feather cells, with broken shorter transverse bars.
    # Pale ends and soft overlap shadows survive at the intended bake scale.
    mark = g.add(g.mul(mottling, 0.35), g.mul(broken, 0.40))
    mark = g.add(mark, g.mul(individual, 0.25))
    mark = g.sub(mark, g.mul(centre, 0.025))

    dark_mask = g.invert(g.smooth(mark, 0.352, 0.492))
    dark_mask = g.mul(dark_mask, g.mad(centre, 0.27, 0.73))

    light_field = g.add(g.mul(broken, 0.51), g.mul(individual, 0.49))
    light_field = g.add(light_field, g.mul(pale, 0.088))
    cream_mask = g.smooth(light_field, 0.558, 0.696)

    dark_colour = g.mix(COL["dark"], COL["brown"],
                        g.smooth(broad, 0.225, 0.68))
    mottled = g.mix(ground, dark_colour, dark_mask)
    mottled = g.mix(mottled, COL["cream"], g.mul(cream_mask, 0.82))

    tip_colour = g.mix(COL["ochre"], COL["cream"],
                       g.smooth(individual, 0.30, 0.70))
    tip_strength = g.mul(pale, g.mad(broad, 0.19, 0.15))
    mottled = g.mix(mottled, tip_colour, tip_strength)
    mottled = g.mix(mottled, COL["brown"], g.mul(shadow, 0.235))

    # The sandy cheek transitions into a darker patterned crown.
    irregular_lat = g.add(latitude, g.mul(g.sub(broad, 0.50), 0.085))
    irregular_lat = g.add(irregular_lat, g.mul(g.sub(broken, 0.50), 0.047))
    face_mask = g.mul(head, g.smooth(irregular_lat, 0.224, 0.400))
    throat = g.smooth(irregular_lat, 0.545, 0.855)

    face_base = g.mix(COL["sand"], COL["face"],
                      g.smooth(broad, 0.25, 0.66))
    face_base = g.mix(face_base, COL["throat"], throat)

    face_field = g.add(g.mul(grain, 0.52), g.mul(broken, 0.48))
    face_mark = g.invert(g.smooth(face_field, 0.320, 0.442))
    face_mark = g.mul(face_mark, g.mad(throat, -0.20, 0.60))

    face_colour = g.mix(face_base, COL["face_shadow"], face_mark)
    face_colour = g.mix(face_colour, COL["cream"], g.mul(pale, 0.095))
    colour = g.mix(mottled, face_colour, face_mask)

    # Gradual transition from the speckled breast into the white belly.
    breast = g.smooth(length, 34.0, 112.0)
    white_border = g.mad(breast, -0.238, 0.925)
    white_border = g.add(white_border, g.mul(g.sub(mottling, 0.5), 0.15))
    white_border = g.add(white_border, g.mul(g.sub(broken, 0.5), 0.085))
    white_border = g.add(white_border, g.mul(g.sub(individual, 0.5), 0.065))

    belly = g.smooth(g.sub(irregular_lat, white_border), -0.115, 0.113)
    belly = g.mul(belly, g.invert(g.mul(head, 0.90)))
    belly = g.mul(belly, g.mad(breast, 0.54, 0.46))

    white_tone = g.add(g.mad(broad, 0.26, 0.680),
                       g.mul(g.sub(grain, 0.50), 0.15))
    white_tone = g.sub(white_tone, g.mul(shadow, 0.070))
    white_colour = g.mix(COL["belly_shadow"], COL["white"], white_tone)
    colour = g.mix(colour, white_colour, belly)

    # Narrow central rectrices, with white outer rectrices and undertail.
    rectrix = g.mul(tail, g.invert(tail_white))
    tail_track = g.mul(side, 4.12)
    tail_grain = g.noise(
        g.mul(length, 0.070), g.mul(tail_track, 3.5),
        7.75, 1.35, 0.47, "Rectrix grain"
    )
    tail_colour = g.mix(COL["wing_dark"], COL["wing_light"],
                        g.mad(tail_grain, 0.78, 0.10))
    colour = g.mix(colour, tail_colour, g.mul(rectrix, 0.94))
    colour = g.mix(colour, white_colour,
                   g.smooth(tail_white, 0.12, 0.79))

    quiet = g.maximum(head, g.maximum(belly, tail_white))
    barb_height = g.mul(g.sub(grain, 0.50), 0.20)
    height = g.add(g.mul(relief, g.mad(quiet, -0.58, 0.93)), barb_height)
    height = g.blend(height, g.mul(g.sub(tail_grain, 0.5), 0.31), tail)

    roughness = g.add(g.mad(grain, 0.095, 0.752),
                      g.mul(g.sub(broad, 0.50), 0.085))

    folded_colour, folded_height, folded_rough = flight_feathers(
        g, k, chord, span, lateral, upper, True
    )

    fold_border = g.add(folded, g.mul(g.sub(broken, 0.50), 0.095))
    fold_mask = g.smooth(fold_border, 0.075, 0.865)
    colour = g.mix(colour, folded_colour, fold_mask)
    height = g.blend(height, folded_height, fold_mask)
    roughness = g.blend(roughness, folded_rough, fold_mask)

    return g.finish(colour, roughness, height, f["body_bump"], 0.29)


def wing_material():
    g = Surface(S["name"] + "_FlightFeathers")
    k, chord, mask = g.attribute("pinion")
    span, lateral, upper = g.attribute("vane")

    colour, height, roughness = flight_feathers(
        g, k, chord, span, lateral, upper, False
    )
    return g.finish(colour, roughness, height,
                    S["feather"]["wing_bump"], 0.29)


def eye_material():
    g = Surface(S["name"] + "_Eyes")
    radius, x, y = g.attribute("plume")
    rim = g.smooth(radius, 0.74, 1.055)
    colour = g.mix(COL["eye"], COL["eye_rim"], g.mul(rim, 0.46))
    roughness = g.mad(rim, 0.085, 0.135)
    return g.finish(colour, roughness)


def bill_material():
    g = Surface(S["name"] + "_Bill")
    longitudinal, vertical, lateral = g.attribute("plume")
    distance, seam_height, transverse = g.attribute("pigment")

    grain = g.noise(
        g.mul(distance, 0.25), g.mul(transverse, 0.76),
        g.mul(seam_height, 0.68), 1.3, 0.45, "Keratin grain"
    )

    underside = g.invert(g.smooth(vertical, -0.30, 0.16))
    colour = g.mix(COL["bill"], COL["bill_lower"], underside)
    tip = g.invert(g.smooth(longitudinal, 0.06, 0.59))
    colour = g.mix(colour, COL["bill_tip"], g.mul(tip, 0.85))

    line = g.invert(g.smooth(g.abs(seam_height), 0.055, 0.38))
    line = g.mul(line, g.smooth(g.abs(lateral), 0.38, 0.85))
    line = g.mul(line, g.smooth(longitudinal, 0.03, 0.18))
    colour = g.mix(colour, COL["gape"], g.mul(line, 0.91))

    roughness = g.mad(grain, 0.13, 0.315)
    return g.finish(colour, roughness, grain,
                    S["feather"]["bill_bump"], 0.10)


def build():
    MATERIALS["body"] = feather_material()
    MATERIALS["wing"] = wing_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["bill"] = bill_material()

    bird = body()
    left = wing(1)
    right = wing(-1)
    swimmer = sitting()

    for obj in (left, right, swimmer):
        obj.parent = bird
        obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)

    objects = (bird, left, right, swimmer)
    total = 0

    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        total += len(mesh.loop_triangles)

        attr = mesh.attributes.get("detail")
        if attr is None or attr.domain != 'FACE' or attr.data_type != 'FLOAT':
            raise RuntimeError("Missing face detail attribute on " + obj.name)

        if not mesh.materials:
            raise RuntimeError("Missing material on " + obj.name)

    if total > 6000:
        raise RuntimeError("Triangle limit exceeded: " + str(total))

    return objects


build()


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


folded_wing_shells([(-0.034, 50, 66, 0.25), (-0.0296, 34, 82, 0.6), (-0.0227, 25, 92, 0.85), (-0.0126, 20, 98, 1), (0.0, 18, 100, 1.05), (0.0139, 17, 99, 1.05), (0.0277, 16, 96, 1), (0.0416, 15, 91, 0.95), (0.0555, 14, 83, 0.88), (0.0681, 13, 72, 0.8), (0.0794, 12, 58, 0.7), (0.087, 11, 42, 0.6), (0.092, 10, 26, 0.5)], 0.003)
