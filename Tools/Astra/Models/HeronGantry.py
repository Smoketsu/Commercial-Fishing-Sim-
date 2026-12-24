import bpy
import bmesh
import math
import random
from mathutils import Vector

# HeronGantry
# BLUE HERON, fixed vessel coordinates in metres.
# Port folding net crane and independent starboard engine exhaust.
# One static mesh, one bake material, no UV generation.

SEED = 184603
random.seed(SEED)

V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))
PI = math.pi
TAU = 2.0 * PI
LIMIT = 30000

A = V((2.88, -9.63, 3.48))
B = V((3.00, -5.10, 5.95))
C = V((3.17, -1.85, 5.21))
D = V((3.17, -1.85, 3.97))

PEDESTAL = V((2.88, -9.63, 0.0))
STACK = V((-3.24, -1.16, 0.0))

# Linear base colour, metallic, roughness, paint susceptibility.
BUFF = ((0.436, 0.281, 0.137), 0.025, 0.485, 1.00)
BUFF_L = ((0.486, 0.325, 0.171), 0.025, 0.510, 0.92)
BUFF_D = ((0.340, 0.205, 0.092), 0.035, 0.535, 1.08)
BUFF_O = ((0.389, 0.240, 0.111), 0.030, 0.515, 1.13)
BUFF_R = ((0.422, 0.254, 0.110), 0.025, 0.445, 0.86)
STEEL = ((0.185, 0.205, 0.211), 0.865, 0.335, 0.00)
DSTEEL = ((0.064, 0.077, 0.083), 0.785, 0.415, 0.00)
BRIGHT = ((0.391, 0.431, 0.447), 0.945, 0.215, 0.00)
CHROME = ((0.529, 0.558, 0.569), 0.975, 0.145, 0.00)
WIRE = ((0.212, 0.240, 0.245), 0.910, 0.300, 0.00)
GALV = ((0.253, 0.281, 0.279), 0.755, 0.390, 0.00)
SHIELD = ((0.288, 0.296, 0.273), 0.695, 0.425, 0.00)
LAGGING = ((0.165, 0.164, 0.145), 0.295, 0.645, 0.00)
HOT_STEEL = ((0.154, 0.142, 0.118), 0.755, 0.460, 0.00)
SOOT = ((0.008, 0.009, 0.009), 0.025, 0.865, 0.00)
RUBBER = ((0.010, 0.014, 0.016), 0.005, 0.615, 0.00)
HOSE = ((0.016, 0.022, 0.024), 0.015, 0.510, 0.00)
GASKET = ((0.007, 0.009, 0.010), 0.005, 0.675, 0.00)
BRONZE = ((0.241, 0.142, 0.054), 0.765, 0.355, 0.00)
GLASS = ((0.169, 0.210, 0.207), 0.105, 0.315, 0.00)
LAMP = ((0.107, 0.125, 0.123), 0.565, 0.435, 0.00)

# Oil exposure, thermal exposure, mechanical contact.
NORMAL_SERVICE = (0.0, 0.0, 0.0)
GREASY = (0.96, 0.0, 0.0)
OILED = (0.52, 0.0, 0.0)
POLISHED = (0.12, 0.0, 1.0)
PIN = (0.63, 0.0, 0.85)
CARBON = (0.0, 1.0, 0.0)
HEAT = (0.0, 0.30, 0.0)
SHINE = (0.0, 0.0, 0.72)

# Face edge classifications.
PLAIN = 0
CUT = 1
ROUND = 2
WEB = 3
WELDED = 4
SHELL = 5


# ---------------------------------------------------------------------------
# Material
# ---------------------------------------------------------------------------

