import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(341960)

# NORTHBOUND / cold hold
# All dimensions are metres in the ship's original coordinate system.
# The clear passage between the two banks is deliberately left open.

NAME = "NorthboundColdHold"
TAU = math.tau
PI = math.pi

vertices = []
faces = []
face_materials = []
face_details = []
face_smoothing = []
corner_local = []
corner_extent = []
face_variation = []
materials = []

bank = 1
part_variation = 0.5


# ---------------------------------------------------------------------------
# Surface materials
# ---------------------------------------------------------------------------

def make_material(name, color, metallic, roughness, kind="paint",
                  wear=1.0, frost=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    columns = {}

    def node(node_type, column=0):
        n = nodes.new(node_type)
        row = columns.get(column, 0)
        n.location = (column * 235, -row * 195)
        columns[column] = row + 1
        return n

    def put(socket, value):
        if isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def math_node(operation, a, b=None, column=3, clamp=False):
        n = node("ShaderNodeMath", column)
        n.operation = operation
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, column=3):
        return math_node('ADD', a, b, column)

    def sub(a, b, column=3):
        return math_node('SUBTRACT', a, b, column)

    def mul(a, b, column=3):
        return math_node('MULTIPLY', a, b, column)

    def sat(a, column=4):
        return math_node('MULTIPLY', a, 1.0, column, True)

    def ramp(value, low, high, column=4):
        return sat(mul(sub(value, low, column), 1.0 / (high - low),
                       column), column)

    def vecmath(operation, a, b, column=1):
        n = node("ShaderNodeVectorMath", column)
        n.operation = operation
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def split(v, column=2):
        n = node("ShaderNodeSeparateXYZ", column)
        put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def mix(factor, a, b, column=6):
        n = node("ShaderNodeMix", column)
        n.data_type = 'RGBA'
        n.clamp_factor = True
        put(n.inputs[0], factor)
        put(n.inputs[6], (*a, 1.0) if isinstance(a, tuple) else a)
        put(n.inputs[7], (*b, 1.0) if isinstance(b, tuple) else b)
        return n.outputs[2]

    def noise(vector, scale, detail, rough=0.63, distortion=0.0,
              column=2):
        n = node("ShaderNodeTexNoise", column)
        n.noise_dimensions = '3D'
        put(n.inputs['Vector'], vector)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def attribute(name):
        a = node("ShaderNodeAttribute", -2)
        a.attribute_name = name
        return a

    def scaled(c, k):
        return tuple(min(0.98, max(0.0, x * k)) for x in c)

    tex = node("ShaderNodeTexCoord", -3)
    coord = tex.outputs['Object']

    local = attribute("surface_local").outputs['Vector']
    extent = attribute("surface_extent").outputs['Vector']
    variation = attribute("patina").outputs['Fac']

    opposite = vecmath('SUBTRACT', extent, local, -1)
    distances = vecmath('MINIMUM', local, opposite, 0)
    du, dv, unused = split(distances, 1)
    lu, lv, below_top = split(local, 1)
    eu, ev, above_bottom = split(extent, 1)
    edge_distance = math_node('MINIMUM', du, dv, 2)

    coarse = noise(coord, 1.65, 4.0, 0.68, 0.24)
    cloud = noise(coord, 8.3, 5.0, 0.65, 0.36)
    pits = noise(coord, 47.0, 3.5, 0.70, 0.15)
    grain = noise(coord, 216.0, 2.5, 0.65)

    streak_vector = vecmath('MULTIPLY', coord, (45.0, 45.0, 2.4), 0)
    streak = noise(streak_vector, 1.0, 3.5, 0.63, 0.28)

    scratch_vector = vecmath('MULTIPLY', coord, (7.0, 10.0, 260.0), 0)
    scratch = noise(scratch_vector, 1.0, 2.5, 0.58, 0.30)

    edge_width = add(0.0011, mul(pits, 0.0085, 2), 3)
    edge = ramp(sub(edge_width, edge_distance, 3), -0.0018, 0.003, 4)
    broad_edge = ramp(edge_distance, 0.039, 0.002, 4)

    patch_mask = ramp(add(mul(coarse, 0.74), mul(cloud, 0.26)),
                      0.49, 0.58)
    color_a = scaled(color, 0.84)
    color_b = scaled(color, 1.085)
    base = mix(patch_mask, color_a, color_b, 5)

    variation_mask = mul(variation, 0.32, 5)
    base = mix(variation_mask, base, scaled(color, 1.18), 6)

    mottle = ramp(cloud, 0.28, 0.68)
    base = mix(mul(mottle, 0.19, 5), base, scaled(color, 0.71), 7)

    damp = ramp(add(mul(cloud, 0.60), mul(streak, 0.40)),
                0.47, 0.67)
    lower_dirt = ramp(above_bottom, 0.075, 0.002, 4)
    runoff_origin = ramp(below_top, 0.42, 0.0, 4)
    runoff = mul(ramp(streak, 0.53, 0.72), runoff_origin, 5)
    runoff = mul(runoff, ramp(cloud, 0.30, 0.58), 5)

    dirt = add(mul(lower_dirt, 0.32, 5), mul(broad_edge, 0.18, 5), 6)
    dirt = add(dirt, mul(damp, 0.075, 6), 6)
    dirt = mul(dirt, add(0.36, mul(pits, 0.72, 5), 5), 6)

    if kind in {'paint', 'buff', 'steel'}:
        soil_color = (0.070, 0.061, 0.047)
    elif kind in {'polymer', 'liner', 'ice'}:
        soil_color = (0.135, 0.155, 0.144)
    else:
        soil_color = (0.044, 0.054, 0.055)

    base = mix(dirt, base, soil_color, 8)

    rough = add(roughness, mul(sub(grain, 0.5, 5), 0.19, 5), 6)
    rough = sub(rough, mul(damp, 0.105, 6), 7)
    metal = metallic

    height = add(mul(grain, 0.18, 5), mul(pits, 0.13, 5), 6)
    height = add(height, mul(cloud, 0.07, 5), 6)

    if kind in {'paint', 'buff', 'steel'}:
        failure = add(mul(pits, 0.52, 5), mul(cloud, 0.29, 5), 5)
        failure = add(failure, mul(grain, 0.19, 5), 5)
        chip = ramp(add(failure, mul(edge, 0.33, 5), 6),
                    0.684, 0.775, 6)
        chip = sat(mul(chip, wear, 6), 6)

        score = mul(ramp(scratch, 0.69, 0.755, 5),
                    ramp(cloud, 0.42, 0.63, 5), 6)
        score = mul(score, 0.40 * wear, 6)
        chip = sat(add(chip, score, 6), 6)

        primer = mul(ramp(add(failure, mul(edge, 0.25, 5), 5),
                          0.613, 0.702, 6), 0.65 * wear, 6)
        base = mix(primer, base, (0.214, 0.136, 0.078), 9)
        base = mix(chip, base, (0.351, 0.365, 0.353), 10)

        oxide = mul(chip, ramp(add(mul(cloud, 0.58, 5),
                                   mul(coarse, 0.42, 5), 5),
                              0.47, 0.63, 6), 7)
        base = mix(oxide, base, (0.159, 0.049, 0.017), 11)

        rust_tail = mul(runoff, ramp(cloud, 0.48, 0.65, 6), 7)
        base = mix(mul(rust_tail, 0.34 * wear, 7), base,
                   (0.203, 0.079, 0.029), 12)

        metal = add(metallic, mul(chip, 0.79 - metallic, 7), 8)
        metal = mul(metal, sub(1.0, mul(oxide, 0.88, 7), 7), 8)
        rough = add(rough, mul(oxide, 0.27, 7), 8)
        height = sub(height, mul(chip, 0.19, 7), 8)

    elif kind in {'aluminium', 'pipe', 'fan', 'fin', 'channel', 'fastener'}:
        polished = mul(edge, ramp(pits, 0.29, 0.63, 5), 6)
        base = mix(mul(polished, 0.53, 6), base,
                   (0.568, 0.603, 0.610), 9)

        scuffs = mul(ramp(scratch, 0.65, 0.73, 5), 0.36, 6)
        base = mix(scuffs, base, (0.445, 0.480, 0.483), 10)
        rough = sub(rough, mul(polished, 0.14, 6), 7)
        rough = add(rough, mul(streak, 0.055, 6), 7)
        height = add(height, mul(scratch, 0.095, 6), 7)

    elif kind in {'liner', 'polymer'}:
        rubs = mul(ramp(scratch, 0.647, 0.737, 5),
                   ramp(cloud, 0.33, 0.62, 5), 6)
        base = mix(mul(rubs, 0.39, 6), base,
                   (0.288, 0.324, 0.315), 9)
        base = mix(mul(edge, 0.31, 6), base,
                   (0.690, 0.738, 0.712), 10)
        base = mix(mul(runoff, 0.19, 6), base,
                   (0.273, 0.306, 0.276), 11)
        rough = sub(rough, mul(edge, 0.10, 6), 7)
        height = sub(height, mul(rubs, 0.095, 6), 7)

        if kind == 'liner':
            seal = ramp(edge_distance, 0.0045, 0.0012, 5)
            seal = mul(seal, 0.62, 6)
            base = mix(seal, base, (0.108, 0.144, 0.144), 12)
            height = sub(height, mul(seal, 0.30, 6), 7)

    elif kind == 'rubber':
        base = mix(mul(edge, 0.18, 5), base,
                   (0.111, 0.124, 0.119), 9)
        height = add(height, mul(grain, 0.23, 6), 7)

    if kind in {'fin', 'channel'}:
        ax, ay, az = split(coord, 0)
        pitch = 0.0128 if kind == 'fin' else 0.043
        phase = mul(ay, TAU / pitch, 4)
        periodic = math_node('SINE', phase, column=5)
        groove = ramp(periodic, 0.15, 0.91, 6)

        if kind == 'fin':
            base = mix(mul(groove, 0.86, 6), base,
                       (0.026, 0.042, 0.047), 11)
            height = sub(height, mul(groove, 0.78, 6), 7)
            rough = add(rough, mul(groove, 0.13, 6), 7)
        else:
            base = mix(mul(groove, 0.51, 6), base,
                       (0.109, 0.135, 0.135), 11)
            height = sub(height, mul(groove, 0.52, 6), 7)

    if kind == 'fastener':
        cx = sub(lu, mul(eu, 0.5, 3), 4)
        cy = sub(lv, mul(ev, 0.5, 3), 4)
        radius_sq = add(mul(cx, cx, 4), mul(cy, cy, 4), 5)
        recess = ramp(radius_sq, 0.000045, 0.000016, 6)
        base = mix(mul(recess, 0.80, 6), base,
                   (0.022, 0.029, 0.031), 11)
        height = sub(height, mul(recess, 0.44, 6), 7)

    salt_seed = add(mul(pits, 0.52, 5), mul(grain, 0.48, 5), 6)
    salt = mul(ramp(salt_seed, 0.615, 0.711, 6),
               ramp(coarse, 0.32, 0.64, 6), 7)

    if kind != 'rubber':
        salt_strength = 0.20 if kind != 'ice' else 0.43
        base = mix(mul(salt, salt_strength, 7), base,
                   (0.685, 0.724, 0.693), 13)
        rough = add(rough, mul(salt, 0.075, 7), 8)

    if frost > 0.0:
        crystal_seed = add(mul(cloud, 0.39, 5), mul(pits, 0.32, 5), 6)
        crystal_seed = add(crystal_seed, mul(grain, 0.29, 5), 6)
        crystal_seed = add(crystal_seed, mul(edge, 0.10, 6), 7)
        crystal = ramp(crystal_seed, 0.35, 0.628, 7)
        crystal = sat(mul(crystal, frost, 7), 7)
        drip = mul(ramp(streak, 0.55, 0.715, 5),
                   ramp(pits, 0.37, 0.68, 5), 6)

        base = mix(crystal, base, (0.713, 0.798, 0.824), 14)
        base = mix(mul(drip, 0.32, 7), base,
                   (0.346, 0.442, 0.469), 15)
        height = add(height, mul(crystal, 0.34, 7), 8)
        height = add(height, mul(drip, 0.12, 7), 8)
        rough = add(rough, mul(crystal, 0.29, 7), 8)
        rough = sub(rough, mul(drip, 0.18, 7), 8)
        metal = mul(metal, sub(1.0, mul(crystal, 0.95, 7), 7), 8)

    bump = node("ShaderNodeBump", 16)
    bump.inputs['Strength'].default_value = (
        0.53 if kind in {'fin', 'ice', 'channel'} else 0.31
    )
    bump.inputs['Distance'].default_value = (
        0.00165 if kind in {'fin', 'channel'} else
        0.00092 if frost > 0.5 else 0.00051
    )
    put(bump.inputs['Height'], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 17)
    put(bsdf.inputs['Base Color'], base)
    put(bsdf.inputs['Metallic'], metal)
    put(bsdf.inputs['Roughness'], sat(rough, 15))
    put(bsdf.inputs['Normal'], bump.outputs['Normal'])

    output = node("ShaderNodeOutputMaterial", 18)
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    materials.append(mat)
    return len(materials) - 1


