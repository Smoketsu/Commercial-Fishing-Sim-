import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

# CrabPot
# All dimensions are in metres. The front of the pot faces negative Y.

random.seed(731904)
rng = random.Random(731904)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
V = Vector

X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))

LIMIT = 40000

vertices = []
faces = []
face_materials = []
face_smooth = []
materials = []
triangle_count = 0


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def node(tree, kind, x, y):
    n = tree.nodes.new(kind)
    n.location = (x, y)
    return n


def connect(tree, source, output, destination, input_name):
    tree.links.new(source.outputs[output], destination.inputs[input_name])


def ramp(tree, stops, x, y):
    n = node(tree, "ShaderNodeValToRGB", x, y)
    cr = n.color_ramp
    cr.interpolation = 'LINEAR'
    cr.elements.remove(cr.elements[1])

    for i, (position, colour) in enumerate(stops):
        e = cr.elements[0] if i == 0 else cr.elements.new(position)
        e.position = position
        if isinstance(colour, (float, int)):
            e.color = (colour, colour, colour, 1.0)
        else:
            e.color = (*colour, 1.0)

    return n


def noise(tree, coordinates, scale, detail, roughness, x, y):
    n = node(tree, "ShaderNodeTexNoise", x, y)
    n.noise_dimensions = '3D'
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    connect(tree, coordinates, "Object", n, "Vector")
    return n


def math_node(tree, operation, a, b, x, y):
    n = node(tree, "ShaderNodeMath", x, y)
    n.operation = operation

    for index, value in enumerate((a, b)):
        if isinstance(value, tuple):
            connect(tree, value[0], value[1], n, index)
        elif value is not None:
            n.inputs[index].default_value = value

    return n


def create_material(name, preview):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*preview, 1.0)

    tree = m.node_tree
    tree.nodes.clear()

    out = node(tree, "ShaderNodeOutputMaterial", 900, 100)
    shader = node(tree, "ShaderNodeBsdfPrincipled", 590, 100)
    coordinates = node(tree, "ShaderNodeTexCoord", -1300, 100)

    connect(tree, shader, "BSDF", out, "Surface")

    index = len(materials)
    materials.append(m)

    return index, tree, shader, coordinates


def painted_steel(name, extra_wear):
    index, tree, shader, coordinates = create_material(
        name, (0.44, 0.098, 0.018)
    )

    broad = noise(tree, coordinates, 7.5, 5.0, 0.71, -1090, 460)
    chips = noise(tree, coordinates, 72.0, 3.5, 0.73, -1090, 200)
    grit = noise(tree, coordinates, 485.0, 2.5, 0.70, -1090, -80)

    sep = node(tree, "ShaderNodeSeparateXYZ", -1100, -370)
    connect(tree, coordinates, "Object", sep, "Vector")

    ax = math_node(tree, 'ABSOLUTE', (sep, "X"), None, -910, -340)
    ay = math_node(tree, 'ABSOLUTE', (sep, "Y"), None, -910, -490)
    corner = math_node(
        tree, 'MINIMUM', (ax, 0), (ay, 0), -735, -400
    )
    corner = math_node(
        tree, 'SUBTRACT', (corner, 0), 0.82, -555, -400
    )
    corner = math_node(
        tree, 'MAXIMUM', (corner, 0), 0.0, -370, -400
    )
    corner = math_node(
        tree, 'MULTIPLY', (corner, 0), 0.58, -185, -400
    )

    low = math_node(
        tree, 'SUBTRACT', 0.19, (sep, "Z"), -880, -690
    )
    low = math_node(
        tree, 'MAXIMUM', (low, 0), 0.0, -685, -690
    )
    low = math_node(
        tree, 'MULTIPLY', (low, 0), 0.65, -495, -690
    )

    large = math_node(
        tree, 'MULTIPLY', (broad, "Fac"), 0.65, -840, 480
    )
    small = math_node(
        tree, 'MULTIPLY', (chips, "Fac"), 0.35, -840, 270
    )
    wear = math_node(
        tree, 'ADD', (large, 0), (small, 0), -640, 400
    )
    wear = math_node(
        tree, 'ADD', (wear, 0), (corner, 0), -455, 400
    )
    wear = math_node(
        tree, 'ADD', (wear, 0), (low, 0), -285, 400
    )
    wear = math_node(
        tree, 'ADD', (wear, 0), extra_wear, -110, 400
    )

    colour = ramp(tree, [
        (0.12, (0.220, 0.035, 0.006)),
        (0.33, (0.435, 0.079, 0.009)),
        (0.45, (0.620, 0.142, 0.019)),
        (0.525, (0.470, 0.085, 0.010)),
        (0.553, (0.675, 0.235, 0.054)),
        (0.568, (0.590, 0.373, 0.193)),
        (0.576, (0.295, 0.280, 0.231)),
        (0.588, (0.105, 0.109, 0.099)),
        (0.616, (0.053, 0.030, 0.015)),
        (0.664, (0.164, 0.043, 0.008)),
        (0.715, (0.285, 0.084, 0.017)),
        (0.795, (0.065, 0.029, 0.014)),
        (0.885, (0.212, 0.174, 0.115)),
        (0.965, (0.420, 0.403, 0.330)),
    ], 120, 570)

    metallic = ramp(tree, [
        (0.00, 0.035),
        (0.566, 0.035),
        (0.577, 0.75),
        (0.599, 0.83),
        (0.618, 0.14),
        (0.680, 0.025),
        (1.00, 0.025),
    ], 120, 310)

    roughness = ramp(tree, [
        (0.00, 0.39),
        (0.39, 0.31),
        (0.535, 0.37),
        (0.565, 0.53),
        (0.585, 0.235),
        (0.617, 0.47),
        (0.715, 0.72),
        (0.890, 0.56),
        (1.00, 0.67),
    ], 120, 60)

    for r in (colour, metallic, roughness):
        connect(tree, wear, 0, r, "Fac")

    connect(tree, colour, "Color", shader, "Base Color")
    connect(tree, metallic, "Color", shader, "Metallic")
    connect(tree, roughness, "Color", shader, "Roughness")

    micro = node(tree, "ShaderNodeBump", 100, -255)
    micro.inputs["Strength"].default_value = 0.29
    micro.inputs["Distance"].default_value = 0.00055
    connect(tree, grit, "Fac", micro, "Height")

    flakes = node(tree, "ShaderNodeBump", 370, -245)
    flakes.inputs["Strength"].default_value = 0.36
    flakes.inputs["Distance"].default_value = 0.00105
    connect(tree, chips, "Fac", flakes, "Height")
    connect(tree, micro, "Normal", flakes, "Normal")
    connect(tree, flakes, "Normal", shader, "Normal")

    return index


