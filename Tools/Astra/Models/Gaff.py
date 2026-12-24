import bpy
import math
import random
from mathutils import Vector

random.seed(42871)

# GAFF
# All dimensions in metres. The after-hand centre is the local datum.
# The hook hangs below that datum, with its point facing +Y.
# Intended for a single 512 x 512 bake, with >= 60% atlas occupancy.
# UV generation and packing are left to the downstream baking pipeline.
# Geometry budget: 428 shaft + 222 hook + 48 fastener = 698 triangles.

PI = math.pi
TAU = 2.0 * PI


# ---------------------------------------------------------------------
# Procedural surface construction
# ---------------------------------------------------------------------

class Surface:
    def __init__(self, name, preview, metallic, roughness):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)
        self.mat.metallic = metallic
        self.mat.roughness = roughness

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.rows = {}

        self.output = self.node("ShaderNodeOutputMaterial", 14)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 13)
        self.links.new(self.bsdf.outputs["BSDF"],
                       self.output.inputs["Surface"])

        coords = self.node("ShaderNodeTexCoord", 0)
        self.position = coords.outputs["Object"]

        separate = self.node("ShaderNodeSeparateXYZ", 1)
        self.connect(self.position, separate.inputs[0])
        self.x = separate.outputs["X"]
        self.y = separate.outputs["Y"]
        self.z = separate.outputs["Z"]

        self.default_metal = metallic
        self.default_rough = roughness

    def node(self, kind, column):
        n = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        n.location = (column * 255 - 2100, 700 - row * 245)
        self.rows[column] = row + 1
        return n

    def connect(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            socket.default_value = value

    def math(self, op, a, b=None, col=5):
        n = self.node("ShaderNodeMath", col)
        n.operation = op
        self.connect(a, n.inputs[0])
        if b is not None:
            self.connect(b, n.inputs[1])
        return n.outputs[0]

    def add(self, a, b, col=5):
        return self.math('ADD', a, b, col)

    def sub(self, a, b, col=5):
        return self.math('SUBTRACT', a, b, col)

    def mul(self, a, b, col=6):
        return self.math('MULTIPLY', a, b, col)

    def absolute(self, a):
        return self.math('ABSOLUTE', a, col=4)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b, 5)

    def remap(self, value, lo, hi, out_lo=0.0, out_hi=1.0, col=7):
        n = self.node("ShaderNodeMapRange", col)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.connect(value, n.inputs["Value"])
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = out_lo
        n.inputs["To Max"].default_value = out_hi
        return n.outputs[0]

    def mix(self, factor, a, b, col=9):
        n = self.node("ShaderNodeMix", col)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.connect(factor, n.inputs[0])
        self.connect(a, n.inputs[6])
        self.connect(b, n.inputs[7])
        return n.outputs[2]

    def noise(self, scales, detail=1.2, roughness=0.43,
              distortion=0.0, offset=None):
        vector = self.position

        if offset is not None:
            shift = self.node("ShaderNodeVectorMath", 1)
            shift.operation = 'ADD'
            self.connect(vector, shift.inputs[0])
            shift.inputs[1].default_value = offset
            vector = shift.outputs[0]

        mapping = self.node("ShaderNodeVectorMath", 2)
        mapping.operation = 'MULTIPLY'
        self.connect(vector, mapping.inputs[0])
        mapping.inputs[1].default_value = scales

        n = self.node("ShaderNodeTexNoise", 3)
        n.noise_dimensions = '3D'
        self.connect(mapping.outputs[0], n.inputs["Vector"])
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def distance(self, point):
        n = self.node("ShaderNodeVectorMath", 3)
        n.operation = 'DISTANCE'
        self.connect(self.position, n.inputs[0])
        n.inputs[1].default_value = point
        return n.outputs["Value"]

    def edge_distance(self, positions):
        distances = [
            self.absolute(self.sub(self.y, p, 3))
            for p in positions
        ]
        result = distances[0]
        for d in distances[1:]:
            result = self.minimum(result, d)
        return result

    def winding(self, pitch, wander, breakup):
        # A continuous, irregular cloth overlap in the material.
        # The changing pitch and broken contrast suppress regular bands.
        angle = self.math('ARCTAN2', self.z, self.x, 3)
        axial = self.mul(self.y, TAU / pitch, 3)
        phase = self.add(angle, axial, 4)
        phase = self.add(phase, self.mul(wander, 6.1, 4), 5)
        phase = self.add(phase, self.mul(breakup, 1.55, 4), 6)
        wave = self.math('COSINE', phase, col=7)
        return self.remap(wave, 0.04, 0.99, col=8)

    def finish(self, color, roughness=None, metallic=None,
               height=None, strength=0.2, distance=0.0002):
        if roughness is None:
            roughness = self.default_rough
        if metallic is None:
            metallic = self.default_metal

        self.connect(color, self.bsdf.inputs["Base Color"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])
        self.connect(metallic, self.bsdf.inputs["Metallic"])

        if height is not None:
            n = self.node("ShaderNodeBump", 12)
            n.inputs["Strength"].default_value = strength
            n.inputs["Distance"].default_value = distance
            self.connect(height, n.inputs["Height"])
            self.connect(n.outputs["Normal"], self.bsdf.inputs["Normal"])

        return self.mat


