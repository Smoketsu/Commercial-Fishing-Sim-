import bpy
import math
import random

random.seed(731905)

# All construction dimensions are in millimetres.
# Longitudinal coordinate s runs from the point to the butt.
# The cutting edge is on the positive X side.

MM = 0.001
BLADE_LENGTH = 250.0
KNIFE_LENGTH = 390.0

vertices = []
faces = []
face_zones = []
face_smooth = []
sharp_edges = set()

# Rest-space coordinates and manufacturing details for procedural baking.
rest_coordinates = []
edge_distances = []
groove_weights = []
contact_weights = []


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def smoothstep(low, high, x):
    t = clamp((x - low) / (high - low))
    return t * t * (3.0 - 2.0 * t)


def signed_power(x, exponent):
    if abs(x) < 1.0e-10:
        return 0.0
    return math.copysign(abs(x) ** exponent, x)


def vertex(x, s, z, edge=0.0, groove=0.0, contact=0.0):
    index = len(vertices)
    vertices.append((x, s, z))
    rest_coordinates.append((x, s, z))
    edge_distances.append(edge)
    groove_weights.append(groove)
    contact_weights.append(contact)
    return index


def face(indices, zone=0.0, smooth=True):
    faces.append(tuple(indices))
    face_zones.append(float(zone))
    face_smooth.append(smooth)


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def join_rings(a, b, zones=None, creases=()):
    count = len(a)
    for j in range(count):
        k = (j + 1) % count
        zone = zones[j] if zones is not None else 0.0
        face((a[j], a[k], b[k], b[j]), zone)
    for j in creases:
        sharp(a[j], b[j])


def cap_ring(ring, center, start=False, zone=0.0):
    for j in range(len(ring)):
        k = (j + 1) % len(ring)
        if start:
            face((center, ring[k], ring[j]), zone, False)
        else:
            face((center, ring[j], ring[k]), zone, False)
        sharp(ring[j], ring[k])


# ---------------------------------------------------------------------
# Blade
# ---------------------------------------------------------------------
# A continuous distal taper, a softly crowned primary grind, a narrow
# secondary sharpening bevel, a finite edge land and broken spine corners.

def blade_spine(s):
    return (
        -10.80
        + 2.50 * (1.0 - s / 250.0)
        + 0.70 * math.sin(math.pi * s / 250.0)
        - 7.90 * math.exp(-s / 35.0)
    )


def blade_width(s):
    return (
        0.045 * s
        + 8.40 * (1.0 - math.exp(-s / 30.0))
        + 4.50 * (1.0 - math.exp(-s / 125.0))
    )


# The second coordinate cuts a small rounded sharpening relief immediately
# in front of the unsharpened root of the blade.
blade_stations = [
    (1.50,   0.00),
    (3.50,   0.00),
    (6.00,   0.00),
    (9.00,   0.00),
    (13.00,  0.00),
    (18.00,  0.00),
    (24.00,  0.00),
    (31.00,  0.00),
    (39.00,  0.00),
    (48.00,  0.00),
    (58.00,  0.00),
    (70.00,  0.00),
    (84.00,  0.00),
    (100.00, 0.00),
    (118.00, 0.00),
    (138.00, 0.00),
    (160.00, 0.00),
    (183.00, 0.00),
    (205.00, 0.00),
    (225.00, 0.00),
    (236.00, 0.00),
    (240.00, 0.00),
    (241.50, 0.00),
    (242.20, 0.09),
    (242.55, 0.33),
    (242.87, 0.84),
    (243.28, 1.25),
    (243.82, 1.45),
    (244.34, 1.45),
    (244.85, 1.30),
    (245.23, 1.00),
    (245.50, 0.68),
    (246.40, 0.68),
    (248.00, 0.68),
    (253.00, 0.68),
]

blade_rings = []

