import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(41729)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

materials = []


# ---------------------------------------------------------------------------
# Procedural surfaces
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.columns = {}

        output = self.node("ShaderNodeOutputMaterial", 18)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 17)
        self.links.new(self.bsdf.outputs["BSDF"], output.inputs["Surface"])

        geo = self.node("ShaderNodeNewGeometry", 0)
        self.p = geo.outputs["Position"]

        separate = self.node("ShaderNodeSeparateXYZ", 1)
        self.put(separate.inputs[0], self.p)
        self.x = separate.outputs["X"]
        self.y = separate.outputs["Y"]
        self.z = separate.outputs["Z"]

    def node(self, kind, column=3):
        n = self.nodes.new(kind)
        row = self.columns.get(column, 0)
        n.location = (column * 230, -row * 260)
        self.columns[column] = row + 1
        return n

    def put(self, socket, value):
        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, a, b=None, clamp=False, col=6):
        n = self.node("ShaderNodeMath", col)
        n.operation = op
        n.use_clamp = clamp
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b, col=8)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b, col=7)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b, col=8)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b, col=9)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b, col=9)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def invert(self, a):
        return self.sub(1.0, a)

    def remap(self, value, low, high):
        n = self.node("ShaderNodeMapRange", 5)
        n.clamp = True
        n.interpolation_type = 'SMOOTHERSTEP'
        self.put(n.inputs["Value"], value)
        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs["Result"]

    def band(self, value, center, inner, outer):
        d = self.absolute(self.sub(value, center))
        return self.invert(self.remap(d, inner, outer))

    def vec(self, op, a, b, col=2):
        n = self.node("ShaderNodeVectorMath", col)
        n.operation = op
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def scaled(self, factors, p=None):
        return self.vec("MULTIPLY", self.p if p is None else p, factors)

    def rotate(self, angle, p=None):
        n = self.node("ShaderNodeVectorRotate", 1)
        n.rotation_type = 'AXIS_ANGLE'
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Axis"].default_value = (0.0, 0.0, 1.0)
        n.inputs["Angle"].default_value = angle
        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.6,
              distortion=0.0, p=None):
        n = self.node("ShaderNodeTexNoise", 3)
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def voronoi(self, scale, feature='F1', p=None, dimensions='3D'):
        n = self.node("ShaderNodeTexVoronoi", 3)
        n.voronoi_dimensions = dimensions
        n.feature = feature
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 1.0
        return n

    def mix(self, fac, a, b, col=12):
        n = self.node("ShaderNodeMix", col)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n.inputs[0], fac)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def bump(self, height, distance, strength, previous=None, col=14):
        n = self.node("ShaderNodeBump", col)
        self.put(n.inputs["Height"], height)
        n.inputs["Distance"].default_value = distance
        n.inputs["Strength"].default_value = strength
        if previous is not None:
            self.put(n.inputs["Normal"], previous)
        return n.outputs["Normal"]

    def beads(self, density=1.0):
        wet = self.remap(
            self.noise(9.0, 3.0, 0.58, 0.28), 0.39, 0.64
        )
        shapes = []

        for scale, radius, threshold in (
            (112.0, 0.195, 0.805),
            (243.0, 0.155, 0.905),
        ):
            v = self.voronoi(scale)
            sep = self.node("ShaderNodeSeparateXYZ", 4)
            self.put(sep.inputs[0], v.outputs["Color"])

            keep = self.remap(
                sep.outputs[0], threshold, threshold + 0.055
            )
            size = self.add(0.63, self.mul(sep.outputs[1], 0.65))
            d = self.math(
                "DIVIDE", v.outputs["Distance"], self.mul(size, radius)
            )
            dome = self.math(
                "SUBTRACT", 1.0, self.mul(d, d), True
            )
            dome = self.math("POWER", dome, 0.72)
            shapes.append(self.mul(dome, keep))

        return self.mul(
            self.maximum(shapes[0], shapes[1]),
            self.mul(density, self.add(0.22, self.mul(wet, 0.78)))
        )

    def finish(self, color, metallic, roughness, normal=None):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)

        index = len(materials)
        materials.append(self.mat)
        return index


