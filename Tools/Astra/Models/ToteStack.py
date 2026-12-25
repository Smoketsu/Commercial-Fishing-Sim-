import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731948)
rng = random.Random(731948)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

DOCK = 0.65
PITCH = 0.70
TOP_RIM = 2.75
ICE_PEAK = 2.82
TRI_LIMIT = 5000

placements = [
    (-0.012, -0.006, math.radians(-1.22)),
    ( 0.010, -0.009, math.radians( 1.36)),
    ( 0.002,  0.015, math.radians(-1.08)),
]

materials = []


# ---------------------------------------------------------------------------
# Procedural surfaces in metric object coordinates
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)

        tree = self.mat.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()
        self.count = 0

        self.output = self.node('ShaderNodeOutputMaterial')
        self.bsdf = self.node('ShaderNodeBsdfPrincipled')
        self.bsdf.inputs['Metallic'].default_value = 0.0
        self.links.new(
            self.bsdf.outputs['BSDF'],
            self.output.inputs['Surface']
        )

        self.coord = self.node('ShaderNodeTexCoord').outputs['Object']
        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.count
        self.count += 1
        n.location = (
            -12000 + 215 * (i // 32),
            3000 - 190 * (i % 32)
        )
        return n

    def put(self, socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = value
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, op, a, b=None):
        n = self.node('ShaderNodeMath')
        n.operation = op
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def div(self, a, b):
        return self.math('DIVIDE', a, b)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def floor(self, a):
        return self.math('FLOOR', a)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def inv(self, a):
        return self.sub(1.0, a)

    def clamp(self, a):
        return self.minimum(self.maximum(a, 0.0), 1.0)

    def product(self, *values):
        f = values[0]
        for v in values[1:]:
            f = self.mul(f, v)
        return f

    def union(self, *values):
        f = values[0]
        for v in values[1:]:
            f = self.maximum(f, v)
        return f

    def ramp(self, value, lower, upper):
        n = self.node('ShaderNodeMapRange')
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP'
        self.put(n.inputs['Value'], value)
        self.put(n.inputs['From Min'], lower)
        self.put(n.inputs['From Max'], upper)
        n.inputs['To Min'].default_value = 0.0
        n.inputs['To Max'].default_value = 1.0
        return n.outputs['Result']

    def near(self, value, center, inner, outer):
        return self.inv(self.ramp(
            self.absolute(self.sub(value, center)), inner, outer
        ))

    def band(self, value, lo, hi, feather):
        return self.mul(
            self.ramp(value, lo - feather, lo),
            self.inv(self.ramp(value, hi, hi + feather))
        )

    def vector(self, operation, a, b):
        n = self.node('ShaderNodeVectorMath')
        n.operation = operation
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        if operation in ('DOT_PRODUCT', 'DISTANCE'):
            return n.outputs['Value']
        return n.outputs['Vector']

    def offset(self, p, offsets):
        return self.vector('ADD', p, offsets)

    def stretch(self, p, scales):
        return self.vector('MULTIPLY', p, scales)

    def combine(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def separate(self, p):
        n = self.node('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], p)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def noise(self, p, scale, detail=3.0, rough=0.56, distortion=0.0):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], p)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def hash(self, x, y, seed):
        n = self.node('ShaderNodeTexWhiteNoise')
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], self.combine(x, y, seed))
        a, b, c = self.separate(n.outputs['Color'])
        return n.outputs['Value'], a, b, c

    def mix(self, fac, a, b, mode='MIX'):
        n = self.node('ShaderNodeMixRGB')
        n.blend_type = mode
        self.put(n.inputs[0], fac)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def shade(self, color, fac, tint):
        return self.mix(fac, color, tint, 'MULTIPLY')

    def bump(self, height, strength, distance, normal=None):
        n = self.node('ShaderNodeBump')
        self.put(n.inputs['Height'], height)
        self.put(n.inputs['Strength'], strength)
        self.put(n.inputs['Distance'], distance)
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs['Normal']

    def local_coordinates(self, level):
        ox, oy, angle = placements[level]
        p = self.offset(
            self.coord, (-ox, -oy, -(DOCK + PITCH * level))
        )
        x = self.vector('DOT_PRODUCT', p, (cos(angle), sin(angle), 0.0))
        y = self.vector('DOT_PRODUCT', p, (-sin(angle), cos(angle), 0.0))
        z = self.vector('DOT_PRODUCT', p, (0.0, 0.0, 1.0))
        return x, y, z

    def rotate2(self, x, y, angle):
        c, s = cos(angle), sin(angle)
        return (
            self.add(self.mul(x, c), self.mul(y, s)),
            self.sub(self.mul(y, c), self.mul(x, s))
        )

    def stroke(self, u, v, cx, cy, angle, length, radius,
               feather=0.00055):
        a, b = self.rotate2(self.sub(u, cx), self.sub(v, cy), angle)
        along = self.absolute(a)
        across = self.absolute(b)

        end = self.inv(self.ramp(
            along, length * 0.40, length * 0.50
        ))
        width = self.mul(radius, self.add(0.22, self.mul(end, 0.78)))
        line = self.inv(self.ramp(
            self.sub(across, width), 0.0, feather
        ))
        return self.mul(line, end)

    def finish(self, color, roughness, normal, metallic=0.0):
        self.put(self.bsdf.inputs['Base Color'], color)
        self.put(self.bsdf.inputs['Roughness'], roughness)
        self.put(self.bsdf.inputs['Normal'], normal)
        self.put(self.bsdf.inputs['Metallic'], metallic)

        x = -12000 + 215 * (self.count // 32)
        self.bsdf.location = (x + 440, 150)
        self.output.location = (x + 790, 150)
        return self.index


# ---------------------------------------------------------------------------
# Analytic scratch segments. Random values select the positions, lengths,
# widths and angles of finite strokes. The marks themselves are distances
# to lines in metres, independent of the surface noise.
# ---------------------------------------------------------------------------

def scratch_layer(s, u, v, angle, spacing, span, seed, density):
    a, b = s.rotate2(u, v, angle)
    a = s.add(a, seed * 0.317)
    b = s.add(b, seed * 0.029)

    lane = s.floor(s.div(b, spacing))
    lane_shift, unused_a, unused_b, unused_c = s.hash(
        lane, 0.0, seed + 27.813
    )
    a = s.add(a, s.mul(lane_shift, span))

    section = s.floor(s.div(a, span))
    chance, rl, rw, rp = s.hash(section, lane, seed)

    along = s.sub(a, s.mul(s.add(section, 0.5), span))
    across = s.sub(b, s.mul(s.add(lane, 0.5), spacing))

    half_length = s.add(
        0.010, s.mul(s.mul(rl, rl), span * 0.445 - 0.010)
    )

    offset = s.mul(s.sub(rp, 0.5), spacing * 0.47)
    slope = s.mul(s.sub(rw, 0.5), spacing * 0.72 / span)

    distance = s.absolute(
        s.sub(s.sub(across, offset), s.mul(along, slope))
    )

    radius = s.add(0.00025, s.mul(rw, 0.00075))
    end_dist = s.sub(half_length, s.absolute(along))
    ends = s.ramp(end_dist, 0.0, 0.0035)

    width = s.mul(radius, s.add(0.33, s.mul(ends, 0.67)))
    line = s.inv(s.ramp(s.sub(distance, width), 0.0, 0.00048))
    selected = s.math('LESS_THAN', chance, density)

    return s.product(line, ends, selected)


def plastic_material(level, name, base, faded, scrape_tint):
    s = Surface(name, base)
    r = random.Random(162713 + 59381 * level)

    x, y, z = s.local_coordinates(level)
    ax, ay = s.absolute(x), s.absolute(y)
    p = s.combine(x, y, z)
    q = s.offset(p, (
        13.127 * level + 4.2,
        9.711 - 6.379 * level,
        2.911 + 8.837 * level
    ))

    geometry = s.node('ShaderNodeNewGeometry')
    normal = geometry.outputs['Normal']
    up = s.vector('DOT_PRODUCT', normal, (0.0, 0.0, 1.0))
    upward = s.ramp(up, 0.45, 0.95)

    front = s.inv(s.ramp(y, -0.399, -0.340))
    rear = s.ramp(y, 0.340, 0.399)
    left = s.inv(s.ramp(x, -0.512, -0.465))
    right = s.ramp(x, 0.465, 0.512)
    long_side = s.maximum(front, rear)
    end_side = s.maximum(left, right)

    # A clear, flat recessed field on the rear long wall.
    label = s.product(
        rear,
        s.near(x, 0.290, 0.128, 0.143),
        s.near(z, 0.330, 0.104, 0.119)
    )
    weatherable = s.inv(label)

    broad = s.noise(q, 2.8, 3.0, 0.54, 0.10)
    medium = s.noise(s.offset(q, (3.7, 0.9, 8.1)),
                     17.0, 3.0, 0.58, 0.09)
    fine = s.noise(s.offset(q, (8.1, 7.7, 1.8)),
                   79.0, 2.5, 0.57)
    grit = s.noise(q, 246.0, 2.0, 0.54)
    peel = s.noise(s.offset(q, (1.9, 4.7, 3.1)),
                   485.0, 2.1, 0.54)
    micro = s.noise(q, 970.0, 1.3, 0.50)

    # Pigment ageing is restrained. Pale abrasion is applied only as
    # individually defined marks further below.
    bleaching = s.add(
        (0.17, 0.22, 0.19)[level],
        s.mul(s.sub(broad, 0.5), 0.125)
    )
    bleaching = s.add(bleaching, s.mul(upward, 0.105))

    if level == 2:
        sunward = s.product(
            s.ramp(x, 0.185, 0.493),
            s.ramp(z, 0.086, 0.310)
        )
        bleaching = s.add(bleaching, s.mul(sunward, 0.52))

    color = s.mix(s.clamp(bleaching), base, faded)
    color = s.shade(
        color, s.mul(medium, 0.041), (0.77, 0.80, 0.79)
    )

    wall_y = s.add(0.444, s.mul(s.sub(z, 0.130), 0.04691358))
    depth = s.sub(wall_y, ay)

    corner = s.product(
        s.ramp(ax, 0.432, 0.529),
        s.ramp(ay, 0.325, 0.425)
    )

    panel_gate = s.product(
        long_side,
        s.band(ax, 0.119, 0.462, 0.003),
        s.band(z, 0.155, 0.520, 0.003)
    )

    panel_inner_edges = s.union(
        s.near(ax, 0.140, 0.0008, 0.0040),
        s.near(ax, 0.441, 0.0008, 0.0040),
        s.near(z, 0.176, 0.0008, 0.0045),
        s.near(z, 0.499, 0.0008, 0.0040)
    )

    panel_outer_edges = s.union(
        s.near(ax, 0.120, 0.00035, 0.00125),
        s.near(ax, 0.461, 0.00035, 0.00125),
        s.near(z, 0.156, 0.00035, 0.00125),
        s.near(z, 0.519, 0.00035, 0.00125)
    )

    recessed = s.ramp(depth, 0.010, 0.017)
    panel_dirt = s.product(panel_gate, panel_inner_edges, recessed)
    panel_lip = s.product(
        panel_gate, panel_outer_edges,
        s.inv(s.ramp(depth, 0.002, 0.008))
    )

    grip = s.product(
        long_side,
        s.near(x, 0.0, 0.088, 0.103),
        s.near(z, 0.444, 0.034, 0.044),
        s.ramp(depth, 0.003, 0.032)
    )

    underlip = s.product(
        s.near(z, 0.538, 0.003, 0.014),
        s.inv(upward)
    )

    foot_zone = s.inv(s.ramp(z, 0.095, 0.151))
    low_dirt = s.product(
        s.inv(s.ramp(z, 0.048, 0.238)),
        s.add(0.27, s.mul(medium, 0.73))
    )

    dirt = s.union(
        s.mul(underlip, 0.89),
        s.mul(panel_dirt, 0.88),
        s.mul(low_dirt, 0.79),
        s.mul(grip, 0.82),
        s.product(corner, s.inv(upward), 0.36),
        s.product(foot_zone, fine, 0.79)
    )

    # Irregular vertical washing, with a different flow field for each bin.
    flow_noise = s.noise(
        s.stretch(q, (31.0, 31.0, 2.8)), 1.0, 3.0, 0.59, 0.14
    )

    wash = s.product(
        s.ramp(flow_noise, 0.492, 0.627),
        s.ramp(z, 0.014, 0.151),
        s.inv(s.ramp(z, 0.585, 0.701))
    )
    dirt = s.product(
        dirt, weatherable,
        s.sub(1.0, s.mul(wash, 0.70)),
        s.add(0.59, s.mul(fine, 0.41))
    )

    color = s.shade(color, s.mul(dirt, 0.74), (0.24, 0.216, 0.162))
    color = s.mix(
        s.product(dirt, s.ramp(grit, 0.43, 0.66), 0.31),
        color, (0.113, 0.083, 0.052)
    )
    color = s.shade(color, s.mul(grip, 0.74), (0.30, 0.32, 0.30))
    color = s.mix(
        s.mul(panel_lip, 0.115), color, faded
    )

    # A continuous metric coordinate around the outside of the tote.
    # The straight sections continue into circular corner arcs.
    cx = 0.474
    cy = 0.369
    radius = 0.097
    quarter = cx + cy + radius * PI * 0.5

    dx = s.maximum(s.sub(ax, cx), 0.0)
    dy = s.maximum(s.sub(ay, cy), 0.0)
    arc = s.math('ARCTAN2', dx, s.maximum(dy, 0.000001))

    quarter_u = s.add(
        s.add(
            s.minimum(ax, cx),
            s.sub(cy, s.minimum(ay, cy))
        ),
        s.mul(arc, radius)
    )

    rear_half = s.math('GREATER_THAN', y, 0.0)
    positive_x = s.math('GREATER_THAN', x, 0.0)

    half_u = s.add(
        s.mul(quarter_u, s.inv(rear_half)),
        s.mul(s.sub(2.0 * quarter, quarter_u), rear_half)
    )

    perimeter_u = s.add(
        s.mul(half_u, positive_x),
        s.mul(s.sub(4.0 * quarter, half_u), s.inv(positive_x))
    )

    rim_edge = s.product(
        s.ramp(z, 0.548, 0.574),
        s.union(
            s.near(z, 0.683, 0.008, 0.025),
            s.near(z, 0.567, 0.005, 0.016),
            s.mul(corner, 0.85)
        )
    )

    rib_edge = s.product(
        long_side,
        s.band(z, 0.159, 0.517, 0.006),
        s.inv(s.ramp(depth, 0.004, 0.015)),
        s.union(
            s.near(ax, 0.120, 0.003, 0.014),
            s.near(ax, 0.461, 0.003, 0.014)
        )
    )

    toe_edge = s.product(
        foot_zone,
        s.union(
            s.near(z, 0.013, 0.006, 0.028),
            s.near(z, 0.105, 0.004, 0.020),
            corner
        )
    )

    edge = s.union(
        rim_edge, rib_edge, toe_edge,
        s.mul(corner, 0.95),
        s.mul(foot_zone, 0.54)
    )

    density = s.add(
        0.025,
        s.mul(edge, (0.395, 0.33, 0.42)[level])
    )
    density = s.mul(density, s.add(0.68, s.mul(medium, 0.64)))

    scratch = 0.0

    angles = (
        -1.29, -0.98, -0.67, -0.41, -0.22, -0.083,
        0.034, 0.16, 0.31, 0.55, 0.84, 1.14, 1.46
    )

    for k, angle in enumerate(angles):
        layer = scratch_layer(
            s, perimeter_u, z,
            angle + r.uniform(-0.092, 0.092),
            r.uniform(0.013, 0.024),
            r.uniform(0.217, 0.337),
            23.71 + level * 67.1 + k * 4.039,
            density
        )
        scratch = s.maximum(scratch, s.mul(layer, r.uniform(0.57, 1.0)))

    # Crosswise cuts and dragging marks on the horizontal stacking ledge.
    ledge_marks = 0.0

    for k, angle in enumerate((-1.11, -0.52, 0.13, 0.61, 1.24)):
        layer = scratch_layer(
            s, x, y, angle + r.uniform(-0.23, 0.23),
            r.uniform(0.011, 0.021), r.uniform(0.16, 0.29),
            314.2 + level * 13.7 + k * 2.51, 0.42
        )
        ledge_marks = s.maximum(ledge_marks, layer)

    ledge_marks = s.product(
        ledge_marks, upward, s.ramp(z, 0.645, 0.688)
    )

    scratch = s.product(
        s.maximum(scratch, ledge_marks),
        weatherable,
        s.inv(s.mul(grip, 0.76))
    )

    # A few longer, particularly visible independent score marks.
    for side_index, (u, gate, reach) in enumerate((
        (x, front, 0.443), (x, rear, 0.443),
        (y, left, 0.338), (y, right, 0.338)
    )):
        for k in range(5):
            a = r.uniform(-1.15, 1.15)
            if k < 3:
                a *= 0.40

            line = s.stroke(
                u, z,
                r.uniform(-reach, reach),
                r.uniform(0.154, 0.516),
                a, r.uniform(0.063, 0.290),
                r.uniform(0.00028, 0.00087),
                0.00042
            )
            scratch = s.maximum(
                scratch, s.product(line, gate, weatherable,
                                   r.uniform(0.47, 0.88))
            )

    color = s.mix(s.mul(scratch, 0.83), color, scrape_tint)

    # Fork tine contact. Each score has a dark trough and a sharply
    # displaced, pale lip along one edge of the torn polyethylene.
    rubber = 0.0
    steel = 0.0
    torn = 0.0
    lip = 0.0
    opening_dirt = 0.0

    for face_index, (u, gate, inner, outer) in enumerate((
        (x, front, 0.117, 0.311),
        (x, rear, 0.117, 0.311),
        (y, left, 0.090, 0.262),
        (y, right, 0.090, 0.262)
    )):
        for sign in (-1.0, 1.0):
            center = sign * (inner + outer) * 0.5
            half = (outer - inner) * 0.5

            lintel = s.product(
                gate,
                s.near(u, center, half - 0.013, half + 0.026),
                s.near(z, 0.112, 0.004, 0.019)
            )
            opening_dirt = s.maximum(
                opening_dirt, s.mul(lintel, r.uniform(0.57, 0.95))
            )

            jamb = sign * r.choice((inner, outer))
            edge_x = jamb + r.uniform(-0.012, 0.012)
            edge_z = r.uniform(0.099, 0.134)
            angle = r.uniform(-0.27, 0.27)
            length = r.uniform(0.071, 0.179)

            for k in range(3):
                a = angle + r.uniform(-0.073, 0.073)
                cx0 = edge_x + r.uniform(-0.025, 0.023)
                cz0 = edge_z + r.uniform(-0.011, 0.010)

                along, across = s.rotate2(
                    s.sub(u, cx0), s.sub(z, cz0), a
                )

                extent = length * r.uniform(0.31, 0.59)
                ends = s.inv(s.ramp(
                    s.absolute(along), extent * 0.78, extent
                ))

                waviness = s.add(
                    s.mul(s.sub(fine, 0.5), 0.0038),
                    s.mul(s.sub(grit, 0.5), 0.0019)
                )
                cross = s.add(across, waviness)
                width = r.uniform(0.0011, 0.0041)

                trench = s.product(
                    gate, ends,
                    s.near(cross, 0.0, width * 0.61, width + 0.0005)
                )

                bright_lip = s.product(
                    gate, ends,
                    s.near(
                        cross, width * r.choice((-1.0, 1.0)),
                        0.00043, 0.00114
                    ),
                    s.ramp(grit, 0.265, 0.53)
                )

                torn = s.maximum(torn, trench)
                lip = s.maximum(lip, bright_lip)

                if r.random() < 0.57:
                    rubber = s.maximum(
                        rubber, s.mul(trench, r.uniform(0.67, 0.99))
                    )
                else:
                    steel = s.maximum(
                        steel, s.mul(trench, r.uniform(0.60, 0.96))
                    )

            jamb_cut = s.stroke(
                u, z, jamb + r.uniform(-0.009, 0.009),
                r.uniform(0.046, 0.084),
                r.uniform(1.28, 1.83),
                r.uniform(0.043, 0.105),
                r.uniform(0.0012, 0.0032), 0.00064
            )

            rubber = s.maximum(
                rubber, s.product(jamb_cut, gate, 0.83)
            )

    fork_gate = s.inv(s.ramp(z, 0.152, 0.174))
    rubber = s.mul(rubber, fork_gate)
    steel = s.mul(steel, fork_gate)
    lip = s.mul(lip, fork_gate)
    torn = s.mul(torn, fork_gate)

    color = s.shade(
        color, s.mul(opening_dirt, 0.64), (0.22, 0.197, 0.147)
    )
    color = s.mix(rubber, color, (0.009, 0.011, 0.012))
    color = s.mix(steel, color, (0.111, 0.089, 0.067))
    color = s.mix(
        s.mul(lip, 0.84), color,
        (0.655, 0.694, 0.672) if level != 1 else
        (0.759, 0.720, 0.602)
    )

    # Dried slime and isolated rust drips with varying origins and ends.
    # The centreline follows a slowly wandering path. Fine discontinuities
    # interrupt the film without changing the overall direction of gravity.
    bend = s.mul(s.sub(broad, 0.5), 0.018)
    bend2 = s.mul(s.sub(medium, 0.5), 0.0031)
    flow_x = s.add(x, s.add(bend, bend2))
    flow_y = s.sub(y, s.add(s.mul(bend, 0.79), bend2))

    slime = 0.0
    rust = 0.0
    wet = 0.0

    drip_specs = (
        (
            (0, -0.344, 0.613, 0.214, 0.0032, 0.78),
            (0,  0.253, 0.681, 0.468, 0.0017, 0.32),
            (1, -0.263, 0.695, 0.344, 0.0025, 0.74),
            (2,  0.186, 0.673, 0.109, 0.0042, 0.55),
            (3, -0.130, 0.682, 0.512, 0.0021, 0.89),
        ),
        (
            (0,  0.343, 0.694, 0.312, 0.0023, 0.59),
            (0, -0.181, 0.622, 0.493, 0.0014, 0.82),
            (1, -0.373, 0.658, 0.168, 0.0031, 0.42),
            (2, -0.223, 0.688, 0.401, 0.0019, 0.86),
            (3,  0.269, 0.697, 0.217, 0.0037, 0.76),
            (3, -0.290, 0.631, 0.520, 0.0016, 0.34),
        ),
        (
            (0, -0.073, 0.688, 0.336, 0.0039, 0.43),
            (0,  0.413, 0.661, 0.531, 0.0019, 0.87),
            (1, -0.175, 0.694, 0.395, 0.0023, 0.58),
            (2,  0.056, 0.682, 0.122, 0.0032, 0.61),
            (3, -0.311, 0.681, 0.374, 0.0026, 0.76),
        )
    )

    flows = ((flow_x, front), (flow_x, rear),
             (flow_y, left), (flow_y, right))

    for k, (side, center, start, bottom, width, red) in enumerate(
        drip_specs[level]
    ):
        u, gate = flows[side]

        curve = s.mul(
            s.sub(z, start), r.uniform(-0.026, 0.026)
        )
        path = s.add(u, curve)

        broken = s.noise(
            s.stretch(
                s.offset(q, (k * 2.31, 7.13, 0.19)),
                (1.9, 1.9, 17.0)
            ), 4.0, 2.2, 0.59
        )

        trail = s.product(
            gate, weatherable,
            s.band(z, bottom, start, 0.004),
            s.near(path, center, width * 0.47, width + 0.00076),
            s.ramp(broken, 0.306, 0.473)
        )

        boundary = s.product(
            gate, weatherable,
            s.band(z, bottom, start, 0.005),
            s.near(path, center + width, 0.00025, 0.00092),
            s.ramp(broken, 0.38, 0.55)
        )

        droplet = s.product(
            gate,
            s.near(path, center, width * 0.72, width * 1.5),
            s.near(z, bottom, 0.0016, 0.0055)
        )

        rust = s.maximum(
            rust, s.mul(s.union(trail, boundary, droplet), red)
        )
        slime = s.maximum(
            slime, s.mul(trail, 1.0 - red * 0.72)
        )
        wet = s.maximum(wet, s.mul(trail, 0.61))

    drain_x = s.sub(x, 0.019)
    drain_z = s.sub(z, 0.238)
    drain_radius = s.math(
        'SQRT',
        s.add(s.mul(drain_x, drain_x), s.mul(drain_z, drain_z))
    )

    drain_shadow = s.product(
        front,
        s.inv(s.ramp(drain_radius, 0.040, 0.052)),
        s.ramp(depth, 0.003, 0.016)
    )

    color = s.shade(
        color, s.mul(drain_shadow, 0.81), (0.184, 0.174, 0.134)
    )

    leak_x = s.add(
        flow_x, s.mul(s.sub(z, 0.20), (0.026, -0.047, 0.016)[level])
    )
    leak = s.product(
        front,
        s.near(leak_x, 0.019, 0.0031, 0.0104),
        s.band(z, (0.041, 0.109, 0.066)[level], 0.208, 0.008),
        s.ramp(flow_noise, 0.235, 0.494)
    )
    plug_stain = s.product(
        front, s.near(drain_radius, 0.043, 0.002, 0.007),
        s.inv(s.ramp(z, 0.229, 0.266)),
        s.ramp(fine, 0.28, 0.62)
    )

    rust = s.union(rust, s.mul(leak, 0.78), s.mul(plug_stain, 0.74))
    wet = s.maximum(wet, leak)

    stain = s.mix(
        medium, (0.064, 0.024, 0.009), (0.217, 0.073, 0.022)
    )
    color = s.mix(s.mul(rust, 0.82), color, stain)
    color = s.mix(s.mul(slime, 0.57), color, (0.098, 0.108, 0.065))

    salt = s.product(
        s.ramp(grit, 0.544, 0.675),
        s.ramp(fine, 0.47, 0.645),
        s.union(
            s.mul(wet, 0.66), s.mul(dirt, 0.43),
            s.mul(panel_dirt, 0.53)
        ),
        weatherable
    )
    color = s.mix(s.mul(salt, 0.59), color, (0.689, 0.695, 0.629))

    # The lower blue tote has a hand-fused repair in the front panel.
    weld = 0.0
    heat_zone = 0.0

    if level == 0:
        wx = s.sub(x, 0.282)
        wz = s.sub(z, 0.321)
        wa, wb = s.rotate2(wx, wz, -0.405)

        bead_wander = s.add(
            s.mul(s.math('SINE', s.mul(wa, 113.0)), 0.0014),
            s.mul(s.sub(fine, 0.5), 0.0025)
        )

        bead_d = s.absolute(s.sub(wb, bead_wander))

        weld_gate = s.product(
            front,
            s.near(wa, 0.0, 0.083, 0.101),
            s.ramp(depth, 0.009, 0.016)
        )

        weld = s.product(
            weld_gate,
            s.inv(s.ramp(bead_d, 0.0022, 0.0044))
        )
        heat_zone = s.product(
            weld_gate,
            s.inv(s.ramp(bead_d, 0.006, 0.012))
        )

        ripples = s.add(
            0.55,
            s.mul(s.math('SINE', s.add(
                s.mul(wa, 1050.0), s.mul(wb, 171.0)
            )), 0.30)
        )

        color = s.mix(
            s.mul(heat_zone, 0.37), color, (0.027, 0.089, 0.148)
        )
        color = s.mix(
            s.mul(weld, 0.92), color,
            s.mix(ripples, (0.037, 0.105, 0.158),
                  (0.129, 0.246, 0.294))
        )

        weld = s.mul(weld, s.add(0.54, s.mul(ripples, 0.46)))

    # One fine, unbranched fracture runs from the broken-out rim.
    crack = 0.0

    if level == 1:
        crack_points = (
            (-0.2720, 0.6170),
            (-0.2690, 0.5995),
            (-0.2707, 0.5810),
            (-0.2652, 0.5600),
            (-0.2630, 0.5450),
            (-0.2578, 0.5270),
            (-0.2589, 0.5110),
            (-0.2555, 0.4990),
        )

        for a, b in zip(crack_points[:-1], crack_points[1:]):
            dx = b[0] - a[0]
            dz = b[1] - a[1]
            length = math.sqrt(dx * dx + dz * dz)

            line = s.stroke(
                x, z, (a[0] + b[0]) * 0.5,
                (a[1] + b[1]) * 0.5,
                math.atan2(dz, dx),
                length * 1.24, 0.00036, 0.00039
            )
            crack = s.maximum(crack, line)

        crack = s.mul(crack, front)
        color = s.mix(s.mul(crack, 0.94), color, (0.028, 0.024, 0.016))

    rough = s.add(0.474, s.mul(peel, 0.087))
    rough = s.add(rough, s.mul(dirt, 0.086))
    rough = s.add(rough, s.mul(salt, 0.098))
    rough = s.add(rough, s.mul(scratch, 0.048))
    rough = s.sub(rough, s.mul(wet, 0.246))
    rough = s.sub(rough, s.mul(steel, 0.164))
    rough = s.sub(rough, s.mul(weld, 0.195))

    peel_height = s.add(s.mul(peel, 0.70), s.mul(micro, 0.30))
    n = s.bump(peel_height, 0.235, 0.00024)

    score_height = s.sub(s.mul(panel_lip, 0.29), s.mul(scratch, 0.72))
    score_height = s.sub(score_height, s.mul(crack, 1.32))
    n = s.bump(score_height, 0.49, 0.00068, n)

    damage = s.sub(s.mul(lip, 0.76), s.mul(torn, 0.83))
    damage = s.add(damage, s.mul(weld, 1.17))
    damage = s.add(damage, s.mul(salt, 0.09))
    n = s.bump(damage, 0.58, 0.0020, n)

    return s.finish(color, s.clamp(rough), n)


plastic = [
    plastic_material(
        0, "HDPE | faded dock blue",
        (0.027, 0.108, 0.220),
        (0.119, 0.273, 0.399),
        (0.454, 0.566, 0.592)
    ),
    plastic_material(
        1, "HDPE | grey-white",
        (0.463, 0.477, 0.450),
        (0.666, 0.682, 0.633),
        (0.223, 0.196, 0.151)
    ),
    plastic_material(
        2, "HDPE | weathered blue-grey",
        (0.105, 0.202, 0.283),
        (0.282, 0.408, 0.464),
        (0.546, 0.632, 0.641)
    ),
]


def fitting_material(name, dark, light, roughness, frequency):
    s = Surface(name, dark)
    coarse = s.noise(s.coord, frequency, 3.0, 0.57, 0.11)
    fine = s.noise(s.offset(s.coord, (7.1, 2.4, 0.3)),
                   367.0, 2.0, 0.55)
    col = s.mix(s.ramp(coarse, 0.20, 0.81), dark, light)
    rough = s.add(roughness - 0.05, s.mul(fine, 0.1))
    n = s.bump(fine, 0.22, 0.00028)
    return s.finish(col, rough, n)


plug_mat = fitting_material(
    "Drain | threaded aged plastic",
    (0.166, 0.197, 0.188),
    (0.446, 0.482, 0.431),
    0.36, 36.0
)

cord_mat = fitting_material(
    "Drain | wet retaining cord",
    (0.014, 0.019, 0.016),
    (0.076, 0.076, 0.054),
    0.51, 97.0
)


def fracture_material():
    s = Surface("Broken rim | exposed closed-cell insulation",
                (0.568, 0.388, 0.131))

    x, y, z = s.local_coordinates(1)
    p = s.coord
    grain = s.noise(p, 325.0, 2.0, 0.64, 0.17)
    coarse = s.noise(p, 83.0, 2.7, 0.61, 0.15)
    pores = s.ramp(grain, 0.574, 0.693)

    foam = s.mix(
        s.ramp(coarse, 0.24, 0.73),
        (0.283, 0.168, 0.046),
        (0.729, 0.540, 0.218)
    )
    foam = s.shade(foam, s.mul(pores, 0.88), (0.19, 0.137, 0.075))

    edge = s.add(y, s.mul(s.sub(coarse, 0.5), 0.0038))
    skin = s.union(
        s.inv(s.ramp(edge, -0.491, -0.488)),
        s.ramp(edge, -0.393, -0.389)
    )
    skin_col = s.mix(grain, (0.392, 0.382, 0.328),
                     (0.710, 0.700, 0.622))
    col = s.mix(skin, foam, skin_col)
    rough = s.sub(0.795, s.mul(skin, 0.255))

    h = s.sub(s.mul(coarse, 0.52), s.mul(pores, 0.48))
    n = s.bump(h, 0.67, 0.0013)
    return s.finish(col, rough, n)


foam_mat = fracture_material()


# ---------------------------------------------------------------------------
# Overlapping flake ice. Each layer consists of irregular clipped facets.
# The exposed boundaries have crisp wet edges and shallow relief.
# ---------------------------------------------------------------------------

def flake_layer(s, x, y, angle, size, seed):
    u, v = s.rotate2(x, y, angle)
    u = s.add(s.div(u, size), seed * 0.711)
    v = s.add(s.div(v, size * 0.87), seed * 0.397)

    row = s.floor(v)
    shift, unused_a, unused_b, unused_c = s.hash(row, 1.0, seed + 12.1)
    u = s.add(u, shift)

    col = s.floor(u)
    r0, r1, r2, r3 = s.hash(col, row, seed)

    a = s.sub(s.sub(u, col), 0.5)
    b = s.sub(s.sub(v, row), 0.5)

    a = s.sub(a, s.mul(s.sub(r1, 0.5), 0.13))
    b = s.sub(b, s.mul(s.sub(r2, 0.5), 0.13))

    skew = s.mul(s.sub(r3, 0.5), 0.72)
    a = s.add(a, s.mul(b, skew))

    length = s.add(0.225, s.mul(r1, 0.164))
    width = s.add(0.105, s.mul(r2, 0.205))
    da = s.sub(length, s.absolute(a))
    db = s.sub(width, s.absolute(b))

    cut1 = s.sub(
        s.add(0.21, s.mul(r0, 0.17)),
        s.add(s.mul(a, 0.76), s.mul(b, 0.97))
    )
    cut2 = s.add(
        s.add(0.22, s.mul(r3, 0.14)),
        s.add(s.mul(a, 0.91), s.mul(b, 0.71))
    )

    edge = s.minimum(s.minimum(da, db), s.minimum(cut1, cut2))
    edge = s.mul(edge, size)

    cover = s.ramp(edge, 0.0, 0.00068)
    rim = s.product(
        cover, s.inv(s.ramp(edge, 0.00045, 0.00135))
    )

    tilt = s.add(
        s.mul(a, s.sub(r1, 0.5)),
        s.mul(b, s.sub(r2, 0.5))
    )

    shade = s.clamp(s.add(s.add(0.22, s.mul(r0, 0.65)), tilt))
    relief = s.add(s.add(0.23, s.mul(r3, 0.46)), s.mul(tilt, 0.57))
    relief = s.add(relief, s.mul(rim, 0.16))

    return cover, shade, relief, rim


def ice_material(name, shadow, light, seed, loose=False):
    s = Surface(name, light)
    x, y, z = s.local_coordinates(2)
    ax, ay = s.absolute(x), s.absolute(y)
    p = s.offset(s.coord, (seed, seed * 0.713, seed * 0.419))

    cloud = s.noise(p, 6.9, 3.0, 0.54, 0.17)
    milky = s.noise(s.offset(p, (3.7, 1.4, 9.0)),
                    28.0, 2.8, 0.59, 0.19)
    grain = s.noise(p, 277.0, 2.0, 0.54)

    # Slightly tilted sampling planes keep the relief coherent on steep
    # sections of the mound and on individual fragments.
    fx = s.add(x, s.mul(z, 0.17))
    fy = s.sub(y, s.mul(z, 0.23))

    aggregate = s.add(s.mul(cloud, 0.43), s.mul(milky, 0.29))
    aggregate = s.add(aggregate, 0.108)

    height = s.mul(milky, 0.32)
    edges = 0.0
    coverage = 0.0

    specs = (
        (0.19, 0.064),
        (-0.84, 0.051),
        (1.21, 0.041),
        (-0.31, 0.047),
        (0.73, 0.036),
        (-1.35, 0.030),
        (0.43, 0.026),
        (-0.61, 0.023),
        (1.45, 0.018),
    )

    if loose:
        specs = ((0.27, 0.017), (-1.13, 0.013), (0.81, 0.009))

    for k, (angle, size) in enumerate(specs):
        mask, value, h, rim = flake_layer(
            s, fx, fy, angle + seed * 0.067,
            size, seed + 11.39 * k
        )

        weight = s.mul(mask, 0.79 if not loose else 0.34)
        aggregate = s.add(
            s.mul(aggregate, s.inv(weight)), s.mul(weight, value)
        )
        height = s.add(
            s.mul(height, s.inv(weight)), s.mul(weight, h)
        )
        edges = s.maximum(s.mul(edges, s.inv(weight)), rim)
        coverage = s.maximum(coverage, mask)

    aggregate = s.add(
        s.mul(aggregate, 0.72),
        s.mul(s.add(s.mul(cloud, 0.60), s.mul(milky, 0.40)), 0.28)
    )

    col = s.mix(s.ramp(aggregate, 0.095, 0.865), shadow, light)
    col = s.mix(s.mul(edges, 0.35), col, (0.899, 0.938, 0.951))

    if not loose:
        gaps = s.product(
            s.inv(coverage),
            s.add(0.34, s.mul(milky, 0.66))
        )
        col = s.mix(s.mul(gaps, 0.45), col, (0.197, 0.313, 0.369))

    wall_wet = s.product(
        s.maximum(s.ramp(ax, 0.383, 0.508),
                  s.ramp(ay, 0.282, 0.405)),
        s.inv(s.ramp(z, 0.645, 0.715))
    )

    hx = s.mul(s.add(x, 0.107), 5.15)
    hy = s.mul(s.add(y, 0.080), 5.94)
    hollow = s.inv(s.ramp(
        s.add(s.mul(hx, hx), s.mul(hy, hy)), 0.025, 1.18
    ))
    hollow = s.mul(hollow, s.inv(s.ramp(z, 0.663, 0.727)))

    col = s.mix(s.mul(wall_wet, 0.55), col, (0.212, 0.344, 0.399))
    col = s.mix(s.mul(hollow, 0.38), col, (0.247, 0.383, 0.437))

    bend = s.mul(s.sub(milky, 0.5), 0.039)
    pink_a = s.product(
        s.near(s.add(x, bend), -0.236, 0.047, 0.163),
        s.inv(s.ramp(y, -0.331, -0.271))
    )
    pink_b = s.product(
        s.near(s.sub(y, bend), 0.103, 0.020, 0.109),
        s.ramp(x, 0.393, 0.480)
    )
    pink = s.product(
        s.maximum(pink_a, s.mul(pink_b, 0.63)),
        wall_wet, s.add(0.39, s.mul(milky, 0.61))
    )
    col = s.mix(s.mul(pink, 0.61), col, (0.577, 0.298, 0.270))

    scales = 0.0

    if not loose:
        for cx, cy, rx, ry, angle in (
            (-0.281, -0.351, 0.011, 0.0050, 0.46),
            (-0.251, -0.337, 0.008, 0.0038, -0.31),
            (-0.213, -0.362, 0.010, 0.0041, 0.82),
            ( 0.422,  0.109, 0.010, 0.0048, 1.08),
            ( 0.373, -0.258, 0.009, 0.0042, -0.74),
            (-0.385,  0.239, 0.009, 0.0040, 0.24),
            ( 0.156, -0.319, 0.007, 0.0038, 0.92)
        ):
            u, v = s.rotate2(s.sub(x, cx), s.sub(y, cy), angle)
            u = s.div(u, rx)
            v = s.div(v, ry)
            d = s.add(s.mul(u, u), s.mul(v, v))
            mark = s.inv(s.ramp(d, 0.72, 1.13))
            scales = s.maximum(scales, mark)

        col = s.mix(s.mul(scales, 0.94), col, (0.405, 0.557, 0.613))

    rough = s.add(0.162, s.mul(grain, 0.095))
    rough = s.add(rough, s.mul(aggregate, 0.055))
    rough = s.sub(rough, s.mul(wall_wet, 0.065))
    rough = s.sub(rough, s.mul(hollow, 0.038))
    rough = s.sub(rough, s.mul(scales, 0.083))

    n = s.bump(grain, 0.13, 0.00023)
    n = s.bump(height, 0.27 if loose else 0.68,
               0.00069 if loose else 0.0033, n)
    n = s.bump(edges, 0.20 if loose else 0.36, 0.00057, n)

    return s.finish(col, s.clamp(rough), n, s.mul(scales, 0.44))


ice_mats = [
    ice_material(
        "Ice | settled overlapping flakes",
        (0.240, 0.383, 0.446),
        (0.865, 0.913, 0.932), 3.19
    ),
    ice_material(
        "Ice | wet clear-blue splinters",
        (0.194, 0.329, 0.396),
        (0.683, 0.814, 0.861), 7.91, True
    ),
    ice_material(
        "Ice | cloudy loose flakes",
        (0.401, 0.539, 0.583),
        (0.908, 0.948, 0.954), 11.73, True
    ),
]


# ---------------------------------------------------------------------------
# Geometry assembly
# ---------------------------------------------------------------------------

bm = bmesh.new()
detail_layer = bm.faces.layers.float.new("detail")
normal_hints = {}

current_level = 0
origin = Vector((0.0, 0.0, DOCK))
ca = 1.0
sa = 0.0
body_mat = plastic[0]


def set_level(level):
    global current_level, origin, ca, sa, body_mat
    current_level = level
    ox, oy, angle = placements[level]
    origin = Vector((ox, oy, DOCK + PITCH * level))
    ca, sa = cos(angle), sin(angle)
    body_mat = plastic[level]


def rotate_local(p):
    return Vector((
        ca * p[0] - sa * p[1],
        sa * p[0] + ca * p[1],
        p[2]
    ))


def vertex(p, normal=None):
    v = bm.verts.new(origin + rotate_local(p))
    if normal is not None:
        n = rotate_local(normal)
        if n.length_squared > 1.0e-14:
            normal_hints[v] = n.normalized()
    return v


def face(vertices, mat=None, detail=1.0, smooth=True):
    vs = []
    for v in vertices:
        if not vs or vs[-1] != v:
            vs.append(v)

    if len(vs) > 1 and vs[0] == vs[-1]:
        vs.pop()

    if len(vs) < 3:
        return None

    if len(set(vs)) != len(vs):
        raise RuntimeError("Repeated vertex in ToteStack polygon")

    f = bm.faces.new(vs)
    f.material_index = body_mat if mat is None else mat
    f[detail_layer] = float(detail)
    f.smooth = smooth
    return f


def bridge(a, b, mat=None, detail=1.0, smooth=True):
    if len(a) != len(b):
        raise RuntimeError("Mismatched closed profiles")

    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), mat, detail, smooth)


