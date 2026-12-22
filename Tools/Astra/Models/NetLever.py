import bpy
import bmesh
import mathutils
import math
import random

# NetLever
# Overall dimensions: 80 x 80 x 235 mm.
# Geometry is constructed in millimetres and stored in metres.
# A still plate and one moving stick, closed component shells, 3,100 triangles at most.

random.seed(71429)

V = mathutils.Vector
PI = math.pi
TAU = math.tau
MM = 0.001

# ---------------------------------------------------------------------------
# Material graph utilities
# ---------------------------------------------------------------------------

materials = []
nodes = None
links = None
P = X = Y = Z = R = None
bsdf = output = None


def node(kind):
    return nodes.new(kind)


def connect(value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def operation(kind, a, b=None):
    n = node("ShaderNodeMath")
    n.operation = kind
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    return n.outputs[0]


def add(a, b):
    return operation('ADD', a, b)


def sub(a, b):
    return operation('SUBTRACT', a, b)


def mul(a, b):
    return operation('MULTIPLY', a, b)


def maximum(a, b):
    return operation('MAXIMUM', a, b)


def minimum(a, b):
    return operation('MINIMUM', a, b)


def absolute(a):
    return operation('ABSOLUTE', a)


def inverse(a):
    return sub(1.0, a)


def centered(a):
    return sub(a, 0.5)


def total(*args):
    result = args[0]
    for item in args[1:]:
        result = add(result, item)
    return result


def product(*args):
    result = args[0]
    for item in args[1:]:
        result = mul(result, item)
    return result


def highest(*args):
    result = args[0]
    for item in args[1:]:
        result = maximum(result, item)
    return result


def hypot2(a, b):
    return operation('SQRT', add(mul(a, a), mul(b, b)))


def ramp(value, lo, hi, smooth=True):
    n = node("ShaderNodeMapRange")
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
    n.clamp = True
    connect(value, n.inputs['Value'])
    n.inputs['From Min'].default_value = lo
    n.inputs['From Max'].default_value = hi
    n.inputs['To Min'].default_value = 0.0
    n.inputs['To Max'].default_value = 1.0
    return n.outputs[0]


def near(value, center, width):
    return inverse(ramp(absolute(sub(value, center)), 0.0, width, False))


def color(c):
    if isinstance(c, tuple) and len(c) == 3:
        return (*c, 1.0)
    return c


def mix(factor, a, b):
    n = node("ShaderNodeMix")
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    connect(factor, n.inputs[0])
    connect(color(a), n.inputs[6])
    connect(color(b), n.inputs[7])
    return n.outputs[2]


def blend(factor, a, b):
    return add(a, mul(factor, sub(b, a)))


def vector_scale(v, scale):
    n = node("ShaderNodeVectorMath")
    n.operation = 'SCALE'
    connect(v, n.inputs[0])
    connect(scale, n.inputs[3])
    return n.outputs[0]


def vector_multiply(v, factors):
    n = node("ShaderNodeVectorMath")
    n.operation = 'MULTIPLY'
    connect(v, n.inputs[0])
    n.inputs[1].default_value = factors
    return n.outputs[0]


def vector_offset(v, offset):
    n = node("ShaderNodeVectorMath")
    n.operation = 'ADD'
    connect(v, n.inputs[0])
    n.inputs[1].default_value = offset
    return n.outputs[0]


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")
    connect(x, n.inputs[0])
    connect(y, n.inputs[1])
    connect(z, n.inputs[2])
    return n.outputs[0]


def noise(scale, detail=3.0, rough=0.62, distortion=0.0,
          stretch=None, offset=None, coordinates=None):
    coordinates = P if coordinates is None else coordinates

    if stretch is not None:
        coordinates = vector_multiply(coordinates, stretch)

    if offset is not None:
        coordinates = vector_offset(coordinates, offset)

    n = node("ShaderNodeTexNoise")
    n.noise_dimensions = '3D'

    if hasattr(n, "normalize"):
        n.normalize = True

    connect(coordinates, n.inputs['Vector'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    n.inputs['Distortion'].default_value = distortion
    return n.outputs['Fac']


def distance_to(point):
    n = node("ShaderNodeVectorMath")
    n.operation = 'DISTANCE'
    connect(P, n.inputs[0])
    n.inputs[1].default_value = point
    return n.outputs[1]


def patch(x, y, z, radius, strength=1.0):
    distance = distance_to((x, y, z))
    return mul(
        inverse(ramp(distance, radius * 0.12, radius)),
        strength
    )


def patches(locations):
    return highest(*(patch(*location) for location in locations))


def begin_material(name):
    global nodes, links, P, X, Y, Z, R, bsdf, output

    material = bpy.data.materials.new("NetLever | " + name)
    material.use_nodes = True

    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    output = node("ShaderNodeOutputMaterial")
    bsdf = node("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    tex = node("ShaderNodeTexCoord")
    P = vector_scale(tex.outputs['Object'], 1000.0)

    sep = node("ShaderNodeSeparateXYZ")
    connect(P, sep.inputs[0])

    X = sep.outputs[0]
    Y = sep.outputs[1]
    Z = sep.outputs[2]
    R = hypot2(X, Y)

    materials.append(material)
    return len(materials) - 1


def arrange_nodes():
    depths = {}
    parents = {n.as_pointer(): [] for n in nodes}

    for link in links:
        parents[link.to_node.as_pointer()].append(link.from_node)

    def depth(n):
        key = n.as_pointer()
        if key in depths:
            return depths[key]
        result = 1 + max(
            (depth(p) for p in parents[key]),
            default=-1
        )
        depths[key] = result
        return result

    columns = {}

    for n in nodes:
        columns.setdefault(depth(n), []).append(n)

    for d, column in columns.items():
        y = 0.0

        for n in column:
            n.location = (d * 230.0, y)

            if n.bl_idname == "ShaderNodeBsdfPrincipled":
                y -= 650.0
            elif n.bl_idname == "ShaderNodeTexNoise":
                y -= 330.0
            elif n.bl_idname == "ShaderNodeMapRange":
                y -= 260.0
            else:
                y -= 205.0


def finish_material(base, metallic, roughness, height=None,
                    distance=0.0001, strength=0.4):
    connect(color(base), bsdf.inputs['Base Color'])
    connect(metallic, bsdf.inputs['Metallic'])
    connect(roughness, bsdf.inputs['Roughness'])

    if height is not None:
        bump = node("ShaderNodeBump")
        bump.inputs['Strength'].default_value = strength
        bump.inputs['Distance'].default_value = distance
        connect(height, bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    arrange_nodes()


# ---------------------------------------------------------------------------
# Marine enamel
# Wear follows the physical edges, with independent contact zones for
# individual impacts, old corrosion, recent abrasion and polishing.
# ---------------------------------------------------------------------------

def enamel(region):
    names = {
        'base': "Chalked green mounting flange",
        'housing': "Weathered hydraulic gland",
        'weld': "Painted steel fillet weld",
        'yellow': "Worn safety yellow ferrule",
    }

    index = begin_material(names[region])

    macro = noise(
        0.060, 4.0, 0.68, 0.31,
        offset=(12.6, -7.4, 3.8)
    )
    chip = noise(
        0.31, 4.5, 0.72, 0.46,
        offset=(-4.9, 11.1, 2.3)
    )
    fleck = noise(2.15, 2.5, 0.67, 0.16)
    grain = noise(7.4, 2.0, 0.61)
    age = noise(
        0.119, 3.5, 0.67, 0.32,
        offset=(32.5, 6.7, -15.9)
    )

    streak = noise(
        0.48, 3.5, 0.66, 0.24,
        stretch=(1.0, 1.0, 0.058),
        offset=(6.5, -3.4, 5.2)
    )
    thin_streak = noise(
        1.47, 2.0, 0.62, 0.19,
        stretch=(1.0, 1.0, 0.046),
        offset=(-17.3, 2.0, 9.8)
    )

    wet = product(
        inverse(ramp(Z, 11.0, 67.0)),
        ramp(add(macro, mul(centered(age), 0.47)), 0.22, 0.72)
    )

    if region == 'base':
        qx = maximum(sub(absolute(X), 31.0), 0.0)
        qy = maximum(sub(absolute(Y), 31.0), 0.0)
        inset = sub(9.0, hypot2(qx, qy))

        top_edge = product(
            near(inset, 0.36, 7.6),
            near(Z, 9.16, 6.9)
        )
        bottom_edge = product(
            near(inset, 0.18, 3.8),
            near(Z, 0.65, 3.8)
        )

        corners = product(
            ramp(minimum(absolute(X), absolute(Y)), 28.0, 36.0),
            near(inset, 0.0, 4.3)
        )

        bolt_radius = hypot2(
            sub(absolute(X), 29.0),
            sub(absolute(Y), 29.0)
        )

        washer_edge = product(
            near(bolt_radius, 8.19, 4.3),
            ramp(Z, 7.3, 9.9)
        )

        welded_root = product(
            near(R, 31.40, 4.0),
            ramp(Z, 7.4, 10.0)
        )

        edge = highest(
            top_edge,
            mul(bottom_edge, 0.81),
            mul(corners, 0.93),
            mul(washer_edge, 0.98),
            mul(welded_root, 0.77)
        )

        impacts = patches([
            (-34.9, -36.7, 8.5, 19.4, 1.13),
            (-12.7, -39.5, 9.1, 8.3, 0.78),
            (12.6, -39.8, 8.6, 5.4, 0.80),
            (35.8, -35.4, 8.8, 10.8, 0.94),
            (39.9, -14.8, 8.4, 15.2, 0.83),
            (39.3, 20.3, 8.6, 6.2, 0.67),
            (33.8, 38.4, 7.2, 13.0, 1.03),
            (7.5, 39.5, 8.5, 10.8, 0.81),
            (-20.0, 39.8, 8.1, 6.0, 0.94),
            (-38.8, 32.5, 7.3, 10.7, 0.72),
            (-39.7, 7.5, 9.4, 16.4, 0.94),
            (-39.7, -16.3, 3.5, 6.3, 0.64),
            (-27.2, -24.9, 9.8, 11.3, 0.90),
            (28.1, 27.4, 9.9, 12.2, 0.85),
            (29.8, -25.2, 9.8, 7.4, 0.67)
        ])

        contact = highest(
            mul(top_edge, 0.95),
            corners,
            mul(washer_edge, 0.63),
            mul(bottom_edge, 0.53)
        )

        grime = highest(
            mul(near(bolt_radius, 8.1, 6.2), 0.91),
            mul(near(R, 30.0, 7.3), 0.83),
            mul(near(Z, 0.2, 3.0), 0.71)
        )

        salt_zone = maximum(
            product(
                near(inset, 0.0, 2.3),
                inverse(ramp(Z, 8.3, 10.0))
            ),
            mul(grime, 0.58)
        )

    elif region == 'housing':
        lip = highest(
            near(Z, 24.56, 3.9),
            near(Z, 26.60, 2.6)
        )

        root = near(Z, 12.2, 4.9)

        port_d = hypot2(
            hypot2(sub(X, 10.17), add(Y, 26.36)),
            sub(Z, 18.30)
        )
        port = near(port_d, 4.85, 3.4)

        edge = highest(
            lip,
            mul(root, 0.81),
            mul(port, 1.05)
        )

        impacts = patches([
            (-18.5, -21.4, 25.1, 15.4, 1.03),
            (-3.6, -28.0, 25.5, 5.5, 0.77),
            (15.7, -23.6, 23.8, 9.3, 0.92),
            (10.2, -26.4, 18.3, 8.3, 1.08),
            (28.0, -4.6, 25.9, 12.1, 0.81),
            (19.2, 20.8, 24.9, 6.8, 0.73),
            (2.8, 28.0, 25.3, 14.6, 0.97),
            (-25.2, 13.2, 25.0, 8.2, 0.89),
            (-27.0, -7.7, 12.0, 12.3, 0.90),
            (3.1, 27.8, 12.2, 11.3, 1.01)
        ])

        contact = maximum(lip, mul(port, 0.72))

        grime = highest(
            mul(root, 0.83),
            mul(near(port_d, 4.0, 7.2), 0.97),
            mul(near(Z, 26.9, 2.0), 0.85)
        )

        salt_zone = product(
            inverse(ramp(Z, 24.1, 27.1)),
            ramp(Z, 10.3, 13.8)
        )

    elif region == 'weld':
        crown = near(R, 30.56, 2.40)
        edge = add(0.27, mul(crown, 0.63))

        impacts = patches([
            (-21.7, -21.4, 11.3, 17.2, 1.03),
            (4.7, -30.2, 11.6, 10.3, 0.89),
            (28.6, -11.2, 11.5, 8.5, 0.72),
            (20.1, 23.1, 11.3, 15.7, 0.90),
            (-6.3, 29.7, 11.2, 8.7, 0.58),
            (-30.6, 1.8, 11.4, 10.1, 0.91)
        ])

        contact = mul(crown, 0.49)
        grime = add(0.35, mul(near(R, 28.5, 2.5), 0.63))
        salt_zone = 0.73

    else:
        lower_lip = near(Z, 135.25, 8.7)
        upper_lip = near(Z, 151.72, 7.8)

        radial = ramp(R, 20.6, 24.8)

        edge = product(
            maximum(lower_lip, upper_lip),
            radial
        )

        # Separate wear histories on the two ferrule edges.
        # Broad thumb-side rubbing and short, deeper impact scars.
        impacts = patches([
            (-14.7, -20.7, 151.8, 15.8, 1.13),
            (-22.9, -10.4, 150.7, 6.1, 0.91),
            (4.0, -25.0, 151.7, 5.0, 0.74),
            (24.7, -5.3, 151.8, 9.0, 0.95),
            (11.9, 22.2, 151.7, 16.7, 0.89),
            (-22.0, 12.1, 151.4, 8.2, 0.87),
            (11.7, -22.4, 135.2, 16.4, 1.16),
            (22.4, -11.6, 135.3, 5.0, 0.82),
            (-23.9, -8.0, 135.0, 7.6, 0.86),
            (-18.6, 17.0, 135.2, 14.1, 1.06),
            (-1.9, 25.2, 135.1, 6.3, 0.74),
            (24.7, 5.0, 135.1, 6.1, 0.81)
        ])

        hand_side = ramp(
            add(mul(X, 0.54), mul(Y, -0.84)),
            -16.0, 22.0
        )

        contact = product(
            edge,
            add(0.68, mul(hand_side, 0.39))
        )

        grime = maximum(
            mul(near(Z, 133.4, 2.8), 0.70),
            mul(near(Z, 152.4, 2.4), 0.84)
        )

        salt_zone = product(
            near(Z, 150.6, 16.0),
            0.39
        )
        wet = 0.0

    # Most intact edges retain their enamel. Large chips occur only where
    # a contact zone overlaps a physical edge or mechanical joint.
    pressure = total(
        0.455,
        mul(impacts, 1.17),
        mul(centered(macro), 0.61)
    )

    fractured = total(
        mul(edge, pressure),
        mul(centered(chip), 1.27),
        mul(centered(fleck), 0.60),
        mul(centered(age), 0.54)
    )

    damage = mul(fractured, ramp(edge, 0.055, 0.40))

    primer = ramp(damage, 0.725, 0.815)
    broken = ramp(damage, 0.920, 1.015)

    recent = ramp(
        total(
            age,
            mul(centered(macro), 0.63),
            mul(centered(fleck), 0.31)
        ),
        0.28, 0.69
    )

    polished = product(
        broken,
        ramp(damage, 1.025, 1.225),
        ramp(contact, 0.25, 0.87),
        recent
    )

    if region == 'yellow':
        paint = mix(
            ramp(macro, 0.20, 0.78),
            (0.440, 0.198, 0.009),
            (0.930, 0.625, 0.046)
        )

        chalk = product(
            ramp(age, 0.40, 0.75),
            ramp(chip, 0.26, 0.70),
            0.53
        )

        paint = mix(chalk, paint, (0.850, 0.626, 0.175))

        # Fine diagonal abrasion through the yellow topcoat.
        diagonal = combine(
            mul(X, 0.12),
            mul(Y, 0.11),
            total(Z, mul(X, 0.23), mul(Y, -0.09))
        )

        rubbed = noise(
            1.26, 2.4, 0.62, 0.21,
            coordinates=diagonal
        )

        scuff = product(
            ramp(rubbed, 0.63, 0.78),
            ramp(impacts, 0.20, 0.83),
            ramp(age, 0.28, 0.68),
            0.50
        )

        paint = mix(scuff, paint, (0.491, 0.327, 0.099))

    else:
        paint = mix(
            ramp(macro, 0.20, 0.79),
            (0.010, 0.042, 0.031),
            (0.050, 0.135, 0.095)
        )

        chalk = product(
            ramp(age, 0.29, 0.77),
            ramp(chip, 0.23, 0.71),
            0.53
        )

        paint = mix(chalk, paint, (0.119, 0.213, 0.166))

    paint = mix(
        mul(ramp(fleck, 0.62, 0.81), 0.086),
        paint,
        (0.326, 0.340, 0.280)
    )

    primer_color = mix(
        age,
        (0.072, 0.083, 0.075),
        (0.282, 0.293, 0.256)
    )

    oxide = mix(
        ramp(add(age, mul(centered(chip), 0.78)), 0.24, 0.78),
        (0.033, 0.012, 0.004),
        (0.267, 0.070, 0.016)
    )

    oxide = mix(
        product(
            ramp(fleck, 0.56, 0.81),
            ramp(macro, 0.30, 0.75),
            0.79
        ),
        oxide,
        (0.444, 0.154, 0.034)
    )

    steel = mix(
        fleck,
        (0.232, 0.249, 0.239),
        (0.553, 0.563, 0.522)
    )

    surface = mix(primer, paint, primer_color)
    surface = mix(broken, surface, oxide)
    surface = mix(polished, surface, steel)

    dirt = product(
        grime,
        ramp(add(macro, mul(centered(chip), 0.69)), 0.20, 0.72),
        0.62
    )

    surface = mix(dirt, surface, (0.018, 0.020, 0.013))

    # Salt runoff is strongest beneath mechanical interfaces.
    runoff = product(
        salt_zone,
        ramp(streak, 0.511, 0.736),
        ramp(age, 0.28, 0.68),
        0.41
    )

    runoff = add(
        runoff,
        product(
            salt_zone,
            ramp(thin_streak, 0.616, 0.78),
            ramp(macro, 0.35, 0.70),
            0.23
        )
    )

    surface = mix(runoff, surface, (0.387, 0.411, 0.346))

    rust_bleed = product(
        grime,
        ramp(streak, 0.49, 0.73),
        ramp(age, 0.36, 0.65),
        0.39
    )

    surface = mix(rust_bleed, surface, (0.135, 0.043, 0.012))
    surface = mix(mul(wet, 0.17), surface, (0.007, 0.016, 0.012))

    roughness = total(
        0.478,
        mul(centered(macro), 0.23),
        mul(centered(fleck), 0.15),
        mul(primer, 0.105),
        mul(broken, 0.116)
    )

    roughness = blend(polished, roughness, 0.231)
    roughness = add(roughness, mul(runoff, 0.23))
    roughness = maximum(0.175, sub(roughness, mul(wet, 0.186)))

    metallic = mul(polished, 0.965)

    height = total(
        mul(grain, 0.080),
        mul(fleck, 0.152),
        mul(chip, 0.065),
        mul(inverse(primer), 0.42),
        mul(inverse(broken), 0.32),
        mul(product(broken, inverse(polished), fleck), 0.32),
        mul(runoff, 0.125)
    )

    if region == 'weld':
        angle = operation('ARCTAN2', Y, X)

        phase = total(
            mul(angle, 61.0),
            mul(centered(noise(0.16, 2.4, 0.61)), 5.3),
            mul(centered(macro), 3.1)
        )

        puddles = add(0.5, mul(operation('SINE', phase), 0.5))
        ripple_mask = product(
            near(R, 30.4, 2.7),
            ramp(age, 0.15, 0.73)
        )

        height = add(
            height,
            product(puddles, ripple_mask, 0.52)
        )

        finish_material(
            surface, metallic, roughness,
            height, 0.00026, 0.57
        )
    else:
        finish_material(
            surface, metallic, roughness,
            height, 0.000185, 0.48
        )

    return index


MAT_BASE = enamel('base')
MAT_HOUSING = enamel('housing')
MAT_WELD = enamel('weld')
MAT_YELLOW = enamel('yellow')


# ---------------------------------------------------------------------------
# Fasteners
# ---------------------------------------------------------------------------

def fastener_material():
    index = begin_material("Weathered zinc plated mounting bolts")

    coarse = noise(
        0.214, 3.5, 0.68, 0.31,
        offset=(18.0, -3.5, 21.2)
    )

    corrosion = noise(0.92, 4.0, 0.72, 0.23)
    grain = noise(5.3, 2.3, 0.64)

    streak = noise(
        1.1, 2.0, 0.63, 0.16,
        stretch=(1.0, 1.0, 0.14)
    )

    local_r = hypot2(
        sub(absolute(X), 29.0),
        sub(absolute(Y), 29.0)
    )

    washer = inverse(ramp(Z, 11.32, 11.91))

    washer_rim = product(
        washer,
        near(local_r, 8.03, 1.75)
    )

    head_rim = product(
        ramp(Z, 11.59, 12.49),
        maximum(
            product(
                near(Z, 16.48, 1.36),
                ramp(local_r, 4.74, 6.58)
            ),
            ramp(local_r, 6.38, 7.26)
        )
    )

    exposed = maximum(washer_rim, head_rim)

    recess = highest(
        near(Z, 10.1, 1.24),
        near(Z, 11.65, 0.97),
        mul(washer, near(local_r, 6.7, 1.47))
    )

    local_age = patches([
        (-29.0, -29.0, 11.5, 13.8, 0.94),
        (29.0, -29.0, 11.5, 11.6, 0.21),
        (29.0, 29.0, 11.5, 15.1, 0.72),
        (-29.0, 29.0, 11.5, 12.8, 0.38)
    ])

    oxidation = product(
        ramp(
            total(
                mul(coarse, 0.78),
                mul(corrosion, 0.65),
                mul(recess, 0.29),
                mul(local_age, 0.23)
            ),
            0.79, 1.13
        ),
        inverse(mul(exposed, 0.76))
    )

    steel = mix(
        coarse,
        (0.115, 0.132, 0.125),
        (0.302, 0.323, 0.300)
    )

    burnish = product(
        exposed,
        ramp(add(grain, mul(centered(coarse), 0.76)), 0.21, 0.71)
    )

    steel = mix(
        mul(burnish, 0.91),
        steel,
        (0.529, 0.551, 0.516)
    )

    rust = mix(
        corrosion,
        (0.035, 0.019, 0.008),
        (0.243, 0.078, 0.018)
    )

    base = mix(oxidation, steel, rust)
    base = mix(mul(recess, 0.53), base, (0.016, 0.020, 0.014))

    salt = product(
        ramp(streak, 0.59, 0.77),
        ramp(coarse, 0.39, 0.72),
        0.31
    )

    base = mix(salt, base, (0.417, 0.431, 0.377))

    paint_remnants = product(
        washer,
        near(local_r, 8.1, 1.67),
        ramp(corrosion, 0.51, 0.71),
        ramp(local_age, 0.19, 0.74),
        0.85
    )

    base = mix(paint_remnants, base, (0.023, 0.083, 0.058))

    metallic = product(
        inverse(oxidation),
        inverse(paint_remnants),
        0.945
    )

    roughness = total(
        0.359,
        mul(centered(grain), 0.15),
        mul(oxidation, 0.295),
        mul(recess, 0.088),
        mul(burnish, -0.142)
    )

    height = total(
        mul(grain, 0.21),
        mul(corrosion, 0.19),
        mul(oxidation, 0.39),
        mul(paint_remnants, 0.46)
    )

    finish_material(
        base, metallic, roughness,
        height, 0.000102, 0.43
    )

    return index


def nipple_material():
    index = begin_material("Greased steel lubricator")

    patina = noise(0.62, 3.0, 0.65, 0.23)
    fine = noise(5.6, 2.0, 0.58)

    grease_noise = noise(
        0.32, 4.0, 0.68, 0.37,
        offset=(-12.4, 5.0, 17.1)
    )

    outward = add(mul(X, 0.36), mul(Y, -0.9329523))
    tip = ramp(outward, 34.5, 39.3)
    root = inverse(ramp(outward, 28.5, 34.5))

    grease = product(
        ramp(grease_noise, 0.25, 0.67),
        add(0.23, mul(root, 0.77))
    )

    metal = mix(
        patina,
        (0.144, 0.143, 0.111),
        (0.361, 0.360, 0.287)
    )

    metal = mix(
        mul(tip, 0.77),
        metal,
        (0.501, 0.518, 0.478)
    )

    base = mix(grease, metal, (0.026, 0.023, 0.011))

    roughness = total(
        0.326,
        mul(centered(fine), 0.15),
        mul(tip, -0.12),
        mul(grease, -0.078)
    )

    metallic = mul(inverse(mul(grease, 0.86)), 0.96)
    height = add(mul(fine, 0.24), mul(patina, 0.18))

    finish_material(
        base, metallic, roughness,
        height, 0.000063, 0.38
    )

    return index


MAT_BOLT = fastener_material()
MAT_NIPPLE = nipple_material()

MAT_CHECK = begin_material("Lubricator check recess")
check_grain = noise(5.3, 2.0, 0.6)

finish_material(
    mix(
        check_grain,
        (0.006, 0.007, 0.005),
        (0.049, 0.052, 0.044)
    ),
    0.62, 0.235,
    check_grain, 0.000025, 0.23
)


# ---------------------------------------------------------------------------
# Sliding shaft
# ---------------------------------------------------------------------------

def shaft_material():
    index = begin_material("Honed steel shaft with wiping and grease wear")

    broad = noise(
        0.063, 3.4, 0.64, 0.29,
        offset=(2.7, 9.8, -14.6)
    )

    fine = noise(5.8, 2.2, 0.62)

    machining = noise(
        2.83, 2.0, 0.57, 0.06,
        stretch=(0.018, 0.018, 1.0)
    )

    dragged = noise(
        1.18, 2.9, 0.65, 0.15,
        stretch=(1.0, 1.0, 0.037)
    )

    smudge = noise(
        0.24, 3.5, 0.68, 0.38,
        stretch=(1.0, 1.0, 0.25)
    )

    bands = noise(
        0.60, 3.0, 0.62, 0.13,
        stretch=(0.039, 0.039, 1.0),
        offset=(2.8, -8.4, 19.5)
    )

    bottom_limit = total(
        65.7,
        mul(centered(smudge), 8.5),
        mul(centered(broad), 4.6),
        mul(centered(dragged), 1.4)
    )

    lower_distance = sub(Z, bottom_limit)
    bottom = inverse(ramp(lower_distance, -4.0, 5.6))

    upper_limit = total(
        128.4,
        mul(centered(broad), 7.9),
        mul(centered(smudge), 6.2)
    )

    top = ramp(sub(Z, upper_limit), -4.5, 5.2)

    oily_side = patches([
        (-12.6, -12.8, 65.8, 15.8, 0.95),
        (15.5, 9.0, 66.2, 9.4, 0.69),
        (6.0, -16.8, 129.9, 10.5, 0.83),
        (-14.3, 10.3, 130.6, 13.4, 0.71)
    ])

    joint = maximum(bottom, mul(top, 0.79))

    grease = product(
        joint,
        ramp(
            total(
                smudge,
                mul(centered(dragged), 0.38),
                mul(centered(broad), 0.48),
                mul(oily_side, 0.26)
            ),
            0.23, 0.72
        )
    )

    seal_line = product(
        near(lower_distance, 0.63, 0.76),
        ramp(smudge, 0.31, 0.66),
        0.64
    )

    wiping = product(
        ramp(Z, 63.7, 70.8),
        inverse(ramp(Z, 104.0, 127.8))
    )

    steel = mix(
        ramp(broad, 0.24, 0.76),
        (0.193, 0.214, 0.214),
        (0.405, 0.423, 0.411)
    )

    steel = mix(
        product(
            wiping,
            ramp(smudge, 0.20, 0.70),
            0.64
        ),
        steel,
        (0.504, 0.523, 0.510)
    )

    steel = mix(
        mul(ramp(machining, 0.26, 0.75), 0.17),
        steel,
        (0.577, 0.589, 0.563)
    )

    steel = mix(
        product(
            ramp(bands, 0.55, 0.75),
            ramp(broad, 0.28, 0.69),
            0.23
        ),
        steel,
        (0.183, 0.201, 0.196)
    )

    dragged_marks = product(
        ramp(dragged, 0.59, 0.765),
        ramp(smudge, 0.31, 0.69),
        0.36
    )

    steel = mix(
        dragged_marks,
        steel,
        (0.155, 0.178, 0.171)
    )

    base = mix(grease, steel, (0.054, 0.049, 0.025))
    base = mix(seal_line, base, (0.079, 0.073, 0.046))

    salt = product(
        top,
        ramp(dragged, 0.54, 0.73),
        ramp(broad, 0.35, 0.70),
        0.37
    )

    base = mix(salt, base, (0.441, 0.467, 0.421))

    roughness = total(
        0.282,
        mul(centered(machining), 0.16),
        mul(centered(smudge), 0.155),
        mul(centered(bands), 0.072),
        mul(wiping, -0.079),
        mul(salt, 0.23),
        mul(grease, -0.043)
    )

    roughness = maximum(roughness, 0.115)

    metallic = sub(
        0.985,
        product(maximum(grease, seal_line), 0.68)
    )

    height = total(
        mul(machining, 0.48),
        mul(fine, 0.12),
        mul(dragged, 0.12),
        mul(seal_line, 0.18)
    )

    finish_material(
        base, metallic, roughness,
        height, 0.000045, 0.37
    )

    return index


MAT_SHAFT = shaft_material()


# ---------------------------------------------------------------------------
# Weathered rubber bellows
# ---------------------------------------------------------------------------

def boot_material():
    index = begin_material("Wet rubber gaiter with compressed creases")

    age = noise(
        0.145, 3.5, 0.66, 0.28,
        offset=(14.9, 7.4, -8.2)
    )
    mottling = noise(0.73, 3.5, 0.69, 0.19)
    grain = noise(6.1, 2.2, 0.63)

    streaks = noise(
        1.02, 3.0, 0.64, 0.22,
        stretch=(1.0, 1.0, 0.12)
    )

    wetness = noise(
        0.31, 3.5, 0.66, 0.41,
        offset=(-8.3, -11.0, 5.7)
    )

    folds = highest(
        near(Z, 34.35, 2.8),
        near(Z, 42.22, 3.0),
        near(Z, 50.0, 2.7),
        near(Z, 56.2, 2.0)
    )

    crests = highest(
        near(Z, 30.2, 2.5),
        near(Z, 37.8, 2.8),
        near(Z, 45.9, 2.5),
        near(Z, 53.0, 2.15),
        near(Z, 60.8, 1.55)
    )

    rubber = mix(
        ramp(age, 0.21, 0.77),
        (0.0052, 0.0068, 0.0063),
        (0.0260, 0.0320, 0.0280)
    )

    rubber = mix(
        mul(folds, 0.72),
        rubber,
        (0.0028, 0.0037, 0.0032)
    )

    oxidation = product(
        crests,
        ramp(mottling, 0.31, 0.73),
        ramp(age, 0.31, 0.70),
        0.53
    )

    rubber = mix(
        oxidation,
        rubber,
        (0.057, 0.065, 0.058)
    )

    salt = product(
        ramp(streaks, 0.583, 0.76),
        ramp(mottling, 0.34, 0.72),
        add(0.13, mul(folds, 0.32))
    )

    rubber = mix(salt, rubber, (0.170, 0.192, 0.167))

    grease = product(
        near(Z, 61.1, 4.4),
        ramp(wetness, 0.25, 0.67)
    )

    rubber = mix(grease, rubber, (0.006, 0.007, 0.0045))

    wet = ramp(wetness, 0.26, 0.68)

    roughness = total(
        0.527,
        mul(wet, -0.246),
        mul(folds, -0.063),
        mul(centered(grain), 0.11),
        mul(oxidation, 0.13),
        mul(grease, -0.092)
    )

    roughness = maximum(roughness, 0.16)

    height = total(
        mul(grain, 0.42),
        mul(mottling, 0.15),
        mul(salt, 0.28)
    )

    finish_material(
        rubber, 0.0, roughness,
        height, 0.000091, 0.41
    )

    return index


# ---------------------------------------------------------------------------
# Hand-worn black grip
# ---------------------------------------------------------------------------

def grip_material():
    index = begin_material("Moulded black grip with asymmetric hand wear")

    age = noise(
        0.069, 3.5, 0.67, 0.34,
        offset=(-11.4, 12.8, -26.3)
    )

    palm = noise(
        0.128, 4.0, 0.69, 0.38,
        stretch=(1.0, 1.0, 0.47),
        offset=(23.7, 18.2, -5.4)
    )

    micro = noise(5.1, 2.5, 0.66, 0.17)
    pebbles = noise(2.24, 3.0, 0.65, 0.21)

    worn_areas = patches([
        (-13.8, -17.6, 194.8, 30.1, 1.05),
        (6.7, -21.1, 178.6, 18.8, 0.92),
        (19.2, -11.4, 205.3, 22.1, 0.88),
        (14.9, 17.1, 184.4, 27.5, 0.91),
        (-18.1, 12.9, 169.0, 15.7, 0.75),
        (-12.3, -13.5, 231.0, 18.5, 0.94),
        (9.5, 5.4, 234.2, 14.1, 0.69)
    ])

    scuff_areas = patches([
        (-15.6, -16.1, 210.5, 12.2, 1.0),
        (14.4, -16.8, 166.2, 10.8, 0.98),
        (19.7, 11.8, 198.6, 12.6, 0.85),
        (-16.8, 14.6, 219.2, 8.4, 0.71),
        (-11.6, -15.1, 230.6, 9.7, 1.0)
    ])

    diagonal = combine(
        mul(X, 0.17),
        mul(Y, 0.13),
        total(
            Z,
            mul(X, 0.33),
            mul(Y, -0.11),
            mul(centered(age), 1.35)
        )
    )

    scuffs = noise(
        1.35, 2.4, 0.63, 0.22,
        coordinates=diagonal
    )

    secondary_direction = combine(
        mul(X, 0.11),
        mul(Y, 0.18),
        total(
            Z,
            mul(X, -0.21),
            mul(Y, 0.24),
            mul(centered(palm), 0.91)
        )
    )

    fine_scuffs = noise(
        2.41, 2.0, 0.60, 0.15,
        coordinates=secondary_direction
    )

    grasp = product(
        ramp(Z, 154.8, 165.8),
        inverse(ramp(Z, 214.8, 230.6))
    )

    crown = ramp(Z, 222.1, 234.0)
    shoulder = near(Z, 155.5, 4.9)

    pressure = highest(
        mul(grasp, 0.31),
        worn_areas,
        mul(crown, 0.56),
        mul(shoulder, 0.45)
    )

    polished = product(
        pressure,
        ramp(
            add(palm, mul(centered(age), 0.68)),
            0.18, 0.66
        )
    )

    base = mix(
        ramp(age, 0.19, 0.81),
        (0.0065, 0.0081, 0.0077),
        (0.0295, 0.0330, 0.0295)
    )

    base = mix(
        mul(polished, 0.84),
        base,
        (0.0095, 0.0118, 0.0113)
    )

    # Pale oxidised rubber survives in protected areas.
    chalk = product(
        inverse(mul(polished, 0.87)),
        ramp(pebbles, 0.34, 0.72),
        ramp(age, 0.38, 0.73),
        0.33
    )

    base = mix(chalk, base, (0.049, 0.056, 0.050))

    abrasion = product(
        scuff_areas,
        ramp(scuffs, 0.54, 0.735),
        ramp(palm, 0.25, 0.69),
        0.74
    )

    light_abrasion = product(
        maximum(mul(pressure, 0.39), scuff_areas),
        ramp(fine_scuffs, 0.626, 0.774),
        ramp(age, 0.31, 0.67),
        0.54
    )

    base = mix(abrasion, base, (0.087, 0.090, 0.077))
    base = mix(light_abrasion, base, (0.061, 0.065, 0.057))

    seam = near(Z, 218.63, 0.72)

    base = mix(
        mul(seam, 0.67),
        base,
        (0.0032, 0.0041, 0.0037)
    )

    salt = product(
        highest(
            mul(near(Z, 153.7, 3.2), 0.50),
            mul(seam, 0.41),
            mul(crown, 0.10)
        ),
        ramp(pebbles, 0.53, 0.75),
        ramp(age, 0.35, 0.72)
    )

    base = mix(salt, base, (0.163, 0.181, 0.155))

    roughness = total(
        0.568,
        mul(polished, -0.296),
        mul(centered(pebbles), 0.135),
        mul(centered(age), 0.113),
        mul(abrasion, 0.105),
        mul(seam, 0.066),
        mul(chalk, 0.083)
    )

    roughness = maximum(roughness, 0.21)

    texture_strength = sub(1.0, mul(polished, 0.76))

    height = total(
        mul(mul(micro, 0.30), texture_strength),
        mul(mul(pebbles, 0.65), texture_strength),
        mul(scuffs, 0.041),
        mul(abrasion, -0.33),
        mul(light_abrasion, -0.17),
        mul(salt, 0.14)
    )

    finish_material(
        base, 0.0, roughness,
        height, 0.000158, 0.47
    )

    return index


MAT_BOOT = boot_material()
MAT_GRIP = grip_material()


# ---------------------------------------------------------------------------
# Geometry construction
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_smooth = []
sharp_edges = set()
custom_face_normals = {}


def vertex(co):
    vertices.append(tuple(V(co) * MM))
    return len(vertices) - 1


def face(indices, material, smooth=False, normals=None):
    index = len(faces)

    faces.append(tuple(indices))
    face_materials.append(material)
    face_smooth.append(smooth)

    if normals is not None:
        custom_face_normals[index] = [
            tuple(V(n).normalized()) for n in normals
        ]

    return index


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def sharp_ring(ring):
    for i, a in enumerate(ring):
        sharp(a, ring[(i + 1) % len(ring)])


def join_rings(a, b, material, smooth=True):
    count = len(a)
    assert count == len(b)

    for i in range(count):
        j = (i + 1) % count
        face((a[i], a[j], b[j], b[i]), material, smooth)


def lathe(profile, count, material, origin=(0, 0, 0),
          axis=(0, 0, 1), phase=0.0, smooth=True,
          hard=(), deformation=None, band_materials=None,
          cap_materials=None, soft_top=False):

    axis = V(axis).normalized()
    origin = V(origin)

    if abs(axis.z) > 0.9999:
        u = V((1, 0, 0))
        v = axis.cross(u).normalized()
    else:
        u = V((0, 0, 1)).cross(axis).normalized()
        v = axis.cross(u).normalized()

    rings = []

    for k, (radius, height) in enumerate(profile):
        ring = []

        for i in range(count):
            t = TAU * i / count + phase
            r, h = radius, height

            if deformation is not None:
                r, h = deformation(k, t, r, h)

            radial = u * math.cos(t) + v * math.sin(t)
            point = origin + axis * h + radial * r

            ring.append(vertex(point))

        rings.append(ring)

    for k in range(len(rings) - 1):
        mat = material

        if band_materials is not None:
            mat = band_materials.get(k, material)

        join_rings(rings[k], rings[k + 1], mat, smooth)

    bottom_material = material
    top_material = material

    if cap_materials is not None:
        bottom_material, top_material = cap_materials

    face(tuple(reversed(rings[0])), bottom_material, False)
    face(rings[-1], top_material, soft_top)

    sharp_ring(rings[0])

    if not soft_top:
        sharp_ring(rings[-1])

    for k in hard:
        sharp_ring(rings[k])

    return rings


# ---------------------------------------------------------------------------
# Rounded mounting flange
# 124 triangles
# ---------------------------------------------------------------------------

def mounting_flange():
    profile = [
        (0.85, 0.00),
        (0.00, 0.85),
        (0.00, 8.75),
        (1.25, 10.00)
    ]

    rings = []
    directions = []

    for inset, z in profile:
        ring = []
        radial_normals = []

        for corner in range(4):
            center_angle = PI * 0.25 + corner * PI * 0.5

            cx = 31.0 if math.cos(center_angle) > 0 else -31.0
            cy = 31.0 if math.sin(center_angle) > 0 else -31.0

            for j in range(4):
                a = corner * PI * 0.5 + j * PI / 6.0
                dx = math.cos(a)
                dy = math.sin(a)

                ring.append(vertex((
                    cx + (9.0 - inset) * dx,
                    cy + (9.0 - inset) * dy,
                    z
                )))

                radial_normals.append(V((dx, dy, 0.0)))

        rings.append(ring)
        directions.append(radial_normals)

    for k in range(3):
        a = rings[k]
        b = rings[k + 1]
        bevel_z = (-1.0, 0.0, 1.0)[k]

        for i in range(16):
            j = (i + 1) % 16

            ni = directions[k][i] + V((0, 0, bevel_z))
            nj = directions[k][j] + V((0, 0, bevel_z))

            face(
                (a[i], a[j], b[j], b[i]),
                MAT_BASE,
                True,
                (ni, nj, nj, ni)
            )

    face(tuple(reversed(rings[0])), MAT_BASE, False)
    face(rings[-1], MAT_BASE, False)

    for ring in rings:
        sharp_ring(ring)


mounting_flange()


# ---------------------------------------------------------------------------
# Mounting bolts and washers
# 448 triangles
# ---------------------------------------------------------------------------

bolt_positions = [
    (-29.0, -29.0),
    (29.0, -29.0),
    (29.0, 29.0),
    (-29.0, 29.0)
]

for x, y in bolt_positions:
    washer_phase = random.uniform(0.0, TAU / 12.0)
    head_phase = random.uniform(0.0, PI / 3.0)

    lathe(
        [
            (8.28, 9.83),
            (8.28, 11.27),
            (7.91, 11.64)
        ],
        12,
        MAT_BOLT,
        origin=(x, y, 0),
        phase=washer_phase,
        hard=(1,)
    )

    top = 16.94 + random.uniform(-0.075, 0.075)

    lathe(
        [
            (6.89, 11.48),
            (7.38, 11.96),
            (7.38, top - 0.64),
            (6.69, top)
        ],
        6,
        MAT_BOLT,
        origin=(x, y, 0),
        phase=head_phase,
        smooth=False,
        hard=(1, 2)
    )


# ---------------------------------------------------------------------------
# Steel hydraulic gland and boot retaining seat
# 196 triangles
# ---------------------------------------------------------------------------

lathe(
    [
        (28.25, 9.38),
        (28.25, 23.88),
        (29.75, 24.49),
        (29.75, 26.46),
        (28.86, 27.28)
    ],
    20,
    MAT_HOUSING,
    phase=PI / 20.0,
    hard=(1, 2, 3)
)


# ---------------------------------------------------------------------------
# Low irregular fillet weld
# 256 triangles
# ---------------------------------------------------------------------------

def gland_weld():
    count = 32

    outer_variation = [
        random.uniform(-0.31, 0.31) for _ in range(count)
    ]

    crest_variation = [
        random.uniform(-0.23, 0.23) for _ in range(count)
    ]

    toe_variation = [
        random.uniform(-0.19, 0.19) for _ in range(count)
    ]

    section_rings = [[], [], [], []]

    for i in range(count):
        a = TAU * i / count
        c = math.cos(a)
        s = math.sin(a)

        drift = (
            0.13 * math.sin(3.0 * a + 0.8) +
            0.09 * math.sin(7.0 * a - 1.2)
        )

        width = outer_variation[i] + drift
        rise = crest_variation[i] + drift * 0.65

        section = [
            (27.32, 9.27),
            (32.04 + width, 9.70),
            (30.73 + 0.72 * width, 11.48 + rise),
            (27.44, 13.12 + toe_variation[i] + drift)
        ]

        for j, (r, z) in enumerate(section):
            section_rings[j].append(vertex((c * r, s * r, z)))

    for j in range(4):
        join_rings(
            section_rings[j],
            section_rings[(j + 1) % 4],
            MAT_WELD,
            True
        )

    sharp_ring(section_rings[0])
    sharp_ring(section_rings[1])
    sharp_ring(section_rings[3])


gland_weld()


# ---------------------------------------------------------------------------
# Angled grease nipple with hex wrench land and recessed check nose
# 168 triangles
# ---------------------------------------------------------------------------

port_direction = V((
    0.36,
    -math.sqrt(1.0 - 0.36 ** 2),
    0.0
))

port_origin = port_direction * 28.25 + V((0, 0, 18.30))
port_axis = (port_direction + V((0, 0, 0.19))).normalized()

lathe(
    [
        (5.03, -1.68),
        (5.03, 2.73),
        (4.56, 3.27)
    ],
    6,
    MAT_NIPPLE,
    origin=port_origin,
    axis=port_axis,
    phase=PI / 6.0 + 0.08,
    smooth=False,
    hard=(1,)
)

lathe(
    [
        (3.70, 3.03),
        (2.42, 6.32),
        (3.32, 8.24),
        (3.32, 9.49),
        (1.79, 11.62),
        (0.99, 11.62),
        (0.68, 11.22)
    ],
    10,
    MAT_NIPPLE,
    origin=port_origin,
    axis=port_axis,
    phase=0.13,
    hard=(1, 2, 3, 4, 5),
    band_materials={5: MAT_CHECK},
    cap_materials=(MAT_NIPPLE, MAT_CHECK)
)


# ---------------------------------------------------------------------------
# Rubber bellows with seated skirt and wiping lip
# 716 triangles
# ---------------------------------------------------------------------------

# Everything built from here on tilts with the stick, up to 27 degrees either way.
first_moving_vertex = len(vertices)

# Hidden inside the steel seat at rest. It keeps the boot closed when the stick tilts.
lathe(
    [
        (24.00, 18.00),
        (27.40, 28.20)
    ],
    20,
    MAT_BOOT,
    phase=PI / 20.0,
    hard=()
)

boot_profile = [
    (28.43, 26.81),
    (29.48, 27.89),
    (29.48, 30.98),
    (28.69, 32.29),
    (23.90, 34.35),
    (27.77, 36.89),
    (28.04, 38.33),
    (27.46, 39.48),
    (22.45, 42.22),
    (26.03, 45.18),
    (25.88, 46.88),
    (21.30, 50.00),
    (23.73, 52.36),
    (23.65, 53.96),
    (20.21, 56.20),
    (20.21, 60.47),
    (19.39, 61.40),
    (17.56, 61.40)
]


def boot_deformation(k, angle, r, z):
    envelope = math.sin(PI * k / (len(boot_profile) - 1)) ** 2

    dr = envelope * (
        0.105 * math.sin(3.0 * angle + 0.29 * k) +
        0.052 * math.sin(5.0 * angle - 0.17 * k + 1.2) +
        0.037 * math.cos(2.0 * angle + 0.21 * k)
    )

    dz = envelope * (
        0.135 * math.sin(2.0 * angle + 0.22 * k) +
        0.085 * math.cos(3.0 * angle - 0.16 * k)
    )

    return r + dr, z + dz


lathe(
    boot_profile,
    20,
    MAT_BOOT,
    phase=PI / 20.0,
    hard=(3, 4, 8, 11, 14, 16),
    deformation=boot_deformation
)


# ---------------------------------------------------------------------------
# 36 mm diameter sliding shaft
# 92 triangles
# ---------------------------------------------------------------------------

lathe(
    [
        (18.00, 58.86),
        (18.00, 136.16)
    ],
    24,
    MAT_SHAFT,
    phase=PI / 24.0
)


# ---------------------------------------------------------------------------
# Safety-yellow steel ferrule
# 236 triangles
# ---------------------------------------------------------------------------

lathe(
    [
        (20.92, 133.00),
        (24.55, 134.28),
        (25.40, 135.31),
        (25.40, 151.58),
        (24.58, 152.58)
    ],
    24,
    MAT_YELLOW,
    phase=PI / 24.0,
    hard=(1, 2, 3)
)


# ---------------------------------------------------------------------------
# Moulded hand grip
# 764 triangles
# ---------------------------------------------------------------------------

grip_profile = [
    (23.40, 152.21),
    (24.65, 153.41),
    (24.65, 155.52),
    (23.20, 158.04),
    (22.04, 166.12),
    (21.72, 181.30),
    (22.43, 197.20),
    (23.65, 211.84),
    (24.19, 217.96),
    (23.59, 218.63),
    (24.27, 219.42),
    (24.27, 227.13),
    (23.51, 230.04),
    (21.48, 232.64),
    (17.05, 234.20),
    (8.35, 235.00)
]

lathe(
    grip_profile,
    24,
    MAT_GRIP,
    phase=PI / 24.0,
    hard=(1, 2, 8, 9, 10),
    soft_top=True
)


# ---------------------------------------------------------------------------
# Final mesh and validation
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("NetLever")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for polygon, material_index, smooth in zip(
        mesh.polygons, face_materials, face_smooth):

    polygon.material_index = material_index
    polygon.use_smooth = smooth

for edge in mesh.edges:
    a, b = edge.vertices

    if (min(a, b), max(a, b)) in sharp_edges:
        edge.use_edge_sharp = True

mesh.update()

if custom_face_normals:
    loop_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

    for polygon_index, normals in custom_face_normals.items():
        polygon = mesh.polygons[polygon_index]

        for loop_index, normal in zip(polygon.loop_indices, normals):
            loop_normals[loop_index] = normal

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()

# Every individual shell must be watertight and outward facing.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

assert all(e.is_manifold for e in bm.edges), \
    "NetLever contains a non-manifold edge"

assert all(e.is_contiguous for e in bm.edges), \
    "NetLever contains inconsistent face winding"

remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    stack = [first]
    component = [first]

    while stack:
        current = stack.pop()

        for e in current.edges:
            for neighbor in e.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.append(neighbor)
                    stack.append(neighbor)

    signed_volume = 0.0

    for f in component:
        coords = [v.co for v in f.verts]
        a = coords[0]

        for i in range(1, len(coords) - 1):
            signed_volume += (
                a.dot(coords[i].cross(coords[i + 1])) / 6.0
            )

    assert signed_volume > 0.0, \
        "NetLever contains an inward-facing component"

bm.free()

mesh.calc_loop_triangles()
triangle_count = len(mesh.loop_triangles)

assert triangle_count <= 3100, \
    "NetLever exceeds its triangle budget"

min_z = min(v.co.z for v in mesh.vertices)
max_z = max(v.co.z for v in mesh.vertices)
min_x = min(v.co.x for v in mesh.vertices)
max_x = max(v.co.x for v in mesh.vertices)
min_y = min(v.co.y for v in mesh.vertices)
max_y = max(v.co.y for v in mesh.vertices)

assert abs(min_z) < 0.000001
assert abs(max_z - 0.235) < 0.000001
assert abs((max_x - min_x) - 0.080) < 0.000001
assert abs((max_y - min_y) - 0.080) < 0.000001
assert abs(max_x + min_x) < 0.000001
assert abs(max_y + min_y) < 0.000001

# Split the checked mesh: the plate, bolts and steel seat stay, the stick turns about the origin.
for name, moving in (("NetLever", False), ("Move_Stick", True)):
    part = mesh.copy()
    bm = bmesh.new()
    bm.from_mesh(part)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(
        bm,
        geom=[v for v in bm.verts if (v.index >= first_moving_vertex) != moving],
        context='VERTS'
    )
    bm.to_mesh(part)
    bm.free()

    obj = bpy.data.objects.new(name, part)
    bpy.context.scene.collection.objects.link(obj)
