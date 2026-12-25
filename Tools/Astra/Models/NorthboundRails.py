import bpy
import bmesh
import math
import random
from mathutils import Vector

# NORTHBOUND | Main-deck bulwarks, guardrails and boarding ladder
# Metres, Z up, bow toward -Y. Preserve the vessel's own origin.
# One stationary mesh with closed, overlapping welded components.

SEED = 341206
random.seed(SEED)
rng = random.Random(SEED)

PI = math.pi
TAU = 2.0 * PI
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

verts = []
faces = []
face_mats = []
face_detail = []
face_smooth = []
rib_phase = []
local_u = []
local_v = []
sharp_edges = set()
materials = []


# ---------------------------------------------------------------------------
# Object-space marine coating and corrosion
# ---------------------------------------------------------------------------

def marine_material(name, paint, patch, kind):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*paint, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()
    rows = {}

    def node(type_name, column, label=""):
        n = nodes.new(type_name)
        row = rows.get(column, 0)
        n.location = (column * 225, -row * 210)
        rows[column] = row + 1
        if label:
            n.label = label
        return n

    def put(socket, value):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def op(operation, a, b=None, c=5, clamp=False):
        n = node("ShaderNodeMath", c)
        n.operation = operation
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, c=5):
        return op("ADD", a, b, c)

    def sub(a, b, c=5):
        return op("SUBTRACT", a, b, c)

    def mul(a, b, c=5):
        return op("MULTIPLY", a, b, c)

    def div(a, b, c=5):
        return op("DIVIDE", a, b, c)

    def absolute(a, c=4):
        return op("ABSOLUTE", a, None, c)

    def maximum(a, b, c=6):
        return op("MAXIMUM", a, b, c)

    def minimum(a, b, c=6):
        return op("MINIMUM", a, b, c)

    def inv(a, c=6):
        return sub(1.0, a, c)

    def sat(a, c=7):
        return op("MULTIPLY", a, 1.0, c, True)

    def plus(a, b, c=7):
        return op("ADD", a, b, c, True)

    def smooth(a, lo, hi, c=6):
        n = node("ShaderNodeMapRange", c)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        put(n.inputs["Value"], a)
        put(n.inputs["From Min"], lo)
        put(n.inputs["From Max"], hi)
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs[0]

    def near(a, center, core, extent, c=6):
        return inv(
            smooth(absolute(sub(a, center, c - 2), c - 1),
                   core, extent, c),
            c + 1
        )

    def mix(fac, a, b, c=12, label=""):
        n = node("ShaderNodeMixRGB", c, label)
        n.blend_type = 'MIX'
        n.use_clamp = False
        put(n.inputs[0], fac)

        if isinstance(a, tuple) and len(a) == 3:
            a = (*a, 1.0)
        if isinstance(b, tuple) and len(b) == 3:
            b = (*b, 1.0)

        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def lerp(fac, a, b, c=12):
        return add(a, mul(fac, sub(b, a, c), c + 1), c + 2)

    def scale_vector(v, scale):
        n = node("ShaderNodeVectorMath", 2)
        n.operation = 'MULTIPLY'
        put(n.inputs[0], v)
        n.inputs[1].default_value = scale
        return n.outputs[0]

    def noise(v, scale, detail, roughness, distortion, label):
        n = node("ShaderNodeTexNoise", 3, label)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def attribute(attr_name):
        n = node("ShaderNodeAttribute", 0, attr_name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = attr_name
        return n.outputs["Fac"]

    def hash_value(index, offset):
        n = node("ShaderNodeTexWhiteNoise", 5, "Fitting variation")
        n.noise_dimensions = '1D'
        put(n.inputs["W"], add(index, offset, 4))
        return n.outputs["Value"]

    coord = node("ShaderNodeTexCoord", 0, "Vessel coordinates")
    position = coord.outputs["Object"]

    sep = node("ShaderNodeSeparateXYZ", 1)
    put(sep.inputs[0], position)
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    geometry = node("ShaderNodeNewGeometry", 0)
    normal_sep = node("ShaderNodeSeparateXYZ", 1)
    put(normal_sep.inputs[0], geometry.outputs["Normal"])
    nx, ny, nz = (
        normal_sep.outputs[0],
        normal_sep.outputs[1],
        normal_sep.outputs[2]
    )

    top = smooth(nz, 0.18, 0.92, 4)
    vertical = inv(smooth(absolute(nz), 0.16, 0.82, 5), 6)
    low = inv(smooth(absolute(z), 0.023, 0.185, 5), 6)

    # Large paint variations remain independent of small corrosion features.
    cloud = noise(position, 0.49, 3.0, 0.57, 0.16,
                  "Years of uneven exposure")
    field = noise(position, 3.8, 4.8, 0.66, 0.21,
                  "Chalked paint and damp patches")
    crust = noise(position, 23.0, 4.0, 0.68, 0.23,
                  "Broken coating boundaries")
    chip = noise(position, 87.0, 3.0, 0.70, 0.15,
                 "Primer and flaking edges")
    grain = noise(position, 310.0, 2.0, 0.62, 0.06,
                  "Steel grain and surface tooth")

    rain = noise(
        scale_vector(position, (33.0, 33.0, 2.8)),
        1.0, 3.0, 0.65, 0.21, "Vertical water tracks"
    )

    fine_rain = noise(
        scale_vector(position, (118.0, 118.0, 9.0)),
        1.0, 2.5, 0.62, 0.18, "Fine iron runoff"
    )

    if kind == 'tread':
        scratch_scale = (8.0, 148.0, 38.0)
    elif kind == 'skid':
        scratch_scale = (95.0, 14.0, 25.0)
    elif kind in {'ladder', 'post'}:
        scratch_scale = (119.0, 119.0, 5.0)
    else:
        scratch_scale = (7.0, 7.0, 154.0)

    scratches = noise(
        scale_vector(position, scratch_scale),
        1.0, 3.0, 0.64, 0.17, "Scoring along the steel"
    )

    # Pot and chain handling is concentrated at the open starboard rail.
    starboard = inv(smooth(x, -4.25, -3.67, 5), 6)
    gate_a = near(y, -18.60, 0.045, 1.52, 5)
    gate_b = near(y, -21.40, 0.055, 1.84, 5)
    gate = mul(starboard, maximum(gate_a, gate_b, 7), 8)

    gate_edge = mul(
        starboard,
        maximum(
            near(y, -18.60, 0.015, 0.25, 5),
            near(y, -21.40, 0.015, 0.31, 5), 7
        ), 8
    )

    # A few broad maintenance patches with feathered brush edges.
    def roller_patch(axis, a, b, h, half_height, facing):
        wobble = add(
            mul(sub(field, 0.5, 4), 0.075, 5),
            mul(sub(crust, 0.5, 4), 0.018, 5), 6
        )
        along = add(axis, wobble, 7)
        edge0 = smooth(along, a - 0.035, a + 0.029, 8)
        edge1 = inv(smooth(along, b - 0.030, b + 0.043, 8), 9)
        edge2 = near(
            add(z, mul(wobble, 0.53, 7), 8),
            h, half_height - 0.025, half_height + 0.025, 9
        )
        return mul(mul(edge0, edge1, 10), mul(edge2, facing, 10), 11)

    if kind == 'shell':
        port = smooth(x, 3.78, 4.22, 5)
        stern = smooth(y, -0.39, -0.08, 5)

        patches = [
            roller_patch(y, -11.82, -9.72, 0.375, 0.194, port),
            roller_patch(y, -24.49, -23.17, 0.238, 0.153, port),
            roller_patch(y, -8.03, -6.19, 0.362, 0.224, starboard),
            roller_patch(y, -17.38, -16.26, 0.268, 0.174, starboard),
            roller_patch(x, -2.43, -1.04, 0.346, 0.195, stern)
        ]

        repair = patches[0]
        for mask in patches[1:]:
            repair = maximum(repair, mask, 12)
    else:
        repair = mul(
            smooth(cloud, 0.557, 0.625, 5),
            smooth(field, 0.39, 0.58, 5), 7
        )

    faded = tuple(min(0.86, v * 1.19 + 0.013) for v in paint)
    fresh = tuple(max(0.0, v * 0.84) for v in paint)

    fade = smooth(
        add(cloud, mul(sub(field, 0.5, 4), 0.29, 5), 6),
        0.28, 0.75, 7
    )

    color = mix(fade, fresh, faded, 8, "Marine enamel fading")
    color = mix(repair, color, patch, 13, "Rolled maintenance paint")

    chalk = mul(
        smooth(field, 0.43, 0.69, 5),
        inv(mul(repair, 0.72, 13), 14), 15
    )
    chalk_color = tuple(min(0.80, v * 1.26 + 0.029) for v in paint)
    color = mix(mul(chalk, 0.29, 15), color, chalk_color,
                16, "Powdered old enamel")

    joint = 0.0
    edge = 0.0
    runoff = 0.0
    runoff_core = 0.0
    weld = 0.0
    hollow = 0.0
    dent = 0.0
    contact = 0.0
    trap = 0.0
    abrasion = 0.0

    # Each physical fitting has its own drainage length and intensity.
    if kind in {'shell', 'rail', 'post', 'foot'}:
        phase = attribute("rib_phase")
        station = op("FLOOR", add(phase, 0.5, 3), None, 4)
        signed = sub(phase, station, 5)
        distance = absolute(signed, 6)

        age = hash_value(station, 18.375)
        length_seed = hash_value(station, 42.625)
        width_seed = hash_value(station, 79.125)
        drift_seed = hash_value(station, 115.875)

        age = add(0.19, mul(age, 0.81, 6), 7)
        joint_band = inv(smooth(distance, 0.013, 0.061, 7), 8)

    if kind == 'shell':
        # Runoff begins under the rail cap. Its width diminishes with depth.
        # Stationary coordinates keep the streaks aligned with real fittings.
        depth = maximum(sub(0.625, z, 5), 0.0, 6)
        length = add(0.085, mul(length_seed, 0.525, 6), 7)
        progress = sat(div(depth, length, 8), 9)
        taper = inv(mul(progress, 0.82, 9), 10)

        initial_width = add(0.012, mul(width_seed, 0.044, 7), 8)
        width = mul(initial_width, taper, 11)

        lean = mul(sub(drift_seed, 0.5, 6), 0.034, 7)
        wandering = add(
            mul(lean, progress, 10),
            mul(sub(rain, 0.5, 6), 0.023, 7), 11
        )
        wandering = add(
            wandering, mul(sub(fine_rain, 0.5, 6), 0.005, 7), 12
        )

        track = absolute(sub(signed, wandering, 13), 14)
        travel = inv(smooth(progress, 0.59, 1.0, 10), 11)
        source = inv(smooth(z, 0.592, 0.638, 7), 8)
        drainage = mul(mul(travel, source, 12), vertical, 13)

        washed = inv(
            smooth(track, mul(width, 0.19, 12),
                   mul(width, 1.74, 12), 15), 16
        )
        thread = inv(
            smooth(track, mul(width, 0.045, 12),
                   mul(width, 0.45, 12), 15), 16
        )

        flow = add(
            0.31,
            mul(smooth(rain, 0.29, 0.68, 6), 0.69, 7), 8
        )

        runoff = mul(
            mul(washed, drainage, 17),
            mul(age, flow, 10), 18
        )

        runoff_core = mul(
            mul(thread, drainage, 17),
            mul(age, smooth(fine_rain, 0.36, 0.63, 7), 9), 18
        )

        # Offset secondary trickles below damaged weld toes.
        secondary_shift = mul(
            sub(width_seed, 0.5, 6), 0.069, 7
        )
        secondary_d = absolute(
            sub(sub(signed, secondary_shift, 8),
                mul(wandering, 0.64, 13), 14), 15
        )
        secondary = inv(
            smooth(secondary_d, 0.0014, 0.0085, 16), 17
        )
        secondary = mul(
            mul(secondary, drainage, 18),
            mul(
                smooth(age, 0.52, 0.93, 9),
                inv(smooth(progress, 0.35, 0.79, 11), 12), 13
            ), 19
        )
        runoff = plus(runoff, mul(secondary, 0.61, 20), 21)

        cap_seam = near(z, 0.602, 0.0035, 0.019, 7)
        bottom_seam = near(z, 0.023, 0.004, 0.027, 7)
        cap_source = mul(
            joint_band, near(z, 0.604, 0.015, 0.087, 7), 9
        )
        foot_source = mul(
            joint_band, inv(smooth(z, 0.038, 0.156, 7), 8), 9
        )

        joint = maximum(cap_source, foot_source, 10)
        joint = mul(joint, add(0.48, mul(age, 0.52, 8), 9), 11)

        # Full-height plate butt welds occur at selected frame stations.
        seam_index = op("PINGPONG", phase, 1.5, 6)
        irregularity = mul(sub(chip, 0.50, 5), 0.0019, 6)
        seam_d = absolute(add(seam_index, irregularity, 7), 8)

        vertical_weld = inv(smooth(seam_d, 0.0007, 0.0038, 9), 10)
        vertical_weld = mul(vertical_weld, vertical, 11)

        ripple = op(
            "SINE",
            add(mul(z, 1120.0, 5), mul(grain, 2.4, 5), 6),
            None, 7
        )
        weld = mul(
            vertical_weld, add(0.80, mul(ripple, 0.18, 8), 9), 12
        )

        root_weld = maximum(
            near(z, 0.014, 0.0011, 0.0055, 7),
            near(z, 0.607, 0.0012, 0.0053, 7), 8
        )
        weld = maximum(weld, mul(root_weld, 0.56, 9), 13)

        seam_oxide = inv(smooth(seam_d, 0.0025, 0.014, 9), 10)
        seam_oxide = mul(
            seam_oxide, smooth(field, 0.45, 0.64, 7), 11
        )

        edge = maximum(
            mul(cap_seam, 0.56, 9),
            mul(bottom_seam, 0.72, 9), 10
        )
        edge = maximum(edge, mul(seam_oxide, 0.67, 12), 13)
        edge = maximum(edge, mul(gate_edge, 0.79, 9), 14)

        # Shallow oil-canning between the physical frames.
        wave = op("COSINE", mul(phase, TAU, 5), None, 6)
        bay = mul(sub(1.0, wave, 7), 0.5, 8)
        vertical_bow = op(
            "SINE", mul(sat(div(z, 0.636, 5), 6), PI, 7), None, 8
        )
        hollow = mul(
            mul(bay, vertical_bow, 9),
            add(0.42, mul(cloud, 0.78, 7), 8), 10
        )
        hollow = mul(hollow, vertical, 11)

        impact_height = near(z, 0.429, 0.018, 0.192, 6)
        impact_noise = smooth(field, 0.35, 0.64, 7)
        dent = mul(
            mul(gate, impact_height, 9),
            mul(impact_noise, vertical, 9), 10
        )

        rub_height = smooth(z, 0.31, 0.61, 6)
        abrasion = mul(
            mul(gate, rub_height, 9),
            smooth(
                add(field, mul(sub(scratches, 0.5, 5), 0.42, 6), 7),
                0.39, 0.61, 8
            ), 10
        )
        contact = maximum(
            mul(abrasion, 0.91, 11),
            mul(top, mul(gate, 0.85, 9), 10), 12
        )

        trap = maximum(
            mul(low, 0.72, 8),
            mul(foot_source, 0.96, 10), 11
        )

    elif kind == 'rail':
        upper = smooth(z, 0.79, 0.955, 6)
        underside = inv(smooth(nz, -0.76, 0.13, 6), 7)

        joint = mul(
            mul(joint_band, age, 9),
            add(0.32, mul(underside, 0.68, 8), 9), 10
        )

        weld = mul(
            near(distance, 0.024, 0.0010, 0.0058, 7),
            underside, 9
        )
        weld = mul(weld, 0.68, 10)

        hand_islands = smooth(
            add(cloud, mul(sub(field, 0.5, 5), 0.44, 6), 7),
            0.36, 0.65, 8
        )
        crown = smooth(nz, 0.35, 0.94, 6)
        hand_contact = mul(
            mul(crown, upper, 7),
            add(0.24, mul(hand_islands, 0.76, 9), 10), 11
        )

        wire_contact = mul(
            gate,
            smooth(
                add(
                    mul(scratches, 0.60, 5),
                    mul(field, 0.40, 5), 6
                ), 0.37, 0.62, 7
            ), 9
        )
        wire_contact = mul(
            wire_contact, add(0.52, mul(top, 0.48, 7), 8), 10
        )

        contact = maximum(hand_contact, wire_contact, 12)
        abrasion = maximum(
            mul(wire_contact, 0.94, 11),
            mul(gate_edge, 0.76, 10), 12
        )

        edge = maximum(
            mul(joint, 0.87, 11),
            mul(gate_edge, 0.45, 9), 12
        )
        trap = mul(underside, mul(joint_band, 0.53, 9), 10)

    elif kind == 'post':
        top_joint = near(z, 0.962, 0.006, 0.034, 6)
        middle_joint = near(z, 0.640, 0.026, 0.063, 6)
        socket_joint = near(z, 0.105, 0.008, 0.047, 6)

        joint = maximum(
            maximum(top_joint, middle_joint, 8), socket_joint, 9
        )
        joint = mul(joint, add(0.47, mul(age, 0.53, 8), 9), 10)

        weld = maximum(
            near(z, 0.961, 0.001, 0.005, 7),
            near(z, 0.108, 0.001, 0.005, 7), 8
        )

        post_track = smooth(rain, 0.47, 0.67, 6)
        descending = mul(
            inv(smooth(z, 0.53, 0.633, 6), 7),
            smooth(z, 0.16, 0.48, 6), 8
        )
        runoff = mul(
            mul(post_track, descending, 9),
            mul(age, 0.70, 8), 10
        )

        grip = mul(
            smooth(z, 0.72, 0.94, 6),
            smooth(cloud, 0.39, 0.65, 6), 7
        )
        contact = maximum(mul(grip, 0.57, 8), mul(gate, 0.73, 9), 10)
        edge = maximum(joint, mul(gate_edge, 0.53, 9), 11)
        trap = mul(low, 0.87, 8)
        abrasion = mul(gate, smooth(scratches, 0.46, 0.65, 6), 9)

    elif kind == 'foot':
        u = attribute("local_u")
        v = attribute("local_v")

        bolt_x = sub(absolute(u, 4), 1.0, 5)
        bolt_y = div(add(v, 0.054, 4), 0.083, 5)
        bolt_d = op(
            "SQRT",
            add(mul(bolt_x, bolt_x, 6), mul(bolt_y, bolt_y, 6), 7),
            None, 8
        )
        washer_shadow = inv(smooth(bolt_d, 0.22, 0.48, 9), 10)
        plate_zone = inv(smooth(z, 0.035, 0.066, 6), 7)

        joint = maximum(
            mul(washer_shadow, plate_zone, 11),
            near(z, 0.084, 0.006, 0.044, 7), 12
        )
        joint = maximum(joint, mul(low, 0.57, 8), 13)
        joint = mul(joint, add(0.47, mul(age, 0.53, 8), 9), 14)

        edge = maximum(
            near(z, 0.026, 0.002, 0.012, 6),
            near(z, 0.105, 0.003, 0.017, 6), 7
        )
        edge = mul(edge, 0.77, 8)
        trap = maximum(
            mul(low, 0.86, 8),
            mul(washer_shadow, plate_zone, 11), 12
        )
        weld = near(z, 0.105, 0.0008, 0.0042, 7)
        contact = mul(mul(top, gate, 9), 0.40, 10)

    elif kind == 'ladder':
        rung_distance = op(
            "PINGPONG", add(z, 1.70, 4), 0.14, 5
        )
        joint = mul(
            inv(smooth(rung_distance, 0.021, 0.057, 6), 7),
            inv(smooth(z, 0.30, 0.42, 6), 7), 8
        )

        collar = maximum(
            near(z, 0.640, 0.035, 0.073, 6),
            near(z, 1.000, 0.035, 0.075, 6), 7
        )
        joint = maximum(joint, collar, 9)

        downward = mul(
            smooth(rain, 0.48, 0.68, 6),
            inv(smooth(z, 0.36, 0.98, 6), 7), 8
        )
        runoff = mul(downward, 0.43, 9)

        grip = smooth(z, 0.18, 0.83, 6)
        islands = smooth(
            add(field, mul(sub(scratches, 0.5, 5), 0.39, 6), 7),
            0.35, 0.65, 8
        )
        contact = mul(
            add(0.11, mul(grip, 0.79, 7), 8), islands, 9
        )
        contact = mul(contact, inv(mul(collar, 0.75, 8), 9), 10)

        edge = mul(joint, 0.77, 10)
        trap = maximum(mul(low, 0.66, 8), mul(joint, 0.34, 10), 11)
        abrasion = mul(contact, 0.64, 11)

    elif kind in {'tread', 'skid'}:
        u = attribute("local_u")
        v = attribute("local_v")
        rim = smooth(absolute(u, 4), 0.61, 0.99, 6)
        upper_face = smooth(v, 0.45, 0.98, 6)

        islands = smooth(
            add(cloud, mul(sub(field, 0.5, 5), 0.55, 6), 7),
            0.31, 0.65, 8
        )
        friction = smooth(
            add(scratches, mul(sub(chip, 0.5, 5), 0.27, 6), 7),
            0.29, 0.64, 8
        )

        if kind == 'tread':
            traffic = near(x, 2.0, 0.19, 0.49, 6)
            end = inv(smooth(absolute(sub(x, 2.0, 4), 5),
                             0.40, 0.49, 6), 7)
            joint = inv(end, 8)
            contact = mul(
                mul(top, traffic, 8),
                add(0.48, mul(friction, 0.52, 9), 10), 11
            )
            edge = maximum(mul(rim, 0.66, 7), joint, 9)
            trap = maximum(mul(joint, 0.64, 9), mul(low, 0.26, 7), 10)
        else:
            traffic = add(0.21, mul(islands, 0.79, 9), 10)
            contact = mul(
                mul(top, traffic, 11),
                add(0.35, mul(friction, 0.65, 9), 10), 12
            )
            joint = mul(inv(upper_face, 7), 0.70, 8)
            edge = maximum(mul(rim, 0.73, 7), joint, 9)
            trap = mul(inv(upper_face, 7), 0.76, 8)

        abrasion = mul(contact, 0.86, 13)
        weld = mul(
            inv(smooth(v, 0.04, 0.24, 6), 7),
            vertical, 8
        )

    elif kind == 'iron':
        u = attribute("local_u")
        v = attribute("local_v")
        edge = smooth(v, 0.57, 0.97, 6)
        joint = inv(smooth(v, 0.02, 0.44, 6), 7)
        trap = mul(joint, 0.79, 8)
        contact = mul(top, smooth(field, 0.38, 0.64, 6), 8)
        abrasion = mul(contact, 0.58, 9)

    # Paint failure is driven by local seams, edges and mechanical contact.
    # Quiet plate fields have no independent random rust distribution.
    breakup = add(
        add(mul(crust, 0.48, 6), mul(chip, 0.23, 6), 7),
        add(mul(field, 0.20, 6), mul(grain, 0.09, 6), 7), 8
    )

    corrosion_source = maximum(
        mul(joint, 0.98, 14), mul(edge, 0.80, 14), 15
    )
    corrosion_source = maximum(
        corrosion_source, mul(trap, 0.63, 14), 16
    )
    corrosion_source = maximum(
        corrosion_source, mul(abrasion, 0.69, 14), 17
    )

    broken_edge = add(
        mul(corrosion_source, 0.69, 18),
        mul(breakup, 0.66, 9), 19
    )

    primer = mul(
        smooth(broken_edge, 0.626, 0.731, 20),
        smooth(corrosion_source, 0.11, 0.34, 18), 21
    )

    oxide = mul(
        smooth(broken_edge, 0.710, 0.827, 20),
        smooth(corrosion_source, 0.22, 0.52, 18), 21
    )

    oxide = mul(
        oxide, inv(mul(repair, 0.59, 14), 15), 22
    )

    if kind in {'foot', 'iron'}:
        oxide = sat(mul(oxide, 1.17, 23), 24)
    elif kind in {'rail', 'post'}:
        oxide = mul(oxide, 0.88, 23)

    # Polishing is only allowed in credible contact regions.
    polished_pattern = add(
        mul(contact, 0.70, 16),
        add(mul(scratches, 0.26, 7), mul(chip, 0.14, 7), 8), 17
    )

    bare = mul(
        smooth(polished_pattern, 0.507, 0.762, 18),
        smooth(contact, 0.15, 0.53, 18), 19
    )

    if kind == 'shell':
        bare = mul(bare, 0.78, 20)
    elif kind == 'iron':
        bare = maximum(bare, mul(top, 0.25, 9), 20)

    primer_color = mix(
        smooth(crust, 0.31, 0.66, 7),
        (0.079, 0.032, 0.017),
        (0.189, 0.073, 0.028),
        15, "Exposed red oxide primer"
    )

    oxide_color = mix(
        smooth(
            add(crust, mul(sub(field, 0.5, 6), 0.31, 7), 8),
            0.32, 0.69, 9
        ),
        (0.037, 0.015, 0.008),
        (0.222, 0.063, 0.015),
        15, "Layered iron scale"
    )

    steel_color = mix(
        smooth(scratches, 0.29, 0.71, 7),
        (0.183, 0.205, 0.217),
        (0.465, 0.494, 0.510),
        15, "Work-polished metal"
    )

    color = mix(mul(primer, 0.81, 22), color, primer_color,
                23, "Coating loss")
    color = mix(oxide, color, oxide_color, 25, "Rooted corrosion")

    runoff_tint = mix(
        smooth(rain, 0.36, 0.65, 7),
        (0.073, 0.029, 0.012),
        (0.221, 0.078, 0.021),
        16, "Dissolved iron stains"
    )

    color = mix(
        mul(runoff, 0.72, 22), color, runoff_tint,
        26, "Tapered water staining"
    )
    color = mix(
        mul(runoff_core, 0.70, 22),
        color, (0.094, 0.035, 0.012),
        27, "Dark drainage cores"
    )

    salt_field = smooth(
        add(mul(field, 0.57, 6), mul(chip, 0.43, 6), 7),
        0.518, 0.677, 8
    )

    salt_source = maximum(
        mul(low, 0.66, 9), mul(trap, 0.84, 15), 16
    )
    salt_source = maximum(
        salt_source, mul(runoff, 0.39, 22), 23
    )
    salt_source = plus(
        salt_source, mul(smooth(cloud, 0.47, 0.68, 8), 0.12, 9), 24
    )

    salt = mul(mul(salt_source, salt_field, 25), 0.26, 26)

    dirt = mul(
        trap,
        add(
            0.22,
            mul(inv(smooth(field, 0.31, 0.66, 7), 8), 0.47, 9), 10
        ), 18
    )

    color = mix(dirt, color, (0.012, 0.019, 0.018),
                28, "Wet grime in recesses")
    color = mix(salt, color, (0.441, 0.473, 0.451),
                29, "Salt caught at seams")
    color = mix(bare, color, steel_color,
                30, "Exposed working surfaces")

    base_metal = 0.025
    if kind == 'iron':
        base_metal = 0.68
    elif kind in {'skid', 'tread'}:
        base_metal = 0.41

    metallic = lerp(oxide, base_metal, 0.023, 24)
    metallic = lerp(bare, metallic, 0.94, 27)

    damp = inv(smooth(cloud, 0.29, 0.62, 7), 8)
    wet = maximum(mul(damp, 0.65, 9), mul(trap, 0.85, 15), 16)

    roughness = add(0.488, mul(field, 0.153, 8), 9)
    roughness = sub(roughness, mul(wet, 0.171, 17), 18)
    roughness = lerp(oxide, roughness, 0.771, 23)
    roughness = lerp(
        bare, roughness,
        add(0.188, mul(scratches, 0.143, 9), 10), 27
    )
    roughness = lerp(salt, roughness, 0.732, 30)

    # Heights are in metres. Broad hollows and fine coating damage share
    # one tangent-space normal output through the Principled BSDF.
    height = add(
        mul(grain, 0.000105, 9),
        mul(chip, 0.000092, 9), 10
    )
    height = add(height, mul(crust, 0.000087, 11), 12)
    height = add(height, mul(repair, 0.000105, 14), 15)
    height = add(height, mul(weld, 0.00185, 16), 17)
    height = sub(height, mul(hollow, 0.0057, 13), 18)
    height = sub(height, mul(dent, 0.0085, 13), 19)

    height = sub(height, mul(primer, 0.00028, 22), 23)
    height = add(
        height, mul(mul(oxide, crust, 24), 0.00049, 25), 26
    )
    height = sub(height, mul(bare, 0.00019, 22), 27)

    score = mul(
        smooth(scratches, 0.62, 0.73, 8),
        maximum(contact, abrasion, 15), 16
    )
    height = sub(height, mul(score, 0.00016, 17), 28)
    height = add(height, mul(salt, 0.00032, 27), 29)

    bump = node("ShaderNodeBump", 31, "Welds, hollows and paint edges")
    bump.inputs["Strength"].default_value = 0.72
    bump.inputs["Distance"].default_value = 1.0
    put(bump.inputs["Height"], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 33, name)
    put(bsdf.inputs["Base Color"], color)
    put(bsdf.inputs["Metallic"], metallic)
    put(bsdf.inputs["Roughness"], roughness)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])

    output = node("ShaderNodeOutputMaterial", 35)
    put(output.inputs["Surface"], bsdf.outputs["BSDF"])

    materials.append(mat)
    return len(materials) - 1