for s, relief in blade_stations:
    back = blade_spine(s)
    width = blade_width(s) - relief
    edge_x = back + width

    half_thickness = (
        0.75
        * (1.0 - math.exp(-s / 7.5))
        * (0.67 + 0.33 * smoothstep(0.0, 175.0, s))
    )

    root = smoothstep(241.70, 245.65, s)
    corner = min(0.105, width * 0.045, half_thickness * 0.27)
    land = min(0.54, width * 0.105)
    land = land * (1.0 - root) + corner * root

    h = half_thickness
    honed_height = min(0.155, h * 0.255)
    fine_edge = min(0.023, h * 0.057)

    # The primary bevel gradually runs out into the solid blade root.
    def grind_height(fraction):
        return h * (fraction + (1.0 - fraction) * root)

    profile = [
        (back,                    h - corner),
        (back + corner,           h),
        (back + width * 0.185,    h),
        (back + width * 0.295,    grind_height(0.936)),
        (back + width * 0.665,    grind_height(0.548)),
        (edge_x - land,           honed_height * (1.0 - root) + h * root),
        (edge_x,                  fine_edge * (1.0 - root) + (h - corner) * root),
    ]

    profile += [(x, -z) for x, z in reversed(profile)]

    ring = [
        vertex(x, s, z, edge=max(0.0, edge_x - x))
        for x, z in profile
    ]
    blade_rings.append(ring)

# Surface zones are stored on faces, so the small polished facets remain
# crisp without adding material slots or splitting the mesh.
blade_zones = [
    1.35, 1.0, 1.0, 1.0, 1.0, 2.0, 1.70,
    2.0, 1.0, 1.0, 1.0, 1.0, 1.35, 1.15,
]
blade_creases = (0, 1, 5, 6, 7, 8, 12, 13)

tip = vertex(blade_spine(0.0), 0.0, 0.0)

for j in range(14):
    k = (j + 1) % 14
    face((tip, blade_rings[0][k], blade_rings[0][j]), blade_zones[j])

for j in blade_creases:
    sharp(tip, blade_rings[0][j])

for i in range(len(blade_rings) - 1):
    s = blade_stations[i][0]
    zones = list(blade_zones)
    if s >= 242.87:
        zones[5] = 1.25
        zones[6] = 1.10
        zones[7] = 1.25
    join_rings(blade_rings[i], blade_rings[i + 1], zones, blade_creases)

root_s = blade_stations[-1][0]
root_width = blade_width(root_s) - blade_stations[-1][1]
root_center = vertex(
    blade_spine(root_s) + 0.5 * root_width,
    root_s,
    0.0,
    edge=0.5 * root_width,
)
cap_ring(blade_rings[-1], root_center, zone=1.0)


# ---------------------------------------------------------------------
# Injection-moulded grip
# ---------------------------------------------------------------------
# Station, spine-side limit, finger-side limit, half thickness,
# groove depth, retained salt weight.
#
# The guard, finger saddle, palm swell and hooked butt belong to a single
# continuous shell. The blade extends 3 mm into its closed front face.

grip_stations = [
    (0.00,   -11.85, 13.65,  6.20, 0.00, 0.00),
    (0.45,   -12.65, 16.30,  7.50, 0.00, 0.00),
    (1.45,   -13.50, 21.00,  8.65, 0.00, 0.00),
    (2.90,   -14.00, 24.80,  9.40, 0.00, 0.00),
    (4.50,   -14.30, 26.20,  9.75, 0.00, 0.00),
    (6.30,   -14.45, 26.60,  9.95, 0.00, 0.00),
    (8.00,   -14.50, 26.00, 10.00, 0.00, 0.00),
    (10.00,  -14.45, 24.30, 10.05, 0.00, 0.00),
    (12.00,  -14.38, 20.30, 10.06, 0.00, 0.00),
    (14.00,  -14.25, 16.65, 10.00, 0.00, 0.00),
    (16.50,  -14.05, 13.96,  9.96, 0.00, 0.00),

    (19.00,  -13.94, 12.60,  9.84, 0.00, 0.03),
    (19.55,  -13.92, 12.37,  9.82, 0.48, 0.94),
    (20.35,  -13.89, 12.14,  9.79, 0.51, 1.00),
    (20.95,  -13.88, 12.00,  9.78, 0.00, 0.04),

    (25.00,  -13.86, 11.50,  9.80, 0.00, 0.00),
    (30.00,  -14.02, 11.68, 10.14, 0.00, 0.00),
    (36.00,  -14.40, 12.35, 10.50, 0.00, 0.00),
    (44.00,  -15.03, 13.27, 11.00, 0.00, 0.00),
    (55.00,  -15.78, 14.20, 11.70, 0.00, 0.00),
    (67.00,  -16.32, 14.63, 12.22, 0.00, 0.00),
    (76.00,  -16.66, 14.55, 12.40, 0.00, 0.00),
    (85.00,  -16.62, 14.09, 12.20, 0.00, 0.00),
    (94.00,  -16.33, 13.24, 11.70, 0.00, 0.00),
    (102.00, -15.60, 12.36, 11.10, 0.00, 0.00),
    (109.00, -14.70, 11.80, 10.70, 0.00, 0.00),

    (115.00, -13.88, 11.82, 10.42, 0.00, 0.03),
    (115.55, -13.80, 11.86, 10.41, 0.45, 0.96),
    (116.45, -13.69, 11.96, 10.39, 0.47, 1.00),
    (117.00, -13.62, 12.02, 10.38, 0.00, 0.04),

    (121.00, -13.33, 13.36, 10.35, 0.00, 0.00),
    (124.00, -13.07, 15.85, 10.48, 0.00, 0.00),
    (126.00, -12.87, 19.00, 10.60, 0.00, 0.00),
    (128.00, -12.58, 21.28, 10.60, 0.00, 0.00),
    (130.00, -12.20, 22.55, 10.63, 0.00, 0.00),
    (132.00, -11.67, 22.96, 10.56, 0.00, 0.00),
    (134.00, -10.78, 22.50, 10.16, 0.00, 0.00),
    (136.00,  -9.40, 21.28,  9.36, 0.00, 0.00),
    (137.75,  -7.60, 19.40,  8.04, 0.00, 0.00),
    (139.00,  -5.60, 16.70,  6.36, 0.00, 0.00),
    (139.75,  -3.30, 13.88,  4.23, 0.00, 0.00),
    (140.00,  -0.80, 11.00,  2.20, 0.00, 0.00),
]