def textured_material(name, colours, metal, rough, scale,
                      fine_scale, bump_strength, bump_distance):
    index, tree, shader, coordinates = create_material(
        name, colours[len(colours) // 2][1]
    )

    broad = noise(tree, coordinates, scale, 4.0, 0.71, -880, 250)
    fine = noise(tree, coordinates, fine_scale, 3.0, 0.68, -880, -130)

    colour = ramp(tree, colours, -385, 315)
    connect(tree, broad, "Fac", colour, "Fac")
    connect(tree, colour, "Color", shader, "Base Color")

    shader.inputs["Metallic"].default_value = metal

    rough_ramp = ramp(tree, [
        (0.20, max(0.04, rough - 0.105)),
        (0.52, rough),
        (0.83, min(0.95, rough + 0.135)),
    ], -375, 15)

    connect(tree, fine, "Fac", rough_ramp, "Fac")
    connect(tree, rough_ramp, "Color", shader, "Roughness")

    bump = node(tree, "ShaderNodeBump", 90, -190)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_distance
    connect(tree, fine, "Fac", bump, "Height")
    connect(tree, bump, "Normal", shader, "Normal")

    return index


PAINT = painted_steel("01 | Burnt orange marine enamel", 0.0)
WELD = painted_steel("02 | Heat and impact damaged welds", 0.115)

STEEL = textured_material(
    "03 | Wet exposed carbon steel",
    [
        (0.16, (0.033, 0.039, 0.039)),
        (0.37, (0.095, 0.107, 0.110)),
        (0.51, (0.213, 0.232, 0.224)),
        (0.64, (0.310, 0.320, 0.288)),
        (0.72, (0.133, 0.068, 0.027)),
        (0.86, (0.063, 0.037, 0.021)),
    ], 0.78, 0.285, 65.0, 590.0, 0.27, 0.00032
)

NET = textured_material(
    "04 | Tarred black green nylon",
    [
        (0.14, (0.0022, 0.0041, 0.0032)),
        (0.36, (0.0045, 0.0100, 0.0071)),
        (0.51, (0.0090, 0.0190, 0.0130)),
        (0.65, (0.0170, 0.0330, 0.0220)),
        (0.77, (0.0410, 0.0560, 0.0350)),
        (0.91, (0.1100, 0.1170, 0.0820)),
    ], 0.0, 0.385, 22.0, 890.0, 0.43, 0.00029
)

KNOT = textured_material(
    "05 | Abraded nylon knots",
    [
        (0.18, (0.004, 0.008, 0.005)),
        (0.42, (0.010, 0.022, 0.014)),
        (0.58, (0.019, 0.036, 0.023)),
        (0.73, (0.038, 0.055, 0.035)),
        (0.90, (0.107, 0.110, 0.078)),
    ], 0.0, 0.44, 37.0, 1050.0, 0.48, 0.00032
)

LASH = textured_material(
    "06 | Faded green edge lashing",
    [
        (0.15, (0.004, 0.009, 0.006)),
        (0.40, (0.012, 0.025, 0.016)),
        (0.58, (0.023, 0.040, 0.025)),
        (0.72, (0.048, 0.062, 0.038)),
        (0.87, (0.115, 0.118, 0.078)),
    ], 0.0, 0.435, 27.0, 960.0, 0.42, 0.00035
)

RUBBER = textured_material(
    "07 | Weathered black rubber straps",
    [
        (0.15, (0.003, 0.004, 0.004)),
        (0.40, (0.008, 0.009, 0.009)),
        (0.58, (0.017, 0.019, 0.018)),
        (0.72, (0.031, 0.033, 0.029)),
        (0.86, (0.062, 0.061, 0.050)),
    ], 0.0, 0.485, 41.0, 425.0, 0.35, 0.00038
)

ZINC = textured_material(
    "08 | Pitted sacrificial zinc",
    [
        (0.14, (0.091, 0.110, 0.111)),
        (0.35, (0.195, 0.220, 0.218)),
        (0.49, (0.309, 0.335, 0.321)),
        (0.62, (0.435, 0.447, 0.403)),
        (0.76, (0.551, 0.543, 0.458)),
        (0.91, (0.231, 0.240, 0.211)),
    ], 0.46, 0.62, 88.0, 525.0, 0.65, 0.00125
)

SHELL = textured_material(
    "09 | Salt chalk and barnacle shell",
    [
        (0.17, (0.083, 0.068, 0.044)),
        (0.39, (0.219, 0.184, 0.122)),
        (0.55, (0.378, 0.345, 0.261)),
        (0.68, (0.537, 0.510, 0.409)),
        (0.85, (0.665, 0.644, 0.553)),
    ], 0.0, 0.73, 165.0, 790.0, 0.62, 0.00065
)

SHELL_DARK = textured_material(
    "10 | Barnacle aperture",
    [
        (0.15, (0.009, 0.008, 0.005)),
        (0.52, (0.041, 0.029, 0.016)),
        (0.84, (0.102, 0.080, 0.050)),
    ], 0.0, 0.72, 110.0, 650.0, 0.35, 0.00035
)

WEED = textured_material(
    "11 | Dried Atlantic weed",
    [
        (0.12, (0.012, 0.013, 0.004)),
        (0.38, (0.037, 0.034, 0.008)),
        (0.55, (0.081, 0.066, 0.013)),
        (0.70, (0.145, 0.108, 0.023)),
        (0.88, (0.209, 0.168, 0.047)),
    ], 0.0, 0.55, 96.0, 420.0, 0.42, 0.00031
)


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

def vertex(p):
    vertices.append(tuple(p))
    return len(vertices) - 1


def face(indices, material, smooth=False):
    global triangle_count
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smooth.append(smooth)
    triangle_count += len(indices) - 2


def perpendicular(direction, preferred=None):
    d = direction.normalized()

    if preferred is not None:
        p = V(preferred)
        p -= d * p.dot(d)
        if p.length_squared > 1.0e-12:
            return p.normalized()

    candidate = Z if abs(d.z) < 0.85 else X
    return (candidate - d * candidate.dot(d)).normalized()


def connect_rings(a, b, material, smooth=True):
    count = len(a)
    for j in range(count):
        k = (j + 1) % count
        face((a[j], a[k], b[k], b[j]), material, smooth)


def tube(points, radius, sides, material, closed=False,
         preferred=None, smooth=True, phase=0.0):
    pts = [V(p) for p in points]
    count = len(pts)

    if count < 2:
        return

    rings = []
    previous_axis = None

    for i, p in enumerate(pts):
        if closed:
            before = (p - pts[(i - 1) % count]).normalized()
            after = (pts[(i + 1) % count] - p).normalized()
            tangent = before + after
        elif i == 0:
            tangent = pts[1] - p
        elif i == count - 1:
            tangent = p - pts[i - 1]
        else:
            before = (p - pts[i - 1]).normalized()
            after = (pts[i + 1] - p).normalized()
            tangent = before + after

        if tangent.length_squared < 1.0e-13:
            tangent = pts[(i + 1) % count] - p

        tangent.normalize()

        if preferred is not None:
            e1 = perpendicular(tangent, preferred)
        else:
            e1 = perpendicular(tangent, previous_axis)

        if previous_axis is not None and e1.dot(previous_axis) < 0.0:
            e1.negate()

        e2 = tangent.cross(e1).normalized()
        previous_axis = e1.copy()

        r = radius[i] if isinstance(radius, (list, tuple)) else radius

        ring = []
        for j in range(sides):
            a = phase + TAU * j / sides
            q = p + r * (cos(a) * e1 + sin(a) * e2)
            ring.append(vertex(q))

        rings.append(ring)

    for i in range(count - 1):
        connect_rings(rings[i], rings[i + 1], material, smooth)

    if closed:
        connect_rings(rings[-1], rings[0], material, smooth)
    else:
        face(tuple(reversed(rings[0])), material, False)
        face(rings[-1], material, False)


def rod(a, b, radius, material=PAINT, sides=8, smooth=True):
    tube([a, b], radius, sides, material, smooth=smooth)


def rounded_rectangle(center, u, v, half_u, half_v, bend, segments):
    center = V(center)
    u = V(u).normalized()
    v = V(v).normalized()

    points = []

    corners = [
        (1, 1, 0.0),
        (-1, 1, PI * 0.5),
        (-1, -1, PI),
        (1, -1, PI * 1.5),
    ]

    for sx, sy, start in corners:
        middle = (
            center
            + u * sx * (half_u - bend)
            + v * sy * (half_v - bend)
        )

        for i in range(segments + 1):
            a = start + PI * 0.5 * i / segments
            points.append(middle + bend * (cos(a) * u + sin(a) * v))

    return points


def frame_loop(center, u, v, half_u, half_v, bend, radius,
               material, sides, bend_segments):
    points = rounded_rectangle(
        center, u, v, half_u, half_v, bend, bend_segments
    )

    normal = V(u).cross(V(v)).normalized()

    tube(
        points, radius, sides, material,
        closed=True, preferred=normal
    )


def chamfer_box(center, u, v, w, length, width, depth,
                bevel, material):
    center = V(center)
    u = V(u).normalized()
    v = V(v).normalized()
    w = V(w).normalized()

    if u.cross(v).dot(w) < 0.0:
        v.negate()

    a = length * 0.5
    b = width * 0.5
    c = depth * 0.5
    bevel = min(bevel, a * 0.45, b * 0.45, c * 0.75)

    rings = []

    profile = [
        (-c, bevel * 0.76),
        (-c + bevel, 0.0),
        (c - bevel, 0.0),
        (c, bevel * 0.76),
    ]

    for level, inset in profile:
        aa = a - inset
        bb = b - inset
        cut = min(bevel, aa * 0.42, bb * 0.42)

        coords = [
            (aa - cut, -bb),
            (aa, -bb + cut),
            (aa, bb - cut),
            (aa - cut, bb),
            (-aa + cut, bb),
            (-aa, bb - cut),
            (-aa, -bb + cut),
            (-aa + cut, -bb),
        ]

        ring = [
            vertex(center + x * u + y * v + level * w)
            for x, y in coords
        ]
        rings.append(ring)

    for i in range(len(rings) - 1):
        connect_rings(rings[i], rings[i + 1], material, False)

    face(tuple(reversed(rings[0])), material)
    face(rings[-1], material)


def weld_bead(center, axis, parent_radius, bead_radius,
              segments=10, cross_segments=4):
    center = V(center)
    axis = V(axis).normalized()

    u = perpendicular(axis)
    v = axis.cross(u).normalized()
    rings = []

    offset = rng.uniform(0.0, TAU)

    for i in range(segments):
        a = TAU * i / segments
        radial = cos(a) * u + sin(a) * v
        bulge = 1.0 + 0.15 * sin(5.0 * a + offset)
        bulge += rng.uniform(-0.065, 0.065)

        middle = (
            center
            + radial * (parent_radius - bead_radius * 0.10)
            + axis * (0.00055 * sin(3.0 * a + offset))
        )

        ring = []
        for j in range(cross_segments):
            b = TAU * j / cross_segments
            point = middle + bead_radius * bulge * (
                cos(b) * radial - sin(b) * axis
            )
            ring.append(vertex(point))

        rings.append(ring)

    for i in range(segments):
        connect_rings(
            rings[i], rings[(i + 1) % segments], WELD, True
        )


def flat_band(points, widths, thicknesses, preferred, material):
    pts = [V(p) for p in points]
    rings = []

    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - p).normalized()
        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()
        else:
            tangent = (
                (p - pts[i - 1]).normalized()
                + (pts[i + 1] - p).normalized()
            ).normalized()

        u = perpendicular(tangent, preferred)
        v = tangent.cross(u).normalized()

        a = widths[i] * 0.5
        b = thicknesses[i] * 0.5

        ring = [
            vertex(p - a * u - b * v),
            vertex(p + a * u - b * v),
            vertex(p + a * u + b * v),
            vertex(p - a * u + b * v),
        ]
        rings.append(ring)

    for i in range(len(rings) - 1):
        connect_rings(rings[i], rings[i + 1], material, False)

    face(tuple(reversed(rings[0])), material)
    face(rings[-1], material)


