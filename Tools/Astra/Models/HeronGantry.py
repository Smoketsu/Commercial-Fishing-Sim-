import bpy
import bmesh
import math
import random
from mathutils import Vector

# HeronGantry
# Fixed ship coordinates in metres.
# Port folding net crane and independent starboard exhaust stack.
# Both assemblies belong to one static mesh and one bake material.

SEED = 184603
random.seed(SEED)

V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))
PI = math.pi
TAU = 2.0 * PI
LIMIT = 30000

# Linear colour, metallic, roughness, susceptibility to paint loss.
BUFF = ((0.330, 0.188, 0.084), 0.035, 0.505, 1.00)
BUFF_L = ((0.380, 0.228, 0.111), 0.030, 0.510, 0.93)
BUFF_D = ((0.258, 0.139, 0.061), 0.045, 0.535, 1.10)
BUFF_O = ((0.299, 0.161, 0.070), 0.045, 0.565, 1.16)
STEEL = ((0.173, 0.186, 0.187), 0.86, 0.315, 0.00)
DSTEEL = ((0.064, 0.075, 0.079), 0.78, 0.405, 0.00)
BRIGHT = ((0.389, 0.424, 0.435), 0.94, 0.205, 0.00)
CHROME = ((0.497, 0.530, 0.543), 0.975, 0.135, 0.00)
WIRE = ((0.238, 0.256, 0.249), 0.91, 0.280, 0.00)
GALV = ((0.226, 0.242, 0.237), 0.77, 0.370, 0.00)
SHIELD = ((0.265, 0.259, 0.222), 0.69, 0.445, 0.00)
LAGGING = ((0.155, 0.150, 0.127), 0.31, 0.635, 0.00)
HOT_STEEL = ((0.123, 0.116, 0.098), 0.73, 0.480, 0.00)
SOOT = ((0.014, 0.013, 0.011), 0.06, 0.820, 0.00)
RUBBER = ((0.012, 0.016, 0.017), 0.015, 0.575, 0.00)
HOSE = ((0.018, 0.022, 0.021), 0.025, 0.485, 0.00)
GASKET = ((0.009, 0.011, 0.012), 0.010, 0.645, 0.00)
BRONZE = ((0.235, 0.136, 0.047), 0.73, 0.365, 0.00)
GLASS = ((0.180, 0.214, 0.205), 0.125, 0.315, 0.00)
LAMP = ((0.112, 0.126, 0.119), 0.550, 0.435, 0.00)


# ---------------------------------------------------------------------------
# A single Principled surface, driven by object-space procedural weathering.
# ---------------------------------------------------------------------------

