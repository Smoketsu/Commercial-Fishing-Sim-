import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(340926)
PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

# NorthboundDeck
# Ship coordinates, metres. The deck datum is deliberately not the
# bottom of the mesh. The two side galleries continue over adjoining
# sections of the vessel.

# --------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------

materials = []


class Paint:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.count = 0
        self.out = self.node('ShaderNodeOutputMaterial')
        self.bs = self.node('ShaderNodeBsdfPrincipled')
        self.links.new(self.bs.outputs['BSDF'], self.out.inputs['Surface'])
        self.coord = self.node('ShaderNodeTexCoord').outputs['Object']
        xyz = self.node('ShaderNodeSeparateXYZ')
        self.put(xyz.inputs[0], self.coord)
        self.x, self.y, self.z = xyz.outputs[0], xyz.outputs[1], xyz.outputs[2]

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.count
        n.location = (-230 * (i % 12), -170 * (i // 12))
        self.count += 1
        return n

    def put(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None, clamp=False):
        n = self.node('ShaderNodeMath')
        n.operation = operation
        n.use_clamp = clamp
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def maximum(self, *args):
        v = args[0]
        for a in args[1:]:
            v = self.op('MAXIMUM', v, a)
        return v

    def minimum(self, *args):
        v = args[0]
        for a in args[1:]:
            v = self.op('MINIMUM', v, a)
        return v

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def sat(self, a):
        return self.op('MULTIPLY', a, 1.0, True)

    def ramp(self, value, a, b):
        return self.op('MULTIPLY', self.sub(value, a), 1.0 / (b - a), True)

    def inv(self, a):
        return self.sub(1.0, a)

    def mix(self, fac, a, b):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        self.put(n.inputs[0], fac)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def scale_color(self, color, factor):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[1], color)
        self.put(n.inputs[2], factor)
        return n.outputs[0]

    def vector_scale(self, factors):
        n = self.node('ShaderNodeVectorMath')
        n.operation = 'MULTIPLY'
        self.put(n.inputs[0], self.coord)
        n.inputs[1].default_value = factors
        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.6, vec=None,
              distortion=0.0):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], self.coord if vec is None else vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def attr(self, name):
        n = self.node('ShaderNodeAttribute')
        n.attribute_name = name
        return n.outputs['Fac']

    def periodic(self, a, period):
        t = self.add(self.mul(a, 1.0 / period), 0.5)
        return self.mul(
            self.absolute(self.sub(self.op('FRACT', t), 0.5)),
            period
        )

    def rect_dist(self, cx, cy, hx, hy):
        return self.maximum(
            self.sub(self.absolute(self.sub(self.x, cx)), hx),
            self.sub(self.absolute(self.sub(self.y, cy)), hy)
        )

    def finish(self, color, metallic, roughness, height, distance,
               strength=0.65):
        self.put(self.bs.inputs['Base Color'], color)
        self.put(self.bs.inputs['Metallic'], metallic)
        self.put(self.bs.inputs['Roughness'], roughness)
        bump = self.node('ShaderNodeBump')
        bump.inputs['Distance'].default_value = distance
        bump.inputs['Strength'].default_value = strength
        self.put(bump.inputs['Height'], height)
        self.links.new(bump.outputs['Normal'], self.bs.inputs['Normal'])
        self.out.location = (650, 0)
        self.bs.location = (300, 0)
        bump.location = (30, -400)
        materials.append(self.mat)
        return len(materials) - 1