def stainless(name, axis, finish="sheet"):
    s = Surface(name)

    grain_vectors = {
        'X': (23.0, 1750.0, 1750.0),
        'Y': (1750.0, 23.0, 1750.0),
        'Z': (1550.0, 1550.0, 19.0),
        'TURN': (30.0, 30.0, 1880.0),
        'WELD': (520.0, 520.0, 520.0),
    }

    medium_vectors = {
        'X': (7.0, 280.0, 280.0),
        'Y': (280.0, 7.0, 280.0),
        'Z': (260.0, 260.0, 7.0),
        'TURN': (12.0, 12.0, 350.0),
        'WELD': (155.0, 155.0, 155.0),
    }

    fine_grain = s.noise(
        1.0, 2.2, 0.52, 0.045, s.scaled(grain_vectors[axis])
    )
    long_grain = s.noise(
        1.0, 2.5, 0.56, 0.07, s.scaled(medium_vectors[axis])
    )
    broad = s.noise(5.2, 2.5, 0.54, 0.12)
    patches = s.noise(27.0, 3.3, 0.62, 0.28)
    fine = s.noise(870.0, 2.0, 0.56)

    # Wiping and drainage marks follow gravity on exposed vertical faces.
    runs = s.noise(
        1.0, 3.0, 0.58, 0.22, s.scaled((92.0, 92.0, 8.0))
    )
    run_mask = s.mul(
        s.remap(runs, 0.565, 0.725),
        s.remap(broad, 0.38, 0.63)
    )

    # Individual curved polishing scratches occur in small worked patches.
    buff_field = s.voronoi(5.6).outputs["Distance"]
    phase = s.add(
        s.mul(buff_field, 384.0),
        s.mul(s.noise(18.0, 2.0, 0.55), 6.0)
    )
    phase = s.add(phase, s.mul(fine, 0.45))
    arcs = s.remap(s.math("SINE", phase), 0.955, 0.998)
    arc_mask = s.mul(
        s.remap(patches, 0.48, 0.67),
        s.remap(s.noise(9.0, 3.0, 0.6), 0.47, 0.66)
    )
    arcs = s.mul(arcs, arc_mask)

    # Accumulation is concentrated at seams, collars, deck level and gutter.
    deck = s.invert(s.remap(s.z, 0.035, 0.205))
    gutter = s.band(s.z, 0.833, 0.008, 0.039)
    shoulder = s.band(s.z, 0.752, 0.002, 0.021)
    board_line = s.band(s.z, 0.900, 0.001, 0.014)
    accumulation = s.maximum(
        deck, s.maximum(gutter, s.maximum(shoulder, board_line))
    )

    salt_pattern = s.add(s.mul(patches, 0.69), s.mul(fine, 0.31))
    salt = s.mul(
        s.remap(salt_pattern, 0.616, 0.727),
        s.add(0.10, s.mul(accumulation, 0.90))
    )
    salt = s.add(
        salt,
        s.mul(s.mul(run_mask, accumulation), 0.22)
    )

    tea = s.mul(
        s.remap(s.noise(35.0, 4.0, 0.66, 0.55), 0.658, 0.76),
        s.mul(accumulation, s.remap(broad, 0.40, 0.59))
    )

    if finish == "weld":
        dark = (0.265, 0.292, 0.294, 1.0)
        light = (0.455, 0.478, 0.475, 1.0)
        base_rough = 0.287
        grain_strength = 0.31
        salt_strength = 0.51
        wet_strength = 0.57
    elif finish == "recess":
        dark = (0.100, 0.123, 0.129, 1.0)
        light = (0.244, 0.267, 0.270, 1.0)
        base_rough = 0.315
        grain_strength = 0.19
        salt_strength = 0.58
        wet_strength = 0.42
    elif finish == "polished":
        dark = (0.430, 0.454, 0.465, 1.0)
        light = (0.637, 0.654, 0.658, 1.0)
        base_rough = 0.124
        grain_strength = 0.10
        salt_strength = 0.21
        wet_strength = 0.57
    elif finish == "tube":
        dark = (0.367, 0.394, 0.405, 1.0)
        light = (0.597, 0.621, 0.628, 1.0)
        base_rough = 0.160
        grain_strength = 0.16
        salt_strength = 0.35
        wet_strength = 0.69
    else:
        dark = (0.355, 0.380, 0.391, 1.0)
        light = (0.579, 0.602, 0.610, 1.0)
        base_rough = 0.190
        grain_strength = 0.17
        salt_strength = 0.38
        wet_strength = 0.78

    tonal = s.add(
        s.mul(long_grain, 0.51),
        s.add(s.mul(fine_grain, 0.27), s.mul(broad, 0.22))
    )

    color = s.mix(tonal, dark, light)
    color = s.mix(
        s.mul(arcs, 0.18), color, (0.655, 0.674, 0.677, 1.0)
    )
    color = s.mix(
        s.mul(run_mask, 0.085), color, (0.255, 0.294, 0.303, 1.0)
    )
    color = s.mix(
        s.mul(tea, 0.44), color, (0.248, 0.157, 0.083, 1.0)
    )
    color = s.mix(
        s.mul(salt, salt_strength), color, (0.676, 0.687, 0.650, 1.0)
    )

    rough = s.add(base_rough, s.mul(fine_grain, 0.067))
    rough = s.add(rough, s.mul(long_grain, 0.052))
    rough = s.add(rough, s.mul(broad, 0.035))
    rough = s.add(rough, s.mul(arcs, 0.104))
    rough = s.add(rough, s.mul(salt, 0.225))
    rough = s.add(rough, s.mul(tea, 0.14))
    rough = s.sub(rough, s.mul(run_mask, 0.049))

    metallic = s.sub(0.984, s.mul(salt, 0.43))
    metallic = s.sub(metallic, s.mul(tea, 0.39))

    # Broad, shallow handling dents remain distinct from brushed grain.
    dents = s.remap(
        s.noise(20.0, 2.0, 0.53, 0.24), 0.675, 0.81
    )
    normal = s.bump(s.invert(dents), 0.00140, 0.35)
    normal = s.bump(broad, 0.00030, 0.10, normal)
    normal = s.bump(long_grain, 0.000048, 0.115, normal)
    normal = s.bump(fine_grain, 0.000026, grain_strength, normal)
    normal = s.bump(s.invert(arcs), 0.000030, 0.24, normal)
    normal = s.bump(salt, 0.000058, 0.20, normal)

    if finish == "weld":
        grind = s.noise(310.0, 3.0, 0.65, 0.25)
        normal = s.bump(grind, 0.00033, 0.45, normal)
        heat = s.remap(patches, 0.42, 0.65)
        color = s.mix(
            s.mul(heat, 0.19), color, (0.337, 0.272, 0.200, 1.0)
        )

    beads = s.beads(wet_strength)
    wet = s.remap(beads, 0.022, 0.14)
    rough = s.add(
        s.mul(rough, s.invert(wet)), s.mul(wet, 0.085)
    )
    color = s.mix(
        s.mul(wet, 0.12), color, (0.240, 0.274, 0.286, 1.0), 15
    )
    normal = s.bump(beads, 0.00031, 0.48, normal, 16)

    return s.finish(color, metallic, rough, normal)