SHELL = marine_material(
    "Northbound | Weathered red bulwarks",
    (0.165, 0.013, 0.011),
    (0.262, 0.026, 0.019),
    'shell'
)

RAIL = marine_material(
    "Northbound | Chafed ivory handrail enamel",
    (0.458, 0.472, 0.439),
    (0.526, 0.535, 0.493),
    'rail'
)

POST = marine_material(
    "Northbound | Stanchion enamel",
    (0.386, 0.412, 0.392),
    (0.461, 0.478, 0.444),
    'post'
)

FOOT = marine_material(
    "Northbound | Corroded socket and flange steel",
    (0.066, 0.088, 0.099),
    (0.098, 0.124, 0.132),
    'foot'
)

IRON = marine_material(
    "Northbound | Galvanised fasteners",
    (0.154, 0.168, 0.165),
    (0.198, 0.213, 0.208),
    'iron'
)

LADDER = marine_material(
    "Northbound | Sun-faded ochre ladder enamel",
    (0.468, 0.174, 0.040),
    (0.555, 0.224, 0.054),
    'ladder'
)

TREAD = marine_material(
    "Northbound | Boot-polished ladder treads",
    (0.142, 0.161, 0.164),
    (0.190, 0.203, 0.198),
    'tread'
)

SKID = marine_material(
    "Northbound | Deck traction steel",
    (0.103, 0.126, 0.137),
    (0.139, 0.159, 0.164),
    'skid'
)


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