def make_deck():
    p = Paint('Deck | aggregate paint, frame set and field welds')
    add, sub, mul = p.add, p.sub, p.mul
    mx, mn = p.maximum, p.minimum
    ab, ramp = p.absolute, p.ramp

    broad = p.noise(0.43, 4.0, 0.61, distortion=0.16)
    mid = p.noise(3.8, 4.0, 0.66)
    chip = p.noise(29.0, 3.5, 0.69)
    grain = p.noise(245.0, 2.0, 0.68)
    scratches = p.noise(
        1.0, 2.5, 0.61,
        p.vector_scale((145.0, 17.0, 45.0)), 0.13
    )
    roller = p.noise(
        1.0, 2.0, 0.55,
        p.vector_scale((1.65, 0.81, 1.7)), 0.12
    )

    # Fabrication seams. Stagger the transverse welds at plate joints.
    sx = add(p.x, 4.49)
    plate = p.op('FLOOR', mul(sx, 1.0 / 1.796))
    dx = p.periodic(sx, 1.796)
    stagger = mul(p.op('MODULO', plate, 2.0), 2.025)
    dy = p.periodic(add(add(p.y, 26.50), stagger), 4.05)
    joint = mn(dx, dy, ab(add(p.y, 26.50)))
    seam_dist = add(joint, mul(sub(chip, 0.5), 0.004))
    weld = ramp(seam_dist, 0.0125, 0.002)
    toe = mul(ramp(seam_dist, 0.027, 0.010),
              ramp(seam_dist, 0.004, 0.012))
    weld_phase = add(mul(add(p.x, p.y), 680.0), mul(mid, 4.3))
    ripples = add(0.79, mul(p.op('SINE', weld_phase), 0.21))

    # Locations of the flush hole liners and the machinery service plate.
    h1 = p.rect_dist(-1.95, -24.15, 0.5, 0.55)
    h2 = p.rect_dist(-2.825, -10.90, 0.515, 0.5)
    stair = p.rect_dist(1.60, -28.475, 0.62, 1.445)
    service = ab(p.rect_dist(-0.78, -22.265, 0.47, 0.99))
    distance = mn(ab(h1), ab(h2), ab(stair))
    liner = ramp(distance, 0.071, 0.062)
    liner_weld = ramp(ab(sub(distance, 0.068)), 0.011, 0.002)
    service_joint = ramp(service, 0.009, 0.002)

    side_width = p.op('LESS_THAN', p.y, -26.50)
    edge_x = sub(sub(4.49, mul(side_width, 0.55)), ab(p.x))
    edge_y = mn(ab(add(p.y, 10.31)), ab(add(p.y, 29.92)))
    outer = mn(edge_x, edge_y)
    corners = mx(
        ramp(outer, 0.57, 0.025),
        ramp(distance, 0.32, 0.035),
        mul(ramp(service, 0.15, 0.018), 0.58),
        ramp(p.rect_dist(0.0, -26.23, 0.42, 0.24), 0.52, 0.0)
    )
    foot_dist = mn(
        p.rect_dist(-4.19, -11.0, 0.175, 0.375),
        p.rect_dist(-4.19, -24.9, 0.175, 0.375),
        p.rect_dist(4.19, -24.9, 0.175, 0.375)
    )
    feet = ramp(foot_dist, 0.26, 0.015)
    corners = mx(corners, feet)

    # Broken traffic lanes, with the cross-deck routes connecting them.
    drift = add(mul(sub(broad, 0.5), 0.61),
                mul(sub(mid, 0.5), 0.15))
    lane_x = add(p.x, drift)
    lane_y = sub(p.y, mul(drift, 0.70))
    routes = mn(
        ab(add(lane_x, 3.29)),
        ab(sub(lane_x, 3.04)),
        ab(sub(lane_x, 0.48)),
        ab(add(lane_y, 12.17)),
        ab(add(lane_y, 23.20)),
        ab(add(lane_y, 25.24))
    )
    traffic = mul(ramp(routes, 0.72, 0.105),
                  ramp(outer, 0.07, 0.36))
    rubbed = add(
        mul(traffic, 0.58),
        add(mul(mid, 0.34), mul(chip, 0.32))
    )
    primer = ramp(rubbed, 0.733, 0.93)
    bare = mul(
        ramp(add(rubbed, mul(sub(scratches, 0.5), 0.31)),
             0.91, 1.095),
        ramp(chip, 0.35, 0.63)
    )

    repaint = mul(
        ramp(add(roller, mul(sub(chip, 0.5), 0.075)), 0.595, 0.647),
        ramp(broad, 0.34, 0.58)
    )
    color = p.mix(
        ramp(broad, 0.21, 0.80),
        (0.115, 0.139, 0.150, 1),
        (0.220, 0.242, 0.243, 1)
    )
    color = p.mix(repaint, color, (0.145, 0.181, 0.193, 1))
    color = p.scale_color(color, add(0.79, mul(mid, 0.39)))
    color = p.mix(mul(traffic, 0.26), color,
                  (0.246, 0.249, 0.232, 1))
    color = p.mix(mul(primer, 0.72), color,
                  (0.204, 0.105, 0.058, 1))
    color = p.mix(mul(weld, 0.63), color,
                  (0.122, 0.143, 0.150, 1))
    color = p.mix(mul(liner, 0.70), color,
                  (0.095, 0.116, 0.127, 1))

    rust_source = mx(mul(toe, 0.91), liner_weld, feet,
                     mul(corners, 0.75), mul(service_joint, 0.88))
    rust = mul(
        rust_source,
        ramp(add(mul(mid, 0.62), mul(chip, 0.38)), 0.49, 0.675)
    )
    rust_color = p.mix(chip, (0.057, 0.020, 0.008, 1),
                       (0.310, 0.096, 0.027, 1))
    color = p.mix(rust, color, rust_color)
    dirt = mul(corners, ramp(add(mid, mul(broad, 0.25)), 0.37, 0.814))
    color = p.mix(mul(dirt, 0.72), color,
                  (0.025, 0.034, 0.034, 1))
    salt = mul(
        mul(ramp(chip, 0.575, 0.744), ramp(mid, 0.45, 0.72)),
        mx(mul(corners, 0.8), mul(toe, 0.5))
    )
    color = p.mix(mul(salt, 0.63), color,
                  (0.450, 0.442, 0.386, 1))
    color = p.mix(bare, color, (0.405, 0.431, 0.431, 1))
    color = p.mix(mul(service_joint, 0.89), color,
                  (0.019, 0.026, 0.029, 1))

    wet = mx(
        mul(ramp(broad, 0.48, 0.69), ramp(mid, 0.31, 0.56)),
        mul(dirt, 0.83)
    )
    color = p.scale_color(color, sub(1.0, mul(wet, 0.26)))
    roughness = p.sat(
        add(sub(sub(0.78, mul(wet, 0.43)), mul(bare, 0.24)),
            mul(sub(grain, 0.5), 0.18))
    )
    metallic = mx(mul(bare, 0.89), mul(liner, 0.17))

    # The frame hollows, rolled weld crowns and anti-slip grit remain
    # entirely in the baked normal channel.
    hollow = mul(
        p.op('COSINE', mul(add(p.y, 26.5), TAU / 0.80)), 0.105
    )
    height = add(
        add(mul(grain, 0.31), mul(chip, 0.105)),
        add(hollow, mul(weld, mul(ripples, 0.66)))
    )
    height = add(height, mul(liner_weld, 0.46))
    height = sub(height, mul(toe, 0.18))
    height = sub(height, mul(service_joint, 0.62))
    height = sub(height, mul(mul(scratches, traffic), 0.14))
    return p.finish(color, metallic, roughness, height, 0.0035, 0.72)


def make_metal(name, base, patch, mode='paint',
               rough_base=0.53, corrosion=1.0):
    p = Paint(name)
    add, sub, mul = p.add, p.sub, p.mul
    ramp, mx = p.ramp, p.maximum

    edge = p.attr('exposure')
    bleed = p.attr('bleed')
    broad = p.noise(1.38, 3.5, 0.58)
    cloud = p.noise(7.5, 4.0, 0.65)
    chips = p.noise(54.0, 3.5, 0.69)
    grain = p.noise(224.0, 2.5, 0.64)
    vertical = p.noise(
        1.0, 3.3, 0.66,
        p.vector_scale((72.0, 72.0, 5.4)), 0.19
    )
    long_runs = p.noise(
        1.0, 2.0, 0.61,
        p.vector_scale((19.0, 19.0, 1.6)), 0.13
    )
    roller = p.noise(
        1.0, 2.6, 0.57,
        p.vector_scale((4.3, 2.1, 2.9)), 0.14
    )
    repair = mul(
        ramp(add(roller, mul(sub(chips, 0.5), 0.1)), 0.59, 0.66),
        ramp(broad, 0.32, 0.63)
    )
    color = p.mix(repair, base, patch)
    color = p.scale_color(color, add(0.77, mul(broad, 0.43)))
    color = p.scale_color(color, add(0.87, mul(cloud, 0.26)))

    foot = ramp(p.absolute(p.z), 0.34, 0.025)
    source = mx(mul(edge, 0.91), mul(foot, 0.47))
    breakup = add(mul(cloud, 0.49), mul(chips, 0.51))
    exposed = ramp(add(mul(source, 0.58), breakup), 0.805, 1.025)
    run_field = add(mul(vertical, 0.72), mul(long_runs, 0.28))
    runs = mul(
        bleed,
        mul(ramp(run_field, 0.53, 0.68),
            ramp(add(cloud, mul(bleed, 0.38)), 0.49, 0.83))
    )
    rust = p.sat(mul(
        mx(mul(exposed, ramp(cloud, 0.385, 0.63)),
           mul(runs, 0.85)),
        corrosion
    ))
    rust_color = p.mix(
        ramp(chips, 0.29, 0.71),
        (0.055, 0.016, 0.006, 1),
        (0.305, 0.090, 0.020, 1)
    )
    if mode == 'paint':
        primer = ramp(add(mul(source, 0.55), breakup), 0.746, 0.916)
        color = p.mix(mul(primer, 0.84), color,
                      (0.185, 0.062, 0.031, 1))
        polish = mul(exposed, ramp(cloud, 0.49, 0.27))
        color = p.mix(polish, color, (0.385, 0.408, 0.416, 1))
        metallic = mul(polish, 0.88)
    elif mode == 'steel':
        polish = mul(edge, ramp(chips, 0.30, 0.68))
        color = p.mix(mul(polish, 0.65), color,
                      (0.465, 0.484, 0.483, 1))
        metallic = sub(0.88, mul(rust, 0.81))
    else:
        polish = 0.0
        metallic = 0.035

    color = p.mix(rust, color, rust_color)
    grime = mul(
        mx(mul(foot, 0.82), mul(bleed, 0.63)),
        ramp(add(cloud, mul(broad, 0.24)), 0.405, 0.78)
    )
    color = p.mix(mul(grime, 0.65), color,
                  (0.020, 0.027, 0.026, 1))
    salt = mul(
        mx(mul(edge, 0.69), mul(foot, 0.77)),
        mul(ramp(chips, 0.57, 0.77), ramp(cloud, 0.39, 0.62))
    )
    color = p.mix(mul(salt, 0.53), color,
                  (0.464, 0.455, 0.402, 1))
    wet = mul(ramp(broad, 0.42, 0.69), ramp(cloud, 0.31, 0.59))
    color = p.scale_color(color, sub(1.0, mul(wet, 0.21)))
    rough = p.sat(
        add(
            sub(sub(rough_base, mul(wet, 0.21)), mul(polish, 0.14)),
            add(mul(rust, 0.24), mul(sub(grain, 0.5), 0.16))
        )
    )
    height = add(
        add(mul(grain, 0.32), mul(chips, 0.14)),
        sub(mul(rust, 0.35), mul(exposed, 0.28))
    )
    return p.finish(
        color, metallic, rough, height,
        0.0011 if mode == 'paint' else 0.00065, 0.64
    )


