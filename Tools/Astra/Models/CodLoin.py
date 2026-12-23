import bpy
import bmesh
import mathutils
import math
import random

# CodLoin
# One closed mesh and one bakeable Principled material.
# All construction dimensions are in millimetres.
# No UV layers or external resources are created.

random.seed(731904)

PI = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt

WIDTH = 120.0
LENGTH = 385.0
HEIGHT = 44.0


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def bell(x, centre, radius):
    d = (x - centre) / radius
    return math.exp(-d * d)


def spline(points, x):
    if x <= points[0][0]:
        return points[0][1]

    if x >= points[-1][0]:
        return points[-1][1]

    for i in range(len(points) - 1):
        x0, v0 = points[i]
        x1, v1 = points[i + 1]

        if x0 <= x <= x1:
            xa, va = points[max(0, i - 1)]
            xb, vb = points[min(len(points) - 1, i + 2)]

            m0 = (v1 - va) / (x1 - xa)
            m1 = (vb - v0) / (xb - x0)

            t = (x - x0) / (x1 - x0)
            t2 = t * t
            t3 = t2 * t
            h = x1 - x0

            return (
                (2.0 * t3 - 3.0 * t2 + 1.0) * v0
                + (t3 - 2.0 * t2 + t) * h * m0
                + (-2.0 * t3 + 3.0 * t2) * v1
                + (t3 - t2) * h * m1
            )

    return points[-1][1]


# --------------------------------------------------------------------
# Silhouette and muscle mass
# --------------------------------------------------------------------

left_outline = [
    (0.0, -54.8),
    (14.0, -56.8),
    (33.0, -58.6),
    (58.0, -60.0),
    (83.0, -59.2),
    (106.0, -57.7),
    (131.0, -58.2),
    (156.0, -57.4),
    (184.0, -54.3),
    (210.0, -52.5),
    (233.0, -52.8),
    (254.0, -51.2),
    (279.0, -49.4),
    (304.0, -45.8),
    (328.0, -42.2),
    (350.0, -38.4),
    (369.0, -34.2),
    (385.0, -30.7),
]

right_outline = [
    (0.0, 54.4),
    (16.0, 56.2),
    (37.0, 57.6),
    (62.0, 59.1),
    (88.0, 59.4),
    (110.0, 57.4),
    (136.0, 54.1),
    (155.0, 53.0),
    (179.0, 52.5),
    (204.0, 49.5),
    (224.0, 46.2),
    (245.0, 44.5),
    (266.0, 41.8),
    (286.0, 40.4),
    (305.0, 37.3),
    (329.0, 33.7),
    (350.0, 28.2),
    (370.0, 22.0),
    (385.0, 16.7),
]

height_outline = [
    (0.0, 39.5),
    (13.0, 40.8),
    (36.0, 42.0),
    (62.0, 43.5),
    (85.0, 43.0),
    (108.0, 42.6),
    (132.0, 41.8),
    (151.0, 40.1),
    (175.0, 39.0),
    (201.0, 37.3),
    (223.0, 35.1),
    (247.0, 32.8),
    (269.0, 30.0),
    (293.0, 26.1),
    (313.0, 22.5),
    (332.0, 19.3),
    (350.0, 15.7),
    (366.0, 11.8),
    (379.0, 8.4),
    (385.0, 6.8),
]

edge_samples = [
    random.uniform(-1.0, 1.0)
    for _ in range(128)
]

secondary_samples = [
    random.uniform(-1.0, 1.0)
    for _ in range(128)
]


def sampled_noise(samples, y, step):
    v = max(0.0, y / step)
    k = int(v)
    t = v - k
    t = t * t * (3.0 - 2.0 * t)
    return lerp(samples[k], samples[k + 1], t)


def rag(y):
    return sampled_noise(edge_samples, y, 4.35)


def slow_rag(y):
    return sampled_noise(secondary_samples, y, 8.9)


def outlines(y):
    fade = smooth(0.0, 15.0, y)
    end_fade = 1.0 - 0.67 * smooth(365.0, 385.0, y)

    left = spline(left_outline, y)

    left += fade * (
        0.36 * sin(y * 0.096 + 0.7)
        + 0.19 * sin(y * 0.213 + 1.3)
        + 0.19 * slow_rag(y)
    )

    right = spline(right_outline, y)

    right += fade * end_fade * (
        0.66 * sin(y * 0.121 + 0.91)
        + 1.02 * slow_rag(y)
        + 1.14 * rag(y)
    )

    right -= 1.55 * bell(y, 118.0, 5.8)
    right -= 1.95 * bell(y, 201.0, 6.2)
    right -= 1.39 * bell(y, 311.0, 5.2)

    height = spline(height_outline, y)

    height += fade * (
        0.27 * sin(y * 0.082 + 0.3)
        + 0.16 * sin(y * 0.153 + 1.6)
    )

    return left, right, height


# The cross-section rolls around the full shoulder and slopes into
# a feathered margin. The final two samples lie on the table.

profile = [
    (0.067, 0.000, 0.000),
    (0.036, 0.021, 0.009),
    (0.015, 0.077, 0.018),
    (0.004, 0.173, 0.030),
    (0.000, 0.313, 0.044),
    (0.007, 0.474, 0.059),
    (0.023, 0.625, 0.079),
    (0.052, 0.759, 0.105),
    (0.096, 0.869, 0.141),
    (0.155, 0.944, 0.190),
    (0.224, 0.985, 0.246),
    (0.295, 1.000, 0.311),
    (0.367, 0.987, 0.376),
    (0.438, 0.956, 0.441),
    (0.508, 0.904, 0.509),
    (0.579, 0.824, 0.579),
    (0.649, 0.712, 0.649),
    (0.716, 0.584, 0.716),
    (0.776, 0.448, 0.776),
    (0.834, 0.300, 0.834),
    (0.885, 0.191, 0.885),
    (0.929, 0.121, 0.929),
    (0.957, 0.087, 0.957),
    (0.978, 0.064, 0.957),
    (0.993, 0.043, 0.957),
    (1.000, 0.022, 0.957),
    (0.981, 0.000, 0.957),
    (0.944, 0.000, 0.957),
]

NC = len(profile)


