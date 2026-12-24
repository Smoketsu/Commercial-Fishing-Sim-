import bpy
import bmesh
import mathutils
import math
import random


# Species measurements are in millimetres. Mesh coordinates are in metres.
SPECIES = {
    "name": "Eider",
    "seed": 41723,
    "scale": .001,
    "shoulder": (70, -70, 35),
    "sitting_origin": (0, 0, -600),
    "sitting_head_offset": (0, 14, 185),
    "bill_tip": (-305, -38.2),

    # Longitudinal position, half breadth, dorsal and ventral height,
    # cross-section exponent.
    "head": [
        (-304,  7.3, -35.0, -41.0, .75),
        (-301, 12.5, -31.9, -42.7, .72),
        (-296, 14.8, -27.8, -43.2, .73),
        (-288, 15.5, -21.3, -43.2, .76),
        (-277, 16.2, -12.1, -42.8, .79),
        (-266, 17.6,  -2.9, -42.3, .83),
        (-256, 20.3,   5.6, -42.3, .87),
        (-247, 24.3,  13.3, -43.2, .91),
        (-239, 28.9,  20.1, -44.6, .94),
        (-231, 33.2,  27.0, -46.0, .96),
        (-224, 36.0,  32.8, -46.6, .96),
        (-217, 37.4,  37.0, -46.2, .94),
        (-211, 38.0,  39.2, -45.5, .92),
    ],
    "flight_neck": [
        (-200, 38.0, 40.0, -44.0, .92),
        (-189, 37.5, 39.1, -43.4, .93),
        (-178, 36.1, 36.2, -44.0, .95),
        (-166, 35.4, 33.1, -46.5, .97),
        (-153, 38.5, 34.0, -51.0, .99),
    ],
    "flight_trunk": [
        (-139, 45.0, 40.5, -57.5, 1.00),
        (-124, 55.0, 50.0, -65.5, 1.00),
        (-106, 67.0, 60.5, -73.5,  .99),
        ( -86, 78.0, 69.0, -79.5,  .98),
        ( -66, 84.5, 74.5, -83.0,  .96),
        ( -42, 88.0, 78.5, -86.0,  .95),
        ( -12, 90.0, 79.0, -86.0,  .95),
        (  22, 89.0, 77.5, -83.0,  .96),
        (  55, 86.5, 74.0, -78.0,  .96),
        (  89, 82.0, 68.5, -70.0,  .97),
        ( 121, 76.0, 62.0, -60.0,  .98),
        ( 151, 68.5, 54.0, -48.0,  .98),
        ( 177, 60.0, 47.0, -36.0,  .98),
        ( 196, 53.0, 40.0, -25.0,  .97),
        ( 210, 47.5, 34.0, -15.0,  .95),
        ( 219, 44.5, 30.0,  -8.0,  .91),
        ( 225, 43.0, 27.5,  -3.0,  .87),
    ],
    "shoulder_swelling": (9.0, -68.0, 54.0, 33.0, 32.0),

    # Dorsal y,z, ventral y,z, half breadth, section exponent.
    # Inclined sections carry the continuous skin around the neck bend.
    "sitting_neck": [
        (-185, 225.0, -190.0, 139.0, 38.1, .92),
        (-173, 224.0, -186.5, 136.7, 37.8, .93),
        (-160, 219.0, -185.5, 132.2, 37.1, .95),
        (-148, 209.0, -188.0, 126.0, 37.0, .96),
        (-137, 194.0, -194.0, 118.0, 38.8, .98),
        (-128, 176.0, -203.0, 107.5, 43.0, .99),
        (-121, 157.0, -213.0,  94.0, 49.5, 1.00),
        (-114, 141.0, -221.0,  77.0, 58.5, 1.00),
    ],
    "sitting_trunk": [
        (-104, 127.0, -226,  55.0,  70.0, 1.00),
        ( -90, 117.0, -223,  32.0,  81.5,  .99),
        ( -70, 111.5, -213,   7.0,  90.0,  .98),
        ( -43, 110.0, -192, -19.0,  96.0,  .97),
        ( -12, 110.5, -159, -41.0, 100.0,  .96),
        (  21, 110.0, -113, -57.0, 103.0,  .96),
        (  55, 108.0,  -58, -64.0, 104.0,  .96),
        (  88, 104.0,    0, -65.0, 102.5,  .97),
        ( 118,  98.0,   55, -60.0,  97.0,  .98),
        ( 144,  90.0,   99, -50.0,  88.0,  .98),
        ( 165,  81.0,  134, -36.0,  78.0,  .98),
        ( 181,  72.0,  160, -20.0,  67.0,  .97),
        ( 194,  64.0,  181,  -5.0,  57.0,  .95),
        ( 204,  57.0,  197,   7.0,  49.0,  .93),
        ( 210,  52.0,  207,  15.0,  45.0,  .90),
        ( 214,  49.5,  214,  19.0,  43.0,  .87),
    ],
    "tail": [
        # Centre y, half breadth, centre z, half thickness, tip shaping.
        (235, 43.7, 13.8, 10.0, 0.00),
        (253, 45.0, 15.5,  6.3, 0.00),
        (275, 43.5, 18.0,  4.2, 0.15),
        (295, 40.5, 20.0,  2.9, 0.85),
        (305, 39.0, 21.0,  1.5, 1.00),
    ],
    "sitting_tail_offset": (-11.0, 22.0),
    "tail_rounding": 16.0,
    "tail_notches": (0.0, 3.9, .4, 4.7, .7, 3.7, 1.0),
    "eye": {
        "y": -224.0,
        "z": 5.0,
        "radius_y": 4.65,
        "radius_z": 4.35,
        "depth": 2.15,
        "inset": .32,
        "rings": 3,
        "segments": 10,
    },
    "feet": [
        # y, lateral centre, height, half breadth, half thickness.
        (196, 21.0, -17.3,  5.0, 3.0),
        (218, 23.0,  -4.8,  8.7, 3.8),
        (241, 24.5,   5.8, 11.8, 2.8),
    ],
    "foot_ends": ((185, 20.0, -18.0), (257, 25.0, 10.5)),

    # Position along trunk, angle from the back, angular half width,
    # and convex feather height. The tips curve down onto the black wing.
    "folded_tertials": [
        [
            (2.90, 34.0,  1.0, .3),
            (3.65, 37.0,  7.5, 2.8),
            (4.60, 40.5, 10.0, 3.7),
            (5.65, 44.0, 10.3, 4.1),
            (6.75, 48.0,  9.6, 4.1),
            (7.80, 53.0,  8.3, 3.9),
            (8.85, 59.0,  6.9, 3.5),
            (9.80, 66.0,  4.4, 2.6),
            (10.75, 74.0, 1.0, .3),
        ],
        [
            (4.20, 19.0,  1.0, .3),
            (5.10, 21.5,  7.5, 2.7),
            (6.00, 24.5, 10.0, 3.7),
            (7.00, 28.0, 11.0, 4.4),
            (8.00, 32.5, 10.7, 4.5),
            (9.00, 38.0,  9.4, 4.2),
            (10.00, 44.0, 7.0, 3.6),
            (10.90, 51.0, 4.0, 2.6),
            (11.75, 60.0, 1.0, .3),
        ],
    ],
    "tertial_section": [
        (0.0, 1.0), (.73, .72), (1.0, -.18),
        (0.0, -1.0), (-1.0, -.18), (-.73, .72),
    ],
    "wing": {
        "root_pole": (34.0, -67.0, 24.0),
        "tip_pole": (490.0, 36.0, 35.0),
        "wrist": 270.0,
        "arm_white_fraction": .658,
        "trailing_thickness": 1.9,

        # Leading x,y, trailing x,y, thickness, vertical offset,
        # continuous flight-feather tract coordinate.
        "outline": [
            ( 39, -82,  39, -49, 13.0, -10.0, -62),
            ( 46, -96,  46, -21, 18.0,  -7.5, -51),
            ( 56,-106,  56,  19, 23.0,  -4.0, -40),
            ( 70,-112,  70,  39, 25.0,  -1.0, -30),
            ( 98,-109,  98,  47, 22.0,    .0, -10),
            (110,-108, 110,  45, 21.0,    .2,   0),
            (122,-107, 122,  47, 20.0,    .3,  10),
            (134,-107, 134,  44, 19.5,    .4,  20),
            (146,-108, 146,  45, 19.0,    .5,  30),
            (158,-109, 159,  41, 18.8,    .6,  40),
            (170,-111, 172,  42, 18.5,    .8,  50),
            (182,-113, 185,  37, 18.2,   1.0,  60),
            (194,-116, 199,  37, 18.0,   1.2,  70),
            (206,-119, 213,  31, 17.8,   1.4,  80),
            (218,-122, 227,  30, 17.5,   1.5,  90),
            (230,-125, 242,  23, 17.0,   1.5, 100),
            (242,-127, 257,  22, 16.5,   1.2, 110),
            (254,-128, 276,  14, 16.0,   1.0, 120),
            (270,-128, 299,  10, 15.5,    .7, 140),
            (283,-126, 319,  12, 15.0,    .4, 160),
            (296,-123, 340,  17, 14.5,    .0, 180),
            (307,-119, 361,  26, 14.0,   -.3, 187),
            (317,-115, 372,  31, 13.5,   -.6, 191),
            (324,-112, 376,  30, 13.0,   -.8, 194),
            (329,-109, 374,  22, 12.8,  -1.0, 200),
            (340,-104, 396,  36, 12.3,  -1.2, 207),
            (348, -99, 404,  40, 11.8,  -1.3, 211),
            (354, -95, 407,  38, 11.5,  -1.4, 214),
            (359, -92, 404,  28, 11.2,  -1.5, 220),
            (369, -85, 424,  43, 10.8,  -1.6, 227),
            (377, -79, 432,  47, 10.2,  -1.7, 231),
            (383, -74, 435,  45,  9.8,  -1.8, 234),
            (388, -70, 432,  35,  9.5,  -1.8, 240),
            (397, -62, 448,  49,  9.0,  -1.7, 247),
            (404, -56, 454,  52,  8.5,  -1.6, 251),
            (411, -49, 457,  50,  8.0,  -1.5, 254),
            (416, -44, 453,  39,  7.7,  -1.4, 260),
            (427, -33, 469,  52,  7.0,  -1.2, 269),
            (436, -23, 475,  51,  6.4,  -1.0, 274),
            (442, -16, 472,  42,  6.0,   -.8, 280),
            (453,  -3, 483,  49,  5.5,   -.6, 288),
            (466,  11, 488,  47,  4.5,   -.4, 292),
            (478,  25, 490,  43,  3.4,   -.2, 296),
        ],
        # Chord fraction, section thickness ordinate, side attribute.
        "section": [
            (0.000,  0.00,  0.0),
            (0.041,   .35,  1.0),
            (0.215,   .50,  1.0),
            (0.565,   .34,  1.0),
            (0.850,   .14,  1.0),
            (1.000,   .00,  1.0),
            (1.000,   .00, -1.0),
            (0.610,  -.26, -1.0),
            (0.185,  -.45, -1.0),
            (0.034,  -.28, -1.0),
        ],
    },
    "pattern": {
        "cap_floor": 2.5,
        "cap_rear": -164.0,
        "cap_split_start": -210.0,
        "cap_split_halfwidth": 2.45,
        "nape": (-174.0, -8.0, 40.0, 33.0),
        "bill_edge": -249.5,
        "cheek_point": (-23.0, 17.8, 6.6),
        "frontal_lobe": (-260.0, -8.2, -234.0, 10.0, 5.35),
        "nostril": (-272.0, -16.6, 5.8, 1.75, .42),
        "nail_end": -294.5,
        "flight_rump": (170.0, 9.0, 41.0, 24.0),
        "sitting_rump": (168.0, 38.0, 37.0, 22.0),
        "flight_breast": (-95.0, .43, .0019),
        "sitting_breast": (-111.0, .50, .00165),
        "flight_flank": (33.0, 7.0, 73.0),
        "flight_stern": 150.0,
        "sitting_stern": 149.0,
        "folded_front_angle": 69.0,
        "folded_middle_angle": 29.0,
        "folded_rear_angle": 46.0,
        "edge_width": 5.0,
        "breast_rounding": 30.0,
    },
    "feather": {
        "body_length": 24.0,
        "body_width": 18.8,
        "body_radius": 72.0,
        "covert_length": 30.0,
        "covert_width": 19.0,
        "primary_width": 20.0,
        "strand_spacing": 4.25,
        "bump_distance": .00085,
    },
    "colors": {
        "white":        (228, 227, 220),
        "white_shadow": (207, 207, 201),
        "breast":       (226, 196, 174),
        "breast_high":  (228, 217, 204),
        "black":        (31, 28, 26),
        "cap":          (23, 23, 22),
        "flank_edge":   (74, 62, 52),
        "tail":         (35, 32, 30),
        "nape":         (184, 196, 150),
        "nape_light":   (209, 213, 182),
        "bill":         (138, 137, 102),
        "bill_base":    (111, 122, 100),
        "bill_side":    (152, 148, 108),
        "nail":         (176, 172, 144),
        "mouth":        (68, 73, 61),
        "nostril":      (39, 43, 36),
        "eye":          (35, 24, 17),
        "pupil":        (8, 7, 6),
        "feet":         (92, 103, 86),
        "foot_web":     (104, 113, 94),
        "hand":         (39, 35, 32),
        "secondary":    (31, 29, 28),
        "primary_edge": (66, 58, 49),
        "shaft":        (72, 66, 57),
        "under_covert": (204, 206, 202),
        "under_flight": (93, 88, 81),
        "under_shaft":  (129, 124, 113),
        "tertial":      (223, 223, 215),
    },
    "roughness": {
        "plumage": .805,
        "cap": .765,
        "bill": .398,
        "nail": .34,
        "eye": .125,
        "foot": .65,
        "wing": .80,
    },
}