def make_material():
    mat = bpy.data.materials.new("HeronGantry_AtlanticService")
    mat.use_nodes = True
    mat.diffuse_color = (*BUFF[0], 1.0)

    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links

    lanes = {}

    def node(kind, name, column=0):
        n = nodes.new(kind)
        n.name = name
        n.label = name
        row = lanes.get(column, 0)
        lanes[column] = row + 1
        n.location = (-3250 + 225 * column, 1200 - 225 * row)
        return n

    def plug(socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (list, tuple)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def calc(op, a, b=0.0, col=4, label=None, clamp=False):
        n = node("ShaderNodeMath", label or op, col)
        n.operation = op
        plug(n.inputs[0], a)
        plug(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b, col=5):
        return calc('ADD', a, b, col)

    def sub(a, b, col=5):
        return calc('SUBTRACT', a, b, col)

    def mul(a, b, col=5):
        return calc('MULTIPLY', a, b, col)

    def mn(a, b, col=5):
        return calc('MINIMUM', a, b, col)

    def mx(a, b, col=5):
        return calc('MAXIMUM', a, b, col)

    def remap(a, lo, hi, label, col=5):
        n = node("ShaderNodeMapRange", label, col)
        n.interpolation_type = 'SMOOTHERSTEP'
        n.clamp = True
        plug(n.inputs["Value"], a)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs["Result"]

    def mix(f, a, b, label, col=8, blend='MIX'):
        n = node("ShaderNodeMixRGB", label, col)
        n.blend_type = blend
        plug(n.inputs[0], f)
        plug(n.inputs[1], a)
        plug(n.inputs[2], b)
        return n.outputs[0]

    def tint(a, b, label, col=8):
        return mix(1.0, a, b, label, col, 'MULTIPLY')

    def attr(name):
        n = node("ShaderNodeAttribute", name, 0)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n

    def split(a, label, col=1):
        n = node("ShaderNodeSeparateXYZ", label, col)
        plug(n.inputs[0], a)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def stretch(a, xyz, label):
        n = node("ShaderNodeVectorMath", label, 1)
        n.operation = 'MULTIPLY'
        plug(n.inputs[0], a)
        n.inputs[1].default_value = xyz
        return n.outputs[0]

    def noise(co, scale, detail, rough, distortion, name, col=2):
        n = node("ShaderNodeTexNoise", name, col)
        n.noise_dimensions = '3D'
        plug(n.inputs["Vector"], co)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    tex = node("ShaderNodeTexCoord", "Ship coordinates", 0)
    co = tex.outputs["Object"]
    px, py, pz = split(co, "Ship datum")

    coat = attr("coat")
    finish = attr("finish")
    edges = attr("margins")
    service = attr("service")

    metallic, roughness, paint = split(
        finish.outputs["Vector"], "Fabrication finish"
    )
    e0, e1, e2 = split(edges.outputs["Vector"], "Metric edge distances")
    e3 = edges.outputs["Alpha"]
    oil_weight, soot_weight, polish_weight = split(
        service.outputs["Vector"], "Local service exposure"
    )

    near_edge = mn(mn(e0, e1, 2), mn(e2, e3, 2), 3)

    broad = noise(co, 1.36, 4.3, 0.65, 0.24, "Old repairs")
    mottled = noise(co, 8.7, 5.0, 0.68, 0.21, "Oxidation islands")
    pitting = noise(co, 47.0, 4.0, 0.72, 0.12, "Pitted coating")
    grain = noise(co, 276.0, 2.3, 0.65, 0.06, "Paint tooth")
    fine = noise(co, 117.0, 3.1, 0.68, 0.12, "Salt crystals")

    rain_co = stretch(co, (9.8, 9.8, 0.72), "Vertical runoff")
    streak = noise(rain_co, 3.1, 4.0, 0.63, 0.24, "Rain and oxide runs")
    scratch_co = stretch(co, (0.32, 3.7, 12.0), "Dragged abrasion")
    scratches = noise(scratch_co, 24.0, 2.4, 0.62, 0.09, "Fine scratches")

    deck_dirt = sub(
        1.0, remap(pz, 0.07, 1.14, "Deck splash zone", 3), 4
    )
    patch = remap(broad, 0.39, 0.67, "Chalked repairs", 3)
    patina = mix(
        patch, (0.83, 0.84, 0.82, 1),
        (1.12, 1.10, 1.055, 1), "Uneven paint coats", 4
    )
    base = tint(coat.outputs["Color"], patina, "Original finish", 5)
    variation = mix(
        mottled, (0.81, 0.83, 0.81, 1),
        (1.15, 1.14, 1.12, 1), "Marine bloom", 4
    )
    base = tint(base, variation, "Weathered finish", 6)

    edge_width = add(0.0028, mul(pitting, 0.015, 3), 4)
    edge_ratio = calc('DIVIDE', near_edge, edge_width, 5)
    edge_mask = sub(
        1.0, remap(edge_ratio, 0.12, 1.22, "Worn arrises", 6), 7
    )
    edge_mask = mul(edge_mask, paint, 8)

    chip_field = add(
        mul(mottled, 0.55, 3), mul(pitting, 0.45, 3), 4
    )
    islands = remap(chip_field, 0.662, 0.790, "Impact chips", 5)
    edge_chips = mul(
        edge_mask, remap(pitting, 0.285, 0.605, "Broken edges", 5), 9
    )
    loss = mn(mx(mul(islands, paint, 6), edge_chips, 10), 1.0, 11)

    rust_field = add(
        mul(mottled, 0.54, 3), mul(streak, 0.46, 3), 4
    )
    rust_field = add(rust_field, mul(deck_dirt, 0.105, 5), 6)
    oxide = remap(rust_field, 0.505, 0.735, "Steel oxidation", 7)

    oxide_col = mix(
        pitting, (0.055, 0.017, 0.006, 1),
        (0.257, 0.078, 0.020, 1), "Deep and fresh oxide", 7
    )
    raw_steel = mix(
        grain, (0.133, 0.145, 0.147, 1),
        (0.385, 0.406, 0.405, 1), "Chafed steel", 7
    )
    exposed = mix(oxide, raw_steel, oxide_col, "Exposed substrate", 8)

    primer = mul(
        paint, remap(chip_field, 0.620, 0.706, "Exposed primer", 5), 6
    )
    base = mix(
        primer, base, (0.185, 0.067, 0.034, 1),
        "Red oxide undercoat", 9
    )
    base = mix(loss, base, exposed, "Paint loss", 12)

    runoff = remap(streak, 0.595, 0.755, "Rust streaks", 5)
    runoff = mul(
        runoff, remap(mottled, 0.425, 0.655, "Run origins", 5), 6
    )
    runoff = mul(runoff, mul(paint, 0.40, 6), 7)
    base = mix(
        runoff, base, (0.118, 0.037, 0.012, 1),
        "Washed-down rust", 13
    )

    salt_field = add(mul(broad, 0.41, 4), mul(fine, 0.59, 4), 5)
    salt = remap(salt_field, 0.585, 0.745, "Salt residue", 6)
    salt = mul(salt, add(0.035, mul(paint, 0.17, 7), 8), 9)
    base = mix(
        salt, base, (0.535, 0.514, 0.414, 1), "Salt bloom", 14
    )

    dirt = mul(
        deck_dirt, remap(broad, 0.235, 0.70, "Boot and bilge dirt", 5), 6
    )
    dirt = mul(dirt, 0.49, 7)
    base = mix(
        dirt, base, (0.026, 0.027, 0.018, 1), "Deck grime", 15
    )

    oily = mul(
        oil_weight, remap(mottled, 0.29, 0.70, "Hydraulic oil deposits", 5), 6
    )
    oily = mul(oily, 0.56, 7)
    base = mix(
        oily, base, (0.029, 0.024, 0.015, 1),
        "Grease at bearings and glands", 16
    )

    polished = mul(
        polish_weight,
        remap(scratches, 0.31, 0.75, "Repeated wire contact", 5), 6
    )
    polished = mul(polished, 0.31, 7)
    base = mix(
        polished, base, (0.480, 0.503, 0.493, 1),
        "Contact polish", 17
    )

    stack_side = sub(
        1.0, remap(px, -2.90, -2.60, "Exhaust side", 3), 4
    )
    soot_height = remap(
        add(pz, mul(sub(streak, 0.5, 3), 0.39, 4), 5),
        4.16, 4.89, "Exhaust staining", 6
    )
    plume = mul(mul(stack_side, soot_height, 7), 0.61, 8)
    carbon = mx(plume, soot_weight, 9)
    carbon = mn(
        mul(carbon, add(0.70, mul(pitting, 0.53, 8), 9), 10), 1.0, 11
    )
    base = mix(
        carbon, base, (0.012, 0.012, 0.010, 1),
        "Exhaust carbon", 18
    )

    exposed_metal = mul(sub(1.0, oxide, 8), 0.92, 9)
    metal = add(
        mul(metallic, sub(1.0, loss, 12), 13),
        mul(exposed_metal, loss, 13), 14
    )
    metal = mul(metal, sub(1.0, salt, 10), 15)
    metal = mul(metal, sub(1.0, mul(carbon, 0.88, 12), 13), 16)
    metal = mul(metal, sub(1.0, mul(oily, 0.31, 10), 11), 17)

    rough = add(
        roughness, mul(sub(mottled, 0.5, 3), 0.245, 4), 5
    )
    rough = add(rough, mul(oxide, mul(loss, 0.17, 12), 13), 14)
    wet = remap(broad, 0.22, 0.49, "Wet surface film", 5)
    wet = mul(sub(1.0, wet, 6), 0.095, 7)
    rough = sub(rough, wet, 15)
    rough = sub(rough, mul(oily, 0.19, 9), 16)
    rough = sub(rough, mul(polished, 0.15, 9), 17)
    rough = add(rough, mul(carbon, 0.30, 12), 18)
    rough = mn(mx(rough, 0.100, 19), 0.945, 20)

    relief = add(mul(grain, 0.47, 4), mul(pitting, 0.33, 4), 5)
    scratch_mask = remap(scratches, 0.665, 0.80, "Scuff relief", 5)
    relief = sub(relief, mul(scratch_mask, 0.19, 6), 7)
    relief = sub(relief, mul(loss, 0.49, 12), 13)
    weld_dist = calc(
        'ABSOLUTE', sub(near_edge, 0.0048, 4), 0.0, 5
    )
    weld = sub(
        1.0, remap(weld_dist, 0.0003, 0.0034, "Fine weld toes", 6), 7
    )
    weld = mul(weld, mul(paint, 0.18, 7), 8)
    relief = add(relief, weld, 14)
    relief = add(relief, mul(carbon, mul(fine, 0.18, 8), 13), 15)

    bump = node("ShaderNodeBump", "Coating and steel microrelief", 19)
    bump.inputs["Strength"].default_value = 0.36
    bump.inputs["Distance"].default_value = 0.0016
    links.new(relief, bump.inputs["Height"])

    bsdf = node("ShaderNodeBsdfPrincipled", "Atlantic marine finish", 22)
    output = node("ShaderNodeOutputMaterial", "Surface", 24)
    links.new(base, bsdf.inputs["Base Color"])
    links.new(metal, bsdf.inputs["Metallic"])
    links.new(rough, bsdf.inputs["Roughness"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Mesh construction. Each fabricated solid is closed independently.
# ---------------------------------------------------------------------------

verts = []
faces = []
fdata = []
extras = []
triangles = 0
quality = 1.0

NORMAL_SERVICE = (0.0, 0.0, 0.0)
GREASY = (0.76, 0.0, 0.0)
OILED = (0.40, 0.0, 0.0)
POLISHED = (0.08, 0.0, 1.0)
CARBON = (0.0, 0.92, 0.0)
HEAT = (0.0, 0.225, 0.0)


def point(p):
    verts.append(tuple(p))
    return len(verts) - 1


def points(ps):
    return [point(p) for p in ps]


def face(ids, finish, smooth=False, margin=0,
         detail=None, service=NORMAL_SERVICE):
    global triangles
    ids = tuple(ids)
    faces.append(ids)
    fdata.append((finish, smooth, margin, detail, service))
    triangles += len(ids) - 2


def frame(axis, preferred=None):
    d = V(axis).normalized()
    if preferred is None:
        preferred = X if abs(d.x) < 0.86 else Y
    ref = V(preferred)
    u = ref - d * d.dot(ref)
    if u.length_squared < 1.0e-12:
        ref = Z if abs(d.z) < 0.90 else Y
        u = ref - d * d.dot(ref)
    u.normalize()
    return u, d.cross(u).normalized(), d


def segments(n):
    if n <= 6:
        return n
    minimum = 6 if n <= 10 else 8
    if n >= 24:
        minimum = 12
    return max(minimum, int(round(n * quality / 2.0)) * 2)


def bridge(a, b, finish, smooth=False, margin=0, detail=None,
           reverse=False, service=NORMAL_SERVICE):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        ids = (a[i], a[j], b[j], b[i])
        face(ids[::-1] if reverse else ids,
             finish, smooth, margin, detail, service)


def endcap(ring, finish, reverse=False, detail=None,
           service=NORMAL_SERVICE):
    face(ring[::-1] if reverse else ring,
         finish, False, 0, detail, service)


def circle(c, u, v, radius, n, phase=0.0):
    return points([
        c + radius * (
            u * math.cos(phase + TAU * i / n) +
            v * math.sin(phase + TAU * i / n)
        ) for i in range(n)
    ])


def turn(c, axis, profile, finish, n=16, bands=None,
         preferred=None, phase=0.0, detail=None, fixed=False,
         service=NORMAL_SERVICE, band_service=None):
    c = V(c)
    u, v, d = frame(axis, preferred)
    n = n if fixed else segments(n)
    rings = [
        circle(c + d * t, u, v, r, n, phase)
        for t, r in profile
    ]
    endcap(rings[0], finish, True, detail, service)
    for i in range(len(rings) - 1):
        t0, r0 = profile[i]
        t1, r1 = profile[i + 1]
        material = bands.get(i, finish) if bands else finish
        exposure = band_service.get(i, service) if band_service else service
        radial = abs(t1-t0) > abs(r1-r0) * 0.35
        bridge(
            rings[i], rings[i+1], material,
            radial and n > 6, 2 if radial else 0,
            detail, False, exposure
        )
    endcap(rings[-1], finish, False, detail, service)


def rod(a, b, radius, finish, n=12, detail=None,
        service=NORMAL_SERVICE):
    a, b = V(a), V(b)
    d = b-a
    if d.length < 1.0e-7:
        return
    turn(
        a, d, [(0.0, radius), (d.length, radius)],
        finish, n, detail=detail, service=service
    )


def drum(c, axis, radius, length, finish, n=16,
         bevel=0.0, detail=None, service=NORMAL_SERVICE):
    h = length * 0.5
    b = min(bevel, radius * 0.35, length * 0.32)
    if b > 0.0001:
        profile = [
            (-h, radius-b), (-h+b, radius),
            (h-b, radius), (h, radius-b)
        ]
    else:
        profile = [(-h, radius), (h, radius)]
    turn(
        c, axis, profile, finish, n,
        detail=detail, service=service
    )


def annulus(c, axis, inner, outer, length, finish, n=16,
            detail=None, inside=None, service=NORMAL_SERVICE):
    c = V(c)
    u, v, d = frame(axis)
    n = segments(n)
    h = d * (length * 0.5)
    a = circle(c-h, u, v, outer, n)
    b = circle(c+h, u, v, outer, n)
    ai = circle(c-h, u, v, inner, n)
    bi = circle(c+h, u, v, inner, n)
    bridge(a, b, finish, True, 2, detail, False, service)
    bridge(ai, bi, inside or finish, True, 0, detail, True, service)
    bridge(ai, a, finish, False, 0, detail, False, service)
    bridge(b, bi, finish, False, 0, detail, False, service)


def rect(w, h, cut=0.0):
    a, b = 0.5*w, 0.5*h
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
    return points([V(c) + u*a + v*b for a, b in coords])


def plate(c, u, v, coords, thickness, finish, detail=None,
          service=NORMAL_SERVICE):
    c = V(c)
    u = V(u).normalized()
    v = V(v).normalized()
    axis = u.cross(v).normalized()
    area = sum(
        coords[i][0] * coords[(i+1) % len(coords)][1]
        - coords[(i+1) % len(coords)][0] * coords[i][1]
        for i in range(len(coords))
    )
    if area < 0.0:
        coords = list(reversed(coords))
    a = outline(c-axis*(thickness*0.5), u, v, coords)
    b = outline(c+axis*(thickness*0.5), u, v, coords)
    endcap(a, finish, True, detail, service)
    endcap(b, finish, False, detail, service)
    bridge(a, b, finish, False, 1, detail, False, service)


def beam(a, b, width, height, finish, cut=0.0, preferred=None,
         end_size=None, detail=None, service=NORMAL_SERVICE):
    a, b = V(a), V(b)
    if (b-a).length_squared < 1.0e-12:
        return
    u, v, d = frame(b-a, preferred)
    w2, h2 = end_size if end_size else (width, height)
    ra = outline(a, u, v, rect(width, height, cut))
    rb = outline(b, u, v, rect(w2, h2, cut))
    endcap(ra, finish, True, detail, service)
    endcap(rb, finish, False, detail, service)
    bridge(ra, rb, finish, False, 1, detail, False, service)


def box(c, size, finish, cut=0.0, detail=None,
        service=NORMAL_SERVICE):
    c = V(c)
    sx, sy, sz = size
    beam(
        c-Z*(sz*0.5), c+Z*(sz*0.5),
        sx, sy, finish, cut, X,
        detail=detail, service=service
    )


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
            d = ps[1]-ps[0]
        elif i == len(ps)-1:
            d = ps[-1]-ps[-2]
        else:
            d = ((ps[i]-ps[i-1]).normalized() +
                 (ps[i+1]-ps[i]).normalized())
        tangents.append(d.normalized())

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
    endcap(rings[0], finish, True, detail, service)
    for a, b in zip(rings[:-1], rings[1:]):
        bridge(a, b, finish, True, 0, detail, False, service)
    endcap(rings[-1], finish, False, detail, service)


def hollow_pipe(path, outer, inner, finish, lining, n=24,
                detail=None, service=NORMAL_SERVICE):
    ps, frames = path_frames(path)
    if not ps:
        return
    n = segments(n)
    ro = [
        circle(p, f[0], f[1], outer, n)
        for p, f in zip(ps, frames)
    ]
    ri = [
        circle(p, f[0], f[1], inner, n)
        for p, f in zip(ps, frames)
    ]
    for i in range(len(ps)-1):
        bridge(ro[i], ro[i+1], finish, True, 0, detail, False, service)
        bridge(ri[i], ri[i+1], lining, True, 0, 0.18, True, CARBON)
    bridge(ri[0], ro[0], finish, False, 0, detail, False, service)
    bridge(ro[-1], ri[-1], HOT_STEEL, False, 0, detail, False, CARBON)


def spline(control, steps=3):
    ps = [V(p) for p in control]
    result = []
    for i in range(len(ps)-1):
        a = ps[max(i-1, 0)]
        b, c = ps[i], ps[i+1]
        d = ps[min(i+2, len(ps)-1)]
        for j in range(steps):
            t = j / steps
            t2, t3 = t*t, t*t*t
            result.append(0.5 * (
                2.0*b + (-a+c)*t
                + (2.0*a-5.0*b+4.0*c-d)*t2
                + (-a+3.0*b-3.0*c+d)*t3
            ))
    result.append(ps[-1])
    return result


def eye(c, axis, up, radius, bore, reach, thickness,
        finish, n=16, detail=None, service=NORMAL_SERVICE):
    c = V(c)
    d = V(axis).normalized()
    v = (V(up)-d*d.dot(V(up))).normalized()
    u = v.cross(d).normalized()

    half = max(6, segments(n)//2)
    outer = []
    for i in range(half+1):
        a = PI + PI*i/half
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

    bridge(a, b, finish, False, 1, detail, False, service)
    bridge(ai, bi, BRIGHT, True, 0, detail, True, POLISHED)
    bridge(ai, a, finish, False, 0, detail, False, service)
    bridge(b, bi, finish, False, 0, detail, False, service)


def bolt(c, direction, radius=0.023, length=0.022,
         finish=STEEL, washer=False, detail=None):
    c = V(c)
    d = V(direction).normalized()
    if washer:
        drum(c+d*0.003, d, radius*1.23, 0.008,
             DSTEEL, 10, detail=detail)
        c += d*0.006
    turn(
        c-d*0.0015, d,
        [(0.0, radius), (length*0.76, radius),
         (length, radius*0.80)],
        finish, 6, phase=random.uniform(0.0, PI/3.0),
        detail=detail, fixed=True
    )


def ferrule(p, direction, radius, length, finish=GALV,
            detail=None, service=OILED):
    d = V(direction).normalized()
    turn(
        V(p), d,
        [(-0.004, radius*0.83),
         (0.005, radius),
         (length*0.83, radius),
         (length, radius*0.83)],
        finish, 10, bands={2: STEEL},
        detail=detail, service=service
    )


def defer(priority, fun, *args, **kwargs):
    extras.append((priority, len(extras), fun, args, kwargs))


def radial(c, radius, angle):
    return V(c) + radius*(X*math.cos(angle)+Y*math.sin(angle))


def at_y(a, b, y):
    return V(a).lerp(V(b), (y-a[1])/(b[1]-a[1]))


def arc_shell(c, z0, z1, inner, outer, angle0, angle1,
              finish, n=36, detail=1.0):
    c = V(c)
    count = max(8, segments(n))
    angles = [
        angle0+(angle1-angle0)*i/count for i in range(count+1)
    ]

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
        face((a[i], a[j], b[j], b[i]), finish, True, 2, detail)
        face((ai[i], bi[i], bi[j], ai[j]), DSTEEL, True, 0, 0.18)
        face((ai[i], ai[j], a[j], a[i]), finish, False, 0, detail)
        face((b[i], b[j], bi[j], bi[i]), finish, False, 0, detail)

    face((ai[0], a[0], b[0], bi[0]), finish, False, 1, detail)
    face((a[-1], ai[-1], bi[-1], b[-1]), finish, False, 1, detail)


# ---------------------------------------------------------------------------
# Original ship-space centres and measured fabrication stations.
# ---------------------------------------------------------------------------

A = V((2.88, -9.63, 3.48))
B = V((3.00, -5.10, 5.95))
C = V((3.17, -1.85, 5.21))
D = V((3.17, -1.85, 3.97))

PEDESTAL = V((2.88, -9.63, 0.0))
STACK = V((-3.24, -1.16, 0.0))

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
# Port crane foundation, slew bearing and recessed climbing steps.
# ---------------------------------------------------------------------------

def make_pedestal():
    turn(
        PEDESTAL, Z,
        [(0.005, 0.428), (0.013, 0.445),
         (0.048, 0.445), (0.059, 0.439),
         (0.064, 0.400), (0.155, 0.400),
         (0.181, 0.416), (0.222, 0.420)],
        BUFF_D, 36,
        bands={0: DSTEEL, 1: BUFF_O, 3: BUFF_O},
        detail=1.0
    )

    # Rolled pedestal shell. The shallow recess keeps the step treads
    # inside the original person-contact envelope.
    section = []
    n = segments(36)
    theta = math.radians(22.0)
    for i in range(n+1):
        a = theta+(TAU-2.0*theta)*i/n
        section.append((0.422*math.cos(a), 0.431*math.sin(a)))
    section.extend([
        (0.353, -0.157), (0.335, -0.142),
        (0.335, 0.142), (0.353, 0.157)
    ])

    r0 = outline(PEDESTAL+Z*0.203, X, Y, section)
    r1 = outline(PEDESTAL+Z*3.168, X, Y, section)
    endcap(r0, BUFF_D, True, 0.15)
    endcap(r1, BUFF_D, False, 0.15)

    for i in range(len(section)):
        j = (i+1) % len(section)
        rolled = i < n
        face(
            (r0[i], r0[j], r1[j], r1[i]),
            BUFF if rolled else BUFF_O,
            rolled, 2 if rolled else 1, 1.0
        )

    # Machined slew ring and the heavy cast transition to the boom heel.
    turn(
        PEDESTAL, Z,
        [(3.131, 0.418), (3.152, 0.435),
         (3.204, 0.435), (3.214, 0.421),
         (3.223, 0.415), (3.243, 0.415),
         (3.254, 0.430), (3.303, 0.430),
         (3.324, 0.412), (3.445, 0.393),
         (3.604, 0.365), (3.741, 0.324),
         (3.796, 0.284), (3.810, 0.265)],
        BUFF, 36,
        bands={
            1: BUFF_D, 2: STEEL, 3: GASKET, 4: DSTEEL,
            5: STEEL, 6: BUFF_O, 7: BUFF_D
        },
        detail=0.5,
        band_service={2: GREASY, 3: GREASY, 4: GREASY, 5: OILED}
    )

    for i in range(12):
        a = TAU*(i+0.5)/12
        c = radial(PEDESTAL, 0.421, a)+Z*0.058
        bolt(c, Z, 0.0185, 0.019, STEEL, False, 1.0)

    for i in range(12):
        a = TAU*i/12
        u = X*math.cos(a)+Y*math.sin(a)
        if u.x > 0.90:
            continue
        plate(
            PEDESTAL, u, Z,
            [(0.394, 0.056), (0.439, 0.056),
             (0.437, 0.078), (0.418, 0.174),
             (0.395, 0.192)],
            0.019, BUFF_O, 1.0
        )

    # Five original climbing stations. Each tread has two welded sockets.
    for s in (-1, 1):
        y = -9.63+s*0.150
        beam(
            (3.221, y, 0.481), (3.221, y, 2.157),
            0.026, 0.027, BUFF_D, 0.004, X, detail=1.0
        )
        for z in (0.505, 1.323, 2.125):
            defer(
                1, bolt, (3.235, y, z), X,
                0.013, 0.012, GALV, False, 1.0
            )

    for z in RUNG_LEVELS:
        rung = [
            (3.213, -9.773, z),
            (3.257, -9.773, z),
            (3.280, -9.760, z),
            (3.294, -9.735, z),
            (3.294, -9.525, z),
            (3.280, -9.500, z),
            (3.257, -9.487, z),
            (3.213, -9.487, z)
        ]
        pipe(rung, 0.0165, BRIGHT, 10, 1.0, POLISHED)
        for s in (-1, 1):
            y = -9.63+s*0.143
            drum(
                (3.226, y, z), X, 0.034, 0.042,
                BUFF_O, 12, 0.0035, 1.0
            )

    # Service cover on the inboard quadrant of the cylindrical foundation.
    u = V((-0.885, -0.465, 0)).normalized()
    v = Z.cross(u).normalized()
    c = PEDESTAL+u*0.419+Z*1.020
    plate(c, v, Z, rect(0.216, 0.296, 0.025),
          0.015, BUFF_D, 1.0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = c+u*0.008+v*(sx*0.079)+Z*(sz*0.117)
            defer(1, bolt, p, u, 0.013, 0.011, GALV, False, 1.0)

    for i in range(14):
        a = TAU*(i+0.5)/14
        u = X*math.cos(a)+Y*math.sin(a)
        p = PEDESTAL+u*0.431+Z*3.277
        defer(3, bolt, p, u, 0.014, 0.011, STEEL, False, 0.5)


# ---------------------------------------------------------------------------
# Folded box booms and their original three trunnions.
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
    u, v, d = boom_frame(a, b)
    length = (b-a).length

    # Closed box with face plates beneath the projecting flange lips.
    beam(
        a, b, width-0.090, h0-0.055, finish,
        0.016, u, (width-0.090, h1-0.055)
    )

    for s in (-1, 1):
        p0 = a+v*(s*(h0*0.5-0.016))
        p1 = b+v*(s*(h1*0.5-0.016))
        beam(
            p0, p1, width, 0.038,
            BUFF_L if s > 0 else BUFF_D,
            0.006, u
        )

    for position, size in stations:
        p = at_y(a, b, position[1])
        t = (p-a).length/length
        height = h0+(h1-h0)*t
        for s in (-1, 1):
            c = p+u*(s*(width*0.5-0.024))
            beam(
                c-v*(height*0.5-0.026),
                c+v*(height*0.5-0.026),
                0.059, 0.043, BUFF_O, 0.005, u
            )

            for sign in (-1, 1):
                pos = c+u*(s*0.029)+v*(sign*(height*0.5-0.071))
                defer(
                    5, bolt, pos, u*s,
                    0.013, 0.011, STEEL, False, 0.28
                )

    # Flange end closures and load-spreading doublers.
    for t in (0.064, 0.937):
        p = a.lerp(b, t)
        h = h0+(h1-h0)*t
        for s in (-1, 1):
            pos = p+u*s*(width*0.5-0.042)
            plate(
                pos, d, v,
                [(-0.135, -h*0.36),
                 (0.135, -h*0.36),
                 (0.168, -h*0.20),
                 (0.168, h*0.20),
                 (0.135, h*0.36),
                 (-0.135, h*0.36),
                 (-0.168, h*0.20),
                 (-0.168, -h*0.20)],
                0.018, BUFF_D
            )


def crane_bearing(p, radius, width, cap_radius, detail):
    half = width*0.5
    turn(
        p, X,
        [(-half-0.010, radius*0.83),
         (-half, radius*0.94),
         (-half+0.017, radius),
         (half-0.017, radius),
         (half, radius*0.94),
         (half+0.010, radius*0.83)],
        BUFF_D, 28, detail=detail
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
            STEEL, 20,
            bands={
                0: BUFF_O, 1: BUFF_O, 2: DSTEEL,
                3: DSTEEL, 4: STEEL, 5: GALV
            },
            detail=detail, service=OILED
        )
        for j in range(4):
            a = j*PI/2+PI/4
            loc = c+direction*0.052+(
                Y*math.cos(a)+Z*math.sin(a)
            )*cap_radius*0.66
            bolt(loc, direction, 0.013, 0.012,
                 GALV, False, detail)

        defer(
            2, drum, c+direction*0.054, direction,
            cap_radius*0.30, 0.016, BRONZE,
            12, 0.002, detail, OILED
        )


def make_boom_structure():
    girder(A, B, 0.452, 0.354, 0.400, INNER_STATIONS, BUFF)
    girder(B, C, 0.470, 0.350, 0.340, OUTER_STATIONS, BUFF_L)

    # Inner boom heel doublers.
    for s in (-1, 1):
        plate(
            A+X*(s*0.189), Y, Z,
            [(-0.209, -0.165), (0.041, -0.260),
             (0.797, 0.156), (1.105, 0.411),
             (1.013, 0.535), (0.171, 0.216),
             (-0.196, 0.148)],
            0.038, BUFF_D
        )

        # Twin plates bridge the folding joint without a transverse frame.
        plate(
            B+X*(s*0.196), Y, Z,
            [(-0.650, -0.426), (-0.541, -0.455),
             (0.055, -0.242), (0.602, -0.307),
             (0.637, -0.151), (0.107, 0.128),
             (-0.119, 0.156)],
            0.035, BUFF_O
        )

        plate(
            C+X*(s*0.194), Y, Z,
            [(-0.431, -0.092), (-0.416, 0.193),
             (-0.070, 0.200), (0.116, 0.145),
             (0.175, 0.034), (0.152, -0.115),
             (0.074, -0.184), (-0.090, -0.175)],
            0.035, BUFF_D
        )

    # Heel pin, folding pin and outer head pin.
    for p, radius, width, cap, detail in (
        (A, 0.257, 0.548, 0.116, 0.50),
        (B, 0.252, 0.542, 0.118, 0.28),
        (C, 0.213, 0.492, 0.091, 0.32)
    ):
        crane_bearing(p, radius, width, cap, detail)


# ---------------------------------------------------------------------------
# Double-acting hydraulic actuators with glands, pivots and oil connections.
# ---------------------------------------------------------------------------

def hydraulic(a, b, radius, rod_radius, fraction, compact=False):
    a, b = V(a), V(b)
    d = (b-a).normalized()
    length = (b-a).length
    h = length*fraction
    n = 20 if compact else 24
    collar = radius*0.52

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
        bands={2: BUFF, 3: BUFF_O, 4: STEEL, 5: DSTEEL},
        band_service={4: OILED, 5: GREASY}
    )

    drum(
        a+d*(h+radius*0.022), d, radius*0.84,
        radius*0.15, GASKET, n, service=GREASY
    )
    rod(
        a+d*(h-radius*0.10), b-d*radius*0.21,
        rod_radius, CHROME, n, service=POLISHED
    )

    for p in (a, b):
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
            bands={0: STEEL, 1: DSTEEL, 5: DSTEEL, 6: STEEL},
            service=OILED
        )
        for s in (-1, 1):
            defer(
                2, bolt, p+X*s*radius*1.31, X*s,
                radius*0.285, 0.017, GALV, False, 0.40
            )

    ports = []
    for t in (radius*1.23, h-radius*0.98):
        p = a+d*t
        q = p+X*radius*1.30
        rod(p+X*radius*0.78, q, radius*0.21,
            DSTEEL, 10, service=GREASY)
        drum(
            q, X, radius*0.25, radius*0.26,
            GALV, 10, 0.003, service=OILED
        )
        ports.append(q)
    return ports


def make_hydraulics():
    heel_a, heel_b = HEEL_RAM
    upper_a, upper_b = KNUCKLE_RAM

    heel_ports = hydraulic(heel_a, heel_b, 0.119, 0.059, 0.617)
    upper_ports = hydraulic(upper_a, upper_b, 0.100, 0.045, 0.626, True)

    # Heel cylinder clevises.
    for s in (-1, 1):
        plate(
            heel_a+X*(s*0.147), Y, Z,
            [(-0.122, -0.167), (0.244, -0.167),
             (0.356, 0.122), (0.227, 0.241),
             (-0.164, 0.284)],
            0.036, BUFF_D
        )

        plate(
            heel_b+X*(s*0.145), Y, Z,
            [(-0.153, -0.046), (-0.094, -0.131),
             (0.113, -0.102), (0.302, 0.249),
             (0.119, 0.340), (-0.120, 0.111)],
            0.033, BUFF_O
        )

        for p in (upper_a, upper_b):
            plate(
                p+X*(s*0.122), Y, Z,
                [(-0.162, -0.234), (0.165, -0.234),
                 (0.103, 0.037), (0.050, 0.095),
                 (-0.065, 0.095), (-0.110, 0.029)],
                0.032, BUFF_D
            )

    # Short hydraulic loops between the heel ports and the pedestal.
    for j, port in enumerate(heel_ports):
        if j == 0:
            controls = [
                port,
                port+V((0.046, 0.010, -0.016)),
                (3.119, -9.346, 2.961),
                (3.174, -9.239, 3.004),
                (3.173, -9.177, 3.121),
                (3.135, -9.251, 3.205),
                (3.085, -9.323, 3.222)
            ]
        else:
            controls = [
                port,
                port+V((0.056, 0.022, 0.006)),
                (3.149, -8.841, 3.363),
                (3.183, -8.938, 3.265),
                (3.190, -9.080, 3.174),
                (3.150, -9.222, 3.157),
                (3.093, -9.331, 3.175)
            ]

        ps = spline(controls, 2)
        pipe(ps, 0.0175, HOSE, 8, 0.5)
        ferrule(ps[0], ps[1]-ps[0], 0.027, 0.046)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.029, 0.060)

    # Folding-cylinder hoses return to the upper boom manifold.
    for j, port in enumerate(upper_ports):
        if j == 0:
            controls = [
                port,
                port+V((0.042, 0.005, 0.023)),
                (3.201, -4.814, 6.284),
                (3.222, -4.676, 6.254),
                (3.223, -4.527, 6.159),
                (3.203, -4.493, 6.031),
                (3.169, -4.511, 5.960)
            ]
        else:
            controls = [
                port,
                port+V((0.052, 0.012, 0.018)),
                (3.231, -4.154, 6.101),
                (3.251, -4.231, 6.106),
                (3.247, -4.367, 6.051),
                (3.220, -4.412, 5.966),
                (3.170, -4.439, 5.942)
            ]

        ps = spline(controls, 2)
        pipe(ps, 0.0145, HOSE, 8, 0.28)
        ferrule(ps[0], ps[1]-ps[0], 0.023, 0.046)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.023, 0.050)

    box(
        (3.177, -4.473, 5.920), (0.114, 0.183, 0.112),
        BUFF_D, 0.013, 0.28
    )


# ---------------------------------------------------------------------------
# Flexible hoses, wire leads and original forward service connections.
# ---------------------------------------------------------------------------

def make_boom_lines():
    # The three sagging runs follow the measured underside of the inner arm.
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
        ps = [
            V((r[1]+j*0.067, r[0], r[2+j]))
            for r in stations
        ]
        runs.append(ps)
        pipe(ps, (0.020, 0.021, 0.018)[j],
             HOSE if j != 1 else RUBBER, 10, 0.39)
        for p, q in ((ps[0], ps[1]), (ps[-1], ps[-2])):
            ferrule(p, q-p, 0.030, 0.086, GALV, 0.40)

    for k in (3, 6, 9, 12):
        a, b = runs[0][k], runs[2][k]
        mid = (a+b)*0.5
        support = at_y(A, B, mid.y)
        support.z -= 0.112
        beam(mid, support, 0.047, 0.051, BUFF_D, 0.006, X)

        cross = (b-a).normalized()
        beam(
            a-cross*0.028, b+cross*0.028,
            0.050, 0.054, DSTEEL, 0.005, Y
        )
        for p in (a, b):
            defer(
                3, bolt, p+Y*0.025, Y,
                0.012, 0.011, GALV, False, 0.34
            )

    # A wire lead is secured along the inboard face of the rising boom.
    u, v, d = boom_frame(A, B)
    wire_path = [
        A-u*0.215-v*0.012+d*0.105,
        A-u*0.232-v*0.012+d*0.253
    ]
    for position, size in INNER_STATIONS:
        wire_path.append(at_y(A, B, position[1])-u*0.232-v*0.012)
    wire_path.extend([
        B-u*0.232-v*0.012-d*0.246,
        B-u*0.213-v*0.012-d*0.095
    ])
    pipe(wire_path, 0.014, WIRE, 10, 0.34, POLISHED)

    for p, q in (
        (wire_path[0], wire_path[1]),
        (wire_path[-1], wire_path[-2])
    ):
        ferrule(p, q-p, 0.026, 0.102, STEEL, 0.34)

    for i in range(2, 6):
        p = wire_path[i]
        beam(
            p+u*0.053, p-u*0.015,
            0.048, 0.054, BUFF_O, 0.005, d, detail=0.31
        )

    # Measured outer-arm flexible lines, locally offset onto the boom web.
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
        upper_runs.append(ps)
        pipe(ps, 0.017, HOSE, 8, 0.28)
        ferrule(ps[0], ps[1]-ps[0], 0.026, 0.068)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.026, 0.064)

    for i in (3, 6, 10, 12):
        a, b = upper_runs[0][i], upper_runs[1][i]
        support = at_y(B, C, a.y)
        support.x -= 0.158
        beam(
            support, (a+b)*0.5,
            0.048, 0.056, BUFF_D, 0.005, Y
        )
        beam(
            a+X*0.024-Z*0.017, b-X*0.025+Z*0.017,
            0.046, 0.044, DSTEEL, 0.004, Y
        )


