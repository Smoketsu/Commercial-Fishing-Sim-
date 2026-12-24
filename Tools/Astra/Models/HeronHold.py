import bpy
import bmesh
import mathutils
import math
import random

# HeronHold
# Ship coordinates in metres. Bow -Y, starboard -X.
# The walking surface is at Z = -2.330.
# All components are built directly into one mesh.

random.seed(186690)
V = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI
LIMIT = 30000

verts = []
faces = []
face_materials = []
face_detail = []
face_smooth = []
triangles = 0
materials = []
material_ids = {}


# ---------------------------------------------------------------------------
# Material construction
# ---------------------------------------------------------------------------

def material(name, colour, metallic, roughness, kind="paint"):
    mat = bpy.data.materials.new("HeronHold_" + name)
    mat.use_nodes = True
    mat.diffuse_color = (*colour, 1.0)

    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links

    def node(t):
        return nodes.new(t)

    def put(socket, x):
        if isinstance(x, (int, float)):
            socket.default_value = x
        elif isinstance(x, tuple):
            socket.default_value = x
        else:
            links.new(x, socket)

    def op(operation, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b):
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def maximum(a, b):
        return op("MAXIMUM", a, b)

    def minimum(a, b):
        return op("MINIMUM", a, b)

    def absolute(a):
        return op("ABSOLUTE", a)

    def saturate(a):
        return op("MULTIPLY", a, 1.0, True)

    def ramp(a, lo, hi):
        return saturate(mul(sub(a, lo), 1.0 / (hi - lo)))

    def mix(a, b, factor):
        n = node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.clamp_factor = True
        put(n.inputs[0], factor)
        put(n.inputs[6], a)
        put(n.inputs[7], b)
        return n.outputs[2]

    def rgb(c):
        return (c[0], c[1], c[2], 1.0)

    def shade(c, f):
        return rgb(tuple(min(1.0, x * f) for x in c))

    def stretch(vector, scale):
        n = node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        put(n.inputs[0], vector)
        put(n.inputs[1], scale)
        return n.outputs[0]

    def separate(vector):
        n = node("ShaderNodeSeparateXYZ")
        put(n.inputs[0], vector)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def noise(vector, scale, detail=3.0, rough=0.62, distortion=0.0):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], vector)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def attribute(attr_name):
        n = node("ShaderNodeAttribute")
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = attr_name
        return n.outputs["Vector"]

    def periodic_distance(coord, spacing):
        return op("PINGPONG", coord, spacing * 0.5)

    def thin_line(distance, width, softness):
        return sub(1.0, ramp(distance, width, width + softness))

    out = node("ShaderNodeOutputMaterial")
    bsdf = node("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = node("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    x, y, z = separate(co)

    broad = noise(co, 0.83, 4.0, 0.66)
    patch = noise(co, 4.7, 4.0, 0.69, 0.18)
    fleck = noise(co, 37.0, 3.0, 0.73)
    grain = noise(co, 188.0, 2.0, 0.68)
    fine = noise(co, 470.0, 1.5, 0.60)

    # Face-local distances are generated from mesh positions, without UVs.
    # They give the paint a physically scaled chipped perimeter.
    local_u, local_v, unused = separate(attribute("plate_offset"))
    half_u, half_v, unused = separate(attribute("plate_half"))
    du = sub(half_u, absolute(local_u))
    dv = sub(half_v, absolute(local_v))
    boundary = minimum(du, dv)

    irregular = add(mul(sub(fleck, 0.5), 0.017),
                    mul(sub(grain, 0.5), 0.007))
    edge = thin_line(add(boundary, irregular), 0.0018, 0.0075)
    edge = mul(edge, ramp(add(patch, mul(fleck, 0.38)), 0.40, 0.83))

    # Slowly varying dampness, salt deposits and contamination.
    low = sub(1.0, ramp(z, -2.32, -1.77))
    wet_noise = noise(stretch(co, (1.1, 1.1, 0.48)), 2.7, 4.0, 0.65)
    damp = ramp(add(wet_noise, mul(low, 0.21)), 0.40, 0.74)
    salt = mul(ramp(add(fleck, mul(grain, 0.27)), 0.744, 0.91),
               ramp(patch, 0.46, 0.72))

    streak_noise = noise(stretch(co, (1.0, 1.0, 0.115)),
                         31.0, 3.5, 0.68, 0.18)
    streak = mul(ramp(streak_noise, 0.53, 0.76),
                 ramp(patch, 0.47, 0.69))

    # Irregular scouring from shovels, boots and stored boards.
    scratch_co = stretch(co, (7.0, 1.2, 15.0))
    scratch = noise(scratch_co, 16.0, 2.0, 0.70, 0.35)
    scratch = mul(ramp(scratch, 0.68, 0.81), ramp(patch, 0.42, 0.65))

    base = mix(shade(colour, 0.77), shade(colour, 1.11),
               ramp(broad, 0.22, 0.77))
    base = mix(base, shade(colour, 1.055),
               mul(ramp(patch, 0.53, 0.63), 0.35))

    rough = add(roughness, mul(sub(fleck, 0.5), 0.23))
    metal = metallic
    height = add(mul(grain, 0.36), mul(fine, 0.17))
    bump_distance = 0.0012
    bump_strength = 0.32

    if kind in ("paint", "liner", "frame", "blue", "deckhead"):
        chipped = maximum(mul(edge, 0.94), mul(scratch, 0.48))
        islands = mul(ramp(fleck, 0.675, 0.80),
                      ramp(patch, 0.59, 0.76))
        chipped = maximum(chipped, mul(islands, 0.72))

        primer = (0.162, 0.129, 0.089, 1.0)
        exposed = (0.201, 0.218, 0.205, 1.0)
        oxide = (0.115, 0.039, 0.014, 1.0)
        rust = mul(chipped, ramp(add(patch, mul(grain, 0.29)), 0.53, 0.84))

        base = mix(base, primer, mul(chipped, 0.81))
        base = mix(base, exposed, ramp(chipped, 0.60, 0.94))
        base = mix(base, oxide, mul(rust, 0.87))

        if kind in ("liner", "frame"):
            # Staining below the real frame fastener stations.
            frame_y = periodic_distance(add(y, 2.10), 1.10)
            wander = mul(sub(streak_noise, 0.5), 0.018)
            run_width = add(0.009, mul(patch, 0.018))
            run = sub(1.0, ramp(sub(add(frame_y, wander), run_width),
                                0.0, 0.023))
            upper = mul(ramp(z, -1.32, -0.91),
                        sub(1.0, ramp(z, -0.833, -0.808)))
            lower = mul(ramp(z, -2.32, -2.14),
                        sub(1.0, ramp(z, -2.075, -2.045)))
            run = mul(run, maximum(upper, lower))
            run = mul(run, add(0.25, mul(streak_noise, 0.72)))
            base = mix(base, (0.219, 0.081, 0.028, 1.0),
                       mul(run, 0.61))
            base = mix(base, (0.204, 0.152, 0.095, 1.0),
                       mul(streak, 0.13))

        if kind == "liner":
            # Compressed liner seams, including the damp gasket edges.
            sy = periodic_distance(add(y, 2.10), 1.10)
            sz = periodic_distance(add(z, 2.33), 0.708)
            seams = maximum(thin_line(sy, 0.0012, 0.0025),
                            thin_line(sz, 0.001, 0.002))
            base = mix(base, (0.111, 0.130, 0.115, 1.0),
                       mul(seams, 0.66))
            height = sub(height, mul(seams, 0.26))

        if kind == "deckhead":
            joint = periodic_distance(add(y, 3.0), 1.33)
            seams = thin_line(joint, 0.0014, 0.0028)
            base = mix(base, (0.140, 0.159, 0.154, 1.0),
                       mul(seams, 0.64))
            height = sub(height, mul(seams, 0.25))

        base = mix(base, (0.074, 0.091, 0.068, 1.0),
                   mul(mul(low, damp), 0.36))
        base = mix(base, (0.690, 0.675, 0.578, 1.0),
                   mul(salt, 0.25))
        metal = maximum(metallic, mul(chipped, sub(0.71, mul(rust, 0.55))))
        rough = sub(rough, mul(damp, 0.17))
        rough = add(rough, mul(rust, 0.14))
        height = add(height, mul(chipped, -0.40))
        height = add(height, mul(fleck, 0.16))

    elif kind in ("wood_x", "wood_y"):
        if kind == "wood_x":
            fibre_co = stretch(co, (0.095, 1.7, 1.35))
            scar_co = stretch(co, (0.37, 1.4, 3.1))
        else:
            fibre_co = stretch(co, (1.7, 0.095, 1.35))
            scar_co = stretch(co, (1.8, 0.37, 3.1))

        fibre = noise(fibre_co, 24.0, 4.0, 0.68, 0.35)
        fibre_fine = noise(fibre_co, 107.0, 2.4, 0.60, 0.19)
        cut = noise(scar_co, 69.0, 2.0, 0.67, 0.22)
        cut = mul(ramp(cut, 0.68, 0.815), ramp(patch, 0.39, 0.63))

        base = mix(shade(colour, 0.43), shade(colour, 1.31),
                   ramp(fibre, 0.26, 0.73))
        base = mix(base, (0.245, 0.202, 0.145, 1.0),
                   mul(ramp(broad, 0.42, 0.69), 0.53))
        grey = mul(ramp(patch, 0.41, 0.67),
                   ramp(fibre_fine, 0.38, 0.71))
        base = mix(base, (0.265, 0.269, 0.229, 1.0), mul(grey, 0.63))
        base = mix(base, (0.400, 0.281, 0.152, 1.0),
                   maximum(mul(edge, 0.70), mul(cut, 0.88)))
        base = mix(base, (0.041, 0.052, 0.034, 1.0),
                   mul(damp, add(0.18, mul(low, 0.40))))
        base = mix(base, (0.558, 0.539, 0.429, 1.0), mul(salt, 0.31))
        rough = sub(rough, mul(damp, 0.23))
        height = add(mul(fibre, 0.49), mul(fibre_fine, 0.36))
        height = sub(height, mul(cut, 0.39))
        height = sub(height, mul(edge, 0.19))
        bump_distance = 0.0024
        bump_strength = 0.46

    elif kind == "floor":
        # The entire aisle remains one flat walking plane.
        # Plate joins, inlaid drainage strips and tread wear are baked.
        ax = absolute(x)
        seam_y = periodic_distance(add(y, 2.0), 0.78)
        seam = thin_line(seam_y, 0.0015, 0.0037)

        side_joint = thin_line(absolute(sub(ax, 0.62)), 0.0037, 0.006)
        drain = thin_line(absolute(sub(ax, 0.86)), 0.015, 0.004)
        active = mul(ramp(y, -13.51, -13.43),
                     sub(1.0, ramp(y, -6.64, -6.57)))
        drain = mul(drain, active)
        side_joint = mul(side_joint, active)

        slots = periodic_distance(add(y, 6.73), 0.319)
        slots = mul(thin_line(slots, 0.069, 0.006), drain)

        path = sub(1.0, ramp(ax, 0.30, 0.82))
        edge_dirt = ramp(ax, 0.76, 1.20)
        scuff_noise = noise(stretch(co, (2.2, 0.47, 1.0)),
                            33.0, 3.0, 0.67, 0.43)
        scuff = mul(ramp(scuff_noise, 0.58, 0.76), path)
        scrub = mul(path, ramp(add(patch, mul(fleck, 0.31)), 0.44, 0.81))

        base = mix(base, (0.197, 0.236, 0.201, 1.0), mul(scrub, 0.53))
        base = mix(base, (0.240, 0.245, 0.213, 1.0), mul(scuff, 0.67))
        slime = mul(damp, add(0.26, mul(edge_dirt, 0.68)))
        base = mix(base, (0.040, 0.062, 0.045, 1.0), mul(slime, 0.72))
        base = mix(base, (0.321, 0.337, 0.288, 1.0), mul(salt, 0.46))
        base = mix(base, (0.027, 0.045, 0.040, 1.0),
                   mul(maximum(seam, side_joint), 0.80))
        base = mix(base, (0.167, 0.187, 0.176, 1.0), drain)
        base = mix(base, (0.026, 0.037, 0.031, 1.0), mul(slots, 0.88))

        metal = add(0.13, mul(scrub, 0.23))
        metal = maximum(metal, mul(drain, 0.68))
        rough = sub(rough, mul(damp, 0.255))
        rough = sub(rough, mul(scuff, 0.08))
        height = add(mul(grain, 0.42), mul(fine, 0.21))
        height = sub(height, mul(maximum(seam, side_joint), 0.47))
        height = sub(height, mul(slots, 0.55))
        height = sub(height, mul(scuff, 0.17))
        bump_distance = 0.0022
        bump_strength = 0.51

    elif kind in ("steel", "alloy", "darksteel"):
        polish = maximum(mul(edge, 0.74), mul(scratch, 0.65))
        pit = mul(ramp(fleck, 0.60, 0.77), ramp(patch, 0.48, 0.71))
        oxide = (0.118, 0.047, 0.018, 1.0)
        if kind == "alloy":
            oxide = (0.254, 0.272, 0.245, 1.0)
        base = mix(base, oxide, mul(pit, 0.68))
        base = mix(base, (0.411, 0.443, 0.416, 1.0), mul(polish, 0.66))
        base = mix(base, (0.040, 0.055, 0.042, 1.0),
                   mul(mul(damp, low), 0.49))
        base = mix(base, (0.558, 0.560, 0.477, 1.0), mul(salt, 0.26))
        rough = add(rough, mul(pit, 0.21))
        rough = sub(rough, mul(polish, 0.16))
        rough = sub(rough, mul(damp, 0.085))
        metal = sub(metallic, mul(pit, 0.55))
        height = sub(height, mul(pit, 0.39))
        bump_distance = 0.0009

    elif kind == "glass":
        cloud = noise(co, 12.0, 3.0, 0.63)
        base = mix((0.281, 0.311, 0.267, 1.0),
                   (0.599, 0.608, 0.498, 1.0),
                   ramp(cloud, 0.19, 0.78))
        base = mix(base, (0.170, 0.197, 0.149, 1.0),
                   mul(streak, 0.29))
        rough = add(0.34, mul(fleck, 0.23))
        height = mul(grain, 0.19)
        bump_distance = 0.00035
        bump_strength = 0.19

    elif kind == "rubber":
        base = mix(base, (0.076, 0.082, 0.065, 1.0), mul(salt, 0.22))
        rough = sub(rough, mul(damp, 0.13))
        bump_distance = 0.0007

    elif kind == "void":
        base = mix(shade(colour, 0.63), shade(colour, 1.24), broad)
        rough = add(0.56, mul(fleck, 0.20))
        bump_strength = 0.15

    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_distance
    put(bump.inputs["Height"], height)

    put(bsdf.inputs["Base Color"], base)
    put(bsdf.inputs["Metallic"], saturate(metal))
    put(bsdf.inputs["Roughness"], minimum(0.94, maximum(0.16, rough)))
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])

    material_ids[name] = len(materials)
    materials.append(mat)
    return name


