import bpy
import math
import random
from mathutils import Vector, Quaternion

# BLUE HERON — fixed engine-room installation
# Vessel coordinates, metres. Bow -Y, starboard -X, Z up.
# The ship datum is deliberately retained.
# All geometry is constructed directly as closed solids in one mesh.

random.seed(1986)

V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))
PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt

LIMIT = 52000
TARGET = 51960

# ---------------------------------------------------------------------------
# Physically scaled material library
# ---------------------------------------------------------------------------

materials = []


def rgb(hex_string):
    s = hex_string.lstrip("#")
    a = [int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
        for x in a
    ) + (1.0,)


def make_material(name, base, faded, metallic, roughness,
                  kind="enamel", corrosion=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = rgb(base)

    tree = mat.node_tree
    tree.nodes.clear()
    nodes = tree.nodes
    links = tree.links
    column = [0]

    def node(typ):
        n = nodes.new(typ)
        i = column[0]
        n.location = (-2600 + 225 * (i // 11), 1150 - 210 * (i % 11))
        column[0] += 1
        return n

    def put(socket, value):
        if isinstance(value, str):
            socket.default_value = rgb(value)
        elif isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def math_node(op, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b):
        return math_node("ADD", a, b)

    def sub(a, b):
        return math_node("SUBTRACT", a, b)

    def mul(a, b):
        return math_node("MULTIPLY", a, b)

    def maximum(a, b):
        return math_node("MAXIMUM", a, b)

    def minimum(a, b):
        return math_node("MINIMUM", a, b)

    def absolute(a):
        return math_node("ABSOLUTE", a)

    def sat(a):
        return math_node("ADD", a, 0.0, True)

    def inv(a):
        return sub(1.0, a)

    def smooth(a, lo, hi):
        n = node("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        n.clamp = True
        put(n.inputs["Value"], a)
        put(n.inputs["From Min"], lo)
        put(n.inputs["From Max"], hi)
        put(n.inputs["To Min"], 0.0)
        put(n.inputs["To Max"], 1.0)
        return n.outputs[0]

    def mix(f, a, b):
        n = node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        put(n.inputs[0], f)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def vec(op, a, b):
        n = node("ShaderNodeVectorMath")
        n.operation = op
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs["Vector"]

    def split(a):
        n = node("ShaderNodeSeparateXYZ")
        put(n.inputs[0], a)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def noise(p, scale, detail=3.0, rough=0.58, distortion=0.0):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        put(n.inputs["Vector"], p)
        put(n.inputs["Scale"], scale)
        put(n.inputs["Detail"], detail)
        put(n.inputs["Roughness"], rough)
        put(n.inputs["Distortion"], distortion)
        return n.outputs["Fac"]

    def attr(name, vector=False):
        n = node("ShaderNodeAttribute")
        n.attribute_type = "GEOMETRY"
        n.attribute_name = name
        return n.outputs["Vector" if vector else "Fac"]

    tex = node("ShaderNodeTexCoord")
    p0 = tex.outputs["Object"]
    k = len(materials) + 1
    p = vec("ADD", p0, (3.74 + 1.71 * k, 8.18 - 0.91 * k,
                        2.91 + 1.27 * k))

    wx, wy, wz = split(p0)

    broad = noise(p, 1.29, 3.4, 0.57, 0.19)
    clouds = noise(p, 5.1, 3.6, 0.60, 0.17)
    medium = noise(p, 24.0, 3.3, 0.61, 0.10)
    grain = noise(p, 126.0, 2.5, 0.57, 0.06)
    fine = noise(p, 480.0, 2.0, 0.54)

    # The corrosion, wetness and contact masks are explicitly assigned by
    # construction. Broad painted surfaces have no global rust threshold.
    joint = attr("joint_load")
    oil_load = attr("oil_load")
    touch = attr("contact_polish")
    weld_load = attr("weld_load")
    plate = attr("plate_coord", True)
    bounds = attr("plate_limit", True)
    anchor = attr("fastener_anchor", True)

    u, v, local_z = split(plate)
    hu, hv, surface = split(bounds)
    au, av, anchor_strength = split(anchor)

    du = maximum(0.0, sub(hu, absolute(u)))
    dv = maximum(0.0, sub(hv, absolute(v)))
    perimeter = minimum(du, dv)
    edge = inv(smooth(perimeter, 0.0012, 0.012))
    toe = inv(smooth(perimeter, 0.0005, 0.0048))
    corner = mul(inv(smooth(du, 0.003, 0.041)),
                 inv(smooth(dv, 0.003, 0.046)))
    vertical = smooth(surface, 0.4, 0.9)
    bottom_distance = maximum(0.0, add(v, hv))
    top_distance = maximum(0.0, sub(hv, v))
    low_edge = mul(vertical, inv(smooth(bottom_distance, 0.006, 0.090)))
    low_world = inv(smooth(wz, -2.22, -1.44))

    # Object-space roller repairs. The boundaries are softly feathered and
    # vary at two scales, with broad uninterrupted areas between repairs.
    roller_p = vec("MULTIPLY", p, (1.45, 0.79, 1.11))
    roller = noise(roller_p, 2.15, 2.4, 0.49, 0.14)
    repair_field = add(roller, mul(sub(clouds, 0.5), 0.13))
    repair = smooth(repair_field, 0.606, 0.654)
    fade = add(0.10, mul(broad, 0.43))
    fade = add(fade, mul(repair, 0.28))
    color = mix(fade, base, faded)

    # Restrained chalking, cast texture and accumulated film.
    soft_dirt = mul(inv(smooth(clouds, 0.25, 0.71)), 0.075)
    color = mix(soft_dirt, color, "303930")

    # Vertical flow is sampled in XY, independent of height. The fine field
    # introduces only a small sideways displacement as deposits run down.
    flow_xy = vec("MULTIPLY", p, (1.0, 1.0, 0.0))
    flow_p = vec("MULTIPLY", p, (1.0, 1.0, 0.075))
    flow = noise(flow_xy, 19.5, 2.0, 0.54, 0.13)
    trail_noise = noise(flow_p, 39.0, 2.8, 0.59, 0.19)
    wander = mul(sub(trail_noise, 0.5), 0.008)

    # Streaks originate directly below real fastener positions on plates.
    # Their width and intensity decrease toward the bottom.
    bolt_dx = absolute(add(sub(absolute(u), au), wander))
    fall = sub(av, v)
    run_length = add(0.072, mul(flow, 0.34))
    fraction = sat(math_node("DIVIDE", maximum(fall, 0.0), run_length))
    width = add(0.0016, mul(inv(fraction), 0.0105))
    trail_width = inv(smooth(math_node("DIVIDE", bolt_dx, width),
                            0.23, 1.25))
    below = smooth(fall, -0.002, 0.008)
    taper = mul(inv(smooth(fraction, 0.22, 1.0)), below)
    bolt_run = mul(mul(trail_width, taper), anchor_strength)
    bolt_run = mul(bolt_run, vertical)

    # Local flow from upper welds and the underside of collars.
    top_flow = mul(smooth(flow, 0.575, 0.703),
                   inv(smooth(top_distance, 0.005, 0.19)))
    top_flow = mul(top_flow, vertical)
    top_flow = mul(top_flow, smooth(trail_noise, 0.34, 0.69))

    # Oxidation is permitted only at assigned joints, feet and hardware.
    source = maximum(mul(edge, joint), mul(corner, joint))
    source = maximum(source, mul(low_edge, mul(joint, 0.64)))
    source = maximum(source, mul(joint, mul(toe, 0.93)))
    seam_noise = add(mul(medium, 0.66), mul(grain, 0.34))
    breakup = smooth(seam_noise, 0.405, 0.655)
    corrosion_mask = mul(source, breakup)
    rust_run = maximum(mul(bolt_run, 0.77),
                       mul(top_flow, mul(joint, 0.52)))
    rust_run = mul(rust_run, add(0.42, mul(clouds, 0.56)))
    rust = mul(maximum(corrosion_mask, rust_run), corrosion)

    # A smooth oil film descends from engine joints and collects at feet.
    oil_pattern = add(mul(clouds, 0.58), mul(trail_noise, 0.42))
    wet = mul(oil_load, add(0.38, mul(smooth(oil_pattern, 0.31, 0.69), 0.62)))
    wet = sat(add(wet, mul(mul(oil_load, low_edge), 0.17)))

    grime = mul(maximum(mul(corner, 0.65), mul(low_edge, 0.40)),
                add(0.29, mul(clouds, 0.58)))
    grime = add(grime, mul(low_world, mul(joint, 0.16)))
    grime = add(grime, mul(edge, mul(joint, 0.085)))
    grime = sat(grime)

    rust_color = mix(smooth(medium, 0.31, 0.72),
                     "40291C", "895034")
    rust_color = mix(mul(smooth(grain, 0.51, 0.74), 0.26),
                     rust_color, "AC7043")

    metal_value = metallic
    rough = add(roughness, mul(sub(clouds, 0.5), 0.17))
    rough = add(rough, mul(sub(medium, 0.5), 0.065))
    relief = add(mul(grain, 0.14), mul(fine, 0.052))

    paint_kinds = {"enamel", "pipe", "bed", "deck", "guard", "filter"}

    if kind in paint_kinds:
        # Old primer is visible along occasional broken edges.
        chip_field = add(mul(grain, 0.51), mul(medium, 0.49))
        chip = mul(mul(edge, joint), smooth(chip_field, 0.565, 0.705))
        chip = mul(chip, 0.76 if kind == "bed" else 0.48)
        color = mix(chip, color, "665044")
        color = mix(sat(rust), color, rust_color)
        exposed = mul(chip, mul(touch, 0.71))
        color = mix(exposed, color, "92968B")
        metal_value = sat(add(metallic, mul(exposed, 0.67)))
        metal_value = mul(metal_value, inv(mul(rust, 0.71)))

        salt_zone = maximum(mul(corner, 0.7),
                            mul(low_edge, add(0.10, mul(low_world, 0.42))))
        salt = mul(salt_zone, smooth(medium, 0.50, 0.73))
        salt = mul(salt, 0.17 if kind == "pipe" else 0.105)
        color = mix(salt, color, "B5B8A6")

        # Fine weld crowns, heat-affected toes and shallow panel dishing.
        bead_center = absolute(sub(perimeter, 0.0033))
        weld = mul(inv(smooth(bead_center, 0.0007, 0.0030)), weld_load)
        ripple = mul(add(u, mul(v, 0.92)), 940.0)
        ripple = math_node("SINE", add(ripple, mul(medium, 2.8)))
        weld_height = mul(weld, add(0.61, mul(ripple, 0.11)))
        weld_shadow = mul(weld_load, inv(smooth(perimeter, 0.001, 0.010)))
        color = mix(mul(weld_shadow, 0.095), color, "303D34")

        panel_u = math_node("DIVIDE", u, maximum(hu, 0.001))
        panel_v = math_node("DIVIDE", v, maximum(hv, 0.001))
        hollow_u = inv(sat(mul(panel_u, panel_u)))
        hollow_v = inv(sat(mul(panel_v, panel_v)))
        hollow = mul(mul(hollow_u, hollow_v), weld_load)
        hollow = mul(hollow, add(0.73, mul(clouds, 0.38)))
        relief = add(relief, weld_height)
        relief = sub(relief, mul(hollow, 0.33))
        relief = sub(relief, mul(chip, 0.19))
        rough = add(rough, mul(rust, 0.20))

    elif kind in {"steel", "iron", "brass", "copper", "heat"}:
        oxide_color = {
            "steel": "554335",
            "iron": "443528",
            "brass": "4D6859",
            "copper": "44685D",
            "heat": "39281F",
        }[kind]
        oxidation = mul(rust, 0.73)
        color = mix(oxidation, color, oxide_color)
        metal_value = mul(metallic, inv(mul(oxidation, 0.55)))

        if kind == "heat":
            temper = smooth(add(mul(broad, 0.64), mul(clouds, 0.36)),
                            0.31, 0.70)
            color = mix(mul(temper, 0.50), color, "795336")
            color = mix(mul(inv(temper), 0.32), color, "38342F")
            color = mix(mul(grime, 0.48), color, "201E1A")

        buff = mul(touch, add(0.22, mul(smooth(clouds, 0.32, 0.71), 0.63)))
        bright = {
            "steel": "A8ADA5",
            "iron": "777D75",
            "brass": "D2AA60",
            "copper": "C48255",
            "heat": "8F7A62",
        }[kind]
        color = mix(buff, color, bright)
        rough = sub(rough, mul(buff, 0.125))
        relief = add(mul(grain, 0.068), mul(fine, 0.027))

    elif kind in {"lag_x", "lag_y"}:
        along = wx if kind == "lag_x" else wy
        fold_phase = add(mul(along, 89.8), mul(clouds, 0.54))
        fold = add(0.5, mul(math_node("SINE", fold_phase), 0.5))
        seam = inv(smooth(fold, 0.008, 0.095))
        fabric = noise(p, 305.0, 2.0, 0.51)
        soot = mul(inv(smooth(clouds, 0.24, 0.65)), 0.29)
        color = mix(soot, color, "423A2E")
        color = mix(mul(seam, 0.35), color, "554B3A")
        relief = add(mul(fold, 0.28), mul(fabric, 0.30))
        relief = sub(relief, mul(seam, 0.16))

    elif kind == "glass":
        color = mix(mul(clouds, 0.14), color, "B99549")
        relief = mul(fine, 0.015)

    else:
        relief = add(mul(grain, 0.08), mul(fine, 0.027))

    if kind == "deck":
        # Physical checker pattern in the normal map, with worn crowns.
        a = mul(add(wx, wy), 18.8)
        b = mul(sub(wx, wy), 18.8)

        def lozenge(q, r, offset):
            q = absolute(sub(math_node("FRACT", add(q, offset)), 0.5))
            r = absolute(sub(math_node("FRACT", add(r, offset)), 0.5))
            return inv(smooth(add(mul(q, 2.58), mul(r, 8.0)), 0.58, 0.98))

        tread = maximum(lozenge(a, b, 0.0), lozenge(b, a, 0.5))
        polish = mul(tread, mul(touch, add(0.31, mul(clouds, 0.68))))
        color = mix(polish, color, "92978D")
        metal_value = maximum(metal_value, mul(polish, 0.86))
        rough = sub(rough, mul(polish, 0.17))
        relief = add(mul(relief, 0.25), tread)

    if kind != "glass":
        color = mix(mul(grime, 0.48), color, "282B23")
        color = mix(mul(wet, 0.33), color, "241F15")
        rough = sub(rough, mul(wet, 0.205))
        rough = add(rough, mul(grime, 0.079))

    rough = maximum(0.13, minimum(0.91, rough))

    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = {
        "deck": 0.56,
        "lag_x": 0.48,
        "lag_y": 0.48,
        "glass": 0.07,
        "steel": 0.20,
        "iron": 0.30,
        "brass": 0.17,
        "copper": 0.17,
        "heat": 0.33,
        "rubber": 0.19,
    }.get(kind, 0.36)
    bump.inputs["Distance"].default_value = {
        "deck": 0.0032,
        "lag_x": 0.0021,
        "lag_y": 0.0021,
        "glass": 0.00005,
        "steel": 0.00065,
        "iron": 0.0011,
        "heat": 0.0013,
    }.get(kind, 0.0021)
    put(bump.inputs["Height"], relief)

    bs = node("ShaderNodeBsdfPrincipled")
    bs.location = (2200, 180)
    put(bs.inputs["Base Color"], color)
    put(bs.inputs["Metallic"], metal_value)
    put(bs.inputs["Roughness"], rough)
    put(bs.inputs["Normal"], bump.outputs["Normal"])

    out = node("ShaderNodeOutputMaterial")
    out.location = (2500, 180)
    links.new(bs.outputs["BSDF"], out.inputs["Surface"])

    materials.append(mat)
    return len(materials) - 1


GREEN = make_material("Cast iron | aged green enamel",
                      "405D50", "637A68", 0.09, 0.375, "enamel", 0.52)
GREEN2 = make_material("Castings | darker overhaul enamel",
                       "345148", "516B5C", 0.10, 0.395, "enamel", 0.56)
LIGHT = make_material("Rocker covers | faded green",
                      "637B6D", "859487", 0.08, 0.39, "enamel", 0.42)
DARK = make_material("Engine beds | heavy marine coatings",
                     "263D35", "40574B", 0.12, 0.465, "bed", 0.93)
GREY = make_material("Auxiliaries | service grey",
                     "606E64", "818C7F", 0.10, 0.425, "enamel", 0.61)
BLUE = make_material("Gearbox | blue green enamel",
                     "304C4A", "4A6460", 0.12, 0.41, "enamel", 0.58)
PIPE = make_material("Pipework | grey green enamel",
                     "69796E", "879184", 0.10, 0.405, "pipe", 0.49)
IVORY = make_material("Filters | old cream lacquer",
                      "ACA98F", "CBC6AA", 0.07, 0.41, "filter", 0.39)
RED = make_material("Valve wheels | dark oxide paint",
                    "75362B", "9D5341", 0.12, 0.40, "guard", 0.56)
OCHRE = make_material("Guards | weathered safety ochre",
                      "896633", "AB8951", 0.12, 0.445, "guard", 0.68)
STEEL = make_material("Damp steel | machined surfaces",
                      "59635F", "7F8882", 0.80, 0.34, "steel", 0.48)
IRON = make_material("Dark cast iron",
                     "2E3530", "474D44", 0.62, 0.51, "iron", 0.73)
BOLT = make_material("Fasteners | oiled zinc",
                     "6C7469", "91968A", 0.78, 0.365, "steel", 0.64)
BRASS = make_material("Gunmetal | polished high spots",
                      "87632F", "B68F4D", 0.80, 0.32, "brass", 0.46)
COPPER = make_material("Annealed fuel lines",
                       "77462E", "B4744D", 0.76, 0.35, "copper", 0.40)
HOT = make_material("Exhaust iron | brown heat scale",
                    "43362C", "75543B", 0.65, 0.53, "heat", 0.49)
LAG = make_material("Lagging | sooted woven blanket",
                    "82785F", "A79C7E", 0.02, 0.79, "lag_y", 0.0)
LAGX = make_material("Exhaust trunk | insulating cloth",
                     "776D57", "A29779", 0.02, 0.80, "lag_x", 0.0)
RUBBER = make_material("Nitrile hose and isolators",
                       "181D1A", "30362E", 0.02, 0.65, "rubber", 0.0)
GASKET = make_material("Graphite jointing",
                       "171B18", "2B3029", 0.12, 0.59, "rubber", 0.0)
BLACK = make_material("Vulcanite battery cases",
                      "242B27", "3D443D", 0.035, 0.52, "rubber", 0.0)
DECK = make_material("Chequer plate | boot polished",
                     "43564C", "607165", 0.27, 0.49, "deck", 0.83)
GLASS = make_material("Sight tube | amber fuel",
                      "483417", "987039", 0.19, 0.16, "glass", 0.0)

# ---------------------------------------------------------------------------
# Mesh construction and surface metadata
# ---------------------------------------------------------------------------

verts = []
faces = []
material_ids = []
details = []
joints = []
oils = []
contacts = []
welds = []
smooth_flags = []
coords = []
limits = []
anchors = []
sharp_edges = set()
triangles = 0
quality = 0.0
detail_default = 1.0
oil_default = 0.0

PLAIN_LIMIT = (10.0, 10.0, 0.0)
ZERO = (0.0, 0.0, 0.0)


def reset():
    global triangles
    for array in (verts, faces, material_ids, details, joints, oils,
                  contacts, welds, smooth_flags, coords, limits, anchors):
        array.clear()
    sharp_edges.clear()
    triangles = 0


def resolution(n, floor=5, importance=1.0):
    return max(floor, int(floor + (n - floor) * quality * importance + 0.5))


def point(p):
    verts.append(tuple(p))
    return len(verts) - 1


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def ring_sharp(r):
    for i in range(len(r)):
        sharp(r[i], r[(i + 1) % len(r)])


def face(ids, mat, dt=None, joint=0.0, oil=None, touch=0.0,
         weld=0.0, smooth=False, uv=None, bounds=None, anchor=None):
    global triangles
    ids = tuple(ids)
    n = len(ids)
    faces.append(ids)
    triangles += n - 2
    material_ids.append(mat)
    details.append(detail_default if dt is None else dt)
    joints.append(joint)
    oils.append(oil_default if oil is None else oil)
    contacts.append(touch)
    welds.append(weld)
    smooth_flags.append(smooth)
    coords.extend(uv if uv is not None else [ZERO] * n)
    limits.extend([bounds if bounds is not None else PLAIN_LIMIT] * n)
    anchors.extend([anchor if anchor is not None else ZERO] * n)


def frame(axis):
    a = V(axis).normalized()
    u = Y.copy() if abs(a.x) > 0.95 else X.copy()
    u = (u - a * a.dot(u)).normalized()
    return u, a.cross(u).normalized(), a


def choose(m, i):
    return m[min(i, len(m) - 1)] if isinstance(m, (list, tuple)) else m


def join_rings(a, b, mat, dt=None, joint=0.0, oil=None, touch=0.0,
               smooth=True, length=0.0, vertical=False):
    h = length * 0.5
    uv = None
    lim = None
    if h > 0.00001:
        uv = [(0.0, -h, 0.0), (0.0, -h, 0.0),
              (0.0, h, 0.0), (0.0, h, 0.0)]
        lim = (10.0, h, 1.0 if vertical else 0.0)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), mat, dt, joint, oil,
             touch, 0.0, smooth, uv, lim)


def box(c, size, mat, bevel=0.0, axis=Z, dt=None, joint=0.27,
        oil=None, touch=0.0, weld=0.0, end=0.0, anchor=None,
        important=False):
    c = V(c)
    u, v, a = frame(axis)
    sx, sy, sz = size

    if abs(a.x) > 0.99:
        dx, dy, dz = sy, sz, sx
    elif abs(a.y) > 0.99:
        dx, dy, dz = sx, sz, sy
    else:
        dx, dy, dz = sx, sy, sz

    hx, hy, hz = dx / 2, dy / 2, dz / 2
    r = min(bevel, hx * 0.78, hy * 0.78)
    eb = min(end, hz * 0.68, hx * 0.32, hy * 0.32)

    if not important and quality < 0.17 and r < 0.016:
        r = 0.0
        eb = 0.0
    if r < 0.00001:
        r = 0.0
        eb = 0.0
    if not important and quality < 0.26:
        eb = 0.0

    segments = 2 if important and quality > 0.70 and r > 0.025 else 1

    def outline(inset):
        w = hx - inset
        h = hy - inset
        if r == 0.0:
            return [(w, h), (-w, h), (-w, -h), (w, -h)]
        rad = min(max(r - inset * 0.43, r * 0.45), w * 0.9, h * 0.9)
        result = []
        for j, (cx, cy) in enumerate(((w - rad, h - rad),
                                      (-w + rad, h - rad),
                                      (-w + rad, -h + rad),
                                      (w - rad, -h + rad))):
            for k in range(segments + 1):
                t = (j + k / segments) * PI / 2
                result.append((cx + rad * cos(t), cy + rad * sin(t)))
        return result

    levels = [(-hz, 0.0), (hz, 0.0)]
    if eb > 0.00001:
        levels = [(-hz, eb), (-hz + eb, 0.0),
                  (hz - eb, 0.0), (hz, eb)]

    rings = []
    outlines = []
    for z, inset in levels:
        xy = outline(inset)
        outlines.append(xy)
        rings.append([point(c + u * x + v * y + a * z) for x, y in xy])

    for j in (0, len(rings) - 1):
        ids = list(rings[j])
        xy = outlines[j]
        inset = levels[j][1]
        vert = abs(a.z) < 0.1
        sign = -1.0 if v.z < -0.5 else 1.0
        uv = [(x, y * sign, 0.0) for x, y in xy]
        if j == 0:
            ids.reverse()
            uv.reverse()
        face(ids, mat, dt, joint, oil, touch, weld, False, uv,
             (hx - inset, hy - inset, 1.0 if vert else 0.0), anchor)
        ring_sharp(rings[j])

    for ri in range(len(rings) - 1):
        lo, hi = rings[ri], rings[ri + 1]
        hh = (levels[ri + 1][0] - levels[ri][0]) / 2
        for j in range(len(lo)):
            k = (j + 1) % len(lo)
            p, q = outlines[ri][j], outlines[ri][k]
            half = 0.5 * math.hypot(q[0] - p[0], q[1] - p[1])
            arc = r > 0.0 and j % (segments + 1) != segments
            chamfer = eb > 0.0 and ri != 1
            edge_dir = u * (q[0] - p[0]) + v * (q[1] - p[1])
            vertical = abs(a.z) > 0.9
            if vertical:
                uv = [(-half, -hh, 0), (half, -hh, 0),
                      (half, hh, 0), (-half, hh, 0)]
                lim = (half, hh, 1.0)
            elif abs(edge_dir.z) > 0.9 * max(edge_dir.length, 0.00001):
                sg = 1 if edge_dir.z > 0 else -1
                uv = [(-hh, -half * sg, 0), (-hh, half * sg, 0),
                      (hh, half * sg, 0), (hh, -half * sg, 0)]
                lim = (hh, half, 1.0)
            else:
                uv = [(-half, -hh, 0), (half, -hh, 0),
                      (half, hh, 0), (-half, hh, 0)]
                lim = (half, hh, 0.0)

            face((lo[j], lo[k], hi[k], hi[j]), mat, dt,
                 joint * (1.10 if arc or chamfer else 1.0),
                 oil, touch, weld if not arc and not chamfer else 0.0,
                 False, uv, lim, anchor if vertical else None)


def beam(p, q, width, depth, mat, dt=None, joint=0.35,
         oil=None, touch=0.0, up=None, weld=0.0):
    p, q = V(p), V(q)
    a = (q - p).normalized()
    if up is None:
        u, v, a = frame(a)
    else:
        u = V(up)
        u = (u - a * u.dot(a)).normalized()
        v = a.cross(u)
    w, d = width / 2, depth / 2
    xy = [(-w, -d), (w, -d), (w, d), (-w, d)]
    lo = [point(p + u * h + v * k) for h, k in xy]
    hi = [point(q + u * h + v * k) for h, k in xy]
    face(lo[::-1], mat, dt, joint, oil, touch)
    face(hi, mat, dt, joint, oil, touch)
    hh = (q - p).length / 2
    for i in range(4):
        j = (i + 1) % 4
        hw = w if i % 2 == 0 else d
        uv = [(-hw, -hh, 0), (hw, -hh, 0),
              (hw, hh, 0), (-hw, hh, 0)]
        face((lo[i], lo[j], hi[j], hi[i]), mat, dt, joint, oil,
             touch, weld, False, uv, (hw, hh, float(abs(a.z) > 0.8)))


def profile(c, axis, sections, mat, n=16, dt=None, joint=0.25,
            oil=None, touch=0.0, closed=False, phase=0.0,
            fixed=False, smooth=True, floor=6, importance=1.0):
    c = V(c)
    u, v, a = frame(axis)
    n = n if fixed else resolution(n, floor, importance)
    directions = [u * cos(phase + TAU * i / n) +
                  v * sin(phase + TAU * i / n) for i in range(n)]
    rings = []
    for h, r in sections:
        rings.append([point(c + a * h + direction * r)
                      for direction in directions])

    count = len(rings) if closed else len(rings) - 1
    for i in range(count):
        j = (i + 1) % len(rings)
        dh = abs(sections[j][0] - sections[i][0])
        dr = abs(sections[j][1] - sections[i][1])
        m = choose(mat, i)
        join_rings(rings[i], rings[j], m, dt,
                   joint if dr < dh * 0.7 else min(1.0, joint * 1.25),
                   oil, touch, smooth and dh > 0.000001,
                   dh, a.z > 0.95)
        if dr > 0.00001 or i == 0 or j == len(rings) - 1:
            ring_sharp(rings[i])
            ring_sharp(rings[j])

    if not closed:
        for i in (0, len(rings) - 1):
            r = sections[i][1]
            ids = list(rings[i])
            uv = [(r * cos(phase + TAU * j / n),
                   r * sin(phase + TAU * j / n), 0.0) for j in range(n)]
            if i == 0:
                ids.reverse()
                uv.reverse()
            face(ids, choose(mat, max(0, i - 1)), dt, joint, oil,
                 touch, 0.0, False, uv, (r, r, 0.0))
            ring_sharp(rings[i])


def cyl(c, axis, r, length, mat, n=16, dt=None, joint=0.24,
        oil=None, touch=0.0, floor=6, importance=1.0):
    h = length / 2
    profile(c, axis, [(-h, r), (h, r)], mat, n, dt, joint, oil,
            touch, floor=floor, importance=importance)


def rod(p, q, r, mat, n=10, dt=None, joint=0.16,
        oil=None, touch=0.0, floor=5):
    p, q = V(p), V(q)
    cyl((p + q) / 2, q - p, r, (q - p).length,
        mat, n, dt, joint, oil, touch, floor)


def annulus(c, axis, outer, inner, length, mat, n=24,
            dt=None, joint=0.42, oil=None, touch=0.0, floor=10):
    h = length / 2
    profile(c, axis, [(-h, outer), (h, outer), (h, inner), (-h, inner)],
            mat, n, dt, joint, oil, touch, True, floor=floor)


def nut(c, axis, r=0.014, length=0.014, mat=BOLT,
        dt=None, oil=None, turn=None):
    if turn is None:
        turn = random.uniform(-0.20, 0.20)
    h = length / 2
    profile(c, axis, [(-h, r), (h, r)], mat, 6, dt, 0.76,
            oil, 0.25, False, turn + PI / 6, True, False)


def bolt_circle(c, axis, radius, count, size=0.014, length=0.015,
                mat=BOLT, dt=None, phase=0.0, oil=None):
    c = V(c)
    u, v, a = frame(axis)
    for i in range(count):
        t = phase + TAU * i / count
        nut(c + radius * (u * cos(t) + v * sin(t)), a,
            size, length, mat, dt, oil, t + random.uniform(-0.14, 0.14))


def flange(c, axis, radius, thickness, mat, n=14, dt=None,
           bolts=0, size=0.011, oil=None, floor=7):
    c = V(c)
    a = V(axis).normalized()
    cyl(c, a, radius, thickness, mat, n, dt, 0.88,
        oil, 0.08, floor)
    if bolts:
        bolt_circle(c + a * (thickness * 0.5 + size * 0.26),
                    a, radius * 0.76, bolts, size, size * 0.78,
                    BOLT, dt, PI / bolts, oil)


def sweep(points, radius, mat, n=10, dt=None, joint=0.15,
          oil=None, touch=0.0, radii=None, floor=5):
    ps = [V(p) for p in points]
    n = resolution(n, floor)
    if radii is None:
        radii = [radius] * len(ps)

    tangents = []
    for i in range(len(ps)):
        if i == 0:
            t = (ps[1] - ps[0]).normalized()
        elif i == len(ps) - 1:
            t = (ps[-1] - ps[-2]).normalized()
        else:
            ta = (ps[i] - ps[i - 1]).normalized()
            tb = (ps[i + 1] - ps[i]).normalized()
            t = (ta + tb).normalized()
        tangents.append(t)

    u, v, a = frame(tangents[0])
    rings = []
    for i, (p, t, radius) in enumerate(zip(ps, tangents, radii)):
        if i:
            u = a.rotation_difference(t) @ u
            u = (u - t * t.dot(u)).normalized()
            v = t.cross(u).normalized()
        a = t
        rings.append([point(p + radius * (u * cos(TAU * j / n) +
                                         v * sin(TAU * j / n)))
                      for j in range(n)])

    for i in range(len(rings) - 1):
        join_rings(rings[i], rings[i + 1], choose(mat, i),
                   dt, joint if i in (0, len(rings) - 2) else 0.02,
                   oil, touch, True)
    face(rings[0][::-1], choose(mat, 0), dt, joint, oil, touch)
    face(rings[-1], choose(mat, len(rings) - 2), dt, joint, oil, touch)
    ring_sharp(rings[0])
    ring_sharp(rings[-1])


def pipe(points, radius, mat, bend=0.065, n=10, dt=None,
         joint=0.12, oil=None, touch=0.0, steps=None, floor=5):
    ps = []
    for p in points:
        p = V(p)
        if not ps or (p - ps[-1]).length > 0.00001:
            ps.append(p)

    if len(ps) == 2:
        rod(ps[0], ps[1], radius, mat, n, dt, joint, oil, touch, floor)
        return

    result = [ps[0]]
    for i in range(1, len(ps) - 1):
        a, b, c = ps[i - 1:i + 2]
        incoming = (b - a).normalized()
        outgoing = (c - b).normalized()
        dot = max(-1.0, min(1.0, incoming.dot(outgoing)))
        if dot > 0.9999:
            continue
        angle = math.acos(dot)
        if angle > PI - 0.001:
            continue

        tan_half = math.tan(angle * 0.5)
        dist = min(bend * tan_half,
                   (b - a).length * 0.47, (c - b).length * 0.47)
        rad = dist / tan_half

        if rad < radius * 1.04:
            result.append(b)
            continue

        start = b - incoming * dist
        normal = incoming.cross(outgoing).normalized()
        centre = start + normal.cross(incoming) * rad
        offset = start - centre
        segs = steps if steps is not None else max(
            2, int(1.65 + angle * (1.0 + quality * 1.55)))
        if (start - result[-1]).length > 0.00001:
            result.append(start)
        for k in range(1, segs + 1):
            result.append(centre + Quaternion(normal, angle * k / segs) @ offset)

    if (ps[-1] - result[-1]).length > 0.00001:
        result.append(ps[-1])
    sweep(result, radius, mat, n, dt, joint, oil, touch, floor=floor)


def torus(c, axis, major, minor, mat, n=26, m=7, dt=None,
          joint=0.12, oil=None, touch=0.75):
    c = V(c)
    u, v, a = frame(axis)
    n = resolution(n, 16)
    m = resolution(m, 5)
    rings = []
    for i in range(n):
        t = TAU * i / n
        radial = u * cos(t) + v * sin(t)
        rings.append([
            point(c + radial * (major + minor * cos(TAU * j / m))
                  - a * minor * sin(TAU * j / m))
            for j in range(m)
        ])
    for i in range(n):
        join_rings(rings[i], rings[(i + 1) % n],
                   mat, dt, joint, oil, touch, True)


def handwheel(c, axis, radius, mat=RED, dt=1.0, spokes=4):
    c = V(c)
    u, v, a = frame(axis)
    tube = min(0.0145, radius * 0.107)
    torus(c, a, radius - tube, tube, mat, 29, 8, dt, 0.16, 0.15, 0.91)
    cyl(c, a, radius * 0.237, tube * 2.5, mat, 14,
        dt, 0.44, 0.26, 0.53, 8)
    nut(c + a * tube * 1.30, a, radius * 0.137,
        tube * 0.86, BRASS, dt, 0.21)
    phase = random.uniform(0.04, 0.53)
    for i in range(spokes):
        t = TAU * i / spokes + phase
        direction = u * cos(t) + v * sin(t)
        beam(c + direction * radius * 0.14 - a * tube * 0.31,
             c + direction * (radius - tube * 0.61),
             tube * 1.25, tube * 1.44, mat, dt, 0.31,
             0.18, 0.48, a)


def volute(c, axis, major, r0, r1, mat, start=0.0, dt=0.90):
    c = V(c)
    u, v, a = frame(axis)
    count = resolution(24, 12)
    path = []
    radii = []
    for i in range(count + 1):
        f = i / count
        t = start + f * PI * 1.78
        r = major * (0.80 + 0.20 * f)
        path.append(c + r * (u * cos(t) + v * sin(t)))
        radii.append(r0 + f * (r1 - r0))
    sweep(path, 0.0, mat, 11, dt, 0.23, 0.24, 0.0, radii, 6)


# ---------------------------------------------------------------------------
# Original fitting stations
# ---------------------------------------------------------------------------

HEADS = [-3.45, -3.74, -4.03, -4.32, -4.61, -4.90]
DOORS = [-3.32, -3.65, -3.97, -4.30, -4.62, -4.95]
COVERS = [-3.36, -4.18, -4.98]
RAIL_CLIPS = [-3.24, -3.86, -4.50, -5.06]
OVERHEAD_CLIPS = [-2.55, -3.64, -4.73, -5.82]
VALVE_HEIGHTS = [-1.41, -0.75]
SWITCHES = [-5.22, -5.43, -5.65, -5.86, -6.07]
SIDES = (-1, 1)


# ---------------------------------------------------------------------------
# Main machinery and bedplates
# ---------------------------------------------------------------------------

def build_beds():
    global detail_default, oil_default
    detail_default, oil_default = 0.50, 0.34

    for s in SIDES:
        x = s * 0.397
        box((x, -4.14, -2.307), (0.246, 2.24, 0.046),
            DARK, 0.012, dt=0.35, joint=0.96, weld=0.93)
        box((x, -4.14, -2.188), (0.042, 2.222, 0.207),
            DARK, axis=X, dt=0.36, joint=0.68, weld=0.95)
        box((x, -4.14, -2.073), (0.246, 2.24, 0.046),
            DARK, 0.012, dt=0.72, joint=0.88, oil=0.51, weld=0.91)

        for y in (-3.145, -3.72, -4.35, -5.115):
            box((x, y, -2.186), (0.202, 0.022, 0.195),
                GREEN2, 0.012, Y, 0.43, 0.95, 0.48, weld=0.93)

        for y in (-3.30, -4.14, -4.98):
            box((x, y, -2.054), (0.214, 0.213, 0.039),
                STEEL, 0.014, dt=0.76, joint=0.90, oil=0.52)
            cyl((x, y, -2.028), Z, 0.077, 0.046,
                RUBBER, 14, 0.65, 0.12, 0.46, floor=7)
            box((x, y, -1.998), (0.202, 0.168, 0.041),
                GREEN2, 0.018, dt=0.78, joint=0.83, oil=0.58)
            for sy in SIDES:
                nut((x + s * 0.070, y + sy * 0.055, -1.974),
                    Z, 0.016, 0.021, BOLT, 0.87, 0.57)

    for y in (-3.065, -4.14, -5.215):
        box((0, y, -2.232), (0.803, 0.084, 0.132),
            DARK, 0.011, X, 0.29, 0.82, weld=0.87)

    for i in range(4):
        y = -3.318 - 0.548 * i
        box((0, y, -2.146), (0.588, 0.541, 0.028),
            DECK, 0.008, dt=0.49, joint=0.62,
            oil=0.39, touch=0.44, weld=0.32)

    for s in SIDES:
        for y in (-3.713, -4.556):
            box((s * 0.482, y, -2.042), (0.075, 0.594, 0.019),
                DECK, 0.005, dt=1.0, joint=0.75,
                oil=0.34, touch=0.96)
            for dy in (-0.258, 0.258):
                nut((s * 0.49, y + dy, -2.030),
                    Z, 0.009, 0.009, STEEL, 0.96, 0.33)


def build_crankcase():
    global detail_default, oil_default
    detail_default, oil_default = 1.0, 0.39

    box((0, -4.14, -1.984), (0.744, 1.965, 0.219),
        DARK, 0.065, dt=0.65, joint=0.78, oil=0.79,
        end=0.026, important=True)
    box((0, -4.14, -1.914), (0.872, 2.036, 0.073),
        GREEN2, 0.033, dt=0.84, joint=0.72, oil=0.73)
    box((0, -4.14, -1.569), (0.883, 2.055, 0.658),
        GREEN, 0.047, joint=0.25, oil=0.43, end=0.022, important=True)
    box((0, -4.14, -1.256), (0.911, 2.07, 0.142),
        GREEN2, 0.036, joint=0.31, oil=0.31, end=0.012)
    box((0, -4.14, -1.336), (0.924, 2.046, 0.053),
        GREEN, 0.022, joint=0.55, oil=0.54)
    box((0, -4.14, -1.883), (0.919, 2.039, 0.049),
        GREEN2, 0.020, joint=0.75, oil=0.72)

    ribs = [-3.166, -3.486, -3.809, -4.135, -4.46, -4.785, -5.107]
    for s in SIDES:
        a = X * s
        for y in ribs:
            box((s * 0.455, y, -1.610), (0.053, 0.033, 0.527),
                GREEN2, 0.009, X, joint=0.46, oil=0.52, weld=0.36)

        for i, y in enumerate(DOORS):
            paint = GREEN2 if (i, s) in ((1, -1), (4, 1), (5, -1)) else GREEN
            box((s * 0.462, y, -1.619), (0.047, 0.283, 0.508),
                GASKET, 0.046, X, joint=0.13, oil=0.73)
            box((s * 0.478, y, -1.617), (0.049, 0.273, 0.495),
                paint, 0.046, X, joint=0.47, oil=0.48,
                end=0.007, anchor=(0.103, 0.197, 0.63))
            box((s * 0.506, y, -1.594), (0.024, 0.213, 0.352),
                paint, 0.036, X, joint=0.26, oil=0.41,
                end=0.005, weld=0.14)

            for sy in SIDES:
                for sz in SIDES:
                    nut((s * 0.509, y + sy * 0.103, -1.616 + sz * 0.197),
                        a, 0.0142, 0.018, BOLT, 1.0,
                        0.68 if sz < 0 else 0.39)

            # Valve and injector support castings.
            cyl((s * 0.477, y, -1.107), Z, 0.0435, 0.304,
                GREEN2, 13, 1.0, 0.23, 0.39, floor=7)
            flange((s * 0.477, y, -1.238), Z, 0.053,
                   0.029, GREEN, 13, 1.0, oil=0.46)
            nut((s * 0.477, y, -0.959), Z, 0.036,
                0.031, BRASS, 1.0, 0.29)

            # Bent steel and copper lines terminate inside the rocker rail.
            pipe([(s * 0.477, y, -0.961),
                  (s * 0.477, y, -0.922),
                  (s * 0.263, y, -0.922),
                  (s * 0.263, y, -1.003)],
                 0.013, STEEL if s > 0 else COPPER,
                 0.021, 9, 1.0, 0.23, 0.31, 0.10, 2)

        for z in (-1.90, -1.36):
            cyl((s * 0.56, -4.17, z), Y, 0.0355, 1.97,
                PIPE if z > -1.5 else GREEN2, 14, 1.0,
                0.20, 0.38 if z > -1.5 else 0.64, floor=8)
            for y in RAIL_CLIPS:
                cyl((s * 0.56, y, z), Y, 0.053, 0.038,
                    STEEL, 13, 1.0, 0.84, 0.49, 0.09, 7)
                box((s * 0.514, y, z), (0.106, 0.033, 0.046),
                    GREEN2, 0.006, Y, joint=0.78, oil=0.50, weld=0.61)
            for y in (-3.202, -5.138):
                nut((s * 0.56, y, z), Y, 0.040, 0.025,
                    BRASS, 1.0, 0.48)


def build_heads():
    global detail_default, oil_default
    detail_default, oil_default = 1.0, 0.25

    # Continuous machined rocker seating beneath the individual covers.
    box((0, -4.164, -1.008), (0.565, 2.185, 0.067),
        GREEN2, 0.022, joint=0.46, oil=0.48)
    for i, y in enumerate(HEADS):
        col = GREEN2 if i in (0, 4) else GREEN
        box((0, y, -1.142), (0.733, 0.274, 0.310),
            col, 0.022, joint=0.28, oil=0.31, end=0.010)
        box((0, y, -1.274), (0.747, 0.279, 0.038),
            GASKET, 0.015, joint=0.20, oil=0.68)
        box((0, y, -1.005), (0.701, 0.263, 0.046),
            LIGHT, 0.018, joint=0.30, oil=0.30)
        for s in SIDES:
            nut((s * 0.302, y + 0.084, -0.974), Z,
                0.022, 0.026, BOLT, 1.0, 0.36)

        pipe([(0.321, y, -1.224), (0.402, y, -1.224),
              (0.410, y, -1.113)],
             0.064, HOT, 0.062, 12, 0.94, 0.34, 0.23, steps=2, floor=7)
        cyl((0.379, y, -1.282), Z, 0.078, 0.183,
            GREEN2, 13, 0.96, 0.32, 0.44, floor=7)

        profile((-0.364, y, -1.214), Z,
                [(-0.248, 0.050), (-0.209, 0.062),
                 (0.119, 0.062), (0.155, 0.048), (0.211, 0.044)],
                [GREEN2, GREEN, GREEN, STEEL],
                13, 1.0, 0.33, 0.45, floor=7)
        nut((-0.364, y, -0.996), Z, 0.042, 0.034,
            BRASS, 1.0, 0.34)

    for i, y in enumerate(COVERS):
        col = GREEN if i == 1 else LIGHT
        box((0, y, -1.002), (0.463, 0.735, 0.032),
            GASKET, 0.034, joint=0.13, oil=0.74)
        box((0, y, -0.934), (0.445, 0.726, 0.145),
            col, 0.047, joint=0.36, oil=0.28,
            end=0.020, important=True)
        box((0, y, -0.862), (0.386, 0.665, 0.024),
            col, 0.026, joint=0.25, oil=0.27)
        for j in range(10):
            yy = y + (j - 4.5) * 0.061
            box((0, yy, -0.843), (0.377, 0.017, 0.021),
                col, joint=0.13, oil=0.26)
        for s in SIDES:
            for sy in SIDES:
                nut((s * 0.198, y + sy * 0.283, -0.921),
                    Z, 0.0145, 0.031, BOLT, 1.0, 0.36)

    cyl((-0.075, -4.987, -0.839), Z, 0.054, 0.053,
        GREEN2, 16, 1.0, 0.52, 0.67, floor=9)
    cyl((-0.075, -4.987, -0.804), Z, 0.063, 0.024,
        BRASS, 18, 1.0, 0.42, 0.54, 0.82, 10)
    box((-0.075, -4.987, -0.786), (0.087, 0.022, 0.023),
        BRASS, 0.005, joint=0.29, oil=0.57, touch=0.98)

    # Six-plunger injection pump and individually routed delivery lines.
    box((-0.544, -4.49, -1.551), (0.108, 0.681, 0.192),
        GREEN2, 0.027, X, joint=0.49, oil=0.68, end=0.010)
    box((-0.596, -4.49, -1.551), (0.024, 0.582, 0.137),
        GREEN, 0.018, X, joint=0.39, oil=0.66,
        anchor=(0.256, 0.042, 0.46))
    for y in (-4.234, -4.746):
        for z in (-1.509, -1.593):
            nut((-0.613, y, z), -X, 0.012, 0.016,
                BOLT, 1.0, 0.76)

    for i, y in enumerate(HEADS):
        feed = -4.219 - i * 0.1082
        x = -0.548 - (i % 3) * 0.011
        z = -1.231 + i * 0.022
        nut((x, feed, -1.438), Z, 0.022, 0.045,
            BRASS, 1.0, 0.54)
        pipe([(x, feed, -1.445), (x, feed, z),
              (x, y, z), (-0.407, y, -1.067),
              (-0.365, y, -0.988)],
             0.0095, COPPER if i in (0, 4) else STEEL, 0.030,
             8, 1.0, 0.16, 0.40, 0.10, 2)


def build_filters():
    global detail_default, oil_default
    detail_default, oil_default = 1.0, 0.39

    for s in SIDES:
        for i, y in enumerate((-3.32, -3.57)):
            x = s * 0.551
            box((s * 0.500, y, -1.604), (0.126, 0.112, 0.082),
                GREEN2, 0.012, X, joint=0.58, oil=0.49)
            profile((x, y, -1.736), Z,
                    [(-0.186, 0.055), (-0.172, 0.072),
                     (-0.141, 0.077), (0.095, 0.077),
                     (0.108, 0.081), (0.126, 0.081)],
                    [STEEL, IVORY, IVORY if s < 0 else GREY,
                     STEEL, STEEL], 18, 1.0, 0.47, 0.49, floor=9)
            cyl((x, y, -1.596), Z, 0.085, 0.052,
                GREEN2, 17, 1.0, 0.55, 0.52, floor=8)
            nut((x, y, -1.557), Z, 0.023, 0.031,
                BRASS, 1.0, 0.41)
            nut((x, y, -1.925), Z, 0.018, 0.021,
                BRASS, 0.94, 0.83)

        pipe([(s * 0.551, -3.32, -1.567),
              (s * 0.551, -3.32, -1.503),
              (s * 0.551, -3.57, -1.503),
              (s * 0.551, -3.57, -1.567)],
             0.014, COPPER, 0.033, 9, 1.0, 0.22, 0.42, 0.08, 2)
        pipe([(s * 0.552, -3.32, -1.603),
              (s * 0.552, -3.231, -1.603),
              (s * 0.552, -3.231, -1.36)],
             0.020, GREEN2, 0.039, 10, 0.97, 0.25, 0.48, steps=2)

    profile((0.23, -4.17, -0.800), Y,
            [(-0.941, 0.052), (-0.917, 0.071), (-0.863, 0.071),
             (-0.839, 0.066), (0.838, 0.066), (0.861, 0.071),
             (0.917, 0.071), (0.941, 0.052)],
            [BRASS, BRASS, STEEL, GREEN2, STEEL, BRASS, BRASS],
            21, 1.0, 0.26, 0.31, floor=10)
    for y in (-3.40, -4.22, -5.02):
        cyl((0.23, y, -0.8), Y, 0.076, 0.075,
            STEEL, 18, 1.0, 0.73, 0.32, 0.12, 8)
        box((0.231, y, -0.879), (0.096, 0.054, 0.088),
            GREEN2, 0.009, Y, joint=0.62, oil=0.34)
    for y, s in ((-5.11, -1), (-3.23, 1)):
        nut((0.23, y, -0.8), Y, 0.042, 0.035,
            BRASS, 0.98, 0.31)
        pipe([(0.23, y, -0.8), (0.23, y + s * 0.049, -0.8),
              (0.325, y + s * 0.049, -0.8),
              (0.325, y + s * 0.049, -1.025)],
             0.027, PIPE, 0.033, 10, 0.95, 0.22, 0.28, steps=2)
        # Return elbows enter the head casting instead of ending in space.
        rod((0.325, y + s * 0.049, -1.019),
            (0.325, y - s * 0.126, -1.019),
            0.026, PIPE, 9, 0.93, 0.26, 0.30)

    profile((-0.485, -4.291, -1.831), Y,
            [(-0.473, 0.043), (-0.448, 0.057), (-0.402, 0.057),
             (-0.383, 0.051), (0.384, 0.051), (0.402, 0.057),
             (0.447, 0.057), (0.473, 0.043)],
            [BRASS, GREEN2, STEEL, GREEN2, STEEL, GREEN2, BRASS],
            15, 0.90, 0.51, 0.76, floor=7)
    for y in (-4.55, -4.06):
        cyl((-0.485, y, -1.831), Y, 0.059, 0.032,
            STEEL, 14, 0.91, 0.76, 0.70, 0.07, 7)


def build_exhaust():
    """The turbocharger hangs at head height, so its round parts always get many sides, whatever the rest must save."""
    global resolution
    usual = resolution                                       # how many sides a round part gets elsewhere
    resolution = lambda n, floor=5, importance=1.0: max(usual(n, floor, importance), int(n * (1.9 if n >= 11 else 1.2)))
    try:
        exhaust_parts()
    finally:
        resolution = usual


def exhaust_parts():
    global detail_default, oil_default
    detail_default, oil_default = 0.88, 0.15

    profile((0.410, -4.165, -1.112), Y,
            [(-0.894, 0.064), (-0.871, 0.091),
             (-0.844, 0.097), (0.804, 0.097),
             (0.831, 0.090), (0.855, 0.065)],
            [HOT, LAG, LAG, LAG, HOT], 20, 0.94, 0.23, 0.15, floor=10)
    for y in (-4.976, -4.646, -4.322, -3.993, -3.666, -3.382):
        cyl((0.410, y, -1.112), Y, 0.101, 0.024,
            STEEL, 18, 0.92, 0.58, 0.19, 0.06, 8)

    pipe([(0.410, -3.40, -1.117),
          (0.410, -3.40, -0.859),
          (0.410, -3.45, -0.765)],
         0.081, HOT, 0.083, 16, 0.93, 0.28, 0.17, steps=3, floor=8)
    flange((0.410, -3.40, -0.949), Z, 0.103, 0.034,
           HOT, 18, 0.92, 5, 0.012, 0.18, 9)

    y, z = -3.45, -0.689
    profile((0.24, y, z), X,
            [(-0.334, 0.086), (-0.311, 0.108), (-0.254, 0.109),
             (-0.220, 0.131), (-0.092, 0.134), (-0.064, 0.085),
             (0.041, 0.079), (0.073, 0.122), (0.215, 0.125),
             (0.251, 0.091), (0.284, 0.086)],
            [STEEL, STEEL, STEEL, GREY, STEEL, IRON, HOT,
             HOT, HOT, HOT], 24, 0.91, 0.35, 0.23, floor=11)

    volute((0.073, y, z), X, 0.128, 0.032, 0.066,
           GREY, 0.40, 0.94)
    volute((0.406, y, z), X, 0.122, 0.031, 0.064,
           HOT, -1.03, 0.94)

    annulus((-0.084, y, z), X, 0.112, 0.079, 0.033,
            STEEL, 23, 0.92, 0.51, 0.25, 0.17, 12)
    cyl((-0.094, y, z), X, 0.080, 0.009,
        IRON, 20, 0.90, 0.21, 0.30, floor=10)
    cyl((-0.101, y, z), X, 0.024, 0.018,
        STEEL, 13, 0.90, 0.33, 0.30, floor=7)

    for i in range(7):
        t = TAU * i / 7
        v = Y * cos(t) + Z * sin(t)
        w = Y * cos(t + 0.25) + Z * sin(t + 0.25)
        c = V((-0.100, y, z))
        beam(c + v * 0.020, c + w * 0.078,
             0.009, 0.011, IRON, 0.89, 0.23, 0.32, up=X)

    cyl((0.238, y, z), X, 0.090, 0.039,
        BRASS, 16, 0.88, 0.38, 0.32, 0.15, 8)
    pipe([(0.234, -3.480, -0.741),
          (0.234, -3.589, -0.741),
          (0.291, -3.589, -0.994)],
         0.012, COPPER, 0.032, 9, 0.88, 0.21, 0.36, 0.08, 2)

    flange((0.530, y, z), X, 0.119, 0.042, HOT,
           20, 0.91, 6, 0.012, 0.19, 10)

    pipe([(0.522, y, z), (1.092, y, z),
          (1.465, y, -0.568), (2.239, y, -0.568),
          (2.239, y, -0.372)],
         0.105, LAGX, 0.152, 20, 0.81, 0.11,
         0.11, steps=4, floor=10)

    for x, zz in ((0.642, z), (0.962, z), (1.571, -0.568),
                  (1.917, -0.568), (2.073, -0.568)):
        cyl((x, y, zz), X, 0.110, 0.027,
            STEEL, 18, 0.80, 0.54, 0.13, 0.07, 9)
    cyl((2.239, y, -0.396), Z, 0.114, 0.046,
        HOT, 19, 0.58, 0.60, 0.19, floor=10)


def build_front_guard():
    global detail_default, oil_default
    detail_default, oil_default = 1.0, 0.37

    profile((0, -5.18, -1.67), Y,
            [(-0.065, 0.387), (-0.048, 0.423), (0.026, 0.423),
             (0.061, 0.398), (0.081, 0.366)],
            [IRON, GREEN2, GREEN2, GREEN],
            40, 1.0, 0.38, 0.44, floor=22)
    cyl((0, -5.241, -1.67), Y, 0.387, 0.017,
        IRON, 36, 1.0, 0.28, 0.57, floor=20)
    annulus((0, -5.249, -1.67), Y, 0.349, 0.286, 0.020,
            STEEL, 35, 1.0, 0.40, 0.49, 0.09, 20)
    cyl((0, -5.249, -1.67), Y, 0.123, 0.024,
        GREEN2, 23, 1.0, 0.35, 0.51, floor=11)
    cyl((0, -5.259, -1.67), Y, 0.066, 0.012,
        STEEL, 17, 1.0, 0.41, 0.60, floor=9)
    bolt_circle((0, -5.260, -1.67), -Y,
                0.093, 6, 0.012, 0.011, BOLT, 1.0, 0.10, 0.52)

    for i in range(8):
        t = TAU * i / 8 + 0.18
        radial = X * cos(t) + Z * sin(t)
        c = V((0, -5.247, -1.67))
        beam(c + radial * 0.113, c + radial * 0.310,
             0.017, 0.047, GREEN2, 1.0, 0.28, 0.49, up=Y)

    annulus((0, -5.251, -1.67), Y, 0.450, 0.418,
            0.043, OCHRE, 48, 1.0, 0.58, 0.43, 0.29, 28)

    for off in (0.0, 0.064, 0.128, 0.192, 0.256, 0.320, 0.381):
        for s in ((1,) if off == 0.0 else SIDES):
            d = off * s
            length = 2 * sqrt(0.429 ** 2 - d ** 2)
            box((0, -5.266, -1.67 + d), (length, 0.012, 0.0105),
                OCHRE, joint=0.24, oil=0.38)
            box((d, -5.274, -1.67), (0.0105, 0.011, length),
                OCHRE, joint=0.24, oil=0.42)
    bolt_circle((0, -5.276, -1.67), -Y,
                0.435, 10, 0.014, 0.012, BOLT, 1.0, PI / 10, 0.43)


def build_drive():
    global detail_default, oil_default
    detail_default, oil_default = 0.71, 0.55

    profile((0, -3.109, -1.637), Y,
            [(-0.102, 0.353), (-0.035, 0.371), (0.001, 0.371),
             (0.061, 0.302), (0.119, 0.281), (0.143, 0.254)],
            [GREEN2, BLUE, BLUE, BLUE, BLUE],
            29, 0.78, 0.45, 0.59, floor=14)
    profile((0, -2.978, -1.75), Y,
            [(-0.090, 0.249), (-0.063, 0.270), (0.037, 0.270),
             (0.086, 0.220), (0.116, 0.188)],
            BLUE, 27, 0.79, 0.48, 0.66, floor=13)
    flange((0, -2.860, -1.75), Y, 0.191, 0.032,
           BLUE, 24, 0.80, 8, 0.016, 0.62, 12)

    for s in SIDES:
        box((s * 0.225, -3.034, -1.966), (0.133, 0.203, 0.128),
            BLUE, 0.027, Y, 0.68, 0.71, 0.66)
        for z in (-1.816, -1.702, -1.585):
            beam((s * 0.115, -2.91, z),
                 (s * 0.267, -3.065, z + 0.029),
                 0.030, 0.028, BLUE, 0.69, 0.43, 0.55, up=Z)

    cyl((0, -2.530, -1.75), Y, 0.077, 1.058,
        STEEL, 22, 0.72, 0.22, 0.47, 0.19, 10)
    profile((0, -2.74, -1.75), Y,
            [(-0.103, 0.098), (-0.083, 0.143), (-0.053, 0.143),
             (-0.044, 0.124), (0.048, 0.124), (0.058, 0.143),
             (0.087, 0.143), (0.111, 0.092)],
            [STEEL, STEEL, IRON, RUBBER, IRON, STEEL, STEEL],
            24, 0.81, 0.54, 0.52, floor=11)
    bolt_circle((0, -2.647, -1.75), Y,
                0.113, 8, 0.014, 0.018, BOLT, 0.81, 0.16, 0.59)
    flange((0, -2.047, -1.75), Y, 0.102, 0.084,
           STEEL, 20, 0.57, oil=0.55, floor=10)

    for y in (-2.601, -2.139):
        annulus((0, y, -1.75), Y, 0.119, 0.096,
                0.027, OCHRE, 22, 0.73, 0.56, 0.49, 0.15, 11)
    for i in range(7):
        t = TAU * i / 7
        x = 0.108 * cos(t)
        z = -1.75 + 0.108 * sin(t)
        box((x, -2.369, z), (0.013, 0.466, 0.013),
            OCHRE, dt=0.73, joint=0.31, oil=0.50)

    # Fixed guard brackets connect the cage to the coupling flange.
    for s in SIDES:
        beam((s * 0.099, -2.599, -1.794),
             (s * 0.106, -2.660, -1.795),
             0.018, 0.018, OCHRE, 0.72, 0.68, 0.56, up=Z)


# ---------------------------------------------------------------------------
# Fixed auxiliary machinery
# ---------------------------------------------------------------------------

def build_day_tank():
    global detail_default, oil_default
    detail_default, oil_default = 1.0, 0.14

    box((2.126, -4.87, -1.245), (0.423, 1.017, 1.102),
        GREY, 0.032, X, joint=0.50, oil=0.13, weld=0.88,
        end=0.011, anchor=(0.418, 0.459, 0.86), important=True)
    box((2.121, -4.87, -0.697), (0.438, 1.030, 0.044),
        GREY, 0.021, joint=0.64, weld=0.80)
    box((2.124, -4.87, -1.783), (0.432, 1.029, 0.044),
        GREEN2, 0.018, joint=0.89, oil=0.41, weld=0.94)

    for y in (-5.288, -4.452):
        box((2.115, y, -1.244), (0.442, 0.042, 1.091),
            GREEN2, 0.012, Y, joint=0.69, oil=0.21, weld=0.66)
        for z in (-0.786, -1.70):
            nut((1.889, y, z), -X, 0.017, 0.022, BOLT, 1.0, 0.29)

    # Clean flat inset service panel for later decal application.
    box((1.909, -4.876, -1.257), (0.020, 0.537, 0.512),
        GREY, 0.021, X, joint=0.28, oil=0.12, weld=0.42)

    sight_y = -5.159
    cyl((1.881, sight_y, -1.236), Z, 0.0155, 0.722,
        GLASS, 14, 1.0, 0.0, 0.07, floor=8)
    for dy in (-0.032, 0.032):
        cyl((1.880, sight_y + dy, -1.236), Z, 0.0067, 0.751,
            BRASS, 9, 1.0, 0.17, 0.22, 0.38, 5)
    for z in (-1.612, -0.861):
        cyl((1.912, sight_y, z), X, 0.034, 0.082,
            BRASS, 14, 1.0, 0.52, 0.37, 0.56, 8)
        nut((1.875, sight_y, z), -X, 0.035, 0.026,
            BRASS, 1.0, 0.39)
        cyl((1.881, sight_y, z), Z, 0.024, 0.058,
            BRASS, 13, 1.0, 0.35, 0.34, 0.53, 7)
        box((1.882, sight_y, z), (0.027, 0.078, 0.017),
            BRASS, 0.005, joint=0.37, oil=0.28, touch=0.41)
    box((1.883, -4.87, -1.239), (0.040, 0.113, 0.039),
        BRASS, 0.008, X, joint=0.34, oil=0.31, touch=0.90)

    cyl((2.132, -4.687, -0.676), Z, 0.086, 0.034,
        GREEN2, 18, 0.77, 0.61, 0.26, floor=9)
    nut((2.132, -4.687, -0.655), Z, 0.051, 0.022,
        BRASS, 0.78, 0.34)

    for y in (-5.286, -4.454):
        box((2.146, y, -1.793), (0.386, 0.075, 0.044),
            DARK, 0.009, dt=0.70, joint=0.96, oil=0.43, weld=0.92)
        # Hull-side cleats stay within the original tank mounting envelope.
        box((2.333, y, -1.249), (0.033, 0.093, 1.063),
            DARK, 0.009, X, 0.38, 0.82, 0.26, weld=0.94)

    pipe([(2.126, -4.399, -1.726),
          (2.126, -4.359, -1.726),
          (1.957, -4.359, -1.726),
          (1.957, -4.359, -0.821),
          (2.085, -4.359, -0.821),
          (2.085, -4.399, -0.821)],
         0.014, COPPER, 0.029, 9, 0.90, 0.24, 0.35, 0.09, 2)


def build_electrics():
    global detail_default, oil_default
    detail_default, oil_default = 1.0, 0.085

    box((-2.049, -5.65, -1.211), (0.201, 1.316, 1.139),
        GREEN2, 0.028, X, joint=0.47, weld=0.85,
        end=0.009, important=True)
    box((-1.950, -5.65, -1.211), (0.028, 1.270, 1.083),
        GASKET, 0.024, X, joint=0.17)
    box((-1.927, -5.65, -1.210), (0.043, 1.241, 1.051),
        GREY, 0.023, X, joint=0.46, weld=0.33, end=0.007,
        anchor=(0.568, 0.468, 0.77), important=True)

    for y in (-6.218, -5.082):
        for z in (-1.686, -0.742):
            nut((-1.899, y, z), X, 0.013, 0.015,
                BOLT, 1.0, 0.15)

    # Plain panel in each aperture. No modelled faces, scales or markings.
    for i, y in enumerate(SWITCHES):
        annulus((-1.896, y, -0.908), X, 0.083, 0.067,
                0.023, IRON, 21, 1.0, 0.33, 0.12, 0.16, 12)
        box((-1.896, y, -1.088), (0.049, 0.113, 0.045),
            BLACK, 0.007, X, joint=0.18, touch=0.42)
        box((-1.887, y, -1.228), (0.076, 0.134, 0.183),
            BLACK, 0.012, X, joint=0.21, end=0.005)
        box((-1.852, y, -1.236), (0.041, 0.072, 0.090),
            GREEN2 if i != 4 else RED, 0.008, X,
            joint=0.28, touch=0.87)
        cyl((-1.846, y, -1.184), Y, 0.015, 0.082,
            STEEL, 9, 0.99, 0.26, 0.10, 0.77, 5)

    for y in (-6.175, -5.127):
        box((-1.901, y, -1.476), (0.037, 0.051, 0.322),
            GREEN2, 0.008, X, joint=0.48, weld=0.67)

    box((-1.892, -5.61, -1.613), (0.052, 1.123, 0.045),
        DARK, 0.009, joint=0.72, oil=0.18, weld=0.82)
    box((-1.895, -5.61, -1.479), (0.035, 1.115, 0.273),
        GREEN2, 0.016, X, joint=0.52, weld=0.73)
    for y in (-5.869, -5.351):
        box((-1.883, y, -1.483), (0.083, 0.481, 0.225),
            BLACK, 0.016, X, joint=0.19)
        box((-1.878, y, -1.367), (0.093, 0.490, 0.037),
            RUBBER, 0.009, joint=0.21)
        for sy in SIDES:
            yy = y + sy * 0.179
            cyl((-1.869, yy, -1.347), Z, 0.023, 0.031,
                STEEL, 11, 0.95, 0.67, 0.14, 0.28, 6)
            nut((-1.869, yy, -1.327), Z, 0.017, 0.016,
                BRASS, 0.97, 0.14)
        box((-1.839, y, -1.485), (0.017, 0.030, 0.242),
            STEEL, 0.003, joint=0.52, touch=0.19)

    pipe([(-1.869, -5.690, -1.330),
          (-1.869, -5.690, -1.302),
          (-1.869, -5.530, -1.302),
          (-1.869, -5.530, -1.330)],
         0.0125, COPPER, 0.016, 9, 0.96, 0.27, 0.13, 0.12, 2)

    for x in (-1.90, -1.99):
        cyl((x, -5.65, -0.430), Z, 0.030, 0.450,
            PIPE, 13, 0.59, 0.18, 0.10, floor=7)
        flange((x, -5.65, -0.633), Z, 0.043,
               0.046, STEEL, 13, 0.74, oil=0.12)
    box((-1.891, -5.612, -0.766), (0.026, 0.717, 0.104),
        GREY, 0.009, X, joint=0.25, weld=0.38)

    # Conduit gland foot bridges the cabinet lip.
    box((-1.945, -5.65, -0.644), (0.162, 0.093, 0.031),
        GREEN2, 0.009, dt=0.60, joint=0.64, weld=0.72)


def build_sea_chest():
    global detail_default, oil_default
    detail_default, oil_default = 0.96, 0.25

    pipe([(1.960, -3.648, -2.336),
          (1.960, -3.648, -0.407),
          (1.960, -3.528, -0.339),
          (1.960, -2.258, -0.339)],
         0.076, PIPE, 0.115, 18, 0.91, 0.16,
         0.27, steps=4, floor=9)
    pipe([(1.960, -3.648, -1.918),
          (1.960, -3.466, -1.918),
          (1.960, -2.887, -1.918)],
         0.078, GREEN2, 0.10, 17, 0.91,
         0.22, 0.49, steps=3, floor=9)

    for z in (-2.313, -2.192, -1.678, -1.472, -1.106, -0.626):
        flange((1.960, -3.648, z), Z, 0.096,
               0.036, STEEL, 18, 0.94, oil=0.39, floor=9)
    for y in (-3.36, -2.944):
        flange((1.96, y, -1.918), Y, 0.103,
               0.039, GREEN, 18, 0.88, oil=0.53, floor=9)

    profile((1.948, -3.65, -1.29), X,
            [(-0.146, 0.045), (-0.119, 0.075), (-0.084, 0.085),
             (-0.052, 0.108), (0.034, 0.108), (0.078, 0.069)],
            [BRASS, GREEN2, GREEN2, GREEN2, GREEN2],
            20, 1.0, 0.43, 0.37, floor=10)
    cyl((1.806, -3.65, -1.29), X, 0.0225, 0.119,
        BRASS, 13, 1.0, 0.24, 0.27, 0.85, 7)
    nut((1.809, -3.65, -1.29), X, 0.043, 0.031,
        BRASS, 1.0, 0.33)
    handwheel((1.75, -3.65, -1.29), -X, 0.190,
              RED, 1.0, 5)

    profile((1.96, -2.67, -1.92), Y,
            [(-0.265, 0.097), (-0.236, 0.156), (-0.203, 0.195),
             (-0.079, 0.195), (-0.043, 0.150), (-0.012, 0.113),
             (0.018, 0.157), (0.188, 0.157), (0.227, 0.144),
             (0.263, 0.099)],
            [GREEN2, GREEN, GREEN, GREEN, STEEL, BLUE, BLUE, BLUE, BLUE],
            25, 0.93, 0.47, 0.56, floor=12)
    volute((1.96, -2.817, -1.92), Y, 0.139,
           0.035, 0.065, GREEN2, -0.43, 0.92)
    flange((1.96, -2.872, -1.92), -Y, 0.166,
           0.027, GREEN, 22, 0.94, 6, 0.014, 0.48, 11)

    for i in range(10):
        t = TAU * i / 10
        radial = X * cos(t) + Z * sin(t)
        p = V((1.96, -2.651, -1.92)) + radial * 0.158
        beam(p, p + Y * 0.158, 0.015, 0.026, BLUE,
             0.85, 0.26, 0.45, up=radial)

    box((1.96, -2.667, -2.115), (0.415, 0.515, 0.043),
        GREEN2, 0.018, dt=0.76, joint=0.91, oil=0.70, weld=0.90)
    box((1.96, -2.675, -2.149), (0.419, 0.529, 0.028),
        DECK, 0.009, dt=0.85, joint=0.88,
        oil=0.54, touch=0.43, weld=0.69)
    # Grouted plinth from the floor (z -2.33) up to the pump's base plate.
    box((1.96, -2.675, -2.248), (0.375, 0.485, 0.176),
        GREY, 0.014, dt=0.85, joint=0.88, oil=0.60, weld=0.30)
    for s in SIDES:
        box((1.96 + s * 0.129, -2.635, -2.072),
            (0.051, 0.353, 0.072), BLUE, 0.008,
            dt=0.82, joint=0.83, oil=0.61, weld=0.73)

    pipe([(1.960, -2.794, -1.813),
          (1.960, -2.794, -1.628),
          (1.960, -2.285, -1.628),
          (1.960, -2.285, -0.339)],
         0.063, PIPE, 0.108, 16, 0.79,
         0.22, 0.35, steps=3, floor=8)
    for z in (-1.473, -0.783):
        flange((1.96, -2.285, z), Z, 0.082,
               0.038, STEEL, 16, 0.77, oil=0.36, floor=8)
    for y in (-3.274, -2.521):
        cyl((1.96, y, -0.339), Y, 0.085, 0.045,
            STEEL, 16, 0.56, 0.77, 0.22, 0.05, 8)


def build_risers():
    global detail_default, oil_default
    detail_default, oil_default = 0.96, 0.24

    for s in SIDES:
        x1, x2 = s * 0.47, s * 0.59
        cyl((x1, -6.46, -1.32), Z, 0.035, 1.86,
            PIPE, 15, 0.95, 0.18, 0.26, floor=8)
        cyl((x2, -6.09, -1.32), Z, 0.030, 1.86,
            GREEN2, 15, 0.95, 0.18, 0.29, floor=8)

        for x, y, r in ((x1, -6.46, 0.035), (x2, -6.09, 0.030)):
            for z in (-2.174, -1.776, -1.066, -0.476):
                cyl((x, y, z), Z, r + 0.010, 0.033,
                    STEEL, 13, 0.89, 0.80, 0.33, 0.09, 7)

        for index, z in enumerate(VALVE_HEIGHTS):
            x = s * 0.64
            pipe([(x1, -6.46, z),
                  (x, -6.46, z),
                  (x, -6.178, z),
                  (x2, -6.09, z)],
                 0.035, GREEN2, 0.049, 13, 0.98,
                 0.25, 0.30, steps=2, floor=6)
            profile((x, -6.33, z), Y,
                    [(-0.177, 0.036), (-0.139, 0.047),
                     (-0.110, 0.064), (-0.022, 0.067),
                     (0.045, 0.054), (0.129, 0.047),
                     (0.173, 0.036)],
                    [BRASS, GREEN, GREEN, GREEN, GREEN2, BRASS],
                    16, 1.0, 0.45, 0.35, floor=8)
            for y in (-6.438, -6.238):
                cyl((x, y, z), Y, 0.071, 0.026,
                    STEEL, 15, 1.0, 0.78, 0.34, 0.14, 8)
            cyl((x, -6.506, z), Y, 0.017, 0.092,
                BRASS, 12, 1.0, 0.25, 0.27, 0.72, 6)
            nut((x, -6.492, z), -Y, 0.033, 0.028,
                BRASS, 1.0, 0.31)
            handwheel((x, -6.540, z), -Y, 0.115,
                      RED if index == 0 else GREEN, 1.0, 4)

        pipe([(x2, -6.09, -0.427),
              (x2, -6.09, -0.383),
              (s * 0.661, -6.117, -0.383)],
             0.027, PIPE, 0.024, 11, 0.71, 0.29,
             0.23, steps=2, floor=6)

    box((0, -6.48, -0.43), (0.820, 0.030, 0.210),
        GREY, 0.014, Y, 0.69, 0.40, 0.14,
        weld=0.68, anchor=(0.388, 0.0, 0.49))
    for z in (-0.516, -0.344):
        box((0, -6.492, z), (0.826, 0.025, 0.025),
            GREEN2, dt=0.69, joint=0.52, weld=0.55)
    for s in SIDES:
        box((s * 0.434, -6.465, -0.442), (0.074, 0.038, 0.074),
            STEEL, 0.008, Y, 0.74, 0.72, 0.22)
        nut((s * 0.388, -6.501, -0.430), -Y,
            0.012, 0.013, BOLT, 0.75, 0.21)


# ---------------------------------------------------------------------------
# Overhead service installation
# ---------------------------------------------------------------------------

def build_overhead():
    global detail_default, oil_default
    detail_default, oil_default = 0.29, 0.085

    banks = [(0.53, -0.35), (0.66, -0.38), (0.78, -0.42)]
    distant_clips = [-7.02 - i for i in range(7)]

    for s in SIDES:
        for j, (xx, z) in enumerate(banks):
            x = s * xx
            col = (PIPE, GREY, GREEN2)[j]
            cyl((x, -4.20, z), Y, 0.035, 4.07,
                col, 15, 0.38, 0.12, 0.12, floor=8)
            for y in OVERHEAD_CLIPS:
                cyl((x, y, z), Y, 0.045, 0.050,
                    STEEL, 13, 0.42, 0.78, 0.17, 0.05, 7)

        for k, xx in enumerate((0.69, 0.80)):
            x = s * xx
            cyl((x, -10.25, -0.32), Y, 0.030, 7.31,
                PIPE if k == 0 else GREY, 13, 0.20,
                0.10, 0.10, floor=7)
            for y in distant_clips:
                cyl((x, y, -0.32), Y, 0.040, 0.040,
                    STEEL, 11, 0.22, 0.74, 0.13, 0.04, 6)

            near_x, near_z = banks[k + 1]
            pipe([(s * near_x, -6.220, near_z),
                  (s * near_x, -6.347, near_z),
                  (x, -6.491, -0.320),
                  (x, -6.612, -0.320)],
                 0.030, PIPE, 0.064, 12, 0.36,
                 0.15, 0.12, steps=2, floor=6)

        pipe([(s * 0.530, -6.218, -0.350),
              (s * 0.530, -6.343, -0.350),
              (s * 0.470, -6.460, -0.350),
              (s * 0.470, -6.460, -0.412)],
             0.031, PIPE, 0.046, 12, 0.40,
             0.18, 0.15, steps=2, floor=6)

        for y in OVERHEAD_CLIPS:
            beam((s * 0.486, y, -0.316),
                 (s * 0.823, y, -0.394),
                 0.034, 0.024, IRON, 0.35, 0.64, 0.15, up=Y)
            beam((s * 0.814, y, -0.398),
                 (s * 0.814, y, -0.200),
                 0.030, 0.024, STEEL, 0.29, 0.61, 0.13, up=Y)
            # Foot welded to the deckhead (z -.197).
            box((s * 0.814, y, -0.201), (0.090, 0.070, 0.012),
                STEEL, 0.0, dt=0.29, joint=0.61, weld=0.6)

    # Mount the previously isolated overhead housings to cross-carriers.
    for y in (-2.51, -4.07, -5.96):
        box((0, y, -0.280), (0.560, 0.180, 0.090),
            GREY, 0.018, Y, 0.39, 0.32, 0.09, weld=0.58)
        box((0, y, -0.335), (0.502, 0.131, 0.029),
            IVORY, 0.011, dt=0.48, joint=0.20)
        for s in SIDES:
            box((s * 0.246, y, -0.324), (0.023, 0.142, 0.025),
                STEEL, dt=0.42, joint=0.56)
            beam((s * 0.251, y, -0.270),
                 (s * 0.537, y, -0.316),
                 0.032, 0.025, GREEN2, 0.32,
                 0.45, 0.11, up=Y, weld=0.48)
            cyl((s * 0.53, y, -0.35), Y, 0.043,
                0.033, STEEL, 11, 0.31, 0.71, 0.14, 0.03, 6)

    bracket_stations = {
        1: [-7.05, -7.85, -8.65, -9.45, -10.25, -11.05],
        -1: [-6.91, -7.68, -9.75, -10.55, -11.35, -12.15],
    }

    # Original flat hanger shoes remain at the hull attachment stations.
    for s, stations in bracket_stations.items():
        x = s * 1.05
        for i, y in enumerate(stations):
            box((x, y, -0.640), (0.016, 0.439, 0.177),
                GREY, 0.018, X, 0.24, 0.53, 0.11,
                weld=0.82, anchor=(0.174, -0.012, 0.70))
            box((s * 1.043, y, -0.570), (0.029, 0.411, 0.023),
                STEEL, dt=0.24, joint=0.74, weld=0.78)
            beam((s * 1.044, y, -0.567),
                 (s * 0.808, y, -0.338),
                 0.022, 0.026, GREEN2, 0.22, 0.40, 0.11, up=Y)
            beam((s * 0.674, y, -0.341),
                 (s * 0.829, y, -0.341),
                 0.026, 0.022, STEEL, 0.21, 0.56, 0.11, up=Y)
            for dy in (-0.174, 0.174):
                nut((s * 1.038, y + dy, -0.652), -X * s,
                    0.011, 0.012, BOLT, 0.24, 0.14)

    box((-0.92, -8.67, -0.760), (0.019, 0.714, 0.149),
        GREEN2, 0.017, X, 0.23, 0.47, 0.12, weld=0.79)
    for y in (-8.954, -8.386):
        beam((-0.920, y, -0.696), (-0.798, y, -0.331),
             0.026, 0.024, STEEL, 0.22, 0.55, 0.13, up=Y)


# ---------------------------------------------------------------------------
# Adaptive tessellation with a strict final triangle ceiling
# ---------------------------------------------------------------------------

def generate(q):
    global quality
    quality = q
    random.seed(1986)
    reset()

    build_beds()
    build_crankcase()
    build_heads()
    build_filters()
    build_exhaust()
    build_front_guard()
    build_drive()
    build_day_tank()
    build_electrics()
    build_sea_chest()
    build_risers()
    build_overhead()

    return triangles


# Minimum tessellation is reserved for curved silhouettes. If the total
# requires further economy, reduce only the least visible radial sections.
base_resolution = resolution


def economical_resolution(n, floor=5, importance=1.0):
    if floor >= 20:
        minimum = max(16, floor - 4)
    elif floor >= 12:
        minimum = max(10, floor - 2)
    elif floor >= 8:
        minimum = max(6, floor - 2)
    else:
        minimum = max(5, floor - 1)
    return max(minimum, int(minimum + (n - minimum) *
                            quality * importance + 0.5))


def compact_resolution(n, floor=5, importance=1.0):
    if floor >= 20:
        minimum = 16
    elif floor >= 12:
        minimum = 9
    elif floor >= 9:
        minimum = 7
    else:
        minimum = 5
    return max(minimum, int(minimum + (n - minimum) *
                            quality * importance + 0.5))


low = 0.0
high = 2.2
minimum_count = generate(low)

if minimum_count > TARGET:
    resolution = economical_resolution
    minimum_count = generate(low)

if minimum_count > TARGET:
    resolution = compact_resolution
    minimum_count = generate(low)

# Preserve all supplied stations even if the minimum radial allocation
# is unusually expensive. Straight hidden bevels are economised first.
if minimum_count > TARGET:
    original_box = box

    def budget_box(c, size, mat, bevel=0.0, axis=Z, dt=None, joint=0.27,
                   oil=None, touch=0.0, weld=0.0, end=0.0, anchor=None,
                   important=False):
        if not important and (dt is not None and dt < 0.85):
            bevel = 0.0
            end = 0.0
        if mat in (GASKET, BLACK, RUBBER) and not important:
            bevel = 0.0
            end = 0.0
        return original_box(c, size, mat, bevel, axis, dt, joint,
                            oil, touch, weld, end, anchor, important)

    box = budget_box
    minimum_count = generate(low)

if minimum_count > TARGET:
    previous_box = box

    def reserve_box(c, size, mat, bevel=0.0, axis=Z, dt=None, joint=0.27,
                    oil=None, touch=0.0, weld=0.0, end=0.0, anchor=None,
                    important=False):
        if not important and min(size) < 0.055:
            bevel = 0.0
            end = 0.0
        return previous_box(c, size, mat, bevel, axis, dt, joint,
                            oil, touch, weld, end, anchor, important)

    box = reserve_box
    minimum_count = generate(low)

if minimum_count > LIMIT:
    raise RuntimeError("The closed machinery assembly exceeds its triangle limit.")

best_quality = low
best_count = minimum_count

for iteration in range(15):
    mid = (low + high) / 2
    count = generate(mid)
    if count <= TARGET:
        if count >= best_count:
            best_quality = mid
            best_count = count
        low = mid
    else:
        high = mid

generate(best_quality)


def finishing_hardware():
    global detail_default, oil_default
    detail_default, oil_default = 1.0, 0.35

    candidates = []

    for s in SIDES:
        for y in (-3.188, -3.486, -3.809, -4.135,
                  -4.460, -4.785, -5.108):
            candidates.append(((s * 0.461, y, -1.286), X * s,
                               0.013, 0.016, BOLT, 1.0, 0.43))
            candidates.append(((s * 0.463, y, -1.877), X * s,
                               0.013, 0.016, BOLT, 0.96, 0.70))

    for y in (-5.320, -5.120, -4.920, -4.720, -4.520, -4.420):
        for x in (1.956, 2.286):
            candidates.append(((x, y, -0.670), Z,
                               0.012, 0.015, BOLT, 0.80, 0.22))

    for y in (-6.192, -5.971, -5.751, -5.531, -5.311, -5.091):
        for z in (-1.712, -0.709):
            candidates.append(((-1.901, y, z), X,
                               0.010, 0.013, BOLT, 0.96, 0.13))

    for s in SIDES:
        for y in (-3.145, -3.72, -4.35, -5.115):
            candidates.append(((s * 0.468, y, -2.045), Z,
                               0.014, 0.017, BOLT, 0.81, 0.61))

    for s in SIDES:
        for y in (-2.855, -2.473):
            candidates.append(((1.96 + s * 0.169, y, -2.089), Z,
                               0.014, 0.018, BOLT, 0.87, 0.57))

    for c, a, r, length, mat, dt, oil in candidates:
        if triangles + 20 > LIMIT:
            break
        nut(c, a, r, length, mat, dt, oil)


finishing_hardware()

if triangles > LIMIT:
    raise RuntimeError("Triangle budget exceeded during final detailing.")

# ---------------------------------------------------------------------------
# Final single-mesh assembly
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronEngine")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for m in materials:
    mesh.materials.append(m)

mesh.polygons.foreach_set("material_index", material_ids)
mesh.polygons.foreach_set("use_smooth", smooth_flags)

sharp_flags = []
for edge in mesh.edges:
    a, b = edge.vertices
    sharp_flags.append((min(a, b), max(a, b)) in sharp_edges)

sharp_attribute = mesh.attributes.get("sharp_edge")
if sharp_attribute is None:
    sharp_attribute = mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
sharp_attribute.data.foreach_set("value", sharp_flags)


def float_attribute(name, domain, values):
    attribute = mesh.attributes.new(name, "FLOAT", domain)
    attribute.data.foreach_set("value", values)


def vector_attribute(name, values):
    attribute = mesh.attributes.new(name, "FLOAT_VECTOR", "CORNER")
    attribute.data.foreach_set("vector", [component
                                          for xyz in values
                                          for component in xyz])


float_attribute("detail", "FACE", details)
float_attribute("joint_load", "FACE", joints)
float_attribute("oil_load", "FACE", oils)
float_attribute("contact_polish", "FACE", contacts)
float_attribute("weld_load", "FACE", welds)

vector_attribute("plate_coord", coords)
vector_attribute("plate_limit", limits)
vector_attribute("fastener_anchor", anchors)

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final triangulated mesh exceeds 30,000 triangles.")

engine = bpy.data.objects.new("HeronEngine", mesh)
bpy.context.scene.collection.objects.link(engine)

engine.location = (0.0, 0.0, 0.0)
engine.rotation_euler = (0.0, 0.0, 0.0)
engine.scale = (1.0, 1.0, 1.0)

engine["triangle_count"] = len(mesh.loop_triangles)
engine["texture_resolution"] = 2048
engine["coordinate_system"] = "Ship datum, metres, bow -Y, starboard -X"
engine["assembly"] = "Fixed six-cylinder marine diesel and engine-room services"
