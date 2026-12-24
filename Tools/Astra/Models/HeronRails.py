import bpy
import bmesh
import math
import random
from mathutils import Vector

# HeronRails
# Ship coordinates in metres. The ship datum is deliberately retained.
# Fixed equipment only. The existing rope coils, suspended fenders and
# rubber tyre fenders are omitted. Their steel attachment hardware remains.

random.seed(18763)

PI = math.pi
TAU = 2.0 * PI
V = Vector
X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))
O = V((0, 0, 0))

# --------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------

materials = []


def finish(name, paint, patch, exposed, rough, metal,
           corrosion=0.5, polished=0.0, grime=0.5, seed=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*paint, 1.0)
    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x, y)
        return n

    def put(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = (*value[:3], 1.0)
        else:
            links.new(value, socket)

    def calc(op, a, b, x=0, y=0, clamp=False):
        n = node('ShaderNodeMath', x, y)
        n.operation = op
        n.use_clamp = clamp
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, x=0, y=0):
        return calc('ADD', a, b, x, y)

    def mul(a, b, x=0, y=0):
        return calc('MULTIPLY', a, b, x, y)

    def ramp(source, lo, hi, x, y):
        n = node('ShaderNodeValToRGB', x, y)
        n.color_ramp.interpolation = 'EASE'
        a, b = n.color_ramp.elements
        a.position = lo
        b.position = hi
        a.color = (0, 0, 0, 1)
        b.color = (1, 1, 1, 1)
        links.new(source, n.inputs['Fac'])
        return n.outputs['Color']

    def mix(a, b, f, x, y, mode='MIX'):
        n = node('ShaderNodeMixRGB', x, y)
        n.blend_type = mode
        put(n.inputs[0], f)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def noise(co, scale, detail, roughness, x, y, distortion=0):
        n = node('ShaderNodeTexNoise', x, y)
        n.noise_dimensions = '3D'
        links.new(co, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = roughness
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    coord = node('ShaderNodeTexCoord', -2000, 120)
    shift = node('ShaderNodeVectorMath', -1800, 120)
    shift.operation = 'ADD'
    links.new(coord.outputs['Object'], shift.inputs[0])
    shift.inputs[1].default_value = (
        3.197 * seed, -1.047 * seed, 0.729 * seed
    )
    co = shift.outputs[0]

    stretch = node('ShaderNodeVectorMath', -1580, -700)
    stretch.operation = 'MULTIPLY'
    links.new(co, stretch.inputs[0])
    stretch.inputs[1].default_value = (3.7, 3.7, 0.31)

    attr = node('ShaderNodeAttribute', -1560, 900)
    attr.attribute_name = 'exposure'
    edge = attr.outputs['Fac']

    geo = node('ShaderNodeNewGeometry', -1560, 1120)
    sep = node('ShaderNodeSeparateXYZ', -1340, 1120)
    links.new(geo.outputs['Normal'], sep.inputs[0])

    broad = noise(co, 1.75, 4.2, 0.69, -1540, 540, 0.24)
    medium = noise(co, 13.0, 4.0, 0.69, -1540, 270, 0.16)
    chips = noise(co, 86.0, 3.0, 0.72, -1540, 0, 0.12)
    grain = noise(co, 390.0, 2.2, 0.63, -1540, -270)
    trails = noise(stretch.outputs[0], 9.6, 3.5, 0.69,
                   -1330, -650, 0.17)

    touchup = ramp(broad, 0.48, 0.61, -1120, 570)
    base = mix(paint, patch, touchup, -850, 580)

    mottling = add(mul(medium, 0.48), mul(chips, 0.34))
    mottling = add(mottling, mul(broad, 0.18))
    abrasion = add(mottling, mul(edge, 0.195), -800, 230)
    lost = ramp(abrasion, 0.725 - corrosion * 0.065,
                0.775 - corrosion * 0.065, -560, 220)

    streak = ramp(trails, 0.57, 0.72, -1030, -600)
    rustfield = add(mul(medium, 0.56), mul(trails, 0.44))
    rustfield = add(rustfield, mul(edge, 0.115))
    rustmask = ramp(rustfield, 0.61, 0.75, -570, -260)
    rustmask = mul(rustmask, corrosion, -340, -260)

    primer = (0.135, 0.052, 0.025)
    darkrust = (0.052, 0.020, 0.009)
    orange = (0.265, 0.082, 0.021)
    rust = mix(darkrust, orange, medium, -390, -500)
    undercoat = mix(exposed, primer, rustmask, -120, 160)
    color = mix(base, undercoat, lost, 110, 440)

    runoff = mul(streak, corrosion * 0.26, -310, -680)
    runoff = mul(runoff, ramp(broad, 0.38, 0.65, -600, -810))
    color = mix(color, rust, runoff, 320, 440)
    pits = mul(lost, rustmask, 80, -120)
    color = mix(color, rust, pits, 540, 440)

    hand = ramp(sep.outputs['Z'], 0.22, 0.87, -1040, 1080)
    hand = mul(hand, polished, -790, 1040)
    hand = mul(hand, add(0.58, mul(medium, 0.49)), -570, 1040)
    rub = calc('ADD', hand, mul(lost, 0.47), 360, 840, True)
    bright = (0.43, 0.475, 0.49)
    color = mix(color, bright, hand, 760, 430)

    salt = ramp(add(mul(chips, 0.67), mul(medium, 0.33)),
                0.617, 0.729, 100, -480)
    salt = mul(salt, 0.15 + 0.105 * corrosion)
    color = mix(color, (0.67, 0.68, 0.615), salt, 970, 430)
    dirt = ramp(broad, 0.23, 0.51, 170, -740)
    dirt = calc('SUBTRACT', 1.0, dirt)
    dirt = mul(dirt, grime * 0.37)
    color = mix(color, (0.022, 0.030, 0.026), dirt, 1180, 430)

    # Fine variation remains in the material, including all sub-centimetre wear.
    tint = mix((0.72, 0.74, 0.72), (1.10, 1.09, 1.065),
               grain, 750, -90)
    color = mix(color, tint, 0.38, 1380, 430, 'MULTIPLY')

    metallic = add(metal, mul(lost, (0.84 - metal)))
    metallic = add(metallic, mul(hand, (0.96 - metal)))
    metallic = calc('MULTIPLY', metallic,
                    calc('SUBTRACT', 1.0, mul(pits, 0.91)),
                    1190, 170, True)

    roughness = add(rough - 0.095, mul(medium, 0.19))
    roughness = add(roughness, mul(pits, 0.21))
    roughness = calc('SUBTRACT', roughness, mul(rub, 0.205),
                     1190, -50, True)

    height = add(mul(grain, 0.32), mul(chips, 0.25))
    height = add(height, mul(lost, -0.32))
    height = add(height, mul(pits, 0.28))
    bump = node('ShaderNodeBump', 1390, -270)
    bump.inputs['Distance'].default_value = 0.00065
    bump.inputs['Strength'].default_value = 0.34
    links.new(height, bump.inputs['Height'])

    bsdf = node('ShaderNodeBsdfPrincipled', 1640, 350)
    links.new(color, bsdf.inputs['Base Color'])
    links.new(metallic, bsdf.inputs['Metallic'])
    links.new(roughness, bsdf.inputs['Roughness'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    output = node('ShaderNodeOutputMaterial', 1960, 350)
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    materials.append(mat)
    return len(materials) - 1


IVORY = finish(
    'Heron | Chalked rail enamel',
    (0.585, 0.574, 0.474), (0.709, 0.683, 0.565),
    (0.235, 0.265, 0.266), 0.46, 0.045, 0.76, 0.08, 0.41, 1
)
HAND = finish(
    'Heron | Rubbed handrail',
    (0.585, 0.582, 0.498), (0.714, 0.697, 0.592),
    (0.314, 0.353, 0.360), 0.39, 0.105, 0.56, 0.83, 0.30, 2
)
GREEN = finish(
    'Heron | Deck green steel',
    (0.103, 0.178, 0.152), (0.157, 0.235, 0.198),
    (0.168, 0.203, 0.195), 0.49, 0.055, 0.92, 0.04, 0.81, 3
)
NAVY = finish(
    'Heron | Deep blue hull enamel',
    (0.016, 0.046, 0.102), (0.029, 0.074, 0.145),
    (0.132, 0.165, 0.192), 0.42, 0.07, 0.79, 0.02, 0.67, 4
)
IRON = finish(
    'Heron | Blackened forged iron',
    (0.054, 0.068, 0.071), (0.102, 0.117, 0.119),
    (0.248, 0.271, 0.274), 0.43, 0.72, 0.78, 0.17, 0.77, 5
)
GALV = finish(
    'Heron | Worn galvanised fittings',
    (0.227, 0.262, 0.272), (0.311, 0.343, 0.342),
    (0.365, 0.392, 0.391), 0.36, 0.83, 0.44, 0.26, 0.48, 6
)
POLISH = finish(
    'Heron | Wet contact steel',
    (0.285, 0.325, 0.333), (0.395, 0.427, 0.427),
    (0.463, 0.493, 0.495), 0.30, 0.91, 0.29, 0.38, 0.30, 7
)
BUFF = finish(
    'Heron | Oxidised ochre machinery paint',
    (0.334, 0.172, 0.067), (0.439, 0.249, 0.108),
    (0.215, 0.204, 0.174), 0.46, 0.075, 0.91, 0.04, 0.71, 8
)
CHAIN = finish(
    'Heron | Oil darkened chain',
    (0.070, 0.079, 0.075), (0.149, 0.152, 0.139),
    (0.301, 0.321, 0.311), 0.37, 0.78, 0.84, 0.22, 0.89, 9
)
DARK = finish(
    'Heron | Oily recesses',
    (0.010, 0.015, 0.018), (0.028, 0.036, 0.036),
    (0.080, 0.095, 0.098), 0.54, 0.22, 0.35, 0.0, 0.94, 10
)

# --------------------------------------------------------------------
# Geometry builder. All components are closed solids in a single mesh.
# Ring winding is counterclockwise looking back along the sweep axis.
# --------------------------------------------------------------------


class Builder:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.indices = []
        self.details = []
        self.smooth = []
        self.exposure = []
        self.sharp = set()
        self.triangles = 0

    def vertex(self, p, wear=0.0):
        i = len(self.vertices)
        self.vertices.append(tuple(p))
        self.exposure.append(float(wear))
        return i

    def face(self, f, mat, detail, smooth=False):
        self.faces.append(tuple(f))
        self.indices.append(mat)
        self.details.append(float(detail))
        self.smooth.append(bool(smooth))
        self.triangles += len(f) - 2

    def sharpen(self, ring):
        for i, a in enumerate(ring):
            b = ring[(i + 1) % len(ring)]
            self.sharp.add((min(a, b), max(a, b)))

    def shell(self, loops, mat, detail, smooth=True,
              wear=None, hard=(), closed=False, capmat=None):
        n = len(loops[0])
        if wear is None:
            wear = [0.22] * len(loops)

        rings = []
        for k, loop in enumerate(loops):
            rings.append([self.vertex(p, wear[k]) for p in loop])

        count = len(rings) if closed else len(rings) - 1
        for k in range(count):
            a = rings[k]
            b = rings[(k + 1) % len(rings)]
            material = mat[k] if isinstance(mat, (list, tuple)) else mat
            for i in range(n):
                j = (i + 1) % n
                self.face((a[i], a[j], b[j], b[i]),
                          material, detail, smooth)

        if not closed:
            m0 = mat[0] if isinstance(mat, (list, tuple)) else mat
            m1 = mat[-1] if isinstance(mat, (list, tuple)) else mat
            if capmat is not None:
                m0, m1 = capmat
            self.face(rings[0][::-1], m0, max(0.15, detail * 0.45))
            self.face(rings[-1], m1, detail)
            if smooth:
                self.sharpen(rings[0])
                self.sharpen(rings[-1])

        for k in hard:
            self.sharpen(rings[k])
        return rings


def unit(a):
    a = V(a)
    if a.length_squared < 1.0e-16:
        raise ValueError("Degenerate sweep direction")
    return a.normalized()


def frame(axis, hint=None):
    w = unit(axis)
    if hint is None:
        hint = X if abs(w.x) < 0.88 else Y
    u = V(hint) - w * w.dot(V(hint))
    if u.length_squared < 1.0e-12:
        hint = Z if abs(w.z) < 0.9 else Y
        u = hint - w * w.dot(hint)
    u.normalize()
    return u, w.cross(u).normalized(), w


def lathe(origin, axis, profile, sides, mat, detail=0.5,
          hard=(), smooth=True, phase=0.0, hint=None, capmat=None):
    origin = V(origin)
    u, v, w = frame(axis, hint)
    radial = [
        u * math.cos(phase + TAU * j / sides)
        + v * math.sin(phase + TAU * j / sides)
        for j in range(sides)
    ]
    loops = []
    wear = []
    for item in profile:
        h, r = item[:2]
        wear.append(item[2] if len(item) > 2 else 0.23)
        center = origin + w * h
        loops.append([center + a * r for a in radial])
    return B.shell(loops, mat, detail, smooth, wear, hard,
                   capmat=capmat)


def cylinder(a, b, r, sides, mat, detail=0.5, smooth=True):
    a, b = V(a), V(b)
    return lathe(a, b - a,
                 [(0, r, 0.38), ((b - a).length, r, 0.48)],
                 sides, mat, detail, smooth=smooth)


def prism(origin, u, v, poly, bottom, top, mat, detail=0.5):
    origin = V(origin)
    u, v = unit(u), unit(v)
    w = u.cross(v).normalized()
    poly = list(poly)
    area = sum(
        poly[i][0] * poly[(i + 1) % len(poly)][1]
        - poly[(i + 1) % len(poly)][0] * poly[i][1]
        for i in range(len(poly))
    )
    if area < 0:
        poly.reverse()
    loops = [
        [origin + u * x + v * y + w * h for x, y in poly]
        for h in (bottom, top)
    ]
    return B.shell(loops, mat, detail, False, [0.44, 0.63])


def rect_points(a, b, clip=0.0):
    a, b = a * 0.5, b * 0.5
    c = min(clip, a * 0.8, b * 0.8)
    if c <= 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [
        (-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c),
        (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)
    ]


def plate(center, u, v, width, depth, thickness, mat,
          detail=0.5, clip=0.0, bevel=0.0):
    center = V(center)
    u, v = unit(u), unit(v)
    w = u.cross(v).normalized()
    if bevel <= 0:
        return prism(center, u, v, rect_points(width, depth, clip),
                     -thickness * 0.5, thickness * 0.5, mat, detail)
    bevel = min(bevel, thickness * 0.40, width * 0.12, depth * 0.12)
    levels = [
        (-thickness / 2, 0),
        (thickness / 2 - bevel, 0),
        (thickness / 2, bevel)
    ]
    loops = []
    for h, inset in levels:
        corners = rect_points(width - inset * 2, depth - inset * 2,
                              max(0.001, clip - inset * 0.4)
                              if clip else 0)
        loops.append([center + u * a + v * b + w * h
                      for a, b in corners])
    return B.shell(loops, mat, detail, False, [0.29, 0.85, 0.64])


def sweep(points, radius, sides, mat, detail=1.0, hint=None,
          closed=False, wear=0.26):
    points = [V(p) for p in points]
    loops = []
    tangents = []
    n = len(points)
    for i in range(n):
        if closed:
            a = unit(points[i] - points[(i - 1) % n])
            b = unit(points[(i + 1) % n] - points[i])
            t = unit(a + b)
        elif i == 0:
            t = unit(points[1] - points[0])
        elif i == n - 1:
            t = unit(points[-1] - points[-2])
        else:
            a = unit(points[i] - points[i - 1])
            b = unit(points[i + 1] - points[i])
            t = unit(a + b)
        tangents.append(t)

    u, v, t = frame(tangents[0], hint)
    for i, p in enumerate(points):
        t = tangents[i]
        u = u - t * u.dot(t)
        if u.length_squared < 1.0e-10:
            u, v, t = frame(t)
        else:
            u.normalize()
            v = t.cross(u).normalized()
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        loops.append([
            p + (u * math.cos(TAU * j / sides)
                 + v * math.sin(TAU * j / sides)) * r
            for j in range(sides)
        ])

    weights = wear if isinstance(wear, list) else [wear] * n
    return B.shell(loops, mat, detail, True, weights, closed=closed)


def bolt(p, axis, size=0.014, height=0.012, mat=GALV, detail=1.0):
    p, axis = V(p), unit(axis)
    lathe(p, axis, [(-0.002, size, 0.42),
                    (height, size, 0.94)],
          6, mat, detail, smooth=False,
          phase=random.uniform(0, PI / 3))


def oval(center, long_axis, width_axis, length, width,
         wire, mat, detail=1.0, segments=3, sides=5):
    # A closed, rounded oblong link with a circular wire section.
    e = unit(long_axis)
    f = unit(V(width_axis) - e * e.dot(V(width_axis)))
    normal = e.cross(f).normalized()
    center = V(center)
    a = (length - width) * 0.5
    b = width * 0.5 - wire
    path = []
    for side in (1, -1):
        for j in range(segments + 1):
            angle = (-PI / 2 + PI * j / segments
                     + (0 if side == 1 else PI))
            path.append(center + e * (side * a + b * math.cos(angle))
                        + f * (b * math.sin(angle)))
    sweep(path, wire, sides, mat, detail, normal, True, 0.56)


def round_path(points, radii, trims, steps):
    out = [V(points[0])]
    sizes = [radii[0]]
    for i in range(1, len(points) - 1):
        p0, p, p1 = V(points[i - 1]), V(points[i]), V(points[i + 1])
        trim = min(trims[i], (p - p0).length * 0.35,
                   (p1 - p).length * 0.35)
        if trim < 0.002:
            out.append(p)
            sizes.append(radii[i])
            continue
        a = p + unit(p0 - p) * trim
        b = p + unit(p1 - p) * trim
        ra = radii[i] + (radii[i - 1] - radii[i]) * trim / (p - p0).length
        rb = radii[i] + (radii[i + 1] - radii[i]) * trim / (p1 - p).length
        for j in range(steps + 1):
            t = j / steps
            s = 1 - t
            out.append(a * (s * s) + p * (2 * s * t) + b * (t * t))
            sizes.append(ra * s * s + radii[i] * 2 * s * t + rb * t * t)
    out.append(V(points[-1]))
    sizes.append(radii[-1])
    return out, sizes


def path_sampler(points):
    pts = [V(p) for p in points]
    lengths = [0.0]
    for i in range(1, len(pts)):
        lengths.append(lengths[-1] + (pts[i] - pts[i - 1]).length)

    def sample(distance):
        distance = max(0.0, min(distance, lengths[-1]))
        for i in range(1, len(pts)):
            if distance <= lengths[i]:
                t = (distance - lengths[i - 1]) / (
                    lengths[i] - lengths[i - 1])
                return pts[i - 1].lerp(pts[i], t)
        return pts[-1].copy()

    return lengths[-1], sample


# --------------------------------------------------------------------
# Measured station tables. Positive distances run forward along -Y.
# --------------------------------------------------------------------

stations = [
    (3.31, 10.45, 1.11),
    (3.31, 11.34, 1.13),
    (3.30, 12.25, 1.17),
    (3.27, 13.10, 1.42),
    (3.20, 13.97, 1.44),
    (3.14, 14.80, 1.46),
    (2.99, 15.55, 1.49),
    (2.89, 16.05, 1.51),
    (2.34, 16.96, 1.56),
    (1.43, 17.74, 1.62),
    (0.55, 18.27, 1.67),
    (0.05, 18.49, 1.70)
]

bitt_stations = [
    (3.31, 2.50, 0.77),
    (3.31, 5.40, 0.77),
    (3.31, 8.50, 0.77),
    (3.31, 11.12, 0.78),
    (3.04, 15.29, 1.14)
]

roller_stations = [
    (2.71, 16.35, 1.24, 1.31),
    (2.01, 17.24, 1.30, 1.36)
]

scupper_stations = [1.40, 3.60, 6.65, 8.80, 11.80]
hanger_stations = [(1.10, 0.77), (6.01, 0.77), (11.58, 0.80)]
tyre_stations = [4.50, 9.22]


def station_point(side, index):
    x, y, z = stations[index]
    return V((side * x, -y, z))


def railwork(q):
    rail_n = q['rail']
    post_n = q['post']

    # Two continuous, bent rail tubes. The rise at the break of the
    # forecastle follows the measured stations, including the midrail.
    for level in (0, 1):
        route, radii, trims = [], [], []

        def route_point(side, i):
            x, y, z = stations[i]
            if level:
                z += 0.34
                r = [0.032, 0.032, 0.034, 0.044, 0.045, 0.045,
                     0.046, 0.046, 0.049, 0.049, 0.045, 0.041][i]
            else:
                r = [0.023, 0.023, 0.025, 0.034, 0.035, 0.035,
                     0.037, 0.037, 0.040, 0.040, 0.038, 0.034][i]
            route.append(V((side * x, -y, z)))
            radii.append(r)
            trims.append([
                0, 0, 0.102, 0.115, 0, 0.075,
                0.062, 0.140, 0.175, 0.175, 0.120, 0.04
            ][i])

        for i in range(1, 11):
            route_point(1, i)
        route.append(V((0, -18.512, 1.70 + 0.34 * level)))
        radii.append(0.040 if level else 0.034)
        trims.append(0.117)
        for i in range(10, 0, -1):
            route_point(-1, i)

        path, rr = round_path(route, radii, trims, q['bend'])
        sweep(path, rr, rail_n if level else rail_n - 2,
              HAND if level else IVORY, 1.0, Z,
              wear=0.32 if level else 0.23)

    # Stanchions with integral flared sockets and clipped foundation plates.
    for side in (-1, 1):
        for i, (x, y, z) in enumerate(stations):
            p = station_point(side, i)
            bottom = z - 0.34
            crown = z + 0.34

            if i == 11:
                p.x = side * 0.074
                p.y = -18.484

            if i == 1:
                # The forward bitt and the gate receiver share a foundation.
                p.y -= 0.014

            if i == 11:
                tangent = X
                transverse = Y
            else:
                prev = station_point(side, max(0, i - 1))
                nex = station_point(side, min(11, i + 1))
                tangent = nex - prev
                tangent.z = 0
                tangent.normalize()
                transverse = tangent.cross(Z).normalized()

            foot = V((p.x, p.y, bottom))
            if i == 11:
                plate(foot + Z * 0.011, X, Y,
                      0.109, 0.152, 0.022, GREEN, 0.75, 0.015)
                for sign in (-1, 1):
                    bolt(foot + Y * (sign * 0.053) + Z * 0.022,
                         Z, 0.010, 0.010, GALV, 0.75)
            elif i != 1:
                plate(foot + Z * 0.011, transverse, tangent,
                      0.184, 0.135, 0.022, GREEN, 1.0, 0.020,
                      0.0035 if q['foot_bevel'] else 0.0)
                for sign in (-1, 1):
                    bolt(foot + transverse * (0.071 * sign) + Z * 0.022,
                         Z, 0.0135, 0.012, GALV, 1.0)

            if i == 11:
                # Narrow cheeks leave the centreline chain lead clear.
                profile = [
                    (0.014, 0.045, 0.57),
                    (0.030, 0.045, 0.76),
                    (0.045, 0.036, 0.52),
                    (0.245, 0.033, 0.22),
                    (0.310, 0.042, 0.31),
                    (0.674, 0.043, 0.35)
                ]
                lathe(foot, Z, profile, post_n,
                      [GREEN, GREEN, IVORY, IVORY, IVORY],
                      1.0, hard=(1, 2))
            else:
                height = crown - bottom
                if i == 0:
                    height += 0.030
                elif i == 1:
                    height += 0.015
                else:
                    height -= 0.009

                r = 0.046 if i < 3 else 0.048
                profile = [
                    (0.012, 0.063, 0.48),
                    (0.029, 0.063, 0.82),
                    (0.039, 0.056, 0.58),
                    (0.094, 0.056, 0.48),
                    (0.106, r, 0.71),
                    (height, r, 0.42)
                ]
                lathe(foot, Z, profile, post_n,
                      [GREEN, GREEN, GREEN, GREEN, IVORY],
                      1.0, hard=(1, 2, 3, 4))

            if i == 0:
                lathe(V((p.x, p.y, crown)), Z,
                      [(0.015, 0.047, 0.38),
                       (0.032, 0.047, 0.84),
                       (0.040, 0.039, 0.91)],
                      post_n, HAND, 1.0, hard=(1,))

            # Substantial reinforcing webs on the loaded gate posts.
            if i in (0, 2, 3):
                for sign in (-1, 1):
                    u = transverse * sign
                    prism(foot, u, Z,
                          [(0.036, 0.020), (0.080, 0.020),
                           (0.050, 0.106), (0.036, 0.116)],
                          -0.006, 0.006, GREEN, 0.8)

    # Chain clears the deck through a small centreline fairlead.
    cylinder((-0.120, -18.449, 1.377),
             (0.120, -18.449, 1.377),
             0.027, 10, IRON, 0.75)
    lathe((0, -18.449, 1.377), X,
          [(-0.051, 0.049, 0.76), (-0.035, 0.049, 0.55),
           (-0.026, 0.040, 0.77), (0.026, 0.040, 0.77),
           (0.035, 0.049, 0.55), (0.051, 0.049, 0.76)],
          12, POLISH, 0.85, hard=(1, 2, 3, 4))


def chain_gates(q):
    # The aft two short bays are closed by taut, removable guard chains.
    # The hooks and their keepers are modelled in their secured position.
    for side in (-1, 1):
        for tier in (0, 1):
            base_z = 1.11 + 0.34 * tier
            x = side * 3.31

            def gate(d, dz=0.0, dx=0.0):
                return V((x + dx, -10.45 - d,
                          base_z + 0.020 * d / 0.89 + dz))

            def line(d):
                t = d / 0.89
                return gate(d, -0.022 * 4 * t * (1 - t))

            # Welded D eyes. The far eye lies horizontally to receive
            # the vertical jaw of the pelican hook.
            for end in (0, 1):
                a = 0.0 if not end else 0.89
                sign = 1 if not end else -1
                across = Z if not end else X
                path = [
                    gate(a + sign * 0.033) - across * 0.027,
                    gate(a + sign * 0.079) - across * 0.027,
                    gate(a + sign * 0.098) - across * 0.020,
                    gate(a + sign * 0.107),
                    gate(a + sign * 0.098) + across * 0.020,
                    gate(a + sign * 0.079) + across * 0.027,
                    gate(a + sign * 0.033) + across * 0.027
                ]
                sweep(path, 0.009, 6, GALV, 1.0,
                      X if not end else Z, wear=0.72)

            for j in range(9):
                d = 0.130 + j * 0.0612
                p = line(d)
                tangent = unit(line(d + 0.002) - line(d - 0.002))
                width_axis = X if j % 2 == 0 else Z
                oval(p, tangent, width_axis,
                     0.0875, 0.044, 0.0067,
                     GALV if (j + tier) % 5 else IRON,
                     1.0, q['gate_arc'], q['link_wire'])

            # Forged, recurved hook body.
            datum = gate(0)
            hook_poly = [
                (0.673, -0.023), (0.711, -0.026),
                (0.758, -0.025), (0.777, -0.024),
                (0.795, -0.017), (0.804, -0.003),
                (0.804, 0.014), (0.796, 0.026),
                (0.780, 0.029), (0.763, 0.020),
                (0.760, 0.013), (0.779, 0.016),
                (0.787, 0.010), (0.787, -0.001),
                (0.780, -0.008), (0.750, -0.007),
                (0.696, -0.005), (0.673, -0.008)
            ]
            hook_poly = [(a, b + a * 0.02247) for a, b in hook_poly]
            prism(datum, -Y, Z, hook_poly, -0.009,
                  0.009, POLISH, 1.0)

            oval(gate(0.662, -0.017), -Y, Z,
                 0.066, 0.042, 0.0075, GALV, 1.0, 3, 6)

            # Over-centre lever, retaining sleeve and pivot.
            lever = [
                (0.673, 0.003), (0.686, -0.008),
                (0.707, -0.006), (0.756, 0.010),
                (0.784, 0.013), (0.787, 0.023),
                (0.761, 0.024), (0.703, 0.011),
                (0.681, 0.017)
            ]
            lever = [(a, b + a * 0.02247) for a, b in lever]
            prism(datum, -Y, Z, lever, -0.0065, 0.0065, GALV, 1.0)
            plate(gate(0.710, -0.004), X, -Y,
                  0.027, 0.019, 0.043, IRON, 1.0, 0.003)
            cylinder(gate(0.683, -0.006, -0.015),
                     gate(0.683, -0.006, 0.015),
                     0.008, 7, POLISH, 1.0)


def bitts_and_rollers(q):
    n = q['bitt']

    for side in (-1, 1):
        for k, (x, y, z) in enumerate(bitt_stations):
            c = V((side * x, -y, z))
            plate(c, X, Y, 0.220, 0.560, 0.050,
                  GREEN, 1.0, 0.027, 0.005)

            for u in (-1, 1):
                for v in (-1, 1):
                    p = c + X * (u * 0.083) + Y * (v * 0.238)
                    bolt(p + Z * 0.025, Z, 0.012, 0.011,
                         GALV, 1.0)

            for end in (-1, 1):
                dy = end * 0.160
                if k == 3 and end == -1:
                    dy += 0.013
                p = c + Y * dy

                # Hollow-looking rolled lips are represented as a solid
                # crown above the load bearing mooring barrel.
                profile = [
                    (0.018, 0.083, 0.50),
                    (0.035, 0.083, 0.74),
                    (0.048, 0.069, 0.66),
                    (0.202, 0.069, 0.29),
                    (0.220, 0.083, 0.70),
                    (0.227, 0.090, 0.94),
                    (0.250, 0.090, 0.97),
                    (0.260, 0.080, 0.82)
                ]
                lathe(p, Z, profile, n,
                      [GREEN, GREEN, IRON, IRON, POLISH, POLISH, IRON],
                      1.0, hard=(1, 2, 3, 5, 6),
                      capmat=(GREEN, IRON))

        for x, y, z, head in roller_stations:
            p = V((side * x, -y, z))
            h = head - z
            lathe(p, Z,
                  [(-0.075, 0.107, 0.48),
                   (-0.057, 0.111, 0.69),
                   (-0.045, 0.096, 0.62),
                   (h - 0.026, 0.096, 0.45),
                   (h - 0.018, 0.136, 0.73),
                   (h + 0.008, 0.140, 0.91),
                   (h + 0.020, 0.126, 0.84)],
                  n + 2, [GREEN, GREEN, IRON, POLISH, POLISH, IRON],
                  1.0, hard=(1, 2, 3, 4, 5))
            bolt(p + Z * (h + 0.020), Z, 0.028,
                 0.011, GALV, 1.0)


def windlass(q):
    # Foredeck windlass, with two warping drums and a central cable lifter.
    c = V((0, -16.94, 1.57))
    n = q['drum']

    plate((0, -16.91, 1.297), X, Y,
          0.740, 0.870, 0.094, GREEN, 0.9, 0.044, 0.009)
    plate((0, -16.91, 1.337), X, Y,
          0.712, 0.809, 0.019, BUFF, 0.85, 0.026)

    for sx in (-1, 1):
        for sy in (-1, 1):
            bolt((sx * 0.313, -16.91 + sy * 0.369, 1.346),
                 Z, 0.022, 0.018, GALV, 0.9)

    cylinder(c - X * 0.459, c + X * 0.459,
             0.071, n, IRON, 0.65)

    for side in (-1, 1):
        direction = X * side
        # Bearing pedestal and its inboard gusset.
        pedestal = [
            (-0.224, -0.226), (0.224, -0.226),
            (0.211, -0.187), (0.113, 0.018),
            (0.076, 0.067), (-0.076, 0.067),
            (-0.113, 0.018), (-0.211, -0.187)
        ]
        prism(c + direction * 0.410, Y, Z, pedestal,
              -0.022, 0.022, BUFF, 0.95)
        plate(c + direction * 0.375 - Z * 0.218,
              X, Y, 0.123, 0.477, 0.035, BUFF, 0.9, 0.018)

        for sy in (-1, 1):
            prism(c + Y * (0.126 * sy), direction, Z,
                  [(0.319, -0.214), (0.409, -0.214),
                   (0.409, -0.074), (0.385, -0.074)],
                  -0.009, 0.009, BUFF, 0.85)
            bolt(c + direction * 0.365 + Y * (sy * 0.203)
                 - Z * 0.200, Z, 0.018, 0.015, GALV, 0.9)

        # Drum body and rolled rim flanges retain the old transverse extent.
        lathe(c, direction,
              [(0.105, 0.154, 0.55),
               (0.134, 0.170, 0.73),
               (0.164, 0.166, 0.39),
               (0.326, 0.166, 0.39),
               (0.351, 0.171, 0.72),
               (0.380, 0.158, 0.57)],
              n, [IRON, POLISH, IRON, POLISH, IRON],
              1.0, hard=(1, 2, 3, 4))

        for rpos in (0.120, 0.370):
            lathe(c, direction,
                  [(rpos - 0.032, 0.196, 0.48),
                   (rpos - 0.024, 0.213, 0.81),
                   (rpos - 0.012, 0.220, 0.95),
                   (rpos + 0.013, 0.220, 0.95),
                   (rpos + 0.025, 0.211, 0.76),
                   (rpos + 0.032, 0.194, 0.59)],
                  n, [BUFF, BUFF, POLISH, BUFF, BUFF],
                  1.0, hard=(1, 2, 3, 4), capmat=(BUFF, BUFF))

        # External bearing flange, gland and bolt circle.
        lathe(c, direction,
              [(0.421, 0.098, 0.46),
               (0.437, 0.098, 0.72),
               (0.441, 0.077, 0.66),
               (0.451, 0.077, 0.75),
               (0.460, 0.059, 0.79)],
              max(12, n - 4), [GREEN, GREEN, IRON, GALV],
              1.0, hard=(1, 2, 3))
        for j in range(6):
            a = TAU * j / 6 + PI / 6
            p = (c + direction * 0.437
                 + Y * (0.084 * math.cos(a))
                 + Z * (0.084 * math.sin(a)))
            bolt(p, direction, 0.010, 0.010, GALV, 1.0)

    # Recessed central gypsy between the two inner flanges.
    lathe(c, X,
          [(-0.105, 0.149, 0.61), (-0.077, 0.169, 0.84),
           (-0.049, 0.169, 0.91), (-0.034, 0.152, 0.63),
           (0.034, 0.152, 0.63), (0.049, 0.169, 0.91),
           (0.077, 0.169, 0.84), (0.105, 0.149, 0.61)],
          n, [IRON, POLISH, IRON, CHAIN, IRON, POLISH, IRON],
          0.85, hard=(1, 2, 3, 4, 5, 6))

    # Low spurling-pipe mouth and its dark steel throat.
    sp = V((0, -16.743, 1.346))
    lathe(sp, Z,
          [(-0.006, 0.093, 0.56), (0.018, 0.093, 0.68),
           (0.042, 0.079, 0.91), (0.050, 0.072, 0.97)],
          12, GREEN, 0.75, hard=(1, 2), capmat=(GREEN, DARK))
    cylinder(sp + Z * 0.048, sp + Z * 0.052,
             0.055, 12, DARK, 0.65)

    # Chain running from the stem over the cable lifter and into the pipe.
    # The forward vertical drop is centred on the original nine discs.
    path = [
        V((0, -18.548, 0.550)),
        V((0, -18.548, 1.368))
    ]
    for j in range(1, 8):
        a = PI * 0.5 * j / 7
        path.append(V((0, -18.453 - 0.095 * math.cos(a),
                       1.368 + 0.095 * math.sin(a))))
    path += [
        V((0, -18.160, 1.468)),
        V((0, -17.825, 1.473)),
        V((0, -17.410, 1.620))
    ]

    for j in range(14):
        a = 0.349 - j * (0.349 + PI * 0.5) / 13
        path.append(V((0, -16.94 - 0.198 * math.sin(a),
                       1.57 + 0.198 * math.cos(a))))
    path.append(V((0, -16.742, 1.392)))

    distance, sample = path_sampler(path)
    count = max(2, round(distance / 0.104))
    pitch = distance / count

    for j in range(count + 1):
        d = j * pitch
        p = sample(d)
        along = unit(sample(d + 0.035) - sample(d - 0.035))
        across = X if j % 2 == 0 else along.cross(X).normalized()
        width = 0.103 if d < 0.75 else 0.082
        oval(p, along, across, pitch + 0.0385, width,
             0.0098, CHAIN if j % 5 else GALV,
             0.9 if d > 0.80 else 0.5,
             q['anchor_arc'], q['link_wire'])


def scuppers(q):
    # Hinged steel freeing-port covers on the hull sides.
    for side in (-1, 1):
        outward = X * side
        for y in scupper_stations:
            c = V((side * 3.410, -y, 0.160))
            plate(c, Y, Z, 0.400, 0.150, 0.020,
                  NAVY, 0.5, 0.017)
            plate(c + outward * 0.012, Y, Z,
                  0.349, 0.103, 0.010, DARK, 0.45, 0.012)
            plate(c + outward * 0.020, Y, Z,
                  0.330, 0.090, 0.012, NAVY, 0.55, 0.011)

            hinge = c + outward * 0.027 + Z * 0.060
            cylinder(hinge - Y * 0.193, hinge + Y * 0.193,
                     0.010, 6, GALV, 0.5)
            for sign in (-1, 1):
                p = hinge + Y * (sign * 0.127)
                cylinder(p - Y * 0.025, p + Y * 0.025,
                         0.015, 6, IRON, 0.5)
                plate(p - Z * 0.020 - outward * 0.008,
                      Y, Z, 0.042, 0.045, 0.012,
                      NAVY, 0.45, 0.0)

            if q['scupper_bolts']:
                for sign in (-1, 1):
                    bolt(c + Y * (sign * 0.179)
                         - Z * 0.042 + outward * 0.010,
                         outward, 0.008, 0.006, GALV, 0.5)


def fender_hardware(q):
    # Steel cantilever hangers. The original flexible fenders and their
    # soft necks are intentionally absent.
    for side in (-1, 1):
        out = X * side
        for y, z in hanger_stations:
            c = V((side * 3.16, -y, z))
            prism(c, out, Z,
                  [(-0.150, -0.038), (0.088, -0.038),
                   (0.150, -0.009), (0.150, 0.033),
                   (0.115, 0.045), (-0.150, 0.045)],
                  -0.015, 0.015, GREEN, 0.7)
            for a in (-0.105, 0.075):
                bolt(c + out * a + Y * 0.015, Y,
                     0.012, 0.009, GALV, 0.7)

            start = V((side * 3.292, -y, z + 0.029))
            arm = [
                start,
                V((side * 3.498, -y, z + 0.029)),
                V((side * 3.540, -y, z + 0.025)),
                V((side * 3.568, -y, z + 0.007)),
                V((side * 3.579, -y, z - 0.023)),
                V((side * 3.579, -y, z - 0.228))
            ]
            sweep(arm, 0.015, 7, GALV, 0.65, Y, wear=0.57)

            # The forged eye at the hanging end belongs to the bracket.
            p = V((side * 3.579, -y, z - 0.245))
            oval(p, Z, out, 0.079, 0.052, 0.008,
                 IRON, 0.6, 3, 5)

    # Fixed suspension chains and pad eyes for the separate tyre fenders.
    for side in (-1, 1):
        for station in tyre_stations:
            for end in (-1, 1):
                start = V((side * 3.330, -(station + end * 0.225), 0.760))
                finish_point = V((side * 3.540,
                                  -(station + end * 0.135), 0.495))
                e = unit(finish_point - start)
                across = unit(Y - e * e.dot(Y))
                normal = e.cross(across).normalized()

                plate(start + Z * 0.025 - X * (side * 0.013),
                      X, Y, 0.097, 0.061, 0.042,
                      GREEN, 0.65, 0.009)

                # Welded bow shackle and captive cross pin.
                path = [
                    start - across * 0.022 - e * 0.014,
                    start - across * 0.022 + e * 0.032,
                    start - across * 0.016 + e * 0.051,
                    start + e * 0.060,
                    start + across * 0.016 + e * 0.051,
                    start + across * 0.022 + e * 0.032,
                    start + across * 0.022 - e * 0.014
                ]
                sweep(path, 0.010, 6, GALV, 0.72, normal, wear=0.58)
                cylinder(start - across * 0.034,
                         start + across * 0.034,
                         0.011, 6, IRON, 0.7)

                for k in range(4):
                    d = 0.086 + k * 0.083
                    p = start + e * d
                    width_axis = normal if k % 2 == 0 else across
                    oval(p, e, width_axis,
                         0.113, 0.061, 0.0076,
                         CHAIN if k != 3 else GALV,
                         0.55, q['hanger_arc'], q['link_wire'])


# --------------------------------------------------------------------
# Select tessellation by measuring the actual finished topology.
# The silhouettes of the main tubes and windlass take priority.
# --------------------------------------------------------------------

def build(q):
    global B
    B = Builder()
    random.seed(18763)
    railwork(q)
    chain_gates(q)
    bitts_and_rollers(q)
    windlass(q)
    scuppers(q)
    fender_hardware(q)
    return B


quality = {
    'rail': 10,
    'post': 10,
    'bitt': 10,
    'drum': 16,
    'bend': 2,
    'gate_arc': 3,
    'anchor_arc': 3,
    'hanger_arc': 3,
    'link_wire': 5,
    'foot_bevel': False,
    'scupper_bolts': False
}

limit = 30000
best = build(quality)

# A compact fallback also preserves every measured fitting and link.
if best.triangles > limit:
    for key, value in [
        ('hanger_arc', 2),
        ('anchor_arc', 2),
        ('post', 9),
        ('bitt', 9),
        ('gate_arc', 2),
        ('drum', 14),
        ('rail', 9),
        ('post', 8),
        ('bitt', 8),
        ('link_wire', 4)
    ]:
        quality[key] = value
        best = build(quality)
        if best.triangles <= limit:
            break

if best.triangles > limit:
    raise RuntimeError("The closed geometry exceeds the triangle budget")

upgrades = [
    ('rail', 12),
    ('drum', 18),
    ('post', 11),
    ('bitt', 12),
    ('bend', 3),
    ('foot_bevel', True),
    ('gate_arc', 3),
    ('anchor_arc', 3),
    ('hanger_arc', 3),
    ('rail', 14),
    ('post', 12),
    ('drum', 20),
    ('scupper_bolts', True),
    ('bitt', 13),
    ('gate_arc', 4),
    ('anchor_arc', 4),
    ('rail', 16),
    ('post', 13),
    ('drum', 22),
    ('bend', 4),
    ('bitt', 14),
    ('link_wire', 6),
    ('hanger_arc', 4),
    ('rail', 18),
    ('drum', 24),
    ('post', 14),
    ('bitt', 15)
]

for key, value in upgrades:
    if quality[key] >= value:
        continue
    trial = dict(quality)
    trial[key] = value
    candidate = build(trial)
    if candidate.triangles <= limit:
        best = candidate
        quality = trial

# Spend any final small allowance where the curvature is most visible.
for key, maximum in [('drum', 28), ('rail', 20),
                     ('post', 16), ('bitt', 16)]:
    while quality[key] < maximum:
        trial = dict(quality)
        trial[key] += 1
        candidate = build(trial)
        if candidate.triangles > limit:
            break
        best = candidate
        quality = trial

B = best

# --------------------------------------------------------------------
# One static mesh, one object, ship-space origin. No UV layers.
# --------------------------------------------------------------------

mesh = bpy.data.meshes.new('HeronRails')
mesh.from_pydata(B.vertices, [], B.faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = B.indices[i]
    poly.use_smooth = B.smooth[i]

sharp_attr = mesh.attributes.get('sharp_edge')
if sharp_attr is None:
    sharp_attr = mesh.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE')

for edge in mesh.edges:
    a, b = edge.vertices
    if (min(a, b), max(a, b)) in B.sharp:
        sharp_attr.data[edge.index].value = True

detail_attr = mesh.attributes.new('detail', 'FLOAT', 'FACE')
detail_attr.data.foreach_set('value', B.details)

wear_attr = mesh.attributes.new('exposure', 'FLOAT', 'POINT')
wear_attr.data.foreach_set('value', B.exposure)

# All primitives have consistent outward winding. Validate that each
# separate welded or overlapping solid is closed and consistently wound.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError("Unexpected open or non-manifold component")

if any(not edge.is_contiguous for edge in bm.edges):
    bm.free()
    raise RuntimeError("Inconsistent face winding")

# Independently check signed volumes, including the closed chain sweeps.
# Reverse an entire connected shell only when its signed volume is negative.
bm.faces.ensure_lookup_table()
unvisited = set(bm.faces)
reversed_any = False

while unvisited:
    first = unvisited.pop()
    stack = [first]
    component = [first]
    while stack:
        face = stack.pop()
        for edge in face.edges:
            for neighbor in edge.link_faces:
                if neighbor in unvisited:
                    unvisited.remove(neighbor)
                    stack.append(neighbor)
                    component.append(neighbor)

    reference = component[0].verts[0].co.copy()
    signed_volume = 0.0
    for face in component:
        verts = list(face.verts)
        a = verts[0].co - reference
        for j in range(1, len(verts) - 1):
            b = verts[j].co - reference
            c = verts[j + 1].co - reference
            signed_volume += a.dot(b.cross(c))

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)
        reversed_any = True

if reversed_any:
    bm.normal_update()
    bm.to_mesh(mesh)

bm.free()
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > limit:
    raise RuntimeError("Final evaluated triangle count exceeds 30000")

obj = bpy.data.objects.new('HeronRails', mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
