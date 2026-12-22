import bpy
import math
import random
from mathutils import Vector

# PackingMackerel
# Atlantic mackerel, 360 mm from snout to caudal tip.
# Construction coordinates in millimetres, final mesh in metres.
# Head toward -Y, dorsal edge toward -X, exposed flank toward +Z.
#
# One closed, continuous body with sculpted cranial folds and caudal fin.
# All secondary anatomical components are closed solids.
# UV generation remains with the downstream texture-set builder.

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
face_weights = []
anatomy = []
details = []
rays = []
sharp_edges = set()
seam_edges = set()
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


def bell(x, width):
    return exp(-(x / width) ** 2)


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
    shader.location = (2600, 100)

    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (2900, 100)

    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    index = len(materials)
    materials.append(mat)

    return index, tree, shader


class Graph:
    def __init__(self, tree):
        self.tree = tree
        self.count = 0

    def node(self, kind, label=""):
        node = self.tree.nodes.new(kind)
        node.label = label

        node.location = (
            -4200 + (self.count % 21) * 295,
            2100 - (self.count // 21) * 350
        )

        self.count += 1
        return node

    def feed(self, value, socket):
        if hasattr(value, "is_output"):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        node = self.node("ShaderNodeMath")
        node.operation = operation

        self.feed(a, node.inputs[0])

        if b is not None:
            self.feed(b, node.inputs[1])

        return node.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def sine(self, a):
        return self.math("SINE", a)

    def cosine(self, a):
        return self.math("COSINE", a)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def saturate(self, value):
        return self.minimum(self.maximum(value, 0.0), 1.0)

    def remap(self, value, a, b, low=0.0, high=1.0):
        node = self.node("ShaderNodeMapRange")
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHERSTEP'
        node.clamp = True

        self.feed(value, node.inputs[0])
        self.feed(a, node.inputs[1])
        self.feed(b, node.inputs[2])
        self.feed(low, node.inputs[3])
        self.feed(high, node.inputs[4])

        return node.outputs[0]

    def mix(self, fac, a, b, label=""):
        node = self.node("ShaderNodeMix", label)
        node.data_type = 'RGBA'
        node.blend_type = 'MIX'
        node.clamp_factor = True

        self.feed(fac, node.inputs[0])
        self.feed(a, node.inputs[6])
        self.feed(b, node.inputs[7])

        return node.outputs[2]

    def ramp(self, fac, stops, label="", interpolation='EASE'):
        node = self.node("ShaderNodeValToRGB", label)
        ramp = node.color_ramp
        ramp.interpolation = interpolation

        ramp.elements[0].position = stops[0][0]
        ramp.elements[0].color = stops[0][1]

        ramp.elements[1].position = stops[-1][0]
        ramp.elements[1].color = stops[-1][1]

        for position, color in stops[1:-1]:
            element = ramp.elements.new(position)
            element.color = color

        self.feed(fac, node.inputs[0])

        return node.outputs["Color"]

    def attribute(self, name):
        node = self.node("ShaderNodeAttribute", name)
        node.attribute_type = 'GEOMETRY'
        node.attribute_name = name

        return node.outputs["Vector"]

    def separate(self, value):
        node = self.node("ShaderNodeSeparateXYZ")
        self.feed(value, node.inputs[0])

        return node.outputs[0], node.outputs[1], node.outputs[2]

    def combine(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")

        self.feed(x, node.inputs[0])
        self.feed(y, node.inputs[1])
        self.feed(z, node.inputs[2])

        return node.outputs[0]

    def vector(self, operation, a, b):
        node = self.node("ShaderNodeVectorMath")
        node.operation = operation

        self.feed(a, node.inputs[0])

        if operation == 'SCALE':
            self.feed(b, node.inputs["Scale"])
        else:
            self.feed(b, node.inputs[1])

        return node.outputs[0]

    def millimetres(self):
        node = self.node("ShaderNodeTexCoord", "Object-space millimetres")

        return self.vector("SCALE", node.outputs["Object"], 1000.0)

    def noise(self, vector, scale, octaves=3.0, roughness=0.55,
              distortion=0.0, label=""):
        node = self.node("ShaderNodeTexNoise", label)
        node.noise_dimensions = '3D'

        self.feed(vector, node.inputs["Vector"])
        self.feed(scale, node.inputs["Scale"])
        self.feed(octaves, node.inputs["Detail"])
        self.feed(roughness, node.inputs["Roughness"])
        self.feed(distortion, node.inputs["Distortion"])

        return node.outputs["Fac"]

    def bump(self, height, strength, distance, normal=None, label=""):
        node = self.node("ShaderNodeBump", label)

        self.feed(height, node.inputs["Height"])
        self.feed(strength, node.inputs["Strength"])
        self.feed(distance, node.inputs["Distance"])

        if normal is not None:
            self.feed(normal, node.inputs["Normal"])

        return node.outputs["Normal"]


# ---------------------------------------------------------------------------
# Wet skin, soft pigmentation and silver countershading
# ---------------------------------------------------------------------------

SKIN, tree, shader = new_material(
    "PackingMackerel | Wet Atlantic steel-blue skin"
)

g = Graph(tree)

p = g.millimetres()

s, u, mouth_distance = g.separate(g.attribute("Anatomy"))
recess, bone, plate = g.separate(g.attribute("Detail"))

clouds = g.noise(
    p, 0.034, 3.7, 0.57, 0.33,
    "Broad subcutaneous pigment variation"
)

flecks = g.noise(
    p, 0.176, 3.1, 0.58, 0.23,
    "Soft pigment breakup"
)

grain = g.noise(
    p, 1.48, 2.5, 0.54, 0.08,
    "Microscopic wet-film variation"
)

cloud_delta = g.sub(clouds, 0.5)
fleck_delta = g.sub(flecks, 0.5)

chromatic_u = g.add(
    u,
    g.add(
        g.mul(cloud_delta, 0.226),
        g.mul(fleck_delta, 0.066)
    )
)

transverse = g.saturate(
    g.add(0.5, g.mul(chromatic_u, 0.5))
)

color = g.ramp(transverse, [
    (0.000, rgb(0.0045, 0.0110, 0.0250)),
    (0.055, rgb(0.0060, 0.0170, 0.0350)),
    (0.130, rgb(0.0085, 0.0260, 0.0470)),
    (0.205, rgb(0.0130, 0.0430, 0.0670)),
    (0.272, rgb(0.0200, 0.0650, 0.0880)),
    (0.325, rgb(0.0370, 0.0950, 0.1220)),
    (0.378, rgb(0.0740, 0.1500, 0.1870)),
    (0.424, rgb(0.1390, 0.2390, 0.2880)),
    (0.464, rgb(0.2370, 0.3530, 0.4050)),
    (0.510, rgb(0.3740, 0.4780, 0.5150)),
    (0.566, rgb(0.4920, 0.5610, 0.5760)),
    (0.635, rgb(0.5900, 0.6190, 0.6080)),
    (0.720, rgb(0.6750, 0.6870, 0.6510)),
    (0.830, rgb(0.7550, 0.7720, 0.7460)),
    (1.000, rgb(0.8260, 0.8380, 0.8100)),
], "Navy spine fading through steel-blue into silver", 'B_SPLINE')

flank = g.mul(
    g.remap(u, -0.44, 0.025),
    g.remap(u, 0.91, 0.35)
)

pearl_field = g.noise(
    g.vector("MULTIPLY", p, (0.108, 0.028, 0.087)),
    1.0, 2.9, 0.56, 0.47,
    "Broken nacre patches"
)

pearl = g.ramp(pearl_field, [
    (0.165, rgb(0.229, 0.370, 0.459)),
    (0.335, rgb(0.344, 0.497, 0.564)),
    (0.440, rgb(0.481, 0.576, 0.659)),
    (0.510, rgb(0.702, 0.511, 0.555)),
    (0.584, rgb(0.753, 0.626, 0.483)),
    (0.676, rgb(0.703, 0.673, 0.475)),
    (0.825, rgb(0.409, 0.587, 0.530)),
], "Faint rose, gold and silver nacre")

color = g.mix(g.mul(flank, 0.32), color, pearl)

green_sheen = g.mul(
    g.mul(
        g.remap(u, -0.985, -0.73),
        g.remap(u, -0.12, -0.48)
    ),
    g.remap(pearl_field, 0.38, 0.72)
)

color = g.mix(
    g.mul(green_sheen, 0.155),
    color,
    rgb(0.031, 0.112, 0.108),
    "Restrained green sheen"
)


# ---------------------------------------------------------------------------
# Individually varied wavy dorsal bars
# ---------------------------------------------------------------------------

bar_centres = [
    65.5, 75.6, 84.2, 95.9, 103.3, 113.8, 122.7,
    134.0, 140.9, 151.3, 160.7, 168.5, 179.2, 186.0,
    195.8, 204.1, 211.0, 220.7, 227.0, 234.9, 243.9,
    250.7, 258.9, 265.1, 273.2, 279.8, 286.2, 293.0
]

bar_widths = [
    0.47, 0.27, 0.53, 0.39, 0.62, 0.30, 0.42,
    0.57, 0.34, 0.48, 0.22, 0.55, 0.36, 0.45,
    0.64, 0.33, 0.54, 0.29, 0.43, 0.59, 0.32,
    0.49, 0.38, 0.57, 0.30, 0.44, 0.61, 0.39
]

bar_lengths = [
    0.42, 0.59, 0.38, 0.72, 0.47, 0.65, 0.32,
    0.57, 0.81, 0.44, 0.69, 0.35, 0.62, 0.51,
    0.73, 0.40, 0.55, 0.78, 0.37, 0.67, 0.52,
    0.31, 0.71, 0.46, 0.62, 0.40, 0.56, 0.35
]

fork_indices = {
    2: 0.91, 5: 0.73, 8: 0.95, 12: 0.82,
    15: 0.96, 19: 0.77, 22: 0.92, 25: 0.71
}

break_indices = {
    3: 0.96, 7: 0.83, 11: 0.95,
    16: 0.88, 21: 0.93, 24: 0.80
}

phase_stops = []
control_stops = []
break_stops = []

for i, position in enumerate(bar_centres):
    t = i / (len(bar_centres) - 1)

    phase_stops.append((
        position / 360.0,
        rgb(t, t, t)
    ))

    control_stops.append((
        position / 360.0,
        rgb(
            bar_widths[i],
            bar_lengths[i],
            fork_indices.get(i, 0.0)
        )
    ))

    b = break_indices.get(i, 0.0)
    break_stops.append((
        position / 360.0,
        rgb(b, b, b)
    ))

longitudinal = g.mul(s, 1.0 / 360.0)

phase_color = g.ramp(
    longitudinal,
    phase_stops,
    "Unequal dorsal bar spacing",
    'LINEAR'
)

phase, unused_y, unused_z = g.separate(phase_color)
phase = g.mul(phase, float(len(bar_centres) - 1))

controls = g.ramp(
    longitudinal,
    control_stops,
    "Individual bar width, length and branching"
)

width_control, length_control, fork_control = g.separate(controls)

break_control, unused_y, unused_z = g.separate(
    g.ramp(longitudinal, break_stops, "Interrupted bars")
)

broad_warp = g.noise(
    g.vector("MULTIPLY", p, (0.051, 0.027, 0.049)),
    1.0, 2.4, 0.55, 0.46
)

small_warp = g.noise(
    g.vector("MULTIPLY", p, (0.128, 0.067, 0.117)),
    1.0, 2.6, 0.56, 0.32
)

edge_noise = g.noise(p, 0.41, 2.3, 0.57, 0.18)

turn = g.sine(
    g.add(
        g.add(g.mul(u, 13.1), g.mul(s, 0.054)),
        g.mul(g.sub(broad_warp, 0.5), 5.5)
    )
)

phase = g.add(
    phase,
    g.add(
        g.mul(turn, 0.142),
        g.add(
            g.mul(g.sub(broad_warp, 0.5), 1.19),
            g.add(
                g.mul(g.sub(small_warp, 0.5), 0.69),
                g.mul(g.sub(edge_noise, 0.5), 0.087)
            )
        )
    )
)

width_noise = g.noise(
    g.vector("MULTIPLY", p, (0.066, 0.113, 0.063)),
    1.0, 2.5, 0.57, 0.27
)

threshold = g.add(
    0.365,
    g.add(
        g.mul(g.sub(width_control, 0.44), 1.55),
        g.mul(g.sub(width_noise, 0.5), 1.12)
    )
)

threshold = g.add(
    threshold,
    g.mul(g.remap(u, -0.43, 0.032), 0.22)
)

primary = g.remap(
    g.sub(g.cosine(g.mul(phase, TAU)), threshold),
    -0.245, 0.181
)

fork_spread = g.mul(
    g.remap(u, -0.87, -0.25),
    g.add(0.32, g.mul(flecks, 0.19))
)

fork_phase = g.add(
    phase,
    g.add(
        fork_spread,
        g.mul(g.sub(small_warp, 0.5), 0.36)
    )
)

fork_weight = g.mul(
    g.remap(fork_control, 0.10, 0.64),
    g.mul(
        g.remap(u, -0.94, -0.73),
        g.remap(u, -0.07, -0.29)
    )
)

fork_mask = g.mul(
    g.remap(g.cosine(g.mul(fork_phase, TAU)), 0.56, 0.965),
    g.mul(fork_weight, 0.95)
)

bar_mask = g.maximum(primary, fork_mask)

break_location = g.add(
    -0.46,
    g.add(
        g.mul(g.sub(clouds, 0.5), 0.76),
        g.mul(g.sub(flecks, 0.5), 0.15)
    )
)

break_distance = g.absolute(g.sub(u, break_location))

broken = g.mul(
    g.remap(break_control, 0.18, 0.66),
    g.remap(break_distance, 0.126, 0.020)
)

bar_mask = g.mul(
    bar_mask,
    g.sub(1.0, g.mul(broken, 0.96))
)

end_field = g.noise(
    g.vector("MULTIPLY", p, (0.026, 0.109, 0.035)),
    1.0, 2.5, 0.57, 0.36
)

bar_end = g.add(
    -0.087,
    g.add(
        g.mul(g.sub(length_control, 0.50), 0.35),
        g.add(
            g.mul(g.sub(end_field, 0.5), 0.40),
            g.mul(cloud_delta, 0.11)
        )
    )
)

bar_end = g.minimum(bar_end, 0.035)

end_fade = g.remap(
    g.sub(bar_end, u),
    -0.075, 0.115
)

bar_extent = g.mul(
    g.remap(g.add(s, g.mul(cloud_delta, 17.0)), 66.0, 81.0),
    g.remap(g.add(s, g.mul(fleck_delta, 12.0)), 296.0, 279.0)
)

bars = g.mul(g.mul(bar_mask, end_fade), bar_extent)

bar_color = g.mix(
    flecks,
    rgb(0.0019, 0.0033, 0.0057),
    rgb(0.0077, 0.0150, 0.0210)
)

color = g.mix(
    g.mul(bars, 0.968),
    color, bar_color,
    "Broken near-black dorsal pigmentation"
)


# ---------------------------------------------------------------------------
# Cranial planes, jaw and wet film
# ---------------------------------------------------------------------------

head = g.remap(s, 84.0, 43.0)
cranial = g.mul(head, g.remap(u, 0.44, -0.55))

cranial_color = g.mix(
    clouds,
    rgb(0.014, 0.027, 0.041),
    rgb(0.109, 0.159, 0.168)
)

color = g.mix(
    g.mul(cranial, 0.57),
    color, cranial_color
)

plate_color = g.mix(
    pearl_field,
    rgb(0.193, 0.291, 0.321),
    rgb(0.621, 0.602, 0.495)
)

color = g.mix(
    g.mul(plate, 0.245),
    color, plate_color,
    "Broad pearly reflections in the gill cover"
)

color = g.mix(
    g.mul(bone, 0.35),
    color, rgb(0.687, 0.679, 0.593),
    "Jaw bone and rounded tissue margins"
)

mouth_extent = g.remap(s, 24.85, 22.30)
mouth_abs = g.absolute(mouth_distance)

lip = g.mul(
    mouth_extent,
    g.remap(mouth_abs, 0.89, 0.15)
)

color = g.mix(
    g.mul(lip, 0.45),
    color, rgb(0.255, 0.273, 0.238)
)

mouth = g.mul(
    mouth_extent,
    g.remap(
        g.add(mouth_abs, g.mul(fleck_delta, 0.057)),
        0.248, 0.046
    )
)

color = g.mix(
    mouth,
    color, rgb(0.016, 0.021, 0.019),
    "Small closed oral seam"
)

color = g.mix(
    g.mul(recess, 0.53),
    color, rgb(0.022, 0.034, 0.035)
)

peduncle = g.remap(s, 288.0, 313.0)

peduncle_color = g.mix(
    g.remap(u, -0.90, 0.93),
    rgb(0.025, 0.049, 0.064),
    rgb(0.161, 0.202, 0.193)
)

color = g.mix(peduncle, color, peduncle_color)

variation = g.add(
    0.856,
    g.add(g.mul(clouds, 0.216), g.mul(flecks, 0.069))
)

color = g.vector("SCALE", color, variation)
g.feed(color, shader.inputs["Base Color"])

metal = g.add(
    0.305,
    g.add(
        g.mul(flank, 0.361),
        g.mul(g.remap(u, 0.16, -0.42), 0.183)
    )
)

metal = g.add(metal, g.mul(plate, 0.075))
metal = g.add(metal, g.mul(green_sheen, 0.060))
metal = g.sub(metal, g.mul(recess, 0.13))
metal = g.sub(metal, g.mul(mouth, 0.19))
metal = g.sub(metal, g.mul(peduncle, 0.082))

g.feed(g.saturate(metal), shader.inputs["Metallic"])

slime_field = g.noise(
    g.vector("MULTIPLY", p, (0.146, 0.046, 0.152)),
    1.0, 3.1, 0.56, 0.44,
    "Uneven wet slime film"
)

wet_patches = g.remap(slime_field, 0.31, 0.72)

roughness = g.add(
    0.105,
    g.add(
        g.mul(grain, 0.041),
        g.mul(wet_patches, 0.119)
    )
)

roughness = g.add(roughness, g.mul(recess, 0.055))
roughness = g.add(roughness, g.mul(bars, 0.011))
roughness = g.sub(roughness, g.mul(flank, 0.018))

g.feed(roughness, shader.inputs["Roughness"])

scale_space = g.vector(
    "MULTIPLY", p, (1.53, 0.96, 1.53)
)

scale_density = g.add(
    1.79,
    g.mul(g.remap(s, 212.0, 308.0), 0.59)
)

vor = g.node(
    "ShaderNodeTexVoronoi",
    "Minute natural scale edges"
)

vor.voronoi_dimensions = '3D'
vor.feature = 'DISTANCE_TO_EDGE'
vor.distance = 'EUCLIDEAN'

g.feed(scale_space, vor.inputs["Vector"])
g.feed(scale_density, vor.inputs["Scale"])
vor.inputs["Randomness"].default_value = 0.62

scale_relief = g.remap(
    vor.outputs["Distance"], 0.025, 0.196
)

scale_relief = g.mul(
    scale_relief,
    g.mul(
        g.remap(s, 65.0, 91.0),
        g.remap(s, 314.0, 289.0)
    )
)

scale_normal = g.bump(
    scale_relief, 0.128, 0.0000095,
    None, "Almost invisible scales confined to the normal channel"
)

dent_field = g.noise(
    g.vector("MULTIPLY", p, (0.162, 0.095, 0.157)),
    1.0, 2.6, 0.55, 0.24,
    "Soft tissue irregularities"
)

dent_normal = g.bump(
    dent_field, 0.136, 0.000066,
    scale_normal, "Subtle variation in skin tension"
)

film = g.noise(p, 3.38, 2.1, 0.52, 0.06)

normal = g.bump(
    film, 0.072, 0.000005,
    dent_normal, "Wet film microrelief"
)

g.feed(normal, shader.inputs["Normal"])


# ---------------------------------------------------------------------------
# Recessed internal gill tissue
# ---------------------------------------------------------------------------

GILL, tree, shader = new_material(
    "PackingMackerel | Recessed branchial tissue"
)

g = Graph(tree)
p = g.millimetres()

tissue = g.noise(
    g.vector("MULTIPLY", p, (0.47, 0.19, 0.50)),
    1.0, 3.0, 0.57, 0.31
)

g.feed(
    g.mix(
        tissue,
        rgb(0.022, 0.0055, 0.0057),
        rgb(0.102, 0.0210, 0.0180)
    ),
    shader.inputs["Base Color"]
)

g.feed(0.042, shader.inputs["Metallic"])
g.feed(0.243, shader.inputs["Roughness"])

g.feed(
    g.bump(tissue, 0.13, 0.000042),
    shader.inputs["Normal"]
)


GILL_RETURN, tree, shader = new_material(
    "PackingMackerel | Inner opercular membrane"
)

g = Graph(tree)

n = g.noise(g.millimetres(), 0.54, 2.6, 0.55, 0.18)

g.feed(
    g.mix(
        n,
        rgb(0.065, 0.065, 0.057),
        rgb(0.203, 0.178, 0.154)
    ),
    shader.inputs["Base Color"]
)

g.feed(0.157, shader.inputs["Metallic"])
g.feed(0.227, shader.inputs["Roughness"])


# ---------------------------------------------------------------------------
# Eye and nasal materials
# ---------------------------------------------------------------------------

IRIS, tree, shader = new_material(
    "PackingMackerel | Uneven silver-gold iris"
)

g = Graph(tree)

ix, iy, radius = g.separate(g.attribute("Rays"))

iris_space = g.combine(
    g.mul(ix, 13.2),
    g.mul(iy, 13.2),
    g.mul(radius, 0.29)
)

fibres = g.noise(
    iris_space, 1.0, 3.2, 0.59, 0.21,
    "Fine radial iris fibres"
)

iris_cloud = g.noise(
    g.combine(
        g.mul(ix, 2.73),
        g.mul(iy, 2.73),
        g.mul(radius, 0.12)
    ),
    1.0, 2.4, 0.56, 0.19
)

iris_color = g.ramp(fibres, [
    (0.16, rgb(0.045, 0.060, 0.060)),
    (0.31, rgb(0.126, 0.163, 0.147)),
    (0.43, rgb(0.260, 0.315, 0.295)),
    (0.53, rgb(0.470, 0.483, 0.392)),
    (0.62, rgb(0.626, 0.566, 0.361)),
    (0.73, rgb(0.674, 0.690, 0.588)),
    (0.86, rgb(0.241, 0.335, 0.341)),
])

iris_color = g.mix(
    g.mul(iris_cloud, 0.26),
    iris_color, rgb(0.491, 0.467, 0.327)
)

upper_lid_shadow = g.remap(iy, 0.14, -0.83)

iris_color = g.mix(
    g.mul(upper_lid_shadow, 0.67),
    iris_color, rgb(0.026, 0.043, 0.043)
)

iris_color = g.mix(
    g.mul(g.remap(radius, 0.74, 1.0), 0.63),
    iris_color, rgb(0.028, 0.043, 0.039)
)

iris_color = g.mix(
    g.mul(g.remap(radius, 0.24, 0.0), 0.63),
    iris_color, rgb(0.009, 0.015, 0.017)
)

g.feed(iris_color, shader.inputs["Base Color"])
g.feed(0.623, shader.inputs["Metallic"])

g.feed(
    g.add(0.081, g.mul(iris_cloud, 0.043)),
    shader.inputs["Roughness"]
)


PUPIL, tree, shader = new_material(
    "PackingMackerel | Slightly clouded clear pupil"
)

g = Graph(tree)
p = g.millimetres()

cloud = g.noise(
    p, 0.283, 3.1, 0.54, 0.39,
    "Subtle corneal clouding"
)

fine_cloud = g.noise(p, 1.07, 2.2, 0.53, 0.16)

cloud_amount = g.mul(
    g.remap(cloud, 0.31, 0.73),
    g.add(0.23, g.mul(fine_cloud, 0.26))
)

pupil_color = g.mix(
    cloud_amount,
    rgb(0.0016, 0.0026, 0.0037),
    rgb(0.0210, 0.0300, 0.0340)
)

g.feed(pupil_color, shader.inputs["Base Color"])
g.feed(0.021, shader.inputs["Metallic"])

g.feed(
    g.add(0.072, g.mul(cloud_amount, 0.073)),
    shader.inputs["Roughness"]
)


ORBIT, tree, shader = new_material(
    "PackingMackerel | Wet orbital membrane"
)

g = Graph(tree)

p = g.millimetres()
n = g.noise(p, 0.66, 2.6, 0.56, 0.18)

ix, iy, radius = g.separate(g.attribute("Rays"))

membrane = g.mix(
    n,
    rgb(0.063, 0.087, 0.077),
    rgb(0.278, 0.283, 0.224)
)

membrane = g.mix(
    g.mul(g.remap(iy, 0.34, -0.83), 0.58),
    membrane, rgb(0.023, 0.040, 0.040)
)

g.feed(membrane, shader.inputs["Base Color"])
g.feed(0.338, shader.inputs["Metallic"])
g.feed(0.119, shader.inputs["Roughness"])


NOSTRIL, tree, shader = new_material(
    "PackingMackerel | Nasal recess"
)

shader.inputs["Base Color"].default_value = rgb(0.008, 0.015, 0.015)
shader.inputs["Metallic"].default_value = 0.067
shader.inputs["Roughness"].default_value = 0.235


# ---------------------------------------------------------------------------
# Fin membranes and fine branching rays
# ---------------------------------------------------------------------------

def fin_material(name, dark, membrane, ray_color, metallic, roughness,
                 ventral=False, caudal=False, pectoral=False):
    index, tree, shader = new_material(name)
    g = Graph(tree)

    p = g.millimetres()

    ray, reach, edge = g.separate(g.attribute("Rays"))
    basal, tissue, variation = g.separate(g.attribute("Detail"))
    s, u, unused = g.separate(g.attribute("Anatomy"))

    mottling = g.noise(
        p, 0.255, 3.1, 0.57, 0.19,
        "Soft membrane mottling"
    )

    grain = g.noise(p, 2.38, 2.2, 0.53, 0.12)

    ray_noise = g.noise(
        g.combine(
            g.mul(ray, 0.79),
            g.mul(reach, 1.61),
            1.83
        ),
        1.0, 2.8, 0.56, 0.24
    )

    phase = g.add(
        ray,
        g.add(
            g.mul(g.sub(ray_noise, 0.5), 0.155),
            g.mul(g.sub(mottling, 0.5), 0.051)
        )
    )

    rib_wave = g.sine(g.mul(phase, TAU))

    rib_width = g.add(
        0.53,
        g.mul(g.sub(ray_noise, 0.5), 0.57)
    )

    ribs = g.remap(
        g.sub(rib_wave, rib_width),
        -0.14, 0.40
    )

    ribs = g.mul(
        ribs,
        g.add(0.39, g.mul(ray_noise, 0.61))
    )

    divided = g.sine(
        g.mul(
            g.add(
                g.mul(phase, 2.015),
                g.mul(ray_noise, 0.183)
            ),
            TAU
        )
    )

    divided = g.mul(
        g.remap(divided, 0.70, 0.995),
        g.remap(reach, 0.41, 0.90)
    )

    col = g.mix(
        g.add(0.15, g.mul(mottling, 0.69)),
        dark, membrane
    )

    col = g.mix(g.mul(ribs, 0.68), col, ray_color)
    col = g.mix(g.mul(divided, 0.26), col, ray_color)

    if ventral:
        root_silver = g.ramp(
            g.saturate(g.add(0.5, g.mul(u, 0.5))),
            [
                (0.50, rgb(0.374, 0.478, 0.515)),
                (0.64, rgb(0.590, 0.619, 0.608)),
                (0.72, rgb(0.675, 0.687, 0.651)),
                (0.83, rgb(0.755, 0.772, 0.746)),
                (1.00, rgb(0.826, 0.838, 0.810)),
            ],
            "Silver-white fin foundation"
        )

        root_silver = g.mix(
            g.mul(mottling, 0.11),
            root_silver, rgb(0.731, 0.670, 0.565)
        )

        thin_edge = g.mix(
            mottling,
            rgb(0.666, 0.733, 0.707),
            rgb(0.839, 0.843, 0.766)
        )

        col = g.mix(
            g.mul(g.remap(reach, 0.20, 0.98), 0.72),
            col, thin_edge,
            "Pale light-transmitting outer web"
        )

        col = g.mix(
            g.mul(ribs, 0.38),
            col, rgb(0.522, 0.558, 0.473)
        )

        col = g.mix(
            g.mul(divided, 0.23),
            col, rgb(0.837, 0.831, 0.715)
        )

        col = g.mix(
            g.mul(edge, 0.090),
            col, rgb(0.523, 0.571, 0.496)
        )

        col = g.mix(
            g.mul(basal, 0.987),
            col, root_silver
        )

        col = g.mix(
            g.mul(tissue, 0.115),
            col, rgb(0.750, 0.702, 0.615)
        )

        metal_value = g.add(
            metallic,
            g.mul(basal, 0.177)
        )

    else:
        col = g.mix(
            g.mul(g.remap(reach, 0.48, 1.0), 0.19),
            col, membrane
        )

        col = g.mix(g.mul(edge, 0.43), col, dark)

        if pectoral:
            shoulder_color = g.mix(
                g.remap(u, -0.37, 0.015),
                rgb(0.047, 0.113, 0.139),
                rgb(0.310, 0.410, 0.426)
            )

            col = g.mix(
                g.mul(basal, 0.84),
                col, shoulder_color
            )
        else:
            col = g.mix(g.mul(basal, 0.39), col, dark)

        col = g.mix(
            g.mul(tissue, 0.14),
            col, rgb(0.326, 0.374, 0.346)
        )

        metal_value = metallic

    if caudal:
        root_tint = g.mix(
            g.remap(u, -0.90, 0.93),
            rgb(0.025, 0.049, 0.064),
            rgb(0.161, 0.202, 0.193)
        )

        col = g.mix(
            g.remap(s, 313.0, 322.0),
            root_tint, col,
            "Continuous caudal root"
        )

    g.feed(col, shader.inputs["Base Color"])
    g.feed(metal_value, shader.inputs["Metallic"])

    rough = g.add(
        roughness,
        g.add(
            g.mul(g.sub(grain, 0.5), 0.052),
            g.mul(g.sub(mottling, 0.5), 0.071)
        )
    )

    g.feed(rough, shader.inputs["Roughness"])

    relief = g.add(
        g.add(
            g.mul(ribs, 0.91),
            g.mul(divided, 0.32)
        ),
        g.mul(grain, 0.058)
    )

    relief = g.mul(
        relief,
        g.add(
            0.38,
            g.mul(g.remap(reach, 0.0, 0.36), 0.62)
        )
    )

    g.feed(
        g.bump(
            relief,
            0.34 if ventral else 0.33,
            0.000052 if ventral else 0.000055,
            None, "Unequal branching fin rays"
        ),
        shader.inputs["Normal"]
    )

    return index


PECTORAL = fin_material(
    "PackingMackerel | Smoky pectoral membrane",
    rgb(0.011, 0.023, 0.029),
    rgb(0.099, 0.150, 0.154),
    rgb(0.193, 0.236, 0.208),
    0.241, 0.190,
    pectoral=True
)

DORSAL = fin_material(
    "PackingMackerel | Folded dorsal tissue",
    rgb(0.006, 0.014, 0.022),
    rgb(0.052, 0.090, 0.110),
    rgb(0.133, 0.175, 0.166),
    0.239, 0.199
)

VENTRAL = fin_material(
    "PackingMackerel | Pale ventral membranes",
    rgb(0.468, 0.530, 0.503),
    rgb(0.735, 0.762, 0.703),
    rgb(0.823, 0.804, 0.690),
    0.191, 0.176,
    ventral=True
)

CAUDAL = fin_material(
    "PackingMackerel | Graphite caudal rays",
    rgb(0.008, 0.017, 0.024),
    rgb(0.098, 0.146, 0.153),
    rgb(0.192, 0.234, 0.209),
    0.261, 0.192,
    caudal=True
)


# ---------------------------------------------------------------------------
# Geometry utilities
# ---------------------------------------------------------------------------

def vertex(x, s, z, a=(0.0, 0.0, 12.0), d=(0.0, 0.0, 0.0),
           rr=(0.0, 0.0, 0.0)):
    index = len(verts)

    verts.append((
        float(x),
        float(s) - 180.0,
        max(0.0, float(z))
    ))

    anatomy.append(tuple(float(v) for v in a))
    details.append(tuple(float(v) for v in d))
    rays.append(tuple(float(v) for v in rr))

    return index


def face(indices, mat, weight=1.0):
    clean = []

    for index in indices:
        if not clean or clean[-1] != index:
            clean.append(index)

    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()

    if len(clean) >= 3 and len(set(clean)) == len(clean):
        faces.append(tuple(clean))
        face_mats.append(mat)
        face_weights.append(float(weight))


def edge_key(a, b):
    return (min(a, b), max(a, b))


def sharp(a, b):
    if a != b:
        sharp_edges.add(edge_key(a, b))


def seam(a, b):
    if a != b:
        seam_edges.add(edge_key(a, b))


def seam_ring(ring):
    for i, a in enumerate(ring):
        seam(a, ring[(i + 1) % len(ring)])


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


def ring_strip(a, b, mat, weight=1.0):
    for j in range(len(a)):
        k = (j + 1) % len(a)
        face((a[j], b[j], b[k], a[k]), mat, weight)


def ring_cap(ring, centre, mat, first, weight=1.0):
    for j in range(len(ring)):
        k = (j + 1) % len(ring)

        if first:
            face((centre, ring[j], ring[k]), mat, weight)
        else:
            face((centre, ring[k], ring[j]), mat, weight)


def solid_grid(top, bottom, mat, weight=1.0):
    start = len(faces)
    rows = len(top)
    cols = len(top[0])

    for i in range(rows - 1):
        for j in range(cols - 1):
            face((
                top[i][j],
                top[i + 1][j],
                top[i + 1][j + 1],
                top[i][j + 1]
            ), mat, weight)

            face((
                bottom[i][j],
                bottom[i][j + 1],
                bottom[i + 1][j + 1],
                bottom[i + 1][j]
            ), mat, weight * 0.49)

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

        face((b, a, d, c), mat, weight * 0.40)

        seam(a, b)
        seam(c, d)

        if not (j == 0 and jj == 0):
            sharp(a, b)
            sharp(c, d)

    seam(top[0][0], bottom[0][0])

    orient_component(start)


# ---------------------------------------------------------------------------
# Continuous body profile
# ---------------------------------------------------------------------------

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
    return (
        0.062 +
        0.185 * smooth(0.0, 26.0, s) +
        0.012 * sin(0.19 * s)
    )


def mouth_x(s):
    return x_at(s, mouth_u(s))


EYE_S = 31.95
EYE_X = x_at(EYE_S, -0.236)

NASALS = [
    (13.45, x_at(13.45, -0.238), 1.24, 0.58, -0.22),
    (18.15, x_at(18.15, -0.341), 1.45, 0.66,  0.17),
]


# The opercular margin sweeps continuously into the throat.
# The terminating edge does not reverse direction at the belly.
plate_boundaries = [
    (-1.000, 46.8, 64.5),
    (-0.900, 46.5, 65.1),
    (-0.790, 46.4, 67.8),
    (-0.675, 46.8, 71.4),
    (-0.540, 47.9, 74.8),
    (-0.390, 49.4, 77.6),
    (-0.240, 51.2, 79.3),
    (-0.100, 52.8, 79.9),
    ( 0.050, 53.9, 79.2),
    ( 0.190, 53.5, 77.4),
    ( 0.335, 51.8, 74.8),
    ( 0.475, 48.6, 71.0),
    ( 0.595, 45.7, 66.4),
    ( 0.695, 44.3, 62.5),
    ( 0.790, 43.8, 59.3),
    ( 0.885, 43.7, 57.5),
    ( 1.000, 43.7, 56.6),
]


def margins(u):
    return (
        interpolate(plate_boundaries, u, 1),
        interpolate(plate_boundaries, u, 2)
    )


def cheek_weight(u):
    return window(u, -0.43, -0.13, 0.395, 0.692)


def operculum_weight(u):
    return window(u, -0.874, -0.602, 0.452, 0.818)


dents = [
    ( 98.0,  0.18,  8.2, 0.125, 0.150),
    (126.0, -0.48, 10.5, 0.165, 0.170),
    (149.0,  0.38, 13.0, 0.130, 0.235),
    (174.0, -0.06, 10.0, 0.158, 0.128),
    (194.0,  0.54,  9.5, 0.135, 0.158),
    (224.0, -0.32,  8.7, 0.155, 0.142),
    (249.0,  0.22,  7.0, 0.180, 0.091),
]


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
        0.42 * bell(u + 0.956, 0.040) *
        window(s, 85.0, 96.0, 138.0, 151.0)
    )

    if 0.0 < s < 27.0:
        d = x - mouth_x(s)
        w = window(s, 0.0, 3.0, 22.3, 25.2)

        relief += w * (
            -0.264 * bell(d, 0.315) +
             0.208 * bell(d + 0.55, 0.40) +
             0.129 * bell(d - 0.66, 0.52) +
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

    relief -= (
        0.31 * bell(u + 0.024, 0.238) *
        window(s, 39.0, 47.0, 56.0, 67.0)
    )

    relief += (
        0.39 * bell(u - 0.305, 0.206) *
        window(s, 25.0, 35.0, 43.0, 54.0)
    )

    relief += (
        0.39 * bell(u + 0.095, 0.450) *
        window(s, 50.0, 59.0, 69.0, 78.0)
    )

    relief += (
        0.37 * bell(u + 0.174, 0.152) *
        window(s, 78.0, 81.0, 85.0, 91.0)
    )

    relief += (
        0.31 * bell(u - 0.885, 0.074) *
        window(s, 112.0, 117.0, 123.0, 131.0)
    )

    if socket and 20.0 < s < 44.0:
        ds = (s - EYE_S) * 0.976
        dx = (x - EYE_X) * 1.014
        d = sqrt(ds * ds + dx * dx)

        relief -= 1.07 * bell(d, 6.52)
        relief += 0.24 * bell(d - 8.13, 1.06)

    if nasal and 9.0 < s < 22.0:
        for ns, nx, ra, rb, angle in NASALS:
            ds = s - ns
            dx = x - nx

            aa = (ds * cos(angle) + dx * sin(angle)) / ra
            bb = (-ds * sin(angle) + dx * cos(angle)) / rb

            relief -= 0.22 * exp(-(aa * aa + bb * bb) * 0.85)

    natural = (
        0.097 * sin(0.092 * s + 3.7 * u + side * 0.48) *
        sin(0.040 * s - 2.9 * u) +
        0.064 * sin(0.061 * s - 5.15 * u + side * 1.37)
    )

    relief += (
        natural * cross *
        window(s, 23.0, 68.0, 245.0, 294.0)
    )

    if side > 0:
        for ds, du, ws, wu, depth in dents:
            relief -= (
                depth * bell(s - ds, ws) *
                bell(u - du, wu) * cross
            )
    else:
        relief -= (
            0.12 * bell(u - 0.05, 0.43) *
            window(s, 62.0, 93.0, 197.0, 238.0)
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

    u = clamp(
        (x - c) / max(0.0001, r),
        -0.99999, 0.99999
    )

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
        0.34 * bell(u + 0.956, 0.043) *
        window(s, 89.0, 102.0, 138.0, 150.0)
    )

    cheek_recess = (
        0.071 * bell(u - 0.265, 0.103) *
        window(s, 25.0, 33.0, 43.0, 49.0)
    )

    return (s, u, d), (
        clamp(groove + cheek_recess),
        clamp(jaw + lip),
        0.0
    )


mouth_positive = [
    0.0, 0.032, 0.073, 0.149, 0.266, 0.411, 0.571,
    0.734, 0.898, 1.064, 1.232, 1.400, PI * 0.5
]

body_positive = [
    0.0, 0.130, 0.259, 0.385, 0.503, 0.612, 0.723,
    0.840, 0.972, 1.116, 1.267, 1.419, PI * 0.5
]

mouth_angles = (
    [-a for a in reversed(mouth_positive[1:])] +
    mouth_positive
)

base_angles = (
    [-a for a in reversed(body_positive[1:])] +
    body_positive
)


def angles_at(s):
    blend = smooth(23.5, 38.6, s)

    bias = math.asin(clamp(mouth_u(s), -0.95, 0.95))
    bias *= 1.0 - smooth(24.5, 38.6, s)

    result = []

    for m, b in zip(mouth_angles, base_angles):
        a = lerp(m, b, blend)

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

        ring.append(
            vertex(x, s, skin_height(s, u, side), aa, dd)
        )

    return ring


# ---------------------------------------------------------------------------
# Sculpted cheek and overlapping operculum
# ---------------------------------------------------------------------------

def cheek_ring(row):
    ring = []

    for u, side in cross_section(base_angles):
        edge, operculum = margins(u)

        w = cheek_weight(u)
        h = 0.58 if side > 0 else 0.35

        if row == 0:
            s = lerp(38.60, edge - 1.50, 0.40)
            offset = 0.14 * h * w
            sheen = 0.18 * w
            pale = 0.0

        elif row == 1:
            s = lerp(38.60, edge - 1.50, 0.79)
            offset = 0.56 * h * w
            sheen = 0.39 * w
            pale = 0.025 * w

        elif row == 2:
            s = edge - 1.50
            offset = 0.88 * h * w
            sheen = 0.51 * w
            pale = 0.044 * w

        elif row == 3:
            s = edge - 0.42
            offset = h * w
            sheen = 0.54 * w
            pale = 0.073 * w

        elif row == 4:
            s = edge
            offset = 0.63 * h * w
            sheen = 0.42 * w
            pale = 0.046 * w

        elif row == 5:
            s = edge + 0.44 - 0.28 * w
            offset = 0.085 * h * w
            sheen = 0.20 * w
            pale = 0.0

        else:
            s = edge + 1.95
            offset = 0.0
            sheen = 0.09 * w
            pale = 0.0

        x = x_at(s, u)
        z0 = skin_height(s, u, side)

        if side < 0:
            offset *= smooth(0.04, 2.1, z0)

        aa, dd = body_attributes(s, u, x)
        dd = (dd[0], clamp(dd[1] + pale), sheen)

        ring.append(vertex(
            x, s, z0 + side * offset, aa, dd
        ))

    return ring


def operculum_ring(row):
    ring = []

    for u, side in cross_section(base_angles):
        cheek, edge = margins(u)
        previous = cheek + 1.95

        w = operculum_weight(u)

        if side > 0:
            height = (
                1.16 +
                0.30 * bell(u + 0.078, 0.34) +
                0.052 * sin(6.1 * u + 0.47)
            )
        else:
            height = 0.49

        if side < 0:
            w *= smooth(
                0.045, 2.60,
                skin_height(edge, u, side)
            )

        if row == 0:
            s = lerp(previous, edge - 2.65, 0.22)
            offset = 0.068 * height * w
            sheen = 0.24 * w
            pale = 0.0

        elif row == 1:
            s = lerp(previous, edge - 2.65, 0.47)
            offset = 0.252 * height * w
            sheen = 0.54 * w
            pale = 0.0

        elif row == 2:
            s = lerp(previous, edge - 2.65, 0.74)
            offset = 0.522 * height * w
            sheen = 0.73 * w
            pale = 0.018 * w

        elif row == 3:
            s = edge - 2.65
            offset = 0.809 * height * w
            sheen = 0.79 * w
            pale = 0.037 * w

        elif row == 4:
            s = edge - 0.92
            offset = 0.956 * height * w
            sheen = 0.76 * w
            pale = 0.064 * w

        elif row == 5:
            s = edge - 0.29
            offset = height * w
            sheen = 0.68 * w
            pale = 0.097 * w

        elif row == 6:
            s = edge
            offset = 0.874 * height * w
            sheen = 0.51 * w
            pale = 0.084 * w

        elif row == 7:
            s = edge + 0.24 - 0.31 * w
            offset = 0.649 * height * w
            sheen = 0.33 * w
            pale = 0.028 * w

        elif row == 8:
            s = edge + 0.48 - 1.40 * w
            offset = 0.455 * height * w
            sheen = 0.11 * w
            pale = 0.0

        elif row == 9:
            s = edge + 0.73 - 2.09 * w
            offset = 0.098 * height * w
            sheen = 0.035 * w
            pale = 0.0

        elif row == 10:
            s = edge + 0.99 - 2.09 * w
            offset = -0.245 * height * w
            sheen = 0.024 * w
            pale = 0.0

        elif row == 11:
            s = edge + 1.27 - 1.23 * w
            offset = -0.265 * height * w
            sheen = 0.045 * w
            pale = 0.0

        elif row == 12:
            s = edge + 1.61 - 0.61 * w
            offset = -0.096 * height * w
            sheen = 0.045 * w
            pale = 0.0

        else:
            s = edge + 2.30
            offset = -0.008 * height * w
            sheen = 0.025 * w
            pale = 0.0

        x = x_at(s, u)
        z0 = skin_height(s, u, side)

        aa, dd = body_attributes(s, u, x)

        dd = (
            dd[0],
            clamp(dd[1] + pale),
            clamp(sheen)
        )

        ring.append(vertex(
            x, s, z0 + side * offset, aa, dd
        ))

    return ring


body_start = len(faces)
body_rings = []
ring_types = []


def append_body_ring(ring, kind="body", row=-1):
    body_rings.append(ring)
    ring_types.append((kind, row))


front_samples = [
    0.60, 1.42, 2.65, 4.30, 6.45, 8.85, 11.20, 13.45,
    15.70, 18.15, 20.25, 22.10, 23.70, 25.10, 26.95,
    29.15, 31.65, 34.05, 36.35, 38.60
]

for sample in front_samples:
    append_body_ring(ordinary_ring(sample), "head")

for row in range(7):
    append_body_ring(cheek_ring(row), "cheek", row)

for row in range(14):
    append_body_ring(operculum_ring(row), "operculum", row)

for fraction in (0.28, 0.56, 0.81):
    ring = []

    for u, side in cross_section(base_angles):
        s = lerp(margins(u)[1] + 2.30, 86.3, fraction)
        x = x_at(s, u)
        aa, dd = body_attributes(s, u, x)

        ring.append(
            vertex(x, s, skin_height(s, u, side), aa, dd)
        )

    append_body_ring(ring, "shoulder")


trunk_samples = [
    86.3, 90.2, 95.4, 103.0, 112.0, 122.0, 133.0, 145.0,
    157.0, 170.0, 183.0, 196.0, 208.0, 220.0, 231.0, 242.0,
    252.0, 262.0, 271.0, 279.0, 286.0, 292.0, 297.5, 302.0,
    306.0, 309.5, 313.0
]

for sample in trunk_samples:
    append_body_ring(ordinary_ring(sample))


for i in range(len(body_rings) - 1):
    a = body_rings[i]
    b = body_rings[i + 1]

    kind, row = ring_types[i]
    next_kind, next_row = ring_types[i + 1]

    seam(a[0], b[0])
    seam(a[24], b[24])

    for j in range(len(a)):
        k = (j + 1) % len(a)

        upper = j < 24
        material = SKIN

        if upper:
            if kind in ("head", "cheek", "operculum"):
                weight = 2.80
            elif kind == "shoulder":
                weight = 2.05
            else:
                weight = 1.65
        else:
            weight = 0.48 if kind == "body" else 0.62

        if kind == "operculum" and next_kind == "operculum":
            ua = anatomy[a[j]][1]
            ub = anatomy[a[k]][1]
            mid_u = 0.5 * (ua + ub)

            active = operculum_weight(mid_u)

            if not upper:
                active *= smooth(
                    0.045, 2.60,
                    skin_height(margins(mid_u)[1], mid_u, -1)
                )

            if active > 0.62:
                if row in (8, 10):
                    material = GILL_RETURN
                    weight *= 0.61

                elif row == 9:
                    material = GILL
                    weight *= 0.66

        face((a[j], b[j], b[k], a[k]), material, weight)

    if kind == "operculum" and row in (7, 11):
        seam_ring(a)


snout = vertex(
    2.38, 0.0, 15.92,
    (0.0, 0.062, 0.0),
    (0.0, 0.12, 0.0)
)

ring_cap(body_rings[0], snout, SKIN, True, 2.25)

seam(snout, body_rings[0][0])
seam(snout, body_rings[0][24])


# ---------------------------------------------------------------------------
# Continuous deeply forked caudal fin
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

tail_nicks = {
    3: 0.43,
    6: 0.55,
    9: 0.29,
    15: 0.34,
    18: 0.48,
    21: 0.27,
}

last_ring = body_rings[-1]

tail_top = [list(last_ring[:25])]
tail_bottom = [
    [last_ring[0]] +
    list(reversed(last_ring[25:])) +
    [last_ring[24]]
]

seam_ring(last_ring)

for j in range(25):
    v = j / 24.0
    lateral = abs(2.0 * v - 1.0)

    for index in (tail_top[0][j], tail_bottom[0][j]):
        rays[index] = (v * 29.6, 0.0, lateral ** 6.0)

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
        s -= 0.91 * arch * lateral ** 1.8
        s -= tail_nicks.get(j, 0.0) * q ** 5

        x = lerp(root_x, tip_x, q)

        x += polarity * (
            1.88 * arch * lateral ** 1.55 +
            0.21 * sin(TAU * q) * lateral
        )

        floor_height = (
            0.65 + 0.31 * lateral +
            0.26 * (0.5 + 0.5 * sin(5.0 * v + 0.25)) +
            0.12 * sin(10.0 * v + 0.22)
        )

        zc = lerp(root_z, floor_height, smooth(0.0, 1.0, q))
        zc += 0.28 * arch * (1.0 - 0.38 * lateral)
        zc += 0.14 * arch * sin(4.0 * v + 0.42)
        zc += 0.055 * q * sin(2.55 * j + 0.74)

        leading = lateral ** 6.0

        skeletal = (
            0.094 +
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
            0.15 * (1.0 - q),
            0.0
        )

        rr = (
            v * 29.6 + 0.079 * sin(12.4 * v),
            q,
            clamp(0.94 * leading + 0.19 * q ** 4)
        )

        row_top.append(vertex(
            x, s, zc + half_thickness, aa, dd, rr
        ))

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
        ), CAUDAL, 1.39)

        face((
            tail_bottom[i][j],
            tail_bottom[i][j + 1],
            tail_bottom[i + 1][j + 1],
            tail_bottom[i + 1][j]
        ), CAUDAL, 0.50)

    face((
        tail_top[i + 1][0],
        tail_top[i][0],
        tail_bottom[i][0],
        tail_bottom[i + 1][0]
    ), CAUDAL, 0.57)

    face((
        tail_top[i][24],
        tail_top[i + 1][24],
        tail_bottom[i + 1][24],
        tail_bottom[i][24]
    ), CAUDAL, 0.57)

    for j in (0, 24):
        seam(tail_top[i][j], tail_top[i + 1][j])
        seam(tail_bottom[i][j], tail_bottom[i + 1][j])

        if i > 0:
            sharp(tail_top[i][j], tail_top[i + 1][j])
            sharp(tail_bottom[i][j], tail_bottom[i + 1][j])


