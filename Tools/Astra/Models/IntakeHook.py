import bpy
import math
import random

random.seed(73194)

# IntakeHook
# All construction dimensions below are millimetres.
# The finished mesh uses metres, with its origin at the grating centre.

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt

vertices = []
faces = []
face_detail = []
vertex_normals = []
grip_weights = []
weld_weights = []
face_normal_overrides = {}


def unit(v):
    length = sqrt(sum(a * a for a in v))
    return tuple(a / length for a in v)


def vertex(position, normal, grip=0.0, weld=0.0):
    index = len(vertices)
    vertices.append(tuple(a * 0.001 for a in position))
    vertex_normals.append(unit(normal))
    grip_weights.append(grip)
    weld_weights.append(weld)
    return index


def face(indices, detail=0.9, normals=None):
    index = len(faces)
    faces.append(tuple(indices))
    face_detail.append(detail)
    if normals is not None:
        face_normal_overrides[index] = normals


def bridge(a, b, reverse=False, detail=0.9):
    assert len(a) == len(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        polygon = (a[i], a[j], b[j], b[i])
        if reverse:
            polygon = polygon[::-1]
        face(polygon, detail)


def cap(ring, normal, reverse=False, detail=0.8):
    indices = ring[::-1] if reverse else ring
    face(indices, detail, {i: normal for i in indices})


# --------------------------------------------------------------------------
# Galvanised hook and integrated welded T junction.
# The continuous junction shares its boundary vertices with both bars.
# --------------------------------------------------------------------------

BAR_SIDES = 12
BAR_RADIUS = 6.0
BAR_Y = 22.0
BEND_RADIUS = 16.0
BEND_START_Z = 92.0
WELD_WIDTH = 3.6


def vertical_ring(z, radius=BAR_RADIUS, normal_z=0.0):
    ring = []
    for i in range(BAR_SIDES):
        a = TAU * i / BAR_SIDES
        s, c = sin(a), cos(a)
        ring.append(vertex(
            (radius * s, BAR_Y + radius * c, z),
            (s, c, normal_z)
        ))
    return ring


# Rolled lower edge of the short bar.
bottom = vertical_ring(-22.0, 5.28, -1.55)
bottom_shoulder = vertical_ring(-21.28, 6.0, -0.12)

cap(bottom, (0.0, 0.0, -1.0), detail=0.7)
bridge(bottom, bottom_shoulder, reverse=True, detail=0.8)

lower_toe = []
upper_toe = []

for i in range(BAR_SIDES):
    a = TAU * i / BAR_SIDES
    s, c = sin(a), cos(a)
    x = BAR_RADIUS * s
    y = BAR_Y + BAR_RADIUS * c
    h = BAR_RADIUS * max(0.0, c) + WELD_WIDTH

    lower_toe.append(vertex((x, y, -h), (s, c, 0.0)))
    upper_toe.append(vertex((x, y, h), (s, c, 0.0)))

bridge(bottom_shoulder, lower_toe, reverse=True, detail=0.86)

# The rear half of the upright remains intact behind the stem.
# Two extra side vertices allow the weld to wrap around the saddle.
side_right = vertex(
    (BAR_RADIUS * sin(TAU / 3.0), BAR_Y - 3.0, 0.0),
    (sin(TAU / 3.0), -0.5, 0.0)
)
side_left = vertex(
    (-BAR_RADIUS * sin(TAU / 3.0), BAR_Y - 3.0, 0.0),
    (-sin(TAU / 3.0), -0.5, 0.0)
)

L = lower_toe
U = upper_toe

face((L[3], side_right, L[4]), 0.95)
face((side_right, U[3], U[4]), 0.95)

face((L[4], side_right, L[5]), 0.88)
face((side_right, U[4], U[5], L[5]), 0.88)

for i in (5, 6):
    face((L[i], U[i], U[i + 1], L[i + 1]), 0.82)

face((L[7], U[7], U[8], side_left), 0.88)
face((L[7], side_left, L[8]), 0.88)

face((L[8], side_left, L[9]), 0.95)
face((side_left, U[8], U[9]), 0.95)

saddle = [
    U[0], U[1], U[2], U[3],
    side_right,
    L[3], L[2], L[1], L[0],
    L[11], L[10], L[9],
    side_left,
    U[9], U[10], U[11]
]

# Raised, slightly uneven weld crown around the actual intersecting bars.
# Its irregularity describes deposited metal, with corrosion in the shader.
crown = []
quarter_angles = (0.0, 29.0, 55.0, 76.0)

for i in range(16):
    quadrant = i // 4
    step = i % 4

    if quadrant == 0:
        degrees = quarter_angles[step]
    elif quadrant == 1:
        degrees = 90.0 if step == 0 else 180.0 - quarter_angles[4 - step]
    elif quadrant == 2:
        degrees = 180.0 + quarter_angles[step]
    else:
        degrees = 270.0 if step == 0 else 360.0 - quarter_angles[4 - step]

    a = math.radians(degrees)
    s, c = sin(a), cos(a)
    deposit = 0.86 + random.uniform(-0.105, 0.105)
    radius = BAR_RADIUS + deposit

    crown.append(vertex(
        (radius * s, BAR_Y + radius * abs(c), radius * c),
        (s, abs(c), c),
        weld=1.0
    ))

bridge(saddle, crown, detail=1.0)


def stem_ring(end=False):
    ring = []
    for i in range(BAR_SIDES):
        a = TAU * i / BAR_SIDES
        s, c = sin(a), cos(a)
        y = 100.0 if end else BAR_Y + BAR_RADIUS * abs(c) + WELD_WIDTH
        ring.append(vertex(
            (BAR_RADIUS * s, y, BAR_RADIUS * c),
            (s, 0.0, c)
        ))
    return ring


stem_toe = stem_ring()
stem_end = stem_ring(end=True)

# Transition from the sixteen-sided saddle weld to the twelve-sided stem.
for quadrant in range(4):
    direction = 1 if quadrant % 2 == 0 else -1
    ci = 4 * quadrant if direction == 1 else 4 * (quadrant + 1)
    ti = 3 * quadrant if direction == 1 else 3 * (quadrant + 1)

    c = [crown[(ci + direction * j) % 16] for j in range(5)]
    t = [stem_toe[(ti + direction * j) % 12] for j in range(4)]

    polygons = [
        (c[0], c[1], t[1], t[0]),
        (c[1], c[2], t[2], t[1]),
        (c[2], c[3], t[3], t[2]),
        (c[3], c[4], t[3])
    ]

    for polygon in polygons:
        face(polygon if direction == 1 else polygon[::-1], 1.0)

# The stem's rear extent is the fused upright surface at y = 16 mm.
# Its forward end is buried in the solid handle.
bridge(stem_toe, stem_end, detail=0.88)
cap(stem_end, (0.0, 1.0, 0.0), detail=0.3)

# --------------------------------------------------------------------------
# Smooth 180-degree bend and blunt ground point.
# --------------------------------------------------------------------------

previous = upper_toe
bend_rings = []

for step in range(9):
    bend = PI * step / 8.0
    cb, sb = cos(bend), sin(bend)
    centre_y = BAR_Y - BEND_RADIUS + BEND_RADIUS * cb
    centre_z = BEND_START_Z + BEND_RADIUS * sb

    ring = []
    for i in range(BAR_SIDES):
        a = TAU * i / BAR_SIDES
        s, c = sin(a), cos(a)

        ring.append(vertex(
            (
                BAR_RADIUS * s,
                centre_y + BAR_RADIUS * c * cb,
                centre_z + BAR_RADIUS * c * sb
            ),
            (s, c * cb, c * sb)
        ))

    bridge(previous, ring, reverse=True, detail=0.98)
    bend_rings.append(ring)
    previous = ring


def descending_ring(z, radius, slope=0.0):
    ring = []
    for i in range(BAR_SIDES):
        a = TAU * i / BAR_SIDES
        s, c = sin(a), cos(a)
        ring.append(vertex(
            (radius * s, -10.0 - radius * c, z),
            (s, -c, -slope)
        ))
    return ring


tip_shoulder = descending_ring(88.65, 6.0)
tip_bevel = descending_ring(82.52, 1.72, 0.83)
tip_flat = descending_ring(82.0, 1.12, 2.6)

bridge(previous, tip_shoulder, reverse=True, detail=1.0)

# Separate loop normals preserve the change of angle where grinding begins.
ground_slope = (6.0 - 1.72) / (88.65 - 82.52)

for i in range(BAR_SIDES):
    j = (i + 1) % BAR_SIDES
    indices = (
        tip_shoulder[i], tip_bevel[i],
        tip_bevel[j], tip_shoulder[j]
    )

    normals = {}
    for k in (i, j):
        a = TAU * k / BAR_SIDES
        normals[tip_shoulder[k]] = unit(
            (sin(a), -cos(a), -ground_slope * 0.83)
        )
        normals[tip_bevel[k]] = unit(
            (sin(a), -cos(a), -ground_slope * 1.22)
        )

    face(indices, 1.0, normals)

bridge(tip_bevel, tip_flat, reverse=True, detail=1.0)
cap(tip_flat, (0.0, 0.0, -1.0), reverse=True, detail=1.0)

# --------------------------------------------------------------------------
# Solid red-painted T grip.
# Twenty radial sides and rounded, rolled-over end profiles.
# --------------------------------------------------------------------------

GRIP_SIDES = 20
GRIP_RADIUS = 12.0
END_RADIUS = 3.8
END_CENTRE = 45.0 - END_RADIUS
FLAT_RADIUS = GRIP_RADIUS - END_RADIUS

grip_rings = []

for end_sign, angles in (
    (-1.0, (90.0, 45.0, 0.0)),
    (1.0, (0.0, 45.0, 90.0))
):
    for degrees in angles:
        angle = math.radians(degrees)
        axial = sin(angle)
        radial = cos(angle)

        x = end_sign * (END_CENTRE + END_RADIUS * axial)
        radius = FLAT_RADIUS + END_RADIUS * radial

        ring = []
        for i in range(GRIP_SIDES):
            a = TAU * i / GRIP_SIDES
            c, s = cos(a), sin(a)

            ring.append(vertex(
                (x, 100.0 + radius * c, radius * s),
                (end_sign * axial, radial * c, radial * s),
                grip=1.0
            ))

        grip_rings.append(ring)

for i in range(len(grip_rings) - 1):
    bridge(grip_rings[i], grip_rings[i + 1], detail=1.0)

cap(grip_rings[0], (-1.0, 0.0, 0.0), reverse=True, detail=0.94)
cap(grip_rings[-1], (1.0, 0.0, 0.0), detail=0.94)

# --------------------------------------------------------------------------
# Validate topology and construct the single mesh.
# --------------------------------------------------------------------------

edge_usage = {}

for polygon in faces:
    assert len(set(polygon)) == len(polygon)
    for i, a in enumerate(polygon):
        b = polygon[(i + 1) % len(polygon)]
        key = (min(a, b), max(a, b))
        edge_usage.setdefault(key, []).append((a, b))

for key, uses in edge_usage.items():
    assert len(uses) == 2, ("Open or non-manifold edge", key)
    assert uses[0] == uses[1][::-1], ("Inconsistent winding", key)

triangle_count = sum(len(polygon) - 2 for polygon in faces)
assert triangle_count <= 700, triangle_count

mesh = bpy.data.meshes.new("IntakeHook")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for polygon in mesh.polygons:
    polygon.use_smooth = True

loop_normals = [None] * len(mesh.loops)

for polygon in mesh.polygons:
    overrides = face_normal_overrides.get(polygon.index, {})
    for loop_index in polygon.loop_indices:
        v = mesh.loops[loop_index].vertex_index
        loop_normals[loop_index] = overrides.get(v, vertex_normals[v])

mesh.normals_split_custom_set(loop_normals)

detail_attribute = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attribute.data.foreach_set("value", face_detail)

grip_attribute = mesh.attributes.new(
    name="grip_mask", type='FLOAT', domain='POINT'
)
grip_attribute.data.foreach_set("value", grip_weights)

weld_attribute = mesh.attributes.new(
    name="weld_crown", type='FLOAT', domain='POINT'
)
weld_attribute.data.foreach_set("value", weld_weights)

mesh.update()
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 700

obj = bpy.data.objects.new("IntakeHook", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

# --------------------------------------------------------------------------
# One bakeable surface material.
# Object-space coordinates are converted to millimetres for physical scales.
# --------------------------------------------------------------------------

material = bpy.data.materials.new("IntakeHook_WeatheredMarineSteel")
material.use_nodes = True
material.diffuse_color = (0.31, 0.035, 0.019, 1.0)

nodes = material.node_tree.nodes
links = material.node_tree.links
nodes.clear()

node_depths = {}
column_counts = {}


def node(kind, label=""):
    n = nodes.new(kind)
    if label:
        n.label = label
    return n


def plug(socket, value):
    if isinstance(value, (int, float, tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def math_node(operation, a, b=None, label=""):
    n = node("ShaderNodeMath", label)
    n.operation = operation
    plug(n.inputs[0], a)
    if b is not None:
        plug(n.inputs[1], b)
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


def inverse(a):
    return sub(1.0, a)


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


def smooth(value, low, high, label=""):
    n = node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    plug(n.inputs[0], value)
    n.inputs[1].default_value = low
    n.inputs[2].default_value = high
    n.inputs[3].default_value = 0.0
    n.inputs[4].default_value = 1.0
    return n.outputs[0]


def mix_float(factor, a, b, label=""):
    n = node("ShaderNodeMix", label)
    n.data_type = 'FLOAT'
    n.clamp_factor = True
    plug(n.inputs[0], factor)
    plug(n.inputs[2], a)
    plug(n.inputs[3], b)
    return n.outputs[0]


def color(r, g, b):
    return (r, g, b, 1.0)


def mix_color(factor, a, b, label=""):
    n = node("ShaderNodeMix", label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    plug(n.inputs[0], factor)
    plug(n.inputs[6], a)
    plug(n.inputs[7], b)
    return n.outputs[2]


def vector_math(operation, a, b=None, label=""):
    n = node("ShaderNodeVectorMath", label)
    n.operation = operation
    plug(n.inputs[0], a)
    if b is not None:
        plug(n.inputs[1], b)
    if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
        return n.outputs['Value']
    return n.outputs['Vector']


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")
    plug(n.inputs[0], x)
    plug(n.inputs[1], y)
    plug(n.inputs[2], z)
    return n.outputs[0]


def noise(vector, scale, detail, roughness, distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    plug(n.inputs['Vector'], vector)
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = roughness
    n.inputs['Distortion'].default_value = distortion
    return n.outputs['Fac']


def attribute(name):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs['Fac']


tex = node("ShaderNodeTexCoord", "Local coordinates")
position = vector_math(
    'MULTIPLY', tex.outputs['Object'], (1000.0, 1000.0, 1000.0),
    "Millimetres"
)

separate = node("ShaderNodeSeparateXYZ")
plug(separate.inputs[0], position)
x, y, z = separate.outputs[0], separate.outputs[1], separate.outputs[2]

abs_x = absolute(x)
abs_z = absolute(z)
grip = attribute("grip_mask")
weld = attribute("weld_crown")

# Independent frequencies keep the corrosion, pigment and grain irregular.
broad = noise(position, 0.073, 3.1, 0.63, 0.24, "Weather exposure")
patch = noise(position, 0.236, 4.2, 0.69, 0.34, "Oxidation islands")
chips = noise(position, 1.08, 3.1, 0.67, 0.21, "Broken coating")
grain = noise(position, 4.8, 2.4, 0.59, 0.0, "Fine metal grain")
micro = noise(position, 13.0, 1.7, 0.54, 0.0, "Surface tooth")

# Fine scratches parallel to the handle, with a second oblique wear field.
handle_vector = vector_math(
    'MULTIPLY', position, (0.119, 3.7, 3.7), "Axial abrasion"
)
handle_lines = noise(
    handle_vector, 1.0, 2.3, 0.57, 0.18, "Long paint scratches"
)
scratch_mask = smooth(handle_lines, 0.654, 0.724, "Narrow scratches")

oblique_vector = combine(
    add(mul(x, 0.32), mul(z, 0.21)),
    add(mul(y, 3.2), mul(x, 0.43)),
    sub(mul(z, 3.9), mul(x, 0.84))
)
oblique_lines = noise(oblique_vector, 1.0, 2.0, 0.58, 0.12)
cross_scratches = smooth(oblique_lines, 0.694, 0.764)

# Stem and joint contact masks.
joint_distance = vector_math(
    'DISTANCE', position, (0.0, 22.0, 0.0), "Distance to weld"
)
joint_region = product(
    inverse(smooth(joint_distance, 8.1, 16.5)),
    smooth(y, 15.8, 22.1)
)

bead_body = smooth(weld, 0.025, 0.32, "Deposited weld")
bead_high = smooth(weld, 0.39, 0.95, "Weld crown")
weld_toes = product(
    joint_region,
    inverse(smooth(weld, 0.05, 0.65))
)

stem_radius = vector_math('LENGTH', combine(x, 0.0, z))
neck_distance = absolute(sub(stem_radius, 6.0))

grip_joint = product(
    inverse(smooth(neck_distance, 0.55, 4.4)),
    smooth(y, 84.0, 87.7),
    inverse(smooth(y, 89.0, 94.1))
)

stem_socket = product(
    smooth(y, 83.7, 88.7),
    inverse(grip)
)

contact = maximum(grip_joint, stem_socket)

# The ground point is exposed steel with directional machining marks.
tip_region = product(
    inverse(smooth(y, -3.5, 0.5)),
    inverse(smooth(z, 88.4, 91.1)),
    smooth(z, 79.0, 81.8)
)
tip_bright = product(
    tip_region,
    inverse(smooth(z, 82.5, 88.7))
)

grind_vector = vector_math(
    'MULTIPLY', position, (0.44, 0.58, 8.7), "Grinding direction"
)
grind_lines = noise(grind_vector, 1.0, 2.1, 0.58, 0.09)

# --------------------------------------------------------------------------
# Galvanised zinc, worn steel, heat-darkened weld and local rust.
# --------------------------------------------------------------------------

zinc_cells = node("ShaderNodeTexVoronoi", "Galvanised zinc spangle")
zinc_cells.voronoi_dimensions = '3D'
zinc_cells.feature = 'F1'
zinc_cells.distance = 'EUCLIDEAN'
plug(zinc_cells.inputs['Vector'], position)
zinc_cells.inputs['Scale'].default_value = 1.14
zinc_cells.inputs['Randomness'].default_value = 0.96

spangle_bw = node("ShaderNodeRGBToBW")
plug(spangle_bw.inputs[0], zinc_cells.outputs['Color'])
spangle = spangle_bw.outputs[0]

zinc_variation = total(
    mul(broad, 0.24),
    mul(patch, 0.36),
    mul(spangle, 0.23),
    mul(grain, 0.17)
)

zinc_color = mix_color(
    smooth(zinc_variation, 0.275, 0.745),
    color(0.181, 0.202, 0.216),
    color(0.475, 0.509, 0.518),
    "Mottled zinc"
)

weld_color = mix_color(
    smooth(patch, 0.28, 0.72),
    color(0.108, 0.104, 0.091),
    color(0.329, 0.323, 0.296),
    "Heat-affected metal"
)
weld_color = mix_color(
    mul(bead_high, 0.48),
    weld_color,
    color(0.414, 0.422, 0.409)
)

steel_color = mix_color(
    maximum(bead_body, mul(joint_region, 0.34)),
    zinc_color,
    weld_color
)

rust_distribution = total(
    mul(broad, 0.28),
    mul(patch, 0.43),
    mul(chips, 0.21),
    mul(grain, 0.08),
    mul(joint_region, 0.093),
    mul(weld_toes, 0.124),
    mul(contact, 0.115),
    mul(bead_high, -0.076)
)

rust = product(
    smooth(rust_distribution, 0.639, 0.701, "Brown oxide deposits"),
    inverse(tip_region)
)

rust_halo = product(
    smooth(rust_distribution, 0.583, 0.691),
    inverse(tip_region)
)

rust_color = mix_color(
    smooth(total(mul(patch, 0.54), mul(chips, 0.46)), 0.32, 0.68),
    color(0.054, 0.019, 0.008),
    color(0.305, 0.096, 0.025),
    "Deep and fresh iron oxide"
)

steel_color = mix_color(
    mul(rust_halo, 0.33),
    steel_color,
    color(0.169, 0.094, 0.047)
)
steel_color = mix_color(rust, steel_color, rust_color)

ground_color = mix_color(
    smooth(grind_lines, 0.29, 0.73),
    color(0.389, 0.414, 0.428),
    color(0.655, 0.677, 0.679),
    "Bright ground steel"
)
steel_color = mix_color(tip_region, steel_color, ground_color)

steel_metallic = mix_float(
    bead_body, 0.81, 0.88
)
steel_metallic = mix_float(
    rust, steel_metallic, 0.075
)
steel_metallic = mix_float(
    tip_region, steel_metallic, 0.965
)

steel_roughness = total(
    0.265,
    mul(patch, 0.182),
    mul(grain, 0.073),
    mul(joint_region, 0.036)
)
steel_roughness = mix_float(
    rust, steel_roughness, 0.738
)
steel_roughness = mix_float(
    tip_region, steel_roughness,
    add(0.185, mul(grind_lines, 0.112))
)

# --------------------------------------------------------------------------
# Aged red enamel grip with palm polishing and exposed edge steel.
# --------------------------------------------------------------------------

rim = smooth(abs_x, 39.8, 44.9, "Rounded end wear")
end_face = smooth(abs_x, 44.1, 44.98)

palm = product(
    smooth(abs_x, 5.0, 17.0),
    inverse(smooth(abs_x, 30.0, 43.0)),
    add(0.58, mul(broad, 0.63))
)

paint_variation = total(
    mul(broad, 0.43),
    mul(patch, 0.32),
    mul(chips, 0.15),
    mul(grain, 0.10)
)

red_paint = mix_color(
    smooth(paint_variation, 0.285, 0.701),
    color(0.158, 0.0095, 0.0055),
    color(0.427, 0.037, 0.019),
    "Weathered red enamel"
)

fade = product(
    smooth(broad, 0.38, 0.71),
    inverse(mul(palm, 0.46))
)
red_paint = mix_color(
    mul(fade, 0.25),
    red_paint,
    color(0.425, 0.076, 0.045)
)

paint_breakup = total(
    mul(broad, 0.22),
    mul(patch, 0.32),
    mul(chips, 0.34),
    mul(grain, 0.12),
    mul(rim, 0.122),
    mul(palm, 0.052),
    mul(scratch_mask, 0.143),
    mul(cross_scratches, 0.111),
    mul(grip_joint, 0.093),
    mul(end_face, -0.031)
)

exposed = smooth(paint_breakup, 0.647, 0.683, "Scuffed-through finish")
primer = smooth(paint_breakup, 0.609, 0.655, "Worn primer margin")

undercoat = mix_color(
    patch,
    color(0.100, 0.047, 0.027),
    color(0.249, 0.124, 0.063)
)

rubbed_metal = mix_color(
    smooth(total(mul(grain, 0.5), mul(patch, 0.5)), 0.34, 0.67),
    color(0.171, 0.172, 0.159),
    color(0.459, 0.466, 0.448),
    "Exposed grip steel"
)

grip_oxide = product(
    exposed,
    smooth(total(mul(patch, 0.65), mul(chips, 0.35)), 0.555, 0.66),
    inverse(mul(palm, 0.69))
)

grip_color = mix_color(primer, red_paint, undercoat)
grip_color = mix_color(exposed, grip_color, rubbed_metal)
grip_color = mix_color(grip_oxide, grip_color, rust_color)

grip_metallic = mix_float(exposed, 0.012, 0.85)
grip_metallic = mix_float(grip_oxide, grip_metallic, 0.055)

paint_roughness = total(
    0.345,
    mul(broad, 0.171),
    mul(grain, 0.082),
    mul(palm, -0.156)
)

grip_roughness = mix_float(
    exposed, paint_roughness, add(0.25, mul(chips, 0.154))
)
grip_roughness = mix_float(
    grip_oxide, grip_roughness, 0.716
)

# --------------------------------------------------------------------------
# Shared salt residue, ingrained dirt and wet surface variation.
# --------------------------------------------------------------------------

base_color = mix_color(grip, steel_color, grip_color, "Steel and painted grip")
metallic = mix_float(grip, steel_metallic, grip_metallic)
roughness = mix_float(grip, steel_roughness, grip_roughness)

corner = maximum(contact, weld_toes)

dirt_field = total(
    mul(broad, 0.49),
    mul(patch, 0.29),
    mul(chips, 0.22),
    mul(corner, 0.187),
    mul(grip_joint, 0.118)
)

dirt = product(
    smooth(dirt_field, 0.565, 0.745, "Ingrained grime"),
    inverse(mul(tip_bright, 0.92))
)

dirt_color = mix_color(
    patch,
    color(0.018, 0.021, 0.017),
    color(0.070, 0.062, 0.043)
)
base_color = mix_color(mul(dirt, 0.73), base_color, dirt_color)
metallic = mix_float(mul(dirt, 0.77), metallic, 0.025)
roughness = mix_float(mul(dirt, 0.68), roughness, 0.585)

salt_field = total(
    mul(patch, 0.29),
    mul(chips, 0.31),
    mul(grain, 0.27),
    mul(micro, 0.13),
    mul(corner, 0.119),
    mul(rust_halo, 0.032)
)

salt = product(
    smooth(salt_field, 0.622, 0.687, "Crystalline salt residue"),
    inverse(mul(tip_region, 0.92)),
    inverse(product(grip, palm, 0.79))
)

salt_color = mix_color(
    grain,
    color(0.339, 0.357, 0.328),
    color(0.695, 0.704, 0.648)
)
base_color = mix_color(mul(salt, 0.74), base_color, salt_color)
metallic = mix_float(salt, metallic, 0.015)
roughness = mix_float(salt, roughness, 0.755)

wetness = product(
    smooth(broad, 0.394, 0.619, "Patchy dampness"),
    inverse(mul(salt, 0.94)),
    inverse(mul(dirt, 0.36))
)

roughness = maximum(
    0.142,
    sub(roughness, mul(wetness, 0.082))
)

# Fine texture relief is supplied exclusively through the normal input.
zinc_height = total(
    mul(grain, 0.28),
    mul(micro, 0.16),
    mul(spangle, 0.083),
    mul(rust, 0.42),
    mul(chips, 0.12)
)
zinc_height = mix_float(
    tip_region, zinc_height,
    total(mul(grind_lines, 0.25), mul(micro, 0.12))
)

paint_height = total(
    mul(grain, 0.16),
    mul(micro, 0.105),
    mul(chips, 0.076),
    mul(inverse(exposed), 0.49),
    mul(scratch_mask, -0.079),
    mul(cross_scratches, -0.047),
    mul(grip_oxide, 0.24)
)

height = total(
    mix_float(grip, zinc_height, paint_height),
    mul(salt, 0.27),
    mul(dirt, 0.085)
)

bump = node("ShaderNodeBump", "Marine wear microrelief")
bump.inputs['Strength'].default_value = 0.52
bump.inputs['Distance'].default_value = 0.000105
plug(bump.inputs['Height'], height)

principled = node("ShaderNodeBsdfPrincipled", "IntakeHook surface")
plug(principled.inputs['Base Color'], base_color)
plug(principled.inputs['Metallic'], metallic)
plug(principled.inputs['Roughness'], roughness)
plug(principled.inputs['Normal'], bump.outputs['Normal'])

output = node("ShaderNodeOutputMaterial", "Material output")
links.new(principled.outputs['BSDF'], output.inputs['Surface'])
output.is_active_output = True

# Arrange the procedural graph by dependency depth.
def dependency_depth(n):
    key = n.as_pointer()
    if key in node_depths:
        return node_depths[key]

    parents = [
        link.from_node
        for socket in n.inputs
        for link in socket.links
    ]
    depth = 0 if not parents else 1 + max(
        dependency_depth(parent) for parent in parents
    )
    node_depths[key] = depth
    return depth


for n in nodes:
    depth = dependency_depth(n)
    row = column_counts.get(depth, 0)
    n.location = (depth * 245.0, -row * 330.0)
    n.width = 205.0
    column_counts[depth] = row + 1

mesh.materials.append(material)

for polygon in mesh.polygons:
    polygon.material_index = 0

mesh.update()