def bridge_open(a, b, mat=None, detail=1.0, smooth=True):
    if a == b:
        return

    na, nb = len(a) - 1, len(b) - 1
    i, j = 0, 0

    while i < na or j < nb:
        ta = (i + 1) / na if i < na else 2.0
        tb = (j + 1) / nb if j < nb else 2.0

        if abs(ta - tb) < 1.0e-8:
            face((a[i], a[i + 1], b[j + 1], b[j]),
                 mat, detail, smooth)
            i += 1
            j += 1
        elif ta < tb:
            face((a[i], a[i + 1], b[j]), mat, detail, smooth)
            i += 1
        else:
            face((a[i], b[j + 1], b[j]), mat, detail, smooth)
            j += 1


def bridge_quadrants(a, b, mat=None, detail=1.0, smooth=True):
    for q in range(4):
        qa, qb = a[q], b[q]

        if qa != qb:
            if len(qa) == 1:
                for j in range(len(qb) - 1):
                    face((qa[0], qb[j + 1], qb[j]),
                         mat, detail, smooth)
            elif len(qb) == 1:
                for j in range(len(qa) - 1):
                    face((qa[j], qa[j + 1], qb[0]),
                         mat, detail, smooth)
            else:
                bridge_open(qa, qb, mat, detail, smooth)

        r = (q + 1) % 4
        face((qa[-1], a[r][0], b[r][0], qb[-1]),
             mat, detail, smooth)


