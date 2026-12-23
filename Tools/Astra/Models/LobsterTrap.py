import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731905)

V = Vector
PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt

X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))

# -------------------------------------------------------------------------
# LobsterTrap
# Traditional New England bent-oak lobster pot.
# Finished envelope: 0.550 x 0.900 x 0.400 metres.
# Entrance faces -Y. Ground plane is Z=0.
# -------------------------------------------------------------------------

materials = []


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1.0)
    tree = m.node_tree
    tree.nodes.clear()

    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (1100, 100)

    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (830, 100)
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    materials.append(m)
    return len(materials) - 1, tree, shader


def node(tree, kind, x, y):
    n = tree.nodes.new(kind)
    n.location = (x, y)
    return n


def link(tree, source, destination):
    tree.links.new(source, destination)


def noise(tree, coords, scale, detail, roughness, x, y, distortion=0.0):
    n = node(tree, "ShaderNodeTexNoise", x, y)
    n.noise_dimensions = '3D'
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    link(tree, coords, n.inputs["Vector"])
    return n.outputs["Fac"]


def ramp(tree, source, entries, x, y):
    n = node(tree, "ShaderNodeValToRGB", x, y)
    cr = n.color_ramp
    cr.interpolation = 'EASE'

    cr.elements[0].position = entries[0][0]
    cr.elements[0].color = (*entries[0][1], 1.0)
    cr.elements[1].position = entries[-1][0]
    cr.elements[1].color = (*entries[-1][1], 1.0)

    for position, color in entries[1:-1]:
        element = cr.elements.new(position)
        element.color = (*color, 1.0)

    link(tree, source, n.inputs["Fac"])
    return n.outputs["Color"]


def mathop(tree, operation, a, b, x, y, clamp=False):
    n = node(tree, "ShaderNodeMath", x, y)
    n.operation = operation
    n.use_clamp = clamp

    for index, value in enumerate((a, b)):
        if isinstance(value, (float, int)):
            n.inputs[index].default_value = value
        else:
            link(tree, value, n.inputs[index])

    return n.outputs[0]


def mix(tree, factor, a, b, x, y, operation='MIX'):
    n = node(tree, "ShaderNodeMixRGB", x, y)
    n.blend_type = operation

    if isinstance(factor, (int, float)):
        n.inputs[0].default_value = factor
    else:
        link(tree, factor, n.inputs[0])

    for index, value in ((1, a), (2, b)):
        if isinstance(value, tuple):
            n.inputs[index].default_value = (*value, 1.0)
        else:
            link(tree, value, n.inputs[index])

    return n.outputs["Color"]


def scale_coords(tree, coords, scale, x, y):
    n = node(tree, "ShaderNodeVectorMath", x, y)
    n.operation = 'MULTIPLY'
    n.inputs[1].default_value = scale
    link(tree, coords, n.inputs[0])
    return n.outputs[0]


def bump(tree, shader, height, strength, distance, x, y):
    n = node(tree, "ShaderNodeBump", x, y)
    n.inputs["Strength"].default_value = strength
    n.inputs["Distance"].default_value = distance
    link(tree, height, n.inputs["Height"])
    link(tree, n.outputs["Normal"], shader.inputs["Normal"])