liner = make_material(
    "Hold | aged insulated enamel", (0.655, 0.700, 0.660),
    0.055, 0.405, 'liner', 0.85, 0.10
)
steel = make_material(
    "Hold | worn galvanized rack", (0.235, 0.278, 0.279),
    0.68, 0.365, 'steel', 0.87
)
buff = make_material(
    "Hold | old orange buff enamel", (0.445, 0.191, 0.052),
    0.08, 0.43, 'buff', 1.12
)
rack_paint = make_material(
    "Hold | blue grey rack enamel", (0.140, 0.215, 0.227),
    0.095, 0.392, 'paint', 1.10
)
aluminium = make_material(
    "Hold | brushed marine aluminium", (0.375, 0.421, 0.421),
    0.81, 0.325, 'aluminium', 0.74
)
channel = make_material(
    "Hold | extruded drainage channels", (0.295, 0.336, 0.332),
    0.79, 0.39, 'channel', 0.87
)
tote_light = make_material(
    "Hold | ivory insulated fish tubs", (0.535, 0.595, 0.553),
    0.0, 0.445, 'polymer', 1.0
)
tote_grey = make_material(
    "Hold | faded sea grey fish tubs", (0.295, 0.407, 0.409),
    0.0, 0.463, 'polymer', 1.0
)
tote_blue = make_material(
    "Hold | slate blue fish tubs", (0.188, 0.311, 0.343),
    0.0, 0.439, 'polymer', 1.0
)
tote_rim = make_material(
    "Hold | abraded moulded rims", (0.358, 0.444, 0.432),
    0.0, 0.397, 'polymer', 1.0
)
rubber = make_material(
    "Hold | compressed gasket rubber", (0.023, 0.034, 0.037),
    0.0, 0.56, 'rubber'
)
dark = make_material(
    "Hold | deep coil interior", (0.030, 0.046, 0.051),
    0.41, 0.48, 'fan', 0.65
)
fins = make_material(
    "Hold | evaporator fin pack", (0.243, 0.319, 0.342),
    0.73, 0.365, 'fin', 0.65, 0.27
)
fan_metal = make_material(
    "Hold | cold fan shrouds", (0.354, 0.428, 0.434),
    0.78, 0.342, 'fan', 0.8, 0.16
)
blade_metal = make_material(
    "Hold | oxidized fan blades", (0.113, 0.171, 0.181),
    0.65, 0.36, 'fan', 0.7, 0.08
)
wire = make_material(
    "Hold | stainless guards", (0.439, 0.489, 0.489),
    0.865, 0.275, 'aluminium', 0.68, 0.12
)
ice_pipe = make_material(
    "Hold | hoarfrost on suction pipe", (0.364, 0.471, 0.484),
    0.56, 0.34, 'ice', 0.8, 1.32
)
return_pipe = make_material(
    "Hold | chilled return line", (0.236, 0.325, 0.326),
    0.76, 0.298, 'pipe', 0.9, 0.43
)
copper = make_material(
    "Hold | aged coil return bends", (0.294, 0.143, 0.072),
    0.76, 0.365, 'pipe', 0.87, 0.30
)
bolt = make_material(
    "Hold | cam locks and fasteners", (0.327, 0.361, 0.351),
    0.85, 0.328, 'fastener', 0.83
)


