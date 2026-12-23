import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(41726)

# SquidLamp
# Construction coordinates are millimetres, with positive depth downward.
# Final mesh coordinates are metres, Z up, with the pipe axis at the origin.

V = Vector
PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos

GALV = 1
FASTENER = 2
HOOD = 3
SHELL = 4
CERAMIC = 5
RUBBER = 6
GLASS = 7
NICKEL = 8
GLAND = 9
TIE = 10
QUARTZ = 11
WIRE = 12


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

class Assembly:
    def __init__(self):
        self.points = []
        self.roles = []
        self.shades = []
        self.faces = []
        self.smoothing = []

    def vertex(self, position, role, shade=1.0):
        index = len(self.points)
        self.points.append(V(position))
        self.roles.append(float(role))
        self.shades.append(float(shade))
        return index

    def face(self, vertices, smooth=False):
        self.faces.append(tuple(vertices))
        self.smoothing.append(smooth)

    def bridge(self, a, b, smooth=True):
        na = len(a)
        nb = len(b)

        if na == nb:
            for i in range(na):
                j = (i + 1) % na
                self.face((a[i], a[j], b[j], b[i]), smooth)
            return

        i = 0
        j = 0

        while i < na or j < nb:
            u = (i + 1) * nb
            v = (j + 1) * na

            ai = a[i % na]
            bj = b[j % nb]

            if u == v:
                self.face((
                    ai,
                    a[(i + 1) % na],
                    b[(j + 1) % nb],
                    bj
                ), smooth)
                i += 1
                j += 1
            elif u < v:
                self.face((ai, a[(i + 1) % na], bj), smooth)
                i += 1
            else:
                self.face((ai, b[(j + 1) % nb], bj), smooth)
                j += 1

    def turn(self, profile, sides, role, center=(0, 0, 0),
             axis=(0, 0, 1), phase=0.0, smooth=True,
             closed_profile=False, deform=None, flat_sections=()):
        center = V(center)
        w = V(axis).normalized()

        if abs(w.z) > 0.999:
            u = V((1, 0, 0))
        else:
            u = V((0, 0, 1)).cross(w).normalized()

        v = w.cross(u).normalized()
        rings = []

        for k, item in enumerate(profile):
            d, r = item[:2]
            n = item[2] if len(item) > 2 else sides
            shade = item[3] if len(item) > 3 else 1.0
            ring = []

            for j in range(n):
                angle = phase + TAU * j / n
                rr, dd = r, d

                if deform is not None:
                    rr, dd = deform(k, angle, r, d)

                point = center + w * dd + (
                    u * cos(angle) + v * sin(angle)
                ) * rr

                ring.append(self.vertex(point, role, shade))

            rings.append(ring)

        for k in range(len(rings) - 1):
            self.bridge(
                rings[k],
                rings[k + 1],
                smooth and k not in flat_sections
            )

        if closed_profile:
            self.bridge(rings[-1], rings[0], smooth)
        else:
            self.face(tuple(reversed(rings[0])))
            self.face(rings[-1])

        return rings

    def strap(self, stations, role):
        rows = []

        for inner, outer, half_width in stations:
            yi, di = inner
            yo, do = outer
            rows.append([
                self.vertex((-half_width, yi, di), role),
                self.vertex((half_width, yi, di), role),
                self.vertex((half_width, yo, do), role),
                self.vertex((-half_width, yo, do), role)
            ])

        for a, b in zip(rows, rows[1:]):
            for j in range(4):
                k = (j + 1) % 4
                self.face((a[j], a[k], b[k], b[j]), j in (0, 2))

        self.face(tuple(reversed(rows[0])))
        self.face(rows[-1])

    def finish(self, name, material, pivot_depth=0.0):
        coordinates = [
            (p.x * 0.001, p.y * 0.001, (pivot_depth - p.z) * 0.001)
            for p in self.points
        ]

        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(coordinates, [], self.faces)
        mesh.update()

        for polygon, smooth in zip(mesh.polygons, self.smoothing):
            polygon.use_smooth = smooth

        rest = mesh.attributes.new(
            name="LampRest", type='FLOAT_VECTOR', domain='POINT'
        )
        rest.data.foreach_set(
            "vector", [component for p in self.points for component in p]
        )

        role = mesh.attributes.new(
            name="LampFinish", type='FLOAT', domain='POINT'
        )
        role.data.foreach_set("value", self.roles)

        shade = mesh.attributes.new(
            name="LampShade", type='FLOAT', domain='POINT'
        )
        shade.data.foreach_set("value", self.shades)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if name == 'Move_Glass':
            bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in inward])
        bm.normal_update()

        if any(not edge.is_manifold for edge in bm.edges):
            bm.free()
            raise RuntimeError("Non-manifold geometry in " + name)

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        mesh.materials.append(material)

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = (0.0, 0.0, -pivot_depth * 0.001)

        return obj


body = Assembly()
bulb = Assembly()


# ---------------------------------------------------------------------------
# Pressed galvanised split clamp
# ---------------------------------------------------------------------------

bore_radius = 30.22
strap_thickness = 4.0
bend_radius = 6.0
bend_depth = 6.5

bend_angle = math.asin(bend_depth / (bore_radius + bend_radius))
bend_center = math.sqrt(
    (bore_radius + bend_radius) ** 2 - bend_depth ** 2
)

right_ear = [
    ((60.0, 0.5), (60.0, 4.5), 15.5),
    ((58.5, 0.5), (58.5, 4.5), 18.5),
    ((55.5, 0.5), (55.5, 4.5), 20.0)
]

for j in range(3):
    t = (PI * 0.5 - bend_angle) * j / 3.0
    right_ear.append((
        (
            bend_center - 6.0 * sin(t),
            bend_depth - 6.0 * cos(t)
        ),
        (
            bend_center - 2.0 * sin(t),
            bend_depth - 2.0 * cos(t)
        ),
        20.0
    ))

arc = []

for j in range(17):
    a = bend_angle + (PI - 2.0 * bend_angle) * j / 16.0
    arc.append((
        (bore_radius * cos(a), bore_radius * sin(a)),
        (
            (bore_radius + strap_thickness) * cos(a),
            (bore_radius + strap_thickness) * sin(a)
        ),
        20.0
    ))

left_ear = [
    ((-a[0], a[1]), (-b[0], b[1]), width)
    for a, b, width in reversed(right_ear)
]

clamp_path = right_ear + arc + left_ear

for sign in (-1.0, 1.0):
    body.strap([
        (
            (a[0], a[1] * sign),
            (b[0], b[1] * sign),
            width
        )
        for a, b, width in clamp_path
    ], GALV)


# M8 hex bolts, chamfered washers, nuts and projecting stud ends.

for index, y in enumerate((-48.0, 48.0)):
    center = (0.0, y, 0.0)

    body.turn(
        [
            (-6.35, 8.75, 12, 0.96),
            (-5.88, 9.55, 12, 0.95),
            (-4.30, 9.55, 12, 0.73)
        ],
        12, FASTENER, center=center,
        flat_sections=(0,)
    )

    body.turn(
        [
            (4.30, 9.55, 12, 0.72),
            (6.20, 9.55, 12, 0.94)
        ],
        12, FASTENER, center=center
    )

    body.turn(
        [
            (-12.40, 6.60, 6, 1.0),
            (-11.50, 7.85, 6, 0.94),
            (-6.12, 7.85, 6, 0.79)
        ],
        6, FASTENER,
        center=center,
        phase=0.12 + index * 0.37,
        smooth=False
    )

    body.turn(
        [
            (6.00, 7.85, 6, 0.75),
            (12.10, 7.85, 6, 0.95),
            (13.05, 6.70, 6, 1.0)
        ],
        6, FASTENER,
        center=center,
        phase=0.48 - index * 0.21,
        smooth=False
    )

    body.turn(
        [
            (-6.5, 4.05, 8, 0.82),
            (15.65, 4.05, 8, 0.88),
            (16.30, 3.32, 8, 1.0)
        ],
        8, FASTENER,
        center=center,
        flat_sections=(1,)
    )


# ---------------------------------------------------------------------------
# Bent steel suspension bracket
# ---------------------------------------------------------------------------

