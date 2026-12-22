import bpy
import bmesh
import math
import random
from mathutils import Vector

# RoundBuoy
# Construction coordinates are millimetres. Mesh coordinates are metres.

random.seed(731946)
rng = random.Random(731946)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
V = Vector

verts = []
faces = []
face_materials = []
face_smooth = []
rope_coordinates = []
wear_coordinates = []
materials = []


# ---------------------------------------------------------------------------
# Procedural material utilities
# ---------------------------------------------------------------------------

class Field:
    def __init__(self, graph, socket):
        self.graph = graph
        self.socket = socket

    def __add__(self, other):
        return self.graph.math('ADD', self, other)

    def __radd__(self, other):
        return self.graph.math('ADD', other, self)

    def __sub__(self, other):
        return self.graph.math('SUBTRACT', self, other)

    def __rsub__(self, other):
        return self.graph.math('SUBTRACT', other, self)

    def __mul__(self, other):
        return self.graph.math('MULTIPLY', self, other)

    def __rmul__(self, other):
        return self.graph.math('MULTIPLY', other, self)

    def __truediv__(self, other):
        return self.graph.math('DIVIDE', self, other)

    def __neg__(self):
        return self.graph.math('MULTIPLY', self, -1.0)

    def __abs__(self):
        return self.graph.math('ABSOLUTE', self)


class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)

        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])
        self.bsdf.inputs["Metallic"].default_value = 0.0

        self.tex = self.node("ShaderNodeTexCoord")
        self.p = self.vscale(self.tex.outputs["Object"], 1000.0)
        self.x, self.y, self.z = self.separate(self.p)

        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        if label:
            n.label = label
        return n

    def put(self, socket, value):
        if isinstance(value, Field):
            self.links.new(value.socket, socket)
        elif isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, Vector)):
            if socket.type == 'RGBA':
                socket.default_value = (
                    float(value[0]), float(value[1]), float(value[2]), 1.0
                )
            else:
                socket.default_value = tuple(value)
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return Field(self, n.outputs[0])

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def maximum_all(self, *args):
        value = args[0]
        for other in args[1:]:
            value = self.maximum(value, other)
        return value

    def minimum_all(self, *args):
        value = args[0]
        for other in args[1:]:
            value = self.minimum(value, other)
        return value

    def clamp(self, value, low=0.0, high=1.0):
        return self.minimum(high, self.maximum(low, value))

    def sine(self, value):
        return self.math('SINE', value)

    def cosine(self, value):
        return self.math('COSINE', value)

    def smooth(self, value, low, high):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs["Value"], value)
        self.put(n.inputs["From Min"], low)
        self.put(n.inputs["From Max"], high)
        self.put(n.inputs["To Min"], 0.0)
        self.put(n.inputs["To Max"], 1.0)
        return Field(self, n.outputs[0])

    def mix(self, a, b, factor):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def vector(self, operation, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if operation in {'DOT_PRODUCT', 'DISTANCE', 'LENGTH'}:
            return Field(self, n.outputs["Value"])
        return n.outputs["Vector"]

    def vscale(self, vector, amount):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'SCALE'
        self.put(n.inputs[0], vector)
        self.put(n.inputs["Scale"], amount)
        return n.outputs["Vector"]

    def vadd(self, a, b):
        return self.vector('ADD', a, b)

    def vsub(self, a, b):
        return self.vector('SUBTRACT', a, b)

    def vmul(self, a, b):
        return self.vector('MULTIPLY', a, b)

    def dot(self, a, b):
        return self.vector('DOT_PRODUCT', a, b)

    def distance(self, a, b):
        return self.vector('DISTANCE', a, b)

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def separate(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], vector)
        return tuple(Field(self, output) for output in n.outputs)

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_name = name
        return self.separate(n.outputs["Vector"])

    def noise(self, size, detail=2.0, roughness=0.56,
              distortion=0.0, coord=None, offset=None, label=""):
        p = self.p if coord is None else coord
        if offset is not None:
            p = self.vadd(p, offset)

        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], p)
        self.put(n.inputs["Scale"], 1.0 / size)
        self.put(n.inputs["Detail"], detail)
        self.put(n.inputs["Roughness"], roughness)
        self.put(n.inputs["Distortion"], distortion)
        return Field(self, n.outputs["Fac"])

    def spot(self, center, inner, outer, coord=None):
        p = self.p if coord is None else coord
        return 1.0 - self.smooth(self.distance(p, center), inner, outer)

    def finish(self, color, roughness, height=None,
               strength=0.25, distance=0.001):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump", "Shallow physical relief")
            self.put(bump.inputs["Strength"], strength)
            self.put(bump.inputs["Distance"], distance)
            self.put(bump.inputs["Height"], height)
            self.put(self.bsdf.inputs["Normal"], bump.outputs["Normal"])

        depths = {self.out: 0}
        queue = [self.out]

        while queue:
            node = queue.pop()
            depth = depths[node] + 1
            for inp in node.inputs:
                for link in inp.links:
                    parent = link.from_node
                    if depths.get(parent, -1) < depth:
                        depths[parent] = depth
                        queue.append(parent)

        columns = {}
        for node in self.nodes:
            depth = depths.get(node, 1)
            y = columns.get(depth, 0)
            node.location = (-245 * depth, -y)

            if node.bl_idname == "ShaderNodeTexNoise":
                step = 350
            elif node.bl_idname == "ShaderNodeBsdfPrincipled":
                step = 650
            elif node.bl_idname == "ShaderNodeMapRange":
                step = 260
            else:
                step = 185

            columns[depth] = y + step

        return self.index


# ---------------------------------------------------------------------------
# Moulded shell profile
# ---------------------------------------------------------------------------

profile = [
    (32.0, 70.0),
    (55.0, 74.0),
    (80.0, 85.0),
    (105.0, 104.0),
    (131.0, 131.0),
    (153.0, 161.0),
    (174.0, 201.0),
    (190.0, 244.0),
    (201.5, 283.0),
    (207.0, 317.0),
    (207.4, 320.0),
    (209.1, 321.45),
    (209.35, 323.0),
    (207.85, 324.45),
    (208.1, 326.5),
    (210.0, 363.0),
    (209.2, 394.0),
    (205.3, 433.0),
    (197.0, 479.0),
    (185.0, 521.0),
    (169.0, 561.0),
    (148.0, 600.0),
    (123.0, 634.0),
    (97.0, 659.0),
    (72.0, 678.0),
    (50.0, 691.0),
    (34.0, 698.0),
    (25.0, 700.0),
]

