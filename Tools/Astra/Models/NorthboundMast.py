import bpy
import bmesh
import mathutils
import math
import random

random.seed(340927)

Vector = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

BUDGET = 13596
parts = []
materials = []

# NorthboundMast
# Ship-space coordinates, metres, Z up, bow toward -Y.
# The existing ship datum and all roof contact elevations are retained.


# ---------------------------------------------------------------------------
# Weathering sources
# ---------------------------------------------------------------------------

# Locations of welded attachments and fasteners. Rust flows vertically from
# these locations, independently of the orientation of the supporting steel.
# Each entry contains a position, source radius and maximum runoff length.

mast_sources = []

for level in (6.43, 7.37, 8.37):
    for sign in (-1, 1):
        mast_sources.append((
            (sign * 0.079, -5.235, level + 0.224),
            0.095, random.uniform(0.21, 0.44)
        ))
        mast_sources.append((
            (sign * 1.16, -5.200, level + 0.211),
            0.065, random.uniform(0.085, 0.18)
        ))

for z in (6.185, 6.570, 6.985, 7.440, 7.865, 8.291, 8.536):
    mast_sources.append((
        (-0.035, -5.322, z),
        0.072, random.uniform(0.095, 0.31)
    ))

for x in (-0.079, 0.079):
    mast_sources.append(((x, -5.247, 6.154), 0.105, 0.178))

for x in (0.078, 1.362):
    for z in (6.38, 7.435, 7.957):
        mast_sources.append((
            (x, -28.0, z),
            0.105, random.uniform(0.17, 0.39)
        ))

lamp_sources = []
for x in (-0.14, 1.58):
    for z in (6.21, 7.41):
        for sign in (-1, 1):
            lamp_sources.append((
                (x + sign * 0.202, -27.92, z + 0.033),
                0.097, random.uniform(0.09, 0.17)
            ))

grey_sources = list(lamp_sources)

for cx, ys in (
    (1.78, (-7.90, -8.74)),
    (-2.22, (-3.12, -3.96)),
):
    for sy in ys:
        for sign in (-1, 1):
            grey_sources.append((
                (cx + sign * 0.335, sy, 6.158),
                0.067, random.uniform(0.09, 0.18)
            ))

white_sources = []

for cx, cy in ((1.78, -8.32), (-2.22, -3.54)):
    for dy in (-0.42, 0.42):
        for sign in (-1, 1):
            white_sources.append((
                (cx + sign * 0.31, cy + dy, 6.434),
                0.080, random.uniform(0.15, 0.29)
            ))


# ---------------------------------------------------------------------------
# Single-Principled, bake-compatible weathered materials
# ---------------------------------------------------------------------------

