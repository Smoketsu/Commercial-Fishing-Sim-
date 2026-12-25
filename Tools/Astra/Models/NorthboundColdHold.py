import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(341960)

NAME = "NorthboundColdHold"
PI = math.pi
TAU = math.tau

# Ship coordinates in metres. The two rack banks retain their original
# positions relative to the vessel and the intervening clear passage.

vertices = []
faces = []
face_materials = []
face_details = []
face_smoothing = []
face_age = []
face_seed = []
corner_local = []
corner_extent = []
corner_normals = []
materials = []

bank = 1
part_age = 0.5
part_seed = 0.5


# ---------------------------------------------------------------------------
# Procedural surface construction
# ---------------------------------------------------------------------------

def make_material(name, color, metallic, roughness, kind,
                  wear=1.0, frost=0.0, contact=0.0):

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    rows = {}

    def node(node_type, column):
        n = nodes.new(node_type)
        row = rows.get(column, 0)
        n.location = (column * 235, -row * 185)
        rows[column] = row + 1
        return n

    def put(socket, value):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def op(operation, a, b=None, col=4, clamp=False):
        n = node("ShaderNodeMath", col)
        n.operation = operation
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, col=4):
        return op('ADD', a, b, col)

    def sub(a, b, col=4):
        return op('SUBTRACT', a, b, col)

    def mul(a, b, col=4):
        return op('MULTIPLY', a, b, col)

    def div(a, b, col=4):
        return op('DIVIDE', a, b, col)

    def minimum(a, b, col=4):
        return op('MINIMUM', a, b, col)

    def maximum(a, b, col=4):
        return op('MAXIMUM', a, b, col)

    def absolute(a, col=4):
        return op('ABSOLUTE', a, col=col)

    def sat(a, col=5):
        return op('MULTIPLY', a, 1.0, col, True)

    def ramp(a, low, high, col=5):
        return sat(mul(sub(a, low, col), 1.0 / (high - low), col), col)

    def inv(a, col=5):
        return sub(1.0, a, col)

    def vm(operation, a, b, col=1):
        n = node("ShaderNodeVectorMath", col)
        n.operation = operation
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def split(a, col=1):
        n = node("ShaderNodeSeparateXYZ", col)
        put(n.inputs[0], a)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def mix(fac, a, b, col=8):
        n = node("ShaderNodeMix", col)
        n.data_type = 'RGBA'
        n.clamp_factor = True
        put(n.inputs[0], fac)
        put(n.inputs[6], (*a, 1.0) if isinstance(a, tuple) else a)
        put(n.inputs[7], (*b, 1.0) if isinstance(b, tuple) else b)
        return n.outputs[2]

    def noise(coords, scale, detail, rough=0.65,
              distortion=0.0, col=2):
        n = node("ShaderNodeTexNoise", col)
        n.noise_dimensions = '3D'
        put(n.inputs['Vector'], coords)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def attr(name, socket='Fac'):
        n = node("ShaderNodeAttribute", -3)
        n.attribute_name = name
        return n.outputs[socket]

    def scaled(c, amount):
        return tuple(min(0.97, max(0.002, v * amount)) for v in c)

    def nearest(value, first, pitch, col=4):
        t = div(sub(value, first, col), pitch, col)
        return mul(sub(op('FRACT', add(t, 0.5, col), col=col),
                       0.5, col), pitch, col)

    def parabolic(value, extent):
        f = sat(div(value, maximum(extent, 0.001, 3), 3), 3)
        return mul(4.0, mul(f, inv(f, 4), 4), 4)

    tex = node("ShaderNodeTexCoord", -4)
    coord = tex.outputs['Object']

    local = attr("surface_local", 'Vector')
    extent = attr("surface_extent", 'Vector')
    age = attr("patina")
    seed = attr("weather_seed")

    u, v, below_top = split(local, -1)
    eu, ev, above_bottom = split(extent, -1)
    x, y, z = split(coord, -1)
    ax = absolute(x, 0)

    du = minimum(u, sub(eu, u, 1), 1)
    dv = minimum(v, sub(ev, v, 1), 1)
    edge_distance = minimum(du, dv, 2)

    coarse = noise(coord, 1.18, 4.0, 0.66, 0.28)
    cloud = noise(coord, 5.8, 5.0, 0.68, 0.32)
    broken = noise(coord, 23.0, 4.0, 0.69, 0.22)
    pits = noise(coord, 88.0, 3.2, 0.71, 0.12)
    grain = noise(coord, 295.0, 2.1, 0.64, 0.05)

    runoff_coord = vm('MULTIPLY', coord, (34.0, 34.0, 1.55))
    fine_runoff_coord = vm('MULTIPLY', coord, (108.0, 108.0, 3.6))
    scratch_coord = vm('MULTIPLY', coord, (6.0, 9.0, 235.0))
    drag_coord = vm('MULTIPLY', coord, (125.0, 92.0, 9.0))

    runoff_noise = noise(runoff_coord, 1.0, 3.0, 0.59, 0.36)
    fine_runoff = noise(fine_runoff_coord, 1.0, 2.7, 0.62, 0.25)
    scratch_noise = noise(scratch_coord, 1.0, 3.0, 0.59, 0.24)
    drag_noise = noise(drag_coord, 1.0, 2.5, 0.61, 0.18)

    age_factor = add(0.30, mul(age, 0.91, 3), 3)
    variation = add(mul(coarse, 0.60, 3), mul(cloud, 0.40, 3), 3)

    edge_width = add(0.0018, mul(broken, 0.008, 3), 3)
    edge = ramp(sub(edge_width, edge_distance, 3), -0.002, 0.003, 4)
    broad_edge = ramp(edge_distance, 0.047, 0.002, 4)
    corner = mul(ramp(du, 0.081, 0.006, 4),
                 ramp(dv, 0.087, 0.005, 4), 4)

    low = ramp(above_bottom, 0.145, 0.003, 4)
    floor_zone = ramp(z, -2.27, -2.845, 4)
    bottom_film = ramp(above_bottom, 0.034, 0.001, 4)
    top_film = ramp(below_top, 0.048, 0.002, 4)

    damp = ramp(add(mul(cloud, 0.58, 4),
                    mul(runoff_noise, 0.42, 4), 4),
                0.43, 0.665, 4)

    # Irregular downward streaks with a defined source, narrowing tail
    # and a broken wet margin.
    def streak(horizontal, distance_down, length, width, col=6):
        drift = mul(sub(runoff_noise, 0.5, col), 0.017, col)
        drift = mul(drift, ramp(distance_down, 0.0, 0.13, col), col)
        lateral = absolute(add(horizontal, drift, col), col)

        length_mask = add(0.54, mul(cloud, 0.91, col), col)
        actual_length = mul(length, length_mask, col)
        fraction = sat(div(distance_down, actual_length, col), col)

        taper = add(0.13, mul(inv(fraction, col), 0.87, col), col)
        half_width = mul(width, taper, col)
        half_width = mul(half_width,
                         add(0.65, mul(broken, 0.83, col), col), col)

        width_mask = sat(div(sub(half_width, lateral, col),
                             maximum(mul(half_width, 0.60, col),
                                     0.001, col), col), col)
        start = ramp(distance_down, -0.004, 0.009, col)
        end = ramp(fraction, 1.0, 0.59, col)
        broken_tail = add(0.48, mul(fine_runoff, 0.75, col), col)
        return mul(mul(start, end, col),
                   mul(width_mask, broken_tail, col), col)

    # Broad calm paint, slightly different batches and chalking.
    fade = ramp(variation, 0.22, 0.79, 4)
    base = mix(fade, scaled(color, 0.86), scaled(color, 1.095), 5)
    base = mix(mul(age, 0.29, 5), base,
               scaled(color, 1.17), 6)
    base = mix(mul(ramp(seed, 0.25, 0.91, 5), 0.13, 5),
               base, scaled(color, 0.84), 7)

    # Soft-edged maintenance paint islands with roller grain.
    if kind in {'liner', 'steel', 'paint', 'buff', 'post', 'beam'}:
        patch_coord = vm('MULTIPLY', coord, (1.18, 0.82, 1.67), 0)
        patches = noise(patch_coord, 1.01, 2.0, 0.43, 0.09, 2)
        roller_coord = vm('MULTIPLY', coord, (65.0, 65.0, 7.0), 0)
        roller = noise(roller_coord, 1.0, 2.0, 0.52, 0.10, 2)
        patch_field = add(patches, mul(sub(roller, 0.5, 4), 0.055, 4), 4)
        patch_field = add(patch_field,
                          mul(sub(broken, 0.5, 4), 0.038, 4), 4)
        patch = ramp(patch_field, 0.591, 0.641, 5)
        patch = mul(patch, ramp(coarse, 0.27, 0.52, 5), 5)
        base = mix(mul(patch, 0.73, 6), base,
                   scaled(color, 0.925), 8)
    else:
        patch = 0.0

    rough = add(roughness, mul(sub(grain, 0.5, 5), 0.16, 5), 6)
    rough = add(rough, mul(sub(cloud, 0.5, 5), 0.14, 5), 6)
    rough = sub(rough, mul(damp, 0.102, 6), 7)

    metal = metallic
    height = add(mul(grain, 0.122, 5), mul(pits, 0.095, 5), 5)
    height = add(height, mul(broken, 0.078, 5), 6)

    # Dirt collects in lower returns, around joints and inside corners.
    dirt = add(mul(low, 0.27, 5), mul(bottom_film, 0.23, 5), 5)
    dirt = add(dirt, mul(corner, 0.32, 5), 5)
    dirt = add(dirt, mul(broad_edge, 0.105, 5), 5)
    dirt = add(dirt, mul(floor_zone, 0.15, 5), 5)
    dirt = mul(dirt, add(0.23, mul(broken, 1.12, 5), 5), 6)
    dirt = mul(dirt, age_factor, 6)

    if kind in {'liner', 'polymer', 'rim', 'ice'}:
        soil = (0.094, 0.115, 0.103)
    elif kind in {'channel', 'rubber'}:
        soil = (0.030, 0.038, 0.034)
    else:
        soil = (0.060, 0.050, 0.035)

    base = mix(dirt, base, soil, 9)

    # Shallow distortion between stiffeners is carried by the normal map.
    if kind in {'liner', 'paint', 'steel', 'beam', 'channel', 'polymer'}:
        hollow_u = parabolic(u, eu)
        hollow_v = parabolic(v, ev)
        hollow = mul(hollow_u, hollow_v, 5)
        hollow = mul(hollow, ramp(eu, 0.08, 0.42, 5), 5)
        hollow = mul(hollow, ramp(ev, 0.07, 0.32, 5), 5)

        pressure = add(0.70, mul(cloud, 0.49, 5), 5)
        hollow = mul(hollow, pressure, 6)
        amount = 0.65 if kind == 'liner' else 0.36
        height = sub(height, mul(hollow, amount, 6), 7)

    # Physical positions of the shelf joints and fasteners.
    if kind in {'steel', 'paint', 'buff', 'post', 'beam',
                'liner', 'channel', 'polymer', 'rim'}:

        bolt_y = nearest(y, -14.585, 0.75)
        bolt_range = mul(ramp(y, -14.78, -14.58, 4),
                         ramp(y, -12.13, -12.32, 4), 4)

        down_a = sub(-1.480, z, 4)
        down_b = sub(-2.090, z, 4)

        bolt_run_a = streak(bolt_y, down_a, 0.285, 0.019)
        bolt_run_b = streak(bolt_y, down_b, 0.345, 0.021)

        bolt_runs = mul(maximum(bolt_run_a, bolt_run_b, 7),
                        bolt_range, 7)
        bolt_runs = mul(bolt_runs, ramp(ax, 1.79, 1.53, 7), 7)

        attack = ramp(add(mul(coarse, 0.59, 5),
                          mul(broken, 0.41, 5), 5),
                      0.36, 0.62, 6)
        bolt_runs = mul(bolt_runs, add(0.18, mul(attack, 0.82, 6), 6), 7)

    # Galvanized rack, worn enamel and mixed-age welded repairs.
    if kind in {'steel', 'paint', 'buff', 'post', 'beam'}:

        corrosion_noise = add(mul(cloud, 0.52, 5),
                              mul(broken, 0.35, 5), 5)
        corrosion_noise = add(corrosion_noise, mul(pits, 0.13, 5), 5)

        if kind == 'post':
            # Rust begins below the cap and at the welded shelf joints.
            post_top = ramp(sub(-0.944, z, 5), 0.155, 0.008, 5)
            post_top = mul(post_top, ramp(z, -0.91, -0.96, 5), 5)

            post_a = mul(ramp(down_a, -0.005, 0.012, 5),
                         ramp(down_a, 0.175, 0.018, 5), 5)
            post_b = mul(ramp(down_b, -0.005, 0.012, 5),
                         ramp(down_b, 0.195, 0.018, 5), 5)

            source = maximum(post_top, maximum(post_a, post_b, 5), 5)
            source = maximum(source, ramp(z, -2.645, -2.828, 5), 5)
            source = mul(source, ramp(runoff_noise, 0.35, 0.64, 5), 6)
            edge_source = source
            weld_distance = minimum(absolute(down_a, 5),
                                    absolute(down_b, 5), 5)
            weld_distance = minimum(weld_distance,
                                    absolute(add(z, 2.793, 5), 5), 5)

        else:
            edge_source = maximum(edge, mul(corner, 0.88, 5), 5)
            edge_source = maximum(edge_source,
                                  mul(bottom_film, floor_zone, 5), 5)
            weld_distance = edge_distance

        if kind == 'beam':
            joint = absolute(bolt_y, 5)
            joint = mul(ramp(joint, 0.063, 0.012, 5), bolt_range, 5)
            edge_source = maximum(edge_source, mul(joint, 0.74, 5), 5)
            weld_distance = minimum(edge_distance,
                                    absolute(sub(absolute(bolt_y, 5),
                                                 0.055, 5), 5), 5)

        # Raised weld crown, broken toe and fine ripple.
        weld = ramp(weld_distance, 0.0066, 0.0013, 5)
        ripple_phase = mul(add(add(x, y, 4), z, 4), 925.0, 4)
        ripple = add(0.78, mul(op('SINE', ripple_phase, col=5),
                               0.19, 5), 5)
        weld = mul(weld, ripple, 6)
        weld = mul(weld, ramp(cloud, 0.21, 0.51, 5), 6)

        height = add(height, mul(weld, 0.53, 6), 7)
        base = mix(mul(weld, 0.23, 6), base,
                   (0.214, 0.234, 0.219), 10)

        edge_source = maximum(edge_source, mul(weld, 0.77, 6), 6)

        broken_paint = ramp(corrosion_noise, 0.416, 0.625, 6)
        broken_paint = mul(broken_paint, edge_source, 6)
        broken_paint = mul(broken_paint, age_factor, 6)
        broken_paint = sat(mul(broken_paint, wear, 7), 7)

        chip = ramp(broken_paint, 0.19, 0.78, 7)
        primer = ramp(broken_paint, 0.053, 0.48, 7)

        base = mix(mul(primer, 0.79, 7), base,
                   (0.195, 0.113, 0.058), 11)
        base = mix(chip, base, (0.222, 0.240, 0.232), 12)

        oxide_region = ramp(add(mul(coarse, 0.68, 5),
                                mul(cloud, 0.32, 5), 5),
                            0.41, 0.60, 6)
        oxide = mul(chip, oxide_region, 7)
        oxide = maximum(oxide, mul(bolt_runs, 0.54, 7), 7)

        if kind == 'post':
            oxide = maximum(oxide, mul(source, 0.56, 7), 7)

        oxide_color = mix(ramp(broken, 0.29, 0.67, 6),
                          (0.071, 0.023, 0.008),
                          (0.247, 0.076, 0.019), 8)
        base = mix(oxide, base, oxide_color, 13)

        vertical_stain = mul(ramp(runoff_noise, 0.46, 0.69, 6),
                             ramp(below_top, 0.235, 0.009, 6), 7)
        vertical_stain = mul(vertical_stain, oxide_region, 7)
        vertical_stain = mul(vertical_stain,
                             ramp(broken, 0.38, 0.67, 6), 7)

        rust_wash = maximum(mul(vertical_stain, 0.35, 7),
                            mul(bolt_runs, 0.53, 7), 7)
        base = mix(rust_wash, base, (0.226, 0.082, 0.025), 14)

        # Polishing is restricted to accessible edges and contact paths.
        hand_zone = mul(ramp(ax, 1.69, 1.47, 6),
                        ramp(z, -2.79, -2.43, 6), 6)
        hand_zone = mul(hand_zone, ramp(z, -0.88, -1.13, 6), 6)

        if kind == 'post':
            rubbed = mul(hand_zone, ramp(drag_noise, 0.38, 0.68, 6), 7)
        else:
            rubbed = mul(edge, ramp(scratch_noise, 0.40, 0.67, 6), 7)
            rubbed = mul(rubbed, maximum(hand_zone, floor_zone, 6), 7)

        rubbed = mul(rubbed, contact, 7)
        rubbed = mul(rubbed, inv(mul(oxide, 0.85, 7), 7), 7)

        base = mix(rubbed, base, (0.449, 0.489, 0.481), 15)
        metal = add(metallic, mul(chip, 0.75 - metallic, 7), 8)
        metal = mul(metal, inv(mul(oxide, 0.92, 7), 7), 8)
        metal = add(metal, mul(rubbed, sub(0.90, metal, 8), 8), 9)

        rough = add(rough, mul(oxide, 0.295, 7), 8)
        rough = sub(rough, mul(rubbed, 0.215, 7), 9)
        height = sub(height, mul(chip, 0.25, 7), 8)
        height = add(height, mul(oxide, 0.13, 7), 9)

    # White insulated cladding. Cam-lock joints, compressed seals,
    # shallow panel dishing and isolated rusty water from the fittings.
    if kind == 'liner':
        panel_pitch = 4.13 / 4.0
        panel_pos = nearest(y, -15.555, panel_pitch)
        panel_distance = absolute(panel_pos, 4)

        seam = ramp(panel_distance, 0.0054, 0.0010, 5)
        shoulder = ramp(panel_distance, 0.016, 0.003, 5)

        panel_mask = maximum(ramp(ax, 2.71, 2.82, 4),
                             ramp(z, -1.00, -0.935, 4), 4)

        seam = mul(seam, panel_mask, 5)
        shoulder = mul(shoulder, panel_mask, 5)

        panel_fraction = div(panel_distance, panel_pitch * 0.5, 5)
        panel_dish = mul(panel_fraction, sub(2.0, panel_fraction, 5), 5)
        panel_dish = mul(panel_dish, panel_mask, 5)
        panel_dish = mul(panel_dish,
                         add(0.67, mul(coarse, 0.47, 5), 5), 5)

        height = sub(height, mul(panel_dish, 0.87, 6), 7)
        height = sub(height, mul(seam, 0.73, 6), 7)
        height = add(height, mul(shoulder, 0.095, 6), 7)

        base = mix(mul(shoulder, 0.14, 6), base,
                   (0.289, 0.327, 0.311), 10)
        base = mix(mul(seam, 0.78, 6), base,
                   (0.063, 0.085, 0.081), 11)

        cam_vertical = streak(sub(y, -15.435, 5),
                              sub(-1.246, z, 5), 0.47, 0.032)
        cam_vertical = mul(cam_vertical, ramp(ax, 2.68, 2.82, 6), 7)

        joint_water = mul(ramp(panel_distance, 0.043, 0.003, 5),
                          ramp(runoff_noise, 0.39, 0.67, 5), 6)
        joint_water = mul(joint_water,
                          ramp(below_top, 0.79, 0.009, 5), 6)
        joint_water = mul(joint_water,
                          ramp(coarse, 0.29, 0.57, 5), 7)

        random_run = mul(ramp(runoff_noise, 0.565, 0.712, 5),
                         ramp(below_top, 0.61, 0.014, 5), 6)
        random_run = mul(random_run, ramp(cloud, 0.35, 0.63, 6), 7)

        base = mix(mul(joint_water, 0.39, 7), base,
                   (0.168, 0.175, 0.132), 12)
        base = mix(mul(random_run, 0.28, 7), base,
                   (0.214, 0.235, 0.203), 13)
        base = mix(mul(cam_vertical, 0.59, 7), base,
                   (0.289, 0.119, 0.042), 14)

        edge_rub = mul(edge, ramp(broken, 0.46, 0.66, 6), 7)
        edge_rub = mul(edge_rub, age_factor, 7)
        base = mix(mul(edge_rub, 0.56, 7), base,
                   (0.352, 0.383, 0.357), 15)
        height = sub(height, mul(edge_rub, 0.17, 7), 8)

    # Insulated fish boxes. Different polymer batches, aged corners,
    # compressed lid edges, drag scars and thaw marks below the grips.
    if kind in {'polymer', 'rim'}:
        tub_y = nearest(y, -14.96, 0.75)
        station_distance = absolute(tub_y, 4)

        front_corner = ramp(ax, 1.668, 1.548, 5)
        rear_corner = ramp(ax, 2.610, 2.730, 5)
        end_corner = ramp(station_distance, 0.245, 0.342, 5)
        corner_band = mul(maximum(front_corner, rear_corner, 5),
                          end_corner, 5)

        shoe_a = ramp(absolute(add(z, 2.600, 5), 5), 0.091, 0.024, 5)
        shoe_b = ramp(absolute(add(z, 1.990, 5), 5), 0.102, 0.024, 5)
        shoe = maximum(shoe_a, shoe_b, 5)

        lid_a = ramp(absolute(add(z, 2.080, 5), 5), 0.065, 0.009, 5)
        lid_b = ramp(absolute(add(z, 1.470, 5), 5), 0.065, 0.009, 5)
        lid = maximum(lid_a, lid_b, 5)

        corner_wear = maximum(corner_band, mul(shoe, 0.76, 5), 5)
        corner_wear = maximum(corner_wear, mul(lid, 0.45, 5), 5)

        aged = mul(age_factor, wear, 5)
        scuff_zone = mul(corner_wear, aged, 6)
        scuff_zone = mul(scuff_zone, ramp(cloud, 0.26, 0.60, 6), 6)

        stress = mul(scuff_zone, ramp(broken, 0.29, 0.66, 6), 6)
        whitening = mul(stress, ramp(pits, 0.30, 0.62, 6), 7)

        base = mix(mul(stress, 0.41, 7), base,
                   (0.192, 0.245, 0.237), 10)
        base = mix(mul(whitening, 0.73, 7), base,
                   (0.678, 0.714, 0.666), 11)

        horizontal_scar = mul(ramp(scratch_noise, 0.605, 0.696, 6),
                              ramp(cloud, 0.32, 0.60, 6), 6)
        upright_scar = mul(ramp(drag_noise, 0.637, 0.724, 6),
                           ramp(broken, 0.35, 0.63, 6), 6)

        scars = add(mul(horizontal_scar, 0.84, 6),
                    mul(upright_scar, 0.59, 6), 6)
        scars = mul(scars, add(0.16, mul(corner_wear, 1.15, 6), 6), 7)
        scars = sat(mul(scars, aged, 7), 7)

        base = mix(mul(scars, 0.69, 7), base,
                   (0.156, 0.186, 0.174), 12)
        height = sub(height, mul(scars, 0.45, 7), 8)
        height = add(height, mul(whitening, 0.14, 7), 8)

        # Water emerging from the ends of the moulded lifting cleat.
        grip_edge = sub(station_distance, 0.107, 5)
        grip_down_a = sub(-1.705, z, 5)
        grip_down_b = sub(-2.315, z, 5)
        grip_drip = maximum(streak(grip_edge, grip_down_a, 0.247, 0.022),
                            streak(grip_edge, grip_down_b, 0.281, 0.025), 7)
        grip_drip = mul(grip_drip, ramp(ax, 1.66, 1.55, 6), 7)

        thaw = mul(ramp(runoff_noise, 0.535, 0.709, 6),
                   ramp(below_top, 0.36, 0.011, 6), 7)
        thaw = mul(thaw, ramp(cloud, 0.29, 0.62, 6), 7)
        thaw = maximum(thaw, grip_drip, 7)

        base = mix(mul(thaw, 0.43, 7), base,
                   (0.135, 0.174, 0.166), 13)
        base = mix(mul(bolt_runs, 0.38, 7), base,
                   (0.254, 0.119, 0.048), 14)

        compressed = mul(maximum(lid, shoe, 6),
                         ramp(broken, 0.36, 0.64, 6), 7)
        compressed = mul(compressed, ramp(fine_runoff, 0.26, 0.64, 6), 7)
        base = mix(mul(compressed, 0.25, 7), base,
                   (0.117, 0.149, 0.135), 15)

        rough = add(rough, mul(stress, 0.135, 7), 8)
        rough = sub(rough, mul(thaw, 0.185, 7), 8)
        rough = sub(rough, mul(scars, 0.067, 7), 9)

    if kind in {'aluminium', 'channel', 'pipe', 'fan',
                'wire', 'fastener', 'fin'}:

        brushed = mul(ramp(scratch_noise, 0.602, 0.715, 5),
                      ramp(broken, 0.29, 0.61, 5), 6)

        if kind in {'aluminium', 'channel'}:
            contact_zone = maximum(ramp(ax, 1.84, 1.49, 5),
                                   floor_zone, 5)
            polished = mul(contact_zone, maximum(edge, brushed, 6), 6)
            polished = mul(polished, contact, 7)
        elif kind == 'fastener':
            polished = mul(edge, 0.42, 6)
        else:
            polished = mul(brushed, contact * 0.37, 6)

        tarnish = mul(ramp(cloud, 0.42, 0.68, 5),
                      ramp(broken, 0.33, 0.65, 5), 6)
        tarnish = mul(tarnish, age_factor, 6)

        base = mix(mul(tarnish, 0.29, 6), base,
                   (0.115, 0.152, 0.148), 10)
        base = mix(polished, base, (0.538, 0.582, 0.574), 11)

        rough = add(rough, mul(tarnish, 0.114, 6), 7)
        rough = sub(rough, mul(polished, 0.176, 6), 8)
        height = add(height, mul(scratch_noise, 0.078, 6), 7)

    if kind == 'fastener':
        # Recessed socket rendered in the material on the fastener cap.
        cu = sub(div(u, maximum(eu, 0.001, 3), 3), 0.5, 4)
        cv = sub(div(v, maximum(ev, 0.001, 3), 3), 0.5, 4)
        radius_sq = add(mul(cu, cu, 4), mul(cv, cv, 4), 5)

        socket = ramp(radius_sq, 0.069, 0.042, 6)
        ring = mul(ramp(radius_sq, 0.150, 0.124, 6),
                   ramp(radius_sq, 0.089, 0.115, 6), 6)

        base = mix(mul(socket, 0.83, 6), base,
                   (0.024, 0.032, 0.031), 12)
        base = mix(mul(ring, 0.46, 6), base,
                   (0.114, 0.065, 0.029), 13)
        height = sub(height, mul(socket, 0.62, 6), 7)
        height = sub(height, mul(ring, 0.18, 6), 7)

    if kind == 'fin':
        # Repeated aluminium foil is resolved in the baked normal map.
        phase = mul(y, TAU / 0.0146, 4)
        fold = op('SINE', phase, col=5)
        groove = ramp(fold, -0.19, 0.79, 6)
        crest = ramp(fold, -0.55, -0.94, 6)

        base = mix(mul(groove, 0.88, 6), base,
                   (0.019, 0.032, 0.036), 12)
        base = mix(mul(crest, 0.34, 6), base,
                   (0.449, 0.507, 0.508), 13)
        height = sub(height, mul(groove, 0.91, 6), 8)
        rough = add(rough, mul(groove, 0.14, 6), 8)

    if kind == 'channel':
        phase = mul(y, TAU / 0.043, 4)
        fold = op('SINE', phase, col=5)
        groove = ramp(fold, 0.15, 0.91, 6)
        silt = mul(groove, ramp(cloud, 0.28, 0.62, 6), 7)

        base = mix(mul(groove, 0.40, 6), base,
                   (0.095, 0.116, 0.112), 12)
        base = mix(mul(silt, 0.51, 7), base,
                   (0.048, 0.050, 0.037), 13)
        height = sub(height, mul(groove, 0.67, 6), 8)
        rough = sub(rough, mul(silt, 0.14, 7), 8)

    if kind == 'rubber':
        base = mix(mul(ramp(broken, 0.51, 0.72, 6), 0.23, 6),
                   base, (0.089, 0.105, 0.095), 10)
        height = add(height, mul(grain, 0.13, 6), 7)

    # Salt bloom concentrated around drying water margins and lower joints.
    if kind != 'rubber':
        salt_margin = maximum(mul(bottom_film, 0.92, 6),
                              mul(top_film, 0.36, 6), 6)
        salt_margin = maximum(salt_margin, mul(corner, 0.83, 6), 6)
        salt_margin = maximum(salt_margin, mul(floor_zone, 0.63, 6), 6)

        waterline = absolute(sub(runoff_noise, 0.545, 5), 5)
        waterline = ramp(waterline, 0.051, 0.011, 6)
        waterline = mul(waterline, ramp(cloud, 0.42, 0.65, 6), 6)
        salt_margin = maximum(salt_margin, mul(waterline, 0.62, 6), 6)

        salt_crystal = add(mul(broken, 0.51, 6),
                           mul(pits, 0.31, 6), 6)
        salt_crystal = add(salt_crystal, mul(grain, 0.18, 6), 6)

        salt = mul(ramp(salt_crystal, 0.471, 0.645, 6),
                   salt_margin, 7)
        salt = mul(salt, age_factor, 7)

        salt_amount = 0.47 if kind in {'channel', 'rim', 'ice'} else 0.33
        base = mix(mul(salt, salt_amount, 7), base,
                   (0.698, 0.735, 0.693), 16)
        height = add(height, mul(salt, 0.16, 7), 9)
        rough = add(rough, mul(salt, 0.13, 7), 9)
        metal = mul(metal, inv(mul(salt, 0.58, 7), 7), 9)

    # Hoarfrost, accumulated ice at seams, vertical thaw water and
    # crystalline deposits around the evaporator.
    if frost > 0.0:
        ice_cloud = add(mul(cloud, 0.42, 5),
                        mul(broken, 0.33, 5), 6)
        ice_cloud = add(ice_cloud, mul(pits, 0.17, 5), 6)
        ice_cloud = add(ice_cloud, mul(grain, 0.08, 5), 6)

        if kind in {'polymer', 'rim', 'liner'}:
            cold_zone = ramp(z, -2.57, -1.30, 5)
            ice_origin = maximum(top_film, mul(broad_edge, 0.72, 6), 6)
            ice_origin = maximum(ice_origin, mul(corner, 0.88, 6), 6)
            ice_origin = mul(ice_origin, add(0.30, mul(cold_zone, 0.74, 6), 6), 6)
            ice_cloud = add(ice_cloud, mul(ice_origin, 0.18, 6), 7)
            ice_mask = mul(ramp(ice_cloud, 0.48, 0.69, 7),
                           add(0.08, mul(ice_origin, 0.91, 7), 7), 7)
        elif kind == 'ice':
            ice_cloud = add(ice_cloud, mul(broken, 0.075, 6), 7)
            ice_mask = ramp(ice_cloud, 0.337, 0.625, 7)
        else:
            ice_cloud = add(ice_cloud, mul(broad_edge, 0.061, 6), 7)
            ice_mask = ramp(ice_cloud, 0.391, 0.654, 7)

        crystal = sat(mul(ice_mask, frost, 7), 7)
        thaw_water = mul(ramp(runoff_noise, 0.52, 0.702, 6),
                         ramp(fine_runoff, 0.37, 0.635, 6), 7)
        thaw_water = mul(thaw_water, ramp(cloud, 0.29, 0.62, 6), 7)

        ice_color = mix(ramp(pits, 0.28, 0.69, 6),
                        (0.501, 0.626, 0.650),
                        (0.837, 0.877, 0.862), 10)

        base = mix(crystal, base, ice_color, 17)
        base = mix(mul(thaw_water, min(0.49, frost * 0.53), 7),
                   base, (0.243, 0.337, 0.348), 18)

        ice_grain = mul(crystal, add(0.31, mul(grain, 0.91, 7), 7), 8)
        height = add(height, mul(ice_grain, 0.65, 8), 10)
        height = add(height, mul(thaw_water, 0.118, 8), 10)

        rough = add(rough, mul(crystal, 0.30, 8), 10)
        rough = sub(rough, mul(thaw_water, 0.16, 8), 10)
        metal = mul(metal, inv(mul(crystal, 0.97, 8), 8), 10)

    bump = node("ShaderNodeBump", 19)
    bump.inputs['Strength'].default_value = (
        0.61 if kind in {'fin', 'ice', 'channel'} else
        0.47 if kind in {'liner', 'steel', 'paint', 'beam', 'post'} else
        0.40
    )
    bump.inputs['Distance'].default_value = (
        0.0021 if kind in {'liner', 'channel', 'fin'} else
        0.00145 if kind in {'ice', 'post', 'beam', 'steel'} else
        0.00094
    )
    put(bump.inputs['Height'], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 20)
    put(bsdf.inputs['Base Color'], base)
    put(bsdf.inputs['Metallic'], sat(metal, 18))
    put(bsdf.inputs['Roughness'], minimum(maximum(rough, 0.115, 17),
                                          0.94, 18))
    put(bsdf.inputs['Normal'], bump.outputs['Normal'])

    output = node("ShaderNodeOutputMaterial", 21)
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    materials.append(mat)
    return len(materials) - 1