def make_material():
    mat = bpy.data.materials.new("HeronGantry_AtlanticService")
    mat.use_nodes = True
    mat.diffuse_color = (*BUFF[0], 1.0)

    tree = mat.node_tree
    tree.nodes.clear()
    nodes = tree.nodes
    links = tree.links
    lanes = {}

    def node(kind, label, col=0):
        n = nodes.new(kind)
        n.name = label
        n.label = label
        row = lanes.get(col, 0)
        lanes[col] = row + 1
        n.location = (-5100 + col*215, 1800-row*195)
        return n

    def put(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def mathnode(op, a, b=0.0, col=5, clamp=False):
        n = node("ShaderNodeMath", op, col)
        n.operation = op
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b, col=5):
        return mathnode('ADD', a, b, col)

    def sub(a, b, col=5):
        return mathnode('SUBTRACT', a, b, col)

    def mul(a, b, col=5):
        return mathnode('MULTIPLY', a, b, col)

    def div(a, b, col=5):
        return mathnode('DIVIDE', a, b, col)

    def minimum(a, b, col=5):
        return mathnode('MINIMUM', a, b, col)

    def maximum(a, b, col=5):
        return mathnode('MAXIMUM', a, b, col)

    def absolute(a, col=5):
        return mathnode('ABSOLUTE', a, 0.0, col)

    def saturate(a, col=5):
        return mathnode('MULTIPLY', a, 1.0, col, True)

    def inverse(a, col=5):
        return sub(1.0, a, col)

    def remap(value, lo, hi, label, col=5):
        n = node("ShaderNodeMapRange", label, col)
        n.interpolation_type = 'SMOOTHERSTEP'
        n.clamp = True
        put(n.inputs["Value"], value)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs["Result"]

    def near(value, inner, outer, label, col=5):
        return inverse(remap(value, inner, outer, label, col), col+1)

    def band(value, center, inner, outer, label, col=5):
        return near(absolute(sub(value, center, col), col),
                    inner, outer, label, col+1)

    def mix(fac, a, b, label, col=10, blend='MIX'):
        n = node("ShaderNodeMixRGB", label, col)
        n.blend_type = blend
        put(n.inputs[0], fac)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def tint(a, b, label, col=10):
        return mix(1.0, a, b, label, col, 'MULTIPLY')

    def attr(name):
        n = node("ShaderNodeAttribute", name, 0)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n

    def split(v, label, col=1):
        n = node("ShaderNodeSeparateXYZ", label, col)
        put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def vector_math(op, a, b, label, col=1):
        n = node("ShaderNodeVectorMath", label, col)
        n.operation = op
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        if op == 'DISTANCE':
            return n.outputs["Value"]
        return n.outputs["Vector"]

    def stretch(v, scale, label, col=1):
        return vector_math('MULTIPLY', v, scale, label, col)

    def noise(v, scale, detail, rough, distortion, label, col=2):
        n = node("ShaderNodeTexNoise", label, col)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def distance2(a, b, col=5):
        return mathnode(
            'SQRT', add(mul(a, a, col), mul(b, b, col), col+1),
            0.0, col+2
        )

    tex = node("ShaderNodeTexCoord", "Vessel coordinates", 0)
    co = tex.outputs["Object"]
    px, py, pz = split(co, "Ship datum")

    coat = attr("coat").outputs["Color"]
    metal0, rough0, paint = split(
        attr("finish").outputs["Vector"], "Coating specification"
    )
    oil, heat, contact = split(
        attr("service").outputs["Vector"], "Service exposure"
    )
    d0, d2, weld_weight = split(
        attr("edge_a").outputs["Vector"], "Flange and rolled edge distances"
    )
    d1, d3, down_edge = split(
        attr("edge_b").outputs["Vector"], "Frame and upper edge distances"
    )
    hub_y, hub_z, hub_r = split(
        attr("bearing").outputs["Vector"], "Nearest bearing centre"
    )
    pedestal_zone, stack_zone, panel_zone = split(
        attr("fabrication").outputs["Vector"], "Fabricated component masks"
    )

    # Independent physical scales prevent repeated texture patterns.
    broad = noise(co, 0.89, 3.5, 0.57, 0.14, "Long-term chalking")
    repairs = noise(co, 2.31, 2.3, 0.53, 0.12, "Old roller repairs")
    bloom = noise(co, 7.65, 4.0, 0.62, 0.18, "Paint bloom")
    corrosion = noise(co, 25.0, 4.2, 0.69, 0.18, "Broken corrosion boundary")
    pits = noise(co, 83.0, 3.2, 0.69, 0.07, "Metal pitting")
    grain = noise(co, 315.0, 2.1, 0.61, 0.03, "Paint and metal tooth")
    fine = noise(co, 149.0, 2.7, 0.65, 0.09, "Crystalline deposits")

    run_co = stretch(co, (1.0, 1.0, 0.055), "Gravity-aligned drainage")
    rain = noise(run_co, 31.0, 3.4, 0.61, 0.18, "Long gravity streaks")
    rivulets = noise(run_co, 87.0, 2.5, 0.65, 0.09, "Narrow drainage paths")
    scratch_co = stretch(co, (0.34, 4.5, 11.0), "Directional abrasion")
    scratches = noise(scratch_co, 19.0, 2.5, 0.61, 0.08, "Dragged scuffs")
    roller_co = stretch(co, (1.0, 1.0, 0.48), "Hand rolled coats")
    roller = noise(roller_co, 4.1, 2.0, 0.49, 0.08, "Soft repair boundaries")

    # Broad calm areas of warm marine paint.
    chalk = remap(broad, 0.27, 0.71, "Sun-bleached areas", 3)
    faded = mix(
        chalk,
        (0.901, 0.908, 0.919, 1.0),
        (1.103, 1.108, 1.119, 1.0),
        "Twenty years of fading", 4
    )
    base = tint(coat, faded, "Original coating", 5)

    repair_field = add(mul(repairs, 0.77, 3), mul(roller, 0.23, 3), 4)
    repair_mask = mul(
        remap(repair_field, 0.627, 0.694, "Soft roller edges", 5),
        paint, 6
    )
    repair_color = mix(
        bloom, (0.348, 0.204, 0.086, 1.0),
        (0.469, 0.294, 0.133, 1.0),
        "Replacement buff paint", 5
    )
    base = mix(mul(repair_mask, 0.61, 7), base, repair_color,
               "Local maintenance patches", 8)

    bloom_color = mix(
        bloom, (0.935, 0.941, 0.945, 1.0),
        (1.063, 1.056, 1.047, 1.0), "Subtle marine bloom", 5
    )
    base = tint(base, bloom_color, "Calm weathered paint", 9)

    # Metric distances to fabricated edges, excluding cylinder facet lines.
    across = minimum(d0, d2, 2)
    along = minimum(d1, d3, 2)
    edge = minimum(across, along, 3)
    paint_edge_width = add(0.0020, mul(corrosion, 0.0130, 3), 4)
    arris = near(div(edge, paint_edge_width, 5),
                 0.11, 1.20, "Exposed arrises", 6)
    broken_edge = remap(
        add(mul(corrosion, 0.65, 3), mul(pits, 0.35, 3), 4),
        0.305, 0.655, "Interrupted edge wear", 5
    )
    edge_loss = mul(mul(arris, broken_edge, 8), paint, 9)

    # Rolled shell butt welds and the longitudinal seam.
    dx = sub(px, 2.88, 3)
    dy = add(py, 9.63, 3)
    azimuth = mathnode('ARCTAN2', dy, dx, 4)
    shell_long = absolute(
        add(mul(dx, 0.807, 4), mul(dy, -0.590, 4), 5), 6
    )
    shell_long = mul(
        near(shell_long, 0.0015, 0.0080, "Pedestal longitudinal weld", 7),
        remap(dx, -0.22, -0.03, "Visible shell seam", 6), 9
    )

    shell_weld = maximum(
        band(pz, 0.214, 0.0015, 0.0080, "Foundation weld", 4),
        band(pz, 2.423, 0.0015, 0.0075, "Rolled shell butt weld", 4), 7
    )
    shell_weld = maximum(
        shell_weld,
        band(pz, 3.149, 0.0015, 0.0090, "Slew housing weld", 4), 8
    )
    shell_weld = mul(maximum(shell_weld, shell_long, 10),
                     pedestal_zone, 11)

    # Welds between the boom webs, flanges and stiffeners.
    weld_distance = absolute(sub(edge, 0.0045, 4), 5)
    toe = near(weld_distance, 0.0006, 0.0045, "Weld bead profile", 6)
    toe = mul(toe, weld_weight, 8)
    weld = maximum(toe, shell_weld, 12)
    weld_texture = add(0.67, mul(fine, 0.58, 5), 6)
    weld_height = mul(weld, weld_texture, 13)

    weld_corner = mul(
        near(edge, 0.002, 0.032, "Weld toe dirt", 5),
        weld_weight, 7
    )
    weld_corner = maximum(
        weld_corner, mul(shell_weld, 0.93, 12), 13
    )

    # Gravity streaks originate at real welds and upper stiffener edges.
    # Their visible width decreases as they descend.
    drainage = add(mul(rain, 0.67, 4), mul(rivulets, 0.33, 4), 5)

    def drainage_from(down, reach, source, label, col=8):
        t = saturate(div(down, reach, col), col+1)
        field = sub(drainage, mul(t, 0.135, col+1), col+2)
        stripes = remap(field, 0.529, 0.683, label, col+3)
        start = remap(down, -0.011, 0.015, "Streak start", col+1)
        end = inverse(remap(t, 0.55, 1.0, "Streak taper", col+2), col+3)
        return mul(mul(stripes, mul(start, end, col+4), col+5),
                   source, col+6)

    web_runs = drainage_from(
        down_edge, 0.38, weld_weight, "Runs below frame welds", 7
    )

    # The ring has sixteen radial fasteners.
    # Each leak is tied to its fastener's angular position.
    ring_phase = mul(azimuth, 8.0, 5)
    ring_lateral = absolute(mathnode('SINE', ring_phase, 0.0, 6), 7)
    ring_drop = sub(3.278, pz, 5)
    ring_t = saturate(div(ring_drop, 0.95, 6), 7)
    ring_width = sub(0.53, mul(ring_t, 0.42, 8), 9)
    ring_offset = mul(sub(rivulets, 0.5, 6), 0.085, 7)
    ring_source = near(
        div(absolute(add(ring_lateral, ring_offset, 9), 10),
            ring_width, 11),
        0.05, 1.0, "Slew bolt runoff paths", 12
    )
    ring_source = mul(
        ring_source,
        remap(bloom, 0.34, 0.62, "Individual leaking fasteners", 7), 14
    )
    ring_source = mul(ring_source, pedestal_zone, 15)
    ring_falloff = mul(
        remap(ring_drop, -0.025, 0.015, "Bolt streak origins", 7),
        inverse(remap(ring_t, 0.49, 1.0, "Fading ring streaks", 8), 9), 10
    )
    ring_runs = mul(ring_source, ring_falloff, 16)

    shell_runs = drainage_from(
        sub(2.423, pz, 5), 0.48, pedestal_zone,
        "Runs below the rolled seam", 8
    )
    foot_runs = drainage_from(
        sub(0.222, pz, 5), 0.215, pedestal_zone,
        "Rust below the foot weld", 8
    )

    # Rust starts beneath the five pairs of tread sockets.
    rung_height = mathnode(
        'FLOORED_MODULO', sub(2.00, pz, 5), 0.340, 6
    )
    rung_lateral = absolute(sub(absolute(dy, 5), 0.143, 6), 7)
    rung_width = sub(
        0.034, mul(saturate(div(rung_height, 0.29, 7), 8), 0.026, 9), 10
    )
    rung_mask = near(
        div(rung_lateral, rung_width, 11),
        0.08, 1.02, "Socket runoff width", 12
    )
    rung_zone = mul(
        remap(dx, 0.28, 0.34, "Outboard climbing recess", 5),
        mul(
            remap(pz, 0.315, 0.430, "Lowest tread runoff", 5),
            inverse(remap(pz, 2.00, 2.03, "Highest tread", 5), 6), 7
        ), 8
    )
    rung_runs = mul(
        mul(rung_mask, rung_zone, 14),
        mul(
            inverse(remap(rung_height, 0.13, 0.29,
                          "Fading tread streaks", 8), 9),
            remap(rain, 0.30, 0.61, "Broken socket deposits", 8), 10
        ), 15
    )
    rung_runs = mul(rung_runs, pedestal_zone, 16)

    # Projected bearing circles and downward trails.
    # Bearing data is constant on each associated fabricated component.
    hy = sub(py, hub_y, 3)
    hz = sub(pz, hub_z, 3)
    radial_distance = distance2(hy, hz, 4)
    hub_active = remap(hub_r, 0.005, 0.030, "Bearing area", 4)
    bearing_edge = absolute(sub(radial_distance, hub_r, 7), 8)
    bearing_edge = mul(
        near(bearing_edge, 0.003, 0.024, "Bearing seat corrosion", 9),
        hub_active, 11
    )

    hub_drop = sub(sub(hub_z, pz, 5), mul(hub_r, 0.72, 5), 6)
    hub_t = saturate(div(hub_drop, 0.57, 7), 8)
    hub_width = add(
        0.006, mul(mul(hub_r, 0.32, 7), inverse(hub_t, 8), 9), 10
    )
    hub_offset = absolute(
        sub(absolute(add(hy, mul(sub(rain, 0.5, 5), 0.025, 6), 7), 8),
            mul(hub_r, 0.47, 7), 9), 10
    )
    hub_trail = near(div(hub_offset, hub_width, 11),
                     0.10, 1.12, "Tapered bearing trails", 12)
    hub_trail = mul(
        hub_trail,
        mul(
            remap(hub_drop, -0.02, 0.016, "Bearing drip start", 8),
            inverse(remap(hub_t, 0.45, 1.0, "Bearing drip end", 8), 9), 10
        ), 14
    )
    hub_trail = mul(hub_trail, hub_active, 15)
    hub_trail = mul(
        hub_trail, add(0.42, mul(rain, 0.68, 7), 8), 16
    )

    # Salt water and accumulated dirt around the deck foundations.
    foot_zone = inverse(
        remap(pz, 0.065, 0.69, "Deck wash zone", 4), 5
    )
    low_zone = inverse(
        remap(pz, 0.18, 1.44, "Low salt accumulation", 4), 5
    )
    fastener_dirt = mul(
        near(edge, 0.001, 0.012, "Fastener recess deposits", 5),
        0.31, 7
    )
    corner_dirt = maximum(weld_corner, fastener_dirt, 14)
    corner_dirt = maximum(corner_dirt, bearing_edge, 15)

    trails = maximum(web_runs, shell_runs, 15)
    trails = maximum(trails, mul(foot_runs, 1.18, 15), 16)
    trails = maximum(trails, mul(ring_runs, 0.93, 16), 17)
    trails = maximum(trails, mul(rung_runs, 0.74, 16), 18)
    trails = maximum(trails, hub_trail, 19)
    trails = mul(trails, paint, 20)
    trails = saturate(trails, 21)

    # Chipping is restricted to impact edges, welds and exposed foundations.
    # The large uninterrupted plate areas retain their enamel.
    weld_loss = mul(
        mul(weld_corner, paint, 14),
        remap(corrosion, 0.49, 0.68, "Corroded weld toes", 7), 15
    )
    foot_loss = mul(
        mul(foot_zone, paint, 7),
        mul(
            maximum(arris, weld_corner, 14),
            remap(bloom, 0.39, 0.65, "Foundation paint loss", 7), 15
        ), 16
    )
    bearing_loss = mul(
        mul(bearing_edge, paint, 12),
        remap(corrosion, 0.36, 0.65, "Bearing seat chips", 8), 13
    )
    loss = maximum(edge_loss, weld_loss, 16)
    loss = maximum(loss, foot_loss, 17)
    loss = maximum(loss, bearing_loss, 18)
    loss = saturate(loss, 19)

    primer_mask = mul(
        maximum(
            near(div(edge, paint_edge_width, 6),
                 0.62, 1.97, "Primer fringe", 7),
            mul(weld_corner, 0.57, 14), 15
        ),
        mul(paint, broken_edge, 10), 16
    )
    primer_mask = saturate(primer_mask, 17)
    base = mix(
        primer_mask, base, (0.189, 0.069, 0.028, 1.0),
        "Red oxide primer beneath chips", 18
    )

    oxidation = add(
        add(mul(bloom, 0.46, 5), mul(corrosion, 0.32, 5), 6),
        add(mul(foot_zone, 0.20, 6), mul(corner_dirt, 0.23, 15), 16), 17
    )
    oxidation = remap(
        oxidation, 0.31, 0.61, "Oxidation at damaged steel", 18
    )
    oxidation = mul(oxidation, inverse(mul(contact, 0.92, 8), 9), 19)

    oxide_color = mix(
        corrosion, (0.046, 0.012, 0.0035, 1.0),
        (0.284, 0.072, 0.011, 1.0), "Layered iron oxides", 9
    )
    steel_color = mix(
        pits, (0.097, 0.114, 0.121, 1.0),
        (0.248, 0.270, 0.272, 1.0), "Exposed dark steel", 9
    )
    exposed = mix(oxidation, steel_color, oxide_color,
                  "Damaged substrate", 20)
    base = mix(loss, base, exposed, "Local enamel loss", 21)

    stain_color = mix(
        rain, (0.092, 0.024, 0.006, 1.0),
        (0.249, 0.077, 0.016, 1.0), "Washed iron deposits", 10
    )
    base = mix(mul(trails, 0.70, 22), base, stain_color,
               "Gravity-driven oxide stains", 23)

    # Sparse salt bloom accumulates at corners and low on the vessel.
    salt_field = add(mul(fine, 0.43, 5), mul(bloom, 0.57, 5), 6)
    salt = remap(salt_field, 0.535, 0.708, "Sea salt crystals", 7)
    salt_weight = add(
        0.014, add(mul(low_zone, 0.17, 7), mul(corner_dirt, 0.23, 16), 17), 18
    )
    salt = mul(salt, salt_weight, 19)
    salt = mul(salt, inverse(mul(oil, 0.85, 8), 9), 20)
    base = mix(salt, base, (0.567, 0.584, 0.536, 1.0),
               "Accumulated salt", 24)

    dirt = add(mul(foot_zone, 0.48, 7), mul(corner_dirt, 0.28, 16), 17)
    dirt = mul(
        dirt, remap(bloom, 0.23, 0.71, "Irregular trapped grime", 7), 18
    )
    dirt = saturate(dirt, 19)
    base = mix(dirt, base, (0.024, 0.029, 0.024, 1.0),
               "Deck and corner grime", 25)

    # Oil film at the ram glands, swivel and sheave bearings.
    oily = mul(
        oil, add(0.22, mul(remap(bloom, 0.22, 0.68,
                                "Oil accumulation", 6), 0.78, 7), 8), 9
    )
    oil_drip = mul(
        hub_trail,
        remap(rivulets, 0.36, 0.61, "Grease weeping paths", 8), 17
    )
    oily = maximum(mul(oily, 0.66, 10), mul(oil_drip, 0.45, 18), 19)
    oily = saturate(oily, 20)
    oil_color = mix(
        grain, (0.012, 0.014, 0.011, 1.0),
        (0.047, 0.037, 0.019, 1.0), "Old hydraulic oil", 10
    )
    base = mix(oily, base, oil_color, "Greased pivots and glands", 26)

    # Contact polish occurs only on exposed working surfaces.
    polished = mul(
        contact,
        add(0.28, mul(remap(scratches, 0.27, 0.73,
                            "Contact abrasion", 6), 0.72, 7), 8), 9
    )
    base = mix(mul(polished, 0.38, 10), base,
               (0.467, 0.497, 0.510, 1.0),
               "Hand, wire and net polish", 27)

    # Heat tint and carbon build-up on the upper exhaust.
    heat_height = add(pz, mul(sub(rain, 0.5, 5), 0.115, 6), 7)
    thermal = mul(
        remap(heat_height, 3.82, 4.56, "Heat-affected steel", 8),
        stack_zone, 9
    )
    thermal = maximum(thermal, mul(heat, 0.62, 8), 10)
    temper = mix(
        remap(heat_height, 4.075, 4.470, "Temper transition", 8),
        (0.259, 0.173, 0.085, 1.0),
        (0.090, 0.102, 0.145, 1.0),
        "Straw and blue heat colour", 11
    )
    base = mix(mul(thermal, 0.68, 12), base, temper,
               "Exhaust heat discolouration", 28)

    carbon = mul(
        remap(heat_height, 4.345, 4.845, "Exhaust soot gradient", 8),
        stack_zone, 9
    )
    carbon = maximum(carbon, mul(heat, 0.94, 9), 10)
    carbon = saturate(
        mul(carbon, add(0.82, mul(pits, 0.34, 9), 10), 11), 12
    )
    base = mix(carbon, base, (0.008, 0.009, 0.009, 1.0),
               "Combustion carbon", 29)

    # Metallic and roughness remain physically bounded.
    exposed_metal = mul(inverse(oxidation, 19), 0.89, 20)
    metallic = add(
        mul(metal0, inverse(loss, 20), 21),
        mul(loss, exposed_metal, 21), 22
    )
    metallic = maximum(metallic, mul(polished, 0.915, 10), 23)
    metallic = mul(metallic, inverse(mul(trails, 0.73, 22), 23), 24)
    metallic = mul(metallic, inverse(salt, 21), 25)
    metallic = mul(metallic, inverse(mul(carbon, 0.95, 13), 14), 26)
    metallic = mul(metallic, inverse(mul(oily, 0.34, 21), 22), 27)
    metallic = saturate(metallic, 28)

    roughness = add(rough0, mul(sub(bloom, 0.5, 5), 0.165, 6), 7)
    roughness = add(roughness, mul(mul(chalk, paint, 7), 0.047, 8), 9)
    roughness = sub(roughness, mul(repair_mask, 0.057, 8), 10)
    roughness = add(roughness, mul(mul(loss, oxidation, 20), 0.23, 21), 22)
    roughness = add(roughness, mul(salt, 0.24, 21), 23)
    roughness = add(roughness, mul(trails, 0.112, 22), 24)
    wet = mul(
        inverse(remap(broad, 0.25, 0.55, "Wet patches", 6), 7),
        add(0.069, mul(low_zone, 0.073, 8), 9), 10
    )
    roughness = sub(roughness, wet, 25)
    roughness = sub(roughness, mul(oily, 0.305, 21), 26)
    roughness = sub(roughness, mul(polished, 0.120, 10), 27)
    roughness = add(roughness, mul(carbon, 0.415, 13), 28)
    roughness = minimum(maximum(roughness, 0.105, 29), 0.945, 30)

    # Weld relief, slight plate dishing, pitting and directional scratches.
    # All small seams and surface damage remain in the normal map.
    frame_dist = near(along, 0.012, 0.190, "Plate frame support", 6)
    flange_dist = near(across, 0.008, 0.105, "Plate flange support", 6)
    hollow = mul(
        mul(inverse(frame_dist, 8), inverse(flange_dist, 8), 9),
        panel_zone, 10
    )
    dish = mul(hollow, add(0.72, mul(broad, 0.52, 7), 8), 11)

    scuff = remap(scratches, 0.652, 0.807, "Abrasion grooves", 6)
    scuff = mul(scuff, add(0.18, mul(contact, 0.82, 7), 8), 9)
    relief = add(mul(grain, 0.053, 6), mul(pits, 0.038, 6), 7)
    relief = add(relief, mul(weld_height, 0.82, 14), 15)
    relief = sub(relief, mul(dish, 0.58, 12), 16)
    relief = sub(relief, mul(loss, 0.195, 20), 21)
    relief = sub(relief, mul(scuff, 0.095, 10), 22)
    relief = add(relief, mul(mul(salt, fine, 21), 0.085, 22), 23)

    bump = node("ShaderNodeBump", "Welds and worked steel", 31)
    bump.inputs["Strength"].default_value = 0.56
    bump.inputs["Distance"].default_value = 0.0036
    put(bump.inputs["Height"], relief)

    bsdf = node("ShaderNodeBsdfPrincipled", "Atlantic industrial finish", 33)
    output = node("ShaderNodeOutputMaterial", "Baked marine surface", 35)
    put(bsdf.inputs["Base Color"], base)
    put(bsdf.inputs["Metallic"], metallic)
    put(bsdf.inputs["Roughness"], roughness)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Closed mesh fabrication primitives
