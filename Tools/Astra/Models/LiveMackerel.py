import bpy
import bmesh
import mathutils
import math
import random

# LiveMackerel
# Construction coordinates are millimetres, converted to metres when built.
# FishRest carries undeformed pigment coordinates across all three meshes.
# BakeDensity provides relative density guidance for the downstream UV baker.

random.seed(184037)
rng = random.Random(184037)

V = mathutils.Vector
pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
atan2 = math.atan2

N = 32
J1 = 239.0
J2 = 340.0
DOME_STEPS = 24

SKIN = 0
EYE = 1
NARIS = 2
DORSAL = 3
VENTRAL = 4
CAUDAL = 5
SPINE = 6
PLATE = 7
TONGUE = 8
KEEL = 9
PECTORAL = 10


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def gauss(x, centre, width):
    return exp(-((x - centre) / width) ** 2)


class Profile:
    def __init__(self, points, horizontal=()):
        self.x = [p[0] for p in points]
        self.y = [p[1] for p in points]
        d = [
            (self.y[i + 1] - self.y[i]) /
            (self.x[i + 1] - self.x[i])
            for i in range(len(points) - 1)
        ]
        self.m = [d[0]]
        for i in range(1, len(points) - 1):
            if d[i - 1] * d[i] <= 0.0:
                self.m.append(0.0)
            else:
                h0 = self.x[i] - self.x[i - 1]
                h1 = self.x[i + 1] - self.x[i]
                a = 2.0 * h1 + h0
                b = h1 + 2.0 * h0
                self.m.append((a + b) / (a / d[i - 1] + b / d[i]))
        self.m.append(d[-1])
        for i, x in enumerate(self.x):
            if x in horizontal:
                self.m[i] = 0.0

    def __call__(self, x):
        if x <= self.x[0]:
            return self.y[0]
        if x >= self.x[-1]:
            return self.y[-1]
        i = 0
        while x > self.x[i + 1]:
            i += 1
        h = self.x[i + 1] - self.x[i]
        t = (x - self.x[i]) / h
        t2 = t * t
        t3 = t2 * t
        return (
            (2.0 * t3 - 3.0 * t2 + 1.0) * self.y[i]
            + (t3 - 2.0 * t2 + t) * h * self.m[i]
            + (-2.0 * t3 + 3.0 * t2) * self.y[i + 1]
            + (t3 - t2) * h * self.m[i + 1]
        )


W = Profile([
    (0, 0.05), (1, 3.05), (3, 5.45), (6, 7.20),
    (10, 8.36), (15, 10.24), (21, 12.12),
    (27, 13.75), (33, 15.15), (37, 16.03),
    (40, 16.75), (47, 18.55), (55, 20.65),
    (65, 23.30), (76, 25.90), (88, 28.35),
    (102, 30.60), (120, 31.95), (137, 32.25),
    (154, 32.00), (171, 31.05), (190, 29.05),
    (207, 26.85), (222, 24.65), (232, 23.40),
    (239, 23.00), (244, 22.85), (252, 22.03),
    (265, 19.95), (280, 16.95), (295, 13.40),
    (307, 10.35), (318, 7.65), (328, 5.65),
    (335, 4.75), (340, 4.55), (346, 4.10),
    (354, 2.15), (364, 0.80), (410, 0.05)
], horizontal=(137, 239, 340))

H = Profile([(y, h * (1.0 - 0.055 * smooth(y / 90.0) * (1.0 - smooth((y - 195.0) / 40.0)))) for y, h in [
    (0, 0.05), (1, 2.35), (3, 4.40), (6, 6.30),
    (10, 8.10), (15, 10.10), (21, 12.53),
    (27, 15.24), (33, 18.01), (37, 19.55),
    (40, 20.70), (47, 23.55), (55, 26.48),
    (65, 30.10), (76, 33.60), (88, 37.00),
    (102, 40.00), (119, 42.20), (136, 43.10),
    (151, 42.95), (170, 41.70), (190, 39.20),
    (207, 36.20), (222, 33.05), (232, 31.05),
    (239, 30.50), (244, 30.35), (252, 29.05),
    (265, 26.10), (280, 22.00), (295, 17.50),
    (307, 13.55), (318, 10.20), (328, 8.20),
    (335, 7.42), (340, 7.20), (346, 8.20),
    (354, 11.00), (364, 15.00), (410, 46.00)
]], horizontal=(136, 239, 340))


def oval_bias(y):
    return (
        -0.044 * smooth((y - 40.0) / 38.0)
        * (1.0 - smooth((y - 185.0) / 47.0))
    )


def side_x(y, z):
    t = clamp(z / max(H(y), 0.001), -0.99999, 0.99999)
    return W(y) * sqrt(max(0.0, 1.0 - t * t)) * (
        1.0 + oval_bias(y) * t
    )


def section_point(y, a):
    t = cos(a)
    return (
        W(y) * sin(a) * (1.0 + oval_bias(y) * t),
        y,
        H(y) * t
    )


# ---------------------------------------------------------------------------
# Single opaque Principled surface.
# ---------------------------------------------------------------------------

mat = bpy.data.materials.new("LiveMackerel_WetSkin")
mat.use_nodes = True
mat.diffuse_color = (0.29, 0.48, 0.49, 1.0)

nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()
columns = {}


def node(kind, label="", col=0):
    n = nodes.new(kind)
    if label:
        n.name = label
        n.label = label
    row = columns.get(col, 0)
    columns[col] = row + 1
    n.location = (col * 245, -row * 205)
    n.width = 190
    return n