def vertex(p, phase=0.0, u=0.0, v=0.0):
    index = len(verts)
    verts.append(tuple(p))
    rib_phase.append(float(phase))
    local_u.append(float(u))
    local_v.append(float(v))
    return index


def polygon(indices, material, detail=1.0, smooth=False):
    if len(indices) < 3 or len(set(indices)) != len(indices):
        raise ValueError("Degenerate polygon")
    faces.append(tuple(indices))
    face_mats.append(int(material))
    face_detail.append(float(detail))
    face_smooth.append(bool(smooth))


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def section_center(points):
    result = Vector((0.0, 0.0, 0.0))
    for p in points:
        result += p
    return result / len(points)


def loft(sections, material, detail=1.0, smooth=False,
         phases=None, sharp_profile=False, hard_rings=(),
         cap_detail=0.25, side_materials=None, side_details=None,
         local_coords=None, cap_details=None):
    count = len(sections[0])

    if len(sections) < 2 or count < 3:
        raise ValueError("Invalid loft")

    if any(len(section) != count for section in sections):
        raise ValueError("Inconsistent loft profile")

    if phases is None:
        phases = [0.0] * len(sections)

    c0 = section_center(sections[0])
    c1 = section_center(sections[1])

    section_normal = Vector((0.0, 0.0, 0.0))
    for j in range(count):
        section_normal += (
            (sections[0][j] - c0).cross(
                sections[0][(j + 1) % count] - c0
            )
        )

    forward = section_normal.dot(c1 - c0) > 0.0
    rings = []

    for i, section in enumerate(sections):
        ring = []
        for j, p in enumerate(section):
            u, v = (
                local_coords[i][j]
                if local_coords is not None else (0.0, 0.0)
            )
            ring.append(vertex(p, phases[i], u, v))
        rings.append(ring)

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]

        seg_mat = (
            material[i]
            if isinstance(material, (tuple, list)) else material
        )
        seg_detail = (
            detail[i]
            if isinstance(detail, (tuple, list)) else detail
        )

        for j in range(count):
            k = (j + 1) % count
            indices = (a[j], a[k], b[k], b[j])

            if not forward:
                indices = indices[::-1]

            mat = (
                side_materials[j]
                if side_materials is not None else seg_mat
            )
            density = (
                side_details[j]
                if side_details is not None else seg_detail
            )
            polygon(indices, mat, density, smooth)

            if sharp_profile:
                sharp(a[j], b[j])

    first_mat = (
        material[0] if isinstance(material, (tuple, list)) else material
    )
    last_mat = (
        material[-1] if isinstance(material, (tuple, list)) else material
    )

    first_detail, last_detail = (
        cap_details if cap_details is not None
        else (cap_detail, cap_detail)
    )

    polygon(
        rings[0][::-1] if forward else rings[0],
        first_mat, first_detail, False
    )
    polygon(
        rings[-1] if forward else rings[-1][::-1],
        last_mat, last_detail, False
    )

    for i in set((0, len(rings) - 1, *hard_rings)):
        ring = rings[i]
        for j in range(count):
            sharp(ring[j], ring[(j + 1) % count])

    return rings


