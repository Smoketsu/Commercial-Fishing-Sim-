import bpy
import math
import random
from mathutils import Vector, Quaternion

# BLUE HERON
# Fixed hydraulic equipment, in the vessel's original coordinate system.
# The three remote filter stations and the bulkhead cooler retain their
# original mounting positions. The lever rack and its sign are omitted.

random.seed(18669)

NAME = "HeronWinchPower"
LIMIT = 12000
PI = math.pi
TAU = 2.0 * PI
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

# Surveyed component positions.
COOLER = (0.44, 0.04, 0.44)
COOLER_SIZE = (3.25, 0.04, 0.57)
COOLER_CORE = (0.44, 0.07, 0.52)
COOLER_HEADER = (0.44, 0.07, 0.25)
DRIVE = (0.95, -1.07, 1.15)
FILTERS = [
    (-3.29, -3.69, 1.01),
    (-3.29, -4.22, 1.01),
    (-3.29, -4.76, 1.01),
]
RAIL_LEVELS = (0.38, 0.90)
POST_Y = (-0.57, -1.52)
PUMP_STUDS = [
    (-1.07, 1.00),
    (-0.98, 1.03),
    (-0.93, 1.10),
    (-0.93, 1.20),
    (-0.98, 1.27),
    (-1.07, 1.30),
    (-1.16, 1.27),
    (-1.21, 1.20),
    (-1.21, 1.10),
    (-1.16, 1.03),
]
RISERS = [
    ((0.81, -0.92, 1.08), (0.79, -0.96, 0.92),
     (0.77, -0.99, 0.78), (0.73, -1.06, 0.58)),
    ((0.81, -1.05, 1.08), (0.79, -1.09, 0.92),
     (0.77, -1.12, 0.78), (0.73, -1.19, 0.58)),
]
VALVE_CENTRES = (-1.091, -1.221, -1.351)

# ----------------------------------------------------------------------
# Bakeable materials
# ----------------------------------------------------------------------

materials = []
mat_index = {}


def finish(name, base, metal, rough, kind="paint", wear=1.0):
    mat = bpy.data.materials.new(NAME + "_" + name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)
    mat.metallic = metal
    mat.roughness = rough

    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links
    positions = {}

    def node(t, column):
        n = nodes.new(t)
        row = positions.get(column, 0)
        positions[column] = row + 1
        n.location = (column * 205, -row * 205)
        return n

    def put(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            links.new(value, socket)

    def math_node(op, a, b=None, clamp=False, col=3):
        n = node("ShaderNodeMath", col)
        n.operation = op
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b, col=3):
        return math_node('ADD', a, b, False, col)

    def mul(a, b, col=3):
        return math_node('MULTIPLY', a, b, False, col)

    def sub(a, b, col=3):
        return math_node('SUBTRACT', a, b, False, col)

    def band(a, start, end, col=4):
        return math_node(
            'MULTIPLY', sub(a, start, col - 1),
            1.0 / (end - start), True, col
        )

    def mix(a, b, f, col=6):
        n = node("ShaderNodeMixRGB", col)
        n.blend_type = 'MIX'
        put(n.inputs[0], f)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def scale_vector(v, scales):
        n = node("ShaderNodeVectorMath", 1)
        n.operation = 'MULTIPLY'
        put(n.inputs[0], v)
        put(n.inputs[1], scales)
        return n.outputs[0]

    def noise(v, scale, detail, roughness=0.65, col=2):
        n = node("ShaderNodeTexNoise", col)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], v)
        put(n.inputs["Scale"], scale)
        put(n.inputs["Detail"], detail)
        put(n.inputs["Roughness"], roughness)
        if "Distortion" in n.inputs:
            put(n.inputs["Distortion"], 0.18)
        return n.outputs["Fac"]

    def color_scale(c, f):
        return tuple(min(1.0, max(0.0, x * f)) for x in c)

    tc = node("ShaderNodeTexCoord", 0)
    obj = tc.outputs["Object"]

    broad = noise(obj, 2.75, 4.0)
    medium = noise(obj, 19.0, 5.0)
    chips = noise(obj, 112.0, 3.5, 0.71)
    grain = noise(obj, 390.0, 2.0, 0.64)
    streaks = noise(scale_vector(obj, (1.0, 1.0, 0.112)), 39.0, 4.0)

    # The two corner attributes encode real distances to the boundaries
    # of individual fabricated parts. They are independent of UV layout.
    def edge_distance(attribute):
        a = node("ShaderNodeAttribute", 0)
        a.attribute_name = attribute
        sep = node("ShaderNodeSeparateXYZ", 1)
        put(sep.inputs[0], a.outputs["Vector"])
        planar = scale_vector(a.outputs["Vector"], (1.0, 1.0, 0.0))
        length = node("ShaderNodeVectorMath", 2)
        length.operation = 'LENGTH'
        put(length.inputs[0], planar)
        return sub(sep.outputs["Z"], length.outputs["Value"], 3)

    da = edge_distance("fabrication_u")
    db = edge_distance("fabrication_v")
    distance = math_node('MINIMUM', da, db, False, 4)
    edge = band(distance, 0.012, 0.0004, 5)
    edge = mul(edge, wear, 6)

    cloud = add(mul(broad, 0.65), mul(medium, 0.35), 4)
    wash = band(cloud, 0.28, 0.73, 5)

    col = mix(color_scale(base, 0.65), color_scale(base, 1.25), wash, 6)
    rough_out = add(rough - 0.11, mul(medium, 0.20), 6)
    rough_out = add(rough_out, mul(sub(grain, 0.5), 0.14), 7)
    metallic_out = metal
    height = add(mul(chips, 0.38), mul(grain, 0.62), 5)

    if kind in ("paint", "steel", "iron"):
        rust_field = add(mul(chips, 0.46), mul(medium, 0.34), 5)
        rust_field = add(rust_field, mul(broad, 0.20), 6)
        rust_field = add(rust_field, mul(edge, 0.215), 7)

        if kind == "paint":
            patch = band(broad, 0.49, 0.535, 5)
            patch = mul(patch, band(medium, 0.37, 0.64, 5), 6)
            col = mix(col, color_scale(base, 1.13), mul(patch, 0.47), 7)

            primer = band(rust_field, 0.634, 0.684, 8)
            corrosion = band(rust_field, 0.669, 0.726, 8)
            exposed = band(rust_field, 0.725, 0.805, 8)

            col = mix(col, (0.139, 0.106, 0.075), primer, 9)
            rust_color = mix((0.056, 0.019, 0.008),
                             (0.293, 0.092, 0.025), medium, 8)
            col = mix(col, rust_color, corrosion, 10)
            col = mix(col, (0.265, 0.283, 0.277), exposed, 11)
            metallic_out = add(metal, mul(exposed, 0.79), 10)
            rough_out = add(rough_out, mul(corrosion, 0.19), 10)
            rough_out = sub(rough_out, mul(exposed, 0.32), 11)
            height = sub(height, mul(primer, 0.36), 10)
            height = sub(height, mul(corrosion, 0.16), 11)
        else:
            rust = band(rust_field, 0.645 if kind == "iron" else 0.716,
                        0.784 if kind == "iron" else 0.833, 8)
            rust = mul(rust, 0.90 if kind == "iron" else 0.40, 9)
            col = mix(col, (0.163, 0.048, 0.014), rust, 10)
            metallic_out = sub(metal, mul(rust, 0.65), 10)
            rough_out = add(rough_out, mul(rust, 0.37), 10)
            height = add(height, mul(rust, 0.22), 10)
            polish = mul(edge, band(chips, 0.38, 0.68, 6), 8)
            col = mix(col, color_scale(base, 1.43), mul(polish, 0.65), 11)
            rough_out = sub(rough_out, mul(polish, 0.12), 11)

        runs = mul(band(streaks, 0.545, 0.69, 6),
                   band(broad, 0.405, 0.665, 6), 7)
        col = mix(col, (0.082, 0.037, 0.016),
                  mul(runs, 0.27 if kind == "paint" else 0.14), 12)

        salt = mul(band(grain, 0.625, 0.79, 6),
                   band(medium, 0.50, 0.66, 6), 7)
        col = mix(col, (0.62, 0.65, 0.60), mul(salt, 0.36), 13)
        rough_out = add(rough_out, mul(salt, 0.12), 13)

    elif kind == "rubber":
        scuff = mul(band(chips, 0.53, 0.71, 5), edge, 7)
        col = mix(col, (0.060, 0.068, 0.064), mul(scuff, 0.6), 8)
        height = add(mul(grain, 0.77), mul(chips, 0.23), 6)

    elif kind == "brass":
        oxide = mul(band(medium, 0.48, 0.7, 5),
                    band(chips, 0.43, 0.67, 5), 6)
        col = mix(col, (0.039, 0.102, 0.086), mul(oxide, 0.65), 7)
        metallic_out = sub(metal, mul(oxide, 0.46), 8)
        rough_out = add(rough_out, mul(oxide, 0.24), 8)

    elif kind == "core":
        # Closely spaced corrugated heat-exchanger fins.
        sep = node("ShaderNodeSeparateXYZ", 2)
        put(sep.inputs[0], obj)
        phase = add(mul(sep.outputs["X"], 965.0),
                    mul(medium, 1.8), 4)
        flute = math_node('SINE', phase, None, False, 5)
        flute = band(flute, -0.95, 0.80, 6)
        col = mix((0.012, 0.017, 0.017), (0.092, 0.114, 0.110),
                  flute, 7)
        col = mix(col, (0.104, 0.067, 0.032),
                  mul(band(broad, 0.5, 0.68, 5), 0.35), 8)
        height = add(mul(flute, 0.74), mul(grain, 0.26), 7)

    elif kind == "oil":
        col = mix(color_scale(base, 0.77), color_scale(base, 1.15),
                  medium, 5)
        height = mul(grain, 0.12, 5)

    wet = mul(band(broad, 0.54, 0.71, 5),
              band(streaks, 0.37, 0.65, 5), 6)
    rough_out = sub(rough_out, mul(wet, 0.14), 14)
    rough_out = math_node('MAXIMUM', rough_out, 0.105, False, 15)
    rough_out = math_node('MINIMUM', rough_out, 0.92, False, 16)

    if kind not in ("oil", "core"):
        col = mix(col, color_scale(base, 0.46), mul(wet, 0.17), 14)

    bump = node("ShaderNodeBump", 15)
    put(bump.inputs["Strength"], 0.36 if kind != "oil" else 0.09)
    put(bump.inputs["Distance"],
        0.00075 if kind in ("paint", "iron", "core") else 0.00031)
    put(bump.inputs["Height"], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 17)
    put(bsdf.inputs["Base Color"], col)
    put(bsdf.inputs["Metallic"], metallic_out)
    put(bsdf.inputs["Roughness"], rough_out)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])

    out = node("ShaderNodeOutputMaterial", 18)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    mat_index[name] = len(materials)
    materials.append(mat)