# Broad, shallow pressure dents from repeated deck handling.
# Angle, height, horizontal radius, vertical radius, depth and shear.
dents = [
    (-0.66, 263.0, 48.0, 45.0, 9.0, -0.32),
    (0.43, 473.0, 43.0, 65.0, 8.2, 0.25),
    (1.74, 302.0, 56.0, 36.0, 7.2, 0.43),
    (-1.81, 526.0, 39.0, 55.0, 6.4, -0.17),
    (2.55, 178.0, 47.0, 38.0, 6.2, 0.28),
    (-2.69, 414.0, 55.0, 50.0, 6.3, -0.23),
    (0.96, 584.0, 32.0, 38.0, 4.8, 0.20),
    (-0.91, 532.0, 46.0, 43.0, 4.9, -0.36),
]


def angle_delta(a, b):
    return (a - b + PI) % TAU - PI


def profile_radius(z):
    if z <= profile[0][1]:
        return profile[0][0]

    for i in range(1, len(profile)):
        r0, z0 = profile[i - 1]
        r1, z1 = profile[i]
        if z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)

    return profile[-1][0]


def shell_radius(a, z, radius=None):
    r = profile_radius(z) if radius is None else radius

    fade = max(0.0, min(1.0, (z - 70.0) / 40.0,
                        (700.0 - z) / 42.0))

    irregular = (
        0.39 * sin(3.0 * a + 0.013 * z)
        + 0.24 * sin(5.0 * a - 0.018 * z + 0.7)
        + 0.14 * cos(7.0 * a + 0.009 * z)
    )

    r += irregular * fade * min(1.0, abs(z - 363.0) / 48.0)

    for ac, zc, width, height, depth, shear in dents:
        dz = z - zc
        dx = angle_delta(a, ac) * max(90.0, r) + shear * dz
        d2 = (dx / width) ** 2 + (dz / height) ** 2

        if d2 < 8.0:
            r -= depth * exp(-1.55 * d2) * fade

    if abs(z - 363.0) < 0.001 and abs(sin(2.0 * a)) < 0.00001:
        return 210.0

    return min(210.0, r)


def shell_point(a, z):
    r = shell_radius(a, z)
    return V((r * sin(a), -r * cos(a), z))


def shell_frame(a, z):
    tangent = V((cos(a), sin(a), 0.0))
    slope = (shell_radius(a, z + 2.0) - shell_radius(a, z - 2.0)) / 4.0
    upward = V((slope * sin(a), -slope * cos(a), 1.0)).normalized()
    normal = tangent.cross(upward).normalized()
    return tangent, upward, normal


def water_height(x, y):
    return (
        235.0
        + 7.0 * sin(0.019 * x + 0.008 * y + 0.35)
        + 5.0 * sin(0.027 * y - 0.004 * x - 0.8)
    )


# Spatially correlated contact histories. These fields are sampled at the
# shell vertices and shape the finer procedural wear in the material.
rub_zones = [
    (-0.66, 268.0, 77.0, 64.0, 1.00, -0.50),
    (-0.91, 520.0, 69.0, 82.0, 0.91, 0.34),
    (-0.45, 480.0, 42.0, 57.0, 0.67, -0.30),
    (0.47, 461.0, 65.0, 108.0, 0.96, 0.29),
    (0.79, 372.0, 74.0, 54.0, 0.98, -0.40),
    (-1.52, 392.0, 95.0, 71.0, 0.91, 0.18),
    (1.86, 297.0, 82.0, 71.0, 0.94, 0.43),
    (-2.64, 419.0, 83.0, 85.0, 0.96, -0.32),
    (2.45, 192.0, 61.0, 65.0, 0.88, -0.60),
    (2.18, 554.0, 59.0, 76.0, 0.74, 0.21),
    (-0.93, 150.0, 53.0, 64.0, 0.99, -0.26),
    (0.17, 643.0, 53.0, 67.0, 0.78, 0.42),
]

paint_zones = [
    (-0.74, 366.0, 53.0, 36.0, 1.00, -0.60),
    (-0.46, 401.0, 31.0, 26.0, 0.76, 0.38),
    (0.23, 411.0, 43.0, 23.0, 0.81, -0.25),
    (0.72, 379.0, 64.0, 39.0, 1.00, 0.43),
    (1.52, 356.0, 44.0, 35.0, 0.75, -0.45),
    (2.14, 403.0, 76.0, 37.0, 1.00, -0.37),
    (2.46, 367.0, 35.0, 32.0, 0.74, 0.27),
    (-2.77, 378.0, 62.0, 49.0, 0.94, 0.56),
    (-1.61, 397.0, 71.0, 34.0, 0.97, -0.26),
]

dry_zones = [
    (-0.72, 546.0, 96.0, 106.0, 0.94, 0.27),
    (0.52, 598.0, 72.0, 96.0, 0.83, -0.12),
    (1.98, 513.0, 78.0, 131.0, 0.86, 0.42),
    (-2.69, 563.0, 94.0, 105.0, 0.97, -0.25),
    (-1.16, 289.0, 87.0, 52.0, 0.96, 0.42),
    (0.63, 258.0, 82.0, 46.0, 0.85, -0.12),
    (2.48, 287.0, 90.0, 77.0, 0.91, -0.41),
]


def zone_weight(a, z, r, zones):
    strength = 0.0

    for ac, zc, width, height, intensity, shear in zones:
        dz = z - zc
        dx = angle_delta(a, ac) * max(80.0, r) + dz * shear
        d2 = (dx / width) ** 2 + (dz / height) ** 2

        if d2 < 9.0:
            strength = max(strength, intensity * exp(-0.95 * d2))

    return min(1.0, strength)


def shell_wear(a, z, r):
    return (
        zone_weight(a, z, r, rub_zones),
        zone_weight(a, z, r, paint_zones),
        zone_weight(a, z, r, dry_zones)
    )


# ---------------------------------------------------------------------------
# Weathered orange-red polyethylene and flaking white paint
# ---------------------------------------------------------------------------

g = Surface("RoundBuoy | Aged orange polyethylene", (0.64, 0.082, 0.023))

rub_field, paint_field, dry_field = g.attribute("WearHistory")

broad = g.noise(
    185.0, 2.0, 0.54, 0.16,
    label="Pigment ageing"
)

mottle = g.noise(
    59.0, 2.1, 0.58, 0.27,
    offset=(91.0, -73.0, 17.0),
    label="Weather exposure"
)

flake = g.noise(
    23.0, 1.65, 0.56, 0.22,
    offset=(-31.0, 113.0, 57.0),
    label="Paint adhesion"
)

grain = g.noise(
    9.0, 1.0, 0.51, 0.10,
    label="Polyethylene grain"
)