# ---------------------------------------------------------------------------
# Closed solid construction
# Each component has independent topology and a shared final mesh.
# ---------------------------------------------------------------------------

def new_part():
    global part_variation
    part_variation = random.uniform(0.05, 0.97)


def vert(point):
    x, y, z = point
    vertices.append((bank * x, y, z))
    return len(vertices) - 1


def face(indices, material, detail=0.5, smooth=False):
    ids = list(indices)
    if bank < 0:
        ids.reverse()

    pts = [Vector(vertices[i]) for i in ids]
    normal = Vector((0.0, 0.0, 0.0))
    origin = pts[0]

    for i in range(1, len(pts) - 1):
        normal += (pts[i] - origin).cross(pts[i + 1] - origin)

    if normal.length_squared < 1.0e-20:
        raise RuntimeError("Degenerate surface in cold hold geometry")

    normal.normalize()

    edges = [pts[(i + 1) % len(pts)] - pts[i]
             for i in range(len(pts))]
    u = max(edges, key=lambda e: e.length_squared).normalized()
    v = normal.cross(u).normalized()

    us = [(p - origin).dot(u) for p in pts]
    vs = [(p - origin).dot(v) for p in pts]
    u0, u1 = min(us), max(us)
    v0, v1 = min(vs), max(vs)
    z0 = min(p.z for p in pts)
    z1 = max(p.z for p in pts)

    upright = abs(normal.z) < 0.72 and z1 - z0 > 0.022

    for p, a, b in zip(pts, us, vs):
        corner_local.extend((
            a - u0, b - v0,
            z1 - p.z if upright else 0.65
        ))
        corner_extent.extend((
            u1 - u0, v1 - v0,
            p.z - z0 if upright else 0.65
        ))

    center = sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)
    exposure = normal.x * bank

    if detail >= 0.5:
        if exposure > 0.82 and abs(center.x) > 2.67:
            detail = min(detail, 0.22)
        elif normal.z < -0.90 and center.z < -2.58:
            detail = min(detail, 0.20)
        elif exposure < -0.70 and abs(center.x) < 1.66:
            detail = 1.0
        elif normal.y < -0.80 and center.y < -15.20:
            detail = max(detail, 0.85)
        elif abs(center.x) > 2.80 and abs(normal.z) < 0.70:
            detail = min(detail, 0.40)

    faces.append(tuple(ids))
    face_materials.append(material)
    face_details.append(float(detail))
    face_smoothing.append(bool(smooth))
    face_variation.append(part_variation)