finish("Tank",   (0.067, 0.180, 0.158), 0.055, 0.46, "paint", 1.05)
finish("Frame",  (0.064, 0.103, 0.112), 0.070, 0.51, "paint", 1.18)
finish("Drive",  (0.041, 0.108, 0.145), 0.065, 0.47, "paint", 1.02)
finish("Guard",  (0.426, 0.236, 0.062), 0.045, 0.48, "paint", 1.23)
finish("Filter", (0.565, 0.541, 0.417), 0.035, 0.48, "paint", 1.10)
finish("Cooler", (0.152, 0.215, 0.204), 0.050, 0.51, "paint", 1.11)
finish("Iron",   (0.102, 0.125, 0.126), 0.68, 0.51, "iron", 1.07)
finish("Steel",  (0.278, 0.314, 0.322), 0.83, 0.34, "steel", 0.76)
finish("Zinc",   (0.389, 0.418, 0.408), 0.76, 0.39, "steel", 0.83)
finish("Brass",  (0.364, 0.204, 0.060), 0.76, 0.36, "brass", 0.78)
finish("Hose",   (0.014, 0.019, 0.020), 0.00, 0.54, "rubber", 0.52)
finish("Seal",   (0.009, 0.012, 0.011), 0.00, 0.62, "rubber", 0.33)
finish("Core",   (0.046, 0.061, 0.058), 0.61, 0.53, "core", 0.28)
finish("Oil",    (0.224, 0.083, 0.009), 0.04, 0.20, "oil", 0.15)
finish("Sight",  (0.038, 0.065, 0.058), 0.09, 0.19, "oil", 0.12)

# ----------------------------------------------------------------------
# Closed geometry construction
# ----------------------------------------------------------------------

V = Vector
FAR = (0.0, 0.0, 1.0)