def wood_material(name, axis, tone, warmth=1.0):
    idx, tree, shader = material(
        name, (0.245 * tone, 0.230 * tone, 0.202 * tone), 0.47
    )

    tex = node(tree, "ShaderNodeTexCoord", -1590, 180)
    coords = tex.outputs["Object"]

    scales = {
        'LONG': (98.0, 3.4, 98.0),
        'CROSS': (3.5, 95.0, 95.0),
        'UP': (95.0, 95.0, 3.8),
        'BOW': (23.0, 115.0, 23.0),
    }

    grain_vector = scale_coords(
        tree, coords, scales[axis], -1370, 490
    )

    grain = noise(
        tree, grain_vector, 1.0, 3.7, 0.62, -1160, 490, 0.26
    )
    pores = noise(
        tree, grain_vector, 4.6, 2.7, 0.60, -1160, 720, 0.13
    )
    bleaching = noise(
        tree, coords, 8.4, 4.2, 0.67, -1160, 220
    )

    def tint(c):
        return (
            c[0] * tone * warmth,
            c[1] * tone,
            c[2] * tone / warmth
        )

    grain_color = ramp(
        tree, grain,
        [
            (0.22, tint((0.086, 0.071, 0.051))),
            (0.35, tint((0.150, 0.132, 0.101))),
            (0.455, tint((0.239, 0.221, 0.187))),
            (0.555, tint((0.325, 0.310, 0.278))),
            (0.69, tint((0.391, 0.383, 0.351))),
            (0.82, tint((0.441, 0.430, 0.397))),
        ],
        -910, 490
    )

    bleach_color = ramp(
        tree, bleaching,
        [
            (0.20, (0.45, 0.42, 0.36)),
            (0.46, (0.71, 0.70, 0.66)),
            (0.73, (0.96, 0.97, 0.94)),
        ],
        -910, 225
    )

    timber = mix(
        tree, 0.45, grain_color, bleach_color,
        -620, 445, 'MULTIPLY'
    )

    streak = ramp(
        tree, pores,
        [
            (0.27, (0.40, 0.36, 0.29)),
            (0.41, (0.77, 0.74, 0.69)),
            (0.54, (0.96, 0.95, 0.92)),
            (0.74, (1.0, 1.0, 1.0)),
        ],
        -900, 720
    )

    timber = mix(
        tree, 0.25, timber, streak, -350, 470, 'MULTIPLY'
    )

    # Irregular green growth and darker wet timber near the sole.
    separate = node(tree, "ShaderNodeSeparateXYZ", -1360, -260)
    link(tree, coords, separate.inputs["Vector"])

    tide = noise(tree, coords, 12.5, 4.0, 0.68, -1160, -65, 0.17)
    growth = noise(tree, coords, 47.0, 3.5, 0.68, -1160, -410)

    tidal_height = mathop(
        tree, 'MULTIPLY', tide, 0.145, -920, -60
    )
    tidal_height = mathop(
        tree, 'ADD', tidal_height, 0.053, -725, -65
    )
    depth = mathop(
        tree, 'SUBTRACT', tidal_height, separate.outputs["Z"], -515, -70
    )
    depth = mathop(
        tree, 'MULTIPLY', depth, 13.2, -310, -70, True
    )

    algae_color = ramp(
        tree, growth,
        [
            (0.18, (0.018, 0.030, 0.013)),
            (0.34, (0.042, 0.054, 0.024)),
            (0.50, (0.074, 0.086, 0.036)),
            (0.67, (0.120, 0.126, 0.055)),
            (0.84, (0.157, 0.170, 0.081)),
        ],
        -830, -410
    )

    algae_amount = mathop(
        tree, 'MULTIPLY', mathop(tree, 'MULTIPLY', depth, 0.86, -90, -90),
        mathop(tree, 'ADD', mathop(tree, 'MULTIPLY', mathop(tree, 'MULTIPLY', grain, growth, -90, -200), 2.1, -90, -230), 0.18, -90, -260, True),
        -90, -170
    )
    final_color = mix(
        tree, algae_amount, timber, algae_color, 200, 390
    )
    # By hand: thin green-brown growth that runs down from the nailed joints and sits in the grooves, low on the trap.
    drip = noise(tree, scale_coords(tree, coords, (105.0, 105.0, 5.5), -1370, -900), 1.0, 3.2, 0.60, -1160, -900, 0.35)
    drip = mathop(tree, 'MULTIPLY', mathop(tree, 'SUBTRACT', drip, 0.485, -900, -900), 8.5, -720, -900, True)
    joint = None
    for by in BOW_Y:
        away = mathop(tree, 'ABSOLUTE', mathop(tree, 'SUBTRACT', separate.outputs["Y"], by * 0.985, -1160, -1100), 0.0, -980, -1100)
        near = mathop(tree, 'SUBTRACT', 1.0, mathop(tree, 'MULTIPLY', away, 17.0, -800, -1100), -620, -1100, True)
        joint = near if joint is None else mathop(tree, 'MAXIMUM', joint, near, -440, -1100)
    joint = mathop(tree, 'ADD', mathop(tree, 'MULTIPLY', joint, 0.80, -260, -1100), 0.24, -80, -1100, True)
    low = mathop(tree, 'SUBTRACT', mathop(tree, 'ADD', 0.215, mathop(tree, 'MULTIPLY', tide, 0.13, -900, -1300), -720, -1300),
                 separate.outputs["Z"], -540, -1300)
    low = mathop(tree, 'MULTIPLY', low, 7.0, -360, -1300, True)
    stain = mathop(tree, 'MULTIPLY', mathop(tree, 'MULTIPLY', drip, joint, -80, -900), low, 100, -900)
    corner = node(tree, "ShaderNodeAmbientOcclusion", -1160, -1500)
    corner.samples = 32
    corner.inputs["Distance"].default_value = 0.016
    groove = mathop(tree, 'MULTIPLY', mathop(tree, 'SUBTRACT', 0.80, corner.outputs["AO"], -900, -1500), 1.9, -720, -1500, True)
    groove = mathop(tree, 'MULTIPLY', mathop(tree, 'MULTIPLY', groove, low, -540, -1500), growth, -360, -1500)
    stain = mathop(tree, 'MAXIMUM', stain, mathop(tree, 'MULTIPLY', groove, 1.5, -180, -1500, True), 200, -1000)
    slime = ramp(tree, growth, [(0.22, (0.018, 0.020, 0.008)), (0.48, (0.045, 0.052, 0.017)), (0.78, (0.100, 0.098, 0.036))], 60, -700)
    final_color = mix(tree, mathop(tree, 'MULTIPLY', stain, 0.93, 300, -900), final_color, slime, 420, 390)
    link(tree, final_color, shader.inputs["Base Color"])

    roughness = mathop(
        tree, 'MULTIPLY', bleaching, 0.21, -85, 120
    )
    roughness = mathop(
        tree, 'ADD', roughness, 0.329, 110, 125
    )
    wetness = mathop(
        tree, 'MULTIPLY', depth, 0.103, 120, -95
    )
    roughness = mathop(
        tree, 'SUBTRACT', roughness, wetness, 405, 70, True
    )
    link(tree, roughness, shader.inputs["Roughness"])

    relief = mix(tree, 0.39, grain, pores, 70, -350)
    bump(tree, shader, relief, 0.29, 0.00087, 490, -250)

    return idx


def fiber_material(name, dark, medium, light, roughness, frequency):
    idx, tree, shader = material(name, medium, roughness)

    tex = node(tree, "ShaderNodeTexCoord", -850, 150)
    coords = tex.outputs["Object"]
    broad = noise(tree, coords, 28.0, 3.6, 0.65, -620, 260)
    fine = noise(tree, coords, frequency, 3.1, 0.67, -620, -95)

    color = ramp(
        tree, broad,
        [(0.20, dark), (0.49, medium), (0.80, light)],
        -360, 260
    )

    fibers = ramp(
        tree, fine,
        [
            (0.24, (0.42, 0.39, 0.33)),
            (0.49, (0.79, 0.76, 0.68)),
            (0.78, (1.0, 0.98, 0.94)),
        ],
        -360, -80
    )

    color = mix(tree, 0.44, color, fibers, 120, 225, 'MULTIPLY')
    link(tree, color, shader.inputs["Base Color"])
    bump(tree, shader, fine, 0.37, 0.00048, 420, -100)

    return idx


def bronze_material():
    idx, tree, shader = material(
        "Bronze | aged marine hinge castings",
        (0.315, 0.168, 0.059), 0.38, 0.79
    )

    tex = node(tree, "ShaderNodeTexCoord", -850, 180)
    coords = tex.outputs["Object"]
    patina = noise(tree, coords, 65.0, 4.0, 0.69, -620, 220)
    pits = noise(tree, coords, 390.0, 2.8, 0.67, -620, -120)

    color = ramp(
        tree, patina,
        [
            (0.18, (0.027, 0.054, 0.039)),
            (0.31, (0.050, 0.080, 0.057)),
            (0.40, (0.122, 0.067, 0.023)),
            (0.53, (0.304, 0.163, 0.054)),
            (0.68, (0.425, 0.252, 0.091)),
            (0.84, (0.512, 0.327, 0.132)),
        ],
        -340, 250
    )
    link(tree, color, shader.inputs["Base Color"])

    roughness = ramp(
        tree, patina,
        [
            (0.24, (0.65, 0.65, 0.65)),
            (0.45, (0.43, 0.43, 0.43)),
            (0.75, (0.32, 0.32, 0.32)),
        ],
        -310, 0
    )
    link(tree, roughness, shader.inputs["Roughness"])
    bump(tree, shader, pits, 0.18, 0.00021, 410, -110)

    return idx


BOW_Y = [-0.429, -0.279, 0.279, 0.429]

