import bpy
import math
import random

# NetDrum
# Dimensions in millimetres throughout the construction functions.
# Mesh coordinates and procedural texture coordinates are stored in metres.

random.seed(813704)
rng = random.Random(813704)

PI = math.pi
TAU = 2.0 * PI
SIN = math.sin
COS = math.cos
MM = 0.001
CENTRE_Z = 365.0
RADIAL_SEGMENTS = 84
SPOKE_OFFSET = math.radians(8.5)

vertices = []
faces = []
smooth_faces = []
sharp_edges = set()

wear_data = []
finish_data = []
position_data = []

# Wear data components
#   Edge exposure, polishing/contact, accumulated joint dirt
#
# Finish data components
#   Safety enamel, weld metal, hardware

def vertex(x, y, z, wear, finish):
    index = len(vertices)
    vertices.append((x * MM, y * MM, (z + CENTRE_Z) * MM))
    position_data.append((x * MM, y * MM, z * MM))
    wear_data.append(wear)
    finish_data.append(finish)
    return index


def face(indices, smooth=False, reverse=False):
    indices = tuple(indices)
    if reverse:
        indices = indices[::-1]
    faces.append(indices)
    smooth_faces.append(smooth)


def sharp(a, b):
    if a != b:
        sharp_edges.add((min(a, b), max(a, b)))


def sharp_ring(ring):
    if len(ring) > 1:
        for j in range(len(ring)):
            sharp(ring[j], ring[(j + 1) % len(ring)])


def section(x, radius, exposure=0.0, polish=0.0, dirt=0.0,
            yellow=0.0, weld=0.0, hardware=0.0,
            hard=False, jitter=0.0):
    return (
        x, radius,
        (exposure, polish, dirt),
        (yellow, weld, hardware),
        hard, jitter
    )


def lathe(profile, segments, side=1, cy=0.0, cz=0.0,
          phase=0.0, closed=False, smooth=True):
    rings = []

    for x, radius, wear, finish, hard, jitter in profile:
        ring = []

        if radius == 0.0:
            ring.append(vertex(side * x, cy, cz, wear, finish))
        else:
            phase_a = rng.uniform(0.0, TAU)
            phase_b = rng.uniform(0.0, TAU)

            for j in range(segments):
                angle = phase + TAU * j / segments

                if jitter:
                    irregularity = (
                        0.38 * SIN(7.0 * angle + phase_a)
                        + 0.24 * SIN(19.0 * angle + phase_b)
                        + rng.uniform(-0.52, 0.52)
                    )
                    dr = jitter * irregularity
                    dx = jitter * rng.uniform(-0.65, 0.65)
                else:
                    dr = 0.0
                    dx = 0.0

                ring.append(vertex(
                    side * (x + dx),
                    cy + (radius + dr) * COS(angle),
                    cz + (radius + dr) * SIN(angle),
                    wear, finish
                ))

        rings.append(ring)

        if hard:
            sharp_ring(ring)

    pairs = len(rings) if closed else len(rings) - 1

    for k in range(pairs):
        a = rings[k]
        b = rings[(k + 1) % len(rings)]

        if len(a) == 1 and len(b) == 1:
            continue

        for j in range(segments):
            jn = (j + 1) % segments

            if len(a) == 1:
                polygon = (a[0], b[j], b[jn])
            elif len(b) == 1:
                polygon = (a[j], b[0], a[jn])
            else:
                polygon = (a[j], b[j], b[jn], a[jn])

            face(polygon, smooth, side < 0)

    return rings


# -------------------------------------------------------------------------
# Continuous hollow pressure shell, cheek plates, rolled edges, mounting
# flanges and bored axle journals.
#
# The meridian runs from the inner cavity to the journal, across the outer
# cheek, around the rolled lip and back to the net-bearing barrel.
# Mirroring the meridian closes the shell through the hollow centre.
#
# Clear winding width 550 mm
# Barrel OD 270 mm
# Axle journal OD 220 mm
# Maximum OD 730 mm
# Overall width 740 mm
# -------------------------------------------------------------------------

S = section