for j in range(24):
    face((
        tail_top[-1][j + 1],
        tail_top[-1][j],
        tail_bottom[-1][j],
        tail_bottom[-1][j + 1]
    ), CAUDAL, 0.48)

    sharp(tail_top[-1][j], tail_top[-1][j + 1])
    sharp(tail_bottom[-1][j], tail_bottom[-1][j + 1])

    seam(tail_top[-1][j], tail_top[-1][j + 1])
    seam(tail_bottom[-1][j], tail_bottom[-1][j + 1])

seam(tail_top[-1][0], tail_bottom[-1][0])

orient_component(body_start)


# ---------------------------------------------------------------------------
# Low-profile asymmetric socketed eyes
# ---------------------------------------------------------------------------

def build_eye(side):
    start = len(faces)

    n = 32 if side > 0 else 20
    weight = 3.40 if side > 0 else 0.68

    centre_skin, centre_u = surface_at_x(
        EYE_S, EYE_X, side, socket=False
    )

    epsilon = 0.15

    slope_s = (
        surface_at_x(
            EYE_S + epsilon, EYE_X, side, socket=False
        )[0] -
        surface_at_x(
            EYE_S - epsilon, EYE_X, side, socket=False
        )[0]
    ) / (2.0 * epsilon)

    slope_x = (
        surface_at_x(
            EYE_S, EYE_X + epsilon, side, socket=False
        )[0] -
        surface_at_x(
            EYE_S, EYE_X - epsilon, side, socket=False
        )[0]
    ) / (2.0 * epsilon)

    rings = []

    specs = [
        (9.15, -0.61, 1.00),
        (8.66,  0.015, 1.00),
        (8.10,  0.295, 1.00),
        (7.62,  0.269, 1.00),
        (7.23,  0.114, 1.00),
        (6.91,  0.105, 1.00),
        (6.65,  0.157, 1.00),
        (6.29,  0.243, 0.76),
        (5.75,  0.353, 0.38),
        (5.26,  0.442, 0.08),
        (5.12,  0.475, 0.00),
        (3.43,  0.667, 0.00),
        (1.72,  0.797, 0.00),
    ]

    strip_materials = [
        SKIN, SKIN, SKIN, SKIN,
        ORBIT, ORBIT,
        IRIS, IRIS, IRIS, IRIS,
        PUPIL, PUPIL
    ]

    for i, (radius, lift, iris_coordinate) in enumerate(specs):
        ring = []

        for j in range(n):
            a = TAU * j / n
            ca = cos(a)
            sa = sin(a)

            lid_shape = (
                1.0 +
                0.036 * sin(2.0 * a + 0.39) +
                0.017 * sin(3.0 * a - 0.74) +
                0.008 * sin(5.0 * a - 0.35)
            )

            limbus_shape = (
                1.0 +
                0.018 * cos(2.0 * a + 0.57) +
                0.012 * sin(3.0 * a - 0.29) +
                0.006 * sin(5.0 * a + 1.12)
            )

            pupil_shape = (
                1.0 +
                0.038 * cos(2.0 * a + 0.30) +
                0.025 * sin(3.0 * a + 0.84) +
                0.012 * cos(5.0 * a - 0.63) +
                0.006 * sin(7.0 * a + 0.46)
            )

            pupil_mix = 1.0 - smooth(5.10, 6.66, radius)
            lid_mix = smooth(6.62, 9.15, radius)

            shape = lerp(limbus_shape, pupil_shape, pupil_mix)
            shape = lerp(shape, lid_shape, lid_mix)

            radius_local = radius * shape

            ds = radius_local * ca * 1.020
            dx = radius_local * sa * 0.984

            ds += 0.195 * pupil_mix
            dx -= 0.166 * pupil_mix

            s = EYE_S + ds
            x = EYE_X + dx

            z0, u = surface_at_x(s, x, side, socket=False)

            plane = centre_skin + slope_s * ds + slope_x * dx

            plane_mix = 0.52 * (
                1.0 - smooth(3.3, 7.12, radius)
            )

            support = lerp(z0, plane, plane_mix)

            lid_fold = (
                0.121 * max(0.0, -sa) +
                0.052 * max(0.0, sa) +
                0.041 * sin(3.0 * a + 0.34)
            ) * bell(radius - 8.08, 0.68)

            cornea = (
                0.028 * sin(a + 0.23) *
                bell(radius - 4.0, 2.5)
            )

            z = support + side * (lift + lid_fold + cornea)

            if side < 0:
                z = max(0.035, z)

            dd = (
                0.0,
                0.125 * bell(radius - 8.07, 0.64),
                0.13 * bell(radius - 7.95, 0.92)
            )

            rr = (ca, sa, iris_coordinate)

            ring.append(vertex(
                x, s, z, (s, u, 12.0), dd, rr
            ))

        rings.append(ring)

    for i, mat in enumerate(strip_materials):
        ring_strip(rings[i], rings[i + 1], mat, weight)

    centre_s = EYE_S + 0.195
    centre_x = EYE_X - 0.166

    centre_z = (
        centre_skin +
        slope_s * 0.195 -
        slope_x * 0.166 +
        side * 0.842
    )

    centre = vertex(
        centre_x, centre_s, max(0.035, centre_z),
        (centre_s, centre_u, 12.0),
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0)
    )

    buried = vertex(
        EYE_X, EYE_S,
        max(0.035, centre_skin - side * 3.45),
        (EYE_S, centre_u, 12.0)
    )

    ring_cap(rings[-1], centre, PUPIL, False, weight)
    ring_cap(rings[0], buried, SKIN, True, weight * 0.18)

    seam_ring(rings[0])

    orient_component(start)