def make_material(name, base, metallic, roughness, finish='paint',
                  age=1.0, sources=None):

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    counts = {}

    def new(kind, column=0, label=''):
        n = nodes.new(kind)
        row = counts.get(column, 0)
        counts[column] = row + 1
        n.location = (column * 230, 800 - row * 205)
        if label:
            n.label = label
        return n

    def feed(socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = tuple(value)
        else:
            links.new(value, socket)

    def calc(op, a, b=None, col=0, clamp=False):
        n = new('ShaderNodeMath', col)
        n.operation = op
        n.use_clamp = clamp
        feed(n.inputs[0], a)
        if b is not None:
            feed(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, col=2):
        return calc('ADD', a, b, col)

    def sub(a, b, col=2):
        return calc('SUBTRACT', a, b, col)

    def mul(a, b, col=2):
        return calc('MULTIPLY', a, b, col)

    def maximum(a, b, col=2):
        return calc('MAXIMUM', a, b, col)

    def minimum(a, b, col=2):
        return calc('MINIMUM', a, b, col)

    def saturate(a, col=3):
        return calc('MULTIPLY', a, 1.0, col, True)

    def absolute(a, col=0):
        return calc('ABSOLUTE', a, None, col)

    def vm(op, a, b=None, col=-5):
        n = new('ShaderNodeVectorMath', col)
        n.operation = op
        feed(n.inputs[0], a)
        if b is not None:
            feed(n.inputs[1], b)
        if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
            return n.outputs['Value']
        return n.outputs[0]

    def split(value, col=-5):
        n = new('ShaderNodeSeparateXYZ', col)
        feed(n.inputs[0], value)
        return tuple(n.outputs)

    def attribute(attr_name):
        n = new('ShaderNodeAttribute', -10, attr_name)
        n.attribute_name = attr_name
        return n.outputs['Vector']

    def noise(co, scale, detail, rough, col=-6, distortion=0.0,
              label=''):
        n = new('ShaderNodeTexNoise', col, label)
        n.noise_dimensions = '3D'
        feed(n.inputs['Vector'], co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def ramp(value, lo, hi, col=0, low=0.0, high=1.0):
        n = new('ShaderNodeValToRGB', col)
        n.color_ramp.interpolation = 'EASE'
        a, b = n.color_ramp.elements
        a.position = lo
        b.position = hi
        a.color = (low, low, low, 1.0)
        b.color = (high, high, high, 1.0)
        feed(n.inputs[0], value)
        return n.outputs['Color']

    def mix(a, b, factor, col=4):
        n = new('ShaderNodeMixRGB', col)
        n.blend_type = 'MIX'
        n.use_clamp = False
        feed(n.inputs[0], factor)
        feed(n.inputs[1], a)
        feed(n.inputs[2], b)
        return n.outputs[0]

    def color(c, factor=1.0):
        return tuple(max(0.0, min(1.0, v * factor)) for v in c) + (1.0,)

    output = new('ShaderNodeOutputMaterial', 23)
    bsdf = new('ShaderNodeBsdfPrincipled', 21)
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    coord = new('ShaderNodeTexCoord', -11)
    co = coord.outputs['Object']

    # Metre-scale variation keeps the larger painted surfaces quiet.
    cloud = noise(co, 1.19, 3.6, 0.61, -8, 0.18, 'Coat fading')
    repair = noise(co, 2.37, 2.3, 0.53, -8, 0.13, 'Repainted areas')
    mottling = noise(co, 12.4, 4.4, 0.69, -8, 0.15, 'Chalk and deposits')
    flake = noise(co, 63.0, 3.8, 0.71, -8, 0.27, 'Broken paint edges')
    fine = noise(co, 219.0, 2.7, 0.64, -8, 0.10, 'Primer grain')
    grain = noise(co, 564.0, 1.8, 0.58, -8, 0.0, 'Surface grain')

    vertical_co = vm('MULTIPLY', co, (25.0, 25.0, 1.65), -9)
    streaks = noise(vertical_co, 1.0, 3.1, 0.62, -7, 0.12,
                    'Gravity runoff')

    threads_co = vm('MULTIPLY', co, (91.0, 91.0, 3.8), -9)
    threads = noise(threads_co, 1.0, 2.5, 0.56, -7, 0.09,
                    'Fine vertical rust trails')

    local = attribute('FabricationLocal')
    extent = attribute('FabricationExtent')
    exposure = attribute('Exposure')
    joint_data = attribute('JointData')

    lx, ly, lz = split(local, -8)
    ex, ey, cap_round = split(extent, -8)
    down, up, rub = split(exposure, -8)
    joint_a, joint_b, dirt_bias = split(joint_data, -8)

    # Analytic distances exclude triangulation diagonals and longitudinal
    # divisions in round pipework.
    dx = sub(ex, absolute(lx, -7), -6)
    dy = sub(ey, absolute(ly, -7), -6)
    straight_edge = minimum(dx, dy, -5)
    radial = sub(ex, vm('LENGTH', local, None, -7), -6)
    edge_dist = add(
        mul(straight_edge, sub(1.0, cap_round, -5), -4),
        mul(radial, cap_round, -4), -3
    )
    edge_dist = maximum(edge_dist, 0.0, -2)

    edge = calc('SUBTRACT', 1.0, mul(edge_dist, 74.0, -2),
                -1, True)
    lip = calc('SUBTRACT', 1.0, mul(edge_dist, 220.0, -2),
               -1, True)

    weld_dist = minimum(joint_a, joint_b, -6)
    weld = calc('SUBTRACT', 1.0, mul(weld_dist, 112.0, -5),
                -4, True)
    heat_affected = calc('SUBTRACT', 1.0,
                         mul(weld_dist, 20.0, -5), -4, True)

    lower = calc('SUBTRACT', 1.0, mul(up, 7.5, -5), -4, True)
    top_origin = calc('SUBTRACT', 1.0,
                      mul(down, 3.5, -5), -4, True)

    # Narrow corrosion plumes grow from the individual fittings. Their
    # widths decrease with distance below the source.
    runoff_source = 0.0

    if sources:
        for location, radius, length in sources:
            offset = vm('SUBTRACT', co, location, -16)
            ox, oy, oz = split(offset, -15)

            horizontal = vm('MULTIPLY', offset,
                            (1.0 / radius, 1.0 / radius, 0.0), -15)
            radial_dist = vm('LENGTH', horizontal, None, -14)

            downward = maximum(mul(oz, -1.0 / length, -14),
                               0.0, -13)
            above = maximum(mul(oz, 105.0, -14), 0.0, -13)

            taper = add(radial_dist, mul(downward, 0.89, -12), -11)
            shape = add(taper, above, -10)
            shape = calc('SUBTRACT', 1.0, shape, -9, True)
            runoff_source = maximum(runoff_source, shape, -8)

    # Flaking is deliberately restricted to exposed edges, weld toes,
    # fixture locations and mechanical abrasion zones.
    patch_mask = ramp(repair, 0.604, 0.669, -3)
    chalk = ramp(cloud, 0.32, 0.72, -3)

    base_coat = mix(color(base, 0.76), color(base, 1.065), chalk, -1)

    if finish == 'paint':
        lighter = tuple(
            min(1.0, v * 1.08 + (0.018 if i != 2 else 0.024))
            for i, v in enumerate(base)
        )
    else:
        lighter = tuple(min(1.0, v * 1.08) for v in base)

    fresh_coat = mix(color(base, 0.94), color(lighter), mottling, -1)
    coat = mix(base_coat, fresh_coat, mul(patch_mask, 0.68, 0), 1)

    weather = add(mul(flake, 0.54, -2),
                  mul(mottling, 0.29, -2), -1)
    weather = add(weather, mul(fine, 0.17, -2), 0)

    vulnerable = maximum(mul(edge, 0.79, 0),
                         mul(heat_affected, 0.78, 0), 1)
    vulnerable = maximum(vulnerable, mul(runoff_source, 0.94, 0), 1)
    vulnerable = maximum(vulnerable, mul(weld, 0.93, 0), 1)

    charge = add(weather, mul(vulnerable, 0.335, 2), 3)
    fleck = ramp(charge, 0.697, 0.823, 4)
    broken = mul(fleck, vulnerable, 5)
    broken = saturate(mul(broken, age, 6), 7)

    bare_cut = ramp(charge, 0.795, 0.934, 4)
    bare_cut = mul(bare_cut, vulnerable, 5)

    # Several overlapping downward streak widths produce long dilute
    # stains with much darker cores immediately beneath the attachments.
    trail = add(mul(streaks, 0.62, -2),
                mul(threads, 0.38, -2), -1)

    source_fade = maximum(
        runoff_source,
        mul(mul(top_origin, heat_affected, 0), 0.31, 1), 2
    )
    trail_shape = add(trail, mul(source_fade, 0.32, 3), 4)
    trail_mask = ramp(trail_shape, 0.544, 0.741, 5)
    trails = mul(trail_mask, source_fade, 6)
    trails = mul(trails, age, 7)

    corner = maximum(mul(lower, 0.44, 1), dirt_bias, 2)
    corner = maximum(corner, mul(heat_affected, 0.65, 1), 2)

    salt_seed = add(mul(mottling, 0.53, 0),
                    mul(fine, 0.47, 0), 1)
    salt_seed = add(salt_seed, mul(corner, 0.154, 2), 3)
    salt = ramp(salt_seed, 0.642, 0.782, 4)
    salt = mul(salt, add(0.045, mul(corner, 0.32, 3), 4), 5)

    # Wear polish is assigned only to actual handholds, rungs, rub faces
    # and the wire bearing surfaces.
    abrasion = add(mul(flake, 0.55, 1),
                   mul(mottling, 0.45, 1), 2)
    abrasion = ramp(abrasion, 0.31, 0.69, 3)
    polish = mul(abrasion, rub, 4)
    polish = maximum(polish, mul(mul(lip, rub, 3), 0.91, 4), 5)

    # Heat and soot deposits are spatially tied to the two exhaust outlets.
    soot_field = 0.0
    if finish in ('paint', 'steel', 'exhaust', 'composite'):
        for sy in (-2.20, -2.94):
            plume = vm('SUBTRACT', co, (1.8, sy + 0.47, 8.055), -12)
            plume = vm('MULTIPLY', plume, (1.12, 0.69, 0.93), -11)
            plume = vm('LENGTH', plume, None, -10)
            plume = calc('SUBTRACT', 1.0, plume, -9, True)
            soot_field = maximum(soot_field, plume, -7)
        soot_field = mul(soot_field,
                         add(0.46, mul(cloud, 0.54, 0), 1), 2)

    if finish == 'paint':
        primer = (0.126, 0.048, 0.020, 1.0)
        oxide_dark = (0.036, 0.012, 0.0045, 1.0)
        oxide_bright = (0.238, 0.063, 0.013, 1.0)

        rust = mix(oxide_dark, oxide_bright, flake, 6)

        stain = mix((0.085, 0.028, 0.008, 1.0),
                    (0.287, 0.110, 0.031, 1.0), mottling, 6)

        color_out = mix(coat, stain, mul(trails, 0.82, 8), 9)
        color_out = mix(color_out, primer, broken, 10)
        color_out = mix(color_out, rust,
                        mul(bare_cut, min(1.0, age), 8), 11)

        grime = mul(corner, ramp(mottling, 0.36, 0.69, 5), 6)
        grime = mul(grime, 0.32 * age, 7)
        color_out = mix(color_out, (0.028, 0.025, 0.017, 1.0),
                        grime, 12)

        color_out = mix(color_out, (0.599, 0.622, 0.581, 1.0),
                        salt, 13)
        color_out = mix(color_out, (0.244, 0.262, 0.260, 1.0),
                        polish, 14)
        color_out = mix(color_out, (0.014, 0.013, 0.011, 1.0),
                        mul(soot_field, 0.67, 8), 15)

        metal_out = add(metallic,
                        mul(polish, 0.83, 8), 10)
        metal_out = saturate(metal_out, 11)

        rough_out = add(roughness,
                        mul(sub(mottling, 0.5, 5), 0.24, 6), 7)
        rough_out = add(rough_out, mul(broken, 0.19, 8), 9)
        rough_out = add(rough_out, mul(salt, 0.15, 8), 10)
        rough_out = sub(rough_out, mul(polish, 0.29, 8), 11)
        rough_out = sub(rough_out, mul(trails, 0.075, 8), 12)

        bump_strength = 0.31
        bump_depth = 0.00165

    elif finish == 'steel':
        oxide = mix((0.045, 0.020, 0.009, 1.0),
                    (0.183, 0.071, 0.022, 1.0), mottling, 6)

        oxidation = mul(broken, 0.70, 7)
        oxidation = maximum(oxidation, mul(trails, 0.49, 7), 8)

        color_out = mix(coat, oxide, oxidation, 9)
        color_out = mix(color_out, (0.367, 0.398, 0.394, 1.0),
                        mul(polish, 0.90, 8), 10)
        color_out = mix(color_out, (0.52, 0.55, 0.519, 1.0),
                        mul(salt, 0.88, 8), 11)
        color_out = mix(color_out, (0.015, 0.014, 0.012, 1.0),
                        mul(soot_field, 0.55, 8), 12)

        metal_out = sub(metallic, mul(oxidation, 0.60, 8), 9)
        metal_out = add(metal_out, mul(polish, 0.10, 8), 10)
        metal_out = saturate(metal_out, 11)

        rough_out = add(roughness,
                        mul(sub(mottling, 0.5, 5), 0.29, 6), 7)
        rough_out = add(rough_out, mul(oxidation, 0.22, 8), 9)
        rough_out = sub(rough_out, mul(polish, 0.17, 8), 10)

        bump_strength = 0.24
        bump_depth = 0.00110

    elif finish == 'exhaust':
        heat = ramp(cloud, 0.29, 0.71, 4)
        heat_color = mix((0.071, 0.056, 0.041, 1.0),
                         (0.141, 0.121, 0.092, 1.0), mottling, 5)

        color_out = mix(coat, heat_color, mul(heat, 0.54, 6), 7)
        color_out = mix(color_out, (0.103, 0.032, 0.008, 1.0),
                        mul(broken, 0.84, 7), 8)
        color_out = mix(color_out, (0.012, 0.011, 0.009, 1.0),
                        add(mul(soot_field, 0.71, 7), 0.13, 8), 9)

        metal_out = sub(metallic, mul(soot_field, 0.34, 8), 9)
        rough_out = add(roughness,
                        mul(sub(flake, 0.50, 5), 0.26, 6), 7)
        rough_out = add(rough_out, mul(soot_field, 0.12, 8), 9)

        bump_strength = 0.28
        bump_depth = 0.00135

    elif finish == 'glass':
        clouded = mix(color(base, 0.67), color(base, 1.08),
                      mottling, 4)
        film = add(mul(streaks, 0.54, 3), mul(lower, 0.32, 3), 4)
        film = ramp(film, 0.41, 0.77, 5)

        color_out = mix(clouded, (0.104, 0.085, 0.054, 1.0),
                        mul(film, 0.33, 6), 7)
        color_out = mix(color_out, (0.524, 0.530, 0.476, 1.0),
                        mul(salt, 0.79, 7), 8)
        metal_out = metallic
        rough_out = add(roughness, mul(fine, 0.11, 6), 7)
        rough_out = add(rough_out, mul(film, 0.09, 7), 8)

        bump_strength = 0.10
        bump_depth = 0.00038

    elif finish == 'composite':
        color_out = mix(coat, (0.223, 0.205, 0.156, 1.0),
                        mul(mul(lower, streaks, 5), 0.29, 6), 7)
        color_out = mix(color_out, (0.652, 0.668, 0.624, 1.0),
                        mul(salt, 0.85, 7), 8)
        color_out = mix(color_out, (0.028, 0.027, 0.023, 1.0),
                        mul(soot_field, 0.44, 7), 9)

        metal_out = metallic
        rough_out = add(roughness,
                        mul(sub(mottling, 0.5, 4), 0.17, 5), 6)
        bump_strength = 0.15
        bump_depth = 0.00065

    else:
        color_out = mix(color(base, 0.78), color(base, 1.15),
                        mottling, 5)
        metal_out = metallic
        rough_out = add(roughness,
                        mul(sub(fine, 0.5, 4), 0.17, 5), 6)
        bump_strength = 0.13
        bump_depth = 0.00057

    rough_out = maximum(rough_out, 0.16, 15)
    rough_out = minimum(rough_out, 0.90, 16)

    # Shallow pressed-panel hollows and roller unevenness.
    broad_height = mul(sub(cloud, 0.5, 5), 0.19, 6)
    valleys = saturate(mul(edge_dist, 9.0, 5), 6)
    broad_height = mul(broad_height, valleys, 7)

    # Sub-centimetre weld beads are represented entirely by normals.
    bead_ripple = add(0.65, mul(fine, 0.35, 5), 6)
    bead = mul(weld, bead_ripple, 7)
    bead = mul(bead, 0.78, 8)

    if finish in ('paint', 'steel', 'exhaust'):
        relief = add(mul(grain, 0.23, 7),
                     mul(fine, 0.17, 7), 8)
        relief = add(relief, mul(flake, 0.18, 7), 9)
        relief = sub(relief, mul(broken, 0.31, 8), 10)
        relief = add(relief, broad_height, 11)
        relief = add(relief, bead, 12)
        relief = add(relief, mul(salt, 0.23, 8), 13)
    else:
        relief = add(mul(grain, 0.59, 7),
                     mul(fine, 0.23, 7), 8)
        relief = add(relief, mul(broad_height, 0.45, 8), 9)

    bump = new('ShaderNodeBump', 19, 'Baked microrelief and welds')
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_depth
    feed(bump.inputs['Height'], relief)

    feed(bsdf.inputs['Base Color'], color_out)
    feed(bsdf.inputs['Metallic'], metal_out)
    feed(bsdf.inputs['Roughness'], rough_out)
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    materials.append(mat)
    return len(materials) - 1


BUFF = make_material(
    'Mast | oxidised orange-buff marine enamel',
    (0.398, 0.163, 0.045), 0.045, 0.529,
    'paint', 1.19, mast_sources
)

LAMP_BUFF = make_material(
    'Mast | chipped floodlight enamel',
    (0.372, 0.145, 0.037), 0.055, 0.548,
    'paint', 1.33, lamp_sources
)

WHITE = make_material(
    'Mast | aged warm white marine paint',
    (0.572, 0.589, 0.548), 0.035, 0.494,
    'paint', 0.87, white_sources
)

GREY = make_material(
    'Mast | worn machinery grey',
    (0.143, 0.168, 0.174), 0.095, 0.516,
    'paint', 1.07, grey_sources
)

DARK = make_material(
    'Mast | charcoal equipment enamel',
    (0.031, 0.039, 0.040), 0.115, 0.498,
    'paint', 0.94
)

GALV = make_material(
    'Mast | salt dulled galvanised steel',
    (0.213, 0.238, 0.235), 0.735, 0.445,
    'steel', 0.89
)

POLISH = make_material(
    'Mast | hand and boot worn steel',
    (0.257, 0.283, 0.279), 0.815, 0.383,
    'steel', 0.55
)

WIRE = make_material(
    'Mast | weathered standing wire',
    (0.112, 0.129, 0.128), 0.79, 0.432,
    'steel', 0.67
)

STACK = make_material(
    'Mast | heat oxidised uptake steel',
    (0.098, 0.092, 0.078), 0.56, 0.556,
    'exhaust', 1.16
)

RUBBER = make_material(
    'Mast | aged black EPDM and cable jacket',
    (0.012, 0.015, 0.016), 0.01, 0.583,
    'rubber', 0.8
)

SOOT = make_material(
    'Mast | carbon deposits inside uptakes',
    (0.0045, 0.0046, 0.0041), 0.035, 0.812,
    'rubber', 1.0
)

DOME = make_material(
    'Mast | chalked marine fibreglass',
    (0.635, 0.646, 0.597), 0.008, 0.451,
    'composite', 0.76
)

AMBER = make_material(
    'Mast | dirty sodium floodlight glazing',
    (0.342, 0.213, 0.075), 0.072, 0.307,
    'glass', 1.0
)

RED = make_material(
    'Mast | dark port navigation lens',
    (0.241, 0.010, 0.006), 0.075, 0.268,
    'glass', 0.8
)

GREEN = make_material(
    'Mast | dark starboard navigation lens',
    (0.009, 0.136, 0.064), 0.075, 0.269,
    'glass', 0.8
)

CLEAR = make_material(
    'Mast | clouded masthead glazing',
    (0.425, 0.428, 0.352), 0.068, 0.297,
    'glass', 0.8
)


# ---------------------------------------------------------------------------
# Closed fabrication geometry
# ---------------------------------------------------------------------------

def basis(axis, preferred=None):
    w = Vector(axis).normalized()

    if preferred is None:
        preferred = X if abs(w.x) < 0.89 else Y

    preferred = Vector(preferred)
    u = preferred - w * preferred.dot(w)

    if u.length_squared < 1.0e-12:
        preferred = Z if abs(w.z) < 0.89 else Y
        u = preferred - w * preferred.dot(w)

    u.normalize()
    v = w.cross(u).normalized()
    return u, v, w


def circle_section(center, u, v, radius):
    return (Vector(center), Vector(u), Vector(v), float(radius))


def polygon_section(center, u, v, outline):
    return (Vector(center), Vector(u), Vector(v), list(outline))


def submit(sections, mat, detail, low, high, circular=True,
           sides=None, ends=None, priority=1.0, smooth=True,
           weld=0, rub=0.0, dirt=0.0, group=None):

    if sides is None:
        sides = [mat] * (len(sections) - 1)
    if ends is None:
        ends = (mat, mat)

    assert len(sides) == len(sections) - 1
    assert len(sections) >= 2

    parts.append({
        'sections': sections,
        'mat': mat,
        'detail': float(detail),
        'n': int(low),
        'high': int(high),
        'circular': circular,
        'sides': list(sides),
        'ends': tuple(ends),
        'priority': float(priority),
        'smooth': bool(smooth),
        'weld': int(weld),
        'rub': float(rub),
        'dirt': float(dirt),
        'group': group,
    })


def turned(origin, axis, profile, mat, detail=0.5,
           low=8, high=18, sides=None, ends=None, priority=1.0,
           preferred=None, smooth=True, weld=0, rub=0.0,
           dirt=0.0, group=None):

    origin = Vector(origin)
    u, v, w = basis(axis, preferred)

    sections = [
        circle_section(origin + w * distance, u, v, radius)
        for distance, radius in profile
    ]

    submit(sections, mat, detail, low, high, True,
           sides, ends, priority, smooth, weld, rub, dirt, group)


def rod(a, b, radius, mat, detail=0.5, low=6, high=12,
        priority=1.0, smooth=True, weld=0, rub=0.0,
        dirt=0.0, group=None):

    a = Vector(a)
    b = Vector(b)
    axis = b - a

    if axis.length < 1.0e-6:
        return

    turned(a, axis, [(0.0, radius), (axis.length, radius)],
           mat, detail, low, high, priority=priority,
           smooth=smooth, weld=weld, rub=rub, dirt=dirt,
           group=group)


def cyl(center, radius, length, mat, axis=Z, detail=0.5,
        low=8, high=16, priority=1.0, smooth=True,
        weld=0, rub=0.0, dirt=0.0, group=None):

    center = Vector(center)
    w = Vector(axis).normalized()

    rod(center - w * (length * 0.5),
        center + w * (length * 0.5),
        radius, mat, detail, low, high, priority, smooth,
        weld, rub, dirt, group)


def hex_head(center, radius, length, axis=Z, mat=GALV,
             detail=1.0, dirt=0.30):

    cyl(center, radius, length, mat, axis, detail,
        6, 6, 1.0, False, dirt=dirt)


def rect_outline(width, height, cut=0.0):
    a = width * 0.5
    b = height * 0.5

    if cut <= 0.0:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]

    c = min(cut, a * 0.83, b * 0.83)

    return [
        (-a + c, -b), (a - c, -b),
        (a, -b + c), (a, b - c),
        (a - c, b), (-a + c, b),
        (-a, b - c), (-a, -b + c),
    ]


def beam(a, b, width, height, mat, detail=0.5,
         cut=0.0, preferred=None, weld=0, rub=0.0,
         dirt=0.0):

    a = Vector(a)
    b = Vector(b)

    if (b - a).length < 1.0e-6:
        return

    u, v, w = basis(b - a, preferred)
    outline = rect_outline(width, height, cut)

    sections = [
        polygon_section(a, u, v, outline),
        polygon_section(b, u, v, outline),
    ]

    n = len(outline)

    submit(sections, mat, detail, n, n, False,
           smooth=False, weld=weld, rub=rub, dirt=dirt)


def box(center, size, mat, detail=0.5, cut=0.0,
        weld=0, rub=0.0, dirt=0.0):

    c = Vector(center)
    sx, sy, sz = size

    beam(c - Z * (sz * 0.5), c + Z * (sz * 0.5),
         sx, sy, mat, detail, cut, X,
         weld, rub, dirt)


def face_box(center, width, depth, height, mat,
             detail=0.5, cut=0.0, direction=-Y,
             weld=0, rub=0.0, dirt=0.0):

    c = Vector(center)
    w = Vector(direction).normalized()

    beam(c - w * (depth * 0.5),
         c + w * (depth * 0.5),
         width, height, mat, detail, cut, X,
         weld, rub, dirt)


def tapered_box(a, b, width_a, height_a, width_b, height_b,
                mat, detail=0.5, cut=0.0, preferred=None,
                weld=0, dirt=0.0):

    a = Vector(a)
    b = Vector(b)
    u, v, w = basis(b - a, preferred)

    oa = rect_outline(width_a, height_a, cut)
    ob = rect_outline(width_b, height_b, cut)
    n = len(oa)

    submit([
        polygon_section(a, u, v, oa),
        polygon_section(b, u, v, ob),
    ], mat, detail, n, n, False,
        smooth=False, weld=weld, dirt=dirt)


def rolled_box(center, width, depth, height, mat,
               detail=0.5, cut=0.025, bevel=0.009,
               axis=-Y, dirt=0.0):

    c = Vector(center)
    u, v, w = basis(axis, X)

    b = min(bevel, depth * 0.22, width * 0.12, height * 0.12)
    h = depth * 0.5

    sections = []
    for d, inset in (
        (-h, b), (-h + b, 0.0),
        (h - b, 0.0), (h, b)
    ):
        outline = rect_outline(
            width - 2.0 * inset,
            height - 2.0 * inset,
            max(0.002, cut - inset * 0.42)
        )
        sections.append(polygon_section(c + w * d, u, v, outline))

    submit(sections, mat, detail, 8, 8, False,
           smooth=False, dirt=dirt)


def gusset(origin, along, up, length, height, thickness,
           mat, detail=0.5, dirt=0.30):

    origin = Vector(origin)
    u = Vector(along).normalized()
    v = Vector(up).normalized()
    w = u.cross(v).normalized()

    poly = [(0.0, 0.0), (length, 0.0), (0.0, height)]

    submit([
        polygon_section(origin - w * thickness * 0.5, u, v, poly),
        polygon_section(origin + w * thickness * 0.5, u, v, poly),
    ], mat, detail, 3, 3, False,
        smooth=False, weld=3, dirt=dirt)


def cable(points, radius, mat=RUBBER, detail=0.5,
          low=5, high=8, priority=0.75):

    pts = [Vector(p) for p in points]
    sections = []
    previous = None

    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - p).normalized()
        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()
        else:
            tangent = (
                (p - pts[i - 1]).normalized() +
                (pts[i + 1] - p).normalized()
            ).normalized()

        u, v, w = basis(tangent, previous)
        previous = u
        sections.append(circle_section(p, u, v, radius))

    submit(sections, mat, detail, low, high, True,
           priority=priority, smooth=True)


