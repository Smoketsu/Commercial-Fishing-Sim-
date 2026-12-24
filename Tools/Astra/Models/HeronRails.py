import bpy
import bmesh
import math
import random
from mathutils import Vector

# HeronRails
# Fixed steelwork in the original vessel coordinate system, in metres.
# The hull, deck, tyre fenders, soft fenders and rope coils belong to
# other assets. Their permanent steel attachment fittings remain here.

SEED = 18763
random.seed(SEED)

V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))
PI = math.pi
TAU = 2.0 * PI
LIMIT = 30000

# Linear colours, metallic, roughness, susceptibility to corrosion.
IVORY = ((0.620, 0.602, 0.512), 0.035, 0.475, 0.86)
HAND = ((0.651, 0.638, 0.555), 0.045, 0.418, 0.73)
GREEN = ((0.103, 0.174, 0.146), 0.055, 0.510, 0.97)
NAVY = ((0.016, 0.043, 0.091), 0.055, 0.446, 0.88)
IRON = ((0.061, 0.073, 0.075), 0.735, 0.433, 0.80)
GALV = ((0.244, 0.272, 0.275), 0.815, 0.375, 0.49)
POLISH = ((0.334, 0.366, 0.371), 0.920, 0.295, 0.32)
BUFF = ((0.329, 0.161, 0.060), 0.055, 0.475, 0.94)
CHAIN = ((0.078, 0.086, 0.081), 0.795, 0.390, 0.81)
DARK = ((0.012, 0.018, 0.019), 0.380, 0.550, 0.36)

# Fabrication categories used by the surface shader.
FITTING = 0
PLATE = 1
TURNED = 2
POST = 3
RAIL = 4

ZERO = (0.0, 0.0, 0.0)


# --------------------------------------------------------------------
# One bake material. Fabrication attributes describe actual positions
# of joints, seating faces, fasteners and working surfaces.
# --------------------------------------------------------------------