def ellipse(center, a, b, ra, rb, sides, rotation=0.0):
    return [
        center
        + a * (ra * math.cos(rotation + TAU * j / sides))
        + b * (rb * math.sin(rotation + TAU * j / sides))
        for j in range(sides)
    ]


def round_loft(records, sides, material, detail=1.0,
               hard_rings=(), cap_detail=0.25, rotation=0.0):
    sections = []
    phases = []

    for center, a, b, ra, rb, phase in records:
        sections.append(
            ellipse(center, a, b, ra, rb, sides, rotation)
        )
        phases.append(phase)

    return loft(
        sections, material, detail, True,
        phases=phases,
        hard_rings=hard_rings,
        cap_detail=cap_detail
    )


def vertical_turning(x, y, profile, sides, material,
                     detail=1.0, hard_rings=(), cap_detail=0.3):
    records = [
        (Vector((x, y, h)), X, Y, radius, radius, 0.0)
        for h, radius in profile
    ]
    return round_loft(
        records, sides, material, detail,
        hard_rings=hard_rings, cap_detail=cap_detail
    )


def horizontal_profile(a, b, width_axis, profile, material,
                       detail=1.0, cap_detail=0.5):
    widest = max(abs(u) for u, h in profile)
    lowest = min(h for u, h in profile)
    highest = max(h for u, h in profile)

    mapped = [
        (u / widest, (h - lowest) / (highest - lowest))
        for u, h in profile
    ]

    sections = [
        [a + width_axis * u + Z * h for u, h in profile],
        [b + width_axis * u + Z * h for u, h in profile]
    ]

    return loft(
        sections, material, detail, False,
        cap_detail=cap_detail,
        local_coords=[mapped, mapped]
    )


