import bpy
import bmesh
import mathutils
import math
import random

random.seed(371942)

# ------------------------------------------------------------
# BaitTray
# All construction dimensions below are in millimetres.
# The finished mesh uses metres, with its origin on the deck.
# ------------------------------------------------------------

Vector = mathutils.Vector
pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt

bm = bmesh.new()
vertex_data = {}

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

# The common corner centres keep the wall section consistent
# through the rounded corners and rolled upper lip.
CX = 177.4
CY = 137.4
CORNER_SEGMENTS = 7

# Tangent, outward direction, half straight length, centre offset.
frames = [
    ( X, -Y, CX, CY),
    ( Y,  X, CY, CX),
    (-X,  Y, CX, CY),
    (-Y, -X, CY, CX),
]


def vertex(p, normal, wear=0.0, dirt=0.0, inside=0.0):
    v = bm.verts.new(Vector(p) * 0.001)
    n = Vector(normal)
    if n.length_squared > 0.0000001:
        n.normalize()
    vertex_data[v] = (
        tuple(n),
        float(wear),
        float(dirt),
        float(inside),
    )
    return v


def face(seq):
    return bm.faces.new(list(seq))


def bridge_chains(a, b):
    # Join two corresponding open chains, including rings with
    # additional vertices at the boundaries of moulded panels.
    na = len(a) - 1
    nb = len(b) - 1
    i = 0
    j = 0
    while i < na or j < nb:
        if i == na:
            face((a[i], b[j], b[j + 1]))
            j += 1
        elif j == nb:
            face((a[i], a[i + 1], b[j]))
            i += 1
        else:
            ta = (i + 1) * nb
            tb = (j + 1) * na
            if ta == tb:
                face((a[i], a[i + 1], b[j + 1], b[j]))
                i += 1
                j += 1
            elif ta < tb:
                face((a[i], a[i + 1], b[j]))
                i += 1
            else:
                face((a[i], b[j + 1], b[j]))
                j += 1


def bridge_cycles(a, b):
    assert len(a) == len(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]))


def side_splits(side, split):
    length = frames[side][2]
    if split == "outer":
        if side % 2 == 0:
            return [-length, -116.0, -58.0, 0.0,
                    58.0, 116.0, length]
        return [-length, -81.0, 81.0, length]
    if split == "inner" and side % 2 == 1:
        return [-length, -81.0, 81.0, length]
    return [-length, length]


def perimeter(radius, height, radial_normal, z_normal,
              wear, dirt, inside, split=None):
    sides = []
    arcs = []

    for s, (u, n, length, offset) in enumerate(frames):
        chain = []
        for t in side_splits(s, split):
            p = n * (offset + radius) + u * t + Z * height
            normal = n * radial_normal + Z * z_normal
            chain.append(vertex(p, normal, wear, dirt, inside))
        sides.append(chain)

    for s, (u, n, length, offset) in enumerate(frames):
        corner = n * offset + u * length
        arc = [sides[s][-1]]
        for j in range(1, CORNER_SEGMENTS):
            angle = (pi * 0.5) * j / CORNER_SEGMENTS
            direction = n * cos(angle) + u * sin(angle)
            p = corner + direction * radius + Z * height
            normal = direction * radial_normal + Z * z_normal
            arc.append(vertex(p, normal, wear, dirt, inside))
        arc.append(sides[(s + 1) % 4][0])
        arcs.append(arc)

    return {"sides": sides, "arcs": arcs}


def join_perimeters(a, b, straight=True):
    for s in range(4):
        bridge_chains(a["arcs"][s], b["arcs"][s])
        if straight:
            bridge_chains(a["sides"][s], b["sides"][s])


def profile(rows):
    rings = [perimeter(*row) for row in rows]
    for a, b in zip(rings[:-1], rings[1:]):
        join_perimeters(a, b)
    return rings


# ------------------------------------------------------------
# Underside, integral stacking foot and lower protective bead.
# Each profile entry carries a normal and three material masks.
# ------------------------------------------------------------

lower = profile([
    ( 9.00, 13.50,  0.00, -1.00, 0.08, 0.42, 0.0),
    (11.00, 12.80, -0.72, -0.69, 0.14, 0.72, 0.0),
    (12.00, 11.00, -1.00,  0.00, 0.18, 0.70, 0.0),
    (12.00,  2.00, -1.00,  0.00, 0.38, 0.65, 0.0),
    (13.70,  0.00, -0.34, -0.94, 0.94, 0.43, 0.0),
    (18.70,  0.00,  0.34, -0.94, 1.00, 0.31, 0.0),
    (20.30,  1.60,  1.00,  0.00, 0.90, 0.25, 0.0),
    (20.30,  7.80,  1.00,  0.00, 0.40, 0.46, 0.0),
    (23.95, 12.00,  0.83, -0.56, 0.72, 0.20, 0.0),
    (24.60, 14.00,  1.00,  0.00, 0.82, 0.12, 0.0),
    (24.60, 16.00,  1.00,  0.00, 0.43, 0.20, 0.0, "outer"),
])