def make_material():
    mat = bpy.data.materials.new("Heron | Weathered Atlantic steelwork")
    mat.use_nodes = True
    mat.diffuse_color = (0.53, 0.54, 0.47, 1.0)
    tree = mat.node_tree
    tree.nodes.clear()
    nodes = tree.nodes
    links = tree.links

    columns = {}

    def node(kind, col=0, label=""):
        n = nodes.new(kind)
        row = columns.get(col, 0)
        columns[col] = row + 1
        n.location = (col * 235, 1550 - row * 175)
        if label:
            n.label = label
        return n

    def feed(socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if len(socket.default_value) == 4:
                socket.default_value = (*value[:3], 1.0)
            else:
                socket.default_value = value[:3]
        else:
            links.new(value, socket)

    def attr(name, output="Vector"):
        n = node("ShaderNodeAttribute", -13, name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs[output]

    def split(value, col=-11):
        n = node("ShaderNodeSeparateXYZ", col)
        feed(n.inputs[0], value)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(a, b, c, col=-9):
        n = node("ShaderNodeCombineXYZ", col)
        for socket, value in zip(n.inputs, (a, b, c)):
            feed(socket, value)
        return n.outputs[0]

    def mathnode(op, a, b=None, col=-4, clamp=False, label=""):
        n = node("ShaderNodeMath", col, label)
        n.operation = op
        n.use_clamp = clamp
        feed(n.inputs[0], a)
        if b is not None:
            feed(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, col=-4):
        return mathnode('ADD', a, b, col)

    def sub(a, b, col=-4):
        return mathnode('SUBTRACT', a, b, col)

    def mul(a, b, col=-4):
        return mathnode('MULTIPLY', a, b, col)

    def minimum(a, b, col=-4):
        return mathnode('MINIMUM', a, b, col)

    def maximum(a, b, col=-4):
        return mathnode('MAXIMUM', a, b, col)

    def absolute(a, col=-4):
        return mathnode('ABSOLUTE', a, None, col)

    def sat(a, col=-3):
        return mathnode('ADD', a, 0.0, col, True)

    def inv(a, col=-3):
        return sub(1.0, a, col)

    def product(*args):
        value = args[0]
        for other in args[1:]:
            value = mul(value, other)
        return value

    def total(*args):
        value = args[0]
        for other in args[1:]:
            value = add(value, other)
        return value

    def choose(a, b, f, col=-3):
        return add(a, mul(sub(b, a, col), f, col), col)

    def distance2(a, b, col=-7):
        return mathnode('SQRT', add(mul(a, a, col), mul(b, b, col), col),
                        None, col)

    def ramp(value, low, high, col=-3, label=""):
        n = node("ShaderNodeMapRange", col, label)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        for i, val in enumerate((value, low, high, 0.0, 1.0)):
            feed(n.inputs[i], val)
        return n.outputs[0]

    def near(value, width, col=-3):
        return inv(ramp(value, 0.0, width, col), col)

    def vm(op, a, b, col=-10):
        n = node("ShaderNodeVectorMath", col)
        n.operation = op
        feed(n.inputs[0], a)
        feed(n.inputs[1], b)
        return n.outputs[0]

    def noise(co, scale, detail, rough, col=-9, distortion=0.0, label=""):
        n = node("ShaderNodeTexNoise", col, label)
        n.noise_dimensions = '3D'
        feed(n.inputs['Vector'], co)
        feed(n.inputs['Scale'], scale)
        feed(n.inputs['Detail'], detail)
        feed(n.inputs['Roughness'], rough)
        feed(n.inputs['Distortion'], distortion)
        return n.outputs['Fac']

    def mix(a, b, f, col=2, mode='MIX', label=""):
        n = node("ShaderNodeMixRGB", col, label)
        n.blend_type = mode
        feed(n.inputs[0], f)
        feed(n.inputs[1], a)
        feed(n.inputs[2], b)
        return n.outputs[0]

    def category(kind, value):
        n = node("ShaderNodeMath", -11)
        n.operation = 'COMPARE'
        feed(n.inputs[0], kind)
        feed(n.inputs[1], value)
        feed(n.inputs[2], 0.1)
        return n.outputs[0]

    pigment = attr("enamel", "Color")
    metal, rough, susceptibility = split(attr("stock"))
    edge, low, rub = split(attr("service"))
    u, v, h = split(attr("worklocal"))
    a, b, c = split(attr("dimensions"))
    bolt_u, bolt_v, bolt_r = split(attr("fasten"))
    spacing, seat_radius, vertical = split(attr("seating"))
    kind = attr("fabrication", "Fac")

    is_plate = category(kind, PLATE)
    is_turn = category(kind, TURNED)
    is_post = category(kind, POST)
    is_rail = category(kind, RAIL)

    coord = node("ShaderNodeTexCoord", -14, "Ship-space coordinates")
    position = coord.outputs['Object']
    px, py, pz = split(position, -12)

    geometry = node("ShaderNodeNewGeometry", -14)
    nx, ny, nz = split(geometry.outputs['Normal'], -12)
    upward = ramp(nz, 0.26, 0.95, -10)
    sidewall = inv(ramp(absolute(nz, -10), 0.50, 0.94, -10), -10)

    # The seed offset prevents symmetry between port and starboard.
    co = vm('ADD', position, (3.782, -9.433, 6.149), -12)

    broad = noise(co, 1.62, 3.8, 0.63, -10, 0.22,
                  "Old paint and sun bleaching")
    medium = noise(co, 9.8, 4.2, 0.67, -10, 0.23,
                   "Weather exposure")
    broken = noise(co, 43.0, 3.3, 0.70, -10, 0.20,
                   "Broken paint margins")
    chips = noise(co, 158.0, 2.6, 0.69, -10, 0.12,
                  "Paint grain and chipped edges")
    grain = noise(co, 510.0, 2.1, 0.61, -10, 0.0,
                  "Fine mill and paint texture")

    # Horizontal variation persists vertically down the steel.
    # The small Z contribution prevents perfectly straight stripes.
    wet_co = vm('MULTIPLY', co, (1.0, 1.0, 0.085), -11)
    corrosion_co = vm('MULTIPLY', co, (1.0, 1.0, 0.31), -11)
    runoff_co = vm('MULTIPLY', co, (1.0, 1.0, 0.036), -11)

    corrosion_activity = noise(corrosion_co, 6.7, 3.3, 0.62,
                               -9, 0.21, "Corrosion sources")
    water = noise(wet_co, 28.0, 3.4, 0.68, -9, 0.22,
                  "Rain and bilge wash")
    rivulets = noise(runoff_co, 93.0, 3.0, 0.67, -9, 0.11,
                     "Narrow gravity streaks")

    # Local distances on foundation plates. Each plate receives its
    # own real bolt pattern and circular seating geometry.
    au = absolute(u, -9)
    av = absolute(v, -9)
    rim_u = absolute(sub(a, au, -9), -9)
    rim_v = absolute(sub(b, av, -9), -9)
    rim_dist = minimum(rim_u, rim_v, -8)
    top_dist = absolute(h, -8)
    plate_edge = near(rim_dist, 0.012, -7)

    bolt_dist = absolute(
        sub(distance2(sub(au, bolt_u, -8), sub(av, bolt_v, -8), -8),
            bolt_r, -8), -8)
    has_bolts = ramp(bolt_r, 0.0001, 0.001, -8)
    bolt_dist = choose(1.0, bolt_dist, has_bolts, -7)

    socket_dist = absolute(
        sub(distance2(u, sub(av, spacing, -8), -8),
            seat_radius, -8), -8)
    has_seat = ramp(seat_radius, 0.0001, 0.001, -8)
    socket_dist = choose(1.0, socket_dist, has_seat, -7)

    plate_seam = minimum(
        socket_dist,
        minimum(bolt_dist, add(rim_dist, 0.003, -7), -7), -7)

    plate_fillet = product(
        near(socket_dist, 0.008, -7),
        near(top_dist, 0.011, -7),
        is_plate)
    plate_seam = add(plate_seam, mul(top_dist, 0.35, -7), -7)

    # The stanchion's local transverse axis is perpendicular to the rail.
    # The circular intersection produces a saddle-shaped weld.
    middle_dist = absolute(
        sub(distance2(u, sub(h, 0.340, -8), -8), a, -8), -8)
    crown_dist = absolute(
        sub(distance2(u, sub(h, 0.680, -8), -8), b, -8), -8)
    boot_dist = absolute(sub(h, c, -8), -8)
    sole_dist = absolute(sub(h, 0.023, -8), -8)
    post_seam = minimum(minimum(middle_dist, crown_dist, -7),
                        minimum(boot_dist, sole_dist, -7), -7)

    # Horizontal rails carry the position of the closest welded post
    # on each sweep segment.
    rail_dist = absolute(
        sub(distance2(sub(px, a, -8), sub(py, b, -8), -8), c, -8), -8)

    # Axial distance to machined shoulders and bearing seats.
    turned_dist = minimum(absolute(h, -8),
                          absolute(sub(a, h, -8), -8), -8)
    turned_dist = add(turned_dist, mul(inv(b, -8), 0.018, -8), -7)

    seam = choose(1.0, plate_seam, is_plate, -6)
    seam = choose(seam, post_seam, is_post, -6)
    seam = choose(seam, rail_dist, is_rail, -6)
    seam = choose(seam, turned_dist, is_turn, -6)

    # Distance downwards from a physical joint. A streak below a rail
    # terminates before the next joint and has a varying length.
    def downward(source_height, local_height, col=-7):
        d = sub(source_height, local_height, col)
        below = mathnode('GREATER_THAN', d, -0.0005, col)
        return choose(2.0, maximum(0.0, d, col), below, col)

    post_fall = minimum(
        downward(0.340, h),
        minimum(downward(0.680, h), downward(c, h), -7), -6)
    flap_fall = downward(b, v)
    turn_fall = downward(a, h)

    fall = choose(2.0, post_fall, is_post, -6)
    fall = choose(fall, flap_fall, mul(is_plate, vertical, -6), -6)
    fall = choose(fall, turn_fall, mul(is_turn, c, -6), -6)

    # Lower surfaces accumulate grease and dried spray. The socket
    # shadows and fastener crevices are particularly dirty.
    corner = maximum(
        near(seam, 0.021, -5),
        product(is_plate, near(bolt_dist, 0.027, -5)), -5)
    foot_wash = product(is_plate, near(socket_dist, 0.052, -5),
                        near(top_dist, 0.016, -5))
    post_bottom = product(is_post, near(absolute(h, -5), 0.175, -5))
    dirt_zone = sat(total(mul(low, 0.65), mul(corner, 0.48),
                          mul(foot_wash, 0.62), mul(post_bottom, 0.57)), -4)

    # Protected paint stays quiet. Corrosion is seeded around actual
    # seams, corners, feet, cut edges and worn contact areas.
    seam_core = near(seam, 0.0065, -5)
    seam_halo = near(seam, 0.025, -5)
    edge_zone = maximum(edge, mul(is_plate, plate_edge, -5), -5)
    edge_zone = sat(edge_zone, -5)

    activity = ramp(total(mul(corrosion_activity, 0.66),
                          mul(medium, 0.22), mul(broad, 0.12)),
                    0.399, 0.671, -4, "Irregular active joints")

    source = sat(total(
        mul(seam_core, 0.87),
        mul(seam_halo, 0.37),
        mul(edge_zone, 0.41),
        mul(foot_wash, 0.48),
        mul(post_bottom, 0.19)), -4)

    source = product(source, susceptibility,
                     add(0.12, mul(activity, 1.04)))
    breakup = total(mul(broken, 0.53), mul(chips, 0.32),
                    mul(medium, 0.15))
    loss_score = total(mul(source, 0.89), mul(breakup, 0.83),
                       mul(edge_zone, 0.12))
    paint_loss = ramp(loss_score, 0.807, 1.012, -2,
                      "Exposed primer and spalled paint")

    # Rust washes narrow and fade as the distance below the source grows.
    run_length = total(0.038, mul(water, 0.287), mul(activity, 0.098))
    normalized_fall = mathnode('DIVIDE', fall, run_length, -4)
    taper = inv(ramp(normalized_fall, 0.04, 1.0, -3), -3)
    line_threshold = add(0.491, mul(normalized_fall, 0.159), -3)

    line_field = total(mul(rivulets, 0.58), mul(water, 0.29),
                       mul(corrosion_activity, 0.13))
    threads = ramp(sub(line_field, line_threshold, -3),
                   0.005, 0.132, -2, "Tapering rust runoff")
    wash = product(taper, threads, sidewall, activity, susceptibility)
    wash = mul(wash, add(0.54, mul(broken, 0.31)), -1)

    # On the horizontal foundation plates the stain spreads away from
    # the socket and the bolts as a broken capillary halo.
    plate_bleed = product(
        is_plate,
        maximum(near(socket_dist, 0.041, -3),
                near(bolt_dist, 0.024, -3), -3),
        ramp(total(mul(broken, 0.47), mul(medium, 0.32),
                   mul(water, 0.21)), 0.415, 0.658, -2),
        activity, susceptibility, upward)
    oxide = sat(total(mul(paint_loss, 0.78),
                      mul(plate_bleed, 0.73),
                      mul(seam_core, product(activity, susceptibility, 0.34))),
                -1)

    # Wear is directional. Bright steel follows the upper arc of a
    # handrail and the loaded surfaces on the ironwork.
    hand_zone = product(is_rail, rub,
                        ramp(nz, 0.39, 0.965, -5))
    hand_patches = ramp(total(mul(medium, 0.38), mul(broad, 0.40),
                              mul(broken, 0.22)), 0.321, 0.668, -4)
    hand_contact = product(hand_zone,
                           add(0.37, mul(hand_patches, 0.63)))
    working_contact = product(inv(is_rail), rub,
                              add(0.43, mul(medium, 0.57)))
    contact = sat(add(hand_contact, working_contact), -2)

    # Soft-edged roller repairs have much larger, quieter shapes than
    # the chips. They vary independently on the two sides of the boat.
    roller_co = vm('MULTIPLY', co, (0.83, 0.78, 1.47), -10)
    roller = noise(roller_co, 2.76, 2.1, 0.51, -9, 0.10,
                   "Soft roller repair margins")
    repairs = ramp(add(roller, mul(sub(broken, 0.5), 0.085)),
                   0.593, 0.665, -3)
    paint_factor = sat(sub(1.0, mul(metal, 1.16)), -3)

    faded = mix(pigment, (0.795, 0.784, 0.700),
                product(paint_factor, broad, 0.176), 1,
                label="UV chalking")
    repair_colour = mix(pigment, (0.875, 0.915, 0.895), 1.0,
                        1, 'MULTIPLY')
    base = mix(faded, repair_colour, product(repairs, paint_factor, 0.79),
               2, label="Touch-up paint")

    variation = mix((0.881, 0.892, 0.886), (1.073, 1.058, 1.030),
                    medium, 1)
    base = mix(base, variation, 0.70, 3, 'MULTIPLY')

    oxide_colour = mix((0.041, 0.013, 0.005),
                       (0.245, 0.070, 0.016),
                       ramp(broken, 0.30, 0.72, 0), 2)
    oxide_colour = mix(oxide_colour, (0.348, 0.125, 0.034),
                       product(chips, activity, 0.37), 3)
    primer = mix((0.104, 0.039, 0.020), (0.212, 0.091, 0.046),
                 medium, 2)
    exposed = mix((0.148, 0.170, 0.171), (0.280, 0.294, 0.287),
                  broken, 2)

    undercoat = mix(exposed, primer, product(paint_factor, 0.67), 3)
    colour = mix(base, undercoat, paint_loss, 4)
    colour = mix(colour, oxide_colour, oxide, 5,
                 label="Oxide in failed paint")
    colour = mix(colour, (0.202, 0.073, 0.021),
                 mul(wash, 0.68), 6, label="Downward staining")
    colour = mix(colour, (0.155, 0.063, 0.022),
                 mul(plate_bleed, 0.50), 7)

    dirt_field = ramp(total(mul(medium, 0.52), mul(broken, 0.28),
                            mul(water, 0.20)), 0.287, 0.691, 0)
    grime = product(dirt_zone, add(0.13, mul(dirt_field, 0.54)))
    colour = mix(colour, (0.023, 0.029, 0.024), grime, 8,
                 label="Grease and retained dirt")

    salt_field = ramp(total(mul(chips, 0.38), mul(broken, 0.32),
                            mul(water, 0.30)), 0.541, 0.704, 0)
    salt = product(salt_field,
                   add(0.035, mul(dirt_zone, 0.265)),
                   inv(mul(contact, 0.81)))
    colour = mix(colour, (0.642, 0.666, 0.610), salt, 9,
                 label="Dried Atlantic spray")

    contact_colour = mix((0.239, 0.266, 0.270),
                         (0.477, 0.505, 0.502), medium, 3)
    colour = mix(colour, contact_colour, contact, 10,
                 label="Burnished working faces")

    tint = mix((0.917, 0.923, 0.921), (1.059, 1.052, 1.042),
               grain, 6)
    colour = mix(colour, tint, 0.50, 11, 'MULTIPLY')

    metallic = choose(metal, 0.75, product(paint_loss, 0.82), 4)
    metallic = mul(metallic, inv(mul(oxide, 0.96)), 5)
    metallic = mul(metallic, inv(mul(grime, 0.48)), 6)
    metallic = sat(choose(metallic, 0.965, contact, 7), 8)

    roughness = total(rough, mul(sub(medium, 0.50), 0.166),
                      mul(oxide, 0.194), mul(salt, 0.12),
                      mul(grime, 0.060))
    roughness = choose(roughness,
                       add(0.198, mul(grain, 0.106)), contact, 8)
    roughness = maximum(0.16, minimum(0.89, roughness, 9), 9)

    # Weld crowns and their shallow heat-affected troughs. These are
    # normal-map features so small seams do not consume silhouette faces.
    weld_class = sat(total(is_post, is_rail, plate_fillet,
                           mul(is_turn, b)), 0)
    weld_width = add(0.0031, mul(broken, 0.0022), 0)
    weld_bead = product(weld_class, near(seam, weld_width, 0))
    weld_side = product(weld_class,
                        near(absolute(sub(seam, 0.0055), 0), 0.0034, 0))
    scallop = noise(co, 192.0, 2.0, 0.62, -8, 0.14,
                    "Weld deposition")
    welded = sub(product(weld_bead, add(0.49, mul(scallop, 0.44))),
                 mul(weld_side, 0.12), 2)

    # Restrained plate dishing, with restrained edges at the seating
    # perimeter. No displacement is used.
    safe_a = maximum(a, 0.001, -5)
    safe_b = maximum(b, 0.001, -5)
    panel_u = sat(mathnode('DIVIDE', au, safe_a, -5), -5)
    panel_v = sat(mathnode('DIVIDE', av, safe_b, -5), -5)
    bowl_u = inv(mul(panel_u, panel_u), -4)
    bowl_v = inv(mul(panel_v, panel_v), -4)
    hollow = product(is_plate, bowl_u, bowl_v,
                     near(top_dist, 0.006, -3),
                     add(0.43, mul(broad, 0.53)))
    pitting = product(oxide, sub(chips, 0.51))
    texture_height = total(
        mul(sub(grain, 0.5), 0.048),
        mul(sub(chips, 0.5), 0.066),
        mul(sub(broken, 0.5), 0.036),
        mul(pitting, 0.21),
        mul(paint_loss, -0.081),
        mul(salt, 0.071),
        mul(welded, 0.69),
        mul(hollow, -0.79))

    bump = node("ShaderNodeBump", 11, "Welds, dish and coating relief")
    bump.inputs['Distance'].default_value = 0.00205
    bump.inputs['Strength'].default_value = 0.58
    feed(bump.inputs['Height'], texture_height)

    bsdf = node("ShaderNodeBsdfPrincipled", 13, "Atlantic steel")
    feed(bsdf.inputs['Base Color'], colour)
    feed(bsdf.inputs['Metallic'], metallic)
    feed(bsdf.inputs['Roughness'], roughness)
    feed(bsdf.inputs['Normal'], bump.outputs['Normal'])

    output = node("ShaderNodeOutputMaterial", 15)
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


# --------------------------------------------------------------------
# Mesh construction
# --------------------------------------------------------------------

def unit(vec):
    vec = V(vec)
    if vec.length_squared < 1.0e-16:
        raise ValueError("Degenerate direction")
    return vec.normalized()


def frame(axis, hint=None):
    w = unit(axis)
    if hint is None:
        hint = X if abs(w.x) < 0.88 else Y
    u = V(hint) - w * w.dot(V(hint))
    if u.length_squared < 1.0e-12:
        hint = Z if abs(w.z) < 0.90 else Y
        u = hint - w * w.dot(hint)
    u.normalize()
    return u, w.cross(u).normalized(), w


class Builder:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.service = []
        self.local = []
        self.enamel = []
        self.stock = []
        self.kind = []
        self.dimensions = []
        self.fasten = []
        self.seating = []
        self.detail = []
        self.smooth = []
        self.sharp = set()
        self.tris = 0

    def vertex(self, co, service, local=ZERO):
        idx = len(self.verts)
        self.verts.append(tuple(co))
        self.service.append(tuple(service))
        self.local.append(tuple(local))
        return idx

    def face(self, indices, material, detail, smooth=False,
             kind=FITTING, dimensions=ZERO, fasten=ZERO, seating=ZERO):
        self.faces.append(tuple(indices))
        self.enamel.append((*material[0], 1.0))
        self.stock.append(tuple(material[1:]))
        self.kind.append(float(kind))
        self.dimensions.append(tuple(dimensions))
        self.fasten.append(tuple(fasten))
        self.seating.append(tuple(seating))
        self.detail.append(float(detail))
        self.smooth.append(bool(smooth))
        self.tris += len(indices) - 2

    def hard(self, ring):
        for i, a in enumerate(ring):
            b = ring[(i + 1) % len(ring)]
            self.sharp.add((min(a, b), max(a, b)))

    def shell(self, loops, material, detail=1.0, smooth=True,
              services=None, locals_=None, hard=(), closed=False,
              kind=FITTING, dimensions=ZERO, fasten=ZERO,
              seating=ZERO, capmat=None, segment_dims=None):
        n = len(loops[0])
        rings = []
        for k, loop in enumerate(loops):
            ring = []
            for j, p in enumerate(loop):
                age = services[k] if services is not None else (0.13, 0.15, 0.0)
                if isinstance(age, list):
                    age = age[j]
                loc = locals_[k][j] if locals_ is not None else ZERO
                ring.append(self.vertex(p, age, loc))
            rings.append(ring)

        segmented = isinstance(material, list)
        count = len(rings) if closed else len(rings) - 1

        for k in range(count):
            ra = rings[k]
            rb = rings[(k + 1) % len(rings)]
            mat = material[k] if segmented else material
            dims = segment_dims[k] if segment_dims is not None else dimensions
            for j in range(n):
                jj = (j + 1) % n
                self.face((ra[j], ra[jj], rb[jj], rb[j]),
                          mat, detail, smooth, kind, dims, fasten, seating)

        if not closed:
            m0 = material[0] if segmented else material
            m1 = material[-1] if segmented else material
            if capmat is not None:
                m0, m1 = capmat
            d0 = segment_dims[0] if segment_dims is not None else dimensions
            d1 = segment_dims[-1] if segment_dims is not None else dimensions
            self.face(rings[0][::-1], m0, max(0.15, detail * 0.31),
                      False, kind, d0, fasten, seating)
            self.face(rings[-1], m1, detail,
                      False, kind, d1, fasten, seating)
            if smooth:
                self.hard(rings[0])
                self.hard(rings[-1])

        for k in hard:
            self.hard(rings[k])
        return rings


def lathe(origin, axis, profile, sides, material, detail=0.8,
          hard=(), smooth=True, phase=0.0, hint=None,
          capmat=None, kind=TURNED, dims=None, welded=0.65):
    origin = V(origin)
    u, v, w = frame(axis, hint)
    radial = [(math.cos(phase + TAU * j / sides),
               math.sin(phase + TAU * j / sides))
              for j in range(sides)]

    loops, services, local = [], [], []
    bottom = profile[0][0]
    top = profile[-1][0]

    for item in profile:
        h, r = item[:2]
        edge = item[2] if len(item) > 2 else 0.15
        dirt = item[3] if len(item) > 3 else 0.18
        rub = item[4] if len(item) > 4 else 0.0
        center = origin + w * h
        loops.append([center + (u * ca + v * sa) * r
                      for ca, sa in radial])
        services.append((edge, dirt, rub))
        local.append([(r * ca, r * sa, h if kind == POST else h - bottom)
                      for ca, sa in radial])

    if dims is None:
        dims = (top - bottom, welded, 1.0 if abs(w.z) > 0.88 else 0.0)

    return B.shell(loops, material, detail, smooth, services,
                   local, hard, False, kind, dims, capmat=capmat)


def cylinder(a, b, r, sides, material, detail=0.8,
             smooth=True, rub=0.0, welded=0.60):
    a, b = V(a), V(b)
    return lathe(a, b - a,
                 [(0.0, r, 0.32, 0.31, rub),
                  ((b - a).length, r, 0.35, 0.18, rub)],
                 sides, material, detail, smooth=smooth, welded=welded)


def rect_points(width, depth, clip=0.0):
    a, b = width * 0.5, depth * 0.5
    t = min(clip, a * 0.80, b * 0.80)
    if t <= 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [
        (-a + t, -b), (a - t, -b), (a, -b + t),
        (a, b - t), (a - t, b), (-a + t, b),
        (-a, b - t), (-a, -b + t)
    ]


def plate(center, u, v, width, depth, thickness, material,
          detail=0.8, clip=0.0, bevel=0.0,
          bolts=ZERO, seat=(0.0, 0.0), dirt=0.42):
    center = V(center)
    u, v = unit(u), unit(v)
    w = unit(u.cross(v))
    bevel = min(bevel, thickness * 0.37,
                width * 0.13, depth * 0.13)

    levels = [(-thickness * 0.5, 0.0)]
    if bevel > 0.0001:
        levels.append((thickness * 0.5 - bevel, 0.0))
    levels.append((thickness * 0.5, bevel))

    loops, local, services = [], [], []
    for k, (z, inset) in enumerate(levels):
        corners = rect_points(
            width - 2 * inset, depth - 2 * inset,
            max(0.0005, clip - inset * 0.38) if clip else 0.0)
        loops.append([center + u * a + v * b + w * z
                      for a, b in corners])
        local.append([(a, b, z - thickness * 0.5)
                      for a, b in corners])
        services.append((0.21 if k == 0 else 0.29,
                         min(1.0, dirt + (0.24 if k == 0 else 0.0)),
                         0.0))

    return B.shell(
        loops, material, detail, False, services, local,
        kind=PLATE, dimensions=(width * 0.5, depth * 0.5, thickness),
        fasten=bolts,
        seating=(seat[0], seat[1], 1.0 if abs(w.z) < 0.42 else 0.0))


def prism(origin, u, v, poly, bottom, top, material,
          detail=0.8, dirt=0.28, rub=0.0):
    u, v = unit(u), unit(v)
    w = unit(u.cross(v))
    origin = V(origin)
    poly = list(poly)
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1]
               - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly)))
    if area < 0:
        poly.reverse()

    loops = [[origin + u * x + v * y + w * z for x, y in poly]
             for z in (bottom, top)]
    return B.shell(loops, material, detail, False,
                   [(0.34, dirt, rub), (0.41, dirt, rub)])