def bracket_half(end):
    result = [((end, 49.0), (end, 53.0), 10.0)]

    for j in range(3):
        t = PI * j / 4.0
        result.append((
            (20.0 - 2.0 * sin(t), 47.0 + 2.0 * cos(t)),
            (20.0 - 6.0 * sin(t), 47.0 + 6.0 * cos(t)),
            10.0
        ))

    for j in range(3):
        t = PI * j / 4.0
        result.append((
            (12.0 + 6.0 * cos(t), 39.0 - 6.0 * sin(t)),
            (12.0 + 2.0 * cos(t), 39.0 - 2.0 * sin(t)),
            10.0
        ))

    return result


rear_foot = bracket_half(28.0)
front_foot = [
    ((-a[0], a[1]), (-b[0], b[1]), width)
    for a, b, width in reversed(bracket_half(56.0))
]

body.strap(rear_foot + front_foot, GALV)


# ---------------------------------------------------------------------------
# Spun rain hood with a rolled edge and a local impact dent
# ---------------------------------------------------------------------------

def hood_damage(k, angle, radius, depth):
    delta = math.atan2(sin(angle + 1.055), cos(angle + 1.055))
    dent = math.exp(-((delta / 0.222) ** 2))
    crease = math.exp(-((delta / 0.106) ** 2))
    influence = max(0.0, min(1.0, (radius - 37.0) / 30.0))

    radius -= influence * (3.15 * dent + 1.10 * crease)
    depth -= influence * (2.75 * dent + 1.55 * crease)

    depth += influence * (
        0.22 * sin(3.0 * angle + 0.71)
        + 0.14 * cos(5.0 * angle - 0.37)
    )

    return radius, depth


body.turn(
    [
        (55.8, 30.5, 32, 0.76),
        (58.0, 39.0, 32, 0.97),
        (72.7, 68.0, 32, 1.00),
        (73.4, 70.8, 32, 1.00),
        (76.0, 71.5, 32, 0.98),
        (77.6, 69.0, 32, 0.80),
        (74.6, 67.0, 32, 0.64),
        (59.7, 38.5, 32, 0.57),
        (57.6, 30.5, 32, 0.55)
    ],
    32, HOOD,
    closed_profile=True,
    deform=hood_damage
)


# ---------------------------------------------------------------------------
# Socket shell and pressed cooling recesses
# ---------------------------------------------------------------------------

shell_profile = [
    (52.0, 26.0, 0.83),
    (54.0, 31.5, 0.97),
    (57.0, 32.0, 0.78),
    (97.0, 32.0, 0.95),
    (100.0, 30.5, 0.83)
]

shell_rings = []
shell_n = 24

for depth_value, radius_value, shading in shell_profile:
    ring = []

    for j in range(shell_n):
        a = TAU * (j - 0.5) / shell_n
        ring.append(body.vertex(
            (
                radius_value * cos(a),
                radius_value * sin(a),
                depth_value
            ),
            SHELL,
            shading
        ))

    shell_rings.append(ring)

body.face(tuple(reversed(shell_rings[0])))
body.bridge(shell_rings[0], shell_rings[1])
body.bridge(shell_rings[1], shell_rings[2])
body.bridge(shell_rings[3], shell_rings[4])
body.face(shell_rings[-1])

for i in range(shell_n):
    j = (i + 1) % shell_n

    corners = [
        shell_rings[2][i],
        shell_rings[2][j],
        shell_rings[3][j],
        shell_rings[3][i]
    ]

    if i % 2 or i == 0:
        body.face(corners, True)
        continue

    a = body.points[corners[0]]
    b = body.points[corners[1]]
    radial = V((a.x + b.x, a.y + b.y, 0.0)).normalized()

    outline = [
        (0.275, 77.4),
        (0.725, 77.4),
        (0.865, 78.8),
        (0.865, 93.0),
        (0.725, 94.4),
        (0.275, 94.4),
        (0.135, 93.0),
        (0.135, 78.8)
    ]

    lip = []
    floor = []

    for t, d in outline:
        point = a.lerp(b, t)
        point.z = d

        lip.append(body.vertex(point, SHELL, 0.87))

        recessed = point - radial * 1.85
        recessed.z = 85.9 + (d - 85.9) * 0.945
        floor.append(body.vertex(recessed, SHELL, 0.145))

    for k in range(4):
        next_k = (k + 1) % 4

        body.face((
            corners[k],
            corners[next_k],
            lip[2 * k + 1],
            lip[2 * k]
        ), True)

        body.face((
            corners[k],
            lip[2 * k],
            lip[(2 * k - 1) % 8]
        ), True)

    body.bridge(lip, floor, False)
    body.face(floor)


# Glazed porcelain with broad insulating ribs.

body.turn(
    [
        (98.0, 29.5, 24, 0.68),
        (103.0, 30.0, 24, 0.96),
        (106.0, 27.55, 24, 0.73),
        (109.0, 30.1, 24, 1.00),
        (114.0, 30.0, 24, 0.99),
        (117.0, 27.40, 24, 0.77),
        (122.5, 28.4, 24, 0.99),
        (125.0, 25.1, 24, 0.87)
    ],
    24, CERAMIC
)


# ---------------------------------------------------------------------------
# Compression gland
# ---------------------------------------------------------------------------

gland_origin = V((27.5, 0.0, 86.3))
gland_axis = V((0.822, 0.0, 0.570)).normalized()

body.turn(
    [
        (-1.0, 9.1, 14, 0.65),
        (5.0, 9.1, 14, 0.89),
        (6.0, 8.0, 14, 0.88),
        (16.0, 8.0, 14, 0.92),
        (21.0, 6.5, 14, 0.96),
        (26.0, 5.4, 14, 0.82)
    ],
    14, GLAND,
    center=gland_origin,
    axis=gland_axis
)

body.turn(
    [
        (5.2, 10.4, 6, 0.79),
        (12.5, 10.4, 6, 0.97),
        (13.6, 9.1, 6, 1.0)
    ],
    6, FASTENER,
    center=gland_origin,
    axis=gland_axis,
    phase=0.28,
    smooth=False
)


# ---------------------------------------------------------------------------
# Rubber cable with a spatially open, gravity-hung drip loop
# ---------------------------------------------------------------------------

def bezier(a, b, c, d, t):
    u = 1.0 - t
    return (
        a * (u * u * u)
        + b * (3.0 * u * u * t)
        + c * (3.0 * u * t * t)
        + d * (t * t * t)
    )


def bezier_tangent(a, b, c, d, t):
    u = 1.0 - t
    return (
        (b - a) * (3.0 * u * u)
        + (c - b) * (6.0 * u * t)
        + (d - c) * (3.0 * t * t)
    ).normalized()


cable_entry = gland_origin + gland_axis * 23.0

cable_segments = [
    (
        V((128.0, -33.4, 9.6)),
        V((34.0, -33.4, 9.6)),
        V((0.0, -22.0, 44.5)),
        V((0.0, -41.0, 44.5)),
        9
    ),
    (
        V((0.0, -41.0, 44.5)),
        V((0.0, -68.0, 44.5)),
        V((-20.0, -92.0, 49.0)),
        V((-20.0, -96.0, 92.0)),
        7
    ),
    (
        V((-20.0, -96.0, 92.0)),
        V((-20.0, -100.0, 145.0)),
        V((-2.0, -96.0, 178.0)),
        V((38.0, -86.0, 178.0)),
        7
    ),
    (
        V((38.0, -86.0, 178.0)),
        V((83.0, -74.75, 178.0)),
        V((112.0, -18.0, 145.0)),
        V((81.0, -4.0, 123.0)),
        8
    ),
    (
        V((81.0, -4.0, 123.0)),
        V((71.7, 0.2, 116.4)),
        cable_entry + gland_axis * 14.0,
        cable_entry,
        3
    )
]

cable_rings = []
previous_tangent = None
normal = None