right_profile = [
    # Inner barrel wall and the shoulder behind the bored journal.
    S(279.0, 120.0, 0.12, 0.02, 0.72, hard=True),
    S(279.0,  80.0, 0.90, 0.18, 0.88, hard=True),
    S(366.0,  80.0, 1.15, 0.46, 0.66, hard=True),

    # Chamfered mouth and turned end face.
    S(370.0,  84.0, 1.24, 0.91, 0.18, hard=True),
    S(370.0, 107.0, 1.19, 0.82, 0.13, hard=True),
    S(367.0, 110.0, 1.26, 0.98, 0.07, hard=True),

    # Bearing journal, circumferential relief and root shoulder.
    S(327.0, 110.0, 1.23, 0.97, 0.09, hard=True),
    S(325.0, 108.5, 1.10, 0.47, 0.67, hard=True),
    S(321.0, 108.5, 1.04, 0.35, 0.79, hard=True),
    S(319.0, 110.0, 1.17, 0.85, 0.25, hard=True),
    S(316.0, 110.0, 1.06, 0.69, 0.38),
    S(314.0, 113.0, 0.75, 0.49, 0.45),
    S(314.0, 118.0, 0.53, 0.31, 0.36, hard=True),
    S(311.0, 121.0, 0.28, 0.09, 0.58, hard=True),

    # Flange face and bevelled outside edge.
    S(311.0, 165.0, 0.22, 0.15, 0.12, hard=True),
    S(308.0, 168.0, 0.67, 0.30, 0.18, hard=True),
    S(293.0, 168.0, 0.23, 0.09, 0.42, hard=True),

    # Low deposited fillet at the flange foot.
    S(289.9, 171.5, 0.43, 0.13, 0.51,
      weld=1.0, jitter=0.53),
    S(287.0, 175.0, 0.04, 0.02, 0.15, hard=True),

    # Outer cheek plate.
    S(287.0, 328.0, 0.05, 0.04, 0.15, hard=True),

    # Seam beneath the rolled rim.
    S(289.6, 331.7, 0.42, 0.18, 0.46,
      weld=1.0, jitter=0.62),
    S(292.0, 334.0, 0.53, 0.25, 0.27,
      yellow=1.0, weld=0.25),

    # Substantial rolled steel rim with a rounded working edge.
    S(296.0, 339.0, 0.40, 0.31, 0.14, yellow=1.0),
    S(297.5, 346.0, 0.48, 0.43, 0.08, yellow=1.0),
    S(296.0, 353.0, 0.45, 0.48, 0.08, yellow=1.0),
    S(292.0, 360.0, 0.56, 0.58, 0.06, yellow=1.0),
    S(287.0, 364.0, 0.66, 0.73, 0.05, yellow=1.0),
    S(281.0, 365.0, 0.73, 0.85, 0.04, yellow=1.0),
    S(275.0, 364.0, 0.70, 0.86, 0.05, yellow=1.0),
    S(270.0, 360.0, 0.64, 0.79, 0.07, yellow=1.0),
    S(266.0, 354.0, 0.56, 0.70, 0.08, yellow=1.0),
    S(264.5, 347.0, 0.61, 0.76, 0.10, yellow=1.0),
    S(266.0, 340.0, 0.67, 0.81, 0.13, yellow=1.0),
    S(270.0, 335.0, 0.49, 0.58, 0.22, yellow=1.0),

    # Inside rim fillet and net-facing cheek.
    S(272.9, 332.0, 0.49, 0.48, 0.39,
      weld=1.0, jitter=0.48),
    S(275.0, 328.0, 0.23, 0.40, 0.11, hard=True),
    S(275.0, 144.0, 0.19, 0.33, 0.18, hard=True),

    # Barrel-to-cheek weld with a gently irregular convex section.
    S(271.0, 141.0, 0.42, 0.31, 0.43,
      weld=0.90, jitter=0.42),
    S(268.0, 138.0, 0.54, 0.48, 0.30,
      weld=1.0, jitter=0.55),

    # Net bearing surface.
    S(266.0, 135.0, 0.13, 0.72, 0.09, hard=True),
]

left_profile = [
    (-x, radius, wear, finish, hard, jitter)
    for x, radius, wear, finish, hard, jitter
    in reversed(right_profile)
]

lathe(
    right_profile + left_profile,
    RADIAL_SEGMENTS,
    closed=True,
    smooth=True
)


# -------------------------------------------------------------------------
# Eight substantial tapered reinforcing webs on each outer cheek.
# Their cross-sections have dressed corners and slightly crowned edges.
# The webs penetrate the plate by a small welding allowance.
# -------------------------------------------------------------------------

def radial_vertex(side, angle, radius, axial, transverse, wear, finish):
    y = radius * COS(angle) - transverse * SIN(angle)
    z = radius * SIN(angle) + transverse * COS(angle)
    return vertex(side * axial, y, z, wear, finish)


def swept_closed_sections(rings, side, smooth=False):
    count = len(rings[0])

    for k in range(len(rings) - 1):
        a = rings[k]
        b = rings[k + 1]

        for j in range(count):
            jn = (j + 1) % count
            face(
                (a[j], b[j], b[jn], a[jn]),
                smooth,
                side < 0
            )

    face(rings[0], False, side < 0)
    face(rings[-1][::-1], False, side < 0)


def make_spoke(side, angle):
    width_variation = rng.uniform(-0.16, 0.16)
    rise_variation = rng.uniform(-0.38, 0.38)

    stations = [
        (167.5, 305.0, 9.1),
        (181.0, 316.0 + rise_variation, 9.1),
        (310.0, 304.5 + rise_variation * 0.5, 8.0),
        (333.0, 294.0, 7.5),
    ]

    rings = []

    for k, (radius, top, width) in enumerate(stations):
        width += width_variation
        end_wear = 0.13 if k in (0, 3) else 0.0
        edge_wear = rng.uniform(0.43, 0.56) + end_wear

        cross_section = [
            (285.8, -width,       (0.05, 0.03, 0.59)),
            (top - 1.8, -width,   (edge_wear, 0.28, 0.13)),
            (top, -width + 1.8,   (edge_wear + 0.08, 0.39, 0.08)),
            (top + 0.16, 0.0,     (0.04 + end_wear, 0.15, 0.05)),
            (top, width - 1.8,    (edge_wear + 0.05, 0.35, 0.08)),
            (top - 1.8, width,    (edge_wear, 0.26, 0.14)),
            (285.8, width,        (0.05, 0.03, 0.62)),
        ]

        ring = [
            radial_vertex(
                side, angle, radius, axial, transverse,
                wear, (0.0, 0.0, 0.0)
            )
            for axial, transverse, wear in cross_section
        ]
        rings.append(ring)

    swept_closed_sections(rings, side, smooth=False)