def cutting_board():
    s = Surface("HDPE | Worn deep Atlantic teal")

    cloud = s.noise(5.1, 3.0, 0.56, 0.16)
    work = s.noise(18.0, 3.0, 0.61, 0.23)
    grain = s.noise(1220.0, 2.4, 0.55)
    micro = s.noise(2900.0, 2.0, 0.50)

    # A relatively uniform pigmented polymer under localized wear.
    tint = s.add(s.mul(cloud, 0.56), s.mul(work, 0.44))
    color = s.mix(
        tint,
        (0.010, 0.141, 0.145, 1.0),
        (0.026, 0.225, 0.211, 1.0)
    )

    top = s.remap(s.z, 0.8980, 0.8999)
    side = s.invert(top)

    ax = s.absolute(s.x)
    edge_x = s.remap(ax, 0.303, 0.370)
    edge_back = s.remap(s.y, 0.307, 0.379)
    edge_front = s.remap(s.mul(s.y, -1.0), 0.243, 0.298)
    edge_y = s.maximum(edge_back, edge_front)
    edge = s.maximum(edge_x, edge_y)
    corners = s.mul(edge_x, edge_y)

    # Uneven discoloration at the sheltered perimeter.
    residue_field = s.noise(32.0, 4.0, 0.66, 0.48)
    residue = s.mul(
        s.remap(residue_field, 0.46, 0.70),
        s.add(s.mul(edge, 0.39), s.mul(corners, 0.42))
    )
    residue = s.mul(residue, top)
    color = s.mix(residue, color, (0.047, 0.086, 0.066, 1.0))

    old_stains = s.mul(
        s.remap(s.noise(11.4, 3.7, 0.63, 0.94), 0.645, 0.748),
        s.remap(work, 0.36, 0.58)
    )
    old_stains = s.mul(old_stains, top)
    color = s.mix(
        s.mul(old_stains, 0.24), color, (0.121, 0.071, 0.046, 1.0)
    )

    # A worn working zone, with the most abrasion toward the operator.
    x_norm = s.mul(s.x, 3.18)
    y_norm = s.mul(s.add(s.y, 0.040), 3.52)
    distance_sq = s.add(
        s.mul(x_norm, x_norm), s.mul(y_norm, y_norm)
    )
    working_zone = s.invert(s.remap(distance_sq, 0.18, 1.54))
    working_zone = s.mul(working_zone, top)

    wiping = s.noise(
        1.0, 3.0, 0.55, 0.25,
        s.scaled((11.0, 54.0, 8.0), s.rotate(-0.12))
    )
    haze = s.mul(
        working_zone, s.add(0.30, s.mul(wiping, 0.70))
    )
    color = s.mix(
        s.mul(haze, 0.19), color, (0.111, 0.306, 0.267, 1.0)
    )

    # Separate knife-score populations. Their projection is confined to
    # the upward working face, keeping the sawn board edges clean.
    cuts = []
    for angle, longitudinal, transverse, width, phase in (
        (0.13, 4.2, 48.0, 0.0140, 0.24),
        (-0.36, 5.8, 62.0, 0.0135, 1.63),
        (0.85, 7.5, 52.0, 0.0120, 3.45),
        (-1.19, 8.9, 72.0, 0.0140, 6.16),
        (0.45, 12.0, 101.0, 0.0130, 8.75),
    ):
        p = s.rotate(angle)
        p = s.scaled((longitudinal, transverse, 1.0), p)
        p = s.vec("ADD", p, (phase, phase * 1.73, 0.0))
        vor = s.voronoi(1.0, 'DISTANCE_TO_EDGE', p, '2D')
        line = s.invert(
            s.remap(vor.outputs["Distance"], width * 0.14, width)
        )
        breakup = s.noise(
            1.0, 2.0, 0.57, 0.14,
            s.scaled((1.45, 0.39, 1.0), p)
        )
        line = s.mul(line, s.remap(breakup, 0.418, 0.603))
        line = s.mul(line, top)
        line = s.mul(
            line, s.add(0.26, s.mul(working_zone, 0.74))
        )
        cuts.append(line)

    cut = cuts[0]
    for layer in cuts[1:]:
        cut = s.maximum(cut, layer)

    deep = s.maximum(cuts[1], cuts[3])
    pale = s.maximum(cuts[0], s.maximum(cuts[2], cuts[4]))

    color = s.mix(
        s.mul(pale, 0.50), color, (0.201, 0.420, 0.368, 1.0)
    )
    color = s.mix(
        s.mul(deep, 0.57), color, (0.005, 0.064, 0.060, 1.0)
    )

    # Horizontal machining striations and rubbed edges on exposed HDPE.
    edge_grain = s.noise(
        1.0, 2.0, 0.55, 0.055,
        s.scaled((26.0, 26.0, 980.0))
    )
    edge_color = s.mix(
        edge_grain,
        (0.011, 0.133, 0.136, 1.0),
        (0.034, 0.224, 0.207, 1.0)
    )
    color = s.mix(side, color, edge_color)

    lip = s.maximum(
        s.remap(ax, 0.365, 0.371),
        s.maximum(
            s.remap(s.y, 0.373, 0.379),
            s.remap(s.mul(s.y, -1.0), 0.292, 0.298)
        )
    )
    rub = s.mul(
        s.mul(lip, s.band(s.z, 0.8986, 0.0004, 0.0030)),
        s.remap(work, 0.33, 0.62)
    )
    color = s.mix(
        s.mul(rub, 0.32), color, (0.124, 0.319, 0.278, 1.0)
    )

    rough = s.add(0.361, s.mul(grain, 0.12))
    rough = s.add(rough, s.mul(cut, 0.195))
    rough = s.add(rough, s.mul(residue, 0.081))
    rough = s.add(rough, s.mul(haze, 0.061))

    normal = s.bump(grain, 0.000061, 0.24)
    normal = s.bump(micro, 0.000018, 0.15, normal)
    normal = s.bump(s.mul(edge_grain, side), 0.000046, 0.20, normal)
    normal = s.bump(s.invert(cut), 0.000195, 0.57, normal)
    normal = s.bump(s.invert(deep), 0.000158, 0.34, normal)

    water = s.beads(0.95)
    wet = s.remap(water, 0.018, 0.14)

    film_field = s.noise(
        1.0, 3.0, 0.57, 0.28, s.scaled((9.0, 17.0, 8.0))
    )
    film = s.mul(s.remap(film_field, 0.42, 0.66), 0.19)
    wetness = s.maximum(wet, film)

    rough = s.add(
        s.mul(rough, s.invert(wetness)), s.mul(wetness, 0.101)
    )
    color = s.mix(
        s.mul(wetness, 0.18), color, (0.006, 0.080, 0.082, 1.0), 15
    )
    normal = s.bump(water, 0.00037, 0.55, normal, 16)

    return s.finish(color, 0.0, rough, normal)