# ---------------------------------------------------------------------
# Weathered ash pole
# ---------------------------------------------------------------------

def make_ash():
    s = Surface("Gaff | Salt-weathered ash",
                (0.285, 0.204, 0.119), 0.0, 0.52)

    grain = s.noise((108.0, 4.7, 96.0), 1.3, 0.42, 0.14)
    growth = s.noise((43.0, 2.9, 51.0), 1.5, 0.43, 0.19,
                     (0.125, 0.74, -0.092))
    weather = s.noise((23.0, 4.1, 29.0), 1.8, 0.46, 0.21,
                      (-0.38, 0.15, 0.18))
    abrasion = s.noise((83.0, 15.0, 71.0), 0.85, 0.38, 0.18,
                       (0.037, 0.27, 0.054))
    deposits = s.noise((54.0, 37.0, 48.0), 1.1, 0.42, 0.12,
                       (0.12, -0.32, -0.08))

    fibres = s.remap(grain, 0.27, 0.73)
    wood = s.mix(fibres,
                 (0.140, 0.086, 0.041),
                 (0.379, 0.270, 0.145), 8)
    pale_growth = s.remap(growth, 0.32, 0.72, 0.05, 0.49)
    wood = s.mix(pale_growth, wood, (0.369, 0.301, 0.200), 9)

    bleach = s.remap(weather, 0.34, 0.69, 0.05, 0.67)
    wood = s.mix(bleach, wood, (0.332, 0.310, 0.258), 9)

    # Broad, feathered areas of worn varnish and exposed fibres.
    rub = s.remap(abrasion, 0.47, 0.71)
    rub = s.mul(rub, s.remap(growth, 0.26, 0.61, 0.12, 0.66))
    wood = s.mix(rub, wood, (0.435, 0.348, 0.227), 10)

    edges = s.edge_distance((0.207, 0.140, -0.140,
                             -0.650, -0.950, -1.820))
    dirty_edge = s.remap(edges, 0.000, 0.034, 1.0, 0.0)
    dirty_edge = s.mul(dirty_edge,
                       s.remap(deposits, 0.24, 0.69, 0.26, 0.85))
    wood = s.mix(dirty_edge, wood, (0.075, 0.058, 0.036), 10)

    salt = s.mul(s.remap(edges, 0.001, 0.017, 1.0, 0.0),
                 s.remap(deposits, 0.45, 0.72, 0.0, 0.55))
    wood = s.mix(salt, wood, (0.530, 0.505, 0.422), 11)

    rough = s.remap(weather, 0.25, 0.74, 0.39, 0.64)
    rough = s.add(rough, s.mul(rub, 0.075), 10)
    rough = s.sub(rough, s.mul(dirty_edge, 0.105), 11)

    height = s.add(s.mul(grain, 0.66), s.mul(growth, 0.26), 9)
    height = s.add(height, s.mul(salt, 0.24), 10)

    return s.finish(wood, rough, height=height,
                    strength=0.33, distance=0.00032)


