import bpy
import math
import random
from mathutils import Vector, Quaternion

# BLUE HERON - trawl winch hydraulic power unit.
# Fixed ship coordinates, metres, Z up.
# The remote fenders, lever assembly and sign are deliberately omitted.
# All fabricated components are closed solids in one static mesh.
# Materials and face priorities are intended for a single 1024 bake.

SEED = 18669
random.seed(SEED)
rng = random.Random(SEED)

NAME = "HeronWinchPower"
LIMIT = 12000
PI = math.pi
TAU = 2.0 * PI
V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))

COOLER = (0.44, 0.04, 0.44)
COOLER_SIZE = (3.25, 0.04, 0.57)
CORE_CENTRE = (0.44, 0.07, 0.52)
HEADER_CENTRE = (0.44, 0.07, 0.25)
DRIVE = (0.95, -1.07, 1.15)
RAIL_LEVELS = (0.38, 0.90)
POST_Y = (-0.57, -1.52)

PUMP_STUDS = [
    (-1.07, 1.00), (-0.98, 1.03),
    (-0.93, 1.10), (-0.93, 1.20),
    (-0.98, 1.27), (-1.07, 1.30),
    (-1.16, 1.27), (-1.21, 1.20),
    (-1.21, 1.10), (-1.16, 1.03),
]

RISERS = [
    ((0.81, -0.92, 1.08), (0.79, -0.96, 0.92),
     (0.77, -0.99, 0.78), (0.73, -1.06, 0.58)),
    ((0.81, -1.05, 1.08), (0.79, -1.09, 0.92),
     (0.77, -1.12, 0.78), (0.73, -1.19, 0.58)),
]

VALVE_CENTRES = (-1.091, -1.221, -1.351)

# ---------------------------------------------------------------------
# Spatially coherent weathering.
#
# fabrication_u and fabrication_v contain distances in metres from
# individual plate boundaries. The service attribute carries weld,
# accumulated dirt and contact-wear weights.
# ---------------------------------------------------------------------

materials = []
material_indices = {}

# Each entry describes a physical source of corrosion.
# Horizontal coordinate index, horizontal centre, source height,
# run length, initial half-width and strength.
RUST_SOURCES = {
    "Tank": [
        (1, -1.155, 0.743, 0.127, 0.014, 0.86),
        (1, -0.800, 0.743, 0.083, 0.012, 0.62),
        (1, -1.156, 0.581, 0.113, 0.012, 0.75),
        (1, -1.320, 0.767, 0.194, 0.015, 0.87),
        (1, -1.417, 0.850, 0.166, 0.019, 0.65),
        (1, -0.669, 0.850, 0.113, 0.015, 0.54),
        (1, -1.184, 0.850, 0.072, 0.011, 0.47),
    ],
    "Cooler": [
        (0, -1.112, 0.621, 0.183, 0.016, 0.87),
        (0, -0.984, 0.621, 0.091, 0.012, 0.61),
        (0, -1.112, 0.291, 0.084, 0.014, 0.73),
        (0, 1.864, 0.621, 0.147, 0.018, 0.74),
        (0, 1.992, 0.291, 0.114, 0.013, 0.89),
        (0, -0.909, 0.684, 0.312, 0.017, 0.68),
        (0, -0.455, 0.677, 0.203, 0.011, 0.44),
        (0, 1.335, 0.671, 0.159, 0.015, 0.55),
        (0, 1.789, 0.681, 0.257, 0.019, 0.78),
        (0, -0.198, 0.298, 0.101, 0.011, 0.74),
        (0, 1.078, 0.298, 0.093, 0.012, 0.71),
    ],
    "Frame": [
        (1, -1.520, 0.880, 0.267, 0.017, 0.72),
        (1, -0.570, 0.885, 0.192, 0.017, 0.61),
        (1, -1.520, 0.380, 0.206, 0.020, 0.89),
        (1, -0.570, 0.380, 0.157, 0.014, 0.77),
        (1, -1.345, 0.911, 0.129, 0.015, 0.64),
        (1, -0.801, 0.910, 0.089, 0.013, 0.53),
    ],
    "Drive": [
        (1, -1.210, 1.200, 0.139, 0.011, 0.61),
        (1, -0.980, 1.270, 0.151, 0.012, 0.58),
        (1, -1.160, 1.030, 0.077, 0.013, 0.69),
        (1, -1.070, 1.300, 0.112, 0.010, 0.42),
    ],
    "Guard": [
        (0, 0.785, 1.366, 0.206, 0.015, 0.79),
        (0, 1.117, 1.336, 0.164, 0.013, 0.67),
        (0, 0.798, 1.119, 0.142, 0.014, 0.81),
        (0, 1.106, 1.112, 0.127, 0.012, 0.73),
    ],
    "Filter": [
        (1, -1.335, 0.396, 0.106, 0.009, 0.47),
        (1, -1.157, 0.396, 0.082, 0.010, 0.53),
    ],
}

# Oil is concentrated around actual hydraulic joints and drains.
OIL_SOURCES = [
    (1, -1.319, 0.519, 0.108, 0.025, 0.78),
    (1, -1.307, 0.438, 0.252, 0.032, 0.98),
    (1, -0.744, 0.429, 0.130, 0.022, 0.75),
    (1, -1.191, 0.426, 0.183, 0.027, 0.83),
    (1, -1.091, 0.655, 0.177, 0.025, 0.91),
    (1, -1.351, 0.662, 0.145, 0.023, 0.84),
    (1, -0.704, 0.925, 0.115, 0.033, 0.54),
]


