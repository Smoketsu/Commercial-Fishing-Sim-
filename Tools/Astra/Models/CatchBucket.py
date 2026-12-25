import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731942)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
V = Vector

# All dimensions are in metres.
SIDES = 28
PIVOT = (0.0, 0.0, 0.300)
SEAM_ANGLE = -5.0 * TAU / SIDES

OUTSIDE = 0
INSIDE = 1
RIM = 2
SEAM = 3
EAR = 4
RIVET = 5
WIRE = 6
WOOD = 7

# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

class Geometry:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.normals = []
        self.regions = []
        self.details = []

    def vertex(self, p):
        self.vertices.append(tuple(p))
        return len(self.vertices) - 1

    def face(self, indices, region, detail, normals=None, reverse=False):
        indices = list(indices)

        if normals is None:
            normals = [(0.0, 0.0, 0.0)] * len(indices)
        else:
            normals = [
                tuple(V(n).normalized()) if V(n).length_squared > 1.0e-18
                else (0.0, 0.0, 0.0)
                for n in normals
            ]

        if reverse:
            indices.reverse()
            normals.reverse()

        self.faces.append(indices)
        self.normals.append(normals)
        self.regions.append(float(region))
        self.details.append(float(detail))

    def bridge(self, a, b, region, detail, na=None, nb=None, reverse=False):
        assert len(a) == len(b)

        for i in range(len(a)):
            j = (i + 1) % len(a)
            ns = None
            if na is not None and nb is not None:
                ns = [na[i], na[j], nb[j], nb[i]]

            self.face(
                [a[i], a[j], b[j], b[i]],
                region, detail, ns, reverse
            )

    def build(self, name, material):
        mesh = bpy.data.meshes.new(name + "_Geometry")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update(calc_edges=True)

        # All component shells must be closed and consistently wound.
        edge_use = {}
        for face in self.faces:
            for i, a in enumerate(face):
                b = face[(i + 1) % len(face)]
                edge = (min(a, b), max(a, b))
                edge_use.setdefault(edge, []).append(1 if a < b else -1)

        assert all(
            len(s) == 2 and sum(s) == 0 for s in edge_use.values()
        ), "Open or inconsistently wound shell in " + name

        for polygon in mesh.polygons:
            polygon.use_smooth = True

        region_attr = mesh.attributes.new(
            name="surface_region", type='FLOAT', domain='FACE'
        )
        detail_attr = mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE'
        )

        region_attr.data.foreach_set("value", self.regions)
        detail_attr.data.foreach_set("value", self.details)

        loop_normals = [
            n for face_normals in self.normals for n in face_normals
        ]
        mesh.normals_split_custom_set(loop_normals)
        mesh.materials.append(material)
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


body = Geometry()
handle = Geometry()


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def angular_distance(a, b):
    return math.atan2(sin(a - b), cos(a - b))


def wall_radius(z):
    return 0.108 + (z - 0.011) * (0.1528 - 0.108) / 0.2985


def deformation(a, z):
    # Broad, shallow, asymmetric compression of the sheet.
    # The wire rim and the rolled foot retain their manufactured dimensions.
    envelope = smoothstep(0.005, 0.095, z)
    envelope *= 1.0 - smoothstep(0.220, 0.3095, z)

    d1 = angular_distance(a, -1.965)
    d2 = angular_distance(a, 0.545)
    d3 = angular_distance(a, 2.740)

    dent = (
        -0.00225 * math.exp(
            -0.5 * (d1 / 0.245) ** 2
            -0.5 * ((z - 0.125) / 0.080) ** 2
        )
        -0.00155 * math.exp(
            -0.5 * (d2 / 0.290) ** 2
            -0.5 * ((z - 0.205) / 0.065) ** 2
        )
        -0.00105 * math.exp(
            -0.5 * (d3 / 0.180) ** 2
            -0.5 * ((z - 0.086) / 0.046) ** 2
        )
        +0.00034 * sin(3.0 * a + 0.5)
        +0.00021 * sin(5.0 * a - 1.3 + 4.0 * z)
    )
    return dent * envelope


def hoop_wander(a, upper):
    if upper:
        return (
            0.00042 * sin(2.0 * a + 1.05)
            + 0.00023 * sin(5.0 * a - 0.45)
            + 0.00012 * sin(9.0 * a + 0.35)
        )
    return (
        0.00036 * sin(3.0 * a - 0.7)
        + 0.00019 * sin(5.0 * a + 2.1)
        + 0.00013 * sin(8.0 * a)
    )


# ---------------------------------------------------------------------------
# Galvanised shell
#
# A continuous revolved cross section runs from the underside, around the
# foot, over both pressed beads, around the rolled lip and down to the floor.
# The floor closes the internal cavity without a second overlapping shell.
# ---------------------------------------------------------------------------

profile = [
    # radius, height, radial bead offset, wandering hoop
    (0.1028, 0.0065, 0.0,      None),
    (0.1047, 0.0000, 0.0,      None),
    (0.1100, 0.0000, 0.0,      None),
    (0.1080, 0.0110, 0.0,      None),

    (None,   0.0800, 0.0,      False),
    (None,   0.0855, 0.00335,  False),
    (None,   0.0910, 0.0,      False),

    (None,   0.2180, 0.0,      True),
    (None,   0.2235, 0.00320,  True),
    (None,   0.2290, 0.0,      True),

    (0.1528, 0.3095, 0.0,      None),
    (0.1600, 0.3136, 0.0,      None),
    (0.1571, 0.3200, 0.0,      None),
    (0.1509, 0.3170, 0.0,      None),
    (0.10485,0.0100, 0.0,      None),
]

shell_rings = []
shell_angles = []

for k, (fixed_r, base_z, bead, hoop) in enumerate(profile):
    ring = []
    angles = []

    for i in range(SIDES):
        a = TAU * i / SIDES
        z = base_z

        if hoop is not None:
            z += hoop_wander(a, hoop)

        r = fixed_r if fixed_r is not None else wall_radius(z)
        r += bead

        if 3 <= k <= 10:
            r += deformation(a, z)

        ring.append(body.vertex((r * cos(a), r * sin(a), z)))
        angles.append(a)

    shell_rings.append(ring)
    shell_angles.append(angles)