fine = g.noise(
    5.8, 0.45, 0.50, 0.0,
    offset=(44.0, 17.0, -23.0),
    label="Worn surface texture"
)

chips = g.noise(
    14.0, 1.2, 0.57, 0.32,
    offset=(109.0, -57.0, 33.0),
    label="Broken paint islands"
)

large_chips = g.noise(
    39.0, 1.9, 0.57, 0.38,
    offset=(-79.0, 31.0, 161.0),
    label="Large paint losses"
)

drag_coord = g.combine(
    g.x * 0.54 + g.z * 0.19,
    g.y * 0.73,
    g.z * 1.21 - g.x * 0.23
)

drag = g.noise(
    17.5, 1.35, 0.54, 0.36,
    coord=drag_coord,
    offset=(25.0, 82.0, -19.0),
    label="Dragged deck abrasion"
)

neck_zone = g.smooth(g.z, 643.0, 701.0)
under_zone = 1.0 - g.smooth(g.z, 64.0, 155.0)

contact = g.maximum_all(
    rub_field,
    under_zone * 0.90,
    neck_zone * 0.72
)

rub = g.smooth(
    contact * 0.74 + mottle * 0.29 + drag * 0.27,
    0.47, 0.98
)

# Finite tangent-plane gouges and scrape marks.
# Each stroke has independent sweep, asymmetry, width and end falloff.
# Widths and feather distances are expressed in physical millimetres.
score_specs = [
    (-0.67, 274.0, 0.38, 39.0, 3.55, 6.2, -0.26, 0),
    (-0.79, 252.0, -0.91, 17.0, 3.20, -3.7, 0.34, 0),
    (-0.59, 284.0, 1.10, 12.0, 3.00, 2.4, -0.18, 1),
    (-0.89, 510.0, -0.68, 33.0, 3.35, -6.6, 0.27, 1),
    (-0.77, 532.0, 0.27, 16.0, 3.55, 2.8, -0.31, 0),
    (-1.02, 497.0, 0.14, 24.0, 4.55, 4.7, 0.16, 1),
    (0.46, 461.0, 1.03, 44.0, 3.30, -7.7, 0.34, 0),
    (0.55, 493.0, -0.27, 14.0, 3.70, 3.3, -0.27, 1),
    (0.63, 378.0, -0.48, 29.0, 4.25, 5.6, -0.32, 0),
    (-1.38, 404.0, 0.17, 47.0, 3.65, -5.4, 0.24, 1),
    (-1.65, 370.0, 1.18, 22.0, 3.80, 4.5, -0.20, 0),
    (1.84, 312.0, -0.68, 36.0, 3.70, 7.6, 0.38, 0),
    (1.96, 292.0, 0.20, 19.0, 4.05, -3.7, -0.30, 1),
    (2.55, 187.0, 0.83, 23.0, 3.70, -5.0, 0.18, 0),
    (-2.64, 416.0, 0.34, 36.0, 3.35, 6.5, 0.26, 0),
    (2.13, 525.0, -0.53, 26.0, 3.45, -4.8, -0.25, 1),
    (-0.92, 157.0, 0.59, 27.0, 4.0, -3.7, 0.31, 0),
    (0.12, 632.0, -0.79, 20.0, 3.1, 4.2, -0.27, 0),
]

dark_fields = []
pale_fields = []

wobble = (grain - 0.5) * 2.7 + (chips - 0.5) * 1.8

for a, z, inclination, length, width, bend, asymmetry, kind in score_specs:
    center = shell_point(a, z)
    tangent, upward, normal = shell_frame(a, z)

    along = tangent * cos(inclination) + upward * sin(inclination)
    across = -tangent * sin(inclination) + upward * cos(inclination)

    delta = g.vsub(g.p, tuple(center))
    u = g.dot(delta, tuple(along)) / length
    u2 = u * u

    transverse = (
        g.dot(delta, tuple(across))
        - bend * u2 * (1.0 + asymmetry * u)
        + wobble
    )

    taper = width * (
        0.89 * u2 * u2 + asymmetry * u
    )

    depth_limit = g.maximum(
        0.0, abs(g.dot(delta, tuple(normal))) - 13.0
    ) * 0.68

    field = abs(transverse) + taper + depth_limit - width

    if kind == 0:
        dark_fields.append(field)
    else:
        pale_fields.append(field)

dark_distance = g.minimum_all(*dark_fields)
pale_distance = g.minimum_all(*pale_fields)

score = 1.0 - g.smooth(dark_distance, -1.7, 1.95)
scrape = 1.0 - g.smooth(pale_distance, -2.0, 2.3)

score_lip = (
    (1.0 - g.smooth(dark_distance, -0.2, 4.7))
    * (1.0 - score * 0.89)
)

scrape_breakup = g.smooth(
    0.54 * drag + 0.46 * chips, 0.24, 0.69
)
scrape = scrape * (0.50 + 0.50 * scrape_breakup)

# Sun-bleached upper shoulder and rubbed, lower-saturation patches.
sun = g.smooth(
    g.z + (broad - 0.5) * 102.0 + (mottle - 0.5) * 42.0,
    249.0, 664.0
)

chalk = g.smooth(
    mottle * 0.34
    + large_chips * 0.26
    + flake * 0.24
    + grain * 0.16
    + sun * 0.18
    + dry_field * 0.17,
    0.585, 0.842
)

orange = g.mix(
    (0.475, 0.040, 0.010),
    (0.734, 0.083, 0.019),
    g.smooth(broad, 0.14, 0.85)
)

orange = g.mix(
    orange, (0.805, 0.149, 0.046),
    sun * 0.62
)

orange = g.mix(
    orange, (0.811, 0.249, 0.112),
    chalk * 0.61
)

# Pressure-polished plastic and rough patches where the oxidised skin
# has been rubbed off by the deck or another pot.
polished = rub * g.smooth(
    drag * 0.50 + flake * 0.31 + mottle * 0.19,
    0.34, 0.67
)

abrasion = g.smooth(
    drag * 0.43
    + chips * 0.30
    + grain * 0.27
    + rub * 0.24,
    0.635, 0.823
) * contact

orange = g.mix(
    orange, (0.440, 0.039, 0.010),
    polished * 0.48
)

orange = g.mix(
    orange, (0.810, 0.293, 0.124),
    abrasion * 0.70
)

# White paint spans 355 to 415 mm before erosion.
stripe_edge = abs(
    g.z - 385.0
    + (large_chips - 0.5) * 3.3
    + (flake - 0.5) * 3.5
)

