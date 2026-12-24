import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(341960)
TAU = math.tau
PI = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))
ZERO = Vector((0.0, 0.0, 0.0))

# The ship coordinate system is retained throughout.
DECK = 2.38
TRI_LIMIT = 30000

# ---------------------------------------------------------------------------
# Materials. All texture coordinates are in the assembled ship object's space.
# The two corner attributes carry distances to the edges of fabricated plates.
# ---------------------------------------------------------------------------

materials = []
material_indices = {}


def make_material(name, color, metallic, roughness, kind="paint",
                  wear=0.5, seed=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    def node(identifier, x=0, y=0):
        n = nodes.new(identifier)
        n.location = (x, y)
        return n

    def connect(value, socket):
        if isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def math_node(operation, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = operation
        connect(a, n.inputs[0])
        if b is not None:
            connect(b, n.inputs[1])
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b):
        return math_node("ADD", a, b)

    def mul(a, b):
        return math_node("MULTIPLY", a, b)

    def sub(a, b):
        return math_node("SUBTRACT", a, b)

    def minimum(a, b):
        return math_node("MINIMUM", a, b)

    def maximum(a, b):
        return math_node("MAXIMUM", a, b)

    def threshold(a, lo, hi):
        return math_node("MULTIPLY", sub(a, lo), 1.0 / (hi - lo), True)

    def vector_math(operation, a, b):
        n = node("ShaderNodeVectorMath")
        n.operation = operation
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        return n.outputs[0]

    def mix(a, b, fac):
        n = node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        connect(fac, n.inputs[0])
        connect(a, n.inputs[1])
        connect(b, n.inputs[2])
        return n.outputs[0]

    def rgba(c, scale=1.0):
        return tuple(min(1.0, max(0.0, v * scale)) for v in c) + (1.0,)

    def noise(vec, scale, detail, rough=0.62, distortion=0.0):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        connect(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    out = node("ShaderNodeOutputMaterial", 1200, 0)
    bsdf = node("ShaderNodeBsdfPrincipled", 900, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex = node("ShaderNodeTexCoord", -1500, 0)
    obj = tex.outputs["Object"]
    rng = random.Random(2107 + seed * 157)
    offset = tuple(rng.uniform(-48.0, 48.0) for _ in range(3))
    pos = vector_math("ADD", obj, offset)

    broad = noise(pos, 0.78, 4.0, 0.64, 0.15)
    medium = noise(pos, 5.9, 4.5, 0.66, 0.26)
    grain = noise(pos, 67.0, 3.0, 0.65, 0.12)
    fine = noise(pos, 310.0, 2.0, 0.65)
    streak_vec = vector_math("MULTIPLY", pos, (24.0, 24.0, 1.65))
    streak = noise(streak_vec, 1.0, 4.0, 0.68, 0.18)

    attr_a = node("ShaderNodeAttribute")
    attr_b = node("ShaderNodeAttribute")
    attr_a.attribute_name = "edge_near"
    attr_b.attribute_name = "edge_far"
    dist = vector_math("MINIMUM", attr_a.outputs["Vector"],
                       attr_b.outputs["Vector"])
    components = node("ShaderNodeSeparateXYZ")
    connect(dist, components.inputs[0])
    edge_distance = minimum(components.outputs[0], components.outputs[1])
    edge = sub(1.0, threshold(edge_distance, 0.002, 0.025))

    cloudy = add(mul(broad, 0.58), mul(medium, 0.42))
    base = mix(rgba(color, 0.68), rgba(color, 1.27), cloudy)
    patch = threshold(add(mul(broad, 0.82), mul(medium, 0.18)), 0.60, 0.64)
    base = mix(base, rgba(color, 1.13), mul(patch, 0.43))

    dirt = threshold(add(mul(medium, 0.6), mul(streak, 0.4)), 0.54, 0.75)
    dirt = mul(dirt, 0.18 + wear * 0.25)
    base = mix(base, (0.035, 0.031, 0.023, 1.0), dirt)

    salt = threshold(add(mul(streak, 0.58), mul(grain, 0.42)), 0.65, 0.79)
    salt = mul(salt, 0.12 + wear * 0.20)
    base = mix(base, (0.59, 0.61, 0.57, 1.0), salt)

    rough = add(roughness, mul(sub(medium, 0.5), 0.25))
    rough = add(rough, mul(sub(grain, 0.5), 0.13))
    metal = metallic
    height = add(mul(grain, 0.38), mul(fine, 0.62))
    bump_strength = 0.23
    bump_distance = 0.0012

    if kind in {"paint", "deck", "iron"}:
        chips = add(mul(medium, 0.29), mul(grain, 0.44))
        chips = add(chips, mul(fine, 0.18))
        chips = add(chips, mul(edge, 0.23))
        chips = add(chips, 0.10 * wear)
        primer = threshold(chips, 0.656, 0.708)
        exposed = threshold(chips, 0.715, 0.765)

        rust_noise = add(mul(streak, 0.55), mul(medium, 0.45))
        rust_run = threshold(rust_noise, 0.64, 0.78)
        rust_run = mul(rust_run, wear * 0.56)
        rust_color = mix((0.064, 0.019, 0.008, 1.0),
                         (0.285, 0.088, 0.023, 1.0), grain)
        base = mix(base, rust_color, rust_run)
        base = mix(base, (0.165, 0.056, 0.025, 1.0), primer)
        bare = mix((0.083, 0.095, 0.096, 1.0),
                   (0.29, 0.31, 0.305, 1.0), grain)
        oxidation = threshold(add(mul(broad, 0.48), mul(streak, 0.52)),
                              0.42, 0.65)
        exposed_color = mix(bare, rust_color, oxidation)
        base = mix(base, exposed_color, exposed)
        metal = add(mul(metallic, sub(1.0, primer)),
                    mul(mul(exposed, sub(1.0, oxidation)), 0.87))
        rough = add(rough, mul(primer, 0.13))
        rough = sub(rough, mul(mul(exposed, sub(1.0, oxidation)), 0.22))
        height = sub(height, mul(primer, 0.20))

    if kind == "deck":
        split = node("ShaderNodeSeparateXYZ")
        connect(obj, split.inputs[0])

        def plate_joint(value, pitch, shift):
            v = math_node("PINGPONG", add(value, shift), pitch * 0.5)
            return sub(1.0, threshold(v, 0.0015, 0.0065))

        seam_x = plate_joint(split.outputs[0], 1.92, 0.74)
        seam_y = plate_joint(split.outputs[1], 2.36, 0.39)
        seam = maximum(seam_x, seam_y)
        base = mix(base, (0.058, 0.065, 0.063, 1.0), mul(seam, 0.60))
        aggregate = noise(pos, 390.0, 2.4, 0.68)
        grit = threshold(aggregate, 0.44, 0.58)
        height = add(mul(height, 0.35), mul(grit, 0.65))
        height = sub(height, mul(seam, 0.23))
        rough = add(rough, mul(grit, 0.085))
        bump_distance = 0.0023
        bump_strength = 0.47

    elif kind == "metal":
        scratches = noise(vector_math("MULTIPLY", pos, (9.0, 2.0, 135.0)),
                          1.2, 2.3)
        base = mix(base, (0.37, 0.39, 0.38, 1.0),
                   mul(threshold(scratches, 0.61, 0.78), 0.32))
        oxide = mul(threshold(add(mul(streak, 0.6), mul(grain, 0.4)),
                              0.59, 0.77), wear)
        base = mix(base, (0.115, 0.041, 0.013, 1.0), oxide)
        metal = mul(metallic, sub(1.0, mul(oxide, 0.83)))
        rough = add(rough, mul(oxide, 0.27))
        height = add(mul(scratches, 0.36), mul(height, 0.64))
        bump_distance = 0.00048
        bump_strength = 0.17

    elif kind == "glassfiber":
        fiber = noise(vector_math("MULTIPLY", pos, (120.0, 16.0, 95.0)),
                      1.0, 2.7)
        yellowing = threshold(add(mul(broad, 0.60), mul(streak, 0.40)),
                              0.52, 0.72)
        base = mix(base, (0.58, 0.52, 0.36, 1.0), mul(yellowing, 0.20))
        height = add(mul(fiber, 0.28), mul(height, 0.72))
        bump_distance = 0.00055
        bump_strength = 0.19

    elif kind == "rubber":
        bump_distance = 0.00065
        bump_strength = 0.18

    elif kind == "webbing":
        weave = noise(vector_math("MULTIPLY", pos, (440.0, 65.0, 440.0)),
                      1.0, 1.7)
        height = add(mul(weave, 0.72), mul(grain, 0.28))
        bump_distance = 0.001
        bump_strength = 0.36

    elif kind == "dark":
        base = mix(rgba(color, 0.60), rgba(color, 1.4), medium)
        bump_distance = 0.0005
        bump_strength = 0.1

    bump = node("ShaderNodeBump", 630, -280)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_distance
    connect(height, bump.inputs["Height"])
    connect(base, bsdf.inputs["Base Color"])
    connect(metal, bsdf.inputs["Metallic"])
    connect(rough, bsdf.inputs["Roughness"])
    connect(bump.outputs["Normal"], bsdf.inputs["Normal"])

    material_indices[name] = len(materials)
    materials.append(mat)
    return len(materials) - 1


deck_mat = make_material("Grey aggregate deck coating",
                         (0.155, 0.184, 0.188), 0.06, 0.64, "deck", 0.82, 1)
steel_paint = make_material("Weathered blue grey ship steel",
                            (0.128, 0.163, 0.173), 0.12, 0.48, "paint", 0.72, 2)
white_paint = make_material("Aged marine ivory enamel",
                            (0.61, 0.646, 0.604), 0.04, 0.49, "paint", 0.54, 3)
dark_paint = make_material("Deep Atlantic hull enamel",
                           (0.024, 0.043, 0.057), 0.13, 0.43, "paint", 0.78, 4)
buff = make_material("Faded orange buff machinery paint",
                     (0.572, 0.238, 0.057), 0.10, 0.44, "paint", 0.77, 5)
buff_dark = make_material("Oxidized ochre casting paint",
                          (0.330, 0.114, 0.025), 0.12, 0.51, "paint", 0.91, 6)
iron = make_material("Wet blackened iron",
                     (0.057, 0.068, 0.069), 0.69, 0.37, "metal", 0.74, 7)
galv = make_material("Salt dulled galvanized steel",
                     (0.265, 0.297, 0.294), 0.79, 0.37, "metal", 0.26, 8)
bright = make_material("Hand polished steel",
                       (0.34, 0.375, 0.37), 0.88, 0.245, "metal", 0.15, 9)
chain_mat = make_material("Oiled anchor chain",
                          (0.093, 0.082, 0.065), 0.77, 0.35, "metal", 0.78, 10)
rubber = make_material("Graphite rubber and gaskets",
                       (0.018, 0.022, 0.022), 0.0, 0.66, "rubber", 0.4, 11)
shadow = make_material("Dark interior steel",
                       (0.008, 0.011, 0.012), 0.13, 0.65, "dark", 0.3, 12)
grp = make_material("Chalked white liferaft glass fibre",
                    (0.765, 0.796, 0.751), 0.0, 0.43, "glassfiber", 0.27, 13)
strap_mat = make_material("Weathered charcoal retaining webbing",
                          (0.043, 0.055, 0.052), 0.0, 0.73, "webbing", 0.36, 14)
red = make_material("Release lever vermilion enamel",
                    (0.51, 0.049, 0.015), 0.05, 0.41, "paint", 0.41, 15)
tote_mat = make_material("Scuffed grey green moulded stores",
                         (0.112, 0.176, 0.158), 0.0, 0.60, "rubber", 0.69, 16)
shelf_mat = make_material("Galvanized storage framing",
                          (0.19, 0.235, 0.226), 0.53, 0.48, "metal", 0.53, 17)
cream = make_material("Warm off white service housings",
                      (0.495, 0.509, 0.452), 0.05, 0.49, "paint", 0.44, 18)

# ---------------------------------------------------------------------------
# Closed solid builders. Geometry is accumulated directly into a single mesh.
# ---------------------------------------------------------------------------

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

DEFAULT_EDGE = (1.0, 1.0, 1.0)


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


def qpick(values):
    return values[quality]


def V(value):
    return Vector(value)


def frame(axis, reference=None):
    w = V(axis).normalized()
    if reference is None:
        reference = X if abs(w.x) < 0.85 else Y
    u = V(reference) - w * w.dot(V(reference))
    if u.length_squared < 1.0e-12:
        ref = Z if abs(w.z) < 0.85 else X
        u = ref - w * ref.dot(w)
    u.normalize()
    v = w.cross(u).normalized()
    return u, v, w


def add_vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def add_face(indices, mat, detail, smooth=False, metrics=None):
    global triangles
    ids = tuple(indices)
    if len(ids) < 3:
        return
    faces.append(ids)
    face_materials.append(mat)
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


def rectangular_metrics(width, height):
    return [
        ((0.0, 0.0, 1.0), (width, height, 1.0)),
        ((width, 0.0, 1.0), (0.0, height, 1.0)),
        ((width, height, 1.0), (0.0, 0.0, 1.0)),
        ((0.0, height, 1.0), (width, 0.0, 1.0)),
    ]


def mark_loop_sharp(ring):
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        sharp_edges.add((min(a, b), max(a, b)))


def ring_faces(rings, mat, detail, smooth=True, cyclic=False,
               cap=True, cap_mats=None, cap_detail=None,
               hard_rings=(), edge_metrics=False):
    count = len(rings)
    sides = len(rings[0])
    sections = count if cyclic else count - 1
    for k in range(sections):
        a = rings[k]
        b = rings[(k + 1) % count]
        material = mat[k] if isinstance(mat, (tuple, list)) else mat
        sm = smooth[k] if isinstance(smooth, (tuple, list)) else smooth
        det = detail[k] if isinstance(detail, (tuple, list)) else detail
        for i in range(sides):
            j = (i + 1) % sides
            ids = (a[i], a[j], b[j], b[i])
            metrics = None
            if edge_metrics:
                width = (V(verts[a[i]]) - V(verts[a[j]])).length
                height = (V(verts[a[i]]) - V(verts[b[i]])).length
                metrics = rectangular_metrics(width, height)
            add_face(ids, material, det, sm, metrics)

    for k in hard_rings:
        mark_loop_sharp(rings[k % count])

    if cap and not cyclic:
        start_mat = mat[0] if isinstance(mat, (tuple, list)) else mat
        end_mat = mat[-1] if isinstance(mat, (tuple, list)) else mat
        d0 = detail[0] if isinstance(detail, (tuple, list)) else detail
        d1 = detail[-1] if isinstance(detail, (tuple, list)) else detail
        if cap_mats is not None:
            start_mat, end_mat = cap_mats
        if cap_detail is not None:
            d0, d1 = cap_detail
        add_face(tuple(reversed(rings[0])), start_mat, d0)
        add_face(rings[-1], end_mat, d1)
        mark_loop_sharp(rings[0])
        mark_loop_sharp(rings[-1])


def rect_points(hx, hy, cut=0.0):
    if cut <= 0.00001:
        return [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    c = min(cut, hx * 0.79, hy * 0.79)
    return [
        (-hx + c, -hy), (hx - c, -hy),
        (hx, -hy + c), (hx, hy - c),
        (hx - c, hy), (-hx + c, hy),
        (-hx, hy - c), (-hx, -hy + c),
    ]


def box(center, size, mat, detail=0.5, cut=0.0, bevel=0.0,
        basis=None, top_mat=None, bottom_mat=None):
    c = V(center)
    hx, hy, hz = (float(s) * 0.5 for s in size)
    u, v, w = basis if basis is not None else (X, Y, Z)
    bevel = min(bevel, hx * 0.35, hy * 0.35, hz * 0.44)
    if bevel > 0.00001:
        cut = max(cut, bevel * 1.45)
        sections = [
            (-hz, bevel), (-hz + bevel, 0.0),
            (hz - bevel, 0.0), (hz, bevel)
        ]
    else:
        sections = [(-hz, 0.0), (hz, 0.0)]
    rings = []
    planar = []
    for z, inset in sections:
        pts = rect_points(hx - inset, hy - inset,
                          max(0.0001, cut - inset * 0.45) if cut else 0.0)
        planar.append(pts)
        rings.append([add_vertex(c + u * x + v * y + w * z) for x, y in pts])

    ring_faces(rings, mat, detail, smooth=False, cap=False,
               edge_metrics=True)

    def cap_metric(points):
        return [((x + hx, y + hy, 1.0), (hx - x, hy - y, 1.0))
                for x, y in points]

    add_face(tuple(reversed(rings[0])),
             mat if bottom_mat is None else bottom_mat,
             max(0.15, detail * 0.55), False,
             list(reversed(cap_metric(planar[0]))))
    add_face(rings[-1], mat if top_mat is None else top_mat,
             detail, False, cap_metric(planar[-1]))


def beam(a, b, width, depth, mat, detail=0.5, reference=None, cut=0.0):
    a, b = V(a), V(b)
    delta = b - a
    if delta.length < 0.0001:
        return
    box((a + b) * 0.5, (width, depth, delta.length), mat, detail,
        cut=cut, basis=frame(delta, reference))


def prism(origin, polygon, thickness, mat, detail=0.5, basis=None,
          top_mat=None, bottom_mat=None):
    origin = V(origin)
    u, v, w = basis if basis is not None else (X, Y, Z)
    pts = list(polygon)
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] -
               pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts)))
    if area < 0.0:
        pts.reverse()
    rings = []
    for z in (-thickness * 0.5, thickness * 0.5):
        rings.append([add_vertex(origin + u * x + v * y + w * z)
                      for x, y in pts])
    ring_faces(rings, mat, detail, False, cap=False, edge_metrics=True)
    add_face(tuple(reversed(rings[0])),
             mat if bottom_mat is None else bottom_mat,
             max(0.15, detail * 0.45))
    add_face(rings[1], mat if top_mat is None else top_mat, detail)


