import bpy
import bmesh
import math
import mathutils
import random

random.seed(184731)

# RepairWrench
# Dimensions below are in millimetres, converted to metres at construction.
# Local longitudinal coordinate U runs toward -X.
# V runs toward +Z and T runs toward +Y.
# The mounting pivot is the centre of the ring on its front seating plane.

NAME = "RepairWrench"
PI = math.pi
TAU = 2.0 * PI
Vector = mathutils.Vector

vertices = []
faces = []
face_materials = []
face_weights = []
face_details = []
wear_values = []
grime_values = []
socket_vertices = set()


def point(u, v, t, wear=0.0, grime=0.0):
    idx = len(vertices)
    vertices.append((-u * 0.001, t * 0.001, v * 0.001))
    wear_values.append(float(wear))
    grime_values.append(float(grime))
    return idx


def triangle(a, b, c, material=0, weight=1.0, detail=0.85, reverse=False):
    if reverse:
        b, c = c, b
    faces.append((a, b, c))
    face_materials.append(material)
    face_weights.append(weight)
    face_details.append(detail)


def distance_squared(a, b):
    p = vertices[a]
    q = vertices[b]
    return (
        (p[0] - q[0]) ** 2
        + (p[1] - q[1]) ** 2
        + (p[2] - q[2]) ** 2
    )


def quad(a, b, c, d, material=0, weight=1.0, detail=0.85, reverse=False):
    if distance_squared(a, c) <= distance_squared(b, d):
        triangle(a, b, c, material, weight, detail, reverse)
        triangle(a, c, d, material, weight, detail, reverse)
    else:
        triangle(a, b, d, material, weight, detail, reverse)
        triangle(b, c, d, material, weight, detail, reverse)


def strip(a, b, material=0, weight=1.0, detail=0.85, reverse=False):
    # Join two equally oriented open chains, allowing different resolutions.
    na = len(a) - 1
    nb = len(b) - 1
    i = 0
    j = 0

    while i < na or j < nb:
        advance_a = (2 * i + 1) * nb if i < na else float("inf")
        advance_b = (2 * j + 1) * na if j < nb else float("inf")

        if advance_a == advance_b:
            quad(
                a[i], a[i + 1], b[j + 1], b[j],
                material, weight, detail, reverse
            )
            i += 1
            j += 1
        elif advance_a < advance_b:
            triangle(
                a[i], a[i + 1], b[j],
                material, weight, detail, reverse
            )
            i += 1
        else:
            triangle(
                a[i], b[j + 1], b[j],
                material, weight, detail, reverse
            )
            j += 1


def closed_strip(a, b, material=0, weight=1.0, detail=0.85, reverse=False):
    strip(
        a + [a[0]], b + [b[0]],
        material, weight, detail, reverse
    )


def annulus(outer, inner, outer_angles, inner_angles,
            material=0, weight=1.0, detail=1.0, reverse=False):
    # Angular zipper triangulation preserves the actual through opening.
    oa = outer_angles + [outer_angles[0] + TAU]
    ia = inner_angles + [inner_angles[0] + TAU]
    a = outer + [outer[0]]
    b = inner + [inner[0]]
    m = len(outer)
    n = len(inner)
    i = 0
    j = 0

    while i < m or j < n:
        am = 0.5 * (oa[i] + oa[i + 1]) if i < m else float("inf")
        bm = 0.5 * (ia[j] + ia[j + 1]) if j < n else float("inf")

        if abs(am - bm) < 1.0e-9:
            quad(
                a[i], a[i + 1], b[j + 1], b[j],
                material, weight, detail, reverse
            )
            i += 1
            j += 1
        elif am < bm:
            triangle(
                a[i], a[i + 1], b[j],
                material, weight, detail, reverse
            )
            i += 1
        else:
            triangle(
                a[i], b[j + 1], b[j],
                material, weight, detail, reverse
            )
            j += 1


# ---------------------------------------------------------------------------
# Forged ring.
# Thirty-two outer segments with an integrated opening into the neck.
# Four radial levels form the rounded outer rim and socket entry chamfers.
# ---------------------------------------------------------------------------

outer_angles = [
    math.radians(-32.0 + i * 12.8) for i in range(5)
] + [
    math.radians(32.0 + i * 296.0 / 27.0) for i in range(27)
]

rim_front = []
rim_back = []
rim_side_front = {}
rim_side_back = {}

for i, angle in enumerate(outer_angles):
    co = math.cos(angle)
    si = math.sin(angle)

    rim_front.append(point(32.25 * co, 32.25 * si, 0.0, 0.83, 0.13))
    rim_back.append(point(32.25 * co, 32.25 * si, 20.0, 0.72, 0.19))

    if i == 0 or i >= 5:
        rim_side_front[i] = point(
            34.0 * co, 34.0 * si, 1.75, 1.0, 0.08
        )
        rim_side_back[i] = point(
            34.0 * co, 34.0 * si, 18.25, 0.93, 0.12
        )