# ---------------------------------------------------------------------------

verts = []
faces = []
fdata = []
extras = []
triangles = 0
quality = 1.0
component = 0
bearing = (0.0, 0.0, 0.0)


def point(p):
    verts.append(tuple(p))
    return len(verts)-1


def points(ps):
    return [point(p) for p in ps]


def face(ids, finish, smooth=False, mode=PLAIN, detail=None,
         service=NORMAL_SERVICE):
    global triangles
    ids = tuple(ids)
    faces.append(ids)
    fdata.append((finish, smooth, mode, detail, service,
                  component, bearing))
    triangles += len(ids)-2


def frame(axis, preferred=None):
    d = V(axis).normalized()
    if preferred is None:
        preferred = X if abs(d.x) < 0.88 else Y
    ref = V(preferred)
    u = ref-d*d.dot(ref)
    if u.length_squared < 1.0e-12:
        ref = Z if abs(d.z) < 0.92 else Y
        u = ref-d*d.dot(ref)
    u.normalize()
    return u, d.cross(u).normalized(), d


def segments(n):
    if n <= 6:
        return n
    if n >= 40:
        floor = 24
    elif n >= 32:
        floor = 20
    elif n >= 24:
        floor = 16
    elif n >= 16:
        floor = 10
    elif n >= 10:
        floor = 8
    else:
        floor = 6
    return max(floor, int(round(n*quality*0.5))*2)


def bridge(a, b, finish, smooth=False, mode=PLAIN, detail=None,
           reverse=False, service=NORMAL_SERVICE):
    for i in range(len(a)):
        j = (i+1) % len(a)
        ids = (a[i], a[j], b[j], b[i])
        face(ids[::-1] if reverse else ids,
             finish, smooth, mode, detail, service)


def cap(ring, finish, reverse=False, detail=None,
        service=NORMAL_SERVICE):
    face(ring[::-1] if reverse else ring,
         finish, False, PLAIN, detail, service)


def circle(c, u, v, radius, n, phase=0.0):
    return points([
        c+radius*(u*math.cos(phase+TAU*i/n) +
                  v*math.sin(phase+TAU*i/n))
        for i in range(n)
    ])


def turn(c, axis, profile, finish, n=16, bands=None,
         preferred=None, phase=0.0, detail=None, fixed=False,
         service=NORMAL_SERVICE, band_service=None,
         cap_finish=None, flat=None):
    c = V(c)
    u, v, d = frame(axis, preferred)
    n = n if fixed else segments(n)
    rings = []

    for t, r in profile:
        center = c+d*t
        if flat is None:
            ring = circle(center, u, v, r, n, phase)
        else:
            limit = flat(t, r)
            coords = []
            for j in range(n):
                angle = phase+TAU*j/n
                a = r*math.cos(angle)
                b = r*math.sin(angle)
                a = max(-limit, min(limit, a))
                coords.append(center+u*a+v*b)
            ring = points(coords)
        rings.append(ring)

    cf = cap_finish or finish
    cap(rings[0], cf, True, detail, service)

    for i in range(len(rings)-1):
        t0, r0 = profile[i]
        t1, r1 = profile[i+1]
        material = bands.get(i, finish) if bands else finish
        exposure = band_service.get(i, service) if band_service else service
        radial = abs(t1-t0) > abs(r1-r0)*0.28
        smooth = radial and n > 6
        mode = ROUND if radial else PLAIN
        bridge(rings[i], rings[i+1], material, smooth,
               mode, detail, False, exposure)

    cap(rings[-1], cf, False, detail, service)


def rod(a, b, radius, finish, n=12, detail=None,
        service=NORMAL_SERVICE):
    a, b = V(a), V(b)
    d = b-a
    if d.length < 1.0e-7:
        return
    turn(a, d, [(0.0, radius), (d.length, radius)],
         finish, n, detail=detail, service=service)


def drum(c, axis, radius, length, finish, n=16,
         bevel=0.0, detail=None, service=NORMAL_SERVICE):
    h = length*0.5
    b = min(bevel, radius*0.33, length*0.32)
    if b > 0.00001:
        profile = [
            (-h, radius-b), (-h+b, radius),
            (h-b, radius), (h, radius-b)
        ]
    else:
        profile = [(-h, radius), (h, radius)]
    turn(c, axis, profile, finish, n,
         detail=detail, service=service)


def annulus(c, axis, inner, outer, length, finish, n=16,
            detail=None, inside=None, service=NORMAL_SERVICE):
    c = V(c)
    u, v, d = frame(axis)
    n = segments(n)
    h = d*(length*0.5)
    a = circle(c-h, u, v, outer, n)
    b = circle(c+h, u, v, outer, n)
    ai = circle(c-h, u, v, inner, n)
    bi = circle(c+h, u, v, inner, n)
    bridge(a, b, finish, True, ROUND, detail, False, service)
    bridge(ai, bi, inside or finish, True, PLAIN, detail, True, service)
    bridge(ai, a, finish, False, PLAIN, detail, False, service)
    bridge(b, bi, finish, False, PLAIN, detail, False, service)


def rect(w, h, cut=0.0):
    a, b = w*0.5, h*0.5
    cut = min(cut, a*0.76, b*0.76)
    if cut <= 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [
        (-a+cut, -b), (a-cut, -b),
        (a, -b+cut), (a, b-cut),
        (a-cut, b), (-a+cut, b),
        (-a, b-cut), (-a, -b+cut)
    ]


def outline(c, u, v, coords):
    c = V(c)
    return points([c+u*a+v*b for a, b in coords])


def polygon_area(coords):
    return sum(
        coords[i][0]*coords[(i+1) % len(coords)][1] -
        coords[(i+1) % len(coords)][0]*coords[i][1]
        for i in range(len(coords))
    )


def plate(c, u, v, coords, thickness, finish, detail=None,
          service=NORMAL_SERVICE, bevel=0.0, welded=False):
    c = V(c)
    u = V(u).normalized()
    v = V(v).normalized()
    axis = u.cross(v).normalized()

    if polygon_area(coords) < 0.0:
        coords = list(reversed(coords))

    h = thickness*0.5
    b = min(bevel, h*0.63)
    mode = WELDED if welded else CUT

    if b > 0.0001:
        inner = []
        count = len(coords)
        for i in range(count):
            a = V((coords[i-1][0], coords[i-1][1]))
            q = V((coords[i][0], coords[i][1]))
            r = V((coords[(i+1) % count][0],
                   coords[(i+1) % count][1]))
            e0 = (q-a).normalized()
            e1 = (r-q).normalized()
            n0 = V((-e0.y, e0.x))
            n1 = V((-e1.y, e1.x))
            offset = n0+n1
            denom = max(0.35, offset.dot(n0))
            offset *= b/denom
            if offset.length > b*2.2:
                offset.normalize()
                offset *= b*2.2
            p = q+offset
            inner.append((p.x, p.y))

        rings = [
            outline(c-axis*h, u, v, inner),
            outline(c-axis*(h-b), u, v, coords),
            outline(c+axis*(h-b), u, v, coords),
            outline(c+axis*h, u, v, inner)
        ]
        cap(rings[0], finish, True, detail, service)
        bridge(rings[0], rings[1], finish, False, CUT, detail, False, service)
        bridge(rings[1], rings[2], finish, False, mode, detail, False, service)
        bridge(rings[2], rings[3], finish, False, CUT, detail, False, service)
        cap(rings[3], finish, False, detail, service)
    else:
        a = outline(c-axis*h, u, v, coords)
        b = outline(c+axis*h, u, v, coords)
        cap(a, finish, True, detail, service)
        cap(b, finish, False, detail, service)
        bridge(a, b, finish, False, mode, detail, False, service)


def beam(a, b, width, height, finish, cut=0.0, preferred=None,
         end_size=None, detail=None, service=NORMAL_SERVICE,
         mode=CUT):
    a, b = V(a), V(b)
    if (b-a).length_squared < 1.0e-12:
        return
    u, v, d = frame(b-a, preferred)
    w2, h2 = end_size if end_size else (width, height)
    ra = outline(a, u, v, rect(width, height, cut))
    rb = outline(b, u, v, rect(w2, h2, cut))
    cap(ra, finish, True, detail, service)
    cap(rb, finish, False, detail, service)
    bridge(ra, rb, finish, False, mode, detail, False, service)


def box(c, size, finish, cut=0.0, detail=None,
        service=NORMAL_SERVICE, mode=CUT):
    c = V(c)
    sx, sy, sz = size
    beam(c-Z*(sz*0.5), c+Z*(sz*0.5),
         sx, sy, finish, cut, X,
         detail=detail, service=service, mode=mode)


def path_frames(path):
    ps = []
    for p in path:
        p = V(p)
        if not ps or (p-ps[-1]).length > 0.00001:
            ps.append(p)
    if len(ps) < 2:
        return [], []

    tangents = []
    for i in range(len(ps)):
        if i == 0:
            tangent = ps[1]-ps[0]
        elif i == len(ps)-1:
            tangent = ps[-1]-ps[-2]
        else:
            tangent = ((ps[i]-ps[i-1]).normalized() +
                       (ps[i+1]-ps[i]).normalized())
        tangents.append(tangent.normalized())

    u, v, d = frame(tangents[0])
    frames = []
    for i, tangent in enumerate(tangents):
        if i:
            q = tangents[i-1].rotation_difference(tangent)
            u = q @ u
            u = (u-tangent*u.dot(tangent)).normalized()
            v = tangent.cross(u).normalized()
        frames.append((u.copy(), v.copy(), tangent.copy()))
    return ps, frames


def pipe(path, radius, finish, n=8, detail=None,
         service=NORMAL_SERVICE):
    ps, frames = path_frames(path)
    if not ps:
        return
    n = segments(n)
    rings = [
        circle(p, f[0], f[1], radius, n)
        for p, f in zip(ps, frames)
    ]
    cap(rings[0], finish, True, detail, service)
    for a, b in zip(rings[:-1], rings[1:]):
        bridge(a, b, finish, True, PLAIN, detail, False, service)
    cap(rings[-1], finish, False, detail, service)


def spline(control, steps=3):
    ps = [V(p) for p in control]
    out = []
    for i in range(len(ps)-1):
        a = ps[max(i-1, 0)]
        b, c = ps[i], ps[i+1]
        d = ps[min(i+2, len(ps)-1)]
        for j in range(steps):
            t = j/steps
            t2, t3 = t*t, t*t*t
            out.append(0.5*(
                2.0*b+(-a+c)*t +
                (2.0*a-5.0*b+4.0*c-d)*t2 +
                (-a+3.0*b-3.0*c+d)*t3
            ))
    out.append(ps[-1])
    return out