def make_forward_leads():
    # Each row contains one measured longitudinal station and the three
    # independent X/Z positions of the flexible foredeck connections.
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
        start = ps[0] + (ps[0]-ps[1]).normalized()*0.116
        terminal = ps[-1]+(ps[-1]-ps[-2]).normalized()*0.121
        ps = [start]+ps+[terminal]
        paths.append(ps)

        pipe(
            ps, (0.025, 0.026, 0.024)[j],
            (RUBBER, HOSE, HOSE)[j], 12, 0.50
        )

        ferrule(ps[-1], ps[-2]-ps[-1],
                0.0295, 0.105, GALV, 0.50)

        # Compression fittings at the pedestal wall.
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

    for i in (3, 6, 9, 12):
        a, b = paths[0][i], paths[2][i]
        direction = (paths[1][i+1]-paths[1][i-1]).normalized()
        cross = (b-a).normalized()
        normal = direction.cross(cross).normalized()
        for s in (-1, 1):
            beam(
                a-cross*0.031+normal*(s*0.024),
                b+cross*0.031+normal*(s*0.024),
                0.033, 0.013, DSTEEL, 0.0025,
                direction, detail=0.50
            )
        for p, sign in ((a, -1), (b, 1)):
            start = p+cross*sign*0.024-normal*0.032
            end = p+cross*sign*0.024+normal*0.032
            rod(start, end, 0.008, STEEL, 8, 0.50)
            defer(2, bolt, end, normal,
                  0.011, 0.009, GALV, False, 0.50)

    # Retaining clamp immediately behind the original mating ends.
    a, b = paths[0][-2], paths[2][-2]
    d = (paths[1][-1]-paths[1][-2]).normalized()
    transverse = (b-a).normalized()
    normal = d.cross(transverse).normalized()
    for s in (-1, 1):
        beam(
            a-transverse*0.028+normal*(s*0.024),
            b+transverse*0.028+normal*(s*0.024),
            0.039, 0.014, GALV, 0.003,
            d, detail=0.50
        )
    for p, s in ((a, -1), (b, 1)):
        rod(p+transverse*s*0.022-normal*0.032,
            p+transverse*s*0.022+normal*0.032,
            0.008, STEEL, 8, 0.50)