def make_material(name, base, metal, roughness, kind="paint", wear=1.0):
    mat = bpy.data.materials.new(NAME + "_" + name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)
    mat.metallic = metal
    mat.roughness = roughness

    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links
    rows = {}

    def node(node_type, column=0):
        n = nodes.new(node_type)
        row = rows.get(column, 0)
        rows[column] = row + 1
        n.location = (column * 205, -row * 185)
        return n

    def put(socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, Vector)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            links.new(value, socket)

    def op(operation, a, b=None, col=4, clamp=False):
        n = node("ShaderNodeMath", col)
        n.operation = operation
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b, col=4):
        return op('ADD', a, b, col)

    def sub(a, b, col=4):
        return op('SUBTRACT', a, b, col)

    def mul(a, b, col=4):
        return op('MULTIPLY', a, b, col)

    def minimum(a, b, col=4):
        return op('MINIMUM', a, b, col)

    def maximum(a, b, col=4):
        return op('MAXIMUM', a, b, col)

    def absolute(a, col=4):
        return op('ABSOLUTE', a, None, col)

    def clamp01(a, col=5):
        return op('MULTIPLY', a, 1.0, col, True)

    def ramp(a, start, end, col=5):
        return op('MULTIPLY', sub(a, start, col - 1),
                  1.0 / (end - start), col, True)

    def mix(a, b, factor, col=10):
        n = node("ShaderNodeMixRGB", col)
        n.blend_type = 'MIX'
        n.use_clamp = False
        put(n.inputs[0], factor)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def scale_color(c, factor):
        return tuple(max(0.0, min(1.0, v * factor)) for v in c)

    def vector_op(operation, a, b, col=1):
        n = node("ShaderNodeVectorMath", col)
        n.operation = operation
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def separate(vector, col=1):
        n = node("ShaderNodeSeparateXYZ", col)
        put(n.inputs[0], vector)
        return tuple(n.outputs[i] for i in range(3))

    def noise(vector, scale, detail=3.0, rough=0.61,
              distortion=0.12, col=2):
        n = node("ShaderNodeTexNoise", col)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], vector)
        put(n.inputs["Scale"], scale)
        put(n.inputs["Detail"], detail)
        put(n.inputs["Roughness"], rough)
        put(n.inputs["Distortion"], distortion)
        return n.outputs["Fac"]

    def attribute(name):
        n = node("ShaderNodeAttribute", 0)
        n.attribute_name = name
        return n.outputs["Vector"]

    tc = node("ShaderNodeTexCoord", 0)
    obj = tc.outputs["Object"]
    xyz = separate(obj)
    x, y, z = xyz

    # Multiple spatial scales preserve coherent variation across parts.
    macro = noise(obj, 1.75, 3.6, 0.59, 0.21)
    weather = noise(obj, 6.8, 4.2, 0.65, 0.19)
    flake = noise(obj, 40.0, 3.1, 0.66, 0.16)
    grain = noise(obj, 151.0, 2.3, 0.59, 0.07)
    fine = noise(obj, 324.0, 1.8, 0.56, 0.02)

    vertical_vector = vector_op('MULTIPLY', obj, (1.0, 1.0, 0.135))
    vertical = noise(vertical_vector, 30.0, 3.5, 0.64, 0.24)

    def boundary_distance(attr_name):
        vec = attribute(attr_name)
        a, b, c = separate(vec)
        planar = vector_op('MULTIPLY', vec, (1.0, 1.0, 0.0))
        length = node("ShaderNodeVectorMath", 2)
        length.operation = 'LENGTH'
        put(length.inputs[0], planar)
        return sub(c, length.outputs["Value"], 3)

    du = boundary_distance("fabrication_u")
    dv = boundary_distance("fabrication_v")
    distance = minimum(du, dv, 4)
    weld_weight, dirt_weight, rub_weight = separate(attribute("service"))

    wide_edge = ramp(distance, 0.026, 0.001, 5)
    narrow_edge = ramp(distance, 0.009, 0.0004, 5)
    corner = mul(ramp(du, 0.042, 0.003, 5),
                 ramp(dv, 0.042, 0.003, 5), 6)

    close_to_deck = ramp(z, 0.53, 0.085, 5)
    lower_panel = ramp(z, 0.76, 0.155, 5)
    edge = mul(narrow_edge, wear, 6)

    # A narrow deposited weld and its adjacent heat-affected groove.
    # The weld profile is represented in the baked normal.
    weld_distance = absolute(sub(distance, 0.0052, 5), 6)
    weld_bead = mul(ramp(weld_distance, 0.0048, 0.0004, 7),
                    weld_weight, 8)
    ripple_phase = add(
        add(mul(x, 451.0), mul(y, 513.0)),
        add(mul(z, 477.0), mul(flake, 2.3)), 6
    )
    ripple = add(0.82, mul(op('SINE', ripple_phase, None, 7),
                           0.18, 8), 9)
    weld_bead = mul(weld_bead, ripple, 10)

    weld_groove = mul(
        ramp(absolute(sub(distance, 0.010, 5), 6),
             0.0045, 0.0005, 7),
        weld_weight, 8
    )

    # Vertical runoff starts at particular fasteners, seams and ports.
    # Its width decreases along gravity and breaks irregularly near the tip.
    def runs(sources, oil=False):
        result = 0.0
        drift = mul(sub(vertical, 0.5), 0.018 if oil else 0.012, 5)
        for coord, centre, top, length, width, strength in sources:
            fall = sub(top, z, 5)
            t = mul(fall, 1.0 / length, 6)
            open_top = ramp(fall, -0.008, 0.004, 7)
            tail = ramp(add(t, mul(sub(weather, 0.5), 0.24), 7),
                        1.04, 0.66, 8)
            active = mul(open_top, tail, 9)
            centreline = add(sub(xyz[coord], centre, 5),
                             mul(drift, clamp01(t, 6), 7), 8)
            width_factor = sub(1.12, mul(clamp01(t, 6), 0.78), 7)
            radial = sub(mul(width_factor, width, 8),
                         absolute(centreline, 8), 9)
            coverage = ramp(radial, -width * 0.50,
                            width * 0.37, 10)
            mask = mul(mul(coverage, active, 11), strength, 12)
            result = maximum(result, mask, 13)
        return result

    def repaint_patch(axis_a, axis_b, ca, cb, wa, wb, strength):
        pa = mul(absolute(sub(xyz[axis_a], ca)), 1.0 / wa, 5)
        pb = mul(absolute(sub(xyz[axis_b], cb)), 1.0 / wb, 5)
        outline = maximum(pa, pb, 6)
        irregular = add(outline, mul(sub(weather, 0.5), 0.24), 7)
        return mul(ramp(irregular, 1.06, 0.87, 8), strength, 9)

    broad_tone = add(mul(macro, 0.68), mul(weather, 0.32), 5)
    tone = ramp(broad_tone, 0.25, 0.77, 6)
    color = mix(scale_color(base, 0.77),
                scale_color(base, 1.16), tone, 7)

    metallic = metal
    rough = add(roughness - 0.075, mul(weather, 0.15), 6)
    rough = add(rough, mul(sub(grain, 0.5), 0.10), 7)
    height = add(mul(grain, 0.19), mul(fine, 0.095), 6)

    if kind in ("paint", "iron", "steel"):
        dirt = add(mul(dirt_weight, 0.58),
                   mul(corner, 0.56), 7)
        dirt = add(dirt, mul(close_to_deck, 0.33), 8)
        dirt = add(dirt, mul(wide_edge, 0.19), 9)
        dirt = mul(dirt, ramp(weather, 0.24, 0.69, 7), 10)
        dirt = clamp01(dirt, 11)

        if kind == "paint":
            # Broad chalked fields, punctuated by local roller repairs.
            chalk = mul(ramp(macro, 0.35, 0.71, 6),
                        ramp(weather, 0.29, 0.70, 6), 7)
            color = mix(color, scale_color(base, 1.33),
                        mul(chalk, 0.47), 8)

            patch = 0.0
            if name == "Tank":
                patch = maximum(
                    repaint_patch(1, 2, -1.183, 0.681,
                                  0.108, 0.088, 0.82),
                    repaint_patch(1, 2, -0.780, 0.542,
                                  0.074, 0.059, 0.59), 10
                )
            elif name == "Cooler":
                patch = maximum(
                    repaint_patch(0, 2, 0.584, 0.244,
                                  0.293, 0.053, 0.84),
                    repaint_patch(0, 2, -1.061, 0.395,
                                  0.065, 0.103, 0.53), 10
                )
            elif name == "Guard":
                patch = repaint_patch(0, 1, 0.981, -1.132,
                                      0.092, 0.100, 0.57)
            elif name == "Frame":
                patch = repaint_patch(1, 2, -0.579, 0.634,
                                      0.054, 0.111, 0.56)

            repair_color = (
                base[0] * 0.91,
                base[1] * 0.97,
                base[2] * 0.91,
            )
            color = mix(color, repair_color, patch, 11)
            rough = sub(rough, mul(patch, 0.064), 11)

            # Corrosion is initiated by real discontinuities in the coating.
            edge_seed = add(mul(edge, 0.74),
                            mul(weld_weight, mul(wide_edge, 0.42)), 8)
            edge_seed = add(edge_seed, mul(corner, 0.38), 9)
            edge_seed = add(edge_seed,
                            mul(mul(dirt_weight, close_to_deck), 0.23), 10)
            breakup = add(mul(weather, 0.49), mul(flake, 0.35), 8)
            breakup = add(breakup, mul(grain, 0.16), 9)
            corrosion_field = add(mul(edge_seed, 0.59),
                                  mul(breakup, 0.74), 11)

            primer = ramp(corrosion_field, 0.660, 0.814, 12)
            rust = ramp(corrosion_field, 0.754, 0.905, 12)

            # Hand contact and polished hose abrasion expose sound metal.
            polish = mul(rub_weight,
                         ramp(add(mul(flake, 0.61),
                                  mul(weather, 0.39), 8),
                              0.445, 0.66, 9), 10)
            polish = mul(polish,
                         add(0.20, mul(narrow_edge, 0.80)), 11)
            polish = clamp01(polish, 12)
            rust = mul(rust, sub(1.0, mul(polish, 0.88)), 13)

            rust_color = mix(
                (0.047, 0.016, 0.006),
                (0.245, 0.069, 0.018),
                ramp(weather, 0.28, 0.72, 8), 12
            )
            rust_color = mix(rust_color, (0.326, 0.118, 0.037),
                             mul(ramp(flake, 0.49, 0.71), 0.24), 13)

            color = mix(color, (0.126, 0.091, 0.058),
                        mul(primer, 0.84), 13)
            color = mix(color, rust_color, rust, 14)

            if name in RUST_SOURCES:
                runoff = runs(RUST_SOURCES[name])
                runoff = mul(runoff,
                              add(0.49, mul(vertical, 0.68)), 14)
                color = mix(color, (0.156, 0.053, 0.016),
                            mul(runoff, 0.61), 15)
                rough = add(rough, mul(runoff, 0.108), 15)

            color = mix(color, (0.295, 0.329, 0.331), polish, 16)
            metallic = add(metal, mul(polish, 0.82), 16)
            rough = add(rough, mul(rust, 0.22), 16)
            rough = sub(rough, mul(polish, 0.22), 17)
            height = sub(height, mul(primer, 0.21), 12)
            height = sub(height, mul(rust, 0.15), 13)
            height = add(height, mul(weld_bead, 0.83), 14)
            height = sub(height, mul(weld_groove, 0.175), 15)

            # Subtle panel breathing between restrained welded margins.
            panel_interior = mul(ramp(du, 0.006, 0.085),
                                 ramp(dv, 0.006, 0.074), 8)
            oilcan = mul(panel_interior,
                         add(0.46, mul(macro, 0.54)), 10)
            height = sub(height, mul(oilcan, 0.39), 16)

        else:
            exposed_edge = mul(edge, 0.54, 8)
            oxide_field = add(exposed_edge,
                              add(mul(weather, 0.43),
                                  mul(flake, 0.32)), 9)
            oxide = ramp(oxide_field,
                         0.662 if kind == "iron" else 0.789,
                         0.855 if kind == "iron" else 0.960, 10)
            oxide = mul(oxide, 0.89 if kind == "iron" else 0.41, 11)
            contact = mul(rub_weight, ramp(flake, 0.29, 0.65), 10)
            oxide = mul(oxide, sub(1.0, mul(contact, 0.77)), 12)

            color = mix(color, (0.132, 0.040, 0.012), oxide, 12)
            color = mix(color, scale_color(base, 1.23),
                        mul(contact, 0.54), 13)
            metallic = sub(metal, mul(oxide, 0.61), 13)
            rough = add(rough, mul(oxide, 0.292), 13)
            rough = sub(rough, mul(contact, 0.105), 14)
            height = add(height, mul(oxide, 0.18), 13)
            height = add(height, mul(weld_bead, 0.59), 14)

        # Grime sits in corners, saddle joints and near the deck.
        color = mix(color, (0.026, 0.029, 0.022),
                    mul(dirt, 0.48), 17)
        rough = add(rough, mul(dirt, 0.093), 18)

        # Salt blooms stay concentrated in sheltered low areas.
        salt_home = add(mul(lower_panel, 0.35),
                        add(mul(wide_edge, 0.34),
                            mul(dirt_weight, 0.33)), 9)
        salt_field = mul(ramp(weather, 0.49, 0.682),
                         ramp(grain, 0.415, 0.668), 9)
        salt = mul(salt_home, salt_field, 12)
        color = mix(color, (0.499, 0.523, 0.473),
                    mul(salt, 0.27), 18)
        rough = add(rough, mul(salt, 0.135), 19)
        height = add(height, mul(salt, 0.13), 17)

        if name in ("Tank", "Frame", "Iron", "Steel", "Drive", "Filter"):
            oil = runs(OIL_SOURCES, True)
            oil = mul(oil, add(0.56, mul(vertical, 0.53)), 15)
            oil = mul(oil, ramp(z, 0.983, 0.731), 16)
            if name == "Frame":
                puddle = mul(ramp(z, 0.207, 0.157),
                             ramp(weather, 0.38, 0.64), 13)
                oil = maximum(oil, mul(puddle, 0.73), 17)
            oil = clamp01(oil, 18)
            color = mix(color, (0.019, 0.018, 0.010),
                        mul(oil, 0.68), 19)
            rough = sub(rough, mul(oil, 0.255), 20)
            height = add(height, mul(oil, 0.052), 18)

    elif kind == "rubber":
        # Slightly oxidised hose covers with intermittent scuffing.
        rubber_field = add(mul(weather, 0.68), mul(flake, 0.32), 7)
        scuff = mul(ramp(rubber_field, 0.47, 0.704, 8),
                    add(0.14, mul(rub_weight, 0.86)), 9)
        color = mix(color, (0.052, 0.057, 0.052),
                    mul(scuff, 0.73), 10)
        color = mix(color, (0.008, 0.009, 0.007),
                    mul(narrow_edge, 0.32), 11)
        rough = sub(rough, mul(scuff, 0.12), 11)
        height = add(mul(grain, 0.37), mul(fine, 0.24), 10)
        height = add(height, mul(scuff, 0.08), 11)

    elif kind == "brass":
        oxide = mul(ramp(weather, 0.42, 0.69),
                    ramp(flake, 0.42, 0.70), 8)
        oxide = mul(oxide, sub(1.0, mul(rub_weight, 0.74)), 9)
        color = mix(color, (0.038, 0.092, 0.074),
                    mul(oxide, 0.71), 10)
        metallic = sub(metal, mul(oxide, 0.51), 11)
        rough = add(rough, mul(oxide, 0.22), 11)

    elif kind == "core":
        # Dark corrugated exchanger material beneath the real louvres.
        phase = add(mul(x, 718.0), mul(weather, 0.57), 6)
        flute = ramp(op('SINE', phase, None, 7), -0.91, 0.86, 8)
        color = mix((0.009, 0.013, 0.014),
                    (0.063, 0.082, 0.080), flute, 9)
        fouling = mul(ramp(weather, 0.438, 0.667),
                      add(0.34, mul(lower_panel, 0.66)), 9)
        color = mix(color, (0.077, 0.053, 0.028),
                    mul(fouling, 0.41), 10)
        height = add(mul(flute, 0.72), mul(grain, 0.16), 10)

    elif kind == "oil":
        color = mix(scale_color(base, 0.82), scale_color(base, 1.12),
                    weather, 8)
        height = mul(grain, 0.045, 8)

    # Thin uneven films of water on the exposed equipment.
    if kind not in ("oil", "core"):
        wet = mul(ramp(macro, 0.484, 0.692),
                  ramp(vertical, 0.356, 0.638), 13)
        wet = mul(wet, 0.61 if kind == "rubber" else 1.0, 14)
        color = mix(color, scale_color(base, 0.49),
                    mul(wet, 0.16), 21)
        rough = sub(rough, mul(wet, 0.139), 21)

    rough = maximum(rough, 0.105, 22)
    rough = minimum(rough, 0.915, 23)
    metallic = clamp01(metallic, 22)

    bump = node("ShaderNodeBump", 23)
    put(bump.inputs["Strength"],
        0.46 if kind == "paint" else
        0.34 if kind in ("iron", "core") else
        0.09 if kind == "oil" else 0.25)
    put(bump.inputs["Distance"],
        0.00165 if kind == "paint" else
        0.00097 if kind in ("iron", "core") else 0.00033)
    put(bump.inputs["Height"], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 24)
    put(bsdf.inputs["Base Color"], color)
    put(bsdf.inputs["Metallic"], metallic)
    put(bsdf.inputs["Roughness"], rough)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])

    output = node("ShaderNodeOutputMaterial", 25)
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    material_indices[name] = len(materials)
    materials.append(mat)