liner = make_material(
    "Hold | chalked insulated enamel",
    (0.602, 0.647, 0.607), 0.045, 0.441,
    'liner', 0.95, 0.31, 0.22
)

steel = make_material(
    "Hold | aged galvanized steel",
    (0.211, 0.252, 0.249), 0.63, 0.399,
    'steel', 1.12, 0.0, 0.57
)

post_steel = make_material(
    "Hold | worn tubular uprights",
    (0.229, 0.269, 0.264), 0.67, 0.381,
    'post', 1.14, 0.0, 0.86
)

buff = make_material(
    "Hold | old orange buff enamel",
    (0.401, 0.166, 0.042), 0.075, 0.464,
    'buff', 1.24, 0.0, 0.43
)

rack_paint = make_material(
    "Hold | faded blue grey rack enamel",
    (0.122, 0.185, 0.187), 0.095, 0.423,
    'paint', 1.18, 0.0, 0.75
)

beam_paint = make_material(
    "Hold | welded shelf rails",
    (0.169, 0.218, 0.214), 0.28, 0.399,
    'beam', 1.31, 0.0, 0.85
)

aluminium = make_material(
    "Hold | dulled marine aluminium",
    (0.338, 0.385, 0.379), 0.78, 0.36,
    'aluminium', 0.92, 0.0, 0.79
)