for side in (1, -1):
    build_eye(side)


# ---------------------------------------------------------------------------
# Paired nasal recesses
# ---------------------------------------------------------------------------

def build_nostril(side, ns, nx, length, width, angle):
    start = len(faces)

    n = 12 if side > 0 else 9
    weight = 2.55 if side > 0 else 0.58
    rings = []

    for k, (radius, lift) in enumerate([
        (1.40, -0.225),
        (1.12,  0.073),
        (0.88,  0.151),
        (0.64,  0.026),
        (0.43, -0.080),
    ]):
        ring = []

        for j in range(n):
            a = TAU * j / n

            shape = (
                1.0 +
                0.045 * sin(3.0 * a + 0.23) +
                0.022 * cos(2.0 * a)
            )

            ds = length * radius * cos(a) * shape
            dx = width * radius * sin(a) * shape

            s = ns + ds * cos(angle) - dx * sin(angle)
            x = nx + ds * sin(angle) + dx * cos(angle)

            z0, u = surface_at_x(s, x, side, nasal=False)

            ring.append(vertex(
                x, s, z0 + side * lift,
                (s, u, 12.0),
                (
                    0.105 if k == 2 else 0.0,
                    0.12 if k == 1 else 0.0,
                    0.0
                )
            ))

        rings.append(ring)

    for k in range(4):
        ring_strip(
            rings[k], rings[k + 1],
            SKIN if k < 3 else NOSTRIL,
            weight
        )

    z0, u = surface_at_x(ns, nx, side, nasal=False)

    centre = vertex(
        nx, ns, z0 - side * 0.142,
        (ns, u, 12.0)
    )

    buried = vertex(
        nx, ns, z0 - side * 0.57,
        (ns, u, 12.0)
    )

    ring_cap(rings[-1], centre, NOSTRIL, False, weight)
    ring_cap(rings[0], buried, SKIN, True, weight * 0.24)

    seam_ring(rings[0])

    orient_component(start)