make_material("Tank",   (0.063, 0.158, 0.139), 0.045, 0.485, "paint", 0.98)
make_material("Frame",  (0.047, 0.081, 0.089), 0.055, 0.516, "paint", 1.14)
make_material("Drive",  (0.036, 0.088, 0.112), 0.055, 0.475, "paint", 1.00)
make_material("Guard",  (0.392, 0.218, 0.061), 0.040, 0.492, "paint", 1.09)
make_material("Filter", (0.493, 0.476, 0.375), 0.035, 0.481, "paint", 0.81)
make_material("Cooler", (0.132, 0.189, 0.179), 0.045, 0.511, "paint", 1.04)
make_material("Iron",   (0.090, 0.108, 0.109), 0.660, 0.489, "iron", 1.02)
make_material("Steel",  (0.255, 0.290, 0.295), 0.825, 0.342, "steel", 0.74)
make_material("Zinc",   (0.345, 0.366, 0.359), 0.745, 0.394, "steel", 0.79)
make_material("Brass",  (0.322, 0.177, 0.051), 0.755, 0.377, "brass", 0.72)
make_material("Hose",   (0.012, 0.016, 0.017), 0.000, 0.549, "rubber", 0.52)
make_material("Seal",   (0.007, 0.010, 0.010), 0.000, 0.614, "rubber", 0.23)
make_material("Core",   (0.034, 0.047, 0.047), 0.610, 0.557, "core", 0.18)
make_material("Oil",    (0.185, 0.063, 0.007), 0.035, 0.209, "oil", 0.05)
make_material("Sight",  (0.027, 0.049, 0.044), 0.080, 0.195, "oil", 0.05)

# ---------------------------------------------------------------------
# Direct closed-mesh construction.
#
# Curved parts are scheduled first. Their exact triangle costs are known
# before assembly, allowing the remaining budget to be distributed by
# silhouette importance.
# ---------------------------------------------------------------------

vertices = []
polygons = []
material_ids = []
detail_values = []
loop_normals = []
attribute_u = []
attribute_v = []
service_values = []
jobs = []
triangle_total = 0

FAR = (0.0, 0.0, 1.0)
CLEAN = (0.0, 0.0, 0.0)
WELDED = (0.94, 0.23, 0.0)
LOW = (0.68, 0.80, 0.0)
JOINT = (0.0, 0.54, 0.08)
CONTACT = (0.0, 0.09, 0.93)
FASTENER = (0.0, 0.40, 0.37)


def vertex(p):
    vertices.append(tuple(p))
    return len(vertices) - 1


def face(ids, material, detail=0.5, normals=None,
         eu=None, ev=None, service=CLEAN):
    global triangle_total
    ids = tuple(ids)
    polygons.append(ids)
    material_ids.append(material_indices[material])
    detail_values.append(float(detail))
    triangle_total += len(ids) - 2

    if normals is None:
        loop_normals.extend([(0.0, 0.0, 0.0)] * len(ids))
    else:
        loop_normals.extend(tuple(n) for n in normals)

    attribute_u.extend(eu if eu is not None else [FAR] * len(ids))
    attribute_v.extend(ev if ev is not None else [FAR] * len(ids))
    service_values.extend([service] * len(ids))


def basis(axis):
    w = V(axis).normalized()
    if abs(w.z) > 0.95:
        u = (X - w * w.dot(X)).normalized()
    else:
        u = Z.cross(w).normalized()
    return u, w.cross(u).normalized(), w