stripe_base = 1.0 - g.smooth(stripe_edge, 28.25, 31.75)
edge_weather = g.smooth(stripe_edge, 15.5, 30.5)

erosion = (
    (flake - 0.5) * 0.78
    + (chips - 0.5) * 0.64
    + (large_chips - 0.5) * 0.61
    + (grain - 0.5) * 0.23
    + paint_field * 0.307
    + edge_weather * 0.240
    + rub * 0.086
)

paint_loss = g.smooth(erosion, 0.256, 0.405)

# Irregular exposed areas interrupt the stripe in the main rub zones.
through_patch = g.smooth(
    paint_field * 0.67
    + large_chips * 0.35
    + flake * 0.24
    + drag * 0.14,
    0.843, 1.017
)

paint_loss = g.maximum_all(
    paint_loss,
    through_patch,
    score,
    scrape * 0.91
)

paint = stripe_base * (1.0 - paint_loss)

paint_margin = stripe_base * (
    g.smooth(erosion, 0.14, 0.27)
    * (1.0 - g.smooth(erosion, 0.29, 0.43))
)

white = g.mix(
    (0.532, 0.511, 0.445),
    (0.810, 0.796, 0.722),
    g.smooth(mottle, 0.15, 0.85)
)

white = g.mix(
    white, (0.458, 0.412, 0.324),
    rub * g.smooth(drag, 0.37, 0.71) * 0.52
)

white = g.mix(
    white, (0.665, 0.579, 0.459),
    paint_margin * 0.71
)

color = g.mix(orange, white, paint)

# Ground-in transfer from a dirty deck preferentially catches the rough
# portions of the paint and the high-contact sections of the shell.
transfer = g.smooth(
    0.43 * drag
    + 0.31 * large_chips
    + 0.26 * grain
    + 0.23 * contact
    + 0.06 * paint,
    0.689, 0.856
)

transfer = transfer * (0.19 + 0.81 * contact)

color = g.mix(
    color, (0.123, 0.075, 0.042),
    transfer * 0.56
)

# Moulded parting flash and dirt along the lower root of the seam.
seam_z = g.z + (mottle - 0.5) * 1.15
seam = 1.0 - g.smooth(abs(seam_z - 322.2), 0.8, 3.4)
seam_dirt = 1.0 - g.smooth(abs(seam_z - 319.0), 0.55, 2.9)

color = g.mix(
    color, (0.228, 0.046, 0.013),
    seam_dirt * (0.16 + flake * 0.43)
)

color = g.mix(
    color, (0.857, 0.244, 0.082),
    seam * (0.14 + drag * 0.32 + abrasion * 0.24)
)

# Soft stress whitening and embedded grime in gaff marks.
color = g.mix(
    color, (0.808, 0.264, 0.106),
    score_lip * 0.42
)

score_color = g.mix(
    (0.136, 0.030, 0.010),
    (0.468, 0.079, 0.024),
    g.smooth(flake, 0.19, 0.81)
)

color = g.mix(
    color, score_color,
    score * (0.65 + grain * 0.27)
)

color = g.mix(
    color, (0.817, 0.339, 0.162),
    scrape * 0.66
)

# The splash zone follows a slightly irregular waterline in the lower third.
water = (
    235.0
    + 7.0 * g.sine(g.x * 0.019 + g.y * 0.008 + 0.35)
    + 5.0 * g.sine(g.y * 0.027 - g.x * 0.004 - 0.8)
    + (flake - 0.5) * 13.0
    + (mottle - 0.5) * 10.0
)

water_delta = g.z - water

wet = 1.0 - g.smooth(
    water_delta + (broad - 0.5) * 60.0,
    -18.0, 79.0
)

weed_width = g.maximum(
    3.8,
    8.8 + (mottle - 0.5) * 28.0 + (chips - 0.5) * 11.0
)

weed_band = 1.0 - g.smooth(
    abs(water_delta) - weed_width,
    -3.7, 4.5
)

weed_patch = g.smooth(
    mottle * 0.33
    + flake * 0.27
    + chips * 0.22
    + grain * 0.18,
    0.313, 0.666
)

weed = weed_band * (0.16 + weed_patch * 0.84)

weed_skirt = (
    (1.0 - g.smooth(abs(water_delta + 12.0), 8.0, 31.0))
    * g.smooth(
        0.47 * large_chips + 0.31 * drag + 0.22 * grain,
        0.52, 0.73
    )
)

lower_slime = (
    (1.0 - g.smooth(water_delta, -63.0, -8.0))
    * g.smooth(
        mottle * 0.58 + broad * 0.42, 0.43, 0.74
    )
)

color = g.mix(
    color, (0.115, 0.103, 0.032),
    lower_slime * 0.29
)

color = g.mix(
    color, (0.060, 0.078, 0.022),
    weed_skirt * 0.62
)

algae_color = g.mix(
    (0.014, 0.033, 0.009),
    (0.134, 0.163, 0.036),
    g.smooth(flake, 0.21, 0.78)
)

color = g.mix(color, algae_color, weed * 0.94)

# Mineral deposits and downward drainage tracks gather above the waterline,
# on the upper shoulder, and around the neck.
salt_coord = g.vmul(g.p, (1.0, 1.0, 0.34))

salt_drain = g.noise(
    16.5, 1.45, 0.56, 0.32,
    coord=salt_coord,
    offset=(16.0, -63.0, 43.0),
    label="Dried salt run-off"
)

splash = 1.0 - g.smooth(abs(water_delta - 25.0), 9.0, 52.0)

salt_field = (
    salt_drain * 0.36
    + flake * 0.24
    + fine * 0.16
    + large_chips * 0.24
    + splash * 0.138
    + neck_zone * 0.085
    + dry_field * 0.109
    + rub * 0.045
)

salt = (
    g.smooth(salt_field, 0.663, 0.797)
    * (1.0 - wet * 0.55)
    * (1.0 - weed * 0.86)
)

salt_bloom = (
    g.smooth(
        0.49 * salt_drain
        + 0.29 * mottle
        + 0.22 * flake
        + 0.16 * dry_field,
        0.532, 0.791
    )
    * (0.10 + 0.90 * dry_field)
    * (1.0 - wet * 0.64)
)

color = g.mix(
    color, (0.697, 0.527, 0.359),
    salt_bloom * 0.30
)

color = g.mix(
    color, (0.764, 0.747, 0.636),
    salt * 0.76
)

under_dirt = under_zone * g.smooth(
    broad * 0.27 + flake * 0.43 + drag * 0.30,
    0.23, 0.695
)

color = g.mix(
    color, (0.116, 0.057, 0.020),
    under_dirt * 0.63
)