# ---------------------------------------------------------------------
# Hand-wound black cloth grips
# ---------------------------------------------------------------------

def make_tape():
    s = Surface("Gaff | Worn black cloth tape",
                (0.023, 0.025, 0.025), 0.0, 0.67)

    cloth = s.noise((105.0, 66.0, 94.0), 1.1, 0.42, 0.12)
    wear = s.noise((31.0, 12.0, 37.0), 1.5, 0.44, 0.21,
                   (-0.37, 0.15, 0.235))
    wander = s.noise((16.0, 6.3, 18.0), 1.0, 0.39, 0.14,
                     (0.51, -0.24, 0.19))
    torn = s.noise((86.0, 26.0, 81.0), 1.0, 0.43, 0.26,
                   (0.18, 0.22, -0.12))

    winding = s.winding(0.0295, wander, torn)
    overlap = s.mul(winding, s.remap(wear, 0.29, 0.71, 0.08, 0.72))

    base = s.mix(s.remap(cloth, 0.25, 0.73),
                 (0.007, 0.009, 0.010),
                 (0.034, 0.037, 0.036), 8)
    base = s.mix(s.mul(overlap, 0.59), base,
                 (0.006, 0.007, 0.007), 9)

    edge = s.edge_distance((0.140, -0.140, -0.650, -0.950))
    ragged = s.add(edge, s.mul(s.sub(torn, 0.5), 0.025), 7)
    fray = s.remap(ragged, -0.001, 0.013, 1.0, 0.0)
    fray = s.mul(fray, s.remap(cloth, 0.24, 0.69, 0.17, 0.84))

    # The middle of each grip is compressed and greasy from use.
    hand = s.remap(edge, 0.015, 0.098, 0.0, 1.0)
    hand = s.mul(hand, s.remap(wear, 0.21, 0.69, 0.38, 1.0))
    base = s.mix(s.mul(hand, 0.55), base,
                 (0.036, 0.032, 0.025), 10)

    exposed = s.remap(torn, 0.43, 0.71)
    fibres = s.mix(exposed, (0.064, 0.060, 0.049),
                   (0.173, 0.151, 0.109), 9)
    base = s.mix(fray, base, fibres, 11)

    rough = s.remap(cloth, 0.25, 0.76, 0.61, 0.81)
    rough = s.sub(rough, s.mul(hand, 0.245), 10)
    rough = s.add(rough, s.mul(fray, 0.07), 11)

    height = s.add(s.mul(cloth, 0.40), s.mul(overlap, 0.59), 9)
    height = s.add(height, s.mul(fray, 0.36), 10)

    return s.finish(base, rough, height=height,
                    strength=0.48, distance=0.00043)


# ---------------------------------------------------------------------
# Solid rubber butt cap
# ---------------------------------------------------------------------

def make_rubber():
    s = Surface("Gaff | Scuffed hard rubber",
                (0.020, 0.024, 0.024), 0.0, 0.56)

    rubber = s.noise((67.0, 39.0, 72.0), 1.2, 0.44, 0.13)
    scuff = s.noise((37.0, 21.0, 43.0), 1.5, 0.43, 0.28,
                    (0.14, -0.11, 0.28))

    base = s.mix(s.remap(rubber, 0.28, 0.74),
                 (0.008, 0.011, 0.012),
                 (0.036, 0.041, 0.039), 8)

    end = s.remap(s.y, 0.224, 0.249, 0.08, 1.0)
    worn = s.mul(end, s.remap(scuff, 0.32, 0.68, 0.09, 0.79))
    base = s.mix(worn, base, (0.103, 0.100, 0.085), 10)

    seat = s.remap(s.y, 0.207, 0.219, 1.0, 0.0)
    salt = s.mul(seat, s.remap(rubber, 0.40, 0.71, 0.0, 0.52))
    base = s.mix(salt, base, (0.291, 0.287, 0.246), 11)

    rough = s.remap(rubber, 0.27, 0.72, 0.47, 0.65)
    rough = s.add(rough, s.mul(worn, 0.12), 10)

    return s.finish(base, rough, height=rubber,
                    strength=0.21, distance=0.00023)