for side in (1, -1):
    for nasal in NASALS:
        build_nostril(side, *nasal)


# ---------------------------------------------------------------------------
# Paired pectorals, pelvic fins and first folded dorsal
# ---------------------------------------------------------------------------

def build_flank_web(kind, side, lengths, start, base_length,
                    ray_count, clearance):
    if kind == "pectoral":
        qs = (
            [0.0, 0.039, 0.108, 0.237, 0.449, 0.665, 0.866, 1.0]
            if side > 0 else
            [0.0, 0.085, 0.253, 0.505, 0.781, 1.0]
        )

        material = PECTORAL
        depth = 0.59
        root_thickness = 0.75
        tip_thickness = 0.082

    elif kind == "pelvic":
        qs = (
            [0.0, 0.047, 0.121, 0.245, 0.443, 0.665, 0.865, 1.0]
            if side > 0 else
            [0.0, 0.085, 0.238, 0.476, 0.755, 1.0]
        )

        material = VENTRAL
        depth = 0.74
        root_thickness = 0.95
        tip_thickness = 0.086

    else:
        qs = [0.0, 0.081, 0.217, 0.421, 0.652, 0.858, 1.0]

        material = DORSAL
        depth = 0.49
        root_thickness = 0.56
        tip_thickness = 0.081

    top = []
    bottom = []

    for i, length in enumerate(lengths):
        v = i / (len(lengths) - 1)

        if kind == "pectoral":
            root_u = -0.306 + 0.280 * v
            root_s = margins(root_u)[1] + 0.66 + 1.53 * v
        else:
            root_s = start + base_length * v

        row_top = []
        row_bottom = []

        for q in qs:
            distance = length * q
            s = root_s + distance
            arch = sin(PI * q)

            if kind == "pectoral":
                u = (
                    root_u -
                    distance * (0.00487 - 0.00315 * v) -
                    0.016 * arch * (1.0 - v)
                )

            elif kind == "pelvic":
                phi = (
                    0.570 - 0.207 * v +
                    distance * (0.0113 - 0.0025 * v) +
                    0.012 * arch * (1.0 - 0.40 * v)
                )

                u = cos(phi)

            else:
                phi = (
                    0.153 - 0.078 * v +
                    distance * (0.0094 - 0.0022 * v) +
                    0.011 * arch
                )

                u = -cos(phi)

            c, r, h, zc = section(s)

            x = c + r * u
            z_skin = skin_height(s, u, side)

            transverse = sqrt(max(0.0, 1.0 - u * u))

            nx = h * u
            nz = r * transverse

            magnitude = max(0.00001, sqrt(nx * nx + nz * nz))

            nx /= magnitude
            nz /= magnitude

            attached = smooth(
                0.0, 0.133 if kind != "dorsal" else 0.154, q
            )

            basal_ridge = (
                (0.48 if kind == "pelvic" else 0.32) *
                bell(q - 0.138, 0.103) *
                (0.64 + 0.36 * sin(PI * v))
            )

            free_distance = (
                clearance *
                (0.63 + 0.37 * arch) *
                (0.71 + 0.29 * sin(PI * v))
            )

            free_distance += (
                0.069 * sin(i * 2.73 + 0.58) *
                smooth(0.12, 0.78, q)
            )

            free_distance += (
                0.092 * q * q *
                sin(5.3 * v + 1.38 * q)
            )

            lift = (
                -depth * (1.0 - attached) +
                attached * free_distance +
                basal_ridge
            )

            thickness = (
                tip_thickness +
                root_thickness * (1.0 - q) ** 2.18 +
                0.126 * bell(v, 0.14) * (1.0 - 0.69 * q)
            )

            if side < 0:
                lift *= 0.24
                thickness *= 0.62

            if kind == "pelvic":
                lateral = 0.74
            elif kind == "dorsal":
                lateral = 0.57
            else:
                lateral = 0.84

            x_out = x + nx * lateral * lift
            z_out = z_skin + side * (
                max(nz, 0.42) * lift +
                0.14 * clearance * arch * attached
            )

            x_in = x_out - nx * lateral * thickness
            z_in = z_out - side * max(nz, 0.48) * thickness

            if side < 0:
                z_out = max(0.026, z_out)
                z_in = max(z_out + 0.063, z_in)

            edge = (
                0.78 * bell(v, 0.118) +
                0.18 * bell(v - 1.0, 0.11)
            )

            rr = (
                v * ray_count +
                0.065 * sin(12.1 * v) +
                0.022 * sin(27.0 * v),
                q, clamp(edge)
            )

            dd = (
                1.0 - smooth(0.038, 0.46, q),
                0.74 * bell(q - 0.135, 0.166),
                v
            )

            aa = (s, u, 12.0)

            row_top.append(vertex(
                x_out, s, z_out, aa, dd, rr
            ))

            row_bottom.append(vertex(
                x_in, s, z_in, aa, dd, rr
            ))

        top.append(row_top)
        bottom.append(row_bottom)

    weight = 1.49 if side > 0 else 0.38

    solid_grid(top, bottom, material, weight)


