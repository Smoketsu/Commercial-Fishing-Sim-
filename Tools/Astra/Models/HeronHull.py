import bpy
import bmesh
import math
import random
from mathutils import Vector

# HERON HULL
# Vessel coordinates, metres. The main deck is the ship's Z datum.
# Positive construction station distances run towards the bow, along -Y.

random.seed(186057)

V = Vector
PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt

LIMIT = 30000
SHELL = 0
DECK = 1

HOLD_X0 = -1.96
HOLD_X1 = -1.18
HOLD_S0 = 8.12
HOLD_S1 = 9.22

DRAINS = [1.0, 2.65, 4.30, 5.95, 7.60, 9.47, 10.90, 12.55, 15.25]    # the sixth moved .22 m forward by hand, clear of the hold opening edge

BITTS = [
    (1.80, 3.26, 0.765, 0.935),
    (5.60, 3.26, 0.765, 0.935),
    (10.20, 3.26, 0.765, 0.935),
    (14.30, 3.03, 1.145, 1.315),
    (16.90, 2.03, 1.255, 1.425)
]

HATCHES = [
    (0.00, -4.14, 1.34, 2.54),
    (-1.57, -3.45, 0.78, 1.02),
    (2.02, -5.17, 0.35, 0.35),
    (2.02, -6.67, 0.35, 0.35),
    (2.02, -8.17, 0.35, 0.35),
    (-1.57, -9.60, 0.35, 0.35),
    (-1.57, -10.22, 0.35, 0.35)
]


# ---------------------------------------------------------------------------
# Object-space marine coatings
# ---------------------------------------------------------------------------