# ---------------------------------------------------------------------
# Resin-soaked whipping and sealed pole nose
# ---------------------------------------------------------------------

def make_binding():
    s = Surface("Gaff | Tarred whipping and aged epoxy",
                (0.062, 0.041, 0.021), 0.0, 0.36)

    resin = s.noise((54.0, 23.0, 49.0), 1.4, 0.44, 0.22)
    cord = s.noise((92.0, 62.0, 104.0), 1.0, 0.43, 0.11,
                   (0.22, -0.28, 0.045))
    wander = s.noise((18.0, 8.0, 17.0), 1.1, 0.4, 0.17,
                     (-0.27, 0.19, 0.22))
    staining = s.noise((47.0, 34.0, 57.0), 1.3, 0.43, 0.19,
                       (0.093, 0.118, -0.073))

    wrap = s.winding(0.0157, wander, cord)
    contrast = s.remap(resin, 0.31, 0.71, 0.05, 0.57)
    wrapped = s.mul(wrap, contrast)

    base = s.mix(s.remap(resin, 0.25, 0.74),
                 (0.017, 0.014, 0.010),
                 (0.099, 0.062, 0.029), 8)
    base = s.mix(wrapped, base, (0.123, 0.087, 0.043), 9)

    # Resin pools over the cut end and around the emerging steel.
    nose = s.remap(s.y, -1.984, -1.959, 1.0, 0.0)
    epoxy = s.mix(s.remap(staining, 0.28, 0.69),
                  (0.056, 0.030, 0.013),
                  (0.183, 0.109, 0.046), 9)
    base = s.mix(nose, base, epoxy, 10)

    boundary = s.edge_distance((-1.820, -1.9845))
    residue = s.remap(boundary, 0.000, 0.021, 1.0, 0.0)
    residue = s.mul(residue,
                    s.remap(staining, 0.42, 0.73, 0.0, 0.63))
    base = s.mix(residue, base, (0.359, 0.329, 0.252), 11)

    rough = s.remap(resin, 0.25, 0.74, 0.26, 0.47)
    rough = s.sub(rough, s.mul(nose, 0.065), 9)
    rough = s.add(rough, s.mul(residue, 0.28), 10)

    height = s.add(s.mul(cord, 0.28), s.mul(wrapped, 0.79), 9)
    height = s.mul(height, s.remap(s.y, -1.984, -1.960, 0.1, 1.0))
    height = s.add(height, s.mul(residue, 0.26), 10)

    return s.finish(base, rough, height=height,
                    strength=0.37, distance=0.00039)


# ---------------------------------------------------------------------
# Marine stainless hook and peened retaining pin
# ---------------------------------------------------------------------