def schedule(minimum, target, maximum, cost, draw, priority):
    minimum = int(minimum)
    target = max(minimum, int(target))
    maximum = max(target, int(maximum))
    jobs.append({
        "n": minimum,
        "minimum": minimum,
        "target": target,
        "maximum": maximum,
        "cost": cost,
        "draw": draw,
        "priority": float(priority),
    })


def axial(p, axis, profile, material, segments=16, detail=0.5,
          smooth=True, phase=0.0, fixed=False, side_materials=None,
          cap_materials=None, service=CLEAN, priority=1.0):
    p = V(p)
    u, v, w = basis(axis)
    profile = tuple((float(s), float(r)) for s, r in profile)
    count_rings = len(profile)
    max_radius = max(r for s, r in profile)

    def draw(n):
        directions = [
            u * math.cos(phase + TAU * i / n) +
            v * math.sin(phase + TAU * i / n)
            for i in range(n)
        ]
        rings = [
            [vertex(p + w * s + d * r) for d in directions]
            for s, r in profile
        ]

        low = profile[0][0]
        high = profile[-1][0]
        middle = (low + high) * 0.5
        half = (high - low) * 0.5

        for k in range(count_rings - 1):
            s0, r0 = profile[k]
            s1, r1 = profile[k + 1]
            ds = s1 - s0
            dr = r1 - r0
            mat = side_materials[k] if side_materials else material

            for i in range(n):
                j = (i + 1) % n
                ids = (rings[k][i], rings[k][j],
                       rings[k + 1][j], rings[k + 1][i])

                nn = None
                if smooth:
                    ni = (directions[i] * ds - w * dr).normalized()
                    nj = (directions[j] * ds - w * dr).normalized()
                    nn = (ni, nj, nj, ni)

                if abs(ds) < 1e-8:
                    centre = (r0 + r1) * 0.5
                    extent = abs(r1 - r0) * 0.5
                    eu = [(r0 - centre, 0.0, extent)] * 2
                    eu += [(r1 - centre, 0.0, extent)] * 2
                else:
                    eu = [(s0 - middle, 0.0, half)] * 2
                    eu += [(s1 - middle, 0.0, half)] * 2

                face(ids, mat, detail, nn, eu, None, service)

        for k, reverse in ((0, True), (-1, False)):
            r = profile[k][1]
            indices = list(range(n))
            if reverse:
                indices.reverse()
            mat = cap_materials[0 if k == 0 else 1] if cap_materials else material
            eu = [
                (r * math.cos(phase + TAU * i / n),
                 r * math.sin(phase + TAU * i / n), r)
                for i in indices
            ]
            face([rings[k][i] for i in indices], mat,
                 detail, None, eu, None, service)

    if fixed:
        draw(segments)
    else:
        if max_radius >= 0.145:
            minimum = 14
        elif max_radius >= 0.069:
            minimum = 10
        elif max_radius >= 0.035:
            minimum = 8
        else:
            minimum = 6

        minimum = min(minimum, segments)
        weight = priority * (0.66 + detail * 0.63)
        weight *= 1.0 + min(max_radius * 3.6, 0.88)
        schedule(minimum, segments,
                 max(segments + 2, int(segments * 1.48)),
                 lambda n: 2 * n * count_rings - 4,
                 draw, weight)


def cylinder(p, axis, length, radius, material, n=14, detail=0.5,
             service=CLEAN, priority=1.0):
    axial(p, axis, [(-length * 0.5, radius),
                    (length * 0.5, radius)],
          material, n, detail, service=service, priority=priority)


def rod(a, b, radius, material, n=12, detail=0.5,
        service=CLEAN, priority=1.0):
    a, b = V(a), V(b)
    d = b - a
    cylinder((a + b) * 0.5, d.normalized(), d.length,
             radius, material, n, detail, service, priority)


def nut(p, axis, length, radius, material="Zinc", detail=1.0,
        chamfer=False, service=FASTENER):
    h = length * 0.5
    e = min(length * 0.17, radius * 0.16)
    if chamfer:
        profile = [(-h, radius), (h - e, radius),
                   (h, radius * 0.84)]
    else:
        profile = [(-h, radius), (h, radius)]

    axial(p, axis, profile, material, 6, detail,
          smooth=False, phase=rng.uniform(0.0, PI / 3.0),
          fixed=True, service=service)


def bolt(p, axis, radius=0.014, length=0.013,
         material="Zinc", detail=1.0, chamfer=False):
    p = V(p)
    a = V(axis).normalized()
    nut(p + a * (length * 0.5 - 0.0014),
        a, length, radius, material, detail, chamfer)


def box(p, size, material, detail=0.5, corner=0.0,
        bevel=0.0, axis=2, service=CLEAN, rounded=False):
    p = V(p)
    axes = (X, Y, Z)
    u = axes[(axis + 1) % 3]
    v = axes[(axis + 2) % 3]
    w = axes[axis]
    a = size[(axis + 1) % 3] * 0.5
    b = size[(axis + 2) % 3] * 0.5
    h = size[axis] * 0.5

    c = min(corner, a * 0.83, b * 0.83)
    e = min(bevel, h * 0.42, a * 0.27, b * 0.27)

    def contour(inset):
        aa, bb = a - inset, b - inset
        if c <= 1e-8:
            return [(-aa, -bb), (aa, -bb), (aa, bb), (-aa, bb)]

        cc = min(max(c - inset * 0.58, c * 0.28),
                 aa * 0.83, bb * 0.83)

        if rounded:
            points = []
            for cx, cy, start in (
                (aa - cc, -bb + cc, -PI * 0.5),
                (aa - cc, bb - cc, 0.0),
                (-aa + cc, bb - cc, PI * 0.5),
                (-aa + cc, -bb + cc, PI),
            ):
                for j in range(3):
                    angle = start + j * PI * 0.25
                    points.append((cx + cc * math.cos(angle),
                                   cy + cc * math.sin(angle)))
            return points

        return [
            (-aa + cc, -bb), (aa - cc, -bb),
            (aa, -bb + cc), (aa, bb - cc),
            (aa - cc, bb), (-aa + cc, bb),
            (-aa, bb - cc), (-aa, -bb + cc),
        ]

    levels = [(-h, 0.0), (h, 0.0)]
    if e > 1e-8:
        levels = [(-h, e), (-h + e, 0.0),
                  (h - e, 0.0), (h, e)]

    sections = [contour(inset) for s, inset in levels]
    rings = [
        [vertex(p + u * xx + v * yy + w * s) for xx, yy in section]
        for (s, inset), section in zip(levels, sections)
    ]

    n = len(rings[0])

    def radial_normal(xx, yy, inset):
        aa, bb = a - inset, b - inset
        cc = min(max(c - inset * 0.58, c * 0.28),
                 aa * 0.83, bb * 0.83)
        xx0 = max(-aa + cc, min(aa - cc, xx))
        yy0 = max(-bb + cc, min(bb - cc, yy))
        d = u * (xx - xx0) + v * (yy - yy0)
        return d.normalized() if d.length > 1e-9 else u

    for k in range(len(rings) - 1):
        s0, s1 = levels[k][0], levels[k + 1][0]
        for i in range(n):
            j = (i + 1) % n
            ids = (rings[k][i], rings[k][j],
                   rings[k + 1][j], rings[k + 1][i])
            coords = (sections[k][i], sections[k][j],
                      sections[k + 1][j], sections[k + 1][i])

            dx = abs(coords[1][0] - coords[0][0])
            dy = abs(coords[1][1] - coords[0][1])

            if dx > dy * 1.8:
                eu = [(xx, 0.0, a) for xx, yy in coords]
            elif dy > dx * 1.8:
                eu = [(yy, 0.0, b) for xx, yy in coords]
            else:
                eu = [(0.0, 0.0, max(0.002, c * 0.36))] * 4

            ev = [(s0, 0.0, h)] * 2 + [(s1, 0.0, h)] * 2

            nn = None
            if rounded and c > 0.0:
                normals = []
                for q, (xx, yy) in enumerate(coords):
                    inset = levels[k if q < 2 else k + 1][1]
                    rn = radial_normal(xx, yy, inset)
                    if e > 0.0 and (k == 0 or k == len(rings) - 2):
                        rn = (rn + w * (-1.0 if k == 0 else 1.0)).normalized()
                    normals.append(rn)
                nn = normals

            face(ids, material, detail, nn, eu, ev, service)

    for k, reverse in ((0, True), (-1, False)):
        indices = list(range(n))
        if reverse:
            indices.reverse()
        eu = [(sections[k][i][0], 0.0, a) for i in indices]
        ev = [(sections[k][i][1], 0.0, b) for i in indices]
        face([rings[k][i] for i in indices],
             material, detail, None, eu, ev, service)