DECK = make_deck()
HULL = make_metal(
    'Bulwark | old red marine enamel',
    (0.165, 0.013, 0.011, 1), (0.262, 0.026, 0.019, 1),
    'paint', 0.55, 1.10
)
BUFF = make_metal(
    'Machinery | faded orange buff',
    (0.440, 0.170, 0.044, 1), (0.536, 0.236, 0.065, 1),
    'paint', 0.56, 1.04
)
GREY = make_metal(
    'Fabrication | battleship grey',
    (0.113, 0.145, 0.160, 1), (0.173, 0.195, 0.198, 1),
    'paint', 0.58, 1.05
)
WHITE = make_metal(
    'Gallery | chalked warm white',
    (0.536, 0.551, 0.510, 1), (0.646, 0.647, 0.588, 1),
    'paint', 0.60, 0.94
)
STEEL = make_metal(
    'Steel | wet burnished contact faces',
    (0.222, 0.246, 0.254, 1), (0.280, 0.299, 0.305, 1),
    'steel', 0.39, 0.44
)
ZINC = make_metal(
    'Steel | dull galvanised fittings',
    (0.234, 0.262, 0.262, 1), (0.310, 0.317, 0.301, 1),
    'steel', 0.51, 0.62
)
IRON = make_metal(
    'Iron | oxidised castings and scupper throats',
    (0.038, 0.047, 0.049, 1), (0.065, 0.073, 0.071, 1),
    'steel', 0.62, 1.22
)
SEAL = make_metal(
    'Seals | compressed black compound',
    (0.009, 0.013, 0.014, 1), (0.020, 0.024, 0.024, 1),
    'seal', 0.69, 0.0
)
UNDER = make_metal(
    'Underside | dark protective coating',
    (0.045, 0.064, 0.071, 1), (0.070, 0.086, 0.090, 1),
    'paint', 0.66, 1.15
)

# --------------------------------------------------------------------
# Mesh construction. Every fabricated part is a closed shell.
# The deck and its opening liners form one continuous manifold.
# --------------------------------------------------------------------

V = []
F = []
FM = []
FD = []
FS = []
WEAR = []
BLEED = []
TRIS = 0
Q = 0

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))


def clear_geometry():
    global TRIS
    V.clear()
    F.clear()
    FM.clear()
    FD.clear()
    FS.clear()
    WEAR.clear()
    BLEED.clear()
    TRIS = 0


def vertex(co, wear=0.20, bleed=0.10):
    V.append(tuple(co))
    WEAR.append(max(0.0, min(1.0, wear)))
    BLEED.append(max(0.0, min(1.0, bleed)))
    return len(V) - 1


def face(ids, mat, detail=0.5, smooth=False):
    global TRIS
    ids = tuple(ids)
    if len(ids) < 3 or len(set(ids)) != len(ids):
        raise ValueError('Degenerate fabrication face')
    F.append(ids)
    FM.append(mat)
    FD.append(detail)
    FS.append(smooth)
    TRIS += len(ids) - 2


def bridge(a, b, mat, detail=0.5, smooth=False):
    assert len(a) == len(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), mat, detail, smooth)


def basis(axis):
    w = Vector(axis).normalized()
    seed = X if abs(w.x) < 0.88 else Y
    u = (seed - w * seed.dot(w)).normalized()
    return u, w.cross(u).normalized(), w