def make_stainless():
    s = Surface("Gaff | Worked marine stainless",
                (0.454, 0.487, 0.498), 1.0, 0.25)

    steel = s.noise((42.0, 18.0, 47.0), 1.5, 0.41, 0.13)
    lengthwise = s.noise((101.0, 12.0, 96.0), 0.9, 0.40, 0.10,
                         (0.093, 0.054, -0.071))
    crosswise = s.noise((78.0, 80.0, 19.0), 1.0, 0.41, 0.11,
                        (-0.056, 0.129, 0.094))
    oxide = s.noise((62.0, 44.0, 65.0), 1.2, 0.42, 0.21,
                    (0.148, -0.094, 0.186))

    bend = s.remap(s.y, -2.145, -2.097, 1.0, 0.0)
    finish = s.add(s.mul(lengthwise, s.sub(1.0, bend)),
                   s.mul(crosswise, bend), 7)

    metal_color = s.mix(s.remap(steel, 0.26, 0.73),
                        (0.328, 0.362, 0.375),
                        (0.537, 0.563, 0.566), 8)

    burnish = s.remap(finish, 0.32, 0.73, 0.0, 0.34)
    metal_color = s.mix(burnish, metal_color,
                        (0.612, 0.637, 0.642), 9)

    root = s.distance((0.0, -1.9845, -0.009))
    tea_zone = s.remap(root, 0.002, 0.065, 1.0, 0.0)
    pin_zone = s.remap(s.y, -1.950, -1.906, 0.0, 0.78)
    tarnish_zone = s.math('MAXIMUM', tea_zone, pin_zone, 7)
    tea = s.mul(tarnish_zone, s.remap(oxide, 0.28, 0.68, 0.16, 0.89))

    stain_color = s.mix(s.remap(oxide, 0.32, 0.71),
                        (0.108, 0.054, 0.019),
                        (0.278, 0.137, 0.048), 9)
    metal_color = s.mix(tea, metal_color, stain_color, 10)

    root_salt = s.mul(s.remap(root, 0.003, 0.017, 1.0, 0.0),
                      s.remap(oxide, 0.43, 0.72, 0.0, 0.72))
    metal_color = s.mix(root_salt, metal_color,
                        (0.546, 0.521, 0.431), 10)

    # Only the lower, returning leg receives the ground bright point.
    lower_leg = s.remap(s.z, -0.083, -0.057, 1.0, 0.0)
    point = s.mul(lower_leg, s.remap(s.y, -2.067, -2.009))
    metal_color = s.mix(s.mul(point, 0.80), metal_color,
                        (0.603, 0.628, 0.631), 11)

    rough = s.remap(finish, 0.24, 0.76, 0.205, 0.335)
    rough = s.add(rough, s.mul(tea, 0.224), 9)
    rough = s.add(rough, s.mul(root_salt, 0.27), 10)
    rough = s.sub(rough, s.mul(point, 0.112), 11)

    metallic = s.sub(1.0, s.mul(tea, 0.47), 9)
    metallic = s.mul(metallic, s.sub(1.0, s.mul(root_salt, 0.94)), 10)

    height = s.add(s.mul(finish, 0.42), s.mul(tea, 0.32), 9)
    height = s.add(height, s.mul(root_salt, 0.50), 10)

    return s.finish(metal_color, rough, metallic, height,
                    strength=0.24, distance=0.000115)


materials = [
    make_ash(),
    make_tape(),
    make_rubber(),
    make_binding(),
    make_stainless(),
]

ASH, TAPE, RUBBER, BINDING, STEEL = range(5)


# ---------------------------------------------------------------------
# Mesh assembly
# ---------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_normals = []
face_smooth = []


def vertex(co):
    i = len(vertices)
    vertices.append(tuple(co))
    return i


def normalized(v):
    return tuple(Vector(v).normalized())


def face(indices, material, normals=None):
    faces.append(tuple(indices))
    face_materials.append(material)

    if normals is None:
        p0 = Vector(vertices[indices[0]])
        p1 = Vector(vertices[indices[1]])
        p2 = Vector(vertices[indices[2]])
        n = tuple((p1 - p0).cross(p2 - p0).normalized())
        face_normals.append([n] * len(indices))
        face_smooth.append(False)
    else:
        face_normals.append([normalized(n) for n in normals])
        face_smooth.append(True)


def bridge(first, second, material):
    # Ring winding follows the direction of travel along the sweep.
    assert len(first) == len(second)
    count = len(first)

    for i in range(count):
        j = (i + 1) % count
        a, na = first[i]
        b, nb = first[j]
        c, nc = second[j]
        d, nd = second[i]
        face((a, b, c, d), material, (na, nb, nc, nd))