def hex_bolt(center, axis, length, radius, material=STEEL):
    center = V(center)
    axis = V(axis).normalized()

    rod(
        center - axis * length * 0.5,
        center + axis * length * 0.5,
        radius, material, 6, False
    )


# ---------------------------------------------------------------------------
# Main structural dimensions
# ---------------------------------------------------------------------------

A = 1.029
BOTTOM = 0.021
TOP = 0.827
HEIGHT = TOP - BOTTOM

OUTER_RADIUS = 0.016
BRACE_RADIUS = 0.010
CORNER_BEND = 0.050

POST = A - CORNER_BEND + CORNER_BEND / math.sqrt(2.0)

DOOR_X = 1.002
DOOR_FRONT = -1.002
DOOR_BACK = -0.014
FIXED_SPLIT = 0.014

DOOR_CENTER = (DOOR_FRONT + DOOR_BACK) * 0.5
DOOR_HALF = (DOOR_BACK - DOOR_FRONT) * 0.5

DOOR_CROSS = DOOR_FRONT + (DOOR_BACK - DOOR_FRONT) * 0.25
REAR_CROSS = (FIXED_SPLIT + A) * 0.5

FRONT_BRACE_X = POST * 10.0 / 16.0

MOUTH_HALF = POST * 7.0 / 16.0
MOUTH_Z = BOTTOM + HEIGHT * 0.5
MOUTH_H = 0.258
MOUTH_LOW = MOUTH_Z - MOUTH_H * 0.5
MOUTH_HIGH = MOUTH_Z + MOUTH_H * 0.5

THROAT_X = A - 0.405
THROAT_HALF = 0.257
THROAT_Z = MOUTH_Z + 0.081
THROAT_H = 0.151

# The lashing schedule is expanded after all rigid hardware is built.
lashings = []


def schedule_lashing(a, b, bar_radius, turns, priority=1):
    a = V(a)
    b = V(b)

    if (b - a).length > 0.025:
        lashings.append((
            a, b, bar_radius, turns, priority,
            rng.uniform(0.0, TAU)
        ))


# ---------------------------------------------------------------------------
# Outer frame and welded uprights
# ---------------------------------------------------------------------------

