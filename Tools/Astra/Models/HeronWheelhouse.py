import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(186061)

# BLUE HERON / wheelhouse
# Metres, vessel coordinates, bow toward -Y.
# All manufactured components are accumulated into one static mesh.

NAME = "HeronWheelhouse"
LIMIT = 30000
PI = math.pi
TAU = math.tau
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

FRONT_POSTS = (-2.16, -1.68, -0.73, 0.28, 1.38, 2.16)
SIDE_POSTS = (-16.00, -15.13, -14.28, -13.43, -12.60)
SIDE_GAPS = (
    (-15.940, -15.195),
    (-15.085, -14.345),
    (-14.235, -13.495),
    (-13.385, -12.665),
)
DOORWAYS = ((-1.900, -0.850), (-0.530, 0.530))
ROOF_POSTS = (-12.594, -13.399, -14.300, -15.202, -16.120)

materials = []


# ---------------------------------------------------------------------------
# Object-space material construction
# ---------------------------------------------------------------------------

def material(name, color, metallic, roughness, kind="paint", wear=1.0):
    mat = bpy.data.materials.new("Heron_" + name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(t):
        return nodes.new(t)

    def put(value, socket):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            links.new(value, socket)

    def op(operation, a, b=None):
        n = node("ShaderNodeMath")
        n.operation = operation
        put(a, n.inputs[0])
        if b is not None:
            put(b, n.inputs[1])
        return n.outputs[0]

    def add(a, b):
        return op('ADD', a, b)

    def sub(a, b):
        return op('SUBTRACT', a, b)

    def mul(a, b):
        return op('MULTIPLY', a, b)

    def div(a, b):
        return op('DIVIDE', a, b)

    def minimum(a, b):
        return op('MINIMUM', a, b)

    def maximum(a, b):
        return op('MAXIMUM', a, b)

    def absolute(a):
        return op('ABSOLUTE', a)

    def clamp(a):
        return minimum(1.0, maximum(0.0, a))

    def remap(a, lo, hi):
        n = node("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        put(a, n.inputs[0])
        put(lo, n.inputs[1])
        put(hi, n.inputs[2])
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def inv(a):
        return sub(1.0, a)

    def blend(f, a, b):
        n = node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        n.use_clamp = False
        put(f, n.inputs[0])
        put(a, n.inputs[1])
        put(b, n.inputs[2])
        return n.outputs[0]

    def vop(operation, a, b):
        n = node("ShaderNodeVectorMath")
        n.operation = operation
        put(a, n.inputs[0])
        put(b, n.inputs[1])
        return n.outputs[0]

    def split(a):
        n = node("ShaderNodeSeparateXYZ")
        put(a, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def noise(vec, scale, detail=3.0, distortion=0.0, rough=0.65):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        put(vec, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def tint(c, f):
        return tuple(max(0.0, min(1.0, x*f)) for x in c)

    def nearest(value, locations):
        result = absolute(sub(value, locations[0]))
        for a in locations[1:]:
            result = minimum(result, absolute(sub(value, a)))
        return result

    def band(value, a, b, softness):
        return mul(remap(value, a-softness, a),
                   inv(remap(value, b, b+softness)))

    def attr(name):
        n = node("ShaderNodeAttribute")
        n.attribute_name = name
        return n

    tex = node("ShaderNodeTexCoord")
    coord = tex.outputs['Object']
    px, py, pz = split(coord)

    local = attr("stock").outputs['Vector']
    half = attr("stock_half").outputs['Vector']
    abs_node = node("ShaderNodeVectorMath")
    abs_node.operation = 'ABSOLUTE'
    put(local, abs_node.inputs[0])
    dist = vop('SUBTRACT', half, abs_node.outputs[0])
    dx, dy, dz = split(dist)

    # Second-smallest distance gives the distance to a stock edge
    # on the surface of a manufactured component.
    edge_d = maximum(minimum(dx, dy), minimum(maximum(dx, dy), dz))
    edge = inv(remap(edge_d, 0.0012, 0.022))
    lip = inv(remap(edge_d, 0.0003, 0.0068))

    cloud = noise(coord, 1.37, 4.3, 0.23)
    mid = noise(coord, 7.8, 4.0, 0.15)
    fine = noise(coord, 47.0, 3.5, 0.19)
    grain = noise(coord, 285.0, 2.0, 0.08)

    base = blend(cloud, tint(color, 0.865), tint(color, 1.105))
    base = blend(mul(mid, 0.16), base, tint(color, 1.075))
    rough = add(roughness, mul(sub(mid, 0.5), 0.19))
    metal = metallic
    height = add(mul(grain, 0.20), mul(fine, 0.09))
    bump_distance = 0.00068
    bump_strength = 0.29

    paint_kinds = (
        "plate", "paint", "old", "ceiling", "roof", "deck",
        "grit", "buff", "housing", "guard", "blue"
    )

    if kind in paint_kinds:
        flow_coord = vop('MULTIPLY', coord, (35.0, 35.0, 2.6))
        flow = noise(flow_coord, 1.0, 3.6, 0.30)
        broken = noise(coord, 17.0, 4.6, 0.37)
        macro = noise(coord, 0.68, 3.0, 0.28)

        # Chalking and old cream coats have broad tonal variation.
        fade = remap(add(macro, mul(mid, 0.16)), 0.45, 0.84)
        base = blend(mul(fade, 0.18), base, (0.786, 0.769, 0.675))

        damage = mul(edge, wear)
        weld = 0.0
        rust_flow = 0.0
        source = 0.0
        grime = 0.0
        hollow = 0.0

        if kind in ("plate", "paint", "old", "roof", "housing"):
            ax = absolute(px)
            front = inv(remap(py, -15.91, -15.68))
            rear = remap(py, -12.79, -12.53)
            side = mul(remap(ax, 1.94, 2.118),
                       band(py, -16.06, -12.55, 0.16))

            # Water travels down from actual hardware positions.
            # Its width, length and strength vary independently.
            warp = mul(sub(flow, 0.5), 0.017)
            warp2 = mul(sub(broken, 0.5), 0.007)
            wx = add(px, add(warp, warp2))
            wy = add(py, add(warp, warp2))

            def run(axis, locations, top, length, width, gate, strength):
                drop = sub(top, pz)
                reach = mul(length, add(0.54, mul(cloud, 0.90)))
                t = clamp(div(drop, reach))
                cross = nearest(axis, locations)
                taper = mul(width, add(0.21, mul(inv(t), 0.79)))
                taper = mul(taper, add(0.61, mul(broken, 0.84)))
                broad = inv(remap(cross, mul(taper, 0.20), taper))
                thread = inv(remap(cross, 0.0006,
                                   mul(taper, 0.31)))
                vertical = mul(remap(drop, -0.018, 0.016),
                               inv(remap(t, 0.39, 1.0)))
                uneven = remap(add(flow, mul(cloud, 0.42)), 0.43, 0.94)
                stain = mul(mul(broad, 0.54), add(0.31, uneven))
                stain = add(stain, mul(thread, 0.46))
                stain = mul(mul(stain, vertical), gate)
                return mul(stain, strength)

            front_corners = (
                -2.083, -1.757, -1.602, -0.803, -0.652,
                0.204, 0.355, 1.304, 1.454, 2.084
            )
            side_corners = (
                -15.932, -15.198, -15.082, -14.349,
                -14.232, -13.499, -13.382, -12.670
            )
            roof_front = (
                -2.320, -1.881, -1.379, -1.111,
                -0.175, 0.167, 1.107, 1.381, 1.881, 2.318
            )

            streaks = (
                run(wx, front_corners, 2.025, 0.56, 0.033, front, 0.88),
                run(wy, side_corners, 2.026, 0.70, 0.029, side, 0.86),
                run(wx, roof_front, 3.446, 0.46, 0.044, front, 0.94),
                run(wy, ROOF_POSTS, 3.430, 0.56, 0.042, side, 0.92),
                run(wy, (-16.19, -12.455), 3.396, 0.83,
                    0.047, side, 0.91),
                run(wx, (-1.977, -0.596, -0.816, 0.567),
                    2.872, 0.43, 0.027, rear, 0.92),
                run(wx, (-1.963, -0.591, -0.816, 0.567),
                    2.124, 0.48, 0.024, rear, 0.88),
                run(wx, (-1.963, -0.591, -0.816, 0.567),
                    1.404, 0.34, 0.027, rear, 0.86),
                run(wx, (-1.835, -1.575, 0.304, 0.582),
                    3.146, 0.31, 0.027, rear, 0.79),
                run(wy, (-15.908, -15.205, -14.350,
                         -13.510, -12.770),
                    1.851, 0.39, 0.020, side, 0.67),
                run(wy, (-15.978, -15.562, -13.078, -12.662),
                    0.852, 0.43, 0.024, side, 0.78),
                run(wx, (-1.172, -0.469, 0.469, 1.172),
                    1.694, 0.42, 0.024, front, 0.69),
            )
            for mask in streaks:
                rust_flow = maximum(rust_flow, mask)

            # Collect salt and road grime at the bottom of the house,
            # under bearing edges and in the after returns.
            low = inv(remap(pz, 0.055, 0.49))
            corner = mul(remap(ax, 1.80, 2.17),
                         maximum(rear, front))
            foot = mul(low, add(0.28, mul(cloud, 0.66)))
            grime = maximum(foot, mul(corner, mul(mid, 0.26)))

            if kind == "plate":
                # Metric welded plate seams, with a slightly wandering toe.
                drift = mul(sub(fine, 0.5), 0.0027)
                seam_z = nearest(add(pz, drift), (0.332, 1.082, 1.807))
                seam_x = nearest(add(px, drift),
                                 (-1.678, -0.733, 0.278, 1.379))
                seam_y = nearest(add(py, drift),
                                 (-15.131, -14.281, -13.428))

                vertical_seams = minimum(
                    add(seam_x, mul(inv(front), 3.0)),
                    add(seam_y, mul(inv(side), 3.0))
                )
                seam_d = minimum(seam_z, vertical_seams)
                seam_gate = inv(remap(pz, 1.95, 2.04))
                weld = mul(inv(remap(seam_d, 0.0010, 0.0058)),
                           seam_gate)
                weld = mul(weld, add(0.72, mul(grain, 0.42)))
                toe = mul(inv(remap(seam_d, 0.0018, 0.018)), seam_gate)

                damage = maximum(damage, mul(toe, 0.72))
                source = maximum(source, mul(toe, 0.64))

                # Shallow plate dishing between the welded frames.
                sx = op('SINE', mul(add(px, 0.73), 3.13))
                sy = op('SINE', mul(add(py, 14.28), 3.70))
                sz = op('SINE', mul(sub(pz, 0.333), 4.20))
                bays = add(mul(mul(sx, sx), front),
                           mul(mul(sy, sy), side))
                hollow = mul(mul(bays, mul(sz, sz)), seam_gate)
                hollow = mul(hollow, add(0.56, mul(cloud, 0.74)))
                height = sub(height, mul(hollow, 0.49))
                height = add(height, mul(weld, 0.91))
                base = blend(mul(weld, 0.20), base, tint(color, 0.64))
                bump_distance = 0.00215
                bump_strength = 0.46

            # Local roller repairs with soft, irregular boundaries.
            if kind in ("plate", "old", "roof"):
                def patch(a, b, ca, cb, wa, wb, gate):
                    d0 = div(absolute(sub(a, ca)), wa)
                    d1 = div(absolute(sub(b, cb)), wb)
                    d = maximum(d0, d1)
                    d = add(d, mul(sub(broken, 0.5), 0.17))
                    return mul(inv(remap(d, 0.84, 1.07)), gate)

                a = patch(px, pz, -0.993, 0.718, 0.49, 0.24, front)
                b = patch(py, pz, -14.872, 1.466, 0.35, 0.21,
                          mul(side, remap(px, 1.5, 2.0)))
                c = patch(py, pz, -13.674, 0.719, 0.43, 0.29,
                          mul(side, inv(remap(px, -2.0, -1.5))))
                d = patch(px, py, 0.575, -14.85, 0.53, 0.33,
                          remap(pz, 3.36, 3.42))
                repaint = maximum(maximum(a, b), maximum(c, d))
                base = blend(mul(repaint, 0.62), base, tint(color, 1.095))
                rough = sub(rough, mul(repaint, 0.048))
                damage = mul(damage, sub(1.0, mul(repaint, 0.55)))

        # Isolated failures in the coating. Flat undamaged plate has
        # almost no exposed primer, even where the noise is strongest.
        oxidation = remap(add(mul(broken, 0.67), mul(mid, 0.33)),
                          0.405, 0.702)
        exposure = mul(damage, oxidation)
        exposure = add(exposure, mul(source, mul(flow, 0.31)))
        exposure = add(exposure, mul(rust_flow, 0.30))
        exposure = add(exposure, mul(mul(lip, fine), 0.19))

        if kind == "ceiling":
            exposure = mul(exposure, 0.31)
        elif kind in ("housing", "buff"):
            exposure = mul(exposure, 0.68)

        chips = remap(exposure, 0.46, 0.76)
        deep = remap(exposure, 0.735, 1.025)

        primer = blend(broken, (0.083, 0.033, 0.014),
                       (0.269, 0.093, 0.029))
        rust = blend(fine, (0.071, 0.025, 0.009),
                     (0.310, 0.104, 0.024))
        bare = blend(mid, (0.092, 0.101, 0.095),
                     (0.226, 0.239, 0.222))

        base = blend(chips, base, primer)
        base = blend(mul(deep, 0.68), base, bare)
        metal = add(metallic, mul(deep, 0.53))
        base = blend(mul(clamp(rust_flow), 0.69), base, rust)
        metal = mul(metal, inv(mul(clamp(rust_flow), 0.61)))
        rough = add(rough, mul(chips, 0.125))
        rough = add(rough, mul(rust_flow, 0.12))
        height = sub(height, mul(chips, 0.34))
        height = add(height, mul(mul(fine, rust_flow), 0.21))

        # Salt bloom preferentially collects at damp lower edges.
        salt_noise = remap(add(mid, mul(fine, 0.27)), 0.665, 0.858)
        wet_edge = maximum(mul(edge, 0.46), grime)
        salt = mul(salt_noise, add(0.09, mul(wet_edge, 0.41)))
        base = blend(salt, base, (0.774, 0.776, 0.704))
        base = blend(mul(grime, 0.49), base, (0.044, 0.050, 0.037))
        rough = sub(rough, mul(grime, 0.095))

        if kind in ("deck", "grit"):
            grit_node = node("ShaderNodeTexVoronoi")
            grit_node.voronoi_dimensions = '3D'
            grit_node.feature = 'F1'
            grit_node.distance = 'EUCLIDEAN'
            put(coord, grit_node.inputs['Vector'])
            grit_node.inputs['Scale'].default_value = (
                183.0 if kind == "grit" else 117.0
            )
            grit = inv(remap(grit_node.outputs['Distance'], 0.11, 0.58))
            height = add(height, mul(grit, 0.68))
            base = blend(mul(grit, 0.23), base, tint(color, 0.57))

            # The two stair traffic lines receive the heaviest boot wear.
            lane = nearest(px, (-1.38, 0.0))
            lane = inv(remap(lane, 0.11, 0.47))
            traffic = mul(lane, remap(py, -12.75, -12.34))
            traffic = mul(traffic, add(0.35, mul(mid, 0.73)))
            base = blend(mul(traffic, 0.24), base, (0.145, 0.173, 0.143))
            rough = sub(rough, mul(traffic, 0.115))

            oil = remap(add(cloud, mul(mid, 0.32)), 0.689, 0.84)
            base = blend(mul(oil, 0.41), base, (0.017, 0.028, 0.025))
            rough = sub(rough, mul(oil, 0.215))
            bump_distance = 0.0013
            bump_strength = 0.52

    elif kind in ("wood", "wood_h"):
        if kind == "wood":
            stretch = (43.0, 43.0, 2.45)
        else:
            stretch = (3.8, 3.8, 41.0)
        c = vop('MULTIPLY', coord, stretch)
        grain_a = noise(c, 1.0, 4.6, 0.53)
        grain_b = noise(c, 4.3, 3.0, 0.15)
        fibers = add(mul(grain_a, 0.75), mul(grain_b, 0.25))
        fibers = remap(fibers, 0.27, 0.72)
        base = blend(fibers, tint(color, 0.50), tint(color, 1.52))
        base = blend(mul(cloud, 0.26), base, tint(color, 0.86))
        damaged = mul(edge, remap(add(mid, mul(fine, 0.25)), 0.53, 0.82))
        base = blend(mul(damaged, 0.58), base, (0.398, 0.223, 0.096))
        skirting = inv(remap(pz, 1.10, 1.32))
        base = blend(mul(mul(skirting, mid), 0.46),
                     base, (0.038, 0.017, 0.008))
        rough = add(rough, mul(damaged, 0.22))
        height = add(mul(grain_a, 0.44), mul(grain_b, 0.23))
        bump_distance = 0.00039
        bump_strength = 0.29

    elif kind in ("steel", "polish", "bronze", "nosing"):
        scratches = noise(vop('MULTIPLY', coord, (8.0, 29.0, 194.0)),
                          1.0, 3.0, 0.17)
        base = blend(mul(scratches, 0.31), base, tint(color, 1.16))
        oxide = remap(add(mid, mul(fine, 0.23)), 0.677, 0.864)
        oxide = mul(oxide, add(0.16, mul(edge, 0.74)))
        if kind == "polish":
            oxide = mul(oxide, 0.28)
        elif kind == "nosing":
            lane = inv(remap(nearest(px, (-1.38, 0.0)), 0.125, 0.49))
            rub = mul(lane, add(0.55, mul(mid, 0.62)))
            base = blend(rub, base, (0.409, 0.432, 0.408))
            rough = sub(rough, mul(rub, 0.12))
            oxide = mul(oxide, inv(mul(rub, 0.79)))
        oxide_color = ((0.038, 0.092, 0.064) if kind == "bronze"
                       else (0.110, 0.049, 0.018))
        base = blend(oxide, base, oxide_color)
        rough = add(rough, mul(oxide, 0.34))
        metal = sub(metallic, mul(oxide, 0.68))
        height = add(mul(scratches, 0.31), mul(grain, 0.16))
        bump_distance = 0.00019
        bump_strength = 0.22

    elif kind == "rubber":
        bloom = remap(add(mid, mul(fine, 0.21)), 0.62, 0.835)
        base = blend(mul(bloom, 0.32), base, (0.060, 0.066, 0.061))
        rough = add(rough, mul(edge, 0.08))
        bump_distance = 0.00029
        bump_strength = 0.24

    elif kind == "dark":
        bump_distance = 0.00021
        bump_strength = 0.19

    rough = minimum(0.96, maximum(0.15, rough))
    metal = clamp(metal)

    bump = node("ShaderNodeBump")
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_distance
    put(height, bump.inputs['Height'])

    bsdf = node("ShaderNodeBsdfPrincipled")
    put(base, bsdf.inputs['Base Color'])
    put(metal, bsdf.inputs['Metallic'])
    put(rough, bsdf.inputs['Roughness'])
    put(bump.outputs['Normal'], bsdf.inputs['Normal'])

    out = node("ShaderNodeOutputMaterial")
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    # Arrange the procedural network by dependency depth.
    depths = {}

    def depth(n):
        key = n.as_pointer()
        if key not in depths:
            parents = [l.from_node for s in n.inputs for l in s.links]
            depths[key] = 0 if not parents else 1 + max(
                depth(p) for p in parents
            )
        return depths[key]

    columns = {}
    for n in nodes:
        col = depth(n)
        row = columns.get(col, 0)
        n.location = (col*220, -row*255)
        columns[col] = row+1

    materials.append(mat)
    return len(materials)-1


CREAM = material("Salt_weathered_plate", (0.632, 0.611, 0.499),
                 0.018, 0.49, "plate", 0.96)
TRIM = material("Warm_ivory_enamel", (0.706, 0.674, 0.552),
                0.021, 0.45, "paint", 0.86)
OLD = material("Aged_cream_enamel", (0.536, 0.509, 0.413),
               0.027, 0.53, "old", 1.05)
ROOF = material("Chalked_roof_paint", (0.657, 0.634, 0.521),
                0.017, 0.535, "roof", 0.93)
CEILING = material("Deckhead_enamel", (0.685, 0.662, 0.565),
                   0.012, 0.53, "ceiling", 0.48)
GREEN = material("Worn_grey_green_deck", (0.118, 0.177, 0.151),
                 0.034, 0.60, "deck", 1.12)
GRIT = material("Gritted_stair_treads", (0.077, 0.120, 0.107),
                0.036, 0.72, "grit", 1.04)
BLUE = material("Deep_blue_coaming", (0.017, 0.044, 0.082),
                0.035, 0.49, "blue", 1.13)
BUFF = material("Weathered_buff_brown", (0.320, 0.181, 0.072),
                0.035, 0.51, "buff", 0.91)
STEEL = material("Dull_galvanized_steel", (0.266, 0.289, 0.281),
                 0.78, 0.42, "steel")
BRIGHT = material("Hand_rubbed_stainless", (0.377, 0.407, 0.397),
                  0.91, 0.265, "polish")
NOSING = material("Boot_polished_nosings", (0.239, 0.265, 0.251),
                  0.83, 0.385, "nosing")
BLACK = material("Aged_neoprene", (0.012, 0.016, 0.016),
                 0.0, 0.705, "rubber")
DARK = material("Recess_and_vent_shadow", (0.012, 0.019, 0.020),
                0.18, 0.64, "dark")
IRON = material("Blackened_fittings", (0.047, 0.058, 0.057),
                0.62, 0.44, "steel")
BRASS = material("Tarnished_bronze", (0.299, 0.169, 0.064),
                 0.76, 0.38, "bronze")
WOOD = material("Worn_varnished_teak", (0.231, 0.091, 0.033),
                0.0, 0.365, "wood")
WOOD2 = material("Old_dark_teak", (0.158, 0.055, 0.019),
                 0.0, 0.415, "wood")
CAPWOOD = material("Teak_sills_and_capping", (0.257, 0.109, 0.039),
                   0.0, 0.335, "wood_h")
CASING = material("Raft_canister_glass_fibre", (0.660, 0.650, 0.590),
                  0.0, 0.42, "dark")
WHIP = material("Aerial_glass_fibre", (0.640, 0.630, 0.570),
                0.0, 0.40, "dark")
FOAM = material("Life_ring_foam", (0.640, 0.105, 0.018),
                0.0, 0.52, "dark")
BAND = material("Reflective_band", (0.700, 0.705, 0.690),
                0.0, 0.36, "dark")
ROPE = material("Grab_line", (0.560, 0.520, 0.400),
                0.0, 0.80, "dark")
RED = material("Oxide_red_cradle", (0.310, 0.056, 0.024),
               0.032, 0.53, "guard", 0.96)
LENS = material("Opaque_weathered_lamp_insert", (0.342, 0.321, 0.247),
                0.13, 0.285, "dark")


# ---------------------------------------------------------------------------
# Mesh accumulator and closed solid construction
# ---------------------------------------------------------------------------

V = []
F = []
FM = []
FD = []
FS = []
STOCK = []
HALF = []
BOLTS = []
EXTRAS = []
triangle_count = 0
Q = 1


def reset_geometry():
    global triangle_count
    for a in (V, F, FM, FD, FS, STOCK, HALF, BOLTS, EXTRAS):
        a.clear()
    triangle_count = 0


def vec(p):
    return p.copy() if isinstance(p, Vector) else Vector(p)


def vertex(p, local=(0.0, 0.0, 0.0), half=(1.0, 1.0, 1.0)):
    idx = len(V)
    V.append(tuple(p))
    STOCK.append(tuple(local))
    HALF.append(tuple(half))
    return idx


def face(indices, mat, detail=0.5, smooth=False):
    global triangle_count
    indices = tuple(indices)
    if len(indices) < 3:
        return
    F.append(indices)
    FM.append(mat)
    FD.append(float(detail))
    FS.append(bool(smooth))
    triangle_count += len(indices)-2


def basis(axis):
    n = vec(axis).normalized()
    ref = Z if abs(n.z) < 0.94 else X
    u = ref.cross(n).normalized()
    v = n.cross(u).normalized()
    return u, v, n


def rectangle(w, h, r=0.0, seg=2):
    a, b = w*0.5, h*0.5
    r = min(r, a*0.999, b*0.999)
    if r < 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    pts = []
    for cx, cy, start in (
        (a-r, b-r, 0.0),
        (-a+r, b-r, PI*0.5),
        (-a+r, -b+r, PI),
        (a-r, -b+r, PI*1.5)
    ):
        for i in range(seg+1):
            t = start+PI*0.5*i/seg
            pts.append((cx+r*math.cos(t), cy+r*math.sin(t)))
    return pts


def arc(cx, cy, r, a, b, count):
    return [
        (cx+r*math.cos(a+(b-a)*i/count),
         cy+r*math.sin(a+(b-a)*i/count))
        for i in range(count+1)
    ]


def bridge(a, b, mat, detail, smooth=False, side_mats=None):
    count = len(a)
    for i in range(count):
        j = (i+1) % count
        m = mat if side_mats is None else side_mats.get(i, mat)
        face((a[i], a[j], b[j], b[i]), m, detail, smooth)


def prism(center, outline, thickness, mat, detail=0.5,
          u=X, v=Y, smooth=False, ends=None, side_mats=None,
          end_detail=None):
    c = vec(center)
    u, v = vec(u).normalized(), vec(v).normalized()
    n = u.cross(v).normalized()
    outline = list(outline)
    area = sum(
        outline[i][0]*outline[(i+1) % len(outline)][1] -
        outline[(i+1) % len(outline)][0]*outline[i][1]
        for i in range(len(outline))
    )
    if area < 0:
        if side_mats:
            count = len(outline)
            side_mats = {
                (count-2-i) % count: m for i, m in side_mats.items()
            }
        outline.reverse()

    lo_x = min(a for a, b in outline)
    hi_x = max(a for a, b in outline)
    lo_y = min(b for a, b in outline)
    hi_y = max(b for a, b in outline)
    ox = (hi_x+lo_x)*0.5
    oy = (hi_y+lo_y)*0.5
    t = thickness*0.5
    half = ((hi_x-lo_x)*0.5, (hi_y-lo_y)*0.5, t)
    loops = []
    for d in (-t, t):
        loop = []
        for a, b in outline:
            loop.append(vertex(c+u*a+v*b+n*d, (a-ox, b-oy, d), half))
        loops.append(loop)

    bridge(loops[0], loops[1], mat, detail, smooth, side_mats)
    m0, m1 = ends or (mat, mat)
    d0, d1 = end_detail or (detail, detail)
    face(reversed(loops[0]), m0, d0)
    face(loops[1], m1, d1)


def box(center, size, mat, detail=0.5, r=0.0, seg=2,
        u=X, v=Y, ends=None, bevel=0.0, end_detail=None):
    w, h, t = size
    if bevel <= 0.00001:
        prism(center, rectangle(w, h, r, seg), t, mat, detail,
              u, v, r > 0, ends, end_detail=end_detail)
        return

    c = vec(center)
    u, v = vec(u).normalized(), vec(v).normalized()
    n = u.cross(v).normalized()
    b = min(bevel, t*0.42, w*0.20, h*0.20)
    radius = max(r, b*1.16)
    loops = []
    half = (w*0.5, h*0.5, t*0.5)
    for d, inset in (
        (-t*0.5, b),
        (-t*0.5+b, 0.0),
        (t*0.5-b, 0.0),
        (t*0.5, b)
    ):
        outline = rectangle(w-2*inset, h-2*inset,
                            max(0.0002, radius-inset), seg)
        loop = [
            vertex(c+u*a+v*e+n*d, (a, e, d), half)
            for a, e in outline
        ]
        loops.append(loop)
    for a, b_loop in zip(loops, loops[1:]):
        bridge(a, b_loop, mat, detail, True)
    m0, m1 = ends or (mat, mat)
    d0, d1 = end_detail or (detail, detail)
    face(reversed(loops[0]), m0, d0)
    face(loops[-1], m1, d1)


def front_box(center, size, mat, detail=0.5, r=0.0,
              seg=2, bevel=0.0):
    w, depth, h = size
    box(center, (w, h, depth), mat, detail, r, seg,
        X, Z, bevel=bevel)


def side_box(center, size, mat, detail=0.5, r=0.0,
             seg=2, bevel=0.0):
    depth, w, h = size
    box(center, (w, h, depth), mat, detail, r, seg,
        Y, Z, bevel=bevel)


def rod(a, b, radius, mat, detail=0.5, sides=8, end_mat=None,
        smooth=True):
    a, b = vec(a), vec(b)
    direction = b-a
    length = direction.length
    if length <= 0.000001:
        return
    u, v, n = basis(direction)
    loops = []
    for point, d in ((a, -length*0.5), (b, length*0.5)):
        loop = []
        for i in range(sides):
            angle = TAU*i/sides
            p = point+radius*(u*math.cos(angle)+v*math.sin(angle))
            loop.append(vertex(p, (0.0, 0.0, d),
                               (0.0, 1.0, length*0.5)))
        loops.append(loop)
    bridge(loops[0], loops[1], mat, detail, smooth)
    cap = mat if end_mat is None else end_mat
    face(reversed(loops[0]), cap, detail)
    face(loops[1], cap, detail)


def cylinder(c, axis, length, radius, mat, detail=0.5, sides=8,
             smooth=True):
    c = vec(c)
    axis = vec(axis).normalized()
    rod(c-axis*length*0.5, c+axis*length*0.5,
        radius, mat, detail, sides, smooth=smooth)


def beam(a, b, width, depth, mat, detail=0.5, ref=X):
    a, b = vec(a), vec(b)
    n = (b-a).normalized()
    u = vec(ref)
    u = (u-n*u.dot(n)).normalized()
    v = n.cross(u).normalized()
    box((a+b)*0.5, (width, depth, (b-a).length),
        mat, detail, u=u, v=v)


def rounded_path(points, radius, segments=3):
    pts = [vec(p) for p in points]
    result = [pts[0]]
    for i in range(1, len(pts)-1):
        a, b, c = pts[i-1], pts[i], pts[i+1]
        d0 = (a-b).normalized()
        d1 = (c-b).normalized()
        if abs(d0.dot(d1)+1.0) < 0.00001:
            result.append(b)
            continue
        length = min(radius, (a-b).length*0.46, (c-b).length*0.46)
        start = b+d0*length
        end = b+d1*length
        for j in range(segments+1):
            t = j/segments
            result.append(start*((1-t)**2)+b*(2*t*(1-t))+end*(t*t))
    result.append(pts[-1])
    return result


def tube(points, radius, mat, detail=0.5, sides=8, plane=Z,
         closed=False):
    pts = [vec(p) for p in points]
    axis = vec(plane).normalized()
    count = len(pts)
    loops = []
    lengths = [0.0]
    for i in range(1, count):
        lengths.append(lengths[-1]+(pts[i]-pts[i-1]).length)
    length = lengths[-1]

    for i, p in enumerate(pts):
        if i == 0 and not closed:
            before = after = (pts[1]-p).normalized()
        elif i == count-1 and not closed:
            before = after = (p-pts[i-1]).normalized()
        else:
            before = (p-pts[i-1]).normalized()
            after = (pts[(i+1) % count]-p).normalized()

        tangent = (before+after).normalized()
        u = axis-tangent*axis.dot(tangent)
        if u.length < 0.0001:
            u = basis(tangent)[0]
        else:
            u.normalize()
        v = tangent.cross(u).normalized()
        stretch = 1.0/max(0.24, tangent.dot(before))
        loop = []
        for j in range(sides):
            a = TAU*j/sides
            ca, sa = math.cos(a), math.sin(a)
            pos = p+u*(radius*ca)+v*(radius*sa*stretch)
            distance = (1.0 if closed else
                        min(lengths[i], length-lengths[i]))
            loop.append(vertex(pos, (0, 0, 0), (0, 1, distance)))
        loops.append(loop)

    for i in range(count if closed else count-1):
        bridge(loops[i], loops[(i+1) % count], mat, detail, True)
    if not closed:
        face(reversed(loops[0]), mat, detail)
        face(loops[-1], mat, detail)


def lathe(center, axis, profile, mat, detail=0.3, sides=16,
          strip_mats=None, end_mats=None, hard_strips=None):
    center = vec(center)
    u, v, n = basis(axis)
    loops = []
    low = profile[0][0]
    high = profile[-1][0]
    for d, r in profile:
        loop = []
        for j in range(sides):
            a = TAU*j/sides
            p = center+n*d+u*(r*math.cos(a))+v*(r*math.sin(a))
            loop.append(vertex(p, (0, 0, 0),
                               (0, 1, min(d-low, high-d))))
        loops.append(loop)
    for i in range(len(loops)-1):
        m = strip_mats.get(i, mat) if strip_mats else mat
        smooth = not hard_strips or i not in hard_strips
        bridge(loops[i], loops[i+1], m, detail, smooth)
    a, b = end_mats or (mat, mat)
    face(reversed(loops[0]), a, detail)
    face(loops[-1], b, detail)


def frame(center, horizontal, width, height, profile, mats,
          radius=0.006, seg=2, detail=1.0):
    # Closed rolled annular gasket and retaining section.
    c = vec(center)
    u = vec(horizontal).normalized()
    n = u.cross(Z).normalized()
    loops = []
    max_d = max(d for d, t in profile)
    for d, t in profile:
        r = radius+d
        perimeter = rectangle(width+2*d, height+2*d, r, seg)
        loop = []
        for a, b in perimeter:
            edge_metric = min(max(0.0, d), max(0.0, max_d-d))
            loop.append(vertex(c+u*a+Z*b+n*t,
                               (0, 0, 0), (0, 1, edge_metric)))
        loops.append(loop)
    for i in range(len(loops)):
        j = (i+1) % len(loops)
        bridge(loops[i], loops[j], mats[i], detail, True)


def bolt(p, normal, radius=0.010, length=0.008, mat=STEEL,
         detail=1.0, priority=1, washer=False):
    BOLTS.append((priority, tuple(p), tuple(normal), radius,
                  length, mat, detail, washer))


def extra_rod(a, b, radius, mat, detail=0.5, sides=8, priority=2):
    EXTRAS.append((priority, tuple(a), tuple(b), radius,
                   mat, detail, sides))


# ---------------------------------------------------------------------------
# Structural envelope
# ---------------------------------------------------------------------------

def lower_house():
    corner_segments = 4+Q

    box((0, -14.30, 0.533), (4.40, 3.50, 1.066),
        CREAM, 0.5, 0.132, corner_segments,
        ends=(OLD, GREEN), end_detail=(0.15, 0.3))

    box((0, -14.30, 1.065), (4.372, 3.474, 0.030),
        GREEN, 1.0, 0.121, corner_segments,
        end_detail=(0.15, 1.0))

    outer = [(-2.20, -12.645), (-2.20, -15.918)]
    outer += arc(-2.068, -15.918, 0.132, PI, PI*1.5,
                 corner_segments)[1:]
    outer.append((2.068, -16.05))
    outer += arc(2.068, -15.918, 0.132, -PI*0.5, 0,
                 corner_segments)[1:]
    outer.append((2.20, -12.645))

    inner = [(2.10, -12.645), (2.10, -15.887)]
    inner += arc(2.038, -15.887, 0.062, 0, -PI*0.5,
                 3+Q)[1:]
    inner.append((-2.038, -15.949))
    inner += arc(-2.038, -15.887, 0.062, -PI*0.5, -PI,
                 3+Q)[1:]
    inner.append((-2.10, -12.645))

    prism((0, 0, 1.5235), outer+inner, 0.927, CREAM, 1.0)

    for s in (-1, 1):
        corner = [(s*2.20, -12.676), (s*2.20, -12.618)]
        curve = arc(2.082, -12.618, 0.118, 0, PI*0.5,
                    corner_segments)
        corner += [(s*a, b) for a, b in curve[1:]]
        corner += [(s*2.050, -12.500), (s*2.050, -12.602),
                   (s*2.100, -12.610), (s*2.100, -12.676)]
        prism((0, 0, 2.146), corner, 2.168, CREAM, 1.0)

    rear_sections = (
        (-2.095, -1.900, 1.075, 3.250),
        (-0.850, -0.530, 1.075, 3.250),
        (0.530, 0.610, 1.075, 3.250),
        (2.080, 2.154, 1.075, 3.250),
        (0.605, 2.093, 1.073, 1.820),
    )
    for left, right, low, high in rear_sections:
        front_box(((left+right)*0.5, -12.55, (low+high)*0.5),
                  (right-left, 0.102, high-low), CREAM, 1.0)

    front_box((0, -12.55, 3.194),
              (4.351, 0.131, 0.128), TRIM, 0.5)
    front_box((1.345, -12.549, 1.798),
              (1.485, 0.123, 0.044), OLD, 1.0)

    front_box((0, -16.002, 1.890),
              (4.375, 0.121, 0.121), OLD, 1.0)
    front_box((0, -16.048, 1.970),
              (4.440, 0.104, 0.090), TRIM, 1.0, 0.012, 1)

    for s in (-1, 1):
        side_box((s*2.15, -14.30, 1.890),
                 (0.120, 3.50, 0.120), OLD, 1.0)
        for z, w, length, h, m in (
            (1.950, 0.068, 3.600, 0.050, TRIM),
            (1.994, 0.033, 3.449, 0.062, OLD),
            (3.211, 0.037, 3.454, 0.072, TRIM),
            (3.230, 0.068, 3.620, 0.048, OLD)
        ):
            side_box((s*2.205, -14.31, z), (w, length, h), m, 0.5)

    for i, x in enumerate(FRONT_POSTS):
        w = 0.148 if i in (0, 5) else 0.144
        # Rounded steel sections, with a deeper forward reinforcement.
        box((x, -16.100, 2.625), (w, 0.314, 1.286),
            CREAM, 1.0, 0.021, 1+min(2, Q))
        box((x, -16.184, 2.630), (0.070, 0.233, 1.240),
            TRIM, 0.5, 0.013, 1+min(1, Q))
        front_box((x, -15.946, 2.623),
                  (w-0.013, 0.040, 1.250),
                  CAPWOOD, 1.0, 0.008, 1)

    for s in (-1, 1):
        for i, y in enumerate(SIDE_POSTS):
            if i == 0:
                continue
            side_box((s*2.15, y, 2.622),
                     (0.101, 0.090, 1.280), CREAM, 1.0, 0.011, 1)
            side_box((s*2.200, y-0.040, 2.610),
                     (0.029, 0.050, 1.225), OLD, 1.0, 0.007, 1)
            side_box((s*2.099, y, 2.620),
                     (0.027, 0.078, 1.229), CAPWOOD, 1.0, 0.008, 1)

    # The low dark-blue coaming is a separate structural rubbing strip.
    for s in (-1, 1):
        side_box((s*2.201, -14.30, 0.083),
                 (0.017, 3.245, 0.126), BLUE, 0.5)
    front_box((0, -16.051, 0.083),
              (4.12, 0.017, 0.126), BLUE, 0.5)


def windows():
    apertures = []
    for left, right in zip(FRONT_POSTS[:-1], FRONT_POSTS[1:]):
        lo, hi = left+0.075, right-0.075
        apertures.append((
            ((lo+hi)*0.5, -16.067, 2.625),
            X, hi-lo, 1.220, 0.059, 0.040, "front"
        ))

    for s in (-1, 1):
        for lo, hi in SIDE_GAPS:
            apertures.append((
                (s*2.188, (lo+hi)*0.5, 2.600),
                Y*s, hi-lo, 1.150, 0.043, 0.040, "side"
            ))

    apertures.append((
        (1.345, -12.515, 2.475),
        -X, 1.470, 1.310, 0.034, 0.034, "rear"
    ))

    for center, u, w, h, out, flange, kind in apertures:
        n = u.cross(Z).normalized()
        profile = [
            (0.0030, -0.057),
            (flange, -0.057),
            (flange, out-0.008),
            (flange-0.005, out),
            (0.018, out),
            (0.014, out+0.005),
            (0.006, out+0.005),
            (0.003, out-0.003)
        ]
        frame(center, u, w, h, profile,
              (BLACK, OLD, STEEL, TRIM, BLACK, BLACK, BLACK, BLACK),
              radius=0.005, seg=1+min(Q, 2), detail=1.0)

        c = vec(center)
        for side in (-1, 1):
            for zsign in (-1, 1):
                if kind == "front":
                    # The frontal reinforcing posts stand proud of the
                    # gasket. Bolts belong to the horizontal retainer.
                    p = (c+u*(side*(w*0.5-0.038))+
                         Z*(zsign*(h*0.5+0.025))+n*out)
                else:
                    p = (c+u*(side*(w*0.5+0.025))+
                         Z*(zsign*(h*0.5-0.052))+n*out)
                bolt(p, n, 0.0085, 0.007, STEEL, 1.0, 0)

            if kind != "front":
                p = c+u*(side*(w*0.5+0.025))+n*out
                bolt(p, n, 0.0085, 0.007, STEEL, 1.0, 1)

            for fraction in (-0.28, 0.28):
                p = c+u*(w*fraction)+Z*(side*(h*0.5+0.025))+n*out
                bolt(p, n, 0.008, 0.0065, STEEL, 1.0, 2)

    # Parked windscreen wipers carried by the forward mullions.
    systems = ((-1.34, -1.68), (0.18, 0.28), (1.79, 2.16))
    for motor_x, post_x in systems:
        front_box((motor_x, -16.194, 3.299),
                  (0.307, 0.156, 0.113), IRON, 0.5, 0.031, 2)
        front_box((motor_x, -16.268, 3.302),
                  (0.266, 0.023, 0.085), OLD, 0.5, 0.021, 1)

        for dx in (-0.106, 0.106):
            bolt((motor_x+dx, -16.280, 3.302), -Y,
                 0.010, 0.008, STEEL, 0.5, 2)

        rod((motor_x, -16.274, 3.263),
            (post_x, -16.289, 3.263), 0.013, IRON, 0.5, 6)
        cylinder((post_x, -16.299, 3.226), Y,
                 0.050, 0.030, STEEL, 0.5, 8)
        front_box((post_x, -16.311, 2.697),
                  (0.018, 0.018, 1.056), IRON, 0.5)
        front_box((post_x+0.017, -16.314, 2.572),
                  (0.018, 0.020, 0.880), BLACK, 0.5)
        for z in (2.284, 2.874):
            front_box((post_x+0.006, -16.310, z),
                      (0.047, 0.021, 0.021), STEEL, 0.5)
        bolt((post_x, -16.324, 3.226), -Y,
             0.013, 0.010, STEEL, 0.5, 1, True)


# ---------------------------------------------------------------------------
# Interior joinery
# ---------------------------------------------------------------------------

def interior():
    for s in (-1, 1):
        side_box((s*2.096, -14.282, 1.503),
                 (0.017, 3.274, 0.847), WOOD2, 1.0)

        y0, y1 = -15.904, -12.654
        pitch = (y1-y0)/9
        for i in range(9):
            y = y0+(i+0.5)*pitch
            m = WOOD2 if (i*3+(1 if s > 0 else 0)) % 7 == 0 else WOOD
            side_box((s*2.085, y, 1.505),
                     (0.014, pitch-0.004, 0.826), m, 1.0)
            for z in (1.237, 1.829):
                bolt((s*2.078, y, z), -X*s, 0.0057, 0.0035,
                     BRASS, 1.0, 4)

        for z, size, m in (
            (1.143, (0.036, 3.275, 0.124), WOOD2),
            (1.199, (0.038, 3.271, 0.024), BRASS),
            (1.884, (0.054, 3.293, 0.080), CAPWOOD),
            (1.933, (0.071, 3.299, 0.033), CAPWOOD)
        ):
            side_box((s*2.075, -14.279, z), size, m, 1.0)

    front_box((0, -15.944, 1.500),
              (4.136, 0.022, 0.855), WOOD2, 1.0)

    pitch = 4.126/11
    for i in range(11):
        x = -2.063+(i+0.5)*pitch
        front_box((x, -15.928, 1.507),
                  (pitch-0.004, 0.017, 0.830),
                  WOOD if i not in (2, 7, 9) else WOOD2, 1.0)
        for z in (1.235, 1.824):
            bolt((x, -15.9195, z), Y,
                 0.0057, 0.0035, BRASS, 1.0, 4)

    for z, h, d, m in (
        (1.144, 0.124, 0.039, WOOD2),
        (1.199, 0.023, 0.041, BRASS),
        (1.888, 0.085, 0.063, CAPWOOD),
        (1.940, 0.032, 0.085, CAPWOOD)
    ):
        front_box((0, -15.917, z), (4.164, d, h), m, 1.0)

    # Interior lining on the starboard-facing after wall.
    pitch = 1.448/4
    for i in range(4):
        front_box((0.619+(i+0.5)*pitch, -12.608, 1.440),
                  (pitch-0.004, 0.029, 0.684),
                  WOOD if i != 1 else WOOD2, 1.0)
    front_box((1.346, -12.621, 1.779),
              (1.459, 0.061, 0.061), CAPWOOD, 1.0)
    front_box((1.344, -12.615, 1.139),
              (1.456, 0.044, 0.111), WOOD2, 1.0)

    for x, w in ((-2.002, 0.174), (-0.690, 0.299),
                 (0.570, 0.068), (2.119, 0.067)):
        front_box((x, -12.608, 2.124),
                  (w, 0.022, 2.066), WOOD, 1.0)

    # Bronze handholds with their sockets buried into the lining.
    for s in (-1, 1):
        for y in (-15.38, -13.08):
            path = [
                (s*2.084, y, 1.335),
                (s*2.024, y, 1.335),
                (s*2.024, y, 1.757),
                (s*2.084, y, 1.757)
            ]
            tube(rounded_path(path, 0.050, 2+min(Q, 1)),
                 0.0155, BRASS, 1.0, 6+2*min(Q, 2), Y)
            for z in (1.335, 1.757):
                cylinder((s*2.072, y, z), X,
                         0.026, 0.031, BRASS, 1.0, 8)

    # Painted deckhead and the shallow welded framing below the roof.
    box((0, -14.301, 3.253),
        (4.211, 3.510, 0.022), CEILING, 0.3, 0.051, 2)

    for y in (-15.915, -15.132, -14.280, -13.430, -12.654):
        box((0, y, 3.244), (4.199, 0.078, 0.023), CEILING, 0.5)
        box((0, y, 3.235), (4.193, 0.111, 0.012), OLD, 0.5)

    for x in (-1.37, 0.0, 1.37):
        box((x, -14.30, 3.249),
            (0.043, 3.429, 0.021), CEILING, 0.3)


# ---------------------------------------------------------------------------
# Watertight frames and fixed door hardware
# ---------------------------------------------------------------------------

def doors():
    for lo, hi in DOORWAYS:
        mid, width = (lo+hi)*0.5, hi-lo

        # Thresholds remain flush with the raised sole at z = 1.08.
        box((mid, -12.540, 1.062),
            (width, 0.168, 0.036), STEEL, 1.0)
        box((mid, -12.483, 1.073),
            (width-0.018, 0.044, 0.014), NOSING, 1.0)

        for x, s in ((lo, -1), (hi, 1)):
            front_box((x+s*0.022, -12.491, 2.105),
                      (0.044, 0.037, 2.050), OLD, 1.0)
            front_box((x+s*0.0075, -12.469, 2.105),
                      (0.015, 0.014, 2.050), BLACK, 1.0)
            front_box((x+s*0.029, -12.468, 2.109),
                      (0.023, 0.012, 2.042), STEEL, 1.0)
            for z in (1.213, 1.770, 2.352, 2.991):
                bolt((x+s*0.028, -12.462, z), Y,
                     0.008, 0.007, STEEL, 1.0, 1)

        front_box((mid, -12.486, 3.157),
                  (width+0.079, 0.048, 0.054), OLD, 1.0)
        front_box((mid, -12.459, 3.138),
                  (width+0.023, 0.012, 0.016), BLACK, 1.0)

        hinge_x = lo-0.063
        for z in (1.350, 2.078, 2.840):
            front_box((hinge_x, -12.479, z),
                      (0.085, 0.041, 0.123), OLD, 1.0, 0.015, 1)
            cylinder((hinge_x, -12.450, z), Z,
                     0.133, 0.021, STEEL, 1.0, 8+2*min(Q, 1))
            for dz in (-0.048, 0.048):
                cylinder((hinge_x, -12.450, z+dz), Z,
                         0.024, 0.025, IRON, 1.0, 8)
            for dz in (-0.035, 0.035):
                bolt((hinge_x-0.027, -12.458, z+dz), Y,
                     0.009, 0.008, STEEL, 1.0, 0, True)

        x = hi+0.037
        for i, z in enumerate((1.403, 2.122, 2.871)):
            front_box((x, -12.478, z),
                      (0.066, 0.038, 0.131), IRON, 1.0, 0.012, 1)
            cylinder((x, -12.450, z), Y,
                     0.034, 0.027, STEEL, 1.0, 8)
            direction = 1 if i != 1 else -1
            front_box((x, -12.430, z+direction*0.055),
                      (0.024, 0.023, 0.136), STEEL, 1.0, 0.009, 1)
            cylinder((x, -12.425, z), Y,
                     0.016, 0.014, BRASS, 1.0, 6, False)
            cylinder((x, -12.429, z+direction*0.107), X,
                     0.044, 0.015, IRON, 1.0, 8)

    # Work lamps with backing feet firmly seated on the upper frame.
    for x in (0.45, -1.72):
        front_box((x, -12.476, 3.149),
                  (0.248, 0.083, 0.059), OLD, 0.5, 0.010, 1)
        front_box((x, -12.427, 3.080),
                  (0.320, 0.161, 0.126), OLD, 0.5, 0.025, 2,
                  0.004 if Q >= 2 else 0.0)
        front_box((x, -12.339, 3.083),
                  (0.268, 0.019, 0.088), IRON, 0.5, 0.014, 1)
        front_box((x, -12.327, 3.083),
                  (0.234, 0.012, 0.064), LENS, 0.5, 0.009, 1)
        for dx in (-0.096, 0.096):
            bolt((x+dx, -12.4345, 3.154), Y,
                 0.009, 0.008, STEEL, 0.5, 1, True)


# ---------------------------------------------------------------------------
# Stair flights
# ---------------------------------------------------------------------------

def stairs():
    flights = (0.0, -1.38)
    noses = (-10.840, -11.190, -11.540, -11.890, -12.240)
    levels = (0.180, 0.360, 0.540, 0.720, 0.900)

    for xc in flights:
        # A continuous stepped steel foundation closes the space below
        # the five treads and avoids coincident internal riser faces.
        profile = [(-10.805, 0.0), (-10.805, 0.162)]
        for i in range(5):
            back = noses[i]+0.035-0.350
            profile.append((back, levels[i]-0.018))
            if i < 4:
                profile.append((back, levels[i+1]-0.018))
        profile.append((-12.555, 0.0))

        prism((xc, 0, 0), profile, 1.074, GREEN, 0.5, Y, Z)

        for i, (y, z) in enumerate(zip(noses, levels)):
            front = y+0.035
            back = front-0.350
            previous = 0.0 if i == 0 else levels[i-1]

            front_box((xc, front-0.008, (previous+z-0.018)*0.5),
                      (1.072, 0.021, z-0.018-previous),
                      OLD, 1.0)

            # Gritted tread plate. The foremost edge is under the
            # overlapping rolled stainless wear strip.
            box((xc, (back+front-0.064)*0.5, z-0.011),
                (1.070, 0.286, 0.022), GRIT, 1.0)

            nosing_profile = [
                (-0.035, -0.015),
                (0.024, -0.015),
                (0.031, -0.013),
                (0.035, -0.008),
                (0.035, -0.005),
                (0.032, -0.0015),
                (0.027, 0.0),
                (-0.035, 0.0)
            ]
            prism((xc, y, z), nosing_profile, 1.070,
                  NOSING, 1.0, Y, Z, True)

            for side in (-1, 1):
                bolt((xc+side*0.465, front+0.0025,
                      previous+(z-previous)*0.48),
                     Y, 0.010, 0.008, STEEL, 1.0, 1)

        front_box((xc, -12.544, 0.989),
                  (1.075, 0.029, 0.178), GREEN, 1.0)

    for x in (0.57, -0.57, -0.81, -1.95):
        outline = [
            (-10.790, 0.000), (-10.790, 0.252),
            (-12.528, 1.126), (-12.548, 1.126),
            (-12.548, 0.000)
        ]
        prism((x, 0, 0), outline, 0.039, OLD, 1.0, Y, Z)

        # Inboard angle flange joins each cheek to the stair foundation.
        inward = -1 if x in (0.57, -0.81) else 1
        beam((x+inward*0.021, -10.824, 0.135),
             (x+inward*0.021, -12.534, 1.002),
             0.051, 0.032, GREEN, 1.0, X)

        beam((x, -10.823, 0.226), (x, -12.533, 1.093),
             0.046, 0.040, GREEN, 1.0, X)

        path = [
            (x, -10.795, 0.032),
            (x, -10.795, 1.106),
            (x, -10.864, 1.180),
            (x, -12.438, 1.980),
            (x, -12.514, 1.980),
            (x, -12.514, 1.080)
        ]
        tube(rounded_path(path, 0.067, 2+min(Q, 2)),
             0.023, BRIGHT, 1.0, 8+2*min(Q, 2), X)

        rod((x, -11.670, 0.645), (x, -11.670, 1.592),
            0.0185, STEEL, 1.0, 8+2*min(Q, 1))

        beam((x, -10.804, 0.554), (x, -12.514, 1.423),
             0.031, 0.032, OLD, 1.0, X)

        for y, z in ((-10.795, 0.064), (-11.670, 0.655),
                     (-12.514, 1.107)):
            cylinder((x, y, z), Z, 0.055, 0.026,
                     STEEL, 1.0, 8)

        normal = X if x in (0.57, -0.81) else -X
        for y, z in ((-10.935, 0.176), (-11.626, 0.525),
                     (-12.353, 0.901)):
            bolt((x+normal.x*0.0195, y, z), normal,
                 0.013, 0.009, STEEL, 1.0, 0, True)


# ---------------------------------------------------------------------------
# External handrails, access covers and ventilation
# ---------------------------------------------------------------------------

def exterior():
    for s in (-1, 1):
        x = s*2.228
        for z, radius, mat in (
            (1.120, 0.0145, OLD),
            (1.240, 0.0170, BRIGHT),
            (1.850, 0.0155, STEEL)
        ):
            # The ends turn back into the house. The forward return
            # seats on the front plate around the rounded steel corner.
            path = [
                (s*2.153, -12.610, z),
                (x, -12.610, z),
                (x, -16.073, z),
                (s*2.078, -16.073, z),
                (s*2.078, -16.035, z)
            ]
            tube(rounded_path(path, 0.038, 2+min(Q, 1)),
                 radius, mat, 1.0, 6+2*min(Q, 2), Z)

        side_box((s*2.211, -14.310, 1.159),
                 (0.063, 3.601, 0.046), TRIM, 1.0)

        for y in (-12.770, -13.510, -14.350, -15.205, -15.908):
            for z in (1.240, 1.850):
                side_box((s*2.214, y, z-0.017),
                         (0.042, 0.041, 0.056),
                         OLD, 1.0, 0.007, 1)
                cylinder((x, y, z), Y, 0.034, 0.0205,
                         STEEL, 1.0, 8)
                bolt((s*2.235, y, z-0.024), X*s,
                     0.0085, 0.008, STEEL, 1.0, 1)

    front_box((0, -16.078, 1.875),
              (4.356, 0.047, 0.056), TRIM, 1.0)

    for s in (-1, 1):
        bottom = [
            (s*1.970, -16.043, 1.205),
            (s*1.970, -16.160, 1.205),
            (s*1.970, -16.160, 1.795)
        ]
        upper = [
            (s*1.970, -16.160, 1.795),
            (s*1.970, -16.160, 1.850),
            (s*1.625, -16.160, 1.850),
            (s*1.570, -16.160, 1.850)
        ]
        end = [
            (s*1.625, -16.160, 1.850),
            (s*1.570, -16.160, 1.850),
            (s*1.570, -16.045, 1.850)
        ]
        tube(rounded_path(bottom, 0.060, 3),
             0.022, BRIGHT, 1.0, 8+2*min(Q, 1), X)
        tube(rounded_path(upper[:3], 0.052, 3),
             0.022, BRIGHT, 1.0, 8+2*min(Q, 1), Y)
        tube(rounded_path(end, 0.053, 3),
             0.022, BRIGHT, 1.0, 8+2*min(Q, 1), Z)

        for x, z in ((1.970, 1.205), (1.570, 1.850)):
            cylinder((s*x, -16.057, z), Y,
                     0.034, 0.042, OLD, 1.0, 8)

    # Real folded louvres and recessed dark intake backing.
    for s in (-1, 1):
        for y in (-12.870, -15.770):
            side_box((s*2.209, y, 0.640),
                     (0.035, 0.478, 0.485), OLD, 0.5, 0.031, 2)
            side_box((s*2.228, y, 0.651),
                     (0.012, 0.433, 0.418), DARK, 0.5, 0.015, 1)
            for z in (0.480, 0.540, 0.600, 0.660,
                      0.720, 0.780, 0.840):
                outline = [
                    (s*2.229, z+0.014), (s*2.254, z+0.005),
                    (s*2.258, z-0.009), (s*2.250, z-0.012),
                    (s*2.226, z-0.001)
                ]
                prism((0, y, 0), outline, 0.427,
                      TRIM, 0.5, X, Z)

            for dy in (-0.208, 0.208):
                for dz in (-0.207, 0.207):
                    bolt((s*2.2265, y+dy, 0.640+dz), X*s,
                         0.009, 0.007, STEEL, 0.5, 1)

    # Flat, unmarked access-cover faces.
    for x in (-0.82, 0.82):
        front_box((x, -16.079, 1.580),
                  (0.840, 0.069, 0.340), OLD, 1.0, 0.043, 2,
                  0.005 if Q >= 1 else 0.0)
        front_box((x, -16.115, 1.580),
                  (0.786, 0.012, 0.288), TRIM, 1.0, 0.029, 2)
        for dx in (-0.351, 0.351):
            for dz in (-0.112, 0.112):
                bolt((x+dx, -16.121, 1.580+dz), -Y,
                     0.012, 0.010, STEEL, 1.0, 0, True)


# ---------------------------------------------------------------------------
# Fixed after-quarter backing shields and retaining cradles
# ---------------------------------------------------------------------------

def aft_stations():
    for s in (-1, 1):
        cx, cy, cz = s*2.510, -12.260, 1.360

        rod((s*2.500, -12.330, 0.286),
            (s*2.500, -12.330, 1.590),
            0.029, OLD, 0.5, 8+2*min(Q, 2))

        for z in (0.485, 1.172):
            rod((s*2.155, -12.674, z),
                (s*2.500, -12.330, z),
                0.023, STEEL, 0.5, 8)
            cylinder((s*2.500, -12.330, z), Z,
                     0.059, 0.035, OLD, 0.5, 8)

        # A foam life ring with four reflective bands.
        middle, thick, steps = 0.305, 0.066, 36+4*min(Q, 1)
        around = 10+2*min(Q, 2)
        yy = cy+0.030
        loop = [(cx+middle*math.cos(TAU*(i+0.5)/steps), yy,
                 cz+middle*math.sin(TAU*(i+0.5)/steps))
                for i in range(steps)]
        tube(loop, thick, FOAM, 1.0, around, Y, True)
        # Each band is a sleeve of its own, so its edge stays sharp.
        for q in range(4):
            c = TAU*q/4+TAU/8
            tube([(cx+middle*math.cos(c+w), yy, cz+middle*math.sin(c+w))
                  for w in (-0.165, -0.055, 0.055, 0.165)],
                 thick+0.002, BAND, 1.0, around, Y)

        # Grab line, sewn down at each band and slack between them.
        line = []
        for q in range(4):
            for i in range(8):
                f = i/8
                a = TAU*(q+f)/4+TAU/8
                d = middle+thick+0.007+0.022*math.sin(PI*f)
                line.append((cx+d*math.cos(a), yy, cz+d*math.sin(a)))
        tube(line, 0.0075, ROPE, 0.6, 6, Y, True)

        # Cradle on the post: a bar behind the ring and two hooks under it.
        rod((cx-0.225, -12.318, cz-0.250), (cx+0.225, -12.318, cz-0.250),
            0.014, STEEL, 0.5, 8)
        for dx in (-0.150, 0.150):
            low = cz-math.sqrt((middle+thick)**2-dx**2)-0.011
            tube([(cx+dx, -12.318, cz-0.250), (cx+dx, -12.318, low),
                  (cx+dx, yy+0.050, low), (cx+dx, yy+0.074, low+0.055)],
                 0.010, STEEL, 0.5, 8, X)


# ---------------------------------------------------------------------------
# Cambered roof, storm brow, gutter and guard rails
# ---------------------------------------------------------------------------

def roof():
    outline = [(-2.330, 3.250), (2.330, 3.250),
               (2.330, 3.401)]
    segments = 12+2*Q
    for i in range(segments+1):
        x = 2.330-4.660*i/segments
        z = 3.423+0.026*(1.0-(x/2.330)**2)
        outline.append((x, z))

    prism((0, -14.330, 0), outline, 3.900,
          ROOF, 0.3, X, Z, True)

    front_box((0, -16.310, 3.340),
              (4.780, 0.290, 0.210), CREAM, 0.5, 0.029, 2,
              0.005 if Q >= 2 else 0.0)

    front_box((0, -16.410, 3.450),
              (4.829, 0.159, 0.030), TRIM, 0.5, 0.011, 1)
    rod((-2.406, -16.482, 3.451), (2.406, -16.482, 3.451),
        0.014, OLD, 0.5, 8+2*min(Q, 1))

    front_box((0, -16.450, 3.259),
              (4.724, 0.016, 0.041), OLD, 0.5)
    front_box((0, -12.392, 3.338),
              (4.672, 0.034, 0.160), OLD, 0.5)

    for s in (-1, 1):
        side_box((s*2.330, -14.330, 3.330),
                 (0.079, 3.960, 0.170), CREAM, 0.5)

        section = [
            (s*2.303, 3.426), (s*2.355, 3.426),
            (s*2.355, 3.442), (s*2.375, 3.442),
            (s*2.375, 3.402), (s*2.303, 3.402)
        ]
        prism((0, -14.330, 0), section, 3.958,
              OLD, 0.5, X, Z)

        rod((s*2.367, -16.304, 3.444),
            (s*2.367, -12.356, 3.444),
            0.011, STEEL, 0.5, 8)

        side_box((s*2.364, -14.330, 3.262),
                 (0.016, 3.899, 0.032), OLD, 0.5)

        # Scupper outlets descend from the gutter section.
        for y in (-12.455, -16.190):
            cylinder((s*2.349, y, 3.298), Z,
                     0.223, 0.028, OLD, 0.5, 10)
            cylinder((s*2.349, y, 3.186), Z,
                     0.008, 0.020, DARK, 0.5, 10)

        for y in ROOF_POSTS:
            rod((s*2.210, y, 3.417), (s*2.210, y, 3.728),
                0.019, STEEL, 0.3, 6+2*min(Q, 1))
            cylinder((s*2.210, y, 3.440), Z,
                     0.035, 0.037, OLD, 0.3, 8)

        for i in range(13):
            y = -16.125+i*0.298
            bolt((s*2.3695, y, 3.315), X*s,
                 0.0092, 0.0065, STEEL, 0.5, 4)

    # Continuous rounded corners on both guard courses.
    for z in (3.458, 3.720):
        guard = rectangle(4.420, 3.521, 0.089, 2+min(Q, 2))
        path = [(x, y-14.3545, z) for x, y in guard]
        tube(path, 0.015, STEEL, 0.3, 6+2*min(Q, 2), Z, True)

    for x in (-1.115, 0.0, 1.115):
        rod((x, -16.115, 3.424), (x, -16.115, 3.722),
            0.016, STEEL, 0.3, 6+2*min(Q, 1))
        cylinder((x, -16.115, 3.445), Z,
                 0.035, 0.032, OLD, 0.3, 8)

        extra_rod((x, -12.594, 3.430), (x, -12.594, 3.723),
                  0.016, STEEL, 0.3, 8, 0)

    for i in range(15):
        x = -2.185+i*(4.370/14)
        bolt((x, -16.455, 3.303), -Y,
             0.009, 0.007, STEEL, 0.5, 3)


# ---------------------------------------------------------------------------
# Canisters, cradles, aerials, vents and work lamps
# ---------------------------------------------------------------------------

def rooftop_equipment():
    for s in (-1, 1):
        x = s*1.580

        # The hoops are physical galvanized restraints. The center
        # flange is the joint between the two pressed casing halves.
        profile = [
            (-0.670, 0.190),
            (-0.665, 0.211),
            (-0.648, 0.239),
            (-0.619, 0.263),
            (-0.580, 0.276),
            (-0.532, 0.280),
            (-0.313, 0.280),
            (-0.309, 0.290),
            (-0.271, 0.290),
            (-0.267, 0.280),
            (-0.055, 0.280),
            (-0.050, 0.285),
            (0.050, 0.285),
            (0.055, 0.280),
            (0.267, 0.280),
            (0.271, 0.290),
            (0.309, 0.290),
            (0.313, 0.280),
            (0.532, 0.280),
            (0.580, 0.276),
            (0.619, 0.263),
            (0.648, 0.239),
            (0.665, 0.211),
            (0.670, 0.190)
        ]
        strip_mats = {
            6: STEEL, 7: STEEL, 8: STEEL,
            10: CASING, 11: CASING, 12: CASING,
            14: STEEL, 15: STEEL, 16: STEEL
        }
        lathe((x, -14.230, 3.790), Y, profile,
              CASING, 0.3, 14+4*Q, strip_mats)

        for y in (-14.560, -13.900):
            # The saddle follows the lower cylinder arc and intersects
            # the drum by a few millimetres along its bearing surface.
            saddle = [(-0.340, 0.0), (0.340, 0.0),
                      (0.340, 0.147), (0.230, 0.147)]
            for j in range(9):
                dx = 0.195-0.390*j/8
                h = 3.790-math.sqrt(0.280**2-dx**2)-3.426+0.004
                saddle.append((dx, h))
            saddle += [(-0.230, 0.147), (-0.340, 0.147)]

            prism((x, y, 3.426), saddle, 0.049,
                  OLD, 0.3, X, Z)
            box((x, y, 3.445), (0.681, 0.083, 0.029), STEEL, 0.3)

            for dx in (-0.306, 0.306):
                bolt((x+dx, y, 3.4595), Z,
                     0.014, 0.012, IRON, 0.3, 2, True)

        for y in (-14.520, -13.940):
            front_box((x+s*0.199, y, 3.595),
                      (0.077, 0.068, 0.067), STEEL, 0.3, 0.010, 1)

        ax, ay = s*2.230, -12.750
        box((ax, ay, 3.456), (0.117, 0.167, 0.079),
            OLD, 0.3, 0.014, 1)
        lathe((ax, ay, 3.480), Z,
              [(0.000, 0.036), (0.145, 0.036),
               (0.182, 0.026), (0.505, 0.023),
               (2.094, 0.011), (2.120, 0.008)],
              WHIP, 0.2, 8+2*min(Q, 2),
              {0: STEEL, 1: STEEL, 2: OLD})
        for z in (3.547, 3.628):
            cylinder((ax, ay, z), Z, 0.025, 0.044,
                     IRON, 0.3, 8)
        beam((s*2.216, -12.918, 3.428),
             (ax, ay, 3.660), 0.027, 0.029, STEEL, 0.3, X)

        # Side ventilation housings with integral mounting feet.
        side_box((s*2.210, -15.640, 3.570),
                 (0.265, 0.450, 0.250), OLD, 0.3, 0.044, 2,
                 0.005 if Q >= 2 else 0.0)
        box((s*2.205, -15.640, 3.442),
            (0.246, 0.381, 0.043), STEEL, 0.3)
        lathe((s*2.335, -15.640, 3.570), X*s,
              [(-0.031, 0.095), (0.041, 0.095),
               (0.053, 0.085), (0.058, 0.073)],
              STEEL, 0.3, 12+2*min(Q, 2),
              {1: OLD}, (STEEL, DARK))
        for dz in (-0.035, 0.0, 0.035):
            side_box((s*2.395, -15.640, 3.570+dz),
                     (0.012, 0.124, 0.010), OLD, 0.3)

        front_box((s*1.630, -16.030, 3.590),
                  (0.660, 0.130, 0.180), IRON, 0.3, 0.025, 2,
                  0.005 if Q >= 2 else 0.0)

        for dx in (-0.252, 0.252):
            box((s*1.630+dx, -16.028, 3.479),
                (0.044, 0.103, 0.104), STEEL, 0.3)
            bolt((s*1.630+dx, -16.080, 3.476), -Y,
                 0.010, 0.008, IRON, 0.3, 2)

        for xx in (1.390, 1.510, 1.630, 1.750, 1.870):
            lathe((s*xx, -16.096, 3.590), -Y,
                  [(-0.008, 0.054), (0.014, 0.054),
                   (0.023, 0.045)],
                  STEEL, 0.3, 8+2*min(Q, 2),
                  {1: IRON}, (IRON, LENS))

    for x in (-1.840, 0.0, 1.840):
        front_box((x, -15.900, 3.530),
                  (0.330, 0.180, 0.200), OLD, 0.3, 0.025, 2)
        front_box((x, -15.999, 3.530),
                  (0.288, 0.029, 0.148), IRON, 0.3, 0.016, 1)
        front_box((x, -16.017, 3.530),
                  (0.249, 0.012, 0.112), LENS, 0.3, 0.013, 1)
        box((x, -15.936, 3.628),
            (0.350, 0.210, 0.021), TRIM, 0.3, 0.009, 1)
        for dx in (-0.118, 0.118):
            bolt((x+dx, -15.811, 3.486), Y,
                 0.009, 0.007, STEEL, 0.3, 3)


# ---------------------------------------------------------------------------
# Adaptive radial resolution and hardware allocation
# ---------------------------------------------------------------------------

def build(level):
    global Q
    Q = level
    reset_geometry()
    lower_house()
    windows()
    interior()
    doors()
    stairs()
    exterior()
    aft_stations()
    roof()
    rooftop_equipment()


# Reserve geometry for the high-priority window, stair and hinge fixings.
# Increasing quality spends additional triangles on curved silhouettes.
for level in (3, 2, 1, 0):
    build(level)
    essential = sum(20 for item in BOLTS if item[0] <= 1)
    essential += sum(4*item[6]-4 for item in EXTRAS if item[0] == 0)
    if triangle_count+essential <= LIMIT:
        break

if triangle_count > LIMIT:
    raise RuntimeError("Structural geometry exceeds the triangle allowance")

rng = random.Random(186061)

for priority, a, b, radius, mat, detail, sides in sorted(
        EXTRAS, key=lambda q: q[0]):
    cost = 4*sides-4
    if triangle_count+cost <= LIMIT:
        rod(a, b, radius, mat, detail, sides)

queue = [(entry[0], rng.random(), entry) for entry in BOLTS]
queue.sort(key=lambda item: (item[0], item[1]))

placed = []
for priority, key, entry in queue:
    _, p, normal, r, length, m, detail, washer = entry
    p = vec(p)
    normal = vec(normal).normalized()

    if triangle_count+20 > LIMIT:
        break

    # Individual rotation of hexagonal heads breaks alignment between
    # fasteners without disturbing their nominal engineering positions.
    u, v, n = basis(normal)
    angle = rng.uniform(0.0, PI/3.0)
    outline = [
        (r*math.cos(angle+TAU*i/6), r*math.sin(angle+TAU*i/6))
        for i in range(6)
    ]
    prism(p+normal*((length-0.0025)*0.5), outline, length+0.0025,
          m, detail, u, v, False)
    placed.append(entry)

# Solid stamped washers under the exposed fasteners.
washer_queue = [(0 if e[7] else 1, e[0], rng.random(), e)
                for e in placed]
washer_queue.sort(key=lambda item: (item[0], item[1], item[2]))

for required, priority, key, entry in washer_queue:
    _, p, normal, r, length, m, detail, washer = entry
    if triangle_count+28 > LIMIT:
        break
    p, normal = vec(p), vec(normal).normalized()
    rod(p-normal*0.0015, p+normal*0.0025,
        r*1.39, IRON if m == STEEL else STEEL, detail, 8)

# Use any remaining capacity on physically supported fasteners along
# the interior framing and deckhead, avoiding raised decorative marks.
reserve = []
for s in (-1, 1):
    for y in (-15.76, -15.34, -14.90, -14.47,
              -14.03, -13.61, -13.17, -12.80):
        reserve.append(((s*2.057, y, 1.143), -X*s,
                        0.007, 0.004, BRASS, 1.0))
    for y in (-15.915, -15.132, -14.280, -13.430, -12.654):
        reserve.append(((s*1.96, y, 3.229), -Z,
                        0.009, 0.006, STEEL, 0.5))

for x in (-1.87, -1.49, -1.11, -0.74, -0.37,
          0.0, 0.37, 0.74, 1.11, 1.49, 1.87):
    reserve.append(((x, -15.8975, 1.144), Y,
                    0.007, 0.004, BRASS, 1.0))

rng.shuffle(reserve)
for p, n, r, length, m, d in reserve:
    if triangle_count+20 > LIMIT:
        break
    p, n = vec(p), vec(n).normalized()
    rod(p-n*0.002, p+n*length, r, m, d, 6, smooth=False)

assert triangle_count <= LIMIT


# ---------------------------------------------------------------------------
# Final static mesh and texture-packing attributes
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(V, [], F)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

mesh.polygons.foreach_set("material_index", FM)
mesh.polygons.foreach_set("use_smooth", FS)

detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE')
detail_attr.data.foreach_set("value", FD)

stock_attr = mesh.attributes.new(
    name="stock", type='FLOAT_VECTOR', domain='POINT')
stock_attr.data.foreach_set("vector", [a for p in STOCK for a in p])

half_attr = mesh.attributes.new(
    name="stock_half", type='FLOAT_VECTOR', domain='POINT')
half_attr.data.foreach_set("vector", [a for p in HALF for a in p])

# Each part is a closed shell, including thin formed sections. Recalculate
# the connected shells independently to handle mirrored construction.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

sharp_limit = math.radians(51.0)

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        edge.smooth = False
        continue
    f0, f1 = edge.link_faces
    if not f0.smooth or not f1.smooth:
        edge.smooth = False
    else:
        edge.smooth = edge.calc_face_angle(0.0) < sharp_limit

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final mesh exceeds 30,000 triangles")

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
