import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(18629)

# HeronRescue
# Static fabrication in the original vessel coordinate system.
# Dimensions are metres. The ship supplies the hull, deck and adjoining
# rail beneath the independently mounted post.
# Material frequencies are tuned for one shared 1024 texture set.

OLD = {
    "stiles": (
        (0.07, 0.54, 2.97),
        [(-2.13, 0.04, -0.47), (-3.13, 0.04, -0.47)]
    ),
    "gate": (
        (1.00, 0.12, 0.76),
        [(-2.63, -0.08, 0.40)]
    ),
    "rungs": (
        (1.00, 0.06, 0.06),
        [
            (-2.63, 0.28, -1.93),
            (-2.63, 0.28, -1.59),
            (-2.63, 0.28, -1.25),
            (-2.63, 0.28, -0.91),
            (-2.63, 0.28, -0.58),
            (-2.63, 0.28, -0.24),
            (-2.63, 0.28, 0.10),
        ]
    ),
    "post": (
        (0.05, 0.05, 1.47),
        [(-1.71, -0.07, 1.49)]
    ),
}

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

GATE_SIZE, gate_centres = OLD["gate"]
GX, GY, GZ = gate_centres[0]
GW, GD, GH = GATE_SIZE
LEFT = GX - GW * 0.5
RIGHT = GX + GW * 0.5

STILE_SIZE, stile_centres = OLD["stiles"]
RUNG_SIZE, rung_centres = OLD["rungs"]
RUNG_W, RUNG_D, RUNG_H = RUNG_SIZE
RUNG_Y = rung_centres[0][1]
WATERLINE = -1.0

RAIL_R = STILE_SIZE[0] * 0.5
RETURN_Y = -0.194
TOP_Z = stile_centres[0][2] + STILE_SIZE[2] * 0.5 - RAIL_R
BEND_R = 0.158
BEND_Z = TOP_Z - BEND_R

HINGE_Z = (0.163, 0.637)
LATCH_Z = 0.462
HINGE_BOLT_X = (LEFT + 0.096, LEFT + 0.211)
LATCH_BOLT_X = (-2.416, -2.240)
LATCH_BOLT_Z = (LATCH_Z - 0.045, LATCH_Z + 0.045)

STANDOFF_Z = [
    (rung_centres[0][2] + rung_centres[1][2]) * 0.5,
    (rung_centres[3][2] + rung_centres[4][2]) * 0.5,
    (rung_centres[5][2] + rung_centres[6][2]) * 0.5,
]

POST_SIZE, POST_CENTRES = OLD["post"]
POST_X, POST_Y, POST_Z = POST_CENTRES[0]
POST_BASE = POST_Z - POST_SIZE[2] * 0.5

TRI_LIMIT = 12000

PANEL = 0
BLUE = 1
RAIL = 2
RUNG = 3
FITTING = 4
BOLT = 5
GREASE = 6
POST = 7

# ---------------------------------------------------------------------
# Procedural marine finishes.
#
# All texture position inputs use the ship's metre coordinates.
# edge_wear describes exposed fabrication edges.
# joint_bias describes sheltered roots, shoulders and seams.
# stock_coord supplies signed local plate coordinates for formed pieces.
# Only the four requested Principled inputs receive shading information.
# ---------------------------------------------------------------------

materials = []