for z in (BOTTOM, TOP):
    frame_loop(
        (0.0, 0.0, z), X, Y,
        A, A, CORNER_BEND,
        OUTER_RADIUS, PAINT, 12, 5
    )

    for sign in (-1, 1):
        schedule_lashing(
            (-A + 0.052, sign * A, z),
            (A - 0.052, sign * A, z),
            OUTER_RADIUS, 15, 2 if z == TOP else 1
        )

        schedule_lashing(
            (sign * A, -A + 0.052, z),
            (sign * A, A - 0.052, z),
            OUTER_RADIUS, 15, 2 if z == TOP else 1
        )

for sx in (-1, 1):
    for sy in (-1, 1):
        x = sx * POST
        y = sy * POST

        rod(
            (x, y, BOTTOM),
            (x, y, TOP),
            OUTER_RADIUS, PAINT, 12
        )

        weld_bead(
            (x, y, BOTTOM + 0.0125),
            Z, OUTER_RADIUS, 0.0036, 12, 5
        )
        weld_bead(
            (x, y, TOP - 0.0125),
            Z, OUTER_RADIUS, 0.0034, 12, 5
        )

        schedule_lashing(
            (x, y, BOTTOM + 0.021),
            (x, y, TOP - 0.021),
            OUTER_RADIUS, 6, 2
        )


# ---------------------------------------------------------------------------
# Lower reinforcement and upright inner braces
# ---------------------------------------------------------------------------

rod(
    (-A, 0.0, BOTTOM),
    (A, 0.0, BOTTOM),
    BRACE_RADIUS, PAINT, 8
)

for sy in (-1, 1):
    for sx in (-1, 1):
        x = sx * FRONT_BRACE_X
        y = sy * A

        rod(
            (x, y, BOTTOM),
            (x, y, TOP),
            BRACE_RADIUS, PAINT, 8
        )

        for z, d in ((BOTTOM, 1), (TOP, -1)):
            weld_bead(
                (x, y, z + 0.0125 * d),
                Z, BRACE_RADIUS, 0.0028, 8, 4
            )


# ---------------------------------------------------------------------------
# Side entrance frames and inner throat rings
# ---------------------------------------------------------------------------

for sx in (-1, 1):
    outer_x = sx * A
    inner_x = sx * THROAT_X

    frame_loop(
        (outer_x, 0.0, MOUTH_Z),
        Y, Z, MOUTH_HALF, MOUTH_H * 0.5,
        0.020, BRACE_RADIUS, PAINT, 8, 3
    )

    frame_loop(
        (inner_x, 0.0, THROAT_Z),
        Y, Z, THROAT_HALF, THROAT_H * 0.5,
        0.015, 0.0085, STEEL, 8, 3
    )

    for sy in (-1, 1):
        y = sy * MOUTH_HALF

        rod(
            (outer_x, y, BOTTOM),
            (outer_x, y, MOUTH_LOW + 0.012),
            BRACE_RADIUS, PAINT, 8
        )

        rod(
            (outer_x, y, MOUTH_HIGH - 0.012),
            (outer_x, y, TOP),
            BRACE_RADIUS, PAINT, 8
        )

        weld_bead(
            (outer_x, y, BOTTOM + 0.0125),
            Z, BRACE_RADIUS, 0.0028, 8, 4
        )

        weld_bead(
            (outer_x, y, TOP - 0.0125),
            Z, BRACE_RADIUS, 0.0028, 8, 4
        )

        weld_bead(
            (outer_x, y, MOUTH_LOW - 0.0025),
            Z, BRACE_RADIUS, 0.0027, 7, 4
        )

        weld_bead(
            (outer_x, y, MOUTH_HIGH + 0.0025),
            Z, BRACE_RADIUS, 0.0027, 7, 4
        )

    for x, half, center_z, h, radius in (
        (outer_x, MOUTH_HALF, MOUTH_Z, MOUTH_H, BRACE_RADIUS),
        (inner_x, THROAT_HALF, THROAT_Z, THROAT_H, 0.0085),
    ):
        for sign in (-1, 1):
            z = center_z + sign * h * 0.5

            schedule_lashing(
                (x, -half + 0.020, z),
                (x, half - 0.020, z),
                radius, 7, 2
            )

            schedule_lashing(
                (x, sign * half, center_z - h * 0.5 + 0.019),
                (x, sign * half, center_z + h * 0.5 - 0.019),
                radius, 2, 2
            )


# ---------------------------------------------------------------------------
# Fixed rear top and closed front door
# ---------------------------------------------------------------------------

rod(
    (-A, FIXED_SPLIT, TOP),
    (A, FIXED_SPLIT, TOP),
    BRACE_RADIUS, PAINT, 10
)

rod(
    (-A, REAR_CROSS, TOP),
    (A, REAR_CROSS, TOP),
    BRACE_RADIUS, PAINT, 8
)

frame_loop(
    (0.0, DOOR_CENTER, TOP),
    X, Y, DOOR_X, DOOR_HALF,
    0.022, BRACE_RADIUS, PAINT, 9, 3
)

rod(
    (-DOOR_X, DOOR_CROSS, TOP),
    (DOOR_X, DOOR_CROSS, TOP),
    BRACE_RADIUS, PAINT, 8
)

schedule_lashing(
    (-A + 0.023, FIXED_SPLIT, TOP),
    (A - 0.023, FIXED_SPLIT, TOP),
    BRACE_RADIUS, 15, 2
)

for y in (DOOR_FRONT, DOOR_BACK):
    schedule_lashing(
        (-DOOR_X + 0.026, y, TOP),
        (DOOR_X - 0.026, y, TOP),
        BRACE_RADIUS, 15, 2
    )

for sx in (-1, 1):
    schedule_lashing(
        (sx * DOOR_X, DOOR_FRONT + 0.026, TOP),
        (sx * DOOR_X, DOOR_BACK - 0.026, TOP),
        BRACE_RADIUS, 7, 2
    )

    weld_bead(
        (sx * (DOOR_X - 0.008), DOOR_CROSS, TOP),
        X, BRACE_RADIUS, 0.0025, 7, 4
    )


# ---------------------------------------------------------------------------
# Two barrel hinges
# ---------------------------------------------------------------------------

for sx in (-1, 1):
    x = sx * 0.608

    rod(
        (x - 0.079, DOOR_BACK, TOP),
        (x + 0.079, DOOR_BACK, TOP),
        0.0130, STEEL, 10
    )

    for side in (-1, 1):
        xx = x + side * 0.047

        rod(
            (xx - 0.017, DOOR_BACK, TOP),
            (xx + 0.017, DOOR_BACK, TOP),
            0.0174, STEEL, 10
        )

        chamfer_box(
            (xx, 0.002, TOP - 0.001),
            X, Y, Z,
            0.033, 0.046, 0.012,
            0.0023, WELD
        )

        rod(
            (xx - 0.017, FIXED_SPLIT, TOP),
            (xx + 0.017, FIXED_SPLIT, TOP),
            0.0129, WELD, 8
        )

    for side in (-1, 1):
        hex_bolt(
            (x + side * 0.080, DOOR_BACK, TOP),
            X, 0.009, 0.0150
        )