def lathe(center, profile, mat, detail=0.5, n=16, axis=Z,
          reference=None, scale=(1.0, 1.0), cyclic=False,
          caps=None, hard=None, phase=0.0):
    center = V(center)
    u, v, w = frame(axis, reference)
    rings = []
    for axial, radius in profile:
        ring = []
        for i in range(n):
            angle = TAU * i / n + phase
            p = center + w * axial
            p += u * (cos(angle) * radius * scale[0])
            p += v * (sin(angle) * radius * scale[1])
            ring.append(add_vertex(p))
        rings.append(ring)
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
                if a.normalized().dot(b.normalized()) < 0.64:
                    hard.append(i)
    ring_faces(rings, mat, detail, True, cyclic=cyclic, cap=not cyclic,
               cap_mats=caps, hard_rings=hard)


def cylinder(center, radius, length, mat, detail=0.5,
             n=12, axis=Z, reference=None, phase=0.0):
    lathe(center, [(-length * 0.5, radius), (length * 0.5, radius)],
          mat, detail, n, axis, reference, phase=phase)


def rod(a, b, radius, mat, detail=0.5, n=10):
    a, b = V(a), V(b)
    d = b - a
    if d.length > 0.0001:
        cylinder((a + b) * 0.5, radius, d.length, mat, detail, n, d)