def shell_normals(k, radial, vertical):
    result = []
    ring = shell_rings[k]

    for i, a in enumerate(shell_angles[k]):
        prev_p = V(body.vertices[ring[(i - 1) % SIDES]])
        next_p = V(body.vertices[ring[(i + 1) % SIDES]])
        tangent = next_p - prev_p
        n = V((tangent.y, -tangent.x, 0.0)).normalized()
        result.append((n.x * radial, n.y * radial, vertical))

    return result


# Split normals retain the folds at the bead shoulders and smooth the
# outward-facing crests and lip with no subdivision modifier.
shell_segments = [
    # start normal, end normal, region, detail
    ((-0.95, -0.30), (-0.88, -0.47), OUTSIDE, 0.40),
    ((-0.12, -1.00), ( 0.16, -1.00), OUTSIDE, 0.30),
    (( 0.98, -0.20), ( 0.99,  0.19), OUTSIDE, 0.84),

    (( 1.00, -0.14), ( 1.00, -0.16), OUTSIDE, 0.84),
    (( 0.77, -0.74), ( 1.00, -0.12), OUTSIDE, 1.00),
    (( 1.00, -0.12), ( 0.85,  0.53), OUTSIDE, 1.00),

    (( 1.00, -0.15), ( 1.00, -0.15), OUTSIDE, 0.87),
    (( 0.78, -0.73), ( 1.00, -0.13), OUTSIDE, 1.00),
    (( 1.00, -0.13), ( 0.86,  0.52), OUTSIDE, 1.00),

    (( 1.00, -0.15), ( 1.00, -0.16), OUTSIDE, 0.90),
    (( 0.46, -0.89), ( 1.00, -0.12), RIM,     1.00),
    (( 1.00, -0.12), ( 0.29,  0.96), RIM,     1.00),
    (( 0.29,  0.96), (-0.95,  0.35), RIM,     1.00),
    ((-1.00,  0.15), (-1.00,  0.17), INSIDE,  1.00),
]

for k, (n0, n1, region, detail) in enumerate(shell_segments):
    body.bridge(
        shell_rings[k],
        shell_rings[k + 1],
        region,
        detail,
        shell_normals(k, *n0),
        shell_normals(k + 1, *n1)
    )

body.face(
    list(reversed(shell_rings[0])),
    OUTSIDE, 0.30,
    [(0.0, 0.0, -1.0)] * SIDES
)

body.face(
    shell_rings[-1],
    INSIDE, 1.00,
    [(0.0, 0.0, 1.0)] * SIDES
)


# ---------------------------------------------------------------------------
# Folded longitudinal seam
# ---------------------------------------------------------------------------

er = V((cos(SEAM_ANGLE), sin(SEAM_ANGLE), 0.0))
et = V((-sin(SEAM_ANGLE), cos(SEAM_ANGLE), 0.0))

# A narrow folded return with an asymmetric chamfer on the exposed edge.
seam_section = [
    (-0.00115, -0.00340),
    ( 0.00083, -0.00340),
    ( 0.00185, -0.00225),
    ( 0.00185,  0.00285),
    (-0.00115,  0.00335),
]

seam_rings = []
for z in (0.0092, 0.3110):
    ring = []
    r = wall_radius(z)

    for u, v in seam_section:
        p = er * (r + u) + et * v
        p.z = z
        ring.append(body.vertex(p))

    seam_rings.append(ring)

seam_side_normals = [
    (-0.12, -1.00),
    ( 0.55, -0.84),
    ( 0.96, -0.29),
    ( 0.99,  0.16),
    (-0.30,  0.95),
]

for i in range(5):
    j = (i + 1) % 5
    u0, v0 = seam_section[i]
    u1, v1 = seam_section[j]

    outward = er * (v1 - v0) - et * (u1 - u0)
    outward.z = -0.1501 * outward.dot(er)
    outward.normalize()

    def seam_normal(index):
        radial, tangent = seam_side_normals[index]
        n = er * radial + et * tangent
        n.z = -0.1501 * radial
        return (outward * 0.65 + n.normalized() * 0.35).normalized()

    ni = seam_normal(i)
    nj = seam_normal(j)

    body.face(
        [
            seam_rings[0][i], seam_rings[0][j],
            seam_rings[1][j], seam_rings[1][i]
        ],
        SEAM, 1.0,
        [ni, nj, nj, ni]
    )

body.face(
    list(reversed(seam_rings[0])),
    SEAM, 0.54,
    [(0.0, 0.0, -1.0)] * 5
)
body.face(
    seam_rings[1], SEAM, 0.72,
    [(0.0, 0.0, 1.0)] * 5
)


# ---------------------------------------------------------------------------
# Pressed steel ears with actual through-holes and headed rivets
# ---------------------------------------------------------------------------

def mirrored_normal(side, n):
    return (side * n[0], n[1], n[2])