def flatten(q):
    return [v for part in q for v in part]


def wall_y(z):
    return 0.444 + (z - 0.130) * (0.019 / 0.405)


def ring_quadrants(hx, hy, radius, z, radial, vertical,
                   segments=5, profile_index=None):
    result = []

    for q in range(4):
        sx = 1.0 if q in (0, 3) else -1.0
        sy = 1.0 if q in (0, 1) else -1.0
        cx = sx * (hx - radius)
        cy = sy * (hy - radius)
        quadrant = []

        for j in range(segments + 1):
            a = q * PI * 0.5 + j * PI * 0.5 / segments
            nx, ny = cos(a), sin(a)

            px = cx + radius * nx
            py = cy + radius * ny
            pz = z
            hint = (nx * radial, ny * radial, vertical)

            if segments == 5 and profile_index in (3, 4, 5, 6):
                depth = (0.0, 0.003, 0.028,
                         0.028, 0.003, 0.0)[j]
                depth *= (0.96, 1.04, 1.0, 0.93)[q]

                if profile_index == 3:
                    pz -= depth * 0.84
                    px -= nx * depth * 0.23
                    py -= ny * depth * 0.23
                elif profile_index == 4:
                    pz -= depth
                    px -= nx * depth * 0.16
                    py -= ny * depth * 0.16
                elif profile_index == 5:
                    pz -= depth * 0.89
                elif profile_index == 6:
                    pz -= depth * 0.68

                if j in (1, 2, 3, 4):
                    hint = None

            quadrant.append(vertex((px, py, pz), hint))

        result.append(quadrant)

    return result


