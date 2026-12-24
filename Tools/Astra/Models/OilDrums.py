import bpy
import bmesh
import mathutils
import math
import random

random.seed(731942)

V = mathutils.Vector
pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
exp = math.exp
sqrt = math.sqrt

FLOOR = 0.655
FOOT_Z = math.ceil(FLOOR * (1 << 24)) / (1 << 24)
LID = 1.503
TOP = 1.525
EPS = 1.0e-6

GREY_PRESS = -1.34
BLACK_IMPACT = -2.04
BLUE_CREASE = -1.91

vertices = []
faces = []
face_materials = []
face_details = []
face_smooth = []
loop_normals = []
materials = []


# ---------------------------------------------------------------------------
# Procedural material utilities
# All spatial coordinates are expressed in metres.
# ---------------------------------------------------------------------------

class Field:
    def __init__(self, graph, socket, depth):
        self.g = graph
        self.socket = socket
        self.depth = depth

    def __add__(self, other):
        return self.g.math('ADD', self, other)

    def __radd__(self, other):
        return self.g.math('ADD', other, self)

    def __sub__(self, other):
        return self.g.math('SUBTRACT', self, other)

    def __rsub__(self, other):
        return self.g.math('SUBTRACT', other, self)

    def __mul__(self, other):
        return self.g.math('MULTIPLY', self, other)

    def __rmul__(self, other):
        return self.g.math('MULTIPLY', other, self)

    def __truediv__(self, other):
        return self.g.math('DIVIDE', self, other)

    def __neg__(self):
        return self * -1.0

    def __abs__(self):
        return self.g.math('ABSOLUTE', self)


class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)

        if self.mat.node_tree is None:
            self.mat.use_nodes = True

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.rows = {}

        tex = self.make('ShaderNodeTexCoord', 'Object coordinates in metres')
        tex.location = (-230.0, 0.0)

        self.p = Field(self, tex.outputs['Object'], 0)

    def make(self, kind, label=''):
        node = self.nodes.new(kind)
        if label:
            node.label = label
        return node

    def feed(self, socket, value):
        if isinstance(value, Field):
            self.links.new(value.socket, socket)
        else:
            if socket.type == 'RGBA' and isinstance(value, (list, tuple)):
                if len(value) == 3:
                    value = tuple(value) + (1.0,)
            socket.default_value = value

    def place(self, node, args):
        depth = 1 + max(
            (a.depth for a in args if isinstance(a, Field)),
            default=0)

        row = self.rows.get(depth, 0)
        node.location = (215.0 * depth, -220.0 * row)
        self.rows[depth] = row + 1
        return depth

    def math(self, operation, a, b=None):
        node = self.make('ShaderNodeMath')
        node.operation = operation
        self.feed(node.inputs[0], a)

        if b is not None:
            self.feed(node.inputs[1], b)

        depth = self.place(node, (a, b))
        return Field(self, node.outputs[0], depth)

    def maximum(self, *args):
        result = args[0]
        for value in args[1:]:
            result = self.math('MAXIMUM', result, value)
        return result

    def minimum(self, *args):
        result = args[0]
        for value in args[1:]:
            result = self.math('MINIMUM', result, value)
        return result

    def sine(self, value):
        return self.math('SINE', value)

    def vec(self, operation, a, b=None):
        node = self.make('ShaderNodeVectorMath')
        node.operation = operation
        self.feed(node.inputs[0], a)

        if b is not None:
            self.feed(node.inputs[1], b)

        depth = self.place(node, (a, b))

        if operation in {'DOT_PRODUCT', 'LENGTH', 'DISTANCE'}:
            output = node.outputs['Value']
        else:
            output = node.outputs['Vector']

        return Field(self, output, depth)

    def split(self, p):
        node = self.make('ShaderNodeSeparateXYZ')
        self.feed(node.inputs[0], p)
        depth = self.place(node, (p,))
        return tuple(Field(self, node.outputs[i], depth) for i in range(3))

    def combine(self, x, y, z):
        node = self.make('ShaderNodeCombineXYZ')

        for i, value in enumerate((x, y, z)):
            self.feed(node.inputs[i], value)

        depth = self.place(node, (x, y, z))
        return Field(self, node.outputs[0], depth)

    def ramp(self, x, low, high, a=0.0, b=1.0):
        node = self.make('ShaderNodeMapRange')
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True

        for i, value in enumerate((x, low, high, a, b)):
            self.feed(node.inputs[i], value)

        depth = self.place(node, (x, low, high, a, b))
        return Field(self, node.outputs[0], depth)

    def band(self, x, center, inner, outer):
        return self.ramp(abs(x - center), inner, outer, 1.0, 0.0)

    def lerp(self, factor, a, b):
        return a + factor * (b - a)

    def mix(self, factor, a, b, label=''):
        node = self.make('ShaderNodeMix', label)
        node.data_type = 'RGBA'
        node.blend_type = 'MIX'
        node.clamp_factor = True
        node.clamp_result = False

        self.feed(node.inputs[0], factor)
        self.feed(node.inputs[6], a)
        self.feed(node.inputs[7], b)

        depth = self.place(node, (factor, a, b))
        return Field(self, node.outputs[2], depth)

    def noise(self, p, scale, detail=3.0, roughness=0.60,
              distortion=0.0, label=''):
        node = self.make('ShaderNodeTexNoise', label)
        node.noise_dimensions = '3D'

        self.feed(node.inputs['Vector'], p)
        self.feed(node.inputs['Scale'], scale)
        self.feed(node.inputs['Detail'], detail)
        self.feed(node.inputs['Roughness'], roughness)
        self.feed(node.inputs['Distortion'], distortion)

        depth = self.place(node, (p, scale))
        return Field(self, node.outputs['Fac'], depth)

    def bump(self, height, strength, distance, normal=None, label=''):
        node = self.make('ShaderNodeBump', label)
        self.feed(node.inputs['Height'], height)
        self.feed(node.inputs['Strength'], strength)
        self.feed(node.inputs['Distance'], distance)

        if normal is not None:
            self.feed(node.inputs['Normal'], normal)

        depth = self.place(node, (height, normal))
        return Field(self, node.outputs['Normal'], depth)

    def finish(self, color, metal, roughness, normal):
        bsdf = self.make('ShaderNodeBsdfPrincipled', 'Weathered steel')
        output = self.make('ShaderNodeOutputMaterial', 'Surface output')

        self.feed(bsdf.inputs['Base Color'], color)
        self.feed(bsdf.inputs['Metallic'], metal)
        self.feed(bsdf.inputs['Roughness'], roughness)
        self.feed(bsdf.inputs['Normal'], normal)

        self.place(bsdf, (color, metal, roughness, normal))

        bsdf.width = 255.0
        output.location = (bsdf.location.x + 325.0, bsdf.location.y)

        self.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

        materials.append(self.mat)
        return len(materials) - 1


# ---------------------------------------------------------------------------
# Individual drum finishes
# ---------------------------------------------------------------------------

drums = [
    {
        'center': (0.34, 0.34),
        'angle': -1.075,
        'phase': GREY_PRESS,
        'kind': 0,
        'name': 'OilDrums | Aged galvanized zinc',
        'a': (0.136, 0.150, 0.153),
        'b': (0.282, 0.303, 0.297),
        'repair': (0.207, 0.222, 0.218),
        'seed': 1.37,
        'seam': -2.32,
        'puddle': (-0.174, -0.088, -1.06, 0.135, 0.034),
        'can': (0.087, 0.065, 0.068), 'can_on': 0.5
    },
    {
        'center': (-0.34, 0.24),
        'angle': -2.115,
        'phase': BLACK_IMPACT,
        'kind': 1,
        'name': 'OilDrums | Chalking black enamel',
        'a': (0.007, 0.009, 0.010),
        'b': (0.032, 0.037, 0.038),
        'repair': (0.012, 0.015, 0.016),
        'seed': 2.63,
        'seam': -0.97,
        'puddle': (0.150, -0.110, 0.55, 0.062, 0.040),
        'can': (-0.092, 0.075, 0.064), 'can_on': 0.0
    },
    {
        'center': (0.07, -0.34),
        'angle': -2.56,
        'phase': BLUE_CREASE,
        'kind': 2,
        'name': 'OilDrums | Faded marine blue enamel',
        'a': (0.020, 0.058, 0.089),
        'b': (0.063, 0.148, 0.207),
        'repair': (0.029, 0.088, 0.131),
        'seed': 4.19,
        'seam': -1.046,
        'puddle': (0.065, -0.187, 0.36, 0.118, 0.046),
        'can': (-0.065, 0.089, 0.071), 'can_on': 0.0
    }
]