for segment_index, (a, b, c, d, count) in enumerate(cable_segments):
    for step in range(count + 1):
        if segment_index and step == 0:
            continue

        t = step / count
        position = bezier(a, b, c, d, t)
        tangent = bezier_tangent(a, b, c, d, t)

        if previous_tangent is None:
            normal = V((0.0, 1.0, 0.0))
            normal = (
                normal - tangent * normal.dot(tangent)
            ).normalized()
        else:
            rotation = previous_tangent.rotation_difference(tangent)
            normal = (rotation @ normal).normalized()

        binormal = tangent.cross(normal).normalized()
        normal = binormal.cross(tangent).normalized()
        ring = []

        for k in range(8):
            angle_value = TAU * k / 8.0
            point = position + 4.5 * (
                normal * cos(angle_value)
                + binormal * sin(angle_value)
            )
            ring.append(body.vertex(point, RUBBER))

        cable_rings.append(ring)
        previous_tangent = tangent

for first, second in zip(cable_rings, cable_rings[1:]):
    body.bridge(first, second)

body.face(tuple(reversed(cable_rings[0])))
body.face(cable_rings[-1])


# Closed nylon tie around the cable and bracket tongue.

tie_outline = [
    (-10.0, 54.2),
    (10.0, 54.2),
    (11.15, 52.8),
    (11.15, 49.0),
    (8.0, 44.7),
    (4.0, 40.0),
    (1.5, 38.9),
    (-1.5, 38.9),
    (-4.0, 40.0),
    (-8.0, 44.7),
    (-11.15, 49.0),
    (-11.15, 52.8)
]

tie_rows = []

for x_value, d in tie_outline:
    inward = V((-x_value, 47.7 - d)).normalized()
    xi = x_value + inward.x * 1.25
    di = d + inward.y * 1.25

    tie_rows.append([
        body.vertex((x_value, -46.6, d), TIE),
        body.vertex((x_value, -41.3, d), TIE),
        body.vertex((xi, -41.3, di), TIE),
        body.vertex((xi, -46.6, di), TIE)
    ])

for i, row in enumerate(tie_rows):
    body.bridge(row, tie_rows[(i + 1) % len(tie_rows)], False)


# Small raised locking block belonging to the cable tie.

tie_block = [
    body.vertex((xv, yv, dv), TIE)
    for dv in (44.4, 50.6)
    for xv, yv in (
        (-12.2, -47.2),
        (-6.8, -47.2),
        (-6.8, -40.6),
        (-12.2, -40.6)
    )
]

body.face(tuple(reversed(tie_block[:4])))
body.bridge(tie_block[:4], tie_block[4:], False)
body.face(tie_block[4:])


# ---------------------------------------------------------------------------
# Moving BT envelope and nickel cap
# ---------------------------------------------------------------------------

bulb.turn(
    [
        (112.0, 19.45, 20, 0.59),
        (140.5, 19.45, 20, 0.92),
        (143.0, 21.25, 20, 0.81),
        (147.6, 21.25, 20, 1.00),
        (149.0, 20.35, 20, 0.86)
    ],
    20, NICKEL
)

glass_profile = [
    (139.0, 19.75, 20),
    (163.0, 24.40, 32),
    (177.0, 33.30, 32),
    (192.0, 49.30, 32),
    (205.0, 63.20, 32),
    (219.0, 75.20, 32),
    (238.0, 85.00, 32),
    (264.0, 88.50, 32),
    (294.0, 88.10, 32),
    (320.0, 84.60, 32),
    (340.0, 74.80, 32),
    (355.0, 60.30, 32),
    (366.0, 47.00, 32),
    (377.0, 37.20, 28),
    (399.0, 32.60, 24),
    (405.6, 20.00, 20),
    (408.0, 4.80, 8),
    (415.0, 2.00, 8)
]

# The game draws one-sided surfaces and has no see-through glass. So the envelope faces inward: the near wall is
# not drawn, and from any side the player looks past the real burner at the far wall.
first = len(bulb.faces)
bulb.turn(glass_profile, 32, GLASS)
inward = set(range(first, len(bulb.faces)))


def rod(a, b, thick, sides=4, role=WIRE):
    a, b = V(a), V(b)
    bulb.turn([(0.0, thick), ((b - a).length, thick)], sides, role, center=a, axis=b - a)


bulb.turn([(150.0, 9.5), (172.0, 7.6), (181.0, 9.0), (184.0, 5.0)], 8, QUARTZ)          # pressed glass stem
bulb.turn([                                                                              # quartz arc tube, pinched ends
    (201.0, 5.2, 8), (213.0, 5.6, 8), (219.0, 9.4, 8), (226.0, 11.2, 8),
    (292.0, 11.0, 8), (299.0, 9.2, 8), (305.0, 5.6, 8), (317.0, 5.2, 8)
], 8, QUARTZ, center=(0.8, -0.6, 0.0))
rod((-25.0, 0.0, 192.0), (-24.0, 1.0, 346.0), 1.35)
rod((25.0, 0.5, 192.0), (26.0, -0.5, 345.0), 1.35)
rod((-26.0, 0.0, 193.0), (26.0, 0.5, 192.0), 1.5)
rod((-27.0, 1.0, 330.0), (28.0, -0.5, 331.5), 1.5)
rod((0.0, 0.0, 182.0), (0.8, -0.6, 203.0), 1.2, 4)
rod((0.8, -0.6, 315.0), (0.5, 0.0, 331.0), 1.2, 4)
rod((4.0, 0.0, 178.0), (24.5, 0.4, 193.0), 1.1, 4)
rod((-4.0, 0.0, 178.0), (-24.5, 0.0, 193.0), 1.1, 4)