channel = make_material(
    "Hold | stained aluminium drainage extrusions",
    (0.256, 0.301, 0.293), 0.75, 0.421,
    'channel', 1.05, 0.0, 0.89
)

tote_light = make_material(
    "Hold | old ivory insulated tubs",
    (0.491, 0.539, 0.490), 0.0, 0.466,
    'polymer', 1.14, 0.46
)

tote_grey = make_material(
    "Hold | oxidized sea grey tubs",
    (0.268, 0.357, 0.347), 0.0, 0.491,
    'polymer', 1.18, 0.43
)

tote_blue = make_material(
    "Hold | worn slate blue tubs",
    (0.147, 0.257, 0.282), 0.0, 0.456,
    'polymer', 1.12, 0.39
)

tote_cream = make_material(
    "Hold | yellowed early production tubs",
    (0.434, 0.451, 0.384), 0.0, 0.502,
    'polymer', 1.35, 0.42
)

tote_replacement = make_material(
    "Hold | replacement insulated tubs",
    (0.516, 0.595, 0.573), 0.0, 0.418,
    'polymer', 0.68, 0.40
)

tote_rim = make_material(
    "Hold | scuffed moulded polyethylene",
    (0.316, 0.393, 0.373), 0.0, 0.436,
    'rim', 1.35, 0.53
)

