import bpy
import math
import random
from mathutils import Vector, Quaternion

# BLUE HERON
# Machinery installation in vessel coordinates, metres, Z upward.
# All components are constructed as closed solids in a single mesh.
# The origin remains at the ship's datum.

random.seed(1986)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
V = Vector

X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

materials = []
material_index = {}


def linear_rgb(value):
    value = value.lstrip("#")
    channels = [int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in channels
    ) + (1.0,)


def material(name, base, repair, metal, rough, kind="paint", wear=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = linear_rgb(base)

    tree = m.node_tree
    tree.nodes.clear()

    def node(typ, x, y):
        n = tree.nodes.new(typ)
        n.location = (x, y)
        return n

    def connect(a, b):
        tree.links.new(a, b)

    def put(socket, value):
        if isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            connect(value, socket)

    def calc(op, a, b=None, x=0, y=0, clamp=False):
        n = node("ShaderNodeMath", x, y)
        n.operation = op
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def mix(f, a, b, x, y):
        n = node("ShaderNodeMixRGB", x, y)
        n.blend_type = "MIX"
        put(n.inputs[0], f)
        put(n.inputs[1], linear_rgb(a) if isinstance(a, str) else a)
        put(n.inputs[2], linear_rgb(b) if isinstance(b, str) else b)
        return n.outputs[0]

    def ramp(source, stops, x, y):
        n = node("ShaderNodeValToRGB", x, y)
        cr = n.color_ramp
        cr.interpolation = "EASE"
        cr.elements[0].position = stops[0][0]
        cr.elements[1].position = stops[-1][0]

        def as_color(v):
            return linear_rgb(v) if isinstance(v, str) else (v, v, v, 1.0)

        cr.elements[0].color = as_color(stops[0][1])
        cr.elements[1].color = as_color(stops[-1][1])
        for pos, value in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = as_color(value)
        connect(source, n.inputs[0])
        return n.outputs[0]

    def noise(coord, scale, detail, roughness, x, y, distortion=0.0):
        n = node("ShaderNodeTexNoise", x, y)
        n.noise_dimensions = "3D"
        connect(coord, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def attr(key, x, y):
        n = node("ShaderNodeAttribute", x, y)
        n.attribute_type = "GEOMETRY"
        n.attribute_name = key
        return n

    out = node("ShaderNodeOutputMaterial", 1990, 100)
    bs = node("ShaderNodeBsdfPrincipled", 1710, 100)
    connect(bs.outputs["BSDF"], out.inputs["Surface"])

    tc = node("ShaderNodeTexCoord", -1950, 430)
    coord = tc.outputs["Object"]

    offset = node("ShaderNodeVectorMath", -1750, 420)
    offset.operation = "ADD"
    connect(coord, offset.inputs[0])
    k = len(materials) + 1
    offset.inputs[1].default_value = (
        13.73 + k * 1.529,
        22.41 - k * 0.839,
        5.17 + k * 2.137,
    )
    p = offset.outputs["Vector"]

    broad = noise(p, 2.7, 4.5, 0.69, -1490, 780, 0.23)
    medium = noise(p, 16.0, 5.0, 0.71, -1490, 530, 0.29)
    grain = noise(p, 112.0, 3.0, 0.68, -1490, 250, 0.17)
    fine = noise(p, 490.0, 2.0, 0.63, -1490, -30)

    stretch = node("ShaderNodeVectorMath", -1740, -330)
    stretch.operation = "MULTIPLY"
    connect(p, stretch.inputs[0])
    stretch.inputs[1].default_value = (1.0, 1.0, 0.105)
    streak = noise(stretch.outputs[0], 42.0, 4.0, 0.71, -1490, -330, 0.42)

    edge_attr = attr("edge_age", -1500, -600).outputs["Fac"]
    oil_attr = attr("oil_load", -1500, -790).outputs["Fac"]
    local_attr = attr("plate_coord", -1740, -1070).outputs["Vector"]
    bounds_attr = attr("plate_limit", -1740, -1280).outputs["Vector"]

    ab = node("ShaderNodeVectorMath", -1490, -1080)
    ab.operation = "ABSOLUTE"
    connect(local_attr, ab.inputs[0])
    distance = node("ShaderNodeVectorMath", -1290, -1080)
    distance.operation = "SUBTRACT"
    connect(bounds_attr, distance.inputs[0])
    connect(ab.outputs[0], distance.inputs[1])

    sep = node("ShaderNodeSeparateXYZ", -1090, -1080)
    connect(distance.outputs[0], sep.inputs[0])
    d0 = calc("MINIMUM", sep.outputs[0], sep.outputs[1], -900, -1080)
    d1 = calc("MINIMUM", d0, sep.outputs[2], -720, -1080)
    boundary = ramp(d1, [(0.0, 1.0), (0.004, 0.70), (0.019, 0.0)], -520, -1080)

    patch = ramp(broad, [(0.38, 0.04), (0.52, 0.27), (0.57, 0.82),
                         (0.72, 0.96)], -1190, 870)
    color = mix(patch, base, repair, -900, 830)

    mottling = ramp(medium, [(0.23, 0.27), (0.5, 0.07), (0.76, 0.0)],
                    -1180, 640)
    color = mix(mottling, color, "242B26", -670, 750)

    rim = calc("MAXIMUM", edge_attr, boundary, -280, -870)
    rim = calc("MULTIPLY", rim, wear, -90, -870)

    chip_noise = calc("MULTIPLY", grain, 0.56, -1030, 280)
    chip_noise = calc("ADD", chip_noise,
                      calc("MULTIPLY", medium, 0.44, -1050, 420),
                      -800, 350)
    chip_noise = calc("ADD", chip_noise,
                      calc("MULTIPLY", rim, 0.247, 70, -760),
                      260, -550)

    scratch_coord = node("ShaderNodeVectorMath", -1740, -550)
    scratch_coord.operation = "MULTIPLY"
    connect(p, scratch_coord.inputs[0])
    scratch_coord.inputs[1].default_value = (0.16, 2.8, 3.1)
    scratches = noise(scratch_coord.outputs[0], 105.0, 2.0, 0.65,
                      -1250, -520, 0.12)
    scratch_mask = ramp(scratches, [(0.70, 0.0), (0.765, 0.62),
                                    (0.83, 1.0)], -1010, -520)
    scratch_mask = calc("MULTIPLY", scratch_mask, rim, 140, -980)

    corrosion = ramp(streak, [(0.52, 0.0), (0.61, 0.16), (0.71, 0.75),
                              (0.81, 0.96)], -1200, -300)
    corrosion = calc("MULTIPLY", corrosion,
                     ramp(broad, [(0.36, 0.08), (0.64, 0.9)], -990, -180),
                     -710, -270)

    chip = 0.0
    relief = grain

    if kind in {"paint", "deck", "hotpaint"}:
        primer = ramp(chip_noise, [(0.616, 0.0), (0.664, 0.67),
                                   (0.72, 1.0)], 450, 600)
        chip = ramp(chip_noise, [(0.67, 0.0), (0.712, 0.81),
                                 (0.79, 1.0)], 450, 360)
        chip = calc("MAXIMUM", chip, scratch_mask, 660, 330)

        rust_color = ramp(medium, [(0.24, "322419"), (0.40, "57331F"),
                                   (0.56, "875037"), (0.73, "AA7044")],
                          -390, 420)
        exposed = mix(ramp(grain, [(0.39, 0.05), (0.66, 0.96)], -160, 390),
                      rust_color, "818783", 110, 420)
        color = mix(primer, color, "654637", 670, 710)
        color = mix(chip, color, exposed, 880, 630)

        rust_amount = calc("MULTIPLY", corrosion, 0.45 * wear, 80, -270)
        color = mix(rust_amount, color, rust_color, 1060, 650)

        salt = ramp(grain, [(0.61, 0.0), (0.73, 0.23), (0.81, 0.51)],
                    -350, 90)
        salt = calc("MULTIPLY", salt,
                    ramp(broad, [(0.42, 0.0), (0.67, 0.88)], -340, -70),
                    -90, 50)
        color = mix(salt, color, "C4C5AE", 1070, 480)

        metallic = calc("ADD", metal,
                        calc("MULTIPLY", chip, 0.66, 870, 240),
                        1080, 220, True)
        relief = calc("SUBTRACT", grain,
                      calc("MULTIPLY", chip, 0.76, 850, -100),
                      1070, -100)

    elif kind in {"steel", "brass", "copper", "heat"}:
        oxide = {
            "steel": "574233",
            "brass": "426958",
            "copper": "3B665E",
            "heat": "36261E",
        }[kind]
        ox = calc("MULTIPLY", corrosion, 0.72 * wear, 30, 70)
        color = mix(ox, color, oxide, 550, 670)
        polish = calc("MULTIPLY", rim,
                      ramp(medium, [(0.32, 0.04), (0.69, 0.68)], -80, 160),
                      160, 180)
        polish_color = {
            "steel": "B5B8AD",
            "brass": "D5AA58",
            "copper": "CD8559",
            "heat": "9A8673",
        }[kind]
        color = mix(polish, color, polish_color, 790, 650)
        metallic = calc("SUBTRACT", metal,
                        calc("MULTIPLY", ox, 0.52, 590, 250),
                        810, 250, True)
    else:
        metallic = metal

    if kind in {"lag_y", "lag_x"}:
        separate = node("ShaderNodeSeparateXYZ", -970, -1450)
        connect(coord, separate.inputs[0])
        along = separate.outputs[1 if kind == "lag_y" else 0]
        phase = calc("MULTIPLY", along, 88.5, -760, -1450)
        phase = calc("ADD", phase,
                     calc("MULTIPLY", medium, 0.49, -780, -1600),
                     -550, -1450)
        fold = calc("SINE", phase, None, -350, -1450)
        fold = calc("MULTIPLY_ADD", fold, 0.5, -160, -1450)
        # Scalar multiply-add defaults to zero in its third socket.
        fold = calc("ADD", fold, 0.5, 20, -1450)
        weave = ramp(fold, [(0.0, 0.78), (0.12, 0.11), (0.5, 0.0),
                            (0.91, 0.02), (1.0, 0.24)], 220, -1450)
        color = mix(weave, color, "514D40", 920, 620)
        relief = calc("ADD", calc("MULTIPLY", fine, 0.68, 400, -1150),
                      calc("MULTIPLY", fold, 0.32, 400, -1300),
                      640, -1160)

    if kind == "deck":
        # Alternating raised lozenges, evaluated in physical metres.
        s = node("ShaderNodeSeparateXYZ", -1240, -1800)
        connect(coord, s.inputs[0])
        u = calc("MULTIPLY", calc("ADD", s.outputs[0], s.outputs[1],
                                  -1020, -1740), 18.8, -820, -1740)
        v = calc("MULTIPLY", calc("SUBTRACT", s.outputs[0], s.outputs[1],
                                  -1020, -1900), 18.8, -820, -1900)

        def diamond(a, b, off, yy):
            aa = calc("ADD", a, off, -610, yy)
            bb = calc("ADD", b, off, -610, yy - 100)
            aa = calc("FRACT", aa, None, -430, yy)
            bb = calc("FRACT", bb, None, -430, yy - 100)
            aa = calc("ABSOLUTE", calc("SUBTRACT", aa, 0.5, -260, yy),
                      None, -70, yy)
            bb = calc("ABSOLUTE", calc("SUBTRACT", bb, 0.5, -260, yy - 100),
                      None, -70, yy - 100)
            a1 = calc("MULTIPLY", aa, 2.55, 100, yy)
            b1 = calc("MULTIPLY", bb, 8.1, 100, yy - 100)
            return ramp(calc("ADD", a1, b1, 280, yy),
                        [(0.0, 1.0), (0.64, 0.93), (0.96, 0.0)],
                        460, yy)

        d_a = diamond(u, v, 0.0, -1780)
        d_b = diamond(v, u, 0.5, -2110)
        tread = calc("MAXIMUM", d_a, d_b, 700, -1790)
        rub = calc("MULTIPLY", tread,
                   ramp(medium, [(0.24, 0.18), (0.63, 0.89)], 680, -2010),
                   880, -1780)
        color = mix(rub, color, "858B82", 1250, 530)
        metallic = calc("MAXIMUM", metallic,
                        calc("MULTIPLY", rub, 0.84, 1040, -1720),
                        1280, 190)
        relief = calc("ADD", calc("MULTIPLY", relief, 0.12, 1090, -1570),
                      tread, 1280, -1520)

    oily = ramp(streak, [(0.33, 0.03), (0.47, 0.18), (0.61, 0.74),
                         (0.74, 1.0)], -640, -480)
    oily = calc("MULTIPLY", oily, oil_attr, -410, -480)
    oily = calc("MULTIPLY", oily, 0.81, -200, -480)

    color = mix(oily, color, "201E15", 1450, 530)
    connect(color, bs.inputs["Base Color"])
    put(bs.inputs["Metallic"], metallic)

    rough_var = calc("SUBTRACT", medium, 0.5, 750, -400)
    rough_var = calc("MULTIPLY", rough_var, 0.37, 940, -400)
    rough_var = calc("ADD", rough_var, rough, 1120, -400)
    rough_var = calc("SUBTRACT", rough_var,
                     calc("MULTIPLY", oily, 0.29, 1110, -590),
                     1320, -400, True)
    if kind == "deck":
        rough_var = calc("SUBTRACT", rough_var,
                         calc("MULTIPLY", rub, 0.18, 1230, -820),
                         1480, -390, True)
    put(bs.inputs["Roughness"], rough_var)

    bump = node("ShaderNodeBump", 1490, -90)
    bump.inputs["Strength"].default_value = {
        "deck": 0.55,
        "lag_x": 0.47,
        "lag_y": 0.47,
        "rubber": 0.18,
        "glass": 0.045,
        "brass": 0.16,
        "copper": 0.17,
        "steel": 0.20,
    }.get(kind, 0.32)
    bump.inputs["Distance"].default_value = {
        "deck": 0.0036,
        "lag_x": 0.0017,
        "lag_y": 0.0017,
        "glass": 0.00008,
    }.get(kind, 0.00078)
    put(bump.inputs["Height"], relief)
    connect(bump.outputs["Normal"], bs.inputs["Normal"])

    material_index[name] = len(materials)
    materials.append(m)
    return len(materials) - 1


GREEN = material("Engine enamel | old sea green", "48665A", "607869",
                 0.12, 0.39, "paint", 1.13)
GREEN2 = material("Engine enamel | repaired castings", "39574E", "526F60",
                  0.13, 0.42, "paint", 1.06)
LIGHT = material("Cylinder covers | chalked enamel", "698174", "829386",
                 0.10, 0.39, "paint", 1.07)
DARK = material("Sump and beds | dark green", "263E39", "39514A",
                0.19, 0.47, "paint", 1.20)
GREY = material("Auxiliary machinery | service grey", "64716B", "818B7E",
                0.13, 0.46, "paint", 1.10)
BLUE = material("Reduction gear | blue green", "344E50", "496469",
                0.16, 0.44, "paint", 1.16)
PIPE = material("Pipe enamel | old grey green", "69796F", "899187",
                0.15, 0.43, "paint", 1.12)
IVORY = material("Filter lacquer | dirty ivory", "B1AD91", "D1CBB0",
                 0.11, 0.43, "paint", 0.99)
RED = material("Valve wheels | worn oxide red", "793429", "9E4934",
               0.18, 0.41, "paint", 1.31)
OCHRE = material("Safety guard | faded ochre", "916C32", "B18C4C",
                  0.16, 0.46, "paint", 1.24)
STEEL = material("Machined steel | damp", "646C69", "929691",
                 0.83, 0.32, "steel", 0.91)
IRON = material("Cast iron | blackened", "303632", "50544D",
                0.68, 0.51, "steel", 1.14)
BOLT = material("Fasteners | zinc and oil", "797E72", "A2A696",
                0.82, 0.34, "steel", 0.88)
BRASS = material("Gunmetal and worn brass", "947039", "C69C55",
                 0.81, 0.29, "brass", 0.85)
COPPER = material("Annealed copper | aged", "854D32", "B5754A",
                  0.77, 0.32, "copper", 1.02)
HOT = material("Turbo iron | heat browned", "503F32", "79604B",
               0.69, 0.53, "heat", 1.25)
LAG = material("Exhaust blanket | stitched canvas", "8A8066", "AEA58A",
               0.02, 0.79, "lag_y", 0.83)
LAGX = material("Exhaust trunk | fibrous insulation", "817861", "A59C83",
                0.03, 0.78, "lag_x", 0.86)
RUBBER = material("Hose and isolators | nitrile", "181D1C", "2D332E",
                  0.02, 0.64, "rubber", 0.39)
GASKET = material("Compressed gasket | graphite", "161B19", "2B302B",
                  0.20, 0.56, "rubber", 0.28)
BLACK = material("Battery cases | vulcanite", "242B29", "404640",
                 0.05, 0.49, "rubber", 0.51)
DECK = material("Chequer plate | boot polished", "465A52", "5D7066",
                0.32, 0.48, "deck", 1.33)
GLASS = material("Sight tube | dark amber oil", "4C391A", "9B7939",
                 0.22, 0.16, "glass", 0.10)

# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_materials = []
face_detail = []
face_age = []
face_oil = []
face_smooth = []
corner_coords = []
corner_limits = []
sharp_edges = set()
triangles = 0
quality = 1.0
detail_default = 1.0
oil_default = 0.0


def reset_geometry():
    global triangles
    verts.clear()
    faces.clear()
    face_materials.clear()
    face_detail.clear()
    face_age.clear()
    face_oil.clear()
    face_smooth.clear()
    corner_coords.clear()
    corner_limits.clear()
    sharp_edges.clear()
    triangles = 0


def resolution(n, minimum=6):
    return max(minimum, int(n * quality + 0.5))


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def point(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, mat, detail=None, age=0.0, oil=None, smooth=False,
         coords=None, limits=None):
    global triangles
    n = len(indices)
    faces.append(tuple(indices))
    face_materials.append(mat)
    face_detail.append(detail_default if detail is None else detail)
    face_age.append(age)
    face_oil.append(oil_default if oil is None else oil)
    face_smooth.append(smooth)
    triangles += n - 2

    if coords is None:
        corner_coords.extend([(0.0, 0.0, 0.0)] * n)
    else:
        corner_coords.extend(coords)

    if limits is None:
        corner_limits.extend([(3.0, 3.0, 3.0)] * n)
    else:
        corner_limits.extend([limits] * n)


def frame(axis):
    a = V(axis).normalized()
    u = Y.copy() if abs(a.x) > 0.95 else X.copy()
    u = (u - a * u.dot(a)).normalized()
    v = a.cross(u).normalized()
    return u, v, a


def band_material(m, i):
    if isinstance(m, (tuple, list)):
        return m[min(i, len(m) - 1)]
    return m


def ring_edges(ring):
    for i in range(len(ring)):
        sharp(ring[i], ring[(i + 1) % len(ring)])


def join_rings(a, b, mat, detail=None, age=0.0, oil=None,
               smooth=True, band_length=None):
    n = len(a)
    for j in range(n):
        k = (j + 1) % n
        co = None
        lim = None
        if band_length is not None and band_length > 0.036:
            h = band_length * 0.5
            co = [(0, -h, 0), (0, -h, 0), (0, h, 0), (0, h, 0)]
            lim = (3.0, h, 3.0)
        face((a[j], a[k], b[k], b[j]), mat, detail, age, oil,
             smooth, co, lim)


def box(c, size, mat, bevel=0.0, axis=Z, detail=None, age=0.12,
        oil=None, end_bevel=0.0, corners=1):
    c = V(c)
    u, v, a = frame(axis)
    sx, sy, sz = size

    if abs(a.x) > 0.99:
        dx, dy, dz = sy, sz, sx
    elif abs(a.y) > 0.99:
        dx, dy, dz = sx, sz, sy
    else:
        dx, dy, dz = sx, sy, sz

    hx, hy, hz = dx * 0.5, dy * 0.5, dz * 0.5
    bevel = min(bevel, hx * 0.80, hy * 0.80)
    eb = min(end_bevel, hz * 0.72, hx * 0.4, hy * 0.4)

    def outline(inset):
        w = hx - inset
        h = hy - inset
        r = max(0.0, min(bevel - inset * 0.4, w * 0.9, h * 0.9))
        if bevel < 0.00001:
            return [(w, h), (-w, h), (-w, -h), (w, -h)]
        out = []
        for j, (cx, cy) in enumerate(((w - r, h - r), (-w + r, h - r),
                                      (-w + r, -h + r), (w - r, -h + r))):
            for k in range(corners + 1):
                angle = (j + k / corners) * PI * 0.5
                out.append((cx + r * cos(angle), cy + r * sin(angle)))
        return out

    prof = [(-hz, 0.0), (hz, 0.0)]
    if eb > 0.00001:
        prof = [(-hz, eb), (-hz + eb, 0), (hz - eb, 0), (hz, eb)]

    rings = []
    outlines = []
    for z, inset in prof:
        xy = outline(inset)
        outlines.append(xy)
        rings.append([point(c + u * xx + v * yy + a * z) for xx, yy in xy])

    for j in (0, len(rings) - 1):
        ids = rings[j]
        xy = outlines[j]
        cap_coords = [(xx, yy, 0.0) for xx, yy in xy]
        if j == 0:
            ids = list(reversed(ids))
            cap_coords.reverse()
        inset = prof[j][1]
        face(ids, mat, detail, age, oil, False, cap_coords,
             (hx - inset, hy - inset, 3.0))

    for ri in range(len(rings) - 1):
        lo, hi = rings[ri], rings[ri + 1]
        band_h = (prof[ri + 1][0] - prof[ri][0]) * 0.5
        for j in range(len(lo)):
            k = (j + 1) % len(lo)
            p1, p2 = outlines[ri][j], outlines[ri][k]
            half = 0.5 * math.hypot(p1[0] - p2[0], p1[1] - p2[1])
            edge_face = (bevel > 0 and j % (corners + 1) != corners)
            edge_face = edge_face or (eb > 0 and ri != 1)
            coords = [(-half, -band_h, 0), (half, -band_h, 0),
                      (half, band_h, 0), (-half, band_h, 0)]
            face((lo[j], lo[k], hi[k], hi[j]), mat, detail,
                 max(age, 0.84) if edge_face else age,
                 oil, False, coords, (half, band_h, 3.0))


def beam(p, q, width, depth, mat, detail=None, age=0.35, oil=None,
         up=None):
    p, q = V(p), V(q)
    a = (q - p).normalized()
    if up is None:
        u, v, a = frame(a)
    else:
        u = V(up)
        u = (u - a * a.dot(u)).normalized()
        v = a.cross(u)
    w, d = width / 2, depth / 2
    sides = [(-w, -d), (w, -d), (w, d), (-w, d)]
    low = [point(p + u * h + v * k) for h, k in sides]
    high = [point(q + u * h + v * k) for h, k in sides]
    face(low[::-1], mat, detail, age, oil)
    face(high, mat, detail, age, oil)
    join_rings(low, high, mat, detail, age, oil, False)


def profile(c, axis, sections, mat, n=16, detail=None, age=0.22,
            oil=None, closed=False, phase=0.0, fixed=False,
            smooth=True, caps=None, ellipse=1.0):
    c = V(c)
    u, v, a = frame(axis)
    n = n if fixed else resolution(n)
    circles = [
        u * cos(phase + TAU * i / n) + v * (sin(phase + TAU * i / n) * ellipse)
        for i in range(n)
    ]
    rings = []
    for h, r in sections:
        rings.append([point(c + a * h + dr * r) for dr in circles])

    count = len(rings) if closed else len(rings) - 1
    for k in range(count):
        j = (k + 1) % len(rings)
        dh = abs(sections[k][0] - sections[j][0])
        dr = abs(sections[k][1] - sections[j][1])
        m = band_material(mat, k)
        join_rings(rings[k], rings[j], m, detail,
                   max(age, 0.72) if dr > dh * 0.7 else age,
                   oil, smooth and dh > 0.000001, dh)
        if dr > 0.0001 or k == 0 or j == len(rings) - 1:
            ring_edges(rings[k])
            ring_edges(rings[j])

    if not closed:
        m0 = band_material(mat, 0) if caps is None else caps[0]
        m1 = band_material(mat, len(rings) - 2) if caps is None else caps[1]
        face(rings[0][::-1], m0, detail, age, oil)
        face(rings[-1], m1, detail, age, oil)
        ring_edges(rings[0])
        ring_edges(rings[-1])


def cyl(c, axis, r, length, mat, n=16, detail=None, age=0.28,
        oil=None, fixed=False, smooth=True, phase=0.0):
    h = length * 0.5
    profile(c, axis, [(-h, r), (h, r)], mat, n, detail, age, oil,
            phase=phase, fixed=fixed, smooth=smooth)


def rod(p, q, r, mat, n=10, detail=None, age=0.28, oil=None):
    p, q = V(p), V(q)
    cyl((p + q) * 0.5, q - p, r, (q - p).length, mat, n, detail, age, oil)


def annulus(c, axis, outer, inner, length, mat, n=24, detail=None,
            age=0.55, oil=None):
    h = length * 0.5
    profile(c, axis, [(-h, outer), (h, outer), (h, inner), (-h, inner)],
            mat, n, detail, age, oil, closed=True)


def nut(c, axis, r=0.014, length=0.014, mat=BOLT, detail=None,
        oil=None, turn=0.0):
    cyl(c, axis, r, length, mat, 6, detail, 0.84, oil,
        fixed=True, smooth=False, phase=turn + PI / 6)


def bolt_circle(c, axis, radius, count, size=0.016, length=0.014,
                mat=BOLT, detail=None, phase=0.0, oil=None):
    c = V(c)
    u, v, a = frame(axis)
    for i in range(count):
        ang = phase + TAU * i / count
        nut(c + radius * (u * cos(ang) + v * sin(ang)), a,
            size, length, mat, detail, oil, ang)


def sweep(points, r, mat, n=10, detail=None, age=0.28, oil=None,
          radii=None, fixed=False):
    pts = [V(p) for p in points]
    n = n if fixed else resolution(n, 5)
    if radii is None:
        radii = [r] * len(pts)

    tangents = []
    for i in range(len(pts)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            ta = (pts[i] - pts[i - 1]).normalized()
            tb = (pts[i + 1] - pts[i]).normalized()
            t = (ta + tb).normalized()
        tangents.append(t)

    u, v, a = frame(tangents[0])
    rings = []
    for i, (p, t, radius) in enumerate(zip(pts, tangents, radii)):
        if i:
            u = a.rotation_difference(t) @ u
            u = (u - t * t.dot(u)).normalized()
            v = t.cross(u)
        a = t
        rings.append([
            point(p + radius * (u * cos(TAU * j / n) + v * sin(TAU * j / n)))
            for j in range(n)
        ])

    for i in range(len(rings) - 1):
        join_rings(rings[i], rings[i + 1], band_material(mat, i),
                   detail, age, oil, True)

    face(rings[0][::-1], band_material(mat, 0), detail, age, oil)
    face(rings[-1], band_material(mat, len(rings) - 2), detail, age, oil)
    ring_edges(rings[0])
    ring_edges(rings[-1])


def pipe(points, radius, mat, bend=0.065, n=10, detail=None,
         age=0.32, oil=None, steps=None):
    pts = [V(p) for p in points]
    pts = [p for i, p in enumerate(pts)
           if i == 0 or (p - pts[i - 1]).length > 0.00001]
    if len(pts) == 2:
        rod(pts[0], pts[1], radius, mat, n, detail, age, oil)
        return

    path = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1:i + 2]
        incoming = (b - a).normalized()
        outgoing = (c - b).normalized()
        dot = max(-1.0, min(1.0, incoming.dot(outgoing)))
        if dot > 0.9999:
            continue
        angle = math.acos(dot)
        if angle > PI - 0.0001:
            continue
        dist = min(bend * math.tan(angle / 2),
                   (b - a).length * 0.44, (c - b).length * 0.44)
        rad = dist / math.tan(angle / 2)
        p0 = b - incoming * dist
        normal = incoming.cross(outgoing).normalized()
        center = p0 + normal.cross(incoming) * rad
        rotvec = p0 - center
        segs = steps if steps is not None else max(
            2, int(quality * angle * 2.6 + 0.5))
        if (p0 - path[-1]).length > 0.00001:
            path.append(p0)
        for k in range(1, segs + 1):
            path.append(center + Quaternion(normal, angle * k / segs) @ rotvec)

    if (path[-1] - pts[-1]).length > 0.00001:
        path.append(pts[-1])
    sweep(path, radius, mat, n, detail, age, oil)


def torus(c, axis, major, minor, mat, n=22, m=7, detail=None,
          age=0.63, oil=None):
    c = V(c)
    u, v, a = frame(axis)
    n = resolution(n, 12)
    m = resolution(m, 5)
    rings = []
    for i in range(n):
        ang = TAU * i / n
        radial = u * cos(ang) + v * sin(ang)
        rings.append([
            point(c + radial * (major + minor * cos(TAU * j / m))
                  - a * (minor * sin(TAU * j / m)))
            for j in range(m)
        ])
    for i in range(n):
        join_rings(rings[i], rings[(i + 1) % n], mat, detail, age, oil)


def flange(c, axis, radius, thickness, mat, n=14, detail=None,
           bolts=0, bolt_size=0.011, oil=None):
    c = V(c)
    a = V(axis).normalized()
    cyl(c, a, radius, thickness, mat, n, detail, 0.61, oil)
    if bolts:
        bolt_circle(c + a * (thickness * 0.5 + bolt_size * 0.29),
                    a, radius * 0.77, bolts, bolt_size, bolt_size * 0.77,
                    BOLT, detail, PI / bolts, oil)


def handwheel(c, axis, radius, mat=RED, detail=1.0, spokes=4):
    c = V(c)
    u, v, a = frame(axis)
    tube = min(0.0145, radius * 0.107)
    torus(c, a, radius - tube, tube, mat, 24, 7, detail, 0.92)
    cyl(c, a, radius * 0.236, tube * 2.35, mat, 12, detail, 0.67)
    nut(c + a * tube * 1.13, a, radius * 0.137, tube * 0.9,
        BRASS, detail, turn=0.16)
    for i in range(spokes):
        t = TAU * i / spokes + 0.21
        dr = u * cos(t) + v * sin(t)
        beam(c + dr * radius * 0.14 - a * tube * 0.33,
             c + dr * (radius - tube * 0.62),
             tube * 1.23, tube * 1.39, mat, detail, 0.71, up=a)


def volute(c, axis, major, r0, r1, mat, start=0.0, detail=0.85):
    c = V(c)
    u, v, a = frame(axis)
    ns = resolution(20, 12)
    coords = []
    rr = []
    for i in range(ns + 1):
        f = i / ns
        ang = start + f * 1.78 * PI
        radius = major * (0.80 + f * 0.20)
        coords.append(c + radius * (cos(ang) * u + sin(ang) * v))
        rr.append(r0 + (r1 - r0) * f)
    sweep(coords, 0, mat, 10, detail, 0.48, 0.18, rr)


# ---------------------------------------------------------------------------
# Machinery
# ---------------------------------------------------------------------------

head_positions = [-3.45, -3.74, -4.03, -4.32, -4.61, -4.90]
door_positions = [-3.32, -3.65, -3.97, -4.30, -4.62, -4.95]
cover_positions = [-3.36, -4.18, -4.98]
rail_clips = [-3.24, -3.86, -4.50, -5.06]
overhead_clips = [-2.55, -3.64, -4.73, -5.82]
valve_heights = [-1.41, -0.75]
switch_positions = [-5.22, -5.43, -5.65, -5.86, -6.07]


def build_beds():
    global detail_default, oil_default
    detail_default = 0.50
    oil_default = 0.27

    # Fabricated I-section beds, with the original bottom and top datums.
    for side in (-1, 1):
        x = side * 0.397
        box((x, -4.14, -2.307), (0.246, 2.24, 0.046), DARK,
            0.012, detail=0.35)
        box((x, -4.14, -2.188), (0.042, 2.222, 0.206), DARK,
            detail=0.32)
        box((x, -4.14, -2.073), (0.246, 2.24, 0.046), DARK,
            0.012, detail=0.62, age=0.54)
        for y in (-3.145, -3.72, -4.35, -5.115):
            box((x, y, -2.186), (0.202, 0.022, 0.191), GREEN2,
                0.012, axis=Y, detail=0.42)
        for y in (-3.30, -4.14, -4.98):
            box((x, y, -2.054), (0.214, 0.213, 0.039), STEEL,
                0.014, detail=0.72, age=0.58)
            cyl((x, y, -2.028), Z, 0.077, 0.046, RUBBER, 14, 0.63)
            box((x, y, -1.998), (0.202, 0.168, 0.041), GREEN2,
                0.02, detail=0.72)
            for sy in (-1, 1):
                nut((x + side * 0.070, y + sy * 0.055, -1.972),
                    Z, 0.016, 0.021, BOLT, 0.81, 0.49)

    for y in (-3.065, -4.14, -5.215):
        box((0, y, -2.232), (0.803, 0.084, 0.132), DARK,
            0.014, axis=X, detail=0.28)
    for i in range(4):
        y = -3.318 - 0.548 * i
        box((0, y, -2.146), (0.588, 0.541, 0.028), DECK,
            0.008, detail=0.48, age=0.57)
    # Removable narrow tread plates on the exposed bed ledges.
    for side in (-1, 1):
        for y in (-3.713, -4.556):
            box((side * 0.482, y, -2.042), (0.075, 0.594, 0.019),
                DECK, 0.005, detail=0.94, age=0.72)
            for dy in (-0.258, 0.258):
                nut((side * 0.49, y + dy, -2.0285), Z,
                    0.009, 0.008, STEEL, 0.94)


def build_crankcase():
    global detail_default, oil_default
    detail_default = 1.0
    oil_default = 0.33

    box((0, -4.14, -1.984), (0.744, 1.965, 0.219),
        DARK, 0.065, end_bevel=0.032, detail=0.65, oil=0.78)
    box((0, -4.14, -1.914), (0.872, 2.036, 0.073),
        GREEN2, 0.033, detail=0.84, oil=0.69)
    box((0, -4.14, -1.569), (0.883, 2.055, 0.658),
        GREEN, 0.047, end_bevel=0.025, oil=0.38)
    box((0, -4.14, -1.256), (0.911, 2.07, 0.142),
        GREEN2, 0.036, end_bevel=0.014, oil=0.24)
    box((0, -4.14, -1.336), (0.924, 2.046, 0.053),
        GREEN, 0.022, age=0.59, oil=0.46)
    box((0, -4.14, -1.883), (0.919, 2.039, 0.049),
        GREEN2, 0.02, age=0.54, oil=0.69)

    for side in (-1, 1):
        a = X * side
        ribs = [-3.166, -3.486, -3.809, -4.135, -4.46, -4.785, -5.107]
        for y in ribs:
            box((side * 0.455, y, -1.610), (0.053, 0.033, 0.527),
                GREEN2, 0.011, axis=X, age=0.49, oil=0.49)

        for i, y in enumerate(door_positions):
            paint = GREEN if (i + (side > 0)) % 4 else GREEN2
            box((side * 0.462, y, -1.619), (0.047, 0.283, 0.508),
                GASKET, 0.050, axis=X, oil=0.65, age=0.27)
            box((side * 0.478, y, -1.617), (0.049, 0.273, 0.495),
                paint, 0.047, axis=X, end_bevel=0.008,
                oil=0.42, age=0.25)
            box((side * 0.506, y, -1.594), (0.024, 0.213, 0.352),
                paint, 0.037, axis=X, end_bevel=0.007,
                oil=0.38, age=0.30)
            for sy in (-1, 1):
                for sz in (-1, 1):
                    nut((side * 0.510, y + sy * 0.103, -1.616 + sz * 0.197),
                        a, 0.0142, 0.018, BOLT, 1.0,
                        0.64 if sz < 0 else 0.34, turn=i * 0.19)

            # Cast vertical ports and brass compression fittings.
            cyl((side * 0.477, y, -1.107), Z, 0.0435, 0.304,
                GREEN2, 12, 1.0, 0.42, 0.32)
            flange((side * 0.477, y, -1.238), Z, 0.053,
                   0.029, GREEN, 12, 1.0)
            nut((side * 0.477, y, -0.959), Z, 0.036,
                0.031, BRASS, 1.0, 0.23, turn=0.2 * i)
            pipe([(side * 0.477, y, -0.954),
                  (side * 0.477, y, -0.922),
                  (side * 0.265, y, -0.922),
                  (side * 0.263, y, -0.985)],
                 0.013, STEEL if side > 0 else COPPER,
                 0.021, 8, 1.0, 0.58, 0.25, 2)

        for z in (-1.90, -1.36):
            cyl((side * 0.56, -4.17, z), Y, 0.0355, 1.97,
                PIPE if z > -1.5 else GREEN2, 12, 1.0, 0.38,
                0.31 if z > -1.5 else 0.68)
            for y in rail_clips:
                cyl((side * 0.56, y, z), Y, 0.053,
                    0.038, STEEL, 12, 1.0, 0.67, 0.50)
                box((side * 0.514, y, z), (0.102, 0.033, 0.046),
                    GREEN2, 0.006, axis=Y, age=0.58, oil=0.53)
            for y in (-3.202, -5.138):
                nut((side * 0.56, y, z), Y, 0.040, 0.025,
                    BRASS, 1.0, 0.47, turn=0.26)


def build_heads():
    global detail_default, oil_default
    detail_default = 1.0
    oil_default = 0.19

    for i, y in enumerate(head_positions):
        col = GREEN if i % 3 else GREEN2
        box((0, y, -1.142), (0.733, 0.274, 0.310),
            col, 0.021, end_bevel=0.011, age=0.28)
        box((0, y, -1.274), (0.747, 0.279, 0.038),
            GASKET, 0.019, age=0.40, oil=0.62)
        box((0, y, -1.005), (0.701, 0.263, 0.046),
            LIGHT, 0.018, age=0.43)
        for s in (-1, 1):
            nut((s * 0.302, y + 0.084, -0.973), Z,
                0.022, 0.026, BOLT, 1.0, 0.26, turn=0.37 * i)

        # Exhaust elbows from each of the six independent heads.
        pipe([(0.322, y, -1.224), (0.391, y, -1.224),
              (0.407, y, -1.122)], 0.066, HOT, 0.040, 11,
             0.93, 0.43, 0.21, 2)
        cyl((0.379, y, -1.282), Z, 0.078, 0.183, GREEN2,
            12, 0.95, 0.37, 0.41)

        # Fuel injector and pushrod casing on the service side.
        profile((-0.364, y, -1.214), Z,
                [(-0.248, 0.050), (-0.209, 0.062), (0.119, 0.062),
                 (0.155, 0.048), (0.211, 0.044)],
                [GREEN2, GREEN, GREEN, STEEL], 11, 1.0, 0.35, 0.42)
        nut((-0.364, y, -0.996), Z, 0.042, 0.034,
            BRASS, 1.0, 0.28, turn=0.16 * i)

    # Three double-cylinder rocker covers, each with its own gasket and fins.
    for i, y in enumerate(cover_positions):
        col = LIGHT if i != 1 else GREEN
        box((0, y, -1.002), (0.463, 0.735, 0.032), GASKET,
            0.034, age=0.27, oil=0.70)
        box((0, y, -0.934), (0.445, 0.726, 0.145), col,
            0.047, end_bevel=0.023, corners=2,
            age=0.38, oil=0.23)
        box((0, y, -0.862), (0.386, 0.665, 0.024), col,
            0.026, age=0.55)
        for j in range(10):
            yy = y + (j - 4.5) * 0.061
            box((0, yy, -0.843), (0.377, 0.017, 0.021),
                col, 0.0, age=0.78, oil=0.20)
        for s in (-1, 1):
            for sy in (-1, 1):
                nut((s * 0.198, y + sy * 0.283, -0.944),
                    Z, 0.0145, 0.024, BOLT, 1.0, 0.33,
                    turn=0.23 + i * 0.16)

    # Filler neck, attached cap and grip.
    cyl((-0.075, -4.987, -0.839), Z, 0.054, 0.053,
        GREEN2, 15, 1.0, 0.60, 0.58)
    cyl((-0.075, -4.987, -0.804), Z, 0.063, 0.024,
        BRASS, 16, 1.0, 0.78, 0.53)
    box((-0.075, -4.987, -0.786), (0.087, 0.022, 0.023),
        BRASS, 0.005, age=0.81, oil=0.56)

    # Fuel metering pump with six delivery unions.
    box((-0.544, -4.49, -1.551), (0.108, 0.681, 0.192),
        GREEN2, 0.027, axis=X, end_bevel=0.012, oil=0.63)
    box((-0.596, -4.49, -1.551), (0.024, 0.582, 0.137),
        GREEN, 0.018, axis=X, age=0.42, oil=0.60)
    for y in (-4.234, -4.746):
        for z in (-1.509, -1.593):
            nut((-0.613, y, z), -X, 0.012, 0.016, BOLT,
                1.0, 0.73, turn=0.19)

    for i, y in enumerate(head_positions):
        feed = -4.219 - i * 0.1082
        x = -0.548 - (i % 3) * 0.011
        z = -1.231 + i * 0.022
        nut((x, feed, -1.438), Z, 0.022, 0.045, BRASS,
            1.0, 0.51, turn=0.11 * i)
        pipe([(x, feed, -1.432),
              (x, feed, z),
              (x, y, z),
              (-0.407, y, -1.067),
              (-0.365, y, -0.979)],
             0.0095, COPPER if i in (0, 4) else STEEL, 0.030,
             8, 1.0, 0.66, 0.37, 2)


def build_filters_and_coolers():
    global detail_default, oil_default
    detail_default = 1.0
    oil_default = 0.34

    for s in (-1, 1):
        for i, y in enumerate((-3.32, -3.57)):
            x = s * 0.551
            box((s * 0.500, y, -1.604), (0.126, 0.112, 0.082),
                GREEN2, 0.012, axis=X, oil=0.43)
            profile((x, y, -1.736), Z,
                    [(-0.186, 0.055), (-0.172, 0.072),
                     (-0.141, 0.077), (0.095, 0.077),
                     (0.108, 0.081), (0.126, 0.081)],
                    [STEEL, IVORY, IVORY if s < 0 else GREY,
                     STEEL, STEEL], 16, 1.0, 0.42, 0.46)
            cyl((x, y, -1.596), Z, 0.085, 0.052,
                GREEN2, 15, 1.0, 0.49, 0.49)
            nut((x, y, -1.557), Z, 0.023, 0.031,
                BRASS, 1.0, 0.36, turn=0.31 * i)
            nut((x, y, -1.925), Z, 0.018, 0.021,
                BRASS, 0.91, 0.82)
        pipe([(s * 0.551, -3.32, -1.564),
              (s * 0.551, -3.32, -1.503),
              (s * 0.551, -3.57, -1.503),
              (s * 0.551, -3.57, -1.565)],
             0.014, COPPER, 0.033, 8, 1.0, 0.58, 0.37, 2)
        pipe([(s * 0.552, -3.32, -1.603),
              (s * 0.552, -3.231, -1.603),
              (s * 0.552, -3.231, -1.36)],
             0.020, GREEN2, 0.039, 9, 0.97, 0.47, 0.44)

    # Long shell-and-tube freshwater heat exchanger.
    profile((0.23, -4.17, -0.800), Y,
            [(-0.941, 0.052), (-0.917, 0.071), (-0.863, 0.071),
             (-0.839, 0.066), (0.838, 0.066), (0.861, 0.071),
             (0.917, 0.071), (0.941, 0.052)],
            [BRASS, BRASS, STEEL, GREEN2, STEEL, BRASS, BRASS],
            19, 1.0, 0.41, 0.25)
    for y in (-3.40, -4.22, -5.02):
        cyl((0.23, y, -0.8), Y, 0.076, 0.075, STEEL,
            16, 1.0, 0.62, 0.29)
        box((0.231, y, -0.879), (0.096, 0.054, 0.088),
            GREEN2, 0.009, axis=Y, age=0.56)
    for y, s in ((-5.11, -1), (-3.23, 1)):
        nut((0.23, y, -0.8), Y, 0.042, 0.035,
            BRASS, 0.98, 0.29, turn=0.17)
        pipe([(0.23, y, -0.8),
              (0.23, y + s * 0.049, -0.8),
              (0.325, y + s * 0.049, -0.8),
              (0.325, y + s * 0.049, -1.016)],
             0.027, PIPE, 0.033, 9, 0.95, 0.42, 0.25, 2)

    # Horizontal engine oil cooler, below the fuel-pump rail.
    profile((-0.485, -4.291, -1.831), Y,
            [(-0.473, 0.043), (-0.448, 0.057), (-0.402, 0.057),
             (-0.383, 0.051), (0.384, 0.051), (0.402, 0.057),
             (0.447, 0.057), (0.473, 0.043)],
            [BRASS, GREEN2, STEEL, GREEN2, STEEL, GREEN2, BRASS],
            13, 0.87, 0.48, 0.73)
    for y in (-4.55, -4.06):
        cyl((-0.485, y, -1.831), Y, 0.059, 0.032,
            STEEL, 12, 0.86, 0.65, 0.66)


def build_exhaust():
    global detail_default, oil_default
    detail_default = 0.83
    oil_default = 0.14

    # Hot rail, lagging and retaining straps.
    profile((0.410, -4.165, -1.112), Y,
            [(-0.894, 0.064), (-0.871, 0.091),
             (-0.844, 0.097), (0.804, 0.097),
             (0.831, 0.090), (0.855, 0.065)],
            [HOT, LAG, LAG, LAG, HOT], 18, 0.93, 0.27, 0.16)
    for y in (-4.976, -4.646, -4.322, -3.993, -3.666, -3.382):
        cyl((0.410, y, -1.112), Y, 0.100, 0.024,
            STEEL, 15, 0.91, 0.68, 0.16)
    pipe([(0.410, -3.40, -1.117),
          (0.410, -3.40, -0.859),
          (0.410, -3.45, -0.765)],
         0.081, HOT, 0.074, 14, 0.91, 0.43, 0.19, 3)
    flange((0.410, -3.40, -0.949), Z, 0.103, 0.034,
           HOT, 16, 0.90, 5, 0.012, 0.18)

    # Exhaust-driven radial turbocharger.
    y, z = -3.45, -0.689
    profile((0.24, y, z), X,
            [(-0.334, 0.086), (-0.311, 0.108), (-0.254, 0.109),
             (-0.220, 0.131), (-0.092, 0.134), (-0.064, 0.085),
             (0.041, 0.079), (0.073, 0.122), (0.215, 0.125),
             (0.251, 0.091), (0.284, 0.086)],
            [STEEL, STEEL, STEEL, GREY, STEEL, IRON, HOT,
             HOT, HOT, HOT], 22, 0.88, 0.46, 0.23)
    volute((0.073, y, z), X, 0.128, 0.032, 0.066,
           GREY, 0.40, 0.91)
    volute((0.406, y, z), X, 0.122, 0.031, 0.064,
           HOT, -1.03, 0.90)
    annulus((-0.084, y, z), X, 0.112, 0.079, 0.033,
            STEEL, 21, 0.90)
    cyl((-0.080, y, z), X, 0.080, 0.009,
        IRON, 18, 0.86, 0.17, 0.30)
    cyl((-0.088, y, z), X, 0.024, 0.016,
        STEEL, 12, 0.88, 0.59)
    for i in range(7):
        ang = TAU * i / 7
        v = Y * cos(ang) + Z * sin(ang)
        w = Y * cos(ang + 0.25) + Z * sin(ang + 0.25)
        center = V((-0.090, y, z))
        beam(center + v * 0.021, center + w * 0.077,
             0.009, 0.011, IRON, 0.84, 0.56, up=X)

    cyl((0.238, y, z), X, 0.090, 0.039,
        BRASS, 15, 0.84, 0.61, 0.26)
    pipe([(0.234, -3.480, -0.741),
          (0.234, -3.589, -0.741),
          (0.291, -3.589, -0.944)],
         0.012, COPPER, 0.032, 8, 0.85, 0.64, 0.30, 2)

    # Insulated cross-ship run and deck penetration.
    flange((0.530, y, z), X, 0.119, 0.042, HOT,
           18, 0.89, 6, 0.012)
    pipe([(0.522, y, z),
          (1.092, y, z),
          (1.465, y, -0.568),
          (2.239, y, -0.568),
          (2.239, y, -0.372)],
         0.105, LAGX, 0.155, 17, 0.79, 0.28, 0.10, 4)
    for x, zz in ((0.642, z), (0.962, z), (1.571, -0.568),
                  (1.917, -0.568), (2.073, -0.568)):
        cyl((x, y, zz), X, 0.1095, 0.027, STEEL,
            15, 0.77, 0.64, 0.11)
    cyl((2.239, y, -0.396), Z, 0.114, 0.046,
        HOT, 17, 0.55, 0.57, 0.19)


def build_front_guard():
    global detail_default, oil_default
    detail_default = 1.0
    oil_default = 0.33

    center = V((0, -5.18, -1.67))
    profile(center, Y,
            [(-0.065, 0.387), (-0.048, 0.423), (0.026, 0.423),
             (0.061, 0.398), (0.081, 0.366)],
            [IRON, GREEN2, GREEN2, GREEN], 32, 1.0, 0.46, 0.37)
    cyl((0, -5.241, -1.67), Y, 0.387, 0.017,
        IRON, 30, 1.0, 0.38, 0.54)
    annulus((0, -5.249, -1.67), Y, 0.349, 0.286, 0.020,
            STEEL, 29, 1.0, 0.64, 0.49)
    cyl((0, -5.249, -1.67), Y, 0.123, 0.024,
        GREEN2, 19, 1.0, 0.55, 0.49)
    cyl((0, -5.259, -1.67), Y, 0.066, 0.012,
        STEEL, 15, 1.0, 0.64, 0.56)
    bolt_circle((0, -5.260, -1.67), -Y, 0.093, 6,
                0.012, 0.011, BOLT, 1.0, 0.10, 0.46)

    for i in range(8):
        a = TAU * i / 8 + 0.18
        radial = X * cos(a) + Z * sin(a)
        p = V((0, -5.247, -1.67))
        beam(p + radial * 0.113, p + radial * 0.310,
             0.017, 0.047, GREEN2, 1.0, 0.58, 0.47, Y)

    # Thick rolled guard ring and a real two-layer welded grille.
    annulus((0, -5.251, -1.67), Y, 0.450, 0.418,
            0.043, OCHRE, 36, 1.0, 0.78, 0.41)
    offsets = [0.0, 0.064, 0.128, 0.192, 0.256, 0.320, 0.381]
    for off in offsets:
        for s in ((1,) if off == 0 else (-1, 1)):
            d = off * s
            length = 2 * sqrt(0.429 ** 2 - d ** 2)
            box((0, -5.266, -1.67 + d), (length, 0.012, 0.0105),
                OCHRE, age=0.75, oil=0.36)
            box((d, -5.274, -1.67), (0.0105, 0.011, length),
                OCHRE, age=0.78, oil=0.40)
    bolt_circle((0, -5.276, -1.67), -Y, 0.435, 10,
                0.014, 0.012, BOLT, 1.0, PI / 10, 0.39)


def build_drive():
    global detail_default, oil_default
    detail_default = 0.65
    oil_default = 0.52

    # Bellhousing and drop-centre reduction case.
    profile((0, -3.109, -1.637), Y,
            [(-0.102, 0.353), (-0.035, 0.371), (0.001, 0.371),
             (0.061, 0.302), (0.119, 0.281), (0.143, 0.254)],
            [GREEN2, BLUE, BLUE, BLUE, BLUE], 25, 0.77, 0.48, 0.56)
    profile((0, -2.978, -1.75), Y,
            [(-0.090, 0.249), (-0.063, 0.270), (0.037, 0.270),
             (0.086, 0.220), (0.116, 0.188)],
            [BLUE, BLUE, BLUE, BLUE], 23, 0.77, 0.52, 0.63)
    flange((0, -2.860, -1.75), Y, 0.191, 0.032,
           BLUE, 22, 0.78, 8, 0.016, 0.59)
    for s in (-1, 1):
        box((s * 0.225, -3.034, -1.966), (0.133, 0.203, 0.128),
            BLUE, 0.027, axis=Y, detail=0.66, oil=0.62)
        for z in (-1.816, -1.702, -1.585):
            beam((s * 0.115, -2.91, z),
                 (s * 0.267, -3.065, z + 0.029),
                 0.030, 0.028, BLUE, 0.65, 0.55, 0.52, Z)

    # Flexible element between separately machined steel hubs.
    cyl((0, -2.530, -1.75), Y, 0.077, 1.058, STEEL,
        18, 0.69, 0.52, 0.45)
    profile((0, -2.74, -1.75), Y,
            [(-0.103, 0.098), (-0.083, 0.143), (-0.053, 0.143),
             (-0.044, 0.124), (0.048, 0.124),
             (0.058, 0.143), (0.087, 0.143), (0.111, 0.092)],
            [STEEL, STEEL, IRON, RUBBER, IRON, STEEL, STEEL],
            20, 0.79, 0.59, 0.50)
    bolt_circle((0, -2.647, -1.75), Y, 0.113, 8, 0.014,
                0.018, BOLT, 0.79, 0.16, 0.56)
    flange((0, -2.047, -1.75), Y, 0.102, 0.084,
           STEEL, 17, 0.53, 0, oil=0.54)

    # Removable protective bars around the exposed shaft.
    for y in (-2.601, -2.139):
        annulus((0, y, -1.75), Y, 0.119, 0.096,
                0.027, OCHRE, 18, 0.70, 0.72, 0.49)
    for i in range(7):
        t = TAU * i / 7
        x, z = 0.108 * cos(t), -1.75 + 0.108 * sin(t)
        box((x, -2.369, z), (0.013, 0.466, 0.013),
            OCHRE, detail=0.70, age=0.78, oil=0.48)


# ---------------------------------------------------------------------------
# Auxiliary equipment
# ---------------------------------------------------------------------------

def build_day_tank():
    global detail_default, oil_default
    detail_default = 1.0
    oil_default = 0.13

    # Welded day tank on the port-side shell, with removable top plate.
    box((2.126, -4.87, -1.245), (0.423, 1.017, 1.102),
        GREY, 0.032, axis=X, end_bevel=0.012, corners=2, age=0.29)
    box((2.121, -4.87, -0.697), (0.438, 1.030, 0.044),
        GREY, 0.021, age=0.57)
    box((2.124, -4.87, -1.783), (0.432, 1.029, 0.044),
        GREEN2, 0.018, age=0.68, oil=0.37)

    for y in (-5.288, -4.452):
        box((2.115, y, -1.244), (0.442, 0.042, 1.091),
            GREEN2, 0.012, axis=Y, age=0.65, oil=0.21)
        for z in (-0.786, -1.70):
            nut((1.888, y, z), -X, 0.017, 0.022, BOLT,
                1.0, 0.28, turn=0.29)

    # Unmarked area on the inward face remains flat for the ship decals.
    box((1.909, -4.876, -1.257), (0.020, 0.537, 0.512),
        GREY, 0.021, axis=X, age=0.24, oil=0.10)

    # Protected amber oil sight tube with shutoff unions.
    sight_y = -5.159
    cyl((1.881, sight_y, -1.236), Z, 0.0155, 0.722,
        GLASS, 12, 1.0, 0.15, 0.09)
    for dy in (-0.032, 0.032):
        cyl((1.880, sight_y + dy, -1.236), Z, 0.0067, 0.751,
            BRASS, 8, 1.0, 0.72, 0.21)
    for z in (-1.612, -0.861):
        cyl((1.912, sight_y, z), X, 0.0315, 0.082,
            BRASS, 12, 1.0, 0.68, 0.36)
        nut((1.875, sight_y, z), -X, 0.035, 0.026,
            BRASS, 1.0, 0.36, turn=0.27)
        cyl((1.881, sight_y, z), Z, 0.023, 0.058,
            BRASS, 12, 1.0, 0.67, 0.33)
    box((1.883, -4.87, -1.239), (0.040, 0.113, 0.039),
        BRASS, 0.008, axis=X, age=0.79, oil=0.28)

    cyl((2.132, -4.687, -0.676), Z, 0.086, 0.034,
        GREEN2, 16, 0.73, 0.51, 0.21)
    nut((2.132, -4.687, -0.655), Z, 0.051, 0.022,
        BRASS, 0.74, 0.32, turn=0.20)

    for y in (-5.286, -4.454):
        box((2.146, y, -1.793), (0.386, 0.075, 0.044),
            DARK, 0.009, detail=0.68, age=0.57, oil=0.39)

    # Fuel take-off and return stay close to the tank.
    pipe([(2.126, -4.399, -1.726),
          (2.126, -4.359, -1.726),
          (1.957, -4.359, -1.726),
          (1.957, -4.359, -0.821),
          (2.085, -4.359, -0.821),
          (2.085, -4.399, -0.821)],
         0.014, COPPER, 0.029, 8, 0.87, 0.62, 0.31, 2)


def build_electrics():
    global detail_default, oil_default
    detail_default = 1.0
    oil_default = 0.07

    # Switchboard cabinet, flange and sealed cover.
    box((-2.049, -5.65, -1.211), (0.201, 1.316, 1.139),
        GREEN2, 0.028, axis=X, end_bevel=0.009, age=0.38)
    box((-1.950, -5.65, -1.211), (0.028, 1.270, 1.083),
        GASKET, 0.024, axis=X, age=0.19)
    box((-1.927, -5.65, -1.210), (0.043, 1.241, 1.051),
        GREY, 0.023, axis=X, end_bevel=0.007, age=0.43)
    for y in (-6.218, -5.082):
        for z in (-1.686, -0.742):
            nut((-1.899, y, z), X, 0.013, 0.015,
                BOLT, 1.0, 0.14, turn=0.164)

    # Thick instrument bezels surround blank flat decal landing areas.
    for i, y in enumerate(switch_positions):
        annulus((-1.896, y, -0.908), X, 0.083, 0.067,
                0.023, IRON, 17, 1.0, 0.58, 0.10)
        box((-1.896, y, -1.088), (0.049, 0.113, 0.045),
            BLACK, 0.007, axis=X, age=0.43)
        box((-1.887, y, -1.228), (0.076, 0.134, 0.183),
            BLACK, 0.012, axis=X, end_bevel=0.005, age=0.39)
        box((-1.852, y, -1.236), (0.041, 0.072, 0.090),
            GREEN2 if i != 4 else RED, 0.008, axis=X, age=0.69)
        cyl((-1.846, y, -1.184), Y, 0.015, 0.082,
            STEEL, 8, 0.98, 0.74)

    for y in (-6.175, -5.127):
        box((-1.901, y, -1.476), (0.037, 0.051, 0.322),
            GREEN2, 0.008, axis=X, age=0.49)

    # Two shallow battery trays recessed into the lower cabinet.
    box((-1.892, -5.61, -1.613), (0.052, 1.123, 0.045),
        DARK, 0.009, age=0.63, oil=0.17)
    box((-1.895, -5.61, -1.479), (0.035, 1.115, 0.273),
        GREEN2, 0.016, axis=X, age=0.42)
    for j, y in enumerate((-5.869, -5.351)):
        box((-1.883, y, -1.483), (0.083, 0.481, 0.225),
            BLACK, 0.016, axis=X, age=0.33)
        box((-1.878, y, -1.367), (0.093, 0.490, 0.037),
            RUBBER, 0.009, age=0.52)
        for sy in (-1, 1):
            yy = y + sy * 0.179
            cyl((-1.869, yy, -1.347), Z, 0.023, 0.031,
                STEEL, 10, 0.93, 0.68)
            nut((-1.869, yy, -1.327), Z, 0.017, 0.016,
                BRASS, 0.96, 0.13, turn=0.27)
        box((-1.839, y, -1.485), (0.017, 0.030, 0.242),
            STEEL, 0.003, age=0.64)
    pipe([(-1.869, -5.690, -1.330),
          (-1.869, -5.690, -1.302),
          (-1.869, -5.530, -1.302),
          (-1.869, -5.530, -1.330)],
         0.0125, COPPER, 0.016, 8, 0.94, 0.59, 0.12, 2)

    # Conduit penetrations above the cabinet.
    for x in (-1.90, -1.99):
        cyl((x, -5.65, -0.430), Z, 0.030, 0.450,
            PIPE, 11, 0.57, 0.40)
        flange((x, -5.65, -0.633), Z, 0.043,
               0.046, STEEL, 11, 0.72)
    box((-1.891, -5.612, -0.766), (0.026, 0.717, 0.104),
        GREY, 0.009, axis=X, age=0.29)


def build_sea_chest():
    global detail_default, oil_default
    detail_default = 0.96
    oil_default = 0.22

    # Sea inlet trunk, circulation-pump casing and motor.
    pipe([(1.960, -3.648, -2.265),
          (1.960, -3.648, -0.407),
          (1.960, -3.528, -0.339),
          (1.960, -2.258, -0.339)],
         0.076, PIPE, 0.110, 15, 0.88, 0.43, 0.25, 4)
    pipe([(1.960, -3.648, -1.918),
          (1.960, -3.466, -1.918),
          (1.960, -2.887, -1.918)],
         0.078, GREEN2, 0.10, 15, 0.89, 0.48, 0.46, 3)
    for z in (-2.192, -1.678, -1.472, -1.106, -0.626):
        flange((1.960, -3.648, z), Z, 0.096,
               0.036, STEEL, 15, 0.92, 0, oil=0.35)
    for y in (-3.36, -2.944):
        flange((1.96, y, -1.918), Y, 0.103,
               0.039, GREEN, 15, 0.85, 0, oil=0.49)

    # Gate valve, bonnet, packing gland and polished stem.
    profile((1.948, -3.65, -1.29), X,
            [(-0.146, 0.045), (-0.119, 0.075), (-0.084, 0.085),
             (-0.052, 0.108), (0.034, 0.108), (0.078, 0.069)],
            [BRASS, GREEN2, GREEN2, GREEN2, GREEN2],
            16, 1.0, 0.45, 0.34)
    cyl((1.806, -3.65, -1.29), X, 0.0225, 0.119,
        BRASS, 11, 1.0, 0.79, 0.25)
    nut((1.809, -3.65, -1.29), X, 0.043, 0.031,
        BRASS, 1.0, 0.30, turn=0.27)
    handwheel((1.75, -3.65, -1.29), -X, 0.190,
              RED, 1.0, 5)

    # Centrifugal pump and its attached short electric motor.
    profile((1.96, -2.67, -1.92), Y,
            [(-0.265, 0.097), (-0.236, 0.156), (-0.203, 0.195),
             (-0.079, 0.195), (-0.043, 0.150), (-0.012, 0.113),
             (0.018, 0.157), (0.188, 0.157), (0.227, 0.144),
             (0.263, 0.099)],
            [GREEN2, GREEN, GREEN, GREEN, STEEL, BLUE, BLUE, BLUE, BLUE],
            21, 0.91, 0.47, 0.53)
    volute((1.96, -2.817, -1.92), Y, 0.139,
           0.035, 0.065, GREEN2, -0.43, 0.89)
    flange((1.96, -2.872, -1.92), -Y, 0.166,
           0.027, GREEN, 19, 0.92, 6, 0.014, 0.45)

    for i in range(10):
        a = TAU * i / 10
        radial = X * cos(a) + Z * sin(a)
        p = V((1.96, -2.651, -1.92)) + radial * 0.158
        beam(p, p + Y * 0.158, 0.015, 0.026, BLUE,
             0.82, 0.62, 0.42, radial)

    box((1.96, -2.667, -2.115), (0.415, 0.515, 0.043),
        GREEN2, 0.018, detail=0.72, age=0.65, oil=0.66)
    box((1.96, -2.675, -2.149), (0.419, 0.529, 0.028),
        DECK, 0.009, detail=0.83, age=0.65, oil=0.51)
    for s in (-1, 1):
        box((1.96 + s * 0.129, -2.635, -2.072),
            (0.051, 0.353, 0.072), BLUE, 0.008, detail=0.79,
            age=0.52, oil=0.56)

    pipe([(1.960, -2.794, -1.813),
          (1.960, -2.794, -1.628),
          (1.960, -2.285, -1.628),
          (1.960, -2.285, -0.339)],
         0.063, PIPE, 0.108, 13, 0.76, 0.43, 0.33, 3)
    for z in (-1.473, -0.783):
        flange((1.96, -2.285, z), Z, 0.082,
               0.038, STEEL, 13, 0.74, 0, oil=0.33)
    for y in (-3.274, -2.521):
        cyl((1.96, y, -0.339), Y, 0.085, 0.045,
            STEEL, 13, 0.53, 0.64)


def build_riser_manifolds():
    global detail_default, oil_default
    detail_default = 0.94
    oil_default = 0.21

    for side in (-1, 1):
        x1, x2 = side * 0.47, side * 0.59
        cyl((x1, -6.46, -1.32), Z, 0.035, 1.86,
            PIPE, 12, 0.92, 0.42, 0.24)
        cyl((x2, -6.09, -1.32), Z, 0.030, 1.86,
            GREEN2, 12, 0.92, 0.43, 0.28)

        for x, y, r in ((x1, -6.46, 0.035), (x2, -6.09, 0.030)):
            for z in (-2.174, -1.776, -1.066, -0.476):
                cyl((x, y, z), Z, r + 0.010, 0.033,
                    STEEL, 10, 0.86, 0.62, 0.31)

        for index, z in enumerate(valve_heights):
            x = side * 0.64
            # Short branches reach the two vertical service pipes.
            pipe([(x1, -6.46, z),
                  (x, -6.46, z),
                  (x, -6.178, z),
                  (x2, -6.09, z)],
                 0.035, GREEN2, 0.049, 11, 0.96,
                 0.44, 0.28, 2)
            profile((x, -6.33, z), Y,
                    [(-0.177, 0.036), (-0.139, 0.047),
                     (-0.110, 0.064), (-0.022, 0.067),
                     (0.045, 0.054), (0.129, 0.047),
                     (0.173, 0.036)],
                    [BRASS, GREEN, GREEN, GREEN, GREEN2, BRASS],
                    13, 1.0, 0.48, 0.32)
            for y in (-6.438, -6.238):
                cyl((x, y, z), Y, 0.071, 0.026,
                    STEEL, 12, 0.99, 0.64, 0.29)
            cyl((x, -6.506, z), Y, 0.017, 0.092,
                BRASS, 10, 1.0, 0.76, 0.24)
            nut((x, -6.492, z), -Y, 0.033, 0.028,
                BRASS, 1.0, 0.29, turn=0.11)
            handwheel((x, -6.540, z), -Y, 0.115,
                      RED if index == 0 else GREEN, 1.0, 4)

        # Upper branch ties into the ceiling supply group.
        pipe([(x2, -6.09, -0.407),
              (x2, -6.09, -0.383),
              (side * 0.661, -6.117, -0.383)],
             0.027, PIPE, 0.022, 9, 0.68, 0.44, 0.21, 2)

    # Flat service panel and fixed edge channels above the walkway.
    box((0, -6.48, -0.43), (0.820, 0.030, 0.210),
        GREY, 0.014, axis=Y, detail=0.65, age=0.47)
    for z in (-0.516, -0.344):
        box((0, -6.492, z), (0.826, 0.025, 0.025),
            GREEN2, detail=0.66, age=0.64)
    for s in (-1, 1):
        box((s * 0.434, -6.465, -0.442), (0.071, 0.034, 0.068),
            STEEL, 0.008, axis=Y, detail=0.71, age=0.66)
        nut((s * 0.388, -6.501, -0.430), -Y, 0.012,
            0.013, BOLT, 0.72)


# ---------------------------------------------------------------------------
# Overhead pipework, fixed supports and distant runs
# ---------------------------------------------------------------------------

def build_overhead():
    global detail_default, oil_default
    detail_default = 0.30
    oil_default = 0.08

    banks = [(0.53, -0.35), (0.66, -0.38), (0.78, -0.42)]
    distant_clips = [-7.02 - i for i in range(7)]

    for s in (-1, 1):
        for j, (xx, z) in enumerate(banks):
            x = s * xx
            col = (PIPE, GREY, GREEN2)[j]
            cyl((x, -4.20, z), Y, 0.035, 4.07,
                col, 12, 0.39, 0.32, 0.12)
            for y in overhead_clips:
                cyl((x, y, z), Y, 0.045, 0.050,
                    STEEL, 10, 0.43, 0.70, 0.15)

        for k, xx in enumerate((0.69, 0.80)):
            x = s * xx
            cyl((x, -10.25, -0.32), Y, 0.030, 7.31,
                PIPE if k == 0 else GREY, 10, 0.20, 0.38, 0.10)
            for y in distant_clips:
                cyl((x, y, -0.32), Y, 0.040, 0.040,
                    STEEL, 9, 0.22, 0.68, 0.12)

            # Offsets around the forward manifold, maintaining clear headroom.
            near_x, near_z = banks[k + 1]
            pipe([(s * near_x, -6.220, near_z),
                  (s * near_x, -6.347, near_z),
                  (x, -6.491, -0.320),
                  (x, -6.612, -0.320)],
                 0.030, PIPE, 0.064, 10, 0.36,
                 0.41, 0.12, 2)

        pipe([(s * 0.530, -6.218, -0.350),
              (s * 0.530, -6.343, -0.350),
              (s * 0.470, -6.460, -0.350),
              (s * 0.470, -6.460, -0.412)],
             0.031, PIPE, 0.046, 10, 0.40, 0.42, 0.14, 2)

        # Ceiling-mounted shoes, diagonal hangers and pipe straps.
        for y in overhead_clips:
            beam((s * 0.486, y, -0.316),
                 (s * 0.823, y, -0.394),
                 0.034, 0.024, IRON, 0.35, 0.64, 0.13, Y)
            beam((s * 0.814, y, -0.398),
                 (s * 0.814, y, -0.271),
                 0.030, 0.024, STEEL, 0.29, 0.58, 0.11, Y)

    # Shallow overhead service housings, left blank underneath.
    for y in (-2.51, -4.07, -5.96):
        box((0, y, -0.280), (0.560, 0.180, 0.090),
            GREY, 0.018, axis=Y, detail=0.40, age=0.42)
        box((0, y, -0.335), (0.502, 0.131, 0.029),
            IVORY, 0.011, detail=0.49, age=0.30)
        for s in (-1, 1):
            box((s * 0.246, y, -0.324), (0.023, 0.142, 0.025),
                STEEL, detail=0.43, age=0.62)

    # Bracket positions retained from the original vessel installation.
    bracket_locations = {
        1: [-7.05, -7.85, -8.65, -9.45, -10.25, -11.05],
        -1: [-6.91, -7.68, -9.75, -10.55, -11.35, -12.15],
    }
    for s, ys in bracket_locations.items():
        x = s * 1.05
        for i, y in enumerate(ys):
            box((x, y, -0.640), (0.016, 0.439, 0.177),
                GREY, 0.021, axis=X, detail=0.24, age=0.53)
            box((s * 1.043, y, -0.570), (0.029, 0.411, 0.023),
                STEEL, detail=0.24, age=0.63)
            beam((s * 1.044, y, -0.567),
                 (s * 0.808, y, -0.338),
                 0.022, 0.026, GREEN2, 0.22, 0.59, 0.10, Y)
            beam((s * 0.674, y, -0.341),
                 (s * 0.829, y, -0.341),
                 0.026, 0.022, STEEL, 0.21, 0.61, 0.10, Y)
            for dy in (-0.174, 0.174):
                nut((s * 1.038, y + dy, -0.652), -X * s,
                    0.011, 0.012, BOLT, 0.24, 0.13,
                    turn=i * 0.21)

    box((-0.92, -8.67, -0.760), (0.019, 0.714, 0.149),
        GREEN2, 0.017, axis=X, detail=0.23, age=0.48)
    for y in (-8.954, -8.386):
        beam((-0.920, y, -0.696), (-0.798, y, -0.331),
             0.026, 0.024, STEEL, 0.22, 0.57, 0.12, Y)


# ---------------------------------------------------------------------------
# Adaptive tessellation and final single-mesh assembly
# ---------------------------------------------------------------------------

def generate(q):
    global quality
    quality = q
    random.seed(1986)
    reset_geometry()

    build_beds()
    build_crankcase()
    build_heads()
    build_filters_and_coolers()
    build_exhaust()
    build_front_guard()
    build_drive()
    build_day_tank()
    build_electrics()
    build_sea_chest()
    build_riser_manifolds()
    build_overhead()

    return triangles


LIMIT = 30000
TARGET = 29960

# The actual polygon count is measured after every construction pass.
# No unapplied modifiers or curve tessellation remain at completion.
low = 0.10
high = 1.65
minimum_count = generate(low)

if minimum_count > LIMIT:
    raise RuntimeError("The minimum closed-solid machinery mesh exceeds the triangle budget.")

best_quality = low
best_count = minimum_count

for iteration in range(13):
    mid = (low + high) * 0.5
    count = generate(mid)
    if count <= TARGET:
        if count > best_count:
            best_quality = mid
            best_count = count
        low = mid
    else:
        high = mid

generate(best_quality)

# Allocate remaining triangles to accessible fasteners on the castings.
# Each closed hexagonal head uses exactly twenty triangles.
def finishing_fasteners():
    global detail_default, oil_default
    detail_default = 1.0
    oil_default = 0.32

    candidates = []

    for s in (-1, 1):
        for y in (-3.188, -3.486, -3.809, -4.135, -4.460, -4.785, -5.108):
            candidates.append(((s * 0.466, y, -1.286), X * s,
                               0.013, 0.016, BOLT, 1.0, 0.41))
            candidates.append(((s * 0.466, y, -1.877), X * s,
                               0.013, 0.016, BOLT, 0.95, 0.67))

    for y in (-5.320, -5.120, -4.920, -4.720, -4.520, -4.420):
        for x in (1.956, 2.286):
            candidates.append(((x, y, -0.668), Z, 0.012, 0.015,
                               BOLT, 0.78, 0.19))

    for y in (-6.192, -5.971, -5.751, -5.531, -5.311, -5.091):
        for z in (-1.712, -0.709):
            candidates.append(((-1.899, y, z), X, 0.010, 0.013,
                               BOLT, 0.94, 0.10))

    for i, data in enumerate(candidates):
        if triangles + 20 > LIMIT:
            break
        c, a, r, length, mat, dt, oil = data
        nut(c, a, r, length, mat, dt, oil, 0.197 * i)


finishing_fasteners()

if triangles > LIMIT:
    raise RuntimeError("Triangle limit exceeded.")

mesh = bpy.data.meshes.new("HeronEngine")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

mesh.polygons.foreach_set("material_index", face_materials)
mesh.polygons.foreach_set("use_smooth", face_smooth)

# Sharp circular shoulders preserve planar flanges while barrels stay smooth.
edge_flags = []
for edge in mesh.edges:
    a, b = edge.vertices
    edge_flags.append((min(a, b), max(a, b)) in sharp_edges)

sharp_attribute = mesh.attributes.get("sharp_edge")
if sharp_attribute is None:
    sharp_attribute = mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
sharp_attribute.data.foreach_set("value", edge_flags)


def float_attribute(name, domain, values):
    attribute = mesh.attributes.new(name, "FLOAT", domain)
    attribute.data.foreach_set("value", values)


def vector_attribute(name, values):
    attribute = mesh.attributes.new(name, "FLOAT_VECTOR", "CORNER")
    attribute.data.foreach_set("vector", [v for xyz in values for v in xyz])


float_attribute("detail", "FACE", face_detail)
float_attribute("edge_age", "FACE", face_age)
float_attribute("oil_load", "FACE", face_oil)
vector_attribute("plate_coord", corner_coords)
vector_attribute("plate_limit", corner_limits)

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
engine["coordinate_system"] = "Vessel datum, metres, bow -Y, starboard -X"
engine["assembly"] = "Fixed six-cylinder marine diesel and engine-room services"