wood_long = [
    wood_material("Oak | salt-grey longitudinal laths", 'LONG', 1.00),
    wood_material("Oak | darker seasoned laths", 'LONG', 0.81, 1.025),
    wood_material("Oak | bleached laths", 'LONG', 1.15, 0.985),
    wood_material("Oak | exposed latewood", 'LONG', 0.95, 1.065),
]
wood_cross = wood_material("Oak | transverse bearers", 'CROSS', 0.91)
wood_end = wood_material("Oak | upright end boards", 'UP', 0.97)
wood_bow = wood_material("Oak | steam-bent bows", 'BOW', 0.79, 1.035)
wood_button = wood_material("Oak | handled turn button", 'UP', 1.05, 1.12)

net_mat = fiber_material(
    "Flax | weathered entrance mesh",
    (0.073, 0.061, 0.034),
    (0.170, 0.151, 0.091),
    (0.278, 0.247, 0.159),
    0.65, 550.0
)
knot_mat = fiber_material(
    "Flax | exposed hand-tied knots",
    (0.087, 0.072, 0.039),
    (0.206, 0.177, 0.107),
    (0.312, 0.274, 0.171),
    0.64, 560.0
)
rope_mat = fiber_material(
    "Manila | wet three-strand lifting rope",
    (0.083, 0.059, 0.026),
    (0.216, 0.164, 0.082),
    (0.362, 0.293, 0.163),
    0.60, 365.0
)
rope_light = fiber_material(
    "Manila | exposed outer yarns",
    (0.122, 0.087, 0.038),
    (0.278, 0.215, 0.113),
    (0.413, 0.342, 0.204),
    0.64, 390.0
)
bronze = bronze_material()
iron, _, _ = material(
    "Iron | blackened forged fasteners",
    (0.052, 0.048, 0.039), 0.51, 0.66
)

# -------------------------------------------------------------------------
# Indexed geometry builder
# -------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_smooth = []
tri_total = 0


def vert(p):
    vertices.append(tuple(p))
    return len(vertices) - 1


def face(ids, mat, smooth=False):
    global tri_total
    faces.append(tuple(ids))
    face_materials.append(mat)
    face_smooth.append(smooth)
    tri_total += len(ids) - 2


def loft(rings, mat, closed=False, smooth=False, strips=None):
    ids = [[vert(p) for p in ring] for ring in rings]
    n = len(ids[0])
    count = len(ids) if closed else len(ids) - 1

    for i in range(count):
        a = ids[i]
        b = ids[(i + 1) % len(ids)]

        for j in range(n):
            k = (j + 1) % n
            m = mat if strips is None else strips[j % len(strips)]
            face((a[j], a[k], b[k], b[j]), m, smooth)

    if not closed:
        face(tuple(reversed(ids[0])), mat)
        face(tuple(ids[-1]), mat)


def rect_ring(center, u, v, width, depth, bevel=0.0):
    a = width * 0.5
    b = depth * 0.5
    d = min(bevel, a * 0.72, b * 0.72)

    if d > 0:
        corners = [
            (-a + d, -b),
            (a - d, -b),
            (a, -b + d),
            (a, b - d),
            (a - d, b),
            (-a + d, b),
            (-a, b - d),
            (-a, -b + d),
        ]
    else:
        corners = [(-a, -b), (a, -b), (a, b), (-a, b)]

    return [center + u * x + v * y for x, y in corners]


def beam(a, b, cross, width, depth, mat, bevel=0.0):
    a = V(a)
    b = V(b)
    d = (b - a).normalized()
    u = V(cross)
    u = (u - d * u.dot(d)).normalized()
    v = d.cross(u).normalized()

    loft([
        rect_ring(a, u, v, width, depth, bevel),
        rect_ring(b, u, v, width, depth, bevel),
    ], mat)


def box(center, u, v, width, depth, length, mat, bevel=0.0):
    c = V(center)
    u = V(u).normalized()
    v = V(v).normalized()
    d = u.cross(v).normalized()

    loft([
        rect_ring(c - d * length * 0.5, u, v, width, depth, bevel),
        rect_ring(c + d * length * 0.5, u, v, width, depth, bevel),
    ], mat)


def tube(points, radius, sides, mat, closed=False, smooth=True,
         twist=0.0, strips=None):
    points = [V(p) for p in points]
    count = len(points)
    tangents = []

    for i in range(count):
        if closed:
            d = points[(i + 1) % count] - points[(i - 1) % count]
        elif i == 0:
            d = points[1] - points[0]
        elif i == count - 1:
            d = points[-1] - points[-2]
        else:
            d = points[i + 1] - points[i - 1]

        tangents.append(d.normalized())

    previous = tangents[0]
    reference = Z if abs(previous.z) < 0.86 else X
    normal = previous.cross(reference).normalized()
    frames = []

    for tangent in tangents:
        if previous.dot(tangent) < 0.999999:
            normal = previous.rotation_difference(tangent) @ normal

        normal = (normal - tangent * normal.dot(tangent)).normalized()
        frames.append(normal.copy())
        previous = tangent

    correction = 0.0

    if closed:
        last = tangents[-1].rotation_difference(tangents[0]) @ frames[-1]
        correction = math.atan2(
            tangents[0].dot(last.cross(frames[0])),
            last.dot(frames[0])
        )

    rings = []

    for i, (p, tangent, normal) in enumerate(
            zip(points, tangents, frames)):
        bitangent = tangent.cross(normal).normalized()
        r = radius[i] if isinstance(radius, (tuple, list)) else radius
        phase = twist * i + correction * i / count

        rings.append([
            p + r * (
                normal * cos(TAU * j / sides + phase)
                + bitangent * sin(TAU * j / sides + phase)
            )
            for j in range(sides)
        ])

    loft(rings, mat, closed, smooth, strips)


def cylinder(a, b, radius, sides, mat, smooth=True):
    tube([a, b], radius, sides, mat, smooth=smooth)


def knot(c, size, mat, axis=Y):
    c = V(c)
    a = V(axis).normalized()
    reference = X if abs(a.x) < 0.87 else Z
    u = a.cross(reference).normalized()
    v = a.cross(u).normalized()

    ids = [
        vert(c + a * size * 1.23),
        vert(c - a * size * 1.23),
        vert(c + u * size),
        vert(c + v * size * 0.95),
        vert(c - u * size),
        vert(c - v * size * 0.95),
    ]

    for j in range(4):
        p = ids[2 + j]
        q = ids[2 + (j + 1) % 4]
        face((ids[0], p, q), mat, True)
        face((ids[1], q, p), mat, True)