def elastomer():
    s = Surface("EPDM | Wet graphite rubber")
    coarse = s.noise(62.0, 4.0, 0.65)
    fine = s.noise(1450.0, 3.0, 0.66)
    color = s.mix(
        coarse, (0.005, 0.008, 0.009, 1.0), (0.027, 0.034, 0.033, 1.0)
    )
    rough = s.add(0.44, s.mul(fine, 0.18))
    normal = s.bump(fine, 0.000080, 0.36)
    return s.finish(color, 0.0, rough, normal)


def fish_scale_material(name, dark, light):
    s = Surface(name)
    n = s.noise(186.0, 3.0, 0.62, 0.28)
    fleck = s.noise(1640.0, 2.0, 0.55)
    color = s.mix(n, dark, light)
    color = s.mix(
        s.mul(fleck, 0.23), color, (0.744, 0.790, 0.766, 1.0)
    )
    rough = s.add(0.14, s.mul(fleck, 0.148))
    normal = s.bump(fleck, 0.000036, 0.30)
    return s.finish(color, 0.43, rough, normal)


STEEL_X = stainless("316L | Crosswise brushed sheet", 'X')
STEEL_Y = stainless("316L | Longitudinal folded sheet", 'Y')
STEEL_Z = stainless("316L | Drawn tubular steel", 'Z', "tube")
TURNED = stainless("316L | Machined collars and feet", 'TURN', "polished")
WELD = stainless("316L | Ground weld and heat tint", 'WELD', "weld")
DRAIN = stainless("316L | Recessed wet steel", 'Z', "recess")
BOARD = cutting_board()
RUBBER = elastomer()

SCALE_A = fish_scale_material(
    "Scale | Silver pearl",
    (0.218, 0.299, 0.304, 1.0),
    (0.693, 0.746, 0.717, 1.0)
)
SCALE_B = fish_scale_material(
    "Scale | Muted nacre",
    (0.170, 0.251, 0.242, 1.0),
    (0.550, 0.608, 0.488, 1.0)
)


# ---------------------------------------------------------------------------
# Solid mesh construction utilities
# ---------------------------------------------------------------------------

verts = []
faces = []
face_materials = []


def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, mat):
    indices = tuple(indices)
    if len(indices) >= 3:
        faces.append(indices)
        face_materials.append(mat)


def bridge(a, b, mat):
    count = len(a)
    assert count == len(b)
    for i in range(count):
        j = (i + 1) % count
        face((a[i], a[j], b[j], b[i]), mat)


def skin(rings, mat, close=False, caps=True, strip_mats=None,
         cap_mats=None):
    for i in range(len(rings) - 1):
        m = mat if strip_mats is None else strip_mats[i]
        bridge(rings[i], rings[i + 1], m)

    if close:
        m = mat if strip_mats is None else strip_mats[-1]
        bridge(rings[-1], rings[0], m)
    elif caps:
        first = mat if cap_mats is None else cap_mats[0]
        last = mat if cap_mats is None else cap_mats[1]
        face(reversed(rings[0]), first)
        face(rings[-1], last)


def rounded_profile(points):
    result = []
    count = len(points)

    for i, data in enumerate(points):
        p = Vector((data[0], data[1]))

        if len(data) < 3 or data[2] <= 0.0:
            result.append((p.x, p.y))
            continue

        prev = points[(i - 1) % count]
        nxt = points[(i + 1) % count]
        a = Vector((prev[0], prev[1])) - p
        b = Vector((nxt[0], nxt[1])) - p
        la, lb = a.length, b.length
        a.normalize()
        b.normalize()

        angle = math.acos(max(-1.0, min(1.0, a.dot(b))))

        if angle < 0.0001 or PI - angle < 0.0001:
            result.append((p.x, p.y))
            continue

        run = min(
            data[2] / math.tan(angle * 0.5),
            la * 0.48,
            lb * 0.48
        )
        center = p + (a + b).normalized() * (
            run / math.cos(angle * 0.5)
        )
        start = p + a * run - center
        end = p + b * run - center

        sweep = math.atan2(
            start.x * end.y - start.y * end.x,
            start.dot(end)
        )
        steps = data[3] if len(data) > 3 else 3

        for k in range(steps + 1):
            theta = sweep * k / steps
            qx = center.x + start.x * cos(theta) - start.y * sin(theta)
            qy = center.y + start.x * sin(theta) + start.y * cos(theta)
            result.append((qx, qy))

    return result


def rect_profile(u0, u1, v0, v1, radius, steps=2):
    if radius <= 0.0:
        return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    return rounded_profile([
        (u0, v0, radius, steps),
        (u1, v0, radius, steps),
        (u1, v1, radius, steps),
        (u0, v1, radius, steps),
    ])


def prism(profile, start, end, axis, mat, cap_mat=None):
    def point(u, v, t):
        if axis == 'X':
            return (t, u, v)
        if axis == 'Y':
            return (u, t, v)
        return (u, v, t)

    rings = [
        [vertex(point(u, v, t)) for u, v in profile]
        for t in (start, end)
    ]
    cm = None if cap_mat is None else (cap_mat, cap_mat)
    skin(rings, mat, cap_mats=cm)


def beam_x(x0, x1, y0, y1, z0, z1, radius, mat=STEEL_X):
    prism(rect_profile(y0, y1, z0, z1, radius), x0, x1, 'X', mat)


def beam_y(y0, y1, x0, x1, z0, z1, radius, mat=STEEL_Y):
    prism(rect_profile(x0, x1, z0, z1, radius), y0, y1, 'Y', mat)