GRIP_SEGMENTS = 24
grip_rings = []

for u, xmin, xmax, height, depression, salt in grip_stations:
    ring = []
    center_x = 0.5 * (xmin + xmax)
    radius_x = 0.5 * (xmax - xmin)

    front_shape = 1.0 - smoothstep(8.0, 22.0, u)
    rear_shape = smoothstep(115.0, 129.0, u)
    end_rounding = smoothstep(132.0, 140.0, u)

    for j in range(GRIP_SEGMENTS):
        angle = 2.0 * math.pi * j / GRIP_SEGMENTS
        cosine = -math.cos(angle)
        sine = math.sin(angle)

        section_power = 0.805 + 0.155 * end_rounding
        px = signed_power(cosine, section_power)
        pz = signed_power(sine, 0.765 + 0.195 * end_rounding)

        # Rounded shoulders give the hand a broad bearing surface.
        x = center_x + (radius_x - depression) * px

        # The guard and retaining hook thin toward their projecting ends.
        guard_thinning = (
            0.285
            * front_shape
            * smoothstep(11.0, 26.6, x)
            * smoothstep(0.0, 2.0, u)
        )
        hook_thinning = (
            0.235
            * rear_shape
            * smoothstep(10.5, 23.0, x)
            * (1.0 - end_rounding)
        )

        z = (
            (height - depression)
            * pz
            * (1.0 - guard_thinning - hook_thinning)
        )

        # A subtle asymmetric fullness from the original mould profile.
        z *= 1.0 + 0.018 * px * smoothstep(10.0, 31.0, u) * (
            1.0 - smoothstep(110.0, 134.0, u)
        )

        # Swept grip grooves and the forward-curving retaining hook.
        front_groove_sweep = 0.0
        rear_groove_sweep = 0.0

        if 16.50 < u < 25.00:
            front_groove_sweep = (
                0.085 * x + 0.38 * (1.0 - px * px)
            )

        if 109.00 < u < 121.00:
            rear_groove_sweep = (
                -0.084 * x + 0.31 * (1.0 - px * px)
            )

        hook_sweep = (
            -0.34
            * max(0.0, x - 12.0)
            * smoothstep(118.0, 126.0, u)
        )

        s = (
            BLADE_LENGTH + u
            + front_groove_sweep
            + rear_groove_sweep
            + hook_sweep
        )

        # Hand contact is greatest across the palm and finger saddle.
        palm = smoothstep(15.0, 42.0, u) * (
            1.0 - smoothstep(93.0, 125.0, u)
        )
        finger = math.exp(-((u - 30.0) / 16.0) ** 2)
        bearing = 0.48 + 0.52 * abs(pz)

        contact = clamp(
            (0.19 + 0.79 * palm + 0.36 * finger) * bearing
            + 0.11 * max(0.0, px)
            # Guard lip and hook tip rub on tables and sheaths.
            + 0.55 * smoothstep(17.0, 24.0, x)
        )
        contact *= 1.0 - salt * 0.85

        ring.append(vertex(
            x, s, z,
            groove=salt,
            contact=contact,
        ))

    grip_rings.append(ring)