LINER = material("Insulated_Enamel", (0.570, 0.594, 0.535), 0.05, 0.52, "liner")
WHITE = material("Old_Ivory", (0.501, 0.524, 0.465), 0.08, 0.49, "paint")
FRAME = material("Frame_Enamel", (0.421, 0.470, 0.427), 0.12, 0.48, "frame")
CEILING = material("Deckhead", (0.474, 0.509, 0.468), 0.07, 0.51, "deckhead")
BLUE = material("Hull_Blue", (0.021, 0.049, 0.081), 0.18, 0.48, "blue")
FLOOR = material("Wet_Deck", (0.118, 0.164, 0.138), 0.13, 0.49, "floor")
STEEL = material("Worn_Steel", (0.174, 0.199, 0.194), 0.79, 0.39, "steel")
ALLOY = material("Marine_Aluminium", (0.316, 0.346, 0.331), 0.74, 0.42, "alloy")
DARK = material("Dark_Galvanised", (0.075, 0.099, 0.096), 0.66, 0.49, "darksteel")
WOODX = material("Crossgrain_Boards", (0.247, 0.169, 0.093), 0.0, 0.61, "wood_x")
WOODY = material("Pen_Boards", (0.277, 0.190, 0.107), 0.0, 0.60, "wood_y")
RUBBER = material("Gasket", (0.018, 0.024, 0.022), 0.0, 0.67, "rubber")
GLASS = material("Dull_Lamp_Glass", (0.442, 0.476, 0.401), 0.03, 0.47, "glass")
VOID = material("Bilge_Shadow", (0.011, 0.018, 0.016), 0.18, 0.68, "void")


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, mat, detail=0.5, smooth=False):
    global triangles
    indices = tuple(indices)
    if len(indices) < 3:
        return
    faces.append(indices)
    face_materials.append(material_ids[mat])
    face_detail.append(float(detail))
    face_smooth.append(bool(smooth))
    triangles += len(indices) - 2