outer_arc = list(range(5, 32)) + [0]

strip(
    [rim_front[i] for i in outer_arc],
    [rim_side_front[i] for i in outer_arc],
    0, 0.38, 1.0
)
strip(
    [rim_side_front[i] for i in outer_arc],
    [rim_side_back[i] for i in outer_arc],
    0, 1.0, 0.91
)
strip(
    [rim_side_back[i] for i in outer_arc],
    [rim_back[i] for i in outer_arc],
    0, 0.38, 0.96
)

# A double-hex socket is the union of two hexagons rotated by 30 degrees.
# The alternating radii follow the actual intersecting hexagon flanks.
# A small running clearance accommodates a 44 mm across-corners bolt.

socket_angles = [
    math.radians(-30.0 + 15.0 * i) for i in range(24)
]
socket_peak = 22.18
socket_valley = socket_peak * math.cos(PI / 6.0) / math.cos(PI / 12.0)

socket_mouth_front = []
socket_wall_front = []
socket_wall_back = []
socket_mouth_back = []

for i, angle in enumerate(socket_angles):
    radius = socket_peak if i % 2 == 0 else socket_valley
    co = math.cos(angle)
    si = math.sin(angle)
    entry_radius = radius * 1.047

    socket_mouth_front.append(
        point(entry_radius * co, entry_radius * si, 0.0, 0.90, 0.35)
    )
    socket_wall_front.append(
        point(radius * co, radius * si, 1.06, 1.0, 0.53)
    )
    socket_wall_back.append(
        point(radius * co, radius * si, 18.94, 0.91, 0.64)
    )
    socket_mouth_back.append(
        point(entry_radius * co, entry_radius * si, 20.0, 0.78, 0.47)
    )

socket_vertices.update(socket_wall_front)
socket_vertices.update(socket_wall_back)

annulus(
    rim_front, socket_mouth_front,
    outer_angles, socket_angles,
    0, 1.0, 1.0, True
)
annulus(
    rim_back, socket_mouth_back,
    outer_angles, socket_angles,
    0, 1.0, 0.95, False
)

closed_strip(
    socket_mouth_front, socket_wall_front,
    0, 0.36, 1.0, True
)
closed_strip(
    socket_wall_front, socket_wall_back,
    0, 1.0, 0.91, True
)
closed_strip(
    socket_wall_back, socket_mouth_back,
    0, 0.36, 0.94, True
)


# ---------------------------------------------------------------------------
# Neck and forged offset shank.
# Each section consists of a front face, positive edge, back face and
# negative edge. The central web is recessed between two rounded forged lands.
# ---------------------------------------------------------------------------

ring_section = (
    rim_front[:6],
    [
        rim_front[5],
        rim_side_front[5],
        rim_side_back[5],
        rim_back[5],
    ],
    list(reversed(rim_back[:6])),
    [
        rim_back[0],
        rim_side_back[0],
        rim_side_front[0],
        rim_front[0],
    ],
)


def forged_section(u, width, centre, half_depth, bevel,
                   recess=None, web_width=None, lip_variation=False):
    low = centre - half_depth
    high = centre + half_depth
    flat = width - bevel

    if recess is None:
        v_positions = [-flat, flat]
        depths = [0.0, 0.0]
        wears = [0.78, 0.79]
        grimes = [0.13, 0.12]
    else:
        land = web_width + 1.75
        v_positions = [-flat, -land, -web_width, web_width, land, flat]
        depths = [0.0, 0.0, recess, recess, 0.0, 0.0]
        wears = [0.90, 0.68, 0.12, 0.13, 0.67, 0.88]
        grimes = [0.10, 0.20, 0.78, 0.73, 0.24, 0.12]

    def longitudinal(v, t):
        if not lip_variation:
            return u
        return u + 0.29 * math.sin(v * 0.24 + t * 0.34) + 0.11 * v / width

    front = []
    back = []

    for v, depth, wear, grime in zip(
        v_positions, depths, wears, grimes
    ):
        front.append(
            point(
                longitudinal(v, low), v, low + depth,
                wear, grime
            )
        )
        back.append(
            point(
                longitudinal(v, high), v, high - depth,
                wear * 0.90, min(1.0, grime + 0.06)
            )
        )

    pos = [
        front[-1],
        point(longitudinal(width, low + bevel), width,
              low + bevel, 1.0, 0.08),
        point(longitudinal(width, high - bevel), width,
              high - bevel, 0.92, 0.13),
        back[-1],
    ]

    neg = [
        back[0],
        point(longitudinal(-width, high - bevel), -width,
              high - bevel, 0.96, 0.12),
        point(longitudinal(-width, low + bevel), -width,
              low + bevel, 1.0, 0.09),
        front[0],
    ]

    return (front, pos, list(reversed(back)), neg)