def nail(center, normal, radius, mat=iron):
    c = V(center)
    n = V(normal).normalized()
    reference = Y if abs(n.y) < 0.9 else X
    u = n.cross(reference).normalized()
    v = n.cross(u).normalized()
    phase = random.uniform(-0.28, 0.28)

    rim = [
        vert(
            c + (
                u * cos(phase + PI * 0.25 + i * PI * 0.5)
                + v * sin(phase + PI * 0.25 + i * PI * 0.5)
            ) * radius - n * 0.0005
        )
        for i in range(4)
    ]

    crown = vert(c + n * 0.00125)

    for i in range(4):
        face((rim[i], rim[(i + 1) % 4], crown), mat)

    face(tuple(reversed(rim)), mat)


def bezier(a, b, c, d, t):
    s = 1.0 - t
    return (
        a * s**3
        + b * (3.0 * s * s * t)
        + c * (3.0 * s * t * t)
        + d * t**3
    )


def rope_loop(center, u, v, radius_u, radius_v,
              cord_radius, segments, sides, mat):
    path = [
        center
        + u * (radius_u * cos(TAU * j / segments))
        + v * (radius_v * sin(TAU * j / segments))
        for j in range(segments)
    ]
    tube(path, cord_radius, sides, mat, closed=True)


# -------------------------------------------------------------------------
# Structural dimensions
# -------------------------------------------------------------------------

FRONT = -0.450
REAR = 0.450

SPRING = 0.125
LATH_R = 0.265
LATH_D = 0.017
ARC_COUNT = 16
DA = PI / ARC_COUNT

BOW_R = 0.244
BOW_D = 0.025
BOW_W = 0.029

BOW_Y = [-0.429, -0.279, 0.279, 0.429]
DOOR_LOW = 1
DOOR_HIGH = 7
DOOR_START = -0.254
DOOR_END = 0.254

fasteners = []


def radial(a):
    return V((cos(a), 0, sin(a)))


def tangent(a):
    return V((-sin(a), 0, cos(a)))


def arch(a, y, r):
    return V((r * cos(a), y, SPRING + r * sin(a)))


def timber_choice():
    return random.choices(wood_long, weights=[7, 2, 2, 2], k=1)[0]


def curved_beam(y, r, depth, width, a0, a1, steps, mat):
    rings = []

    for j in range(steps + 1):
        a = a0 + (a1 - a0) * j / steps
        rings.append(rect_ring(
            arch(a, y, r), radial(a), Y, depth, width
        ))

    loft(rings, mat)


# -------------------------------------------------------------------------
# Slatted sole, transverse bearers and steam-bent oak bows
# -------------------------------------------------------------------------

BASE_COUNT = 10
BASE_PITCH = 0.0544

for i in range(BASE_COUNT):
    x = (i - (BASE_COUNT - 1) * 0.5) * BASE_PITCH
    width = 0.0493 + random.uniform(-0.0007, 0.0007)
    thickness = 0.0215 + random.uniform(-0.0004, 0.0004)

    beam(
        (x, FRONT, thickness * 0.5),
        (x, REAR, thickness * 0.5),
        X, width, thickness, timber_choice(), 0.0017
    )

for y in BOW_Y:
    beam(
        (-0.256, y, 0.0325), (0.256, y, 0.0325),
        Y, 0.033, 0.023, wood_cross, 0.0014
    )

    rings = [
        rect_ring(
            V((BOW_R, y, 0.039)), X, Y, BOW_D, BOW_W
        )
    ]

    for i in range(ARC_COUNT + 1):
        a = i * DA
        rings.append(rect_ring(
            arch(a, y, BOW_R), radial(a), Y, BOW_D, BOW_W
        ))

    rings.append(
        rect_ring(
            V((-BOW_R, y, 0.039)), -X, Y, BOW_D, BOW_W
        )
    )
    loft(rings, wood_bow)

# Straight lower side rails.
for side in (-1, 1):
    for row, z in enumerate((0.0465, 0.0990)):
        width = 0.0455 if row == 0 else 0.0440

        beam(
            (side * LATH_R, FRONT, z),
            (side * LATH_R, REAR, z),
            Z, width, LATH_D, timber_choice(), 0.0016
        )

        for y in BOW_Y:
            fasteners.append((
                V((side * 0.2735, y, z)), X * side, 0.0038
            ))

# -------------------------------------------------------------------------
# Longitudinal oak laths and separately fitted curved access panel
# -------------------------------------------------------------------------

lath_data = []

for i in range(ARC_COUNT):
    a = (i + 0.5) * DA
    width = 0.0448 + random.uniform(-0.0009, 0.0009)
    radius = LATH_R + random.uniform(-0.00045, 0.00045)
    mat = timber_choice()

    if DOOR_LOW <= i < DOOR_HIGH:
        sections = [
            (FRONT, DOOR_START - 0.0045),
            (DOOR_START, DOOR_END),
            (DOOR_END + 0.0045, REAR)
        ]
    else:
        sections = [(FRONT, REAR)]

    for y0, y1 in sections:
        beam(
            arch(a, y0, radius),
            arch(a, y1, radius),
            tangent(a), width, LATH_D, mat, 0.00155
        )

    lath_data.append((a, radius, width, mat))

    for y in BOW_Y:
        fasteners.append((
            arch(a, y, radius + LATH_D * 0.5),
            radial(a), 0.0038
        ))

# Curved battens fixed underneath the removable door.
for y in (-0.198, 0.198):
    curved_beam(
        y, 0.2455, 0.023, 0.030,
        DOOR_LOW * DA + 0.006,
        DOOR_HIGH * DA - 0.006,
        6, wood_bow
    )

    for i in range(DOOR_LOW, DOOR_HIGH - 1):
        a, r, _, _ = lath_data[i]
        fasteners.append((
            arch(a, y, r + LATH_D * 0.5),
            radial(a), 0.0037
        ))

# -------------------------------------------------------------------------
# Upright slatted rear end with fitted, worn board edges
# -------------------------------------------------------------------------

def rear_height(x):
    return SPRING + sqrt(max(0.0, 0.2335**2 - x * x))


REAR_BOARDS = 11
REAR_PITCH = 0.0420

for i in range(REAR_BOARDS):
    x = (i - (REAR_BOARDS - 1) * 0.5) * REAR_PITCH
    half_width = 0.0188 + random.uniform(-0.00035, 0.00035)
    left = x - half_width
    right = x + half_width

    y0 = 0.4275
    y1 = 0.4465
    bevel = 0.00135

    footprint = [
        (left + bevel, y0),
        (right - bevel, y0),
        (right, y0 + bevel),
        (right, y1 - bevel),
        (right - bevel, y1),
        (left + bevel, y1),
        (left, y1 - bevel),
        (left, y0 + bevel)
    ]

    zl = rear_height(left)
    zr = rear_height(right)

    def board_top(xx):
        return zl + (zr - zl) * ((xx - left) / (right - left))

    loft([
        [V((xx, yy, 0.042)) for xx, yy in footprint],
        [V((xx, yy, board_top(xx))) for xx, yy in footprint]
    ], wood_end)

    fasteners.append((V((x, 0.4465, 0.103)), Y, 0.0036))

    if abs(x) < 0.172:
        fasteners.append((V((x, 0.4465, 0.267)), Y, 0.0036))