# ---------------------------------------------------------------------------
# Continuous four-way moulded skid
# ---------------------------------------------------------------------------

X_BOUNDS = (
    (-0.548, -0.311),
    (-0.117,  0.117),
    ( 0.311,  0.548),
)

Y_BOUNDS = (
    (-0.443, -0.262),
    (-0.090,  0.090),
    ( 0.262,  0.443),
)


def foot_layers(ix, iy):
    layers = [[], [], [], []]

    for q in range(4):
        sx = 1.0 if q in (0, 3) else -1.0
        sy = 1.0 if q in (0, 1) else -1.0

        outside_x = ((ix == 2 and sx > 0.0) or
                     (ix == 0 and sx < 0.0))
        outside_y = ((iy == 2 and sy > 0.0) or
                     (iy == 0 and sy < 0.0))
        outside = int(outside_x) + int(outside_y)

        for layer in range(4):
            # Long uninterrupted rounded corners share their upper row.
            if outside == 2 and layer == 1:
                layers[layer].append(layers[0][q])
                continue

            # Hidden inside corners terminate directly on the bearing plane.
            if outside == 0 and layer == 3:
                layers[layer].append(layers[2][q])
                continue

            x0, x1 = X_BOUNDS[ix]
            y0, y1 = Y_BOUNDS[iy]

            exterior_inset = (0.0, 0.001, 0.004, 0.014)[layer]
            interior_inset = (0.0, 0.022, 0.027, 0.039)[layer]

            x0 += exterior_inset if ix == 0 else interior_inset
            x1 -= exterior_inset if ix == 2 else interior_inset
            y0 += exterior_inset if iy == 0 else interior_inset
            y1 -= exterior_inset if iy == 2 else interior_inset

            ex = x1 if sx > 0.0 else x0
            ey = y1 if sy > 0.0 else y0

            z = (0.112, 0.081, 0.014, 0.0)[layer]
            if outside == 0 and layer == 2:
                z = 0.0
                ex -= sx * 0.012
                ey -= sy * 0.012

            if current_level > 0 and z == 0.0:
                z = -0.005

            if outside == 2:
                radius = (0.080, 0.079, 0.076, 0.066)[layer]
                segments = 3 if layer == 3 else 5
            elif outside == 1:
                radius = (0.020, 0.025, 0.024, 0.014)[layer]
                segments = 0 if layer == 3 else 1
            else:
                radius = 0.0
                segments = 0

            quadrant = []

            if segments == 0:
                inset = 0.006 if layer == 3 else 0.0
                px = ex - sx * inset
                py = ey - sy * inset

                if layer == 0:
                    hint = (sx * 0.22, sy * 0.22, -0.95)
                elif layer == 1:
                    hint = (sx * 0.62, sy * 0.62, -0.32)
                else:
                    hint = (sx * 0.48, sy * 0.48, -0.76)

                quadrant.append(vertex((px, py, z), hint))

            else:
                cx = ex - sx * radius
                cy = ey - sy * radius

                for j in range(segments + 1):
                    a = q * PI * 0.5 + j * PI * 0.5 / segments
                    nx, ny = cos(a), sin(a)
                    px = cx + radius * nx
                    py = cy + radius * ny

                    if layer == 0:
                        outer_normal = (
                            (outside_x and abs(nx) > 0.7) or
                            (outside_y and abs(ny) > 0.7)
                        )

                        if outside == 2 or outer_normal:
                            hint = (nx, ny, -0.07)
                        else:
                            hint = (nx * 0.44, ny * 0.44, -0.90)
                    elif layer == 1:
                        hint = (nx, ny, -0.21)
                    elif layer == 2:
                        hint = (nx, ny, -0.16)
                    else:
                        hint = (nx * 0.67, ny * 0.67, -0.74)

                    quadrant.append(vertex((px, py, z), hint))

            layers[layer].append(quadrant)

    return layers