def available(cost):
    return triangles + cost <= LIMIT


def planar_area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] -
               poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly))) * 0.5


def prism(poly, axis, lo, hi, mat, detail=0.5, capmat=None,
          side_mats=None, smooth_sides=False):
    if hi < lo:
        lo, hi = hi, lo
    poly = list(poly)
    if planar_area(poly) < 0.0:
        poly.reverse()
    n = len(poly)
    a = (axis + 1) % 3
    b = (axis + 2) % 3

    rings = []
    for t in (lo, hi):
        ring = []
        for u, v in poly:
            p = [0.0, 0.0, 0.0]
            p[axis] = t
            p[a] = u
            p[b] = v
            ring.append(vertex(p))
        rings.append(ring)

    bottom, top = rings
    face(reversed(bottom), capmat or mat, detail)
    face(top, capmat or mat, detail)
    for i in range(n):
        j = (i + 1) % n
        m = side_mats[i] if side_mats else mat
        face((bottom[i], bottom[j], top[j], top[i]),
             m, detail, smooth_sides)


def box(c, dims, mat, detail=0.5, cut=0.0, axis=None):
    c = tuple(c)
    dims = tuple(dims)
    if min(dims) <= 0.0:
        return
    if axis is None:
        axis = max(range(3), key=lambda k: dims[k])
    a = (axis + 1) % 3
    b = (axis + 2) % 3
    u0 = c[a] - dims[a] * 0.5
    u1 = c[a] + dims[a] * 0.5
    v0 = c[b] - dims[b] * 0.5
    v1 = c[b] + dims[b] * 0.5
    r = min(cut, dims[a] * 0.44, dims[b] * 0.44)
    if r > 0.00001:
        poly = [(u0 + r, v0), (u1 - r, v0),
                (u1, v0 + r), (u1, v1 - r),
                (u1 - r, v1), (u0 + r, v1),
                (u0, v1 - r), (u0, v0 + r)]
    else:
        poly = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    prism(poly, axis, c[axis] - dims[axis] * 0.5,
          c[axis] + dims[axis] * 0.5, mat, detail)


def basis(p0, p1):
    w = (V(p1) - V(p0)).normalized()
    ref = V((0, 0, 1)) if abs(w.z) < 0.89 else V((0, 1, 0))
    u = ref.cross(w).normalized()
    v = w.cross(u).normalized()
    return u, v, w


def beam(p0, p1, width, depth, mat, detail=0.5, prefer=None):
    p0, p1 = V(p0), V(p1)
    u, v, w = basis(p0, p1)
    if prefer is not None:
        ref = V(prefer)
        u = (ref - w * ref.dot(w)).normalized()
        v = w.cross(u).normalized()
    a = width * 0.5
    b = depth * 0.5
    rings = []
    for p in (p0, p1):
        rings.append([vertex(p + u * i + v * j)
                      for i, j in ((-a, -b), (a, -b), (a, b), (-a, b))])
    lo, hi = rings
    face(reversed(lo), mat, detail)
    face(hi, mat, detail)
    for i in range(4):
        j = (i + 1) % 4
        face((lo[i], lo[j], hi[j], hi[i]), mat, detail)


def cylinder(p0, p1, radius, mat, detail=0.5, n=10,
             r1=None, smooth=True, phase=0.0, capmat=None):
    p0, p1 = V(p0), V(p1)
    u, v, w = basis(p0, p1)
    if r1 is None:
        r1 = radius
    rings = []
    for p, r in ((p0, radius), (p1, r1)):
        ring = []
        for i in range(n):
            a = TAU * i / n + phase
            ring.append(vertex(p + r * (math.cos(a) * u + math.sin(a) * v)))
        rings.append(ring)
    lo, hi = rings
    face(reversed(lo), capmat or mat, detail)
    face(hi, capmat or mat, detail)
    for i in range(n):
        j = (i + 1) % n
        face((lo[i], lo[j], hi[j], hi[i]), mat, detail, smooth)