def make_material(name, inside):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (
        (0.092, 0.149, 0.126, 1.0) if inside
        else (0.011, 0.038, 0.097, 1.0)
    )

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()
    rows = {}

    def node(kind, col=4, label=""):
        n = nodes.new(kind)
        r = rows.get(col, 0)
        rows[col] = r + 1
        n.location = (col * 235, -r * 175)
        if label:
            n.label = label
        return n

    def put(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            v = tuple(value)
            if len(socket.default_value) == 4 and len(v) == 3:
                v += (1.0,)
            socket.default_value = v
        else:
            links.new(value, socket)

    def op(kind, a, b=None, c=None):
        n = node("ShaderNodeMath")
        n.operation = kind
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        if c is not None:
            put(n.inputs[2], c)
        return n.outputs[0]

    def add(a, b):
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def low(a, b):
        return op("MINIMUM", a, b)

    def high(a, b):
        return op("MAXIMUM", a, b)

    def absolute(a):
        return op("ABSOLUTE", a)

    def inv(a):
        return sub(1.0, a)

    def sat(a):
        return low(1.0, high(0.0, a))

    def ramp(a, lo, hi):
        return sat(mul(sub(a, lo), 1.0 / (hi - lo)))

    def near(a, center, radius, feather):
        return inv(ramp(absolute(sub(a, center)), radius, radius + feather))

    def window(a, a0, a1, feather):
        return mul(ramp(a, a0 - feather, a0),
                   inv(ramp(a, a1, a1 + feather)))

    def maximum(*args):
        result = args[0]
        for arg in args[1:]:
            result = high(result, arg)
        return result

    def mix(factor, a, b, col=8):
        n = node("ShaderNodeMixRGB", col)
        n.blend_type = "MIX"
        put(n.inputs[0], factor)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def scale_color(color, amount):
        n = node("ShaderNodeVectorMath", 9)
        n.operation = "SCALE"
        put(n.inputs[0], color)
        put(n.inputs["Scale"], amount)
        return n.outputs[0]

    def stretch(p, factors):
        n = node("ShaderNodeVectorMath", 1)
        n.operation = "MULTIPLY"
        put(n.inputs[0], p)
        put(n.inputs[1], factors)
        return n.outputs[0]

    def noise(p, scale, detail, roughness, distortion=0.0, label=""):
        n = node("ShaderNodeTexNoise", 2, label)
        n.noise_dimensions = "3D"
        put(n.inputs["Vector"], p)
        put(n.inputs["Scale"], scale)
        put(n.inputs["Detail"], detail)
        put(n.inputs["Roughness"], roughness)
        if n.inputs.get("Distortion") is not None:
            put(n.inputs["Distortion"], distortion)
        return n.outputs["Fac"]

    def attr(name):
        n = node("ShaderNodeAttribute", 0, name)
        n.attribute_type = "GEOMETRY"
        n.attribute_name = name
        return n.outputs["Fac"]

    def periodic(a, period):
        phase = op("FRACT", add(mul(a, 1.0 / period), 0.5))
        return mul(absolute(sub(phase, 0.5)), period)

    def line(a, period, width, softness):
        return inv(ramp(periodic(a, period), width, width + softness))

    def rectangle_distance(a, b, ca, cb, ha, hb):
        da = sub(absolute(sub(a, ca)), ha)
        db = sub(absolute(sub(b, cb)), hb)
        return high(da, db)

    def roller_patch(a, b, ca, cb, ha, hb, irregular, feather):
        d = rectangle_distance(a, b, ca, cb, ha, hb)
        d = add(d, mul(sub(irregular, 0.5), feather * 1.9))
        return inv(ramp(d, -feather, feather))

    coord = node("ShaderNodeTexCoord", 0, "Vessel coordinates")
    p = coord.outputs["Object"]
    sep = node("ShaderNodeSeparateXYZ", 1)
    put(sep.inputs[0], p)
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    s = mul(y, -1.0)
    ax = absolute(x)

    finish = attr("finish")
    abrasion = sat(attr("abrasion"))

    def role(k):
        return op("COMPARE", finish, float(k), 0.1)

    broad = noise(p, 0.46, 3.0, 0.55, 0.12, "Long-term fading")
    coat = noise(p, 2.65, 4.0, 0.60, 0.14, "Brush and roller variation")
    weather = noise(p, 9.5, 4.0, 0.66, 0.18, "Weathered coating")
    flake = noise(p, 47.0, 3.4, 0.69, 0.09, "Fractured paint edges")
    grain = noise(p, 218.0, 2.3, 0.62, 0.0, "Steel and grit")
    fine = noise(p, 470.0, 1.6, 0.58, 0.0, "Fine surface tooth")

    flow_p = stretch(p, (19.0, 19.0, 0.83))
    flow = noise(flow_p, 1.0, 3.5, 0.62, 0.13, "Gravity drainage")
    filament_p = stretch(p, (62.0, 62.0, 1.35))
    filament = noise(filament_p, 1.0, 3.0, 0.64, 0.09,
                     "Narrow oxide trails")
    drag_p = stretch(p, (33.0, 0.92, 15.0))
    drag = noise(drag_p, 1.0, 3.0, 0.65, 0.08,
                 "Wire and net abrasion")
    long_p = stretch(p, (5.1, 0.37, 4.5))
    long_noise = noise(long_p, 1.0, 4.0, 0.60, 0.18,
                       "Longitudinal variation")

    # A separate, slowly changing source controls which parts of a seam
    # have failed. Fine noise is used only inside these localised regions.
    failure = noise(p, 1.24, 3.0, 0.64, 0.22, "Coating failure")
    defect = ramp(add(mul(failure, 0.72), mul(weather, 0.28)),
                  0.48, 0.665)

    seam = 0.0
    weld = 0.0
    hollow = 0.0
    clean = 0.0
    salt = 0.0
    wet = 0.0
    grime = 0.0
    rust_source = 0.0
    rust_runs = 0.0
    contact = 0.0
    nonslip = 0.0
    walking = 0.0
    scratching = 0.0
    dark_interior = 0.0
    rubber = 0.0
    steel_base = 0.0

    if not inside:
        skin = role(0)
        cap = role(3)
        rub = role(4)
        forged = role(5)
        shiny = role(6)
        throat = role(7)
        lip = role(9)
        doubler = role(10)
        fastener = role(12)

        stern = inv(ramp(s, 0.035, 0.255))
        bow = ramp(s, 15.5, 17.9)
        shoulder = mul(bow, high(0.0, sub(3.15, ax)))
        longitudinal = add(s, mul(shoulder, 0.64))
        u = add(mul(longitudinal, inv(stern)), mul(x, stern))

        bow_name = mul(near(s, 15.5, 0.92, 0.22),
                       near(z, 0.60, 0.285, 0.10))
        stern_name = mul(
            mul(inv(ramp(s, 0.105, 0.25)),
                near(x, 0.34, 1.22, 0.20)),
            near(z, 0.53, 0.245, 0.095)
        )
        clean = mul(skin, high(bow_name, stern_name))
        dirty_allowed = inv(clean)

        water = add(z, add(mul(sub(broad, 0.5), 0.035),
                           mul(sub(weather, 0.5), 0.014)))
        boot_low = ramp(water, -1.313, -1.299)
        boot_high = ramp(water, -0.768, -0.754)

        blue = mix(broad, (0.0090, 0.0300, 0.0780),
                   (0.0175, 0.0520, 0.1190))
        red = mix(broad, (0.105, 0.023, 0.013),
                  (0.204, 0.049, 0.027))
        boot = mix(coat, (0.005, 0.012, 0.012),
                   (0.011, 0.027, 0.023))

        paint = mix(boot_low, red, boot)
        paint = mix(boot_high, paint, blue)

        # Isolated maintenance patches, with different histories on the
        # two sides. Their boundaries are soft, slightly irregular roll-outs.
        side_positive = ramp(x, -0.025, 0.025)
        side_negative = inv(side_positive)

        patch_a = mul(side_positive,
                      roller_patch(s, z, 6.83, 0.465, 0.91, 0.265,
                                   weather, 0.044))
        patch_b = mul(side_negative,
                      roller_patch(s, z, 11.07, -0.267, 1.36, 0.21,
                                   weather, 0.061))
        patch_c = mul(side_negative,
                      roller_patch(s, z, 4.82, 0.55, 0.62, 0.248,
                                   coat, 0.038))
        patch_d = mul(side_positive,
                      roller_patch(s, z, 13.36, 0.82, 0.61, 0.285,
                                   coat, 0.052))

        repaint = mul(maximum(patch_a, patch_b, patch_c, patch_d),
                      mul(skin, dirty_allowed))
        paint = mix(mul(repaint, 0.68), paint,
                    (0.008, 0.029, 0.075))

        weed_zone = near(water, -1.028, 0.046, 0.177)
        weed_body = ramp(add(mul(coat, 0.54), mul(weather, 0.46)),
                         0.375, 0.66)
        weed = mul(weed_zone, weed_body)
        paint = mix(mul(weed, 0.78), paint,
                    (0.037, 0.059, 0.021))

        scum = mul(near(water, -0.962, 0.009, 0.061),
                   ramp(add(mul(weather, 0.67), mul(flake, 0.33)),
                        0.39, 0.675))
        paint = mix(mul(scum, 0.42), paint,
                    (0.147, 0.139, 0.073))
        wet = inv(ramp(water, -0.97, -0.48))

        # Staggered shell plates and shallow deformation between ribs.
        rise = mul(ramp(s, 14.25, 18.46), 0.15)
        plate_z = add(sub(z, rise), 0.425)
        row = op("FLOOR", mul(plate_z, 1.0 / 0.665))
        stagger = mul(row, 1.286)
        plate_u = add(u, stagger)

        longitudinal_weld = mul(line(plate_z, 0.665, 0.0027, 0.0060),
                                inv(ramp(z, 0.10, 0.258)))
        butt_weld = mul(line(plate_u, 3.26, 0.0025, 0.0055),
                        inv(ramp(z, 0.12, 0.279)))

        bulwark_weld = mul(line(add(u, 0.17), 1.65, 0.0025, 0.0045),
                           ramp(z, -0.025, 0.035))
        base_weld = near(z, 0.018, 0.0025, 0.0075)

        seam = mul(maximum(longitudinal_weld, butt_weld,
                           bulwark_weld, base_weld),
                   mul(skin, dirty_allowed))

        bead = add(0.71, mul(grain, 0.29))
        weld = mul(seam, bead)

        frame_coord = add(u, mul(sub(broad, 0.5), 0.020))
        frame_wave = op("COSINE", mul(frame_coord, TAU / 0.550))
        dish = mul(add(frame_wave, 1.0), 0.5)
        hollow = mul(mul(dish, skin),
                     mul(dirty_allowed, add(0.76, mul(coat, 0.24))))

        paint = mix(mul(seam, 0.175), paint,
                    (0.019, 0.028, 0.033))

        # Freeing-port failures begin at the lower corners of each opening.
        # Vertical coordinates control run length and lateral taper.
        drift = add(mul(sub(flow, 0.5), 0.022),
                    mul(sub(broad, 0.5), 0.017))
        drain_u = add(s, drift)

        regular_d = periodic(sub(drain_u, 1.0), 1.65)
        regular_mask = window(s, 0.62, 11.24, 0.12)

        regular_corner = mul(
            near(regular_d, 0.155, 0.014, 0.049), regular_mask
        )
        regular_sill = mul(inv(ramp(regular_d, 0.147, 0.237)),
                           regular_mask)

        extra_corner = maximum(
            near(absolute(sub(drain_u, 12.55)), 0.155, 0.012, 0.051),
            near(absolute(sub(drain_u, 15.25)), 0.155, 0.012, 0.051)
        )
        extra_sill = maximum(near(drain_u, 12.55, 0.142, 0.085),
                             near(drain_u, 15.25, 0.142, 0.085))

        corner = high(regular_corner, extra_corner)
        sill = high(regular_sill, extra_sill)

        source_strength = ramp(
            add(mul(failure, 0.60), mul(flow, 0.40)),
            0.36, 0.645
        )
        source_strength = add(0.15, mul(source_strength, 0.85))

        sill_failure = mul(
            maximum(mul(sill, 0.39), corner),
            mul(near(z, 0.053, 0.007, 0.035), source_strength)
        )

        drop = high(0.0, sub(0.061, z))
        taper = inv(ramp(drop, 0.08, 0.88))
        variable_length = add(0.16, mul(flow, 0.93))
        run_height = mul(
            inv(ramp(sub(drop, variable_length), -0.18, 0.045)),
            inv(ramp(z, 0.049, 0.082))
        )

        narrow_trail = ramp(
            add(mul(filament, 0.64), mul(flow, 0.36)),
            0.43, 0.672
        )
        drain_runs = mul(
            maximum(mul(corner, 0.96), mul(sill, 0.28)),
            mul(mul(run_height, taper),
                mul(source_strength, add(0.18, mul(narrow_trail, 0.82))))
        )

        # The anchor pocket and hawse castings stain the shell directly below.
        hawse_axis = add(s, mul(sub(flow, 0.5), 0.047))
        hawse_center = near(hawse_axis, 17.558, 0.045, 0.19)
        hawse_edges = near(absolute(sub(hawse_axis, 17.558)),
                           0.152, 0.016, 0.077)
        hawse_mask = high(mul(hawse_center, 0.45), hawse_edges)
        hawse_drop = mul(inv(ramp(z, 0.292, 0.555)),
                         ramp(z, -0.87, 0.169))
        hawse_runs = mul(hawse_mask, mul(hawse_drop,
                         add(0.22, mul(narrow_trail, 0.78))))
        hawse_runs = mul(hawse_runs, add(0.55, mul(side_negative, 0.45)))

        # Doubler seams, towing knees and bolt heads.
        reinforcement_edge = maximum(
            near(drain_u, 2.945, 0.009, 0.036),
            near(drain_u, 3.958, 0.009, 0.036),
            near(drain_u, 4.619, 0.009, 0.031),
            near(drain_u, 5.128, 0.009, 0.031),
            near(drain_u, 0.791, 0.008, 0.026),
            near(drain_u, 1.381, 0.008, 0.026)
        )
        reinforcement_edge = mul(reinforcement_edge,
                                 window(z, 0.041, 0.76, 0.044))
        towing_axis = maximum(
            near(drain_u, 3.012, 0.008, 0.043),
            near(drain_u, 3.887, 0.008, 0.043),
            near(drain_u, 4.684, 0.008, 0.037),
            near(drain_u, 5.065, 0.008, 0.037)
        )
        towing_runs = mul(towing_axis,
                          mul(window(z, -0.43, 0.688, 0.137),
                              mul(narrow_trail, source_strength)))

        # Small, broken failures under the welded edge of the cap.
        cap_drain = ramp(
            add(mul(flow, 0.58), mul(failure, 0.42)), 0.565, 0.70
        )
        cap_drain = mul(cap_drain,
                        mul(window(z, 0.35, 0.91, 0.125),
                            ramp(z, 0.32, 0.85)))

        rust_source = maximum(
            sill_failure,
            mul(seam, mul(defect, 0.78)),
            mul(reinforcement_edge, mul(defect, 0.88)),
            mul(lip, mul(abrasion, add(0.16, mul(defect, 0.68)))),
            mul(doubler, mul(abrasion, mul(defect, 0.64))),
            mul(fastener, mul(defect, 0.82)),
            mul(throat, mul(defect, 0.48))
        )

        rust_runs = maximum(
            mul(drain_runs, 1.03),
            mul(hawse_runs, 0.91),
            mul(towing_runs, 0.78),
            mul(cap_drain, 0.29)
        )
        rust_runs = mul(rust_runs, mul(dirty_allowed, skin))

        salt_zone = window(z, -1.08, 0.18, 0.34)
        salt_crust = ramp(add(mul(weather, 0.5), mul(flow, 0.5)),
                          0.53, 0.715)
        salt = mul(mul(salt_zone, salt_crust),
                   mul(dirty_allowed, add(0.37, mul(sill, 0.48))))
        grime = mul(window(z, -1.33, -0.68, 0.18),
                    ramp(coat, 0.43, 0.72))

        paint = mix(cap, paint, (0.014, 0.037, 0.064))
        paint = mix(rub, paint, (0.012, 0.025, 0.033))
        paint = mix(forged, paint, (0.019, 0.026, 0.030))
        paint = mix(shiny, paint, (0.141, 0.158, 0.165))
        paint = mix(throat, paint, (0.008, 0.012, 0.012))
        paint = mix(lip, paint, (0.019, 0.040, 0.056))
        paint = mix(doubler, paint, (0.013, 0.044, 0.100))
        paint = mix(fastener, paint, (0.036, 0.043, 0.044))

        # Contact follows the crowns of rolled bars, chain throats,
        # towing gear and occasional wire tracks on the rubbing strakes.
        contact_zones = maximum(
            mul(cap, 0.90), rub, mul(forged, 0.68),
            shiny, mul(lip, 0.82), mul(throat, 0.72),
            mul(fastener, 0.55)
        )
        wire_lane = ramp(add(mul(long_noise, 0.68), mul(drag, 0.32)),
                         0.35, 0.655)
        contact = mul(contact_zones,
                      mul(abrasion, add(0.42, mul(wire_lane, 0.58))))
        scratching = mul(mul(rub, ramp(drag, 0.57, 0.71)),
                          ramp(abrasion, 0.47, 0.84))

        steel_base = maximum(mul(shiny, 0.84), mul(forged, 0.26),
                             mul(throat, 0.18))
        base_rough = sub(0.555, mul(wet, 0.213))
        base_rough = sub(base_rough, mul(cap, 0.067))

        paint = mix(mul(clean, 0.91), paint,
                    (0.012, 0.041, 0.101))

    else:
        floor = role(1)
        wall = role(2)
        cap = role(3)
        forged = role(5)
        shiny = role(6)
        rubber = role(7)
        lid = role(8)
        flange = role(9)
        stay = role(11)
        fastener = role(12)
        rim = role(13)
        dark_interior = role(14)
        cut_edge = role(15)
        hold_frame = role(16)

        floor_paint = mix(broad, (0.073, 0.122, 0.104),
                          (0.103, 0.160, 0.134))
        wall_paint = mix(broad, (0.095, 0.158, 0.138),
                         (0.147, 0.212, 0.183))

        paint = mix(floor, wall_paint, floor_paint)
        paint = mix(wall, paint, wall_paint)
        paint = mix(stay, paint, (0.083, 0.139, 0.122))
        paint = mix(cap, paint, (0.019, 0.045, 0.066))
        paint = mix(forged, paint, (0.020, 0.029, 0.030))
        paint = mix(shiny, paint, (0.152, 0.174, 0.173))
        paint = mix(rubber, paint, (0.006, 0.009, 0.008))
        paint = mix(lid, paint, (0.073, 0.131, 0.111))
        paint = mix(flange, paint, (0.047, 0.072, 0.063))
        paint = mix(fastener, paint, (0.039, 0.047, 0.047))
        paint = mix(rim, paint, (0.049, 0.087, 0.077))
        paint = mix(cut_edge, paint, (0.043, 0.060, 0.054))
        paint = mix(dark_interior, paint, (0.021, 0.032, 0.030))
        paint = mix(hold_frame, paint, (0.030, 0.046, 0.041))

        # Deck seams remain entirely in the baked surface.
        deck_x = line(x, 1.0, 0.0028, 0.0052)
        deck_y = line(s, 1.0, 0.0025, 0.0055)
        deck_seam = mul(maximum(deck_x, deck_y), floor)

        wall_u = add(s, mul(ramp(s, 15.3, 18.2),
                            high(0.0, sub(3.16, ax))))
        wall_seam = mul(line(add(wall_u, 0.17), 1.65, 0.0024, 0.005),
                        wall)
        foot_weld = mul(near(z, 0.018, 0.004, 0.010),
                        maximum(wall, stay))
        seam = maximum(deck_seam, wall_seam, foot_weld)
        weld = mul(seam, add(0.69, mul(grain, 0.31)))

        paint = mix(mul(seam, 0.29), paint, (0.024, 0.039, 0.033))

        deck_dish = mul(add(op("COSINE", mul(s, TAU / 0.55)), 1.0),
                        0.5)
        wall_dish = mul(add(op("COSINE", mul(wall_u, TAU / 0.55)), 1.0),
                        0.5)
        hollow = add(mul(mul(deck_dish, floor), 0.46),
                     mul(wall_dish, wall))

        # Wear follows connected working routes around access covers,
        # the hold opening, the stern entrance and the forward shoulder.
        slow_path = noise(stretch(p, (0.26, 0.34, 0.5)),
                          1.0, 2.5, 0.52, 0.08, "Wandering footpaths")
        lateral = add(x, mul(sub(slow_path, 0.5), 0.33))
        lateral = add(lateral, mul(sub(long_noise, 0.5), 0.074))

        port_lane = mul(near(lateral, -2.47, 0.155, 0.365),
                        window(s, 0.1, 12.4, 0.94))
        other_lane = mul(near(lateral, 2.47, 0.17, 0.395),
                         window(s, 0.3, 13.0, 0.95))

        aft_entrance = mul(
            near(add(lateral, mul(s, 0.068)), -2.47, 0.19, 0.38),
            inv(ramp(s, 1.65, 3.7))
        )
        aft_crossing = mul(
            near(add(s, mul(sub(coat, 0.5), 0.16)), 2.245, 0.17, 0.51),
            inv(ramp(ax, 2.46, 3.01))
        )
        hold_crossing = mul(
            near(add(s, mul(sub(long_noise, 0.5), 0.125)),
                 7.63, 0.138, 0.43),
            window(x, -2.65, 2.46, 0.37)
        )
        hold_inner = mul(near(lateral, -0.84, 0.122, 0.30),
                         window(s, 7.42, 10.86, 0.54))

        fore_shift = mul(ramp(s, 12.1, 17.3), 1.47)
        fore_lane = mul(near(add(absolute(lateral), fore_shift),
                             2.42, 0.14, 0.385),
                        ramp(s, 10.84, 12.42))
        fore_crossing = mul(near(s, 14.31, 0.16, 0.49),
                            inv(ramp(ax, 1.81, 2.7)))

        routes = maximum(port_lane, other_lane, aft_entrance,
                         aft_crossing, hold_crossing, hold_inner,
                         fore_lane, fore_crossing)
        path_texture = add(0.70, mul(long_noise, 0.30))
        walking = mul(floor, mul(routes, path_texture))

        worn_green = mix(long_noise, (0.113, 0.157, 0.132),
                         (0.157, 0.182, 0.150))
        paint = mix(mul(walking, 0.72), paint, worn_green)

        # Soft roller touch-ups on otherwise calm painted plate.
        patch1 = roller_patch(x, s, 1.15, 11.66, 0.77, 1.05,
                              weather, 0.068)
        patch2 = roller_patch(x, s, -0.17, 6.18, 0.62, 0.57,
                              coat, 0.052)
        patch3 = roller_patch(x, s, -1.77, 1.51, 0.46, 0.55,
                              weather, 0.036)
        deck_patch = mul(maximum(patch1, patch2, patch3),
                         mul(floor, inv(mul(walking, 0.70))))
        paint = mix(mul(deck_patch, 0.48), paint,
                    (0.064, 0.116, 0.101))

        # The deck perimeter and the feet of stays retain dirt and brine.
        edge_width = sub(3.315, mul(ramp(s, 13.0, 16.0), 0.37))
        edge_width = sub(edge_width, mul(ramp(s, 16.0, 18.45), 2.77))
        edge_distance = sub(edge_width, ax)
        edge_grime = maximum(inv(ramp(edge_distance, 0.035, 0.31)),
                             inv(ramp(s, 0.07, 0.39)))
        edge_grime = mul(edge_grime, floor)

        wall_grime = mul(maximum(wall, stay),
                         inv(ramp(z, 0.017, 0.314)))
        stay_axis = periodic(sub(s, 1.0), 1.65)
        stay_feet = mul(inv(ramp(stay_axis, 0.066, 0.247)),
                        mul(edge_grime, inv(ramp(s, 11.05, 11.6))))

        hold_distance = rectangle_distance(x, s, -1.57, 8.67,
                                           0.39, 0.55)
        hold_border = mul(near(hold_distance, 0.019, 0.012, 0.055),
                          floor)
        hatch_border = 0.0
        for cx, cy, width, length in HATCHES:
            distance = rectangle_distance(x, s, cx, -cy,
                                           width * 0.5, length * 0.5)
            hatch_border = high(hatch_border,
                                near(distance, 0.0, 0.008, 0.038))
        hatch_border = mul(hatch_border, floor)

        deposits = maximum(edge_grime, wall_grime, stay_feet,
                           mul(hold_border, 0.79),
                           mul(hatch_border, 0.61))
        grime = mul(deposits,
                    add(0.39, mul(ramp(weather, 0.34, 0.66), 0.61)))
        grime = mul(grime, inv(mul(walking, 0.56)))

        paint = mix(mul(grime, 0.65), paint, (0.018, 0.030, 0.024))

        salt = mul(maximum(mul(edge_grime, 0.71),
                           mul(wall_grime, 0.68),
                           mul(hold_border, 0.42)),
                   ramp(add(mul(weather, 0.63), mul(flake, 0.37)),
                        0.48, 0.70))

        # Oxidation remains attached to structural seams and fittings.
        rim_edge = mul(rim, ramp(abrasion, 0.32, 0.75))
        lid_edge = mul(lid, ramp(abrasion, 0.46, 0.76))
        fitting_edge = maximum(
            mul(stay, 0.49), mul(flange, 0.64),
            mul(fastener, 0.76), mul(forged, 0.40),
            mul(cut_edge, 0.61), mul(hold_frame, 0.37)
        )

        rust_source = maximum(
            mul(seam, mul(defect, 0.53)),
            mul(hold_border, mul(defect, 0.71)),
            mul(hatch_border, mul(defect, 0.59)),
            mul(stay_feet, mul(defect, 0.66)),
            mul(rim_edge, mul(defect, 0.71)),
            mul(lid_edge, mul(defect, 0.56)),
            mul(mul(fitting_edge, abrasion),
                add(0.14, mul(defect, 0.83))),
            mul(foot_weld, mul(defect, 0.78))
        )

        wall_trail = mul(
            maximum(wall, stay),
            mul(inv(ramp(z, 0.08, 0.45)),
                ramp(add(mul(flow, 0.56), mul(filament, 0.44)),
                     0.52, 0.705))
        )
        rust_runs = mul(wall_trail,
                        add(0.20, mul(defect, 0.59)))

        # Narrow lengthwise scratches and burnishing in the traffic lanes.
        scratch_noise = noise(stretch(p, (92.0, 1.7, 25.0)),
                              1.0, 2.1, 0.62, 0.04,
                              "Boot and dragged gear scoring")
        scratching = mul(walking, ramp(scratch_noise, 0.608, 0.745))

        contact = mul(
            maximum(mul(cap, 0.91), mul(forged, 0.92),
                    shiny, mul(flange, 0.64), mul(rim, 0.91),
                    mul(fastener, 0.52), mul(lid, 0.38)),
            mul(abrasion, add(0.56, mul(long_noise, 0.44)))
        )
        contact = high(contact, mul(scratching, 0.66))

        nonslip = mul(maximum(floor, lid), inv(mul(walking, 0.79)))
        wet = maximum(mul(grime, 0.80),
                      mul(walking, mul(long_noise, 0.31)),
                      mul(dark_interior, 0.55))
        steel_base = maximum(mul(shiny, 0.87), mul(forged, 0.30),
                             mul(cut_edge, 0.24))

        base_rough = add(0.548, mul(nonslip, 0.175))
        base_rough = sub(base_rough, mul(walking, 0.156))
        base_rough = sub(base_rough, mul(wet, 0.138))

    # The fine coating texture varies reflectance without covering large
    # painted areas in bright speckles.
    fade = add(mul(sub(broad, 0.5), 0.17),
               mul(sub(coat, 0.5), 0.059))
    fade = add(fade, mul(sub(weather, 0.5), 0.036))
    fade = mul(fade, inv(mul(clean, 0.92)))
    paint = scale_color(paint, add(1.0, fade))

    break_field = add(mul(contact, 0.92),
                      mul(sub(flake, 0.5), 0.40))
    break_field = add(break_field, mul(sub(weather, 0.5), 0.25))
    break_field = add(break_field, mul(sub(drag, 0.5), 0.16))

    raw = ramp(break_field, 0.520, 0.735)
    primer = ramp(break_field, 0.398, 0.574)
    raw = mul(raw, inv(clean))
    primer = mul(primer, inv(clean))

    source_texture = add(0.51, mul(ramp(flake, 0.28, 0.70), 0.49))
    rust_source = mul(rust_source, source_texture)
    rust_source = mul(rust_source, inv(mul(raw, 0.76)))
    rust_runs = mul(rust_runs, inv(mul(raw, 0.83)))

    oxide = sat(maximum(rust_source, rust_runs))
    oxide = mul(oxide, mul(inv(clean), inv(rubber)))

    primer_color = (0.090, 0.041, 0.024)
    steel = mix(weather, (0.106, 0.126, 0.134),
                (0.292, 0.326, 0.332))
    rust = mix(weather, (0.043, 0.009, 0.003),
               (0.203, 0.053, 0.014))
    fresh_rust = mix(flake, (0.088, 0.022, 0.006),
                     (0.275, 0.078, 0.018))

    paint = mix(mul(primer, 0.69), paint, primer_color)
    paint = mix(raw, paint, steel)
    paint = mix(mul(rust_runs, 0.69), paint, rust)
    paint = mix(mul(rust_source, 0.89), paint, fresh_rust)
    paint = mix(mul(salt, 0.245), paint, (0.296, 0.316, 0.275))
    paint = mix(mul(scratching, 0.29), paint,
                (0.148, 0.162, 0.152))

    metallic = maximum(steel_base, mul(raw, 0.94))
    metallic = mul(metallic, inv(mul(oxide, 0.97)))
    metallic = mul(metallic, inv(rubber))

    rough = add(base_rough, mul(sub(grain, 0.5), 0.083))
    rough = add(rough, mul(sub(coat, 0.5), 0.071))
    rough = add(rough, mul(oxide, 0.245))
    rough = add(rough, mul(salt, 0.088))
    rough = sub(rough, mul(raw, 0.238))
    rough = sub(rough, mul(scratching, 0.083))
    rough = high(0.17, low(0.92, rough))

    # Height values are in metres. Weld ripples, plate hollows, grit and
    # corrosion pits are normal-map information only.
    height = mul(sub(grain, 0.5), 0.00022)
    height = add(height, mul(sub(fine, 0.5), 0.000115))
    height = add(height, mul(sub(weather, 0.5), 0.00017))
    height = add(height, mul(weld, 0.00168))
    height = add(height, mul(hollow, 0.00205))
    height = add(height, mul(mul(nonslip, sub(grain, 0.5)), 0.00112))
    height = sub(height, mul(primer, 0.00024))
    height = sub(height, mul(scratching, 0.00020))
    height = sub(height, mul(mul(oxide, flake), 0.00067))

    bump = node("ShaderNodeBump", 11, "Plate, weld and coating relief")
    put(bump.inputs["Strength"], 0.76)
    put(bump.inputs["Distance"], 1.0)
    put(bump.inputs["Height"], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 12, "Weathered marine coating")
    put(bsdf.inputs["Base Color"], paint)
    put(bsdf.inputs["Metallic"], metallic)
    put(bsdf.inputs["Roughness"], rough)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])

    out = node("ShaderNodeOutputMaterial", 13)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    return mat