def close_ring(ring, material, reverse=False):
    indices = [item[0] for item in ring]
    if reverse:
        indices.reverse()
    face(indices, material)


# ---------------------------------------------------------------------
# Continuous turned pole, rubber cap, grip lips and bound nose.
# Eighteen twelve-sided rings, including the real bevel geometry.
# ---------------------------------------------------------------------

SHAFT_SIDES = 12

# y, radius, axial normal bias, material of the preceding span,
# optional irregularity of a cloth edge
profiles = [
    ( 0.2500, 0.01380,  2.40, None,    0.0),
    ( 0.2488, 0.01665,  0.95, RUBBER,  0.0),
    ( 0.2460, 0.01780,  0.00, RUBBER,  0.0),
    ( 0.2095, 0.01765, -0.34, RUBBER,  0.0),
    ( 0.2070, 0.01500,  0.00, RUBBER,  0.0),

    ( 0.1400, 0.01500,  0.00, ASH,     0.0),
    ( 0.1383, 0.01635,  0.19, TAPE,    0.00050),
    (-0.1382, 0.01635, -0.19, TAPE,    0.00062),
    (-0.1400, 0.01500,  0.00, TAPE,    0.0),

    (-0.6500, 0.01500,  0.00, ASH,     0.0),
    (-0.6518, 0.01640,  0.19, TAPE,    0.00057),
    (-0.9482, 0.01640, -0.19, TAPE,   0.00049),
    (-0.9500, 0.01500,  0.00, TAPE,    0.0),

    (-1.8200, 0.01500,  0.00, ASH,     0.0),
    (-1.8232, 0.01660,  0.20, BINDING, 0.0),
    (-1.9785, 0.01660, -0.05, BINDING, 0.0),
    (-1.9828, 0.01585, -0.44, BINDING, 0.0),
    (-1.9845, 0.01440, -1.45, BINDING, 0.0),
]


def shaft_ring(y, radius, bias, irregularity):
    ring = []
    phase_a = random.uniform(0.0, TAU)
    phase_b = random.uniform(0.0, TAU)

    for i in range(SHAFT_SIDES):
        a = TAU * i / SHAFT_SIDES
        c, sn = math.cos(a), math.sin(a)
        dy = irregularity * (
            0.61 * math.sin(a + phase_a) +
            0.27 * math.sin(3.0 * a + phase_b) +
            0.12 * random.uniform(-1.0, 1.0)
        )
        index = vertex((radius * c, y + dy, radius * sn))
        ring.append((index, normalized((c, bias, sn))))

    return ring


def shaft_bias(ring, bias):
    result = []
    for index, unused in ring:
        x, y, z = vertices[index]
        r = math.hypot(x, z)
        result.append((index, normalized((x / r, bias, z / r))))
    return result


shaft = [
    shaft_ring(y, radius, bias, variation)
    for y, radius, bias, material, variation in profiles
]

close_ring(shaft[0], RUBBER, reverse=True)

for k in range(1, len(shaft)):
    material = profiles[k][3]
    a = shaft[k - 1]
    b = shaft[k]

    # Keep long cylindrical spans straight in their shading.
    # Give the short physical shoulders their own rounded normals.
    if k == 4:
        a = shaft_bias(a, -0.40)
        b = shaft_bias(b, -1.55)
    elif k in (6, 10):
        a = shaft_bias(a, 0.95)
        b = shaft_bias(b, 0.28)
    elif k in (7, 11):
        a = shaft_bias(a, 0.0)
        b = shaft_bias(b, 0.0)
    elif k in (8, 12):
        a = shaft_bias(a, -0.28)
        b = shaft_bias(b, -0.95)
    elif k == 14:
        a = shaft_bias(a, 0.63)
        b = shaft_bias(b, 0.15)
    elif k == 15:
        a = shaft_bias(a, 0.0)
        b = shaft_bias(b, 0.0)
    elif material == ASH:
        a = shaft_bias(a, 0.0)
        b = shaft_bias(b, 0.0)

    bridge(a, b, material)

