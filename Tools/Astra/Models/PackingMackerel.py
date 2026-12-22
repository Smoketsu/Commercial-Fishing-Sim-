import bpy
import math
import random
from mathutils import Vector

# PackingMackerel
# Atlantic mackerel, 360 mm overall.
# Construction dimensions are millimetres. Mesh dimensions are metres.
# The head faces -Y, the dorsal edge faces -X and the exposed flank faces +Z.

random.seed(731947)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp

verts = []
faces = []
face_mats = []
anatomy = []
details = []
rays = []
sharp_edges = set()
materials = []


# ---------------------------------------------------------------------------
# Numerical helpers
# ---------------------------------------------------------------------------

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, w):
    return exp(-(x / w) ** 2)


def window(x, a, b, c, d):
    return smooth(a, b, x) * (1.0 - smooth(c, d, x))


def interpolate(table, x, column):
    if x <= table[0][0]:
        return table[0][column]
    if x >= table[-1][0]:
        return table[-1][column]

    i = 0
    while table[i + 1][0] < x:
        i += 1

    def slope(j):
        return (
            (table[j + 1][column] - table[j][column]) /
            (table[j + 1][0] - table[j][0])
        )

    def tangent(j):
        if j == 0:
            return slope(0)
        if j == len(table) - 1:
            return slope(j - 1)
        a = slope(j - 1)
        b = slope(j)
        if a * b <= 0.0:
            return 0.0
        return 2.0 * a * b / (a + b)

    dx = table[i + 1][0] - table[i][0]
    t = (x - table[i][0]) / dx
    t2 = t * t
    t3 = t2 * t

    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * table[i][column] +
        (t3 - 2.0 * t2 + t) * dx * tangent(i) +
        (-2.0 * t3 + 3.0 * t2) * table[i + 1][column] +
        (t3 - t2) * dx * tangent(i + 1)
    )


# ---------------------------------------------------------------------------
# Material utilities
# ---------------------------------------------------------------------------

def rgb(r, g, b):
    return (r, g, b, 1.0)


def new_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()

    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (1800, 100)

    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (2120, 100)
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    index = len(materials)
    materials.append(mat)
    return index, tree, shader