def ring(p0, p1, outer, inner, mat, detail=0.5, n=16):
    p0, p1 = V(p0), V(p1)
    u, v, w = basis(p0, p1)
    rings = []
    for p, r in ((p0, outer), (p1, outer), (p1, inner), (p0, inner)):
        q = []
        for i in range(n):
            a = TAU * i / n
            q.append(vertex(p + r * (u * math.cos(a) + v * math.sin(a))))
        rings.append(q)
    for k in range(4):
        a = rings[k]
        b = rings[(k + 1) % 4]
        for i in range(n):
            j = (i + 1) % n
            face((a[i], a[j], b[j], b[i]), mat, detail, k in (0, 2))


def bolt(p, outward, radius=0.012, length=0.009,
         mat=STEEL, detail=1.0):
    p = V(p)
    d = V(outward).normalized()
    cylinder(p - d * 0.0022, p + d * length, radius,
             mat, detail, 6, smooth=False, phase=random.uniform(0.0, PI / 3))


def slab_with_openings(x0, x1, y0, y1, z0, z1, holes,
                       topmat, bottommat, sidemat, topdetail, bottomdetail):
    # Shared vertices around every aperture keep the slab watertight.
    xs = sorted(set([x0, x1] + [t for h in holes for t in h[:2]]))
    ys = sorted(set([y0, y1] + [t for h in holes for t in h[2:]]))
    grid = {}
    cells = set()

    def vid(i, j, k):
        key = (i, j, k)
        if key not in grid:
            grid[key] = vertex((xs[i], ys[j], z0 if k == 0 else z1))
        return grid[key]

    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x = (xs[i] + xs[i + 1]) * 0.5
            y = (ys[j] + ys[j + 1]) * 0.5
            if not any(a < x < b and c < y < d for a, b, c, d in holes):
                cells.add((i, j))

    for i, j in sorted(cells):
        corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
        lower = [vid(a, b, 0) for a, b in corners]
        upper = [vid(a, b, 1) for a, b in corners]
        face(reversed(lower), bottommat, bottomdetail)
        face(upper, topmat, topdetail)
        for k, delta in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if (i + delta[0], j + delta[1]) not in cells:
                l = (k + 1) % 4
                face((lower[k], lower[l], upper[l], upper[k]), sidemat, 0.5)


def knee_with_hole(s, y):
    # A flanged triangular frame knee with a genuine through-hole.
    # Coordinates in the local wall plane.
    outer = [(2.329, -0.202), (2.194, -0.202),
             (2.261, -0.676), (2.329, -0.676)]
    cx, cz, r = 2.269, -0.352, 0.039
    n = 12
    inner = [(cx + r * math.cos(PI / 4 + TAU * i / n),
              cz + r * math.sin(PI / 4 + TAU * i / n))
             for i in range(n)]
    # Adapt the inner ring's correspondence to the trapezoid corners.
    # Each quadrant is joined by one triangulable planar face.
    sides = []
    for yy in (y - 0.009 * s, y + 0.009 * s):
        oo = [vertex((s * x, yy, z)) for x, z in outer]
        ii = [vertex((s * x, yy, z)) for x, z in inner]
        sides.append((oo, ii))

    front, back = sides
    for i in range(4):
        j = (i + 1) % 4
        seq = [front[0][i], front[0][j]]
        seq += [front[1][k % n] for k in range((i + 1) * 3, i * 3 - 1, -1)]
        face(seq, FRAME, 0.5)
        seq = [back[0][i], back[0][j]]
        seq += [back[1][k % n] for k in range((i + 1) * 3, i * 3 - 1, -1)]
        face(reversed(seq), FRAME, 0.5)

        face((front[0][i], back[0][i], back[0][j], front[0][j]),
             FRAME, 0.5)

    for i in range(n):
        j = (i + 1) % n
        face((front[1][j], back[1][j], back[1][i], front[1][i]),
             STEEL, 0.5, True)

    beam((s * 2.199, y, -0.207), (s * 2.264, y, -0.674),
         0.066, 0.014, FRAME, 0.5, (0, 1, 0))


def channel_post(s, x, y, inner):
    # Open rolled channel. The pair of flanges captures the pen boards.
    d = 1.0 if inner else -1.0
    profile = [(-0.030, -0.022), (0.030, -0.022),
               (0.030, -0.013), (-0.019, -0.013),
               (-0.019, 0.013), (0.030, 0.013),
               (0.030, 0.022), (-0.030, 0.022)]
    poly = [(s * (x + d * a), y + b) for a, b in profile]
    prism(poly, 2, -2.295, -0.518, ALLOY, 1.0)


def angle_rail(s, y, z, direction):
    # Horizontal shelf bearer with an integral turned lip.
    profile = [(-0.014, -0.025), (0.015, -0.025),
               (0.015, 0.015), (0.032, 0.015),
               (0.032, 0.025), (-0.014, 0.025)]
    poly = [(y + direction * a, z + b) for a, b in profile]
    prism(poly, 0, s * 1.124, s * 2.196, ALLOY, 0.85)


# ---------------------------------------------------------------------------
# Insulated shell, floor and deckhead
# ---------------------------------------------------------------------------

FLOOR_Z = -2.330

bilge_openings = [
    (-2.085, -1.995, -14.48, -6.60),
    (1.995, 2.085, -14.48, -6.60)
]

slab_with_openings(-2.43, 2.43, -14.94, -1.92,
                   -2.415, FLOOR_Z, bilge_openings,
                   FLOOR, BLUE, DARK, 1.0, 0.15)

hatches = [
    (1.04, 1.92, -13.88, -12.92),
    (-1.96, -1.18, -3.96, -2.94),
    (-1.96, -1.18, -9.22, -8.12)  # under the chute in the deck
]

slab_with_openings(-2.428, 2.428, -14.938, -1.922,
                   -0.197, -0.185, hatches,
                   FRAME, CEILING, STEEL, 0.15, 0.3)

# Long insulated wall sections with a rolled bilge return.
for s in (-1, 1):
    wall = [(-2.404, s * 2.425),
            (-2.404, s * 2.353),
            (-2.347, s * 2.313),
            (-2.302, s * 2.306),
            (-2.258, s * 2.354),
            (-0.245, s * 2.354),
            (-0.193, s * 2.318),
            (-0.189, s * 2.425)]
    prism(wall, 1, -14.903, -1.956, LINER, 0.5)

    # Steel outer skin and continuous insulated kick return.
    box((s * 2.421, -8.43, -1.292),
        (0.018, 12.976, 2.202), BLUE, 0.15)
    box((s * 2.333, -8.43, -2.271),
        (0.049, 12.883, 0.112), FRAME, 0.5, 0.009, 1)