rubber = make_material(
    "Hold | compressed gasket rubber",
    (0.018, 0.026, 0.027), 0.0, 0.606,
    'rubber'
)

dark = make_material(
    "Hold | protected coil interior",
    (0.019, 0.032, 0.035), 0.37, 0.50,
    'fan', 0.65, 0.08
)

fins = make_material(
    "Hold | wet evaporator fin pack",
    (0.209, 0.279, 0.292), 0.69, 0.393,
    'fin', 0.86, 0.46
)

fan_metal = make_material(
    "Hold | cold fan shrouds",
    (0.300, 0.365, 0.369), 0.74, 0.373,
    'fan', 0.89, 0.32
)

blade_metal = make_material(
    "Hold | oxidized impeller blades",
    (0.085, 0.137, 0.142), 0.62, 0.396,
    'fan', 0.84, 0.16
)

wire = make_material(
    "Hold | stainless guard wire",
    (0.393, 0.448, 0.444), 0.84, 0.299,
    'wire', 0.78, 0.22, 0.38
)

ice_pipe = make_material(
    "Hold | heavy suction line hoarfrost",
    (0.307, 0.408, 0.421), 0.49, 0.382,
    'ice', 0.96, 1.31
)

return_pipe = make_material(
    "Hold | chilled liquid return",
    (0.185, 0.273, 0.272), 0.72, 0.329,
    'pipe', 0.92, 0.66, 0.15
)