pectoral_lengths = [
    34.8, 40.3, 44.7, 43.6,
    39.0, 38.8, 34.2, 33.3,
    27.8, 26.4, 22.0, 19.1,
    15.7, 11.1, 7.1, 3.7
]

for side in (1, -1):
    build_flank_web(
        "pectoral", side,
        pectoral_lengths,
        79.9, 2.2, 14.3,
        1.03 if side > 0 else 0.49
    )


pelvic_lengths = [
    24.8, 27.5, 28.2, 25.2,
    24.8, 21.6, 22.3, 17.6,
    15.2, 11.7, 8.2, 4.1
]

for side in (1, -1):
    build_flank_web(
        "pelvic", side,
        pelvic_lengths,
        116.8, 6.9, 9.4,
        2.13 if side > 0 else 0.58
    )


folded_lengths = [
    25.0, 29.6, 31.6, 29.0,
    29.6, 25.8, 26.1, 22.6,
    21.4, 17.1, 15.7, 12.3, 8.3
]

build_flank_web(
    "dorsal", 1,
    folded_lengths,
    89.5, 49.4, 12.3, 0.57
)


# ---------------------------------------------------------------------------
# Median fins
# ---------------------------------------------------------------------------

# The anal fin and lower finlets grow from the actual ventral edge.
# Their rays rotate upward into a relaxed fold, creating a visible
# separation from the skin while preserving the slim belly silhouette.
#
# The dorsal webs use the same swept-ray construction with a free leading
# edge and a narrowing, irregular trailing web.