def prism(points, lo, hi, material, detail=0.5, axis=0,
          service=WELDED):
    axes = (X, Y, Z)
    u = axes[(axis + 1) % 3]
    v = axes[(axis + 2) % 3]
    w = axes[axis]

    pts = list(points)
    area = sum(
        pts[i][0] * pts[(i + 1) % len(pts)][1] -
        pts[(i + 1) % len(pts)][0] * pts[i][1]
        for i in range(len(pts))
    )
    if area < 0.0:
        pts.reverse()

    rings = [
        [vertex(u * a + v * b + w * s) for a, b in pts]
        for s in (lo, hi)
    ]
    centre_u = (min(p[0] for p in pts) + max(p[0] for p in pts)) * 0.5
    centre_v = (min(p[1] for p in pts) + max(p[1] for p in pts)) * 0.5
    hu = max(abs(p[0] - centre_u) for p in pts)
    hv = max(abs(p[1] - centre_v) for p in pts)

    eu = [(a - centre_u, 0.0, hu) for a, b in pts]
    ev = [(b - centre_v, 0.0, hv) for a, b in pts]
    face(rings[0][::-1], material, detail, None,
         eu[::-1], ev[::-1], service)
    face(rings[1], material, detail, None, eu, ev, service)

    half = (hi - lo) * 0.5
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        face((rings[0][i], rings[0][j], rings[1][j], rings[1][i]),
             material, detail, None,
             [(-half, 0.0, half)] * 2 + [(half, 0.0, half)] * 2,
             None, service)


def sweep(points, radius, material, n=12, detail=0.5,
          bend=0.045, bend_steps=4, service=CLEAN, priority=1.0):
    raw = [V(p) for p in points]
    path = [raw[0]]
    tangents = [(raw[1] - raw[0]).normalized()]

    for i in range(1, len(raw) - 1):
        a, p, b = raw[i - 1], raw[i], raw[i + 1]
        incoming = (p - a).normalized()
        outgoing = (b - p).normalized()
        angle = math.acos(max(-1.0, min(1.0, incoming.dot(outgoing))))
        normal = incoming.cross(outgoing)

        if angle < 0.024 or normal.length < 1e-8:
            continue

        normal.normalize()
        offset = min(bend * math.tan(angle * 0.5),
                     (p - a).length * 0.45,
                     (b - p).length * 0.45)
        r = offset / math.tan(angle * 0.5)
        start = p - incoming * offset
        centre = start + normal.cross(incoming) * r
        arm = start - centre

        count = max(1, int(math.ceil(bend_steps * angle / (PI * 0.5))))

        if (start - path[-1]).length > 0.00001:
            path.append(start)
            tangents.append(incoming)

        for j in range(1, count + 1):
            q = Quaternion(normal, angle * j / count)
            new_point = centre + q @ arm
            if (new_point - path[-1]).length > 0.00001:
                path.append(new_point)
                tangents.append((q @ incoming).normalized())

    path.append(raw[-1])
    tangents.append((raw[-1] - raw[-2]).normalized())

    distances = [0.0]
    for i in range(1, len(path)):
        distances.append(distances[-1] + (path[i] - path[i - 1]).length)

    def draw(count):
        u, v, unused = basis(tangents[0])
        rings = []
        normals = []

        for k, (p, tangent) in enumerate(zip(path, tangents)):
            if k:
                q = tangents[k - 1].rotation_difference(tangent)
                u = q @ u
                u = (u - tangent * u.dot(tangent)).normalized()
                v = tangent.cross(u).normalized()

            directions = [
                u * math.cos(TAU * j / count) +
                v * math.sin(TAU * j / count)
                for j in range(count)
            ]
            rings.append([vertex(p + d * radius) for d in directions])
            normals.append(directions)

        half = distances[-1] * 0.5

        for k in range(len(rings) - 1):
            for i in range(count):
                j = (i + 1) % count
                ids = (rings[k][i], rings[k][j],
                       rings[k + 1][j], rings[k + 1][i])
                nn = (normals[k][i], normals[k][j],
                      normals[k + 1][j], normals[k + 1][i])
                eu = [(distances[k] - half, 0.0, half)] * 2
                eu += [(distances[k + 1] - half, 0.0, half)] * 2
                face(ids, material, detail, nn, eu, None, service)

        face(rings[0][::-1], material, detail, service=JOINT)
        face(rings[-1], material, detail, service=JOINT)

    schedule(7, n, max(n + 3, 16),
             lambda count: 2 * count * len(path) - 4,
             draw, priority * (1.0 + detail * 0.64))


def union(p, axis, radius=0.023, length=0.062,
          material="Zinc", detail=1.0):
    p = V(p)
    a = V(axis).normalized()
    axial(p, a, [
        (-length * 0.52, radius * 0.82),
        (-length * 0.37, radius * 0.94),
        (length * 0.37, radius * 0.94),
        (length * 0.52, radius * 0.82),
    ], "Steel", 11, detail, service=JOINT, priority=0.83)
    nut(p, a, length * 0.50, radius * 1.11,
        material, detail, True)


def crimp(p, axis, r=0.024, length=0.062, detail=1.0):
    p = V(p)
    a = V(axis).normalized()
    axial(p, a, [
        (-length * 0.50, r * 0.84),
        (-length * 0.39, r),
        (length * 0.32, r),
        (length * 0.50, r * 0.88),
    ], "Zinc", 12, detail, service=(0.0, 0.24, 0.61))
    nut(p + a * length * 0.58, a,
        length * 0.36, r * 1.10, "Steel", detail, True)


def arc_shell(x0, x1, yc, zc, ri, ro, a0, a1,
              sections, material, detail=0.5,
              service=CLEAN, priority=1.0):
    def draw(count):
        rings = []
        radial = []

        for i in range(count + 1):
            angle = a0 + (a1 - a0) * i / count
            d = V((0.0, math.cos(angle), math.sin(angle)))
            radial.append(d)
            rings.append([
                vertex(V((x0, yc, zc)) + d * ri),
                vertex(V((x0, yc, zc)) + d * ro),
                vertex(V((x1, yc, zc)) + d * ro),
                vertex(V((x1, yc, zc)) + d * ri),
            ])

        hx = (x1 - x0) * 0.5
        al = (a1 - a0) * ro * 0.5
        for i in range(count):
            f, g = rings[i], rings[i + 1]
            a, b = radial[i], radial[i + 1]
            e0 = (i / count * 2.0 - 1.0) * al
            e1 = ((i + 1) / count * 2.0 - 1.0) * al

            eu = [(-hx, 0.0, hx), (-hx, 0.0, hx),
                  (hx, 0.0, hx), (hx, 0.0, hx)]
            ev = [(e0, 0.0, al), (e1, 0.0, al),
                  (e1, 0.0, al), (e0, 0.0, al)]

            face((f[1], g[1], g[2], f[2]), material,
                 detail, (a, b, b, a), eu, ev, service)

            face((f[0], f[3], g[3], g[0]), material,
                 0.25, (-a, -a, -b, -b),
                 [eu[0], eu[3], eu[2], eu[1]],
                 [ev[0], ev[3], ev[2], ev[1]],
                 (0.0, 0.48, 0.0))

            face((f[0], g[0], g[1], f[1]), material,
                 detail, None, [(0.0, 0.0, 0.0025)] * 4,
                 None, service)
            face((f[3], f[2], g[2], g[3]), material,
                 detail, None, [(0.0, 0.0, 0.0025)] * 4,
                 None, service)

        face(rings[0], material, detail, None,
             [(0.0, 0.0, 0.0025)] * 4, None, service)
        face(rings[-1][::-1], material, detail, None,
             [(0.0, 0.0, 0.0025)] * 4, None, service)

    if sections == 1:
        draw(1)
    else:
        smallest = max(1, int(math.ceil((a1 - a0) / 0.215)))
        smallest = min(smallest, sections)
        schedule(smallest, sections, max(sections + 1, int(sections * 1.52)),
                 lambda count: 8 * count + 4,
                 draw, priority * (1.0 + detail * 0.56))


# ---------------------------------------------------------------------
# Shallow oil cooler on the original bulkhead mounting plane.
# ---------------------------------------------------------------------

cx, cy, cz = COOLER

box(COOLER, COOLER_SIZE, "Cooler", 0.5,
    corner=0.024, bevel=0.0045, axis=1,
    service=(0.72, 0.30, 0.0), rounded=True)

for side in (-1, 1):
    yy = cy + side * 0.0245

    box((cx, yy, CORE_CENTRE[2]), (2.668, 0.015, 0.313),
        "Core", 0.5, corner=0.011, axis=1,
        service=(0.0, 0.39, 0.0))

    for z in (0.357, 0.683):
        box((cx, cy + side * 0.031, z),
            (2.726, 0.018, 0.024),
            "Cooler", 0.5, service=WELDED)

    for xx in (-0.909, 1.789):
        box((xx, cy + side * 0.030, 0.520),
            (0.035, 0.019, 0.339),
            "Cooler", 0.5, service=WELDED)

    # Inclined pressed louvres anchored in the core and end cheeks.
    for i in range(10):
        zz = 0.382 + i * 0.0306
        inner = cy + side * 0.0295
        outer = cy + side * 0.0420
        profile = [
            (inner, zz - 0.0067),
            (outer, zz - 0.0034),
            (outer, zz + 0.0054),
            (inner, zz + 0.0071),
        ]
        prism(profile, -0.893, 1.773, "Iron", 0.5, axis=0,
              service=(0.0, 0.32, 0.02))

    for xx in (-0.455, 0.44, 1.335):
        box((xx, cy + side * 0.040, 0.519),
            (0.018, 0.012, 0.307), "Cooler", 0.5,
            service=(0.52, 0.24, 0.01))