def foot_plate(x, y, z, sx, sy, mat=GREY,
               detail=1.0, bolts=True, bolt_radius=0.018):

    box((x, y, z + 0.019), (sx, sy, 0.038),
        mat, detail, 0.022, weld=1, dirt=0.69)

    if bolts:
        for ix in (-1, 1):
            for iy in (-1, 1):
                hex_head((
                    x + ix * (sx * 0.5 - 0.038),
                    y + iy * (sy * 0.5 - 0.038),
                    z + 0.046
                ), bolt_radius, 0.021, Z, GALV, detail, 0.63)


# ---------------------------------------------------------------------------
# Main mast and welded cross trees
# ---------------------------------------------------------------------------

mast_y = -5.20
spine_y = -5.247

foot_plate(0.0, spine_y, 5.976, 0.365, 0.308, BUFF)

tapered_box(
    (0.0, spine_y, 5.995),
    (0.0, spine_y, 8.852),
    0.195, 0.153, 0.141, 0.131,
    BUFF, 1.0, 0.016, X, weld=3, dirt=0.12
)

for sign in (-1, 1):
    gusset((sign * 0.076, spine_y, 6.005),
           X * sign, Z, 0.085, 0.218, 0.054,
           BUFF, 1.0, 0.72)

turned(
    (0.0, mast_y, 8.65), Z,
    [(0.0, 0.079), (0.112, 0.079),
     (0.16, 0.065), (0.866, 0.051)],
    BUFF, 0.30, 8, 17, priority=1.27, weld=1
)

