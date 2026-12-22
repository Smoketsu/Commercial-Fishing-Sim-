import bpy
import math
import random

# NetDrum
# Construction dimensions are millimetres. Mesh coordinates are metres.
# Axle along X, front towards -Y, base at Z = 0.
#
# Overall axle length                 740 mm
# Maximum cheek diameter              730 mm
# Barrel outside diameter             270 mm
# Hollow journal outside diameter     130 mm
# Hollow journal inside diameter       90 mm
# Clear distance between cheeks       515 mm
# Maximum non-journal half-width       292 mm

random.seed(813704)
rng = random.Random(813704)

PI = math.pi
TAU = 2.0 * PI
SIN = math.sin
COS = math.cos
MM = 0.001

CENTRE_Z = 365.0
RADIAL_SEGMENTS = 80
SPOKE_OFFSET = math.radians(8.5)

INNER_FACE = 257.5
OUTER_FACE = 268.5
FLANGE_FACE = 278.5
CLEARANCE_LIMIT = 292.0
JOURNAL_RADIUS = 65.0

vertices = []
faces = []
smooth_faces = []
sharp_edges = set()

wear_data = []
finish_data = []
position_data = []

# Wear attributes contain edge exposure, polishing and joint dirt.
# Finish attributes contain safety enamel, weld and hardware masks.


def vertex(x, y, z, wear, finish):
    radius = math.sqrt(y * y + z * z)

    if abs(x) > CLEARANCE_LIMIT + 0.00001:
        assert radius <= JOURNAL_RADIUS + 0.00001
        assert abs(x) <= 370.00001

    index = len(vertices)

    vertices.append((
        x * MM,
        y * MM,
        (z + CENTRE_Z) * MM
    ))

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
        x,
        radius,
        (exposure, polish, dirt),
        (yellow, weld, hardware),
        hard,
        jitter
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
                    wear,
                    finish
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
# Continuous hollow shell.
#
# The meridian starts inside the barrel, passes through the hollow journal,
# follows its machined exterior and stepped collar, crosses the low flange
# and cheek, rounds the slim rolled rim, then returns to the barrel.
#
# Mirroring the meridian closes the shell through the hollow centre.
# -------------------------------------------------------------------------

S = section