collar_dirt = 1.0 - g.smooth(abs(g.z - 731.5), 0.9, 4.8)

color = g.mix(
    color, (0.101, 0.043, 0.012),
    collar_dirt * (0.39 + mottle * 0.53)
)

roughness = g.clamp(
    0.372
    + sun * 0.115
    + chalk * 0.119
    + (grain - 0.5) * 0.125
    + paint * 0.074
    - polished * 0.105
    + abrasion * 0.084
    - wet * 0.136
    + salt * 0.181
    + weed * 0.039
    + transfer * 0.050,
    0.185, 0.825
)

height = (
    0.48
    + (grain - 0.5) * 0.130
    + (fine - 0.5) * 0.051
    + (flake - 0.5) * 0.060
    + paint * 0.188
    - paint_margin * 0.047
    - score * 0.45
    + score_lip * 0.080
    - scrape * 0.152
    - abrasion * 0.088
    + salt * 0.192
    + weed * 0.183
    + weed_skirt * 0.092
    - seam_dirt * 0.060
)

BODY = g.finish(color, roughness, height, 0.34, 0.00165)


# ---------------------------------------------------------------------------
# Worn amber closure
# ---------------------------------------------------------------------------

g = Surface("RoundBuoy | Aged amber closure", (0.59, 0.224, 0.023))

cap_cloud = g.noise(37.0, 2.0, 0.56, 0.24)
cap_grain = g.noise(8.5, 1.25, 0.54, 0.14)
cap_salt = g.noise(
    14.0, 1.65, 0.58, 0.17,
    offset=(13.0, 28.0, -42.0)
)

cap_top = g.smooth(g.z, 743.0, 770.0)
cap_root = 1.0 - g.smooth(g.z, 734.5, 744.5)

cap_wear = g.smooth(
    cap_cloud * 0.36
    + cap_grain * 0.30
    + cap_salt * 0.34
    + cap_top * 0.15,
    0.519, 0.764
)

cap_transfer = g.smooth(
    cap_salt * 0.58 + cap_grain * 0.42,
    0.569, 0.78
)

cap_color = g.mix(
    (0.306, 0.076, 0.006),
    (0.815, 0.314, 0.021),
    cap_cloud
)

cap_color = g.mix(
    cap_color, (0.864, 0.455, 0.103),
    cap_top * 0.41
)

cap_color = g.mix(
    cap_color, (0.734, 0.539, 0.259),
    cap_wear * 0.64
)

cap_color = g.mix(
    cap_color, (0.257, 0.125, 0.038),
    cap_transfer * 0.29
)

cap_color = g.mix(
    cap_color, (0.095, 0.038, 0.008),
    cap_root * (0.43 + cap_salt * 0.43)
)

cap_rough = (
    0.327
    + (cap_grain - 0.5) * 0.17
    + cap_wear * 0.193
    + cap_top * 0.053
)

cap_height = (
    0.50
    + (cap_grain - 0.5) * 0.17
    + cap_wear * 0.091
    - cap_transfer * 0.068
)

AMBER = g.finish(cap_color, cap_rough, cap_height, 0.27, 0.00085)


# ---------------------------------------------------------------------------
# Tar-stained, bleached grey-green laid rope
# ---------------------------------------------------------------------------

g = Surface("RoundBuoy | Old grey-green rope", (0.146, 0.172, 0.124))

rx, ry, arc = g.attribute("RopeFrame")

theta = g.math('ARCTAN2', ry, rx)
phase = theta * 3.0 - arc * (TAU * 3.0 / 73.0)
strand = g.cosine(phase)

valley = 1.0 - g.smooth(strand, -0.96, -0.19)
crown = g.smooth(strand, -0.23, 0.91)

lay_coord = g.combine(
    g.cosine(phase) * 6.4,
    g.sine(phase) * 6.4,
    arc * 0.27
)

yarn = g.noise(
    6.8, 1.15, 0.55, 0.13,
    coord=lay_coord,
    label="Interwoven rope fibres"
)

rope_age = g.noise(43.0, 2.1, 0.58, 0.26)
rope_stain = g.noise(
    16.0, 1.7, 0.55, 0.18,
    offset=(11.0, 73.0, -44.0)
)

rope_wet = 1.0 - g.smooth(g.z, 8.0, 126.0)

rope_color = g.mix(
    (0.052, 0.071, 0.053),
    (0.261, 0.291, 0.219),
    g.smooth(rope_age, 0.17, 0.82)
)

rope_color = g.mix(
    rope_color, (0.315, 0.334, 0.256),
    crown * yarn * 0.58
)

rope_color = g.mix(
    rope_color, (0.026, 0.037, 0.026),
    valley * 0.76
)

rope_color = g.mix(
    rope_color, (0.064, 0.071, 0.041),
    rope_wet * rope_stain * 0.50
)

rope_color = g.mix(
    rope_color, (0.389, 0.382, 0.310),
    g.smooth(rope_stain, 0.60, 0.80) * crown * 0.57
)

rope_rough = (
    0.67
    + (yarn - 0.5) * 0.14
    - rope_wet * 0.148
    + valley * 0.042
)

rope_height = (
    0.46
    - valley * 0.39
    + crown * 0.15
    + (yarn - 0.5) * 0.21
    + (rope_stain - 0.5) * 0.073
)

ROPE = g.finish(rope_color, rope_rough, rope_height, 0.49, 0.0021)


g = Surface("RoundBuoy | Broken rope fibres", (0.251, 0.266, 0.202))

fiber_noise = g.noise(7.4, 1.4, 0.56, 0.1)
fiber_age = g.noise(24.0, 1.8, 0.54, 0.15)

fiber_color = g.mix(
    (0.101, 0.123, 0.087),
    (0.389, 0.393, 0.301),
    fiber_noise * 0.53 + fiber_age * 0.47
)

FRAY = g.finish(fiber_color, 0.715, fiber_noise, 0.23, 0.00065)


# ---------------------------------------------------------------------------
# Calcareous marine growth
# ---------------------------------------------------------------------------

g = Surface("RoundBuoy | Barnacle shells", (0.487, 0.453, 0.331))

shell_noise = g.noise(6.8, 1.25, 0.54, 0.12)
shell_age = g.noise(22.0, 1.6, 0.61, 0.20)

shell_color = g.mix(
    (0.165, 0.159, 0.086),
    (0.694, 0.650, 0.491),
    shell_noise * 0.61 + shell_age * 0.39
)

BARNACLE = g.finish(shell_color, 0.58, shell_noise, 0.33, 0.0011)