# A shallow undercut separates the rolled grip bead from the
# reinforced wall below it. The crown reaches exactly 90 mm.
upper = profile([
    (24.60, 76.00,  1.00,  0.00, 0.44, 0.18, 0.00, "outer"),
    (24.60, 77.00,  0.94,  0.34, 0.62, 0.18, 0.00),
    (24.10, 77.60,  0.45,  0.89, 0.46, 0.36, 0.00),
    (22.20, 78.10,  0.58,  0.81, 0.12, 0.85, 0.00),
    (22.20, 79.40,  0.66, -0.75, 0.14, 0.75, 0.00),
    (23.90, 80.40,  0.73, -0.68, 0.39, 0.34, 0.00),
    (24.60, 81.40,  1.00,  0.00, 0.61, 0.15, 0.00),
    (24.60, 85.40,  1.00,  0.00, 0.79, 0.08, 0.00),
    (24.00, 87.70,  0.866, 0.50, 0.97, 0.05, 0.00),
    (22.30, 89.40,  0.50,  0.866,1.00, 0.05, 0.00),
    (20.00, 90.00,  0.00,  1.00, 0.91, 0.08, 0.05),
    ( 9.10, 90.00,  0.00,  1.00, 0.82, 0.09, 0.24),
    ( 6.85, 89.40, -0.50,  0.866,0.97, 0.06, 0.46),
    ( 5.20, 87.70, -0.866, 0.50, 0.87, 0.08, 0.70),
    ( 4.60, 85.50, -1.00,  0.00, 0.66, 0.12, 0.92),
    ( 4.60, 76.00, -1.00,  0.00, 0.26, 0.20, 1.00, "inner"),
])

inside_lower = profile([
    (4.60, 36.000, -1.000, 0.000, 0.14, 0.33, 1.0, "inner"),
    (4.60, 22.800, -1.000, 0.000, 0.17, 0.83, 1.0),
    (4.366,22.234, -0.707, 0.707, 0.21, 0.94, 1.0),
    (3.80, 22.000,  0.000, 1.000, 0.14, 0.89, 1.0),
])

outer_bottom = lower[-1]
outer_top = upper[0]
inner_bottom = inside_lower[0]
inner_top = upper[-1]

join_perimeters(outer_bottom, outer_top, straight=False)
join_perimeters(inner_bottom, inner_top, straight=False)

# ------------------------------------------------------------
# Rounded rectangular patches and their surrounding flat lands.
# The ordering is bottom left, bottom right, top right, top left.
# ------------------------------------------------------------

def frame_to_round(quad, rounded, segments, extras=None):
    extras = extras or {}
    group = segments + 1
    assert len(rounded) == 4 * group

    for k in range(4):
        start = k * group
        end = start + segments

        for j in range(start, end):
            face((quad[k], rounded[j], rounded[j + 1]))

        next_start = ((k + 1) % 4) * group
        outer_chain = [quad[k]]
        outer_chain.extend(extras.get(k, []))
        outer_chain.append(quad[(k + 1) % 4])

        bridge_chains(
            outer_chain,
            [rounded[end], rounded[next_start]]
        )


def rounded_patch(side, centre_u, bottom, top,
                  bottom_half_width, top_half_width,
                  radius, depth, segments,
                  normal_front, normal_inward,
                  wear, dirt, inside):
    u, n, length, offset = frames[side]
    base = n * (offset + 24.6 - depth)
    result = []

    centres = [
        (centre_u - bottom_half_width + radius, bottom + radius),
        (centre_u + bottom_half_width - radius, bottom + radius),
        (centre_u + top_half_width - radius, top - radius),
        (centre_u - top_half_width + radius, top - radius),
    ]

    for k, (cu, cv) in enumerate(centres):
        for j in range(segments + 1):
            angle = pi + k * pi * 0.5 + j * pi * 0.5 / segments
            du = cos(angle)
            dv = sin(angle)
            p = base + u * (cu + du * radius) + Z * (cv + dv * radius)
            aperture_direction = -u * du - Z * dv
            normal = n * normal_front + aperture_direction * normal_inward
            result.append(vertex(p, normal, wear, dirt, inside))
    return result


def recessed_panel(side, quad, left, right,
                   bottom=18.7, top=73.7,
                   extras=None, shallow=False):
    centre = 0.5 * (left + right)
    half = 0.5 * (right - left)

    if shallow:
        lower_half = half - 5.8
        upper_half = half - 5.4
        radius = 5.2
        depth = 2.75
    else:
        lower_half = half - 6.2
        upper_half = half - 4.3
        radius = 5.8
        depth = 3.60

    section = [
        # Inset, depth, normal front, normal inward, wear, grime.
        (0.00, 0.00,         1.000, 0.000, 0.55, 0.15),
        (1.15, depth * 0.17, 0.730, 0.683, 0.70, 0.18),
        (3.05, depth * 0.86, 0.760, 0.650, 0.23, 0.54),
        (4.00, depth,        1.000, 0.000, 0.10, 0.34),
    ]

    rings = []
    for inset, d, nf, ni, rub, soil in section:
        rings.append(rounded_patch(
            side, centre,
            bottom + inset, top - inset,
            lower_half - inset, upper_half - inset,
            radius - inset, d, 2, nf, ni,
            rub, soil, 0.0
        ))

    frame_to_round(quad, rings[0], 2, extras)
    for a, b in zip(rings[:-1], rings[1:]):
        bridge_cycles(a, b)
    face(rings[-1])