def bolt(p, axis, size=0.013, height=0.012,
         material=GALV, detail=1.0, bevel=False):
    p, axis = V(p), unit(axis)
    profile = [(-0.0025, size, 0.44, 0.83, 0.0)]
    if bevel:
        profile.append((height * 0.75, size, 0.68, 0.39, 0.09))
        profile.append((height, size * 0.82, 0.66, 0.29, 0.13))
    else:
        profile.append((height, size, 0.66, 0.33, 0.08))
    lathe(p, axis, profile, 6, material, detail,
          smooth=False, phase=random.uniform(0.0, PI / 3),
          welded=0.79)


def sweep(points, radius, sides, material, detail=1.0,
          hint=None, closed=False, service=None, kind=FITTING,
          segment_dims=None):
    points = [V(p) for p in points]
    n = len(points)
    tangents = []
    for i in range(n):
        if not closed and i == 0:
            t = unit(points[1] - points[0])
        elif not closed and i == n - 1:
            t = unit(points[-1] - points[-2])
        else:
            before = unit(points[i] - points[(i - 1) % n])
            after = unit(points[(i + 1) % n] - points[i])
            t = unit(before + after)
        tangents.append(t)

    u, v, t = frame(tangents[0], hint)
    loops = []
    services = []

    for i, p in enumerate(points):
        t = tangents[i]
        u = u - t * u.dot(t)
        if u.length_squared < 1.0e-12:
            u, v, t = frame(t)
        else:
            u.normalize()
            v = unit(t.cross(u))
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        loops.append([
            p + (u * math.cos(TAU * j / sides)
                 + v * math.sin(TAU * j / sides)) * r
            for j in range(sides)])
        if service is None:
            services.append((0.20, 0.22, 0.0))
        elif isinstance(service, list):
            services.append(service[i])
        else:
            services.append(service)

    return B.shell(loops, material, detail, True, services,
                   closed=closed, kind=kind, segment_dims=segment_dims)