def hex_head(center, phase, radius=0.0175, height=0.015,
             chamfer=False):
    rotation = rng.uniform(0.0, PI / 3.0)

    if chamfer:
        profile = [
            (0.0, radius),
            (height - 0.0028, radius),
            (height, radius - 0.0026)
        ]
    else:
        profile = [
            (0.0, radius),
            (height, radius)
        ]

    sections = []
    mapped = []

    for h, r in profile:
        sections.append(
            ellipse(center + Z * h, X, Y, r, r, 6, rotation)
        )
        mapped.append([
            (math.cos(rotation + TAU * j / 6.0), h / height)
            for j in range(6)
        ])

    loft(
        sections, IRON, 0.93, False,
        phases=[phase] * len(sections),
        local_coords=mapped,
        cap_details=(0.18, 1.0)
    )


# ---------------------------------------------------------------------------
# Bolted mounting feet
# ---------------------------------------------------------------------------

def mounting_foot(p, out, phase, terminal=None, ladder_foot=False):
    tangent = Vector((-out.y, out.x, 0.0))

    if terminal is not None:
        tangent = terminal.normalized()
        center = p - tangent * 0.075
        bolt_positions = (-0.089, 0.003)
    else:
        center = p.copy()
        bolt_positions = (-0.083, 0.083)

    half_length = 0.116
    inner = -0.077
    outer = 0.064
    clip = 0.017

    # Clipped inboard corners prevent a sharp boot-catching projection.
    outline = [
        (-half_length + clip, inner),
        ( half_length - clip, inner),
        ( half_length, inner + clip),
        ( half_length, outer),
        (-half_length, outer),
        (-half_length, inner + clip)
    ]

    sections = [
        [
            center + tangent * along + out * across + Z * h
            for along, across in outline
        ]
        for h in (-0.0007, 0.026)
    ]

    bolt_middle = 0.5 * (bolt_positions[0] + bolt_positions[1])
    bolt_spread = 0.5 * (bolt_positions[1] - bolt_positions[0])
    mapped = [
        ((along - bolt_middle) / bolt_spread, across)
        for along, across in outline
    ]

    loft(
        sections, FOOT, 0.82, False,
        phases=[phase, phase],
        local_coords=[mapped, mapped],
        cap_details=(0.15, 1.0)
    )

    high_contact = (
        terminal is not None
        or ladder_foot
        or (p.x < -4.0 and p.y < -14.50)
    )

    for offset in bolt_positions:
        location = (
            center + tangent * offset
            - out * 0.0545 + Z * 0.0243
        )
        hex_head(
            location, phase,
            radius=0.017 if ladder_foot else 0.0175,
            height=rng.uniform(0.0144, 0.0155),
            chamfer=high_contact
        )