copper = make_material(
    "Hold | tarnished copper return bends",
    (0.251, 0.115, 0.055), 0.72, 0.404,
    'pipe', 0.94, 0.42
)

bolt = make_material(
    "Hold | darkened fasteners and cam sockets",
    (0.292, 0.321, 0.307), 0.81, 0.363,
    'fastener', 1.05, 0.0, 0.45
)


# ---------------------------------------------------------------------------
# Closed component construction
# ---------------------------------------------------------------------------

def new_part(age=None):
    global part_age, part_seed
    part_age = random.uniform(0.34, 0.99) if age is None else age
    part_seed = random.uniform(0.025, 0.975)


def plane_point(axis, level, a, b):
    if axis == 0:
        return (level, a, b)
    if axis == 1:
        return (a, level, b)
    return (a, b, level)


def area2(poly):
    return sum(
        poly[i][0] * poly[(i + 1) % len(poly)][1]
        - poly[(i + 1) % len(poly)][0] * poly[i][1]
        for i in range(len(poly))
    )


def component(points, polygons, detail=0.5, age=None,
              custom_normals=None):

    new_part(age)

    pts = [Vector((bank * p[0], p[1], p[2])) for p in points]
    start = len(vertices)

    vertices.extend(tuple(p) for p in pts)

    mins = [min(p[k] for p in pts) for k in range(3)]
    maxs = [max(p[k] for p in pts) for k in range(3)]

    # Signed volume is measured around a local reference point to retain
    # precision on the small fittings in ship coordinates.
    reference = pts[0]
    volume6 = 0.0

    for ids, material, smooth in polygons:
        p0 = pts[ids[0]] - reference
        for k in range(1, len(ids) - 1):
            p1 = pts[ids[k]] - reference
            p2 = pts[ids[k + 1]] - reference
            volume6 += p0.dot(p1.cross(p2))

    if abs(volume6) < 1.0e-13:
        raise RuntimeError("Zero-volume cold hold component")

    reverse = volume6 < 0.0

    for ids, material, smooth in polygons:
        indices = list(ids)

        if reverse:
            indices.reverse()

        fp = [pts[i] for i in indices]
        normal = Vector((0.0, 0.0, 0.0))
        origin = fp[0]

        for k in range(1, len(fp) - 1):
            normal += (fp[k] - origin).cross(fp[k + 1] - origin)

        if normal.length_squared < 1.0e-19:
            raise RuntimeError("Degenerate cold hold face")

        normal.normalize()

        dominant = max(range(3), key=lambda k: abs(normal[k]))

        if dominant == 0:
            ua, va = 1, 2
        elif dominant == 1:
            ua, va = 0, 2
        else:
            ua, va = 0, 1

        width = maxs[ua] - mins[ua]
        height = maxs[va] - mins[va]
        upright = dominant != 2 and maxs[2] - mins[2] > 0.018

        for vi in indices:
            p = pts[vi]

            corner_local.extend((
                max(0.0, p[ua] - mins[ua]),
                max(0.0, p[va] - mins[va]),
                maxs[2] - p.z if upright else 0.80
            ))

            corner_extent.extend((
                width, height,
                p.z - mins[2] if upright else 0.80
            ))

            if smooth and custom_normals is not None:
                cn = custom_normals[vi]
                if cn is not None:
                    n = Vector((bank * cn[0], cn[1], cn[2])).normalized()
                    corner_normals.append(tuple(n))
                else:
                    corner_normals.append((0.0, 0.0, 0.0))
            else:
                corner_normals.append((0.0, 0.0, 0.0))

        center = sum(fp, Vector((0.0, 0.0, 0.0))) / len(fp)
        facing = normal.x * bank
        weight = detail

        if facing > 0.82 and abs(center.x) > 2.66:
            weight = min(weight, 0.20)
        elif normal.z < -0.88 and center.z < -2.55:
            weight = min(weight, 0.18)
        elif facing < -0.68 and abs(center.x) < 1.68:
            weight = 1.0
        elif abs(normal.y) > 0.79 and (
                center.y < -15.20 or center.y > -11.68):
            weight = max(weight, 0.85)
        elif abs(center.x) > 2.82:
            weight = min(weight, 0.28)
        elif normal.z > 0.86 and center.z > -0.98:
            weight = min(weight, 0.30)
        elif abs(center.x) > 2.55 and facing > 0.50:
            weight = min(weight, 0.32)

        faces.append(tuple(start + i for i in indices))
        face_materials.append(material)
        face_details.append(float(weight))
        face_smoothing.append(bool(smooth))
        face_age.append(float(part_age))
        face_seed.append(float(part_seed))


def loft(axis, sections, material, detail=0.5,
         sides=None, caps=None, smooth=False,
         smooth_bands=None, band_materials=None,
         age=None, normals=None):

    n = len(sections[0][1])
    points = []
    polygons = []

    for level, poly in sections:
        assert len(poly) == n
        points.extend(plane_point(axis, level, a, b) for a, b in poly)

    ca, cb = caps if caps is not None else (material, material)

    polygons.append((list(reversed(range(n))), ca, False))

    for k in range(len(sections) - 1):
        for i in range(n):
            j = (i + 1) % n
            a = k * n
            b = a + n

            mat = sides.get(i, material) if sides else material
            if band_materials:
                mat = band_materials.get(k, mat)

            sm = smooth if smooth_bands is None else k in smooth_bands

            polygons.append((
                [a + i, a + j, b + j, b + i], mat, sm
            ))

    last = (len(sections) - 1) * n
    polygons.append((list(range(last, last + n)), cb, False))

    component(points, polygons, detail, age, normals)


def prism(axis, lo, hi, poly, material, detail=0.5,
          sides=None, caps=None, age=None):
    assert hi > lo
    loft(axis, [(lo, poly), (hi, poly)], material, detail,
         sides=sides, caps=caps, age=age)