def tube(path, radius, mat, detail=0.5, n=8, closed=False,
         reference=None):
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
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        ring = []
        for j in range(n):
            a = TAU * j / n
            ring.append(add_vertex(p + r * (cos(a) * u + sin(a) * v)))
        rings.append(ring)
    ring_faces(rings, mat, detail, True, cyclic=closed, cap=not closed)


def bolt(position, normal=Z, radius=0.018, mat=galv, detail=0.8,
         priority=1, height=None):
    if height is None:
        height = radius * 0.78
    fasteners.append((priority, V(position), V(normal).normalized(),
                      radius, mat, detail, height))


def bolt_circle(center, radius, count, size, mat=galv, detail=0.8,
                axis=Z, priority=1, phase=0.0):
    c = V(center)
    u, v, w = frame(axis)
    for i in range(count):
        a = TAU * i / count + phase
        bolt(c + radius * (cos(a) * u + sin(a) * v), w,
             size, mat, detail, priority)


def foot_plate(x, y, z, sx, sy, mat, detail=0.8, bolts=True):
    box((x, y, z + 0.022), (sx, sy, 0.052), mat, detail,
        cut=min(0.045, sx * 0.09, sy * 0.09))
    if bolts:
        for dx in (-sx * 0.36, sx * 0.36):
            for dy in (-sy * 0.36, sy * 0.36):
                bolt((x + dx, y + dy, z + 0.047), Z,
                     0.016, galv, detail, 1)


def capsule_outline(half_straight, radius, ends):
    pts = []
    for i in range(ends + 1):
        a = -PI * 0.5 + PI * i / ends
        pts.append((half_straight + radius * cos(a), radius * sin(a)))
    for i in range(ends + 1):
        a = PI * 0.5 + PI * i / ends
        pts.append((-half_straight + radius * cos(a), radius * sin(a)))
    return pts


