import bpy
import bmesh
import math
import random
from mathutils import Vector

# RoundBuoy
# Construction coordinates are millimetres. Mesh coordinates are metres.
# All markings, deposits and surface damage are procedural material detail.

random.seed(731946)
rng = random.Random(731946)
crust_rng = random.Random(912673)
fuzz_rng = random.Random(462831)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp
V = Vector

TEXEL_MM = 0.70
MIN_LINE = 2.0 * TEXEL_MM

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
        self.created = []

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
        self.created.append(n)
        if label:
            n.label = label
        return n

    def put(self, socket, value):
        if isinstance(value, Field):
            self.links.new(value.socket, socket)
        elif isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, Vector)):
            if socket.type == 'RGBA':
                socket.default_value = (
                    float(value[0]),
                    float(value[1]),
                    float(value[2]),
                    1.0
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

    def reduce(self, values, operation):
        values = list(values)

        while len(values) > 1:
            result = []

            for i in range(0, len(values), 2):
                if i + 1 < len(values):
                    result.append(
                        self.math(operation, values[i], values[i + 1])
                    )
                else:
                    result.append(values[i])

            values = result

        return values[0]

    def maximum_all(self, *values):
        return self.reduce(values, 'MAXIMUM')

    def minimum_all(self, *values):
        return self.reduce(values, 'MINIMUM')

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
        return Field(self, n.outputs["Result"])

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

    def cellular_distance(self, size, coord=None, label=""):
        p = self.p if coord is None else coord

        n = self.node("ShaderNodeTexVoronoi", label)
        n.voronoi_dimensions = '3D'
        n.feature = 'F1'
        n.distance = 'EUCLIDEAN'
        self.put(n.inputs["Vector"], p)
        self.put(n.inputs["Scale"], 1.0 / size)
        self.put(n.inputs["Randomness"], 1.0)

        return Field(self, n.outputs["Distance"]) * size

    def spot(self, center, inner, outer):
        return 1.0 - self.smooth(
            self.distance(self.p, center), inner, outer
        )

    def finish(self, color, roughness, height=None,
               strength=0.25, distance=0.001):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump", "Shallow surface relief")
            self.put(bump.inputs["Strength"], strength)
            self.put(bump.inputs["Distance"], distance)
            self.put(bump.inputs["Height"], height)
            self.put(self.bsdf.inputs["Normal"], bump.outputs["Normal"])

        parents = {}

        for link in self.links:
            parents.setdefault(link.to_node, []).append(link.from_node)

        depths = {self.out: 0, self.bsdf: 1}

        for node in [self.out, self.bsdf] + list(reversed(self.created[2:])):
            if node not in depths:
                continue

            for parent in parents.get(node, []):
                depths[parent] = max(
                    depths.get(parent, 0), depths[node] + 1
                )

        columns = {}

        for node in self.created:
            depth = depths.get(node, 1)
            y = columns.get(depth, 0)

            node.location = (-230 * depth, -y)

            if node.bl_idname in {
                "ShaderNodeTexNoise",
                "ShaderNodeTexVoronoi"
            }:
                step = 360
            elif node.bl_idname == "ShaderNodeBsdfPrincipled":
                step = 650
            elif node.bl_idname == "ShaderNodeMapRange":
                step = 265
            elif node.bl_idname == "ShaderNodeMix":
                step = 245
            else:
                step = 185

            columns[depth] = y + step

        return self.index


# ---------------------------------------------------------------------------
# Moulded shell profile and pressure dents
# ---------------------------------------------------------------------------

BODY_SIDES = 48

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

    fade = max(
        0.0,
        min(1.0, (z - 70.0) / 40.0, (700.0 - z) / 42.0)
    )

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

    slope = (
        shell_radius(a, z + 2.0) - shell_radius(a, z - 2.0)
    ) / 4.0

    upward = V((
        slope * sin(a), -slope * cos(a), 1.0
    )).normalized()

    normal = tangent.cross(upward).normalized()

    return tangent, upward, normal


def faceted_shell_point(a, z):
    angle_step = TAU / BODY_SIDES
    sector = (a % TAU) / angle_step
    i = int(math.floor(sector))
    f = sector - i

    a0 = i * angle_step
    a1 = (i + 1) * angle_step

    for j in range(1, len(profile)):
        r0, z0 = profile[j - 1]
        r1, z1 = profile[j]

        if z <= z1:
            t = max(0.0, min(1.0, (z - z0) / (z1 - z0)))

            def corner(angle, radius, height):
                r = shell_radius(angle, height, radius)
                return V((
                    r * sin(angle), -r * cos(angle), height
                ))

            p00 = corner(a0, r0, z0)
            p10 = corner(a1, r0, z0)
            p01 = corner(a0, r1, z1)
            p11 = corner(a1, r1, z1)

            return p00.lerp(p10, f).lerp(
                p01.lerp(p11, f), t
            )

    return shell_point(a, z)


def water_height(x, y):
    return (
        235.0
        + 7.0 * sin(0.019 * x + 0.008 * y + 0.35)
        + 5.0 * sin(0.027 * y - 0.004 * x - 0.8)
    )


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
# Weathered polyethylene
# ---------------------------------------------------------------------------

g = Surface(
    "RoundBuoy | Weathered orange polyethylene",
    (0.64, 0.082, 0.023)
)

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

micro = g.noise(
    2.85, 0.30, 0.50, 0.08,
    offset=(63.0, -35.0, 117.0),
    label="Fine chalky plastic grain"
)

chalk_grain = g.noise(
    3.9, 0.65, 0.52, 0.15,
    offset=(12.0, 72.0, 138.0),
    label="Oxidised polymer texture"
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
eye_zone = 1.0 - g.smooth(g.z, 69.0, 111.0)

contact = g.maximum_all(
    rub_field,
    under_zone * 0.90,
    neck_zone * 0.72
)

rub = g.smooth(
    contact * 0.74 + mottle * 0.29 + drag * 0.27,
    0.47, 0.98
)


# ---------------------------------------------------------------------------
# Shallow scratches and crushed nicks
# ---------------------------------------------------------------------------

# Angle, height, direction, half-length, width, bend, asymmetry, type.

score_specs = [
    (-0.670, 274.0, 0.38, 34.0, 1.85, 1.38, -0.21, 0),
    (-0.790, 252.0, -0.91, 13.0, 1.70, -0.55, 0.18, 0),
    (-0.590, 284.0, 1.10, 5.5, 2.45, 0.28, -0.10, 2),
    (-0.890, 510.0, -0.68, 21.0, 1.80, -0.96, 0.17, 1),
    (-0.753, 536.0, 0.27, 6.0, 2.25, 0.35, -0.22, 2),
    (-1.078, 489.0, 0.34, 13.0, 1.80, 0.65, 0.15, 1),
    (0.460, 461.0, 1.03, 37.0, 1.85, -1.63, 0.24, 0),
    (0.550, 493.0, -0.27, 8.0, 2.20, 0.32, -0.13, 2),
    (0.630, 378.0, -0.48, 28.0, 1.95, 1.11, -0.23, 0),
    (-1.380, 404.0, 0.17, 39.0, 1.80, -1.46, 0.18, 1),
    (-1.650, 370.0, 1.18, 17.0, 1.75, 0.58, -0.17, 0),
    (1.840, 312.0, -0.68, 30.0, 1.85, 1.15, 0.23, 0),
    (1.960, 292.0, 0.20, 6.5, 2.65, -0.33, -0.18, 2),
    (2.550, 187.0, 0.83, 21.0, 1.90, -0.94, 0.12, 0),
    (-2.640, 416.0, 0.34, 35.0, 1.85, 1.26, 0.17, 0),
    (2.130, 525.0, -0.53, 19.0, 1.80, -0.88, -0.17, 1),
    (-0.920, 157.0, 0.59, 24.0, 2.10, -1.06, 0.21, 0),
    (0.120, 632.0, -0.79, 15.0, 1.75, 0.64, -0.19, 0),
    (-0.318, 354.0, -0.13, 30.0, 1.75, -1.02, 0.16, 1),
    (-0.207, 361.0, 0.61, 8.5, 2.05, 0.37, -0.14, 2),
    (0.870, 340.0, 0.24, 17.0, 1.70, 0.62, 0.14, 1),
    (0.044, 182.0, -0.35, 15.0, 1.90, -0.54, 0.13, 0),
    (1.173, 209.0, 0.79, 9.0, 2.15, 0.34, -0.18, 2),
    (-2.051, 350.0, -0.29, 26.0, 1.75, 0.92, 0.16, 1),
]

dark_fields = []
pale_fields = []
nick_fields = []

scratch_wobble = (
    (grain - 0.5) * 0.48
    + (flake - 0.5) * 0.64
)

for a, z, direction, length, width, bend, asymmetry, kind in score_specs:
    center = faceted_shell_point(a, z)
    tangent, upward, normal = shell_frame(a, z)

    along = tangent * cos(direction) + upward * sin(direction)
    across = -tangent * sin(direction) + upward * cos(direction)

    delta = g.vsub(g.p, tuple(center))
    longitudinal = g.dot(delta, tuple(along))
    u = longitudinal / length
    u2 = u * u

    transverse = (
        g.dot(delta, tuple(across))
        - bend * u2 * (1.0 + asymmetry * u)
        + scratch_wobble
    )

    half_width = max(MIN_LINE * 0.5, width * 0.5)

    edge_distance = (
        abs(transverse)
        - half_width
        + (half_width + 0.5) * u2                # run out to a point at both ends
    )

    end_distance = abs(longitudinal) - length
    depth_distance = abs(g.dot(delta, tuple(normal))) - 14.0

    field = g.maximum_all(
        edge_distance,
        end_distance,
        depth_distance
    )

    if kind == 0:
        dark_fields.append(field)
    elif kind == 1:
        pale_fields.append(field)
    else:
        nick_fields.append(field)

dark_distance = g.minimum_all(*dark_fields)
pale_distance = g.minimum_all(*pale_fields)
nick_distance = g.minimum_all(*nick_fields)

broken = 0.30 + 0.70 * g.smooth(chips, 0.30, 0.62)   # scratches skip where the skin dips
score = (1.0 - g.smooth(dark_distance, -0.57, 0.64)) * broken
scrape = 1.0 - g.smooth(pale_distance, -0.61, 0.70)
nick = (1.0 - g.smooth(nick_distance, -0.62, 0.73)) * broken

cut_distance = g.minimum(dark_distance, nick_distance)

score_lip = (
    g.smooth(cut_distance, -0.62, 0.39)
    * (1.0 - g.smooth(cut_distance, 0.74, 2.23))
    * (0.62 + 0.38 * grain)
    * 0.12                                   # hardly raised, so no scratch looks outlined
)

scrape_lip = (
    g.smooth(pale_distance, -0.53, 0.48)
    * (1.0 - g.smooth(pale_distance, 0.86, 2.16))
    * 0.12
)

scrape = scrape * (
    0.77 + 0.23 * g.smooth(chips, 0.22, 0.76)
)

all_damage = g.maximum_all(score, scrape, nick)


# ---------------------------------------------------------------------------
# Sun damage, chalking, pits and rail abrasion
# ---------------------------------------------------------------------------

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

chalk_dust = (
    g.smooth(
        micro * 0.43
        + chalk_grain * 0.37
        + fine * 0.20,
        0.39, 0.71
    )
    * (0.24 + 0.43 * sun + 0.33 * chalk)
)

pit_distance = g.cellular_distance(
    7.7,
    coord=g.vadd(g.p, (29.7, -61.2, 75.4)),
    label="Small weathering pits"
)

pit_density = g.smooth(
    0.44 * mottle
    + 0.31 * flake
    + 0.25 * grain
    + 0.11 * chalk
    + 0.085 * rub,
    0.46, 0.71
)

pits = (
    (1.0 - g.smooth(pit_distance, 0.35, 1.35))
    * pit_density
)

rail_centers = [
    (-0.31, 356.0, 25.0, 96.0),
    (0.78, 372.0, 18.0, 86.0),
    (-1.49, 391.0, 27.0, 117.0),
    (1.88, 347.0, 16.0, 74.0),
    (-2.64, 389.0, 26.0, 95.0),
]

rail_patches = []

for angle, height_mm, inner, outer in rail_centers:
    rail_patches.append(
        g.spot(tuple(shell_point(angle, height_mm)), inner, outer)
    )

rail_contact = g.maximum_all(*rail_patches)

rail_height = (
    g.z
    + (mottle - 0.5) * 22.0
    + (large_chips - 0.5) * 11.0
)

rail_zone = 1.0 - g.smooth(
    abs(rail_height - 370.0), 17.0, 69.0
)

rail_coord = g.combine(
    g.x * 0.30 + g.z * 0.055,
    g.y * 0.35 - g.z * 0.049,
    g.z + (flake - 0.5) * 4.7 + (mottle - 0.5) * 9.5
)

rail_grain = g.noise(
    6.1, 0.9, 0.52, 0.19,
    coord=rail_coord,
    offset=(7.0, 141.0, -38.0),
    label="Dragged and polished rail contact"
)

rail_rub = (
    rail_zone
    * rail_contact
    * g.smooth(
        rail_grain * 0.50
        + drag * 0.23
        + chips * 0.15
        + large_chips * 0.12,
        0.34, 0.65
    )
)

rail_scuff = (
    rail_contact
    * rail_zone
    * g.smooth(
        rail_grain * 0.51
        + flake * 0.31
        + chalk_grain * 0.18,
        0.49, 0.70
    )
)

orange = g.mix(
    (0.453, 0.036, 0.009),
    (0.706, 0.078, 0.017),
    g.smooth(broad, 0.14, 0.85)
)

orange = g.mix(
    orange, (0.788, 0.138, 0.042),
    sun * 0.59
)

orange = g.mix(
    orange, (0.797, 0.228, 0.098),
    chalk * 0.52
)

orange = g.mix(
    orange, (0.815, 0.296, 0.144),
    chalk_dust * 0.20
)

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
    abrasion * 0.64
)

orange = g.mix(
    orange, (0.398, 0.043, 0.014),
    rail_rub * 0.44
)

orange = g.mix(
    orange, (0.825, 0.287, 0.119),
    rail_scuff * 0.57
)


# ---------------------------------------------------------------------------
# Worn 60 mm white painted band
# ---------------------------------------------------------------------------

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
    + rail_scuff * 0.164
)