def make_skid(wall_ring):
    tops = {}

    for iy in range(3):
        for ix in range(3):
            layers = foot_layers(ix, iy)
            tops[ix, iy] = layers[0]

            bridge_quadrants(layers[0], layers[1], detail=0.94)
            bridge_quadrants(layers[1], layers[2], detail=0.94)
            bridge_quadrants(layers[2], layers[3], detail=0.65)

            face(list(reversed(flatten(layers[3]))),
                 detail=0.15, smooth=False)

    for iy in range(3):
        for ix in range(2):
            a = tops[ix, iy]
            b = tops[ix + 1, iy]

            face((a[3][-1], b[2][0], b[1][-1], a[0][0]),
                 detail=0.18, smooth=False)

            if iy == 0:
                face((a[3][0], b[2][-1], b[2][0], a[3][-1]),
                     detail=0.55, smooth=False)

            if iy == 2:
                face((a[0][0], b[1][-1], b[1][0], a[0][-1]),
                     detail=0.55, smooth=False)

    for ix in range(3):
        for iy in range(2):
            a = tops[ix, iy]
            b = tops[ix, iy + 1]

            face((a[0][-1], b[3][0], b[2][-1], a[1][0]),
                 detail=0.18, smooth=False)

            if ix == 0:
                face((a[1][-1], a[1][0], b[2][-1], b[2][0]),
                     detail=0.55, smooth=False)

            if ix == 2:
                face((a[0][0], b[3][-1], b[3][0], a[0][-1]),
                     detail=0.55, smooth=False)

    for ix in range(2):
        for iy in range(2):
            a = tops[ix, iy]
            b = tops[ix + 1, iy]
            c = tops[ix + 1, iy + 1]
            d = tops[ix, iy + 1]
            face((a[0][0], b[1][0], c[2][0], d[3][0]),
                 detail=0.15, smooth=False)

    external = (
        tops[2, 2][0],
        tops[0, 2][1],
        tops[0, 0][2],
        tops[2, 0][3]
    )

    for q in range(4):
        bridge_open(external[q], wall_ring[q], detail=1.0)

    runs = [
        [
            tops[2, 2][0][-1], tops[2, 2][1][0],
            tops[1, 2][0][-1], tops[1, 2][1][0],
            tops[0, 2][0][-1], tops[0, 2][1][0],
        ],
        [
            tops[0, 2][1][-1], tops[0, 2][2][0],
            tops[0, 1][1][-1], tops[0, 1][2][0],
            tops[0, 0][1][-1], tops[0, 0][2][0],
        ],
        [
            tops[0, 0][2][-1], tops[0, 0][3][0],
            tops[1, 0][2][-1], tops[1, 0][3][0],
            tops[2, 0][2][-1], tops[2, 0][3][0],
        ],
        [
            tops[2, 0][3][-1], tops[2, 0][0][0],
            tops[2, 1][3][-1], tops[2, 1][0][0],
            tops[2, 2][3][-1], tops[2, 2][0][0],
        ],
    ]

    for q, lower in enumerate(runs):
        upper = (wall_ring[q][-1], wall_ring[(q + 1) % 4][0])
        face(lower + [upper[1], upper[0]], detail=1.0)


