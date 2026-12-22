import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

SEED = 731904
random.seed(SEED)
rng = random.Random(SEED)

V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt

LIMIT = 60000

vertices = []
faces = []
face_materials = []
face_smooth = []
corner_phase = []
materials = []
triangle_count = 0


# ---------------------------------------------------------------------------
# Procedural material utilities
# ---------------------------------------------------------------------------

def node(tree, kind):
    return tree.nodes.new(kind)


def assign(tree, socket, value):
    if isinstance(value, (float, int, tuple, list)):
        socket.default_value = value
    else:
        tree.links.new(value, socket)


def op(tree, operation, a, b=None, clamp=False):
    n = node(tree, "ShaderNodeMath")
    n.operation = operation
    n.use_clamp = clamp
    assign(tree, n.inputs[0], a)

    if b is not None:
        assign(tree, n.inputs[1], b)

    return n.outputs[0]


def add(t, a, b):
    return op(t, 'ADD', a, b)


def sub(t, a, b):
    return op(t, 'SUBTRACT', a, b)


def mul(t, a, b):
    return op(t, 'MULTIPLY', a, b)


def maximum(t, a, b):
    return op(t, 'MAXIMUM', a, b)


def minimum(t, a, b):
    return op(t, 'MINIMUM', a, b)


def absolute(t, a):
    return op(t, 'ABSOLUTE', a)


def saturate(t, a):
    return op(t, 'MULTIPLY', a, 1.0, True)


def threshold(t, value, center, width):
    return saturate(
        t, add(t, mul(t, sub(t, value, center), 1.0 / width), 0.5)
    )


def scalar_mix(t, a, b, factor):
    return add(t, a, mul(t, sub(t, b, a), factor))


def mix_colour(t, a, b, factor):
    n = node(t, "ShaderNodeMixRGB")
    n.blend_type = 'MIX'
    assign(t, n.inputs[0], factor)
    assign(t, n.inputs[1], a)
    assign(t, n.inputs[2], b)
    return n.outputs[0]


def rgba(r, g, b):
    return (r, g, b, 1.0)


def ramp(t, source, stops):
    n = node(t, "ShaderNodeValToRGB")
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

    assign(t, n.inputs["Fac"], source)
    return n.outputs["Color"]


def vector_math(t, mode, a, b):
    n = node(t, "ShaderNodeVectorMath")
    n.operation = mode
    assign(t, n.inputs[0], a)
    assign(t, n.inputs[1], b)
    return n.outputs[0]


def scaled(t, coordinates, scale):
    return vector_math(t, 'MULTIPLY', coordinates, scale)


def offset(t, coordinates, amount):
    return vector_math(t, 'ADD', coordinates, amount)


def noise(t, coordinates, scale, detail=3.0, roughness=0.65,
          distortion=0.0):
    n = node(t, "ShaderNodeTexNoise")
    n.noise_dimensions = '3D'
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    assign(t, n.inputs["Vector"], coordinates)
    return n.outputs["Fac"]


def bump(t, height, strength, distance, normal=None, invert=False):
    n = node(t, "ShaderNodeBump")
    n.invert = invert
    n.inputs["Strength"].default_value = strength
    n.inputs["Distance"].default_value = distance

    assign(t, n.inputs["Height"], height)

    if normal is not None:
        assign(t, n.inputs["Normal"], normal)

    return n.outputs["Normal"]


def attribute_phase(t):
    n = node(t, "ShaderNodeAttribute")
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = "CordLay"
    return n.outputs["Fac"]


def create_material(name, preview):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*preview, 1.0)

    t = m.node_tree
    t.nodes.clear()

    output = node(t, "ShaderNodeOutputMaterial")
    shader = node(t, "ShaderNodeBsdfPrincipled")
    coordinates = node(t, "ShaderNodeTexCoord")

    t.links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    index = len(materials)
    materials.append(m)

    return index, t, shader, coordinates.outputs["Object"]


def finish_material(t, shader, colour, metallic, roughness, normal):
    assign(t, shader.inputs["Base Color"], colour)
    assign(t, shader.inputs["Metallic"], metallic)
    assign(t, shader.inputs["Roughness"], roughness)
    assign(t, shader.inputs["Normal"], normal)

    depth_cache = {}

    def depth(n):
        key = n.as_pointer()

        if key in depth_cache:
            return depth_cache[key]

        result = 0

        for socket in n.inputs:
            for link in socket.links:
                result = max(result, depth(link.from_node) + 1)

        depth_cache[key] = result
        return result

    rows = {}

    for n in t.nodes:
        d = depth(n)
        row = rows.get(d, 0)
        n.location = (d * 235 - 1600, 420 - row * 275)
        rows[d] = row + 1


# ---------------------------------------------------------------------------
# Marine paint with exposed primer, impact damage, runoff and salt
# ---------------------------------------------------------------------------