def rect_points(hx, hy, cut=0.0):
    cut = min(cut, hx * 0.88, hy * 0.88)
    if cut < 0.00001:
        return [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    return [
        (-hx + cut, -hy), (hx - cut, -hy),
        (hx, -hy + cut), (hx, hy - cut),
        (hx - cut, hy), (-hx + cut, hy),
        (-hx, hy - cut), (-hx, -hy + cut)
    ]


def prism(points, origin, axis, low, high, mat, detail=0.5,
          wear=0.55, flow=0.37):
    u, v, w = basis(axis)
    c = Vector(origin)
    loops = []
    for k, t in enumerate((low, high)):
        loops.append([
            vertex(c + u * a + v * b + w * t, wear,
                   flow if k == 0 else flow * 0.55)
            for a, b in points
        ])
    face(reversed(loops[0]), mat, detail)
    bridge(loops[0], loops[1], mat, detail)
    face(loops[1], mat, detail)


def block(c, size, mat, detail=0.5, cut=0.0, bevel=0.0,
          axis=2, wear=0.55, flow=0.40):
    c = Vector(c)
    w = (X, Y, Z)[axis]
    u, v, w = basis(w)
    dims = Vector(size)
    hx = abs(u.dot(dims)) * 0.5
    hy = abs(v.dot(dims)) * 0.5
    hz = abs(w.dot(dims)) * 0.5
    b = min(bevel, hx * 0.38, hy * 0.38, hz * 0.40)
    cut = min(cut, hx * 0.75, hy * 0.75)
    if b > 0.00001:
        layers = [
            (-hz, b, wear * 0.65, flow * 0.60),
            (-hz + b, 0, wear, flow),
            (hz - b, 0, wear, flow * 0.63),
            (hz, b, wear * 0.75, flow * 0.24)
        ]
    else:
        layers = [
            (-hz, 0, wear, flow),
            (hz, 0, wear, flow * 0.46)
        ]
    loops = []
    for z, inset, exposure, bleed in layers:
        pts = rect_points(hx - inset, hy - inset, cut)
        loops.append([
            vertex(c + u * a + v * b0 + w * z, exposure, bleed)
            for a, b0 in pts
        ])
    face(reversed(loops[0]), mat, detail)
    for a, b0 in zip(loops, loops[1:]):
        bridge(a, b0, mat, detail)
    face(loops[-1], mat, detail)


def turn(c, axis, profile, mat, detail=0.5, n=12,
         phase=0.0, smooth=True, bands=None):
    # A lathed profile is a sequence of axial position, radius,
    # exposure and downward corrosion influence.
    u, v, w = basis(axis)
    c = Vector(c)
    loops = []
    for s, r, exposure, flow in profile:
        loop = []
        for j in range(n):
            a = phase + TAU * j / n
            loop.append(vertex(
                c + w * s + (u * cos(a) + v * sin(a)) * r,
                exposure, flow
            ))
        loops.append(loop)
    face(reversed(loops[0]), mat, detail)
    for i in range(len(loops) - 1):
        a, b = profile[i], profile[i + 1]
        ds = abs(b[0] - a[0])
        dr = abs(b[1] - a[1])
        smooth_band = smooth and ds > dr * 0.40
        m = bands.get(i, mat) if bands else mat
        bridge(loops[i], loops[i + 1], m, detail, smooth_band)
    face(loops[-1], mat, detail)


def tube(a, b, radius, mat, detail=0.5, n=10,
         bevel=0.0, exposure=0.56, flow=0.39):
    a, b = Vector(a), Vector(b)
    length = (b - a).length
    d = (b - a).normalized()
    bvl = min(bevel, radius * 0.39, length * 0.23)
    if bvl > 0.00001:
        profile = [
            (0, radius - bvl, exposure, flow),
            (bvl, radius, exposure, flow),
            (length - bvl, radius, exposure, flow * 0.48),
            (length, radius - bvl, exposure, flow * 0.26)
        ]
    else:
        profile = [
            (0, radius, exposure, flow),
            (length, radius, exposure, flow * 0.46)
        ]
    turn(a, d, profile, mat, detail, n)


def sweep(points, radius, normal, mat, detail=0.5, n=10,
          exposure=0.60, flow=0.37):
    points = [Vector(p) for p in points]
    normal = Vector(normal).normalized()
    loops = []
    for i, pos in enumerate(points):
        if i == 0:
            tangent = (points[1] - pos).normalized()
        elif i == len(points) - 1:
            tangent = (pos - points[i - 1]).normalized()
        else:
            tangent = (
                (pos - points[i - 1]).normalized() +
                (points[i + 1] - pos).normalized()
            ).normalized()
        u = (normal - tangent * tangent.dot(normal)).normalized()
        v = tangent.cross(u).normalized()
        loop = []
        for j in range(n):
            a = TAU * j / n
            radial = u * cos(a) + v * sin(a)
            loop.append(vertex(
                pos + radial * radius,
                exposure + 0.15 * max(0, radial.z),
                flow * (1.0 - 0.45 * max(0, radial.z))
            ))
        loops.append(loop)
    face(reversed(loops[0]), mat, detail)
    for a, b in zip(loops, loops[1:]):
        bridge(a, b, mat, detail, True)
    face(loops[-1], mat, detail)


def bolt(c, axis=Z, radius=0.015, h=0.013, mat=ZINC,
         detail=1.0, chamfer=False):
    phase = random.random() * PI / 3.0
    profile = [
        (-0.003, radius, 0.82, 0.87),
        (h, radius, 0.93, 0.34)
    ]
    if chamfer:
        profile = [
            (-0.003, radius, 0.78, 0.86),
            (h - 0.0025, radius, 0.96, 0.45),
            (h, radius * 0.82, 0.91, 0.18)
        ]
    turn(c, axis, profile, mat, detail, 6, phase, False)


def hollow_frame_x(x, yc, zc, depth, width, height,
                   side, bottom, top, mat, detail):
    outer = [
        (-width / 2, -height / 2),
        (width / 2, -height / 2),
        (width / 2, height / 2),
        (-width / 2, height / 2)
    ]
    inner = [
        (-width / 2 + side, -height / 2 + bottom),
        (width / 2 - side, -height / 2 + bottom),
        (width / 2 - side, height / 2 - top),
        (-width / 2 + side, height / 2 - top)
    ]

    def loop(pts, at, wear):
        return [
            vertex((at, yc + y, zc + z), wear,
                   0.80 if z < 0 else 0.48)
            for y, z in pts
        ]

    xa, xb = x - depth / 2, x + depth / 2
    a = loop(outer, xa, 0.72)
    b = loop(outer, xb, 0.64)
    c = loop(inner, xb, 0.86)
    d = loop(inner, xa, 0.88)
    bridge(a, b, mat, detail)
    bridge(b, c, mat, detail)
    bridge(c, d, IRON, detail)
    bridge(d, a, mat, detail)


# --------------------------------------------------------------------
# Deck plate stock, exact apertures and continuous rolled-down liners
# --------------------------------------------------------------------

HATCHES = [
    (-2.45, -1.45, -24.70, -23.60),
    (-3.34, -2.31, -11.40, -10.40)
]
MARGIN = 0.070


def build_deck():
    xs = {-4.49, -3.94, 0.915, 0.98, 2.22, 2.285, 3.94, 4.49}
    ys = {-29.92, -27.03, -26.965, -26.50, -10.31}
    reserved = []

    def rnd(v):
        return round(v, 7)

    for xl, xr, yb, yt in HATCHES:
        a, b = rnd(xl - MARGIN), rnd(xr + MARGIN)
        c, d = rnd(yb - MARGIN), rnd(yt + MARGIN)
        xs.update((a, rnd(xl + 0.008), rnd(xr - 0.008), b))
        ys.update((c, rnd(yb + 0.008), rnd(yt - 0.008), d))
        reserved.append((a, b, c, d))

    xs = sorted(xs)
    ys = sorted(ys)
    cache = {}

    def point(x, y, z):
        key = (rnd(x), rnd(y), rnd(z))
        if key not in cache:
            edge = 0.30
            if abs(x) > 3.92 or y < -29.85 or y > -10.36:
                edge = 0.68
            cache[key] = vertex(key, edge, 0.48 if z < 0 else 0.18)
        return cache[key]

    cells = {}
    void_cells = set()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x = (xs[i] + xs[i + 1]) * 0.5
            y = (ys[j] + ys[j + 1]) * 0.5
            if y < -26.50 and abs(x) > 3.94:
                continue
            if y < -27.03 and 0.98 < x < 2.22:
                continue
            if any(a < x < b and c < y < d
                   for a, b, c, d in reserved):
                void_cells.add((i, j))
                continue
            cells[(i, j)] = -0.11 if y < -26.50 else -0.12

    dirs = [(0, -1), (1, 0), (0, 1), (-1, 0)]
    for (i, j), low in cells.items():
        corners = [
            (xs[i], ys[j]), (xs[i + 1], ys[j]),
            (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])
        ]
        top = [point(x, y, 0.0) for x, y in corners]
        bottom = [point(x, y, low) for x, y in corners]
        face(top, DECK, 1.0)
        face(reversed(bottom), UNDER, 0.18)

        for k, (di, dj) in enumerate(dirs):
            neighbor = (i + di, j + dj)
            l = (k + 1) % 4
            if neighbor in void_cells:
                continue
            if neighbor in cells:
                neighbor_low = cells[neighbor]
                if neighbor_low > low + 0.0001:
                    xa, ya = corners[k]
                    xb, yb = corners[l]
                    face((
                        bottom[k], bottom[l],
                        point(xb, yb, neighbor_low),
                        point(xa, ya, neighbor_low)
                    ), UNDER, 0.20)
                continue

            xa, ya = corners[k]
            xb, yb = corners[l]
            stair_edge = (
                (abs(xa - 0.98) < 0.00001 and
                 abs(xb - 0.98) < 0.00001) or
                (abs(xa - 2.22) < 0.00001 and
                 abs(xb - 2.22) < 0.00001) or
                (abs(ya + 27.03) < 0.00001 and
                 abs(yb + 27.03) < 0.00001)
            )
            ids = [bottom[k], bottom[l]]

            def step_corner(x, y):
                return (
                    low < -0.115 and
                    abs(abs(x) - 3.94) < 0.00001 and
                    abs(y + 26.50) < 0.00001
                )

            if step_corner(xb, yb):
                ids.append(point(xb, yb, -0.11))
            ids.extend((top[l], top[k]))
            if step_corner(xa, ya):
                ids.append(point(xa, ya, -0.11))
            face(ids, GREY if stair_edge else HULL,
                 1.0 if stair_edge else 0.5)

    # A rectangular clear aperture has square inner corners. Only the
    # outside of each coaming and its folded upper lip are rounded.
    for bounds, reserve in zip(HATCHES, reserved):
        xl, xr, yb, yt = bounds
        a, b, c, d = reserve
        xx = [x for x in xs if a <= x <= b]
        yy = [y for y in ys if c <= y <= d]
        perimeter = (
            [(x, c) for x in xx[:-1]] +
            [(b, y) for y in yy[:-1]] +
            [(x, d) for x in reversed(xx[1:])] +
            [(a, y) for y in reversed(yy[1:])]
        )

        def liner_loop(offset, z, corner_factor, wear, flow,
                       existing=False):
            result = []
            for ox, oy in perimeter:
                left = abs(ox - a) < 0.000001
                right = abs(ox - b) < 0.000001
                back = abs(oy - c) < 0.000001
                front = abs(oy - d) < 0.000001
                corner = (left or right) and (back or front)
                e = offset * (corner_factor if corner else 1.0)
                x = xl - e if left else xr + e if right else ox
                y = yb - e if back else yt + e if front else oy
                if existing:
                    result.append(point(ox, oy, z))
                else:
                    result.append(vertex((x, y, z), wear, flow))
            return result

        rings = [liner_loop(MARGIN, 0, 1, 0, 0, True)]
        profile = [
            (0.062, 0.000, 0.79, 0.85, 0.58),
            (0.052, 0.000, 0.72, 0.55, 0.42),
            (0.015, 0.000, 0.72, 0.62, 0.33),
            (0.007, 0.000, 0.77, 0.92, 0.22),
            (0.002, -0.002, 0.88, 0.98, 0.30),
            (0.000, -0.007, 1.00, 0.94, 0.42),
            (0.000, -0.136, 1.00, 0.50, 0.88),
            (0.004, -0.143, 0.88, 0.74, 0.66),
            (0.009, -0.146, 0.80, 0.78, 0.47),
            (0.030, -0.146, 0.72, 0.67, 0.42),
            (0.035, -0.140, 0.72, 0.72, 0.65),
            (0.035, -0.120, 0.72, 0.48, 0.83)
        ]
        for spec in profile:
            rings.append(liner_loop(*spec))
        rings.append(liner_loop(MARGIN, -0.12, 1, 0, 0, True))
        band_mats = [
            DECK, GREY, GREY, GREY, STEEL, STEEL,
            GREY, GREY, STEEL, GREY, GREY, UNDER, UNDER
        ]
        for i, (r1, r2) in enumerate(zip(rings, rings[1:])):
            bridge(r1, r2, band_mats[i],
                   1.0 if i <= 6 else 0.3, False)