cyl((0.0, mast_y, 8.826), 0.087, 0.066,
    GALV, Z, 0.50, 8, 15, dirt=0.30)

cyl((0.0, mast_y, 9.376), 0.102, 0.066,
    BUFF, Z, 0.25, 8, 16, weld=3, dirt=0.26)

spreader_levels = (6.43, 7.37, 8.37)

for index, level in enumerate(spreader_levels):
    top = level + 0.224
    d = 0.5 if index < 2 else 0.3

    beam((-1.40, mast_y, top),
         (1.40, mast_y, top),
         0.070, 0.090, BUFF, d, 0.010,
         Y, weld=3, dirt=0.13)

    for sign in (-1, 1):
        beam((sign * 0.062, mast_y, level - 0.245),
             (sign * 1.188, mast_y, top - 0.022),
             0.049, 0.057, BUFF, d,
             0.0, Y, weld=3, dirt=0.21)

        box((sign * 1.104, mast_y, top + 0.043),
            (0.171, 0.087, 0.022), GALV, d,
            weld=1, dirt=0.31)

        gusset((sign * 0.069, mast_y, top - 0.025),
               sign * X, -Z, 0.164, 0.139,
               0.044, BUFF, d, 0.40)

    box((0.0, mast_y - 0.025, top - 0.028),
        (0.235, 0.102, 0.173), BUFF, d,
        0.012, weld=3, dirt=0.37)


# ---------------------------------------------------------------------------
# Ladder, standoffs and worn climbing surfaces
# ---------------------------------------------------------------------------

ladder_x = (-0.21, 0.21)
rung_heights = (
    6.12, 6.44, 6.76, 7.08, 7.40,
    7.71, 8.03, 8.35, 8.67
)

for x in ladder_x:
    cyl((x, -5.09, 7.39), 0.021, 2.90,
        GALV, Z, 1.0, 8, 16, 1.55,
        rub=0.32, dirt=0.08, group='ladder_rails')

    cyl((x, -5.09, 5.998), 0.037, 0.094,
        GALV, Z, 1.0, 7, 12,
        weld=1, dirt=0.72)

    cyl((x, -5.09, 8.818), 0.024, 0.042,
        POLISH, Z, 0.5, 6, 11, rub=0.38)

    for level in spreader_levels:
        z = level + 0.217
        beam((x, -5.210, z), (x, -5.083, z),
             0.039, 0.051, GALV, 1.0, 0.0,
             X, weld=3, dirt=0.37)

for i, z in enumerate(rung_heights):
    rod((-0.230, -5.09, z), (0.230, -5.09, z),
        0.020, POLISH, 1.0, 7, 14, 1.70,
        weld=3, rub=random.uniform(0.62, 0.87),
        group='ladder_rungs')

    for x in ladder_x:
        cyl((x, -5.09, z), 0.0255, 0.034,
            GALV, X, 1.0, 5, 9, 0.86,
            weld=3, dirt=0.38)


# ---------------------------------------------------------------------------
# Radar scanners and welded cantilever platforms
# ---------------------------------------------------------------------------

def scanner(cx, cy, blade_z, length, depth, blade_height,
            deck_z, upper=False):

    d = 0.28 if upper else 0.5
    deck_w = 0.705 if upper else 0.844
    deck_l = 0.544 if upper else 0.676
    plate_mat = BUFF if upper else GREY

    box((cx, cy, deck_z), (deck_w, deck_l, 0.054),
        plate_mat, d, 0.045, weld=1, dirt=0.35)

    for sign in (-1, 1):
        x = cx + sign * (deck_w * 0.5 - 0.047)

        box((x, cy, deck_z - 0.048),
            (0.045, deck_l - 0.024, 0.071),
            plate_mat, d, weld=2, dirt=0.41)

    start_z = deck_z + 0.019
    gear_top = blade_z - blade_height * 0.5 - 0.065
    gear_h = gear_top - start_z
    gear_w = 0.376 if upper else 0.444
    gear_d = 0.312 if upper else 0.360

    box((cx, cy, start_z + gear_h * 0.5),
        (gear_w, gear_d, gear_h), WHITE, d,
        0.042, dirt=0.14)

    box((cx, cy, start_z + 0.013),
        (gear_w + 0.072, gear_d + 0.067, 0.037),
        GALV, d, 0.032, dirt=0.54)

    for ix in (-1, 1):
        for iy in (-1, 1):
            hex_head((
                cx + ix * (gear_w * 0.5 + 0.009),
                cy + iy * (gear_d * 0.5 + 0.007),
                start_z + 0.039
            ), 0.014, 0.018, Z, GALV, d, 0.55)

    turned(
        (cx, cy, gear_top - 0.018), Z,
        [(0.0, 0.159), (0.034, 0.159),
         (0.040, 0.126), (0.086, 0.126),
         (0.095, 0.151), (0.116, 0.151)],
        WHITE, d, 8, 18,
        sides=[GALV, GALV, DARK, WHITE, WHITE],
        priority=1.30, dirt=0.27
    )

    half = length * 0.5
    segment_length = half - 0.002

    for sign in (-1, 1):
        center_x = cx + sign * half * 0.5

        rolled_box(
            (center_x, cy, blade_z),
            segment_length, depth, blade_height,
            WHITE, d,
            0.031 if not upper else 0.024,
            0.009 if not upper else 0.007,
            -Y, 0.075
        )

        strip_w = segment_length - (0.111 if not upper else 0.087)

        face_box(
            (center_x + 0.010,
             cy - depth * 0.5 - 0.013,
             blade_z),
            strip_w, 0.030,
            0.050 if not upper else 0.039,
            DOME, d, 0.009
        )

    face_box(
        (cx, cy + 0.006, blade_z - 0.013),
        0.116, depth + 0.008, blade_height - 0.009,
        WHITE, d, 0.018, dirt=0.17
    )

    box(
        (cx, cy + gear_d * 0.5 + 0.012,
         start_z + gear_h * 0.46),
        (0.156, 0.055, max(0.070, gear_h * 0.62)),
        GREY, d, 0.012, dirt=0.31
    )

    cable([
        (cx + 0.055, cy + gear_d * 0.5 + 0.020,
         start_z + gear_h * 0.33),
        (cx + 0.055, cy + gear_d * 0.5 + 0.057,
         start_z + gear_h * 0.24),
        (cx + 0.055, cy + gear_d * 0.5 + 0.075,
         deck_z + 0.020),
        (cx + 0.055, cy + gear_d * 0.5 + 0.086,
         deck_z - 0.024),
    ], 0.013, RUBBER, d)


radar_specs = [
    (-0.45, -6.97, 7.37, 2.35, 0.25, 0.24, 6.875, False),
    (0.0, -6.205, 9.045, 1.78, 0.217, 0.202, 8.614, True),
]

for spec in radar_specs:
    scanner(*spec)

for sign in (-1, 1):
    beam((sign * 0.063, -5.288, 6.824),
         (-0.45 + sign * 0.315, -7.225, 6.824),
         0.065, 0.091, BUFF, 0.5, 0.0,
         X, weld=3, dirt=0.27)

    beam((sign * 0.059, -5.284, 6.185),
         (-0.45 + sign * 0.308, -6.917, 6.812),
         0.054, 0.067, BUFF, 0.5, 0.0,
         X, weld=3, dirt=0.26)

    beam((sign * 0.058, -5.273, 8.559),
         (sign * 0.257, -6.408, 8.562),
         0.052, 0.076, BUFF, 0.3, 0.0,
         X, weld=3, dirt=0.21)

    beam((sign * 0.060, -5.272, 8.160),
         (sign * 0.249, -6.210, 8.554),
         0.047, 0.058, BUFF, 0.3, 0.0,
         X, weld=3, dirt=0.20)