# End linings and the original internal transverse bulkhead.
for y in (-14.897, -1.963):
    box((0.0, y, -1.263), (4.735, 0.082, 2.149), LINER, 0.5, 0.014, 0)

box((0.0, -6.40, -1.260), (4.70, 0.100, 2.15),
    LINER, 0.5, 0.010, 0)

# Low-profile termination bars and buried ends of the bulkhead liners.
bulkhead_faces = [
    (-14.856, 1), (-6.450, -1), (-6.350, 1), (-2.004, -1)
]
for y, direction in bulkhead_faces:
    for x in (-2.297, 2.297):
        box((x, y + direction * 0.007, -1.271),
            (0.060, 0.019, 2.108), FRAME, 0.5)
    for z in (-2.288, -0.242):
        box((0.0, y + direction * 0.006, z),
            (4.582, 0.018, 0.062), FRAME, 0.5)
    for x in (-1.555, -0.518, 0.518, 1.555):
        box((x, y + direction * 0.0035, -1.266),
            (0.027, 0.011, 1.992), WHITE, 0.5)

# The bilges are recessed outside the central walking area.
# Continuous longitudinal bars sit exactly flush with the deck.
right_bays = [-7.05, -7.85, -8.65, -9.45, -10.25, -11.05]
left_bays = [-6.91, -7.68, -9.75, -10.55, -11.35, -12.15]
bay_centres = {1: right_bays, -1: left_bays}

for s in (-1, 1):
    box((s * 2.04, -10.54, -2.401),
        (0.106, 7.901, 0.026), VOID, 0.2)
    for dx in (-0.036, 0.0, 0.036):
        box((s * 2.04 + dx, -10.54, -2.344),
            (0.0105, 7.888, 0.028), DARK, 0.75)

    for k in range(98):
        y = -14.449 + k * 0.08045
        obscured = any(abs(y - centre) < 0.35 for centre in bay_centres[s])
        if obscured and k % 6:
            continue
        box((s * 2.04, y, -2.3458),
            (0.093, 0.018, 0.0284), STEEL, 0.75)

# Hatch liners. All four sides remain outside their clear openings.
for x0, x1, y0, y1 in hatches:
    for x, d in ((x0, -1), (x1, 1)):
        box((x + d * 0.009, (y0 + y1) * 0.5, -0.203),
            (0.018, y1 - y0 + 0.035, 0.031), STEEL, 0.75)
    for y, d in ((y0, -1), (y1, 1)):
        box(((x0 + x1) * 0.5, y + d * 0.009, -0.204),
            (x1 - x0, 0.018, 0.032), STEEL, 0.75)


# ---------------------------------------------------------------------------
# Frames and deckhead beams
# ---------------------------------------------------------------------------

frame_stations = [-2.10 - 1.10 * i for i in range(12)]
beam_stations = [-3.00, -4.33, -5.66, -6.99,
                 -9.65, -10.98, -12.31, -13.64]

for s in (-1, 1):
    for y in frame_stations:
        # Welded T-section, with its narrow flange facing the hold.
        t = [(2.297, -0.025), (2.310, -0.025),
             (2.310, -0.007), (2.361, -0.007),
             (2.361, 0.007), (2.310, 0.007),
             (2.310, 0.025), (2.297, 0.025)]
        prism([(s * x, y + dy) for x, dy in t],
              2, -2.334, -0.190, FRAME, 0.5)
        knee_with_hole(s, y)

        for z in (-0.817, -2.056):
            bolt((s * 2.297, y, z), (-s, 0, 0),
                 0.013, 0.008, STEEL, 0.65)

for y in beam_stations:
    intervals = [(-2.35, 2.35)]
    for x0, x1, y0, y1 in hatches:
        if y0 - 0.036 < y < y1 + 0.036:
            split = []
            for a, b in intervals:
                if x0 > a:
                    split.append((a, min(x0, b)))
                if x1 < b:
                    split.append((max(x1, a), b))
            intervals = [(a, b) for a, b in split if b - a > 0.025]

    for a, b in intervals:
        box(((a + b) * 0.5, y, -0.2015),
            (b - a, 0.070, 0.041), WHITE, 0.3, 0.005, 0)

    for s in (-1, 1):
        x = s * 1.29
        # Clip the doubler plates at the ladder wells.
        segments = [(y - 0.325, y + 0.325)]
        for x0, x1, y0, y1 in hatches:
            if x0 - 0.070 < x < x1 + 0.070:
                new = []
                for a, b in segments:
                    if b <= y0 or a >= y1:
                        new.append((a, b))
                    else:
                        if a < y0:
                            new.append((a, y0))
                        if b > y1:
                            new.append((y1, b))
                segments = new

        for a, b in segments:
            if b - a < 0.036:
                continue
            box((x, (a + b) * 0.5, -0.231),
                (0.139, b - a, 0.077), FRAME, 0.3)
            box((x, (a + b) * 0.5, -0.271),
                (0.102, max(0.025, b - a - 0.060), 0.011),
                STEEL, 0.3)

# Long, rounded insulated side trunks, interrupted at the forward ladder.
for s in (-1, 1):
    runs = [(-14.54, -6.52)]
    if s == 1:
        runs = [(-14.54, -13.895), (-12.905, -6.52)]

    for a, b in runs:
        poly = []
        for i in range(24):
            angle = TAU * i / 24
            z = -0.610 + 0.380 * math.cos(angle)
            x = s * (1.65 + 0.555 * math.sin(angle))
            poly.append((z, x))
        prism(poly, 1, a, b, WHITE, 0.3, WHITE, smooth_sides=True)

    for y in (-7.02, -8.04, -9.07, -10.09, -11.12, -12.14, -13.16):
        if s == 1 and -13.895 < y < -12.905:
            continue
        cylinder((s * 2.15, y, -0.458),
                 (s * 2.15, y, -0.319),
                 0.059, ALLOY, 0.3, 8)
        box((s * 2.208, y, -0.351),
            (0.214, 0.042, 0.037), FRAME, 0.3)


# ---------------------------------------------------------------------------
# Pen racks, sliding board slots and shelves
# ---------------------------------------------------------------------------

shelf_levels = [-2.10, -1.81, -1.52, -1.22, -0.93]
rack_fasteners = []
rack_extra = []