def eye(c, axis, up, radius, bore, reach, thickness,
        finish, n=16, detail=None, service=NORMAL_SERVICE):
    c = V(c)
    d = V(axis).normalized()
    v = (V(up)-d*d.dot(V(up))).normalized()
    u = v.cross(d).normalized()
    half = max(6, segments(n)//2)

    outer = []
    for i in range(half+1):
        a = PI+PI*i/half
        outer.append((radius*math.cos(a), radius*math.sin(a)))
    outer.extend([
        (radius*0.96, reach*0.55),
        (radius*0.87, reach),
        (0.0, reach),
        (-radius*0.87, reach),
        (-radius*0.96, reach*0.55)
    ])

    inner = []
    for x, y in outer:
        r = math.sqrt(x*x+y*y)
        inner.append((bore*x/r, bore*y/r))

    h = d*(thickness*0.5)
    a = outline(c-h, u, v, outer)
    b = outline(c+h, u, v, outer)
    ai = outline(c-h, u, v, inner)
    bi = outline(c+h, u, v, inner)

    bridge(a, b, finish, False, CUT, detail, False, service)
    bridge(ai, bi, BRIGHT, True, PLAIN, detail, True, POLISHED)
    bridge(ai, a, finish, False, PLAIN, detail, False, service)
    bridge(b, bi, finish, False, PLAIN, detail, False, service)


def bolt(c, direction, radius=0.023, length=0.022,
         finish=STEEL, washer=False, detail=None, chamfer=True):
    c = V(c)
    d = V(direction).normalized()
    if washer:
        drum(c+d*0.003, d, radius*1.30, 0.009,
             DSTEEL, 10, detail=detail, service=OILED)
        c += d*0.006
    if chamfer:
        profile = [
            (-0.002, radius),
            (length*0.76, radius),
            (length, radius*0.80)
        ]
    else:
        profile = [(-0.002, radius), (length, radius)]
    turn(c, d, profile, finish, 6,
         phase=random.uniform(0.0, PI/3),
         detail=detail, fixed=True, service=OILED)


def ferrule(p, direction, radius, length, finish=GALV,
            detail=None, service=OILED):
    d = V(direction).normalized()
    turn(
        V(p), d,
        [(-0.006, radius*0.83),
         (0.006, radius),
         (length*0.82, radius),
         (length, radius*0.83)],
        finish, 10, bands={2: STEEL},
        detail=detail, service=service
    )


def defer(priority, fun, *args, **kwargs):
    extras.append((priority, len(extras), component, bearing,
                   fun, args, kwargs))


def radial(c, radius, angle):
    return V(c)+radius*(X*math.cos(angle)+Y*math.sin(angle))


def at_y(a, b, y):
    return V(a).lerp(V(b), (y-a[1])/(b[1]-a[1]))


def set_bearing(p=None, radius=0.0):
    global bearing
    if p is None:
        bearing = (0.0, 0.0, 0.0)
    else:
        bearing = (float(p[1]), float(p[2]), radius)


def arc_shell(c, z0, z1, inner, outer, angle0, angle1,
              finish, n=36, detail=1.0):
    c = V(c)
    count = max(12, segments(n))
    angles = [angle0+(angle1-angle0)*i/count
              for i in range(count+1)]

    def row(radius, z):
        return points([
            c+V((radius*math.cos(a), radius*math.sin(a), z))
            for a in angles
        ])

    a = row(outer, z0)
    b = row(outer, z1)
    ai = row(inner, z0)
    bi = row(inner, z1)

    for i in range(count):
        j = i+1
        face((a[i], a[j], b[j], b[i]), finish, True, ROUND, detail)
        face((ai[i], bi[i], bi[j], ai[j]), DSTEEL, True, PLAIN, 0.18)
        face((ai[i], ai[j], a[j], a[i]), finish, False, PLAIN, detail)
        face((b[i], b[j], bi[j], bi[i]), finish, False, PLAIN, detail)

    face((ai[0], a[0], b[0], bi[0]), finish, False, CUT, detail)
    face((a[-1], ai[-1], bi[-1], b[-1]), finish, False, CUT, detail)


# ---------------------------------------------------------------------------
# Original fabrication stations in the vessel's coordinate system.
# ---------------------------------------------------------------------------

INNER_STATIONS = [
    ((2.90, -8.87, 3.89), (0.40, 0.29, 0.43)),
    ((2.93, -7.69, 4.54), (0.40, 0.29, 0.43)),
    ((2.97, -6.33, 5.28), (0.40, 0.29, 0.43)),
    ((2.99, -5.47, 5.75), (0.40, 0.29, 0.43))
]

OUTER_STATIONS = [
    ((3.03, -4.56, 5.83), (0.40, 0.17, 0.45)),
    ((3.07, -3.71, 5.63), (0.40, 0.17, 0.45)),
    ((3.12, -2.74, 5.41), (0.40, 0.17, 0.45)),
    ((3.16, -2.12, 5.27), (0.40, 0.17, 0.45))
]

RUNG_LEVELS = (0.64, 0.98, 1.32, 1.66, 2.00)
STACK_CLAMPS = (1.25, 1.98, 3.32)

HEEL_RAM = (
    V((2.88, -9.52, 2.86)),
    V((2.91, -8.41, 3.76))
)

KNUCKLE_RAM = (
    V((3.01, -4.97, 6.22)),
    V((3.08, -3.60, 5.90))
)


# ---------------------------------------------------------------------------
# Crane pedestal, foundation, climbing recess and slew ring.
# ---------------------------------------------------------------------------

def make_pedestal():
    global component
    component = 1
    set_bearing()

    # Foot flange with a machined outer edge and undercut neck.
    turn(
        PEDESTAL, Z,
        [(0.005, 0.428), (0.013, 0.445),
         (0.048, 0.445), (0.059, 0.439),
         (0.064, 0.395), (0.149, 0.395),
         (0.180, 0.410), (0.204, 0.420),
         (0.226, 0.420)],
        BUFF_D, 44,
        bands={0: DSTEEL, 1: BUFF_O, 2: BUFF_D,
               3: BUFF_O, 6: BUFF, 7: BUFF},
        detail=1.0
    )

    # Rolled pedestal shell with a recessed ladder pocket.
    # The original outboard contact envelope is retained.
    section = []
    n = segments(44)
    theta = math.radians(22.0)

    for i in range(n+1):
        a = theta+(TAU-2.0*theta)*i/n
        section.append((0.422*math.cos(a), 0.431*math.sin(a)))

    section.extend([
        (0.365, -0.159),
        (0.347, -0.153),
        (0.335, -0.139),
        (0.335, 0.139),
        (0.347, 0.153),
        (0.365, 0.159)
    ])

    lower = outline(PEDESTAL+Z*0.203, X, Y, section)
    upper = outline(PEDESTAL+Z*3.168, X, Y, section)
    cap(lower, BUFF_D, True, 0.15)
    cap(upper, BUFF_D, False, 0.15)

    for i in range(len(section)):
        j = (i+1) % len(section)
        rolled = i < n
        face(
            (lower[i], lower[j], upper[j], upper[i]),
            BUFF if rolled else BUFF_O,
            rolled, SHELL if rolled else WELDED, 1.0
        )

    # Load-spreading gussets at the flange.
    for i in range(12):
        a = TAU*i/12
        u = X*math.cos(a)+Y*math.sin(a)
        if u.x > 0.90:
            continue
        plate(
            PEDESTAL, u, Z,
            [(0.390, 0.055), (0.439, 0.055),
             (0.439, 0.080), (0.423, 0.168),
             (0.417, 0.215), (0.399, 0.217),
             (0.393, 0.152)],
            0.020, BUFF_O if i % 5 else BUFF_D,
            1.0, bevel=0.0025, welded=True
        )

    # Foundation anchor nuts, each seated against a washer.
    for i in range(12):
        a = TAU*(i+0.5)/12
        p = radial(PEDESTAL, 0.419, a)+Z*0.058
        bolt(p, Z, 0.0175, 0.019,
             STEEL if i not in (2, 7, 11) else DSTEEL,
             True, 1.0)
        defer(
            2, drum, p+Z*0.027, Z,
            0.0097, 0.008, DSTEEL, 8, 0.0, 1.0, OILED
        )

    # Slew bearing complete with grease track, upper flange and cast crown.
    # The crown's side flats expose the original trunnions.
    def crown_flat(t, r):
        if t < 3.325:
            return r
        if t < 3.445:
            return 0.412-(t-3.325)*0.85
        if t < 3.742:
            return 0.310
        return min(0.310, r)

    set_bearing(A, 0.155)
    turn(
        PEDESTAL, Z,
        [(3.131, 0.418), (3.152, 0.435),
         (3.204, 0.435), (3.214, 0.421),
         (3.223, 0.415), (3.243, 0.415),
         (3.254, 0.430), (3.303, 0.430),
         (3.325, 0.412), (3.445, 0.393),
         (3.604, 0.365), (3.741, 0.324),
         (3.796, 0.284), (3.810, 0.265)],
        BUFF, 44,
        bands={
            0: BUFF_O, 1: BUFF_D, 2: STEEL,
            3: GASKET, 4: DSTEEL, 5: STEEL,
            6: BUFF_O, 7: BUFF_D, 8: BUFF_R
        },
        detail=0.50,
        band_service={2: GREASY, 3: GREASY, 4: GREASY, 5: PIN},
        flat=crown_flat
    )

    set_bearing()
    for i in range(16):
        a = TAU*i/16
        u = X*math.cos(a)+Y*math.sin(a)
        p = PEDESTAL+u*0.427+Z*3.278
        bolt(
            p, u, 0.0153, 0.014,
            GALV if i in (1, 5, 11, 14) else STEEL,
            False, 0.50
        )
        defer(
            3, drum, p-u*0.0005, u,
            0.0210, 0.0065, DSTEEL, 10, 0.0, 0.50, GREASY
        )

    # Lower flange keeper bolts are offset from the upper fasteners.
    for i in range(12):
        a = TAU*(i+0.5)/12
        u = X*math.cos(a)+Y*math.sin(a)
        p = PEDESTAL+u*0.432+Z*3.177
        defer(3, bolt, p, u, 0.013, 0.011,
              STEEL, False, 0.50, False)

    # Recess edges and five continuous rolled climbing treads.
    for s in (-1, 1):
        y = -9.63+s*0.150
        beam(
            (3.221, y, 0.481), (3.221, y, 2.157),
            0.026, 0.027, BUFF_D, 0.004, X,
            detail=1.0, mode=WELDED
        )
        for z in (0.505, 1.323, 2.125):
            defer(1, bolt, (3.234, y, z), X,
                  0.013, 0.012, GALV, False, 1.0)

    for z in RUNG_LEVELS:
        rung = [
            (3.213, -9.773, z),
            (3.254, -9.773, z),
            (3.271, -9.769, z),
            (3.284, -9.756, z),
            (3.293, -9.738, z),
            (3.294, -9.522, z),
            (3.284, -9.504, z),
            (3.271, -9.491, z),
            (3.254, -9.487, z),
            (3.213, -9.487, z)
        ]
        pipe(rung, 0.0165, STEEL, 10, 1.0, POLISHED)

        for s in (-1, 1):
            y = -9.63+s*0.143
            turn(
                V((3.207, y, z)), X,
                [(0.0, 0.031), (0.026, 0.034),
                 (0.038, 0.028), (0.043, 0.022)],
                BUFF_O, 12, bands={2: STEEL},
                detail=1.0, band_service={2: POLISHED}
            )

    # Inboard inspection cover with rounded corners and a sealed seat.
    u = V((-0.885, -0.465, 0.0)).normalized()
    v = Z.cross(u).normalized()
    c = PEDESTAL+u*0.419+Z*1.020

    plate(c-u*0.007, v, Z, rect(0.231, 0.311, 0.031),
          0.021, BUFF_O, 1.0, welded=True)
    plate(c+u*0.002, v, Z, rect(0.221, 0.302, 0.029),
          0.006, GASKET, 1.0)
    plate(c+u*0.009, v, Z, rect(0.216, 0.296, 0.025),
          0.013, BUFF_R, 1.0, bevel=0.003)

    for sx in (-1, 1):
        for sz in (-1, 1):
            p = c+u*0.015+v*(sx*0.079)+Z*(sz*0.117)
            bolt(p, u, 0.0125, 0.0105, STEEL,
                 False, 1.0)

    # Two grease nipples beneath the slew track.
    for angle in (-2.24, 0.81):
        u = X*math.cos(angle)+Y*math.sin(angle)
        p = PEDESTAL+u*0.429+Z*3.188
        defer(
            2, turn, p, u,
            [(-0.005, 0.013), (0.010, 0.013),
             (0.015, 0.008), (0.024, 0.009)],
            BRONZE, 8, detail=0.50, service=GREASY
        )


# ---------------------------------------------------------------------------
# Welded folding booms.
# ---------------------------------------------------------------------------

def boom_frame(a, b):
    u, v, d = frame(V(b)-V(a), X)
    if v.z < 0.0:
        v = -v
    if u.x < 0.0:
        u = -u
    return u, v, d


def girder(a, b, width, h0, h1, stations, finish):
    a, b = V(a), V(b)
    u, up, d = boom_frame(a, b)
    length = (b-a).length
    cross_u, cross_v, axis = frame(b-a, X)

    # A continuous box shell divided at the actual stiffener stations.
    # These subdivisions carry metric edge distances into the normal map.
    positions = [a]
    positions.extend(at_y(a, b, p[1]) for p, size in stations)
    positions.append(b)
    rings = []

    for p in positions:
        t = (p-a).length/length
        h = h0+(h1-h0)*t
        rings.append(outline(
            p, cross_u, cross_v, rect(width-0.090, h-0.055, 0.016)
        ))

    cap(rings[0], finish, True, 0.23)
    cap(rings[-1], finish, False, 0.23)

    for k in range(len(rings)-1):
        middle = (positions[k]+positions[k+1])*0.5
        if (middle-a).length < 0.91:
            set_bearing(a, 0.180)
        elif (middle-b).length < 0.91:
            set_bearing(b, 0.175)
        else:
            set_bearing()

        for i in range(8):
            j = (i+1) % 8
            mode = WEB if i in (2, 6) else CUT
            face(
                (rings[k][i], rings[k][j],
                 rings[k+1][j], rings[k+1][i]),
                finish, False, mode
            )

    set_bearing()
    for s in (-1, 1):
        p0 = a+up*(s*(h0*0.5-0.016))
        p1 = b+up*(s*(h1*0.5-0.016))
        beam(
            p0, p1, width, 0.038,
            BUFF_L if s > 0 else BUFF_D,
            0.006, u
        )

    for k, (position, size) in enumerate(stations):
        p = at_y(a, b, position[1])
        t = (p-a).length/length
        h = h0+(h1-h0)*t
        for s in (-1, 1):
            c = p+u*(s*(width*0.5-0.024))
            beam(
                c-up*(h*0.5-0.026),
                c+up*(h*0.5-0.026),
                0.059, 0.043,
                BUFF_O if k != 2 else BUFF_D,
                0.005, u, mode=WELDED
            )

    # Doublers reinforce each end without crossing the working deck.
    for t in (0.064, 0.937):
        p = a.lerp(b, t)
        h = h0+(h1-h0)*t
        set_bearing(a if t < 0.5 else b, 0.176)
        for s in (-1, 1):
            pos = p+u*s*(width*0.5-0.042)
            plate(
                pos, d, up,
                [(-0.135, -h*0.36),
                 (0.135, -h*0.36),
                 (0.168, -h*0.20),
                 (0.168, h*0.20),
                 (0.135, h*0.36),
                 (-0.135, h*0.36),
                 (-0.168, h*0.20),
                 (-0.168, -h*0.20)],
                0.018, BUFF_D, welded=True
            )
    set_bearing()


def crane_bearing(p, radius, width, cap_radius, detail):
    set_bearing(p, cap_radius*1.30)
    half = width*0.5
    turn(
        p, X,
        [(-half-0.010, radius*0.83),
         (-half, radius*0.94),
         (-half+0.017, radius),
         (half-0.017, radius),
         (half, radius*0.94),
         (half+0.010, radius*0.83)],
        BUFF_D, 32, detail=detail
    )

    for s in (-1, 1):
        direction = X*s
        c = p+direction*(half+0.004)
        turn(
            c, direction,
            [(-0.005, cap_radius*1.38),
             (0.009, cap_radius*1.38),
             (0.014, cap_radius*1.20),
             (0.020, cap_radius*1.20),
             (0.024, cap_radius),
             (0.046, cap_radius),
             (0.052, cap_radius*0.94)],
            STEEL, 22,
            bands={
                0: BUFF_O, 1: BUFF_O,
                2: GASKET, 3: DSTEEL,
                4: BRIGHT, 5: STEEL
            },
            detail=detail, service=PIN,
            band_service={2: GREASY, 3: GREASY, 4: POLISHED}
        )

        for j in range(4):
            a = j*PI/2+PI/4
            loc = c+direction*0.051+(
                Y*math.cos(a)+Z*math.sin(a)
            )*cap_radius*0.66
            bolt(loc, direction, 0.013, 0.012,
                 GALV if j != 1 else STEEL, False, detail, False)

        drum(
            c+direction*0.055, direction,
            cap_radius*0.29, 0.015,
            BRONZE, 12, 0.002, detail, GREASY
        )

        for j in range(6):
            a = TAU*(j+0.5)/6
            q = p+direction*(half+0.008)+(
                Y*math.cos(a)+Z*math.sin(a)
            )*radius*0.736
            defer(5, bolt, q, direction, 0.013, 0.011,
                  STEEL, False, detail, False)

    set_bearing()


def make_boom_structure():
    global component
    component = 2
    set_bearing()

    girder(A, B, 0.452, 0.354, 0.400, INNER_STATIONS, BUFF)
    girder(B, C, 0.470, 0.350, 0.340, OUTER_STATIONS, BUFF_L)

    for s in (-1, 1):
        set_bearing(A, 0.182)
        plate(
            A+X*(s*0.189), Y, Z,
            [(-0.209, -0.165), (0.041, -0.260),
             (0.797, 0.156), (1.105, 0.411),
             (1.013, 0.535), (0.171, 0.216),
             (-0.196, 0.148)],
            0.038, BUFF_D, bevel=0.004, welded=True
        )

        set_bearing(B, 0.182)
        plate(
            B+X*(s*0.196), Y, Z,
            [(-0.650, -0.426), (-0.541, -0.455),
             (0.055, -0.242), (0.602, -0.307),
             (0.637, -0.151), (0.107, 0.128),
             (-0.119, 0.156)],
            0.035, BUFF_O, bevel=0.004, welded=True
        )

        set_bearing(C, 0.151)
        plate(
            C+X*(s*0.194), Y, Z,
            [(-0.431, -0.092), (-0.416, 0.193),
             (-0.070, 0.200), (0.116, 0.145),
             (0.175, 0.034), (0.152, -0.115),
             (0.074, -0.184), (-0.090, -0.175)],
            0.035, BUFF_D, bevel=0.004, welded=True
        )

    for p, radius, width, cap_radius, detail in (
        (A, 0.257, 0.548, 0.116, 0.50),
        (B, 0.252, 0.542, 0.118, 0.27),
        (C, 0.213, 0.492, 0.091, 0.30)
    ):
        crane_bearing(p, radius, width, cap_radius, detail)


# ---------------------------------------------------------------------------
# Hydraulic cylinders, clevises, seals and flexible connections.
# ---------------------------------------------------------------------------

def hydraulic(a, b, radius, rod_radius, fraction, compact=False):
    a, b = V(a), V(b)
    d = (b-a).normalized()
    length = (b-a).length
    h = length*fraction
    n = 20 if compact else 24
    collar = radius*0.52
    gland = a+d*h

    set_bearing(gland, radius*0.88)

    turn(
        a, d,
        [(radius*0.22, radius*0.73),
         (radius*0.59, radius*0.96),
         (radius*0.78, radius),
         (h-collar, radius),
         (h-collar*0.82, radius*1.065),
         (h-collar*0.22, radius*1.065),
         (h, radius*0.94)],
        BUFF_D, n,
        bands={1: BUFF_O, 2: BUFF_R, 3: BUFF_O,
               4: STEEL, 5: DSTEEL},
        band_service={3: OILED, 4: GREASY, 5: GREASY}
    )

    drum(
        gland+d*(radius*0.022), d, radius*0.84,
        radius*0.15, GASKET, n, service=GREASY
    )
    drum(
        gland+d*(radius*0.090), d, rod_radius*1.32,
        radius*0.086, DSTEEL, n, service=GREASY
    )
    rod(
        gland-d*radius*0.10, b-d*radius*0.21,
        rod_radius, CHROME, n, service=POLISHED
    )

    for p in (a, b):
        set_bearing(p, radius*0.71)
        turn(
            p, X,
            [(-1.31*radius, 0.51*radius),
             (-1.21*radius, 0.58*radius),
             (-1.17*radius, 1.02*radius),
             (-1.08*radius, 1.075*radius),
             (1.08*radius, 1.075*radius),
             (1.17*radius, 1.02*radius),
             (1.21*radius, 0.58*radius),
             (1.31*radius, 0.51*radius)],
            BUFF_O, 18,
            bands={0: BRIGHT, 1: DSTEEL, 5: DSTEEL, 6: BRIGHT},
            service=OILED, cap_finish=STEEL,
            band_service={0: PIN, 1: GREASY, 5: GREASY, 6: PIN}
        )
        for s in (-1, 1):
            bolt(p+X*s*radius*1.30, X*s,
                 radius*0.285, 0.016, GALV, False, 0.40, False)

    ports = []
    for t in (radius*1.23, h-radius*0.98):
        p = a+d*t
        q = p+X*radius*1.30
        rod(p+X*radius*0.78, q, radius*0.21,
            DSTEEL, 10, service=GREASY)
        turn(
            q, X,
            [(-radius*0.17, radius*0.23),
             (radius*0.13, radius*0.23)],
            GALV, 6, fixed=True, service=OILED
        )
        ports.append(q)
    set_bearing()
    return ports


def make_hydraulics():
    global component
    component = 3
    heel_a, heel_b = HEEL_RAM
    upper_a, upper_b = KNUCKLE_RAM

    heel_ports = hydraulic(heel_a, heel_b, 0.119, 0.059, 0.617)
    upper_ports = hydraulic(upper_a, upper_b, 0.100, 0.045, 0.626, True)

    for s in (-1, 1):
        set_bearing(heel_a, 0.090)
        plate(
            heel_a+X*(s*0.147), Y, Z,
            [(-0.122, -0.167), (0.244, -0.167),
             (0.356, 0.122), (0.227, 0.241),
             (-0.164, 0.284)],
            0.036, BUFF_D, welded=True
        )

        set_bearing(heel_b, 0.090)
        plate(
            heel_b+X*(s*0.145), Y, Z,
            [(-0.153, -0.046), (-0.094, -0.131),
             (0.113, -0.102), (0.302, 0.249),
             (0.119, 0.340), (-0.120, 0.111)],
            0.033, BUFF_O, welded=True
        )

        for p in (upper_a, upper_b):
            set_bearing(p, 0.078)
            plate(
                p+X*(s*0.122), Y, Z,
                [(-0.162, -0.234), (0.165, -0.234),
                 (0.103, 0.037), (0.050, 0.095),
                 (-0.065, 0.095), (-0.110, 0.029)],
                0.032, BUFF_D, welded=True
            )

    set_bearing()

    heel_controls = [
        [
            (3.119, -9.346, 2.961),
            (3.174, -9.239, 3.004),
            (3.173, -9.177, 3.121),
            (3.135, -9.251, 3.205),
            (3.085, -9.323, 3.222)
        ],
        [
            (3.149, -8.841, 3.363),
            (3.183, -8.938, 3.265),
            (3.190, -9.080, 3.174),
            (3.150, -9.222, 3.157),
            (3.093, -9.331, 3.175)
        ]
    ]

    for j, port in enumerate(heel_ports):
        offset = V((0.046, 0.010, -0.016)) if j == 0 else V(
            (0.056, 0.022, 0.006)
        )
        ps = spline([port, port+offset]+heel_controls[j], 2)
        pipe(ps, 0.0175, HOSE, 8, 0.50)
        ferrule(ps[0], ps[1]-ps[0], 0.027, 0.046)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.029, 0.060)

        k = 6 if j == 0 else 7
        tangent = (ps[k+1]-ps[k-1]).normalized()
        defer(3, drum, ps[k], tangent, 0.0218,
              0.032, GALV, 10, 0.002, 0.50)

    upper_controls = [
        [
            (3.201, -4.814, 6.284),
            (3.222, -4.676, 6.254),
            (3.223, -4.527, 6.159),
            (3.203, -4.493, 6.031),
            (3.169, -4.511, 5.960)
        ],
        [
            (3.231, -4.154, 6.101),
            (3.251, -4.231, 6.106),
            (3.247, -4.367, 6.051),
            (3.220, -4.412, 5.966),
            (3.170, -4.439, 5.942)
        ]
    ]

    for j, port in enumerate(upper_ports):
        offset = V((0.042, 0.005, 0.023)) if j == 0 else V(
            (0.052, 0.012, 0.018)
        )
        ps = spline([port, port+offset]+upper_controls[j], 2)
        pipe(ps, 0.0145, HOSE, 8, 0.28)
        ferrule(ps[0], ps[1]-ps[0], 0.023, 0.046)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.023, 0.050)

        k = 7
        tangent = (ps[k+1]-ps[k-1]).normalized()
        defer(4, drum, ps[k], tangent, 0.019,
              0.030, GALV, 10, 0.002, 0.28)

    box((3.177, -4.473, 5.920), (0.114, 0.183, 0.112),
        BUFF_D, 0.013, 0.28, mode=WELDED)