# ---------------------------------------------------------------------------
# The single net-hauling block belongs to the outer crane head at C.
# Its wheel, cheek plates and bearing ends are centred on the original D.
# ---------------------------------------------------------------------------

def hauling_sheave():
    # Solid machined sheave with a double-flared net groove.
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
            services[i] = OILED
        else:
            bands[i] = DSTEEL

    turn(
        D, X, profile, DSTEEL, 40,
        bands=bands, detail=0.50,
        band_service=services
    )

    # The central axle is continuous through wheel, bushes and external caps.
    drum(D, X, 0.132, 0.944, STEEL, 24,
         0.008, 0.50, OILED)

    for s in (-1, 1):
        drum(
            D+X*(s*0.193), X, 0.182, 0.034,
            BRONZE, 24, 0.004, 0.50, GREASY
        )


def block_cheeks():
    # Thick side straps rise into the suspension clevis.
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
            0.081, BUFF_D, 0.50, OILED
        )

        # Load-bearing ribs on each cheek.
        for k in (-1, 1):
            a = D+side*0.262+Y*(k*0.189)+Z*0.100
            b = D+side*0.262+Y*(k*0.066)+Z*0.548
            beam(
                a, b, 0.027, 0.043,
                BUFF_O, 0.004, X, detail=0.50
            )

        # The two large original round side castings.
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
            BUFF, 32,
            bands={
                0: BUFF_D, 1: BUFF_O,
                4: BUFF_D, 5: BUFF_O, 6: BUFF_O,
                7: BUFF_D, 8: DSTEEL, 9: DSTEEL,
                10: STEEL, 11: DSTEEL, 12: STEEL,
                13: STEEL, 14: GALV
            },
            detail=0.50,
            band_service={
                8: GREASY, 9: GREASY, 10: OILED,
                11: GREASY, 12: OILED, 13: OILED
            }
        )

        # Flush axle end at the measured X positions 2.70 and 3.65.
        drum(
            D+side*0.479, side, 0.111, 0.040,
            BUFF_D, 20, 0.006, 0.50, OILED
        )

        bolt(
            D+side*0.499, side, 0.054, 0.025,
            GALV, False, 0.50
        )

        for j in range(8):
            a = TAU*j/8
            p = D+side*0.399+(
                Y*math.cos(a)+Z*math.sin(a)
            )*0.300
            bolt(p, side, 0.022, 0.021, STEEL, False, 0.50)

        for j in range(4):
            a = TAU*(j+0.5)/4
            p = D+side*0.435+(
                Y*math.cos(a)+Z*math.sin(a)
            )*0.181
            defer(
                2, bolt, p, side,
                0.015, 0.015, GALV, False, 0.50
            )

    # Guard spacer above the sheave, clear of the running groove.
    drum(
        D+Z*0.488, X, 0.031, 0.536,
        STEEL, 16, 0.003, 0.50, OILED
    )