g = Surface("RoundBuoy | Barnacle cavities", (0.060, 0.055, 0.032))

cavity_noise = g.noise(5.8, 1.0, 0.54)

cavity_color = g.mix(
    (0.017, 0.021, 0.011),
    (0.132, 0.110, 0.054),
    cavity_noise
)

APERTURE = g.finish(cavity_color, 0.46, cavity_noise, 0.19, 0.0005)


# ---------------------------------------------------------------------------
# Mesh construction utilities
# ---------------------------------------------------------------------------

def vertex(co, rope_data=(0.0, 0.0, 0.0), wear_data=(0.0, 0.0, 0.0)):
    p = V(co)
    verts.append((p.x * 0.001, p.y * 0.001, p.z * 0.001))
    rope_coordinates.append(tuple(rope_data))
    wear_coordinates.append(tuple(wear_data))
    return len(verts) - 1


def face(indices, material, smooth=True):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smooth.append(smooth)


def bridge(ring_a, ring_b, material, smooth=True):
    count = len(ring_a)
    assert count == len(ring_b)

    for i in range(count):
        j = (i + 1) % count

        face(
            (ring_a[i], ring_a[j], ring_b[j], ring_b[i]),
            material, smooth
        )


def closed_stack(rings, material, smooth=True, cap_material=None):
    cap_mat = material if cap_material is None else cap_material

    for lower, upper in zip(rings[:-1], rings[1:]):
        bridge(lower, upper, material, smooth)

    face(tuple(reversed(rings[0])), cap_mat, False)
    face(rings[-1], cap_mat, False)


def lathe(rows, sides, material, phase=0.0):
    rings = []

    for radius, z in rows:
        ring = []

        for i in range(sides):
            a = TAU * i / sides + phase
            ring.append(
                vertex(
                    (radius * sin(a), -radius * cos(a), z),
                    wear_data=(0.56, 0.0, 0.42)
                )
            )

        rings.append(ring)

    closed_stack(rings, material)


# ---------------------------------------------------------------------------
# Main shell and moulded seam
# ---------------------------------------------------------------------------

body_rings = []
BODY_SIDES = 48

for radius, z in profile:
    ring = []

    for i in range(BODY_SIDES):
        a = TAU * i / BODY_SIDES
        r = shell_radius(a, z, radius)

        seam_warp = 0.0

        if 317.0 <= z <= 326.5:
            seam_warp = (
                0.35 * sin(3.0 * a + 0.6)
                + 0.18 * sin(7.0 * a - 0.3)
            )

        if 321.0 <= z <= 323.1:
            r -= 0.26 * (
                0.5 + 0.5 * sin(5.0 * a + 0.3)
            ) ** 3

        ring.append(
            vertex(
                (r * sin(a), -r * cos(a), z + seam_warp),
                wear_data=shell_wear(a, z, r)
            )
        )

    body_rings.append(ring)

closed_stack(body_rings, BODY)


# Short neck blended into the top of the plastic body.
lathe([
    (37.0, 693.0),
    (38.0, 699.0),
    (36.8, 704.0),
    (32.0, 710.5),
    (29.8, 717.0),
    (29.8, 731.0),
    (27.0, 735.0),
], 16, BODY, PI / 16.0)

# Low domed amber cap.
lathe([
    (27.6, 732.0),
    (30.8, 734.0),
    (31.0, 738.0),
    (29.0, 742.0),
    (28.1, 757.0),
    (25.7, 763.0),
    (20.0, 767.0),
    (12.0, 769.35),
    (5.2, 770.0),
], 16, AMBER, PI / 16.0)


# ---------------------------------------------------------------------------
# Reinforced pierced eye
# ---------------------------------------------------------------------------

eye_rotation = -0.385
eye_cos = cos(eye_rotation)
eye_sin = sin(eye_rotation)


def local_point(x, forward, z):
    return V((
        x * eye_cos + forward * eye_sin,
        x * eye_sin - forward * eye_cos,
        z
    ))


# Closed annular section with radiused outer edge and bore.
eye_sections = [
    (0.00, 13.7),
    (0.00, -13.7),
    (0.09, -18.7),
    (0.24, -21.7),
    (0.70, -22.5),
    (0.92, -19.6),
    (1.00, -13.4),
    (1.00, 13.4),
    (0.92, 19.6),
    (0.70, 22.5),
    (0.24, 21.7),
    (0.09, 18.7),
]

eye_rings = []
EYE_SIDES = 18

for blend, forward in eye_sections:
    ring = []

    for i in range(EYE_SIDES):
        a = TAU * i / EYE_SIDES
        s = sin(a)
        c = cos(a)

        inner_x = 19.0 * s
        inner_z = 54.0 - 15.5 * c

        upper = max(0.0, -c)
        outer_x = s * (42.0 + 13.0 * upper)
        outer_z = 54.0 - 34.0 * c + 22.0 * upper * upper

        x = inner_x + (outer_x - inner_x) * blend
        z = inner_z + (outer_z - inner_z) * blend
        f = forward * (1.0 + 0.13 * upper * blend)

        ring.append(
            vertex(
                local_point(x, f, z),
                wear_data=(0.94 - 0.22 * blend, 0.0, 0.12)
            )
        )

    eye_rings.append(ring)

for i, ring in enumerate(eye_rings):
    bridge(ring, eye_rings[(i + 1) % len(eye_rings)], BODY)


# ---------------------------------------------------------------------------
# Continuous rope threaded through the eye with a working half hitch
# ---------------------------------------------------------------------------

# The long end lies close to the lower shoulder. The returning end passes
# underneath the bridge, over the standing part and through its own turn.
rope_controls = [
    (-94.0, 128.0, 151.0),
    (-75.0, 132.0, 137.0),
    (-52.0, 132.0, 121.0),
    (-31.0, 125.0, 104.0),
    (-14.0, 110.0, 83.0),
    (-4.0, 95.0, 62.0),
    (0.0, 84.0, 50.0),
    (0.0, 69.0, 48.0),
    (0.0, 47.0, 51.5),
    (0.0, 26.0, 50.0),
    (0.0, 0.0, 49.3),
    (0.0, -15.0, 49.1),
    (0.0, -25.0, 47.0),
    (0.0, -32.0, 40.0),
    (0.0, -34.0, 30.0),
    (0.0, -31.0, 19.0),
    (0.0, -23.0, 12.0),
    (0.0, -12.0, 9.7),
    (1.0, 0.0, 9.7),
    (4.0, 24.0, 9.7),
    (10.0, 47.0, 10.7),
    (17.0, 65.0, 17.0),
    (21.0, 75.0, 30.0),
    (22.0, 78.0, 47.0),
    (18.0, 78.0, 61.0),
    (8.0, 76.0, 68.0),
    (-4.0, 73.0, 69.0),
    (-16.0, 68.0, 64.0),
    (-22.0, 62.0, 53.0),
    (-20.0, 54.0, 41.0),
    (-11.0, 49.0, 33.0),
    (1.0, 46.0, 30.5),
    (17.0, 44.0, 31.0),
    (34.0, 42.0, 34.0),
    (52.0, 42.0, 41.0),
    (65.0, 45.0, 45.0),
]