def join_forged(a, b):
    for channel in range(4):
        ca = a[channel]
        cb = b[channel]

        if channel in (1, 3):
            for j in range(3):
                quad(
                    ca[j], ca[j + 1], cb[j + 1], cb[j],
                    0, 1.0 if j == 1 else 0.36, 0.90
                )
        elif len(ca) == 6 and len(cb) == 6:
            for j in range(5):
                quad(
                    ca[j], ca[j + 1], cb[j + 1], cb[j],
                    0, 0.48 if j in (1, 3) else 1.0,
                    0.86 if j == 2 else 0.95
                )
        else:
            strip(ca, cb, 0, 1.0, 0.96)


shank_sections = [
    forged_section(33.85, 15.42, 10.13, 9.60, 1.72),
    forged_section(41.20, 13.48, 11.25, 8.44, 1.66),
    forged_section(52.10, 11.94, 14.75, 6.47, 1.56, 0.43, 5.20),
    forged_section(65.00, 11.15, 19.42, 5.22, 1.48, 0.91, 5.61),
    forged_section(79.20, 10.98, 21.60, 5.00, 1.46, 1.08, 5.63),
    forged_section(139.00, 11.15, 21.65, 5.05, 1.50, 0.80, 5.87, True),
]

previous = ring_section

for section in shank_sections:
    join_forged(previous, section)
    previous = section


# ---------------------------------------------------------------------------
# Red dipped grip.
# The first two sections create the rolled edge of the coating.
# The rounded terminal contains a bevelled hanging hole through the body.
# ---------------------------------------------------------------------------

def grip_levels(width, centre, half_depth, radius):
    k = 1.0 - math.sqrt(0.5)
    low = centre - half_depth
    high = centre + half_depth
    return [
        (width - radius, low),
        (width - radius * k, low + radius * k),
        (width, low + radius),
        (width, high - radius),
        (width - radius * k, high - radius * k),
        (width - radius, high),
    ]


def grip_section(u, width, centre, half_depth, radius, lip=0.0):
    levels = grip_levels(width, centre, half_depth, radius)
    pairs = []

    for j, (w, t) in enumerate(levels):
        edge_wear = (0.42, 0.76, 0.88, 0.82, 0.72, 0.38)[j]
        edge_dirt = (0.16, 0.13, 0.11, 0.16, 0.20, 0.22)[j]

        def make_side(sign):
            v = sign * w
            offset = lip * (
                0.29 * math.sin(v * 0.24 + t * 0.34)
                + 0.11 * v / width
            )
            return point(
                u + offset, v, t,
                min(1.0, edge_wear + lip * 0.10),
                min(1.0, edge_dirt + lip * 0.60)
            )

        pairs.append((make_side(-1.0), make_side(1.0)))

    front = [pairs[0][0], pairs[0][1]]
    pos = [p[1] for p in pairs]
    back = [pairs[-1][1], pairs[-1][0]]
    neg = [p[0] for p in reversed(pairs)]

    return (front, pos, back, neg), pairs


grip_a, grip_a_pairs = grip_section(
    139.67, 12.56, 21.65, 6.83, 3.15, 1.0
)
grip_b, grip_b_pairs = grip_section(
    141.58, 13.38, 21.65, 8.10, 3.94, 0.36
)
grip_c, grip_c_pairs = grip_section(
    170.10, 13.02, 21.65, 7.91, 3.82
)

# The rubber lip closes directly against the steel without internal faces.
for channel in range(4):
    strip(
        shank_sections[-1][channel],
        grip_a[channel],
        1, 0.68, 1.0
    )

for a, b in ((grip_a, grip_b), (grip_b, grip_c)):
    for channel in range(4):
        strip(
            a[channel], b[channel],
            1, 1.0, 0.95
        )

cap_centre = 191.35
cap_width = 13.65
cap_mid = 21.65
cap_half_depth = 8.35
cap_radius = 4.10

cap_levels = grip_levels(
    cap_width, cap_mid, cap_half_depth, cap_radius
)
cap_rows = []