# ---------------------------------------------------------------------------
# Crisp shallow moulded panels and round-cornered hand pockets
# ---------------------------------------------------------------------------

def wall_loop(side, xmin, xmax, zmin, zmax, radius,
              depth, segments, bias):
    result = []

    for q in range(4):
        sx = 1.0 if q in (0, 3) else -1.0
        sz = 1.0 if q in (0, 1) else -1.0
        cx = xmax - radius if sx > 0 else xmin + radius
        cz = zmax - radius if sz > 0 else zmin + radius

        for j in range(segments + 1):
            a = q * PI * 0.5 + j * PI * 0.5 / segments
            nx, nz = cos(a), sin(a)
            px = cx + radius * nx
            pz = cz + radius * nz
            normal = (-nx * bias, side, -0.04691 - nz * bias)

            result.append(vertex(
                (px, side * (wall_y(pz) - depth), pz), normal
            ))

    return result


def moulded_panel(side, xmin, xmax, split_index=None):
    outer = wall_loop(
        side, xmin, xmax, 0.156, 0.519,
        0.024, 0.0, 1, 0.055
    )
    inner = wall_loop(
        side, xmin + 0.020, xmax - 0.020, 0.176, 0.499,
        0.015, 0.016, 1, 0.086
    )

    split = None

    for i in range(8):
        j = (i + 1) % 8
        if i == split_index:
            px = xmax if i == 7 else xmin
            pz = 0.354
            split = vertex(
                (px, side * wall_y(pz), pz),
                (-0.055 if i == 7 else 0.055, side, -0.04691)
            )
            face((outer[i], split, outer[j], inner[j], inner[i]),
                 detail=1.0, smooth=False)
        else:
            face((outer[i], outer[j], inner[j], inner[i]),
                 detail=1.0, smooth=False)

    face(inner, detail=1.0, smooth=False)
    return outer, split


def make_grip(side):
    outer = wall_loop(
        side, -0.102, 0.102, 0.401, 0.487,
        0.018, 0.0, 3, 0.18
    )

    inner = wall_loop(
        side, -0.086, 0.086, 0.418, 0.476,
        0.012, 0.032, 3, 0.47
    )

    bridge(outer, inner, detail=1.0, smooth=True)
    face(inner, detail=0.82, smooth=False)
    return outer


def surround_roundrect(bl, br, tr, tl, loop, segments):
    corners = (tr, tl, bl, br)
    count = segments + 1

    for q in range(4):
        start = q * count
        end = start + segments
        following = ((q + 1) % 4) * count
        a = corners[q]
        b = corners[(q + 1) % 4]

        for j in range(start, end):
            face((a, loop[j + 1], loop[j]), detail=1.0, smooth=False)

        face((a, b, loop[following], loop[end]),
             detail=1.0, smooth=False)


DRAIN_X = 0.019
DRAIN_Z = 0.238


def drain_recess():
    outer, inner = [], []

    for i in range(12):
        a = TAU * i / 12
        nx, nz = cos(a), sin(a)

        px = DRAIN_X + 0.052 * nx
        pz = DRAIN_Z + 0.052 * nz
        outer.append(vertex(
            (px, -wall_y(pz), pz),
            (-0.13 * nx, -1.0, -0.04691 - 0.13 * nz)
        ))

        px = DRAIN_X + 0.042 * nx
        pz = DRAIN_Z + 0.042 * nz
        inner.append(vertex(
            (px, -wall_y(pz) + 0.017, pz),
            (-0.42 * nx, -1.0, -0.04691 - 0.42 * nz)
        ))

    bridge(outer, inner, detail=1.0)
    face(inner, detail=0.90, smooth=False)
    return outer


def surround_drain(bl, br, tr, tl, loop):
    corners = (tr, tl, bl, br)

    for q in range(4):
        a = corners[q]
        b = corners[(q + 1) % 4]

        for j in range(3):
            i = (q * 3 + j) % 12
            face((a, loop[(i + 1) % 12], loop[i]),
                 detail=1.0, smooth=False)

        axis = loop[((q + 1) * 3) % 12]
        face((a, b, axis), detail=1.0, smooth=False)


def make_long_wall(side, bl, br, tr, tl):
    l, middle_left = moulded_panel(
        side, -0.461, -0.120, 7 if side < 0 else None
    )
    r, middle_right = moulded_panel(
        side, 0.120, 0.461, 3 if side < 0 else None
    )
    grip = make_grip(side)

    face((bl, br, r[6], r[5], r[4], l[7], l[6], l[5]),
         detail=1.0, smooth=False)
    face((tl, l[2], l[1], l[0], r[3], r[2], r[1], tr),
         detail=1.0, smooth=False)
    face((bl, l[5], l[4], l[3], l[2], tl),
         detail=1.0, smooth=False)
    face((br, tr, r[1], r[0], r[7], r[6]),
         detail=1.0, smooth=False)

    lb, rb = l[7], r[4]
    lt, rt = l[0], r[3]

    if side < 0:
        surround_roundrect(
            middle_left, middle_right, rt, lt, grip, 3
        )
        surround_drain(
            lb, rb, middle_right, middle_left, drain_recess()
        )
    else:
        surround_roundrect(lb, rb, rt, lt, grip, 3)


# ---------------------------------------------------------------------------
# Double-walled shell, bearing ledge, rope notches and broken rim
# ---------------------------------------------------------------------------

def make_body():
    if current_level == 2:
        ledge_x, ledge_y = 0.529, 0.424
        mouth_x, mouth_y = 0.511, 0.406
    else:
        ledge_x, ledge_y = 0.504, 0.399
        mouth_x, mouth_y = 0.486, 0.381

    profile = [
        (0.549, 0.444, 0.080, 0.130,  0.999, -0.047),
        (0.568, 0.463, 0.080, 0.535,  0.995, -0.100),
        (0.605, 0.500, 0.108, 0.570,  0.977, -0.215),
        (0.605, 0.500, 0.108, 0.680,  0.988,  0.148),
        (0.585, 0.480, 0.097, 0.700,  0.156,  0.988),
        (ledge_x, ledge_y, 0.083, 0.699, -0.148, 0.989),
        (mouth_x, mouth_y, 0.080, 0.681, -0.985, 0.173),
    ]

    segments = [5, 5, 5, 5, 5,
                5 if current_level == 2 else 2,
                3 if current_level == 2 else 1]

    rings = [
        ring_quadrants(
            *section, segments=segments[i], profile_index=i
        )
        for i, section in enumerate(profile)
    ]

    make_skid(rings[0])

    for q in range(4):
        bridge_open(rings[0][q], rings[1][q], detail=1.0)

    for q in (1, 3):
        nxt = (q + 1) % 4
        face((
            rings[0][q][-1], rings[0][nxt][0],
            rings[1][nxt][0], rings[1][q][-1]
        ), detail=1.0)

    make_long_wall(
        -1, rings[0][2][-1], rings[0][3][0],
        rings[1][3][0], rings[1][2][-1]
    )
    make_long_wall(
        1, rings[0][1][0], rings[0][0][-1],
        rings[1][0][-1], rings[1][1][0]
    )

    damaged = current_level == 1
    front_runs = {}

    if damaged:
        # The fracture crosses the complete width of the rim.
        # Its sloping rupture exposes the foam between the thin skins.
        damage_profiles = {
            2: (
                (-0.336, -0.309, -0.272, -0.244, -0.213),
                (0.570, 0.570, 0.570, 0.570, 0.570),
                (0.000, 0.000, 0.000, 0.000, 0.000)
            ),
            3: (
                (-0.336, -0.311, -0.272, -0.245, -0.213),
                (0.680, 0.642, 0.617, 0.636, 0.680),
                (0.000, 0.002, 0.004, 0.001, 0.000)
            ),
            4: (
                (-0.339, -0.316, -0.278, -0.241, -0.208),
                (0.700, 0.648, 0.624, 0.640, 0.700),
                (0.000, 0.001, 0.004, 0.002, 0.000)
            ),
            5: (
                (-0.331, -0.302, -0.263, -0.237, -0.215),
                (0.699, 0.659, 0.639, 0.650, 0.699),
                (0.000, -0.003, -0.004, -0.002, 0.000)
            ),
            6: (
                (-0.327, -0.305, -0.266, -0.234, -0.217),
                (0.681, 0.654, 0.633, 0.648, 0.681),
                (0.000, -0.002, -0.003, -0.001, 0.000)
            )
        }

        for i, (xs, zs, offsets) in damage_profiles.items():
            hy = profile[i][1]
            points = [rings[i][2][-1]]

            for j in range(5):
                hint = None
                if j in (0, 4) or i == 2:
                    hint = (0.0, -profile[i][4], profile[i][5])

                points.append(vertex(
                    (xs[j], -hy + offsets[j], zs[j]), hint
                ))

            points.append(rings[i][3][0])
            front_runs[i] = points

    def side_run(i, q):
        if damaged and q == 2 and i in front_runs:
            return front_runs[i]
        return [rings[i][q][-1], rings[i][(q + 1) % 4][0]]

    for i in range(1, 6):
        d = 1.0 if i < 4 or current_level == 2 else 0.40

        for q in range(4):
            bridge_open(rings[i][q], rings[i + 1][q],
                        detail=d, smooth=True)

            lower = side_run(i, q)
            upper = side_run(i + 1, q)

            if damaged and q == 2 and i >= 2:
                for j in range(len(lower) - 1):
                    broken = i >= 3 and 1 <= j <= 4
                    mat = foam_mat if broken else body_mat
                    face((lower[j], lower[j + 1],
                          upper[j + 1], upper[j]),
                         mat, 1.0, not broken)
            else:
                bridge_open(lower, upper, detail=d, smooth=True)

    inner_floor = ring_quadrants(
        0.468, 0.363, 0.070, 0.177,
        -0.76, 0.65, segments=1
    )

    for q in range(4):
        bridge_open(
            rings[6][q], inner_floor[q],
            detail=0.24 if current_level == 2 else 0.15
        )
        top = side_run(6, q)
        bottom = [inner_floor[q][-1],
                  inner_floor[(q + 1) % 4][0]]

        bridge_open(
            top, bottom,
            detail=0.25 if current_level == 2 else 0.15
        )

    face(flatten(inner_floor), detail=0.15, smooth=False)