def body_point(y, j, tag_length=0.0):
    u, zh, w = profile[j]
    left, right, height = outlines(y)

    span = right - left
    along = y / LENGTH
    fade = smooth(0.0, 14.0, y)

    shoulder_shift = (
        0.015 * sin(y * 0.025 + 0.52)
        + 0.008 * sin(y * 0.058 + 1.7)
        - 0.009 * bell(y, 207.0, 41.0)
    )

    shape_u = u + shoulder_shift * sin(PI * u) * zh
    x = left + span * shape_u

    margin = smooth(0.79, 1.0, u)

    x += fade * margin * (
        0.35 * sin(y * 0.33 + 4.3 * u)
        + 0.21 * sin(y * 0.18 + 0.6)
    )

    exponent = (
        1.009
        + 0.047 * sin(y * 0.024 + 0.73)
        + 0.057 * smooth(266.0, 385.0, y)
    )

    z = height * pow(max(zh, 0.0), exponent)

    if zh > 0.0:
        z *= (
            1.0
            + 0.012 * sin(y * 0.030 + u * 5.6 + 0.5)
            + 0.007 * sin(y * 0.059 - u * 4.0)
        )

        muscle = (
            0.72 * bell(y, 71.0, 35.0) * bell(u, 0.23, 0.25)
            - 0.79 * bell(y, 143.0, 27.0) * bell(u, 0.55, 0.24)
            + 0.67 * bell(y, 185.0, 32.0) * bell(u, 0.38, 0.20)
            - 0.58 * bell(y, 244.0, 31.0) * bell(u, 0.24, 0.22)
            + 0.45 * bell(y, 286.0, 26.0) * bell(u, 0.53, 0.30)
        )

        z += fade * smooth(0.11, 0.53, zh) * muscle

        z += (
            fade
            * smooth(0.10, 0.44, zh)
            * (1.0 - smooth(0.78, 1.0, u))
            * (1.0 - 0.63 * along)
            * (
                0.25 * sin(y * 0.049 + u * 5.4)
                + 0.16 * sin(y * 0.091 - u * 5.2 + 0.7)
            )
        )

        z *= 1.0 + margin * fade * (
            0.105 * rag(y)
            + 0.068 * slow_rag(y)
        )

    # Continuous attached flesh tag with a flattened contact surface.
    tag_weights = {
        23: 0.355,
        24: 0.827,
        25: 1.000,
        26: 0.993,
    }

    tag_weight = tag_weights.get(j, 0.0)
    extend = tag_length * tag_weight

    if extend > 0.0:
        x += extend
        amount = smooth(0.0, 10.0, tag_length)

        if j == 23:
            z = lerp(z, 1.83, amount)
        elif j == 24:
            z = lerp(z, 1.19, amount)
        elif j == 25:
            z = lerp(z, 0.49, amount)

    if j in (0, 26, 27):
        z = 0.0
    else:
        z = max(0.085, z)

    py = y - smooth(315.0, 385.0, y) * 0.105 * (x + 30.7)
    py += 0.285 * extend

    return mathutils.Vector((x, py, z))


# --------------------------------------------------------------------
# Fourteen anatomical muscle flakes
# --------------------------------------------------------------------

stations = [
    0.0,
    32.6,
    60.8,
    94.0,
    123.1,
    156.2,
    182.6,
    216.0,
    245.3,
    275.7,
    299.3,
    324.9,
    346.8,
    366.1,
    385.0,
]

# Three turns and five longitudinal offsets for each membrane.
# The centre point wanders across the loin and the outer turns
# vary independently in depth.

folds = [
    None,
    (0.189, 0.454, 0.779, 3.9, -9.4, 12.5, -6.6, 5.7),
    (0.244, 0.532, 0.834, 2.1, -10.3, 14.1, -3.8, 8.1),
    (0.209, 0.476, 0.761, 5.2, -6.5, 10.0, -9.3, 3.3),
    (0.269, 0.571, 0.846, 4.1, -8.8, 14.4, -5.9, 4.7),
    (0.229, 0.494, 0.783, 7.7, -6.1, 11.7, -8.1, 7.0),
    (0.175, 0.428, 0.733, 2.4, -11.4, 13.4, -6.9, 3.6),
    (0.213, 0.498, 0.809, 5.4, -8.6, 9.1, -4.1, 6.6),
    (0.258, 0.568, 0.837, 3.8, -6.0, 12.7, -7.1, 5.7),
    (0.203, 0.470, 0.766, 2.8, -8.3, 8.4, -6.2, 3.5),
    (0.249, 0.539, 0.838, 4.6, -5.3, 10.1, -3.7, 5.9),
    (0.186, 0.441, 0.738, 3.4, -6.8, 8.6, -5.4, 2.8),
    (0.247, 0.517, 0.789, 1.8, -4.2, 6.7, -2.9, 4.6),
    (0.177, 0.458, 0.818, 2.1, -3.5, 5.6, -2.9, 2.1),
    None,
]

# Separate optical strengths help prevent a repeated contour pattern.
membrane_strengths = [
    0.0, 0.73, 1.00, 0.51, 0.84,
    0.63, 0.98, 0.47, 0.86, 0.58,
    0.76, 0.95, 0.53, 0.68, 0.0,
]


def soft_hinge(x, radius):
    return 0.5 * (x + sqrt(x * x + radius * radius))


def boundary_y(k, w):
    if k == 0:
        return 0.0

    if k == 14:
        return LENGTH

    a, b, c, v0, v1, v2, v3, v4 = folds[k]

    knots = (0.0, a, b, c, 1.0)
    values = (v0, v1, v2, v3, v4)

    slopes = [
        (values[i + 1] - values[i]) / (knots[i + 1] - knots[i])
        for i in range(4)
    ]

    value = v0 + slopes[0] * w

    for i in range(1, 4):
        radius = (
            0.042
            + 0.011 * sin(k * 1.91 + i * 1.72)
            + 0.005 * cos(k * 0.93 + i * 1.27)
        )

        value += (slopes[i] - slopes[i - 1]) * (
            soft_hinge(w - knots[i], radius)
            - soft_hinge(-knots[i], radius)
        )

    value += (
        0.78 * sin(w * 11.0 + k * 2.71)
        + 0.36 * sin(w * 19.0 - k * 1.63)
    )

    return stations[k] + value


boundaries = [
    [boundary_y(k, profile[j][2]) for j in range(NC)]
    for k in range(15)
]

# Only three partings receive geometric depth.

parting_specs = {
    2: (12, 16.4, 1.76),
    6: (16, 15.7, 1.88),
    11: (11, 12.3, 1.46),
}

part_weights = {}

for k, (centre_column, radius, depth) in parting_specs.items():
    line = [
        body_point(boundaries[k][j], j)
        for j in range(NC)
    ]

    distances = [0.0]

    for j in range(1, NC):
        distances.append(
            distances[-1] + (line[j] - line[j - 1]).length
        )

    midpoint = distances[centre_column]
    weights = []

    for j in range(NC):
        d = distances[j] - midpoint
        local_radius = radius * (1.075 if d < 0.0 else 0.925)
        t = abs(d) / local_radius

        if t >= 1.0 or j < 6 or j > 20:
            weight = 0.0
        else:
            weight = cos(0.5 * PI * t) ** 1.23

        weights.append(weight)

    part_weights[k] = weights


rows = []