# Ten segments around the semicircle correspond to a twenty-sided end.
for j, (radius, t) in enumerate(cap_levels):
    row = [grip_c_pairs[j][0]]
    wear = (0.53, 0.79, 0.96, 0.92, 0.75, 0.48)[j]
    grime = (0.23, 0.16, 0.11, 0.15, 0.21, 0.28)[j]

    for k in range(11):
        angle = -0.5 * PI + PI * k / 10.0
        u = cap_centre + radius * math.cos(angle)
        v = radius * math.sin(angle)
        row.append(point(u, v, t, wear, grime))

    row.append(grip_c_pairs[j][1])
    cap_rows.append(row)

for j in range(5):
    strip(
        cap_rows[j], cap_rows[j + 1],
        1, 1.0, 0.96
    )

hole_angles = [
    math.radians(-150.0 + i * 30.0) for i in range(12)
]

hole_front = []
hole_inner_front = []
hole_inner_back = []
hole_back = []

for angle in hole_angles:
    co = math.cos(angle)
    si = math.sin(angle)

    hole_front.append(
        point(cap_centre + 4.43 * co, 4.43 * si, 13.30, 0.88, 0.39)
    )
    hole_inner_front.append(
        point(cap_centre + 3.55 * co, 3.55 * si, 14.23, 0.65, 0.83)
    )
    hole_inner_back.append(
        point(cap_centre + 3.55 * co, 3.55 * si, 29.07, 0.60, 0.88)
    )
    hole_back.append(
        point(cap_centre + 4.43 * co, 4.43 * si, 30.0, 0.81, 0.48)
    )


def cap_angles(row):
    result = []
    for idx in row:
        x, y, z = vertices[idx]
        angle = math.atan2(z * 1000.0, -x * 1000.0 - cap_centre)
        result.append(angle)
    return result


annulus(
    cap_rows[0], hole_front,
    cap_angles(cap_rows[0]), hole_angles,
    1, 1.0, 1.0, True
)
annulus(
    cap_rows[-1], hole_back,
    cap_angles(cap_rows[-1]), hole_angles,
    1, 1.0, 0.90, False
)

closed_strip(
    hole_front, hole_inner_front,
    1, 0.56, 1.0, True
)
closed_strip(
    hole_inner_front, hole_inner_back,
    1, 1.0, 0.68, True
)
closed_strip(
    hole_inner_back, hole_back,
    1, 0.56, 0.89, True
)


# ---------------------------------------------------------------------------
# Mesh validation and orientation.
# The finished mesh is a single closed shell with two independent openings.
# ---------------------------------------------------------------------------

assert len(faces) <= 900, "Triangle budget exceeded"

mesh = bpy.data.meshes.new(NAME + "_Mesh")
mesh.from_pydata(vertices, [], faces)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

assert all(e.is_manifold for e in bm.edges), "Non-manifold surface"
assert all(f.calc_area() > 1.0e-13 for f in bm.faces), "Degenerate face"

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if bm.calc_volume(signed=True) < 0.0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()

bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# Restore the face metadata independently of any BMesh face reordering.
metadata = {}
for f, mat, weight, detail in zip(
    faces, face_materials, face_weights, face_details
):
    metadata[tuple(sorted(f))] = (mat, weight, detail)

ordered_metadata = [
    metadata[tuple(sorted(p.vertices))] for p in mesh.polygons
]

wear_attr = mesh.attributes.new(
    name="edge_wear", type='FLOAT', domain='POINT'
)
grime_attr = mesh.attributes.new(
    name="recess_grime", type='FLOAT', domain='POINT'
)
detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)

for i in range(len(vertices)):
    wear_attr.data[i].value = wear_values[i]
    grime_attr.data[i].value = grime_values[i]

for p, (_, weight, detail) in zip(mesh.polygons, ordered_metadata):
    detail_attr.data[p.index].value = detail
    p.use_smooth = True