# ---------------------------------------------------------------------------
# Round threaded drain plugs, cross grips and slack captive cords
# ---------------------------------------------------------------------------

def drain_ring(count, radius, outward, radial, axial):
    result = []

    for i in range(count):
        a = TAU * i / count
        nx, nz = cos(a), sin(a)
        px = DRAIN_X + radius * nx
        pz = DRAIN_Z + radius * nz

        result.append(vertex(
            (px, -wall_y(pz) - outward, pz),
            (nx * radial, -axial, nz * radial)
        ))

    return result


def make_plug():
    rings = [
        drain_ring(12, 0.0290, -0.021, 1.0, 0.0),
        drain_ring(12, 0.0300,  0.005, 0.97, 0.24),
        drain_ring(12, 0.0265,  0.011, 0.27, 0.96),
    ]

    face(list(reversed(rings[0])), plug_mat, 0.15, False)
    bridge(rings[0], rings[1], plug_mat, 0.91)
    bridge(rings[1], rings[2], plug_mat, 1.0)
    face(rings[2], plug_mat, 1.0, False)

    arm = 0.0205
    half = 0.0046
    outline = [
        (-half, -arm), (half, -arm), (half, -half),
        (arm, -half), (arm, half), (half, half),
        (half, arm), (-half, arm), (-half, half),
        (-arm, half), (-arm, -half), (-half, -half),
    ]

    phase = (0.19, -0.37, 0.57)[current_level]
    c, s = cos(phase), sin(phase)
    back, front = [], []

    for u, v in outline:
        px = DRAIN_X + u * c - v * s
        pz = DRAIN_Z + u * s + v * c
        back.append(vertex((px, -wall_y(pz) - 0.008, pz)))

        px = DRAIN_X + (u * c - v * s) * 0.94
        pz = DRAIN_Z + (u * s + v * c) * 0.94
        front.append(vertex((px, -wall_y(pz) - 0.023, pz)))

    face(list(reversed(back)), plug_mat, 0.15, False)
    bridge(back, front, plug_mat, 1.0, False)
    face(front, plug_mat, 1.0, False)


def make_cord():
    width = (0.064, 0.071, 0.059)[current_level]
    drop = (0.092, 0.101, 0.084)[current_level]
    bow = (0.029, 0.034, 0.025)[current_level]

    centers = []

    for j in range(13):
        t = j / 12.0
        a = PI * t
        px = 0.041 + width * (1.0 - cos(a)) * 0.5
        px += 0.004 * sin(2.0 * a)
        pz = 0.238 + 0.006 * t - drop * sin(a)
        depth = 0.004 * (1.0 - t) - 0.006 * t + bow * sin(a)
        centers.append(Vector((px, -wall_y(pz) - depth, pz)))

    rings = []
    last_a = None
    radius = 0.00315

    for i, center in enumerate(centers):
        if i == 0:
            tangent = centers[1] - center
        elif i == len(centers) - 1:
            tangent = center - centers[i - 1]
        else:
            tangent = centers[i + 1] - centers[i - 1]

        tangent.normalize()

        a = tangent.cross(Vector((0.0, 1.0, 0.0)))
        if a.length_squared < 1.0e-9:
            a = tangent.cross(Vector((1.0, 0.0, 0.0)))

        a.normalize()

        if last_a is not None and a.dot(last_a) < 0:
            a.negate()

        b = tangent.cross(a).normalized()
        last_a = a.copy()

        ring = []
        for j in range(4):
            phase = TAU * j / 4.0 + PI * 0.25
            n = a * cos(phase) + b * sin(phase)
            ring.append(vertex(center + n * radius, n))

        rings.append(ring)

    face(list(reversed(rings[0])), cord_mat, 0.15, False)
    for a, b in zip(rings[:-1], rings[1:]):
        bridge(a, b, cord_mat, 0.91)
    face(rings[-1], cord_mat, 0.15, False)


for level in range(3):
    set_level(level)
    make_body()
    make_plug()
    make_cord()


# ---------------------------------------------------------------------------
# Settled, shovelled ice bed
# ---------------------------------------------------------------------------

set_level(2)
ice_peak_local = ICE_PEAK - origin.z

NX = 9
NY = 7

ice_grid = {}
ice_positions = {}
ice_triangles = []


def ice_vertex(p):
    v = vertex(p)
    ice_positions[v] = Vector(p)
    return v


def bed_point(i, j):
    u = 2.0 * i / NX - 1.0
    v = 2.0 * j / NY - 1.0
    boundary = i in (0, NX) or j in (0, NY)

    if i not in (0, NX):
        u += rng.uniform(-0.035, 0.035)
    if j not in (0, NY):
        v += rng.uniform(-0.045, 0.045)

    px = 0.516 * u
    py = 0.411 * v

    cx, cy = 0.430, 0.325
    radius = 0.086

    dx = max(abs(px) - cx, 0.0)
    dy = max(abs(py) - cy, 0.0)
    dist = math.sqrt(dx * dx + dy * dy)

    if dist > radius:
        t = radius / dist
        px = math.copysign(cx + dx * t, px)
        py = math.copysign(cy + dy * t, py)

    if boundary:
        pz = 0.623 + rng.uniform(-0.012, 0.010)
    else:
        xx = (px - 0.040) / 0.526
        yy = (py - 0.018) / 0.416

        radial = min(
            1.0, (abs(xx) ** 3.6 + abs(yy) ** 3.6) ** (1.0 / 3.6)
        )

        pz = 0.746 - 0.114 * radial ** 2.48

        hx = (px + 0.107) / 0.208
        hy = (py + 0.080) / 0.182
        pz -= 0.096 * math.exp(-(hx * hx + hy * hy) * 1.21)

        rx = (px - 0.188) / 0.177
        ry = (py - 0.081) / 0.151
        pz += 0.026 * math.exp(-(rx * rx + ry * ry))

        sx = (px + 0.104) / 0.219
        sy = (py - 0.208) / 0.103
        pz += 0.017 * math.exp(-(sx * sx + sy * sy))

        pz += 0.0059 * sin(14.7 * px + 7.3 * py + 0.64)
        pz += 0.0050 * sin(16.2 * py - 9.3 * px)
        pz += rng.uniform(-0.009, 0.009)
        pz = min(pz, ice_peak_local - 0.012)

        if i == 6 and j == 4:
            pz = ice_peak_local

    return px, py, pz


for j in range(NY + 1):
    for i in range(NX + 1):
        ice_grid[i, j] = ice_vertex(bed_point(i, j))


def ice_triangle(a, b, c):
    face((a, b, c), ice_mats[0], 1.0, True)
    pa, pb, pc = ice_positions[a], ice_positions[b], ice_positions[c]
    n = (pb - pa).cross(pc - pa)

    if n.z < 0.0:
        n.negate()

    if n.length_squared > 1.0e-12:
        n.normalize()
        ice_triangles.append((pa, pb, pc, n))


for j in range(NY):
    for i in range(NX):
        a = ice_grid[i, j]
        b = ice_grid[i + 1, j]
        c = ice_grid[i + 1, j + 1]
        d = ice_grid[i, j + 1]

        ac = (ice_positions[a] - ice_positions[c]).length_squared
        bd = (ice_positions[b] - ice_positions[d]).length_squared

        if ac * rng.uniform(0.83, 1.17) < bd:
            ice_triangle(a, b, c)
            ice_triangle(a, c, d)
        else:
            ice_triangle(a, b, d)
            ice_triangle(b, c, d)


perimeter = []
perimeter.extend(ice_grid[i, 0] for i in range(NX))
perimeter.extend(ice_grid[NX, j] for j in range(NY))
perimeter.extend(ice_grid[i, NY] for i in range(NX, 0, -1))
perimeter.extend(ice_grid[0, j] for j in range(NY, 0, -1))

bed_bottom = ice_vertex((0.0, 0.0, 0.325))

for i in range(len(perimeter)):
    j = (i + 1) % len(perimeter)
    face((perimeter[j], perimeter[i], bed_bottom),
         ice_mats[0], 0.15, False)


# ---------------------------------------------------------------------------
# Thin, closed individual shards. A buried tapered root holds the flake
# into the bed. The broad, uneven free edge catches the wet highlight.
# ---------------------------------------------------------------------------

def triangle_count_now():
    return sum(len(f.verts) - 2 for f in bm.faces)


def bed_sample(x, y):
    for a, b, c, n in ice_triangles:
        abx, aby = b.x - a.x, b.y - a.y
        acx, acy = c.x - a.x, c.y - a.y
        px, py = x - a.x, y - a.y
        det = abx * acy - aby * acx

        if abs(det) < 1.0e-12:
            continue

        u = (px * acy - py * acx) / det
        v = (abx * py - aby * px) / det

        if u >= -1.0e-6 and v >= -1.0e-6 and u + v <= 1.000001:
            return (
                Vector((x, y, a.z + u * (b.z - a.z) +
                        v * (c.z - a.z))),
                n
            )

    return None