def drum_surface(drum):
    s = Surface(drum['name'])
    R = s.ramp
    B = s.band
    M = s.maximum
    mix = s.mix
    lerp = s.lerp

    cx, cy = drum['center']
    angle = drum['angle']
    seed = drum['seed']
    kind = drum['kind']
    galvanized = kind == 0

    local = s.vec('SUBTRACT', s.p, (cx, cy, 0.0))
    xy = s.vec('MULTIPLY', local, (1.0, 1.0, 0.0))
    radius = s.vec('LENGTH', xy)
    x, y, z = s.split(local)

    unit_xy = s.vec('NORMALIZE', xy)
    cylindrical = s.vec('MULTIPLY', unit_xy, (0.285, 0.285, 0.0))

    q = s.vec(
        'ADD', s.p,
        (seed * 2.731, seed * 0.917, seed * 4.029))

    cylindrical_q = s.vec(
        'ADD', cylindrical,
        (seed * 1.813, seed * 3.714, seed * 0.667))

    def facing(a):
        return s.vec(
            'DOT_PRODUCT', unit_xy, (cos(a), sin(a), 0.0))

    def lateral(a):
        return s.vec(
            'DOT_PRODUCT', cylindrical, (-sin(a), cos(a), 0.0))

    def distance(px, py):
        return s.vec('DISTANCE', xy, (px, py, 0.0))

    def anisotropic(scale_xyz, scale, detail, rough, distortion, label):
        p = s.vec('MULTIPLY', q, scale_xyz)
        return s.noise(p, scale, detail, rough, distortion, label)

    broad = s.noise(
        q, 3.1, 3.0, 0.56, 0.13, 'Uneven sun exposure')

    patch = s.noise(
        q, 9.8, 3.0, 0.59, 0.21, 'Old coating variations')

    islands = s.noise(
        q, 17.5, 4.0, 0.67, 0.30, 'Corrosion islands')

    corrosion = s.noise(
        q, 51.0, 4.0, 0.68, 0.23, 'Oxide boundaries')

    fleck = s.noise(
        q, 148.0, 3.0, 0.65, 0.09, 'Primer chips and scale')

    grain = s.noise(
        q, 395.0, 2.0, 0.58, 0.0, 'Fine coating grain')

    pigment = s.noise(
        q, 83.0, 2.0, 0.54, 0.0, 'Pigment and embedded grit')

    fine = s.noise(
        q, 246.0, 2.3, 0.59, 0.03, 'Sharp fractured paint edges')

    lid = (
        R(z, 1.492, 1.502)
        * R(radius, 0.268, 0.2775, 1.0, 0.0))

    wall = R(radius, 0.226, 0.249) * (1.0 - lid)

    side = (
        wall
        * R(z, 0.663, 0.680)
        * R(z, 1.497, 1.513, 1.0, 0.0))

    foot = wall * R(z, 0.662, 0.795, 1.0, 0.0)

    chime = M(
        wall * R(z, 1.496, 1.516),
        wall * R(z, 0.657, 0.680, 1.0, 0.0))

    if kind == 0:
        upper_center = (
            1.280
            - 0.0190 * R(facing(GREY_PRESS), 0.778, 0.999)
            + 0.0040 * R(facing(GREY_PRESS + 0.54), 0.965, 0.999))
    else:
        upper_center = 1.280

    low_hoop = wall * B(z, 0.940, 0.0050, 0.0205)
    high_hoop = wall * B(z, upper_center, 0.0050, 0.0205)
    hoop = M(low_hoop, high_hoop)

    crown = wall * M(
        B(z, 0.940, 0.0025, 0.0142),
        B(z, upper_center, 0.0025, 0.0142))

    direction = (cos(angle), sin(angle), 0.0)
    tangent = (-sin(angle), cos(angle), 0.0)

    along = s.vec('DOT_PRODUCT', xy, direction)
    across = s.vec('DOT_PRODUCT', xy, tangent)

    little_angle = angle + pi + 0.075

    large_distance = distance(
        0.194 * cos(angle), 0.194 * sin(angle))

    small_distance = distance(
        0.207 * cos(little_angle), 0.207 * sin(little_angle))

    bung_ring = lid * M(
        B(large_distance, 0.047, 0.003, 0.020),
        B(small_distance, 0.028, 0.002, 0.013))

    # Restrained variation in the underlying pigment.
    # Most close-up contrast comes from actual wear patterns.
    shade = R(
        broad * 0.12
        + patch * 0.10
        + pigment * 0.37
        + fleck * 0.21
        + grain * 0.20,
        0.20, 0.80)

    color = mix(shade, drum['a'], drum['b'], 'Original aged finish')

    exposure = (
        R(facing((-0.48, -2.74, -2.44)[kind]), -0.32, 0.96)
        * R(z, 0.68, 1.44, 0.39, 1.0)
        * side
        * R(broad, 0.22, 0.76, 0.75, 1.0))

    if kind == 2:
        color = mix(
            exposure * 0.42, color, (0.122, 0.178, 0.207),
            'Sun-bleached marine enamel')
    elif kind == 1:
        color = mix(
            exposure * 0.23, color, (0.062, 0.066, 0.065),
            'Chalked black enamel')
    else:
        color = mix(
            exposure * 0.16, color, (0.284, 0.294, 0.282),
            'Weathered zinc')

    chalk_noise = anisotropic(
        (0.48, 0.48, 2.9), 5.8, 3.0, 0.61, 0.16,
        'Broken horizontal chalking')

    chalk = (
        side
        * R(chalk_noise, 0.50, 0.655)
        * R(patch, 0.32, 0.56)
        * (1.0 - hoop * 0.74))

    chalk_color = (
        (0.315, 0.321, 0.303),
        (0.058, 0.060, 0.056),
        (0.119, 0.171, 0.195))[kind]

    color = mix(
        chalk * 0.19, color, chalk_color, 'Chalked coating')

    repair_angle = (-0.55, -1.71, -0.92)[kind]
    repair_height = (1.105, 1.205, 1.375)[kind]

    repair_field = (
        (facing(repair_angle) - 0.89) * 2.4
        - abs(z - repair_height) * 2.55
        + (patch - 0.5) * 0.54
        + (fleck - 0.5) * 0.085)

    repair = (
        R(repair_field, -0.054, -0.006)
        * side * (1.0 - hoop))

    color = mix(
        repair * 0.65, color, drum['repair'],
        'Hand-applied repair paint')

    if galvanized:
        cell = s.make('ShaderNodeTexVoronoi', 'Weathered zinc spangle')
        cell.voronoi_dimensions = '3D'
        cell.feature = 'F1'
        cell.distance = 'EUCLIDEAN'

        s.feed(cell.inputs['Vector'], q)
        s.feed(cell.inputs['Scale'], 126.0)
        s.feed(cell.inputs['Randomness'], 0.97)

        depth = s.place(cell, (q,))
        cell_color = Field(s, cell.outputs['Color'], depth)

        zinc = s.vec(
            'DOT_PRODUCT', cell_color,
            (0.3333, 0.3333, 0.3333))

        zinc_color = mix(
            zinc,
            (0.132, 0.143, 0.146),
            (0.337, 0.349, 0.335))

        color = mix(
            0.20, color, zinc_color, 'Irregular galvanized grain')

    # Damage follows each drum's individual mechanical deformation.
    if kind == 2:
        crease_x = lateral(BLUE_CREASE) - (z - 1.106) * 0.381

        impact = (
            R(facing(BLUE_CREASE), 0.72, 0.96)
            * B(z, 1.106, 0.048, 0.145)
            * B(crease_x, 0.006, 0.006, 0.046)
            * side)

        impact_lip = (
            R(facing(BLUE_CREASE), 0.72, 0.96)
            * B(z, 1.107, 0.036, 0.127)
            * B(crease_x, 0.026, 0.003, 0.017)
            * side)

    elif kind == 0:
        impact = (
            R(facing(GREY_PRESS), 0.806, 0.987)
            * B(z, 1.184, 0.085, 0.206)
            * side)

        impact_lip = (
            R(facing(GREY_PRESS), 0.70, 0.90)
            * B(lateral(GREY_PRESS), 0.115, 0.008, 0.049)
            * B(z, 1.168, 0.066, 0.181)
            * side)

    else:
        impact = M(
            R(facing(BLACK_IMPACT), 0.81, 0.99)
            * R(z, 0.675, 0.853, 1.0, 0.0) * wall,
            R(facing(-2.28), 0.89, 0.99)
            * B(z, 1.399, 0.018, 0.097) * side)

        impact_lip = (
            R(facing(BLACK_IMPACT), 0.83, 0.98)
            * R(z, 0.671, 0.746, 1.0, 0.0)
            * wall)

    # Vertical resistance-welded seam with interrupted oxidation.
    seam_a = drum['seam']

    seam_x = (
        lateral(seam_a)
        + (pigment - 0.5) * 0.0010
        + (patch - 0.5) * 0.0018)

    seam_zone = side * R(facing(seam_a), 0.83, 0.975)

    weld = seam_zone * B(seam_x, 0.0, 0.0007, 0.0027)

    weld_margin = (
        seam_zone
        * B(seam_x, 0.0004, 0.0025, 0.0069)
        * R(corrosion, 0.29, 0.60))

    weld_beads = (
        weld
        * R(s.sine(z * 1170.0 + pigment * 2.7), -0.8, 0.65))

    color = mix(
        weld_margin * 0.24, color,
        (0.047, 0.034, 0.025), 'Dirt along the welded seam')

    color = mix(
        weld * 0.44, color,
        (0.088, 0.087, 0.073), 'Worn resistance weld')

    # Fine circumferential scratches, broken dragging marks and wipe strokes.
    scratch_field = anisotropic(
        (0.125, 0.125, 4.9), 43.0, 2.0, 0.56, 0.035,
        'Thin circumferential scratches')

    scuff_field = anisotropic(
        (0.35, 0.35, 2.6), 27.0, 2.5, 0.62, 0.15,
        'Sliding abrasions')

    wipe_field = anisotropic(
        (0.24, 0.24, 3.1), 21.0, 2.0, 0.56, 0.08,
        'Chalky cloth wipe strokes')

    scratch = (
        R(scratch_field, 0.614, 0.650)
        * R(islands, 0.420, 0.592)
        * side
        * M(0.51, hoop, impact * 0.94))

    scuff = (
        R(scuff_field, 0.579, 0.655)
        * R(patch, 0.39, 0.615)
        * side)

    impact_scuff = (
        M(impact_lip, impact * 0.49)
        * R(scuff_field * 0.42 + corrosion * 0.27 + fleck * 0.31,
            0.443, 0.595))

    # Localized contact zones face adjacent drums.
    rub_zones = []

    for other in drums:
        if other is drum:
            continue

        ox, oy = other['center']
        bearing = math.atan2(oy - cy, ox - cx)

        rub_zones.append(
            R(facing(bearing), 0.831, 0.983)
            * M(
                B(z, 0.947, 0.018, 0.098),
                B(z, 1.277, 0.020, 0.113),
                B(z, 1.116, 0.026, 0.161) * 0.48))

    handling_angle = (-1.62, -2.51, -1.36)[kind]

    rub_zone = side * M(
        *rub_zones,
        R(facing(handling_angle), 0.79, 0.975)
        * B(z, (1.054, 1.168, 1.217)[kind], 0.030, 0.144)
        * 0.80)

    rubbed = (
        rub_zone
        * R(scuff_field * 0.43 + scratch_field * 0.34
            + fleck * 0.23, 0.495, 0.606)
        * R(islands, 0.33, 0.525))

    wipe = (
        R(facing((-1.84, -1.39, -0.68)[kind]), 0.74, 0.97)
        * B(z, (1.388, 1.061, 0.834)[kind], 0.035, 0.116)
        * R(wipe_field, 0.466, 0.631)
        * R(patch, 0.33, 0.54)
        * side)

    color = mix(
        wipe * 0.43, color, chalk_color, 'Dry chalk dragged by handling')

    # Individual tool marks with feathered ends.
    def side_scratch(a, height, slope, length, width):
        u = lateral(a)
        v = (
            z - height
            - u * slope
            + (pigment - 0.5) * 0.0016)

        return (
            side
            * R(facing(a), 0.77, 0.96)
            * B(u, 0.0, length * 0.46, length)
            * B(v, 0.0, width * 0.30, width)
            * R(fleck, 0.235, 0.490))

    rng = random.Random(8671 + 79 * kind)
    tool_marks = []

    for i in range(7):
        a = rng.uniform(-3.05, 0.12)
        h = rng.uniform(0.740, 1.465)
        slope = rng.uniform(-0.32, 0.30)
        length = rng.uniform(0.033, 0.108)
        width = rng.uniform(0.00125, 0.00265)

        tool_marks.append(side_scratch(a, h, slope, length, width))

    tool_scratch = M(*tool_marks)

    # Rolling wear is divided into independent contact arcs.
    def rolling_arc(center, offset, source_angle):
        arc_q = s.vec(
            'ADD', cylindrical_q,
            (offset * 1.37, offset * 0.91, offset * 2.13))

        large_patch = s.noise(
            arc_q, 4.75, 2.5, 0.57, 0.15,
            'Long rolling contact')

        broken_patch = s.noise(
            arc_q, 19.0, 3.0, 0.63, 0.10,
            'Broken worn metal margins')

        field = (
            large_patch * 0.57
            + broken_patch * 0.22
            + fleck * 0.11
            + R(facing(source_angle), -0.23, 0.95) * 0.10)

        if kind == 2:
            outer = (
                B(z, center, 0.0030, 0.0168)
                * R(field, 0.501, 0.594))

            crest = (
                B(z, center, 0.0020, 0.0105)
                * R(field, 0.464, 0.561))

            interruption = (
                0.26 + R(
                    broken_patch * 0.64 + corrosion * 0.36,
                    0.394, 0.558) * 0.74)

            return wall * M(outer, crest) * interruption

        outer = (
            B(z, center, 0.0040, 0.0186)
            * R(field, 0.471, 0.588))

        crest = (
            B(z, center, 0.0025, 0.0110)
            * R(field, 0.410, 0.539))

        return wall * M(outer, crest)

    rolling_wear = M(
        rolling_arc(0.940, seed + 1.37, -2.39 + seed),
        rolling_arc(upper_center, seed + 6.41, -1.07 - seed))

    chime_contact = s.noise(
        cylindrical_q, 8.1, 3.0, 0.60, 0.16,
        'Chime contact patches')

    chime_wear = (
        chime
        * R(chime_contact, 0.497, 0.643)
        * R(fleck, 0.31, 0.565))

    bare = M(
        rolling_wear,
        chime_wear * 0.83,
        scratch * 0.21,
        impact_scuff * 0.47,
        rubbed * 0.49,
        tool_scratch * 0.41)

    chip_field = (
        islands * 0.24
        + corrosion * 0.23
        + fleck * 0.30
        + fine * 0.16
        + grain * 0.07
        + scuff * 0.092
        + hoop * 0.076
        + chime * 0.093
        + impact_lip * 0.068
        + rub_zone * 0.043)

    chips = (
        R(chip_field, 0.613, 0.650)
        * M(side, chime))

    chip_core = (
        R(chip_field, 0.643, 0.678)
        * M(side, chime))

    fresh_chip = chip_core * R(pigment, 0.43, 0.595)
    rusty_chip = chip_core * (1.0 - R(pigment, 0.43, 0.595))

    primer = M(
        chips,
        scratch * 0.78,
        scuff * 0.31,
        impact_scuff * 0.78,
        tool_scratch * 0.89,
        rubbed * 0.68)

    primer_color = mix(
        pigment,
        (0.072, 0.079, 0.075),
        (0.175, 0.182, 0.168),
        'Old grey undercoat')

    color = mix(
        primer * 0.81, color, primer_color, 'Scraped paint edges')

    steel_color = mix(
        R(pigment, 0.28, 0.74),
        (0.119, 0.128, 0.125),
        (0.301, 0.309, 0.291),
        'Steel polished by rolling')

    if kind == 2:
        steel_color = mix(
            hoop * 0.38,
            steel_color, (0.107, 0.119, 0.122),
            'Dulled exposed steel')

    color = mix(bare, color, steel_color, 'Worn hoop shoulders')

    color = mix(
        fresh_chip * 0.85, color,
        (0.262, 0.277, 0.268), 'Fresh exposed chip cores')

    metal = lerp(
        primer,
        0.66 if galvanized else 0.024,
        0.19 if galvanized else 0.048)

    metal = lerp(bare, metal, 0.855)
    metal = lerp(fresh_chip, metal, 0.79)

    rough = (
        (0.458 if galvanized else 0.476)
        + pigment * 0.132
        + grain * 0.052
        + chalk * 0.092
        + exposure * 0.038)

    rough = lerp(repair, rough, 0.475)
    rough = lerp(primer, rough, 0.623)
    rough = lerp(bare, rough, 0.337)
    rough = lerp(fresh_chip, rough, 0.383)
    rough = lerp(wipe, rough, 0.711)

    if kind == 2:
        rough = lerp(
            hoop * 0.87, rough,
            0.425 + pigment * 0.134 + fleck * 0.073)

        metal = lerp(
            rolling_wear * 0.60, metal, 0.634)

    # Long-term puddle damage concentrates in a different part of each lid.
    px, py, pa, pw, ph = drum['puddle']

    puddle_u = (
        (x - px) * cos(pa) + (y - py) * sin(pa)) / pw

    puddle_v = (
        -(x - px) * sin(pa) + (y - py) * cos(pa)) / ph

    puddle_distance = (
        puddle_u * puddle_u + puddle_v * puddle_v
        + (islands - 0.5) * 2.5
        + (corrosion - 0.5) * 0.69
        + (fleck - 0.5) * 0.26)

    puddle_zone = (
        lid * R(puddle_distance, 0.73, 1.47, 1.0, 0.0))

    blister_field = (
        0.60
        - puddle_distance * 0.218
        + (corrosion - 0.5) * 0.51
        + (fleck - 0.5) * 0.37
        + (fine - 0.5) * 0.17)

    blister = (
        puddle_zone * R(blister_field, 0.314, 0.366))

    puddle_flake = (
        puddle_zone * R(blister_field, 0.391, 0.423))

    puddle_core = (
        puddle_zone * R(blister_field, 0.468, 0.573))

    loose_paint = (
        puddle_zone
        * B(blister_field, 0.383, 0.009, 0.040)
        * R(fleck, 0.29, 0.55))

    # Layered iron oxide with dark brown and purple-brown scale.
    rim_radius = (
        radius
        + (islands - 0.5) * 0.040
        + (corrosion - 0.5) * 0.014)

    perimeter = lid * R(rim_radius, 0.218, 0.267)

    rim_creep = (
        lid
        * R(rim_radius, 0.193, 0.267)
        * R(islands, 0.39, 0.625))

    old_patch = (
        islands * 0.42
        + corrosion * 0.25
        + fleck * 0.18
        + patch * 0.15)

    damage_zone = M(
        chime * 0.202,
        hoop * 0.138,
        perimeter * 0.173,
        bung_ring * 0.163,
        foot * 0.119,
        weld * 0.071,
        rim_creep * 0.182,
        impact_scuff * 0.102)

    if kind == 2:
        hoop_oxide = (
            hoop
            * (1.0 - rolling_wear * 0.92)
            * R(islands * 0.52 + corrosion * 0.48, 0.375, 0.557))

        damage_zone = M(damage_zone, hoop_oxide * 0.213)

    rust_score = (
        old_patch
        + damage_zone
        + chips * 0.040
        + (grain - 0.5) * 0.052
        - bare * 0.128)

    rust_halo = R(rust_score, 0.566, 0.639) * 0.43

    oxide = M(
        R(rust_score, 0.618, 0.667),
        puddle_flake,
        rusty_chip * 0.91)

    scale_core = M(
        R(rust_score, 0.649, 0.738),
        puddle_core)

    deep_scale = (
        scale_core
        * R(islands * 0.65 + patch * 0.35, 0.42, 0.65))

    fresh_edge = M(
        oxide * (1.0 - R(rust_score, 0.644, 0.692))
        * (1.0 - puddle_flake),
        puddle_flake * (1.0 - R(blister_field, 0.418, 0.464)))

    lifting = M(
        B(rust_score, 0.620, 0.004, 0.028)
        * (1.0 - bare * 0.8)
        * R(fleck, 0.285, 0.58),
        loose_paint)

    scale_color = mix(
        R(islands * 0.38 + corrosion * 0.31 + fleck * 0.31,
          0.32, 0.69),
        (0.021, 0.009, 0.010),
        (0.104, 0.035, 0.020),
        'Brown and purple-brown scale')

    scale_color = mix(
        deep_scale * 0.63, scale_color,
        (0.028, 0.012, 0.016), 'Old compact oxidation')

    edge_color = mix(
        fleck,
        (0.092, 0.028, 0.010),
        (0.239, 0.072, 0.020),
        'Fresh oxide edges')

    rust_color = mix(fresh_edge * 0.94, scale_color, edge_color)

    color = mix(
        rust_halo, color,
        (0.082, 0.035, 0.020), 'Oxide migrating under paint')

    color = mix(
        lifting * 0.26, color, primer_color, 'Lifted paint margins')

    color = mix(
        oxide, color, rust_color, 'Layered corrosion')

    metal = lerp(oxide, metal, 0.033)
    rough = lerp(oxide, rough, 0.692 + fleck * 0.18)

    # Narrow rust trails descending from the rolled edges.
    def rust_run(source_z, offset, max_length, intensity):
        source_q = s.vec(
            'ADD', cylindrical_q,
            (offset * 1.21, offset * 0.49, offset * 2.37))

        source = s.noise(
            source_q, 13.2, 3.0, 0.63, 0.16,
            'Corrosion feeding the rust streak')

        descent = M(source_z - z, 0.0)

        wander = (
            s.sine(descent * 23.0 + offset) * 0.0021
            + s.sine(descent * 47.0 + offset * 3.1) * 0.00085)

        flowing_q = s.vec(
            'ADD', source_q,
            s.combine(wander, wander * -0.71, descent * 0.039))

        lines = s.noise(
            flowing_q, 48.0, 2.5, 0.58, 0.067,
            'Narrow oxide weeps')

        fine_lines = s.noise(
            flowing_q, 102.0, 2.0, 0.56, 0.04,
            'Fine rust filaments')

        source_strength = R(source, 0.432, 0.645)

        length = (
            max_length * R(source, 0.34, 0.691, 0.23, 1.0))

        taper = R(descent, length * 0.20, length, 1.0, 0.0)

        trail = (
            lines * 0.71
            + fine_lines * 0.21
            + source * 0.08
            - (1.0 - taper) * 0.095)

        narrow = R(trail, 0.520, 0.657)
        diffuse = R(trail, 0.415, 0.594)

        return (
            side * R(source_z - z, -0.004, 0.008)
            * source_strength * taper
            * (narrow * 0.68 + diffuse * 0.32)
            * intensity)

    rust_streak = M(
        rust_run(1.510, seed + 0.91, 0.338, 0.79),
        rust_run(upper_center, seed + 3.35, 0.274, 0.74),
        rust_run(0.940, seed + 7.12, 0.235, 0.72))

    runoff_color = mix(
        pigment,
        (0.040, 0.015, 0.009),
        (0.153, 0.057, 0.018),
        'Iron-stained runoff')

    color = mix(
        rust_streak, color, runoff_color, 'Weathered rust streaks')

    rough = lerp(rust_streak, rough, 0.691)
    metal = lerp(rust_streak, metal, 0.12)

    # Fine deposits along dried runoff paths.
    drip_field = anisotropic(
        (2.8, 2.8, 0.115), 27.0, 2.2, 0.56, 0.10,
        'Dried salt and water drips')

    drip_source = s.noise(
        cylindrical_q, 21.0, 2.5, 0.59, 0.14,
        'Intermittent water collection')

    drip_length = R(drip_source, 0.34, 0.69, 0.049, 0.318)

    drip_descent = s.minimum(
        abs(1.506 - z),
        abs(upper_center - z) + R(z, upper_center, upper_center + 0.008)
        * 0.55,
        abs(0.940 - z) + R(z, 0.940, 0.948) * 0.55)

    dry_drips = (
        side
        * R(drip_source, 0.486, 0.624)
        * R(drip_descent, drip_length * 0.20, drip_length, 1.0, 0.0)
        * R(drip_field, 0.590, 0.640)
        * (1.0 - oxide * 0.78))

    dry_color = (
        (0.234, 0.235, 0.211),
        (0.078, 0.073, 0.062),
        (0.128, 0.157, 0.157))[kind]

    color = mix(
        dry_drips * 0.55, color, dry_color,
        'Dry mineral traces below the seams')

    rough = lerp(dry_drips, rough, 0.755)

    # Broad standing-water stains with restrained mineral edges.
    water_radius = (
        radius
        + (broad - 0.5) * 0.036
        + (patch - 0.5) * 0.013
        + (islands - 0.5) * 0.0036
        + x * (0.031 * sin(seed))
        + y * (0.037 * cos(seed)))

    outer_level = (0.224, 0.211, 0.229)[kind]
    inner_level = (0.164, 0.153, 0.178)[kind]

    outer_tide = (
        lid * B(water_radius, outer_level, 0.009, 0.040))

    inner_tide = (
        lid * B(water_radius, inner_level, 0.012, 0.044)
        * R(broad, 0.30, 0.61))

    tide = M(outer_tide * 0.79, inner_tide * 0.49)

    mineral_edge = (
        lid
        * B(water_radius, outer_level - 0.009, 0.0010, 0.0044)
        * R(patch * 0.60 + pigment * 0.40, 0.365, 0.558)
        * (1.0 - oxide * 0.89))

    dark_tide_edge = (
        lid
        * B(water_radius, inner_level + 0.005, 0.0011, 0.0038)
        * R(islands, 0.41, 0.596)
        * R(broad, 0.29, 0.569)
        * (1.0 - oxide * 0.86))

    dust_film = (
        lid
        * R(broad * 0.36 + patch * 0.29
            + pigment * 0.22 + grain * 0.13,
            0.22, 0.73, 0.13, 0.57)
        * (1.0 - oxide * 0.83))

    dust_color = (
        (0.142, 0.137, 0.116),
        (0.106, 0.108, 0.103),
        (0.098, 0.114, 0.107))[kind]

    if kind == 1:
        dust_film = (
            dust_film
            * R(patch * 0.63 + broad * 0.37,
                0.28, 0.64, 0.39, 1.0))

    color = mix(
        dust_film * (0.76 if kind == 1 else 0.49),
        color, dust_color, 'Dust accumulated on the head')

    mineral_color = (
        (0.270, 0.265, 0.227),
        (0.123, 0.120, 0.108),
        (0.153, 0.169, 0.146))[kind]

    color = mix(
        tide * 0.43 * (1.0 - oxide * 0.83),
        color, mineral_color, 'Soft dried rainwater rings')

    color = mix(
        mineral_edge * 0.48, color,
        mineral_color, 'Interrupted mineral deposit at the waterline')

    color = mix(
        dark_tide_edge * 0.39, color,
        (0.037, 0.033, 0.025), 'Fine sediment at the older waterline')

    trapped_water = (
        lid
        * R(water_radius, 0.209, 0.267)
        * R(patch, 0.30, 0.64)
        * (1.0 - oxide * 0.66))

    color = mix(
        trapped_water * 0.38, color,
        (0.024, 0.029, 0.024),
        'Moist grime against the recessed rim')

    rough = lerp(dust_film, rough, 0.748)
    rough = lerp(tide, rough, 0.703)
    rough = lerp(mineral_edge, rough, 0.792)
    rough = lerp(trapped_water, rough, 0.301)
    metal = lerp(dust_film, metal, 0.17)

    # A small can left on the lid has displaced the dust beneath its rim.
    can_x, can_y, can_r = drum['can']

    can_distance = (
        distance(can_x, can_y)
        + (pigment - 0.5) * 0.0015
        + (islands - 0.5) * 0.0012)

    can_arc = R(
        islands * 0.59 + pigment * 0.41, 0.323, 0.515)

    can_mark = drum['can_on'] * (
        lid
        * B(can_distance, can_r, 0.0011, 0.0038)
        * can_arc
        * (1.0 - oxide * 0.84))

    can_outer = drum['can_on'] * (
        lid
        * B(can_distance, can_r + 0.0034, 0.0006, 0.0028)
        * R(corrosion, 0.365, 0.586)
        * (1.0 - oxide * 0.84))

    can_shadow = drum['can_on'] * (
        lid
        * R(can_distance, can_r - 0.012, can_r, 1.0, 0.0)
        * (1.0 - oxide * 0.82))

    color = mix(
        can_shadow * 0.095, color,
        drum['a'], 'Old paint protected by a can')

    color = mix(
        can_mark * 0.66, color,
        (0.046, 0.032, 0.019), 'Circular can-base mark')

    color = mix(
        can_outer * 0.32, color,
        mineral_color, 'Dust gathered around the can')

    rough = lerp(can_mark, rough, 0.453)

    # Fine irregular hand-tool scratches confined to the flat head.
    def lid_scratch(px, py, a, length, width, slope):
        u = (x - px) * cos(a) + (y - py) * sin(a)
        v = -(x - px) * sin(a) + (y - py) * cos(a)

        v = (
            v + u * u * slope
            + (pigment - 0.5) * 0.0015)

        return (
            lid
            * B(u, 0.0, length * 0.51, length)
            * B(v, 0.0, width * 0.24, width)
            * R(fleck, 0.25, 0.49)
            * (1.0 - oxide * 0.82))

    rng = random.Random(3215 + kind * 117)
    lid_marks = []

    for i in range(6):
        a = rng.uniform(-pi, pi)
        radius_at = rng.uniform(0.047, 0.174)
        theta = rng.uniform(-pi, pi)

        lid_marks.append(lid_scratch(
            radius_at * cos(theta),
            radius_at * sin(theta),
            a,
            rng.uniform(0.029, 0.083),
            rng.uniform(0.0011, 0.0023),
            rng.uniform(-0.81, 0.87)))

    lid_scratches = M(*lid_marks)

    color = mix(
        lid_scratches * 0.72, color, primer_color,
        'Can and hand-tool scratches')

    metal = lerp(lid_scratches, metal, 0.47)
    rough = lerp(lid_scratches, rough, 0.422)

    # A residual wet patch on the black head.
    wet_patch = 0.0

    if kind == 1:
        wet_u = (x + 0.107) / 0.112
        wet_v = (y + 0.113) / 0.074

        wet_boundary = (
            wet_u * wet_u + wet_v * wet_v
            + (patch - 0.5) * 0.94
            + (islands - 0.5) * 0.47
            + (corrosion - 0.5) * 0.19)

        wet_patch = (
            lid
            * R(wet_boundary, 0.74, 1.08, 1.0, 0.0)
            * (1.0 - oxide * 0.61))

        color = mix(
            wet_patch * 0.83, color,
            (0.0065, 0.0080, 0.0070),
            'Rainwater remaining on black enamel')

        rough = lerp(wet_patch, rough, 0.166 + pigment * 0.064)
        metal = lerp(wet_patch, metal, 0.024)

    # Dirt packed against the edges of the pressed screw bosses.
    boss_grime = (
        lid
        * M(
            B(large_distance, 0.0462, 0.0031, 0.0123),
            B(small_distance, 0.0272, 0.0022, 0.0090))
        * R(corrosion * 0.56 + fleck * 0.44,
            0.265, 0.607, 0.34, 1.0))

    color = mix(
        boss_grime * 0.83, color,
        (0.023, 0.017, 0.011), 'Dirt around the bung flanges')

    rough = lerp(boss_grime, rough, 0.626)
    metal = lerp(boss_grime, metal, 0.064)

    # Dark oil spreading away from the bung.
    oil_noise = s.noise(
        q, 33.0, 3.0, 0.62, 0.19,
        'Irregular oil contamination')

    pool_distance = (
        large_distance
        + (patch - 0.5) * 0.045
        + (oil_noise - 0.5) * 0.023)

    oil_pool = lid * R(pool_distance, 0.036, 0.101, 1.0, 0.0)

    old_pool = (
        lid
        * R(pool_distance, 0.053, 0.121, 1.0, 0.0)
        * R(patch, 0.25, 0.63))

    head_cross = (
        across
        + (oil_noise - 0.5) * 0.015
        + s.sine(along * 54.0) * 0.0028)

    head_stream = (
        lid
        * R(along, 0.179, 0.226)
        * R(abs(head_cross), 0.002, 0.023, 1.0, 0.0))

    descent = M(1.511 - z, 0.0)

    flow_grain = anisotropic(
        (0.85, 0.85, 0.17), 72.0, 2.5, 0.61, 0.13,
        'Oil edges and trapped dust')

    common_wander = (
        (s.sine(descent * 19.0 + seed) - sin(seed)) * 0.0047
        + (s.sine(descent * 39.0 + seed * 1.7)
           - sin(seed * 1.7)) * 0.0021
        + (flow_grain - 0.5) * 0.0052
        + descent * (0.014 * sin(seed * 1.8)))

    oil_facing = R(along, 0.160, 0.237)
    side_across = lateral(angle)

    def oil_run(start, length, width, branch, phase, strength):
        travel = M(descent - start, 0.0)
        progress = R(travel, 0.0, length)

        branch_offset = R(travel, 0.0, length * 0.68) * branch

        small_wander = (
            (s.sine(travel * (47.0 + phase) + phase) - sin(phase))
            * R(travel, 0.0, 0.065) * 0.0024)

        centerline = (
            side_across + common_wander
            + branch_offset + small_wander)

        d = abs(centerline)

        thickness = (
            width
            * R(progress, 0.0, 1.0, 1.0, 0.19)
            * R(flow_grain, 0.24, 0.73, 0.72, 1.29))

        inner = R(
            d, thickness * 0.10, thickness + width * 0.42,
            1.0, 0.0)

        outer = R(
            d, thickness * 0.44, thickness * 2.35 + 0.0024,
            1.0, 0.0)

        fade = (
            R(travel, length * 0.29, length, 1.0, 0.0)
            * R(travel, 0.0, length, 1.0, 0.54))

        onset = (
            R(descent, start - 0.008, start + 0.028)
            if start > 0.0 else 1.0)

        return (
            wall * oil_facing * onset * fade
            * (inner * 0.73 + outer * 0.27)
            * strength)

    main_length = (0.594, 0.697, 0.552)[kind]

    side_oil = M(
        oil_run(
            0.0, main_length,
            0.0126, 0.0, seed, 0.97),
        oil_run(
            0.057, main_length * 0.68,
            0.0069, 0.0235, seed + 1.9, 0.78),
        oil_run(
            0.123, main_length * 0.47,
            0.0053, -0.0174, seed + 4.1, 0.65))

    vent_direction = (
        cos(little_angle), sin(little_angle), 0.0)

    vent_x = s.vec('DOT_PRODUCT', xy, vent_direction)
    vent_y = lateral(little_angle)

    vent_line = abs(vent_y - common_wander * 0.63 + descent * 0.019)
    vent_width = R(descent, 0.0, 0.26, 0.012, 0.0023)

    vent_oil = (
        wall
        * R(vent_x, 0.179, 0.239)
        * R(vent_line, 0.0005, vent_width, 1.0, 0.0)
        * R(descent, 0.035, 0.259, 1.0, 0.0)
        * 0.58)

    vent_pool = (
        lid
        * R(small_distance + (oil_noise - 0.5) * 0.015,
            0.019, 0.054, 1.0, 0.0)
        * 0.59)

    oil = M(
        oil_pool,
        old_pool * 0.51,
        head_stream * 0.90,
        side_oil,
        vent_oil,
        vent_pool)

    oil_color = mix(
        R(oil_noise * 0.56 + flow_grain * 0.27 + pigment * 0.17,
          0.28, 0.72),
        (0.0035, 0.0041, 0.0030),
        (0.035, 0.024, 0.011),
        'Dark used mineral oil')

    color = mix(
        oil * 0.90, color, oil_color,
        'Bung seepage and wandering oil runs')

    metal = lerp(oil, metal, 0.018)

    rough = lerp(
        oil, rough,
        0.112 + oil_noise * 0.105 + flow_grain * 0.045)

    dust_particles = R(
        fleck * 0.48 + grain * 0.27 + pigment * 0.25,
        0.48, 0.646)

    oil_dirt = (
        oil * dust_particles
        * R(patch, 0.26, 0.57)
        * (1.0 - oil_pool * 0.44))

    color = mix(
        oil_dirt * 0.71, color,
        (0.123, 0.092, 0.055), 'Dock dust embedded in oil')

    rough = lerp(oil_dirt, rough, 0.728)

    grime = (
        foot
        * R(islands * 0.36 + corrosion * 0.24 + broad * 0.40,
            0.325, 0.606))

    color = mix(
        grime * 0.58, color,
        (0.022, 0.028, 0.018), 'Damp dock grime')

    rough = lerp(grime, rough, 0.691)
    metal = lerp(grime, metal, 0.067)

    salt_zone = M(
        foot * 0.85,
        chime * 0.56,
        rust_streak * 0.23,
        perimeter * 0.23)

    salt = (
        salt_zone
        * R(fleck, 0.56, 0.692)
        * R(grain, 0.36, 0.63)
        * (1.0 - oil * 0.87)
        * (1.0 - oxide * 0.55))

    color = mix(
        salt * 0.42, color,
        (0.273, 0.274, 0.241), 'Muted salt deposits')

    rough = lerp(salt, rough, 0.817)
    metal = lerp(salt, metal, 0.025)

    # Fine relief is confined to the baked normal channel.
    coating_height = (
        grain * 0.087
        + pigment * 0.037
        + fleck * 0.048
        + fine * 0.039
        - primer * 0.105
        - scratch * 0.145
        - scuff * 0.039
        - impact_scuff * 0.085
        - bare * 0.090
        - chip_core * 0.138
        - tool_scratch * 0.148
        - rubbed * 0.058
        - lid_scratches * 0.128
        - can_mark * 0.058
        + weld * 0.29
        + weld_beads * 0.069
        + lifting * 0.19
        + mineral_edge * 0.053
        + dry_drips * 0.046
        + salt * 0.077
        + oil_dirt * 0.093)

    normal = s.bump(
        coating_height, 0.41, 0.0010,
        label='Fine coating chips, scratches and welded seam')

    corrosion_height = (
        -oxide * 0.135
        + oxide * fleck * 0.31
        + scale_core * corrosion * 0.27
        + deep_scale * grain * 0.13
        + fresh_edge * 0.075
        + blister * 0.117
        - puddle_flake * 0.244
        + loose_paint * 0.183
        + puddle_core * fine * 0.186)

    normal = s.bump(
        corrosion_height, 0.42, 0.00132, normal,
        'Pitted steel and blistered puddle margins')

    return s.finish(color, metal, rough, normal)