for k in range(14):
    rows.append(("boundary", k, 0.0, 0.0))

    if k in parting_specs:
        rows.append(("support", k, 1.46, 0.0))
        rows.append(("support", k, 3.18, 0.0))

    if k == 8:
        tag_rows = [
            (0.185, 0.00),
            (0.251, 0.43),
            (0.290, 3.35),
            (0.325, 8.20),
            (0.368, 11.61),
            (0.426, 12.64),
            (0.486, 12.18),
            (0.543, 9.73),
            (0.592, 3.01),
            (0.684, 0.00),
        ]

        for t, elongation in tag_rows:
            rows.append(("ordinary", k, t, elongation))
    else:
        divisions = 4 if k < 9 else 3

        for subdivision in range(1, divisions):
            rows.append(
                ("ordinary", k, subdivision / divisions, 0.0)
            )

    if k + 1 in parting_specs:
        rows.append(("support", k + 1, -3.18, 0.0))
        rows.append(("support", k + 1, -1.46, 0.0))

rows.append(("boundary", 14, 0.0, 0.0))

verts = []
faces = []
face_types = []

attributes = {
    "CodLayer": [],
    "CodAcross": [],
    "CodCoreX": [],
    "CodStrand": [],
    "CodOpening": [],
    "CodTag": [],
    "CodThickness": [],
    "CodInterval": [],
    "CodMembrane": [],
}

rest_section = [
    body_point(64.0, j)
    for j in range(NC)
]

arc = [0.0]

for j in range(1, NC):
    arc.append(
        arc[-1] + (rest_section[j] - rest_section[j - 1]).length
    )

arc_origin = arc[13]


for ri, (kind, k, value, tag_length) in enumerate(rows):
    for j in range(NC):
        u, zh, w = profile[j]

        opening = 0.0
        depression = 0.0

        if kind == "ordinary":
            y = lerp(boundaries[k][j], boundaries[k + 1][j], value)
            layer = k + value
            interval = boundaries[k + 1][j] - boundaries[k][j]

            membrane = lerp(
                membrane_strengths[k],
                membrane_strengths[k + 1],
                smooth(0.25, 0.75, value),
            )

        elif kind == "boundary":
            y = boundaries[k][j]
            layer = float(k)
            membrane = membrane_strengths[k]

            if k == 0:
                interval = boundaries[1][j] - boundaries[0][j]
            elif k == 14:
                interval = boundaries[14][j] - boundaries[13][j]
            else:
                interval = (
                    boundaries[k + 1][j] - boundaries[k - 1][j]
                ) * 0.5

            if k in parting_specs:
                weight = part_weights[k][j]
                depression = parting_specs[k][2] * weight
                opening = weight

        else:
            weight = part_weights[k][j]
            membrane = membrane_strengths[k]

            irregularity = (
                1.0
                + 0.11 * sin(j * 1.73 + k * 0.64)
                + 0.052 * cos(j * 2.51 - k)
            )

            offset = value * lerp(1.0, irregularity, weight)
            y = boundaries[k][j] + offset

            if offset > 0.0:
                interval = boundaries[k + 1][j] - boundaries[k][j]
            else:
                interval = boundaries[k][j] - boundaries[k - 1][j]

            layer = k + offset / interval

            if abs(value) < 2.0:
                depression = (
                    0.21 if value > 0.0 else 0.12
                ) * weight
                opening = (
                    0.32 if value > 0.0 else 0.19
                ) * weight
            else:
                depression = -0.055 * weight

        point = body_point(y, j, tag_length)
        point.z -= depression

        left, right, local_height = outlines(y)
        centre_x = (left + right) * 0.5

        tag_factor = (
            smooth(0.0, 10.0, tag_length)
            * smooth(0.935, 1.0, u)
        )

        verts.append(point)

        attributes["CodLayer"].append(layer)
        attributes["CodAcross"].append(u)
        attributes["CodCoreX"].append(point.x - centre_x)
        attributes["CodStrand"].append(arc[j] - arc_origin)
        attributes["CodOpening"].append(opening)
        attributes["CodTag"].append(tag_factor)
        attributes["CodThickness"].append(local_height * zh)
        attributes["CodInterval"].append(clamp(interval, 15.0, 38.0))
        attributes["CodMembrane"].append(membrane)


def idx(row, col):
    return row * NC + col


def triangle(a, b, c, surface="flesh"):
    faces.append((a, b, c))
    face_types.append(surface)


def quad_split(a, b, c, d, surface):
    ac = (verts[a] - verts[c]).length_squared
    bd = (verts[b] - verts[d]).length_squared

    if ac <= bd:
        triangle(a, b, c, surface)
        triangle(a, c, d, surface)
    else:
        triangle(a, b, d, surface)
        triangle(b, c, d, surface)


for r in range(len(rows) - 1):
    for j in range(NC):
        nj = (j + 1) % NC

        a = idx(r, j)
        b = idx(r, nj)
        c = idx(r + 1, nj)
        d = idx(r + 1, j)

        surface = "sole" if j in (26, 27) else "flesh"
        quad_split(a, b, c, d, surface)


def close_end(row, front):
    surface = "knife" if front else "tail"

    def cap(a, b, c):
        a = idx(row, a)
        b = idx(row, b)
        c = idx(row, c)

        if front:
            triangle(a, c, b, surface)
        else:
            triangle(a, b, c, surface)

    for j in range(1, 25):
        cap(0, j, j + 1)

    cap(0, 25, 27)
    cap(27, 25, 26)


close_end(0, True)
close_end(len(rows) - 1, False)

# --------------------------------------------------------------------
# Physical dimensions, topology and shading boundaries
# --------------------------------------------------------------------

xmin = min(v.x for v in verts)
xmax = max(v.x for v in verts)
ymin = min(v.y for v in verts)
ymax = max(v.y for v in verts)
zmin = min(v.z for v in verts)
zmax = max(v.z for v in verts)

sx = WIDTH / (xmax - xmin)
sy = LENGTH / (ymax - ymin)
sz = HEIGHT / (zmax - zmin)

cx = (xmin + xmax) * 0.5
cy = (ymin + ymax) * 0.5

positions = [
    (
        (v.x - cx) * sx * 0.001,
        (v.y - cy) * sy * 0.001,
        (v.z - zmin) * sz * 0.001,
    )
    for v in verts
]

for i in range(len(verts)):
    attributes["CodCoreX"][i] *= sx
    attributes["CodStrand"][i] *= sx
    attributes["CodThickness"][i] *= sz
    attributes["CodInterval"][i] *= sy

mesh = bpy.data.meshes.new("CodLoin")
mesh.from_pydata(positions, [], faces)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

assert all(e.is_manifold for e in bm.edges), "Open surface"
assert all(e.is_contiguous for e in bm.edges), "Inconsistent winding"
assert bm.calc_volume(signed=True) > 0.0, "Inward-facing shell"