beam(
    (-0.233, 0.418, 0.103), (0.233, 0.418, 0.103),
    Z, 0.034, 0.021, wood_cross, 0.0015
)
beam(
    (-0.176, 0.418, 0.267), (0.176, 0.418, 0.267),
    Z, 0.032, 0.021, wood_cross, 0.0015
)

# -------------------------------------------------------------------------
# Knotted diamond-mesh funnel
#
# The mouth follows the complete D-shaped timber opening. A distinct
# reinforced circular throat remains open well inside the trap, held under
# tension by four stays tied to the inner bow.
# -------------------------------------------------------------------------

NET_N = 24
NET_ROWS = 6
NET_R = 0.243
NET_BOTTOM = 0.041
NET_LEG = SPRING - NET_BOTTOM
NET_PERIMETER = PI * NET_R + 2.0 * NET_LEG + 2.0 * NET_R
MOUTH_Y = -0.4460
THROAT_Y = -0.235
THROAT_Z = 0.183


def net_boundary(u):
    s = (u % 1.0) * NET_PERIMETER

    if s < PI * NET_R:
        a = s / NET_R
        return V((
            NET_R * cos(a), MOUTH_Y, SPRING + NET_R * sin(a)
        ))

    s -= PI * NET_R

    if s < NET_LEG:
        return V((-NET_R, MOUTH_Y, SPRING - s))

    s -= NET_LEG

    if s < 2.0 * NET_R:
        return V((-NET_R + s, MOUTH_Y, NET_BOTTOM))

    s -= 2.0 * NET_R
    return V((NET_R, MOUTH_Y, NET_BOTTOM + s))


def net_point(row, index):
    t = row / NET_ROWS
    u = (index + 0.5 * (row % 2)) / NET_N
    outside = net_boundary(u)
    angle = math.atan2(outside.z - 0.181, outside.x)

    throat = V((
        0.083 * cos(angle),
        THROAT_Y,
        THROAT_Z + 0.076 * sin(angle)
    ))

    blend = 1.0 - (1.0 - t)**1.13
    p = outside.lerp(throat, blend)
    p.y = MOUTH_Y + (THROAT_Y - MOUTH_Y) * t
    p.z -= 0.008 * sin(PI * t)

    if 0 < row < NET_ROWS:
        p += V((
            random.uniform(-0.00135, 0.00135),
            random.uniform(-0.00155, 0.00155),
            random.uniform(-0.00130, 0.00130)
        ))

    return p


net_grid = [
    [net_point(row, j) for j in range(NET_N)]
    for row in range(NET_ROWS + 1)
]

# Alternate half-cell offsets give continuous diagonals in both directions.
for direction in (-1, 1):
    for j in range(NET_N):
        path = []

        for row in range(NET_ROWS + 1):
            if direction == 1:
                k = j + row // 2
            else:
                k = j - (row + 1) // 2

            path.append(net_grid[row][k % NET_N])

        tube(path, 0.00186, 4, net_mat)

# Individual tied cord intersections.
for row in range(NET_ROWS + 1):
    for j, p in enumerate(net_grid[row]):
        size = random.uniform(0.00370, 0.00435)

        if row in (0, NET_ROWS):
            size *= 1.13

        if row == NET_ROWS:
            axis = Y
        else:
            axis = net_grid[row + 1][j] - p

        knot(p, size, knot_mat, axis)

# Reinforced entrance perimeter with exact lower corner samples.
perimeter_samples = [
    (j / NET_N, net_grid[0][j]) for j in range(NET_N)
]

for s in (
    PI * NET_R,
    PI * NET_R + NET_LEG,
    PI * NET_R + NET_LEG + 2.0 * NET_R,
):
    u = s / NET_PERIMETER

    if all(abs(u - a) > 0.002 for a, _ in perimeter_samples):
        perimeter_samples.append((u, net_boundary(u)))

perimeter_samples.sort(key=lambda entry: entry[0])
perimeter = [p for _, p in perimeter_samples]

tube(perimeter, 0.00405, 5, knot_mat, closed=True)

# A heavy doubled hoop gives the funnel a readable, unobstructed throat.
tube(net_grid[-1], 0.0050, 6, rope_light, closed=True)

throat_back = []

for p in net_grid[-1]:
    q = p.copy()
    q.y += 0.011
    q.x *= 0.988
    q.z = THROAT_Z + (q.z - THROAT_Z) * 0.988
    throat_back.append(q)

tube(throat_back, 0.00305, 5, rope_mat, closed=True)

for j in range(0, NET_N, 2):
    cylinder(
        net_grid[-1][j],
        throat_back[j],
        0.0021, 4, knot_mat
    )

# Four tension stays, tied directly into the inner bow.
for j in (2, 8, 14, 20):
    start = throat_back[j]
    dx = start.x
    dz = start.z - THROAT_Z

    if dz > 0:
        angle = math.atan2(dz, dx)
        finish = arch(angle, 0.279, 0.239)
    else:
        finish = V((
            0.244 if dx > 0 else -0.244,
            0.279, 0.066
        ))

    middle = start.lerp(finish, 0.5)
    middle.z -= 0.014

    tube([
        start,
        start.lerp(middle, 0.55),
        middle,
        middle.lerp(finish, 0.5),
        finish
    ], 0.00205, 4, net_mat)

    knot(finish, 0.0044, knot_mat, finish - start)
    knot(start, 0.0053, rope_light, finish - start)

# Lashings around the front bow and mouth bolt rope.
for j in range(0, NET_N, 2):
    p = net_grid[0][j]

    if p.z > SPRING + 0.0005:
        n = V((p.x, 0, p.z - SPRING)).normalized()
    elif abs(p.x) > 0.228 and p.z > 0.045:
        n = V((1 if p.x > 0 else -1, 0, 0))
    else:
        n = -Z

    q = p.copy()
    q.y = -0.429

    tube([
        p - n * 0.002,
        p + n * 0.007,
        q + n * 0.009,
        q - n * 0.003
    ], 0.0021, 4, knot_mat)

# -------------------------------------------------------------------------
# Pair of aged cast bronze strap hinges
# -------------------------------------------------------------------------

hinge_angle = DOOR_HIGH * DA