def plane_point(axis, level, a, b):
    if axis == 0:
        return (level, a, b)
    if axis == 1:
        return (a, level, b)
    return (a, b, level)


def area2(poly):
    return sum(
        poly[i][0] * poly[(i + 1) % len(poly)][1]
        - poly[(i + 1) % len(poly)][0] * poly[i][1]
        for i in range(len(poly))
    )


def loft(axis, sections, material, detail=0.5,
         sides=None, caps=None, smooth=False,
         smooth_bands=None, band_materials=None):
    new_part()
    n = len(sections[0][1])
    direction = 1 if axis != 1 else -1
    reverse = area2(sections[0][1]) * direction < 0.0

    loops = []
    for level, poly in sections:
        assert len(poly) == n
        loops.append([vert(plane_point(axis, level, a, b))
                      for a, b in poly])

    def emit(ids, mat, sm=False):
        face(reversed(ids) if reverse else ids, mat, detail, sm)

    cap0, cap1 = caps if caps is not None else (material, material)
    emit(list(reversed(loops[0])), cap0)

    for k in range(len(loops) - 1):
        a, b = loops[k], loops[k + 1]
        for i in range(n):
            j = (i + 1) % n
            mat = material
            if sides is not None:
                mat = sides.get(i, material)
            if band_materials is not None:
                mat = band_materials.get(k, mat)
            sm = smooth if smooth_bands is None else k in smooth_bands
            emit([a[i], a[j], b[j], b[i]], mat, sm)

    emit(loops[-1], cap1)


def prism(axis, lo, hi, poly, material, detail=0.5,
          sides=None, caps=None):
    assert hi > lo
    loft(axis, [(lo, poly), (hi, poly)], material,
         detail, sides=sides, caps=caps)


def box(x0, x1, y0, y1, z0, z1, material, detail=0.5,
        sides=None, caps=None):
    assert x1 > x0 and y1 > y0 and z1 > z0
    poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    prism(2, z0, z1, poly, material, detail, sides, caps)


def circle(a, b, radius, n, phase=0.0):
    return [
        (a + radius * math.cos(phase + TAU * i / n),
         b + radius * math.sin(phase + TAU * i / n))
        for i in range(n)
    ]