def build_median_web(kind, start, base_length, lengths, slopes,
                     ray_count, number=0):
    ventral = kind in ("anal", "lower_finlet")
    small = kind in ("upper_finlet", "lower_finlet")

    if small:
        qs = [0.0, 0.102, 0.249, 0.485, 0.755, 1.0]
        root_depth = 0.54
        root_thickness = 0.49
        tip_thickness = 0.071

    elif ventral:
        qs = [0.0, 0.050, 0.135, 0.265, 0.460, 0.677, 0.865, 1.0]
        root_depth = 0.81
        root_thickness = 0.83
        tip_thickness = 0.086

    else:
        qs = [0.0, 0.094, 0.249, 0.474, 0.704, 0.881, 1.0]
        root_depth = 1.05
        root_thickness = 0.73
        tip_thickness = 0.095

    top = []
    bottom = []

    for i, (length, slope) in enumerate(zip(lengths, slopes)):
        v = i / (len(lengths) - 1)
        root_s = start + base_length * v

        row_top = []
        row_bottom = []

        for q in qs:
            travel = length * q
            s = root_s + travel

            c, r, h, zc = section(s)

            arch = sin(PI * q)
            reach = travel * slope

            emerge = smooth(
                0.0, 0.205 if small else 0.153, q
            )

            flesh = (
                (0.28 if small else 0.46) *
                bell(q - 0.156, 0.127) *
                (0.61 + 0.39 * sin(PI * v))
            )

            thickness = (
                tip_thickness +
                root_thickness * (1.0 - q) ** 2.12 +
                (0.075 if small else 0.116) *
                bell(v, 0.17) * (1.0 - 0.71 * q)
            )

            if ventral:
                z_rel = (
                    (0.20 if small else 0.36) +
                    reach +
                    (0.11 if small else 0.23) *
                    arch * (1.0 - 0.30 * v)
                )

                z_rel = min(z_rel, h * 0.84)

                cross = sqrt(
                    max(0.001, 1.0 - (z_rel / h) ** 2)
                )

                surface_x = c + r * cross

                stand = (
                    (0.30 if small else 0.43) +
                    reach * (0.312 if small else 0.271) +
                    (0.26 if small else 0.47) * arch
                )

                stand *= 0.84 + 0.16 * sin(PI * v)

                stand += (
                    (0.056 if small else 0.083) *
                    sin(2.72 * i + number * 0.67) * q
                )

                surface_offset = (
                    -root_depth * (1.0 - emerge) +
                    emerge * stand +
                    flesh
                )

                x = surface_x + surface_offset
                z = zc + z_rel

                # Restrain the outermost silhouette to a slight rise
                # at the belly edge while retaining a real free membrane.
                maximum_extension = (
                    0.97 if small else 1.13
                )

                excess = x - (c + r)

                if excess > maximum_extension:
                    x = (
                        c + r + maximum_extension +
                        0.075 * math.tanh(
                            (excess - maximum_extension) / 0.32
                        )
                    )

                nx = h * cross
                nz = r * (z_rel / h)

                magnitude = max(
                    0.00001, sqrt(nx * nx + nz * nz)
                )

                nx /= magnitude
                nz /= magnitude

                x_out = x
                z_out = z

                x_in = x - thickness * max(0.65, nx)
                z_in = z - thickness * nz

                u = cross

            else:
                inset = min(
                    root_depth,
                    r * (0.13 if small else 0.105)
                )

                reach_x = (
                    reach -
                    inset * (1.0 - emerge) +
                    0.10 * arch * sin(PI * v)
                )

                x = c - r - reach_x

                z_rel = (
                    (0.36 if small else 0.63) +
                    reach * (0.32 if small else 0.25) +
                    (0.21 if small else 0.44) *
                    arch * (0.63 + 0.37 * sin(PI * v))
                )

                z_rel += (
                    0.053 * sin(2.4 * i + number * 0.73) * q +
                    0.031 * sin(5.3 * v + 0.61) * q * q
                )

                z = zc + z_rel

                # Bury the full leading foundation inside the dorsal rim.
                if q == 0.0:
                    z = zc + (0.30 if small else 0.50)

                x_out = x
                z_out = z + 0.5 * thickness

                x_in = x
                z_in = z - 0.5 * thickness

                u = -1.0

            rr = (
                v * ray_count +
                0.061 * sin(10.2 * v + number * 0.41) +
                0.019 * sin(23.7 * v),
                q,
                clamp(
                    0.81 * bell(v, 0.137) +
                    0.20 * bell(v - 1.0, 0.111)
                )
            )

            dd = (
                1.0 - smooth(
                    0.041,
                    0.52 if ventral else 0.43,
                    q
                ),
                0.81 * bell(q - 0.143, 0.174),
                v
            )

            aa = (s, u, 12.0)

            row_top.append(vertex(
                x_out, s, z_out, aa, dd, rr
            ))

            row_bottom.append(vertex(
                x_in, s, z_in, aa, dd, rr
            ))

        top.append(row_top)
        bottom.append(row_bottom)

    solid_grid(
        top, bottom,
        VENTRAL if ventral else DORSAL,
        1.30 if small else 1.47
    )


