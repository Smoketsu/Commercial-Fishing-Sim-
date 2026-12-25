import bpy
import bmesh
import mathutils
import math
import random

random.seed(481763)

V = mathutils.Vector
X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))
PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
exp = math.exp
sqrt = math.sqrt
CENTRELINE = .21
LIMIT = 15000
materials = []


# ---------------------------------------------------------------------------
# Object-space marine finishes
# ---------------------------------------------------------------------------

def material(name, colour, metallic, roughness, kind="paint", wear=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*colour, 1.0)
    tree = m.node_tree
    tree.nodes.clear()

    def node(t):
        return tree.nodes.new(t)

    def put(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = value
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            tree.links.new(value, socket)

    def op(operation, a, b=0.0, clamp=False):
        n = node("ShaderNodeMath")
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

    def div(a, b):
        return op('DIVIDE', a, b)

    def absolute(a):
        return op('ABSOLUTE', a)

    def maximum(a, b):
        return op('MAXIMUM', a, b)

    def minimum(a, b):
        return op('MINIMUM', a, b)

    def sine(a):
        return op('SINE', a)

    def cosine(a):
        return op('COSINE', a)

    def sq(a):
        return mul(a, a)

    def root(a):
        return op('SQRT', a)

    def mask(a, centre, width):
        return op('MULTIPLY', sub(a, sub(centre, width*.5)),
                  1.0/width, True)

    def inverse(a):
        return sub(1.0, a)

    def mix(a, b, fac):
        n = node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        put(n.inputs[0], fac)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def combine(x, y, z):
        n = node("ShaderNodeCombineXYZ")
        put(n.inputs[0], x)
        put(n.inputs[1], y)
        put(n.inputs[2], z)
        return n.outputs[0]

    def vop(operation, a, b):
        n = node("ShaderNodeVectorMath")
        n.operation = operation
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def scale_vector(a, scale):
        return vop('MULTIPLY', a, scale)

    def texture(vector, scale, detail=4.0, distortion=.0, rough=.635):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], vector)
        put(n.inputs["Scale"], scale)
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n

    def noise(vector, scale, detail=4.0, distortion=.0, rough=.635):
        return texture(vector, scale, detail, distortion, rough).outputs["Fac"]

    def tint(c, factor):
        return tuple(max(0.0, min(1.0, k*factor)) for k in c)

    def band(value, centre, radius, blur):
        return inverse(mask(absolute(sub(value, centre)), radius, blur))

    def rect(value, low, high, blur):
        return mul(mask(value, low, blur), inverse(mask(value, high, blur)))

    def union(values):
        values = list(values)
        if not values:
            return 0.0
        while len(values) > 1:
            values = [maximum(values[i], values[i+1])
                      if i+1 < len(values) else values[i]
                      for i in range(0, len(values), 2)]
        return values[0]

    def total(values):
        values = list(values)
        if not values:
            return 0.0
        while len(values) > 1:
            values = [add(values[i], values[i+1])
                      if i+1 < len(values) else values[i]
                      for i in range(0, len(values), 2)]
        return values[0]

    def ellipse(u, v, cx, cy, rx, ry, blur=.36):
        a = mul(sub(u, cx), 1.0/rx)
        b = mul(sub(v, cy), 1.0/ry)
        return inverse(mask(add(sq(a), sq(b)), 1.0, blur))

    def attribute(name):
        n = node("ShaderNodeAttribute")
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs["Fac"]

    def warp(coords, scale, amplitude, detail=3.0):
        t = texture(coords, scale, detail, .19, .65)
        offset = vop('SUBTRACT', t.outputs["Color"], (.5, .5, .5))
        return vop('ADD', coords, scale_vector(offset, amplitude))

    tc = node("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    sep = node("ShaderNodeSeparateXYZ")
    put(sep.inputs[0], co)
    px = sep.outputs[0]
    py = sub(sep.outputs[1], CENTRELINE)
    pz = sep.outputs[2]
    ay = absolute(py)

    geometry = node("ShaderNodeNewGeometry")
    normals = node("ShaderNodeSeparateXYZ")
    put(normals.inputs[0], geometry.outputs["Normal"])
    nx, ny, nz = normals.outputs[0], normals.outputs[1], normals.outputs[2]
    upward = mask(nz, .38, .63)

    macro = noise(co, .39, 4.0, .37)
    patch = noise(co, 2.73, 5.0, .43)
    grain = noise(co, 31.8, 3.0, .23)
    fine = noise(co, 159.0, 2.0, .18)
    runs = noise(scale_vector(co, (17.0, 17.0, .77)), 1.0, 4.0, .36)
    fleck = noise(co, 74.0, 3.0, .21)

    base = mix(tint(colour, .718), tint(colour, 1.173), macro)
    base = mix(base, tint(colour, 1.10), mul(mask(patch, .57, .12), .25))
    base = mix(base, tint(colour, .73), mul(grain, .14))
    rough = add(roughness-.078, mul(patch, .156))
    metal = metallic
    height = add(mul(grain, .56), mul(fine, .44))
    strength = .24
    distance = .0027
    grey_grime = mix((.125, .136, .119), (.305, .306, .257), patch)
    port = inverse(mask(py, -.13, .22))
    starboard = mask(py, .13, .22)
    edge_bump = None

    def drips(sources, horizontal, vertical):
        result = []
        drift = add(mul(sub(runs, .5), .018),
                    mul(sub(patch, .5), .029))
        for x0, top, length, width, opacity in sources:
            down = sub(top, vertical)
            taper = add(.23, mul(.77, inverse(mask(down, length*.50, length))))
            offset = absolute(add(sub(horizontal, x0), drift))
            across = inverse(mask(sub(offset, mul(taper, width)),
                                  0, width*1.39))
            along = mul(mask(down, -.006, .032),
                        inverse(mask(down, length*.73, length*.61)))
            result.append(mul(mul(across, along), opacity))
        drip_noise = noise(scale_vector(co, (84.0, 84.0, 1.2)),
                           1, 3, .31)
        intensity = add(.15, mul(mask(drip_noise, .43, .26), .85))
        return mul(union(result), intensity)

    def corrosion(sites, horizontal, vertical, seed_coord,
                  restriction, bow=False):
        footprints = []
        source_fields = []
        source_heights = []
        source_rises = []

        for centre, top, halfwidth, depth, rise in sites:
            dx = absolute(sub(horizontal, centre))
            lateral = inverse(mask(dx, halfwidth, halfwidth*.72))
            anchor_z = top
            if bow and centre < -5.9:
                slope = -.247 if centre > -8.4 else -.216
                anchor_z = add(top, mul(sub(horizontal, centre), slope))
            dz = absolute(sub(vertical, anchor_z))
            near = inverse(mask(dz, depth, depth*1.06))
            support = mul(lateral, near)
            footprints.append(mul(support, rise))
            source_fields.append(lateral)
            source_heights.append(mul(lateral, anchor_z))
            source_rises.append(mul(lateral, rise))

        influence = union(footprints)
        source_support = union(source_fields)
        weight_sum = maximum(total(source_fields), .0001)
        source_z = div(total(source_heights), weight_sum)
        source_lift = div(total(source_rises), weight_sum)

        def field_at(z, lift):
            coords = combine(horizontal, seed_coord, z)
            placement = noise(coords, 1.46, 2.0, .19, .59)
            secondary = noise(coords, 3.02, 1.0, .27, .57)
            place = add(add(mul(placement, .76), mul(secondary, .24)),
                        mul(lift, .110))
            gate = mask(place, .594, .009)
            warped = warp(coords, 12.6, (.054, .041, .051))
            torn_a = noise(warped, 10.45, 4.0, .0, .694)
            torn_b = noise(warped, 21.3, 4.0, .0, .681)
            shape = add(mul(torn_a, .72), mul(torn_b, .28))
            weighted = add(mul(place, .55), mul(shape, .45))
            return weighted, gate, warped

        field, gate, warped = field_at(vertical, influence)
        allowed = mul(restriction, mask(influence, .123, .013))
        allowed = mul(allowed, gate)

        small_scale = noise(warped, 106.0, 2.0, .24, .70)
        field = add(field, mul(sub(small_scale, .5), .035))
        flake = mul(allowed, mask(field, .583, .0055))
        fringe_field = mul(allowed, mask(field, .566, .005))
        edge_field = mul(allowed, mask(field, .556, .0045))

        scale_n = noise(warped, 38.7, 4.0, .49, .68)
        umber = mix((.040, .020, .010), (.110, .050, .026), scale_n)
        dry_scale = mask(noise(warped, 7.6, 3, .18), .553, .108)
        umber = mix(umber, (.075, .035, .018), mul(dry_scale, .55))
        oxide = mix((.213, .081, .021), (.387, .159, .049), scale_n)
        fringe_break = mask(noise(warped, 18.1, 3, .17), .481, .084)
        fringe = mul(mul(fringe_field, inverse(flake)), fringe_break)
        primer = mul(edge_field, inverse(fringe_field))
        primer = mul(primer, .84)

        crumb_region = mul(allowed, mask(field, .548, .012))
        crumbs = mul(crumb_region, mask(small_scale, .640, .014))
        crumbs = mul(crumbs, inverse(fringe_field))
        flake = maximum(flake, crumbs)

        source_value, source_gate, source_warp = field_at(source_z, source_lift)
        source_detail = noise(source_warp, 106, 2, .24, .70)
        source_value = add(source_value, mul(sub(source_detail, .5), .035))
        source_flake = mul(source_gate, mask(source_value, .579, .008))
        source_flake = mul(source_flake, source_support)
        down = sub(source_z, vertical)
        run_coords = combine(horizontal, seed_coord, source_z)
        length = add(.10, mul(mask(noise(run_coords, 4.3, 2, .41),
                                    .5, .38), .60))
        opacity = add(.15, mul(mask(noise(run_coords, 8.1, 2, .24),
                                      .5, .38), .30))
        streak_coords = combine(mul(horizontal, 98.0),
                                mul(seed_coord, 83.0),
                                mul(vertical, .92))
        streak_noise = noise(streak_coords, 1, 2, .29, .58)
        narrow = mask(streak_noise, .515, .120)
        fade = inverse(mask(div(down, length), .51, .96))
        streak = mul(source_flake, mask(down, .002, .005))
        streak = mul(streak, mul(fade, narrow))
        streak = mul(mul(streak, opacity), restriction)

        raised = mul(edge_field, inverse(mask(field, .571, .005)))
        relief = add(mul(raised, .93),
                     mul(flake, add(-.39, mul(scale_n, .22))))
        return flake, fringe, primer, umber, oxide, streak, relief

    def apply_corrosion(col, rgh, met, result):
        flake, fringe, primer, scale, oxide, streak, relief = result
        stain = mix((.318, .199, .073), (.519, .369, .176), patch)
        col = mix(col, stain, streak)
        col = mix(col, (.524, .495, .370), primer)
        col = mix(col, oxide, fringe)
        col = mix(col, scale, flake)
        rgh = add(rgh, mul(maximum(flake, fringe), .182))
        met = mul(met, inverse(mul(flake, .89)))
        return col, rgh, met, relief

    def roller_patch(horizontal, vertical, x0, x1, z0, z1,
                     seed, shade, opacity):
        rough_edges = noise(combine(horizontal, seed, vertical),
                            13.8, 4, .71)
        bristles = noise(combine(mul(horizontal, 3.7), seed,
                                 mul(vertical, 89.0)), 1, 3, .33)
        wu = add(horizontal,
                 add(mul(sub(rough_edges, .5), .089),
                     mul(sub(bristles, .5), .021)))
        wv = add(vertical,
                 add(mul(sub(rough_edges, .5), .059),
                     mul(sub(grain, .5), .012)))
        region = mul(rect(wu, x0, x1, .022),
                     rect(wv, z0, z1, .018))
        amount = mul(region, mul(opacity, add(.69, mul(bristles, .51))))
        return shade, amount

    if kind in {'paint', 'hull', 'deck', 'steel', 'spar', 'alloy',
                'skiff', 'trim', 'engine'}:
        salt = mask(add(mul(fine, .62), mul(patch, .38)), .666, .108)
        dirt = mask(add(mul(patch, .56), mul(macro, .44)), .569, .18)
        base = mix(base, tint(colour, .47), mul(dirt, .24*wear))
        base = mix(base, (.715, .711, .635), mul(salt, .15*wear))

    if kind in {'paint', 'hull'}:
        chalk = noise(co, 7.65, 4.0, .33)
        grey = mask(add(mul(runs, .34), mul(patch, .66)), .582, .214)
        base = mix(base, (.443, .451, .396), mul(grey, .205))
        base = mix(base, (.749, .729, .625),
                   mul(mask(chalk, .561, .169), .129))
        base = mix(base, (.345, .369, .329),
                   mul(mul(inverse(mask(pz, 1.29, 2.05)), .319),
                       add(.64, mul(patch, .62))))
        rough = add(rough, mul(chalk, .041))
        wash = noise(scale_vector(co, (47.0, 47.0, .67)), 1, 3, .39)
        washed = mul(mask(wash, .589, .177), mask(runs, .466, .276))
        base = mix(base, (.329, .347, .305), mul(washed, .104))

    if kind == 'paint':
        side = mask(ay, 1.50, .44)
        trunk = inverse(mask(pz, 2.55, .125))
        name_clear = mul(side, mul(rect(px, -4.52, -3.22, .15),
                                   rect(pz, 1.20, 1.86, .13)))
        printable = inverse(name_clear)

        for x0, x1, z0, z1, seed, shade, amount, direction in (
                (-3.043, -1.845, 1.113, 1.742, 1.79,
                 (.612, .628, .558), .69, port),
                (-1.123, -.109, .954, 1.665, 4.21,
                 (.718, .707, .614), .61, starboard),
                (-4.253, -3.152, 2.760, 3.161, 9.48,
                 (.658, .677, .597), .52, port),
                (-2.459, -1.725, 2.826, 3.127, 11.16,
                 (.736, .724, .632), .53, starboard),
                (.121, .748, .811, 1.174, 6.87,
                 (.572, .591, .515), .59, port)):
            c, fac = roller_patch(px, pz, x0, x1, z0, z1,
                                  seed, shade, amount)
            base = mix(base, c, mul(mul(fac, direction), side))

        side_sources = []
        for x, w, z, length in (
                (-4.037, .875, 3.334, .496),
                (-3.063, .957, 3.334, .315),
                (-2.065, .917, 3.334, .515),
                (-1.036, .525, 3.538, .289),
                (-2.918, .535, 1.943, .480),
                (-1.495, .535, 1.943, .361)):
            side_sources.extend([
                (x-w*.43, z, length, .032, .59),
                (x+w*.43, z, length*.76, .025, .46)])
        side_sources.extend([
            (-4.145, 3.098, .446, .033, .59),
            (-2.845, 3.098, .326, .026, .45),
            (-1.605, 3.098, .354, .025, .51),
            (-1.409, 4.003, .515, .030, .51),
            (-.679, 3.968, .399, .028, .50),
            (.744, 2.084, .702, .038, .71),
            (.114, 2.080, .515, .029, .57),
            (.746, 1.007, .332, .027, .57),
            (-.675, 2.936, .289, .024, .55),
            (-4.371, 4.426, .451, .031, .58),
            (-2.512, 4.451, .305, .029, .41),
            (-.646, 4.432, .382, .024, .45)])
        streaks = mul(side, drips(side_sources, px, pz))
        front_sources = []
        for y in (-.699, 0, .699):
            front_sources.extend([
                (y-.270, 3.339, .432+.122*cos(6*y), .025, .61),
                (y+.270, 3.339, .315+.070*sin(5*y), .021, .53)])
        front_grime = mul(inverse(mask(px, -4.81, .37)),
                          drips(front_sources, py, pz))
        rear_sources = [
            (-1.263, 3.376, .417, .026, .63),
            (-.318, 3.376, .276, .023, .52),
            (.321, 3.376, .398, .024, .45),
            (1.263, 3.376, .326, .023, .51),
            (-.356, 2.103, .713, .036, .58),
            (.356, 2.103, .560, .029, .53),
            (-1.260, 2.487, .778, .030, .54)]
        rear_grime = mul(mask(px, -.61, .17), drips(rear_sources, py, pz))
        streaks = union([streaks, front_grime, rear_grime])
        base = mix(base, grey_grime, mul(mul(streaks, printable), .60))

        side_seam = mask(cosine(mul(add(px, .249), TAU/2.44)),
                         .99952, .00070)
        plate_joint = mask(cosine(mul(add(pz, .309), TAU/1.218)),
                           .9988, .0017)
        seam = mul(maximum(side_seam, plate_joint), side)
        wave = cosine(mul(add(px, .249), TAU/1.22))
        hollow = mul(sub(1.0, wave), add(.48, mul(macro, .47)))
        hollow = mul(hollow, add(.66, mul(patch, .37)))
        form = mul(side, mul(printable, add(mul(hollow, -.49),
                                            mul(seam, .135))))
        height = add(mul(height, .20), form)
        base = mix(base, (.431, .447, .399), mul(seam, .094))

        lower_edge = mul(band(pz, .748, .050, .037),
                         band(px, .421, .377, .072))
        upper_sill = mul(band(pz, 2.654, .035, .043),
                         band(px, -1.036, .437, .059))
        door_edges = mul(union([band(px, .067, .017, .021),
                                band(px, .777, .017, .021)]),
                         rect(pz, .752, 2.378, .045))
        rim = union([lower_edge, upper_sill, mul(door_edges, .79),
                     mul(band(pz, 2.503, .028, .041), .48)])
        chips = mul(mul(side, mask(rim, .32, .13)),
                    mask(add(mul(grain, .56), mul(fleck, .44)),
                         .568, .013))
        base = mix(base, (.213, .232, .207), chips)
        metal = add(metal, mul(chips, .43))
        height = sub(height, mul(chips, .135))

        side_seed = add(12.47, mul(starboard, 21.31))
        hinges_low = [
            (.099, 2.078, .091, .077, 1.0),
            (.743, 2.086, .067, .069, .89),
            (.100, 1.039, .078, .062, .86),
            (.741, 1.045, .058, .052, .79)]
        hinges_high = [
            (-1.408, 3.985, .081, .076, .94),
            (-.668, 3.978, .073, .053, .85),
            (-4.145, 3.096, .070, .040, .78),
            (-2.845, 3.096, .061, .048, .83),
            (-1.605, 3.096, .073, .052, .87)]
        low_result = corrosion(hinges_low, px, pz, side_seed, mul(side, trunk))
        high_result = corrosion(hinges_high, px, pz, side_seed,
                                 mul(side, inverse(trunk)))
        base, rough, metal, low_relief = apply_corrosion(
            base, rough, metal, low_result)
        base, rough, metal, high_relief = apply_corrosion(
            base, rough, metal, high_result)
        edge_bump = add(low_relief, high_relief)
        strength = .44
        distance = .0074

    elif kind == 'hull':
        side = mask(ay, .48, .61)
        bow_plain = mul(rect(px, -7.73, -6.70, .15),
                        rect(pz, 1.145, 2.003, .15))
        transom_face = mul(mask(px, 8.772, .107), mask(nx, .74, .21))
        transom_plain = mul(transom_face,
                            mul(inverse(mask(ay, 1.52, .13)),
                                rect(pz, .602, 1.337, .105)))
        clear = inverse(maximum(bow_plain, transom_plain))

        for x0, x1, z0, z1, seed, shade, amount, direction in (
                (-4.277, -2.056, .576, 1.462, 3.37,
                 (.649, .653, .578), .72, port),
                (.026, 2.146, .317, 1.127, 8.69,
                 (.592, .618, .561), .68, starboard),
                (4.821, 6.312, .649, 1.337, 16.84,
                 (.683, .672, .577), .63, port)):
            c, fac = roller_patch(px, pz, x0, x1, z0, z1,
                                  seed, shade, amount)
            fac = mul(mul(fac, direction), clear)
            base = mix(base, c, fac)
            rough = add(rough, mul(fac, .041))

        scupper_sources = []
        scupper_flakes = []
        for i, x in enumerate((.390, 1.610, 2.830, 4.050,
                               5.270, 6.490, 7.710)):
            top = (.716, .714, .713, .724, .731, .749, .770)[i]
            length = (.553, .423, .592, .365, .601, .527, .658)[i]
            scupper_sources.extend([
                (x-.164, top, length, .053, .65),
                (x+.164, top, length*.72, .043, .57),
                (x+.018, top-.011, length*.49, .086, .36)])
            scupper_flakes.extend([
                (x-.161, top, .061+.011*(i % 3), .053, .96),
                (x+.163, top+.003, .054, .046+.009*(i % 2), .87)])

        rail_sources = [
            (-8.760, 2.952, 1.014, .049, .88),
            (-7.970, 2.769, .771, .041, .67),
            (-6.420, 2.391, 1.264, .065, .93),
            (-5.470, 2.153, .822, .032, .57),
            (-4.350, 1.962, .733, .036, .59),
            (-2.759, 1.746, .736, .030, .51),
            (.846, 1.527, .585, .027, .47),
            (1.000, 1.495, .626, .033, .50),
            (2.220, 1.460, .642, .034, .61),
            (4.660, 1.451, .786, .041, .67),
            (6.674, 1.479, .541, .034, .65),
            (7.100, 1.491, .972, .055, .81),
            (8.320, 1.514, .712, .034, .65)]
        grime = mul(side, drips(scupper_sources+rail_sources, px, pz))
        base = mix(base, grey_grime, mul(mul(grime, clear), .625))
        broad = noise(scale_vector(co, (4.2, 5.0, .69)), 1, 4, .24)
        under_cap = mul(inverse(mask(pz, 1.586, .51)), mask(pz, .251, .174))
        base = mix(base, (.273, .288, .250),
                   mul(mul(mul(mask(broad, .618, .175), dirt), under_cap), .16))

        rail_flakes = [
            (-8.792, 2.893, .108, .086, .94),
            (-7.970, 2.751, .056, .046, .84),
            (-6.472, 2.333, .071, .053, .98),
            (-6.361, 2.308, .056, .040, .92),
            (-5.470, 2.112, .087, .053, .87),
            (-4.350, 1.919, .069, .049, .85),
            (1.000, 1.445, .058, .052, .72),
            (2.220, 1.409, .081, .059, .90),
            (4.660, 1.397, .068, .052, .87),
            (7.100, 1.435, .130, .081, .96),
            (8.320, 1.475, .075, .054, .83)]
        rust_seed = add(2.34, mul(starboard, 14.18))
        rail_limit = mul(clear, maximum(side, inverse(mask(px, -8.31, .22))))
        scupper_limit = mul(clear, side)
        rail_result = corrosion(rail_flakes, px, pz, rust_seed,
                                rail_limit, True)
        scupper_result = corrosion(scupper_flakes, px, pz,
                                   add(rust_seed, 9.431), scupper_limit)
        base, rough, metal, rail_relief = apply_corrosion(
            base, rough, metal, rail_result)
        base, rough, metal, scupper_relief = apply_corrosion(
            base, rough, metal, scupper_result)
        edge_bump = add(rail_relief, scupper_relief)

        rng = random.Random(819427)
        rubber_tracks = []
        abrasion_tracks = []
        scuff_groups = [
            (-5.863, 1.160, .785, .278, 22, .91, -.049),
            (-2.759, .540, .320, .082, 3, .40, .023),
            (.846, .428, .542, .139, 13, .75, -.026),
            (4.465, .478, .334, .085, 2, .34, .009),
            (6.674, .928, .703, .223, 18, .88, .031)]
        track_warp = noise(scale_vector(co, (3.63, 4.2, 8.6)), 1, 3, .64)
        torn_track = noise(scale_vector(co, (8.4, 8.4, 102.0)), 1, 3, .59)
        pressure_noise = noise(scale_vector(co, (2.92, 3.7, 37.0)), 1, 3, .49)
        warped_z = add(pz, mul(sub(track_warp, .5), .017))

        for cx, cz, span, spread, count, force, slope in scuff_groups:
            for i in range(count):
                length = span*rng.uniform(.26, 1.0)
                midx = cx+rng.uniform(-.21, .21)*span
                midz = cz+rng.uniform(-.50, .50)*spread
                tilt = slope+rng.uniform(-.033, .033)
                radius = rng.uniform(.0016, .0083)
                if i % 7 == 0:
                    radius *= 1.51
                track_z = add(midz, mul(sub(px, midx), tilt))
                track_z = add(track_z, mul(sub(torn_track, .5),
                                           rng.uniform(.002, .010)))
                along = rect(px, midx-length*.5, midx+length*.5,
                             rng.uniform(.012, .081))
                across = band(warped_z, track_z, radius,
                              min(.0031, radius*.82))
                breakage = mask(torn_track, rng.uniform(.32, .49), .114)
                mark = mul(mul(along, across), breakage)
                mark = mul(mark, force*rng.uniform(.41, 1.0))
                if i % 6 == 4:
                    abrasion_tracks.append(mark)
                else:
                    rubber_tracks.append(mark)

        for x0, x1, z0, tilt, width, opacity in (
                (-4.628, -3.196, .686, -.009, .0048, .61),
                (-3.789, -1.204, .661, .003, .0033, .47),
                (-1.583, .231, .536, -.014, .0051, .58),
                (1.319, 3.527, .506, .009, .0044, .67),
                (2.635, 4.148, .477, -.007, .0028, .45),
                (4.891, 6.041, .623, -.012, .0047, .59),
                (5.611, 7.806, .649, .013, .0031, .56)):
            z = add(z0, mul(sub(px, x0), tilt))
            line = mul(rect(px, x0, x1, .083),
                       band(warped_z, z, width, .0022))
            line = mul(line, mask(torn_track, .437, .133))
            abrasion_tracks.append(mul(line, opacity))

        rubber = mul(union(rubber_tracks), mul(port, clear))
        rubber = mul(rubber, add(.42, mul(pressure_noise, .80)))
        abrasions = mul(union(abrasion_tracks), mul(port, clear))
        base = mix(base, (.017, .021, .018), rubber)
        base = mix(base, (.171, .187, .167), abrasions)
        exposed = mul(abrasions, mask(grain, .524, .139))
        base = mix(base, (.309, .326, .295), mul(exposed, .76))
        metal = add(metal, mul(exposed, .43))
        rough = sub(rough, mul(rubber, .145))
        height = sub(height, mul(abrasions, .34))

        frame_wave = cosine(mul(add(px, .220), TAU/1.22))
        sheet_wave = cosine(mul(add(pz, .366), TAU/1.105))
        dents = mul(sub(1.0, frame_wave), add(.31, mul(macro, .63)))
        dents = mul(dents, add(.64, mul(sheet_wave, .26)))
        dents = mul(dents, add(.68, mul(patch, .37)))
        seam_x = mask(cosine(mul(add(px, .220), TAU/3.66)),
                      .99980, .00038)
        seam_z = mask(cosine(mul(add(pz, .366), TAU/1.105)),
                      .99910, .00165)
        seams = maximum(seam_x, seam_z)
        plating = mul(mask(ay, 1.048, .677), clear)
        height = add(mul(height, .156),
                     mul(plating, add(mul(dents, -.97), mul(seams, .187))))
        base = mix(base, (.421, .435, .391), mul(mul(seams, plating), .091))

        low_stern = mul(transom_face, mul(clear, mask(pz, .172, .094)))
        joint_z = add(.504, mul(sub(patch, .5), .0035))
        stern_joint = mul(low_stern, band(pz, joint_z, .0058, .004))
        seam_shadow = mul(low_stern, band(pz, joint_z, .014, .016))
        base = mix(base, (.238, .255, .226), mul(seam_shadow, .21))
        height = add(height, mul(stern_joint, .212))

        stern_drips = drips([
            (-1.697, 1.365, .983, .041, .68),
            (1.625, 1.355, .863, .032, .56),
            (-1.971, 1.286, .763, .027, .52),
            (1.920, 1.237, .812, .024, .46),
            (-.819, .524, .318, .031, .39),
            (.413, .514, .271, .020, .31),
            (1.187, .506, .329, .026, .45)], py, pz)
        base = mix(base, grey_grime, mul(mul(stern_drips, low_stern), .62))

        stern_noise = noise(scale_vector(co, (6.0, 7.5, 113.0)),
                            1, 3, .45)
        stern_warp = add(pz, mul(sub(track_warp, .5), .013))
        stern_marks = []
        for a, b, h, slope, radius, opacity in (
                (-1.956, -.719, .379, .012, .0081, .73),
                (-1.637, -.458, .411, -.006, .0041, .54),
                (-.226, 1.247, .327, .017, .0062, .61),
                (.712, 1.916, .427, -.019, .0093, .72),
                (1.352, 2.008, .561, -.014, .0041, .52),
                (-1.973, -1.371, .731, .025, .0054, .51)):
            z = add(h, mul(sub(py, a), slope))
            mark = mul(rect(py, a, b, .074),
                       band(stern_warp, z, radius, .0032))
            mark = mul(mark, mask(stern_noise, .431, .136))
            stern_marks.append(mul(mark, opacity))
        stern_scuff = mul(low_stern, union(stern_marks))
        base = mix(base, (.080, .086, .074), stern_scuff)
        base = mix(base, (.241, .259, .231),
                   mul(stern_scuff, mask(grain, .551, .105)))
        height = sub(height, mul(stern_scuff, .191))
        rough = sub(rough, mul(stern_scuff, .081))
        strength = .56
        distance = .0112

        edge = add(pz, mul(sub(fine, .5), .005))
        bottom = mix((.009, .008, .006), (.039, .030, .021), macro)
        bottom = mix(bottom, (.018, .016, .012), mul(patch, .54))
        bottom = mix(bottom, (.047, .038, .025), mul(grain, .167))
        paint_edge = mask(edge, .005, .008)
        base = mix(bottom, base, paint_edge)
        rough = add(mul(inverse(paint_edge), .687), mul(paint_edge, rough))
        metal = mul(metal, paint_edge)
        edge_bump = mul(edge_bump, paint_edge)

        aft = mask(px, 3.51, 7.14)
        tidal = noise(scale_vector(co, (.71, .84, 4.37)), 1, 5, .35)
        fringe = noise(scale_vector(co, (6.7, 6.7, 21.5)), 1, 4, .49)
        scum_height = add(.119, add(mul(aft, .052),
                                    mul(sub(tidal, .5), .169)))
        scum_height = add(scum_height, mul(sub(fringe, .5), .077))
        scum = mul(mask(pz, -.030, .037),
                   inverse(mask(sub(pz, scum_height), 0, .051)))
        scum = mul(scum, add(.38, mul(patch, .79)))
        brown = mix((.063, .039, .016), (.245, .180, .081), grain)
        base = mix(base, brown, mul(scum, .81))
        high_tide = band(sub(pz, scum_height), -.009, .018, .033)
        base = mix(base, (.200, .149, .072),
                   mul(mul(high_tide, mask(fringe, .405, .27)), .35))
        weed_centre = add(-.037, mul(sub(tidal, .5), .067))
        weed_width = add(.011, mul(aft, .026))
        weed_width = add(weed_width, mul(sub(fringe, .36), .062))
        weed = inverse(mask(sub(absolute(sub(pz, weed_centre)), weed_width),
                            0.0, .021))
        weed = mul(weed, mask(add(mul(patch, .51), mul(fringe, .49)),
                              .419, .195))
        weed_colour = mix((.012, .025, .009), (.109, .133, .033), grain)
        base = mix(base, weed_colour, mul(weed, .91))
        rough = sub(rough, mul(weed, .198))
        height = add(height, mul(mul(weed, grain), .54))

    elif kind == 'trim':
        sun = mul(upward, add(.35, mul(patch, .65)))
        base = mix(base, (.407, .093, .062), mul(sun, .69))
        chalk = mask(add(mul(patch, .58), mul(grain, .42)), .552, .16)
        base = mix(base, (.361, .090, .067), mul(chalk, .34))

        edge_coord = attribute("rail_edge")
        outer_edge = mask(edge_coord, .645, .178)
        work = maximum(mul(port, mask(px, -.41, 1.74)),
                       mask(px, 7.69, 1.33))

        disturbed = warp(co, 13.4, (.047, .035, .031))
        fracture = noise(disturbed, 10.3, 4, .0, .71)
        edge_grain = noise(disturbed, 62.0, 3, .21, .69)
        torn = add(mul(fracture, .81), mul(edge_grain, .19))
        cluster = noise(scale_vector(co, (1.91, 2.54, 3.3)),
                        1.0, 3, .36)
        cluster_gate = mask(add(cluster, mul(work, .031)), .550, .046)
        chip_field = add(mul(torn, .74), mul(cluster, .26))
        threshold = sub(.614, mul(work, .022))
        active = mul(outer_edge, cluster_gate)
        chips = mul(active, mask(chip_field, threshold, .006))
        primer = mul(active,
                     mul(mask(chip_field, sub(threshold, .011), .006),
                         inverse(chips)))
        exposed_steel = mix((.082, .094, .090), (.178, .195, .184), grain)
        base = mix(base, (.247, .252, .230), mul(primer, .83))
        base = mix(base, exposed_steel, chips)
        metal = add(metallic, mul(chips, .61))

        rope_contacts = union([
            band(px, -6.420, .178, .183),
            band(px, -5.863, .174, .171),
            band(px, -2.759, .112, .143),
            band(px, .846, .149, .171),
            band(px, 2.220, .165, .203),
            band(px, 4.465, .161, .178),
            band(px, 6.674, .208, .217),
            band(px, 7.100, .240, .203),
            mul(mask(px, 8.752, .178), band(ay, 1.551, .430, .47))])
        rope_contacts = mul(rope_contacts, inverse(mask(pz, 3.57, .52)))
        rope_contacts = mul(rope_contacts, mask(edge_coord, .310, .210))
        burn_noise = noise(scale_vector(co, (4.4, 18.0, 45.0)),
                           1, 3, .46)
        burn = mul(rope_contacts, mask(add(mul(patch, .36),
                                          mul(burn_noise, .64)), .425, .195))
        steel_wear = mul(rope_contacts,
                         mask(add(mul(torn, .49), mul(edge_coord, .51)),
                              .681, .019))
        base = mix(base, (.035, .029, .021), mul(burn, .80))
        base = mix(base, (.192, .215, .205), steel_wear)
        metal = maximum(metal, mul(steel_wear, .84))
        rough = add(rough, mul(sun, .111))
        rough = sub(rough, mul(burn, .173))
        rough = sub(rough, mul(steel_wear, .133))
        height = sub(height, mul(chips, .47))
        edge_bump = sub(mul(primer, .69), mul(chips, .38))
        strength = .34
        distance = .0036

    elif kind == 'deck':
        wet = mask(add(mul(macro, .52), mul(patch, .48)), .518, .147)
        puddles = mul(wet, mask(patch, .462, .239))
        base = mix(base, tint(colour, .264), mul(puddles, .85))
        rough = sub(rough, mul(puddles, .344))
        walk = maximum(band(ay, 2.165, .296, .315),
                       mul(band(ay, 1.642, .386, .368),
                           mask(px, .76, .85)))
        walk = maximum(walk, mul(band(px, 3.625, .334, .535),
                                  mask(pz, .71, .14)))
        walk = mul(walk, add(.37, mul(grain, .78)))
        base = mix(base, (.242, .262, .231), mul(walk, .71))
        bare = mul(walk, mask(add(mul(patch, .51), mul(fleck, .49)),
                              .562, .136))
        base = mix(base, (.171, .178, .154), mul(bare, .82))
        metal = add(metallic, mul(bare, .43))
        scratches = noise(scale_vector(co, (3.8, 81.0, 9.0)), 1, 3, .34)
        scratch = mul(walk, mask(scratches, .679, .061))
        base = mix(base, (.307, .310, .271), mul(scratch, .47))
        scales = mul(mask(fleck, .716, .052), mask(px, 1.46, .83))
        scales = mul(scales, mask(patch, .425, .21))
        base = mix(base, (.484, .548, .508), mul(scales, .79))
        oil = ellipse(px, py, 1.888, -.362, 1.115, 1.542, 1.0)
        oil = mul(oil, mask(add(mul(patch, .64),
                                 mul(macro, .36)), .446, .209))
        oil = mul(oil, inverse(mask(pz, 1.41, .37)))
        base = mix(base, (.019, .025, .021), mul(oil, .84))
        rough = sub(rough, mul(oil, .169))
        height = add(height, mul(scales, .44))
        height = sub(height, mul(walk, .24))
        strength = .49
        distance = .0047

    elif kind == 'spar':
        base = mix(base, (.566, .422, .224), mul(macro, .56))
        bands = union([band(px, xx, radius, radius*.77)
                       for xx, radius in ((1.7, .26), (2.01, .18),
                                          (2.28, .12), (5.70, .15),
                                          (6.912, .132), (7.316, .188),
                                          (7.516, .136))])
        chip = mask(add(mul(grain, .51), mul(patch, .49)), .633, .035)
        chip = maximum(mul(chip, .59),
                       mul(bands, mask(grain, .535, .049)))
        base = mix(base, (.153, .135, .089), mul(chip, .78))
        base = mix(base, (.095, .078, .046),
                   mul(mul(bands, mask(patch, .427, .24)), .63))
        wire_rub = noise(scale_vector(co, (2.4, 33.0, 5.3)), 1, 3, .34)
        grease = mul(mask(wire_rub, .625, .105),
                     add(.22, mul(bands, .74)))
        base = mix(base, (.031, .030, .022), mul(grease, .77))
        height = sub(height, mul(chip, .43))
        metal = add(metallic, mul(chip, .32))
        rough = sub(rough, mul(grease, .22))
        distance = .0037

    elif kind in {'steel', 'fitting', 'anchor'}:
        oxidation = mask(add(mul(patch, .52), mul(grain, .48)),
                         .624, .125)
        base = mix(base, (.092, .091, .072), mul(oxidation, .55*wear))
        rough = sub(rough, mul(mask(grain, .58, .23), .091))
        distance = .0021

        if kind == 'fitting':
            locations = [
                (-8.802, 2.596, .137, .313, .96),
                (-6.420, 2.493, .123, .067, .88),
                (7.100, 1.603, .161, .079, .92)]
            result = corrosion(locations, px, pz,
                               add(22.4, mul(starboard, 18.27)), 1.0)
            base, rough, metal, edge_bump = apply_corrosion(
                base, rough, metal, result)

        if kind == 'anchor':
            crown = band(pz, 2.144, .111, .073)
            tip = mul(mask(ay, .190, .095),
                      mask(pz, 2.393, .111))
            stressed = maximum(crown, tip)
            disturbed = warp(co, 13.8, (.031, .039, .034))
            fractured = noise(disturbed, 15.8, 4, .14, .69)
            corrosion_field = add(mul(fractured, .65), mul(patch, .35))
            threshold = sub(.663, mul(stressed, .157))
            oxide = mask(corrosion_field, threshold, .008)
            scale = mask(corrosion_field, add(threshold, .034), .007)
            base = mix(base, (.277, .111, .035), oxide)
            base = mix(base, mix((.043, .021, .011),
                                  (.107, .051, .024), grain), scale)
            rough = add(rough, mul(oxide, .241))
            metal = mul(metal, inverse(mul(oxide, .89)))
            edge_bump = sub(mul(oxide, .52), mul(scale, .82))
            strength = .47
            distance = .0037

    elif kind in {'alloy', 'skiff', 'engine'}:
        streak = noise(scale_vector(co, (1.69, 9.0, 46.0)), 1, 3, .33)
        oxide = mask(add(mul(macro, .56), mul(grain, .44)), .537, .157)
        base = mix(base, (.202, .227, .218), mul(oxide, .61))
        base = mix(base, (.441, .459, .433),
                   mul(mask(streak, .628, .097), .39))
        scratch = mask(streak, .689, .064)
        base = mix(base, (.071, .080, .071), mul(scratch, .56))
        ribs = cosine(mul(add(px, .071), TAU/.561))
        dent = noise(scale_vector(co, (1.92, 2.3, 4.2)), 1, 3, .49)
        weld = mask(ribs, .997, .004)
        height = add(mul(height, .24),
                     add(mul(mul(sub(1.0, ribs), dent), -.73),
                         mul(weld, .124)))
        height = sub(height, mul(scratch, .16))
        metal = sub(metallic, mul(oxide, .23))
        strength = .54
        distance = .0081

        if kind in {'skiff', 'engine'}:
            inside = mul(upward, inverse(mask(pz, 2.396, .36)))
            bilge = mul(inside, mask(add(mul(patch, .59),
                                         mul(macro, .41)), .425, .248))
            base = mix(base, (.069, .081, .063), mul(bilge, .81))
            drip = mul(mask(runs, .587, .143),
                       inverse(mask(pz, 2.462, .379)))
            base = mix(base, (.112, .119, .099), mul(drip, .44))
            scrape = mul(mask(streak, .595, .083),
                         band(pz, 2.128, .207, .305))
            base = mix(base, (.132, .146, .127), mul(scrape, .66))
            rough = add(rough, mul(oxide, .095))

        if kind == 'engine':
            wear_zone = maximum(band(pz, 2.357, .082, .124),
                                band(ay, .418, .049, .071))
            scuff = mul(wear_zone, mask(add(mul(grain, .59),
                                             mul(patch, .41)), .503, .164))
            base = mix(base, (.087, .098, .085), mul(scuff, .72))
            base = mix(base, (.392, .413, .385),
                       mul(mul(scuff, mask(streak, .559, .13)), .64))
            rough = sub(rough, mul(scuff, .084))

    elif kind in {'glass', 'frontglass', 'portglass'}:
        sky = mask(pz, 3.743, .986)
        base = mix((.0036, .0065, .0077), (.031, .048, .051), sky)
        base = mix(base, (.039, .059, .059), mul(macro, .29))
        horizon = mul(band(pz, 3.879, .096, .246),
                      mask(patch, .378, .216))
        base = mix(base, (.064, .087, .084), mul(horizon, .32))
        reflection = noise(scale_vector(co, (2.4, 2.4, .59)), 1, 3, .21)
        base = mix(base, (.012, .020, .023), mul(reflection, .31))

        if kind == 'frontglass':
            horizontal = py
            corner_x = []
            arcs = []
            cleared = []
            for c in (-.699, 0, .699):
                corner_x.extend([c-.247, c+.247])
                dx = sub(py, c-.165)
                dz = sub(pz, 3.289)
                radius = root(add(sq(dx), sq(dz)))
                sector = mul(mask(dz, .081, .082),
                             rect(dx, -.129, .439, .075))
                arcs.append(mul(band(radius, .694, .012, .025), sector))
                cleared.append(mul(rect(radius, .314, .701, .061), sector))
            base = mix(base, (.019, .033, .036), mul(union(cleared), .30))
            base = mix(base, (.100, .122, .113), mul(union(arcs), .18))
            wheel_dx = sub(py, -.112)
            wheel_dz = sub(pz, 3.569)
            wheel_r = root(add(sq(wheel_dx), sq(wheel_dz)))
            wheel = band(wheel_r, .232, .018, .029)
            spokes = maximum(band(wheel_dx, 0, .013, .020),
                             band(add(wheel_dz, mul(wheel_dx, .58)),
                                  0, .012, .019))
            spokes = mul(spokes, inverse(mask(wheel_r, .221, .038)))
            chair = mul(rect(py, .312, .723, .083),
                        rect(pz, 3.323, 3.771, .101))
            interior = maximum(mul(maximum(wheel, spokes), .86),
                               mul(chair, .69))
            base = mix(base, (.0019, .0031, .0034), interior)
            lower = 3.361
        else:
            horizontal = px
            corner_x = [-4.397, -3.677, -3.464, -2.662,
                        -2.446, -1.684, -1.239, -.833]
            lower = 3.359
            chair = mul(rect(px, -3.637, -3.142, .081),
                        rect(pz, 3.320, 3.854, .099))
            post = mul(band(px, -3.439, .057, .052),
                       rect(pz, 3.23, 3.533, .056))
            wheel = band(root(add(sq(sub(px, -4.224)),
                                  sq(sub(pz, 3.563)))),
                         .201, .018, .035)
            interior = union([mul(chair, .78), mul(post, .83), mul(wheel, .64)])
            base = mix(base, (.002, .003, .003), interior)

        if kind == 'portglass':
            base = mix((.003, .006, .007), (.017, .027, .028),
                       mask(pz, 2.061, .333))
            lower = 1.976
            corner_x = [-3.103, -2.733, -1.680, -1.310]

        corners = union([band(horizontal, xx, .063, .129) for xx in corner_x])
        lower_edge = band(pz, lower, .047, .107)
        salt_corner = mul(corners, band(pz, lower+.057, .098, .197))
        salt_field = maximum(mul(lower_edge, .52), salt_corner)
        deposits = mul(salt_field, mask(add(mul(runs, .47),
                                            mul(grain, .53)), .475, .189))
        base = mix(base, (.173, .191, .163), mul(deposits, .43))
        base = mix(base, (.285, .303, .269),
                   mul(mask(fine, .729, .078), .126))
        rough = add(.221, mul(grain, .079))
        rough = add(rough, mul(deposits, .221))
        strength = .079
        distance = .00084

    elif kind == 'rubber':
        rub = mask(add(mul(grain, .56), mul(patch, .44)), .569, .154)
        base = mix(base, tint(colour, 2.14), mul(rub, .59))
        base = mix(base, (.082, .083, .071),
                   mul(mask(fine, .679, .128), .22))
        rough = add(.395, mul(patch, .274))
        strength = .27
        distance = .0038

    elif kind in {'net', 'netfold'}:
        crumple = noise(co, 5.83, 4.0, .83)
        fine_warp = noise(co, 18.7, 3.0, .61)
        lump_coords = warp(co, 4.1, (.115, .094, .087))
        lumps = noise(lump_coords, 8.7, 4.0, .51, .67)
        wrinkle = noise(scale_vector(lump_coords, (2.2, .86, 1.45)),
                        15.3, 3, .47)
        twist = add(mul(sub(crumple, .5), 5.71),
                    mul(sub(fine_warp, .5), 1.69))
        a = add(add(mul(px, 132.0), mul(py, 101.0)), twist)
        b = add(add(mul(pz, 151.0), mul(py, -99.0)),
                add(mul(sub(patch, .5), 5.14),
                    mul(sub(lumps, .5), 2.66)))
        strand_a = mask(absolute(sine(add(a, b))), .901, .141)
        strand_b = mask(absolute(sine(sub(a, b))), .901, .141)
        mesh_line = maximum(strand_a, strand_b)
        knot = mul(strand_a, strand_b)
        deep = mix((.0028, .0052, .0036), (.007, .014, .009), macro)
        yarn = mix((.014, .030, .019), (.041, .067, .042), patch)
        base = mix(deep, yarn, mul(mesh_line, .88))
        base = mix(base, (.044, .071, .045), mul(knot, .38))
        fold_phase = add(mul(px, 37.4), mul(crumple, 6.31))
        folds = sine(add(fold_phase, mul(py, 1.72)))
        base = mix(base, (.003, .006, .004), mul(mask(folds, .22, .57), .43))
        base = mix(base, (.0031, .0076, .0048),
                   mul(mask(lumps, .601, .16), .29))
        if kind == 'netfold':
            base = mix(base, (.031, .051, .032),
                       mul(mask(crumple, .452, .23), .26))
        creases = mask(absolute(folds), .82, .21)
        height = add(mul(lumps, .49),
                     add(mul(wrinkle, .19),
                         add(mul(crumple, .28), mul(creases, .14))))
        edge_bump = add(mul(mesh_line, .67),
                        add(mul(knot, .22), mul(fine, .11)))
        rough = add(.649, mul(patch, .187))
        strength = .72
        distance = .017

    elif kind in {'rope', 'drum', 'coil'}:
        if kind == 'drum':
            twist = mul(py, 472.0)
        elif kind == 'coil':
            dx = sub(px, 3.053)
            dy = mul(add(py, 1.197), 1.136)
            rr = root(add(sq(dx), sq(dy)))
            angle = op('ARCTAN2', dy, dx)
            phase = add(mul(rr, TAU/.046),
                        add(angle, mul(sub(patch, .5), 1.27)))
            valley = mask(cosine(phase), .726, .302)
            twist = add(mul(angle, 38.0), mul(rr, 317.0))
            base = mix(base, (.030, .027, .017), mul(valley, .89))
            height = add(mul(inverse(valley), .69), mul(grain, .31))
        else:
            twist = add(add(mul(px, 242.0), mul(py, 193.0)), mul(pz, 277.0))
        twist = add(twist, mul(patch, 1.78))
        strand = absolute(sine(twist))
        base = mix(tint(colour, .43), base, add(.21, mul(strand, .79)))
        if kind == 'coil':
            height = add(mul(height, .77), mul(strand, .23))
            strength = .73
            distance = .0095
        else:
            height = add(mul(strand, .71), mul(grain, .29))
            strength = .48
            distance = .0043

    elif kind in {'float', 'cork', 'buoy'}:
        grime = mask(add(mul(grain, .58), mul(patch, .42)), .552, .183)
        base = mix(base, (.125, .109, .064), mul(grime, .488))
        base = mix(base, tint(colour, 1.17), mul(mask(macro, .53, .24), .39))
        base = mix(base, (.408, .383, .287),
                   mul(mask(fine, .694, .076), .28))
        rough = add(rough, mul(grime, .105))
        strength = .23
        distance = .0025

        if kind == 'cork':
            tone = attribute("tone")
            shade = mix(tint(colour, .62), tint(colour, 1.19), tone)
            base = mix(base, shade, .57)
            bleach = mask(add(mul(patch, .58), mul(macro, .42)), .532, .203)
            base = mix(base, (.644, .591, .411),
                       mul(bleach, add(.11, mul(tone, .29))))
            pits = mask(add(mul(fine, .55), mul(fleck, .45)), .655, .071)
            base = mix(base, (.147, .127, .075), mul(pits, .68))
            rub = noise(scale_vector(co, (14.0, 42.0, 39.0)), 1, 3, .57)
            nicks = mask(add(mul(rub, .66), mul(grain, .34)), .654, .035)
            base = mix(base, (.312, .276, .182), mul(nicks, .66))
            height = sub(height, add(mul(pits, .62), mul(nicks, .32)))
            rough = add(.499, mul(patch, .214))
            strength = .33
            distance = .0032

            # Recessed, dirt-darkened mouths around the threaded rope.
            mouth = attribute("cork_mouth")
            recess = mask(mouth, .809, .113)
            base = mix(base, (.033, .028, .018), mul(recess, .92))
            height = sub(height, mul(recess, .62))

        if kind == 'buoy':
            forward = inverse(mask(px, 0, .47))
            aft = inverse(forward)
            local_z = add(mul(forward, mul(sub(pz, .6575), 1/1.205)),
                          mul(aft, mul(sub(pz, .5955), 1/.835)))
            fade = mask(add(local_z, mul(sub(patch, .5), .17)), .60, .51)
            sun = maximum(mul(upward, .76), fade)
            old_orange = mix((.429, .050, .013), (.714, .125, .032), patch)
            base = mix(base, old_orange, .63)
            base = mix(base, (.787, .237, .126), mul(sun, .79))
            chalk = mask(add(mul(grain, .58), mul(patch, .42)), .543, .17)
            base = mix(base, (.786, .346, .233), mul(mul(chalk, sun), .43))
            rubbed = noise(scale_vector(co, (3.6, 9.4, 41.2)), 1, 4, .68)
            contact = mul(band(local_z, .439, .22, .27),
                          mask(patch, .459, .21))
            rubber = mul(contact, mask(rubbed, .593, .075))
            base = mix(base, (.027, .026, .021), mul(rubber, .91))
            slime_level = add(.193, add(mul(sub(patch, .5), .135),
                                         mul(sub(fleck, .5), .046)))
            slime = mul(inverse(mask(local_z, slime_level, .039)),
                        mask(grain, .414, .212))
            slime_edge = band(sub(local_z, slime_level), -.002, .013, .017)
            base = mix(base, (.060, .084, .031), mul(slime, .70))
            base = mix(base, (.095, .104, .046), mul(slime_edge, .65))
            neck = mask(local_z, .923, .034)
            base = mix(base, (.009, .019, .029), neck)
            rough = add(.414, mul(chalk, .132))
            rough = sub(rough, mul(slime, .143))
            height = sub(height, mul(rubber, .29))
            strength = .34
            distance = .0033

    rough = minimum(.96, maximum(.094, rough))
    metal = minimum(1.0, maximum(0.0, metal))

    bump = node("ShaderNodeBump")
    put(bump.inputs["Height"], height)
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    normal_output = bump.outputs["Normal"]

    if edge_bump is not None:
        chipped_normal = node("ShaderNodeBump")
        put(chipped_normal.inputs["Height"], edge_bump)
        put(chipped_normal.inputs["Normal"], normal_output)
        if kind in {'net', 'netfold'}:
            chipped_normal.inputs["Strength"].default_value = .78
            chipped_normal.inputs["Distance"].default_value = .0041
        else:
            chipped_normal.inputs["Strength"].default_value = .52
            chipped_normal.inputs["Distance"].default_value = .0019
        normal_output = chipped_normal.outputs["Normal"]
        chipped_normal.location = (470, -510)

    shader = node("ShaderNodeBsdfPrincipled")
    put(shader.inputs["Base Color"], base)
    put(shader.inputs["Metallic"], metal)
    put(shader.inputs["Roughness"], rough)
    put(shader.inputs["Normal"], normal_output)

    out = node("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], out.inputs["Surface"])
    tc.location = (-1700, 0)
    sep.location = (-1500, -340)
    bump.location = (240, -260)
    shader.location = (700, 0)
    out.location = (980, 0)
    materials.append(m)
    return len(materials)-1


HULL = material("Seasoned white steel and black antifouling", (.654, .659, .581), .075, .535, 'hull')
WHITE = material("Chalked warm white bridge enamel", (.702, .704, .619), .065, .51, 'paint', .77)
CREAM = material("Older marine enamel", (.619, .636, .561), .075, .54, 'paint', .96)
RED = material("Sun-faded oxblood trim", (.246, .032, .025), .13, .51, 'trim', 1.08)
DECK = material("Wet worn grey-green nonslip", (.118, .164, .139), .11, .64, 'deck')
INNER = material("Weathered inner bulwarks", (.397, .446, .387), .10, .58, 'paint', 1.12)
BUFF = material("Sun-bleached buff derrick", (.459, .302, .117), .13, .54, 'spar')
STEEL = material("Wet galvanized steel", (.307, .349, .344), .80, .39, 'steel', .67)
FITTING = material("Salt worked chocks and anchor", (.181, .202, .193), .76, .43, 'fitting', 1.07)
ANCHOR = material("Worn cast steel anchor", (.149, .166, .157), .76, .43, 'anchor', 1.07)
ALLOY = material("Oxidized aluminium", (.367, .399, .388), .72, .46, 'alloy', .71)
SKIFF = material("Dented and salt-stained skiff aluminium", (.275, .302, .287), .72, .49, 'skiff', 1.14)
ENGINE = material("Scuffed skiff engine casing", (.269, .287, .271), .68, .47, 'engine', 1.21)
IRON = material("Oiled blackened iron", (.066, .078, .072), .77, .41, 'steel', .89)
WIRE = material("Standing wire rope", (.106, .122, .115), .81, .40, 'steel', .42)
RUBBER = material("Hauling rubber", (.015, .020, .018), .0, .55, 'rubber')
SEAL = material("Window gaskets", (.012, .016, .015), .0, .55, 'rubber')
GLASS = material("Salt-filmed bridge glass", (.013, .025, .031), .13, .28, 'glass')
FRONTGLASS = material("Swept forward bridge glass", (.013, .025, .031), .13, .28, 'frontglass')
PORTGLASS = material("Dark oval deadlight glass", (.013, .025, .031), .13, .28, 'portglass')
NET = material("Crumpled wet black-green seine web", (.018, .037, .025), .0, .68, 'net')
NETFOLD = material("Exposed wet seine folds", (.022, .041, .028), .0, .68, 'netfold')
CORD = material("Tarred selvedge", (.026, .040, .028), .0, .59, 'rope')
HEMP = material("Waterlogged working rope", (.217, .184, .114), .0, .61, 'rope')
COIL = material("Flattened five-turn working line", (.205, .173, .109), .0, .63, 'coil')
WARP = material("Wound hauling warp", (.127, .116, .080), .15, .54, 'drum')
CORK = material("Nicked ivory cork floats", (.675, .632, .485), .0, .52, 'cork')
GOLD = material("Yellowed working floats", (.631, .401, .051), .0, .52, 'cork')
FADED = material("Bleached cork floats", (.581, .498, .294), .0, .56, 'cork')
ORANGE = material("Weathered orange fenders", (.647, .102, .021), .0, .44, 'float')
BUOY = material("Chalked orange buoy with tidal fouling", (.647, .102, .021), .0, .44, 'buoy')
EYE = material("Dirty blue-black reinforced rope eyes", (.008, .019, .032), .0, .53, 'rubber')
BRONZE = material("Purse ring bronze", (.210, .146, .066), .75, .39, 'steel', .72)
LENS = material("Dull steel reflector", (.411, .463, .442), .56, .27, 'steel', .14)
TOTE = material("Scuffed fish tote", (.065, .142, .148), .0, .57, 'float')
TOTE2 = material("Old grey fish tote", (.303, .328, .290), .0, .58, 'float')
HOSE = material("Oil-dark hydraulic hose", (.010, .015, .014), .0, .48, 'rubber')


# ---------------------------------------------------------------------------
# Closed indexed geometry
# ---------------------------------------------------------------------------

verts = []
faces = []
metadata = []
rail_weights = []
mouth_weights = []
sharp_edges = set()
triangles = 0
D = 1.0
TONE = .5
ECON = 0


def reset():
    global triangles, D, TONE
    verts.clear()
    faces.clear()
    metadata.clear()
    rail_weights.clear()
    mouth_weights.clear()
    sharp_edges.clear()
    triangles = 0
    D = 1.0
    TONE = .5


def budget(*values):
    return values[min(ECON, len(values)-1)]


def snapshot():
    return len(verts), len(faces), triangles, sharp_edges.copy(), D, TONE


def restore(state):
    global triangles, D, TONE
    nv, nf, nt, edges, D, TONE = state
    del verts[nv:]
    del rail_weights[nv:]
    del mouth_weights[nv:]
    del faces[nf:]
    del metadata[nf:]
    sharp_edges.clear()
    sharp_edges.update(edges)
    triangles = nt


def vertex(p, rail=0.0, mouth=0.0):
    verts.append(tuple(p))
    rail_weights.append(float(rail))
    mouth_weights.append(float(mouth))
    return len(verts)-1


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def hard_ring(ring):
    for i in range(len(ring)):
        sharp(ring[i-1], ring[i])


def face(ids, mat, smooth=False, detail=None):
    global triangles
    clean = []
    for i in ids:
        if not clean or clean[-1] != i:
            clean.append(i)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    if len(clean) < 3:
        return
    faces.append(tuple(clean))
    metadata.append((mat, smooth, D if detail is None else detail, TONE))
    triangles += len(clean)-2


def bridge(a, b, mat, smooth=True, hard=()):
    for j in range(len(a)):
        k = (j+1) % len(a)
        face((a[j], a[k], b[k], b[j]), mat, smooth)
    for j in hard:
        sharp(a[j], b[j])


def loft(rings, mat, smooth=True, hard=(), creases=(), caps=None,
         closed=False):
    rr = [[vertex(p) for p in ring] for ring in rings]
    multi = isinstance(mat, (tuple, list))
    count = len(rr) if closed else len(rr)-1
    for i in range(count):
        bridge(rr[i], rr[(i+1) % len(rr)],
               mat[i] if multi else mat, smooth, hard)
    for i in creases:
        hard_ring(rr[i])
    if not closed:
        if caps is None:
            m1, m2 = (mat[0], mat[-1]) if multi else (mat, mat)
        elif isinstance(caps, (tuple, list)):
            m1, m2 = caps
        else:
            m1 = m2 = caps
        face(rr[0][::-1], m1)
        face(rr[-1], m2)
        hard_ring(rr[0])
        hard_ring(rr[-1])
    return rr


def axes(axis, hint=None):
    w = V(axis).normalized()
    if hint is None:
        hint = Z if abs(w.z) < .91 else X
    u = V(hint)-w*w.dot(V(hint))
    if u.length < .000001:
        alt = Y if abs(w.y) < .9 else X
        u = alt-w*w.dot(alt)
    u.normalize()
    return u, w.cross(u).normalized()


def spin(a, b, profile, mat, n=8, caps=None, hint=None):
    a, b = V(a), V(b)
    axis = b-a
    if axis.length < .000001:
        return
    u, v = axes(axis, hint)
    circle = [u*cos(TAU*j/n)+v*sin(TAU*j/n) for j in range(n)]
    rings = [[a+axis*t+c*r for c in circle] for t, r in profile]
    creases = []
    for j in range(1, len(profile)-1):
        p, q, r = profile[j-1:j+2]
        e = V(((q[0]-p[0])*axis.length, q[1]-p[1]))
        f = V(((r[0]-q[0])*axis.length, r[1]-q[1]))
        if e.length and f.length and e.normalized().dot(f.normalized()) < .59:
            creases.append(j)
        elif isinstance(mat, (tuple, list)) and mat[j-1] != mat[j]:
            creases.append(j)
    return loft(rings, mat, True, creases=creases, caps=caps)


def rod(a, b, radius, mat, n=5, end_radius=None):
    return spin(a, b, [(0, radius), (1, radius if end_radius is None else end_radius)],
                mat, n)


def pipe(points, radius, mat, n=5):
    pts = [V(p) for p in points]
    rings = []
    last = None
    for i, p in enumerate(pts):
        if i == 0:
            tangent = pts[1]-p
        elif i == len(pts)-1:
            tangent = p-pts[i-1]
        else:
            tangent = ((p-pts[i-1]).normalized()+
                       (pts[i+1]-p).normalized())
        if tangent.length < 1e-7:
            tangent = pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]
        if tangent.length < 1e-7:
            tangent = Z.copy()
        u, v = axes(tangent, last)
        last = u
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        rings.append([p+r*(u*cos(TAU*j/n)+v*sin(TAU*j/n)) for j in range(n)])
    return loft(rings, mat, True)


def beam(a, b, width, thick, mat, hint=X):
    a, b = V(a), V(b)
    u, v = axes(b-a, hint)
    u *= width*.5
    v *= thick*.5
    return loft([[p-u-v, p+u-v, p+u+v, p-u+v] for p in (a, b)],
                mat, False)


def rounded(l, w, radius, steps=1):
    x, y = l*.5, w*.5
    r = min(radius, x*.95, y*.95)
    if steps <= 0:
        return [(x, y), (-x, y), (-x, -y), (x, -y)]
    result = []
    for cx, cy, ang in ((x-r, y-r, 0), (-x+r, y-r, PI*.5),
                        (-x+r, -y+r, PI), (x-r, -y+r, PI*1.5)):
        for j in range(steps+1):
            a = ang+PI*.5*j/steps
            result.append((cx+r*cos(a), cy+r*sin(a)))
    return result


def slab(c, size, mat, radius=.04, steps=1, caps=None):
    x, y, z = c
    l, w, h = size
    outline = rounded(l, w, radius, steps)
    return loft([[(x+u, y+v, z+dz) for u, v in outline]
                 for dz in (-h*.5, h*.5)], mat, steps > 1, caps=caps)


def torus(c, axis, radius, tube, mat, n=8, m=4, stretch=1.0, hint=None):
    c, normal = V(c), V(axis).normalized()
    u, v = axes(normal, hint)
    rings = []
    for i in range(n):
        a = TAU*i/n
        radial = u*cos(a)+v*sin(a)
        centre = c+u*(radius*stretch*cos(a))+v*(radius*sin(a))
        rings.append([centre+tube*(radial*cos(TAU*j/m)+normal*sin(TAU*j/m))
                      for j in range(m)])
    return loft(rings, mat, True, closed=True)


def panel(c, horizontal, vertical, outward, width, height, profile,
          mats, inside, radius=.075, steps=2):
    c = V(c)
    u = V(horizontal).normalized()
    v = V(vertical)
    v = (v-u*v.dot(u)).normalized()
    normal = u.cross(v).normalized()
    if normal.dot(V(outward)) < 0:
        normal.negate()
    rings = []
    for inset, depth in profile:
        shape = rounded(width-2*inset, height-2*inset,
                        max(.012, radius-inset*.65), steps)
        rings.append([c+u*x+v*y+normal*depth for x, y in shape])
    return loft(rings, mats, True, creases=tuple(range(1, len(rings)-1)),
                caps=(mats[0], inside))


def window(c, u, v, outward, w, h, front=False):
    glass = FRONTGLASS if front else GLASS
    panel(c, u, v, outward, w, h,
          [(0, -.017), (.047, .036)], [SEAL], glass, .111,
          3 if front else 2)


def porthole(c, outward):
    c, n = V(c), V(outward).normalized()
    rings = []
    for rx, rz, depth in ((.2675, .1535, -.016), (.228, .117, .029)):
        rings.append([c+X*(rx*cos(TAU*j/16))+Z*(rz*sin(TAU*j/16))+n*depth
                      for j in range(16)])
    loft(rings, SEAL, True, caps=(SEAL, PORTGLASS))


def small_bolt(p, axis, radius=.0105, depth=.010):
    p, axis = V(p), V(axis).normalized()
    rod(p-axis*.003, p+axis*depth, radius, STEEL,
        budget(5, 4, 3), radius*.86)


def door(c, u, outward, w, h, glazed=True, hand=1, wall_slope=0.0):
    c = V(c)
    u = V(u).normalized()
    outward = V(outward).normalized()
    v = (Z+outward*wall_slope).normalized()
    n = u.cross(v).normalized()
    if n.dot(outward) < 0:
        n.negate()

    # A continuous embedded rebate closes the hinge jamb, head and sill.
    # The rear perimeter sits just inside the actual inclined wall.
    perimeter = rounded(w, h, .102, 2)
    inner = rounded(w-.066, h-.066, .080, 2)
    outer_ring = [vertex(c+u*x+v*z-n*.012) for x, z in perimeter]
    inner_ring = [vertex(c+u*x+v*z+n*.019) for x, z in inner]

    bridge(outer_ring, inner_ring, STEEL, True)
    face(outer_ring[::-1], CREAM, False)
    face(inner_ring, CREAM, False)
    hard_ring(outer_ring)
    hard_ring(inner_ring)

    if glazed:
        panel(c+n*.020+v*(h*.188), u, v, n, w*.65, h*.317,
              [(0, -.008), (.043, .022)], [SEAL], GLASS, .103, 3)

    for dz in (-.319*h, .303*h):
        p = c-u*hand*(w*.5-.038)+v*dz+n*.018
        rod(p-v*.063, p+v*.063, .027, STEEL, budget(6, 5, 4))

    p = c+u*hand*(w*.5-.129)+n*.015-v*.075
    spin(p, p+n*.077,
         [(0, .052), (.204, .052), (.354, .024), (1, .021)],
         [STEEL, STEEL, IRON], budget(7, 6, 5, 4))
    pipe([p+n*.067, p+n*.079-u*hand*.034,
          p+n*.079-u*hand*.128, p+n*.067-u*hand*.145],
         [.021, .021, .019, .015], STEEL, budget(6, 5, 4))
    for direction in (-1, 1):
        small_bolt(p+v*(direction*.036)+n*.014, n, .009, .008)

    for dz in (-.357*h, .359*h):
        p = c+u*hand*(w*.5-.04)+n*.025+v*dz
        rod(p-u*.065-v*.015, p+u*.065+v*.015,
            .0165, STEEL, budget(5, 4, 3))


# ---------------------------------------------------------------------------
# Fair hull stations and continuous bulwarks
# ---------------------------------------------------------------------------

stations = [
    (-8.940, .082, 3.028, 2.415, .725),
    (-8.770, .405, 2.990, 2.362, .970),
    (-8.410, .812, 2.900, 2.302, 1.217),
    (-7.970, 1.173, 2.786, 2.208, 1.434),
    (-7.300, 1.602, 2.607, 2.041, 1.661),
    (-6.420, 2.007, 2.382, 1.819, 1.818),
    (-5.470, 2.333, 2.160, 1.532, 1.904),
    (-4.350, 2.551, 1.961, .887, 1.961),
    (-3.270, 2.647, 1.804, .692, 1.991),
    (-2.200, 2.694, 1.693, .668, 2.005),
    (-1.440, 2.714, 1.625, .659, 2.005),
    (-.220, 2.730, 1.548, .651, 2.001),
    (1.000, 2.732, 1.495, .646, 1.980),
    (2.220, 2.720, 1.467, .644, 1.938),
    (3.440, 2.698, 1.452, .649, 1.868),
    (4.660, 2.661, 1.451, .660, 1.751),
    (5.880, 2.608, 1.463, .674, 1.575),
    (7.100, 2.539, 1.492, .689, 1.322),
    (8.320, 2.439, 1.522, .707, 1.012),
    (8.708, 2.328, 1.529, .716, .867),
    (8.866, 2.210, 1.498, .719, .802),
    (8.936, 2.087, 1.429, .720, .754)
]


def station(x):
    if x <= stations[0][0]:
        return stations[0]
    for a, b in zip(stations, stations[1:]):
        if a[0] <= x <= b[0]:
            t = (x-a[0])/(b[0]-a[0])
            return tuple(p+(q-p)*t for p, q in zip(a, b))
    return stations[-1]


def deck_z(x, y):
    _, w, _, d, _ = station(x)
    return d+.071*(1-min(1, abs(y)/max(.1, w-.16)))


def section(st, s):
    x, w, h, d, depth = st
    fore = max(0, (-x-3.9)/5.04)**2
    aft = max(0, (x-3.85)/5.086)**2
    xd = x+.178*fore
    xw = x+.713*fore-.055*aft
    xk = x+1.585*fore-.905*aft
    wd = w*(1-.057*fore)-.067*min(1, w/.66)
    ww = wd*(.966-.196*fore-.025*aft)
    thickness = min(.107, wd*.57)
    over = min(.061, w*.30)
    result = []
    for lateral, down, longitudinal in (
            (0, 1, 1), (.265, .973, .952), (.527, .887, .821),
            (.739, .746, .635), (.886, .550, .409),
            (.971, .292, .183), (1, 0, 0)):
        y = ww*lateral*(1-.15*fore*down)
        result.append((xw+(xk-xw)*longitudinal, s*y, -depth*down))
    turn = max(0.0, min(1.0, (x-8.708)/.228))
    xout = x+.050*turn
    xin = x-.112*turn
    result.extend([
        (xd, s*wd, d),
        (x, s*w, h-.048),
        (xout, s*(w+over*(1-.78*turn)), h-.028),
        (xout-.009*turn, s*(w+over*.72*(1-.78*turn)), h+.043),
        (xin, s*(w-thickness), h+.041),
        (xd-.104*turn, s*(wd-thickness), d+.009),
        (xd-.104*turn, 0, d+.071*min(1, w/1.3))])
    return result


def bilinear(a, b, c, d, u, v):
    return (V(a)*(1-u)+V(b)*u)*(1-v)+(V(d)*(1-u)+V(c)*u)*v


def build_hull():
    global D
    D = 1.0
    sides = {-1: [], 1: []}
    sections = {-1: [], 1: []}

    for st in stations:
        bottom = deck = None
        for s in (-1, 1):
            points = section(st, s)
            sections[s].append(points)
            ids = []
            for j, p in enumerate(points):
                if j == 0 and bottom is not None:
                    idx = bottom
                elif j == 13 and deck is not None:
                    idx = deck
                else:
                    edge = {8: .16, 9: .77, 10: 1.0, 11: .0}.get(j, .0)
                    idx = vertex(p, edge)
                ids.append(idx)
            bottom, deck = ids[0], ids[13]
            sides[s].append(ids)

    for s in (-1, 1):
        for i in range(len(stations)-1):
            a, b = sides[s][i], sides[s][i+1]
            pa, pb = sections[s][i], sections[s][i+1]
            pierced = 11 <= i <= 17
            openings = []
            for j in range(13):
                mat = HULL if j <= 7 else RED if j <= 10 else INNER if j == 11 else DECK
                detail = (.16 if j < 4 else .26 if j == 4 else
                          .83 if j == 5 else .50 if j == 12 else 1.0)
                if pierced and j in (7, 11):
                    low, high = (7, 8) if j == 7 else (12, 11)
                    corners = (pa[low], pb[low], pb[high], pa[high])
                    border = (a[low], b[low], b[high], a[high])
                    u0 = .352+(.013 if i % 2 else -.009)
                    u1 = u0+.295
                    rr = [vertex(bilinear(*corners, u, v))
                          for u, v in ((u0, .051), (u1, .051),
                                       (u1, .194), (u0, .194))]
                    for k in range(4):
                        face((border[k], border[(k+1)%4],
                              rr[(k+1)%4], rr[k]), mat, True, detail)
                    hard_ring(rr)
                    openings.append(rr)
                else:
                    face((a[j], b[j], b[j+1], a[j+1]), mat, True, detail)
            if pierced:
                bridge(openings[0], openings[1], IRON, False)
            for k in (7, 8, 11, 12):
                sharp(a[k], b[k])

        ids = sides[s][0]
        face((ids[7], ids[8], ids[9], ids[10], ids[11], ids[12]),
             INNER, False, .62)
        for j in range(13):
            sharp(ids[j], ids[j+1])

    for end in (0, -1):
        a, b = sides[-1][end], sides[1][end]
        face((a[0], a[1], b[1]), HULL, False, .22)
        for j in range(1, 6):
            face((a[j], b[j], b[j+1], a[j+1]), HULL, False,
                 .23 if j < 4 else .69)
        if end == 0:
            p = sections[1][end][7]
            centre = vertex((p[0], 0, p[2]-.165))
            loop = (a[6], a[7], a[12], a[13], b[12], b[7], b[6])
            for i in range(len(loop)):
                face((centre, loop[i], loop[(i+1) % len(loop)]),
                     HULL, False, .91)
        else:
            face((a[6], b[6], b[7], a[7]), HULL, False, .96)
            face((a[7], b[7], b[8], a[8]), HULL, False, 1.0)
            for j in (8, 9, 10):
                face((a[j], b[j], b[j+1], a[j+1]), RED, True, 1.0)
            face((a[11], b[11], b[12], a[13], a[12]), INNER, False, .74)
            for j in (6, 7, 8, 11):
                sharp(a[j], b[j])
            for s in (-1, 1):
                ids = sides[s][-1]
                for j in range(7):
                    sharp(ids[j], ids[j+1])

    D = .65
    for s in (-1, 1):
        for i in (4, 5, 6, 7, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19):
            p = sections[s][i]
            a = V(p[12])+V((0, -s*.019, -.024))
            b = V(p[11])+V((0, -s*.019, -.037))
            loft([[q+V((-.044, s*.031, 0)),
                   q+V((.044, s*.031, 0)),
                   q+V((.008, -s*.068, 0))] for q in (a, b)],
                 INNER, False)

    D = 1.0
    pipe([(-8.936, 0, 3.048), (-8.772, 0, 2.386),
          (-8.238, 0, .022), (-7.367, 0, -.706)],
         [.053, .067, .057, .047], STEEL, 6)

    D = .18
    skeg_profile = [(4.37, -1.373), (6.22, -1.109),
                    (7.54, -.650), (7.769, -.713),
                    (7.786, -1.404), (7.395, -1.697),
                    (6.446, -1.855), (5.235, -1.923)]
    loft([[(x, y, z) for x, z in skeg_profile] for y in (-.122, .122)],
         HULL, False)

    D = .96
    for s in (-1, 1):
        bow = []
        for i in (0, 2, 3, 4, 5, 6, 7):
            x, w, h, d, depth = stations[i]
            y = s*max(.018, w-.087)
            if i in (0, 3, 5, 7):
                rod((x, y, h+.009), (x, y, h+.519),
                    .024, STEEL, budget(4, 4, 3))
            bow.append((x, y, h+.502))
        pipe(bow, .026, STEEL, budget(4, 4, 4, 3))

        aft = []
        for i in (12, 13, 14, 15, 16, 17, 18):
            x, w, h, d, depth = stations[i]
            y = s*(w-.077)
            if i in (12, 13, 15, 17, 18):
                rod((x, y, h+.009), (x, y, h+.414),
                    .023, STEEL, budget(4, 4, 3))
            aft.append((x, y, h+.396))
        pipe(aft, .033, STEEL, budget(4, 4, 4, 3))

    rod((-8.94, -.031, 3.528), (-8.94, .031, 3.528), .024, STEEL, 4)


# ---------------------------------------------------------------------------
# Wheelhouse, accommodation and flying bridge
# ---------------------------------------------------------------------------

def bridge_outline(z, front, aft, w, cut):
    result = []
    corners = [(front, -w+cut), (front+cut, -w),
               (aft, -w), (aft, w), (front+cut, w), (front, w-cut)]
    for i, corner in enumerate(corners):
        p = V((corner[0], corner[1], z))
        prev = corners[i-1]
        nxt = corners[(i+1) % len(corners)]
        a = (V((prev[0], prev[1], z))-p).normalized()
        b = (V((nxt[0], nxt[1], z))-p).normalized()
        tangent = .218 if i in (2, 3) else .069
        count = 3 if i in (2, 3) else 2
        start = p+a*tangent
        finish = p+b*tangent
        for j in range(count+1):
            t = j/count
            q = start*(1-t)**2+p*(2*t*(1-t))+finish*t*t
            result.append((q.x, q.y, z))
    return result


def build_roof():
    # All perimeter levels share a one-to-one vertex correspondence.
    # The paint boundary is a single closed, horizontal mesh edge.
    boundary_z = 4.483
    reference = bridge_outline(0.0, -5.533, -.232, 1.971, .747)
    centre_x = (-5.533-.232)*.5
    half_length = (-.232+5.533)*.5

    def level(z, front, aft, width):
        midpoint = (front+aft)*.5
        scale_x = (aft-front)*.5/half_length
        scale_y = width/1.971
        return [(midpoint+(x-centre_x)*scale_x, y*scale_y, z)
                for x, y, unused in reference]

    levels = [
        level(4.363, -5.492, -.249, 1.942),
        level(4.389, -5.524, -.233, 1.965),
        level(4.461, -5.533, -.232, 1.971),
        level(boundary_z, -5.516, -.245, 1.955),
        level(4.554, -5.444, -.283, 1.900)]

    rings = [[vertex(p, weight) for p in ring]
             for ring, weight in zip(levels, (.0, .14, .24, .12, .0))]

    for i in range(len(rings)-1):
        mat = RED if levels[i+1][0][2] <= boundary_z else WHITE
        bridge(rings[i], rings[i+1], mat, True)

    face(rings[0][::-1], CREAM, False)
    face(rings[-1], DECK, False)
    hard_ring(rings[0])
    hard_ring(rings[3])
    hard_ring(rings[-1])


def build_house():
    global D
    D = .97
    trunk = []
    for z, l, w, r in ((.574, 6.466, 4.008, .32),
                        (2.495, 6.510, 4.060, .34)):
        trunk.append([(-2.158+x, y, z) for x, y in rounded(l, w, r, 3)])
    loft(trunk, CREAM, True)
    slab((-2.158, 0, 2.551), (6.668, 4.231, .127),
         WHITE, .365, 3, (CREAM, DECK))

    loft([bridge_outline(2.577, -5.021, -.389, 1.763, .665),
          bridge_outline(4.414, -5.270, -.389, 1.763, .665)],
         WHITE, True)
    build_roof()

    D = 1.0
    rake = -.249/1.837
    mid = 3.788
    front = -5.021+rake*(mid-2.577)
    for y in (-.699, 0, .699):
        window((front, y, mid), Y, (rake, 0, 1), -X, .649, .962, True)
        z0, z1 = 3.288, 3.794
        a = V((-5.021+rake*(z0-2.577)-.043, y-.165, z0))
        b = V((-5.021+rake*(z1-2.577)-.052, y+.04, z1))
        rod(a, b, .012, IRON, 3)
        bar = V((-.038, .062, .276))
        rod(b-bar, b+bar, .014, RUBBER, 3)

    side_slope = (.5*4.060-.5*4.008)/(2.495-.574)
    aft_slope = (.5*6.510-.5*6.466)/(2.495-.574)

    for s in (-1, 1):
        diag = V((1, s, 0)).normalized()
        normal = V((-1, s, 0)).normalized()
        window((front+.3325, s*(1.763-.3325), mid),
               diag, (rake, 0, 1), normal, .782, .953, True)
        for x, w in ((-4.037, .875), (-3.063, .957), (-2.065, .917)):
            window((x, s*1.763, 3.783), X, Z, (0, s, 0), w, .945)

        door((-1.036, s*1.763, 3.470), X, (0, s, 0),
             .818, 1.682, True, -1 if s < 0 else 1)

        wall_y = 2.004+(1.573-.574)*side_slope
        door((.421, s*wall_y, 1.573), X, (0, s, 0),
             .715, 1.674, False, 1, side_slope)

        rod((-4.159, s*1.847, 3.096), (-1.596, s*1.847, 3.096),
            .022, STEEL, budget(4, 4, 3))
        for x in (-4.145, -2.845, -1.605):
            rod((x, s*1.753, 3.096), (x, s*1.853, 3.096), .018, STEEL, 3)

        for x in (-2.918, -1.495):
            porthole((x, s*2.021, 2.067), (0, s, 0))

    for y in (-.796, .796):
        window((-.389, y, 3.783), Y, Z, X, 1.107, .865)
    wall_x = -2.158+3.233+(1.565-.574)*aft_slope
    door((wall_x, .014, 1.565), Y, X, .815, 1.696, False, -1, aft_slope)

    for y in (-1.627, -1.255):
        pipe([(1.064, y, .803), (1.226, y, .821),
              (1.226, y, 2.812), (1.120, y, 2.894), (1.004, y, 2.894)],
             .026, STEEL, budget(4, 4, 3))
    for i in range(6):
        z = .901+i*.302
        rod((1.211, -1.639, z), (1.211, -1.242, z),
            .022, STEEL, budget(4, 3))

    torus((1.173, 1.117, 1.894), X, .282, .071, ORANGE,
          budget(12, 12, 10), budget(4, 4, 3))
    for s in (-1, 1):
        beam((1.068, 1.117+s*.202, 1.649),
             (1.222, 1.117+s*.202, 1.667), .039, .048, STEEL, Y)

    D = .28
    for s in (-1, 1):
        for x in (-4.376, -2.519, -.646):
            rod((x, s*1.564, 4.522), (x, s*1.564, 5.020), .024, STEEL, 3)
        for z, r in ((4.766, .016), (5.006, .024)):
            rod((-4.390, s*1.564, z), (-.628, s*1.564, z), r, STEEL, 3)
    for z, r in ((4.766, .016), (5.006, .024)):
        rod((-4.377, -1.572, z), (-4.377, 1.572, z), r, STEEL, 3)

    console = [
        [(-4.232, -.641, 4.520), (-3.790, -.641, 4.520),
         (-3.790, .641, 4.520), (-4.232, .641, 4.520)],
        [(-4.259, -.679, 5.112), (-3.721, -.679, 4.986),
         (-3.721, .679, 4.986), (-4.259, .679, 5.112)]]
    loft(console, WHITE, False, caps=(WHITE, IRON))
    panel((-4.253, 0, 5.235), Y, (-.154, 0, 1), -X,
          1.325, .318, [(0, -.028), (.028, .014)],
          [ALLOY], GLASS, .052, 1)
    for s in (-1, 1):
        rod((-4.205, s*.636, 4.990), (-4.277, s*.636, 5.384), .021, STEEL, 3)

    rod((-3.317, 0, 4.527), (-3.317, 0, 4.906),
        .073, STEEL, budget(5, 4, 3))
    slab((-3.315, 0, 4.924), (.403, .467, .115), RUBBER, .099)
    beam((-3.106, 0, 4.906), (-3.037, 0, 5.235), .438, .089, RUBBER, Y)

    for x in (-3.865, -2.991):
        beam((x, .889, 4.571), (x, 1.469, 4.571), .076, .136, STEEL, X)
    spin((-4.072, 1.171, 4.823), (-2.767, 1.171, 4.823),
         [(0, .153), (.11, .263), (.89, .263), (1, .153)],
         CREAM, budget(8, 7, 6))
    for x in (-3.861, -2.998):
        rod((x-.025, 1.171, 4.823), (x+.025, 1.171, 4.823),
            .268, STEEL, budget(8, 7, 6))

    rod((-4.718, -.981, 4.510), (-4.718, -.981, 4.839),
        .054, STEEL, budget(5, 4, 3))
    beam((-4.708, -1.146, 4.806), (-4.708, -.816, 4.806),
         .062, .066, STEEL, X)
    spin((-4.558, -.981, 4.903), (-4.978, -.981, 4.938),
         [(0, .089), (.23, .148), (.88, .164), (1, .174)],
         [CREAM, WHITE, STEEL], budget(7, 6, 5), (CREAM, LENS))

    rod((-4.635, .435, 4.52), (-4.635, .435, 4.76), .027, STEEL, 4)
    spin((-4.422, .435, 4.737), (-5.010, .435, 4.766),
         [(0, .059), (.55, .054), (1, .139)],
         WHITE, budget(6, 5, 4), (WHITE, IRON))

    spin((.763, 1.362, 2.564), (.763, 1.362, 3.982),
         [(0, .135), (.185, .108), (.919, .108), (1, .123)],
         [STEEL, CREAM, IRON], budget(6, 5, 4))
    pipe([(.763, 1.362, 3.917), (.795, 1.362, 4.060),
          (.907, 1.362, 4.118), (1.060, 1.362, 4.122)],
         .111, IRON, budget(6, 5, 4))


# ---------------------------------------------------------------------------
# Mast, rigging, derricks and hydraulic power block
# ---------------------------------------------------------------------------

def build_rig():
    global D
    D = .23
    for s in (-1, 1):
        foot = V((-1.968, s*1.302, 4.493))
        head = V((-1.782, s*.474, 8.739))
        spin(foot, head,
             [(0, .151), (.079, .151), (.103, .116), (1, .091)],
             [STEEL, WHITE, WHITE], budget(6, 5, 5, 4))
        slab((-1.968, s*1.302, 4.565), (.384, .362, .104),
             STEEL, .067, budget(1, 1, 1, 0))
        rod((-1.890, s*.974, 6.154), (-1.888, 0, 6.518),
            .045, WHITE, budget(4, 3))
        rod((-1.802, s*.511, 8.618), (2.220, s*2.627, 1.505), .018, WIRE, 3)
        rod((2.220, s*2.627, 1.478), (2.000, s*2.516, 1.914),
            .042, STEEL, budget(4, 3))

    rod((-1.780, -.973, 8.720), (-1.780, .973, 8.720),
        .054, STEEL, budget(5, 4, 3))
    rod((-1.880, -1.010, 6.143), (-1.880, 1.010, 6.143),
        .061, WHITE, budget(5, 4, 3))
    rod((-1.880, 0, 6.120), (-1.780, 0, 8.771),
        .056, WHITE, budget(5, 4, 3))
    rod((-1.780, 0, 8.662), (-1.780, 0, 9.939),
        .043, STEEL, budget(5, 4, 3), .029)
    spin((-1.780, 0, 9.865), (-1.780, 0, 10.047),
         [(0, .068), (.27, .096), (.77, .096), (1, .065)],
         [IRON, CORK, STEEL], budget(5, 4, 3))

    for s in (-1, 1):
        slab((-1.780, s*.736, 8.887), (.246, .286, .245),
             CREAM, .054, budget(1, 1, 0))
        rod((-1.780, s*.736, 8.910),
            (-1.790, s*.736, 10.935 if s < 0 else 10.424),
            .014, STEEL, 3, .008)
        rod((-1.780, s*.940, 8.716),
            (-1.790, s*.948, 10.314 if s < 0 else 9.944),
            .012, WIRE, 3, .007)

    beam((-1.860, 0, 6.141), (-2.362, 0, 6.141), .191, .108, WHITE, Y)
    spin((-2.309, 0, 6.103), (-2.309, 0, 6.427),
         [(0, .177), (.28, .186), (.49, .129), (1, .107)],
         [STEEL, WHITE, WHITE], budget(5, 4, 3))
    slab((-2.309, 0, 6.451), (.207, 1.605, .119), WHITE, .065)

    rod((-7.838, 0, 2.288), (-1.809, 0, 8.705), .021, WIRE, 3)
    rod((-7.838, 0, 2.211), (-7.640, 0, 2.539), .047, STEEL, 4)
    rod((-1.789, -.101, 8.735), (7.537, -.686, 6.826), .023, WIRE, 3)
    rod((-1.805, .190, 8.664), (5.728, .713, 5.929), .017, WIRE, 3)

    D = .47
    heel = V((1.669, -.124, 1.631))
    tip = V((7.541, -.683, 6.816))
    spin(heel, tip,
         [(0, .169), (.041, .176), (.058, .144),
          (.900, .104), (.950, .113), (.978, .143), (1, .135)],
         [IRON, STEEL, BUFF, BUFF, STEEL, IRON], 8)
    spin((1.668, -.124, .678), (1.668, -.124, 1.682),
         [(0, .195), (.135, .195), (.185, .141), (.824, .141), (1, .169)],
         [STEEL, BUFF, BUFF, IRON], 6)
    rod((1.667, -.353, 1.637), (1.667, .103, 1.637), .083, IRON, 6)

    spin((2.023, .750, 1.021), (5.718, .713, 5.933),
         [(0, .093), (.074, .093), (.110, .073), (.945, .054), (1, .084)],
         [IRON, STEEL, BUFF, STEEL], 6)
    rod((2.021, .750, .678), (2.021, .750, 1.123), .119, STEEL, 5)
    rod((5.718, .713, 5.940), (5.718, .713, 4.622), .015, WIRE, 3)
    spin((5.718, .713, 4.441), (5.718, .713, 4.702),
         [(0, .039), (.25, .091), (.75, .091), (1, .039)],
         [IRON, STEEL, IRON], 5)

    for s, target in ((-1, 4.660), (1, 7.100)):
        x, w, h, d, dep = station(target)
        attach = V((x, s*(w-.071), h+.043))
        p = heel.lerp(tip, .835 if s < 0 else .900)
        rod(attach, p, .019, WIRE, 3)
        direction = (p-attach).normalized()
        rod(attach-direction*.019, attach+direction*.258, .045, STEEL, 4)

    rod((1.633, -.222, 1.429), (7.485, -.788, 6.738), .016, WIRE, 3)

    for j in range(2):
        off = -.138-j*.052
        a = heel.lerp(tip, .057)+Y*off
        b = heel.lerp(tip, .472)+Y*(off-.012)
        c = heel.lerp(tip, .938)+Y*(off+.023)
        pipe([(1.486, -.420-j*.058, 1.028),
              (1.517, -.442-j*.061, 1.556), a, b, c,
              (7.505, -.842-j*.062, 6.766),
              (7.748+j*.051, -.878-j*.048, 6.544),
              (7.723+j*.039, -.918-j*.042, 6.302),
              (7.584, -.926-j*.038, 6.114)],
             .024 if j == 0 else .021, HOSE, 3)

    D = .60
    centre = V((7.510, -.684, 5.953))
    spin(centre-Y*.229, centre+Y*.229,
         [(0, .204), (.105, .388), (.238, .404),
          (.452, .295), (.548, .295), (.762, .404),
          (.895, .388), (1, .204)],
         [IRON, RUBBER, RUBBER, RUBBER, RUBBER, RUBBER, IRON], 12)

    for s in (-1, 1):
        plate = [(-.174, -.129), (-.109, -.222),
                 (.112, -.221), (.178, -.094), (.151, .118),
                 (.068, .432), (-.068, .432), (-.171, .111)]
        loft([[centre+V((x, s*y, z)) for x, z in plate] for y in (.189, .241)],
             BUFF, False)
        rod(centre+Y*(s*.231), centre+Y*(s*.288), .112, STEEL, 7)
        rod(centre+Y*(s*.279), centre+Y*(s*.318), .052, IRON, 6)

    rod((7.509, -.957, 6.359), (7.509, -.412, 6.359), .059, STEEL, 5)
    rod((7.509, -.684, 6.320), (7.539, -.684, 6.843), .041, IRON, 5)
    torus((7.524, -.684, 6.565), Y, .093, .025, STEEL, 7, 3)


# ---------------------------------------------------------------------------
# Deck machinery, hatches and stern roller
# ---------------------------------------------------------------------------

def hatch_pull(p):
    p = V(p)
    path = [p-X*.093-Z*.008,
            p-X*.093+Z*.008,
            p-X*.078+Z*.039,
            p+X*.078+Z*.039,
            p+X*.093+Z*.008,
            p+X*.093-Z*.008]
    pipe(path, [.037, .037, .016, .016, .037, .037],
         STEEL, budget(6, 5, 4))
    for s in (-1, 1):
        small_bolt(p+X*(s*.093)+Y*.023+Z*.006, Z, .009, .008)


def build_deck():
    global D
    D = .82
    cx, cz = 1.894, 1.140
    slab((cx, -.372, .797), (1.064, 2.028, .189), DECK, .123)
    for y in (-1.140, -.363, .402):
        support = [[(cx-.362, y+dy, .830), (cx+.362, y+dy, .830),
                    (cx+.168, y+dy, 1.321), (cx-.168, y+dy, 1.321)]
                   for dy in (-.052, .052)]
        loft(support, STEEL, False)

    rod((cx, -1.580, cz), (cx, .841, cz), .079, IRON, 7)
    for a, b in ((-1.090, -.422), (-.302, .350)):
        spin((cx, a, cz), (cx, b, cz),
             [(0, .300), (.094, .325), (.132, .228),
              (.868, .228), (.906, .325), (1, .300)],
             [STEEL, IRON, WARP, IRON, STEEL], 16, (IRON, IRON))
    for end, s in ((-1.163, -1), (.439, 1)):
        spin((cx, end, cz), (cx, end+s*.405, cz),
             [(0, .202), (.297, .143), (.737, .137), (1, .206)],
             [IRON, STEEL, STEEL], 16, (IRON, IRON))

    D = .73
    for y in (-1.368, -.662):
        beam((.342, y, 2.576), (.342, y, 2.978), .276, .061, STEEL, X)
    spin((.349, -1.448, 2.914), (.349, -.584, 2.914),
         [(0, .091), (.103, .230), (.180, .178),
          (.820, .178), (.897, .230), (1, .091)],
         [STEEL, IRON, WARP, IRON, STEEL], 16, (IRON, IRON))

    D = .58
    for x, y, l, w, z in ((3.068, -1.205, 1.271, .918, .692),
                           (3.393, 1.587, 1.420, .873, .686)):
        slab((x, y, z+.069), (l, w, .186), INNER, .106)
        slab((x, y, z+.182), (l+.044, w+.043, .071), DECK, .123)
        for s in (-1, 1):
            hatch_pull((x, y+s*(w*.5-.083), z+.217))

    D = .76
    bar_y, bar_z = .956, 1.412
    rod((2.185, bar_y, bar_z), (4.429, bar_y, bar_z),
        .036, STEEL, budget(5, 4, 3))
    for x in (2.226, 4.389):
        beam((x, bar_y, .687), (x, bar_y, 1.457), .082, .074, STEEL, X)
    for i in range(7):
        x = 2.351+i*.311
        torus((x, bar_y+.014*sin(i*1.86), bar_z-.119),
              (1, .10*sin(i*2.10), -.05*cos(i*1.61)),
              .141+.007*sin(i*1.31), .023, BRONZE,
              budget(7, 6, 6, 5), 3)

    D = .45
    for s in (-1, 1):
        for x, h in ((5.124, 1.926), (6.489, 1.755), (8.086, 1.714)):
            y = s*.737
            beam((x, y-s*.119, .684), (x, y, h), .091, .095, ALLOY, X)
        beam((4.901, s*.737, 1.938), (8.288, s*.737, 1.688),
             .141, .149, ALLOY, Y)
        beam((4.973, s*.737, 2.009), (8.268, s*.737, 1.758),
             .159, .060, RUBBER, Y)

    D = .91
    for s in (-1, 1):
        y = s*1.623
        loft([[(8.419, y+dy, .696), (8.838, y+dy, .696),
               (8.873, y+dy, 1.686), (8.717, y+dy, 1.791),
               (8.527, y+dy, 1.692)] for dy in (-.065, .065)],
             STEEL, False)
    spin((8.701, -1.782, 1.614), (8.701, 1.782, 1.614),
         [(0, .094), (.055, .094), (.071, .199), (.101, .215),
          (.899, .215), (.929, .199), (.945, .094), (1, .094)],
         [IRON, STEEL, STEEL, RUBBER, STEEL, STEEL, IRON], 10)


def open_tote(c, length, width, height, mat):
    x, y, z = c
    rings = []
    for dz, l, w, r in (
            (0, length-.080, width-.070, .038),
            (height, length+.026, width+.026, .052),
            (height-.005, length-.042, width-.042, .042),
            (.045, length-.133, width-.121, .032)):
        rings.append([(x+u, y+v, z+dz) for u, v in rounded(l, w, r, 1)])
    loft(rings, mat, False, caps=(mat, mat))


def flattened_coil():
    c = V((3.053, -1.197, .908))
    rings = []
    for rho, dz in ((.065, .002), (.079, .033), (.267, .041),
                    (.296, .025), (.289, .002)):
        ring = []
        for j in range(24):
            a = TAU*j/24
            r = rho*(1+.039*sin(3*a+.42)+.020*sin(5*a+.81))
            z = dz+.0028*sin(3*a+1.3)+.0018*sin(7*a)
            ring.append(c+V((r*cos(a), .881*r*sin(a), z)))
        rings.append(ring)
    loft(rings, COIL, True, closed=True)
    path = []
    for j in range(6):
        a = -.82+j*.285
        r = .226+.0075*j
        path.append(c+V((r*cos(a), .881*r*sin(a), .046+.006*sin(1.72*a))))
    path.extend([
        c+V((.218, .195, .046)),
        c+V((.266, .228, .024)),
        c+V((.352, .239, .021)),
        c+V((.437, .215, .020)),
        c+V((.506, .167, .019))])
    pipe(path, .0195, HEMP, 8)


def black_coil():
    points = []
    count = 29
    for i in range(count+1):
        t = i/count
        a = TAU*i/20+.27
        r = (.138+.095*t)*(1+.021*sin(3*a+.44)+.012*sin(5*a+1.03))
        x = 4.505+r*cos(a)
        y = -2.125+r*.85*sin(a)
        z = deck_z(x, y)+.020+.008*t+.0022*sin(3*a+.28)
        points.append(V((x, y, z)))
    end = points[-1]
    tangent = (end-points[-2]).normalized()
    points.append(end+tangent*.058)
    points.append(V((4.225, -2.220, deck_z(4.225, -2.220)+.020)))
    points.append(V((4.069, -2.266, deck_z(4.069, -2.266)+.020)))
    pipe(points, .022, HOSE, budget(6, 5, 4))


def build_deck_clutter():
    global D
    D = .66
    open_tote((2.825, 1.784, .899), .597, .405, .321, TOTE)
    open_tote((3.492, 1.758, .901), .600, .408, .321, TOTE2)
    x, y = 2.612, -.447
    z = deck_z(x, y)-.011
    spin((x, y, z), (x, y, z+.331),
         [(0, .115), (.946, .157), (1, .165), (.988, .144), (.102, .105)],
         [ALLOY, STEEL, STEEL, ALLOY], budget(8, 7, 6), (ALLOY, ALLOY))
    pipe([(x, y-.152, z+.282), (x-.068, y-.145, z+.384),
          (x-.097, y, z+.449), (x-.068, y+.145, z+.384),
          (x, y+.152, z+.282)], .009, STEEL, 3)
    D = .88
    flattened_coil()
    D = .82
    black_coil()


# ---------------------------------------------------------------------------
# Mooring equipment, stockless anchor and buoy bodies
# ---------------------------------------------------------------------------

def fairlead(c):
    c = V(c)
    outside = [(-.213, 0), (-.158, -.110), (.158, -.110),
               (.213, 0), (.158, .110), (-.158, .110)]
    inside = [(x*.747, z*.499) for x, z in outside]
    rings = [[c+V((x, y, z)) for x, z in profile]
             for profile, y in ((outside, -.055), (outside, .055),
                                (inside, .055), (inside, -.055))]
    loft(rings, FITTING, True, creases=(0, 1, 2, 3), closed=True)


def cleat(c):
    c = V(c)
    slab(c+Z*.005, (.268, .119, .031), STEEL, .041, 1)
    for s in (-1, 1):
        small_bolt(c+X*(s*.100)+Z*.019, Z, .012, .012)
    spin(c+Z*.011, c+Z*.111,
         [(0, .054), (.45, .041), (1, .047)],
         STEEL, budget(6, 5, 4))
    pipe([c-X*.205+Z*.131, c-X*.148+Z*.108,
          c-X*.066+Z*.098, c+X*.066+Z*.098,
          c+X*.148+Z*.109, c+X*.205+Z*.137],
         [.020, .028, .036, .036, .028, .020],
         STEEL, budget(6, 5, 4))


def stockless_anchor():
    global D
    D = 1.0

    # Formed doubling plate wrapping the two sides of the stem.
    # Its back penetrates the bow plating and its face follows the rake.
    def plate_x(y, z):
        return -8.773-.239*(z-2.386)+.490*max(0.0, abs(y)-.046)

    plate = []
    for y in (-.389, -.071, .071, .389):
        bevel = .052 if abs(y) > .3 else 0.0
        bottom = 2.058+bevel
        top = 2.622-bevel
        plate.append([
            (plate_x(y, bottom)-.017, y, bottom),
            (plate_x(y, top)-.017, y, top),
            (plate_x(y, top)+.071, y, top),
            (plate_x(y, bottom)+.071, y, bottom)])
    loft(plate, FITTING, False)

    # Rounded, forged shank with a broad foot seated in the crown.
    shank_low = V((-8.813, 0, 2.144))
    shank_top = V((-8.936, 0, 2.859))
    shank_axis = (shank_top-shank_low).normalized()
    back = shank_axis.cross(Y).normalized()
    shank = []
    cross = [(-.68, -1), (.68, -1), (1, -.48),
             (1, .48), (.68, 1), (-.68, 1),
             (-1, .48), (-1, -.48)]
    for p, width, depth in ((shank_low, .074, .075),
                            (shank_top, .052, .051)):
        shank.append([p+Y*(u*width)+back*(v*depth) for u, v in cross])
    loft(shank, ANCHOR, True)

    # Heavy rounded crown and tripping palms.
    spin((-8.812, -.238, 2.144), (-8.812, .238, 2.144),
         [(0, .069), (.21, .104), (.79, .104), (1, .069)],
         ANCHOR, 6)

    # Broad cast flukes sweep back against the shaped doubling plate.
    # Three cross-sections provide real thickness and rolled shoulders.
    for s in (-1, 1):
        rings = []
        for y, z, rx, ry, forward in (
                (.147, 2.130, .070, .078, .113),
                (.241, 2.315, .061, .126, .055),
                (.282, 2.505, .030, .065, .034)):
            x = plate_x(y, z)-forward
            ring = []
            for j in range(6):
                angle = TAU*j/6+PI/6
                lateral = ry*sin(angle)
                xx = x+rx*cos(angle)+.41*lateral
                zz = z-.235*lateral
                ring.append((xx, s*(y+lateral), zz))
            rings.append(ring)
        loft(rings, ANCHOR, True)

    # Recessed hawse with a dark closed throat.
    centre = V((-8.921, 0, 2.846))
    vertical = V((-.236, 0, 1)).normalized()
    outward = V((-1, 0, -.236)).normalized()
    rim = []
    for ry, rz, depth in ((.162, .119, -.027), (.113, .081, .029)):
        rim.append([centre+Y*(ry*cos(TAU*j/8))+
                    vertical*(rz*sin(TAU*j/8))+outward*depth
                    for j in range(8)])
    loft(rim, FITTING, True, caps=(FITTING, IRON))

    # The chain leads over the existing stem roller to the foredeck.
    spin((-8.805, -.231, 2.913), (-8.805, .231, 2.913),
         [(0, .077), (.175, .132), (.326, .101),
          (.674, .101), (.825, .132), (1, .077)],
         [STEEL, IRON, IRON, IRON, STEEL], 6)
    for s in (-1, 1):
        beam((-8.345, s*.162, 2.263), (-8.849, s*.162, 2.931),
             .137, .056, FITTING, X)
    rod((-8.803, 0, 2.952), (-7.792, 0, 2.357), .029, WIRE, 4)


def fender_body(a, b, radius, mat):
    a, b = V(a), V(b)
    axis = b-a
    u, v = axes(axis)
    n = 16
    large = radius > .2
    if large:
        profile = [
            (.045, .419), (.151, .758), (.305, .945),
            (.468, 1.0), (.641, .944), (.792, .741),
            (.896, .433), (.947, .229)]
    else:
        profile = [
            (.104, .620), (.390, 1.0),
            (.728, .839), (.948, .245)]
    rr = []
    for t, rad in profile:
        rr.append([vertex(a+axis*t+
                          (u*cos(TAU*j/n)+v*sin(TAU*j/n))*radius*rad)
                   for j in range(n)])
    low = vertex(a)
    high = vertex(b if not large else a+axis*.964)
    for j in range(n):
        k = (j+1) % n
        face((low, rr[0][k], rr[0][j]), mat, True)
        face((high, rr[-1][j], rr[-1][k]), EYE if large else IRON, True)
    for i in range(len(rr)-1):
        bridge(rr[i], rr[i+1], mat, True)
    hard_ring(rr[-1])
    if large:
        r = radius*.093
        eye_centre = a+axis*.975
        torus(eye_centre, Y, r, r*.48, EYE,
              budget(10, 8, 8, 7), budget(5, 4, 3), 1.18, Z)
        return eye_centre
    return b-Z*.027


def build_mooring():
    global D
    D = 1.0
    for s in (-1, 1):
        for x in (-6.420, 7.100):
            _, w, h, d, dep = station(x)
            fairlead((x, s*(w-.013), h+.119))
        for x in (-5.470, 2.220):
            _, w, h, d, dep = station(x)
            cleat((x, s*(w-.054), h+.032))

        x, y = -7.141, s*.887
        base = station(x)[3]+.024
        slab((x, y, base+.037), (.745, .345, .143), STEEL, .073)
        for dx in (-.205, .205):
            spin((x+dx, y, base+.059), (x+dx, y, base+.398),
                 [(0, .094), (.236, .080), (.797, .080),
                  (.848, .113), (1, .113)], IRON, budget(6, 5, 4))

        x, y = 7.867, s*1.990
        slab((x, y, .765), (.452, .283, .117), STEEL, .055)
        spin((x, y, .801), (x, y, 1.149),
             [(0, .096), (.200, .069), (.800, .069), (1, .103)],
             IRON, budget(6, 5, 4))

    stockless_anchor()

    fenders = [
        (-5.863, -2.682, 1.260, .516, 1.205, BUOY, -.074),
        (-2.759, -2.757, .576, .159, .441, CORK, .045),
        (.846, -2.810, .479, .149, .451, ORANGE, -.046),
        (4.465, -2.744, .536, .157, .472, CORK, .031),
        (6.674, -2.868, 1.013, .343, .835, BUOY, .051)]

    for x, y, z, radius, h, mat, lean in fenders:
        foot = V((x-lean*.55, y, z-h*.5))
        top = V((x+lean, y+.024, z+h*.5))
        neck = fender_body(foot, top, radius, mat)
        _, w, rail, d, dep = station(x)
        attach = V((x+lean*2.2, -(w-.032), rail+.041))
        middle = neck.lerp(attach, .49)+V((.019, -.032, -.031))
        if radius > .2:
            pipe([neck-Y*.038, neck+Y*.029, middle, attach],
                 .019, HEMP, budget(5, 4, 3))
        else:
            pipe([neck, middle, attach], .013, HEMP, 3)


# ---------------------------------------------------------------------------
# Aluminium power skiff with bow facing aft
# ---------------------------------------------------------------------------

skiff_stations = [
    (4.684, .871, 1.945, 2.661),
    (4.908, .946, 1.889, 2.648),
    (5.392, .995, 1.801, 2.596),
    (6.105, 1.012, 1.701, 2.538),
    (6.904, .998, 1.619, 2.503),
    (7.553, .953, 1.574, 2.515),
    (8.042, .846, 1.571, 2.561),
    (8.408, .655, 1.632, 2.635),
    (8.670, .408, 1.806, 2.731),
    (8.806, .192, 2.038, 2.795),
    (8.847, .056, 2.227, 2.815)
]


def skiff_station(x):
    if x <= skiff_stations[0][0]:
        return skiff_stations[0]
    for a, b in zip(skiff_stations, skiff_stations[1:]):
        if a[0] <= x <= b[0]:
            t = (x-a[0])/(b[0]-a[0])
            return tuple(p+(q-p)*t for p, q in zip(a, b))
    return skiff_stations[-1]


def skiff_profile(st):
    x, w, k, h = st
    thickness = min(.056, w*.40)
    floor = k+.157
    return [
        (x, 0, k),
        (x, -.694*w, k+.092),
        (x, -.902*w, k+.229),
        (x, -w, h),
        (x, -w+thickness, h-.009),
        (x, -.682*w+thickness, floor),
        (x, .682*w-thickness, floor),
        (x, w-thickness, h-.009),
        (x, w, h),
        (x, .902*w, k+.229),
        (x, .694*w, k+.092)]


def skiff_chain(a, b, count):
    a, b = V(a), V(b)
    direction = (b-a).normalized()
    lateral, normal = axes(direction, X)
    spacing = (b-a).length/(count-1)
    radius = spacing*.325
    length = spacing*.614
    for i in range(count):
        p = a.lerp(b, i/(count-1))
        p.z -= .016*sin(PI*i/(count-1))
        axis = normal if i % 2 == 0 else lateral
        torus(p, axis, radius, .0128, IRON, 6, 3,
              length/radius, direction)


def build_skiff():
    global D
    D = .68
    profiles = [skiff_profile(st) for st in skiff_stations]
    rr = [[vertex(p) for p in row] for row in profiles]

    for i in range(len(rr)-1):
        a, b = rr[i], rr[i+1]
        for j in range(len(a)):
            k = (j+1) % len(a)
            mat = ALLOY if j in (3, 7) else SKIFF
            detail = .24 if j in (0, 10) else .53 if j in (4, 5, 6) else .88
            face((a[j], a[k], b[k], b[j]), mat, True, detail)
            sharp(a[j], b[j])

    for row in (rr[0], rr[-1]):
        face(row, SKIFF, False, .58)
        hard_ring(row)

    transom = []
    for x in (4.674, 4.744):
        transom.append([(x, -.748, 2.058), (x, -.868, 2.663),
                        (x, .868, 2.663), (x, .748, 2.058)])
    loft(transom, SKIFF, False)

    for s in (-1, 1):
        D = .86 if s < 0 else .59
        pts = [(x, s*(w-.010), h+.008) for x, w, k, h in skiff_stations]
        pipe(pts, .046, ALLOY, 4)
        rub = [(x, s*(w-.014), h-.143)
               for x, w, k, h in skiff_stations[:-1]]
        pipe(rub, .034, RUBBER, 3)
        for x in (5.197, 6.114, 7.025, 7.848):
            _, w, k, h = skiff_station(x)
            beam((x, s*(w-.073), h-.038),
                 (x, s*(w*.693-.043), k+.140), .049, .050, ALLOY, X)

    rod((4.692, -.886, 2.672), (4.692, .886, 2.672), .045, ALLOY, 5)

    D = .92
    bow_ring = []
    for x, w, k, h in skiff_stations[7:]:
        bow_ring.append((x+.028, -w-.012, h-.082))
    bow_ring.append((8.892, 0, 2.728))
    for x, w, k, h in reversed(skiff_stations[7:]):
        bow_ring.append((x+.028, w+.012, h-.082))
    pipe(bow_ring, .087, RUBBER, 6)

    deck_outline = [(8.006, -.815, 2.491), (8.406, -.631, 2.570),
                    (8.676, -.377, 2.676), (8.828, -.077, 2.743),
                    (8.828, .077, 2.743), (8.676, .377, 2.676),
                    (8.406, .631, 2.570), (8.006, .815, 2.491)]
    loft([[(x, y, z-.048) for x, y, z in deck_outline],
          deck_outline], ALLOY, False)

    D = .62
    engine = []
    for z, l, w, r in ((1.819, 1.279, .904, .102),
                        (2.343, 1.204, .855, .097),
                        (2.425, 1.097, .766, .107)):
        engine.append([(6.383+u, v, z) for u, v in rounded(l, w, r, 1)])
    loft(engine, [ENGINE, ALLOY], True, creases=(1,))
    slab((6.380, 0, 2.440), (1.135, .805, .057), ENGINE, .113)
    for y in (-.286, .286):
        rod((6.003, y, 2.462), (6.236, y, 2.462), .023, IRON, 4)
    panel((6.427, -.437, 2.167), X, Z, -Y, .615, .186,
          [(0, -.029), (.021, .013)], [ALLOY], IRON, .041, 1)

    D = .77
    spin((5.197, 0, 1.902), (5.197, 0, 2.937),
         [(0, .132), (.132, .088), (.902, .088), (1, .103)],
         [ALLOY, STEEL, STEEL], 7)
    rod((5.197, -.296, 2.844), (5.197, .296, 2.844), .052, STEEL, 6)
    for s in (-1, 1):
        beam((5.197, s*.036, 2.616), (5.611, s*.461, 1.936),
             .060, .064, ALLOY, X)

    D = .57
    slab((7.494, 0, 2.203), (.363, 1.775, .084), SKIFF, .054)
    for s in (-1, 1):
        beam((7.492, s*.715, 1.745), (7.492, s*.807, 2.204),
             .109, .065, ALLOY, X)

    D = .83
    x = 7.327
    _, w, k, h = skiff_station(x)
    chain_a = V((x, -w-.021, h-.012))
    chain_b = V((7.111, -2.449, 1.557))
    tensioner = chain_a.lerp(chain_b, .65)
    skiff_chain(chain_a, tensioner, 7)
    spin(tensioner, chain_b,
         [(0, .037), (.20, .047), (.80, .043), (1, .029)],
         [STEEL, IRON, STEEL], 5)
    rod((7.203, -w+.004, h-.021), (7.415, -w+.004, h-.021),
        .045, STEEL, 5)

    _, w, k, h = skiff_station(7.640)
    pipe([(7.643, w-.061, h), (7.694, 1.371, 2.102),
          (7.875, 1.984, 1.099)], .033, HEMP, 4)


# ---------------------------------------------------------------------------
# Heavy slack seine web
# ---------------------------------------------------------------------------

def smoothstep(a, b, t):
    q = min(1.0, max(0.0, (t-a)/(b-a)))
    return q*q*(3.0-2.0*q)


def shoulder_height(x):
    u = (x-3.53)/3.55
    return (1.773
            +.307*exp(-((x-4.496)/.677)**2)
            +.149*exp(-((x-5.335)/.567)**2)
            -.251*u
            +.043*sin(5.6*x+.23)
            +.024*sin(10.4*x+1.19))


def shoulder_y(x):
    return -1.136-.053*sin(3.78*x+.26)-.031*sin(7.29*x+.15)


def shoulder_drop(t):
    return .087*t+.216*t*t+.156*t*t*t


def bed_envelope(x):
    return smoothstep(3.324, 3.991, x)*(1.0-smoothstep(6.431, 7.218, x))


def cork_bed(x, t):
    env = bed_envelope(x)
    width = .699+.046*sin(3.64*x+.52)
    y = shoulder_y(x)-width*t
    y *= .566+.434*env
    z = shoulder_height(x)-shoulder_drop(t)
    z += .023*sin(6.6*x+3.12*t)
    z += .023*sin(12.8*x-1.88*t)
    z = .697+(z-.697)*env
    return V((x, y, z))


def web_section(u, folds):
    x = 3.324+3.894*u
    env = bed_envelope(x)
    h = shoulder_height(x)
    phase = TAU*(folds*u+.041*sin(12.36*u+.51))
    result = []

    for t, lateral, dz in (
            (1.0, .032, -.33),
            (1.0, -.091, -.122),
            (.944, -.031, -.028),
            (.524, 0, 0),
            (.0, 0, 0)):
        p = cork_bed(x, t)
        p.y += lateral+.032*sin(phase+.71)*t
        p.z += dz*env+.019*sin(phase+2.11*t)*env
        p.x += .023*sin(phase+.89)*t
        if dz < -.25:
            p.z = .659+.019*sin(7.3*x+.47)
            p.y += .042*sin(4.36*x+.14)
        result.append(p)

    for j, lateral in enumerate((-.784, -.343, .113, .647,
                                  1.084, 1.392, 1.593)):
        b = (lateral+1.115)/2.708
        p2 = phase+.68*sin(5.16*b+2.32*u)+.32*sin(10.3*b+1.7)
        amplitude = (.094+.031*sin(10.1*u+1.3))*env
        crease = amplitude*(sin(p2)+.17*sin(2*p2+.62))
        xx = x+.034*cos(p2+.55)*env+.024*sin(4.71*b+4.1*u)
        xx += .091*(b-.44)**2*sin(5.66*u+.27)
        yy = lateral+.052*sin(7.91*u+2.54*b)+.029*sin(p2)
        yy *= .49+.51*env
        arch = max(0.0, 1-((lateral+.105)/1.736)**2)**.47
        forward = .269*exp(-((x-4.236)/.613)**2)
        sag = .074*sin(5.1*b+3.3*u)+.048*sin(12.8*b-4.16*u)
        zz = .695+env*((h-.695)*arch+forward+sag+crease)

        if xx > 4.380 and abs(yy) < 1.145:
            _, sw, keel, gun = skiff_station(xx)
            underside = keel+.099*(abs(yy)/max(.1, sw))**2
            compression = smoothstep(4.380, 4.705, xx)
            compression *= 1.0-smoothstep(sw-.089, sw+.110, abs(yy))
            bearing = underside+.028+.010*sin(p2)
            delta = zz-bearing
            softened = .5*(zz+bearing-sqrt(delta*delta+.0064))
            zz += (softened-zz)*compression
            if xx < 6.265 and env > .80:
                support = bearing-.048
                zz += max(0.0, support-zz)*compression

        if j == 4:
            zz = .699+(zz-.699)*.931
        elif j == 5:
            zz = .688+(zz-.688)*.583
            yy += .046*sin(p2+.57)
        elif j == 6:
            zz = .659+.019*sin(11.3*u+.62)
            yy -= .049+.055*cos(8.77*u+.39)
        result.append(V((xx, yy, zz)))

    original = [p.copy() for p in result]
    for j in (4, 5, 6, 7, 8, 9, 10):
        factor = .18 if j == 4 else .29
        avg = (original[j-1]+original[j+1])*.5
        result[j].z = original[j].z*(1-factor)+avg.z*factor
        result[j].y = original[j].y*.91+avg.y*.09
    return result


def build_web(nx, folds, extra_rolls):
    global D
    D = .82
    web_start = len(faces)

    def station_u(i):
        t = i/nx
        return t-.026*sin(PI*t)

    us = [station_u(i) for i in range(nx+1)]
    sections = [web_section(u, folds) for u in us]
    original = [[p.copy() for p in row] for row in sections]

    for i in range(1, nx):
        for j in range(2, 11):
            p = original[i][j]
            avg = (original[i-1][j]+original[i+1][j])*.5
            amount = .19 if j in (5, 6, 7, 8) else .10
            if j in (2, 3, 4):
                amount = .16
            sections[i][j].z = p.z*(1-amount)+avg.z*amount

    grid = [[vertex(p) for p in row] for row in sections]
    ny = len(grid[0])-1

    for i in range(nx):
        for j in range(ny):
            a, b = grid[i][j], grid[i+1][j]
            c, d = grid[i+1][j+1], grid[i][j+1]
            detail = .23 if us[i] > .39 and 5 <= j <= 8 else .89
            mat = NETFOLD if (i+2*j) % 7 == 0 else NET
            pa, pb = sections[i][j], sections[i+1][j]
            pc, pd = sections[i+1][j+1], sections[i][j+1]
            if (pb-pd).length_squared < (pa-pc).length_squared:
                face((a, b, d), mat, True, detail)
                face((b, c, d), mat, True, detail)
            else:
                face((a, b, c), mat, True, detail)
                face((a, c, d), mat, True, detail)

    perimeter = ([grid[i][0] for i in range(nx)] +
                 [grid[nx][j] for j in range(ny)] +
                 [grid[i][ny] for i in range(nx, 0, -1)] +
                 [grid[0][j] for j in range(ny, 0, -1)])
    bottom = vertex((5.244, -.081, .562))
    for i in range(len(perimeter)):
        face((perimeter[i], perimeter[(i+1) % len(perimeter)], bottom),
             NET, False, .15)
    hard_ring(perimeter)

    def sample(u, v):
        u = max(.00001, min(.99999, u))
        v = max(.00001, min(.99999, v))*ny
        i = 0
        while i < nx-1 and us[i+1] < u:
            i += 1
        j = min(ny-1, int(v))
        r = (u-us[i])/(us[i+1]-us[i])
        t = v-j
        a, b = sections[i][j], sections[i+1][j]
        c, d = sections[i+1][j+1], sections[i][j+1]
        if (b-d).length_squared < (a-c).length_squared:
            if r+t <= 1:
                return a*(1-r-t)+b*r+d*t
            return b*(1-t)+c*(r+t-1)+d*(1-r)
        if r >= t:
            return a*(1-r)+b*(r-t)+c*t
        return a*(1-t)+c*r+d*(t-r)

    D = .94
    for j in range(extra_rolls):
        rings = []
        u0 = .091+j*.052
        count = budget(9, 8, 7, 6)
        for k in range(count):
            t = k/(count-1)
            u = u0+.011*sin(6.4*t+.76*j)+.006*sin(11.8*t+1.4*j)

            # The loose rolled folds begin inboard of the cork-bearing bed.
            # Their ends disappear smoothly into the principal net surface.
            v = .385+.564*t
            p = sample(u, v)
            taper = sin(PI*t)**.60
            width = (.045+.086*taper)*(.96+.095*sin(j*2.37+t*7.2))
            rise = (.034+.096*taper)*(.95+.13*sin(j*1.72+t*8.3))
            p.x -= .019+.014*cos(t*6.4+j)
            p.z -= .025+.011*cos(8.9*t+j)
            p.z -= .051*(1-taper)
            p.y += .018*sin(8.20*t+.61*j)

            rings.append([
                p+V((-width*.82, 0, -.076)),
                p+V((-width, 0, rise*.21)),
                p+V((-width*.64, 0, rise*.84)),
                p+V((width*.11, 0, rise)),
                p+V((width*.81, 0, rise*.57)),
                p+V((width*.88, 0, -.071))])

        # Explicit triangulation makes the contact surface deterministic.
        rr = [[vertex(p) for p in ring] for ring in rings]
        mat = NETFOLD if j % 3 != 1 else NET
        for i in range(len(rr)-1):
            for k in range(6):
                q = (k+1) % 6
                a, b = rr[i][k], rr[i+1][k]
                c, d = rr[i+1][q], rr[i][q]
                if ((V(verts[a])-V(verts[c])).length_squared <
                        (V(verts[b])-V(verts[d])).length_squared):
                    face((a, b, c), mat, True)
                    face((a, c, d), mat, True)
                else:
                    face((a, b, d), mat, True)
                    face((b, c, d), mat, True)
        face(rr[0][::-1], mat, False)
        face(rr[-1], mat, False)
        hard_ring(rr[0])
        hard_ring(rr[-1])

    web_end = len(faces)

    D = .68
    lead = []
    lead_steps = budget(12, 11, 10, 8)
    for i in range(lead_steps+1):
        t = i/lead_steps
        u = .104+.772*t
        v = .838+.038*sin(10.8*t+.31)+.023*sin(22.1*t)
        p = sample(u, v)
        p.z += .014
        lead.append(p)
    pipe(lead, .034, CORD, budget(4, 4, 3))
    for i in range(1, lead_steps, 3):
        direction = (lead[i+1]-lead[i-1]).normalized()
        rod(lead[i]-direction*.067, lead[i]+direction*.067,
            .046, IRON, budget(4, 3))
    pipe([(4.399, .957, 1.411), (4.319, 1.134, 1.396),
          lead[3]], .026, CORD, 3)

    # Only the heavy web and the lead line remain on the hanging side.
    # The former angular loose wire loops are omitted.
    return sample, web_start, web_end


# ---------------------------------------------------------------------------
# Exact vertical support against the finished triangulated seine
# ---------------------------------------------------------------------------

def projected_triangle(a, b, c):
    a, b, c = V(a), V(b), V(c)
    normal = (b-a).cross(c-a)
    if abs(normal.z) < 1.e-10:
        return None

    if normal.z < 0:
        b, c = c, b
        normal.negate()

    sx = -normal.x/normal.z
    sy = -normal.y/normal.z
    offset = a.z-sx*a.x-sy*a.y

    boundary = []
    for p, q in ((a, b), (b, c), (c, a)):
        dx, dy = q.x-p.x, q.y-p.y
        boundary.append((-dy, dx, dy*p.x-dx*p.y))

    return (min(a.x, b.x, c.x), max(a.x, b.x, c.x),
            min(a.y, b.y, c.y), max(a.y, b.y, c.y),
            sx, sy, offset, boundary,
            [(a.x, a.y), (b.x, b.y), (c.x, c.y)])


def triangle_set(start, end):
    result = []
    for i in range(start, end):
        ids = faces[i]
        p = [V(verts[j]) for j in ids]
        for k in range(1, len(p)-1):
            tri = projected_triangle(p[0], p[k], p[k+1])
            if tri is not None:
                result.append(tri)
    return result


def xy_overlap(a, b):
    return (a[0] <= b[1]+1.e-7 and a[1] >= b[0]-1.e-7 and
            a[2] <= b[3]+1.e-7 and a[3] >= b[2]-1.e-7)


def clip_polygon(poly, edge):
    if not poly:
        return []
    a, b, c = edge
    result = []
    p = poly[-1]
    dp = a*p[0]+b*p[1]+c
    for q in poly:
        dq = a*q[0]+b*q[1]+c
        inside_p = dp >= -1.e-9
        inside_q = dq >= -1.e-9

        if inside_p != inside_q:
            denom = dp-dq
            if abs(denom) > 1.e-14:
                t = min(1.0, max(0.0, dp/denom))
                result.append((p[0]+t*(q[0]-p[0]),
                               p[1]+t*(q[1]-p[1])))
        if inside_q:
            result.append(q)
        p, dp = q, dq
    return result


def vertical_support(lower_surface, bearing_surface):
    # The extrema of two linear planes on their projected intersection
    # occur at the vertices of the clipped polygon.
    required = -1.e20

    for low in lower_surface:
        for high in bearing_surface:
            if not xy_overlap(low, high):
                continue
            polygon = low[8]
            for boundary in high[7]:
                polygon = clip_polygon(polygon, boundary)
                if not polygon:
                    break
            if not polygon:
                continue
            sx = high[4]-low[4]
            sy = high[5]-low[5]
            dz = high[6]-low[6]
            for x, y in polygon:
                required = max(required, sx*x+sy*y+dz)

    return required


def surface_height(surface, x, y, fallback):
    z = -1.e20
    for tri in surface:
        if x < tri[0] or x > tri[1] or y < tri[2] or y > tri[3]:
            continue
        if all(a*x+b*y+c >= -1.e-7 for a, b, c in tri[7]):
            z = max(z, tri[4]*x+tri[5]*y+tri[6])
    return fallback if z < -1.e10 else z


def barrel_rings(c, axis, radius, length, rotation, fuller=False):
    axis = V(axis).normalized()
    u, v = axes(axis)
    if fuller:
        profile = [(-.432, .811), (-.257, .979),
                   (.257, .979), (.432, .811)]
    else:
        profile = [(-.410, .843), (0.0, 1.0), (.410, .843)]

    rings = []
    for t, r in profile:
        rings.append([c+axis*(length*t)+
                      (u*cos(TAU*j/10+rotation)+
                       v*sin(TAU*j/10+rotation))*(radius*r)
                      for j in range(10)])
    return rings


def barrel_surfaces(rings, c, axis, length):
    lower = []
    upper = []

    def add_triangle(a, b, d):
        normal = (b-a).cross(d-a)
        if normal.dot((a+b+d)/3-c) < 0:
            normal.negate()
        tri = projected_triangle(a, b, d)
        if tri is not None:
            if normal.z < 0:
                lower.append(tri)
            else:
                upper.append(tri)

    for i in range(len(rings)-1):
        for j in range(10):
            k = (j+1) % 10
            a, b = rings[i][j], rings[i][k]
            d, e = rings[i+1][j], rings[i+1][k]
            add_triangle(a, b, e)
            add_triangle(a, e, d)

    # A conservative solid envelope also protects the recessed rope mouths.
    for ring, s in ((rings[0], -1), (rings[-1], 1)):
        end = c+axis*(s*length*.5)
        for j in range(10):
            add_triangle(end, ring[j], ring[(j+1) % 10])

    return lower, upper


def shifted_surface(surface, dz):
    return [(t[0], t[1], t[2], t[3],
             t[4], t[5], t[6]+dz, t[7], t[8]) for t in surface]


def prepare_float_rows(row_counts, fuller_count, sample, net_surface):
    rng = random.Random(81377)
    rows = [
        (.083, 5.055, .239, .15),
        (.406, 5.092, .238, 1.31),
        (.739, 5.025, .236, 2.47),
        (.248, 4.985, .234, 3.66)]

    raw = []
    index = 0
    for ri, count in enumerate(row_counts):
        t0, centre_x, pitch, phase = rows[ri]
        start = centre_x-(count-1)*pitch*.5
        row = []

        for j in range(count):
            fraction = (j+.5)/count
            x = start+j*pitch
            x += .009*sin(2.21*j+phase)+.005*sin(5.73*fraction+phase)
            t = t0+.029*sin(6.31*fraction+phase)
            t += .014*sin(13.87*fraction+phase*.6)
            t += rng.uniform(-.008, .008)
            if ri == 3:
                x += .036*sin(PI*fraction)

            p = cork_bed(x, t)
            column = 4-t/.524 if t < .524 else 3-(t-.524)/.420
            q = sample((x-3.324)/3.894, column/11)
            p = p.lerp(q, .62)

            slope = (.087+.432*t+.468*t*t)/.699
            p.y -= .042*slope/sqrt(1+slope*slope)
            p.y += .007*sin(j*2.36+phase)
            p.z = surface_height(net_surface, p.x, p.y, p.z)

            radius = rng.uniform(.111, .124)
            length = pitch*rng.uniform(.862, .908)
            value = rng.random()
            mat = FADED if value < .139 else GOLD if value < .553 else CORK
            tone = .095+.847*((.123+index*.61803398875) % 1.0)
            rotation = rng.uniform(0, TAU/10)
            priority = (3.0 if ri == 3 else 2.0 if ri == 2 else 1.0)
            priority += .44 if j in (0, count-1) else .0
            priority += rng.random()*.36

            row.append({
                "p": p, "r": radius, "l": length, "mat": mat,
                "tone": tone, "rot": rotation, "priority": priority,
                "index": index, "row": ri, "j": j,
                "full": False})
            index += 1
        raw.append(row)

    ranked = sorted((item for row in raw for item in row),
                    key=lambda item: -item["priority"])
    for item in ranked[:fuller_count]:
        item["full"] = True

    # Local tangents follow the loaded web without following individual
    # tessellation edges. The upper bight bears on the two lower rows.
    supporting_corks = []
    finished = []
    for ri, row in enumerate(raw):
        row_result = []
        pending_supports = []

        for j, item in enumerate(row):
            p = item["p"].copy()
            if len(row) == 1:
                axis = X.copy()
            else:
                a = row[max(0, j-1)]["p"]
                b = row[min(len(row)-1, j+1)]["p"]
                axis = b-a
                dx = max(.0001, abs(axis.x))
                axis.y = max(-.29*dx, min(.29*dx, axis.y))
                axis.z = max(-.44*dx, min(.44*dx, axis.z))
                axis.normalize()
            if ri % 2:
                axis.negate()

            p.z = 0
            rings = barrel_rings(p, axis, item["r"], item["l"],
                                 item["rot"], item["full"])
            lower, upper = barrel_surfaces(rings, p, axis, item["l"])

            x0, x1 = p.x-.21, p.x+.21
            y0, y1 = p.y-.19, p.y+.19
            candidates = [t for t in net_surface
                          if t[0] <= x1 and t[1] >= x0 and
                          t[2] <= y1 and t[3] >= y0]
            z = vertical_support(lower, candidates)
            if z < -1.e10:
                z = item["p"].z+item["r"]

            if ri == 3:
                below = []
                for cx, cy, top in supporting_corks:
                    if abs(cx-p.x) < .29 and abs(cy-p.y) < .27:
                        below.extend(top)
                if below:
                    z = max(z, vertical_support(lower, below))

            p.z = z+.0011
            rings = [[v+Z*p.z for v in ring] for ring in rings]
            item["c"] = p
            item["axis"] = axis
            item["rings"] = rings

            pending_supports.append((p.x, p.y, shifted_surface(upper, p.z)))
            row_result.append(item)

        if ri < 2:
            supporting_corks.extend(pending_supports)

        if ri % 2:
            row_result.reverse()
        finished.extend(row_result)

    return finished


# ---------------------------------------------------------------------------
# Continuous threaded corkline with six-section slack bends
# ---------------------------------------------------------------------------

def connect_unequal(outer, inner, mat):
    # Advance the two circular perimeters in angular order.
    n, m = len(outer), len(inner)
    i = j = 0
    while i < n or j < m:
        ti = (i+1)/n if i < n else 2.0
        tj = (j+1)/m if j < m else 2.0
        a, b = outer[i % n], inner[j % m]
        if abs(ti-tj) < 1.e-9:
            face((a, outer[(i+1) % n], inner[(j+1) % m], b), mat, True)
            i += 1
            j += 1
        elif ti < tj:
            face((a, outer[(i+1) % n], b), mat, True)
            i += 1
        else:
            face((a, inner[(j+1) % m], b), mat, True)
            j += 1


def rope_frame(p, tangent, hint, radius=.0172, mouth=0.0):
    u, v = axes(tangent, hint)
    ids = [vertex(p+radius*(u*cos(TAU*j/3)+v*sin(TAU*j/3)),
                  mouth=mouth) for j in range(3)]
    return ids, u


def bezier_point(a, b, c, d, t):
    q = 1-t
    return a*q**3+b*(3*q*q*t)+c*(3*q*t*t)+d*t**3


def bezier_tangent(a, b, c, d, t):
    q = 1-t
    return (b-a)*(3*q*q)+(c-b)*(6*q*t)+(d-c)*(3*t*t)


def slack_bend(a, b, ta, tb, start_ring, end_ring, start_u,
               turn=False, buried=False):
    span = (b-a).length
    if turn:
        handle = min(.255, max(.115, span*.67))
        sag = min(.074, .136*span)
    elif buried:
        handle = min(.149, max(.045, span*.34))
        sag = min(.052, .11*span)
    else:
        handle = max(.0035, min(.034, span*.32))
        sag = min(.015, .107*span)

    c1 = a+ta*handle
    c2 = b-tb*handle

    previous = start_ring
    hint = start_u
    for k in range(1, 6):
        t = k/6
        p = bezier_point(a, c1, c2, b, t)
        tangent = bezier_tangent(a, c1, c2, b, t)
        # A quartic sag preserves the endpoint directions at both mouths.
        p.z -= sag*16*t*t*(1-t)*(1-t)
        tangent.z -= sag*32*t*(1-t)*(1-2*t)
        if tangent.length < 1.e-7:
            tangent = b-a
        ring, hint = rope_frame(p, tangent.normalized(), hint)
        bridge(previous, ring, HEMP, True)
        previous = ring

    # Cyclically match the last section to avoid a twist at the next cork.
    best_cost = 1.e30
    aligned = end_ring
    for offset in range(3):
        test = end_ring[offset:]+end_ring[:offset]
        cost = sum((V(verts[previous[j]])-V(verts[test[j]])).length_squared
                   for j in range(3))
        if cost < best_cost:
            best_cost = cost
            aligned = test
    bridge(previous, aligned, HEMP, True)


def build_corkline(row_counts, fuller_count, sample, net_surface):
    global D, TONE
    D = 1.0
    TONE = .5
    data = prepare_float_rows(row_counts, fuller_count, sample, net_surface)

    # Each rope section shares its mouth vertices with the cork.
    # The filled bore and the rope form one closed, continuous exterior.
    previous = None

    for item in data:
        c, axis = item["c"], item["axis"]
        length = item["l"]
        mat = item["mat"]
        TONE = item["tone"]

        outside = [[vertex(p) for p in ring] for ring in item["rings"]]
        for a, b in zip(outside, outside[1:]):
            bridge(a, b, mat, True)

        u, v = axes(axis)
        radial = u*cos(item["rot"])+v*sin(item["rot"])
        a = c-axis*(length*.472)
        b = c+axis*(length*.472)
        entry, entry_u = rope_frame(a, axis, radial, .0172, 1.0)
        exit_ring, exit_u = rope_frame(b, axis, radial, .0172, 1.0)

        connect_unequal(outside[0], entry, mat)
        connect_unequal(outside[-1], exit_ring, mat)
        hard_ring(entry)
        hard_ring(exit_ring)

        TONE = .5
        if previous is None:
            # The leading end descends through the surface and terminates
            # well inside the closed web volume.
            p = a-axis*.156+V((-.029, .073, 0))
            p.z = surface_height(net_surface, p.x, p.y, c.z-.10)-.124
            tangent = (a-p).normalized()
            start_ring, start_u = rope_frame(p, tangent, radial)
            face(start_ring[::-1], HEMP, False, .15)
            hard_ring(start_ring)
            slack_bend(p, a, tangent, axis, start_ring, entry,
                       start_u, False, True)
        else:
            slack_bend(previous["p"], a, previous["axis"], axis,
                       previous["ring"], entry, previous["u"],
                       previous["row"] != item["row"])

        previous = {"p": b, "axis": axis, "ring": exit_ring,
                    "u": exit_u, "row": item["row"]}

    b = previous["p"]
    axis = previous["axis"]
    p = b+axis*.176+V((.019, -.160, 0))
    p.z = surface_height(net_surface, p.x, p.y, b.z-.18)-.147
    tangent = (p-b).normalized()
    end_ring, unused = rope_frame(p, tangent, previous["u"])
    slack_bend(b, p, axis, tangent, previous["ring"], end_ring,
               previous["u"], False, True)
    face(end_ring, HEMP, False, .15)
    hard_ring(end_ring)
    TONE = .5


# ---------------------------------------------------------------------------
# Reserve hardware
# ---------------------------------------------------------------------------

def add_details():
    global D

    def attempt(fn):
        state = snapshot()
        fn()
        if triangles > LIMIT:
            restore(state)
            return False
        return True

    D = .98
    for s in (-1, 1):
        for i in (13, 15, 17, 18, 7, 5):
            def socket(i=i, s=s):
                x, w, h, d, dep = stations[i]
                y = s*(w-(.077 if i >= 12 else .087))
                rod((x, y, h+.023), (x, y, h+.112), .043, STEEL, 6)
            if triangles+20 <= LIMIT:
                attempt(socket)

    D = .82
    for y in (-1.201, .465):
        for dx, dz in ((-.102, -.061), (.102, -.061), (.107, .06), (-.103, .06)):
            def bolt(y=y, dx=dx, dz=dz):
                s = -1 if y < 0 else 1
                p = V((1.894+dx, y, 1.140+dz))
                rod(p-Y*s*.019, p+Y*s*.029, .026, STEEL, 6)
            if triangles+20 <= LIMIT:
                attempt(bolt)

    D = .64
    for s in (-1, 1):
        for dx, dz in ((-.098, .042), (.098, .042), (-.091, -.118), (.092, -.118)):
            def block_bolt(s=s, dx=dx, dz=dz):
                p = V((7.510+dx, -.684+s*.244, 5.953+dz))
                rod(p-Y*s*.009, p+Y*s*.027, .021, STEEL, 5)
            if triangles+16 <= LIMIT:
                attempt(block_bolt)

    D = .74
    for x, y, z in ((3.068, -1.205, .911), (3.393, 1.587, .905)):
        for dx in (-.492, .492):
            for dy in (-.316, .316):
                def hatch_bolt(x=x, y=y, z=z, dx=dx, dy=dy):
                    rod((x+dx, y+dy, z-.012), (x+dx, y+dy, z+.013),
                        .020, STEEL, 5)
                if triangles+16 <= LIMIT:
                    attempt(hatch_bolt)

    D = .79
    for z in (2.127, 2.165, 2.203):
        def vent(z=z):
            beam((6.174, -.455, z), (6.683, -.455, z+.003),
                 .020, .026, ALLOY, Z)
        if triangles+12 <= LIMIT:
            attempt(vent)

    D = .45
    heel = V((1.669, -.124, 1.631))
    tip = V((7.541, -.683, 6.816))
    direction = (tip-heel).normalized()
    for t in (.185, .479, .745, .888):
        def clamp_band(t=t):
            p = heel.lerp(tip, t)
            radius = .151-.041*t
            rod(p-direction*.023, p+direction*.023, radius, STEEL, 7)
        if triangles+24 <= LIMIT:
            attempt(clamp_band)

    D = .24
    for i in range(6):
        def step(i=i):
            z = 6.735+i*.276
            t = (z-4.493)/(8.739-4.493)
            y = 1.302+(.474-1.302)*t
            x = -1.968+.186*t
            rod((x, -y-.016, z), (x, y+.016, z), .021, STEEL, 4)
        if triangles+12 <= LIMIT:
            attempt(step)


# ---------------------------------------------------------------------------
# Triangle allocation using the actual closed geometry
# ---------------------------------------------------------------------------

def build_vessel(economy):
    global ECON
    ECON = economy
    reset()
    random.seed(481763)
    build_hull()
    build_house()
    build_rig()
    build_deck()
    build_deck_clutter()
    build_mooring()
    build_skiff()


row_variants = [
    (8, 7, 6, 5),
    (8, 7, 6, 4),
    (8, 7, 5, 4),
    (7, 7, 5, 4),
    (7, 6, 5, 4),
    (7, 6, 5, 3),
    (7, 6, 4, 3),
    (6, 6, 4, 3),
    (6, 5, 4, 3),
    (6, 5, 4, 2),
    (6, 5, 3, 2),
    (5, 5, 3, 2),
    (5, 4, 3, 2),
    (5, 4, 3, 1),
    (4, 4, 3, 1),
    (4, 3, 3, 1),
    (4, 3, 2, 1),
    (3, 3, 2, 1),
    (3, 2, 2, 1)]

web_variants = [
    (26, 6, 5),
    (24, 6, 5),
    (23, 6, 4),
    (22, 6, 4),
    (21, 5, 4),
    (20, 5, 3),
    (19, 5, 3),
    (18, 5, 3),
    (17, 4, 3),
    (16, 4, 3),
    (15, 4, 2),
    (14, 4, 2),
    (13, 3, 2),
    (12, 3, 2),
    (11, 3, 1),
    (10, 3, 1),
    (9, 2, 1),
    (8, 2, 1)]


def corkline_cost(count, fuller):
    # Three ten-sided barrel sections and two three-sided rope mouths.
    # Each additional rounded barrel section costs twenty triangles.
    # Every bend contains six complete tube sections.
    barrel_cost = count*(40+2*(10+3))
    bend_cost = (count+1)*6*2*3
    return barrel_cost+bend_cost+2+20*fuller


best = None

for economy in range(4):
    build_vessel(economy)
    vessel_state = snapshot()

    for nx_count, folds, rolls in web_variants:
        restore(vessel_state)
        sample, web_start, web_end = build_web(nx_count, folds, rolls)

        for rows in row_variants:
            count = sum(rows)
            needed = triangles+corkline_cost(count, 0)
            if needed > LIMIT:
                continue

            fuller = min(count, (LIMIT-needed)//20)
            score = (count*43.0+min(count, 24)*46.0+
                     min(nx_count, 20)*7.8+rolls*31.0+
                     min(folds, 5)*8.7+
                     min(fuller, 10)*3.5+fuller*.55-
                     economy*17.0)

            if count == 26:
                score += 96
            if nx_count < 13:
                score -= 133
            if rolls < 2:
                score -= 102

            candidate = (score, economy, nx_count, folds, rolls,
                         rows, fuller)
            if best is None or score > best[0]:
                best = candidate
            break


built = False

if best is not None:
    _, economy, nx_count, folds, rolls, rows, fuller = best
    build_vessel(economy)
    sample, web_start, web_end = build_web(nx_count, folds, rolls)
    net_surface = triangle_set(web_start, web_end)
    web_state = snapshot()

    for rounded_count in range(fuller, -1, -1):
        restore(web_state)
        build_corkline(rows, rounded_count, sample, net_surface)
        if triangles <= LIMIT:
            built = True
            break


if not built:
    build_vessel(3)
    vessel_state = snapshot()

    for nx_count, folds, rolls in (
            (16, 4, 2), (14, 4, 2), (12, 3, 2),
            (11, 3, 1), (9, 2, 1), (8, 2, 1)):
        restore(vessel_state)
        sample, web_start, web_end = build_web(nx_count, folds, rolls)
        net_surface = triangle_set(web_start, web_end)
        web_state = snapshot()

        for rows in row_variants:
            restore(web_state)
            if triangles+corkline_cost(sum(rows), 0) > LIMIT:
                continue
            build_corkline(rows, 0, sample, net_surface)
            if triangles <= LIMIT:
                built = True
                break
        if built:
            break

if not built:
    raise RuntimeError("DockBoatB geometry exceeded the triangle allowance")

add_details()

if triangles > LIMIT:
    raise RuntimeError("DockBoatB exceeds 15000 triangles")


# ---------------------------------------------------------------------------
# Single static mesh with outward normals and per-face bake priorities
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("DockBoatB")
mesh.from_pydata([(x, y+CENTRELINE, z) for x, y, z in verts], [], faces)
mesh.update(calc_edges=True)

for m in materials:
    mesh.materials.append(m)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()
bm.faces.index_update()

bm.faces.layers.float.new("detail")
bm.faces.layers.float.new("tone")
bm.verts.layers.float.new("rail_edge")
bm.verts.layers.float.new("cork_mouth")

detail_layer = bm.faces.layers.float["detail"]
tone_layer = bm.faces.layers.float["tone"]
rail_layer = bm.verts.layers.float["rail_edge"]
mouth_layer = bm.verts.layers.float["cork_mouth"]

for v in bm.verts:
    v[rail_layer] = rail_weights[v.index]
    v[mouth_layer] = mouth_weights[v.index]

for f in bm.faces:
    mat, smooth, detail, tone = metadata[f.index]
    f.material_index = mat
    f.smooth = smooth
    f[detail_layer] = float(detail)
    f[tone_layer] = float(tone)

for e in bm.edges:
    a, b = e.verts[0].index, e.verts[1].index
    key = (min(a, b), max(a, b))
    if key in sharp_edges:
        e.smooth = False
    elif len(e.link_faces) == 2:
        f1, f2 = e.link_faces
        if not f1.smooth or not f2.smooth:
            e.smooth = False

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

remaining = set(bm.faces)
while remaining:
    first = remaining.pop()
    component = [first]
    stack = [first]
    while stack:
        current = stack.pop()
        for e in current.edges:
            for neighbour in e.link_faces:
                if neighbour in remaining:
                    remaining.remove(neighbour)
                    component.append(neighbour)
                    stack.append(neighbour)

    origin = component[0].verts[0].co.copy()
    volume = 0.0
    for f in component:
        points = [v.co-origin for v in f.verts]
        for j in range(1, len(points)-1):
            volume += points[0].dot(points[j].cross(points[j+1]))
    if volume < 0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final DockBoatB mesh exceeds 15000 triangles")

boat = bpy.data.objects.new("DockBoatB", mesh)
bpy.context.scene.collection.objects.link(boat)
boat.location = (0.0, 0.0, 0.0)
boat.rotation_euler = (0.0, 0.0, 0.0)
boat.scale = (1.0, 1.0, 1.0)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-10.2, -9.2, 1.5), (10.2, -3.6, 7), 1), ((-15.2, -3.2, 1.5), (-9.6, 3.2, 7), 1), ((-9.2, -8.2, -4), (9.2, -3.7, -0.4), 0.35), ((-10.2, 3.6, 1.5), (10.2, 9.2, 7), 1), ((9.6, -3.2, 1.5), (15.2, 3.2, 7), 1), ((-9.2, 3.7, -4), (9.2, 8.2, -0.4), 0.35), ((-9.2, -3.2, -6), (9.2, 3.2, -3), 0.35), ((-12.2, -6.2, 14), (12.2, 6.2, 18), 0.5)]