def capsule_ring(center, basis, straight, profile, mat, detail, ends=5):
    c = V(center)
    u, v, w = basis
    rings = []
    for axial, radius in profile:
        points = capsule_outline(straight, radius, ends)
        rings.append([add_vertex(c + u * x + v * y + w * axial)
                      for x, y in points])
    ring_faces(rings, mat, detail, True, cyclic=True, cap=False,
               hard_rings=(0, len(rings) // 2))


# ---------------------------------------------------------------------------
# Raised forecastle, contributing bulkheads and the lower-deck companionway.
# ---------------------------------------------------------------------------

def build_structure():
    stations = [
        (-26.45, 4.45), (-27.55, 4.338), (-28.88, 4.135),
        (-30.075, 3.855), (-30.83, 3.52), (-31.57, 3.075),
        (-32.29, 2.49), (-32.94, 1.79), (-33.49, 1.015),
        (-33.84, 0.43), (-33.97, 0.13)
    ]
    deck_outline = [(-width, y) for y, width in stations]
    deck_outline += [(width, y) for y, width in reversed(stations)]

    prism((0, 0, 2.335), deck_outline, 0.09,
          steel_paint, 1.0, top_mat=deck_mat, bottom_mat=white_paint)

    # Transverse aft boundary and the two clear access openings.
    box((0, -30.01, 1.15), (7.71, 0.13, 2.31), white_paint, 0.55)
    for x in (-3.34, 3.34):
        box((x, -26.50, 1.19), (2.22, 0.10, 2.38), white_paint, 0.85)
    box((0, -26.50, 1.19), (1.94, 0.10, 2.38), white_paint, 0.85)

    for x in (0.95, 2.25):
        box((x, -28.11, 1.14), (0.10, 3.08, 2.31),
            white_paint, 0.65)
    box((0, -28.28, 1.16), (0.11, 3.49, 2.31), white_paint, 0.6)

    for s in (-1, 1):
        cx = s * 1.60
        for x in (s * 0.98, s * 2.22):
            box((x, -26.50, 1.15), (0.09, 0.17, 2.30),
                steel_paint, 1.0)
            box((x, -26.50, 1.10),
                (0.03 if abs(x) < 1.5 else 0.02, 0.20, 0.86),
                galv, 1.0)
            for z in (0.22, 0.69, 1.54, 2.08):
                bolt((x, -26.414, z), Y, 0.012, galv, 0.9, 2)

        box((cx, -26.50, 2.28), (1.26, 0.18, 0.11),
            steel_paint, 0.80)
        box((cx, -26.50, 0.03), (1.18, 0.20, 0.06),
            galv, 1.0)
        box((cx, -26.36, 2.24), (1.40, 0.03, 0.27),
            white_paint, 0.8)
        box((cx, -26.31, 2.41), (0.71, 0.21, 0.08),
            white_paint, 0.65, cut=0.022)
        # Hood returns and welded supports connect the rain shield.
        for dx in (-0.33, 0.33):
            box((cx + dx, -26.375, 2.363),
                (0.033, 0.158, 0.11), steel_paint, 0.6)

        # Enclosed overhead service fittings.
        box((cx, -27.87, 2.21), (0.18, 1.14, 0.07),
            galv, 0.35, cut=0.025)
        box((cx, -27.87, 2.16), (0.13, 1.07, 0.03),
            cream, 0.35, cut=0.015)
        for yy in (-28.32, -27.42):
            box((cx, yy, 2.267), (0.095, 0.075, 0.066),
                steel_paint, 0.25)
            box((cx, yy, 2.164), (0.155, 0.025, 0.045),
                galv, 0.35)

    # Structural returns at the forward corners of the enclosed stores recess.
    for x in (-3.79, 3.79):
        box((x, -29.915, 1.15), (0.095, 0.075, 2.29),
            steel_paint, 0.35)
    for x in (-3.36, -0.90, 0.46, 2.72):
        box((x, -28.25, 2.273), (0.075, 3.31, 0.058),
            white_paint, 0.25)

    # Lower companionway. The surveyed tread and nosing positions are kept.
    step_y = [-29.50, -29.32, -29.13, -28.95, -28.77, -28.58,
              -28.40, -28.22, -28.04, -27.85, -27.67, -27.49,
              -27.30, -27.12]
    step_z = [-2.71, -2.52, -2.33, -2.13, -1.94, -1.75,
              -1.56, -1.38, -1.19, -0.99, -0.80, -0.61,
              -0.42, -0.24]
    nose_y = [-29.41, -29.22, -29.04, -28.86, -28.67, -28.49,
              -28.31, -28.13, -27.94, -27.76, -27.58, -27.39,
              -27.21, -27.03]
    nose_z = [-2.66, -2.47, -2.28, -2.09, -1.90, -1.71,
              -1.52, -1.33, -1.14, -0.95, -0.75, -0.57,
              -0.38, -0.19]
    for y, z, ny, nz in zip(step_y, step_z, nose_y, nose_z):
        box((1.60, y, z), (1.19, 0.21, 0.09),
            steel_paint, 1.0, top_mat=deck_mat)
        box((1.60, ny, nz), (1.16, 0.03, 0.03), bright, 1.0)

    for x in (1.025, 2.175):
        beam((x, -29.655, -2.855), (x, -26.958, -0.055),
             0.065, 0.16, steel_paint, 0.7, X)
    for x in (0.95, 2.25):
        for y, z in ((-29.63, -2.39), (-28.30, -0.96), (-26.96, 0.46)):
            cylinder((x, y, z), 0.030, 0.93, galv, 0.9, 8)
        rod((x, -29.66, -1.95), (x, -26.94, 0.95),
            0.035, bright, 1.0, qpick((7, 8, 8, 10, 10, 12)))
        for y, z in ((-29.63, -2.79), (-28.30, -1.37), (-26.96, 0.045)):
            box((x, y, z), (0.12, 0.09, 0.089), steel_paint, 0.65)


def build_stores():
    shelf_x = (-0.48, -2.95)
    rows = (-27.35, -28.29, -29.25)
    levels = ((0.53, 0.33, 0.77, 0.67),
              (1.42, 1.22, 1.66, 1.55))

    for x in shelf_x:
        for z in (0.24, 1.13, 1.92):
            box((x, -28.28, z), (0.76, 3.07, 0.09),
                shelf_mat, 0.55)
        post_x = -0.47 if x > -1.0 else x
        for y in (-26.82, -28.84, -29.83):
            cylinder((post_x, y, 1.0), 0.035, 2.0,
                     shelf_mat, 0.55, 8)

        # Tapered moulded tubs, with deep interiors and reinforced carrier rims.
        for y in rows:
            sy = 0.79 if y == -27.35 else 0.80
            for z, base_z, rim_z, handle_z in levels:
                box((x, y, base_z), (0.61, sy, 0.06),
                    shelf_mat, 0.55)
                rings = []
                tub_sections = [
                    (z - 0.235, 0.256, sy * 0.425, 0.091),
                    (z - 0.180, 0.277, sy * 0.455, 0.100),
                    (z + 0.200, 0.302, sy * 0.497, 0.100),
                    (z + 0.232, 0.302, sy * 0.497, 0.095),
                    (z + 0.232, 0.275, sy * 0.464, 0.085),
                    (z - 0.175, 0.236, sy * 0.403, 0.079),
                ]
                for zz, hx, hy, cut in tub_sections:
                    rings.append([add_vertex((x + dx, y + dy, zz))
                                  for dx, dy in rect_points(hx, hy, cut)])
                ring_faces(rings, [tote_mat, tote_mat, shelf_mat,
                                   shelf_mat, tote_mat],
                           [0.35, 0.60, 0.65, 0.65, 0.35],
                           False, cap=True, cap_mats=(tote_mat, tote_mat))

                for side in (-1, 1):
                    yy = y + side * sy * 0.5
                    box((x, yy, rim_z), (0.67, 0.06, 0.06),
                        shelf_mat, 0.65)
                    box((x + side * 0.305, y, rim_z),
                        (0.06, sy, 0.06), shelf_mat, 0.65)
                    box((post_x, yy + side * 0.01, handle_z),
                        (0.29, 0.04, 0.06), galv, 0.7)
                    for dx in (-0.12, 0.12):
                        bolt((post_x + dx, yy + side * 0.029, handle_z),
                             Y * side, 0.010, iron, 0.6, 3)

    # Three fixed hose coils retained to the forward bulkhead.
    # The alternating depths keep adjacent coils clear.
    for i, x in enumerate((-1.0, -1.68, -2.36)):
        cy = -29.85 + (0.024 if i % 2 else -0.024)
        center = V((x, cy, 1.21))
        radii = (0.356, 0.325, 0.297, 0.271, 0.246)
        rings = []
        profile = []
        for j, r in enumerate(radii):
            profile.extend([
                (0.001, r + 0.024),
                (0.025, r + 0.011),
                (0.025, r - 0.009),
                (0.001, r - 0.023),
            ])
        # A continuous moulded spiral-like corrugated face with a solid back.
        # Keep successive radial ridges monotone and free of self-intersection.
        profile = [
            (-0.024, 0.374), (-0.006, 0.380),
            (0.019, 0.369), (0.025, 0.355),
            (0.005, 0.342), (0.025, 0.329),
            (0.005, 0.315), (0.025, 0.301),
            (0.005, 0.287), (0.025, 0.273),
            (0.005, 0.259), (0.022, 0.248),
            (0.011, 0.231), (-0.022, 0.232),
        ]
        if quality <= 1:
            profile = [profile[k] for k in (0, 1, 3, 4, 5, 6, 7, 8,
                                             9, 10, 11, 12, 13)]
        lathe(center, profile, rubber, 0.55,
              qpick((12, 14, 16, 18, 20, 22)), Y, X,
              cyclic=True, hard=(0, 1, len(profile) - 1))
        box((x, -29.908, 1.47), (0.10, 0.095, 0.32),
            steel_paint, 0.55)
        box((x, cy + 0.027, 1.525), (0.052, 0.025, 0.205),
            shelf_mat, 0.65)
        box((x, cy - 0.012, 1.620), (0.055, 0.104, 0.037),
            shelf_mat, 0.55)
        bolt((x, cy + 0.042, 1.575), Y, 0.014, galv, 0.6, 2)


# ---------------------------------------------------------------------------
# External access ladder. The inclined flight terminates at the aft deck edge.
# The level landing and handrails continue forward into the foredeck.
# ---------------------------------------------------------------------------

def build_deck_ladder():
    # The upper flight has no individual tread centres in the supplied survey.
    # Its landing is flush with the walked deck and its rails use the surveyed
    # coordinates. The lower companionway above uses every supplied tread.
    tread_count = 9
    run0, run1 = -25.60, -26.375
    rise = DECK / tread_count

    for i in range(tread_count):
        t = i / (tread_count - 1)
        y = run0 + (run1 - run0) * t
        top = rise * (i + 1)
        box((3.0, y, top - 0.031), (0.755, 0.163, 0.062),
            steel_paint, 1.0, top_mat=deck_mat)
        box((3.0, y + 0.067, top + 0.001),
            (0.717, 0.030, 0.020), galv, 1.0)
        for s in (-1, 1):
            bolt((3.0 + s * 0.345, y, top), Z, 0.011,
                 galv, 1.0, 3)

    for x in (2.58, 3.42):
        beam((x, -25.506, 0.018), (x, -26.433, 2.356),
             0.084, 0.125, steel_paint, 1.0, X)
        box((x, -25.555, 0.026), (0.145, 0.24, 0.052),
            steel_paint, 1.0, cut=0.018)
        bolt((x, -25.477, 0.052), Z, 0.018, galv, 1.0, 0)

        for y, z in ((-25.594, 0.244), (-25.985, 1.292),
                     (-26.35, 2.242)):
            box((x, y, z), (0.103, 0.109, 0.088),
                steel_paint, 0.85)

        # The horizontal handhold is centred at y -26.48 and z 3.15.
        rail_path = [
            (x, -25.535, 0.65),
            (x, -25.535, 0.895),
            (x, -25.574, 1.030),
            (x, -26.015, 3.020),
            (x, -26.046, 3.102),
            (x, -26.105, 3.150),
            (x, -26.830, 3.150),
            (x, -26.880, 3.132),
            (x, -26.900, 3.078),
            (x, -26.900, 2.375),
        ]
        tube(rail_path, 0.041, bright, 1.0,
             qpick((7, 8, 8, 10, 10, 12)), reference=X)
        rod((x, -25.535, 0.687), (x, -25.617, 0.277),
            0.036, galv, 1.0, 8)
        rod((x, -25.818, 2.131), (x, -26.005, 1.347),
            0.030, galv, 0.95, 8)
        cylinder((x, -26.90, 2.76), 0.045, 0.77,
                 galv, 1.0, 10)
        foot_plate(x, -26.90, DECK, 0.165, 0.18,
                   steel_paint, 1.0, False)
        for dy in (-0.056, 0.056):
            bolt((x, -26.90 + dy, 2.427), Z,
                 0.014, galv, 1.0, 0)


# ---------------------------------------------------------------------------
# Bow splash plate, welded stays, rolled cap and closed mooring chocks.
# ---------------------------------------------------------------------------

def build_breakwater():
    half = [
        (3.775, -30.06, 2.72),
        (3.443, -30.805, 2.89),
        (3.001, -31.53, 3.015),
        (2.420, -32.245, 3.105),
        (1.733, -32.881, 3.174),
        (0.972, -33.422, 3.21),
        (0.392, -33.754, 3.23),
        (0.117, -33.872, 3.235),
    ]
    points = [V((-x, y, z)) for x, y, z in half]
    points += [V((x, y, z)) for x, y, z in reversed(half)]

    inners = []
    bottom_out = []
    bottom_in = []
    top_out = []
    top_in = []
    cap_path = []
    for i, p in enumerate(points):
        p0 = points[max(0, i - 1)]
        p1 = points[min(len(points) - 1, i + 1)]
        t = V((p1.x - p0.x, p1.y - p0.y, 0)).normalized()
        inward = Z.cross(t).normalized()
        inners.append(inward)
        b = V((p.x, p.y, DECK - 0.009))
        top = p + inward * 0.072
        bottom_out.append(add_vertex(b))
        bottom_in.append(add_vertex(b + inward * 0.033))
        top_out.append(add_vertex(top))
        top_in.append(add_vertex(top + inward * 0.033))
        cap_path.append(top + inward * 0.0165)

    for i in range(len(points) - 1):
        j = i + 1
        width = (points[j] - points[i]).length
        h = (points[i].z + points[j].z) * 0.5 - DECK
        add_face((bottom_out[i], bottom_out[j], top_out[j], top_out[i]),
                 dark_paint, 0.45, False, rectangular_metrics(width, h))
        add_face((bottom_in[j], bottom_in[i], top_in[i], top_in[j]),
                 white_paint, 0.8, False, rectangular_metrics(width, h))
        add_face((top_out[i], top_out[j], top_in[j], top_in[i]),
                 steel_paint, 0.75)
        add_face((bottom_in[i], bottom_in[j], bottom_out[j], bottom_out[i]),
                 steel_paint, 0.2)

    add_face((bottom_out[0], top_out[0], top_in[0], bottom_in[0]),
             steel_paint, 0.65)
    add_face((bottom_in[-1], top_in[-1], top_out[-1], bottom_out[-1]),
             steel_paint, 0.65)

    tube(cap_path, 0.035, galv, 0.85, qpick((6, 7, 8, 8, 9, 10)),
         reference=Z)

    for i in (0, 2, 4, 6, 9, 11, 13, 15):
        p = points[i]
        inward = inners[i]
        t = inward.cross(Z).normalized()
        root = V((p.x, p.y, DECK)) + inward * 0.024
        h = p.z - DECK
        polygon = [(0.0, -0.006), (0.236, -0.006),
                   (0.219, 0.061), (0.104, h * 0.76),
                   (0.068, h - 0.035)]
        prism(root, polygon, 0.031, steel_paint, 0.7,
              basis=(inward, Z, t))
        beam(root + inward * 0.211 + Z * 0.039,
             root + inward * 0.075 + Z * (h - 0.041),
             0.050, 0.035, white_paint, 0.65, t)

    # Four Panama-style oval fairleads on fixed foundations.
    for idx in (1, 4, 10, 13):
        a = cap_path[idx]
        b = cap_path[idx + 1]
        t = V((b.x - a.x, b.y - a.y, 0)).normalized()
        out = t.cross(Z).normalized()
        c = (a + b) * 0.5
        c += Z * 0.126
        basis = (t, Z, out)
        profile = [
            (-0.083, 0.112), (-0.067, 0.139),
            (0.063, 0.139), (0.085, 0.114),
            (0.081, 0.089), (0.053, 0.075),
            (-0.054, 0.075), (-0.082, 0.089),
        ]
        capsule_ring(c, basis, 0.119, profile,
                     [buff_dark, buff, buff, galv,
                      bright, bright, bright, galv],
                     0.87, qpick((3, 3, 4, 4, 5, 5)))
        box(c - Z * 0.131, (0.48, 0.15, 0.058),
            buff_dark, 0.75, cut=0.035, basis=(t, -out, Z))
        for s in (-1, 1):
            bolt(c + t * (s * 0.192) - Z * 0.101,
                 Z, 0.016, galv, 0.8, 1)


# ---------------------------------------------------------------------------
# Bitts, hatch coaming, hinges, dogs, locker and gooseneck ventilators.
# ---------------------------------------------------------------------------

def build_bitts():
    count = qpick((10, 12, 14, 16, 18, 20))
    for x in (-1.4, 1.4):
        for y in (-30.45, -32.31):
            foot_plate(x, y, 2.376, 0.50, 0.48,
                       dark_paint, 0.90)
            profile = [
                (2.392, 0.184), (2.425, 0.184),
                (2.453, 0.165), (2.832, 0.165),
                (2.862, 0.177), (2.866, 0.205),
                (2.879, 0.210), (2.905, 0.210),
                (2.915, 0.198),
            ]
            lathe((x, y, 0), profile,
                  [dark_paint, dark_paint, iron, iron,
                   iron, galv, iron, galv],
                  0.95, count, caps=(dark_paint, iron))
            for s in (-1, 1):
                prism((x, y, 2.403),
                      [(0.11, 0.0), (0.227, 0.0),
                       (0.219, 0.04), (0.15, 0.155)],
                      0.038, dark_paint, 0.75,
                      basis=(Y * s, Z, X * s))


def build_hatch():
    x, y = 0.04, -32.10
    box((x, y, 2.426), (1.33, 1.13, 0.108),
        steel_paint, 0.9, cut=0.124)
    box((x, y, 2.505), (1.247, 1.047, 0.161),
        steel_paint, 0.95, cut=0.104)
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
                     0.046, 0.033, iron, 0.95, 10, X)
        box((x + dx, y + 0.445, 2.654), (0.124, 0.239, 0.026),
            galv, 1.0, cut=0.019)
        for dy in (0.384, 0.466):
            bolt((x + dx, y + dy, 2.667), Z, 0.013, iron, 1.0, 0)

    dogs = [
        (-0.625, -0.285, 0.0), (-0.625, 0.238, 0.0),
        (0.625, -0.285, PI), (0.625, 0.238, PI),
        (-0.305, -0.529, PI * 0.5), (0.305, -0.529, PI * 0.5)
    ]
    for dx, dy, a in dogs:
        p = V((x + dx, y + dy, 2.654))
        direction = V((cos(a), sin(a), 0))
        across = Z.cross(direction)
        cylinder(p + Z * 0.006, 0.044, 0.045, iron, 1.0, 10)
        box(p + direction * 0.046 + Z * 0.027,
            (0.168, 0.055, 0.033), galv, 1.0,
            cut=0.014, basis=(direction, across, Z))
        cylinder(p + Z * 0.057, 0.026, 0.032, bright, 1.0, 6)
        bolt(p + direction * 0.102 + Z * 0.044,
             Z, 0.012, iron, 1.0, 2)

    # A folded lifting handle, with steel ears fixed through the lid.
    for dx in (-0.112, 0.112):
        box((x + dx, y - 0.141, 2.662),
            (0.047, 0.078, 0.035), galv, 1.0, cut=0.009)
    tube([(x - 0.112, y - 0.14, 2.674),
          (x - 0.112, y - 0.228, 2.685),
          (x - 0.089, y - 0.247, 2.688),
          (x + 0.089, y - 0.247, 2.688),
          (x + 0.112, y - 0.228, 2.685),
          (x + 0.112, y - 0.14, 2.674)],
         0.014, bright, 1.0, 7, reference=Z)


def build_locker():
    x, y = 2.92, -29.73
    for dx in (-0.40, 0.40):
        for dy in (-0.235, 0.235):
            box((x + dx, y + dy, 2.446), (0.085, 0.105, 0.144),
                steel_paint, 0.65)
            box((x + dx, y + dy, 2.395), (0.15, 0.13, 0.036),
                steel_paint, 0.75)
            bolt((x + dx, y + dy + 0.039, 2.416),
                 Z, 0.013, galv, 0.8, 2)
    box((x, y, 2.785), (1.015, 0.630, 0.625),
        white_paint, 0.90, cut=0.045, bevel=0.014)
    box((x, y, 3.103), (1.038, 0.652, 0.034),
        rubber, 0.85, cut=0.044)
    box((x, y, 3.146), (1.091, 0.707, 0.073),
        white_paint, 0.95, cut=0.054, bevel=0.012,
        top_mat=steel_paint)

    for dx in (-0.32, 0.32):
        cylinder((x + dx, y - 0.331, 3.103),
                 0.030, 0.154, galv, 0.8, 8, X)
        box((x + dx, y - 0.316, 3.045), (0.090, 0.034, 0.148),
            galv, 0.8, cut=0.012)
        box((x + dx, y + 0.324, 3.049), (0.091, 0.025, 0.176),
            galv, 1.0, cut=0.012)
        box((x + dx, y + 0.350, 3.031), (0.057, 0.036, 0.105),
            iron, 1.0, cut=0.012)
        cylinder((x + dx, y + 0.365, 3.072),
                 0.020, 0.097, bright, 1.0, 8, X)
        for dz in (-0.062, 0.062):
            bolt((x + dx, y + 0.340, 3.049 + dz),
                 Y, 0.010, bright, 0.95, 1)

    # Drainage gap under the locker and pressed side returns.
    for dx in (-0.491, 0.491):
        box((x + dx, y, 2.527), (0.043, 0.651, 0.055),
            steel_paint, 0.8)


def build_vents():
    n = qpick((10, 12, 14, 16, 18, 20))
    for s in (-1, 1):
        x = s * 3.924
        y = -27.115
        cylinder((x, y, 2.408), 0.218, 0.064, steel_paint, 0.8, n)
        bolt_circle((x, y, 2.440), 0.179, 6, 0.015, galv, 0.85,
                    priority=1, phase=0.28)
        lathe((x, y, 0),
              [(2.43, 0.148), (2.47, 0.149),
               (2.49, 0.123), (3.035, 0.123),
               (3.052, 0.144), (3.100, 0.144)],
              [white_paint, white_paint, white_paint, galv, galv],
              0.75, n)

        # A flared cowl with a swept throat and recessed dark interior.
        c = V((x, y, 3.081))
        profiles = [
            (0.000, 0.000, 0.0, 0.133),
            (0.000, 0.089, 0.0, 0.144),
            (0.020, 0.164, 0.35, 0.160),
            (0.070, 0.226, 0.74, 0.179),
            (0.148, 0.263, 1.13, 0.197),
            (0.229, 0.276, PI * 0.5, 0.213),
            (0.314, 0.276, PI * 0.5, 0.224),
            (0.331, 0.276, PI * 0.5, 0.214),
            (0.331, 0.276, PI * 0.5, 0.190),
            (0.301, 0.276, PI * 0.5, 0.182),
            (0.207, 0.274, PI * 0.5, 0.161),
        ]
        rings = []
        for dy, dz, a, r in profiles:
            u = X
            v = Y * cos(a) - Z * sin(a)
            center = c + Y * dy + Z * dz
            rings.append([add_vertex(center + r * (
                u * cos(TAU * j / n) + v * sin(TAU * j / n)))
                for j in range(n)])
        ring_faces(rings,
                   [white_paint] * 6 + [galv, galv, iron, shadow],
                   [0.65] * 6 + [0.85, 0.85, 0.6, 0.4],
                   True, cap=True, cap_mats=(white_paint, shadow),
                   hard_rings=(6, 8, 9))
        # Fixed screen bars are contained by the rolled lip.
        for dx in (-0.084, 0.0, 0.084):
            h = sqrt(0.184 ** 2 - dx ** 2)
            rod((x + dx, y + 0.308, 3.357 - h),
                (x + dx, y + 0.308, 3.357 + h),
                0.009, galv, 0.60, 6)


# ---------------------------------------------------------------------------
# Twin vertical windlass, pocketed gypsies, chain runs and chain stoppers.
# ---------------------------------------------------------------------------

def build_windlass():
    n = qpick((12, 14, 16, 18, 20, 24))
    box((-1.0, -28.19, 2.57), (1.66, 1.22, 0.37),
        buff, 0.95, cut=0.087, bevel=0.018)
    # Flush service cover and pressed inspection flange.
    box((-1.0, -27.573, 2.58), (0.624, 0.023, 0.235),
        buff_dark, 0.95, cut=0.038,
        basis=(X, Y, Z))
    box((-1.0, -27.557, 2.58), (0.527, 0.018, 0.174),
        buff, 0.95, cut=0.012)
    for dx in (-0.277, 0.277):
        for dz in (-0.078, 0.078):
            bolt((-1.0 + dx, -27.558, 2.58 + dz),
                 Y, 0.014, galv, 1.0, 0)

    for x in (-1.71, -1.00, -0.29):
        for y in (-28.694, -27.686):
            bolt((x, y, 2.755), Z, 0.022, iron, 1.0, 0)

    for s, x in ((-1, -1.58), (1, -0.48)):
        y = -28.19
        base_profile = [
            (2.739, 0.292), (2.750, 0.315),
            (2.775, 0.320), (2.800, 0.318),
            (2.809, 0.288), (2.815, 0.221),
            (2.868, 0.221), (2.875, 0.279),
            (2.887, 0.298), (2.905, 0.298),
            (2.916, 0.255)
        ]
        lathe((x, y, 0), base_profile,
              [buff_dark, buff, iron, iron, bright,
               chain_mat, bright, iron, iron, buff_dark],
              1.0, n, caps=(buff_dark, buff_dark))

        # Cast pockets between the working faces of each wildcat.
        for i in range(10):
            a = TAU * i / 10.0 + (0.13 if s > 0 else 0.0)
            radial = V((cos(a), sin(a), 0))
            tangent = Z.cross(radial)
            c = V((x, y, 2.844)) + radial * 0.242
            box(c, (0.066, 0.052, 0.059), iron, 0.95,
                basis=(radial, tangent, Z))

        drum_profile = [
            (2.900, 0.254), (2.933, 0.255),
            (2.961, 0.237), (3.017, 0.225),
            (3.111, 0.228), (3.162, 0.245),
            (3.190, 0.255), (3.193, 0.305),
            (3.201, 0.320), (3.238, 0.320),
            (3.250, 0.303), (3.252, 0.310),
            (3.264, 0.320), (3.294, 0.320),
            (3.310, 0.300)
        ]
        lathe((x, y, 0), drum_profile,
              [buff_dark, iron, iron, bright, iron,
               iron, buff_dark, buff, buff, buff_dark,
               iron, buff, buff, buff],
              1.0, n, caps=(iron, buff))
        cylinder((x, y, 3.313), 0.142, 0.028, iron, 1.0, n)
        cylinder((x, y, 3.329), 0.104, 0.023, buff_dark, 1.0, 10)
        cylinder((x, y, 3.349), 0.053, 0.028, bright, 1.0, 6)
        bolt_circle((x, y, 3.310), 0.241, 8, 0.017,
                    galv, 1.0, priority=0, phase=0.21)
        bolt_circle((x, y, 3.331), 0.078, 4, 0.012,
                    bright, 1.0, priority=2, phase=0.39)

        # Chain entry through the windlass bed.
        in_x = x - s * 0.272
        lathe((in_x, -28.563, 0),
              [(2.746, 0.137), (2.767, 0.137),
               (2.785, 0.122), (2.785, 0.088),
               (2.770, 0.076), (2.751, 0.076)],
              [buff_dark, iron, galv, iron, shadow],
              0.9, qpick((8, 10, 12, 12, 14, 16)),
              caps=(buff_dark, shadow))

    # Housing hold-down brackets sit on the vertical faces.
    for x in (-1.715, -0.285):
        for y in (-28.79, -27.59):
            box((x, y, 2.501), (0.105, 0.051, 0.217),
                buff_dark, 0.85)
            normal = Y if y > -28.19 else -Y
            bolt((x, y + normal.y * 0.026, 2.525),
                 normal, 0.018, galv, 0.9, 1)


def chain_link(center, direction, across, index):
    t = V(direction).normalized()
    b = V(across).normalized()
    b = (b - t * t.dot(b)).normalized()
    normal = t.cross(b).normalized()
    half = 0.0405
    radius = 0.0405
    ends = qpick((3, 3, 4, 4, 5, 5))
    cross_segments = qpick((4, 5, 5, 6, 6, 7))
    outline = capsule_outline(half, radius, ends)
    points = [V(center) + t * x + b * y for x, y in outline]
    tube(points, 0.0155, chain_mat, 1.0, cross_segments,
         closed=True, reference=normal)
    if quality >= 3:
        rod(V(center) - b * 0.041, V(center) + b * 0.041,
            0.0105, iron, 0.9, 5)


def build_chain(s, drum_x):
    cy = -28.19
    r = 0.272
    pitch = 0.131
    entry = 0.360
    turn = PI * r
    straight = 2.065
    descent = 0.785
    total = entry + turn + straight + descent

    def path(distance):
        if distance < entry:
            f = distance / entry
            return V((drum_x - s * r,
                      cy - entry + distance,
                      2.834 - 0.105 * max(0.0, 1.0 - f * 2.2) ** 2))
        distance -= entry
        if distance < turn:
            angle = distance / r
            return V((drum_x - s * r * cos(angle),
                      cy + r * sin(angle), 2.842))
        distance -= turn
        if distance < straight:
            return V((drum_x + s * r, cy - distance, 2.842))
        d = distance - straight
        f = min(1.4, max(0.0, d / descent))
        return V((drum_x + s * r,
                  cy - straight - 0.647 * f,
                  2.842 - 0.431 * f ** 1.56))

    count = int(total / pitch) + 1
    for i in range(count):
        distance = i * pitch
        p = path(distance)
        t = (path(distance + 0.006) - path(distance - 0.006)).normalized()
        lateral = Z.cross(t)
        if lateral.length_squared < 0.0001:
            lateral = X.copy()
        lateral.normalize()
        across = lateral if i % 2 == 0 else t.cross(lateral)
        chain_link(p, t, across, i)

    # Heavy lipped hawse casting at the descending end.
    x = drum_x + s * r
    y = -30.91
    n = qpick((10, 12, 14, 16, 18, 20))
    lathe((x, y, 0),
          [(2.374, 0.195), (2.409, 0.200),
           (2.445, 0.180), (2.467, 0.147),
           (2.460, 0.124), (2.424, 0.108),
           (2.387, 0.105)],
          [buff_dark, buff_dark, iron, bright, iron, shadow],
          0.95, n, scale=(1.0, 1.38), caps=(steel_paint, shadow))
    for dx in (-0.145, 0.145):
        for dy in (-0.110, 0.110):
            bolt((x + dx, y + dy, 2.426), Z,
                 0.014, galv, 0.9, 2)


def build_stopper(x):
    y = -29.50
    foot_plate(x, y, DECK, 0.432, 0.615, buff_dark, 1.0)
    box((x, y, 2.512), (0.327, 0.496, 0.182),
        buff, 0.95, cut=0.044)

    for s in (-1, 1):
        xx = x + s * 0.122
        outline = [
            (-0.255, 2.547), (0.255, 2.547),
            (0.216, 2.756), (0.145, 2.879),
            (0.048, 2.922), (-0.036, 2.892),
            (-0.196, 2.724)
        ]
        prism((xx, y, 0), outline, 0.058,
              buff, 1.0, basis=(Y, Z, X))
        for dy in (-0.154, 0.138):
            bolt((xx + s * 0.030, y + dy, 2.663),
                 X * s, 0.021, galv, 0.95, 1)

    cylinder((x, y + 0.093, 2.854),
             0.039, 0.388, bright, 1.0, 10, X)
    for s in (-1, 1):
        cylinder((x + s * 0.188, y + 0.093, 2.854),
                 0.055, 0.034, iron, 1.0, 8, X)
        bolt((x + s * 0.205, y + 0.093, 2.854),
             X * s, 0.027, bright, 1.0, 0)

    # Pivoted pawl is modelled at its fixed working angle.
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

    # Chain support roller below the moving chain plane.
    cylinder((x, y - 0.179, 2.735),
             0.050, 0.202, iron, 0.85, 10, X)
    cylinder((x, y - 0.179, 2.735),
             0.021, 0.340, bright, 0.9, 8, X)


# ---------------------------------------------------------------------------
# Two weathered rigid liferaft containers in welded tube cradles.
# ---------------------------------------------------------------------------

def raft_strap(center, axial, side):
    c = V(center) + Y * axial
    # The circumferential webbing has a solid rectangular cross-section.
    angles = [-0.30 + (PI + 0.60) * i / 14.0 for i in range(15)]
    if quality <= 1:
        angles = [-0.30 + (PI + 0.60) * i / 10.0 for i in range(11)]
    rings = []
    for a in angles:
        radial = X * cos(a) + Z * sin(a)
        tangent = -X * sin(a) + Z * cos(a)
        # Y cross radial is opposite to tangent.
        local_u = -Y
        local_v = radial
        p = c + radial * 0.317
        corners = [(-0.024, -0.006), (0.024, -0.006),
                   (0.024, 0.006), (-0.024, 0.006)]
        rings.append([add_vertex(p + local_u * u + local_v * v)
                      for u, v in corners])
    ring_faces(rings, strap_mat, 1.0, smooth=False, cap=True)

    # Each end is anchored to a cradle rail.
    for s in (-1, 1):
        p = c + X * (s * 0.303) - Z * 0.093
        q = c + X * (s * 0.341) - Z * 0.180
        beam(p, q, 0.047, 0.014, strap_mat, 1.0, Y)
        box(q, (0.061, 0.074, 0.046), galv, 1.0, cut=0.010)
        bolt(q + X * (s * 0.031), X * s,
             0.013, bright, 1.0, 1)


def build_raft(s):
    x = s * 3.205
    y = -28.305
    z = 2.974
    center = V((x, y, z))
    n = qpick((12, 14, 16, 18, 20, 22))
    tube_n = qpick((6, 7, 8, 8, 9, 10))

    # Barrel profile includes moulded ribs, shallow recessed end flats,
    # rounded end caps and a broad interlocking central joint.
    left = [
        (-0.600, 0.177), (-0.595, 0.226),
        (-0.575, 0.263), (-0.548, 0.286),
        (-0.520, 0.297), (-0.469, 0.300),
        (-0.459, 0.308), (-0.445, 0.312),
        (-0.424, 0.312), (-0.412, 0.300),
        (-0.225, 0.300), (-0.213, 0.309),
        (-0.192, 0.312), (-0.172, 0.309),
        (-0.162, 0.300), (-0.045, 0.300),
        (-0.035, 0.307), (-0.026, 0.315),
    ]
    if quality == 0:
        left = [left[i] for i in (0, 1, 3, 4, 5, 7, 8, 9, 10, 12,
                                  13, 14, 15, 17)]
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

    # Slightly convex end rims surround the clear flat decal fields.
    for end in (-1, 1):
        axis = Y * end
        p = center + axis * 0.596
        lathe(p, [(-0.007, 0.176), (0.003, 0.180),
                  (0.010, 0.167), (0.010, 0.148),
                  (0.004, 0.143)],
              [grp, grp, grp, cream], 0.95, n, axis, X,
              caps=(grp, grp))

    # Fore and aft tubular saddle frames.
    for ay in (-0.348, 0.348):
        yy = y + ay
        for sx in (-1, 1):
            px = x + sx * 0.309
            box((px, yy, 2.407), (0.168, 0.152, 0.055),
                steel_paint, 0.80, cut=0.023)
            for dy in (-0.046, 0.046):
                bolt((px, yy + dy, 2.435), Z,
                     0.013, galv, 0.9, 1)
            rod((px, yy, 2.425),
                (x + sx * 0.342, yy, 2.795),
                0.024, galv, 0.9, tube_n)

        saddle = [
            (x - 0.343, yy, z - 0.087),
            (x - 0.341, yy, z - 0.172),
            (x - 0.276, yy, z - 0.254),
            (x - 0.179, yy, z - 0.312),
            (x, yy, z - 0.340),
            (x + 0.179, yy, z - 0.312),
            (x + 0.276, yy, z - 0.254),
            (x + 0.341, yy, z - 0.172),
            (x + 0.343, yy, z - 0.087)
        ]
        tube(saddle, 0.025, galv, 0.95, tube_n, reference=Y)

        for sx in (-1, 1):
            beam((x + sx * 0.306, yy, 2.453),
                 (x + sx * 0.177, yy, 2.665),
                 0.038, 0.042, steel_paint, 0.85, Y)

        raft_strap(center, ay, s)

    for sx in (-1, 1):
        rod((x + sx * 0.342, y - 0.505, 2.794),
            (x + sx * 0.342, y + 0.505, 2.794),
            0.024, galv, 0.95, tube_n)
        rod((x + sx * 0.305, y - 0.387, 2.487),
            (x + sx * 0.305, y + 0.387, 2.487),
            0.020, steel_paint, 0.75, tube_n)
        for end in (-1, 1):
            rod((x + sx * 0.342, y + end * 0.500, 2.794),
                (x + sx * 0.296, y + end * 0.558, 2.853),
                0.021, galv, 0.8, tube_n)

    # Inboard hydrostatic release, retaining pin and guarded pull lever.
    inside = -s
    rx = x + inside * 0.350
    box((rx, y, 2.765), (0.084, 0.263, 0.139),
        galv, 1.0, cut=0.018)
    box((rx + inside * 0.044, y, 2.775),
        (0.035, 0.184, 0.098), rubber, 1.0, cut=0.012)
    cylinder((rx + inside * 0.071, y - 0.033, 2.779),
             0.050, 0.065, cream, 1.0, 10, X)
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


# ---------------------------------------------------------------------------
# Assembly and adaptive silhouette tessellation.
# ---------------------------------------------------------------------------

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

    for s, drum_x in ((-1, -1.58), (1, -0.48)):
        build_chain(s, drum_x)
        build_stopper(drum_x + s * 0.272)

    for side in (-1, 1):
        build_raft(side)


# Select the richest global tessellation leaving room for the attachment
# hardware. No modifiers or hidden duplicate meshes consume the triangle budget.
chosen_quality = 0
for candidate in (5, 4, 3, 2, 1, 0):
    quality = candidate
    reset_geometry()
    random.seed(341960)
    build_all()
    chosen_quality = candidate
    essential = sum(1 for item in fasteners if item[0] == 0)
    hardware_reserve = max(850, 20 * essential)
    if triangles + hardware_reserve <= TRI_LIMIT:
        break

if triangles > TRI_LIMIT:
    raise RuntimeError("Foredeck base geometry exceeded its triangle budget")

# A deterministic ordering distributes remaining fasteners across the ship.
hardware_rng = random.Random(379451)
ordered_fasteners = sorted(
    [(item[0], hardware_rng.random(), item) for item in fasteners],
    key=lambda item: (item[0], item[1])
)

for _, _, item in ordered_fasteners:
    priority, p, normal, radius, material, detail, height = item
    # A closed six-sided bolt head costs exactly 20 triangles.
    if triangles + 20 > TRI_LIMIT:
        break
    phase = hardware_rng.uniform(0.0, PI / 3.0)
    c = p + normal * (height * 0.5 - 0.0025)
    cylinder(c, radius, height, material, detail, 6, normal, phase=phase)

# Add washers to the highest-priority visible fasteners when space remains.
for _, _, item in ordered_fasteners:
    if triangles + 28 > TRI_LIMIT:
        break
    priority, p, normal, radius, material, detail, height = item
    if priority > 1:
        continue
    cylinder(p + normal * 0.0014, radius * 1.38, 0.007,
             iron, detail, 8, normal)

assert triangles <= TRI_LIMIT

# ---------------------------------------------------------------------------
# Single static, ship-origin mesh. No UV layers, transforms or modifiers.
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("NorthboundForedeck")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

mesh.polygons.foreach_set("material_index", face_materials)
mesh.polygons.foreach_set("use_smooth", face_smooth)

detail_attribute = mesh.attributes.new(
    name="detail", type="FLOAT", domain="FACE"
)
detail_attribute.data.foreach_set("value", face_detail)

near_attribute = mesh.attributes.new(
    name="edge_near", type="FLOAT_VECTOR", domain="CORNER"
)
near_attribute.data.foreach_set(
    "vector", [value for vec in corner_near for value in vec]
)

far_attribute = mesh.attributes.new(
    name="edge_far", type="FLOAT_VECTOR", domain="CORNER"
)
far_attribute.data.foreach_set(
    "vector", [value for vec in corner_far for value in vec]
)

for edge in mesh.edges:
    a, b = edge.vertices
    if (min(a, b), max(a, b)) in sharp_edges:
        edge.use_edge_sharp = True

# Each fabricated component is a closed shell. Recalculate the normals of
# each connected shell independently, preserving the material and face layers.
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
    raise RuntimeError("Final foredeck mesh exceeded 30000 triangles")

obj = bpy.data.objects.new("NorthboundForedeck", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