def slab(x0, x1, y0, y1, z0, z1, radius, edge, mat, corners=5):
    rings = []

    if edge > 0.0:
        sections = []
        for a in (0.0, PI * 0.25, PI * 0.5):
            sections.append((
                edge * (1.0 - sin(a)),
                z0 + edge * (1.0 - cos(a))
            ))
        for a in (PI * 0.5, PI * 0.25, 0.0):
            sections.append((
                edge * (1.0 - sin(a)),
                z1 - edge * (1.0 - cos(a))
            ))
    else:
        sections = [(0.0, z0), (0.0, z1)]

    for inset, z in sections:
        profile = rect_profile(
            x0 + inset, x1 - inset,
            y0 + inset, y1 - inset,
            max(0.0001, radius - inset), corners
        )
        rings.append([vertex((x, y, z)) for x, y in profile])

    skin(rings, mat)


def lathe(x, y, profile, segments, mat, strip_mats=None,
          cap_mats=None, phase=0.0):
    rings = []

    for radius, z in profile:
        rings.append([
            vertex((
                x + radius * cos(phase + TAU * i / segments),
                y + radius * sin(phase + TAU * i / segments),
                z
            ))
            for i in range(segments)
        ])

    skin(rings, mat, strip_mats=strip_mats, cap_mats=cap_mats)


def basis(direction):
    axis = Vector(direction).normalized()
    ref = Vector((0.0, 0.0, 1.0))

    if abs(axis.dot(ref)) > 0.91:
        ref = Vector((0.0, 1.0, 0.0))

    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    return axis, u, v


def cylinder_between(p, q, radius, segments, mat):
    p, q = Vector(p), Vector(q)
    axis, u, v = basis(q - p)

    rings = []
    for center in (p, q):
        rings.append([
            vertex(center + radius * (
                cos(TAU * i / segments) * u +
                sin(TAU * i / segments) * v
            ))
            for i in range(segments)
        ])

    skin(rings, mat)


def axial_profile(origin, direction, profile, segments, mat,
                  strip_mats=None):
    origin = Vector(origin)
    axis, u, v = basis(direction)
    rings = []

    for distance, radius in profile:
        center = origin + axis * distance
        rings.append([
            vertex(center + radius * (
                cos(TAU * i / segments) * u +
                sin(TAU * i / segments) * v
            ))
            for i in range(segments)
        ])

    skin(rings, mat, strip_mats=strip_mats)


# ---------------------------------------------------------------------------
# Welded frame, underside pan and socket reinforcement
# ---------------------------------------------------------------------------

beam_x(
    -0.37315, 0.37315, -0.2910, 0.3830,
    0.8640, 0.8700, 0.00145
)

for side in (-1, 1):
    x0, x1 = sorted((side * 0.2870, side * 0.37315))
    beam_y(
        -0.2885, 0.3825, x0, x1,
        0.8100, 0.8665, 0.0040
    )

for yc in (-0.250, 0.250):
    beam_x(
        -0.2895, 0.2895, yc - 0.0385, yc + 0.0385,
        0.8100, 0.8660, 0.0036
    )

# Rear closing member supports the projecting pan and folded retainer.
beam_x(
    -0.2890, 0.2890, 0.3500, 0.3810,
    0.8300, 0.8655, 0.0030
)

for sx in (-1, 1):
    for sy in (-1, 1):
        yc = sy * 0.250
        section = rounded_profile([
            (sx * 0.2980, 0.7530, 0.0030, 2),
            (sx * 0.2980, 0.8130, 0.0030, 2),
            (sx * 0.2180, 0.8130, 0.0040, 2),
        ])
        prism(section, yc - 0.0026, yc + 0.0026, 'Y', WELD)


# ---------------------------------------------------------------------------
# Replaceable cutting board and bedding
# ---------------------------------------------------------------------------

slab(
    -0.3675, 0.3675, -0.2900, 0.3755,
    0.8696, 0.8727, 0.0110, 0.0, RUBBER, 3
)

slab(
    -0.3710, 0.3710, -0.2980, 0.3790,
    0.8720, 0.9000, 0.0145, 0.0028, BOARD, 5
)

rear_section = rounded_profile([
    (0.3794, 0.8520, 0.0012, 2),
    (0.3794, 0.8984, 0.0030, 3),
    (0.3900, 0.8984, 0.0030, 3),
    (0.3900, 0.8795, 0.0010, 2),
    (0.3876, 0.8795),
    (0.3876, 0.8960, 0.0010, 2),
    (0.3818, 0.8960, 0.0010, 2),
    (0.3818, 0.8520),
])
prism(rear_section, -0.3731, 0.3731, 'X', STEEL_X)


# ---------------------------------------------------------------------------
# Folded stainless side guides with doubled safety hems
# ---------------------------------------------------------------------------

rail_section = rounded_profile([
    (0.3730, 0.8200, 0.0040, 3),
    (0.3730, 1.0000, 0.0055, 4),
    (0.3950, 1.0000, 0.0055, 4),
    (0.3950, 0.9810, 0.0019, 3),
    (0.3908, 0.9810, 0.0019, 3),
    (0.3908, 0.9870),
    (0.3928, 0.9870),
    (0.3928, 0.9978, 0.0033, 3),
    (0.3752, 0.9978, 0.0033, 3),
    (0.3752, 0.8222, 0.0020, 2),
    (0.3870, 0.8222, 0.00065, 2),
    (0.3870, 0.8200, 0.00065, 2),
])

rail_stations = [
    (-0.3890, -0.0520),
    (-0.3850, -0.0465),
    (-0.3790, -0.0420),
    (-0.3230, -0.0031),
    (-0.3170, -0.0008),
    (-0.3110, 0.0000),
    (0.3780, 0.0000),
    (0.3840, -0.0012),
    (0.3890, -0.0055),
]

