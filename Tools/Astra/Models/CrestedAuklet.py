import bpy
import math
import random
from mathutils import Vector

# All linear dimensions in the species description are millimetres.
# Coordinates are converted to metres when the meshes are created.
SPECIES = {
    "name": "CrestedAuklet",
    "seed": 27831,
    "unit": 0.001,
    "length": 240.0,
    "span": 440.0,
    "shoulder": (29.0, -22.0, 14.0),
    "sitting_origin": (0.0, 0.0, -300.0),
    "sitting_head_offset": (34.0, 69.0),

    # Longitudinal sections, from forehead to rump.
    # y, half breadth, upper surface z, lower surface z.
    "head": [
        (-105.5,  5.3, 18.2,   4.7),
        (-104.0,  9.1, 23.0,   1.0),
        (-101.5, 12.8, 27.8,  -2.1),
        ( -98.5, 15.4, 31.3,  -3.9),
        ( -95.0, 17.3, 33.8,  -5.1),
        ( -91.0, 18.3, 35.3,  -6.0),
        ( -87.0, 18.8, 35.8,  -7.1),
    ],
    "head_pole": (-106.3, 11.2),
    "flight_sections": [
        (-83.0, 19.0, 35.40,  -8.5),
        (-79.0, 19.4, 34.10, -10.1),
        (-74.0, 20.2, 32.30, -12.1),
        (-69.0, 21.5, 30.80, -14.6),
        (-64.0, 23.6, 30.10, -17.4),
        (-58.0, 26.6, 30.55, -21.5),
        (-52.0, 30.5, 31.90, -25.9),
        (-46.0, 34.1, 33.80, -30.2),
        (-39.0, 37.3, 35.85, -34.2),
        (-31.0, 39.9, 37.65, -37.6),
        (-22.0, 41.1, 38.95, -39.5),
        (-10.0, 41.9, 39.65, -40.2),
        (  3.0, 41.5, 39.40, -39.8),
        ( 17.0, 39.6, 37.90, -37.0),
        ( 31.0, 36.8, 35.05, -32.5),
        ( 45.0, 32.9, 31.25, -26.1),
        ( 58.0, 28.5, 26.70, -19.1),
        ( 69.0, 24.1, 21.95, -12.9),
        ( 78.0, 20.2, 17.60,  -7.4),
        ( 85.0, 17.5, 13.75,  -2.7),
        ( 90.0, 15.9, 10.75,   0.2),
        ( 94.0, 15.4,  8.55,   2.2),
        ( 99.0, 15.9,  7.25,   3.6),
        (110.0, 17.1,  6.30,   4.1),
        (120.0, 17.4,  5.85,   4.15),
    ],

    # Oblique sections for the floating pose.
    # Dorsal y, dorsal z, half breadth, ventral y, ventral z.
    # The section planes gradually turn through the tucked neck.
    "sitting_sections": [
        (-49.0, 104.40, 19.25, -55.3,  57.5),
        (-45.0, 103.15, 19.80, -56.0,  54.0),
        (-41.0, 101.05, 20.55, -58.0,  50.0),
        (-37.0,  98.00, 21.65, -61.0,  46.0),
        (-33.5,  94.00, 23.15, -64.0,  41.0),
        (-30.5,  89.20, 24.95, -67.3,  36.0),
        (-28.5,  84.10, 27.00, -70.0,  31.0),
        (-27.5,  79.00, 29.15, -72.0,  26.0),
        (-27.0,  74.00, 31.25, -73.3,  21.0),
        (-26.8,  69.00, 33.25, -73.8,  16.0),
        (-26.3,  64.00, 35.05, -73.3,  11.0),
        (-25.7,  59.00, 36.65, -72.0,   6.0),
        (-24.3,  54.10, 38.05, -70.0,   1.0),
        (-21.5,  50.10, 39.35, -66.0,  -5.0),
        (-16.5,  47.10, 40.35, -61.0, -11.0),
        (-10.0,  45.85, 41.15, -54.0, -17.0),
        ( -1.0,  45.30, 41.95, -45.0, -22.0),
        ( 10.0,  44.80, 42.25, -34.0, -26.0),
        ( 22.0,  43.90, 41.90, -21.0, -29.0),
        ( 35.0,  42.25, 40.80,  -6.0, -30.0),
        ( 47.0,  40.10, 39.10,  10.0, -29.0),
        ( 57.0,  38.00, 36.80,  25.0, -26.0),
        ( 66.0,  36.35, 33.70,  39.0, -20.0),
        ( 73.0,  35.00, 29.70,  51.0, -13.0),
        ( 80.0,  34.20, 25.50,  62.0,  -4.0),
        ( 85.0,  33.70, 21.50,  71.0,   6.0),
        ( 90.0,  33.45, 18.70,  79.0,  15.0),
        ( 94.0,  33.80, 16.90,  86.0,  22.0),
        ( 98.0,  34.40, 15.95,  93.0,  27.2),
        (104.0,  35.60, 16.05, 102.0,  31.3),
        (112.0,  37.50, 16.75, 111.5,  35.1),
        (120.0,  40.15, 17.00, 120.0,  38.4),
    ],

    "flight_sides": 20,
    "sitting_sides": 24,
    "shoulder_swelling": (1.25, -23.0, 16.0, 19.0, 14.0),
    "tail_start": 88.0,
    "tail_notches": (2.55, 2.05, 2.85, 2.18, 2.58, 2.30),
    "tail_rounding": 3.4,

    "eye": {
        "y": -91.0,
        "z": 15.0,
        "radius": 2.82,
        "iris_radius": 2.49,
        "pupil_radius": 1.17,
        "rings": ((1.0, -0.30), (0.958, 0.105), (0.59, 0.415)),
        "rise": 0.575,
        "sides": 12,
    },
    "plume": {
        "start": -89.6,
        "end": -65.8,
        "z": 14.65,
        "drop": 9.4,
        "bow": 1.85,
        "half_width": 0.91,
    },
    "mouth_plate": {
        "start": -105.4,
        "end": -94.0,
        "z": 9.4,
        "rise": 3.7,
        "width": 1.75,
    },

    # y, half width, upper z, lower z, gape z.
    "bill": [
        (-119.65, 1.50, 11.05,  8.45,  9.15),
        (-118.55, 2.90, 12.80,  7.15,  9.05),
        (-116.40, 4.20, 14.65,  5.95,  9.05),
        (-113.30, 5.30, 16.35,  4.95,  9.20),
        (-109.50, 6.00, 17.45,  4.40,  9.40),
        (-105.60, 6.25, 17.65,  4.65,  9.65),
        (-101.70, 5.40, 16.35,  5.90, 10.00),
    ],
    "bill_tip": (-120.0, 9.7),
    "bill_sides": 10,
    "bill_tip_colour_end": -116.4,

    # Centreline y and z, lateral half width, normal half thickness.
    "crest": [
        (-98.5,  26.7, 3.45, 1.35),
        (-99.6,  31.3, 3.95, 1.65),
        (-101.3, 36.3, 4.25, 1.70),
        (-104.0, 40.4, 4.45, 1.63),
        (-107.7, 43.2, 4.55, 1.54),
        (-111.8, 44.1, 4.40, 1.40),
        (-115.7, 43.0, 4.00, 1.23),
        (-119.0, 40.1, 3.35, 1.03),
        (-121.1, 36.2, 2.42, 0.79),
        (-122.0, 32.4, 1.42, 0.50),
    ],
    "crest_end": (-122.25, 29.5),
    "crest_sides": 8,
    "crest_feathers": 6,

    # Flying foot sections: lateral centre, y, z, half width, half depth.
    "foot": [
        (12.0,  73.0, -3.3, 2.75, 2.65),
        (14.6,  88.0, -6.1, 2.60, 2.20),
        (16.8, 101.0, -7.4, 3.55, 1.65),
        (18.4, 112.0, -7.2, 5.10, 1.12),
        (19.0, 118.5, -6.5, 5.65, 0.78),
    ],
    "foot_sides": 8,
    "foot_web_recess": 3.1,

    # Each wing station pairs a leading edge point with a trailing
    # edge point. The last coordinate follows the flight-feather fan.
    # The converging oblique sections produce real primary notches.
    "wing_outline": [
        ( 15.0, -30.0,  15.0, -12.0, -2.60),
        ( 18.0, -37.0,  18.0,   0.0, -2.15),
        ( 23.0, -41.0,  23.0,   6.0, -1.55),
        ( 31.0, -43.7,  32.0,   9.8, -0.72),
        ( 39.0, -44.5,  39.0,  11.4,  0.00),
        ( 44.0, -44.1,  44.0,  11.1,  0.48),
        ( 49.0, -43.4,  49.0,  12.9,  1.00),
        ( 54.0, -43.1,  54.0,  12.5,  1.50),
        ( 59.0, -43.3,  60.0,  13.4,  2.00),
        ( 64.0, -44.0,  66.0,  12.2,  2.48),
        ( 69.0, -45.0,  72.0,  12.6,  3.00),
        ( 74.0, -46.5,  78.0,  10.9,  3.50),
        ( 79.0, -47.6,  84.0,  10.6,  4.00),
        ( 84.0, -48.6,  90.0,   8.35, 4.50),
        ( 89.0, -49.0,  97.0,   8.50, 5.00),
        ( 94.0, -49.0, 104.0,   7.80, 5.50),
        ( 98.0, -48.98,110.0,  10.20, 6.00),
        (100.0, -48.94,116.0,  11.40, 6.50),
        (102.0, -48.88,125.0,  15.00, 7.00),
        (103.5, -48.82,131.0,  15.20, 7.50),
        (105.0, -48.75,145.0,  19.00, 8.00),
        (106.0, -48.70,150.0,  18.00, 8.31),
        (107.0, -48.64,146.8,  10.60, 8.50),
        (109.0, -48.51,164.0,  16.50, 9.00),
        (111.0, -48.35,169.0,  15.50, 9.28),
        (112.0, -48.27,164.0,   8.00, 9.50),
        (115.0, -47.99,182.0,  13.00,10.00),
        (117.5, -47.72,185.0,  11.80,10.28),
        (119.0, -47.55,178.0,   3.50,10.50),
        (123.0, -47.02,198.0,   9.00,11.00),
        (126.0, -46.58,201.0,   7.50,11.30),
        (128.0, -46.26,192.0,  -0.30,11.50),
        (132.0, -45.55,210.0,   3.00,12.00),
        (136.0, -44.76,213.0,   1.00,12.27),
        (138.0, -44.34,203.0,  -7.00,12.50),
        (146.0, -42.45,216.0,  -4.00,12.86),
        (160.0, -38.35,219.0,  -5.40,13.03),
        (179.0, -31.22,220.0,  -7.00,13.19),
        (199.0, -21.74,219.0,  -8.50,13.33),
        (212.0, -14.50,217.0, -10.40,13.44),
    ],
    "wing_root_pole": (12.3, -22.0, 14.0),
    "wing_tip_pole": (215.0, -12.68, 13.45),

    # Chord fraction and signed section thickness.
    "wing_section": [
        (0.000,  0.00),
        (0.035,  0.68),
        (0.145,  1.00),
        (0.365,  0.84),
        (0.680,  0.49),
        (0.940,  0.25),
        (1.000,  0.19),
        (1.000, -0.19),
        (0.680, -0.39),
        (0.290, -0.76),
        (0.055, -0.69),
    ],
    "wing_heights": [
        ( 15.0, 5.40, 0.45),
        ( 18.0, 8.10, 0.85),
        ( 23.0, 9.70, 1.25),
        ( 31.0, 9.00, 1.65),
        ( 39.0, 7.00, 2.05),
        ( 54.0, 5.85, 2.45),
        ( 79.0, 5.10, 2.75),
        ( 95.0, 4.85, 2.85),
        (110.0, 4.25, 2.70),
        (130.0, 3.65, 2.25),
        (150.0, 3.00, 1.75),
        (180.0, 2.10, 1.10),
        (200.0, 1.40, 0.58),
        (212.0, 0.85, 0.22),
    ],
    "wing_trailing_half_depth": 0.93,
    "wing_level": 14.0,
    "wing_outer_drop": 1.25,

    "fold": {
        "start": -45.0,
        "end": 96.0,
        "lower": -4.0,
        "upper": 38.5,
        "lower_rise": 32.0,
        "upper_fall": 5.0,
        "swelling": 2.15,
        "feathers": 8.2,
    },
    "feathers": {
        "body_length": 9.6,
        "body_width": 6.7,
        "head_length": 5.1,
        "head_width": 4.15,
        "circumference_radius": 27.0,
        "covert_length": 8.4,
        "covert_width": 7.15,
        "body_bump": 0.00019,
        "wing_bump": 0.00022,
        "fine_bump": 0.000065,
    },

    # Display-referred sRGB colour values.
    "colours": {
        "back":         (46,  51,  57),
        "mantle":       (51,  56,  61),
        "breast":       (67,  66,  65),
        "belly":        (76,  73,  70),
        "head":         (48,  51,  54),
        "throat":       (59,  60,  60),
        "wing":         (43,  48,  55),
        "wing_under":   (62,  63,  65),
        "flight":       (41,  45,  50),
        "edge":         (87,  81,  75),
        "shaft":        (85,  85,  82),
        "crest":        (39,  42,  46),
        "crest_light":  (54,  57,  60),
        "dark":         (30,  28,  27),
        "iris":         (218, 216, 193),
        "iris_outer":   (180, 180, 165),
        "white":        (229, 228, 222),
        "bill":         (206,  84,  40),
        "bill_upper":   (218,  93,  43),
        "bill_lower":   (182,  67,  34),
        "tip":          (233, 198, 129),
        "gape":         (101,  48,  35),
        "plate":        (211,  88,  39),
        "foot":         (100, 105, 107),
        "foot_shadow":  ( 71,  77,  82),
    },
}