rope_controls = [local_point(*p) for p in rope_controls]


def hermite(p0, p1, p2, p3, t):
    l01 = max(0.0001, (p1 - p0).length)
    l12 = max(0.0001, (p2 - p1).length)
    l23 = max(0.0001, (p3 - p2).length)

    d01 = sqrt(l01)
    d12 = sqrt(l12)
    d23 = sqrt(l23)

    m1 = (
        (p1 - p0) / d01
        - (p2 - p0) / (d01 + d12)
        + (p2 - p1) / d12
    ) * d12

    m2 = (
        (p2 - p1) / d12
        - (p3 - p1) / (d12 + d23)
        + (p3 - p2) / d23
    ) * d12

    t2 = t * t
    t3 = t2 * t

    return (
        p1 * (2.0 * t3 - 3.0 * t2 + 1.0)
        + m1 * (t3 - 2.0 * t2 + t)
        + p2 * (-2.0 * t3 + 3.0 * t2)
        + m2 * (t3 - t2)
    )


def sampled_rope(controls, segment_count):
    n = len(controls)
    weights = []

    for i in range(n - 1):
        p1 = controls[i]
        p2 = controls[i + 1]
        p0 = controls[i - 1] if i else p1 * 2.0 - p2
        p3 = controls[i + 2] if i + 2 < n else p2 * 2.0 - p1

        before = (p1 - p0).normalized()
        current = (p2 - p1).normalized()
        after = (p3 - p2).normalized()

        curvature = (before - current).length + (current - after).length

        weights.append(
            (p2 - p1).length * (1.0 + 0.23 * curvature)
        )

    splits = [1] * (n - 1)

    while sum(splits) < segment_count:
        k = max(
            range(n - 1),
            key=lambda j: weights[j] / splits[j]
        )
        splits[k] += 1

    points = []

    for i, count in enumerate(splits):
        p1 = controls[i]
        p2 = controls[i + 1]
        p0 = controls[i - 1] if i else p1 * 2.0 - p2
        p3 = controls[i + 2] if i + 2 < n else p2 * 2.0 - p1

        for j in range(count):
            points.append(hermite(p0, p1, p2, p3, j / count))

    points.append(controls[-1].copy())
    return points


def transport_frames(points):
    tangents = []

    for i, p in enumerate(points):
        if i == 0:
            tangent = (points[1] - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - points[i - 1]).normalized()
        else:
            backward = (p - points[i - 1]).normalized()
            forward = (points[i + 1] - p).normalized()
            tangent = (backward + forward).normalized()

        tangents.append(tangent)

    seed = V((0.0, 0.0, 1.0))

    if abs(tangents[0].dot(seed)) > 0.90:
        seed = V((1.0, 0.0, 0.0))

    u = tangents[0].cross(seed).normalized()
    frames = []

    for i, tangent in enumerate(tangents):
        if i:
            q = tangents[i - 1].rotation_difference(tangent)
            u = q @ u
            u = (u - tangent * u.dot(tangent)).normalized()

        v = tangent.cross(u).normalized()
        frames.append((u.copy(), v, tangent))

    return frames


rope_points = sampled_rope(rope_controls, 72)
rope_frames = transport_frames(rope_points)

arc_lengths = [0.0]

for i in range(1, len(rope_points)):
    arc_lengths.append(
        arc_lengths[-1] + (rope_points[i] - rope_points[i - 1]).length
    )

rope_rings = []
rope_start_vertex = len(verts)
ROPE_SIDES = 10

for k, (p, frame, length) in enumerate(
    zip(rope_points, rope_frames, arc_lengths)
):
    u, v, tangent = frame
    ring = []

    end_distance = min(length, arc_lengths[-1] - length)
    end_taper = 0.89 + 0.11 * min(1.0, end_distance / 14.0)

    for i in range(ROPE_SIDES):
        a = TAU * i / ROPE_SIDES
        twist = 3.0 * a - length * TAU * 3.0 / 73.0

        radius = (
            9.50
            + 0.31 * cos(twist)
            + 0.12 * sin(length * 0.071 + a * 2.0)
        ) * end_taper

        radial = u * cos(a) + v * sin(a)
        co = p + radial * radius

        if co.z < 2.2:
            co.z = max(0.0, co.z * 0.84)

        ring.append(vertex(co, (cos(a), sin(a), length)))

    rope_rings.append(ring)

closed_stack(rope_rings, ROPE, True, FRAY)

# Locally compress the lowest portion against the deck.
lowest_rope_z = min(v[2] for v in verts[rope_start_vertex:])

for i in range(rope_start_vertex, len(verts)):
    x, y, z = verts[i]

    if z < 0.016:
        weight = 1.0 - min(1.0, max(0.0, (z - 0.002) / 0.014))
        verts[i] = (x, y, max(0.0, z - lowest_rope_z * weight))


# ---------------------------------------------------------------------------
# Unravelled rope ends
# ---------------------------------------------------------------------------

def tapered_tube(points, radii, sides, material):
    frames = transport_frames(points)
    rings = []

    for p, radius, (u, v, tangent) in zip(points, radii, frames):
        ring = []

        for i in range(sides):
            a = TAU * i / sides
            radial = u * cos(a) + v * sin(a)
            co = p + radial * radius
            co.z = max(0.2, co.z)
            ring.append(vertex(co))

        rings.append(ring)

    closed_stack(rings, material)