# ---------------------------------------------------------------------------
# Dull zinc hardware and recessed oily metal
# ---------------------------------------------------------------------------

def fitting_surface(name, dark, light, metal_value, rough_value,
                    wear, recess=False):
    s = Surface(name)

    broad = s.noise(
        s.p, 24.0, 4.0, 0.62, 0.17,
        'Uneven oxidation')

    mid = s.noise(
        s.p, 115.0, 3.0, 0.63, 0.09,
        'Broken worn plating')

    fine = s.noise(
        s.p, 430.0, 2.0, 0.59, 0.0,
        'Machined steel grain')

    pits = s.noise(
        s.p, 218.0, 2.5, 0.65, 0.04,
        'Zinc pitting')

    variation = (
        broad * 0.35 + mid * 0.33
        + fine * 0.19 + pits * 0.13)

    color = s.mix(
        s.ramp(variation, 0.26, 0.73), dark, light)

    oxidation = broad * 0.43 + mid * 0.38 + pits * 0.19

    oxide = (
        s.ramp(
            oxidation,
            0.399 if recess else 0.495,
            0.570 if recess else 0.631)
        * wear)

    rust = s.mix(
        s.ramp(oxidation, 0.516, 0.678),
        (0.109, 0.036, 0.014),
        (0.025, 0.011, 0.012),
        'Old oxidation in the screw recesses')

    color = s.mix(oxide, color, rust)
    metal = s.lerp(oxide, metal_value, 0.042)

    rough = (
        rough_value
        + (mid - 0.5) * 0.18
        + (fine - 0.5) * 0.085)

    rough = s.lerp(oxide, rough, 0.754)

    normal = s.bump(
        fine * 0.16 + pits * 0.13
        + oxide * 0.22 + oxide * mid * 0.19,
        0.36, 0.00072,
        label='Dull pitted hardware')

    return s.finish(color, metal, rough, normal)