def handle(side, outside_quad, inside_quad):
    # The clear passage is 128 by 28 mm.
    # Both mouths have a rounded, integral moulded finger edge.
    section = [
        # Enlargement, depth, normal front, normal inward, wear, dirt, inside.
        (2.80,  0.00,  1.000, 0.000, 0.62, 0.14, 0.00),
        (0.82,  0.82,  0.707, 0.707, 0.94, 0.12, 0.05),
        (0.00,  2.80,  0.000, 1.000, 0.77, 0.29, 0.15),
        (0.00, 17.20,  0.000, 1.000, 0.61, 0.42, 0.65),
        (0.82, 19.18, -0.707, 0.707, 0.81, 0.23, 0.90),
        (2.80, 20.00, -1.000, 0.000, 0.54, 0.18, 1.00),
    ]

    rings = []
    for enlargement, depth, nf, ni, rub, soil, interior in section:
        rings.append(rounded_patch(
            side, 0.0,
            42.0 - enlargement,
            70.0 + enlargement,
            64.0 + enlargement,
            64.0 + enlargement,
            12.0 + enlargement,
            depth, 5, nf, ni,
            rub, soil, interior
        ))

    frame_to_round(outside_quad, rings[0], 5)
    for a, b in zip(rings[:-1], rings[1:]):
        bridge_cycles(a, b)
    frame_to_round(inside_quad, rings[-1], 5)


# The recessed panels leave full-height, full-thickness ribs
# between them. The end walls carry the through-grips.
for s in range(4):
    ob = outer_bottom["sides"][s]
    ot = outer_top["sides"][s]
    ib = inner_bottom["sides"][s]
    it = inner_top["sides"][s]
    positions = side_splits(s, "outer")

    if s % 2 == 0:
        for k in range(len(positions) - 1):
            quad = [ob[k], ob[k + 1], ot[k + 1], ot[k]]
            recessed_panel(s, quad, positions[k], positions[k + 1])

        bridge_chains(ib, it)

    else:
        u, n, length, offset = frames[s]

        middle_left = vertex(
            n * (offset + 24.6) - u * 81.0 + Z * 36.0,
            n, 0.40, 0.19, 0.0
        )
        middle_right = vertex(
            n * (offset + 24.6) + u * 81.0 + Z * 36.0,
            n, 0.40, 0.19, 0.0
        )

        recessed_panel(
            s, [ob[0], ob[1], ot[1], ot[0]],
            positions[0], positions[1],
            extras={1: [middle_left]}
        )
        recessed_panel(
            s, [ob[2], ob[3], ot[3], ot[2]],
            positions[2], positions[3],
            extras={3: [middle_right]}
        )

        recessed_panel(
            s, [ob[1], ob[2], middle_right, middle_left],
            -81.0, 81.0,
            bottom=18.7, top=33.6, shallow=True
        )

        handle(
            s,
            [middle_left, middle_right, ot[2], ot[1]],
            [ib[1], ib[2], it[2], it[1]]
        )

        face((ib[0], ib[1], it[1], it[0]))
        face((ib[2], ib[3], it[3], it[2]))


# ------------------------------------------------------------
# Flat continuous floor, underside and four true drain bores.
# The usable deck is at z = 22 mm.
# Its rounded boundary contains the full 360 x 280 mm rectangle.
# ------------------------------------------------------------

grid_x = [-175.0, -155.0, 155.0, 175.0]
grid_y = [-135.0, -115.0, 115.0, 135.0]


def floor_grid(boundary, height, top_surface):
    grid = {}
    normal = Z if top_surface else -Z

    for i, x in enumerate(grid_x):
        for j, y in enumerate(grid_y):
            near_edge = i in (0, 3) or j in (0, 3)
            in_corner = i in (0, 3) and j in (0, 3)

            if top_surface:
                grime = 0.19 if near_edge else 0.08
                if in_corner:
                    grime = 0.44
                rub = 0.12
                interior = 1.0
            else:
                grime = 0.42 if near_edge else 0.27
                rub = 0.11
                interior = 0.0

            grid[i, j] = vertex(
                (x, y, height), normal, rub, grime, interior
            )

    for i in range(3):
        for j in range(3):
            if i in (0, 2) and j in (0, 2):
                continue
            face((
                grid[i, j], grid[i + 1, j],
                grid[i + 1, j + 1], grid[i, j + 1]
            ))

    grid_sides = [
        [grid[i, 0] for i in range(4)],
        [grid[3, j] for j in range(4)],
        [grid[i, 3] for i in reversed(range(4))],
        [grid[0, j] for j in reversed(range(4))],
    ]

    for s in range(4):
        bridge_chains(boundary["sides"][s], grid_sides[s])
        corner = grid_sides[s][-1]
        arc = boundary["arcs"][s]
        for j in range(len(arc) - 1):
            face((corner, arc[j], arc[j + 1]))

    return grid