def cylinder(axis, lo, hi, a, b, radius, material,
             n=8, detail=0.5, smooth=True, phase=0.0, caps=None):
    poly = circle(a, b, radius, n, phase)
    loft(axis, [(lo, poly), (hi, poly)], material, detail,
         smooth=smooth, caps=caps)


def chamfer_rect(cx, cy, hx, hy, cut):
    return [
        (cx - hx + cut, cy - hy),
        (cx + hx - cut, cy - hy),
        (cx + hx, cy - hy + cut),
        (cx + hx, cy + hy - cut),
        (cx + hx - cut, cy + hy),
        (cx - hx + cut, cy + hy),
        (cx - hx, cy + hy - cut),
        (cx - hx, cy - hy + cut)
    ]


def rounded_tub(cx, cy, hx, hy, radius):
    pts = []
    for x, y, start in (
        (cx + hx - radius, cy + hy - radius, 0.0),
        (cx - hx + radius, cy + hy - radius, PI * 0.5),
        (cx - hx + radius, cy - hy + radius, PI),
        (cx + hx - radius, cy - hy + radius, PI * 1.5)
    ):
        for k in range(3):
            t = start + k * PI * 0.25
            pts.append((x + radius * math.cos(t),
                        y + radius * math.sin(t)))
    return pts


def annulus_x(x0, x1, y, z, radius, width, n, material,
              detail=0.5):
    new_part()
    inner = radius - width * 0.5
    outer = radius + width * 0.5
    loops = []
    for x, r in ((x0, inner), (x0, outer),
                 (x1, outer), (x1, inner)):
        loops.append([vert((x, a, b))
                      for a, b in circle(y, z, r, n)])

    for k in range(4):
        a = loops[k]
        b = loops[(k + 1) % 4]
        for i in range(n):
            j = (i + 1) % n
            face([a[i], a[j], b[j], b[i]], material,
                 detail, k in (1, 3))


def bent_pipe(points, radius, material, n=8, detail=0.5):
    new_part()
    pts = [Vector(p) for p in points]
    tangents = []

    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - p).normalized()
        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()
        else:
            before = (p - pts[i - 1]).normalized()
            after = (pts[i + 1] - p).normalized()
            tangent = (before + after).normalized()
        tangents.append(tangent)

    t0 = tangents[0]
    seed = Vector((1.0, 0.0, 0.0))
    if abs(t0.dot(seed)) > 0.89:
        seed = Vector((0.0, 1.0, 0.0))

    u = (seed - t0 * seed.dot(t0)).normalized()
    rings = []

    for p, t in zip(pts, tangents):
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u).normalized()
        loop = []
        for i in range(n):
            a = TAU * i / n
            offset = (u * math.cos(a) + v * math.sin(a)) * radius
            loop.append(vert(p + offset))
        rings.append(loop)

    face(reversed(rings[0]), material, detail)

    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            face([a[i], a[j], b[j], b[i]], material, detail, True)

    face(rings[-1], material, detail)


def elbow(path, corner, incoming, outgoing, radius, segments=3):
    c = Vector(corner)
    d0 = Vector(incoming).normalized()
    d1 = Vector(outgoing).normalized()
    center = c - d0 * radius + d1 * radius

    for i in range(segments + 1):
        a = PI * 0.5 * i / segments
        p = center + radius * (
            -d1 * math.cos(a) + d0 * math.sin(a)
        )
        path.append(tuple(p))


# ---------------------------------------------------------------------------
# Original station lists
# ---------------------------------------------------------------------------

tub_stations = [-11.96, -12.71, -13.46, -14.21, -14.96]
bearer_stations = [-12.335, -13.085, -13.835, -14.585]
post_stations = [-15.38, -11.55]
fan_stations = [-12.20, -13.20, -14.20]
tier_centers = [-2.36, -1.75]

y_front = -15.555
y_back = -11.425
panel_breaks = [
    y_front + (y_back - y_front) * i / 4.0 for i in range(5)
]


# ---------------------------------------------------------------------------
# Insulated linings, cam locks and curtain tracks
# ---------------------------------------------------------------------------

def build_linings():
    for i in range(4):
        a = panel_breaks[i]
        b = panel_breaks[i + 1]

        # The bevels terminate in a solid backing instead of an open seam.
        wall_profile = [
            (2.845, a),
            (2.955, a),
            (2.955, b),
            (2.845, b),
            (2.830, b - 0.014),
            (2.830, a + 0.014)
        ]
        prism(2, -2.850, -0.878, wall_profile, liner, 0.30,
              sides={3: rubber, 5: rubber})

        # Insulated top shelf with a small folded return at each panel joint.
        top_profile = [
            (a, -0.950),
            (b, -0.950),
            (b, -0.884),
            (b - 0.014, -0.870),
            (a + 0.014, -0.870),
            (a, -0.884)
        ]
        prism(0, 1.561, 2.570, top_profile, liner, 0.50,
              sides={1: rubber, 5: rubber})

    # Rear portions of the shelf stop at the raised fan enclosure.
    for a, b in ((y_front, -14.685), (-11.715, y_back)):
        box(2.562, 2.847, a, b, -0.948, -0.872, liner, 0.30)

    # Rolled aisle-facing cap of the shelf.
    cap_profile = [
        (1.485, -0.934),
        (1.501, -0.950),
        (1.572, -0.950),
        (1.572, -0.870),
        (1.499, -0.870),
        (1.485, -0.884)
    ]
    prism(1, y_front, y_back, cap_profile, aluminium, 1.0)

    # Recessed cam-lock access plugs at actual insulated panel joints.
    for y in panel_breaks[1:-1]:
        cylinder(2, -0.879, -0.864, 1.754, y + 0.046,
                 0.023, bolt, 8, 0.85, False, PI / 8.0)

    cylinder(0, 2.819, 2.842, -15.435, -1.246,
             0.025, bolt, 8, 0.50, False, PI / 8.0)

    # Open-bottom curtain suspension channel, tucked under the shelf cap.
    track_profile = [
        (1.494, -0.968),
        (1.508, -0.968),
        (1.508, -0.952),
        (1.542, -0.952),
        (1.542, -0.968),
        (1.556, -0.968),
        (1.556, -0.939),
        (1.494, -0.939)
    ]
    prism(1, -15.502, -11.482, track_profile, steel, 0.90,
          sides={2: rubber})

    for i in range(10):
        y = -15.332 + i * 0.407
        box(1.505, 1.546, y - 0.027, y + 0.027,
            -0.977, -0.946, aluminium, 0.85)