for xx in (-1.048, 1.928):
    box((xx, cy, 0.445), (0.241, 0.053, 0.523),
        "Cooler", 0.5, corner=0.021, bevel=0.004,
        axis=1, service=WELDED, rounded=True)

    for side in (-1, 1):
        box((xx, cy + side * 0.0285, 0.456),
            (0.178, 0.012, 0.377), "Frame", 0.5,
            corner=0.014, axis=1, service=JOINT)

        for zz in (0.291, 0.621):
            for dx in (-0.064, 0.064):
                bolt((xx + dx, cy + side * 0.0335, zz),
                     Y * side, 0.012, 0.011, "Zinc", 0.5)

box((HEADER_CENTRE[0], 0.065, HEADER_CENTRE[2]),
    (1.35, 0.025, 0.16), "Cooler", 0.5,
    corner=0.017, bevel=0.003, axis=1,
    service=(0.75, 0.51, 0.0))

box((0.44, 0.017, 0.25), (1.354, 0.019, 0.145),
    "Cooler", 0.5, corner=0.014, axis=1,
    service=(0.55, 0.47, 0.0))

for xx in (-0.198, 1.078):
    for zz in (0.202, 0.298):
        bolt((xx, 0.0085, zz), -Y, 0.011, 0.010, "Zinc", 0.5)

# The two return tubes penetrate both adjacent tanks. Their clamps
# bridge directly into the cooler backing plate.
for x0, x1, zz in (
    (-1.046, -0.211, 0.241),
    (1.089, 1.927, 0.270),
):
    rod((x0, 0.007, zz), (x1, 0.007, zz), 0.0135,
        "Steel", 12, 0.5, service=(0.0, 0.36, 0.08))

    for xx in (x0 + 0.049, x1 - 0.049):
        nut((xx, 0.007, zz), X, 0.046, 0.0198,
            "Zinc", 0.5)

    for f in (0.30, 0.71):
        xx = x0 + f * (x1 - x0)
        box((xx, 0.010, zz), (0.033, 0.035, 0.048),
            "Frame", 0.5, corner=0.005, axis=0, service=JOINT)
        bolt((xx, -0.006, zz), -Y, 0.0085, 0.0055, "Zinc", 0.5)

# ---------------------------------------------------------------------
# Power-pack feet, tube frame and folded spill tray.
# ---------------------------------------------------------------------

for yy in POST_Y:
    box((0.97, yy, 0.079), (0.348, 0.128, 0.038),
        "Frame", 0.5, corner=0.018, bevel=0.004,
        service=(0.72, 0.96, 0.11))

    box((0.97, yy, 0.102), (0.132, 0.106, 0.027),
        "Iron", 0.3, corner=0.011, service=LOW)

    for xx in (0.837, 1.103):
        cylinder((xx, yy, 0.102), Z, 0.011, 0.024,
                 "Steel", 12, 0.5, service=JOINT)
        bolt((xx, yy, 0.106), Z, 0.019, 0.020,
             "Zinc", 0.5, True)

    cylinder((0.97, yy, 0.50), Z, 0.84, 0.045,
             "Frame", 20, 0.5,
             service=(0.71, 0.34, 0.12), priority=1.20)

    for zz in (0.128, 0.879):
        cylinder((0.97, yy, zz), Z, 0.040, 0.052,
                 "Iron", 16, 0.5, service=WELDED)

for zz in RAIL_LEVELS:
    cylinder((0.97, -1.04, zz), Y, 0.95, 0.045,
             "Frame", 20, 0.5,
             service=(0.82, 0.36, 0.13), priority=1.13)

box((0.967, -1.045, 0.150), (0.380, 1.079, 0.019),
    "Frame", 0.3, corner=0.017, service=LOW)

for xx in (0.785, 1.149):
    box((xx, -1.045, 0.174), (0.016, 1.056, 0.052),
        "Frame", 0.5, corner=0.0045, axis=1,
        service=(0.88, 0.81, 0.09))

for yy in (-1.574, -0.516):
    box((0.967, yy, 0.174), (0.356, 0.019, 0.052),
        "Frame", 0.5, service=LOW)

for yy in (-1.451, -0.637):
    box((0.967, yy, 0.139), (0.342, 0.055, 0.025),
        "Iron", 0.25, service=LOW)

for yy, sign in ((-1.52, 1.0), (-0.57, -1.0)):
    for xx in (0.921, 1.010):
        prism([(yy, 0.155), (yy + sign * 0.108, 0.155),
               (yy, 0.274)], xx, xx + 0.014, "Frame", 0.3,
              service=LOW)

# ---------------------------------------------------------------------
# Oil reservoir, sealed inspection hatch and protected level window.
# ---------------------------------------------------------------------

box((0.970, -1.045, 0.630), (0.337, 0.807, 0.406),
    "Tank", 1.0, corner=0.026, bevel=0.009,
    service=(0.92, 0.22, 0.02), rounded=True)

for yy in (-1.35, -0.735):
    box((0.97, yy, 0.425), (0.306, 0.072, 0.042),
        "Frame", 0.3, corner=0.007, service=WELDED)

box((0.970, -1.045, 0.834), (0.345, 0.817, 0.013),
    "Seal", 0.5, corner=0.023, service=JOINT)

box((0.970, -1.045, 0.849), (0.351, 0.825, 0.023),
    "Tank", 1.0, corner=0.025, bevel=0.004,
    service=(0.61, 0.29, 0.12), rounded=True)

for xx in (0.822, 1.118):
    for yy in (-1.424, -1.191, -0.899, -0.666):
        bolt((xx, yy, 0.859), Z, 0.012, 0.013, "Zinc", 0.5)

# Flat unmarked service surface for subsequent decal placement.
box((1.141, -0.978, 0.662), (0.012, 0.423, 0.222),
    "Seal", 0.5, corner=0.019, axis=0, service=JOINT)

box((1.152, -0.978, 0.662), (0.018, 0.409, 0.209),
    "Tank", 1.0, corner=0.018, bevel=0.003,
    axis=0, service=(0.18, 0.17, 0.07), rounded=True)

for yy in (-1.156, -0.800):
    for zz in (0.581, 0.743):
        bolt((1.160, yy, zz), X, 0.012, 0.012,
             "Zinc", 1.0, True)

gy = -1.319

box((1.145, gy, 0.643), (0.024, 0.087, 0.295),
    "Iron", 1.0, corner=0.013, bevel=0.003,
    axis=0, service=JOINT)

box((1.159, gy, 0.643), (0.011, 0.049, 0.219),
    "Seal", 1.0, corner=0.005, axis=0, service=JOINT)

# Opaque dark cavity and amber level column, without a gauge face.
box((1.1655, gy, 0.608), (0.007, 0.031, 0.143),
    "Oil", 1.0, corner=0.004, axis=0)

box((1.165, gy, 0.714), (0.006, 0.031, 0.071),
    "Sight", 1.0, corner=0.003, axis=0)

for yy in (gy - 0.0305, gy + 0.0305):
    box((1.166, yy, 0.643), (0.015, 0.012, 0.226),
        "Zinc", 1.0, corner=0.003, axis=2,
        service=(0.0, 0.14, 0.54))

for zz in (0.519, 0.767):
    cylinder((1.161, gy, zz), X, 0.026, 0.025,
             "Zinc", 14, 1.0, service=JOINT)
    bolt((1.173, gy, zz), X, 0.014, 0.012,
         "Steel", 1.0, True)

# Filler and breather assembly.
filler = V((1.066, -0.704, 0.855))

axial(filler, Z, [
    (0.000, 0.048),
    (0.017, 0.048),
    (0.024, 0.034),
    (0.061, 0.034),
    (0.067, 0.041),
], "Iron", 18, 1.0, service=(0.58, 0.48, 0.14))

axial(filler, Z, [
    (0.059, 0.045),
    (0.068, 0.054),
    (0.098, 0.054),
    (0.108, 0.046),
    (0.111, 0.036),
], "Zinc", 22, 1.0, service=CONTACT, priority=1.23)

box((1.066, -0.704, 0.972), (0.084, 0.022, 0.017),
    "Iron", 1.0, corner=0.005, bevel=0.002,
    service=CONTACT)