# ---------------------------------------------------------------------------
# Formed rubber hold-down straps and bent steel hooks
# ---------------------------------------------------------------------------

for sx in (-1, 1):
    x = sx * FRONT_BRACE_X
    anchor_z = TOP - 0.177

    rod(
        (x, -A, anchor_z - 0.023),
        (x, -A, anchor_z + 0.023),
        0.0142, STEEL, 9
    )

    strap_path = [
        V((x, -A - 0.013, anchor_z - 0.012)),
        V((x, -A - 0.015, anchor_z + 0.022)),
        V((x, -A - 0.017, TOP - 0.074)),
        V((x, -A - 0.019, TOP - 0.015)),
    ]

    for i in range(5):
        a = PI - (PI * 0.5) * i / 4
        strap_path.append(
            V((x, -A + 0.019 * cos(a), TOP + 0.019 * sin(a)))
        )

    strap_path.extend([
        V((x, DOOR_FRONT + 0.024, TOP + 0.018)),
        V((x, -0.914, TOP + 0.013)),
        V((x, -0.869, TOP + 0.015)),
        V((x, -0.850, TOP + 0.017)),
    ])

    widths = [
        0.029, 0.042, 0.040, 0.038,
        0.037, 0.037, 0.037, 0.037, 0.037,
        0.039, 0.041, 0.037, 0.030
    ]

    flat_band(
        strap_path, widths,
        [0.0062] * len(strap_path), X, RUBBER
    )

    chamfer_box(
        (x, -A - 0.015, anchor_z),
        X, Z, -Y,
        0.047, 0.026, 0.009,
        0.002, STEEL
    )

    hex_bolt(
        (x, -A - 0.019, anchor_z),
        Y, 0.006, 0.0085
    )

    chamfer_box(
        (x, -0.862, TOP + 0.016),
        X, Y, Z,
        0.036, 0.024, 0.012,
        0.0022, STEEL
    )

    for offset in (-0.009, 0.009):
        rod(
            (x + offset, -0.862, TOP + 0.020),
            (x + offset, -0.862, TOP + 0.025),
            0.0036, STEEL, 6, False
        )

    hook_path = [
        V((x, -0.869, TOP + 0.019)),
        V((x, -0.833, TOP + 0.022)),
        V((x, DOOR_CROSS - 0.031, TOP + 0.020)),
        V((x, DOOR_CROSS, TOP + 0.0175)),
    ]

    for i in range(1, 10):
        a = PI * 0.5 - (PI * 1.33) * i / 9
        hook_path.append(
            V((
                x,
                DOOR_CROSS + 0.0175 * cos(a),
                TOP + 0.0175 * sin(a)
            ))
        )

    tube(
        hook_path, 0.0048, 7, STEEL,
        preferred=X, smooth=True
    )


# ---------------------------------------------------------------------------
# Four lifting eyes
# ---------------------------------------------------------------------------

for sx in (-1, 1):
    for sy in (-1, 1):
        bend_center = V((
            sx * (A - CORNER_BEND),
            sy * (A - CORNER_BEND),
            TOP
        ))

        foot_a = bend_center + V((
            sx * CORNER_BEND * cos(0.075),
            sy * CORNER_BEND * sin(0.075),
            0.0
        ))
        foot_b = bend_center + V((
            sx * CORNER_BEND * sin(0.075),
            sy * CORNER_BEND * cos(0.075),
            0.0
        ))

        direction = (foot_b - foot_a).normalized()
        eye_radius = (foot_b - foot_a).length * 0.5
        middle = (foot_a + foot_b) * 0.5

        eye_wire = 0.008
        arch_z = 0.900 - eye_wire - eye_radius

        eye_points = [
            foot_a + Z * 0.001,
            V((foot_a.x, foot_a.y, arch_z)),
        ]

        for i in range(1, 9):
            angle = PI - PI * i / 8
            eye_points.append(
                V((middle.x, middle.y, arch_z))
                + direction * (eye_radius * cos(angle))
                + Z * (eye_radius * sin(angle))
            )

        eye_points.append(foot_b + Z * 0.001)

        tube(
            eye_points, eye_wire, 8, PAINT,
            preferred=direction.cross(Z).normalized()
        )

        for foot in (foot_a, foot_b):
            weld_bead(
                foot + Z * 0.0134,
                Z, eye_wire, 0.0035, 8, 4
            )


# ---------------------------------------------------------------------------
# Sacrificial zinc anodes with welded backing straps and bolts
# ---------------------------------------------------------------------------

for sy, x in ((-1, -0.365), (1, 0.412)):
    normal = Y * sy

    backing_center = V((x, sy * (A - 0.002), 0.045))

    chamfer_box(
        backing_center,
        X, Z, normal,
        0.310, 0.054, 0.012,
        0.003, STEEL
    )

    chamfer_box(
        (x, sy * (A + 0.006), 0.054),
        X, Z, normal,
        0.228, 0.055, 0.027,
        0.0065, ZINC
    )

    for s in (-1, 1):
        bx = x + s * 0.133

        rod(
            (bx, sy * (A - 0.010), 0.050),
            (bx, sy * (A + 0.010), 0.050),
            0.0098, STEEL, 8
        )

        hex_bolt(
            (bx, sy * (A + 0.012), 0.050),
            normal, 0.008, 0.0078
        )


# ---------------------------------------------------------------------------
# Small irregular barnacle clusters
# ---------------------------------------------------------------------------

def barnacle(base, normal, radius, height):
    base = V(base)
    normal = V(normal).normalized()
    u = perpendicular(normal, X)
    v = normal.cross(u).normalized()

    sides = rng.choice((6, 7))
    phase = rng.uniform(0.0, TAU)
    irregularity = [rng.uniform(0.83, 1.15) for _ in range(sides)]

    eccentric = (
        u * rng.uniform(-0.10, 0.10)
        + v * rng.uniform(-0.10, 0.10)
    ) * radius

    profiles = [
        (0.00, 1.00),
        (0.38, 0.89),
        (1.00, 0.55),
        (0.91, 0.32),
        (0.59, 0.24),
    ]

    rings = []

    for level, scale in profiles:
        ring = []

        for i in range(sides):
            a = phase + TAU * i / sides
            radial = cos(a) * u + sin(a) * v
            jitter = rng.uniform(-0.075, 0.075) if level > 0.7 else 0

            p = (
                base + eccentric * level
                + normal * (height * (level + jitter))
                + radial * radius * scale * irregularity[i]
            )
            ring.append(vertex(p))

        rings.append(ring)

    for i in range(len(rings) - 1):
        connect_rings(
            rings[i], rings[i + 1],
            SHELL if i < 3 else SHELL_DARK, False
        )

    face(tuple(reversed(rings[0])), SHELL)
    face(rings[-1], SHELL_DARK)


clusters = [
    ((-0.813, -A, BOTTOM), X, -Y, 4),
    ((0.371, -A, BOTTOM), X, -Y, 3),
    ((A, -0.473, BOTTOM), Y, X, 3),
    ((-A, 0.734, BOTTOM), Y, -X, 3),
]