floor_top = floor_grid(inside_lower[-1], 22.0, True)
floor_bottom = floor_grid(lower[0], 13.5, False)


def grid_quad(grid, i, j):
    return [
        grid[i, j],
        grid[i + 1, j],
        grid[i + 1, j + 1],
        grid[i, j + 1],
    ]


def drain_ring(cx, cy, radius, height, inward, vertical,
               rub, grime, interior):
    ring = []
    for j in range(12):
        a = math.radians(195.0 + 30.0 * j)
        d = Vector((cos(a), sin(a), 0.0))
        p = Vector((cx, cy, height)) + d * radius
        ring.append(vertex(
            p, -d * inward + Z * vertical,
            rub, grime, interior
        ))
    return ring


for i in (0, 2):
    for j in (0, 2):
        cx = 0.5 * (grid_x[i] + grid_x[i + 1])
        cy = 0.5 * (grid_y[j] + grid_y[j + 1])

        drain = [
            drain_ring(cx, cy, 4.80, 22.00, 0.000,  1.000, 0.45, 0.56, 1.00),
            drain_ring(cx, cy, 4.06, 21.69, 0.707,  0.707, 0.61, 0.76, 0.94),
            drain_ring(cx, cy, 3.75, 20.95, 1.000,  0.000, 0.31, 0.94, 0.75),
            drain_ring(cx, cy, 3.75, 14.15, 1.000,  0.000, 0.17, 0.92, 0.16),
            drain_ring(cx, cy, 4.40, 13.50, 0.000, -1.000, 0.34, 0.70, 0.00),
        ]

        frame_to_round(grid_quad(floor_top, i, j), drain[0], 2)
        for a, b in zip(drain[:-1], drain[1:]):
            bridge_cycles(a, b)
        frame_to_round(grid_quad(floor_bottom, i, j), drain[-1], 2)


# ------------------------------------------------------------
# Orient the connected shell and preserve analytical shading.
# ------------------------------------------------------------

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()
bm.normal_update()

assert all(e.is_manifold for e in bm.edges), "Open edge in tray shell"

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if bm.calc_volume(signed=True) < 0.0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()

for f in bm.faces:
    f.smooth = True

bm.verts.index_update()
ordered_data = [None] * len(bm.verts)
for v in bm.verts:
    ordered_data[v.index] = vertex_data[v]

mesh = bpy.data.meshes.new("BaitTray")
bm.to_mesh(mesh)
bm.free()
mesh.update()

for attr_index, attr_name in (
    (1, "MouldWear"),
    (2, "MouldGrime"),
    (3, "BasinMask"),
):
    attr = mesh.attributes.new(name=attr_name, type='FLOAT', domain='POINT')
    attr.data.foreach_set("value", [d[attr_index] for d in ordered_data])

mesh.normals_split_custom_set_from_vertices([d[0] for d in ordered_data])
mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)
assert triangle_count <= 5000, "Triangle budget exceeded"