for drum in drums:
    drum['material'] = drum_surface(drum)


STEEL = fitting_surface(
    'OilDrums | Dull worn zinc',
    (0.055, 0.061, 0.057),
    (0.187, 0.193, 0.176),
    0.64, 0.557, 0.71)

DARK_STEEL = fitting_surface(
    'OilDrums | Oxidized bung threads',
    (0.010, 0.011, 0.009),
    (0.059, 0.055, 0.041),
    0.42, 0.567, 0.67, True)

SLOT = fitting_surface(
    'OilDrums | Rust and dirt in bung slots',
    (0.005, 0.005, 0.003),
    (0.036, 0.027, 0.016),
    0.18, 0.631, 0.78, True)

PUMP_STEEL = fitting_surface(
    'OilDrums | Rubbed pump tube',
    (0.078, 0.087, 0.081),
    (0.261, 0.274, 0.249),
    0.75, 0.431, 0.49)

BORE = fitting_surface(
    'OilDrums | Oily bore',
    (0.0018, 0.0022, 0.0018),
    (0.015, 0.013, 0.008),
    0.17, 0.288, 0.10)


# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

def add_vertex(point):
    px, py, pz = (float(v) for v in point)

    if abs(pz - FLOOR) <= EPS:
        pz = FOOT_Z

    vertices.append((px, py, pz))
    return len(vertices) - 1