class Graph:
    def __init__(self, tree):
        self.tree = tree
        self.count = 0

    def node(self, kind, label=""):
        n = self.tree.nodes.new(kind)
        n.label = label
        n.location = (
            -3500 + (self.count % 16) * 280,
            1450 - (self.count // 16) * 340
        )
        self.count += 1
        return n

    def feed(self, value, socket):
        if hasattr(value, "is_output"):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = op
        self.feed(a, n.inputs[0])
        if b is not None:
            self.feed(b, n.inputs[1])
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def sine(self, a):
        return self.math("SINE", a)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def saturate(self, value):
        return self.minimum(self.maximum(value, 0.0), 1.0)

    def remap(self, value, a, b, low=0.0, high=1.0):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHERSTEP'
        n.clamp = True
        self.feed(value, n.inputs[0])
        self.feed(a, n.inputs[1])
        self.feed(b, n.inputs[2])
        self.feed(low, n.inputs[3])
        self.feed(high, n.inputs[4])
        return n.outputs[0]

    def mix(self, fac, a, b, label=""):
        n = self.node("ShaderNodeMix", label)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.feed(fac, n.inputs[0])
        self.feed(a, n.inputs[6])
        self.feed(b, n.inputs[7])
        return n.outputs[2]

    def ramp(self, fac, stops, label="", interpolation='EASE'):
        n = self.node("ShaderNodeValToRGB", label)
        ramp = n.color_ramp
        ramp.interpolation = interpolation

        ramp.elements[0].position = stops[0][0]
        ramp.elements[0].color = stops[0][1]
        ramp.elements[1].position = stops[-1][0]
        ramp.elements[1].color = stops[-1][1]

        for pos, color in stops[1:-1]:
            e = ramp.elements.new(pos)
            e.color = color

        self.feed(fac, n.inputs[0])
        return n.outputs["Color"]

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs["Vector"]

    def separate(self, value):
        n = self.node("ShaderNodeSeparateXYZ")
        self.feed(value, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.feed(x, n.inputs[0])
        self.feed(y, n.inputs[1])
        self.feed(z, n.inputs[2])
        return n.outputs[0]

    def vector(self, op, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = op
        self.feed(a, n.inputs[0])
        if op == 'SCALE':
            self.feed(b, n.inputs["Scale"])
        else:
            self.feed(b, n.inputs[1])
        return n.outputs[0]

    def millimetres(self):
        n = self.node("ShaderNodeTexCoord", "Object coordinates in mm")
        return self.vector("SCALE", n.outputs["Object"], 1000.0)

    def noise(self, vector, scale, octaves=3.0, roughness=0.55,
              distortion=0.0, label=""):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        self.feed(vector, n.inputs["Vector"])
        self.feed(scale, n.inputs["Scale"])
        self.feed(octaves, n.inputs["Detail"])
        self.feed(roughness, n.inputs["Roughness"])
        self.feed(distortion, n.inputs["Distortion"])
        return n.outputs["Fac"]

    def bump(self, height, strength, distance, normal=None, label=""):
        n = self.node("ShaderNodeBump", label)
        self.feed(height, n.inputs["Height"])
        self.feed(strength, n.inputs["Strength"])
        self.feed(distance, n.inputs["Distance"])
        if normal is not None:
            self.feed(normal, n.inputs["Normal"])
        return n.outputs["Normal"]


# ---------------------------------------------------------------------------
# Wet blue-green skin and silver countershading
# ---------------------------------------------------------------------------

SKIN, tree, shader = new_material("PackingMackerel | Wet Atlantic skin")
g = Graph(tree)

p = g.millimetres()
s, u, mouth_distance = g.separate(g.attribute("Anatomy"))
shadow, bone, plate = g.separate(g.attribute("Detail"))

clouds = g.noise(p, 0.039, 3.5, 0.57, 0.23, "Subcutaneous pigmentation")
flecks = g.noise(p, 0.184, 3.0, 0.59, 0.19, "Pigment breakup")
grain = g.noise(p, 1.42, 2.5, 0.54, 0.08, "Wet film variation")

cloud_delta = g.sub(clouds, 0.5)
fleck_delta = g.sub(flecks, 0.5)

chromatic_u = g.add(
    u,
    g.add(g.mul(cloud_delta, 0.235), g.mul(fleck_delta, 0.070))
)
transverse = g.saturate(g.add(0.5, g.mul(chromatic_u, 0.5)))

color = g.ramp(transverse, [
    (0.000, rgb(0.010, 0.038, 0.060)),
    (0.070, rgb(0.014, 0.070, 0.100)),
    (0.153, rgb(0.021, 0.121, 0.146)),
    (0.240, rgb(0.031, 0.179, 0.175)),
    (0.316, rgb(0.054, 0.228, 0.228)),
    (0.383, rgb(0.104, 0.263, 0.300)),
    (0.441, rgb(0.213, 0.369, 0.417)),
    (0.486, rgb(0.343, 0.478, 0.520)),
    (0.543, rgb(0.476, 0.574, 0.592)),
    (0.620, rgb(0.574, 0.603, 0.597)),
    (0.705, rgb(0.661, 0.671, 0.620)),
    (0.815, rgb(0.756, 0.772, 0.739)),
    (1.000, rgb(0.826, 0.838, 0.804)),
], "Petrol blue back to clean white belly")

flank = g.mul(
    g.remap(u, -0.42, -0.03),
    g.remap(u, 0.86, 0.35)
)

pearl_field = g.noise(
    g.vector("MULTIPLY", p, (0.105, 0.029, 0.089)),
    1.0, 2.8, 0.55, 0.54, "Broken nacre patches"
)

pearl = g.ramp(pearl_field, [
    (0.170, rgb(0.239, 0.410, 0.510)),
    (0.340, rgb(0.337, 0.532, 0.602)),
    (0.435, rgb(0.478, 0.581, 0.672)),
    (0.510, rgb(0.701, 0.499, 0.551)),
    (0.580, rgb(0.755, 0.620, 0.455)),
    (0.665, rgb(0.702, 0.665, 0.435)),
    (0.810, rgb(0.396, 0.605, 0.537)),
], "Muted pink and gold iridescence")

color = g.mix(g.mul(flank, 0.355), color, pearl)

# Twenty-seven individually spaced bars, with independent curvature,
# branching, width variation and soft termination near the mid-flank.
bar_centres = [
    65.5, 75.6, 84.2, 95.9, 103.3, 113.8, 122.7,
    134.0, 140.9, 151.3, 160.7, 168.5, 179.2, 186.0,
    195.8, 204.1, 211.0, 220.7, 227.0, 234.9, 243.9,
    250.7, 258.9, 265.1, 273.2, 279.8, 286.2, 293.0
]

phase_stops = []
for i, position in enumerate(bar_centres):
    v = i / (len(bar_centres) - 1)
    phase_stops.append((position / 360.0, rgb(v, v, v)))

phase_color = g.ramp(
    g.mul(s, 1.0 / 360.0),
    phase_stops,
    "Unequal dorsal bar spacing",
    'LINEAR'
)
phase, unused_y, unused_z = g.separate(phase_color)
phase = g.mul(phase, float(len(bar_centres) - 1))

broad_warp = g.noise(
    g.vector("MULTIPLY", p, (0.055, 0.031, 0.055)),
    1.0, 2.4, 0.54, 0.44
)
small_warp = g.noise(
    g.vector("MULTIPLY", p, (0.134, 0.076, 0.125)),
    1.0, 2.6, 0.57, 0.35
)
edge_noise = g.noise(p, 0.39, 2.2, 0.56, 0.17)

turn = g.sine(
    g.add(
        g.add(g.mul(u, 12.9), g.mul(s, 0.057)),
        g.mul(g.sub(broad_warp, 0.5), 5.8)
    )
)
phase = g.add(
    phase,
    g.add(
        g.mul(turn, 0.132),
        g.add(
            g.mul(g.sub(broad_warp, 0.5), 1.36),
            g.add(
                g.mul(g.sub(small_warp, 0.5), 0.79),
                g.mul(g.sub(edge_noise, 0.5), 0.092)
            )
        )
    )
)

width_noise = g.noise(
    g.vector("MULTIPLY", p, (0.075, 0.124, 0.081)),
    1.0, 2.3, 0.56, 0.21
)
threshold = g.add(
    0.405,
    g.add(
        g.mul(g.sub(width_noise, 0.5), 1.38),
        g.mul(cloud_delta, 0.37)
    )
)
threshold = g.add(
    threshold,
    g.mul(g.remap(u, -0.43, 0.025), 0.15)
)

wave = g.sine(g.mul(phase, TAU))
primary = g.remap(g.sub(wave, threshold), -0.225, 0.172)

fork_field = g.noise(
    g.vector("MULTIPLY", p, (0.086, 0.050, 0.083)),
    1.0, 2.1, 0.52, 0.29
)
fork_weight = g.mul(
    g.remap(fork_field, 0.525, 0.715),
    g.mul(g.remap(u, -0.96, -0.72), g.remap(u, -0.06, -0.33))
)
fork_phase = g.add(
    phase,
    g.add(0.29, g.mul(g.sub(small_warp, 0.5), 0.85))
)
fork = g.mul(
    g.remap(g.sine(g.mul(fork_phase, TAU)), 0.660, 0.962),
    g.mul(fork_weight, 0.90)
)
bar_mask = g.maximum(primary, fork)

end_field = g.noise(
    g.vector("MULTIPLY", p, (0.028, 0.116, 0.034)),
    1.0, 2.5, 0.57, 0.36
)
bar_end = g.add(
    -0.066,
    g.add(
        g.mul(g.sub(end_field, 0.5), 0.61),
        g.mul(cloud_delta, 0.13)
    )
)
end_fade = g.remap(g.sub(bar_end, u), -0.078, 0.107)

bar_extent = g.mul(
    g.remap(g.add(s, g.mul(cloud_delta, 20.0)), 67.0, 82.0),
    g.remap(g.add(s, g.mul(fleck_delta, 13.0)), 296.0, 279.0)
)
bars = g.mul(g.mul(bar_mask, end_fade), bar_extent)

bar_color = g.mix(
    flecks,
    rgb(0.0026, 0.0062, 0.0096),
    rgb(0.0097, 0.0258, 0.0312)
)
color = g.mix(
    g.mul(bars, 0.974), color, bar_color,
    "Soft near-black dorsal pigmentation"
)

# Metallic cranial planes and continuous opercular colour.
head = g.remap(s, 84.0, 43.0)
cranial = g.mul(head, g.remap(u, 0.43, -0.50))

cranial_color = g.mix(
    clouds,
    rgb(0.019, 0.046, 0.060),
    rgb(0.117, 0.199, 0.188)
)
color = g.mix(g.mul(cranial, 0.63), color, cranial_color)

plate_color = g.mix(
    pearl_field,
    rgb(0.149, 0.275, 0.293),
    rgb(0.587, 0.577, 0.438)
)
color = g.mix(g.mul(plate, 0.235), color, plate_color)

color = g.mix(
    g.mul(bone, 0.46),
    color, rgb(0.693, 0.681, 0.561),
    "Maxillary bone and thin plate edges"
)

mouth_extent = g.remap(s, 25.00, 22.20)
mouth_abs = g.absolute(mouth_distance)
lip = g.mul(mouth_extent, g.remap(mouth_abs, 1.00, 0.16))
color = g.mix(
    g.mul(lip, 0.55), color, rgb(0.255, 0.275, 0.233)
)

mouth = g.mul(
    mouth_extent,
    g.remap(
        g.add(mouth_abs, g.mul(fleck_delta, 0.073)),
        0.305, 0.060
    )
)
color = g.mix(
    mouth, color, rgb(0.017, 0.022, 0.019),
    "Closed oral seam"
)
color = g.mix(
    g.mul(shadow, 0.92),
    color, rgb(0.010, 0.024, 0.025),
    "Natural shadow in overlapping tissue"
)

peduncle = g.remap(s, 289.0, 313.0)
peduncle_color = g.mix(
    g.remap(u, -0.90, 0.93),
    rgb(0.040, 0.083, 0.090),
    rgb(0.168, 0.211, 0.193)
)
color = g.mix(peduncle, color, peduncle_color)

variation = g.add(
    0.875,
    g.add(g.mul(clouds, 0.195), g.mul(flecks, 0.060))
)
color = g.vector("SCALE", color, variation)
g.feed(color, shader.inputs["Base Color"])

metal = g.add(
    0.318,
    g.add(
        g.mul(flank, 0.348),
        g.mul(g.remap(u, 0.16, -0.39), 0.167)
    )
)
metal = g.add(metal, g.mul(plate, 0.082))
metal = g.sub(metal, g.mul(shadow, 0.20))
metal = g.sub(metal, g.mul(mouth, 0.18))
metal = g.sub(metal, g.mul(peduncle, 0.10))
g.feed(g.saturate(metal), shader.inputs["Metallic"])

roughness = g.add(
    0.125,
    g.add(g.mul(grain, 0.061), g.mul(clouds, 0.052))
)
roughness = g.add(roughness, g.mul(shadow, 0.073))
roughness = g.add(roughness, g.mul(bars, 0.014))
roughness = g.sub(roughness, g.mul(flank, 0.023))
g.feed(roughness, shader.inputs["Roughness"])

# The scale pattern is confined to the normal channel.
scale_space = g.vector("MULTIPLY", p, (1.47, 0.92, 1.47))
scale_density = g.add(1.59, g.mul(g.remap(s, 219.0, 310.0), 0.68))

vor = g.node("ShaderNodeTexVoronoi", "Submillimetre scale relief")
vor.voronoi_dimensions = '3D'
vor.feature = 'DISTANCE_TO_EDGE'
vor.distance = 'EUCLIDEAN'
g.feed(scale_space, vor.inputs["Vector"])
g.feed(scale_density, vor.inputs["Scale"])
vor.inputs["Randomness"].default_value = 0.72

scale_relief = g.remap(vor.outputs["Distance"], 0.029, 0.218)
scale_relief = g.mul(
    scale_relief,
    g.mul(g.remap(s, 66.0, 90.0), g.remap(s, 313.0, 291.0))
)
scale_normal = g.bump(
    scale_relief, 0.155, 0.000012,
    None, "Minute overlapping scales"
)
film = g.noise(p, 3.30, 2.1, 0.52, 0.04)
normal = g.bump(
    film, 0.082, 0.0000065,
    scale_normal, "Thin wet film"
)
g.feed(normal, shader.inputs["Normal"])


# ---------------------------------------------------------------------------
# Eye and nasal materials
# ---------------------------------------------------------------------------

IRIS, tree, shader = new_material("PackingMackerel | Silver bronze iris")
g = Graph(tree)

ix, iy, radius = g.separate(g.attribute("Detail"))
iris_space = g.combine(
    g.mul(ix, 10.2), g.mul(iy, 10.2), g.mul(radius, 0.32)
)
fibres = g.noise(iris_space, 1.0, 3.1, 0.59, 0.12)

iris_color = g.ramp(fibres, [
    (0.19, rgb(0.055, 0.073, 0.060)),
    (0.35, rgb(0.148, 0.185, 0.151)),
    (0.48, rgb(0.347, 0.361, 0.263)),
    (0.61, rgb(0.589, 0.556, 0.362)),
    (0.74, rgb(0.647, 0.688, 0.590)),
    (0.85, rgb(0.245, 0.371, 0.350)),
])

iris_color = g.mix(
    g.mul(g.remap(radius, 6.13, 6.73), 0.89),
    iris_color, rgb(0.019, 0.032, 0.030)
)
iris_color = g.mix(
    g.mul(g.remap(radius, 5.28, 4.91), 0.83),
    iris_color, rgb(0.011, 0.018, 0.018)
)
g.feed(iris_color, shader.inputs["Base Color"])
g.feed(0.69, shader.inputs["Metallic"])
g.feed(0.104, shader.inputs["Roughness"])


PUPIL, tree, shader = new_material("PackingMackerel | Clear dark pupil")
shader.inputs["Base Color"].default_value = rgb(0.0019, 0.0035, 0.0042)
shader.inputs["Metallic"].default_value = 0.025
shader.inputs["Roughness"].default_value = 0.077


ORBIT, tree, shader = new_material("PackingMackerel | Orbital membrane")
g = Graph(tree)
n = g.noise(g.millimetres(), 0.83, 2.5, 0.55)
g.feed(
    g.mix(n, rgb(0.018, 0.034, 0.032), rgb(0.115, 0.136, 0.117)),
    shader.inputs["Base Color"]
)
g.feed(0.31, shader.inputs["Metallic"])
g.feed(0.146, shader.inputs["Roughness"])


NOSTRIL, tree, shader = new_material("PackingMackerel | Nasal recess")
shader.inputs["Base Color"].default_value = rgb(0.009, 0.018, 0.017)
shader.inputs["Metallic"].default_value = 0.058
shader.inputs["Roughness"].default_value = 0.248


# ---------------------------------------------------------------------------
# Fin membranes and rays
# ---------------------------------------------------------------------------

def fin_material(name, dark, membrane, ray_color, metallic, roughness,
                 caudal=False):
    index, tree, shader = new_material(name)
    g = Graph(tree)

    p = g.millimetres()
    ray, reach, edge = g.separate(g.attribute("Rays"))
    basal, tissue, variation = g.separate(g.attribute("Detail"))

    mottling = g.noise(p, 0.285, 3.1, 0.57, 0.16)
    grain = g.noise(p, 2.3, 2.0, 0.54)

    ray_noise = g.noise(
        g.combine(g.mul(ray, 0.88), g.mul(reach, 1.56), 1.84),
        1.0, 2.6, 0.55, 0.20
    )
    phase = g.add(
        ray,
        g.add(
            g.mul(g.sub(ray_noise, 0.5), 0.122),
            g.mul(g.sub(mottling, 0.5), 0.038)
        )
    )
    ribs = g.remap(g.sine(g.mul(phase, TAU)), 0.29, 0.997)
    ribs = g.mul(ribs, g.add(0.39, g.mul(ray_noise, 0.61)))

    divided = g.sine(
        g.mul(g.add(g.mul(phase, 2.01), g.mul(ray_noise, 0.15)), TAU)
    )
    divided = g.mul(
        g.remap(divided, 0.72, 0.996),
        g.remap(reach, 0.45, 0.92)
    )

    col = g.mix(
        g.add(0.10, g.mul(mottling, 0.74)),
        dark, membrane
    )
    col = g.mix(g.mul(ribs, 0.67), col, ray_color)
    col = g.mix(g.mul(divided, 0.23), col, ray_color)

    col = g.mix(
        g.mul(g.remap(reach, 0.50, 1.0), 0.19),
        col, membrane
    )
    col = g.mix(g.mul(edge, 0.57), col, dark)
    col = g.mix(g.mul(basal, 0.52), col, dark)
    col = g.mix(
        g.mul(tissue, 0.23),
        col, rgb(0.394, 0.430, 0.371)
    )

    if caudal:
        s, u, unused = g.separate(g.attribute("Anatomy"))
        root_tint = g.mix(
            g.remap(u, -0.90, 0.93),
            rgb(0.040, 0.083, 0.090),
            rgb(0.168, 0.211, 0.193)
        )
        col = g.mix(
            g.remap(s, 313.0, 322.0),
            root_tint, col,
            "Continuous caudal root"
        )

    g.feed(col, shader.inputs["Base Color"])
    g.feed(metallic, shader.inputs["Metallic"])
    g.feed(
        g.add(roughness, g.mul(g.sub(grain, 0.5), 0.068)),
        shader.inputs["Roughness"]
    )

    relief = g.add(
        g.add(g.mul(ribs, 0.90), g.mul(divided, 0.23)),
        g.mul(grain, 0.064)
    )
    g.feed(
        g.bump(relief, 0.32, 0.000053, None, "Unequal fin rays"),
        shader.inputs["Normal"]
    )
    return index


PECTORAL = fin_material(
    "PackingMackerel | Smoky pectoral membrane",
    rgb(0.009, 0.022, 0.028),
    rgb(0.083, 0.153, 0.159),
    rgb(0.175, 0.236, 0.210),
    0.245, 0.203
)

DORSAL = fin_material(
    "PackingMackerel | Folded dorsal tissue",
    rgb(0.009, 0.024, 0.027),
    rgb(0.076, 0.139, 0.143),
    rgb(0.169, 0.227, 0.197),
    0.244, 0.210
)

VENTRAL = fin_material(
    "PackingMackerel | Pearl ventral membrane",
    rgb(0.209, 0.256, 0.235),
    rgb(0.581, 0.615, 0.558),
    rgb(0.667, 0.679, 0.596),
    0.225, 0.207
)

CAUDAL = fin_material(
    "PackingMackerel | Graphite caudal rays",
    rgb(0.010, 0.023, 0.029),
    rgb(0.107, 0.166, 0.164),
    rgb(0.213, 0.258, 0.220),
    0.264, 0.201, True
)


# ---------------------------------------------------------------------------
# Mesh utilities
# ---------------------------------------------------------------------------

def vertex(x, s, z, a=(0.0, 0.0, 12.0), d=(0.0, 0.0, 0.0),
           rr=(0.0, 0.0, 0.0)):
    idx = len(verts)
    verts.append((float(x), float(s) - 180.0, max(0.0, float(z))))
    anatomy.append(tuple(float(v) for v in a))
    details.append(tuple(float(v) for v in d))
    rays.append(tuple(float(v) for v in rr))
    return idx


def face(indices, mat):
    clean = []
    for idx in indices:
        if not clean or clean[-1] != idx:
            clean.append(idx)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    if len(clean) >= 3 and len(set(clean)) == len(clean):
        faces.append(tuple(clean))
        face_mats.append(mat)


def sharp(a, b):
    if a != b:
        sharp_edges.add((min(a, b), max(a, b)))


def orient_component(start):
    if start >= len(faces):
        return

    origin = Vector(verts[faces[start][0]])
    volume = 0.0

    for f in faces[start:]:
        a = Vector(verts[f[0]]) - origin
        for i in range(1, len(f) - 1):
            b = Vector(verts[f[i]]) - origin
            c = Vector(verts[f[i + 1]]) - origin
            volume += a.dot(b.cross(c))

    if volume < 0.0:
        for i in range(start, len(faces)):
            faces[i] = tuple(reversed(faces[i]))


def ring_strip(a, b, mat):
    for j in range(len(a)):
        k = (j + 1) % len(a)
        face((a[j], b[j], b[k], a[k]), mat)


def ring_cap(ring, centre, mat, first):
    for j in range(len(ring)):
        k = (j + 1) % len(ring)
        if first:
            face((centre, ring[j], ring[k]), mat)
        else:
            face((centre, ring[k], ring[j]), mat)


def solid_grid(top, bottom, mat):
    start = len(faces)
    rows = len(top)
    cols = len(top[0])

    for i in range(rows - 1):
        for j in range(cols - 1):
            face((
                top[i][j], top[i + 1][j],
                top[i + 1][j + 1], top[i][j + 1]
            ), mat)
            face((
                bottom[i][j], bottom[i][j + 1],
                bottom[i + 1][j + 1], bottom[i + 1][j]
            ), mat)

    boundary = (
        [(i, 0) for i in range(rows)] +
        [(rows - 1, j) for j in range(1, cols)] +
        [(i, cols - 1) for i in range(rows - 2, -1, -1)] +
        [(0, j) for j in range(cols - 2, 0, -1)]
    )

    for k, (i, j) in enumerate(boundary):
        ii, jj = boundary[(k + 1) % len(boundary)]
        a = top[i][j]
        b = top[ii][jj]
        c = bottom[ii][jj]
        d = bottom[i][j]

        face((b, a, d, c), mat)
        sharp(a, b)
        sharp(c, d)

    orient_component(start)


# ---------------------------------------------------------------------------
# Continuous fish body
# ---------------------------------------------------------------------------

# Section distance, transverse centre, half-depth, half-thickness,
# and central elevation.
sections = [
    (0.0,    2.38,  0.00,  0.00, 15.92),
    (0.8,    2.36,  1.60,  1.34, 15.83),
    (2.5,    2.26,  3.57,  3.06, 15.56),
    (6.0,    2.05,  6.47,  5.40, 15.01),
    (12.0,   1.77, 10.28,  8.30, 14.66),
    (20.0,   1.48, 14.53, 11.27, 14.83),
    (31.0,   1.24, 19.36, 14.56, 15.80),
    (44.0,   1.16, 23.58, 17.39, 17.86),
    (60.0,   1.23, 27.31, 19.76, 19.92),
    (79.0,   1.32, 30.64, 21.61, 21.49),
    (103.0,  1.00, 32.90, 22.94, 22.73),
    (132.0,  0.24, 33.90, 23.52, 23.08),
    (155.0, -0.91, 33.42, 23.14, 22.68),
    (182.0, -2.38, 31.39, 21.83, 21.51),
    (208.0, -3.85, 27.78, 19.63, 19.56),
    (233.0, -4.68, 22.77, 16.76, 16.97),
    (257.0, -4.39, 16.96, 12.70, 13.46),
    (277.0, -3.21, 11.68,  8.98, 10.51),
    (292.0, -2.15,  7.52,  6.28,  8.08),
    (302.0, -1.61,  5.12,  4.73,  6.66),
    (308.0, -1.32,  4.30,  3.98,  5.88),
    (313.0, -1.07,  4.53,  3.48,  5.36),
]


def section(s):
    return tuple(interpolate(sections, s, i) for i in range(1, 5))


def x_at(s, u):
    c, r, h, z = section(s)
    return c + r * u


def mouth_u(s):
    return 0.062 + 0.185 * smooth(0.0, 26.0, s) + 0.012 * sin(0.19 * s)


def mouth_x(s):
    return x_at(s, mouth_u(s))


EYE_S = 31.95
EYE_X = x_at(EYE_S, -0.236)

NASALS = [
    (13.45, x_at(13.45, -0.238), 1.24, 0.58, -0.22),
    (18.15, x_at(18.15, -0.341), 1.45, 0.66,  0.17),
]


# Curved boundaries of the cheek, preoperculum and operculum.
# These curves drive the topology of the head itself.
plate_boundaries = [
    (-1.000, 44.5, 55.0, 68.0),
    (-0.890, 44.6, 54.3, 66.4),
    (-0.790, 44.9, 53.4, 67.8),
    (-0.675, 45.3, 54.0, 71.5),
    (-0.540, 45.9, 55.6, 75.0),
    (-0.390, 46.4, 57.4, 77.8),
    (-0.240, 47.3, 58.9, 79.4),
    (-0.100, 48.1, 59.9, 79.9),
    ( 0.050, 48.8, 60.3, 79.2),
    ( 0.190, 48.7, 59.3, 77.3),
    ( 0.335, 47.3, 56.9, 74.8),
    ( 0.475, 45.2, 53.5, 71.0),
    ( 0.595, 43.3, 50.3, 65.9),
    ( 0.695, 42.6, 48.9, 60.6),
    ( 0.790, 42.9, 49.3, 57.2),
    ( 0.885, 43.7, 51.3, 60.3),
    ( 1.000, 44.5, 55.0, 68.0),
]


def margins(u):
    return tuple(interpolate(plate_boundaries, u, i) for i in range(1, 4))


def plate_weight(u, kind):
    if kind == 0:
        return window(u, -0.025, 0.155, 0.485, 0.695)
    if kind == 1:
        return window(u, -0.705, -0.440, 0.474, 0.756)
    return window(u, -0.872, -0.615, 0.546, 0.840)


def skin_height(s, u, side=1, socket=True, nasal=True):
    c, r, h, zc = section(s)
    u = clamp(u, -1.0, 1.0)
    x = c + r * u
    cross = sqrt(max(0.0, 1.0 - u * u))

    muscle = (
        1.0 +
        0.024 * bell(u + 0.135, 0.45) *
        window(s, 34.0, 95.0, 222.0, 273.0) -
        0.029 * bell(u - 0.637, 0.22) *
        window(s, 65.0, 110.0, 188.0, 233.0)
    )
    relief = h * cross * muscle

    relief += (
        0.73 * bell(u, 0.158) +
        0.13 * bell(abs(u) - 0.52, 0.103)
    ) * window(s, 261.0, 295.0, 310.0, 327.0)

    relief -= (
        0.48 * bell(u + 0.935, 0.044) *
        window(s, 85.0, 96.0, 138.0, 151.0)
    )

    if 0.0 < s < 27.0:
        d = x - mouth_x(s)
        w = window(s, 0.0, 3.0, 22.3, 25.2)
        relief += w * (
            -0.275 * bell(d, 0.315) +
             0.213 * bell(d + 0.55, 0.40) +
             0.132 * bell(d - 0.66, 0.52) +
             0.327 * bell(d - 2.05, 1.05)
        )

    jaw_u = 0.395 + 0.135 * smooth(11.0, 42.0, s)
    relief += (
        0.61 * bell(u - jaw_u, 0.100) *
        window(s, 7.0, 18.0, 38.0, 54.0)
    )
    relief -= (
        0.43 * bell(u - 0.272, 0.098) *
        window(s, 24.0, 33.0, 46.0, 59.0)
    )
    relief += (
        0.29 * bell(u + 0.49, 0.16) *
        window(s, 15.0, 29.0, 43.0, 62.0)
    )

    # Cheek and cranial planes.
    relief -= (
        0.36 * bell(u + 0.025, 0.24) *
        window(s, 39.0, 48.0, 57.0, 68.0)
    )
    relief += (
        0.28 * bell(u - 0.315, 0.206) *
        window(s, 25.0, 35.0, 42.0, 50.0)
    )

    # Shallow pectoral base directly behind the operculum.
    relief += (
        0.29 * bell(u + 0.174, 0.158) *
        window(s, 78.0, 81.0, 85.0, 91.0)
    )

    if socket and 20.0 < s < 44.0:
        d = sqrt(((s - EYE_S) * 0.977) ** 2 + (x - EYE_X) ** 2)
        relief -= 0.86 * bell(d, 6.65)
        relief += 0.22 * bell(d - 8.23, 0.97)

    if nasal and 9.0 < s < 22.0:
        for ns, nx, ra, rb, angle in NASALS:
            ds = s - ns
            dx = x - nx
            aa = (ds * cos(angle) + dx * sin(angle)) / ra
            bb = (-ds * sin(angle) + dx * cos(angle)) / rb
            relief -= 0.18 * exp(-(aa * aa + bb * bb) * 0.87)

    relief += (
        0.10 * sin(0.092 * s + 3.7 * u + side * 0.48) *
        sin(0.040 * s - 2.9 * u) * cross *
        window(s, 24.0, 71.0, 240.0, 293.0)
    )

    if abs(u) > 0.985:
        relief *= smooth(1.0, 0.985, abs(u))

    result = zc + side * max(0.0, relief)

    if side < 0:
        if result < 0.0:
            result = 0.0
        elif result < 0.70:
            result = result * result / 0.70

    return result


def surface_at_x(s, x, side, socket=True, nasal=True):
    c, r, h, z = section(s)
    u = clamp((x - c) / max(0.0001, r), -0.99999, 0.99999)
    return skin_height(s, u, side, socket, nasal), u


def body_attributes(s, u, x):
    d = x - mouth_x(s) if s < 29.0 else 12.0

    jaw_u = 0.395 + 0.135 * smooth(11.0, 42.0, s)
    jaw = (
        0.82 * bell(u - jaw_u, 0.087) *
        window(s, 6.0, 16.0, 39.0, 53.0)
    )
    lip = (
        0.51 * bell(d + 0.55, 0.39) *
        window(s, 1.0, 4.7, 21.5, 25.0)
    )
    groove = (
        0.42 * bell(u + 0.936, 0.049) *
        window(s, 89.0, 102.0, 138.0, 150.0)
    )
    cheek_shadow = (
        0.15 * bell(u - 0.265, 0.091) *
        window(s, 25.0, 33.0, 45.0, 53.0)
    )
    attachment = (
        0.20 * bell(u + 0.152, 0.148) *
        window(s, 79.0, 81.0, 84.0, 88.0)
    )

    return (s, u, d), (
        clamp(groove + cheek_shadow + attachment),
        clamp(jaw + lip),
        0.0
    )


positive_angles = [
    0.0, 0.032, 0.073, 0.149, 0.266, 0.411, 0.571,
    0.734, 0.898, 1.064, 1.232, 1.400, PI * 0.5
]
base_angles = [-a for a in reversed(positive_angles[1:])] + positive_angles


def angles_at(s):
    bias = math.asin(clamp(mouth_u(s), -0.95, 0.95))
    bias *= 1.0 - smooth(24.5, 38.6, s)

    result = []
    for a in base_angles:
        if a < 0.0:
            a += bias * (1.0 + a / (PI * 0.5))
        else:
            a += bias * (1.0 - a / (PI * 0.5))
        result.append(a)
    return result


def cross_section(angles):
    return (
        [(sin(a), 1) for a in angles] +
        [(sin(a), -1) for a in reversed(angles[1:-1])]
    )


def ordinary_ring(s):
    ring = []

    for u, side in cross_section(angles_at(s)):
        x = x_at(s, u)
        aa, dd = body_attributes(s, u, x)
        ring.append(vertex(x, s, skin_height(s, u, side), aa, dd))

    return ring


# All three cranial folds are part of the same watertight mesh as the trunk.
# The returning lip is a narrow undercut with real thickness.
def cranial_ring(kind, row):
    ring = []

    for u, side in cross_section(base_angles):
        edges = margins(u)
        edge = edges[kind]
        previous = 38.6 if kind == 0 else edges[kind - 1] + 1.80
        w = plate_weight(u, kind)

        height = (0.44, 0.69, 0.91)[kind]
        if side < 0:
            height *= 0.68

        if row == 0:
            s = lerp(previous, edge - 0.90, 0.31)
            offset = 0.040 * w
            dark = 0.0
            pale = 0.025 * w
            sheen = 0.15 * w

        elif row == 1:
            s = lerp(previous, edge - 0.90, 0.69)
            offset = 0.20 * height * w
            dark = 0.0
            pale = 0.048 * w
            sheen = 0.38 * w

        elif row == 2:
            s = edge - 0.90
            offset = 0.59 * height * w
            dark = 0.012 * w
            pale = 0.13 * w
            sheen = 0.67 * w

        elif row == 3:
            s = edge - 0.27
            offset = 0.86 * height * w
            dark = 0.038 * w
            pale = 0.26 * w
            sheen = 0.76 * w

        elif row == 4:
            s = edge
            offset = 0.68 * height * w
            dark = 0.15 * w
            pale = 0.19 * w
            sheen = 0.54 * w

        elif row == 5:
            s = edge + 0.31 - 0.47 * w
            offset = -0.095 * height * w
            dark = (0.49, 0.76, 0.92)[kind] * w
            pale = 0.0
            sheen = 0.035 * w

        elif row == 6:
            s = edge + 0.67
            offset = -0.30 * height * w
            dark = (0.15, 0.28, 0.39)[kind] * w
            pale = 0.0
            sheen = 0.028 * w

        else:
            s = edge + 1.80
            offset = -0.045 * height * w
            dark = 0.045 * w
            pale = 0.0
            sheen = 0.035 * w

        x = x_at(s, u)
        z0 = skin_height(s, u, side)

        # Lower opercular folds compress at the contact patch.
        if side < 0:
            offset *= smooth(0.05, 2.20, z0)

        z = max(0.0, z0 + side * offset)

        aa, dd = body_attributes(s, u, x)
        dd = (
            clamp(dd[0] + dark),
            clamp(dd[1] + pale),
            clamp(sheen)
        )

        ring.append(vertex(x, s, z, aa, dd))

    return ring


body_start = len(faces)
body_rings = []

front_samples = [
    0.60, 1.42, 2.65, 4.30, 6.45, 8.85, 11.20, 13.45,
    15.70, 18.15, 20.25, 22.10, 23.70, 25.10, 26.95,
    29.15, 31.65, 34.05, 36.35, 38.60
]

for s in front_samples:
    body_rings.append(ordinary_ring(s))

for kind in range(3):
    for row in range(8):
        body_rings.append(cranial_ring(kind, row))

# Gradually straighten the swept gill topology into the trunk.
for fraction in (0.36, 0.72):
    ring = []
    for u, side in cross_section(base_angles):
        s = lerp(margins(u)[2] + 1.80, 86.3, fraction)
        x = x_at(s, u)
        aa, dd = body_attributes(s, u, x)
        ring.append(vertex(x, s, skin_height(s, u, side), aa, dd))
    body_rings.append(ring)

trunk_samples = [
    86.3, 90.2, 95.4, 103.0, 112.0, 122.0, 133.0, 145.0,
    157.0, 170.0, 183.0, 196.0, 208.0, 220.0, 231.0, 242.0,
    252.0, 262.0, 271.0, 279.0, 286.0, 292.0, 297.5, 302.0,
    306.0, 309.5, 313.0
]

for s in trunk_samples:
    body_rings.append(ordinary_ring(s))

for i in range(len(body_rings) - 1):
    ring_strip(body_rings[i], body_rings[i + 1], SKIN)

snout = vertex(
    2.38, 0.0, 15.92,
    (0.0, 0.062, 0.0), (0.0, 0.12, 0.0)
)
ring_cap(body_rings[0], snout, SKIN, True)


# ---------------------------------------------------------------------------
# Continuous forked caudal fin
# ---------------------------------------------------------------------------

tail_outline = [
    (360.00, -37.50),
    (359.13, -35.18),
    (356.54, -32.02),
    (353.48, -28.51),
    (350.49, -25.12),
    (347.23, -21.83),
    (344.19, -18.43),
    (341.17, -15.10),
    (338.29, -11.70),
    (335.86,  -8.43),
    (333.94,  -5.28),
    (332.63,  -2.59),
    (332.13,  -0.32),
    (332.70,   2.19),
    (334.08,   5.05),
    (336.12,   8.15),
    (338.72,  11.48),
    (341.59,  14.80),
    (344.52,  18.18),
    (347.54,  21.54),
    (350.57,  24.91),
    (353.61,  28.25),
    (356.45,  31.67),
    (358.49,  34.93),
    (359.30,  37.08),
]

last_ring = body_rings[-1]
tail_top = [list(last_ring[:25])]
tail_bottom = [
    [last_ring[0]] + list(reversed(last_ring[25:])) + [last_ring[24]]
]

for j in range(25):
    v = j / 24.0
    lateral = abs(2.0 * v - 1.0)
    for idx in (tail_top[0][j], tail_bottom[0][j]):
        rays[idx] = (v * 29.6, 0.0, lateral ** 6.0)

root_c, root_r, root_h, root_z = section(313.0)

for q in [0.065, 0.144, 0.240, 0.365, 0.510, 0.674, 0.832, 1.0]:
    row_top = []
    row_bottom = []

    for j, (tip_s, tip_x) in enumerate(tail_outline):
        v = j / 24.0
        signed = 2.0 * v - 1.0
        lateral = abs(signed)
        polarity = -1.0 if signed < 0.0 else 1.0
        u = sin(base_angles[j])

        root_x = verts[tail_top[0][j]][0]
        root_upper = verts[tail_top[0][j]][2]
        root_lower = verts[tail_bottom[0][j]][2]
        root_half = 0.5 * (root_upper - root_lower)

        arch = sin(PI * q)

        s = lerp(313.0, tip_s, q)
        s -= 0.87 * arch * lateral ** 1.8

        x = lerp(root_x, tip_x, q)
        x += polarity * (
            1.49 * arch * lateral ** 1.55 +
            0.14 * sin(TAU * q) * lateral
        )

        floor_height = (
            0.77 + 0.28 * lateral +
            0.26 * (0.5 + 0.5 * sin(5.0 * v + 0.25)) +
            0.12 * sin(10.0 * v + 0.22)
        )
        zc = lerp(root_z, floor_height, smooth(0.0, 1.0, q))
        zc += 0.28 * arch * (1.0 - 0.38 * lateral)
        zc += 0.14 * arch * sin(4.0 * v + 0.42)
        zc += 0.048 * q * sin(2.55 * j + 0.74)

        leading = lateral ** 6.0
        skeletal = (
            0.102 +
            0.30 * leading * (1.0 - 0.62 * q) +
            0.088 * arch +
            0.035 * arch * sin(2.8 * j)
        )

        half_thickness = (
            root_half * (1.0 - q) ** 3.08 +
            skeletal * smooth(0.0, 0.148, q)
        )
        half_thickness += (
            0.18 * bell(signed, 0.19) *
            sin(PI * q) * (1.0 - q) ** 1.8
        )

        aa = (s, u, 12.0)
        dd = (
            0.34 * (1.0 - smooth(0.0, 0.54, q)),
            0.15 * (1.0 - q), 0.0
        )
        rr = (
            v * 29.6 + 0.072 * sin(12.4 * v),
            q, clamp(0.94 * leading + 0.19 * q ** 4)
        )

        row_top.append(vertex(x, s, zc + half_thickness, aa, dd, rr))
        row_bottom.append(vertex(
            x, s, max(0.035, zc - half_thickness), aa, dd, rr
        ))

    tail_top.append(row_top)
    tail_bottom.append(row_bottom)

for i in range(len(tail_top) - 1):
    for j in range(24):
        face((
            tail_top[i][j],
            tail_top[i + 1][j],
            tail_top[i + 1][j + 1],
            tail_top[i][j + 1]
        ), CAUDAL)

        face((
            tail_bottom[i][j],
            tail_bottom[i][j + 1],
            tail_bottom[i + 1][j + 1],
            tail_bottom[i + 1][j]
        ), CAUDAL)

    face((
        tail_top[i + 1][0], tail_top[i][0],
        tail_bottom[i][0], tail_bottom[i + 1][0]
    ), CAUDAL)
    face((
        tail_top[i][24], tail_top[i + 1][24],
        tail_bottom[i + 1][24], tail_bottom[i][24]
    ), CAUDAL)

    if i > 0:
        for j in (0, 24):
            sharp(tail_top[i][j], tail_top[i + 1][j])
            sharp(tail_bottom[i][j], tail_bottom[i + 1][j])

for j in range(24):
    face((
        tail_top[-1][j + 1], tail_top[-1][j],
        tail_bottom[-1][j], tail_bottom[-1][j + 1]
    ), CAUDAL)
    sharp(tail_top[-1][j], tail_top[-1][j + 1])
    sharp(tail_bottom[-1][j], tail_bottom[-1][j + 1])

orient_component(body_start)


# ---------------------------------------------------------------------------
# Shallow, socketed eyes
# ---------------------------------------------------------------------------

def build_eye(side):
    start = len(faces)
    n = 28

    ringspec = [
        (9.06, -0.49),
        (8.51,  0.070),
        (7.96,  0.322),
        (7.47,  0.230),
        (7.09,  0.016),
        (6.75,  0.093),
        (6.26,  0.206),
        (5.46,  0.355),
        (5.03,  0.433),
        (4.88,  0.460),
        (2.45,  0.665),
    ]

    strips = [
        SKIN, SKIN, SKIN, ORBIT, ORBIT,
        IRIS, IRIS, IRIS, IRIS, PUPIL
    ]

    rings = []

    for i, (r, lift) in enumerate(ringspec):
        ring = []

        for j in range(n):
            a = TAU * j / n
            ca = cos(a)
            sa = sin(a)

            outer = smooth(6.70, 9.06, r)
            shape = 1.0 + outer * (
                0.035 * sin(2.0 * a + 0.39) +
                0.011 * sin(5.0 * a - 0.35)
            )

            s = EYE_S + r * ca * 1.025 * shape
            x = EYE_X + r * sa * 0.986 * shape
            z0, u = surface_at_x(s, x, side, socket=False)

            lid = 0.084 * max(0.0, sa) * bell(r - 7.97, 0.64)
            z = z0 + side * (lift + lid)

            if i <= 3:
                dd = (
                    0.15 * bell(r - 7.47, 0.51),
                    0.16 * bell(r - 7.96, 0.50),
                    0.05
                )
            else:
                dd = (ca, sa, r)

            ring.append(vertex(
                x, s, max(0.024, z), (s, u, 12.0), dd
            ))

        rings.append(ring)

    for i, mat in enumerate(strips):
        ring_strip(rings[i], rings[i + 1], mat)

    z0, u = surface_at_x(EYE_S, EYE_X, side, socket=False)

    centre = vertex(
        EYE_X, EYE_S, max(0.024, z0 + side * 0.732),
        (EYE_S, u, 12.0)
    )
    buried = vertex(
        EYE_X, EYE_S, max(0.024, z0 - side * 2.20),
        (EYE_S, u, 12.0)
    )

    ring_cap(rings[-1], centre, PUPIL, False)
    ring_cap(rings[0], buried, SKIN, True)
    orient_component(start)


for side in (1, -1):
    build_eye(side)


# ---------------------------------------------------------------------------
# Anterior and posterior nostrils
# ---------------------------------------------------------------------------

def build_nostril(side, ns, nx, length, width, angle):
    start = len(faces)
    n = 12
    rings = []

    for k, (radius, lift) in enumerate([
        (1.40, -0.175),
        (1.12,  0.092),
        (0.88,  0.168),
        (0.64,  0.038),
        (0.43, -0.066),
    ]):
        ring = []

        for j in range(n):
            a = TAU * j / n
            ds = length * radius * cos(a)
            dx = width * radius * sin(a)

            s = ns + ds * cos(angle) - dx * sin(angle)
            x = nx + ds * sin(angle) + dx * cos(angle)
            z0, u = surface_at_x(s, x, side, nasal=False)

            ring.append(vertex(
                x, s, z0 + side * lift,
                (s, u, 12.0),
                (
                    0.18 if k == 2 else 0.0,
                    0.13 if k == 1 else 0.0,
                    0.0
                )
            ))

        rings.append(ring)

    for k in range(4):
        ring_strip(
            rings[k], rings[k + 1],
            SKIN if k < 3 else NOSTRIL
        )

    z0, u = surface_at_x(ns, nx, side, nasal=False)
    centre = vertex(
        nx, ns, z0 - side * 0.112, (ns, u, 12.0)
    )
    buried = vertex(
        nx, ns, z0 - side * 0.42, (ns, u, 12.0)
    )

    ring_cap(rings[-1], centre, NOSTRIL, False)
    ring_cap(rings[0], buried, SKIN, True)
    orient_component(start)


for side in (1, -1):
    for nasal in NASALS:
        build_nostril(side, *nasal)


# ---------------------------------------------------------------------------
# Pectoral, pelvic and folded median fins
# ---------------------------------------------------------------------------

def build_flank_fin(side, outline, mat, ray_count, clearance, kind):
    if kind == "pectoral":
        qs = [0.0, 0.038, 0.102, 0.235, 0.448, 0.661, 0.862, 1.0]
    else:
        qs = [0.0, 0.125, 0.361, 0.635, 0.857, 1.0]

    top = []
    bottom = []

    for i, (root_s, root_u, tip_s, tip_u) in enumerate(outline):
        v = i / (len(outline) - 1)
        row_top = []
        row_bottom = []

        for q in qs:
            s = lerp(root_s, tip_s, q)
            u = lerp(root_u, tip_u, q)
            arch = sin(PI * q)

            if kind == "pectoral":
                u -= 0.047 * arch * (1.0 - 0.54 * v)
                u += 0.012 * sin(TAU * q) * (1.0 - v)
            elif kind == "dorsal":
                u += 0.012 * arch * (1.0 - v)
            else:
                u -= 0.016 * arch * (1.0 - 0.52 * v)

            c, r, h, zc = section(s)
            x = c + r * u
            z0 = skin_height(s, u, side)

            if kind == "pectoral":
                attached = smooth(0.0, 0.099, q)
                buried = 0.38
            else:
                attached = smooth(0.012, 0.176, q)
                buried = 0.43

            lift = (
                -buried * (1.0 - attached) +
                clearance * attached *
                (0.63 + 0.37 * sin(PI * v)) *
                (0.58 + 0.42 * arch)
            )

            lift += (
                0.052 * sin(2.80 * i + 0.4) *
                smooth(0.1, 0.65, q)
            )
            lift += (
                0.083 * sin(5.2 * v + 1.6 * q) * q * q
            )

            if kind == "dorsal":
                lift += 0.12 * bell(v, 0.20) * arch

            thickness = (
                0.087 +
                0.43 * (1.0 - q) ** 1.65 +
                0.113 * (1.0 - v) * (1.0 - q * 0.70)
            )

            if kind == "pelvic":
                thickness *= 0.79

            if side < 0:
                lift *= 0.33
                thickness *= 0.65

            outside = z0 + side * lift
            inside = outside - side * thickness

            if side < 0:
                outside = max(0.024, outside)
                inside = max(outside + 0.071, inside)

            edge = (
                0.87 * bell(v, 0.118) +
                0.19 * bell(v - 1.0, 0.108)
            )
            rr = (
                v * ray_count + 0.053 * sin(v * 12.1),
                q, clamp(edge)
            )
            dd = (
                0.82 * (1.0 - smooth(0.0, 0.40, q)),
                0.27 * (1.0 - q), 0.0
            )
            aa = (s, u, 12.0)

            row_top.append(vertex(x, s, outside, aa, dd, rr))
            row_bottom.append(vertex(x, s, inside, aa, dd, rr))

        top.append(row_top)
        bottom.append(row_bottom)

    solid_grid(top, bottom, mat)


# The bases follow the actual rear margin of the gill cover.
pectoral_tips = [
    (-0.320, 116.30, -0.478),
    (-0.301, 122.10, -0.500),
    (-0.282, 125.40, -0.505),
    (-0.263, 124.20, -0.479),
    (-0.244, 120.10, -0.431),
    (-0.225, 119.30, -0.401),
    (-0.206, 114.60, -0.350),
    (-0.187, 113.75, -0.320),
    (-0.168, 108.20, -0.269),
    (-0.149, 106.85, -0.235),
    (-0.130, 102.70, -0.191),
    (-0.111, 100.20, -0.157),
    (-0.092,  96.75, -0.116),
    (-0.073,  92.50, -0.077),
    (-0.054,  88.35, -0.051),
    (-0.035,  85.20, -0.026),
]

pectoral_outline = []

for i, (u, tip_s, tip_u) in enumerate(pectoral_tips):
    v = i / (len(pectoral_tips) - 1)
    root_s = margins(u)[2] + 0.30 + 1.22 * v
    pectoral_outline.append((root_s, u, tip_s, tip_u))

pelvic_outline = [
    (117.0, 0.767, 142.7, 0.739),
    (117.6, 0.779, 145.5, 0.748),
    (118.3, 0.791, 143.2, 0.769),
    (119.1, 0.803, 139.4, 0.787),
    (119.9, 0.815, 137.6, 0.805),
    (120.8, 0.827, 133.0, 0.827),
    (121.7, 0.839, 129.5, 0.843),
    (122.7, 0.851, 125.5, 0.854),
]

for side in (1, -1):
    build_flank_fin(
        side, pectoral_outline, PECTORAL, 14.2, 0.69, "pectoral"
    )
    build_flank_fin(
        side, pelvic_outline, VENTRAL, 8.1, 0.56, "pelvic"
    )


# Spinous dorsal compressed into the groove along the dorsal edge.
folded_dorsal = [
    ( 89.5, -0.973, 114.9, -0.985),
    ( 92.2, -0.971, 122.5, -0.977),
    ( 95.4, -0.968, 127.1, -0.966),
    ( 99.0, -0.965, 127.8, -0.949),
    (103.0, -0.962, 132.7, -0.944),
    (107.2, -0.959, 133.1, -0.928),
    (111.6, -0.956, 137.8, -0.928),
    (116.0, -0.953, 138.9, -0.914),
    (120.5, -0.950, 142.1, -0.916),
    (125.0, -0.947, 142.6, -0.906),
    (129.6, -0.944, 145.4, -0.909),
    (134.3, -0.941, 146.9, -0.909),
    (138.9, -0.938, 147.6, -0.916),
]

build_flank_fin(1, folded_dorsal, DORSAL, 12.3, 0.73, "dorsal")


# ---------------------------------------------------------------------------
# Small second dorsal and separate caudal finlets
# ---------------------------------------------------------------------------

def build_median_fin(outline, dorsal, mat, ray_count, mode, number=0):
    sign = -1.0 if dorsal else 1.0

    if mode == "finlet":
        qs = [0.0, 0.26, 0.62, 1.0]
    else:
        qs = [0.0, 0.16, 0.38, 0.625, 0.835, 1.0]

    top = []
    bottom = []

    for i, (root_s, tip_s, extension) in enumerate(outline):
        v = i / (len(outline) - 1)
        row_top = []
        row_bottom = []

        for q in qs:
            s = lerp(root_s, tip_s, q)
            c, r, h, zc = section(s)
            arch = sin(PI * q)

            if mode == "finlet":
                inset = min(1.35, r * 0.145)
                thickness = 0.080 + 0.25 * (1.0 - q) ** 1.4
                end_fraction = 0.125 if dorsal else 0.183
                curvature = 0.12
            else:
                inset = min(2.92, r * 0.155)
                thickness = 0.112 + 0.47 * (1.0 - q) ** 1.52
                end_fraction = 0.104
                curvature = 0.32

            outreach = lerp(-inset, extension, q)
            outreach += 0.10 * arch * sin(PI * v)
            x = c + sign * (r + outreach)

            root_u = sign * (1.0 - inset / max(r, 0.001))
            root_surface = skin_height(s, root_u, 1)
            root_z = root_surface - 0.30

            end_z = zc + h * end_fraction
            z = lerp(root_z, end_z, q)
            z += curvature * arch * (0.53 + 0.47 * sin(PI * v))
            z += 0.065 * sin(2.4 * i + number * 0.73) * q

            if outreach < 0.0 and q > 0.0:
                local_u = clamp(
                    (x - c) / max(r, 0.001), -0.9999, 0.9999
                )
                surface = skin_height(s, local_u, 1)
                z = max(z, surface + 0.15 * smooth(0.0, 0.28, q))

            rr = (
                v * ray_count + 0.041 * sin(9.2 * v),
                q,
                clamp(
                    0.90 * bell(v, 0.143) +
                    0.24 * bell(v - 1.0, 0.104)
                )
            )
            dd = (
                0.67 * (1.0 - smooth(0.0, 0.53, q)),
                0.22 * (1.0 - q), 0.0
            )
            aa = (s, sign, 12.0)

            row_top.append(vertex(
                x, s, z + thickness * 0.5, aa, dd, rr
            ))
            row_bottom.append(vertex(
                x, s, z - thickness * 0.5, aa, dd, rr
            ))

        top.append(row_top)
        bottom.append(row_bottom)

    solid_grid(top, bottom, mat)


second_dorsal = [
    (198.0, 210.1, 5.15),
    (200.0, 214.0, 8.04),
    (202.2, 216.9, 8.72),
    (204.4, 218.5, 7.39),
    (206.7, 220.7, 6.40),
    (209.0, 221.7, 5.03),
    (211.4, 223.8, 4.17),
    (213.8, 225.3, 2.91),
    (216.3, 226.9, 2.05),
    (218.8, 228.9, 0.94),
    (221.2, 230.4, -0.16),
]

build_median_fin(second_dorsal, True, DORSAL, 11.2, "second")


# The anal membrane lies tightly along the ventral flank.
anal_outline = [
    (205.7, 0.961, 218.2, 0.884),
    (207.7, 0.963, 221.7, 0.876),
    (209.8, 0.965, 224.3, 0.879),
    (212.0, 0.967, 225.6, 0.889),
    (214.2, 0.969, 227.5, 0.897),
    (216.4, 0.971, 228.4, 0.910),
    (218.7, 0.973, 229.9, 0.920),
    (221.0, 0.975, 230.8, 0.932),
    (223.4, 0.977, 232.0, 0.945),
    (225.8, 0.979, 232.5, 0.959),
]

build_flank_fin(1, anal_outline, VENTRAL, 10.0, 0.52, "anal")


# Five individual, backward-swept finlets on each caudal edge.
positions = [234.2, 247.5, 260.8, 273.8, 286.2]
lengths = [11.4, 10.9, 10.4, 9.8, 9.1]
heights = [4.43, 4.10, 3.73, 3.37, 2.98]

for i, (s0, length, height) in enumerate(zip(
    positions, lengths, heights
)):
    for dorsal in (True, False):
        start = s0 + (0.0 if dorsal else 1.61)
        h = height if dorsal else height * 0.36
        jitter = random.uniform(-0.12, 0.12)

        outline = [
            (start,                 start + length * 0.52, h * 0.54),
            (start + length * 0.13, start + length * 0.84, h + jitter),
            (start + length * 0.30, start + length * 0.90, h * 0.59),
            (start + length * 0.49, start + length * 0.96, h * 0.22),
            (start + length * 0.67, start + length * 1.01, -0.15),
        ]

        build_median_fin(
            outline, dorsal, DORSAL if dorsal else VENTRAL,
            4.25, "finlet", i
        )


# ---------------------------------------------------------------------------
# Single mesh assembly and validation
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)

assert triangle_count <= 14000, (
    "PackingMackerel exceeds triangle budget: %d" % triangle_count
)

# Every edge must have two oppositely traversed incident faces.
edge_use = {}

for f in faces:
    for i, a in enumerate(f):
        b = f[(i + 1) % len(f)]
        key = (min(a, b), max(a, b))
        if key not in edge_use:
            edge_use[key] = [0, 0]
        edge_use[key][0] += 1
        edge_use[key][1] += 1 if a < b else -1

assert all(
    count == 2 and winding == 0
    for count, winding in edge_use.values()
), "Unpaired or inconsistently wound mesh edge"

xmin = min(v[0] for v in verts)
xmax = max(v[0] for v in verts)
ymin = min(v[1] for v in verts)
ymax = max(v[1] for v in verts)
zmin = min(v[2] for v in verts)

xcentre = 0.5 * (xmin + xmax)
ycentre = 0.5 * (ymin + ymax)

positions_m = [
    (
        (x - xcentre) * 0.001,
        (y - ycentre) * 0.001,
        (z - zmin) * 0.001
    )
    for x, y, z in verts
]

mesh = bpy.data.meshes.new("PackingMackerel")
mesh.from_pydata(positions_m, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for poly, mat_index in zip(mesh.polygons, face_mats):
    poly.material_index = mat_index
    poly.use_smooth = True

for name, data in (
    ("Anatomy", anatomy),
    ("Detail", details),
    ("Rays", rays)
):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT'
    )
    attribute.data.foreach_set(
        "vector", [value for triple in data for value in triple]
    )

for edge in mesh.edges:
    a, b = edge.vertices
    if (min(a, b), max(a, b)) in sharp_edges:
        edge.use_edge_sharp = True

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 14000
assert abs((ymax - ymin) - 360.0) < 0.00001

obj = bpy.data.objects.new("PackingMackerel", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