def make_spoke_weld(side, angle, flank):
    # Low fillet beads with variations in width, crown and deposition.
    # Their long edges follow the web without a helical ripple pattern.

    rings = []
    count = 12
    start = rng.uniform(172.0, 175.0)
    finish = rng.uniform(328.5, 331.5)
    width_bias = rng.uniform(-0.65, 0.55)
    phase = rng.uniform(0.0, TAU)

    for j in range(count + 1):
        u = j / count
        radius = start + (finish - start) * u

        if 0 < j < count:
            radius += rng.uniform(-2.1, 2.1)

        web_half_width = 9.15 - 1.45 * u
        inner = web_half_width - 1.25
        outer = (
            web_half_width + 5.6 + width_bias
            + 0.48 * SIN(4.8 * u + phase)
            + rng.uniform(-0.75, 0.75)
        )

        crown = rng.uniform(2.35, 3.65)
        height = rng.uniform(4.9, 6.6)

        if j in (0, count):
            outer -= 1.6
            crown *= 0.66
            height *= 0.78

        profile = [
            (285.95, inner, (0.07, 0.03, 0.76)),
            (287.0 + height, inner, (0.28, 0.10, 0.47)),
            (287.0 + crown, inner + (outer - inner) * 0.61,
             (rng.uniform(0.32, 0.51), 0.15, 0.32)),
            (285.95, outer, (0.14, 0.06, 0.64)),
        ]

        if flank < 0:
            profile.reverse()

        ring = [
            radial_vertex(
                side, angle, radius, axial, flank * transverse,
                wear, (0.0, 1.0, 0.0)
            )
            for axial, transverse, wear in profile
        ]

        rings.append(ring)

    swept_closed_sections(rings, side, smooth=True)

    sharp_ring(rings[0])
    sharp_ring(rings[-1])

    for k in range(len(rings) - 1):
        sharp(rings[k][0], rings[k + 1][0])
        sharp(rings[k][3], rings[k + 1][3])


# -------------------------------------------------------------------------
# Flange fasteners, thick washers and grease nipples.
# -------------------------------------------------------------------------

def make_bolt(side, angle):
    bolt_circle = 143.0
    cy = bolt_circle * COS(angle)
    cz = bolt_circle * SIN(angle)

    wrench_wear = rng.uniform(0.69, 1.00)
    oxidation = rng.uniform(0.12, 0.38)

    washer = [
        S(314.8, 0.0, 0.74, 0.29, 0.54, hardware=1.0),
        S(314.8, 17.6, 0.82, 0.44, 0.27,
          hardware=1.0, hard=True),
        S(313.7, 19.0, 1.06, 0.48, 0.26,
          hardware=1.0, hard=True),
        S(310.4, 19.0, 0.52, 0.18, 0.65,
          hardware=1.0, hard=True),
        S(310.4, 0.0, 0.34, 0.04, 0.79, hardware=1.0),
    ]

    lathe(
        washer, 12, side, cy, cz,
        phase=rng.uniform(0.0, TAU),
        smooth=True
    )

    head = [
        S(326.1, 0.0, 0.46, 0.24, oxidation, hardware=1.0),
        S(326.1, 13.25, wrench_wear, 0.53, oxidation,
          hardware=1.0),
        S(324.1, 15.55, 1.13, 0.69, 0.13,
          hardware=1.0),
        S(314.3, 15.55, 0.63, 0.32, 0.47,
          hardware=1.0),
        S(314.3, 0.0, 0.30, 0.05, 0.70, hardware=1.0),
    ]

    lathe(
        head, 6, side, cy, cz,
        phase=rng.uniform(0.0, PI / 3.0),
        smooth=False
    )


grease_locations = []


def make_grease_fitting(side, angle):
    cy = 141.0 * COS(angle)
    cz = 141.0 * SIN(angle)

    grease_locations.append(
        (side * 0.311, cy * MM, cz * MM)
    )

    base = [
        S(318.7, 0.0, 1.15, 0.45, 0.41, hardware=1.0),
        S(318.7, 8.25, 1.16, 0.60, 0.26, hardware=1.0),
        S(317.5, 9.4, 1.24, 0.70, 0.18, hardware=1.0),
        S(310.4, 9.4, 0.92, 0.25, 0.78, hardware=1.0),
        S(310.4, 0.0, 0.52, 0.08, 0.87, hardware=1.0),
    ]

    lathe(
        base, 6, side, cy, cz,
        phase=rng.uniform(0.0, PI / 3.0),
        smooth=False
    )

    nipple = [
        S(333.0, 0.0, 1.31, 0.95, 0.08, hardware=1.0),
        S(332.6, 1.7, 1.26, 0.87, 0.12,
          hardware=1.0, hard=True),
        S(331.8, 2.3, 1.10, 0.52, 0.64,
          hardware=1.0, hard=True),
        S(331.8, 3.9, 1.23, 0.79, 0.14, hardware=1.0),
        S(330.5, 5.3, 1.26, 0.90, 0.11, hardware=1.0),
        S(328.0, 5.9, 1.28, 0.92, 0.10, hardware=1.0),
        S(326.4, 5.7, 1.25, 0.87, 0.13, hardware=1.0),
        S(324.0, 3.9, 1.13, 0.61, 0.39, hardware=1.0),
        S(321.0, 3.9, 1.02, 0.45, 0.58, hardware=1.0),
        S(318.2, 6.1, 1.08, 0.53, 0.53,
          hardware=1.0, hard=True),
        S(318.2, 0.0, 0.71, 0.16, 0.70, hardware=1.0),
    ]

    lathe(nipple, 10, side, cy, cz, smooth=True)