def box(x0, x1, y0, y1, z0, z1, material, detail=0.5,
        sides=None, caps=None, age=None):
    assert x1 > x0 and y1 > y0 and z1 > z0
    poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    prism(2, z0, z1, poly, material, detail,
          sides=sides, caps=caps, age=age)


def circle(a, b, radius, n, phase=0.0):
    return [
        (a + radius * math.cos(phase + TAU * i / n),
         b + radius * math.sin(phase + TAU * i / n))
        for i in range(n)
    ]


def cylinder(axis, lo, hi, a, b, radius, material,
             n=8, detail=0.5, smooth=True, phase=0.0,
             caps=None, age=None):

    poly = circle(a, b, radius, n, phase)
    loft(axis, [(lo, poly), (hi, poly)], material, detail,
         smooth=smooth, caps=caps, age=age)


def chamfer_rect(cx, cy, hx, hy, cut):
    return [
        (cx - hx + cut, cy - hy),
        (cx + hx - cut, cy - hy),
        (cx + hx, cy - hy + cut),
        (cx + hx, cy + hy - cut),
        (cx + hx - cut, cy + hy),
        (cx - hx + cut, cy + hy),
        (cx - hx, cy + hy - cut),
        (cx - hx, cy - hy + cut)
    ]


def rounded_rect(cx, cy, hx, hy, radius):
    pts = []
    normals = []

    for px, py, start in (
        (cx + hx - radius, cy + hy - radius, 0.0),
        (cx - hx + radius, cy + hy - radius, PI * 0.5),
        (cx - hx + radius, cy - hy + radius, PI),
        (cx + hx - radius, cy - hy + radius, PI * 1.5)
    ):
        for k in range(3):
            t = start + k * PI * 0.25
            c, s = math.cos(t), math.sin(t)
            pts.append((px + radius * c, py + radius * s))
            normals.append((c, s, 0.0))

    return pts, normals


def guard_ring(y, z, radius, width, n, material, detail=0.78):
    # A closed wire section with a rounded visual normal and three
    # physical sides. The rear of each ring embeds in the guard spokes.
    points = []
    normals = []
    polygons = []

    profile = (
        (2.590, radius - width * 0.56, 0.50, -0.8660254),
        (2.575, radius, -1.0, 0.0),
        (2.590, radius + width * 0.56, 0.50, 0.8660254)
    )

    for px, r, nx, nr in profile:
        for i in range(n):
            angle = TAU * i / n
            c, s = math.cos(angle), math.sin(angle)
            points.append((px, y + r * c, z + r * s))
            normals.append((nx, nr * c, nr * s))

    for k in range(3):
        a = k * n
        b = ((k + 1) % 3) * n
        for i in range(n):
            j = (i + 1) % n
            polygons.append((
                [a + i, a + j, b + j, b + i], material, True
            ))

    component(points, polygons, detail,
              random.uniform(0.36, 0.79), normals)


def bent_pipe(points, radius, material, n=8, detail=0.5,
              age=None):
    path = [Vector(p) for p in points]
    tangents = []

    for i, p in enumerate(path):
        if i == 0:
            tangent = (path[1] - p).normalized()
        elif i == len(path) - 1:
            tangent = (p - path[i - 1]).normalized()
        else:
            before = (p - path[i - 1]).normalized()
            after = (path[i + 1] - p).normalized()
            tangent = (before + after).normalized()

        tangents.append(tangent)

    t0 = tangents[0]
    seed = Vector((1.0, 0.0, 0.0))

    if abs(t0.dot(seed)) > 0.89:
        seed = Vector((0.0, 1.0, 0.0))

    u = (seed - t0 * seed.dot(t0)).normalized()

    verts = []
    normals = []
    polygons = []

    previous = t0

    for p, tangent in zip(path, tangents):
        rotation = previous.rotation_difference(tangent)
        u = rotation @ u
        u = (u - tangent * u.dot(tangent)).normalized()
        v = tangent.cross(u).normalized()

        for i in range(n):
            a = TAU * i / n
            radial = u * math.cos(a) + v * math.sin(a)
            verts.append(tuple(p + radial * radius))
            normals.append(tuple(radial))

        previous = tangent

    polygons.append((list(reversed(range(n))), material, False))

    for k in range(len(path) - 1):
        a = k * n
        b = a + n

        for i in range(n):
            j = (i + 1) % n
            polygons.append((
                [a + i, a + j, b + j, b + i], material, True
            ))

    last = (len(path) - 1) * n
    polygons.append((list(range(last, last + n)), material, False))

    component(verts, polygons, detail, age, normals)


def elbow(path, corner, incoming, outgoing, radius, segments=3):
    c = Vector(corner)
    d0 = Vector(incoming).normalized()
    d1 = Vector(outgoing).normalized()

    center = c - d0 * radius + d1 * radius

    for i in range(segments + 1):
        a = PI * 0.5 * i / segments
        p = center + radius * (
            -d1 * math.cos(a) + d0 * math.sin(a)
        )
        path.append(tuple(p))


# ---------------------------------------------------------------------------
# Original vessel stations
# ---------------------------------------------------------------------------

tub_stations = [-11.96, -12.71, -13.46, -14.21, -14.96]
bearer_stations = [-12.335, -13.085, -13.835, -14.585]
post_stations = [-15.38, -11.55]
fan_stations = [-12.20, -13.20, -14.20]
tier_centers = [-2.36, -1.75]

y_front = -15.555
y_back = -11.425

panel_breaks = [
    y_front + (y_back - y_front) * i / 4.0
    for i in range(5)
]


# ---------------------------------------------------------------------------
# Insulated linings and curtain rail
# ---------------------------------------------------------------------------

def build_linings():

    # Continuous sealed liner with folded end returns. The individual
    # panel joints and seals are resolved by the cladding material.
    wall_profile = [
        (2.844, y_front),
        (2.955, y_front),
        (2.955, y_back),
        (2.844, y_back),
        (2.830, y_back - 0.014),
        (2.830, y_front + 0.014)
    ]

    prism(2, -2.850, -0.878, wall_profile, liner, 0.30,
          age=random.uniform(0.74, 0.97))

    # One closed insulated canopy with the original cooler recess.
    canopy = [
        (1.560, y_front),
        (2.846, y_front),
        (2.846, -14.694),
        (2.570, -14.694),
        (2.570, -11.706),
        (2.846, -11.706),
        (2.846, y_back),
        (1.560, y_back)
    ]

    prism(2, -0.950, -0.870, canopy, liner, 0.50,
          age=random.uniform(0.62, 0.90))

    # Folded aluminium aisle edge with two real bevels.
    cap_profile = [
        (1.485, -0.934),
        (1.501, -0.951),
        (1.571, -0.951),
        (1.571, -0.869),
        (1.499, -0.869),
        (1.485, -0.884)
    ]

    prism(1, y_front, y_back, cap_profile,
          aluminium, 1.0, age=random.uniform(0.67, 0.98))

    for y in panel_breaks[1:-1]:
        cylinder(2, -0.881, -0.864,
                 1.754, y + 0.046, 0.023,
                 bolt, 8, 0.85, False, PI / 8.0,
                 age=random.uniform(0.53, 0.98))

    cylinder(0, 2.818, 2.844, -15.435, -1.246,
             0.025, bolt, 8, 0.65, False, PI / 8.0,
             age=0.94)

    # The suspension channel has an open slot and solid folded lips.
    track_profile = [
        (1.494, -0.968),
        (1.508, -0.968),
        (1.508, -0.952),
        (1.542, -0.952),
        (1.542, -0.968),
        (1.556, -0.968),
        (1.556, -0.939),
        (1.494, -0.939)
    ]

    prism(1, -15.502, -11.482, track_profile,
          steel, 0.91, sides={2: rubber}, age=0.81)

    for i in range(10):
        y = -15.332 + i * 0.407 + random.uniform(-0.005, 0.005)

        box(1.505, 1.546, y - 0.027, y + 0.027,
            -0.977, -0.946, aluminium, 0.85,
            age=random.uniform(0.31, 0.98))


# ---------------------------------------------------------------------------
# Deck channels, load bearers, uprights and shelf structure
# ---------------------------------------------------------------------------

