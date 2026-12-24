import bpy
import bmesh
import math
import random
from mathutils import Vector

# HeronGantry
# Ship coordinates, metres. The deck datum and the original ship origin are retained.

SEED = 184603
random.seed(SEED)

V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))
PI = math.pi
TAU = 2.0 * PI
LIMIT = 30000

# Linear base colour, metallic, roughness, painted-surface wear response.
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
RUBBER = ((0.012, 0.016, 0.017), 0.015, 0.575, 0.00)
HOSE = ((0.018, 0.022, 0.021), 0.025, 0.485, 0.00)
GASKET = ((0.009, 0.011, 0.012), 0.010, 0.645, 0.00)
BRONZE = ((0.235, 0.136, 0.047), 0.73, 0.365, 0.00)
GLASS = ((0.180, 0.214, 0.205), 0.125, 0.315, 0.00)
LAMP = ((0.112, 0.126, 0.119), 0.550, 0.435, 0.00)

# ---------------------------------------------------------------------------
# One bakeable surface. All spatial texture fields use the ship's coordinates.
# The mesh carries fabrication data in addition to the requested detail field.
# ---------------------------------------------------------------------------

def make_material():
    mat = bpy.data.materials.new("HeronGantry_AtlanticService")
    mat.use_nodes = True
    mat.diffuse_color = (*BUFF[0], 1.0)
    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links

    def node(kind, name, x, y):
        n = nodes.new(kind)
        n.name = name
        n.label = name
        n.location = (x, y)
        return n

    def plug(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def calc(op, a, b, x, y, name=None, clamp=False):
        n = node("ShaderNodeMath", name or op, x, y)
        n.operation = op
        plug(n.inputs[0], a)
        plug(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b, x, y):
        return calc("ADD", a, b, x, y)

    def sub(a, b, x, y):
        return calc("SUBTRACT", a, b, x, y)

    def mul(a, b, x, y):
        return calc("MULTIPLY", a, b, x, y)

    def minimum(a, b, x, y):
        return calc("MINIMUM", a, b, x, y)

    def maximum(a, b, x, y):
        return calc("MAXIMUM", a, b, x, y)

    def remap(a, lo, hi, x, y, name):
        n = node("ShaderNodeMapRange", name, x, y)
        n.clamp = True
        n.interpolation_type = 'SMOOTHERSTEP'
        plug(n.inputs["Value"], a)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs["Result"]

    def mix(f, a, b, x, y, name):
        n = node("ShaderNodeMixRGB", name, x, y)
        n.blend_type = 'MIX'
        plug(n.inputs[0], f)
        plug(n.inputs[1], a)
        plug(n.inputs[2], b)
        return n.outputs[0]

    def tint(a, b, x, y, name):
        n = node("ShaderNodeMixRGB", name, x, y)
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        plug(n.inputs[1], a)
        plug(n.inputs[2], b)
        return n.outputs[0]

    def attr(name, x, y):
        n = node("ShaderNodeAttribute", name, x, y)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n

    def split(a, x, y, name):
        n = node("ShaderNodeSeparateXYZ", name, x, y)
        plug(n.inputs[0], a)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def scale_vector(a, xyz, x, y):
        n = node("ShaderNodeVectorMath", "Directional grain", x, y)
        n.operation = 'MULTIPLY'
        plug(n.inputs[0], a)
        n.inputs[1].default_value = xyz
        return n.outputs[0]

    def noise(a, scale, detail, rough, distortion, x, y, name):
        n = node("ShaderNodeTexNoise", name, x, y)
        n.noise_dimensions = '3D'
        plug(n.inputs["Vector"], a)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    tex = node("ShaderNodeTexCoord", "Ship coordinates", -2600, 720)
    co = tex.outputs["Object"]
    px, py, pz = split(co, -2360, 1070, "Deck datum")
    coat = attr("coat", -2400, 1520)
    specification = attr("finish", -2400, 1340)
    metallic, roughness, paint = split(
        specification.outputs["Vector"], -2160, 1360, "Surface specification"
    )
    edges = attr("margins", -2420, -650)
    e0, e1, e2 = split(edges.outputs["Vector"], -2190, -630, "Plate margins")
    e3 = edges.outputs["Alpha"]
    near_edge = minimum(
        minimum(e0, e1, -1970, -570),
        minimum(e2, e3, -1970, -750),
        -1760, -650
    )

    broad = noise(co, 1.36, 4.3, 0.65, 0.24, -2160, 850, "Repainted areas")
    mottled = noise(co, 8.7, 5.0, 0.68, 0.21, -2160, 600, "Oxidation")
    pitting = noise(co, 47.0, 4.0, 0.72, 0.12, -2160, 350, "Pitting")
    grain = noise(co, 276.0, 2.3, 0.65, 0.06, -2160, 100, "Paint tooth")
    vertical_co = scale_vector(co, (9.8, 9.8, 0.72), -2410, -120)
    streak = noise(vertical_co, 3.1, 4.0, 0.63, 0.24,
                   -2160, -150, "Rain and oxide runs")
    scratch_co = scale_vector(co, (0.32, 3.7, 12.0), -2410, -370)
    scratches = noise(scratch_co, 24.0, 2.4, 0.62, 0.09,
                      -2160, -390, "Fine abrasion")

    deck_dirt = sub(1.0, remap(pz, 0.07, 1.14, -1950, 1090,
                                "Splash zone"), -1740, 1090)
    patch = remap(broad, 0.39, 0.67, -1870, 890, "Chalked repairs")
    patina = mix(patch, (0.83, 0.84, 0.82, 1),
                 (1.12, 1.10, 1.055, 1), -1640, 875, "Old paint variation")
    base = tint(coat.outputs["Color"], patina, -1380, 1040, "Uneven coats")
    variation = mix(mottled, (0.81, 0.83, 0.81, 1),
                    (1.15, 1.14, 1.12, 1), -1620, 665, "Surface bloom")
    base = tint(base, variation, -1160, 1030, "Service finish")

    edge_width = add(
        0.0026, mul(pitting, 0.014, -1730, -370), -1500, -350
    )
    edge_ratio = calc("DIVIDE", near_edge, edge_width, -1270, -490)
    edge_mask = sub(1.0, remap(edge_ratio, 0.12, 1.22, -1050, -490,
                               "Worn arrises"), -830, -490)
    edge_mask = mul(edge_mask, paint, -610, -490)
    chip_field = add(mul(mottled, 0.55, -1510, 410),
                     mul(pitting, 0.45, -1510, 265), -1270, 375)
    chip_islands = remap(chip_field, 0.675, 0.805, -1040, 350,
                         "Isolated paint loss")
    edge_chips = mul(edge_mask, remap(pitting, 0.285, 0.605, -820, -270,
                                      "Broken edges"), -380, -330)
    loss = maximum(mul(chip_islands, paint, -600, 300),
                   edge_chips, -150, 160)

    rust_field = add(mul(mottled, 0.54, -1440, 65),
                     mul(streak, 0.46, -1440, -105), -1200, 10)
    rust_field = add(rust_field, mul(deck_dirt, 0.105, -1460, 1280),
                     -925, 40)
    oxide = remap(rust_field, 0.505, 0.735, -670, 30, "Steel oxidation")
    oxide_col = mix(pitting, (0.055, 0.017, 0.006, 1),
                    (0.257, 0.078, 0.020, 1), -420, 10, "Oxide depth")
    raw_steel = mix(grain, (0.133, 0.145, 0.147, 1),
                    (0.385, 0.406, 0.405, 1), -420, -150, "Chafed steel")
    exposed = mix(oxide, raw_steel, oxide_col, -160, -70, "Exposed substrate")
    undercoat_mask = mul(
        paint, remap(chip_field, 0.627, 0.711, -790, 515,
                     "Primer showing"), -565, 505
    )
    base = mix(undercoat_mask, base, (0.185, 0.067, 0.034, 1),
               -325, 930, "Red oxide primer")
    base = mix(loss, base, exposed, 40, 915, "Edge and impact wear")

    run_mask = remap(streak, 0.60, 0.755, -1150, -860, "Rust streaks")
    run_mask = mul(run_mask, remap(mottled, 0.425, 0.655, -1150, -1030,
                                   "Run origins"), -900, -860)
    run_mask = mul(run_mask, mul(paint, 0.39, -870, -1130), -600, -875)
    base = mix(run_mask, base, (0.118, 0.037, 0.012, 1),
               290, 900, "Washed-down rust")
    salt_field = add(mul(broad, 0.41, -940, 750),
                     mul(pitting, 0.59, -930, 620), -700, 735)
    salt = remap(salt_field, 0.585, 0.745, -445, 725, "Salt residue")
    salt = mul(salt, add(0.045, mul(paint, 0.16, -230, 620),
                         -10, 635), 210, 650)
    base = mix(salt, base, (0.535, 0.514, 0.414, 1),
               540, 900, "Salt bloom")
    dirt = mul(deck_dirt, remap(broad, 0.235, 0.70, 80, 1270,
                                "Boot and bilge dirt"), 320, 1300)
    dirt = mul(dirt, 0.49, 550, 1260)
    base = mix(dirt, base, (0.026, 0.027, 0.018, 1),
               790, 900, "Deck grime")

    exposed_metal = mul(sub(1.0, oxide, 70, -130), 0.92, 310, -125)
    met = add(mul(metallic, sub(1.0, loss, 90, 100), 340, 135),
              mul(exposed_metal, loss, 535, -90), 770, 90)
    met = mul(met, sub(1.0, salt, 555, 160), 990, 110)

    rough_delta = mul(sub(mottled, 0.5, 15, 420), 0.245, 245, 445)
    rough = add(roughness, rough_delta, 480, 450)
    rough = add(rough, mul(oxide, mul(loss, 0.17, 280, 270),
                           500, 285), 730, 440)
    wet = remap(broad, 0.22, 0.49, 260, -350, "Dry versus wet film")
    wet = mul(sub(1.0, wet, 495, -320), 0.09, 740, -315)
    rough = sub(rough, wet, 990, 440)
    rough = maximum(rough, 0.105, 1220, 430)

    fine_relief = add(mul(grain, 0.47, -200, -670),
                      mul(pitting, 0.33, -200, -820), 50, -695)
    scratch_mask = remap(scratches, 0.665, 0.80, -430, -1080,
                         "Dragged scratches")
    fine_relief = sub(fine_relief, mul(scratch_mask, 0.19, 40, -985),
                      290, -700)
    fine_relief = sub(fine_relief, mul(loss, 0.49, 285, -865),
                      530, -700)
    weld_dist = sub(near_edge, 0.0048, 35, -1260)
    weld_dist = calc("ABSOLUTE", weld_dist, 0.0, 265, -1260)
    weld = sub(1.0, remap(weld_dist, 0.0003, 0.0034, 505, -1240,
                          "Fine weld toes"), 750, -1230)
    weld = mul(weld, mul(paint, 0.18, 490, -1060), 975, -1110)
    fine_relief = add(fine_relief, weld, 1000, -700)
    bump = node("ShaderNodeBump", "Coating and steel microrelief", 1260, -520)
    bump.inputs["Strength"].default_value = 0.36
    bump.inputs["Distance"].default_value = 0.0016
    links.new(fine_relief, bump.inputs["Height"])

    bsdf = node("ShaderNodeBsdfPrincipled", "Marine finish", 1570, 790)
    output = node("ShaderNodeOutputMaterial", "Surface", 1930, 790)
    links.new(base, bsdf.inputs["Base Color"])
    links.new(met, bsdf.inputs["Metallic"])
    links.new(rough, bsdf.inputs["Roughness"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Closed, independently fabricated solids, assembled directly into one mesh.
# Every loop is wound around its positive extrusion axis.
# ---------------------------------------------------------------------------

verts = []
faces = []
fdata = []
triangles = 0
extras = []
quality = 1.0

def point(p):
    verts.append(tuple(p))
    return len(verts) - 1

def points(ps):
    return [point(p) for p in ps]

def face(ids, finish, smooth=False, margin=0, detail=None):
    global triangles
    ids = tuple(ids)
    faces.append(ids)
    fdata.append((finish, smooth, margin, detail))
    triangles += len(ids) - 2

def frame(axis, preferred=None):
    d = V(axis).normalized()
    if preferred is None:
        preferred = X if abs(d.x) < 0.86 else Y
    u = V(preferred) - d * d.dot(V(preferred))
    if u.length_squared < 1.0e-10:
        ref = Z if abs(d.z) < 0.90 else Y
        u = ref - d * d.dot(ref)
    u.normalize()
    return u, d.cross(u).normalized(), d

def segments(n):
    if n <= 8:
        return n
    return max(8, int(round(n * quality / 2.0)) * 2)

def bridge(a, b, finish, smooth=False, margin=0, detail=None, reverse=False):
    count = len(a)
    for i in range(count):
        j = (i + 1) % count
        ids = (a[i], a[j], b[j], b[i])
        face(ids[::-1] if reverse else ids, finish, smooth, margin, detail)

def endcap(ring, finish, reverse=False, detail=None):
    face(ring[::-1] if reverse else ring, finish, False, 0, detail)

def circle(c, u, v, r, n, phase=0.0):
    return points([
        c + r * (u * math.cos(phase + TAU * i / n)
                 + v * math.sin(phase + TAU * i / n))
        for i in range(n)
    ])

def turn(c, axis, profile, finish, n=16, bands=None,
         preferred=None, phase=0.0, detail=None, fixed=False):
    c = V(c)
    u, v, d = frame(axis, preferred)
    n = n if fixed else segments(n)
    rings = [circle(c + d * t, u, v, r, n, phase) for t, r in profile]
    endcap(rings[0], finish, True, detail)
    for i in range(len(rings) - 1):
        t0, r0 = profile[i]
        t1, r1 = profile[i + 1]
        material = bands.get(i, finish) if bands else finish
        axial = abs(t1 - t0) > abs(r1 - r0) * 0.48
        bridge(rings[i], rings[i + 1], material,
               axial and n > 8, 2 if axial else 0, detail)
    endcap(rings[-1], finish, False, detail)

def rod(a, b, radius, finish, n=12, detail=None):
    a, b = V(a), V(b)
    d = b - a
    if d.length < 1.0e-6:
        return
    turn(a, d, [(0.0, radius), (d.length, radius)],
         finish, n, detail=detail)

def drum(c, axis, radius, length, finish, n=16, bevel=0.0,
         detail=None):
    half = length * 0.5
    b = min(bevel, radius * 0.35, length * 0.32)
    if b > 0.0001:
        profile = [(-half, radius - b), (-half + b, radius),
                   (half - b, radius), (half, radius - b)]
    else:
        profile = [(-half, radius), (half, radius)]
    turn(c, axis, profile, finish, n, detail=detail)

def annulus(c, axis, inner, outer, length, finish, n=16, detail=None):
    c = V(c)
    u, v, d = frame(axis)
    n = segments(n)
    h = d * (length * 0.5)
    a = circle(c - h, u, v, outer, n)
    b = circle(c + h, u, v, outer, n)
    ai = circle(c - h, u, v, inner, n)
    bi = circle(c + h, u, v, inner, n)
    bridge(a, b, finish, True, 2, detail)
    bridge(ai, bi, finish, True, 0, detail, True)
    bridge(ai, a, finish, False, 0, detail)
    bridge(b, bi, finish, False, 0, detail)

def rect(w, h, cut=0.0):
    a, b = 0.5 * w, 0.5 * h
    cut = min(cut, a * 0.76, b * 0.76)
    if cut <= 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [
        (-a + cut, -b), (a - cut, -b),
        (a, -b + cut), (a, b - cut),
        (a - cut, b), (-a + cut, b),
        (-a, b - cut), (-a, -b + cut)
    ]

def outline(c, u, v, coords):
    return points([V(c) + u * a + v * b for a, b in coords])

def plate(c, u, v, coords, thickness, finish, detail=None):
    c = V(c)
    u = V(u).normalized()
    v = V(v).normalized()
    axis = u.cross(v).normalized()
    area = sum(coords[i][0] * coords[(i + 1) % len(coords)][1]
               - coords[(i + 1) % len(coords)][0] * coords[i][1]
               for i in range(len(coords)))
    if area < 0.0:
        coords = list(reversed(coords))
    a = outline(c - axis * (thickness * 0.5), u, v, coords)
    b = outline(c + axis * (thickness * 0.5), u, v, coords)
    endcap(a, finish, True, detail)
    endcap(b, finish, False, detail)
    bridge(a, b, finish, False, 1, detail)

def beam(a, b, width, height, finish, cut=0.0,
         preferred=None, end_size=None, detail=None):
    a, b = V(a), V(b)
    u, v, d = frame(b - a, preferred)
    w2, h2 = end_size if end_size else (width, height)
    ca = rect(width, height, cut)
    cb = rect(w2, h2, cut)
    ra = outline(a, u, v, ca)
    rb = outline(b, u, v, cb)
    endcap(ra, finish, True, detail)
    endcap(rb, finish, False, detail)
    bridge(ra, rb, finish, False, 1, detail)

def box(c, size, finish, cut=0.0, detail=None):
    c = V(c)
    sx, sy, sz = size
    beam(c - Z * (sz * 0.5), c + Z * (sz * 0.5),
         sx, sy, finish, cut, X, detail=detail)

def pipe(path, radius, finish, n=8, detail=None):
    ps = []
    for p in path:
        p = V(p)
        if not ps or (p - ps[-1]).length > 0.00001:
            ps.append(p)
    if len(ps) < 2:
        return
    tangents = []
    for i in range(len(ps)):
        if i == 0:
            d = ps[1] - ps[0]
        elif i == len(ps) - 1:
            d = ps[-1] - ps[-2]
        else:
            d = (ps[i] - ps[i - 1]).normalized() + \
                (ps[i + 1] - ps[i]).normalized()
        tangents.append(d.normalized())
    n = segments(n)
    u, v, d = frame(tangents[0])
    rings = []
    for i, p in enumerate(ps):
        if i:
            q = tangents[i - 1].rotation_difference(tangents[i])
            u = q @ u
            u = (u - tangents[i] * u.dot(tangents[i])).normalized()
            v = tangents[i].cross(u).normalized()
        rings.append(circle(p, u, v, radius, n))
    endcap(rings[0], finish, True, detail)
    for a, b in zip(rings[:-1], rings[1:]):
        bridge(a, b, finish, True, 0, detail)
    endcap(rings[-1], finish, False, detail)

def spline(control, steps=3):
    ps = [V(p) for p in control]
    result = []
    for i in range(len(ps) - 1):
        a = ps[max(i - 1, 0)]
        b, c = ps[i], ps[i + 1]
        d = ps[min(i + 2, len(ps) - 1)]
        for j in range(steps):
            t = j / steps
            t2, t3 = t * t, t * t * t
            result.append(0.5 * (
                2.0 * b + (-a + c) * t
                + (2.0 * a - 5.0 * b + 4.0 * c - d) * t2
                + (-a + 3.0 * b - 3.0 * c + d) * t3
            ))
    result.append(ps[-1])
    return result

def eye(c, axis, up, radius, bore, reach, thickness,
        finish, n=12, detail=None):
    c = V(c)
    d = V(axis).normalized()
    v = (V(up) - d * d.dot(V(up))).normalized()
    u = v.cross(d).normalized()
    half = max(5, segments(n) // 2)
    outer = []
    for i in range(half + 1):
        a = PI + PI * i / half
        outer.append((radius * math.cos(a), radius * math.sin(a)))
    outer.extend([(radius * 0.94, reach),
                  (-radius * 0.94, reach)])
    inner = []
    for x, y in outer:
        r = math.sqrt(x*x + y*y)
        inner.append((bore * x / r, bore * y / r))
    h = d * (0.5 * thickness)
    a = outline(c - h, u, v, outer)
    b = outline(c + h, u, v, outer)
    ai = outline(c - h, u, v, inner)
    bi = outline(c + h, u, v, inner)
    bridge(a, b, finish, False, 1, detail)
    bridge(ai, bi, STEEL, True, 0, detail, True)
    bridge(ai, a, finish, False, 0, detail)
    bridge(b, bi, finish, False, 0, detail)

def bolt(c, direction, radius=0.023, length=0.022,
         finish=STEEL, washer=False, detail=None):
    c = V(c)
    d = V(direction).normalized()
    if washer:
        drum(c + d * 0.003, d, radius * 1.24, 0.008,
             DSTEEL, 10, detail=detail)
        c += d * 0.006
    turn(c - d * 0.0015, d,
         [(0, radius), (length * 0.76, radius),
          (length, radius * 0.80)],
         finish, 6, phase=random.uniform(0, PI / 3.0),
         detail=detail, fixed=True)

def ferrule(p, direction, radius, length, finish=GALV, detail=None):
    d = V(direction).normalized()
    turn(V(p), d, [
        (-0.004, radius * 0.86),
        (0.005, radius),
        (length * 0.81, radius),
        (length, radius * 0.83)
    ], finish, 10, bands={2: STEEL}, detail=detail)

def defer(priority, fun, *args, **kwargs):
    extras.append((priority, len(extras), fun, args, kwargs))

def at_y(a, b, y):
    return V(a).lerp(V(b), (y - a[1]) / (b[1] - a[1]))

def radial(c, radius, angle):
    return V(c) + radius * (X * math.cos(angle) + Y * math.sin(angle))

# Major pin centres retained from the original assembly.
A = V((2.88, -9.63, 3.48))
B = V((3.00, -5.10, 5.95))
C = V((3.17, -1.85, 5.21))
D = V((3.17, -1.85, 3.97))
P = V((-3.24, -1.16, 3.97))
K = V((-2.73, -1.85, 3.97))
T = V((-2.73, -5.10, 5.95))

def make_foundations():
    # Cylindrical forward kingpost. The ladder is recessed into its outboard face.
    center = V((2.88, -9.63, 0.0))
    turn(center, Z, [
        (0.000, 0.439), (0.009, 0.447),
        (0.049, 0.447), (0.061, 0.435),
        (0.066, 0.400), (0.164, 0.400),
        (0.199, 0.419), (0.245, 0.419)
    ], BUFF_D, 28, bands={0: DSTEEL, 3: BUFF_O}, detail=1.0)

    section = []
    n = segments(28)
    theta = math.radians(23.0)
    for i in range(n + 1):
        a = theta + (TAU - 2.0 * theta) * i / n
        section.append((0.421 * math.cos(a), 0.431 * math.sin(a)))
    section.extend([
        (0.286, -0.168), (0.265, -0.148),
        (0.265, 0.148), (0.286, 0.168)
    ])
    r0 = outline(center + Z * 0.218, X, Y, section)
    r1 = outline(center + Z * 3.223, X, Y, section)
    endcap(r0, BUFF_D, True, 0.2)
    endcap(r1, BUFF_D, False, 0.2)
    for i in range(len(section)):
        j = (i + 1) % len(section)
        exposed = i < n
        face((r0[i], r0[j], r1[j], r1[i]),
             BUFF if exposed else BUFF_O,
             exposed, 2 if exposed else 1, 1.0)

    turn(center, Z, [
        (3.190, 0.415), (3.219, 0.431), (3.286, 0.431),
        (3.308, 0.404), (3.500, 0.382), (3.690, 0.323),
        (3.775, 0.276), (3.802, 0.258)
    ], BUFF, 28, bands={1: BUFF_D}, detail=0.5)

    for i in range(12):
        a = (i + 0.5) * TAU / 12
        c = radial(center, 0.423, a) + Z * 0.060
        bolt(c, Z, 0.020, 0.019, STEEL, False, 1.0)

    for s in (-1, 1):
        y = -9.63 + s * 0.159
        beam((3.145, y, 0.225), (3.145, y, 3.205),
             0.032, 0.028, BUFF_D, 0.004, X, detail=1.0)
        for z in (0.31, 1.32, 2.34, 3.01):
            beam((3.15, y, z), (3.278, y, z),
                 0.034, 0.051, BUFF_D, 0.005, Y, detail=1.0)

    for i in range(9):
        z = 0.30 + 0.34 * i
        rung = [
            (3.148, -9.780, z), (3.226, -9.780, z),
            (3.265, -9.755, z), (3.282, -9.723, z),
            (3.282, -9.537, z), (3.265, -9.505, z),
            (3.226, -9.480, z), (3.148, -9.480, z)
        ]
        pipe(rung, 0.0175, BRIGHT if i < 7 else STEEL, 8, 1.0)
        for s in (-1, 1):
            y = -9.63 + s * 0.15
            defer(2, drum, (3.17, y, z), X, 0.033, 0.043,
                  BUFF_O, 10, 0.003, 1.0)

    # The original aft support is a much lighter tubular column.
    post = V((-3.24, -1.16, 0.0))
    turn(post, Z, [
        (0.009, 0.191), (0.014, 0.199), (0.055, 0.199),
        (0.066, 0.185), (0.086, 0.153), (0.212, 0.153),
        (0.252, 0.172), (3.890, 0.172),
        (4.093, 0.173), (4.177, 0.163), (4.201, 0.145)
    ], BUFF, 24, bands={0: DSTEEL, 2: BUFF_D, 5: BUFF_O})

    for i in range(8):
        a = (i + 0.5) * TAU / 8
        bolt(radial(post, 0.177, a) + Z * 0.061,
             Z, 0.0175, 0.016, GALV, False, 1.0)
    for z in (1.25, 1.98, 3.32):
        drum(post + Z*z, Z, 0.183, 0.061, BUFF_D,
             20, 0.004, 1.0 if z < 2.2 else 0.5)

    # Long welded backing flat on the post.
    box((-3.15, -1.16, 1.94), (0.24, 0.050, 2.58),
        BUFF_L, 0.008, 1.0)
    for z in (0.73, 1.25, 1.98, 2.62, 3.17):
        defer(1, bolt, (-3.031, -1.16, z), X,
              0.015, 0.013, STEEL, False, 1.0)
    for s in (-1, 1):
        plate((-3.24, -1.16 + s * 0.14, 0.067), X, Z,
              [(-0.069, 0), (0.069, 0), (0.045, 0.116),
               (0.025, 0.185), (-0.025, 0.185)],
              0.022, BUFF_D, 1.0)

    # Service manifold at the aft face of the post.
    beam((-3.24, -1.18, 3.71), (-3.24, -0.55, 3.71),
         0.078, 0.079, BUFF_O, 0.009, X)
    box((-3.24, -0.67, 3.55), (0.46, 0.13, 0.18),
        BUFF_D, 0.014)
    for x in (-3.41, -3.33, -3.24, -3.16, -3.08):
        drum((x, -0.602, 3.55), Y, 0.048, 0.033,
             DSTEEL, 12, 0.004)
        drum((x, -0.581, 3.55), Y, 0.037, 0.014,
             GALV, 8, 0.002)
        defer(3, bolt, (x, -0.574, 3.55), Y,
              0.020, 0.013, STEEL, False, 0.5)
    for x in (-3.415, -3.065):
        plate((x, -0.67, 3.55), Y, Z,
              [(-0.067, 0.05), (0.041, 0.05),
               (0.045, 0.171), (-0.033, 0.186)],
              0.021, BUFF)

    # Post head and the upper clevis.
    for s in (-1, 1):
        plate((-3.24 + s * 0.105, -1.08, 4.55), Y, Z,
              [(-0.201, -0.382), (0.117, -0.382),
               (0.195, -0.205), (0.191, 0.267),
               (0.119, 0.359), (-0.107, 0.359),
               (-0.191, 0.251)], 0.041, BUFF)
    beam((-3.24, -1.15, 4.09), (-3.24, -1.08, 4.70),
         0.179, 0.263, BUFF_D, 0.013, X)
    drum((-3.24, -1.08, 4.69), X, 0.091, 0.29,
         STEEL, 16, 0.008)
    for s in (-1, 1):
        drum((-3.24 + s*0.151, -1.08, 4.69), X,
             0.070, 0.027, BUFF_O, 12, 0.004)


def girder(a, b, width, h0, h1, stations, finish=BUFF):
    a, b = V(a), V(b)
    u, v, d = frame(b - a, X)
    # Keep the height vector directed toward the sky.
    if v.z < 0:
        v = -v
        u = -u
    beam(a, b, width - 0.105, h0 - 0.062, finish, 0.014,
         u, (width - 0.105, h1 - 0.062))
    for s in (-1, 1):
        p0 = a + v * (s * (h0 * 0.5 - 0.018))
        p1 = b + v * (s * (h1 * 0.5 - 0.018))
        beam(p0, p1, width, 0.042,
             BUFF_L if s > 0 else BUFF_D, 0.006, u)
    for y in stations:
        p = at_y(a, b, y)
        t = (p - a).length / (b - a).length
        h = h0 + (h1 - h0) * t
        for s in (-1, 1):
            pos = p + u * (s * (width * 0.5 - 0.031))
            beam(pos - v * (h * 0.5 - 0.033),
                 pos + v * (h * 0.5 - 0.033),
                 0.067, 0.039, BUFF_O, 0.005, u)
            defer(5, bolt, pos + u * (s * 0.033), u * s,
                  0.014, 0.012, STEEL, False, 0.25)

def main_bearings():
    # Large machined trunnions are integral to the welded booms.
    for p, radius, width, cap_radius in (
        (A, 0.257, 0.552, 0.116),
        (B, 0.252, 0.548, 0.118),
        (C, 0.213, 0.501, 0.091),
    ):
        drum(p, X, radius, width, BUFF_D, 24, 0.013)
        drum(p, X, radius * 0.76, width + 0.046,
             BUFF, 20, 0.007)
        for s in (-1, 1):
            c = p + X * s * (width * 0.5 + 0.030)
            drum(c, X, cap_radius * 1.19, 0.032,
                 DSTEEL, 16, 0.003)
            drum(c + X * s * 0.020, X, cap_radius, 0.034,
                 STEEL, 16, 0.005)
            for j in range(4):
                a = j * PI * 0.5 + PI * 0.25
                loc = c + X * s * 0.037 + \
                    (Y * math.cos(a) + Z * math.sin(a)) * cap_radius * 0.68
                defer(2, bolt, loc, X*s, 0.0135, 0.013,
                      GALV, False, 0.27)

    drum(D, X, 0.277, 0.685, BUFF_D, 28, 0.013)
    for s in (-1, 1):
        c = D + X * (s * 0.300)
        drum(c, X, 0.344, 0.185, BUFF, 28, 0.012)
        drum(c + X * (s * 0.092), X, 0.321, 0.048,
             BUFF_O, 24, 0.005)
        drum(c + X * (s * 0.124), X, 0.216, 0.032,
             DSTEEL, 20, 0.005)
        drum(c + X * (s * 0.151), X, 0.141, 0.058,
             STEEL, 20, 0.009)
        drum(c + X * (s * 0.181), X, 0.115, 0.042,
             BUFF_D, 16, 0.005)
        for j in range(8):
            a = TAU * j / 8
            offset = (Y * math.cos(a) + Z * math.sin(a)) * 0.283
            bolt(D + X * (s * 0.416) + offset, X*s,
                 0.022, 0.020, STEEL, False, 0.3)

def make_structure():
    girder(A, B, 0.454, 0.347, 0.430,
           (-8.87, -7.69, -6.33, -5.47))
    girder(B, C, 0.465, 0.372, 0.344,
           (-4.56, -3.71, -2.74, -2.12), BUFF_L)

    # Across-deck header and the reverse-raked leg form the hauling portal.
    beam(T, B, 0.365, 0.406, BUFF, 0.024, Y)
    for s in (-1, 1):
        beam(T + Z * (s * 0.194), B + Z * (s * 0.194),
             0.425, 0.039, BUFF_L if s > 0 else BUFF_D,
             0.006, Y)
    for x in (-2.53, -1.86, -1.42, -0.46, 0.49, 1.42, 1.86, 2.75):
        for s in (-1, 1):
            beam((x, -5.10 + s*0.192, 5.765),
                 (x, -5.10 + s*0.192, 6.135),
                 0.037, 0.043, BUFF_O, 0.005, X)

    # The aft cross member takes its load through the existing post and pivot.
    beam(K, D, 0.288, 0.334, BUFF, 0.020, Y)
    beam(P, K, 0.292, 0.329, BUFF_D, 0.018, Z)
    for s in (-1, 1):
        beam(K + Z*s*0.159, D + Z*s*0.159,
             0.332, 0.035, BUFF_L if s > 0 else BUFF_D,
             0.005, Y)
    for x in (-2.44, -1.82, -1.46, 0.0, 1.46, 1.82, 2.72):
        for s in (-1, 1):
            beam((x, -1.85 + s*0.148, 3.823),
                 (x, -1.85 + s*0.148, 4.117),
                 0.035, 0.044, BUFF_O, 0.004, X)

    # Raked tubular and fabricated members leave the deck entirely clear.
    head = V((-3.24, -1.08, 4.69))
    beam(head, T, 0.300, 0.345, BUFF, 0.021, X,
         end_size=(0.346, 0.392))
    rod(K, T, 0.116, BUFF_D, 18)
    rod(K + X*0.135, T + X*0.135, 0.060, BUFF, 12)
    for t in (0.24, 0.54, 0.81):
        a = head.lerp(T, t)
        b = K.lerp(T, t)
        beam(a, b, 0.124, 0.105, BUFF_O, 0.010, X)
        defer(2, drum, b, T-K, 0.133, 0.063, BUFF_O,
              14, 0.005, 0.25)

    # Knee braces under the header, and thick triangular web plates.
    for s in (-1, 1):
        apex = T if s < 0 else B
        foot = K if s < 0 else D
        top = apex - X * (s * 1.020) - Z * 0.107
        heel = foot.lerp(apex, 0.54)
        beam(heel, top, 0.178, 0.197, BUFF_D, 0.014, Y)
        for side in (-1, 1):
            plate(apex + Y * (side * 0.151), X * (-s), Z,
                  [(-0.086, -0.120), (0.820, -0.120),
                   (0.660, -0.231), (0.205, -0.397),
                   (0.040, -0.436), (-0.086, -0.302)],
                  0.028, BUFF_O)
        drum(apex, X, 0.213, 0.375, BUFF, 18, 0.008)

    # The long boom heel has two large welded cheek doublers.
    for s in (-1, 1):
        plate(A + X*(s*0.193), Y, Z,
              [(-0.209, -0.165), (0.041, -0.274),
               (0.797, 0.156), (1.105, 0.411),
               (1.013, 0.535), (0.171, 0.216),
               (-0.196, 0.148)], 0.036, BUFF_D)
        plate(B + X*(s*0.197), Y, Z,
              [(-0.650, -0.426), (-0.541, -0.467),
               (0.055, -0.254), (0.602, -0.318),
               (0.637, -0.151), (0.107, 0.128),
               (-0.119, 0.156)], 0.035, BUFF_O)

    main_bearings()


def hydraulic(a, b, radius, rod_radius, fraction, axis=X, compact=False):
    a, b = V(a), V(b)
    length = (b - a).length
    d = (b - a).normalized()
    h = length * fraction
    n = 16 if compact else 20
    cap = radius * 0.54
    turn(a, d, [
        (radius * 0.25, radius * 0.77),
        (radius * 0.64, radius * 0.99),
        (radius * 0.90, radius),
        (h - cap, radius),
        (h - cap*0.80, radius * 1.075),
        (h - cap*0.18, radius * 1.075),
        (h, radius * 0.94)
    ], BUFF_D, n, bands={2: BUFF, 4: STEEL, 5: DSTEEL})
    drum(a + d*(h + radius*0.024), d, radius*0.84,
         radius*0.17, GASKET, n)
    rod(a + d*(h - radius*0.10), b - d*radius*0.18,
        rod_radius, CHROME, n)
    for p, sign in ((a, -1), (b, 1)):
        drum(p, axis, radius*1.08, radius*2.42,
             BUFF_O, n, 0.006)
        drum(p, axis, radius*0.56, radius*2.63,
             STEEL, 14, 0.004)
        for side in (-1, 1):
            defer(3, drum, p + V(axis).normalized()*side*radius*1.34,
                  axis, radius*0.39, 0.017, GALV, 12, 0.002, 0.35)
    for t in (radius*1.13, h - radius*0.86):
        p = a + d*t
        side = V(axis).normalized()
        rod(p + side*radius*0.82, p + side*radius*1.37,
            radius*0.205, DSTEEL, 8)
        defer(2, bolt, p + side*radius*1.33, side,
              radius*0.229, radius*0.25, GALV, False, 0.35)

def make_hydraulics():
    # Twin side links around the main vertical actuator.
    for s in (-1, 1):
        plate(D + X * (s * 0.222), Y, Z,
              [(-0.222, -0.041), (0.219, -0.041),
               (0.184, 0.316), (0.100, 0.626),
               (0.079, 0.812), (-0.066, 0.812),
               (-0.111, 0.659), (-0.198, 0.302)],
              0.067, BUFF)
        lower = D + X * (s * 0.338)
        upper = C + X * (s * 0.225)
        pipe([lower, lower + Z*0.19 + X*(-s*0.026),
              D + Z*0.56 + X*(s*0.266),
              D + Z*0.91 + X*(s*0.246), upper],
             0.039, BUFF_L, 10)
        drum(D + X*(s*0.286) + Z*0.645, X,
             0.053, 0.102, STEEL, 12, 0.005)
    hydraulic(D + Z*0.14, C, 0.122, 0.050, 0.535)
    drum((3.17, -1.85, 4.68), Z, 0.148, 0.069,
         DSTEEL, 20, 0.005)
    for j in range(8):
        a = TAU*j/8
        p = V((3.17 + 0.112*math.cos(a),
               -1.85 + 0.112*math.sin(a), 4.714))
        bolt(p, Z, 0.0155, 0.014, GALV, False, 0.3)

    heel_a = V((2.88, -9.52, 2.86))
    heel_b = V((2.91, -8.41, 3.76))
    hydraulic(heel_a, heel_b, 0.119, 0.059, 0.62)
    for s in (-1, 1):
        plate(heel_a + X*(s*0.148), Y, Z,
              [(-0.122, -0.168), (0.245, -0.168),
               (0.362, 0.122), (0.227, 0.241),
               (-0.164, 0.284)], 0.036, BUFF_D)
        plate(heel_b + X*(s*0.151), Y, Z,
              [(-0.153, -0.046), (-0.094, -0.131),
               (0.113, -0.102), (0.302, 0.249),
               (0.119, 0.340), (-0.120, 0.111)],
              0.033, BUFF_O)

    upper_a = V((3.01, -4.97, 6.22))
    upper_b = V((3.08, -3.60, 5.90))
    hydraulic(upper_a, upper_b, 0.100, 0.045, 0.63, X, True)
    for p in (upper_a, upper_b):
        for s in (-1, 1):
            plate(p + X*(s*0.127), Y, Z,
                  [(-0.162, -0.218), (0.165, -0.218),
                   (0.103, 0.037), (0.05, 0.095),
                   (-0.065, 0.095), (-0.110, 0.029)],
                  0.032, BUFF_D)

    # Hydraulic return and pressure lines loop clear of the clevis pins.
    for j in range(2):
        x = 3.305 + 0.054*j
        path = [
            (3.303, -1.86 - 0.065*j, 4.53),
            (x + 0.037, -1.94 - 0.065*j, 4.49),
            (x + 0.062, -2.115 - 0.065*j, 4.53),
            (x + 0.048, -2.183 - 0.065*j, 4.73),
            (x + 0.015, -2.152 - 0.065*j, 4.985),
            (x, -2.10 - 0.060*j, 5.175),
            (3.28 + 0.035*j, -2.24, 5.30)
        ]
        ps = spline(path, 3)
        pipe(ps, 0.0195, HOSE, 8)
        ferrule(ps[0], ps[1] - ps[0], 0.030, 0.063)
        ferrule(ps[-1], ps[-2] - ps[-1], 0.030, 0.067)
        beam((3.255, -2.235, 5.30), ps[-1], 0.049, 0.054,
             DSTEEL, 0.005, Y)

    for j in range(2):
        p = [
            (3.008, -9.44, 2.98 + j*0.056),
            (3.110 + j*0.039, -9.39, 2.951),
            (3.170 + j*0.043, -9.18, 2.995),
            (3.192 + j*0.034, -8.99, 3.159),
            (3.164 + j*0.035, -8.835, 3.391),
            (3.111 + j*0.031, -8.676, 3.61),
            (3.047, -8.589 + 0.044*j, 3.685)
        ]
        ps = spline(p, 3)
        pipe(ps, 0.018, HOSE, 8)
        ferrule(ps[0], ps[1]-ps[0], 0.028, 0.060)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.028, 0.054)

    for j in range(2):
        x = 3.124 + j*0.041
        ps = spline([
            (3.106, -4.85 + j*0.065, 6.183),
            (x+0.067, -4.89, 6.249),
            (x+0.093, -4.727, 6.300),
            (x+0.076, -4.497, 6.271),
            (x+0.048, -4.231, 6.145),
            (x+0.021, -4.053, 6.050),
            (3.161, -3.957 + j*0.070, 6.000)
        ], 2)
        pipe(ps, 0.014, HOSE, 8)
        ferrule(ps[0], ps[1]-ps[0], 0.023, 0.048)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.023, 0.048)


def make_long_lines():
    # The original descending runs are flexible lines, not a solid tapered slab.
    # Intermediate stations preserve the characteristic loaded catenary.
    stations = [
        (-9.48, 3.49, 3.52), (-9.11, 3.505, 3.61),
        (-8.76, 3.548, 3.735), (-8.41, 3.61, 3.83),
        (-8.06, 3.696, 3.961), (-7.71, 3.842, 4.089),
        (-7.36, 4.028, 4.236), (-7.02, 4.257, 4.437),
        (-6.67, 4.530, 4.688), (-6.32, 4.852, 4.975),
        (-5.97, 5.194, 5.307), (-5.62, 5.556, 5.659),
        (-5.27, 5.933, 6.019), (-5.10, 6.022, 6.092)
    ]
    runs = []
    for j in range(3):
        path = []
        for y, z0, z1 in stations:
            t = (y + 9.48) / 4.38
            x = 2.775 + 0.121*t + 0.067*j
            z = z0 + (z1-z0)*(0.5*j)
            path.append(V((x, y, z)))
        runs.append(path)
        pipe(path, (0.020, 0.021, 0.018)[j],
             HOSE if j != 1 else RUBBER, 8)
        for p, q in ((path[0], path[1]), (path[-1], path[-2])):
            ferrule(p, q-p, 0.031, 0.092, GALV)

    # The flexible bundle is carried on short saddles below the boom.
    for k in (2, 5, 8, 11):
        a, b = runs[0][k], runs[2][k]
        p = (a+b)*0.5
        support = at_y(A, B, p.y)
        support.z -= 0.112
        beam(p + V((-0.036, 0, -0.018)), support,
             0.047, 0.051, BUFF_D, 0.006, X)
        beam(a + V((-0.019, 0, -0.023)),
             b + V((0.019, 0, 0.023)),
             0.047, 0.060, DSTEEL, 0.005, Y)
        for end in (a, b):
            defer(3, bolt, end + Y*0.026, Y, 0.012, 0.010,
                  STEEL, False, 0.25)

    upper_runs = []
    for j in range(2):
        ps = []
        for y, z in (
            (-5.02, 6.085), (-4.73, 6.010), (-4.48, 5.908),
            (-4.23, 5.821), (-3.98, 5.754), (-3.73, 5.690),
            (-3.48, 5.631), (-3.23, 5.575), (-2.98, 5.531),
            (-2.72, 5.492), (-2.47, 5.454), (-2.22, 5.430),
            (-1.976, 5.410)
        ):
            t = (y + 5.02) / 3.044
            ps.append(V((3.015 + t*0.151 + j*0.055, y,
                         z + j*0.053)))
        pipe(ps, 0.018, HOSE, 8)
        upper_runs.append(ps)
        ferrule(ps[0], ps[1]-ps[0], 0.027, 0.074)
        ferrule(ps[-1], ps[-2]-ps[-1], 0.027, 0.074)
    for i in (2, 5, 8, 11):
        a, b = upper_runs[0][i], upper_runs[1][i]
        support = at_y(B, C, a.y)
        beam(support, b+Z*0.022, 0.072, 0.042,
             BUFF_D, 0.005, X)
        beam(a-X*0.030, b+X*0.030, 0.042, 0.045,
             DSTEEL, 0.004, Y)

    # Flexible foredeck service leads. Their forward termination is a mating
    # point for the neighbouring vessel assembly at the original coordinates.
    bundle = [
        (2.785, -9.65, 3.085),
        (2.705, -9.84, 2.970),
        (2.610, -10.05, 2.876),
        (2.506, -10.25, 2.797),
        (2.414, -10.46, 2.735),
        (2.330, -10.67, 2.701),
        (2.246, -10.87, 2.706),
        (2.161, -11.08, 2.744),
        (2.067, -11.29, 2.802),
        (1.974, -11.50, 2.894),
        (1.888, -11.71, 3.017),
        (1.798, -11.91, 3.164),
        (1.719, -12.12, 3.327),
        (1.637, -12.33, 3.489)
    ]
    paths = []
    for j in (-1, 0, 1):
        path = []
        for i, p in enumerate(bundle):
            t = i/(len(bundle)-1)
            dz = j * (0.045 + 0.069*math.sin(PI*t))
            dx = j * (0.052 + 0.035*math.sin(PI*t))
            path.append(V(p)+V((dx, 0.0, dz)))
        paths.append(path)
        pipe(path, 0.035 if j == 0 else 0.032,
             RUBBER if j == -1 else HOSE, 10)
        ferrule(path[0], path[1]-path[0], 0.046, 0.116, STEEL)
        ferrule(path[-1], path[-2]-path[-1], 0.045, 0.092, GALV)

    for i in (1, 5, 9, 12):
        a, b = paths[0][i], paths[2][i]
        direction = (paths[1][i+1]-paths[1][i-1]).normalized()
        cross = (b-a).normalized()
        normal = direction.cross(cross).normalized()
        for s in (-1, 1):
            beam(a-cross*0.036 + normal*(s*0.031),
                 b+cross*0.036 + normal*(s*0.031),
                 0.040, 0.014, DSTEEL, 0.003, direction)
        for p, sign in ((a, -1), (b, 1)):
            rod(p + cross*sign*0.028 - normal*0.037,
                p + cross*sign*0.028 + normal*0.037,
                0.009, STEEL, 8)
    end = V(bundle[-1])
    d = (V(bundle[-2]) - end).normalized()
    beam(end + d*0.007, end + d*0.076, 0.238, 0.137,
         DSTEEL, 0.013, V((1, 0, 0.88)))
    start = V(bundle[0])
    beam(start, (2.825, -9.516, 3.194),
         0.240, 0.152, BUFF_O, 0.012, X)


# ---------------------------------------------------------------------------
# Net blocks, bored padeyes, forged shackles, retaining pins, wire grooves.
# ---------------------------------------------------------------------------

def shackle(x, y, top, bottom):
    half = 0.133
    r = 0.031
    center_z = bottom + half
    path = [V((x-half, y, top)), V((x-half, y, center_z))]
    for i in range(1, 13):
        a = PI + PI*i/12.0
        path.append(V((x + half*math.cos(a), y,
                       center_z + half*math.sin(a))))
    path.append(V((x+half, y, top)))
    pipe(path, r, GALV, 10)
    for s in (-1, 1):
        drum((x+s*half, y, top), X, 0.057, 0.065,
             GALV, 14, 0.004)
    drum((x, y, top), X, 0.030, 0.383, STEEL, 14, 0.003)
    drum((x-0.199, y, top), X, 0.045, 0.032,
         DSTEEL, 12, 0.003)
    bolt((x+0.186, y, top), X, 0.042, 0.029,
         GALV, False, 0.29)

def sheave(c, radius=0.317):
    # Broad cheeks surround a recessed, polished running groove.
    factor = radius/0.317
    prof = [
        (-0.097, 0.207), (-0.092, 0.300),
        (-0.083, 0.317), (-0.059, 0.317),
        (-0.048, 0.305), (-0.035, 0.282),
        (-0.018, 0.267), (0.000, 0.264),
        (0.018, 0.267), (0.035, 0.282),
        (0.048, 0.305), (0.059, 0.317),
        (0.083, 0.317), (0.092, 0.300),
        (0.097, 0.207)
    ]
    prof = [(x*factor, r*factor) for x, r in prof]
    turn(c, X, prof, DSTEEL, 32,
         bands={1: STEEL, 2: STEEL, 3: BRIGHT,
                4: BRIGHT, 5: BRIGHT, 6: BRIGHT,
                7: BRIGHT, 8: BRIGHT, 9: BRIGHT,
                10: BRIGHT, 11: STEEL, 12: STEEL},
         detail=0.3)
    drum(c, X, 0.160*factor, 0.222*factor,
         STEEL, 20, 0.008, 0.3)
    for s in (-1, 1):
        drum(V(c) + X*(s*0.104*factor), X,
             0.102*factor, 0.027*factor,
             BRONZE, 18, 0.003, 0.3)

def hauling_block(x):
    c = V((x, -5.10, 4.765))
    mount = V((x, -5.10, 5.56))
    box((x, -5.10, 5.745), (0.354, 0.332, 0.056),
        BUFF_D, 0.015, 0.26)
    eye(mount, X, Z, 0.138, 0.051, 0.195,
        0.086, BUFF_O, 18, 0.3)
    for s in (-1, 1):
        plate(mount + X*(s*0.076), Y, Z,
              [(-0.142, 0.169), (0.142, 0.169),
               (0.099, 0.061), (-0.099, 0.061)],
              0.026, BUFF_D, 0.25)
    shackle(x, -5.1, 5.56, 5.308)
    eye((x, -5.10, 5.308), X, -Z, 0.097,
        0.047, 0.166, 0.073, STEEL, 16, 0.3)

    sheave(c)
    cheek = []
    for i in range(15):
        a = math.radians(154 + 232*i/14)
        cheek.append((0.355*math.cos(a), 0.355*math.sin(a)))
    cheek.extend([(0.240, 0.317), (0.139, 0.456),
                  (0.090, 0.480), (-0.090, 0.480),
                  (-0.139, 0.456), (-0.240, 0.317)])
    for s in (-1, 1):
        p = c + X*(s*0.125)
        plate(p, Y, Z, cheek, 0.035, BUFF_D, 0.32)
        drum(c + X*(s*0.148), X, 0.171, 0.031,
             BUFF_O, 24, 0.004, 0.3)
        drum(c + X*(s*0.170), X, 0.120, 0.037,
             DSTEEL, 20, 0.004, 0.3)
        drum(c + X*(s*0.199), X, 0.084, 0.035,
             STEEL, 18, 0.005, 0.3)
        bolt(c + X*(s*0.215), X*s,
             0.052, 0.025, GALV, False, 0.3)
        for j in range(6):
            a = TAU*j/6 + 0.18
            p = c + X*(s*0.164) + \
                (Y*math.cos(a) + Z*math.sin(a))*0.145
            defer(1, bolt, p, X*s, 0.015, 0.015,
                  STEEL, False, 0.3)
        # Raised structural ribs on the load-bearing cheek plates.
        for side in (-1, 1):
            a = c + X*(s*0.144) + Y*(side*0.148) + Z*0.057
            b = c + X*(s*0.144) + Y*(side*0.082) + Z*0.393
            beam(a, b, 0.020, 0.038, BUFF_O, 0.003,
                 X, detail=0.3)

    drum(c + Z*0.414, X, 0.056, 0.305,
         STEEL, 16, 0.004, 0.3)
    for s in (-1, 1):
        bolt(c + Z*0.414 + X*s*0.153,
             X*s, 0.035, 0.020, BUFF_O, False, 0.3)
    # The lower spacer is below the wire groove.
    drum(c - Z*0.309, X, 0.023, 0.296,
         DSTEEL, 12, 0.002, 0.3)
    return c

def wire_tangent(center, endpoint, radius):
    center, endpoint = V(center), V(endpoint)
    delta = endpoint-center
    dy, dz = delta.y, delta.z
    length_sq = dy*dy + dz*dz
    factor = radius*radius/length_sq
    q = radius*math.sqrt(max(0.0, length_sq-radius*radius))/length_sq
    candidates = [
        center + V((0, factor*dy - q*dz, factor*dz + q*dy)),
        center + V((0, factor*dy + q*dz, factor*dz - q*dy))
    ]
    return max(candidates, key=lambda p: p.z)

def wire_over(c, a, b, radius=0.283):
    c, a, b = V(c), V(a), V(b)
    p = wire_tangent(c, a, radius)
    q = wire_tangent(c, b, radius)
    t0 = math.atan2(p.z-c.z, p.y-c.y)
    t1 = math.atan2(q.z-c.z, q.y-c.y)
    if t0 < 0:
        t0 += TAU
    if t1 < 0:
        t1 += TAU
    path = [a, p]
    for j in range(1, 9):
        t = t0 + (t1-t0)*j/9
        path.append(c + V((0, radius*math.cos(t), radius*math.sin(t))))
    path.extend([q, b])
    pipe(path, 0.018, WIRE, 10, 0.35)
    return p, q

def transom_socket(x, z, toward):
    p = V((x, -1.91, z))
    beam((x, -1.85, 3.846), p + Z*0.013,
         0.159, 0.153, BUFF_D, 0.012, X)
    for s in (-1, 1):
        plate(p + X*(s*0.091), Y, Z,
              [(-0.103, 0.308), (0.135, 0.308),
               (0.106, -0.013), (0.045, -0.091),
               (-0.057, -0.091), (-0.115, -0.037)],
              0.027, BUFF_O, 0.35)
    drum(p, X, 0.060, 0.237, STEEL, 16, 0.005)
    d = (V(toward)-p).normalized()
    ferrule(p + d*0.048, d, 0.046, 0.154, GALV)
    for s in (-1, 1):
        defer(1, bolt, p + X*(s*0.118), X*s, 0.035, 0.022,
              GALV, False, 0.35)
    return p

def make_blocks():
    left = hauling_block(-1.64)
    right = hauling_block(1.64)

    # Loaded wire to the existing foredeck lead and aft termination.
    fore = V((1.64, -12.33, 3.489))
    aft = transom_socket(1.64, 3.524, right)
    p, q = wire_over(right, fore, aft)
    ferrule(fore, p-fore, 0.034, 0.155, STEEL)
    ferrule(aft, q-aft, 0.038, 0.117, GALV)

    # The opposite hauling block is parked with its wire socket secured
    # under the crosshead. Its return is led to the aft cross member.
    outer = V((-1.64, -5.502, 5.501))
    beam((-1.64, -5.242, 5.811), outer,
         0.120, 0.136, BUFF_D, 0.010, X)
    drum(outer, X, 0.071, 0.196, GALV, 14, 0.005)
    aft2 = transom_socket(-1.64, 3.524, left)

    # The parked lead passes down the forward side and below the sheave.
    r = 0.283
    dy, dz = outer.y-left.y, outer.z-left.z
    length_sq = dy*dy+dz*dz
    fac = r*r/length_sq
    k = r*math.sqrt(length_sq-r*r)/length_sq
    candidates = [
        left+V((0, fac*dy-k*dz, fac*dz+k*dy)),
        left+V((0, fac*dy+k*dz, fac*dz-k*dy))
    ]
    a = min(candidates, key=lambda p: p.y)
    dy, dz = aft2.y-left.y, aft2.z-left.z
    length_sq = dy*dy+dz*dz
    fac = r*r/length_sq
    k = r*math.sqrt(length_sq-r*r)/length_sq
    candidates = [
        left+V((0, fac*dy-k*dz, fac*dz+k*dy)),
        left+V((0, fac*dy+k*dz, fac*dz-k*dy))
    ]
    b = min(candidates, key=lambda p: p.z)
    angle_a = math.atan2(a.z-left.z, a.y-left.y)
    angle_b = math.atan2(b.z-left.z, b.y-left.y)
    if angle_a < 0:
        angle_a += TAU
    if angle_b < angle_a:
        angle_b += TAU
    path = [outer, a]
    for i in range(1, 13):
        angle = angle_a + (angle_b-angle_a)*i/13
        path.append(left + V((0, r*math.cos(angle), r*math.sin(angle))))
    path.extend([b, aft2])
    pipe(path, 0.017, WIRE, 10, 0.33)
    ferrule(outer, a-outer, 0.034, 0.103, GALV)
    ferrule(aft2, b-aft2, 0.036, 0.125, STEEL)

    # Central broad net roller with a replaceable rubber barrel.
    mid = V((0.0, -5.10, 5.365))
    for s in (-1, 1):
        plate(mid + X*(s*0.413), Y, Z,
              [(-0.145, 0.395), (0.145, 0.395),
               (0.155, 0.014), (0.120, -0.102),
               (0.063, -0.142), (-0.063, -0.142),
               (-0.120, -0.102), (-0.155, 0.014)],
              0.045, BUFF_D, 0.28)
    turn(mid, X, [
        (-0.397, 0.141), (-0.383, 0.164), (-0.351, 0.164),
        (-0.333, 0.139), (-0.293, 0.123), (0.293, 0.123),
        (0.333, 0.139), (0.351, 0.164), (0.383, 0.164),
        (0.397, 0.141)
    ], STEEL, 22, bands={3: DSTEEL, 4: RUBBER, 5: DSTEEL}, detail=0.27)
    drum(mid, X, 0.064, 0.941, GALV, 16, 0.004, 0.27)
    for s in (-1, 1):
        bolt(mid + X*s*0.471, X*s, 0.043, 0.028,
             STEEL, False, 0.27)

def make_lamp(x, side):
    # Sealed floodlight, opaque aged lens, steel cradle and impact cage.
    outward = V((-0.135*side, -0.799, -0.586)).normalized()
    horizontal = Z.cross(outward).normalized()
    vertical = outward.cross(horizontal).normalized()
    c = V((x, -5.460, 5.785))

    def lp(a, b, d):
        return c + horizontal*a + vertical*b + outward*d

    def housing(width, height, depth, offset, finish, cut):
        beam(lp(0, 0, offset-depth*0.5), lp(0, 0, offset+depth*0.5),
             width, height, finish, cut, horizontal, detail=0.26)

    anchor = V((x, -5.263, 5.947))
    box(anchor, (0.344, 0.105, 0.149), BUFF_O, 0.012, 0.28)
    beam(anchor, lp(0, 0, -0.119), 0.110, 0.077,
         BUFF_D, 0.008, horizontal, detail=0.26)
    for s in (-1, 1):
        a = lp(s*0.220, 0.025, -0.044)
        b = anchor + horizontal*s*0.150
        beam(a, b, 0.036, 0.065, GALV, 0.005,
             horizontal, detail=0.26)
        drum(lp(s*0.216, 0.017, -0.022), horizontal,
             0.046, 0.059, DSTEEL, 12, 0.004, 0.26)
        bolt(lp(s*0.245, 0.017, -0.022), horizontal*s,
             0.025, 0.019, GALV, False, 0.26)

    housing(0.373, 0.251, 0.149, -0.030, LAMP, 0.032)
    housing(0.410, 0.280, 0.042, 0.047, DSTEEL, 0.024)
    housing(0.375, 0.245, 0.018, 0.074, GASKET, 0.022)
    housing(0.348, 0.218, 0.015, 0.089, GLASS, 0.020)

    # Separate rolled surround and front guard bars.
    for s in (-1, 1):
        beam(lp(-0.19, s*0.121, 0.093), lp(0.19, s*0.121, 0.093),
             0.017, 0.021, GALV, 0.003, vertical, detail=0.24)
        beam(lp(s*0.184, -0.119, 0.093), lp(s*0.184, 0.119, 0.093),
             0.017, 0.021, GALV, 0.003, horizontal, detail=0.24)

    for u in (-0.143, -0.072, 0.0, 0.072, 0.143):
        path = [lp(u, -0.123, 0.074), lp(u, -0.126, 0.110),
                lp(u, -0.107, 0.134), lp(u, 0.107, 0.134),
                lp(u, 0.126, 0.110), lp(u, 0.123, 0.074)]
        pipe(path, 0.006, GALV, 6, 0.25)
    for v in (-0.056, 0.056):
        pipe([lp(-0.186, v, 0.089), lp(-0.183, v, 0.132),
              lp(-0.162, v, 0.140), lp(0.162, v, 0.140),
              lp(0.183, v, 0.132), lp(0.186, v, 0.089)],
             0.0055, GALV, 6, 0.25)
    for u in (-0.145, -0.072, 0.0, 0.072, 0.145):
        defer(3, beam, lp(u, -0.082, -0.105), lp(u, 0.082, -0.105),
              0.016, 0.038, LAMP, 0.003, horizontal, None, 0.23)
    cable = spline([
        lp(0.10, -0.043, -0.097),
        lp(0.116, -0.133, -0.163),
        lp(0.094, -0.143, -0.237),
        anchor+V((0.047, -0.018, -0.041)),
        anchor+V((0.047, 0.054, 0.025))
    ], 2)
    pipe(cable, 0.012, RUBBER, 7, 0.23)

def electrical_run():
    path = [
        (-2.29, -5.270, 5.956), (-2.18, -5.279, 6.061),
        (-1.935, -5.278, 6.083), (-0.4, -5.278, 6.083),
        (0.6, -5.278, 6.083), (1.934, -5.278, 6.083),
        (2.179, -5.279, 6.060), (2.29, -5.270, 5.956)
    ]
    pipe(path, 0.014, RUBBER, 8, 0.23)
    for x in (-1.91, -1.02, 0.00, 1.02, 1.91):
        box((x, -5.286, 6.082), (0.043, 0.035, 0.067),
            GALV, 0.005, 0.23)
        defer(4, bolt, (x, -5.303, 6.099), -Y,
              0.010, 0.009, STEEL, False, 0.23)

def additional_fittings():
    # Extra fittings are ordered by visibility. Each is an indivisible solid
    # or a complete assembly when the remaining triangle budget is allocated.
    for z in (0.42, 0.93, 1.44, 1.95, 2.46, 2.97):
        for s in (-1, 1):
            defer(1, bolt, (3.157, -9.63+s*0.157, z),
                  X, 0.0145, 0.013, GALV, False, 1.0)

    # External reinforcement around the foot of the forward kingpost.
    center = V((2.88, -9.63, 0.0))
    for i in range(12):
        a = TAU*i/12
        u = X*math.cos(a)+Y*math.sin(a)
        if u.x > 0.88:
            continue
        defer(1, plate, center, u, Z,
              [(0.396, 0.058), (0.439, 0.058),
               (0.437, 0.081), (0.417, 0.176), (0.396, 0.190)],
              0.019, BUFF_O, 1.0)

    # Clamp blocks and retainers along the high-pressure hoses.
    for i, y in enumerate((-8.87, -7.69, -6.33, -5.47)):
        c = at_y(A, B, y)
        for s in (-1, 1):
            p = c + X*(s*0.227)
            defer(3, drum, p, X, 0.046, 0.017,
                  BUFF_D, 12, 0.002, 0.3)
            defer(4, bolt, p+X*s*0.009, X*s,
                  0.020, 0.016, GALV, False, 0.3)

    # The rubber barrel is assembled from replaceable circumferential rings.
    for i in range(-4, 5):
        defer(4, drum, (i*0.064, -5.10, 5.365), X,
              0.128, 0.047, RUBBER, 16, 0.003, 0.26)

    # Closed bearing cap keepers.
    for p, width, radius in ((A, 0.552, 0.116),
                             (B, 0.548, 0.118),
                             (C, 0.501, 0.091)):
        for s in (-1, 1):
            c = p+X*s*(width*0.5+0.067)
            defer(3, drum, c, X, radius*0.39, 0.017,
                  BRONZE, 12, 0.002, 0.29)
            defer(4, bolt, c+X*s*0.008, X*s,
                  0.019, 0.014, GALV, False, 0.29)

    # Individual backed fasteners on the header's padeye mounting plates.
    for x in (-1.64, 1.64):
        for sx in (-1, 1):
            for sy in (-1, 1):
                defer(2, bolt, (x+sx*0.133, -5.10+sy*0.118, 5.717),
                      -Z, 0.021, 0.018, GALV, True, 0.29)

    # Gland retaining bolts on the primary ram.
    for j in range(8):
        a = TAU*(j+0.5)/8
        p = V((3.17+0.106*math.cos(a),
               -1.85+0.106*math.sin(a), 4.704))
        defer(5, bolt, p, Z, 0.0115, 0.011,
              STEEL, False, 0.25)

    # Aft crossbeam web fasteners and both ends of the electrical cradle.
    for x in (-2.44, -1.82, -1.46, 0.0, 1.46, 1.82, 2.72):
        for z in (3.874, 4.067):
            for s in (-1, 1):
                defer(6, bolt, (x, -1.85+s*0.170, z),
                      Y*s, 0.014, 0.011, STEEL, False, 0.23)
    for x in (-2.29, 2.29):
        for sx in (-1, 1):
            for z in (5.905, 5.989):
                defer(4, bolt, (x+sx*0.135, -5.315, z),
                      -Y, 0.014, 0.012, GALV, False, 0.26)

def construct(q):
    global triangles, quality
    quality = q
    triangles = 0
    verts.clear()
    faces.clear()
    fdata.clear()
    extras.clear()
    random.seed(SEED)
    make_foundations()
    make_structure()
    make_hydraulics()
    make_long_lines()
    make_blocks()
    make_lamp(-2.29, -1)
    make_lamp(2.29, 1)
    electrical_run()
    additional_fittings()

# Select the finest practical radial tessellation before adding the small
# secondary fittings. No subdivision or unapplied modifiers are needed.
for q in (1.12, 1.04, 1.00, 0.94, 0.88, 0.82, 0.76, 0.70, 0.62, 0.54, 0.46):
    construct(q)
    if triangles <= LIMIT - 1000:
        break

if triangles > LIMIT:
    raise RuntimeError("HeronGantry base geometry exceeds the triangle budget")

for priority, order, fun, args, kwargs in sorted(extras, key=lambda r: (r[0], r[1])):
    if triangles >= LIMIT - 11:
        break
    nv, nf, nt = len(verts), len(faces), triangles
    fun(*args, **kwargs)
    if triangles > LIMIT:
        del verts[nv:]
        del faces[nf:]
        del fdata[nf:]
        triangles = nt

# ---------------------------------------------------------------------------
# Create the finished mesh, with outward normals and per-face bake priorities.
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronGantry")
mesh.from_pydata(verts, [], faces)
mesh.update()

# Recalculate each closed fabricated shell, preserving the source face
# identity through the BMesh normal pass.
source_id = mesh.attributes.new(name="_source_face", type='INT', domain='FACE')
source_id.data.foreach_set("value", list(range(len(faces))))

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()

source_id = mesh.attributes["_source_face"]
order = [e.value for e in source_id.data]
mesh.attributes.remove(source_id)

mat = make_material()
mesh.materials.append(mat)

detail_attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
coat_attr = mesh.attributes.new(name="coat", type='FLOAT_COLOR', domain='FACE')
finish_attr = mesh.attributes.new(name="finish", type='FLOAT_VECTOR', domain='FACE')
margin_attr = mesh.attributes.new(name="margins", type='FLOAT_COLOR', domain='CORNER')

# Attribute creation can reallocate underlying custom-data storage.
detail_attr = mesh.attributes["detail"]
coat_attr = mesh.attributes["coat"]
finish_attr = mesh.attributes["finish"]
margin_attr = mesh.attributes["margins"]

details = []
coats = []
finishes = []
margins = [0.5] * (4 * len(mesh.loops))
smooth_flags = []

for poly in mesh.polygons:
    src = order[poly.index]
    material, smooth, margin_mode, override = fdata[src]
    rgb, metal, rough, paint = material
    c = poly.center
    n = poly.normal

    if override is not None:
        importance = override
    elif c.z < 2.31:
        importance = 1.0
    elif c.z < 3.65:
        importance = 0.5
    elif c.z < 4.55:
        importance = 0.5 if n.z < 0.35 else 0.30
    else:
        importance = 0.30 if n.z < 0.25 else 0.20
    if c.z < 0.018 and n.z < -0.85:
        importance = 0.15
    elif c.z > 3.4 and n.z > 0.84:
        importance = min(importance, 0.20)

    details.append(importance)
    coats.extend((rgb[0], rgb[1], rgb[2], 1.0))
    finishes.extend((metal, rough, paint))
    smooth_flags.append(smooth)

    if margin_mode and poly.loop_total == 4:
        # Metric edge distances interpolate across the polygon. Longitudinal
        # cylinder facets do not acquire false vertical paint chips.
        indices = list(poly.vertices)
        coords = [mesh.vertices[i].co.copy() for i in indices]
        original = faces[src]
        if margin_mode == 2:
            allowed = {
                frozenset((original[0], original[1])),
                frozenset((original[2], original[3]))
            }
        else:
            allowed = None
        for j in range(4):
            k = (j+1) % 4
            if allowed is not None and frozenset((indices[j], indices[k])) not in allowed:
                continue
            edge = coords[k] - coords[j]
            length = edge.length
            if length < 1.0e-8:
                continue
            for corner in range(4):
                dist = edge.cross(coords[corner]-coords[j]).length / length
                index = 4 * (poly.loop_start+corner) + j
                margins[index] = min(0.5, dist)

detail_attr.data.foreach_set("value", details)
coat_attr.data.foreach_set("color", coats)
finish_attr.data.foreach_set("vector", finishes)
margin_attr.data.foreach_set("color", margins)
mesh.polygons.foreach_set("use_smooth", smooth_flags)

# Sharp boundaries keep welded plate edges crisp while the rolled sections,
# turned components and hydraulic lines retain continuous radial shading.
edge_faces = [[] for _ in mesh.edges]
for poly in mesh.polygons:
    for li in poly.loop_indices:
        edge_faces[mesh.loops[li].edge_index].append(poly.index)

sharp = mesh.attributes.get("sharp_edge")
if sharp is None:
    sharp = mesh.attributes.new(name="sharp_edge", type='BOOLEAN', domain='EDGE')
values = []
cos_limit = math.cos(math.radians(41.0))
for adjoining in edge_faces:
    if len(adjoining) != 2:
        values.append(True)
        continue
    a, b = adjoining
    if not smooth_flags[a] or not smooth_flags[b]:
        values.append(True)
    else:
        values.append(mesh.polygons[a].normal.dot(mesh.polygons[b].normal) < cos_limit)
sharp.data.foreach_set("value", values)

mesh.update()
mesh.calc_loop_triangles()
if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("HeronGantry final triangle count exceeds 30000")

obj = bpy.data.objects.new("HeronGantry", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