# ---------------------------------------------------------------------------
# Lower aluminium channels and steel shelf structure
# ---------------------------------------------------------------------------

def build_rack():
    for y in tub_stations:
        # Load-spreading deck extrusion and its paired support channels.
        deck_profile = [
            (1.485, -2.701),
            (1.499, -2.715),
            (2.795, -2.715),
            (2.795, -2.628),
            (1.500, -2.628),
            (1.485, -2.643)
        ]
        prism(1, y - 0.365, y + 0.365,
              deck_profile, aluminium, 0.78, sides={3: channel})

        for x in (1.550, 2.732):
            box(x - 0.053, x + 0.053, y - 0.354, y + 0.354,
                -2.845, -2.704, steel, 0.65)

    for x0, x1 in ((1.483, 1.535), (2.732, 2.792)):
        box(x0, x1, -15.347, -11.574,
            -2.746, -2.678, rack_paint, 0.80)

    for y in (-15.318, -11.607):
        box(1.426, 2.795, y - 0.034, y + 0.034,
            -2.841, -2.703, steel, 0.72)

    for x in (1.43, 2.78):
        for y in post_stations:
            # Continuous round uprights with welded end shoes.
            cylinder(2, -2.850, -0.905, x, y, 0.040,
                     steel, 10, 1.0 if x < 2.0 else 0.50,
                     True, PI / 10.0)

            if x < 2.0:
                foot_x0, foot_x1 = 1.406, 1.534
                cap_x0, cap_x1 = 1.408, 1.535
            else:
                foot_x0, foot_x1 = 2.718, 2.839
                cap_x0, cap_x1 = 2.720, 2.843

            box(foot_x0, foot_x1, y - 0.046, y + 0.046,
                -2.850, -2.793, rack_paint, 0.74)
            box(cap_x0, cap_x1, y - 0.045, y + 0.045,
                -0.954, -0.894, buff, 0.80)

    for z in (-2.09, -1.48):
        # Rolled front shelf beam.
        beam_profile = [
            (1.520, z - 0.018),
            (1.532, z - 0.030),
            (1.584, z - 0.030),
            (1.584, z + 0.030),
            (1.532, z + 0.030),
            (1.520, z + 0.018)
        ]
        prism(1, -15.347, -11.575, beam_profile, buff, 1.0)

        box(2.710, 2.770, -15.348, -11.574,
            z - 0.0305, z + 0.0305, steel, 0.42)

        for y in bearer_stations:
            box(1.555, 2.758, y - 0.055, y + 0.055,
                z - 0.029, z + 0.029, steel, 0.55)

            cylinder(0, 1.509, 1.534, y, z,
                     0.0145, bolt, 6, 1.0, False, PI / 6.0)

        for y in (-15.317, -11.603):
            box(1.426, 2.805, y - 0.033, y + 0.033,
                z - 0.031, z + 0.031, rack_paint, 0.82)

        # Triangular welded knees connect each aisle upright to the end beam.
        kneepoly = [
            (1.432, z - 0.160),
            (1.432, z - 0.008),
            (1.613, z - 0.008)
        ]
        prism(1, -15.358, -15.338, kneepoly, steel, 0.84)
        prism(1, -11.585, -11.565, kneepoly, steel, 0.84)


# ---------------------------------------------------------------------------
# Stacked insulated fish bins
# ---------------------------------------------------------------------------