shell_material = make_material("Shell", False)
deck_material = make_material("Deck", True)


# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_data = []
wear_data = []
triangles = 0


def vertex(co, wear=0.0):
    verts.append(tuple(co))
    wear_data.append(float(max(0.0, min(1.0, wear))))
    return len(verts) - 1


def face(indices, material=SHELL, finish=0, detail=0.5, smooth=True):
    global triangles
    loop = []
    for i in indices:
        if not loop or loop[-1] != i:
            loop.append(i)
    if len(loop) > 1 and loop[0] == loop[-1]:
        loop.pop()
    if len(loop) < 3:
        return
    if len(set(loop)) != len(loop):
        raise RuntimeError("Repeated polygon vertex")
    faces.append(tuple(loop))
    face_data.append((material, float(finish), float(detail), bool(smooth)))
    triangles += len(loop) - 2


def bridge(a, b, material=SHELL, finish=0, detail=0.5,
           smooth=True, closed=True):
    if len(a) != len(b):
        raise RuntimeError("Loft ring mismatch")
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]),
             material, finish, detail, smooth)


def solid_loft(rings, material, finish, detail,
               smooth=True, end_finish=None):
    for a, b in zip(rings, rings[1:]):
        bridge(a, b, material, finish, detail, smooth)
    face(rings[0][::-1], material, finish, detail, False)
    face(rings[-1], material,
         finish if end_finish is None else end_finish, detail, False)