for s in (1, -1):
    for index, yc in enumerate(bay_centres[s]):
        # Sealed plinths and replaceable top plates.
        box((s * 1.66, yc, -2.230),
            (1.090, 0.700, 0.202), FRAME, 0.75)
        box((s * 1.66, yc, -2.120),
            (1.110, 0.719, 0.031), ALLOY, 1.0, 0.005, 0)

        # Washable, insulated pen back.
        box((s * 2.210, yc, -1.500),
            (0.031, 0.690, 1.211), LINER, 0.5)

        # Four open channels capture the ends of the lift-out cross boards.
        for x, inner in ((1.13, True), (2.19, False)):
            for d in (-1, 1):
                yy = yc + d * 0.34
                channel_post(s, x, yy, inner)

        for d in (-1, 1):
            yy = yc + d * 0.34
            for z in shelf_levels:
                angle_rail(s, yy, z, -d)

        # The wide upper board has an uninterrupted, flat decal location.
        box((s * 1.130, yc, -0.650),
            (0.060, 0.718, 0.268), WOODY, 1.0, 0.006, 1)
        box((s * 1.103, yc, -0.530),
            (0.035, 0.722, 0.032), ALLOY, 1.0, 0.005, 1)
        box((s * 1.120, yc, -0.819),
            (0.061, 0.701, 0.023), STEEL, 1.0)

        # Front board guides sit immediately behind the aisle-facing posts.
        for d in (-1, 1):
            box((s * 1.145, yc + d * 0.308, -1.476),
                (0.039, 0.018, 1.416), DARK, 0.9)

        # Slightly different working arrangements in the twelve pens.
        # The boards sit on the bearer angles, inside their retaining flanges.
        pattern = (index + (0 if s == 1 else 2)) % 4
        tiers = ((0, 1, 3), (0, 2), (0, 1, 2), (0, 2, 3))[pattern]
        for k in tiers:
            z = shelf_levels[k]
            box((s * 1.660, yc, z + 0.038),
                (1.041, 0.634, 0.027), WOODX, 0.92, 0.004, 0)

        # Paired cross boards are slotted into the end channels.
        # Alternating heights keep the upper shelves accessible.
        for d in (-1, 1):
            yy = yc + d * 0.340
            levels = [0]
            if (index + (1 if d > 0 else 0) + (1 if s < 0 else 0)) % 3 != 0:
                levels.append(1)
            if ((index == 0 and d > 0) or (index == 5 and d < 0)):
                levels.append(2)

            for k in levels:
                zlo = shelf_levels[k] + 0.031
                zhi = shelf_levels[k + 1] - 0.030
                box((s * 1.660, yy, (zlo + zhi) * 0.5),
                    (1.056, 0.024, zhi - zlo),
                    WOODX, 0.88, 0.0035, 0)

        # Removable retaining boards behind the front lips.
        front_levels = [0]
        if pattern in (0, 2):
            front_levels.append(1)
        for k in front_levels:
            z = shelf_levels[k] + 0.113
            box((s * 1.133, yc, z),
                (0.032, 0.612, 0.162), WOODY, 1.0, 0.0055, 1)

        # Short barrel sockets and the keeper block are fixed to the posts.
        # There is no gate or animated hardware.
        for z in (-1.950, -1.150):
            cylinder((s * 1.080, yc + 0.340, z - 0.070),
                     (s * 1.080, yc + 0.340, z + 0.070),
                     0.029, STEEL, 1.0, 8)
            rack_extra.append(("socket", s, yc + 0.340, z))

        box((s * 1.081, yc - 0.330, -1.310),
            (0.051, 0.078, 0.258), FRAME, 1.0)
        box((s * 1.051, yc - 0.330, -1.271),
            (0.020, 0.074, 0.109), STEEL, 1.0)

        # Keep the broad middle of each upper board free for flat decals.
        for d in (-1, 1):
            for z in (-0.583, -0.722):
                bolt((s * 1.100, yc + d * 0.282, z),
                     (-s, 0, 0), 0.0105, 0.006, STEEL, 1.0)

        for d in (-1, 1):
            for z in (-1.035, -1.661, -2.042):
                rack_fasteners.append((s, yc + d * 0.340, z))

# Fixed handhold in its original slightly projecting position.
cylinder((0.950, -9.840, -1.550),
         (0.950, -9.840, -0.550), 0.0245, STEEL, 1.0, 12)
for z in (-1.540, -0.570):
    cylinder((0.944, -9.840, z), (1.117, -9.840, z),
             0.0245, STEEL, 1.0, 10)
    cylinder((1.092, -9.840, z), (1.111, -9.840, z),
             0.039, ALLOY, 1.0, 10)

box((1.081, -8.900, -0.640),
    (0.059, 0.130, 0.089), STEEL, 1.0, 0.007, 1)


# ---------------------------------------------------------------------------
# Two fixed access ladders
# ---------------------------------------------------------------------------

ladders = [
    (1.480, -13.400, (1.170, 1.790)),
    (-1.570, -3.450, (-1.880, -1.260))
]
rung_heights = [-2.10, -1.82, -1.53, -1.25, -0.97, -0.69, -0.40]

for cx, cy, rails in ladders:
    for x in rails:
        cylinder((x, cy, -2.333), (x, cy, -0.188),
                 0.039, ALLOY, 1.0, 12)

        # Short telescoping upper reinforcement and welded foot sockets.
        cylinder((x, cy, -0.697), (x, cy, -0.200),
                 0.044, STEEL, 1.0, 10)
        cylinder((x, cy, -2.331), (x, cy, -2.292),
                 0.056, STEEL, 1.0, 10)
        cylinder((x, cy, -0.705), (x, cy, -0.673),
                 0.048, ALLOY, 1.0, 10)

    for z in rung_heights:
        cylinder((rails[0] - 0.005, cy, z),
                 (rails[1] + 0.005, cy, z),
                 0.0285, ALLOY, 1.0, 9)

    # Inboard brackets below the hatch rim, clear of the climbing space.
    for x in rails:
        d = 1 if x > cx else -1
        edge_x = (1.92 if d > 0 else 1.04) if cx > 0 else (-1.18 if d > 0 else -1.96)
        beam((x, cy, -0.221), (edge_x + d * 0.009, cy, -0.221),
             0.058, 0.034, STEEL, 0.85, (0, 1, 0))


# ---------------------------------------------------------------------------
# End-mounted refrigeration evaporator
# ---------------------------------------------------------------------------

unit_x = 0.240
unit_y = -14.540
unit_z = -1.130

# Stand-off cradle against the end bulkhead.
for x in (-0.347, 0.827):
    box((x, -14.775, -1.155), (0.067, 0.214, 0.913),
        DARK, 0.3, 0.006, 2)
    box((x, -14.737, -0.691), (0.095, 0.268, 0.068),
        STEEL, 0.5)

box((unit_x, unit_y, unit_z),
    (1.500, 0.380, 0.990), WHITE, 0.65, 0.024, 1)
box((unit_x, -14.321, unit_z),
    (1.460, 0.071, 0.959), FRAME, 0.8, 0.014, 1)

# Obscured coil pack and sloping condensate collector.
box((unit_x, -14.400, -1.818),
    (1.260, 0.230, 0.389), DARK, 0.5, 0.010, 0)
for i in range(10):
    z = -1.990 + i * (0.340 / 9.0)
    beam((-0.360, -14.270, z), (0.840, -14.270, z),
         0.071, 0.010, ALLOY, 0.65, (0, 1, 0))

for x in (-0.371, 0.851):
    box((x, -14.291, -1.815),
        (0.026, 0.127, 0.402), FRAME, 0.65)
