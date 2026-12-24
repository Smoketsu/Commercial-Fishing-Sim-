import bpy
import bmesh
import mathutils
import math
import random

random.seed(18609)

V = mathutils.Vector
X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))
TAU = math.tau
MY = -13.15
LIMIT = 12000

# Original vessel coordinates. The independent roof fittings seat on the
# existing wheelhouse roof, which belongs to another vessel component.

vertices = []
faces = []
face_materials = []
face_details = []
face_smooth = []
surface_data = []
local_data = []
extent_data = []
plate_data = []
sharp_edges = set()
materials = []
triangle_count = 0


# ---------------------------------------------------------------------------
# Marine finishes
# ---------------------------------------------------------------------------

def material(name, color, metallic, roughness, kind, seed):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    rng = random.Random(7919 + seed * 433)
    layout_index = [0]

    def node(typ, label=''):
        n = nodes.new(typ)
        i = layout_index[0]
        layout_index[0] += 1
        n.location = (-2900 + (i // 12) * 245, 1450 - (i % 12) * 215)
        if label:
            n.label = label
        return n

    def put(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = tuple(value)
        else:
            links.new(value, socket)

    def op(operation, a, b=0.0, clamp=False):
        n = node('ShaderNodeMath')
        n.operation = operation
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b):
        return op('ADD', a, b)

    def sub(a, b):
        return op('SUBTRACT', a, b)

    def mul(a, b):
        return op('MULTIPLY', a, b)

    def maximum(a, b):
        return op('MAXIMUM', a, b)

    def minimum(a, b):
        return op('MINIMUM', a, b)

    def absolute(a):
        return op('ABSOLUTE', a)

    def saturate(a):
        return op('MULTIPLY', a, 1.0, True)

    def remap(a, low, high, first=0.0, last=1.0):
        n = node('ShaderNodeMapRange')
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP'
        put(n.inputs['Value'], a)
        put(n.inputs['From Min'], low)
        put(n.inputs['From Max'], high)
        put(n.inputs['To Min'], first)
        put(n.inputs['To Max'], last)
        return n.outputs['Result']

    def mix(a, b, factor):
        n = node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        n.use_clamp = False
        put(n.inputs[0], factor)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def tint(c, f):
        return tuple(min(1.0, max(0.0, v * f)) for v in c) + (1.0,)

    def vector(operation, a, b=None):
        n = node('ShaderNodeVectorMath')
        n.operation = operation
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs['Vector']

    def separate(a):
        n = node('ShaderNodeSeparateXYZ')
        put(n.inputs['Vector'], a)
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def attribute(name):
        n = node('ShaderNodeAttribute', name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n

    def noise(p, scale, detail, rough, distortion=0.0):
        n = node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        put(n.inputs['Vector'], p)
        put(n.inputs['Scale'], scale)
        put(n.inputs['Detail'], detail)
        put(n.inputs['Roughness'], rough)
        put(n.inputs['Distortion'], distortion)
        return n.outputs['Fac']

    def nearest(a, values):
        distances = [absolute(sub(a, v)) for v in values]
        while len(distances) > 1:
            reduced = []
            for i in range(0, len(distances), 2):
                if i + 1 < len(distances):
                    reduced.append(minimum(distances[i], distances[i + 1]))
                else:
                    reduced.append(distances[i])
            distances = reduced
        return distances[0]

    def ridge(distance, halfwidth, shoulder):
        return remap(distance, halfwidth, halfwidth + shoulder, 1.0, 0.0)

    def drain(height, length):
        start = remap(height, -0.003, 0.006)
        end = remap(height, 0.008, length, 1.0, 0.0)
        return mul(start, end)

    coord = node('ShaderNodeTexCoord', 'Vessel coordinates')
    obj = coord.outputs['Object']
    ox, oy, oz = separate(obj)

    offset = tuple(rng.uniform(-13.0, 13.0) for _ in range(3))
    p = vector('ADD', obj, offset)

    wear, rub, dirt = separate(attribute('marine_surface').outputs['Vector'])
    local = attribute('part_position').outputs['Vector']
    extent = attribute('part_extent').outputs['Vector']
    lx, ly, lz = separate(local)
    ex, ey, ez = separate(extent)
    plate = attribute('plate_surface').outputs['Fac']

    broad = noise(p, 2.15, 3.2, 0.59, 0.14)
    cloud = noise(p, 7.8, 4.0, 0.63, 0.16)
    scale = noise(p, 37.0, 4.5, 0.69, 0.21)
    fine = noise(p, 155.0, 3.0, 0.68)
    grain = noise(p, 565.0, 2.0, 0.58)

    vertical_p = vector('MULTIPLY', p, (1.0, 1.0, 0.045))
    vertical = noise(vertical_p, 38.0, 3.5, 0.62, 0.13)

    hair_p = vector('MULTIPLY', p, (1.0, 1.0, 0.019))
    hair = noise(hair_p, 110.0, 2.5, 0.64, 0.07)

    darkening = remap(broad, 0.22, 0.78)
    base = mix(tint(color, 0.82), tint(color, 1.14), darkening)

    chalk = remap(cloud, 0.37, 0.74, 0.0, 0.19)
    base = mix(base, tint(color, 1.23), chalk)

    rough = saturate(add(roughness, remap(cloud, 0.22, 0.78, -0.075, 0.105)))
    metal = metallic

    height = add(mul(fine, 0.105), mul(grain, 0.065))
    bump_distance = 0.0013
    bump_strength = 0.29

    painted = kind in {
        'mast', 'yard', 'foot', 'paint', 'white', 'deck', 'housing'
    }

    if painted:
        # Distances to the two closest plate boundaries. The second distance
        # remains meaningful on the face of a solid plate or folded enclosure.
        dx = maximum(0.0, sub(ex, absolute(lx)))
        dy = maximum(0.0, sub(ey, absolute(ly)))
        dz = maximum(0.0, sub(ez, absolute(lz)))

        edge_distance = maximum(
            minimum(dx, dy),
            maximum(minimum(dx, dz), minimum(dy, dz))
        )

        folded_edge = mul(plate, ridge(edge_distance, 0.0015, 0.008))
        rolled_line = mul(
            plate,
            ridge(absolute(sub(edge_distance, 0.008)), 0.0007, 0.0018)
        )

        top_distance = maximum(0.0, sub(ez, lz))
        bottom_distance = maximum(0.0, add(ez, lz))

        lower_edge = mul(plate, ridge(bottom_distance, 0.002, 0.018))
        upper_edge = mul(plate, ridge(top_distance, 0.001, 0.009))

        seam = rolled_line
        joint = maximum(mul(wear, 0.73), mul(folded_edge, 0.83))
        source = maximum(mul(dirt, 0.52), mul(upper_edge, 0.60))
        runoff = mul(plate, drain(top_distance, 0.145))
        low = mul(lower_edge, 0.48)
        soot = 0.0

        if kind == 'mast':
            # Circumferential pipe welds and the raised foot socket.
            weld_z = nearest(oz, (3.556, 4.252, 5.536, 6.405, 6.946))
            seam = ridge(weld_z, 0.0014, 0.0031)
            heat_zone = ridge(weld_z, 0.006, 0.023)
            joint = maximum(joint, mul(heat_zone, 0.90))

            # Longitudinal fabrication seam on one quarter of the tube.
            seam_plane = absolute(add(mul(ox, 0.864), mul(add(oy, 13.15), 0.503)))
            seam_side = remap(add(oy, 13.15), 0.012, 0.047)
            longitudinal = mul(seam_side, ridge(seam_plane, 0.0009, 0.0022))
            seam = maximum(seam, longitudinal)

            # The lower edge of each clamp is a water collection point.
            clamp_z = (3.600, 4.186, 4.761, 5.470, 6.112)
            clamp_dist = nearest(oz, clamp_z)
            clamp_mask = ridge(clamp_dist, 0.005, 0.022)

            # Ladder attachment welds are confined to the aft face.
            rung_z = nearest(
                oz,
                (3.66, 3.94, 4.22, 4.50, 4.78,
                 5.05, 5.33, 5.61, 5.89, 6.17)
            )
            rung_x = absolute(sub(absolute(ox), 0.071))
            rung_side = remap(add(oy, 13.15), 0.036, 0.073)
            rung_zone = mul(
                rung_side,
                mul(ridge(rung_x, 0.012, 0.019),
                    ridge(rung_z, 0.011, 0.025))
            )

            # Separate wetting lengths keep the runs from forming bands.
            run = 0.0
            for z, length in (
                (3.600, 0.126), (4.186, 0.204),
                (4.761, 0.151), (5.470, 0.292),
                (5.586, 0.187), (6.112, 0.194),
                (6.304, 0.248), (6.544, 0.193),
                (6.946, 0.120)
            ):
                run = maximum(run, drain(sub(z, oz), length))

            aft_rub = mul(
                rung_side,
                ridge(rung_x, 0.008, 0.016)
            )
            run = maximum(run, mul(aft_rub, mul(0.80, ridge(rung_z, 0.025, 0.115))))

            source = maximum(
                mul(heat_zone, 0.76),
                maximum(mul(clamp_mask, 0.92), rung_zone)
            )
            runoff = run
            joint = maximum(joint, maximum(clamp_mask, rung_zone))
            low = remap(oz, 3.545, 3.820, 0.94, 0.0)

            # Slight exhaust deposition on the forward upper quarter.
            soot = mul(
                remap(oz, 5.03, 6.93, 0.0, 0.18),
                mul(remap(oy, -13.24, -13.10, 1.0, 0.0),
                    remap(cloud, 0.29, 0.71, 0.23, 1.0))
            )

        elif kind == 'yard':
            ax = absolute(ox)
            weld_x = nearest(ax, (0.139, 0.183, 0.850, 1.604))
            seam = ridge(weld_x, 0.0012, 0.0029)
            saddle = ridge(weld_x, 0.005, 0.022)
            joint = maximum(joint, saddle)

            # Tube undersides collect moisture along the longitudinal seam.
            under = remap(lz, -0.031, 0.006, 1.0, 0.0)
            underside_seam = mul(
                under,
                ridge(absolute(sub(ly, 0.011)), 0.0008, 0.0021)
            )
            seam = maximum(seam, underside_seam)
            low = mul(under, 0.30)
            source = maximum(mul(saddle, 0.95), mul(underside_seam, 0.83))
            runoff = mul(
                ridge(weld_x, 0.010, 0.038),
                remap(lz, -0.050, 0.036, 1.0, 0.05)
            )

        elif kind == 'foot':
            low = remap(oz, 3.424, 3.567, 1.0, 0.14)
            foot_weld = nearest(oz, (3.444, 3.478, 3.544, 3.557))
            seam = ridge(foot_weld, 0.0013, 0.0032)
            shoe_zone = ridge(foot_weld, 0.003, 0.019)
            source = maximum(mul(shoe_zone, 0.98), mul(low, 0.77))
            joint = maximum(joint, maximum(shoe_zone, mul(low, 0.78)))
            runoff = maximum(
                drain(sub(3.548, oz), 0.089),
                drain(sub(3.478, oz), 0.046)
            )

        else:
            # Small enclosures, pressed brackets and pedestal plates.
            near_roof = remap(oz, 3.43, 3.78, 0.62, 0.0)
            low = maximum(low, mul(near_roof, 0.66))
            rim = maximum(
                ridge(top_distance, 0.001, 0.008),
                ridge(bottom_distance, 0.002, 0.009)
            )
            source = maximum(source, mul(mul(rim, wear), 0.80))
            runoff = maximum(runoff, mul(drain(top_distance, 0.119), 0.69))
            joint = maximum(joint, mul(rim, mul(wear, 0.78)))

        # Soft, irregular maintenance patches over the underlying coating.
        roller_p = vector('MULTIPLY', p, (1.0, 1.0, 0.73))
        roller = noise(roller_p, 3.75, 2.4, 0.48, 0.23)
        patch_field = add(roller, mul(sub(scale, 0.5), 0.085))
        patch = remap(patch_field, 0.602, 0.643, 0.0, 0.69)

        patch_color = tint(color, 0.885 if kind != 'white' else 1.065)
        base = mix(base, patch_color, patch)

        # Corrosion is seeded by a junction or an exposed edge. The texture
        # noise breaks up that mask and cannot rust an intact broad surface.
        wet_joint = maximum(joint, maximum(source, mul(low, 0.69)))
        scab_noise = add(mul(cloud, 0.42), mul(scale, 0.58))
        fracture = add(mul(scab_noise, 0.67), mul(fine, 0.33))
        corrosion_field = add(mul(fracture, 0.67), mul(wet_joint, 0.54))

        threshold = 0.713
        if kind in {'white', 'housing'}:
            threshold = 0.780
        elif kind == 'foot':
            threshold = 0.649
        elif kind == 'deck':
            threshold = 0.690

        primer = mul(
            remap(corrosion_field, threshold - 0.070, threshold + 0.012),
            remap(wet_joint, 0.15, 0.55)
        )
        oxide = mul(
            remap(corrosion_field, threshold - 0.005, threshold + 0.080),
            remap(wet_joint, 0.21, 0.62)
        )

        # Variable-width, tapering gravity streaks below the source.
        channels = add(mul(vertical, 0.74), mul(hair, 0.26))
        drip_width = add(0.487, mul(sub(1.0, runoff), 0.159))
        stringers = remap(sub(channels, drip_width), 0.0, 0.124)
        dry_break = remap(cloud, 0.269, 0.612, 0.28, 1.0)
        streak = mul(runoff, mul(stringers, dry_break))
        streak = mul(streak, 0.57 if kind != 'white' else 0.34)

        wash = mul(
            runoff,
            mul(remap(vertical, 0.42, 0.69, 0.0, 0.15),
                remap(broad, 0.27, 0.68, 0.15, 1.0))
        )

        # Dark mill scale, old primer and fresh orange-brown oxide.
        base = mix(base, (0.168, 0.074, 0.032, 1.0), primer)

        rust_color = mix(
            (0.039, 0.015, 0.006, 1.0),
            (0.226, 0.068, 0.017, 1.0),
            remap(scale, 0.295, 0.676)
        )

        hot_oxide = mul(
            remap(fine, 0.53, 0.705),
            remap(cloud, 0.43, 0.66, 0.0, 0.43)
        )
        rust_color = mix(rust_color, (0.328, 0.104, 0.028, 1.0), hot_oxide)

        base = mix(base, rust_color, oxide)
        base = mix(base, (0.188, 0.072, 0.024, 1.0), wash)
        base = mix(base, (0.141, 0.045, 0.012, 1.0), streak)

        # Foot grime and salt concentrate in recesses and damp lower edges.
        grime_zone = maximum(mul(dirt, 0.75), maximum(low, mul(joint, 0.38)))
        grime = mul(grime_zone, remap(cloud, 0.23, 0.72, 0.07, 0.46))
        base = mix(base, (0.034, 0.036, 0.025, 1.0), grime)

        salt_field = add(mul(scale, 0.63), mul(fine, 0.37))
        salt = mul(
            remap(salt_field, 0.506, 0.667, 0.0, 0.34),
            maximum(mul(grime_zone, 0.89), mul(wet_joint, 0.34))
        )

        base = mix(base, (0.592, 0.606, 0.526, 1.0), salt)
        base = mix(base, (0.027, 0.032, 0.029, 1.0), soot)

        # Bright parent metal is restricted to physical contact areas.
        polished = mul(rub, remap(fracture, 0.31, 0.66, 0.25, 0.96))
        polished = mul(polished, sub(1.0, mul(oxide, 0.63)))
        base = mix(base, (0.282, 0.306, 0.299, 1.0), polished)
        metal = saturate(add(metallic, mul(polished, 0.84)))

        rough = add(rough, mul(oxide, 0.16))
        rough = add(rough, mul(salt, 0.16))
        rough = sub(rough, mul(polished, 0.245))
        rough = sub(rough, mul(grime, 0.13))
        rough = saturate(rough)

        # Weld crowns and irregular ripples live in the baked normal.
        weld_ripple = noise(p, 225.0, 2.2, 0.59)
        crown = mul(seam, add(0.64, mul(weld_ripple, 0.38)))

        # Broad restrained hollows between rolled plate edges.
        interior = mul(plate, remap(edge_distance, 0.004, 0.064))
        dish = mul(interior, add(0.14, mul(broad, 0.19)))

        height = add(height, mul(crown, 0.84))
        height = sub(height, mul(primer, 0.15))
        height = add(height, mul(mul(oxide, scale), 0.33))
        height = sub(height, dish)
        height = add(height, mul(salt, 0.075))

        bump_distance = 0.0034 if kind in {'mast', 'foot', 'yard'} else 0.0023
        bump_strength = 0.46 if kind == 'foot' else 0.37

    elif kind in {'steel', 'galv', 'thread', 'darkmetal', 'step'}:
        tarnish_field = add(mul(cloud, 0.60), mul(scale, 0.40))
        tarnish = mul(
            remap(tarnish_field, 0.43, 0.69, 0.0, 0.48),
            maximum(0.28, maximum(dirt, mul(wear, 0.75)))
        )

        base = mix(base, (0.096, 0.079, 0.048, 1.0), tarnish)

        contact = rub
        if kind == 'step':
            # Boots polish the usable span, leaving the welded ends dull.
            span = remap(absolute(lx), 0.174, 0.250, 1.0, 0.02)
            upper = remap(lz, -0.008, 0.012, 0.10, 1.0)
            contact = mul(span, upper)

            scratch_p = vector('MULTIPLY', p, (0.16, 3.3, 4.5))
            scratches = noise(scratch_p, 115.0, 2.4, 0.61)
            height = add(height, mul(mul(contact, scratches), 0.125))

        polish = mul(contact, remap(scale, 0.24, 0.72, 0.43, 0.95))
        base = mix(base, tint(color, 1.40), polish)
        rough = saturate(sub(rough, mul(polish, 0.145)))

        if kind == 'galv':
            zinc = remap(scale, 0.27, 0.71, 0.0, 0.23)
            base = mix(base, (0.430, 0.454, 0.423, 1.0), zinc)
            salt = mul(
                remap(fine, 0.51, 0.71, 0.0, 0.24),
                maximum(dirt, mul(wear, 0.36))
            )
            base = mix(base, (0.54, 0.56, 0.52, 1.0), salt)

        if kind == 'thread':
            phase = add(mul(oz, 2440.0), mul(ox, 76.0))
            groove = op('SINE', phase)
            height = add(height, mul(groove, 0.36))
            base = mix(
                base, (0.049, 0.051, 0.040, 1.0),
                remap(groove, -1.0, 1.0, 0.25, 0.0)
            )

        bump_distance = 0.00085
        bump_strength = 0.25

    elif kind == 'wire':
        strand_p = vector('MULTIPLY', p, (2.1, 2.1, 0.62))
        strands = noise(strand_p, 245.0, 2.5, 0.59)
        base = mix(base, tint(color, 1.43), remap(strands, 0.32, 0.69, 0.0, 0.45))
        height = add(height, mul(strands, 0.35))
        bump_distance = 0.00038
        bump_strength = 0.25

    elif kind == 'lens':
        phase = mul(oz, 727.0)
        rib = op('SINE', phase)
        rib_factor = remap(rib, -1.0, 1.0, 0.0, 0.34)
        base = mix(base, tint(color, 1.49), rib_factor)

        fog = mul(remap(cloud, 0.40, 0.74, 0.0, 0.11), add(0.45, dirt))
        base = mix(base, (0.40, 0.42, 0.363, 1.0), fog)
        height = add(mul(height, 0.16), mul(rib, 0.45))
        bump_distance = 0.00115
        bump_strength = 0.33

    elif kind == 'reflector':
        # A sealed, unlit worklight optic with a pressed reflector.
        radial = op(
            'SQRT',
            add(mul(lx, lx), mul(lz, lz))
        )
        rings = op('SINE', mul(radial, 1050.0))
        lens_edge = remap(radial, 0.026, 0.045, 0.0, 0.43)
        base = mix(base, (0.128, 0.146, 0.139, 1.0), lens_edge)
        height = add(mul(height, 0.13), mul(rings, 0.21))
        bump_distance = 0.00065
        bump_strength = 0.22

    else:
        film = mul(remap(cloud, 0.35, 0.72, 0.0, 0.20), add(0.4, dirt))
        base = mix(base, (0.092, 0.105, 0.091, 1.0), film)
        bump_distance = 0.00055
        bump_strength = 0.18

    bump = node('ShaderNodeBump', 'Coating, welds and surface relief')
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_distance
    put(bump.inputs['Height'], height)

    shader = node('ShaderNodeBsdfPrincipled', 'Marine surface')
    output = node('ShaderNodeOutputMaterial')

    end_x = -2900 + (layout_index[0] // 12 + 2) * 245
    bump.location = (end_x, -180)
    shader.location = (end_x + 250, 420)
    output.location = (end_x + 570, 420)

    put(shader.inputs['Base Color'], base)
    put(shader.inputs['Metallic'], metal)
    put(shader.inputs['Roughness'], rough)
    put(shader.inputs['Normal'], bump.outputs['Normal'])
    links.new(shader.outputs['BSDF'], output.inputs['Surface'])

    materials.append(mat)
    return len(materials) - 1


MAST = material(
    'Buff steel mast | aged welded enamel',
    (0.347, 0.193, 0.081), 0.035, 0.485, 'mast', 1
)
YARD = material(
    'Buff painted steel yards | sun faded',
    (0.386, 0.221, 0.099), 0.037, 0.465, 'yard', 2
)
BUFF = material(
    'Weathered buff bracket enamel',
    (0.345, 0.190, 0.080), 0.045, 0.49, 'paint', 3
)
BUFF_DARK = material(
    'Old ochre repair coating',
    (0.249, 0.127, 0.054), 0.055, 0.52, 'paint', 4
)
FOOT = material(
    'Mast socket | scale and accumulated oxide',
    (0.292, 0.148, 0.059), 0.055, 0.54, 'foot', 5
)
CREAM = material(
    'Chalked ivory scanner enamel',
    (0.666, 0.647, 0.546), 0.025, 0.437, 'white', 6
)
CREAM_DARK = material(
    'Weathered ivory equipment housings',
    (0.504, 0.491, 0.411), 0.04, 0.49, 'housing', 7
)
STEEL = material(
    'Satin marine stainless steel',
    (0.335, 0.361, 0.357), 0.91, 0.32, 'steel', 8
)
STEP = material(
    'Boot polished climbing irons',
    (0.322, 0.348, 0.342), 0.89, 0.385, 'step', 9
)
GALV = material(
    'Oxidised hot dip galvanising',
    (0.252, 0.276, 0.265), 0.78, 0.445, 'galv', 10
)
DARK_STEEL = material(
    'Blackened marine hardware',
    (0.052, 0.061, 0.058), 0.72, 0.395, 'darkmetal', 11
)
WIRE = material(
    'Salted stainless wire rope',
    (0.205, 0.229, 0.222), 0.87, 0.345, 'wire', 12
)
RUBBER = material(
    'Weathered neoprene seals',
    (0.013, 0.017, 0.016), 0.015, 0.59, 'rubber', 13
)
CABLE = material(
    'Charcoal electrical cable sheath',
    (0.021, 0.027, 0.027), 0.02, 0.505, 'rubber', 14
)
RED = material(
    'Unlit deep red navigation optic',
    (0.318, 0.009, 0.006), 0.11, 0.20, 'lens', 15
)
GREEN = material(
    'Unlit bottle green navigation optic',
    (0.008, 0.162, 0.068), 0.11, 0.195, 'lens', 16
)
CLEAR = material(
    'Unlit aged clear navigation optic',
    (0.506, 0.529, 0.448), 0.17, 0.23, 'lens', 17
)
REFLECTOR = material(
    'Sealed worklight reflector',
    (0.339, 0.377, 0.366), 0.61, 0.215, 'reflector', 18
)
THREAD = material(
    'Greased rigging screw',
    (0.194, 0.209, 0.194), 0.87, 0.365, 'thread', 19
)
INNER = material(
    'Oxidised horn throat',
    (0.093, 0.099, 0.083), 0.61, 0.495, 'darkmetal', 20
)
DECK = material(
    'Grey green mounting shoes',
    (0.111, 0.180, 0.146), 0.055, 0.525, 'deck', 21
)


# ---------------------------------------------------------------------------
# Closed component geometry
# ---------------------------------------------------------------------------

def room(cost):
    return triangle_count + cost <= LIMIT


def vert(p, wear=0.12, rub=0.0, dirt=0.1):
    vertices.append(tuple(p))
    surface_data.append((
        max(0.0, min(1.0, float(wear))),
        max(0.0, min(1.0, float(rub))),
        max(0.0, min(1.0, float(dirt)))
    ))
    local_data.append((0.0, 0.0, 0.0))
    extent_data.append((0.0, 0.0, 0.0))
    plate_data.append(0.0)
    return len(vertices) - 1


def finish_component(start, plate=False, center=None, axes=None):
    if len(vertices) <= start:
        return

    if axes is None:
        axes = (X, Y, Z)

    axes = tuple(V(a).normalized() for a in axes)
    points = [V(vertices[i]) for i in range(start, len(vertices))]

    if center is None:
        mins = [min(p[j] for p in points) for j in range(3)]
        maxs = [max(p[j] for p in points) for j in range(3)]
        center = V(tuple((a + b) * 0.5 for a, b in zip(mins, maxs)))
    else:
        center = V(center)

    local_points = [
        tuple((p - center).dot(a) for a in axes)
        for p in points
    ]
    dimensions = tuple(
        max(0.00001, max(abs(p[j]) for p in local_points))
        for j in range(3)
    )

    for i, p in enumerate(local_points, start):
        local_data[i] = p
        extent_data[i] = dimensions
        plate_data[i] = 1.0 if plate else 0.0


def face(indices, mat, detail=0.5, smooth=False):
    global triangle_count
    indices = tuple(indices)
    if len(indices) < 3 or len(set(indices)) != len(indices):
        raise ValueError('Degenerate component face')
    faces.append(indices)
    face_materials.append(mat)
    face_details.append(float(detail))
    face_smooth.append(bool(smooth))
    triangle_count += len(indices) - 2


def mark_ring(ring):
    for a, b in zip(ring, ring[1:] + ring[:1]):
        sharp_edges.add(tuple(sorted((a, b))))


def basis(axis, ref=None):
    d = V(axis).normalized()
    if ref is None:
        ref = Z if abs(d.z) < 0.91 else X
    u = V(ref) - d * V(ref).dot(d)
    if u.length_squared < 1.0e-12:
        ref = Y if abs(d.y) < 0.90 else X
        u = ref - d * ref.dot(d)
    u.normalize()
    v = d.cross(u).normalized()
    return u, v, d


def bridge(a, b, mat, detail, smooth=True):
    if len(a) != len(b):
        raise ValueError('Incompatible profile rings')
    for j in range(len(a)):
        k = (j + 1) % len(a)
        face((a[j], a[k], b[k], b[j]), mat, detail, smooth)


def loft(rings, mats, detail, smooth=True, cap_mats=None,
         sharp=(), closed=False):
    intervals = len(rings) if closed else len(rings) - 1
    if isinstance(mats, int):
        mats = [mats] * intervals
    if len(mats) != intervals:
        raise ValueError('Incorrect profile material count')

    for i in range(len(rings) - 1):
        bridge(rings[i], rings[i + 1], mats[i], detail, smooth)

    if closed:
        bridge(rings[-1], rings[0], mats[-1], detail, smooth)
    else:
        cm = cap_mats if cap_mats is not None else (mats[0], mats[-1])
        face(tuple(reversed(rings[0])), cm[0], detail)
        face(rings[-1], cm[1], detail)
        mark_ring(rings[0])
        mark_ring(rings[-1])

    for i in sharp:
        mark_ring(rings[i])


def turned(origin, axis, profile, n, mats, detail=0.5,
           cap_mats=None, sharp=(), ref=None, phase=0.0,
           smooth=True, rub=0.0, dirt=0.12):
    start = len(vertices)
    origin = V(origin)
    u, v, d = basis(axis, ref)
    rings = []

    for item in profile:
        h, radius = item[0:2]
        wear = item[2] if len(item) > 2 else 0.12
        contact = item[3] if len(item) > 3 else rub
        grime = item[4] if len(item) > 4 else dirt
        ring = []

        for j in range(n):
            a = TAU * j / n + phase
            p = origin + d * h + (
                u * math.cos(a) + v * math.sin(a)
            ) * radius

            ring.append(vert(
                p,
                wear * random.uniform(0.84, 1.14),
                contact * random.uniform(0.88, 1.10),
                grime * random.uniform(0.81, 1.16)
            ))

        rings.append(ring)

    loft(rings, mats, detail, smooth, cap_mats, sharp)
    finish_component(start)
    return rings


def post(x, y, profile, n, mats, detail=0.5, **kwargs):
    return turned((x, y, 0), Z, profile, n, mats, detail, **kwargs)


def rod(a, b, radius, mat, n=8, detail=0.5, r2=None,
        wear=0.17, ref=None, smooth=True, phase=0.0,
        rub=0.0, dirt=0.12):
    a, b = V(a), V(b)
    delta = b - a
    if delta.length < 0.00001:
        raise ValueError('Zero length fitting')

    return turned(
        a, delta,
        [(0.0, radius, wear),
         (delta.length, radius if r2 is None else r2, wear)],
        n, mat, detail, ref=ref, smooth=smooth,
        phase=phase, rub=rub, dirt=dirt
    )


def bolt(a, b, radius, mat=GALV, detail=1.0):
    return rod(
        a, b, radius, mat, 6, detail,
        wear=0.70, smooth=False,
        phase=random.uniform(0.0, TAU / 6.0),
        rub=0.12, dirt=0.50
    )


def prism(points, direction, mat, detail=0.5, wear=0.40,
          plate=True, dirt=0.27, rub=0.0, frame=None):
    start = len(vertices)
    pts = [V(p) for p in points]
    direction = V(direction)
    area = V((0, 0, 0))

    for i in range(len(pts)):
        area += (pts[i] - pts[0]).cross(
            pts[(i + 1) % len(pts)] - pts[0]
        )

    if area.dot(direction) < 0.0:
        pts.reverse()

    ring0 = [
        vert(p, wear * random.uniform(0.81, 1.13),
             rub, dirt * random.uniform(0.88, 1.16))
        for p in pts
    ]
    ring1 = [
        vert(p + direction, wear * random.uniform(0.81, 1.13),
             rub, dirt * random.uniform(0.88, 1.16))
        for p in pts
    ]

    loft([ring0, ring1], mat, detail, False)

    if frame is None:
        finish_component(start, plate)
    else:
        finish_component(start, plate, frame[0], frame[1])


def box(center, dims, mat, detail=0.5, axes=None,
        wear=0.32, dirt=0.28, rub=0.0):
    c = V(center)
    axes = (X, Y, Z) if axes is None else tuple(V(a).normalized() for a in axes)
    u, v, w = axes
    a, b, h = dims

    u = u * (a * 0.5)
    v = v * (b * 0.5)
    w = w * (h * 0.5)

    prism(
        [c - u - v - w, c + u - v - w,
         c + u + v - w, c - u + v - w],
        w * 2.0, mat, detail, wear,
        True, dirt, rub, (c, axes)
    )


def rounded_box(center, dims, cut, bevel, mat, detail=0.5,
                axes=None, wear=0.52, dirt=0.25):
    start = len(vertices)
    c = V(center)
    u, v, w = (
        (X.copy(), Y.copy(), Z.copy()) if axes is None
        else tuple(V(a).normalized() for a in axes)
    )
    if u.cross(v).dot(w) < 0:
        v = -v

    a, b, h = (s * 0.5 for s in dims)
    cut = min(cut, a * 0.78, b * 0.78)
    bevel = min(bevel, h * 0.60, cut * 0.72)

    if bevel > 0.000001:
        specs = [
            (-h, bevel, wear),
            (-h + bevel, 0.0, wear * 0.70),
            (h - bevel, 0.0, wear * 0.68),
            (h, bevel, wear)
        ]
    else:
        specs = [(-h, 0.0, wear), (h, 0.0, wear)]

    rings = []
    for z, inset, wt in specs:
        aa, bb = a - inset, b - inset
        q = max(0.0003, min(aa, bb) * 0.95)
        q = min(q, max(0.0003, cut - inset * 0.38))

        outline = [
            (-aa + q, -bb), (aa - q, -bb),
            (aa, -bb + q), (aa, bb - q),
            (aa - q, bb), (-aa + q, bb),
            (-aa, bb - q), (-aa, -bb + q)
        ]

        rings.append([
            vert(c + u * x + v * y + w * z,
                 wt * random.uniform(0.79, 1.13),
                 0.0, dirt * random.uniform(0.85, 1.19))
            for x, y in outline
        ])

    loft(rings, mat, detail, False)
    finish_component(start, True, c, (u, v, w))


def tube_path(points, radius, mat, n=7, detail=0.5,
              ref=None, closed=False, wear=0.18,
              rub=0.0, dirt=0.12):
    start = len(vertices)
    pts = [V(p) for p in points]
    radii = radius if isinstance(radius, (tuple, list)) else [radius] * len(pts)

    if len(pts) != len(radii):
        raise ValueError('Invalid swept tube radii')

    rings = []
    previous = V(ref) if ref is not None else None

    for i, p in enumerate(pts):
        if closed:
            before = (p - pts[i - 1]).normalized()
            after = (pts[(i + 1) % len(pts)] - p).normalized()
            tangent = (before + after).normalized()
        elif i == 0:
            tangent = (pts[1] - p).normalized()
        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()
        else:
            tangent = (
                (p - pts[i - 1]).normalized() +
                (pts[i + 1] - p).normalized()
            ).normalized()

        u, v, d = basis(tangent, previous)
        previous = u
        ring = []

        for j in range(n):
            angle = TAU * j / n
            q = p + radii[i] * (
                u * math.cos(angle) + v * math.sin(angle)
            )
            ring.append(vert(
                q, wear * random.uniform(0.78, 1.18), rub, dirt
            ))

        rings.append(ring)

    loft(rings, mat, detail, True, closed=closed)
    finish_component(start)


def radial_web(center, radial, outline, thickness, mat, detail):
    radial = V(radial).normalized()
    normal = Z.cross(radial).normalized()
    c = V(center)
    points = [
        c + radial * r + Z * h - normal * thickness * 0.5
        for r, h in outline
    ]
    prism(points, normal * thickness, mat, detail, 0.51, True, 0.44)


# ---------------------------------------------------------------------------
# Tapered welded steel mast and stepped socket
# ---------------------------------------------------------------------------

shaft_profile = [
    (3.495, 0.144),
    (3.595, 0.148),
    (4.250, 0.139),
    (5.560, 0.116),
    (6.600, 0.093),
    (6.985, 0.082)
]


def mast_radius(z):
    for (za, ra), (zb, rb) in zip(shaft_profile, shaft_profile[1:]):
        if z <= zb:
            return ra + (rb - ra) * max(0.0, (z - za) / (zb - za))
    return 0.082


post(0, MY, [
    (3.425, 0.167, 0.86, 0.00, 0.98),
    (3.439, 0.178, 0.93, 0.02, 0.91),
    (3.471, 0.178, 0.77, 0.02, 0.82),
    (3.481, 0.161, 0.92, 0.00, 0.80),
    (3.539, 0.154, 0.49, 0.00, 0.62),
    (3.558, 0.148, 0.80, 0.00, 0.72)
], 24, FOOT, 1.0, sharp=(1, 2, 3, 4))

post(0, MY, [
    (3.495, 0.144, 0.69, 0.00, 0.85),
    (3.595, 0.148, 0.13, 0.00, 0.19),
    (4.250, 0.139, 0.10, 0.00, 0.09),
    (5.560, 0.116, 0.10, 0.00, 0.08),
    (6.600, 0.093, 0.12, 0.00, 0.10),
    (6.985, 0.082, 0.41, 0.00, 0.23)
], 24, MAST, 1.0)

for i in range(8):
    a = TAU * (i + 0.5) / 8.0
    x = 0.163 * math.cos(a)
    y = MY + 0.163 * math.sin(a)
    bolt((x, y, 3.466), (x, y, 3.489), 0.0126)

for i in range(4):
    a = i * math.pi * 0.5
    radial_web(
        (0, MY, 3.469),
        (math.cos(a), math.sin(a), 0),
        [(0.134, 0.0), (0.176, 0.0), (0.142, 0.134)],
        0.014, FOOT, 1.0
    )


# ---------------------------------------------------------------------------
# Welded climbing irons with rolled ends and supporting knees
# ---------------------------------------------------------------------------

rung_heights = [
    3.66, 3.94, 4.22, 4.50, 4.78,
    5.05, 5.33, 5.61, 5.89, 6.17
]

for i, z in enumerate(rung_heights):
    y = -12.98

    turned((0, y, z), X, [
        (-0.260, 0.0137, 0.72, 0.31, 0.22),
        (-0.254, 0.0173, 0.39, 0.54, 0.15),
        (0.254, 0.0173, 0.43, 0.58, 0.15),
        (0.260, 0.0137, 0.74, 0.30, 0.21)
    ], 10, [GALV, STEP, GALV], 1.0, ref=Z)

    for s in (-1, 1):
        x = s * 0.071
        r = mast_radius(z)
        y0 = MY + math.sqrt(max(0.001, r * r - x * x)) - 0.017

        prism([
            (x - 0.008, y0, z - 0.038),
            (x - 0.008, y - 0.002, z - 0.011),
            (x - 0.008, y + 0.003, z + 0.010),
            (x - 0.008, y0, z + 0.012)
        ], (0.016, 0, 0), BUFF, 1.0, 0.56, True, 0.42)


# ---------------------------------------------------------------------------
# Painted tubular steel yards, saddle sleeves and triangular gussets
# ---------------------------------------------------------------------------

yards = [
    (5.655, 1.655, 0.054, 0.036),
    (6.610, 1.055, 0.052, 0.036)
]

for z, half, root, tip in yards:
    turned((0, MY, z), X, [
        (-half, tip * 0.85, 0.66, 0.03, 0.25),
        (-half + 0.012, tip, 0.27, 0.00, 0.13),
        (-0.110, root, 0.13, 0.00, 0.14),
        (0.110, root, 0.14, 0.00, 0.14),
        (half - 0.012, tip, 0.26, 0.00, 0.15),
        (half, tip * 0.85, 0.68, 0.03, 0.25)
    ], 14, YARD, 0.43, ref=Z)

    r = mast_radius(z)
    post(0, MY, [
        (z - 0.067, r + 0.014, 0.63, 0.00, 0.51),
        (z + 0.067, r + 0.012, 0.48, 0.00, 0.30)
    ], 16, BUFF_DARK, 0.5)

    for s in (-1, 1):
        # A short welded pipe socket gives the yard a visible steel joint.
        rod(
            (s * (r - 0.010), MY, z),
            (s * 0.184, MY, z),
            root + 0.008, BUFF, 12, 0.45,
            r2=root + 0.006, wear=0.52, dirt=0.41, ref=Z
        )

        radial_web(
            (0, MY, z), (s, 0, 0),
            [(r - 0.024, -0.018),
             (0.325, -0.026),
             (r - 0.016, -0.193)],
            0.016, BUFF, 0.46
        )

for s in (-1, 1):
    rod(
        (s * 1.625, MY + 0.009, 5.663),
        (s * 0.041, MY + 0.009, 7.196),
        0.0065, WIRE, 6, 0.23, wear=0.19
    )
    rod(
        (s * 1.590, MY, 5.655),
        (s * 1.644, MY, 5.655),
        0.041, GALV, 8, 0.32,
        wear=0.51, rub=0.33, dirt=0.35
    )


# ---------------------------------------------------------------------------
# Whip aerials and insulated supports
# ---------------------------------------------------------------------------

for s in (-1, 1):
    x, y = s * 0.130, -13.220

    post(x, y, [
        (4.230, 0.0150, 0.27),
        (6.610, 0.0124, 0.12),
        (7.670, 0.0065, 0.24)
    ], 8, [DARK_STEEL, STEEL], 0.35)

    post(x, y, [
        (4.227, 0.0205, 0.47),
        (4.259, 0.0220, 0.43),
        (4.324, 0.0162, 0.25)
    ], 8, [GALV, RUBBER], 0.5)

    for z in (4.286, 5.548, 6.591):
        box(
            (s * 0.096, -13.196, z),
            (0.095, 0.068, 0.024),
            GALV, 0.48, wear=0.47, dirt=0.34
        )

    x = s * 0.850
    post(x, MY - 0.011, [
        (5.560, 0.0145, 0.44),
        (6.720, 0.0082, 0.22)
    ], 8, STEEL, 0.30)

    post(x, MY - 0.011, [
        (5.571, 0.023, 0.45),
        (5.653, 0.023, 0.32),
        (5.706, 0.016, 0.31)
    ], 8, [GALV, RUBBER], 0.35)


# ---------------------------------------------------------------------------
# Navigation lanterns, sealed optics and retaining cages
# ---------------------------------------------------------------------------

def lantern(x, y, bottom, height, radius, lens, detail,
            mounting=False, sides=14, cap_finish=BUFF_DARK):
    h, r = height, radius

    profile = [
        (bottom, r * 0.85, 0.43, 0.00, 0.58),
        (bottom + h * 0.051, r * 0.98, 0.63, 0.00, 0.48),
        (bottom + h * 0.174, r * 0.98, 0.45, 0.00, 0.40),
        (bottom + h * 0.212, r * 0.81, 0.19, 0.00, 0.30),
        (bottom + h * 0.700, r * 0.81, 0.11, 0.00, 0.15),
        (bottom + h * 0.746, r, 0.54, 0.00, 0.36),
        (bottom + h * 0.878, r * 0.975, 0.56, 0.00, 0.23),
        (bottom + h, r * 0.525, 0.36, 0.00, 0.16)
    ]

    post(
        x, y, profile, sides,
        [cap_finish, cap_finish, RUBBER, lens,
         RUBBER, cap_finish, cap_finish],
        detail, cap_mats=(DARK_STEEL, cap_finish),
        sharp=(1, 2, 3, 4, 5)
    )

    for j in range(3):
        a = TAU * j / 3.0 + math.pi / 2.0
        dx = math.cos(a) * r * 0.918
        dy = math.sin(a) * r * 0.918

        rod(
            (x + dx, y + dy, bottom + h * 0.142),
            (x + dx, y + dy, bottom + h * 0.799),
            0.0051 if r < 0.115 else 0.0066,
            GALV, 5, detail, wear=0.39, dirt=0.28
        )

    if mounting:
        rounded_box(
            (x, y + 0.047, bottom - 0.012),
            (0.294, 0.218, 0.029),
            0.025, 0.0, BUFF, detail, wear=0.57, dirt=0.51
        )

        box(
            (x, y + 0.134, bottom + 0.035),
            (0.146, 0.068, 0.126),
            BUFF_DARK, detail, wear=0.46, dirt=0.54
        )


mast_lights = [
    (4.38, RED),
    (4.80, CLEAR),
    (5.22, RED)
]

for z, optic in mast_lights:
    lantern(
        0, -13.332, z - 0.102, 0.226, 0.091,
        optic, 0.80, True, 14, BUFF_DARK
    )

lantern(
    0, MY, 6.965, 0.250, 0.100,
    CLEAR, 0.28, False, 16, DARK_STEEL
)

for s in (-1, 1):
    x, y = s * 1.45, -14.00

    post(x, y, [
        (3.460, 0.143, 0.75, 0.00, 0.80),
        (3.489, 0.146, 0.62, 0.00, 0.65),
        (3.504, 0.122, 0.56, 0.00, 0.51),
        (3.603, 0.115, 0.22, 0.00, 0.30),
        (3.621, 0.136, 0.54, 0.00, 0.48)
    ], 13, [DECK, DECK, CREAM_DARK, DARK_STEEL],
         1.0, sharp=(1, 2, 3))

    lantern(
        x, y, 3.591, 0.233, 0.143,
        GREEN if s < 0 else RED,
        1.0, False, 16, DARK_STEEL
    )


# ---------------------------------------------------------------------------
# Open-array radar, pedestal and drive saddle
# ---------------------------------------------------------------------------

radar_y = -14.780

post(0, radar_y, [
    (3.400, 0.078, 0.68, 0.00, 0.83),
    (3.425, 0.094, 0.78, 0.00, 0.76),
    (3.461, 0.094, 0.70, 0.00, 0.68),
    (3.475, 0.072, 0.52, 0.00, 0.54),
    (3.903, 0.070, 0.12, 0.00, 0.14),
    (3.939, 0.092, 0.37, 0.00, 0.30),
    (3.966, 0.093, 0.52, 0.00, 0.41),
    (3.985, 0.075, 0.42, 0.00, 0.43),
    (4.067, 0.073, 0.32, 0.00, 0.26)
], 14, [
    CREAM_DARK, CREAM_DARK, CREAM_DARK, CREAM,
    CREAM_DARK, CREAM_DARK, RUBBER, DARK_STEEL
], 1.0, sharp=(1, 2, 3, 5, 6, 7))

for i in range(4):
    a = math.pi * 0.5 * i

    radial_web(
        (0, radar_y, 3.451),
        (math.cos(a), math.sin(a), 0),
        [(0.060, 0.0), (0.093, 0.0), (0.063, 0.106)],
        0.011, CREAM_DARK, 1.0
    )

    a += math.pi * 0.25
    x = 0.080 * math.cos(a)
    y = radar_y + 0.080 * math.sin(a)
    bolt((x, y, 3.454), (x, y, 3.474), 0.010)

rounded_box(
    (0, radar_y, 4.034),
    (0.328, 0.184, 0.077),
    0.036, 0.0, CREAM_DARK, 1.0,
    wear=0.44, dirt=0.43
)

rounded_box(
    (0, radar_y, 4.110),
    (1.350, 0.210, 0.140),
    0.036, 0.012, CREAM, 1.0,
    wear=0.37, dirt=0.18
)


# ---------------------------------------------------------------------------
# Forward-facing horn with a continuous return through the bell
# ---------------------------------------------------------------------------

horn_x = -0.830
horn_y = -14.290
horn_z = 3.930

post(horn_x, horn_y, [
    (3.405, 0.077, 0.71, 0.00, 0.77),
    (3.446, 0.077, 0.66, 0.00, 0.65),
    (3.471, 0.056, 0.39, 0.00, 0.48),
    (3.807, 0.055, 0.25, 0.00, 0.28)
], 12, [CREAM_DARK, CREAM_DARK, CREAM],
     1.0, sharp=(1, 2))

box(
    (horn_x, horn_y, 3.796),
    (0.145, 0.158, 0.043),
    CREAM_DARK, 1.0, wear=0.51, dirt=0.51
)

for s in (-1, 1):
    box(
        (horn_x + s * 0.055, horn_y + 0.036, 3.847),
        (0.018, 0.110, 0.136),
        GALV, 1.0, wear=0.54, dirt=0.42
    )

turned((horn_x, -14.070, horn_z), -Y, [
    (0.000, 0.064, 0.27),
    (0.019, 0.082, 0.52),
    (0.115, 0.083, 0.36),
    (0.174, 0.071, 0.21),
    (0.250, 0.092, 0.14),
    (0.346, 0.151, 0.19),
    (0.416, 0.216, 0.46),
    (0.437, 0.223, 0.73),
    (0.444, 0.208, 0.58),
    (0.351, 0.137, 0.18),
    (0.256, 0.078, 0.12),
    (0.167, 0.045, 0.08)
], 22, [
    CREAM_DARK, CREAM, CREAM_DARK, CREAM, CREAM,
    CREAM, GALV, GALV, INNER, INNER, INNER
], 1.0, cap_mats=(DARK_STEEL, DARK_STEEL),
       sharp=(1, 2, 3, 7, 8), ref=Z, dirt=0.28)


# ---------------------------------------------------------------------------
# Aft worklight banks with sealed reflectors and roof feet
# ---------------------------------------------------------------------------

worklight_centres = (-1.13, 1.13)
worklight_offsets = (-0.22, -0.11, 0.0, 0.11, 0.22)

for cx in worklight_centres:
    rounded_box(
        (cx, -12.389, 3.563),
        (0.620, 0.173, 0.112),
        0.022, 0.008, CREAM_DARK, 1.0,
        axes=(X, Z, -Y), wear=0.54, dirt=0.43
    )

    for s in (-1, 1):
        box(
            (cx + s * 0.219, -12.388, 3.472),
            (0.063, 0.100, 0.045),
            DECK, 1.0, wear=0.64, dirt=0.74
        )

        bolt(
            (cx + s * 0.299, -12.386, 3.562),
            (cx + s * 0.321, -12.386, 3.562),
            0.0195, GALV, 1.0
        )

    for dx in worklight_offsets:
        x = cx + dx

        turned((x, -12.349, 3.560), Y, [
            (0.000, 0.0505, 0.38),
            (0.048, 0.0540, 0.56),
            (0.043, 0.0440, 0.25)
        ], 12, [DARK_STEEL, GALV], 1.0,
               cap_mats=(DARK_STEEL, REFLECTOR),
               sharp=(1, 2), ref=Z, dirt=0.29)


# ---------------------------------------------------------------------------
# Wire stays and forged tensioning hardware
# ---------------------------------------------------------------------------

fore_stations = [
    (0.710, -13.890, 5.540, 0.740, 0.810, 1.080),
    (1.430, -14.680, 4.490, 0.740, 0.810, 1.050),
    (1.960, -15.270, 3.730, 0.380, 0.420, 0.520)
]

aft_stations = [
    (0.890, -12.920, 5.130, 1.090, 0.240, 1.480),
    (1.780, -12.740, 3.940, 0.730, 0.170, 0.930)
]

additional_stay_envelope = (
    4.06, 2.51, 3.14, 0.0, -14.39, 5.02
)


def station_end(stations, side, forward):
    x, y, z, sx, sy, sz = stations[-1]
    return V((
        side * (x + sx * 0.5 - 0.008),
        y + (-1.0 if forward else 1.0) * (sy * 0.5 - 0.008),
        z - sz * 0.5
    ))


def turnbuckle_body(at, detail):
    # The octagonal opening is a genuine through-hole in a closed forging.
    start = len(vertices)

    outer = [
        (-0.014, 0.115), (0.014, 0.115),
        (0.024, 0.139), (0.024, 0.290),
        (0.014, 0.315), (-0.014, 0.315),
        (-0.024, 0.290), (-0.024, 0.139)
    ]
    inner = [
        (-0.006, 0.148), (0.006, 0.148),
        (0.013, 0.161), (0.013, 0.269),
        (0.006, 0.282), (-0.006, 0.282),
        (-0.013, 0.269), (-0.013, 0.161)
    ]

    def ring(outline, u_offset, wear, dirt):
        return [
            vert(at(t, u_offset, v_offset),
                 wear * random.uniform(0.83, 1.15), 0.12, dirt)
            for v_offset, t in outline
        ]

    outer_a = ring(outer, -0.0092, 0.57, 0.33)
    outer_b = ring(outer, 0.0092, 0.57, 0.33)
    inner_a = ring(inner, -0.0092, 0.41, 0.53)
    inner_b = ring(inner, 0.0092, 0.41, 0.53)

    bridge(outer_a, outer_b, GALV, detail, False)
    bridge(inner_b, inner_a, DARK_STEEL, detail, False)
    bridge(outer_b, inner_b, GALV, detail, False)
    bridge(inner_a, outer_a, GALV, detail, False)

    finish_component(start, True)


stay_records = []


def stay(sole, upper, family):
    sole, upper = V(sole), V(upper)
    direction = (upper - sole).normalized()
    horizontal = V((direction.x, direction.y, 0.0)).normalized()
    u = Z.cross(horizontal).normalized()
    v = direction.cross(u).normalized()

    pivot = sole + direction * (0.061 / direction.z)
    foot = V((pivot.x, pivot.y, sole.z + 0.010))
    axes = (u, v, direction)

    rounded_box(
        foot, (0.092, 0.101, 0.022), 0.013, 0.0,
        DECK, 1.0, axes=(u, horizontal, Z),
        wear=0.68, dirt=0.81
    )

    plate_origin = V((pivot.x, pivot.y, sole.z + 0.016))
    eye_outline = [
        (-0.037, 0.000), (0.037, 0.000),
        (0.028, 0.045), (0.012, 0.063),
        (-0.012, 0.063), (-0.028, 0.045)
    ]

    prism(
        [plate_origin + horizontal * h + Z * z - u * 0.009
         for h, z in eye_outline],
        u * 0.018, BUFF_DARK, 1.0,
        wear=0.63, dirt=0.64
    )

    for sign in (-1, 1):
        p = V((pivot.x, pivot.y, sole.z + 0.016))
        p += u * (sign * 0.033)
        bolt(p, p + Z * 0.016, 0.0090, GALV, 1.0)

    def at(t, a=0.0, b=0.0):
        return pivot + direction * t + u * a + v * b

    # Lower clevis pin and a pair of separate forged cheeks.
    rod(
        at(0, -0.029), at(0, 0.029),
        0.0114, STEEL, 6, 1.0,
        wear=0.68, rub=0.71, dirt=0.39
    )

    for sign in (-1, 1):
        box(
            at(0.024, sign * 0.0156),
            (0.012, 0.029, 0.076),
            GALV, 1.0, axes=axes, wear=0.56, dirt=0.43
        )

    rod(
        at(0.040), at(0.148),
        0.0115, THREAD, 6, 1.0,
        wear=0.35, rub=0.46, dirt=0.45
    )
    bolt(at(0.093), at(0.1155), 0.0176, STEEL, 1.0)

    turnbuckle_body(at, 1.0)

    rod(
        at(0.282), at(0.390),
        0.0114, THREAD, 6, 1.0,
        wear=0.37, rub=0.48, dirt=0.45
    )

    for sign in (-1, 1):
        box(
            at(0.389, sign * 0.0156),
            (0.012, 0.030, 0.069),
            GALV, 1.0, axes=axes,
            wear=0.55, dirt=0.39
        )

    rod(
        at(0.407, -0.029), at(0.407, 0.029),
        0.0117, STEEL, 6, 1.0,
        wear=0.72, rub=0.83, dirt=0.33
    )

    thimble = [
        (0.390, 0.000),
        (0.397, -0.017),
        (0.415, -0.023),
        (0.438, -0.017),
        (0.464, 0.000),
        (0.438, 0.017),
        (0.415, 0.023),
        (0.397, 0.017)
    ]

    tube_path(
        [at(t, 0, b) for t, b in thimble],
        0.0067, STEEL, 4, 1.0,
        ref=u, closed=True,
        wear=0.61, rub=0.89, dirt=0.24
    )

    eye_wire = [
        (0.380, 0.000),
        (0.387, -0.020),
        (0.406, -0.032),
        (0.428, -0.031),
        (0.455, -0.015),
        (0.475, 0.000),
        (0.450, 0.018),
        (0.419, 0.033),
        (0.393, 0.025)
    ]

    tube_path(
        [at(t, 0, b) for t, b in eye_wire],
        0.0059, WIRE, 5, 1.0,
        ref=u, closed=True,
        wear=0.32, rub=0.53, dirt=0.26
    )

    rod(
        at(0.459), at(0.519),
        0.0132, GALV, 7, 1.0, r2=0.0102,
        wear=0.48, rub=0.32, dirt=0.31
    )

    # Preserve the straight original corridor and stop the stay inside
    # its welded pickup ear instead of running it through the mast.
    socket_z = (6.455, 6.219, 6.460)[family]
    socket = sole + direction * ((socket_z - sole.z) / direction.z)

    rod(
        at(0.487), socket + direction * 0.021,
        0.0061 if family != 2 else 0.0054,
        WIRE, 6, 0.42, wear=0.16
    )

    rod(
        socket - direction * 0.073,
        socket + direction * 0.010,
        0.0108, GALV, 6, 0.39,
        r2=0.0140, wear=0.46, rub=0.44, dirt=0.41
    )

    # Radial lug spans the mast collar and the swaged eye.
    offset = V((socket.x, socket.y - MY, 0.0))
    radial = offset.normalized()
    tangent = Z.cross(radial).normalized()
    r = mast_radius(socket_z)
    inside = r - 0.016
    outside = offset.length + 0.019

    lug_center = (
        V((0, MY, socket_z)) +
        radial * ((inside + outside) * 0.5)
    )

    box(
        lug_center,
        (outside - inside, 0.028, 0.070),
        BUFF, 0.49, axes=(radial, tangent, Z),
        wear=0.57, dirt=0.52
    )

    stay_records.append((pivot, u, direction, socket, tangent))


fore_top = (0.0, -13.108, 6.594)
aft_top = (0.0, -13.122, 6.365)

for s in (-1, 1):
    fore_foot = station_end(fore_stations, s, True)
    aft_foot = station_end(aft_stations, s, False)

    stay(fore_foot, fore_top, 0)
    stay(aft_foot, aft_top, 1)

    sx, sy, sz, cx, cy, cz = additional_stay_envelope
    extra_foot = (
        cx + s * (sx * 0.5 - 0.008),
        cy - sy * 0.5 + 0.008,
        cz - sz * 0.5
    )
    stay(extra_foot, (s * 0.018, -13.152, 6.588), 2)

for za, zb in ((6.184, 6.294), (6.423, 6.517)):
    post(0, MY, [
        (za, mast_radius(za) + 0.012, 0.57, 0.00, 0.55),
        (zb, mast_radius(zb) + 0.012, 0.46, 0.00, 0.36)
    ], 16, BUFF_DARK, 0.46)


# ---------------------------------------------------------------------------
# Sagging overhead wire to the existing aft gantry connection
# ---------------------------------------------------------------------------

overhead_stations = [
    (0.05, -12.79, 6.48),
    (0.28, -12.18, 6.36),
    (0.51, -11.57, 6.25),
    (0.75, -10.96, 6.16),
    (0.98, -10.35, 6.09),
    (1.22, -9.74, 6.03),
    (1.45, -9.13, 6.00),
    (1.68, -8.52, 5.97),
    (1.92, -7.91, 5.97),
    (2.15, -7.30, 5.98),
    (2.39, -6.69, 6.01),
    (2.62, -6.08, 6.06),
    (2.85, -5.46, 6.12)
]

overhead_points = [V((-0.064, -13.095, 6.552))]
for a, b in zip(overhead_stations, overhead_stations[1:]):
    overhead_points.append((V(a) + V(b)) * 0.5)
overhead_points.append(V((2.966, -5.150, 6.165)))

tube_path(
    overhead_points, 0.0081, WIRE, 7, 0.20,
    ref=X, wear=0.20
)

for end, neighbour in (
    (overhead_points[0], overhead_points[1]),
    (overhead_points[-1], overhead_points[-2])
):
    d = (neighbour - end).normalized()
    rod(
        end - d * 0.004, end + d * 0.092,
        0.014, GALV, 8, 0.28,
        r2=0.0115, wear=0.44, rub=0.33, dirt=0.32
    )


# ---------------------------------------------------------------------------
# Electrical runs, bolted retaining clips and lamp branches
# ---------------------------------------------------------------------------

cable_heights = [
    [3.469, 3.595, 4.225, 4.395, 4.822,
     5.237, 5.515, 5.729, 6.425, 6.974],
    [3.469, 3.595, 4.225, 4.822, 5.237,
     5.515, 5.729, 6.425, 6.974]
]

cable_paths = []

for j, angle in enumerate((-2.45, -2.22)):
    path = []

    for i, z in enumerate(cable_heights[j]):
        a = angle + 0.012 * math.sin(i * 1.37 + j)
        r = mast_radius(z) + (0.0085 if j == 0 else 0.0080)

        if i == 0:
            r -= 0.016
        elif i == len(cable_heights[j]) - 1:
            r -= 0.012

        path.append(V((
            r * math.cos(a),
            MY + r * math.sin(a),
            z
        )))

    cable_paths.append(path)
    tube_path(
        path, 0.0098 if j == 0 else 0.0076,
        CABLE if j == 0 else RUBBER,
        6, 0.87, ref=Y, wear=0.14, dirt=0.23
    )

strap_heights = (3.612, 4.198, 4.773, 5.482, 6.124)

for i, z in enumerate(strap_heights):
    r = mast_radius(z)
    post(0, MY, [
        (z - 0.012, r + 0.011, 0.57, 0.06, 0.53),
        (z + 0.012, r + 0.011, 0.47, 0.04, 0.36)
    ], 16, GALV if i != 2 else BUFF_DARK, 0.87)

    a = -2.335
    radial = V((math.cos(a), math.sin(a), 0))
    tangent = Z.cross(radial)
    c = V((0, MY, z)) + radial * (r + 0.014)

    box(
        c, (0.066, 0.023, 0.029),
        GALV, 0.95, axes=(tangent, radial, Z),
        wear=0.59, dirt=0.56
    )

    bolt(
        c + radial * 0.006,
        c + radial * 0.021,
        0.0084, STEEL, 0.96
    )

for z, optic in mast_lights:
    a = -2.22
    r = mast_radius(z - 0.115) + 0.008
    start = V((
        r * math.cos(a),
        MY + r * math.sin(a),
        z - 0.115
    ))

    tube_path([
        start,
        (-0.083, -13.282, z - 0.143),
        (-0.054, -13.331, z - 0.150),
        (-0.035, -13.348, z - 0.092)
    ], 0.0071, CABLE, 6, 0.84,
       ref=X, wear=0.16, dirt=0.29)


# ---------------------------------------------------------------------------
# Anchor-ball halyard cleat, port side
# ---------------------------------------------------------------------------

cleat_z = 3.868
cleat_y = MY - 0.013

rounded_box(
    (0.148, cleat_y, cleat_z),
    (0.103, 0.176, 0.030),
    0.016, 0.0, BUFF_DARK, 1.0,
    axes=(Y, Z, X), wear=0.66, dirt=0.59
)

for s in (-1, 1):
    rod(
        (0.150, cleat_y, cleat_z + s * 0.041),
        (0.195, cleat_y, cleat_z + s * 0.048),
        0.0170, GALV, 7, 1.0,
        r2=0.014, wear=0.57, rub=0.43, dirt=0.39
    )

turned((0.192, cleat_y, cleat_z), Z, [
    (-0.121, 0.0075, 0.78, 0.64, 0.19),
    (-0.105, 0.0125, 0.68, 0.84, 0.16),
    (-0.039, 0.0160, 0.50, 0.92, 0.25),
    (0.039, 0.0160, 0.52, 0.93, 0.24),
    (0.105, 0.0125, 0.68, 0.84, 0.17),
    (0.121, 0.0075, 0.78, 0.61, 0.18)
], 8, STEEL, 1.0)

for s in (-1, 1):
    bolt(
        (0.155, cleat_y, cleat_z + s * 0.067),
        (0.173, cleat_y, cleat_z + s * 0.067),
        0.0094, STEEL, 1.0
    )


# ---------------------------------------------------------------------------
# Remaining close-range hardware
# ---------------------------------------------------------------------------

# The horn pivots on a fixed transverse axle between the support cheeks.
if room(28):
    rod(
        (horn_x - 0.076, horn_y + 0.038, 3.886),
        (horn_x + 0.076, horn_y + 0.038, 3.886),
        0.014, STEEL, 8, 1.0,
        wear=0.60, rub=0.66, dirt=0.38
    )

if room(40):
    for s in (-1, 1):
        bolt(
            (horn_x + s * 0.062, horn_y + 0.038, 3.886),
            (horn_x + s * 0.080, horn_y + 0.038, 3.886),
            0.019, GALV, 1.0
        )

# Flange fasteners on the port and starboard lantern pedestals.
if room(160):
    for s in (-1, 1):
        for j in range(4):
            a = TAU * (j + 0.5) / 4.0
            bx = s * 1.45 + 0.130 * math.cos(a)
            by = -14.0 + 0.130 * math.sin(a)
            bolt(
                (bx, by, 3.482), (bx, by, 3.503),
                0.0115, GALV, 1.0
            )

# Scanner saddle through-bolts.
if room(40):
    for s in (-1, 1):
        bolt(
            (s * 0.132, radar_y - 0.084, 4.026),
            (s * 0.132, radar_y - 0.101, 4.026),
            0.0094, GALV, 1.0
        )

# Clevis retaining nuts are fitted in matched pairs.
for i in range(3):
    if room(40):
        for record in (stay_records[i], stay_records[i + 3]):
            pivot, u, direction, socket, tangent = record
            bolt(
                pivot + u * 0.020,
                pivot + u * 0.033,
                0.0146, STEEL, 1.0
            )

# Short reinforcing collars at the most accessible climbing irons.
for z in rung_heights:
    if room(40):
        for s in (-1, 1):
            x = s * 0.071
            rod(
                (x, -13.006, z - 0.002),
                (x, -12.989, z - 0.001),
                0.0200, BUFF_DARK, 6, 1.0,
                wear=0.62, dirt=0.51
            )


# ---------------------------------------------------------------------------
# One still mesh, manifold shells and bake attributes
# ---------------------------------------------------------------------------

if triangle_count > LIMIT:
    raise RuntimeError(
        'HeronMast exceeds the triangle allowance: %d' % triangle_count
    )

if not (
    len(vertices) == len(surface_data) ==
    len(local_data) == len(extent_data) == len(plate_data)
):
    raise RuntimeError('Incomplete surface attribute data')

mesh = bpy.data.meshes.new('HeronMast')
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = face_smooth[i]

for edge in mesh.edges:
    if tuple(sorted(edge.vertices)) in sharp_edges:
        edge.use_edge_sharp = True

detail_attr = mesh.attributes.new(
    name='detail', type='FLOAT', domain='FACE'
)
detail_attr.data.foreach_set('value', face_details)

surface_attr = mesh.attributes.new(
    name='marine_surface', type='FLOAT_VECTOR', domain='POINT'
)
surface_attr.data.foreach_set(
    'vector', [v for item in surface_data for v in item]
)

position_attr = mesh.attributes.new(
    name='part_position', type='FLOAT_VECTOR', domain='POINT'
)
position_attr.data.foreach_set(
    'vector', [v for item in local_data for v in item]
)

extent_attr = mesh.attributes.new(
    name='part_extent', type='FLOAT_VECTOR', domain='POINT'
)
extent_attr.data.foreach_set(
    'vector', [v for item in extent_data for v in item]
)

plate_attr = mesh.attributes.new(
    name='plate_surface', type='FLOAT', domain='POINT'
)
plate_attr.data.foreach_set('value', plate_data)

# Recalculate consistent shell orientation, then verify each individual
# closed component by its signed volume in a local coordinate frame.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError('HeronMast contains an open or non-manifold edge')

if any(not edge.is_contiguous for edge in bm.edges):
    bm.free()
    raise RuntimeError('Inconsistent face winding in HeronMast')

unvisited = set(bm.faces)
shell_count = 0

while unvisited:
    first = unvisited.pop()
    stack = [first]
    shell = [first]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    stack.append(neighbour)
                    shell.append(neighbour)

    shell_count += 1
    reference = shell[0].verts[0].co.copy()
    six_volume = 0.0

    for f in shell:
        corners = [v.co - reference for v in f.verts]
        anchor = corners[0]

        for j in range(1, len(corners) - 1):
            six_volume += anchor.dot(
                corners[j].cross(corners[j + 1])
            )

    if abs(six_volume) < 1.0e-15:
        bm.free()
        raise RuntimeError('A closed component has zero enclosed volume')

    if six_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=shell)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()

mesh.calc_loop_triangles()
actual_triangles = len(mesh.loop_triangles)

if actual_triangles != triangle_count:
    raise RuntimeError(
        'Triangle accounting mismatch: %d / %d' %
        (actual_triangles, triangle_count)
    )

if actual_triangles > LIMIT:
    raise RuntimeError(
        'Final triangle allowance exceeded: %d' % actual_triangles
    )

for attr_name in (
    'detail', 'marine_surface', 'part_position',
    'part_extent', 'plate_surface'
):
    if mesh.attributes.get(attr_name) is None:
        raise RuntimeError('Missing bake attribute: ' + attr_name)

obj = bpy.data.objects.new('HeronMast', mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj['triangle_count'] = actual_triangles
obj['closed_shell_count'] = shell_count
obj['texture_resolution'] = 2048
obj['texture_set'] = 'HeronMast'
obj['coordinate_frame'] = 'Original vessel coordinates, Z up, bow -Y'
obj['finish'] = 'Weathered buff painted steel, Atlantic fishing service'

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