second_lengths = [
    10.9, 14.0, 16.1, 16.7, 15.5, 14.3,
    13.6, 12.7, 11.7, 10.5, 9.3, 7.4
]

second_slopes = [
    0.537, 0.532, 0.515, 0.482, 0.434, 0.378,
    0.320, 0.265, 0.213, 0.166, 0.117, 0.068
]

build_median_web(
    "second", 198.0, 23.2,
    second_lengths, second_slopes,
    11.2
)


anal_lengths = [
    12.7, 15.3, 17.2, 17.7, 15.5, 15.9, 13.4,
    12.8, 10.6, 10.7, 8.6, 7.0, 4.2
]

anal_slopes = [
    0.462, 0.458, 0.442, 0.421,
    0.396, 0.360, 0.318, 0.274,
    0.231, 0.194, 0.154, 0.116, 0.081
]

build_median_web(
    "anal", 205.4, 20.0,
    anal_lengths, anal_slopes,
    11.7
)


# Five independent dorsal and five independent ventral finlets.
positions = [234.2, 247.5, 260.8, 273.8, 286.2]
lengths = [11.4, 10.9, 10.4, 9.8, 9.1]
heights = [4.43, 4.10, 3.73, 3.37, 2.98]

for i, (s0, length, height) in enumerate(zip(
    positions, lengths, heights
)):
    jitter = random.uniform(-0.085, 0.085)

    dorsal_lengths = [
        length * 0.485,
        length * 0.735,
        length * 0.724,
        length * 0.608,
        length * 0.563,
        length * 0.426,
        length * 0.303
    ]

    dorsal_slope = (
        (height + jitter) /
        max(0.001, dorsal_lengths[1])
    )

    dorsal_slopes = [
        dorsal_slope * 1.025,
        dorsal_slope,
        dorsal_slope * 0.844,
        dorsal_slope * 0.652,
        dorsal_slope * 0.470,
        dorsal_slope * 0.287,
        dorsal_slope * 0.119
    ]

    build_median_web(
        "upper_finlet",
        s0, length * 0.63,
        dorsal_lengths, dorsal_slopes,
        4.65, i
    )

    lower_lengths = [
        length * 0.525,
        length * 0.748,
        length * 0.705,
        length * 0.606,
        length * 0.560,
        length * 0.425,
        length * 0.306
    ]

    lower_slope = (
        (height * 1.065 + jitter) /
        max(0.001, lower_lengths[1])
    )

    lower_slopes = [
        lower_slope * 1.033,
        lower_slope,
        lower_slope * 0.846,
        lower_slope * 0.692,
        lower_slope * 0.506,
        lower_slope * 0.320,
        lower_slope * 0.153
    ]

    build_median_web(
        "lower_finlet",
        s0 + 1.61, length * 0.63,
        lower_lengths, lower_slopes,
        4.55, i + 1
    )


# ---------------------------------------------------------------------------
# Final mesh assembly and validation
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)

assert triangle_count <= 14000, (
    "PackingMackerel exceeds triangle budget: %d" % triangle_count
)

assert len(faces) == len(face_mats)
assert len(faces) == len(face_weights)

assert len(verts) == len(anatomy)
assert len(verts) == len(details)
assert len(verts) == len(rays)

edge_use = {}

for f in faces:
    for i, a in enumerate(f):
        b = f[(i + 1) % len(f)]
        key = edge_key(a, b)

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
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )

    attribute.data.foreach_set(
        "vector",
        [value for triple in data for value in triple]
    )


# Relative texture-area priorities for the downstream texture-set builder.
bake_weight = mesh.attributes.new(
    name="BakeWeight",
    type='FLOAT',
    domain='FACE'
)

bake_weight.data.foreach_set("value", face_weights)

for edge in mesh.edges:
    a, b = edge.vertices
    key = edge_key(a, b)

    if key in sharp_edges:
        edge.use_edge_sharp = True

    if key in seam_edges:
        edge.use_seam = True

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 14000
assert abs((ymax - ymin) - 360.0) < 0.00001
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("PackingMackerel", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
