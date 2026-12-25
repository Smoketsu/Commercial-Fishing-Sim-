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


# Floors of the house: the after deck and side alleys (non-slip deck paint), the sheet
# floor of the cabins, the wheelhouse floor, and the ceilings under both.
# Written by hand on the material and mesh tools of NorthboundDeck.py.
# --------------------------------------------------------------------


def make_sheet(name, dark, light, seam_x, seam_y, seam_tone, rough_base, worn):
    """A floor or ceiling of sheets. dark, light: its two tones; seam_x, seam_y: distance of the joints in metres;
    seam_tone: colour of a joint; rough_base: roughness; worn: 1 for a floor that is walked on, 0 for a ceiling."""
    p = Paint(name)
    add, sub, mul, ramp, mx, mn, ab = p.add, p.sub, p.mul, p.ramp, p.maximum, p.minimum, p.absolute
    broad = p.noise(0.9, 4.0, 0.6)
    mid = p.noise(5.5, 4.0, 0.65)
    chip = p.noise(60.0, 3.0, 0.7)
    grain = p.noise(330.0, 2.0, 0.6)
    scuffs = p.noise(1.0, 2.5, 0.6, p.vector_scale((90.0, 9.0, 30.0)), 0.2)
    color = p.mix(ramp(add(mul(grain, 0.7), mul(chip, 0.3)), 0.40, 0.60), dark, light)
    color = p.scale_color(color, add(0.84, mul(broad, 0.32)))
    joint = mn(p.periodic(add(p.x, 0.375), seam_x), p.periodic(add(p.y, 1.30), seam_y))
    seam = ramp(joint, 0.0045, 0.0015)
    near = ramp(joint, 0.035, 0.004)
    # Distance to the house's walls and to the stair opening, where the dirt gathers.
    wall = mn(ab(p.rect_dist(-0.375, -5.65, 2.965, 4.29)), ab(p.rect_dist(1.66, -7.49, 0.57, 1.15)))
    corner = ramp(wall, 0.26, 0.0)
    lane = mul(ramp(add(ab(add(p.x, 0.1)), mul(sub(broad, 0.5), 0.9)), 1.1, 0.2), ramp(wall, 0.05, 0.6))
    if worn:
        color = p.mix(mul(lane, add(0.10, mul(mid, 0.30))), color, (0.30, 0.29, 0.26, 1))
        color = p.mix(mul(ramp(scuffs, 0.60, 0.70), 0.35), color, (0.030, 0.030, 0.030, 1))
        dirt = mul(corner, add(0.35, mul(mid, 0.75)))
        color = p.mix(mul(dirt, 0.65), color, (0.045, 0.040, 0.032, 1))
    else:
        # Smoke, damp stains round the joints and at the walls.
        stain = mul(mx(near, corner), ramp(add(mul(mid, 0.6), mul(broad, 0.4)), 0.46, 0.68))
        color = p.mix(mul(stain, 0.45), color, (0.30, 0.20, 0.10, 1))
    color = p.mix(mul(seam, 0.85), color, seam_tone)
    rough = p.sat(add(rough_base, add(mul(sub(mid, 0.5), 0.22), mul(lane, -0.10 if worn else 0.0))))
    height = sub(add(mul(grain, 0.10), mul(broad, 0.8)), mul(seam, 0.9))
    return p.finish(color, 0.0, rough, height, 0.0012, 0.6)


LINO = make_sheet('Cabin floor | sheet vinyl', (0.150, 0.165, 0.150, 1), (0.255, 0.265, 0.235, 1), 1.83, 6.2,
                  (0.060, 0.062, 0.055, 1), 0.46, 1)
RUBBER = make_sheet('Wheelhouse floor | studded dark rubber', (0.030, 0.036, 0.042, 1), (0.066, 0.074, 0.082, 1), 1.22, 2.44,
                    (0.012, 0.013, 0.014, 1), 0.55, 1)
PANEL = make_sheet('Cabin ceiling | white panels', (0.62, 0.62, 0.57, 1), (0.70, 0.70, 0.65, 1), 0.61, 1.22,
                   (0.23, 0.23, 0.22, 1), 0.50, 0)
PLATE = make_metal('Engine room ceiling | white painted plate', (0.46, 0.48, 0.45, 1), (0.60, 0.61, 0.56, 1),
                   'paint', 0.58, 1.0)