# ---------------------------------------------------------------------------
# Procedural surface construction.
# All coordinates are object-space metres. No UV layer is required.
# Every material terminates in one Principled BSDF.
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name, color):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.material.diffuse_color = (*color, 1.0)

        self.tree = self.material.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()

        self.columns = {}
        self.depths = {}

        self.coord = self.node("ShaderNodeTexCoord", "Object coordinates", 0)
        self.xyz = self.coord.outputs["Object"]

        wear = self.node("ShaderNodeAttribute", "Forged edge exposure", 0)
        wear.attribute_type = 'GEOMETRY'
        wear.attribute_name = "edge_wear"
        self.wear = wear.outputs["Fac"]

        grime = self.node("ShaderNodeAttribute", "Recess accumulation", 0)
        grime.attribute_type = 'GEOMETRY'
        grime.attribute_name = "recess_grime"
        self.grime = grime.outputs["Fac"]

    def node(self, kind, label, depth):
        n = self.nodes.new(kind)
        n.label = label
        n.name = label
        row = self.columns.get(depth, 0)
        n.location = (depth * 245.0, -row * 305.0)
        self.columns[depth] = row + 1
        self.depths[n.as_pointer()] = depth
        return n

    def depth(self, *values):
        result = 0
        for value in values:
            if isinstance(value, bpy.types.NodeSocket):
                result = max(
                    result,
                    self.depths.get(value.node.as_pointer(), 0) + 1
                )
        return result

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            socket.default_value = value

    def math(self, operation, a, b, label, clamp=False):
        n = self.node("ShaderNodeMath", label, self.depth(a, b))
        n.operation = operation
        n.use_clamp = clamp
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b, label="Combine variation", clamp=False):
        return self.math('ADD', a, b, label, clamp)

    def mul(self, a, b, label="Modulate"):
        return self.math('MULTIPLY', a, b, label)

    def sub(self, a, b, label="Subtract"):
        return self.math('SUBTRACT', a, b, label)

    def blend(self, a, b, factor, label):
        n = self.node(
            "ShaderNodeMixRGB", label, self.depth(a, b, factor)
        )
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def remap(self, value, low, high, out_low=0.0, out_high=1.0,
              label="Mask"):
        n = self.node("ShaderNodeMapRange", label, self.depth(value))
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs["Value"], value)
        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = out_low
        n.inputs["To Max"].default_value = out_high
        return n.outputs["Result"]

    def noise(self, scale, detail, roughness, label,
              vector=None, distortion=0.0):
        if vector is None:
            vector = self.xyz
        n = self.node("ShaderNodeTexNoise", label, self.depth(vector))
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], vector)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def stretch(self, vector, scale, label):
        n = self.node("ShaderNodeVectorMath", label, self.depth(vector))
        n.operation = 'MULTIPLY'
        self.put(n.inputs[0], vector)
        self.put(n.inputs[1], scale)
        return n.outputs[0]

    def rotate(self, vector, angle, label):
        n = self.node("ShaderNodeVectorRotate", label, self.depth(vector))
        n.rotation_type = 'Y_AXIS'
        self.put(n.inputs["Vector"], vector)
        n.inputs["Angle"].default_value = angle
        return n.outputs["Vector"]

    def scratching(self, angle, scale, width, breakup, label):
        direction = self.rotate(self.xyz, angle, label + " direction")
        stretched = self.stretch(direction, scale, label + " proportions")

        n = self.node(
            "ShaderNodeTexVoronoi", label + " cuts", self.depth(stretched)
        )
        n.voronoi_dimensions = '3D'
        n.feature = 'DISTANCE_TO_EDGE'
        self.put(n.inputs["Vector"], stretched)
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Randomness"].default_value = 1.0

        line = self.remap(
            n.outputs["Distance"], 0.002, width, 1.0, 0.0,
            label + " hairlines"
        )
        return self.mul(line, breakup, label + " interruption")

    def bump(self, height, strength, distance, label, normal=None):
        n = self.node(
            "ShaderNodeBump", label, self.depth(height, normal)
        )
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        self.put(n.inputs["Height"], height)
        if normal is not None:
            self.put(n.inputs["Normal"], normal)
        return n.outputs["Normal"]

    def finish(self, color, metal, roughness, normal):
        depth = self.depth(color, metal, roughness, normal)
        bsdf = self.node("ShaderNodeBsdfPrincipled", "Surface", depth)
        self.put(bsdf.inputs["Base Color"], color)
        self.put(bsdf.inputs["Metallic"], metal)
        self.put(bsdf.inputs["Roughness"], roughness)
        self.put(bsdf.inputs["Normal"], normal)

        output = self.node("ShaderNodeOutputMaterial", "Material output", depth + 1)
        self.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
        return self.material