# --------------------------------------------------------------------
# Hatch fastenings and flush service-plate dogs
# --------------------------------------------------------------------

def hatch_fittings():
    for x in (-0.31, -1.25):
        for j in range(6):
            y = -21.44 - 0.33 * j
            block((x, y, 0.0055), (0.048, 0.208, 0.015),
                  IRON, 1.0, wear=0.66, flow=0.74)
            block((x, y, 0.0195), (0.050, 0.220, 0.021),
                  GREY, 1.0, cut=0.009, wear=0.86, flow=0.66)
            bolt((x, y + (0.060 if j % 2 else -0.060), 0.029),
                 Z, 0.012, 0.008, STEEL, 1.0)

    for j in range(5):
        x = -1.63 - 0.16 * j
        y = -23.51

        # Narrow welded cheeks remain outside the clear opening.
        block((x, y, 0.104), (0.074, 0.039, 0.214),
              GREY, 1.0, cut=0.006, wear=0.61, flow=0.88)
        block((x, y, 0.269), (0.080, 0.041, 0.161),
              BUFF, 1.0, cut=0.009, axis=1,
              wear=0.86, flow=0.70)
        tube((x, y - 0.027, 0.297), (x, y + 0.026, 0.297),
             0.024, STEEL, 1.0, 10 + 2 * max(Q, 0))
        bolt((x, y + 0.026, 0.297), Y, 0.016, 0.009,
             ZINC, 1.0, Q >= 2)


# --------------------------------------------------------------------
# Bulwark knees, scuppers, service pipe and welded lashing eyes
# --------------------------------------------------------------------

def station_indices(side):
    return [i for i in range(16)
            if not (side < 0 and i in (11, 12))]


def pad_eye(side, y):
    # Pierced plate lug. The eye is an actual bore through steel.
    x = side * 4.225
    yc = y - 0.061
    zc = 0.089
    n = 12 + 2 * max(Q, 0)
    loops = []
    for depth, inner in (
        (-0.012, False), (0.012, False),
        (0.012, True), (-0.012, True)
    ):
        ring = []
        for j in range(n):
            a = TAU * j / n
            if inner:
                dx = 0.023 * cos(a)
                dz = 0.023 * sin(a)
            else:
                dx = 0.050 * cos(a)
                dz = 0.049 * sin(a)
                if sin(a) < -0.35:
                    dz = -0.067
                    dx *= 1.13
            ring.append(vertex(
                (x + dx, yc + depth, zc + dz),
                0.94 if inner else 0.72,
                0.75 if dz < 0 else 0.31
            ))
        loops.append(ring)
    bridge(loops[0], loops[1], GREY, 1.0)
    bridge(loops[1], loops[2], GREY, 1.0)
    bridge(loops[2], loops[3], STEEL, 1.0, True)
    bridge(loops[3], loops[0], GREY, 1.0)