def make_ear(side):
    reverse = side < 0

    # Coordinates in the outward X, Y, Z frame of the right-hand ear.
    contour = [
        (0.15935,  0.0115, 0.2990),
        (0.15920,  0.0062, 0.3077),
        (0.15920, -0.0062, 0.3077),
        (0.15935, -0.0115, 0.2990),
        (0.14905, -0.0095, 0.2760),
        (0.14905,  0.0095, 0.2760),
    ]

    thickness = 0.0027
    outer_front = []
    outer_back = []
    hole_front = []
    hole_back = []

    for x, y, z in contour:
        outer_front.append(body.vertex((side * x, y, z)))
        outer_back.append(body.vertex((side * (x - thickness), y, z)))

    for i in range(6):
        a = TAU * i / 6.0
        y = 0.00475 * cos(a)
        z = 0.300 + 0.00475 * sin(a)

        hole_front.append(body.vertex((side * 0.15935, y, z)))
        hole_back.append(body.vertex((side * 0.15665, y, z)))

    for i in range(6):
        j = (i + 1) % 6
        ai = TAU * i / 6.0
        aj = TAU * j / 6.0

        # Pressed plate face normals lean into the lower mounting flange.
        def plate_normal(index, front, hole=False):
            a = TAU * index / 6.0
            slope = 0.46 if index in (4, 5) else 0.07
            if hole:
                slope *= 0.43

            nx = 1.0 if front else -1.0
            edge_bias = -0.105 if hole else 0.105

            n = V((
                nx,
                edge_bias * cos(a),
                -nx * slope + edge_bias * sin(a)
            )).normalized()
            return mirrored_normal(side, n)

        front_ns = [
            plate_normal(i, True),
            plate_normal(j, True),
            plate_normal(j, True, True),
            plate_normal(i, True, True)
        ]

        body.face(
            [
                outer_front[i], outer_front[j],
                hole_front[j], hole_front[i]
            ],
            EAR, 1.0, front_ns, reverse
        )

        back_ns = [
            plate_normal(i, False),
            plate_normal(i, False, True),
            plate_normal(j, False, True),
            plate_normal(j, False)
        ]

        body.face(
            [
                outer_back[i], hole_back[i],
                hole_back[j], outer_back[j]
            ],
            EAR, 0.78, back_ns, reverse
        )

        p0 = V(contour[i])
        p1 = V(contour[j])
        d = p1 - p0
        edge_n = V((0.0, d.z, -d.y)).normalized()

        back_n = mirrored_normal(
            side, (edge_n - V((0.19, 0.0, 0.0))).normalized()
        )
        front_n = mirrored_normal(
            side, (edge_n + V((0.19, 0.0, 0.0))).normalized()
        )

        body.face(
            [
                outer_back[i], outer_back[j],
                outer_front[j], outer_front[i]
            ],
            EAR, 0.93,
            [back_n, back_n, front_n, front_n],
            reverse
        )

        hn0 = mirrored_normal(side, (0.0, -cos(ai), -sin(ai)))
        hn1 = mirrored_normal(side, (0.0, -cos(aj), -sin(aj)))

        body.face(
            [
                hole_front[i], hole_front[j],
                hole_back[j], hole_back[i]
            ],
            EAR, 1.0,
            [hn0, hn1, hn1, hn0],
            reverse
        )

    # A solid rivet spans both the mounting flange and the bucket wall.
    # The exposed head has a shallow peened crown.
    inner = []
    outer = []
    inner_normals = []
    outer_normals = []
    head_normals = []

    zc = 0.2822
    yc = -0.00018 if side > 0 else 0.00027

    for i in range(5):
        a = TAU * i / 5.0 + 0.35
        ca = cos(a)
        sa = sin(a)

        inner_r = 0.00365
        outer_r = 0.00465

        inner.append(body.vertex((
            side * (0.14455 + 0.15 * inner_r * sa),
            yc + inner_r * ca,
            zc + inner_r * sa
        )))

        outer.append(body.vertex((
            side * (0.15263 + 0.452 * outer_r * sa),
            yc + outer_r * ca,
            zc + outer_r * sa
        )))

        inner_normals.append(
            mirrored_normal(side, (-0.15, ca, sa))
        )
        outer_normals.append(
            mirrored_normal(side, (0.28, ca, sa - 0.12))
        )
        head_normals.append(
            mirrored_normal(side, (0.82, 0.78 * ca, 0.78 * sa - 0.36))
        )

    crown = body.vertex((side * 0.15465, yc, zc - 0.00055))
    crown_n = mirrored_normal(side, (1.0, 0.0, -0.36))

    body.bridge(
        inner, outer, RIVET, 1.0,
        inner_normals, outer_normals, reverse
    )

    body.face(
        list(reversed(inner)), RIVET, 0.83,
        [mirrored_normal(side, (-1.0, 0.0, 0.15))] * 5,
        reverse
    )

    for i in range(5):
        j = (i + 1) % 5
        body.face(
            [outer[i], outer[j], crown],
            RIVET, 1.0,
            [head_normals[i], head_normals[j], crown_n],
            reverse
        )


make_ear(-1)
make_ear(1)


# ---------------------------------------------------------------------------
# Moving bail
#
# Coordinates below are local to the exact X-axis pivot. The flattened crown
# is high enough for the wooden grip to pass outside the rolled lip.
# ---------------------------------------------------------------------------

right_path = [
    (0.15345, 0.0, -0.00575),
    (0.15435, 0.0,  0.00000),
    (0.16850, 0.0,  0.00000),
    (0.16100, 0.0,  0.05500),
    (0.13700, 0.0,  0.10700),
    (0.09900, 0.0,  0.14800),
    (0.05600, 0.0,  0.17150),
    (0.04100, 0.0,  0.17300),
]

# The wire is bent in one smooth curve above the hooks.
curve = [V(p) for p in right_path[2:]]
smooth_path = [V(p) for p in right_path[:2]]
for k in range(len(curve) - 1):
    p0, p1, p2, p3 = (curve[max(0, min(len(curve) - 1, k + d))] for d in (-1, 0, 1, 2))
    smooth_path.append(p1)
    smooth_path.append((p1 + p2) * 0.5625 - (p0 + p3) * 0.0625)
right_path = [tuple(p) for p in smooth_path + curve[-1:]]

wire_path = [V(p) for p in right_path]
wire_path.extend(
    V((-x, y, z)) for x, y, z in reversed(right_path)
)

wire_radius = 0.0025
wire_sides = 5
wire_rings = []
wire_normals = []
wire_tangents = []

for k, p in enumerate(wire_path):
    if k == 0:
        incoming = (wire_path[1] - p).normalized()
        outgoing = incoming.copy()
    elif k == len(wire_path) - 1:
        incoming = (p - wire_path[k - 1]).normalized()
        outgoing = incoming.copy()
    else:
        incoming = (p - wire_path[k - 1]).normalized()
        outgoing = (wire_path[k + 1] - p).normalized()

    tangent = (incoming + outgoing).normalized()
    axis_y = V((0.0, 1.0, 0.0))
    cross_axis = tangent.cross(axis_y).normalized()

    # A mitered section retains the wire diameter through the hook bends.
    miter = 1.0 / max(0.62, tangent.dot(outgoing))

    ring = []
    normals = []

    for i in range(wire_sides):
        a = TAU * i / wire_sides
        ca = cos(a)
        sa = sin(a)

        offset = (
            axis_y * (wire_radius * ca)
            + cross_axis * (wire_radius * sa * miter)
        )

        ring.append(handle.vertex(p + offset))
        normals.append((axis_y * ca + cross_axis * sa).normalized())

    wire_rings.append(ring)
    wire_normals.append(normals)
    wire_tangents.append(tangent)