def oval(center, long_axis, width_axis, length, width,
         wire, material, detail=0.8, segments=4, sides=5):
    # Stadium links use analytic tangents at the ends of the straight
    # portions, avoiding the flattened, twisted corners of a torus bend.
    e = unit(long_axis)
    f = unit(V(width_axis) - e * e.dot(V(width_axis)))
    normal = unit(e.cross(f))
    center = V(center)
    straight = (length - width) * 0.5
    radius = width * 0.5 - wire
    loops, services = [], []

    for sign in (1, -1):
        for j in range(segments + 1):
            angle = -PI * 0.5 + PI * j / segments
            if sign < 0:
                angle += PI
            radial = e * math.cos(angle) + f * math.sin(angle)
            path = center + e * (straight * sign) + radial * radius
            # The binormal and outward radial form a positive frame
            # about the local direction of travel.
            loop = []
            ages = []
            for k in range(sides):
                phi = TAU * k / sides
                loop.append(path + wire * (
                    normal * math.cos(phi) + radial * math.sin(phi)))
                contact = max(0.0, -math.sin(phi))
                contact *= abs(math.cos(angle)) ** 2
                ages.append((0.19 + 0.23 * contact,
                             0.37, 0.12 + 0.52 * contact))
            loops.append(loop)
            services.append(ages)

    return B.shell(loops, material, detail, True,
                   services, closed=True)


def path_sampler(points):
    pts = [V(p) for p in points]
    lengths = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        lengths.append(lengths[-1] + (b - a).length)

    def sample(d):
        d = max(0.0, min(d, lengths[-1]))
        for i in range(1, len(pts)):
            if d <= lengths[i]:
                t = (d - lengths[i - 1]) / (lengths[i] - lengths[i - 1])
                return pts[i - 1].lerp(pts[i], t)
        return pts[-1].copy()

    return lengths[-1], sample


# --------------------------------------------------------------------
# Measured vessel stations. Positive longitudinal distances point -Y.
# --------------------------------------------------------------------

STATIONS = [
    (3.31, 10.45, 1.11),
    (3.31, 11.34, 1.13),
    (3.30, 12.25, 1.17),
    (3.27, 13.10, 1.42),
    (3.20, 13.97, 1.44),
    (3.14, 14.80, 1.46),
    (2.99, 15.55, 1.49),
    (2.89, 16.05, 1.51),
    (2.34, 16.96, 1.56),
    (1.43, 17.74, 1.62),
    (0.55, 18.27, 1.67),
    (0.05, 18.49, 1.70)
]

BITTS = [
    (3.31, 2.50, 0.77),
    (3.31, 5.40, 0.77),
    (3.31, 8.50, 0.77),
    (3.31, 11.12, 0.78),
    (3.04, 15.29, 1.14)
]

ROLLERS = [
    (2.71, 16.35, 1.24, 1.31),
    (2.01, 17.24, 1.30, 1.36)
]