for end_index in (0, -1):
    p = rope_points[end_index]
    u, v, tangent = rope_frames[end_index]

    outward = -tangent if end_index == 0 else tangent
    phase_offset = arc_lengths[end_index] * TAU / 73.0

    for j in range(3):
        a = phase_offset + TAU * j / 3.0 + rng.uniform(-0.15, 0.15)
        radial = u * cos(a) + v * sin(a)
        side = outward.cross(radial).normalized()

        if end_index == 0:
            length = rng.uniform(13.0, 22.0)
        else:
            length = rng.uniform(10.0, 18.0)

        curl = rng.uniform(-4.2, 4.6)

        q0 = p - outward * 5.5 + radial * 3.8
        q1 = p + outward * 1.0 + radial * 5.0

        q2 = (
            p + outward * (length * 0.58)
            + radial * 6.7
            + side * (curl * 0.3)
        )

        q3 = (
            p + outward * length
            + radial * rng.uniform(7.0, 10.5)
            + side * curl
        )

        q3.z -= rng.uniform(0.6, 3.0)

        tapered_tube(
            [q0, q1, q2, q3],
            [3.7, 3.65, 3.0, rng.uniform(1.6, 2.35)],
            5, FRAY
        )

    for j in range(8):
        group = j % 3

        a = (
            phase_offset
            + TAU * group / 3.0
            + rng.uniform(-0.47, 0.47)
        )

        radial = u * cos(a) + v * sin(a)
        side = outward.cross(radial).normalized()

        length = rng.uniform(12.0, 27.0)
        spread = rng.uniform(8.5, 15.0)
        sideways = rng.uniform(-6.0, 6.0)

        q0 = (
            p - outward * rng.uniform(1.0, 4.0)
            + radial * rng.uniform(4.3, 6.7)
        )

        q1 = p + outward * (length * 0.52) + radial * (spread * 0.68)

        q2 = (
            p + outward * length
            + radial * spread
            + side * sideways
        )

        q2.z -= rng.uniform(1.1, 5.2)

        tapered_tube(
            [q0, q1, q2],
            [1.58, 1.31, rng.uniform(0.67, 1.01)],
            4, FRAY
        )


# ---------------------------------------------------------------------------
# Small anchored colonies of barnacles
# ---------------------------------------------------------------------------

def barnacle(a, water_offset, radius, height, skew):
    z = 235.0

    for _ in range(3):
        p = shell_point(a, z)
        z = water_height(p.x, p.y) + water_offset

    center = shell_point(a, z)
    axis_u, axis_v, normal = shell_frame(a, z)

    rotation = rng.uniform(0.0, TAU)

    u = axis_u * cos(rotation) + axis_v * sin(rotation)
    v = -axis_u * sin(rotation) + axis_v * cos(rotation)

    sides = 7

    irregularity = [
        rng.uniform(0.88, 1.10) for _ in range(sides)
    ]

    lip_heights = [
        rng.uniform(-0.10, 0.09) for _ in range(sides)
    ]

    leaning = (
        u * (radius * skew)
        + v * (radius * rng.uniform(-0.13, 0.13))
    )

    rings = []

    for level in range(4):
        ring = []

        for i in range(sides):
            t = TAU * i / sides
            irregular = irregularity[i]

            if level == 0:
                r = radius * irregular
                h = -2.7
                shift = V((0.0, 0.0, 0.0))
                ellipse = 0.89

            elif level == 1:
                r = radius * irregular * (0.89 if i % 2 else 0.94)
                h = height * (0.36 + lip_heights[i] * 0.35)
                shift = leaning * 0.28
                ellipse = 0.88

            elif level == 2:
                r = radius * (0.44 + 0.035 * (i % 2)) * irregular
                h = height * (1.0 + lip_heights[i])
                shift = leaning
                ellipse = 0.72

            else:
                r = radius * 0.29 * irregular
                h = height * 0.56
                shift = leaning * 0.93
                ellipse = 0.54

            co = (
                center + shift
                + u * (r * cos(t))
                + v * (r * sin(t) * ellipse)
                + normal * h
            )

            ring.append(vertex(co))

        rings.append(ring)

    bridge(rings[0], rings[1], BARNACLE, False)
    bridge(rings[1], rings[2], BARNACLE, False)
    bridge(rings[2], rings[3], APERTURE, False)

    face(tuple(reversed(rings[0])), BARNACLE, False)
    face(rings[3], APERTURE, False)


barnacle_specs = [
    (0.536, -2.5, 10.9, 8.7, 0.13),
    (0.650, -7.2, 8.3, 6.8, -0.12),
    (0.603, 10.5, 6.7, 5.2, 0.18),
    (0.451, -13.0, 5.9, 4.6, -0.09),
    (-1.186, 1.0, 9.2, 7.0, 0.15),
    (-1.103, -9.0, 5.5, 4.1, -0.20),
    (2.429, -3.5, 7.3, 5.8, 0.08),
]

for spec in barnacle_specs:
    barnacle(*spec)


# ---------------------------------------------------------------------------
# Assemble a single mesh and verify closed components and outward normals
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)

assert triangle_count <= 6000, (
    "RoundBuoy triangle limit exceeded: %d" % triangle_count
)

mesh = bpy.data.meshes.new("RoundBuoy")
mesh.from_pydata(verts, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_materials[i]
    polygon.use_smooth = face_smooth[i]

rope_attribute = mesh.attributes.new(
    name="RopeFrame",
    type='FLOAT_VECTOR',
    domain='POINT'
)

for datum, values in zip(rope_attribute.data, rope_coordinates):
    datum.vector = values

wear_attribute = mesh.attributes.new(
    name="WearHistory",
    type='FLOAT_VECTOR',
    domain='POINT'
)

for datum, values in zip(wear_attribute.data, wear_coordinates):
    datum.vector = values

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

unvisited = set(bm.faces)

while unvisited:
    seed_face = unvisited.pop()
    component = [seed_face]
    pending = [seed_face]

    while pending:
        current = pending.pop()

        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in unvisited:
                    unvisited.remove(neighbor)
                    component.append(neighbor)
                    pending.append(neighbor)

    origin = component[0].verts[0].co.copy()
    signed_volume = 0.0

    for polygon in component:
        points = [v.co - origin for v in polygon.verts]
        p0 = points[0]

        for j in range(1, len(points) - 1):
            signed_volume += p0.dot(
                points[j].cross(points[j + 1])
            ) / 6.0

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges), (
    "RoundBuoy contains an open or non-manifold edge"
)

bm.to_mesh(mesh)
bm.free()
mesh.update()

mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("RoundBuoy", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

xmin = min(v.co.x for v in mesh.vertices)
xmax = max(v.co.x for v in mesh.vertices)
ymin = min(v.co.y for v in mesh.vertices)
ymax = max(v.co.y for v in mesh.vertices)
zmin = min(v.co.z for v in mesh.vertices)
zmax = max(v.co.z for v in mesh.vertices)

assert abs(xmax - xmin - 0.420) < 0.00001
assert abs(ymax - ymin - 0.420) < 0.00001
assert abs(xmax + xmin) < 0.00001
assert abs(ymax + ymin) < 0.00001
assert abs(zmin) < 0.00001
assert abs(zmax - 0.770) < 0.00001