# ---------------------------------------------------------------------------
# Hydraulic service runs and wire lead.
# ---------------------------------------------------------------------------

def make_boom_lines():
    global component
    component = 4
    set_bearing()

    stations = [
        (-9.49, 2.775, 3.479, 3.503, 3.532),
        (-9.34, 2.760, 3.490, 3.514, 3.548),
        (-9.00, 2.770, 3.540, 3.582, 3.624),
        (-8.66, 2.776, 3.610, 3.673, 3.742),
        (-8.32, 2.780, 3.710, 3.792, 3.881),
        (-7.98, 2.790, 3.850, 3.945, 4.042),
        (-7.64, 2.800, 4.010, 4.118, 4.222),
        (-7.30, 2.810, 4.200, 4.311, 4.421),
        (-6.96, 2.820, 4.420, 4.531, 4.640),
        (-6.63, 2.830, 4.680, 4.783, 4.881),
        (-6.29, 2.840, 4.960, 5.048, 5.131),
        (-5.95, 2.850, 5.270, 5.342, 5.412),
        (-5.61, 2.860, 5.610, 5.657, 5.701),
        (-5.27, 2.870, 5.988, 6.003, 6.022),
        (-5.14, 2.894, 6.033, 6.046, 6.056)
    ]

    runs = []
    for j in range(3):
        ps = [V((r[1]+j*0.067, r[0], r[2+j])) for r in stations]
        runs.append(ps)
        pipe(ps, (0.020, 0.021, 0.018)[j],
             HOSE if j != 1 else RUBBER, 10, 0.39)
        for p, q in ((ps[0], ps[1]), (ps[-1], ps[-2])):
            ferrule(p, q-p, 0.030, 0.086, GALV, 0.40)

    # The support legs terminate inside the boom web.
    for k in (3, 6, 9, 12):
        a, b = runs[0][k], runs[2][k]
        mid = (a+b)*0.5
        support = at_y(A, B, mid.y)
        support.z -= 0.090
        beam(mid, support, 0.047, 0.051, BUFF_D,
             0.006, X, mode=WELDED)

        cross = (b-a).normalized()
        beam(a-cross*0.028, b+cross*0.028,
             0.050, 0.054, DSTEEL, 0.005, Y)
        for p in (a, b):
            defer(2, bolt, p+Y*0.024, Y,
                  0.012, 0.011, GALV, False, 0.34, False)

    u, up, d = boom_frame(A, B)
    wire_path = [
        A-u*0.215-up*0.012+d*0.105,
        A-u*0.232-up*0.012+d*0.253
    ]
    for position, size in INNER_STATIONS:
        wire_path.append(
            at_y(A, B, position[1])-u*0.232-up*0.012
        )
    wire_path.extend([
        B-u*0.232-up*0.012-d*0.246,
        B-u*0.213-up*0.012-d*0.095
    ])
    pipe(wire_path, 0.014, WIRE, 10, 0.34, POLISHED)

    for p, q in (
        (wire_path[0], wire_path[1]),
        (wire_path[-1], wire_path[-2])
    ):
        ferrule(p, q-p, 0.026, 0.102, STEEL, 0.34)

    for i in range(2, 6):
        p = wire_path[i]
        beam(p+u*0.060, p-u*0.015,
             0.048, 0.054, BUFF_O, 0.005, d, detail=0.31)

    upper_stations = [
        (-5.020, 6.066), (-4.980, 6.050), (-4.730, 5.970),
        (-4.480, 5.890), (-4.230, 5.810), (-3.980, 5.740),
        (-3.730, 5.680), (-3.480, 5.620), (-3.230, 5.570),
        (-2.980, 5.530), (-2.720, 5.490), (-2.470, 5.460),
        (-2.220, 5.440), (-1.970, 5.420), (-1.874, 5.351)
    ]

    upper_runs = []
    for j in range(2):
        ps = []
        for y, z in upper_stations:
            center = at_y(B, C, y)
            x = center.x-0.204-0.034*j
            ps.append(V((x, y, z+0.030*j)))

        # Seat the fittings in the head casting at both ends.
        ps[0] += X*0.011
        ps[-1] += X*0.014-Z*0.015
        upper_runs.append(ps)
        pipe(ps, 0.017, HOSE, 8, 0.28)
        ferrule(ps[0], ps[1]-ps[0], 0.026, 0.068)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.026, 0.064)

    for i in (3, 6, 10, 12):
        a, b = upper_runs[0][i], upper_runs[1][i]
        support = at_y(B, C, a.y)
        support.x -= 0.158
        beam(support, (a+b)*0.5,
             0.048, 0.056, BUFF_D, 0.005, Y)
        beam(a+X*0.024-Z*0.017, b-X*0.025+Z*0.017,
             0.046, 0.044, DSTEEL, 0.004, Y)

    # Crimped return saddle at the outer hose connection.
    head = upper_runs[1][-1]
    beam(head, C-X*0.178+Z*0.097,
         0.047, 0.051, BUFF_D, 0.005, Y, detail=0.28)