def side_pipe(side, first, last):
    x = side * 4.453
    y0 = -1.4 - 1.6 * first + 0.21
    y1 = -1.4 - 1.6 * last - 0.22
    z = 0.248
    r = 0.075
    pts = [(x, y0, 0.015), (x, y0, z - r)]
    for j in range(1, 4):
        a = PI * 0.5 * j / 3
        pts.append((x, y0 - r + r * cos(a), z - r + r * sin(a)))
    pts.append((x, y1 + r, z))
    for j in range(1, 4):
        a = PI * 0.5 * j / 3
        pts.append((x, y1 + r - r * sin(a), z - r + r * cos(a)))
    pts.append((x, y1, 0.015))
    sweep(pts, 0.018, X, GREY, 0.5, 8 + 2 * max(Q, 0),
          0.55, 0.46)
    for y in (y0, y1):
        tube((x, y, -0.002), (x, y, 0.039),
             0.027, IRON, 0.5, 8)


def bulwark_fittings():
    for s in (-1, 1):
        for i in station_indices(s):
            y = -1.4 - 1.6 * i
            x = s * 4.41
            block((x, y, 0.34), (0.050, 0.090, 0.680),
                  HULL, 0.5, wear=0.71, flow=0.68)

            # The three progressively shorter stiffening returns.
            for dy, h, z in ((0.0, 0.38, 0.45),
                             (-0.03, 0.32, 0.42),
                             (-0.06, 0.27, 0.39)):
                block((s * 4.377, y + dy, z),
                      (0.019, 0.021, h), GREY, 0.5,
                      wear=0.76, flow=0.72)

            # Inclined tubular knee with its lower end landed on a shoe.
            tube((s * 4.201, y, 0.050),
                 (s * 4.419, y, 0.486),
                 0.044, HULL, 0.5,
                 8 + 2 * max(Q, 0),
                 0.006 if Q >= 0 else 0, 0.66, 0.74)

            overlaps_bitt = s < 0 and i == 6
            if not overlaps_bitt:
                block((s * 4.245, y, 0.014),
                      (0.158, 0.158, 0.035),
                      GREY, 1.0, cut=0.017,
                      wear=0.76, flow=0.92)
                bolt((s * 4.296, y + 0.046, 0.030),
                     Z, 0.014, 0.012, ZINC, 1.0)

            # Side-facing freeing port with a real open throat and
            # individual grating bars let into the upper and lower rails.
            yc = y - 0.34
            hollow_frame_x(s * 4.412, yc, 0.094,
                           0.042, 0.354, 0.192,
                           0.018, 0.042, 0.017,
                           HULL, 0.5)
            for offset in (0.160, 0.080, 0.000, -0.085, -0.165):
                block((s * 4.391, yc + offset, 0.109),
                      (0.021, 0.019, 0.144),
                      ZINC, 0.5, wear=0.79, flow=0.82)

            # Short pipe ferrule and its welded strap.
            tube((s * 4.453, y - 0.022, 0.248),
                 (s * 4.453, y + 0.022, 0.248),
                 0.026, ZINC, 0.5, 8)
            block((s * 4.435, y, 0.246),
                  (0.021, 0.035, 0.058),
                  HULL, 0.5, wear=0.62, flow=0.74)

            if i in (2, 5, 8, 10, 13, 14) and not overlaps_bitt:
                pad_eye(s, y)

        if s > 0:
            side_pipe(s, 0, 15)
        else:
            side_pipe(s, 0, 10)
            side_pipe(s, 13, 15)


# --------------------------------------------------------------------
# Double mooring bitts with cast collars and bolted deck shoes
# --------------------------------------------------------------------

BITTS = [
    (4.19, -1.0),
    (4.19, -24.9),
    (-4.19, -1.0),
    (-4.19, -11.0),
    (-4.19, -24.9)
]


def mooring_bitts():
    n = 14 + 2 * max(Q, 0)
    for x, y in BITTS:
        block((x, y, 0.079), (0.350, 0.750, 0.162),
              HULL, 1.0, cut=0.027, bevel=0.008,
              wear=0.73, flow=0.93)
        for sx in (-1, 1):
            for sy in (-1, 1):
                bolt((x + sx * 0.132, y + sy * 0.321, 0.159),
                     Z, 0.021, 0.018, ZINC, 1.0, Q >= 1)

        for offset in (-0.19, 0.19):
            profile = [
                (0.143, 0.117, 0.59, 0.91),
                (0.165, 0.117, 0.79, 0.85),
                (0.180, 0.106, 0.64, 0.78),
                (0.203, 0.104, 0.45, 0.67),
                (0.416, 0.104, 0.76, 0.46),
                (0.430, 0.112, 0.89, 0.51),
                (0.435, 0.134, 0.91, 0.49),
                (0.441, 0.140, 0.97, 0.37),
                (0.459, 0.140, 0.95, 0.24),
                (0.465, 0.133, 0.87, 0.16)
            ]
            turn((x, y + offset, 0), Z, profile,
                 HULL, 1.0, n, bands={3: STEEL, 7: STEEL})


# --------------------------------------------------------------------
# Access ladder, gallery end rails, overhead steel housings and returns
# --------------------------------------------------------------------

def access_ladder():
    n = 8 + 2 * max(Q, 0)
    for y in (-2.59, -3.19):
        # The ladder rails curve back towards the house at their heads.
        points = [
            (-3.635, y, 0.133),
            (-3.787, y, 0.133),
            (-3.827, y, 0.145),
            (-3.853, y, 0.177),
            (-3.862, y, 0.211),
            (-3.862, y, 3.711),
            (-3.853, y, 3.750),
            (-3.827, y, 3.783),
            (-3.789, y, 3.800),
            (-3.635, y, 3.800)
        ]
        sweep(points, 0.030, Y, WHITE, 1.0, n, 0.82, 0.64)

    rung_heights = [
        0.26, 0.52, 0.79, 1.05, 1.32, 1.58,
        1.84, 2.11, 2.37, 2.64, 2.90
    ]
    for z in rung_heights:
        tube((-3.86, -3.198, z), (-3.86, -2.582, z),
             0.029, STEEL, 1.0, n, exposure=0.92, flow=0.36)

    for y in (-2.585, -3.19):
        for z in (0.19, 1.35, 2.84):
            tube((-3.868, y, z), (-3.480, y, z),
                 0.029, WHITE, 1.0, n)
            tube((-3.504, y, z), (-3.477, y, z),
                 0.045, GREY, 0.5, 8)


def gallery():
    n = 8 + 2 * max(Q, 0)
    for s, post_x, rail_x in ((1, 2.65, 3.01), (-1, -3.40, -3.76)):
        for y in (-1.01, -10.19):
            tube((post_x, y, 3.105), (post_x, y, 4.015),
                 0.030, WHITE, 0.5, n)
            tube((post_x, y, 3.104), (post_x, y, 3.184),
                 0.042, GREY, 0.5, 8)
            for z in (3.55, 3.99):
                tube((rail_x - 0.365, y, z),
                     (rail_x + 0.365, y, z),
                     0.025, WHITE if z < 3.8 else STEEL,
                     0.5, n, exposure=0.84, flow=0.48)

    for s, x in ((1, 2.68), (-1, -3.43)):
        for y in (-2.12, -5.16, -8.11):
            block((x, y, 2.65), (0.280, 0.520, 0.180),
                  WHITE, 0.30, cut=0.022, bevel=0.006,
                  axis=0, wear=0.69, flow=0.64)
            block((x + s * 0.148, y, 2.64),
                  (0.040, 0.450, 0.120),
                  GREY, 0.5, cut=0.012, axis=0,
                  wear=0.74, flow=0.73)
            for dy in (-0.192, 0.192):
                for dz in (-0.038, 0.038):
                    bolt((x + s * 0.167, y + dy, 2.64 + dz),
                         X * s, 0.010, 0.007, ZINC, 0.3)