def block_suspension():
    # Swivel neck descending from the outer boom's pin.
    turn(
        C, Z,
        [(-0.372, 0.057), (-0.347, 0.066),
         (-0.323, 0.066), (-0.312, 0.051),
         (-0.133, 0.051), (-0.116, 0.086),
         (-0.075, 0.086), (-0.054, 0.074)],
        STEEL, 20,
        bands={
            0: DSTEEL, 1: GALV, 2: DSTEEL,
            3: CHROME, 4: STEEL, 5: BUFF_O, 6: BUFF_D
        },
        detail=0.42, service=OILED,
        band_service={3: POLISHED}
    )

    # Bored transverse padeye. Its bore carries the bow of the shackle.
    eye(
        (3.17, -1.85, 4.766), Y, Z,
        0.094, 0.048, 0.118, 0.068,
        GALV, 20, 0.45, OILED
    )

    pin_center = V((3.17, -1.85, 4.562))
    half = 0.109
    arc_z = 4.665
    shackle = [V((3.17, -1.85-half, pin_center.z))]
    shackle.append(V((3.17, -1.85-half, arc_z)))

    for i in range(1, 13):
        a = PI-PI*i/12
        shackle.append(
            V((3.17, -1.85+half*math.cos(a),
               arc_z+half*math.sin(a)))
        )
    shackle.append(V((3.17, -1.85+half, pin_center.z)))

    pipe(shackle, 0.032, GALV, 12, 0.45, OILED)

    # The forged bow closes onto its own Y-axis pin.
    for s in (-1, 1):
        drum(
            pin_center+Y*s*half, Y, 0.047, 0.061,
            GALV, 16, 0.005, 0.45, OILED
        )

    drum(pin_center, Y, 0.025, 0.333,
         STEEL, 14, 0.003, 0.45, GREASY)
    drum(pin_center-Y*0.172, Y, 0.039,
         0.022, DSTEEL, 12, 0.003, 0.45)
    bolt(pin_center+Y*0.165, Y, 0.036,
         0.023, GALV, False, 0.45)

    # The crosspin yoke bridges the two side cheeks within the block.
    eye(
        pin_center, Y, -Z, 0.071, 0.030,
        0.110, 0.071, STEEL, 16, 0.45, OILED
    )
    beam(
        (2.929, -1.85, 4.478),
        (3.411, -1.85, 4.478),
        0.106, 0.092, BUFF_D, 0.010, Y, detail=0.45
    )

    # Original curved outboard links keep the housing aligned below C.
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

        # Link shoe and bearing keeper at the lower casing.
        p = V((3.17+s*0.398, -1.946, 3.963))
        drum(p, X, 0.052, 0.092,
             STEEL, 14, 0.004, 0.50, OILED)
        bolt(
            p+X*s*0.046, X*s,
            0.027, 0.018, GALV, False, 0.50
        )

        p = V((3.17+s*0.286, -1.880, 4.610))
        drum(p, X, 0.051, 0.098,
             BUFF_D, 14, 0.005, 0.45, OILED)
        bolt(
            p+X*s*0.049, X*s,
            0.025, 0.017, GALV, False, 0.45
        )

        # Flat keeper behind the lower portion of the link.
        plate(
            D+X*(s*0.224), Y, Z,
            [(-0.045, 0.243), (0.071, 0.243),
             (0.074, 0.566), (0.042, 0.651),
             (-0.065, 0.651), (-0.087, 0.566)],
            0.086, BUFF, 0.45
        )