for side in (-1, 1):
    rings = []

    for y, drop in rail_stations:
        ring = []

        for x, z in rail_section:
            new_z = z + drop if z > 0.930 else z
            ring.append(vertex((side * x, y, new_z)))

        rings.append(ring)

    skin(rings, STEEL_Y, cap_mats=(TURNED, TURNED))

    # Sealed domed heads with a distinct washer and recessed joint.
    for y in (-0.250, 0.012, 0.250):
        axial_profile(
            (side * 0.3750, y, 0.8470),
            (side, 0.0, 0.0),
            [
                (0.0000, 0.0090),
                (0.0008, 0.0090),
                (0.0012, 0.0081),
                (0.0015, 0.0068),
                (0.0029, 0.0056),
                (0.0037, 0.0035),
            ],
            10, TURNED,
            [DRAIN, TURNED, WELD, TURNED, TURNED]
        )


# ---------------------------------------------------------------------------
# Sloping front drain gutter with a true through-hole
# ---------------------------------------------------------------------------

drain_x = 0.245
drain_y = -0.336
hole_radius = 0.0260
drain_segments = 24
half_width = 0.04515

outer_top = []
outer_bottom = []
inner_top = []
inner_bottom = []

for i in range(drain_segments):
    theta = PI * 0.25 + TAU * i / drain_segments
    cx, cy = cos(theta), sin(theta)
    outer_r = half_width / max(abs(cx), abs(cy))
    x = drain_x + cx * outer_r
    y = drain_y + cy * outer_r

    outer_top.append(vertex((x, y, 0.8240)))
    outer_bottom.append(vertex((x, y, 0.8210)))

    inner_top.append(vertex((
        drain_x + cx * hole_radius,
        drain_y + cy * hole_radius,
        0.8240
    )))
    inner_bottom.append(vertex((
        drain_x + cx * hole_radius,
        drain_y + cy * hole_radius,
        0.8210
    )))

bridge(outer_top, inner_top, STEEL_X)
bridge(inner_bottom, outer_bottom, STEEL_X)
bridge(inner_top, inner_bottom, DRAIN)

for i in list(range(0, 6)) + list(range(12, 18)):
    j = (i + 1) % drain_segments
    face((
        outer_top[i], outer_top[j],
        outer_bottom[j], outer_bottom[i]
    ), STEEL_X)

for indices, x_end, top_z in (
    (list(range(6, 13)), -0.37315, 0.8330),
    ([18, 19, 20, 21, 22, 23, 0], 0.37315, 0.8260),
):
    end_top = []
    end_bottom = []

    for i in indices:
        y = verts[outer_top[i]][1]
        end_top.append(vertex((x_end, y, top_z)))
        end_bottom.append(vertex((x_end, y, 0.8210)))

    for k in range(len(indices) - 1):
        i, j = indices[k], indices[k + 1]

        face((
            outer_top[i], end_top[k],
            end_top[k + 1], outer_top[j]
        ), STEEL_X)

        face((
            outer_bottom[i], outer_bottom[j],
            end_bottom[k + 1], end_bottom[k]
        ), STEEL_X)

        face((
            end_top[k], end_bottom[k],
            end_bottom[k + 1], end_top[k + 1]
        ), STEEL_X)

    for k in (0, len(indices) - 1):
        i = indices[k]
        face((
            outer_top[i], outer_bottom[i],
            end_bottom[k], end_top[k]
        ), STEEL_X)

beam_x(
    -0.37315, 0.37315, -0.2920, -0.2875,
    0.8205, 0.8722, 0.00135
)

gutter_front = rounded_profile([
    (-0.3810, 0.8205, 0.0018, 2),
    (-0.3810, 0.8850, 0.0038, 3),
    (-0.3900, 0.8850, 0.0038, 3),
    (-0.3900, 0.8720, 0.0010, 2),
    (-0.3875, 0.8720, 0.0009, 2),
    (-0.3875, 0.8825, 0.0012, 2),
    (-0.3835, 0.8825, 0.0012, 2),
    (-0.3835, 0.8180, 0.0020, 2),
    (-0.3695, 0.8180, 0.0008, 2),
    (-0.3695, 0.8205, 0.0008, 2),
])
prism(gutter_front, -0.37315, 0.37315, 'X', STEEL_X)

# Smooth sanitary welds close the two internal trough corners.
floor_stations = [
    (-0.3731, 0.8330),
    (drain_x - half_width, 0.8240),
    (drain_x + half_width, 0.8240),
    (0.3731, 0.8260),
]

for wall_y, inward in ((-0.3810, 1.0), (-0.2920, -1.0)):
    rings = []

    for x, floor_z in floor_stations:
        section = [
            (-0.00025, -0.00035),
            (0.0045, -0.00035),
            (0.0035, 0.00032),
            (0.0017, 0.00135),
            (0.00055, 0.00310),
            (-0.00025, 0.0045),
        ]
        rings.append([
            vertex((x, wall_y + inward * offset, floor_z + rise))
            for offset, rise in section
        ])

    skin(rings, WELD)

for x in (-0.3500, 0.3500):
    axial_profile(
        (x, -0.38325, 0.8490),
        (0.0, -1.0, 0.0),
        [
            (0.0000, 0.0085),
            (0.0008, 0.0085),
            (0.0012, 0.0077),
            (0.0015, 0.0063),
            (0.0025, 0.0052),
            (0.0031, 0.0030),
        ],
        10, TURNED,
        [DRAIN, TURNED, WELD, TURNED, TURNED]
    )


# ---------------------------------------------------------------------------
# Continuous hollow sanitary outlet
# ---------------------------------------------------------------------------

pipe_segments = 20
bend_radius = 0.052
bend_angle = math.radians(42.0)
bend_start_z = 0.7770
pipe_rings = []
pipe_mats = []


def pipe_ring(y, z, angle, radius, material):
    ring = []

    for i in range(pipe_segments):
        a = TAU * i / pipe_segments
        ring.append(vertex((
            drain_x + radius * cos(a),
            y + radius * sin(a) * cos(angle),
            z - radius * sin(a) * sin(angle),
        )))

    pipe_rings.append(ring)
    pipe_mats.append(material)