for hinge_y in (-0.198, 0.198):
    pivot = arch(hinge_angle, hinge_y, 0.2806)

    for sign in (-1, 1):
        rings = []

        for k in range(4):
            t = k / 3.0
            angle = hinge_angle + sign * (0.008 + 0.239 * t)
            width = 0.036 - 0.012 * t
            center = arch(angle, hinge_y, 0.2750)

            rings.append(rect_ring(
                center, Y, radial(angle), width, 0.0044
            ))

        loft(rings, bronze)

        for offset in (0.070, 0.151):
            a = hinge_angle + sign * offset
            p = arch(a, hinge_y, 0.2770)
            n = radial(a)

            cylinder(
                p - n * 0.0008, p + n * 0.0024,
                0.0047, 7, bronze
            )
            nail(p + n * 0.0024, n, 0.00225, iron)

    for y0, y1 in (
        (-0.0210, -0.0076),
        (-0.0068, 0.0068),
        (0.0076, 0.0210)
    ):
        cylinder(
            pivot + Y * y0, pivot + Y * y1,
            0.0067, 9, bronze
        )

    cylinder(
        pivot - Y * 0.023,
        pivot + Y * 0.023,
        0.0034, 7, iron
    )

    for sign in (-1, 1):
        p = pivot + Y * (sign * 0.022)

        cylinder(
            p, p + Y * (sign * 0.002),
            0.00465, 7, bronze
        )

# -------------------------------------------------------------------------
# Worn oak rotating turn-button latch with fixed stop
# -------------------------------------------------------------------------

latch_angle = 0.094
latch_n = radial(latch_angle)
latch_t = tangent(latch_angle)

pivot = arch(latch_angle, -0.012, 0.2780)

box(
    arch(latch_angle, -0.012, 0.2755),
    Y, latch_t,
    0.045, 0.038, 0.0065,
    wood_bow, 0.0019
)

button_center = pivot + latch_t * 0.0215 + latch_n * 0.0057
button_long = (latch_t * 0.987 + Y * 0.16).normalized()
button_side = latch_n.cross(button_long).normalized()

button_profile = [
    (-0.0145, -0.0470),
    (-0.0090, -0.0540),
    (0.0090, -0.0540),
    (0.0145, -0.0470),
    (0.0150, 0.0440),
    (0.0100, 0.0530),
    (-0.0100, 0.0530),
    (-0.0150, 0.0440),
]

button_rings = []

for depth, scale in (
    (-0.0068, 0.95),
    (-0.0053, 1.0),
    (0.0053, 1.0),
    (0.0068, 0.94)
):
    button_rings.append([
        button_center
        + button_side * (u * scale)
        + button_long * (v * scale)
        + latch_n * depth
        for u, v in button_profile
    ])

loft(button_rings, wood_button)

pin = pivot + latch_n * 0.0125

cylinder(
    pivot - latch_n * 0.007,
    pin + latch_n * 0.0013,
    0.0041, 8, iron
)
cylinder(
    pin - latch_n * 0.001,
    pin + latch_n * 0.0015,
    0.0075, 10, bronze
)
cylinder(
    pin + latch_n * 0.0010,
    pin + latch_n * 0.0031,
    0.00425, 8, iron
)
nail(pin + latch_n * 0.0031, latch_n, 0.0035, bronze)

stop_angle = 0.303

box(
    arch(stop_angle, 0.015, 0.2785),
    Y, tangent(stop_angle),
    0.015, 0.033, 0.0115,
    wood_button, 0.0016
)
nail(
    arch(stop_angle, 0.015, 0.28425),
    radial(stop_angle), 0.0036, iron
)

# -------------------------------------------------------------------------
# Draped manila lifting bridle, seized attachment loops and spliced eye
# -------------------------------------------------------------------------

BRIDLE_ANGLE = PI - 1.5 * DA
ROPE_RADIUS = 0.0067
JUNCTION = V((-0.2812, 0.0, 0.096))

ROPE_STRIPS = [
    rope_mat, rope_light, rope_mat, rope_mat,
    rope_light, rope_mat, rope_mat
]

for side in (-1, 1):
    y = 0.309 * side
    a = BRIDLE_ANGLE
    n = radial(a)
    t = tangent(a)

    anchor = arch(a, y, LATH_R)

    # Loop around an individual lath, not through the solid shell.
    anchor_loop = []

    for k in range(14):
        angle = TAU * k / 14
        anchor_loop.append(
            anchor
            + t * (0.0295 * cos(angle))
            + n * (0.0162 * sin(angle))
            + Y * (0.0015 * sin(2.0 * angle))
        )

    tube(
        anchor_loop, 0.0054, 6, rope_mat, closed=True,
        strips=[
            rope_mat, rope_light, rope_mat,
            rope_mat, rope_light, rope_mat
        ]
    )

    start = anchor + n * 0.0162
    start.z -= 0.0015

    shoulder = V((-0.2796, side * 0.275, 0.159))
    end = JUNCTION + Y * (side * 0.0060)

    p1 = V((-0.2816, side * 0.250, 0.129))
    p2 = V((-0.2818, side * 0.065, 0.092))

    # Keep the hanging rope outside the side rails over its entire run.
    rope_path = [
        bezier(
            start,
            start + V((-0.0060, -side * 0.008, -0.012)),
            shoulder + V((0.0015, side * 0.010, 0.012)),
            shoulder,
            i / 4.0
        )
        for i in range(4)
    ]

    rope_path.extend([
        bezier(shoulder, p1, p2, end, i / 11.0)
        for i in range(12)
    ])

    tube(
        rope_path, ROPE_RADIUS, 7, rope_mat,
        twist=0.32, strips=ROPE_STRIPS
    )

    # Short doubled-back tail at each attachment.
    tail = [
        start + Y * (side * 0.003),
        rope_path[1] + V((-0.0015, side * 0.005, 0.002)),
        rope_path[2] + V((-0.0015, side * 0.007, 0.004)),
        rope_path[3] + V((-0.0010, side * 0.008, 0.005)),
        rope_path[4] + V((0.0, side * 0.007, 0.004)),
    ]

    tube(tail, 0.0046, 5, rope_light)

    for index in (2, 3):
        center = (rope_path[index] + tail[index]) * 0.5
        d = (rope_path[index + 1] - rope_path[index - 1]).normalized()
        u = d.cross(X).normalized()
        v = d.cross(u).normalized()

        rope_loop(
            center, u, v,
            0.0107, 0.0076, 0.00185,
            8, 4, knot_mat
        )

# Open lifting eye suspended from the bridle's central splice.
eye_center = V((-0.2818, 0.0, 0.0600))
eye = []