def add_face(indices, material, detail=1.0, smooth=False, normals=None):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_details.append(float(detail))
    face_smooth.append(bool(smooth))

    if normals is None:
        loop_normals.extend([(0.0, 0.0, 0.0)] * len(indices))
    else:
        loop_normals.extend(tuple(n) for n in normals)


def unit(v, fallback=(0.0, 0.0, 1.0)):
    if v.length_squared < 1.0e-18:
        return V(fallback)
    return v.normalized()


def ring(cx, cy, z, radius, count, phase=0.0):
    return [
        V((
            cx + radius * cos(phase + tau * i / count),
            cy + radius * sin(phase + tau * i / count),
            z))
        for i in range(count)
    ]


def strip_normals(rings, hard_rings=None):
    hard_rings = set() if hard_rings is None else set(hard_rings)

    count = len(rings[0])
    last = len(rings) - 1
    result = []

    for j in range(last):
        strip = []

        for k in (j, j + 1):
            row = []

            for i in range(count):
                point = rings[k][i]
                left = rings[k][(i - 1) % count]
                right = rings[k][(i + 1) % count]

                around = unit(point - left) + unit(right - point)

                if k == 0 or k == last or k in hard_rings:
                    meridian = rings[j + 1][i] - rings[j][i]
                else:
                    prev = point - rings[k - 1][i]
                    nex = rings[k + 1][i] - point
                    meridian = unit(prev) + unit(nex)

                row.append(unit(around.cross(meridian)))

            strip.append(row)

        result.append(strip)

    return result