for i in range(len(grip_rings) - 1):
    join_rings(grip_rings[i], grip_rings[i + 1])

front_center = vertex(
    0.5 * (grip_stations[0][1] + grip_stations[0][2]),
    BLADE_LENGTH,
    0.0,
)

butt_center = vertex(
    0.5 * (grip_stations[-1][1] + grip_stations[-1][2]),
    KNIFE_LENGTH,
    0.0,
)

cap_ring(grip_rings[0], front_center, start=True)
cap_ring(grip_rings[-1], butt_center)


# ---------------------------------------------------------------------
# Resting position and mesh construction
# ---------------------------------------------------------------------
# The handle is substantially thicker than the blade. A small longitudinal
# inclination lets the knife rest naturally on the grip and blade point.

inclination = max(
    -z / s for x, s, z in vertices if s > 0.00001
)

xmin = min(p[0] for p in vertices)
xmax = max(p[0] for p in vertices)
xcenter = 0.5 * (xmin + xmax)

world_vertices = [
    (
        (x - xcenter) * MM,
        (s - KNIFE_LENGTH * 0.5) * MM,
        max(0.0, z + inclination * s) * MM,
    )
    for x, s, z in vertices
]

mesh = bpy.data.meshes.new("FilletKnife")
mesh.from_pydata(world_vertices, [], faces)
mesh.update()

for polygon, shading in zip(mesh.polygons, face_smooth):
    polygon.use_smooth = shading

for edge in mesh.edges:
    a, b = edge.vertices
    edge.use_edge_sharp = (min(a, b), max(a, b)) in sharp_edges


def point_float_attribute(name, values):
    attr = mesh.attributes.new(name=name, type='FLOAT', domain='POINT')
    attr.data.foreach_set("value", values)


coord_attr = mesh.attributes.new(
    name="KnifeRestMM", type='FLOAT_VECTOR', domain='POINT'
)
coord_attr.data.foreach_set(
    "vector",
    [component for point in rest_coordinates for component in point],
)

point_float_attribute("KnifeEdgeDistance", edge_distances)
point_float_attribute("KnifeGroove", groove_weights)
point_float_attribute("KnifeContact", contact_weights)

zone_attr = mesh.attributes.new(
    name="KnifeSurface", type='FLOAT', domain='FACE'
)
zone_attr.data.foreach_set("value", face_zones)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 3000

obj = bpy.data.objects.new("FilletKnife", mesh)
bpy.context.scene.collection.objects.link(obj)


# ---------------------------------------------------------------------
# One bakeable procedural material
# ---------------------------------------------------------------------
# All texture calculations use interpolated rest-space data. The material
# requires no UV coordinates and remains stable under object transforms.

material = bpy.data.materials.new("FilletKnife_WorkingSteel_and_Grip")
material.use_nodes = True

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

column_counts = {}


def node(kind, column=0, label=""):
    n = nodes.new(kind)
    row = column_counts.get(column, 0)
    column_counts[column] = row + 1
    n.location = (column * 245, -row * 215)
    n.width = 190
    if label:
        n.label = label
    return n