# ---------------------------------------------------------------------------
# Whip aerials, navigation lanterns and horn
# ---------------------------------------------------------------------------

def whip(x, y, bottom, top, roof_mount=False):

    if roof_mount:
        cyl((x, y, bottom + 0.024), 0.068, 0.048,
            GREY, Z, 1.0, 8, 15, weld=1, dirt=0.73)

        turned(
            (x, y, bottom + 0.025), Z,
            [(0.0, 0.045), (0.105, 0.045),
             (0.131, 0.036), (1.304, 0.036),
             (1.325, 0.043), (1.35, 0.043)],
            WHITE, 1.0, 7, 14,
            sides=[GALV, GALV, WHITE, WHITE, GALV],
            priority=1.24, dirt=0.16
        )

        root = bottom + 1.323
        radius = 0.015

    else:
        root = bottom
        radius = 0.018

    cyl((x, y, root + 0.045), 0.031, 0.113,
        DARK, Z, 0.5, 6, 11, dirt=0.31)

    turned(
        (x, y, root + 0.067), Z,
        [(0.0, radius * 1.20),
         (0.106, radius),
         (top - root - 0.067, radius * 0.48)],
        DOME, 0.3, 5, 10, priority=0.92
    )

    cyl((x, y, root + 0.103), 0.023, 0.046,
        GALV, Z, 0.5, 6, 10, dirt=0.26)


for x in (-2.23, 2.23):
    whip(x, -8.31, 5.945, 8.80, True)

for x in (-1.09, 1.09):
    whip(x, mast_y, 8.61, 10.05, False)


def nav_light(x, y, z, radius, height, lens, detail):

    origin = Vector((x, y, z))

    turned(
        origin, Z,
        [(0.0, radius * 0.94),
         (height * 0.17, radius * 0.94),
         (height * 0.22, radius * 0.81),
         (height * 0.72, radius * 0.81),
         (height * 0.77, radius),
         (height * 0.89, radius),
         (height, radius * 0.69)],
        DARK, detail, 8, 19,
        sides=[DARK, GALV, lens, GALV, DARK, DARK],
        priority=1.31, dirt=0.24
    )

    for angle in (0.25 * PI, 0.92 * PI, 1.59 * PI):
        offset = Vector((math.cos(angle), math.sin(angle), 0.0))
        offset *= radius * 0.835

        rod(origin + offset + Z * (height * 0.15),
            origin + offset + Z * (height * 0.83),
            0.008, GALV, detail, 4, 6, 0.54,
            dirt=0.27)


nav_light(0.0, mast_y, 9.495, 0.100, 0.190, CLEAR, 0.25)

for sign in (-1, 1):
    x = sign * 1.304

    box((x, mast_y, 7.646),
        (0.177, 0.152, 0.027),
        BUFF, 0.5, weld=1, dirt=0.43)

    nav_light(x, mast_y, 7.653, 0.077, 0.173,
              GREEN if sign < 0 else RED, 0.5)

    box((x - sign * 0.082, mast_y + 0.010, 7.742),
        (0.018, 0.166, 0.198),
        DARK, 0.5, weld=1, dirt=0.32)


def horn():

    origin = Vector((0.660, -5.192, 6.835))

    profile = [
        (0.000, 0.071), (0.081, 0.071),
        (0.108, 0.044), (0.210, 0.046),
        (0.338, 0.070), (0.460, 0.126),
        (0.476, 0.137), (0.499, 0.137),
        (0.499, 0.117), (0.464, 0.108),
        (0.348, 0.057), (0.224, 0.033),
    ]

    turned(
        origin, -Y, profile,
        WHITE, 0.5, 9, 21,
        sides=[GREY, GALV, WHITE, WHITE, WHITE, WHITE,
               GALV, GALV, DARK, DARK, SOOT],
        ends=(GREY, SOOT),
        priority=1.47, dirt=0.24
    )

    box((0.660, -5.235, 6.734),
        (0.110, 0.112, 0.168),
        GALV, 0.5, 0.012, weld=1, dirt=0.48)


horn()


# ---------------------------------------------------------------------------
# Satellite terminal
# ---------------------------------------------------------------------------

sat_x = -0.55
sat_y = -3.12

cyl((sat_x, sat_y, 5.936), 0.172, 0.052,
    GREY, Z, 1.0, 10, 21, 1.40,
    weld=1, dirt=0.71)

turned(
    (sat_x, sat_y, 5.925), Z,
    [(0.0, 0.115), (0.062, 0.115),
     (0.108, 0.092), (0.566, 0.092),
     (0.609, 0.115), (0.657, 0.115)],
    WHITE, 1.0, 9, 19,
    sides=[GALV, WHITE, WHITE, WHITE, GALV],
    priority=1.45, dirt=0.22
)

for angle in (0.0, PI * 0.5, PI, PI * 1.5):
    hex_head((
        sat_x + 0.143 * math.cos(angle),
        sat_y + 0.143 * math.sin(angle),
        5.971
    ), 0.016, 0.021, dirt=0.66)

radome_profile = [
    (0.000, 0.408),
    (0.012, 0.466),
    (0.037, 0.475),
    (0.058, 0.457),
    (0.302, 0.457),
    (0.321, 0.475),
    (0.349, 0.475),
    (0.367, 0.460),
    (0.462, 0.450),
    (0.558, 0.418),
    (0.648, 0.361),
    (0.719, 0.285),
    (0.767, 0.197),
    (0.791, 0.107),
    (0.800, 0.039),
]

turned(
    (sat_x, sat_y, 6.540), Z,
    radome_profile, DOME, 1.0, 16, 36,
    sides=[WHITE, WHITE, WHITE, DOME,
           WHITE, WHITE, DOME, DOME,
           DOME, DOME, DOME, DOME, DOME, DOME],
    ends=(GREY, DOME), priority=2.68,
    dirt=0.12
)

# Through-fasteners on the actual flange circumference.
for i in range(8):
    angle = TAU * (i + 0.5) / 8.0
    radial = Vector((math.cos(angle), math.sin(angle), 0.0))
    center = Vector((sat_x, sat_y, 6.875)) + radial * 0.475

    hex_head(center, 0.013, 0.023,
             radial, GALV, 1.0, 0.37)


# ---------------------------------------------------------------------------
# Horizontal roof canisters, saddle feet and galvanized straps
# ---------------------------------------------------------------------------

canisters = [
    (1.78, -8.32, 6.40, (-7.90, -8.74)),
    (-2.22, -3.54, 6.40, (-3.12, -3.96)),
]

for ci, (cx, cy, cz, strap_y) in enumerate(canisters):

    group = 'canister_' + str(ci)

    turned(
        (cx, cy - 0.65, cz), Y,
        [(0.000, 0.245), (0.018, 0.278),
         (0.060, 0.308), (0.105, 0.315),
         (1.195, 0.315), (1.240, 0.308),
         (1.282, 0.278), (1.300, 0.245)],
        WHITE, 1.0, 14, 28,
        priority=2.28, dirt=0.16, group=group
    )

    for sy in strap_y:
        turned(
            (cx, sy - 0.030, cz), Y,
            [(0.000, 0.323), (0.012, 0.340),
             (0.048, 0.340), (0.060, 0.323)],
            GALV, 1.0, 14, 28,
            sides=[GALV, GREY, GALV],
            priority=2.28, dirt=0.46, group=group
        )

        box((cx, sy, 6.070), (0.780, 0.150, 0.150),
            GREY, 1.0, 0.019, weld=1, dirt=0.69)

        for sign in (-1, 1):
            x = cx + sign * 0.292

            beam((x, sy, 6.092),
                 (cx + sign * 0.320, sy, 6.315),
                 0.046, 0.061, GALV, 1.0,
                 0.0, Y, weld=3, dirt=0.57)

            hex_head((cx + sign * 0.353, sy, 6.155),
                     0.017, 0.023, Z, GALV, 1.0, 0.66)

    for sign in (-1, 1):
        box((cx + sign * 0.311, cy, cz + 0.005),
            (0.025, 1.135, 0.032), WHITE, 1.0,
            dirt=0.16)

    for sy in strap_y:
        for sign in (-1, 1):
            box((cx + sign * 0.334, sy, cz - 0.025),
                (0.030, 0.081, 0.095), GALV, 1.0,
                weld=1, dirt=0.48)


# ---------------------------------------------------------------------------
# Twin exhaust uptakes with swept elbows and recessed sooty throats
# ---------------------------------------------------------------------------

def exhaust(x, y, index):

    r = 0.215
    bend = 0.300
    z_start = 7.755
    sections = []
    group = 'uptake_' + str(index)

    def section(cy, cz, angle, radius):
        v = Vector((0.0, math.cos(angle), -math.sin(angle)))
        sections.append(circle_section((x, cy, cz), X, v, radius))

    section(y, 5.977, 0.0, 0.207)
    section(y, 6.048, 0.0, r)
    section(y, z_start, 0.0, r)

    for i in range(1, 6):
        angle = 0.5 * PI * i / 5.0
        section(
            y + bend * (1.0 - math.cos(angle)),
            z_start + bend * math.sin(angle),
            angle, r
        )

    outlet_z = z_start + bend

    section(y + 0.461, outlet_z, PI * 0.5, r)
    section(y + 0.488, outlet_z, PI * 0.5, 0.218)
    section(y + 0.488, outlet_z, PI * 0.5, 0.190)
    section(y + 0.445, outlet_z, PI * 0.5, 0.187)
    section(y + 0.303, outlet_z, PI * 0.5, 0.187)

    # The inside continues around the bend. The terminal cap is deep
    # inside the pipe and faces the mouth of the exhaust.
    for i in (3, 2, 1, 0):
        angle = 0.5 * PI * i / 4.0
        section(
            y + bend * (1.0 - math.cos(angle)),
            z_start + bend * math.sin(angle),
            angle, 0.187
        )

    section(y, 7.595, 0.0, 0.187)

    shell_sides = (
        [STACK] * 8 +
        [GALV, STACK] +
        [SOOT] * (len(sections) - 11)
    )

    submit(
        sections, STACK, 0.5, 12, 25, True,
        sides=shell_sides, ends=(STACK, SOOT),
        priority=2.23, smooth=True,
        weld=1, dirt=0.25, group=group
    )

    for z in (6.19, 6.76, 7.36):
        d = 1.0 if z < 7.0 else 0.5

        cyl((x, y, z), 0.225, 0.080,
            GALV, Z, d, 12, 25, 2.23,
            dirt=0.44, group=group)

        box((x - 0.215, y, z),
            (0.050, 0.105, 0.067),
            STACK, d, weld=3, dirt=0.60)

        hex_head((x - 0.237, y, z), 0.022, 0.039,
                 X, GALV, d, 0.54)