for j in range(18):
    a = TAU * j / 18
    eye.append(
        eye_center
        + Y * (0.0335 * sin(a))
        + Z * (0.0360 * cos(a))
        + X * (0.0007 * sin(2.0 * a))
    )

tube(
    eye, 0.00645, 7, rope_mat, closed=True,
    strips=ROPE_STRIPS
)

tube([
    V((-0.2817, 0.0, 0.090)),
    V((-0.2815, 0.0, 0.096)),
    V((-0.2812, 0.0, 0.102)),
], [0.0085, 0.0104, 0.0076], 7, rope_mat)

for i in range(3):
    center = JUNCTION + Z * (-0.0027 + i * 0.0031)

    rope_loop(
        center, X, Y,
        0.0080, 0.0122, 0.00205,
        9, 4, knot_mat
    )

# -------------------------------------------------------------------------
# Structural fasteners
# -------------------------------------------------------------------------

for i in range(BASE_COUNT):
    x = (i - (BASE_COUNT - 1) * 0.5) * BASE_PITCH

    for y in (-0.429, 0.429):
        fasteners.append((V((x, y, 0.044)), Z, 0.00345))

for p, n, radius in fasteners:
    if tri_total + 6 > 11988:
        break

    nail(p, n, radius * random.uniform(0.93, 1.04))

# Short reinforcing wraps at alternate exposed throat knots.
for j in range(1, NET_N, 4):
    if tri_total + 36 > 11988:
        break

    p = net_grid[-1][j]
    q = throat_back[j]
    c = (p + q) * 0.5
    n = V((p.x, 0, p.z - THROAT_Z)).normalized()

    rope_loop(
        c, Y, n,
        0.0096, 0.0057,
        0.0013, 6, 3, knot_mat
    )

assert tri_total <= 12000, (
    "Triangle budget exceeded: " + str(tri_total)
)

# -------------------------------------------------------------------------
# Consolidated mesh and outward normals
# -------------------------------------------------------------------------

mesh = bpy.data.meshes.new("LobsterTrap")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for m in materials:
    mesh.materials.append(m)

for polygon, mat, smooth in zip(
        mesh.polygons, face_materials, face_smooth):
    polygon.material_index = mat
    polygon.use_smooth = smooth

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Orient every closed solid independently, including the thin cords,
# fasteners, rear boarding, bent ribs and curved hinge plates.
remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    stack = [first]
    island = [first]

    while stack:
        current = stack.pop()

        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    stack.append(neighbor)
                    island.append(neighbor)

    origin = island[0].verts[0].co.copy()
    volume6 = 0.0

    for polygon in island:
        fv = list(polygon.verts)
        p0 = fv[0].co - origin

        for j in range(1, len(fv) - 1):
            p1 = fv[j].co - origin
            p2 = fv[j + 1].co - origin
            volume6 += p0.dot(p1.cross(p2))

    if volume6 < 0:
        bmesh.ops.reverse_faces(bm, faces=island)

bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges), (
    "Unexpected open or non-manifold geometry"
)

bm.to_mesh(mesh)
bm.free()
mesh.update()

# Apply the final physical envelope directly to the vertices. The asymmetric
# rope and hardware are included in the measurements.
minimum = V((
    min(v.co.x for v in mesh.vertices),
    min(v.co.y for v in mesh.vertices),
    min(v.co.z for v in mesh.vertices)
))
maximum = V((
    max(v.co.x for v in mesh.vertices),
    max(v.co.y for v in mesh.vertices),
    max(v.co.z for v in mesh.vertices)
))

extent = maximum - minimum
center_x = (minimum.x + maximum.x) * 0.5
center_y = (minimum.y + maximum.y) * 0.5

scale_x = 0.550 / extent.x
scale_y = 0.900 / extent.y
scale_z = 0.400 / extent.z

for v in mesh.vertices:
    v.co = V((
        (v.co.x - center_x) * scale_x,
        (v.co.y - center_y) * scale_y,
        (v.co.z - minimum.z) * scale_z
    ))

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 12000, (
    "Final triangulated mesh exceeds 12,000 triangles"
)
assert len(mesh.uv_layers) == 0

# -------------------------------------------------------------------------
# By hand: a few barnacle clusters and three limp strands of weed, low down
# -------------------------------------------------------------------------

random.seed(4417)
from mathutils.bvhtree import BVHTree

tree_ = BVHTree.FromPolygons([v.co for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons])
wide, long_, tall = 0.275, 0.450, 0.400


def growth_material(name, stops, scale, roughness, relief):
    idx, tree, shader = material(name, stops[1][1], roughness)
    coords = node(tree, "ShaderNodeTexCoord", -900, 100).outputs["Object"]
    spots = noise(tree, coords, scale, 3.4, 0.66, -650, 200)
    link(tree, ramp(tree, spots, stops, -380, 200), shader.inputs["Base Color"])
    bump(tree, shader, noise(tree, coords, scale * 5.0, 2.5, 0.6, -650, -100), 0.35, relief, 300, -100)
    mesh.materials.append(materials[idx])
    return idx


shell_mat = growth_material("Barnacle | ribbed chalky plates",
    [(0.25, (0.150, 0.132, 0.098)), (0.50, (0.300, 0.275, 0.220)), (0.78, (0.440, 0.415, 0.350))], 260.0, 0.66, 0.0006)
rib_mat = growth_material("Barnacle | shaded seams",
    [(0.25, (0.095, 0.085, 0.060)), (0.50, (0.190, 0.170, 0.128)), (0.78, (0.285, 0.262, 0.208))], 260.0, 0.70, 0.0006)
lid_mat = growth_material("Barnacle | closed lid plates",
    [(0.25, (0.050, 0.046, 0.038)), (0.50, (0.105, 0.098, 0.082)), (0.78, (0.170, 0.160, 0.135))], 300.0, 0.50, 0.0003)
weed_mat = growth_material("Weed | limp brown wrack",
    [(0.25, (0.030, 0.024, 0.008)), (0.50, (0.074, 0.056, 0.016)), (0.78, (0.135, 0.100, 0.030))], 70.0, 0.34, 0.0005)

grown, grown_faces, grown_mats, grown_smooth = [], [], [], []
placed = []


def add_growth(points, polygons, mats, smooth):
    k = len(mesh.vertices) + len(grown)
    grown.extend(points)
    grown_faces.extend(tuple(k + i for i in p) for p in polygons)
    grown_mats.extend(mats)
    grown_smooth.extend([smooth] * len(polygons))