def prism(bottom, top, material, finish, detail, wear=0.42):
    a = [vertex(p, wear * 0.36) for p in bottom]
    b = [vertex(p, wear) for p in top]
    solid_loft([a, b], material, finish, detail, False)


def oriented_box(center, axis_x, axis_y, axis_z, size,
                 material, finish, detail, wear=0.38):
    c = V(center)
    a = V(axis_x) * (size[0] * 0.5)
    b = V(axis_y) * (size[1] * 0.5)
    d = V(axis_z) * (size[2] * 0.5)
    plane = [-a-b, a-b, a+b, -a+b]
    prism([c + p - d for p in plane],
          [c + p + d for p in plane],
          material, finish, detail, wear)


def box(center, size, material=DECK, finish=11,
        detail=1.0, wear=0.38):
    oriented_box(center, (1, 0, 0), (0, 1, 0), (0, 0, 1),
                 size, material, finish, detail, wear)


def rounded_rect(width, height, radius, samples=3):
    radius = min(radius, width * 0.499, height * 0.499)
    points = []
    for i, (cx, cy) in enumerate((
        (-width * 0.5 + radius, -height * 0.5 + radius),
        (width * 0.5 - radius, -height * 0.5 + radius),
        (width * 0.5 - radius, height * 0.5 - radius),
        (-width * 0.5 + radius, height * 0.5 - radius)
    )):
        for j in range(samples):
            a = PI + i * PI * 0.5 + j * PI * 0.5 / (samples - 1)
            points.append((cx + radius * cos(a),
                           cy + radius * sin(a)))
    return points


def bevel_plate(cx, cy, width, length, bottom, top,
                radius, bevel, material, finish, detail,
                samples=3, wear=0.68):
    b = min(bevel, (top - bottom) * 0.45,
            width * 0.12, length * 0.12)
    rings = []
    for inset, z, abrasion in (
        (0.0, bottom, 0.13),
        (0.0, top - b, wear),
        (b, top, wear * 0.83)
    ):
        path = rounded_rect(width - 2 * inset, length - 2 * inset,
                            max(0.001, radius - inset), samples)
        rings.append([vertex((cx + a, cy + d, z), abrasion)
                      for a, d in path])
    bridge(rings[0], rings[1], material, finish, detail, True)
    bridge(rings[1], rings[2], material, finish, detail, True)
    face(rings[0][::-1], material, finish, detail, False)

    # The inset centre keeps edge abrasion away from the face of a cover.
    if width > 0.24 and length > 0.24:
        margin = min(0.042, width * 0.13, length * 0.13)
        path = rounded_rect(width - 2 * margin, length - 2 * margin,
                            max(0.005, radius - margin * 0.7), samples)
        center = [vertex((cx + a, cy + d, top), 0.10)
                  for a, d in path]
        bridge(rings[2], center, material, finish, detail, False)
        face(center, material, finish, detail, False)
    else:
        face(rings[2], material, finish, detail, False)


def lathe(origin, axis, profile, segments, material, finish,
          detail, end_finish=None, phase=0.0):
    origin = V(origin)
    direction = V(axis).normalized()
    ref = V((0.0, 0.0, 1.0))
    if abs(direction.dot(ref)) > 0.94:
        ref = V((1.0, 0.0, 0.0))
    e1 = direction.cross(ref).normalized()
    e2 = direction.cross(e1).normalized()
    directions = [
        e1 * cos(TAU * i / segments + phase) +
        e2 * sin(TAU * i / segments + phase)
        for i in range(segments)
    ]
    rings = []
    for distance, radius, wear in profile:
        center = origin + direction * distance
        rings.append([vertex(center + d * radius, wear)
                      for d in directions])
    solid_loft(rings, material, finish, detail, True, end_finish)


def cylinder(a, b, radius, segments, material, finish,
             detail, wear=0.65):
    axis = V(b) - V(a)
    lathe(a, axis, [(0.0, radius, wear),
                    (axis.length, radius, wear)],
          segments, material, finish, detail)