def build_rack():

    for y in tub_stations:
        deck_profile = [
            (1.485, -2.701),
            (1.499, -2.715),
            (2.795, -2.715),
            (2.795, -2.628),
            (1.500, -2.628),
            (1.485, -2.643)
        ]

        prism(1, y - 0.365, y + 0.365,
              deck_profile, aluminium, 0.78,
              sides={3: channel},
              age=random.uniform(0.67, 0.97))

    # Continuous structural channels beneath the five deck plates.
    for x in (1.550, 2.732):
        a = x - 0.053
        b = x + 0.053

        extrusion = [
            (a, -2.845),
            (b, -2.845),
            (b, -2.828),
            (a + 0.022, -2.828),
            (a + 0.022, -2.722),
            (b, -2.722),
            (b, -2.704),
            (a, -2.704)
        ]

        prism(1, -15.326, -11.594, extrusion,
              channel, 0.74, age=random.uniform(0.76, 0.98))

    for x0, x1 in ((1.483, 1.535), (2.732, 2.792)):
        box(x0, x1, -15.347, -11.574,
            -2.746, -2.678, rack_paint, 0.80,
            age=random.uniform(0.77, 0.99))

    for y in (-15.318, -11.607):
        box(1.426, 2.795, y - 0.038, y + 0.038,
            -2.841, -2.703, steel, 0.76, age=0.89)

    for x in (1.43, 2.78):
        for y in post_stations:
            near_aisle = x < 2.0
            sides = 12 if near_aisle else 10
            age = random.uniform(0.59, 0.97)

            cylinder(2, -2.826, -0.905, x, y, 0.040,
                     post_steel, sides,
                     1.0 if near_aisle else 0.50,
                     True, 0.0, age=age)

            if near_aisle:
                foot_x0, foot_x1 = 1.406, 1.534
                cap_x0, cap_x1 = 1.408, 1.535
            else:
                foot_x0, foot_x1 = 2.718, 2.839
                cap_x0, cap_x1 = 2.720, 2.843

            box(foot_x0, foot_x1, y - 0.047, y + 0.047,
                -2.850, -2.793, rack_paint, 0.91,
                age=min(1.0, age + 0.14))

            box(cap_x0, cap_x1, y - 0.045, y + 0.045,
                -0.954, -0.894, buff, 0.84, age=age)

    for z in (-2.09, -1.48):
        beam_profile = [
            (1.516, z - 0.018),
            (1.528, z - 0.030),
            (1.584, z - 0.030),
            (1.584, z + 0.030),
            (1.528, z + 0.030),
            (1.516, z + 0.018)
        ]

        prism(1, -15.347, -11.575, beam_profile,
              beam_paint, 1.0, age=random.uniform(0.68, 0.98))

        box(2.710, 2.770, -15.348, -11.574,
            z - 0.0305, z + 0.0305, steel, 0.42,
            age=random.uniform(0.65, 0.95))

        for y in bearer_stations:
            box(1.537, 2.758, y - 0.055, y + 0.055,
                z - 0.029, z + 0.029, buff, 0.67,
                age=random.uniform(0.53, 0.98))

            cylinder(0, 1.505, 1.535, y, z,
                     0.0145, bolt, 6, 1.0, False,
                     random.uniform(0.0, PI / 3.0),
                     age=random.uniform(0.37, 1.0))

        for y in (-15.317, -11.603):
            box(1.426, 2.805, y - 0.037, y + 0.037,
                z - 0.031, z + 0.031, rack_paint, 0.86,
                age=random.uniform(0.66, 0.94))

        # Welded knees physically overlap the round posts and end beams.
        knee = [
            (1.432, z - 0.160),
            (1.432, z - 0.008),
            (1.613, z - 0.008)
        ]

        prism(1, -15.360, -15.336, knee, steel, 0.90,
              age=random.uniform(0.68, 0.98))

        prism(1, -11.587, -11.563, knee, steel, 0.90,
              age=random.uniform(0.68, 0.98))


# ---------------------------------------------------------------------------
# Insulated fish boxes
# ---------------------------------------------------------------------------

def build_bin(y, z, body_material, age, tier):

    # The upper tier has a deeper stacking shoe so it bears on the
    # lower lid. All surfaces remain inside the original fitting tolerance.
    bottom = z - (0.299 if tier == 1 else 0.272)

    dimensions = [
        (bottom,         0.583, 0.334, 0.074),
        (bottom + 0.016, 0.598, 0.346, 0.078),
        (z - 0.210,      0.597, 0.345, 0.080),
        (z + 0.257,      0.595, 0.345, 0.081)
    ]

    sections = []
    normals = []

    for level, hx, hy, radius in dimensions:
        poly, radial = rounded_rect(2.14, y, hx, hy, radius)
        sections.append((level, poly))
        normals.extend(radial)

    # Continuous moulded shell with an integral rounded bottom shoe.
    # Explicit radial normals retain flat broad walls and smooth corners.
    loft(2, sections, body_material, 0.91,
         caps=(tote_rim, body_material),
         smooth_bands={1, 2},
         band_materials={0: tote_rim, 1: tote_rim},
         age=age, normals=normals)

    lid_poly = chamfer_rect(2.14, y, 0.618, 0.360, 0.051)

    prism(2, z + 0.249, z + 0.312,
          lid_poly, body_material, 0.94,
          sides={0: tote_rim, 2: tote_rim,
                 4: tote_rim, 6: tote_rim},
          age=min(1.0, age + random.uniform(-0.05, 0.09)))

    # Moulded end lifting rails remain embedded in the tub wall.
    for direction in (-1, 1):
        hy = y + direction * 0.350
        box(1.855, 2.425, hy - 0.020, hy + 0.020,
            z + 0.140, z + 0.200,
            tote_rim, 0.76, age=age)

    # The stepped grip is functional geometry. Its broad neighbouring
    # wall is left clean for the game's separate decal system.
    grip_profile = [
        (1.566, z - 0.046),
        (1.535, z - 0.046),
        (1.535, z + 0.041),
        (1.516, z + 0.051),
        (1.516, z + 0.089),
        (1.532, z + 0.105),
        (1.566, z + 0.105)
    ]

    prism(1, y - 0.120, y + 0.120, grip_profile,
          tote_rim, 1.0,
          sides={2: rubber, 3: body_material},
          age=min(1.0, age + 0.08))


def build_bins():

    # A working inventory of several production batches, with some
    # replacements and a few heavily worn original boxes.
    inventory = [
        (tote_light,       0.72),
        (tote_grey,        0.87),
        (tote_blue,        0.76),
        (tote_light,       0.92),
        (tote_cream,       0.98),
        (tote_grey,        0.61),
        (tote_light,       0.79),
        (tote_replacement, 0.30),
        (tote_blue,        0.91),
        (tote_light,       0.56)
    ]

    random.shuffle(inventory)

    for tier, z in enumerate(tier_centers):
        for i, y in enumerate(tub_stations):
            material, age = inventory[tier * 5 + i]

            if i == 4 and tier == 0:
                material = tote_grey if bank == 1 else tote_light
            elif i == 4 and tier == 1:
                material = tote_light if bank == 1 else tote_blue

            age = min(1.0, max(0.21, age + random.uniform(-0.075, 0.075)))
            build_bin(y, z, material, age, tier)


# ---------------------------------------------------------------------------
# Evaporator fan and protective guard
# ---------------------------------------------------------------------------

def fan_blade(y, z, angle, age):

    outline = [
        (0.028, -0.015),
        (0.133, -0.025),
        (0.181,  0.018),
        (0.146,  0.099),
        (0.031,  0.021)
    ]

    c, s = math.cos(angle), math.sin(angle)
    points = []
    polygons = []

    for thickness in (0.0, 0.007):
        for r, t in outline:
            py = y + r * c - t * s
            pz = z + r * s + t * c
            px = 2.609 + 0.098 * t + thickness
            points.append((px, py, pz))

    polygons.append(([4, 3, 2, 1, 0], blade_metal, False))
    polygons.append(([5, 6, 7, 8, 9], blade_metal, False))

    for i in range(5):
        j = (i + 1) % 5
        polygons.append(([i, j, 5 + j, 5 + i], blade_metal, False))

    component(points, polygons, 0.66, age)


def fan_guard_spoke(y, z, angle, index, age):
    c, s = math.cos(angle), math.sin(angle)
    length = 0.244
    w = 0.0052

    poly = []

    for a, b in ((-length, -w), (length, -w),
                 (length, w), (-length, w)):
        poly.append((y + a * c - b * s,
                     z + a * s + b * c))

    x = 2.582 + index * 0.0011

    prism(0, x, 2.603 - index * 0.00065,
          poly, wire, 0.80, age=age)


