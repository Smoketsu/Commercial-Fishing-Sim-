import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731905)

V = Vector
PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt

X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))

# -------------------------------------------------------------------------
# LobsterTrap
# Heavily worked New England bent-oak lobster pot.
# Finished envelope 0.550 x 0.900 x 0.400 metres.
# Entrance faces -Y. Ground plane is Z=0.
# Blender 5.3, background-safe construction.
# -------------------------------------------------------------------------

materials = []


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.new(name)

    if m.node_tree is None:
        m.use_nodes = True

    m.diffuse_color = (*color, 1.0)
    tree = m.node_tree
    tree.nodes.clear()

    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (2000, 100)

    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (1700, 100)
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic

    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    materials.append(m)
    return len(materials) - 1, tree, shader


class Graph:
    def __init__(self, tree):
        self.tree = tree
        self.index = 0

    def node(self, kind):
        n = self.tree.nodes.new(kind)
        n.location = (
            -3000 + (self.index % 18) * 230,
            1850 - (self.index // 18) * 350
        )
        self.index += 1
        return n

    def connect(self, value, socket):
        # Blender requires sequence defaults for color and vector sockets.
        # Shader output sockets can be linked directly with type conversion.
        if isinstance(value, (float, int)):
            f = float(value)

            if socket.type == 'RGBA':
                socket.default_value = (f, f, f, 1.0)
            elif socket.type == 'VECTOR':
                socket.default_value = (f, f, f)
            elif socket.type == 'INT':
                socket.default_value = int(value)
            elif socket.type == 'BOOLEAN':
                socket.default_value = bool(value)
            else:
                socket.default_value = f

        elif isinstance(value, (tuple, list, Vector)):
            values = tuple(float(v) for v in value)

            if socket.type == 'RGBA':
                if len(values) == 3:
                    socket.default_value = (*values, 1.0)
                elif len(values) == 4:
                    socket.default_value = values
                else:
                    raise ValueError("Invalid RGBA socket default")

            elif socket.type == 'VECTOR':
                socket.default_value = values[:3]

            else:
                socket.default_value = values[0]

        else:
            self.tree.links.new(value, socket)

    def op(self, operation, a, b=0.0, clamp=False):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp

        self.connect(a, n.inputs[0])

        if len(n.inputs) > 1:
            self.connect(b, n.inputs[1])

        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def div(self, a, b):
        return self.op('DIVIDE', a, b)

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def clamp(self, value):
        return self.op('MULTIPLY', value, 1.0, True)

    def mask(self, value, low, high):
        return self.op(
            'MULTIPLY', self.sub(value, low),
            1.0 / (high - low), True
        )

    def mix(self, factor, a, b, operation='MIX'):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.blend_type = operation
        n.clamp_factor = True

        self.connect(factor, n.inputs[0])
        self.connect(a, n.inputs[6])
        self.connect(b, n.inputs[7])

        return n.outputs[2]

    def noise(self, coords, scale, detail=3.5,
              roughness=0.65, distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion

        self.connect(coords, n.inputs["Vector"])
        return n.outputs["Fac"]

    def white(self, coords):
        n = self.node("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = '3D'
        self.connect(coords, n.inputs["Vector"])
        return n.outputs["Value"]

    def ramp(self, source, entries):
        n = self.node("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = 'EASE'

        cr.elements[0].position = entries[0][0]
        cr.elements[0].color = (*entries[0][1], 1.0)

        cr.elements[1].position = entries[-1][0]
        cr.elements[1].color = (*entries[-1][1], 1.0)

        for position, color in entries[1:-1]:
            element = cr.elements.new(position)
            element.color = (*color, 1.0)

        self.connect(source, n.inputs["Fac"])
        return n.outputs["Color"]

    def vector(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.connect(value, n.inputs[i])

        return n.outputs[0]

    def separate(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.connect(vector, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute")
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs["Vector"]

    def object_coords(self):
        return self.node("ShaderNodeTexCoord").outputs["Object"]

    def scale(self, coords, scales):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        n.inputs[1].default_value = scales
        self.connect(coords, n.inputs[0])
        return n.outputs[0]

    def bump(self, shader, height, strength, distance):
        n = self.node("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance

        self.connect(height, n.inputs["Height"])
        self.connect(n.outputs["Normal"], shader.inputs["Normal"])


# -------------------------------------------------------------------------
# Weathered timber
# Each board carries local grain coordinates and seasoning attributes.
# -------------------------------------------------------------------------

def wood_material(name, mode, tone=1.0, warmth=1.0):
    idx, tree, shader = material(
        name, (0.218 * tone, 0.208 * tone, 0.186 * tone), 0.48
    )

    g = Graph(tree)
    coords = g.object_coords()
    _, _, height = g.separate(coords)

    local = g.attribute("BoardXYZ")
    stock = g.attribute("OakWeather")

    across, along, thickness = g.separate(local)
    half_width, board_tone, seed = g.separate(stock)

    if mode == 'BOW':
        grain_coords = g.scale(coords, (25.0, 131.0, 25.0))
    else:
        warp_coords = g.vector(
            g.mul(across, 16.0),
            g.mul(along, 4.3),
            seed
        )

        warp = g.noise(warp_coords, 1.0, 3.3, 0.64, 0.27)
        warp = g.mul(g.sub(warp, 0.5), 0.0038)

        grain_coords = g.vector(
            g.mul(g.add(across, warp), 107.0),
            g.mul(along, 3.1),
            g.add(g.mul(thickness, 103.0), seed)
        )

    grain = g.noise(grain_coords, 1.0, 4.1, 0.64, 0.24)
    pores = g.noise(grain_coords, 4.4, 3.0, 0.65, 0.12)
    broad = g.noise(coords, 7.8, 4.3, 0.68, 0.27)
    salt = g.noise(coords, 94.0, 3.2, 0.67, 0.22)

    def tint(rgb):
        return (
            rgb[0] * tone * warmth,
            rgb[1] * tone,
            rgb[2] * tone / warmth
        )

    timber = g.ramp(grain, [
        (0.17, tint((0.035, 0.027, 0.017))),
        (0.29, tint((0.073, 0.061, 0.043))),
        (0.395, tint((0.139, 0.126, 0.101))),
        (0.485, tint((0.219, 0.208, 0.183))),
        (0.570, tint((0.291, 0.286, 0.264))),
        (0.675, tint((0.372, 0.373, 0.352))),
        (0.805, tint((0.464, 0.461, 0.428))),
    ])

    bleaching = g.ramp(broad, [
        (0.20, (0.37, 0.32, 0.25)),
        (0.37, (0.56, 0.53, 0.46)),
        (0.54, (0.82, 0.82, 0.78)),
        (0.75, (1.0, 1.0, 0.98)),
    ])

    timber = g.mix(0.52, timber, bleaching, 'MULTIPLY')
    timber = g.mix(1.0, timber, board_tone, 'MULTIPLY')

    fiber_color = g.ramp(pores, [
        (0.20, (0.190, 0.146, 0.092)),
        (0.32, (0.394, 0.327, 0.241)),
        (0.42, (0.710, 0.674, 0.593)),
        (0.52, (0.956, 0.947, 0.913)),
        (0.69, (1.0, 1.0, 1.0)),
    ])

    timber = g.mix(0.38, timber, fiber_color, 'MULTIPLY')

    checks = g.mask(grain, 0.34, 0.235)
    checks = g.mul(checks, g.mask(broad, 0.37, 0.62))

    timber = g.mix(
        g.mul(checks, 0.66), timber, (0.040, 0.029, 0.016)
    )

    # Intermittently bleached, polished edges.
    if mode != 'BOW':
        edge_dist = g.sub(half_width, g.absolute(across))
        edge = g.mask(edge_dist, 0.0032, 0.0002)
        edge = g.mul(edge, g.mask(salt, 0.31, 0.69))

        timber = g.mix(
            g.mul(edge, 0.31), timber, (0.425, 0.402, 0.344)
        )

    salt_mask = g.mul(
        g.mask(salt, 0.595, 0.77),
        g.mask(broad, 0.36, 0.70)
    )

    timber = g.mix(
        g.mul(salt_mask, 0.39), timber, (0.526, 0.532, 0.492)
    )

    # Patchy tidal growth and darkened wet oak.
    tide = g.noise(coords, 7.1, 4.6, 0.70, 0.43)
    growth = g.noise(coords, 38.0, 4.2, 0.71, 0.28)
    fine_growth = g.noise(coords, 143.0, 3.2, 0.67, 0.19)

    tide_height = g.add(
        0.100,
        g.add(
            g.mul(g.sub(tide, 0.5), 0.285),
            g.mul(g.sub(growth, 0.5), 0.097)
        )
    )

    submerged = g.clamp(
        g.mul(g.sub(tide_height, height), 19.0)
    )
    wet_zone = g.clamp(
        g.mul(g.sub(g.add(tide_height, 0.047), height), 10.6)
    )

    patches = g.add(
        g.mul(growth, 0.70), g.mul(fine_growth, 0.30)
    )

    growth_mask = g.mul(
        submerged,
        g.add(0.20, g.mul(g.mask(patches, 0.27, 0.68), 0.72))
    )

    algae = g.ramp(patches, [
        (0.15, (0.011, 0.018, 0.008)),
        (0.31, (0.024, 0.037, 0.015)),
        (0.43, (0.044, 0.061, 0.021)),
        (0.55, (0.064, 0.088, 0.030)),
        (0.68, (0.100, 0.119, 0.044)),
        (0.82, (0.153, 0.154, 0.064)),
    ])

    timber = g.mix(
        g.mul(wet_zone, 0.52), timber,
        (0.47, 0.51, 0.44), 'MULTIPLY'
    )

    timber = g.mix(growth_mask, timber, algae)

    # Individual fastener stains with varying lengths and density.
    if mode in ('FIXED', 'DOOR', 'REAR', 'REAR_DOUBLE', 'FRONT'):
        if mode == 'FIXED':
            ay = g.absolute(along)
            outer = g.op('GREATER_THAN', ay, 0.354)
            column = g.add(0.279, g.mul(outer, 0.150))
            lateral = g.sub(ay, column)
            down = across

            identifier = g.add(
                g.mul(outer, 2.0),
                g.op('GREATER_THAN', along, 0.0)
            )

        elif mode == 'DOOR':
            lateral = g.sub(g.absolute(along), 0.198)
            down = across
            identifier = g.op('GREATER_THAN', along, 0.0)

        elif mode in ('REAR', 'REAR_DOUBLE'):
            lateral = across

            if mode == 'REAR_DOUBLE':
                upper = g.op('GREATER_THAN', along, 0.187)
                down = g.sub(
                    g.add(0.103, g.mul(upper, 0.164)), along
                )
                identifier = upper
            else:
                down = g.sub(0.103, along)
                identifier = 0.0

        else:
            period = g.div(along, 0.0544)
            lateral = g.mul(
                g.sub(g.op('FRACT', period), 0.5), 0.0544
            )
            down = across
            identifier = g.op('FLOOR', period)

        # Quantization keeps white-noise identifiers constant across
        # interpolated vertices belonging to an individual board.
        stable_seed = g.op('FLOOR', g.add(g.mul(seed, 16.0), 0.5))

        nail_seed = g.vector(stable_seed, identifier, 7.71)
        nail_age = g.white(nail_seed)
        nail_random = g.white(
            g.vector(stable_seed, identifier, 19.31)
        )

        oxide_grit = g.noise(coords, 231.0, 3.1, 0.69, 0.38)
        runoff = g.noise(coords, 51.0, 3.8, 0.65, 0.49)

        positive = g.op('MAXIMUM', down, 0.0)
        above = g.op('MAXIMUM', g.mul(down, -1.0), 0.0)

        curve = g.mul(
            g.sub(runoff, 0.5),
            g.add(0.0014, g.mul(positive, 0.18))
        )

        width = g.add(0.0012, g.mul(nail_random, 0.0035))

        length = g.add(
            0.0034,
            g.mul(g.mul(nail_age, nail_age), 0.033)
        )

        run_progress = g.clamp(g.div(positive, length))

        width = g.mul(
            width, g.sub(1.0, g.mul(run_progress, 0.67))
        )

        lateral_warped = g.absolute(g.add(lateral, curve))
        run_dist = g.add(lateral_warped, g.mul(above, 1.7))

        streak = g.clamp(
            g.mul(g.sub(width, run_dist), 570.0)
        )

        fade = g.clamp(g.mul(g.sub(length, positive), 115.0))

        streak = g.mul(streak, fade)
        streak = g.mul(
            streak, g.add(0.22, g.mul(nail_age, 0.73))
        )

        halo_y = g.mul(down, 0.86)

        halo_dist = g.op(
            'SQRT',
            g.add(g.mul(lateral, lateral), g.mul(halo_y, halo_y))
        )

        halo_width = g.add(0.0063, g.mul(nail_random, 0.0054))

        halo = g.clamp(
            g.mul(g.sub(halo_width, halo_dist), 113.0)
        )

        halo = g.mul(
            halo, g.add(0.31, g.mul(nail_age, 0.54))
        )

        rust_mask = g.op('MAXIMUM', halo, streak)

        rust_mask = g.mul(
            rust_mask, g.add(0.57, g.mul(oxide_grit, 0.68))
        )

        exposed = g.mask(thickness, -0.002, 0.004)
        rust_mask = g.clamp(g.mul(rust_mask, exposed))

        oxide = g.ramp(oxide_grit, [
            (0.19, (0.022, 0.012, 0.006)),
            (0.33, (0.051, 0.022, 0.009)),
            (0.47, (0.102, 0.039, 0.012)),
            (0.61, (0.165, 0.066, 0.018)),
            (0.76, (0.239, 0.112, 0.038)),
            (0.87, (0.289, 0.151, 0.063)),
        ])

        timber = g.mix(rust_mask, timber, oxide)

        embedded = g.mask(halo_dist, 0.0064, 0.0036)
        embedded = g.mul(embedded, exposed)

        timber = g.mix(
            g.mul(embedded, 0.64),
            timber, (0.028, 0.017, 0.010)
        )

    g.connect(timber, shader.inputs["Base Color"])

    rough = g.add(0.366, g.mul(broad, 0.224))
    rough = g.sub(rough, g.mul(wet_zone, 0.128))
    rough = g.add(rough, g.mul(salt_mask, 0.086))

    g.connect(g.clamp(rough), shader.inputs["Roughness"])

    relief = g.mix(0.39, grain, pores)
    relief = g.mix(0.12, relief, fine_growth)
    relief = g.mix(
        g.mul(checks, 0.61),
        relief, (0.045, 0.045, 0.045)
    )

    g.bump(shader, relief, 0.38, 0.00108)

    return idx


def textured_material(name, colors, roughness, metallic,
                      scale, fine_scale, strength, distance,
                      metal_ramp=None, rough_ramp=None):
    idx, tree, shader = material(
        name, colors[len(colors) // 2][1], roughness, metallic
    )

    g = Graph(tree)
    coords = g.object_coords()

    broad = g.noise(coords, scale, 4.0, 0.68, 0.27)
    fine = g.noise(coords, fine_scale, 3.0, 0.67, 0.14)

    color = g.ramp(broad, colors)

    micro = g.ramp(fine, [
        (0.21, (0.43, 0.39, 0.32)),
        (0.48, (0.80, 0.76, 0.69)),
        (0.79, (1.0, 0.99, 0.96)),
    ])

    color = g.mix(0.35, color, micro, 'MULTIPLY')
    g.connect(color, shader.inputs["Base Color"])

    if metal_ramp:
        g.connect(
            g.ramp(broad, metal_ramp), shader.inputs["Metallic"]
        )

    if rough_ramp:
        g.connect(
            g.ramp(broad, rough_ramp), shader.inputs["Roughness"]
        )

    g.bump(shader, fine, strength, distance)
    return idx


def fiber_material(name, dark, middle, light, roughness, frequency):
    return textured_material(
        name,
        [(0.19, dark), (0.49, middle), (0.81, light)],
        roughness, 0.0, 32.0, frequency, 0.42, 0.00048
    )


wood_fixed = wood_material(
    "Oak | salt-grey shell and uneven iron runoff",
    'FIXED', 0.98, 1.015
)
wood_door = wood_material(
    "Oak | handled hatch boards",
    'DOOR', 0.99, 1.04
)
wood_plain = wood_material(
    "Oak | worn unfastened timber",
    'PLAIN', 0.97, 1.025
)
wood_floor = wood_material(
    "Oak | abraded wet sole",
    'PLAIN', 0.81, 1.035
)
wood_cross = wood_material(
    "Oak | transverse bearers",
    'PLAIN', 0.83, 1.035
)
wood_front = wood_material(
    "Oak | stained entrance bearer",
    'FRONT', 0.86, 1.035
)
wood_end = wood_material(
    "Oak | fitted rear boarding",
    'REAR', 0.96, 1.015
)
wood_end_double = wood_material(
    "Oak | double-fastened rear boarding",
    'REAR_DOUBLE', 0.96, 1.015
)
wood_bow = wood_material(
    "Oak | steam-bent dark ribs",
    'BOW', 0.76, 1.045
)
wood_button = wood_material(
    "Oak | hand-polished turn button",
    'PLAIN', 1.03, 1.13
)

wood_split = textured_material(
    "Oak | torn end grain and splinter fibres",
    [
        (0.19, (0.058, 0.035, 0.015)),
        (0.35, (0.113, 0.075, 0.036)),
        (0.50, (0.184, 0.132, 0.073)),
        (0.67, (0.279, 0.211, 0.126)),
        (0.83, (0.367, 0.294, 0.185)),
    ],
    0.59, 0.0, 85.0, 490.0, 0.43, 0.00075
)

wood_check = textured_material(
    "Oak | moisture-blackened crack interior",
    [
        (0.17, (0.012, 0.009, 0.005)),
        (0.48, (0.035, 0.024, 0.012)),
        (0.80, (0.092, 0.064, 0.031)),
    ],
    0.57, 0.0, 108.0, 470.0, 0.39, 0.00064
)

net_mat = fiber_material(
    "Flax | old tar-dark entrance mesh",
    (0.040, 0.033, 0.018),
    (0.125, 0.106, 0.060),
    (0.224, 0.193, 0.113),
    0.68, 570.0
)
knot_mat = fiber_material(
    "Flax | exposed hand-tied knots",
    (0.068, 0.052, 0.027),
    (0.178, 0.145, 0.080),
    (0.292, 0.249, 0.148),
    0.67, 590.0
)
fray_mat = fiber_material(
    "Flax | loose salt-bleached yarn ends",
    (0.140, 0.104, 0.052),
    (0.316, 0.259, 0.149),
    (0.487, 0.411, 0.256),
    0.77, 735.0
)
rope_mat = fiber_material(
    "Manila | wet lifting rope",
    (0.058, 0.039, 0.017),
    (0.165, 0.120, 0.054),
    (0.302, 0.236, 0.126),
    0.64, 375.0
)
rope_light = fiber_material(
    "Manila | scuffed outer yarns",
    (0.099, 0.068, 0.028),
    (0.249, 0.188, 0.091),
    (0.395, 0.316, 0.180),
    0.65, 410.0
)
weed_dark = fiber_material(
    "Wrack | dried olive-black weed",
    (0.013, 0.011, 0.003),
    (0.049, 0.039, 0.009),
    (0.098, 0.085, 0.021),
    0.75, 245.0
)
weed_light = fiber_material(
    "Wrack | leathery umber blade tips",
    (0.044, 0.026, 0.005),
    (0.124, 0.084, 0.017),
    (0.221, 0.166, 0.045),
    0.74, 325.0
)

bronze = textured_material(
    "Bronze | worn castings with tarnish and verdigris",
    [
        (0.15, (0.017, 0.030, 0.024)),
        (0.27, (0.030, 0.064, 0.049)),
        (0.35, (0.049, 0.080, 0.060)),
        (0.41, (0.063, 0.047, 0.022)),
        (0.51, (0.134, 0.073, 0.025)),
        (0.64, (0.218, 0.127, 0.047)),
        (0.78, (0.297, 0.187, 0.077)),
        (0.89, (0.345, 0.222, 0.094)),
    ],
    0.61, 0.46, 56.0, 475.0, 0.36, 0.00035,
    metal_ramp=[
        (0.28, (0.05, 0.05, 0.05)),
        (0.47, (0.38, 0.38, 0.38)),
        (0.73, (0.69, 0.69, 0.69)),
    ],
    rough_ramp=[
        (0.25, (0.78, 0.78, 0.78)),
        (0.48, (0.64, 0.64, 0.64)),
        (0.78, (0.49, 0.49, 0.49)),
    ]
)

iron = textured_material(
    "Iron | corroded black rosehead nails",
    [
        (0.15, (0.012, 0.013, 0.012)),
        (0.30, (0.022, 0.017, 0.013)),
        (0.43, (0.045, 0.024, 0.013)),
        (0.55, (0.092, 0.035, 0.011)),
        (0.68, (0.167, 0.061, 0.015)),
        (0.82, (0.240, 0.107, 0.031)),
    ],
    0.72, 0.18, 188.0, 765.0, 0.51, 0.00054,
    metal_ramp=[
        (0.22, (0.59, 0.59, 0.59)),
        (0.43, (0.19, 0.19, 0.19)),
        (0.67, (0.035, 0.035, 0.035)),
    ]
)

barnacle_mat = textured_material(
    "Barnacle | eroded oyster-grey calcite",
    [
        (0.17, (0.112, 0.118, 0.074)),
        (0.34, (0.233, 0.231, 0.164)),
        (0.49, (0.392, 0.370, 0.292)),
        (0.65, (0.520, 0.495, 0.405)),
        (0.82, (0.635, 0.614, 0.526)),
    ],
    0.69, 0.0, 188.0, 780.0, 0.43, 0.00044
)

barnacle_inner, _, _ = material(
    "Barnacle | recessed aperture",
    (0.033, 0.030, 0.019), 0.78
)

# -------------------------------------------------------------------------
# Indexed closed-solid geometry
# -------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_smooth = []
board_coords = []
weather_data = []
tri_total = 0
stock_number = 0


def vert(p):
    vertices.append(tuple(p))
    board_coords.append((0.0, 0.0, 0.0))
    weather_data.append((0.022, 1.0, 1.0))
    return len(vertices) - 1


def face(ids, mat, smooth=False):
    global tri_total
    faces.append(tuple(ids))
    face_materials.append(mat)
    face_smooth.append(smooth)
    tri_total += len(ids) - 2


def timber_coordinates(first, center, across, along, normal,
                       width, tone):
    global stock_number
    stock_number += 1

    c = V(center)
    u = V(across).normalized()
    v = V(along).normalized()
    n = V(normal).normalized()

    seed = float(stock_number) * 1.71875 + 0.3125

    for i in range(first, len(vertices)):
        q = V(vertices[i]) - c
        board_coords[i] = (q.dot(u), q.dot(v), q.dot(n))
        weather_data[i] = (width * 0.5, tone, seed)


def loft(rings, mat, closed=False, smooth=False, strips=None):
    ids = [[vert(p) for p in ring] for ring in rings]
    n = len(ids[0])
    count = len(ids) if closed else len(ids) - 1

    for i in range(count):
        a = ids[i]
        b = ids[(i + 1) % len(ids)]

        for j in range(n):
            k = (j + 1) % n
            m = mat if strips is None else strips[j % len(strips)]
            face((a[j], a[k], b[k], b[j]), m, smooth)

    if not closed:
        face(tuple(reversed(ids[0])), mat)
        face(tuple(ids[-1]), mat)

    return ids


def rect_ring(center, u, v, width, depth, bevel=0.0):
    a = width * 0.5
    b = depth * 0.5
    d = min(bevel, a * 0.72, b * 0.72)

    if d > 0:
        corners = [
            (-a + d, -b), (a - d, -b),
            (a, -b + d), (a, b - d),
            (a - d, b), (-a + d, b),
            (-a, b - d), (-a, -b + d)
        ]
    else:
        corners = [
            (-a, -b), (a, -b), (a, b), (-a, b)
        ]

    return [center + u * x + v * y for x, y in corners]


def beam(a, b, cross, width, depth, mat, bevel=0.0):
    a = V(a)
    b = V(b)
    d = (b - a).normalized()
    u = V(cross)
    u = (u - d * u.dot(d)).normalized()
    v = d.cross(u).normalized()

    loft([
        rect_ring(a, u, v, width, depth, bevel),
        rect_ring(b, u, v, width, depth, bevel)
    ], mat)


def box(center, u, v, width, depth, length, mat, bevel=0.0):
    center = V(center)
    u = V(u).normalized()
    v = V(v).normalized()
    d = u.cross(v).normalized()

    loft([
        rect_ring(
            center - d * length * 0.5,
            u, v, width, depth, bevel
        ),
        rect_ring(
            center + d * length * 0.5,
            u, v, width, depth, bevel
        )
    ], mat)


def tube(points, radius, sides, mat, closed=False, smooth=True,
         twist=0.0, strips=None):
    points = [V(p) for p in points]
    count = len(points)
    tangents = []

    for i in range(count):
        if closed:
            d = points[(i + 1) % count] - points[(i - 1) % count]
        elif i == 0:
            d = points[1] - points[0]
        elif i == count - 1:
            d = points[-1] - points[-2]
        else:
            d = points[i + 1] - points[i - 1]

        tangents.append(d.normalized())

    previous = tangents[0]
    reference = Z if abs(previous.z) < 0.86 else X
    normal = previous.cross(reference).normalized()
    frames = []

    for tangent in tangents:
        if previous.dot(tangent) < 0.999999:
            normal = previous.rotation_difference(tangent) @ normal

        normal = (
            normal - tangent * normal.dot(tangent)
        ).normalized()

        frames.append(normal.copy())
        previous = tangent

    correction = 0.0

    if closed:
        last = tangents[-1].rotation_difference(
            tangents[0]
        ) @ frames[-1]

        correction = math.atan2(
            tangents[0].dot(last.cross(frames[0])),
            last.dot(frames[0])
        )

    rings = []

    for i, (p, tangent, normal) in enumerate(
            zip(points, tangents, frames)):
        bitangent = tangent.cross(normal).normalized()

        r = (
            radius[i]
            if isinstance(radius, (tuple, list))
            else radius
        )

        phase = twist * i + correction * i / count

        rings.append([
            p + r * (
                normal * cos(TAU * j / sides + phase)
                + bitangent * sin(TAU * j / sides + phase)
            )
            for j in range(sides)
        ])

    loft(rings, mat, closed, smooth, strips)


def cylinder(a, b, radius, sides, mat, smooth=True):
    tube([a, b], radius, sides, mat, smooth=smooth)


def tetrahedron(a, b, c, d, mat):
    q = [vert(p) for p in (a, b, c, d)]

    face((q[0], q[2], q[1]), mat)
    face((q[0], q[1], q[3]), mat)
    face((q[1], q[2], q[3]), mat)
    face((q[2], q[0], q[3]), mat)


def knot(center, size, mat, axis=Y):
    center = V(center)
    a = V(axis).normalized()
    reference = X if abs(a.x) < 0.87 else Z
    u = a.cross(reference).normalized()
    v = a.cross(u).normalized()

    ids = [
        vert(center + a * size * 1.28),
        vert(center - a * size * 1.28),
        vert(center + u * size),
        vert(center + v * size * 0.95),
        vert(center - u * size),
        vert(center - v * size * 0.95)
    ]

    for j in range(4):
        p = ids[2 + j]
        q = ids[2 + (j + 1) % 4]

        face((ids[0], p, q), mat, True)
        face((ids[1], q, p), mat, True)


def nail(center, normal, radius, mat=iron, sides=5):
    c = V(center)
    n = V(normal).normalized()

    reference = Y if abs(n.y) < 0.9 else X
    u = n.cross(reference).normalized()
    v = n.cross(u).normalized()

    phase = random.uniform(0.0, TAU)
    rim = []

    for i in range(sides):
        a = phase + TAU * i / sides
        r = radius * random.uniform(0.86, 1.12)

        rim.append(vert(
            c + (u * cos(a) + v * sin(a)) * r
            - n * random.uniform(0.00008, 0.00023)
        ))

    crown = vert(
        c + n * random.uniform(0.00125, 0.00200)
        + u * random.uniform(-0.00045, 0.00045)
    )

    for i in range(sides):
        face((rim[i], rim[(i + 1) % sides], crown), mat)

    face(tuple(reversed(rim)), mat)


def bezier(a, b, c, d, t):
    s = 1.0 - t

    return (
        a * s**3
        + b * (3.0 * s * s * t)
        + c * (3.0 * s * t * t)
        + d * t**3
    )


def rope_loop(center, u, v, radius_u, radius_v,
              cord_radius, segments, sides, mat):
    path = [
        center
        + u * (radius_u * cos(TAU * j / segments))
        + v * (radius_v * sin(TAU * j / segments))
        for j in range(segments)
    ]

    tube(path, cord_radius, sides, mat, closed=True)


# -------------------------------------------------------------------------
# Slats with individually fractured end profiles
# -------------------------------------------------------------------------

def plank(center, across, outward, y0, y1, width, thickness,
          mat, tone, down, damage=0, split_length=0.075,
          tooth_side=1):
    c = V(center)
    u = V(across).normalized()
    n = V(outward).normalized()

    half = width * 0.5
    h = thickness * 0.5
    bevel = random.uniform(0.00115, 0.00195)

    samples = [
        [-half, 0.0, h - bevel],
        [-half + bevel, 0.0, h],
        [half - bevel, 0.0, h],
        [half, 0.0, h - bevel]
    ]

    if damage:
        profile = [
            (0.085, 0.000),
            (0.205, 0.105),
            (0.340, 1.000),
            (0.455, 0.410),
            (0.565, 0.055),
            (0.755, 0.365)
        ]

        for fraction, cut in profile:
            samples.append([
                tooth_side * half * fraction,
                split_length * cut * random.uniform(0.90, 1.07),
                h
            ])

        for sample in samples[:4]:
            if sample[0] * tooth_side > 0.0:
                sample[1] = (
                    split_length * random.uniform(0.105, 0.215)
                )

    samples.sort(key=lambda entry: entry[0])

    start = len(vertices)
    rings = []

    for x, cut, hh in samples:
        a = y0 + (cut if damage == -1 else 0.0)
        b = y1 - (cut if damage == 1 else 0.0)
        p = c + u * x

        rings.append([
            p + Y * a - n * hh,
            p + Y * b - n * hh,
            p + Y * b + n * hh,
            p + Y * a + n * hh
        ])

    ids = [[vert(p) for p in ring] for ring in rings]

    for i in range(len(ids) - 1):
        a = ids[i]
        b = ids[i + 1]

        for j in range(4):
            k = (j + 1) % 4
            finish = mat

            damaged_end = (
                (j == 3 and damage == -1)
                or (j == 1 and damage == 1)
            )

            if damaged_end:
                deepest = max(
                    samples[i][1], samples[i + 1][1]
                )

                if deepest > split_length * 0.53:
                    finish = wood_check
                elif deepest > 0.002:
                    finish = wood_split

            face((a[j], a[k], b[k], b[j]), finish)

    face(tuple(reversed(ids[0])), mat)
    face(tuple(ids[-1]), mat)

    timber_coordinates(start, c, down, Y, n, width, tone)

    if damage:
        end = y0 if damage == -1 else y1
        inward = -damage

        root = (
            c + Y * (end + inward * split_length * 0.83)
            + u * (tooth_side * half * 0.29)
            + n * (h - 0.0011)
        )

        tip = (
            c + Y * (end + inward * split_length * 0.095)
            + u * (tooth_side * half * 0.415)
            + n * (h + random.uniform(0.0030, 0.0064))
        )

        tetrahedron(
            root - u * 0.0019,
            root + u * 0.0022,
            root + n * 0.0027 + Y * inward * 0.0015,
            tip, wood_split
        )


def cracked_plank(center, across, outward, y0, y1,
                  width, thickness, mat, tone, down):
    c = V(center)
    u = V(across).normalized()
    n = V(outward).normalized()

    w = width * 0.5
    h = thickness * 0.5
    b = 0.00165
    start = len(vertices)

    stations = [
        (y0, -0.0040, 0.0000),
        (-0.255, -0.0040, 0.0000),
        (-0.210, -0.0028, 0.0011),
        (-0.158, -0.0061, 0.0023),
        (-0.092, -0.0041, 0.0034),
        (-0.022, -0.0074, 0.0021),
        (0.058, -0.0056, 0.0013),
        (0.150, -0.0082, 0.0000),
        (y1, -0.0082, 0.0000)
    ]

    sections = []

    for y, seam, gap in stations:
        def p(x, z):
            return vert(c + Y * y + u * x + n * z)

        lb = p(-w + b, -h)
        lo = p(-w, -h + b)
        lu = p(-w, h - b)
        lt = p(-w + b, h)

        rb = p(w - b, -h)
        ro = p(w, -h + b)
        ru = p(w, h - b)
        rt = p(w - b, h)

        mlb = p(seam - gap * 0.62, -h)
        mlt = p(seam - gap, h)

        if gap > 0:
            mrb = p(seam + gap * 0.62, -h)
            mrt = p(seam + gap, h)
        else:
            mrb = mlb
            mrt = mlt

        sections.append({
            "left": [lb, lo, lu, lt, mlt, mlb],
            "right": [mrb, mrt, rt, ru, ro, rb],
            "gap": gap
        })

    for i in range(len(sections) - 1):
        a = sections[i]
        bsection = sections[i + 1]

        for side in ("left", "right"):
            r0 = a[side]
            r1 = bsection[side]

            for j in range(6):
                k = (j + 1) % 6

                inner = (
                    (side == "left" and j == 4)
                    or (side == "right" and j == 0)
                )

                if (
                    inner
                    and a["gap"] == 0
                    and bsection["gap"] == 0
                ):
                    continue

                face(
                    (r0[j], r0[k], r1[k], r1[j]),
                    wood_check if inner else mat
                )

    for side in ("left", "right"):
        face(tuple(reversed(sections[0][side])), mat)
        face(tuple(sections[-1][side]), mat)

    timber_coordinates(start, c, down, Y, n, width, tone)


# -------------------------------------------------------------------------
# Structural dimensions
# -------------------------------------------------------------------------

FRONT = -0.450
REAR = 0.450
SPRING = 0.125

LATH_R = 0.265
ARC_COUNT = 16
DA = PI / ARC_COUNT

BOW_R = 0.244
BOW_D = 0.025
BOW_W = 0.029

BOW_Y = [-0.429, -0.279, 0.279, 0.429]

DOOR_LOW = 1
DOOR_HIGH = 7
DOOR_START = -0.254
DOOR_END = 0.254

fasteners = []


def radial(a):
    return V((cos(a), 0, sin(a)))


def tangent(a):
    return V((-sin(a), 0, cos(a)))


def arch(a, y, r):
    return V((r * cos(a), y, SPRING + r * sin(a)))


def curved_beam(y, r, depth, width, a0, a1, steps, mat):
    rings = []

    for j in range(steps + 1):
        a = a0 + (a1 - a0) * j / steps

        rings.append(rect_ring(
            arch(a, y, r), radial(a), Y, depth, width
        ))

    loft(rings, mat)


# -------------------------------------------------------------------------
# Sole boards, transverse bearers and bent-oak bows
# -------------------------------------------------------------------------

BASE_COUNT = 10
BASE_PITCH = 0.0544
floor_data = []

for i in range(BASE_COUNT):
    x = (i - (BASE_COUNT - 1) * 0.5) * BASE_PITCH

    width = random.uniform(0.0464, 0.0515)
    thickness = random.uniform(0.0203, 0.0229)
    tone = random.uniform(0.67, 1.18)

    y0 = FRONT + random.uniform(0.0, 0.0046)
    y1 = REAR - random.uniform(0.0, 0.0046)

    if i in (1, 8):
        y0 = FRONT
        y1 = REAR

    plank(
        V((x, 0, thickness * 0.5)),
        X, Z, y0, y1, width, thickness,
        wood_floor, tone, X,
        damage=-1 if i == 3 else 0,
        split_length=0.086, tooth_side=-1
    )

    floor_data.append((x, thickness))

for y in BOW_Y:
    start = len(vertices)

    beam(
        (-0.256, y, 0.0325), (0.256, y, 0.0325),
        Y, 0.033, 0.023,
        wood_front if y == BOW_Y[0] else wood_cross,
        0.0014
    )

    timber_coordinates(
        start, V((0, y, 0.034)), -Z, X, -Y,
        0.023, random.uniform(0.76, 1.05)
    )

    rings = [
        rect_ring(
            V((BOW_R, y, 0.039)), X, Y, BOW_D, BOW_W
        )
    ]

    for i in range(ARC_COUNT + 1):
        a = i * DA

        rings.append(rect_ring(
            arch(a, y, BOW_R), radial(a), Y, BOW_D, BOW_W
        ))

    rings.append(
        rect_ring(
            V((-BOW_R, y, 0.039)), -X, Y, BOW_D, BOW_W
        )
    )

    start = len(vertices)
    loft(rings, wood_bow)

    timber_coordinates(
        start, V((0, y, SPRING)), Y, Z, X,
        BOW_W, random.uniform(0.75, 1.10)
    )

# Lower side rails.
rail_data = {}

for side in (-1, 1):
    for row, nominal_z in enumerate((0.0465, 0.0990)):
        z = nominal_z + random.uniform(-0.0013, 0.0013)
        width = random.uniform(0.0400, 0.0461)
        depth = random.uniform(0.0150, 0.0195)
        radius = 0.2562 + depth * 0.5
        tone = random.uniform(0.64, 1.17)

        rail_data[(side, row)] = (z, width, radius, depth)

        plank(
            V((side * radius, 0, z)), Z, X * side,
            FRONT + random.uniform(0.0002, 0.0035),
            REAR - random.uniform(0.0002, 0.0042),
            width, depth, wood_fixed, tone, -Z,
            damage=-1 if side == 1 and row == 1 else 0,
            split_length=0.112, tooth_side=1
        )

        for y in BOW_Y:
            fasteners.append((
                V((side * (radius + depth * 0.5), y, z)),
                X * side, 0.0047
            ))

# -------------------------------------------------------------------------
# Individually seasoned shell laths and fitted hatch
# -------------------------------------------------------------------------

lath_data = []

damage_map = {
    (0, 0): (-1, 0.093, 1),
    (3, 1): (1, 0.067, -1),
    (5, 0): (-1, 0.085, 1),
    (8, 0): (1, 0.103, -1),
    (12, 0): (-1, 0.124, 1),
    (14, 0): (1, 0.089, -1),
}

seasoning = [
    0.76, 1.07, 0.86, 1.18,
    0.73, 1.02, 0.90, 1.15,
    0.82, 1.23, 0.93, 0.69,
    1.09, 0.85, 1.06, 0.78
]

widths = [
    0.0420, 0.0460, 0.0396, 0.0443,
    0.0464, 0.0412, 0.0447, 0.0462,
    0.0405, 0.0459, 0.0428, 0.0463,
    0.0398, 0.0455, 0.0423, 0.0460
]

for i in range(ARC_COUNT):
    a = (i + 0.5) * DA

    width = widths[i] + random.uniform(-0.00045, 0.00045)
    depth = random.uniform(0.0149, 0.0195)

    radius = (
        0.25625 + depth * 0.5
        + random.uniform(-0.0004, 0.0004)
    )

    tone = seasoning[i] * random.uniform(0.965, 1.035)

    n = radial(a)
    across = tangent(a)
    down = -across if cos(a) > 0 else across
    center = arch(a, 0.0, radius)

    front_end = FRONT + random.uniform(0.0002, 0.0061)
    rear_end = REAR - random.uniform(0.0002, 0.0061)

    if DOOR_LOW <= i < DOOR_HIGH:
        sections = [
            (
                front_end,
                DOOR_START - random.uniform(0.0042, 0.0068)
            ),
            (
                DOOR_START + random.uniform(0.0, 0.0020),
                DOOR_END - random.uniform(0.0, 0.0020)
            ),
            (
                DOOR_END + random.uniform(0.0042, 0.0068),
                rear_end
            )
        ]
    else:
        sections = [(front_end, rear_end)]

    for section_index, (y0, y1) in enumerate(sections):
        is_door = (
            DOOR_LOW <= i < DOOR_HIGH
            and section_index == 1
        )

        if is_door:
            mat = wood_door if i < DOOR_HIGH - 1 else wood_plain
        else:
            mat = wood_fixed

        piece_tone = tone * random.uniform(0.92, 1.08)
        piece_width = width + random.uniform(-0.00045, 0.00045)

        damage, split_length, tooth_side = damage_map.get(
            (i, section_index), (0, 0.075, 1)
        )

        if i == 9:
            cracked_plank(
                center, across, n, y0, y1,
                piece_width, depth, mat, piece_tone, down
            )
        else:
            plank(
                center, across, n, y0, y1,
                piece_width, depth, mat, piece_tone, down,
                damage, split_length, tooth_side
            )

    lath_data.append((a, radius, width, depth, tone))

    for y in BOW_Y:
        fasteners.append((
            arch(a, y, radius + depth * 0.5),
            n, 0.00465
        ))

# Curved battens beneath the hinged access panel.
for y in (-0.198, 0.198):
    start = len(vertices)

    curved_beam(
        y, 0.2455, 0.023, 0.030,
        DOOR_LOW * DA + 0.006,
        DOOR_HIGH * DA - 0.006,
        6, wood_bow
    )

    timber_coordinates(
        start, V((0, y, SPRING)), Y, Z, X,
        0.030, random.uniform(0.80, 1.05)
    )

    for i in range(DOOR_LOW, DOOR_HIGH - 1):
        a, r, _, d, _ = lath_data[i]

        fasteners.append((
            arch(a, y, r + d * 0.5),
            radial(a), 0.0044
        ))

# -------------------------------------------------------------------------
# Fitted upright rear boards
# -------------------------------------------------------------------------

def rear_height(x):
    return SPRING + sqrt(max(0.0, 0.2335**2 - x * x))


REAR_BOARDS = 11
REAR_PITCH = 0.0420

for i in range(REAR_BOARDS):
    x = (i - (REAR_BOARDS - 1) * 0.5) * REAR_PITCH

    half_width = random.uniform(0.0169, 0.0198)
    left = x - half_width
    right = x + half_width

    y0 = 0.4265 + random.uniform(-0.0008, 0.0008)
    y1 = 0.4460 + random.uniform(-0.0011, 0.0015)
    bevel = random.uniform(0.0010, 0.0017)

    footprint = [
        (left + bevel, y0),
        (right - bevel, y0),
        (right, y0 + bevel),
        (right, y1 - bevel),
        (right - bevel, y1),
        (left + bevel, y1),
        (left, y1 - bevel),
        (left, y0 + bevel)
    ]

    loss = random.uniform(0.0004, 0.0058)
    zl = rear_height(left) - loss
    zr = rear_height(right) - loss

    def board_top(xx):
        return zl + (zr - zl) * ((xx - left) / (right - left))

    double_row = abs(x) < 0.172
    start = len(vertices)

    loft([
        [V((xx, yy, 0.0415)) for xx, yy in footprint],
        [V((xx, yy, board_top(xx))) for xx, yy in footprint]
    ], wood_end_double if double_row else wood_end)

    timber_coordinates(
        start, V((x, (y0 + y1) * 0.5, 0)),
        X, Z, Y, half_width * 2.0,
        random.uniform(0.64, 1.24)
    )

    fasteners.append((
        V((x, y1, 0.103)), Y, 0.00445
    ))

    if double_row:
        fasteners.append((
            V((x, y1, 0.267)), Y, 0.0043
        ))

for z, span, width in (
    (0.103, 0.233, 0.034),
    (0.267, 0.176, 0.032)
):
    start = len(vertices)

    beam(
        (-span, 0.418, z), (span, 0.418, z),
        Z, width, 0.021, wood_cross, 0.0015
    )

    timber_coordinates(
        start, V((0, 0.418, z)), Z, X, -Y,
        width, random.uniform(0.78, 0.98)
    )

# -------------------------------------------------------------------------
# Knotted diamond-mesh funnel
# -------------------------------------------------------------------------

NET_N = 24
NET_ROWS = 6
NET_R = 0.243
NET_BOTTOM = 0.041
NET_LEG = SPRING - NET_BOTTOM

NET_PERIMETER = (
    PI * NET_R + 2.0 * NET_LEG + 2.0 * NET_R
)

MOUTH_Y = -0.4455
THROAT_Y = -0.244
THROAT_Z = 0.183


def net_boundary(u):
    s = (u % 1.0) * NET_PERIMETER

    if s < PI * NET_R:
        a = s / NET_R
        return V((
            NET_R * cos(a),
            MOUTH_Y,
            SPRING + NET_R * sin(a)
        ))

    s -= PI * NET_R

    if s < NET_LEG:
        return V((-NET_R, MOUTH_Y, SPRING - s))

    s -= NET_LEG

    if s < 2.0 * NET_R:
        return V((-NET_R + s, MOUTH_Y, NET_BOTTOM))

    s -= 2.0 * NET_R
    return V((NET_R, MOUTH_Y, NET_BOTTOM + s))


def net_point(row, index):
    t = row / NET_ROWS
    u = (index + 0.5 * (row % 2)) / NET_N

    outside = net_boundary(u)
    angle = math.atan2(outside.z - 0.181, outside.x)

    throat = V((
        0.084 * cos(angle),
        THROAT_Y,
        THROAT_Z + 0.076 * sin(angle)
    ))

    blend = 1.0 - (1.0 - t)**1.15
    p = outside.lerp(throat, blend)

    p.y = MOUTH_Y + (THROAT_Y - MOUTH_Y) * t
    p.z -= 0.0105 * sin(PI * t)

    if 0 < row < NET_ROWS:
        p += V((
            random.uniform(-0.0020, 0.0020),
            random.uniform(-0.0024, 0.0024),
            random.uniform(-0.0020, 0.0020)
        ))

    return p


net_grid = [
    [net_point(row, j) for j in range(NET_N)]
    for row in range(NET_ROWS + 1)
]

for direction in (-1, 1):
    for j in range(NET_N):
        path = []

        for row in range(NET_ROWS + 1):
            if direction == 1:
                k = j + row // 2
            else:
                k = j - (row + 1) // 2

            path.append(net_grid[row][k % NET_N])

        tube(
            path, random.uniform(0.00218, 0.00246),
            3, net_mat
        )

for row in range(NET_ROWS + 1):
    for j, p in enumerate(net_grid[row]):
        size = random.uniform(0.0041, 0.00495)

        if row in (0, NET_ROWS):
            size *= 1.12

        axis = (
            Y if row == NET_ROWS
            else net_grid[row + 1][j] - p
        )

        knot(p, size, knot_mat, axis)

perimeter_samples = [
    (j / NET_N, net_grid[0][j]) for j in range(NET_N)
]

for s in (
    PI * NET_R,
    PI * NET_R + NET_LEG,
    PI * NET_R + NET_LEG + 2.0 * NET_R
):
    u = s / NET_PERIMETER

    if all(abs(u - a) > 0.002 for a, _ in perimeter_samples):
        perimeter_samples.append((u, net_boundary(u)))

perimeter_samples.sort(key=lambda entry: entry[0])
perimeter = [p for _, p in perimeter_samples]

tube(perimeter, 0.00445, 5, knot_mat, closed=True)

# Reinforced open throat.
tube(
    net_grid[-1], 0.0058, 6, rope_light, closed=True,
    strips=[
        rope_mat, rope_light, rope_light,
        rope_mat, rope_light, rope_light
    ]
)

throat_back = []

for p in net_grid[-1]:
    q = p.copy()
    q.y += 0.011
    q.x *= 0.988
    q.z = THROAT_Z + (q.z - THROAT_Z) * 0.988
    throat_back.append(q)

tube(throat_back, 0.00345, 4, rope_mat, closed=True)

for j in range(0, NET_N, 2):
    cylinder(
        net_grid[-1][j], throat_back[j],
        0.00245, 3, knot_mat
    )

# Four internal tension stays.
for j in (2, 8, 14, 20):
    start = throat_back[j]
    dx = start.x
    dz = start.z - THROAT_Z

    if dz > 0:
        angle = math.atan2(dz, dx)
        finish = arch(angle, 0.279, 0.239)
    else:
        finish = V((
            0.244 if dx > 0 else -0.244,
            0.279, 0.066
        ))

    middle = start.lerp(finish, 0.5)
    middle.z -= 0.014

    tube([start, middle, finish], 0.0023, 4, net_mat)

    knot(finish, 0.0047, knot_mat, finish - start)
    knot(start, 0.0056, rope_light, finish - start)

# Perimeter lashings.
for j in range(0, NET_N, 2):
    p = net_grid[0][j]

    if p.z > SPRING + 0.0005:
        n = V((p.x, 0, p.z - SPRING)).normalized()
    elif abs(p.x) > 0.228 and p.z > 0.045:
        n = V((1 if p.x > 0 else -1, 0, 0))
    else:
        n = -Z

    q = p.copy()
    q.y = -0.429

    tube([
        p - n * 0.002,
        p + n * 0.007,
        q + n * 0.009,
        q - n * 0.003
    ], 0.00235, 3, knot_mat)


def frayed_bundle(p, direction, spread, count, length):
    direction = V(direction).normalized()
    spread = V(spread).normalized()
    side = direction.cross(spread).normalized()

    for i in range(count):
        f = (
            (i - (count - 1) * 0.5)
            / max(1.0, count - 1)
        )

        l = length * random.uniform(0.68, 1.21)
        root = p + spread * random.uniform(-0.0018, 0.0018)

        drift = spread * (
            f * 0.024 + random.uniform(-0.003, 0.003)
        )

        bend = side * random.uniform(-0.0045, 0.0045)

        path = [
            root,
            root + direction * l * 0.27 + drift * 0.15,
            root + direction * l * 0.65 + drift * 0.52
            + bend * 0.75 - Z * 0.0015,
            root + direction * l + drift + bend
            - Z * random.uniform(0.003, 0.009)
        ]

        tube(
            path,
            [0.00135, 0.00110, 0.00077, 0.00027],
            3, fray_mat if i % 3 else knot_mat
        )


frayed_bundle(
    net_grid[0][3], (-0.35, 0.24, -0.91),
    X, 4, 0.035
)
frayed_bundle(
    net_grid[0][10], (0.48, 0.25, -0.86),
    X, 4, 0.038
)
frayed_bundle(
    net_grid[0][15], (0.76, 0.24, 0.38),
    Z, 4, 0.029
)
frayed_bundle(
    net_grid[1][1], (-0.28, -0.22, -0.93),
    X, 4, 0.032
)

# -------------------------------------------------------------------------
# Pair of stained bronze strap hinges
# -------------------------------------------------------------------------

hinge_angle = DOOR_HIGH * DA

for hinge_y in (-0.198, 0.198):
    pivot = arch(hinge_angle, hinge_y, 0.2806)

    for sign in (-1, 1):
        rings = []

        for k in range(4):
            t = k / 3.0
            angle = hinge_angle + sign * (0.008 + 0.239 * t)
            width = 0.036 - 0.012 * t
            center = arch(angle, hinge_y, 0.2747)

            rings.append(rect_ring(
                center, Y, radial(angle), width, 0.0048
            ))

        loft(rings, bronze)

        for offset in (0.070, 0.151):
            a = hinge_angle + sign * offset
            p = arch(a, hinge_y, 0.2770)
            n = radial(a)

            cylinder(
                p - n * 0.0012, p + n * 0.0023,
                0.0048, 6, bronze
            )

            nail(
                p + n * 0.0023, n,
                0.0026, iron, sides=4
            )

    for y0, y1 in (
        (-0.0210, -0.0076),
        (-0.0068, 0.0068),
        (0.0076, 0.0210)
    ):
        cylinder(
            pivot + Y * y0, pivot + Y * y1,
            0.0067, 8, bronze
        )

    cylinder(
        pivot - Y * 0.023,
        pivot + Y * 0.023,
        0.0034, 6, iron
    )

    for sign in (-1, 1):
        p = pivot + Y * (sign * 0.022)

        cylinder(
            p, p + Y * (sign * 0.002),
            0.00465, 6, bronze
        )

# -------------------------------------------------------------------------
# Worn wooden turn-button latch
# -------------------------------------------------------------------------

latch_angle = 0.094
latch_n = radial(latch_angle)
latch_t = tangent(latch_angle)

pivot = arch(latch_angle, -0.012, 0.2780)

start = len(vertices)

box(
    arch(latch_angle, -0.012, 0.2755),
    Y, latch_t,
    0.045, 0.038, 0.0065,
    wood_bow, 0.0019
)

timber_coordinates(
    start, pivot, Y, latch_t, latch_n,
    0.045, 0.86
)

button_center = (
    pivot + latch_t * 0.0215 + latch_n * 0.0057
)

button_long = (latch_t * 0.987 + Y * 0.16).normalized()
button_side = latch_n.cross(button_long).normalized()

button_profile = [
    (-0.0145, -0.0470),
    (-0.0090, -0.0540),
    (0.0090, -0.0540),
    (0.0145, -0.0470),
    (0.0150, 0.0440),
    (0.0100, 0.0530),
    (-0.0100, 0.0530),
    (-0.0150, 0.0440)
]

button_rings = []

for depth, scale in (
    (-0.0068, 0.95),
    (-0.0053, 1.0),
    (0.0053, 1.0),
    (0.0068, 0.94)
):
    button_rings.append([
        button_center
        + button_side * (u * scale)
        + button_long * (v * scale)
        + latch_n * depth
        for u, v in button_profile
    ])

start = len(vertices)
loft(button_rings, wood_button)

timber_coordinates(
    start, button_center, button_side, button_long,
    latch_n, 0.030, 1.09
)

pin = pivot + latch_n * 0.0125

cylinder(
    pivot - latch_n * 0.007,
    pin + latch_n * 0.0013,
    0.0041, 8, iron
)

cylinder(
    pin - latch_n * 0.001,
    pin + latch_n * 0.0015,
    0.0075, 10, bronze
)

cylinder(
    pin + latch_n * 0.0010,
    pin + latch_n * 0.0031,
    0.00425, 8, iron
)

nail(
    pin + latch_n * 0.0031,
    latch_n, 0.0036, iron, sides=4
)

stop_angle = 0.303
stop_center = arch(stop_angle, 0.015, 0.2785)

start = len(vertices)

box(
    stop_center,
    Y, tangent(stop_angle),
    0.015, 0.033, 0.0115,
    wood_button, 0.0016
)

timber_coordinates(
    start, stop_center, Y, tangent(stop_angle),
    radial(stop_angle), 0.015, 0.87
)

nail(
    arch(stop_angle, 0.015, 0.28425),
    radial(stop_angle), 0.0039, iron, sides=4
)

# -------------------------------------------------------------------------
# Draped manila lifting bridle and spliced lifting eye
# -------------------------------------------------------------------------

BRIDLE_ANGLE = PI - 1.5 * DA
ROPE_RADIUS = 0.0067

JUNCTION = V((-0.2812, 0.0, 0.096))

ROPE_STRIPS = [
    rope_mat, rope_light, rope_mat, rope_mat,
    rope_light, rope_mat, rope_mat
]

for side in (-1, 1):
    y = 0.309 * side
    a = BRIDLE_ANGLE
    n = radial(a)
    t = tangent(a)

    anchor = arch(a, y, LATH_R)
    anchor_loop = []

    for k in range(12):
        angle = TAU * k / 12

        anchor_loop.append(
            anchor
            + t * (0.0295 * cos(angle))
            + n * (0.0162 * sin(angle))
            + Y * (0.0015 * sin(2.0 * angle))
        )

    tube(
        anchor_loop, 0.0054, 6, rope_mat,
        closed=True,
        strips=[
            rope_mat, rope_light, rope_mat,
            rope_mat, rope_light, rope_mat
        ]
    )

    start = anchor + n * 0.0162
    start.z -= 0.0015

    shoulder = V((-0.2796, side * 0.275, 0.159))
    end = JUNCTION + Y * (side * 0.0040)

    p1 = V((-0.2816, side * 0.250, 0.129))
    p2 = V((-0.2818, side * 0.065, 0.092))

    rope_path = [
        bezier(
            start,
            start + V((-0.0060, -side * 0.008, -0.012)),
            shoulder + V((0.0015, side * 0.010, 0.012)),
            shoulder,
            i / 4.0
        )
        for i in range(4)
    ]

    rope_path.extend([
        bezier(shoulder, p1, p2, end, i / 10.0)
        for i in range(11)
    ])

    tube(
        rope_path, ROPE_RADIUS, 7, rope_mat,
        twist=0.32, strips=ROPE_STRIPS
    )

    tail = [
        start + Y * (side * 0.003),
        rope_path[1] + V((-0.0015, side * 0.005, 0.002)),
        rope_path[2] + V((-0.0015, side * 0.007, 0.004)),
        rope_path[3] + V((-0.0010, side * 0.008, 0.005)),
        rope_path[4] + V((0.0, side * 0.007, 0.004))
    ]

    tube(tail, 0.0046, 5, rope_light)

    for index in (2, 3):
        center = (rope_path[index] + tail[index]) * 0.5

        d = (
            rope_path[index + 1] - rope_path[index - 1]
        ).normalized()

        u = d.cross(X).normalized()
        v = d.cross(u).normalized()

        rope_loop(
            center, u, v,
            0.0107, 0.0076, 0.00185,
            7, 3, knot_mat
        )

eye_center = V((-0.2818, 0.0, 0.0600))
eye = []

for j in range(18):
    a = TAU * j / 18

    eye.append(
        eye_center
        + Y * (0.0335 * sin(a))
        + Z * (0.0360 * cos(a))
        + X * (0.0007 * sin(2.0 * a))
    )

tube(
    eye, 0.00645, 7, rope_mat,
    closed=True, strips=ROPE_STRIPS
)

tube([
    V((-0.2817, 0.0, 0.089)),
    V((-0.2815, 0.0, 0.096)),
    V((-0.2812, 0.0, 0.103))
], [0.0085, 0.0104, 0.0076], 7, rope_mat)

for i in range(3):
    center = JUNCTION + Z * (-0.0027 + i * 0.0031)

    rope_loop(
        center, X, Y,
        0.0080, 0.0122, 0.00205,
        8, 3, knot_mat
    )

# -------------------------------------------------------------------------
# Pitted structural fasteners
# -------------------------------------------------------------------------

for x, thickness in floor_data:
    for y in (-0.429, 0.429):
        fasteners.append((
            V((x, y, 0.044)), Z, 0.0040
        ))

for i in range(1, BASE_COUNT - 1):
    x = (i - (BASE_COUNT - 1) * 0.5) * BASE_PITCH

    fasteners.append((
        V((x, -0.4455, 0.034)), -Y, 0.00405
    ))

for p, n, radius in fasteners:
    nail(
        p, n, radius * random.uniform(0.91, 1.09),
        iron, sides=5
    )

# -------------------------------------------------------------------------
# Dried Atlantic wrack threaded through the lower rail gaps
# -------------------------------------------------------------------------

def wrack_blade(points, widths, across, normal, mat, phase):
    rings = []
    points = [V(p) for p in points]

    for i, p in enumerate(points):
        if i == 0:
            d = points[1] - points[0]
        elif i == len(points) - 1:
            d = points[-1] - points[-2]
        else:
            d = points[i + 1] - points[i - 1]

        d.normalize()

        guide = (
            across * cos(phase + i * 0.29)
            + normal * sin(phase + i * 0.29)
        )

        u = guide - d * guide.dot(d)

        if u.length < 0.0001:
            u = d.cross(Z if abs(d.z) < 0.9 else X)

        u.normalize()
        v = d.cross(u).normalized()

        w = widths[i]
        h = min(0.00092, w * 0.36)

        rings.append([
            p - u * w - v * h * 0.46,
            p + u * w - v * h * 0.46,
            p + v * h
        ])

    loft(rings, mat, smooth=False)


def weed_clump(side, y, blade_count):
    lower_z, lower_w, lower_r, lower_d = rail_data[(side, 0)]
    upper_z, upper_w, upper_r, upper_d = rail_data[(side, 1)]

    gap_z = (
        lower_z + lower_w * 0.5
        + upper_z - upper_w * 0.5
    ) * 0.5

    n = X * side

    outer = max(
        lower_r + lower_d * 0.5,
        upper_r + upper_d * 0.5
    )

    root = V((side * (outer - 0.012), y, gap_z))
    joint = root + n * 0.0158

    knot(joint, 0.0046, weed_dark, Y)

    for i in range(blade_count):
        f = i - (blade_count - 1) * 0.5

        drift = f * random.uniform(0.013, 0.021)
        length = random.uniform(0.030, 0.059)
        curl = random.uniform(-0.014, 0.014)
        lift = random.uniform(0.003, 0.011)
        w = random.uniform(0.0030, 0.0055)

        start = root + Y * random.uniform(-0.0035, 0.0035)

        points = [
            start,
            joint + Y * drift * 0.08,
            joint + n * 0.0045 + Y * drift * 0.23
            + Z * lift * 0.35,
            joint + n * 0.0070 + Y * drift * 0.47
            - Z * length * 0.17,
            joint + n * 0.0052 + Y * drift * 0.72
            - Z * length * 0.50,
            joint + n * 0.0037
            + Y * (drift * 0.91 + curl * 0.4)
            - Z * length * 0.86,
            joint + n * 0.0064 + Y * (drift + curl)
            - Z * length
        ]

        wrack_blade(
            points,
            [
                w * 0.29, w * 0.43, w * 0.79,
                w, w * 0.82, w * 0.59, w * 0.15
            ],
            Y, n,
            weed_dark if i % 3 else weed_light,
            random.uniform(-0.55, 0.55)
        )


weed_clump(1, -0.337, 4)
weed_clump(1, 0.165, 3)
weed_clump(-1, -0.190, 4)

# Smaller snag caught on the front perimeter rope.
front_root = V((0.126, -0.438, 0.041))
front_joint = V((0.126, -0.447, 0.043))

knot(front_joint, 0.0041, weed_dark, X)

for i in range(3):
    spread = (i - 1) * 0.016
    length = random.uniform(0.021, 0.034)
    w = random.uniform(0.0028, 0.0046)

    points = [
        front_root,
        front_joint,
        front_joint + V((spread * 0.20, -0.0020, 0.003)),
        front_joint + V((
            spread * 0.40, -0.0026, -length * 0.18
        )),
        front_joint + V((
            spread * 0.72, -0.0028, -length * 0.48
        )),
        front_joint + V((spread, -0.0020, -length * 0.82)),
        front_joint + V((spread + 0.004, -0.0010, -length))
    ]

    wrack_blade(
        points,
        [
            w * 0.24, w * 0.44, w * 0.76,
            w, w * 0.85, w * 0.53, w * 0.14
        ],
        X, -Y,
        weed_light if i == 1 else weed_dark,
        0.1 + i * 0.25
    )

# -------------------------------------------------------------------------
# Small irregular barnacle colonies near the base
# -------------------------------------------------------------------------

def barnacle(center, normal, radius, height):
    c = V(center)
    n = V(normal).normalized()

    reference = Z if abs(n.z) < 0.9 else X
    u = n.cross(reference).normalized()
    v = n.cross(u).normalized()

    count = 6
    phase = random.uniform(0.0, TAU)

    lean = (
        u * random.uniform(-0.18, 0.18)
        + v * random.uniform(-0.18, 0.18)
    ) * radius

    base = []
    crown = []
    inner = []

    for i in range(count):
        a = phase + TAU * i / count

        direction = u * cos(a) + v * sin(a)
        flare = random.uniform(0.86, 1.14)
        lip = height * random.uniform(0.83, 1.10)

        base.append(vert(
            c + direction * (radius * flare)
            - n * 0.00065
        ))

        crown.append(vert(
            c + lean + direction * (radius * flare * 0.57)
            + n * lip
        ))

        inner.append(vert(
            c + lean + direction * (radius * 0.275)
            + n * (height * 0.53)
        ))

    for i in range(count):
        j = (i + 1) % count

        face(
            (base[i], base[j], crown[j], crown[i]),
            barnacle_mat
        )

        face(
            (crown[i], crown[j], inner[j], inner[i]),
            barnacle_mat
        )

    face(tuple(reversed(base)), barnacle_mat)
    face(tuple(inner), barnacle_inner)


shell_groups = [
    (1, -0.401, [
        (0.000, 0.000, 0.0100),
        (0.015, 0.006, 0.0072),
        (0.008, -0.011, 0.0062),
        (0.026, -0.004, 0.0055)
    ]),
    (1, 0.307, [
        (0.000, 0.000, 0.0086),
        (0.013, 0.005, 0.0057),
        (-0.011, -0.006, 0.0051)
    ]),
    (-1, -0.351, [
        (0.000, 0.000, 0.0091),
        (0.015, 0.004, 0.0075),
        (0.006, -0.011, 0.0049)
    ])
]

for side, y, cluster in shell_groups:
    z, width, radius, depth = rail_data[(side, 0)]
    outer = radius + depth * 0.5

    for dy, dz, shell_radius in cluster:
        barnacle(
            V((side * outer, y + dy, z + dz)),
            X * side,
            shell_radius,
            shell_radius * random.uniform(0.56, 0.84)
        )

for x, radius in ((-0.181, 0.0063), (-0.169, 0.0051)):
    barnacle(
        V((x, -0.4455, 0.032)),
        -Y, radius, radius * 0.72
    )

# Remaining geometry allowance goes to reinforcing throat bindings.
for j in range(1, NET_N, 4):
    if tri_total + 36 > 11988:
        break

    p = net_grid[-1][j]
    q = throat_back[j]
    c = (p + q) * 0.5

    n = V((p.x, 0, p.z - THROAT_Z)).normalized()

    rope_loop(
        c, Y, n,
        0.0096, 0.0064,
        0.00145, 6, 3, knot_mat
    )

assert tri_total <= 12000, (
    "Triangle budget exceeded: " + str(tri_total)
)

# -------------------------------------------------------------------------
# Consolidated mesh and procedural material attributes
# -------------------------------------------------------------------------

mesh = bpy.data.meshes.new("LobsterTrap")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for m in materials:
    mesh.materials.append(m)

for polygon, mat, smooth in zip(
        mesh.polygons, face_materials, face_smooth):
    polygon.material_index = mat
    polygon.use_smooth = smooth

for name, values in (
    ("BoardXYZ", board_coords),
    ("OakWeather", weather_data)
):
    attr = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )

    for item, value in zip(attr.data, values):
        item.vector = value

# -------------------------------------------------------------------------
# Independently orient every closed component
# -------------------------------------------------------------------------

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    stack = [first]
    island = [first]

    while stack:
        current = stack.pop()

        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    stack.append(neighbor)
                    island.append(neighbor)

    origin = island[0].verts[0].co.copy()
    volume6 = 0.0

    for polygon in island:
        fv = list(polygon.verts)
        p0 = fv[0].co - origin

        for j in range(1, len(fv) - 1):
            p1 = fv[j].co - origin
            p2 = fv[j + 1].co - origin
            volume6 += p0.dot(p1.cross(p2))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=island)

bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges), (
    "Unexpected open or non-manifold geometry"
)

bm.to_mesh(mesh)
bm.free()
mesh.update()

# -------------------------------------------------------------------------
# Apply the exact physical envelope to the finished mesh.
# Local board coordinates retain their fastener-to-stain alignment.
# -------------------------------------------------------------------------

minimum = V((
    min(v.co.x for v in mesh.vertices),
    min(v.co.y for v in mesh.vertices),
    min(v.co.z for v in mesh.vertices)
))

maximum = V((
    max(v.co.x for v in mesh.vertices),
    max(v.co.y for v in mesh.vertices),
    max(v.co.z for v in mesh.vertices)
))

extent = maximum - minimum

center_x = (minimum.x + maximum.x) * 0.5
center_y = (minimum.y + maximum.y) * 0.5

scale_x = 0.550 / extent.x
scale_y = 0.900 / extent.y
scale_z = 0.400 / extent.z

for v in mesh.vertices:
    v.co = V((
        (v.co.x - center_x) * scale_x,
        (v.co.y - center_y) * scale_y,
        (v.co.z - minimum.z) * scale_z
    ))

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 12000, (
    "Final triangulated mesh exceeds 12,000 triangles"
)

assert len(mesh.uv_layers) == 0
assert mesh.attributes.get("OakWeather") is not None
assert mesh.attributes.get("BoardXYZ") is not None

assert all(
    0 <= polygon.material_index < len(materials)
    for polygon in mesh.polygons
)

obj = bpy.data.objects.new("LobsterTrap", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

print(
    "LobsterTrap complete |",
    len(mesh.vertices), "vertices |",
    len(mesh.loop_triangles), "triangles |",
    len(mesh.materials), "materials |",
    "0.550 x 0.900 x 0.400 m"
)