close_ring(shaft[-1], BINDING)


# ---------------------------------------------------------------------
# Forged stainless hook
# 9 mm stock, 85 mm centreline opening, 180 degree downward sweep.
# The hidden tang extends into the bound pole and crosses the pin.
# ---------------------------------------------------------------------

WIRE_RADIUS = 0.0045
BEND_RADIUS = 0.0425
SHANK_Z = -0.009
RETURN_Z = SHANK_Z - 2.0 * BEND_RADIUS

# The outermost surface of the bend reaches exactly y = -2.150.
TANGENCY_Y = -2.150 + BEND_RADIUS + WIRE_RADIUS

HOOK_SIDES = 8
BEND_STEPS = 10


def hook_ring(y, z, angle, radius, taper=0.0):
    ring = []

    # Local frame. U cross V follows the path tangent.
    u = Vector((1.0, 0.0, 0.0))
    v = Vector((0.0, -math.sin(angle), math.cos(angle)))
    tangent = Vector((0.0, -math.cos(angle), -math.sin(angle)))
    centre = Vector((0.0, y, z))

    for i in range(HOOK_SIDES):
        a = TAU * i / HOOK_SIDES
        radial = u * math.cos(a) + v * math.sin(a)
        co = centre + radial * radius
        n = (radial + tangent * taper).normalized()
        ring.append((vertex(co), tuple(n)))

    return ring


hook = [
    hook_ring(-1.851, SHANK_Z, 0.0, WIRE_RADIUS)
]

for step in range(BEND_STEPS + 1):
    angle = PI * step / BEND_STEPS
    y = TANGENCY_Y - BEND_RADIUS * math.sin(angle)
    z = SHANK_Z - BEND_RADIUS * (1.0 - math.cos(angle))
    hook.append(hook_ring(y, z, angle, WIRE_RADIUS))

# A long ground taper, with an intermediate shoulder before the apex.
hook.append(hook_ring(-2.052, RETURN_Z, PI, 0.00450, 0.026))
hook.append(hook_ring(-2.024, RETURN_Z, PI, 0.00305, 0.088))

close_ring(hook[0], STEEL, reverse=True)

for first, second in zip(hook[:-1], hook[1:]):
    bridge(first, second, STEEL)

tip = vertex((0.0, -1.998, RETURN_Z))
last = hook[-1]

for i in range(HOOK_SIDES):
    j = (i + 1) % HOOK_SIDES
    a, na = last[i]
    b, nb = last[j]

    # Split the normal at the actual apex to preserve the sharp point.
    mid_angle = TAU * (i + 0.5) / HOOK_SIDES
    apex_normal = normalized((
        math.cos(mid_angle),
        0.145,
        -math.sin(mid_angle)
    ))
    face((a, b, tip), STEEL, (na, nb, apex_normal))


# ---------------------------------------------------------------------
# Peened transverse stainless retaining pin
# The two rolled heads conform to the faceted binding envelope.
# A continuous buried stem passes through the tang.
# ---------------------------------------------------------------------

PIN_SIDES = 6
PIN_Y = -1.906
PIN_Z = SHANK_Z
BIND_RADIUS = 0.01660


def shaft_surface_x(z):
    # Exact positive-X boundary of the twelve-sided pole section.
    apothem = BIND_RADIUS * math.cos(PI / SHAFT_SIDES)
    candidates = []

    for i in range(SHAFT_SIDES):
        angle = TAU * (i + 0.5) / SHAFT_SIDES
        c = math.cos(angle)
        if c > 1.0e-8:
            candidates.append(
                (apothem - z * math.sin(angle)) / c
            )
    return min(candidates)


