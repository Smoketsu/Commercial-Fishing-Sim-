import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(341960)

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

DECK = 2.380
TRI_LIMIT = 30000

# All dimensions are in ship coordinates. The object origin remains at the
# vessel origin, including the companionway extending below the main deck.

# ===========================================================================
# Marine finishes
#
# edge_near.xy and edge_far.xy carry physical distances from fabricated
# boundaries. Their third components carry the distance down from the upper
# edge and up from the lower edge respectively.
# ===========================================================================

materials = []


def make_material(name, color, metallic, roughness, kind="paint",
                  wear=0.6, seed=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    cursor = [0]

    def node(identifier):
        n = nodes.new(identifier)
        i = cursor[0]
        cursor[0] += 1
        n.location = (-3400 + (i // 13) * 220, 1350 - (i % 13) * 215)
        return n

    def put(value, socket):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def op(operation, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = operation
        put(a, n.inputs[0])
        if b is not None:
            put(b, n.inputs[1])
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b):
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def maximum(a, b):
        return op("MAXIMUM", a, b)

    def minimum(a, b):
        return op("MINIMUM", a, b)

    def absolute(a):
        return op("ABSOLUTE", a)

    def clamp(a):
        return op("MULTIPLY", a, 1.0, True)

    def inv(a):
        return sub(1.0, a)

    def ramp(a, lo, hi):
        return op("MULTIPLY", sub(a, lo), 1.0 / (hi - lo), True)

    def fall(a, lo, hi):
        return inv(ramp(a, lo, hi))

    def vecop(operation, a, b):
        n = node("ShaderNodeVectorMath")
        n.operation = operation
        put(a, n.inputs[0])
        put(b, n.inputs[1])
        return n.outputs[0]

    def separate(a):
        n = node("ShaderNodeSeparateXYZ")
        put(a, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def mix(a, b, factor):
        n = node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        put(factor, n.inputs[0])
        put(a, n.inputs[1])
        put(b, n.inputs[2])
        return n.outputs[0]

    def rgba(c, factor=1.0):
        return tuple(max(0.0, min(1.0, v * factor)) for v in c) + (1.0,)

    def noise(co, scale, detail=3.0, rough=0.62, distortion=0.0):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        put(co, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def line_distance(value, pitch, offset):
        return op("PINGPONG", add(value, offset), pitch * 0.5)

    tex = node("ShaderNodeTexCoord")
    obj = tex.outputs["Object"]
    ox, oy, oz = separate(obj)

    rng = random.Random(19073 + seed * 379)
    offset = tuple(rng.uniform(-31.0, 31.0) for _ in range(3))
    pos = vecop("ADD", obj, offset)

    broad = noise(pos, 0.53, 3.8, 0.61, 0.21)
    cloudy = noise(pos, 2.75, 4.3, 0.64, 0.14)
    medium = noise(pos, 11.7, 3.5, 0.66, 0.18)
    grain = noise(pos, 73.0, 3.2, 0.64)
    fine = noise(pos, 330.0, 2.2, 0.61)

    vertical = vecop("MULTIPLY", pos, (29.0, 29.0, 1.16))
    vertical_fine = vecop("MULTIPLY", pos, (83.0, 83.0, 2.35))
    streak = noise(vertical, 1.0, 3.1, 0.61, 0.12)
    thread = noise(vertical_fine, 1.0, 2.6, 0.65, 0.08)

    attr_a = node("ShaderNodeAttribute")
    attr_a.attribute_type = "GEOMETRY"
    attr_a.attribute_name = "edge_near"

    attr_b = node("ShaderNodeAttribute")
    attr_b.attribute_type = "GEOMETRY"
    attr_b.attribute_name = "edge_far"

    ax, ay, drop = separate(attr_a.outputs["Vector"])
    bx, by, rise = separate(attr_b.outputs["Vector"])

    side_distance = minimum(ax, bx)
    boundary = minimum(side_distance, minimum(ay, by))
    low = fall(rise, 0.012, 0.235)
    lower_corner = mul(low, fall(side_distance, 0.015, 0.145))
    upper = fall(drop, 0.008, 0.095)

    # The long-wavelength variation represents unevenly chalked paint and
    # successive coats. Large quiet areas remain between the repairs.
    fade = add(mul(broad, 0.68), mul(cloudy, 0.32))
    base = mix(rgba(color, 0.79), rgba(color, 1.16), fade)
    metal = metallic
    rough = add(roughness, mul(sub(cloudy, 0.5), 0.19))
    rough = add(rough, mul(sub(grain, 0.5), 0.095))

    height = add(mul(grain, 0.33), mul(fine, 0.67))
    bump_strength = 0.19
    bump_distance = 0.0008

    if kind in {"paint", "plate", "deck", "casting", "coaming"}:
        # Soft-edged isolated roller repairs, in the assembled object's space.
        roller_co = vecop("MULTIPLY", pos, (1.16, 1.08, 1.70))
        roller = noise(roller_co, 0.94, 2.0, 0.55, 0.095)
        patch_field = add(mul(roller, 0.86), mul(medium, 0.14))
        patch = ramp(patch_field, 0.610, 0.658)

        repair_color = (
            min(0.97, color[0] * 1.035 + 0.007),
            min(0.97, color[1] * 1.045 + 0.007),
            min(0.97, color[2] * 1.055 + 0.006),
            1.0
        )
        base = mix(base, repair_color, mul(patch, 0.71))
        rough = sub(rough, mul(patch, 0.045))

        # Weld toes, frame hollows and distortion are normal-map detail.
        seam = 0.0
        toe = 0.0
        hollow = 0.0
        contact = 0.0

        if kind == "plate":
            geometry = node("ShaderNodeNewGeometry")
            nx, ny, nz = separate(geometry.outputs["Normal"])
            x_facing = absolute(nx)
            horizontal = absolute(nz)

            dist_x = line_distance(ox, 1.275, 0.632)
            dist_y = line_distance(oy, 1.532, 0.785)
            upright = add(mul(dist_x, inv(x_facing)),
                          mul(dist_y, x_facing))

            seam_d = minimum(upright, absolute(sub(oz, 1.862)))
            seam_d = add(seam_d, mul(sub(grain, 0.5), 0.0027))

            seam = mul(fall(seam_d, 0.0015, 0.0052), inv(horizontal))
            toe = mul(fall(seam_d, 0.0048, 0.019), inv(horizontal))

            frame_width = add(mul(0.6375, inv(x_facing)),
                              mul(0.766, x_facing))
            frame_f = op("DIVIDE", upright, maximum(frame_width, 0.01))
            hollow = mul(op("SINE", mul(frame_f, PI * 0.5)),
                         inv(horizontal))
            hollow = mul(hollow, add(0.72, mul(broad, 0.28)))

            height = sub(height, mul(hollow, 0.54))
            height = add(height, mul(seam, add(0.50, mul(grain, 0.32))))
            height = sub(height, mul(toe, 0.10))

            base = mix(base, rgba(color, 0.77), mul(toe, 0.23))
            bump_distance = 0.0036
            bump_strength = 0.36

        elif kind == "deck":
            dx = line_distance(ox, 1.92, 0.74)
            dy = line_distance(oy, 2.36, 0.39)
            d = minimum(dx, dy)
            d = add(d, mul(sub(grain, 0.5), 0.0028))

            seam = fall(d, 0.0018, 0.0053)
            toe = fall(d, 0.0046, 0.018)

            frame_dx = line_distance(ox, 0.96, 0.74)
            frame_dy = line_distance(oy, 1.18, 0.39)
            hx = op("SINE", mul(frame_dx, PI / 0.96))
            hy = op("SINE", mul(frame_dy, PI / 1.18))
            hollow = mul(mul(hx, hy), add(0.74, mul(broad, 0.26)))

            aggregate = noise(pos, 376.0, 2.4, 0.67)
            grit = ramp(aggregate, 0.425, 0.59)

            height = add(mul(height, 0.26), mul(grit, 0.44))
            height = sub(height, mul(hollow, 0.32))
            height = add(height, mul(seam, add(0.42, mul(grain, 0.28))))
            height = sub(height, mul(toe, 0.085))

            base = mix(base, (0.065, 0.079, 0.079, 1.0), mul(toe, 0.43))
            rough = add(rough, mul(grit, 0.10))

            # Contact shadows and staining are centred on actual foundations.
            def rect_contact(xx, yy, cx, cy, hx, hy, spread):
                a = sub(absolute(sub(xx, cx)), hx)
                b = sub(absolute(sub(yy, cy)), hy)
                return fall(maximum(a, b), 0.0, spread)

            absx = absolute(ox)
            bitt_a = rect_contact(absx, oy, 1.4, -30.45, 0.25, 0.24, 0.12)
            bitt_b = rect_contact(absx, oy, 1.4, -32.31, 0.25, 0.24, 0.12)

            hatch = rect_contact(ox, oy, 0.04, -32.10, 0.66, 0.565, 0.13)
            machinery = rect_contact(ox, oy, -1.0, -28.19, 0.83, 0.61, 0.19)
            locker = rect_contact(ox, oy, 2.92, -29.73, 0.49, 0.315, 0.11)
            raft = rect_contact(absx, oy, 3.205, -28.305, 0.39, 0.46, 0.10)
            vent = rect_contact(absx, oy, 3.924, -27.115, 0.17, 0.17, 0.12)

            chain_x = minimum(absolute(add(ox, 1.852)),
                              absolute(add(ox, 0.208)))

            stopper = mul(fall(chain_x, 0.205, 0.33),
                          fall(absolute(add(oy, 29.50)), 0.30, 0.44))

            hawse = mul(fall(chain_x, 0.15, 0.27),
                        fall(absolute(add(oy, 30.91)), 0.22, 0.39))

            contact = maximum(maximum(bitt_a, bitt_b),
                              maximum(hatch, machinery))
            contact = maximum(contact, maximum(locker, raft))
            contact = maximum(contact, maximum(vent, maximum(stopper, hawse)))

            contact = mul(contact, ramp(add(mul(cloudy, 0.55),
                                           mul(medium, 0.45)), 0.28, 0.69))

            oil = maximum(machinery, maximum(stopper, hawse))
            oil = mul(oil, ramp(add(mul(medium, 0.57), mul(broad, 0.43)),
                                0.36, 0.68))

            base = mix(base, (0.031, 0.032, 0.025, 1.0), mul(oil, 0.57))
            rough = sub(rough, mul(oil, 0.25))

            wet = ramp(add(mul(broad, 0.57), mul(cloudy, 0.43)),
                       0.515, 0.670)
            base = mix(base, rgba(color, 0.57), mul(wet, 0.54))
            rough = sub(rough, mul(wet, 0.19))

            bump_distance = 0.0031
            bump_strength = 0.43

        # Corrosion has a source. The irregular gate interrupts long edges,
        # leaving intact painted lengths beside deeply weathered areas.
        broken = add(mul(cloudy, 0.48), mul(medium, 0.34))
        broken = add(broken, mul(grain, 0.18))

        gate = ramp(broken, 0.469, 0.628)
        edge_width = add(0.0020, mul(gate, 0.0205))
        ragged_d = add(boundary, mul(sub(grain, 0.5), 0.0085))

        edge_band = inv(ramp(op("DIVIDE", ragged_d, edge_width), 0.15, 1.0))
        edge_loss = mul(edge_band, ramp(broken, 0.434, 0.578))

        weld_loss = mul(toe, ramp(add(mul(cloudy, 0.61),
                                      mul(grain, 0.39)), 0.535, 0.686))
        foot_loss = mul(contact, ramp(medium, 0.465, 0.673))

        source = maximum(edge_loss, maximum(weld_loss, foot_loss))
        source = mul(source, wear)

        # Rain runs vertically from upper welds, returns and edge fittings.
        # The threshold rises with distance, narrowing and ending each run.
        run_field = add(mul(streak, 0.63), mul(thread, 0.23))
        run_field = add(run_field, mul(cloudy, 0.14))

        length_field = add(0.22, mul(cloudy, 0.94))
        relative_drop = op("DIVIDE", drop, length_field)

        run_gate = ramp(sub(run_field, mul(relative_drop, 0.124)),
                        0.594, 0.703)
        run_gate = mul(run_gate, fall(relative_drop, 0.19, 1.23))

        side_run = mul(fall(side_distance, 0.018, 0.17),
                       ramp(sub(run_field, mul(drop, 0.065)), 0.565, 0.70))

        # Fittings close to the side of a plate seed individual narrow runs.
        fastener_line = absolute(sub(side_distance, 0.043))
        fastener_line = add(fastener_line, mul(sub(thread, 0.5), 0.015))
        fastener_run = mul(fall(fastener_line, 0.0018, 0.012),
                           fall(drop, 0.06, 0.42))
        fastener_run = mul(fastener_run, ramp(streak, 0.53, 0.70))

        runs = maximum(run_gate, maximum(side_run, fastener_run))
        runs = mul(runs, wear * (0.60 if kind == "plate" else 0.43))

        if kind == "deck":
            runs = 0.0

        primer = ramp(source, 0.12, 0.58)
        oxidation = ramp(add(mul(cloudy, 0.48), mul(streak, 0.52)),
                         0.38, 0.64)

        rust_col = mix((0.067, 0.019, 0.006, 1.0),
                       (0.294, 0.087, 0.021, 1.0), medium)
        dark_rust = mix((0.037, 0.018, 0.010, 1.0),
                        (0.150, 0.046, 0.015, 1.0), grain)

        base = mix(base, rust_col, runs)
        base = mix(base, (0.172, 0.055, 0.020, 1.0), mul(primer, 0.74))
        base = mix(base, mix(dark_rust, rust_col, oxidation),
                   ramp(source, 0.35, 0.81))

        rough = add(rough, mul(primer, 0.135))
        rough = add(rough, mul(runs, 0.08))
        metal = mul(metallic, inv(mul(primer, 0.83)))
        height = sub(height, mul(primer, 0.145))

        # Deposits concentrate around the lower returns and foundation edges.
        collected = maximum(mul(low, 0.72), lower_corner)
        collected = maximum(collected, contact)
        grime = mul(collected, ramp(add(mul(medium, 0.63),
                                        mul(cloudy, 0.37)), 0.30, 0.67))

        salt = mul(maximum(mul(low, 0.74), mul(upper, 0.29)),
                   ramp(add(mul(thread, 0.53), mul(grain, 0.47)),
                        0.565, 0.735))

        base = mix(base, (0.040, 0.038, 0.030, 1.0), mul(grime, 0.42))
        base = mix(base, (0.65, 0.66, 0.59, 1.0), mul(salt, 0.26))
        rough = add(rough, mul(salt, 0.12))

        if kind == "casting":
            cast = noise(pos, 145.0, 2.7, 0.68)
            height = add(mul(height, 0.74), mul(cast, 0.26))
            bump_distance = 0.0016
            bump_strength = 0.29

        elif kind == "coaming":
            bump_distance = 0.0016
            bump_strength = 0.26

    elif kind in {"metal", "polished", "chain"}:
        scratch_co = vecop("MULTIPLY", pos, (8.5, 2.1, 158.0))
        scratch = noise(scratch_co, 1.0, 2.5, 0.63, 0.12)
        scratches = ramp(scratch, 0.638, 0.776)

        oxide_field = add(mul(cloudy, 0.50), mul(medium, 0.30))
        oxide_field = add(oxide_field, mul(streak, 0.20))
        oxide = mul(ramp(oxide_field, 0.535, 0.694), wear)

        base = mix(base, (0.115, 0.039, 0.012, 1.0), oxide)
        metal = mul(metallic, inv(mul(oxide, 0.85)))
        rough = add(rough, mul(oxide, 0.245))

        if kind == "polished":
            rub = ramp(add(mul(cloudy, 0.44), mul(grain, 0.56)),
                       0.32, 0.64)
            base = mix(base, (0.42, 0.455, 0.448, 1.0), mul(rub, 0.55))
            rough = sub(rough, mul(rub, 0.075))
            base = mix(base, (0.48, 0.49, 0.47, 1.0), mul(scratches, 0.24))

        elif kind == "chain":
            rub = ramp(add(mul(medium, 0.53), mul(grain, 0.47)),
                       0.555, 0.71)
            base = mix(base, (0.268, 0.248, 0.208, 1.0), mul(rub, 0.64))
            rough = sub(rough, mul(rub, 0.135))

            oil = ramp(cloudy, 0.38, 0.63)
            base = mix(base, (0.033, 0.028, 0.022, 1.0), mul(oil, 0.38))
            rough = sub(rough, mul(oil, 0.07))

        height = add(mul(height, 0.61), mul(scratch, 0.39))
        bump_distance = 0.00059
        bump_strength = 0.19

    elif kind == "glassfiber":
        fibre_co = vecop("MULTIPLY", pos, (151.0, 19.0, 102.0))
        fibre = noise(fibre_co, 1.0, 2.4, 0.60)

        yellow = ramp(add(mul(broad, 0.60), mul(streak, 0.40)),
                      0.49, 0.716)
        base = mix(base, (0.57, 0.523, 0.383, 1.0), mul(yellow, 0.24))

        dirt = mul(fall(oz, 2.69, 3.034), ramp(medium, 0.41, 0.69))
        base = mix(base, (0.164, 0.160, 0.126, 1.0), mul(dirt, 0.24))

        chalk = ramp(add(mul(grain, 0.56), mul(cloudy, 0.44)), 0.53, 0.70)
        base = mix(base, (0.815, 0.830, 0.782, 1.0), mul(chalk, 0.25))

        height = add(mul(height, 0.65), mul(fibre, 0.35))
        bump_distance = 0.00055
        bump_strength = 0.19

    elif kind == "webbing":
        weave_co = vecop("MULTIPLY", pos, (440.0, 57.0, 440.0))
        weave = noise(weave_co, 1.0, 1.8, 0.56)
        height = add(mul(weave, 0.74), mul(grain, 0.26))
        base = mix(base, (0.122, 0.130, 0.108, 1.0),
                   mul(ramp(cloudy, 0.51, 0.69), 0.27))
        bump_distance = 0.00086
        bump_strength = 0.34

    elif kind == "rubber":
        base = mix(base, rgba(color, 1.38), mul(ramp(grain, 0.5, 0.71), 0.25))
        bump_distance = 0.00065
        bump_strength = 0.17

    elif kind == "dark":
        base = mix(rgba(color, 0.70), rgba(color, 1.23), medium)
        bump_distance = 0.00038
        bump_strength = 0.12

    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_distance
    put(height, bump.inputs["Height"])

    bsdf = node("ShaderNodeBsdfPrincipled")
    out = node("ShaderNodeOutputMaterial")

    put(base, bsdf.inputs["Base Color"])
    put(metal, bsdf.inputs["Metallic"])
    put(clamp(rough), bsdf.inputs["Roughness"])
    put(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.location = (2200, 200)
    bump.location = (1950, -170)
    out.location = (2500, 200)

    materials.append(mat)
    return len(materials) - 1


deck_mat = make_material(
    "Weathered grey non-slip deck",
    (0.147, 0.172, 0.176), 0.045, 0.615, "deck", 0.73, 1)

steel_paint = make_material(
    "Aged grey structural steel",
    (0.111, 0.142, 0.153), 0.09, 0.49, "paint", 0.75, 2)

white_paint = make_material(
    "Chalked marine ivory enamel",
    (0.565, 0.604, 0.567), 0.035, 0.50, "paint", 0.59, 3)

bulkhead_mat = make_material(
    "Welded ivory bulkhead plating",
    (0.555, 0.595, 0.565), 0.035, 0.51, "plate", 0.68, 4)

dark_paint = make_material(
    "Red hull enamel",
    (0.212, 0.019, 0.015), 0.10, 0.43, "paint", 0.76, 5)

coaming_mat = make_material(
    "Tar blue painted deck edge",
    (0.017, 0.028, 0.035), 0.12, 0.455, "coaming", 0.84, 6)

buff = make_material(
    "Faded orange buff machinery enamel",
    (0.515, 0.213, 0.053), 0.08, 0.465, "casting", 0.78, 7)

buff_dark = make_material(
    "Oxidized ochre cast steel",
    (0.281, 0.095, 0.023), 0.105, 0.50, "casting", 0.91, 8)

iron = make_material(
    "Wet blackened iron",
    (0.052, 0.061, 0.062), 0.71, 0.365, "metal", 0.72, 9)

galv = make_material(
    "Salt dulled galvanized steel",
    (0.229, 0.258, 0.253), 0.77, 0.395, "metal", 0.34, 10)

bright = make_material(
    "Rub polished working steel",
    (0.306, 0.335, 0.325), 0.88, 0.278, "polished", 0.12, 11)

chain_mat = make_material(
    "Oiled anchor chain",
    (0.084, 0.073, 0.058), 0.78, 0.36, "chain", 0.81, 12)

rubber = make_material(
    "Graphite rubber seals",
    (0.017, 0.021, 0.021), 0.0, 0.675, "rubber", 0.3, 13)

shadow = make_material(
    "Recessed interior steel",
    (0.006, 0.009, 0.010), 0.17, 0.69, "dark", 0.3, 14)

grp = make_material(
    "Chalked white liferaft glass fibre",
    (0.735, 0.766, 0.719), 0.0, 0.445, "glassfiber", 0.3, 15)

strap_mat = make_material(
    "Weathered charcoal retaining webbing",
    (0.033, 0.045, 0.043), 0.0, 0.72, "webbing", 0.38, 16)

red = make_material(
    "Weathered release lever enamel",
    (0.421, 0.041, 0.014), 0.05, 0.445, "paint", 0.52, 17)

tote_mat = make_material(
    "Scuffed moulded storage tubs",
    (0.095, 0.147, 0.135), 0.0, 0.63, "rubber", 0.54, 18)

shelf_mat = make_material(
    "Weathered galvanized storage framing",
    (0.174, 0.205, 0.198), 0.55, 0.49, "metal", 0.59, 19)

cream = make_material(
    "Aged service housings",
    (0.478, 0.493, 0.439), 0.04, 0.51, "paint", 0.48, 20)


# ===========================================================================
# Closed geometry builders
# ===========================================================================

verts = []
faces = []
face_materials = []
face_detail = []
face_smooth = []
corner_near = []
corner_far = []
sharp_edges = set()
fasteners = []

triangles = 0
quality = 0
DEFAULT_EDGE = (10.0, 10.0, 10.0)


def V(a):
    return Vector(a)


def qpick(values):
    return values[quality]


def reset_geometry():
    global triangles
    verts.clear()
    faces.clear()
    face_materials.clear()
    face_detail.clear()
    face_smooth.clear()
    corner_near.clear()
    corner_far.clear()
    sharp_edges.clear()
    fasteners.clear()
    triangles = 0


def frame(axis, reference=None):
    w = V(axis).normalized()
    if reference is None:
        reference = X if abs(w.x) < 0.85 else Y
    u = V(reference) - w * w.dot(V(reference))
    if u.length_squared < 1.0e-12:
        ref = Z if abs(w.z) < 0.85 else X
        u = ref - w * w.dot(ref)
    u.normalize()
    v = w.cross(u).normalized()
    return u, v, w


def vertex(point):
    verts.append(tuple(point))
    return len(verts) - 1


def face(ids, material, detail=0.5, smooth=False, metrics=None):
    global triangles
    ids = tuple(ids)
    if len(ids) < 3:
        return

    faces.append(ids)
    face_materials.append(material)
    face_detail.append(float(detail))
    face_smooth.append(bool(smooth))
    triangles += len(ids) - 2

    if metrics is None:
        corner_near.extend([DEFAULT_EDGE] * len(ids))
        corner_far.extend([DEFAULT_EDGE] * len(ids))
    else:
        for a, b in metrics:
            corner_near.append(a)
            corner_far.append(b)


def sharp_loop(ring):
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        sharp_edges.add((min(a, b), max(a, b)))


def quad_metrics(ids):
    p = [V(verts[i]) for i in ids]
    width = (p[1] - p[0]).length
    height = (p[3] - p[0]).length

    top = max(t.z for t in p)
    bottom = min(t.z for t in p)
    vertical = top - bottom > 0.025

    coords = ((0.0, 0.0), (width, 0.0),
              (width, height), (0.0, height))

    metrics = []
    for point, (a, b) in zip(p, coords):
        drop = top - point.z if vertical else 10.0
        rise = point.z - bottom if vertical else 10.0
        metrics.append(((a, b, drop), (width - a, height - b, rise)))
    return metrics


def rings_join(rings, material, detail=0.5, smooth=True, cyclic=False,
               cap=True, cap_materials=None, cap_details=None,
               hard=(), edge_metrics=False, axial_metrics=False):
    count = len(rings)
    sides = len(rings[0])
    sections = count if cyclic else count - 1

    if axial_metrics:
        z_values = [verts[i][2] for ring in rings for i in ring]
        top = max(z_values)
        bottom = min(z_values)

    for k in range(sections):
        a = rings[k]
        b = rings[(k + 1) % count]

        mat = material[k] if isinstance(material, (tuple, list)) else material
        det = detail[k] if isinstance(detail, (tuple, list)) else detail
        sm = smooth[k] if isinstance(smooth, (tuple, list)) else smooth

        for i in range(sides):
            j = (i + 1) % sides
            ids = (a[i], a[j], b[j], b[i])
            metrics = None

            if edge_metrics:
                metrics = quad_metrics(ids)
            elif axial_metrics and top - bottom > 0.025:
                metrics = []
                for index in ids:
                    z = verts[index][2]
                    metrics.append(((10.0, top - z, top - z),
                                    (10.0, z - bottom, z - bottom)))

            face(ids, mat, det, sm, metrics)

    for idx in hard:
        sharp_loop(rings[idx % count])

    if cap and not cyclic:
        m0 = material[0] if isinstance(material, (tuple, list)) else material
        m1 = material[-1] if isinstance(material, (tuple, list)) else material
        d0 = detail[0] if isinstance(detail, (tuple, list)) else detail
        d1 = detail[-1] if isinstance(detail, (tuple, list)) else detail

        if cap_materials is not None:
            m0, m1 = cap_materials
        if cap_details is not None:
            d0, d1 = cap_details

        face(reversed(rings[0]), m0, d0)
        face(rings[-1], m1, d1)
        sharp_loop(rings[0])
        sharp_loop(rings[-1])


def rectangle(hx, hy, cut=0.0):
    if cut <= 0.000001:
        return [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]

    c = min(cut, hx * 0.80, hy * 0.80)

    return [
        (-hx + c, -hy), (hx - c, -hy),
        (hx, -hy + c), (hx, hy - c),
        (hx - c, hy), (-hx + c, hy),
        (-hx, hy - c), (-hx, -hy + c)
    ]


def box(center, size, mat, detail=0.5, cut=0.0, bevel=0.0,
        basis=None, top_mat=None, bottom_mat=None, bottom_detail=None):
    c = V(center)
    hx, hy, hz = [float(s) * 0.5 for s in size]
    u, v, w = basis if basis is not None else (X, Y, Z)

    bevel = min(bevel, hx * 0.33, hy * 0.33, hz * 0.42)

    if bevel > 0.00001:
        cut = max(cut, bevel * 1.45)
        sections = [
            (-hz, bevel), (-hz + bevel, 0.0),
            (hz - bevel, 0.0), (hz, bevel)
        ]
    else:
        sections = [(-hz, 0.0), (hz, 0.0)]

    rings = []
    flat_points = []

    for z, inset in sections:
        pts = rectangle(hx - inset, hy - inset,
                        max(0.0001, cut - inset * 0.40) if cut else 0.0)
        flat_points.append(pts)
        rings.append([
            vertex(c + u * x + v * y + w * z) for x, y in pts
        ])

    rings_join(rings, mat, detail, smooth=False,
               cap=False, edge_metrics=True)

    def metrics(points, ids):
        top = max(verts[i][2] for i in ids)
        bottom = min(verts[i][2] for i in ids)
        vertical = top - bottom > 0.025
        result = []
        for (x, y), idx in zip(points, ids):
            z = verts[idx][2]
            result.append((
                (x + hx, y + hy, top - z if vertical else 10.0),
                (hx - x, hy - y, z - bottom if vertical else 10.0)
            ))
        return result

    bottom_d = max(0.15, detail * 0.48) if bottom_detail is None else bottom_detail

    face(reversed(rings[0]), mat if bottom_mat is None else bottom_mat,
         bottom_d, False,
         list(reversed(metrics(flat_points[0], rings[0]))))

    face(rings[-1], mat if top_mat is None else top_mat,
         detail, False, metrics(flat_points[-1], rings[-1]))


def beam(a, b, width, depth, mat, detail=0.5, reference=None, cut=0.0):
    a, b = V(a), V(b)
    d = b - a
    if d.length < 0.0001:
        return
    box((a + b) * 0.5, (width, depth, d.length), mat, detail,
        cut=cut, basis=frame(d, reference))


def prism(origin, polygon, thickness, mat, detail=0.5, basis=None,
          top_mat=None, bottom_mat=None, bottom_detail=None):
    origin = V(origin)
    u, v, w = basis if basis is not None else (X, Y, Z)
    pts = list(polygon)

    area = sum(
        pts[i][0] * pts[(i + 1) % len(pts)][1] -
        pts[(i + 1) % len(pts)][0] * pts[i][1]
        for i in range(len(pts))
    )

    if area < 0.0:
        pts.reverse()

    rings = []
    for z in (-thickness * 0.5, thickness * 0.5):
        rings.append([
            vertex(origin + u * x + v * y + w * z) for x, y in pts
        ])

    rings_join(rings, mat, detail, False, cap=False, edge_metrics=True)

    bd = max(0.15, detail * 0.40) if bottom_detail is None else bottom_detail

    face(reversed(rings[0]), mat if bottom_mat is None else bottom_mat, bd)
    face(rings[1], mat if top_mat is None else top_mat, detail)


def lathe(center, profile, mat, detail=0.5, n=16, axis=Z,
          reference=None, scale=(1.0, 1.0), cyclic=False,
          caps=None, hard=None, phase=0.0, smooth=True):
    c = V(center)
    u, v, w = frame(axis, reference)
    rings = []

    angles = [(cos(TAU * i / n + phase), sin(TAU * i / n + phase))
              for i in range(n)]

    for axial, radius in profile:
        p = c + w * axial
        rings.append([
            vertex(p + u * (a * radius * scale[0]) +
                   v * (b * radius * scale[1]))
            for a, b in angles
        ])

    if hard is None:
        hard = []
        first = 0 if cyclic else 1
        last = len(profile) if cyclic else len(profile) - 1

        for i in range(first, last):
            p0 = profile[(i - 1) % len(profile)]
            p1 = profile[i]
            p2 = profile[(i + 1) % len(profile)]

            a = Vector((p1[0] - p0[0], p1[1] - p0[1]))
            b = Vector((p2[0] - p1[0], p2[1] - p1[1]))

            if a.length > 0.000001 and b.length > 0.000001:
                if a.normalized().dot(b.normalized()) < 0.60:
                    hard.append(i)

    rings_join(rings, mat, detail, smooth, cyclic=cyclic,
               cap=not cyclic, cap_materials=caps, hard=hard,
               axial_metrics=abs(w.z) > 0.97)


def cylinder(center, radius, length, mat, detail=0.5,
             n=12, axis=Z, reference=None, phase=0.0, smooth=True):
    lathe(center, [(-length * 0.5, radius), (length * 0.5, radius)],
          mat, detail, n, axis, reference, phase=phase, smooth=smooth)


def rod(a, b, radius, mat, detail=0.5, n=10):
    a, b = V(a), V(b)
    delta = b - a
    if delta.length > 0.0001:
        cylinder((a + b) * 0.5, radius, delta.length,
                 mat, detail, n, delta)


def tube(path, radius, mat, detail=0.5, n=8, closed=False, reference=None):
    points = [V(p) for p in path]
    count = len(points)
    rings = []
    last_u = None

    for i, p in enumerate(points):
        if i == 0 and not closed:
            tangent = (points[1] - points[0]).normalized()
        elif i == count - 1 and not closed:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            incoming = (p - points[(i - 1) % count]).normalized()
            outgoing = (points[(i + 1) % count] - p).normalized()
            tangent = (incoming + outgoing).normalized()

        ref = V(reference) if reference is not None else last_u
        u, v, w = frame(tangent, ref)

        if last_u is not None and u.dot(last_u) < 0.0:
            u, v = -u, -v

        last_u = u
        r = radius[i] if isinstance(radius, (tuple, list)) else radius

        rings.append([
            vertex(p + r * (u * cos(TAU * j / n) +
                            v * sin(TAU * j / n)))
            for j in range(n)
        ])

    rings_join(rings, mat, detail, True,
               cyclic=closed, cap=not closed)


def bolt(position, normal=Z, radius=0.018, mat=galv, detail=0.9,
         priority=1, height=None):
    if height is None:
        height = radius * 0.78
    fasteners.append((
        priority, V(position), V(normal).normalized(),
        radius, mat, detail, height
    ))


def bolt_circle(center, radius, count, size, mat=galv, detail=0.9,
                axis=Z, priority=1, phase=0.0):
    c = V(center)
    u, v, w = frame(axis)

    for i in range(count):
        a = TAU * i / count + phase
        bolt(c + radius * (cos(a) * u + sin(a) * v),
             w, size, mat, detail, priority)


def foot_plate(x, y, z, sx, sy, mat, detail=0.9, bolts=True):
    box((x, y, z + 0.021), (sx, sy, 0.050),
        mat, detail, cut=min(0.044, sx * 0.09, sy * 0.09))

    if bolts:
        for dx in (-sx * 0.36, sx * 0.36):
            for dy in (-sy * 0.36, sy * 0.36):
                bolt((x + dx, y + dy, z + 0.046), Z,
                     0.016, galv, detail, 1)


def capsule_outline(half_straight, radius, ends):
    points = []

    for i in range(ends + 1):
        a = -PI * 0.5 + PI * i / ends
        points.append((half_straight + radius * cos(a), radius * sin(a)))

    for i in range(ends + 1):
        a = PI * 0.5 + PI * i / ends
        points.append((-half_straight + radius * cos(a), radius * sin(a)))

    return points


def capsule_ring(center, basis, straight, profile, mat, detail, ends=5):
    c = V(center)
    u, v, w = basis
    rings = []

    for axial, radius in profile:
        outline = capsule_outline(straight, radius, ends)
        rings.append([
            vertex(c + u * x + v * y + w * axial)
            for x, y in outline
        ])

    rings_join(rings, mat, detail, True, cyclic=True,
               cap=False, hard=(0, len(rings) // 2))


# ===========================================================================
# Foredeck plating, coaming, access openings and lower companionway
# ===========================================================================

def build_structure():
    stations = [
        (-26.450, 4.450),
        (-27.550, 4.338),
        (-28.880, 4.135),
        (-30.075, 3.855),
        (-30.830, 3.520),
        (-31.570, 3.075),
        (-32.290, 2.490),
        (-32.940, 1.790),
        (-33.490, 1.015),
        (-33.840, 0.430),
        (-33.970, 0.130)
    ]

    outline = [(-width, y) for y, width in stations]
    outline += [(width, y) for y, width in reversed(stations)]

    # There is exactly one horizontal walking plate. Its entire upper face
    # is at the surveyed height, without overlays or raised seam geometry.
    plate_thickness = 0.090

    prism((0.0, 0.0, DECK - plate_thickness * 0.5),
          outline, plate_thickness, steel_paint, 1.0,
          top_mat=deck_mat, bottom_mat=bulkhead_mat, bottom_detail=0.22)

    box((0.0, -30.010, 1.150), (7.710, 0.130, 2.310),
        bulkhead_mat, 0.65)

    # The tops of these walls terminate inside the walking plate.
    # Their outer faces retain the original ship interfaces.
    for x in (-3.340, 3.340):
        box((x, -26.500, 1.165), (2.220, 0.100, 2.330),
            bulkhead_mat, 1.0)

    box((0.0, -26.500, 1.165), (1.940, 0.100, 2.330),
        bulkhead_mat, 1.0)

    for x in (0.950, 2.250):
        box((x, -28.110, 1.140), (0.100, 3.080, 2.310),
            bulkhead_mat, 0.82)

    box((0.0, -28.280, 1.160), (0.110, 3.490, 2.310),
        bulkhead_mat, 0.76)

    # A continuous folded steel deck-edge coaming is fitted against the
    # transverse deck edge. Its return is below the tread datum.
    coaming_section = [
        (-26.482, 2.288),
        (-26.447, 2.274),
        (-26.428, 2.281),
        (-26.423, 2.303),
        (-26.423, 2.363),
        (-26.431, 2.376),
        (-26.452, 2.379),
        (-26.474, 2.365)
    ]

    prism((0.0, 0.0, 0.0), coaming_section, 8.890,
          coaming_mat, 1.0, basis=(Y, Z, X))

    # Closed end returns give the painted edge depth when viewed from abeam.
    for s in (-1, 1):
        box((s * 4.434, -26.472, 2.326),
            (0.030, 0.095, 0.099), coaming_mat, 0.8,
            cut=0.006)

    for s in (-1, 1):
        cx = s * 1.600

        for x in (s * 0.980, s * 2.220):
            box((x, -26.500, 1.150), (0.090, 0.170, 2.300),
                steel_paint, 1.0)

            box((x, -26.500, 1.100),
                (0.030 if abs(x) < 1.5 else 0.020, 0.200, 0.860),
                galv, 1.0)

            for z in (0.220, 0.690, 1.540, 2.080):
                bolt((x, -26.414, z), Y, 0.012, galv, 1.0, 3)

        box((cx, -26.500, 2.280), (1.260, 0.180, 0.110),
            steel_paint, 0.8)

        box((cx, -26.500, 0.030), (1.180, 0.200, 0.060),
            galv, 1.0)

        box((cx, -26.360, 2.240), (1.400, 0.030, 0.270),
            white_paint, 0.9)

        box((cx, -26.310, 2.410), (0.710, 0.210, 0.080),
            white_paint, 0.8, cut=0.022, bevel=0.006)

        # The folded rain shield is tied back to the header.
        for dx in (-0.330, 0.330):
            box((cx + dx, -26.391, 2.352),
                (0.033, 0.179, 0.120), steel_paint, 0.7)

            bolt((cx + dx, -26.345, 2.312),
                 Y, 0.012, galv, 0.9, 2)

        # Closed overhead service housings, retaining the surveyed clearance.
        box((cx, -27.870, 2.210), (0.180, 1.140, 0.070),
            galv, 0.3, cut=0.022)

        box((cx, -27.870, 2.160), (0.130, 1.070, 0.030),
            cream, 0.3, cut=0.014)

        for yy in (-28.320, -27.420):
            box((cx, yy, 2.269), (0.095, 0.075, 0.068),
                steel_paint, 0.22)
            box((cx, yy, 2.165), (0.155, 0.025, 0.045),
                galv, 0.3)

    for x in (-3.790, 3.790):
        box((x, -29.915, 1.150), (0.095, 0.075, 2.290),
            steel_paint, 0.34)

    for x in (-3.360, -0.900, 0.460, 2.720):
        box((x, -28.250, 2.273), (0.075, 3.310, 0.058),
            white_paint, 0.25)

    # Lower-deck stair treads and nosings retain every supplied centre.
    step_y = [
        -29.50, -29.32, -29.13, -28.95, -28.77, -28.58,
        -28.40, -28.22, -28.04, -27.85, -27.67, -27.49,
        -27.30, -27.12
    ]

    step_z = [
        -2.71, -2.52, -2.33, -2.13, -1.94, -1.75,
        -1.56, -1.38, -1.19, -0.99, -0.80, -0.61,
        -0.42, -0.24
    ]

    nose_y = [
        -29.41, -29.22, -29.04, -28.86, -28.67, -28.49,
        -28.31, -28.13, -27.94, -27.76, -27.58, -27.39,
        -27.21, -27.03
    ]

    nose_z = [
        -2.66, -2.47, -2.28, -2.09, -1.90, -1.71,
        -1.52, -1.33, -1.14, -0.95, -0.75, -0.57,
        -0.38, -0.19
    ]

    for y, z, ny, nz in zip(step_y, step_z, nose_y, nose_z):
        box((1.600, y, z), (1.190, 0.210, 0.090),
            steel_paint, 1.0, top_mat=deck_mat)

        box((1.600, ny, nz), (1.160, 0.030, 0.030),
            bright, 1.0)

    for x in (1.025, 2.175):
        beam((x, -29.655, -2.855), (x, -26.958, -0.055),
             0.065, 0.160, steel_paint, 0.8, X)

    for x in (0.950, 2.250):
        for y, z in ((-29.630, -2.390),
                     (-28.300, -0.960),
                     (-26.960, 0.460)):
            cylinder((x, y, z), 0.030, 0.930,
                     galv, 1.0, 8)

        rod((x, -29.660, -1.950), (x, -26.940, 0.950),
            0.035, bright, 1.0, qpick((7, 8, 9, 10, 10, 12)))

        for y, z in ((-29.630, -2.790),
                     (-28.300, -1.370),
                     (-26.960, 0.045)):
            box((x, y, z), (0.120, 0.090, 0.089),
                steel_paint, 0.7)


# ===========================================================================
# Shelving, moulded stores tubs and fixed hose coils
# ===========================================================================

def build_stores():
    shelf_x = (-0.480, -2.950)
    rows = (-27.350, -28.290, -29.250)
    levels = ((0.530, 0.330, 0.770, 0.670),
              (1.420, 1.220, 1.660, 1.550))

    for x in shelf_x:
        for z in (0.240, 1.130, 1.920):
            box((x, -28.280, z), (0.760, 3.070, 0.090),
                shelf_mat, 0.5)

        post_x = -0.470 if x > -1.0 else x

        for y in (-26.820, -28.840, -29.830):
            cylinder((post_x, y, 1.0), 0.035, 2.0,
                     shelf_mat, 0.55, 8)

        for y in rows:
            sy = 0.790 if y == -27.350 else 0.800

            for z, base_z, rim_z, handle_z in levels:
                # The bottom flange overlaps its shelf, closing the old gap.
                box((x, y, base_z - 0.009), (0.610, sy, 0.080),
                    shelf_mat, 0.5)

                sections = [
                    (z - 0.235, 0.256, sy * 0.425, 0.091),
                    (z - 0.177, 0.276, sy * 0.453, 0.101),
                    (z + 0.218, 0.302, sy * 0.497, 0.100),
                    (z + 0.232, 0.276, sy * 0.464, 0.085),
                    (z - 0.172, 0.238, sy * 0.404, 0.079)
                ]

                rings = []

                for zz, hx, hy, cut in sections:
                    rings.append([
                        vertex((x + dx, y + dy, zz))
                        for dx, dy in rectangle(hx, hy, cut)
                    ])

                rings_join(rings, [tote_mat, tote_mat, shelf_mat, tote_mat],
                           [0.35, 0.60, 0.65, 0.35],
                           False, cap=True, cap_materials=(tote_mat, tote_mat))

                for side in (-1, 1):
                    yy = y + side * sy * 0.5

                    box((x, yy, rim_z), (0.670, 0.060, 0.060),
                        shelf_mat, 0.65)

                    box((x + side * 0.305, y, rim_z),
                        (0.060, sy, 0.060), shelf_mat, 0.65)

                    box((post_x, yy + side * 0.006, handle_z),
                        (0.290, 0.048, 0.060), galv, 0.7)

                    for dx in (-0.120, 0.120):
                        bolt((post_x + dx, yy + side * 0.030, handle_z),
                             Y * side, 0.010, iron, 0.6, 4)

    for i, x in enumerate((-1.0, -1.68, -2.36)):
        cy = -29.850 + (0.029 if i % 2 else -0.029)
        center = V((x, cy, 1.210))

        profile = [
            (-0.024, 0.374),
            (-0.006, 0.380),
            (0.021, 0.357),
            (0.003, 0.342),
            (0.024, 0.328),
            (0.003, 0.314),
            (0.024, 0.300),
            (0.003, 0.286),
            (0.024, 0.272),
            (0.003, 0.258),
            (0.022, 0.245),
            (0.007, 0.232),
            (-0.022, 0.232)
        ]

        if quality == 0:
            profile = [profile[k] for k in (0, 1, 2, 3, 4, 5, 6, 8, 10, 11, 12)]

        lathe(center, profile, rubber, 0.55,
              qpick((12, 14, 16, 18, 20, 22)),
              Y, X, cyclic=True, hard=(0, 1, len(profile) - 1))

        # Back straps reach the bulkhead and capture each coil.
        box((x, -29.893, 1.470), (0.100, 0.139, 0.320),
            steel_paint, 0.55)

        box((x, cy + 0.027, 1.525), (0.052, 0.025, 0.205),
            shelf_mat, 0.65)

        box((x, cy - 0.016, 1.620), (0.055, 0.113, 0.037),
            shelf_mat, 0.55)

        bolt((x, cy + 0.040, 1.575), Y, 0.014, galv, 0.6, 2)


# ===========================================================================
# Exterior ladder and polished handholds
# ===========================================================================

def build_deck_ladder():
    # Preserve the existing upper-flight tread centres, pitch and landing.
    count = 9
    y0 = -25.600
    y1 = -26.375
    rise = DECK / count

    for i in range(count):
        f = i / (count - 1)
        y = y0 + (y1 - y0) * f
        top = rise * (i + 1)

        box((3.0, y, top - 0.031), (0.761, 0.163, 0.062),
            steel_paint, 1.0, top_mat=deck_mat)

        box((3.0, y + 0.067, top + 0.001),
            (0.717, 0.030, 0.020), bright, 1.0)

        for s in (-1, 1):
            bolt((3.0 + s * 0.345, y, top),
                 Z, 0.011, galv, 1.0, 3)

    for x in (2.580, 3.420):
        beam((x, -25.506, 0.018), (x, -26.433, 2.356),
             0.084, 0.125, steel_paint, 1.0, X)

        box((x, -25.555, 0.026), (0.145, 0.240, 0.052),
            steel_paint, 1.0, cut=0.018)

        bolt((x, -25.477, 0.052), Z, 0.018, galv, 1.0, 0)

        for y, z in ((-25.594, 0.244),
                     (-25.985, 1.292),
                     (-26.350, 2.242)):
            box((x, y, z), (0.103, 0.109, 0.088),
                steel_paint, 0.9)

        # One continuous bent rail replaces overlapping pipe sections.
        rail_path = [
            (x, -25.613, 0.262),
            (x, -25.535, 0.664),
            (x, -25.535, 0.895),
            (x, -25.549, 0.974),
            (x, -25.574, 1.030),
            (x, -26.015, 3.020),
            (x, -26.036, 3.079),
            (x, -26.068, 3.122),
            (x, -26.115, 3.150),
            (x, -26.823, 3.150),
            (x, -26.860, 3.140),
            (x, -26.889, 3.114),
            (x, -26.900, 3.078),
            (x, -26.900, 2.375)
        ]

        rail_radii = [
            0.036, 0.036, 0.040, 0.041, 0.041,
            0.041, 0.041, 0.041, 0.041, 0.041,
            0.042, 0.043, 0.045, 0.045
        ]

        tube(rail_path, rail_radii, bright, 1.0,
             qpick((7, 8, 8, 9, 10, 12)), reference=X)

        # Welded intermediate post reaches both the inclined handrail
        # and the structural stair stringer.
        rod((x, -25.818, 2.131), (x, -26.027, 1.318),
            0.030, galv, 1.0, 8)

        foot_plate(x, -26.900, DECK, 0.165, 0.180,
                   steel_paint, 1.0, False)

        for dy in (-0.056, 0.056):
            bolt((x, -26.900 + dy, 2.426), Z,
                 0.014, galv, 1.0, 0)


# ===========================================================================
# Formed bow breakwater, rolled gunwale and closed mooring fairleads
# ===========================================================================

def build_breakwater():
    half = [
        (3.775, -30.060, 2.720),
        (3.443, -30.805, 2.890),
        (3.001, -31.530, 3.015),
        (2.420, -32.245, 3.105),
        (1.733, -32.881, 3.174),
        (0.972, -33.422, 3.210),
        (0.392, -33.754, 3.230),
        (0.117, -33.872, 3.235)
    ]

    points = [V((-x, y, z)) for x, y, z in half]
    points += [V((x, y, z)) for x, y, z in reversed(half)]

    inward_vectors = []
    bottom_out = []
    bottom_in = []
    top_out = []
    top_in = []
    cap_path = []

    for i, p in enumerate(points):
        p0 = points[max(0, i - 1)]
        p1 = points[min(len(points) - 1, i + 1)]

        t = V((p1.x - p0.x, p1.y - p0.y, 0.0)).normalized()
        inward = Z.cross(t).normalized()

        inward_vectors.append(inward)

        b = V((p.x, p.y, DECK - 0.009))
        top = p + inward * 0.072

        bottom_out.append(vertex(b))
        bottom_in.append(vertex(b + inward * 0.033))
        top_out.append(vertex(top))
        top_in.append(vertex(top + inward * 0.033))
        cap_path.append(top + inward * 0.0165)

    for i in range(len(points) - 1):
        j = i + 1

        outside = (bottom_out[i], bottom_out[j], top_out[j], top_out[i])
        inside = (bottom_in[j], bottom_in[i], top_in[i], top_in[j])

        face(outside, dark_paint, 0.5, False, quad_metrics(outside))
        face(inside, white_paint, 0.85, False, quad_metrics(inside))

        face((top_out[i], top_out[j], top_in[j], top_in[i]),
             steel_paint, 0.8)

        face((bottom_in[i], bottom_in[j], bottom_out[j], bottom_out[i]),
             steel_paint, 0.2)

    face((bottom_out[0], top_out[0], top_in[0], bottom_in[0]),
         steel_paint, 0.7)

    face((bottom_in[-1], top_in[-1], top_out[-1], bottom_out[-1]),
         steel_paint, 0.7)

    tube(cap_path, 0.035, galv, 0.9,
         qpick((6, 7, 8, 9, 10, 10)), reference=Z)

    for i in (0, 2, 4, 6, 9, 11, 13, 15):
        p = points[i]
        inward = inward_vectors[i]
        t = inward.cross(Z).normalized()

        root = V((p.x, p.y, DECK)) + inward * 0.024
        h = p.z - DECK

        polygon = [
            (0.000, -0.006),
            (0.236, -0.006),
            (0.219, 0.061),
            (0.104, h * 0.76),
            (0.068, h - 0.035)
        ]

        prism(root, polygon, 0.031, steel_paint, 0.75,
              basis=(inward, Z, t))

        beam(root + inward * 0.211 + Z * 0.039,
             root + inward * 0.075 + Z * (h - 0.041),
             0.050, 0.035, white_paint, 0.7, t)

    for idx in (1, 4, 10, 13):
        a = cap_path[idx]
        b = cap_path[idx + 1]

        tangent = (b - a).normalized()
        horizontal = V((tangent.x, tangent.y, 0.0)).normalized()
        out = horizontal.cross(Z).normalized()
        up = out.cross(tangent).normalized()

        c = (a + b) * 0.5 + up * 0.126

        profile = [
            (-0.083, 0.112),
            (-0.067, 0.139),
            (0.063, 0.139),
            (0.085, 0.114),
            (0.081, 0.089),
            (0.053, 0.075),
            (-0.054, 0.075),
            (-0.082, 0.089)
        ]

        capsule_ring(c, (tangent, up, out), 0.119, profile,
                     [buff_dark, buff, buff, galv,
                      bright, bright, bright, galv],
                     0.9, qpick((3, 3, 4, 4, 5, 6)))

        box(c - up * 0.131, (0.480, 0.150, 0.058),
            buff_dark, 0.85, cut=0.035,
            basis=(tangent, -out, up))

        for s in (-1, 1):
            bolt(c + tangent * (s * 0.192) - up * 0.102,
                 up, 0.016, galv, 0.9, 2)


# ===========================================================================
# Mooring bitts, weather hatch and stowage locker
# ===========================================================================

def build_bitts():
    n = qpick((12, 14, 16, 18, 20, 24))

    for x in (-1.400, 1.400):
        for y in (-30.450, -32.310):
            foot_plate(x, y, 2.376, 0.500, 0.480, dark_paint, 1.0)

            profile = [
                (2.392, 0.184),
                (2.425, 0.184),
                (2.453, 0.165),
                (2.832, 0.165),
                (2.862, 0.177),
                (2.866, 0.205),
                (2.879, 0.210),
                (2.905, 0.210),
                (2.915, 0.198)
            ]

            lathe((x, y, 0.0), profile,
                  [dark_paint, dark_paint, iron, iron,
                   iron, galv, iron, galv],
                  1.0, n, caps=(dark_paint, iron))

            for side in (-1, 1):
                prism((x, y, 2.403),
                      [(0.110, 0.0), (0.227, 0.0),
                       (0.219, 0.040), (0.150, 0.155)],
                      0.038, dark_paint, 0.8,
                      basis=(Y * side, Z, X * side))


def build_hatch():
    x, y = 0.040, -32.100

    box((x, y, 2.426), (1.330, 1.130, 0.108),
        steel_paint, 1.0, cut=0.124)

    box((x, y, 2.505), (1.247, 1.047, 0.161),
        steel_paint, 1.0, cut=0.104)

    box((x, y, 2.588), (1.286, 1.086, 0.029),
        rubber, 1.0, cut=0.117)

    box((x, y, 2.622), (1.343, 1.137, 0.066),
        white_paint, 1.0, cut=0.135, bevel=0.012,
        top_mat=deck_mat)

    for dx in (-0.377, 0.377):
        box((x + dx, y + 0.546, 2.572), (0.205, 0.188, 0.055),
            steel_paint, 0.9, cut=0.024)

        cylinder((x + dx, y + 0.571, 2.626),
                 0.041, 0.245, galv, 1.0, 10, X)

        for side in (-1, 1):
            cylinder((x + dx + side * 0.111, y + 0.571, 2.626),
                     0.046, 0.033, iron, 1.0, 8, X)

        box((x + dx, y + 0.445, 2.654), (0.124, 0.239, 0.026),
            galv, 1.0, cut=0.019)

        for dy in (0.384, 0.466):
            bolt((x + dx, y + dy, 2.667), Z,
                 0.013, iron, 1.0, 0)

    dogs = [
        (-0.625, -0.285, 0.0),
        (-0.625, 0.238, 0.0),
        (0.625, -0.285, PI),
        (0.625, 0.238, PI),
        (-0.305, -0.529, PI * 0.5),
        (0.305, -0.529, PI * 0.5)
    ]

    for dx, dy, angle in dogs:
        p = V((x + dx, y + dy, 2.654))
        direction = V((cos(angle), sin(angle), 0.0))
        across = Z.cross(direction)

        cylinder(p + Z * 0.006, 0.044, 0.045, iron, 1.0, 10)

        box(p + direction * 0.046 + Z * 0.027,
            (0.168, 0.055, 0.033), galv, 1.0,
            cut=0.014, basis=(direction, across, Z))

        cylinder(p + Z * 0.057, 0.026, 0.032,
                 bright, 1.0, 6, smooth=False)

        bolt(p + direction * 0.102 + Z * 0.044,
             Z, 0.012, iron, 1.0, 2)

    for dx in (-0.112, 0.112):
        box((x + dx, y - 0.141, 2.662),
            (0.047, 0.078, 0.035), galv, 1.0, cut=0.009)

    tube([
        (x - 0.112, y - 0.140, 2.674),
        (x - 0.112, y - 0.228, 2.685),
        (x - 0.089, y - 0.247, 2.688),
        (x + 0.089, y - 0.247, 2.688),
        (x + 0.112, y - 0.228, 2.685),
        (x + 0.112, y - 0.140, 2.674)
    ], 0.014, bright, 1.0, 7, reference=Z)


def build_locker():
    x, y = 2.920, -29.730

    for dx in (-0.400, 0.400):
        for dy in (-0.235, 0.235):
            box((x + dx, y + dy, 2.446), (0.085, 0.105, 0.144),
                steel_paint, 0.7)

            box((x + dx, y + dy, 2.395), (0.150, 0.130, 0.036),
                steel_paint, 0.8)

            bolt((x + dx, y + dy + 0.039, 2.413),
                 Z, 0.013, galv, 0.9, 2)

    box((x, y, 2.785), (1.015, 0.630, 0.625),
        white_paint, 1.0, cut=0.045, bevel=0.014)

    box((x, y, 3.103), (1.038, 0.652, 0.034),
        rubber, 0.9, cut=0.044)

    box((x, y, 3.146), (1.091, 0.707, 0.073),
        white_paint, 1.0, cut=0.054, bevel=0.012,
        top_mat=steel_paint)

    for dx in (-0.320, 0.320):
        cylinder((x + dx, y - 0.331, 3.103),
                 0.030, 0.154, galv, 0.9, 8, X)

        box((x + dx, y - 0.316, 3.045), (0.090, 0.034, 0.148),
            galv, 0.9, cut=0.012)

        box((x + dx, y + 0.324, 3.049), (0.091, 0.025, 0.176),
            galv, 1.0, cut=0.012)

        box((x + dx, y + 0.350, 3.031), (0.057, 0.036, 0.105),
            iron, 1.0, cut=0.012)

        cylinder((x + dx, y + 0.365, 3.072),
                 0.020, 0.097, bright, 1.0, 8, X)

        for dz in (-0.062, 0.062):
            bolt((x + dx, y + 0.337, 3.049 + dz),
                 Y, 0.010, bright, 1.0, 1)

    # The broad enamel faces remain clear for game-applied decals.
    for dx in (-0.491, 0.491):
        box((x + dx, y, 2.527), (0.043, 0.651, 0.055),
            steel_paint, 0.85)


# ===========================================================================
# Ventilator cowls with continuously curved throats and recessed screens
# ===========================================================================

def build_vents():
    n = qpick((12, 14, 16, 18, 20, 24))
    bend_segments = qpick((4, 5, 6, 6, 7, 8))

    for s in (-1, 1):
        x = s * 3.924
        y = -27.115

        cylinder((x, y, 2.408), 0.218, 0.064,
                 steel_paint, 0.85, n)

        bolt_circle((x, y, 2.440), 0.179, 6, 0.015,
                    galv, 0.9, priority=1, phase=0.28)

        lathe((x, y, 0.0),
              [(2.430, 0.148), (2.470, 0.149),
               (2.490, 0.123), (3.035, 0.123),
               (3.052, 0.144), (3.100, 0.144)],
              [white_paint, white_paint, white_paint, galv, galv],
              0.85, n)

        # The bend centreline has a larger radius than the cowl throat.
        # This keeps the inner surface of the elbow free of folded faces.
        bend_radius = 0.231
        bend_start = 3.126

        sections = [
            (0.000, 3.081, 0.0, 0.134),
            (0.000, bend_start, 0.0, 0.138)
        ]

        for k in range(1, bend_segments + 1):
            f = k / bend_segments
            a = f * PI * 0.5

            dy = bend_radius * (1.0 - cos(a))
            zz = bend_start + bend_radius * sin(a)
            r = 0.138 + 0.071 * (f * f * (3.0 - 2.0 * f))

            sections.append((dy, zz, a, r))

        sections += [
            (0.310, 3.357, PI * 0.5, 0.224),
            (0.326, 3.357, PI * 0.5, 0.222),
            (0.335, 3.357, PI * 0.5, 0.210),
            (0.334, 3.357, PI * 0.5, 0.190),
            (0.304, 3.357, PI * 0.5, 0.182),
            (0.223, 3.357, PI * 0.5, 0.160)
        ]

        rings = []

        for dy, zz, a, radius in sections:
            u = X
            v = Y * cos(a) - Z * sin(a)
            c = V((x, y + dy, zz))

            rings.append([
                vertex(c + radius * (
                    u * cos(TAU * j / n) + v * sin(TAU * j / n)))
                for j in range(n)
            ])

        count = len(sections) - 1
        mats = [white_paint] * count
        mats[-5:] = [white_paint, galv, galv, iron, shadow]

        rings_join(rings, mats, 0.85, True, cap=True,
                   cap_materials=(white_paint, shadow),
                   hard=(len(sections) - 5,
                         len(sections) - 3,
                         len(sections) - 2))

        for dx in (-0.084, 0.0, 0.084):
            h = sqrt(0.184 ** 2 - dx ** 2)
            rod((x + dx, y + 0.308, 3.357 - h - 0.004),
                (x + dx, y + 0.308, 3.357 + h + 0.004),
                0.009, galv, 0.65, 6)


# ===========================================================================
# Twin windlass, chain pockets, stoppers and hawse fittings
# ===========================================================================

def build_windlass():
    n = qpick((12, 14, 16, 18, 20, 24))

    box((-1.000, -28.190, 2.570), (1.660, 1.220, 0.370),
        buff, 1.0, cut=0.087, bevel=0.018)

    # Flush inspection cover with face-oriented chamfers.
    box((-1.000, -27.573, 2.580), (0.624, 0.235, 0.023),
        buff_dark, 1.0, cut=0.034, basis=(X, Z, -Y))

    box((-1.000, -27.557, 2.580), (0.527, 0.174, 0.018),
        buff, 1.0, cut=0.022, basis=(X, Z, -Y))

    for dx in (-0.277, 0.277):
        for dz in (-0.078, 0.078):
            bolt((-1.000 + dx, -27.561, 2.580 + dz),
                 Y, 0.014, galv, 1.0, 0)

    for x in (-1.710, -1.000, -0.290):
        for y in (-28.694, -27.686):
            bolt((x, y, 2.755), Z, 0.022, iron, 1.0, 0)

    for s, x in ((-1, -1.580), (1, -0.480)):
        y = -28.190

        # The two chain flanges leave clearance for the alternating links.
        base_profile = [
            (2.739, 0.292),
            (2.750, 0.315),
            (2.773, 0.320),
            (2.783, 0.314),
            (2.786, 0.274),
            (2.788, 0.215),
            (2.895, 0.215),
            (2.899, 0.271),
            (2.903, 0.298),
            (2.916, 0.298),
            (2.924, 0.255)
        ]

        lathe((x, y, 0.0), base_profile,
              [buff_dark, buff, iron, iron, bright,
               chain_mat, bright, iron, iron, buff_dark],
              1.0, n, caps=(buff_dark, buff_dark))

        for i in range(10):
            angle = TAU * i / 10.0 + (0.13 if s > 0 else 0.0)
            radial = V((cos(angle), sin(angle), 0.0))
            tangent = Z.cross(radial)

            c = V((x, y, 2.842)) + radial * 0.227

            box(c, (0.043, 0.050, 0.068),
                iron, 1.0, basis=(radial, tangent, Z))

        drum_profile = [
            (2.914, 0.254),
            (2.933, 0.255),
            (2.961, 0.237),
            (3.017, 0.225),
            (3.111, 0.228),
            (3.162, 0.245),
            (3.190, 0.255),
            (3.193, 0.305),
            (3.201, 0.320),
            (3.238, 0.320),
            (3.250, 0.303),
            (3.252, 0.310),
            (3.264, 0.320),
            (3.294, 0.320),
            (3.310, 0.300)
        ]

        lathe((x, y, 0.0), drum_profile,
              [buff_dark, iron, iron, bright, iron,
               iron, buff_dark, buff, buff, buff_dark,
               iron, buff, buff, buff],
              1.0, n, caps=(iron, buff))

        cylinder((x, y, 3.313), 0.142, 0.028, iron, 1.0, n)

        cylinder((x, y, 3.329), 0.104, 0.023,
                 buff_dark, 1.0, 10)

        cylinder((x, y, 3.349), 0.053, 0.028,
                 bright, 1.0, 6, smooth=False)

        bolt_circle((x, y, 3.310), 0.241, 8, 0.017,
                    galv, 1.0, priority=0, phase=0.21)

        bolt_circle((x, y, 3.341), 0.078, 4, 0.012,
                    bright, 1.0, priority=2, phase=0.39)

        in_x = x - s * 0.272

        lathe((in_x, -28.563, 0.0),
              [(2.746, 0.137), (2.767, 0.137),
               (2.785, 0.122), (2.785, 0.088),
               (2.770, 0.076), (2.751, 0.076)],
              [buff_dark, iron, galv, iron, shadow],
              1.0, qpick((10, 12, 12, 14, 16, 18)),
              caps=(buff_dark, shadow))

    for x in (-1.715, -0.285):
        for y in (-28.790, -27.590):
            box((x, y, 2.501), (0.105, 0.051, 0.217),
                buff_dark, 0.9)

            normal = Y if y > -28.190 else -Y
            bolt((x, y + normal.y * 0.026, 2.525),
                 normal, 0.018, galv, 1.0, 1)


def chain_link(center, direction, across):
    tangent = V(direction).normalized()
    b = V(across).normalized()
    b = (b - tangent * tangent.dot(b)).normalized()
    normal = tangent.cross(b).normalized()

    ends = qpick((3, 3, 3, 4, 4, 5))
    cross_segments = qpick((4, 5, 5, 5, 6, 6))

    outline = capsule_outline(0.0405, 0.0405, ends)

    points = [
        V(center) + tangent * u + b * v for u, v in outline
    ]

    tube(points, 0.0155, chain_mat, 1.0,
         cross_segments, closed=True, reference=normal)


def build_chain(s, drum_x):
    cy = -28.190
    r = 0.272
    entry = 0.360
    turn = PI * r
    straight = 2.065
    descent = 0.785

    total = entry + turn + straight + descent
    count = int(round(total / 0.130)) + 1
    pitch = total / (count - 1)

    def path(distance):
        if distance < entry:
            f = distance / entry
            return V((
                drum_x - s * r,
                cy - entry + distance,
                2.842 - 0.114 * max(0.0, 1.0 - f * 2.2) ** 2
            ))

        distance -= entry

        if distance < turn:
            angle = distance / r
            return V((
                drum_x - s * r * cos(angle),
                cy + r * sin(angle),
                2.842
            ))

        distance -= turn

        if distance < straight:
            return V((drum_x + s * r, cy - distance, 2.842))

        f = min(1.4, max(0.0, (distance - straight) / descent))

        return V((
            drum_x + s * r,
            cy - straight - 0.647 * f,
            2.842 - 0.436 * f ** 1.56
        ))

    for i in range(count):
        d = i * pitch
        p = path(d)
        tangent = (path(d + 0.006) - path(d - 0.006)).normalized()

        lateral = Z.cross(tangent)
        if lateral.length_squared < 0.0001:
            lateral = X.copy()
        lateral.normalize()

        across = lateral if i % 2 == 0 else tangent.cross(lateral)
        chain_link(p, tangent, across)

    x = drum_x + s * r
    y = -30.910

    lathe((x, y, 0.0),
          [(2.374, 0.195), (2.409, 0.200),
           (2.445, 0.180), (2.467, 0.147),
           (2.460, 0.124), (2.424, 0.108),
           (2.387, 0.105)],
          [buff_dark, buff_dark, iron, bright, iron, shadow],
          1.0, qpick((12, 14, 16, 18, 20, 22)),
          scale=(1.0, 1.38), caps=(steel_paint, shadow))

    for dx in (-0.145, 0.145):
        for dy in (-0.110, 0.110):
            bolt((x + dx, y + dy, 2.424),
                 Z, 0.014, galv, 1.0, 2)


def build_stopper(x):
    y = -29.500

    foot_plate(x, y, DECK, 0.432, 0.615, buff_dark, 1.0)

    box((x, y, 2.512), (0.327, 0.496, 0.182),
        buff, 1.0, cut=0.044)

    for side in (-1, 1):
        xx = x + side * 0.122

        outline = [
            (-0.255, 2.547),
            (0.255, 2.547),
            (0.216, 2.756),
            (0.145, 2.879),
            (0.048, 2.922),
            (-0.036, 2.892),
            (-0.196, 2.724)
        ]

        prism((xx, y, 0.0), outline, 0.058,
              buff, 1.0, basis=(Y, Z, X))

        for dy in (-0.154, 0.138):
            bolt((xx + side * 0.030, y + dy, 2.663),
                 X * side, 0.021, galv, 1.0, 1)

    cylinder((x, y + 0.093, 2.854),
             0.039, 0.388, bright, 1.0, 10, X)

    for side in (-1, 1):
        cylinder((x + side * 0.188, y + 0.093, 2.854),
                 0.055, 0.034, iron, 1.0, 8, X)

        bolt((x + side * 0.205, y + 0.093, 2.854),
             X * side, 0.027, bright, 1.0, 0)

    beam((x, y + 0.097, 2.886), (x, y - 0.125, 2.921),
         0.143, 0.062, iron, 1.0, X)

    box((x, y - 0.131, 2.883), (0.134, 0.059, 0.103),
        iron, 1.0, cut=0.013)

    rod((x + 0.167, y + 0.089, 2.861),
        (x + 0.195, y - 0.152, 3.007),
        0.019, galv, 1.0, 8)

    rod((x + 0.195, y - 0.152, 3.007),
        (x + 0.195, y - 0.248, 3.060),
        0.026, buff, 1.0, 8)

    cylinder((x, y - 0.179, 2.735),
             0.050, 0.202, iron, 0.9, 10, X)

    cylinder((x, y - 0.179, 2.735),
             0.021, 0.340, bright, 0.95, 8, X)


# ===========================================================================
# Ribbed glass-fibre liferaft containers, saddles, webbing and release gear
# ===========================================================================

def raft_strap(center, axial):
    c = V(center) + Y * axial

    count = qpick((11, 13, 15, 16, 18, 20))
    angles = [-0.30 + (PI + 0.60) * i / (count - 1)
              for i in range(count)]

    rings = []

    for a in angles:
        radial = X * cos(a) + Z * sin(a)
        local_u = -Y
        local_v = radial

        # The inner webbing face seats against the barrel between the ribs.
        p = c + radial * 0.304

        corners = [
            (-0.024, -0.0055),
            (0.024, -0.0055),
            (0.024, 0.0055),
            (-0.024, 0.0055)
        ]

        rings.append([
            vertex(p + local_u * u + local_v * v) for u, v in corners
        ])

    rings_join(rings, strap_mat, 1.0, False, cap=True)

    for side in (-1, 1):
        p = c + X * (side * 0.290) - Z * 0.090
        q = c + X * (side * 0.341) - Z * 0.180

        beam(p, q, 0.047, 0.014, strap_mat, 1.0, Y)

        box(q, (0.061, 0.074, 0.046),
            galv, 1.0, cut=0.010)

        bolt(q + X * (side * 0.031),
             X * side, 0.013, bright, 1.0, 1)


def build_raft(s):
    x = s * 3.205
    y = -28.305
    z = 2.974
    center = V((x, y, z))

    n = qpick((14, 16, 18, 20, 22, 24))
    tube_n = qpick((6, 7, 8, 8, 9, 10))

    left = [
        (-0.600, 0.177),
        (-0.595, 0.226),
        (-0.575, 0.263),
        (-0.548, 0.286),
        (-0.520, 0.297),
        (-0.469, 0.300),
        (-0.459, 0.308),
        (-0.445, 0.312),
        (-0.424, 0.312),
        (-0.412, 0.300),
        (-0.225, 0.300),
        (-0.213, 0.309),
        (-0.192, 0.312),
        (-0.172, 0.309),
        (-0.162, 0.300),
        (-0.045, 0.300),
        (-0.035, 0.307),
        (-0.026, 0.315)
    ]

    if quality == 0:
        left = [left[i] for i in (
            0, 1, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 15, 17
        )]
    elif quality == 1:
        left = [left[i] for i in (
            0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 15, 16, 17
        )]

    right = [(-a, r) for a, r in reversed(left)]
    profile = left + [(-0.011, 0.315), (0.011, 0.315)] + right

    barrel_mats = []

    for i in range(len(profile) - 1):
        mid = (profile[i][0] + profile[i + 1][0]) * 0.5

        if abs(mid) < 0.0111:
            barrel_mats.append(rubber)
        elif abs(mid) < 0.027:
            barrel_mats.append(cream)
        else:
            barrel_mats.append(grp)

    lathe(center, profile, barrel_mats, 1.0, n, Y, X,
          caps=(grp, grp))

    # Rolled end mouldings surround two unobstructed flat end fields.
    for end in (-1, 1):
        axis = Y * end
        p = center + axis * 0.596

        lathe(p,
              [(-0.007, 0.176), (0.003, 0.180),
               (0.010, 0.167), (0.010, 0.148),
               (0.006, 0.143)],
              [grp, grp, grp, cream], 1.0, n, axis, X,
              caps=(grp, grp))

    for ay in (-0.348, 0.348):
        yy = y + ay

        for sx in (-1, 1):
            px = x + sx * 0.309

            box((px, yy, 2.407), (0.168, 0.152, 0.055),
                steel_paint, 0.9, cut=0.023)

            for dy in (-0.046, 0.046):
                bolt((px, yy + dy, 2.4345),
                     Z, 0.013, galv, 1.0, 1)

            rod((px, yy, 2.425),
                (x + sx * 0.342, yy, 2.795),
                0.024, galv, 0.95, tube_n)

        # Continuous bent saddle tubes contact the lower barrel quadrants.
        saddle = [
            (x - 0.343, yy, z - 0.087),
            (x - 0.341, yy, z - 0.172),
            (x - 0.275, yy, z - 0.213),
            (x - 0.219, yy, z - 0.240),
            (x - 0.126, yy, z - 0.299),
            (x, yy, z - 0.323),
            (x + 0.126, yy, z - 0.299),
            (x + 0.219, yy, z - 0.240),
            (x + 0.275, yy, z - 0.213),
            (x + 0.341, yy, z - 0.172),
            (x + 0.343, yy, z - 0.087)
        ]

        tube(saddle, 0.025, galv, 1.0, tube_n, reference=Y)

        for sx in (-1, 1):
            beam((x + sx * 0.306, yy, 2.453),
                 (x + sx * 0.169, yy, 2.706),
                 0.038, 0.042, steel_paint, 0.9, Y)

        raft_strap(center, ay)

    for sx in (-1, 1):
        rod((x + sx * 0.342, y - 0.505, 2.794),
            (x + sx * 0.342, y + 0.505, 2.794),
            0.024, galv, 1.0, tube_n)

        rod((x + sx * 0.305, y - 0.387, 2.487),
            (x + sx * 0.305, y + 0.387, 2.487),
            0.020, steel_paint, 0.8, tube_n)

        for end in (-1, 1):
            rod((x + sx * 0.342, y + end * 0.500, 2.794),
                (x + sx * 0.296, y + end * 0.558, 2.853),
                0.021, galv, 0.9, tube_n)

    # Hydrostatic release and guarded lever are fixed on the inboard rail.
    inside = -s
    rx = x + inside * 0.350

    box((rx, y, 2.765), (0.084, 0.263, 0.139),
        galv, 1.0, cut=0.018)

    box((rx + inside * 0.044, y, 2.775),
        (0.035, 0.184, 0.098), rubber, 1.0, cut=0.012)

    cylinder((rx + inside * 0.071, y - 0.033, 2.779),
             0.050, 0.065, cream, 1.0, 12, X)

    cylinder((rx + inside * 0.103, y - 0.033, 2.779),
             0.032, 0.018, bright, 1.0, 8, X)

    beam((rx + inside * 0.104, y - 0.032, 2.778),
         (rx + inside * 0.112, y + 0.107, 2.837),
         0.032, 0.030, red, 1.0, X)

    for dy in (-0.103, 0.103):
        bolt((rx + inside * 0.043, y + dy, 2.760),
             X * inside, 0.014, iron, 1.0, 0)

    for end in (-1, 1):
        rod((rx, y + end * 0.107, 2.789),
            (rx, y + end * 0.348, 2.794),
            0.012, bright, 1.0, 7)


# ===========================================================================
# Assembly and triangle-budget allocation
# ===========================================================================

def build_all():
    build_structure()
    build_stores()
    build_deck_ladder()
    build_breakwater()
    build_bitts()
    build_hatch()
    build_locker()
    build_vents()
    build_windlass()

    for s, drum_x in ((-1, -1.580), (1, -0.480)):
        build_chain(s, drum_x)
        build_stopper(drum_x + s * 0.272)

    for s in (-1, 1):
        build_raft(s)


# Preserve all principal components at each tessellation level. Allocate
# silhouette segments before spending the remaining budget on hardware.
chosen_quality = 0

for candidate in (5, 4, 3, 2, 1, 0):
    quality = candidate
    reset_geometry()
    random.seed(341960)
    build_all()

    chosen_quality = candidate

    important = sum(1 for item in fasteners if item[0] <= 1)
    reserve = max(1500, important * 20)

    if triangles + reserve <= TRI_LIMIT:
        break

if triangles > TRI_LIMIT:
    raise RuntimeError("Foredeck structural geometry exceeds triangle budget")

hardware_rng = random.Random(379451)

ordered_fasteners = sorted(
    [(item[0], hardware_rng.random(), item) for item in fasteners],
    key=lambda entry: (entry[0], entry[1])
)

installed = []

# Closed, flat-sided hexagonal heads. The bolt positions and sizes remain
# mechanically regular while head orientation and surface wear vary.
for _, _, item in ordered_fasteners:
    priority, p, normal, radius, material, detail, height = item

    if triangles + 20 > TRI_LIMIT:
        break

    phase = hardware_rng.uniform(0.0, PI / 3.0)
    c = p + normal * (height * 0.5 - 0.0025)

    cylinder(c, radius, height, material, detail,
             6, normal, phase=phase, smooth=False)

    installed.append(item)

# Fit seating washers where sufficient triangles remain.
for item in installed:
    priority, p, normal, radius, material, detail, height = item

    if triangles + 28 > TRI_LIMIT:
        break

    if priority > 1:
        continue

    cylinder(p + normal * 0.0011, radius * 1.38,
             0.0068, iron, detail, 8, normal)

assert triangles <= TRI_LIMIT


# ===========================================================================
# One static mesh, one shared set of bake attributes, no UV layers
# ===========================================================================

mesh = bpy.data.meshes.new("NorthboundForedeck")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

mesh.polygons.foreach_set("material_index", face_materials)
mesh.polygons.foreach_set("use_smooth", face_smooth)

detail_attr = mesh.attributes.new(
    name="detail", type="FLOAT", domain="FACE"
)
detail_attr.data.foreach_set("value", face_detail)

near_attr = mesh.attributes.new(
    name="edge_near", type="FLOAT_VECTOR", domain="CORNER"
)
near_attr.data.foreach_set(
    "vector", [component for value in corner_near for component in value]
)

far_attr = mesh.attributes.new(
    name="edge_far", type="FLOAT_VECTOR", domain="CORNER"
)
far_attr.data.foreach_set(
    "vector", [component for value in corner_far for component in value]
)

for edge in mesh.edges:
    a, b = edge.vertices

    if (min(a, b), max(a, b)) in sharp_edges:
        edge.use_edge_sharp = True

# Recalculate every connected closed shell independently while retaining
# corner-distance attributes, material assignments and face density weights.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > TRI_LIMIT:
    raise RuntimeError("Final NorthboundForedeck mesh exceeds 30000 triangles")

obj = bpy.data.objects.new("NorthboundForedeck", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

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
    ((-3.8, -33, 0.8), (3.8, -25.9, 2.1), 1),    # store
    ((-2.9, -30.5, -2.3), (2.9, -20.3, -0.6), 1),    # sort
]