def painted_steel(name, welded=False):
    index, t, shader, co = create_material(
        name, (0.355, 0.071, 0.012)
    )

    separate = node(t, "ShaderNodeSeparateXYZ")
    assign(t, separate.inputs["Vector"], co)

    px = absolute(t, separate.outputs["X"])
    py = absolute(t, separate.outputs["Y"])
    pz = separate.outputs["Z"]

    geometry = node(t, "ShaderNodeNewGeometry")
    normal_xyz = node(t, "ShaderNodeSeparateXYZ")
    assign(t, normal_xyz.inputs["Vector"], geometry.outputs["Normal"])

    nx = absolute(t, normal_xyz.outputs["X"])
    ny = absolute(t, normal_xyz.outputs["Y"])
    nz = absolute(t, normal_xyz.outputs["Z"])

    corner = threshold(t, minimum(t, px, py), 0.914, 0.177)
    outside = threshold(t, maximum(t, px, py), 1.005, 0.068)
    bottom = sub(t, 1.0, threshold(t, pz, 0.126, 0.203))
    toe = sub(t, 1.0, threshold(t, pz, 0.046, 0.068))
    top = threshold(t, pz, 0.792, 0.076)

    exposed_normal = maximum(t, maximum(t, nx, ny), nz)
    edge = threshold(t, exposed_normal, 0.896, 0.148)

    exposure = add(t, mul(t, corner, 0.078), mul(t, bottom, 0.077))
    exposure = add(t, exposure, mul(t, toe, 0.035))
    exposure = add(t, exposure, mul(t, outside, 0.019))
    exposure = add(t, exposure, mul(t, top, 0.013))
    exposure = add(t, exposure, mul(t, edge, 0.018))

    if welded:
        exposure = add(t, exposure, 0.100)

    patina = noise(t, co, 5.7, 4.0, 0.70, 0.16)
    mineral = noise(t, co, 52.0, 3.5, 0.69, 0.14)
    corrosion = noise(t, co, 107.0, 3.5, 0.74, 0.19)
    grain = noise(t, co, 315.0, 2.5, 0.69)
    grit = noise(t, co, 735.0, 2.0, 0.66)

    def damage_field(position):
        large = noise(t, position, 10.5, 3.5, 0.68, 0.17)
        medium = noise(t, position, 43.0, 3.2, 0.72, 0.15)
        small = noise(t, position, 174.0, 2.8, 0.73)
        flecks = noise(t, position, 370.0, 2.0, 0.69)

        result = add(t, mul(t, large, 0.51), mul(t, medium, 0.295))
        result = add(t, result, mul(t, small, 0.145))

        return add(t, result, mul(t, flecks, 0.050))

    raw = damage_field(co)
    wear = add(t, raw, exposure)

    primer_mask = threshold(t, wear, 0.594, 0.009)
    chip_mask = threshold(t, wear, 0.608, 0.008)

    oxide_source = add(
        t, mul(t, mineral, 0.51), mul(t, corrosion, 0.49)
    )
    oxide_source = add(t, oxide_source, mul(t, bottom, 0.090))
    oxide_source = add(t, oxide_source, mul(t, corner, 0.050))

    if welded:
        oxide_source = add(t, oxide_source, 0.067)

    rust = mul(t, threshold(t, oxide_source, 0.505, 0.025), chip_mask)

    enamel = ramp(t, patina, [
        (0.12, (0.172, 0.021, 0.003)),
        (0.30, (0.293, 0.041, 0.005)),
        (0.45, (0.435, 0.073, 0.008)),
        (0.59, (0.555, 0.112, 0.014)),
        (0.73, (0.623, 0.166, 0.031)),
        (0.88, (0.402, 0.074, 0.010)),
    ])

    primer = ramp(t, grain, [
        (0.20, (0.185, 0.077, 0.029)),
        (0.45, (0.400, 0.190, 0.071)),
        (0.67, (0.612, 0.360, 0.170)),
        (0.85, (0.714, 0.512, 0.287)),
    ])

    steel = ramp(t, corrosion, [
        (0.14, (0.034, 0.044, 0.047)),
        (0.34, (0.084, 0.100, 0.105)),
        (0.50, (0.158, 0.179, 0.181)),
        (0.68, (0.311, 0.327, 0.306)),
        (0.86, (0.435, 0.426, 0.370)),
    ])

    oxide = ramp(t, corrosion, [
        (0.12, (0.019, 0.010, 0.005)),
        (0.29, (0.046, 0.017, 0.006)),
        (0.43, (0.082, 0.025, 0.007)),
        (0.55, (0.145, 0.037, 0.008)),
        (0.68, (0.239, 0.066, 0.013)),
        (0.81, (0.322, 0.104, 0.025)),
        (0.93, (0.093, 0.035, 0.014)),
    ])

    # Rust trails originate at chipped areas above the shaded point.
    upstream = 0.0

    for dz, weight in (
        (0.010, 1.0),
        (0.031, 0.80),
        (0.066, 0.55),
        (0.112, 0.29),
    ):
        source = offset(t, co, (0.0, 0.0, dz))
        source_damage = add(t, damage_field(source), exposure)
        source_mask = threshold(t, source_damage, 0.608, 0.025)
        upstream = maximum(t, upstream, mul(t, source_mask, weight))

    streaks = noise(
        t, scaled(t, co, (125.0, 125.0, 5.3)),
        1.0, 3.0, 0.65, 0.18
    )
    fine_streaks = noise(
        t, scaled(t, co, (310.0, 310.0, 10.0)),
        1.0, 2.0, 0.65
    )

    streak_field = add(
        t, mul(t, streaks, 0.78), mul(t, fine_streaks, 0.22)
    )
    runs = mul(t, upstream, threshold(t, streak_field, 0.513, 0.085))
    runs = mul(t, runs, 0.76)

    colour = mix_colour(t, enamel, rgba(0.097, 0.023, 0.005), runs)
    colour = mix_colour(t, colour, primer, primer_mask)
    colour = mix_colour(t, colour, steel, chip_mask)
    colour = mix_colour(t, colour, oxide, rust)

    # Long, interrupted abrasive scratches in all three bar directions.
    def scratch_layer(scale, translation):
        coord = offset(t, scaled(t, co, scale), translation)

        line_source = noise(t, coord, 1.0, 1.6, 0.57)
        distance = absolute(t, sub(t, line_source, 0.502))
        narrow = sub(t, 1.0, threshold(t, distance, 0.049, 0.021))

        gate = noise(t, coord, 0.20, 2.5, 0.66)
        gate = threshold(t, gate, 0.590, 0.046)

        return mul(t, narrow, gate)

    scratch_x = scratch_layer((4.0, 124.0, 165.0), (3.0, 7.0, 1.0))
    scratch_y = scratch_layer((151.0, 4.3, 143.0), (9.0, 2.0, 8.0))
    scratch_z = scratch_layer((146.0, 164.0, 4.7), (1.0, 4.0, 3.0))

    scratches = maximum(t, maximum(t, scratch_x, scratch_y), scratch_z)
    scratches = mul(t, scratches, sub(t, 1.0, rust))

    colour = mix_colour(t, colour, steel, mul(t, scratches, 0.84))

    # Pale salt crystals and broken tide lines.
    salt_cloud = noise(t, co, 11.5, 4.0, 0.71, 0.19)
    salt_crystals = noise(t, co, 175.0, 3.0, 0.74)

    salt_field = add(
        t, mul(t, salt_cloud, 0.73), mul(t, salt_crystals, 0.27)
    )
    salt_field = add(t, salt_field, mul(t, bottom, 0.051))
    salt_field = add(t, salt_field, mul(t, corner, 0.024))

    crust = threshold(t, salt_field, 0.642, 0.023)

    tide_noise = noise(
        t, scaled(t, co, (8.0, 8.0, 1.8)),
        1.0, 3.0, 0.69
    )

    tide_height = add(
        t, pz, mul(t, sub(t, tide_noise, 0.5), 0.061)
    )
    tide_height = add(
        t, tide_height, mul(t, sub(t, salt_crystals, 0.5), 0.007)
    )

    tide = 0.0

    for level, width, strength in (
        (0.029, 0.0043, 0.98),
        (0.066, 0.0029, 0.86),
        (0.153, 0.0037, 0.72),
        (0.382, 0.0025, 0.49),
        (0.816, 0.0028, 0.66),
    ):
        distance = absolute(t, sub(t, tide_height, level))
        line = sub(t, 1.0, threshold(t, distance, width, 0.0022))
        tide = maximum(t, tide, mul(t, line, strength))

    tide = mul(t, tide, threshold(t, salt_cloud, 0.415, 0.135))
    salt = maximum(t, mul(t, crust, 0.90), tide)

    chalk = ramp(t, salt_crystals, [
        (0.14, (0.250, 0.245, 0.219)),
        (0.35, (0.412, 0.424, 0.375)),
        (0.54, (0.617, 0.637, 0.574)),
        (0.73, (0.791, 0.806, 0.734)),
        (0.90, (0.861, 0.855, 0.771)),
    ])

    colour = mix_colour(t, colour, chalk, salt)

    metallic = maximum(t, chip_mask, mul(t, scratches, 0.79))
    metallic = mul(t, metallic, sub(t, 1.0, rust))
    metallic = mul(t, metallic, sub(t, 1.0, salt))
    metallic = scalar_mix(t, 0.012, 0.855, metallic)

    roughness = scalar_mix(t, 0.285, 0.430, patina)
    roughness = scalar_mix(t, roughness, 0.49, primer_mask)
    roughness = scalar_mix(t, roughness, 0.245, chip_mask)
    roughness = scalar_mix(t, roughness, 0.705, rust)
    roughness = scalar_mix(t, roughness, 0.755, salt)

    normal = bump(t, grit, 0.27, 0.00027)
    normal = bump(t, grain, 0.24, 0.00033, normal)
    normal = bump(t, mul(t, corrosion, rust), 0.59, 0.00098, normal)
    normal = bump(t, primer_mask, 0.32, 0.00021, normal, True)
    normal = bump(t, chip_mask, 0.55, 0.00060, normal, True)
    normal = bump(t, scratches, 0.41, 0.00025, normal, True)
    normal = bump(t, salt, 0.53, 0.00063, normal)

    if welded:
        phase = attribute_phase(t)
        ripple = op(t, 'SINE', phase)
        ripple = add(t, mul(t, ripple, 0.5), 0.5)
        ripple = op(t, 'POWER', ripple, 1.65)

        normal = bump(t, ripple, 0.66, 0.0010, normal)

    finish_material(t, shader, colour, metallic, roughness, normal)

    return index