for k in range(len(wire_rings) - 1):
    handle.bridge(
        wire_rings[k], wire_rings[k + 1],
        WIRE, 0.92,
        wire_normals[k], wire_normals[k + 1]
    )

handle.face(
    list(reversed(wire_rings[0])),
    WIRE, 0.68,
    [-wire_tangents[0]] * wire_sides
)

handle.face(
    wire_rings[-1],
    WIRE, 0.68,
    [wire_tangents[-1]] * wire_sides
)


# ---------------------------------------------------------------------------
# Turned hardwood grip with rounded shoulders
# ---------------------------------------------------------------------------

grip_profile = [
    (-0.0520, 0.00665, -0.85, 0.53),
    (-0.0475, 0.00960, -0.12, 1.00),
    ( 0.0475, 0.00960,  0.12, 1.00),
    ( 0.0520, 0.00665,  0.85, 0.53),
]

grip_rings = []
grip_normals = []
grip_sides = 8

for x, radius, axial_n, radial_n in grip_profile:
    ring = []
    normals = []

    for i in range(grip_sides):
        a = TAU * i / grip_sides + PI / 8.0
        ca = cos(a)
        sa = sin(a)

        ring.append(handle.vertex((
            x,
            radius * ca,
            0.173 + radius * sa
        )))

        normals.append((axial_n, radial_n * ca, radial_n * sa))

    grip_rings.append(ring)
    grip_normals.append(normals)

for k in range(3):
    handle.bridge(
        grip_rings[k], grip_rings[k + 1],
        WOOD, 1.0,
        grip_normals[k], grip_normals[k + 1]
    )

handle.face(
    list(reversed(grip_rings[0])),
    WOOD, 0.90,
    [(-1.0, 0.0, 0.0)] * grip_sides
)

handle.face(
    grip_rings[-1],
    WOOD, 0.90,
    [(1.0, 0.0, 0.0)] * grip_sides
)


# ---------------------------------------------------------------------------
# Single bakeable Principled material
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("CatchBucket_WeatheredGalvanised")
material.use_nodes = True
material.diffuse_color = (0.255, 0.285, 0.282, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

column_counts = {}


def node(kind, label="", column=0):
    n = nodes.new(kind)

    if label:
        n.label = label

    row = column_counts.get(column, 0)
    column_counts[column] = row + 1
    n.location = (column * 245.0, -row * 185.0)
    n.width = 185.0

    return n


def put(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def math_node(operation, a, b=None, c=None, label="", column=5):
    n = node("ShaderNodeMath", label, column)
    n.operation = operation
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    if c is not None:
        put(n.inputs[2], c)
    return n.outputs[0]


def add(a, b):
    return math_node('ADD', a, b)


def sub(a, b):
    return math_node('SUBTRACT', a, b)


def mul(a, b):
    return math_node('MULTIPLY', a, b)


def maximum(a, b):
    return math_node('MAXIMUM', a, b)


def minimum(a, b):
    return math_node('MINIMUM', a, b)


def absolute(a):
    return math_node('ABSOLUTE', a)


def invert(a):
    return sub(1.0, a)


def clamp01(a):
    return minimum(maximum(a, 0.0), 1.0)


def lerp(a, b, t):
    return add(a, mul(sub(b, a), t))


def smooth(a, b, value, label=""):
    n = node("ShaderNodeMapRange", label, 6)
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    put(n.inputs["Value"], value)
    put(n.inputs["From Min"], a)
    put(n.inputs["From Max"], b)
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0
    return n.outputs["Result"]


def band(value, center, inner, outer):
    return invert(smooth(inner, outer, absolute(sub(value, center))))


def vector_math(operation, a, b=None, label="", column=2):
    n = node("ShaderNodeVectorMath", label, column)
    n.operation = operation
    put(n.inputs[0], a)
    if b is not None:
        if operation == 'SCALE':
            put(n.inputs["Scale"], b)
        else:
            put(n.inputs[1], b)
    return n.outputs["Vector"]


def vscale(a, amount):
    return vector_math('SCALE', a, amount)


def vadd(a, b):
    return vector_math('ADD', a, b)


def vmul(a, b):
    return vector_math('MULTIPLY', a, b)


def vsub(a, b):
    return vector_math('SUBTRACT', a, b)


def dot(a, b):
    n = node("ShaderNodeVectorMath", "Directional projection", 3)
    n.operation = 'DOT_PRODUCT'
    put(n.inputs[0], a)
    put(n.inputs[1], b)
    return n.outputs["Value"]


def length(a):
    n = node("ShaderNodeVectorMath", "", 3)
    n.operation = 'LENGTH'
    put(n.inputs[0], a)
    return n.outputs["Value"]


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ", "", 2)
    put(n.inputs[0], x)
    put(n.inputs[1], y)
    put(n.inputs[2], z)
    return n.outputs[0]


def separate(vec):
    n = node("ShaderNodeSeparateXYZ", "", 2)
    put(n.inputs[0], vec)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def mix_color(a, b, fac, label="", column=9):
    n = node("ShaderNodeMixRGB", label, column)
    n.blend_type = 'MIX'
    n.use_clamp = False

    put(n.inputs[0], fac)

    if isinstance(a, tuple) and len(a) == 3:
        a = (*a, 1.0)
    if isinstance(b, tuple) and len(b) == 3:
        b = (*b, 1.0)

    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def noise(vec, scale, detail=3.0, roughness=0.65,
          distortion=0.0, label="Noise"):
    n = node("ShaderNodeTexNoise", label, 3)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], vec)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]


def noise_color(vec, scale, detail, label):
    n = node("ShaderNodeTexNoise", label, 3)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], vec)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = 0.7
    return n.outputs["Color"]


