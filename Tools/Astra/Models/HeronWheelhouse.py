import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(186061)

# BLUE HERON
# All dimensions and positions are in the vessel's coordinate system.
# The ship's origin is deliberately retained.
NAME = "HeronWheelhouse"
LIMIT = 30000
PI = math.pi
TAU = 2.0 * PI
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

materials = []
mat_index = {}


def material(name, color, metal, rough, kind="paint", wear=1.0):
    mat = bpy.data.materials.new("Heron_" + name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(typ, x=0, y=0):
        n = nodes.new(typ)
        n.location = (x, y)
        return n

    def connect(value, socket):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, tuple):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            links.new(value, socket)

    def op(operation, a, b=None, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = operation
        connect(a, n.inputs[0])
        if b is not None:
            connect(b, n.inputs[1])
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b):
        return op('ADD', a, b)

    def sub(a, b):
        return op('SUBTRACT', a, b)

    def mul(a, b):
        return op('MULTIPLY', a, b)

    def minimum(a, b):
        return op('MINIMUM', a, b)

    def maximum(a, b):
        return op('MAXIMUM', a, b)

    def absolute(a):
        return op('ABSOLUTE', a)

    def remap(a, lo, hi):
        n = node("ShaderNodeMapRange")
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP'
        connect(a, n.inputs[0])
        n.inputs[1].default_value = lo
        n.inputs[2].default_value = hi
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def blend(f, a, b):
        n = node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        n.use_clamp = False
        connect(f, n.inputs[0])
        connect(a, n.inputs[1])
        connect(b, n.inputs[2])
        return n.outputs[0]

    def vop(operation, a, b=None):
        n = node("ShaderNodeVectorMath")
        n.operation = operation
        connect(a, n.inputs[0])
        if b is not None:
            connect(b, n.inputs[1])
        return n.outputs[0]

    def split(a):
        n = node("ShaderNodeSeparateXYZ")
        connect(a, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def noise(vec, scale, detail=3.0, distortion=0.0):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        connect(vec, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = 0.68
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def shade(c, factor):
        return tuple(min(1.0, max(0.0, v * factor)) for v in c)

    tex = node("ShaderNodeTexCoord", -2600, 100)
    coord = tex.outputs['Object']
    px, py, pz = split(coord)

    # Metric coordinates for each manufactured piece. Interpolation on the
    # faces provides edge wear without relying on UVs or camera position.
    local_attr = node("ShaderNodeAttribute", -2600, -350)
    local_attr.attribute_name = "stock"
    half_attr = node("ShaderNodeAttribute", -2600, -600)
    half_attr.attribute_name = "stock_half"
    distances = vop(
        'SUBTRACT',
        half_attr.outputs['Vector'],
        vop('ABSOLUTE', local_attr.outputs['Vector'])
    )
    dx, dy, dz = split(distances)
    edge_dist = maximum(
        minimum(dx, dy),
        minimum(maximum(dx, dy), dz)
    )
    edge = sub(1.0, remap(edge_dist, 0.0010, 0.019))
    narrow_edge = sub(1.0, remap(edge_dist, 0.0004, 0.0058))

    cloud = noise(coord, 1.65, 5.0, 0.18)
    medium = noise(coord, 9.7, 4.0, 0.16)
    fleck = noise(coord, 61.0, 3.0, 0.22)
    grain = noise(coord, 330.0, 2.0, 0.08)
    runs = noise(vop('MULTIPLY', coord, (31.0, 31.0, 2.25)),
                 1.0, 4.0, 0.32)

    base = blend(cloud, shade(color, 0.79), shade(color, 1.15))
    base = blend(mul(medium, 0.26), base, shade(color, 1.12))
    roughness = add(rough, mul(sub(medium, 0.5), 0.25))
    metallic = metal
    height = add(mul(grain, 0.40), mul(fleck, 0.18))
    bump_distance = 0.00065
    bump_strength = 0.31

    if kind in ("paint", "plate", "deck", "grit", "oxide"):
        patch = remap(add(cloud, mul(medium, 0.24)), 0.695, 0.724)
        base = blend(mul(patch, 0.48), base, shade(color, 1.10))

        # Uneven breakdown through chalked enamel, oxide primer and steel.
        exposure = add(
            mul(edge, 0.29 * wear),
            add(mul(fleck, 0.56), mul(medium, 0.38))
        )
        exposure = add(exposure, mul(sub(grain, 0.50), 0.18))
        chips = remap(exposure, 0.704, 0.763)
        bare = remap(exposure, 0.785, 0.866)

        primer = blend(medium, (0.105, 0.043, 0.021),
                       (0.315, 0.118, 0.048))
        steel_color = blend(fleck, (0.105, 0.119, 0.121),
                            (0.39, 0.405, 0.388))
        base = blend(chips, base, primer)
        base = blend(bare, base, steel_color)
        metallic = add(metal, mul(bare, 0.86 - metal))

        # Rust tails are in ship space and follow gravity.
        if kind in ("plate", "paint", "oxide"):
            band = 0.0
            for h, length in (
                (0.89, 0.33), (1.24, 0.45), (1.97, 0.66),
                (3.23, 0.48), (3.43, 0.29)
            ):
                downward = sub(h, pz)
                fall = mul(
                    remap(downward, -0.018, 0.015),
                    sub(1.0, remap(downward, 0.02, length))
                )
                band = maximum(band, fall)

            streak = remap(add(runs, mul(medium, 0.17)), 0.669, 0.810)
            stain = mul(mul(streak, band), 0.62 * wear)
            rust_color = blend(fleck, (0.117, 0.039, 0.012),
                               (0.342, 0.131, 0.036))
            base = blend(stain, base, rust_color)
            roughness = add(roughness, mul(stain, 0.18))

        if kind == "plate":
            # Fine welded plate joints and uneven raised weld toes.
            seam_distance = minimum(
                absolute(sub(pz, 0.332)),
                minimum(absolute(sub(pz, 1.082)),
                        absolute(sub(pz, 1.807)))
            )
            weld = sub(1.0, remap(seam_distance, 0.0012, 0.0054))
            weld = mul(weld, add(0.58, mul(grain, 0.42)))
            base = blend(mul(weld, 0.30), base, shade(color, 0.58))
            height = add(height, mul(weld, 0.69))

        salt = remap(add(medium, mul(fleck, 0.30)), 0.766, 0.885)
        base = blend(mul(salt, 0.23), base, (0.81, 0.79, 0.697))
        foot_dirt = mul(
            sub(1.0, remap(pz, 0.02, 0.32)),
            add(0.12, mul(cloud, 0.43))
        )
        base = blend(foot_dirt, base, (0.055, 0.061, 0.048))
        height = sub(height, mul(chips, 0.29))
        roughness = add(roughness, mul(chips, 0.085))
        roughness = sub(roughness, mul(bare, 0.22))

        if kind in ("deck", "grit"):
            gritty = node("ShaderNodeTexVoronoi")
            gritty.voronoi_dimensions = '3D'
            gritty.feature = 'F1'
            gritty.distance = 'EUCLIDEAN'
            connect(coord, gritty.inputs['Vector'])
            gritty.inputs['Scale'].default_value = (
                185.0 if kind == "grit" else 125.0
            )
            grit = sub(1.0, remap(gritty.outputs['Distance'], 0.12, 0.55))
            height = add(height, mul(grit, 0.59))
            base = blend(mul(grit, 0.27), base, shade(color, 0.48))
            oiled = remap(add(cloud, mul(medium, 0.34)), 0.682, 0.85)
            base = blend(mul(oiled, 0.38), base, (0.023, 0.034, 0.030))
            roughness = sub(roughness, mul(oiled, 0.21))
            bump_distance = 0.00135
            bump_strength = 0.55

    elif kind in ("wood", "wood_h"):
        stretch = ((43.0, 43.0, 2.9) if kind == "wood"
                   else (3.2, 3.2, 46.0))
        long_coord = vop('MULTIPLY', coord, stretch)
        fibers = noise(long_coord, 1.0, 5.0, 0.46)
        fine_fibers = noise(long_coord, 4.2, 3.0, 0.13)
        woodgrain = add(mul(fibers, 0.77), mul(fine_fibers, 0.23))
        base = blend(woodgrain, shade(color, 0.37), shade(color, 1.72))
        base = blend(mul(cloud, 0.42), base, shade(color, 0.89))
        worn = remap(add(mul(edge, 0.32), mul(fleck, 0.85)), 0.67, 0.88)
        base = blend(worn, base, (0.405, 0.239, 0.112))
        grime = mul(narrow_edge, mul(medium, 0.66))
        base = blend(grime, base, (0.053, 0.024, 0.011))
        height = add(mul(fibers, 0.52), mul(fine_fibers, 0.28))
        roughness = add(roughness, mul(worn, 0.20))
        bump_distance = 0.00048
        bump_strength = 0.26

    elif kind == "rubber":
        bloom = remap(add(medium, mul(fleck, 0.25)), 0.62, 0.84)
        base = blend(mul(bloom, 0.41), base, (0.083, 0.089, 0.084))
        base = blend(mul(narrow_edge, 0.15), base, (0.091, 0.094, 0.085))
        bump_distance = 0.00032

    elif kind in ("steel", "polish", "brass"):
        scratched_coord = vop('MULTIPLY', coord, (7.0, 23.0, 180.0))
        scratch = noise(scratched_coord, 1.0, 3.0, 0.17)
        base = blend(mul(scratch, 0.36), base, shade(color, 1.24))
        polished = mul(edge, add(0.42, mul(medium, 0.58)))
        base = blend(polished, base, shade(color, 1.32))
        roughness = sub(roughness, mul(polished, 0.105))
        height = add(mul(scratch, 0.42), mul(grain, 0.15))
        oxidation = remap(add(medium, mul(fleck, 0.32)), 0.788, 0.915)
        oxidation = mul(oxidation, 0.15 if kind == "polish" else 0.50)
        oxide_color = ((0.046, 0.108, 0.078) if kind == "brass"
                       else (0.145, 0.069, 0.031))
        base = blend(oxidation, base, oxide_color)
        metallic = sub(metal, mul(oxidation, 0.67))
        roughness = add(roughness, mul(oxidation, 0.32))
        bump_distance = 0.00021
        bump_strength = 0.20

    elif kind == "dark":
        bump_distance = 0.00024
        bump_strength = 0.18

    # Bound the bake channels.
    roughness = minimum(0.96, maximum(0.145, roughness))
    metallic = minimum(1.0, maximum(0.0, metallic))

    bump = node("ShaderNodeBump", 520, -100)
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_distance
    connect(height, bump.inputs['Height'])

    bsdf = node("ShaderNodeBsdfPrincipled", 800, 150)
    connect(base, bsdf.inputs['Base Color'])
    connect(metallic, bsdf.inputs['Metallic'])
    connect(roughness, bsdf.inputs['Roughness'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    out = node("ShaderNodeOutputMaterial", 1120, 150)
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    # Arrange the procedural network in readable dependency columns.
    depths = {}

    def depth(n):
        key = n.as_pointer()
        if key in depths:
            return depths[key]
        parents = [link.from_node for inp in n.inputs for link in inp.links]
        d = 0 if not parents else 1 + max(depth(p) for p in parents)
        depths[key] = d
        return d

    columns = {}
    for n in nodes:
        col = depth(n)
        row = columns.get(col, 0)
        n.location = (col * 225, -row * 255)
        columns[col] = row + 1

    idx = len(materials)
    materials.append(mat)
    mat_index[name] = idx
    return idx


CREAM = material("Weathered_ivory_plate", (0.668, 0.641, 0.510),
                 0.035, 0.47, "plate", 1.00)
TRIM = material("Repainted_cream", (0.755, 0.718, 0.580),
                0.035, 0.435, "paint", 0.86)
OLD = material("Old_enamel", (0.555, 0.523, 0.417),
               0.048, 0.53, "paint", 1.12)
CEILING = material("Deckhead_enamel", (0.707, 0.685, 0.582),
                   0.025, 0.54, "paint", 0.53)
GREEN = material("Deck_green", (0.132, 0.205, 0.180),
                 0.045, 0.57, "deck", 1.20)
GRIT = material("Walkway_aggregate", (0.084, 0.130, 0.119),
                0.060, 0.71, "grit", 1.16)
BLUE = material("Deep_blue_coaming", (0.020, 0.054, 0.098),
                0.05, 0.48, "paint", 1.27)
BUFF = material("Buff_oxide_enamel", (0.348, 0.204, 0.087),
                0.055, 0.50, "oxide", 1.12)
STEEL = material("Galvanized_steel", (0.283, 0.309, 0.302),
                 0.79, 0.40, "steel")
BRIGHT = material("Hand_polished_steel", (0.415, 0.444, 0.435),
                  0.93, 0.235, "polish")
BLACK = material("Window_neoprene", (0.012, 0.016, 0.017),
                 0.0, 0.69, "rubber")
DARK = material("Dark_recess", (0.014, 0.023, 0.024),
                0.23, 0.57, "dark")
IRON = material("Blackened_hardware", (0.053, 0.070, 0.071),
                0.68, 0.40, "steel")
BRASS = material("Old_bronze", (0.325, 0.194, 0.076),
                 0.76, 0.36, "brass")
WOOD = material("Varnished_teak", (0.253, 0.105, 0.041),
                0.0, 0.355, "wood")
WOOD2 = material("Dark_teak", (0.184, 0.067, 0.024),
                 0.0, 0.395, "wood")
CAPWOOD = material("Worn_teak_capping", (0.272, 0.121, 0.047),
                   0.0, 0.31, "wood_h")
CASING = material("Equipment_enamel", (0.593, 0.585, 0.484),
                  0.025, 0.48, "paint", 0.75)
RED = material("Red_oxide_guard", (0.346, 0.068, 0.031),
               0.04, 0.52, "oxide", 1.07)
LENS = material("Opaque_lamp_insert", (0.352, 0.321, 0.233),
                0.16, 0.255, "dark")

# ---------------------------------------------------------------------------
# Geometry accumulator
# ---------------------------------------------------------------------------

V = []
F = []
FM = []
FD = []
FS = []
STOCK = []
HALF = []
fasteners = []
extras = []
triangle_count = 0
quality = 1


def reset_geometry():
    global triangle_count
    V.clear()
    F.clear()
    FM.clear()
    FD.clear()
    FS.clear()
    STOCK.clear()
    HALF.clear()
    fasteners.clear()
    extras.clear()
    triangle_count = 0


def vec(p):
    return p.copy() if isinstance(p, Vector) else Vector(p)


def vertex(p, local=(0, 0, 0), half=(1, 1, 1)):
    idx = len(V)
    V.append(tuple(p))
    STOCK.append(tuple(local))
    HALF.append(tuple(half))
    return idx


def face(ids, mat, detail, smooth=False):
    global triangle_count
    ids = tuple(ids)
    if len(ids) < 3:
        return
    F.append(ids)
    FM.append(mat)
    FD.append(float(detail))
    FS.append(bool(smooth))
    triangle_count += len(ids) - 2


def basis(normal):
    n = vec(normal).normalized()
    ref = Z if abs(n.z) < 0.95 else X
    a = ref.cross(n).normalized()
    b = n.cross(a).normalized()
    return a, b, n


def rectangle(w, h, r=0.0, segments=2):
    a, b = w * 0.5, h * 0.5
    r = min(r, a * 0.999, b * 0.999)
    if r < 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    pts = []
    for cx, cy, first in (
        (a-r, b-r, 0.0),
        (-a+r, b-r, PI*0.5),
        (-a+r, -b+r, PI),
        (a-r, -b+r, PI*1.5)
    ):
        for j in range(segments + 1):
            a0 = first + (PI * 0.5) * j / segments
            pts.append((cx + r * math.cos(a0), cy + r * math.sin(a0)))
    return pts


def prism(center, outline, thickness, mat, detail=0.5,
          u=X, v=Y, smooth=False, ends=None):
    c = vec(center)
    u = vec(u).normalized()
    v = vec(v).normalized()
    n = u.cross(v).normalized()
    outline = list(outline)
    area = sum(
        outline[i][0] * outline[(i+1) % len(outline)][1] -
        outline[(i+1) % len(outline)][0] * outline[i][1]
        for i in range(len(outline))
    )
    if area < 0.0:
        outline.reverse()

    lo_x = min(p[0] for p in outline)
    hi_x = max(p[0] for p in outline)
    lo_y = min(p[1] for p in outline)
    hi_y = max(p[1] for p in outline)
    ox = (hi_x + lo_x) * 0.5
    oy = (hi_y + lo_y) * 0.5
    t = thickness * 0.5
    half = ((hi_x-lo_x)*0.5, (hi_y-lo_y)*0.5, t)

    loops = []
    for d in (-t, t):
        loop = []
        for a, b in outline:
            p = c + u*a + v*b + n*d
            loop.append(vertex(p, (a-ox, b-oy, d), half))
        loops.append(loop)

    bottom, top = loops
    for i in range(len(outline)):
        j = (i+1) % len(outline)
        face((bottom[i], bottom[j], top[j], top[i]), mat, detail, smooth)
    m0, m1 = ends if ends is not None else (mat, mat)
    face(reversed(bottom), m0, detail)
    face(top, m1, detail)


def box(center, size, mat, detail=0.5, r=0.0, seg=2,
        u=X, v=Y, ends=None):
    w, h, t = size
    prism(center, rectangle(w, h, r, seg), t, mat, detail,
          u, v, r > 0.0, ends)


def front_box(center, size, mat, detail=0.5, r=0.0, seg=2):
    w, depth, h = size
    box(center, (w, h, depth), mat, detail, r, seg, X, Z)


def side_box(center, size, mat, detail=0.5, r=0.0, seg=2):
    depth, w, h = size
    box(center, (w, h, depth), mat, detail, r, seg, Y, Z)


def rod(a, b, radius, mat, detail=0.5, sides=8, end_mat=None):
    a, b = vec(a), vec(b)
    delta = b-a
    length = delta.length
    if length <= 0.00001:
        return
    u, v, n = basis(delta)
    outline = [(radius * math.cos(TAU*i/sides),
                radius * math.sin(TAU*i/sides)) for i in range(sides)]
    ends = None if end_mat is None else (end_mat, end_mat)
    prism((a+b)*0.5, outline, length, mat, detail, u, v, True, ends)


def cylinder(c, axis, length, radius, mat, detail=0.5, sides=8):
    c, axis = vec(c), vec(axis).normalized()
    rod(c-axis*length*0.5, c+axis*length*0.5,
        radius, mat, detail, sides)


def beam(a, b, width, depth, mat, detail=0.5, ref=X):
    a, b = vec(a), vec(b)
    direction = (b-a).normalized()
    u = vec(ref)
    u = (u-direction*u.dot(direction)).normalized()
    v = direction.cross(u).normalized()
    box((a+b)*0.5, (width, depth, (b-a).length),
        mat, detail, u=u, v=v)


def tube(points, radius, mat, detail=0.5, sides=8,
         plane=Z, closed=False):
    pts = [vec(p) for p in points]
    axis = vec(plane).normalized()
    loops = []
    count = len(pts)
    lengths = [0.0]
    for i in range(1, count):
        lengths.append(lengths[-1] + (pts[i]-pts[i-1]).length)
    length = lengths[-1]
    for i, p in enumerate(pts):
        if i == 0 and not closed:
            before = after = (pts[1]-p).normalized()
        elif i == count-1 and not closed:
            before = after = (p-pts[i-1]).normalized()
        else:
            before = (p-pts[i-1]).normalized()
            after = (pts[(i+1) % count]-p).normalized()

        tangent = (before+after).normalized()
        u = (axis-tangent*axis.dot(tangent)).normalized()
        v = tangent.cross(u).normalized()
        stretch = 1.0 / max(0.20, tangent.dot(before))
        loop = []
        for j in range(sides):
            angle = TAU*j/sides
            ca, sa = math.cos(angle), math.sin(angle)
            p1 = p + u*(radius*ca) + v*(radius*sa*stretch)
            loop.append(vertex(
                p1, (radius*ca, radius*sa, lengths[i]-length*0.5),
                (radius, radius, length*0.5)
            ))
        loops.append(loop)

    for i in range(count if closed else count-1):
        a, b = loops[i], loops[(i+1) % count]
        for j in range(sides):
            k = (j+1) % sides
            face((a[j], a[k], b[k], b[j]), mat, detail, True)
    if not closed:
        face(reversed(loops[0]), mat, detail)
        face(loops[-1], mat, detail)


def rounded_path(points, radius, segments=3):
    pts = [vec(p) for p in points]
    out = [pts[0]]
    for i in range(1, len(pts)-1):
        a, b, c = pts[i-1], pts[i], pts[i+1]
        incoming, outgoing = (a-b).normalized(), (c-b).normalized()
        d = min(radius, (a-b).length*0.43, (c-b).length*0.43)
        start, end = b+incoming*d, b+outgoing*d
        for j in range(segments+1):
            t = j/segments
            out.append(start*((1-t)**2) + b*(2*t*(1-t)) + end*(t*t))
    out.append(pts[-1])
    return out


def lathe(center, axis, profile, mat, detail=0.3, sides=16,
          strip_mats=None, end_mats=None):
    c = vec(center)
    u, v, n = basis(axis)
    maxrad = max(r for d, r in profile)
    lo, hi = profile[0][0], profile[-1][0]
    mid = (lo+hi)*0.5
    half = (maxrad, maxrad, (hi-lo)*0.5)
    loops = []
    for d, r in profile:
        ids = []
        for j in range(sides):
            t = TAU*j/sides
            a, b = r*math.cos(t), r*math.sin(t)
            ids.append(vertex(c+n*d+u*a+v*b, (a, b, d-mid), half))
        loops.append(ids)
    for i in range(len(loops)-1):
        m = strip_mats.get(i, mat) if strip_mats else mat
        for j in range(sides):
            k = (j+1) % sides
            face((loops[i][j], loops[i][k],
                  loops[i+1][k], loops[i+1][j]), m, detail, True)
    em = end_mats or (mat, mat)
    face(reversed(loops[0]), em[0], detail)
    face(loops[-1], em[1], detail)


def frame(center, horizontal, width, height, profile, mats,
          radius=0.005, seg=2, detail=1.0):
    # Closed annular section. Each profile point is the outward expansion
    # from the clear aperture and the depth along the exterior normal.
    c, u = vec(center), vec(horizontal).normalized()
    n = u.cross(Z).normalized()
    loops = []
    max_d = max(d for d, t in profile)
    t0 = min(t for d, t in profile)
    t1 = max(t for d, t in profile)
    half = (width*0.5+max_d, height*0.5+max_d, (t1-t0)*0.5)
    for d, t in profile:
        perimeter = rectangle(width+2*d, height+2*d, radius+d, seg)
        ids = []
        for a, b in perimeter:
            ids.append(vertex(c+u*a+Z*b+n*t,
                              (a, b, t-(t0+t1)*0.5), half))
        loops.append(ids)
    for i in range(len(loops)):
        j = (i+1) % len(loops)
        for k in range(len(loops[i])):
            l = (k+1) % len(loops[i])
            face((loops[i][k], loops[i][l], loops[j][l], loops[j][k]),
                 mats[i], detail, True)


def bolt(p, normal, radius=0.011, length=0.009, mat=STEEL,
         detail=1.0, priority=1):
    fasteners.append((priority, tuple(p), tuple(normal), radius,
                      length, mat, detail))


def optional_rod(a, b, radius, mat, detail=0.5, sides=8, priority=2):
    extras.append((priority, tuple(a), tuple(b), radius, mat, detail, sides))


def arc_points(cx, cy, radius, start, end, count):
    return [(cx+radius*math.cos(start+(end-start)*i/count),
             cy+radius*math.sin(start+(end-start)*i/count))
            for i in range(count+1)]


# ---------------------------------------------------------------------------
# Structural envelope
# ---------------------------------------------------------------------------

def lower_house():
    # The enclosed lower part supports the raised wheelhouse sole.
    # The exterior follows the old rounded 4.40 x 3.50 envelope.
    box((0, -14.30, 0.533), (4.40, 3.50, 1.066),
        CREAM, 0.5, 0.132, 3+quality, ends=(OLD, GREEN))
    box((0, -14.30, 1.065), (4.372, 3.474, 0.030),
        GREEN, 1.0, 0.121, 3+quality)

    # Continuous U-shaped welded bulwark. Its open after side receives
    # the actual doorway posts and the starboard-end wall separately.
    outer = [(-2.20, -12.645), (-2.20, -15.918)]
    outer += arc_points(-2.068, -15.918, 0.132, PI, PI*1.5,
                        3+quality)[1:]
    outer += [(2.068, -16.05)]
    outer += arc_points(2.068, -15.918, 0.132, -PI*0.5, 0,
                        3+quality)[1:]
    outer += [(2.20, -12.645)]

    inner = [(2.10, -12.645), (2.10, -15.887)]
    inner += arc_points(2.038, -15.887, 0.062, 0, -PI*0.5,
                        2+quality)[1:]
    inner += [(-2.038, -15.949)]
    inner += arc_points(-2.038, -15.887, 0.062, -PI*0.5, -PI,
                        2+quality)[1:]
    inner += [(-2.10, -12.645)]
    prism((0, 0, 1.5235), outer+inner, 0.927, CREAM, 1.0)

    # Plate returns at the after corners surround the open doorways.
    for s in (-1, 1):
        corner = [(s*2.20, -12.675), (s*2.20, -12.618)]
        curve = arc_points(2.082, -12.618, 0.118, 0, PI*0.5,
                           3+quality)
        corner += [(s*a, b) for a, b in curve[1:]]
        corner += [(s*2.050, -12.500), (s*2.050, -12.602),
                   (s*2.100, -12.610), (s*2.100, -12.675)]
        prism((0, 0, 2.146), corner, 2.168, CREAM, 1.0)

    # Exact doorway jamb boundaries.
    rear_sections = [
        (-2.095, -1.900, 1.075, 3.250),
        (-0.850, -0.530, 1.075, 3.250),
        (0.530, 0.610, 1.075, 3.250),
        (2.080, 2.154, 1.075, 3.250),
        (0.605, 2.093, 1.073, 1.820),
    ]
    for left, right, low, high in rear_sections:
        front_box(((left+right)*0.5, -12.55, (low+high)*0.5),
                  (right-left, 0.102, high-low), CREAM, 1.0)

    front_box((0, -12.55, 3.194),
              (4.351, 0.131, 0.128), TRIM, 0.5)
    front_box((1.345, -12.549, 1.798),
              (1.485, 0.123, 0.044), OLD, 1.0)

    # Front and side sill structure.
    front_box((0, -16.002, 1.890),
              (4.375, 0.121, 0.121), OLD, 0.8)
    front_box((0, -16.048, 1.970),
              (4.440, 0.104, 0.090), TRIM, 1.0)
    for s in (-1, 1):
        side_box((s*2.15, -14.30, 1.890),
                 (0.120, 3.50, 0.120), OLD, 0.8)
        for z, w, length, h, m in (
            (1.950, 0.068, 3.60, 0.050, TRIM),
            (1.994, 0.033, 3.449, 0.062, OLD),
            (3.211, 0.037, 3.454, 0.072, TRIM),
            (3.230, 0.068, 3.620, 0.048, OLD)
        ):
            side_box((s*2.205, -14.31, z),
                     (w, length, h), m, 0.6)

    # Solid forward mullions with narrow external reinforcement webs.
    front_posts = [-2.16, -1.68, -0.73, 0.28, 1.38, 2.16]
    for i, x in enumerate(front_posts):
        w = 0.144 if i in (0, len(front_posts)-1) else 0.139
        front_box((x, -16.100, 2.625),
                  (w, 0.312, 1.286), CREAM, 0.8, 0.018, 1+quality)
        front_box((x, -16.184, 2.630),
                  (0.070, 0.233, 1.240), TRIM, 0.6, 0.014, 1)
        front_box((x, -15.949, 2.623),
                  (w-0.011, 0.038, 1.250), CAPWOOD, 1.0, 0.010, 1)

    side_posts = [-16.000, -15.130, -14.280, -13.430, -12.600]
    for s in (-1, 1):
        for i, y in enumerate(side_posts):
            if i == 0:
                continue
            side_box((s*2.15, y, 2.622),
                     (0.101, 0.089, 1.280), CREAM, 0.8, 0.011, 1)
            side_box((s*2.200, y-0.040, 2.610),
                     (0.029, 0.050, 1.225), OLD, 0.8, 0.007, 1)
            side_box((s*2.099, y, 2.620),
                     (0.027, 0.078, 1.229), CAPWOOD, 1.0, 0.008, 1)

    # Low coaming trim, kept below both walk-through thresholds.
    for s in (-1, 1):
        side_box((s*2.201, -14.30, 0.083),
                 (0.017, 3.245, 0.126), BLUE, 0.5)
    front_box((0, -16.051, 0.083),
              (4.12, 0.017, 0.126), BLUE, 0.5)


def windows():
    # Aperture coordinates are the boundaries of the old clear openings.
    # All layers lie outside those boundaries. No window infill is created.
    front_posts = [-2.16, -1.68, -0.73, 0.28, 1.38, 2.16]
    apertures = []
    for left, right in zip(front_posts[:-1], front_posts[1:]):
        lo, hi = left+0.075, right-0.075
        apertures.append((
            ((lo+hi)*0.5, -16.067, 2.625), X,
            hi-lo, 1.220, 0.059, 0.9
        ))

    side_gaps = [
        (-15.940, -15.195),
        (-15.085, -14.345),
        (-14.235, -13.495),
        (-13.385, -12.665)
    ]
    for s in (-1, 1):
        for lo, hi in side_gaps:
            apertures.append((
                (s*2.188, (lo+hi)*0.5, 2.600), Y*s,
                hi-lo, 1.150, 0.043, 1.0
            ))
    apertures.append((
        (1.345, -12.515, 2.475), -X,
        1.470, 1.310, 0.034, 1.0
    ))

    for center, u, w, h, protrusion, detail in apertures:
        n = u.cross(Z).normalized()
        # Heavy folded rubber throat, retaining strip and exposed seal.
        profile = [
            (0.0030, -0.056),
            (0.0400, -0.056),
            (0.0400, protrusion-0.008),
            (0.0360, protrusion),
            (0.0180, protrusion),
            (0.0140, protrusion+0.005),
            (0.0055, protrusion+0.005),
            (0.0030, protrusion-0.003)
        ]
        frame(center, u, w, h, profile,
              [BLACK, OLD, STEEL, TRIM, BLACK, BLACK, BLACK, BLACK],
              0.006, 1+quality, detail)

        c = vec(center)
        for side in (-1, 1):
            for zsign in (-1, 1):
                p = (c + u*(side*(w*0.5+0.026)) +
                     Z*(zsign*(h*0.5-0.055)) + n*protrusion)
                bolt(p, n, 0.0090, 0.0070, STEEL, detail, 0)
            p = c + u*(side*(w*0.5+0.026)) + n*protrusion
            bolt(p, n, 0.0090, 0.0070, STEEL, detail, 1)
            for fraction in (-0.30, 0.30):
                p = (c + u*(w*fraction) +
                     Z*(side*(h*0.5+0.026)) + n*protrusion)
                bolt(p, n, 0.0085, 0.0065, STEEL, detail, 2)

    # Three parked wiper systems. Gearboxes are behind the brow, with
    # the blades carried on the mullions, leaving the clear lights free.
    systems = [(-1.34, -1.68), (0.18, 0.28), (1.79, 2.16)]
    for motor_x, post_x in systems:
        front_box((motor_x, -16.194, 3.299),
                  (0.307, 0.156, 0.113), IRON, 0.5, 0.031, 2)
        front_box((motor_x, -16.268, 3.302),
                  (0.266, 0.023, 0.085), OLD, 0.5, 0.021, 1)
        for dx in (-0.106, 0.106):
            bolt((motor_x+dx, -16.280, 3.302), -Y,
                 0.010, 0.008, STEEL, 0.5, 2)
        rod((motor_x, -16.282, 3.263),
            (post_x, -16.289, 3.263), 0.013, IRON, 0.5, 6)
        cylinder((post_x, -16.301, 3.226), Y,
                 0.044, 0.030, STEEL, 0.8, 8)
        front_box((post_x, -16.311, 2.697),
                  (0.018, 0.018, 1.056), IRON, 0.8)
        front_box((post_x+0.017, -16.314, 2.572),
                  (0.018, 0.020, 0.880), BLACK, 0.8)
        for z in (2.284, 2.874):
            front_box((post_x+0.006, -16.310, z),
                      (0.047, 0.021, 0.021), STEEL, 0.8)


# ---------------------------------------------------------------------------
# Interior
# ---------------------------------------------------------------------------

def interior():
    # Inset boards with a dark backing visible through their real joints.
    for s in (-1, 1):
        side_box((s*2.096, -14.282, 1.503),
                 (0.017, 3.274, 0.847), WOOD2, 1.0)
        y0, y1 = -15.904, -12.654
        count = 9
        pitch = (y1-y0)/count
        for i in range(count):
            y = y0+(i+0.5)*pitch
            mat = WOOD2 if (i*3+(1 if s > 0 else 0)) % 7 == 0 else WOOD
            side_box((s*2.085, y, 1.505),
                     (0.014, pitch-0.004, 0.826), mat, 1.0)
        for z, size, m in (
            (1.143, (0.036, 3.275, 0.124), WOOD2),
            (1.199, (0.038, 3.271, 0.024), BRASS),
            (1.884, (0.054, 3.293, 0.080), CAPWOOD),
            (1.933, (0.071, 3.299, 0.033), CAPWOOD)
        ):
            side_box((s*2.075, -14.279, z), size, m, 1.0)

    front_box((0, -15.944, 1.500),
              (4.136, 0.022, 0.855), WOOD2, 1.0)
    for i in range(11):
        pitch = 4.126/11
        x = -2.063+(i+0.5)*pitch
        front_box((x, -15.928, 1.507),
                  (pitch-0.004, 0.017, 0.830),
                  WOOD if i not in (2, 7, 9) else WOOD2, 1.0)
    for z, h, d, m in (
        (1.144, 0.124, 0.039, WOOD2),
        (1.199, 0.023, 0.041, BRASS),
        (1.888, 0.085, 0.063, CAPWOOD),
        (1.940, 0.032, 0.085, CAPWOOD)
    ):
        front_box((0, -15.917, z), (4.164, d, h), m, 1.0)

    # After lining and the interior reveal of the remaining after light.
    for i in range(4):
        pitch = 1.448/4
        front_box((0.619+(i+0.5)*pitch, -12.608, 1.440),
                  (pitch-0.004, 0.029, 0.684),
                  WOOD if i != 1 else WOOD2, 1.0)
    front_box((1.346, -12.621, 1.779),
              (1.459, 0.061, 0.061), CAPWOOD, 1.0)
    front_box((1.344, -12.615, 1.139),
              (1.456, 0.044, 0.111), WOOD2, 1.0)
    for x, w in ((-2.002, 0.174), (-0.690, 0.299),
                 (0.570, 0.068), (2.119, 0.067)):
        front_box((x, -12.608, 2.124),
                  (w, 0.022, 2.066), WOOD, 1.0)

    # Worn interior grab handles, with bronze root sockets.
    for s in (-1, 1):
        for y in (-15.38, -13.08):
            path = [
                (s*2.084, y, 1.335),
                (s*2.024, y, 1.335),
                (s*2.024, y, 1.757),
                (s*2.084, y, 1.757)
            ]
            tube(rounded_path(path, 0.050, 2), 0.0155, BRASS,
                 1.0, 6+2*quality, Y)
            for z in (1.335, 1.757):
                cylinder((s*2.072, y, z), X, 0.026, 0.031,
                         BRASS, 1.0, 8)

    # Deckhead lining and internal frames remain inside the old roof depth.
    box((0, -14.301, 3.253),
        (4.211, 3.510, 0.022), CEILING, 0.3, 0.051, 2)
    for y in (-15.915, -15.132, -14.280, -13.430, -12.654):
        box((0, y, 3.244), (4.199, 0.078, 0.023),
            CEILING, 0.5)
        box((0, y, 3.235), (4.193, 0.111, 0.012),
            OLD, 0.5)
    for x in (-1.37, 0.0, 1.37):
        box((x, -14.30, 3.249), (0.043, 3.429, 0.021),
            CEILING, 0.3)


# ---------------------------------------------------------------------------
# Doorways and stairs
# ---------------------------------------------------------------------------

def doors():
    openings = [(-1.90, -0.85), (-0.53, 0.53)]
    for index, (lo, hi) in enumerate(openings):
        mid = (lo+hi)*0.5
        width = hi-lo
        # The standing surface stops exactly at 1.08 m.
        box((mid, -12.540, 1.062),
            (width, 0.168, 0.036), STEEL, 1.0)
        box((mid, -12.483, 1.073),
            (width-0.018, 0.044, 0.014), BRIGHT, 1.0)
        for x, s in ((lo, -1), (hi, 1)):
            # Coaming return, seal, pressure strip and receiving channel.
            front_box((x+s*0.022, -12.491, 2.105),
                      (0.044, 0.037, 2.050), OLD, 1.0)
            front_box((x+s*0.0075, -12.469, 2.105),
                      (0.015, 0.014, 2.050), BLACK, 1.0)
            front_box((x+s*0.029, -12.468, 2.109),
                      (0.023, 0.012, 2.042), STEEL, 1.0)
            for z in (1.213, 1.770, 2.352, 2.991):
                bolt((x+s*0.028, -12.462, z), Y,
                     0.008, 0.007, STEEL, 1.0, 1)
        front_box((mid, -12.486, 3.157),
                  (width+0.079, 0.048, 0.054), OLD, 0.8)
        front_box((mid, -12.459, 3.138),
                  (width+0.023, 0.012, 0.016), BLACK, 0.8)

        # Fixed hinge barrels and leaves on the outer jamb.
        hinge_x = lo-0.063
        for z in (1.350, 2.078, 2.840):
            front_box((hinge_x, -12.479, z),
                      (0.085, 0.041, 0.123), OLD, 1.0, 0.015, 1)
            cylinder((hinge_x, -12.450, z), Z,
                     0.133, 0.021, STEEL, 1.0, 8)
            for dz in (-0.048, 0.048):
                cylinder((hinge_x, -12.450, z+dz), Z,
                         0.024, 0.025, IRON, 1.0, 8)
            for dz in (-0.035, 0.035):
                bolt((hinge_x-0.027, -12.456, z+dz), Y,
                     0.009, 0.008, BRIGHT, 1.0, 2)

        # The dogs are parked vertically on the receiving jamb.
        # Their entire swept silhouettes remain outside the doorway.
        x = hi+0.037
        for i, z in enumerate((1.403, 2.122, 2.871)):
            front_box((x, -12.478, z),
                      (0.066, 0.038, 0.131), IRON, 1.0, 0.012, 1)
            cylinder((x, -12.450, z), Y,
                     0.034, 0.027, STEEL, 1.0, 8)
            direction = 1 if i != 1 else -1
            front_box((x, -12.430, z+direction*0.055),
                      (0.024, 0.023, 0.136), STEEL, 1.0, 0.009, 1)
            cylinder((x, -12.425, z), Y,
                     0.016, 0.014, BRASS, 1.0, 6)
            cylinder((x, -12.429, z+direction*0.107), X,
                     0.044, 0.015, IRON, 1.0, 6)

    # Aft weather-protected work lamps on the lintels.
    for x in (0.45, -1.72):
        front_box((x, -12.427, 3.080),
                  (0.320, 0.161, 0.126), OLD, 0.5, 0.025, 2)
        front_box((x, -12.339, 3.083),
                  (0.268, 0.019, 0.088), IRON, 0.5, 0.014, 1)
        front_box((x, -12.327, 3.083),
                  (0.234, 0.012, 0.064), LENS, 0.5, 0.009, 1)


def stairs():
    flight_centres = (0.0, -1.38)
    nosing_y = [-10.840, -11.190, -11.540, -11.890, -12.240]
    tread_z = [0.180, 0.360, 0.540, 0.720, 0.900]

    for xc in flight_centres:
        for i, (y, z) in enumerate(zip(nosing_y, tread_z)):
            front = y+0.035
            back = front-0.350
            previous = 0.0 if i == 0 else tread_z[i-1]

            # Closed steel stair foundation with a true horizontal top.
            box((xc, (front+back)*0.5, (z-0.018)*0.5),
                (1.074, 0.350, z-0.018),
                GREEN, 0.5, ends=(OLD, GREEN))
            front_box((xc, front-0.009, (previous+z-0.018)*0.5),
                      (1.072, 0.022, z-0.018-previous),
                      OLD, 1.0)
            box((xc, (back+front-0.064)*0.5, z-0.011),
                (1.070, 0.286, 0.022), GRIT, 1.0)
            # Rounded-over, exposed steel wear strip. Its top is the
            # exact original walking elevation, including the last step.
            profile = [
                (-0.035, -0.015), (0.027, -0.015),
                (0.035, -0.011), (0.035, -0.005),
                (0.030, 0.000), (-0.035, 0.000)
            ]
            prism((xc, y, z), profile, 1.070,
                  BRIGHT, 1.0, Y, Z, True)
            for sign in (-1, 1):
                bolt((xc+sign*0.465, front+0.002,
                      previous+(z-previous)*0.48),
                     Y, 0.010, 0.008, STEEL, 1.0, 1)

        # Final riser to the raised wheelhouse floor.
        front_box((xc, -12.544, 0.989),
                  (1.075, 0.029, 0.178), GREEN, 1.0)

    # Individual sloped cheek plates follow the old stringer positions.
    for x in (0.57, -0.57, -0.81, -1.95):
        outline = [
            (-10.790, 0.000), (-10.790, 0.252),
            (-12.528, 1.126), (-12.548, 1.126),
            (-12.548, 0.000)
        ]
        prism((x, 0, 0), outline, 0.039, OLD, 1.0, Y, Z)
        beam((x, -10.823, 0.226), (x, -12.533, 1.093),
             0.046, 0.040, GREEN, 1.0, X)

        top_path = [
            (x, -10.795, 0.032),
            (x, -10.795, 1.106),
            (x, -10.864, 1.180),
            (x, -12.438, 1.980),
            (x, -12.514, 1.980),
            (x, -12.514, 1.080)
        ]
        tube(rounded_path(top_path, 0.067, 2+quality),
             0.0230, BRIGHT, 1.0, 6+2*quality, X)
        rod((x, -11.670, 0.645), (x, -11.670, 1.592),
            0.0185, STEEL, 1.0, 6+2*quality)
        beam((x, -10.804, 0.554), (x, -12.514, 1.423),
             0.031, 0.032, OLD, 1.0, X)
        for y, z in ((-10.795, 0.064), (-11.670, 0.655),
                     (-12.514, 1.107)):
            cylinder((x, y, z), Z, 0.055, 0.025,
                     STEEL, 1.0, 8)
        for y, z in ((-10.935, 0.176), (-11.626, 0.525),
                     (-12.353, 0.901)):
            normal = X if x in (0.57, -0.81) else -X
            bolt((x+normal.x*0.020, y, z), normal,
                 0.013, 0.009, STEEL, 1.0, 1)


# ---------------------------------------------------------------------------
# External rails, ventilation and fittings
# ---------------------------------------------------------------------------

def exterior():
    # Side handrails with welded supports and split collars.
    for s in (-1, 1):
        x = s*2.228
        for z, radius, mat in (
            (1.120, 0.0145, OLD),
            (1.240, 0.0170, BRIGHT),
            (1.850, 0.0155, STEEL)
        ):
            path = [
                (s*2.194, -12.584, z),
                (x, -12.584, z),
                (x, -16.095, z),
                (s*2.190, -16.095, z)
            ]
            tube(rounded_path(path, 0.032, 2), radius,
                 mat, 1.0, 6+2*quality, Z)
        side_box((s*2.211, -14.310, 1.159),
                 (0.063, 3.601, 0.046), TRIM, 1.0)
        for y in (-12.770, -13.510, -14.350, -15.205, -15.908):
            for z in (1.240, 1.850):
                side_box((s*2.214, y, z-0.017),
                         (0.042, 0.041, 0.056), OLD, 1.0, 0.007, 1)
                cylinder((x, y, z), Y, 0.034, 0.0205,
                         STEEL, 1.0, 8)
                bolt((s*2.235, y, z-0.024),
                     X*s, 0.0085, 0.008, BRIGHT, 1.0, 2)

    front_box((0, -16.078, 1.875),
              (4.356, 0.047, 0.056), TRIM, 1.0)
    for s in (-1, 1):
        path = [
            (s*1.970, -16.060, 1.205),
            (s*1.970, -16.160, 1.205),
            (s*1.970, -16.160, 1.850),
            (s*1.570, -16.160, 1.850),
            (s*1.570, -16.060, 1.850)
        ]
        # The two bends lie in different planes and use overlapping
        # sockets at the change of plane.
        tube(rounded_path(path[:3], 0.060, 3),
             0.022, BRIGHT, 1.0, 6+2*quality, X)
        tube(rounded_path(path[2:], 0.060, 3),
             0.022, BRIGHT, 1.0, 6+2*quality, Z)
        cylinder(path[2], Z, 0.049, 0.025, STEEL, 1.0, 8)
        for p in (path[0], path[-1]):
            cylinder(p, Y, 0.034, 0.042, OLD, 1.0, 8)

    # Four low-level intake casings. Blades are folded, solid sections.
    for s in (-1, 1):
        for y in (-12.870, -15.770):
            side_box((s*2.209, y, 0.640),
                     (0.035, 0.478, 0.485), OLD, 0.8, 0.031, 2)
            side_box((s*2.228, y, 0.651),
                     (0.012, 0.433, 0.418), DARK, 0.8, 0.015, 1)
            for z in (0.480, 0.540, 0.600, 0.660,
                      0.720, 0.780, 0.840):
                outline = [
                    (s*2.229, z+0.014), (s*2.254, z+0.005),
                    (s*2.258, z-0.009), (s*2.250, z-0.012),
                    (s*2.226, z-0.001)
                ]
                prism((0, y, 0), outline, 0.427,
                      TRIM, 0.8, X, Z)
            for dy in (-0.208, 0.208):
                for dz in (-0.207, 0.207):
                    bolt((s*2.228, y+dy, 0.640+dz),
                         X*s, 0.009, 0.007, STEEL, 0.8, 1)

    # Forward welded access covers. Their broad faces remain unmarked.
    for x in (-0.82, 0.82):
        front_box((x, -16.079, 1.580),
                  (0.840, 0.069, 0.340), OLD, 0.8, 0.043, 2)
        front_box((x, -16.115, 1.580),
                  (0.786, 0.012, 0.288), TRIM, 0.8, 0.029, 2)
        for dx in (-0.351, 0.351):
            for dz in (-0.112, 0.112):
                bolt((x+dx, -16.122, 1.580+dz),
                     -Y, 0.012, 0.010, STEEL, 0.8, 1)


def aft_stations():
    # Fixed circular backing shields and formed retaining cradles on the
    # original after-quarter posts. There is no detachable buoy or rope.
    for s in (-1, 1):
        cx, cy, cz = s*2.510, -12.260, 1.360
        rod((s*2.500, -12.330, 0.286),
            (s*2.500, -12.330, 1.590),
            0.029, OLD, 0.8, 8+2*quality)
        # Gusseted connections to the rounded house corner.
        for z in (0.485, 1.172):
            rod((s*2.188, -12.600, z),
                (s*2.500, -12.330, z),
                0.023, STEEL, 0.8, 8)
            cylinder((s*2.500, -12.330, z), Z,
                     0.059, 0.035, OLD, 0.8, 8)
        cylinder((cx, cy, cz), Y, 0.019, 0.379,
                 TRIM, 0.8, 20+4*quality)
        cylinder((cx, cy-0.037, cz), Y, 0.063, 0.055,
                 STEEL, 0.5, 8)

        # Curved, pressed-steel quadrant guards and retaining lugs.
        for side in (-1, 1):
            angle0 = -1.070 if side > 0 else PI-1.070
            angle1 = 1.070 if side > 0 else PI+1.070
            outline = arc_points(0, 0, 0.364, angle0, angle1, 6+quality)
            outline += arc_points(0, 0, 0.257, angle1, angle0, 6+quality)
            prism((cx, cy+0.028, cz), outline, 0.078,
                  RED, 0.8, X, Z, True)
            for a in (angle0, angle1):
                x, z = cx+0.307*math.cos(a), cz+0.307*math.sin(a)
                front_box((x, cy+0.030, z),
                          (0.073, 0.112, 0.084),
                          STEEL, 0.8, 0.016, 1)
                bolt((x, cy+0.086, z), Y,
                     0.012, 0.010, IRON, 0.8, 1)

        for dz in (-0.288, 0.288):
            front_box((cx, cy+0.026, cz+dz),
                      (0.123, 0.104, 0.073), OLD, 0.8, 0.016, 1)
            for dx in (-0.038, 0.038):
                bolt((cx+dx, cy+0.079, cz+dz),
                     Y, 0.010, 0.008, STEEL, 0.8, 2)
        for dx in (-0.290, 0.290):
            cylinder((cx+dx, cy+0.036, cz), Y,
                     0.112, 0.051, OLD, 0.8, 8)


# ---------------------------------------------------------------------------
# Roof, rolled edges, gutters and fixed equipment
# ---------------------------------------------------------------------------

def roof():
    # Shallow transverse crown over the old roof slab.
    # The XZ polygon is extruded along the ship's longitudinal axis.
    bottom = 3.250
    outline = [(-2.330, bottom), (2.330, bottom), (2.330, 3.401)]
    segments = 10+2*quality
    for i in range(segments+1):
        x = 2.330-4.660*i/segments
        z = 3.423+0.026*(1.0-(x/2.330)**2)
        outline.append((x, z))
    prism((0, -14.330, 0), outline, 3.900,
          TRIM, 0.3, X, Z, False)

    # Steel fascia and a projecting storm brow.
    front_box((0, -16.310, 3.340),
              (4.780, 0.290, 0.210), CREAM, 0.5, 0.029, 2)
    front_box((0, -16.410, 3.450),
              (4.829, 0.159, 0.030), TRIM, 0.5, 0.011, 1)
    rod((-2.406, -16.482, 3.451), (2.406, -16.482, 3.451),
        0.014, OLD, 0.5, 8)
    front_box((0, -16.450, 3.259),
              (4.724, 0.016, 0.041), OLD, 0.5)
    front_box((0, -12.392, 3.338),
              (4.672, 0.034, 0.160), OLD, 0.5)

    for s in (-1, 1):
        side_box((s*2.330, -14.330, 3.330),
                 (0.079, 3.960, 0.170), CREAM, 0.5)
        # Open gutter section with a rolled lip and folded drip return.
        section = [
            (s*2.303, 3.426), (s*2.355, 3.426),
            (s*2.355, 3.442), (s*2.375, 3.442),
            (s*2.375, 3.402), (s*2.303, 3.402)
        ]
        prism((0, -14.330, 0), section, 3.958,
              OLD, 0.5, X, Z)
        rod((s*2.367, -16.304, 3.444),
            (s*2.367, -12.356, 3.444),
            0.011, STEEL, 0.5, 8)
        side_box((s*2.364, -14.330, 3.262),
                 (0.016, 3.899, 0.032), OLD, 0.5)

        # Short open-ended scuppers, finished with a dark inset.
        for y in (-12.455, -16.190):
            cylinder((s*2.349, y, 3.282), Z,
                     0.187, 0.028, OLD, 0.5, 8)
            cylinder((s*2.349, y, 3.188), Z,
                     0.009, 0.020, DARK, 0.5, 8)

        for y in (-12.594, -13.399, -14.300, -15.202, -16.120):
            rod((s*2.210, y, 3.417), (s*2.210, y, 3.728),
                0.019, STEEL, 0.3, 6+2*quality)
            cylinder((s*2.210, y, 3.440), Z,
                     0.035, 0.037, OLD, 0.3, 8)

    # Two continuous guard courses around the roof perimeter.
    for z in (3.458, 3.720):
        path = [
            (-2.210, -12.594, z),
            (-2.210, -16.115, z),
            (2.210, -16.115, z),
            (2.210, -12.594, z)
        ]
        tube(rounded_path(path, 0.105, 3),
             0.015, STEEL, 0.3, 6+2*quality, Z)
        rod((-2.210, -12.594, z), (2.210, -12.594, z),
            0.015, STEEL, 0.3, 6+2*quality)

    # Intermediate supports prevent long unsupported forward spans.
    for x in (-1.115, 0.0, 1.115):
        rod((x, -16.115, 3.424), (x, -16.115, 3.722),
            0.016, STEEL, 0.3, 6+2*quality)
        cylinder((x, -16.115, 3.445), Z,
                 0.035, 0.032, OLD, 0.3, 8)


def rooftop_equipment():
    for s in (-1, 1):
        x = s*1.580
        # Horizontal weatherproof canisters with pressed ends, seam
        # flanges, two retaining hoops and shaped steel saddles.
        profile = [
            (-0.670, 0.195),
            (-0.654, 0.228),
            (-0.625, 0.259),
            (-0.579, 0.277),
            (-0.335, 0.280),
            (-0.311, 0.280),
            (-0.309, 0.290),
            (-0.271, 0.290),
            (-0.269, 0.280),
            (-0.054, 0.280),
            (-0.051, 0.286),
            (0.051, 0.286),
            (0.054, 0.280),
            (0.269, 0.280),
            (0.271, 0.290),
            (0.309, 0.290),
            (0.311, 0.280),
            (0.579, 0.277),
            (0.625, 0.259),
            (0.654, 0.228),
            (0.670, 0.195)
        ]
        strip_mats = {
            5: STEEL, 6: STEEL, 7: STEEL,
            9: OLD, 10: OLD, 11: OLD,
            13: STEEL, 14: STEEL, 15: STEEL
        }
        lathe((x, -14.230, 3.790), Y, profile, CASING, 0.3,
              12+4*quality, strip_mats, (TRIM, TRIM))

        for y in (-14.560, -13.900):
            saddle = [
                (-0.340, 0.000), (0.340, 0.000),
                (0.340, 0.144), (0.249, 0.144),
                (0.189, 0.092), (0.109, 0.054),
                (0.000, 0.040), (-0.109, 0.054),
                (-0.189, 0.092), (-0.249, 0.144),
                (-0.340, 0.144)
            ]
            prism((x, y, 3.426), saddle, 0.049,
                  OLD, 0.3, X, Z)
            box((x, y, 3.445), (0.681, 0.083, 0.029),
                STEEL, 0.3)
            for dx in (-0.306, 0.306):
                bolt((x+dx, y, 3.461), Z,
                     0.014, 0.012, IRON, 0.3, 2)
        for y in (-14.520, -13.940):
            front_box((x+s*0.199, y, 3.595),
                      (0.077, 0.068, 0.067), STEEL, 0.3, 0.010, 1)

        # Tall tapered aerial staves at the after corners.
        ax, ay = s*2.230, -12.750
        box((ax, ay, 3.471), (0.117, 0.167, 0.052),
            OLD, 0.3, 0.014, 1)
        lathe((ax, ay, 3.480), Z,
              [(0.000, 0.036), (0.145, 0.036),
               (0.182, 0.026), (0.505, 0.023),
               (2.094, 0.011), (2.120, 0.008)],
              BUFF, 0.2, 6+2*quality,
              {0: STEEL, 1: STEEL, 2: OLD})
        for z in (3.547, 3.628):
            cylinder((ax, ay, z), Z, 0.025, 0.044,
                     IRON, 0.3, 8)
        beam((s*2.216, -12.918, 3.443),
             (ax, ay, 3.660), 0.027, 0.029, STEEL, 0.3, X)

        # Side-mounted weatherproof ventilation heads.
        side_box((s*2.210, -15.640, 3.570),
                 (0.265, 0.450, 0.250), OLD, 0.3, 0.044, 2)
        lathe((s*2.335, -15.640, 3.570), X*s,
              [(-0.031, 0.095), (0.041, 0.095),
               (0.053, 0.085), (0.058, 0.073)],
              STEEL, 0.3, 10+2*quality,
              {1: OLD}, (STEEL, DARK))
        for dz in (-0.035, 0.0, 0.035):
            side_box((s*2.395, -15.640, 3.570+dz),
                     (0.012, 0.124, 0.010), OLD, 0.3)

        # Forward banks of five recessed work lights.
        front_box((s*1.630, -16.030, 3.590),
                  (0.660, 0.130, 0.180), IRON, 0.3, 0.025, 2)
        for dx in (-0.252, 0.252):
            box((s*1.630+dx, -16.028, 3.479),
                (0.044, 0.103, 0.104), STEEL, 0.3)
        for xx in (1.390, 1.510, 1.630, 1.750, 1.870):
            lathe((s*xx, -16.096, 3.590), -Y,
                  [(-0.008, 0.054), (0.014, 0.054),
                   (0.023, 0.045)],
                  STEEL, 0.3, 8+2*quality,
                  {1: IRON}, (IRON, LENS))

    # Three separate brow-mounted utility lamps with steel hoods.
    for x in (-1.840, 0.0, 1.840):
        front_box((x, -15.900, 3.530),
                  (0.330, 0.180, 0.200), OLD, 0.3, 0.025, 2)
        front_box((x, -15.999, 3.530),
                  (0.288, 0.029, 0.148), IRON, 0.3, 0.016, 1)
        front_box((x, -16.017, 3.530),
                  (0.249, 0.012, 0.112), LENS, 0.3, 0.013, 1)
        box((x, -15.936, 3.628),
            (0.350, 0.210, 0.021), TRIM, 0.3, 0.009, 1)


# ---------------------------------------------------------------------------
# Adaptive tessellation and hardware allocation
# ---------------------------------------------------------------------------

def build(level):
    global quality
    quality = level
    reset_geometry()
    lower_house()
    windows()
    interior()
    doors()
    stairs()
    exterior()
    aft_stations()
    roof()
    rooftop_equipment()


# Preserve the structural geometry at every level. The higher levels add
# radial resolution to rails, canisters, gaskets and rolled edges.
for level in (3, 2, 1, 0):
    build(level)
    essential_cost = sum(
        20 for item in fasteners if item[0] == 0
    )
    if triangle_count + essential_cost <= LIMIT:
        break

if triangle_count > LIMIT:
    raise RuntimeError("Structural geometry exceeds the triangle allowance")

# Fasteners are allocated in order of proximity and visual importance.
# Distribute optional hardware across the vessel instead of concentrating
# it on whichever side happened to be constructed first.
rng = random.Random(186061)
queue = [(entry[0], rng.random(), entry) for entry in fasteners]
queue.sort(key=lambda item: (item[0], item[1]))
placed = []

for priority, key, entry in queue:
    _, p, normal, r, length, m, detail = entry
    p, normal = vec(p), vec(normal).normalized()
    if triangle_count + 20 > LIMIT:
        break
    rod(p-normal*0.0025, p+normal*length, r, m, detail, 6)
    placed.append(entry)

# Washers are separate solid stamped discs beneath the larger bolt heads.
# Their construction is budgeted independently from the required bolts.
for priority, p, normal, r, length, m, detail in sorted(
        placed, key=lambda e: (e[0], -e[3])):
    if triangle_count + 28 > LIMIT:
        break
    p, normal = vec(p), vec(normal).normalized()
    rod(p-normal*0.0015, p+normal*0.0026,
        r*1.39, IRON if m == STEEL else STEEL, detail, 8)

# Remaining budget goes to physically attached interior fasteners and
# roof fascia rivets. Wear, scratches and fine seams remain shader work.
reserve = []
for s in (-1, 1):
    for i in range(9):
        y = -15.904+(i+0.5)*(3.250/9)
        for z in (1.237, 1.829):
            reserve.append(((s*2.078, y, z), -X*s,
                            0.0058, 0.0035, BRASS, 1.0))
    for i in range(13):
        y = -16.125+i*0.298
        reserve.append(((s*2.370, y, 3.315), X*s,
                        0.0092, 0.0065, STEEL, 0.5))
for i in range(15):
    x = -2.185+i*(4.370/14)
    reserve.append(((x, -16.456, 3.303), -Y,
                    0.0090, 0.007, STEEL, 0.5))
for i in range(11):
    x = -2.063+(i+0.5)*(4.126/11)
    for z in (1.235, 1.824):
        reserve.append(((x, -15.919, z), Y,
                        0.0058, 0.0035, BRASS, 1.0))

rng.shuffle(reserve)
for p, n, r, length, m, d in reserve:
    if triangle_count + 20 > LIMIT:
        break
    p, n = vec(p), vec(n).normalized()
    rod(p-n*0.002, p+n*length, r, m, d, 6)

assert triangle_count <= LIMIT

# ---------------------------------------------------------------------------
# Single mesh, one object, one shared set of material slots.
# No UV layer, scene changes, operators, modifiers or external data.
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(V, [], F)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

mesh.polygons.foreach_set("material_index", FM)
mesh.polygons.foreach_set("use_smooth", FS)

detail_attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
detail_attr.data.foreach_set("value", FD)

stock_attr = mesh.attributes.new(
    name="stock", type='FLOAT_VECTOR', domain='POINT')
stock_attr.data.foreach_set("vector", [a for p in STOCK for a in p])
half_attr = mesh.attributes.new(
    name="stock_half", type='FLOAT_VECTOR', domain='POINT')
half_attr.data.foreach_set("vector", [a for p in HALF for a in p])

# Every manufactured component is a closed shell. Recalculate independently
# connected shells to guard against reversed winding on mirrored fittings.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Preserve rolled and cylindrical surfaces while keeping plate corners,
# hex heads, flat cut ends and folded profiles crisp.
sharp_limit = math.radians(51.0)
for edge in bm.edges:
    if len(edge.link_faces) != 2:
        edge.smooth = False
        continue
    f0, f1 = edge.link_faces
    if not f0.smooth or not f1.smooth:
        edge.smooth = False
    else:
        edge.smooth = edge.calc_face_angle(0.0) < sharp_limit

bm.to_mesh(mesh)
bm.free()
mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

actual_triangles = len(mesh.loop_triangles)
if actual_triangles > LIMIT:
    raise RuntimeError("Final mesh exceeds 30,000 triangles")

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
