import bpy
import math
import random
from mathutils import Vector

random.seed(731904)

# DieRed: DieBone in red with cream spots, colours swapped by script
# Dimensions 90 x 90 x 90 mm, centred on the object origin.
# Explicit rounded topology, 200 vertices and 396 triangles.
# All pip relief and surface wear are procedural.

NAME = "DieRed"
HALF = 0.045
RADIUS = 0.010
CORE = HALF - RADIUS

vertices = []
normals = []
faces = []

signs = [
    (x, y, z)
    for x in (-1, 1)
    for y in (-1, 1)
    for z in (-1, 1)
]

poles = {}
arcs = {}


def corner_vertex(sign, direction):
    unit = Vector(direction).normalized()
    normal = Vector(tuple(sign[i] * unit[i] for i in range(3)))
    position = Vector(tuple(
        sign[i] * CORE + RADIUS * normal[i]
        for i in range(3)
    ))
    index = len(vertices)
    vertices.append(position)
    normals.append(tuple(normal))
    return index


def surface(indices):
    indices = list(indices)
    a, b, c = (vertices[i] for i in indices[:3])
    outward = (b - a).cross(c - a)
    if outward.dot(a + b + c) < 0.0:
        indices.reverse()
    faces.append(tuple(indices))


# Each spherical corner has six segments along each quarter-circle
# boundary and a concentric arrangement of interior vertices.
for sign in signs:
    tips = []
    inner_tips = []
    inner_mids = []

    for axis in range(3):
        direction = [0.0, 0.0, 0.0]
        direction[axis] = 1.0
        tips.append(corner_vertex(sign, direction))

        direction = [0.345, 0.345, 0.345]
        direction[axis] = 1.0
        inner_tips.append(corner_vertex(sign, direction))

    for axis in range(3):
        other = (axis + 2) % 3
        direction = [1.0, 1.0, 1.0]
        direction[other] = 0.435
        inner_mids.append(corner_vertex(sign, direction))

    centre = corner_vertex(sign, (1.0, 1.0, 1.0))
    poles[sign] = tips

    for axis in range(3):
        following = (axis + 1) % 3
        arc = [tips[axis]]

        for step in range(1, 6):
            angle = step * math.pi / 12.0
            direction = [0.0, 0.0, 0.0]
            direction[axis] = math.cos(angle)
            direction[following] = math.sin(angle)
            arc.append(corner_vertex(sign, direction))

        arc.append(tips[following])
        arcs[(sign, axis)] = arc

        a = inner_tips[axis]
        b = inner_mids[axis]
        c = inner_tips[following]

        surface((a, arc[0], arc[1]))
        surface((a, arc[1], arc[2]))
        surface((a, arc[2], b))
        surface((b, arc[2], arc[3]))
        surface((b, arc[3], arc[4]))
        surface((b, arc[4], c))
        surface((c, arc[4], arc[5]))
        surface((c, arc[5], arc[6]))
        surface((a, b, centre))
        surface((b, c, centre))


# Twelve cylindrical edge transitions.
for axis in range(3):
    longitudinal = (axis + 2) % 3

    for sign in signs:
        if sign[longitudinal] != -1:
            continue

        opposite = list(sign)
        opposite[longitudinal] = 1
        opposite = tuple(opposite)

        start = arcs[(sign, axis)]
        end = arcs[(opposite, axis)]

        for step in range(6):
            surface((
                start[step],
                start[step + 1],
                end[step + 1],
                end[step],
            ))


# Six undisturbed planar playing faces.
for axis in range(3):
    u = (axis + 1) % 3
    v = (axis + 2) % 3

    for side in (-1, 1):
        indices = []

        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            sign = [0, 0, 0]
            sign[axis] = side
            sign[u] = su
            sign[v] = sv
            indices.append(poles[tuple(sign)][axis])

        surface(indices)