SCUPPERS = (1.40, 3.60, 6.65, 8.80, 11.80)
HANGERS = ((1.10, 0.77), (6.01, 0.77), (11.58, 0.80))
TYRES = (4.50, 9.22)

TOP_RADII = (0.032, 0.032, 0.034, 0.044, 0.045, 0.045,
             0.046, 0.046, 0.049, 0.049, 0.045, 0.041)
MID_RADII = (0.023, 0.023, 0.025, 0.034, 0.035, 0.035,
             0.037, 0.037, 0.040, 0.040, 0.038, 0.034)
TRIMS = (0.0, 0.0, 0.110, 0.115, 0.0, 0.065,
         0.065, 0.122, 0.145, 0.153, 0.118, 0.045)


def station(side, i):
    x, y, z = STATIONS[i]
    if i == 1:
        y += 0.020
    elif i == 6:
        y += 0.013
    elif i == 11:
        x, y = 0.070, 18.481
    return V((side * x, -y, z))


def post_radius(i):
    if i == 11:
        return 0.036
    if i == 1:
        return 0.041
    return 0.046 if i < 3 else 0.048


def rail_path(level, quality):
    route = []
    radii = []
    trims = []
    anchors = []
    sizes = TOP_RADII if level else MID_RADII

    for side, indices in ((1, range(1, 11)), (-1, range(10, 0, -1))):
        if side == -1:
            route.append(V((0.0, -18.514, 1.70 + 0.34 * level)))
            radii.append(0.041 if level else 0.034)
            trims.append(0.112)
            for s in (1, -1):
                p = station(s, 11)
                anchors.append((p.x, p.y, post_radius(11)))

        for i in indices:
            p = station(side, i)
            route.append(p + Z * (0.34 * level))
            radii.append(sizes[i])
            trims.append(TRIMS[i])
            anchors.append((p.x, p.y, post_radius(i)))

    path, rr, ages = [], [], []

    def append(p, r, bend):
        path.append(p)
        rr.append(r)
        ages.append((0.075 + bend * 0.86,
                     0.095 + bend * 0.14,
                     0.82 if level else 0.045))

    append(route[0], radii[0], 0.27)
    for i in range(1, len(route) - 1):
        p0, p, p1 = route[i - 1], route[i], route[i + 1]
        incoming, outgoing = unit(p - p0), unit(p1 - p)
        angle = math.acos(max(-1.0, min(1.0, incoming.dot(outgoing))))
        bend = min(1.0, angle * 2.65)
        trim = min(trims[i], (p - p0).length * 0.34,
                   (p1 - p).length * 0.34)

        if trim < 0.002 or angle < 0.017:
            append(p, radii[i], bend * 0.50)
            continue

        start = p - incoming * trim
        end = p + outgoing * trim
        ra = radii[i] + (radii[i - 1] - radii[i]) * trim / (p - p0).length
        rb = radii[i] + (radii[i + 1] - radii[i]) * trim / (p1 - p).length
        steps = quality['bend'] + (1 if angle > 0.58 else 0)

        for j in range(steps + 1):
            t = j / steps
            s = 1.0 - t
            pos = start * (s * s) + p * (2.0 * s * t) + end * (t * t)
            size = ra * s * s + radii[i] * 2.0 * s * t + rb * t * t
            append(pos, size, bend * (0.46 + 0.54 * math.sin(t * PI)))

    append(route[-1], radii[-1], 0.27)

    # A split in the long straight spans lets each end retain the
    # correct local weld coordinates without modifying the silhouette.
    points, widths, services = [], [], []
    for i in range(len(path) - 1):
        points.append(path[i])
        widths.append(rr[i])
        services.append(ages[i])
        if (path[i + 1] - path[i]).length > 0.315:
            points.append(path[i].lerp(path[i + 1], 0.50))
            widths.append(0.5 * (rr[i] + rr[i + 1]))
            services.append((0.057, 0.085, 0.82 if level else 0.045))
    points.append(path[-1])
    widths.append(rr[-1])
    services.append(ages[-1])

    dims = []
    for p, q in zip(points[:-1], points[1:]):
        mid = (p + q) * 0.5
        closest = min(anchors,
                      key=lambda a: (mid.x - a[0]) ** 2 + (mid.y - a[1]) ** 2)
        dims.append(closest)

    sweep(points, widths,
          quality['rail'] if level else quality['rail'] - 2,
          HAND if level else IVORY, 1.0, Z, False,
          services, RAIL, dims)


def railwork(q):
    rail_path(0, q)
    rail_path(1, q)

    for side in (-1, 1):
        for i in range(len(STATIONS)):
            p = station(side, i)
            foot = p - Z * 0.34
            crown = p + Z * 0.34
            r = post_radius(i)

            if i == 11:
                transverse, tangent = X, Y
            else:
                tangent = station(side, min(i + 1, 11)) - station(
                    side, max(i - 1, 0))
                tangent.z = 0.0
                tangent.normalize()
                transverse = tangent.cross(Z).normalized()

            if i == 11:
                plate(foot + Z * 0.011, X, Y,
                      0.109, 0.152, 0.022, GREEN, 0.85,
                      0.013, 0.003 if q['feet'] else 0.0,
                      (0.0, 0.054, 0.010), (0.0, 0.044), 0.67)
                for s in (-1, 1):
                    bolt(foot + Y * (s * 0.054) + Z * 0.022,
                         Z, 0.010, 0.010, GALV, 0.85, q['bolts'])

            elif i != 1:
                plate(foot + Z * 0.011, transverse, tangent,
                      0.184, 0.135, 0.022, GREEN, 1.0,
                      0.019, 0.0035 if q['feet'] else 0.0,
                      (0.071, 0.0, 0.0135), (0.0, 0.062), 0.69)
                for s in (-1, 1):
                    bolt(foot + transverse * (0.071 * s) + Z * 0.022,
                         Z, 0.0135, 0.012, GALV, 1.0, q['bolts'])

            if i == 11:
                profile = [
                    (0.012, 0.044, 0.40, 0.97, 0.0),
                    (0.030, 0.044, 0.65, 0.90, 0.0),
                    (0.047, 0.034, 0.48, 0.78, 0.0),
                    (0.240, 0.032, 0.09, 0.23, 0.0),
                    (0.313, 0.036, 0.12, 0.17, 0.0),
                    (0.677, 0.036, 0.15, 0.11, 0.0)
                ]
                lathe(foot, Z, profile, q['post'],
                      [GREEN, GREEN, IVORY, IVORY, IVORY],
                      1.0, (1, 2), hint=transverse, kind=POST,
                      dims=(MID_RADII[i], TOP_RADII[i], 0.047))
            else:
                height = 0.671
                if i == 0:
                    height = 0.707
                elif i == 1:
                    height = 0.696

                socket = 0.054 if i == 1 else 0.062
                base = 0.008 if i == 1 else 0.012
                profile = [
                    (base, socket, 0.42, 0.98, 0.0),
                    (0.030, socket, 0.72, 0.94, 0.0),
                    (0.043, r + 0.008, 0.42, 0.82, 0.0),
                    (0.090, r + 0.008, 0.30, 0.69, 0.0),
                    (0.105, r, 0.53, 0.56, 0.0),
                    (height, r, 0.10, 0.085, 0.0)
                ]
                lathe(foot, Z, profile, q['post'],
                      [GREEN, GREEN, GREEN, GREEN, IVORY],
                      1.0, (1, 2, 3, 4), hint=transverse, kind=POST,
                      dims=(MID_RADII[i], TOP_RADII[i], 0.105))

            if i in (0, 1):
                h = 0.030 if i == 0 else 0.018
                lathe(crown, Z,
                      [(h - 0.014, r + 0.001, 0.38, 0.20, 0.11),
                       (h + 0.002, r + 0.001, 0.68, 0.12, 0.35),
                       (h + 0.010, r - 0.008, 0.54, 0.10, 0.46)],
                      q['post'], HAND, 1.0, (1,), welded=0.58)

            if i in (0, 2, 3):
                for s in (-1, 1):
                    prism(foot, transverse * s, Z,
                          [(0.036, 0.019), (0.080, 0.019),
                           (0.050, 0.102), (0.036, 0.117)],
                          -0.006, 0.006, GREEN, 0.92, 0.64)

    # Centreline stem roller with a reduced waist for the chain.
    cylinder((-0.119, -18.451, 1.377),
             (0.119, -18.451, 1.377),
             0.026, 10, IRON, 0.83)
    lathe((0.0, -18.451, 1.377), X,
          [(-0.048, 0.050, 0.52, 0.42, 0.08),
           (-0.035, 0.050, 0.66, 0.35, 0.39),
           (-0.026, 0.040, 0.44, 0.22, 0.71),
           (0.026, 0.040, 0.44, 0.22, 0.71),
           (0.035, 0.050, 0.66, 0.35, 0.39),
           (0.048, 0.050, 0.52, 0.42, 0.08)],
          12, IRON, 0.94, (1, 2, 3, 4), welded=0.22)