# ---------------------------------------------------------------------------
# Master rail stations
# ---------------------------------------------------------------------------

def make_station(x, y, out, fitting="post", terminal=None):
    return {
        "p": Vector((x, y, 0.0)),
        "out": out.normalized(),
        "fitting": fitting,
        "terminal": terminal,
        "phase": 0.0,
        "lean": 0.0,
        "dh": 0.0,
        "dm": 0.0
    }


def stern_run(side):
    stations = []

    if side < 0:
        stern_x = [1.481, 0.05, -1.35, -2.75, -3.92]
        side_y = [-0.65 - 1.4 * i for i in range(13)]
        side_y.append(-18.558)
    else:
        stern_x = [2.519, 3.92]
        side_y = [-0.65]
        side_y.extend([-1.66 - 1.4 * i for i in range(18)])
        side_y.append(-26.820)

    for i, x in enumerate(stern_x):
        stations.append(
            make_station(x, 0.0, Y, "ladder" if i == 0 else "post")
        )

    # Continuous elliptical roll between the two tangent straight runs.
    corner_segments = 10

    for i in range(1, corner_segments):
        angle = (PI * 0.5) * i / corner_segments

        x = side * (3.92 + 0.58 * math.sin(angle))
        y = -0.65 + 0.65 * math.cos(angle)

        out = Vector((
            side * 0.65 * math.sin(angle),
            0.58 * math.cos(angle),
            0.0
        )).normalized()

        stations.append(make_station(x, y, out, "corner"))

    for i, y in enumerate(side_y):
        is_end = i == len(side_y) - 1

        stations.append(make_station(
            side * 4.5, y, X * side,
            "return" if is_end else "post",
            -Y if is_end else None
        ))

    return stations


def forward_starboard_run():
    ys = [-21.442, -22.68, -24.08, -25.48, -26.820]
    stations = []

    for i, y in enumerate(ys):
        end = i == 0 or i == len(ys) - 1
        terminal = Y if i == 0 else (-Y if end else None)

        stations.append(make_station(
            -4.5, y, -X,
            "return" if end else "post", terminal
        ))

    return stations


def finish_stations(stations, phase_start):
    phase = float(phase_start)
    previous_real = 0

    for i, station in enumerate(stations):
        if station["fitting"] == "corner":
            continue

        if i > 0:
            phase += 1.0
            span = i - previous_real

            for j in range(previous_real + 1, i):
                stations[j]["phase"] = (
                    phase - 1.0 + (j - previous_real) / span
                )

        station["phase"] = phase
        previous_real = i

        if station["fitting"] == "post":
            station["lean"] = rng.uniform(-0.0045, 0.0045)
            station["dh"] = rng.uniform(-0.0035, 0.0035)
            station["dm"] = rng.uniform(-0.0016, 0.0016)

            p = station["p"]

            if p.x < -4.0 and -18.5 < p.y < -16.8:
                station["lean"] -= 0.006
                station["dh"] -= 0.005

            if p.x < -4.0 and -23.0 < p.y < -21.5:
                station["lean"] += 0.004
                station["dh"] -= 0.004

    for i, station in enumerate(stations):
        if station["fitting"] != "corner":
            continue

        left = i - 1
        right = i + 1

        while stations[left]["fitting"] == "corner":
            left -= 1

        while stations[right]["fitting"] == "corner":
            right += 1

        t = (i - left) / (right - left)

        for key in ("lean", "dh", "dm"):
            station[key] = (
                stations[left][key] * (1.0 - t)
                + stations[right][key] * t
            )


runs = [
    stern_run(-1),
    stern_run(1),
    forward_starboard_run()
]

for run, phase_start in zip(runs, (0.0, 32.0, 64.0)):
    finish_stations(run, phase_start)


# Local damage is attached to the physical bays by their Y coordinates.
# Positive offsets follow the outward normal.
impact_specs = [
    [
        (-2.05, 0.56, -0.010, -0.008),
        (-10.45, 0.38, 0.009, -0.008),
        (-17.45, 0.56, -0.015, -0.014)
    ],
    [
        (-3.06, 0.41, -0.010, -0.008),
        (-10.06, 0.68, 0.010, -0.007),
        (-18.46, 0.46, -0.013, -0.012),
        (-24.06, 0.58, -0.009, -0.006)
    ],
    [
        (-21.442, 0.54, -0.014, -0.012)
    ]
]