def build_bin(y, z, body_mat):
    bottom = z - 0.270
    top = z + 0.259

    lower_poly = rounded_tub(2.14, y, 0.585, 0.335, 0.078)
    upper_poly = rounded_tub(2.14, y, 0.595, 0.345, 0.081)

    loft(2, [(bottom, lower_poly), (top, upper_poly)],
         body_mat, 0.87)

    # Moulded bottom shoe.
    foot_poly = chamfer_rect(2.14, y, 0.597, 0.346, 0.061)
    prism(2, z - 0.272, z - 0.210,
          foot_poly, tote_rim, 0.85)

    # Reinforced lid and stacking surface.
    lid_poly = chamfer_rect(2.14, y, 0.620, 0.360, 0.051)
    prism(2, z + 0.250, z + 0.310,
          lid_poly, body_mat, 0.90,
          sides={0: tote_rim, 2: tote_rim,
                 4: tote_rim, 6: tote_rim})

    # Solid moulded lifting cleats on the two short ends.
    for direction in (-1, 1):
        h_y = y + direction * 0.350
        box(1.855, 2.425, h_y - 0.020, h_y + 0.020,
            z + 0.140, z + 0.200, tote_rim, 0.68)

    # A stepped handhold, including the recessed underside of its upper lip.
    # The broad neighbouring wall of the bin remains available for decals.
    grip_profile = [
        (1.564, z - 0.046),
        (1.535, z - 0.046),
        (1.535, z + 0.041),
        (1.516, z + 0.051),
        (1.516, z + 0.089),
        (1.532, z + 0.105),
        (1.564, z + 0.105)
    ]
    prism(1, y - 0.120, y + 0.120, grip_profile,
          tote_rim, 1.0, sides={2: rubber, 3: body_mat})


def build_bins():
    palette = [
        tote_light, tote_light, tote_light,
        tote_grey, tote_grey, tote_blue
    ]
    for tier, z in enumerate(tier_centers):
        for i, y in enumerate(tub_stations):
            material = random.choice(palette)
            if i == 4 and tier == 0:
                material = tote_grey if bank == 1 else tote_light
            build_bin(y, z, material)


# ---------------------------------------------------------------------------
# Evaporator assembly
# ---------------------------------------------------------------------------

def fan_blade(y, z, angle):
    new_part()

    # Swept and pitched sheet-metal impeller blade.
    outline = [
        (0.028, -0.015),
        (0.133, -0.025),
        (0.181, 0.018),
        (0.146, 0.099),
        (0.031, 0.021)
    ]
    c, s = math.cos(angle), math.sin(angle)
    rings = []

    for thickness in (0.0, 0.007):
        ring = []
        for r, t in outline:
            py = y + r * c - t * s
            pz = z + r * s + t * c
            px = 2.608 + 0.098 * t + thickness
            ring.append(vert((px, py, pz)))
        rings.append(ring)

    face(reversed(rings[0]), blade_metal, 0.65)
    face(rings[1], blade_metal, 0.45)

    for i in range(5):
        j = (i + 1) % 5
        face([rings[0][i], rings[0][j],
              rings[1][j], rings[1][i]], blade_metal, 0.55)


def fan_guard_spoke(y, z, angle, index):
    c, s = math.cos(angle), math.sin(angle)
    length = 0.244
    w = 0.0052
    poly = []
    for a, b in ((-length, -w), (length, -w),
                 (length, w), (-length, w)):
        poly.append((y + a * c - b * s,
                     z + a * s + b * c))

    x = 2.582 + index * 0.0011
    prism(0, x, 2.603 - index * 0.00065,
          poly, wire, 0.72)


def build_fan(y):
    z = -1.08
    n = 20

    # A closed, stepped circular shroud with a recessed impeller well.
    # The dark rear cap is the protected face of the heat exchanger.
    sections = [
        (2.632, circle(y, z, 0.194, n)),
        (2.599, circle(y, z, 0.194, n)),
        (2.599, circle(y, z, 0.258, n)),
        (2.728, circle(y, z, 0.258, n))
    ]
    loft(0, sections, fan_metal, 0.62,
         caps=(dark, fan_metal),
         smooth_bands={0, 2},
         band_materials={0: dark, 1: fan_metal, 2: fan_metal})

    phase = random.uniform(0.0, TAU)
    for i in range(5):
        fan_blade(y, z, phase + TAU * i / 5.0)

    cylinder(0, 2.572, 2.647, y, z, 0.052,
             fan_metal, 10, 0.78, True, PI / 10.0,
             caps=(steel, dark))

    for i in range(3):
        fan_guard_spoke(y, z, PI * i / 3.0 + 0.16, i)

    for radius, n, width in (
        (0.171, 16, 0.0090),
        (0.119, 12, 0.0085),
        (0.074, 10, 0.0080)
    ):
        annulus_x(2.577, 2.587, y, z,
                  radius, width, n, wire, 0.76)


def build_evaporator():
    # The housing is stepped around the top shelf to preserve the opening.
    box(2.650, 2.880, -14.700, -11.700,
        -1.405, -0.807, liner, 0.33)

    box(2.628, 2.663, -14.680, -11.720,
        -1.354, -0.822, fins, 0.68)

    header_profile = [
        (2.561, -0.882),
        (2.586, -0.882),
        (2.586, -0.818),
        (2.883, -0.818),
        (2.883, -0.792),
        (2.561, -0.792)
    ]
    prism(1, -14.708, -11.692,
          header_profile, liner, 0.38)

    # Condensate trough and protective end cheeks.
    box(2.592, 2.883, -14.713, -11.687,
        -1.407, -1.348, aluminium, 0.60)

    for y in (-14.686, -11.714):
        box(2.612, 2.884, y - 0.026, y + 0.026,
            -1.390, -0.813, liner, 0.50)

    # Thicker fin separators at the exposed ends and between fan stations.
    for center in (-14.559, -13.700, -12.700, -11.841):
        for offset in (-0.0735, -0.0245, 0.0245, 0.0735):
            y = center + offset
            box(2.614, 2.647, y - 0.006, y + 0.006,
                -1.346, -0.829, fan_metal, 0.58)

    for y in fan_stations:
        build_fan(y)

    # Exposed serpentine return bends on the forward end of the cooler.
    for z in (-1.106, -1.207, -1.308):
        x = 2.794
        y0 = -14.669
        y1 = -14.759
        r = 0.033

        points = [(x, y0, z + r)]
        for k in range(5):
            a = PI * k / 4.0
            points.append((
                x,
                y1 - r * math.sin(a),
                z + r * math.cos(a)
            ))
        points.append((x, y0, z - r))
        bent_pipe(points, 0.0105, copper, 6, 0.62)