def steel_material():
    s = Surface(
        "RepairWrench_WeatheredChromeVanadium",
        (0.36, 0.39, 0.42)
    )

    broad = s.noise(39.0, 4.0, 0.64, "Marine exposure")
    mottling = s.noise(151.0, 5.0, 0.70, "Dulled chrome", distortion=0.17)
    chips = s.noise(604.0, 3.0, 0.65, "Broken plating")
    pits = s.noise(1850.0, 2.4, 0.64, "Corrosion freckles")
    grain = s.noise(5420.0, 2.0, 0.54, "Fine steel grain")

    brushing_vector = s.stretch(
        s.xyz, (96.0, 1950.0, 3890.0), "Longitudinal machining grain"
    )
    brushing = s.noise(
        1.0, 2.0, 0.60, "Worn polishing marks", brushing_vector
    )

    chrome = s.blend(
        (0.295, 0.326, 0.353),
        (0.588, 0.625, 0.652),
        s.remap(mottling, 0.23, 0.78, label="Chrome variation"),
        "Aged chrome"
    )

    chrome = s.blend(
        chrome, (0.625, 0.657, 0.675),
        s.mul(s.wear, 0.24, "Rubbed edge brightness"),
        "Burnished edges"
    )

    raw_steel = s.blend(
        (0.155, 0.174, 0.191),
        (0.335, 0.354, 0.358),
        s.remap(pits, 0.24, 0.78, label="Exposed steel tones"),
        "Underlying vanadium steel"
    )

    chip_field = s.add(
        s.mul(mottling, 0.47),
        s.mul(chips, 0.33),
        "Plating damage distribution"
    )
    chip_field = s.add(
        chip_field, s.mul(pits, 0.20), "Flake boundaries"
    )
    chip_field = s.add(
        chip_field, s.mul(s.wear, 0.132), "Wear concentrated on edges"
    )
    chip_field = s.add(
        chip_field, s.mul(s.grime, 0.045), "Crevice plating failure"
    )
    flaking = s.remap(
        chip_field, 0.630, 0.673, label="Missing chrome"
    )

    color = s.blend(chrome, raw_steel, flaking, "Chipped chrome plating")

    scratches_mask = s.remap(
        broad, 0.37, 0.65, label="Grouped abrasion"
    )
    scratches_mask = s.mul(
        scratches_mask,
        s.add(0.33, s.mul(s.wear, 0.67)),
        "Contact abrasion"
    )

    long_scratches = s.scratching(
        0.105, (42.0, 510.0, 1210.0), 0.055,
        scratches_mask, "Sliding scratches"
    )
    cross_scratches = s.scratching(
        -0.79, (91.0, 510.0, 940.0), 0.042,
        s.remap(chips, 0.48, 0.68, label="Interrupted impact marks"),
        "Cross scratches"
    )
    scratches = s.add(
        long_scratches,
        s.mul(cross_scratches, 0.62),
        "Combined scratches", True
    )

    color = s.blend(
        color, (0.640, 0.652, 0.650),
        s.mul(scratches, 0.63), "Freshly exposed scratch edges"
    )

    oxidation_field = s.add(
        s.mul(pits, 0.57),
        s.mul(chips, 0.25),
        "Rust seed distribution"
    )
    oxidation_field = s.add(
        oxidation_field, s.mul(broad, 0.18), "Damp corrosion patches"
    )
    oxidation_field = s.add(
        oxidation_field, s.mul(s.grime, 0.072), "Trapped moisture"
    )

    rust = s.remap(
        oxidation_field, 0.646, 0.693, label="Pinpoint oxidation"
    )
    rust = s.mul(
        rust,
        s.add(0.18, s.mul(flaking, 0.82)),
        "Rust through damaged plating"
    )

    rust_color = s.blend(
        (0.049, 0.018, 0.008),
        (0.270, 0.084, 0.025),
        s.remap(chips, 0.32, 0.75, label="Oxide hue"),
        "Dark marine rust"
    )
    color = s.blend(color, rust_color, rust, "Rust freckles")

    dirt_field = s.add(
        s.mul(broad, 0.48),
        s.mul(mottling, 0.32),
        "Oil and grime deposits"
    )
    dirt_field = s.add(
        dirt_field, s.mul(s.grime, 0.35), "Recess dirt concentration"
    )
    dirt = s.remap(
        dirt_field, 0.49, 0.81, 0.0, 0.61,
        "Embedded grease"
    )
    color = s.blend(
        color, (0.040, 0.045, 0.041), dirt, "Oily contamination"
    )

    salt_field = s.add(
        s.mul(chips, 0.59),
        s.mul(grain, 0.23), "Salt crystal distribution"
    )
    salt_field = s.add(
        salt_field, s.mul(s.grime, 0.24), "Salt held in recesses"
    )
    salt_field = s.add(
        salt_field, s.mul(broad, 0.12), "Uneven drying"
    )
    salt = s.remap(
        salt_field, 0.685, 0.758, 0.0, 0.51,
        "Chalky salt deposits"
    )
    color = s.blend(
        color, (0.610, 0.620, 0.578), salt,
        "Dried salt residue"
    )

    metal = s.sub(
        0.982, s.mul(flaking, 0.086), "Plating metallic response"
    )
    metal = s.mul(
        metal, s.sub(1.0, rust), "Oxidized dielectric areas"
    )
    metal = s.mul(
        metal, s.sub(1.0, salt), "Salt dielectric areas"
    )
    metal = s.mul(
        metal, s.sub(1.0, s.mul(dirt, 0.83)), "Grease dielectric areas"
    )

    roughness = s.remap(
        broad, 0.19, 0.81, 0.235, 0.454,
        "Patchy wet steel"
    )
    roughness = s.add(
        roughness, s.mul(flaking, 0.111), "Dull exposed steel"
    )
    roughness = s.sub(
        roughness, s.mul(s.wear, 0.077), "Polished working edges"
    )
    roughness = s.add(
        roughness, s.mul(rust, 0.29), "Porous oxide"
    )
    roughness = s.add(
        roughness, s.mul(salt, 0.32), "Dry salt roughness"
    )
    roughness = s.add(
        roughness, s.mul(brushing, 0.067), "Fine directional roughness"
    )
    roughness = s.add(
        roughness, s.mul(dirt, 0.075), "Dirty steel roughness", True
    )

    relief = s.sub(
        0.64, s.mul(flaking, 0.29), "Plating thickness"
    )
    relief = s.sub(
        relief, s.mul(rust, 0.43), "Corrosion pitting"
    )
    relief = s.add(
        relief, s.mul(salt, 0.19), "Salt crust height"
    )
    normal = s.bump(
        relief, 0.48, 0.000115, "Flaked coating and pitted steel"
    )

    fine_height = s.add(
        s.mul(grain, 0.31),
        s.mul(brushing, 0.20),
        "Micro surface variation"
    )
    fine_height = s.sub(
        fine_height, s.mul(scratches, 0.54), "Recessed steel scratches"
    )
    normal = s.bump(
        fine_height, 0.32, 0.000043,
        "Machining grain and scratches", normal
    )

    return s.finish(color, metal, roughness, normal)