def barnacle(p, n, r):
    u = n.orthogonal().normalized()
    v = n.cross(u)
    turn, sides, h = random.uniform(0, TAU), 6 if r < 0.0072 else 8, r * random.uniform(0.52, 0.80)
    tilt = u * random.uniform(-0.18, 0.18) * r + v * random.uniform(-0.18, 0.18) * r
    foot, rim = [], []
    for j in range(sides):
        a = turn + TAU * j / sides
        d = u * cos(a) + v * sin(a)
        wave = random.uniform(0.86, 1.14) * (1.07 if j % 2 else 0.95)
        foot.append(p + d * r * wave - n * 0.0010)
        squash = 0.60 if abs(sin(a - turn)) < 0.5 else 0.44        # the opening is longer one way
        rim.append(p + tilt + d * r * squash + n * h * random.uniform(0.86, 1.10))
    middle = p + tilt + n * h * 0.62
    points = foot + rim + [middle]
    if any(abs(q.x) > wide or abs(q.y) > long_ or q.z < 0 for q in points):
        return False
    polygons, mats = [], []
    for j in range(sides):
        k = (j + 1) % sides
        polygons += [(j, k, sides + k, sides + j), (sides + j, sides + k, 2 * sides)]
        mats += [shell_mat if j % 2 else rib_mat, lid_mat]
    add_growth(points, polygons, mats, False)
    placed.append((p, r))
    return True


def cluster(origin, direction, count, spread_y, spread_z):
    direction = V(direction)
    side = direction.cross(Z).normalized()
    done = 0
    for _ in range(400):
        if done == count:
            break
        far = random.gauss(0, 1), random.gauss(0, 1)
        start = V(origin) + side * far[0] * spread_y + Z * far[1] * spread_z - direction * 0.12
        hit, normal, _, reach = tree_.ray_cast(start, direction, 0.20)
        if hit is None:
            continue
        normal = -normal if normal.dot(direction) > 0 else normal
        if normal.dot(-direction) < 0.75:
            continue
        r = random.choice((0.0034, 0.0042, 0.0050, 0.0058, 0.0070, 0.0084)) * random.uniform(0.9, 1.1)
        if any((hit - q).length < 0.74 * (r + o) for q, o in placed):
            continue
        done += barnacle(hit, normal, r)
    print("cluster", origin, done)


cluster((wide, -0.318, 0.052), (-1, 0, 0), 15, 0.016, 0.009)
cluster((wide, 0.236, 0.040), (-1, 0, 0), 9, 0.010, 0.008)
cluster((-wide, -0.075, 0.050), (1, 0, 0), 10, 0.012, 0.009)
cluster((-wide, 0.352, 0.044), (1, 0, 0), 7, 0.009, 0.008)
cluster((-0.168, -long_, 0.016), (0, 1, 0), 7, 0.014, 0.006)
cluster((0.120, long_, 0.045), (0, -1, 0), 8, 0.013, 0.010)


def strand(path, half):
    # A flat, slightly folded blade: three points around, pointed end, closed.
    points, polygons = [], []
    for i, (p, n) in enumerate(path):
        along = (path[min(i + 1, len(path) - 1)][0] - path[max(i - 1, 0)][0]).normalized()
        across = along.cross(n).normalized()
        t = i / (len(path) - 1)
        w = half * (0.45 + 1.1 * sin(PI * min(1, t * 1.25 + 0.12)) ** 0.7 * random.uniform(0.8, 1.15)) * (1 - 0.75 * max(0, t - 0.7) / 0.3)
        points += [p + across * w + n * random.uniform(0.0, 0.0016), p - across * w + n * random.uniform(0.0, 0.0016), p + n * 0.0022]
    for i in range(len(path) - 1):
        for j in range(3):
            k = (j + 1) % 3
            polygons.append((3 * i + j, 3 * i + k, 3 * i + 3 + k, 3 * i + 3 + j))
    polygons += [(2, 1, 0), tuple(len(points) - 3 + j for j in range(3))]
    points = [V((max(-wide, min(wide, q.x)), max(-long_, min(long_, q.y)), max(0.0005, q.z))) for q in points]
    add_growth(points, polygons, [weed_mat] * len(polygons), True)


def weed(origin, direction, drop, sway, steps, half):
    # Hangs from origin, lying on whatever is behind it.
    direction = V(direction)
    side = direction.cross(Z).normalized()
    path, depth = [], None
    phase = random.uniform(0, TAU)
    for i in range(steps + 1):
        t = i / steps
        q = V(origin) - Z * drop * t + side * (sway * t * t + 0.0045 * sin(phase + 5.0 * t)) - direction * 0.10
        hit, _, _, reach = tree_.ray_cast(q, direction, 0.16)
        if hit is not None and (depth is None or reach < depth + 0.006):
            depth = reach
        path.append((q, depth))
    first = next(d for _, d in path if d is not None)        # the top may hang in a gap: no wood behind it
    strand([(q + direction * ((d or first) - 0.0016), -direction) for q, d in path], half)


for origin, direction in (((wide, 0.082, 0.128), (-1, 0, 0)), ((-wide, -0.262, 0.122), (1, 0, 0)), ((wide, 0.352, 0.126), (-1, 0, 0))):
    room = (origin[2] - 0.006) * (0.74 if origin[1] > 0.3 else 1.0)
    side = V(direction).cross(Z).normalized()
    weed(origin, direction, room * 0.96, 0.022, 9, 0.0036)
    weed(V(origin) + side * 0.003, direction, room * 0.70, -0.030, 7, 0.0030)
    weed(V(origin) - side * 0.002, direction, room * 0.50, 0.004, 5, 0.0026)

old = len(mesh.vertices), len(mesh.polygons)
whole = bpy.data.meshes.new("LobsterTrap")
whole.from_pydata([v.co for v in mesh.vertices] + grown, [], [tuple(p.vertices) for p in mesh.polygons] + grown_faces)
for m in mesh.materials:
    whole.materials.append(m)
for p, m, f in zip(whole.polygons, [p.material_index for p in mesh.polygons] + grown_mats,
                   [p.use_smooth for p in mesh.polygons] + grown_smooth):
    p.material_index, p.use_smooth = m, f
extra = bmesh.new()
extra.from_mesh(whole)
extra.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(extra, faces=extra.faces[old[1]:])
extra.to_mesh(whole)
extra.free()
before = len(mesh.loop_triangles)
mesh = whole
mesh.calc_loop_triangles()
print("Growth adds", len(mesh.loop_triangles) - before, "triangles")
assert len(mesh.loop_triangles) - before <= 1500

obj = bpy.data.objects.new("LobsterTrap", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

print(
    "LobsterTrap complete |",
    len(mesh.vertices), "vertices |",
    len(mesh.loop_triangles), "triangles |",
    len(mesh.materials), "materials |",
    "0.550 x 0.900 x 0.400 m"
)