def make_finish(name, kind, base, metal, rough):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)
    mat.metallic = metal
    mat.roughness = rough

    tree = mat.node_tree
    tree.nodes.clear()
    nodes = tree.nodes
    links = tree.links

    def node(node_type, label=""):
        n = nodes.new(node_type)
        if label:
            n.label = label
        return n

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

    def op(operation, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp
        put(a, n.inputs[0])
        if b is not None:
            put(b, n.inputs[1])
        return n.outputs[0]

    def add(a, b):
        if isinstance(a, (int, float)) and a == 0:
            return b
        if isinstance(b, (int, float)) and b == 0:
            return a
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def mul(a, b):
        if isinstance(a, (int, float)):
            if a == 0:
                return 0.0
            if a == 1:
                return b
        if isinstance(b, (int, float)):
            if b == 0:
                return 0.0
            if b == 1:
                return a
        return op("MULTIPLY", a, b)

    def div(a, b):
        return op("DIVIDE", a, b)

    def minimum(a, b):
        return op("MINIMUM", a, b)

    def maximum(a, b):
        return op("MAXIMUM", a, b)

    def absolute(a):
        return op("ABSOLUTE", a)

    def square(a):
        return mul(a, a)

    def root(a):
        return op("SQRT", a)

    def distance2(a, b):
        return root(add(square(a), square(b)))

    def inv(a):
        return sub(1.0, a)

    def sat(a):
        return op("MULTIPLY", a, 1.0, True)

    def ramp(a, low, high):
        n = node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        put(a, n.inputs[0])
        put(low, n.inputs[1])
        put(high, n.inputs[2])
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def near(a, start, end):
        return inv(ramp(absolute(a), start, end))

    def band(a, center, start, end):
        return near(sub(a, center), start, end)

    def maximum_list(values):
        values = list(values)
        result = values[0]
        for value in values[1:]:
            result = maximum(result, value)
        return result

    def minimum_list(values):
        values = list(values)
        result = values[0]
        for value in values[1:]:
            result = minimum(result, value)
        return result

    def closest(a, values):
        return minimum_list(absolute(sub(a, value)) for value in values)

    def blend(factor, a, b):
        if isinstance(factor, (int, float)) and factor == 0:
            return a
        n = node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        n.use_clamp = False
        put(factor, n.inputs[0])
        put(a, n.inputs[1])
        put(b, n.inputs[2])
        return n.outputs[0]

    def lerp(factor, a, b):
        return add(a, mul(factor, sub(b, a)))

    def vec(operation, a, b):
        n = node("ShaderNodeVectorMath")
        n.operation = operation
        put(a, n.inputs[0])
        put(b, n.inputs[1])
        return n.outputs[0]

    def split_vector(a):
        n = node("ShaderNodeSeparateXYZ")
        put(a, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def attribute(name):
        n = node("ShaderNodeAttribute", name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n

    def noise(coord, scale, detail=3.0, persistence=0.62, distortion=0.0):
        n = node("ShaderNodeTexNoise", "Metre-scale surface variation")
        n.noise_dimensions = '3D'
        put(coord, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = persistence
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def shade(rgb, amount):
        return tuple(min(1.0, c * amount) for c in rgb)

    coordinate = node("ShaderNodeTexCoord", "Vessel coordinates")
    co = coordinate.outputs["Object"]
    px, py, pz = split_vector(co)

    geo = node("ShaderNodeNewGeometry", "Unperturbed surface")
    nx, ny, nz = split_vector(geo.outputs["Normal"])

    edge = attribute("edge_wear").outputs["Fac"]
    joint = attribute("joint_bias").outputs["Fac"]

    # Coarse changes remain readable after the shared 1024 bake.
    cloud = noise(co, 2.15, 3.8, 0.61, 0.17)
    coat = noise(co, 6.8, 4.2, 0.66, 0.26)
    broken = noise(co, 23.0, 3.8, 0.65, 0.19)
    tooth = noise(co, 71.0, 3.1, 0.67, 0.12)
    fine = noise(co, 186.0, 2.2, 0.62, 0.06)

    vertical = vec("MULTIPLY", co, (1.0, 1.0, 0.105))
    runoff = noise(vertical, 45.0, 3.0, 0.61, 0.24)

    long_vertical = vec("MULTIPLY", co, (1.0, 1.0, 0.24))
    flow = noise(long_vertical, 12.5, 3.5, 0.63, 0.32)

    horizontal = vec("MULTIPLY", co, (0.105, 0.85, 1.90))
    scratches = noise(horizontal, 81.0, 2.3, 0.60, 0.12)

    cloud_signed = sub(cloud, 0.5)
    coat_signed = sub(coat, 0.5)
    broken_signed = sub(broken, 0.5)
    tooth_signed = sub(tooth, 0.5)
    fine_signed = sub(fine, 0.5)

    exposure = add(
        mul(cloud, 0.48),
        add(mul(coat, 0.34), mul(broken, 0.18))
    )

    pigment = blend(
        ramp(exposure, 0.27, 0.73),
        shade(base, 0.79),
        shade(base, 1.18)
    )

    chalk = mul(
        ramp(add(mul(cloud, 0.72), mul(coat, 0.28)), 0.38, 0.68),
        0.235
    )

    if kind in {"panel", "paint"}:
        pigment = blend(chalk, pigment, (0.092, 0.149, 0.211))
    elif kind in {"rail", "post"}:
        pigment = blend(chalk, pigment, (0.645, 0.630, 0.553))

    pigment = blend(
        mul(ramp(broken, 0.32, 0.69), 0.075),
        pigment, shade(base, 0.66)
    )

    # Physical masks. Corrosion is enabled by actual construction details.
    risk = mul(edge, 0.34)
    trap = mul(joint, 0.64)
    run_mask = 0.0
    stain = 0.0
    polish = 0.0
    weld = 0.0
    hollow = 0.0
    groove = 0.0
    plate_rub = 0.0
    boot = 0.0
    grit = 0.0

    def leak(x, z, width, length, drift, strength=1.0):
        # A heavy origin under the fixing, narrowing into separate
        # capillary trails. Downward distance is measured in ship Z.
        down = sub(z, pz)
        progress = sat(div(down, length))
        start = ramp(down, -0.012, 0.006)
        fade = inv(ramp(down, length * 0.23, length))

        wander = add(
            mul(sub(flow, 0.5), width * 0.64),
            mul(broken_signed, width * 0.30)
        )
        center = add(
            x,
            add(mul(progress, drift), mul(progress, wander))
        )
        dx = absolute(sub(px, center))

        taper = mul(width, sub(1.0, mul(progress, 0.78)))
        d = div(dx, taper)

        wash = inv(ramp(d, 0.08, 1.32))
        core = inv(ramp(d, 0.04, 0.42))
        thread = ramp(runoff, 0.32, 0.67)

        body = add(mul(wash, 0.54), mul(core, 0.46))
        body = mul(body, add(0.36, mul(thread, 0.64)))
        body = mul(body, mul(start, fade))

        halo_distance = distance2(
            sub(px, x), mul(sub(pz, z), 1.15)
        )
        halo = mul(
            inv(ramp(halo_distance, width * 0.46, width * 1.38)),
            0.67
        )
        return mul(maximum(body, halo), strength)

    def roller_patch(x, z, half_w, half_h, slope, softness):
        # Soft-edged overlapping roller work in slightly different paint.
        local_x = sub(px, x)
        local_z = sub(sub(pz, z), mul(local_x, slope))

        dx = sub(absolute(local_x), half_w)
        dz = sub(absolute(local_z), half_h)

        outside = distance2(maximum(dx, 0.0), maximum(dz, 0.0))
        inside = minimum(maximum(dx, dz), 0.0)
        field = add(outside, inside)
        field = add(field, mul(coat_signed, 0.044))
        field = add(field, mul(broken_signed, 0.016))
        field = add(field, mul(sub(flow, 0.5), 0.014))

        return inv(ramp(field, -softness, softness))

    if kind == "panel":
        ax = absolute(sub(px, GX))
        az = absolute(sub(pz, GZ))

        # Rounded rectangular distance to the formed perimeter.
        qx = sub(ax, 0.458)
        qz = sub(az, 0.338)
        outer = distance2(maximum(qx, 0.0), maximum(qz, 0.0))
        inner = minimum(maximum(qx, qz), 0.0)
        margin = sub(0.042, add(outer, inner))

        shoulder = absolute(sub(margin, 0.0515))
        border = inv(ramp(margin, 0.005, 0.029))
        inner_seam = inv(ramp(shoulder, 0.002, 0.018))
        broad_seam = inv(ramp(shoulder, 0.009, 0.035))

        # Heat-set skin, with a gentle dish between concealed support ribs.
        face_mask = ramp(absolute(ny), 0.37, 0.92)
        field_mask = mul(face_mask, ramp(margin, 0.060, 0.086))

        frame_distance = closest(
            px, (GX - 0.431, GX - 0.151, GX + 0.128, GX + 0.431)
        )
        cell_x = ramp(frame_distance, 0.004, 0.138)
        cell_z = ramp(sub(0.318, az), 0.003, 0.253)

        hollow = mul(
            mul(field_mask, mul(cell_x, cell_z)),
            add(-1.20, mul(cloud_signed, 0.55))
        )

        # Rolled paint survives in a few broad maintenance patches.
        patch_a = roller_patch(-2.795, 0.485, 0.130, 0.115, 0.045, 0.019)
        patch_b = roller_patch(-2.494, 0.262, 0.106, 0.067, -0.036, 0.014)
        patch_c = roller_patch(-2.556, 0.573, 0.166, 0.048, 0.025, 0.018)

        front = ramp(sub(GY, py), -0.008, 0.010)
        repaint = maximum(
            mul(front, maximum(mul(patch_a, 0.60), mul(patch_b, 0.48))),
            mul(inv(front), mul(patch_c, 0.51))
        )
        repaint = mul(repaint, field_mask)

        roller_grain = noise(
            vec("MULTIPLY", co, (1.0, 1.0, 0.19)),
            29.0, 2.5, 0.60
        )
        new_paint = blend(
            ramp(roller_grain, 0.31, 0.68),
            (0.015, 0.046, 0.092),
            (0.024, 0.070, 0.130)
        )
        pigment = blend(repaint, pigment, new_paint)

        lower = inv(ramp(pz, 0.038, 0.156))
        corners = mul(
            ramp(ax, 0.360, 0.482),
            ramp(az, 0.246, 0.366)
        )

        edge_damage = maximum(
            mul(border, add(0.55, mul(coat, 0.45))),
            mul(inner_seam, 0.68)
        )
        risk = maximum_list((
            mul(edge, 0.45),
            edge_damage,
            mul(corners, 0.82),
            mul(lower, mul(broad_seam, 0.94))
        ))

        trap = maximum_list((
            mul(broad_seam, 0.53),
            mul(lower, 0.73),
            mul(corners, 0.54)
        ))

        # A shallow weld toe and an irregular raised bead, entirely baked.
        seam_d = add(
            sub(margin, 0.054),
            add(mul(broken_signed, 0.0025), mul(tooth_signed, 0.0018))
        )
        bead = near(seam_d, 0.0013, 0.0056)
        toe = band(absolute(seam_d), 0.0064, 0.0004, 0.0029)

        weld = mul(
            bead,
            add(0.77, add(mul(tooth_signed, 0.44), mul(fine_signed, 0.20)))
        )
        groove = mul(toe, 0.27)

        # The underside of the horizontal return collects dirty water.
        lower_channel = mul(
            near(sub(pz, 0.073), 0.005, 0.025),
            inv(ramp(ax, 0.427, 0.471))
        )
        trap = maximum(trap, mul(lower_channel, 0.92))

        source_masks = []
        for hz in HINGE_Z:
            for bx in HINGE_BOLT_X:
                source_masks.append(leak(
                    bx, hz - 0.004,
                    random.uniform(0.013, 0.021),
                    random.uniform(0.124, 0.262),
                    random.uniform(-0.009, 0.009),
                    random.uniform(0.60, 0.96)
                ))

            source_masks.append(leak(
                LEFT + 0.047,
                hz - 0.035,
                random.uniform(0.017, 0.025),
                random.uniform(0.095, 0.194),
                random.uniform(-0.006, 0.010),
                0.91
            ))

        for bx in LATCH_BOLT_X:
            for bz in LATCH_BOLT_Z:
                source_masks.append(leak(
                    bx, bz - 0.003,
                    random.uniform(0.009, 0.016),
                    random.uniform(0.078, 0.189),
                    random.uniform(-0.006, 0.008),
                    random.uniform(0.48, 0.88)
                ))

        source_masks.append(leak(
            -2.283, LATCH_Z - 0.060,
            0.018, 0.211, -0.007, 0.76
        ))

        source_masks.append(leak(
            -2.972, 0.735,
            0.012, 0.159, 0.005, 0.55
        ))

        source_masks.append(leak(
            -2.358, 0.731,
            0.010, 0.115, -0.005, 0.42
        ))

        run_mask = mul(maximum_list(source_masks), face_mask)

        # Local corrosion begins immediately around the through-bolts.
        hinge_dx = closest(px, HINGE_BOLT_X)
        hinge_dz = closest(pz, HINGE_Z)
        latch_dx = closest(px, LATCH_BOLT_X)
        latch_dz = closest(pz, LATCH_BOLT_Z)

        hinge_halo = inv(ramp(
            distance2(hinge_dx, hinge_dz), 0.012, 0.038
        ))
        latch_halo = inv(ramp(
            distance2(latch_dx, latch_dz), 0.009, 0.030
        ))
        risk = maximum(
            risk, mul(maximum(hinge_halo, latch_halo), 0.87)
        )

        hinge_shadow = mul(
            inv(ramp(hinge_dz, 0.033, 0.061)),
            mul(
                ramp(px, LEFT - 0.015, LEFT + 0.032),
                inv(ramp(px, LEFT + 0.215, LEFT + 0.280))
            )
        )
        latch_shadow = mul(
            inv(ramp(absolute(sub(px, -2.328)), 0.107, 0.142)),
            inv(ramp(absolute(sub(pz, LATCH_Z)), 0.059, 0.092))
        )
        trap = maximum(
            trap, mul(front, mul(maximum(hinge_shadow, latch_shadow), 0.57))
        )

        stain = mul(
            mul(broad_seam, ramp(runoff, 0.36, 0.64)),
            0.23
        )

        plate_rub = mul(
            ramp(pz, 0.676, 0.775),
            mul(border, ramp(coat, 0.40, 0.67))
        )
        polish = mul(plate_rub, 0.23)

    if kind in {"paint", "fitting"}:
        stock = attribute("stock_coord").outputs["Vector"]
        su, sv, stock_mask = split_vector(stock)

        local_u = absolute(su)
        local_v = absolute(sv)
        perimeter = maximum(local_u, local_v)
        plate_edge = mul(
            stock_mask, ramp(perimeter, 0.76, 0.997)
        )
        stock_corner = mul(
            stock_mask,
            mul(ramp(local_u, 0.58, 0.96), ramp(local_v, 0.58, 0.98))
        )

        plate_low = mul(stock_mask, inv(ramp(sv, -0.94, -0.41)))
        plate_interior = mul(stock_mask, inv(ramp(perimeter, 0.71, 0.98)))

        # Slight oil-canning in the flat parts of stamped and welded stock.
        hollow = mul(
            plate_interior,
            mul(
                mul(inv(square(su)), inv(square(sv))),
                add(-0.31, mul(coat_signed, 0.15))
            )
        )

        risk = maximum_list((
            mul(edge, 0.63),
            mul(plate_edge, 0.84),
            mul(stock_corner, 0.90),
            mul(joint, 0.94)
        ))
        trap = maximum_list((
            mul(joint, 0.87),
            mul(stock_corner, 0.36),
            mul(plate_low, 0.40)
        ))

        # Weld signatures follow actual shoulders and plate intersections.
        weld = mul(
            mul(joint, 0.38),
            add(0.58, mul(tooth, 0.68))
        )

        if kind == "paint":
            rail_offset = absolute(sub(absolute(sub(px, GX)), 0.5))
            mount_height = closest(pz, STANDOFF_Z)
            boss_d = distance2(rail_offset, mount_height)
            boss_weld = mul(
                band(boss_d, 0.039, 0.0015, 0.0068),
                near(sub(py, 0.003), 0.004, 0.019)
            )
            weld = maximum(weld, mul(boss_weld, 0.93))
            risk = maximum(risk, boss_weld)

            deck_zone = mul(
                inv(ramp(pz, 0.022, 0.140)),
                inv(ramp(py, -0.142, -0.090))
            )
            post_zone = mul(
                inv(ramp(absolute(sub(px, POST_X)), 0.041, 0.083)),
                inv(ramp(absolute(sub(pz, POST_BASE)), 0.024, 0.070))
            )
            feet = maximum(deck_zone, post_zone)

            risk = maximum(risk, mul(feet, 0.94))
            trap = maximum(trap, mul(feet, 0.81))

            hinge_zone = mul(
                inv(ramp(absolute(sub(px, LEFT)), 0.046, 0.092)),
                inv(ramp(closest(pz, HINGE_Z), 0.052, 0.083))
            )
            dog_zone = mul(
                inv(ramp(absolute(sub(px, RIGHT)), 0.048, 0.095)),
                inv(ramp(absolute(sub(pz, LATCH_Z)), 0.042, 0.088))
            )
            risk = maximum(
                risk, mul(maximum(hinge_zone, dog_zone), 0.90)
            )

            # Standoff mounting bolt bleed.
            mount_bolt_height = closest(
                pz,
                [z + side * 0.054 for z in STANDOFF_Z for side in (-1, 1)]
            )
            bolt_d = distance2(rail_offset, mount_bolt_height)
            bolt_ring = mul(
                inv(ramp(bolt_d, 0.011, 0.025)),
                near(sub(py, 0.002), 0.005, 0.027)
            )
            risk = maximum(risk, bolt_ring)
            trap = maximum(trap, mul(bolt_ring, 0.65))

            stain = mul(
                mul(plate_low, ramp(runoff, 0.27, 0.69)),
                0.34
            )

        else:
            # Zinc fittings oxidise at contact shoulders and under washers.
            risk = mul(risk, 0.82)
            hinge_area = mul(
                inv(ramp(absolute(sub(px, LEFT)), 0.060, 0.280)),
                inv(ramp(closest(pz, HINGE_Z), 0.044, 0.084))
            )
            latch_area = mul(
                inv(ramp(absolute(sub(pz, LATCH_Z)), 0.033, 0.098)),
                ramp(px, -2.485, -2.405)
            )

            bearing = maximum(hinge_area, latch_area)
            risk = maximum(risk, mul(bearing, mul(joint, 0.98)))
            trap = maximum(trap, mul(bearing, mul(joint, 0.91)))

            polish = mul(
                mul(edge, bearing),
                mul(ramp(coat, 0.36, 0.69), 0.54)
            )

            fastening_runs = []
            for hz in HINGE_Z:
                for bx in HINGE_BOLT_X:
                    fastening_runs.append(
                        leak(bx, hz, 0.012, 0.046, 0.002, 0.61)
                    )
            for bx in LATCH_BOLT_X:
                for bz in LATCH_BOLT_Z:
                    fastening_runs.append(
                        leak(bx, bz, 0.009, 0.035, -0.002, 0.48)
                    )

            run_mask = mul(maximum_list(fastening_runs), stock_mask)

    if kind == "rail":
        # Separation of the outboard climbing rail and the inboard return.
        outboard = ramp(py, 0.110, 0.231)
        inboard = inv(ramp(py, -0.165, -0.060))
        upright = inv(ramp(pz, BEND_Z - 0.035, BEND_Z + 0.080))

        dx_rail = sub(absolute(sub(px, GX)), 0.50)
        inside_rail = inv(ramp(dx_rail, -0.020, 0.014))

        rung_height = closest(pz, [r[2] for r in rung_centres])
        rung_distance = distance2(sub(py, RUNG_Y), rung_height)

        socket_root = mul(
            mul(inside_rail, outboard),
            band(rung_distance, 0.0350, 0.002, 0.015)
        )

        stand_height = closest(pz, STANDOFF_Z)
        stand_shoulder = mul(
            outboard,
            band(stand_height, 0.045, 0.001, 0.016)
        )

        left_side = inv(ramp(px, GX - 0.22, GX + 0.22))
        hinge_height = closest(pz, HINGE_Z)

        hinge_shoulder = mul(
            mul(inboard, left_side),
            band(hinge_height, 0.068, 0.002, 0.023)
        )
        hinge_root = mul(
            mul(inboard, left_side),
            inv(ramp(hinge_height, 0.046, 0.096))
        )
        latch_root = mul(
            mul(inboard, inv(left_side)),
            inv(ramp(absolute(sub(pz, LATCH_Z)), 0.040, 0.084))
        )

        foot = mul(
            inboard,
            inv(ramp(pz, 0.083, 0.208))
        )
        foot_rim = mul(
            inboard, band(pz, 0.091, 0.002, 0.019)
        )

        lower_cap = mul(
            outboard,
            inv(ramp(pz, -1.963, -1.915))
        )

        risk = maximum_list((
            mul(socket_root, 0.84),
            mul(stand_shoulder, 0.92),
            hinge_shoulder,
            mul(hinge_root, 0.85),
            mul(latch_root, 0.86),
            mul(foot, 0.92),
            foot_rim,
            mul(lower_cap, 0.73),
            mul(joint, 0.85)
        ))

        trap = maximum_list((
            mul(stand_shoulder, 0.61),
            mul(socket_root, 0.65),
            mul(foot, 0.67),
            mul(hinge_shoulder, 0.82),
            mul(latch_root, 0.57)
        ))

        weld = mul(
            socket_root,
            add(0.65, mul(tooth_signed, 0.52))
        )

        # Rust flows below individual clamps, aligned with gravity.
        clamp_runs = []
        for sx, sy, sz in stile_centres:
            for z in STANDOFF_Z:
                clamp_runs.append(leak(
                    sx + random.uniform(-0.021, 0.022),
                    z - 0.043,
                    random.uniform(0.009, 0.017),
                    random.uniform(0.092, 0.224),
                    random.uniform(-0.006, 0.006),
                    random.uniform(0.44, 0.78)
                ))

        return_runs = []
        for hz in HINGE_Z:
            return_runs.append(leak(
                LEFT + random.uniform(-0.016, 0.016),
                hz - 0.063,
                random.uniform(0.011, 0.021),
                random.uniform(0.106, 0.199),
                random.uniform(-0.006, 0.006),
                0.93
            ))
        return_runs.append(leak(
            RIGHT + 0.009, LATCH_Z - 0.050,
            0.015, 0.131, -0.004, 0.74
        ))

        run_mask = maximum(
            mul(outboard, maximum_list(clamp_runs)),
            mul(inboard, maximum_list(return_runs))
        )

        # Long stretches of old, largely intact zinc-coloured enamel.
        side_weather = mul(
            mul(upright, ramp(flow, 0.51, 0.69)),
            ramp(cloud, 0.43, 0.70)
        )
        risk = maximum(risk, mul(side_weather, 0.47))

        # Polishing concentrates around the two handholds and exposed
        # portions of the outboard uprights.
        crown = ramp(pz, 0.678, 0.949)
        grip = mul(outboard, ramp(pz, -0.185, 0.590))

        contact = maximum(crown, mul(grip, 0.52))
        hand_breakup = ramp(
            add(
                mul(coat, 0.46),
                add(mul(broken, 0.38), mul(tooth, 0.16))
            ),
            0.355, 0.655
        )
        outside_arc = add(
            0.48,
            mul(maximum(absolute(nx), maximum(nz, 0.0)), 0.52)
        )

        polish = mul(
            mul(contact, hand_breakup),
            mul(outside_arc, 0.92)
        )
        polish = mul(polish, inv(mul(risk, 0.65)))

        plate_rub = mul(contact, 0.65)

    if kind == "post":
        base_contact = inv(ramp(
            sub(pz, POST_BASE), 0.110, 0.244
        ))
        seam = band(
            sub(pz, POST_BASE), 0.120, 0.002, 0.018
        )
        top_edge = ramp(pz, 2.132, 2.150)

        risk = maximum_list((
            mul(base_contact, 0.78),
            seam,
            mul(top_edge, 0.73),
            mul(joint, 0.84)
        ))
        trap = mul(base_contact, 0.59)

        run_mask = leak(
            POST_X + 0.009, 2.147,
            0.008, 0.150, -0.003, 0.41
        )
        stain = mul(
            mul(base_contact, ramp(runoff, 0.30, 0.70)),
            0.40
        )

    if kind == "rung":
        x_from_center = absolute(sub(px, GX))
        end_distance = sub(0.5, x_from_center)
        nearest_socket = inv(ramp(end_distance, 0.054, 0.135))

        weld = mul(
            band(end_distance, 0.056, 0.001, 0.006),
            add(0.68, mul(tooth_signed, 0.45))
        )
        risk = mul(nearest_socket, 0.87)
        trap = mul(nearest_socket, 0.67)

        # Boot soles progressively burnish the centre of each rung.
        # A different contact pattern develops at each climbing height.
        uneven_center = add(
            sub(px, GX),
            add(mul(cloud_signed, 0.120), mul(coat_signed, 0.038))
        )
        central_span = inv(ramp(
            absolute(uneven_center), 0.152, 0.406
        ))

        upper_arc = ramp(nz, -0.47, 0.73)
        boot_tracks = noise(
            vec("MULTIPLY", co, (1.0, 0.28, 0.62)),
            8.4, 3.3, 0.65, 0.13
        )
        wear_breakup = add(
            0.64, mul(ramp(boot_tracks, 0.29, 0.68), 0.36)
        )

        boot = mul(
            central_span,
            mul(add(0.20, mul(upper_arc, 0.80)), wear_breakup)
        )
        polish = mul(boot, 0.97)

        # Coarse thermally sprayed grip wears down at the tread crown.
        grit_field = add(mul(tooth, 0.61), mul(fine, 0.39))
        grit = ramp(grit_field, 0.373, 0.629)
        aggregate = blend(
            grit,
            (0.068, 0.079, 0.074),
            (0.271, 0.298, 0.278)
        )
        pigment = blend(0.59, pigment, aggregate)
        plate_rub = boot

    if kind == "bolt":
        risk = maximum(mul(joint, 0.88), mul(edge, 0.39))
        trap = mul(joint, 0.78)

        # A small highlight survives on spanner flats and handled hardware.
        handled = mul(
            inv(ramp(absolute(sub(pz, LATCH_Z)), 0.044, 0.164)),
            mul(
                ramp(px, -2.492, -2.410),
                inv(ramp(px, -2.210, -2.130))
            )
        )

        polish = mul(
            mul(edge, add(0.12, mul(handled, 0.72))),
            ramp(broken, 0.29, 0.71)
        )

    if kind == "grease":
        risk = 0.0
        trap = 0.0
        polish = 0.0

    # -----------------------------------------------------------------
    # Layered coating failure.
    # The noise only breaks up masks tied to real sources of damage.
    # -----------------------------------------------------------------

    risk = sat(risk)
    trap = sat(trap)
    run_mask = sat(run_mask)
    polish = sat(polish)

    failure_noise = add(
        add(mul(coat, 0.30), mul(broken, 0.43)),
        mul(tooth, 0.27)
    )

    local_damage = add(
        failure_noise,
        add(mul(risk, 0.315), mul(cloud_signed, 0.088))
    )

    failure_allowance = ramp(risk, 0.065, 0.46)

    primer_mask = mul(
        failure_allowance,
        ramp(local_damage, 0.644, 0.758)
    )
    chips = mul(
        failure_allowance,
        ramp(local_damage, 0.720, 0.833)
    )

    rust_texture = add(
        add(mul(coat, 0.43), mul(broken, 0.37)),
        mul(tooth, 0.20)
    )

    old_oxide = blend(
        ramp(rust_texture, 0.32, 0.64),
        (0.033, 0.012, 0.005),
        (0.145, 0.043, 0.014)
    )
    oxide = blend(
        ramp(add(rust_texture, mul(tooth_signed, 0.29)), 0.509, 0.705),
        old_oxide,
        (0.315, 0.105, 0.026)
    )

    primer = blend(
        ramp(broken, 0.29, 0.68),
        (0.111, 0.058, 0.032),
        (0.239, 0.142, 0.074)
    )

    dark_steel = blend(
        ramp(add(mul(broken, 0.65), mul(fine, 0.35)), 0.29, 0.71),
        (0.099, 0.119, 0.117),
        (0.285, 0.310, 0.294)
    )

    bright_steel = blend(
        ramp(add(mul(tooth, 0.46), mul(broken, 0.54)), 0.28, 0.72),
        (0.310, 0.354, 0.350),
        (0.604, 0.639, 0.618)
    )

    oxidation = ramp(
        add(
            add(mul(coat, 0.56), mul(broken, 0.44)),
            add(mul(trap, 0.24), mul(risk, 0.12))
        ),
        0.456, 0.691
    )

    if kind in {"panel", "paint", "rail", "post"}:
        color = blend(mul(primer_mask, 0.81), pigment, primer)

        undercoat = blend(oxidation, dark_steel, oxide)
        color = blend(chips, color, undercoat)

        metallic = lerp(chips, metal, mul(inv(oxidation), 0.76))
        roughness = lerp(
            chips, rough, add(0.43, mul(oxidation, 0.36))
        )
    elif kind == "grease":
        color = blend(
            ramp(broken, 0.27, 0.72),
            (0.010, 0.013, 0.011),
            (0.044, 0.042, 0.028)
        )
        metallic = 0.29
        roughness = add(0.205, mul(tooth, 0.135))
        chips = 0.0
    else:
        exposed_rust = mul(
            mul(chips, oxidation),
            0.78 if kind == "fitting" else 0.62
        )

        color = blend(exposed_rust, pigment, oxide)
        metallic = lerp(exposed_rust, metal, 0.045)
        roughness = lerp(exposed_rust, rough, 0.77)
        chips = exposed_rust

    # Iron leaching stains intact paint below a fixing without removing it.
    wash_color = blend(
        ramp(add(mul(runoff, 0.66), mul(coat, 0.34)), 0.31, 0.68),
        (0.066, 0.023, 0.009),
        (0.228, 0.073, 0.020)
    )

    leaching = sat(add(mul(run_mask, 0.83), stain))
    color = blend(leaching, color, wash_color)
    metallic = mul(metallic, inv(mul(leaching, 0.92)))
    roughness = lerp(leaching, roughness, 0.655)

    # Greasy deposits and fish grime settle in sheltered joints.
    dirt_texture = add(
        mul(coat, 0.46),
        add(mul(broken, 0.33), mul(runoff, 0.21))
    )
    grime = mul(
        trap,
        add(0.17, mul(ramp(dirt_texture, 0.33, 0.70), 0.52))
    )

    grime_color = blend(
        ramp(dirt_texture, 0.31, 0.68),
        (0.011, 0.017, 0.014),
        (0.061, 0.055, 0.031)
    )
    color = blend(grime, color, grime_color)
    roughness = lerp(grime, roughness, 0.54)
    metallic = mul(metallic, inv(mul(grime, 0.70)))

    scratch_mask = mul(
        mul(ramp(scratches, 0.605, 0.741), ramp(coat, 0.36, 0.65)),
        mul(plate_rub, 0.53)
    )

    if kind != "grease":
        color = blend(scratch_mask, color, dark_steel)
        metallic = lerp(scratch_mask, metallic, 0.71)

        color = blend(polish, color, bright_steel)
        metallic = lerp(polish, metallic, 0.885)

        if kind == "rung":
            roughness = lerp(polish, roughness, 0.315)
        else:
            roughness = lerp(polish, roughness, 0.264)

    # -----------------------------------------------------------------
    # Salt, splash, wetting and marine growth.
    # -----------------------------------------------------------------

    tide = add(
        sub(pz, WATERLINE),
        add(mul(cloud_signed, 0.176), mul(broken_signed, 0.054))
    )

    tide_band = near(tide, 0.012, 0.152)
    splash = inv(ramp(tide, 0.052, 1.410))
    underwater = inv(ramp(tide, -0.089, 0.028))

    salt_noise = add(
        add(mul(broken, 0.48), mul(tooth, 0.31)),
        mul(runoff, 0.21)
    )
    salt_source = maximum_list((
        mul(tide_band, 0.92),
        mul(trap, 0.63),
        mul(splash, 0.31),
        mul(joint, 0.54)
    ))

    salt = mul(
        mul(salt_source, ramp(salt_noise, 0.493, 0.661)),
        ramp(tide, -0.139, 0.042)
    )
    salt = mul(salt, inv(mul(polish, 0.85)))

    if kind != "grease":
        salt_color = blend(
            ramp(broken, 0.31, 0.70),
            (0.316, 0.342, 0.295),
            (0.655, 0.650, 0.540)
        )
        salt = mul(salt, 0.51)
        color = blend(salt, color, salt_color)
        metallic = mul(metallic, inv(salt))
        roughness = lerp(salt, roughness, 0.755)

    growth_field = add(
        add(mul(cloud, 0.34), mul(coat, 0.43)),
        mul(broken, 0.23)
    )
    slimy = mul(
        underwater,
        add(0.48, mul(ramp(growth_field, 0.332, 0.650), 0.50))
    )

    # Climbing traffic clears the central high points of the lower treads.
    if kind == "rung":
        slimy = mul(slimy, inv(mul(boot, 0.68)))

    strand_noise = noise(
        vec("MULTIPLY", co, (1.0, 1.0, 0.33)),
        28.0, 3.5, 0.68, 0.23
    )

    slime_color = blend(
        ramp(
            add(mul(strand_noise, 0.54), mul(coat, 0.46)),
            0.30, 0.68
        ),
        (0.009, 0.024, 0.014),
        (0.068, 0.104, 0.034)
    )

    algal_bloom = mul(
        ramp(add(mul(broken, 0.62), mul(tooth, 0.38)), 0.49, 0.68),
        0.56
    )
    slime_color = blend(
        algal_bloom,
        slime_color,
        (0.143, 0.151, 0.049)
    )

    color = blend(slimy, color, slime_color)
    metallic = lerp(slimy, metallic, 0.024)
    roughness = lerp(underwater, roughness, 0.276)
    roughness = lerp(slimy, roughness, 0.336)

    wet = mul(
        splash,
        add(0.15, mul(ramp(cloud, 0.30, 0.69), 0.35))
    )
    wet = maximum(wet, mul(trap, 0.18))
    roughness = lerp(wet, roughness, 0.264)

    roughness = sat(add(
        roughness,
        add(mul(tooth_signed, 0.094), mul(fine_signed, 0.051))
    ))

    # -----------------------------------------------------------------
    # Baked normal relief. Height quantities are expressed in millimetres.
    # Plate dishing, weld toes and pitting never alter fit geometry.
    # -----------------------------------------------------------------

    height = add(hollow, sub(weld, groove))
    height = add(height, mul(broken_signed, 0.095))
    height = add(height, mul(tooth_signed, 0.155))
    height = add(height, mul(fine_signed, 0.120))
    height = sub(height, mul(chips, 0.272))
    height = sub(height, mul(scratch_mask, 0.174))
    height = add(height, mul(salt, 0.105))
    height = add(height, mul(slimy, 0.216))

    pit_noise = ramp(
        add(mul(tooth, 0.71), mul(fine, 0.29)),
        0.505, 0.690
    )
    height = sub(height, mul(mul(chips, pit_noise), 0.30))

    if kind == "rung":
        coarse_grit = noise(co, 113.0, 2.4, 0.71, 0.13)
        rough_aggregate = add(
            mul(grit, 0.33),
            mul(ramp(coarse_grit, 0.335, 0.652), 0.47)
        )
        height = add(
            height,
            mul(rough_aggregate, inv(mul(boot, 0.66)))
        )

    bump = node("ShaderNodeBump", "Welds, paint, grit and corrosion")
    bump.inputs["Strength"].default_value = (
        0.78 if kind == "rung" else 0.67
    )
    bump.inputs["Distance"].default_value = 0.001
    put(height, bump.inputs["Height"])

    bsdf = node("ShaderNodeBsdfPrincipled", "Marine finish")
    put(color, bsdf.inputs["Base Color"])
    put(sat(metallic), bsdf.inputs["Metallic"])
    put(roughness, bsdf.inputs["Roughness"])
    put(bump.outputs["Normal"], bsdf.inputs["Normal"])

    output = node("ShaderNodeOutputMaterial", "Baked surface")
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    # Keep the generated node graph inspectable in Blender.
    depths = {}
    lanes = {}
    for n in nodes:
        depth = 0
        for socket in n.inputs:
            for link in socket.links:
                depth = max(depth, depths.get(link.from_node.name, 0) + 1)
        depths[n.name] = depth
        lane = lanes.get(depth, 0)
        lanes[depth] = lane + 1
        n.location = (depth * 225.0, 800.0 - lane * 235.0)

    materials.append(mat)
    return len(materials) - 1


assert make_finish(
    "Heron | Chalked blue bulwark enamel",
    "panel", (0.016, 0.049, 0.102), 0.048, 0.516
) == PANEL

assert make_finish(
    "Heron | Repaired blue bracket enamel",
    "paint", (0.019, 0.056, 0.108), 0.059, 0.530
) == BLUE

assert make_finish(
    "Heron | Worn pale zinc enamel",
    "rail", (0.435, 0.450, 0.388), 0.108, 0.489
) == RAIL

assert make_finish(
    "Heron | Burnished gritted tread",
    "rung", (0.188, 0.216, 0.204), 0.661, 0.597
) == RUNG

assert make_finish(
    "Heron | Weathered galvanized fittings",
    "fitting", (0.231, 0.259, 0.248), 0.704, 0.458
) == FITTING

assert make_finish(
    "Heron | Forged steel fasteners",
    "bolt", (0.284, 0.307, 0.294), 0.789, 0.386
) == BOLT

assert make_finish(
    "Heron | Bearing grease",
    "grease", (0.026, 0.030, 0.022), 0.29, 0.288
) == GREASE

assert make_finish(
    "Heron | Chalked cream post",
    "post", (0.535, 0.514, 0.414), 0.065, 0.502
) == POST

# ---------------------------------------------------------------------
# Indexed closed fabrication solids.
# Every sweep uses a right-handed local frame.
# ---------------------------------------------------------------------

verts = []
faces = []
face_material = []
face_detail = []
face_smooth = []

vertex_wear = []
vertex_joint = []
vertex_stock = []

sharp_edges = set()
triangle_count = 0


def vertex(p, wear=0.0, joint=0.0, stock=(0.0, 0.0, 0.0)):
    verts.append(tuple(p))
    vertex_wear.append(float(wear))
    vertex_joint.append(float(joint))
    vertex_stock.extend((float(stock[0]), float(stock[1]), float(stock[2])))
    return len(verts) - 1


def face(indices, mat, detail, smooth=False):
    global triangle_count

    indices = tuple(indices)
    assert len(indices) >= 3
    assert len(indices) == len(set(indices))

    faces.append(indices)
    face_material.append(int(mat))
    face_detail.append(float(detail))
    face_smooth.append(bool(smooth))
    triangle_count += len(indices) - 2


def sharp(a, b):
    sharp_edges.add((a, b) if a < b else (b, a))


def mark_ring(ring):
    for i, a in enumerate(ring):
        sharp(a, ring[(i + 1) % len(ring)])


def skin(rings, mat, detail=1.0, smooth=True,
         hard_rings=(), cap_detail=None, axial_sharp=False):
    n = len(rings[0])
    count = len(rings)

    assert count >= 2
    assert all(len(ring) == n for ring in rings)

    if isinstance(mat, int):
        mats = [mat] * (count - 1)
    else:
        mats = list(mat)
        assert len(mats) == count - 1

    if isinstance(detail, (list, tuple)):
        ds = list(detail)
        assert len(ds) == count - 1
    else:
        ds = [detail] * (count - 1)

    if cap_detail is None:
        caps = (ds[0], ds[-1])
    elif isinstance(cap_detail, (tuple, list)):
        caps = cap_detail
    else:
        caps = (cap_detail, cap_detail)

    face(reversed(rings[0]), mats[0], caps[0], False)

    for j in range(count - 1):
        a = rings[j]
        b = rings[j + 1]
        for i in range(n):
            k = (i + 1) % n
            face(
                (a[i], a[k], b[k], b[i]),
                mats[j], ds[j], smooth
            )
            if axial_sharp:
                sharp(a[i], b[i])

    face(rings[-1], mats[-1], caps[1], False)

    mark_ring(rings[0])
    mark_ring(rings[-1])

    for j in hard_rings:
        mark_ring(rings[j])


def basis(axis):
    t = Vector(axis).normalized()
    ref = X if abs(t.x) < 0.90 else Y
    u = (ref - t * ref.dot(t)).normalized()
    v = t.cross(u).normalized()
    return t, u, v


def circular_ring(center, u, v, radius, n, wear,
                  joint=0.0, phase=0.0):
    c = Vector(center)
    indices = []

    for i in range(n):
        angle = phase + math.tau * i / n
        radial = u * math.cos(angle) + v * math.sin(angle)
        indices.append(vertex(c + radial * radius, wear, joint))

    return indices


def turned(origin, axis, profile, mat, n=16, detail=1.0,
           cap_detail=0.25, hard=None, phase=0.0, faceted=False):
    # Profile entries contain axial distance, radius, wear and joint bias.
    t, u, v = basis(axis)
    origin = Vector(origin)
    loops = []

    for station in profile:
        s, r, w = station[:3]
        j = station[3] if len(station) > 3 else 0.0
        loops.append(circular_ring(
            origin + s * t, u, v, r, n, w, j, phase
        ))

    if hard is None:
        hard = range(1, len(profile) - 1)

    skin(
        loops, mat, detail,
        smooth=not faceted,
        hard_rings=hard,
        cap_detail=cap_detail,
        axial_sharp=faceted
    )


def round_rect_points(width, height, radius, segments):
    radius = min(radius, width * 0.499, height * 0.499)
    hx = width * 0.5 - radius
    hy = height * 0.5 - radius

    corners = (
        (hx, hy, 0.0),
        (-hx, hy, math.pi * 0.5),
        (-hx, -hy, math.pi),
        (hx, -hy, math.pi * 1.5),
    )
    points = []

    for cx, cy, start in corners:
        for i in range(segments + 1):
            angle = start + math.pi * 0.5 * i / segments
            points.append((
                cx + radius * math.cos(angle),
                cy + radius * math.sin(angle)
            ))

    return points


def rect_loft(center, u, v, profiles, mat, detail=0.5,
              segments=2, cap_detail=None, hard=None,
              stock_data=True):
    u = Vector(u).normalized()
    v = Vector(v).normalized()
    normal = u.cross(v).normalized()
    c = Vector(center)
    loops = []

    max_width = max(p[1] for p in profiles)
    max_height = max(p[2] for p in profiles)

    for profile in profiles:
        depth, width, height, radius, wear = profile[:5]
        joint = profile[5] if len(profile) > 5 else 0.0

        base = c + normal * depth
        ring = []

        for a, b in round_rect_points(width, height, radius, segments):
            local = (
                2.0 * a / max_width,
                2.0 * b / max_height,
                1.0
            ) if stock_data else (0.0, 0.0, 0.0)

            ring.append(vertex(
                base + a * u + b * v, wear, joint, local
            ))

        loops.append(ring)

    if hard is None:
        hard = range(1, len(loops) - 1)

    skin(
        loops, mat, detail, True,
        hard_rings=hard,
        cap_detail=cap_detail
    )


def plate(center, u, v, width, height, thickness, radius,
          bevel, mat, detail=0.5, segments=2, cap_detail=None):
    b = min(bevel, thickness * 0.42, radius * 0.72)
    h = thickness * 0.5

    rect_loft(
        center, u, v,
        [
            (-h, width - 2*b, height - 2*b, radius - b, 0.22, 0.14),
            (-h + b, width, height, radius, 0.80, 0.43),
            (h - b, width, height, radius, 0.85, 0.22),
            (h, width - 2*b, height - 2*b, radius - b, 0.22, 0.08),
        ],
        mat, detail, segments, cap_detail
    )


def fastener(surface, axis, size=1.0, detail=0.5, washer=True):
    axis = Vector(axis).normalized()
    p = Vector(surface)

    if washer:
        turned(
            p, axis,
            [
                (-0.0018*size, 0.0154*size, 0.25, 0.98),
                (0.0034*size, 0.0154*size, 0.69, 0.48)
            ],
            FITTING, 10, detail,
            (0.15, detail)
        )
        shift = 0.0027 * size
    else:
        shift = -0.0014 * size

    turned(
        p + axis * shift, axis,
        [
            (0.0000, 0.0120*size, 0.25, 0.95),
            (0.0094*size, 0.0120*size, 0.74, 0.12),
            (0.0113*size, 0.0101*size, 0.89, 0.04)
        ],
        BOLT, 6, detail,
        (0.15, detail),
        phase=random.uniform(0.0, math.pi / 3.0),
        faceted=True
    )


# ---------------------------------------------------------------------
# Formed steel rescue gate.
# The recessed broad faces remain continuous and free of lettering.
# The profile has a real return, a narrow rim and rounded outer corners.
# ---------------------------------------------------------------------

gate_profiles = [
    (-0.048, 0.850, 0.610, 0.020, 0.025, 0.02),
    (-0.048, 0.877, 0.637, 0.033, 0.120, 0.36),
    (-0.057, 0.895, 0.655, 0.034, 0.410, 0.75),
    (-0.060, 0.904, 0.664, 0.035, 0.710, 0.25),
    (-0.060, 0.982, 0.742, 0.033, 0.620, 0.12),
    (-0.057, 0.994, 0.754, 0.039, 0.920, 0.09),
    (-0.051, 1.000, 0.760, 0.042, 0.810, 0.05),
    (0.051, 1.000, 0.760, 0.042, 0.790, 0.05),
    (0.057, 0.994, 0.754, 0.039, 0.930, 0.09),
    (0.060, 0.982, 0.742, 0.033, 0.650, 0.12),
    (0.060, 0.904, 0.664, 0.035, 0.590, 0.25),
    (0.057, 0.895, 0.655, 0.034, 0.620, 0.75),
    (0.050, 0.877, 0.637, 0.033, 0.180, 0.36),
    (0.050, 0.850, 0.610, 0.020, 0.025, 0.02),
]

rect_loft(
    (GX, GY, GZ), X, Z, gate_profiles, PANEL,
    detail=[
        0.80, 0.90, 1.0, 1.0, 1.0, 1.0, 1.0,
        1.0, 1.0, 1.0, 1.0, 0.90, 0.80
    ],
    segments=4,
    cap_detail=(0.85, 1.0),
    hard=(1, 3, 4, 6, 7, 9, 10, 12),
    stock_data=False
)

# ---------------------------------------------------------------------
# Deck feet, hull pads, flared welded standoffs and supporting collars.
# The mating faces remain on the adjoining vessel surfaces.
# ---------------------------------------------------------------------

for sx, sy, sz in stile_centres:
    plate(
        (sx, RETURN_Y, 0.0095), X, Y,
        0.116, 0.105, 0.019, 0.016, 0.0035,
        BLUE, 1.0, 2, (0.15, 1.0)
    )

    turned(
        (sx, RETURN_Y, 0.0), Z,
        [
            (0.0155, 0.0465, 0.26, 0.98),
            (0.0250, 0.0465, 0.84, 0.86),
            (0.0405, 0.0405, 0.60, 0.47),
            (0.0870, 0.0405, 0.48, 0.62),
            (0.0910, 0.0378, 0.80, 0.95),
        ],
        BLUE, 16, 1.0,
        (0.15, 0.85),
        hard=(1, 2, 3)
    )

    for side in (-1, 1):
        fastener(
            (sx + side * 0.042, RETURN_Y - 0.029, 0.019),
            Z, 0.72, 1.0
        )

    for j, z in enumerate(STANDOFF_Z):
        d = 0.85 if j == 2 else 0.50

        plate(
            (sx, -0.009, z), X, -Z,
            0.109, 0.151, 0.022, 0.015, 0.0030,
            BLUE, d, 2, (0.15, d)
        )

        for side in (-1, 1):
            fastener(
                (sx, 0.002, z + side * 0.054),
                Y, 0.84, d
            )

        # The root penetrates the backing plate and the outer boss seats
        # well inside the reinforcing sleeve on the climbing rail.
        turned(
            (sx, 0.0, z), Y,
            [
                (-0.0020, 0.0390, 0.18, 1.00),
                (0.0130, 0.0390, 0.64, 0.82),
                (0.0320, 0.0265, 0.34, 0.27),
                (0.2320, 0.0265, 0.21, 0.24),
                (0.2490, 0.0310, 0.53, 0.74),
                (0.2720, 0.0310, 0.31, 0.96),
            ],
            BLUE, 12, d, 0.15, hard=(1, 2, 3, 4)
        )

        turned(
            (sx, RUNG_Y, z), Z,
            [
                (-0.045, 0.0370, 0.54, 0.91),
                (-0.041, 0.0405, 0.83, 0.57),
                (0.041, 0.0405, 0.62, 0.53),
                (0.045, 0.0370, 0.76, 0.92),
            ],
            FITTING, 16, d, (0.35, 0.50)
        )

# ---------------------------------------------------------------------
# Saddled rung sockets.
# The inner ring follows the round upright so the fabricated root has
# continuous overlap all the way around its circumference.
# ---------------------------------------------------------------------

def rung_socket(end_x, ry, rz, direction):
    axis = -direction * X
    t, u, v = basis(axis)
    origin = Vector((end_x, ry, rz))
    sides = 14

    first = []
    for i in range(sides):
        angle = math.tau * i / sides
        radial = u * math.cos(angle) + v * math.sin(angle)
        radius = 0.0330
        y_off = radial.y * radius

        intersection = math.sqrt(max(
            0.0, RAIL_R * RAIL_R - y_off * y_off
        ))
        axial = min(0.0200, max(0.0020, intersection - 0.006))
        first.append(vertex(
            origin + t * axial + radial * radius,
            0.23, 0.98
        ))

    loops = [first]
    for distance, radius, wear, joint in (
        (0.0250, 0.0370, 0.70, 0.77),
        (0.0450, 0.0370, 0.87, 0.28),
        (0.0560, 0.0306, 0.64, 0.83)
    ):
        loops.append(circular_ring(
            origin + t * distance, u, v,
            radius, sides, wear, joint
        ))

    # Triangulated hidden saddle cap avoids a warped polygon.
    n = len(first)
    cap_center = vertex(origin + t * 0.010, 0.13, 0.94)
    for i in range(n):
        k = (i + 1) % n
        face((cap_center, first[k], first[i]), FITTING, 0.15)

    mark_ring(first)
    mark_ring(loops[1])
    mark_ring(loops[2])
    mark_ring(loops[3])

    for j in range(len(loops) - 1):
        a, b = loops[j], loops[j + 1]
        for i in range(n):
            k = (i + 1) % n
            face((a[i], a[k], b[k], b[i]), FITTING, 1.0, True)

    face(loops[-1], FITTING, 0.45, False)


for rx, ry, rz in rung_centres:
    for direction in (-1, 1):
        rung_socket(
            rx + direction * RUNG_W * 0.5,
            ry, rz, direction
        )

# ---------------------------------------------------------------------
# Two heavy gate hinge assemblies.
# The returned upright is the spindle. Each strap overlaps its bearing
# barrel and the recessed gate skin in the closed position.
# ---------------------------------------------------------------------

for hz in HINGE_Z:
    turned(
        (LEFT, RETURN_Y, hz), Z,
        [
            (-0.0680, 0.0410, 0.40, 0.95),
            (-0.0640, 0.0465, 0.85, 0.69),
            (-0.0430, 0.0465, 0.56, 0.72),
            (-0.0390, 0.0430, 0.75, 0.99),
            (-0.0340, 0.0430, 0.36, 0.98),
            (-0.0300, 0.0480, 0.76, 0.68),
            (0.0300, 0.0480, 0.57, 0.48),
            (0.0340, 0.0430, 0.86, 0.96),
            (0.0390, 0.0430, 0.32, 0.99),
            (0.0430, 0.0465, 0.80, 0.72),
            (0.0640, 0.0465, 0.58, 0.67),
            (0.0680, 0.0410, 0.80, 0.95),
        ],
        [
            FITTING, BLUE, FITTING, GREASE, FITTING,
            FITTING, FITTING, GREASE, FITTING, BLUE, FITTING
        ],
        18, 1.0, (0.60, 0.85)
    )

    plate(
        (LEFT + 0.124, -0.1435, hz), X, Z,
        0.270, 0.069, 0.029, 0.020, 0.0035,
        FITTING, 1.0, 3, (0.25, 1.0)
    )

    for bx in HINGE_BOLT_X:
        fastener((bx, -0.158, hz), -Y, 0.88, 1.0)
        fastener((bx, -0.032, hz), Y, 0.85, 0.90)

# ---------------------------------------------------------------------
# Captive sliding dog, two guides and a receiver on the opposite rail.
# ---------------------------------------------------------------------

turned(
    (RIGHT, RETURN_Y, LATCH_Z), Z,
    [
        (-0.054, 0.0370, 0.35, 0.94),
        (-0.049, 0.0445, 0.85, 0.66),
        (0.049, 0.0445, 0.59, 0.52),
        (0.054, 0.0370, 0.80, 0.98),
    ],
    BLUE, 16, 1.0, (0.45, 0.65)
)

plate(
    (-2.328, -0.1355, LATCH_Z), X, Z,
    0.226, 0.125, 0.018, 0.018, 0.0030,
    FITTING, 1.0, 3, (0.25, 1.0)
)

for bx in LATCH_BOLT_X:
    for bz in LATCH_BOLT_Z:
        fastener((bx, -0.1445, bz), -Y, 0.73, 1.0)
        fastener((bx, -0.032, bz), Y, 0.73, 0.90)

for bx in (-2.392, -2.260):
    plate(
        (bx, -0.156, LATCH_Z), X, Z,
        0.036, 0.055, 0.033, 0.0085, 0.0025,
        BLUE, 1.0, 2, (0.25, 1.0)
    )

plate(
    (-2.166, -0.161, LATCH_Z), X, Z,
    0.077, 0.064, 0.042, 0.011, 0.003,
    FITTING, 1.0, 2, (0.35, 1.0)
)

turned(
    (-2.450, -0.1585, LATCH_Z), X,
    [
        (0.000, 0.0090, 0.81, 0.10),
        (0.004, 0.0120, 0.90, 0.10),
        (0.016, 0.0120, 0.61, 0.22),
        (0.021, 0.0107, 0.68, 0.31),
        (0.273, 0.0107, 0.70, 0.42),
        (0.281, 0.0080, 0.88, 0.73),
    ],
    BOLT, 12, 1.0, (1.0, 0.20)
)

handle_start = Vector((-2.327, -0.159, LATCH_Z))
handle_axis = Vector((-0.025, -0.004, -0.109))
handle_length = handle_axis.length

turned(
    handle_start, handle_axis,
    [
        (-0.0030, 0.0105, 0.32, 0.93),
        (0.0150, 0.0105, 0.50, 0.52),
        (0.0570, 0.0095, 0.64, 0.12),
        (0.0700, 0.0145, 0.67, 0.10),
        (handle_length - 0.008, 0.0145, 0.86, 0.07),
        (handle_length - 0.003, 0.0126, 0.93, 0.05),
        (handle_length, 0.0080, 0.89, 0.04),
    ],
    BOLT, 12, 1.0, (0.20, 1.0),
    hard=(1, 2, 3)
)

# ---------------------------------------------------------------------
# Structural post on the adjoining rail.
# The original attachment datum remains at z=0.755, and the upper
# termination remains at z=2.15. No ring or ring retaining hardware.
# ---------------------------------------------------------------------

for px, py, pz in POST_CENTRES:
    base_z = pz - POST_SIZE[2] * 0.5
    post_top = 2.15
    pr = POST_SIZE[0] * 0.5

    plate(
        (px, py, base_z + 0.009), X, Y,
        0.103, 0.098, 0.018, 0.014, 0.003,
        BLUE, 0.50, 2, (0.15, 0.50)
    )

    turned(
        (px, py, base_z), Z,
        [
            (0.014, 0.0385, 0.28, 0.98),
            (0.022, 0.0385, 0.85, 0.81),
            (0.036, 0.0325, 0.44, 0.54),
            (0.114, 0.0325, 0.56, 0.58),
            (0.120, 0.0290, 0.87, 0.95),
        ],
        FITTING, 16, 0.50, (0.15, 0.50)
    )

    for side in (-1, 1):
        fastener(
            (px + side * 0.0355, py + 0.029, base_z + 0.018),
            Z, 0.66, 0.50
        )

    turned(
        (px, py, 0.0), Z,
        [
            (base_z + 0.017, pr, 0.22, 0.94),
            (base_z + 0.142, pr, 0.24, 0.12),
            (post_top - 0.028, pr, 0.20, 0.02),
            (post_top - 0.006, pr, 0.50, 0.04),
            (post_top, pr - 0.0025, 0.84, 0.05),
        ],
        POST, 20,
        [0.50, 0.50, 0.30, 0.30],
        (0.15, 0.30),
        hard=(3,)
    )

# ---------------------------------------------------------------------
# Spend the remaining triangle budget on the large round silhouettes.
# The straight rungs use two rings. Their wear is entirely procedural.
# Each closed loft with k rings and n sides costs 2*n*k-4 triangles.
# ---------------------------------------------------------------------

def rail_station_count(bend_steps):
    return 6 + 2 * bend_steps


def predicted_total(rail_sides, bend_steps, rung_sides):
    rail_tris = 2 * (
        2 * rail_sides * rail_station_count(bend_steps) - 4
    )
    rung_tris = len(rung_centres) * (4 * rung_sides - 4)
    return triangle_count + rail_tris + rung_tris


best = None

for rail_sides in range(16, 33, 2):
    for bend_steps in range(7, 17):
        for rung_sides in range(16, 35, 2):
            total = predicted_total(rail_sides, bend_steps, rung_sides)
            if total > TRI_LIMIT:
                continue

            quality = (
                4.2 * math.log(rail_sides)
                + 3.1 * math.log(bend_steps)
                + 2.7 * math.log(rung_sides)
                - 0.018 * abs(rail_sides - rung_sides)
                - 0.019 * abs(rail_sides - 2 * bend_steps)
                + 0.00048 * total
            )

            candidate = (
                quality, total, rail_sides, bend_steps, rung_sides
            )

            if best is None or candidate > best:
                best = candidate

if best is None:
    for rail_sides in (16, 14, 12):
        for bend_steps in (7, 6, 5):
            for rung_sides in (18, 16, 14, 12):
                total = predicted_total(rail_sides, bend_steps, rung_sides)
                if total <= TRI_LIMIT:
                    candidate = (
                        rail_sides + bend_steps + rung_sides,
                        total, rail_sides, bend_steps, rung_sides
                    )
                    if best is None or candidate > best:
                        best = candidate

assert best is not None, "Insufficient triangle budget for primary tubes"

_, expected_total, RAIL_SIDES, BEND_STEPS, RUNG_SIDES = best

# ---------------------------------------------------------------------
# Continuous mandrel-bent handrails.
# The frame rotates analytically through the bends, with tangent
# transitions into the top handhold and the inboard deck return.
# ---------------------------------------------------------------------

def make_stile(sx, sy, sz):
    stations = []
    original_bottom = sz - STILE_SIZE[2] * 0.5
    bottom = original_bottom - 0.016

    def station(y, z, ty, tz, radius, abrasion, joint, detail):
        stations.append((
            Vector((sx, y, z)),
            Vector((0.0, ty, tz)).normalized(),
            radius, abrasion, joint, detail
        ))

    station(
        RUNG_Y, bottom,
        0.0, 1.0, 0.0285, 0.58, 0.62, 0.65
    )
    station(
        RUNG_Y, bottom + 0.0025,
        0.0, 1.0, 0.0330, 0.84, 0.30, 0.85
    )
    station(
        RUNG_Y, bottom + 0.0060,
        0.0, 1.0, RAIL_R, 0.39, 0.04, 1.0
    )

    station(
        RUNG_Y, BEND_Z,
        0.0, 1.0, RAIL_R, 0.24, 0.03, 1.0
    )

    for i in range(1, BEND_STEPS + 1):
        a = math.pi * 0.5 * i / BEND_STEPS
        y = RUNG_Y - BEND_R * (1.0 - math.cos(a))
        z = BEND_Z + BEND_R * math.sin(a)

        station(
            y, z, -math.sin(a), math.cos(a),
            RAIL_R, 0.36 + 0.24 * math.sin(a), 0.02, 1.0
        )

    station(
        RETURN_Y + BEND_R, TOP_Z,
        -1.0, 0.0, RAIL_R, 0.63, 0.02, 1.0
    )

    for i in range(1, BEND_STEPS + 1):
        a = math.pi * 0.5 * i / BEND_STEPS
        y = RETURN_Y + BEND_R - BEND_R * math.sin(a)
        z = BEND_Z + BEND_R * math.cos(a)

        station(
            y, z, -math.cos(a), -math.sin(a),
            RAIL_R, 0.60 - 0.24 * math.sin(a), 0.02, 1.0
        )

    station(
        RETURN_Y, 0.012,
        0.0, -1.0, RAIL_R, 0.27, 0.08, 1.0
    )

    assert len(stations) == rail_station_count(BEND_STEPS)

    loops = []

    for center, tangent, radius, wear, joint, detail in stations:
        u = X
        v = tangent.cross(u).normalized()
        ring = []

        for i in range(RAIL_SIDES):
            a = math.tau * i / RAIL_SIDES
            radial = u * math.cos(a) + v * math.sin(a)
            bias = 0.10 * max(0.0, radial.z)
            bias += 0.045 * max(0.0, radial.y)

            ring.append(vertex(
                center + radial * radius,
                min(1.0, wear + bias), joint
            ))

        loops.append(ring)

    skin(
        loops, RAIL,
        [
            max(stations[i][5], stations[i + 1][5])
            for i in range(len(stations) - 1)
        ],
        True, hard_rings=(),
        cap_detail=(0.50, 0.15)
    )


for sx, sy, sz in stile_centres:
    make_stile(sx, sy, sz)

# ---------------------------------------------------------------------
# Seven exact-width, exact-height round climbing rungs.
# Full tube ends overlap the uprights and their welded sockets.
# ---------------------------------------------------------------------

for rx, ry, rz in rung_centres:
    radial = RUNG_D * 0.5

    turned(
        (rx - RUNG_W * 0.5, ry, rz), X,
        [
            (0.000, radial, 0.18, 0.04),
            (RUNG_W, radial, 0.18, 0.04),
        ],
        RUNG, RUNG_SIDES,
        1.0, (0.15, 0.15),
        hard=()
    )

assert triangle_count == expected_total
assert triangle_count <= TRI_LIMIT
assert len(face_material) == len(faces)
assert len(face_detail) == len(faces)
assert len(face_smooth) == len(faces)
assert len(vertex_wear) == len(verts)
assert len(vertex_joint) == len(verts)
assert len(vertex_stock) == len(verts) * 3

# ---------------------------------------------------------------------
# Single static mesh at the original ship origin.
# All fabrication solids remain closed, including their concealed backs.
# No UV layers, auxiliary objects, scene changes or modifiers are needed.
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronRescue")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

assert len(mesh.polygons) == len(faces)
assert len(mesh.vertices) == len(verts)

for material in materials:
    mesh.materials.append(material)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_material[i]
    polygon.use_smooth = face_smooth[i]

detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attr.data.foreach_set("value", face_detail)

wear_attr = mesh.attributes.new(
    name="edge_wear", type='FLOAT', domain='POINT'
)
wear_attr.data.foreach_set("value", vertex_wear)

joint_attr = mesh.attributes.new(
    name="joint_bias", type='FLOAT', domain='POINT'
)
joint_attr.data.foreach_set("value", vertex_joint)

stock_attr = mesh.attributes.new(
    name="stock_coord", type='FLOAT_VECTOR', domain='POINT'
)
stock_attr.data.foreach_set("vector", vertex_stock)

sharp_attr = mesh.attributes.get("sharp_edge")
if sharp_attr is None:
    sharp_attr = mesh.attributes.new(
        name="sharp_edge", type='BOOLEAN', domain='EDGE'
    )

sharp_flags = []
for e in mesh.edges:
    a, b = e.vertices
    key = (a, b) if a < b else (b, a)
    sharp_flags.append(key in sharp_edges)

sharp_attr.data.foreach_set("value", sharp_flags)
mesh.update()

# Validate each closed fabrication component independently.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

assert all(e.is_manifold for e in bm.edges), "Open fabrication solid"
assert all(e.is_contiguous for e in bm.edges), "Inconsistent face winding"
assert all(f.calc_area() > 1.0e-12 for f in bm.faces), "Degenerate face"

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Check signed volume per connected component and correct orientation
# independently of the other intersecting closed fabrication solids.
remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    component = [first]
    pending = [first]

    while pending:
        current = pending.pop()
        for e in current.edges:
            for other in e.link_faces:
                if other in remaining:
                    remaining.remove(other)
                    pending.append(other)
                    component.append(other)

    reference = component[0].verts[0].co.copy()
    signed_volume = 0.0

    for f in component:
        points = [v.co - reference for v in f.verts]
        a = points[0]
        for i in range(1, len(points) - 1):
            signed_volume += a.dot(
                points[i].cross(points[i + 1])
            ) / 6.0

    assert abs(signed_volume) > 1.0e-12, "Zero-volume fabrication solid"

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

assert all(e.is_manifold for e in bm.edges)
assert all(e.is_contiguous for e in bm.edges)

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == expected_total
assert len(mesh.loop_triangles) <= TRI_LIMIT

assert mesh.attributes.get("detail") is not None
assert mesh.attributes["detail"].domain == 'FACE'
assert mesh.attributes["detail"].data_type == 'FLOAT'

assert mesh.attributes.get("edge_wear") is not None
assert mesh.attributes.get("joint_bias") is not None
assert mesh.attributes.get("stock_coord") is not None
assert len(mesh.uv_layers) == 0

assert len(mesh.materials) == len(materials)
assert all(
    0 <= polygon.material_index < len(materials)
    for polygon in mesh.polygons
)

obj = bpy.data.objects.new("HeronRescue", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
