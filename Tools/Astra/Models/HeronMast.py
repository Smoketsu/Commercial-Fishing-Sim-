import bpy
import bmesh
import mathutils
import math
import random

random.seed(18609)

V = mathutils.Vector
X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))
TAU = math.tau
MY = -13.15

# All coordinates remain in the vessel's original reference frame.
vertices = []
faces = []
face_materials = []
face_details = []
face_smooth = []
vertex_wear = []
sharp_edges = set()
materials = []
triangle_count = 0


# ---------------------------------------------------------------------------
# Procedural marine finishes. All spatial textures use object coordinates.
# ---------------------------------------------------------------------------

def material(name, color, metallic, roughness, kind='paint', seed=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(typ, x, y):
        n = nodes.new(typ)
        n.location = (x, y)
        return n

    def connect(value, socket):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = tuple(value)
        else:
            links.new(value, socket)

    def mathnode(operation, a, b, x=0, y=0, clamp=False):
        n = node('ShaderNodeMath', x, y)
        n.operation = operation
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        n.use_clamp = clamp
        return n.outputs[0]

    def mix(a, b, fac, x, y):
        n = node('ShaderNodeMixRGB', x, y)
        n.blend_type = 'MIX'
        connect(fac, n.inputs[0])
        connect(a, n.inputs[1])
        connect(b, n.inputs[2])
        return n.outputs[0]

    def rgba(c):
        return tuple(c) + (1.0,)

    def tint(c, f):
        return rgba(tuple(min(1.0, max(0.0, a * f)) for a in c))

    def remap(value, lo, hi, outlo, outhi, x, y):
        n = node('ShaderNodeMapRange', x, y)
        n.clamp = True
        n.inputs['From Min'].default_value = lo
        n.inputs['From Max'].default_value = hi
        n.inputs['To Min'].default_value = outlo
        n.inputs['To Max'].default_value = outhi
        connect(value, n.inputs['Value'])
        return n.outputs['Result']

    def noise(vector, scale, detail, rough, x, y):
        n = node('ShaderNodeTexNoise', x, y)
        n.noise_dimensions = '3D'
        connect(vector, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return n.outputs['Fac']

    def vector_math(op, a, b, x, y):
        n = node('ShaderNodeVectorMath', x, y)
        n.operation = op
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        return n.outputs['Vector']

    out = node('ShaderNodeOutputMaterial', 1510, 160)
    shader = node('ShaderNodeBsdfPrincipled', 1230, 160)
    links.new(shader.outputs['BSDF'], out.inputs['Surface'])

    coord = node('ShaderNodeTexCoord', -1700, 300)
    rng = random.Random(7141 + seed * 379)
    offset = tuple(rng.uniform(-24.0, 24.0) for _ in range(3))
    p = vector_math('ADD', coord.outputs['Object'], offset, -1480, 300)

    large = noise(p, 2.7, 4.0, 0.68, -1210, 650)
    medium = noise(p, 17.0, 5.0, 0.72, -1210, 360)
    fine = noise(p, 125.0, 3.5, 0.72, -1210, 70)
    grain = noise(p, 540.0, 2.0, 0.65, -1210, -195)
    stretched = vector_math('MULTIPLY', p, (5.8, 5.8, 0.36),
                            -1450, -470)
    streak = noise(stretched, 8.0, 4.0, 0.72, -1210, -470)

    attr = node('ShaderNodeAttribute', -1200, -730)
    attr.attribute_name = 'edge_wear'
    wear = attr.outputs['Fac']

    mottling = remap(large, 0.25, 0.74, 0.0, 1.0, -930, 680)
    base = mix(tint(color, 0.76), tint(color, 1.15),
               mottling, -690, 670)

    variation = remap(medium, 0.32, 0.68, 0.02, 0.22, -920, 465)
    base = mix(base, tint(color, 1.30), variation, -440, 650)

    metal_value = metallic
    rough_value = mathnode('ADD', roughness,
                           remap(medium, 0.23, 0.77, -0.095, 0.115,
                                 -550, -210),
                           485, -230, True)
    height = mathnode('ADD',
                      mathnode('MULTIPLY', fine, 0.58, -310, -540),
                      mathnode('MULTIPLY', grain, 0.42, -310, -655),
                      20, -575)

    if kind in {'paint', 'white', 'deck'}:
        # Separate layers for oxidised undercoat, bright rubbed steel,
        # vertical rust wash, salt bloom and weathered exterior enamel.
        patch = remap(large, 0.569, 0.605, 0.0, 0.40, -720, 890)
        base = mix(base, tint(color, 0.84), patch, -210, 790)

        edge_strength = mathnode('MULTIPLY', wear, 0.285, -895, -40)
        chips = mathnode('ADD',
                         mathnode('MULTIPLY', medium, 0.49, -900, 250),
                         mathnode('MULTIPLY', fine, 0.51, -900, 115),
                         -650, 195)
        chips = mathnode('ADD', chips, edge_strength, -445, 195)

        threshold = 0.695 if kind == 'paint' else 0.727
        primer = remap(chips, threshold - 0.045, threshold,
                       0.0, 1.0, -210, 290)
        exposed = remap(chips, threshold + 0.014, threshold + 0.052,
                        0.0, 1.0, -210, 140)

        base = mix(base, (0.135, 0.058, 0.027, 1.0),
                   primer, 45, 650)

        oxide = mix((0.046, 0.017, 0.008, 1.0),
                    (0.265, 0.079, 0.022, 1.0),
                    remap(fine, 0.28, 0.73, 0.0, 1.0, -130, 30),
                    55, 420)
        rubbed = remap(medium, 0.57, 0.73, 0.0, 0.86, 65, 175)
        exposed_color = mix(oxide, (0.245, 0.252, 0.235, 1.0),
                            rubbed, 260, 455)
        base = mix(base, exposed_color, exposed, 470, 650)

        rust_run = remap(streak, 0.525, 0.735, 0.0, 0.43, -490, -355)
        rust_run = mathnode('MULTIPLY', rust_run,
                            mathnode('ADD', 0.23, wear, -290, -360),
                            30, -320, True)
        base = mix(base, (0.160, 0.059, 0.023, 1.0),
                   rust_run, 675, 630)

        salt_noise = mathnode('ADD',
                              mathnode('MULTIPLY', fine, 0.55, 0, 940),
                              mathnode('MULTIPLY', large, 0.45, 0, 830),
                              240, 870)
        salt = remap(salt_noise, 0.585, 0.715, 0.0, 0.25, 470, 875)
        base = mix(base, (0.69, 0.705, 0.644, 1.0),
                   salt, 895, 605)

        metal_value = mathnode(
            'ADD', metallic,
            mathnode('MULTIPLY', exposed,
                     mathnode('MULTIPLY', rubbed, 0.87, 330, 75),
                     545, 90), 750, 110, True)

        rough_value = mathnode('ADD', rough_value,
                               mathnode('MULTIPLY', primer, 0.13, 460, -90),
                               770, -190, True)
        height = mathnode('SUBTRACT', height,
                          mathnode('MULTIPLY', primer, 0.27, 350, -480),
                          650, -485)
        bump_strength = 0.32
        bump_distance = 0.0018

    elif kind in {'steel', 'galv', 'thread'}:
        tarnish = remap(streak, 0.44, 0.72, 0.0, 0.32, -550, 100)
        base = mix(base, (0.106, 0.084, 0.052, 1.0),
                   tarnish, -180, 465)
        polish = mathnode('MULTIPLY', wear, 0.60, -385, 0)
        base = mix(base, tint(color, 1.44), polish, 230, 440)
        rough_value = mathnode('SUBTRACT', rough_value,
                               mathnode('MULTIPLY', polish, 0.19, 400, -70),
                               690, -155, True)

        if kind == 'galv':
            salt = remap(fine, 0.56, 0.76, 0.0, 0.36, 110, 255)
            base = mix(base, (0.52, 0.55, 0.51, 1.0),
                       salt, 540, 420)

        if kind == 'thread':
            sep = node('ShaderNodeSeparateXYZ', -735, -890)
            connect(p, sep.inputs['Vector'])
            phase = mathnode('MULTIPLY', sep.outputs['Z'],
                             2390.0, -480, -890)
            ridge = mathnode('SINE', phase, 0.0, -265, -890)
            height = mathnode('ADD', height,
                              mathnode('MULTIPLY', ridge, 0.24, 0, -865),
                              360, -630)

        bump_strength = 0.24
        bump_distance = 0.00065

    elif kind == 'lens':
        sep = node('ShaderNodeSeparateXYZ', -760, -830)
        connect(p, sep.inputs['Vector'])
        phase = mathnode('MULTIPLY', sep.outputs['Z'],
                         655.0, -530, -830)
        ridge = mathnode('SINE', phase, 0.0, -310, -830)
        ribs = remap(ridge, -1.0, 1.0, 0.0, 0.36, -50, -795)
        base = mix(base, tint(color, 1.65), ribs, 380, 470)
        height = mathnode('ADD',
                          mathnode('MULTIPLY', height, 0.11, 30, -540),
                          mathnode('MULTIPLY', ridge, 0.34, 180, -750),
                          550, -565)
        bump_strength = 0.33
        bump_distance = 0.00125

    elif kind == 'wire':
        strand = vector_math('MULTIPLY', p, (31.0, 31.0, 3.1),
                             -780, -910)
        strand_noise = noise(strand, 12.0, 2.0, 0.6, -525, -950)
        base = mix(base, tint(color, 1.62),
                   remap(strand_noise, 0.36, 0.72, 0.0, 0.31,
                         -255, -910), 310, 400)
        height = mathnode('ADD', height, strand_noise, 420, -540)
        bump_strength = 0.25
        bump_distance = 0.00032

    else:
        grime = remap(fine, 0.42, 0.74, 0.0, 0.14, -350, 120)
        base = mix(base, (0.12, 0.13, 0.112, 1.0),
                   grime, 225, 515)
        bump_strength = 0.16
        bump_distance = 0.00048

    bump = node('ShaderNodeBump', 950, -365)
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_distance
    connect(height, bump.inputs['Height'])

    connect(base, shader.inputs['Base Color'])
    connect(metal_value, shader.inputs['Metallic'])
    connect(rough_value, shader.inputs['Roughness'])
    connect(bump.outputs['Normal'], shader.inputs['Normal'])

    materials.append(mat)
    return len(materials) - 1


BUFF = material('Aged buff ochre mast enamel',
                (0.365, 0.205, 0.088), 0.075, 0.47, 'paint', 1)
BUFF_LIGHT = material('Sun faded ochre fittings',
                      (0.428, 0.255, 0.115), 0.065, 0.49, 'paint', 2)
BUFF_DARK = material('Old brown oxide undercoat',
                     (0.238, 0.125, 0.052), 0.10, 0.53, 'paint', 3)
CREAM = material('Chalked ivory scanner and housings',
                 (0.681, 0.665, 0.558), 0.045, 0.43, 'white', 4)
CREAM_DARK = material('Weathered cream pedestal',
                      (0.482, 0.472, 0.393), 0.07, 0.49, 'white', 5)
STEEL = material('Hand polished marine stainless',
                 (0.371, 0.398, 0.395), 0.91, 0.285, 'steel', 6)
GALV = material('Salt oxidised galvanising',
                (0.268, 0.294, 0.284), 0.79, 0.45, 'galv', 7)
DARK_STEEL = material('Blackened steel and oily recesses',
                      (0.056, 0.065, 0.062), 0.68, 0.39, 'steel', 8)
WIRE = material('Weathered stainless wire rope',
                (0.223, 0.247, 0.242), 0.86, 0.34, 'wire', 9)
RUBBER = material('Aged black neoprene',
                  (0.015, 0.019, 0.018), 0.015, 0.59, 'rubber', 10)
CABLE = material('Salted charcoal cable jacket',
                 (0.025, 0.033, 0.032), 0.025, 0.51, 'rubber', 11)
RED = material('Deep red navigation optic',
               (0.336, 0.012, 0.008), 0.14, 0.205, 'lens', 12)
GREEN = material('Bottle green navigation optic',
                 (0.012, 0.196, 0.091), 0.13, 0.195, 'lens', 13)
CLEAR = material('Clouded clear navigation optic',
                 (0.529, 0.541, 0.440), 0.19, 0.235, 'lens', 14)
REFLECTOR = material('Unlit silvered worklight optic',
                     (0.371, 0.406, 0.392), 0.64, 0.215, 'steel', 15)
THREAD = material('Greased tensioning screws',
                  (0.215, 0.226, 0.211), 0.86, 0.36, 'thread', 16)
INNER = material('Dark oxidised horn interior',
                 (0.105, 0.109, 0.092), 0.58, 0.52, 'galv', 17)
DECK = material('Grey green mounting shoes',
                (0.124, 0.199, 0.166), 0.09, 0.53, 'deck', 18)


# ---------------------------------------------------------------------------
# Closed manifold component construction.
# ---------------------------------------------------------------------------

def vert(p, wear=0.0):
    vertices.append(tuple(p))
    vertex_wear.append(max(0.0, min(1.0, float(wear))))
    return len(vertices) - 1


def face(indices, mat, detail, smooth=False):
    global triangle_count
    indices = tuple(indices)
    if len(indices) < 3:
        raise ValueError('Invalid face')
    faces.append(indices)
    face_materials.append(mat)
    face_details.append(float(detail))
    face_smooth.append(bool(smooth))
    triangle_count += len(indices) - 2


def mark_ring(ring):
    for a, b in zip(ring, ring[1:] + ring[:1]):
        sharp_edges.add(tuple(sorted((a, b))))


def basis(axis, ref=None):
    d = V(axis).normalized()
    if ref is None:
        ref = Z if abs(d.z) < 0.91 else X
    u = V(ref) - d * V(ref).dot(d)
    if u.length_squared < 1.0e-12:
        ref = Y if abs(d.y) < 0.9 else X
        u = ref - d * ref.dot(d)
    u.normalize()
    v = d.cross(u).normalized()
    return u, v, d


def bridge(a, b, mat, detail, smooth=True):
    n = len(a)
    for j in range(n):
        k = (j + 1) % n
        face((a[j], a[k], b[k], b[j]), mat, detail, smooth)


def loft(rings, mats, detail, smooth=True, cap_mats=None,
         sharp=(), closed=False):
    if isinstance(mats, int):
        mats = [mats] * (len(rings) if closed else len(rings) - 1)

    for i in range(len(rings) - 1):
        bridge(rings[i], rings[i + 1], mats[i], detail, smooth)
    if closed:
        bridge(rings[-1], rings[0], mats[-1], detail, smooth)
    else:
        cm = cap_mats if cap_mats is not None else (mats[0], mats[-1])
        face(tuple(reversed(rings[0])), cm[0], detail, False)
        face(rings[-1], cm[1], detail, False)
        mark_ring(rings[0])
        mark_ring(rings[-1])

    for i in sharp:
        mark_ring(rings[i])


def turned(origin, axis, profile, n, mats, detail=0.5,
           cap_mats=None, sharp=(), ref=None, phase=0.0, smooth=True):
    origin = V(origin)
    u, v, d = basis(axis, ref)
    rings = []
    for item in profile:
        h, r = item[0], item[1]
        w = item[2] if len(item) > 2 else 0.12
        ring = []
        for j in range(n):
            a = TAU * j / n + phase
            p = origin + d * h + (u * math.cos(a) + v * math.sin(a)) * r
            ring.append(vert(p, w * random.uniform(0.77, 1.17)))
        rings.append(ring)
    loft(rings, mats, detail, smooth, cap_mats, sharp)
    return rings


def post(x, y, profile, n, mats, detail=0.5, **kwargs):
    return turned((x, y, 0), Z, profile, n, mats, detail, **kwargs)


def rod(a, b, radius, mat, n=8, detail=0.5, r2=None,
        wear=0.17, ref=None, smooth=True, phase=0.0):
    a, b = V(a), V(b)
    delta = b - a
    if delta.length < 0.00001:
        raise ValueError('Zero length fitting')
    return turned(a, delta,
                  [(0.0, radius, wear),
                   (delta.length, radius if r2 is None else r2, wear)],
                  n, mat, detail, ref=ref, smooth=smooth, phase=phase)


def bolt(a, b, radius, mat=GALV, detail=1.0, n=6):
    return rod(a, b, radius, mat, n, detail, wear=0.64,
               smooth=False, phase=math.pi / 6.0)


def prism(points, direction, mat, detail=0.5, wear=0.40):
    pts = [V(p) for p in points]
    direction = V(direction)
    area = V((0, 0, 0))
    for i in range(len(pts)):
        area += (pts[i] - pts[0]).cross(
            pts[(i + 1) % len(pts)] - pts[0])
    if area.dot(direction) < 0:
        pts.reverse()
    ring0 = [vert(p, wear * random.uniform(0.75, 1.13)) for p in pts]
    ring1 = [vert(p + direction, wear * random.uniform(0.75, 1.13))
             for p in pts]
    loft([ring0, ring1], mat, detail, False)


def box(center, dims, mat, detail=0.5, axes=None, wear=0.30):
    c = V(center)
    u, v, w = (X, Y, Z) if axes is None else tuple(V(a) for a in axes)
    a, b, h = dims
    u = u.normalized() * (a * 0.5)
    v = v.normalized() * (b * 0.5)
    w = w.normalized() * (h * 0.5)
    prism([c - u - v - w, c + u - v - w,
           c + u + v - w, c - u + v - w],
          2.0 * w, mat, detail, wear)


def rounded_box(center, dims, cut, bevel, mat, detail=0.5,
                axes=None, wear=0.55):
    c = V(center)
    u, v, w = (X, Y, Z) if axes is None else tuple(V(a) for a in axes)
    u.normalize() if axes is not None else None
    v.normalize() if axes is not None else None
    w.normalize() if axes is not None else None
    if u.cross(v).dot(w) < 0:
        v = -v

    a, b, h = (s * 0.5 for s in dims)
    cut = min(cut, a * 0.8, b * 0.8)
    bevel = min(bevel, h * 0.6, cut * 0.72)
    specs = [(-h, bevel, wear), (-h + bevel, 0.0, wear * 0.7),
             (h - bevel, 0.0, wear * 0.65), (h, bevel, wear)]
    if bevel <= 0.000001:
        specs = [(-h, 0.0, wear), (h, 0.0, wear)]

    rings = []
    for z, inset, wt in specs:
        aa, bb = a - inset, b - inset
        q = max(0.001, cut - inset * 0.38)
        outline = [
            (-aa + q, -bb), (aa - q, -bb),
            (aa, -bb + q), (aa, bb - q),
            (aa - q, bb), (-aa + q, bb),
            (-aa, bb - q), (-aa, -bb + q)
        ]
        rings.append([vert(c + u * x + v * y + w * z,
                           wt * random.uniform(0.75, 1.15))
                      for x, y in outline])
    loft(rings, mat, detail, False)


def tube_path(points, radius, mat, n=7, detail=0.5,
              ref=None, closed=False, wear=0.18):
    pts = [V(p) for p in points]
    radii = radius if isinstance(radius, (tuple, list)) else [radius] * len(pts)
    rings = []
    prev_u = V(ref) if ref is not None else None
    for i, p in enumerate(pts):
        if closed:
            before = (p - pts[i - 1]).normalized()
            after = (pts[(i + 1) % len(pts)] - p).normalized()
            tangent = (before + after).normalized()
        elif i == 0:
            tangent = (pts[1] - p).normalized()
        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()
        else:
            tangent = ((p - pts[i - 1]).normalized() +
                       (pts[i + 1] - p).normalized()).normalized()
        u, v, d = basis(tangent, prev_u)
        prev_u = u
        ring = []
        for j in range(n):
            a = TAU * j / n
            q = p + radii[i] * (u * math.cos(a) + v * math.sin(a))
            ring.append(vert(q, wear * random.uniform(0.7, 1.25)))
        rings.append(ring)
    loft(rings, mat, detail, True, closed=closed)


def radial_web(center, radial, outline, thickness, mat, detail):
    radial = V(radial).normalized()
    normal = Z.cross(radial).normalized()
    c = V(center)
    pts = [c + radial * r + Z * h - normal * thickness * 0.5
           for r, h in outline]
    prism(pts, normal * thickness, mat, detail, 0.48)


# ---------------------------------------------------------------------------
# Tapered mast, stepped foot, gussets and roof fasteners.
# ---------------------------------------------------------------------------

post(0, MY, [
    (3.425, 0.166, 0.62),
    (3.440, 0.178, 0.75),
    (3.471, 0.178, 0.59),
    (3.480, 0.161, 0.83),
    (3.507, 0.155, 0.42),
    (3.542, 0.151, 0.53),
    (3.558, 0.148, 0.68)
], 24, [BUFF_DARK, BUFF, BUFF_LIGHT, BUFF_DARK, BUFF, BUFF_LIGHT],
     1.0, sharp=(2, 3, 4))

post(0, MY, [
    (3.495, 0.144, 0.61),
    (3.595, 0.148, 0.24),
    (4.250, 0.139, 0.18),
    (5.560, 0.116, 0.09),
    (6.600, 0.093, 0.15),
    (6.985, 0.082, 0.45)
], 24, BUFF, 1.0)


def mast_radius(z):
    profile = [(3.495, 0.144), (3.595, 0.148),
               (4.250, 0.139), (5.560, 0.116),
               (6.600, 0.093), (6.985, 0.082)]
    for (za, ra), (zb, rb) in zip(profile, profile[1:]):
        if z <= zb:
            return ra + (rb - ra) * max(0.0, (z - za) / (zb - za))
    return 0.082


for i in range(8):
    a = TAU * (i + 0.5) / 8
    x, y = 0.163 * math.cos(a), MY + 0.163 * math.sin(a)
    bolt((x, y, 3.466), (x, y, 3.487), 0.0125, GALV, 1.0)

for i in range(4):
    a = i * math.pi * 0.5
    radial_web((0, MY, 3.47), (math.cos(a), math.sin(a), 0),
               [(0.137, 0.0), (0.176, 0.0), (0.140, 0.128)],
               0.013, BUFF, 1.0)


# ---------------------------------------------------------------------------
# Welded climbing irons on the aft side of the mast.
# ---------------------------------------------------------------------------

rung_heights = [3.66, 3.94, 4.22, 4.50, 4.78,
                5.05, 5.33, 5.61, 5.89, 6.17]

for i, z in enumerate(rung_heights):
    y = -12.98
    turned((0, y, z), X, [
        (-0.260, 0.0137, 0.84),
        (-0.252, 0.0172, 0.67),
        (0.252, 0.0172, 0.72),
        (0.260, 0.0137, 0.90)
    ], 10, [GALV, STEEL, GALV], 1.0, ref=Z)
    for s in (-1, 1):
        x = s * 0.071
        r = mast_radius(z)
        y0 = MY + math.sqrt(max(0.001, r * r - x * x)) - 0.019
        rod((x, y0, z - 0.012), (x, y + 0.002, z),
            0.0155, BUFF_DARK if i % 4 == 0 else BUFF,
            6, 1.0, r2=0.0145, wear=0.39)


# ---------------------------------------------------------------------------
# Transverse yards, tapered ends, collars and support stays.
# ---------------------------------------------------------------------------

yards = [
    (5.655, 1.655, 0.054, 0.036, BUFF),
    (6.610, 1.055, 0.052, 0.036, BUFF_LIGHT)
]

for z, half, root, tip, finish in yards:
    turned((0, MY, z), X, [
        (-half, tip * 0.84, 0.70),
        (-half + 0.015, tip, 0.54),
        (-0.11, root, 0.24),
        (0.11, root, 0.24),
        (half - 0.015, tip, 0.54),
        (half, tip * 0.84, 0.68)
    ], 12, finish, 0.38, ref=Z)

    r = mast_radius(z)
    post(0, MY, [(z - 0.064, r + 0.013, 0.42),
                 (z + 0.066, r + 0.012, 0.56)],
         16, BUFF_DARK, 0.5)

    for s in (-1, 1):
        radial_web((0, MY, z), (s, 0, 0),
                   [(r - 0.021, -0.018), (0.325, -0.024),
                    (r - 0.017, -0.191)],
                   0.016, BUFF, 0.45)

for s in (-1, 1):
    rod((s * 1.625, MY + 0.009, 5.663),
        (s * 0.041, MY + 0.009, 7.196),
        0.0065, WIRE, 6, 0.23, wear=0.24)

    # Reinforced pickup shoes at the outer ends of the lower yard.
    rod((s * 1.590, MY, 5.655), (s * 1.644, MY, 5.655),
        0.041, GALV, 8, 0.30, wear=0.46)


# ---------------------------------------------------------------------------
# Aerials and ceramic/rubber insulating mounting sockets.
# ---------------------------------------------------------------------------

for s in (-1, 1):
    x = s * 0.130
    y = -13.220

    turned((x, y, 0), Z, [
        (4.230, 0.0150, 0.22),
        (6.610, 0.0124, 0.15),
        (7.670, 0.0065, 0.28)
    ], 8, [DARK_STEEL, STEEL], 0.35)

    post(x, y, [
        (4.227, 0.0205, 0.47),
        (4.259, 0.0220, 0.45),
        (4.324, 0.0162, 0.28)
    ], 8, [GALV, RUBBER], 0.5)

    for z in (4.286, 5.548, 6.591):
        box((s * 0.096, -13.196, z),
            (0.091, 0.061, 0.023),
            GALV, 0.45, wear=0.48)

    x = s * 0.850
    turned((x, MY - 0.011, 0), Z, [
        (5.560, 0.0145, 0.42),
        (6.720, 0.0082, 0.29)
    ], 8, STEEL, 0.30)
    post(x, MY - 0.011, [
        (5.571, 0.023, 0.45),
        (5.653, 0.023, 0.34),
        (5.706, 0.016, 0.30)
    ], 8, [GALV, RUBBER], 0.35)


# ---------------------------------------------------------------------------
# Navigation lanterns with solid ribbed optics, covers and protective cages.
# ---------------------------------------------------------------------------

def lantern(x, y, bottom, height, radius, lens, detail,
            mounting=False, sides=14, cap_finish=BUFF_DARK):
    h = height
    r = radius

    profile = [
        (bottom, r * 0.83, 0.38),
        (bottom + h * 0.045, r * 0.98, 0.56),
        (bottom + h * 0.178, r * 0.98, 0.44),
        (bottom + h * 0.208, r * 0.81, 0.34),
        (bottom + h * 0.704, r * 0.81, 0.09),
        (bottom + h * 0.740, r * 0.99, 0.47),
        (bottom + h * 0.838, r, 0.67),
        (bottom + h * 0.944, r * 0.79, 0.38),
        (bottom + h, r * 0.47, 0.45)
    ]

    post(x, y, profile, sides,
         [cap_finish, cap_finish, RUBBER, lens,
          RUBBER, cap_finish, cap_finish, cap_finish],
         detail, cap_mats=(DARK_STEEL, cap_finish),
         sharp=(1, 2, 3, 4, 5, 6))

    for j in range(3):
        a = TAU * j / 3.0 + math.pi / 2.0
        dx, dy = math.cos(a) * r * 0.919, math.sin(a) * r * 0.919
        rod((x + dx, y + dy, bottom + h * 0.142),
            (x + dx, y + dy, bottom + h * 0.793),
            0.0051 if r < 0.115 else 0.0066,
            GALV, 5, detail, wear=0.42)

    if mounting:
        rounded_box((x, y + 0.047, bottom - 0.012),
                    (0.294, 0.218, 0.029), 0.025, 0.0,
                    BUFF, detail, wear=0.55)
        box((x, y + 0.127, bottom + 0.037),
            (0.146, 0.054, 0.121), BUFF_DARK, detail, wear=0.43)


mast_lights = [
    (4.38, RED),
    (4.80, CLEAR),
    (5.22, RED)
]

for z, optic in mast_lights:
    lantern(0, -13.332, z - 0.102, 0.226, 0.091,
            optic, 0.75, True, 14, BUFF_DARK)

lantern(0, MY, 6.965, 0.250, 0.100, CLEAR,
        0.27, False, 16, DARK_STEEL)

for s in (-1, 1):
    x = s * 1.45
    y = -14.00
    post(x, y, [
        (3.460, 0.143, 0.66),
        (3.489, 0.146, 0.54),
        (3.504, 0.122, 0.49),
        (3.603, 0.115, 0.31),
        (3.621, 0.136, 0.47)
    ], 14, [DECK, DECK, CREAM_DARK, DARK_STEEL],
         1.0, sharp=(1, 2, 3))
    lantern(x, y, 3.591, 0.233, 0.143,
            GREEN if s < 0 else RED, 1.0,
            False, 16, DARK_STEEL)


# ---------------------------------------------------------------------------
# Open-array radar on its independent forward roof pedestal.
# ---------------------------------------------------------------------------

radar_y = -14.780

post(0, radar_y, [
    (3.400, 0.078, 0.52),
    (3.425, 0.094, 0.69),
    (3.461, 0.094, 0.60),
    (3.475, 0.072, 0.49),
    (3.903, 0.070, 0.16),
    (3.939, 0.092, 0.37),
    (3.966, 0.093, 0.49),
    (3.980, 0.078, 0.47),
    (4.012, 0.074, 0.32),
    (4.067, 0.073, 0.37)
], 16, [CREAM_DARK, CREAM_DARK, CREAM_DARK, CREAM,
        CREAM_DARK, CREAM_DARK, RUBBER, DARK_STEEL, CREAM],
     1.0, sharp=(1, 2, 3, 5, 6, 7, 8))

for i in range(4):
    a = math.pi * 0.5 * i
    radial_web((0, radar_y, 3.451), (math.cos(a), math.sin(a), 0),
               [(0.060, 0.0), (0.093, 0.0), (0.063, 0.106)],
               0.011, CREAM_DARK, 1.0)
    a += math.pi * 0.25
    x, y = 0.080 * math.cos(a), radar_y + 0.080 * math.sin(a)
    bolt((x, y, 3.454), (x, y, 3.472), 0.010, GALV, 1.0)

rounded_box((0, radar_y, 4.034), (0.328, 0.184, 0.077),
            0.036, 0.0, CREAM_DARK, 1.0, wear=0.43)

rounded_box((0, radar_y, 4.110), (1.350, 0.210, 0.140),
            0.036, 0.012, CREAM, 1.0, wear=0.42)


# ---------------------------------------------------------------------------
# Forward-facing trumpet horn, with a rolled rim and recessed bell.
# The profile returns through the interior to a closed throat.
# ---------------------------------------------------------------------------

horn_x = -0.830
horn_y = -14.290
horn_z = 3.930

post(horn_x, horn_y, [
    (3.405, 0.077, 0.62),
    (3.446, 0.077, 0.54),
    (3.471, 0.056, 0.31),
    (3.795, 0.055, 0.27)
], 12, [CREAM_DARK, CREAM_DARK, CREAM], 1.0, sharp=(1, 2))

box((horn_x, horn_y, 3.796), (0.145, 0.158, 0.043),
    CREAM_DARK, 1.0, wear=0.55)

for s in (-1, 1):
    box((horn_x + s * 0.055, horn_y + 0.036, 3.840),
        (0.018, 0.110, 0.123), GALV, 1.0)

turned((horn_x, -14.070, horn_z), -Y, [
    (0.000, 0.064, 0.23),
    (0.019, 0.082, 0.53),
    (0.115, 0.083, 0.37),
    (0.174, 0.071, 0.23),
    (0.250, 0.092, 0.16),
    (0.346, 0.151, 0.21),
    (0.416, 0.216, 0.54),
    (0.437, 0.223, 0.79),
    (0.444, 0.208, 0.62),
    (0.351, 0.137, 0.16),
    (0.256, 0.078, 0.13),
    (0.167, 0.045, 0.07)
], 20, [CREAM_DARK, CREAM, CREAM_DARK, CREAM, CREAM,
        CREAM, GALV, GALV, INNER, INNER, INNER],
     1.0, cap_mats=(DARK_STEEL, DARK_STEEL),
     sharp=(1, 2, 3, 7, 8), ref=Z)


# ---------------------------------------------------------------------------
# Aft-facing paired banks of five sealed work lamps.
# ---------------------------------------------------------------------------

worklight_centres = (-1.13, 1.13)
worklight_offsets = (-0.22, -0.11, 0.0, 0.11, 0.22)

for cx in worklight_centres:
    rounded_box((cx, -12.389, 3.563),
                (0.620, 0.112, 0.173),
                0.022, 0.008, CREAM_DARK, 1.0,
                axes=(X, Z, -Y), wear=0.56)

    for s in (-1, 1):
        box((cx + s * 0.219, -12.388, 3.472),
            (0.063, 0.100, 0.041), DECK, 1.0, wear=0.61)

    for dx in worklight_offsets:
        x = cx + dx
        turned((x, -12.345, 3.560), Y, [
            (0.000, 0.051, 0.42),
            (0.033, 0.054, 0.67),
            (0.047, 0.052, 0.52),
            (0.043, 0.044, 0.27)
        ], 10, [DARK_STEEL, GALV, RUBBER], 1.0,
               cap_mats=(DARK_STEEL, REFLECTOR),
               sharp=(1, 2, 3), ref=Z)


# ---------------------------------------------------------------------------
# Wire stays, welded deck padeyes, articulated fork ends, open-body
# turnbuckles, screw shanks, steel thimbles and swaged wire eyes.
# ---------------------------------------------------------------------------

# These stations preserve the original straight rigging corridors.
fore_stations = [
    (0.710, -13.890, 5.540, 0.740, 0.810, 1.080),
    (1.430, -14.680, 4.490, 0.740, 0.810, 1.050),
    (1.960, -15.270, 3.730, 0.380, 0.420, 0.520)
]
aft_stations = [
    (0.890, -12.920, 5.130, 1.090, 0.240, 1.480),
    (1.780, -12.740, 3.940, 0.730, 0.170, 0.930)
]


def station_end(stations, side, forward):
    x, y, z, sx, sy, sz = stations[-1]
    return V((side * (x + sx * 0.5 - 0.008),
              y + (-1.0 if forward else 1.0) * (sy * 0.5 - 0.008),
              z - sz * 0.5))


def stay(sole, upper, side, family):
    sole = V(sole)
    upper = V(upper)
    d = (upper - sole).normalized()
    horizontal = V((d.x, d.y, 0.0)).normalized()
    u = Z.cross(horizontal).normalized()
    v = d.cross(u).normalized()

    pivot = sole + d * (0.061 / d.z)
    foot = V((pivot.x, pivot.y, sole.z + 0.010))
    axes = (u, v, d)

    # A small, fully closed shoe under the eye plate.
    rounded_box(foot, (0.092, 0.101, 0.022), 0.013, 0.0,
                DECK, 1.0, axes=(u, horizontal, Z), wear=0.64)

    plate_origin = V((pivot.x, pivot.y, sole.z + 0.016))
    eye_outline = [
        (-0.037, 0.000), (0.037, 0.000),
        (0.028, 0.045), (0.012, 0.063),
        (-0.012, 0.063), (-0.028, 0.045)
    ]
    prism([plate_origin + horizontal * h + Z * z - u * 0.009
           for h, z in eye_outline],
          u * 0.018, BUFF_DARK, 1.0, wear=0.63)

    def at(t, a=0.0, b=0.0):
        return pivot + d * t + u * a + v * b

    # Lower fork and transverse pin.
    rod(at(0, -0.029), at(0, 0.029), 0.0112,
        STEEL, 8, 1.0, wear=0.71)

    for s in (-1, 1):
        box(at(0.024, s * 0.0150), (0.012, 0.029, 0.076),
            GALV, 1.0, axes=axes, wear=0.58)

    rod(at(0.040), at(0.144), 0.0106,
        THREAD, 6, 1.0, wear=0.44)
    bolt(at(0.093), at(0.111), 0.0176, STEEL, 1.0)

    # Forged open turnbuckle with parallel side rails.
    rod(at(0.115), at(0.148), 0.0235,
        GALV, 8, 1.0, wear=0.51)
    rod(at(0.281), at(0.315), 0.0235,
        GALV, 8, 1.0, wear=0.47)

    for s in (-1, 1):
        rod(at(0.137, 0, s * 0.016),
            at(0.293, 0, s * 0.016),
            0.0076, GALV, 6, 1.0, wear=0.51)

    rod(at(0.298), at(0.390), 0.0107,
        THREAD, 6, 1.0, wear=0.40)

    for s in (-1, 1):
        box(at(0.389, s * 0.015), (0.012, 0.030, 0.069),
            GALV, 1.0, axes=axes, wear=0.59)

    rod(at(0.407, -0.029), at(0.407, 0.029),
        0.0115, STEEL, 8, 1.0, wear=0.73)

    # The eye is formed in the plane perpendicular to the clevis pin.
    # The inner steel loop bears on the pin. The wire wraps the outer loop.
    thimble = [
        (0.390, 0.000),
        (0.397, -0.017),
        (0.415, -0.023),
        (0.438, -0.017),
        (0.464, 0.000),
        (0.438, 0.017),
        (0.415, 0.023),
        (0.397, 0.017)
    ]
    tube_path([at(t, 0, b) for t, b in thimble],
              0.0064, STEEL, 4, 1.0, ref=u,
              closed=True, wear=0.62)

    eye_wire = [
        (0.380, 0.000),
        (0.387, -0.020),
        (0.406, -0.032),
        (0.428, -0.031),
        (0.455, -0.015),
        (0.475, 0.000),
        (0.450, 0.018),
        (0.419, 0.033),
        (0.393, 0.025)
    ]
    tube_path([at(t, 0, b) for t, b in eye_wire],
              0.0059, WIRE, 5, 1.0, ref=u,
              closed=True, wear=0.32)

    rod(at(0.459), at(0.519), 0.0132,
        GALV, 8, 1.0, r2=0.0102, wear=0.48)

    # Uninterrupted, solid-ended wire from the ferrule into its mast socket.
    rod(at(0.487), upper, 0.0061 if family != 2 else 0.0054,
        WIRE, 6, 0.42, wear=0.18)

    rod(upper - d * 0.150, upper - d * 0.064,
        0.0108, GALV, 6, 0.35, r2=0.0135, wear=0.39)


fore_top = (0.0, -13.108, 6.594)
aft_top = (0.0, -13.122, 6.365)
additional_stay_envelope = (4.06, 2.51, 3.14, 0.0, -14.39, 5.02)

for s in (-1, 1):
    fore_foot = station_end(fore_stations, s, True)
    aft_foot = station_end(aft_stations, s, False)

    stay(fore_foot, fore_top, s, 0)
    stay(aft_foot, aft_top, s, 1)

    sx, sy, sz, cx, cy, cz = additional_stay_envelope
    extra_foot = (cx + s * (sx * 0.5 - 0.008),
                  cy - sy * 0.5 + 0.008, cz - sz * 0.5)
    stay(extra_foot, (s * 0.018, -13.152, 6.588), s, 2)

# Split mast collar and welded pickup ears.
post(0, MY, [
    (6.310, mast_radius(6.310) + 0.012, 0.52),
    (6.402, mast_radius(6.402) + 0.012, 0.45)
], 16, BUFF_DARK, 0.42)

for s in (-1, 1):
    for z, y, angle in ((6.573, -13.207, -0.77),
                        (6.348, -13.116, 0.23)):
        direction = V((s * math.cos(angle), math.sin(angle), 0))
        transverse = Z.cross(direction).normalized()
        c = V((0, MY, z)) + direction * 0.098
        box(c, (0.104, 0.026, 0.073),
            BUFF, 0.43, axes=(direction, transverse, Z), wear=0.48)


# ---------------------------------------------------------------------------
# Slack overhead rigging leading aft to the existing gantry connection.
# ---------------------------------------------------------------------------

overhead_stations = [
    (0.05, -12.79, 6.48),
    (0.28, -12.18, 6.36),
    (0.51, -11.57, 6.25),
    (0.75, -10.96, 6.16),
    (0.98, -10.35, 6.09),
    (1.22, -9.74, 6.03),
    (1.45, -9.13, 6.00),
    (1.68, -8.52, 5.97),
    (1.92, -7.91, 5.97),
    (2.15, -7.30, 5.98),
    (2.39, -6.69, 6.01),
    (2.62, -6.08, 6.06),
    (2.85, -5.46, 6.12)
]

overhead_points = [V((-0.064, -13.095, 6.552))]
for a, b in zip(overhead_stations, overhead_stations[1:]):
    overhead_points.append((V(a) + V(b)) * 0.5)
overhead_points.append(V((2.966, -5.150, 6.165)))

tube_path(overhead_points, 0.0081, WIRE, 7, 0.20,
          ref=X, wear=0.22)

for end, neighbour in ((overhead_points[0], overhead_points[1]),
                       (overhead_points[-1], overhead_points[-2])):
    d = (neighbour - end).normalized()
    rod(end - d * 0.004, end + d * 0.092,
        0.014, GALV, 8, 0.28, r2=0.0115, wear=0.44)


# ---------------------------------------------------------------------------
# Strapped electrical runs, short branches and anchor-ball halyard cleat.
# ---------------------------------------------------------------------------

cable_heights = [3.469, 3.595, 3.913, 4.225, 4.395, 4.822,
                 5.237, 5.515, 5.729, 6.105, 6.425, 6.895]

cable_paths = []
for j, angle in enumerate((-2.45, -2.22)):
    path = []
    for i, z in enumerate(cable_heights):
        a = angle + 0.012 * math.sin(i * 1.37 + j)
        r = mast_radius(z) + (0.0085 if j == 0 else 0.0090)
        path.append(V((r * math.cos(a), MY + r * math.sin(a), z)))
    cable_paths.append(path)
    tube_path(path, 0.0098 if j == 0 else 0.0076,
              CABLE if j == 0 else RUBBER, 7,
              0.85, ref=Y, wear=0.14)

strap_heights = (3.612, 4.198, 4.773, 5.482, 6.124)
for i, z in enumerate(strap_heights):
    r = mast_radius(z)
    post(0, MY, [
        (z - 0.012, r + 0.011, 0.52),
        (z + 0.012, r + 0.011, 0.61)
    ], 16, GALV if i != 2 else BUFF_DARK, 0.83)

    a = -2.335
    radial = V((math.cos(a), math.sin(a), 0))
    tangent = Z.cross(radial)
    c = V((0, MY, z)) + radial * (r + 0.0115)
    box(c, (0.061, 0.021, 0.028), GALV, 0.90,
        axes=(tangent, radial, Z), wear=0.54)

for z, optic in mast_lights:
    a = -2.22
    r = mast_radius(z - 0.105) + 0.009
    start = V((r * math.cos(a), MY + r * math.sin(a), z - 0.115))
    tube_path([
        start,
        (-0.083, -13.282, z - 0.143),
        (-0.054, -13.331, z - 0.150),
        (-0.035, -13.348, z - 0.092)
    ], 0.0071, CABLE, 6, 0.8, ref=X, wear=0.17)

# Two-horn cleat on the port side, with a backing shoe and through bolts.
cleat_z = 3.868
cleat_y = MY - 0.013

rounded_box((0.148, cleat_y, cleat_z),
            (0.103, 0.176, 0.030),
            0.016, 0.0, BUFF_DARK, 1.0,
            axes=(Y, Z, X), wear=0.64)

for s in (-1, 1):
    rod((0.150, cleat_y, cleat_z + s * 0.041),
        (0.195, cleat_y, cleat_z + s * 0.048),
        0.0170, GALV, 7, 1.0, r2=0.014, wear=0.60)

turned((0.192, cleat_y, cleat_z), Z, [
    (-0.121, 0.0075, 0.84),
    (-0.105, 0.0125, 0.75),
    (-0.039, 0.0160, 0.59),
    (0.039, 0.0160, 0.64),
    (0.105, 0.0125, 0.77),
    (0.121, 0.0075, 0.88)
], 8, STEEL, 1.0)

for s in (-1, 1):
    bolt((0.155, cleat_y, cleat_z + s * 0.067),
         (0.172, cleat_y, cleat_z + s * 0.067),
         0.0094, STEEL, 1.0)


# ---------------------------------------------------------------------------
# Use the remaining triangle allowance on close-range fasteners and
# connection hardware. Each addition is complete and independently closed.
# ---------------------------------------------------------------------------

def room(cost):
    return triangle_count + cost <= 12000


for cx in worklight_centres:
    for s in (-1, 1):
        if room(20):
            bolt((cx + s * 0.302, -12.386, 3.562),
                 (cx + s * 0.321, -12.386, 3.562),
                 0.0195, GALV, 1.0)

for s in (-1, 1):
    x = s * 1.45
    for j in range(4):
        if room(20):
            a = TAU * (j + 0.5) / 4.0
            bx = x + 0.130 * math.cos(a)
            by = -14.00 + 0.130 * math.sin(a)
            bolt((bx, by, 3.482), (bx, by, 3.501),
                 0.0115, GALV, 1.0)

for s in (-1, 1):
    for family, stations in enumerate((fore_stations, aft_stations)):
        sole = station_end(stations, s, family == 0)
        upper = V(fore_top if family == 0 else aft_top)
        d = (upper - sole).normalized()
        pivot = sole + d * (0.061 / d.z)
        horizontal = V((d.x, d.y, 0)).normalized()
        transverse = Z.cross(horizontal).normalized()
        for sign in (-1, 1):
            if room(20):
                p = V((pivot.x, pivot.y, sole.z + 0.018))
                p += transverse * (0.033 * sign)
                bolt(p, p + Z * 0.015, 0.0090, GALV, 1.0)

for z in strap_heights:
    if room(20):
        a = -2.335
        radial = V((math.cos(a), math.sin(a), 0))
        c = V((0, MY, z)) + radial * (mast_radius(z) + 0.016)
        bolt(c, c + radial * 0.014, 0.0083, STEEL, 0.9)

for z in rung_heights:
    if room(40):
        for s in (-1, 1):
            x = s * 0.071
            rod((x, -13.006, z - 0.002),
                (x, -12.989, z - 0.001),
                0.0200, BUFF_DARK, 6, 1.0, wear=0.64)

# Small seated fasteners at the scanner mounting saddle.
for s in (-1, 1):
    if room(20):
        bolt((s * 0.132, radar_y - 0.084, 4.026),
             (s * 0.132, radar_y - 0.099, 4.026),
             0.009, GALV, 1.0)


# ---------------------------------------------------------------------------
# Single still mesh, material slots, sharp profile boundaries and bake data.
# ---------------------------------------------------------------------------

if triangle_count > 12000:
    raise RuntimeError(
        'HeronMast exceeds the triangle budget: %d' % triangle_count
    )

mesh = bpy.data.meshes.new('HeronMast')
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = face_smooth[i]

for edge in mesh.edges:
    if tuple(sorted(edge.vertices)) in sharp_edges:
        edge.use_edge_sharp = True

detail_attr = mesh.attributes.new(name='detail', type='FLOAT', domain='FACE')
detail_attr.data.foreach_set('value', face_details)

wear_attr = mesh.attributes.new(name='edge_wear', type='FLOAT', domain='POINT')
wear_attr.data.foreach_set('value', vertex_wear)

# Recalculate each closed shell consistently, including the recessed horn
# and the closed wire-eye sweeps. Preserve the custom bake attributes.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError('HeronMast contains an open or non-manifold shell')

bm.to_mesh(mesh)
bm.free()
mesh.update()

mesh.calc_loop_triangles()
actual_triangles = len(mesh.loop_triangles)

if actual_triangles > 12000:
    raise RuntimeError(
        'Final triangle budget exceeded: %d' % actual_triangles
    )

obj = bpy.data.objects.new('HeronMast', mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj['triangle_count'] = actual_triangles
obj['texture_resolution'] = 2048
obj['texture_set'] = 'HeronMast'
obj['coordinate_frame'] = 'Original vessel coordinates, Z up, bow -Y'

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