box((unit_x, -14.354, -2.017),
    (1.276, 0.221, 0.030), STEEL, 0.75, 0.005, 0)

box((unit_x, -14.261, -0.730),
    (1.383, 0.060, 0.073), WHITE, 0.8, 0.008, 0)
box((unit_x, -14.219, -0.730),
    (0.422, 0.030, 0.030), ALLOY, 0.9, 0.004, 0)

fan_centres = (-0.10, 0.58)
for cx in fan_centres:
    cz = -1.120

    cylinder((cx, -14.297, cz), (cx, -14.262, cz),
             0.304, DARK, 0.7, 24)
    cylinder((cx, -14.265, cz), (cx, -14.253, cz),
             0.269, VOID, 0.7, 24)

    ring((cx, -14.282, cz), (cx, -14.211, cz),
         0.304, 0.270, ALLOY, 0.9, 24)

    # Curved, swept impeller vanes set behind the wire guard.
    for k in range(6):
        angle = k * TAU / 6.0 + 0.14
        blade = []
        for radius, offset in ((0.043, -0.17), (0.138, -0.055),
                               (0.249, 0.135), (0.253, 0.390),
                               (0.178, 0.377), (0.072, 0.141)):
            a = angle + offset
            x = cx + radius * math.cos(a)
            z = cz + radius * math.sin(a)
            blade.append((z, x))
        prism(blade, 1, -14.251, -14.223, STEEL, 0.75)

    cylinder((cx, -14.283, cz), (cx, -14.153, cz),
             0.056, FRAME, 0.9, 12)
    cylinder((cx, -14.161, cz), (cx, -14.148, cz),
             0.035, STEEL, 0.9, 10)

    # Radial stays tie the hoop guard to its mounting ring.
    for k in range(6):
        a = TAU * k / 6.0
        ca, sa = math.cos(a), math.sin(a)
        beam((cx + 0.044 * ca, -14.180, cz + 0.044 * sa),
             (cx + 0.289 * ca, -14.180, cz + 0.289 * sa),
             0.009, 0.012, STEEL, 0.95, (0, 1, 0))
        beam((cx + 0.285 * ca, -14.218, cz + 0.285 * sa),
             (cx + 0.285 * ca, -14.176, cz + 0.285 * sa),
             0.013, 0.011, STEEL, 0.9)

    for radius, n in ((0.295, 24), (0.245, 24), (0.200, 20),
                      (0.150, 20), (0.100, 16), (0.055, 12)):
        ring((cx, -14.177, cz), (cx, -14.167, cz),
             radius + 0.004, radius - 0.004, STEEL, 0.95, n)

    for k in range(6):
        a = TAU * k / 6.0 + PI / 6
        bolt((cx + 0.287 * math.cos(a), -14.211,
              cz + 0.287 * math.sin(a)),
             (0, 1, 0), 0.010, 0.0065, STEEL, 0.85)


# ---------------------------------------------------------------------------
# Two enclosed deckhead lamps and their fixed wiring
# ---------------------------------------------------------------------------

lamp_stations = [-7.170, -10.830]
for y in lamp_stations:
    z = -0.284

    # Formed steel mounting trough.
    box((0.0, y, -0.213),
        (1.528, 0.071, 0.043), FRAME, 0.3, 0.006, 0)
    box((0.0, y, -0.237),
        (1.381, 0.074, 0.021), ALLOY, 0.4)

    # Opaque, dull cold-room glass. No transmission or emission.
    cylinder((-0.626, y, z), (0.626, y, z),
             0.040, GLASS, 0.75, 14)

    for s in (-1, 1):
        cylinder((s * 0.614, y, z), (s * 0.686, y, z),
                 0.050, DARK, 0.65, 10)
        cylinder((s * 0.679, y, z), (s * 0.733, y, z),
                 0.043, FRAME, 0.65, 10)
        box((s * 0.697, y, -0.249),
            (0.061, 0.067, 0.082), FRAME, 0.5, 0.005, 2)

    # Protective cage with a circular section and longitudinal stays.
    for x in (-0.630, -0.315, 0.0, 0.315, 0.630):
        ring((x - 0.0045, y, z), (x + 0.0045, y, z),
             0.057, 0.050, STEEL, 0.65, 10)

    for k in range(6):
        a = TAU * k / 6.0 + PI / 6.0
        yy = y + math.cos(a) * 0.0535
        zz = z + math.sin(a) * 0.0535
        beam((-0.650, yy, zz), (0.650, yy, zz),
             0.007, 0.007, STEEL, 0.65, (0, 1, 0))

    cylinder((0.728, y, z), (0.769, y, z),
             0.022, DARK, 0.5, 8)
    beam((0.756, y, z), (0.756, y, -0.211),
         0.024, 0.024, DARK, 0.4)

# Third original rounded deckhead member, a fixed distribution casing.
box((0.0, -12.300, -0.250),
    (1.530, 0.055, 0.194), WHITE, 0.4, 0.022, 0)
box((0.0, -12.300, -0.344),
    (1.429, 0.047, 0.015), STEEL, 0.4)

# Rigid service conduit, directly against the deckhead.
for a, b in ((-12.300, -10.830), (-10.830, -7.170)):
    cylinder((0.756, a, -0.209), (0.756, b, -0.209),
             0.012, DARK, 0.3, 7)

for y in (-7.66, -8.55, -9.43, -10.35, -11.45, -12.10):
    box((0.756, y, -0.207),
        (0.055, 0.030, 0.025), STEEL, 0.3)


# ---------------------------------------------------------------------------
# Secondary hardware, allocated within the remaining triangle budget
# ---------------------------------------------------------------------------

if triangles > LIMIT:
    raise RuntimeError("Primary HeronHold geometry exceeds triangle budget: %d" % triangles)

# Fasteners are concentrated at touch height before remote fittings.
random.shuffle(rack_fasteners)
for s, y, z in rack_fasteners:
    if available(20):
        bolt((s * 1.100, y, z), (-s, 0, 0),
             0.0100, 0.0065, STEEL, 1.0)

for _, s, y, z in rack_extra:
    if available(56):
        for dz in (-0.056, 0.056):
            cylinder((s * 1.080, y, z + dz - 0.007),
                     (s * 1.080, y, z + dz + 0.007),
                     0.032, ALLOY, 1.0, 8)

# Flush inset fasteners on the keeper plates.
for s in (1, -1):
    for yc in bay_centres[s]:
        if available(40):
            for z in (-1.235, -1.307):
                bolt((s * 1.041, yc - 0.330, z),
                     (-s, 0, 0), 0.009, 0.0055, DARK, 1.0)

# Short rolled shelf-edge protectors on exposed working tiers.
for s in (1, -1):
    for index, yc in enumerate(bay_centres[s]):
        pattern = (index + (0 if s == 1 else 2)) % 4
        tiers = ((0, 1, 3), (0, 2), (0, 1, 2), (0, 2, 3))[pattern]
        for k in tiers:
            if available(28):
                box((s * 1.142, yc, shelf_levels[k] + 0.037),
                    (0.017, 0.625, 0.034), ALLOY, 1.0, 0.003, 1)