for location, along, outward, count in clusters:
    for i in range(count):
        q = V(location)
        q += along * (0.016 * i + rng.uniform(-0.003, 0.003))

        angle = rng.uniform(0.34, 1.30)
        normal = (
            outward * cos(angle) + Z * sin(angle)
        ).normalized()

        q += normal * 0.0135

        r = rng.uniform(0.0052, 0.0100)
        barnacle(q, normal, r, r * rng.uniform(0.62, 1.13))


# ---------------------------------------------------------------------------
# A few trapped fragments of dried weed
# ---------------------------------------------------------------------------

def weed_fragment(root, along, inward, size):
    root = V(root)
    along = V(along).normalized()
    inward = V(inward).normalized()

    count = 6
    points = []
    widths = []
    thicknesses = []

    phase = rng.uniform(0.0, TAU)
    slant = rng.uniform(-0.48, 0.48)

    for i in range(count):
        t = i / (count - 1)

        p = (
            root
            + along * size * (slant * t + 0.095 * sin(7.0 * t + phase) * t)
            + inward * size * (0.78 * t + 0.055 * sin(5.0 * t))
            + Z * (
                0.014 * sin(PI * t)
                + 0.008 * sin(6.4 * t + phase) * t
                - 0.009 * t
            )
        )

        points.append(p)
        widths.append(
            (0.0028 + 0.0078 * sin(PI * t) ** 0.75)
            * rng.uniform(0.74, 1.17)
        )
        thicknesses.append(0.00085)

    flat_band(points, widths, thicknesses, along, WEED)


for base, tangent, inward in [
    ((-0.763, -A, BOTTOM + 0.010), X, Y),
    ((0.705, -A, BOTTOM + 0.009), X, Y),
    ((A, 0.328, BOTTOM + 0.010), Y, -X),
]:
    for i in range(3):
        weed_fragment(
            V(base) + tangent * rng.uniform(-0.010, 0.010),
            tangent, inward, rng.uniform(0.058, 0.127)
        )


# ---------------------------------------------------------------------------
# Diamond net layout
#
# Each cell contains one diagonal. Consecutive diagonals are tracked into
# continuous strands. The grid is clipped at both entrance rectangles.
# Shared crossing points carry three-dimensional knots.
# ---------------------------------------------------------------------------

panels = []


def add_panel(nu, nv, position_function, parity=0,
              omitted=None, force_break=None, tunnel=False):
    grid = {}

    for i in range(nu + 1):
        for j in range(nv + 1):
            if (i + j) % 2 == parity:
                grid[(i, j)] = V(position_function(i, j))

    outgoing = {}
    incoming = {}
    incidence = {}

    for i in range(nu):
        for j in range(nv):
            if omitted is not None and omitted(i, j):
                continue

            if (i + j) % 2 == parity:
                a = (i, j)
                b = (i + 1, j + 1)
                slope = 1
            else:
                a = (i, j + 1)
                b = (i + 1, j)
                slope = -1

            outgoing[(a, slope)] = b
            incoming[(b, slope)] = a

            incidence[a] = incidence.get(a, 0) + 1
            incidence[b] = incidence.get(b, 0) + 1

    paths = []

    for key in outgoing:
        if key in incoming:
            continue

        point, slope = key
        route = [point]

        while (point, slope) in outgoing:
            point = outgoing[(point, slope)]
            route.append(point)

        paths.append(route)

    knots = [
        key for key, degree in incidence.items()
        if degree == 4
    ]

    panels.append({
        "grid": grid,
        "paths": paths,
        "knots": knots,
        "break": force_break,
        "tunnel": tunnel,
    })


def bow(t):
    t = max(0.0, min(1.0, t))
    return 4.0 * t * (1.0 - t)


def span_coordinate(i, divisions):
    for k in range(len(divisions) - 1):
        a = divisions[k]
        b = divisions[k + 1]
        if a <= i <= b:
            return (i - a) / (b - a)
    return 0.0


def floor_grid(i, j):
    x = -A + 2.0 * A * i / 32.0
    y = -A + 2.0 * A * j / 32.0

    if i in (0, 32) and j in (0, 32):
        x = math.copysign(POST, x)
        y = math.copysign(POST, y)

    v = span_coordinate(j, (0, 16, 32))
    envelope = bow(v) * bow(i / 32.0)

    z = BOTTOM - 0.0092 * envelope
    z += 0.0011 * envelope * sin(i * 0.54 + j * 0.23)

    return V((x, y, z))


add_panel(
    32, 32, floor_grid,
    force_break=lambda i, j: j == 16
)


def front_door_grid(i, j):
    x = -DOOR_X + 2.0 * DOOR_X * i / 32.0
    y = DOOR_FRONT + (DOOR_BACK - DOOR_FRONT) * j / 16.0

    if i in (0, 32) and j in (0, 16):
        x -= math.copysign(0.0064, x)
        y += 0.0064 if j == 0 else -0.0064

    v = span_coordinate(j, (0, 4, 16))
    envelope = bow(v) * bow(i / 32.0)
    amplitude = 0.006 if j <= 4 else 0.018

    z = TOP - amplitude * envelope
    z += 0.0012 * envelope * sin(i * 0.60 + j * 0.31)

    return V((x, y, z))


add_panel(
    32, 16, front_door_grid,
    force_break=lambda i, j: j == 4
)


def rear_top_grid(i, j):
    x = -A + 2.0 * A * i / 32.0
    y = FIXED_SPLIT + (A - FIXED_SPLIT) * j / 16.0

    if i in (0, 32) and j == 16:
        x = math.copysign(POST, x)
        y = POST

    v = span_coordinate(j, (0, 8, 16))
    envelope = bow(v) * bow(i / 32.0)

    z = TOP - 0.015 * envelope
    z += 0.0014 * envelope * sin(i * 0.61 - j * 0.37)

    return V((x, y, z))


add_panel(
    32, 16, rear_top_grid,
    force_break=lambda i, j: j == 8
)


def make_end_grid(sign):
    def grid(i, j):
        x = -POST + 2.0 * POST * i / 32.0
        y = sign * A
        z = BOTTOM + HEIGHT * j / 12.0

        if i in (0, 32):
            y = sign * POST

        u = span_coordinate(i, (0, 6, 26, 32))
        envelope = bow(u) * bow(j / 12.0)

        amplitude = 0.017 if 6 <= i <= 26 else 0.007

        y -= sign * amplitude * envelope
        z -= 0.014 * envelope
        z += envelope * 0.0015 * sin(i * 0.55 + j * 0.33)

        return V((x, y, z))

    return grid


for sign in (-1, 1):
    add_panel(
        32, 12, make_end_grid(sign),
        force_break=lambda i, j: i in (6, 26)
    )


def side_height(j):
    if j <= 4:
        return BOTTOM + (MOUTH_LOW - BOTTOM) * j / 4.0
    if j <= 8:
        return MOUTH_LOW + MOUTH_H * (j - 4) / 4.0
    return MOUTH_HIGH + (TOP - MOUTH_HIGH) * (j - 8) / 4.0