for index, y in enumerate((-2.20, -2.94)):
    exhaust(1.80, y, index)


# ---------------------------------------------------------------------------
# Foremast on the foredeck, which carries the floodlight gantry below
# ---------------------------------------------------------------------------

foremast_x, foremast_y, foredeck_z = 0.72, -28.0, 2.38

foot_plate(foremast_x, foremast_y, foredeck_z, 0.46, 0.46, BUFF, 0.8,
           bolt_radius=0.020)
# Heavy lower tube, welded reducer, lighter topmast and domed cap.
turned((foremast_x, foremast_y, foredeck_z + 0.030), Z,
       [(0.0, 0.115), (3.62, 0.115), (3.74, 0.086), (6.02, 0.086),
        (6.07, 0.070), (6.09, 0.012)],
       BUFF, 0.6, 14, 20, priority=1.6, weld=3, rub=0.25, dirt=0.45)
for z in (3.62, 5.00):
    cyl((foremast_x, foremast_y, foredeck_z + z), 0.124, 0.050,
        BUFF, Z, 0.5, 12, 18, weld=3, dirt=0.40)
for direction in (X, -X, Y, -Y):
    gusset(Vector((foremast_x, foremast_y, foredeck_z + 0.036)) +
           direction * 0.108, direction, Z, 0.105, 0.30, 0.016,
           BUFF, 0.7, 0.60)
# Two raked tube legs to port, clear of the windlass and its chains.
for leg_y in (-29.30, -26.70):
    side = Vector((0.80, leg_y - foremast_y, 0.0)).normalized()
    foot_plate(foremast_x + 0.80, leg_y, foredeck_z, 0.24, 0.24, BUFF, 0.7,
               bolt_radius=0.014)
    rod((foremast_x + 0.80, leg_y, foredeck_z + 0.030),
        Vector((foremast_x, foremast_y, 5.80)) + side * 0.095,
        0.045, BUFF, 0.5, 8, 12, weld=3, dirt=0.45)
# Climbing rungs up the after side, bent-bar steps welded to the tube.
for k in range(15):
    z = foredeck_z + 0.42 + k * 0.29
    radius = 0.115 if z < 5.98 else 0.088
    y = foremast_y + radius + 0.110
    for side in (-1, 1):
        rod((foremast_x + side * 0.055, foremast_y + radius * 0.80, z),
            (foremast_x + side * 0.150, y, z),
            0.0100, GALV, 0.6, 5, 7, weld=2, rub=0.30)
    rod((foremast_x - 0.156, y, z), (foremast_x + 0.156, y, z),
        0.0110, GALV, 0.6, 6, 8, rub=0.75)
# Lamp cable down the forward side to a deck gland.
cable([(foremast_x + 0.03, foremast_y - 0.106, 6.30),
       (foremast_x + 0.03, foremast_y - 0.134, 5.90),
       (foremast_x + 0.03, foremast_y - 0.134, 2.62),
       (foremast_x + 0.03, foremast_y - 0.200, 2.50),
       (foremast_x + 0.03, foremast_y - 0.260, 2.39)], 0.011)
for k in range(5):
    box((foremast_x + 0.03, foremast_y - 0.126, 2.80 + k * 0.72),
        (0.052, 0.036, 0.022), GALV, 0.5)

# ---------------------------------------------------------------------------
# Aft floodlight gantry and lamp assemblies
# ---------------------------------------------------------------------------

aft_x = 0.72
aft_y = -28.0

for z, h in ((6.35, 0.10), (7.98, 0.11)):
    box((aft_x, aft_y, z),
        (1.38, 0.19, h), BUFF,
        0.3, 0.015, weld=3, dirt=0.27)

for x in (0.078, 1.362):

    beam((x, aft_y, 6.307), (x, aft_y, 7.993),
         0.095, 0.124, BUFF, 0.3, 0.013,
         X, weld=3, dirt=0.23)

    for z in (6.363, 7.935):
        direction = X if x < aft_x else -X
        up_direction = Z if z < 7.0 else -Z

        gusset((x, aft_y, z), direction, up_direction,
               0.167, 0.174, 0.065, BUFF, 0.3, 0.45)

    box((x, aft_y, 6.315),
        (0.135, 0.188, 0.046),
        GREY, 0.3, weld=1, dirt=0.73)

    for z in (6.21, 7.41):
        outer = -0.14 if x < aft_x else 1.58

        box(((outer + x) * 0.5, -28.005, z),
            (abs(outer - x) + 0.100, 0.084, 0.068),
            BUFF, 0.3, weld=3, dirt=0.43)

        if z < 7.0:
            beam((x, aft_y, 6.354),
                 (outer, aft_y, 6.228),
                 0.047, 0.060, BUFF, 0.3,
                 0.0, Y, weld=3, dirt=0.53)


def floodlight(x, y, z):

    d = 0.30

    tapered_box(
        (x, y - 0.130, z), (x, y + 0.068, z),
        0.328, 0.146, 0.444, 0.188,
        GREY, d, 0.022, X, dirt=0.36
    )

    face_box((x, y + 0.090, z),
             0.450, 0.063, 0.190,
             LAMP_BUFF, d, 0.021, Y, dirt=0.38)

    face_box((x, y + 0.122, z),
             0.391, 0.021, 0.141,
             RUBBER, d, 0.016, Y, dirt=0.58)

    face_box((x, y + 0.140, z),
             0.360, 0.050, 0.110,
             AMBER, d, 0.015, Y, dirt=0.30)

    box((x, y + 0.125, z + 0.092),
        (0.443, 0.104, 0.019),
        GREY, d, weld=1, dirt=0.33)

    for sign in (-1, 1):
        tx = x + sign * 0.205

        box((tx, y - 0.057, z - 0.008),
            (0.035, 0.154, 0.107),
            GALV, d, dirt=0.49)

        hex_head((x + sign * 0.226, y - 0.032, z),
                 0.025, 0.029, X, GALV, d, 0.56)

    box((x, y - 0.112, z - 0.029),
        (0.222, 0.062, 0.082),
        DARK, d, dirt=0.47)


lamp_positions = [
    (1.58, -27.89, 6.21),
    (1.58, -27.89, 7.41),
    (-0.14, -27.89, 6.21),
    (-0.14, -27.89, 7.41),
]

for position in lamp_positions:
    floodlight(*position)


# ---------------------------------------------------------------------------
# Wire stays, welded eyes, pins and open-frame turnbuckles
# ---------------------------------------------------------------------------

def tension_gear(anchor, target, start_distance, length,
                 scale=1.0, detail=0.5):

    a = Vector(anchor)
    b = Vector(target)
    u, v, w = basis(b - a, X)
    p = a + w * start_distance
    q = p + w * length
    r = scale

    rod(a, p + w * 0.044,
        0.0125 * r, GALV, detail, 5, 9, 1.05,
        rub=0.31, dirt=0.30)

    rod(q - w * 0.043, q + w * 0.093,
        0.0125 * r, GALV, detail, 5, 9, 1.05,
        rub=0.27, dirt=0.29)

    for end, sign in ((p, 1.0), (q, -1.0)):
        cyl(end, 0.032 * r, 0.050 * r,
            GALV, w, detail, 6, 11, 1.10,
            dirt=0.46)

        hex_head(end - w * sign * (0.038 * r),
                 0.023 * r, 0.024 * r, w,
                 GALV, detail, 0.41)

    for sign in (-1, 1):
        offset = u * (sign * 0.024 * r)

        beam(p + offset, q + offset,
             0.015 * r, 0.021 * r,
             GALV, detail, 0.0, u,
             weld=3, dirt=0.36)

    turned(
        q + w * 0.068, w,
        [(0.0, 0.018 * r),
         (0.065 * r, 0.018 * r),
         (0.091 * r, 0.010 * r)],
        GALV, detail, 5, 10,
        priority=1.02, rub=0.21, dirt=0.28
    )

    return q + w * (0.139 * r)


short_stays = [
    ((-2.800, -7.940, 5.990), (-0.036, -5.225, 9.392)),
    ((-2.760, -3.300, 5.990), (-0.040, -5.178, 9.392)),
    ((2.220, -6.750, 5.990), (0.043, -5.213, 9.392)),
]

for i, (bottom, top) in enumerate(short_stays):

    a = Vector(bottom)
    b = Vector(top)
    direction = (b - a).normalized()

    box((a.x, a.y, 5.995),
        (0.103, 0.121, 0.030),
        GREY, 1.0, 0.014, weld=1, dirt=0.75)

    lug_top = a + direction * 0.112

    beam(a + Z * 0.009, lug_top,
         0.044, 0.052, GALV, 1.0,
         0.0, X, weld=1, dirt=0.61)

    pin_axis = direction.cross(Z).normalized()

    cyl(lug_top, 0.024, 0.085,
        GALV, pin_axis, 1.0, 6, 11,
        rub=0.45, dirt=0.45)

    hex_head(lug_top + pin_axis * 0.041,
             0.020, 0.021, pin_axis,
             GALV, 1.0, 0.52)

    tail = tension_gear(lug_top, b,
                        0.092 + i * 0.018,
                        0.246, 1.0, 1.0)

    rod(tail, b, 0.0095, WIRE,
        0.5, 5, 9, 0.98)

    rod(b - direction * 0.106,
        b + direction * 0.025,
        0.0155, GALV, 0.3, 5, 10,
        rub=0.34, dirt=0.31)


