import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(341906)

# NorthboundHouse
# Coordinates are in the ship's reference frame, in metres.
# No deck infill, glazing, door leaves across passages, or wiper blades
# across the sight lines. The adjoining ship sections supply the floors.

NAME = "NorthboundHouse"
LIMIT = 30000
PI = math.pi
TAU = math.tau

# ---------------------------------------------------------------------------
# Materials. All weathering uses the common ship-space coordinate system.
# The two corner attributes provide distances from actual plate boundaries.
# ---------------------------------------------------------------------------

materials = []
material_index = {}


def make_material(name, paint, metal, rough, kind="paint", seed=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*paint, 1.0)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    def node(typ):
        return nodes.new(typ)

    def connect(value, target):
        if isinstance(value, (float, int, tuple, list)):
            target.default_value = value
        else:
            links.new(value, target)

    def mathnode(operation, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp
        connect(a, n.inputs[0])
        if b is not None:
            connect(b, n.inputs[1])
        return n.outputs[0]

    def add(a, b):
        return mathnode("ADD", a, b)

    def sub(a, b):
        return mathnode("SUBTRACT", a, b)

    def mul(a, b):
        return mathnode("MULTIPLY", a, b)

    def minimum(a, b):
        return mathnode("MINIMUM", a, b)

    def maximum(a, b):
        return mathnode("MAXIMUM", a, b)

    def absolute(a):
        return mathnode("ABSOLUTE", a)

    def saturate(a):
        return mathnode("MULTIPLY", a, 1.0, True)

    def ramp(a, lo, hi):
        return saturate(mul(sub(a, lo), 1.0 / (hi - lo)))

    def invert(a):
        return sub(1.0, a)

    def mix(a, b, fac):
        n = node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        connect(fac, n.inputs[0])
        connect((*a, 1.0) if isinstance(a, tuple) and len(a) == 3 else a,
                n.inputs[1])
        connect((*b, 1.0) if isinstance(b, tuple) and len(b) == 3 else b,
                n.inputs[2])
        return n.outputs[0]

    def vector_scale(vec, scale):
        n = node("ShaderNodeVectorMath")
        n.operation = "MULTIPLY"
        connect(vec, n.inputs[0])
        n.inputs[1].default_value = scale
        return n.outputs[0]

    def separate(vec):
        n = node("ShaderNodeSeparateXYZ")
        connect(vec, n.inputs[0])
        return tuple(n.outputs[i] for i in range(3))

    tc = node("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    offset = node("ShaderNodeVectorMath")
    offset.operation = "ADD"
    connect(obj, offset.inputs[0])
    offset.inputs[1].default_value = (
        13.171 + seed * 2.427,
        -7.623 + seed * 5.371,
        31.911 + seed * 0.613,
    )
    pos = offset.outputs[0]
    x, y, z = separate(obj)

    def noise(scale, detail=3.0, vec=None, distortion=0.0):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        connect(pos if vec is None else vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.66
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    broad = noise(0.62, 4.0, distortion=0.23)
    coats = noise(4.7, 5.0, distortion=0.13)
    grain = noise(68.0, 3.0)
    fine = noise(315.0, 2.0)
    micro = noise(690.0, 1.7)

    att = node("ShaderNodeAttribute")
    att.attribute_name = "plate_distance"
    left, right, drop = separate(att.outputs["Vector"])
    att2 = node("ShaderNodeAttribute")
    att2.attribute_name = "plate_section"
    height, width, plate = separate(att2.outputs["Vector"])

    side_distance = minimum(left, right)
    bottom = maximum(0.0, sub(height, drop))
    rim_distance = minimum(side_distance, minimum(drop, bottom))
    edge = mul(plate, invert(ramp(rim_distance, 0.002, 0.024)))
    toe = mul(plate, invert(ramp(bottom, 0.008, 0.15)))
    seam = mul(plate, invert(ramp(absolute(sub(rim_distance, 0.006)),
                                    0.0009, 0.0048)))

    low = invert(ramp(z, 0.03, 1.23))
    salt_band = mul(invert(ramp(z, 0.15, 0.84)), ramp(z, -0.02, 0.16))

    if kind in {"paint", "plate", "deck", "buff", "darkpaint"}:
        p0 = tuple(c * 0.78 for c in paint)
        p1 = tuple(min(0.95, c * 1.105 + 0.009) for c in paint)
        col = mix(p0, p1, saturate(add(mul(broad, 0.83),
                                       mul(coats, 0.27))))

        # Soft old roller repairs. Their boundaries are irregular and large.
        roller_vec = vector_scale(pos, (1.06, 1.21, 1.55))
        roller = noise(1.11, 2.8, roller_vec, 0.19)
        patches = ramp(add(roller, mul(sub(grain, 0.5), 0.09)), 0.603, 0.66)
        patch_col = tuple(min(0.94, c * 0.93 + 0.026) for c in paint)
        col = mix(col, patch_col, mul(patches, 0.78))

        # Gravity-aligned oxidation. Runs thin out as they descend from
        # the upper seams and fittings of each actual piece of plate.
        long_vec = vector_scale(pos, (19.0, 19.0, 0.96))
        thin_vec = vector_scale(pos, (57.0, 57.0, 2.4))
        runs = noise(1.0, 3.2, long_vec, 0.18)
        threads = noise(1.0, 2.7, thin_vec, 0.09)
        broken = noise(8.3, 4.0, distortion=0.38)

        source = mul(plate, invert(ramp(drop, 0.04, 0.75)))
        corner_source = mul(plate, invert(ramp(side_distance, 0.01, 0.145)))
        source = maximum(source, mul(corner_source, 0.7))
        source = maximum(source, mul(toe, 0.62))

        # Secondary runs below window beds, grab rail brackets and scuppers.
        if kind == "plate":
            for level, length, strength in (
                (1.50, 0.60, 0.75),
                (1.105, 0.41, 0.53),
                (0.85, 0.37, 0.52),
                (2.96, 0.48, 0.69),
                (3.81, 0.39, 0.60),
                (4.02, 0.33, 0.55),
                (5.37, 0.40, 0.49),
            ):
                dz = sub(level, z)
                band = mul(ramp(dz, -0.005, 0.012),
                           invert(ramp(dz, 0.024, length)))
                source = maximum(source, mul(band, strength))

        run_field = add(mul(runs, 0.69), mul(threads, 0.31))
        cut = add(0.557, mul(invert(source), 0.17))
        trail = mul(source, ramp(sub(run_field, cut), -0.025, 0.064))
        trail = mul(trail, ramp(broad, 0.30, 0.57))

        corrosion = maximum(edge, mul(toe, 0.64))
        corrosion = maximum(corrosion, mul(seam, 0.94))
        corrosion = maximum(corrosion, mul(low, 0.19))
        crag = add(mul(broken, 0.57),
                   add(mul(grain, 0.31), mul(fine, 0.12)))
        flake = ramp(add(crag, mul(corrosion, 0.29)), 0.698, 0.79)
        flake = mul(flake, maximum(corrosion, mul(trail, 0.47)))
        oxide = maximum(mul(trail, 0.75), flake)

        grime = mul(maximum(toe, mul(low, 0.52)),
                    ramp(add(mul(coats, 0.7), mul(broad, 0.3)), 0.30, 0.67))
        grime = maximum(grime, mul(edge, 0.26))
        dirt_col = tuple(c * 0.42 + 0.012 for c in paint)
        col = mix(col, dirt_col, mul(grime, 0.67))
        rust_col = mix((0.068, 0.021, 0.008),
                       (0.31, 0.092, 0.024), coats)
        col = mix(col, (0.22, 0.105, 0.052), mul(trail, 0.48))
        col = mix(col, rust_col, saturate(mul(oxide, 0.93)))

        primer = mul(flake, ramp(grain, 0.52, 0.70))
        col = mix(col, (0.12, 0.071, 0.046), primer)
        chip = mul(primer, ramp(fine, 0.55, 0.70))
        col = mix(col, (0.135, 0.151, 0.153), chip)

        salt = mul(maximum(mul(salt_band, 0.73), mul(toe, 0.49)),
                   ramp(add(mul(grain, 0.55), mul(coats, 0.45)), 0.53, 0.70))
        col = mix(col, (0.67, 0.69, 0.63), mul(salt, 0.47))

        metallic = maximum(metal, mul(chip, 0.83))
        roughness = saturate(add(rough,
            add(mul(sub(grain, 0.50), 0.19),
                add(mul(oxide, 0.15), mul(grime, 0.09)))))

        # Shallow oil-canning, weld crowns and the pitted layers of paint.
        across = mathnode("DIVIDE", left, maximum(width, 0.001))
        down = mathnode("DIVIDE", drop, maximum(height, 0.001))
        hollow = mul(mathnode("SINE", mul(across, PI)),
                     mathnode("SINE", mul(down, PI)))
        hollow = mul(hollow, mul(plate, ramp(width, 0.22, 0.68)))
        weld = mul(seam, add(0.67, mul(grain, 0.33)))
        surface = add(mul(grain, 0.105), mul(fine, 0.043))
        surface = add(surface, mul(micro, 0.018))
        surface = add(surface, mul(weld, 0.47))
        surface = sub(surface, mul(hollow, 0.83))
        surface = sub(surface, mul(flake, 0.20))
        surface = add(surface, mul(oxide, mul(fine, 0.12)))

        if kind == "deck":
            grit = noise(185.0, 2.8)
            surface = add(surface, mul(grit, 0.28))
            polished = mul(ramp(coats, 0.46, 0.67), ramp(grain, 0.42, 0.65))
            col = mix(col, (0.145, 0.162, 0.158), mul(polished, 0.37))
            roughness = sub(roughness, mul(polished, 0.17))

        bump_distance = 0.0032
        bump_strength = 0.47

    elif kind in {"metal", "rub", "galv"}:
        streak_vec = vector_scale(pos, (4.2, 4.2, 0.53))
        streak = noise(27.0, 2.4, streak_vec)
        tint = add(mul(coats, 0.49), mul(grain, 0.51))
        col = mix(tuple(c * 0.61 for c in paint),
                  tuple(min(c * 1.26, 0.93) for c in paint), tint)
        oxidation = mul(ramp(broad, 0.48, 0.70),
                        ramp(add(grain, mul(coats, 0.29)), 0.72, 0.90))
        oxidation = mul(oxidation, 0.15 if kind == "rub" else 0.63)
        col = mix(col, (0.115, 0.055, 0.027), oxidation)
        metallic = sub(metal, mul(oxidation, 0.54))
        roughness = saturate(add(rough,
            add(mul(sub(streak, 0.5), 0.22), mul(oxidation, 0.31))))
        surface = add(mul(fine, 0.48), mul(streak, 0.31))
        surface = add(surface, mul(micro, 0.22))
        bump_distance = 0.00028
        bump_strength = 0.31

    elif kind == "lens":
        col = mix(tuple(c * 0.69 for c in paint),
                  tuple(c * 1.17 for c in paint), coats)
        frost = ramp(add(mul(grain, 0.65), mul(broad, 0.35)), 0.48, 0.69)
        col = mix(col, (0.43, 0.49, 0.46), mul(frost, 0.28))
        metallic = metal
        roughness = add(rough, mul(frost, 0.18))
        surface = add(mul(fine, 0.66), mul(grain, 0.20))
        bump_distance = 0.00014
        bump_strength = 0.23

    else:
        col = mix(tuple(c * 0.68 for c in paint),
                  tuple(c * 1.24 for c in paint), grain)
        metallic = metal
        roughness = add(rough, mul(sub(coats, 0.5), 0.15))
        surface = add(mul(fine, 0.56), mul(grain, 0.23))
        bump_distance = 0.00037
        bump_strength = 0.37

    bsdf = node("ShaderNodeBsdfPrincipled")
    out = node("ShaderNodeOutputMaterial")
    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_distance
    connect(surface, bump.inputs["Height"])
    connect(col, bsdf.inputs["Base Color"])
    connect(metallic, bsdf.inputs["Metallic"])
    connect(roughness, bsdf.inputs["Roughness"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Keep the output end of the graph easy to inspect.
    bsdf.location = (520, 100)
    bump.location = (280, -210)
    out.location = (850, 100)

    index = len(materials)
    materials.append(mat)
    material_index[name] = index
    return index


WHITE = make_material("Chalked marine white | shell",
                      (0.665, 0.682, 0.644), 0.015, 0.54, "plate", 1)
TRIM = make_material("Old ivory enamel | extrusions",
                     (0.605, 0.624, 0.584), 0.024, 0.48, "paint", 2)
RED = make_material("Red enamel | roof edge and bridge deck band",
                    (0.212, 0.019, 0.015), 0.02, 0.48, "paint", 14)
REPAIR = make_material("Cool replacement paint",
                       (0.576, 0.616, 0.606), 0.018, 0.51, "paint", 3)
DECK = make_material("Wet grey abrasive deck coating",
                     (0.119, 0.151, 0.155), 0.12, 0.57, "deck", 4)
DARK = make_material("Graphite equipment enamel",
                     (0.043, 0.058, 0.059), 0.19, 0.42, "darkpaint", 5)
BUFF = make_material("Faded orange buff primer coat",
                     (0.46, 0.176, 0.041), 0.09, 0.53, "buff", 6)
STEEL = make_material("Weathered galvanized steel",
                      (0.241, 0.277, 0.276), 0.79, 0.39, "galv", 7)
POLISH = make_material("Hand and boot polished stainless",
                       (0.377, 0.416, 0.413), 0.91, 0.245, "rub", 8)
BOLT = make_material("Oxidized fastener steel",
                     (0.171, 0.187, 0.179), 0.76, 0.44, "metal", 9)
RUBBER = make_material("Tar black window gasket",
                       (0.014, 0.019, 0.019), 0.0, 0.68, "rubber", 10)
INSIDE = make_material("Deep vent and joint shadow",
                       (0.012, 0.017, 0.017), 0.04, 0.77, "rubber", 11)
LENS = make_material("Opaque salt frosted lamp lenses",
                     (0.326, 0.386, 0.359), 0.16, 0.33, "lens", 12)
CABLE = make_material("Aged neoprene cable jacket",
                      (0.029, 0.034, 0.032), 0.0, 0.59, "rubber", 13)

# ---------------------------------------------------------------------------
# Closed component construction.
# Each component is oriented by signed volume before assembly. No Boolean
# operations, surface-only sheets or unapplied bevel modifiers are required.
# ---------------------------------------------------------------------------

parts = []
priority = 0
serial = 0


def emit(vertices, faces, material, detail=0.5, smooth=False,
         sheet=0.0, rank=None):
    global serial

    verts = [Vector(v) for v in vertices]
    ff = []
    mm = []
    ss = []
    dd = []
    pp = []

    def item(value, i):
        return value[i] if isinstance(value, (list, tuple)) else value

    for i, face in enumerate(faces):
        clean = []
        for v in face:
            if not clean or clean[-1] != v:
                clean.append(v)
        if len(clean) > 1 and clean[0] == clean[-1]:
            clean.pop()
        if len(set(clean)) < 3:
            continue
        ff.append(tuple(clean))
        mm.append(item(material, i))
        ss.append(bool(item(smooth, i)))
        dd.append(float(item(detail, i)))
        pp.append(float(item(sheet, i)))

    if not ff:
        return

    ref = verts[0]
    volume6 = 0.0
    for face in ff:
        a = verts[face[0]] - ref
        for k in range(1, len(face) - 1):
            b = verts[face[k]] - ref
            c = verts[face[k + 1]] - ref
            volume6 += a.dot(b.cross(c))
    if volume6 < 0.0:
        ff = [tuple(reversed(f)) for f in ff]

    triangles = sum(len(f) - 2 for f in ff)
    serial += 1
    parts.append((priority if rank is None else rank, serial, triangles,
                  verts, ff, mm, dd, ss, pp))


def prism(outline, mapping, d0, d1, mat, detail=0.5,
          side_mat=None, sheet=0.0, smooth_sides=False, rank=None):
    n = len(outline)
    vertices = [mapping(u, v, d) for d in (d0, d1) for u, v in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    mats = [mat, mat]
    smoothing = [False, False]
    sheets = [sheet, sheet]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
        mats.append(mat if side_mat is None else side_mat)
        smoothing.append(smooth_sides)
        sheets.append(sheet if sheet > 0.0 else 0.0)
    emit(vertices, faces, mats, detail, smoothing, sheets, rank)


def world_xy(x, y, z):
    return (x, y, z)


def side_frame(x, sign):
    return lambda u, z, d: (x + sign * d, u, z)


def end_frame(y, sign):
    return lambda u, z, d: (u, y + sign * d, z)


def rectangle(cx, cy, w, h, r=0.0, segments=1):
    a, b = w * 0.5, h * 0.5
    r = min(r, a * 0.98, b * 0.98)
    if r < 0.00001:
        return [(cx - a, cy - b), (cx + a, cy - b),
                (cx + a, cy + b), (cx - a, cy + b)]
    points = []
    for ox, oy, start in (
        (a - r, -b + r, -PI / 2),
        (a - r, b - r, 0.0),
        (-a + r, b - r, PI / 2),
        (-a + r, -b + r, PI),
    ):
        for j in range(segments + 1):
            t = start + j * PI / (2 * segments)
            points.append((cx + ox + r * math.cos(t),
                           cy + oy + r * math.sin(t)))
    return points


def boxf(F, u, z, d, w, h, t, mat=WHITE, detail=0.5,
         radius=0.0, segments=1, sheet=0.0, rank=None,
         side_mat=None):
    prism(rectangle(u, z, w, h, radius, segments), F, d - t * 0.5,
          d + t * 0.5, mat, detail, side_mat, sheet,
          radius > 0.0 and segments > 1, rank)


def box(center, size, mat=WHITE, detail=0.5, radius=0.0,
        segments=1, sheet=0.0, rank=None, side_mat=None):
    x, y, z = center
    w, l, h = size
    prism(rectangle(x, y, w, l, radius, segments), world_xy,
          z - h * 0.5, z + h * 0.5, mat, detail, side_mat, sheet,
          radius > 0.0 and segments > 1, rank)


def beam(a, b, width, depth, mat=STEEL, detail=0.5,
         up=(0, 0, 1), radius=0.0, rank=None):
    a, b = Vector(a), Vector(b)
    axis = b - a
    if axis.length < 0.00001:
        return
    axis.normalize()
    normal = Vector(up)
    if abs(normal.normalized().dot(axis)) > 0.97:
        normal = Vector((0, 1, 0))
    transverse = axis.cross(normal).normalized()
    normal = transverse.cross(axis).normalized()

    def mapping(u, v, d):
        return a + transverse * u + normal * v + axis * d

    prism(rectangle(0, 0, width, depth, radius), mapping,
          0.0, (b - a).length, mat, detail, rank=rank)


def section(F, u0, u1, profile, mat=WHITE, detail=0.5,
            sheet=0.0, rank=None):
    def mapping(d, z, u):
        return F(u, z, d)
    prism(profile, mapping, u0, u1, mat, detail, sheet=sheet, rank=rank)


def pipe(points, radius, mat=STEEL, detail=0.5, n=8,
         smooth=True, rank=None):
    pts = [Vector(p) for p in points]
    clean = [pts[0]]
    for p in pts[1:]:
        if (p - clean[-1]).length > 0.00001:
            clean.append(p)
    pts = clean
    if len(pts) < 2:
        return

    tangents = [(pts[i + 1] - pts[i]).normalized()
                for i in range(len(pts) - 1)]
    axis = tangents[0]
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.91 else Vector((1, 0, 0))
    e1 = axis.cross(ref).normalized()
    vertices = []
    previous = axis

    for i, p in enumerate(pts):
        if i == 0:
            normal = tangents[0]
        elif i == len(pts) - 1:
            normal = tangents[-1]
        else:
            normal = tangents[i - 1] + tangents[i]
            if normal.length < 0.0001:
                normal = tangents[i]
            normal.normalize()
        e1 = previous.rotation_difference(normal) @ e1
        e1 = (e1 - normal * e1.dot(normal)).normalized()
        e2 = normal.cross(e1).normalized()
        previous = normal

        for j in range(n):
            t = TAU * j / n
            off = e1 * math.cos(t) + e2 * math.sin(t)
            if 0 < i < len(pts) - 1:
                incoming = tangents[i - 1]
                bend = incoming - normal * incoming.dot(normal)
                if bend.length > 0.000001:
                    bend.normalize()
                    f = 1.0 / max(0.58, incoming.dot(normal))
                    off += bend * off.dot(bend) * (f - 1.0)
            vertices.append(p + off * radius)

    faces = [tuple(reversed(range(n)))]
    sm = [False]
    for i in range(len(pts) - 1):
        for j in range(n):
            k = (j + 1) % n
            a = i * n + j
            b = i * n + k
            faces.append((a, b, b + n, a + n))
            sm.append(smooth)
    faces.append(tuple(range((len(pts) - 1) * n, len(pts) * n)))
    sm.append(False)
    emit(vertices, faces, mat, detail, sm, 0.0, rank)


def rod(a, b, radius, mat=STEEL, detail=0.5, n=8,
        smooth=True, rank=None):
    pipe([a, b], radius, mat, detail, n, smooth, rank)


def local_pipe(F, points, radius, mat=STEEL, detail=0.5,
               n=8, rank=None):
    pipe([F(*p) for p in points], radius, mat, detail, n, True, rank)


def lathe(origin, axis, profile, mat, detail=0.5, n=16,
          rank=None, smooth=True):
    origin = Vector(origin)
    axis = Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.92 else Vector((1, 0, 0))
    a = axis.cross(ref).normalized()
    b = axis.cross(a).normalized()
    vertices = []
    for h, radius in profile:
        for j in range(n):
            t = TAU * j / n
            vertices.append(origin + axis * h +
                            (a * math.cos(t) + b * math.sin(t)) * radius)
    faces = [tuple(reversed(range(n)))]
    sm = [False]
    for k in range(len(profile) - 1):
        for j in range(n):
            r = (j + 1) % n
            faces.append((k * n + j, k * n + r,
                          (k + 1) * n + r, (k + 1) * n + j))
            sm.append(smooth)
    faces.append(tuple(range((len(profile) - 1) * n, len(profile) * n)))
    sm.append(False)
    emit(vertices, faces, mat, detail, sm, 0.0, rank)


# A rectangular or circular aperture with a stepped continuous section.
# The innermost rectangle is square-cornered at the original clear opening.
def rim(F, u, z, w, h, profile, detail=0.5, circle=0,
        rounded=False, rank=None):
    vertices = []
    loops = []
    for offset, depth, material in profile:
        if circle:
            coords = [(u + (w * 0.5 + offset) * math.cos(TAU * j / circle),
                       z + (h * 0.5 + offset) * math.sin(TAU * j / circle))
                      for j in range(circle)]
        elif rounded:
            a = w * 0.5 + offset
            b = h * 0.5 + offset
            r = max(0, min(offset * 0.78, 0.048))
            coords = []
            for sx, sy, theta in ((1, -1, -PI / 2), (1, 1, 0),
                                  (-1, 1, PI / 2), (-1, -1, PI)):
                for j in range(3):
                    t = theta + j * PI / 4
                    coords.append((u + sx * (a - r) + r * math.cos(t),
                                   z + sy * (b - r) + r * math.sin(t)))
        else:
            coords = rectangle(u, z, w + offset * 2, h + offset * 2)

        loop = []
        prev = None
        for x, y in coords:
            pt = Vector(F(x, y, depth))
            if prev is not None and (pt - prev).length < 0.0000001:
                loop.append(loop[-1])
            else:
                loop.append(len(vertices))
                vertices.append(pt)
            prev = pt
        loops.append(loop)

    faces, mats, sm = [], [], []
    for i, loop in enumerate(loops):
        nxt = loops[(i + 1) % len(loops)]
        for j in range(len(loop)):
            k = (j + 1) % len(loop)
            faces.append((loop[j], loop[k], nxt[k], nxt[j]))
            mats.append(profile[i][2])
            sm.append(bool(circle) and
                      abs(profile[i][0] - profile[(i + 1) % len(profile)][0])
                      < 0.00001)
    emit(vertices, faces, mats, detail, sm, 0.0, rank)


def fastener(F, u, z, d, radius=0.012, depth=0.012,
             detail=1.0, rank=30, mat=BOLT, washer=False):
    # Ranking distributes the optional small fasteners over the whole ship
    # instead of spending the residual budget on a single window.
    order = rank + random.random() * 0.65
    if washer:
        rod(F(u, z, d - 0.002), F(u, z, d + 0.0035),
            radius * 1.38, STEEL, detail, 8, True, order - 0.01)
    rod(F(u, z, d - 0.001), F(u, z, d + depth),
        radius, mat, detail, 6, False, order)


def wall_panel(F, spans, z0, z1, rear, front,
               mat=WHITE, detail=1.0):
    # The shell is continuous through the stations. Each internal aperture
    # is a genuine through-hole with both reveals and a complete back.
    vertices = []
    lookup = {}
    faces, mats, maps = [], [], []

    def vertex(u, z, d):
        key = (round(u, 8), round(z, 8), round(d, 8))
        if key not in lookup:
            lookup[key] = len(vertices)
            vertices.append(F(u, z, d))
        return lookup[key]

    def face(coords, material=mat, plate=1.0):
        faces.append(tuple(vertex(*p) for p in coords))
        mats.append(material)
        maps.append(plate)

    for index, span in enumerate(spans):
        a, b, opening = span
        if opening is None:
            outline = [(a, z0), (b, z0), (b, z1), (a, z1)]
            face([(u, z, front) for u, z in outline])
            face([(u, z, rear) for u, z in reversed(outline)])
        else:
            cx, cz, ow, oh, count = opening
            if count:
                # Use four fans from the rectangle corners to a circular
                # reveal. The outer boundary has exactly four straight edges.
                n = count
                inner = [
                    (cx + ow * 0.5 * math.cos(-3 * PI / 4 + TAU * j / n),
                     cz + oh * 0.5 * math.sin(-3 * PI / 4 + TAU * j / n))
                    for j in range(n)]
                outer = [(a, z0), (b, z0), (b, z1), (a, z1)]
                q = n // 4
                for d, reverse in ((front, False), (rear, True)):
                    for side in range(4):
                        i0 = side * q
                        i1 = (side + 1) * q
                        poly = [outer[side], outer[(side + 1) % 4]]
                        poly += [inner[k % n] for k in range(i1, i0 - 1, -1)]
                        if reverse:
                            poly.reverse()
                        face([(x, y, d) for x, y in poly])
            else:
                inner = rectangle(cx, cz, ow, oh)
                outer = [(a, z0), (b, z0), (b, z1), (a, z1)]
                for j in range(4):
                    k = (j + 1) % 4
                    p = [outer[j], outer[k], inner[k], inner[j]]
                    face([(u, z, front) for u, z in p])
                    face([(u, z, rear) for u, z in reversed(p)])
            for j in range(len(inner)):
                k = (j + 1) % len(inner)
                u0, v0 = inner[j]
                u1, v1 = inner[k]
                face([(u0, v0, front), (u1, v1, front),
                      (u1, v1, rear), (u0, v0, rear)], TRIM, 0.0)

        face([(a, z0, rear), (b, z0, rear), (b, z0, front),
              (a, z0, front)], TRIM, 0.0)
        face([(a, z1, front), (b, z1, front), (b, z1, rear),
              (a, z1, rear)], TRIM, 0.0)
        if index == 0:
            face([(a, z0, front), (a, z1, front), (a, z1, rear),
                  (a, z0, rear)], TRIM, 0.0)
        if index == len(spans) - 1:
            face([(b, z0, rear), (b, z1, rear), (b, z1, front),
                  (b, z0, front)], TRIM, 0.0)

    # Orient using the local frame handedness. All winding above is
    # consistent in the outside-facing wall coordinate plane.
    emit(vertices, faces, mats, detail, False, maps)


SIDES = [(-3.4, -1), (2.65, 1)]
ENDS = [(-10.0, -1), (-1.3, 1)]
SIDE_WINDOWS = [-8.70, -6.30, -4.35, -2.35]
SIDE_STATIONS = [-9.947, -7.49, -5.25, -3.27, -1.353]
BRIDGE_SIDE_LEFT = [-9.92, -8.47, -7.02, -5.57, -4.12, -2.67]
BRIDGE_SIDE_RIGHT = [-8.63, -7.18, -5.73, -4.28, -2.83, -1.38]
BRIDGE_END_POSTS = [-3.34, -2.68, -2.56, -1.28, -1.16,
                    0.19, 0.31, 1.04, 1.16, 2.59]

# ---------------------------------------------------------------------------
# Main deck shell and fitted lower windows.
# ---------------------------------------------------------------------------

for x, s in SIDES:
    F = side_frame(x, s)
    spans = [(SIDE_STATIONS[i], SIDE_STATIONS[i + 1],
              (cy, 1.9, 1.058, 0.738, 0))
             for i, cy in enumerate(SIDE_WINDOWS)]
    wall_panel(F, spans, 0.0, 3.0, -0.06, 0.06)

    # Continuous tapered foot bar with a rolled top arris.
    section(F, -10.075, -1.225,
            [(-0.09, 0.005), (0.09, 0.005), (0.09, 0.207),
             (0.081, 0.224), (0.061, 0.235), (-0.09, 0.235)],
            TRIM, 1.0, 0.8)

    for cy in SIDE_WINDOWS:
        rim(F, cy, 1.90, 0.96, 0.64, [
            (0.000, -0.086, RUBBER),
            (0.000, 0.086, RUBBER),
            (0.010, 0.090, RUBBER),
            (0.019, 0.086, RUBBER),
            (0.023, 0.078, TRIM),
            (0.069, 0.081, TRIM),
            (0.080, 0.071, TRIM),
            (0.080, 0.053, TRIM),
            (0.045, 0.051, TRIM),
            (0.045, -0.067, TRIM),
            (0.057, -0.076, TRIM),
            (0.057, -0.082, TRIM),
            (0.018, -0.082, RUBBER),
        ], 1.0, rounded=True)

        # Turned-down rain eyebrow. The drip edge stops above the opening.
        section(F, cy - 0.60, cy + 0.60,
                [(0.042, 2.327), (0.196, 2.337), (0.210, 2.324),
                 (0.210, 2.285), (0.193, 2.285), (0.189, 2.307),
                 (0.042, 2.303)], TRIM, 1.0)

        for du in (-0.522, 0.522):
            for dz in (-0.258, 0.0, 0.258):
                fastener(F, cy + du, 1.9 + dz, 0.080,
                         0.0115, 0.010, 1.0, 23 if dz else 34)
        for dz in (-0.362, 0.362):
            for du in (-0.34, 0.0, 0.34):
                fastener(F, cy + du, 1.9 + dz, 0.080,
                         0.0115, 0.010, 1.0, 25 if du else 36)

    # Vertical welded framing. The broad shell remains one skin.
    for cy in (-1.39, -3.27, -5.25, -7.49, -9.86):
        boxf(F, cy, 1.57, 0.070, 0.08, 2.76, 0.06,
             TRIM, 1.0, 0.008)

    # The seam where the bridge wing is welded into the main shell.
    section(F, -10.075, -1.225,
            [(-0.12, 2.85), (0.088, 2.85), (0.12, 2.877),
             (0.12, 3.021), (0.111, 3.03), (-0.12, 3.03)],
            TRIM, 0.65, 0.65)

    # Outside grab rail, with curved returns and through-bolted palms.
    local_pipe(F, [(-8.77, 0.85, 0.076), (-8.77, 0.85, 0.155),
                   (-8.75, 0.85, 0.192), (-8.71, 0.85, 0.21),
                   (-1.73, 0.85, 0.21), (-1.69, 0.85, 0.192),
                   (-1.67, 0.85, 0.155), (-1.67, 0.85, 0.070)],
               0.030, POLISH, 1.0, 10)
    for cy in (-1.84, -4.18, -6.10, -8.47):
        rod(F(cy, 0.85, 0.052), F(cy, 0.85, 0.211), 0.024,
            STEEL, 1.0, 8)
        boxf(F, cy, 0.85, 0.068, 0.102, 0.132, 0.024,
             TRIM, 1.0, 0.016)
        for dz in (-0.041, 0.041):
            fastener(F, cy, 0.85 + dz, 0.081, 0.011, 0.012,
                     1.0, 20, BOLT)

    # Louvered air intakes, with a deep dark closed plenum behind the blades.
    for cy in (-3.36, -7.47):
        boxf(F, cy, 1.59, 0.098, 0.74, 0.56, 0.104,
             TRIM, 1.0, 0.035, 2)
        boxf(F, cy, 1.59, 0.151, 0.652, 0.474, 0.018,
             INSIDE, 1.0, 0.013)
        for j in range(6):
            h = 1.389 + j * 0.075
            section(F, cy - 0.318, cy + 0.318,
                    [(0.153, h + 0.038), (0.173, h - 0.009),
                     (0.172, h - 0.023), (0.163, h - 0.022),
                     (0.148, h + 0.031)],
                    REPAIR if j in (1, 4) else TRIM, 1.0)
        for off in (-0.343, 0.343):
            boxf(F, cy + off, 1.59, 0.154, 0.033, 0.505,
                 0.037, TRIM, 1.0)
            for dh in (-0.207, 0.207):
                fastener(F, cy + off, 1.59 + dh, 0.172, 0.0105,
                         0.010, 1.0, 19)
        boxf(F, cy, 1.856, 0.141, 0.754, 0.037,
             0.075, TRIM, 1.0, 0.008)

    # Scupper pipes with swaged discharge elbows, sockets and wall saddles.
    for cy in (-1.43 if s == 1 else -1.42,
               -9.81 if s == 1 else -9.80):
        outlet = -1.53 if cy > -5 else -9.91
        local_pipe(F, [(cy, 2.905, 0.092), (cy, 2.80, 0.11),
                       (cy, 0.395, 0.11), (cy - 0.018, 0.337, 0.11),
                       (outlet - 0.008, 0.254, 0.11),
                       (outlet - 0.078, 0.202, 0.11)],
                   0.049, TRIM, 1.0, 10)
        for h in (0.50, 1.29, 2.56):
            boxf(F, cy, h, 0.085, 0.151, 0.048, 0.056, STEEL, 1.0)
            rod(F(cy, h - 0.022, 0.11), F(cy, h + 0.022, 0.11),
                0.057, STEEL, 1.0, 10)
            for du in (-0.065, 0.065):
                fastener(F, cy + du, h, 0.112, 0.009, 0.009,
                         1.0, 31)
        rod(F(cy, 2.69, 0.11), F(cy, 2.81, 0.11),
            0.056, REPAIR, 1.0, 10)
        end = Vector(F(outlet - 0.078, 0.202, 0.11))
        tangent = (end - Vector(F(outlet - 0.008, 0.254, 0.11))).normalized()
        rod(end - tangent * 0.023, end + tangent * 0.004,
            0.054, STEEL, 1.0, 10)
        rod(end + tangent * 0.003, end + tangent * 0.006,
            0.041, INSIDE, 1.0, 10)

    # Main conduit beneath the wing, tucked into the top of the wall.
    local_pipe(F, [(-9.79, 2.69, 0.079), (-9.61, 2.73, 0.084),
                   (-7.61, 2.73, 0.084), (-7.47, 2.68, 0.084),
                   (-5.30, 2.68, 0.084), (-5.18, 2.72, 0.084),
                   (-1.63, 2.72, 0.084), (-1.44, 2.76, 0.081)],
               0.016, CABLE, 0.65, 7)
    for cy in (-9.30, -8.17, -7.00, -5.86, -4.72, -3.58, -2.44):
        h = 2.68 if -7.47 <= cy <= -5.3 else (2.73 if cy < -7.61 else 2.72)
        boxf(F, cy, h, 0.080, 0.038, 0.068, 0.056,
             STEEL, 0.65, 0.007, rank=14)

# Rounded welded corners of the main block.
for x, sx in SIDES:
    for y, sy in ENDS:
        cx, cy = x - sx * 0.060, y - sy * 0.053
        outline = [(cx - sx * 0.003, cy - sy * 0.003)]
        for j in range(8):
            ang = (PI / 2) * j / 7
            outline.append((cx + sx * 0.120 * math.cos(ang),
                            cy + sy * 0.123 * math.sin(ang)))
        prism(outline, world_xy, 0.0, 3.0, WHITE, 1.0,
              smooth_sides=True)

# End bulkheads. The doorway clear span is exactly 1.15 m between the
# jambs, with its original 60 mm threshold and 2.225 m lintel underside.
for y, s in ENDS:
    F = end_frame(y, s)
    bow = s == -1

    if bow:
        openings = [(-1.71, 1.50, 0.854, 0.734, 0),
                    (1.64, 1.50, 0.854, 0.734, 0)]
    else:
        openings = [(-1.62, 1.65, 0.674, 0.674, 24),
                    (1.54, 1.65, 0.674, 0.674, 24)]

    wall_panel(F, [(-3.342, -0.62, openings[0])],
               0.0, 3.0, -0.07, 0.07)
    wall_panel(F, [(0.62, 2.592, openings[1])],
               0.0, 3.0, -0.07, 0.07)
    boxf(F, 0, 2.65, 0, 1.25, 0.76, 0.15 if bow else 0.14,
         WHITE, 1.0, sheet=1.0)

    for cx, cz, _, _, n in openings:
        if bow:
            rim(F, cx, cz, 0.76, 0.64, [
                (0.000, -0.073, RUBBER),
                (0.000, 0.189, RUBBER),
                (0.009, 0.197, RUBBER),
                (0.020, 0.194, RUBBER),
                (0.025, 0.160, TRIM),
                (0.037, 0.153, TRIM),
                (0.074, 0.147, TRIM),
                (0.085, 0.138, TRIM),
                (0.085, 0.056, TRIM),
                (0.043, 0.054, TRIM),
                (0.043, -0.077, TRIM),
                (0.018, -0.077, RUBBER),
            ], 1.0, rounded=True)
            for du in (-0.438, 0.438):
                for dz in (-0.25, 0.0, 0.25):
                    fastener(F, cx + du, cz + dz, 0.149,
                             0.012, 0.012, 1.0, 21)
            for dz in (-0.373, 0.373):
                for du in (-0.27, 0.0, 0.27):
                    fastener(F, cx + du, cz + dz, 0.149,
                             0.012, 0.012, 1.0, 22)

            section(F, cx - 0.49, cx + 0.49,
                    [(0.058, 1.923), (0.183, 1.934),
                     (0.188, 1.895), (0.168, 1.894),
                     (0.159, 1.908), (0.058, 1.906)],
                    TRIM, 1.0)
        else:
            rim(F, cx, cz, 0.59, 0.59, [
                (0.000, -0.074, RUBBER),
                (0.000, 0.129, RUBBER),
                (0.009, 0.143, RUBBER),
                (0.018, 0.146, STEEL),
                (0.024, 0.175, TRIM),
                (0.049, 0.180, TRIM),
                (0.060, 0.169, TRIM),
                (0.070, 0.113, TRIM),
                (0.070, 0.058, TRIM),
                (0.038, 0.055, TRIM),
                (0.038, -0.075, TRIM),
                (0.015, -0.075, RUBBER),
            ], 1.0, circle=24)
            for j in range(12):
                a = TAU * (j + 0.5) / 12
                fastener(F, cx + math.cos(a) * 0.3335,
                         cz + math.sin(a) * 0.3335, 0.179,
                         0.012, 0.012, 1.0, 18)

    # Open watertight door receiving frames. The flush knuckles, wedge
    # dogs and gasket stops are on the steel sides of the clear passage.
    for side in (-1, 1):
        jx = side * 0.62
        boxf(F, jx, 1.15, 0.0, 0.09, 2.30, 0.17,
             TRIM, 1.0, 0.009)
        boxf(F, side * 0.588, 1.13, 0.078,
             0.022, 2.15, 0.026, RUBBER, 1.0)
        boxf(F, jx, 1.10, 0.0, 0.020, 0.86, 0.20,
             STEEL, 1.0, 0.007)

        if side == -1:
            for h in (0.36, 1.12, 1.94):
                boxf(F, -0.673, h, 0.077, 0.122, 0.153,
                     0.035, TRIM, 1.0, 0.013)
                rod(F(-0.643, h - 0.091, 0.096),
                    F(-0.643, h + 0.091, 0.096),
                    0.023, STEEL, 1.0, 9)
                rod(F(-0.643, h - 0.023, 0.096),
                    F(-0.643, h + 0.023, 0.096),
                    0.028, BOLT, 1.0, 9)
                for dz in (-0.050, 0.050):
                    fastener(F, -0.710, h + dz, 0.095,
                             0.0115, 0.011, 1.0, 16)
        else:
            for h in (0.29, 0.85, 1.43, 2.00):
                boxf(F, 0.665, h, 0.082, 0.126, 0.090, 0.037,
                     STEEL, 1.0, 0.012)
                rod(F(0.650, h, 0.094), F(0.650, h, 0.115),
                    0.029, BOLT, 1.0, 9)
                beam(F(0.648, h, 0.108), F(0.728, h + 0.037, 0.108),
                     0.021, 0.028, POLISH, 1.0)
                fastener(F, 0.650, h, 0.114, 0.016, 0.009,
                         1.0, 15)

    boxf(F, 0.0, 2.28, 0.0, 1.26, 0.11, 0.18, TRIM, 1.0, 0.012)
    boxf(F, 0.0, 2.237, 0.085, 1.156, 0.022, 0.018, RUBBER, 1.0)
    boxf(F, 0.0, 0.030, 0.0, 1.18, 0.060, 0.20, STEEL, 1.0, 0.009)
    boxf(F, 0.0, 0.055, 0.0, 1.125, 0.010, 0.174, POLISH, 1.0)
    for u in (-0.52, -0.27, 0.27, 0.52):
        fastener(F, u, 2.28, 0.090, 0.012, 0.009, 1.0, 22)

    # Caged rectangular working lamps above the lower windows.
    for cx, cz, _, _, _ in openings:
        h = 2.46 if bow else 2.25
        width = 0.62 if bow else 0.63
        height = 0.20 if bow else 0.15
        depth = 0.30 if bow else 0.32
        mid = 0.15 if bow else 0.13
        face_depth = 0.34 if bow else 0.31
        boxf(F, cx, h, mid, width, height, depth,
             TRIM, 1.0, 0.033, 2)
        boxf(F, cx, h - 0.015, face_depth - 0.042,
             0.535 if bow else 0.56, 0.157 if bow else 0.116,
             0.052, DARK, 1.0, 0.021)
        boxf(F, cx, h - (0.020 if bow else 0.030), face_depth - 0.012,
             0.50 if bow else 0.54, 0.14 if bow else 0.09,
             0.028, LENS, 1.0, 0.016, 2)
        for off in (-0.211, -0.071, 0.071, 0.211):
            boxf(F, cx + off, h - 0.014, face_depth + 0.004,
                 0.011, height * 0.90, 0.016, STEEL, 1.0)
        for dz in (-height * 0.39, height * 0.39):
            boxf(F, cx, h + dz - 0.01, face_depth + 0.003,
                 0.555, 0.012, 0.020, STEEL, 1.0)
        for du in (-0.278, 0.278):
            fastener(F, cx + du, h, mid + depth * 0.5,
                     0.014, 0.010, 1.0, 24)

# ---------------------------------------------------------------------------
# Bridge-side walks, gussets and railings.
# The short starboard run and the longer run are separate at the ladder gap.
# ---------------------------------------------------------------------------

WALKS = [
    (3.04, 3.39, -10.255, -1.045,
     [-10.25, -9.10, -7.95, -6.80, -5.65, -4.50, -3.35, -2.20, -1.04]),
    (-3.79, -4.14, -10.255, -3.245,
     [-10.25, -9.09, -7.92, -6.75, -5.58, -4.42, -3.25]),
    (-3.79, -4.14, -2.52, -1.04,
     [-2.52, -1.78, -1.04]),
]

for cx, railx, y0, y1, stations in WALKS:
    s = 1 if cx > 0 else -1
    length = y1 - y0
    mid = (y0 + y1) * 0.5
    box((cx, mid, 3.07), (0.77, length, 0.09),
        DECK, 1.0, 0.016, 2, 1.0, side_mat=TRIM)
    box((cx + s * 0.369, mid, 3.062), (0.032, length - 0.012, 0.096),
        TRIM, 1.0, 0.006, sheet=0.6)
    rod((railx, y0, 4.00), (railx, y1, 4.00),
        0.025, POLISH, 1.0, 10)
    rod((railx, y0, 3.56), (railx, y1, 3.56),
        0.015, STEEL, 1.0, 8)

    for i, cy in enumerate(stations):
        rod((railx, cy, 3.112), (railx, cy, 4.00),
            0.025, TRIM, 1.0, 8)
        rod((railx, cy, 3.108), (railx, cy, 3.145),
            0.044, STEEL, 1.0, 8)
        if i in (0, len(stations) - 1):
            direction = 1 if i == 0 else -1
            beam((railx, cy, 3.43),
                 (railx, cy + direction * 0.205, 3.119),
                 0.026, 0.027, TRIM, 1.0, rank=12)

# Triangular web brackets and their upper flats.
for cx, s in ((3.04, 1), (-3.79, -1)):
    inner = cx - s * 0.32
    outer = cx + s * 0.32
    for cy in (-1.72, -3.29, -4.86, -6.43, -8.00, -9.57):
        F = end_frame(cy, 1)
        outline = [(inner, 3.024), (outer, 3.024),
                   (outer, 2.985), (inner + s * 0.051, 2.486),
                   (inner, 2.48)]
        prism(outline, F, -0.025, 0.025, TRIM, 0.65, sheet=0.55)
        box((cx, cy, 3.011), (0.64, 0.09, 0.034),
            TRIM, 0.65)
        beam((inner + s * 0.043, cy, 2.487),
             (outer, cy, 2.994), 0.083, 0.031, TRIM, 0.65)

for y, s in ENDS:
    box((-0.38, y + s * 0.12, 3.07), (6.45, 0.15, 0.15),
        TRIM, 0.85, 0.018, 2, 0.6)

# ---------------------------------------------------------------------------
# Upper bridge. All glazing apertures retain the original frame inner limits.
# ---------------------------------------------------------------------------

for x, s in SIDES:
    F = side_frame(x, s)

    section(F, -10.075, -1.225, [
        (-0.11, 3.065), (0.11, 3.065), (0.11, 3.254),
        (0.101, 3.279), (0.086, 3.295), (-0.11, 3.295)
    ], TRIM, 1.0, 0.75)
    boxf(F, -5.65, 3.56, 0.0, 8.85, 0.67, 0.18,
         WHITE, 1.0, sheet=1.0)
    section(F, -10.075, -1.225, [
        (-0.09, 3.872), (0.083, 3.872), (0.086, 3.941),
        (0.095, 3.951), (0.095, 4.009), (0.080, 4.020),
        (-0.095, 4.020)
    ], TRIM, 1.0, 0.7)

    # Upper plate, concave underside of the gutter and outer covering plate.
    section(F, -10.075, -1.225, [
        (-0.095, 5.358), (0.084, 5.358), (0.095, 5.375),
        (0.095, 5.667), (0.080, 5.685), (0.070, 5.906),
        (-0.079, 5.906), (-0.095, 5.672)
    ], WHITE, 0.50, 0.85)

    pairs = list(zip(BRIDGE_SIDE_LEFT, BRIDGE_SIDE_RIGHT))
    clear = [(a + 0.025, b - 0.025) for a, b in pairs]

    # Pair the narrow frame bars around the structural mullions.
    previous = -10.018
    for i, (a, b) in enumerate(clear):
        left_end = a - 0.019
        if left_end > previous:
            boxf(F, (previous + left_end) * 0.5, 4.69, 0.0,
                 left_end - previous, 1.337, 0.137,
                 WHITE, 0.85, sheet=0.6)
        previous = b + 0.019
        center = (a + b) * 0.5
        width = b - a

        rim(F, center, 4.69, width, 1.21, [
            (0.000, -0.079, RUBBER),
            (0.000, 0.076, RUBBER),
            (0.009, 0.082, RUBBER),
            (0.015, 0.080, STEEL),
            (0.020, 0.083, TRIM),
            (0.025, 0.077, TRIM),
            (0.025, -0.071, TRIM),
            (0.021, -0.080, TRIM),
        ], 0.85)

        for h in (4.05, 5.33):
            boxf(F, center, h, -0.001, 1.398, 0.070, 0.158,
                 TRIM, 0.85, 0.008)
            # Frame bed behind the external rolled horizontal strip.
            for du in (-0.47, 0.0, 0.47):
                fastener(F, center + du, h, 0.078,
                         0.0095, 0.008, 0.85, 32 if du else 40)

        for u in (a - 0.021, b + 0.021):
            for h in (4.23, 5.15):
                fastener(F, u, h, 0.082, 0.0085, 0.007,
                         0.85, 38)

    if previous < -1.282:
        boxf(F, (previous - 1.282) * 0.5, 4.69, 0.0,
             -1.282 - previous, 1.337, 0.137,
             WHITE, 0.85, sheet=0.6)

    # A shallow covered wireway beneath the window line.
    boxf(F, -5.65, 3.904, 0.090, 8.79, 0.048, 0.027,
         REPAIR, 0.85, 0.008)
    for cy in (-9.55, -8.08, -6.70, -5.12, -3.66, -2.17):
        boxf(F, cy, 3.904, 0.102, 0.027, 0.063,
             0.023, STEEL, 0.85, rank=18)

    # Rolled edge and the two original longitudinal roof bars.
    section(F, -10.075, -1.225, [
        (-0.265, 5.89), (0.227, 5.89), (0.255, 5.895),
        (0.265, 5.909), (0.265, 5.932), (0.250, 5.95),
        (-0.265, 5.95)
    ], TRIM, 0.25, 0.6)
    rx = 2.87 if s == 1 else -3.62
    for h in (5.99, 6.10):
        rod((rx, -10.26, h), (rx, -1.04, h),
            0.040, TRIM, 0.25, 10)
    for cy in (-10.04, -8.48, -7.03, -5.58, -4.12, -2.67, -1.26):
        rod((rx, cy, 5.923), (rx, cy, 6.101),
            0.021, TRIM, 0.25, 7)

    # Quarter-round rain gutter with an open upper channel.
    section(F, -10.065, -1.235, [
        (0.103, 5.880), (0.150, 5.841), (0.218, 5.843),
        (0.245, 5.860), (0.249, 5.901), (0.232, 5.901),
        (0.228, 5.873), (0.211, 5.866), (0.161, 5.865),
        (0.120, 5.895)
    ], TRIM, 0.30)

for y, s in ENDS:
    F = end_frame(y, s)
    bow = s == -1

    # Wide end coaming at the old outside plane.
    boxf(F, -0.38, 3.47, 0.080, 6.16, 0.68, 0.050,
         WHITE, 1.0, sheet=1.0)
    boxf(F, -0.38, 5.54, 0.090, 6.19, 0.28, 0.070,
         WHITE, 0.50, sheet=1.0)

    # The old transverse window beds are rounded rolled extrusions.
    section(F, -3.405, 2.645, [
        (-0.100, 3.795), (0.075, 3.795), (0.096, 3.805),
        (0.100, 3.825), (0.100, 3.848), (0.082, 3.865),
        (-0.100, 3.865)
    ], TRIM, 0.85)
    section(F, -3.405, 2.645, [
        (-0.100, 5.315), (0.080, 5.315), (0.100, 5.329),
        (0.100, 5.369), (0.081, 5.385), (0.063, 5.406),
        (-0.100, 5.406)
    ], TRIM, 0.65)

    openings = [(BRIDGE_END_POSTS[i] + 0.020,
                 BRIDGE_END_POSTS[i + 1] - 0.020)
                for i in range(0, 10, 2)]

    for i, (a, b) in enumerate(openings):
        center = 0.5 * (a + b)
        width = b - a
        rim(F, center, 4.59, width, 1.45, [
            (0.000, -0.100, RUBBER),
            (0.000, 0.096, RUBBER),
            (0.009, 0.103, RUBBER),
            (0.014, 0.106, STEEL),
            (0.022, 0.108, TRIM),
            (0.032, 0.102, TRIM),
            (0.032, -0.097, TRIM),
            (0.022, -0.105, TRIM),
        ], 0.85)
        for u in (a - 0.023, b + 0.023):
            for h in (4.00, 4.59, 5.18):
                fastener(F, u, h, 0.105, 0.009, 0.008,
                         0.85, 30 if h != 4.59 else 37)
        for h in (3.839, 5.341):
            for du in (-width * 0.31, width * 0.31):
                fastener(F, center + du, h, 0.105, 0.009,
                         0.008, 0.85, 35)

    # The narrow strips between the paired welded stiles are solid steel.
    for i in range(len(openings) - 1):
        a = openings[i][1] + 0.026
        b = openings[i + 1][0] - 0.026
        boxf(F, (a + b) * 0.5, 4.59, -0.002,
             b - a, 1.59, 0.196, WHITE, 0.85, sheet=0.5)

    for a, b in ((-3.463, openings[0][0] - 0.026),
                 (openings[-1][1] + 0.026, 2.713)):
        boxf(F, (a + b) * 0.5, 4.59, -0.003,
             b - a, 1.59, 0.196, TRIM, 0.85,
             min(0.014, (b - a) * 0.20))

    # Rolled end cap and heavy transverse brow.
    section(F, -3.605, 2.845, [
        (0.010, 5.685), (0.211, 5.685), (0.235, 5.701),
        (0.250, 5.734), (0.250, 5.937), (0.239, 5.961),
        (0.215, 5.975), (0.010, 5.975)
    ], TRIM, 0.30, 0.65)
    section(F, -3.57, 2.81, [
        (0.189, 5.677), (0.244, 5.677), (0.259, 5.664),
        (0.259, 5.647), (0.240, 5.647), (0.230, 5.660),
        (0.189, 5.660)
    ], REPAIR, 0.30)

    if bow:
        # Five parked wiper mechanisms. The shafts and linkage are stowed
        # entirely in the header and never intrude into a window aperture.
        for cx in (1.88, 0.68, -0.48, -1.92, -3.01):
            boxf(F, cx, 5.44, 0.140, 0.33, 0.12, 0.10,
                 DARK, 0.65, 0.025, 2)
            boxf(F, cx, 5.448, 0.189, 0.265, 0.089,
                 0.023, REPAIR, 0.65, 0.017)
            rod(F(cx - 0.102, 5.413, 0.189),
                F(cx - 0.102, 5.413, 0.218),
                0.026, STEEL, 0.65, 9)
            beam(F(cx - 0.102, 5.413, 0.214),
                 F(cx + 0.104, 5.391, 0.214),
                 0.015, 0.020, BOLT, 0.65)
            for du in (-0.117, 0.117):
                fastener(F, cx + du, 5.467, 0.201, 0.008,
                         0.008, 0.65, 30)
            local_pipe(F, [(cx + 0.14, 5.46, 0.15),
                           (cx + 0.17, 5.50, 0.135),
                           (cx + 0.17, 5.57, 0.122)],
                       0.010, CABLE, 0.50, 6, rank=13)

    # Three-lamp floodlight banks in metal cages, one at each end corner.
    for cx in (2.39, -3.11):
        boxf(F, cx, 5.78, 0.21, 0.67, 0.32, 0.28,
             TRIM, 0.40, 0.037, 2)
        boxf(F, cx, 5.78, 0.349, 0.615, 0.247, 0.025,
             DARK, 0.40, 0.026)
        for dx in (-0.19, 0.0, 0.19):
            u = cx + dx
            rod(F(u, 5.78, 0.344), F(u, 5.78, 0.370),
                0.091, STEEL, 0.40, 12)
            rod(F(u, 5.78, 0.365), F(u, 5.78, 0.379),
                0.080, LENS, 0.40, 12)
        for dz in (-0.074, 0.074):
            rod(F(cx - 0.306, 5.78 + dz, 0.383),
                F(cx + 0.306, 5.78 + dz, 0.383),
                0.007, STEEL, 0.40, 6)
        for dx in (-0.289, -0.096, 0.096, 0.289):
            local_pipe(F, [(cx + dx, 5.663, 0.345),
                           (cx + dx, 5.678, 0.384),
                           (cx + dx, 5.882, 0.384),
                           (cx + dx, 5.897, 0.345)],
                       0.007, STEEL, 0.40, 6)
        for dx in (-0.301, 0.301):
            for dz in (-0.127, 0.127):
                fastener(F, cx + dx, 5.78 + dz, 0.35,
                         0.010, 0.008, 0.40, 39)

# Roof mushroom ventilators, seated in the solid roof-edge strips.
for cx, cy in ((2.623, -3.82), (-3.392, -7.28)):
    lathe((cx, cy, 5.928), (0, 0, 1),
          [(0.0, 0.162), (0.027, 0.164), (0.042, 0.136),
           (0.052, 0.112), (0.183, 0.112)],
          TRIM, 0.25, 14)
    rod((cx, cy, 6.065), (cx, cy, 6.124),
        0.123, INSIDE, 0.25, 14)
    lathe((cx, cy, 6.089), (0, 0, 1),
          [(0.0, 0.185), (0.019, 0.193), (0.044, 0.185),
           (0.073, 0.146), (0.091, 0.086), (0.097, 0.035)],
          REPAIR, 0.25, 16)
    for j in range(4):
        a = TAU * j / 4
        x = cx + 0.131 * math.cos(a)
        y = cy + 0.131 * math.sin(a)
        rod((x, y, 6.056), (x, y, 6.113), 0.009,
            STEEL, 0.25, 6, rank=25)

# ---------------------------------------------------------------------------
# Original climbing geometry.
# ---------------------------------------------------------------------------

TREADS = [
    (-8.55, 0.17, -8.64, 0.22, 0.02),
    (-8.37, 0.40, -8.46, 0.45, 0.03),
    (-8.20, 0.62, -8.29, 0.68, 0.03),
    (-8.02, 0.85, -8.11, 0.90, 0.03),
    (-7.84, 1.07, -7.93, 1.12, 0.02),
    (-7.67, 1.30, -7.76, 1.35, 0.03),
    (-7.49, 1.52, -7.58, 1.57, 0.02),
    (-7.31, 1.75, -7.40, 1.80, 0.02),
    (-7.14, 1.98, -7.23, 2.03, 0.02),
    (-6.96, 2.20, -7.05, 2.25, 0.03),
    (-6.78, 2.42, -6.87, 2.47, 0.02),
    (-6.61, 2.65, -6.70, 2.70, 0.02),
    (-6.43, 2.88, -6.52, 2.92, 0.02),
]

for i, (cy, cz, nose_y, nose_z, nose_h) in enumerate(TREADS):
    # Folded steel step with the original 100 mm overall section.
    # A chamfer at the underside leaves the top tread plane untouched.
    def step_profile(y, z, x):
        return (x, y, z)

    profile = [
        (cy - 0.10, cz + 0.05),
        (cy + 0.10, cz + 0.05),
        (cy + 0.10, cz - 0.026),
        (cy + 0.080, cz - 0.05),
        (cy - 0.080, cz - 0.05),
        (cy - 0.10, cz - 0.030),
    ]
    prism(profile, step_profile, 1.10, 2.22, DECK, 1.0,
          side_mat=DECK, sheet=0.75)
    box((1.66, nose_y, nose_z), (1.11, 0.040, nose_h),
        POLISH, 1.0, 0.005)
    # End saddle hardware sites.
    for sx in (1.145, 2.175):
        rod((sx, cy + 0.047, cz + 0.047),
            (sx, cy + 0.047, cz + 0.055),
            0.014, BOLT, 1.0, 6, False,
            27 + random.random() * 0.7)

# The two stringers lie under the tread ends.
for sx in (1.119, 2.201):
    beam((sx, -8.627, 0.033), (sx, -6.351, 2.924),
         0.051, 0.093, TRIM, 1.0, radius=0.008)
    for i in (0, 3, 6, 9, 12):
        cy, cz = TREADS[i][:2]
        box((sx, cy, cz - 0.040), (0.062, 0.146, 0.034),
            STEEL, 1.0, 0.005, rank=12)

# The old lower-deck stair flight is represented here only by its railings.
# Its actual steps belong to the neighboring lower-deck piece.
for sx in (1.11, 2.21):
    for y0, z0, y1, z1 in (
        (-8.65, -1.945, -6.32, 0.915),
        (-8.65, 0.915, -6.32, 4.055),
    ):
        rod((sx, y0 - 0.001, z0), (sx, y1 + 0.001, z1),
            0.030, POLISH, 1.0, 10)

    for cy, cz in ((-8.65, -2.40), (-7.49, -0.97),
                   (-6.32, 0.46), (-8.65, 0.46),
                   (-7.49, 2.03), (-6.32, 3.60)):
        rod((sx, cy, cz - 0.455), (sx, cy, cz + 0.455),
            0.025, STEEL, 1.0, 8)
        rod((sx, cy, cz - 0.455), (sx, cy, cz - 0.415),
            0.035, BOLT, 1.0, 8, rank=16)

    # Landing rails at both exact levels, including the intermediate rail.
    for base in (0.0, 3.15):
        for h in (0.48, 0.93):
            rod((sx, -8.65, base + h), (sx, -6.37, base + h),
                0.030, POLISH if h == 0.93 else STEEL, 1.0, 9)
        for cy in (-6.37, -7.13, -7.89, -8.65):
            # At the coincident foot of the upper inclined rail use one
            # continuous shared stanchion with the larger landing diameter.
            if base == 0.0 and cy == -8.65:
                continue
            rod((sx, cy, base + 0.005), (sx, cy, base + 0.935),
                0.030, TRIM, 1.0, 8)
            rod((sx, cy, base + 0.003), (sx, cy, base + 0.044),
                0.044, STEEL, 1.0, 8, rank=13)

for h in (0.93, 4.08):
    rod((1.10, -8.66, h), (2.20, -8.66, h),
        0.030, POLISH, 1.0, 9)

# ---------------------------------------------------------------------------
# Secondary fittings and small service details. These are added only after
# all silhouette, openings, walking surfaces and primary equipment exist.
# ---------------------------------------------------------------------------

for x, s in SIDES:
    F = side_frame(x, s)
    # Welded reinforcement pads beside the grab-rail brackets.
    for cy in (-1.84, -4.18, -6.10, -8.47):
        for dz in (-0.038, 0.038):
            fastener(F, cy + 0.033, 0.85 + dz, 0.081,
                     0.007, 0.008, 1.0, 45)

    # Lower kickplate fasteners at the frame feet.
    for cy in (-9.85, -7.49, -5.25, -3.27, -1.43):
        for du in (-0.063, 0.063):
            fastener(F, cy + du, 0.114, 0.09,
                     0.013, 0.012, 1.0, 26)
    for cy in (-9.86, -7.49, -5.25, -3.27, -1.39):
        for h in (0.39, 1.09, 2.48, 2.86):
            fastener(F, cy, h, 0.10, 0.0105, 0.009,
                     1.0, 43 + random.random())

    # Gutter support clips.
    for cy in (-9.64, -8.18, -6.73, -5.27, -3.81, -2.36):
        section(F, cy - 0.021, cy + 0.021,
                [(0.07, 5.78), (0.13, 5.813), (0.23, 5.836),
                 (0.242, 5.858), (0.222, 5.859), (0.125, 5.835),
                 (0.07, 5.811)], STEEL, 0.25, rank=42)

    # Bridge sill attachment hardware.
    for cy in (-9.71, -8.52, -7.12, -5.66, -4.19, -2.75, -1.54):
        fastener(F, cy, 3.21, 0.11, 0.012, 0.011, 1.0, 33)
        fastener(F, cy, 3.848, 0.090, 0.010, 0.010, 0.85, 44)

# Horizontal end-plate service fasteners.
for y, s in ENDS:
    F = end_frame(y, s)
    for u in (-3.20, -2.62, -2.04, -1.46, -0.88,
              -0.30, 0.28, 0.86, 1.44, 2.02, 2.48):
        fastener(F, u, 3.23, 0.105, 0.012, 0.010,
                 0.85, 41)
        fastener(F, u, 5.605, 0.125, 0.010, 0.009,
                 0.50, 47)

# ---------------------------------------------------------------------------
# Budgeted assembly. All mandatory pieces have rank zero. Small fittings are
# distributed by functional importance, not clipped or decimated in place.
# ---------------------------------------------------------------------------

mandatory = sum(p[2] for p in parts if p[0] == 0)
if mandatory > LIMIT:
    raise RuntimeError("Primary wheelhouse geometry exceeds triangle limit: "
                       + str(mandatory))

selected = []
triangle_count = 0
for part in sorted(parts, key=lambda item: (item[0], item[1])):
    if triangle_count + part[2] <= LIMIT:
        selected.append(part)
        triangle_count += part[2]

vertices = []
faces = []
mat_ids = []
detail_values = []
smooth_values = []
sheet_values = []

for rank, index, cost, vv, ff, mm, dd, ss, pp in selected:
    offset = len(vertices)
    vertices.extend(tuple(v) for v in vv)
    faces.extend(tuple(offset + i for i in face) for face in ff)
    mat_ids.extend(mm)
    detail_values.extend(dd)
    smooth_values.extend(ss)
    sheet_values.extend(pp)

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(vertices, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

# The ship's red bands: the roof's edge, and the edge of the bridge deck.
for i, poly in enumerate(mesh.polygons):
    heights = [mesh.vertices[v].co.z for v in poly.vertices]
    spread = max((mesh.vertices[a].co - mesh.vertices[b].co).length for a in poly.vertices for b in poly.vertices)
    if mat_ids[i] in (WHITE, TRIM, REPAIR) and spread > 0.9 and any(low <= min(heights) and max(heights) <= high for low, high in ((5.70, 6.02), (2.96, 3.17))):
        mat_ids[i] = RED
    poly.material_index = mat_ids[i]
    poly.use_smooth = smooth_values[i]

# Face-domain texture allocation, retained through final mesh assembly.
detail_attribute = mesh.attributes.new(name="detail", type="FLOAT", domain="FACE")
detail_attribute.data.foreach_set("value", detail_values)

# Persist frame-distance fields per corner. These are geometric distances
# in metres, independent of texture density, UVs and world placement.
distance_attribute = mesh.attributes.new(
    name="plate_distance", type="FLOAT_VECTOR", domain="CORNER")
section_attribute = mesh.attributes.new(
    name="plate_section", type="FLOAT_VECTOR", domain="CORNER")

# Attribute creation can invalidate earlier RNA collections, so reacquire.
distance_attribute = mesh.attributes["plate_distance"]
section_attribute = mesh.attributes["plate_section"]

for index, poly in enumerate(mesh.polygons):
    loops = list(poly.loop_indices)
    coords = [mesh.vertices[mesh.loops[j].vertex_index].co for j in loops]
    normal = poly.normal
    ax, ay, az = abs(normal.x), abs(normal.y), abs(normal.z)

    if az > max(ax, ay):
        uv = [(p.x, p.y) for p in coords]
    elif ax >= ay:
        uv = [(p.y, p.z) for p in coords]
    else:
        uv = [(p.x, p.z) for p in coords]

    u0 = min(p[0] for p in uv)
    u1 = max(p[0] for p in uv)
    v0 = min(p[1] for p in uv)
    v1 = max(p[1] for p in uv)
    w = max(u1 - u0, 0.00001)
    h = max(v1 - v0, 0.00001)
    influence = sheet_values[index]

    # The smaller mouldings still receive local edge weathering, while
    # cylindrical hardware does not acquire false facets in the bake.
    if influence == 0.0 and not poly.use_smooth:
        if mat_ids[index] in (WHITE, TRIM, REPAIR, DARK, BUFF, DECK):
            influence = 0.53 if min(w, h) > 0.025 else 0.17

    for loop_index, (u, v) in zip(loops, uv):
        distance_attribute.data[loop_index].vector = (
            max(0.0, u - u0), max(0.0, u1 - u), max(0.0, v1 - v))
        section_attribute.data[loop_index].vector = (h, w, influence)

# Mark sharp junctions explicitly. This preserves crisp end caps, hexagonal
# fasteners and folded sheet edges while keeping round pipe sides continuous.
mesh.update()
edge_faces = [[] for edge in mesh.edges]
for poly in mesh.polygons:
    for li in poly.loop_indices:
        edge_faces[mesh.loops[li].edge_index].append(poly.index)

for edge in mesh.edges:
    linked = edge_faces[edge.index]
    if len(linked) != 2:
        edge.use_edge_sharp = True
        continue
    p = mesh.polygons[linked[0]]
    q = mesh.polygons[linked[1]]
    if (not p.use_smooth or not q.use_smooth or
            p.normal.dot(q.normal) < 0.435):
        edge.use_edge_sharp = True

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final evaluated triangle count exceeds 30000.")

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = len(mesh.loop_triangles)
obj["texture_resolution"] = 2048
obj["coordinate_frame"] = "Ship origin; bow -Y; starboard -X; Z up"
obj["main_deck_level"] = 0.0
obj["lower_deck_level"] = -2.85
obj["bridge_deck_level"] = 3.15
obj["texture_set"] = NAME

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((5.6, -49.1, -0.76), (24.8, 15.2, 9), 1),    # port
    ((-24.8, -49.1, -0.76), (-5.6, 15.2, 9), 1),    # star
    ((-4.8, 1.2, -0.76), (4.8, 20.2, 9), 1),    # stern
    ((-4.8, -54.1, -0.76), (4.8, -35.1, 9), 1),    # bow
    ((-4.8, -34.1, 6.3), (4.8, 0.2, 26), 1),    # above
    ((-4, -25, 0.8), (4, -11.2, 2.3), 1),    # deck
    ((3.6, -11, 0.8), (4.3, -0.5, 2.2), 1),    # alleyP
    ((-4.3, -11, 0.8), (-3.6, -0.5, 2.2), 1),    # alleyS
    ((-3.2, -32.5, 3.1), (3.2, -26, 4.4), 1),    # fore
    ((-2.6, -10, 0.8), (2.6, -1.5, 2.2), 1),    # cabin
    ((-2.6, -10, 3.6), (2.6, -1.5, 5.2), 1),    # bridge
]