def voronoi(vec, scale, feature, label):
    n = node("ShaderNodeTexVoronoi", label, 4)
    n.voronoi_dimensions = '3D'
    n.feature = feature

    if feature != 'DISTANCE_TO_EDGE':
        n.distance = 'EUCLIDEAN'

    put(n.inputs["Vector"], vec)
    n.inputs["Scale"].default_value = scale
    n.inputs["Randomness"].default_value = 0.94
    return n


def region_mask(region):
    return math_node(
        'COMPARE', region_value, float(region), 0.1,
        "Surface selection", 1
    )


coords = node("ShaderNodeTexCoord", "Local metre coordinates", 0)
position = coords.outputs["Object"]
x, y, z = separate(position)
abs_x = absolute(x)
abs_y = absolute(y)

region_node = node("ShaderNodeAttribute", "Manufactured component", 0)
region_node.attribute_name = "surface_region"
region_value = region_node.outputs["Fac"]

outside_mask = region_mask(OUTSIDE)
inside_mask = region_mask(INSIDE)
rim_mask = region_mask(RIM)
seam_mask = region_mask(SEAM)
ear_mask = region_mask(EAR)
rivet_mask = region_mask(RIVET)
wire_mask = region_mask(WIRE)
wood_mask = region_mask(WOOD)

body_mask = invert(maximum(wire_mask, wood_mask))

# Mottling at several physically distinct scales.
broad = noise(
    vadd(position, (0.318, -0.556, 0.047)),
    11.5, 5.0, 0.72, 0.32, "Years of uneven exposure"
)

medium = noise(
    vadd(position, (-0.174, 0.081, 0.423)),
    57.0, 4.3, 0.72, 0.21, "Oxide islands"
)

fine = noise(
    position, 425.0, 3.5, 0.72, 0.08, "Fine galvanising grain"
)

micro = noise(
    vadd(position, (0.61, 0.28, -0.44)),
    1720.0, 2.0, 0.68, 0.0, "Microscopic abrasion"
)

streak_coords = vmul(
    vadd(position, (0.038, -0.121, 0.027)),
    (1.0, 1.0, 0.105)
)

runs = noise(
    streak_coords, 118.0, 4.0, 0.69, 0.27,
    "Saltwater runoff"
)

# Distorted crystalline zinc spangles.
warp_color = noise_color(
    position, 38.0, 3.5, "Irregular crystal boundaries"
)

warp = vscale(vsub(warp_color, (0.5, 0.5, 0.5)), 0.0035)
crystal_coords = vadd(position, warp)

crystals = voronoi(
    crystal_coords, 147.0, 'F1', "Galvanised zinc crystals"
)
crystal_edges = voronoi(
    crystal_coords, 147.0, 'DISTANCE_TO_EDGE',
    "Spangle boundaries"
)

cell_r, cell_g, cell_b = separate(crystals.outputs["Color"])

cell_direction = vsub(crystals.outputs["Color"], (0.5, 0.5, 0.5))
cell_offset = vsub(crystal_coords, crystals.outputs["Position"])
facet_gradient = dot(cell_offset, cell_direction)

spangle = clamp01(
    add(
        add(mul(cell_r, 0.46), mul(cell_g, 0.21)),
        add(mul(fine, 0.33), mul(facet_gradient, 29.0))
    )
)

crystal_line = invert(smooth(
    0.002, 0.035,
    crystal_edges.outputs["Distance"],
    "Fine crystal edge"
))

zinc = mix_color(
    (0.173, 0.195, 0.204),
    (0.365, 0.397, 0.403),
    spangle, "Dull zinc spangles"
)

zinc = mix_color(
    zinc,
    (0.135, 0.158, 0.166),
    mul(crystal_line, 0.16),
    "Darkened grain boundaries"
)

zinc = mix_color(
    zinc,
    (0.102, 0.125, 0.127),
    mul(smooth(0.40, 0.74, broad), 0.46),
    "Weathered blue-grey patina"
)

zinc = mix_color(
    zinc,
    (0.285, 0.293, 0.263),
    mul(smooth(0.48, 0.72, medium), 0.29),
    "Warm mineral deposits"
)

metallic = add(0.72, mul(spangle, 0.18))
roughness = add(
    0.335,
    add(mul(broad, 0.18), mul(fine, 0.115))
)

height = add(
    mul(fine, 0.105),
    add(mul(micro, 0.090), mul(spangle, 0.065))
)
height = sub(height, mul(crystal_line, 0.025))

# ---------------------------------------------------------------------------
# Contact wear, salt trapped in folds and iron corrosion
# ---------------------------------------------------------------------------

foot_zone = invert(smooth(0.008, 0.034, z, "Foot oxidation zone"))
foot_fold = band(z, 0.0105, 0.0006, 0.0040)

lower_bead = band(z, 0.0855, 0.0008, 0.0035)
upper_bead = band(z, 0.2235, 0.0008, 0.0035)

bead_shadows = maximum(
    maximum(
        band(z, 0.0800, 0.00035, 0.0021),
        band(z, 0.0910, 0.00035, 0.0020)
    ),
    maximum(
        band(z, 0.2180, 0.00035, 0.0020),
        band(z, 0.2290, 0.00035, 0.0020)
    )
)

lip_under = band(z, 0.3095, 0.0006, 0.0030)
rolled_top = smooth(0.3140, 0.3197, z, "Rubbed lip crown")

seam_cross = dot(position, tuple(et))
seam_along = dot(position, tuple(er))

seam_side = mul(
    invert(smooth(0.0032, 0.0100, absolute(seam_cross))),
    smooth(0.035, 0.090, seam_along)
)

seam_crevice = mul(
    band(absolute(seam_cross), 0.00335, 0.0003, 0.00175),
    smooth(0.035, 0.090, seam_along)
)

seam_side = maximum(seam_side, seam_mask)

rivet_distance = length(combine(
    sub(abs_x, 0.1510),
    y,
    sub(z, 0.2822)
))

rivet_zone = invert(smooth(
    0.0042, 0.0150, rivet_distance, "Rivet corrosion halo"
))