# --------------------------------------------------------------------
# Removable guard chains and secured pelican hooks
# --------------------------------------------------------------------

def chain_gates(q):
    for side in (-1, 1):
        for tier in (0, 1):
            base_z = 1.11 + 0.34 * tier
            x = side * 3.31
            span = 0.910

            def gate(d, dz=0.0, dx=0.0):
                return V((x + dx, -10.45 - d,
                          base_z + 0.020 * d / span + dz))

            sag = 0.021 + random.uniform(-0.0024, 0.0024)

            def line(d):
                t = (d - 0.107) / 0.584
                return gate(d, -sag * 4.0 * t * (1.0 - t)
                            - 0.010 * t)

            for end in (0, 1):
                root = span if end else 0.0
                sign = -1 if end else 1
                across = X if end else Z
                extent = 0.112 if end else 0.107
                path = [
                    gate(root + sign * 0.030) - across * 0.026,
                    gate(root + sign * (extent - 0.030)) - across * 0.026,
                    gate(root + sign * (extent - 0.009)) - across * 0.018,
                    gate(root + sign * extent),
                    gate(root + sign * (extent - 0.009)) + across * 0.018,
                    gate(root + sign * (extent - 0.030)) + across * 0.026,
                    gate(root + sign * 0.030) + across * 0.026
                ]
                sweep(path, 0.009, 6, GALV, 1.0,
                      Z if end else X, service=(0.44, 0.36, 0.21))

            for j in range(9):
                d = 0.1224 + j * 0.0610
                p = line(d)
                along = unit(line(d + 0.002) - line(d - 0.002))
                across = X if j % 2 == 0 else Z
                twist = random.uniform(-0.075, 0.075)
                across = across * math.cos(twist) + along.cross(
                    across) * math.sin(twist)
                oval(p, along, across, 0.0882, 0.0445, 0.0068,
                     GALV if random.random() > 0.24 else IRON,
                     1.0, q['gate_arc'], q['wire'])

            # The eye remains captured by the last oval link.
            oval(gate(0.657, -0.012), -Y, Z,
                 0.066, 0.042, 0.0076, GALV,
                 1.0, q['gate_arc'], q['wire'])

            datum = gate(0.0)
            jaw = [
                (0.673, -0.023), (0.710, -0.026),
                (0.764, -0.025), (0.790, -0.024),
                (0.807, -0.018), (0.818, -0.007),
                (0.819, 0.008), (0.813, 0.021),
                (0.801, 0.028), (0.786, 0.027),
                (0.774, 0.019), (0.773, 0.012),
                (0.792, 0.015), (0.803, 0.009),
                (0.805, -0.001), (0.798, -0.010),
                (0.778, -0.011), (0.709, -0.006),
                (0.674, -0.006)
            ]
            jaw = [(d, z + d * 0.020 / span) for d, z in jaw]
            prism(datum, -Y, Z, jaw, -0.009, 0.009,
                  GALV, 1.0, 0.30, 0.28)

            lever = [
                (0.673, 0.003), (0.685, -0.009),
                (0.707, -0.007), (0.758, 0.009),
                (0.791, 0.012), (0.795, 0.022),
                (0.761, 0.024), (0.703, 0.011),
                (0.681, 0.017)
            ]
            lever = [(d, z + d * 0.020 / span) for d, z in lever]
            prism(datum, -Y, Z, lever, -0.0065, 0.0065,
                  IRON, 1.0, 0.33, 0.21)

            plate(gate(0.710, -0.004), X, -Y,
                  0.027, 0.019, 0.043, IRON, 1.0,
                  0.003, 0.0, dirt=0.37)
            cylinder(gate(0.683, -0.006, -0.015),
                     gate(0.683, -0.006, 0.015),
                     0.008, 7, POLISH, 1.0, rub=0.38)


# --------------------------------------------------------------------
# Mooring bitts and fixed fairlead rollers
# --------------------------------------------------------------------

def bitts_and_rollers(q):
    n = q['bitt']

    for side in (-1, 1):
        for k, (x, y, z) in enumerate(BITTS):
            c = V((side * x, -y, z))
            plate(c, X, Y, 0.220, 0.560, 0.050,
                  GREEN, 1.0, 0.026, 0.0045,
                  (0.083, 0.238, 0.012), (0.160, 0.083), 0.63)

            for sx in (-1, 1):
                for sy in (-1, 1):
                    p = c + X * (sx * 0.083) + Y * (sy * 0.238)
                    bolt(p + Z * 0.025, Z, 0.012, 0.011,
                         GALV, 1.0, q['bitt_bolts'])

            for end in (-1, 1):
                dy = end * 0.160
                if k == 3 and end == -1:
                    dy += 0.021
                if k == 4 and end == -1:
                    dy += 0.008
                p = c + Y * dy

                profile = [
                    (0.018, 0.083, 0.40, 0.97, 0.0),
                    (0.035, 0.083, 0.69, 0.86, 0.02),
                    (0.049, 0.069, 0.34, 0.63, 0.21),
                    (0.199, 0.069, 0.10, 0.21, 0.53),
                    (0.222, 0.085, 0.38, 0.23, 0.61),
                    (0.232, 0.090, 0.54, 0.20, 0.59),
                    (0.250, 0.090, 0.49, 0.17, 0.45),
                    (0.260, 0.079, 0.40, 0.14, 0.15)
                ]

                if not q['bitt_lip']:
                    profile.pop(4)
                    materials = [GREEN, GREEN, IRON, IRON, GALV, IRON]
                    hard = (1, 2, 3, 4, 5)
                else:
                    materials = [GREEN, GREEN, IRON, IRON, GALV, GALV, IRON]
                    hard = (1, 2, 3, 5, 6)

                lathe(p, Z, profile, n, materials, 1.0,
                      hard=hard, capmat=(GREEN, IRON), welded=0.91)

        for x, y, z, head in ROLLERS:
            p = V((side * x, -y, z))
            h = head - z
            lathe(p, Z,
                  [(-0.075, 0.107, 0.48, 0.91, 0.0),
                   (-0.057, 0.111, 0.64, 0.76, 0.0),
                   (-0.045, 0.096, 0.34, 0.49, 0.36),
                   (h - 0.026, 0.096, 0.19, 0.22, 0.63),
                   (h - 0.018, 0.136, 0.51, 0.21, 0.52),
                   (h + 0.008, 0.140, 0.57, 0.19, 0.52),
                   (h + 0.020, 0.126, 0.42, 0.16, 0.17)],
                  n + 2, [GREEN, GREEN, IRON, IRON, GALV, IRON],
                  1.0, (1, 2, 3, 4, 5), welded=0.81)
            bolt(p + Z * (h + 0.020), Z, 0.028,
                 0.011, GALV, 1.0, True)


# --------------------------------------------------------------------
# Windlass and anchor chain
# --------------------------------------------------------------------