def stern_returns():
    n = 8 + 2 * max(Q, 0)
    for x in (1.5, 2.5):
        # One continuous bent rail through the opening to the lower deck.
        points = [(x, 0.15, -1.935), (x, 0.15, 1.130)]
        for j in range(1, 7):
            a = PI * j / 6.0
            points.append((x, 0.035 + 0.115 * cos(a),
                           1.130 + 0.225 * sin(a)))
        points.append((x, -0.080, 0.055))
        sweep(points, 0.034, X, STEEL, 1.0, n, 0.84, 0.47)
        tube((x, -0.08, 0.052), (x, -0.08, 0.100),
             0.045, GREY, 1.0, 8)

    for z in (0.38, 0.58):
        tube((2.580, 0.06, z), (3.840, 0.06, z),
             0.020, STEEL, 1.0, n, exposure=0.82, flow=0.37)
        for x in (2.58, 3.84):
            tube((x - 0.012, 0.06, z),
                 (x + 0.012, 0.06, z),
                 0.030, GREY, 0.5, 8)


# --------------------------------------------------------------------
# Hydraulic traction drum and welded bearing cradle
# --------------------------------------------------------------------

def traction_drum():
    n = 18 + 2 * max(Q, 0)
    center = (0.0, -26.09, 1.15)

    # Thirteen shallow traction ribs machined into a steel drum.
    centers = [-0.25, -0.20, -0.16, -0.12, -0.07, -0.03,
               0.01, 0.06, 0.10, 0.14, 0.18, 0.23, 0.27]
    profile = [(-0.303, 0.218, 0.48, 0.70)]
    rib_bands = {}
    for i, x in enumerate(centers):
        left = ((centers[i - 1] + x) / 2
                if i else -0.278)
        right = ((centers[i + 1] + x) / 2
                 if i + 1 < len(centers) else 0.294)
        profile.append((left, 0.229, 0.61, 0.71))
        profile.append((left + 0.006, 0.240, 0.93, 0.35))
        rib_bands[len(profile) - 1] = STEEL
        profile.append((right - 0.006, 0.240, 0.96, 0.29))
    profile.append((0.294, 0.229, 0.64, 0.58))
    profile.append((0.304, 0.218, 0.53, 0.67))
    turn(center, X, profile, IRON, 1.0, n, bands=rib_bands)

    # Through shaft.
    tube((-0.394, -26.09, 1.15), (0.394, -26.09, 1.15),
         0.080, STEEL, 0.5, 12 + 2 * max(Q, 0))

    for s in (-1, 1):
        flange = [
            (0.292, 0.287, 0.62, 0.62),
            (0.296, 0.315, 0.77, 0.60),
            (0.302, 0.324, 0.90, 0.55),
            (0.337, 0.324, 0.94, 0.35),
            (0.343, 0.318, 0.88, 0.35),
            (0.343, 0.297, 0.69, 0.52),
            (0.347, 0.291, 0.70, 0.54)
        ]
        turn(center, X * s, flange, BUFF, 1.0, n,
             bands={2: STEEL, 4: IRON})

        # A side cheek plate carries each shaft bearing. Its lower
        # return is contained under the original drum footprint.
        side_x = s * 0.361
        cheek_yz = [
            (-0.350, -0.545),
            (-0.255, -0.550),
            (0.008, -0.097),
            (0.035, 0.040),
            (0.016, 0.222),
            (-0.022, 0.262),
            (-0.073, 0.236),
            (-0.121, 0.065),
            (-0.337, -0.391)
        ]
        prism(cheek_yz, (side_x, -26.09, 1.15), X,
              -0.019, 0.019, BUFF, 1.0, 0.78, 0.81)

        bearing = [
            (0.344, 0.105, 0.66, 0.80),
            (0.354, 0.116, 0.79, 0.75),
            (0.381, 0.116, 0.80, 0.55),
            (0.387, 0.100, 0.88, 0.49),
            (0.400, 0.081, 0.88, 0.31)
        ]
        turn(center, X * s, bearing, GREY, 1.0,
             12 + 2 * max(Q, 0), bands={3: STEEL})
        for j in range(4):
            a = PI * 0.25 + j * PI * 0.50
            bolt((s * 0.385,
                  -26.09 + 0.093 * cos(a),
                  1.15 + 0.093 * sin(a)),
                 X * s, 0.012, 0.009, ZINC, 1.0)

        # Narrow welded pedestal legs and deck anchor plates.
        leg = [
            (-0.119, 0.013), (0.119, 0.013),
            (0.094, 0.273), (0.050, 0.584),
            (0.031, 0.661), (-0.055, 0.661),
            (-0.093, 0.326)
        ]
        prism(leg, (side_x, -26.356, 0), X,
              -0.027, 0.027, BUFF, 0.5, 0.71, 0.87)
        block((side_x, -26.337, 0.014),
              (0.120, 0.292, 0.035),
              GREY, 1.0, cut=0.019, bevel=0.004,
              wear=0.74, flow=0.93)
        for dy in (-0.108, 0.108):
            for dx in (-0.038, 0.038):
                bolt((side_x + dx, -26.337 + dy, 0.030),
                     Z, 0.013, 0.012, ZINC, 1.0)

    # The compact hydraulic block and the fixed steel supply runs.
    block((-0.08, -26.13, 0.30), (0.330, 0.260, 0.080),
          BUFF, 1.0, cut=0.025, bevel=0.007,
          wear=0.71, flow=0.80)
    block((-0.085, -26.146, 0.139),
          (0.194, 0.153, 0.278), GREY, 0.5,
          cut=0.016, wear=0.62, flow=0.81)
    block((-0.085, -26.146, 0.012),
          (0.248, 0.203, 0.031), GREY, 1.0,
          cut=0.018, wear=0.72, flow=0.91)

    for dx in (-0.126, 0.126):
        for dy in (-0.091, 0.091):
            bolt((-0.08 + dx, -26.13 + dy, 0.339),
                 Z, 0.012, 0.010, ZINC, 1.0)

    block((0.12, -25.97, 0.44), (0.13, 0.13, 0.26),
          GREY, 1.0, cut=0.015, bevel=0.005,
          wear=0.70, flow=0.78)
    tube((0.049, -26.016, 0.329),
         (0.122, -25.976, 0.365),
         0.031, IRON, 1.0, 10)

    supply = [
        (-0.217, -26.25, 0.296),
        (-0.335, -26.25, 0.296),
        (-0.382, -26.25, 0.318),
        (-0.414, -26.25, 0.365),
        (-0.423, -26.25, 0.421),
        (-0.423, -26.25, 0.605)
    ]
    sweep(supply, 0.032, Y, GREY, 1.0, 10, 0.69, 0.66)

    tube((-0.44, -26.29, 0.614),
         (-0.44, -26.29, 0.840),
         0.045, IRON, 1.0, 12, 0.006)
    tube((-0.441, -26.29, 0.797),
         (-0.354, -26.315, 0.843),
         0.032, GREY, 1.0, 10)

    riser = [
        (0.141, -25.973, 0.537),
        (0.164, -25.944, 0.589),
        (0.170, -25.915, 0.641),
        (0.170, -25.915, 0.877),
        (0.170, -25.915, 1.188)
    ]
    sweep(riser, 0.029, X, GREY, 1.0, 10, 0.67, 0.56)

    for z in (0.601, 0.822):
        tube((0.17, -25.915, z - 0.017),
             (0.17, -25.915, z + 0.017),
             0.036, ZINC, 1.0, 8)