rivet_edge = band(rivet_distance, 0.0049, 0.0005, 0.0025)

ear_hole_distance = length(combine(
    0.0, y, sub(z, 0.300)
))

ear_contact = mul(
    ear_mask,
    band(ear_hole_distance, 0.0046, 0.00045, 0.0021)
)

wear_beads = mul(
    maximum(lower_bead, upper_bead), outside_mask
)

rubbed = maximum(
    mul(rolled_top, rim_mask),
    maximum(
        mul(wear_beads, 0.76),
        maximum(mul(ear_contact, 0.94), mul(rivet_mask, 0.42))
    )
)

rubbed = mul(
    rubbed,
    add(0.59, mul(smooth(0.29, 0.67, medium), 0.41))
)

zinc = mix_color(
    zinc,
    (0.415, 0.436, 0.425),
    mul(rubbed, 0.67),
    "Metal polished by use"
)

metallic = lerp(metallic, 0.94, rubbed)
roughness = lerp(roughness, 0.225, rubbed)

crevices = maximum(
    mul(outside_mask, maximum(bead_shadows, lip_under)),
    maximum(
        mul(outside_mask, foot_fold),
        maximum(seam_crevice, maximum(rivet_edge, ear_contact))
    )
)

crevices = mul(body_mask, crevices)

grit = mul(
    crevices,
    add(0.26, mul(0.52, smooth(0.31, 0.66, fine)))
)

zinc = mix_color(
    zinc, (0.042, 0.052, 0.045), grit,
    "Grime in folded steel"
)
metallic = lerp(metallic, 0.24, grit)
roughness = lerp(roughness, 0.68, grit)
height = sub(height, mul(crevices, 0.18))

salt_field = add(
    add(mul(broad, 0.24), mul(medium, 0.31)),
    add(mul(runs, 0.27), mul(fine, 0.18))
)

salt_field = add(
    salt_field,
    add(
        mul(crevices, 0.115),
        mul(foot_zone, 0.042)
    )
)

salt = smooth(0.566, 0.693, salt_field, "White zinc corrosion bloom")
salt = mul(salt, sub(1.0, mul(rubbed, 0.78)))
salt = mul(salt, body_mask)

salt_color = mix_color(
    (0.355, 0.393, 0.369),
    (0.665, 0.689, 0.638),
    fine, "Chalky salt crust"
)

zinc = mix_color(zinc, salt_color, mul(salt, 0.82), "Marine bloom")
roughness = lerp(roughness, 0.785, salt)
metallic = lerp(metallic, 0.07, salt)
height = add(height, mul(salt, add(0.18, mul(fine, 0.28))))

rust_source = maximum(
    mul(foot_zone, 0.91),
    maximum(
        mul(seam_side, 0.79),
        maximum(
            mul(rivet_zone, 0.94),
            maximum(mul(rivet_mask, 0.79), mul(ear_contact, 0.76))
        )
    )
)

rust_noise = add(
    add(mul(broad, 0.29), mul(medium, 0.34)),
    add(mul(fine, 0.20), mul(runs, 0.17))
)

rust_field = add(
    rust_noise,
    add(mul(rust_source, 0.245), mul(crevices, 0.052))
)

rust = smooth(0.676, 0.791, rust_field, "Breakthrough rust")
rust = mul(rust, smooth(0.10, 0.56, rust_source))
rust = mul(rust, body_mask)
rust = mul(rust, sub(1.0, mul(rubbed, 0.65)))

rust_stain = mul(
    smooth(0.554, 0.720, rust_field),
    mul(rust_source, 0.46)
)
rust_stain = mul(rust_stain, body_mask)

rust_color = mix_color(
    (0.056, 0.018, 0.0065),
    (0.245, 0.070, 0.014),
    smooth(0.30, 0.76, medium),
    "Pitted red iron oxide"
)

rust_color = mix_color(
    rust_color,
    (0.356, 0.123, 0.027),
    mul(smooth(0.53, 0.78, fine), 0.57),
    "Orange exposed corrosion"
)

zinc = mix_color(
    zinc, (0.194, 0.085, 0.032), rust_stain,
    "Iron leaching into zinc"
)

zinc = mix_color(zinc, rust_color, rust, "Rust at working joints")
metallic = lerp(metallic, 0.045, rust)
roughness = lerp(roughness, 0.81, rust)
height = add(height, mul(rust, sub(mul(fine, 0.68), 0.12)))

# Fine, broken abrasion marks, biased toward the high points.
scratch_vec = vmul(
    vadd(position, (0.315, -0.071, 0.162)),
    (0.115, 0.115, 1.0)
)

scratch_noise = noise(
    scratch_vec, 1250.0, 2.4, 0.63, 0.14,
    "Horizontal handling scratches"
)

scratches = mul(
    smooth(0.705, 0.812, scratch_noise),
    smooth(0.40, 0.67, medium)
)
scratches = mul(scratches, add(0.24, mul(rubbed, 0.74)))

zinc = mix_color(
    zinc, (0.440, 0.455, 0.437),
    mul(scratches, 0.72), "Fresh steel scratches"
)
metallic = lerp(metallic, 0.94, scratches)
roughness = lerp(roughness, 0.24, scratches)
height = sub(height, mul(scratches, 0.14))


# ---------------------------------------------------------------------------
# Catch residue inside the bucket
# ---------------------------------------------------------------------------

basin = invert(smooth(0.012, 0.143, z, "Accumulation in the basin"))
lower_inside = invert(smooth(0.052, 0.286, z))

radius_xy = length(combine(x, y, 0.0))

floor_corner = mul(
    invert(smooth(0.012, 0.025, z)),
    smooth(0.086, 0.104, radius_xy)
)

residue_position = vadd(
    position,
    vscale(
        vsub(
            noise_color(
                vadd(position, (0.77, 0.14, -0.33)),
                19.0, 3.0, "Residue distortions"
            ),
            (0.5, 0.5, 0.5)
        ),
        0.022
    )
)

slime_noise = noise(
    residue_position, 22.0, 5.0, 0.78, 0.46,
    "Fish oil and slime patches"
)