SHARD_COUNT = 150
RIM_SHARDS = 15
remaining = TRI_LIMIT - triangle_count_now()

if remaining < SHARD_COUNT * 6:
    raise RuntimeError("Insufficient triangle allowance for loose ice")

prism_count = min(SHARD_COUNT, (remaining - SHARD_COUNT * 6) // 2)

shard_positions = []

for spacing in (0.043, 0.032, 0.023, 0.014):
    attempts = 0

    while (len(shard_positions) < SHARD_COUNT - RIM_SHARDS
           and attempts < 3500):
        attempts += 1
        px = rng.uniform(-0.465, 0.465)

        if rng.random() < 0.64:
            py = rng.uniform(-0.365, -0.020)
        else:
            py = rng.uniform(-0.020, 0.353)

        if abs(px) > 0.420 and abs(py) > 0.312:
            continue

        sample = bed_sample(px, py)
        if sample is None:
            continue

        p, n = sample
        if p.z > ice_peak_local - 0.012:
            continue

        if any(
            (p.x - other.x) ** 2 + (p.y - other.y) ** 2 < spacing ** 2
            for other, unused_n, unused_rim in shard_positions
        ):
            continue

        shard_positions.append((p, n, False))

    if len(shard_positions) >= SHARD_COUNT - RIM_SHARDS:
        break

if len(shard_positions) != SHARD_COUNT - RIM_SHARDS:
    raise RuntimeError("Could not distribute the loose ice")

# Small spills on the flat strip of the upper rolled rim.
rim_positions = (
    (-0.438, -0.450), (-0.394, -0.457),
    (-0.353, -0.442), (-0.313, -0.451),
    (-0.285, -0.440), (-0.221, -0.460),
    (-0.149, -0.445), ( 0.068, -0.451),
    ( 0.111, -0.440), ( 0.292, -0.448),
    ( 0.335, -0.456), ( 0.555, -0.228),
    ( 0.549, -0.187), (-0.551,  0.169),
    (-0.102,  0.449),
)

for x, y in rim_positions:
    if abs(x) > 0.51:
        t = (abs(x) - 0.529) / (0.585 - 0.529)
    else:
        t = (abs(y) - 0.424) / (0.480 - 0.424)

    z = 0.699 + max(0.0, min(1.0, t)) * 0.001

    shard_positions.append((
        Vector((x, y, z)), Vector((0.0, 0.0, 1.0)), True
    ))

rng.shuffle(shard_positions)


def make_shard(p, bed_n, on_rim, index, prism):
    angle = rng.uniform(0.0, TAU)

    if on_rim:
        length = rng.uniform(0.013, 0.032)
        width = length * rng.uniform(0.34, 0.71)
        tilt = rng.uniform(0.075, 0.42)
    else:
        length = rng.uniform(0.013, 0.050)
        width = length * rng.uniform(0.31, 0.78)

        t = rng.random()
        if t < 0.54:
            tilt = rng.uniform(0.095, 0.39)
        elif t < 0.87:
            tilt = rng.uniform(0.39, 0.84)
        else:
            tilt = rng.uniform(0.84, 1.27)

    n = bed_n.normalized()
    heading = Vector((cos(angle), sin(angle), 0.0))
    tangent = heading - n * heading.dot(n)

    if tangent.length_squared < 0.0001:
        tangent = Vector((1.0, 0.0, 0.0))

    tangent.normalize()
    across = n.cross(tangent).normalized()
    forward = (tangent * cos(tilt) + n * sin(tilt)).normalized()
    sheet_n = forward.cross(across).normalized()

    if sheet_n.z < 0:
        sheet_n.negate()

    thickness = rng.uniform(0.0011, 0.00265)
    root_depth = rng.uniform(0.0009, 0.0028) if on_rim else \
        rng.uniform(0.0017, 0.0048)

    root = p - n * root_depth
    free = root + forward * length
    lateral = rng.uniform(-0.14, 0.14) * width

    left = (
        free - across * width * rng.uniform(0.39, 0.64) +
        across * lateral -
        forward * length * rng.uniform(0.00, 0.20)
    )
    right = (
        free + across * width * rng.uniform(0.39, 0.64) +
        across * lateral -
        forward * length * rng.uniform(0.00, 0.29)
    )

    # Raise shallow flakes just enough to show their broken free edge.
    if not on_rim:
        for corner in (left, right):
            sample = bed_sample(corner.x, corner.y)
            if sample is not None:
                corner.z = max(corner.z, sample[0].z + thickness * 0.69)
    else:
        left.z = max(left.z, p.z + thickness * 0.65)
        right.z = max(right.z, p.z + thickness * 0.70)

    left.z += rng.uniform(-0.0006, 0.0013)
    right.z += rng.uniform(-0.0005, 0.0011)

    left.z = min(left.z, ice_peak_local - thickness - 0.0005)
    right.z = min(right.z, ice_peak_local - thickness - 0.0005)

    # Recalculate the local surface normal after settling on the mound.
    sheet_n = (left - root).cross(right - root)
    if sheet_n.length_squared < 1.0e-14:
        sheet_n = n.copy()
    else:
        sheet_n.normalize()

    if sheet_n.z < 0.0:
        sheet_n.negate()

    dl = sheet_n * thickness * rng.uniform(0.42, 0.58)
    dr = sheet_n * thickness * rng.uniform(0.42, 0.58)

    mat = rng.choice((
        ice_mats[1], ice_mats[1],
        ice_mats[2], ice_mats[2], ice_mats[2],
        ice_mats[0]
    ))

    lt = vertex(left + dl)
    lb = vertex(left - dl)
    rt = vertex(right + dr)
    rb = vertex(right - dr)

    if prism:
        droot = sheet_n * thickness * 0.37
        at = vertex(root + droot)
        ab = vertex(root - droot)

        face((at, lt, rt), mat, 1.0, False)
        face((ab, rb, lb), mat, 0.35, False)
        face((at, ab, lb, lt), mat, 0.86, False)
        face((lt, lb, rb, rt), mat, 1.0, False)
        face((rt, rb, ab, at), mat, 0.86, False)

    else:
        # A tapered wedge has a common buried point and a genuinely
        # thick, broad cut edge at the visible end.
        a = vertex(root)
        face((a, lt, rt), mat, 1.0, False)
        face((a, rb, lb), mat, 0.35, False)
        face((a, lb, lt), mat, 0.88, False)
        face((lt, lb, rb, rt), mat, 1.0, False)
        face((a, rt, rb), mat, 0.88, False)


for i, (p, n, on_rim) in enumerate(shard_positions):
    make_shard(p, n, on_rim, i, i < prism_count)


# ---------------------------------------------------------------------------
# Closed-solid validation, outward winding and custom moulded normals
# ---------------------------------------------------------------------------

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bm.verts.index_update()
bm.edges.index_update()
bm.faces.index_update()
bm.normal_update()

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        raise RuntimeError(
            "Non-manifold ToteStack edge at " +
            str(tuple(round(value, 6) for value in edge.verts[0].co))
        )

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

unvisited = set(bm.faces)

while unvisited:
    start = unvisited.pop()
    component = [start]
    stack = [start]

    while stack:
        f = stack.pop()

        for edge in f.edges:
            for other in edge.link_faces:
                if other in unvisited:
                    unvisited.remove(other)
                    component.append(other)
                    stack.append(other)

    reference = component[0].verts[0].co.copy()
    volume6 = 0.0

    for f in component:
        points = [v.co - reference for v in f.verts]
        a = points[0]

        for j in range(1, len(points) - 1):
            volume6 += a.dot(points[j].cross(points[j + 1]))

    if abs(volume6) < 1.0e-14:
        raise RuntimeError("A closed component has zero volume")

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

for edge in bm.edges:
    f0, f1 = edge.link_faces
    edge.smooth = (
        f0.smooth and f1.smooth and
        edge.calc_face_angle(PI) < math.radians(69.0)
    )

bm.verts.index_update()
bm.faces.index_update()

hint_by_index = {
    v.index: tuple(n)
    for v, n in normal_hints.items() if v.is_valid
}

triangle_count = triangle_count_now()

if triangle_count > TRI_LIMIT:
    raise RuntimeError(
        "ToteStack exceeds the triangle limit by " +
        str(triangle_count - TRI_LIMIT)
    )

mesh = bpy.data.meshes.new("ToteStack")

for material in materials:
    mesh.materials.append(material)

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)

split_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

for polygon in mesh.polygons:
    if not polygon.use_smooth:
        continue

    for loop_index in polygon.loop_indices:
        vertex_index = mesh.loops[loop_index].vertex_index
        hint = hint_by_index.get(vertex_index)

        if hint is not None:
            n = Vector(hint)
            if n.dot(polygon.normal) > 0.012:
                split_normals[loop_index] = hint

mesh.normals_split_custom_set(split_normals)
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > TRI_LIMIT:
    raise RuntimeError("Final tessellation exceeds 5000 triangles")

detail = mesh.attributes.get("detail")

if detail is None or detail.domain != 'FACE' or detail.data_type != 'FLOAT':
    raise RuntimeError("Missing FACE-domain detail attribute")

lowest = min(v.co.z for v in mesh.vertices)
highest = max(v.co.z for v in mesh.vertices)

if abs(lowest - DOCK) > 0.00001:
    raise RuntimeError("Incorrect dock contact elevation")

if abs(highest - ICE_PEAK) > 0.00001:
    raise RuntimeError("Incorrect ice peak elevation")

if abs(DOCK + PITCH * 3.0 - TOP_RIM) > 0.00001:
    raise RuntimeError("Incorrect upper rim elevation")

obj = bpy.data.objects.new("ToteStack", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-1.62, -6.52, 1.2), (1.62, -0.92, 2.7), 1), ((-6.62, -0.52, 1.2), (-1.02, 0.52, 2.7), 1), ((-1.62, 0.92, 1.2), (1.62, 6.52, 2.7), 1), ((1.02, -0.52, 1.2), (6.62, 0.52, 2.7), 1), ((-2.62, -2.52, 6.5), (2.62, 2.52, 8), 0.7)]