paint_loss = g.smooth(erosion, 0.256, 0.405)

through_patch = g.smooth(
    paint_field * 0.67
    + large_chips * 0.35
    + flake * 0.24
    + drag * 0.14
    + rail_rub * 0.095,
    0.843, 1.017
)

paint_loss = g.maximum_all(
    paint_loss,
    through_patch,
    score,
    nick,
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

white = g.mix(
    white, (0.390, 0.348, 0.269),
    rail_rub * 0.35
)

color = g.mix(orange, white, paint)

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

color = g.mix(
    color, (0.155, 0.073, 0.034),
    pits * 0.30
)


# ---------------------------------------------------------------------------
# Parting seam and mechanical damage
# ---------------------------------------------------------------------------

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

color = g.mix(
    color, (0.848, 0.340, 0.164),
    score_lip * 0.48
)

color = g.mix(
    color, (0.846, 0.364, 0.198),
    scrape_lip * 0.21
)

score_color = g.mix(
    (0.165, 0.036, 0.012),
    (0.404, 0.062, 0.017),
    g.smooth(flake, 0.19, 0.81)
)

color = g.mix(
    color, score_color,
    score * (0.65 + grain * 0.19)
)

color = g.mix(
    color, (0.241, 0.049, 0.016),
    nick * 0.81
)

color = g.mix(
    color, (0.817, 0.339, 0.162),
    scrape * 0.59
)

collar_dirt = 1.0 - g.smooth(abs(g.z - 731.5), 0.9, 4.8)

color = g.mix(
    color, (0.101, 0.043, 0.012),
    collar_dirt * (0.39 + mottle * 0.53)
)


# ---------------------------------------------------------------------------
# Marine exposure and uneven brown-green film
# ---------------------------------------------------------------------------

marine_cloud = g.noise(
    82.0, 2.2, 0.57, 0.29,
    offset=(-32.0, 103.0, 88.0),
    label="Long submerged exposure"
)

marine_patch = g.noise(
    29.0, 1.7, 0.55, 0.32,
    offset=(133.0, -21.0, 47.0),
    label="Uneven biofilm coverage"
)

marine_grit = g.noise(
    6.3, 0.8, 0.50, 0.12,
    offset=(-68.0, -31.0, 153.0),
    label="Fine organic deposits"
)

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

film_limit = (
    water_delta
    + (marine_patch - 0.5) * 40.0
    + (marine_cloud - 0.5) * 63.0
    + (chips - 0.5) * 16.0
)

submerged = 1.0 - g.smooth(film_limit, -30.0, 30.0)

film_fringe = 1.0 - g.smooth(
    film_limit + (marine_grit - 0.5) * 8.0,
    -12.0, 51.0
)

water_deposit = (
    (1.0 - g.smooth(film_limit, -14.0, 23.0))
    * g.smooth(
        water_delta
        + (marine_cloud - 0.5) * 48.0
        + (marine_patch - 0.5) * 31.0,
        -108.0, -25.0
    )
)

# Project the horizontal direction onto a cylinder so stains follow
# the taper of the buoy down the lower shoulder.

horizontal = g.combine(g.x, g.y, 0.0)

radial_direction = g.vector('NORMALIZE', horizontal)
radial_x, radial_y, radial_z = g.separate(radial_direction)

weed_coord = g.combine(
    radial_x * 177.0
    + (marine_cloud - 0.5) * 8.5
    + (flake - 0.5) * 3.1
    + g.z * 0.036,
    radial_y * 177.0
    + (mottle - 0.5) * 9.0
    - (marine_patch - 0.5) * 3.0
    - g.z * 0.021,
    g.z * 0.225
)

weed_tracks = g.noise(
    9.5, 1.15, 0.54, 0.20,
    coord=weed_coord,
    offset=(34.0, 19.0, -22.0),
    label="Short soft trailing weed stains"
)

weed_breakup = g.noise(
    17.0, 1.35, 0.55, 0.21,
    coord=weed_coord,
    offset=(-39.0, 76.0, 55.0),
    label="Unequal weed stain lengths"
)

weed_length = (
    19.0 + 61.0 * weed_breakup
    + (marine_patch - 0.5) * 25.0
)

weed_stains = (
    g.smooth(
        weed_tracks * 0.58
        + weed_breakup * 0.25
        + marine_patch * 0.17,
        0.43, 0.64
    )
    * (1.0 - g.smooth(film_limit, -9.0, 15.0))
    * g.smooth(water_delta + weed_length, -14.0, 13.0)
)

# Directional wiped areas have independently warped ends and edges.
# Each contact follows a local direction across the curved surface.

wipe_specs = [
    (-0.93, 151.0, 0.71, 63.0, 15.0, 4.5, 0.94),
    (-0.61, 202.0, -0.32, 43.0, 8.5, -3.0, 0.75),
    (0.09, 175.0, 0.24, 44.0, 12.0, 3.4, 0.84),
    (0.91, 207.0, -0.62, 32.0, 7.0, 2.7, 0.72),
    (1.76, 152.0, 0.91, 51.0, 11.0, -4.1, 0.86),
    (2.48, 187.0, -0.37, 67.0, 17.0, 5.2, 0.95),
    (-2.36, 129.0, 0.57, 32.0, 9.0, -2.8, 0.75),
]

wipe_fields = []

for a, z, inclination, length, width, bend, strength in wipe_specs:
    center = faceted_shell_point(a, z)
    tangent, upward, normal = shell_frame(a, z)

    along = tangent * cos(inclination) + upward * sin(inclination)
    across = -tangent * sin(inclination) + upward * cos(inclination)

    delta = g.vsub(g.p, tuple(center))

    u = g.dot(delta, tuple(along))
    v = g.dot(delta, tuple(across))
    depth = abs(g.dot(delta, tuple(normal)))

    local_coord = g.combine(
        u * 0.29,
        v * 1.03,
        depth * 0.43
    )

    streak = g.noise(
        7.4, 1.0, 0.53, 0.20,
        coord=local_coord,
        offset=(a * 41.0, z * 0.37, 28.0),
        label="Directional film removal"
    )

    normalized_u = u / length

    transverse = (
        v
        - bend * normalized_u * normalized_u
        + (marine_patch - 0.5) * 8.0
        + (chips - 0.5) * 4.2
    )

    edge = (
        abs(transverse)
        - width * (0.87 + 0.25 * normalized_u)
        + (streak - 0.5) * width * 1.55
        + (marine_grit - 0.5) * 2.9
    )

    ends = (
        abs(u)
        - length
        + (flake - 0.5) * 19.0
        + (streak - 0.5) * 15.0
    )

    wipe_shape = (
        (1.0 - g.smooth(edge, -3.4, 5.1))
        * (1.0 - g.smooth(ends, -11.0, 8.5))
        * (1.0 - g.smooth(depth, 17.0, 29.0))
    )

    wipe_fields.append(
        wipe_shape
        * strength
        * (0.41 + 0.59 * g.smooth(streak, 0.25, 0.67))
    )

wipe = g.maximum_all(*wipe_fields)

eye_wear = (
    eye_zone
    * g.smooth(
        drag * 0.43
        + marine_patch * 0.32
        + grain * 0.25,
        0.53, 0.75
    )
)

wipe = g.maximum_all(
    wipe,
    eye_wear * 0.66,
    all_damage * 0.91,
    score_lip * 0.70
)

film_variation = g.smooth(
    marine_cloud * 0.32
    + marine_patch * 0.34
    + flake * 0.19
    + marine_grit * 0.15,
    0.30, 0.71
)

film_amount = g.clamp(
    submerged * (0.36 + 0.37 * film_variation)
    + film_fringe * 0.065
    + water_deposit * 0.15
    + weed_stains * 0.12
    + eye_zone * 0.18,
    0.0, 0.94
)

film_amount = film_amount * (1.0 - wipe * 0.91)

film_color = g.mix(
    (0.100, 0.073, 0.025),
    (0.173, 0.149, 0.051),
    g.smooth(
        marine_patch * 0.56
        + marine_grit * 0.44,
        0.20, 0.81
    )
)

film_color = g.mix(
    film_color, (0.055, 0.076, 0.020),
    g.smooth(
        marine_cloud * 0.57
        + flake * 0.43,
        0.38, 0.70
    ) * 0.77
)

film_color = g.mix(
    film_color, (0.032, 0.044, 0.013),
    g.clamp(
        0.57 * water_deposit
        + 0.77 * eye_zone
        + 0.19 * weed_stains
    )
)

color = g.mix(color, film_color, film_amount)

weed_color = g.mix(
    (0.025, 0.050, 0.014),
    (0.122, 0.142, 0.038),
    marine_grit
)

color = g.mix(
    color, weed_color,
    weed_stains * (1.0 - wipe) * 0.66
)

under_dirt = (
    under_zone
    * g.smooth(
        broad * 0.27
        + flake * 0.43
        + drag * 0.30,
        0.23, 0.695
    )
)

color = g.mix(
    color, (0.079, 0.061, 0.020),
    under_dirt * (1.0 - 0.79 * wipe) * 0.48
)


# ---------------------------------------------------------------------------
# Dried salt, drainage and localized mineral residue
# ---------------------------------------------------------------------------

salt_coord = g.combine(
    g.x + (mottle - 0.5) * 4.5,
    g.y + (large_chips - 0.5) * 5.5,
    g.z * 0.34
)

salt_drain = g.noise(
    16.5, 1.45, 0.56, 0.32,
    coord=salt_coord,
    offset=(16.0, -63.0, 43.0),
    label="Dried salt run-off"
)

splash = (
    1.0 - g.smooth(
        abs(water_delta - 31.0 + (mottle - 0.5) * 30.0),
        7.0, 57.0
    )
)

salt_field = (
    salt_drain * 0.36
    + flake * 0.24
    + fine * 0.16
    + large_chips * 0.24
    + splash * 0.087
    + neck_zone * 0.077
    + dry_field * 0.102
    + rub * 0.037
)

salt = (
    g.smooth(salt_field, 0.677, 0.816)
    * (1.0 - wet * 0.53)
    * (1.0 - film_amount * 0.94)
)

salt_bloom = (
    g.smooth(
        0.49 * salt_drain
        + 0.29 * mottle
        + 0.22 * flake
        + 0.16 * dry_field,
        0.550, 0.798
    )
    * (0.10 + 0.90 * dry_field)
    * (1.0 - wet * 0.64)
)

color = g.mix(
    color, (0.697, 0.527, 0.359),
    salt_bloom * 0.25
)

color = g.mix(
    color, (0.751, 0.727, 0.602),
    salt * 0.65
)


# ---------------------------------------------------------------------------
# Two irregular colonies of low, broken barnacle bases
# Texture and shallow bump only. Maximum outer diameter is 5.9 mm.
# ---------------------------------------------------------------------------

def crust_centers(angle, water_offset, count, extent, rotation):
    z = 235.0

    for _ in range(4):
        p = faceted_shell_point(angle, z)
        z = water_height(p.x, p.y) + water_offset

    _, upward, _ = shell_frame(angle, z)
    radius = shell_radius(angle, z)

    points = [(0.0, 0.0)]

    for _ in range(count - 1):
        accepted = False

        for _attempt in range(260):
            parent = crust_rng.choice(points)
            a = crust_rng.uniform(0.0, TAU)
            spacing = crust_rng.uniform(3.68, 4.42)

            x = parent[0] + cos(a) * spacing
            y = parent[1] + sin(a) * spacing

            if abs(y) > 9.8:
                continue

            if abs(x) > extent:
                continue

            if min(
                (x - px) ** 2 + (y - py) ** 2
                for px, py in points
            ) < 3.35 ** 2:
                continue

            points.append((x, y))
            accepted = True
            break

        if not accepted:
            break

    result = []

    for x, y in points:
        horizontal = x * cos(rotation) - y * sin(rotation)
        vertical = x * sin(rotation) + y * cos(rotation)

        a = angle + horizontal / radius
        h = z + vertical * upward.z

        center = faceted_shell_point(a, h)
        ring_radius = crust_rng.uniform(1.58, 1.78)

        result.append((tuple(center), ring_radius))

    return result


crust_specs = (
    crust_centers(0.555, -4.2, 31, 22.0, 0.28)
    + crust_centers(-1.172, -8.4, 18, 15.0, -0.49)
)

crust_fields = []
crust_footprints = []

for center, radius in crust_specs:
    d = g.distance(g.p, center)
    crust_fields.append(abs(d - radius))
    crust_footprints.append(d - radius)

ring_distance = g.minimum_all(*crust_fields)
crust_footprint = g.minimum_all(*crust_footprints)

crust_grain = g.noise(
    3.25, 0.35, 0.50, 0.12,
    offset=(85.0, 99.0, -38.0),
    label="Crumbled calcareous edges"
)

crust_breakup = g.noise(
    4.8, 0.65, 0.53, 0.17,
    offset=(-54.0, 47.0, 175.0),
    label="Missing barnacle shell fragments"
)

crust_stain = g.noise(
    11.0, 1.05, 0.54, 0.15,
    offset=(31.0, -62.0, 44.0),
    label="Weathered shell staining"
)

ring_ridge = 1.0 - g.smooth(
    ring_distance, 0.34, 1.17
)

ring_breaks = g.smooth(
    crust_breakup * 0.68
    + crust_grain * 0.32,
    0.335, 0.501
)

crust = 0.0 * (                              # only the pale stain stays: the shell rings looked drawn
    ring_ridge
    * ring_breaks
    * (0.78 + 0.22 * crust_stain)
)

crust_residue = (
    (1.0 - g.smooth(crust_footprint, 0.1, 1.16))
    * g.smooth(
        crust_stain * 0.61 + crust_grain * 0.39,
        0.28, 0.64
    )
)

color = g.mix(
    color, (0.317, 0.307, 0.230),
    crust_residue * 0.34
)

crust_color = g.mix(
    (0.332, 0.325, 0.263),
    (0.647, 0.626, 0.523),
    g.smooth(
        crust_stain * 0.48
        + crust_grain * 0.52,
        0.20, 0.78
    )
)

color = g.mix(color, crust_color, crust * 0.96)


# ---------------------------------------------------------------------------
# Plastic roughness and shallow normal relief
# ---------------------------------------------------------------------------

roughness = g.clamp(
    0.365
    + sun * 0.105
    + chalk * 0.119
    + chalk_dust * 0.071
    + (grain - 0.5) * 0.125
    + (micro - 0.5) * 0.092
    + paint * 0.074
    - polished * 0.105
    - rail_rub * 0.079
    + rail_scuff * 0.063
    + abrasion * 0.084
    - wet * 0.112
    + film_amount * 0.235
    + weed_stains * 0.047
    + salt * 0.181
    + transfer * 0.050
    + pits * 0.062
    + crust * 0.176,
    0.195, 0.845
)

height = (
    0.48
    + (grain - 0.5) * 0.092
    + (fine - 0.5) * 0.073
    + (micro - 0.5) * 0.128
    + (chalk_grain - 0.5) * (0.047 + chalk * 0.064)
    + (flake - 0.5) * 0.050
    + paint * 0.156
    - paint_margin * 0.040
    - score * 0.205
    - nick * 0.252
    + score_lip * 0.066
    + scrape_lip * 0.037
    - scrape * 0.107
    - abrasion * 0.073
    - rail_rub * 0.056
    - rail_scuff * 0.062
    - pits * 0.187
    + salt * 0.158
    + film_amount * (0.060 + marine_grit * 0.068)
    + weed_stains * 0.064
    + crust * (0.265 + crust_grain * 0.087)
    + crust_residue * 0.025
    - seam_dirt * 0.060
)

BODY = g.finish(color, roughness, height, 0.40, 0.00135)


# ---------------------------------------------------------------------------
# Aged amber closure
# ---------------------------------------------------------------------------

g = Surface(
    "RoundBuoy | Aged amber closure",
    (0.59, 0.224, 0.023)
)

cap_cloud = g.noise(37.0, 2.0, 0.56, 0.24)
cap_grain = g.noise(8.5, 1.25, 0.54, 0.14)

cap_salt = g.noise(
    14.0, 1.65, 0.58, 0.17,
    offset=(13.0, 28.0, -42.0)
)

cap_micro = g.noise(
    3.2, 0.40, 0.50, 0.08,
    offset=(62.0, -24.0, 73.0)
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
    + (cap_micro - 0.5) * 0.08
    + cap_wear * 0.193
    + cap_top * 0.053
)

cap_height = (
    0.50
    + (cap_grain - 0.5) * 0.17
    + (cap_micro - 0.5) * 0.083
    + cap_wear * 0.091
    - cap_transfer * 0.068
)

AMBER = g.finish(cap_color, cap_rough, cap_height, 0.27, 0.00085)


# ---------------------------------------------------------------------------
# Old, stained grey-green laid rope
# ---------------------------------------------------------------------------

g = Surface(
    "RoundBuoy | Salt worn grey-green rope",
    (0.146, 0.172, 0.124)
)

rx, ry, arc = g.attribute("RopeFrame")
theta = g.math('ARCTAN2', ry, rx)

rope_age = g.noise(
    43.0, 2.1, 0.58, 0.26,
    label="Age variation along the rope"
)

rope_stain = g.noise(
    16.0, 1.7, 0.55, 0.18,
    offset=(11.0, 73.0, -44.0),
    label="Ground-in dirt"
)

rope_grit = g.noise(
    5.2, 0.85, 0.51, 0.11,
    offset=(33.0, -56.0, 22.0),
    label="Salt and individual fibres"
)

rope_green = g.noise(
    28.0, 1.8, 0.58, 0.32,
    offset=(-71.0, -23.0, 137.0),
    label="Algae and organic staining"
)

lay_angle = theta - arc * (TAU / 73.0)

phase = (
    lay_angle * 3.0
    + (rope_age - 0.5) * 0.31
    + (rope_stain - 0.5) * 0.16
)

strand = g.cosine(phase)

valley = 1.0 - g.smooth(strand, -0.96, -0.26)
crown = g.smooth(strand, -0.23, 0.91)

yarn_angle = (
    theta
    - arc * 0.025
    - g.sine(phase) * 0.115
    + (rope_stain - 0.5) * 0.19
)

yarn_coord = g.combine(
    g.cosine(yarn_angle) * 9.5,
    g.sine(yarn_angle) * 9.5,
    arc * 0.135
)

yarn = g.noise(
    3.7, 0.65, 0.51, 0.12,
    coord=yarn_coord,
    label="Individual twisted yarn bundles"
)

yarn_fine_coord = g.combine(
    g.cosine(yarn_angle + 0.13) * 9.5,
    g.sine(yarn_angle + 0.13) * 9.5,
    arc * 0.205
)

yarn_detail = g.noise(
    2.9, 0.35, 0.50, 0.08,
    coord=yarn_fine_coord,
    offset=(7.0, 19.0, 22.0),
    label="Fine exposed yarns"
)

yarn_ridge = g.smooth(
    yarn * 0.72 + yarn_detail * 0.28,
    0.37, 0.66
)

fiber_shadow = 1.0 - g.smooth(
    yarn * 0.63 + yarn_detail * 0.37,
    0.29, 0.48
)

fuzzy_surface = (
    g.smooth(
        yarn_detail * 0.44
        + rope_grit * 0.35
        + yarn * 0.21,
        0.45, 0.70
    )
    * (0.28 + 0.72 * crown)
)

rope_wet = 1.0 - g.smooth(g.z, 8.0, 126.0)
rope_eye = 1.0 - g.smooth(g.z, 53.0, 103.0)

rope_dirt = g.smooth(
    rope_stain * 0.41
    + rope_age * 0.24
    + rope_grit * 0.20
    + valley * 0.15
    + rope_eye * 0.13,
    0.43, 0.74
)

green_stain = g.smooth(
    rope_green * 0.44
    + rope_age * 0.23
    + rope_stain * 0.19
    + rope_grit * 0.14
    + rope_eye * 0.12,
    0.38, 0.71
)

rope_color = g.mix(
    (0.058, 0.077, 0.057),
    (0.268, 0.296, 0.226),
    g.smooth(rope_age, 0.17, 0.82)
)

rope_color = g.mix(
    rope_color, (0.337, 0.355, 0.278),
    crown * yarn_ridge * 0.65
)

rope_color = g.mix(
    rope_color, (0.045, 0.057, 0.040),
    fiber_shadow * 0.48
)

rope_color = g.mix(
    rope_color, (0.026, 0.037, 0.026),
    valley * 0.73
)

rope_color = g.mix(
    rope_color, (0.058, 0.086, 0.032),
    green_stain * 0.69
)

rope_color = g.mix(
    rope_color, (0.049, 0.043, 0.023),
    rope_dirt * 0.67
)

rope_color = g.mix(
    rope_color, (0.063, 0.071, 0.041),
    rope_wet * rope_stain * 0.44
)

rope_color = g.mix(
    rope_color, (0.389, 0.382, 0.310),
    g.smooth(rope_stain, 0.60, 0.80) * crown * 0.43
)

rope_color = g.mix(
    rope_color, (0.398, 0.400, 0.318),
    fuzzy_surface * (1.0 - rope_dirt * 0.63) * 0.39
)

rope_rough = g.clamp(
    0.665
    + (yarn - 0.5) * 0.11
    + (yarn_detail - 0.5) * 0.13
    - rope_wet * 0.127
    + valley * 0.038
    + rope_dirt * 0.041
    + fuzzy_surface * 0.104,
    0.39, 0.86
)

rope_height = (
    0.46
    - valley * 0.37
    + crown * 0.13
    + (yarn - 0.5) * 0.22
    + (yarn_detail - 0.5) * 0.135
    + yarn_ridge * 0.107
    - fiber_shadow * 0.076
    + fuzzy_surface * 0.067
    + (rope_grit - 0.5) * 0.059
)

ROPE = g.finish(rope_color, rope_rough, rope_height, 0.51, 0.00195)


# ---------------------------------------------------------------------------
# Unravelled fibres and loose fuzz
# ---------------------------------------------------------------------------

g = Surface(
    "RoundBuoy | Dirty unravelled yarns",
    (0.251, 0.266, 0.202)
)

fiber_noise = g.noise(7.4, 1.4, 0.56, 0.10)
fiber_age = g.noise(24.0, 1.8, 0.54, 0.15)

fiber_grain = g.noise(
    3.0, 0.35, 0.50, 0.09,
    offset=(23.0, -64.0, 17.0)
)

fiber_green = g.noise(
    28.0, 1.8, 0.58, 0.32,
    offset=(-71.0, -23.0, 137.0)
)

fiber_dirt = g.noise(
    12.0, 1.1, 0.55, 0.19,
    offset=(33.0, 27.0, -58.0)
)

fiber_low = 1.0 - g.smooth(g.z, 38.0, 126.0)

fiber_color = g.mix(
    (0.101, 0.123, 0.087),
    (0.389, 0.393, 0.301),
    fiber_noise * 0.43 + fiber_age * 0.37 + fiber_grain * 0.20
)

fiber_color = g.mix(
    fiber_color, (0.072, 0.103, 0.043),
    g.smooth(
        fiber_green + fiber_low * 0.15,
        0.39, 0.78
    ) * 0.60
)

fiber_color = g.mix(
    fiber_color, (0.053, 0.048, 0.026),
    g.smooth(
        fiber_dirt + fiber_low * 0.13,
        0.49, 0.82
    ) * 0.54
)

fiber_height = (
    0.5
    + (fiber_noise - 0.5) * 0.24
    + (fiber_grain - 0.5) * 0.26
)

FRAY = g.finish(
    fiber_color,
    0.715 + (fiber_grain - 0.5) * 0.12 - fiber_low * 0.057,
    fiber_height,
    0.31,
    0.00072
)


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


# ---------------------------------------------------------------------------
# Short collar and domed amber cap
# ---------------------------------------------------------------------------

lathe([
    (37.0, 693.0),
    (38.0, 699.0),
    (36.8, 704.0),
    (32.0, 710.5),
    (29.8, 717.0),
    (29.8, 731.0),
    (27.0, 735.0),
], 16, BODY, PI / 16.0)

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
# Reinforced moulded eye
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
# Continuous rope threaded through the eye and tied in a working half hitch
# ---------------------------------------------------------------------------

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

        curvature = (
            (before - current).length
            + (current - after).length
        )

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
            points.append(
                hermite(p0, p1, p2, p3, j / count)
            )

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

        ring.append(
            vertex(co, (cos(a), sin(a), length))
        )

    rope_rings.append(ring)

closed_stack(rope_rings, ROPE, True, FRAY)

lowest_rope_z = min(v[2] for v in verts[rope_start_vertex:])

for i in range(rope_start_vertex, len(verts)):
    x, y, z = verts[i]

    if z < 0.016:
        weight = 1.0 - min(
            1.0, max(0.0, (z - 0.002) / 0.014)
        )

        verts[i] = (
            x, y, max(0.0, z - lowest_rope_z * weight)
        )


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
        a = (
            phase_offset
            + TAU * j / 3.0
            + rng.uniform(-0.15, 0.15)
        )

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

        q1 = (
            p + outward * (length * 0.52)
            + radial * (spread * 0.68)
        )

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
# Loose yarns lifted from the worked rope surface
# ---------------------------------------------------------------------------

def loose_yarn(index, angle, length, lift, curl, direction):
    p = rope_points[index]
    u, v, tangent = rope_frames[index]

    radial = u * cos(angle) + v * sin(angle)
    side = tangent.cross(radial).normalized()

    along = tangent * direction

    q0 = p + radial * 7.5

    q1 = (
        p + radial * (9.6 + lift * 0.66)
        + along * (length * 0.48)
        + side * (curl * 0.25)
    )

    q2 = (
        p + radial * (9.5 + lift)
        + along * length
        + side * curl
    )

    q2.z -= fuzz_rng.uniform(0.15, 1.35)

    if min(q0.z, q1.z, q2.z) < 2.0:
        return False

    tapered_tube(
        [q0, q1, q2],
        [
            fuzz_rng.uniform(0.82, 1.08),
            fuzz_rng.uniform(0.66, 0.88),
            fuzz_rng.uniform(0.36, 0.59)
        ],
        3, FRAY
    )

    return True


fuzz_ranges = [
    (1, 8, 8),
    (9, 15, 4),
    (45, 57, 5),
    (60, 71, 7),
]

for lo, hi, count in fuzz_ranges:
    made = 0

    for _attempt in range(120):
        if made >= count:
            break

        index = fuzz_rng.randint(lo, hi)
        p = rope_points[index]

        if p.z < 19.0:
            continue

        u, v, tangent = rope_frames[index]

        angle = (
            arc_lengths[index] * TAU / 73.0
            + TAU * fuzz_rng.randrange(3) / 3.0
            + fuzz_rng.uniform(-0.56, 0.56)
        )

        radial = u * cos(angle) + v * sin(angle)

        if radial.y > 0.52 and fuzz_rng.random() < 0.77:
            continue

        if p.z > 90.0:
            horizontal = V((p.x, p.y, 0.0))

            if horizontal.length > 0.001:
                horizontal.normalize()

                if radial.dot(horizontal) < -0.25:
                    continue

        length = fuzz_rng.uniform(4.3, 11.7)
        lift = fuzz_rng.uniform(1.9, 5.4)
        curl = fuzz_rng.uniform(-3.2, 3.2)
        direction = -1.0 if fuzz_rng.random() < 0.47 else 1.0

        if loose_yarn(index, angle, length, lift, curl, direction):
            made += 1


# ---------------------------------------------------------------------------
# Assemble the single static prop and verify topology and dimensions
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

assert all(edge.is_contiguous for edge in bm.edges), (
    "RoundBuoy contains inconsistent face winding"
)

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert len(mesh.uv_layers) == 0
assert mesh.attributes.get("RopeFrame") is not None
assert mesh.attributes.get("WearHistory") is not None

for mat in materials:
    principled_nodes = [
        node for node in mat.node_tree.nodes
        if node.bl_idname == "ShaderNodeBsdfPrincipled"
    ]

    assert len(principled_nodes) == 1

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