slime_field = add(
    add(mul(slime_noise, 0.56), mul(runs, 0.19)),
    add(
        mul(medium, 0.16),
        add(mul(lower_inside, 0.14), mul(floor_corner, 0.18))
    )
)

slime = mul(
    inside_mask,
    smooth(0.515, 0.698, slime_field, "Wet organic film")
)

slime_tint = mix_color(
    (0.042, 0.055, 0.036),
    (0.147, 0.155, 0.094),
    medium, "Olive fish residue"
)

zinc = mix_color(
    zinc, slime_tint, mul(slime, 0.63),
    "Old catch slime"
)

metallic = lerp(metallic, 0.16, mul(slime, 0.80))
roughness = lerp(roughness, 0.145, slime)
height = add(height, mul(slime, mul(slime_noise, 0.21)))

# Several rubbed, irregular blood deposits, with broken vertical tails.
blood_coords = vmul(
    vadd(residue_position, (0.218, -0.258, 0.543)),
    (1.0, 0.72, 0.31)
)

blood_noise = noise(
    blood_coords, 64.0, 4.5, 0.74, 0.40,
    "Dried blood streaks"
)

blood_fleck = noise(
    vadd(position, (-0.36, 0.71, 0.24)),
    405.0, 3.5, 0.73, 0.25, "Coagulated residue"
)


def elliptical_patch(center, dimensions):
    q = vsub(residue_position, center)
    q = vmul(q, (
        1.0 / dimensions[0],
        1.0 / dimensions[1],
        1.0 / dimensions[2]
    ))
    return invert(smooth(0.36, 1.16, length(q)))


smear_a = elliptical_patch(
    (-0.047, -0.092, 0.058), (0.047, 0.032, 0.084)
)
smear_b = elliptical_patch(
    (0.083, 0.074, 0.106), (0.033, 0.045, 0.105)
)
smear_c = elliptical_patch(
    (0.011, -0.026, 0.009), (0.075, 0.032, 0.021)
)
smear_d = elliptical_patch(
    (-0.080, 0.046, 0.018), (0.029, 0.040, 0.044)
)

blood_placement = maximum(
    maximum(smear_a, smear_b),
    maximum(smear_c, smear_d)
)

blood_field = add(
    add(mul(blood_noise, 0.46), mul(blood_fleck, 0.16)),
    add(mul(blood_placement, 0.39), mul(runs, 0.105))
)

blood = mul(
    inside_mask,
    mul(
        smooth(0.507, 0.704, blood_field, "Broken blood smears"),
        smooth(0.04, 0.50, blood_placement)
    )
)

blood_color = mix_color(
    (0.030, 0.0055, 0.0038),
    (0.137, 0.022, 0.009),
    smooth(0.29, 0.70, blood_fleck),
    "Oxidised dried blood"
)

zinc = mix_color(
    zinc, blood_color, mul(blood, 0.91), "Dried catch stains"
)
metallic = lerp(metallic, 0.025, blood)
roughness = lerp(
    roughness,
    add(0.42, mul(blood_fleck, 0.25)),
    blood
)
height = add(height, mul(blood, mul(blood_fleck, 0.24)))

# Sparse, pearly elliptical scale fragments are entirely material-based.
scale_coords = vmul(
    vadd(position, (0.146, -0.362, 0.084)),
    (0.83, 1.18, 0.91)
)

scale_cells = voronoi(
    scale_coords, 178.0, 'F1', "Discarded fish scales"
)
scale_r, scale_g, scale_b = separate(scale_cells.outputs["Color"])

scale_selection = smooth(0.79, 0.855, scale_r)
scale_selection = mul(
    scale_selection,
    smooth(0.34, 0.62, slime_noise)
)

scale_distance = scale_cells.outputs["Distance"]
scale_disc = invert(smooth(0.245, 0.355, scale_distance))
scale_arc = band(scale_distance, 0.272, 0.013, 0.064)

scale_offset = vsub(scale_coords, scale_cells.outputs["Position"])
scale_direction = vsub(scale_cells.outputs["Color"], (0.5, 0.5, 0.5))
scale_glint = smooth(
    -0.00074, 0.00078,
    dot(scale_offset, scale_direction)
)

scale_mask = mul(
    mul(scale_selection, scale_disc),
    mul(inside_mask, add(0.18, mul(basin, 0.82)))
)

scale_mask = mul(scale_mask, sub(1.0, mul(blood, 0.64)))

scale_color = mix_color(
    (0.172, 0.226, 0.235),
    (0.510, 0.581, 0.550),
    scale_glint,
    "Silver scale reflection"
)

scale_color = mix_color(
    scale_color,
    (0.601, 0.550, 0.437),
    mul(scale_g, 0.21), "Pearly scale tint"
)

zinc = mix_color(zinc, scale_color, scale_mask, "Fish scale fragments")
roughness = lerp(roughness, 0.19, scale_mask)
metallic = lerp(metallic, 0.43, scale_mask)

height = add(
    height,
    mul(scale_mask, add(0.16, mul(scale_arc, 0.28)))
)


# ---------------------------------------------------------------------------
# Cold-drawn steel bail with rubbed hooks and aged wire
# ---------------------------------------------------------------------------

hook_zone = invert(smooth(0.005, 0.045, z))
grip_contact = mul(
    smooth(0.152, 0.171, z),
    band(abs_x, 0.0525, 0.0015, 0.013)
)

wire_contact = maximum(hook_zone, grip_contact)

wire_color = mix_color(
    (0.102, 0.121, 0.130),
    (0.247, 0.275, 0.282),
    add(mul(fine, 0.67), mul(medium, 0.33)),
    "Dark drawn steel wire"
)

wire_color = mix_color(
    wire_color,
    (0.386, 0.399, 0.389),
    mul(wire_contact, 0.59),
    "Polished bail contacts"
)

wire_rust = mul(
    smooth(
        0.575, 0.720,
        add(mul(medium, 0.66), mul(fine, 0.34))
    ),
    add(0.23, mul(hook_zone, 0.58))
)

wire_color = mix_color(
    wire_color, rust_color, wire_rust, "Wire fretting corrosion"
)