def build(quality):
    verts = []
    faces = []
    face_mats = []
    face_detail = []
    corner_normals = []
    attr_u = []
    attr_v = []
    triangle_count = 0

    rng = random.Random(18669)

    def resolution(n):
        if n <= 6:
            return n
        minimum = 6 if n < 12 else (8 if n < 20 else 12)
        return max(minimum, int(math.floor(n * quality + 0.5)))

    def vertex(p):
        verts.append(tuple(p))
        return len(verts) - 1

    def face(ids, material, detail=0.5, normals=None, u=None, v=None):
        nonlocal triangle_count
        ids = tuple(ids)
        faces.append(ids)
        face_mats.append(mat_index[material])
        face_detail.append(float(detail))
        triangle_count += len(ids) - 2
        if normals is None:
            corner_normals.extend([(0.0, 0.0, 0.0)] * len(ids))
        else:
            corner_normals.extend(tuple(n) for n in normals)
        attr_u.extend(u if u is not None else [FAR] * len(ids))
        attr_v.extend(v if v is not None else [FAR] * len(ids))

    def basis(axis):
        w = V(axis).normalized()
        if abs(w.z) > 0.96:
            u = X - w * w.dot(X)
            u.normalize()
        else:
            u = Z.cross(w).normalized()
        return u, w.cross(u).normalized(), w

    def axial(p, axis, profile, material, segments=16, detail=0.5,
              sides=None, phase=0.0, smooth=True, fixed=False,
              cap_mats=None):
        p = V(p)
        u, v, w = basis(axis)
        n = segments if fixed else resolution(segments)
        directions = [
            u * math.cos(phase + TAU * i / n) +
            v * math.sin(phase + TAU * i / n)
            for i in range(n)
        ]
        rings = []
        for s, r in profile:
            rings.append([vertex(p + w * s + d * r) for d in directions])

        low = profile[0][0]
        high = profile[-1][0]
        mid = (low + high) * 0.5
        half = (high - low) * 0.5

        for k in range(len(profile) - 1):
            s0, r0 = profile[k]
            s1, r1 = profile[k + 1]
            mat = sides[k] if sides is not None else material
            ds = s1 - s0
            dr = r1 - r0
            for i in range(n):
                j = (i + 1) % n
                ids = (rings[k][i], rings[k][j],
                       rings[k + 1][j], rings[k + 1][i])
                nn = None
                if smooth and abs(ds) > 1e-9:
                    ni = (directions[i] * ds - w * dr).normalized()
                    nj = (directions[j] * ds - w * dr).normalized()
                    nn = (ni, nj, nj, ni)
                eu = [(s0 - mid, 0.0, half)] * 2 + [
                    (s1 - mid, 0.0, half)] * 2
                if abs(ds) < 1e-9:
                    a = (r0 + r1) * 0.5
                    b = abs(r1 - r0) * 0.5
                    eu = [(r0 - a, 0.0, b)] * 2 + [
                        (r1 - a, 0.0, b)] * 2
                face(ids, mat, detail, nn, eu)

        for k, reverse in ((0, True), (-1, False)):
            r = profile[k][1]
            inds = list(range(n))
            if reverse:
                inds.reverse()
            cap = cap_mats[0 if k == 0 else 1] if cap_mats else material
            coords = [
                (r * math.cos(phase + TAU * i / n),
                 r * math.sin(phase + TAU * i / n), r)
                for i in inds
            ]
            face([rings[k][i] for i in inds], cap, detail, None, coords)

    def cylinder(p, axis, length, radius, material, n=14, detail=0.5,
                 phase=0.0, smooth=True, fixed=False):
        axial(p, axis, [(-length * 0.5, radius),
                        (length * 0.5, radius)],
              material, n, detail, phase=phase, smooth=smooth, fixed=fixed)

    def rod(a, b, radius, material, n=12, detail=0.5):
        a, b = V(a), V(b)
        d = b - a
        cylinder((a + b) * 0.5, d.normalized(), d.length,
                 radius, material, n, detail)

    def nut(p, axis, length, radius, material="Zinc", detail=1.0):
        cylinder(p, axis, length, radius, material, 6, detail,
                 rng.uniform(0.0, PI / 3.0), False, True)

    def bolt(p, axis, radius=0.014, length=0.013,
             material="Zinc", detail=1.0):
        p = V(p)
        a = V(axis).normalized()
        nut(p + a * (length * 0.5 - 0.001),
            a, length, radius, material, detail)

    def box(p, size, material, detail=0.5, corner=0.0,
            bevel=0.0, axis=2):
        p = V(p)
        dims = tuple(float(d) for d in size)
        axes = (X, Y, Z)
        u = axes[(axis + 1) % 3]
        v = axes[(axis + 2) % 3]
        w = axes[axis]
        a = dims[(axis + 1) % 3] * 0.5
        b = dims[(axis + 2) % 3] * 0.5
        h = dims[axis] * 0.5
        c = min(corner, a * 0.8, b * 0.8)
        e = min(bevel, h * 0.40, a * 0.25, b * 0.25)

        def contour(inset):
            aa, bb = a - inset, b - inset
            if c < 1e-7:
                return [(-aa, -bb), (aa, -bb), (aa, bb), (-aa, bb)]
            cc = min(max(c - inset * 0.586, c * 0.26),
                     aa * 0.85, bb * 0.85)
            return [
                (-aa + cc, -bb), (aa - cc, -bb),
                (aa, -bb + cc), (aa, bb - cc),
                (aa - cc, bb), (-aa + cc, bb),
                (-aa, bb - cc), (-aa, -bb + cc),
            ]

        steps = [(-h, 0.0), (h, 0.0)]
        if e > 1e-7:
            steps = [(-h, e), (-h + e, 0.0),
                     (h - e, 0.0), (h, e)]

        sections = [contour(ins) for s, ins in steps]
        rings = []
        for (s, ins), pts in zip(steps, sections):
            rings.append([vertex(p + u * xx + v * yy + w * s)
                          for xx, yy in pts])

        n = len(rings[0])
        for k in range(len(rings) - 1):
            s0 = steps[k][0]
            s1 = steps[k + 1][0]
            for i in range(n):
                j = (i + 1) % n
                ids = (rings[k][i], rings[k][j],
                       rings[k + 1][j], rings[k + 1][i])
                ab = (sections[k][i], sections[k][j],
                      sections[k + 1][j], sections[k + 1][i])
                dx = abs(ab[1][0] - ab[0][0])
                dy = abs(ab[1][1] - ab[0][1])
                if dx > dy * 1.5:
                    eu = [(xx, 0.0, a) for xx, yy in ab]
                elif dy > dx * 1.5:
                    eu = [(yy, 0.0, b) for xx, yy in ab]
                else:
                    eu = [(0.0, 0.0, 0.0015)] * 4
                ev = [(s0, 0.0, h)] * 2 + [(s1, 0.0, h)] * 2
                face(ids, material, detail, None, eu, ev)

        for k, rev in ((0, True), (-1, False)):
            ii = list(range(n))
            if rev:
                ii.reverse()
            eu = [(sections[k][i][0], 0.0, a) for i in ii]
            ev = [(sections[k][i][1], 0.0, b) for i in ii]
            face([rings[k][i] for i in ii], material, detail,
                 None, eu, ev)

    def prism(points, lo, hi, material, detail=0.5, axis=0):
        axes = (X, Y, Z)
        u = axes[(axis + 1) % 3]
        v = axes[(axis + 2) % 3]
        w = axes[axis]
        pts = list(points)
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] -
                   pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))
        if area < 0.0:
            pts.reverse()
        rr = [[vertex(u * a + v * b + w * s) for a, b in pts]
              for s in (lo, hi)]
        face(rr[0][::-1], material, detail)
        face(rr[1], material, detail)
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            face((rr[0][i], rr[0][j], rr[1][j], rr[1][i]),
                 material, detail, None,
                 [(0.0, 0.0, 0.003)] * 4)

    def sweep(points, radius, material, n=10, detail=0.5,
              bend=0.045, bend_steps=3):
        raw = [V(p) for p in points]
        path = [raw[0]]
        for i in range(1, len(raw) - 1):
            a, p, b = raw[i - 1], raw[i], raw[i + 1]
            incoming = (p - a).normalized()
            outgoing = (b - p).normalized()
            angle = math.acos(max(-1.0, min(1.0, incoming.dot(outgoing))))
            normal = incoming.cross(outgoing)
            if angle < 0.025 or normal.length < 1e-7:
                path.append(p)
                continue
            normal.normalize()
            offset = min(bend * math.tan(angle * 0.5),
                         (p - a).length * 0.445,
                         (b - p).length * 0.445)
            r = offset / math.tan(angle * 0.5)
            start = p - incoming * offset
            center = start + normal.cross(incoming) * r
            arm = start - center
            count = max(2, int(round(bend_steps *
                                      angle / (PI * 0.5) *
                                      max(0.75, quality))))
            path.append(start)
            for j in range(1, count + 1):
                path.append(center + Quaternion(
                    normal, angle * j / count) @ arm)
        path.append(raw[-1])

        clean = [path[0]]
        for p in path[1:]:
            if (p - clean[-1]).length > 0.00001:
                clean.append(p)
        path = clean
        tangents = []
        for i, p in enumerate(path):
            if i == 0:
                t = path[1] - p
            elif i == len(path) - 1:
                t = p - path[i - 1]
            else:
                t = ((p - path[i - 1]).normalized() +
                     (path[i + 1] - p).normalized())
            tangents.append(t.normalized())

        count = resolution(n)
        u, v, unused = basis(tangents[0])
        rings = []
        norms = []
        distances = [0.0]
        for i in range(1, len(path)):
            distances.append(distances[-1] + (path[i] - path[i - 1]).length)

        for k, (p, tangent) in enumerate(zip(path, tangents)):
            if k:
                q = tangents[k - 1].rotation_difference(tangent)
                u = q @ u
                u = (u - tangent * u.dot(tangent)).normalized()
                v = tangent.cross(u).normalized()
            ds = [u * math.cos(TAU * j / count) +
                  v * math.sin(TAU * j / count) for j in range(count)]
            rings.append([vertex(p + d * radius) for d in ds])
            norms.append(ds)

        half = distances[-1] * 0.5
        for k in range(len(rings) - 1):
            for i in range(count):
                j = (i + 1) % count
                ids = (rings[k][i], rings[k][j],
                       rings[k + 1][j], rings[k + 1][i])
                nn = (norms[k][i], norms[k][j],
                      norms[k + 1][j], norms[k + 1][i])
                eu = [(distances[k] - half, 0.0, half)] * 2 + [
                    (distances[k + 1] - half, 0.0, half)] * 2
                face(ids, material, detail, nn, eu)
        face(rings[0][::-1], material, detail)
        face(rings[-1], material, detail)

    def union(p, axis, radius=0.023, length=0.062,
              material="Zinc", detail=1.0):
        p = V(p)
        a = V(axis).normalized()
        axial(p, a, [
            (-length * 0.52, radius * 0.82),
            (-length * 0.39, radius * 0.94),
            (length * 0.39, radius * 0.94),
            (length * 0.52, radius * 0.82),
        ], "Steel", 10, detail)
        nut(p, a, length * 0.52, radius * 1.12, material, detail)

    def crimp(p, axis, r=0.024, length=0.062, detail=1.0):
        p = V(p)
        a = V(axis).normalized()
        axial(p, a, [
            (-length * 0.5, r * 0.87),
            (-length * 0.42, r),
            (length * 0.36, r),
            (length * 0.5, r * 0.89),
        ], "Zinc", 10, detail)
        nut(p + a * length * 0.58, a, length * 0.35,
            r * 1.10, "Steel", detail)

    def arc_shell(x0, x1, yc, zc, ri, ro, a0, a1,
                  n, material, detail=0.5):
        count = max(1, int(round(n * quality)))
        rings = []
        radial = []
        for i in range(count + 1):
            a = a0 + (a1 - a0) * i / count
            d = V((0.0, math.cos(a), math.sin(a)))
            radial.append(d)
            rings.append([
                vertex(V((x0, yc, zc)) + d * ri),
                vertex(V((x0, yc, zc)) + d * ro),
                vertex(V((x1, yc, zc)) + d * ro),
                vertex(V((x1, yc, zc)) + d * ri),
            ])

        hx = (x1 - x0) * 0.5
        al = (a1 - a0) * ro * 0.5
        for i in range(count):
            f, g = rings[i], rings[i + 1]
            a, b = radial[i], radial[i + 1]
            e0 = (i / count * 2.0 - 1.0) * al
            e1 = ((i + 1) / count * 2.0 - 1.0) * al
            eu = [(-hx, 0.0, hx), (-hx, 0.0, hx),
                  (hx, 0.0, hx), (hx, 0.0, hx)]
            ev = [(e0, 0.0, al), (e1, 0.0, al),
                  (e1, 0.0, al), (e0, 0.0, al)]
            face((f[1], g[1], g[2], f[2]), material, detail,
                 (a, b, b, a), eu, ev)
            face((f[0], f[3], g[3], g[0]), material, 0.25,
                 (-a, -a, -b, -b),
                 [eu[0], eu[3], eu[2], eu[1]],
                 [ev[0], ev[3], ev[2], ev[1]])
            face((f[0], g[0], g[1], f[1]), material, detail,
                 None, [(0.0, 0.0, 0.002)] * 4)
            face((f[3], f[2], g[2], g[3]), material, detail,
                 None, [(0.0, 0.0, 0.002)] * 4)

        face(rings[0], material, detail, None,
             [(0.0, 0.0, 0.002)] * 4)
        face(rings[-1][::-1], material, detail, None,
             [(0.0, 0.0, 0.002)] * 4)

    # ------------------------------------------------------------------
    # Long, shallow bulkhead oil cooler
    # ------------------------------------------------------------------

    cx, cy, cz = COOLER
    sx, sy, sz = COOLER_SIZE

    box(COOLER, COOLER_SIZE, "Cooler", 0.5,
        corner=0.025, bevel=0.004, axis=1)

    # Recessed heat exchanger and the two folded end cheeks.
    for side in (-1, 1):
        yy = cy + side * 0.025
        box((cx, yy, COOLER_CORE[2]), (2.668, 0.014, 0.313),
            "Core", 0.5, corner=0.012, axis=1)

        for z in (0.357, 0.683):
            box((cx, cy + side * 0.031, z), (2.726, 0.018, 0.024),
                "Cooler", 0.5)

        for xx in (-0.909, 1.789):
            box((xx, cy + side * 0.030, 0.52),
                (0.035, 0.018, 0.339), "Cooler", 0.5)

        for i in range(10):
            z = 0.382 + i * 0.0306
            box((cx, cy + side * 0.035, z),
                (2.645, 0.015, 0.0115), "Iron", 0.5)

        for xx in (-0.455, 0.44, 1.335):
            box((xx, cy + side * 0.040, 0.519),
                (0.018, 0.011, 0.307), "Cooler", 0.5)

    # Deep rolled side tanks, retained within the original panel depth.
    for xx in (-1.048, 1.928):
        box((xx, cy, 0.445), (0.241, 0.053, 0.523),
            "Cooler", 0.5, corner=0.021, bevel=0.004, axis=1)
        for side in (-1, 1):
            box((xx, cy + side * 0.0285, 0.456),
                (0.178, 0.010, 0.377), "Frame", 0.5,
                corner=0.013, axis=1)
            for zz in (0.291, 0.621):
                for dx in (-0.064, 0.064):
                    bolt((xx + dx, cy + side * 0.032, zz),
                         Y * side, 0.012, 0.011, "Zinc", 0.5)

    # Closed lower header, with a flat central service surface.
    box((COOLER_HEADER[0], 0.065, COOLER_HEADER[2]),
        (1.35, 0.024, 0.16), "Cooler", 0.5,
        corner=0.017, bevel=0.003, axis=1)
    box((0.44, 0.017, 0.25), (1.354, 0.018, 0.145),
        "Cooler", 0.5, corner=0.014, axis=1)

    for x in (-0.198, 1.078):
        for z in (0.202, 0.298):
            bolt((x, 0.009, z), -Y, 0.011, 0.010, "Zinc", 0.5)

    # Shallow return tubes against the forward face. Both disappear into
    # the end tanks and are secured by two-piece saddle clamps.
    for x0, x1, z in ((-1.046, -0.222, 0.241),
                      (1.101, 1.927, 0.270)):
        rod((x0, 0.006, z), (x1, 0.006, z), 0.014,
            "Steel", 10, 0.5)
        for x in (x0 + 0.048, x1 - 0.048):
            nut((x, 0.006, z), X, 0.047, 0.021, "Zinc", 0.5)
        for f in (0.30, 0.71):
            x = x0 + f * (x1 - x0)
            box((x, 0.010, z), (0.032, 0.035, 0.049),
                "Frame", 0.5, corner=0.005, axis=0)
            bolt((x, -0.006, z), -Y, 0.009, 0.007, "Zinc", 0.5)

    # ------------------------------------------------------------------
    # Power-pack base, fabricated tube frame and spill tray
    # ------------------------------------------------------------------

    for y in POST_Y:
        box((0.97, y, 0.079), (0.348, 0.128, 0.038),
            "Frame", 0.5, corner=0.018, bevel=0.004)
        box((0.97, y, 0.102), (0.132, 0.106, 0.027),
            "Iron", 0.3, corner=0.011)
        for x in (0.837, 1.103):
            cylinder((x, y, 0.102), Z, 0.011, 0.024,
                     "Steel", 10, 0.5)
            bolt((x, y, 0.106), Z, 0.019, 0.020, "Zinc", 0.5)

        cylinder((0.97, y, 0.50), Z, 0.84, 0.045,
                 "Frame", 16, 0.5)
        for z in (0.128, 0.879):
            cylinder((0.97, y, z), Z, 0.040, 0.052,
                     "Iron", 14, 0.5)

    for z in RAIL_LEVELS:
        cylinder((0.97, -1.04, z), Y, 0.95, 0.045,
                 "Frame", 16, 0.5)

    # A folded tray with a continuous floor and four solid upstands.
    box((0.967, -1.045, 0.150), (0.380, 1.079, 0.019),
        "Frame", 0.3, corner=0.017)
    for x in (0.785, 1.149):
        box((x, -1.045, 0.174), (0.016, 1.056, 0.052),
            "Frame", 0.5, corner=0.004, axis=1)
    for y in (-1.574, -0.516):
        box((0.967, y, 0.174), (0.356, 0.019, 0.052),
            "Frame", 0.5)
    for y in (-1.451, -0.637):
        box((0.967, y, 0.139), (0.342, 0.055, 0.025),
            "Iron", 0.25)

    # Triangular welded knees between the frame and the spill tray.
    for y, sign in ((-1.52, 1.0), (-0.57, -1.0)):
        for x in (0.921, 1.010):
            prism([(y, 0.163), (y + sign * 0.108, 0.163),
                   (y, 0.274)], x, x + 0.014, "Frame", 0.3)

    # ------------------------------------------------------------------
    # Welded oil reservoir, inspection cover and sight gauge
    # ------------------------------------------------------------------

    box((0.970, -1.045, 0.630), (0.337, 0.807, 0.406),
        "Tank", 1.0, corner=0.026, bevel=0.009)

    for y in (-1.35, -0.735):
        box((0.97, y, 0.425), (0.306, 0.072, 0.042),
            "Frame", 0.3, corner=0.007)

    box((0.970, -1.045, 0.834), (0.345, 0.817, 0.013),
        "Seal", 0.5, corner=0.023)
    box((0.970, -1.045, 0.849), (0.351, 0.825, 0.023),
        "Tank", 1.0, corner=0.025, bevel=0.004)

    for x in (0.822, 1.118):
        for y in (-1.424, -1.191, -0.899, -0.666):
            bolt((x, y, 0.859), Z, 0.012, 0.013, "Zinc", 0.5)

    # Large flat bolted service cover on the accessible tank side.
    box((1.141, -0.978, 0.662), (0.012, 0.423, 0.222),
        "Seal", 0.5, corner=0.019, axis=0)
    box((1.152, -0.978, 0.662), (0.018, 0.409, 0.209),
        "Tank", 1.0, corner=0.018, bevel=0.003, axis=0)
    for y in (-1.156, -0.800):
        for z in (0.581, 0.743):
            bolt((1.160, y, z), X, 0.012, 0.012, "Zinc", 1.0)

    # Protected oil-level window. The two opaque inserts represent the
    # dark upper cavity and the oil column. No scales or markings.
    gy = -1.319
    box((1.145, gy, 0.643), (0.024, 0.087, 0.295),
        "Iron", 1.0, corner=0.013, bevel=0.003, axis=0)
    box((1.159, gy, 0.643), (0.011, 0.049, 0.219),
        "Seal", 1.0, corner=0.005, axis=0)
    box((1.1655, gy, 0.608), (0.007, 0.031, 0.143),
        "Oil", 1.0, corner=0.004, axis=0)
    box((1.165, gy, 0.714), (0.006, 0.031, 0.070),
        "Sight", 1.0, corner=0.003, axis=0)
    for y in (gy - 0.0305, gy + 0.0305):
        box((1.166, y, 0.643), (0.015, 0.012, 0.226),
            "Zinc", 1.0, corner=0.003, axis=2)
    for z in (0.519, 0.767):
        cylinder((1.161, gy, z), X, 0.026, 0.025,
                 "Zinc", 12, 1.0)
        bolt((1.173, gy, z), X, 0.014, 0.012, "Steel", 1.0)

    # Filler neck and pressed breather cap.
    filler = V((1.066, -0.704, 0.855))
    axial(filler, Z, [
        (0.000, 0.048), (0.017, 0.048),
        (0.024, 0.034), (0.061, 0.034),
        (0.067, 0.041),
    ], "Iron", 16, 1.0)
    axial(filler, Z, [
        (0.059, 0.045), (0.068, 0.054),
        (0.098, 0.054), (0.108, 0.046),
        (0.111, 0.036),
    ], "Zinc", 18, 1.0)
    box((1.066, -0.704, 0.972), (0.084, 0.022, 0.017),
        "Iron", 1.0, corner=0.005)

    # Lower drain union and captive plug above the tray.
    axial((1.065, -1.307, 0.438), -Z, [
        (0.000, 0.034), (0.027, 0.034),
        (0.035, 0.022), (0.080, 0.022),
    ], "Iron", 12, 0.5)
    nut((1.065, -1.307, 0.358), Z, 0.032, 0.027,
        "Brass", 0.5)
    cylinder((1.065, -1.307, 0.334), Z, 0.027, 0.017,
             "Steel", 10, 0.3)

    # Lower oil-return line, with real elbows and steel support clips.
    sweep([
        (1.068, -0.744, 0.448),
        (1.068, -0.744, 0.292),
        (1.068, -1.191, 0.292),
        (1.068, -1.191, 0.442),
    ], 0.018, "Steel", 12, 0.5, 0.055, 4)

    for y in (-0.744, -1.191):
        union((1.068, y, 0.401), Z, 0.026, 0.060,
              "Zinc", 0.5)
    for y in (-0.866, -1.079):
        box((1.025, y, 0.307), (0.122, 0.032, 0.037),
            "Frame", 0.3, corner=0.005, axis=1)
        box((1.068, y, 0.293), (0.055, 0.034, 0.049),
            "Iron", 0.5, corner=0.008, axis=1)
        bolt((1.094, y, 0.293), X, 0.010, 0.009,
             "Zinc", 0.5)

    # ------------------------------------------------------------------
    # Motor, pump flange, cooling ribs and formed safety guard
    # ------------------------------------------------------------------

    drive = V(DRIVE)

    # Saddle plates and gussets carry the motor above the reservoir.
    for y in (-1.245, -0.895):
        box((0.967, y, 0.900), (0.321, 0.097, 0.073),
            "Frame", 0.5, corner=0.012, bevel=0.004)
        for x in (0.817, 1.100):
            prism([(y - 0.042, 0.909), (y + 0.042, 0.909),
                   (y + 0.028, 1.010), (y - 0.022, 1.010)],
                  x, x + 0.025, "Frame", 0.5)
        for x in (0.837, 1.093):
            bolt((x, y, 0.934), Z, 0.015, 0.012, "Zinc", 0.5)

    # The main casting necks down beneath the detachable end bells.
    axial(drive, X, [
        (-0.165, 0.181),
        (-0.153, 0.204),
        (-0.132, 0.211),
        (-0.121, 0.231),
        (-0.104, 0.237),
        (0.103, 0.237),
        (0.117, 0.229),
        (0.139, 0.212),
        (0.155, 0.193),
        (0.165, 0.174),
    ], "Drive", 28, 0.5)

    # End-flange joint and pump cover.
    cylinder((0.793, -1.07, 1.15), X, 0.021, 0.193,
             "Seal", 24, 0.5)
    axial((0.760, -1.07, 1.15), X, [
        (0.000, 0.164), (0.006, 0.183),
        (0.015, 0.191), (0.036, 0.191),
        (0.045, 0.180),
    ], "Drive", 28, 1.0)

    # An unmarked machined cover face inside the flange.
    axial((0.748, -1.07, 1.15), X, [
        (0.000, 0.094), (0.005, 0.107),
        (0.017, 0.112),
    ], "Iron", 22, 1.0)

    for yy, zz in PUMP_STUDS:
        bolt((0.766, yy, zz), -X, 0.0198, 0.030,
             "Zinc", 1.0)

    # Ribbed lower part of the motor casting, visible through the guard.
    for a in (3.40, 3.68, 3.96, 4.24, 4.51, 4.79,
              5.07, 5.35, 5.63, 5.91):
        arc_shell(0.843, 1.052, -1.07, 1.15,
                  0.231, 0.252, a - 0.022, a + 0.022,
                  1, "Drive", 0.5)

    # Ventilated rear end bell and its protective grille.
    axial((1.084, -1.07, 1.15), X, [
        (0.000, 0.206),
        (0.021, 0.218),
        (0.041, 0.207),
        (0.048, 0.185),
    ], "Drive", 26, 0.5)
    cylinder((1.135, -1.07, 1.15), X, 0.012, 0.169,
             "Core", 24, 0.5)
    for dz in (-0.131, -0.098, -0.065, -0.032,
               0.001, 0.034, 0.067, 0.100, 0.133):
        span = 2.0 * math.sqrt(0.175 ** 2 - dz ** 2)
        box((1.143, -1.07, 1.15 + dz),
            (0.015, span, 0.013), "Drive", 0.5)
    for a in (PI * 0.25, PI * 0.75, PI * 1.25, PI * 1.75):
        bolt((1.130, -1.07 + 0.188 * math.cos(a),
              1.15 + 0.188 * math.sin(a)),
             X, 0.013, 0.013, "Zinc", 0.5)

    # Rolled guard with uninterrupted crown, open ventilation slots and
    # deep turned-down end flanges. Each section has a closed inner wall.
    arc_shell(0.780, 1.120, -1.07, 1.15,
              0.274, 0.288, 0.59, 2.37, 17, "Guard", 1.0)

    for a0, a1 in ((-0.105, 0.035), (0.092, 0.193),
                   (0.250, 0.350), (0.407, 0.506),
                   (0.536, 0.625), (2.337, 2.441),
                   (2.505, 2.613), (2.677, 2.785),
                   (2.849, 2.957), (3.021, 3.129),
                   (3.191, 3.270)):
        arc_shell(0.780, 1.120, -1.07, 1.15,
                  0.273, 0.287, a0, a1, 2, "Guard", 1.0)

    for xa, xb in ((0.765, 0.789), (1.111, 1.135)):
        arc_shell(xa, xb, -1.07, 1.15, 0.242, 0.292,
                  -0.115, 3.278, 29, "Guard", 1.0)

    # Turned-down guard feet and retaining studs.
    for y in (-1.341, -0.799):
        for x in (0.788, 1.112):
            box((x, y, 1.008), (0.034, 0.039, 0.217),
                "Guard", 0.5, corner=0.005, axis=2)
            box((x, y, 0.908), (0.060, 0.079, 0.024),
                "Frame", 0.5, corner=0.007)
            bolt((x, y, 0.918), Z, 0.013, 0.013,
                 "Zinc", 0.5)

    for x, direction in ((0.766, -X), (1.134, X)):
        for a in (0.167, 1.066, 2.09, 3.02):
            bolt((x, -1.07 + 0.265 * math.cos(a),
                  1.15 + 0.265 * math.sin(a)),
                 direction, 0.013, 0.012, "Zinc", 1.0)

    # ------------------------------------------------------------------
    # Directional valve bank
    # ------------------------------------------------------------------

    # The forward lever mounting corridor, x 0.33 to 0.78 at the old
    # rack, remains clear. These are the fixed hydraulic bodies only.
    box((0.787, -1.218, 0.550), (0.063, 0.430, 0.201),
        "Frame", 0.5, corner=0.012, axis=0)

    for i, yy in enumerate(VALVE_CENTRES):
        box((0.711, yy, 0.552), (0.182, 0.123, 0.166),
            "Iron", 1.0, corner=0.011, bevel=0.004, axis=1)

        # Visible spool plugs and seating bosses.
        axial((0.622, yy, 0.537), -X, [
            (-0.006, 0.036), (0.011, 0.036),
            (0.017, 0.029), (0.023, 0.029),
        ], "Steel", 12, 1.0)
        nut((0.593, yy, 0.537), X, 0.021, 0.024,
            "Zinc", 1.0)

        for z in (0.491, 0.611):
            bolt((0.622, yy + 0.037, z), -X,
                 0.010, 0.011, "Zinc", 1.0)

        # Bottom return ports.
        cylinder((0.699, yy, 0.458), Z, 0.042, 0.025,
                 "Iron", 12, 0.5)
        nut((0.699, yy, 0.437), Z, 0.023, 0.026,
            "Zinc", 0.5)

    for yy in (-1.156, -1.286):
        box((0.711, yy, 0.552), (0.175, 0.011, 0.158),
            "Seal", 0.5, corner=0.008, axis=1)

    # End plates and through-bolt nuts.
    for yy, direction in ((-1.024, Y), (-1.418, -Y)):
        box((0.710, yy, 0.552), (0.188, 0.022, 0.175),
            "Drive", 1.0, corner=0.012, axis=1)
        for x in (0.642, 0.777):
            for z in (0.494, 0.610):
                bolt((x, yy + direction.y * 0.010, z),
                     direction, 0.011, 0.011, "Zinc", 1.0)

    # Bent pair of pump hard lines following the old riser centres.
    for j, (top, mid, low, port) in enumerate(RISERS):
        py = port[1]
        line_points = [
            (0.820, top[1] + 0.012, 1.119),
            top,
            mid,
            low,
            (0.765, low[1], 0.715),
            (0.755, py, 0.715),
            (0.755, py, 0.616),
        ]
        sweep(line_points, 0.022, "Steel", 12, 1.0, 0.038, 4)

        d = (V(mid) - V(top)).normalized()
        union(V(top) + d * 0.025, d, 0.032, 0.072,
              "Zinc", 1.0)

        cylinder((0.755, py, 0.636), Z, 0.049, 0.032,
                 "Iron", 12, 1.0)
        nut((0.755, py, 0.663), Z, 0.036, 0.034,
            "Zinc", 1.0)

    # Rubber-lined double clip and its bolted attachment tab.
    box((0.798, -1.050, 0.816), (0.062, 0.220, 0.043),
        "Frame", 0.5, corner=0.006, axis=2)
    for yy in (-0.985, -1.115):
        box((0.772, yy, 0.817), (0.058, 0.068, 0.051),
            "Seal", 0.5, corner=0.010, axis=2)
    box((0.745, -1.050, 0.817), (0.014, 0.223, 0.038),
        "Zinc", 1.0, corner=0.004, axis=0)
    for yy in (-0.960, -1.050, -1.140):
        bolt((0.739, yy, 0.817), -X, 0.010, 0.010,
             "Steel", 1.0)

    # Two short flexible bypass hoses, each captured by a swaged ferrule.
    sweep([
        (0.663, -1.090, 0.614),
        (0.663, -1.090, 0.752),
        (0.646, -1.220, 0.752),
        (0.646, -1.220, 0.614),
    ], 0.0165, "Hose", 11, 1.0, 0.061, 5)
    for x, yy in ((0.663, -1.090), (0.646, -1.220)):
        crimp((x, yy, 0.665), -Z, 0.022, 0.055, 1.0)

    sweep([
        (0.699, -1.351, 0.614),
        (0.699, -1.351, 0.739),
        (0.735, -1.375, 0.781),
        (0.826, -1.375, 0.781),
    ], 0.018, "Hose", 11, 1.0, 0.045, 4)
    crimp((0.699, -1.351, 0.669), -Z, 0.024, 0.057, 1.0)
    crimp((0.785, -1.375, 0.781), X, 0.024, 0.057, 1.0)

    # Fixed low-pressure collection gallery underneath the spool bank.
    rod((0.699, -1.383, 0.416), (0.699, -1.059, 0.416),
        0.021, "Steel", 12, 0.5)
    for yy in VALVE_CENTRES:
        cylinder((0.699, yy, 0.424), Z, 0.043, 0.022,
                 "Steel", 10, 0.5)
    sweep([
        (0.699, -1.064, 0.416),
        (0.699, -0.970, 0.416),
        (0.850, -0.970, 0.416),
        (0.850, -0.970, 0.454),
    ], 0.020, "Steel", 10, 0.5, 0.043, 3)
    nut((0.816, -0.970, 0.416), X, 0.046, 0.027,
        "Zinc", 0.5)

    # ------------------------------------------------------------------
    # Three remote full-flow filter canisters
    # ------------------------------------------------------------------

    for index, xyz in enumerate(FILTERS):
        c = V(xyz)
        local = lambda x, y, z: c + V((x, y, z))

        # Rolled steel can with a dished base and a thick machined head.
        axial(c, Z, [
            (-0.215, 0.114),
            (-0.208, 0.135),
            (-0.192, 0.151),
            (-0.173, 0.161),
            (0.116, 0.161),
            (0.132, 0.165),
            (0.146, 0.166),
        ], "Filter", 25, 1.0)

        # Lower reinforcing seam and clamping skirt.
        axial(c, Z, [
            (-0.195, 0.149),
            (-0.189, 0.162),
            (-0.173, 0.165),
            (-0.166, 0.160),
        ], "Cooler", 22, 0.5)

        cylinder(local(0, 0, 0.145), Z, 0.019, 0.169,
                 "Seal", 22, 0.5)

        axial(c, Z, [
            (0.147, 0.166),
            (0.155, 0.171),
            (0.186, 0.171),
            (0.199, 0.161),
            (0.209, 0.140),
            (0.215, 0.118),
        ], "Cooler", 25, 1.0)

        # Neck and breather assembly at the surveyed cap height.
        axial(c, Z, [
            (0.190, 0.079),
            (0.213, 0.083),
            (0.224, 0.077),
            (0.235, 0.072),
        ], "Iron", 18, 1.0)
        nut(local(0.0, 0.0, 0.239), Z, 0.029, 0.047,
            "Zinc", 1.0)
        cylinder(local(0.0, 0.0, 0.262), Z, 0.033, 0.024,
                 "Brass", 12, 1.0)

        # Opposed folded lugs on the breather cap.
        for sign in (-1, 1):
            box(local(0.0, sign * 0.024, 0.265),
                (0.035, 0.041, 0.035), "Zinc", 1.0,
                corner=0.006, axis=0)

        # A narrow steel mounting spine joins the filter head to its
        # lower shoe, occupying the original canister envelope.
        box(local(0.149, 0.0, -0.019), (0.040, 0.092, 0.354),
            "Frame", 0.3, corner=0.009, axis=0)
        box(local(0.132, 0.0, -0.197), (0.092, 0.123, 0.035),
            "Frame", 0.3, corner=0.010)

        for z in (-0.152, 0.107):
            bolt(local(0.166, 0.0, z), X, 0.014, 0.014,
                 "Zinc", 0.5)

        # Recessed drain bleed line on the exposed side of each bowl.
        # Staggering the unions produces small service-installation
        # differences without changing the surveyed mounting centres.
        angle = -2.101 + (index - 1) * 0.018
        radial = V((math.cos(angle), math.sin(angle), 0.0))
        tangent = V((-radial.y, radial.x, 0.0))
        upstream = c + radial * 0.127 + Z * 0.174
        downstream = c + radial * 0.124 - Z * 0.159

        cylinder(c + radial * 0.151 + Z * 0.174,
                 radial, 0.054, 0.025, "Iron", 12, 1.0)
        nut(c + radial * 0.172 + Z * 0.174,
            radial, 0.027, 0.024, "Zinc", 1.0)
        cylinder(c + radial * 0.146 - Z * 0.159,
                 radial, 0.055, 0.023, "Iron", 10, 0.5)

        bleed = [
            upstream,
            c + radial * 0.181 + Z * 0.174,
            c + radial * 0.181 + Z * 0.102 + tangent * 0.003,
            c + radial * 0.179 - Z * 0.036 + tangent * 0.009,
            c + radial * 0.182 - Z * 0.118 + tangent * 0.006,
            c + radial * 0.182 - Z * 0.159,
            downstream,
        ]
        sweep(bleed, 0.0125, "Hose", 9, 1.0, 0.031, 3)

        for zz, direction in ((0.116, Z), (-0.112, -Z)):
            pp = c + radial * 0.181 + Z * zz
            if zz < 0.0:
                pp += tangent * 0.005
            axial(pp, Z, [
                (-0.020, 0.014),
                (-0.016, 0.0175),
                (0.016, 0.0175),
                (0.020, 0.014),
            ], "Zinc", 9, 1.0)

        # A compact retaining clamp bears against the filter body.
        clamp_point = c + radial * 0.163 + tangent * 0.008 - Z * 0.022
        cylinder(clamp_point, radial, 0.043, 0.022,
                 "Iron", 10, 0.5)
        bolt(clamp_point + radial * 0.019,
             radial, 0.010, 0.009, "Zinc", 0.5)

        # Separate machining on the accessible head ports.
        for a in (0.60, 2.51):
            d = V((math.cos(a), math.sin(a), 0.0))
            cylinder(c + d * 0.158 + Z * 0.171, d,
                     0.040, 0.027, "Iron", 10, 0.5)
            nut(c + d * 0.177 + Z * 0.171, d,
                0.022, 0.023, "Zinc", 0.5)

    return (verts, faces, face_mats, face_detail,
            corner_normals, attr_u, attr_v, triangle_count)