mesh = bpy.data.meshes.new(NAME + "_Mesh")
mesh.from_pydata([tuple(v) for v in vertices], [], faces)
mesh.update()

for polygon in mesh.polygons:
    polygon.use_smooth = True

# Analytic normals keep the broad faces flat while blending smoothly
# into the cylindrical edges and spherical corners.
mesh.normals_split_custom_set([
    normals[loop.vertex_index] for loop in mesh.loops
])

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.vertices) == 200
assert len(mesh.loop_triangles) == 396

# Verify that every edge belongs to exactly two oppositely wound faces.
edge_uses = {}
for face in faces:
    for i, a in enumerate(face):
        b = face[(i + 1) % len(face)]
        key = (min(a, b), max(a, b))
        edge_uses.setdefault(key, []).append((a, b))

assert all(
    len(uses) == 2 and uses[0] == uses[1][::-1]
    for uses in edge_uses.values()
)

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)


# -------------------------------------------------------------------
# Aged bone-resin material
# -------------------------------------------------------------------

material = bpy.data.materials.new("DieRed_Aged_Ivory")
material.use_nodes = True
material.diffuse_color = (0.67, 0.54, 0.355, 1.0)
material.metallic = 0.0
material.roughness = 0.415
mesh.materials.append(material)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()


def node(kind, label=""):
    n = nodes.new(kind)
    if label:
        n.label = label
    return n