def bend_center(a):
    return (
        drain_y - bend_radius * (1.0 - cos(a)),
        bend_start_z - bend_radius * sin(a),
    )


def pipe_end_ring(length, radius, material):
    y, z = bend_center(bend_angle)
    pipe_ring(
        y - length * sin(bend_angle),
        z - length * cos(bend_angle),
        bend_angle, radius, material
    )


for radius, z, mat in (
    (0.0370, 0.8239, TURNED),
    (0.0370, 0.8251, TURNED),
    (0.0347, 0.8264, TURNED),
    (0.0290, 0.8264, TURNED),
    (0.0260, 0.8250, TURNED),
    (0.0240, 0.8210, DRAIN),
):
    pipe_ring(drain_y, z, 0.0, radius, mat)

for j in range(5):
    a = bend_angle * j / 4.0
    y, z = bend_center(a)
    pipe_ring(y, z, a, 0.0240, DRAIN)

pipe_end_ring(0.0247, 0.0240, DRAIN)
pipe_end_ring(0.0260, 0.0249, TURNED)
pipe_end_ring(0.0260, 0.0263, TURNED)
pipe_end_ring(0.0248, 0.0271, TURNED)

# Rolled hose-retention bead.
pipe_end_ring(0.0215, 0.0271, TURNED)
pipe_end_ring(0.0198, 0.0290, TURNED)
pipe_end_ring(0.0172, 0.0290, TURNED)
pipe_end_ring(0.0153, 0.0270, STEEL_Z)

for j in reversed(range(5)):
    a = bend_angle * j / 4.0
    y, z = bend_center(a)
    pipe_ring(y, z, a, 0.0270, STEEL_Z)

for radius, z, mat in (
    (0.0270, 0.8145, WELD),
    (0.0290, 0.8175, WELD),
    (0.0325, 0.8194, WELD),
    (0.0325, 0.8209, TURNED),
    (0.0259, 0.8209, TURNED),
    (0.0259, 0.8239, TURNED),
):
    pipe_ring(drain_y, z, 0.0, radius, mat)

skin(
    pipe_rings, STEEL_Z, close=True, caps=False,
    strip_mats=pipe_mats
)

cylinder_between(
    (drain_x - 0.0250, drain_y, 0.8130),
    (drain_x + 0.0250, drain_y, 0.8130),
    0.0018, 8, TURNED
)
cylinder_between(
    (drain_x, drain_y - 0.0250, 0.8100),
    (drain_x, drain_y + 0.0250, 0.8100),
    0.0018, 8, TURNED
)


# ---------------------------------------------------------------------------
# Tubular legs, socket welds, exposed adjusters and rubber feet
# ---------------------------------------------------------------------------

leg_x = 0.3260
leg_y = 0.2500
leg_radius = 0.0250

for sx in (-1, 1):
    for sy in (-1, 1):
        x = sx * leg_x
        y = sy * leg_y

        leg_profile = [
            (0.0245, 0.0810),
            (0.0270, 0.0830),
            (0.0270, 0.1030),
            (0.0262, 0.1050),
            (0.0250, 0.1060),
            (0.0250, 0.7450),
            (0.0260, 0.7470),
            (0.0294, 0.7490),
            (0.0310, 0.7515),
            (0.0310, 0.8030),
            (0.0322, 0.8058),
            (0.0350, 0.8080),
            (0.0360, 0.8105),
        ]
        leg_strips = [
            TURNED, TURNED, TURNED, WELD,
            STEEL_Z,
            WELD, WELD, WELD,
            STEEL_Z,
            WELD, WELD, WELD,
        ]
        lathe(
            x, y, leg_profile, 20, STEEL_Z,
            leg_strips, (TURNED, WELD)
        )

        foot_profile = [
            (0.0370, 0.0000),
            (0.0400, 0.0021),
            (0.0400, 0.0082),
            (0.0385, 0.0100),
            (0.0393, 0.0116),
            (0.0385, 0.0150),
            (0.0335, 0.0185),
            (0.0190, 0.0230),
            (0.0145, 0.0275),
            (0.0130, 0.0340),
        ]
        foot_strips = [
            RUBBER, RUBBER, RUBBER,
            TURNED, TURNED, TURNED,
            TURNED, TURNED, TURNED,
        ]
        lathe(
            x, y, foot_profile, 18, TURNED,
            foot_strips, (RUBBER, TURNED)
        )

        thread_profile = [(0.0092, 0.0310)]

        for i in range(6):
            z = 0.0340 + i * 0.00515
            thread_profile.extend([
                (0.01075, z),
                (0.00915, z + 0.0027),
            ])

        thread_profile.append((0.0093, 0.0720))
        thread_strips = [
            TURNED if i % 2 == 0 else DRAIN
            for i in range(len(thread_profile) - 1)
        ]
        lathe(
            x, y, thread_profile, 12, TURNED, thread_strips
        )

        lathe(
            x, y,
            [
                (0.0163, 0.0650),
                (0.0190, 0.0670),
                (0.0190, 0.0788),
                (0.0165, 0.0813),
            ],
            6, TURNED,
            [TURNED, STEEL_Z, TURNED],
            phase=random.uniform(0.0, PI / 3.0)
        )


# ---------------------------------------------------------------------------
# Coped tubular stretchers and rear X brace
# ---------------------------------------------------------------------------

vertical = Vector((0.0, 0.0, 1.0))