def windlass(q):
    c = V((0.0, -16.94, 1.57))
    n = q['drum']

    plate((0.0, -16.91, 1.297), X, Y,
          0.740, 0.870, 0.094, GREEN, 0.94,
          0.044, 0.009, (0.313, 0.369, 0.022), dirt=0.70)
    plate((0.0, -16.91, 1.338), X, Y,
          0.712, 0.809, 0.021, BUFF, 0.95,
          0.026, 0.0035, (0.313, 0.369, 0.022), dirt=0.63)

    for sx in (-1, 1):
        for sy in (-1, 1):
            bolt((sx * 0.313, -16.91 + sy * 0.369, 1.348),
                 Z, 0.022, 0.018, GALV, 0.96, True)

    cylinder(c - X * 0.452, c + X * 0.452,
             0.071, n, IRON, 0.70, rub=0.1)

    for side in (-1, 1):
        direction = X * side

        pedestal = [
            (-0.224, -0.226), (0.224, -0.226),
            (0.211, -0.187), (0.113, 0.018),
            (0.076, 0.067), (-0.076, 0.067),
            (-0.113, 0.018), (-0.211, -0.187)
        ]
        prism(c + direction * 0.410, Y, Z, pedestal,
              -0.022, 0.022, BUFF, 0.98, 0.49)

        plate(c + direction * 0.375 - Z * 0.218,
              X, Y, 0.123, 0.477, 0.035,
              BUFF, 0.96, 0.018, 0.003,
              (0.010, 0.203, 0.018), dirt=0.72)

        for sy in (-1, 1):
            prism(c + Y * (0.126 * sy), direction, Z,
                  [(0.319, -0.214), (0.409, -0.214),
                   (0.409, -0.074), (0.385, -0.074)],
                  -0.009, 0.009, BUFF, 0.90, 0.58)
            bolt(c + direction * 0.365 + Y * (sy * 0.203)
                 - Z * 0.200, Z, 0.018, 0.015, GALV, 0.95, True)

        lathe(c, direction,
              [(0.105, 0.154, 0.45, 0.62, 0.12),
               (0.134, 0.170, 0.51, 0.44, 0.45),
               (0.164, 0.166, 0.20, 0.31, 0.59),
               (0.326, 0.166, 0.14, 0.32, 0.62),
               (0.351, 0.171, 0.45, 0.44, 0.42),
               (0.380, 0.158, 0.51, 0.58, 0.14)],
              n, [IRON, IRON, IRON, IRON, GALV],
              1.0, (1, 2, 3, 4), welded=0.31)

        for rpos in (0.120, 0.370):
            profile = [
                (rpos - 0.032, 0.196, 0.31, 0.39, 0.0),
                (rpos - 0.023, 0.214, 0.65, 0.27, 0.17),
                (rpos - 0.012, 0.220, 0.75, 0.23, 0.54),
                (rpos + 0.013, 0.220, 0.70, 0.24, 0.55),
                (rpos + 0.025, 0.211, 0.59, 0.30, 0.19),
                (rpos + 0.032, 0.194, 0.33, 0.42, 0.0)
            ]
            if q['flange']:
                mats = [BUFF, BUFF, GALV, BUFF, BUFF]
                hard = (1, 2, 3, 4)
            else:
                profile = [profile[j] for j in (0, 2, 3, 5)]
                mats = [BUFF, GALV, BUFF]
                hard = (1, 2)

            lathe(c, direction, profile, n, mats, 1.0,
                  hard, capmat=(BUFF, BUFF), welded=0.45)

        lathe(c, direction,
              [(0.421, 0.098, 0.43, 0.70, 0.0),
               (0.437, 0.098, 0.63, 0.53, 0.02),
               (0.441, 0.077, 0.46, 0.52, 0.11),
               (0.451, 0.077, 0.42, 0.38, 0.17),
               (0.460, 0.059, 0.42, 0.30, 0.16)],
              max(10, n - 4), [GREEN, GREEN, IRON, GALV],
              1.0, (1, 2, 3), welded=0.76)

        for j in range(6):
            a = TAU * j / 6 + PI / 6
            p = (c + direction * 0.437
                 + Y * (0.084 * math.cos(a))
                 + Z * (0.084 * math.sin(a)))
            bolt(p, direction, 0.010, 0.010, GALV, 1.0)

    lathe(c, X,
          [(-0.105, 0.149, 0.48, 0.69, 0.13),
           (-0.077, 0.169, 0.57, 0.47, 0.51),
           (-0.049, 0.169, 0.56, 0.42, 0.65),
           (-0.034, 0.152, 0.33, 0.61, 0.47),
           (0.034, 0.152, 0.33, 0.61, 0.47),
           (0.049, 0.169, 0.56, 0.42, 0.65),
           (0.077, 0.169, 0.57, 0.47, 0.51),
           (0.105, 0.149, 0.48, 0.69, 0.13)],
          n, [IRON, GALV, IRON, CHAIN, IRON, GALV, IRON],
          0.96, (1, 2, 3, 4, 5, 6), welded=0.22)

    sp = V((0.0, -16.743, 1.347))
    lathe(sp, Z,
          [(-0.006, 0.093, 0.47, 0.92, 0.0),
           (0.018, 0.093, 0.64, 0.78, 0.0),
           (0.042, 0.079, 0.72, 0.57, 0.23),
           (0.050, 0.072, 0.70, 0.42, 0.49)],
          12, GREEN, 0.90, (1, 2), capmat=(GREEN, DARK))
    cylinder(sp + Z * 0.048, sp + Z * 0.053,
             0.055, 12, DARK, 0.70, welded=0.1)

    # The cable bends smoothly over the stem roller, wraps the gypsy
    # and returns into the spurling-pipe mouth.
    path = [V((0.0, -18.548, 0.550)),
            V((0.0, -18.548, 1.368))]

    for j in range(1, 11):
        angle = PI * 0.5 * j / 10
        path.append(V((0.0, -18.453 - 0.095 * math.cos(angle),
                       1.368 + 0.095 * math.sin(angle))))

    path.extend([
        V((0.0, -18.160, 1.468)),
        V((0.0, -17.825, 1.473)),
        V((0.0, -17.410, 1.620))
    ])

    for j in range(19):
        angle = 0.349 - j * (0.349 + PI * 0.5) / 18
        path.append(V((0.0, -16.94 - 0.198 * math.sin(angle),
                       1.57 + 0.198 * math.cos(angle))))

    path.append(V((0.0, -16.742, 1.393)))
    distance, sample = path_sampler(path)
    count = max(2, round(distance / 0.104))
    pitch = distance / count

    for j in range(count + 1):
        d = j * pitch
        p = sample(d)
        along = unit(sample(d + 0.035) - sample(d - 0.035))
        across = X if j % 2 == 0 else unit(along.cross(X))

        if d < 0.71:
            width = 0.103
        elif d < 1.14:
            width = 0.074
        else:
            width = 0.082

        angle = random.uniform(-0.036, 0.036)
        across = across * math.cos(angle) + along.cross(across) * math.sin(angle)
        oval(p, along, across, pitch + 0.0398, width,
             0.0099, CHAIN if random.random() > 0.16 else GALV,
             0.93 if d > 0.8 else 0.50,
             q['anchor_arc'], q['wire'])


# --------------------------------------------------------------------
# Hull-side freeing-port hardware
# --------------------------------------------------------------------

def scuppers(q):
    for side in (-1, 1):
        out = X * side
        longitudinal = Y * side

        for y in SCUPPERS:
            c = V((side * 3.410, -y, 0.160))

            plate(c, longitudinal, Z,
                  0.400, 0.150, 0.020, NAVY, 0.51,
                  0.017, 0.0025 if q['flaps'] else 0.0,
                  (0.179, 0.042, 0.008), dirt=0.60)

            plate(c + out * 0.012, longitudinal, Z,
                  0.349, 0.103, 0.010, DARK, 0.41,
                  0.011, 0.0, dirt=0.73)

            plate(c + out * 0.020, longitudinal, Z,
                  0.330, 0.090, 0.012, NAVY, 0.55,
                  0.011, 0.002 if q['flaps'] else 0.0,
                  dirt=0.57)

            hinge = c + out * 0.026 + Z * 0.060
            cylinder(hinge - Y * 0.193, hinge + Y * 0.193,
                     0.010, 7, GALV, 0.56, rub=0.11)

            for sign in (-1, 1):
                p = hinge + Y * (sign * 0.127)
                cylinder(p - Y * 0.025, p + Y * 0.025,
                         0.015, 7, IRON, 0.55, rub=0.12)
                plate(p - Z * 0.022 - out * 0.010,
                      longitudinal, Z, 0.042, 0.049,
                      0.016, NAVY, 0.57, dirt=0.54)

            if q['scupper_bolts']:
                for sign in (-1, 1):
                    bolt(c + Y * (sign * 0.179)
                         - Z * 0.042 + out * 0.010,
                         out, 0.008, 0.006, GALV, 0.5)


# --------------------------------------------------------------------
# Steel fender suspension fittings without the separate soft gear
# --------------------------------------------------------------------