# Drain boss and captive plug.
axial((1.065, -1.307, 0.438), -Z, [
    (0.000, 0.034),
    (0.027, 0.034),
    (0.035, 0.022),
    (0.080, 0.022),
], "Iron", 14, 0.5, service=(0.36, 0.85, 0.08))

nut((1.065, -1.307, 0.358), Z, 0.032, 0.027,
    "Brass", 0.5, True)

cylinder((1.065, -1.307, 0.334), Z, 0.027, 0.017,
         "Steel", 11, 0.3, service=JOINT)

# Bent return line beneath the reservoir.
sweep([
    (1.068, -0.744, 0.448),
    (1.068, -0.744, 0.292),
    (1.068, -1.191, 0.292),
    (1.068, -1.191, 0.442),
], 0.018, "Steel", 13, 0.5, 0.055, 5,
    service=(0.0, 0.31, 0.17), priority=1.12)

for yy in (-0.744, -1.191):
    union((1.068, yy, 0.401), Z, 0.026, 0.060, "Zinc", 0.5)

for yy in (-0.866, -1.079):
    # The web reaches the lower frame rail, with a solid saddle at its toe.
    box((1.018, yy, 0.327), (0.127, 0.032, 0.076),
        "Frame", 0.3, corner=0.005, axis=1, service=WELDED)
    box((1.068, yy, 0.293), (0.055, 0.034, 0.049),
        "Iron", 0.5, corner=0.008, axis=1, service=JOINT)
    bolt((1.094, yy, 0.293), X, 0.010, 0.009, "Zinc", 0.5)

# ---------------------------------------------------------------------
# Compact return filtration within the power-pack frame.
# The remote buoy/fender coordinates are intentionally unused.
# ---------------------------------------------------------------------

box((0.852, -1.245, 0.408), (0.122, 0.352, 0.056),
    "Iron", 0.5, corner=0.012, bevel=0.004,
    service=(0.38, 0.62, 0.08))

for yy in (-1.335, -1.157):
    axial((0.849, yy, 0.0), Z, [
        (0.196, 0.043),
        (0.202, 0.052),
        (0.214, 0.057),
        (0.359, 0.057),
        (0.369, 0.059),
    ], "Filter", 20, 0.5,
        service=(0.0, 0.38, 0.04), priority=1.12)

    axial((0.849, yy, 0.0), Z, [
        (0.364, 0.058),
        (0.374, 0.062),
        (0.393, 0.062),
    ], "Iron", 16, 0.5,
        side_materials=("Seal", "Iron"), service=JOINT)

    nut((0.849, yy, 0.197), Z, 0.015, 0.018,
        "Zinc", 0.5, True)

    cylinder((0.849, yy, 0.433), Z, 0.046, 0.027,
             "Steel", 12, 0.3, service=JOINT)

# ---------------------------------------------------------------------
# Motor support, cast end bells, hydraulic pump and ventilated guard.
# ---------------------------------------------------------------------

# Continuous bed rails carry the four guard uprights.
for xx in (0.813, 1.114):
    box((xx, -1.070, 0.879), (0.052, 0.626, 0.049),
        "Frame", 0.5, corner=0.007, axis=1, service=WELDED)

for yy in (-1.245, -0.895):
    box((0.967, yy, 0.900), (0.321, 0.097, 0.073),
        "Frame", 0.5, corner=0.012, bevel=0.004,
        service=WELDED)

    for xx in (0.817, 1.100):
        prism([(yy - 0.042, 0.909), (yy + 0.042, 0.909),
               (yy + 0.028, 1.024), (yy - 0.022, 1.024)],
              xx, xx + 0.025, "Frame", 0.5,
              service=WELDED)

    for xx in (0.837, 1.093):
        bolt((xx, yy, 0.934), Z, 0.015, 0.012, "Zinc", 0.5)

drive = V(DRIVE)

axial(drive, X, [
    (-0.165, 0.181),
    (-0.153, 0.204),
    (-0.132, 0.211),
    (-0.121, 0.231),
    (-0.104, 0.237),
    (0.103, 0.237),
    (0.117, 0.229),
    (0.139, 0.212),
    (0.155, 0.193),
    (0.165, 0.174),
], "Drive", 34, 0.5,
    service=(0.13, 0.21, 0.03), priority=1.39)

cylinder((0.793, -1.07, 1.15), X, 0.021, 0.193,
         "Seal", 28, 0.5, service=JOINT)

axial((0.760, -1.07, 1.15), X, [
    (0.000, 0.164),
    (0.006, 0.183),
    (0.015, 0.191),
    (0.036, 0.191),
    (0.045, 0.180),
], "Drive", 36, 1.0,
    service=(0.0, 0.32, 0.11), priority=1.58)

axial((0.748, -1.07, 1.15), X, [
    (0.000, 0.094),
    (0.005, 0.107),
    (0.017, 0.112),
], "Iron", 30, 1.0,
    service=(0.0, 0.27, 0.24), priority=1.28)

for yy, zz in PUMP_STUDS:
    bolt((0.766, yy, zz), -X, 0.0198, 0.030,
         "Zinc", 1.0, True)

# Cooling ribs remain part of the casting below the guard.
for angle in (3.40, 3.68, 3.96, 4.24, 4.51,
              4.79, 5.07, 5.35, 5.63, 5.91):
    arc_shell(0.843, 1.052, -1.07, 1.15,
              0.231, 0.252, angle - 0.022, angle + 0.022,
              1, "Drive", 0.5, service=(0.0, 0.44, 0.0))

axial((1.084, -1.07, 1.15), X, [
    (0.000, 0.206),
    (0.021, 0.218),
    (0.041, 0.207),
    (0.048, 0.185),
], "Drive", 34, 0.5,
    service=(0.0, 0.27, 0.05), priority=1.39)

cylinder((1.135, -1.07, 1.15), X, 0.012, 0.169,
         "Core", 30, 0.5, service=JOINT, priority=1.15)

for dz in (-0.131, -0.098, -0.065, -0.032,
           0.001, 0.034, 0.067, 0.100, 0.133):
    span = 2.0 * math.sqrt(0.175 ** 2 - dz ** 2)
    box((1.143, -1.07, 1.15 + dz),
        (0.015, span, 0.013), "Drive", 0.5,
        service=(0.12, 0.38, 0.0))

for angle in (PI * 0.25, PI * 0.75, PI * 1.25, PI * 1.75):
    bolt((1.130, -1.07 + 0.188 * math.cos(angle),
          1.15 + 0.188 * math.sin(angle)),
         X, 0.013, 0.013, "Zinc", 0.5)

# Rolled protective crown and two continuous returned end flanges.
arc_shell(0.780, 1.120, -1.07, 1.15,
          0.274, 0.288, 0.587, 2.371, 24,
          "Guard", 1.0, service=(0.17, 0.08, 0.19), priority=2.05)

guard_slots = (
    (-0.105, 0.035),
    (0.092, 0.193),
    (0.250, 0.350),
    (0.407, 0.506),
    (0.536, 0.602),
    (2.358, 2.441),
    (2.505, 2.613),
    (2.677, 2.785),
    (2.849, 2.957),
    (3.021, 3.129),
    (3.191, 3.270),
)

for a0, a1 in guard_slots:
    arc_shell(0.780, 1.120, -1.07, 1.15,
              0.273, 0.287, a0, a1, 2,
              "Guard", 1.0, service=(0.09, 0.25, 0.05),
              priority=0.93)

for xa, xb in ((0.765, 0.789), (1.111, 1.135)):
    arc_shell(xa, xb, -1.07, 1.15,
              0.242, 0.292, -0.115, 3.278, 40,
              "Guard", 1.0, service=(0.39, 0.21, 0.17),
              priority=2.20)

for yy in (-1.341, -0.799):
    for xx in (0.788, 1.112):
        # The uprights penetrate the rolled return and their bed rails.
        box((xx, yy, 1.020), (0.034, 0.039, 0.240),
            "Guard", 0.5, corner=0.005,
            service=(0.54, 0.27, 0.08))
        box((xx, yy, 0.908), (0.060, 0.079, 0.024),
            "Frame", 0.5, corner=0.007, service=WELDED)
        bolt((xx, yy, 0.918), Z, 0.013, 0.013, "Zinc", 0.5)

for xx, direction in ((0.766, -X), (1.134, X)):
    for angle in (0.167, 1.066, 2.09, 3.02):
        bolt((xx, -1.07 + 0.265 * math.cos(angle),
              1.15 + 0.265 * math.sin(angle)),
             direction, 0.013, 0.012, "Zinc", 1.0, True)

# ---------------------------------------------------------------------
# Fixed directional valve bank.
# No controls or signage occupy the forward lever mounting corridor.
# ---------------------------------------------------------------------

box((0.787, -1.218, 0.550), (0.063, 0.430, 0.201),
    "Frame", 0.5, corner=0.012, axis=0, service=WELDED)