def rubber_material():
    s = Surface(
        "RepairWrench_AgedRedDip",
        (0.295, 0.019, 0.011)
    )

    broad = s.noise(54.0, 4.0, 0.68, "Uneven rubber ageing")
    stains = s.noise(184.0, 4.0, 0.69, "Embedded dirt", distortion=0.21)
    abrasion = s.noise(680.0, 3.0, 0.67, "Scuffed coating")
    grain = s.noise(2830.0, 2.6, 0.62, "Rubber microtexture")
    specks = s.noise(4700.0, 2.0, 0.61, "Fine salt grains")

    rubber = s.blend(
        (0.137, 0.0075, 0.0045),
        (0.407, 0.029, 0.014),
        s.remap(broad, 0.22, 0.79, label="Aged red pigment"),
        "Deep red dipped rubber"
    )

    rub_field = s.add(
        s.mul(stains, 0.50),
        s.mul(abrasion, 0.36), "Irregular rubbed patches"
    )
    rub_field = s.add(
        rub_field, s.mul(s.wear, 0.225), "Hand and deck contact"
    )
    rubbed = s.remap(
        rub_field, 0.505, 0.731, 0.0, 0.72,
        "Worn grip surface"
    )
    color = s.blend(
        rubber, (0.449, 0.052, 0.026),
        rubbed, "Faded and abraded rubber"
    )

    grime_field = s.add(
        s.mul(stains, 0.47),
        s.mul(broad, 0.34), "Ground-in contamination"
    )
    grime_field = s.add(
        grime_field, s.mul(s.grime, 0.35), "Dirt along coating lip"
    )
    dirt = s.remap(
        grime_field, 0.463, 0.758, 0.0, 0.78,
        "Grip grease"
    )
    color = s.blend(
        color, (0.030, 0.018, 0.012),
        dirt, "Old grease and hand grime"
    )

    cut_mask = s.remap(
        stains, 0.48, 0.69, label="Separated cut clusters"
    )
    cut_mask = s.mul(
        cut_mask,
        s.add(0.28, s.mul(s.wear, 0.72)),
        "Exposed rubber edges"
    )

    cuts_a = s.scratching(
        0.63, (86.0, 440.0, 760.0), 0.069,
        cut_mask, "Diagonal cuts"
    )
    cuts_b = s.scratching(
        -0.245, (44.0, 390.0, 870.0), 0.049,
        s.remap(abrasion, 0.49, 0.69, label="Scattered cuts"),
        "Lengthwise scuffs"
    )
    cuts = s.add(
        cuts_a, s.mul(cuts_b, 0.66),
        "Cut and scuff pattern", True
    )

    color = s.blend(
        color, (0.069, 0.011, 0.006),
        s.mul(cuts, 0.84), "Dark incisions"
    )

    exposed = s.mul(
        s.remap(
            abrasion, 0.635, 0.755, label="Small worn-through patches"
        ),
        s.remap(
            rub_field, 0.59, 0.73, label="Severe contact wear"
        ),
        "Coating loss"
    )
    exposed = s.mul(
        exposed, s.wear, "Exposed high points"
    )
    color = s.blend(
        color, (0.206, 0.217, 0.213),
        exposed, "Steel beneath torn dip"
    )

    salt_field = s.add(
        s.mul(specks, 0.59),
        s.mul(abrasion, 0.25), "Dry salt flecks"
    )
    salt_field = s.add(
        salt_field, s.mul(s.grime, 0.22), "Salt around openings"
    )
    salt = s.remap(
        salt_field, 0.655, 0.752, 0.0, 0.40,
        "Salt traces"
    )
    color = s.blend(
        color, (0.501, 0.459, 0.385),
        salt, "Salt on rubber"
    )

    roughness = s.remap(
        broad, 0.20, 0.80, 0.435, 0.671,
        "Aged rubber roughness"
    )
    roughness = s.sub(
        roughness, s.mul(rubbed, 0.156), "Hand-polished rubber"
    )
    roughness = s.sub(
        roughness, s.mul(dirt, 0.104), "Damp greasy areas"
    )
    roughness = s.add(
        roughness, s.mul(cuts, 0.17), "Rough cut edges"
    )
    roughness = s.add(
        roughness, s.mul(salt, 0.19), "Crystalline deposits", True
    )
    roughness = s.sub(
        roughness, s.mul(exposed, 0.092), "Worn-through roughness"
    )

    metallic = s.mul(exposed, 0.87, "Metal showing through dip")

    height = s.mul(abrasion, 0.16, "Rubber surface undulation")
    height = s.sub(
        height, s.mul(cuts, 0.65), "Cut depth"
    )
    height = s.sub(
        height, s.mul(exposed, 0.37), "Missing coating depth"
    )
    height = s.add(
        height, s.mul(salt, 0.17), "Raised salt grains"
    )

    normal = s.bump(
        height, 0.47, 0.000175, "Scuffed and cut rubber"
    )
    normal = s.bump(
        grain, 0.28, 0.000039, "Fine dip texture", normal
    )

    return s.finish(color, metallic, roughness, normal)