def fender_hardware(q):
    for side in (-1, 1):
        out = X * side

        for y, z in HANGERS:
            c = V((side * 3.16, -y, z))

            prism(c, out, Z,
                  [(-0.150, -0.038), (0.088, -0.038),
                   (0.150, -0.009), (0.150, 0.033),
                   (0.115, 0.045), (-0.150, 0.045)],
                  -0.015, 0.015, GREEN, 0.76, 0.55)

            for offset in (-0.105, 0.075):
                bolt(c + out * offset + Y * 0.015, Y,
                     0.012, 0.009, GALV, 0.76)

            start = V((side * 3.289, -y, z + 0.029))
            arm = [
                start,
                V((side * 3.501, -y, z + 0.029)),
                V((side * 3.532, -y, z + 0.026)),
                V((side * 3.555, -y, z + 0.015)),
                V((side * 3.573, -y, z - 0.008)),
                V((side * 3.579, -y, z - 0.035)),
                V((side * 3.579, -y, z - 0.217))
            ]
            sweep(arm, 0.015, q['arm'], GALV, 0.73, Y,
                  service=[
                      (0.48, 0.62, 0.08), (0.15, 0.28, 0.08),
                      (0.29, 0.24, 0.12), (0.45, 0.22, 0.19),
                      (0.51, 0.24, 0.21), (0.30, 0.28, 0.14),
                      (0.51, 0.52, 0.26)
                  ])

            p = V((side * 3.579, -y, z - 0.245))
            oval(p, Z, out, 0.079, 0.052, 0.008,
                 IRON, 0.69, q['hanger_arc'], q['wire'])

    for side in (-1, 1):
        for station_y in TYRES:
            for end in (-1, 1):
                start = V((side * 3.330,
                           -(station_y + end * 0.225), 0.760))
                finish = V((side * 3.540,
                            -(station_y + end * 0.135), 0.495))
                e = unit(finish - start)
                across = unit(Y - e * e.dot(Y))
                normal = unit(e.cross(across))

                plate(start + Z * 0.025 - X * (side * 0.013),
                      X, Y, 0.097, 0.061, 0.042,
                      GREEN, 0.73, 0.009,
                      0.003 if q['shackle_bevel'] else 0.0,
                      dirt=0.65)

                path = [
                    start - across * 0.022 - e * 0.014,
                    start - across * 0.022 + e * 0.032,
                    start - across * 0.016 + e * 0.051,
                    start + e * 0.060,
                    start + across * 0.016 + e * 0.051,
                    start + across * 0.022 + e * 0.032,
                    start + across * 0.022 - e * 0.014
                ]
                sweep(path, 0.010, 6, GALV, 0.75, normal,
                      service=(0.41, 0.51, 0.23))
                cylinder(start - across * 0.034,
                         start + across * 0.034,
                         0.011, 6, IRON, 0.76, rub=0.21)

                for k in range(4):
                    d = 0.091 + k * 0.0826
                    p = start + e * d
                    width_axis = normal if k % 2 == 0 else across
                    twist = random.uniform(-0.055, 0.055)
                    width_axis = (width_axis * math.cos(twist)
                                  + e.cross(width_axis) * math.sin(twist))
                    oval(p, e, width_axis,
                         0.113, 0.061, 0.0076,
                         CHAIN if k != 3 else GALV,
                         0.63, q['hanger_arc'], q['wire'])


# --------------------------------------------------------------------
# Budgeted tessellation. Every candidate includes the complete assembly.
# The final count uses actual generated polygons and is checked again
# after Blender has triangulated the mesh.
# --------------------------------------------------------------------

def build(quality):
    global B
    random.seed(SEED)
    B = Builder()
    railwork(quality)
    chain_gates(quality)
    bitts_and_rollers(quality)
    windlass(quality)
    scuppers(quality)
    fender_hardware(quality)
    return B


quality = {
    'rail': 10,
    'post': 10,
    'bitt': 10,
    'drum': 16,
    'bend': 2,
    'gate_arc': 4,
    'anchor_arc': 3,
    'hanger_arc': 3,
    'wire': 5,
    'arm': 7,
    'feet': False,
    'bolts': False,
    'bitt_bolts': False,
    'bitt_lip': False,
    'flange': False,
    'flaps': False,
    'scupper_bolts': False,
    'shackle_bevel': False
}

best = build(quality)

reductions = [
    ('hanger_arc', 2),
    ('anchor_arc', 2),
    ('gate_arc', 3),
    ('post', 9),
    ('bitt', 9),
    ('drum', 14),
    ('rail', 9),
    ('arm', 6),
    ('post', 8),
    ('bitt', 8),
    ('wire', 4),
    ('bend', 1),
    ('drum', 12)
]

for key, value in reductions:
    if best.tris <= LIMIT:
        break
    quality[key] = value
    best = build(quality)

if best.tris > LIMIT:
    raise RuntimeError("Complete rail assembly exceeds the triangle budget")

upgrades = [
    ('wire', 5),
    ('rail', 11),
    ('gate_arc', 4),
    ('post', 10),
    ('anchor_arc', 3),
    ('bitt', 10),
    ('hanger_arc', 3),
    ('drum', 16),
    ('bend', 2),
    ('feet', True),
    ('rail', 12),
    ('bolts', True),
    ('bitt', 11),
    ('drum', 18),
    ('post', 11),
    ('bitt_lip', True),
    ('flange', True),
    ('anchor_arc', 4),
    ('hanger_arc', 4),
    ('bend', 3),
    ('arm', 8),
    ('bitt_bolts', True),
    ('scupper_bolts', True),
    ('flaps', True),
    ('shackle_bevel', True),
    ('rail', 13),
    ('post', 12),
    ('bitt', 12),
    ('drum', 20),
    ('rail', 14),
    ('wire', 6),
    ('gate_arc', 5),
    ('anchor_arc', 5),
    ('hanger_arc', 5),
    ('bend', 4),
    ('drum', 22),
    ('rail', 16),
    ('post', 14),
    ('bitt', 14)
]

for key, value in upgrades:
    if quality[key] >= value:
        continue
    trial = dict(quality)
    trial[key] = value
    candidate = build(trial)
    if candidate.tris <= LIMIT:
        best = candidate
        quality = trial

for key, maximum_value in (
        ('drum', 28), ('rail', 20), ('post', 16),
        ('bitt', 16), ('arm', 12)):
    while quality[key] < maximum_value:
        trial = dict(quality)
        trial[key] += 1
        candidate = build(trial)
        if candidate.tris > LIMIT:
            break
        best = candidate
        quality = trial

B = best


# --------------------------------------------------------------------
# Final static object, single Principled material and bake attributes.
# --------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronRails")
mesh.from_pydata(B.verts, [], B.faces)
mesh.update(calc_edges=True)

material = make_material()
mesh.materials.append(material)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = 0
    polygon.use_smooth = B.smooth[i]


def float_attribute(name, domain, values):
    data = mesh.attributes.new(name, 'FLOAT', domain)
    data.data.foreach_set("value", values)


def vector_attribute(name, domain, values):
    data = mesh.attributes.new(name, 'FLOAT_VECTOR', domain)
    data.data.foreach_set("vector", [v for xyz in values for v in xyz])


def colour_attribute(name, domain, values):
    data = mesh.attributes.new(name, 'FLOAT_COLOR', domain)
    data.data.foreach_set("color", [v for rgba in values for v in rgba])


float_attribute("detail", 'FACE', B.detail)
float_attribute("fabrication", 'FACE', B.kind)
colour_attribute("enamel", 'FACE', B.enamel)
vector_attribute("stock", 'FACE', B.stock)
vector_attribute("dimensions", 'FACE', B.dimensions)
vector_attribute("fasten", 'FACE', B.fasten)
vector_attribute("seating", 'FACE', B.seating)
vector_attribute("service", 'POINT', B.service)
vector_attribute("worklocal", 'POINT', B.local)

sharp = mesh.attributes.get("sharp_edge")
if sharp is None:
    sharp = mesh.attributes.new("sharp_edge", 'BOOLEAN', 'EDGE')

for edge in mesh.edges:
    a, b = edge.vertices
    sharp.data[edge.index].value = (
        (min(a, b), max(a, b)) in B.sharp
    )

mesh.update()

# Validate every separate closed solid. Components are intentionally
# overlapped at welds, bolted seats and mechanical bearing interfaces.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()
bm.faces.ensure_lookup_table()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError("Open or non-manifold rail component")

if any(not edge.is_contiguous for edge in bm.edges):
    bm.free()
    raise RuntimeError("Inconsistent winding in rail component")

unvisited = set(bm.faces)
changed = False

while unvisited:
    first = unvisited.pop()
    component = [first]
    stack = [first]

    while stack:
        face = stack.pop()
        for edge in face.edges:
            for neighbour in edge.link_faces:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    component.append(neighbour)
                    stack.append(neighbour)

    reference = component[0].verts[0].co.copy()
    signed_volume = 0.0

    for face in component:
        verts = list(face.verts)
        a = verts[0].co - reference
        for j in range(1, len(verts) - 1):
            b = verts[j].co - reference
            c = verts[j + 1].co - reference
            signed_volume += a.dot(b.cross(c))

    if abs(signed_volume) < 1.0e-13:
        bm.free()
        raise RuntimeError("Degenerate closed steel component")

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)
        changed = True

if changed:
    bm.normal_update()
    bm.to_mesh(mesh)

bm.free()
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final triangle count exceeds 30000")

obj = bpy.data.objects.new("HeronRails", mesh)
bpy.context.scene.collection.objects.link(obj)

# Preserve the ship datum and all original assembly coordinates.
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