# ----------------------------------------------------------------------
# Spend the triangle budget on curved silhouettes. All geometry is
# generated directly, without unapplied modifiers or temporary objects.
# ----------------------------------------------------------------------

low = 0.10
high = 1.60
best = build(low)

if best[-1] > LIMIT:
    raise RuntimeError(
        "Minimum tessellation exceeds the hydraulic equipment budget."
    )

trial = build(high)
if trial[-1] <= LIMIT:
    best = trial
else:
    for iteration in range(14):
        middle = (low + high) * 0.5
        candidate = build(middle)
        if candidate[-1] <= LIMIT:
            best = candidate
            low = middle
        else:
            high = middle

(vertices, polygons, material_ids, details,
 normals, edge_u, edge_v, triangles) = best

mesh = bpy.data.meshes.new(NAME + "_Mesh")
mesh.from_pydata(vertices, [], polygons)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

mesh.polygons.foreach_set("material_index", material_ids)
mesh.polygons.foreach_set("use_smooth", [True] * len(polygons))

detail_attribute = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attribute.data.foreach_set("value", details)

for attr_name, values in (("fabrication_u", edge_u),
                          ("fabrication_v", edge_v)):
    attribute = mesh.attributes.new(
        name=attr_name, type='FLOAT_VECTOR', domain='CORNER'
    )
    attribute.data.foreach_set(
        "vector", [component for value in values for component in value]
    )

# Explicit split normals keep the machined flats planar and the round
# castings smooth. Flat-face normals are derived from the closed winding.
mesh.update()
for polygon in mesh.polygons:
    normal = tuple(polygon.normal)
    for loop_index in polygon.loop_indices:
        if normals[loop_index] == (0.0, 0.0, 0.0):
            normals[loop_index] = normal

mesh.normals_split_custom_set(normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangles
assert len(mesh.loop_triangles) <= LIMIT
assert len(mesh.uv_layers) == 0
assert len(mesh.attributes["detail"].data) == len(mesh.polygons)

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