bm.free()

for poly, surface in zip(mesh.polygons, face_types):
    poly.use_smooth = surface == "flesh"

edge_surfaces = {}

for poly, surface in zip(mesh.polygons, face_types):
    vs = list(poly.vertices)

    for i, a in enumerate(vs):
        b = vs[(i + 1) % len(vs)]
        key = tuple(sorted((a, b)))
        edge_surfaces.setdefault(key, set()).add(surface)

for edge in mesh.edges:
    key = tuple(sorted(edge.vertices))

    if len(edge_surfaces.get(key, ())) > 1:
        edge.use_edge_sharp = True

for name, values in attributes.items():
    attr = mesh.attributes.new(
        name=name,
        type="FLOAT",
        domain="POINT",
    )
    attr.data.foreach_set("value", values)

knife_attr = mesh.attributes.new(
    name="CodKnife",
    type="FLOAT",
    domain="CORNER",
)

sole_attr = mesh.attributes.new(
    name="CodSole",
    type="FLOAT",
    domain="CORNER",
)

tail_attr = mesh.attributes.new(
    name="CodTailCut",
    type="FLOAT",
    domain="CORNER",
)

for poly, surface in zip(mesh.polygons, face_types):
    for li in poly.loop_indices:
        knife_attr.data[li].value = float(surface == "knife")
        sole_attr.data[li].value = float(surface == "sole")
        tail_attr.data[li].value = float(surface == "tail")

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 4000, "Triangle budget exceeded"