HOUSE = (-3.40, 2.65, -10.00, -1.30)        # walls of the house: x low, x high, y low, y high
STAIR = (1.09, 2.23, -8.64, -6.34)          # opening for the stairs, through both floors


def floor(rows, top, low, hole, mats):
    """One flat slab. rows: (y low, y high, x low, x high) of its steps; top, low: heights; hole: opening right through;
    mats: function (x, y) that gives the materials of the top and the underside."""
    xs = sorted({x for r in rows for x in r[2:]} | {hole[0], hole[1], HOUSE[0], HOUSE[1]})
    ys = sorted({y for r in rows for y in r[:2]} | {hole[2], hole[3], HOUSE[2], HOUSE[3]})
    cache, cells = {}, set()

    def point(i, j, z):
        """The slab's corner at the grid lines i and j."""
        key = (i, j, z)
        if key not in cache:
            cache[key] = vertex((xs[i], ys[j], z), 0.4, 0.3)
        return cache[key]

    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x, y = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if hole[0] < x < hole[1] and hole[2] < y < hole[3]:
                continue
            if any(a < y < b and c < x < d for a, b, c, d in rows):
                cells.add((i, j))
    for i, j in cells:
        over, under = mats((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)
        ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        face([point(*q, top) for q in ring], over, 1.0)
        face([point(*q, low) for q in reversed(ring)], under, 0.7)
        for k, step in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if (i + step[0], j + step[1]) not in cells:
                a, b = ring[k], ring[(k + 1) % 4]
                face([point(*a, low), point(*b, low), point(*b, top), point(*a, top)], STEEL, 0.8)


def inside(x, y):
    """Whether this spot is within the house's walls."""
    return HOUSE[0] < x < HOUSE[1] and HOUSE[2] < y < HOUSE[3]


def build_floors():
    """Main deck of the after ship, 3 mm under the plates and sills it meets, and the wheelhouse floor."""
    floor([(-10.31, -1.30, -4.35, 4.35), (-1.30, -0.70, -4.18, 4.18), (-0.70, -0.35, -4.08, 4.08), (-0.35, -0.05, -3.88, 3.88)],
          -0.003, -0.055, STAIR, lambda x, y: (LINO if inside(x, y) else DECK, PLATE))
    floor([(-10.00, -1.30, -3.40, 2.65)], 3.147, 2.990, STAIR, lambda x, y: (RUBBER, PANEL))
    # Bolted angle bars that finish the ceiling round the stair opening, and aluminium nosings on the floors' edges.
    x0, x1, y0, y1 = STAIR
    for z in (-0.003, 3.147):
        for x in (x0, x1):
            s = -1 if x == x0 else 1
            block((x + s * 0.020, (y0 + y1) / 2, z + 0.002), (0.040, y1 - y0, 0.006), ZINC, 1.0, wear=0.8)
        block(((x0 + x1) / 2, y0 - 0.020, z + 0.002), (x1 - x0 + 0.08, 0.040, 0.006), ZINC, 1.0, wear=0.9)
        block(((x0 + x1) / 2, y1 + 0.020, z + 0.002), (x1 - x0 + 0.08, 0.040, 0.006), ZINC, 1.0, wear=0.9)
        for k in range(8):
            y = y0 + 0.12 + k * (y1 - y0 - 0.24) / 7
            for x in (x0 - 0.020, x1 + 0.020):
                bolt((x, y, z + 0.005), Z, 0.007, 0.003, ZINC)


LIMIT = 30000
Q = 4
build_floors()

mesh = bpy.data.meshes.new('NorthboundFloors')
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

obj = bpy.data.objects.new('NorthboundFloors', mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((-24.8, -49.1, 0.5), (24.8, 20.2, 12), 1),    # all round and above
    ((3.6, -11, 0.8), (4.3, -0.5, 2.2), 1),    # alleyP
    ((-4.3, -11, 0.8), (-3.6, -0.5, 2.2), 1),    # alleyS
    ((-3.0, -9.8, 0.8), (2.3, -1.5, 2.2), 1),    # cabin
    ((-3.0, -9.8, 3.6), (2.3, -1.5, 5.2), 1),    # wheelhouse
    ((-2.9, -9.8, -2.3), (2.9, -1.5, -0.6), 1),    # engine room
]