S = SPECIES
random.seed(S["seed"])
PI = math.pi
TAU = PI * 2.0
V = mathutils.Vector
MATERIALS = {}


def clamp_number(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def signed_power(x, power):
    if abs(x) < 1.0e-12:
        return 0.0
    return math.copysign(abs(x) ** power, x)


def interpolate(a, b, t):
    return a + (b - a) * t


def straight_section(row):
    y, width, top, bottom, exponent = row
    return (y, top, y, bottom, width, exponent)


def section_point(row, angle, shoulder=False):
    yd, zd, yv, zv, width, exponent = row
    sine = signed_power(math.sin(angle), exponent)
    cosine = signed_power(math.cos(angle), exponent)
    f = .5 + .5 * cosine
    y = interpolate(yv, yd, f)
    z = interpolate(zv, zd, f)
    x = width * sine

    if shoulder:
        amount, cy, sy, cz, sz = S["shoulder_swelling"]
        weight = math.exp(-((y - cy) / sy) ** 2 -
                          ((z - cz) / sz) ** 2)
        x += amount * sine * weight
        z += 2.5 * weight * abs(sine) ** 2

    return (x, y, z)


def bill_skin_at(position, sitting_pose):
    p = S["pattern"]
    x, y, z = position
    if sitting_pose:
        y -= S["sitting_head_offset"][1]
        z -= S["sitting_head_offset"][2]

    ax = abs(x)
    cz, length, scale = p["cheek_point"]
    edge = p["bill_edge"] - length / (1.0 + ((z - cz) / scale) ** 2)
    skin = y <= edge

    ay, az, by, bz, radius = p["frontal_lobe"]
    dy = by - ay
    dz = bz - az
    t = clamp_number(((y - ay) * dy + (z - az) * dz) /
                     (dy * dy + dz * dz))
    dist = math.hypot(y - ay - t * dy, z - az - t * dz)
    if dist < radius and 7.0 < ax < 27.0:
        skin = True

    if ax < 6.0 and y > -253.0 and z > -5.0:
        skin = False
    return skin


class MeshBuilder:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.face_materials = []
        self.details = []
        self.tract = []
        self.anatomy = []
        self.flow = []
        self.sharp_edges = set()
        self.material_names = []

    def vertex(self, position, tract=(0.0, 0.0, 0.0),
               anatomy=None, flow=(0.0, 0.0, 0.0)):
        index = len(self.vertices)
        self.vertices.append(tuple(position))
        self.tract.append(tuple(tract))
        self.anatomy.append(tuple(position if anatomy is None else anatomy))
        self.flow.append(tuple(flow))
        return index

    def face(self, indices, material="body", detail=.2):
        indices = tuple(indices)
        if len(indices) < 3 or len(set(indices)) < 3:
            return

        if material not in self.material_names:
            self.material_names.append(material)

        if detail == "bill":
            center = V((0, 0, 0))
            for index in indices:
                center += V(self.vertices[index])
            center /= len(indices)
            sitting_pose = self.flow[indices[0]][0] > .5
            detail = .45 if bill_skin_at(center, sitting_pose) else .2

        self.faces.append(indices)
        self.face_materials.append(self.material_names.index(material))
        self.details.append(float(detail))

    def connect(self, a, b, material="body", detail=.2):
        na = len(a)
        nb = len(b)
        i = 0
        j = 0
        while i < na or j < nb:
            ai = a[i % na]
            bj = b[j % nb]
            next_a = (i + 1) * nb if i < na else 10 ** 12
            next_b = (j + 1) * na if j < nb else 10 ** 12

            if next_a == next_b:
                self.face((ai, a[(i + 1) % na],
                           b[(j + 1) % nb], bj), material, detail)
                i += 1
                j += 1
            elif next_a < next_b:
                self.face((ai, a[(i + 1) % na], bj), material, detail)
                i += 1
            else:
                self.face((ai, b[(j + 1) % nb], bj), material, detail)
                j += 1

    def pole(self, point, ring, material="body", detail=.2, reverse=False):
        for i in range(len(ring)):
            a = ring[i]
            b = ring[(i + 1) % len(ring)]
            self.face((point, a, b) if reverse else (point, b, a),
                      material, detail)

    def close_flat_tail(self, ring):
        n = len(ring)
        quarter = n // 4
        for i in range(-quarter, quarter):
            ids = [
                ring[i % n],
                ring[(i + 1) % n],
                ring[(n // 2 - i - 1) % n],
                ring[(n // 2 - i) % n],
            ]
            unique = []
            for index in ids:
                if index not in unique:
                    unique.append(index)
            self.face(unique, "body", .2)
            for a, b in ((ids[0], ids[1]), (ids[2], ids[3])):
                if a != b:
                    self.sharp_edges.add(tuple(sorted((a, b))))

    def make_object(self, name, origin=(0, 0, 0), local_geometry=False):
        scale = S["scale"]
        origin_vector = V(origin)
        coords = []
        for position in self.vertices:
            point = V(position)
            if not local_geometry:
                point -= origin_vector
            coords.append(tuple(point * scale))

        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(coords, [], self.faces)
        mesh.update()

        for material_name in self.material_names:
            mesh.materials.append(MATERIALS[material_name])

        for i, polygon in enumerate(mesh.polygons):
            polygon.material_index = self.face_materials[i]
            polygon.use_smooth = True

        for attribute_name, data in (
            ("tract", self.tract),
            ("anatomy", self.anatomy),
            ("flow", self.flow),
        ):
            attribute = mesh.attributes.new(
                name=attribute_name, type='FLOAT_VECTOR', domain='POINT')
            attribute.data.foreach_set(
                "vector", [value for vector in data for value in vector])

        detail = mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE')
        detail.data.foreach_set("value", self.details)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

        for edge in bm.edges:
            if not edge.is_manifold:
                bm.free()
                raise RuntimeError("Open surface in " + name)
            key = tuple(sorted((edge.verts[0].index, edge.verts[1].index)))
            if key in self.sharp_edges:
                edge.smooth = False

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = tuple(origin_vector * scale)
        return obj


def add_eyes(builder, head_offset):
    eye = S["eye"]
    y = eye["y"]
    z = eye["z"]
    head_row = min(S["head"], key=lambda row: abs(row[0] - y))

    def surface_x(row, z_value):
        _, radius, upper, lower, power = row
        c = clamp_number(
            (z_value - .5 * (upper + lower)) /
            (.5 * (upper - lower)), -.999, .999)
        c = signed_power(c, 1.0 / power)
        return radius * max(0.0, 1.0 - c * c) ** (.5 * power)

    x = surface_x(head_row, z)
    head_index = S["head"].index(head_row)
    before = S["head"][head_index - 1]
    after = S["head"][head_index + 1]
    dxdy = ((surface_x(after, z) - surface_x(before, z)) /
            (after[0] - before[0]))
    dxdz = .5 * (surface_x(head_row, z + 1.0) -
                 surface_x(head_row, z - 1.0))

    for side in (-1, 1):
        normal = V((side, -dxdy, -dxdz)).normalized()
        tangent_y = V((side * dxdy, 1, 0)).normalized()
        tangent_z = normal.cross(tangent_y).normalized()
        if tangent_z.z < 0:
            tangent_z.negate()

        center = V((side * x, y, z)) + V(head_offset)
        center -= normal * eye["inset"]
        n = eye["segments"]

        def eye_vertex(u, v, w):
            position = (center +
                        tangent_y * (u * eye["radius_y"]) +
                        tangent_z * (v * eye["radius_z"]) +
                        normal * (w * eye["depth"]))
            return builder.vertex(position, (u, v, w))

        back = eye_vertex(0, 0, -1)
        previous = None

        for k in range(1, eye["rings"] + 1):
            phi = -PI / 2 + PI * k / (eye["rings"] + 1)
            ring = []
            for j in range(n):
                a = TAU * j / n
                ring.append(eye_vertex(
                    math.cos(phi) * math.cos(a),
                    math.cos(phi) * math.sin(a),
                    math.sin(phi)))
            if previous is None:
                builder.pole(back, ring, "eye", 1.0)
            else:
                builder.connect(previous, ring, "eye", 1.0)
            previous = ring

        front = eye_vertex(0, 0, 1)
        builder.pole(front, previous, "eye", 1.0, True)


def add_feet(builder):
    for side in (-1, 1):
        start, end = S["foot_ends"]
        first = builder.vertex(
            (side * start[1], start[0], start[2]), (0, 0, 0))
        previous = None

        for k, row in enumerate(S["feet"]):
            y, center_x, z, width, depth = row
            ring = []
            for j in range(8):
                a = TAU * j / 8
                u = math.sin(a)
                v = math.cos(a)
                px = side * (center_x + width * u)
                py = y + (3.4 * abs(u) if k == 2 else 0.0)
                pz = z + depth * v - .55 * u * u
                ring.append(builder.vertex(
                    (px, py, pz), (u, k / 2.0, v)))

            if previous is None:
                builder.pole(first, ring, "foot")
            else:
                builder.connect(previous, ring, "foot")
            previous = ring

        tip = builder.vertex(
            (side * end[1], end[0], end[2]), (0, 1.15, 0))
        builder.pole(tip, previous, "foot", .2, True)


def add_tail(builder, previous, sitting_pose, distance):
    offset_y, offset_z = (
        S["sitting_tail_offset"] if sitting_pose else (0.0, 0.0))
    previous_y = 225.0

    for i, (y, width, middle, depth, cut) in enumerate(S["tail"]):
        n = 24 if sitting_pose or i >= 3 else 20
        distance += y - previous_y
        previous_y = y
        ring = []

        for j in range(n):
            a = TAU * j / n
            u = math.sin(a)
            v = math.cos(a)
            lateral = signed_power(u, .88)
            tip_index = int(round(
                math.asin(clamp_number(abs(u))) / (PI / 2) * 6))
            notch = S["tail_notches"][min(6, tip_index)]
            loss = cut * (S["tail_rounding"] * u * u + notch)
            px = width * lateral
            py = y + offset_y - loss
            pz = (middle + offset_z + depth * v +
                  1.25 * (1.0 - u * u) - 1.6 * u * u)

            ring.append(builder.vertex(
                (px, py, pz),
                (distance - loss, math.sin(a), math.cos(a)),
                flow=(float(sitting_pose), 1.0, 0.0)))

        builder.connect(previous, ring)
        previous = ring

    builder.close_flat_tail(previous)


def folded_section_position(q, angle, side):
    sections = S["sitting_trunk"]
    i = min(len(sections) - 2, max(0, int(math.floor(q))))
    f = clamp_number(q - i)
    p0 = V(section_point(sections[i], side * angle))
    p1 = V(section_point(sections[i + 1], side * angle))
    return p0.lerp(p1, f)


def folded_normal(q, angle, side):
    tangent_s = (
        folded_section_position(q + .035, angle, side) -
        folded_section_position(q - .035, angle, side))
    tangent_a = (
        folded_section_position(q, angle + .012, side) -
        folded_section_position(q, angle - .012, side))
    normal = tangent_a.cross(tangent_s).normalized()
    outward = V((side * math.sin(angle), 0, math.cos(angle)))
    if normal.dot(outward) < 0:
        normal.negate()
    return normal


def add_folded_tertials(builder):
    for side in (-1, 1):
        for feather_index, rows in enumerate(S["folded_tertials"]):
            previous = None
            first_pole = None

            for k, (q, degrees, half_width, height) in enumerate(rows):
                angle = math.radians(degrees)
                longitudinal = k / (len(rows) - 1)

                if k == 0 or k == len(rows) - 1:
                    point = folded_section_position(q, angle, side)
                    point -= folded_normal(q, angle, side) * 1.25
                    pole = builder.vertex(
                        point, (0, longitudinal, 0),
                        flow=(feather_index, side, 0))
                    if k == 0:
                        first_pole = pole
                    else:
                        builder.pole(pole, previous, "tertial", .2, True)
                    continue

                ring = []
                for across, convex in S["tertial_section"]:
                    local_angle = angle + math.radians(half_width * 1.32) * across
                    point = folded_section_position(q, local_angle, side)
                    normal = folded_normal(q, local_angle, side)

                    if convex >= 0:
                        lift = convex * height * .46 - .10
                    else:
                        lift = convex * 3.3 - .55

                    point += normal * lift
                    ring.append(builder.vertex(
                        point, (across, longitudinal, convex),
                        flow=(feather_index, side, height)))

                if previous is None:
                    builder.pole(first_pole, ring, "tertial")
                else:
                    builder.connect(previous, ring, "tertial")
                previous = ring


def build_bird(sitting_pose):
    builder = MeshBuilder()
    offset = V(S["sitting_head_offset"] if sitting_pose else (0, 0, 0))
    tip_y, tip_z = S["bill_tip"]
    tip = builder.vertex(
        V((0, tip_y, tip_z)) + offset,
        (0, 0, 1), flow=(float(sitting_pose), 0, 1))

    rows = []
    for i, row in enumerate(S["head"]):
        if sitting_pose:
            n = 16 if i < 7 else 24
        else:
            n = 12 if i < 7 else 20
        rows.append((straight_section(row), n, True, False))

    if sitting_pose:
        for row in S["sitting_neck"]:
            rows.append((row, 24, False, False))
        for i, row in enumerate(S["sitting_trunk"]):
            n = 28 if 2 <= i <= 8 else 24
            rows.append((row, n, False, False))
    else:
        for row in S["flight_neck"]:
            rows.append((straight_section(row), 20, False, False))
        for row in S["flight_trunk"]:
            rows.append((straight_section(row), 24, False, True))

    previous = None
    previous_center = V((0, tip_y, tip_z)) + offset
    distance = 0.0

    for k, (row, n, is_head, shoulder) in enumerate(rows):
        yd, zd, yv, zv, width, exponent = row
        center = V((0, .5 * (yd + yv), .5 * (zd + zv)))
        if is_head:
            center += offset

        distance += (center - previous_center).length
        previous_center = center
        ring = []

        for j in range(n):
            a = TAU * j / n
            point = V(section_point(row, a, shoulder))
            if is_head:
                point += offset

            ring.append(builder.vertex(
                point,
                (distance, math.sin(a), math.cos(a)),
                flow=(float(sitting_pose), 0.0, float(is_head))))

        if previous is None:
            builder.pole(tip, ring, "body", .45)
        else:
            builder.connect(previous, ring, "body",
                            "bill" if k <= 10 else .2)
        previous = ring

    add_tail(builder, previous, sitting_pose, distance)
    add_eyes(builder, offset)

    if sitting_pose:
        add_folded_tertials(builder)
    else:
        add_feet(builder)

    return builder


def body():
    return build_bird(False).make_object(S["name"])


def wing(side):
    data = S["wing"]
    builder = MeshBuilder()
    shoulder = S["shoulder"]
    origin = (side * shoulder[0], shoulder[1], shoulder[2])

    rx, ry, rz = data["root_pole"]
    root = builder.vertex(
        (side * rx, ry, rz), (-70, .5, 0),
        anatomy=(rx, ry, rz), flow=(0, rx, side))
    previous = None

    for xl, yl, xt, yt, thickness, elevation, feather_s in data["outline"]:
        ring = []
        chord = math.hypot(xt - xl, yt - yl)

        for t, profile, surface in data["section"]:
            x = interpolate(xl, xt, t)
            y = interpolate(yl, yt, t)
            camber = thickness * .32 * math.sin(PI * t)
            trailing = min(data["trailing_thickness"], thickness * .50)
            z = shoulder[2] + elevation + camber + thickness * profile

            if t == 1.0:
                z += .5 * trailing * surface
            elif t > .5:
                z += .28 * trailing * surface * ((t - .5) / .5)

            ring.append(builder.vertex(
                (side * x, y, z),
                (feather_s, t, surface),
                anatomy=(x, y, z),
                flow=(chord, xl, side)))

        if previous is None:
            builder.pole(root, ring, "wing")
        else:
            builder.connect(previous, ring, "wing")
            for index in (5, 6):
                builder.sharp_edges.add(tuple(sorted(
                    (previous[index], ring[index]))))

        previous = ring

    tx, ty, tz = data["tip_pole"]
    tip = builder.vertex(
        (side * tx, ty, tz), (300, .45, 0),
        anatomy=(tx, ty, tz), flow=(3, tx, side))
    builder.pole(tip, previous, "wing", .2, True)

    name = "Move_LeftWing" if side > 0 else "Move_RightWing"
    return builder.make_object(name, origin)


def sitting():
    obj = build_bird(True).make_object(
        "Move_Sitting", S["sitting_origin"], local_geometry=True)
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# -------------------------------------------------------------------
# Procedural materials using longitudinal and circumferential mesh
# attributes. All colour constants are specified in display sRGB.
# -------------------------------------------------------------------

def srgb_channel(value):
    value /= 255.0
    if value <= .04045:
        return value / 12.92
    return ((value + .055) / 1.055) ** 2.4


def color(name):
    return tuple(srgb_channel(v) for v in S["colors"][name]) + (1.0,)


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
        return self * -1.0

    def __abs__(self):
        return self.g.math("ABSOLUTE", self)

    def __pow__(self, exponent):
        return self.g.math("POWER", self, exponent)


class ShaderGraph:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        tree = self.material.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()
        self.counter = 0
        self.attrs = {}
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.output = self.node("ShaderNodeOutputMaterial")
        self.links.new(self.bsdf.outputs["BSDF"],
                       self.output.inputs["Surface"])

    def node(self, node_id):
        node = self.nodes.new(node_id)
        node.location = (
            -2850 + (self.counter % 13) * 210,
            1100 - (self.counter // 13) * 240)
        self.counter += 1
        return node

    def set(self, socket, value):
        if isinstance(value, Scalar):
            self.links.new(value.socket, socket)
        elif isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, c=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        self.set(node.inputs[0], a)
        if b is not None:
            self.set(node.inputs[1], b)
        if c is not None:
            self.set(node.inputs[2], c)
        return Scalar(self, node.outputs[0])

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def smooth_min(self, a, b, radius):
        h = self.clamp(.5 + .5 * (b - a) / radius)
        return b + (a - b) * h - radius * h * (1.0 - h)

    def smooth_max(self, a, b, radius):
        return -self.smooth_min(-a, -b, radius)

    def sqrt(self, value):
        return self.math("SQRT", self.maximum(value, 0.0))

    def sin(self, value):
        return self.math("SINE", value)

    def floor(self, value):
        return self.math("FLOOR", value)

    def fract(self, value):
        return self.math("FRACT", value)

    def clamp(self, value):
        node = self.node("ShaderNodeClamp")
        self.set(node.inputs["Value"], value)
        node.inputs["Min"].default_value = 0.0
        node.inputs["Max"].default_value = 1.0
        return Scalar(self, node.outputs["Result"])

    def smooth(self, a, b, value):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            if a > b:
                return 1.0 - self.smooth(b, a, value)
        node = self.node("ShaderNodeMapRange")
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True
        self.set(node.inputs["Value"], value)
        self.set(node.inputs["From Min"], a)
        self.set(node.inputs["From Max"], b)
        node.inputs["To Min"].default_value = 0.0
        node.inputs["To Max"].default_value = 1.0
        return Scalar(self, node.outputs["Result"])

    def ramp(self, distance, width=5.0):
        return self.smooth(-width * .5, width * .5, distance)

    def vector(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ")
        self.set(node.inputs[0], x)
        self.set(node.inputs[1], y)
        self.set(node.inputs[2], z)
        return node.outputs[0]

    def attribute(self, name):
        if name not in self.attrs:
            attr = self.node("ShaderNodeAttribute")
            attr.attribute_type = 'GEOMETRY'
            attr.attribute_name = name
            separate = self.node("ShaderNodeSeparateXYZ")
            self.links.new(attr.outputs["Vector"], separate.inputs[0])
            self.attrs[name] = tuple(
                Scalar(self, output) for output in separate.outputs)
        return self.attrs[name]

    def noise(self, x, y, z=0.0, detail=2.0, roughness=.55):
        node = self.node("ShaderNodeTexNoise")
        node.noise_dimensions = '3D'
        self.set(node.inputs["Vector"], self.vector(x, y, z))
        node.inputs["Scale"].default_value = 1.0
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        return Scalar(self, node.outputs["Fac"])

    def hash(self, x, y, seed):
        node = self.node("ShaderNodeTexWhiteNoise")
        node.noise_dimensions = '3D'
        self.set(node.inputs["Vector"], self.vector(x, y, seed))
        return Scalar(self, node.outputs["Value"])

    def mix(self, a, b, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MIX'
        self.set(node.inputs[0], factor)
        self.set(node.inputs[1], a)
        self.set(node.inputs[2], b)
        return node.outputs[0]

    def multiply(self, rgb, factor):
        node = self.node("ShaderNodeMixRGB")
        node.blend_type = 'MULTIPLY'
        node.inputs[0].default_value = 1.0
        self.set(node.inputs[1], rgb)
        if isinstance(factor, (float, int)):
            factor = (factor, factor, factor, 1.0)
        self.set(node.inputs[2], factor)
        return node.outputs[0]

    def finish(self, rgb, roughness, height=None,
               strength=.22, distance=None):
        self.set(self.bsdf.inputs["Base Color"], rgb)
        self.set(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump")
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = (
                S["feather"]["bump_distance"] if distance is None else distance)
            self.set(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        self.bsdf.location = (350, 150)
        self.output.location = (680, 150)
        return self.material


def scalar_mix(a, b, factor):
    return a + (b - a) * factor


def elliptical_distance(g, x, y, rx, ry):
    u = x / rx
    v = y / ry
    return (g.sqrt(u * u + v * v) - 1.0) * min(rx, ry)


def capsule_distance(g, x, y, ax, ay, bx, by, radius):
    dx = bx - ax
    dy = by - ay
    t = g.clamp(((x - ax) * dx + (y - ay) * dy) /
                (dx * dx + dy * dy))
    u = x - (ax + dx * t)
    v = y - (ay + dy * t)
    return g.sqrt(u * u + v * v) - radius


def shingles(g, along, across, length, width, seed):
    # Each staggered row has independent tip lengths, widths, tones and
    # offsets. Adjacent vanes overlap along rounded, irregular boundaries.
    warp = g.noise(along / 61.0, across / 42.0, seed, 2.0) - .5
    bend = g.noise(along / 38.0, across / 55.0, seed + 10, 2.0) - .5
    drift = g.noise(along / 93.0, across / 78.0, seed + 18, 1.0) - .5

    u = along / length + warp * .79 + bend * .31 + drift * .36
    v = across / width + bend * .73 + warp * .29 + drift * .43

    row = g.floor(u)
    row_f = g.fract(u)
    offset = g.hash(row, 2.0, seed) * .77 + row * .467
    column_f = v + offset
    column = g.floor(column_f)
    fraction = g.fract(column_f)

    h0 = g.hash(column, row, seed + 1)
    h1 = g.hash(column + 1.0, row, seed + 1)
    w0 = g.hash(column, row, seed + 2)
    w1 = g.hash(column + 1.0, row, seed + 2)

    d0 = fraction - (w0 - .5) * .15
    d1 = fraction - 1.0 - (w1 - .5) * .15

    tip0 = .81 + (h0 - .5) * .23 - d0 * d0 * (1.32 + w0 * .53)
    tip1 = .81 + (h1 - .5) * .23 - d1 * d1 * (1.32 + w1 * .53)
    tip = g.smooth_max(tip0, tip1, .045)

    boundary = (row_f - tip) * length
    choose = g.smooth(-.13, .13, tip1 - tip0)
    tone0 = g.hash(column, row, seed + 3)
    tone1 = g.hash(column + 1.0, row, seed + 3)
    tone = scalar_mix(tone0, tone1, choose) - .5

    reveal = (g.smooth(.02, .30, row_f) *
              (1.0 - g.smooth(-1.7, 3.0, boundary)))
    tone *= reveal

    shadow = (g.smooth(-.7, 2.7, boundary) *
              (1.0 - g.smooth(2.7, 7.5, boundary)) *
              (1.0 - g.smooth(.91, 1.0, row_f)))
    lip = (g.smooth(-6.4, -2.0, boundary) *
           (1.0 - g.smooth(-2.0, 1.4, boundary)))

    curvature = g.clamp(1.0 - abs(boundary + 4.1) / 10.2)
    ridge = lip * .47 + curvature * .24 - shadow * .37
    return tone, shadow, lip, ridge, warp


def feather_material():
    g = ShaderGraph("Eider | Contour plumage and bill")
    p = S["pattern"]
    f = S["feather"]
    r = S["roughness"]

    x, y, z = g.attribute("anatomy")
    along, sin_a, cos_a = g.attribute("tract")
    sitting_flag, tail_flag, head_flag = g.attribute("flow")
    ax = abs(x)
    angle = g.math("ARCTAN2", sin_a, cos_a)
    around = angle * f["body_radius"]
    hy = y - sitting_flag * S["sitting_head_offset"][1]
    hz = z - sitting_flag * S["sitting_head_offset"][2]

    tone, shadow, lip, ridge, warp = shingles(
        g, along, around, f["body_length"], f["body_width"], 13.0)

    strand = g.noise(
        along / 24.0, around / f["strand_spacing"],
        .7 + sin_a * .75, 1.4, .52) - .5
    fine = g.noise(
        along / 12.0, around / 3.7, cos_a * 1.4, 1.0, .45) - .5

    edge_variation = warp * 6.5 + strand * 5.0 + (lip - shadow) * 1.6
    width = p["edge_width"]

    # A single curved boundary links the breast, flank and folded wing.
    # Its dorsal portion follows the actual angular body coordinate.
    b0, b1, b2 = p["flight_breast"]
    a0, a1, a2 = p["sitting_breast"]
    breast_flight = b0 - b1 * z + b2 * z * z
    zs = z - 17.0
    breast_sitting = a0 - a1 * zs + a2 * zs * zs

    f0, f1, f2 = p["flight_flank"]
    flight_top = f0 + f1 * g.sin((y + 46.0) / f2)
    flight_flank = g.smooth_min(
        (y - breast_flight) * .91,
        flight_top - z,
        p["breast_rounding"])

    front_angle = p["folded_front_angle"]
    middle_angle = p["folded_middle_angle"]
    rear_angle = p["folded_rear_angle"]

    angular_limit = scalar_mix(
        front_angle, middle_angle, g.smooth(-149.0, -4.0, y))
    angular_limit = scalar_mix(
        angular_limit, rear_angle, g.smooth(42.0, 168.0, y))

    sitting_top_distance = (
        abs(angle) - angular_limit * (PI / 180.0)) * 76.0
    sitting_flank = g.smooth_min(
        (y - breast_sitting) * .89,
        sitting_top_distance,
        p["breast_rounding"] + 5.0)

    flank_distance = scalar_mix(flight_flank, sitting_flank, sitting_flag)

    flight_stern = (y - p["flight_stern"] -
                    .21 * (z - 31.0) +
                    .0014 * x * x)
    sitting_stern = (y - p["sitting_stern"] -
                     .24 * (z - 64.0) +
                     .0014 * x * x)
    stern_distance = scalar_mix(
        flight_stern, sitting_stern, sitting_flag)

    black_distance = g.smooth_max(flank_distance, stern_distance, 26.0)
    black_field = g.ramp(black_distance + edge_variation, width)
    black_field = g.maximum(black_field, tail_flag)

    # The rump patches wrap around the sides, clear of the dorsal stern.
    ry0, rz0, rw0, rh0 = p["flight_rump"]
    ry1, rz1, rw1, rh1 = p["sitting_rump"]
    rump0 = elliptical_distance(
        g, y - ry0, z - rz0 + .105 * (y - ry0), rw0, rh0)
    rump1 = elliptical_distance(
        g, y - ry1, z - rz1 + .12 * (y - ry1), rw1, rh1)
    rump_dist = scalar_mix(rump0, rump1, sitting_flag)
    rump = (g.ramp(-rump_dist + edge_variation * .85, width) *
            g.smooth(20.0, 36.0, ax) *
            (1.0 - tail_flag))
    black_field *= 1.0 - rump

    breast_z = scalar_mix(z, z - 38.0, sitting_flag)
    breast_y = scalar_mix(y + 122.0, y + 176.0, sitting_flag)
    peach = (1.0 - g.smooth(24.0, 112.0, abs(breast_y))) * (
        1.0 - g.smooth(22.0, 83.0, breast_z))
    peach *= 1.0 - g.smooth(85.0, 135.0, abs(breast_z))

    white = g.mix(color("white"), color("breast_high"), peach)
    white = g.mix(
        white, color("breast"),
        peach * g.smooth(20.0, -45.0, breast_z) * .82)
    dark = g.mix(color("black"), color("tail"), tail_flag)
    base = g.mix(white, dark, black_field)

    # Nape wash on the rear cheeks with a soft transition into the neck.
    ny, nz, nr_y, nr_z = p["nape"]
    nape_dist = elliptical_distance(
        g, hy - ny + .18 * (hz - nz), hz - nz, nr_y, nr_z)
    nape = 1.0 - g.smooth(-24.0, 13.0, nape_dist + warp * 9.0 + strand * 16.0)
    nape *= g.smooth(-222.0, -193.0, hy)
    nape *= 1.0 - g.smooth(-151.0, -125.0, hy)
    nape_color = g.mix(
        color("nape_light"), color("nape"),
        g.smooth(6.0, 27.0, ax) * .76 + .16)
    base = g.mix(base, nape_color, nape * .92)

    # Rounded rear cap, low orbital margin and tapering white split.
    cap_floor = (p["cap_floor"] -
                 2.8 * g.sin((hy + 224.0) / 28.0) +
                 .00275 * (hy + 218.0) * (hy + 218.0))
    cap_rear = (p["cap_rear"] -
                .0125 * (hz - 17.0) * (hz - 17.0) -
                .0055 * (ax - 16.0) * (ax - 16.0))

    cap_dist = g.smooth_min(
        hz - cap_floor, cap_rear - hy, 12.0)
    cap_dist = g.smooth_min(cap_dist, hy + 263.0, 6.5)
    cap = g.ramp(cap_dist + edge_variation * .30, 4.2)

    split_progress = g.smooth(
        p["cap_split_start"], p["cap_split_start"] + 35.0, hy)
    split_width = p["cap_split_halfwidth"] * (
        .55 + split_progress * .92)
    split = (split_progress *
             (1.0 - g.smooth(-1.0, 1.35, ax - split_width)) *
             g.smooth(9.0, 26.0, hz))
    cap *= 1.0 - split
    base = g.mix(base, color("cap"), cap)

    head_quiet = ((1.0 - g.smooth(-172.0, -125.0, hy)) *
                  (1.0 - g.smooth(70.0, 115.0, abs(hz))))
    intensity = scalar_mix(1.0, .30, head_quiet)
    edge_dark = black_field * (1.0 - cap) * intensity

    # Warm feather margins on the flanks, with subdued pale plumage.
    base = g.mix(base, color("flank_edge"),
                 g.clamp(lip * edge_dark * (.36 + tone * .7)))
    modulation = (
        1.0 + tone * (.13 + .75 * black_field) * intensity
        - shadow * (.060 + .42 * black_field) * intensity
        + strand * (.17 + .55 * black_field)
        + fine * (.07 + .20 * black_field) - .03)
    modulation = g.minimum(modulation, 1.03 + black_field * .8)
    base = g.multiply(base, modulation)

    # Directional rectrices through the closed tail.
    tail_coord = x / 12.8 + .0025 * (y - 245.0) * x / 12.8
    tail_f = abs(g.fract(tail_coord + .5) - .5)
    tail_shaft = 1.0 - g.smooth(.036, .16, tail_f)
    tail_edge = g.smooth(.32, .50, tail_f)
    tail_color = g.mix(
        color("tail"), color("flank_edge"),
        tail_shaft * .32 + tail_edge * .17)
    tail_color = g.multiply(tail_color, .97 + strand * .16)
    base = g.mix(base, tail_color, tail_flag)

    # The cheek tongue and paired frontal lobes are painted onto the
    # continuous wedge. No separate facial ridges or mouth geometry.
    cp_z, cp_length, cp_scale = p["cheek_point"]
    cheek_q = abs(hz - cp_z) / cp_scale
    cheek_extension = cp_length / (1.0 + cheek_q * cheek_q)
    bill_boundary = p["bill_edge"] - cheek_extension
    bill_dist = bill_boundary - hy

    la, lb, lc, ld, lr = p["frontal_lobe"]
    lobe_dist = -capsule_distance(g, hy, hz, la, lb, lc, ld, lr)
    lobe_dist = g.smooth_min(lobe_dist, ax - 7.1, 2.0)
    lobe_dist = g.smooth_min(
        lobe_dist, 26.0 - ax + .15 * (hy + 240.0), 2.0)
    bill_dist = g.smooth_max(bill_dist, lobe_dist, 2.7)

    central = (g.smooth(-265.0, -245.0, hy) *
               (1.0 - g.smooth(4.0, 10.0, ax)) *
               g.smooth(-10.0, 3.0, hz))
    bill = g.ramp(bill_dist + edge_variation * .20, 2.7)
    bill *= 1.0 - central
    bill *= 1.0 - g.smooth(-231.0, -220.0, hy)

    billgrain = g.noise(hy / 12.0, ax / 6.2, hz / 8.0, 1.6) - .5
    billcolor = g.mix(
        color("bill"), color("bill_base"),
        g.smooth(-277.0, -234.0, hy))
    billcolor = g.mix(
        billcolor, color("bill_side"),
        g.smooth(7.0, 18.0, ax) * .56)
    billcolor = g.multiply(billcolor, 1.0 + billgrain * .083)

    nail = 1.0 - g.smooth(
        p["nail_end"] - 3.0, p["nail_end"] + 3.2,
        hy + .013 * ax * ax)
    billcolor = g.mix(billcolor, color("nail"), nail * .93)

    mouth_height = (-38.7 + .105 * (hy + 302.0) +
                    .85 * g.sin((hy + 296.0) / 17.0))
    mouth = 1.0 - g.smooth(.22, 1.50, abs(hz - mouth_height))
    mouth *= g.smooth(-304.0, -298.0, hy)
    mouth *= 1.0 - g.smooth(-260.0, -249.0, hy)
    mouth *= g.smooth(5.0, 12.0, ax)
    billcolor = g.mix(billcolor, color("mouth"), mouth * .58)

    no_y, no_z, no_length, no_depth, no_slope = p["nostril"]
    nose_dist = elliptical_distance(
        g, hy - no_y, hz - no_z - no_slope * (hy - no_y),
        no_length, no_depth)
    nostril = ((1.0 - g.smooth(-.72, .82, nose_dist)) *
               g.smooth(6.0, 13.0, ax))
    billcolor = g.mix(billcolor, color("nostril"), nostril * .94)
    base = g.mix(base, billcolor, bill)

    feather_rough = (r["plumage"] + tone * .085 + strand * .055 -
                     cap * (r["plumage"] - r["cap"]))
    bill_rough = (r["bill"] + billgrain * .055 -
                  nail * (r["bill"] - r["nail"]) + nostril * .12)
    rough = scalar_mix(feather_rough, bill_rough, bill)

    feather_height = (
        ridge * intensity * (.43 + black_field * .69) +
        strand * .30 + fine * .14)
    feather_height = scalar_mix(
        feather_height,
        tail_shaft * .23 - tail_edge * .15 + strand * .12,
        tail_flag)
    height = scalar_mix(feather_height, billgrain * .036, bill)

    return g.finish(base, rough, height, .55)


def wing_material():
    g = ShaderGraph("Eider | Flight feathers and coverts")
    f = S["feather"]
    w = S["wing"]
    s, t, surface = g.attribute("tract")
    x, y, z = g.attribute("anatomy")
    chord, leading_x, side = g.attribute("flow")

    top = g.smooth(-.42, .42, surface)
    hand = g.smooth(
        w["wrist"] - 12.0, w["wrist"] + 13.0,
        leading_x + 8.0 * t)

    u = t * 145.0
    v = s + 5.5 * g.sin(PI * t) - 5.0 * t * (1.0 - hand)
    tone, shadow, lip, ridge, warp = shingles(
        g, u + 2.8 * g.sin(s / 34.0), v,
        f["covert_length"], f["covert_width"], 34.0)
    covert_strand = g.noise(u / 23.0, v / 4.5, side, 1.5) - .5

    # Increasing convergence toward the wrist gives the outer primaries
    # their natural fan while preserving the individual cut tip positions.
    fan = g.maximum(s - 145.0, 0.0) * .34 * (1.0 - t) * hand
    primary_coord = (s + fan) / f["primary_width"]
    primary_coord += (
        .16 * g.sin(PI * t) * (1.0 - .5 * hand) +
        .10 * t * (1.0 - hand) +
        .06 * g.sin(s / 44.0) * (1.0 - t))

    feather_id = g.floor(primary_coord)
    lateral = g.fract(primary_coord) - .5
    shaft_position = .052 * g.sin(t * PI) + .026 * hand
    shaft_distance = abs(lateral - shaft_position)
    shaft = 1.0 - g.smooth(.025, .128, shaft_distance)
    shaft *= (g.smooth(.08, .34, t) *
              (1.0 - g.smooth(.86, 1.01, t)))

    primary_tone = g.hash(feather_id, side, 85.0) - .5
    overlap = g.smooth(.27, .49, lateral)
    vane_edge = g.smooth(.335, .49, abs(lateral))
    vane_noise = g.noise(
        (u + 15.0 * abs(lateral)) / 5.0,
        (s + u * .23) / 24.0, side * .55, 1.25, .4) - .5

    upper_flight = g.mix(color("secondary"), color("hand"), hand)
    upper_flight = g.mix(
        upper_flight, color("primary_edge"), vane_edge * .55)
    upper_flight = g.mix(upper_flight, color("shaft"), shaft * .45)
    lower_flight = g.mix(
        color("under_flight"), color("under_shaft"),
        shaft * .42 + vane_edge * .11)

    flight_color = g.mix(lower_flight, upper_flight, top)
    flight_color = g.multiply(
        flight_color,
        1.0 + primary_tone * .42 - overlap * .34 + vane_noise * .50)

    # Irregular greater coverts form the white-to-black arm boundary.
    covert_limit = (
        w["arm_white_fraction"] +
        .019 * g.sin(s / 15.0) +
        .051 * warp + .025 * (lip - shadow))
    covert_limit = scalar_mix(
        covert_limit, .46 + .039 * warp, hand)
    coverts = 1.0 - g.smooth(-.018, .018, t - covert_limit)

    arm_white = 1.0 - g.smooth(
        w["wrist"] - 8.0, w["wrist"] + 8.0,
        leading_x + 13.0 * (t - .28) + 16.0 * warp + 5.0 * (lip - shadow))
    upper_covert = g.mix(color("hand"), color("white"), arm_white)
    lower_covert = g.mix(
        color("under_covert"), color("white_shadow"),
        .35 * (1.0 - hand))
    covert_color = g.mix(lower_covert, upper_covert, top)

    covert_mod = (
        1.0 + tone * .16 - shadow * .10 +
        covert_strand * .16 - .02)
    covert_color = g.multiply(
        covert_color, g.minimum(covert_mod, 1.0))

    rgb = g.mix(flight_color, covert_color, coverts)

    # Long pale tertials sweep aft over the inner secondaries.
    inner_curve = (130.0 + 25.0 * g.sin(t * PI) -
                   47.0 * g.smooth(.66, 1.0, t))
    inner = (
        (1.0 - g.smooth(-3.0, 3.0, x - inner_curve + 2.7 * warp)) *
        g.smooth(.37, .65, t) *
        (1.0 - g.smooth(.93, 1.0, t)) * top)

    inner_color = g.multiply(
        color("tertial"),
        g.minimum(1.0, .97 + vane_noise * .16 - vane_edge * .16))
    rgb = g.mix(rgb, inner_color, inner)

    height_flight = (
        shaft * .24 - overlap * .18 - vane_edge * .065 +
        vane_noise * .125)
    height_coverts = ridge * .61 + covert_strand * .14
    height = scalar_mix(height_flight, height_coverts, coverts)

    rough = (
        S["roughness"]["wing"] +
        primary_tone * .045 * (1.0 - coverts) +
        tone * .054 * coverts + covert_strand * .024)

    return g.finish(rgb, rough, height, .55, .00075)


def eye_material():
    g = ShaderGraph("Eider | Dark brown eye")
    u, v, w = g.attribute("tract")
    radius = g.sqrt(u * u + v * v)
    iris = g.smooth(.40, .74, radius)
    rgb = g.mix(color("pupil"), color("eye"), iris)
    return g.finish(rgb, S["roughness"]["eye"])


def foot_material():
    g = ShaderGraph("Eider | Olive webbing")
    across, along, top = g.attribute("tract")
    grain = g.noise(
        along * 7.0, across * 5.0, top * 2.0, 1.6) - .5
    web = (g.smooth(.23, .95, along) *
           g.smooth(.07, .84, abs(across)))
    rgb = g.mix(color("feet"), color("foot_web"), web)
    rgb = g.multiply(rgb, 1.0 + grain * .10)
    return g.finish(
        rgb, S["roughness"]["foot"] + grain * .05,
        grain * .12, .14, .00024)


def tertial_material():
    """Long white back feathers: a fine shaft, combed barbs, greyer thin edges."""
    g = ShaderGraph("Eider | Long white tertials")
    across, along, convex = g.attribute("tract")
    index, side, height = g.attribute("flow")
    q = abs(across + .10 * g.sin(along * PI))
    shaft = (1.0 - g.smooth(.02, .11, q)) * (1.0 - g.smooth(.80, .97, along))
    barbs = g.noise((along * 9.0 + q * 1.5) * 2.2, across * 4.0, index * 3.0 + side, 2.0) - .5
    comb = g.noise(along * 46.0 + q * 9.0, across * 1.3, index * 5.0 + side, 1.0) - .5
    edge = g.smooth(.52, 1.0, abs(across))
    under = g.smooth(.1, -.4, convex)
    rgb = g.mix(color("tertial"), color("white_shadow"), g.clamp(edge * .75 + barbs * .5))
    rgb = g.mix(rgb, color("under_flight"), g.clamp(under * .85 + g.smooth(.80, 1.0, abs(across)) * .45))
    rgb = g.multiply(rgb, 1.0 - shaft * .20 + barbs * .16 + comb * .20)
    return g.finish(rgb, .80 + barbs * .06, shaft * .5 + comb * .5 + barbs * .3, .55, .0007)


def build_materials():
    MATERIALS["body"] = feather_material()
    MATERIALS["wing"] = wing_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["foot"] = foot_material()
    MATERIALS["tertial"] = tertial_material()


def triangle_count(obj):
    return sum(len(polygon.vertices) - 2
               for polygon in obj.data.polygons)


def build_eider():
    build_materials()

    flying = body()
    left = wing(1)
    right = wing(-1)
    floating = sitting()

    for part in (left, right, floating):
        part.parent = flying
        part.matrix_parent_inverse = mathutils.Matrix.Identity(4)

    objects = (flying, left, right, floating)
    total = sum(triangle_count(obj) for obj in objects)

    if total > 6000:
        raise RuntimeError("Triangle budget exceeded: " + str(total))

    for obj in objects:
        detail = obj.data.attributes.get("detail")
        if (detail is None or detail.domain != 'FACE' or
                detail.data_type != 'FLOAT'):
            raise RuntimeError("Missing face detail on " + obj.name)

        for attribute_name in ("tract", "anatomy", "flow"):
            attribute = obj.data.attributes.get(attribute_name)
            if attribute is None or attribute.domain != 'POINT':
                raise RuntimeError(
                    "Missing feather coordinates on " + obj.name)

    bpy.context.view_layer.update()
    return objects


build_eider()