def impact_map_for(run, specs):
    result = {}

    for target_y, t, offset, sag in specs:
        for i, station in enumerate(run[:-1]):
            if (
                abs(station["p"].y - target_y) < 0.003
                and abs(station["p"].x) > 4.48
            ):
                result[i] = (t, offset, sag)
                break

    return result


impact_maps = [
    impact_map_for(run, specs)
    for run, specs in zip(runs, impact_specs)
]


# ---------------------------------------------------------------------------
# Rolled bulwark plating
# ---------------------------------------------------------------------------

def bulwark(run):
    sections = []
    phases = []

    profile = [
        ( 0.049, 0.0000),
        ( 0.049, 0.6130),
        ( 0.032, 0.6360),
        (-0.026, 0.6360),
        (-0.026, 0.0000)
    ]

    for station in run:
        p = station["p"].copy()
        out = station["out"]

        if station["fitting"] == "return":
            if abs(p.y + 18.558) < 0.001:
                p.y = -18.600
            elif abs(p.y + 21.442) < 0.001:
                p.y = -21.400
            else:
                p.y = -26.860

        sections.append([
            p + out * offset + Z * h
            for offset, h in profile
        ])
        phases.append(station["phase"])

    loft(
        sections, SHELL, 0.65, True,
        phases=phases,
        sharp_profile=True,
        cap_detail=0.94,
        side_details=[0.50, 0.88, 0.93, 1.0, 0.15]
    )


# ---------------------------------------------------------------------------
# Guard tubes and welded returns
# ---------------------------------------------------------------------------

TOP_R = 0.042
MID_R = 0.038
RETURN_R = 0.066


def rail_center(station, upper):
    out = station["out"]

    if upper:
        offset = -0.009 + station["lean"]
        h = 1.0 + station["dh"]
    else:
        offset = -0.008 + 0.45 * station["lean"]
        h = 0.640 + station["dm"]

    return station["p"] + out * offset + Z * h


def return_records(station):
    out = station["out"]
    end_direction = station["terminal"]
    outer_center = rail_center(station, True)
    phase = station["phase"]

    center = (
        outer_center - end_direction * RETURN_R - Z * RETURN_R
    )

    records = []

    for j in range(6):
        angle = (PI * 0.5) * j / 5.0

        radial = (
            Z * math.cos(angle)
            + end_direction * math.sin(angle)
        )

        c = center + radial * RETURN_R

        records.append(
            (c, out, radial, TOP_R, TOP_R, phase)
        )

    axis_center = outer_center.copy()
    axis_center.z = 0.0

    for h, ra, rb in (
        (0.113, TOP_R, TOP_R),
        (0.087, 0.053, TOP_R),
        (0.020, 0.053, TOP_R)
    ):
        records.append((
            axis_center + Z * h,
            out, end_direction, ra, rb, phase
        ))

    return records


def build_tube(run, impact_map, upper):
    radius = TOP_R if upper else MID_R
    sides = 12 if upper else 10

    records = []
    socket_intervals = set()
    hard = set()

    for i, station in enumerate(run):
        if upper and station["fitting"] == "return":
            special = return_records(station)

            if i == 0:
                special.reverse()
                records.extend(special)
                socket_intervals.update((0, 1))
                hard.update((1, 2))
            else:
                start = len(records)
                records.extend(special)
                socket_intervals.update((start + 6, start + 7))
                hard.update((start + 6, start + 7))

        else:
            records.append((
                rail_center(station, upper),
                station["out"], Z,
                radius, radius, station["phase"]
            ))

        if i not in impact_map or i + 1 >= len(run):
            continue

        following = run[i + 1]
        t, inward, sag = impact_map[i]

        center = rail_center(station, upper).lerp(
            rail_center(following, upper), t
        )

        out = station["out"].lerp(
            following["out"], t
        ).normalized()

        if upper:
            center += out * inward + Z * sag
        else:
            center += out * (inward * 0.49) + Z * (sag * 0.31)

        phase = (
            station["phase"] * (1.0 - t)
            + following["phase"] * t
        )

        records.append(
            (center, out, Z, radius, radius, phase)
        )

    segment_mats = []
    densities = []

    for i in range(len(records) - 1):
        if i in socket_intervals:
            segment_mats.append(FOOT)
            densities.append(0.86)
        else:
            segment_mats.append(RAIL)
            densities.append(1.0 if upper else 0.94)

    round_loft(
        records, sides, segment_mats, densities,
        hard_rings=tuple(hard), cap_detail=0.45
    )


def supported_post(station):
    p = station["p"]
    out = station["out"]
    along = Vector((-out.y, out.x, 0.0))
    phase = station["phase"]

    base = p - out * 0.011
    top = rail_center(station, True)

    records = [
        (base + Z * 0.019, out, along, 0.0530, 0.0520, phase),
        (base + Z * 0.086, out, along, 0.0530, 0.0520, phase),
        (base + Z * 0.109, out, along, 0.0385, 0.0385, phase),
        (top, out, along, 0.0385, 0.0385, phase)
    ]

    round_loft(
        records, 9, [FOOT, FOOT, POST],
        [0.82, 0.94, 1.0],
        hard_rings=(1, 2),
        cap_detail=0.18,
        rotation=PI / 9.0
    )


for run_index, run in enumerate(runs):
    bulwark(run)
    build_tube(run, impact_maps[run_index], True)
    build_tube(run, impact_maps[run_index], False)

    for station in run:
        kind = station["fitting"]

        if kind == "post":
            mounting_foot(
                station["p"],
                station["out"],
                station["phase"]
            )
            supported_post(station)

        elif kind == "return":
            mounting_foot(
                station["p"],
                station["out"],
                station["phase"],
                station["terminal"]
            )


# ---------------------------------------------------------------------------
# Stern boarding ladder
# ---------------------------------------------------------------------------

for side, x, phase in ((-1, 1.5, 0.0), (1, 2.5, 32.0)):
    vertical_turning(
        x, 0.0,
        [
            (-1.800, 0.046),
            (-1.790, 0.055),
            ( 1.289, 0.055),
            ( 1.300, 0.045)
        ],
        12, LADDER, 1.0,
        hard_rings=(1, 2),
        cap_detail=0.94
    )

    mounting_foot(
        Vector((x + side * 0.146, 0.0, 0.0)),
        Y, phase, ladder_foot=True
    )

    # Eccentric landing ferrules overlap both the stile and the rail.
    for h in (0.640, 1.000):
        records = []

        for dz, radius, eccentricity in (
            (-0.055, 0.053, 0.000),
            (-0.041, 0.068, 0.013),
            ( 0.041, 0.068, 0.013),
            ( 0.055, 0.053, 0.000)
        ):
            center = Vector((
                x + side * eccentricity, 0.0, h + dz
            ))
            records.append(
                (center, X, Y, radius, radius, phase)
            )

        round_loft(
            records, 10, FOOT, 0.98,
            hard_rings=(1, 2),
            cap_detail=0.20
        )


rung_profile = [
    (-0.060, -0.019),
    (-0.049, -0.030),
    ( 0.049, -0.030),
    ( 0.060, -0.019),
    ( 0.060,  0.017),
    ( 0.047,  0.030),
    (-0.047,  0.030),
    (-0.060,  0.017)
]

rung_heights = [-1.70 + 0.28 * i for i in range(8)]