wire_roughness = lerp(
    add(0.32, mul(fine, 0.15)), 0.205, wire_contact
)
wire_roughness = lerp(wire_roughness, 0.69, wire_rust)
wire_metallic = lerp(0.89, 0.12, wire_rust)
wire_height = add(mul(micro, 0.105), mul(wire_rust, 0.21))

zinc = mix_color(zinc, wire_color, wire_mask, "Steel bail")
roughness = lerp(roughness, wire_roughness, wire_mask)
metallic = lerp(metallic, wire_metallic, wire_mask)
height = lerp(height, wire_height, wire_mask)


# ---------------------------------------------------------------------------
# Worn turned hardwood, with longitudinal pores and darkened end grain
# ---------------------------------------------------------------------------

wood_local = vsub(position, (0.0, 0.0, 0.173))

wood_warp = vscale(
    vsub(
        noise_color(wood_local, 52.0, 3.0, "Bent hardwood fibres"),
        (0.5, 0.5, 0.5)
    ),
    0.00115
)

wood_grain_coords = vadd(wood_local, wood_warp)

wood_fibre = noise(
    vmul(wood_grain_coords, (0.062, 1.0, 1.0)),
    1070.0, 4.0, 0.66, 0.22,
    "Longitudinal wood pores"
)

wood_streak = noise(
    vmul(wood_grain_coords, (0.10, 1.0, 1.0)),
    297.0, 4.0, 0.69, 0.35,
    "Hardwood growth streaks"
)

wood_x, wood_y, wood_z = separate(wood_grain_coords)

growth_radius = length(combine(
    0.0,
    add(wood_y, 0.0117),
    sub(wood_z, 0.0053)
))

growth_phase = add(
    mul(growth_radius, 3290.0),
    mul(wood_streak, 2.45)
)

growth_ring = add(
    0.5, mul(0.5, math_node('SINE', growth_phase))
)

wood_value = clamp01(
    add(
        add(mul(wood_streak, 0.51), mul(wood_fibre, 0.34)),
        mul(growth_ring, 0.15)
    )
)

wood_color = mix_color(
    (0.063, 0.025, 0.009),
    (0.289, 0.141, 0.049),
    smooth(0.21, 0.78, wood_value),
    "Oil-darkened hardwood"
)

weathered_fibre = mul(
    smooth(0.42, 0.70, broad),
    smooth(0.33, 0.71, wood_fibre)
)

wood_color = mix_color(
    wood_color,
    (0.272, 0.223, 0.152),
    mul(weathered_fibre, 0.63),
    "Salt-bleached fibres"
)

wood_ends = smooth(0.043, 0.052, abs_x)
wood_center = invert(smooth(0.014, 0.047, abs_x))

end_grain = noise(
    vmul(wood_local, (0.09, 1.0, 1.0)),
    1495.0, 3.0, 0.75, 0.0,
    "Open end grain"
)

end_darkening = mul(
    wood_ends, add(0.39, mul(end_grain, 0.40))
)

wood_color = mix_color(
    wood_color,
    (0.041, 0.020, 0.008),
    end_darkening,
    "Water-darkened grip ends"
)

wood_color = mix_color(
    wood_color,
    (0.096, 0.049, 0.018),
    mul(wood_center, 0.31),
    "Hand-oiled centre"
)

wood_pores = smooth(0.666, 0.790, wood_fibre)

wood_color = mix_color(
    wood_color,
    (0.035, 0.014, 0.005),
    mul(wood_pores, 0.66),
    "Open pores in worn wood"
)

wood_roughness = add(
    0.455,
    add(mul(wood_fibre, 0.18), mul(wood_ends, 0.11))
)

wood_roughness = sub(wood_roughness, mul(wood_center, 0.165))

wood_height = add(
    mul(wood_fibre, 0.31),
    add(mul(wood_streak, 0.16), mul(growth_ring, 0.095))
)
wood_height = sub(wood_height, mul(wood_pores, 0.25))

final_color = mix_color(
    zinc, wood_color, wood_mask, "Turned wooden grip", 11
)
final_roughness = lerp(roughness, wood_roughness, wood_mask)
final_metallic = lerp(metallic, 0.0, wood_mask)
final_height = lerp(height, wood_height, wood_mask)

bump = node("ShaderNodeBump", "Fine physical surface relief", 12)
bump.inputs["Strength"].default_value = 0.48
bump.inputs["Distance"].default_value = 0.00036
put(bump.inputs["Height"], final_height)

principled = node("ShaderNodeBsdfPrincipled", "Catch bucket PBR", 13)
put(principled.inputs["Base Color"], final_color)
put(principled.inputs["Metallic"], clamp01(final_metallic))
put(principled.inputs["Roughness"], clamp01(final_roughness))
put(principled.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Surface", 14)
links.new(principled.outputs["BSDF"], output.inputs["Surface"])


# ---------------------------------------------------------------------------
# Assemble the two final meshes
# ---------------------------------------------------------------------------

bucket_object = body.build("CatchBucket", material)
bucket_object.location = (0.0, 0.0, 0.0)

handle_object = handle.build("Move_Handle", material)
handle_object.parent = bucket_object
handle_object.location = PIVOT
handle_object.rotation_mode = 'XYZ'
handle_object.rotation_euler = (0.0, 0.0, 0.0)

# No modifiers or UV layers are required.
# Triangle allocation:
# Shell and floor       836
# Folded seam            16
# Two pierced ears       96
# Two solid rivets       36
# Wire bail             156
# Wooden grip            60
# Total                1200

triangle_count = 0

for obj in (bucket_object, handle_object):
    obj.data.calc_loop_triangles()
    triangle_count += len(obj.data.loop_triangles)

assert triangle_count <= 1400, (
    "Unexpected triangle count: " + str(triangle_count)
)

assert tuple(bucket_object.location) == (0.0, 0.0, 0.0)
assert abs(handle_object.location.z - 0.300) < 0.000001
assert handle_object.parent == bucket_object
assert bucket_object.data.materials[0] == handle_object.data.materials[0]

bpy.context.view_layer.update()