def skin(rings, material, smooth=True, hard_rings=None,
         custom_rows=None, strip_materials=None,
         strip_details=None, first_material=None,
         last_material=None, first_detail=0.2,
         last_detail=1.0, cap_bottom=True):

    count = len(rings[0])

    assert len(rings) >= 2
    assert all(len(row) == count for row in rings)

    if strip_materials is not None:
        assert len(strip_materials) == len(rings) - 1

    if strip_details is not None:
        assert len(strip_details) == len(rings) - 1

    ids = [[add_vertex(p) for p in row] for row in rings]

    if first_material is None:
        first_material = material

    if last_material is None:
        last_material = material

    if cap_bottom:
        add_face(
            tuple(reversed(ids[0])),
            first_material,
            first_detail)

    normals = None

    if smooth and custom_rows is None:
        normals = strip_normals(rings, hard_rings)

    for j in range(len(rings) - 1):
        mat = (
            material if strip_materials is None
            else strip_materials[j])

        detail = (
            1.0 if strip_details is None
            else strip_details[j])

        for i in range(count):
            k = (i + 1) % count

            indices = (
                ids[j][i],
                ids[j][k],
                ids[j + 1][k],
                ids[j + 1][i])

            ns = None

            if custom_rows is not None:
                ns = (
                    custom_rows[j][i],
                    custom_rows[j][k],
                    custom_rows[j + 1][k],
                    custom_rows[j + 1][i])

            elif smooth:
                ns = (
                    normals[j][0][i],
                    normals[j][0][k],
                    normals[j][1][k],
                    normals[j][1][i])

            d = detail(i, count) if callable(detail) else detail
            add_face(indices, mat, d, smooth, ns)

    add_face(ids[-1], last_material, last_detail)


# ---------------------------------------------------------------------------
# Individual shell deformation
# ---------------------------------------------------------------------------

def angle_delta(a, b):
    return math.atan2(sin(a - b), cos(a - b))


def gaussian(a, center, width):
    d = angle_delta(a, center) / width
    return exp(-0.5 * d * d)


def z_gaussian(z, center, width):
    d = (z - center) / width
    return exp(-0.5 * d * d)


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def blue_center(z):
    return BLUE_CREASE + 1.337 * (z - 1.106)


def grey_bend(a):
    facing = cos(angle_delta(a, GREY_PRESS))
    kick_facing = cos(angle_delta(a, GREY_PRESS + 0.54))

    return (
        -0.0190 * smoothstep(0.778, 0.999, facing)
        + 0.0040 * smoothstep(0.965, 0.999, kick_facing))


def chime_damage(a, z, kind, radius):
    radial = 0.0
    vertical = 0.0

    if z >= 1.498:
        weight = smoothstep(1.498, 1.519, z)

        impacts = (
            (
                (-0.57, 0.128, 0.0064, 0.0045),
                (2.46, 0.170, 0.0045, 0.0034),
                (-2.05, 0.141, 0.0034, 0.0027)
            ),
            (
                (-2.58, 0.151, 0.0056, 0.0047),
                (0.64, 0.122, 0.0049, 0.0033),
                (-1.17, 0.181, 0.0032, 0.0022)
            ),
            (
                (-0.83, 0.137, 0.0053, 0.0041),
                (2.86, 0.151, 0.0048, 0.0038),
                (-2.37, 0.136, 0.0038, 0.0026)
            )
        )[kind]

        for center, width, depth, drop in impacts:
            g = gaussian(a, center, width)
            radial -= depth * g * weight
            vertical -= drop * g * weight

        radial += (
            0.00047 * sin(4.0 * a + 1.6 * kind)
            + 0.00028 * cos(7.0 * a - 0.8 * kind)
        ) * weight

    if z <= 0.681:
        weight = 1.0 - smoothstep(0.667, 0.681, z)
        lift = smoothstep(FOOT_Z, 0.662, z)

        if kind == 1:
            da = angle_delta(a, BLACK_IMPACT)
            facing = cos(da)

            if facing > 0.81:
                plane_distance = (
                    0.2645
                    + 0.0012 * smoothstep(FOOT_Z, 0.663, z))

                clipped_radius = plane_distance / facing

                if clipped_radius < radius:
                    radial -= (radius - clipped_radius) * weight

            vertical += (
                0.0057 * gaussian(a, BLACK_IMPACT, 0.33)
                + 0.0023 * gaussian(a, -1.66, 0.12)
            ) * weight * lift

            radial -= (
                0.0053 * gaussian(a, 1.39, 0.16)
            ) * weight

        elif kind == 0:
            radial -= (
                0.0069 * gaussian(a, 2.34, 0.17)
                + 0.0041 * gaussian(a, -0.54, 0.14)
            ) * weight

            vertical += (
                0.0028 * gaussian(a, 2.34, 0.19)
            ) * weight * lift

        else:
            radial -= (
                0.0063 * gaussian(a, -2.72, 0.14)
                + 0.0047 * gaussian(a, 0.43, 0.17)
            ) * weight

            vertical += (
                0.0032 * gaussian(a, -2.72, 0.15)
            ) * weight * lift

    return radial, vertical