def coped_tube(p, q, radius, host_a, host_b, mat, segments=12):
    p, q = Vector(p), Vector(q)
    direction, u, v = basis(q - p)

    def end_rings(center, inward, host):
        host_axis = Vector(host[0]).normalized()
        host_radius = host[1]
        d = inward - host_axis * inward.dot(host_axis)
        aa = d.dot(d)
        result = []

        for extra_r, extension in (
            (0.0000, -0.0026),
            (0.0027, -0.0006),
            (0.0019, 0.0016),
            (0.0000, 0.0042),
        ):
            ring = []

            for i in range(segments):
                a = TAU * i / segments
                radial = (radius + extra_r) * (
                    u * cos(a) + v * sin(a)
                )
                projected = radial - host_axis * radial.dot(host_axis)
                bb = projected.dot(d)
                cc = projected.dot(projected) - host_radius ** 2
                disc = max(0.0, bb * bb - aa * cc)
                t = (-bb + math.sqrt(disc)) / aa

                ring.append(vertex(
                    center + radial + inward * (t + extension)
                ))

            result.append(ring)

        return result

    start = end_rings(p, direction, host_a)
    end = end_rings(q, -direction, host_b)
    rings = start + list(reversed(end))

    skin(
        rings, mat,
        strip_mats=[WELD, WELD, WELD, mat, WELD, WELD, WELD],
        cap_mats=(WELD, WELD)
    )


leg_host = (vertical, leg_radius)

for sx in (-1, 1):
    x = sx * leg_x
    coped_tube(
        (x, -leg_y, 0.2320),
        (x, leg_y, 0.2320),
        0.0175, leg_host, leg_host, STEEL_Y
    )

coped_tube(
    (-leg_x, leg_y, 0.1940),
    (leg_x, leg_y, 0.1940),
    0.0170, leg_host, leg_host, STEEL_X
)

p0 = Vector((-leg_x, leg_y, 0.2560))
p1 = Vector((leg_x, leg_y, 0.7110))
p2 = Vector((leg_x, leg_y, 0.2560))
p3 = Vector((-leg_x, leg_y, 0.7110))
cross_center = (p0 + p1) * 0.5
diagonal_host = ((p1 - p0).normalized(), 0.0175)

coped_tube(
    p0, p1, 0.0175, leg_host, leg_host, STEEL_X
)
coped_tube(
    p2, cross_center, 0.0145,
    leg_host, diagonal_host, STEEL_X
)
coped_tube(
    cross_center, p3, 0.0145,
    diagonal_host, leg_host, STEEL_X
)


# ---------------------------------------------------------------------------
# Thin, convex fish scales left in the board corners
# ---------------------------------------------------------------------------

def scale_flake(x, y, length, width, angle, mat):
    lower = []
    upper = []
    count = 8
    ca, sa = cos(angle), sin(angle)
    crown = random.uniform(0.00013, 0.00029)
    thickness = random.uniform(0.00012, 0.00019)

    # A slight embed keeps the underside in contact with the board.
    bottom_z = 0.899975

    for i in range(count):
        a = TAU * i / count
        variation = random.uniform(0.93, 1.065)
        local_x = 0.5 * length * cos(a) * variation
        local_y = 0.5 * width * sin(a) * (1.0 + 0.20 * cos(a))
        local_y *= variation

        px = x + ca * local_x - sa * local_y
        py = y + sa * local_x + ca * local_y

        lower.append(vertex((px, py, bottom_z)))
        upper.append(vertex((px, py, bottom_z + thickness)))

    center = vertex((
        x + ca * length * 0.09,
        y + sa * length * 0.09,
        bottom_z + thickness + crown
    ))

    face(reversed(lower), mat)
    bridge(lower, upper, mat)

    for i in range(count):
        face((upper[i], upper[(i + 1) % count], center), mat)


clusters = [
    (-0.349, 0.356, 0.014, 0.012, 7),
    (0.350, 0.354, 0.012, 0.014, 5),
    (-0.346, -0.275, 0.015, 0.010, 4),
    (0.350, -0.273, 0.012, 0.011, 4),
    (0.312, 0.362, 0.014, 0.006, 3),
]

for cx, cy, spread_x, spread_y, count in clusters:
    for i in range(count):
        x = cx + random.uniform(-spread_x, spread_x)
        y = cy + random.uniform(-spread_y, spread_y)

        x = max(-0.3595, min(0.3595, x))
        y = max(-0.2860, min(0.3670, y))

        length = random.uniform(0.0057, 0.0108)
        width = length * random.uniform(0.56, 0.83)
        angle = random.uniform(0.0, TAU)
        mat = SCALE_A if random.random() < 0.68 else SCALE_B

        scale_flake(x, y, length, width, angle, mat)


# ---------------------------------------------------------------------------
# Single mesh assembly and validation
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("SortingTable")
mesh.from_pydata(verts, [], faces)

for material in materials:
    mesh.materials.append(material)

for polygon, material_index in zip(mesh.polygons, face_materials):
    polygon.material_index = material_index

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# All fabricated components have closed surfaces.
assert all(e.is_manifold for e in bm.edges), (
    "SortingTable contains an open boundary"
)

sharp_angle = math.radians(49.0)

for f in bm.faces:
    f.smooth = True

for e in bm.edges:
    e.smooth = e.calc_face_angle(PI) < sharp_angle

bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("SortingTable", mesh)
bpy.context.scene.collection.objects.link(obj)

weighted = obj.modifiers.new(
    "Area weighted fabrication normals", 'WEIGHTED_NORMAL'
)
weighted.mode = 'FACE_AREA_WITH_ANGLE'
weighted.weight = 45
weighted.keep_sharp = True

obj.location = (0.0, 0.0, 0.0)

mesh.calc_loop_triangles()
triangle_count = len(mesh.loop_triangles)

assert triangle_count <= 12000, (
    "SortingTable exceeds triangle budget: %d" % triangle_count
)

bounds_min = [
    min(v.co[i] for v in mesh.vertices) for i in range(3)
]
bounds_max = [
    max(v.co[i] for v in mesh.vertices) for i in range(3)
]

assert abs(bounds_min[0] + 0.395) < 0.00001
assert abs(bounds_max[0] - 0.395) < 0.00001
assert abs(bounds_min[1] + 0.390) < 0.00001
assert abs(bounds_max[1] - 0.390) < 0.00001
assert abs(bounds_min[2]) < 0.00001
assert abs(bounds_max[2] - 1.000) < 0.00001

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