# ---------------------------------------------------------------------------
# One opaque, bakeable Principled material
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("SquidLamp_Atlantic")
material.use_nodes = True
material.diffuse_color = (0.32, 0.40, 0.45, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

column_counts = {}
node_depth = {}


def shader_node(kind, sources=(), label=""):
    node = nodes.new(kind)
    depth_index = 0

    for value in sources:
        if hasattr(value, "node"):
            depth_index = max(
                depth_index,
                node_depth.get(value.node.name, 0) + 1
            )

    row = column_counts.get(depth_index, 0)
    column_counts[depth_index] = row + 1
    node_depth[node.name] = depth_index
    node.location = (depth_index * 215.0, -row * 235.0)

    if label:
        node.label = label

    return node


def feed(socket, value):
    if hasattr(value, "node"):
        links.new(value, socket)
    elif isinstance(value, (tuple, list)):
        if socket.type == 'RGBA':
            socket.default_value = (
                tuple(value) if len(value) == 4
                else tuple(value) + (1.0,)
            )
        else:
            socket.default_value = tuple(value)
    else:
        socket.default_value = float(value)


def attribute(name, output):
    node = shader_node("ShaderNodeAttribute", label=name)
    node.attribute_type = 'GEOMETRY'
    node.attribute_name = name
    return node.outputs[output]


def operation(kind, a, b=None, c=None):
    node = shader_node("ShaderNodeMath", (a, b, c))
    node.operation = kind
    feed(node.inputs[0], a)

    if b is not None:
        feed(node.inputs[1], b)

    if c is not None:
        feed(node.inputs[2], c)

    return node.outputs[0]


def add(a, b):
    return operation('ADD', a, b)


def sub(a, b):
    return operation('SUBTRACT', a, b)


def mul(a, b):
    return operation('MULTIPLY', a, b)


def div(a, b):
    return operation('DIVIDE', a, b)


def minimum(a, b):
    return operation('MINIMUM', a, b)


def maximum(a, b):
    return operation('MAXIMUM', a, b)


def absolute(a):
    return operation('ABSOLUTE', a)


def sine(a):
    return operation('SINE', a)


def cosine(a):
    return operation('COSINE', a)


def square(a):
    return mul(a, a)


def root(a):
    return operation('SQRT', maximum(0.0, a))


def clamp(a):
    return minimum(1.0, maximum(0.0, a))


def product(*values):
    result = values[0]

    for value in values[1:]:
        result = mul(result, value)

    return result


def total(*values):
    result = values[0]

    for value in values[1:]:
        result = add(result, value)

    return result


def strongest(*values):
    result = values[0]

    for value in values[1:]:
        result = maximum(result, value)

    return result


def smooth(value, start, end):
    node = shader_node("ShaderNodeMapRange", (value,))
    node.data_type = 'FLOAT'
    node.interpolation_type = 'SMOOTHERSTEP'
    node.clamp = True
    feed(node.inputs[0], value)

    if start < end:
        node.inputs[1].default_value = start
        node.inputs[2].default_value = end
        node.inputs[3].default_value = 0.0
        node.inputs[4].default_value = 1.0
    else:
        node.inputs[1].default_value = end
        node.inputs[2].default_value = start
        node.inputs[3].default_value = 1.0
        node.inputs[4].default_value = 0.0

    return node.outputs[0]


def interval(value, low, high, softness):
    return smooth(
        minimum(sub(value, low), sub(high, value)),
        -softness,
        softness
    )


def line(value, center, half_width, softness):
    return smooth(
        absolute(sub(value, center)),
        half_width + softness,
        max(0.0, half_width - softness)
    )


def mix_number(factor, a, b):
    return add(a, mul(factor, sub(b, a)))


def mix_color(factor, a, b, label=""):
    node = shader_node("ShaderNodeMix", (factor, a, b), label)
    node.data_type = 'RGBA'
    node.blend_type = 'MIX'
    node.clamp_factor = True
    node.clamp_result = False

    feed(node.inputs[0], factor)
    feed(node.inputs[6], a)
    feed(node.inputs[7], b)

    return node.outputs[2]


def darken(color, factor):
    return mix_color(factor, (0.0, 0.0, 0.0), color)


def vector_multiply(vector, scale):
    node = shader_node("ShaderNodeVectorMath", (vector,))
    node.operation = 'MULTIPLY'
    feed(node.inputs[0], vector)
    feed(node.inputs[1], scale)
    return node.outputs[0]


def combine_xyz(a, b, c):
    node = shader_node("ShaderNodeCombineXYZ", (a, b, c))
    feed(node.inputs[0], a)
    feed(node.inputs[1], b)
    feed(node.inputs[2], c)
    return node.outputs[0]


def noise(vector, scale, detail=3.0, roughness=0.55, distortion=0.0):
    node = shader_node("ShaderNodeTexNoise", (vector,))
    node.noise_dimensions = '3D'

    feed(node.inputs["Vector"], vector)
    node.inputs["Scale"].default_value = scale
    node.inputs["Detail"].default_value = detail
    node.inputs["Roughness"].default_value = roughness
    node.inputs["Distortion"].default_value = distortion

    return node.outputs["Fac"]


def finish_mask(number):
    return operation('COMPARE', finish_id, float(number), 0.15)


position = attribute("LampRest", "Vector")
finish_id = attribute("LampFinish", "Fac")
shade = attribute("LampShade", "Fac")

separate = shader_node("ShaderNodeSeparateXYZ", (position,))
feed(separate.inputs[0], position)

x = separate.outputs["X"]
y = separate.outputs["Y"]
depth = separate.outputs["Z"]

radius = root(add(square(x), square(y)))
angle = operation('ARCTAN2', x, mul(-1.0, y))

galv_mask = finish_mask(GALV)
bolt_mask = finish_mask(FASTENER)
hood_mask = finish_mask(HOOD)
shell_mask = finish_mask(SHELL)
ceramic_mask = finish_mask(CERAMIC)
rubber_mask = finish_mask(RUBBER)
glass_mask = finish_mask(GLASS)
quartz_mask = finish_mask(QUARTZ)
wire_mask = finish_mask(WIRE)
nickel_mask = finish_mask(NICKEL)
gland_mask = finish_mask(GLAND)
tie_mask = finish_mask(TIE)

cable_mask = maximum(rubber_mask, tie_mask)
housing_mask = maximum(hood_mask, shell_mask)
hardware_mask = maximum(galv_mask, bolt_mask)


# ---------------------------------------------------------------------------
# Marine weathering fields
# ---------------------------------------------------------------------------

macro = noise(position, 0.017, 4.1, 0.61, 0.31)
medium = noise(position, 0.086, 3.7, 0.62, 0.24)
grain = noise(position, 0.64, 2.6, 0.59)
fine = noise(position, 2.15, 2.0, 0.55)

macro_contrast = smooth(macro, 0.335, 0.662)
medium_contrast = smooth(medium, 0.325, 0.67)
grain_contrast = smooth(grain, 0.31, 0.69)

vertical_position = vector_multiply(position, (1.0, 1.0, 0.105))
runs = noise(vertical_position, 0.129, 3.1, 0.61, 0.26)

broad_vertical = vector_multiply(position, (1.0, 1.0, 0.19))
wash = noise(broad_vertical, 0.032, 3.3, 0.58, 0.21)

# Constant-radius coordinates preserve gravity streaks over the curved
# shoulder instead of stretching a 3D noise pattern across the curvature.

safe_radius = maximum(radius, 1.0)
run_x = mul(53.0, div(x, safe_radius))
run_y = mul(53.0, div(y, safe_radius))

run_coordinates = combine_xyz(
    run_x,
    run_y,
    mul(depth, 0.065)
)

coastal_runs = noise(run_coordinates, 0.164, 3.2, 0.57, 0.16)
broad_runs = noise(run_coordinates, 0.050, 2.4, 0.58, 0.22)

run_strength = total(
    mul(0.54, coastal_runs),
    mul(0.25, broad_runs),
    mul(0.13, medium),
    mul(0.08, grain)
)

salt_streak = smooth(run_strength, 0.505, 0.622)

salt_crystal = smooth(
    add(mul(0.63, medium), mul(0.37, grain)),
    0.515, 0.663
)

salt_limit = total(
    177.0,
    mul(63.0, smooth(broad_runs, 0.34, 0.68)),
    mul(13.0, sub(macro, 0.5))
)

glass_salt_zone = product(
    smooth(depth, 147.0, 155.0),
    smooth(sub(salt_limit, depth), -9.0, 9.0)
)

neck_crust = product(
    interval(depth, 148.0, 168.0, 6.0),
    smooth(
        total(mul(0.56, medium), mul(0.44, broad_runs)),
        0.39, 0.64
    )
)

salt_runnel = product(
    glass_salt_zone,
    smooth(coastal_runs, 0.554, 0.673),
    add(0.43, mul(0.57, medium_contrast))
)

glass_salt = clamp(total(
    product(glass_salt_zone, salt_streak, 0.52),
    mul(neck_crust, 0.74),
    mul(salt_runnel, 0.53)
))

housing_salt = clamp(total(
    product(
        interval(depth, 71.0, 128.0, 6.0),
        smooth(
            total(mul(0.61, runs), mul(0.39, wash)),
            0.465, 0.62
        ),
        0.79
    ),
    product(
        line(depth, 76.0, 3.5, 5.0),
        salt_crystal,
        0.65
    )
))

salt_color = mix_color(
    grain_contrast,
    (0.50, 0.535, 0.49),
    (0.87, 0.89, 0.823),
    "Granular dried sea salt"
)


# ---------------------------------------------------------------------------
# Dull zinc, rust blooms and lightly polished contact edges
# ---------------------------------------------------------------------------

zinc_cells = shader_node(
    "ShaderNodeTexVoronoi", (position,), "Galvanised zinc spangle"
)
zinc_cells.voronoi_dimensions = '3D'
zinc_cells.feature = 'F1'
zinc_cells.distance = 'EUCLIDEAN'
feed(zinc_cells.inputs["Vector"], position)
zinc_cells.inputs["Scale"].default_value = 0.26
zinc_cells.inputs["Randomness"].default_value = 0.96

cell_variation = zinc_cells.outputs["Distance"]

zinc_value = clamp(total(
    mul(0.38, macro_contrast),
    mul(0.31, medium_contrast),
    mul(0.13, grain_contrast),
    mul(0.22, cell_variation)
))

zinc = mix_color(
    zinc_value,
    (0.135, 0.158, 0.165),
    (0.52, 0.555, 0.534),
    "Oxidised galvanising"
)

zinc = mix_color(
    product(
        smooth(grain, 0.55, 0.71),
        smooth(medium, 0.45, 0.65),
        0.22
    ),
    zinc,
    (0.63, 0.64, 0.60)
)

washer_distance = root(add(
    square(x),
    square(sub(absolute(y), 48.0))
))

washer_halo = product(
    line(washer_distance, 9.5, 3.1, 4.1),
    smooth(absolute(depth), 19.0, 7.0)
)

washer_contact = product(
    line(washer_distance, 9.3, 1.2, 1.8),
    smooth(absolute(depth), 8.5, 4.0)
)

cut_edge = maximum(
    smooth(absolute(x), 16.2, 20.0),
    smooth(absolute(y), 53.8, 60.0)
)

edge_breakup = smooth(
    total(
        mul(0.47, medium),
        mul(0.31, macro),
        mul(0.22, grain)
    ),
    0.433, 0.61
)

corrosion_field = total(
    mul(medium, 0.46),
    mul(macro, 0.32),
    mul(grain, 0.22)
)

bolt_corrosion = product(
    bolt_mask,
    smooth(corrosion_field, 0.457, 0.615),
    add(0.48, mul(0.52, smooth(absolute(y), 25.0, 46.0)))
)

edge_corrosion = product(
    galv_mask,
    strongest(
        mul(cut_edge, 0.86),
        washer_halo,
        mul(smooth(depth, 35.0, 51.0), 0.43)
    ),
    edge_breakup
)

rust = clamp(total(
    mul(edge_corrosion, 0.94),
    mul(bolt_corrosion, 0.84),
    product(galv_mask, washer_contact, 0.29)
))

rust_color = mix_color(
    medium_contrast,
    (0.064, 0.017, 0.005),
    (0.43, 0.113, 0.019),
    "Orange iron oxide"
)

rust_color = mix_color(
    product(grain_contrast, edge_breakup, 0.39),
    rust_color,
    (0.49, 0.185, 0.047)
)

hardware_color = mix_color(
    product(bolt_mask, 0.37),
    zinc,
    (0.19, 0.19, 0.167)
)

hardware_color = mix_color(rust, hardware_color, rust_color)

hardware_color = darken(
    hardware_color,
    sub(1.0, product(galv_mask, washer_contact, 0.48))
)

hardware_color = mix_color(
    product(
        hardware_mask,
        salt_crystal,
        smooth(wash, 0.44, 0.67),
        0.35
    ),
    hardware_color,
    salt_color
)


# ---------------------------------------------------------------------------
# Spun steel, heat tint and rain-hood patina
# ---------------------------------------------------------------------------

steel_color = mix_color(
    total(
        mul(0.53, medium_contrast),
        mul(0.30, macro_contrast),
        mul(0.17, grain)
    ),
    (0.118, 0.144, 0.154),
    (0.393, 0.43, 0.434),
    "Weathered spun steel"
)

heat_position = total(
    depth,
    mul(22.0, sub(macro, 0.5)),
    mul(7.0, sub(medium, 0.5))
)

socket_heat = smooth(radius, 57.0, 30.0)

bronze = product(
    interval(heat_position, 54.0, 87.0, 12.0),
    add(0.23, mul(0.77, socket_heat)),
    0.84
)

temper_blue = product(
    smooth(heat_position, 72.0, 97.0),
    add(0.20, mul(0.80, socket_heat)),
    0.85
)

steel_color = mix_color(
    bronze,
    steel_color,
    (0.32, 0.195, 0.082)
)

steel_color = mix_color(
    temper_blue,
    steel_color,
    (0.078, 0.123, 0.184),
    "Brown to blue socket heat tint"
)

hood_deposit = product(
    hood_mask,
    smooth(radius, 47.0, 71.0),
    smooth(
        total(mul(0.48, wash), mul(0.52, medium)),
        0.455, 0.633
    )
)

hood_pitting = product(
    hood_mask,
    smooth(radius, 62.0, 71.0),
    smooth(corrosion_field, 0.50, 0.63),
    0.51
)

steel_color = mix_color(
    hood_pitting,
    steel_color,
    (0.245, 0.088, 0.032)
)

steel_color = mix_color(
    mul(hood_deposit, 0.42),
    steel_color,
    salt_color
)

rim_polish = product(
    smooth(radius, 67.0, 71.5),
    hood_mask,
    smooth(medium, 0.33, 0.63)
)

steel_color = mix_color(
    mul(rim_polish, 0.46),
    steel_color,
    (0.52, 0.535, 0.505)
)

steel_color = mix_color(
    mul(housing_salt, 0.79),
    steel_color,
    salt_color
)


# ---------------------------------------------------------------------------
# Ceramic, gland, rubber and screw cap
# ---------------------------------------------------------------------------

porcelain = mix_color(
    macro_contrast,
    (0.515, 0.529, 0.48),
    (0.815, 0.833, 0.773),
    "Aged glazed porcelain"
)

ceramic_grime = product(
    add(0.24, mul(0.76, medium_contrast)),
    maximum(
        line(depth, 106.0, 1.2, 3.4),
        line(depth, 117.0, 1.0, 3.2)
    )
)

porcelain = mix_color(
    mul(ceramic_grime, 0.55),
    porcelain,
    (0.211, 0.175, 0.111)
)

porcelain = mix_color(
    product(
        smooth(depth, 117.0, 125.0),
        smooth(radius, 29.0, 24.0),
        0.42
    ),
    porcelain,
    (0.312, 0.22, 0.109)
)

porcelain = mix_color(
    mul(housing_salt, 0.69),
    porcelain,
    salt_color
)

rubber_color = mix_color(
    add(mul(macro_contrast, 0.68), mul(grain_contrast, 0.32)),
    (0.007, 0.010, 0.012),
    (0.045, 0.052, 0.051),
    "Chalked marine cable"
)

rubber_color = mix_color(
    product(
        smooth(wash, 0.45, 0.67),
        smooth(medium, 0.38, 0.66),
        0.32
    ),
    rubber_color,
    (0.127, 0.139, 0.132)
)

rubber_color = mix_color(
    mul(tie_mask, 0.70),
    rubber_color,
    (0.013, 0.016, 0.018)
)

gland_color = mix_color(
    medium_contrast,
    (0.055, 0.074, 0.077),
    (0.214, 0.231, 0.218)
)

gland_color = mix_color(
    mul(salt_crystal, 0.24),
    gland_color,
    salt_color
)

thread_phase = add(mul(depth, TAU / 6.35), angle)
thread_wave = add(0.5, mul(0.5, cosine(thread_phase)))
thread_zone = interval(depth, 122.5, 141.5, 0.8)
thread_height = mul(thread_wave, thread_zone)

nickel_color = mix_color(
    add(mul(0.55, medium_contrast), mul(0.45, macro_contrast)),
    (0.215, 0.196, 0.154),
    (0.625, 0.594, 0.505),
    "Salt-aged nickel cap"
)

nickel_color = mix_color(
    product(thread_zone, sub(1.0, thread_wave), 0.72),
    nickel_color,
    (0.064, 0.056, 0.043)
)

nickel_color = mix_color(
    product(thread_zone, smooth(thread_wave, 0.65, 0.98), 0.43),
    nickel_color,
    (0.727, 0.695, 0.593)
)

nickel_color = mix_color(
    product(salt_crystal, 0.30),
    nickel_color,
    salt_color
)


# ---------------------------------------------------------------------------
# Baked optical illusion for the closed, opaque glass envelope
# ---------------------------------------------------------------------------

# Three overlapping azimuthal impressions place the burner behind the
# optically brighter side walls. The angular coordinate is continuous
# through the wall transitions. All optical details are colour only.

sector_phase = mul(add(angle, 0.213), 3.0)

wrapped = sub(
    operation(
        'FRACT',
        add(mul(sector_phase, 1.0 / TAU), 0.5)
    ),
    0.5
)

azimuth = mul(wrapped, TAU / 3.0)
rim_coordinate = absolute(sine(mul(azimuth, 1.5)))

projected_radius = add(13.6, mul(0.84, radius))

optical_warp = total(
    mul(sub(macro, 0.5), 0.53),
    mul(sine(add(mul(depth, 0.026), angle)), 0.15)
)

px = add(mul(sine(azimuth), projected_radius), optical_warp)
ax = absolute(px)
pz = add(depth, mul(sub(wash, 0.5), 0.53))

geometry = shader_node("ShaderNodeNewGeometry")
normal_split = shader_node(
    "ShaderNodeSeparateXYZ", (geometry.outputs["Normal"],)
)
feed(normal_split.inputs[0], geometry.outputs["Normal"])
vertical_normal = absolute(normal_split.outputs["Z"])

shoulder_reflection = interval(depth, 171.0, 224.0, 25.0)
base_reflection = interval(depth, 343.0, 401.0, 22.0)
neck_shadow = smooth(depth, 213.0, 145.0)

sky_variation = add(
    0.5,
    mul(0.5, sine(add(mul(angle, 2.0), 0.71)))
)

wall_rim = smooth(rim_coordinate, 0.47, 0.985)
rim_core = smooth(rim_coordinate, 0.78, 0.997)

# Darker far wall, subtle marine horizon and reflected overcast sky.

wall_value = clamp(total(
    0.11,
    mul(0.23, wash),
    mul(0.23, sky_variation),
    mul(0.32, wall_rim),
    mul(0.10, base_reflection)
))

far_wall = mix_color(
    wall_value,
    (0.073, 0.117, 0.143),
    (0.357, 0.472, 0.521),
    "Cool far wall of the glass envelope"
)

horizon_depth = total(
    274.0,
    mul(12.0, sine(add(angle, 0.35))),
    mul(9.0, wall_rim),
    mul(4.0, sub(macro, 0.5))
)

horizon = smooth(sub(pz, horizon_depth), -18.0, 16.0)

far_wall = mix_color(
    mul(horizon, 0.24),
    far_wall,
    (0.066, 0.111, 0.132)
)

far_wall = mix_color(
    mul(neck_shadow, 0.68),
    far_wall,
    (0.046, 0.071, 0.081)
)

far_wall = mix_color(
    product(
        shoulder_reflection,
        smooth(vertical_normal, 0.29, 0.79),
        0.28
    ),
    far_wall,
    (0.327, 0.408, 0.448)
)

# Large, very soft shadow from the carrier and discharge tube.

carrier_shadow = product(
    smooth(absolute(sub(px, 2.3)), 46.0, 10.0),
    interval(pz, 185.0, 351.0, 28.0),
    0.43
)

optical = mix_color(
    carrier_shadow,
    far_wall,
    (0.043, 0.066, 0.077)
)

# Refracted glass stem and two feed-throughs beneath the cap.

stem_width = add(
    5.7,
    mul(3.9, smooth(pz, 154.0, 183.0))
)

stem = product(
    smooth(sub(ax, stem_width), 2.8, -1.4),
    interval(pz, 149.0, 184.0, 3.4)
)

optical = mix_color(
    mul(stem, 0.59),
    optical,
    (0.354, 0.439, 0.451)
)

stem_glint = product(
    line(ax, stem_width, 0.77, 0.85),
    interval(pz, 154.0, 183.0, 2.2)
)

optical = mix_color(
    mul(stem_glint, 0.56),
    optical,
    (0.665, 0.733, 0.721)
)

feedthrough = product(
    line(ax, 3.0, 0.71, 0.61),
    interval(pz, 149.0, 179.0, 1.2)
)

optical = mix_color(
    mul(feedthrough, 0.90),
    optical,
    (0.044, 0.052, 0.049)
)


# ---------------------------------------------------------------------------
# Fine steel carrier rods and their lead wires
# ---------------------------------------------------------------------------

rod_left = add(-21.8, mul(sub(pz, 264.0), -0.002))
rod_right = add(23.1, mul(sub(pz, 264.0), 0.003))

left_distance = absolute(sub(px, rod_left))
right_distance = absolute(sub(px, rod_right))

left_length = interval(pz, 187.0, 344.0, 1.0)
right_length = interval(pz, 193.0, 340.0, 1.0)

rod_shadow = maximum(
    mul(smooth(left_distance, 3.2, 0.95), left_length),
    mul(smooth(right_distance, 3.2, 0.95), right_length)
)

optical = mix_color(
    mul(rod_shadow, 0.43),
    optical,
    (0.021, 0.033, 0.040)
)

rod_core = maximum(
    mul(smooth(left_distance, 1.48, 0.50), left_length),
    mul(smooth(right_distance, 1.48, 0.50), right_length)
)

rod_metal = mix_color(
    add(0.24, mul(0.55, medium)),
    (0.039, 0.045, 0.042),
    (0.152, 0.169, 0.164)
)

optical = mix_color(
    mul(rod_core, 0.97),
    optical,
    rod_metal
)

rod_glint = maximum(
    product(
        line(px, add(rod_left, 0.56), 0.24, 0.43),
        left_length
    ),
    product(
        line(px, add(rod_right, 0.56), 0.24, 0.43),
        right_length
    )
)

optical = mix_color(
    mul(rod_glint, 0.86),
    optical,
    (0.59, 0.632, 0.599)
)

lead_left_position = sub(3.1, mul(sub(pz, 162.0), 0.98))
lead_right_position = add(3.1, mul(sub(pz, 170.0), 0.85))

lead_left = product(
    line(px, lead_left_position, 0.64, 0.54),
    interval(pz, 162.0, 187.5, 1.0)
)

lead_right = product(
    line(px, lead_right_position, 0.56, 0.55),
    interval(pz, 170.0, 193.7, 1.0)
)

lead_top = product(
    line(
        px,
        add(-4.5, mul(sub(pz, 174.0), 0.116)),
        0.60, 0.57
    ),
    interval(pz, 174.0, 213.0, 0.8)
)

lead_bottom = product(
    line(px, mul(sub(pz, 322.0), -1.0), 0.65, 0.60),
    interval(pz, 322.0, 344.0, 0.9)
)

lead_mask = strongest(lead_left, lead_right, lead_top, lead_bottom)

optical = mix_color(
    mul(lead_mask, 0.93),
    optical,
    (0.047, 0.056, 0.051)
)

# Short crimped cross straps have different widths and heights.

top_cross = product(
    line(pz, add(194.5, mul(px, 0.028)), 1.20, 0.67),
    interval(px, -22.9, 24.4, 0.80)
)

bottom_cross = product(
    line(pz, sub(337.5, mul(px, 0.017)), 1.53, 0.68),
    interval(px, -23.1, 24.3, 0.80)
)

cross_straps = maximum(top_cross, bottom_cross)

optical = mix_color(
    mul(cross_straps, 0.94),
    optical,
    (0.118, 0.131, 0.119)
)

strap_glint = maximum(
    product(
        line(pz, add(193.7, mul(px, 0.028)), 0.28, 0.45),
        interval(px, -22.6, 24.1, 0.8)
    ),
    product(
        line(pz, sub(336.5, mul(px, 0.017)), 0.32, 0.45),
        interval(px, -22.8, 24.1, 0.8)
    )
)

optical = mix_color(
    mul(strap_glint, 0.79),
    optical,
    (0.55, 0.583, 0.535)
)

crimp = product(
    maximum(
        line(px, rod_left, 2.0, 0.70),
        line(px, rod_right, 2.0, 0.70)
    ),
    maximum(
        line(pz, 194.5, 2.75, 0.65),
        line(pz, 337.5, 2.9, 0.65)
    )
)

optical = mix_color(
    mul(crimp, 0.80),
    optical,
    (0.30, 0.304, 0.252)
)

# Bowed spring plates retaining the carrier against the envelope.

spring_offset = mul(0.047, square(sub(pz, 337.5)))

spring_plate = product(
    line(ax, sub(30.6, spring_offset), 1.46, 0.64),
    interval(pz, 325.0, 350.0, 1.0)
)

upper_spring = product(
    line(
        ax,
        add(22.3, mul(sub(pz, 189.0), 0.77)),
        1.08, 0.65
    ),
    interval(pz, 189.0, 200.0, 1.0)
)

optical = mix_color(
    mul(maximum(spring_plate, upper_spring), 0.87),
    optical,
    (0.267, 0.284, 0.255)
)

spring_glint = product(
    line(ax, sub(31.5, spring_offset), 0.28, 0.48),
    interval(pz, 325.0, 350.0, 1.0)
)

optical = mix_color(
    mul(spring_glint, 0.71),
    optical,
    (0.623, 0.643, 0.577)
)


# ---------------------------------------------------------------------------
# Quartz metal-halide discharge tube
# ---------------------------------------------------------------------------

# The painted assembly is 110 mm end to end, with a 22 mm quartz barrel.
# Its longitudinal shading and refracted back edge are separate fields.

tube_axis = sub(pz, 267.5)
tube_axial = absolute(tube_axis)

tube_end = maximum(0.0, sub(tube_axial, 34.8))
tube_distance = root(add(square(px), square(tube_end)))

tube_mask = smooth(tube_distance, 11.65, 10.15)
tube_center = smooth(ax, 10.9, 0.0)

tube_back_shadow = product(
    smooth(absolute(sub(px, 1.4)), 15.0, 9.5),
    interval(tube_axial, 0.0, 46.8, 4.0)
)

optical = mix_color(
    mul(tube_back_shadow, 0.32),
    optical,
    (0.041, 0.064, 0.069)
)

tube_color = mix_color(
    tube_center,
    (0.413, 0.493, 0.493),
    (0.177, 0.237, 0.246),
    "Refracting quartz burner"
)

tube_color = mix_color(
    product(
        smooth(px, -10.0, 9.0),
        smooth(tube_axial, 48.0, 35.0),
        0.25
    ),
    tube_color,
    (0.404, 0.465, 0.454)
)

quartz_rim = line(tube_distance, 9.1, 0.77, 0.87)

tube_color = mix_color(
    mul(quartz_rim, 0.71),
    tube_color,
    (0.667, 0.732, 0.691)
)

quartz_glint = product(
    line(px, -5.9, 0.76, 0.82),
    smooth(tube_axial, 43.0, 29.0)
)

tube_color = mix_color(
    mul(quartz_glint, 0.61),
    tube_color,
    (0.671, 0.721, 0.699)
)

quartz_shadow = product(
    line(px, 6.4, 0.98, 0.85),
    smooth(tube_axial, 43.0, 31.0)
)

tube_color = mix_color(
    mul(quartz_shadow, 0.47),
    tube_color,
    (0.079, 0.112, 0.110)
)

clouding = product(
    smooth(tube_axial, 18.0, 43.0),
    add(0.25, mul(0.75, macro_contrast)),
    0.63
)

tube_color = mix_color(
    clouding,
    tube_color,
    (0.576, 0.586, 0.505)
)

optical = mix_color(
    mul(tube_mask, 0.97),
    optical,
    tube_color
)

# Pinched whitish ends, individual crimp collars and electrode tips.

white_ends = product(
    interval(tube_axial, 41.0, 55.0, 1.05),
    line(px, 0.0, 5.9, 0.91)
)

end_color = mix_color(
    medium_contrast,
    (0.474, 0.481, 0.407),
    (0.814, 0.814, 0.714)
)

end_color = mix_color(
    mul(line(px, -2.9, 0.8, 0.85), 0.32),
    end_color,
    (0.88, 0.87, 0.761)
)

optical = mix_color(
    mul(white_ends, 0.98),
    optical,
    end_color
)

electrode = product(
    interval(tube_axial, 29.0, 47.0, 0.9),
    line(px, 0.0, 0.76, 0.52)
)

optical = mix_color(
    mul(electrode, 0.94),
    optical,
    (0.081, 0.074, 0.058)
)

electrode_tip = product(
    line(tube_axial, 29.6, 1.56, 0.68),
    line(px, 0.0, 1.85, 0.56)
)

optical = mix_color(
    mul(electrode_tip, 0.96),
    optical,
    (0.048, 0.050, 0.043)
)

electrode_halo = product(
    line(tube_axial, 31.5, 4.5, 3.6),
    line(px, 0.0, 3.1, 2.8),
    0.22
)

optical = mix_color(
    electrode_halo,
    optical,
    (0.112, 0.092, 0.056)
)

contact = product(
    line(tube_axial, 53.1, 1.58, 0.65),
    line(px, 0.0, 6.32, 0.70)
)

optical = mix_color(
    mul(contact, 0.96),
    optical,
    (0.172, 0.167, 0.129)
)

contact_glint = product(
    line(tube_axial, 52.1, 0.31, 0.43),
    line(px, 0.0, 5.95, 0.65)
)

optical = mix_color(
    mul(contact_glint, 0.73),
    optical,
    (0.571, 0.561, 0.461)
)

contact_wire = product(
    interval(tube_axial, 54.0, 72.5, 0.8),
    line(px, 0.0, 0.63, 0.56)
)

optical = mix_color(
    mul(contact_wire, 0.91),
    optical,
    (0.073, 0.079, 0.066)
)


# ---------------------------------------------------------------------------
# Front glass wall, soft refraction and reflected sky
# ---------------------------------------------------------------------------

glass_film = clamp(total(
    0.036,
    mul(0.106, wall_rim),
    mul(0.028, macro),
    mul(0.040, shoulder_reflection),
    mul(0.035, base_reflection)
))

glass_color = mix_color(
    glass_film,
    optical,
    (0.570, 0.682, 0.724)
)

# Broad dark secondary refraction sits inside the bright outer edge.

refraction_band = product(
    line(rim_coordinate, 0.727, 0.055, 0.138),
    interval(depth, 171.0, 394.0, 25.0),
    add(0.19, mul(0.16, sky_variation))
)

glass_color = mix_color(
    refraction_band,
    glass_color,
    (0.054, 0.091, 0.117)
)

edge_light = product(
    rim_core,
    add(0.40, mul(0.19, sky_variation))
)

glass_color = mix_color(
    edge_light,
    glass_color,
    (0.596, 0.719, 0.773)
)

# Narrow reflected strips sit on a much wider, soft sky reflection.

highlight_position = total(
    azimuth,
    mul(0.032, sine(mul(depth, 0.022))),
    mul(0.014, sub(wash, 0.5))
)

wide_reflection = product(
    line(highlight_position, -0.510, 0.092, 0.15),
    interval(depth, 179.0, 372.0, 42.0),
    add(0.095, mul(0.095, sky_variation))
)

glass_color = mix_color(
    wide_reflection,
    glass_color,
    (0.628, 0.739, 0.792)
)

highlight = product(
    line(highlight_position, -0.561, 0.014, 0.035),
    interval(depth, 190.0, 354.0, 38.0),
    add(0.21, mul(0.21, sky_variation))
)

glass_color = mix_color(
    highlight,
    glass_color,
    (0.865, 0.922, 0.940)
)

secondary_highlight = product(
    line(highlight_position, 0.746, 0.018, 0.043),
    interval(depth, 222.0, 365.0, 32.0),
    0.23
)

glass_color = mix_color(
    secondary_highlight,
    glass_color,
    (0.718, 0.817, 0.852)
)

# The compound curvature of the shoulder and bottom dome refracts the
# environment back into thin, slightly irregular cool caustics.

shoulder_caustic = product(
    line(
        depth,
        total(
            211.0,
            mul(6.0, sine(add(angle, 0.8))),
            mul(8.0, wall_rim)
        ),
        1.9, 6.1
    ),
    smooth(vertical_normal, 0.21, 0.73),
    0.25
)

glass_color = mix_color(
    shoulder_caustic,
    glass_color,
    (0.655, 0.754, 0.781)
)

dome_band = product(
    smooth(vertical_normal, 0.38, 0.86),
    interval(depth, 344.0, 407.0, 14.0),
    0.36
)

glass_color = mix_color(
    dome_band,
    glass_color,
    (0.337, 0.484, 0.544)
)

lower_caustic = product(
    line(
        depth,
        total(
            397.5,
            mul(2.8, sine(mul(angle, 2.0))),
            mul(0.8, sub(macro, 0.5))
        ),
        1.16, 3.5
    ),
    0.48
)

glass_color = mix_color(
    lower_caustic,
    glass_color,
    (0.731, 0.824, 0.835)
)

seal_shadow = product(
    line(depth, 406.8, 1.15, 2.0),
    0.42
)

glass_color = mix_color(
    seal_shadow,
    glass_color,
    (0.067, 0.128, 0.163)
)

glass_color = mix_color(
    smooth(depth, 407.0, 414.7),
    glass_color,
    (0.473, 0.591, 0.625)
)

# Patchy salt film, individual gravity runs and crust at the cap joint.

salt_underfilm = product(
    glass_salt_zone,
    smooth(broad_runs, 0.35, 0.61),
    0.19
)

glass_color = mix_color(
    salt_underfilm,
    glass_color,
    (0.388, 0.429, 0.388)
)

glass_color = mix_color(
    mul(glass_salt, 0.82),
    glass_color,
    salt_color,
    "Salt runs on the neck and shoulder"
)

glass_color = mix_color(
    product(salt_runnel, salt_crystal, 0.49),
    glass_color,
    (0.812, 0.827, 0.744)
)


# ---------------------------------------------------------------------------
# Combine all finishes into the four baked surface channels
# ---------------------------------------------------------------------------

base_color = hardware_color
base_color = mix_color(housing_mask, base_color, steel_color)
base_color = mix_color(ceramic_mask, base_color, porcelain)
base_color = mix_color(cable_mask, base_color, rubber_color)
base_color = mix_color(gland_mask, base_color, gland_color)
base_color = mix_color(nickel_mask, base_color, nickel_color)
remap_wall = clamp(add(mul(0.55, macro), mul(0.45, sub(1.0, smooth(depth, 180.0, 330.0)))))
wall_salt = mul(glass_salt, sub(1.0, smooth(depth, 205.0, 262.0)))
far_wall = mix_color(remap_wall, (0.120, 0.155, 0.168, 1.0), (0.205, 0.245, 0.255, 1.0), "Far wall of the envelope")
far_wall = mix_color(mul(wall_salt, 0.75), far_wall, (0.560, 0.570, 0.540, 1.0), "Dried salt on the shoulder")
quartz_ends = maximum(smooth(depth, 299.0, 308.0), sub(1.0, smooth(depth, 210.0, 221.0)))
quartz_color = mix_color(quartz_ends, (0.215, 0.250, 0.255, 1.0), (0.560, 0.550, 0.510, 1.0), "White-coated tube ends")
quartz_color = mix_color(mul(0.35, medium), quartz_color, (0.120, 0.125, 0.125, 1.0), "Grey bloom inside the tube")
base_color = mix_color(glass_mask, base_color, far_wall)
base_color = mix_color(quartz_mask, base_color, quartz_color)
base_color = mix_color(wire_mask, base_color, (0.420, 0.405, 0.375, 1.0))
base_color = darken(base_color, shade)

metallic = mix_number(rust, 0.84, 0.08)
metallic = mix_number(housing_mask, metallic, 0.85)
metallic = mix_number(ceramic_mask, metallic, 0.0)
metallic = mix_number(cable_mask, metallic, 0.0)
metallic = mix_number(gland_mask, metallic, 0.57)
metallic = mix_number(nickel_mask, metallic, 0.91)
metallic = mix_number(glass_mask, metallic, 0.0)
metallic = mix_number(quartz_mask, metallic, 0.0)
metallic = mix_number(wire_mask, metallic, 0.85)

metallic = mul(
    metallic,
    sub(
        1.0,
        clamp(total(
            product(housing_mask, housing_salt, 0.91),
            product(hood_mask, hood_deposit, 0.48),
            mul(hood_pitting, 0.82)
        ))
    )
)

hardware_roughness = clamp(total(
    0.345,
    mul(macro_contrast, 0.159),
    mul(grain, 0.115),
    mul(rust, 0.23)
))

steel_roughness = clamp(total(
    0.238,
    mul(medium_contrast, 0.15),
    mul(grain, 0.072),
    mul(housing_salt, 0.22),
    mul(hood_deposit, 0.11),
    mul(hood_pitting, 0.18)
))

steel_roughness = mix_number(
    mul(rim_polish, 0.72),
    steel_roughness,
    0.19
)

ceramic_roughness = total(
    0.115,
    mul(medium, 0.098),
    mul(housing_salt, 0.21),
    mul(ceramic_grime, 0.165)
)

rubber_roughness = total(
    0.44,
    mul(macro_contrast, 0.166),
    mul(grain, 0.101)
)

glass_roughness = total(
    0.050,
    mul(0.036, macro),
    mul(0.023, fine),
    mul(0.29, glass_salt),
    mul(0.072, salt_underfilm)
)

roughness = hardware_roughness
roughness = mix_number(housing_mask, roughness, steel_roughness)
roughness = mix_number(ceramic_mask, roughness, ceramic_roughness)
roughness = mix_number(cable_mask, roughness, rubber_roughness)
roughness = mix_number(
    gland_mask, roughness, add(0.32, mul(medium, 0.18))
)
roughness = mix_number(
    nickel_mask, roughness, add(0.175, mul(medium, 0.16))
)
roughness = mix_number(glass_mask, roughness, glass_roughness)
roughness = mix_number(quartz_mask, roughness, 0.14)
roughness = mix_number(wire_mask, roughness, 0.33)

# Microrelief is restricted to surface wear. The apparent burner and
# reflected environment are excluded from the normal channel.

metal_grain = total(
    mul(0.24, grain),
    mul(0.11, fine),
    mul(0.15, medium),
    mul(0.10, cell_variation)
)

micro_height = mul(
    metal_grain,
    maximum(hardware_mask, housing_mask)
)

micro_height = total(
    micro_height,
    product(rust, medium, 0.71),
    product(hood_pitting, grain, 0.53),
    product(housing_salt, maximum(housing_mask, ceramic_mask), 0.54),
    product(cable_mask, grain, 0.14),
    product(ceramic_mask, fine, 0.021),
    product(nickel_mask, grain, 0.075),
    product(glass_mask, glass_salt, 0.34)
)

micro_bump = shader_node(
    "ShaderNodeBump",
    (micro_height,),
    "Fine corrosion and salt relief"
)

micro_bump.inputs["Strength"].default_value = 0.63
micro_bump.inputs["Distance"].default_value = 0.00025
feed(micro_bump.inputs["Height"], micro_height)

thread_bump_height = mul(nickel_mask, thread_height)

thread_bump = shader_node(
    "ShaderNodeBump",
    (thread_bump_height, micro_bump.outputs["Normal"]),
    "Rolled nickel thread"
)

thread_bump.inputs["Strength"].default_value = 0.91
thread_bump.inputs["Distance"].default_value = 0.00155

feed(thread_bump.inputs["Height"], thread_bump_height)
feed(thread_bump.inputs["Normal"], micro_bump.outputs["Normal"])

principled = shader_node(
    "ShaderNodeBsdfPrincipled",
    (base_color, metallic, roughness, thread_bump.outputs["Normal"]),
    "Single opaque HDRP bake surface"
)

feed(principled.inputs["Base Color"], base_color)
feed(principled.inputs["Metallic"], metallic)
feed(principled.inputs["Roughness"], roughness)
feed(principled.inputs["Normal"], thread_bump.outputs["Normal"])

output = shader_node(
    "ShaderNodeOutputMaterial",
    (principled.outputs["BSDF"],)
)

feed(output.inputs["Surface"], principled.outputs["BSDF"])


# ---------------------------------------------------------------------------
# Final assembly and mesh validation
# ---------------------------------------------------------------------------

lamp = body.finish("SquidLamp", material)
moving_glass = bulb.finish("Move_Glass", material, pivot_depth=240.0)

moving_glass.parent = lamp
moving_glass.matrix_parent_inverse.identity()
moving_glass.location = (0.0, 0.0, -0.240)


def triangle_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


total_triangles = triangle_count(lamp) + triangle_count(moving_glass)

if total_triangles > 5000:
    raise RuntimeError(
        "SquidLamp exceeds the triangle budget: "
        + str(total_triangles)
    )

for assembly in (body, bulb):
    for point in assembly.points:
        if (
            abs(point.x) > 130.0001
            or abs(point.y) > 130.0001
            or point.z < -50.0001
            or point.z > 420.0001
        ):
            raise RuntimeError("SquidLamp exceeds its dimensional envelope.")

# Check the unobstructed pipe envelope along all stationary mesh edges.

for edge in lamp.data.edges:
    a = lamp.data.vertices[edge.vertices[0]].co
    b = lamp.data.vertices[edge.vertices[1]].co

    ay, az = a.y, a.z
    dy, dz = b.y - ay, b.z - az
    denominator = dy * dy + dz * dz

    if denominator > 1.0e-18:
        t = max(0.0, min(1.0, -(ay * dy + az * dz) / denominator))
    else:
        t = 0.0

    distance_squared = (ay + t * dy) ** 2 + (az + t * dz) ** 2

    if distance_squared < 0.029999 ** 2:
        raise RuntimeError("Geometry intrudes into the carrying-pipe bore.")

lamp["triangle_count"] = total_triangles
lamp["bore_diameter_m"] = 0.060
lamp["glass_pivot_z_m"] = -0.240
lamp["glass_tip_z_m"] = -0.415

bpy.context.view_layer.update()