def drum_deformation(a, z, kind, seed):
    regularity = (
        0.00062 * sin(3.0 * a + seed + z * 2.2)
        + 0.00039 * cos(5.0 * a - seed * 1.7 + z * 4.1)
        + 0.00021 * sin(9.0 * a + seed * 2.8 - z * 5.3))

    if kind == 0:
        center = GREY_PRESS + (z - 1.18) * 0.41
        da = angle_delta(a, center)

        broad_panel = exp(-((abs(da) / 0.60) ** 3.7))
        vertical = exp(-((abs(z - 1.184) / 0.178) ** 2.65))

        facing = max(0.001, cos(da))
        chord = min(0.0, 0.2583 / facing - 0.2845)

        dent = (
            -0.0147 * broad_panel * vertical
            + 0.46 * chord * vertical
            - 0.0038
            * gaussian(a, center - 0.23, 0.142)
            * z_gaussian(z, 1.246, 0.081)
            + 0.0034
            * gaussian(a, center + 0.54, 0.105)
            * z_gaussian(z, 1.185, 0.134)
            + 0.0023
            * gaussian(a, center - 0.575, 0.118)
            * z_gaussian(z, 1.193, 0.125)
            - 0.0108
            * gaussian(a, 2.19, 0.235)
            * z_gaussian(z, 0.949, 0.107)
            - 0.0057
            * gaussian(a, -2.34, 0.18)
            * z_gaussian(z, 1.286, 0.064))

    elif kind == 1:
        dent = (
            -0.0225
            * gaussian(a, -2.28 - (z - 1.399) * 1.20, 0.259)
            * z_gaussian(z, 1.402, 0.074)
            - 0.0101
            * gaussian(a, -0.63, 0.215)
            * z_gaussian(z, 0.943, 0.135)
            - 0.0095
            * gaussian(a, 1.77, 0.29)
            * z_gaussian(z, 1.277, 0.087)
            + 0.0028
            * gaussian(a, -2.67, 0.16)
            * z_gaussian(z, 1.393, 0.088)
            - 0.0084
            * gaussian(a, BLACK_IMPACT, 0.375)
            * z_gaussian(z, 0.718, 0.094))

    else:
        center = blue_center(z)
        d = angle_delta(a, center)

        envelope = exp(
            -((abs(z - 1.106) / 0.121) ** 3.45))

        broad_press = exp(
            -((abs(d + 0.071) / 0.385) ** 2.2))

        narrow_fold = exp(
            -0.5 * (d / 0.070) ** 2)

        dent = (
            -0.0089 * broad_press * envelope
            - 0.0201 * narrow_fold * envelope
            - 0.0057
            * gaussian(a, center - 0.194, 0.101)
            * z_gaussian(z, 1.064, 0.065)
            + 0.0053
            * gaussian(a, center + 0.162, 0.068)
            * z_gaussian(z, 1.116, 0.087)
            + 0.0027
            * gaussian(a, center - 0.398, 0.093)
            * z_gaussian(z, 1.084, 0.081)
            - 0.0093
            * gaussian(a, -2.59, 0.23)
            * z_gaussian(z, 1.270, 0.074)
            - 0.0069
            * gaussian(a, 0.47, 0.22)
            * z_gaussian(z, 0.948, 0.125))

    fade = smoothstep(0.669, 0.709, z)
    fade *= 1.0 - smoothstep(1.466, 1.510, z)

    return (
        regularity * (0.29 + 0.71 * fade)
        + max(-0.0294, dent) * fade)


def sample_angle(drum, i, z):
    # Every circumference has 32 evenly spaced samples.
    # The blue panel rings follow its diagonal compression fold.
    a = drum['phase'] + tau * i / 32.0

    if drum['kind'] == 2:
        twist = 1.337 * max(-0.090, min(0.086, z - 1.106))
        a += twist

    return a


def shell_point(drum, a, radius, z, zone):
    cx, cy = drum['center']
    kind = drum['kind']
    seed = drum['seed']

    dz = 0.0

    if kind == 0:
        if zone == 'grey_panel':
            dz = (
                0.0068 * sin(3.0 * a + 0.16)
                - 0.0075 * gaussian(a, GREY_PRESS, 0.48))

        elif zone == 'upper_hoop':
            dz = grey_bend(a)

    elif kind == 1 and zone == 'black_panel':
        dz = 0.0100 * sin(2.0 * a - 0.34)

    elif kind == 2 and zone == 'blue_panel':
        dz = (
            0.0064 * sin(2.0 * a + 0.53)
            + 0.0025 * sin(5.0 * a + 1.1)
            + 0.0020 * gaussian(a, BLUE_CREASE, 0.25))

    rr = radius + drum_deformation(a, z + dz, kind, seed)

    dr, edge_dz = chime_damage(a, z, kind, radius)

    if zone == 'lid':
        rr = radius + 0.00025 * sin(3.0 * a + seed)
        final_z = LID

    else:
        rr += dr
        final_z = max(FOOT_Z, z + dz + edge_dz)

        if zone == 'contact':
            final_z = FOOT_Z

    return V((
        cx + rr * cos(a),
        cy + rr * sin(a),
        final_z))


def shell_normals(drum, profile, angles, rings):
    count = 32
    last = len(profile) - 1
    rows = []

    for j, (radius, z, zone) in enumerate(profile):
        row = []

        for i in range(count):
            a = angles[j][i]
            point = rings[j][i]

            angular_step = 0.006

            left = shell_point(
                drum, a - angular_step, radius, z, zone)

            right = shell_point(
                drum, a + angular_step, radius, z, zone)

            around = unit(right - left)

            if j == 0:
                meridian = V((cos(a), sin(a), 0.28))

            elif j == last:
                meridian = V((-cos(a), -sin(a), 0.0))

            else:
                r0, z0, zone0 = profile[j - 1]
                r1, z1, zone1 = profile[j + 1]

                previous = shell_point(drum, a, r0, z0, zone0)
                following = shell_point(drum, a, r1, z1, zone1)

                prev = point - previous
                nex = following - point
                prev_t = unit(prev)
                next_t = unit(nex)

                if zone in {'blue_panel', 'grey_panel', 'black_panel'}:
                    step = 0.0035

                    r_before = drum_deformation(
                        a, point.z - step, drum['kind'], drum['seed'])

                    r_after = drum_deformation(
                        a, point.z + step, drum['kind'], drum['seed'])

                    slope = (r_after - r_before) / (2.0 * step)

                    analytic_t = unit(V((
                        slope * cos(a),
                        slope * sin(a),
                        1.0)))

                    meridian = unit(
                        analytic_t * 0.59
                        + unit(prev_t + next_t) * 0.41)

                elif prev.length > 0.038 and nex.length < 0.030:
                    meridian = prev_t * 0.95 + next_t * 0.05

                elif nex.length > 0.038 and prev.length < 0.030:
                    meridian = prev_t * 0.05 + next_t * 0.95

                else:
                    meridian = prev_t + next_t

            normal = unit(around.cross(meridian))

            if zone == 'blue_panel':
                left_index = (i - 1) % count
                right_index = (i + 1) % count

                around_mesh = unit(
                    unit(point - rings[j][left_index])
                    + unit(rings[j][right_index] - point))

                geometric = unit(around_mesh.cross(meridian))

                normal = unit(
                    normal * 0.73 + geometric * 0.27)

            row.append(normal)

        rows.append(row)

    return rows


def build_drum(drum):
    cx, cy = drum['center']
    kind = drum['kind']
    count = 32

    # The dock-contact circumference is the lower boundary.
    # The three hidden underside discs are deliberately omitted.
    profile = [
        (0.2840, FOOT_Z, 'contact'),
        (0.2900, 0.6590, 'bottom_roll'),
        (0.2900, 0.6680, 'bottom_roll'),
        (0.2845, 0.6740, 'wall'),

        (0.2845, 0.9190, 'lower_hoop'),
        (0.2950, 0.9295, 'lower_hoop'),
        (0.2998, 0.9400, 'lower_hoop'),
        (0.2950, 0.9505, 'lower_hoop'),
        (0.2845, 0.9610, 'lower_hoop')
    ]

    if kind == 0:
        profile.append((0.2845, 1.1240, 'grey_panel'))

    elif kind == 2:
        profile.extend([
            (0.2845, 1.0160, 'blue_panel'),
            (0.2845, 1.1060, 'blue_panel'),
            (0.2845, 1.1920, 'blue_panel')
        ])

    profile.extend([
        (0.2845, 1.2590, 'upper_hoop'),
        (0.2950, 1.2695, 'upper_hoop'),
        (0.2998, 1.2800, 'upper_hoop'),
        (0.2950, 1.2905, 'upper_hoop'),
        (0.2845, 1.3010, 'upper_hoop')
    ])

    if kind == 1:
        profile.append((0.2845, 1.4000, 'black_panel'))

    profile.extend([
        (0.2845, 1.5010, 'wall'),
        (0.2892, 1.5060, 'top_roll'),
        (0.2897, 1.5190, 'top_roll'),
        (0.2855, 1.5245, 'top_roll'),
        (0.2785, TOP, 'top_roll'),
        (0.2740, 1.5210, 'top_roll'),
        (0.2730, 1.5100, 'top_roll'),
        (0.2660, LID, 'lid')
    ])

    rings = []
    angles = []

    for radius, z, zone in profile:
        row_angles = [
            sample_angle(drum, i, z)
            for i in range(count)
        ]

        points = [
            shell_point(drum, a, radius, z, zone)
            for a in row_angles
        ]

        angles.append(row_angles)
        rings.append(points)

    normals = shell_normals(drum, profile, angles, rings)

    def side_weight(i, n):
        a0 = angles[6][i]
        a1 = angles[6][(i + 1) % n]
        a = a0 + 0.5 * angle_delta(a1, a0)

        nx, ny = cos(a), sin(a)
        weight = 1.0

        for other in drums:
            if other is drum:
                continue

            ox, oy = other['center']
            vx, vy = ox - cx, oy - cy
            d = sqrt(vx * vx + vy * vy)
            facing = (nx * vx + ny * vy) / d

            if facing > 0.91:
                weight = min(weight, 0.30)
            elif facing > 0.72:
                weight = min(weight, 0.50)

        return weight

    details = []

    for j in range(len(profile) - 1):
        zm = 0.5 * (profile[j][1] + profile[j + 1][1])

        if j == 0:
            details.append(0.28)
        elif zm < 0.675:
            details.append(0.50)
        elif zm > 1.500:
            details.append(1.0)
        else:
            details.append(side_weight)

    skin(
        rings,
        drum['material'],
        smooth=True,
        custom_rows=normals,
        strip_details=details,
        last_detail=1.0,
        cap_bottom=False)


# ---------------------------------------------------------------------------
# Low pressed bosses, twenty-sided screw plugs and fixed pump stub
# ---------------------------------------------------------------------------