for h in rung_heights:
    horizontal_profile(
        Vector((1.500, 0.0, h)),
        Vector((2.500, 0.0, h)),
        Y, rung_profile, TREAD, 1.0, 0.45
    )


# ---------------------------------------------------------------------------
# Raised deck runners and remaining fitted traction steel
# ---------------------------------------------------------------------------

runner_profile = [
    (-0.025, -0.0004),
    ( 0.025, -0.0004),
    ( 0.025,  0.0210),
    ( 0.017,  0.0300),
    (-0.017,  0.0300),
    (-0.025,  0.0210)
]

for x in (4.35, 2.75):
    horizontal_profile(
        Vector((x, -25.890, 0.0)),
        Vector((x, -0.390, 0.0)),
        X, runner_profile, SKID, 1.0, 0.72
    )


cross_bar_profile = [
    (-0.010, -0.0002),
    ( 0.010, -0.0002),
    ( 0.010,  0.0150),
    (-0.010,  0.0150)
]

for i in range(14):
    y = -0.5 - 1.9 * i

    horizontal_profile(
        Vector((-4.500, y, 0.0)),
        Vector(( 4.500, y, 0.0)),
        Y, cross_bar_profile, SKID, 0.97, 0.30
    )


# Continuous mitred traction cleats with sloping upper edges.
cleat_profile = [
    (-0.051, -0.0006),
    ( 0.051, -0.0006),
    ( 0.051,  0.0190),
    ( 0.040,  0.0300),
    (-0.040,  0.0300),
    (-0.051,  0.0190)
]

cleat_coordinates = [
    (u / 0.051, (h + 0.0006) / 0.0306)
    for u, h in cleat_profile
]

for i in range(11):
    cy = -1.0 - 2.5 * i
    sections = []

    for x, y_offset in (
        (3.310, -0.119),
        (3.550,  0.119),
        (3.790, -0.119)
    ):
        sections.append([
            Vector((x, cy + y_offset + u, h))
            for u, h in cleat_profile
        ])

    loft(
        sections, SKID, 1.0, False,
        cap_detail=0.72,
        local_coords=[cleat_coordinates] * 3
    )


arc_centers = [
    (-4.10, -16.65),
    (-3.71, -16.55),
    (-3.30, -16.51),
    (-2.90, -16.51),
    (-2.49, -16.55),
    (-2.10, -16.65),
    (-1.71, -16.79),
    (-1.35, -16.97),
    (-1.01, -17.19),
    (-0.70, -17.45),
    (-0.42, -17.75),
    (-0.18, -18.08),
    ( 0.03, -18.43),
    ( 0.19, -18.80),
    ( 0.31, -19.19),
    ( 0.38, -19.59),
    ( 0.40, -20.00)
]

arc_origin = Vector((-3.10, -20.00, 0.0))

wear_bar_profile = [
    (-0.035, -0.0005),
    ( 0.035, -0.0005),
    ( 0.035,  0.0190),
    ( 0.025,  0.0300),
    (-0.025,  0.0300),
    (-0.035,  0.0190)
]

for x, y in arc_centers:
    center = Vector((x, y, 0.0))
    radial = (center - arc_origin).normalized()
    tangent = Vector((radial.y, -radial.x, 0.0))

    horizontal_profile(
        center - tangent * 0.105,
        center + tangent * 0.105,
        radial, wear_bar_profile, SKID, 1.0, 0.68
    )


# ---------------------------------------------------------------------------
# Assemble and validate the single stationary asset
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)

if triangle_count > 12000:
    raise RuntimeError(
        "NorthboundRails exceeds the triangle budget: "
        + str(triangle_count)
    )

if not (
    len(verts) == len(rib_phase) == len(local_u) == len(local_v)
):
    raise RuntimeError("Inconsistent vertex attribute data")

if not (
    len(faces) == len(face_mats)
    == len(face_detail) == len(face_smooth)
):
    raise RuntimeError("Inconsistent face attribute data")

mesh = bpy.data.meshes.new("NorthboundRails")
mesh.from_pydata(verts, [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for index, poly in enumerate(mesh.polygons):
    poly.material_index = face_mats[index]
    poly.use_smooth = face_smooth[index]


def float_attribute(name, domain, values):
    attr = mesh.attributes.new(
        name=name,
        type='FLOAT',
        domain=domain
    )
    attr.data.foreach_set("value", values)
    return attr


float_attribute("detail", 'FACE', face_detail)
float_attribute("rib_phase", 'POINT', rib_phase)
float_attribute("local_u", 'POINT', local_u)
float_attribute("local_v", 'POINT', local_v)

# Recalculate each closed component independently while retaining the
# intended hard edges at tube ends, mounting shoulders and plate folds.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.verts.index_update()

for edge in bm.edges:
    a = edge.verts[0].index
    b = edge.verts[1].index
    edge.smooth = (min(a, b), max(a, b)) not in sharp_edges

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if any(len(edge.link_faces) != 2 for edge in bm.edges):
    bm.free()
    raise RuntimeError("Open component boundary in NorthboundRails")

if any(face.calc_area() < 1.0e-12 for face in bm.faces):
    bm.free()
    raise RuntimeError("Degenerate surface in NorthboundRails")

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 12000:
    raise RuntimeError("Final triangulated mesh exceeds 12,000 triangles")

detail = mesh.attributes.get("detail")

if (
    detail is None
    or detail.domain != 'FACE'
    or detail.data_type != 'FLOAT'
):
    raise RuntimeError("Missing face detail attribute")

# The elevated starboard opening must stay clear throughout its full width.
for v in mesh.vertices:
    p = v.co
    if (
        p.x < -4.30
        and p.z > 0.035
        and -21.39999 < p.y < -18.60001
    ):
        raise RuntimeError("Geometry intrudes into the starboard opening")

asset = bpy.data.objects.new("NorthboundRails", mesh)
bpy.context.scene.collection.objects.link(asset)

asset.location = (0.0, 0.0, 0.0)
asset.rotation_euler = (0.0, 0.0, 0.0)
asset.scale = (1.0, 1.0, 1.0)

asset["triangle_count"] = len(mesh.loop_triangles)
asset["ship_coordinates"] = True
asset["texture_resolution"] = 2048
asset["starboard_gate_y_min"] = -21.4
asset["starboard_gate_y_max"] = -18.6
asset["weathering_seed"] = SEED

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((5.6, -49.1, -0.76), (24.8, 15.2, 9), 1),    # port
    ((-24.8, -49.1, -0.76), (-5.6, 15.2, 9), 1),    # star
    ((-4.8, 1.2, -0.76), (4.8, 20.2, 9), 1),    # stern
    ((-4.8, -54.1, -0.76), (4.8, -35.1, 9), 1),    # bow
    ((-4.8, -34.1, 6.3), (4.8, 0.2, 26), 1),    # above
    ((-4, -25, 0.8), (4, -11.2, 2.3), 1),    # deck
    ((3.6, -11, 0.8), (4.3, -0.5, 2.2), 1),    # alleyP
    ((-4.3, -11, 0.8), (-3.6, -0.5, 2.2), 1),    # alleyS
    ((-3.2, -32.5, 3.1), (3.2, -26, 4.4), 1),    # fore
    ((-2.6, -10, 0.8), (2.6, -1.5, 2.2), 1),    # cabin
]