# The terminal ears are carried on the tops of the two lamp brackets.
# This leaves the front glazing unobstructed by the long wires.
long_stays = [
    ((-0.230, -27.855, 7.522), (-1.170, -5.20, 8.68)),
    ((1.710, -27.855, 7.522), (1.150, -5.20, 8.68)),
]

for i, (aft, forward) in enumerate(long_stays):

    a = Vector(aft)
    b = Vector(forward)
    sign = -1 if i == 0 else 1

    beam((a.x, -28.010, 7.429),
         (a.x, -27.859, 7.522),
         0.055, 0.050, GALV, 0.3,
         0.0, X, weld=1, dirt=0.48)

    cyl(a, 0.028, 0.092,
        GALV, X, 0.3, 6, 11,
        rub=0.36, dirt=0.40)

    box((b.x, b.y, 8.634),
        (0.069, 0.068, 0.119),
        GALV, 0.3, weld=1, dirt=0.39)

    cyl(b, 0.024, 0.077,
        GALV, X, 0.3, 6, 11,
        rub=0.42, dirt=0.37)

    tail = tension_gear(a, b, 0.145, 0.335, 1.11, 0.3)
    direction = (b - tail).normalized()
    end = b - direction * 0.095

    points = []
    for j in range(9):
        t = j / 8.0
        p = tail.lerp(end, t)
        p.z -= (0.079 + i * 0.018) * 4.0 * t * (1.0 - t)
        p.x += (0.012 if i == 0 else -0.009) * math.sin(PI * t)
        points.append(p)

    cable(points, 0.010, WIRE, 0.20, 4, 8, 0.93)

    rod(end - direction * 0.020,
        b + direction * 0.015,
        0.017, GALV, 0.3, 5, 10,
        rub=0.36, dirt=0.29)


# ---------------------------------------------------------------------------
# Cable harnesses, split clips, glands and junction enclosure
# ---------------------------------------------------------------------------

for i, x in enumerate((-0.056, -0.020)):
    cable([
        (x, -5.303, 5.991),
        (x, -5.329, 6.090),
        (x, -5.333, 6.460),
        (x, -5.326, 7.185),
        (x, -5.324, 7.880),
        (x, -5.320, 8.455),
        (x, -5.299, 8.635),
        (x, -5.255, 8.748),
    ], 0.013 if i == 0 else 0.010,
        RUBBER, 1.0, 5, 9, 1.12)

clip_heights = (
    6.185, 6.570, 6.985, 7.440,
    7.865, 8.291, 8.536
)

for index, z in enumerate(clip_heights):
    clip_y = -5.327 + 0.007 * ((z - 6.185) / 2.351)

    box((-0.039, clip_y, z),
        (0.104, 0.057, 0.024),
        GALV, 1.0, dirt=0.52)

    hex_head((0.002, clip_y - 0.030, z),
             0.0105, 0.013, -Y,
             GALV, 1.0, 0.56)


box((0.086, -5.325, 6.292),
    (0.157, 0.113, 0.226),
    GREY, 1.0, 0.017, dirt=0.38)

face_box((0.086, -5.386, 6.292),
         0.145, 0.026, 0.204,
         GREY, 1.0, 0.016, dirt=0.31)

for ix in (-1, 1):
    for iz in (-1, 1):
        hex_head((
            0.086 + ix * 0.051,
            -5.402,
            6.292 + iz * 0.078
        ), 0.0105, 0.015, -Y, GALV, 1.0, 0.49)

for x in (0.050, 0.111):
    cyl((x, -5.328, 6.168), 0.021, 0.052,
        DARK, Z, 1.0, 6, 10, dirt=0.51)

    cable([
        (x, -5.328, 6.166),
        (x, -5.331, 6.119),
        (x - 0.024, -5.333, 6.085),
        (-0.020, -5.329, 6.074),
    ], 0.009, RUBBER, 1.0, 4, 7, 0.84)


# The lower scanner feeder follows the port cantilever and is clamped
# directly against the underside of its supporting steel.
lower_supply = [
    (-0.058, -5.320, 6.740),
    (-0.086, -5.401, 6.778),
    (-0.174, -5.747, 6.789),
    (-0.285, -6.181, 6.788),
    (-0.390, -6.642, 6.789),
    (-0.395, -6.805, 6.819),
    (-0.395, -6.805, 6.882),
]

cable(lower_supply, 0.016, RUBBER, 0.5, 5, 9, 0.98)


def interpolate_at_y(points, y):

    for first, second in zip(points[:-1], points[1:]):
        a = Vector(first)
        b = Vector(second)

        if min(a.y, b.y) <= y <= max(a.y, b.y):
            if abs(b.y - a.y) < 1.0e-8:
                continue
            return a.lerp(b, (y - a.y) / (b.y - a.y))

    return Vector(points[-1])


for t in (0.22, 0.48, 0.72):
    runner = Vector((-0.063, -5.288, 6.824)).lerp(
        Vector((-0.765, -7.225, 6.824)), t
    )

    lead = interpolate_at_y(lower_supply, runner.y)

    beam((runner.x, runner.y, 6.799),
         (lead.x, lead.y, lead.z - 0.003),
         0.036, 0.035, GALV, 0.5,
         0.0, Y, dirt=0.42)


upper_supply = [
    (-0.040, -5.319, 8.425),
    (-0.052, -5.395, 8.497),
    (-0.080, -5.655, 8.519),
    (-0.111, -5.910, 8.521),
    (-0.111, -6.036, 8.551),
    (-0.094, -6.073, 8.615),
]

cable(upper_supply, 0.0125, RUBBER, 0.3, 5, 8)

for t in (0.31, 0.56):
    runner = Vector((-0.058, -5.273, 8.559)).lerp(
        Vector((-0.257, -6.408, 8.562)), t
    )

    lead = interpolate_at_y(upper_supply, runner.y)

    beam((runner.x, runner.y, 8.538),
         (lead.x, lead.y, lead.z),
         0.026, 0.028, GALV, 0.3,
         0.0, Y, dirt=0.39)


cable([
    (-0.465, -3.120, 5.917),
    (-0.438, -3.120, 6.015),
    (-0.438, -3.120, 6.423),
    (-0.423, -3.120, 6.493),
    (-0.388, -3.120, 6.563),
], 0.015, RUBBER, 1.0, 5, 10, 1.08)

for z in (6.109, 6.397):
    box((-0.446, -3.120, z),
        (0.057, 0.050, 0.025),
        GALV, 1.0, dirt=0.49)


for x, lamp_x in ((0.078, -0.14), (1.362, 1.58)):

    cable([
        (x, -28.044, 6.307),
        (x, -28.073, 6.436),
        (x, -28.073, 6.895),
        (x, -28.073, 7.307),
        (x, -28.064, 7.420),
        ((x + lamp_x) * 0.5, -28.049, 7.452),
        (lamp_x, -28.014, 7.406),
    ], 0.0145, RUBBER, 0.3, 4, 8)

    for z in (6.514, 6.933, 7.289):
        box((x, -28.069, z),
            (0.052, 0.040, 0.029),
            GALV, 0.3, dirt=0.47)

    cable([
        (x, -28.069, 6.457),
        (x, -28.068, 6.320),
        ((x + lamp_x) * 0.5, -28.060, 6.230),
        (lamp_x, -28.007, 6.205),
    ], 0.014, RUBBER, 0.3, 4, 8)


# ---------------------------------------------------------------------------
# Exact triangle allocation
# ---------------------------------------------------------------------------

# Each closed loft has two polygonal caps and a quad strip between each
# pair of sections. Concentric shells share their subdivision counts.

def triangle_cost(part):
    return 2 * len(part['sections']) * part['n'] - 4


groups = {}

for index, part in enumerate(parts):
    if not part['circular']:
        continue

    key = part['group']
    if key is None:
        key = 'isolated_' + str(index)

    if key not in groups:
        groups[key] = []

    groups[key].append(index)


units = []

for key, indices in groups.items():
    ps = [parts[i] for i in indices]
    n = max(p['n'] for p in ps)
    high = min(p['high'] for p in ps)

    fixed = all(not p['smooth'] for p in ps)

    if fixed:
        floor = n
    elif high >= 28:
        floor = 12
    elif high >= 23:
        floor = 10
    elif high >= 18:
        floor = 7
    elif high >= 12:
        floor = 6
    else:
        floor = 4

    floor = min(n, floor)
    high = max(n, high)

    for p in ps:
        p['n'] = n

    units.append({
        'indices': indices,
        'n': n,
        'high': high,
        'floor': floor,
        'cost': sum(2 * len(p['sections']) for p in ps),
        'priority': max(p['priority'] for p in ps),
        'detail': max(p['detail'] for p in ps),
        'fixed': fixed,
    })


def set_segments(unit, value):
    unit['n'] = value
    for index in unit['indices']:
        parts[index]['n'] = value


total = sum(triangle_cost(p) for p in parts)

while total > BUDGET:
    candidates = []

    for i, unit in enumerate(units):
        if unit['n'] <= unit['floor']:
            continue

        score = (
            unit['priority'] *
            (unit['high'] / max(1.0, unit['n'] - 0.5)) ** 2 *
            (0.68 + 0.32 * unit['detail'])
        )

        candidates.append((score, -unit['cost'], i))

    if not candidates:
        for unit in units:
            if unit['fixed']:
                continue
            unit['floor'] = min(
                unit['floor'],
                8 if unit['high'] >= 23 else 4
            )

        candidates = []

        for i, unit in enumerate(units):
            if unit['n'] > unit['floor']:
                score = (
                    unit['priority'] *
                    (unit['high'] / unit['n']) ** 2
                )
                candidates.append((score, -unit['cost'], i))

    if not candidates:
        raise RuntimeError('Geometry exceeds the 13600 triangle limit')

    _, _, chosen = min(candidates)
    unit = units[chosen]

    set_segments(unit, unit['n'] - 1)
    total -= unit['cost']