def connect(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def attribute(name, vector=False):
    n = node("ShaderNodeAttribute", 0, name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector" if vector else "Fac"]


def scalar(operation, a, b=None, c=None, column=4, label=""):
    n = node("ShaderNodeMath", column, label)
    n.operation = operation
    connect(n.inputs[0], a)
    if b is not None:
        connect(n.inputs[1], b)
    if c is not None:
        connect(n.inputs[2], c)
    return n.outputs[0]


def add(a, b, column=4, label=""):
    return scalar("ADD", a, b, column=column, label=label)


def sub(a, b, column=4, label=""):
    return scalar("SUBTRACT", a, b, column=column, label=label)


def mul(a, b, column=4, label=""):
    return scalar("MULTIPLY", a, b, column=column, label=label)


def madd(a, b, c, column=4, label=""):
    return scalar("MULTIPLY_ADD", a, b, c, column, label)


def maximum(a, b, column=4, label=""):
    return scalar("MAXIMUM", a, b, column=column, label=label)


def absolute(a, column=4):
    return scalar("ABSOLUTE", a, column=column)


def smooth_range(value, low, high, column=4, label=""):
    n = node("ShaderNodeMapRange", column, label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHERSTEP'
    n.clamp = True
    connect(n.inputs["Value"], value)
    n.inputs["From Min"].default_value = low
    n.inputs["From Max"].default_value = high
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0
    return n.outputs["Result"]


def invert(value, column=4):
    return sub(1.0, value, column)


def vector_transform(vector, scale, offset=(0.0, 0.0, 0.0), column=1):
    n = node("ShaderNodeVectorMath", column)
    n.operation = 'MULTIPLY_ADD'
    connect(n.inputs[0], vector)
    n.inputs[1].default_value = scale
    n.inputs[2].default_value = offset
    return n.outputs["Vector"]


def noise(vector, scale, detail, roughness, distortion=0.0,
          column=2, label=""):
    n = node("ShaderNodeTexNoise", column, label)
    n.noise_dimensions = '3D'
    if hasattr(n, "noise_type"):
        n.noise_type = 'FBM'
    if hasattr(n, "normalize"):
        n.normalize = True
    connect(n.inputs["Vector"], vector)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]


def color_mix(factor, a, b, column=10, label=""):
    n = node("ShaderNodeMix", column, label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    connect(n.inputs[0], factor)
    connect(n.inputs[6], a)
    connect(n.inputs[7], b)
    return n.outputs[2]


def float_mix(factor, a, b, column=10, label=""):
    n = node("ShaderNodeMix", column, label)
    n.data_type = 'FLOAT'
    n.clamp_factor = True
    connect(n.inputs[0], factor)
    connect(n.inputs[2], a)
    connect(n.inputs[3], b)
    return n.outputs[0]


def rgb(r, g, b):
    return (r, g, b, 1.0)


rest = attribute("KnifeRestMM", vector=True)
edge_distance = attribute("KnifeEdgeDistance")
groove = attribute("KnifeGroove")
contact = attribute("KnifeContact")
zone = attribute("KnifeSurface")

separate = node("ShaderNodeSeparateXYZ", 1, "Physical coordinates in mm")
connect(separate.inputs[0], rest)
coord_x = separate.outputs["X"]
coord_s = separate.outputs["Y"]
coord_z = separate.outputs["Z"]

steel_mask = smooth_range(zone, 0.05, 0.95, 2, "Steel shell")
facet_mask = smooth_range(zone, 1.01, 2.00, 2, "Polished edge facets")

upper_side = smooth_range(coord_z, -0.035, 0.035, 2, "Blade face")
lower_side = invert(upper_side, 3)


# ---------------------------------------------------------------------
# Stainless steel, longitudinal polishing and shallow working marks
# ---------------------------------------------------------------------

steel_cloud_vector = vector_transform(
    rest, (0.046, 0.026, 1.73), (19.28, 7.18, 31.47)
)
steel_cloud = noise(
    steel_cloud_vector, 1.0, 3.5, 0.58, 0.24,
    2, "Uneven stainless finish"
)

polish_vector = vector_transform(
    rest, (1.12, 0.013, 4.85), (3.27, 42.13, 11.07)
)
polish = noise(
    polish_vector, 1.0, 2.2, 0.49, 0.19,
    2, "Long hand-polished grain"
)

fine_polish_vector = vector_transform(
    rest, (2.28, 0.029, 7.63), (53.12, 2.47, 21.6)
)
fine_polish = noise(
    fine_polish_vector, 1.0, 1.5, 0.48, 0.11,
    2, "Fine interrupted polishing"
)

polish_strength = smooth_range(
    steel_cloud, 0.25, 0.73, 3, "Variable polish pressure"
)

polish_blend = float_mix(
    polish_strength, polish, fine_polish, 4,
    "Layered longitudinal grain"
)

steel_tone = add(
    mul(steel_cloud, 0.66, 4),
    mul(polish_blend, 0.34, 4),
    5,
)
steel_tone = smooth_range(steel_tone, 0.21, 0.79, 6)

steel_color = color_mix(
    steel_tone,
    rgb(0.445, 0.471, 0.492),
    rgb(0.635, 0.658, 0.675),
    7,
    "Cold stainless steel"
)

steel_roughness = add(
    madd(steel_cloud, 0.125, 0.208, 4),
    mul(polish_blend, 0.103, 4),
    5,
    "Uneven satin reflection"
)

# Irregular, subdued oxidation-free water staining near the blade root.
stain_vector = vector_transform(
    rest, (0.146, 0.091, 3.81), (8.23, 73.57, 14.19)
)
stain_noise = noise(
    stain_vector, 1.0, 3.2, 0.61, 0.38,
    2, "Dried water traces"
)

stain_breakup = noise(
    vector_transform(rest, (0.41, 0.25, 5.23), (3.17, 6.93, 1.8)),
    1.0, 2.2, 0.56, 0.21, 2,
    "Broken stain boundaries"
)

stain_field = add(
    mul(stain_noise, 0.78, 3),
    mul(stain_breakup, 0.22, 3),
    4,
)
stain_field = smooth_range(stain_field, 0.505, 0.665, 5)

heel_region = smooth_range(
    coord_s, 178.0, 232.0, 3, "Root exposure"
)
stain_mask = mul(stain_field, heel_region, 6)
stain_mask = mul(stain_mask, invert(mul(facet_mask, 0.83, 5), 6), 7)

steel_color = color_mix(
    mul(stain_mask, 0.47, 8),
    steel_color,
    rgb(0.345, 0.352, 0.344),
    9,
    "Dull mineral traces"
)

steel_roughness = add(
    steel_roughness, mul(stain_mask, 0.183, 7), 8
)

steel_metallic = madd(stain_mask, -0.145, 1.0, 8)

steel_color = color_mix(
    mul(facet_mask, 0.73, 8),
    steel_color,
    rgb(0.715, 0.732, 0.745),
    10,
    "Freshly honed bevel"
)

steel_roughness = float_mix(
    facet_mask, steel_roughness, 0.205, 9
)


# ---------------------------------------------------------------------
# Individual steeling strokes
# ---------------------------------------------------------------------
# Each mark has a continuously curved path, a soft transverse profile
# and a gradual fade along its length. The two faces have different
# positions and directions. Bands are deliberately broad enough to
# survive a practical baked prop texture without subpixel hairlines.

scratch_warp = noise(
    vector_transform(rest, (0.133, 0.074, 2.13), (33.7, 8.5, 47.9)),
    1.0, 1.7, 0.53, 0.12,
    2, "Small deviations in the steel strokes"
)
scratch_warp = madd(scratch_warp, 0.48, -0.24, 3)
scratch_s = add(coord_s, scratch_warp, 4)

# Edge intersection, longitudinal slope, curvature, reach, width,
# intensity and distance from the edge at which the stroke begins.
upper_strokes = [
    (42.6,   0.87, -0.012,  6.8, 0.58, 0.52, 0.0),
    (81.3,  -0.72,  0.014, 10.7, 0.61, 0.37, 0.0),
    (112.8,  1.16, -0.019,  8.9, 0.57, 0.47, 0.0),
    (149.7, -1.36,  0.024, 13.1, 0.63, 0.34, 1.7),
    (177.5,  0.43,  0.013,  7.8, 0.56, 0.57, 0.0),
    (202.1, -0.95, -0.009, 14.2, 0.65, 0.30, 2.1),
    (226.6,  1.38, -0.025,  6.7, 0.59, 0.44, 0.0),
]

lower_strokes = [
    (29.8,  -0.46,  0.018,  5.4, 0.60, 0.39, 0.0),
    (65.7,   1.35, -0.024,  8.6, 0.61, 0.51, 0.0),
    (103.4, -1.14,  0.009, 11.2, 0.57, 0.39, 0.9),
    (137.2,  0.66,  0.008, 10.6, 0.64, 0.45, 0.0),
    (166.9, -0.37, -0.021,  8.8, 0.58, 0.47, 0.0),
    (191.7,  1.02, -0.017, 15.4, 0.67, 0.31, 2.8),
    (219.2, -1.42,  0.015,  9.6, 0.62, 0.40, 0.0),
]


def make_stroke(spec, side_index, index):
    hit, slope, curve, reach, width, strength, start = spec

    hit += random.uniform(-0.28, 0.28)
    strength *= random.uniform(0.93, 1.06)

    label = "Steel stroke %d.%02d" % (side_index, index + 1)

    tangent = madd(edge_distance, curve, slope, 5, label)
    path = madd(edge_distance, tangent, hit, 6)

    distance = absolute(sub(scratch_s, path, 7), 8)
    projected_width = width * math.sqrt(1.0 + slope * slope)

    cross_fade = invert(
        smooth_range(distance, 0.0, projected_width, 9), 10
    )

    end_fade = invert(
        smooth_range(edge_distance, reach * 0.33, reach, 7), 8
    )

    if start > 0.0:
        start_fade = smooth_range(
            edge_distance, start, start + min(2.9, reach * 0.32), 7
        )
        end_fade = mul(end_fade, start_fade, 9)

    stroke = mul(cross_fade, end_fade, 11)
    return mul(stroke, strength, 12)


def combine_strokes(specs, side_index):
    strokes = [
        make_stroke(spec, side_index, i)
        for i, spec in enumerate(specs)
    ]
    column = 13
    while len(strokes) > 1:
        combined = []
        for i in range(0, len(strokes), 2):
            if i + 1 < len(strokes):
                combined.append(maximum(strokes[i], strokes[i + 1], column))
            else:
                combined.append(strokes[i])
        strokes = combined
        column += 1
    return strokes[0]


upper_marks = combine_strokes(upper_strokes, 1)
lower_marks = combine_strokes(lower_strokes, 2)

scratches = add(
    mul(upper_marks, upper_side, 16),
    mul(lower_marks, lower_side, 16),
    17,
    "Independent steeling marks"
)

steel_color = color_mix(
    mul(scratches, 0.58, 18),
    steel_color,
    rgb(0.755, 0.765, 0.773),
    19,
    "Worn scratch flanks"
)

steel_roughness = add(
    steel_roughness, mul(scratches, 0.107, 18), 19
)

steel_height = add(
    mul(polish_blend, 0.061, 8),
    mul(steel_cloud, 0.022, 8),
    9,
)
steel_height = sub(
    steel_height, mul(scratches, 0.125, 18), 19,
    "Shallow steel scoring"
)


# ---------------------------------------------------------------------
# Black moulded polymer
# ---------------------------------------------------------------------

wear_vector = vector_transform(
    rest, (0.061, 0.032, 0.083), (12.8, 53.3, 5.9)
)
wear_cloud = noise(
    wear_vector, 1.0, 3.3, 0.59, 0.32,
    2, "Irregular hand wear"
)

rub_vector = vector_transform(
    rest, (0.147, 0.086, 0.193), (34.7, 8.1, 16.4)
)
rub_noise = noise(
    rub_vector, 1.0, 2.5, 0.56, 0.19,
    2, "Local rubbed patches"
)

grain_vector = vector_transform(
    rest, (1.85, 1.70, 1.95), (7.31, 18.73, 3.84)
)
grain = noise(
    grain_vector, 1.0, 2.4, 0.58, 0.27,
    2, "Moulded polymer grain"
)

grain_secondary = noise(
    vector_transform(rest, (0.49, 0.53, 0.61), (48.7, 9.2, 31.8)),
    1.0, 2.6, 0.62, 0.24,
    2, "Irregular texture depth"
)

grain_shape = smooth_range(grain, 0.265, 0.725, 3)
grain_variation = smooth_range(grain_secondary, 0.22, 0.77, 3)

# Wear follows the hand only; noise here reads as stone.
wear = smooth_range(contact, 0.42, 1.10, 6, "Polished hand contact")

groove_mask = smooth_range(groove, 0.025, 0.91, 3, "Recessed grip channels")
wear = mul(wear, invert(mul(groove_mask, 0.94, 5), 6), 7)

polymer_base = color_mix(
    smooth_range(grain_secondary, 0.20, 0.81, 4),
    rgb(0.0095, 0.0102, 0.0108),
    rgb(0.0118, 0.0126, 0.0132),
    5,
    "Aged black polymer"
)

rubbed_color = color_mix(
    smooth_range(rub_noise, 0.25, 0.75, 5),
    rgb(0.0215, 0.0228, 0.0235),
    rgb(0.0240, 0.0254, 0.0260),
    6,
    "Grey exposed high points"
)

grip_color = color_mix(
    wear, polymer_base, rubbed_color, 8,
    "Hand-worn grip"
)

grip_color = color_mix(
    mul(groove_mask, 0.48, 7),
    grip_color,
    rgb(0.0065, 0.0075, 0.0080),
    9,
    "Protected channel surfaces"
)

grain_amplitude = madd(grain_variation, 0.16, 0.62, 4)
grain_amplitude = mul(
    grain_amplitude, madd(wear, -0.45, 1.0, 8), 9
)

grip_height = mul(grain_shape, grain_amplitude, 10)
grip_height = add(
    grip_height, mul(grain_secondary, 0.040, 9), 11,
    "Worn mould grain"
)

grip_roughness = add(
    madd(grain_secondary, 0.025, 0.555, 5),
    mul(grain_shape, 0.058, 5),
    6,
)
grip_roughness = add(
    grip_roughness, mul(wear, -0.125, 8), 9,
    "Smoothed contact surfaces"
)
grip_roughness = add(
    grip_roughness, mul(groove_mask, 0.073, 8), 10
)

# A restrained, worn mould parting line along the perimeter.
seam_distance = absolute(coord_z, 3)
seam = invert(smooth_range(seam_distance, 0.08, 0.53, 4), 5)

seam_region = mul(
    smooth_range(coord_s, 250.4, 255.2, 4),
    invert(smooth_range(coord_s, 384.0, 389.8, 4), 5),
    6,
)
seam_keep = smooth_range(rub_noise, 0.255, 0.68, 5)
seam = mul(seam, seam_region, 7)
seam = mul(seam, seam_keep, 8)
seam = mul(seam, invert(mul(wear, 0.72, 8), 9), 10)

grip_height = add(grip_height, mul(seam, 0.185, 11), 12)
grip_color = color_mix(
    mul(seam, 0.17, 10),
    grip_color,
    rgb(0.056, 0.058, 0.057),
    11,
    "Rubbed mould seam"
)


# ---------------------------------------------------------------------
# Dried salt retained in the two physical grip grooves
# ---------------------------------------------------------------------

salt_cloud = noise(
    vector_transform(rest, (0.19, 0.13, 0.22), (7.52, 69.1, 24.3)),
    1.0, 3.0, 0.61, 0.31,
    2, "Salt deposits"
)

salt_detail = noise(
    vector_transform(rest, (0.76, 0.63, 0.81), (63.4, 12.7, 3.8)),
    1.0, 2.3, 0.54, 0.24,
    2, "Broken mineral crust"
)

salt_field = add(
    mul(salt_cloud, 0.76, 4),
    mul(salt_detail, 0.24, 4),
    5,
)
salt_field = smooth_range(salt_field, 0.34, 0.74, 6)

salt_retention = mul(
    groove_mask,
    smooth_range(grain_secondary, 0.16, 0.69, 5),
    7,
)
salt_mask = mul(salt_retention, salt_field, 8)

salt_color = color_mix(
    smooth_range(salt_detail, 0.20, 0.81, 6),
    rgb(0.120, 0.108, 0.078),
    rgb(0.190, 0.172, 0.128),
    8,
    "Dried fish slime"
)

grip_color = color_mix(
    mul(salt_mask, 0.42, 10),
    grip_color,
    salt_color,
    12,
    "Salt retained in grooves"
)

grip_roughness = float_mix(
    salt_mask, grip_roughness, 0.47, 12
)

grip_height = add(
    grip_height, mul(salt_mask, 0.245, 12), 13,
    "Thin mineral residue"
)


# ---------------------------------------------------------------------
# Single Principled surface, with only the four bakeable channels driven.
# ---------------------------------------------------------------------

final_color = color_mix(
    steel_mask, grip_color, steel_color,
    20, "Base Color"
)
final_metallic = mul(
    steel_mask, steel_metallic, 20, "Metallic"
)
final_roughness = float_mix(
    steel_mask, grip_roughness, steel_roughness,
    20, "Roughness"
)
final_height = float_mix(
    steel_mask, grip_height, steel_height,
    20, "Surface microstructure"
)

bump = node("ShaderNodeBump", 21, "Fine physical surface relief")
bump.inputs["Strength"].default_value = 0.72
bump.inputs["Distance"].default_value = 0.000115
connect(bump.inputs["Height"], final_height)

principled = node("ShaderNodeBsdfPrincipled", 22, "Fillet knife")
connect(principled.inputs["Base Color"], final_color)
connect(principled.inputs["Metallic"], final_metallic)
connect(principled.inputs["Roughness"], final_roughness)
connect(principled.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", 23, "Material Output")
connect(output.inputs["Surface"], principled.outputs["BSDF"])

mesh.materials.append(material)

material.diffuse_color = (0.065, 0.072, 0.076, 1.0)
material.roughness = 0.43

# Keep related nodes legible when the material is opened in the editor.
# All procedural texture coverage is defined in physical space.
for n in nodes:
    n.select = False

principled.select = True
nodes.active = principled

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