right_profile = [
    # Inner barrel wall and the back of the journal boss.

    S(260.0, 120.0, 0.10, 0.02, 0.76, hard=True),
    S(260.0, 45.0, 0.86, 0.13, 0.86, hard=True),

    # Continuous 90 mm bore and dressed journal mouth.

    S(367.0, 45.0, 1.08, 0.42, 0.57, hard=True),
    S(370.0, 48.0, 1.25, 0.87, 0.15, hard=True),
    S(370.0, 62.0, 1.22, 0.84, 0.12, hard=True),
    S(367.0, 65.0, 1.29, 0.99, 0.05, hard=True),

    # Polished 130 mm journal with a shallow grease relief.

    S(308.0, 65.0, 1.25, 0.98, 0.08, hard=True),
    S(306.0, 64.0, 1.12, 0.42, 0.68, hard=True),
    S(302.0, 64.0, 1.08, 0.34, 0.81, hard=True),
    S(300.0, 65.0, 1.19, 0.84, 0.29, hard=True),
    S(291.5, 65.0, 1.20, 0.91, 0.19, hard=True),

    # Short stepped collar entirely inside the frame clearance.

    S(290.0, 66.5, 1.13, 0.76, 0.23, hard=True),
    S(290.0, 70.0, 1.08, 0.63, 0.29, hard=True),
    S(288.5, 71.5, 1.16, 0.72, 0.21, hard=True),
    S(284.0, 71.5, 0.93, 0.48, 0.39, hard=True),
    S(284.0, 77.0, 0.65, 0.32, 0.43, hard=True),
    S(282.0, 79.0, 0.78, 0.40, 0.32, hard=True),
    S(FLANGE_FACE, 79.0, 0.21, 0.08, 0.58, hard=True),

    # Shallow bolted hub flange.

    S(FLANGE_FACE, 165.0, 0.18, 0.12, 0.12, hard=True),
    S(276.0, 168.0, 0.67, 0.30, 0.18, hard=True),
    S(274.0, 168.0, 0.24, 0.09, 0.43, hard=True),

    # Low deposited flange fillet.

    S(271.2, 171.4, 0.43, 0.13, 0.51,
      weld=1.0, jitter=0.49),

    S(OUTER_FACE, 175.0, 0.04, 0.02, 0.15, hard=True),

    # Outer surface of the 11 mm cheek plate.

    S(OUTER_FACE, 330.0, 0.05, 0.04, 0.15, hard=True),

    # Outer rim weld.

    S(270.7, 333.0, 0.42, 0.18, 0.46,
      weld=1.0, jitter=0.54),

    S(273.0, 336.0, 0.53, 0.25, 0.27,
      yellow=1.0, weld=0.25),

    # Slim rolled steel rim with a rounded safety-yellow working edge.

    S(277.0, 340.0, 0.40, 0.31, 0.14, yellow=1.0),
    S(279.4, 345.0, 0.48, 0.43, 0.08, yellow=1.0),
    S(280.0, 351.0, 0.45, 0.48, 0.08, yellow=1.0),
    S(278.0, 358.0, 0.56, 0.58, 0.06, yellow=1.0),
    S(273.0, 363.0, 0.66, 0.73, 0.05, yellow=1.0),
    S(266.0, 365.0, 0.73, 0.85, 0.04, yellow=1.0),
    S(260.0, 364.0, 0.70, 0.86, 0.05, yellow=1.0),
    S(255.0, 360.0, 0.64, 0.79, 0.07, yellow=1.0),
    S(252.5, 354.0, 0.56, 0.70, 0.08, yellow=1.0),
    S(252.0, 347.0, 0.61, 0.76, 0.10, yellow=1.0),
    S(254.0, 340.0, 0.67, 0.81, 0.13, yellow=1.0),
    S(255.0, 336.0, 0.49, 0.58, 0.22, yellow=1.0),

    # Inner rim fillet and net-facing cheek.

    S(255.6, 333.0, 0.49, 0.48, 0.39,
      weld=1.0, jitter=0.42),

    S(INNER_FACE, 330.0, 0.23, 0.40, 0.11, hard=True),
    S(INNER_FACE, 144.0, 0.19, 0.33, 0.18, hard=True),

    # Barrel-to-cheek weld.

    S(253.7, 141.0, 0.42, 0.31, 0.43,
      weld=0.90, jitter=0.38),

    S(251.0, 138.0, 0.54, 0.48, 0.30,
      weld=1.0, jitter=0.46),

    # 270 mm net-bearing barrel.

    S(248.5, 135.0, 0.13, 0.72, 0.09, hard=True),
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
# Eight low-profile tapered reinforcing webs per cheek.
#
# The webs retain their dressed corners, changing section and welded feet.
# Their highest crowns remain below 289 mm from the drum centre.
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
    rise_variation = rng.uniform(-0.34, 0.34)

    stations = [
        (167.5, 275.0, 9.1),
        (181.0, 287.5 + rise_variation, 9.1),
        (310.0, 280.5 + rise_variation * 0.5, 8.0),
        (339.0, 274.5, 7.5),
    ]

    rings = []

    for k, (radius, top, width) in enumerate(stations):
        width += width_variation

        end_wear = 0.13 if k in (0, 3) else 0.0
        edge_wear = rng.uniform(0.43, 0.56) + end_wear

        cross_section = [
            (267.4, -width,
             (0.05, 0.03, 0.59)),

            (top - 1.6, -width,
             (edge_wear, 0.28, 0.13)),

            (top, -width + 1.6,
             (edge_wear + 0.08, 0.39, 0.08)),

            (top + 0.14, 0.0,
             (0.04 + end_wear, 0.15, 0.05)),

            (top, width - 1.6,
             (edge_wear + 0.05, 0.35, 0.08)),

            (top - 1.6, width,
             (edge_wear, 0.26, 0.14)),

            (267.4, width,
             (0.05, 0.03, 0.62)),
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
    # Shallow irregular fillet welds along both sides of each web.

    rings = []
    count = 10

    start = rng.uniform(172.0, 175.0)
    finish = rng.uniform(332.0, 335.0)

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
            web_half_width + 5.4 + width_bias
            + 0.48 * SIN(4.8 * u + phase)
            + rng.uniform(-0.75, 0.75)
        )

        crown = rng.uniform(2.10, 3.15)
        height = rng.uniform(4.4, 5.7)

        if j in (0, count):
            outer -= 1.6
            crown *= 0.66
            height *= 0.78

        profile = [
            (267.55, inner,
             (0.07, 0.03, 0.76)),

            (OUTER_FACE + height, inner,
             (0.28, 0.10, 0.47)),

            (OUTER_FACE + crown,
             inner + (outer - inner) * 0.61,
             (rng.uniform(0.32, 0.51), 0.15, 0.32)),

            (267.55, outer,
             (0.14, 0.06, 0.64)),
        ]

        if flank < 0:
            profile.reverse()

        ring = [
            radial_vertex(
                side, angle, radius, axial,
                flank * transverse,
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
# Low-profile flange fasteners, washers and lubrication fittings.
# All hardware is contained within the 292 mm half-width allowance.
# -------------------------------------------------------------------------

def make_bolt(side, angle):
    bolt_circle = 143.0

    cy = bolt_circle * COS(angle)
    cz = bolt_circle * SIN(angle)

    wrench_wear = rng.uniform(0.69, 1.00)
    oxidation = rng.uniform(0.12, 0.38)

    washer = [
        S(281.3, 0.0, 0.74, 0.29, 0.54, hardware=1.0),

        S(281.3, 17.6, 0.82, 0.44, 0.27,
          hardware=1.0, hard=True),

        S(280.4, 19.0, 1.06, 0.48, 0.26,
          hardware=1.0, hard=True),

        S(278.0, 19.0, 0.52, 0.18, 0.65,
          hardware=1.0, hard=True),

        S(278.0, 0.0, 0.34, 0.04, 0.79, hardware=1.0),
    ]

    lathe(
        washer, 12, side, cy, cz,
        phase=rng.uniform(0.0, TAU),
        smooth=True
    )

    head = [
        S(290.7, 0.0, 0.46, 0.24, oxidation, hardware=1.0),

        S(290.7, 13.25, wrench_wear, 0.53, oxidation,
          hardware=1.0),

        S(288.9, 15.55, 1.13, 0.69, 0.13,
          hardware=1.0),

        S(280.9, 15.55, 0.63, 0.32, 0.47,
          hardware=1.0),

        S(280.9, 0.0, 0.30, 0.05, 0.70, hardware=1.0),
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
        (side * FLANGE_FACE * MM, cy * MM, cz * MM)
    )

    # Compact hexagonal base for a low-height grease nipple.

    base = [
        S(283.4, 0.0, 1.15, 0.45, 0.41, hardware=1.0),
        S(283.4, 8.25, 1.16, 0.60, 0.26, hardware=1.0),
        S(282.3, 9.4, 1.24, 0.70, 0.18, hardware=1.0),
        S(278.0, 9.4, 0.92, 0.25, 0.78, hardware=1.0),
        S(278.0, 0.0, 0.52, 0.08, 0.87, hardware=1.0),
    ]

    lathe(
        base, 6, side, cy, cz,
        phase=rng.uniform(0.0, PI / 3.0),
        smooth=False
    )

    # Rounded button head, narrow neck and visible central check ball.

    nipple = [
        S(291.4, 0.0, 1.31, 0.95, 0.08, hardware=1.0),

        S(291.1, 1.35, 1.26, 0.87, 0.12,
          hardware=1.0, hard=True),

        S(290.6, 1.95, 1.10, 0.52, 0.64,
          hardware=1.0, hard=True),

        S(290.6, 3.8, 1.23, 0.79, 0.14, hardware=1.0),
        S(289.7, 5.2, 1.26, 0.90, 0.11, hardware=1.0),
        S(288.2, 5.7, 1.28, 0.92, 0.10, hardware=1.0),
        S(287.1, 5.4, 1.25, 0.87, 0.13, hardware=1.0),
        S(286.0, 3.65, 1.13, 0.61, 0.39, hardware=1.0),
        S(284.6, 3.65, 1.02, 0.45, 0.58, hardware=1.0),

        S(283.0, 5.6, 1.08, 0.53, 0.53,
          hardware=1.0, hard=True),

        S(283.0, 0.0, 0.71, 0.16, 0.70, hardware=1.0),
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
        side,
        SPOKE_OFFSET + fitting_index * TAU / 8.0
    )


# -------------------------------------------------------------------------
# Build the single mesh and verify dimensions, triangle budget and winding.
# -------------------------------------------------------------------------

triangle_count = sum(len(polygon) - 2 for polygon in faces)

assert triangle_count <= 20000, "NetDrum exceeds its triangle budget"
assert INNER_FACE >= 250.0
assert abs(min(v[2] for v in vertices)) < 0.000001
assert abs(max(v[2] for v in vertices) - 0.730) < 0.000001
assert abs(max(v[0] for v in vertices) - 0.370) < 0.000001
assert abs(min(v[0] for v in vertices) + 0.370) < 0.000001

for px, py, pz in position_data:
    radial_distance = math.sqrt(py * py + pz * pz)

    if radial_distance > 0.065001:
        assert abs(px) <= 0.292001

    if radial_distance >= 0.144:
        assert abs(px) >= 0.250 - 0.000001

edge_balance = {}
edge_usage = {}

for polygon in faces:
    for j, a in enumerate(polygon):
        b = polygon[(j + 1) % len(polygon)]
        edge_key = (min(a, b), max(a, b))

        edge_usage[edge_key] = edge_usage.get(edge_key, 0) + 1
        edge_balance[edge_key] = (
            edge_balance.get(edge_key, 0)
            + (1 if a < b else -1)
        )

assert all(count == 2 for count in edge_usage.values())
assert all(balance == 0 for balance in edge_balance.values())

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
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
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
# Metric texture coordinates remain attached to the mesh.
# Geometry attributes constrain coating damage to physical working areas.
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

edge_exposure, contact, joint_dirt = separate(
    attribute("ND_wear")
)

yellow_field, weld_field, hardware = separate(
    attribute("ND_finish")
)

axial = absolute(x)

radius = vector_math(
    'LENGTH',
    combine(0.0, y, z)
)


# -------------------------------------------------------------------------
# Independent scales for historic wear, oxidation and recent abrasion.
# -------------------------------------------------------------------------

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

runoff = noise(
    stretch(position, (128.0, 155.0, 8.0)),
    1.0, 3.3, 0.60, 0.28,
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
    combine(
        mul(radius, 365.0),
        mul(x, 122.0),
        mul(add(y, z), 3.7)
    ),
    1.0, 2.8, 0.62, 0.15,
    "Worn circumference"
)


# -------------------------------------------------------------------------
# Analytic contact and joint masks fitted to the revised axial dimensions.
# -------------------------------------------------------------------------

outside = smoothstep(axial, 0.2630, 0.2680)
inside = inverse(smoothstep(axial, 0.2580, 0.2640))

barrel = product(
    inverse(smoothstep(axial, 0.247, 0.251)),
    band(radius, 0.1340, 0.1357, 0.0010)
)

inside_cheek = product(
    inside,
    smoothstep(axial, 0.252, 0.257),
    band(radius, 0.143, 0.332, 0.003)
)

outside_cheek = product(
    outside,
    band(radius, 0.169, 0.335, 0.004)
)

rim_region = smoothstep(radius, 0.333, 0.339)

flange_face = product(
    smoothstep(axial, 0.2750, 0.2780),
    inverse(smoothstep(axial, 0.2790, 0.2820)),
    band(radius, 0.078, 0.168, 0.003)
)

journal = product(
    smoothstep(axial, 0.2900, 0.2915),
    band(radius, 0.0440, 0.0652, 0.0008)
)

journal_surface = product(
    smoothstep(axial, 0.2900, 0.2915),
    smoothstep(radius, 0.0610, 0.0635),
    inverse(smoothstep(radius, 0.0653, 0.0665))
)

journal_end = product(
    smoothstep(axial, 0.3660, 0.3698),
    band(radius, 0.0450, 0.0650, 0.0010)
)

journal_bore = product(
    smoothstep(axial, 0.2595, 0.2610),
    inverse(smoothstep(radius, 0.0452, 0.0470))
)

collar = product(
    smoothstep(axial, 0.2785, 0.2820),
    inverse(smoothstep(axial, 0.2915, 0.2930)),
    band(radius, 0.0640, 0.0790, 0.0015)
)

machined_steel = largest(
    journal_surface,
    journal_end,
    journal_bore,
    mul(collar, 0.87)
)


def joint_geometry(y_value, z_value):
    local_radius = vector_math(
        'LENGTH',
        combine(0.0, y_value, z_value)
    )

    angle = math_node('ARCTAN2', z_value, y_value)
    folded = mul(sub(angle, SPOKE_OFFSET), 4.0)

    distance_spoke = product(
        absolute(math_node('SINE', folded)),
        local_radius,
        0.25
    )

    distance_bolt_axis = product(
        absolute(math_node('COSINE', folded)),
        local_radius,
        0.25
    )

    bolt_distance = vector_math(
        'LENGTH',
        combine(
            sub(local_radius, 0.143),
            distance_bolt_axis,
            0.0
        )
    )

    spoke_joint = product(
        band(local_radius, 0.172, 0.335, 0.005),
        proximity(distance_spoke, 0.0115, 0.0028, 0.0100)
    )

    bolt_joint = proximity(
        bolt_distance, 0.0186, 0.0020, 0.0095
    )

    flange_joint = proximity(
        local_radius, 0.1715, 0.0030, 0.013
    )

    rim_joint = proximity(
        local_radius, 0.3330, 0.0025, 0.012
    )

    root_joint = proximity(
        local_radius, 0.1410, 0.0030, 0.014
    )

    collar_joint = proximity(
        local_radius, 0.0790, 0.0015, 0.0080
    )

    return (
        spoke_joint,
        bolt_joint,
        flange_joint,
        rim_joint,
        root_joint,
        collar_joint
    )


(
    spoke_joint,
    bolt_joint,
    flange_joint,
    rim_joint,
    root_joint,
    collar_joint
) = joint_geometry(y, z)

plate_height_mask = inverse(
    smoothstep(axial, 0.2710, 0.2760)
)

spoke_seat = product(
    outside, plate_height_mask, spoke_joint
)

bolt_seat = mul(flange_face, bolt_joint)

seam_dirt = largest(
    product(outside, flange_joint, plate_height_mask),
    spoke_seat,
    bolt_seat,
    mul(rim_joint, 0.83),
    product(inside, root_joint, 0.80),
    product(flange_face, collar_joint, 0.86),
    mul(weld_field, 0.74)
)


# Project deposits downwards from actual joints and flange seats.

drip_length = total(
    0.019,
    mul(long_streaks, 0.052),
    mul(runoff, 0.015)
)

above_z = add(z, drip_length)

(
    above_spoke,
    above_bolt,
    above_flange,
    above_rim,
    above_root,
    above_collar
) = joint_geometry(y, above_z)

downstream = largest(
    product(outside_cheek, above_spoke, 0.65),
    product(outside, above_bolt, 0.97),
    product(outside, above_flange, 0.85),
    mul(above_rim, 0.92),
    product(inside, above_root, 0.72),
    product(flange_face, above_collar, 0.74)
)

drip_pattern = clamp(total(
    mul(smoothstep(runoff, 0.49, 0.71), 0.70),
    mul(smoothstep(fine_runoff, 0.52, 0.73), 0.41)
))

drips = product(
    downstream,
    drip_pattern,
    inverse(mul(hardware, 0.80)),
    inverse(mul(machined_steel, 0.90))
)


# -------------------------------------------------------------------------
# Polished journals, turning marks and grease accumulation.
# -------------------------------------------------------------------------

grease_fields = []

for location in grease_locations:
    distance = vector_math('DISTANCE', position, location)

    grease_fields.append(
        inverse(smoothstep(distance, 0.009, 0.032))
    )

grease_socket = maximum(grease_fields[0], grease_fields[1])

journal_axial_grain = noise(
    stretch(position, (1750.0, 4.0, 4.0)),
    1.0, 2.1, 0.55, 0.025,
    "Lathe feed marks on bearing surfaces"
)

journal_fine_grain = noise(
    stretch(position, (3250.0, 7.0, 7.0)),
    1.0, 1.5, 0.53, 0.0,
    "Fine circumferential machining"
)

journal_face_grain = noise(
    combine(
        mul(radius, 1800.0),
        mul(x, 2.7),
        mul(add(y, z), 4.0)
    ),
    1.0, 2.1, 0.56, 0.04,
    "Concentric end-face turning marks"
)

journal_scoring = lerp(
    journal_axial_grain,
    journal_face_grain,
    journal_end
)

bearing_tracks = noise(
    stretch(position, (155.0, 5.0, 5.0)),
    1.0, 3.0, 0.61, 0.07,
    "Uneven bearing polish"
)

grease_edge_noise = noise(
    stretch(position, (93.0, 22.0, 22.0)),
    1.0, 3.0, 0.64, 0.19,
    "Grease squeezed from the journal"
)

grease_axial = total(
    axial,
    mul(centred(grease_edge_noise), 0.0028),
    mul(centred(granules), 0.0006)
)

grease_relief = product(
    journal_surface,
    proximity(grease_axial, 0.3040, 0.0022, 0.0050)
)

grease_film = product(
    journal_surface,
    proximity(grease_axial, 0.3030, 0.0040, 0.0135),
    add(0.34, mul(grease_edge_noise, 0.57))
)

journal_grease = maximum(
    grease_relief,
    grease_film
)

collar_grease = product(
    collar,
    largest(
        proximity(axial, 0.2840, 0.0007, 0.0037),
        proximity(axial, 0.2900, 0.0005, 0.0024)
    ),
    add(0.30, mul(breakup, 0.53))
)

grease = clamp(largest(
    mul(grease_socket, add(0.56, mul(breakup, 0.65))),
    journal_grease,
    collar_grease,
    product(joint_dirt, hardware, 0.48)
))


# Restrict light oxidation to exposed journal ends, bore lips,
# grease-band shoulders and the stepped collar.

journal_rust_sites = largest(
    product(
        journal_surface,
        proximity(axial, 0.3668, 0.0006, 0.0075)
    ),
    product(
        journal_surface,
        proximity(axial, 0.3100, 0.0005, 0.0040),
        0.65
    ),
    product(
        journal_surface,
        proximity(axial, 0.2970, 0.0005, 0.0040),
        0.55
    ),
    product(
        journal_end,
        proximity(radius, 0.0480, 0.0010, 0.0055),
        0.90
    ),
    product(
        journal_end,
        proximity(radius, 0.0620, 0.0010, 0.0045),
        0.80
    ),
    mul(collar, 0.73),
    product(
        journal_bore,
        inverse(smoothstep(axial, 0.350, 0.367)),
        0.66
    )
)

journal_oxide_pattern = smoothstep(
    total(
        mul(centred(paint_cloud), 0.70),
        mul(centred(breakup), 0.95),
        mul(centred(granules), 0.72),
        mul(centred(pitting), 0.44),
        mul(centred(bearing_tracks), 0.30)
    ),
    0.045, 0.255,
    "Small irregular journal oxidation"
)

journal_oxide = product(
    journal_rust_sites,
    journal_oxide_pattern,
    inverse(mul(grease, 0.92)),
    0.80
)


# -------------------------------------------------------------------------
# Spatially constrained coating loss.
# -------------------------------------------------------------------------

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
    smoothstep(radius, 0.290, 0.330),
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

collar_edge_rub = product(
    flange_face,
    collar_joint,
    smoothstep(breakup, 0.32, 0.68),
    0.34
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
        seam_edge_rub,
        collar_edge_rub
    )
)

damage_variation = total(
    mul(centred(weather), 0.74),
    mul(centred(paint_cloud), 1.03),
    mul(centred(breakup), 0.91),
    mul(centred(granules), 0.59),
    mul(centred(micro), 0.25)
)

# Coating loss requires physical edge or working-surface exposure.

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

metal_mask = maximum(metal_mask, machined_steel)
primer_mask = maximum(primer_mask, metal_mask)

primer_only = mul(primer_mask, inverse(metal_mask))

working_contact = clamp(total(
    contact,
    mul(barrel_abrasion, 0.65),
    mul(inside_rim_rub, 0.56),
    mul(inside_root_rub, 0.43),
    mul(journal_surface, 0.16)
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

ordinary_rust = product(
    metal_mask,
    smoothstep(rust_tendency, 0.16, 0.61)
)

rust = maximum(
    mul(ordinary_rust, inverse(machined_steel)),
    journal_oxide
)

bright_steel = mul(metal_mask, inverse(rust))

rust_margin = product(
    smoothstep(damage, 0.32, 0.53),
    inverse(smoothstep(damage, 0.57, 0.76)),
    smoothstep(age, 0.30, 0.73),
    inverse(mul(working_contact, 0.80)),
    inverse(machined_steel)
)

rust_run = product(
    drips,
    smoothstep(age, 0.29, 0.67),
    smoothstep(runoff, 0.40, 0.66)
)


# -------------------------------------------------------------------------
# Paint pigments and metal colours in linear RGB.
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


# Polished bearing steel retains individual circumferential machining
# tracks, old contact bands and a slightly darker machined end face.

journal_tone = clamp(total(
    0.71,
    mul(centred(journal_scoring), 0.52),
    mul(centred(journal_fine_grain), 0.19),
    mul(centred(bearing_tracks), 0.47),
    mul(centred(weather), 0.20),
    mul(journal_end, -0.12),
    mul(collar, -0.19),
    mul(journal_bore, -0.46)
))

journal_colour = color_mix(
    (0.184, 0.198, 0.196),
    (0.626, 0.651, 0.638),
    journal_tone,
    "Polished machined bearing steel"
)

journal_colour = color_mix(
    journal_colour,
    (0.696, 0.713, 0.688),
    product(
        journal_surface,
        smoothstep(journal_scoring, 0.57, 0.74),
        smoothstep(bearing_tracks, 0.36, 0.65),
        0.36
    ),
    "Bright circumferential polishing"
)

journal_colour = color_mix(
    journal_colour,
    (0.056, 0.063, 0.060),
    product(
        journal_bore,
        inverse(smoothstep(axial, 0.321, 0.367)),
        0.84
    ),
    "Dark interior of hollow journals"
)

steel = color_mix(
    steel,
    journal_colour,
    machined_steel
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

journal_oxide_colour = color_mix(
    (0.091, 0.035, 0.012),
    (0.287, 0.107, 0.031),
    clamp(total(
        0.46,
        mul(centred(granules), 1.15),
        mul(centred(pitting), 0.77)
    )),
    "Light rust on journal shoulders"
)

oxide_colour = color_mix(
    oxide_colour,
    journal_oxide_colour,
    machined_steel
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
# Joint grime, grease, salt deposits and wet lower surfaces.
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

grease_colour = color_mix(
    (0.006, 0.007, 0.005),
    (0.036, 0.025, 0.012),
    clamp(total(
        0.39,
        mul(centred(grease_edge_noise), 0.82),
        mul(centred(granules), 0.44),
        mul(centred(journal_scoring), 0.31)
    )),
    "Dark used bearing grease"
)

base_colour = color_mix(
    base_colour,
    grease_colour,
    mul(grease, 0.86),
    "Grease around fittings and bearing shoulders"
)

base_colour = color_mix(
    base_colour,
    (0.006, 0.005, 0.003),
    mul(grease_relief, 0.64),
    "Grease packed into circumferential relief"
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
        salt_grain,
        0.17
    )
))

salt = product(
    salt,
    inverse(mul(wet, 0.73)),
    inverse(mul(grease, 0.91)),
    inverse(mul(bright_steel, 0.62)),
    inverse(mul(journal_surface, 0.88))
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
    inverse(mul(grease, 0.88)),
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

journal_roughness = clamp(total(
    0.193,
    mul(centred(journal_scoring), 0.19),
    mul(centred(journal_fine_grain), 0.065),
    mul(centred(bearing_tracks), 0.16),
    mul(journal_end, 0.072),
    mul(journal_bore, 0.197),
    mul(collar, 0.079)
))

steel_roughness = lerp(
    steel_roughness,
    journal_roughness,
    machined_steel
)

roughness = lerp(paint_roughness, 0.684, primer_only)
roughness = lerp(roughness, steel_roughness, metal_mask)

roughness = lerp(
    roughness,
    add(0.735, mul(centred(pitting), 0.20)),
    rust
)

roughness = lerp(
    roughness,
    0.776,
    mul(salt, 0.81)
)

roughness = lerp(
    roughness,
    add(0.222, mul(centred(granules), 0.098)),
    mul(grease, 0.91)
)

roughness = lerp(
    roughness,
    add(0.146, mul(granules, 0.095)),
    mul(wet, 0.79)
)

roughness = clamp(roughness)


# -------------------------------------------------------------------------
# Bakeable normal detail.
#
# Weld relief is carried by the mesh. Procedural normal detail supplies
# deposited grain, paint edges, corrosion pits and fine machining marks.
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
    product(
        centred(granules),
        inverse(mul(machined_steel, 0.87)),
        0.075
    ),
    mul(grease_relief, 0.065)
)

bump_coarse = node(
    "ShaderNodeBump",
    "Paint edges and oxide relief"
)

bump_coarse.inputs["Strength"].default_value = 0.68
bump_coarse.inputs["Distance"].default_value = 0.00032

connect(surface_height, bump_coarse.inputs["Height"])

fine_height = total(
    product(
        centred(micro),
        inverse(mul(machined_steel, 0.77)),
        0.43
    ),
    product(
        centred(turning),
        bright_steel,
        inverse(machined_steel),
        0.53
    ),
    product(centred(fine_rope_tracks), barrel, 0.36),
    product(centred(rim_scoring), rim_region, 0.28),
    product(centred(pitting), rust, 0.38),
    product(centred(fine_runoff), salt, 0.28)
)

bump_fine = node(
    "ShaderNodeBump",
    "Surface grain and polished scoring"
)

bump_fine.inputs["Strength"].default_value = 0.47
bump_fine.inputs["Distance"].default_value = 0.000086

connect(fine_height, bump_fine.inputs["Height"])
connect(bump_coarse.outputs["Normal"], bump_fine.inputs["Normal"])

journal_height = product(
    machined_steel,
    inverse(mul(grease, 0.78)),
    total(
        mul(centred(journal_scoring), 0.78),
        mul(centred(journal_fine_grain), 0.22),
        mul(centred(bearing_tracks), 0.19)
    )
)

bump_journal = node(
    "ShaderNodeBump",
    "Fine circumferential lathe marks"
)

bump_journal.inputs["Strength"].default_value = 0.42
bump_journal.inputs["Distance"].default_value = 0.000032

connect(journal_height, bump_journal.inputs["Height"])
connect(bump_fine.outputs["Normal"], bump_journal.inputs["Normal"])


# -------------------------------------------------------------------------
# Single Principled BSDF using the four retained material channels.
# -------------------------------------------------------------------------

principled = node(
    "ShaderNodeBsdfPrincipled",
    "NetDrum marine steel"
)

connect(base_colour, principled.inputs["Base Color"])
connect(metallic, principled.inputs["Metallic"])
connect(roughness, principled.inputs["Roughness"])
connect(bump_journal.outputs["Normal"], principled.inputs["Normal"])

output = node(
    "ShaderNodeOutputMaterial",
    "Surface"
)

connect(principled.outputs["BSDF"], output.inputs["Surface"])

output.is_active_output = True


# Arrange the graph in dependency order.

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