steel = steel_material()
rubber = rubber_material()

mesh.materials.append(steel)
mesh.materials.append(rubber)

for poly, (mat, weight, detail) in zip(mesh.polygons, ordered_metadata):
    poly.material_index = mat

mesh.update()


# ---------------------------------------------------------------------------
# Angle-weighted custom split normals.
# Broad forged faces retain their planar character. Reduced bevel weights
# create a soft highlight across the small physical chamfers.
# The double-hex socket retains individual flat working flanks.
# ---------------------------------------------------------------------------

normal_sums = {}
face_normals = []

for poly, (mat, weight, detail) in zip(mesh.polygons, ordered_metadata):
    ids = list(poly.vertices)
    coords = [mesh.vertices[i].co.copy() for i in ids]

    n = (coords[1] - coords[0]).cross(coords[2] - coords[0])
    n.normalize()
    face_normals.append(n)

    for j, idx in enumerate(ids):
        d1 = coords[(j - 1) % 3] - coords[j]
        d2 = coords[(j + 1) % 3] - coords[j]
        d1.normalize()
        d2.normalize()
        angle = math.acos(max(-1.0, min(1.0, d1.dot(d2))))

        key = (idx, mat)
        if key not in normal_sums:
            normal_sums[key] = Vector((0.0, 0.0, 0.0))

        normal_sums[key] += n * (angle * weight)

for key, normal in normal_sums.items():
    if normal.length_squared > 1.0e-16:
        normal.normalize()

custom_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)

for poly, (mat, weight, detail) in zip(mesh.polygons, ordered_metadata):
    fn = face_normals[poly.index]

    for loop_index in poly.loop_indices:
        idx = mesh.loops[loop_index].vertex_index

        if idx in socket_vertices:
            # Preserve the twelve working points without smoothing them away.
            n = Vector((fn.x, 0.0, fn.z))
            if n.length_squared > 1.0e-16:
                n.normalize()
                n.y = -0.235 if mesh.vertices[idx].co.y < 0.010 else 0.235
                n.normalize()
            else:
                n = fn.copy()
        else:
            n = normal_sums[(idx, mat)].copy()
            if n.length_squared < 1.0e-16:
                n = fn.copy()

        custom_normals[loop_index] = tuple(n)

mesh.normals_split_custom_set(custom_normals)
mesh.update()

# Final asset checks. There are no modifiers or hidden duplicate surfaces.
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) == 896
assert len(mesh.loop_triangles) <= 900
assert abs(min(v.co.x for v in mesh.vertices) + 0.205) < 0.000001
assert min(v.co.y for v in mesh.vertices) >= -0.0000001
assert max(v.co.y for v in mesh.vertices) <= 0.0300001
assert len(mesh.uv_layers) == 0

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