def make_forward_leads():
    global component
    component = 4
    set_bearing()

    stations = [
        (-9.840, ((2.600, 2.950), (2.710, 2.970), (2.830, 2.990))),
        (-10.050, ((2.510, 2.830), (2.620, 2.880), (2.740, 2.930))),
        (-10.250, ((2.430, 2.730), (2.540, 2.810), (2.640, 2.900))),
        (-10.460, ((2.340, 2.670), (2.450, 2.770), (2.550, 2.880))),
        (-10.670, ((2.260, 2.640), (2.350, 2.760), (2.450, 2.870))),
        (-10.870, ((2.170, 2.640), (2.260, 2.760), (2.350, 2.890))),
        (-11.080, ((2.090, 2.670), (2.170, 2.790), (2.260, 2.920))),
        (-11.290, ((2.010, 2.720), (2.080, 2.850), (2.160, 2.980))),
        (-11.500, ((1.920, 2.810), (1.990, 2.930), (2.070, 3.050))),
        (-11.710, ((1.840, 2.930), (1.910, 3.030), (1.970, 3.130))),
        (-11.910, ((1.750, 3.080), (1.810, 3.160), (1.880, 3.240))),
        (-12.120, ((1.670, 3.260), (1.730, 3.310), (1.780, 3.360))),
        (-12.330, ((1.580, 3.470), (1.640, 3.490), (1.690, 3.500)))
    ]

    paths = []

    for j in range(3):
        ps = [V((pair[j][0], y, pair[j][1])) for y, pair in stations]
        start = ps[0]+(ps[0]-ps[1]).normalized()*0.116
        terminal = ps[-1]+(ps[-1]-ps[-2]).normalized()*0.121
        ps = [start]+ps+[terminal]
        paths.append(ps)

        pipe(ps, (0.025, 0.026, 0.024)[j],
             (RUBBER, HOSE, HOSE)[j], 12, 0.50)
        ferrule(ps[-1], ps[-2]-ps[-1],
                0.0295, 0.105, GALV, 0.50)

        for k in range(len(ps)-1):
            q0, q1 = ps[k], ps[k+1]
            r0 = math.hypot(q0.x-2.88, q0.y+9.63)
            r1 = math.hypot(q1.x-2.88, q1.y+9.63)
            if r0 <= 0.423 < r1:
                t = (0.423-r0)/(r1-r0)
                p = q0.lerp(q1, t)
                d = (q1-q0).normalized()
                ferrule(p-d*0.009, d, 0.043, 0.099, STEEL, 0.50)
                drum(p+d*0.006, d, 0.052, 0.037,
                     DSTEEL, 12, 0.003, 0.50, OILED)
                break

    for i in (3, 6, 9, 12, 13):
        a, b = paths[0][i], paths[2][i]
        direction = (paths[1][i+1]-paths[1][i-1]).normalized()
        cross = (b-a).normalized()
        normal = direction.cross(cross).normalized()
        finish = GALV if i == 13 else DSTEEL

        for s in (-1, 1):
            beam(
                a-cross*0.031+normal*(s*0.024),
                b+cross*0.031+normal*(s*0.024),
                0.034, 0.014, finish, 0.0025,
                direction, detail=0.50
            )

        for p, sign in ((a, -1), (b, 1)):
            start = p+cross*sign*0.024-normal*0.033
            end = p+cross*sign*0.024+normal*0.033
            rod(start, end, 0.0085, STEEL, 8, 0.50)
            defer(2, bolt, end, normal,
                  0.011, 0.009, GALV, False, 0.50, False)


# ---------------------------------------------------------------------------
# Single net-hauling block with grooved steel sheave.
# ---------------------------------------------------------------------------

def hauling_sheave():
    set_bearing(D, 0.175)

    profile = [
        (-0.188, 0.197),
        (-0.184, 0.345),
        (-0.178, 0.410),
        (-0.166, 0.433),
        (-0.142, 0.440),
        (-0.119, 0.436),
        (-0.099, 0.413),
        (-0.082, 0.373),
        (-0.067, 0.329),
        (-0.048, 0.298),
        (-0.025, 0.282),
        (0.000, 0.278),
        (0.025, 0.282),
        (0.048, 0.298),
        (0.067, 0.329),
        (0.082, 0.373),
        (0.099, 0.413),
        (0.119, 0.436),
        (0.142, 0.440),
        (0.166, 0.433),
        (0.178, 0.410),
        (0.184, 0.345),
        (0.188, 0.197)
    ]

    bands = {}
    services = {}

    for i in range(len(profile)-1):
        if 6 <= i <= 15:
            bands[i] = BRIGHT
            services[i] = POLISHED
        elif 3 <= i <= 18:
            bands[i] = STEEL
            services[i] = SHINE
        else:
            bands[i] = DSTEEL

    turn(D, X, profile, DSTEEL, 44, bands=bands,
         detail=0.50, band_service=services)

    drum(D, X, 0.132, 0.944, STEEL, 24,
         0.008, 0.50, OILED)

    for s in (-1, 1):
        drum(D+X*(s*0.193), X, 0.182, 0.034,
             BRONZE, 24, 0.004, 0.50, GREASY)


def block_cheeks():
    set_bearing(D, 0.226)
    outline_yz = [
        (-0.325, -0.050),
        (-0.302, -0.169),
        (-0.239, -0.244),
        (-0.144, -0.299),
        (-0.028, -0.316),
        (0.094, -0.300),
        (0.200, -0.248),
        (0.278, -0.164),
        (0.314, -0.051),
        (0.308, 0.084),
        (0.235, 0.246),
        (0.157, 0.391),
        (0.103, 0.565),
        (0.070, 0.634),
        (-0.069, 0.634),
        (-0.107, 0.563),
        (-0.146, 0.405),
        (-0.238, 0.242),
        (-0.306, 0.102)
    ]

    for s in (-1, 1):
        side = X*s

        plate(
            D+side*0.224, Y, Z, outline_yz,
            0.081, BUFF_D, 0.50, OILED, bevel=0.006
        )

        for k in (-1, 1):
            a = D+side*0.262+Y*(k*0.189)+Z*0.100
            b = D+side*0.262+Y*(k*0.066)+Z*0.548
            beam(a, b, 0.027, 0.043,
                 BUFF_O, 0.004, X, detail=0.50, mode=WELDED)

        turn(
            D, side,
            [(0.245, 0.262),
             (0.258, 0.307),
             (0.276, 0.340),
             (0.336, 0.345),
             (0.360, 0.339),
             (0.373, 0.325),
             (0.392, 0.325),
             (0.404, 0.309),
             (0.409, 0.252),
             (0.414, 0.224),
             (0.428, 0.224),
             (0.435, 0.207),
             (0.440, 0.159),
             (0.449, 0.145),
             (0.468, 0.145),
             (0.476, 0.121)],
            BUFF, 36,
            bands={
                0: BUFF_D, 1: BUFF_O,
                4: BUFF_D, 5: BUFF_O, 6: BUFF_O,
                7: BUFF_D, 8: DSTEEL, 9: DSTEEL,
                10: STEEL, 11: DSTEEL, 12: STEEL,
                13: BRIGHT, 14: GALV
            },
            detail=0.50,
            band_service={
                8: GREASY, 9: GREASY, 10: OILED,
                11: GREASY, 12: OILED, 13: PIN, 14: PIN
            }
        )

        drum(D+side*0.479, side, 0.111, 0.040,
             BUFF_D, 22, 0.006, 0.50, OILED)

        bolt(D+side*0.498, side, 0.054, 0.025,
             GALV, False, 0.50)

        for j in range(8):
            a = TAU*j/8
            p = D+side*0.399+(
                Y*math.cos(a)+Z*math.sin(a)
            )*0.300
            bolt(p, side, 0.022, 0.021,
                 STEEL if j not in (0, 5) else GALV,
                 False, 0.50)

        for j in range(4):
            a = TAU*(j+0.5)/4
            p = D+side*0.435+(
                Y*math.cos(a)+Z*math.sin(a)
            )*0.181
            defer(2, bolt, p, side,
                  0.015, 0.015, GALV, False, 0.50)

        p = D+side*0.420+Y*0.152+Z*0.074
        defer(2, drum, p, side, 0.021, 0.027,
              BRONZE, 10, 0.003, 0.50, GREASY)

    drum(D+Z*0.488, X, 0.031, 0.536,
         STEEL, 16, 0.003, 0.50, OILED)