for side in (-1, 1):
    for i in range(8):
        angle = SPOKE_OFFSET + i * TAU / 8.0
        make_spoke(side, angle)
        make_spoke_weld(side, angle, -1)
        make_spoke_weld(side, angle, 1)
        make_bolt(side, angle + PI / 8.0)

    fitting_index = 3 if side == 1 else 2
    make_grease_fitting(
        side, SPOKE_OFFSET + fitting_index * TAU / 8.0
    )


# -------------------------------------------------------------------------
# Build a single mesh with closed, consistently wound component shells.
# -------------------------------------------------------------------------

triangle_count = sum(len(polygon) - 2 for polygon in faces)
assert triangle_count <= 20000, "NetDrum exceeds its triangle budget"

mesh = bpy.data.meshes.new("NetDrum")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for polygon, smooth in zip(mesh.polygons, smooth_faces):
    polygon.use_smooth = smooth

for edge in mesh.edges:
    a, b = edge.vertices
    if (min(a, b), max(a, b)) in sharp_edges:
        edge.use_edge_sharp = True


def vector_attribute(name, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT'
    )
    attribute.data.foreach_set(
        "vector",
        [component for value in values for component in value]
    )
    return attribute


vector_attribute("ND_position", position_data)
vector_attribute("ND_wear", wear_data)
vector_attribute("ND_finish", finish_data)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 20000

drum = bpy.data.objects.new("NetDrum", mesh)
bpy.context.scene.collection.objects.link(drum)


# -------------------------------------------------------------------------
# Single bakeable marine steel material.
#
# All texture coordinates are metric and attached to the mesh. Geometry
# attributes constrain coating loss to physical edges and working surfaces.
# -------------------------------------------------------------------------