def make_hauling_block():
    hauling_sheave()
    block_cheeks()
    block_suspension()


# ---------------------------------------------------------------------------
# Independent starboard engine exhaust and its original service fittings.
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
        28, detail=detail, service=HEAT if index == 2 else NORMAL_SERVICE
    )

    for s in (-1, 1):
        box(
            c+X*0.182+Y*s*0.025,
            (0.044, 0.027, 0.057),
            DSTEEL, 0.004, detail
        )

    rod(
        c+X*0.196-Y*0.051, c+X*0.196+Y*0.051,
        0.010, STEEL, 8, detail
    )
    bolt(c+X*0.196+Y*0.046, Y,
         0.016, 0.014, GALV, False, detail)
    bolt(c+X*0.196-Y*0.046, -Y,
         0.015, 0.012, GALV, False, detail)


def make_exhaust_body():
    # The original lower end is 35 mm above the ship datum.
    # It seats on the adjoining bulwark foundation.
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
        BUFF, 32,
        bands={
            0: DSTEEL, 1: BUFF_D, 2: BUFF_O, 3: BUFF_D,
            5: BUFF_O, 8: DSTEEL, 9: LAGGING,
            10: GALV, 11: SHIELD, 12: SHIELD,
            13: HOT_STEEL, 14: HOT_STEEL, 15: DSTEEL
        },
        band_service={12: HEAT, 13: HEAT, 14: HEAT, 15: HEAT}
    )

    for i in range(8):
        a = TAU*(i+0.5)/8
        bolt(
            radial(STACK, 0.173, a)+Z*0.076,
            Z, 0.0155, 0.016, GALV, False, 1.0
        )

    for s in (-1, 1):
        plate(
            STACK+Y*(s*0.140)+Z*0.077, X, Z,
            [(-0.068, 0), (0.068, 0),
             (0.045, 0.109), (0.024, 0.166),
             (-0.024, 0.166)],
            0.020, BUFF_D, 1.0
        )

    # Two real-thickness rolled heat-shield sections around the lagging.
    # Their open longitudinal returns meet the original narrow fixing flat.
    gap = math.radians(8.0)
    for z0, z1, finish in (
        (0.651, 1.979, SHIELD),
        (1.981, 3.224, GALV)
    ):
        arc_shell(
            STACK, z0, z1, 0.172, 0.181,
            gap, TAU-gap, finish, 40,
            1.0 if z0 < 2.10 else 0.50
        )

        for a in (gap, TAU-gap):
            p = radial(STACK, 0.177, a)
            rod(
                p+Z*z0, p+Z*z1, 0.0075,
                GALV, 8, 1.0 if z0 < 2.10 else 0.50
            )

    # Ship-facing mounting flat, preserving the measured 0.24 x 0.05 profile.
    box(
        (-3.15, -1.16, 1.94),
        (0.240, 0.050, 2.580),
        BUFF_O, 0.008, 1.0
    )

    for z in (0.730, 1.250, 1.980, 2.620, 3.170):
        bolt(
            (-3.031, -1.160, z), X,
            0.014, 0.012, GALV, False,
            1.0 if z < 2.20 else 0.50
        )

    for i, z in enumerate(STACK_CLAMPS):
        stack_clamp(z, i)

    for z in (0.665, 3.209):
        annulus(
            STACK+Z*z, Z, 0.158, 0.184, 0.024,
            GALV, 28, 1.0 if z < 2.20 else 0.50
        )

    # Heat-shield supports concealed behind the rolled skin.
    for z in (0.682, 1.252, 1.981, 3.196):
        for a in (PI*0.51, PI, PI*1.49):
            p = radial(STACK, 0.167, a)+Z*z
            direction = V((math.cos(a), math.sin(a), 0))
            defer(
                4, drum, p, direction, 0.018,
                0.031, DSTEEL, 10, 0.002, 0.23
            )