def make_side_grid(sign):
    def grid(i, j):
        x = sign * A
        y = -POST + 2.0 * POST * i / 32.0
        z = side_height(j)

        if i in (0, 32):
            x = sign * POST

        u = span_coordinate(i, (0, 9, 23, 32))

        if 9 <= i <= 23:
            if j <= 4:
                v = j / 4.0
            elif j >= 8:
                v = (j - 8) / 4.0
            else:
                v = 0.0

            envelope = bow(u) * bow(v)
            amplitude = 0.0065
        else:
            envelope = bow(u) * bow(j / 12.0)
            amplitude = 0.0125

        x -= sign * amplitude * envelope
        z -= 0.0105 * envelope
        z += 0.0010 * envelope * sin(i * 0.65 + j * 0.47)

        return V((x, y, z))

    return grid


def omit_mouth(i, j):
    return 9 <= i < 23 and 4 <= j < 8


for sign in (-1, 1):
    add_panel(
        32, 12, make_side_grid(sign),
        parity=1,
        omitted=omit_mouth,
        force_break=lambda i, j: i in (9, 23)
    )


# ---------------------------------------------------------------------------
# Inward-sloping funnel netting
# ---------------------------------------------------------------------------

funnel_seams = []


def tunnel_point(sign, t, across, vertical):
    half = (1.0 - t) * MOUTH_HALF + t * THROAT_HALF
    height = (1.0 - t) * MOUTH_H + t * THROAT_H
    center_z = (1.0 - t) * MOUTH_Z + t * THROAT_Z

    x = sign * (A - 0.405 * t)
    y = half * across
    z = center_z + vertical * height * 0.5

    z -= 0.0082 * bow(t)
    return V((x, y, z))


def tunnel_horizontal(sign, vertical):
    def grid(i, j):
        t = j / 6.0
        across = 2.0 * i / 14.0 - 1.0

        p = tunnel_point(sign, t, across, vertical)
        p.z -= 0.0045 * bow(t) * bow(i / 14.0)
        return p

    return grid


def tunnel_vertical(sign, across):
    def grid(i, j):
        t = j / 6.0
        vertical = 2.0 * i / 4.0 - 1.0

        p = tunnel_point(sign, t, across, vertical)
        p.y -= across * 0.0040 * bow(t) * bow(i / 4.0)
        return p

    return grid


for sign in (-1, 1):
    for direction in (-1, 1):
        add_panel(
            14, 6,
            tunnel_horizontal(sign, direction),
            tunnel=True
        )

        add_panel(
            4, 6,
            tunnel_vertical(sign, direction),
            tunnel=True
        )

    for across in (-1, 1):
        for vertical in (-1, 1):
            funnel_seams.append([
                tunnel_point(sign, j / 6.0, across, vertical)
                for j in range(7)
            ])


# ---------------------------------------------------------------------------
# Strand simplification
#
# Preserve the actual boundary and brace contacts. Remove intermediate
# collinear samples where they contribute little to the silhouette.
# Crossing locations are reconstructed from the resulting polylines.
# ---------------------------------------------------------------------------

def simplify_route(route, grid, tolerance, force_break):
    last = len(route) - 1
    keep = {0, last}

    if force_break is not None:
        for i in range(1, last):
            if force_break(*route[i]):
                keep.add(i)

    def reduce_segment(a, b):
        if b <= a + 1:
            return

        pa = grid[route[a]]
        pb = grid[route[b]]
        max_error = -1.0
        split = -1

        for k in range(a + 1, b):
            t = (k - a) / (b - a)
            expected = pa.lerp(pb, t)
            error = (grid[route[k]] - expected).length_squared

            if error > max_error:
                max_error = error
                split = k

        if max_error > tolerance * tolerance:
            keep.add(split)
            reduce_segment(a, split)
            reduce_segment(split, b)

    forced = sorted(keep)

    for a, b in zip(forced, forced[1:]):
        reduce_segment(a, b)

    return sorted(keep)


def prepare_net(tolerance):
    outer = []
    inner = []
    knots = []

    for panel in panels:
        grid = panel["grid"]
        samples = {}

        for route in panel["paths"]:
            if panel["tunnel"]:
                indices = list(range(len(route)))
            else:
                indices = simplify_route(
                    route, grid, tolerance, panel["break"]
                )

            polyline = [grid[route[i]] for i in indices]

            if panel["tunnel"]:
                inner.append(polyline)
            else:
                outer.append(polyline)

            for ia, ib in zip(indices, indices[1:]):
                pa = grid[route[ia]]
                pb = grid[route[ib]]
                direction = (pb - pa).normalized()

                for k in range(ia, ib + 1):
                    key = route[k]
                    p = pa.lerp(pb, (k - ia) / (ib - ia))

                    samples.setdefault(key, []).append((p, direction))

        for key in panel["knots"]:
            records = samples[key]

            center = V((0.0, 0.0, 0.0))
            for p, direction in records:
                center += p
            center /= len(records)

            d1 = records[0][1].copy()
            d2 = None

            for p, d in records[1:]:
                if abs(d1.dot(d)) < 0.97:
                    d2 = d.copy()
                    break

            if d2 is None:
                d2 = perpendicular(d1)

            normal = d1.cross(d2)

            if normal.length_squared < 1.0e-12:
                normal = perpendicular(d1)
            else:
                normal.normalize()

            knots.append((center, d1, normal))

    return outer, inner, knots


def open_tube_cost(points, sides):
    return 2 * sides * len(points) - 4


def paths_cost(paths, sides):
    return sum(open_tube_cost(p, sides) for p in paths)


# ---------------------------------------------------------------------------
# Lashing geometry and budget planning
# ---------------------------------------------------------------------------

def lashing_parameters(record, quality):
    a, b, bar_radius, turns, priority, phase = record

    if quality == 0:
        turns = max(2, int(round(turns * 0.55)))
        steps = 5
    elif quality == 1:
        turns = max(2, int(round(turns * 0.70)))
        steps = 6
    elif quality == 2:
        turns = max(2, int(round(turns * 0.84)))
        steps = 6
    elif quality == 3:
        steps = 6
    else:
        steps = 7 if priority == 2 else 6

    return turns, steps


def lashing_cost(quality):
    cost = 0

    for record in lashings:
        turns, steps = lashing_parameters(record, quality)
        count = turns * steps + 3
        cost += 6 * count - 4

    return cost