def wire(value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def mathnode(op, a, b=None, c=None, col=3):
    n = node("ShaderNodeMath", "", col)
    n.operation = op
    wire(a, n.inputs[0])
    if b is not None:
        wire(b, n.inputs[1])
    if c is not None:
        wire(c, n.inputs[2])
    return n.outputs[0]


def add(a, b):
    return mathnode('ADD', a, b)


def sub(a, b):
    return mathnode('SUBTRACT', a, b)


def mul(a, b):
    return mathnode('MULTIPLY', a, b, col=4)


def div(a, b):
    return mathnode('DIVIDE', a, b)


def ab(a):
    return mathnode('ABSOLUTE', a)


def minimum(a, b):
    return mathnode('MINIMUM', a, b, col=6)


def maximum(a, b):
    return mathnode('MAXIMUM', a, b, col=6)


def power(a, b):
    return mathnode('POWER', a, b, col=6)


def sine(a):
    return mathnode('SINE', a, col=5)


def cosine(a):
    return mathnode('COSINE', a, col=5)


def fract(a):
    return mathnode('FRACT', a, col=5)


def floor_value(a):
    return mathnode('FLOOR', a, col=5)


def sat(a):
    return minimum(1.0, maximum(0.0, a))


def inv(a):
    return sub(1.0, a)


def sum_values(*args):
    result = args[0]
    for a in args[1:]:
        result = add(result, a)
    return result


def product(*args):
    result = args[0]
    for a in args[1:]:
        result = mul(result, a)
    return result


def ramp(a, lo, hi):
    n = node("ShaderNodeMapRange", "", 7)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    wire(a, n.inputs[0])
    wire(lo, n.inputs[1])
    wire(hi, n.inputs[2])
    n.inputs[3].default_value = 0.0
    n.inputs[4].default_value = 1.0
    return n.outputs[0]


def mask_code(code, value):
    return mathnode('COMPARE', code, float(value), 0.15, col=8)


def mixf(a, b, t):
    return add(a, mul(sub(b, a), t))


def color(c):
    if isinstance(c, tuple) and len(c) == 3:
        return (c[0], c[1], c[2], 1.0)
    return c


def mixc(a, b, t, label=""):
    n = node("ShaderNodeMixRGB", label, 11)
    n.blend_type = 'MIX'
    n.use_clamp = False
    wire(t, n.inputs[0])
    wire(color(a), n.inputs[1])
    wire(color(b), n.inputs[2])
    return n.outputs[0]


def color_scale(a, f):
    n = node("ShaderNodeVectorMath", "", 12)
    n.operation = 'SCALE'
    wire(a, n.inputs[0])
    wire(f, n.inputs['Scale'])
    return n.outputs[0]


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ", "", 1)
    wire(x, n.inputs[0])
    wire(y, n.inputs[1])
    wire(z, n.inputs[2])
    return n.outputs[0]


def separate(v):
    n = node("ShaderNodeSeparateXYZ", "", 1)
    wire(v, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


def vmul(a, b):
    n = node("ShaderNodeVectorMath", "", 2)
    n.operation = 'MULTIPLY'
    wire(a, n.inputs[0])
    wire(b, n.inputs[1])
    return n.outputs[0]


def vadd(a, b):
    n = node("ShaderNodeVectorMath", "", 2)
    n.operation = 'ADD'
    wire(a, n.inputs[0])
    wire(b, n.inputs[1])
    return n.outputs[0]


def attr(name):
    n = node("ShaderNodeAttribute", name, 0)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n


def noise(v, scale=1.0, detail=3.0, rough=0.56,
          distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label, 5)
    n.noise_dimensions = '3D'
    wire(v, n.inputs['Vector'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    n.inputs['Distortion'].default_value = distortion
    return n.outputs['Fac']


def radial_distance(a, b):
    return mathnode('SQRT', add(mul(a, a), mul(b, b)))


def table_rgb(factor, records, label):
    n = node("ShaderNodeValToRGB", label, 8)
    cr = n.color_ramp
    cr.interpolation = 'LINEAR'
    count = len(records)
    first = cr.elements[0]
    last = cr.elements[1]
    first.position = 0.0
    last.position = 1.0
    first.color = (*records[0], 1.0)
    last.color = (*records[-1], 1.0)
    for i in range(1, count - 1):
        e = cr.elements.new(i / (count - 1))
        e.color = (*records[i], 1.0)
    wire(factor, n.inputs['Fac'])
    return separate(n.outputs['Color'])


rest = attr("FishRest").outputs['Vector']
anatomy = attr("Anatomy").outputs['Vector']
X, Y, Z = separate(rest)
tissue, A, B = separate(anatomy)
lat = attr("Latitude").outputs['Fac']

eye_mask = mask_code(tissue, EYE)
naris_mask = mask_code(tissue, NARIS)
dorsal_mask = mask_code(tissue, DORSAL)
ventral_mask = mask_code(tissue, VENTRAL)
caudal_mask = mask_code(tissue, CAUDAL)
spine_mask = mask_code(tissue, SPINE)
plate_mask = mask_code(tissue, PLATE)
tongue_mask = mask_code(tissue, TONGUE)
keel_mask = mask_code(tissue, KEEL)
pectoral_mask = mask_code(tissue, PECTORAL)
skin_mask = mask_code(tissue, SKIN)

fin_mask = sat(sum_values(
    dorsal_mask, ventral_mask, caudal_mask, spine_mask, pectoral_mask
))

broad = noise(
    vmul(rest, (0.030, 0.019, 0.033)),
    1.0, 2.7, 0.51, 0.29, "Broad iridescent fields"
)
sheen_field = noise(
    vadd(vmul(rest, (0.057, 0.015, 0.061)), (6.2, -3.1, 9.3)),
    1.0, 2.7, 0.54, 0.33, "Pearl colour variation"
)
medium = noise(
    vmul(rest, (0.105, 0.077, 0.119)),
    1.0, 3.0, 0.55, 0.23, "Natural pigment"
)
fine = noise(
    vmul(rest, (0.50, 0.43, 0.57)),
    1.0, 2.4, 0.53, 0.10, "Fine skin variation"
)
wet_field = noise(
    vadd(vmul(rest, (0.085, 0.050, 0.104)), (13.0, 5.4, 0.2)),
    1.0, 3.7, 0.60, 0.52, "Broken water film"
)

# Pearl white, silver, gold, rose and green reflections.
irid = mixc(
    (0.363, 0.528, 0.596),
    (0.728, 0.671, 0.526),
    ramp(broad, 0.32, 0.68),
    "Silver to pale gold"
)
irid = mixc(
    irid, (0.800, 0.470, 0.520),
    mul(0.62, ramp(sheen_field, 0.48, 0.69)),
    "Rose reflection"
)
irid = mixc(
    irid, (0.263, 0.639, 0.504),
    mul(0.43, inv(ramp(sheen_field, 0.27, 0.47))),
    "Green reflection"
)
belly = mixc(
    (0.661, 0.755, 0.750),
    (0.900, 0.925, 0.871),
    ramp(broad, 0.28, 0.72)
)
silver = mixc(
    belly, irid,
    ramp(add(lat, mul(sub(medium, 0.5), 0.072)), -0.73, -0.12)
)
pearl_band = product(
    inv(ramp(ab(add(lat, 0.17)), 0.015, 0.30)),
    ramp(Y, 62.0, 101.0),
    inv(ramp(Y, 306.0, 342.0))
)
silver = mixc(
    silver, (0.790, 0.829, 0.798),
    mul(pearl_band, 0.22)
)

back_base = mixc(
    (0.008, 0.064, 0.104),
    (0.026, 0.150, 0.112),
    ramp(broad, 0.28, 0.70),
    "Atlantic blue green"
)
back_base = mixc(
    back_base, (0.0060, 0.036, 0.074),
    mul(0.88, ramp(lat, 0.44, 0.94)),
    "Deep blue spine"
)
back_base = mixc(back_base, (0.110, 0.170, 0.062), mul(0.34, ramp(sheen_field, 0.50, 0.70)), "Olive and bronze gleam")
back_base = mixc(back_base, (0.020, 0.150, 0.240), mul(0.50, inv(ramp(sheen_field, 0.30, 0.46))), "Blue gleam")
streak = noise(vadd(vmul(rest, (0.30, 0.016, 0.42)), (2.0, 7.0, 4.0)), 1.0, 3.5, 0.60, 0.25, "Streaks along the body")
streak2 = noise(vadd(vmul(rest, (0.36, 0.020, 0.50)), (9.0, 1.0, 6.0)), 1.0, 3.5, 0.60, 0.25, "Second streaks")
polished = mixc((0.500, 0.540, 0.560), (0.830, 0.850, 0.845), ramp(streak, 0.30, 0.62), "Polished silver")
polished = mixc(polished, (0.640, 0.400, 0.440), mul(0.46, ramp(streak2, 0.57, 0.66)), "Pink streaks")
polished = mixc(polished, (0.600, 0.520, 0.300), mul(0.44, inv(ramp(streak2, 0.35, 0.43))), "Gold streaks")
polished = mixc(polished, (0.260, 0.500, 0.420), mul(0.44, product(ramp(streak, 0.54, 0.62), inv(ramp(streak2, 0.45, 0.55)))), "Green streaks")
low_belly = inv(ramp(add(lat, mul(sub(medium, 0.5), 0.10)), -0.97, -0.70))
silver = mixc(polished, (0.700, 0.735, 0.730), low_belly, "White lowest belly")
back_height = sum_values(
    lat, mul(sub(medium, 0.5), 0.105),
    mul(sub(broad, 0.5), 0.16)
)
back_blend = ramp(back_height, 0.025, 0.60)
skin_color = mixc(silver, back_base, back_blend, "Iridescent flank")

scale_tone = node("ShaderNodeTexVoronoi", "Scale by scale", 6)
scale_tone.feature = 'F1'
wire(vadd(vmul(rest, (1.02, 0.80, 1.18)), vmul(combine(medium, broad, fine), (0.30, 0.34, 0.22))), scale_tone.inputs['Vector'])
scale_tone.inputs['Scale'].default_value = 1.0
scale_value, scale_value2, _ = separate(scale_tone.outputs['Color'])
on_scales = product(ramp(Y, 74.0, 98.0), inv(ramp(Y, 322.0, 345.0)))
flank_cloud = noise(vadd(vmul(rest, (0.055, 0.050, 0.120)), (3.3, 8.8, 1.9)), 1.0, 4.2, 0.62, 0.45, "Uneven silver")
silver_shade = mixf(0.94, 1.04, ramp(flank_cloud, 0.30, 0.66))
skin_color = color_scale(skin_color, mixf(silver_shade, 1.0, back_blend))
myomere = sine(sum_values(mul(Y, 0.92), mul(ab(add(lat, 0.05)), -9.0), mul(medium, 3.0)))
skin_color = color_scale(skin_color, add(1.0, product(myomere, 0.045, on_scales)))
skin_color = color_scale(skin_color, add(1.0, product(sub(scale_value, 0.5), mixf(0.20, 0.46, back_blend), on_scales)))
flecks = product(ramp(scale_value2, 0.80, 0.93), on_scales, ramp(flank_cloud, 0.40, 0.62), inv(ramp(ab(sub(lat, 0.10)), 0.22, 0.48)))
skin_color = mixc(skin_color, (0.720, 0.800, 0.640), mul(flecks, 0.55), "Bright single scales")
dusk = product(ramp(noise(vmul(rest, (0.19, 0.13, 0.22)), 1.0, 3.2, 0.62, 0.6, "Dusky specks"), 0.57, 0.68), on_scales, inv(ramp(ab(add(lat, 0.06)), 0.05, 0.24)))
skin_color = mixc(skin_color, (0.060, 0.120, 0.125), mul(dusk, 0.30), "Dusky specks under the bars")

# Twenty-six individually specified dark bars.
# Each record controls the half-width, lower termination and branching.
# A second table controls bend, interruption and local curvature.
bar_records = [
    (0.57, 0.61, 0.00),
    (0.91, 0.14, 0.93),
    (0.42, 0.82, 0.00),
    (0.76, 0.33, 0.00),
    (0.50, 0.19, 0.68),
    (0.95, 0.74, 0.15),
    (0.71, 0.06, 0.00),
    (0.36, 0.48, 0.00),
    (0.82, 0.26, 1.00),
    (0.60, 0.92, 0.00),
    (0.89, 0.41, 0.20),
    (0.53, 0.12, 0.80),
    (0.77, 0.56, 0.00),
    (0.43, 0.29, 0.00),
    (0.98, 0.68, 0.98),
    (0.67, 0.05, 0.00),
    (0.40, 0.79, 0.00),
    (0.86, 0.36, 0.76),
    (0.61, 0.21, 0.00),
    (0.72, 0.88, 0.00),
    (0.97, 0.45, 0.92),
    (0.37, 0.23, 0.00),
    (0.73, 0.65, 0.00),
    (0.84, 0.09, 0.72),
    (0.49, 0.57, 0.00),
    (0.65, 0.38, 0.00)
]

bend_records = [
    (0.71, 0.00, 0.23),
    (0.28, 0.00, 0.89),
    (0.83, 0.81, 0.51),
    (0.63, 0.00, 0.12),
    (0.14, 0.00, 0.73),
    (0.48, 0.00, 0.31),
    (0.90, 0.00, 0.60),
    (0.38, 0.92, 0.97),
    (0.22, 0.00, 0.19),
    (0.78, 0.00, 0.41),
    (0.42, 0.00, 0.77),
    (0.09, 0.00, 0.33),
    (0.67, 0.76, 0.84),
    (0.91, 0.00, 0.08),
    (0.37, 0.00, 0.48),
    (0.18, 0.00, 0.69),
    (0.72, 0.93, 0.28),
    (0.52, 0.00, 0.94),
    (0.85, 0.00, 0.51),
    (0.24, 0.00, 0.18),
    (0.62, 0.00, 0.70),
    (0.39, 0.81, 0.38),
    (0.75, 0.00, 0.87),
    (0.19, 0.00, 0.46),
    (0.57, 0.00, 0.13),
    (0.81, 0.00, 0.64)
]

bar_y = sub(Y, 80.0)
phase_base = sum_values(
    mul(bar_y, 0.0852),
    mul(mul(bar_y, bar_y), 0.000076),
    mul(sine(add(mul(Y, 0.103), 0.27)), 0.119),
    mul(sine(add(mul(Y, 0.211), 1.70)), 0.047)
)

arc = mul(
    mathnode('ARCTAN2', mul(ab(X), 1.31), Z),
    2.0 / pi
)
arc = sat(arc)

meander = noise(
    vadd(vmul(rest, (0.035, 0.045, 0.057)), (2.4, 1.7, 8.1)),
    1.0, 2.1, 0.48, 0.32, "Long bar currents"
)
bar_detail = noise(
    vadd(vmul(rest, (0.127, 0.095, 0.131)), (7.1, 4.9, 3.6)),
    1.0, 2.1, 0.52, 0.16, "Pigment edge detail"
)
branch_field = noise(
    vadd(vmul(rest, (0.062, 0.064, 0.054)), (13.4, -6.8, 3.1)),
    1.0, 2.1, 0.53, 0.25, "Bar branching"
)

pre_phase = sum_values(
    phase_base,
    mul(sub(meander, 0.5), 1.75),
    product(
        sine(sum_values(mul(arc, 8.2), mul(Y, 0.203), 0.7)),
        0.250, arc
    ),
    mul(arc, -0.135),
    mul(X, 0.0017)
)

pre_index = sat(div(sub(pre_phase, 0.5), 25.0))
bend, interruption, curl = table_rgb(
    pre_index, bend_records, "Individual bar curvature"
)

phase = sum_values(
    pre_phase,
    product(sub(bend, 0.5), 0.64, arc),
    product(
        sub(curl, 0.5), 0.36,
        sine(add(mul(arc, 6.7), mul(Y, 0.044)))
    ),
    mul(sub(bar_detail, 0.5), 0.46),
    mul(sub(medium, 0.5), 0.30)
)

bar_index = sat(div(floor_value(phase), 25.0))
width_record, end_record, fork_record = table_rgb(
    bar_index, bar_records, "Twenty-six distinct bars"
)
_, break_record, break_position = table_rgb(
    bar_index, bend_records, "Individual bar interruptions"
)

bar_distance = ab(sub(fract(phase), 0.5))
bar_floor = sum_values(
    -0.022,
    mul(end_record, 0.302),
    mul(sub(branch_field, 0.5), 0.24),
    mul(sub(bar_detail, 0.5), 0.112),
    mul(X, 0.00052)
)

bar_extent = ramp(sub(lat, bar_floor), -0.05, 0.24)
bar_width = sum_values(
    0.070,
    mul(width_record, 0.175),
    mul(sub(branch_field, 0.5), 0.190),
    mul(sub(medium, 0.5), 0.056),
    mul(ramp(lat, 0.53, 0.90), 0.025)
)
bar_width = mul(bar_width, add(0.28, mul(0.72, bar_extent)))
principal = inv(
    ramp(sub(bar_distance, bar_width), -0.055, 0.050)
)

# Unequal partial interruptions leave soft-ended, broken pigment.
break_centre = add(0.26, mul(break_position, 0.43))
break_band = inv(ramp(
    ab(sub(add(lat, mul(sub(bar_detail, 0.5), 0.13)), break_centre)),
    0.026, 0.104
))
break_mask = product(
    ramp(break_record, 0.55, 0.89), break_band,
    ramp(arc, 0.28, 0.60)
)
principal = mul(principal, inv(mul(break_mask, 0.97)))

# A second displaced phase forms continuous forked and joined branches.
split_amount = product(
    ramp(arc, 0.22, 0.83),
    add(0.285, mul(branch_field, 0.225))
)
branch_phase = sub(phase, split_amount)
branch_index = sat(div(floor_value(branch_phase), 25.0))
branch_width, branch_end, branch_enabled = table_rgb(
    branch_index, bar_records, "Selected branching bars"
)
branch_distance = ab(sub(fract(branch_phase), 0.5))
branch_size = sum_values(
    0.046, mul(branch_width, 0.081),
    mul(sub(bar_detail, 0.5), 0.053)
)
branch_limit = sum_values(
    0.045, mul(branch_end, 0.275),
    mul(sub(branch_field, 0.5), 0.25)
)
branches = product(
    inv(ramp(sub(branch_distance, branch_size), -0.017, 0.032)),
    ramp(branch_enabled, 0.44, 0.85),
    ramp(arc, 0.17, 0.50),
    ramp(sub(lat, branch_limit), -0.01, 0.12)
)

bar_gate = product(
    ramp(Y, 78.5, 87.5),
    inv(ramp(Y, 323.0, 337.0)),
    ramp(phase, -0.04, 0.16),
    inv(ramp(phase, 25.82, 26.12))
)
bars = product(
    maximum(mul(principal, bar_extent), branches),
    bar_gate
)
bar_ink = mixc(
    (0.0040, 0.0100, 0.0130),
    (0.0100, 0.0330, 0.0340),
    ramp(medium, 0.27, 0.72)
)
skin_color = mixc(
    skin_color, bar_ink, product(bars, mixf(0.84, 0.98, ramp(medium, 0.30, 0.60)), add(0.86, mul(0.14, scale_value))), "Wild Atlantic markings"
)

# Quiet blue-green head with fine, low-contrast marbling.
head_region = inv(ramp(Y, 68.0, 84.5))
marble = noise(
    vadd(vmul(rest, (0.135, 0.088, 0.175)), (6.1, 9.9, -3.8)),
    1.0, 2.8, 0.55, 0.89, "Fine head marbling"
)
head_top = mixc(
    (0.006, 0.038, 0.050),
    (0.034, 0.140, 0.110),
    ramp(marble, 0.34, 0.64)
)
head_top = mixc(
    head_top, (0.004, 0.037, 0.058),
    mul(0.48, ramp(lat, 0.55, 1.0))
)
head_bottom = mixc(
    (0.500, 0.580, 0.560),
    (0.780, 0.820, 0.780),
    ramp(sheen_field, 0.30, 0.72)
)
head_color = mixc(
    head_bottom, head_top,
    ramp(add(lat, mul(sub(marble, 0.5), 0.092)), 0.014, 0.56)
)
head_color = mixc(
    head_color, irid,
    product(0.28, inv(ramp(ab(lat), 0.03, 0.46)))
)
cheek_cloud = noise(vadd(vmul(rest, (0.075, 0.085, 0.110)), (4.0, 1.0, 7.0)), 1.0, 4.5, 0.64, 0.70, "Cheek reflections")
head_low = inv(ramp(lat, 0.02, 0.42))
head_grain = noise(vmul(rest, (0.95, 0.80, 1.00)), 1.0, 3.0, 0.62, 0.3, "Head grain")
head_color = mixc(head_color, (0.120, 0.150, 0.050), product(0.50, ramp(cheek_cloud, 0.50, 0.68), inv(head_low)), "Olive on the head")
head_color = color_scale(head_color, mixf(mixf(0.78, 0.95, head_low), mixf(1.20, 1.05, head_low), ramp(head_grain, 0.32, 0.68)))
head_color = color_scale(head_color, mixf(1.0, mixf(0.92, 1.05, ramp(cheek_cloud, 0.32, 0.66)), head_low))
head_color = mixc(head_color, (0.560, 0.470, 0.250), product(0.20, ramp(cheek_cloud, 0.48, 0.66), inv(ramp(ab(sub(lat, 0.02)), 0.10, 0.42))), "Brass on the cheeks")
head_color = mixc(head_color, (0.300, 0.470, 0.520), product(0.20, inv(ramp(cheek_cloud, 0.34, 0.48)), head_low), "Blue on the cheeks")
pores = node("ShaderNodeTexVoronoi", "Pores", 6)
pores.feature = 'F1'
wire(vmul(rest, (0.42, 0.36, 0.46)), pores.inputs['Vector'])
pores.inputs['Scale'].default_value = 1.0
pore_mask = product(inv(ramp(pores.outputs['Distance'], 0.10, 0.30)), ramp(marble, 0.46, 0.62))
head_color = mixc(head_color, (0.050, 0.085, 0.085), mul(pore_mask, 0.16), "Fine head specks")
gill_ray = sine(add(mul(mathnode('ARCTAN2', add(Z, 2.0), sub(Y, 50.0)), 34.0), mul(cheek_cloud, 5.0)))
head_color = color_scale(head_color, add(1.0, product(gill_ray, 0.055, ramp(Y, 56.0, 66.0))))
cheek_q = div(add(Z, 7.0), 12.5)
cheek_line = sub(Y, sum_values(61.5, mul(mul(cheek_q, cheek_q), -7.0), mul(cheek_q, 1.4)))
cheek_reach = product(inv(ramp(ab(cheek_q), 0.72, 1.15)), mathnode('GREATER_THAN', Y, 48.0))
cheek_groove = product(inv(ramp(ab(sub(cheek_line, 0.45)), 0.0, 0.75)), cheek_reach)
cheek_step = product(inv(ramp(cheek_line, -0.4, 0.5)), ramp(cheek_line, -9.0, -0.6), cheek_reach)
head_color = mixc(head_color, (0.090, 0.135, 0.130), mul(cheek_groove, 0.42), "Cheek edge")
skin_color = mixc(skin_color, head_color, head_region, "Clean head pigment")

line_height = sum_values(
    0.018,
    mul(sine(mul(Y, 0.034)), 0.028),
    mul(sine(add(mul(Y, 0.078), 0.74)), 0.013),
    mul(sub(medium, 0.5), 0.018)
)
line_distance = ab(sub(lat, line_height))
line_mask = product(
    inv(ramp(line_distance, 0.003, 0.020)),
    ramp(Y, 81.0, 98.0),
    inv(ramp(Y, 321.0, 338.0))
)
skin_color = mixc(
    skin_color, (0.145, 0.289, 0.302),
    mul(line_mask, 0.49), "Sensory lateral line"
)

skin_color = color_scale(
    skin_color, add(0.972, mul(0.055, fine))
)

plate_shadow = mul(plate_mask, A)
skin_color = mixc(
    skin_color, (0.009, 0.022, 0.024),
    mul(plate_shadow, 0.90)
)

mouth_mask = mul(skin_mask, ramp(A, 0.13, 0.74))
lip_mask = product(
    skin_mask, ramp(A, 0.015, 0.14), inv(ramp(A, 0.30, 0.60))
)
oral = mixc(
    (0.020, 0.009, 0.012),
    (0.119, 0.048, 0.055),
    ramp(medium, 0.27, 0.73)
)
oral = mixc(
    oral, (0.010, 0.005, 0.007),
    mul(0.65, ramp(A, 0.70, 1.0))
)
skin_color = mixc(
    skin_color, (0.490, 0.441, 0.399), mul(lip_mask, 0.44)
)
skin_color = mixc(skin_color, oral, mouth_mask, "Hollow mouth")

tooth_noise = noise(
    vmul(rest, (1.48, 1.22, 0.62)), 1.0, 1.8, 0.51, 0.34
)
tooth_mask = product(
    skin_mask, ramp(A, 0.235, 0.30),
    inv(ramp(A, 0.39, 0.50)),
    ramp(tooth_noise, 0.53, 0.73),
    inv(ramp(Y, 27.0, 35.0))
)
skin_color = mixc(
    skin_color, (0.735, 0.688, 0.540), mul(tooth_mask, 0.60)
)
tongue_col = mixc(
    (0.143, 0.053, 0.058),
    (0.275, 0.120, 0.116),
    ramp(medium, 0.28, 0.73)
)
skin_color = mixc(skin_color, tongue_col, tongue_mask, "Tongue")

# Corneal geometry supplies the highlights over the pupil and iris.
ey = sub(Y, 42.0)
ez = sub(Z, 6.45)
eye_r = radial_distance(ey, ez)
eye_angle = mathnode('ARCTAN2', ez, ey)

iris_vector = combine(
    mul(cosine(eye_angle), 15.4),
    mul(sine(eye_angle), 15.4),
    mul(eye_r, 0.49)
)
iris_grain = noise(
    iris_vector, 1.0, 2.7, 0.59, 0.22, "Radial iris fibres"
)
iris_col = mixc(
    (0.230, 0.235, 0.200),
    (0.470, 0.465, 0.380),
    ramp(iris_grain, 0.20, 0.80)
)
iris_col = mixc(
    iris_col, (0.440, 0.480, 0.480),
    mul(0.55, ramp(eye_r, 4.95, 6.60))
)
iris_col = mixc(
    iris_col, (0.120, 0.160, 0.155),
    mul(0.75, ramp(eye_r, 5.60, 7.40))
)
iris_col = color_scale(iris_col, mixf(1.0, 0.14, ramp(add(ez, mul(sub(medium, 0.5), 3.0)), 0.5, 5.6)))
iris_col = mixc(iris_col, (0.016, 0.026, 0.028), mul(0.92, ramp(add(ez, mul(sub(medium, 0.5), 2.0)), -1.2, 4.2)), "Smoky upper iris")
iris_blot = noise(vadd(vmul(rest, (0.30, 0.27, 0.27)), (1.0, 2.0, 3.0)), 1.0, 3.0, 0.6, 0.5, "Iris clouds")
iris_col = color_scale(iris_col, mixf(0.70, 1.08, ramp(iris_blot, 0.34, 0.66)))
pupil_front = ramp(mul(ey, -1.0), 0.0, 6.0)
pupil_r = radial_distance(mul(add(ey, 0.10), mixf(1.0, 0.86, pupil_front)), mul(sub(ez, 0.05), mixf(1.0, 1.12, pupil_front)))
iris_col = mixc(
    (0.00025, 0.00048, 0.00078),
    iris_col, ramp(add(pupil_r, mul(sub(iris_blot, 0.5), 0.35)), 4.25, 4.75),
    "Deep black pupil"
)
eye_visible = mul(eye_mask, inv(ramp(add(eye_r, mul(sub(medium, 0.5), 0.8)), 6.20, 8.00)))
lid_haze = mul(ramp(add(ab(ey), mul(sub(medium, 0.5), 1.4)), 5.4, 7.6), 0.50)
iris_col = mixc(iris_col, (0.170, 0.215, 0.220), lid_haze, "Glassy eyelid over the front and rear edge")
skin_color = mixc(skin_color, iris_col, eye_visible, "Silvery gold iris")
lid_mask = product(
    eye_mask, ramp(eye_r, 6.85, 8.18), inv(ramp(A, 0.82, 1.0))
)
skin_color = mixc(
    skin_color, (0.374, 0.508, 0.480),
    mul(lid_mask, 0.0), "Smooth fatty eyelid"
)
naris_color = mixc(
    (0.0022, 0.0065, 0.0075),
    (0.115, 0.218, 0.203),
    ramp(A, 0.35, 0.94)
)
skin_color = mixc(skin_color, naris_color, naris_mask, "Nostril")

# Fin rays follow the longitudinal geometry of each membrane.
ray_jitter = mul(sub(fine, 0.5), 0.066)
ray_dist = ab(sub(fract(add(A, ray_jitter)), 0.5))
ray_mask = inv(ramp(ray_dist, 0.032, 0.155))
fin_var = noise(
    vmul(rest, (0.155, 0.091, 0.122)), 1.0, 2.2, 0.55, 0.24
)
upper_fin = mixc(
    (0.028, 0.076, 0.086),
    (0.142, 0.239, 0.219),
    ramp(fin_var, 0.25, 0.76)
)
lower_fin = mixc(
    (0.196, 0.291, 0.285),
    (0.562, 0.608, 0.529),
    ramp(fin_var, 0.23, 0.71)
)
tail_fin = mixc(
    (0.023, 0.061, 0.072),
    (0.117, 0.202, 0.184),
    ramp(fin_var, 0.24, 0.73)
)
side_fin = mixc(
    (0.085, 0.140, 0.135),
    (0.215, 0.285, 0.250),
    ramp(fin_var, 0.24, 0.73)
)
fin_color = mixc(upper_fin, lower_fin, ventral_mask)
fin_color = mixc(fin_color, tail_fin, caudal_mask)
fin_color = mixc(fin_color, side_fin, pectoral_mask)
fin_color = mixc(
    fin_color, (0.311, 0.412, 0.349),
    product(ray_mask, 0.62, ramp(B, 0.025, 0.33)),
    "Fine structural fin rays"
)
fin_color = mixc(
    fin_color, (0.231, 0.328, 0.279),
    mul(spine_mask, 0.69)
)
fin_color = mixc(
    fin_color, (0.012, 0.037, 0.044),
    product(ramp(B, 0.80, 1.0), 0.25)
)
fin_blend = mul(fin_mask, ramp(B, 0.005, 0.21))
skin_color = mixc(
    skin_color, fin_color, fin_blend, "Fins and forked tail"
)
skin_color = mixc(
    skin_color, (0.102, 0.229, 0.217), mul(keel_mask, 0.31)
)

# Broken water film and sparse water beads.
water_noise = noise(
    vadd(vmul(rest, (0.308, 0.263, 0.327)), (9.6, 8.1, -2.4)),
    1.0, 1.6, 0.52, 0.18, "Water bead field"
)
beads = product(
    ramp(water_noise, 0.667, 0.788),
    ramp(wet_field, 0.515, 0.69),
    inv(eye_visible), inv(mouth_mask), inv(fin_mask)
)
silver_zone = product(
    inv(ramp(back_blend, 0.10, 0.80)), inv(mul(bars, 0.9)),
    mixf(1.0, 0.12, low_belly),
    inv(mouth_mask), inv(eye_visible), inv(fin_mask),
    inv(tongue_mask), inv(naris_mask)
)
wet_gloss = mixf(0.150, 0.430, ramp(wet_field, 0.34, 0.64))
scale_rows = sine(add(mul(Z, 2.1), mul(sine(mul(Y, 1.35)), 0.9)))
wet_gloss = mixf(wet_gloss, sum_values(mixf(0.110, 0.200, ramp(wet_field, 0.36, 0.62)), mul(scale_rows, 0.040)), silver_zone)
wet_gloss = add(wet_gloss, product(sub(scale_value2, 0.5), 0.16, on_scales))
wet_gloss = add(wet_gloss, mul(sub(fine, 0.5), mixf(0.16, 0.05, silver_zone)))
wet_gloss = add(wet_gloss, product(head_region, 0.10, ramp(head_grain, 0.35, 0.60)))
roughness = mixf(wet_gloss, 0.055, beads)
roughness = mixf(roughness, mixf(0.20, 0.40, ramp(wet_field, 0.35, 0.62)), fin_blend)
roughness = mixf(roughness, 0.147, mouth_mask)
roughness = mixf(roughness, 0.106, tongue_mask)
roughness = mixf(roughness, 0.110, product(eye_mask, inv(ramp(eye_r, 7.6, 9.4))))
roughness = mixf(roughness, 0.045, eye_visible)
roughness = mixf(roughness, 0.185, naris_mask)

metallic = mul(silver_zone, mixf(0.70, 0.82, ramp(streak, 0.35, 0.62)))

scale_vector = vadd(
    vmul(rest, (1.02, 0.80, 1.18)),
    vmul(combine(medium, broad, fine), (0.30, 0.34, 0.22))
)
vor = node("ShaderNodeTexVoronoi", "Microscopic scales", 6)
vor.voronoi_dimensions = '3D'
vor.feature = 'DISTANCE_TO_EDGE'
wire(scale_vector, vor.inputs['Vector'])
vor.inputs['Scale'].default_value = 1.0
if vor.inputs.get('Randomness') is not None:
    vor.inputs['Randomness'].default_value = 1.0

scale_field = ramp(vor.outputs['Distance'], 0.004, 0.119)
scale_mask = product(
    ramp(Y, 72.0, 101.0),
    inv(ramp(Y, 326.0, 350.0)),
    inv(fin_mask), inv(mouth_mask), inv(eye_mask)
)
micro_height = sum_values(
    product(scale_field, scale_mask, 0.13),
    product(myomere, on_scales, 0.10, inv(fin_mask)),
    product(cheek_step, head_region, 1.6, inv(eye_mask)),
    product(head_grain, head_region, 0.55, inv(eye_visible)),
    product(fine, 0.30, inv(eye_visible)),
    product(ray_mask, fin_blend, 0.25),
    mul(beads, 1.55)
)
bump = node("ShaderNodeBump", "Wet skin microrelief", 13)
wire(mixf(0.55, 0.24, silver_zone), bump.inputs['Strength'])
bump.inputs['Distance'].default_value = 0.00016
wire(micro_height, bump.inputs['Height'])

bsdf = node("ShaderNodeBsdfPrincipled", "Wet living mackerel", 15)
wire(skin_color, bsdf.inputs['Base Color'])
wire(metallic, bsdf.inputs['Metallic'])
wire(roughness, bsdf.inputs['Roughness'])
wire(bump.outputs['Normal'], bsdf.inputs['Normal'])

output = node("ShaderNodeOutputMaterial", "Surface", 16)
links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])


# ---------------------------------------------------------------------------
# Closed mesh construction and outward normal validation.
# ---------------------------------------------------------------------------

class FishMesh:
    def __init__(self, name, origin_y):
        self.name = name
        self.origin_y = origin_y
        self.points = []
        self.data = []
        self.faces = []
        self.flat = set()
        self.normal_override = {}
        self.rest_override = {}

    def vertex(self, p, tissue=SKIN, a=0.0, b=0.0,
               latitude_override=None):
        p = tuple(float(q) for q in p)
        i = len(self.points)
        self.points.append(p)
        if latitude_override is None:
            latitude_override = clamp(
                p[2] / max(0.15, H(p[1])), -1.0, 1.0
            )
        self.data.append((
            float(tissue), float(a), float(b), float(latitude_override)
        ))
        return i

    def face(self, indices, flat=False):
        clean = []
        for i in indices:
            if not clean or i != clean[-1]:
                clean.append(i)
        if len(clean) > 1 and clean[0] == clean[-1]:
            clean.pop()
        if len(set(clean)) < 3:
            return
        if len(set(clean)) != len(clean):
            raise RuntimeError("Repeated vertex in " + self.name)
        if flat:
            self.flat.add(len(self.faces))
        self.faces.append(tuple(clean))

    def bridge(self, row0, row1, cyclic=False, flat=False):
        if len(row0) != len(row1):
            raise RuntimeError("Mismatched cross-sections")
        n = len(row0)
        for i in range(n if cyclic else n - 1):
            j = (i + 1) % n
            self.face((row0[i], row0[j], row1[j], row1[i]), flat)

    def fan(self, centre, ring, cyclic=True, flat=False):
        for i in range(len(ring) if cyclic else len(ring) - 1):
            j = (i + 1) % len(ring)
            self.face((centre, ring[i], ring[j]), flat)

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)

    def orient(self):
        edges = {}
        for fi, face in enumerate(self.faces):
            for i, a in enumerate(face):
                b = face[(i + 1) % len(face)]
                key = (min(a, b), max(a, b))
                edges.setdefault(key, []).append((fi, a < b))

        adjacency = [[] for _ in self.faces]
        for key, entries in edges.items():
            if len(entries) != 2:
                raise RuntimeError(
                    "%s has a non-manifold edge %s (%d faces)"
                    % (self.name, str(key), len(entries))
                )
            (f0, d0), (f1, d1) = entries
            flip = d0 == d1
            adjacency[f0].append((f1, flip))
            adjacency[f1].append((f0, flip))

        parity = {}
        components = []
        for start in range(len(self.faces)):
            if start in parity:
                continue
            parity[start] = False
            stack = [start]
            component = []
            while stack:
                f = stack.pop()
                component.append(f)
                for other, flip in adjacency[f]:
                    state = parity[f] ^ flip
                    if other not in parity:
                        parity[other] = state
                        stack.append(other)
                    elif parity[other] != state:
                        raise RuntimeError("Non-orientable surface")
            components.append(component)

        for fi, flip in parity.items():
            if flip:
                self.faces[fi] = tuple(reversed(self.faces[fi]))

        for component in components:
            reference = V(self.points[self.faces[component[0]][0]])
            volume6 = 0.0
            for fi in component:
                face = self.faces[fi]
                first = V(self.points[face[0]]) - reference
                for i in range(1, len(face) - 1):
                    p = V(self.points[face[i]]) - reference
                    q = V(self.points[face[i + 1]]) - reference
                    volume6 += first.dot(p.cross(q))
            if abs(volume6) < 1.0e-9:
                raise RuntimeError("Zero-volume shell in " + self.name)
            if volume6 < 0.0:
                for fi in component:
                    self.faces[fi] = tuple(reversed(self.faces[fi]))

    def build(self):
        self.orient()
        coords = [
            (x * 0.001, (y - self.origin_y) * 0.001, z * 0.001)
            for x, y, z in self.points
        ]
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(coords, [], self.faces)
        mesh.update()

        if mesh.validate(verbose=False, clean_customdata=False):
            raise RuntimeError("Mesh validation changed " + self.name)

        mesh.materials.append(mat)
        for poly in mesh.polygons:
            poly.use_smooth = poly.index not in self.flat
            poly.material_index = 0

        rest_attr = mesh.attributes.new("FishRest", 'FLOAT_VECTOR', 'POINT')
        rest_attr.data.foreach_set(
            "vector", [c for i, p in enumerate(self.points) for c in self.rest_override.get(i, p)]
        )
        anatomy_attr = mesh.attributes.new("Anatomy", 'FLOAT_VECTOR', 'POINT')
        anatomy_attr.data.foreach_set(
            "vector", [c for d in self.data for c in d[:3]]
        )
        lat_attr = mesh.attributes.new("Latitude", 'FLOAT', 'POINT')
        lat_attr.data.foreach_set("value", [d[3] for d in self.data])

        density_attr = mesh.attributes.new("BakeDensity", 'FLOAT', 'FACE')
        density = []
        for face in self.faces:
            y = sum(self.points[i][1] for i in face) / len(face)
            tissue = self.data[face[0]][0]
            value = 1.0 + 0.53 * (1.0 - smooth((y - 62.0) / 35.0))
            if tissue in (EYE, NARIS, TONGUE):
                value = 1.90
            elif tissue in (DORSAL, VENTRAL, SPINE, CAUDAL, PECTORAL):
                value *= 0.94
            density.append(value)
        density_attr.data.foreach_set("value", density)

        mesh.update()
        accum = [V((0.0, 0.0, 0.0)) for _ in self.points]
        positions = [V(p) for p in self.points]
        for poly in mesh.polygons:
            if poly.index in self.flat:
                continue
            face = self.faces[poly.index]
            pn = poly.normal.copy()
            for k, vi in enumerate(face):
                a = positions[face[k - 1]] - positions[vi]
                b = positions[face[(k + 1) % len(face)]] - positions[vi]
                if a.length_squared > 1.0e-16 and b.length_squared > 1.0e-16:
                    accum[vi] += pn * a.angle(b, 0.0)

        for i in range(len(accum)):
            if i in self.normal_override:
                accum[i] = V(self.normal_override[i]).normalized()
            elif accum[i].length_squared > 1.0e-15:
                accum[i].normalize()

        loop_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                vi = mesh.loops[li].vertex_index
                if poly.index in self.flat:
                    loop_normals[li] = tuple(poly.normal)
                elif accum[vi].length_squared > 0.0:
                    loop_normals[li] = tuple(accum[vi])
                else:
                    loop_normals[li] = tuple(poly.normal)

        mesh.normals_split_custom_set(loop_normals)
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = (0.0, self.origin_y * 0.001, 0.0)
        obj.rotation_mode = 'XYZ'
        return obj


body = FishMesh("LiveMackerel", 0.0)
ped = FishMesh("Move_Peduncle", J1)
fork = FishMesh("Move_Fork", J2)


def make_ring(m, y):
    ring = []
    for i in range(N):
        a = 2.0 * pi * i / N
        p = section_point(y, a)
        vi = m.vertex(p)
        ring.append(vi)
        if y in (J1, J2):
            m.normal_override[vi] = (
                sin(a) / W(y), 0.0, cos(a) / H(y)
            )
    return ring


def spindle(m, stations):
    rings = [make_ring(m, y) for y in stations]
    for a, b in zip(rings[:-1], rings[1:]):
        m.bridge(a, b, True)
    return rings


def close_wall(m, ring, joint):
    centre = m.vertex((0.0, joint, 0.0))
    m.fan(centre, ring, True, True)


def joint_dome(m, ring, joint):
    # Every horizontal section revolves about the vertical hinge axis.
    # The circular anterior half remains inside the preceding section.
    w = W(joint)
    h = H(joint)
    rows = []
    for k in range(N // 2 + 1):
        theta = pi * k / (N // 2)
        z = h * cos(theta)
        radius = w * sin(theta)
        if k == 0:
            rows.append([ring[0]] * (DOME_STEPS + 1))
            continue
        if k == N // 2:
            rows.append([ring[N // 2]] * (DOME_STEPS + 1))
            continue
        row = [ring[k]]
        for j in range(1, DOME_STEPS):
            phi = pi * j / DOME_STEPS
            dx = radius * cos(phi)
            dy = -radius * sin(phi)
            vi = m.vertex(
                (dx, joint + dy, z),
                latitude_override=cos(theta)
            )
            m.normal_override[vi] = (
                dx / (w * w), dy / (w * w), z / (h * h)
            )
            m.rest_override[vi] = (radius * clamp(cos(phi) / 0.35, -1.0, 1.0), joint + 0.35 * dy, z)
            row.append(vi)
        row.append(ring[(N - k) % N])
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        m.bridge(a, b)


body_stations = [
    40.0, 43.5, 47.5, 52.0, 58.0, 65.0, 73.0, 82.0,
    92.0, 103.0, 115.0, 127.0, 139.0, 151.0, 163.0,
    175.0, 187.0, 199.0, 210.0, 220.0, 228.0, 234.0, 237.0, J1
]
ped_stations = [
    J1, 241.0, 244.0, 248.0, 255.0, 264.0, 273.0,
    282.0, 291.0, 300.0, 309.0, 317.0, 324.0, 330.0,
    335.0, 338.0, J2
]

body_rings = spindle(body, body_stations)
ped_rings = spindle(ped, ped_stations)
close_wall(body, body_rings[-1], J1)
joint_dome(ped, ped_rings[0], J1)
close_wall(ped, ped_rings[-1], J2)
fork_ring = make_ring(fork, J2)
joint_dome(fork, fork_ring, J2)


# ---------------------------------------------------------------------------
# Open jaws integrated into the head shell.
# ---------------------------------------------------------------------------

head_ring = body_rings[0]
jaw_sections = [
    0.0, 0.75, 1.65, 3.3, 5.8, 9.5, 15.0,
    21.0, 27.0, 33.0, 37.0, 40.0
]
outer_steps = N // 2
inner_steps = 12

upper_lip = Profile([
    (0, 0.0), (1, 0.39), (3, 0.83), (7, 1.08),
    (14, 0.97), (21, 0.65), (28, 0.19),
    (34, -0.21), (37, -0.16), (40, 0.0)
])
lower_lip = Profile([
    (0, -3.88), (3, -3.95), (8, -3.77), (15, -3.45),
    (21, -3.09), (28, -2.38), (34, -1.41),
    (37, -0.70), (40, 0.0)
])

throat_row = []
for k in range(inner_steps + 1):
    if k == 0:
        throat_row.append(head_ring[3 * N // 4])
    elif k == inner_steps:
        throat_row.append(head_ring[N // 4])
    else:
        t = k / inner_steps
        x = -W(40.0) * cos(pi * t)
        throat_row.append(
            body.vertex((x, 40.0, 0.0), SKIN, 0.99, 0.0)
        )


def make_jaw(upper):
    sign = 1.0 if upper else -1.0
    outer_rows = []
    inner_rows = []

    for j, raw_y in enumerate(jaw_sections):
        t = raw_y / 40.0

        if j == 0:
            if upper:
                v = body.vertex((0.0, 0.0, 0.0))
            else:
                v = body.vertex((0.0, 1.65, -3.88))
            outer_rows.append([v] * (outer_steps + 1))
            inner_rows.append([v] * (inner_steps + 1))
            continue

        if j == len(jaw_sections) - 1:
            if upper:
                outer = [
                    head_ring[(3 * N // 4 + k) % N]
                    for k in range(outer_steps + 1)
                ]
            else:
                outer = [
                    head_ring[(3 * N // 4 - k) % N]
                    for k in range(outer_steps + 1)
                ]
            outer_rows.append(outer)
            inner_rows.append(throat_row)
            continue

        y = raw_y if upper else raw_y + 1.65 * (1.0 - t) ** 2
        lip = upper_lip(raw_y) if upper else lower_lip(raw_y)
        width = W(raw_y) * (1.0 if upper else 0.964 + 0.036 * t)

        if upper:
            height = max(0.32, H(raw_y) - lip)
        else:
            height = max(
                0.27,
                H(raw_y) + lip + 3.88 * (1.0 - t) ** 2
            )

        outer = []
        for k in range(outer_steps + 1):
            a = -pi / 2.0 + pi * k / outer_steps
            x = width * sin(a)
            z = lip + sign * height * max(0.0, cos(a))
            outer.append(body.vertex((x, y, z), SKIN, 0.0, 0.0))
        outer_rows.append(outer)

        inner = [outer[0]]
        for k in range(1, inner_steps):
            q = k / inner_steps
            f = sin(pi * q)
            depth = min(k, inner_steps - k)
            inset = min(0.80, width * 0.19)
            x = -(width - inset * smooth(depth / 2.0)) * cos(pi * q)
            vault = (2.30 if upper else 1.60) * sin(pi * t) ** 0.67
            roll = min(0.34, width * 0.086) * (1.0 - t ** 5)
            z = lip + sign * (
                vault * f ** 1.35 - roll * gauss(depth, 1.0, 0.58)
            )
            yy = y + min(1.03, 0.31 * width) * (1.0 - t) * f
            if depth == 1:
                pigment = 0.19
            elif depth == 2:
                pigment = 0.53
            else:
                pigment = 0.79 + 0.18 * f
            inner.append(body.vertex((x, yy, z), SKIN, pigment, sign))
        inner.append(outer[-1])
        inner_rows.append(inner)

    for a, b in zip(outer_rows[:-1], outer_rows[1:]):
        body.bridge(a, b)
    for a, b in zip(inner_rows[:-1], inner_rows[1:]):
        body.bridge(a, b)


make_jaw(True)
make_jaw(False)


def ellipsoid(m, centre, axes, tissue, segments=12, bands=6, tilt=0.0):
    cx, cy, cz = centre
    rx, ry, rz = axes

    def pos(x, y, z):
        return (
            cx + x,
            cy + y * cos(tilt) - z * sin(tilt),
            cz + y * sin(tilt) + z * cos(tilt)
        )

    top = m.vertex(pos(0.0, 0.0, rz), tissue)
    rows = []
    for k in range(1, bands):
        a = pi * k / bands
        row = []
        for j in range(segments):
            b = 2.0 * pi * j / segments
            row.append(m.vertex(
                pos(rx * sin(a) * cos(b),
                    ry * sin(a) * sin(b),
                    rz * cos(a)),
                tissue
            ))
        rows.append(row)
    bottom = m.vertex(pos(0.0, 0.0, -rz), tissue)
    m.fan(top, rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        m.bridge(a, b, True)
    m.fan(bottom, rows[-1])


ellipsoid(
    body, (0.0, 24.0, -3.12), (4.10, 10.65, 0.92),
    TONGUE, 14, 6, 0.072
)


# ---------------------------------------------------------------------------
# Domed eyes, fleshy eyelid rises and nostrils.
# ---------------------------------------------------------------------------

def skin_normal(p):
    """Direction the plain body surface faces at p: eyelid and gill cover borrow it, so no crease shows where they start."""
    x, y, z = p
    w, h = W(y), H(y)
    dw, dh = (W(y + 0.5) - W(y - 0.5)), (H(y + 0.5) - H(y - 0.5))
    return (x / w ** 2, -(x * x * dw / w ** 3 + z * z * dh / h ** 3), z / h ** 2)


def make_eye(side):
    centre_y = 42.0
    centre_z = 6.45
    segments = 36
    front = body.vertex(
        (side * (side_x(centre_y, centre_z) + 1.03),
         centre_y, centre_z),
        EYE, 0.0, 0.0
    )

    profiles = [
        (2.72, 2.72, 0.98),
        (4.47, 4.47, 0.88),
        (5.68, 5.68, 0.74),
        (6.72, 6.72, 0.54),
        (7.28, 7.28, 0.40),
        (7.99, 7.69, 0.30),
        (9.10, 8.30, 0.20),
        (9.90, 8.90, 0.08),
        (10.40, 9.30, -0.30),
        (10.30, 9.20, -1.20)
    ]

    rows = []
    for k, (ry, rz, relief) in enumerate(profiles):
        row = []
        for j in range(segments):
            a = 2.0 * pi * j / segments
            y = centre_y + ry * cos(a)
            z = centre_z + rz * sin(a)
            lid = 0.0
            if 5 <= k <= 7:
                lid = 0.0 * abs(cos(a)) ** 2.4
            x = side * (side_x(y, z) + relief + lid)
            row.append(body.vertex(
                (x, y, z), EYE, (k + 1) / len(profiles), 0.0
            ))
            if k >= 4:
                body.normal_override[row[-1]] = skin_normal((x, y, z))
        rows.append(row)

    body.fan(front, rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        body.bridge(a, b, True)

    base = body.vertex(
        (side * (side_x(centre_y, centre_z) - 3.60),
         centre_y, centre_z),
        EYE, 1.0, 0.0
    )
    body.fan(base, rows[-1])


def make_nostril(side):
    y0 = 22.35
    z0 = 5.10
    seg = 12
    centre = body.vertex(
        (side * (side_x(y0, z0) + 0.10), y0, z0),
        NARIS, 0.0, 0.0
    )
    rows = []
    for ry, rz, offset, pigment in [
        (0.63, 0.37, 0.14, 0.16),
        (1.12, 0.60, 0.46, 0.52),
        (1.58, 0.86, 0.32, 0.85),
        (1.85, 1.05, -0.37, 1.00)
    ]:
        row = []
        for k in range(seg):
            a = 2.0 * pi * k / seg
            y = y0 + ry * cos(a)
            z = z0 + rz * sin(a) + 0.17 * cos(a)
            row.append(body.vertex(
                (side * (side_x(y, z) + offset), y, z),
                NARIS, pigment, 0.0
            ))
        rows.append(row)
    body.fan(centre, rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        body.bridge(a, b, True)
    base = body.vertex(
        (side * (side_x(y0, z0) - 1.08), y0, z0),
        NARIS, 1.0, 0.0
    )
    body.fan(base, rows[-1])


for side in (-1.0, 1.0):
    make_eye(side)
    make_nostril(side)


# ---------------------------------------------------------------------------
# Closed membranes with physical thickness.
# ---------------------------------------------------------------------------

def sheet(m, u_values, v_values, point_function, flat_rim=True):
    sides = []
    for side in (1.0, -1.0):
        grid = []
        for v in v_values:
            row = []
            for u in u_values:
                p, tissue, a, b = point_function(u, v, side)
                row.append(m.vertex(p, tissue, a, b))
            grid.append(row)
        sides.append(grid)
        for r0, r1 in zip(grid[:-1], grid[1:]):
            m.bridge(r0, r1)

    front, back = sides
    m.bridge(front[0], back[0], flat=flat_rim)
    m.bridge(front[-1], back[-1], flat=flat_rim)
    m.bridge(
        [r[0] for r in front], [r[0] for r in back],
        flat=flat_rim
    )
    m.bridge(
        [r[-1] for r in front], [r[-1] for r in back],
        flat=flat_rim
    )
    return sides


def uniform(count):
    return [i / count for i in range(count + 1)]


# The posterior margin of the operculum is physically lifted away from
# the underlying head, leaving a narrow overlapping shadow cavity.
def make_operculum(side):
    def point(u, v, layer):
        q = 2.0 * v - 1.0
        z = -1.20 + 24.20 * q
        leading = 51.7 + 10.40 * q * q + 2.05 * q
        trailing = 85.20 - 13.80 * q * q + 2.65 * q
        y = lerp(leading, trailing, u)
        z += (1.0 - q * q) * (1.25 * sin(pi * u) - 0.60 * u)

        edge_fade = smooth((1.0 - abs(q)) / 0.34)
        support = -0.70 + 0.86 * smooth(u / 0.33)
        convexity = 0.80 * sin(pi * u) * edge_fade
        lift = 1.89 * smooth((u - 0.56) / 0.44) * edge_fade
        relief = support + convexity + lift - 0.92 * (1.0 - edge_fade)
        thickness = 0.48 + 0.45 * (1.0 - u)
        if layer < 0.0:
            relief -= thickness
        x = side * (side_x(y, z) + relief)
        shadow = (
            0.31 + 0.69 * smooth((u - 0.42) / 0.58)
            if layer < 0.0 else 0.0
        )
        return (x, y, z), PLATE, shadow, u

    front, back = sheet(
        body,
        [0.0, 0.12, 0.30, 0.51, 0.70, 0.86, 0.955, 1.0],
        uniform(14), point, True
    )
    for row in front:
        for vi in row[:6]:
            body.normal_override[vi] = skin_normal(body.points[vi])


for side in (-1.0, 1.0):
    make_operculum(side)


# ---------------------------------------------------------------------------
# Twelve distinct dorsal spines with a scalloped living membrane.
# ---------------------------------------------------------------------------

spine_roots = [
    99.9, 104.3, 109.1, 114.3, 119.9, 125.9,
    132.2, 138.5, 144.8, 151.1, 157.2, 163.0
]
spine_rises = [
    23.8, 26.1, 24.7, 22.2, 18.9, 15.5,
    12.3, 9.8, 7.5, 5.55, 3.95, 2.48
]
spine_sweeps = [
    9.0, 10.9, 12.3, 13.4, 14.0, 14.2,
    13.8, 13.0, 11.8, 10.4, 8.9, 7.0
]
spine_count = len(spine_roots)


def dorsal_ray_point(i, t):
    y0 = spine_roots[i]
    y = y0 + spine_sweeps[i] * (0.72 * t + 0.28 * t * t)
    z0 = H(y0) - 1.45
    z1 = H(y0) + spine_rises[i]
    z = lerp(z0, z1, t) + 0.55 * sin(pi * t)
    x = 0.15 * sin(i * 1.31) * sin(pi * t)
    return V((x, y, z))


membrane_u = []
for i in range(spine_count - 1):
    membrane_u.extend([float(i), i + 0.34, i + 0.67])
membrane_u.append(float(spine_count - 1))
membrane_u.append(float(spine_count - 1) + 0.75)


def first_membrane(u, t, layer):
    i = min(int(u), spine_count - 2)
    f = u - i
    if u <= spine_count - 1:
        p = dorsal_ray_point(i, t).lerp(dorsal_ray_point(i + 1, t), f)
        rise = lerp(spine_rises[i], spine_rises[i + 1], f)
        dip = min(1.95, rise * 0.127)
        dip *= 0.91 + 0.12 * sin(i * 2.38)
        p.z -= (0.43 + dip * sin(pi * f) ** 1.45) * t ** 3
    else:
        p = dorsal_ray_point(spine_count - 1, t)
        p.y += 4.8 * (u - spine_count + 1) / 0.75
        p.z = lerp(H(p.y) - 1.18, H(p.y) + 0.20, t)

    half = 0.096 + 0.53 * (1.0 - t) ** 3
    p.x += layer * half
    return tuple(p), DORSAL, u + 0.5, t


sheet(
    body, membrane_u, [0.0, 0.16, 0.46, 0.78, 1.0],
    first_membrane, True
)


def make_dorsal_spine(i):
    seg = 6
    rows = []
    for t in (0.0, 0.14, 0.46, 0.78, 0.955):
        p = dorsal_ray_point(i, t)
        radius = lerp(0.53, 0.088, t ** 0.77)
        radius *= lerp(1.0, 0.73, i / (spine_count - 1))
        row = []
        for j in range(seg):
            a = 2.0 * pi * j / seg
            q = p + V((
                radius * cos(a),
                radius * 0.85 * sin(a),
                0.0
            ))
            row.append(body.vertex(tuple(q), SPINE, i + 0.5, t))
        rows.append(row)

    for a, b in zip(rows[:-1], rows[1:]):
        body.bridge(a, b, True)
    root = body.vertex(tuple(dorsal_ray_point(i, 0.0)), SPINE, i, 0.0)
    tip = body.vertex(tuple(dorsal_ray_point(i, 1.0)), SPINE, i, 1.0)
    body.fan(root, rows[0], True, True)
    body.fan(tip, rows[-1])


for i in range(spine_count):
    make_dorsal_spine(i)


# ---------------------------------------------------------------------------
# Posterior dorsal and anal fin.
# ---------------------------------------------------------------------------

def make_soft_fin(sign):
    dorsal = sign > 0.0
    start = 205.1 if dorsal else 207.9
    end = 233.1 if dorsal else 233.8
    height = 12.75 if dorsal else 10.96
    tissue = DORSAL if dorsal else VENTRAL

    def point(u, t, layer):
        root_y = lerp(start, end, u)
        tip_y = lerp(216.6 if dorsal else 219.0, 237.4, u)
        y = lerp(root_y, tip_y, t) + 0.69 * sin(pi * t)
        leading = 0.84 + 0.16 * smooth(u / 0.14)
        shape = (1.0 - 0.95 * u ** 1.18) * leading
        edge = height * shape + 0.24 * sin(5.0 * pi * u + 0.3)
        z = sign * (
            lerp(H(root_y) - 1.52, H(tip_y) + edge, t)
            + 0.48 * sin(pi * t)
        )
        x = layer * (0.095 + 0.61 * (1.0 - t) ** 2.4)
        return (x, y, z), tissue, u * 11.0 + 0.5, t

    sheet(
        body,
        [0.0, 0.055, 0.13, 0.23, 0.35, 0.47,
         0.59, 0.71, 0.83, 0.93, 1.0],
        [0.0, 0.17, 0.48, 0.81, 1.0],
        point, True
    )


make_soft_fin(1.0)
make_soft_fin(-1.0)


# ---------------------------------------------------------------------------
# Five upper and five lower finlets, swept towards the tail.
# ---------------------------------------------------------------------------

finlet_starts = [245.3, 260.0, 274.5, 288.8, 302.4]
finlet_lengths = [9.65, 9.28, 8.94, 8.41, 7.75]
finlet_heights = [5.53, 5.04, 4.53, 4.08, 3.60]


def make_finlet(i, sign):
    start = finlet_starts[i] + (0.88 if sign < 0.0 else 0.0)
    length = finlet_lengths[i]
    height = finlet_heights[i] * (0.94 if sign < 0.0 else 1.0)
    tissue = DORSAL if sign > 0.0 else VENTRAL

    def point(u, t, layer):
        root_y = start + length * u
        tip_y = start + length * (0.56 + 0.74 * u)
        y = lerp(root_y, tip_y, t) + 0.23 * sin(pi * t)
        edge = height * (1.0 - 0.94 * u ** 1.13)
        z = sign * (
            lerp(H(root_y) - 0.85, H(tip_y) + edge, t)
            + 0.17 * sin(pi * t)
        )
        x = layer * (0.073 + 0.30 * (1.0 - t) ** 2)
        return (x, y, z), tissue, 0.5 + u * 4.1, t

    sheet(
        ped, [0.0, 0.18, 0.45, 0.74, 1.0],
        [0.0, 0.25, 0.67, 1.0], point, True
    )


for i in range(5):
    make_finlet(i, 1.0)
    make_finlet(i, -1.0)


# ---------------------------------------------------------------------------
# Paired pointed pectoral fins with a fleshy root and narrow swept tips.
# ---------------------------------------------------------------------------

def make_pectoral(side):
    def point(u, t, layer):
        root_y = 85.9 + 3.1 * u
        root_z = 10.4 - 14.1 * u
        tip_y = 142.6 - 1.12 * u
        tip_z = -7.05 - 0.56 * u

        y = lerp(root_y, tip_y, t)
        y += (1.60 - 5.20 * u ** 1.7) * sin(pi * t)
        z = lerp(root_z, tip_z, t)
        z += (3.45 - 5.55 * u) * sin(pi * t)

        outward = (
            -1.14 + 7.42 * smooth(t / 0.79)
            + 1.30 * sin(pi * t) * (1.0 - u)
        )
        half = 0.081 + 0.65 * (1.0 - t) ** 2
        x = side * (side_x(y, z) + outward + layer * half)
        return (x, y, z), PECTORAL, u * 14.0 + 0.5, t

    sheet(
        body,
        [0.0, 0.065, 0.16, 0.29, 0.44, 0.60, 0.75, 0.89, 1.0],
        [0.0, 0.12, 0.31, 0.56, 0.80, 1.0],
        point, True
    )


def make_pelvic(side):
    def point(u, t, layer):
        root_y = 125.8 + 12.1 * u
        tip_y = 156.9 - 3.60 * u
        y = lerp(root_y, tip_y, t) - 0.95 * u * sin(pi * t)

        theta = lerp(0.255, 0.505, u)
        root_x = W(root_y) * sin(theta)
        root_z = -H(root_y) * cos(theta) + 0.92

        tip_x = 14.9 + 2.95 * u
        tip_z = -47.30 + 3.10 * u

        x = side * (
            lerp(root_x - 0.57, tip_x, t)
            + 1.52 * sin(pi * t)
            + layer * (0.094 + 0.33 * (1.0 - t) ** 2)
        )
        z = (
            lerp(root_z, tip_z, t)
            - (2.90 - 2.28 * u) * sin(pi * t)
            - layer * (0.12 + 0.14 * (1.0 - t))
        )
        return (x, y, z), VENTRAL, u * 7.0 + 0.5, t

    sheet(
        body, uniform(8),
        [0.0, 0.15, 0.38, 0.66, 0.86, 1.0],
        point, True
    )


for side in (-1.0, 1.0):
    make_pectoral(side)
    make_pelvic(side)


# Two streamlined keels on each side of the narrow tail root.
def make_keel(side, sign):
    def point(u, t, layer):
        y = 310.35 + 27.65 * u + 0.28 * t
        envelope = 0.12 + 0.88 * max(0.0, sin(pi * u)) ** 0.72
        centre_z = sign * H(y) * (0.305 + 0.032 * sin(pi * u))
        z = centre_z + layer * (
            0.115 + 0.32 * (1.0 - t)
        ) * envelope
        rise = lerp(-0.58, 1.49 * envelope, t)
        x = side * (side_x(y, z) + rise)
        return (x, y, z), KEEL, u, t

    sheet(
        ped,
        [0.0, 0.13, 0.32, 0.54, 0.73, 0.90, 1.0],
        [0.0, 0.52, 1.0], point, True
    )


for side in (-1.0, 1.0):
    for sign in (-1.0, 1.0):
        make_keel(side, sign)


# ---------------------------------------------------------------------------
# Deeply forked caudal fin.
# A muscular elliptical base transitions continuously into two swept foils.
# ---------------------------------------------------------------------------

tail_h = H(J2)
tail_w = W(J2)
tail_tip_z = 46.0

lead_profile = Profile([
    (7.20, 340.00),
    (8.45, 340.68),
    (10.2, 342.05),
    (13.0, 344.76),
    (17.0, 349.48),
    (22.0, 356.55),
    (27.0, 364.80),
    (32.0, 373.95),
    (36.5, 383.10),
    (40.5, 393.10),
    (43.5, 401.15),
    (45.2, 406.45),
    (46.0, 410.00)
])


def trailing_y(z):
    q = (
        (sqrt(z * z + 3.8 ** 2) - 3.8)
        / (sqrt(tail_tip_z ** 2 + 3.8 ** 2) - 3.8)
    )
    return 362.0 + 48.0 * q ** 1.15


def tail_ray(y, z):
    return 0.5 + 1.04 * z / (1.0 + 0.0305 * (y - J2))


def tail_tissue_vertex(m, p, t):
    x, y, z = p
    b = clamp((y - J2) / 16.2)
    b = max(b, 0.83 * t)
    return m.vertex(
        p, CAUDAL, tail_ray(y, z), b,
        latitude_override=clamp(z / max(7.20, H(y)), -1.0, 1.0)
    )


extra_z = [
    8.45, 10.2, 13.0, 17.0, 22.0, 27.0,
    32.0, 36.5, 40.5, 43.5, 45.2, 46.0
]

tail_levels = []
for z in reversed(extra_z):
    tail_levels.append((-z, None))
for k in range(N // 2 + 1):
    z = -tail_h * cos(pi * k / (N // 2))
    if abs(z) < 1.0e-8:
        z = 0.0
    tail_levels.append((z, k))
for z in extra_z:
    tail_levels.append((z, None))

tail_u = [
    0.0, 0.055, 0.135, 0.255, 0.405,
    0.590, 0.775, 0.925, 1.0
]
tail_rows_plus = []
tail_rows_minus = []

for z, k in tail_levels:
    az = abs(z)

    if az >= tail_tip_z - 1.0e-7:
        tip = tail_tissue_vertex(fork, (0.0, 410.0, z), 1.0)
        tail_rows_plus.append([tip] * len(tail_u))
        tail_rows_minus.append([tip] * len(tail_u))
        continue

    leading = J2 if k is not None else lead_profile(az)
    trailing = trailing_y(z)

    if trailing <= leading:
        raise RuntimeError("Invalid caudal silhouette")

    plus = []
    minus = []

    for j, u in enumerate(tail_u):
        if j == 0 and k is not None:
            plus.append(fork_ring[(N // 2 - k) % N])
            minus.append(fork_ring[(N // 2 + k) % N])
            continue

        y = lerp(leading, trailing, u)
        if j == 0 or j == len(tail_u) - 1:
            vi = tail_tissue_vertex(fork, (0.0, y, z), u)
            plus.append(vi)
            minus.append(vi)
            continue

        d = y - J2
        if az <= tail_h + 1.0e-7:
            growing_h = tail_h + 0.049 * d * d
            root_section = sqrt(
                max(0.0, 1.0 - (az / max(growing_h, 0.01)) ** 2)
            )
            root_width = tail_w * root_section / (
                1.0 + (d / 10.65) ** 2.24
            )
            root_width *= 1.0 - smooth((u - 0.77) / 0.23)
        else:
            root_width = (
                2.38 * exp(-(az - tail_h) / 8.1)
                * sin(pi * u) ** 0.48
                * exp(-u * 1.75)
            )

        foil = (
            (0.54 + 0.49 * exp(-az / 22.0))
            * max(0.0, sin(pi * u)) ** 0.52
            * (1.0 - 0.51 * u)
            * (0.26 + 0.74 * smooth((tail_tip_z - az) / 7.0))
        )
        half = sqrt(root_width * root_width + foil * foil)
        half = max(0.057, half)

        plus.append(tail_tissue_vertex(fork, (half, y, z), u))
        minus.append(tail_tissue_vertex(fork, (-half, y, z), u))

    tail_rows_plus.append(plus)
    tail_rows_minus.append(minus)

for rows in (tail_rows_plus, tail_rows_minus):
    for a, b in zip(rows[:-1], rows[1:]):
        fork.bridge(a, b)

fork_seam = set(fork_ring)


# ---------------------------------------------------------------------------
# Mesh creation, shared attributes and articulated hierarchy.
# ---------------------------------------------------------------------------

total_tris = body.triangles() + ped.triangles() + fork.triangles()

if total_tris > 14000:
    raise RuntimeError(
        "LiveMackerel triangle budget exceeded: %d" % total_tris
    )

body_obj = body.build()
ped_obj = ped.build()
fork_obj = fork.build()


def convert_tail_anatomy_to_corners():
    mesh = fork_obj.data
    old = mesh.attributes.get("Anatomy")
    if old is None:
        raise RuntimeError("Missing caudal anatomy")

    values = [tuple(d.vector) for d in old.data]
    mesh.attributes.remove(old)

    corner = mesh.attributes.new("Anatomy", 'FLOAT_VECTOR', 'CORNER')
    result = [(0.0, 0.0, 0.0)] * len(mesh.loops)

    for poly in mesh.polygons:
        is_foil = any(
            values[mesh.loops[li].vertex_index][0] == float(CAUDAL)
            for li in poly.loop_indices
        )
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            if is_foil and vi in fork_seam:
                p = fork.points[vi]
                result[li] = (
                    float(CAUDAL), tail_ray(p[1], p[2]), 0.0
                )
            else:
                result[li] = values[vi]

    corner.data.foreach_set("vector", [v for p in result for v in p])
    mesh.update()


convert_tail_anatomy_to_corners()

ped_obj.parent = body_obj
ped_obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
ped_obj.location = (0.0, J1 * 0.001, 0.0)

fork_obj.parent = ped_obj
fork_obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
fork_obj.location = (0.0, (J2 - J1) * 0.001, 0.0)

for obj in (ped_obj, fork_obj):
    obj.lock_location = (True, True, True)
    obj.lock_rotation = (True, True, False)
    obj.lock_scale = (True, True, True)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj["YawRangeDegrees"] = (-60.0, 60.0)

body_obj["Species"] = "Scomber scombrus"
body_obj["RestLengthMetres"] = 0.410
body_obj["RestDepthMetres"] = 0.0862
body_obj["RestWidthMetres"] = 0.0645
body_obj["AtlasOccupancyTarget"] = 0.60
body_obj["DensityAttribute"] = "BakeDensity"

actual_triangles = 0
for obj in (body_obj, ped_obj, fork_obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    actual_triangles += len(mesh.loop_triangles)

    if len(mesh.materials) != 1 or mesh.materials[0] != mat:
        raise RuntimeError("Unexpected material assignment")

    if len(mesh.uv_layers):
        raise RuntimeError("Unexpected UV layer")

    if mesh.attributes.get("FishRest") is None:
        raise RuntimeError("Missing rest-space pigment coordinates")

    if mesh.attributes.get("Anatomy") is None:
        raise RuntimeError("Missing anatomy data")

if actual_triangles > 14000:
    raise RuntimeError("Final triangle budget exceeded")

if abs(min(p[1] for p in body.points)) > 1.0e-8:
    raise RuntimeError("Nose origin is incorrect")

if abs(max(p[1] for p in fork.points) - 410.0) > 1.0e-8:
    raise RuntimeError("Tail length is incorrect")

body_obj["TriangleCount"] = actual_triangles
bpy.context.view_layer.update()
