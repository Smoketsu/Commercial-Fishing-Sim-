import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(18629)

# All dimensions are in metres, in the vessel's coordinate system.
# The adjacent hull, deck and rail beneath the isolated post are supplied
# by the ship. Their mounting faces are retained here.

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

# ---------------------------------------------------------------------
# Procedural coating system.
# All texture coordinates remain in metres in this object's local space.
# The point attribute edge_wear supplies an abrasion bias at formed edges.
# ---------------------------------------------------------------------

materials = []


def make_finish(name, kind, base, metal, rough):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)
    mat.metallic = metal
    mat.roughness = rough

    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links
    lane = {}

    def node(node_type, label="", col=0):
        n = nodes.new(node_type)
        if label:
            n.label = label
        row = lane.get(col, 0)
        lane[col] = row + 1
        n.location = (col * 245, 850 - row * 185)
        return n

    def plug(v, socket):
        if isinstance(v, (float, int)):
            socket.default_value = float(v)
        elif isinstance(v, (tuple, list)):
            if len(v) == 3 and socket.type == 'RGBA':
                socket.default_value = (*v, 1.0)
            else:
                socket.default_value = v
        else:
            links.new(v, socket)

    def op(operation, a, b=None, clamp=False, col=3):
        n = node("ShaderNodeMath", operation.lower(), col)
        n.operation = operation
        n.use_clamp = clamp
        plug(a, n.inputs[0])
        if b is not None:
            plug(b, n.inputs[1])
        return n.outputs[0]

    def add(a, b):
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def inv(a):
        return sub(1.0, a)

    def sat(a):
        return op("MULTIPLY", a, 1.0, True)

    def ramp(a, low, high):
        n = node("ShaderNodeMapRange", "Soft threshold", 4)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        plug(a, n.inputs["Value"])
        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs[0]

    def blend(factor, a, b):
        n = node("ShaderNodeMixRGB", "Coating layers", 6)
        n.blend_type = 'MIX'
        plug(factor, n.inputs[0])
        plug(a, n.inputs[1])
        plug(b, n.inputs[2])
        return n.outputs[0]

    def interpolate(f, a, b):
        return add(a, mul(f, sub(b, a)))

    def vecmath(operation, a, b):
        n = node("ShaderNodeVectorMath", operation.lower(), 1)
        n.operation = operation
        plug(a, n.inputs[0])
        plug(b, n.inputs[1])
        return n.outputs[0]

    def noise(coord, scale, detail=3.0, roughness=0.64, distortion=0.0):
        n = node("ShaderNodeTexNoise", "Marine surface grain", 2)
        n.noise_dimensions = '3D'
        plug(coord, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def shade(rgb, multiplier):
        return tuple(min(1.0, c * multiplier) for c in rgb)

    coord_node = node("ShaderNodeTexCoord", "Vessel coordinates", -2)
    co = coord_node.outputs["Object"]

    split = node("ShaderNodeSeparateXYZ", "Ship axes", -1)
    plug(co, split.inputs[0])
    px = split.outputs["X"]
    py = split.outputs["Y"]
    pz = split.outputs["Z"]

    geometry = node("ShaderNodeNewGeometry", "Surface orientation", -2)
    normal_split = node("ShaderNodeSeparateXYZ", "Facing", -1)
    plug(geometry.outputs["Normal"], normal_split.inputs[0])
    nz = normal_split.outputs["Z"]

    attribute = node("ShaderNodeAttribute", "Formed edges", -2)
    attribute.attribute_name = "edge_wear"
    edge = attribute.outputs["Fac"]

    broad = noise(co, 2.65, 4.0, 0.68, 0.17)
    patch = noise(co, 8.7, 5.0, 0.69, 0.22)
    medium = noise(co, 32.0, 4.0, 0.68, 0.16)
    fleck = noise(co, 113.0, 3.0, 0.72, 0.08)
    fine = noise(co, 355.0, 2.2, 0.66)

    vertical_co = vecmath("MULTIPLY", co, (1.0, 1.0, 0.105))
    runs = noise(vertical_co, 53.0, 3.8, 0.68, 0.28)

    scuff_co = vecmath("MULTIPLY", co, (0.15, 1.0, 2.7))
    scuffs = noise(scuff_co, 118.0, 2.4, 0.62, 0.20)

    # Small changes of pigment between overlapping maintenance coats.
    pigment = blend(
        ramp(broad, 0.23, 0.77),
        shade(base, 0.68),
        shade(base, 1.23)
    )

    repaint = mul(ramp(patch, 0.526, 0.615), 0.51)
    pigment = blend(repaint, pigment, shade(base, 1.20))

    pigment = blend(
        mul(ramp(medium, 0.33, 0.69), 0.20),
        pigment, shade(base, 0.55)
    )

    # Corrosion, broken enamel and polished contact surfaces.
    chipfield = add(
        add(mul(medium, 0.40), mul(fleck, 0.36)),
        mul(patch, 0.24)
    )
    chipfield = add(chipfield, mul(edge, 0.222))

    if kind == "panel":
        chipped = ramp(chipfield, 0.660, 0.746)
    elif kind == "rail":
        chipped = ramp(chipfield, 0.589, 0.708)
    elif kind == "paint":
        chipped = ramp(chipfield, 0.615, 0.725)
    elif kind == "post":
        chipped = ramp(chipfield, 0.622, 0.731)
    else:
        chipped = ramp(chipfield, 0.689, 0.782)

    oxide_noise = add(
        add(mul(patch, 0.54), mul(medium, 0.28)),
        mul(fleck, 0.18)
    )

    oxide = blend(
        ramp(oxide_noise, 0.36, 0.65),
        (0.055, 0.020, 0.008),
        (0.310, 0.098, 0.024)
    )

    raw_steel = blend(
        ramp(add(mul(medium, 0.66), mul(fine, 0.34)), 0.27, 0.73),
        (0.155, 0.182, 0.183),
        (0.477, 0.508, 0.495)
    )

    bright_steel = blend(
        ramp(fleck, 0.29, 0.72),
        (0.325, 0.355, 0.350),
        (0.620, 0.645, 0.618)
    )

    if kind in {"panel", "rail", "paint", "post"}:
        primer = blend(
            ramp(patch, 0.38, 0.63),
            (0.180, 0.099, 0.057),
            (0.305, 0.207, 0.121)
        )

        primer_mask = mul(
            ramp(chipfield, 0.563 if kind == "rail" else 0.625, 0.710),
            0.58
        )
        color = blend(primer_mask, pigment, primer)

        rust_amount = ramp(
            add(oxide_noise, mul(runs, 0.16)), 0.508, 0.686
        )
        exposed = blend(rust_amount, raw_steel, oxide)
        color = blend(chipped, color, exposed)
        metallic = interpolate(
            chipped, metal, mul(0.78, inv(rust_amount))
        )
        roughness = interpolate(
            chipped, rough, add(0.42, mul(rust_amount, 0.33))
        )
    else:
        rust_amount = ramp(
            add(oxide_noise, mul(edge, 0.080)),
            0.581 if kind == "fitting" else 0.601,
            0.730
        )
        rust_amount = mul(
            rust_amount, 0.67 if kind == "fitting" else 0.45
        )
        color = blend(rust_amount, pigment, oxide)
        metallic = interpolate(rust_amount, metal, 0.055)
        roughness = interpolate(rust_amount, rough, 0.76)

    # Vertical iron leaching starts immediately below actual fixings.
    if kind == "panel":
        def leak_source(x, z, width, length):
            dx = op("ABSOLUTE", sub(px, x))
            down = sub(z, pz)
            taper = add(width, mul(sat(mul(down, 4.0)), width * 0.42))
            lateral = op("DIVIDE", dx, taper)
            lateral = inv(ramp(lateral, 0.05, 1.25))
            below = ramp(down, -0.012, 0.010)
            decay = inv(ramp(down, 0.008, length))
            return mul(lateral, mul(below, decay))

        source = 0.0
        for z in HINGE_Z:
            for x in HINGE_BOLT_X:
                source = op(
                    "MAXIMUM", source,
                    leak_source(
                        x, z,
                        random.uniform(0.012, 0.022),
                        random.uniform(0.115, 0.238)
                    )
                )
        for x in LATCH_BOLT_X:
            for z in LATCH_BOLT_Z:
                source = op(
                    "MAXIMUM", source,
                    leak_source(
                        x, z,
                        random.uniform(0.010, 0.019),
                        random.uniform(0.085, 0.174)
                    )
                )

        corrosion_run = mul(
            source, mul(ramp(runs, 0.345, 0.664), 0.66)
        )
        color = blend(corrosion_run, color, oxide)
        metallic = mul(metallic, inv(corrosion_run))
        roughness = interpolate(corrosion_run, roughness, 0.71)

        # Water collects at the lower edge of the recessed skin.
        lower = inv(ramp(pz, 0.056, 0.144))
        dirt = mul(lower, mul(ramp(patch, 0.29, 0.69), 0.60))
        color = blend(dirt, color, (0.019, 0.028, 0.023))

    if kind == "rail":
        hand_zone = ramp(pz, 0.535, 0.927)
        hand_rub = mul(
            hand_zone,
            ramp(add(mul(patch, 0.59), mul(fleck, 0.41)), 0.35, 0.60)
        )
        hand_rub = mul(hand_rub, 0.86)
        color = blend(hand_rub, color, bright_steel)
        metallic = interpolate(hand_rub, metallic, 0.89)
        roughness = interpolate(hand_rub, roughness, 0.245)

    if kind == "rung":
        # Hard, coarse metal-spray grip with polished high points.
        upward = ramp(nz, 0.04, 0.93)
        boot_tracks = noise(
            vecmath("MULTIPLY", co, (1.0, 0.25, 0.16)),
            5.7, 3.5, 0.61
        )
        boot = mul(
            upward, ramp(boot_tracks, 0.29, 0.626)
        )
        grit = ramp(
            add(mul(fine, 0.62), mul(fleck, 0.38)), 0.393, 0.614
        )
        aggregate = blend(
            grit, (0.069, 0.086, 0.085), (0.276, 0.300, 0.283)
        )
        color = blend(0.54, color, aggregate)
        color = blend(mul(boot, 0.60), color, bright_steel)
        metallic = interpolate(boot, metallic, 0.81)
        roughness = interpolate(boot, roughness, 0.40)

    if kind in {"bolt", "fitting"}:
        shine = mul(
            edge, mul(ramp(fleck, 0.28, 0.66), 0.69)
        )
        color = blend(shine, color, bright_steel)
        metallic = interpolate(shine, metallic, 0.88)
        roughness = interpolate(shine, roughness, 0.28)

    if kind == "grease":
        color = blend(
            ramp(medium, 0.30, 0.69),
            (0.011, 0.014, 0.012),
            (0.055, 0.051, 0.034)
        )
        roughness = add(0.22, mul(fleck, 0.18))
        metallic = 0.25

    # Mineral deposits and fine horizontal scraping remain in the shader.
    scratch = mul(
        ramp(scuffs, 0.644, 0.749),
        mul(ramp(patch, 0.42, 0.645), 0.38)
    )
    if kind != "grease":
        color = blend(scratch, color, raw_steel)
        metallic = interpolate(scratch, metallic, 0.70)

    salt_source = add(
        add(mul(medium, 0.46), mul(fleck, 0.34)),
        mul(runs, 0.20)
    )

    tide_height = add(
        sub(pz, WATERLINE),
        add(mul(sub(broad, 0.5), 0.31), mul(sub(medium, 0.5), 0.081))
    )
    tide_distance = op("ABSOLUTE", tide_height)
    tide_band = inv(ramp(tide_distance, 0.008, 0.155))

    salt = mul(
        ramp(salt_source, 0.583, 0.705),
        add(0.34, mul(tide_band, 0.54))
    )
    salt = mul(salt, ramp(tide_height, -0.16, 0.045))
    if kind != "grease":
        color = blend(salt, color, (0.643, 0.643, 0.539))
        metallic = mul(metallic, inv(salt))
        roughness = interpolate(salt, roughness, 0.785)

    # Irregular marine growth below the actual vessel waterline.
    submerged = inv(ramp(tide_height, -0.107, 0.054))
    growth_noise = add(
        add(mul(broad, 0.37), mul(patch, 0.39)),
        mul(medium, 0.24)
    )
    weed = mul(
        submerged,
        add(0.27, mul(ramp(growth_noise, 0.349, 0.634), 0.70))
    )
    weed_color = blend(
        ramp(add(mul(runs, 0.59), mul(patch, 0.41)), 0.337, 0.643),
        (0.012, 0.030, 0.015),
        (0.102, 0.128, 0.036)
    )
    weed_color = blend(
        mul(ramp(fleck, 0.53, 0.70), 0.43),
        weed_color, (0.158, 0.154, 0.060)
    )

    if kind == "rung":
        weed = mul(weed, sub(1.0, mul(ramp(nz, 0.1, 0.93), 0.33)))

    color = blend(weed, color, weed_color)
    metallic = interpolate(weed, metallic, 0.025)
    roughness = interpolate(submerged, roughness, 0.285)
    roughness = interpolate(weed, roughness, 0.365)

    # Very fine dampness variation across the splash zone.
    wet = mul(
        inv(ramp(tide_height, 0.035, 1.44)),
        mul(ramp(broad, 0.22, 0.68), 0.32)
    )
    roughness = interpolate(wet, roughness, 0.265)
    roughness = sat(add(roughness, mul(sub(fine, 0.5), 0.115)))

    # Pitting, paint boundaries and grit are normal detail only.
    height = add(mul(fine, 0.30), mul(fleck, 0.24))
    height = add(height, mul(medium, 0.14))
    height = sub(height, mul(chipped, 0.19))
    height = add(height, mul(weed, 0.115))
    height = sub(height, mul(scratch, 0.16))

    if kind == "rung":
        grit_noise = noise(co, 275.0, 2.4, 0.75, 0.14)
        height = add(height, mul(ramp(grit_noise, 0.36, 0.63), 0.48))

    bump = node("ShaderNodeBump", "Coating and grit relief", 8)
    bump.inputs["Strength"].default_value = (
        0.57 if kind == "rung" else 0.31
    )
    bump.inputs["Distance"].default_value = (
        0.00175 if kind == "rung" else 0.00093
    )
    plug(height, bump.inputs["Height"])

    bsdf = node("ShaderNodeBsdfPrincipled", "Marine finish", 9)
    plug(color, bsdf.inputs["Base Color"])
    plug(sat(metallic), bsdf.inputs["Metallic"])
    plug(roughness, bsdf.inputs["Roughness"])
    plug(bump.outputs["Normal"], bsdf.inputs["Normal"])

    output = node("ShaderNodeOutputMaterial", "Baked surface", 10)
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    materials.append(mat)
    return len(materials) - 1


PANEL = make_finish(
    "Heron | Aged hull blue", "panel",
    (0.018, 0.058, 0.119), 0.075, 0.465
)
BLUE = make_finish(
    "Heron | Blue bracket enamel", "paint",
    (0.022, 0.068, 0.124), 0.085, 0.485
)
RAIL = make_finish(
    "Heron | Worn pale zinc enamel", "rail",
    (0.490, 0.504, 0.429), 0.125, 0.465
)
RUNG = make_finish(
    "Heron | Gritted galvanized tread", "rung",
    (0.202, 0.231, 0.216), 0.635, 0.625
)
FITTING = make_finish(
    "Heron | Weathered galvanized fittings", "fitting",
    (0.264, 0.294, 0.277), 0.715, 0.427
)
BOLT = make_finish(
    "Heron | Burnished fasteners", "bolt",
    (0.342, 0.363, 0.343), 0.805, 0.337
)
GREASE = make_finish(
    "Heron | Oiled bearing steel", "grease",
    (0.031, 0.035, 0.027), 0.41, 0.295
)
POST = make_finish(
    "Heron | Chalked cream post", "post",
    (0.586, 0.566, 0.452), 0.080, 0.478
)

# ---------------------------------------------------------------------
# Closed, indexed solids. Every profile is built in a right-handed frame.
# Ring seams share vertices. All hidden end caps remain closed.
# ---------------------------------------------------------------------

verts = []
faces = []
face_material = []
face_detail = []
face_smooth = []
vertex_wear = []
sharp_edges = set()
triangle_count = 0


def vertex(p, wear=0.0):
    verts.append(tuple(p))
    vertex_wear.append(float(wear))
    return len(verts) - 1


def face(indices, mat, detail, smooth=False):
    global triangle_count
    faces.append(tuple(indices))
    face_material.append(mat)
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
    assert count >= 2 and all(len(r) == n for r in rings)

    if isinstance(mat, int):
        mats = [mat] * (count - 1)
    else:
        mats = list(mat)
        assert len(mats) == count - 1

    if isinstance(detail, (tuple, list)):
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

    face(list(reversed(rings[0])), mats[0], caps[0], False)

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


def circular_ring(center, u, v, radius, n, wear, phase=0.0):
    c = Vector(center)
    indices = []
    for i in range(n):
        a = phase + math.tau * i / n
        radial = u * math.cos(a) + v * math.sin(a)
        indices.append(vertex(c + radial * radius, wear))
    return indices


def turned(origin, axis, profile, mat, n=16, detail=1.0,
           cap_detail=0.25, hard=None, phase=0.0, faceted=False):
    # Each profile entry is axial distance, radius, abrasion bias.
    t, u, v = basis(axis)
    o = Vector(origin)
    loops = []

    for s, r, w in profile:
        loops.append(circular_ring(o + s * t, u, v, r, n, w, phase))

    if hard is None:
        hard = range(1, len(profile) - 1)

    skin(
        loops, mat, detail, not faceted,
        hard_rings=hard,
        cap_detail=cap_detail,
        axial_sharp=faceted
    )


def tube_between(a, b, radius, mat, n=16, detail=1.0, wear=0.28):
    a, b = Vector(a), Vector(b)
    d = b - a
    turned(
        a, d,
        [(0.0, radius, wear), (d.length, radius, wear)],
        mat, n, detail, 0.20
    )


def round_rect_points(width, height, radius, segments):
    radius = min(radius, width * 0.499, height * 0.499)
    hx = width * 0.5 - radius
    hy = height * 0.5 - radius
    pts = []
    corners = (
        (hx, hy, 0.0),
        (-hx, hy, math.pi * 0.5),
        (-hx, -hy, math.pi),
        (hx, -hy, math.pi * 1.5),
    )
    for cx, cy, angle in corners:
        for i in range(segments + 1):
            a = angle + math.pi * 0.5 * i / segments
            pts.append((
                cx + radius * math.cos(a),
                cy + radius * math.sin(a)
            ))
    return pts


def rect_loft(center, u, v, profiles, mat, detail=0.5,
              segments=2, cap_detail=None):
    # Profiles use distance along u cross v, width, height, radius, wear.
    u, v = Vector(u).normalized(), Vector(v).normalized()
    normal = u.cross(v).normalized()
    c = Vector(center)
    loops = []
    for depth, width, height, radius, wear in profiles:
        base = c + normal * depth
        loop = []
        for a, b in round_rect_points(width, height, radius, segments):
            loop.append(vertex(base + a * u + b * v, wear))
        loops.append(loop)

    skin(
        loops, mat, detail, True,
        hard_rings=range(1, len(loops) - 1),
        cap_detail=cap_detail
    )


def plate(center, u, v, width, height, thickness, radius,
          bevel, mat, detail=0.5, segments=2, cap_detail=None):
    b = min(bevel, thickness * 0.42, radius * 0.72)
    h = thickness * 0.5

    rect_loft(
        center, u, v,
        [
            (-h, width - 2*b, height - 2*b, radius - b, 0.68),
            (-h + b, width, height, radius, 0.91),
            (h - b, width, height, radius, 0.70),
            (h, width - 2*b, height - 2*b, radius - b, 0.85),
        ],
        mat, detail, segments, cap_detail
    )


def fastener(surface, axis, size=1.0, detail=0.5, washer=True):
    # Forged hexagon with a chamfered crown and a separate round washer.
    axis = Vector(axis).normalized()
    p = Vector(surface)
    if washer:
        turned(
            p, axis,
            [
                (-0.0018*size, 0.0154*size, 0.32),
                (0.0034*size, 0.0154*size, 0.74)
            ],
            FITTING, 10, detail, (0.20, detail)
        )
        shift = 0.0027 * size
    else:
        shift = -0.0014 * size

    turned(
        p + axis * shift, axis,
        [
            (0.0, 0.0120*size, 0.28),
            (0.0094*size, 0.0120*size, 0.77),
            (0.0113*size, 0.0101*size, 0.95)
        ],
        BOLT, 6, detail,
        (0.20, detail),
        phase=random.uniform(0.0, math.pi / 3.0),
        faceted=True
    )


# ---------------------------------------------------------------------
# Welded bulwark gate. The broad uninterrupted skin is available for
# the game's flat decals. The perimeter is the formed return of the box.
# ---------------------------------------------------------------------

gate_profiles = [
    (-0.048, 0.850, 0.610, 0.020, 0.04),
    (-0.048, 0.877, 0.637, 0.033, 0.16),
    (-0.057, 0.895, 0.655, 0.034, 0.53),
    (-0.060, 0.904, 0.664, 0.035, 0.77),
    (-0.060, 0.982, 0.742, 0.033, 0.64),
    (-0.057, 0.994, 0.754, 0.039, 0.94),
    (-0.051, 1.000, 0.760, 0.042, 0.87),
    (0.051, 1.000, 0.760, 0.042, 0.83),
    (0.057, 0.994, 0.754, 0.039, 0.93),
    (0.060, 0.982, 0.742, 0.033, 0.66),
    (0.060, 0.904, 0.664, 0.035, 0.58),
    (0.057, 0.895, 0.655, 0.034, 0.70),
    (0.050, 0.877, 0.637, 0.033, 0.22),
    (0.050, 0.850, 0.610, 0.020, 0.035),
]

rect_loft(
    (GX, GY, GZ), X, Z,
    gate_profiles, PANEL,
    detail=[
        0.50, 0.65, 0.80, 0.85, 0.95, 1.0, 1.0,
        1.0, 0.95, 0.85, 0.80, 0.65, 0.50
    ],
    segments=3, cap_detail=(0.65, 0.65)
)

# ---------------------------------------------------------------------
# Inboard deck sockets and outboard hull stand-offs.
# Each hull pad has an intact mating face at y=-0.020.
# ---------------------------------------------------------------------

standoff_z = [
    (rung_centres[0][2] + rung_centres[1][2]) * 0.5,
    (rung_centres[3][2] + rung_centres[4][2]) * 0.5,
    (rung_centres[5][2] + rung_centres[6][2]) * 0.5,
]

for sx, sy, sz in stile_centres:
    # Rectangular deck foot, with rounded corners and rolled upper lip.
    plate(
        (sx, RETURN_Y, 0.0095), X, Y,
        0.116, 0.105, 0.019, 0.016, 0.0035,
        BLUE, 0.75, 2, (0.15, 0.80)
    )

    turned(
        (sx, RETURN_Y, 0.0), Z,
        [
            (0.0155, 0.0465, 0.26),
            (0.0250, 0.0465, 0.84),
            (0.0405, 0.0405, 0.60),
            (0.0870, 0.0405, 0.48),
            (0.0910, 0.0378, 0.80),
        ],
        BLUE, 16, 0.85, (0.15, 0.65)
    )

    for side in (-1, 1):
        fastener(
            (sx + side * 0.041, RETURN_Y - 0.026, 0.019),
            Z, 0.72, 0.85
        )

    for j, z in enumerate(standoff_z):
        d = 0.65 if j == 2 else 0.50

        # X cross -Z points toward the ladder, along positive Y.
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

        # Flared welded root, tubular web and end boss.
        turned(
            (sx, 0.0, z), Y,
            [
                (-0.0020, 0.0390, 0.15),
                (0.0130, 0.0390, 0.64),
                (0.0320, 0.0265, 0.43),
                (0.2320, 0.0265, 0.28),
                (0.2490, 0.0310, 0.53),
                (0.2720, 0.0310, 0.31),
            ],
            BLUE, 14, d, 0.20
        )

        # Reinforcing sleeve around the upright.
        turned(
            (sx, RUNG_Y, z), Z,
            [
                (-0.045, 0.0370, 0.54),
                (-0.041, 0.0405, 0.83),
                (0.041, 0.0405, 0.62),
                (0.045, 0.0370, 0.76),
            ],
            FITTING, 16, d, (0.35, 0.45)
        )

# ---------------------------------------------------------------------
# Rung sockets. Their central cylindrical spans are generated after the
# hardware so the remaining silhouette budget can be assigned accurately.
# ---------------------------------------------------------------------

for rx, ry, rz in rung_centres:
    for direction in (-1, 1):
        end_x = rx + direction * RUNG_W * 0.5
        axis = -direction * X

        turned(
            (end_x, ry, rz), axis,
            [
                (0.0110, 0.0330, 0.24),
                (0.0250, 0.0370, 0.70),
                (0.0450, 0.0370, 0.87),
                (0.0560, 0.0306, 0.64),
            ],
            FITTING, 14, 1.0, (0.20, 0.45)
        )

# ---------------------------------------------------------------------
# Two heavy gate hinges. The returned port-side upright is the spindle.
# Bearing shoulders and the central strap are represented in their closed
# position. There are no animated components.
# ---------------------------------------------------------------------

for hinge_index, hz in enumerate(HINGE_Z):
    turned(
        (LEFT, RETURN_Y, hz), Z,
        [
            (-0.0680, 0.0410, 0.40),
            (-0.0640, 0.0465, 0.85),
            (-0.0430, 0.0465, 0.56),
            (-0.0390, 0.0430, 0.75),
            (-0.0340, 0.0430, 0.36),
            (-0.0300, 0.0480, 0.76),
            (0.0300, 0.0480, 0.57),
            (0.0340, 0.0430, 0.86),
            (0.0390, 0.0430, 0.32),
            (0.0430, 0.0465, 0.80),
            (0.0640, 0.0465, 0.58),
            (0.0680, 0.0410, 0.80),
        ],
        [
            FITTING, BLUE, FITTING, GREASE, FITTING,
            FITTING, FITTING, GREASE, FITTING, BLUE, FITTING
        ],
        16, 1.0, (0.55, 0.65)
    )

    plate(
        (LEFT + 0.124, -0.1435, hz), X, Z,
        0.270, 0.069, 0.029, 0.020, 0.0035,
        FITTING, 1.0, 3, (0.25, 1.0)
    )

    for bx in HINGE_BOLT_X:
        fastener((bx, -0.158, hz), -Y, 0.88, 1.0)
        fastener((bx, -0.032, hz), Y, 0.85, 0.85)

# ---------------------------------------------------------------------
# Captive sliding dog and receiver on the opposite return.
# ---------------------------------------------------------------------

turned(
    (RIGHT, RETURN_Y, LATCH_Z), Z,
    [
        (-0.054, 0.0370, 0.35),
        (-0.049, 0.0445, 0.85),
        (0.049, 0.0445, 0.59),
        (0.054, 0.0370, 0.80),
    ],
    BLUE, 16, 1.0, (0.45, 0.60)
)

plate(
    (-2.328, -0.1355, LATCH_Z), X, Z,
    0.226, 0.125, 0.018, 0.018, 0.0030,
    FITTING, 1.0, 3, (0.35, 1.0)
)

for bx in LATCH_BOLT_X:
    for bz in LATCH_BOLT_Z:
        fastener((bx, -0.1445, bz), -Y, 0.73, 1.0)
        fastener((bx, -0.032, bz), Y, 0.73, 0.85)

# Two welded guide blocks on the backing plate.
for bx in (-2.392, -2.260):
    plate(
        (bx, -0.156, LATCH_Z), X, Z,
        0.036, 0.055, 0.033, 0.0085, 0.0025,
        BLUE, 1.0, 2, (0.30, 1.0)
    )

# The keeper bridges the returned rail and the edge of the gate.
plate(
    (-2.166, -0.161, LATCH_Z), X, Z,
    0.077, 0.064, 0.042, 0.011, 0.003,
    FITTING, 1.0, 2, (0.45, 1.0)
)

turned(
    (-2.450, -0.1585, LATCH_Z), X,
    [
        (0.000, 0.0090, 0.81),
        (0.004, 0.0120, 0.90),
        (0.016, 0.0120, 0.61),
        (0.021, 0.0107, 0.68),
        (0.273, 0.0107, 0.70),
        (0.281, 0.0080, 0.88),
    ],
    BOLT, 12, 1.0, (1.0, 0.25)
)

# Short forged drop handle with an enlarged, rounded grip end.
handle_start = Vector((-2.327, -0.159, LATCH_Z))
handle_axis = Vector((-0.025, -0.004, -0.109))
handle_length = handle_axis.length

turned(
    handle_start, handle_axis,
    [
        (-0.0030, 0.0105, 0.32),
        (0.0150, 0.0105, 0.50),
        (0.0570, 0.0095, 0.64),
        (0.0700, 0.0145, 0.67),
        (handle_length - 0.008, 0.0145, 0.86),
        (handle_length - 0.003, 0.0126, 0.93),
        (handle_length, 0.0080, 0.89),
    ],
    BOLT, 12, 1.0, (0.25, 1.0)
)

# ---------------------------------------------------------------------
# Previously ring-equipped upright. Only the structural post and socket
# remain, with an intact termination at the requested z=2.15 cut height.
# ---------------------------------------------------------------------

post_size, post_centres = OLD["post"]
for px, py, pz in post_centres:
    base_z = pz - post_size[2] * 0.5
    post_top = 2.15
    pr = post_size[0] * 0.5

    plate(
        (px, py, base_z + 0.009), X, Y,
        0.103, 0.098, 0.018, 0.014, 0.003,
        BLUE, 0.50, 2, (0.15, 0.50)
    )

    turned(
        (px, py, base_z), Z,
        [
            (0.014, 0.0385, 0.28),
            (0.022, 0.0385, 0.85),
            (0.036, 0.0325, 0.44),
            (0.114, 0.0325, 0.56),
            (0.120, 0.0290, 0.87),
        ],
        FITTING, 16, 0.50, (0.20, 0.50)
    )

    for side in (-1, 1):
        fastener(
            (px + side * 0.0355, py + 0.029, base_z + 0.018),
            Z, 0.66, 0.50
        )

    turned(
        (px, py, 0.0), Z,
        [
            (base_z + 0.017, pr, 0.22),
            (base_z + 0.142, pr, 0.42),
            (post_top - 0.028, pr, 0.23),
            (post_top - 0.006, pr, 0.50),
            (post_top, pr - 0.0025, 0.84),
        ],
        POST, 16,
        [0.50, 0.50, 0.30, 0.30],
        (0.15, 0.30),
        hard=(3,)
    )

# ---------------------------------------------------------------------
# Allocate the remaining budget to the main round silhouettes.
# Each closed n-sided loft with k loops uses 2*n*k-4 triangles.
# ---------------------------------------------------------------------

TRI_LIMIT = 12000
TRI_TARGET = 11972


def rail_station_count(bend_steps):
    # Three lower-end stations, bend entry, both quarter bends,
    # the far tangent of the top straight, and the deck termination.
    return 6 + 2 * bend_steps


def predicted_total(rail_sides, bend_steps, rung_sides):
    rail_tris = 2 * (
        2 * rail_sides * rail_station_count(bend_steps) - 4
    )
    rung_tris = len(rung_centres) * (8 * rung_sides - 4)
    return triangle_count + rail_tris + rung_tris


best = None
for rail_sides in range(16, 29, 2):
    for bend_steps in range(7, 15):
        for rung_sides in range(16, 29, 2):
            total = predicted_total(rail_sides, bend_steps, rung_sides)
            if total > TRI_TARGET:
                continue

            # Balanced angular resolution for both the bend and section.
            quality = (
                3.7 * math.log(rail_sides)
                + 2.5 * math.log(bend_steps)
                + 3.4 * math.log(rung_sides)
                - 0.010 * abs(rail_sides - rung_sides)
                - 0.009 * abs(rail_sides - 2 * bend_steps)
                + 0.00015 * total
            )
            candidate = (quality, total, rail_sides, bend_steps, rung_sides)
            if best is None or candidate > best:
                best = candidate

if best is None:
    for rail_sides in (14, 12):
        for bend_steps in (7, 6, 5):
            for rung_sides in (16, 14, 12):
                total = predicted_total(rail_sides, bend_steps, rung_sides)
                if total <= TRI_LIMIT:
                    candidate = (
                        rail_sides + bend_steps + rung_sides,
                        total, rail_sides, bend_steps, rung_sides
                    )
                    if best is None or candidate > best:
                        best = candidate

assert best is not None, "Insufficient triangle budget for the ladder"
_, expected_total, RAIL_SIDES, BEND_STEPS, RUNG_SIDES = best

# ---------------------------------------------------------------------
# Continuous mandrel-bent handrails.
# The bottom is closed with a small formed radius. The top has two
# tangent quarter bends, a straight handhold, and an inboard return.
# ---------------------------------------------------------------------

def make_stile(sx, sy, sz):
    stations = []
    original_bottom = sz - STILE_SIZE[2] * 0.5
    bottom = original_bottom - 0.016

    def station(y, z, ty, tz, radius, abrasion, detail):
        stations.append((
            Vector((sx, y, z)),
            Vector((0.0, ty, tz)).normalized(),
            radius, abrasion, detail
        ))

    station(RUNG_Y, bottom, 0, 1, 0.0285, 0.58, 0.65)
    station(RUNG_Y, bottom + 0.0025, 0, 1, 0.0330, 0.84, 0.80)
    station(RUNG_Y, bottom + 0.0060, 0, 1, RAIL_R, 0.57, 1.0)

    # Outboard straight.
    station(RUNG_Y, BEND_Z, 0, 1, RAIL_R, 0.32, 1.0)

    # Bend from vertical to the inboard horizontal tangent.
    for i in range(1, BEND_STEPS + 1):
        a = math.pi * 0.5 * i / BEND_STEPS
        y = RUNG_Y - BEND_R * (1.0 - math.cos(a))
        z = BEND_Z + BEND_R * math.sin(a)
        station(
            y, z, -math.sin(a), math.cos(a),
            RAIL_R, 0.41 + 0.23 * math.sin(a), 1.0
        )

    station(RETURN_Y + BEND_R, TOP_Z, -1, 0, RAIL_R, 0.68, 1.0)

    # Bend down into the deck-mounted inboard return.
    for i in range(1, BEND_STEPS + 1):
        a = math.pi * 0.5 * i / BEND_STEPS
        y = RETURN_Y + BEND_R - BEND_R * math.sin(a)
        z = BEND_Z + BEND_R * math.cos(a)
        station(
            y, z, -math.cos(a), -math.sin(a),
            RAIL_R, 0.61 - 0.22 * math.sin(a), 1.0
        )

    station(RETURN_Y, 0.012, 0, -1, RAIL_R, 0.28, 0.85)

    assert len(stations) == rail_station_count(BEND_STEPS)

    loops = []
    for c, t, radius, wear, d in stations:
        u = X
        v = t.cross(u).normalized()
        ring = []
        for i in range(RAIL_SIDES):
            a = math.tau * i / RAIL_SIDES
            radial = u * math.cos(a) + v * math.sin(a)
            # Bias exposed arcs without altering the tube's round section.
            bias = 0.13 * max(0.0, radial.z)
            bias += 0.055 * max(0.0, radial.y)
            ring.append(vertex(c + radial * radius, min(1.0, wear + bias)))
        loops.append(ring)

    skin(
        loops, RAIL,
        [max(stations[i][4], stations[i+1][4])
         for i in range(len(stations) - 1)],
        True, hard_rings=(), cap_detail=(0.50, 0.15)
    )


for sx, sy, sz in stile_centres:
    make_stile(sx, sy, sz)

# ---------------------------------------------------------------------
# Seven exact-width, exact-height round climbing rungs.
# No tread ridges are added to the collision silhouette.
# ---------------------------------------------------------------------

for rx, ry, rz in rung_centres:
    radial = RUNG_D * 0.5

    turned(
        (rx - RUNG_W * 0.5, ry, rz), X,
        [
            (0.000, radial, 0.22),
            (0.064, radial, 0.55),
            (RUNG_W - 0.064, radial, 0.55),
            (RUNG_W, radial, 0.22),
        ],
        RUNG, RUNG_SIDES,
        [1.0, 1.0, 1.0],
        (0.15, 0.15),
        hard=()
    )

assert triangle_count == expected_total
assert triangle_count <= TRI_LIMIT

# ---------------------------------------------------------------------
# Create a single static mesh at the ship origin. No UV layers,
# modifiers, auxiliary objects or temporary scene objects are required.
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronRescue")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

assert len(mesh.polygons) == len(face_material)
assert len(mesh.vertices) == len(vertex_wear)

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

# Sharp profile boundaries preserve planar bearing faces and hex heads,
# while the continuously swept tube surfaces retain smooth normals.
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

# Verify every disconnected fabrication solid is individually watertight.
# Joined intersecting parts retain their closed backs and mating surfaces.
bm = bmesh.new()
bm.from_mesh(mesh)

assert all(e.is_manifold for e in bm.edges), "Open fabrication solid"
assert all(e.is_contiguous for e in bm.edges), "Inconsistent face winding"

bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= TRI_LIMIT
assert mesh.attributes.get("detail") is not None
assert mesh.attributes.get("edge_wear") is not None
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("HeronRescue", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