for yy in VALVE_CENTRES:
    box((0.711, yy, 0.552), (0.182, 0.123, 0.166),
        "Iron", 1.0, corner=0.011, bevel=0.004,
        axis=1, service=(0.0, 0.51, 0.13))

    axial((0.622, yy, 0.537), -X, [
        (-0.006, 0.036),
        (0.011, 0.036),
        (0.017, 0.029),
        (0.023, 0.029),
    ], "Steel", 14, 1.0, service=JOINT)

    nut((0.593, yy, 0.537), X, 0.021, 0.024,
        "Zinc", 1.0, True)

    for zz in (0.491, 0.611):
        bolt((0.622, yy + 0.037, zz), -X,
             0.010, 0.011, "Zinc", 1.0)

    cylinder((0.699, yy, 0.458), Z, 0.042, 0.025,
             "Iron", 13, 0.5, service=JOINT)
    nut((0.699, yy, 0.437), Z, 0.023, 0.026,
        "Zinc", 0.5, True)

for yy in (-1.156, -1.286):
    box((0.711, yy, 0.552), (0.175, 0.011, 0.158),
        "Seal", 0.5, corner=0.008, axis=1, service=JOINT)

for yy, direction in ((-1.024, Y), (-1.418, -Y)):
    box((0.710, yy, 0.552), (0.188, 0.022, 0.175),
        "Drive", 1.0, corner=0.012, axis=1, service=JOINT)

    for xx in (0.642, 0.777):
        for zz in (0.494, 0.610):
            bolt((xx, yy + direction.y * 0.010, zz),
                 direction, 0.011, 0.011, "Zinc", 1.0)

# ---------------------------------------------------------------------
# Formed hard lines, pump fittings and rubber-lined double saddle.
# ---------------------------------------------------------------------

for top, mid, low, port in RISERS:
    py = port[1]

    line_points = [
        (0.820, top[1] + 0.012, 1.119),
        top,
        mid,
        low,
        (0.765, low[1], 0.715),
        (0.755, py, 0.715),
        (0.755, py, 0.616),
    ]

    sweep(line_points, 0.022, "Steel", 14, 1.0,
          0.038, 4, service=(0.0, 0.19, 0.31), priority=1.39)

    direction = (V(mid) - V(top)).normalized()
    union(V(top) + direction * 0.025, direction,
          0.032, 0.072, "Zinc", 1.0)

    cylinder((0.755, py, 0.636), Z, 0.049, 0.032,
             "Iron", 14, 1.0, service=JOINT)
    nut((0.755, py, 0.663), Z, 0.036, 0.034,
        "Zinc", 1.0, True)

box((0.798, -1.050, 0.816), (0.062, 0.220, 0.043),
    "Frame", 0.5, corner=0.006, service=WELDED)

for yy in (-0.985, -1.115):
    box((0.772, yy, 0.817), (0.058, 0.068, 0.051),
        "Seal", 0.5, corner=0.010, service=JOINT)

box((0.745, -1.050, 0.817), (0.014, 0.223, 0.038),
    "Zinc", 1.0, corner=0.004, axis=0,
    service=(0.0, 0.26, 0.22))

for yy in (-0.960, -1.050, -1.140):
    bolt((0.739, yy, 0.817), -X, 0.010, 0.010, "Steel", 1.0)

# Hose ferrules have machined shoulders and hexagonal union ends.
sweep([
    (0.663, -1.090, 0.614),
    (0.663, -1.090, 0.752),
    (0.646, -1.220, 0.752),
    (0.646, -1.220, 0.614),
], 0.0165, "Hose", 13, 1.0, 0.061, 6,
    service=(0.0, 0.23, 0.61), priority=1.57)

for xx, yy in ((0.663, -1.090), (0.646, -1.220)):
    crimp((xx, yy, 0.665), -Z, 0.022, 0.055, 1.0)

sweep([
    (0.699, -1.351, 0.614),
    (0.699, -1.351, 0.739),
    (0.735, -1.375, 0.781),
    (0.826, -1.375, 0.781),
], 0.018, "Hose", 13, 1.0, 0.045, 5,
    service=(0.0, 0.33, 0.48), priority=1.52)

crimp((0.699, -1.351, 0.669), -Z, 0.024, 0.057, 1.0)
crimp((0.785, -1.375, 0.781), X, 0.024, 0.057, 1.0)

# Lower collection gallery with captured return fittings.
rod((0.699, -1.383, 0.416), (0.699, -1.059, 0.416),
    0.021, "Steel", 14, 0.5, service=JOINT)

for yy in VALVE_CENTRES:
    cylinder((0.699, yy, 0.424), Z, 0.043, 0.022,
             "Steel", 12, 0.5, service=JOINT)

sweep([
    (0.699, -1.064, 0.416),
    (0.699, -0.970, 0.416),
    (0.850, -0.970, 0.416),
    (0.850, -0.970, 0.464),
], 0.020, "Steel", 12, 0.5, 0.043, 4,
    service=(0.0, 0.41, 0.14))

nut((0.816, -0.970, 0.416), X, 0.046, 0.027,
    "Zinc", 0.5, True)

# Short collector connection into the paired filter head.
rod((0.699, -1.337, 0.416), (0.819, -1.337, 0.416),
    0.018, "Steel", 12, 0.5, service=JOINT)

nut((0.772, -1.337, 0.416), X, 0.039, 0.025,
    "Zinc", 0.5, True)

# ---------------------------------------------------------------------
# Allocate the remaining triangles.
# Cost formulas include all end caps and the inner walls of the guard.
# ---------------------------------------------------------------------

minimum_total = triangle_total + sum(
    job["cost"](job["n"]) for job in jobs
)

if minimum_total > LIMIT:
    # Preserve every component while reducing tessellation of the
    # smallest fittings before reducing the large curved silhouettes.
    for job in sorted(jobs, key=lambda item: item["priority"]):
        while job["n"] > 6 and minimum_total > LIMIT:
            before = job["cost"](job["n"])
            job["n"] -= 1
            after = job["cost"](job["n"])
            minimum_total -= before - after
        if minimum_total <= LIMIT:
            break

if minimum_total > LIMIT:
    raise RuntimeError("Closed hydraulic assembly exceeds triangle limit.")

remaining = LIMIT - minimum_total

while remaining > 0:
    best_index = -1
    best_score = -1.0
    best_cost = 0

    for index, job in enumerate(jobs):
        n = job["n"]
        if n >= job["maximum"]:
            continue

        delta = job["cost"](n + 1) - job["cost"](n)
        if delta > remaining:
            continue

        target = job["target"]
        relative = (n + 0.50) / max(1, target)
        score = job["priority"] / (relative ** 2.55)
        score /= delta ** 0.34

        if n >= target:
            score *= 0.28

        if score > best_score:
            best_score = score
            best_index = index
            best_cost = delta

    if best_index < 0:
        break

    jobs[best_index]["n"] += 1
    remaining -= best_cost

for job in jobs:
    job["draw"](job["n"])

assert triangle_total <= LIMIT
assert len(polygons) == len(material_ids)
assert len(polygons) == len(detail_values)
assert len(loop_normals) == sum(len(p) for p in polygons)

# ---------------------------------------------------------------------
# One object, one mesh, face-domain texture priority, no UV layers.
# Object origin remains at the vessel's original datum.
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME + "_Mesh")
mesh.from_pydata(vertices, [], polygons)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

mesh.polygons.foreach_set("material_index", material_ids)
mesh.polygons.foreach_set("use_smooth", [True] * len(polygons))

detail_attribute = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attribute.data.foreach_set("value", detail_values)

for attribute_name, values in (
    ("fabrication_u", attribute_u),
    ("fabrication_v", attribute_v),
    ("service", service_values),
):
    attribute = mesh.attributes.new(
        name=attribute_name, type='FLOAT_VECTOR', domain='CORNER'
    )
    attribute.data.foreach_set(
        "vector", [component for value in values for component in value]
    )

# Planar faces retain their geometric normals. Revolved castings,
# swept pipes and rolled sheets receive explicit continuous normals.
mesh.update()

for polygon in mesh.polygons:
    normal = tuple(polygon.normal)
    for loop_index in polygon.loop_indices:
        if loop_normals[loop_index] == (0.0, 0.0, 0.0):
            loop_normals[loop_index] = normal

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangle_total
assert len(mesh.loop_triangles) <= LIMIT
assert len(mesh.uv_layers) == 0
assert len(mesh.attributes["detail"].data) == len(mesh.polygons)
assert all(p.area > 1.0e-13 for p in mesh.polygons)

# Check the closed winding of every independent fabricated solid.
edge_uses = {}
edge_balance = {}

for polygon in polygons:
    for i, a in enumerate(polygon):
        b = polygon[(i + 1) % len(polygon)]
        key = (min(a, b), max(a, b))
        edge_uses[key] = edge_uses.get(key, 0) + 1
        edge_balance[key] = edge_balance.get(key, 0) + (1 if a < b else -1)

assert all(count == 2 for count in edge_uses.values())
assert all(balance == 0 for balance in edge_balance.values())

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