obj = bpy.data.objects.new("BaitTray", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

# ------------------------------------------------------------
# Orange, UV-aged, moulded marine HDPE.
# All appearance detail is generated in object coordinates.
# No image textures or UV layers are required.
# ------------------------------------------------------------

mat = bpy.data.materials.new("BaitTray | Weathered safety orange HDPE")
mat.use_nodes = True
mat.diffuse_color = (0.85, 0.157, 0.021, 1.0)
mat.metallic = 0.0
mat.roughness = 0.43
mesh.materials.append(mat)

nt = mat.node_tree
nodes = nt.nodes
links = nt.links
nodes.clear()

column_positions = {}


def node(kind, label="", column=0):
    n = nodes.new(kind)
    n.label = label
    row = column_positions.get(column, 0)
    n.location = (column * 235, 1100 - row * 210)
    column_positions[column] = row + 1
    return n


def plug(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def math_node(operation, a, b=None, label="", column=5):
    n = node("ShaderNodeMath", label, column)
    n.operation = operation
    plug(n.inputs[0], a)
    if b is not None:
        plug(n.inputs[1], b)
    return n.outputs[0]


def add(a, b, column=5):
    return math_node('ADD', a, b, column=column)


def sub(a, b, column=5):
    return math_node('SUBTRACT', a, b, column=column)


def mul(a, b, column=5):
    return math_node('MULTIPLY', a, b, column=column)


def maximum(a, b, column=5):
    return math_node('MAXIMUM', a, b, column=column)


def minimum(a, b, column=5):
    return math_node('MINIMUM', a, b, column=column)


def absolute(a, column=5):
    return math_node('ABSOLUTE', a, column=column)


def smooth(value, low, high, out_low=0.0, out_high=1.0,
           label="", column=6):
    n = node("ShaderNodeMapRange", label, column)
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    plug(n.inputs["Value"], value)
    n.inputs["From Min"].default_value = low
    n.inputs["From Max"].default_value = high
    n.inputs["To Min"].default_value = out_low
    n.inputs["To Max"].default_value = out_high
    return n.outputs[0]


def vector_op(operation, a, b=None, label="", column=2):
    n = node("ShaderNodeVectorMath", label, column)
    n.operation = operation
    plug(n.inputs[0], a)
    if b is not None:
        plug(n.inputs[1], b)
    if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
        return n.outputs["Value"]
    return n.outputs["Vector"]


def vadd(a, b, column=2):
    return vector_op('ADD', a, b, column=column)


def vsub(a, b, column=2):
    return vector_op('SUBTRACT', a, b, column=column)


def vmul(a, b, column=2):
    return vector_op('MULTIPLY', a, b, column=column)


def rotate_z(p, degrees, label="", column=2):
    n = node("ShaderNodeVectorRotate", label, column)
    n.rotation_type = 'Z_AXIS'
    plug(n.inputs["Vector"], p)
    n.inputs["Angle"].default_value = math.radians(degrees)
    return n.outputs["Vector"]


def noise(p, scale, detail=3.0, roughness=0.58,
          distortion=0.0, label="", column=3, colour=False):
    n = node("ShaderNodeTexNoise", label, column)
    n.noise_dimensions = '3D'
    plug(n.inputs["Vector"], p)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Color"] if colour else n.outputs["Fac"]


def mix(factor, a, b, label="", column=10):
    n = node("ShaderNodeMixRGB", label, column)
    n.blend_type = 'MIX'
    n.use_clamp = True
    plug(n.inputs[0], factor)
    plug(n.inputs[1], a)
    plug(n.inputs[2], b)
    return n.outputs[0]


def attr_value(name):
    n = node("ShaderNodeAttribute", name, 0)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Fac"]


def oval(p, centre, radii, angle=0.0, column=4):
    local = vsub(p, centre, column)
    if abs(angle) > 0.0001:
        local = rotate_z(local, -angle, column=column)
    scaled = vmul(
        local,
        (1.0 / radii[0], 1.0 / radii[1], 1.0 / radii[2]),
        column
    )
    return vector_op('LENGTH', scaled, column=column + 1)


def union_masks(masks, column=7):
    result = masks[0]
    for value in masks[1:]:
        result = maximum(result, value, column)
    return result


def sum_values(values, column=6):
    result = values[0]
    for value in values[1:]:
        result = add(result, value, column)
    return result


def rgb(r, g, b):
    return (r, g, b, 1.0)


texcoord = node("ShaderNodeTexCoord", "Physical object coordinates", 0)
P = vmul(texcoord.outputs["Object"], (1000.0, 1000.0, 1000.0), 1)

separate = node("ShaderNodeSeparateXYZ", "Height and position in mm", 1)
plug(separate.inputs[0], P)
px = separate.outputs["X"]
py = separate.outputs["Y"]
pz = separate.outputs["Z"]

wear = attr_value("MouldWear")
grime = attr_value("MouldGrime")
basin = attr_value("BasinMask")

# Spatially correlated noise fields keep the larger wear patches
# distinct from the fine scratches and salt crystals.
macro = noise(P, 0.0085, 3.8, 0.61, 0.18, "Uneven UV exposure")
cloud = noise(P, 0.029, 4.1, 0.63, 0.27, "Old handling stains")
medium = noise(P, 0.115, 3.0, 0.62, 0.12, "Broken abrasion")
fine = noise(P, 0.67, 2.6, 0.58, 0.08, "Scuff breakup")
grain = noise(P, 2.65, 2.1, 0.56, 0.0, "Moulded plastic grain")

warp_colour = noise(
    P, 0.039, 2.5, 0.61, 0.31,
    "Irregular liquid boundaries", 3, True
)
warp = vmul(
    vsub(warp_colour, (0.5, 0.5, 0.5), 4),
    (11.0, 11.0, 1.2), 4
)
warped = vadd(P, warp, 4)

height_fade = smooth(pz, 8.0, 90.0, 0.0, 1.0, "Sunward surfaces", 4)
floor_level = smooth(
    absolute(sub(pz, 22.0, 3), 3),
    0.04, 1.05, 1.0, 0.0, "Flat cutting surface", 4
)
floor_mask = mul(floor_level, basin, 4)
low_inside = mul(
    basin,
    smooth(pz, 23.0, 54.0, 1.0, 0.0, "Lower basin", 4),
    5
)

# ------------------------------------------------------------
# Pigment, lightening and the original injection-moulded grain.
# ------------------------------------------------------------

pigment_factor = smooth(
    add(mul(macro, 0.72, 4), mul(cloud, 0.28, 4), 5),
    0.29, 0.71, 0.0, 1.0, "Orange pigment variation", 6
)
plastic = mix(
    pigment_factor,
    rgb(0.660, 0.091, 0.009),
    rgb(0.960, 0.187, 0.019),
    "Safety orange moulding", 9
)

fade_field = sum_values([
    mul(macro, 0.55, 5),
    mul(cloud, 0.22, 5),
    mul(height_fade, 0.23, 5),
    mul(wear, 0.095, 5),
], 6)
fade = smooth(
    fade_field, 0.36, 0.78, 0.035, 0.59,
    "Chalky sun-fading", 7
)
plastic = mix(
    fade, plastic, rgb(1.0, 0.327, 0.079),
    "Oxidised orange polymer", 10
)

# Broad handling grime and vertical wash marks on the walls.
streak_coords = vmul(P, (0.115, 0.115, 0.012), 2)
streaks = noise(
    streak_coords, 1.0, 3.7, 0.59, 0.32,
    "Rain and fish-box wash trails", 3
)

soil_field = sum_values([
    mul(cloud, 0.45, 5),
    mul(medium, 0.22, 5),
    mul(streaks, 0.33, 5),
    mul(grime, 0.26, 5),
], 6)
soil = smooth(soil_field, 0.53, 0.86, 0.0, 0.67, "Embedded grime", 7)
plastic = mix(
    soil, plastic, rgb(0.166, 0.062, 0.021),
    "Dirt in moulding recesses", 11
)

# ------------------------------------------------------------
# Knife scoring and dragged gear scratches.
# Long, thin noise domains give cuts a directional structure.
# ------------------------------------------------------------

def scratch_field(angle, frequency, across, along_z,
                  offset, threshold, label):
    q = rotate_z(P, angle, label, 2)
    q = vmul(q, (frequency, across, along_z), 3)
    q = vadd(q, offset, 3)
    f = noise(q, 1.0, 0.85, 0.54, 0.035, label, 4)
    return smooth(f, threshold, threshold + 0.082,
                  0.0, 1.0, label, 5)


cut_a = scratch_field(
    13.7, 0.016, 1.23, 0.20,
    (7.18, -11.4, 3.2), 0.705, "Long knife scores"
)
cut_b = scratch_field(
    -37.5, 0.026, 1.61, 0.18,
    (-3.0, 12.5, 8.0), 0.732, "Cross-cut scoring"
)
cut_c = scratch_field(
    66.0, 0.043, 1.08, 0.24,
    (4.9, 7.3, -4.0), 0.748, "Short blade chatter"
)

cut_density = smooth(
    cloud, 0.28, 0.68, 0.12, 1.0,
    "Uneven cutting history", 6
)
knife_noise = mul(
    union_masks([cut_a, cut_b, cut_c], 6),
    cut_density, 7
)

# A few individual drag marks remain legible at close range.
deliberate_cuts = []
for cx, cy, angle, length, width in [
    (-48.0,  19.0,  12.0, 65.0, 0.23),
    (-39.0,  16.5,  13.1, 42.0, 0.15),
    ( 31.0, -32.0, -24.5, 56.0, 0.19),
    ( 62.0,  28.0,  47.0, 31.0, 0.25),
    (  9.0,  42.0, -64.0, 37.0, 0.14),
    (-91.0, -21.0,  26.5, 24.0, 0.20),
]:
    d = oval(P, (cx, cy, 22.0), (length, width, 0.40), angle, 4)
    deliberate_cuts.append(
        smooth(d, 0.30, 1.0, 1.0, 0.0, "Tapered knife nick", 6)
    )

knife = mul(
    maximum(knife_noise, union_masks(deliberate_cuts, 7), 8),
    floor_mask, 8
)

wall_scratches_a = noise(
    vmul(P, (0.035, 0.035, 1.05), 3),
    1.0, 1.15, 0.58, 0.13, "Horizontal handling scratches", 4
)
wall_scratches_b = noise(
    vmul(P, (0.58, 0.58, 0.062), 3),
    1.0, 1.0, 0.52, 0.065, "Vertical abrasion", 4
)

wall_lines = maximum(
    smooth(wall_scratches_a, 0.717, 0.813, 0.0, 1.0, column=6),
    smooth(wall_scratches_b, 0.769, 0.851, 0.0, 1.0, column=6),
    7
)
wall_lines = mul(
    wall_lines,
    mul(
        sub(1.0, floor_mask, 6),
        smooth(cloud, 0.39, 0.68, 0.08, 0.88, column=6),
        7
    ), 8
)

# Distressed edges expose the pale stress-whitened plastic.
abrasion_field = sum_values([
    mul(macro, 0.51, 5),
    mul(cloud, 0.53, 5),
    mul(medium, 0.42, 5),
    mul(fine, 0.35, 5),
    mul(wear, 0.39, 5),
    mul(wall_lines, 0.16, 6),
], 7)

abrasion = smooth(
    abrasion_field, 1.205, 1.455, 0.0, 1.0,
    "Irregular contact abrasion", 8
)
edge_limit = smooth(
    wear, 0.14, 0.83, 0.01, 1.0,
    "Raised working edges", 7
)
abrasion = mul(abrasion, edge_limit, 8)

pale_cut = mul(
    knife, smooth(fine, 0.20, 0.77, 0.12, 0.76, column=7), 9
)
pale_scuff = maximum(
    abrasion, maximum(mul(wall_lines, 0.73, 8), pale_cut, 9), 9
)

plastic = mix(
    pale_scuff, plastic, rgb(0.900, 0.747, 0.536),
    "Stress-whitened scratches and rubbed edges", 12
)

dark_cut = mul(
    knife, smooth(medium, 0.32, 0.69, 0.09, 0.75, column=7), 9
)
plastic = mix(
    dark_cut, plastic, rgb(0.218, 0.058, 0.014),
    "Grime retained in blade cuts", 13
)

# ------------------------------------------------------------
# Bait juice and dried organic material.
# Several overlapping, distorted pools follow the floor edges.
# ------------------------------------------------------------

pool_specs = [
    ((-137.0, 106.0, 22.0), (59.0, 24.0, 14.0),  -9.0),
    ((-161.0,  73.0, 22.0), (20.0, 46.0, 11.0), -12.0),
    (( 125.0,-110.0, 22.0), (64.0, 19.0,  8.0),   5.0),
    (( 159.0, -78.0, 22.0), (16.0, 38.0, 12.0),  15.0),
    (( -75.0,  91.0, 22.0), (38.0, 10.0,  6.0), -17.0),
    ((  32.0, -89.0, 22.0), (48.0,  8.0,  5.0), -23.0),
    (( 151.0, 117.0, 22.0), (25.0, 17.0,  9.0),  18.0),
]

pool_distances = [
    oval(warped, centre, radii, angle, 4)
    for centre, radii, angle in pool_specs
]

pool_distance = pool_distances[0]
for d in pool_distances[1:]:
    pool_distance = minimum(pool_distance, d, 6)

pool_distance = add(
    pool_distance,
    add(
        mul(sub(medium, 0.5, 6), 0.57, 6),
        mul(sub(fine, 0.5, 6), 0.19, 6),
        7
    ), 7
)

pool = mul(
    smooth(pool_distance, 0.42, 1.18, 1.0, 0.0,
           "Uneven bait liquid stains", 8),
    low_inside, 9
)

tide_distance = absolute(sub(pool_distance, 0.94, 7), 7)
tide = mul(
    smooth(tide_distance, 0.012, 0.145, 1.0, 0.0,
           "Evaporated liquid tide lines", 8),
    mul(low_inside, smooth(cloud, 0.32, 0.66, 0.12, 0.90, column=8), 9),
    9
)

pool_variation = smooth(
    add(mul(cloud, 0.58, 6), mul(medium, 0.42, 6), 7),
    0.27, 0.75, 0.0, 1.0, "Organic pigment breakup", 8
)
juice_colour = mix(
    pool_variation,
    rgb(0.045, 0.012, 0.007),
    rgb(0.235, 0.065, 0.024),
    "Dark red-brown bait residue", 10
)
juice_opacity = mul(
    pool,
    smooth(cloud, 0.22, 0.74, 0.43, 0.93, column=8),
    10
)

plastic = mix(
    juice_opacity, plastic, juice_colour,
    "Old pooled bait juice", 14
)
plastic = mix(
    mul(tide, 0.62, 10), plastic, rgb(0.177, 0.054, 0.018),
    "Dried organic boundaries", 15
)

residue_field = add(
    mul(medium, 0.61, 6),
    mul(fine, 0.39, 6), 7
)
residue = mul(
    smooth(residue_field, 0.575, 0.724, 0.0, 1.0,
           "Fragments of dried bait", 8),
    maximum(
        pool,
        mul(low_inside, smooth(grime, 0.38, 0.90, 0.0, 0.84, column=8), 9),
        9
    ), 10
)
plastic = mix(
    mul(residue, 0.87, 10), plastic, rgb(0.351, 0.161, 0.066),
    "Dried bait flecks", 16
)

# ------------------------------------------------------------
# Patchy salt deposits, concentrated on evaporating water marks.
# ------------------------------------------------------------

salt_field = sum_values([
    mul(streaks, 0.40, 6),
    mul(cloud, 0.24, 6),
    mul(medium, 0.21, 6),
    mul(fine, 0.15, 6),
    mul(grime, 0.12, 6),
], 7)

salt = smooth(
    salt_field, 0.635, 0.775, 0.0, 0.82,
    "Crusted sea-salt runoff", 8
)
salt = mul(
    salt,
    smooth(grain, 0.24, 0.72, 0.30, 1.0, column=8),
    9
)
salt = maximum(salt, mul(tide, 0.21, 9), 10)

plastic = mix(
    salt, plastic, rgb(0.805, 0.782, 0.656),
    "Chalky salt deposits", 17
)

# ------------------------------------------------------------
# A small number of flattened, partially dried fish scales.
# These are entirely material detail with a raised outer edge.
# ------------------------------------------------------------

scale_specs = [
    (-164.2, 112.8, 3.15, 2.22,  21.0),
    (-157.0, 116.3, 2.45, 1.68, -34.0),
    (-153.8, 109.4, 2.10, 1.42,  57.0),
    ( 152.7,-119.7, 2.88, 1.91, -18.0),
    ( 145.9,-115.8, 1.98, 1.45,  43.0),
]

scale_masks = []
scale_edges = []

for cx, cy, rx, ry, angle in scale_specs:
    d = oval(P, (cx, cy, 22.0), (rx, ry, 0.45), angle, 5)
    d = add(d, mul(sub(grain, 0.5, 6), 0.15, 6), 7)
    scale_masks.append(
        smooth(d, 0.84, 1.0, 1.0, 0.0, "Fish scale outline", 8)
    )
    scale_edges.append(
        smooth(absolute(sub(d, 0.82, 7), 7),
               0.018, 0.14, 1.0, 0.0, "Scale rim", 8)
    )

scales = mul(union_masks(scale_masks, 9), floor_mask, 10)
scale_rim = mul(union_masks(scale_edges, 9), scales, 10)

scale_colour = mix(
    smooth(fine, 0.30, 0.70, 0.03, 0.97, column=9),
    rgb(0.204, 0.247, 0.219),
    rgb(0.645, 0.692, 0.626),
    "Muted silvery fish-scale flecks", 12
)
scale_colour = mix(
    scale_rim, scale_colour, rgb(0.778, 0.775, 0.628),
    "Dried scale edges", 13
)
plastic = mix(
    mul(scales, 0.93, 10), plastic, scale_colour,
    "Corner scale residue", 18
)

# ------------------------------------------------------------
# Wet patches, roughness variation and microscopic relief.
# ------------------------------------------------------------

wet_field = sum_values([
    mul(macro, 0.44, 6),
    mul(cloud, 0.33, 6),
    mul(medium, 0.23, 6),
    mul(low_inside, 0.14, 7),
    mul(pool, 0.19, 9),
], 10)
wet = smooth(
    wet_field, 0.42, 0.77, 0.0, 1.0,
    "Remaining water film", 11
)

roughness = sum_values([
    0.445,
    mul(sub(grain, 0.5, 7), 0.115, 8),
    mul(sub(medium, 0.5, 7), 0.105, 8),
    mul(abrasion, 0.13, 9),
    mul(knife, 0.09, 9),
    mul(fade, 0.073, 9),
    mul(soil, 0.045, 9),
], 11)
roughness = sub(roughness, mul(wet, 0.245, 11), 12)
roughness = add(roughness, mul(salt, 0.265, 11), 12)
roughness = add(roughness, mul(residue, 0.205, 11), 12)
roughness = sub(roughness, mul(scales, 0.095, 11), 12)
roughness = maximum(0.145, minimum(0.82, roughness, 13), 13)

# Scales retain a faint reflective mineral sheen.
metallic = mul(scales, 0.18, 13)

grain_height = mul(sub(grain, 0.5, 10), 0.135, 11)
mould_height = mul(sub(fine, 0.5, 10), 0.052, 11)
scratch_height = mul(knife, -0.69, 11)
wall_height = mul(wall_lines, -0.27, 11)
abraded_height = mul(
    mul(abrasion, sub(fine, 0.66, 10), 11),
    0.31, 11
)

height_signal = sum_values([
    grain_height,
    mould_height,
    scratch_height,
    wall_height,
    abraded_height,
    mul(salt, 0.25, 11),
    mul(residue, 0.38, 11),
    mul(tide, 0.085, 11),
    mul(scales, 0.19, 11),
    mul(scale_rim, 0.135, 11),
], 13)

bump = node("ShaderNodeBump", "Fine cuts, crust and polymer texture", 17)
bump.inputs["Strength"].default_value = 0.57
bump.inputs["Distance"].default_value = 0.00034
plug(bump.inputs["Height"], height_signal)

principled = node("ShaderNodeBsdfPrincipled", "Weathered marine HDPE", 20)
plug(principled.inputs["Base Color"], plastic)
plug(principled.inputs["Metallic"], metallic)
plug(principled.inputs["Roughness"], roughness)
plug(principled.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "BaitTray surface", 22)
plug(output.inputs["Surface"], principled.outputs["BSDF"])

# Keep the finished object ready for an unattended join and bake.
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.context.view_layer.update()

bounds = [v.co for v in mesh.vertices]
assert abs(min(p.x for p in bounds) + 0.202) < 0.000001
assert abs(max(p.x for p in bounds) - 0.202) < 0.000001
assert abs(min(p.y for p in bounds) + 0.162) < 0.000001
assert abs(max(p.y for p in bounds) - 0.162) < 0.000001
assert abs(min(p.z for p in bounds)) < 0.000001
assert abs(max(p.z for p in bounds) - 0.090) < 0.000001