# Ladder rung socket reinforcements.
for cx, cy, rails in ladders:
    for z in rung_heights:
        if available(56):
            for x in rails:
                d = 1 if x < cx else -1
                cylinder((x + d * 0.023, cy, z),
                         (x + d * 0.056, cy, z),
                         0.034, STEEL, 1.0, 8)

# Small welded heels at the floor ends of the frames.
for s in (-1, 1):
    for y in frame_stations:
        if available(12):
            box((s * 2.326, y, -2.310),
                (0.095, 0.115, 0.037), STEEL, 0.65)

# Fasteners in the liner termination bars.
for y, d in bulkhead_faces:
    for x in (-2.297, 2.297, -1.555, -0.518, 0.518, 1.555):
        for z in (-2.154, -1.450, -0.742, -0.351):
            if available(20):
                dy = 0.017 if abs(x) > 2.0 else 0.010
                bolt((x, y + d * dy, z),
                     (0, d, 0), 0.009, 0.0055, ALLOY, 0.5)

# Beam landing clips, away from the hatch openings.
for s in (-1, 1):
    for y in beam_stations:
        x = s * 1.29
        if any(a - 0.1 < x < b + 0.1 and c - 0.35 < y < d + 0.35
               for a, b, c, d in hatches):
            continue
        for dy in (-0.225, 0.225):
            if available(20):
                bolt((x, y + dy, -0.2765), (0, 0, -1),
                     0.011, 0.006, STEEL, 0.3)

# Additional visible foot and casing bolts when budget permits.
for cx, cy, rails in ladders:
    for x in rails:
        for d in (-1, 1):
            if available(20):
                bolt((x, cy + d * 0.043, -2.292),
                     (0, 0, 1), 0.008, 0.005, STEEL, 1.0)

for x in (-0.441, 0.921):
    for z in (-1.548, -1.344, -0.891, -0.697):
        if available(20):
            bolt((x, -14.2855, z), (0, 1, 0),
                 0.012, 0.007, STEEL, 0.8)


# ---------------------------------------------------------------------------
# Assemble one stationary object, retaining the ship's own origin
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronHold")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for poly, mid, smooth in zip(mesh.polygons, face_materials, face_smooth):
    poly.material_index = mid
    poly.use_smooth = smooth

# Component-wise winding correction on the closed disconnected solids.
# All elements are true solid sections, including the grille hoops,
# channel flanges, liner plates and through-hole frame knees.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()

# Preserve original per-face metadata across the topology pass.
source_layer = bm.faces.layers.int.new("source_face")
for i, f in enumerate(bm.faces):
    f[source_layer] = i

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Explicitly orient every disconnected manifold by signed volume.
# Local reference points avoid cancellation at the ship's offset coordinates.
visited = set()
for seed in bm.faces:
    if seed in visited:
        continue
    stack = [seed]
    visited.add(seed)
    component = []
    while stack:
        f = stack.pop()
        component.append(f)
        for e in f.edges:
            for other in e.link_faces:
                if other not in visited:
                    visited.add(other)
                    stack.append(other)

    reference = component[0].verts[0].co.copy()
    volume6 = 0.0
    for f in component:
        points = [v.co - reference for v in f.verts]
        p0 = points[0]
        for i in range(1, len(points) - 1):
            volume6 += p0.dot(points[i].cross(points[i + 1]))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

# The face float is consumed by the game asset's texture allocation pass.
detail_layer = bm.faces.layers.float.new("detail")
for f in bm.faces:
    old = f[source_layer]
    f[detail_layer] = face_detail[old]
    f.material_index = face_materials[old]
    f.smooth = face_smooth[old]

bm.faces.layers.int.remove(source_layer)

# Every independent piece must be closed, including concealed backs.
open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
if open_edges:
    bm.free()
    raise RuntimeError("Unexpected non-manifold edges: %d" % open_edges)

bm.to_mesh(mesh)
bm.free()
mesh.update(calc_edges=True)

# Two non-UV corner attributes encode distances within each planar face.
# Their values are in metres, so worn edges retain consistent physical scale.
mesh.attributes.new("plate_offset", 'FLOAT_VECTOR', 'CORNER')
mesh.attributes.new("plate_half", 'FLOAT_VECTOR', 'CORNER')
offset_attr = mesh.attributes["plate_offset"]
half_attr = mesh.attributes["plate_half"]

for poly in mesh.polygons:
    loop_ids = list(poly.loop_indices)
    coords = [mesh.vertices[mesh.loops[i].vertex_index].co.copy()
              for i in loop_ids]
    normal = poly.normal.copy()

    # Select stable, in-plane axes using the longest edge.
    best = V((1.0, 0.0, 0.0))
    best_len = -1.0
    for i in range(len(coords)):
        e = coords[(i + 1) % len(coords)] - coords[i]
        if e.length_squared > best_len:
            best_len = e.length_squared
            best = e

    if best.length_squared < 1.0e-16:
        best = V((1.0, 0.0, 0.0))

    u = best.normalized()
    v = normal.cross(u)
    if v.length_squared < 1.0e-16:
        v = u.orthogonal()
    v.normalize()

    origin = coords[0]
    projected = [((p - origin).dot(u), (p - origin).dot(v)) for p in coords]
    umin = min(p[0] for p in projected)
    umax = max(p[0] for p in projected)
    vmin = min(p[1] for p in projected)
    vmax = max(p[1] for p in projected)
    cu = (umin + umax) * 0.5
    cv = (vmin + vmax) * 0.5
    hu = max(0.0001, (umax - umin) * 0.5)
    hv = max(0.0001, (vmax - vmin) * 0.5)

    for li, (a, b) in zip(loop_ids, projected):
        offset_attr.data[li].vector = (a - cu, b - cv, 0.0)
        half_attr.data[li].vector = (hu, hv, 0.0)

mesh.update()
mesh.calc_loop_triangles()
actual_triangles = len(mesh.loop_triangles)

if actual_triangles > LIMIT:
    raise RuntimeError("Triangle limit exceeded: %d" % actual_triangles)

obj = bpy.data.objects.new("HeronHold", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = actual_triangles
obj["texture_resolution"] = 2048
obj["texture_set"] = "HeronHold"
obj["walking_surface_z"] = FLOOR_Z

bpy.context.view_layer.update()

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((-2.2, -14.6, -1.7), (2.2, -6.8, -0.5), 1),    # hold
    ((-2, -6.3, -1.7), (2, -2.2, -0.5), 1),    # engine room, whose walls are part of this model
    ((-1.9, -9.1, -0.15), (-1.25, -8.25, 1.9), 1),    # over the chute's opening
    ((-1.9, -9.1, -1.9), (-1.25, -8.25, -0.3), 1),    # under it
]