def block_suspension():
    set_bearing(C, 0.116)

    turn(
        C, Z,
        [(-0.372, 0.057), (-0.347, 0.066),
         (-0.323, 0.066), (-0.312, 0.051),
         (-0.133, 0.051), (-0.116, 0.086),
         (-0.075, 0.086), (-0.054, 0.074)],
        STEEL, 22,
        bands={
            0: DSTEEL, 1: GALV, 2: DSTEEL,
            3: CHROME, 4: STEEL, 5: BUFF_O, 6: BUFF_D
        },
        detail=0.42, service=OILED,
        band_service={2: GREASY, 3: POLISHED}
    )

    eye(
        (3.17, -1.85, 4.766), Y, Z,
        0.094, 0.048, 0.118, 0.068,
        GALV, 20, 0.45, OILED
    )

    pin_center = V((3.17, -1.85, 4.562))
    half = 0.109
    arc_z = 4.665

    shackle = [
        V((3.17, -1.85-half, pin_center.z)),
        V((3.17, -1.85-half, arc_z))
    ]

    for i in range(1, 15):
        a = PI-PI*i/14
        shackle.append(
            V((3.17, -1.85+half*math.cos(a),
               arc_z+half*math.sin(a)))
        )

    shackle.append(V((3.17, -1.85+half, pin_center.z)))
    pipe(shackle, 0.032, GALV, 12, 0.45, OILED)

    set_bearing(pin_center, 0.042)
    for s in (-1, 1):
        drum(pin_center+Y*s*half, Y, 0.047, 0.061,
             GALV, 16, 0.005, 0.45, OILED)

    drum(pin_center, Y, 0.025, 0.333,
         STEEL, 14, 0.003, 0.45, GREASY)
    drum(pin_center-Y*0.172, Y, 0.039,
         0.022, DSTEEL, 12, 0.003, 0.45)
    bolt(pin_center+Y*0.165, Y, 0.036,
         0.023, GALV, False, 0.45)

    eye(pin_center, Y, -Z, 0.071, 0.030,
        0.110, 0.071, STEEL, 16, 0.45, OILED)

    beam((2.929, -1.85, 4.478),
         (3.411, -1.85, 4.478),
         0.106, 0.092, BUFF_D, 0.010, Y,
         detail=0.45, mode=WELDED)

    set_bearing(D, 0.228)

    for s in (-1, 1):
        link_stations = [
            (0.405, -1.930, 4.000),
            (0.383, -1.920, 4.060),
            (0.360, -1.910, 4.140),
            (0.340, -1.900, 4.250),
            (0.318, -1.890, 4.380),
            (0.286, -1.880, 4.610),
            (0.260, -1.870, 4.890),
            (0.239, -1.860, 5.100),
            (0.222, -1.850, 5.201)
        ]

        path = [V((3.17+s*x, y, z)) for x, y, z in link_stations]
        pipe(path, 0.0355, BUFF_L, 12, 0.45)

        p = V((3.17+s*0.398, -1.946, 3.963))
        drum(p, X, 0.052, 0.092,
             STEEL, 14, 0.004, 0.50, OILED)
        bolt(p+X*s*0.046, X*s,
             0.027, 0.018, GALV, False, 0.50)

        p = V((3.17+s*0.286, -1.880, 4.610))
        drum(p, X, 0.051, 0.098,
             BUFF_D, 14, 0.005, 0.45, OILED)
        bolt(p+X*s*0.049, X*s,
             0.025, 0.017, GALV, False, 0.45)

        # The top of each keeper overlaps its link boss.
        plate(
            D+X*(s*0.224), Y, Z,
            [(-0.045, 0.243), (0.071, 0.243),
             (0.074, 0.566), (0.042, 0.651),
             (-0.065, 0.651), (-0.087, 0.566)],
            0.086, BUFF, 0.45, bevel=0.004
        )

    set_bearing()


def make_hauling_block():
    global component
    component = 5
    hauling_sheave()
    block_cheeks()
    block_suspension()


# ---------------------------------------------------------------------------
# Independent starboard lagged engine exhaust.
# ---------------------------------------------------------------------------

def stack_clamp(z, index):
    c = STACK+Z*z
    detail = 1.0 if z < 2.20 else 0.50
    radius = 0.191 if index < 2 else 0.184

    turn(
        c, Z,
        [(-0.0305, radius-0.006),
         (-0.026, radius),
         (0.026, radius),
         (0.0305, radius-0.006)],
        GALV if index < 2 else HOT_STEEL,
        32, detail=detail,
        service=HEAT if index == 2 else NORMAL_SERVICE
    )

    for s in (-1, 1):
        box(c+X*0.182+Y*s*0.025,
            (0.044, 0.027, 0.057),
            DSTEEL, 0.004, detail)

    rod(c+X*0.196-Y*0.051, c+X*0.196+Y*0.051,
        0.010, STEEL, 8, detail)

    bolt(c+X*0.196+Y*0.046, Y,
         0.016, 0.014, GALV, False, detail)
    bolt(c+X*0.196-Y*0.046, -Y,
         0.015, 0.012, GALV, False, detail)


def make_exhaust_body():
    global component
    component = 6
    set_bearing()

    # Original lower seat remains 35 mm above the vessel datum.
    turn(
        STACK, Z,
        [(0.035, 0.172), (0.040, 0.192),
         (0.072, 0.192), (0.080, 0.181),
         (0.091, 0.153), (0.186, 0.153),
         (0.224, 0.166), (0.256, 0.168),
         (0.598, 0.168), (0.625, 0.163),
         (3.246, 0.163), (3.274, 0.172),
         (3.909, 0.172), (4.101, 0.173),
         (4.151, 0.166), (4.184, 0.148),
         (4.201, 0.129)],
        BUFF, 36,
        bands={
            0: DSTEEL, 1: BUFF_D, 2: BUFF_O,
            3: BUFF_D, 5: BUFF_O, 8: DSTEEL,
            9: LAGGING, 10: GALV, 11: SHIELD,
            12: SHIELD, 13: HOT_STEEL,
            14: HOT_STEEL, 15: DSTEEL
        },
        band_service={12: HEAT, 13: HEAT, 14: HEAT, 15: HEAT}
    )

    for i in range(8):
        a = TAU*(i+0.5)/8
        p = radial(STACK, 0.173, a)+Z*0.076
        bolt(p, Z, 0.0155, 0.016,
             GALV if i not in (2, 6) else STEEL,
             False, 1.0)

    for s in (-1, 1):
        plate(
            STACK+Y*(s*0.140)+Z*0.077, X, Z,
            [(-0.068, 0.0), (0.068, 0.0),
             (0.045, 0.109), (0.024, 0.166),
             (-0.024, 0.166)],
            0.020, BUFF_D, 1.0, bevel=0.0025, welded=True
        )

    # Two overlapping rolled heat-shield sections.
    gap = math.radians(8.0)
    for z0, z1, finish in (
        (0.651, 1.979, SHIELD),
        (1.981, 3.224, GALV)
    ):
        arc_shell(
            STACK, z0, z1, 0.172, 0.181,
            gap, TAU-gap, finish, 44,
            1.0 if z0 < 2.10 else 0.50
        )

        for a in (gap, TAU-gap):
            p = radial(STACK, 0.177, a)
            rod(p+Z*z0, p+Z*z1, 0.0075,
                GALV, 8, 1.0 if z0 < 2.10 else 0.50)

    # Original ship-facing fixing flat.
    box((-3.15, -1.16, 1.94),
        (0.240, 0.050, 2.580), BUFF_O,
        0.008, 1.0, mode=WELDED)

    for z in (0.730, 1.250, 1.980, 2.620, 3.170):
        bolt((-3.031, -1.160, z), X,
             0.014, 0.012, GALV, False,
             1.0 if z < 2.20 else 0.50)

    for i, z in enumerate(STACK_CLAMPS):
        stack_clamp(z, i)

    for z in (0.665, 3.209):
        annulus(STACK+Z*z, Z, 0.158, 0.184, 0.024,
                GALV, 32, 1.0 if z < 2.20 else 0.50)

    for z in (0.715, 1.045, 1.530, 1.830,
              2.190, 2.570, 2.970, 3.138):
        for sign in (-1, 1):
            a = sign*math.radians(16.0)
            direction = X*math.cos(a)+Y*math.sin(a)
            p = STACK+direction*0.179+Z*z
            defer(
                1, bolt, p, direction, 0.010, 0.009,
                GALV, False, 1.0 if z < 2.2 else 0.50, False
            )


def make_exhaust_top():
    global component
    component = 6
    set_bearing()

    # Continuous rolled elbow with a recessed, carbon-black throat.
    path = [
        (-3.240, -1.160, 4.130),
        (-3.240, -1.160, 4.192),
        (-3.240, -1.155, 4.233),
        (-3.240, -1.138, 4.277),
        (-3.240, -1.111, 4.322),
        (-3.240, -1.077, 4.367),
        (-3.240, -1.045, 4.413),
        (-3.240, -1.021, 4.461),
        (-3.240, -1.007, 4.508),
        (-3.240, -1.003, 4.553),
        (-3.240, -1.003, 4.708),
        (-3.240, -1.003, 4.839)
    ]

    ps, frames = path_frames(path)
    n = segments(32)

    outer = [
        circle(p, f[0], f[1], 0.116, n)
        for p, f in zip(ps, frames)
    ]
    cap(outer[0], HOT_STEEL, True, 0.18, HEAT)

    for i in range(len(outer)-1):
        bridge(outer[i], outer[i+1], HOT_STEEL,
               True, PLAIN, 0.40, False, HEAT)

    inner_indices = (11, 10, 9, 8, 7, 6)
    inner = [
        circle(ps[i], frames[i][0], frames[i][1], 0.103, n)
        for i in inner_indices
    ]
    bridge(outer[-1], inner[0], HOT_STEEL,
           False, PLAIN, 0.40, False, CARBON)

    for a, b in zip(inner[:-1], inner[1:]):
        bridge(a, b, SOOT, True, PLAIN, 0.18, False, CARBON)

    cap(inner[-1], SOOT, False, 0.15, CARBON)

    annulus(
        (-3.240, -1.003, 4.823), Z,
        0.101, 0.124, 0.036,
        HOT_STEEL, 32, 0.40, SOOT, CARBON
    )

    annulus(
        (-3.240, -1.003, 4.590), Z,
        0.113, 0.123, 0.038,
        HOT_STEEL, 26, 0.40, SOOT, HEAT
    )

    # Fixed rain flap in its original slightly raised position.
    hinge = V((-3.240, -0.884, 4.849))
    angle = math.radians(13.0)
    along = -Y*math.cos(angle)+Z*math.sin(angle)
    normal = Y*math.sin(angle)+Z*math.cos(angle)
    lid_center = hinge+along*0.120

    turn(
        lid_center, normal,
        [(-0.009, 0.120),
         (-0.005, 0.128),
         (0.005, 0.128),
         (0.010, 0.121)],
        HOT_STEEL, 30,
        bands={0: DSTEEL, 1: HOT_STEEL, 2: SHIELD},
        detail=0.40, service=HEAT
    )

    beam(
        hinge+along*0.008+normal*0.009,
        hinge+along*0.203+normal*0.009,
        0.036, 0.014, DSTEEL, 0.003, X,
        detail=0.40, service=HEAT
    )

    for s in (-1, 1):
        plate(
            hinge+X*(s*0.059), Y, Z,
            [(-0.049, -0.105), (-0.010, -0.105),
             (0.013, -0.059), (0.017, 0.005),
             (0.007, 0.023), (-0.013, 0.023),
             (-0.028, 0.007)],
            0.017, HOT_STEEL, 0.40, HEAT
        )

        drum(hinge+X*(s*0.054), X,
             0.022, 0.040, DSTEEL, 12,
             0.003, 0.40, HEAT)

    rod(hinge-X*0.092, hinge+X*0.092,
        0.011, GALV, 10, 0.40, OILED)

    for s in (-1, 1):
        bolt(hinge+X*s*0.090, X*s,
             0.014, 0.012, STEEL, False, 0.40)

    beam(hinge+along*0.006, hinge-along*0.065,
         0.033, 0.018, HOT_STEEL, 0.003, X,
         detail=0.40, service=HEAT)

    drum(hinge-along*0.061, X, 0.023, 0.075,
         HOT_STEEL, 12, 0.003, 0.40, HEAT)


# ---------------------------------------------------------------------------
# Original five-lens worklight and impact cage.
# ---------------------------------------------------------------------------