S = SPECIES
random.seed(S["seed"])
TAU = 2.0 * math.pi
MM = S["unit"]
MATERIALS = {}
OBJECTS = []


def clamp(x, lo=0.0, hi=1.0):
    return min(hi, max(lo, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def interpolate(a, b, t):
    return a + (b - a) * t


def lookup(rows, x, column):
    if x <= rows[0][0]:
        return rows[0][column]
    for a, b in zip(rows, rows[1:]):
        if x <= b[0]:
            return interpolate(
                a[column], b[column], (x - a[0]) / (b[0] - a[0])
            )
    return rows[-1][column]


def linear_colour(name):
    def linear(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in S["colours"][name]) + (1.0,)


ZERO = (0.0, 0.0, 0.0)


class Geometry:
    """Closed components sharing one mesh and a common attribute layout."""

    def __init__(self, name, origin=ZERO):
        self.name = name
        self.origin = Vector(origin)
        self.points = []
        self.faces = []
        self.slots = []
        self.surface = []
        self.details = []
        self.attributes = {
            "quill": [],
            "anatomy": [],
            "layer": [],
            "zones": [],
        }

    def vertex(self, p, quill=ZERO, anatomy=ZERO, layer=ZERO, zones=ZERO):
        index = len(self.points)
        self.points.append(Vector(p))
        for key, value in (
            ("quill", quill),
            ("anatomy", anatomy),
            ("layer", layer),
            ("zones", zones),
        ):
            self.attributes[key].append(tuple(value))
        return index

    def face(self, indices, material, detail=0.2):
        f = []
        for i in indices:
            if not f or i != f[-1]:
                f.append(i)
        if len(f) > 1 and f[0] == f[-1]:
            f.pop()
        if len(set(f)) < 3:
            return
        if material not in self.slots:
            self.slots.append(material)
        self.faces.append(tuple(f))
        self.surface.append(self.slots.index(material))
        self.details.append(float(detail))

    def component_outward(self, start):
        # Signed volume of the closed component determines its winding.
        # This also handles reflective symmetry without negative object scales.
        reference = self.points[self.faces[start][0]]
        volume = 0.0
        for face in self.faces[start:]:
            a = self.points[face[0]] - reference
            for k in range(1, len(face) - 1):
                b = self.points[face[k]] - reference
                c = self.points[face[k + 1]] - reference
                volume += a.dot(b.cross(c))
        if volume < 0.0:
            for k in range(start, len(self.faces)):
                self.faces[k] = tuple(reversed(self.faces[k]))

    def loft(self, rings, material, first=None, last=None,
             detail=0.2, flat_end=False):
        n = len(rings[0])
        start = len(self.faces)

        def put(f):
            d = detail(f) if callable(detail) else detail
            self.face(f, material, d)

        if first is None:
            put(tuple(reversed(rings[0])))
        else:
            for j in range(n):
                put((first, rings[0][(j + 1) % n], rings[0][j]))

        for a, b in zip(rings, rings[1:]):
            for j in range(n):
                k = (j + 1) % n
                put((a[j], a[k], b[k], b[j]))

        end = rings[-1]
        if flat_end:
            # Connect corresponding dorsal and ventral points directly.
            # This preserves every notch along the tail and webbed feet.
            assert n % 4 == 0
            q = n // 4
            for j in range(-q, q):
                k = j + 1
                put((
                    end[j % n],
                    end[k % n],
                    end[(n // 2 - k) % n],
                    end[(n // 2 - j) % n],
                ))
        elif last is None:
            put(end)
        else:
            for j in range(n):
                put((last, end[j], end[(j + 1) % n]))

        self.component_outward(start)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        coords = [tuple((p - self.origin) * MM) for p in self.points]
        mesh.from_pydata(coords, [], self.faces)
        mesh.update()

        for key in self.slots:
            mesh.materials.append(MATERIALS[key])

        for polygon, slot in zip(mesh.polygons, self.surface):
            polygon.material_index = slot
            polygon.use_smooth = True

        for name, values in self.attributes.items():
            attr = mesh.attributes.new(name=name, type='FLOAT_VECTOR', domain='POINT')
            attr.data.foreach_set(
                "vector", [float(v) for xyz in values for v in xyz]
            )

        detail = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
        detail.data.foreach_set("value", self.details)

        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin * MM
        OBJECTS.append(obj)
        return obj


def folded_field(y, z, x):
    f = S["fold"]
    t = clamp((y - f["start"]) / (f["end"] - f["start"]))
    low = f["lower"] + f["lower_rise"] * t ** 2.15
    high = f["upper"] - f["upper_fall"] * t + 2.2 * math.sin(math.pi * t)
    v = (z - low) / max(3.0, high - low)

    front = smooth(-45.0, -22.0, y + 0.23 * (z - 18.0))
    back = 1.0 - smooth(82.0, 99.0, y)
    side = smooth(7.0, 22.0, abs(x))
    boundary = smooth(-0.11, 0.12, v) * (1.0 - smooth(0.82, 1.10, v))
    mask = front * back * side * boundary

    # The longer folded primaries converge toward the upper rump.
    fan = 0.22 + 0.65 * t + 0.18 * t * t
    phase = f["feathers"] * v + fan
    along = t + 0.085 * (v - 0.5)
    return mask, phase, along, v


def add_trunk(g, seated=False):
    n = S["sitting_sides"] if seated else S["flight_sides"]
    shift_y, shift_z = S["sitting_head_offset"] if seated else (0.0, 0.0)
    rows = []

    for i, (y, w, top, bottom) in enumerate(S["head"]):
        yt = y + shift_y
        yb = yt
        zb = bottom + shift_z
        if seated and i == len(S["head"]) - 1:
            yb = -55.5
            zb = 60.5
        rows.append((yt, top + shift_z, w, yb, zb))

    if seated:
        rows.extend(S["sitting_sections"])
    else:
        rows.extend((y, top, w, y, bottom)
                    for y, w, top, bottom in S["flight_sections"])

    rings = []
    raw = []
    travel = [0.0] * n
    previous = None
    shoulder = S["shoulder_swelling"]
    feathers = S["feathers"]

    for i, (yt, zt, width, yb, zb) in enumerate(rows):
        ring = []
        positions = []
        tail_fraction = smooth(len(rows) - 5.0, len(rows) - 1.0, i)

        for j in range(n):
            angle = TAU * j / n
            sn = math.sin(angle)
            cs = math.cos(angle)
            x = width * sn
            y = interpolate(yb, yt, 0.5 + 0.5 * cs)
            z = interpolate(zb, zt, 0.5 + 0.5 * cs)

            if not seated:
                depth, sy, sz, ly, lz = shoulder
                swell = depth * math.exp(
                    -((y - sy) / ly) ** 2 - ((z - sz) / lz) ** 2
                )
                x += math.copysign(swell * abs(sn) ** 2, sn)

            if tail_fraction > 0.0:
                # Equal spacing across the distal fan gives broad feather tips.
                lateral = math.asin(clamp(sn, -1.0, 1.0)) / (0.5 * math.pi)
                x = interpolate(x, width * lateral, tail_fraction)
                zmid = 0.5 * (zt + zb)
                edge_depth = math.sqrt(max(0.0, 1.0 - abs(lateral) ** 5))
                flat_z = zmid + math.copysign(
                    0.5 * (zt - zb) * edge_depth, cs
                )
                z = interpolate(z, flat_z, tail_fraction)
                z += tail_fraction * 0.72 * lateral * lateral

                if i == len(rows) - 1:
                    q = n // 4
                    k = int(round((lateral + 1.0) * q))
                    notch = 0.0
                    if k % 2 == 0:
                        notch = S["tail_notches"][(k // 2) % 6]
                    y -= S["tail_rounding"] * abs(lateral) ** 2.4 + notch
                    z += 0.17 * math.cos(0.92 * k)

            fold, phase, along, fold_v = (0.0, 0.0, 0.0, 0.0)
            if seated:
                fold, phase, along, fold_v = folded_field(y, z, x)
                bulge = S["fold"]["swelling"] * fold
                bulge *= 0.76 + 0.24 * math.sin(math.pi * clamp(along))
                x += math.copysign(bulge, x)
                z += 0.32 * fold * smooth(0.2, 0.85, fold_v)

            p = Vector((x, y, z))
            positions.append(p)

            if previous is not None:
                travel[j] += (p - previous[j]).length

            head_mask = 1.0 - smooth(19.0, 50.0, travel[j])
            tail_mask = smooth(len(rows) - 5.7, len(rows) - 2.0, i)

            # Meridional distance and circumferential distance are independent
            # of the pose. Both paths run in anatomical feather directions.
            arc = math.acos(clamp(cs, -1.0, 1.0))
            around = feathers["circumference_radius"] * arc
            around += 1.16 * sn + 0.63 * math.sin(2.0 * angle)
            along_body = travel[j] + 0.72 * math.sin(angle * 2.0)

            local_y = y - shift_y
            local_z = z - shift_z
            anatomy = (local_y, local_z, abs(x))

            if seated:
                # Preserve the common face coordinates across the two poses.
                # In the folded tract the layer coordinates fan along the flank.
                layer = (phase, along, fold_v)
            else:
                layer = (x / 6.7, (y - S["tail_start"]) / 32.0, 0.0)

            ring.append(g.vertex(
                p,
                (along_body, around, cs),
                anatomy,
                layer,
                (head_mask, tail_mask, fold),
            ))

        raw.append(positions)
        rings.append(ring)
        previous = positions

    py, pz = S["head_pole"]
    pole = g.vertex(
        (0.0, py + shift_y, pz + shift_z),
        (0.0, 0.0, 0.0),
        (py, pz, 0.0),
        ZERO,
        (1.0, 0.0, 0.0),
    )

    def regional_detail(face):
        coords = [g.attributes["anatomy"][k] for k in face]
        y = sum(v[0] for v in coords) / len(coords)
        z = sum(v[1] for v in coords) / len(coords)
        lateral = sum(v[2] for v in coords) / len(coords)
        if -107.0 < y < -77.5 and 1.0 < z < 28.5 and lateral > 4.0:
            return 0.45
        return 0.2

    g.loft(
        rings, "body", first=pole,
        detail=regional_detail, flat_end=True
    )
    return raw


def head_surface_x(sections, y, z):
    # Intersect a lateral ray with the actual tessellated head.
    # The eye rims therefore follow the supporting surface closely.
    best = 0.0
    n = len(sections[0])

    for a, b in zip(sections[:9], sections[1:10]):
        for j in range(n // 2):
            k = j + 1
            for p, q, r in ((a[j], a[k], b[k]), (a[j], b[k], b[j])):
                dy1, dz1 = q.y - p.y, q.z - p.z
                dy2, dz2 = r.y - p.y, r.z - p.z
                det = dy1 * dz2 - dz1 * dy2
                if abs(det) < 1.0e-10:
                    continue
                u = ((y - p.y) * dz2 - (z - p.z) * dy2) / det
                v = (dy1 * (z - p.z) - dz1 * (y - p.y)) / det
                if u >= -1.0e-5 and v >= -1.0e-5 and u + v <= 1.00001:
                    x = p.x + u * (q.x - p.x) + v * (r.x - p.x)
                    best = max(best, x)

    return best


def add_eyes(g, sections, seated=False):
    e = S["eye"]
    dy, dz = S["sitting_head_offset"] if seated else (0.0, 0.0)
    y0, z0 = e["y"] + dy, e["z"] + dz
    n = e["sides"]

    for side in (-1.0, 1.0):
        rings = []

        for scale, rise in e["rings"]:
            ring = []
            for j in range(n):
                a = TAU * j / n
                u = e["radius"] * scale * math.cos(a)
                v = e["radius"] * scale * math.sin(a)
                y, z = y0 + u, z0 + v
                x = head_surface_x(sections, y, z)
                if x <= 0.0:
                    x = 17.6
                ring.append(g.vertex(
                    (side * (x + rise), y, z),
                    (u, v, 0.0),
                    (y - dy, z - dz, x),
                ))
            rings.append(ring)

        x0 = head_surface_x(sections, y0, z0)
        inside = g.vertex(
            (side * (x0 - 1.05), y0, z0),
            ZERO,
            (e["y"], e["z"], x0),
        )
        apex = g.vertex(
            (side * (x0 + e["rise"]), y0, z0),
            ZERO,
            (e["y"], e["z"], x0),
        )
        g.loft(rings, "eye", first=inside, last=apex, detail=1.0)


def add_bill(g, seated=False):
    dy, dz = S["sitting_head_offset"] if seated else (0.0, 0.0)
    rings = []
    n = S["bill_sides"]

    for y, width, top, bottom, gape in S["bill"]:
        ring = []
        for j in range(n):
            a = TAU * j / n
            sn, cs = math.sin(a), math.cos(a)
            x = width * sn * (1.0 - 0.085 * cs)
            z = 0.5 * (top + bottom) + 0.5 * (top - bottom) * cs
            # A slightly fuller culmen and a smoothly compressed lower bill.
            x *= 1.0 - 0.055 * max(0.0, -cs)
            ring.append(g.vertex(
                (x, y + dy, z + dz),
                (y, z - gape, abs(sn)),
                (y, z, abs(x)),
            ))
        rings.append(ring)

    y, z = S["bill_tip"]
    tip = g.vertex(
        (0.0, y + dy, z + dz),
        (y, 0.55, 0.0),
        (y, z, 0.0),
    )
    root = g.vertex(
        (0.0, -99.1 + dy, 11.0 + dz),
        (-99.1, 1.0, 0.0),
        (-99.1, 11.0, 0.0),
    )
    g.loft(rings, "bill", first=tip, last=root, detail=0.45)


def add_crest(g, seated=False):
    dy, dz = S["sitting_head_offset"] if seated else (0.0, 0.0)
    path = S["crest"]
    n = S["crest_sides"]
    rings = []
    distance = 0.0
    previous = None

    for i, (y, z, w, depth) in enumerate(path):
        here = Vector((y, z))
        before = Vector(path[max(0, i - 1)][:2])
        after = Vector(path[i + 1][:2]) if i + 1 < len(path) else Vector(S["crest_end"])
        tangent = (after - before).normalized()
        normal = Vector((-tangent.y, tangent.x))

        if previous is not None:
            distance += (here - previous).length
        previous = here

        ring = []
        f = i / (len(path) - 1)
        drift = 0.44 * math.sin(f * 2.8) - 0.23 * f
        for j in range(n):
            a = TAU * j / n
            sn, cs = math.sin(a), math.cos(a)
            x = w * sn + drift
            p = here + normal * (depth * cs)
            p += tangent * (0.32 * sn * f)
            ring.append(g.vertex(
                (x, p.x + dy, p.y + dz),
                (distance, 0.5 + 0.5 * sn, cs),
                (p.x, p.y, abs(x)),
            ))
        rings.append(ring)

    root = g.vertex(
        (0.0, -97.6 + dy, 24.3 + dz), (0.0, 0.5, 0.0)
    )
    ey, ez = S["crest_end"]
    tip = g.vertex(
        (0.38, ey + dy, ez + dz), (distance + 3.0, 0.52, 0.0)
    )
    g.loft(rings, "crest", first=root, last=tip)


def add_feet(g):
    n = S["foot_sides"]
    for side in (-1.0, 1.0):
        rings = []
        for i, (cx, y, z, w, depth) in enumerate(S["foot"]):
            ring = []
            for j in range(n):
                a = TAU * j / n
                sn, cs = math.sin(a), math.cos(a)
                x = cx + w * sn
                yy = y
                zz = z + depth * cs
                if i == len(S["foot"]) - 1:
                    if j % 2:
                        yy -= S["foot_web_recess"]
                    yy -= 0.85 * sn * sn
                    zz -= 0.32 * abs(sn)
                ring.append(g.vertex(
                    (side * x, yy, zz),
                    (yy, sn, cs),
                    (yy, zz, x),
                ))
            rings.append(ring)
        first = g.vertex(
            (side * 10.5, 69.0, -1.4), (69.0, 0.0, 0.0)
        )
        g.loft(rings, "foot", first=first, flat_end=True)


def add_head_features(g, sections, seated):
    add_eyes(g, sections, seated)
    add_bill(g, seated)
    add_crest(g, seated)


def body():
    g = Geometry(S["name"])
    sections = add_trunk(g, False)
    add_head_features(g, sections, False)
    add_feet(g)
    return g.finish()


def wing(side):
    sx, sy, sz = S["shoulder"]
    origin = (side * sx, sy, sz)
    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    g = Geometry(name, origin)
    rows = S["wing_outline"]
    rings = []

    for i, (lx, ly, tx, ty, phase) in enumerate(rows):
        depth = lookup(S["wing_heights"], lx, 1)
        camber = lookup(S["wing_heights"], lx, 2)
        ring = []

        for j, (t, coefficient) in enumerate(S["wing_section"]):
            x = interpolate(lx, tx, t)
            y = interpolate(ly, ty, t)
            tip_fade = 1.0 - smooth(190.0, 221.0, x)
            outer = smooth(110.0, 215.0, x)
            chord = math.hypot(tx - lx, ty - ly)

            # A rounded nose, broad upper camber and a concave underside.
            thickness = depth * coefficient
            if t >= 0.94:
                target = S["wing_trailing_half_depth"]
                target *= 0.54 + 0.46 * tip_fade
                target *= 0.68 + 0.32 * smooth(15.0, 32.0, lx)
                target = math.copysign(target, coefficient)
                thickness = interpolate(thickness, target, smooth(0.89, 1.0, t))

            bow = 4.0 * t * (1.0 - t) * camber
            z = S["wing_level"] + bow + thickness
            z -= S["wing_outer_drop"] * outer
            z -= 0.55 * t * smooth(33.0, 88.0, lx)
            z += 0.35 * math.sin((x - 27.0) * 0.032)
            z += 0.25 * math.cos(TAU * phase) * t ** 3 * tip_fade

            if i < 3:
                root_weight = 1.0 - smooth(15.0, 31.0, lx)
                z += root_weight * 0.75 * (0.5 - t)

            if j == 0:
                dorsal = 0.0
            elif j <= 6:
                dorsal = 1.0
            else:
                dorsal = -1.0

            # Rectify the short coverts separately from the fanned remiges.
            # The inner rows run over the arm while the primaries turn outward.
            sweep = smooth(85.0, 175.0, x)
            covert_u = t * interpolate(52.0, 44.0, sweep)
            covert_v = lx - 0.13 * t * chord
            covert_v += 1.1 * math.sin(0.051 * lx + t)
            feather_phase = phase + 0.105 * (1.0 - t) * math.sin(phase * 1.73)
            feather_phase += 0.045 * side * (1.0 - t)

            ring.append(g.vertex(
                (side * x, y, z),
                (covert_u, covert_v, dorsal),
                (x, y, z),
                (feather_phase, t, chord),
                (sweep, tip_fade, 0.0),
            ))
        rings.append(ring)

    x, y, z = S["wing_root_pole"]
    root = g.vertex(
        (side * x, y, z),
        (25.0, x, 0.0),
        (x, y, z),
        (-3.0, 0.5, 0.0),
    )
    x, y, z = S["wing_tip_pole"]
    tip = g.vertex(
        (side * x, y, z),
        (17.0, x, 0.0),
        (x, y, z),
        (13.49, 0.43, 1.0),
        (1.0, 0.0, 0.0),
    )
    g.loft(rings, "wing", first=root, last=tip)
    return g.finish()


def sitting():
    # Build in pose-local coordinates, then move the entire closed mesh
    # to its baking location without changing any material coordinates.
    g = Geometry("Move_Sitting")
    sections = add_trunk(g, True)
    add_head_features(g, sections, True)
    obj = g.finish()
    obj.location = Vector(S["sitting_origin"]) * MM
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# --------------------------------------------------------------------------
# Procedural feather materials.
# All spatial patterns use mesh attributes measured along anatomical paths.
# The graph terminates in one Principled BSDF per material.
# --------------------------------------------------------------------------

class Shader:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(S["name"] + "_" + name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.counts = {}
        self.depths = {}
        self.cached_attributes = {}

    def node(self, kind, label="", depth=0):
        node = self.nodes.new(kind)
        if label:
            node.label = label
        self.position(node, depth)
        return node

    def position(self, node, depth):
        row = self.counts.get(depth, 0)
        self.counts[depth] = row + 1
        node.location = (depth * 205.0, -row * 175.0)
        self.depths[node.as_pointer()] = depth

    def depth(self, *values):
        d = 0
        for value in values:
            if hasattr(value, "node"):
                d = max(d, 1 + self.depths.get(value.node.as_pointer(), 0))
        return d

    def put(self, socket, value):
        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def attr(self, name):
        if name in self.cached_attributes:
            return self.cached_attributes[name]
        a = self.node("ShaderNodeAttribute", name)
        a.attribute_type = 'GEOMETRY'
        a.attribute_name = name
        sep = self.node("ShaderNodeSeparateXYZ", name, 1)
        self.put(sep.inputs[0], a.outputs["Vector"])
        result = tuple(sep.outputs[i] for i in range(3))
        self.cached_attributes[name] = result
        return result

    def math(self, op, a, b=None, c=None):
        m = self.node("ShaderNodeMath", depth=self.depth(a, b, c))
        m.operation = op
        self.put(m.inputs[0], a)
        if b is not None:
            self.put(m.inputs[1], b)
        if c is not None:
            self.put(m.inputs[2], c)
        return m.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def madd(self, a, b, c):
        return self.math('MULTIPLY_ADD', a, b, c)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def floor(self, a):
        return self.math('FLOOR', a)

    def fract(self, a):
        return self.math('FRACT', a)

    def sine(self, a):
        return self.math('SINE', a)

    def sqrt(self, a):
        return self.math('SQRT', self.math('MAXIMUM', a, 0.0))

    def square(self, a):
        return self.mul(a, a)

    def mix(self, a, b, t):
        return self.madd(t, self.sub(b, a), a)

    def ramp(self, x, a, b):
        if a > b:
            return self.sub(1.0, self.ramp(x, b, a))
        node = self.node("ShaderNodeMapRange", depth=self.depth(x))
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True
        self.put(node.inputs[0], x)
        node.inputs[1].default_value = a
        node.inputs[2].default_value = b
        node.inputs[3].default_value = 0.0
        node.inputs[4].default_value = 1.0
        return node.outputs[0]

    def vector(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ", depth=self.depth(x, y, z))
        self.put(node.inputs[0], x)
        self.put(node.inputs[1], y)
        self.put(node.inputs[2], z)
        return node.outputs[0]

    def noise(self, x, y, z=0.0, detail=2.0, roughness=0.56):
        vec = self.vector(x, y, z)
        node = self.node("ShaderNodeTexNoise", depth=self.depth(vec))
        node.noise_dimensions = '3D'
        self.put(node.inputs["Vector"], vec)
        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        if node.inputs.get("Distortion") is not None:
            node.inputs["Distortion"].default_value = 0.0
        return node.outputs["Fac"]

    def random_cell(self, x, y, seed):
        vec = self.vector(x, y, float(seed))
        node = self.node("ShaderNodeTexWhiteNoise", depth=self.depth(vec))
        node.noise_dimensions = '3D'
        self.put(node.inputs["Vector"], vec)
        return node.outputs["Value"]

    def colour(self, a, b, factor):
        n = self.node("ShaderNodeMixRGB", depth=self.depth(a, b, factor))
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def tint(self, colour, amount):
        n = self.node("ShaderNodeMixRGB", depth=self.depth(colour, amount))
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[1], colour)
        if hasattr(amount, "node"):
            self.put(n.inputs[2], amount)
        else:
            n.inputs[2].default_value = (amount, amount, amount, 1.0)
        return n.outputs[0]

    def finish(self, colour, roughness, height=None, distance=0.0, strength=0.0):
        normal = None
        if height is not None:
            bump = self.node("ShaderNodeBump", "Feather relief", self.depth(height))
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance
            self.put(bump.inputs["Height"], height)
            normal = bump.outputs["Normal"]

        d = self.depth(colour, roughness, normal)
        p = self.node("ShaderNodeBsdfPrincipled", "Plumage surface", d)
        self.put(p.inputs["Base Color"], colour)
        self.put(p.inputs["Roughness"], roughness)
        p.inputs["Metallic"].default_value = 0.0
        if normal is not None:
            self.put(p.inputs["Normal"], normal)

        out = self.node("ShaderNodeOutputMaterial", depth=d + 1)
        self.links.new(p.outputs["BSDF"], out.inputs["Surface"])
        return self.mat


def shingled_feathers(h, u, v, seed):
    # Each row is offset independently. Its exposed edge is a function of
    # the neighbouring feather centres and a gently varying round tip.
    # The succeeding row is evaluated across that boundary to avoid seams.
    warp = h.noise(h.mul(u, 0.44), h.mul(v, 0.35), seed, 2.0)
    warp2 = h.noise(h.mul(u, 0.27), h.mul(v, 0.54), seed + 4.2, 2.0)
    u = h.add(u, h.madd(warp, 0.52, -0.26))
    v = h.add(v, h.madd(warp2, 0.46, -0.23))

    row = h.floor(u)
    along = h.fract(u)

    def feather(r):
        row_shift = h.random_cell(r, 0.0, seed + 19)
        offset = h.add(h.mul(r, 0.47), h.mul(row_shift, 0.44))
        across = h.add(v, offset)
        column = h.floor(across)
        local = h.sub(h.fract(across), 0.5)
        variation = h.random_cell(r, column, seed + 1)
        length = h.random_cell(r, column, seed + 2)

        # A rounded distal edge with a softened transition at either side.
        d = h.absolute(local)
        cap = h.sqrt(h.sub(1.0, h.mul(h.square(d), 3.96)))
        taper = h.ramp(d, 0.34, 0.50)
        cap = h.mix(cap, 0.16, taper)
        tip = h.add(h.madd(cap, 0.345, 0.225), h.mul(length, 0.165))
        tip = h.mix(tip, 0.39, taper)

        # Tone variation diminishes toward the shared lateral edges.
        tone = h.madd(variation, 0.155, 0.925)
        tone = h.mix(tone, 1.0, h.mul(taper, 0.78))
        return tip, tone, local

    tip, tone_a, local_a = feather(row)
    _, tone_b, local_b = feather(h.add(row, 1.0))

    delta = h.sub(along, tip)
    transition = h.ramp(delta, -0.075, 0.085)
    tone = h.mix(tone_a, tone_b, transition)
    local = h.mix(local_a, local_b, transition)

    shadow = h.mul(
        h.ramp(delta, -0.045, 0.070),
        h.ramp(delta, 0.235, 0.070),
    )
    rim = h.mul(
        h.ramp(delta, -0.220, -0.090),
        h.ramp(delta, 0.025, -0.065),
    )
    tone = h.mul(tone, h.madd(shadow, -0.115, 1.0))
    tone = h.mul(tone, h.madd(rim, 0.055, 1.0))

    # Fine barbs follow each feather's two vanes.
    grain_u = h.add(h.mul(u, 0.78), h.mul(h.absolute(local), 1.15))
    grain_v = h.add(h.mul(v, 5.2), h.mul(u, 0.24))
    barbs = h.noise(grain_u, grain_v, seed + 8.6, 1.4, 0.48)
    tone = h.mul(tone, h.madd(barbs, 0.085, 0.9575))

    relief = h.add(
        h.madd(transition, -0.34, 0.64),
        h.mul(along, 0.34),
    )
    relief = h.add(relief, h.mul(rim, 0.075))
    relief = h.sub(relief, h.mul(shadow, 0.115))
    relief = h.add(relief, h.madd(barbs, 0.115, -0.0575))
    return tone, rim, relief, barbs


def flight_feathers(h, phase, along, seed):
    # A continuous vane field with an asymmetric overlap at the outer edge.
    bend = h.mul(h.sine(h.madd(along, 3.4, 0.35)), 0.033)
    p = h.add(phase, bend)
    cell = h.floor(h.add(p, 0.5))
    local = h.sub(h.fract(h.add(p, 0.5)), 0.5)
    variation = h.random_cell(cell, 1.0, seed)
    local = h.add(local, h.mul(h.sub(variation, 0.5), 0.038))
    distance = h.absolute(local)

    shaft = h.ramp(distance, 0.092, 0.025)
    shaft = h.mul(shaft, h.ramp(along, 1.04, 0.78))

    edge = h.ramp(distance, 0.355, 0.49)
    overlap = h.mul(
        h.ramp(local, 0.29, 0.43),
        h.ramp(local, 0.51, 0.45),
    )
    next_vane = h.ramp(local, -0.31, -0.50)
    tone = h.madd(variation, 0.115, 0.945)
    tone = h.mul(tone, h.madd(overlap, -0.155, 1.0))
    tone = h.mul(tone, h.madd(next_vane, 0.055, 1.0))

    barb = h.noise(
        h.add(h.mul(p, 5.6), h.mul(along, 1.35)),
        h.add(h.mul(along, 5.0), h.mul(distance, 1.55)),
        seed + 0.3, 1.7, 0.51,
    )
    tone = h.mul(tone, h.madd(barb, 0.089, 0.9555))
    height = h.add(h.madd(local, -0.17, 0.51), h.mul(shaft, 0.115))
    height = h.sub(height, h.mul(overlap, 0.17))
    height = h.add(height, h.madd(barb, 0.14, -0.07))
    return tone, shaft, edge, height


def apply_face_pattern(h, colour, y, z, x):
    p = S["plume"]
    t = h.mul(h.sub(y, p["start"]), 1.0 / (p["end"] - p["start"]))
    tc = h.ramp(t, -0.10, 1.10)
    curve = h.sub(p["z"], h.mul(tc, p["drop"]))
    curve = h.add(curve, h.mul(h.sine(h.mul(tc, math.pi)), p["bow"]))
    soft = h.noise(h.mul(y, 0.21), h.mul(z, 0.29), 3.12, 1.4)
    curve = h.add(curve, h.madd(soft, 0.38, -0.19))
    plume_width = h.mul(
        p["half_width"],
        h.madd(h.sine(h.mul(tc, math.pi)), 0.49, 0.54),
    )
    d = h.sub(h.absolute(h.sub(z, curve)), plume_width)
    plume = h.ramp(d, 0.36, -0.25)
    plume = h.mul(plume, h.ramp(t, -0.035, 0.08))
    plume = h.mul(plume, h.ramp(t, 1.025, 0.80))
    plume = h.mul(plume, h.ramp(x, 10.5, 15.0))

    silk = h.noise(h.mul(y, 0.18), h.mul(z, 1.32), 8.2, 1.5)
    white = h.tint(linear_colour("white"), h.madd(silk, 0.085, 0.915))
    colour = h.colour(colour, white, plume)

    # The rostral plate is entirely a pigment field on the cheek.
    p = S["mouth_plate"]
    t = h.mul(h.sub(y, p["start"]), 1.0 / (p["end"] - p["start"]))
    tc = h.ramp(t, -0.08, 1.05)
    centre = h.add(p["z"], h.mul(h.square(tc), p["rise"]))
    centre = h.sub(centre, h.mul(h.sine(h.mul(tc, math.pi)), 0.74))
    width = h.mul(
        p["width"],
        h.madd(h.sine(h.mul(tc, math.pi)), 0.40, 0.73),
    )
    width = h.mul(width, h.madd(tc, -0.46, 1.05))
    d = h.sub(h.absolute(h.sub(z, centre)), width)
    plate = h.ramp(d, 0.37, -0.27)
    plate = h.mul(plate, h.ramp(t, -0.20, 0.02))
    plate = h.mul(plate, h.ramp(t, 1.025, 0.85))
    plate = h.mul(plate, h.ramp(x, 3.2, 6.1))
    colour = h.colour(colour, linear_colour("plate"), plate)
    return colour, plume, plate


def feather_material(kind):
    f = S["feathers"]
    h = Shader("BodyPlumage" if kind == "body" else "WingPlumage")
    u, v, dorsal = h.attr("quill")
    ax, ay, az = h.attr("anatomy")
    phase, along, third = h.attr("layer")
    zone_a, zone_b, zone_c = h.attr("zones")

    if kind == "body":
        head, tail, folded = zone_a, zone_b, zone_c
        back = h.ramp(dorsal, -0.48, 0.60)
        belly = h.ramp(dorsal, -0.28, -0.94)

        under = h.colour(linear_colour("breast"), linear_colour("belly"), belly)
        upper = h.colour(
            linear_colour("mantle"), linear_colour("back"),
            h.ramp(dorsal, 0.25, 0.93)
        )
        base = h.colour(under, upper, back)
        head_colour = h.colour(
            linear_colour("throat"), linear_colour("head"),
            h.ramp(dorsal, -0.70, 0.25)
        )
        base = h.colour(base, head_colour, head)

        # The facial feather field becomes finer without a hard neck boundary.
        fu = h.add(
            h.mul(u, 1.0 / f["body_length"]),
            h.mul(
                h.sub(1.0, h.ramp(u, 0.0, 42.0)),
                h.mul(u, 1.0 / f["head_length"] - 1.0 / f["body_length"])
            ),
        )
        fv = h.mul(v, h.mix(
            1.0 / f["body_width"], 1.0 / f["head_width"], head
        ))
        tone, rim, relief, barbs = shingled_feathers(h, fu, fv, 17)
        amplitude = h.mix(1.0, 0.44, head)
        tone = h.mix(1.0, tone, amplitude)
        colour = h.tint(base, tone)
        colour = h.colour(
            colour,
            linear_colour("edge"),
            h.mul(h.mul(rim, amplitude), 0.044),
        )
        relief = h.mix(0.5, relief, amplitude)

        # Folded wings are part of the same smoothly swollen body surface.
        # The long feather field fans posteriorly beneath the shorter coverts.
        ftone, shaft, edge, fheight = flight_feathers(h, phase, along, 41)
        long_mask = h.ramp(
            h.add(along, h.mul(third, 0.13)), 0.345, 0.61
        )
        fold_base = h.colour(
            linear_colour("wing"), linear_colour("flight"), long_mask
        )
        fold_coverts = h.tint(fold_base, tone)
        fold_long = h.tint(fold_base, ftone)
        fold_long = h.colour(
            fold_long, linear_colour("shaft"), h.mul(shaft, 0.105)
        )
        fold_long = h.colour(
            fold_long, linear_colour("edge"), h.mul(edge, 0.044)
        )
        fold_colour = h.colour(fold_coverts, fold_long, long_mask)
        fold_noise = h.noise(h.mul(u, 0.17), h.mul(v, 0.13), 6.8, 1.7)
        fold_mask = h.ramp(
            h.add(folded, h.madd(fold_noise, 0.135, -0.0675)), 0.08, 0.86
        )
        colour = h.colour(colour, fold_colour, fold_mask)
        relief = h.mix(relief, fheight, h.mul(fold_mask, long_mask))

        # A separate, longitudinal feather fan on the short rectrices.
        tail_phase = h.mul(az, 1.0 / 6.65)
        tail_progress = h.ramp(tail, 0.0, 1.0)
        tt, ts, te, th = flight_feathers(h, tail_phase, tail_progress, 59)
        tail_colour = h.tint(linear_colour("flight"), tt)
        tail_colour = h.colour(
            tail_colour, linear_colour("shaft"), h.mul(ts, 0.095)
        )
        colour = h.colour(colour, tail_colour, tail)
        relief = h.mix(relief, th, tail)

        colour, plume, plate = apply_face_pattern(h, colour, ax, ay, az)
        roughness = h.madd(barbs, 0.105, 0.749)
        roughness = h.mix(roughness, 0.755, plume)
        roughness = h.mix(roughness, 0.405, plate)
        relief = h.mix(relief, 0.50, h.mul(plate, 0.80))

        return h.finish(colour, roughness, relief, f["body_bump"], 0.34)

    upper = h.ramp(dorsal, -0.45, 0.45)
    base = h.colour(
        linear_colour("wing_under"), linear_colour("wing"), upper
    )

    cu = h.mul(u, 1.0 / f["covert_length"])
    cv = h.mul(v, 1.0 / f["covert_width"])
    tone, rim, covert_height, barbs = shingled_feathers(h, cu, cv, 27)

    covert = h.tint(base, h.mix(1.0, tone, h.mix(0.63, 1.0, upper)))
    covert = h.colour(
        covert,
        linear_colour("edge"),
        h.mul(rim, h.mix(0.018, 0.041, upper)),
    )

    ftone, shaft, edge, long_height = flight_feathers(h, phase, along, 73)
    exposed = h.colour(
        linear_colour("wing_under"), linear_colour("flight"), upper
    )
    exposed = h.tint(exposed, h.mix(1.0, ftone, h.mix(0.72, 1.0, upper)))
    exposed = h.colour(
        exposed, linear_colour("shaft"),
        h.mul(shaft, h.mix(0.067, 0.127, upper)),
    )
    exposed = h.colour(exposed, linear_colour("edge"), h.mul(edge, 0.040))

    # The distal covert boundary changes with primary length and individual
    # feather tip shape. There is no continuous contrasting wing bar.
    boundary = h.add(
        0.485,
        h.mul(h.sine(h.madd(phase, TAU, 0.8)), 0.027),
    )
    scatter = h.noise(h.mul(phase, 0.78), h.mul(along, 1.65), 25.3, 1.8)
    boundary = h.add(boundary, h.madd(scatter, 0.106, -0.053))
    boundary = h.sub(boundary, h.mul(zone_a, 0.135))
    transition = h.ramp(h.sub(along, boundary), -0.043, 0.052)

    colour = h.colour(covert, exposed, transition)
    relief = h.mix(covert_height, long_height, transition)
    roughness = h.madd(barbs, 0.105, 0.732)
    roughness = h.add(roughness, h.mul(h.sub(1.0, upper), 0.035))
    return h.finish(colour, roughness, relief, f["wing_bump"], 0.37)


def eye_material():
    h = Shader("Eye")
    u, v, _ = h.attr("quill")
    e = S["eye"]
    r = h.sqrt(h.add(h.square(u), h.square(v)))

    pigment = h.noise(h.mul(u, 1.55), h.mul(v, 1.55), 17.2, 1.6)
    iris = h.colour(
        linear_colour("iris_outer"),
        linear_colour("iris"),
        h.madd(pigment, 0.33, 0.64),
    )
    limbus = h.ramp(r, e["iris_radius"] - 0.22, e["iris_radius"] + 0.15)
    iris = h.colour(iris, linear_colour("dark"), limbus)
    pupil = h.ramp(r, e["pupil_radius"] + 0.16, e["pupil_radius"] - 0.12)
    colour = h.colour(iris, linear_colour("dark"), pupil)
    roughness = h.mix(0.218, 0.175, pupil)
    return h.finish(colour, roughness)


def bill_material():
    h = Shader("WaxyBill")
    y, gape_height, lateral = h.attr("quill")
    _, z, x = h.attr("anatomy")
    variation = h.noise(h.mul(y, 0.29), h.mul(z, 0.40), h.mul(x, 0.23), 2.0)

    upper = h.ramp(gape_height, -0.5, 1.4)
    colour = h.colour(
        linear_colour("bill_lower"), linear_colour("bill"), upper
    )
    crown = h.ramp(gape_height, 2.0, 7.9)
    colour = h.colour(
        colour, linear_colour("bill_upper"), h.mul(crown, 0.69)
    )
    colour = h.tint(colour, h.madd(variation, 0.105, 0.9475))

    tip_end = S["bill_tip_colour_end"]
    tip_position = h.add(y, h.madd(variation, 0.70, -0.35))
    tip = h.ramp(tip_position, tip_end + 0.85, tip_end - 1.16)
    colour = h.colour(colour, linear_colour("tip"), tip)

    seam = h.ramp(h.absolute(gape_height), 0.55, 0.12)
    seam = h.mul(seam, h.ramp(lateral, 0.52, 0.91))
    seam = h.mul(seam, h.ramp(y, -119.2, -116.8))
    seam = h.mul(seam, h.ramp(y, -102.0, -105.0))
    colour = h.colour(colour, linear_colour("gape"), h.mul(seam, 0.77))

    roughness = h.madd(variation, 0.085, 0.315)
    return h.finish(colour, roughness, variation, 0.000038, 0.12)


def crest_material():
    h = Shader("Crest")
    u, v, _ = h.attr("quill")
    count = S["crest_feathers"]
    drift = h.noise(h.mul(u, 0.073), h.mul(v, 3.2), 5.3, 1.8)
    f = h.add(h.mul(v, float(count)), h.madd(drift, 0.19, -0.095))
    local = h.absolute(h.sub(h.fract(f), 0.5))
    centre = h.ramp(local, 0.42, 0.09)
    split = h.ramp(local, 0.33, 0.495)
    filament = h.noise(h.mul(u, 0.16), h.mul(v, 14.0), 16.7, 1.5)

    colour = h.colour(
        linear_colour("crest"),
        linear_colour("crest_light"),
        h.mul(centre, 0.43),
    )
    colour = h.tint(colour, h.madd(filament, 0.10, 0.95))
    colour = h.tint(colour, h.madd(split, -0.135, 1.0))
    relief = h.add(h.mul(centre, 0.27), h.mul(filament, 0.22))
    return h.finish(colour, 0.775, relief, S["feathers"]["fine_bump"], 0.26)


def foot_material():
    h = Shader("WebbedFeet")
    y, across, dorsal = h.attr("quill")
    skin = h.noise(h.mul(y, 0.28), h.mul(across, 2.4), 27.0, 1.8)
    value = h.add(h.madd(dorsal, 0.18, 0.49), h.madd(skin, 0.28, -0.14))
    colour = h.colour(
        linear_colour("foot_shadow"), linear_colour("foot"), value
    )
    return h.finish(colour, 0.695, skin, 0.000058, 0.14)


def make_materials():
    MATERIALS["body"] = feather_material("body")
    MATERIALS["wing"] = feather_material("wing")
    MATERIALS["eye"] = eye_material()
    MATERIALS["bill"] = bill_material()
    MATERIALS["crest"] = crest_material()
    MATERIALS["foot"] = foot_material()


def verify_geometry():
    assert len(OBJECTS) == 4
    total = 0
    for obj in OBJECTS:
        mesh = obj.data
        mesh.calc_loop_triangles()
        total += len(mesh.loop_triangles)

        assert len(mesh.materials) > 0
        assert mesh.attributes["detail"].domain == 'FACE'
        assert mesh.attributes["detail"].data_type == 'FLOAT'

        # Each directed edge must have exactly one oppositely directed mate.
        edges = {}
        for polygon in mesh.polygons:
            indices = tuple(polygon.vertices)
            for a, b in zip(indices, indices[1:] + indices[:1]):
                key = (min(a, b), max(a, b))
                if key not in edges:
                    edges[key] = [0, 0]
                edges[key][0] += 1
                edges[key][1] += 1 if a < b else -1

        assert all(count == 2 and winding == 0
                   for count, winding in edges.values()), obj.name
        assert all(math.isfinite(c)
                   for vertex in mesh.vertices for c in vertex.co)

    assert total <= 6000, "Triangle budget exceeded: %d" % total


def build():
    make_materials()
    flying = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    for part in (left, right, floating):
        part.parent = flying
        part.rotation_mode = 'XYZ'

    verify_geometry()


build()