def make_lashing(record, quality):
    a, b, bar_radius, original_turns, priority, phase = record

    turns, steps = lashing_parameters(record, quality)
    axis = (b - a).normalized()
    length = (b - a).length

    u = perpendicular(axis)
    v = axis.cross(u).normalized()

    twine_radius = 0.00255 if bar_radius >= 0.012 else 0.00232

    # The cord follows the steel surface with a small allowance for the
    # chord between successive samples.
    winding_radius = (
        bar_radius + twine_radius * 0.67
    ) / cos(PI / steps)

    winding_radius = min(
        winding_radius, bar_radius + twine_radius * 1.43
    )

    inset = min(0.0075, length * 0.04)
    points = []

    radial_start = cos(phase) * u + sin(phase) * v
    points.append(a + radial_start * (bar_radius * 0.78))

    for i in range(turns * steps + 1):
        t = i / (turns * steps)

        angle = (
            phase + TAU * turns * t
            + 0.070 * sin(5.0 * PI * t + phase) * sin(PI * t)
        )

        axis_position = inset + (length - 2.0 * inset) * t

        radial = u * cos(angle) + v * sin(angle)
        r = winding_radius * (
            1.0 + 0.012 * sin(19.0 * t + phase)
        )

        points.append(a + axis * axis_position + radial * r)

    points.append(b + radial_start * (bar_radius * 0.78))

    tube(
        points, twine_radius, 3, LASH,
        smooth=True, phase=0.21
    )


# ---------------------------------------------------------------------------
# Low-poly tied knots
# ---------------------------------------------------------------------------

def tied_knot(center, direction, normal, variation, equator=3):
    axis = V(direction).normalized()
    radial = perpendicular(axis, normal)
    tangent = axis.cross(radial).normalized()

    length = 0.0067 * variation
    width = 0.00515 * variation

    end_a = vertex(center - axis * length)
    end_b = vertex(center + axis * length)

    ring = []
    rotation = rng.uniform(-0.45, 0.45)

    for j in range(equator):
        angle = TAU * j / equator + rotation

        p = (
            center
            + radial * width * cos(angle)
            + tangent * width * 1.08 * sin(angle)
            + axis * (0.0006 * sin(2.0 * angle + rotation))
        )
        ring.append(vertex(p))

    for j in range(equator):
        k = (j + 1) % equator
        face((end_a, ring[k], ring[j]), KNOT, True)
        face((end_b, ring[j], ring[k]), KNOT, True)


# ---------------------------------------------------------------------------
# Select the highest-quality layout that fits the shipping triangle limit.
# Every candidate includes all six outer panels, both complete funnels,
# corner seams, edge lashings and every interior knot.
# ---------------------------------------------------------------------------

base_cost = triangle_count
seam_cost = paths_cost(funnel_seams, 3)
seam_knot_count = 2 * len(funnel_seams)
best = None

for tolerance in (0.00105, 0.00145, 0.00190, 0.00235, 0.0030, 0.0040):
    outer_paths, inner_paths, net_knots = prepare_net(tolerance)

    knot_cost = (len(net_knots) + seam_knot_count) * 6

    for outer_sides in (4, 3):
        for inner_sides in (4, 3):
            for lash_quality in (4, 3, 2, 1, 0):
                estimated = (
                    base_cost
                    + paths_cost(outer_paths, outer_sides)
                    + paths_cost(inner_paths, inner_sides)
                    + knot_cost
                    + seam_cost
                    + lashing_cost(lash_quality)
                )

                if estimated > LIMIT:
                    continue

                score = (
                    (outer_sides - 3) * 3.7
                    + (inner_sides - 3) * 1.15
                    + lash_quality * 1.55
                    - tolerance * 1030.0
                )

                if best is None or score > best["score"]:
                    best = {
                        "score": score,
                        "outer": outer_paths,
                        "inner": inner_paths,
                        "knots": net_knots,
                        "outer_sides": outer_sides,
                        "inner_sides": inner_sides,
                        "lash_quality": lash_quality,
                        "estimated": estimated,
                    }

if best is None:
    outer_paths, inner_paths, net_knots = prepare_net(0.009)

    estimated = (
        base_cost
        + paths_cost(outer_paths, 3)
        + paths_cost(inner_paths, 3)
        + (len(net_knots) + seam_knot_count) * 6
        + seam_cost
        + lashing_cost(0)
    )

    best = {
        "outer": outer_paths,
        "inner": inner_paths,
        "knots": net_knots,
        "outer_sides": 3,
        "inner_sides": 3,
        "lash_quality": 0,
        "estimated": estimated,
    }

assert best["estimated"] <= LIMIT

# Spend any remaining triangles on the most visible strands and knots.

remaining = LIMIT - best["estimated"]

outer_order = sorted(
    range(len(best["outer"])),
    key=lambda i: min(p.y for p in best["outer"][i])
)

outer_upgrades = set()

for i in outer_order:
    path = best["outer"][i]
    extra = 2 * len(path)

    if remaining >= extra:
        outer_upgrades.add(i)
        remaining -= extra

for i, path in enumerate(best["outer"]):
    sides = best["outer_sides"] + (1 if i in outer_upgrades else 0)

    # Polygonal cross sections are compensated for their inscribed area.
    radius = {
        3: 0.00283,
        4: 0.00266,
        5: 0.00259,
    }[sides]

    tube(
        path, radius, sides, NET,
        smooth=True, phase=rng.uniform(0.0, TAU)
    )

for path in best["inner"]:
    sides = best["inner_sides"]
    radius = 0.00282 if sides == 3 else 0.00265

    tube(
        path, radius, sides, NET,
        smooth=True, phase=rng.uniform(0.0, TAU)
    )

for seam in funnel_seams:
    tube(seam, 0.00315, 3, LASH, smooth=True)

    for j in (2, 4):
        direction = (seam[j + 1] - seam[j - 1]).normalized()
        tied_knot(
            seam[j], direction, perpendicular(direction),
            rng.uniform(0.95, 1.11)
        )

ordered_knots = sorted(
    best["knots"],
    key=lambda item: item[0].y - item[0].z * 0.19
)

for center, direction, normal in ordered_knots:
    equator = 3

    if remaining >= 2:
        equator = 4
        remaining -= 2

    tied_knot(
        center, direction, normal,
        rng.uniform(0.89, 1.12), equator
    )

for record in lashings:
    make_lashing(record, best["lash_quality"])


# ---------------------------------------------------------------------------
# Final dimensions, outward normals and single joined mesh
# ---------------------------------------------------------------------------

assert triangle_count <= LIMIT, "CrabPot exceeds the triangle budget."

minimum = [
    min(p[k] for p in vertices)
    for k in range(3)
]

maximum = [
    max(p[k] for p in vertices)
    for k in range(3)
]

center_x = (minimum[0] + maximum[0]) * 0.5
center_y = (minimum[1] + maximum[1]) * 0.5

scale_x = 2.100 / (maximum[0] - minimum[0])
scale_y = 2.100 / (maximum[1] - minimum[1])
scale_z = 0.900 / (maximum[2] - minimum[2])

vertices = [
    (
        (p[0] - center_x) * scale_x,
        (p[1] - center_y) * scale_y,
        (p[2] - minimum[2]) * scale_z
    )
    for p in vertices
]

mesh = bpy.data.meshes.new("CrabPot")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for polygon, material_index, smooth in zip(
    mesh.polygons, face_materials, face_smooth
):
    polygon.material_index = material_index
    polygon.use_smooth = smooth

bm = bmesh.new()
bm.from_mesh(mesh)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.validate(verbose=False)
mesh.update()

mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= LIMIT
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("CrabPot", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