def make_stack_floodlight():
    global component
    component = 7
    set_bearing()

    rod((-3.240, -1.151, 3.710),
        (-3.240, -0.472, 3.710),
        0.039, BUFF_O, 16, 0.50)

    drum((-3.240, -0.989, 3.710), Y,
         0.068, 0.044, BUFF_D, 18, 0.005, 0.50)

    plate(
        (-3.240, -0.974, 3.691), Y, Z,
        [(-0.043, 0.027), (0.198, 0.027),
         (0.183, -0.018), (-0.032, -0.123)],
        0.036, BUFF_D, 0.50, welded=True
    )

    box((-3.240, -0.676, 3.550),
        (0.457, 0.124, 0.178), LAMP, 0.014, 0.50)

    box((-3.240, -0.615, 3.550),
        (0.458, 0.020, 0.174), DSTEEL, 0.009, 0.50)

    for s in (-1, 1):
        x = -3.24+s*0.192
        plate(
            (x, -0.670, 3.550), Y, Z,
            [(-0.060, 0.027), (0.045, 0.027),
             (0.045, 0.159), (0.012, 0.183),
             (-0.034, 0.168)],
            0.020, GALV, 0.50
        )

        beam((-3.240, -0.671, 3.711),
             (x, -0.671, 3.711),
             0.034, 0.032, GALV, 0.004, Y, detail=0.50)

        bolt((x+s*0.009, -0.671, 3.614), X*s,
             0.017, 0.014, STEEL, False, 0.50)

    positions = (-3.410, -3.330, -3.240, -3.160, -3.080)

    for x in positions:
        c = V((x, -0.601, 3.550))
        turn(
            c, Y,
            [(-0.010, 0.0385),
             (-0.003, 0.0395),
             (0.010, 0.0395),
             (0.016, 0.037),
             (0.020, 0.033)],
            DSTEEL, 16,
            bands={1: GALV, 2: GALV, 3: GASKET},
            detail=0.50
        )

        turn(
            c, Y,
            [(0.015, 0.033),
             (0.021, 0.033),
             (0.025, 0.030),
             (0.027, 0.022)],
            GLASS, 16, detail=0.50
        )

    for z in (3.487, 3.613):
        pipe(
            [(-3.461, -0.610, z),
             (-3.461, -0.570, z),
             (-3.450, -0.561, z),
             (-3.030, -0.561, z),
             (-3.019, -0.570, z),
             (-3.019, -0.610, z)],
            0.006, GALV, 6, 0.50
        )

    for x in (-3.453, -3.370, -3.285, -3.200, -3.120, -3.027):
        pipe(
            [(x, -0.610, 3.478),
             (x, -0.566, 3.478),
             (x, -0.555, 3.491),
             (x, -0.555, 3.609),
             (x, -0.566, 3.622),
             (x, -0.610, 3.622)],
            0.0055, GALV, 6, 0.50
        )

    cable = [
        (-3.259, -1.008, 3.678),
        (-3.272, -0.934, 3.660),
        (-3.279, -0.841, 3.648),
        (-3.283, -0.772, 3.612),
        (-3.280, -0.725, 3.589)
    ]

    pipe(cable, 0.011, RUBBER, 8, 0.50)
    ferrule(V(cable[-1]), V(cable[-2])-V(cable[-1]),
            0.017, 0.040, GALV, 0.50)

    for x in (-3.447, -3.033):
        for z in (3.482, 3.618):
            defer(3, bolt, (x, -0.606, z), Y,
                  0.010, 0.010, GALV, False, 0.50, False)


# ---------------------------------------------------------------------------
# Additional fittings within the available triangle budget.
# ---------------------------------------------------------------------------

def additional_fittings():
    global component
    component = 1
    set_bearing()

    # Tread socket retaining collars.
    for z in RUNG_LEVELS:
        for side in (-1, 1):
            y = -9.63+side*0.143
            defer(
                2, drum, (3.246, y, z), X,
                0.023, 0.013, STEEL, 10, 0.002, 1.0, POLISHED
            )

    # Foundation washer and thread details have priority over high fittings.
    for i in range(12):
        a = TAU*i/12
        u = X*math.cos(a)+Y*math.sin(a)
        if u.x > 0.9:
            continue
        p = PEDESTAL+u*0.419+Z*0.130
        defer(6, drum, p, u, 0.012,
              0.011, BUFF_D, 8, 0.0, 1.0)

    component = 6
    for z in (0.682, 1.252, 1.981, 3.196):
        for a in (PI*0.51, PI, PI*1.49):
            p = radial(STACK, 0.167, a)+Z*z
            direction = V((math.cos(a), math.sin(a), 0.0))
            defer(
                6, drum, p, direction, 0.018,
                0.030, DSTEEL, 10, 0.002, 0.20
            )

    component = 5
    set_bearing(D, 0.218)
    for s in (-1, 1):
        side = X*s
        for j in range(8):
            a = TAU*j/8
            p = D+side*0.403+(
                Y*math.cos(a)+Z*math.sin(a)
            )*0.300
            defer(
                4, drum, p, side,
                0.027, 0.006, DSTEEL, 10, 0.0, 0.50, OILED
            )
    set_bearing()


def construct(q):
    global triangles, quality, component, bearing
    quality = q
    triangles = 0
    component = 0
    bearing = (0.0, 0.0, 0.0)
    verts.clear()
    faces.clear()
    fdata.clear()
    extras.clear()
    random.seed(SEED)

    make_pedestal()
    make_boom_structure()
    make_hydraulics()
    make_boom_lines()
    make_forward_leads()
    make_hauling_block()

    make_exhaust_body()
    make_exhaust_top()
    make_stack_floodlight()
    additional_fittings()


# Preserve complete mechanical assemblies and allocate the remaining
# triangles to the best visible radial resolution and secondary fittings.
for q in (
    1.20, 1.16, 1.12, 1.08, 1.04, 1.00,
    0.97, 0.94, 0.91, 0.88, 0.85, 0.82,
    0.79, 0.76, 0.73, 0.70, 0.67, 0.64,
    0.61, 0.58, 0.55, 0.52, 0.49, 0.46
):
    construct(q)
    if triangles <= LIMIT-850:
        break


# Lower radial resolution only on small secondary parts if required.
if triangles > LIMIT:
    def segments(n):
        if n <= 6:
            return n
        if n >= 40:
            return 24
        if n >= 32:
            return 18
        if n >= 24:
            return 14
        if n >= 16:
            return 10
        return 6

    construct(0.46)

if triangles > LIMIT:
    raise RuntimeError("HeronGantry primary geometry exceeds the triangle limit")


for priority, order, group, hub, fun, args, kwargs in sorted(
    extras, key=lambda item: (item[0], item[1])
):
    if triangles >= LIMIT-11:
        break

    component = group
    bearing = hub
    nv, nf, nt = len(verts), len(faces), triangles
    fun(*args, **kwargs)

    if triangles > LIMIT:
        del verts[nv:]
        del faces[nf:]
        del fdata[nf:]
        triangles = nt


# The two original assemblies remain independent.
# No geometry may extend across the open working deck.
for p in verts:
    if -2.85 < p[0] < 1.40:
        raise RuntimeError("Unexpected geometry crossing the working deck")


# ---------------------------------------------------------------------------
# Construct one mesh and orient all closed fabrication shells.
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronGantry")
mesh.from_pydata(verts, [], faces)
mesh.update()

source_id = mesh.attributes.new(
    name="_source_face", type='INT', domain='FACE'
)
source_id.data.foreach_set("value", list(range(len(faces))))

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        bm.free()
        raise RuntimeError("Open fabrication shell in HeronGantry")

bm.to_mesh(mesh)
bm.free()
mesh.update()

source_id = mesh.attributes["_source_face"]
source_order = [item.value for item in source_id.data]
mesh.attributes.remove(source_id)

material = make_material()
mesh.materials.append(material)

mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
mesh.attributes.new(name="coat", type='FLOAT_COLOR', domain='FACE')
mesh.attributes.new(name="finish", type='FLOAT_VECTOR', domain='FACE')
mesh.attributes.new(name="service", type='FLOAT_VECTOR', domain='FACE')
mesh.attributes.new(name="bearing", type='FLOAT_VECTOR', domain='FACE')
mesh.attributes.new(name="fabrication", type='FLOAT_VECTOR', domain='FACE')
mesh.attributes.new(name="edge_a", type='FLOAT_VECTOR', domain='CORNER')
mesh.attributes.new(name="edge_b", type='FLOAT_VECTOR', domain='CORNER')

details = []
coats = []
finishes = []
services = []
bearings = []
fabrication = []
smooth_flags = []

edge_a = [0.0]*(3*len(mesh.loops))
edge_b = [0.0]*(3*len(mesh.loops))

for poly in mesh.polygons:
    src = source_order[poly.index]
    specification, smooth, mode, override, exposure, group, hub = fdata[src]
    rgb, metal, rough, paint = specification

    c = poly.center
    normal = poly.normal

    if override is not None:
        importance = override
    elif c.z < 2.31:
        importance = 1.0
    elif c.z < 3.65:
        importance = 0.50
    elif c.z < 4.55:
        importance = 0.50 if normal.z < 0.35 else 0.30
    else:
        importance = 0.30 if normal.z < 0.25 else 0.20

    if c.z < 0.081 and normal.z < -0.85:
        importance = 0.15
    elif c.z > 3.40 and normal.z > 0.84:
        importance = min(importance, 0.20)

    if group == 1 and c.z < 2.30 and importance > 0.23:
        importance = 1.0

    if group == 6 and c.z < 2.30 and importance > 0.23:
        importance = 1.0

    details.append(importance)
    coats.extend((rgb[0], rgb[1], rgb[2], 1.0))
    finishes.extend((metal, rough, paint))
    services.extend(exposure)
    bearings.extend(hub)
    fabrication.extend((
        1.0 if group == 1 else 0.0,
        1.0 if group == 6 else 0.0,
        1.0 if mode == WEB else 0.0
    ))
    smooth_flags.append(smooth)

    count = poly.loop_total
    indices = list(poly.vertices)
    coords = [mesh.vertices[i].co.copy() for i in indices]

    # Preserve physical edge distances through any face reversal.
    # Smooth rolled surfaces receive no artificial facet-edge wear.
    original = faces[src]
    allowed = None

    if mode in (ROUND, SHELL) and len(original) == 4:
        allowed = {
            frozenset((original[0], original[1])),
            frozenset((original[2], original[3]))
        }

    weld_weight = 0.0
    if mode == WEB:
        weld_weight = 1.0
    elif mode == WELDED:
        weld_weight = 0.78

    distances = [[2.0, 2.0, 2.0, 2.0] for _ in range(count)]
    drop_distances = [2.0]*count

    if count == 4 and mode != PLAIN:
        edge_info = []
        for j in range(4):
            k = (j+1) % 4
            if allowed is not None:
                if frozenset((indices[j], indices[k])) not in allowed:
                    continue

            e = coords[k]-coords[j]
            length = e.length
            if length < 1.0e-8:
                continue

            mid = (coords[j]+coords[k])*0.5
            edge_info.append((j, k, e, length, mid))

        if mode == WEB:
            # Opposite long and short edges are stored independently.
            # The closest real frame determines the plate dishing.
            pair_length_a = (
                (coords[1]-coords[0]).length +
                (coords[3]-coords[2]).length
            )
            pair_length_b = (
                (coords[2]-coords[1]).length +
                (coords[0]-coords[3]).length
            )
            swap = pair_length_a < pair_length_b
        else:
            swap = False

        for j, k, e, length, mid in edge_info:
            channel = (j+1) % 4 if swap else j
            for corner in range(4):
                distance = e.cross(coords[corner]-coords[j]).length/length
                distances[corner][channel] = min(2.0, distance)

        if mode in (WEB, WELDED) and edge_info:
            # Measure vertical drop from the uppermost sloped weld.
            # This keeps oxide streaks aligned with gravity on both booms.
            candidates = []
            for j, k, e, length, mid in edge_info:
                horizontal = math.hypot(e.x, e.y)
                if horizontal > 0.08*length:
                    candidates.append((mid.z, length, j, k, e))
            if candidates:
                candidates.sort(key=lambda item: (item[0], item[1]),
                                reverse=True)
                _, _, j, k, e = candidates[0]
                horizontal_sq = e.x*e.x+e.y*e.y
                for corner in range(4):
                    p = coords[corner]
                    q = p-coords[j]
                    t = (q.x*e.x+q.y*e.y)/max(horizontal_sq, 1.0e-12)
                    top_z = coords[j].z+t*e.z
                    drop_distances[corner] = min(
                        2.0, max(0.0, top_z-p.z)
                    )

    for corner in range(count):
        li = poly.loop_start+corner
        d = distances[corner]
        idx = 3*li
        edge_a[idx] = d[0]
        edge_a[idx+1] = d[2]
        edge_a[idx+2] = weld_weight
        edge_b[idx] = d[1]
        edge_b[idx+1] = d[3]
        edge_b[idx+2] = drop_distances[corner]


mesh.attributes["detail"].data.foreach_set("value", details)
mesh.attributes["coat"].data.foreach_set("color", coats)
mesh.attributes["finish"].data.foreach_set("vector", finishes)
mesh.attributes["service"].data.foreach_set("vector", services)
mesh.attributes["bearing"].data.foreach_set("vector", bearings)
mesh.attributes["fabrication"].data.foreach_set("vector", fabrication)
mesh.attributes["edge_a"].data.foreach_set("vector", edge_a)
mesh.attributes["edge_b"].data.foreach_set("vector", edge_b)

mesh.polygons.foreach_set("use_smooth", smooth_flags)

# Smooth rolled surfaces and preserve sharp plate junctions.
edge_faces = [[] for _ in mesh.edges]

for poly in mesh.polygons:
    for li in poly.loop_indices:
        edge_faces[mesh.loops[li].edge_index].append(poly.index)

sharp = mesh.attributes.get("sharp_edge")
if sharp is None:
    sharp = mesh.attributes.new(
        name="sharp_edge", type='BOOLEAN', domain='EDGE'
    )

sharp_values = []
cos_limit = math.cos(math.radians(53.0))

for adjoining in edge_faces:
    if len(adjoining) != 2:
        sharp_values.append(True)
        continue

    a, b = adjoining
    if not smooth_flags[a] or not smooth_flags[b]:
        sharp_values.append(True)
    else:
        cosine = mesh.polygons[a].normal.dot(mesh.polygons[b].normal)
        sharp_values.append(cosine < cos_limit)

sharp.data.foreach_set("value", sharp_values)

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("HeronGantry final triangle count exceeds 30000")

obj = bpy.data.objects.new("HeronGantry", mesh)
bpy.context.scene.collection.objects.link(obj)

# Original vessel datum, axes and orientation.
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