def textured_material(name, colours, metal, roughness, scale,
                      fine_scale, strength, distance, pitted=False):
    index, t, shader, co = create_material(
        name, colours[len(colours) // 2][1]
    )

    broad = noise(t, co, scale, 4.0, 0.70, 0.15)
    fine = noise(t, co, fine_scale, 3.0, 0.68)

    colour = ramp(t, broad, colours)

    rough = scalar_mix(
        t, max(0.05, roughness - 0.14),
        min(0.95, roughness + 0.16), fine
    )

    normal = bump(t, fine, strength, distance)

    if pitted:
        source = noise(t, co, 211.0, 2.5, 0.72)
        pits = threshold(t, source, 0.598, 0.033)
        pits = mul(t, pits, threshold(t, broad, 0.395, 0.17))

        colour = mix_colour(
            t, colour, rgba(0.074, 0.087, 0.081),
            mul(t, pits, 0.63)
        )

        rough = scalar_mix(t, rough, 0.81, pits)
        normal = bump(t, pits, 0.74, 0.00130, normal, True)

    finish_material(t, shader, colour, metal, rough, normal)
    return index


def nylon_material(name, colours, roughness, knot=False):
    index, t, shader, co = create_material(
        name, colours[len(colours) // 2][1]
    )

    broad = noise(t, co, 21.0, 3.5, 0.70)
    fibre = noise(t, co, 920.0, 2.0, 0.67)
    salt_noise = noise(t, co, 135.0, 3.0, 0.70)

    base = ramp(t, broad, colours)

    phase = attribute_phase(t)
    phase = add(t, phase, mul(t, sub(t, fibre, 0.5), 0.24))

    wave = op(t, 'SINE', phase)
    wave = add(t, mul(t, wave, 0.5), 0.5)

    groove = op(t, 'POWER', wave, 3.3)
    crest = sub(t, 1.0, groove)

    secondary = op(
        t, 'SINE', add(t, mul(t, phase, 3.0), mul(t, fibre, 0.71))
    )
    secondary = add(t, mul(t, secondary, 0.5), 0.5)

    colour = mix_colour(
        t, base, rgba(0.0013, 0.0029, 0.0019),
        mul(t, groove, 0.48 if knot else 0.44)
    )

    abrasion = threshold(
        t,
        add(t, mul(t, salt_noise, 0.48), mul(t, broad, 0.52)),
        0.634 if knot else 0.677,
        0.038
    )

    abrasion = mul(t, abrasion, crest)

    colour = mix_colour(
        t, colour, rgba(0.125, 0.145, 0.091),
        mul(t, abrasion, 0.56)
    )

    rough = scalar_mix(t, roughness - 0.075, roughness + 0.115, fibre)
    rough = scalar_mix(t, rough, 0.60, abrasion)

    normal = bump(t, fibre, 0.38, 0.00020)
    normal = bump(t, secondary, 0.27, 0.00014, normal)
    normal = bump(
        t, crest, 0.70,
        0.00072 if knot else 0.00062, normal
    )

    finish_material(t, shader, colour, 0.0, rough, normal)
    return index


PAINT = painted_steel("01 | Seasoned orange marine enamel")
WELD = painted_steel("02 | Raised corroded weld deposits", True)

STEEL = textured_material(
    "03 | Wet exposed carbon steel",
    [
        (0.12, (0.025, 0.032, 0.034)),
        (0.31, (0.072, 0.086, 0.090)),
        (0.48, (0.172, 0.193, 0.197)),
        (0.61, (0.299, 0.321, 0.302)),
        (0.72, (0.158, 0.078, 0.030)),
        (0.84, (0.067, 0.030, 0.012)),
        (0.94, (0.035, 0.021, 0.013)),
    ], 0.79, 0.275, 62.0, 590.0, 0.33, 0.00040
)

NET = nylon_material(
    "04 | Twisted tarred black green nylon",
    [
        (0.12, (0.0020, 0.0047, 0.0035)),
        (0.32, (0.0043, 0.0100, 0.0069)),
        (0.48, (0.0082, 0.0197, 0.0132)),
        (0.62, (0.0160, 0.0340, 0.0220)),
        (0.76, (0.0320, 0.0530, 0.0330)),
        (0.91, (0.0730, 0.0840, 0.0540)),
    ], 0.405
)

KNOT = nylon_material(
    "05 | Compressed nylon knot wraps",
    [
        (0.12, (0.003, 0.008, 0.005)),
        (0.34, (0.008, 0.018, 0.012)),
        (0.51, (0.016, 0.034, 0.021)),
        (0.66, (0.032, 0.052, 0.032)),
        (0.83, (0.074, 0.089, 0.055)),
    ], 0.465, True
)

LASH = nylon_material(
    "06 | Weathered green edge lacing",
    [
        (0.13, (0.004, 0.010, 0.006)),
        (0.36, (0.010, 0.024, 0.015)),
        (0.53, (0.019, 0.040, 0.025)),
        (0.71, (0.040, 0.062, 0.038)),
        (0.87, (0.097, 0.112, 0.072)),
    ], 0.44
)

RUBBER = textured_material(
    "07 | Scuffed reinforced marine rubber",
    [
        (0.13, (0.0028, 0.0035, 0.0033)),
        (0.35, (0.0067, 0.0077, 0.0073)),
        (0.52, (0.0140, 0.0160, 0.0150)),
        (0.71, (0.0320, 0.0340, 0.0290)),
        (0.87, (0.0600, 0.0620, 0.0500)),
    ], 0.0, 0.49, 46.0, 485.0, 0.39, 0.00038
)

ZINC = textured_material(
    "08 | Pitted sacrificial zinc",
    [
        (0.12, (0.070, 0.090, 0.093)),
        (0.31, (0.155, 0.181, 0.183)),
        (0.47, (0.276, 0.306, 0.294)),
        (0.61, (0.421, 0.442, 0.402)),
        (0.75, (0.560, 0.555, 0.482)),
        (0.91, (0.232, 0.250, 0.216)),
    ], 0.44, 0.63, 78.0, 510.0, 0.65, 0.00112, True
)

SHELL = textured_material(
    "09 | Calcareous barnacle shell",
    [
        (0.14, (0.083, 0.071, 0.046)),
        (0.30, (0.194, 0.167, 0.110)),
        (0.48, (0.385, 0.351, 0.266)),
        (0.62, (0.557, 0.526, 0.423)),
        (0.77, (0.708, 0.687, 0.586)),
        (0.92, (0.802, 0.781, 0.680)),
    ], 0.0, 0.72, 148.0, 790.0, 0.68, 0.00067
)

SHELL_DARK = textured_material(
    "10 | Recessed barnacle aperture",
    [
        (0.12, (0.006, 0.006, 0.004)),
        (0.43, (0.019, 0.016, 0.009)),
        (0.64, (0.054, 0.041, 0.022)),
        (0.86, (0.102, 0.083, 0.052)),
    ], 0.0, 0.72, 120.0, 680.0, 0.38, 0.00033
)

WEED = textured_material(
    "11 | Dried olive brown kelp",
    [
        (0.12, (0.011, 0.013, 0.003)),
        (0.30, (0.027, 0.028, 0.006)),
        (0.48, (0.063, 0.055, 0.010)),
        (0.61, (0.111, 0.083, 0.015)),
        (0.76, (0.170, 0.121, 0.025)),
        (0.91, (0.244, 0.192, 0.051)),
    ], 0.0, 0.59, 83.0, 445.0, 0.53, 0.00038
)

WEED_FADED = textured_material(
    "12 | Bleached dried kelp edges",
    [
        (0.14, (0.027, 0.028, 0.006)),
        (0.36, (0.067, 0.057, 0.011)),
        (0.55, (0.143, 0.109, 0.022)),
        (0.70, (0.230, 0.171, 0.041)),
        (0.88, (0.333, 0.267, 0.084)),
    ], 0.0, 0.63, 91.0, 490.0, 0.48, 0.00034
)


# ---------------------------------------------------------------------------
# Watertight mesh primitives
# ---------------------------------------------------------------------------

def vertex(point):
    vertices.append(tuple(point))
    return len(vertices) - 1


def face(indices, material, smooth=False, phases=None):
    global triangle_count

    indices = tuple(indices)

    faces.append(indices)
    face_materials.append(material)
    face_smooth.append(smooth)

    if phases is None:
        corner_phase.extend([0.0] * len(indices))
    else:
        corner_phase.extend(phases)

    triangle_count += len(indices) - 2


def perpendicular(direction, preferred=None):
    d = V(direction).normalized()

    if preferred is not None:
        p = V(preferred)
        p -= d * p.dot(d)

        if p.length_squared > 1.0e-13:
            return p.normalized()

    candidate = Z if abs(d.z) < 0.85 else X
    return (candidate - d * candidate.dot(d)).normalized()


def connect_rings(a, b, material, smooth=True,
                  p0=0.0, p1=0.0, plies=0):
    count = len(a)

    for j in range(count):
        k = (j + 1) % count

        if plies:
            angle0 = TAU * plies * j / count
            angle1 = TAU * plies * (j + 1) / count

            phases = (
                p0 + angle0, p0 + angle1,
                p1 + angle1, p1 + angle0
            )
        elif p0 != 0.0 or p1 != 0.0:
            phases = (p0, p0, p1, p1)
        else:
            phases = None

        face((a[j], a[k], b[k], b[j]), material, smooth, phases)


def tube(points, radius, sides, material, closed=False,
         preferred=None, smooth=True, phase=0.0,
         lay=0.0, plies=3):
    pts = [V(p) for p in points]
    count = len(pts)

    if count < 2:
        return

    rings = []
    previous_axis = None
    distances = [0.0]

    for i in range(1, count):
        distances.append(distances[-1] + (pts[i] - pts[i - 1]).length)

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

        e1 = perpendicular(
            tangent, preferred if preferred is not None else previous_axis
        )

        if previous_axis is not None and e1.dot(previous_axis) < 0.0:
            e1.negate()

        e2 = tangent.cross(e1).normalized()
        previous_axis = e1.copy()

        r = radius[i] if isinstance(radius, (list, tuple)) else radius

        ring = []

        for j in range(sides):
            angle = phase + TAU * j / sides
            q = p + r * (cos(angle) * e1 + sin(angle) * e2)
            ring.append(vertex(q))

        rings.append(ring)

    for i in range(count - 1):
        if lay:
            p0 = -TAU * plies * distances[i] / lay + phase
            p1 = -TAU * plies * distances[i + 1] / lay + phase

            connect_rings(
                rings[i], rings[i + 1], material, smooth, p0, p1, plies
            )
        else:
            connect_rings(rings[i], rings[i + 1], material, smooth)

    if closed:
        if lay:
            total = distances[-1] + (pts[-1] - pts[0]).length

            connect_rings(
                rings[-1], rings[0], material, smooth,
                -TAU * plies * distances[-1] / lay + phase,
                -TAU * plies * total / lay + phase, plies
            )
        else:
            connect_rings(rings[-1], rings[0], material, smooth)
    else:
        face(tuple(reversed(rings[0])), material)
        face(rings[-1], material)


def rod(a, b, radius, material=PAINT, sides=10, smooth=True):
    tube([a, b], radius, sides, material, smooth=smooth)


def rounded_rectangle(center, u, v, half_u, half_v, bend, segments):
    center = V(center)
    u = V(u).normalized()
    v = V(v).normalized()

    points = []

    for sx, sy, start in (
        (1, 1, 0.0),
        (-1, 1, PI * 0.5),
        (-1, -1, PI),
        (1, -1, PI * 1.5),
    ):
        middle = (
            center
            + u * sx * (half_u - bend)
            + v * sy * (half_v - bend)
        )

        for i in range(segments + 1):
            angle = start + PI * 0.5 * i / segments
            points.append(
                middle + bend * (cos(angle) * u + sin(angle) * v)
            )

    return points


def frame_loop(center, u, v, half_u, half_v, bend, radius,
               material, sides, segments):
    points = rounded_rectangle(
        center, u, v, half_u, half_v, bend, segments
    )

    tube(
        points, radius, sides, material,
        closed=True, preferred=V(u).cross(V(v)).normalized()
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

    for level, inset in (
        (-c, bevel * 0.76),
        (-c + bevel, 0.0),
        (c - bevel, 0.0),
        (c, bevel * 0.76),
    ):
        aa = a - inset
        bb = b - inset
        cut = min(bevel, aa * 0.42, bb * 0.42)

        coords = (
            (aa - cut, -bb),
            (aa, -bb + cut),
            (aa, bb - cut),
            (aa - cut, bb),
            (-aa + cut, bb),
            (-aa, bb - cut),
            (-aa, -bb + cut),
            (-aa + cut, -bb),
        )

        rings.append([
            vertex(center + x * u + y * v + level * w)
            for x, y in coords
        ])

    for i in range(len(rings) - 1):
        connect_rings(rings[i], rings[i + 1], material, False)

    face(tuple(reversed(rings[0])), material)
    face(rings[-1], material)


def flat_band(points, widths, thicknesses, preferred, material,
              twists=None):
    pts = [V(p) for p in points]

    rings = []
    previous = None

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

        if previous is not None and u.dot(previous) < 0.0:
            u.negate()

        previous = u.copy()
        v = tangent.cross(u).normalized()

        if twists is not None:
            angle = twists[i]
            u, v = (
                u * cos(angle) + v * sin(angle),
                v * cos(angle) - u * sin(angle)
            )

        a = widths[i] * 0.5
        b = thicknesses[i] * 0.5

        rings.append([
            vertex(p - a * u - b * v),
            vertex(p + a * u - b * v),
            vertex(p + a * u + b * v),
            vertex(p - a * u + b * v),
        ])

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
# Raised saddle-shaped welds
# ---------------------------------------------------------------------------

def weld_bead(center, axis, parent_radius, bead_radius,
              segments=10, cross_segments=4,
              saddle_axis=None, saddle_radius=None):
    center = V(center)
    axis = V(axis).normalized()

    u = perpendicular(axis, saddle_axis)
    v = axis.cross(u).normalized()

    variation = rng.uniform(0.0, TAU)
    rings = []

    ripple_count = max(7, round(TAU * parent_radius / 0.0041))

    for i in range(segments):
        a = TAU * i / segments
        radial = cos(a) * u + sin(a) * v

        bulge = (
            1.0 + 0.115 * sin(5.0 * a + variation)
            + rng.uniform(-0.070, 0.070)
        )

        saddle = 0.0

        if saddle_axis is not None and saddle_radius is not None:
            along = V(saddle_axis).normalized()

            d = parent_radius * sqrt(
                max(0.0, 1.0 - radial.dot(along) ** 2)
            )

            saddle = sqrt(
                max(
                    0.0,
                    saddle_radius ** 2 - min(
                        d, saddle_radius * 0.97
                    ) ** 2
                )
            )

        middle = (
            center
            + radial * (parent_radius + bead_radius * 0.16)
            + axis * (
                saddle + 0.00065 * sin(3.0 * a + variation)
            )
        )

        ring = []

        for j in range(cross_segments):
            b = TAU * j / cross_segments

            q = middle + bead_radius * bulge * (
                radial * cos(b) * 1.12 - axis * sin(b) * 1.04
            )
            ring.append(vertex(q))

        rings.append(ring)

    for i in range(segments):
        start = variation + TAU * ripple_count * i / segments
        end = variation + TAU * ripple_count * (i + 1) / segments

        connect_rings(
            rings[i], rings[(i + 1) % segments],
            WELD, True, start, end
        )


def fillet_joint(center, branch_axis, branch_radius,
                 support_axis, support_radius,
                 bead=0.0037, segments=9):
    weld_bead(
        V(center) + V(branch_axis).normalized() * 0.00060,
        branch_axis, branch_radius, bead, segments, 4,
        support_axis, support_radius
    )


# ---------------------------------------------------------------------------
# Real-world dimensions
# ---------------------------------------------------------------------------

A = 1.029
BOTTOM = 0.0215
TOP = 0.827
HEIGHT = TOP - BOTTOM

OUTER_RADIUS = 0.016
BRACE_RADIUS = 0.010
CORNER_BEND = 0.050

POST = A - CORNER_BEND + CORNER_BEND / sqrt(2.0)

DOOR_X = 1.002
DOOR_FRONT = -1.002
DOOR_BACK = -0.014
FIXED_SPLIT = 0.014

DOOR_CENTER = (DOOR_FRONT + DOOR_BACK) * 0.5
DOOR_HALF = (DOOR_BACK - DOOR_FRONT) * 0.5
DOOR_CROSS = DOOR_FRONT + (DOOR_BACK - DOOR_FRONT) * 0.25
REAR_CROSS = (FIXED_SPLIT + A) * 0.5

FACE_HALF = POST - 0.0156
FRONT_BRACE_X = FACE_HALF * 10.0 / 16.0

MOUTH_HALF = 0.450
MOUTH_Z = BOTTOM + HEIGHT * 0.5
MOUTH_H = 0.258
MOUTH_LOW = MOUTH_Z - MOUTH_H * 0.5
MOUTH_HIGH = MOUTH_Z + MOUTH_H * 0.5

THROAT_X = A - 0.405
THROAT_HALF = 0.257
THROAT_Z = MOUTH_Z + 0.081
THROAT_H = 0.151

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
# Rounded outer frame and corner posts
# ---------------------------------------------------------------------------

for z in (BOTTOM, TOP):
    frame_loop(
        (0.0, 0.0, z), X, Y,
        A, A, CORNER_BEND,
        OUTER_RADIUS, PAINT, 16, 6
    )

    for sign in (-1, 1):
        schedule_lashing(
            (-A + 0.052, sign * A, z),
            (A - 0.052, sign * A, z),
            OUTER_RADIUS, 20, 3 if sign < 0 else 2
        )

        schedule_lashing(
            (sign * A, -A + 0.052, z),
            (sign * A, A - 0.052, z),
            OUTER_RADIUS, 20, 2
        )

for sx in (-1, 1):
    for sy in (-1, 1):
        x = sx * POST
        y = sy * POST

        rod(
            (x, y, BOTTOM), (x, y, TOP),
            OUTER_RADIUS, PAINT, 16
        )

        rail_direction = V((-sy, sx, 0.0)).normalized()

        fillet_joint(
            (x, y, BOTTOM), Z, OUTER_RADIUS,
            rail_direction, OUTER_RADIUS, 0.0046, 12
        )
        fillet_joint(
            (x, y, TOP), -Z, OUTER_RADIUS,
            rail_direction, OUTER_RADIUS, 0.0044, 12
        )

        schedule_lashing(
            (x, y, BOTTOM + 0.025),
            (x, y, TOP - 0.025),
            OUTER_RADIUS, 8, 3
        )


# ---------------------------------------------------------------------------
# Bottom reinforcement and front/rear uprights
# ---------------------------------------------------------------------------

rod(
    (-A, 0.0, BOTTOM), (A, 0.0, BOTTOM),
    BRACE_RADIUS, PAINT, 10
)

for sx in (-1, 1):
    fillet_joint(
        (sx * A, 0.0, BOTTOM), -sx * X,
        BRACE_RADIUS, Y, OUTER_RADIUS, 0.0036, 8
    )

for sy in (-1, 1):
    for sx in (-1, 1):
        x = sx * FRONT_BRACE_X
        y = sy * A

        rod(
            (x, y, BOTTOM), (x, y, TOP),
            BRACE_RADIUS, PAINT, 10
        )

        for z, direction in ((BOTTOM, Z), (TOP, -Z)):
            fillet_joint(
                (x, y, z), direction,
                BRACE_RADIUS, X, OUTER_RADIUS, 0.0038, 9
            )


# ---------------------------------------------------------------------------
# Two unobstructed entrance frames and internal throat rings
# ---------------------------------------------------------------------------

for sx in (-1, 1):
    outer_x = sx * A
    inner_x = sx * THROAT_X

    frame_loop(
        (outer_x, 0.0, MOUTH_Z),
        Y, Z, MOUTH_HALF, MOUTH_H * 0.5,
        0.020, BRACE_RADIUS, PAINT, 10, 3
    )

    frame_loop(
        (inner_x, 0.0, THROAT_Z),
        Y, Z, THROAT_HALF, THROAT_H * 0.5,
        0.015, 0.0085, STEEL, 9, 3
    )

    for sy in (-1, 1):
        y = sy * MOUTH_HALF

        rod(
            (outer_x, y, BOTTOM),
            (outer_x, y, MOUTH_LOW + 0.020),
            BRACE_RADIUS, PAINT, 10
        )

        rod(
            (outer_x, y, MOUTH_HIGH - 0.020),
            (outer_x, y, TOP),
            BRACE_RADIUS, PAINT, 10
        )

        fillet_joint(
            (outer_x, y, BOTTOM), Z,
            BRACE_RADIUS, Y, OUTER_RADIUS, 0.0037, 9
        )
        fillet_joint(
            (outer_x, y, TOP), -Z,
            BRACE_RADIUS, Y, OUTER_RADIUS, 0.0037, 9
        )

        weld_bead(
            (outer_x, y, MOUTH_LOW + 0.012),
            Z, BRACE_RADIUS, 0.0037, 9, 4
        )
        weld_bead(
            (outer_x, y, MOUTH_HIGH - 0.012),
            Z, BRACE_RADIUS, 0.0037, 9, 4
        )

    for x, half, center_z, height, radius in (
        (outer_x, MOUTH_HALF, MOUTH_Z, MOUTH_H, BRACE_RADIUS),
        (inner_x, THROAT_HALF, THROAT_Z, THROAT_H, 0.0085),
    ):
        outer_ring = abs(x) > 0.9

        for sign in (-1, 1):
            z = center_z + sign * height * 0.5

            schedule_lashing(
                (x, -half + 0.022, z),
                (x, half - 0.022, z),
                radius, 10 if outer_ring else 6, 3
            )

            schedule_lashing(
                (x, sign * half, center_z - height * 0.5 + 0.020),
                (x, sign * half, center_z + height * 0.5 - 0.020),
                radius, 3 if outer_ring else 2, 3
            )


# ---------------------------------------------------------------------------
# Tension ties between the opposing funnel rims
# ---------------------------------------------------------------------------

tension_ends = []

for sy in (-1, 1):
    for sz in (-1, 1):
        y = sy * (THROAT_HALF - 0.0045)
        z = THROAT_Z + sz * (THROAT_H * 0.5 - 0.0045)

        a = V((-THROAT_X, y, z))
        b = V((THROAT_X, y, z))

        sag = rng.uniform(0.0055, 0.0095)

        points = [
            a,
            a.lerp(b, 0.25) - Z * sag * 0.75,
            a.lerp(b, 0.50) - Z * sag,
            a.lerp(b, 0.75) - Z * sag * 0.75,
            b,
        ]

        tube(
            points, 0.00285, 4, NET,
            smooth=True, lay=0.0152,
            phase=rng.uniform(0.0, TAU)
        )

        tension_ends.extend((a, b))


# ---------------------------------------------------------------------------
# Fixed rear roof and hinged front half-door
# ---------------------------------------------------------------------------

rod(
    (-A, FIXED_SPLIT, TOP), (A, FIXED_SPLIT, TOP),
    BRACE_RADIUS, PAINT, 12
)

rod(
    (-A, REAR_CROSS, TOP), (A, REAR_CROSS, TOP),
    BRACE_RADIUS, PAINT, 10
)

frame_loop(
    (0.0, DOOR_CENTER, TOP),
    X, Y, DOOR_X, DOOR_HALF,
    0.022, BRACE_RADIUS, PAINT, 11, 3
)

rod(
    (-DOOR_X, DOOR_CROSS, TOP),
    (DOOR_X, DOOR_CROSS, TOP),
    BRACE_RADIUS, PAINT, 10
)

for sx in (-1, 1):
    for y in (FIXED_SPLIT, REAR_CROSS):
        fillet_joint(
            (sx * A, y, TOP), -sx * X,
            BRACE_RADIUS, Y, OUTER_RADIUS, 0.0036, 8
        )

    fillet_joint(
        (sx * DOOR_X, DOOR_CROSS, TOP), -sx * X,
        BRACE_RADIUS, Y, BRACE_RADIUS, 0.0034, 8
    )

schedule_lashing(
    (-A + 0.026, FIXED_SPLIT, TOP),
    (A - 0.026, FIXED_SPLIT, TOP),
    BRACE_RADIUS, 20, 2
)

for y in (DOOR_FRONT, DOOR_BACK):
    schedule_lashing(
        (-DOOR_X + 0.027, y, TOP),
        (DOOR_X - 0.027, y, TOP),
        BRACE_RADIUS, 20, 3
    )

for sx in (-1, 1):
    schedule_lashing(
        (sx * DOOR_X, DOOR_FRONT + 0.025, TOP),
        (sx * DOOR_X, DOOR_BACK - 0.025, TOP),
        BRACE_RADIUS, 10, 3
    )


# ---------------------------------------------------------------------------
# Interlocking steel barrel hinges
# ---------------------------------------------------------------------------

for sx in (-1, 1):
    x = sx * 0.608
    axis_z = TOP + 0.0115

    rod(
        (x - 0.089, 0.0, axis_z),
        (x + 0.089, 0.0, axis_z),
        0.0070, STEEL, 10
    )

    for side in (-1, 1):
        xx = x + side * 0.054

        rod(
            (xx - 0.020, 0.0, axis_z),
            (xx + 0.020, 0.0, axis_z),
            0.0138, STEEL, 12
        )

        chamfer_box(
            (xx, 0.012, TOP + 0.0055),
            X, Y, Z,
            0.039, 0.031, 0.009,
            0.0018, WELD
        )

        hex_bolt(
            (x + side * 0.086, 0.0, axis_z),
            X, 0.009, 0.0113
        )

    rod(
        (x - 0.031, 0.0, axis_z),
        (x + 0.031, 0.0, axis_z),
        0.0138, STEEL, 12
    )

    chamfer_box(
        (x, -0.012, TOP + 0.0055),
        X, Y, Z,
        0.061, 0.031, 0.009,
        0.0018, WELD
    )


# ---------------------------------------------------------------------------
# Rubber hold-down straps, clamps and formed steel hooks
# ---------------------------------------------------------------------------

for sx in (-1, 1):
    x = sx * FRONT_BRACE_X
    anchor_z = TOP - 0.177

    rod(
        (x, -A, anchor_z - 0.023),
        (x, -A, anchor_z + 0.023),
        0.0142, STEEL, 10
    )

    strap_path = [
        V((x, -A - 0.013, anchor_z - 0.012)),
        V((x, -A - 0.015, anchor_z + 0.022)),
        V((x, -A - 0.017, TOP - 0.074)),
        V((x, -A - 0.019, TOP - 0.015)),
    ]

    for i in range(5):
        angle = PI - PI * 0.5 * i / 4

        strap_path.append(
            V((x, -A + 0.019 * cos(angle), TOP + 0.019 * sin(angle)))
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

    for offset_x in (-0.009, 0.009):
        rod(
            (x + offset_x, -0.862, TOP + 0.020),
            (x + offset_x, -0.862, TOP + 0.025),
            0.0036, STEEL, 6, False
        )

    hook_path = [
        V((x, -0.869, TOP + 0.019)),
        V((x, -0.833, TOP + 0.022)),
        V((x, DOOR_CROSS - 0.031, TOP + 0.020)),
        V((x, DOOR_CROSS, TOP + 0.0175)),
    ]

    for i in range(1, 12):
        angle = PI * 0.5 - PI * 1.33 * i / 11

        hook_path.append(
            V((
                x,
                DOOR_CROSS + 0.0175 * cos(angle),
                TOP + 0.0175 * sin(angle)
            ))
        )

    tube(hook_path, 0.0048, 8, STEEL, preferred=X)


# ---------------------------------------------------------------------------
# Four short lifting eyes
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

        wire = 0.008
        arch_z = 0.900 - wire - eye_radius

        eye_points = [
            foot_a + Z * 0.001,
            V((foot_a.x, foot_a.y, arch_z)),
        ]

        for i in range(1, 11):
            angle = PI - PI * i / 10

            eye_points.append(
                V((middle.x, middle.y, arch_z))
                + direction * eye_radius * cos(angle)
                + Z * eye_radius * sin(angle)
            )

        eye_points.append(foot_b + Z * 0.001)

        tube(
            eye_points, wire, 9, PAINT,
            preferred=direction.cross(Z).normalized()
        )

        for foot in (foot_a, foot_b):
            weld_bead(
                foot + Z * 0.0145,
                Z, wire, 0.0041, 9, 4
            )


# ---------------------------------------------------------------------------
# Sacrificial zinc blocks and bolted backing plates
# ---------------------------------------------------------------------------

for sy, x in ((-1, -0.365), (1, 0.412)):
    normal = Y * sy

    chamfer_box(
        (x, sy * (A - 0.002), 0.045),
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

    for sign in (-1, 1):
        bx = x + sign * 0.133

        rod(
            (bx, sy * (A - 0.010), 0.050),
            (bx, sy * (A + 0.010), 0.050),
            0.0110, STEEL, 10
        )

        hex_bolt(
            (bx, sy * (A + 0.012), 0.050),
            normal, 0.008, 0.0081
        )


# ---------------------------------------------------------------------------
# Irregular barnacle colonies
# ---------------------------------------------------------------------------

def barnacle(base, normal, radius, height, sides):
    base = V(base)
    normal = V(normal).normalized()

    u = perpendicular(normal, X)
    v = normal.cross(u).normalized()

    phase = rng.uniform(0.0, TAU)
    shape = [rng.uniform(0.82, 1.16) for _ in range(sides)]
    lip = [rng.uniform(-0.09, 0.09) for _ in range(sides)]

    eccentric = (
        u * rng.uniform(-0.15, 0.15)
        + v * rng.uniform(-0.15, 0.15)
    ) * radius

    rings = []

    for level, scale in (
        (0.00, 1.00),
        (0.98, 0.615),
        (0.89, 0.325),
        (0.43, 0.220),
    ):
        ring = []

        for i in range(sides):
            a = phase + TAU * i / sides
            radial = cos(a) * u + sin(a) * v

            point = (
                base + eccentric * level
                + normal * height * (
                    level + (lip[i] if level > 0.70 else 0.0)
                )
                + radial * radius * scale * shape[i]
            )

            ring.append(vertex(point))

        rings.append(ring)

    connect_rings(rings[0], rings[1], SHELL, False)
    connect_rings(rings[1], rings[2], SHELL, False)
    connect_rings(rings[2], rings[3], SHELL_DARK, False)

    face(tuple(reversed(rings[0])), SHELL)
    face(rings[-1], SHELL_DARK)


colonies = [
    ((-0.891, -A, BOTTOM), X, -Y, 12),
    ((0.269, -A, BOTTOM), X, -Y, 10),
    ((A, -0.592, BOTTOM), Y, X, 8),
    ((-A, 0.646, BOTTOM), Y, -X, 8),
    ((0.728, A, BOTTOM), X, Y, 6),
]

for location, along, outward, count in colonies:
    for i in range(count):
        row = i % 2
        column = i // 2

        q = V(location)
        q += along * (
            column * 0.0215
            + row * 0.0085
            + rng.uniform(-0.0030, 0.0030)
        )

        angle = 0.53 + row * 0.88 + rng.uniform(-0.23, 0.23)

        normal = (
            outward * cos(angle) + Z * sin(angle)
        ).normalized()

        q += normal * rng.uniform(0.0122, 0.0137)

        radius = rng.uniform(0.0069, 0.0128)

        if i % 5 == 0:
            radius *= 1.12

        barnacle(
            q, normal, radius,
            radius * rng.uniform(0.70, 1.16),
            7 if radius > 0.0100 else 6
        )

# Small secondary colonies climbing two lower upright joints.

for sx, sy in ((-1, -1), (1, 1)):
    for i in range(4):
        normal = (
            X * sx * rng.uniform(0.27, 0.90)
            + Y * sy * rng.uniform(0.36, 0.95)
        ).normalized()

        q = V((
            sx * POST, sy * POST,
            BOTTOM + 0.025 + i * 0.014
        ))
        q += normal * 0.0130

        radius = rng.uniform(0.0060, 0.0095)

        barnacle(
            q, normal, radius,
            radius * rng.uniform(0.76, 1.07), 6
        )


# ---------------------------------------------------------------------------
# Ragged kelp caught around the lower rail
# ---------------------------------------------------------------------------

def weed_blade(root, along, inward, length, width, slant,
               material, count=7, raised=False):
    root = V(root)
    along = V(along).normalized()
    inward = V(inward).normalized()

    phase = rng.uniform(0.0, TAU)
    curl = rng.uniform(0.75, 1.30)
    bend = rng.uniform(-0.20, 0.20)
    twist_amount = rng.uniform(-1.10, 1.10)

    points = []
    widths = []
    thicknesses = []
    twists = []

    for i in range(count):
        t = i / (count - 1)

        sideways = (
            slant * t
            + bend * sin(PI * t)
            + 0.055 * sin(7.2 * t + phase) * t
        )

        if raised:
            forward = 0.25 * t + 0.065 * sin(4.1 * t)
            rise = (
                length * (0.33 * t + 0.18 * sin(PI * t))
                + 0.009 * sin(7.3 * t + phase) * t
            )
        else:
            forward = 0.82 * t + 0.051 * sin(4.8 * t) * t
            rise = (
                0.022 * sin(PI * t)
                + 0.011 * sin(7.3 * t + phase) * t * curl
                - 0.012 * t
            )

        p = (
            root
            + along * length * sideways
            + inward * length * forward
            + Z * rise
        )

        p.z = max(p.z, 0.0110)
        points.append(p)

        profile = (
            0.14
            + 0.86 * max(0.0, sin(PI * t ** 0.83)) ** 0.71
        )

        if i == count - 1:
            profile = rng.uniform(0.075, 0.22)

        widths.append(width * profile * rng.uniform(0.76, 1.20))
        thicknesses.append(rng.uniform(0.00078, 0.00125))
        twists.append(
            twist_amount * t + 0.36 * sin(6.2 * t + phase)
        )

    flat_band(points, widths, thicknesses, along, material, twists)

    return points


weed_patches = [
    ((-0.757, -A, BOTTOM + 0.010), X, Y, 6),
    ((0.684, -A, BOTTOM + 0.010), X, Y, 5),
    ((A, 0.312, BOTTOM + 0.010), Y, -X, 5),
    ((-A, -0.287, BOTTOM + 0.010), Y, X, 4),
]

for base, along, inward, count in weed_patches:
    base = V(base)

    for i in range(count):
        root = base + along * rng.uniform(-0.031, 0.031)

        size = rng.uniform(0.110, 0.235)
        width = rng.uniform(0.012, 0.023)
        slant = rng.uniform(-0.62, 0.62)

        blade = weed_blade(
            root, along, inward, size, width, slant,
            WEED_FADED if rng.random() < 0.26 else WEED,
            count=7, raised=(i == 1)
        )

        if i == 0 or (i == 2 and count >= 5):
            weed_blade(
                blade[2], along, inward,
                size * 0.49, width * 0.54,
                slant + rng.choice((-0.58, 0.58)),
                WEED, count=5
            )


# ---------------------------------------------------------------------------
# Continuous diamond-net panels
# ---------------------------------------------------------------------------

panels = []
edge_cords = []
funnel_seams = []


def bow(t):
    t = max(0.0, min(1.0, t))
    return 4.0 * t * (1.0 - t)


def span_coordinate(i, divisions):
    for a, b in zip(divisions, divisions[1:]):
        if a <= i <= b:
            return (i - a) / (b - a)
    return 0.0


def add_panel(nu, nv, position_function, parity=0,
              omitted=None, force_break=None,
              tunnel=False, visibility=1):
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

    panels.append({
        "grid": grid,
        "paths": paths,
        "knots": [
            key for key, degree in incidence.items()
            if degree >= 3
        ],
        "boundary": [
            key for key, degree in incidence.items()
            if degree <= 2
        ],
        "break": force_break,
        "tunnel": tunnel,
        "visibility": visibility,
    })


def edge_cord(points, closed=False, radius=0.00305, normal=None):
    edge_cords.append((
        [V(p) for p in points], closed, radius, normal
    ))


def rectangular_edge(grid, nu, nv):
    edge_cord([
        grid(0, 0),
        grid(nu, 0),
        grid(nu, nv),
        grid(0, nv),
    ], True, normal=Z)


# ---------------------------------------------------------------------------
# Floor
# ---------------------------------------------------------------------------

FLOOR_EXTENT = A - 0.0163


def floor_grid(i, j):
    x = -FLOOR_EXTENT + 2.0 * FLOOR_EXTENT * i / 32.0
    y = -FLOOR_EXTENT + 2.0 * FLOOR_EXTENT * j / 32.0

    v = span_coordinate(j, (0, 16, 32))
    envelope = bow(v) * bow(i / 32.0)

    z = BOTTOM - 0.0121 * envelope
    z += 0.0016 * envelope * sin(i * 0.47 + j * 0.31)

    x += envelope * 0.0013 * sin(0.64 * j + 0.29 * i)
    y += envelope * 0.0012 * cos(0.51 * i - 0.43 * j)

    return V((x, y, z))


add_panel(
    32, 32, floor_grid,
    force_break=lambda i, j: j == 16,
    visibility=0
)

rectangular_edge(floor_grid, 32, 32)


# ---------------------------------------------------------------------------
# Door and rear roof
# ---------------------------------------------------------------------------

DOOR_NET_X = DOOR_X - 0.0103
DOOR_NET_FRONT = DOOR_FRONT + 0.0103
DOOR_NET_BACK = DOOR_BACK - 0.0103


def front_door_grid(i, j):
    x = -DOOR_NET_X + 2.0 * DOOR_NET_X * i / 32.0

    if j <= 4:
        y = DOOR_NET_FRONT + (
            DOOR_CROSS - DOOR_NET_FRONT
        ) * j / 4.0
    else:
        y = DOOR_CROSS + (
            DOOR_NET_BACK - DOOR_CROSS
        ) * (j - 4) / 12.0

    v = span_coordinate(j, (0, 4, 16))
    envelope = bow(v) * bow(i / 32.0)

    amplitude = 0.0075 if j <= 4 else 0.0245

    z = TOP - amplitude * envelope
    z += 0.0018 * envelope * sin(i * 0.57 + j * 0.33)

    x += envelope * 0.0014 * sin(i * 0.41 - j * 0.57)
    y += envelope * 0.0016 * cos(i * 0.37 + j * 0.52)

    return V((x, y, z))


add_panel(
    32, 16, front_door_grid,
    force_break=lambda i, j: j == 4,
    visibility=3
)

rectangular_edge(front_door_grid, 32, 16)


REAR_NET_FRONT = FIXED_SPLIT + 0.0103
REAR_NET_BACK = A - 0.0163


def rear_top_grid(i, j):
    x = -FLOOR_EXTENT + 2.0 * FLOOR_EXTENT * i / 32.0

    if j <= 8:
        y = REAR_NET_FRONT + (
            REAR_CROSS - REAR_NET_FRONT
        ) * j / 8.0
    else:
        y = REAR_CROSS + (
            REAR_NET_BACK - REAR_CROSS
        ) * (j - 8) / 8.0

    v = span_coordinate(j, (0, 8, 16))
    envelope = bow(v) * bow(i / 32.0)

    z = TOP - 0.0200 * envelope
    z += 0.0017 * envelope * sin(i * 0.57 - j * 0.39)

    x += 0.0014 * envelope * cos(0.41 * i + 0.33 * j)
    y += 0.0013 * envelope * sin(0.36 * i - 0.42 * j)

    return V((x, y, z))


add_panel(
    32, 16, rear_top_grid,
    force_break=lambda i, j: j == 8,
    visibility=2
)

rectangular_edge(rear_top_grid, 32, 16)


# ---------------------------------------------------------------------------
# Front and rear walls
# ---------------------------------------------------------------------------

WALL_LOW = BOTTOM + 0.0160
WALL_HIGH = TOP - 0.0160
WALL_HEIGHT = WALL_HIGH - WALL_LOW


def end_depth(i):
    if i in (0, 32):
        return POST + 0.0030

    return A - 0.0032


def make_end_grid(sign):
    def grid(i, j):
        x = -FACE_HALF + 2.0 * FACE_HALF * i / 32.0
        y = sign * end_depth(i)
        z = WALL_LOW + WALL_HEIGHT * j / 12.0

        u = span_coordinate(i, (0, 6, 26, 32))
        envelope = bow(u) * bow(j / 12.0)

        amplitude = 0.0235 if 6 <= i <= 26 else 0.0100

        y -= sign * amplitude * envelope
        z -= 0.0190 * envelope

        z += envelope * 0.0019 * sin(i * 0.49 + j * 0.39)
        x += envelope * 0.0016 * cos(i * 0.35 - j * 0.61)

        return V((x, y, z))

    return grid


def wall_selvedge(grid, normal):
    edge_cord([
        grid(0, 0),
        grid(1, 0),
        grid(31, 0),
        grid(32, 0),
        grid(32, 12),
        grid(31, 12),
        grid(1, 12),
        grid(0, 12),
    ], True, normal=normal)


for sign in (-1, 1):
    wall_grid = make_end_grid(sign)

    add_panel(
        32, 12, wall_grid,
        force_break=lambda i, j: i in (6, 26),
        visibility=4 if sign < 0 else 1
    )

    wall_selvedge(wall_grid, Y)


# ---------------------------------------------------------------------------
# Side walls with precisely clipped entrance apertures
# ---------------------------------------------------------------------------

MOUTH_NET_HALF = MOUTH_HALF + 0.0096
MOUTH_NET_LOW = MOUTH_LOW - 0.0096
MOUTH_NET_HIGH = MOUTH_HIGH + 0.0096


def side_height(j):
    if j <= 4:
        return WALL_LOW + (MOUTH_NET_LOW - WALL_LOW) * j / 4.0

    if j <= 8:
        return MOUTH_NET_LOW + (
            MOUTH_NET_HIGH - MOUTH_NET_LOW
        ) * (j - 4) / 4.0

    return MOUTH_NET_HIGH + (
        WALL_HIGH - MOUTH_NET_HIGH
    ) * (j - 8) / 4.0


def side_width(i):
    if i <= 9:
        return -FACE_HALF + (
            FACE_HALF - MOUTH_NET_HALF
        ) * i / 9.0

    if i <= 23:
        return -MOUTH_NET_HALF + (
            2.0 * MOUTH_NET_HALF
        ) * (i - 9) / 14.0

    return MOUTH_NET_HALF + (
        FACE_HALF - MOUTH_NET_HALF
    ) * (i - 23) / 9.0


def make_side_grid(sign):
    def grid(i, j):
        x = sign * end_depth(i)
        y = side_width(i)
        z = side_height(j)

        u = span_coordinate(i, (0, 9, 23, 32))

        if 9 <= i <= 23:
            if j <= 4:
                v = j / 4.0
            elif j >= 8:
                v = (j - 8) / 4.0
            else:
                v = 0.0

            envelope = bow(u) * bow(v)
            amplitude = 0.0095
        else:
            envelope = bow(u) * bow(j / 12.0)
            amplitude = 0.0170

        x -= sign * amplitude * envelope
        z -= 0.0130 * envelope

        z += 0.0016 * envelope * sin(i * 0.49 + j * 0.57)
        y += 0.0013 * envelope * cos(i * 0.46 - j * 0.35)

        if i in (9, 23) and j in (4, 8):
            y = math.copysign(MOUTH_HALF + 0.0013, y)
            z = MOUTH_Z + (
                -1.0 if j == 4 else 1.0
            ) * (MOUTH_H * 0.5 + 0.0013)

        return V((x, y, z))

    return grid


def omit_mouth(i, j):
    return 9 <= i < 23 and 4 <= j < 8


for sign in (-1, 1):
    wall_grid = make_side_grid(sign)

    add_panel(
        32, 12, wall_grid,
        parity=1,
        omitted=omit_mouth,
        force_break=lambda i, j: (
            i in (9, 23)
            or (j in (4, 8) and 9 <= i <= 23)
        ),
        visibility=3
    )

    wall_selvedge(wall_grid, X)

    edge_cord([
        wall_grid(9, 4),
        wall_grid(11, 4),
        wall_grid(21, 4),
        wall_grid(23, 4),
        wall_grid(23, 6),
        wall_grid(23, 8),
        wall_grid(21, 8),
        wall_grid(11, 8),
        wall_grid(9, 8),
        wall_grid(9, 6),
    ], True, 0.0030, X)


# ---------------------------------------------------------------------------
# Funnel netting, corner seams and ring selvedges
# ---------------------------------------------------------------------------

def tunnel_point(sign, t, across, vertical):
    half = (1.0 - t) * MOUTH_HALF + t * THROAT_HALF
    height = (1.0 - t) * MOUTH_H + t * THROAT_H
    center_z = (1.0 - t) * MOUTH_Z + t * THROAT_Z

    x = sign * (
        (A - 0.0102) * (1.0 - t)
        + (THROAT_X + 0.0088) * t
    )

    y = half * across
    z = center_z + vertical * height * 0.5

    if abs(across) > 0.999 and abs(vertical) > 0.999:
        inset = 0.00585 * (1.0 - t) + 0.0044 * t
        y -= across * inset
        z -= vertical * inset

    z -= 0.0095 * bow(t)

    return V((x, y, z))


def tunnel_horizontal(sign, vertical):
    def grid(i, j):
        t = j / 6.0
        across = 2.0 * i / 14.0 - 1.0

        p = tunnel_point(sign, t, across, vertical)
        envelope = bow(t) * bow(i / 14.0)

        p.z -= 0.0050 * envelope
        p.y += 0.0011 * envelope * sin(0.76 * i + 0.60 * j)

        return p

    return grid


def tunnel_vertical(sign, across):
    def grid(i, j):
        t = j / 6.0
        vertical = 2.0 * i / 4.0 - 1.0

        p = tunnel_point(sign, t, across, vertical)
        envelope = bow(t) * bow(i / 4.0)

        p.y -= across * 0.0048 * envelope
        p.z += 0.0010 * envelope * cos(i * 0.7 + j * 0.51)

        return p

    return grid


for sign in (-1, 1):
    for direction in (-1, 1):
        add_panel(
            14, 6, tunnel_horizontal(sign, direction),
            tunnel=True, visibility=3
        )

        add_panel(
            4, 6, tunnel_vertical(sign, direction),
            tunnel=True, visibility=3
        )

    for across in (-1, 1):
        for vertical in (-1, 1):
            funnel_seams.append([
                tunnel_point(sign, j / 6.0, across, vertical)
                for j in range(7)
            ])

    for t in (0.0, 1.0):
        edge_cord([
            tunnel_point(sign, t, -1.0, -1.0),
            tunnel_point(sign, t, -5.0 / 7.0, -1.0),
            tunnel_point(sign, t, 5.0 / 7.0, -1.0),
            tunnel_point(sign, t, 1.0, -1.0),
            tunnel_point(sign, t, 1.0, 0.0),
            tunnel_point(sign, t, 1.0, 1.0),
            tunnel_point(sign, t, 5.0 / 7.0, 1.0),
            tunnel_point(sign, t, -5.0 / 7.0, 1.0),
            tunnel_point(sign, t, -1.0, 1.0),
            tunnel_point(sign, t, -1.0, 0.0),
        ], True, 0.00290, X)


# ---------------------------------------------------------------------------
# Preserve boundary attachments while simplifying continuous strands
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
    paths = []
    knots = []
    edge_knots = []

    for panel in panels:
        grid = panel["grid"]
        samples = {}

        for route in panel["paths"]:
            local_tolerance = tolerance

            if panel["tunnel"]:
                local_tolerance *= 0.76
            elif panel["visibility"] == 0:
                local_tolerance *= 1.12

            indices = simplify_route(
                route, grid, local_tolerance, panel["break"]
            )

            polyline = [grid[route[i]] for i in indices]

            paths.append((
                polyline,
                panel["visibility"],
                panel["tunnel"]
            ))

            for ia, ib in zip(indices, indices[1:]):
                pa = grid[route[ia]]
                pb = grid[route[ib]]
                direction = (pb - pa).normalized()

                for k in range(ia, ib + 1):
                    key = route[k]
                    p = pa.lerp(pb, (k - ia) / (ib - ia))

                    samples.setdefault(key, []).append((p, direction))

        for is_edge, keys in (
            (False, panel["knots"]),
            (True, panel["boundary"]),
        ):
            for key in keys:
                records = samples.get(key, [])

                if not records:
                    continue

                center = V((0.0, 0.0, 0.0))

                for p, direction in records:
                    center += p

                center /= len(records)

                d1 = records[0][1].copy()
                d2 = None

                for p, direction in records[1:]:
                    if abs(d1.dot(direction)) < 0.95:
                        d2 = direction.copy()
                        break

                if d2 is None:
                    d2 = perpendicular(d1)

                normal = d1.cross(d2)

                if normal.length_squared < 1.0e-12:
                    normal = perpendicular(d1)
                else:
                    normal.normalize()

                if (key[0] // 2 + key[1] // 2) % 2:
                    d1 = d2

                record = (
                    center, d1, normal,
                    panel["visibility"]
                )

                if is_edge:
                    edge_knots.append(record)
                else:
                    knots.append(record)

    return paths, knots, edge_knots


def open_tube_cost(points, sides):
    return 2 * sides * len(points) - 4


def cord_cost(record):
    points, closed, radius, normal = record

    if closed:
        return 2 * 4 * len(points)

    return open_tube_cost(points, 4)


# ---------------------------------------------------------------------------
# Smooth helical lacing
# ---------------------------------------------------------------------------

def lashing_parameters(record, quality):
    a, b, bar_radius, turns, priority, phase = record

    if quality == 0:
        turns = max(2, round(turns * 0.47))
        steps = 7
    elif quality == 1:
        turns = max(2, round(turns * 0.59))
        steps = 7
    elif quality == 2:
        turns = max(2, round(turns * 0.70))
        steps = 8
    elif quality == 3:
        turns = max(2, round(turns * 0.81))
        steps = 8
    elif quality == 4:
        turns = max(2, round(turns * 0.91))
        steps = 9 if priority >= 3 else 8
    elif quality == 5:
        steps = 9
    else:
        steps = 10 if priority >= 3 else 9

    return int(turns), steps


def lashing_cost(quality):
    total = 0

    for record in lashings:
        turns, steps = lashing_parameters(record, quality)
        total += 6 * (turns * steps + 1) - 4

    return total


def make_lashing(record, quality):
    a, b, bar_radius, original_turns, priority, phase = record

    turns, steps = lashing_parameters(record, quality)

    axis = (b - a).normalized()
    length = (b - a).length

    u = perpendicular(axis)
    v = axis.cross(u).normalized()

    cord_radius = 0.00295 if bar_radius >= 0.012 else 0.00270

    winding_radius = (
        bar_radius + cord_radius * 0.28
    ) / cos(PI / steps)

    count = turns * steps
    axial_speed = length / (turns * TAU)

    rings = []
    distances = [0.0]
    previous = None

    for i in range(count + 1):
        t = i / count
        angle = phase + TAU * turns * t

        radial = u * cos(angle) + v * sin(angle)
        circumferential = -u * sin(angle) + v * cos(angle)

        end_fraction = min(i, count - i) / max(1.0, steps * 0.45)
        end_fraction = max(0.0, min(1.0, end_fraction))
        end_fraction = end_fraction ** 2 * (3.0 - 2.0 * end_fraction)

        r = (
            bar_radius * 0.76 * (1.0 - end_fraction)
            + winding_radius * end_fraction
        )

        center = a + axis * (length * t) + radial * r

        tangent = (
            circumferential * r + axis * axial_speed
        ).normalized()

        e1 = radial
        e2 = tangent.cross(e1).normalized()

        if previous is not None:
            distances.append(distances[-1] + (center - previous).length)

        previous = center.copy()

        ring = []

        for j in range(3):
            theta = PI + TAU * j / 3.0

            q = center + cord_radius * (
                cos(theta) * e1 + sin(theta) * e2
            )
            ring.append(vertex(q))

        rings.append(ring)

    for i in range(count):
        connect_rings(
            rings[i], rings[i + 1], LASH, True,
            -TAU * 3.0 * distances[i] / 0.0148 + phase,
            -TAU * 3.0 * distances[i + 1] / 0.0148 + phase,
            3
        )

    face(tuple(reversed(rings[0])), LASH)
    face(rings[-1], LASH)


# ---------------------------------------------------------------------------
# Geometric sheet-bend knots
# ---------------------------------------------------------------------------

def tied_knot(center, direction, normal, variation, level=1):
    center = V(center)
    axis = V(direction).normalized()
    radial = perpendicular(axis, normal)
    tangent = axis.cross(radial).normalized()

    lean = rng.uniform(-0.26, 0.26)

    axis = (axis + tangent * lean).normalized()
    radial = perpendicular(axis, radial)
    tangent = axis.cross(radial).normalized()

    length = 0.0079 * variation
    width = 0.00635 * variation

    rotation = rng.uniform(-0.47, 0.47)

    if level == 0:
        end_a = vertex(center - axis * length - tangent * 0.0005)
        end_b = vertex(center + axis * length + tangent * 0.0005)

        ring = []

        for j in range(3):
            angle = TAU * j / 3.0 + rotation

            point = (
                center
                + radial * width * 1.10 * cos(angle)
                + tangent * width * 1.16 * sin(angle)
                + axis * 0.0010 * sin(angle + 0.42)
            )
            ring.append(vertex(point))

        for j in range(3):
            k = (j + 1) % 3
            a = TAU * 2.0 * j / 3.0
            b = TAU * 2.0 * (j + 1) / 3.0

            face(
                (end_a, ring[k], ring[j]), KNOT, True,
                (a - 4.8, b, a)
            )
            face(
                (end_b, ring[j], ring[k]), KNOT, True,
                (b + 4.8, a, b)
            )

    else:
        sides = (3, 4, 5)[level - 1]

        rings = []

        for sign in (-1, 1):
            ring = []

            for j in range(sides):
                angle = (
                    TAU * j / sides + rotation
                    + sign * (0.20 if sides == 3 else 0.135)
                )

                q = (
                    center
                    + axis * (
                        sign * length * 0.59
                        + 0.00135 * sin(angle + 0.41)
                    )
                    + radial * width * cos(angle)
                    + tangent * width * 1.075 * sin(angle)
                    + tangent * sign * 0.00070
                )

                ring.append(vertex(q))

            rings.append(ring)

        connect_rings(
            rings[0], rings[1], KNOT, True,
            -5.65, 5.65, 2
        )

        face(
            tuple(reversed(rings[0])), KNOT, True,
            tuple(
                -5.65 + TAU * 2.0 * j / sides
                for j in reversed(range(sides))
            )
        )
        face(
            rings[1], KNOT, True,
            tuple(
                5.65 + TAU * 2.0 * j / sides
                for j in range(sides)
            )
        )


KNOT_COST = (6, 8, 12, 16)

for endpoint in tension_ends:
    tied_knot(
        endpoint, X, Z,
        rng.uniform(1.02, 1.13), 2
    )


# ---------------------------------------------------------------------------
# Allocate triangles across the complete topology
# ---------------------------------------------------------------------------

base_cost = triangle_count

fixed_cord_cost = sum(cord_cost(record) for record in edge_cords)
fixed_seam_cost = sum(open_tube_cost(p, 4) for p in funnel_seams)
seam_knot_count = len(funnel_seams) * 2

best = None

for tolerance in (
    0.00075, 0.00095, 0.00115, 0.00135,
    0.00155, 0.00175, 0.00195, 0.00215,
    0.00235, 0.00255
):
    net_paths, net_knots, boundary_knots = prepare_net(tolerance)

    cost_3 = sum(
        open_tube_cost(path, 3)
        for path, visibility, tunnel in net_paths
    )

    cost_4 = sum(
        open_tube_cost(path, 4)
        for path, visibility, tunnel in net_paths
    )

    for sides, path_cost in ((3, cost_3), (4, cost_4)):
        for knot_level in (1, 0):
            for lash_quality in range(7):
                estimated = (
                    base_cost
                    + fixed_cord_cost
                    + fixed_seam_cost
                    + path_cost
                    + KNOT_COST[knot_level] * len(net_knots)
                    + KNOT_COST[1] * seam_knot_count
                    + lashing_cost(lash_quality)
                )

                if estimated > LIMIT:
                    continue

                score = (
                    knot_level * 5.7
                    + lash_quality * 1.72
                    + (sides - 3) * 2.45
                    - tolerance * 1820.0
                )

                if best is None or score > best["score"]:
                    best = {
                        "score": score,
                        "paths": net_paths,
                        "knots": net_knots,
                        "boundary": boundary_knots,
                        "sides": sides,
                        "knot_level": knot_level,
                        "lash_quality": lash_quality,
                        "estimated": estimated,
                    }

if best is None:
    net_paths, net_knots, boundary_knots = prepare_net(0.0030)

    estimated = (
        base_cost
        + fixed_cord_cost
        + fixed_seam_cost
        + sum(
            open_tube_cost(path, 3)
            for path, visibility, tunnel in net_paths
        )
        + len(net_knots) * KNOT_COST[0]
        + seam_knot_count * KNOT_COST[1]
        + lashing_cost(0)
    )

    best = {
        "paths": net_paths,
        "knots": net_knots,
        "boundary": boundary_knots,
        "sides": 3,
        "knot_level": 0,
        "lash_quality": 0,
        "estimated": estimated,
    }

assert best["estimated"] <= LIMIT

remaining = LIMIT - best["estimated"]

path_sides = [best["sides"]] * len(best["paths"])
knot_levels = [best["knot_level"]] * len(best["knots"])

knot_order = sorted(
    range(len(best["knots"])),
    key=lambda i: (
        -best["knots"][i][3],
        best["knots"][i][0].y - best["knots"][i][0].z * 0.30
    )
)

path_order = sorted(
    range(len(best["paths"])),
    key=lambda i: (
        -best["paths"][i][1],
        min(p.y for p in best["paths"][i][0])
    )
)

for i in knot_order:
    if knot_levels[i] == 0 and remaining >= 2:
        knot_levels[i] = 1
        remaining -= 2

for i in knot_order:
    if best["knots"][i][3] < 3:
        continue

    if knot_levels[i] == 1 and remaining >= 4:
        knot_levels[i] = 2
        remaining -= 4

for i in path_order:
    path, visibility, tunnel = best["paths"][i]

    if visibility < 2:
        continue

    if path_sides[i] == 3:
        cost = 2 * len(path)

        if remaining >= cost:
            path_sides[i] = 4
            remaining -= cost

boundary_selected = []

boundary_order = sorted(
    best["boundary"],
    key=lambda item: (-item[3], item[0].y - item[0].z * 0.25)
)

for record in boundary_order:
    if remaining < 6:
        break

    boundary_selected.append(record)
    remaining -= 6

for i in knot_order:
    if remaining < 4:
        break

    if knot_levels[i] < 3:
        extra = (
            KNOT_COST[knot_levels[i] + 1]
            - KNOT_COST[knot_levels[i]]
        )

        if remaining >= extra:
            knot_levels[i] += 1
            remaining -= extra

for i in path_order:
    path, visibility, tunnel = best["paths"][i]
    cost = 2 * len(path)

    if path_sides[i] < 5 and remaining >= cost:
        path_sides[i] += 1
        remaining -= cost


# ---------------------------------------------------------------------------
# Build the nylon strands, perimeter cords, knots and lacing
# ---------------------------------------------------------------------------

for i, (path, visibility, tunnel) in enumerate(best["paths"]):
    sides = path_sides[i]

    radius = {
        3: 0.00304,
        4: 0.00275,
        5: 0.00263,
    }[sides]

    radius *= rng.uniform(0.967, 1.033)

    tube(
        path, radius, sides, NET,
        smooth=True,
        phase=rng.uniform(0.0, TAU),
        lay=rng.uniform(0.0132, 0.0156),
        plies=3
    )

for points, closed, radius, normal in edge_cords:
    tube(
        points, radius, 4, LASH,
        closed=closed,
        preferred=normal,
        smooth=True,
        phase=PI * 0.25,
        lay=0.0158,
        plies=3
    )

for seam in funnel_seams:
    tube(
        seam, 0.00320, 4, LASH,
        smooth=True,
        phase=0.33,
        lay=0.0160,
        plies=3
    )

    for j in (2, 4):
        direction = (seam[j + 1] - seam[j - 1]).normalized()

        tied_knot(
            seam[j], direction, perpendicular(direction),
            rng.uniform(0.96, 1.11), 1
        )

for i, (center, direction, normal, visibility) in enumerate(best["knots"]):
    tied_knot(
        center, direction, normal,
        rng.uniform(0.92, 1.105),
        knot_levels[i]
    )

for center, direction, normal, visibility in boundary_selected:
    tied_knot(
        center, direction, normal,
        rng.uniform(0.78, 0.95), 0
    )

for record in lashings:
    make_lashing(record, best["lash_quality"])


# ---------------------------------------------------------------------------
# Exact dimensions, outward normals and one joined mesh
# ---------------------------------------------------------------------------

assert triangle_count <= LIMIT
assert len(faces) == len(face_materials) == len(face_smooth)
assert len(corner_phase) == sum(len(f) for f in faces)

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

assert len(mesh.loops) == len(corner_phase)

lay_attribute = mesh.attributes.new(
    name="CordLay",
    type='FLOAT',
    domain='CORNER'
)

lay_attribute.data.foreach_set("value", corner_phase)

bm = bmesh.new()
bm.from_mesh(mesh)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges)

bm.to_mesh(mesh)
bm.free()

mesh.validate(verbose=False, clean_customdata=False)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= LIMIT
assert len(mesh.uv_layers) == 0
assert mesh.attributes.get("CordLay") is not None
assert all(p.material_index < len(materials) for p in mesh.polygons)

obj = bpy.data.objects.new("CrabPot", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