def pin_ring(side, radius, lift, radial_weight):
    result = []

    for i in range(PIN_SIDES):
        a = TAU * i / PIN_SIDES + 0.19
        c, sn = math.cos(a), math.sin(a)
        y = PIN_Y + radius * c
        z = PIN_Z + radius * sn
        x = side * (shaft_surface_x(z) + lift)

        outward = Vector((
            side * shaft_surface_x(z), 0.0, z
        )).normalized()

        radial = Vector((0.0, c, sn))
        tangent = radial - outward * radial.dot(outward)
        tangent.normalize()

        n = (outward + tangent * radial_weight).normalized()
        result.append((vertex((x, y, z)), tuple(n)))

    return result


pin_outer_left = pin_ring(-1.0, 0.00255, 0.00105, 0.35)
pin_seat_left = pin_ring(-1.0, 0.00370, -0.00042, 2.15)
pin_seat_right = pin_ring(1.0, 0.00370, -0.00042, 2.15)
pin_outer_right = pin_ring(1.0, 0.00255, 0.00105, 0.35)

bridge(pin_outer_left, pin_seat_left, STEEL)

# The stem's radial normals are independent of the rolled head normals.
stem_left = []
stem_right = []

for i in range(PIN_SIDES):
    a = TAU * i / PIN_SIDES + 0.19
    radial = (0.0, math.cos(a), math.sin(a))
    stem_left.append((pin_seat_left[i][0], radial))
    stem_right.append((pin_seat_right[i][0], radial))

bridge(stem_left, stem_right, STEEL)
bridge(pin_seat_right, pin_outer_right, STEEL)

for side, ring in ((-1.0, pin_outer_left),
                   (1.0, pin_outer_right)):
    x = side * (shaft_surface_x(PIN_Z) + 0.00152)
    centre = vertex((x, PIN_Y, PIN_Z))
    centre_normal = normalized((
        side * shaft_surface_x(PIN_Z), 0.0, PIN_Z
    ))

    for i in range(PIN_SIDES):
        j = (i + 1) % PIN_SIDES
        a, na = ring[i]
        b, nb = ring[j]

        if side < 0.0:
            face((centre, b, a), STEEL,
                 (centre_normal, nb, na))
        else:
            face((centre, a, b), STEEL,
                 (centre_normal, na, nb))


# ---------------------------------------------------------------------
# Final mesh and validation
# ---------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)
assert triangle_count == 698
assert triangle_count <= 700

# Check that every shell is closed, consistently wound and nondegenerate.
edge_use = {}
edge_direction = {}

for f in faces:
    assert len(set(f)) == len(f)

    for i, a in enumerate(f):
        b = f[(i + 1) % len(f)]
        key = (min(a, b), max(a, b))
        edge_use[key] = edge_use.get(key, 0) + 1
        edge_direction[key] = edge_direction.get(key, 0) + (
            1 if a < b else -1
        )

assert all(count == 2 for count in edge_use.values())
assert all(direction == 0 for direction in edge_direction.values())

assert abs(max(v[1] for v in vertices) - 0.250) < 1.0e-7
assert abs(min(v[1] for v in vertices) + 2.150) < 1.0e-7

mesh = bpy.data.meshes.new("Gaff")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

loop_normals = []

for poly, material_index, smooth, normals in zip(
        mesh.polygons, face_materials, face_smooth, face_normals):
    poly.material_index = material_index
    poly.use_smooth = smooth
    loop_normals.extend(normals)

assert len(loop_normals) == len(mesh.loops)

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangle_count

gaff = bpy.data.objects.new("Gaff", mesh)
bpy.context.scene.collection.objects.link(gaff)

gaff.location = (0.0, 0.0, 0.0)
gaff.rotation_euler = (0.0, 0.0, 0.0)
gaff.scale = (1.0, 1.0, 1.0)

gaff["bake_resolution"] = 512
gaff["minimum_atlas_occupancy"] = 0.60
gaff["triangle_count"] = triangle_count