material = bpy.data.materials.new("NetDrum | Aged marine enamel")
material.use_nodes = True
material.diffuse_color = (0.032, 0.106, 0.067, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_depth = {}
depth_rows = {}


def node(kind, label=""):
    n = nodes.new(kind)
    if label:
        n.label = label
    node_depth[n.name] = 0
    return n


def connect(value, socket):
    if isinstance(value, (float, int)):
        socket.default_value = value
    elif isinstance(value, (tuple, list)):
        if socket.type == 'RGBA' and len(value) == 3:
            socket.default_value = (*value, 1.0)
        else:
            socket.default_value = value
    else:
        links.new(value, socket)
        target = socket.node
        node_depth[target.name] = max(
            node_depth.get(target.name, 0),
            node_depth.get(value.node.name, 0) + 1
        )


def attribute(name):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector"]


def separate(vector):
    n = node("ShaderNodeSeparateXYZ")
    connect(vector, n.inputs[0])
    return tuple(n.outputs[i] for i in range(3))


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")
    connect(x, n.inputs[0])
    connect(y, n.inputs[1])
    connect(z, n.inputs[2])
    return n.outputs[0]


def math_node(operation, a, b=None, label=""):
    n = node("ShaderNodeMath", label)
    n.operation = operation
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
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


def clamp(a):
    n = node("ShaderNodeClamp")
    connect(a, n.inputs[0])
    n.inputs[1].default_value = 0.0
    n.inputs[2].default_value = 1.0
    return n.outputs[0]


def total(*values):
    result = values[0]
    for value in values[1:]:
        result = add(result, value)
    return result


def product(*values):
    result = values[0]
    for value in values[1:]:
        result = mul(result, value)
    return result


def largest(*values):
    result = values[0]
    for value in values[1:]:
        result = maximum(result, value)
    return result


def smoothstep(value, low, high, label=""):
    n = node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    connect(value, n.inputs[0])
    connect(low, n.inputs[1])
    connect(high, n.inputs[2])
    n.inputs[3].default_value = 0.0
    n.inputs[4].default_value = 1.0
    return n.outputs[0]


def band(value, low, high, feather):
    return mul(
        smoothstep(value, low - feather, low),
        inverse(smoothstep(value, high, high + feather))
    )


def proximity(value, centre, inner, outer):
    return inverse(
        smoothstep(absolute(sub(value, centre)), inner, outer)
    )


def lerp(a, b, factor):
    return add(a, mul(sub(b, a), factor))


def color_mix(a, b, factor, label=""):
    n = node("ShaderNodeMix", label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    connect(factor, n.inputs[0])
    connect(a, n.inputs[6])
    connect(b, n.inputs[7])
    return n.outputs[2]


def vector_math(operation, a, b=None):
    n = node("ShaderNodeVectorMath")
    n.operation = operation
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    if operation in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
        return n.outputs[1]
    return n.outputs[0]


def stretch(vector, factors):
    return vector_math('MULTIPLY', vector, factors)


def noise(vector, scale, detail=3.0, roughness=0.58,
          distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'

    if hasattr(n, "normalize"):
        n.normalize = True

    connect(vector, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion

    return n.outputs["Fac"]


def centred(value):
    return sub(value, 0.5)


position = attribute("ND_position")
x, y, z = separate(position)

edge_exposure, contact, joint_dirt = separate(attribute("ND_wear"))
yellow_field, weld_field, hardware = separate(attribute("ND_finish"))

axial = absolute(x)
radius = vector_math('LENGTH', combine(0.0, y, z))

# Independent physical scales keep old damage, recent abrasion and fine
# corrosion distinct across the two cheeks and the length of the barrel.

weather = noise(
    position, 5.8, 4.1, 0.64, 0.32,
    "Broad uneven fading"
)

paint_cloud = noise(
    position, 20.5, 4.3, 0.62, 0.26,
    "Oxidised paint and maintenance history"
)

breakup = noise(
    position, 63.0, 3.6, 0.68, 0.19,
    "Irregular chip boundaries"
)

granules = noise(
    position, 235.0, 3.0, 0.65, 0.12,
    "Primer and corrosion grain"
)

micro = noise(
    position, 1020.0, 2.1, 0.61, 0.0,
    "Fine surface tooth"
)

pitting = noise(
    position, 480.0, 2.7, 0.72, 0.34,
    "Pitted oxide"
)

# Gravity-oriented salt, corrosion runoff and narrow rain tracks.

runoff_coord = stretch(position, (128.0, 155.0, 8.0))
runoff = noise(
    runoff_coord, 1.0, 3.3, 0.60, 0.28,
    "Vertical weather streaks"
)

fine_runoff = noise(
    stretch(position, (365.0, 410.0, 13.0)),
    1.0, 2.8, 0.64, 0.21,
    "Fine salt tracks"
)

long_streaks = noise(
    stretch(position, (49.0, 63.0, 3.5)),
    1.0, 3.4, 0.59, 0.42,
    "Rain-washed enamel"
)

# Circumferential scoring on journals and net-bearing surfaces.

turning_coord = combine(
    mul(x, 1500.0),
    mul(radius, 1230.0),
    mul(add(y, z), 5.0)
)

turning = noise(
    turning_coord, 1.0, 2.0, 0.58, 0.0,
    "Fine turned steel lines"
)

rope_tracks = noise(
    stretch(position, (68.0, 3.0, 3.0)),
    1.0, 4.0, 0.64, 0.24,
    "Uneven winding tracks"
)

fine_rope_tracks = noise(
    stretch(position, (410.0, 8.5, 8.5)),
    1.0, 2.7, 0.63, 0.13,
    "Fine sliding abrasion"
)

rim_scoring = noise(
    combine(mul(radius, 365.0), mul(x, 122.0),
            mul(add(y, z), 3.7)),
    1.0, 2.8, 0.62, 0.15,
    "Worn circumference"
)


# -------------------------------------------------------------------------
# Analytic contact and joint masks.
# -------------------------------------------------------------------------

outside = smoothstep(axial, 0.282, 0.2865)
inside = inverse(smoothstep(axial, 0.277, 0.283))

barrel = product(
    inverse(smoothstep(axial, 0.264, 0.269)),
    band(radius, 0.1340, 0.1357, 0.0010)
)

inside_cheek = product(
    inside,
    smoothstep(axial, 0.269, 0.274),
    band(radius, 0.143, 0.330, 0.003)
)

outside_cheek = product(
    outside,
    band(radius, 0.169, 0.333, 0.004)
)

rim_region = smoothstep(radius, 0.330, 0.337)

journal = product(
    smoothstep(axial, 0.315, 0.320),
    band(radius, 0.079, 0.111, 0.0018)
)

flange_face = product(
    smoothstep(axial, 0.306, 0.310),
    inverse(smoothstep(axial, 0.313, 0.317)),
    band(radius, 0.119, 0.168, 0.003)
)


def joint_geometry(y_value, z_value):
    local_radius = vector_math(
        'LENGTH', combine(0.0, y_value, z_value)
    )

    angle = math_node('ARCTAN2', z_value, y_value)
    folded = mul(sub(angle, SPOKE_OFFSET), 4.0)

    distance_spoke = product(
        absolute(math_node('SINE', folded)),
        local_radius, 0.25
    )

    distance_bolt_axis = product(
        absolute(math_node('COSINE', folded)),
        local_radius, 0.25
    )

    bolt_distance = vector_math(
        'LENGTH',
        combine(sub(local_radius, 0.143), distance_bolt_axis, 0.0)
    )

    spoke_joint = product(
        band(local_radius, 0.172, 0.331, 0.005),
        proximity(distance_spoke, 0.0115, 0.0028, 0.0100)
    )

    bolt_joint = proximity(bolt_distance, 0.0186, 0.0020, 0.0095)

    flange_joint = proximity(local_radius, 0.1715, 0.0030, 0.013)
    rim_joint = proximity(local_radius, 0.3310, 0.0025, 0.012)
    root_joint = proximity(local_radius, 0.1410, 0.0030, 0.014)

    return (
        spoke_joint, bolt_joint, flange_joint,
        rim_joint, root_joint, bolt_distance
    )


spoke_joint, bolt_joint, flange_joint, rim_joint, root_joint, bolt_distance = (
    joint_geometry(y, z)
)

plate_height_mask = inverse(smoothstep(axial, 0.290, 0.297))

spoke_seat = product(outside, plate_height_mask, spoke_joint)
bolt_seat = mul(flange_face, bolt_joint)

seam_dirt = largest(
    product(outside, flange_joint, plate_height_mask),
    spoke_seat,
    bolt_seat,
    mul(rim_joint, 0.83),
    product(inside, root_joint, 0.80),
    mul(weld_field, 0.74)
)

# Source points above the shaded surface make deposits descend from real
# joints. Their projected lengths change with the local paint condition.

drip_length = total(
    0.019,
    mul(long_streaks, 0.052),
    mul(runoff, 0.015)
)

above_z = add(z, drip_length)

above_spoke, above_bolt, above_flange, above_rim, above_root, above_distance = (
    joint_geometry(y, above_z)
)

downstream = largest(
    product(outside_cheek, above_spoke, 0.65),
    product(outside, above_bolt, 0.97),
    product(outside, above_flange, 0.85),
    mul(above_rim, 0.92),
    product(inside, above_root, 0.72)
)

drip_pattern = clamp(total(
    mul(smoothstep(runoff, 0.49, 0.71), 0.70),
    mul(smoothstep(fine_runoff, 0.52, 0.73), 0.41)
))

drips = product(
    downstream, drip_pattern,
    inverse(mul(hardware, 0.80))
)

# Local grease around the two real lubrication fittings.

grease_fields = []

for location in grease_locations:
    distance = vector_math('DISTANCE', position, location)
    grease_fields.append(
        inverse(smoothstep(distance, 0.009, 0.032))
    )

grease_socket = maximum(grease_fields[0], grease_fields[1])

journal_grease = product(
    journal,
    proximity(axial, 0.322, 0.003, 0.017),
    add(0.62, mul(paint_cloud, 0.38))
)

grease = clamp(largest(
    mul(grease_socket, add(0.56, mul(breakup, 0.65))),
    journal_grease,
    product(joint_dirt, hardware, 0.48)
))


# -------------------------------------------------------------------------
# Spatially constrained coating loss.
# -------------------------------------------------------------------------

# The empty barrel retains coating between bands of repeated net contact.

winding_band = clamp(total(
    0.30,
    mul(centred(rope_tracks), 1.64),
    mul(centred(fine_rope_tracks), 0.54),
    mul(centred(weather), 0.61),
    mul(proximity(x, -0.149, 0.008, 0.050), 0.18),
    mul(proximity(x, 0.073, 0.013, 0.068), 0.25),
    mul(proximity(x, 0.218, 0.004, 0.026), 0.12)
))

barrel_abrasion = mul(barrel, winding_band)

inside_rim_rub = product(
    inside_cheek,
    smoothstep(radius, 0.290, 0.328),
    add(0.20, mul(rim_scoring, 0.39))
)

inside_root_rub = product(
    inside_cheek,
    inverse(smoothstep(radius, 0.145, 0.172)),
    add(0.12, mul(rope_tracks, 0.24))
)

rim_rub = product(
    rim_region,
    total(
        mul(centred(rim_scoring), 0.51),
        mul(centred(weather), 0.52)
    )
)

bolt_edge_rub = product(
    bolt_seat,
    smoothstep(breakup, 0.33, 0.68),
    0.49
)

seam_edge_rub = product(
    maximum(spoke_seat, mul(rim_joint, 0.63)),
    smoothstep(paint_cloud, 0.31, 0.71),
    0.28
)

exposure = maximum(
    0.0,
    total(
        edge_exposure,
        barrel_abrasion,
        inside_rim_rub,
        inside_root_rub,
        rim_rub,
        bolt_edge_rub,
        seam_edge_rub
    )
)

damage_variation = total(
    mul(centred(weather), 0.74),
    mul(centred(paint_cloud), 1.03),
    mul(centred(breakup), 0.91),
    mul(centred(granules), 0.59),
    mul(centred(micro), 0.25)
)

# No independent chip noise is allowed to expose metal on clean plate faces.

damage_permission = product(
    smoothstep(exposure, 0.115, 0.37),
    inverse(smoothstep(exposure, 0.93, 1.18))
)

damage = add(
    exposure,
    mul(damage_variation, damage_permission)
)

primer_mask = smoothstep(
    damage, 0.435, 0.480,
    "Coating worn down to grey primer"
)

metal_mask = smoothstep(
    damage, 0.538, 0.584,
    "Primer worn through to steel"
)

primer_only = mul(primer_mask, inverse(metal_mask))

working_contact = clamp(total(
    contact,
    mul(barrel_abrasion, 0.65),
    mul(inside_rim_rub, 0.56),
    mul(inside_root_rub, 0.43),
    mul(journal, 0.16)
))

age = clamp(total(
    0.50,
    mul(centred(weather), 1.09),
    mul(centred(paint_cloud), 0.81),
    mul(centred(pitting), 0.47),
    mul(seam_dirt, 0.27),
    mul(joint_dirt, 0.23)
))

rust_tendency = total(
    0.26,
    mul(age, 0.93),
    mul(centred(breakup), 0.59),
    mul(centred(granules), 0.44),
    mul(working_contact, -1.08),
    mul(grease, -0.25)
)

rust = product(
    metal_mask,
    smoothstep(rust_tendency, 0.16, 0.61)
)

bright_steel = mul(metal_mask, inverse(rust))

# Underfilm corrosion and restrained rust bleed along damaged boundaries.

rust_margin = product(
    smoothstep(damage, 0.32, 0.53),
    inverse(smoothstep(damage, 0.57, 0.76)),
    smoothstep(age, 0.30, 0.73),
    inverse(mul(working_contact, 0.80))
)

rust_run = product(
    drips,
    smoothstep(age, 0.29, 0.67),
    smoothstep(runoff, 0.40, 0.66)
)


# -------------------------------------------------------------------------
# Paint pigments and metal colours, specified in linear RGB.
# -------------------------------------------------------------------------

fade = clamp(total(
    0.45,
    mul(centred(weather), 1.28),
    mul(centred(paint_cloud), 0.64),
    mul(centred(long_streaks), 0.25),
    mul(smoothstep(z, -0.16, 0.32), 0.15)
))

green = color_mix(
    (0.010, 0.041, 0.027),
    (0.048, 0.151, 0.099),
    fade,
    "Faded dark green marine enamel"
)

chalk = product(
    smoothstep(paint_cloud, 0.42, 0.76),
    add(0.31, mul(weather, 0.49))
)

green = color_mix(
    green,
    (0.105, 0.199, 0.151),
    mul(chalk, 0.51),
    "Chalked green pigment"
)

yellow = color_mix(
    (0.435, 0.195, 0.009),
    (0.898, 0.529, 0.038),
    fade,
    "Aged safety yellow"
)

yellow = color_mix(
    yellow,
    (0.788, 0.552, 0.163),
    mul(chalk, 0.47)
)

yellow_mask = smoothstep(
    add(yellow_field, mul(centred(granules), 0.14)),
    0.41, 0.58
)

enamel = color_mix(green, yellow, yellow_mask)

enamel = color_mix(
    enamel,
    (0.021, 0.032, 0.025),
    product(weld_field, joint_dirt, 0.26)
)

primer = color_mix(
    (0.094, 0.105, 0.099),
    (0.254, 0.262, 0.239),
    clamp(total(
        0.39,
        mul(centred(granules), 1.02),
        mul(centred(weather), 0.61)
    )),
    "Weathered grey zinc primer"
)

coating = color_mix(enamel, primer, primer_mask)

coating = color_mix(
    coating,
    (0.105, 0.035, 0.010),
    mul(rust_margin, 0.62),
    "Oxide creeping beneath enamel"
)

steel_tone = clamp(total(
    0.09,
    mul(working_contact, 0.73),
    mul(centred(turning), 0.28),
    mul(centred(granules), 0.21),
    mul(joint_dirt, -0.26)
))

steel = color_mix(
    (0.115, 0.127, 0.125),
    (0.573, 0.597, 0.583),
    steel_tone,
    "Dark steel to burnished working steel"
)

steel = color_mix(
    steel,
    (0.671, 0.689, 0.657),
    product(
        working_contact,
        smoothstep(turning, 0.57, 0.77),
        0.32
    )
)

oxide_colour = color_mix(
    (0.038, 0.010, 0.0035),
    (0.216, 0.054, 0.010),
    clamp(total(
        0.45,
        mul(centred(breakup), 1.35),
        mul(centred(pitting), 0.78)
    )),
    "Dark layered iron oxide"
)

oxide_colour = color_mix(
    oxide_colour,
    (0.352, 0.112, 0.024),
    product(
        smoothstep(granules, 0.50, 0.75),
        smoothstep(age, 0.34, 0.70),
        0.72
    ),
    "Fresh ochre corrosion"
)

base_colour = color_mix(coating, steel, metal_mask)
base_colour = color_mix(base_colour, oxide_colour, rust)

base_colour = color_mix(
    base_colour,
    (0.159, 0.050, 0.012),
    mul(rust_run, 0.42),
    "Rust runoff below fittings"
)


# -------------------------------------------------------------------------
# Joint grime, salt deposits and the wet lower circumference.
# -------------------------------------------------------------------------

cavity = clamp(total(
    mul(joint_dirt, 0.53),
    mul(seam_dirt, 0.43),
    mul(weld_field, 0.10),
    mul(centred(granules), 0.10)
))

cavity = mul(
    cavity,
    inverse(mul(working_contact, 0.45))
)

base_colour = color_mix(
    base_colour,
    (0.009, 0.013, 0.010),
    mul(cavity, 0.65),
    "Grime at weld toes and flange seats"
)

base_colour = color_mix(
    base_colour,
    (0.014, 0.011, 0.006),
    mul(grease, 0.79),
    "Old bearing grease"
)

wet_height = total(
    z,
    mul(centred(weather), 0.071),
    mul(centred(long_streaks), 0.030),
    mul(centred(breakup), 0.008)
)

wet = inverse(smoothstep(wet_height, -0.327, -0.075))

wet = clamp(total(
    mul(wet, 0.89),
    mul(drips, 0.15),
    mul(grease, 0.22)
))

salt_grain = smoothstep(
    total(
        mul(granules, 0.55),
        mul(micro, 0.20),
        mul(fine_runoff, 0.25)
    ),
    0.42, 0.65
)

salt = clamp(total(
    product(drips, salt_grain, 0.62),
    product(seam_dirt, salt_grain, 0.33),
    product(
        smoothstep(fine_runoff, 0.57, 0.74),
        smoothstep(runoff, 0.52, 0.72),
        0.15
    ),
    product(
        proximity(wet_height, -0.204, 0.004, 0.042),
        salt_grain, 0.17
    )
))

salt = product(
    salt,
    inverse(mul(wet, 0.73)),
    inverse(mul(grease, 0.91)),
    inverse(mul(bright_steel, 0.62))
)

base_colour = color_mix(
    base_colour,
    (0.474, 0.505, 0.446),
    mul(salt, 0.52),
    "Dried sea salt deposits"
)

wet_dark_colour = color_mix(
    (0.008, 0.019, 0.014),
    (0.035, 0.046, 0.038),
    yellow_mask
)

base_colour = color_mix(
    base_colour,
    wet_dark_colour,
    product(
        wet,
        inverse(mul(bright_steel, 0.81)),
        0.25
    ),
    "Wet lower surfaces"
)


# -------------------------------------------------------------------------
# Metallic and roughness channels.
# -------------------------------------------------------------------------

metallic = clamp(product(
    bright_steel,
    inverse(mul(salt, 0.82)),
    inverse(mul(grease, 0.75)),
    inverse(mul(cavity, 0.19))
))

paint_roughness = clamp(total(
    0.454,
    mul(fade, 0.16),
    mul(centred(granules), 0.17),
    mul(chalk, 0.11),
    mul(weld_field, 0.04)
))

steel_roughness = clamp(total(
    0.492,
    mul(working_contact, -0.279),
    mul(centred(turning), 0.13),
    mul(centred(micro), 0.09),
    mul(joint_dirt, 0.10)
))

roughness = lerp(paint_roughness, 0.684, primer_only)
roughness = lerp(roughness, steel_roughness, metal_mask)

roughness = lerp(
    roughness,
    add(0.735, mul(centred(pitting), 0.20)),
    rust
)

roughness = lerp(roughness, 0.776, mul(salt, 0.81))
roughness = lerp(roughness, 0.235, mul(grease, 0.86))

roughness = lerp(
    roughness,
    add(0.146, mul(granules, 0.095)),
    mul(wet, 0.79)
)

roughness = clamp(roughness)


# -------------------------------------------------------------------------
# Normal detail.
# The large weld shape is real geometry. Short irregular surface ripples,
# paint steps and corrosion pits are represented in the bakeable normal.
# -------------------------------------------------------------------------

weld_grain = noise(
    position, 310.0, 3.1, 0.72, 0.44,
    "Irregular deposited weld texture"
)

weld_grain_fine = noise(
    position, 675.0, 2.0, 0.59, 0.22,
    "Small weld inclusions"
)

coating_height = total(
    mul(inverse(primer_mask), 0.48),
    mul(inverse(metal_mask), 0.31),
    mul(rust_margin, 0.13),
    mul(salt, 0.17)
)

oxide_height = product(
    rust,
    total(
        mul(centred(pitting), 0.73),
        mul(centred(granules), 0.45),
        mul(centred(micro), 0.21)
    )
)

weld_height = product(
    weld_field,
    total(
        mul(centred(weld_grain), 0.92),
        mul(centred(weld_grain_fine), 0.26)
    )
)

surface_height = total(
    coating_height,
    oxide_height,
    weld_height,
    mul(centred(granules), 0.075)
)

bump_coarse = node("ShaderNodeBump", "Paint edges and oxide relief")
bump_coarse.inputs["Strength"].default_value = 0.68
bump_coarse.inputs["Distance"].default_value = 0.00032
connect(surface_height, bump_coarse.inputs["Height"])

fine_height = total(
    mul(centred(micro), 0.43),
    product(centred(turning), bright_steel, 0.53),
    product(centred(fine_rope_tracks), barrel, 0.36),
    product(centred(rim_scoring), rim_region, 0.28),
    product(centred(pitting), rust, 0.38),
    product(centred(fine_runoff), salt, 0.28)
)

bump_fine = node("ShaderNodeBump", "Surface grain and polished scoring")
bump_fine.inputs["Strength"].default_value = 0.47
bump_fine.inputs["Distance"].default_value = 0.000086
connect(fine_height, bump_fine.inputs["Height"])
connect(bump_coarse.outputs["Normal"], bump_fine.inputs["Normal"])


# -------------------------------------------------------------------------
# One Principled BSDF and the four retained material channels.
# -------------------------------------------------------------------------

principled = node("ShaderNodeBsdfPrincipled", "NetDrum marine steel")
connect(base_colour, principled.inputs["Base Color"])
connect(metallic, principled.inputs["Metallic"])
connect(roughness, principled.inputs["Roughness"])
connect(bump_fine.outputs["Normal"], principled.inputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Surface")
connect(principled.outputs["BSDF"], output.inputs["Surface"])
output.is_active_output = True

# Arrange the procedural graph in dependency order for inspection.

for n in nodes:
    depth = node_depth.get(n.name, 0)
    row = depth_rows.get(depth, 0)
    depth_rows[depth] = row + 1

    n.location = (depth * 245.0, -row * 325.0)
    n.width = 185.0

principled.width = 265.0
output.width = 190.0
principled.location.y = 0.0
output.location.y = 0.0

mesh.materials.append(material)

for polygon in mesh.polygons:
    polygon.material_index = 0

mesh.update()

drum.location = (0.0, 0.0, 0.0)
drum.rotation_euler = (0.0, 0.0, 0.0)
drum.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = drum
drum.select_set(True)