def connect(value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def scalar(operation, a, b=None, label="", clamp=False):
    n = node("ShaderNodeMath", label)
    n.operation = operation
    n.use_clamp = clamp
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    return n.outputs[0]


def add(a, b, label=""):
    return scalar("ADD", a, b, label)


def sub(a, b, label=""):
    return scalar("SUBTRACT", a, b, label)


def mul(a, b, label=""):
    return scalar("MULTIPLY", a, b, label)


def minimum(a, b, label=""):
    return scalar("MINIMUM", a, b, label)


def maximum(a, b, label=""):
    return scalar("MAXIMUM", a, b, label)


def power(a, b, label=""):
    return scalar("POWER", a, b, label)


def saturate(a, label=""):
    return scalar("MULTIPLY", a, 1.0, label, True)


def smooth(value, low, high, start=0.0, end=1.0, label=""):
    n = node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    connect(value, n.inputs["Value"])
    n.inputs["From Min"].default_value = low
    n.inputs["From Max"].default_value = high
    n.inputs["To Min"].default_value = start
    n.inputs["To Max"].default_value = end
    return n.outputs["Result"]


def vector_math(operation, a, b=None, label=""):
    n = node("ShaderNodeVectorMath", label)
    n.operation = operation
    connect(a, n.inputs[0])

    if b is not None:
        if operation == 'SCALE':
            connect(b, n.inputs["Scale"])
        else:
            connect(b, n.inputs[1])

    if operation in {'DISTANCE', 'DOT_PRODUCT', 'LENGTH'}:
        return n.outputs["Value"]

    return n.outputs["Vector"]


def noise(coordinates, scale, detail, roughness, distortion=0.0,
          label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    n.noise_type = 'FBM'
    n.normalize = True
    connect(coordinates, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]


def mix_color(factor, first, second, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    n.use_clamp = False
    connect(factor, n.inputs[0])
    connect(first, n.inputs[1])
    connect(second, n.inputs[2])
    return n.outputs[0]


def mix_value(factor, first, second, label=""):
    n = node("ShaderNodeMix", label)
    n.data_type = 'FLOAT'
    n.clamp_factor = True
    connect(factor, n.inputs[0])
    connect(first, n.inputs[2])
    connect(second, n.inputs[3])
    return n.outputs[0]


def rotate_coordinates(coordinates, angles, label):
    n = node("ShaderNodeVectorRotate", label)
    n.rotation_type = 'EULER_XYZ'
    connect(coordinates, n.inputs["Vector"])
    n.inputs["Center"].default_value = (0.0, 0.0, 0.0)
    n.inputs["Rotation"].default_value = angles
    return n.outputs["Vector"]


def minimum_tree(values):
    current = list(values)
    while len(current) > 1:
        following = []
        for i in range(0, len(current), 2):
            if i + 1 < len(current):
                following.append(minimum(
                    current[i], current[i + 1], "Nearest pip"
                ))
            else:
                following.append(current[i])
        current = following
    return current[0]


output = node("ShaderNodeOutputMaterial", "Opaque material output")
principled = node("ShaderNodeBsdfPrincipled", "Worn bone and carbon inlay")
principled.inputs["Metallic"].default_value = 0.0
links.new(principled.outputs["BSDF"], output.inputs["Surface"])

coordinates = node("ShaderNodeTexCoord", "Die local coordinates")
coordinates.object = obj

# All procedural dimensions below are expressed in millimetres.
mm = vector_math(
    'SCALE', coordinates.outputs["Object"], 1000.0,
    "Object coordinates in millimetres"
)


# -------------------------------------------------------------------
# Exact pip placement
# -------------------------------------------------------------------

P = 20.0
F = 45.0
PIP_RADIUS = 7.5

pip_centres = []

# +Z, one.
pip_centres.append((0.0, 0.0, F))

# -Y, two.
pip_centres.extend((
    (-P, -F, -P),
    ( P, -F,  P),
))

# -X, three.
pip_centres.extend((
    (-F,  P, -P),
    (-F, 0.0, 0.0),
    (-F, -P,  P),
))

# +X, four.
for y in (-P, P):
    for z in (-P, P):
        pip_centres.append((F, y, z))

# +Y, five.
for x in (-P, P):
    for z in (-P, P):
        pip_centres.append((x, F, z))
pip_centres.append((0.0, F, 0.0))

# -Z, six in two rows of three.
for y in (-P, P):
    for x in (-P, 0.0, P):
        pip_centres.append((x, y, -F))

assert len(pip_centres) == 21
assert len(set(pip_centres)) == 21

# Three-dimensional distances give exact circular profiles on each
# playing face without projection seams or marks on adjacent faces.
distances = [
    vector_math('DISTANCE', mm, centre, "Circular pip distance")
    for centre in pip_centres
]

distance = minimum_tree(distances)

ink = smooth(
    distance, PIP_RADIUS - 0.09, PIP_RADIUS + 0.09,
    1.0, 0.0, "Crisp carbon inlay boundary"
)

radial = mul(distance, 1.0 / PIP_RADIUS, "Normalised pip radius")
radial_squared = mul(radial, radial)

dish = power(
    maximum(0.0, sub(1.0, radial_squared)),
    1.38,
    "Smooth shallow concave profile"
)

inner_rim = mul(
    ink,
    smooth(distance, 5.65, 7.42),
    "Dirt retained inside the lip"
)

rim_band = mul(
    smooth(distance, 6.90, 7.40),
    smooth(distance, 7.48, 8.03, 1.0, 0.0),
    "Narrow worn depression lip"
)


# -------------------------------------------------------------------
# Irregular ageing and handling
# -------------------------------------------------------------------

offset = tuple(random.uniform(-350.0, 350.0) for _ in range(3))
weather_coords = vector_math(
    'ADD', mm, offset, "Asymmetric weathering coordinates"
)

cloud = noise(
    weather_coords, 0.039, 4.2, 0.58, 0.28,
    "Age variation through the resin"
)

stain = noise(
    weather_coords, 0.183, 4.0, 0.61, 0.17,
    "Accumulated handling stains"
)

grain = noise(
    weather_coords, 2.35, 2.3, 0.59, 0.06,
    "Fine bone grain"
)

micro = noise(
    weather_coords, 6.1, 1.8, 0.56, 0.0,
    "Microscopic surface tooth"
)

patch = smooth(
    add(mul(cloud, 0.57), mul(stain, 0.43)),
    0.385, 0.635,
    label="Uneven handling exposure"
)

# The second-largest absolute coordinate measures proximity to an
# edge, including the true rounded regions, without a UV projection.
absolute = vector_math('ABSOLUTE', mm, label="Distance from centre")
separate = node("ShaderNodeSeparateXYZ", "Local axial distances")
connect(absolute, separate.inputs["Vector"])
x, y, z = separate.outputs[0], separate.outputs[1], separate.outputs[2]

edge_coordinate = maximum(
    minimum(x, y),
    maximum(minimum(y, z), minimum(z, x)),
    "Second-largest axial distance"
)

corner_coordinate = minimum(
    x, minimum(y, z), "Three-axis corner proximity"
)

edge_variation = add(
    mul(sub(cloud, 0.5), 15.0),
    mul(sub(stain, 0.5), 5.5)
)

edge_mask = smooth(
    add(edge_coordinate, edge_variation),
    26.3, 41.5,
    label="Gradual handling wear toward edges"
)

corners = smooth(
    add(corner_coordinate, mul(sub(cloud, 0.5), 8.0)),
    27.0, 39.7,
    label="Worn corner regions"
)

handling = mul(
    edge_mask,
    add(0.47, mul(patch, 0.53)),
    "Uneven oil-darkened edge wear"
)

polish = saturate(
    add(mul(handling, 0.88), mul(corners, 0.16)),
    "Hand-polished high points"
)

pore_mask = smooth(
    grain, 0.641, 0.755,
    label="Sparse resin pores"
)

deep_pores = mul(
    pore_mask,
    smooth(stain, 0.43, 0.65),
    "Dirt caught in small imperfections"
)

age_stains = mul(
    smooth(stain, 0.527, 0.704),
    add(0.23, mul(patch, 0.77)),
    "Patchy absorbed grime"
)


# -------------------------------------------------------------------
# Fine directional scratches in the baked material
# -------------------------------------------------------------------

def scratch_field(angles, stretch, threshold, seed_offset, label):
    rotated = rotate_coordinates(weather_coords, angles, label)
    stretched = vector_math(
        'MULTIPLY', rotated, stretch,
        "Anisotropic scratch scale"
    )

    shifted = vector_math(
        'ADD', stretched, seed_offset,
        "Independent abrasion pattern"
    )

    fine_lines = noise(
        shifted, 1.0, 0.7, 0.46, 0.065,
        "Fine interrupted abrasion"
    )

    return smooth(
        fine_lines, threshold, threshold + 0.082,
        label="Hairline abrasion mask"
    )


scratch_a = scratch_field(
    (0.43, -0.78, 0.19),
    (0.105, 0.155, 2.75),
    0.678,
    (17.9, -43.7, 12.2),
    "Oblique handling scratches"
)

scratch_b = scratch_field(
    (-0.84, 0.37, 1.16),
    (0.17, 0.091, 3.15),
    0.699,
    (-58.6, 19.3, 83.5),
    "Crosswise fine scratches"
)

scratch_c = scratch_field(
    (1.21, 0.76, -0.47),
    (0.078, 0.13, 2.05),
    0.713,
    (103.1, 46.8, -28.4),
    "Occasional longer scuffs"
)

scratch_group = maximum(
    scratch_a,
    maximum(mul(scratch_b, 0.86), mul(scratch_c, 0.74))
)

scratch_breakup = smooth(
    noise(weather_coords, 0.36, 2.4, 0.58, 0.22,
          "Interrupted scratch coverage"),
    0.377, 0.613
)

scratches = mul(
    scratch_group,
    add(0.24, mul(scratch_breakup, 0.76)),
    "Broken hairline scratches"
)

scratch_dirt = mul(
    scratches,
    smooth(stain, 0.425, 0.592),
    "Older grime-filled scratches"
)

fresh_scratches = mul(
    scratches,
    smooth(stain, 0.421, 0.595, 1.0, 0.0),
    "Lighter exposed scratch edges"
)


# -------------------------------------------------------------------
# Salt residues and dimple contamination
# -------------------------------------------------------------------

salt_grain = noise(
    weather_coords, 3.75, 2.3, 0.63, 0.13,
    "Granular dried salt"
)

salt_particles = smooth(
    salt_grain, 0.648, 0.747,
    label="Small salt deposits"
)

salt_retention = saturate(
    add(
        add(mul(inner_rim, 0.83), mul(corners, 0.64)),
        add(mul(deep_pores, 0.55), mul(scratches, 0.31))
    ),
    "Salt retained at lips and imperfections"
)

salt = mul(
    mul(salt_particles, salt_retention),
    smooth(cloud, 0.36, 0.627),
    "Irregular traces of sea salt"
)

dimple_dirt = saturate(
    add(
        mul(inner_rim, add(0.22, mul(patch, 0.66))),
        mul(dish, mul(age_stains, 0.57))
    ),
    "Dark deposits in the shallow bowls"
)


# -------------------------------------------------------------------
# Base colour in scene-linear values
# -------------------------------------------------------------------

bone = mix_color(
    smooth(cloud, 0.273, 0.727),
    (0.235, 0.012, 0.010, 1.0),
    (0.395, 0.026, 0.019, 1.0),
    "Old cream-coloured bone resin"
)

bone = mix_color(
    mul(age_stains, 0.27),
    bone,
    (0.120, 0.010, 0.008, 1.0),
    "Absorbed amber staining"
)

bone = mix_color(
    mul(handling, 0.56),
    bone,
    (0.130, 0.010, 0.008, 1.0),
    "Darkened handled edges"
)

bone = mix_color(
    mul(corners, 0.135),
    bone,
    (0.310, 0.052, 0.036, 1.0),
    "Long-term corner wear"
)

bone = mix_color(
    mul(deep_pores, 0.43),
    bone,
    (0.060, 0.008, 0.006, 1.0),
    "Fine embedded dirt"
)

bone = mix_color(
    mul(grain, 0.068),
    bone,
    (0.480, 0.060, 0.042, 1.0),
    "Subtle mineral grain"
)

carbon = mix_color(
    smooth(stain, 0.286, 0.705),
    (0.610, 0.500, 0.320, 1.0),
    (0.760, 0.660, 0.470, 1.0),
    "Aged near-black pigment"
)

carbon = mix_color(
    mul(dimple_dirt, 0.63),
    carbon,
    (0.300, 0.190, 0.105, 1.0),
    "Warm grime inside black dimples"
)

carbon = mix_color(
    mul(deep_pores, 0.34),
    carbon,
    (0.330, 0.230, 0.130, 1.0),
    "Deep pigment speckling"
)

base_color = mix_color(
    ink, bone, carbon,
    "Precisely bounded round black spots"
)

base_color = mix_color(
    mul(rim_band, mul(patch, 0.16)),
    base_color,
    (0.080, 0.020, 0.012, 1.0),
    "Fine darkened lip"
)

base_color = mix_color(
    mul(scratch_dirt, 0.39),
    base_color,
    (0.123, 0.080, 0.046, 1.0),
    "Hairline embedded dirt"
)

base_color = mix_color(
    mul(fresh_scratches, 0.26),
    base_color,
    (0.600, 0.190, 0.140, 1.0),
    "Pale rubbed scratch edges"
)

base_color = mix_color(
    mul(salt, 0.54),
    base_color,
    (0.777, 0.751, 0.659, 1.0),
    "Sparse chalky salt residue"
)

connect(base_color, principled.inputs["Base Color"])


# -------------------------------------------------------------------
# Roughness
# -------------------------------------------------------------------

bone_roughness = add(
    0.365,
    add(mul(stain, 0.121), mul(sub(grain, 0.5), 0.093)),
    "Variable satin bone finish"
)

bone_roughness = sub(
    bone_roughness,
    mul(polish, 0.143),
    "Smooth rubbed edges"
)

bone_roughness = add(
    bone_roughness,
    mul(age_stains, 0.069),
    "Duller absorbed stains"
)

ink_roughness = add(
    0.302,
    add(mul(grain, 0.112), mul(dimple_dirt, 0.177)),
    "Black pigment with accumulated dirt"
)

roughness = mix_value(
    ink, bone_roughness, ink_roughness,
    "Bone and dimple roughness"
)

roughness = add(
    roughness,
    add(
        mul(scratches, 0.121),
        add(mul(deep_pores, 0.088), mul(salt, 0.251))
    ),
    "Abrasion and dried deposits"
)

roughness = minimum(
    0.81, maximum(0.235, roughness),
    "Physical roughness range"
)

connect(roughness, principled.inputs["Roughness"])


# -------------------------------------------------------------------
# Normal detail
# A single combined bump height represents signed physical depths
# in metres. The pip bowls are approximately 1.15 mm deep.
# -------------------------------------------------------------------

bowl_depth = mul(dish, 0.00115, "1.15 mm shallow dished relief")

grain_depth = mul(
    sub(grain, 0.5),
    mul(0.000014, sub(1.0, mul(polish, 0.51))),
    "Fine grain reduced on polished edges"
)

micro_depth = mul(
    sub(micro, 0.5), 0.0000045,
    "Microscopic resin texture"
)

scratch_depth = mul(
    scratches, 0.000024,
    "Shallow scratched grooves"
)

pore_depth = mul(
    deep_pores, 0.000026,
    "Small pitted imperfections"
)

lip_depth = mul(
    mul(rim_band, add(0.28, mul(stain, 0.72))),
    0.000017,
    "Slightly irregular dimple lip"
)

salt_height = mul(
    salt, 0.000032,
    "Fine raised salt grains"
)

surface_depth = add(
    bowl_depth,
    add(
        add(grain_depth, micro_depth),
        add(
            add(scratch_depth, pore_depth),
            sub(lip_depth, salt_height)
        )
    ),
    "Combined physical surface depth"
)

bump = node("ShaderNodeBump", "Dished pips and microscopic wear")
bump.invert = True
bump.inputs["Strength"].default_value = 1.0
bump.inputs["Distance"].default_value = 1.0
connect(surface_depth, bump.inputs["Height"])
connect(bump.outputs["Normal"], principled.inputs["Normal"])


# -------------------------------------------------------------------
# Arrange the shader graph by dependency depth.
# -------------------------------------------------------------------

depths = {n.name: 0 for n in nodes}

for n in reversed(list(nodes)):
    for socket in n.inputs:
        for link in socket.links:
            upstream = link.from_node
            depths[upstream.name] = max(
                depths[upstream.name],
                depths[n.name] + 1
            )

columns = {}
for n in nodes:
    columns.setdefault(depths[n.name], []).append(n)

for depth, column in columns.items():
    heights = []

    for n in column:
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            heights.append(640)
        elif n.bl_idname == "ShaderNodeTexNoise":
            heights.append(395)
        elif n.bl_idname == "ShaderNodeMapRange":
            heights.append(280)
        elif n.bl_idname == "ShaderNodeVectorRotate":
            heights.append(315)
        elif n.bl_idname == "ShaderNodeTexCoord":
            heights.append(310)
        elif n.bl_idname == "ShaderNodeVectorMath":
            heights.append(225)
        elif n.bl_idname == "ShaderNodeMixRGB":
            heights.append(215)
        else:
            heights.append(185)

    y_position = sum(heights) * 0.5

    for n, height in zip(column, heights):
        n.location = (-depth * 265.0, y_position)
        y_position -= height
        n.select = False

nodes.active = principled

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