obj = bpy.data.objects.new("CodLoin", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# --------------------------------------------------------------------
# Single procedural material
# --------------------------------------------------------------------

mat = bpy.data.materials.new("CodLoin_FreshAtlanticFlesh")
mat.use_nodes = True
mat.diffuse_color = (0.65, 0.607, 0.548, 1.0)

mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links

nodes.clear()

node_levels = {}
level_counts = {}


def make_node(node_type, label=""):
    n = nodes.new(node_type)

    if label:
        n.label = label

    return n


def connect(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def arrange(n, dependencies=()):
    level = 0

    for dep in dependencies:
        if isinstance(dep, bpy.types.NodeSocket):
            level = max(
                level,
                node_levels.get(dep.node.name, 0) + 1,
            )

    count = level_counts.get(level, 0)
    level_counts[level] = count + 1
    node_levels[n.name] = level

    n.location = (
        -2600.0 + level * 238.0,
        1600.0 - count * 260.0,
    )
    n.width = 172.0

    return n


def math_node(operation, a, b=None, c=None, label=""):
    n = make_node("ShaderNodeMath", label)
    n.operation = operation

    connect(n.inputs[0], a)

    if b is not None:
        connect(n.inputs[1], b)

    if c is not None:
        connect(n.inputs[2], c)

    arrange(n, (a, b, c))
    return n.outputs[0]


def add(a, b):
    return math_node("ADD", a, b)


def sub(a, b):
    return math_node("SUBTRACT", a, b)


def mul(a, b):
    return math_node("MULTIPLY", a, b)


def mad(a, b, c):
    return math_node("MULTIPLY_ADD", a, b, c)


def absolute(a):
    return math_node("ABSOLUTE", a)


def maximum(a, b):
    return math_node("MAXIMUM", a, b)


def minimum(a, b):
    return math_node("MINIMUM", a, b)


def inverse(a):
    return sub(1.0, a)


def saturate(a):
    return minimum(1.0, maximum(0.0, a))


def mix_value(a, b, t):
    return mad(sub(b, a), t, a)


def soft(a, low, high, out_low=0.0, out_high=1.0, label=""):
    n = make_node("ShaderNodeMapRange", label)
    n.data_type = "FLOAT"
    n.interpolation_type = "SMOOTHSTEP"
    n.clamp = True

    connect(n.inputs[0], a)
    connect(n.inputs[1], low)
    connect(n.inputs[2], high)
    connect(n.inputs[3], out_low)
    connect(n.inputs[4], out_high)

    arrange(n, (a, low, high, out_low, out_high))
    return n.outputs[0]


def rgb(r, g, b):
    return (r, g, b, 1.0)


def mix_color(a, b, factor, label=""):
    n = make_node("ShaderNodeMix", label)
    n.data_type = "RGBA"
    n.blend_type = "MIX"
    n.clamp_factor = True

    connect(n.inputs[0], factor)
    connect(n.inputs[6], a)
    connect(n.inputs[7], b)

    arrange(n, (a, b, factor))
    return n.outputs[2]


def combine(x, y, z):
    n = make_node("ShaderNodeCombineXYZ")

    connect(n.inputs[0], x)
    connect(n.inputs[1], y)
    connect(n.inputs[2], z)

    arrange(n, (x, y, z))
    return n.outputs[0]


def vec_op(operation, a, b):
    n = make_node("ShaderNodeVectorMath")
    n.operation = operation

    connect(n.inputs[0], a)
    connect(n.inputs[1], b)

    arrange(n, (a, b))
    return n.outputs["Vector"]


def vscale(a, scale):
    n = make_node("ShaderNodeVectorMath")
    n.operation = "SCALE"

    connect(n.inputs[0], a)
    connect(n.inputs["Scale"], scale)

    arrange(n, (a, scale))
    return n.outputs["Vector"]


def vmul(a, b):
    return vec_op("MULTIPLY", a, b)


def vadd(a, b):
    return vec_op("ADD", a, b)


def attribute(name):
    n = make_node("ShaderNodeAttribute", name)
    n.attribute_type = "GEOMETRY"
    n.attribute_name = name

    arrange(n)
    return n.outputs["Fac"]


def noise(vector, detail=1.5, roughness=0.47,
          distortion=0.0, label=""):
    n = make_node("ShaderNodeTexNoise", label)
    n.noise_dimensions = "3D"

    if hasattr(n, "normalize"):
        n.normalize = True

    connect(n.inputs["Vector"], vector)
    connect(n.inputs["Scale"], 1.0)
    connect(n.inputs["Detail"], detail)
    connect(n.inputs["Roughness"], roughness)
    connect(n.inputs["Distortion"], distortion)

    arrange(n, (vector,))
    return n.outputs["Fac"]


def field(vector, dimensions, offset, detail=1.5,
          roughness=0.47, distortion=0.0, label=""):
    q = vmul(
        vector,
        (
            1.0 / dimensions[0],
            1.0 / dimensions[1],
            1.0 / dimensions[2],
        ),
    )

    q = vadd(q, offset)

    return noise(
        q,
        detail,
        roughness,
        distortion,
        label,
    )


texcoord = make_node("ShaderNodeTexCoord", "Local coordinates")
arrange(texcoord)

position = vscale(texcoord.outputs["Object"], 1000.0)
P = vadd(position, (0.0, 192.5, 0.0))

xyz = make_node("ShaderNodeSeparateXYZ", "Physical millimetres")
connect(xyz.inputs[0], P)
arrange(xyz, (P,))

X = xyz.outputs["X"]
Y = xyz.outputs["Y"]
Z = xyz.outputs["Z"]

layer = attribute("CodLayer")
across = attribute("CodAcross")
core_x = attribute("CodCoreX")
strand = attribute("CodStrand")
opening = attribute("CodOpening")
tag = attribute("CodTag")
thickness = attribute("CodThickness")
interval = attribute("CodInterval")
membrane_weight = attribute("CodMembrane")

knife = attribute("CodKnife")
sole = attribute("CodSole")
tail_cut = attribute("CodTailCut")

end_faces = maximum(knife, tail_cut)
outer = inverse(maximum(end_faces, sole))

# --------------------------------------------------------------------
# Broad changes in flesh colour and optical density
# --------------------------------------------------------------------

cloud = field(
    P, (38.0, 69.0, 31.0),
    (4.37, 1.13, 8.77),
    1.85, 0.46, 0.24,
    "Broad pearly flesh",
)

blush_cloud = field(
    P, (30.5, 54.0, 25.0),
    (15.62, 6.17, 2.23),
    1.75, 0.49, 0.31,
    "Natural pink undertones",
)

milk = field(
    P, (17.2, 31.0, 18.5),
    (2.54, 11.48, 5.63),
    1.60, 0.45, 0.19,
    "Milky connective tissue",
)

pocket = field(
    P, (11.8, 20.5, 13.7),
    (9.12, 4.01, 13.50),
    1.35, 0.43, 0.29,
    "Small clear areas",
)

fine_cloud = field(
    P, (7.8, 14.0, 8.1),
    (17.95, 8.72, 1.59),
    1.15, 0.43, 0.12,
    "Soft variation within muscle",
)

warm_cloud = field(
    P, (49.0, 96.0, 37.0),
    (13.74, 21.53, 5.67),
    1.30, 0.45, 0.18,
    "Large warm ivory areas",
)

thin_edge = soft(
    add(across, mul(sub(milk, 0.5), 0.135)),
    0.510, 0.982,
    label="Clear feathered margin",
)

tail = soft(
    add(Y, mul(sub(cloud, 0.5), 31.0)),
    203.0, 383.0,
    label="Thin glassier tail",
)

shoulder_side = inverse(soft(across, 0.018, 0.215))
low_flesh = inverse(soft(thickness, 2.5, 19.0))

clear_patch = soft(
    add(pocket, mul(sub(cloud, 0.5), 0.23)),
    0.553, 0.755,
)

clarity = add(0.137, mul(thin_edge, 0.443))
clarity = add(clarity, mul(tail, 0.410))
clarity = add(clarity, mul(shoulder_side, 0.089))
clarity = add(clarity, mul(low_flesh, 0.082))
clarity = add(clarity, mul(tag, 0.145))

clarity = add(clarity, mul(sub(0.5, cloud), 0.65))
clarity = add(clarity, mul(sub(0.5, milk), 0.38))
clarity = add(clarity, mul(clear_patch, 0.242))
clarity = add(clarity, mul(sub(fine_cloud, 0.5), 0.105))

# --------------------------------------------------------------------
# Broken translucent flake boundaries
# --------------------------------------------------------------------

seam_wander = field(
    P, (13.8, 21.0, 14.7),
    (6.80, 2.14, 19.81),
    1.6, 0.45, 0.23,
    "Soft membrane curvature",
)

seam_detail = field(
    P, (5.3, 9.2, 6.0),
    (11.7, 15.9, 3.43),
    1.0, 0.42, 0.12,
    "Irregular membrane edges",
)

seam_visibility = field(
    P, (18.0, 26.5, 16.0),
    (3.46, 20.17, 5.84),
    1.60, 0.46, 0.23,
    "Fading membrane sections",
)

seam_strength = field(
    P, (32.0, 23.0, 25.0),
    (27.3, 4.71, 11.52),
    1.25, 0.45, 0.14,
    "Individual flake opacity",
)

warp = add(
    mul(sub(seam_wander, 0.5), 0.108),
    mul(sub(seam_detail, 0.5), 0.027),
)

warp = mul(
    warp,
    inverse(soft(opening, 0.0, 0.47)),
)

phase = add(layer, warp)

signed_layer = sub(
    math_node("FRACT", add(phase, 0.5)),
    0.5,
)

layer_distance = absolute(signed_layer)
distance_mm = mul(layer_distance, interval)

seam_active = mul(
    soft(layer, 0.43, 0.78),
    inverse(soft(layer, 13.25, 13.62)),
)

seam_active = mul(seam_active, outer)

local_visibility = soft(
    add(seam_visibility, mul(sub(seam_strength, 0.5), 0.27)),
    0.355, 0.622,
    0.015, 1.0,
)

local_visibility = mul(local_visibility, membrane_weight)

local_visibility = mul(
    local_visibility,
    sub(1.0, mul(thin_edge, 0.34)),
)

visibility = mul(local_visibility, 0.62)

line_width = mad(seam_detail, 0.71, 0.54)

line = inverse(
    soft(distance_mm, 0.06, line_width)
)

line = mul(line, seam_active)
line_alpha = mul(line, visibility)

membrane_halo = inverse(
    soft(
        distance_mm,
        mul(line_width, 0.54),
        add(1.31, mul(seam_wander, 1.03)),
    )
)

membrane_halo = mul(
    mul(membrane_halo, visibility),
    mul(seam_active, 0.25),
)

# The colour change across a flake fades together with the membrane.
# No repeating step is introduced into the mesh or normal map.

side = sub(
    soft(signed_layer, -0.055, 0.053),
    0.5,
)

side_falloff = inverse(
    soft(layer_distance, 0.042, 0.304)
)

side_falloff = mul(side_falloff, seam_active)

side_bias = mul(
    mul(side, side_falloff),
    add(0.102, mul(seam_strength, 0.125)),
)

side_bias = mul(
    side_bias,
    add(0.075, mul(local_visibility, 0.925)),
)

clarity = sub(clarity, side_bias)

# --------------------------------------------------------------------
# Soft muscle fibres with locally changing direction
# --------------------------------------------------------------------

fibre_bend = field(
    P, (13.7, 36.0, 18.0),
    (23.40, 3.76, 8.39),
    1.35, 0.43, 0.18,
    "Muscle flow",
)

fibre_drift = field(
    P, (27.0, 78.0, 23.0),
    (4.22, 7.91, 29.1),
    1.10, 0.44, 0.10,
    "Longitudinal drift",
)

fibre_splay = field(
    P, (9.3, 26.0, 10.0),
    (11.24, 26.76, 8.59),
    1.10, 0.43, 0.13,
    "Local divergence of fibres",
)

fold_bend = sub(
    math_node(
        "SQRT",
        add(mul(signed_layer, signed_layer), 0.0032),
    ),
    0.24,
)

flow_x = add(
    mul(strand, 0.43),
    mul(core_x, 0.57),
)

flow_x = add(flow_x, mul(sub(fibre_bend, 0.5), 3.95))
flow_x = add(flow_x, mul(sub(fibre_drift, 0.5), 4.8))
flow_x = add(flow_x, mul(sub(fibre_splay, 0.5), 1.04))

flow_x = add(
    flow_x,
    mul(
        fold_bend,
        add(0.88, mul(sub(fibre_drift, 0.5), 1.37)),
    ),
)

flow_z = add(
    mul(Z, 0.175),
    mul(sub(fibre_drift, 0.5), 1.92),
)

fibre_coordinates = combine(flow_x, Y, flow_z)

bundle = field(
    fibre_coordinates,
    (4.7, 44.0, 8.3),
    (14.33, 8.17, 21.86),
    0.56, 0.39, 0.078,
    "Subtle groups of muscle fibres",
)

fibre_a = field(
    fibre_coordinates,
    (2.30, 32.5, 5.8),
    (5.91, 17.45, 2.2),
    0.42, 0.39, 0.080,
    "Soft longitudinal strands",
)

flow_x_b = add(
    flow_x,
    mul(sub(seam_wander, 0.5), 1.22),
)

flow_x_b = add(
    flow_x_b,
    mul(sub(fibre_splay, 0.5), 1.10),
)

secondary_coordinates = combine(
    flow_x_b,
    add(Y, mul(sub(fibre_drift, 0.5), 8.4)),
    add(flow_z, mul(sub(fibre_bend, 0.5), 1.42)),
)

fibre_b = field(
    secondary_coordinates,
    (1.65, 22.5, 4.5),
    (18.23, 2.81, 14.7),
    0.12, 0.38, 0.050,
    "Fine softly bending fibres",
)

fibre_field = add(
    mul(sub(fibre_a, 0.5), 0.49),
    mul(sub(fibre_b, 0.5), 0.51),
)

bundle_field = sub(bundle, 0.5)

gap_mask = soft(
    opening, 0.02, 0.91,
    label="Three wet openings",
)

fibre_mask = mul(
    outer,
    sub(1.0, mul(gap_mask, 0.79)),
)

fibre_mask = mul(
    fibre_mask,
    add(0.46, mul(milk, 0.83)),
)

fibre_mask = mul(
    fibre_mask,
    sub(1.0, mul(thin_edge, 0.25)),
)

fibre_mask = mul(
    fibre_mask,
    sub(1.0, mul(tail, 0.15)),
)

fibre_mask = mul(
    fibre_mask,
    sub(1.0, mul(shoulder_side, 0.20)),
)

fibre_color_variation = add(
    mul(fibre_field, 0.355),
    mul(bundle_field, 0.085),
)

clarity = sub(
    clarity,
    mul(fibre_color_variation, fibre_mask),
)

clarity = saturate(clarity)

# --------------------------------------------------------------------
# Warm pearl, translucent mineral grey and uneven pink
# --------------------------------------------------------------------

pearl = mix_color(
    rgb(0.752, 0.704, 0.608),    # by hand: a little warmer
    rgb(0.880, 0.842, 0.752),
    cloud,
    "Dense warm pearly white",
)

pearl = mix_color(
    pearl,
    rgb(0.863, 0.758, 0.648),
    mul(soft(warm_cloud, 0.385, 0.687), 0.201),
    "Warm ivory variations",
)

glass = mix_color(
    rgb(0.262, 0.272, 0.258),    # by hand: lighter and less blue, it looked bruised
    rgb(0.430, 0.432, 0.392),
    milk,
    "Cool clear flesh over a dark surface",
)

body_color = mix_color(
    pearl,
    glass,
    clarity,
    "Optical density of fresh cod",
)

pink_regions = soft(
    add(blush_cloud, mul(sub(warm_cloud, 0.5), 0.25)),
    0.413, 0.691,
)

pink_regions = mul(
    pink_regions,
    add(0.156, mul(inverse(tail), 0.145)),
)

pink_regions = mul(
    pink_regions,
    sub(1.0, mul(thin_edge, 0.55)),
)

pink_color = mix_color(
    rgb(0.715, 0.382, 0.348),
    rgb(0.846, 0.569, 0.501),
    warm_cloud,
)

body_color = mix_color(
    body_color,
    pink_color,
    pink_regions,
    "Uneven faint pink casts",
)

pink_ribbon_x = add(
    core_x,
    mul(sub(fibre_drift, 0.5), 12.0),
)

ribbon = inverse(
    soft(
        absolute(sub(pink_ribbon_x, 5.8)),
        1.7, 15.6,
    )
)

ribbon = mul(
    ribbon,
    soft(warm_cloud, 0.40, 0.645),
)

ribbon = mul(ribbon, outer)
ribbon = mul(ribbon, inverse(soft(Y, 228.0, 349.0)))

body_color = mix_color(
    body_color,
    rgb(0.746, 0.410, 0.360),
    mul(ribbon, 0.126),
    "Soft underlying pink tissue",
)

fibre_highlight = mul(
    maximum(0.0, fibre_field),
    mul(fibre_mask, 0.28),
)

body_color = mix_color(
    body_color,
    rgb(0.947, 0.922, 0.855),
    fibre_highlight,
    "Fine pearly fibres",
)

membrane_color = mix_color(
    rgb(0.228, 0.282, 0.282),
    rgb(0.462, 0.499, 0.473),
    milk,
    "Translucent connective membrane",
)

body_color = mix_color(
    body_color,
    membrane_color,
    membrane_halo,
    "Soft transition around membranes",
)

body_color = mix_color(
    body_color,
    membrane_color,
    saturate(mul(line_alpha, 1.45)),    # by hand: flake lines readable from 1 m
    "Thin incomplete flake boundaries",
)

gap_color = mix_color(
    rgb(0.182, 0.237, 0.241),
    rgb(0.376, 0.421, 0.404),
    cloud,
    "Wet grey interior tissue",
)

body_color = mix_color(
    body_color,
    gap_color,
    mul(gap_mask, 0.85),
    "Three naturally parted areas",
)

# --------------------------------------------------------------------
# Sparse broken pale pink vein traces
# --------------------------------------------------------------------

vein_warp = field(
    P, (11.0, 24.0, 12.0),
    (5.18, 31.08, 9.43),
    1.2, 0.45, 0.13,
    "Fine capillary curvature",
)

vein_breaks = field(
    P, (6.8, 9.7, 7.4),
    (15.7, 8.44, 24.17),
    1.0, 0.42, 0.08,
    "Fading capillary traces",
)


def vein_trace(start_x, centre_y, slope, half_length, width, bend):
    dy = sub(Y, centre_y)

    centreline = add(start_x, mul(dy, slope))
    centreline = add(centreline, mul(sub(vein_warp, 0.5), bend))
    centreline = add(centreline, mul(sub(seam_detail, 0.5), 0.54))

    distance = absolute(sub(core_x, centreline))

    stroke = inverse(
        soft(distance, width * 0.12, width)
    )

    ends = inverse(
        soft(absolute(dy), half_length * 0.50, half_length)
    )

    broken = soft(vein_breaks, 0.365, 0.581)

    return mul(mul(stroke, ends), broken)


vein1 = vein_trace(-8.4, 44.0, 0.146, 25.0, 0.77, 4.0)
vein2 = vein_trace(11.8, 130.0, -0.182, 21.0, 0.66, 3.4)
vein3 = vein_trace(-16.4, 216.0, 0.092, 27.0, 0.72, 4.8)
vein4 = vein_trace(7.1, 274.0, -0.121, 15.5, 0.59, 2.9)

veins = maximum(
    maximum(vein1, vein2),
    maximum(vein3, vein4),
)

veins = mul(veins, outer)
veins = mul(veins, soft(Z, 3.0, 11.0))

body_color = mix_color(
    body_color,
    rgb(0.739, 0.345, 0.320),
    mul(veins, 0.32),
    "Sparse broken pink traces",
)

# --------------------------------------------------------------------
# Underside centre strip and faint colour through the front flesh
# --------------------------------------------------------------------

strip_drift = field(
    P, (21.0, 46.0, 14.0),
    (7.82, 13.22, 27.1),
    1.55, 0.45, 0.14,
    "Centre tissue drift",
)

strip_irregularity = field(
    P, (6.4, 12.5, 6.2),
    (17.3, 6.94, 4.6),
    1.35, 0.48, 0.15,
    "Uneven centre tissue edges",
)

strip_centre = add(
    mul(sub(strip_drift, 0.5), 5.5),
    mul(sub(strip_irregularity, 0.5), 1.45),
)

strip_distance = absolute(sub(core_x, strip_centre))

half_strip = add(
    3.04,
    mul(strip_irregularity, 1.96),
)

strip_mask = inverse(
    soft(
        strip_distance,
        sub(half_strip, 1.02),
        add(half_strip, 1.02),
    )
)

strip_color = mix_color(
    rgb(0.286, 0.141, 0.120),
    rgb(0.581, 0.328, 0.273),
    milk,
    "Muted pink-brown centre tissue",
)

underside_color = mix_color(
    rgb(0.327, 0.365, 0.353),
    rgb(0.695, 0.655, 0.584),
    add(0.15, mul(cloud, 0.75)),
    "Moist table-contact flesh",
)

underside_halo = inverse(
    soft(strip_distance, 2.9, 10.4)
)

underside_color = mix_color(
    underside_color,
    rgb(0.620, 0.371, 0.323),
    mul(underside_halo, 0.32),
    "Soft underside tissue transition",
)

underside_color = mix_color(
    underside_color,
    strip_color,
    mul(strip_mask, 0.85),
    "Uneven underside centre strip",
)

body_color = mix_color(
    body_color,
    underside_color,
    sole,
)

through_flesh = inverse(
    soft(
        absolute(sub(core_x, mul(strip_centre, 0.72))),
        1.7, 21.5,
    )
)

through_flesh = mul(
    through_flesh,
    inverse(soft(Y, 6.0, 65.0)),
)

through_flesh = mul(
    through_flesh,
    soft(Z, 4.8, 23.0),
)

through_flesh = mul(through_flesh, outer)

through_flesh = mul(
    through_flesh,
    add(0.148, mul(blush_cloud, 0.135)),
)

body_color = mix_color(
    body_color,
    rgb(0.734, 0.380, 0.322),
    through_flesh,
    "Centre tissue visible through the front flesh",
)

# --------------------------------------------------------------------
# Clean planar knife cut with softly nested muscle bands
# --------------------------------------------------------------------

cut_cloud = field(
    P, (14.8, 18.0, 10.7),
    (8.32, 24.18, 7.13),
    1.25, 0.44, 0.16,
    "Soft variation across the cut",
)

cut_soft = field(
    P, (30.5, 25.0, 19.2),
    (31.12, 9.71, 3.74),
    1.25, 0.46, 0.10,
    "Uneven cut-face opacity",
)

cut_warm = field(
    P, (21.0, 28.0, 14.7),
    (18.6, 3.9, 27.4),
    1.35, 0.44, 0.18,
    "Warm patches on the knife face",
)

cut_base = mix_color(
    rgb(0.399, 0.434, 0.418),
    rgb(0.813, 0.782, 0.707),
    soft(
        add(cut_soft, mul(sub(cut_cloud, 0.5), 0.35)),
        0.215, 0.753,
    ),
    "Moist cross-section",
)

cut_base = mix_color(
    cut_base,
    rgb(0.805, 0.529, 0.452),
    mul(soft(cut_warm, 0.41, 0.71), 0.31),
    "Pink and ivory cut tissue",
)


def cut_arc(centre, peak, curvature, skew, width, warp, modulation):
    local_x = add(X, centre)

    local_x = add(
        local_x,
        mul(sub(cut_soft, 0.5), warp),
    )

    arch = sub(
        peak,
        mul(mul(local_x, local_x), curvature),
    )

    arch = add(arch, mul(local_x, skew))
    arch = add(arch, mul(sub(cut_cloud, 0.5), warp * 0.72))

    distance = absolute(sub(Z, arch))

    envelope = inverse(
        soft(distance, width * 0.08, width)
    )

    return mul(envelope, modulation)


arc1 = cut_arc(
    3.7, 8.4, 0.0037, -0.018, 4.0, 3.1,
    add(0.19, mul(cut_cloud, 0.50)),
)

arc2 = cut_arc(
    9.1, 16.5, 0.0049, -0.015, 4.9, 4.0,
    add(0.13, mul(inverse(cut_soft), 0.57)),
)

arc3 = cut_arc(
    15.8, 25.4, 0.0060, 0.014, 4.35, 4.8,
    add(0.17, mul(cut_warm, 0.54)),
)

arc4 = cut_arc(
    22.2, 34.6, 0.0067, 0.037, 5.0, 5.0,
    add(0.11, mul(inverse(cut_cloud), 0.52)),
)

cut_arcs = maximum(
    maximum(arc1, arc2),
    maximum(arc3, arc4),
)

cut_arcs = mul(
    cut_arcs,
    inverse(soft(X, 24.0, 56.0)),
)

cut_color = mix_color(
    cut_base,
    rgb(0.334, 0.382, 0.371),
    mul(cut_arcs, 0.66),
    "Blurred open muscle arcs",
)

cut_light = mul(
    inverse(cut_arcs),
    soft(cut_soft, 0.245, 0.689),
)

cut_color = mix_color(
    cut_color,
    rgb(0.880, 0.857, 0.790),
    mul(cut_light, 0.31),
    "Pearly cross-cut muscle",
)

cut_color = mix_color(
    cut_color,
    rgb(0.261, 0.309, 0.305),
    mul(soft(across, 0.565, 0.99), 0.63),
    "Clear thin cut margin",
)

cut_strip_height = add(
    5.5,
    mul(strip_irregularity, 2.9),
)

cut_strip_width = sub(
    half_strip,
    mul(soft(Z, 0.9, 7.4), 1.15),
)

cut_strip = inverse(
    soft(
        strip_distance,
        sub(cut_strip_width, 2.4),    # by hand: soft edges, it was a square patch
        add(cut_strip_width, 4.2),
    )
)

cut_strip = mul(
    cut_strip,
    inverse(soft(Z, -1.5, add(cut_strip_height, 3.0))),
)

cut_halo = mul(
    inverse(soft(strip_distance, 2.0, 16.0)),
    inverse(soft(Z, 1.7, 18.2)),
)

cut_color = mix_color(
    cut_color,
    rgb(0.732, 0.394, 0.336),
    mul(cut_halo, 0.47),
    "Soft pink tissue above the strip",
)

cut_color = mix_color(
    cut_color,
    strip_color,
    mul(cut_strip, 0.80),
    "Centre strip visible at the knife cut",
)

body_color = mix_color(
    body_color,
    cut_color,
    knife,
    "Flat front knife cut",
)

tail_color = mix_color(
    rgb(0.190, 0.238, 0.240),
    rgb(0.471, 0.495, 0.465),
    cut_cloud,
)

tail_color = mix_color(
    tail_color,
    strip_color,
    mul(cut_strip, 0.42),
)

body_color = mix_color(
    body_color,
    tail_color,
    tail_cut,
    "Thin moist tail end",
)

# --------------------------------------------------------------------
# Wet surface with irregular smooth pooled patches
# --------------------------------------------------------------------

wet_large = field(
    P, (22.0, 35.0, 17.0),
    (2.11, 29.34, 17.8),
    1.75, 0.48, 0.31,
    "Broad water-film distribution",
)

wet_small = field(
    P, (7.8, 12.0, 8.7),
    (12.35, 18.3, 23.2),
    1.65, 0.45, 0.37,
    "Small irregular moisture pools",
)

wet_medium = field(
    P, (13.4, 20.6, 12.6),
    (24.87, 1.36, 16.82),
    1.45, 0.46, 0.24,
    "Patchy wet sheen",
)

pool_field = add(
    mul(wet_large, 0.44),
    mul(wet_small, 0.56),
)

pools = soft(
    pool_field,
    0.519, 0.659,
    label="Smooth pooled moisture",
)

roughness = add(
    0.155,
    mul(
        soft(wet_medium, 0.230, 0.758),
        0.117,
    ),
)

roughness = add(
    roughness,
    mul(sub(wet_small, 0.5), 0.047),
)

roughness = add(
    roughness,
    mul(sub(milk, 0.5), 0.037),
)

roughness = sub(roughness, mul(thin_edge, 0.023))
roughness = sub(roughness, mul(tail, 0.013))

roughness = mix_value(
    roughness,
    0.120,
    mul(pools, 0.985),
)

roughness = mix_value(
    roughness,
    0.128,
    mul(gap_mask, 0.96),
)

roughness = mix_value(
    roughness,
    0.143,
    mul(line_alpha, 0.67),
)

cut_roughness = add(
    0.146,
    mul(wet_medium, 0.096),
)

cut_roughness = mix_value(
    cut_roughness,
    0.121,
    mul(pools, 0.94),
)

roughness = mix_value(
    roughness,
    cut_roughness,
    end_faces,
)

roughness = mix_value(
    roughness,
    0.143,
    mul(sole, 0.73),
)

roughness = maximum(
    0.12,
    minimum(0.28, roughness),
)

# --------------------------------------------------------------------
# Microscopic longitudinal relief
# --------------------------------------------------------------------

normal_mask = mul(
    fibre_mask,
    sub(1.0, mul(pools, 0.53)),
)

fibre_height = add(
    mul(fibre_field, 1.08),
    mul(bundle_field, 0.115),
)

fibre_height = add(
    fibre_height,
    mul(sub(fine_cloud, 0.5), 0.082),
)

fibre_height = mul(
    fibre_height,
    normal_mask,
)

bump = make_node(
    "ShaderNodeBump",
    "Soft microscopic muscle fibres",
)

bump.invert = False

connect(bump.inputs["Strength"], 0.72)
connect(bump.inputs["Distance"], 0.000185)
connect(bump.inputs["Height"], fibre_height)

arrange(bump, (fibre_height,))

geometry = make_node(
    "ShaderNodeNewGeometry",
    "Unperturbed surface normal",
)

arrange(geometry)

normal_mix = make_node(
    "ShaderNodeMix",
    "Preserve flat knife cut and underside",
)

normal_mix.data_type = "VECTOR"
normal_mix.factor_mode = "UNIFORM"
normal_mix.clamp_factor = True

connect(normal_mix.inputs[0], outer)
connect(normal_mix.inputs[4], geometry.outputs["Normal"])
connect(normal_mix.inputs[5], bump.outputs["Normal"])

arrange(
    normal_mix,
    (
        outer,
        geometry.outputs["Normal"],
        bump.outputs["Normal"],
    ),
)

normal_unit = make_node(
    "ShaderNodeVectorMath",
    "Normalized surface normal",
)

normal_unit.operation = "NORMALIZE"

connect(normal_unit.inputs[0], normal_mix.outputs[1])
arrange(normal_unit, (normal_mix.outputs[1],))

# --------------------------------------------------------------------
# One Principled BSDF using the four retained material channels
# --------------------------------------------------------------------

bsdf = make_node(
    "ShaderNodeBsdfPrincipled",
    "Fresh raw Atlantic cod",
)

connect(bsdf.inputs["Base Color"], body_color)
connect(bsdf.inputs["Metallic"], 0.0)
connect(bsdf.inputs["Roughness"], roughness)
connect(bsdf.inputs["Normal"], normal_unit.outputs["Vector"])

arrange(
    bsdf,
    (
        body_color,
        roughness,
        normal_unit.outputs["Vector"],
    ),
)

bsdf.width = 265.0

output = make_node(
    "ShaderNodeOutputMaterial",
    "CodLoin",
)

connect(output.inputs["Surface"], bsdf.outputs["BSDF"])

arrange(output, (bsdf.outputs["BSDF"],))

output.location.x = bsdf.location.x + 350.0
output.location.y = bsdf.location.y

mesh.update()