# --------------------------------------------------------------------
# Resolution selection and optional fixed hardware
# --------------------------------------------------------------------

def construct(quality):
    global Q
    Q = quality
    random.seed(340926)
    clear_geometry()
    build_deck()
    hatch_fittings()
    bulwark_fittings()
    mooring_bitts()
    access_ladder()
    gallery()
    stern_returns()
    traction_drum()


LIMIT = 30000

# Choose the highest whole-object resolution that fits. All branches
# retain the openings, ladders, scuppers, supports and service hardware.
for quality in (5, 4, 3, 2, 1, 0, -1):
    construct(quality)
    if TRIS <= LIMIT:
        break

if TRIS > LIMIT:
    raise RuntimeError('NorthboundDeck triangle budget exceeded')


def extra(cost, fn, *args, **kwargs):
    if TRIS + cost > LIMIT:
        return False
    before = TRIS
    fn(*args, **kwargs)
    if TRIS - before > cost:
        raise RuntimeError('Hardware triangle accounting error')
    return True


# Allocate remaining triangles to fittings encountered at arm's length.
# The extra pieces are sockets, washers and fasteners, never paint marks.
for x, y in BITTS:
    for sx in (-1, 1):
        for sy in (-1, 1):
            bx = x + sx * 0.132
            by = y + sy * 0.321
            extra(36, tube, (bx, by, 0.1575), (bx, by, 0.1635),
                  0.026, IRON, 1.0, 10)

for j in range(6):
    y = -21.44 - j * 0.33
    for x in (-0.31, -1.25):
        by = y + (0.060 if j % 2 else -0.060)
        extra(28, tube, (x, by, 0.0288), (x, by, 0.032),
              0.017, IRON, 1.0, 8)

for y in (-2.59, -3.19):
    for z in (0.26, 0.52, 0.79, 1.05, 1.32, 1.58,
              1.84, 2.11, 2.37, 2.64, 2.90):
        direction = 1 if y < -2.9 else -1
        extra(28, tube,
              (-3.86, y + direction * 0.017, z),
              (-3.86, y + direction * 0.043, z),
              0.034, ZINC, 1.0, 8)

for s in (-1, 1):
    for i in station_indices(s):
        y = -1.4 - 1.6 * i
        if not (s < 0 and i == 6):
            extra(20, bolt, (s * 4.296, y - 0.045, 0.030),
                  Z, 0.014, 0.012, ZINC, 1.0)
        extra(20, bolt, (s * 4.389, y, 0.568),
              -X * s, 0.012, 0.010, ZINC, 0.5)
        extra(20, bolt, (s * 4.389, y, 0.333),
              -X * s, 0.012, 0.010, ZINC, 0.5)

for s in (-1, 1):
    for i in station_indices(s):
        y = -1.4 - 1.6 * i
        extra(20, bolt, (s * 4.472, y, 0.248),
              X * s, 0.010, 0.007, ZINC, 0.5)
        extra(20, bolt, (s * 4.393, y - 0.34, 0.181),
              -X * s, 0.009, 0.007, ZINC, 0.5)

for s in (-1, 1):
    for i in station_indices(s):
        y = -1.4 - 1.6 * i
        if i not in (2, 5, 6, 8, 10, 13, 14):
            eye_cost = 8 * (12 + 2 * max(Q, 0))
            extra(eye_cost, pad_eye, s, y)

# --------------------------------------------------------------------
# Single static mesh, face-domain texel importance and normal validation
# --------------------------------------------------------------------

mesh = bpy.data.meshes.new('NorthboundDeck')
mesh.from_pydata(V, [], F)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

detail_attr = mesh.attributes.new(
    name='detail', type='FLOAT', domain='FACE'
)
exposure_attr = mesh.attributes.new(
    name='exposure', type='FLOAT', domain='POINT'
)
bleed_attr = mesh.attributes.new(
    name='bleed', type='FLOAT', domain='POINT'
)

# Retrieve attributes again after growing the mesh custom-data arrays.
mesh.attributes['detail'].data.foreach_set('value', FD)
mesh.attributes['exposure'].data.foreach_set('value', WEAR)
mesh.attributes['bleed'].data.foreach_set('value', BLEED)

mesh.polygons.foreach_set('material_index', FM)
mesh.polygons.foreach_set('use_smooth', FS)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bad_edges = [e for e in bm.edges if len(e.link_faces) != 2]
if bad_edges:
    bm.free()
    raise RuntimeError('An open fabricated shell was detected')

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Check the signed volume of each connected shell independently.
# This also covers closed eye bores and the continuous deck cut-outs.
remaining = set(bm.faces)
while remaining:
    seed = remaining.pop()
    shell = [seed]
    pending = [seed]
    while pending:
        current = pending.pop()
        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    shell.append(neighbor)
                    pending.append(neighbor)

    origin = shell[0].verts[0].co.copy()
    signed_volume = 0.0
    for f in shell:
        coords = [v.co - origin for v in f.verts]
        a = coords[0]
        for j in range(1, len(coords) - 1):
            signed_volume += a.dot(coords[j].cross(coords[j + 1]))
    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=shell)

bm.normal_update()

# Preserve sharp planar joints while smoothing the circular barrel
# surfaces, bent pipes and rail sweeps.
for edge in bm.edges:
    a, b = edge.link_faces
    if not (a.smooth and b.smooth):
        edge.smooth = False
    else:
        edge.smooth = a.normal.dot(b.normal) > 0.51

bm.to_mesh(mesh)
bm.free()
mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError('Final triangulation exceeds 30,000 triangles')

if mesh.attributes.get('detail') is None:
    raise RuntimeError('Missing face importance attribute')

obj = bpy.data.objects.new('NorthboundDeck', mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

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
    ((-3.8, -33, 0.8), (3.8, -25.9, 2.1), 1),    # store
    ((-2.7, -15.4, -2.3), (2.7, -10.4, -0.6), 1),    # hold
    ((-2.9, -19.7, -2.3), (2.9, -15.8, -0.6), 1),    # wells
    ((-2.9, -30.5, -2.3), (2.9, -20.3, -0.6), 1),    # sort
]