# ---------------------------------------------------------------------------
# Frosted refrigerant lines and supporting hardware
# ---------------------------------------------------------------------------

def build_services():
    X = (1.0, 0.0, 0.0)
    Y = (0.0, 1.0, 0.0)
    NY = (0.0, -1.0, 0.0)
    NZ = (0.0, 0.0, -1.0)

    # Main insulated suction line.
    x = 2.365
    z = -1.051
    path = [(x, -11.515, -0.928)]

    elbow(path, (x, -11.515, z), NZ, NY, 0.080)
    elbow(path, (x, -15.005, z), NY, X, 0.110)
    elbow(path, (2.719, -15.005, z), X, Y, 0.110)

    path.append((2.719, -14.668, z))
    bent_pipe(path, 0.046, ice_pipe, 8, 0.78)

    # Smaller liquid line, with an offset below the suction line.
    x2 = 2.122
    z2 = -1.032
    z3 = -1.277
    path = [(x2, -11.515, -0.929)]

    elbow(path, (x2, -11.515, z2), NZ, NY, 0.066)
    elbow(path, (x2, -14.880, z2), NY, NZ, 0.061, 2)
    elbow(path, (x2, -14.880, z3), NZ, NY, 0.061, 2)
    elbow(path, (x2, -15.178, z3), NY, X, 0.090)
    elbow(path, (2.703, -15.178, z3), X, Y, 0.090)

    path.append((2.703, -14.667, z3))
    bent_pipe(path, 0.025, return_pipe, 6, 0.74)

    # Paired pipe clips secured into the underside of the insulated shelf.
    for y in (-12.034, -13.393, -14.513):
        cylinder(1, y - 0.024, y + 0.024,
                 2.365, -1.051, 0.055,
                 aluminium, 8, 0.70, True, PI / 8.0)

        cylinder(1, y - 0.021, y + 0.021,
                 2.122, -1.032, 0.034,
                 steel, 8, 0.70, True, PI / 8.0)

        box(2.101, 2.395, y - 0.018, y + 0.018,
            -1.009, -0.936, steel, 0.62)

    # Insulated bulkhead glands and evaporator unions.
    cylinder(2, -0.982, -0.938, 2.365, -11.515,
             0.061, aluminium, 8, 0.55, False, PI / 8.0)
    cylinder(2, -0.971, -0.938, 2.122, -11.515,
             0.039, steel, 8, 0.55, False, PI / 8.0)

    cylinder(1, -14.747, -14.682, 2.719, -1.051,
             0.059, steel, 8, 0.68, False, PI / 8.0)
    cylinder(1, -14.740, -14.683, 2.703, -1.277,
             0.037, copper, 8, 0.68, False, PI / 8.0)


# ---------------------------------------------------------------------------
# Assemble both original banks
# ---------------------------------------------------------------------------

for bank_side in (1, -1):
    bank = bank_side
    build_linings()
    build_rack()
    build_bins()
    build_evaporator()
    build_services()


# ---------------------------------------------------------------------------
# Validate topology and establish the final mesh
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)

assert triangle_count <= 12000, (
    "Cold hold triangle limit exceeded: %d" % triangle_count
)
assert len(face_materials) == len(faces)
assert len(face_details) == len(faces)
assert len(face_smoothing) == len(faces)
assert len(face_variation) == len(faces)
assert len(corner_local) == 3 * sum(len(f) for f in faces)
assert len(corner_extent) == len(corner_local)

# Check the complete set of independently closed solids.
# All shared topological edges must have exactly two opposed face uses.
edge_balance = {}
edge_uses = {}

for poly in faces:
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        key = (a, b) if a < b else (b, a)
        edge_balance[key] = edge_balance.get(key, 0) + (
            1 if a < b else -1
        )
        edge_uses[key] = edge_uses.get(key, 0) + 1

assert all(n == 2 for n in edge_uses.values()), (
    "An open or non-manifold component was detected"
)
assert all(n == 0 for n in edge_balance.values()), (
    "Inconsistent surface winding was detected"
)

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = face_smoothing[i]

detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attr.data.foreach_set("value", face_details)

patina_attr = mesh.attributes.new(
    name="patina", type='FLOAT', domain='FACE'
)
patina_attr.data.foreach_set("value", face_variation)

local_attr = mesh.attributes.new(
    name="surface_local", type='FLOAT_VECTOR', domain='CORNER'
)
local_attr.data.foreach_set("vector", corner_local)

extent_attr = mesh.attributes.new(
    name="surface_extent", type='FLOAT_VECTOR', domain='CORNER'
)
extent_attr.data.foreach_set("vector", corner_extent)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 12000
assert len(mesh.loop_triangles) == triangle_count

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = triangle_count
obj["texture_resolution"] = 2048
obj["texture_sets"] = 1
obj["ship_space"] = True