while True:
    best = None
    best_score = -1.0

    for i, unit in enumerate(units):
        if unit['n'] >= unit['high']:
            continue

        if total + unit['cost'] > BUDGET:
            continue

        ratio = unit['high'] / (unit['n'] + 0.5)

        score = (
            unit['priority'] * ratio * ratio *
            (0.75 + 0.25 * unit['detail'])
        )

        if score > best_score:
            best_score = score
            best = i

    if best is None:
        break

    unit = units[best]
    set_segments(unit, unit['n'] + 1)
    total += unit['cost']

assert total <= 13600


# ---------------------------------------------------------------------------
# Mesh emission and corner-domain fabrication coordinates
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_mats = []
face_details = []
face_smooth = []

corner_local = []
corner_extent = []
corner_exposure = []
corner_joint = []

sharp_keys = set()


def mark_ring_sharp(ring):
    for j in range(len(ring)):
        a = ring[j]
        b = ring[(j + 1) % len(ring)]
        sharp_keys.add((min(a, b), max(a, b)))


def emit_face(indices, mat, detail, smooth,
              local, extent, exposure, joint):

    faces.append(tuple(indices))
    face_mats.append(int(mat))
    face_details.append(float(detail))
    face_smooth.append(bool(smooth))

    corner_local.extend(local)
    corner_extent.extend(extent)
    corner_exposure.extend(exposure)
    corner_joint.extend(joint)


def emit_part(part):

    n = part['n']
    sections = part['sections']
    is_round = part['circular']

    rings = []
    outlines = []

    for center, u, v, shape in sections:

        if is_round:
            outline = [
                (shape * math.cos(TAU * j / n),
                 shape * math.sin(TAU * j / n))
                for j in range(n)
            ]
        else:
            outline = shape

        ring = []

        for a, b in outline:
            ring.append(len(vertices))
            vertices.append(tuple(center + u * a + v * b))

        rings.append(ring)
        outlines.append(outline)

    all_ids = [idx for ring in rings for idx in ring]

    z_min = min(vertices[idx][2] for idx in all_ids)
    z_max = max(vertices[idx][2] for idx in all_ids)

    lengths = []

    for i in range(len(rings) - 1):
        distances = [
            (Vector(vertices[rings[i + 1][j]]) -
             Vector(vertices[rings[i][j]])).length
            for j in range(n)
        ]
        lengths.append(sum(distances) / n)

    offsets = [0.0]
    for length in lengths:
        offsets.append(offsets[-1] + length)

    full_length = offsets[-1]
    boundaries = {0, len(rings) - 1}

    mark_ring_sharp(rings[0])
    mark_ring_sharp(rings[-1])

    if is_round:
        for i in range(1, len(rings) - 1):
            a = Vector(vertices[rings[i - 1][0]])
            b = Vector(vertices[rings[i][0]])
            c = Vector(vertices[rings[i + 1][0]])

            e1 = b - a
            e2 = c - b

            abrupt = False

            if e1.length > 1.0e-7 and e2.length > 1.0e-7:
                cosine = e1.normalized().dot(e2.normalized())
                abrupt = cosine < math.cos(math.radians(49.0))

            if abrupt:
                boundaries.add(i)
                mark_ring_sharp(rings[i])

            if part['sides'][i - 1] != part['sides'][i]:
                boundaries.add(i)

    else:
        boundaries.update(range(len(rings)))

    sorted_bounds = sorted(boundaries)

    def exposure_for(idx):
        z = vertices[idx][2]
        return (
            max(0.0, z_max - z),
            max(0.0, z - z_min),
            part['rub']
        )

    def joint_for(section_index):
        start = offsets[section_index]
        end = full_length - start

        return (
            start if part['weld'] & 1 else 10.0,
            end if part['weld'] & 2 else 10.0,
            part['dirt']
        )

    for i in range(len(rings) - 1):

        lo = max(k for k in sorted_bounds if k <= i)
        hi = min(k for k in sorted_bounds if k >= i + 1)

        mid = 0.5 * (offsets[lo] + offsets[hi])
        half_length = max(0.00001,
                          0.5 * (offsets[hi] - offsets[lo]))

        s0 = offsets[i] - mid
        s1 = offsets[i + 1] - mid

        for j in range(n):
            k = (j + 1) % n

            indices = (
                rings[i][j],
                rings[i][k],
                rings[i + 1][k],
                rings[i + 1][j],
            )

            if is_round:
                w0 = 100.0
                w1 = 100.0

                local = [
                    (0.0, s0, 0.0),
                    (0.0, s0, 0.0),
                    (0.0, s1, 0.0),
                    (0.0, s1, 0.0),
                ]

            else:
                p0 = Vector(vertices[indices[0]])
                p1 = Vector(vertices[indices[1]])
                p2 = Vector(vertices[indices[2]])
                p3 = Vector(vertices[indices[3]])

                w0 = max(0.00001, (p1 - p0).length * 0.5)
                w1 = max(0.00001, (p2 - p3).length * 0.5)

                local = [
                    (-w0, s0, 0.0),
                    (w0, s0, 0.0),
                    (w1, s1, 0.0),
                    (-w1, s1, 0.0),
                ]

            extent = [
                (w0, half_length, 0.0),
                (w0, half_length, 0.0),
                (w1, half_length, 0.0),
                (w1, half_length, 0.0),
            ]

            exposure = [exposure_for(idx) for idx in indices]

            joint = [
                joint_for(i),
                joint_for(i),
                joint_for(i + 1),
                joint_for(i + 1),
            ]

            smooth = is_round and part['smooth']

            emit_face(
                indices,
                part['sides'][i],
                part['detail'],
                smooth,
                local, extent,
                exposure, joint
            )

    for end_index, reverse, mat in (
        (0, True, part['ends'][0]),
        (len(rings) - 1, False, part['ends'][1]),
    ):

        ring = rings[end_index]
        coords = outlines[end_index]

        order = list(range(n))
        if reverse:
            order.reverse()

        indices = [ring[j] for j in order]

        max_x = max(abs(p[0]) for p in coords)
        max_y = max(abs(p[1]) for p in coords)

        local = [
            (coords[j][0], coords[j][1], 0.0)
            for j in order
        ]

        if is_round:
            radius = float(sections[end_index][3])
            extent = [(radius, radius, 1.0)] * n
        else:
            extent = [(max_x, max_y, 0.0)] * n

        exposure = [exposure_for(idx) for idx in indices]

        # The cap interior is solid plate. Only the rim receives edge
        # weathering, without a fictitious weld over the whole surface.
        joint = [(10.0, 10.0, part['dirt'])] * n

        detail = part['detail']
        center, u, v, shape = sections[end_index]
        normal = u.cross(v)

        if reverse:
            normal.negate()

        if normal.z < -0.88 and detail > 0.30:
            detail = 0.30

        emit_face(
            indices, mat, detail, False,
            local, extent, exposure, joint
        )


for part in parts:
    emit_part(part)


# ---------------------------------------------------------------------------
# Final single mesh
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new('NorthboundMast')
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for poly, mat_index, smooth in zip(
        mesh.polygons, face_mats, face_smooth):
    poly.material_index = mat_index
    poly.use_smooth = smooth


# Hard cap boundaries retain the true machined profile. Smooth cylinder
# walls remain continuous even on small-diameter clamping hardware.
edge_faces = {}

for poly in mesh.polygons:
    for key in poly.edge_keys:
        sorted_key = tuple(sorted(key))
        edge_faces.setdefault(sorted_key, []).append(poly.index)

sharp_values = []

for edge in mesh.edges:
    key = tuple(sorted(edge.vertices))
    adjacent = edge_faces.get(key, [])

    sharp = key in sharp_keys or len(adjacent) != 2

    if len(adjacent) == 2:
        f0 = mesh.polygons[adjacent[0]]
        f1 = mesh.polygons[adjacent[1]]

        if not f0.use_smooth or not f1.use_smooth:
            sharp = True

    sharp_values.append(bool(sharp))

sharp_attr = mesh.attributes.get('sharp_edge')
if sharp_attr is None:
    sharp_attr = mesh.attributes.new(
        name='sharp_edge',
        type='BOOLEAN',
        domain='EDGE'
    )

sharp_attr.data.foreach_set('value', sharp_values)


# Texture allocation and all procedural bake inputs are retained on the
# final joined mesh. No UV layers are created.
detail_attr = mesh.attributes.new(
    name='detail',
    type='FLOAT',
    domain='FACE'
)
detail_attr.data.foreach_set('value', face_details)


def add_corner_vector(name, values):
    assert len(values) == len(mesh.loops)

    attr = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='CORNER'
    )

    attr.data.foreach_set(
        'vector',
        [component for xyz in values for component in xyz]
    )


add_corner_vector('FabricationLocal', corner_local)
add_corner_vector('FabricationExtent', corner_extent)
add_corner_vector('Exposure', corner_exposure)
add_corner_vector('JointData', corner_joint)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == total
assert len(mesh.loop_triangles) <= 13600
assert len(mesh.polygons) == len(face_details)
assert len(mesh.loops) == len(corner_local)
assert len(mesh.uv_layers) == 0


# Validate each independently closed fabrication shell.
check = bmesh.new()
check.from_mesh(mesh)
check.normal_update()

assert all(edge.is_manifold for edge in check.edges)
assert all(edge.is_contiguous for edge in check.edges)
assert all(face.calc_area() > 1.0e-12 for face in check.faces)

check.free()


obj = bpy.data.objects.new('NorthboundMast', mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj['triangle_count'] = len(mesh.loop_triangles)
obj['texture_resolution'] = 2048
obj['texture_set'] = 'NorthboundMast'
obj['coordinate_space'] = 'Ship datum, metres, Z up, bow -Y'

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