def make_exhaust_top():
    # A short offset bend clears the lagged riser.
    # The hollow wall continues to a dark, recessed exhaust throat.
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

    hollow_pipe(
        path, 0.116, 0.103,
        HOT_STEEL, SOOT, 28, 0.40, HEAT
    )

    # A recessed carbon-coated baffle prevents an open view through the stack.
    drum(
        (-3.240, -1.160, 4.178), Z,
        0.107, 0.016, SOOT, 24, 0.0, 0.16, CARBON
    )

    annulus(
        (-3.240, -1.003, 4.823), Z,
        0.101, 0.124, 0.036,
        HOT_STEEL, 28, 0.40, SOOT, CARBON
    )

    annulus(
        (-3.240, -1.003, 4.590), Z,
        0.113, 0.123, 0.038,
        HOT_STEEL, 24, 0.40, SOOT, HEAT
    )

    # Hinged, slightly lifted rain flap in its parked position.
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
        HOT_STEEL, 28,
        bands={0: DSTEEL, 1: HOT_STEEL, 2: SHIELD},
        detail=0.40, service=HEAT
    )

    # Narrow stiffening strap and paired hinge ears.
    beam(
        hinge+along*0.013+normal*0.009,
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

        drum(
            hinge+X*(s*0.054), X,
            0.022, 0.040, DSTEEL, 12,
            0.003, 0.40, HEAT
        )

    rod(hinge-X*0.092, hinge+X*0.092,
        0.011, GALV, 10, 0.40, OILED)

    for s in (-1, 1):
        bolt(
            hinge+X*s*0.090, X*s,
            0.014, 0.012, STEEL, False, 0.40
        )

    # Compact counterweight on the hinge side of the flap.
    beam(
        hinge-along*0.010, hinge-along*0.065,
        0.033, 0.018, HOT_STEEL, 0.003, X,
        detail=0.40, service=HEAT
    )
    drum(
        hinge-along*0.061, X, 0.023, 0.075,
        HOT_STEEL, 12, 0.003, 0.40, HEAT
    )


def make_stack_floodlight():
    # Original short horizontal support and five-lens worklight at the
    # aft face of the stack. All lenses are opaque Principled surfaces.
    rod(
        (-3.240, -1.151, 3.710),
        (-3.240, -0.472, 3.710),
        0.039, BUFF_O, 16, 0.50
    )

    drum(
        (-3.240, -0.989, 3.710), Y,
        0.068, 0.044, BUFF_D, 18, 0.005, 0.50
    )

    plate(
        (-3.240, -0.974, 3.691), Y, Z,
        [(-0.043, 0.027), (0.198, 0.027),
         (0.183, -0.018), (-0.032, -0.123)],
        0.036, BUFF_D, 0.50
    )

    box(
        (-3.240, -0.676, 3.550),
        (0.457, 0.124, 0.178), LAMP, 0.014, 0.50
    )
    box(
        (-3.240, -0.615, 3.550),
        (0.458, 0.020, 0.174), DSTEEL, 0.009, 0.50
    )

    for s in (-1, 1):
        x = -3.24+s*0.192
        plate(
            (x, -0.670, 3.550), Y, Z,
            [(-0.060, 0.027), (0.045, 0.027),
             (0.045, 0.159), (0.012, 0.183),
             (-0.034, 0.168)],
            0.020, GALV, 0.50
        )
        beam(
            (-3.240, -0.671, 3.711),
            (x, -0.671, 3.711),
            0.034, 0.032, GALV, 0.004, Y, detail=0.50
        )
        bolt(
            (x+s*0.011, -0.671, 3.614), X*s,
            0.017, 0.014, STEEL, False, 0.50
        )

    positions = (-3.410, -3.330, -3.240, -3.160, -3.080)
    for x in positions:
        c = V((x, -0.601, 3.550))
        turn(
            c, Y,
            [(-0.010, 0.039),
             (-0.003, 0.041),
             (0.010, 0.041),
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

    # Welded wire impact cage anchored into the housing.
    for z in (3.487, 3.613):
        pipe(
            [(-3.461, -0.606, z),
             (-3.461, -0.570, z),
             (-3.450, -0.561, z),
             (-3.030, -0.561, z),
             (-3.019, -0.570, z),
             (-3.019, -0.606, z)],
            0.006, GALV, 6, 0.50
        )

    for x in (-3.453, -3.370, -3.285, -3.200, -3.120, -3.027):
        pipe(
            [(x, -0.605, 3.478),
             (x, -0.566, 3.478),
             (x, -0.555, 3.491),
             (x, -0.555, 3.609),
             (x, -0.566, 3.622),
             (x, -0.605, 3.622)],
            0.0055, GALV, 6, 0.50
        )

    # Short sealed electrical lead follows the existing support.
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


# ---------------------------------------------------------------------------
# Secondary fabrication details, added by visibility within the hard budget.
# ---------------------------------------------------------------------------

def additional_fittings():
    for i, z in enumerate(RUNG_LEVELS):
        for side in (-1, 1):
            y = -9.63+side*0.143
            defer(
                2, drum, (3.246, y, z), X,
                0.023, 0.013, STEEL, 10, 0.002, 1.0, POLISHED
            )

    # Bolt heads at the plate seams of the lagging shield.
    for z in (0.715, 1.045, 1.530, 1.830, 2.190, 2.570, 2.970, 3.138):
        for sign in (-1, 1):
            a = sign*math.radians(16.0)
            direction = X*math.cos(a)+Y*math.sin(a)
            p = STACK+direction*0.180+Z*z
            defer(
                1, bolt, p, direction, 0.010, 0.009,
                GALV, False, 1.0 if z < 2.2 else 0.50
            )

    for p, radius, width in (
        (A, 0.257, 0.548),
        (B, 0.252, 0.542),
        (C, 0.213, 0.492)
    ):
        for s in (-1, 1):
            c = p+X*s*(width*0.5+0.013)
            for i in range(6):
                a = TAU*(i+0.5)/6
                q = c+(Y*math.cos(a)+Z*math.sin(a))*radius*0.728
                defer(
                    4, bolt, q, X*s,
                    0.013, 0.012, STEEL, False,
                    0.50 if p.z < 4 else 0.28
                )

    # Retaining straps over the short boom hoses.
    for x, y, z in (
        (3.163, -9.182, 3.097),
        (3.166, -9.078, 3.175),
        (3.215, -4.535, 6.151),
        (3.242, -4.364, 6.053)
    ):
        defer(
            5, drum, (x, y, z), Y, 0.022,
            0.032, GALV, 10, 0.002, 0.35
        )

    # Guard fasteners on the lamp frame.
    for x in (-3.447, -3.033):
        for z in (3.482, 3.618):
            defer(
                3, bolt, (x, -0.604, z), Y,
                0.010, 0.010, GALV, False, 0.50
            )

    # Bearing grease plugs are separate machined solids.
    for s in (-1, 1):
        side = X*s
        p = D+side*0.420+Y*0.152+Z*0.074
        defer(
            3, drum, p, side,
            0.021, 0.027, BRONZE, 10, 0.003, 0.50, GREASY
        )

    # Collar fasteners around the pedestal's upper transition.
    for i in range(16):
        a = TAU*i/16
        u = X*math.cos(a)+Y*math.sin(a)
        c = PEDESTAL+u*0.426+Z*3.178
        defer(
            6, bolt, c, u,
            0.012, 0.011, GALV, False, 0.50
        )


def construct(q):
    global triangles, quality
    quality = q
    triangles = 0
    verts.clear()
    faces.clear()
    fdata.clear()
    extras.clear()
    random.seed(SEED)

    # The only positive-X assembly is the folding crane.
    make_pedestal()
    make_boom_structure()
    make_hydraulics()
    make_boom_lines()
    make_forward_leads()
    make_hauling_block()

    # The only negative-X assembly is the independent exhaust stack.
    make_exhaust_body()
    make_exhaust_top()
    make_stack_floodlight()

    additional_fittings()


# Select the highest feasible radial resolution. Silhouette geometry and
# complete mechanical assemblies always precede optional secondary fasteners.
for q in (
    1.30, 1.25, 1.20, 1.15, 1.10, 1.05, 1.00,
    0.96, 0.92, 0.88, 0.84, 0.80, 0.76, 0.72,
    0.68, 0.64, 0.60, 0.56, 0.52, 0.48, 0.44, 0.40
):
    construct(q)
    if triangles <= LIMIT-1050:
        break

if triangles > LIMIT:
    raise RuntimeError("HeronGantry primary geometry exceeds 30000 triangles")

for priority, order_index, fun, args, kwargs in sorted(
    extras, key=lambda item: (item[0], item[1])
):
    if triangles >= LIMIT-11:
        break
    nv, nf, nt = len(verts), len(faces), triangles
    fun(*args, **kwargs)
    if triangles > LIMIT:
        del verts[nv:]
        del faces[nf:]
        del fdata[nf:]
        triangles = nt

# Ensure the open working deck remains completely free of transverse members.
# The forward lead terminals are the innermost points on the port assembly.
for p in verts:
    if -2.85 < p[0] < 1.40:
        raise RuntimeError("Unexpected geometry crossing the working deck")


# ---------------------------------------------------------------------------
# One ship-space mesh. Preserve face metadata through the normal pass.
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

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Each separately fabricated shell has real thickness and closed ends.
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
mesh.attributes.new(name="margins", type='FLOAT_COLOR', domain='CORNER')

detail_attr = mesh.attributes["detail"]
coat_attr = mesh.attributes["coat"]
finish_attr = mesh.attributes["finish"]
service_attr = mesh.attributes["service"]
margin_attr = mesh.attributes["margins"]

details = []
coats = []
finishes = []
services = []
margins = [0.5]*(4*len(mesh.loops))
smooth_flags = []

for poly in mesh.polygons:
    src = source_order[poly.index]
    specification, smooth, margin_mode, override, exposure = fdata[src]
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

    details.append(importance)
    coats.extend((rgb[0], rgb[1], rgb[2], 1.0))
    finishes.extend((metal, rough, paint))
    services.extend(exposure)
    smooth_flags.append(smooth)

    if margin_mode and poly.loop_total == 4:
        indices = list(poly.vertices)
        coords = [mesh.vertices[i].co.copy() for i in indices]
        original = faces[src]

        # Axial surfaces only receive wear at the actual circular boundaries.
        # Facet boundaries along rolled steel remain continuous.
        if margin_mode == 2:
            allowed = {
                frozenset((original[0], original[1])),
                frozenset((original[2], original[3]))
            }
        else:
            allowed = None

        for j in range(4):
            k = (j+1) % 4
            if allowed is not None:
                if frozenset((indices[j], indices[k])) not in allowed:
                    continue

            edge = coords[k]-coords[j]
            length = edge.length
            if length < 1.0e-8:
                continue

            for corner in range(4):
                distance = edge.cross(coords[corner]-coords[j]).length/length
                index = 4*(poly.loop_start+corner)+j
                margins[index] = min(0.5, distance)

detail_attr.data.foreach_set("value", details)
coat_attr.data.foreach_set("color", coats)
finish_attr.data.foreach_set("vector", finishes)
service_attr.data.foreach_set("vector", services)
margin_attr.data.foreach_set("color", margins)
mesh.polygons.foreach_set("use_smooth", smooth_flags)

# Preserve sharp fabrication edges while smoothing the rolled pipe,
# sheave, hydraulic rods, hoses and turned bearing components.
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
cos_limit = math.cos(math.radians(52.0))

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

# Retain the vessel's original datum and orientation.
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