def smoothstep(a, b, value):
    t = max(0.0, min(1.0, (value - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Fair hull sections
# ---------------------------------------------------------------------------

STATION_S = (
    0.0, 1.04, 9.04, 11.04, 12.54,
    14.04, 15.04, 16.04, 17.04, 17.84, 18.34
)

DECK_WIDTHS = (
    3.350, 3.388, 3.388, 3.386, 3.365,
    3.282, 3.171, 2.965, 2.355, 1.365, 0.480
)


def slopes_for(xs, ys):
    differences = [
        (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i])
        for i in range(len(xs) - 1)
    ]
    result = [differences[0]]
    for i in range(1, len(xs) - 1):
        left = differences[i - 1]
        right = differences[i]
        if left * right <= 0.0:
            result.append(0.0)
        else:
            h0 = xs[i] - xs[i - 1]
            h1 = xs[i + 1] - xs[i]
            w0 = 2.0 * h1 + h0
            w1 = h1 + 2.0 * h0
            result.append((w0 + w1) / (w0 / left + w1 / right))
    result.append(differences[-1])
    return result


def hermite(xs, ys, slopes, t):
    if t <= xs[0]:
        return ys[0]
    if t >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if t <= xs[i + 1]:
            h = xs[i + 1] - xs[i]
            q = (t - xs[i]) / h
            q2 = q * q
            q3 = q2 * q
            return ((2 * q3 - 3 * q2 + 1) * ys[i] +
                    (q3 - 2 * q2 + q) * h * slopes[i] +
                    (-2 * q3 + 3 * q2) * ys[i + 1] +
                    (q3 - q2) * h * slopes[i + 1])
    return ys[-1]


DECK_SLOPES = slopes_for(STATION_S, DECK_WIDTHS)
DECK_SLOPES[-1] = -2.0

TIP = 18.46
AFT_RADIUS = 0.265
AFT_Y = 0.009
AFT_TANGENT = AFT_Y + AFT_RADIUS
AFT_X = 3.360 - AFT_RADIUS

WATERLINES = [
    (-0.130, 18.361, 0.000,
     (3.341, 3.380, 3.380, 3.377, 3.357, 3.266, 3.163, 2.934, 2.222),
     0.548, 0.167),
    (-0.400, 18.223, 0.000,
     (3.330, 3.370, 3.370, 3.360, 3.350, 3.250, 3.150, 2.880, 2.040),
     0.538, 0.159),
    (-0.800, 18.099, 0.010,
     (3.310, 3.350, 3.350, 3.350, 3.330, 3.240, 3.130, 2.860, 1.980),
     0.507, 0.147),
    (-1.200, 17.990, 0.195,
     (3.270, 3.320, 3.320, 3.320, 3.310, 3.220, 3.110, 2.810, 1.870),
     0.479, 0.137),
    (-1.600, 17.847, 0.408,
     (3.125, 3.210, 3.210, 3.210, 3.200, 3.110, 3.000, 2.690, 1.690),
     0.456, 0.125),
    (-2.000, 17.733, 0.612,
     (2.973, 3.070, 3.070, 3.060, 3.050, 2.960, 2.860, 2.540, 1.540),
     0.440, 0.116),
    (-2.245, 17.635, 0.742,
     (2.882, 2.986, 2.986, 2.979, 2.966, 2.876, 2.778, 2.458, 1.454),
     0.423, 0.111),
    (-2.400, 17.552, 0.827,
     (2.805, 2.920, 2.920, 2.920, 2.900, 2.820, 2.720, 2.400, 1.390),
     0.409, 0.104),
    (-2.473, 17.494, 0.865,
     (2.701, 2.822, 2.822, 2.813, 2.796, 2.715, 2.621, 2.289, 1.293),
     0.394, 0.098),
    (-2.526, 17.446, 0.897,
     (2.538, 2.650, 2.650, 2.642, 2.621, 2.547, 2.448, 2.119, 1.157),
     0.381, 0.093),
    (-2.563, 17.401, 0.924,
     (2.305, 2.411, 2.411, 2.405, 2.382, 2.301, 2.210, 1.894, 0.991),
     0.367, 0.087),
    (-2.591, 17.359, 0.945,
     (1.976, 2.076, 2.076, 2.067, 2.049, 1.975, 1.878, 1.591, 0.792),
     0.348, 0.080),
    (-2.611, 17.323, 0.958,
     (1.565, 1.645, 1.645, 1.636, 1.623, 1.554, 1.469, 1.224, 0.592),
     0.326, 0.075),
    (-2.626, 17.291, 0.967,
     (1.054, 1.121, 1.121, 1.114, 1.103, 1.048, 0.976, 0.795, 0.369),
     0.304, 0.070),
    (-2.634, 17.266, 0.973,
     (0.454, 0.491, 0.491, 0.486, 0.480, 0.450, 0.416, 0.334, 0.149),
     0.285, 0.063)
]

LINES = []
for z0, end, retreat, widths, f1, f2 in WATERLINES:
    xs = STATION_S + (TIP,)
    ws = widths + (widths[-1] * f1, widths[-1] * f2, 0.0)
    LINES.append((z0, end, retreat, xs, ws, slopes_for(xs, ws)))


def deck_half(s):
    if s >= TIP:
        return 0.0
    if s > 18.34:
        return 0.480 * sqrt(max(0.0, (TIP - s) / 0.12))
    return hermite(STATION_S, DECK_WIDTHS, DECK_SLOPES, s)


def plan_point(side, s):
    if s <= AFT_TANGENT:
        t = max(0.0, min(1.0, (s - AFT_Y) / AFT_RADIUS))
        a = math.acos(max(-1.0, min(1.0, 1.0 - t)))
        x = AFT_X + AFT_RADIUS * sin(a)
        return V((side * x, -s, 0.0)), V((side * sin(a), cos(a), 0.0))
    if s >= TIP - 1.0e-7:
        return V((0.0, -TIP, 0.0)), V((0.0, -1.0, 0.0))
    ds = min(0.001, (TIP - s) * 0.25)
    derivative = (deck_half(s + ds) - deck_half(s - ds)) / (2 * ds)
    return (V((side * deck_half(s), -s, 0.0)),
            V((side, derivative, 0.0)).normalized())


def nominal_height(s):
    return 0.940 + 0.490 * smoothstep(10.90, 16.94, s)


def cap_height(s):
    h = nominal_height(s)
    for station, bx, base, top in BITTS:
        d = abs(s - station)
        if d <= 0.2181:
            return base + 0.012
        if d < 0.335:
            return base + 0.012 + (h - base - 0.012) * (
                (d - 0.218) / 0.117)
    return h


def side_key(side, s):
    p, n = plan_point(side, s)
    return {"p": p, "n": n, "side": side, "s": s,
            "h": cap_height(s), "kind": "side"}


def stern_key(x):
    return {"p": V((x, -AFT_Y, 0.0)),
            "n": V((0.0, 1.0, 0.0)),
            "side": 0, "s": AFT_Y,
            "h": 0.94, "kind": "stern"}


def wall_point(key, z, offset=0.0):
    p, n = key["p"], key["n"]
    flare = 0.082 * smoothstep(16.08, TIP, key["s"]) * z / 1.43
    tumble = -0.004 * min(1.0, max(0.0, z / 0.65))
    return p + n * (offset + flare + tumble) + V((0.0, 0.0, z))


def lower_point(key, params):
    z, end, retreat, xs, widths, slopes = params
    s = key["s"]
    p = key["p"]
    side = key["side"]
    if side == 0:
        return V((p.x * widths[0] / 3.360, -AFT_Y - retreat, z))
    if s <= AFT_TANGENT:
        x = p.x * widths[0] / 3.360
    else:
        x = side * hermite(xs, widths, slopes, s)
    ls = s + retreat * (1.0 - smoothstep(AFT_Y, 2.60, s))
    if s > 17.04:
        ls = 17.04 + (s - 17.04) * (end - 17.04) / (TIP - 17.04)
    return V((x, -ls, z))


def surface_at(key, z):
    if z >= 0.0:
        return wall_point(key, z)
    previous_z = 0.0
    previous = key["p"].copy()
    for params in LINES:
        current_z = params[0]
        current = lower_point(key, params)
        if z >= current_z:
            t = (z - previous_z) / (current_z - previous_z)
            return previous.lerp(current, t)
        previous_z, previous = current_z, current
    return previous


# ---------------------------------------------------------------------------
# Opening boundaries and shared construction stations
# ---------------------------------------------------------------------------

SIDE_OPENINGS = [
    (round(s - 0.245, 5), round(s + 0.245, 5), "drain")
    for s in DRAINS
]
SIDE_OPENINGS.extend([
    (0.322, 0.721, "fairlead"),
    (17.260, 17.875, "bowpipe")
])

STERN_OPENINGS = [
    (-1.860, -1.235, "sternpipe"),
    (2.094, 2.782, "sternpipe")
]

station_set = {
    AFT_Y, 0.017, 0.039, 0.071, 0.112, 0.160,
    0.216, AFT_TANGENT,
    2.303, 3.330, 3.823, 4.924, 6.702,
    HOLD_S0, 8.341, HOLD_S1,
    11.690, 13.254, 13.741, 14.810,
    15.655, 16.040, 16.365, 17.220,
    18.040, 18.205, 18.340, 18.390,
    18.424, 18.447, 18.457, TIP
}

for a, b, kind in SIDE_OPENINGS:
    station_set.update((a, b))

for station, bx, base, top in BITTS:
    for d in (-0.335, -0.218, 0.218, 0.335):
        station_set.add(round(station + d, 5))

STATIONS = sorted(
    s for s in station_set
    if not any(a + 1.0e-6 < s < b - 1.0e-6
               for a, b, kind in SIDE_OPENINGS)
)

STERN_XS = [-1.980, -1.860, -1.235, 0.0,
            1.525, 2.094, 2.782, AFT_X]


def assemble_keys():
    keys = [stern_key(x) for x in STERN_XS]
    for s in STATIONS:
        if s > AFT_Y + 1.0e-7:
            keys.append(side_key(1, s))
    for s in reversed(STATIONS):
        if AFT_Y + 1.0e-7 < s < TIP - 1.0e-7:
            keys.append(side_key(-1, s))
    keys.append(stern_key(-AFT_X))
    keys.append(stern_key(-3.085))
    return keys


def opening_kind(a, b):
    if a["kind"] == "stern" and b["kind"] == "stern":
        lo, hi = sorted((a["p"].x, b["p"].x))
        for start, end, kind in STERN_OPENINGS:
            if abs(lo - start) < 1.0e-5 and abs(hi - end) < 1.0e-5:
                return kind
    if a["side"] == b["side"] and a["side"] != 0:
        lo, hi = sorted((a["s"], b["s"]))
        for start, end, kind in SIDE_OPENINGS:
            if abs(lo - start) < 1.0e-5 and abs(hi - end) < 1.0e-5:
                if kind == "bowpipe" and a["side"] < 0:
                    return "anchor"
                return kind
    return None


def opening_fan(corners, ring, samples, material, finish, detail):
    n = len(ring)
    for corner in range(4):
        c0 = corners[corner]
        c1 = corners[(corner + 1) % 4]
        first = corner * samples
        for j in range(samples - 1):
            face((c0, ring[first + j], ring[first + j + 1]),
                 material, finish, detail, True)
        last = first + samples - 1
        face((c0, c1, ring[(last + 1) % n], ring[last]),
             material, finish, detail, True)


def aperture_panel(a, b, outside, inside, kind, pipe_samples):
    length = (b["p"] - a["p"]).length
    drain = kind == "drain"
    anchor = kind == "anchor"

    if drain:
        center_z = 0.153
        samples = 3
        width = min(0.410, length * 0.880)
        height = 0.239
        radius = 0.061
        profiles = [
            (0.000,  0.000, 0.12),
            (0.006,  0.010, 0.44),
            (0.017,  0.012, 0.71),
            (0.026,  0.001, 0.66),
            (0.026, -0.053, 0.38),
            (0.018, -0.071, 0.55),
            (0.000, -0.066, 0.12)
        ]
    else:
        samples = pipe_samples
        if kind == "fairlead":
            center_z = 0.528
            width, height = min(0.352, length * 0.91), 0.258
        elif kind == "sternpipe":
            center_z = 0.508
            width, height = min(0.498, length * 0.86), 0.318
        elif anchor:
            center_z = 0.638
            width, height = min(0.733, length * 0.87), 0.896
        else:
            center_z = 0.713
            width, height = min(0.556, length * 0.83), 0.426

        if anchor:
            profiles = [
                (1.000,  0.000, 0.13),
                (0.978,  0.015, 0.53),
                (0.920,  0.023, 0.78),
                (0.865,  0.003, 0.50),
                (0.769, -0.079, 0.33),
                (0.615, -0.151, 0.43),
                (0.466, -0.167, 0.89),
                (0.388, -0.185, 0.97),
                (0.388, -0.231, 0.68),
                (0.470, -0.242, 0.74),
                (0.646, -0.204, 0.40),
                (0.855, -0.123, 0.32),
                (0.986, -0.074, 0.31),
                (1.000, -0.066, 0.12)
            ]
        else:
            profiles = [
                (1.000,  0.000, 0.12),
                (0.966,  0.014, 0.54),
                (0.880,  0.024, 0.81),
                (0.778,  0.023, 0.94),
                (0.688,  0.006, 0.90),
                (0.649, -0.025, 0.67),
                (0.679, -0.059, 0.63),
                (0.763, -0.082, 0.85),
                (0.890, -0.087, 0.61),
                (1.000, -0.066, 0.13)
            ]

    rings = []
    for size, offset, wear in profiles:
        if drain:
            coords = rounded_rect(width - 2 * size, height - 2 * size,
                                  radius - size, samples)
        else:
            coords = []
            for i in range(4 * samples):
                angle = PI + (i + 0.5) * TAU / (4 * samples)
                coords.append((width * 0.5 * size * cos(angle),
                               height * 0.5 * size * sin(angle)))

        ring = []
        for du, dz in coords:
            t = 0.5 + du / length
            z = center_z + dz
            pa = wall_point(a, z)
            pb = wall_point(b, z)
            normal = a["n"].lerp(b["n"], t).normalized()
            pos = pa.lerp(pb, t)

            # The cast hawse surrounds follow the rounded bow shoulder.
            if kind in ("bowpipe", "anchor"):
                st = a["s"] + (b["s"] - a["s"]) * t
                curved = side_key(a["side"], st)
                pos = wall_point(curved, z)
                normal = curved["n"]

            local_wear = wear
            if not drain:
                local_wear *= 0.83 + 0.17 * max(0.0, -dz / (height * 0.5))
            ring.append(vertex(pos + normal * offset, local_wear))
        rings.append(ring)

    opening_fan(outside, rings[0], samples, SHELL, 0, 0.60)
    opening_fan(inside, rings[-1], samples, DECK, 2, 1.0)

    for i in range(len(rings) - 1):
        if drain:
            mat, finish = (SHELL, 9) if i < 3 else (DECK, 9)
            if i == 3:
                mat, finish = SHELL, 7
        elif anchor:
            if i <= 2:
                mat, finish = SHELL, 9
            elif i <= 5:
                mat, finish = SHELL, 4
            elif i <= 8:
                mat, finish = SHELL, 7 if i == 7 else 5
            else:
                mat, finish = DECK, 9
        else:
            mat, finish = (SHELL, 9) if i < 5 else (DECK, 9)
            if i in (4, 5):
                mat, finish = SHELL, 7
        bridge(rings[i], rings[i + 1], mat, finish,
               0.95 if not drain else 0.88, True)


# ---------------------------------------------------------------------------
# Hull skin and the open hold
# ---------------------------------------------------------------------------

def bridge_reduced(previous, current, selected,
                   material, finish, detail):
    # A coarser lower waterline retains the shared upper boundary.
    count = len(previous)
    for i, start in enumerate(selected):
        end = selected[(i + 1) % len(selected)]
        indices = [previous[start]]
        k = start
        while k != end:
            k = (k + 1) % count
            indices.append(previous[k])
        indices.extend((current[(i + 1) % len(current)], current[i]))
        face(indices, material, finish, detail, True)


def lower_selection(keys):
    result = []
    last = None
    for i, key in enumerate(keys):
        s = key["s"]
        keep = (
            key["side"] == 0 or
            s <= 0.81 or
            s >= 13.65 or
            abs(s - 1.245) < 0.001 or
            abs(s - 2.405) < 0.001
        )
        if last is None or key["side"] != last["side"]:
            keep = True
        elif abs(s - last["s"]) >= 0.94:
            keep = True
        if keep:
            result.append(i)
            last = key
    return result


def make_lower_hull(keys):
    previous = [k["ob"] for k in keys]
    selected = lower_selection(keys)
    reduced_keys = [keys[i] for i in selected]

    for index, params in enumerate(LINES):
        z = params[0]
        chosen = keys if index == 0 else reduced_keys
        current = [vertex(lower_point(k, params), 0.055)
                   for k in chosen]
        detail = 0.50 if z > -0.60 else (0.27 if z > -1.5 else 0.17)
        if index == 1:
            bridge_reduced(previous, current, selected,
                           SHELL, 0, detail)
        else:
            bridge(previous, current, SHELL, 0, detail, True)
        previous = current

    # A planar garboard closes the lower skin inside the keel bar.
    face(previous, SHELL, 0, 0.15, False)


def hold_cavity(top_ring, fractions):
    # The boundary is shared with the deck. The first return exposes
    # the actual cut plate thickness, followed by the supporting collar.
    def loop_at(x0, x1, s0, s1, z, wear):
        result = [vertex((x0, -s0, z), wear)]
        result.append(vertex((x1, -s0, z), wear))
        for t in fractions[1:]:
            result.append(vertex((x1, -(s0 + (s1 - s0) * t), z), wear))
        result.append(vertex((x0, -s1, z), wear))
        for t in reversed(fractions[1:-1]):
            result.append(vertex((x0, -(s0 + (s1 - s0) * t), z), wear))
        return result

    cut = loop_at(HOLD_X0, HOLD_X1, HOLD_S0, HOLD_S1, -0.014, 0.55)
    bridge(top_ring, cut, DECK, 15, 1.0, False)

    collar = loop_at(HOLD_X0 - 0.009, HOLD_X1 + 0.009,
                     HOLD_S0 - 0.009, HOLD_S1 + 0.009, -0.026, 0.36)
    bridge(cut, collar, DECK, 15, 1.0, False)

    neck = loop_at(HOLD_X0 - 0.009, HOLD_X1 + 0.009,
                   HOLD_S0 - 0.009, HOLD_S1 + 0.009, -0.164, 0.16)
    bridge(collar, neck, DECK, 14, 0.86, False)

    # The underside opens into the full-sized hold, well below the deck.
    overhead = loop_at(-2.895, 2.895, 5.82, 11.78, -0.164, 0.08)
    bridge(neck, overhead, DECK, 14, 0.32, False)

    wall_bottom = loop_at(-2.835, 2.835, 5.88, 11.72, -1.925, 0.10)
    bridge(overhead, wall_bottom, DECK, 14, 0.30, False)

    chine = loop_at(-2.638, 2.638, 6.045, 11.555, -2.204, 0.12)
    bridge(wall_bottom, chine, DECK, 14, 0.25, False)

    bottom = loop_at(-2.380, 2.380, 6.20, 11.40, -2.295, 0.13)
    bridge(chine, bottom, DECK, 14, 0.25, False)
    face(bottom, DECK, 14, 0.25, False)


def make_deck(keys):
    lookup = {}
    for i, key in enumerate(keys):
        if key["side"] != 0:
            lookup[(key["side"], round(key["s"], 6))] = i

    matching = []
    for s in STATIONS:
        k = round(s, 6)
        if (1, k) in lookup and (-1, k) in lookup and s >= 0.322:
            matching.append((s, lookup[(1, k)], lookup[(-1, k)]))

    _, i0, j0 = matching[0]
    aft = [keys[i]["ib"] for i in range(i0, -1, -1)]
    aft.extend((keys[0]["ob"], keys[-1]["ob"]))
    aft.extend(keys[i]["ib"] for i in range(len(keys) - 1, j0 - 1, -1))
    face(aft, DECK, 1, 1.0, False)

    opening_rows = {}
    for s, right, left in matching:
        if HOLD_S0 - 1.0e-6 <= s <= HOLD_S1 + 1.0e-6:
            opening_rows[round(s, 6)] = (
                vertex((HOLD_X0, -s, 0.0), 0.42),
                vertex((HOLD_X1, -s, 0.0), 0.42)
            )

    for row0, row1 in zip(matching, matching[1:]):
        s0, a, b = row0
        s1, c, d = row1
        ka, kb = round(s0, 6), round(s1, 6)
        r0 = keys[a]["ib"]
        l0 = keys[b]["ib"]
        r1 = keys[c]["ib"]
        l1 = keys[d]["ib"]

        if ka in opening_rows and kb in opening_rows:
            left0, right0 = opening_rows[ka]
            left1, right1 = opening_rows[kb]
            face((r0, r1, right1, right0), DECK, 1, 1.0, False)
            face((left0, left1, l1, l0), DECK, 1, 1.0, False)
        elif kb in opening_rows:
            left1, right1 = opening_rows[kb]
            face((r0, r1, right1, left1, l1, l0),
                 DECK, 1, 1.0, False)
        elif ka in opening_rows:
            left0, right0 = opening_rows[ka]
            face((r0, r1, l1, l0, left0, right0),
                 DECK, 1, 1.0, False)
        else:
            face((r0, r1, l1, l0), DECK, 1, 1.0, False)

    _, a, b = matching[-1]
    face([keys[i]["ib"] for i in range(a, b + 1)],
         DECK, 1, 1.0, False)

    row_stations = sorted(opening_rows)
    if (abs(row_stations[0] - HOLD_S0) > 1.0e-6 or
            abs(row_stations[-1] - HOLD_S1) > 1.0e-6):
        raise RuntimeError("Hold opening station mismatch")

    # Traversal around the exact 0.78 by 1.10 metre clear opening.
    opening = [opening_rows[row_stations[0]][0],
               opening_rows[row_stations[0]][1]]
    opening.extend(opening_rows[st][1] for st in row_stations[1:])
    opening.append(opening_rows[row_stations[-1]][0])
    opening.extend(opening_rows[st][0]
                   for st in reversed(row_stations[1:-1]))

    fractions = [(st - HOLD_S0) / (HOLD_S1 - HOLD_S0)
                 for st in row_stations]
    hold_cavity(opening, fractions)


def make_hold_rim():
    # The inner vertical surface is exactly on the requested cut line.
    # All of the rim lies outside the clear aperture.
    cx, cy = -1.57, -8.67
    width, length = 0.780, 1.100

    def rectangle(outset, z, wear):
        hx = width * 0.5 + outset
        hy = length * 0.5 + outset
        return [vertex((cx + dx * hx, cy + dy * hy, z), wear)
                for dx, dy in ((-1, 1), (1, 1), (1, -1), (-1, -1))]

    sections = [
        (0.0000, 0.0000, 0.53),
        (0.0000, 0.0140, 0.78),
        (0.0028, 0.0180, 0.91),
        (0.0220, 0.0180, 0.79),
        (0.0260, 0.0145, 0.64),
        (0.0260, 0.0035, 0.39),
        (0.0310, 0.0005, 0.28),
        (0.0310, -0.0070, 0.15),
        (0.0030, -0.0070, 0.18),
        (0.0030, 0.0000, 0.31)
    ]

    rings = [rectangle(d, z, wear) for d, z, wear in sections]
    for i in range(len(rings)):
        bridge(rings[i], rings[(i + 1) % len(rings)],
               DECK, 13, 1.0, False)

    # The welded collar supports the edge beneath the deck plate.
    for x in (HOLD_X0 - 0.028, HOLD_X1 + 0.028):
        box((x, cy, -0.102), (0.053, 1.195, 0.166),
            DECK, 16, 0.65, 0.30)
    for y in (-HOLD_S0 + 0.028, -HOLD_S1 - 0.028):
        box((cx, y, -0.105), (0.843, 0.052, 0.160),
            DECK, 16, 0.65, 0.30)


def make_hold_frames():
    # Structural members visible through the uncovered hold.
    for s in (6.37, 7.46, 9.87, 10.97):
        for side in (-1, 1):
            box((side * 2.839, -s, -1.048),
                (0.116, 0.076, 1.793),
                DECK, 16, 0.28, 0.21)
            box((side * 2.775, -s, -1.045),
                (0.033, 0.142, 1.783),
                DECK, 16, 0.28, 0.28)

    for s in (7.845, 9.505):
        box((0.0, -s, -0.211), (5.792, 0.080, 0.110),
            DECK, 16, 0.37, 0.24)
        box((0.0, -s, -0.266), (5.782, 0.127, 0.024),
            DECK, 16, 0.37, 0.28)

    for x in (-1.72, -0.56, 0.56, 1.72):
        box((x, -8.80, -2.276), (0.104, 5.19, 0.055),
            DECK, 16, 0.25, 0.26)


def make_hull(keys, pipe_samples):
    for key in keys:
        top = key["h"] - 0.049
        key["ob"] = vertex(wall_point(key, 0.0), 0.12)
        key["ib"] = vertex(wall_point(key, 0.0, -0.066), 0.16)
        key["ot"] = vertex(wall_point(key, top), 0.23)
        key["it"] = vertex(wall_point(key, top, -0.066), 0.26)

    make_lower_hull(keys)

    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        outside = [a["ob"], b["ob"], b["ot"], a["ot"]]
        inside = [a["ib"], b["ib"], b["it"], a["it"]]
        kind = opening_kind(a, b)
        if kind:
            aperture_panel(a, b, outside, inside, kind, pipe_samples)
        else:
            face(outside, SHELL, 0, 0.55, True)
            face(inside, DECK, 2, 1.0, True)
        face((a["ot"], b["ot"], b["it"], a["it"]),
             DECK, 3, 1.0, False)

    for key in (keys[0], keys[-1]):
        face((key["ob"], key["ib"], key["it"], key["ot"]),
             SHELL, 9, 1.0, False)

    make_deck(keys)
    make_hold_rim()
    make_hold_frames()


# ---------------------------------------------------------------------------
# Rolled gunwale, rubbing bars and stem
# ---------------------------------------------------------------------------

def make_cap(keys, full):
    if full:
        profile = [
            (-0.117, -0.047, 0.29),
            (-0.109, -0.067, 0.34),
            (-0.088, -0.078, 0.23),
            (-0.005, -0.078, 0.25),
            (0.016, -0.065, 0.50),
            (0.025, -0.044, 0.72),
            (0.021, -0.023, 0.83),
            (0.007, -0.008, 0.92),
            (-0.013, 0.000, 0.91),
            (-0.077, 0.000, 0.88),
            (-0.100, -0.008, 0.94),
            (-0.114, -0.024, 0.85)
        ]
    else:
        profile = [
            (-0.117, -0.045, 0.38),
            (-0.102, -0.071, 0.31),
            (-0.007, -0.077, 0.24),
            (0.019, -0.063, 0.52),
            (0.025, -0.038, 0.80),
            (0.008, -0.009, 0.92),
            (-0.013, 0.000, 0.91),
            (-0.078, 0.000, 0.87),
            (-0.106, -0.012, 0.91)
        ]

    rings = []
    for key in keys:
        h = key["h"]
        rings.append([
            vertex(wall_point(key, h + dz, offset), wear)
            for offset, dz, wear in profile
        ])
    solid_loft(rings, SHELL, 3, 1.0, True)


def guard_keys(keys, upper):
    selected = []
    for key in keys:
        s = key["s"]
        if key["side"] == 0 or s < 0.31 or s > 13.0:
            selected.append(key)
        elif (not selected or
              selected[-1]["side"] != key["side"] or
              abs(s - selected[-1]["s"]) >= (0.62 if upper else 0.90)):
            selected.append(key)
    return selected


def make_guards(keys):
    section = [
        (-0.017, 0.006, 0.11),
        (0.033, 0.013, 0.39),
        (0.065, 0.003, 0.72),
        (0.085, -0.025, 0.93),
        (0.085, -0.084, 0.88),
        (0.066, -0.117, 0.68),
        (0.026, -0.137, 0.31),
        (-0.022, -0.140, 0.10)
    ]

    rings = []
    for key in guard_keys(keys, True):
        scale = 1.0 - 0.57 * smoothstep(16.8, TIP, key["s"])
        if key["side"] == 0:
            scale = 0.35
        ring = []
        for offset, z, wear in section:
            p = surface_at(key, z)
            delta = offset if offset < 0.0 else offset * scale
            ring.append(vertex(p + key["n"] * delta, wear))
        rings.append(ring)
    for a, b in zip(rings, rings[1:] + rings[:1]):
        bridge(a, b, SHELL, 4, 0.72, True)

    lower = [
        (-0.024, 0.038, 0.11),
        (0.027, 0.044, 0.46),
        (0.051, 0.023, 0.84),
        (0.054, -0.022, 0.82),
        (0.027, -0.045, 0.49),
        (-0.024, -0.039, 0.11)
    ]

    path = []
    for side in (-1, 1):
        seq = [key for key in guard_keys(keys, False)
               if key["side"] == side and key["s"] <= 16.40]
        seq.sort(key=lambda k: k["s"], reverse=(side == -1))
        if side == 1:
            path.extend([stern_key(-AFT_X), stern_key(-1.6),
                         stern_key(0.0), stern_key(1.6), stern_key(AFT_X)])
        path.extend(seq)

    rings = []
    for key in path:
        s = key["s"]
        taper = 1.0 - 0.82 * smoothstep(14.88, 16.40, s)
        if key["side"] == 0:
            taper *= 0.50
        zc = -0.544 + 0.113 * smoothstep(12.4, 16.4, s)
        ring = []
        for offset, dz, wear in lower:
            z = zc + dz * (0.55 + 0.45 * taper)
            p = surface_at(key, z)
            delta = offset if offset < 0.0 else offset * taper
            ring.append(vertex(p + key["n"] * delta, wear))
        rings.append(ring)
    solid_loft(rings, SHELL, 4, 0.43, True)


def make_keel():
    profile = [
        (1.025, -2.651, 1.071, -2.568, 0.087),
        (1.150, -2.682, 1.170, -2.562, 0.094),
        (1.475, -2.690, 1.475, -2.561, 0.098),
        (4.800, -2.690, 4.800, -2.560, 0.098),
        (9.300, -2.690, 9.300, -2.560, 0.098),
        (13.44, -2.690, 13.44, -2.560, 0.098),
        (15.95, -2.690, 15.95, -2.560, 0.094),
        (16.84, -2.690, 16.81, -2.551, 0.091),
        (17.19, -2.682, 17.13, -2.535, 0.087),
        (17.34, -2.644, 17.24, -2.507, 0.083),
        (17.46, -2.558, 17.32, -2.456, 0.079),
        (17.595, -2.396, 17.442, -2.329, 0.074),
        (17.733, -2.085, 17.573, -2.031, 0.068),
        (17.886, -1.600, 17.726, -1.555, 0.064),
        (18.024, -1.200, 17.864, -1.154, 0.061),
        (18.135, -0.800, 17.974, -0.752, 0.059),
        (18.259, -0.400, 18.100, -0.348, 0.058),
        (18.402, -0.132, 18.244, -0.078, 0.057),
        (18.496, 0.005, 18.344, 0.062, 0.056),
        (18.520, 0.375, 18.398, 0.385, 0.056),
        (18.548, 0.820, 18.426, 0.828, 0.056),
        (18.574, 1.225, 18.452, 1.231, 0.056),
        (18.586, 1.390, 18.464, 1.390, 0.056)
    ]
    rings = []
    for so, zo, si, zi, width in profile:
        outer = V((0.0, -so, zo))
        inner = V((0.0, -si, zi))
        ring = []
        for across, t, wear in (
            (-0.78, 0.00, 0.80), (0.78, 0.00, 0.80),
            (1.00, 0.12, 0.63), (1.00, 0.83, 0.32),
            (0.80, 1.00, 0.12), (-0.80, 1.00, 0.12),
            (-1.00, 0.83, 0.32), (-1.00, 0.12, 0.63)
        ):
            p = outer.lerp(inner, t)
            p.x = width * across
            ring.append(vertex(p, wear))
        rings.append(ring)
    solid_loft(rings, SHELL, 0, 0.40, True)


# ---------------------------------------------------------------------------
# Welded bulwark stays and reinforcing plates
# ---------------------------------------------------------------------------

def bracket_web(key, depth, z0, z1, width):
    n = key["n"]
    tangent = V((-n.y, n.x, 0.0))
    h = z1 - z0

    path = [
        (0.048, z0),
        (depth, z0),
        (depth, z0 + 0.071 * h),
        (0.103, z0 + 0.365 * h),
        (0.096, z1 - 0.105 * h),
        (0.116, z1 - 0.035 * h),
        (0.116, z1),
        (0.048, z1)
    ]

    a, b = [], []
    for inset, z in path:
        c = wall_point(key, z, -inset)
        a.append(c - tangent * (width * 0.5))
        b.append(c + tangent * (width * 0.5))
    prism(a, b, DECK, 11, 1.0, 0.51)


def make_stays():
    for side in (-1, 1):
        for s in DRAINS:
            key = side_key(side, s)
            n = key["n"]
            tangent = V((-n.y, n.x, 0.0))
            top = cap_height(s) - 0.055
            lower = 0.279

            bracket_web(key, 0.118, lower - 0.007, top, 0.030)
            c = wall_point(key, (lower + top) * 0.5, -0.100)
            oriented_box(c, n, tangent, (0, 0, 1),
                         (0.017, 0.073, top - lower + 0.016),
                         DECK, 11, 1.0, 0.59)

            for delta in (-0.222, 0.222):
                foot = side_key(side, s + delta)
                nn = foot["n"]
                tt = V((-nn.y, nn.x, 0.0))
                c = wall_point(foot, 0.139, -0.078)
                oriented_box(c, nn, tt, (0, 0, 1),
                             (0.045, 0.036, 0.290),
                             DECK, 11, 1.0, 0.45)

            c = wall_point(key, 0.280, -0.078)
            oriented_box(c, n, tangent, (0, 0, 1),
                         (0.044, 0.477, 0.033),
                         DECK, 11, 1.0, 0.46)

        for s in (0.802, 13.310, 16.095, 18.022):
            key = side_key(side, s)
            bracket_web(key, 0.119, -0.005,
                        cap_height(s) - 0.055, 0.027)

    for x in (-0.950, 0.47, 1.695, 2.944):
        bracket_web(stern_key(x), 0.116, -0.005, 0.884, 0.030)


def side_doubler(side, s0, s1, z0, z1, thickness):
    cut = min(0.075, (s1 - s0) * 0.14, (z1 - z0) * 0.16)
    outline = [
        (s0 + cut, z0), (s1 - cut, z0),
        (s1, z0 + cut), (s1, z1 - cut),
        (s1 - cut, z1), (s0 + cut, z1),
        (s0, z1 - cut), (s0, z0 + cut)
    ]
    rings = []
    for offset, inset, wear in (
        (-0.009, 0.000, 0.10),
        (thickness - 0.004, 0.000, 0.48),
        (thickness, 0.005, 0.60),
        (thickness, 0.030, 0.14)
    ):
        ring = []
        for s, z in outline:
            ss = s + inset * (1.0 if s < (s0 + s1) * 0.5 else -1.0)
            zz = z + inset * (1.0 if z < (z0 + z1) * 0.5 else -1.0)
            key = side_key(side, ss)
            ring.append(vertex(surface_at(key, zz) + key["n"] * offset,
                               wear))
        rings.append(ring)
    solid_loft(rings, SHELL, 10, 0.72, False)


def make_reinforcement():
    for side in (-1, 1):
        side_doubler(side, 0.786, 1.388, 0.325, 0.731, 0.017)
        side_doubler(side, 2.938, 3.964, 0.037, 0.794, 0.019)
        side_doubler(side, 4.612, 5.135, 0.050, 0.756, 0.016)

        for s in (0.865, 3.062, 3.846):
            key = side_key(side, s)
            n = key["n"]
            t = V((-n.y, n.x, 0.0))
            if s == 0.865:
                path = [
                    (-0.059, -0.485), (0.059, -0.485),
                    (0.059, -0.090), (-0.059, -0.090)
                ]
            else:
                path = [
                    (-0.069, -0.485), (0.069, -0.485),
                    (0.069, 0.433), (0.045, 0.553),
                    (-0.045, 0.553), (-0.069, 0.433)
                ]
            back, front = [], []
            for u, z in path:
                p = surface_at(key, z) + t * u
                back.append(p - n * 0.012)
                depth = 0.024 if z > 0.0 else 0.045
                front.append(p + n * depth)
            prism(back, front, SHELL, 4, 0.62, 0.77)


# ---------------------------------------------------------------------------
# Paired mooring bitts
# ---------------------------------------------------------------------------

def make_bitts(segments):
    for side in (-1, 1):
        for station, bx, base, top in BITTS:
            inner = bx - 0.087
            limits = []
            for s in (station - 0.205, station + 0.205):
                key = side_key(side, s)
                outer = abs(wall_point(key, base, -0.039).x)
                limits.append(max(bx + 0.082, outer))

            outline = [
                (side * inner, -(station - 0.205)),
                (side * limits[0], -(station - 0.205)),
                (side * limits[1], -(station + 0.205)),
                (side * inner, -(station + 0.205))
            ]

            bottom = [(x, y, base - 0.027) for x, y in outline]
            upper = [(x, y, base + 0.018) for x, y in outline]
            prism(bottom, upper, DECK, 5, 1.0, 0.59)

            for ds in (-0.144, 0.144):
                s = station + ds
                key = side_key(side, s)
                wall_x = abs(wall_point(key, base - 0.085, -0.049).x)
                inner_x = bx - 0.050
                outer_x = max(wall_x, bx + 0.043)
                section = [
                    (side * inner_x, base - 0.016),
                    (side * outer_x, base - 0.016),
                    (side * outer_x, base - 0.154),
                    (side * (outer_x - 0.024), base - 0.154)
                ]
                a = [(x, -s - 0.010, z) for x, z in section]
                b = [(x, -s + 0.010, z) for x, z in section]
                prism(a, b, DECK, 11, 1.0, 0.47)

            for ds in (-0.120, 0.120):
                s = station + ds
                profile = [
                    (base + 0.009, 0.066, 0.19),
                    (base + 0.023, 0.066, 0.49),
                    (base + 0.032, 0.056, 0.63),
                    (top - 0.043, 0.055, 0.77),
                    (top - 0.034, 0.060, 0.88),
                    (top - 0.029, 0.072, 0.91),
                    (top - 0.022, 0.075, 0.97),
                    (top - 0.008, 0.075, 0.96),
                    (top, 0.066, 0.86)
                ]
                lathe((side * bx, -s, 0.0), (0, 0, 1),
                      profile, segments, DECK, 5, 1.0, 5, PI / segments)


# ---------------------------------------------------------------------------
# Flush access covers and fixed deck hardware
# ---------------------------------------------------------------------------

def hatch_assembly(cx, cy, width, length, samples):
    radius = 0.058 if width > 0.5 else 0.033

    sections = [
        (0.000, -0.020, 0.10),
        (0.000, 0.006, 0.48),
        (0.005, 0.011, 0.72),
        (0.015, 0.011, 0.61),
        (0.020, 0.005, 0.29),
        (0.020, -0.020, 0.10)
    ]

    rings = []
    for inset, z, wear in sections:
        path = rounded_rect(width - 2 * inset, length - 2 * inset,
                            max(0.008, radius - inset), samples)
        rings.append([vertex((cx + a, cy + b, z), wear)
                      for a, b in path])

    for i in range(len(rings)):
        finish = 7 if i in (3, 4) else 11
        bridge(rings[i], rings[(i + 1) % len(rings)],
               DECK, finish, 1.0, True)

    bevel_plate(cx, cy, width - 0.046, length - 0.046,
                -0.015, 0.010, max(0.014, radius - 0.018),
                0.004, DECK, 8, 1.0, samples, 0.59)

    outer = rounded_rect(width - 0.038, length - 0.038,
                         max(0.009, radius - 0.019), samples)
    inner = rounded_rect(width - 0.052, length - 0.052,
                         max(0.007, radius - 0.026), samples)
    gasket = []
    for path, z in ((outer, -0.008), (outer, 0.004),
                    (inner, 0.004), (inner, -0.008)):
        gasket.append([vertex((cx + a, cy + b, z), 0.045)
                       for a, b in path])
    for i in range(4):
        bridge(gasket[i], gasket[(i + 1) % 4],
               DECK, 7, 1.0, False)


def deck_dog(cx, cy, large, segments):
    width = 0.157 if large else 0.151
    lathe((cx, cy, 0), (0, 0, 1),
          [(0.004, 0.026, 0.21),
           (0.015, 0.026, 0.63),
           (0.018, 0.021, 0.69)],
          segments, DECK, 5, 1.0)

    bevel_plate(cx, cy, width, 0.054, 0.013, 0.024,
                0.017, 0.003, DECK, 5, 1.0, 2, 0.85)

    lathe((cx, cy, 0), (0, 0, 1),
          [(0.021, 0.015, 0.48),
           (0.028, 0.015, 0.78)],
          6, DECK, 12, 1.0, 12, PI / 6.0)


def hatch_hinge(cx, cy, segments):
    box((cx, cy, 0.009), (0.063, 0.108, 0.016),
        DECK, 11, 1.0, 0.56)
    cylinder((cx, cy - 0.048, 0.017),
             (cx, cy + 0.048, 0.017),
             0.010, segments, DECK, 5, 1.0, 0.80)


def make_deck_access(samples, hinge_segments):
    for cx, cy, width, length in HATCHES:
        hatch_assembly(cx, cy, width, length, samples)
        dog_distance = (1.19 if width > 1.0 else
                        0.43 if width > 0.5 else 0.095)

        for sign in (-1, 1):
            deck_dog(cx, cy + sign * dog_distance,
                     width > 0.5, max(6, hinge_segments))

        if width > 0.5:
            for sign in (-1, 1):
                hatch_hinge(cx - width * 0.5 + 0.016,
                            cy + sign * length * 0.30,
                            hinge_segments)
        else:
            hatch_hinge(cx - width * 0.5 + 0.018, cy,
                        hinge_segments)

    # Interrupted wear runners retain their original positions. The inner
    # runner lands outside the clear edge of the hold opening.
    for x in (-2.02, -3.14):
        for i in range(11):
            y = -1.0 - 0.91 * i
            box((x, y, 0.001), (0.050, 0.680, 0.012),
                DECK, 9, 1.0, 0.76)


# ---------------------------------------------------------------------------
# Resolution and actual fasteners
# ---------------------------------------------------------------------------

def reset_geometry():
    global triangles
    verts.clear()
    faces.clear()
    face_data.clear()
    wear_data.clear()
    triangles = 0


def build_geometry(config):
    reset_geometry()
    bitt_segments, pipe_samples, hatch_samples, hinge_segments, full_cap = config
    keys = assemble_keys()
    make_hull(keys, pipe_samples)
    make_cap(keys, full_cap)
    make_guards(keys)
    make_keel()
    make_stays()
    make_reinforcement()
    make_bitts(bitt_segments)
    make_deck_access(hatch_samples, hinge_segments)


def bolt_head(center, axis, radius, height, material=DECK,
              detail=1.0, phase=0.0):
    lathe(center, axis,
          [(-0.003, radius, 0.27),
           (height - 0.002, radius, 0.64),
           (height, radius * 0.82, 0.78)],
          6, material, 12, detail, 12, phase)


def shelf_fasteners():
    for station, bx, base, top in BITTS:
        for ds in (-0.172, 0.172):
            for side in (-1, 1):
                bolt_head((side * (bx - 0.061),
                           -station - ds, base + 0.017),
                          (0, 0, 1), 0.0125, 0.009,
                          DECK, 1.0, random.uniform(0.0, PI / 3.0))


def doubler_fasteners():
    for s, z in (
        (3.012, 0.112), (3.887, 0.112),
        (3.012, 0.711), (3.887, 0.711),
        (4.684, 0.126), (5.065, 0.126),
        (4.684, 0.679), (5.065, 0.679)
    ):
        for side in (-1, 1):
            key = side_key(side, s)
            p = surface_at(key, z) + key["n"] * 0.016
            bolt_head(p, key["n"], 0.017, 0.009,
                      SHELL, 0.68, random.uniform(0.0, PI / 3.0))


def optional_fasteners():
    # Paired fasteners are installed only as complete fitting sets.
    for cx, cy, width, length in HATCHES:
        if triangles + 128 > LIMIT:
            break
        for dx in (-1, 1):
            for dy in (-1, 1):
                bolt_head((cx + dx * (width * 0.5 - 0.054),
                           cy + dy * (length * 0.5 - 0.054), 0.008),
                          (0, 0, 1), 0.012, 0.007,
                          DECK, 1.0, random.uniform(0.0, PI / 3.0))

    for station, bx, base, top in BITTS:
        if triangles + 64 > LIMIT:
            break
        for side in (-1, 1):
            bolt_head((side * (bx - 0.054), -station, base + 0.017),
                      (0, 0, 1), 0.012, 0.008,
                      DECK, 1.0, random.uniform(0.0, PI / 3.0))

    for s, z in ((3.449, 0.716), (4.874, 0.680),
                 (1.066, 0.652), (1.066, 0.399)):
        if triangles + 64 > LIMIT:
            break
        for side in (-1, 1):
            key = side_key(side, s)
            p = surface_at(key, z) + key["n"] * 0.016
            bolt_head(p, key["n"], 0.015, 0.008,
                      SHELL, 0.68, random.uniform(0.0, PI / 3.0))


# Reserve the full set of mooring-shelf and reinforcement fasteners.
# Each bevelled hexagonal head uses 32 triangles.
RESERVE = (20 + 16) * 32

configurations = [
    (20, 6, 4, 12, True),
    (18, 6, 4, 12, True),
    (18, 5, 4, 10, True),
    (16, 5, 4, 10, True),
    (16, 5, 3, 10, True),
    (16, 4, 3, 10, True),
    (15, 4, 3, 10, True),
    (14, 4, 3, 10, True),
    (14, 4, 3, 8, True),
    (14, 4, 3, 8, False),
    (13, 4, 3, 8, False),
    (12, 4, 3, 8, False),
    (12, 4, 2, 8, False),
    (11, 4, 2, 8, False),
    (10, 4, 2, 8, False),
    (10, 3, 2, 8, False),
    (10, 3, 2, 6, False),
    (9, 3, 2, 6, False),
    (8, 3, 2, 6, False)
]

selected_config = None

for config in configurations:
    build_geometry(config)
    if triangles + RESERVE <= LIMIT:
        selected_config = config
        break

if selected_config is None:
    # Keep every opening and load-bearing component if a lower resolution
    # allocation is required.
    for config in reversed(configurations):
        build_geometry(config)
        if triangles <= LIMIT:
            selected_config = config
            break

if selected_config is None:
    raise RuntimeError("Unable to meet the hull triangle budget")

if triangles + 20 * 32 <= LIMIT:
    shelf_fasteners()

if triangles + 16 * 32 <= LIMIT:
    doubler_fasteners()

optional_fasteners()

if triangles > LIMIT:
    raise RuntimeError("Triangle limit exceeded during construction")


# ---------------------------------------------------------------------------
# Final mesh and baking attributes
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronHull")
mesh.from_pydata(verts, [], faces)
mesh.materials.append(shell_material)
mesh.materials.append(deck_material)
mesh.update(calc_edges=True)

mesh.attributes.new("detail", "FLOAT", "FACE")
mesh.attributes.new("finish", "FLOAT", "FACE")
mesh.attributes.new("abrasion", "FLOAT", "POINT")

mesh.attributes["detail"].data.foreach_set(
    "value", [d[2] for d in face_data]
)
mesh.attributes["finish"].data.foreach_set(
    "value", [d[1] for d in face_data]
)
mesh.attributes["abrasion"].data.foreach_set("value", wear_data)

mesh.polygons.foreach_set("material_index", [d[0] for d in face_data])
mesh.polygons.foreach_set("use_smooth", [d[3] for d in face_data])

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Every shell return, cast fitting, collar and reinforcement is closed.
bad_edges = [e for e in bm.edges if len(e.link_faces) != 2]
if bad_edges:
    count = len(bad_edges)
    bm.free()
    raise RuntimeError("Unclosed mesh edges in HeronHull: %d" % count)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Correct the signed volume of each connected solid independently.
# The deck opening and hold lining belong to the main hull component.
unvisited = set(bm.faces)

while unvisited:
    first = unvisited.pop()
    component = [first]
    pending = [first]

    while pending:
        f = pending.pop()
        for e in f.edges:
            for adjacent in e.link_faces:
                if adjacent in unvisited:
                    unvisited.remove(adjacent)
                    pending.append(adjacent)
                    component.append(adjacent)

    origin = component[0].verts[0].co.copy()
    volume6 = 0.0
    for f in component:
        points = [v.co - origin for v in f.verts]
        a = points[0]
        for i in range(1, len(points) - 1):
            volume6 += a.dot(points[i].cross(points[i + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

finish_layer = bm.faces.layers.float.get("finish")

for e in bm.edges:
    if len(e.link_faces) != 2:
        e.smooth = False
        continue

    a, b = e.link_faces

    if not a.smooth or not b.smooth:
        e.smooth = False
        continue

    angle = e.calc_face_angle(0.0)
    threshold = math.radians(48.0)

    if finish_layer is not None:
        fa = round(a[finish_layer])
        fb = round(b[finish_layer])

        if fa == 0 and fb == 0:
            threshold = math.radians(55.0)
        elif fa in (3, 4, 5, 7, 9) and fb in (3, 4, 5, 7, 9):
            threshold = math.radians(63.0)
        elif fa == 12 or fb == 12:
            threshold = math.radians(38.0)

        if fa == 1 or fb == 1:
            threshold = math.radians(12.0)

        if fa in (13, 14, 15, 16) or fb in (13, 14, 15, 16):
            threshold = math.radians(29.0)

        if a.material_index != b.material_index and angle > math.radians(31.0):
            threshold = math.radians(31.0)

    e.smooth = angle < threshold

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final triangulation exceeds 30,000 triangles")

if mesh.attributes.get("detail") is None:
    raise RuntimeError("Missing face-domain detail attribute")

if mesh.attributes["detail"].domain != "FACE":
    raise RuntimeError("Incorrect detail attribute domain")

# Verify that no main-deck triangle crosses the clear hold aperture.
# The deck tiles immediately adjacent to the opening share its cut boundary.
finish_values = mesh.attributes["finish"].data

for tri in mesh.loop_triangles:
    poly = mesh.polygons[tri.polygon_index]
    if poly.material_index != DECK:
        continue
    if abs(finish_values[tri.polygon_index].value - 1.0) > 0.01:
        continue

    coords = [mesh.vertices[i].co for i in tri.vertices]
    center = (coords[0] + coords[1] + coords[2]) / 3.0

    if (HOLD_X0 + 0.0001 < center.x < HOLD_X1 - 0.0001 and
            -HOLD_S1 + 0.0001 < center.y < -HOLD_S0 - 0.0001 and
            abs(center.z) < 0.0001):
        raise RuntimeError("Deck polygon obstructs the open hold")

obj = bpy.data.objects.new("HeronHull", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