def polygon_part(cx, cy, profile, count, phase, material,
                 smooth=False, hard_rings=None,
                 strip_materials=None, last_material=None,
                 detail=1.0):

    rings = [
        ring(cx, cy, z, r, count, phase)
        for r, z in profile
    ]

    skin(
        rings,
        material,
        smooth=smooth,
        hard_rings=hard_rings,
        strip_materials=strip_materials,
        strip_details=[detail] * (len(rings) - 1),
        last_material=last_material,
        first_detail=0.18,
        last_detail=detail)


def make_crossbar(cx, cy, angle):
    u = V((cos(angle), sin(angle), 0.0))
    v = V((-sin(angle), cos(angle), 0.0))
    center = V((cx, cy, 0.0))

    rows = []

    for z, half_length, half_width in (
            (1.5042, 0.0228, 0.0048),
            (1.5085, 0.0240, 0.0039)):

        rows.append([
            center + u * a + v * b + V((0.0, 0.0, z))
            for a, b in (
                (-half_length, -half_width),
                (half_length, -half_width),
                (half_length, half_width),
                (-half_length, half_width))
        ])

    skin(
        rows,
        DARK_STEEL,
        smooth=False,
        first_detail=0.18,
        last_material=STEEL)


def make_large_plug(cx, cy, angle, material):
    # The top of the recessed screw is 6 mm above the surrounding head.
    polygon_part(
        cx, cy,
        [
            (0.0505, 1.5014),
            (0.0438, 1.5055),
            (0.0343, 1.5055),
            (0.0343, 1.5072),
            (0.0309, 1.5090),
            (0.0240, 1.5090),
            (0.0228, 1.5049)
        ],
        20,
        angle + 0.11,
        STEEL,
        smooth=True,
        hard_rings={1, 2, 3, 4, 5},
        strip_materials=[
            material,
            DARK_STEEL,
            DARK_STEEL,
            STEEL,
            STEEL,
            SLOT],
        last_material=SLOT)

    make_crossbar(cx, cy, angle + 0.43)


def make_small_plug(cx, cy, angle, material):
    polygon_part(
        cx, cy,
        [
            (0.0302, 1.5014),
            (0.0246, 1.5053),
            (0.0198, 1.5053),
            (0.0198, 1.5070),
            (0.0165, 1.5084)
        ],
        20,
        angle + 0.29,
        STEEL,
        smooth=True,
        hard_rings={1, 2, 3},
        strip_materials=[
            material,
            DARK_STEEL,
            SLOT,
            STEEL],
        last_material=STEEL)

    # Shallow square wrench drive seated into the round vent screw.
    polygon_part(
        cx, cy,
        [
            (0.0115, 1.5075),
            (0.0115, 1.5104),
            (0.0094, 1.5115)
        ],
        4,
        angle + 0.52,
        DARK_STEEL,
        strip_materials=[DARK_STEEL, STEEL],
        last_material=STEEL)


def make_pump(cx, cy, angle, material):
    polygon_part(
        cx, cy,
        [
            (0.0505, 1.5013),
            (0.0438, 1.5055),
            (0.0340, 1.5055),
            (0.0340, 1.5098),
            (0.0280, 1.5123)
        ],
        20,
        angle + 0.21,
        DARK_STEEL,
        smooth=True,
        hard_rings={1, 2, 3},
        strip_materials=[
            material,
            DARK_STEEL,
            DARK_STEEL,
            STEEL],
        last_material=STEEL)

    direction_angle = -0.955

    forward = V((
        cos(direction_angle),
        sin(direction_angle),
        0.0))

    sideways = V((
        -sin(direction_angle),
        cos(direction_angle),
        0.0))

    up = V((0.0, 0.0, 1.0))
    origin = V((cx, cy, 1.5160))

    bend_radius = 0.0220
    tube_radius = 0.0116
    bore_radius = 0.0090
    sides = 10

    def pipe_ring(center, bend, radius):
        radial = forward * cos(bend) - up * sin(bend)

        return [
            center + radius * (
                radial * cos(tau * i / sides + pi / sides)
                + sideways * sin(tau * i / sides + pi / sides))
            for i in range(sides)
        ]

    rings = [
        pipe_ring(
            origin - up * 0.0060, 0.0, tube_radius),
        pipe_ring(
            origin, 0.0, tube_radius)
    ]

    for bend in (pi / 4.0, pi / 2.0):
        center = (
            origin
            + forward * (bend_radius * (1.0 - cos(bend)))
            + up * (bend_radius * sin(bend)))

        rings.append(pipe_ring(center, bend, tube_radius))

    tip = origin + forward * 0.104 + up * bend_radius

    rings.append(pipe_ring(tip, pi / 2.0, tube_radius))
    rings.append(pipe_ring(tip, pi / 2.0, bore_radius))

    rings.append(pipe_ring(
        tip - forward * 0.058,
        pi / 2.0,
        bore_radius))

    skin(
        rings,
        PUMP_STEEL,
        smooth=True,
        hard_rings={4, 5},
        strip_materials=[
            DARK_STEEL,
            PUMP_STEEL,
            PUMP_STEEL,
            PUMP_STEEL,
            STEEL,
            BORE],
        strip_details=[
            1.0, 1.0, 1.0, 1.0, 1.0, 0.65],
        first_material=DARK_STEEL,
        last_material=BORE,
        first_detail=0.15,
        last_detail=0.25)


# ---------------------------------------------------------------------------
# Assemble all stationary geometry in the original coordinate system
# ---------------------------------------------------------------------------

for drum in drums:
    build_drum(drum)

    cx, cy = drum['center']
    angle = drum['angle']
    small_angle = angle + pi + 0.075

    bx = cx + 0.194 * cos(angle)
    by = cy + 0.194 * sin(angle)

    sx = cx + 0.207 * cos(small_angle)
    sy = cy + 0.207 * sin(small_angle)

    if drum['kind'] == 2:
        make_pump(bx, by, angle, drum['material'])
    else:
        make_large_plug(bx, by, angle, drum['material'])

    make_small_plug(sx, sy, small_angle, drum['material'])


# ---------------------------------------------------------------------------
# Final mesh and validation
#
# Three 32-sided drum shells                      4442 triangles
# Two 20-sided recessed large plugs                576 triangles
# Three 20-sided vent plugs and wrench drives       648 triangles
# Pump collar and thick-walled outlet              332 triangles
# Total                                           5998 triangles
# ---------------------------------------------------------------------------

triangle_count = sum(len(face) - 2 for face in faces)

assert triangle_count == 5998, (
    "Unexpected triangle count: %d" % triangle_count)

assert triangle_count <= 6000
assert len(loop_normals) == sum(len(face) for face in faces)
assert len(face_materials) == len(faces)
assert len(face_details) == len(faces)
assert len(face_smooth) == len(faces)

lowest_z = min(v[2] for v in vertices)

assert abs(lowest_z - FLOOR) <= EPS
assert all(v[2] >= FOOT_Z - EPS for v in vertices)

mesh = bpy.data.meshes.new('OilDrums')
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_materials[i]
    polygon.use_smooth = face_smooth[i]

detail = mesh.attributes.new(
    name='detail',
    type='FLOAT',
    domain='FACE')

detail.data.foreach_set('value', face_details)

mesh.update()
mesh.normals_split_custom_set(loop_normals)
mesh.update()

check = bmesh.new()

try:
    check.from_mesh(mesh)
    check.normal_update()

    boundary_edges = [
        edge for edge in check.edges
        if edge.is_boundary
    ]

    # Only the three omitted floor-contact discs may have boundary edges.
    assert len(boundary_edges) == 96, (
        "Unexpected boundary edge count: %d" % len(boundary_edges))

    assert all(
        abs(v.co.z - FLOOR) <= EPS
        for edge in boundary_edges
        for v in edge.verts), (
        "An exposed opening was detected above the dock")

    assert all(
        edge.is_manifold or edge.is_boundary
        for edge in check.edges), (
        "Invalid non-manifold edge")

    assert all(
        edge.is_contiguous
        for edge in check.edges
        if edge.is_manifold), (
        "Inconsistent face winding")

    assert all(
        face.calc_area() > 1.0e-12
        for face in check.faces), (
        "Degenerate face detected")

    # A reference point on the floor gives the same signed volume
    # as a temporary planar closing disc for each drum shell.
    remaining = set(check.faces)
    open_shells = 0

    while remaining:
        first = remaining.pop()
        pending = [first]
        component = [first]

        while pending:
            current = pending.pop()

            for edge in current.edges:
                for neighbor in edge.link_faces:
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        pending.append(neighbor)
                        component.append(neighbor)

        component_boundary = {
            edge
            for face in component
            for edge in face.edges
            if edge.is_boundary
        }

        if component_boundary:
            open_shells += 1

            assert len(component_boundary) == 32

            reference = next(
                iter(component_boundary)).verts[0].co.copy()

        else:
            reference = component[0].verts[0].co.copy()

        signed_volume = 0.0

        for face in component:
            points = [v.co - reference for v in face.verts]
            p0 = points[0]

            for i in range(1, len(points) - 1):
                signed_volume += (
                    p0.dot(points[i].cross(points[i + 1]))
                    / 6.0)

        assert signed_volume > 1.0e-12, (
            "Incorrect outward orientation")

    assert open_shells == 3

finally:
    check.free()

mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangle_count
assert len(mesh.loop_triangles) <= 6000

mesh_floor = min(vertex.co.z for vertex in mesh.vertices)

assert abs(mesh_floor - FLOOR) <= EPS, (
    "Incorrect dock contact: %.9f" % mesh_floor)

obj = bpy.data.objects.new('OilDrums', mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-1.64, 1.04, 1.2), (1.64, 6.64, 2.7), 1), ((-1.64, -6.64, 1.2), (1.64, -1.04, 2.7), 1), ((1.04, -0.64, 1.2), (6.64, 0.64, 2.7), 1), ((-6.64, -0.64, 1.2), (-1.04, 0.64, 2.7), 1), ((-2.64, -2.64, 6.5), (2.64, 2.64, 8), 0.7)]