def build_fan(y):
    z = -1.08
    n = 24
    age = random.uniform(0.51, 0.91)

    # Recessed shroud. The inner well, front flange and outer barrel
    # form one continuous closed solid.
    sections = [
        (2.632, circle(y, z, 0.194, n)),
        (2.599, circle(y, z, 0.194, n)),
        (2.599, circle(y, z, 0.258, n)),
        (2.728, circle(y, z, 0.258, n))
    ]

    loft(0, sections, fan_metal, 0.74,
         caps=(dark, fan_metal),
         smooth_bands={0, 2},
         band_materials={0: dark, 1: fan_metal, 2: fan_metal},
         age=age)

    phase = random.uniform(0.0, TAU)

    for i in range(5):
        fan_blade(y, z, phase + TAU * i / 5.0, age)

    cylinder(0, 2.572, 2.647, y, z, 0.052,
             fan_metal, 10, 0.82, True, PI / 10.0,
             caps=(steel, dark), age=age)

    guard_angle = 0.16 + random.uniform(-0.034, 0.034)

    for i in range(3):
        fan_guard_spoke(y, z, PI * i / 3.0 + guard_angle, i, age)

    for radius, segments, width in (
        (0.171, 20, 0.0090),
        (0.119, 16, 0.0085),
        (0.074, 12, 0.0080)
    ):
        guard_ring(y, z, radius, width, segments, wire, 0.80)


def build_evaporator():

    box(2.650, 2.880, -14.700, -11.700,
        -1.405, -0.807, liner, 0.34, age=0.81)

    box(2.628, 2.663, -14.680, -11.720,
        -1.354, -0.822, fins, 0.79,
        age=random.uniform(0.66, 0.91))

    header_profile = [
        (2.563, -0.882),
        (2.587, -0.882),
        (2.587, -0.818),
        (2.883, -0.818),
        (2.883, -0.792),
        (2.563, -0.792)
    ]

    prism(1, -14.708, -11.692,
          header_profile, liner, 0.40, age=0.73)

    # The trough overlaps the casing and the exposed fin pack.
    box(2.592, 2.883, -14.713, -11.687,
        -1.407, -1.348, aluminium, 0.70, age=0.96)

    for y in (-14.686, -11.714):
        box(2.612, 2.884, y - 0.026, y + 0.026,
            -1.390, -0.813, liner, 0.58,
            age=random.uniform(0.59, 0.89))

    # Structural separators interrupt the finer folded foil texture.
    for center in (-14.559, -13.700, -12.700, -11.841):
        for offset in (-0.068, 0.0, 0.068):
            y = center + offset
            box(2.613, 2.647, y - 0.006, y + 0.006,
                -1.351, -0.829, fan_metal, 0.65,
                age=random.uniform(0.54, 0.94))

    for y in fan_stations:
        build_fan(y)

    for z in (-1.106, -1.207, -1.308):
        x = 2.794
        y0 = -14.669
        y1 = -14.759
        r = 0.033

        points = [(x, y0, z + r)]

        for k in range(5):
            a = PI * k / 4.0
            points.append((
                x,
                y1 - r * math.sin(a),
                z + r * math.cos(a)
            ))

        points.append((x, y0, z - r))

        bent_pipe(points, 0.0105, copper, 6, 0.68,
                  age=random.uniform(0.68, 0.96))


# ---------------------------------------------------------------------------
# Frosted refrigerant pipes and attachment hardware
# ---------------------------------------------------------------------------

def build_services():

    X = (1.0, 0.0, 0.0)
    Y = (0.0, 1.0, 0.0)
    NY = (0.0, -1.0, 0.0)
    NZ = (0.0, 0.0, -1.0)

    # Suction line with formed elbows returning into the cooler cheek.
    x = 2.365
    z = -1.051

    path = [(x, -11.515, -0.928)]

    elbow(path, (x, -11.515, z), NZ, NY, 0.080)
    elbow(path, (x, -15.005, z), NY, X, 0.110)
    elbow(path, (2.719, -15.005, z), X, Y, 0.110)

    path.append((2.719, -14.668, z))

    bent_pipe(path, 0.046, ice_pipe, 8, 0.83,
              age=random.uniform(0.66, 0.96))

    # Liquid line with a lower service offset.
    x2 = 2.122
    z2 = -1.032
    z3 = -1.277

    path = [(x2, -11.515, -0.929)]

    elbow(path, (x2, -11.515, z2), NZ, NY, 0.066)
    elbow(path, (x2, -14.880, z2), NY, NZ, 0.061, 2)
    elbow(path, (x2, -14.880, z3), NZ, NY, 0.061, 2)
    elbow(path, (x2, -15.178, z3), NY, X, 0.090)
    elbow(path, (2.703, -15.178, z3), X, Y, 0.090)

    path.append((2.703, -14.667, z3))

    bent_pipe(path, 0.025, return_pipe, 7, 0.82,
              age=random.uniform(0.59, 0.94))

    # Captive collars and hangers physically connect both lines to the
    # underside of the insulated canopy.
    for y in (-12.034, -13.393, -14.513):
        age = random.uniform(0.61, 0.97)

        cylinder(1, y - 0.024, y + 0.024,
                 2.365, -1.051, 0.055,
                 aluminium, 8, 0.76, True, PI / 8.0, age=age)

        cylinder(1, y - 0.021, y + 0.021,
                 2.122, -1.032, 0.034,
                 steel, 6, 0.76, True, PI / 6.0, age=age)

        box(2.101, 2.395, y - 0.018, y + 0.018,
            -1.012, -0.936, steel, 0.65, age=age)

    cylinder(2, -0.982, -0.938, 2.365, -11.515,
             0.061, aluminium, 8, 0.61, False, PI / 8.0,
             age=0.81)

    cylinder(2, -0.971, -0.938, 2.122, -11.515,
             0.039, steel, 6, 0.61, False, PI / 6.0,
             age=0.91)

    cylinder(1, -14.747, -14.682, 2.719, -1.051,
             0.059, steel, 8, 0.74, False, PI / 8.0,
             age=0.86)

    cylinder(1, -14.740, -14.683, 2.703, -1.277,
             0.037, copper, 6, 0.74, False, PI / 6.0,
             age=0.90)


# ---------------------------------------------------------------------------
# Assemble the original port and starboard banks
# ---------------------------------------------------------------------------

for bank_side in (1, -1):
    bank = bank_side

    build_linings()
    build_rack()
    build_bins()
    build_evaporator()
    build_services()


# ---------------------------------------------------------------------------
# Validate the closed solids, fitting envelope and triangle budget
# ---------------------------------------------------------------------------

triangle_count = sum(len(poly) - 2 for poly in faces)

assert triangle_count <= 12000, (
    "Cold hold triangle budget exceeded: %d" % triangle_count
)

assert len(face_materials) == len(faces)
assert len(face_details) == len(faces)
assert len(face_smoothing) == len(faces)
assert len(face_age) == len(faces)
assert len(face_seed) == len(faces)

loop_count = sum(len(poly) for poly in faces)

assert len(corner_local) == loop_count * 3
assert len(corner_extent) == loop_count * 3
assert len(corner_normals) == loop_count

# The original closest upright surface is 1.39 m from the centreline.
assert all(abs(v[0]) >= 1.38999 for v in vertices)
assert min(v[2] for v in vertices) >= -2.85001
assert min(v[1] for v in vertices) >= -15.55501
assert max(v[1] for v in vertices) <= -11.42499

edge_balance = {}
edge_uses = {}

for poly in faces:
    assert len(set(poly)) == len(poly)

    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        key = (a, b) if a < b else (b, a)

        edge_balance[key] = edge_balance.get(key, 0) + (
            1 if a < b else -1
        )
        edge_uses[key] = edge_uses.get(key, 0) + 1

assert all(n == 2 for n in edge_uses.values()), (
    "An open or non-manifold cold hold component was detected"
)

assert all(n == 0 for n in edge_balance.values()), (
    "Inconsistent component winding was detected"
)


# ---------------------------------------------------------------------------
# Single final mesh with one shared texture allocation
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = face_smoothing[i]

detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attr.data.foreach_set("value", face_details)

age_attr = mesh.attributes.new(
    name="patina", type='FLOAT', domain='FACE'
)
age_attr.data.foreach_set("value", face_age)

seed_attr = mesh.attributes.new(
    name="weather_seed", type='FLOAT', domain='FACE'
)
seed_attr.data.foreach_set("value", face_seed)

local_attr = mesh.attributes.new(
    name="surface_local", type='FLOAT_VECTOR', domain='CORNER'
)
local_attr.data.foreach_set("vector", corner_local)

extent_attr = mesh.attributes.new(
    name="surface_extent", type='FLOAT_VECTOR', domain='CORNER'
)
extent_attr.data.foreach_set("vector", corner_extent)

mesh.update()

# Zero entries retain Blender's calculated split normals. Explicit
# entries round the moulded corners, guard wires and formed pipe bends.
mesh.normals_split_custom_set(corner_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangle_count
assert len(mesh.loop_triangles) <= 12000

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = triangle_count
obj["texture_resolution"] = 2048
obj["texture_sets"] = 1
obj["ship_space"] = True
obj["clear_aisle_width"] = 2.78

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((-2.7, -15.4, -2.3), (2.7, -10.4, -0.6), 1),    # cold hold
    ((-1.0, -19.7, -2.3), (1.0, -15.8, -0.6), 1),    # live wells
]
