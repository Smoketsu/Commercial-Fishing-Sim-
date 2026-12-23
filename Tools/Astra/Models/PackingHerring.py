import bpy
import bmesh
import math
import random
from mathutils import Vector

# PackingHerring
# 260 mm Atlantic herring resting on its right flank.
# Construction coordinates are millimetres.
# Final coordinates are metres, with the origin at ground level.
#
# One closed mesh, one material and one Principled BSDF.
# No UV unwrap is performed. Explicit seam boundaries divide the long body
# into more compact charts for downstream texture packing. BakeAreaWeight
# records the desired relative texture density of each visible region.
# Final atlas occupancy depends on the downstream unwrap and packing pass.

random.seed(763198)
rng = random.Random(763198)

pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gaussian(x, width):
    return exp(-((x / width) ** 2))


def interpolate(table, x, column):
    if x <= table[0][0]:
        return table[0][column]

    if x >= table[-1][0]:
        return table[-1][column]

    for i in range(len(table) - 1):
        if x <= table[i + 1][0]:
            break

    a = table[i]
    b = table[i + 1]
    h = b[0] - a[0]
    t = (x - a[0]) / h

    def slope(j):
        if j == 0:
            return (
                (table[1][column] - table[0][column]) /
                (table[1][0] - table[0][0])
            )

        if j == len(table) - 1:
            return (
                (table[j][column] - table[j - 1][column]) /
                (table[j][0] - table[j - 1][0])
            )

        p, q, r = table[j - 1], table[j], table[j + 1]

        h0 = q[0] - p[0]
        h1 = r[0] - q[0]

        d0 = (q[column] - p[column]) / h0
        d1 = (r[column] - q[column]) / h1

        if d0 * d1 <= 0.0:
            return 0.0

        w0 = 2.0 * h1 + h0
        w1 = h1 + 2.0 * h0

        return (w0 + w1) / (w0 / d0 + w1 / d1)

    t2 = t * t
    t3 = t2 * t

    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * a[column] +
        (t3 - 2.0 * t2 + t) * h * slope(i) +
        (-2.0 * t3 + 3.0 * t2) * b[column] +
        (t3 - t2) * h * slope(i + 1)
    )


# ---------------------------------------------------------------------------
# Material node helpers
# ---------------------------------------------------------------------------

class Shader:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links

        self.nodes.clear()

        self.depth = {}
        self.rows = {}

        self.bsdf = self.nodes.new("ShaderNodeBsdfPrincipled")
        self.output = self.nodes.new("ShaderNodeOutputMaterial")

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"]
        )

    def connect(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)

        elif isinstance(value, (int, float)) and socket.type == 'RGBA':
            socket.default_value = (value, value, value, 1.0)

        elif isinstance(value, (int, float)) and socket.type == 'VECTOR':
            socket.default_value = (value, value, value)

        else:
            socket.default_value = value

    def arrange(self, node, *sources):
        depth = 0

        for source in sources:
            if isinstance(source, bpy.types.NodeSocket):
                depth = max(
                    depth,
                    self.depth.get(source.node.name, 0) + 1
                )

        row = self.rows.get(depth, 0)
        self.rows[depth] = row + 1

        node.location = (depth * 215.0, -row * 245.0)
        self.depth[node.name] = depth

        return node

    def attr(self, name, scalar=False):
        node = self.nodes.new("ShaderNodeAttribute")
        node.attribute_name = name
        node.label = name
        self.arrange(node)

        return node.outputs["Fac"] if scalar else node.outputs["Vector"]

    def split(self, vector):
        node = self.nodes.new("ShaderNodeSeparateXYZ")
        self.connect(vector, node.inputs[0])
        self.arrange(node, vector)

        return tuple(node.outputs[i] for i in range(3))

    def vector(self, x, y, z):
        node = self.nodes.new("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.connect(value, node.inputs[i])

        self.arrange(node, x, y, z)
        return node.outputs[0]

    def math(self, operation, a, b=None, c=None, saturate=False):
        node = self.nodes.new("ShaderNodeMath")
        node.operation = operation
        node.use_clamp = saturate

        self.connect(a, node.inputs[0])

        if b is not None:
            self.connect(b, node.inputs[1])

        if c is not None:
            self.connect(c, node.inputs[2])

        self.arrange(node, a, b, c)
        return node.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def div(self, a, b):
        return self.math("DIVIDE", a, b)

    def mad(self, a, b, c, sat=False):
        return self.math("MULTIPLY_ADD", a, b, c, sat)

    def inv(self, value):
        return self.sub(1.0, value)

    def absolute(self, value):
        return self.math("ABSOLUTE", value)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def floor(self, value):
        return self.math("FLOOR", value)

    def fract(self, value):
        return self.math("FRACT", value)

    def root(self, value):
        return self.math("SQRT", value)

    def sine(self, value):
        return self.math("SINE", value)

    def remap(self, value, a, b):
        return self.mad(value, 1.0 / (b - a), -a / (b - a), True)

    def soft(self, value, a, b):
        node = self.nodes.new("ShaderNodeMapRange")
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True

        self.connect(value, node.inputs[0])
        self.connect(a, node.inputs[1])
        self.connect(b, node.inputs[2])

        node.inputs[3].default_value = 0.0
        node.inputs[4].default_value = 1.0

        self.arrange(node, value, a, b)
        return node.outputs[0]

    def scalar_mix(self, factor, a, b):
        return self.add(a, self.mul(factor, self.sub(b, a)))

    def distance2(self, x, y):
        return self.add(self.mul(x, x), self.mul(y, y))

    def noise(self, vector, scale, detail=3.0,
              roughness=0.55, distortion=0.0):
        node = self.nodes.new("ShaderNodeTexNoise")
        node.noise_dimensions = '3D'

        self.connect(vector, node.inputs["Vector"])

        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness

        if "Distortion" in node.inputs:
            node.inputs["Distortion"].default_value = distortion

        self.arrange(node, vector)
        return node.outputs["Fac"]

    def white(self, vector):
        node = self.nodes.new("ShaderNodeTexWhiteNoise")
        node.noise_dimensions = '3D'

        self.connect(vector, node.inputs["Vector"])
        self.arrange(node, vector)

        return node.outputs["Value"]

    def ramp(self, value, stops):
        node = self.nodes.new("ShaderNodeValToRGB")
        ramp = node.color_ramp
        ramp.interpolation = 'EASE'

        def rgba(color):
            if isinstance(color, (float, int)):
                return (color, color, color, 1.0)

            return (color[0], color[1], color[2], 1.0)

        ramp.elements[0].position = stops[0][0]
        ramp.elements[0].color = rgba(stops[0][1])
        ramp.elements[1].position = stops[-1][0]
        ramp.elements[1].color = rgba(stops[-1][1])

        for position, color in stops[1:-1]:
            element = ramp.elements.new(position)
            element.color = rgba(color)

        self.connect(value, node.inputs[0])
        self.arrange(node, value)

        return node.outputs[0]

    def mix(self, factor, a, b, mode='MIX'):
        node = self.nodes.new("ShaderNodeMix")
        node.data_type = 'RGBA'
        node.blend_type = mode
        node.clamp_factor = True
        node.clamp_result = False

        self.connect(factor, node.inputs[0])
        self.connect(a, node.inputs[6])
        self.connect(b, node.inputs[7])

        self.arrange(node, factor, a, b)

        return node.outputs[2]

    def tint(self, color, multiplier):
        return self.mix(1.0, color, multiplier, 'MULTIPLY')

    def bump(self, height, distance, strength):
        node = self.nodes.new("ShaderNodeBump")

        node.inputs["Strength"].default_value = strength
        node.inputs["Distance"].default_value = distance

        self.connect(height, node.inputs["Height"])
        self.arrange(node, height)

        return node.outputs["Normal"]

    def finish(self, color, metal, rough, normal):
        self.connect(color, self.bsdf.inputs["Base Color"])
        self.connect(metal, self.bsdf.inputs["Metallic"])
        self.connect(rough, self.bsdf.inputs["Roughness"])
        self.connect(normal, self.bsdf.inputs["Normal"])

        depth = max(self.depth.values(), default=0) + 1

        self.bsdf.location = (depth * 215.0, 0.0)
        self.output.location = ((depth + 2) * 215.0, 0.0)

        self.material.diffuse_color = (0.512, 0.627, 0.649, 1.0)

        return self.material


def silver_palette(s, pigment):
    return s.ramp(pigment, [
        (0.000, (0.004, 0.019, 0.034)),
        (0.055, (0.007, 0.037, 0.058)),
        (0.124, (0.014, 0.079, 0.101)),
        (0.191, (0.032, 0.143, 0.158)),
        (0.266, (0.099, 0.249, 0.277)),
        (0.348, (0.279, 0.442, 0.485)),
        (0.432, (0.514, 0.626, 0.662)),
        (0.520, (0.692, 0.706, 0.724)),
        (0.609, (0.777, 0.698, 0.706)),
        (0.707, (0.788, 0.803, 0.796)),
        (0.855, (0.850, 0.869, 0.850)),
        (1.000, (0.789, 0.818, 0.801)),
    ])


def make_material():
    s = Shader("PackingHerring | Atlantic wet silver")

    position = s.attr("AnatomicalPosition")
    x, y, z = s.split(position)

    length, lateral, arc = s.split(s.attr("SkinField"))
    crease, pearl, scales = s.split(s.attr("SkinRelief"))
    gap, cheek, orbital = s.split(s.attr("SkinDetail"))

    eye_x, eye_y, eye_side = s.split(s.attr("EyeField"))

    ray, span, fraction = s.split(s.attr("FinField"))
    pale, integration, fin_lateral = s.split(s.attr("FinRoot"))
    tail, fold, fin_seed = s.split(s.attr("FinDetail"))
    paired, contact, fin_edge = s.split(s.attr("FinContact"))

    surface = s.attr("SurfaceType", True)
    eye_mask = s.math("COMPARE", surface, 1.0, 0.1)
    fin_mask = s.math("COMPARE", surface, 2.0, 0.1)

    broad = s.noise(position, 0.055, 3.7, 0.57, 0.23)
    middle = s.noise(position, 0.171, 3.1, 0.54, 0.16)
    fine = s.noise(position, 2.28, 2.3, 0.54)
    slime = s.noise(position, 0.58, 3.4, 0.55, 0.29)

    # Continuous countershading from the crown to the caudal peduncle.
    pigment_variation = s.add(
        s.mad(broad, 0.153, -0.0765),
        s.mad(middle, 0.048, -0.024)
    )

    transition = s.add(
        0.52,
        s.mul(0.48, s.inv(s.soft(lateral, 0.46, 0.83)))
    )

    pigment = s.add(
        lateral,
        s.mul(pigment_variation, transition)
    )

    skin_color = silver_palette(s, pigment)

    flank = s.mul(
        s.soft(lateral, 0.155, 0.435),
        s.inv(s.soft(lateral, 0.727, 0.998))
    )

    nacre = s.ramp(broad, [
        (0.080, (0.742, 0.878, 0.986)),
        (0.284, (0.817, 0.941, 0.992)),
        (0.458, (0.969, 0.988, 0.998)),
        (0.608, (1.000, 0.873, 0.879)),
        (0.748, (1.000, 0.821, 0.834)),
        (0.930, (0.949, 0.934, 0.875)),
    ])

    skin_color = s.mix(
        s.mad(flank, 0.54, 0.115),
        skin_color, nacre, 'MULTIPLY'
    )

    skin_color = s.tint(skin_color, s.mad(broad, 0.172, 0.914))
    skin_color = s.tint(skin_color, s.mad(middle, 0.093, 0.9535))

    # Cycloid scale fields with irregularly eroded patches.
    warp_a = s.noise(position, 0.102, 2.7, 0.56)
    warp_b = s.noise(position, 0.145, 2.2, 0.54)

    u = s.add(
        s.mul(length, 0.286),
        s.mad(warp_a, 0.492, -0.246)
    )

    v = s.add(
        s.mul(arc, 0.196),
        s.mad(warp_b, 0.405, -0.2025)
    )

    def abrasion(cx, cy, rx, ry):
        dx = s.mul(s.sub(x, cx), 1.0 / rx)
        dy = s.mul(s.sub(y, cy), 1.0 / ry)

        distance = s.distance2(dx, dy)

        return s.inv(
            s.soft(
                s.add(distance, s.mad(middle, 0.71, -0.355)),
                0.14, 1.23
            )
        )

    patches = s.maximum(
        s.maximum(
            abrasion(4.2, 78.5, 6.8, 8.1),
            abrasion(-9.8, 131.8, 5.6, 6.9)
        ),
        s.maximum(
            abrasion(8.3, 165.1, 4.3, 7.3),
            abrasion(0.6, 104.5, 4.5, 4.8)
        )
    )

    def scale_layer(offset):
        row = s.add(v, offset)

        d = s.absolute(
            s.mad(s.fract(row), 2.0, -1.0)
        )

        curvature = s.mad(warp_b, 0.075, 0.445)
        bend = s.mul(s.mul(d, d), curvature)

        phase = s.add(s.add(u, offset), bend)
        f = s.fract(phase)

        cell = s.vector(
            s.floor(phase),
            s.floor(row),
            31.52 + 17.0 * offset
        )

        variation = s.white(cell)

        envelope = s.inv(s.soft(d, 0.46, 0.985))
        rim_envelope = s.inv(s.soft(d, 0.59, 1.0))

        relief = s.ramp(f, [
            (0.000, 0.051),
            (0.072, 0.085),
            (0.215, 0.138),
            (0.540, 0.245),
            (0.745, 0.420),
            (0.875, 0.725),
            (0.948, 0.975),
            (0.980, 0.768),
            (1.000, 0.051),
        ])

        threshold = s.mad(patches, -0.70, 0.993)

        missing = s.soft(
            s.sub(variation, threshold), -0.014, 0.014
        )

        pocket = s.mul(
            missing,
            s.mul(
                s.inv(s.soft(d, 0.38, 0.96)),
                s.mul(
                    s.soft(f, 0.015, 0.17),
                    s.inv(s.soft(f, 0.76, 0.995))
                )
            )
        )

        height = s.mul(
            rim_envelope,
            s.mul(relief, s.inv(missing))
        )

        sheen = s.mul(
            s.mul(envelope, s.inv(missing)),
            s.mad(variation, 0.155, -0.0775)
        )

        return height, pocket, sheen

    h0, p0, g0 = scale_layer(0.0)
    h1, p1, g1 = scale_layer(0.5)

    scale_mask = s.mul(scales, s.mad(flank, 0.27, 0.73))

    scale_height = s.mul(s.add(h0, h1), scale_mask)
    pocket = s.mul(scales, s.maximum(p0, p1))
    sheen = s.mul(scales, s.add(g0, g1))

    skin_color = s.tint(skin_color, s.add(1.0, sheen))

    exposed = s.tint(
        skin_color,
        (0.693, 0.793, 0.840, 1.0)
    )

    skin_color = s.mix(
        s.mul(pocket, 0.85),
        skin_color, exposed
    )

    # Reflective cheek tissue shares the dorsal skin colour.
    head = s.inv(s.soft(length, 39.5, 62.0))
    head_silver = s.mul(head, s.soft(lateral, 0.225, 0.555))

    cheek_tone = s.ramp(pigment, [
        (0.000, (0.008, 0.027, 0.040)),
        (0.125, (0.019, 0.067, 0.086)),
        (0.248, (0.072, 0.174, 0.185)),
        (0.363, (0.203, 0.330, 0.345)),
        (0.475, (0.408, 0.517, 0.520)),
        (0.585, (0.577, 0.634, 0.617)),
        (0.720, (0.715, 0.745, 0.719)),
        (0.880, (0.812, 0.831, 0.798)),
        (1.000, (0.758, 0.789, 0.768)),
    ])

    cheek_tone = s.tint(
        cheek_tone, s.mad(broad, 0.235, 0.8825)
    )

    skin_color = s.mix(
        s.mul(head_silver, 0.72),
        skin_color, cheek_tone
    )

    plate = s.ramp(middle, [
        (0.080, (0.419, 0.567, 0.591)),
        (0.315, (0.581, 0.690, 0.686)),
        (0.512, (0.789, 0.814, 0.780)),
        (0.717, (0.863, 0.795, 0.723)),
        (0.940, (0.731, 0.807, 0.789)),
    ])

    plate_mask = s.mul(pearl, s.soft(lateral, 0.20, 0.455))

    skin_color = s.mix(
        s.mul(plate_mask, 0.52),
        skin_color, plate
    )

    skin_color = s.tint(
        skin_color,
        s.mad(cheek, -0.145, 1.0)
    )

    # Olfactory pores, ahead of the eye.
    nares_a = s.distance2(
        s.mul(s.add(x, 5.30), 1.85),
        s.mul(s.sub(y, 10.65), 1.10)
    )

    nares_b = s.distance2(
        s.mul(s.add(x, 5.66), 2.35),
        s.mul(s.sub(y, 12.40), 1.76)
    )

    nostril = s.inv(
        s.soft(s.minimum(nares_a, nares_b), 0.08, 1.12)
    )

    skin_color = s.tint(
        skin_color, s.mad(nostril, -0.47, 1.0)
    )

    # Short ascending closed mouth with a thin upper maxillary edge.
    mouth_x = s.mad(s.sub(y, 2.72), 0.782, -3.73)
    mouth_x = s.sub(
        mouth_x,
        s.mul(0.095, s.soft(y, 11.0, 14.6))
    )

    mouth_distance = s.sub(x, mouth_x)

    mouth_extent = s.mul(
        s.soft(y, 2.44, 3.61),
        s.inv(s.soft(y, 13.25, 15.12))
    )

    mouth = s.mul(
        mouth_extent,
        s.inv(s.soft(s.absolute(mouth_distance), 0.045, 0.335))
    )

    upper_bone = s.mul(
        mouth_extent,
        s.inv(
            s.soft(
                s.absolute(s.add(mouth_distance, 0.59)),
                0.085, 0.47
            )
        )
    )

    skin_color = s.mix(
        s.mul(upper_bone, 0.38),
        skin_color, (0.655, 0.709, 0.650, 1.0)
    )

    skin_color = s.mix(
        s.mul(mouth, 0.62),
        skin_color, (0.033, 0.038, 0.035, 1.0)
    )

    # The opercular shadow is strongest inside the undercut.
    shade = s.mul(
        crease,
        s.mad(middle, 0.34, 0.83)
    )

    shadow = s.ramp(shade, [
        (0.000, 1.000),
        (0.160, 0.935),
        (0.390, 0.770),
        (0.650, 0.514),
        (0.860, 0.260),
        (1.000, 0.098),
    ])

    skin_color = s.tint(skin_color, shadow)

    gill_flesh = s.ramp(broad, [
        (0.060, (0.044, 0.019, 0.019)),
        (0.355, (0.085, 0.033, 0.030)),
        (0.567, (0.125, 0.050, 0.044)),
        (0.840, (0.155, 0.067, 0.058)),
        (1.000, (0.114, 0.046, 0.042)),
    ])

    skin_color = s.mix(
        s.mul(gap, 0.61),
        skin_color, gill_flesh
    )

    skin_color = s.tint(
        skin_color,
        s.mad(orbital, -0.108, 1.0)
    )

    skin_metal = s.add(0.486, s.mul(flank, 0.257))
    skin_metal = s.add(skin_metal, s.mul(plate_mask, 0.127))
    skin_metal = s.add(skin_metal, s.mul(sheen, 0.56))
    skin_metal = s.sub(skin_metal, s.mul(crease, 0.31))
    skin_metal = s.sub(skin_metal, s.mul(gap, 0.18))
    skin_metal = s.sub(skin_metal, s.mul(pocket, 0.369))
    skin_metal = s.add(skin_metal, s.mad(middle, 0.075, -0.0375))
    skin_metal = s.maximum(0.045, s.minimum(0.91, skin_metal))

    skin_rough = s.mad(broad, 0.076, 0.137)
    skin_rough = s.add(skin_rough, s.mad(slime, 0.071, -0.0355))
    skin_rough = s.sub(skin_rough, s.mul(sheen, 0.122))
    skin_rough = s.add(skin_rough, s.mul(pocket, 0.151))
    skin_rough = s.add(skin_rough, s.mul(crease, 0.071))
    skin_rough = s.maximum(skin_rough, 0.095)

    skin_height = s.sub(scale_height, s.mul(pocket, 0.57))
    skin_height = s.add(skin_height, s.mul(fine, 0.047))
    skin_height = s.add(skin_height, s.mul(slime, 0.083))
    skin_height = s.sub(skin_height, s.mul(nostril, 0.82))
    skin_height = s.sub(skin_height, s.mul(cheek, 0.105))
    skin_height = s.sub(skin_height, s.mul(mouth, 0.32))
    skin_height = s.add(skin_height, s.mul(upper_bone, 0.13))

    # -----------------------------------------------------------------------
    # Clear eye with a smooth pupil, thin irregular silver-gold iris and lid
    # -----------------------------------------------------------------------

    radius = s.root(s.distance2(eye_x, eye_y))
    safe_radius = s.maximum(radius, 0.025)

    radial = s.vector(
        s.div(eye_x, safe_radius),
        s.div(eye_y, safe_radius),
        s.mul(radius, 0.28)
    )

    iris_wash = s.noise(radial, 1.84, 2.0, 0.47, 0.025)
    iris_fibres = s.noise(radial, 11.2, 1.65, 0.44)
    iris_grain = s.noise(radial, 21.0, 1.25, 0.42)

    pupil = s.inv(s.soft(radius, 0.596, 0.615))

    iris_outer_radius = s.add(
        radius,
        s.mad(iris_wash, 0.017, -0.0085)
    )

    iris_outer = s.inv(s.soft(iris_outer_radius, 0.813, 0.839))
    iris_mask = s.mul(iris_outer, s.inv(pupil))

    iris = s.ramp(iris_wash, [
        (0.050, (0.170, 0.202, 0.167)),
        (0.240, (0.319, 0.350, 0.281)),
        (0.410, (0.542, 0.557, 0.434)),
        (0.560, (0.764, 0.737, 0.544)),
        (0.710, (0.865, 0.813, 0.605)),
        (0.900, (0.910, 0.891, 0.751)),
    ])

    iris = s.tint(iris, s.mad(iris_fibres, 0.171, 0.9145))
    iris = s.tint(iris, s.mad(iris_grain, 0.071, 0.9645))

    dorsal_iris = s.inv(s.soft(eye_x, -0.70, 0.33))

    iris = s.mix(
        s.mul(dorsal_iris, 0.83),
        iris, (0.219, 0.374, 0.417, 1.0), 'MULTIPLY'
    )

    inner_iris = s.inv(
        s.soft(s.absolute(s.sub(radius, 0.631)), 0.0, 0.037)
    )

    iris = s.tint(iris, s.mad(inner_iris, 0.111, 1.0))

    eye_margin = s.ramp(radius, [
        (0.000, (0.0030, 0.0050, 0.0060)),
        (0.750, (0.0090, 0.0160, 0.0170)),
        (0.817, (0.0210, 0.0380, 0.0380)),
        (0.859, (0.0600, 0.0970, 0.0960)),
        (0.910, (0.1570, 0.2260, 0.2190)),
        (0.960, (0.2640, 0.3540, 0.3370)),
        (1.000, (0.3460, 0.4390, 0.4120)),
    ])

    eye_color = s.mix(iris_mask, eye_margin, iris)

    pupil_color = s.ramp(radius, [
        (0.000, (0.0023, 0.0045, 0.0061)),
        (0.420, (0.0030, 0.0054, 0.0073)),
        (0.605, (0.0051, 0.0085, 0.0108)),
        (1.000, (0.0051, 0.0085, 0.0108)),
    ])

    eye_color = s.mix(pupil, eye_color, pupil_color)

    lid = s.soft(radius, 0.873, 1.005)
    eye_color = s.mix(lid, eye_color, skin_color)

    eye_metal = s.add(
        s.mul(iris_mask, 0.83),
        s.mul(s.soft(radius, 0.838, 0.923), 0.125)
    )

    eye_metal = s.scalar_mix(lid, eye_metal, skin_metal)

    eye_rough = s.add(0.055, s.mul(broad, 0.019))
    eye_rough = s.add(eye_rough, s.mul(iris_mask, 0.012))
    eye_rough = s.scalar_mix(lid, eye_rough, skin_rough)

    eye_height = s.mul(lid, s.mul(skin_height, 0.35))

    # -----------------------------------------------------------------------
    # Continuous ray coordinates with bifurcating distal rays
    # -----------------------------------------------------------------------

    ray_coordinates = s.vector(
        s.mul(ray, 0.59),
        s.mul(span, 0.15),
        fin_seed
    )

    ray_variation = s.noise(
        ray_coordinates, 1.0, 1.5, 0.42
    )

    ray_wander = s.noise(
        s.vector(
            s.mul(ray, 0.32),
            s.mul(span, 0.82),
            fin_seed
        ),
        1.0, 1.5, 0.43
    )

    phase = s.add(
        ray,
        s.mul(
            s.mad(ray_wander, 0.119, -0.0595),
            span
        )
    )

    signed_phase = s.sub(
        s.fract(s.add(phase, 0.5)),
        0.5
    )

    distance_to_ray = s.absolute(signed_phase)

    fork_start = s.mad(ray_variation, 0.22, 0.405)

    fork_amount = s.soft(
        s.sub(span, fork_start), 0.0, 0.385
    )

    fork_spacing = s.mul(
        fork_amount,
        s.mad(ray_variation, 0.077, 0.137)
    )

    branch_distance = s.absolute(
        s.sub(distance_to_ray, fork_spacing)
    )

    ray_width = s.mul(
        s.mad(span, -0.048, 0.104),
        s.mad(ray_variation, 0.37, 0.815)
    )

    ray_profile = s.inv(
        s.soft(
            s.div(branch_distance, ray_width),
            0.045, 1.59
        )
    )

    ray_soft = s.inv(
        s.soft(
            s.div(branch_distance, ray_width),
            0.17, 3.15
        )
    )

    ray_visibility = s.add(
        0.30,
        s.mul(0.70, s.soft(span, 0.015, 0.34))
    )

    rays = s.mul(ray_profile, ray_visibility)

    ray_grain = s.noise(
        s.vector(
            s.mul(ray, 3.1),
            s.mul(span, 0.38),
            fin_seed
        ),
        1.0, 1.25, 0.40
    )

    fin_wash = s.noise(
        s.vector(
            s.mul(ray, 0.125),
            s.mul(span, 0.85),
            fin_seed
        ),
        1.0, 2.0, 0.46
    )

    milky_web = s.ramp(fin_wash, [
        (0.070, (0.303, 0.397, 0.415)),
        (0.275, (0.416, 0.504, 0.515)),
        (0.478, (0.531, 0.607, 0.611)),
        (0.650, (0.622, 0.682, 0.670)),
        (0.845, (0.705, 0.751, 0.727)),
        (1.000, (0.764, 0.795, 0.756)),
    ])

    light_web = s.ramp(fin_wash, [
        (0.050, (0.446, 0.529, 0.535)),
        (0.275, (0.541, 0.614, 0.614)),
        (0.480, (0.639, 0.693, 0.681)),
        (0.690, (0.727, 0.766, 0.735)),
        (0.910, (0.800, 0.820, 0.783)),
        (1.000, (0.826, 0.847, 0.808)),
    ])

    web = s.mix(pale, milky_web, light_web)

    caudal_web = s.ramp(fin_wash, [
        (0.080, (0.119, 0.176, 0.183)),
        (0.300, (0.193, 0.257, 0.258)),
        (0.515, (0.276, 0.343, 0.332)),
        (0.700, (0.369, 0.423, 0.403)),
        (0.920, (0.469, 0.504, 0.465)),
    ])

    web = s.mix(tail, web, caudal_web)

    # The flanks remain optically present through the folded paired fins.
    # Transmission is approximated in the retained opaque PBR channels.
    root_pigment = s.add(
        fin_lateral,
        s.add(
            s.mad(broad, 0.153, -0.0765),
            s.mad(middle, 0.048, -0.024)
        )
    )

    root_color = silver_palette(s, root_pigment)
    root_color = s.tint(root_color, s.mad(broad, 0.172, 0.914))
    root_color = s.tint(root_color, s.mad(middle, 0.093, 0.9535))

    root_color = s.mix(
        s.mul(s.soft(fin_lateral, 0.29, 0.59), 0.41),
        root_color, nacre, 'MULTIPLY'
    )

    transmitted = s.tint(
        root_color, (0.819, 0.876, 0.880, 1.0)
    )

    translucency = s.mul(
        paired,
        s.mul(contact, s.mad(fin_wash, 0.22, 0.30))
    )

    web = s.mix(translucency, web, transmitted)

    web = s.tint(web, s.mad(fold, 0.143, 0.9285))
    web = s.tint(web, s.mad(ray_grain, 0.028, 0.986))
    web = s.tint(web, s.mad(ray_variation, 0.075, 0.9625))

    bone = s.mix(
        pale,
        (0.739, 0.771, 0.694, 1.0),
        (0.858, 0.844, 0.744, 1.0)
    )

    bone = s.mix(
        tail,
        bone, (0.493, 0.547, 0.493, 1.0)
    )

    bone = s.tint(bone, s.mad(ray_variation, 0.192, 0.904))

    web = s.tint(web, s.mad(ray_soft, 0.068, 0.975))

    fin_color = s.mix(
        s.mul(rays, 0.79),
        web, bone
    )

    distal = s.soft(span, 0.755, 1.0)

    dusk = s.mul(
        distal,
        s.mad(ray_variation, 0.087, 0.073)
    )

    dusk = s.add(dusk, s.mul(fin_edge, 0.037))

    fin_color = s.tint(fin_color, s.inv(dusk))
    fin_color = s.mix(integration, fin_color, root_color)

    fin_height = s.add(
        s.mul(rays, 0.79),
        s.mul(ray_soft, 0.23)
    )

    fin_height = s.add(
        fin_height, s.mul(ray_grain, 0.019)
    )

    fin_height = s.mul(
        fin_height,
        s.inv(s.mul(integration, 0.86))
    )

    fin_metal = s.add(0.145, s.mul(rays, 0.226))
    fin_metal = s.add(fin_metal, s.mul(pale, 0.084))
    fin_metal = s.add(fin_metal, s.mul(translucency, 0.19))

    fin_metal = s.scalar_mix(
        integration,
        fin_metal,
        s.add(0.488, s.mul(fin_lateral, 0.137))
    )

    fin_rough = s.mad(fin_wash, 0.083, 0.158)
    fin_rough = s.add(fin_rough, s.mul(rays, 0.023))
    fin_rough = s.add(fin_rough, s.mul(distal, 0.021))
    fin_rough = s.sub(fin_rough, s.mul(integration, 0.024))

    color = s.mix(eye_mask, skin_color, eye_color)
    color = s.mix(fin_mask, color, fin_color)

    metallic = s.scalar_mix(eye_mask, skin_metal, eye_metal)
    metallic = s.scalar_mix(fin_mask, metallic, fin_metal)

    roughness = s.scalar_mix(eye_mask, skin_rough, eye_rough)
    roughness = s.scalar_mix(fin_mask, roughness, fin_rough)

    height = s.scalar_mix(eye_mask, skin_height, eye_height)
    height = s.scalar_mix(fin_mask, height, fin_height)

    normal = s.bump(height, 0.000119, 0.58)

    return s.finish(color, metallic, roughness, normal)


fish_material = make_material()


# ---------------------------------------------------------------------------
# Mesh buffers
# ---------------------------------------------------------------------------

vertices = []
skin_fields = []
skin_reliefs = []
skin_details = []
eye_fields = []
fin_fields = []
fin_roots = []
fin_details = []
fin_contacts = []

triangles = []
surface_types = []
smooth_faces = []
bake_regions = []

seam_edges = set()

ZERO = (0.0, 0.0, 0.0)


def vertex(x, y, z, skin=ZERO, relief=ZERO, detail=ZERO,
           eye=ZERO, fin=ZERO, root=ZERO, fin_detail=ZERO,
           fin_contact=ZERO):
    index = len(vertices)

    vertices.append(Vector((x, y, z)))

    skin_fields.append(tuple(skin))
    skin_reliefs.append(tuple(relief))
    skin_details.append(tuple(detail))
    eye_fields.append(tuple(eye))
    fin_fields.append(tuple(fin))
    fin_roots.append(tuple(root))
    fin_details.append(tuple(fin_detail))
    fin_contacts.append(tuple(fin_contact))

    return index


def triangle(a, b, c, surface=0, smooth_face=True, region=0):
    if a == b or b == c or c == a:
        raise RuntimeError("Repeated triangle vertex")

    triangles.append((a, b, c))
    surface_types.append(surface)
    smooth_faces.append(smooth_face)
    bake_regions.append(region)


def quad(a, b, c, d, surface=0, smooth_face=True,
         alternate=False, region=0):
    if alternate:
        triangle(a, b, d, surface, smooth_face, region)
        triangle(b, c, d, surface, smooth_face, region)

    else:
        triangle(a, b, c, surface, smooth_face, region)
        triangle(a, c, d, surface, smooth_face, region)


def seam(a, b):
    seam_edges.add((min(a, b), max(a, b)))


def seam_chain(indices, closed=False):
    for a, b in zip(indices[:-1], indices[1:]):
        seam(a, b)

    if closed:
        seam(indices[-1], indices[0])


def orient_component(first_face):
    reference = vertices[triangles[first_face][0]]
    volume = 0.0

    for a, b, c in triangles[first_face:]:
        volume += (vertices[a] - reference).dot(
            (vertices[b] - reference).cross(vertices[c] - reference)
        )

    if abs(volume) < 1.0e-10:
        raise RuntimeError("Component has no enclosed volume")

    if volume < 0.0:
        for i in range(first_face, len(triangles)):
            a, b, c = triangles[i]
            triangles[i] = (a, c, b)


# ---------------------------------------------------------------------------
# Anatomical stations
# ---------------------------------------------------------------------------

profile = [
    (0.00,  -3.48, -2.49,  0.79, 10.40),
    (0.38,  -3.97, -1.52,  2.06, 10.42),
    (1.18,  -4.21, -0.01,  3.04, 10.46),
    (2.12,  -4.29,  1.48,  3.48, 10.52),
    (2.72,  -4.37,  2.14,  3.66, 10.56),
    (3.04,  -4.77,  2.54,  3.82, 10.58),
    (3.46,  -5.91,  3.07,  4.08, 10.60),
    (4.65,  -6.96,  4.29,  4.52, 10.68),
    (6.80,  -8.37,  6.10,  5.18, 10.79),
    (9.20,  -9.68,  7.76,  5.83, 10.91),
    (13.0, -11.36, 10.01,  6.70, 11.07),
    (19.5, -13.72, 12.94,  7.91, 11.34),
    (25.0, -15.74, 15.15,  8.81, 11.54),
    (30.0, -17.40, 16.87,  9.54, 11.72),
    (38.0, -19.75, 19.15, 10.58, 11.97),
    (45.0, -21.56, 20.87, 11.35, 12.17),
    (55.0, -23.56, 22.58, 12.18, 12.39),
    (65.0, -25.31, 23.62, 12.80, 12.61),
    (80.0, -26.93, 24.14, 13.21, 12.93),
    (95.0, -27.36, 23.89, 13.34, 13.05),
    (108., -26.94, 23.19, 13.02, 12.84),
    (120., -25.60, 22.23, 12.34, 12.24),
    (132., -23.48, 21.00, 11.43, 11.49),
    (145., -20.58, 19.61, 10.27, 10.51),
    (157., -17.36, 18.12,  8.99,  9.40),
    (170., -13.57, 16.30,  7.62,  8.08),
    (181.,  -9.78, 14.27,  6.31,  6.80),
    (191.,  -6.57, 12.06,  5.12,  5.54),
    (200.,  -3.87, 10.53,  4.05,  4.37),
    (205.,  -2.58,  9.97,  3.54,  3.80),
    (209.,  -1.96,  9.65,  3.02,  3.31),
    (213.,  -2.03,  9.97,  2.51,  2.83),
    (218.,  -4.30, 12.11,  1.61,  2.02),
]


def section(y):
    return tuple(interpolate(profile, y, i) for i in range(1, 5))


def lateral_at(x, y):
    dorsal, ventral, width, height = section(y)
    return clamp((x - dorsal) / max(0.001, ventral - dorsal))


eye_cx = -4.68
eye_cy = 19.75
eye_rx = 6.29
eye_ry = 6.72


def orbital_depth(x, y):
    return (
        7.55 +
        0.164 * (y - eye_cy) +
        0.148 * (x - eye_cx)
    )


def body_point(y, t, side):
    dorsal, ventral, width, center_z = section(y)

    u = -cos(pi * t)
    half = 0.5 * (ventral - dorsal)

    x = 0.5 * (ventral + dorsal) + u * half

    exponent = 0.768 + 0.152 * smooth(27.0, 77.0, y)
    exponent += 0.054 * smooth(147.0, 209.0, y)

    cross = max(0.0, sin(pi * t)) ** exponent
    cross *= 1.0 - 0.084 * u - 0.042 * u * u
    cross *= 1.0 - 0.076 * smooth(0.68, 1.0, t)

    depth = width * cross

    depth += (
        0.435 * gaussian(y - 36.7, 10.7) *
        gaussian(x - 3.6, 7.1) * cross
    )

    depth -= (
        0.315 * gaussian(y - 29.6, 4.6) *
        gaussian(x + 5.7, 6.1) * cross
    )

    depth += (
        0.235 * gaussian(y - 40.0, 12.2) *
        gaussian(x - 10.55, 3.4) * cross
    )

    dx = (x - eye_cx) / eye_rx
    dy = (y - eye_cy) / eye_ry
    radius = sqrt(dx * dx + dy * dy)

    if radius < 1.48:
        influence = 1.0 - smooth(0.82, 1.45, radius)
        influence *= smooth(0.015, 0.175, t)

        plane = orbital_depth(x, y)

        bed = plane - 0.58 * (1.0 - smooth(0.59, 1.0, radius))
        bed += 0.192 * gaussian(radius - 1.075, 0.153)

        depth = lerp(depth, bed, influence)

    if t <= 0.000001 or t >= 0.999999:
        depth = 0.0

    return x, center_z + side * depth, u, half, width, center_z


# ---------------------------------------------------------------------------
# Continuous head, operculum and trunk
# ---------------------------------------------------------------------------

head_stations = [
    0.00, 0.38, 1.18, 2.12, 2.72, 3.04, 3.46,
    4.65, 6.80, 9.20, 11.45, 13.40, 14.85,
    16.70, 18.40, 19.75, 21.80, 23.70, 25.40,
    27.55, 29.00,
]

gill_edge = [
    42.90, 43.03, 43.43, 44.38, 46.05,
    48.47, 51.32, 53.38, 54.46, 54.81,
    54.31, 53.19, 51.49, 49.38, 46.91,
    43.52, 39.84, 37.18, 36.53, 37.25, 38.78,
]

cheek_sections = [
    (0.160,  0.043, 0.012, 0.12),
    (0.310,  0.183, 0.010, 0.31),
    (0.385,  0.288, 0.014, 0.46),
    (0.435,  0.072, 0.139, 0.18),
    (0.535, -0.029, 0.078, 0.15),
    (0.775,  0.139, 0.011, 0.34),
]

# Anterior-to-posterior cross section of the operculum.
# The free lip turns underneath itself and joins the recessed shoulder.
# The fold decreases to zero on the crown and throat.
gill_sections = [
    (-3.05,  0.175, 0.005, 0.41, 0.00, 0.00),
    (-1.48,  0.318, 0.004, 0.59, 0.00, 0.00),
    (-0.54,  0.463, 0.007, 0.72, 0.00, 0.00),
    ( 0.03,  0.545, 0.018, 0.68, 0.00, 0.00),
    ( 0.20,  0.378, 0.105, 0.39, 0.00, 0.05),
    (-0.24,  0.095, 0.453, 0.04, 0.00, 0.62),
    (-0.29, -0.164, 0.415, 0.00, 0.04, 0.51),
    ( 0.64, -0.073, 0.143, 0.04, 0.36, 0.12),
    ( 2.72,  0.012, 0.013, 0.09, 0.85, 0.00),
]

ordinary_gill_offsets = [
    -3.05, -1.48, -0.54, -0.10, 0.13,
    0.34, 0.57, 1.13, 2.72,
]

trunk_stations = [
    62.0, 69.0, 77.0, 86.0, 96.0, 105.0, 113.0,
    121.0, 130.0, 138.0, 146.0, 154.0, 162.0,
    170.0, 177.0, 184.0, 190.0, 196.0, 201.0,
    205.0, 209.0,
]

stations = []

for y in head_stations:
    stations.append(("HEAD", y))

for i in range(len(cheek_sections)):
    stations.append(("CHEEK", i))

for i in range(len(gill_sections)):
    stations.append(("GILL", i))

for f in (0.33, 0.67):
    stations.append(("SHOULDER", f))

for y in trunk_stations:
    stations.append(("BODY", y))


def mouth_parameter(y, i):
    if y >= 20.4:
        return i / 20.0

    dorsal, ventral, width, height = section(y)

    half = 0.5 * (ventral - dorsal)
    mid = 0.5 * (ventral + dorsal)

    seam_x = -3.73 + 0.782 * (y - 2.72)
    seam_x -= 0.095 * smooth(11.0, 14.6, y)

    seam_x = clamp(
        seam_x,
        dorsal + 0.076 * (ventral - dorsal),
        ventral - 0.14 * (ventral - dorsal)
    )

    t0 = math.acos(
        clamp((mid - seam_x) / max(half, 0.001), -1.0, 1.0)
    ) / pi

    derivative = max(1.75, pi * half * sin(pi * t0))

    before = min(0.48 * t0, 1.16 / derivative)
    after = min(0.57 * (1.0 - t0), 1.92 / derivative)

    if i <= 10:
        t = (t0 - before) * i / 10.0

    elif i == 11:
        t = t0 - 0.29 * before

    elif i == 12:
        t = t0

    elif i == 13:
        t = t0 + 0.16 * after

    elif i == 14:
        t = t0 + 0.47 * after

    else:
        t = t0 + after + (1.0 - t0 - after) * (i - 15) / 5.0

    influence = smooth(0.72, 2.68, y)
    influence *= 1.0 - smooth(14.30, 20.40, y)

    return lerp(i / 20.0, t, influence)


def body_vertex(kind, value, i, side):
    t = i / 20.0
    edge = gill_edge[i]

    relief = 0.0
    shade = 0.0
    pearl = 0.0
    scale_amount = 0.0
    red_gap = 0.0
    cheek_shadow = 0.0

    gate = smooth(0.205, 0.425, t)
    gate *= 1.0 - smooth(0.650, 0.885, t)
    gate *= max(0.0, sin(pi * t)) ** 0.27

    irregularity = (
        0.936 +
        0.049 * sin(13.1 * t + 0.35) +
        0.027 * sin(36.4 * t + 1.22)
    )

    if kind == "HEAD":
        y = value
        t = mouth_parameter(y, i)

        strength = smooth(2.03, 3.45, y)
        strength *= 1.0 - smooth(13.08, 15.25, y)

        lip = {
            9: 0.033,
            10: 0.235,
            11: 0.321,
            12: -0.365,
            13: 0.106,
            14: 0.326,
            15: 0.223,
            16: 0.075,
        }

        relief += strength * lip.get(i, 0.0)

        shade = strength * {
            10: 0.020,
            11: 0.102,
            12: 0.747,
            13: 0.224,
            14: 0.037,
            15: 0.008,
        }.get(i, 0.0)

        pearl = strength * {
            9: 0.085,
            10: 0.62,
            11: 0.71,
            13: 0.19,
            14: 0.66,
            15: 0.50,
            16: 0.23,
        }.get(i, 0.0)

    elif kind == "CHEEK":
        f, lift, shadow, shine = cheek_sections[value]

        cheek_gate = smooth(0.205, 0.395, t)
        cheek_gate *= 1.0 - smooth(0.675, 0.865, t)

        y = lerp(29.0, edge - 3.05, f)

        relief = lift * cheek_gate
        pearl = shine * cheek_gate
        cheek_shadow = shadow * 4.4 * cheek_gate
        shade = shadow * 0.32 * cheek_gate

    elif kind == "GILL":
        offset, lift, shadow, shine, scales, red = gill_sections[value]

        local_gate = clamp(gate * irregularity)

        y = edge + lerp(
            ordinary_gill_offsets[value], offset, local_gate
        )

        relief = lift * local_gate
        shade = shadow * local_gate
        pearl = shine * local_gate
        red_gap = red * local_gate
        scale_amount = scales

    elif kind == "SHOULDER":
        y = lerp(edge + 2.72, 62.0, value)

        scale_amount = lerp(0.85, 1.0, value)
        relief = 0.043 * gate * (1.0 - value)

    else:
        y = value
        scale_amount = 1.0 - 0.24 * smooth(196.0, 209.0, y)

    x, z, u, half, width, center_z = body_point(y, t, side)

    z += side * relief

    if y < 38.0:
        jaw = gaussian(x - (5.42 + 0.31 * (y - 15.0)), 1.45)
        jaw *= smooth(10.4, 15.0, y)
        jaw *= 1.0 - smooth(20.0, 36.5, y)
        jaw *= max(0.0, sin(pi * t))

        z += side * 0.238 * jaw
        pearl = max(pearl, 0.49 * jaw)

    if i == 0 or i == 20:
        z = center_z

    dx = (x - eye_cx) / eye_rx
    dy = (y - eye_cy) / eye_ry

    orbital = gaussian(
        sqrt(dx * dx + dy * dy) - 1.025, 0.165
    )

    lateral = 0.5 * (u + 1.0)
    arc = u * half + (pi * (t - 0.5) - u) * width * 0.86

    return vertex(
        x, y, max(0.0, z),
        skin=(y, lateral, arc),
        relief=(clamp(shade), clamp(pearl), clamp(scale_amount)),
        detail=(clamp(red_gap), clamp(cheek_shadow), orbital),
        fin=(19.0 * lateral, 0.0, lateral),
        root=(0.095, 1.0, lateral),
        fin_detail=(1.0, 0.50, 9.17)
    )


body_start = len(triangles)
body_rings = []

# The concealed flank uses fewer cross-sectional subdivisions.
lower_indices = [
    19, 18, 16, 14, 13, 12, 11, 9, 7, 5, 3, 1
]

for kind, value in stations:
    ring = []

    for i in range(21):
        ring.append(body_vertex(kind, value, i, 1.0))

    for i in lower_indices:
        ring.append(body_vertex(kind, value, i, -1.0))

    body_rings.append(ring)

ring_count = len(body_rings[0])

for ring_number, (a, b) in enumerate(
        zip(body_rings[:-1], body_rings[1:])):

    for i in range(ring_count):
        j = (i + 1) % ring_count

        if i < 20:
            region = 0 if ring_number < 36 else 1
        else:
            region = 2

        quad(
            a[i], a[j], b[j], b[i],
            0, True, (i + ring_number) % 2 == 1, region
        )

    # The longitudinal boundaries stay on the silhouette.
    seam(a[0], b[0])
    seam(a[20], b[20])

# Compact chart boundaries for the head and forward and rear flanks.
# They preserve the welded surface and its smooth normals.
gill_chart_index = stations.index(("GILL", 7))
mid_chart_index = stations.index(("BODY", 130.0))

seam_chain(body_rings[gill_chart_index], True)
seam_chain(body_rings[mid_chart_index], True)
seam_chain(body_rings[-1], True)

dorsal, ventral, width, height = section(0.0)

nose = vertex(
    0.5 * (dorsal + ventral), 0.0, height,
    skin=(0.0, 0.50, 0.0),
    relief=(0.0, 0.18, 0.0)
)

for i in range(ring_count):
    j = (i + 1) % ring_count

    triangle(
        nose, body_rings[0][j], body_rings[0][i],
        0, True, 0 if i < 20 else 2
    )

seam(nose, body_rings[0][0])
seam(nose, body_rings[0][20])

body_surface_end = len(triangles)


# ---------------------------------------------------------------------------
# Continuous deeply forked caudal fin
# ---------------------------------------------------------------------------

tail_outline = [
    (-21.26, 259.14),
    (-20.69, 260.00),
    (-19.55, 259.22),
    (-18.12, 257.54),
    (-16.58, 255.14),
    (-14.94, 252.76),
    (-13.20, 250.22),
    (-11.31, 247.68),
    ( -9.40, 245.19),
    ( -7.36, 242.76),
    ( -5.44, 240.32),
    ( -3.40, 238.18),
    ( -1.50, 236.47),
    (  0.37, 234.78),
    (  2.15, 233.67),
    (  3.99, 232.95),
    (  5.69, 232.70),
    (  7.40, 232.98),
    (  9.11, 233.71),
    ( 10.79, 234.86),
    ( 12.58, 236.49),
    ( 14.43, 238.32),
    ( 16.22, 240.33),
    ( 18.07, 242.51),
    ( 19.90, 244.82),
    ( 21.71, 247.17),
    ( 23.36, 249.37),
    ( 24.94, 251.51),
    ( 26.52, 253.40),
    ( 28.03, 255.03),
    ( 29.37, 256.20),
    ( 30.46, 256.69),
    ( 31.10, 255.87),
]

tail_jitter = [rng.uniform(-0.065, 0.065) for i in range(33)]
tail_rag = [rng.uniform(-0.27, 0.22) for i in range(33)]
tail_wave = [rng.uniform(-0.058, 0.062) for i in range(33)]

for i in (0, 1, 31, 32):
    tail_rag[i] = 0.0


def tail_point(i, row):
    f = i / 32.0
    q = 2.0 * f - 1.0
    edge = abs(q)

    if row == 0:
        x = 3.97 + 6.16 * q
        y = 213.15 + 0.15 * (1.0 - q * q)
        center_z = 2.78 + 0.035 * q

        half = 0.145 + 2.365 * max(0.0, 1.0 - q * q) ** 0.80

        span = 0.066
        root = 0.985 - 0.38 * edge ** 4

    elif row == 1:
        x = 3.96 + 8.21 * q
        y = 218.10 + 0.54 * (1.0 - q * q)
        center_z = 1.996 + 0.08 * sin(pi * f)

        half = 0.122 + 1.465 * max(0.0, 1.0 - q * q) ** 1.56

        span = 0.164
        root = 0.785 * (1.0 - edge ** 1.61)

    else:
        t = (0.24, 0.51, 0.786, 1.0)[row - 2]

        tip_x, tip_y = tail_outline[i]
        tip_y += tail_rag[i]

        base_x = 3.96 + 8.21 * q
        base_y = 218.10 + 0.54 * (1.0 - q * q)

        x = lerp(base_x, tip_x, t)

        x += q * (0.45 + 1.68 * edge ** 1.7) * sin(pi * t)
        x += 0.075 * sin(i * 1.47) * sin(pi * t)

        y = lerp(base_y, tip_y, t)
        y += 0.45 * sin(pi * t) * (1.0 - edge)

        settle = smooth(0.0, 0.78, t)

        rested = 0.285 + 0.13 * sin(4.35 * f + 0.37)
        rested += 0.29 * edge ** 2

        center_z = lerp(2.0, rested, settle)

        center_z += 0.28 * sin(pi * t) * sin(4.7 * f + 0.2)
        center_z += tail_wave[i] * t

        center_z += (
            0.245 * smooth(0.77, 1.0, t) *
            (0.49 + 0.51 * sin(i * 0.63))
        )

        half = lerp(0.326, 0.091, t ** 0.73)

        half += (
            1.23 * (1.0 - t) ** 3.2 *
            max(0.0, 1.0 - q * q) ** 2.1
        )

        half += 0.052 * edge ** 4 * (1.0 - t * 0.62)
        half *= 1.0 + 0.07 * sin(i * 1.98)

        span = lerp(0.164, 1.0, t)

        root = (
            0.77 * (1.0 - edge ** 1.65) *
            (1.0 - smooth(0.0, 0.49, t))
        )

    phase = 19.0 * f + tail_jitter[i] * span
    phase += 0.055 * sin(pi * f) * span

    field = (phase, span, f)
    attributes = (0.078 + 0.085 * f, root, f)

    fold = clamp(
        0.5 + 0.29 * sin(12.1 * f + 0.33) +
        0.12 * sin(22.0 * f + 1.32)
    )

    detail = (1.0, fold, 9.17)

    lower = max(0.0, center_z - half)
    upper = max(lower + 2.0 * half, center_z + half)

    return x, y, upper, lower, field, attributes, detail


tail_rings = []

for row in range(6):
    top = []
    bottom = []

    for i in range(33):
        x, y, upper, lower, field, attributes, detail = tail_point(i, row)

        top.append(vertex(
            x, y, upper,
            fin=field,
            root=attributes,
            fin_detail=detail
        ))

        bottom.append(vertex(
            x, y, lower,
            fin=field,
            root=attributes,
            fin_detail=detail
        ))

    tail_rings.append(top + list(reversed(bottom)))


def bridge_open_chains(old, new, region):
    n = len(old) - 1
    m = len(new) - 1

    i = 0
    j = 0

    def progress(chain, k):
        x0 = vertices[chain[0]].x
        x1 = vertices[chain[-1]].x

        return (vertices[chain[k]].x - x0) / (x1 - x0)

    while i < n or j < m:
        a = progress(old, i + 1) if i < n else 2.0
        b = progress(new, j + 1) if j < m else 2.0

        if abs(a - b) < 1.0e-7:
            quad(
                old[i], old[i + 1], new[j + 1], new[j],
                2, True, False, region
            )

            i += 1
            j += 1

        elif a < b:
            triangle(
                old[i], old[i + 1], new[j],
                2, True, region
            )

            i += 1

        else:
            triangle(
                old[i], new[j + 1], new[j],
                2, True, region
            )

            j += 1


last_body = body_rings[-1]
first_tail = tail_rings[0]

bridge_open_chains(last_body[:21], first_tail[:33], 3)
bridge_open_chains(last_body[20:] + [last_body[0]], first_tail[33:], 5)

triangle(last_body[20], first_tail[33], first_tail[32], 2, True, 3)
triangle(last_body[0], first_tail[0], first_tail[65], 2, True, 3)

seam(last_body[0], first_tail[65])
seam(last_body[20], first_tail[33])

for a, b in zip(tail_rings[:-1], tail_rings[1:]):
    for i in range(66):
        j = (i + 1) % 66
        edge = i == 32 or i == 65

        quad(
            a[i], a[j], b[j], b[i],
            2, not edge, i % 2 == 1,
            3 if i <= 32 else 5
        )

    seam(a[65], b[65])
    seam(a[33], b[33])

tail_end = tail_rings[-1]

for i in range(32):
    quad(
        tail_end[i], tail_end[i + 1],
        tail_end[64 - i], tail_end[65 - i],
        2, False, False, 3
    )

seam_chain(tail_end[33:])

orient_component(body_start)


# ---------------------------------------------------------------------------
# Exact triangular surface lookup for the eyes and folded paired fins
# ---------------------------------------------------------------------------

body_bins = {}

for a, b, c in triangles[body_start:body_surface_end]:
    p = vertices[a]
    q = vertices[b]
    r = vertices[c]

    denominator = (
        (q.y - r.y) * (p.x - r.x) +
        (r.x - q.x) * (p.y - r.y)
    )

    if abs(denominator) < 1.0e-10:
        continue

    item = (p, q, r, denominator)

    low = math.floor(min(p.y, q.y, r.y))
    high = math.floor(max(p.y, q.y, r.y))

    for k in range(low, high + 1):
        body_bins.setdefault(k, []).append(item)


def surface_z(x, y, side):
    hits = []

    for p, q, r, denominator in body_bins.get(math.floor(y), []):
        a = (
            (q.y - r.y) * (x - r.x) +
            (r.x - q.x) * (y - r.y)
        ) / denominator

        b = (
            (r.y - p.y) * (x - r.x) +
            (p.x - r.x) * (y - r.y)
        ) / denominator

        c = 1.0 - a - b

        if min(a, b, c) >= -0.00001:
            hits.append(a * p.z + b * q.z + c * r.z)

    if hits:
        return max(hits) if side > 0.0 else min(hits)

    dorsal, ventral, width, height = section(y)

    u = clamp(
        (2.0 * x - dorsal - ventral) /
        max(0.01, ventral - dorsal),
        -1.0, 1.0
    )

    t = math.acos(-u) / pi

    return max(0.0, body_point(y, t, side)[1])


# ---------------------------------------------------------------------------
# Inset corneas with rounded skin margins
# ---------------------------------------------------------------------------

def build_eye(side):
    first_face = len(triangles)

    count = 36 if side > 0.0 else 20
    region = 4 if side > 0.0 else 5

    def plane(x, y):
        return section(y)[3] + side * orbital_depth(x, y)

    layers = [
        (1.026, -0.41, 0.00, -0.35),
        (1.009, -0.02, 0.00,  0.00),
        (0.963,  0.125, 0.08, 0.085),
        (0.907,  0.152, 0.34, 0.164),
        (0.803,  0.174, 0.83, 0.355),
        (0.575,  0.245, 0.98, 0.654),
        (0.285,  0.350, 1.00, 0.866),
    ]

    rings = []

    for radius, lift, blend, dome in layers:
        ring = []

        for i in range(count):
            angle = 2.0 * pi * i / count

            dx = radius * cos(angle)
            dy = radius * sin(angle)

            x = eye_cx + eye_rx * dx
            y = eye_cy + eye_ry * dy

            skin = surface_z(x, y, side)

            lid_shape = (
                0.031 * sin(angle + 0.4) +
                0.017 * sin(3.0 * angle - 0.27)
            )

            lid_shape *= smooth(0.80, 0.96, radius)

            z = lerp(
                skin + side * (lift + lid_shape),
                plane(x, y) + side * dome,
                blend
            )

            if radius < 0.945:
                if side > 0.0:
                    z = max(z, skin + 0.046)
                else:
                    z = min(z, skin - 0.046)

            lateral = lateral_at(x, y)

            ring.append(vertex(
                x, y, max(0.0, z),
                skin=(y, lateral, x),
                relief=(0.0, 0.12, 0.0),
                detail=(0.0, 0.0, 0.38),
                eye=(dx, dy, side)
            ))

        rings.append(ring)

    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(count):
            j = (i + 1) % count

            quad(
                a[i], a[j], b[j], b[i],
                1, True, i % 2 == 1, region
            )

    center_skin = surface_z(eye_cx, eye_cy, side)
    lateral = lateral_at(eye_cx, eye_cy)

    under = vertex(
        eye_cx, eye_cy,
        max(0.0, center_skin - side * 1.25),
        skin=(eye_cy, lateral, eye_cx),
        eye=(0.0, 0.0, side)
    )

    center = vertex(
        eye_cx, eye_cy,
        max(0.0, plane(eye_cx, eye_cy) + side * 0.941),
        skin=(eye_cy, lateral, eye_cx),
        eye=(0.0, 0.0, side)
    )

    for i in range(count):
        j = (i + 1) % count

        triangle(
            under, rings[0][j], rings[0][i],
            1, True, 5
        )

        triangle(
            center, rings[-1][i], rings[-1][j],
            1, True, region
        )

    seam_chain(rings[0], True)

    orient_component(first_face)


build_eye(1.0)
build_eye(-1.0)


# ---------------------------------------------------------------------------
# Thin, sealed fin shells
# ---------------------------------------------------------------------------

def fin_shell(rows, samples, evaluator, visible=True):
    first_face = len(triangles)

    steps = len(samples) - 1

    upper = []
    lower = []

    for i in range(rows + 1):
        tr = []
        br = []

        for t in samples:
            (
                x, y, z, thickness,
                field, attributes, detail, contact
            ) = evaluator(i, t)

            thickness = max(0.092, thickness)

            low = max(0.0, z - 0.5 * thickness)
            high = max(low + thickness, z + 0.5 * thickness)

            tr.append(vertex(
                x, y, high,
                fin=field,
                root=attributes,
                fin_detail=detail,
                fin_contact=contact
            ))

            br.append(vertex(
                x, y, low,
                fin=field,
                root=attributes,
                fin_detail=detail,
                fin_contact=contact
            ))

        upper.append(tr)
        lower.append(br)

    for i in range(rows):
        for j in range(steps):
            alternate = (i + j) % 2 == 1

            quad(
                upper[i][j], upper[i + 1][j],
                upper[i + 1][j + 1], upper[i][j + 1],
                2, True, alternate, 3 if visible else 5
            )

            quad(
                lower[i][j], lower[i][j + 1],
                lower[i + 1][j + 1], lower[i + 1][j],
                2, True, alternate, 5
            )

    def wall(a, b):
        i, j = a
        k, l = b

        quad(
            lower[i][j], lower[k][l],
            upper[k][l], upper[i][j],
            2, False, False, 3 if visible else 5
        )

        seam(lower[i][j], lower[k][l])

    for i in range(rows):
        wall((i, 0), (i + 1, 0))
        wall((i + 1, steps), (i, steps))

    for j in range(steps):
        wall((rows, j), (rows, j + 1))
        wall((0, j + 1), (0, j))

    # One opening in the narrow thickness strip lets the side walls
    # flatten with the exposed membrane without producing long slivers.
    seam(upper[0][0], lower[0][0])

    orient_component(first_face)


def ray_offsets(count, maximum):
    raw = [
        rng.uniform(-maximum, maximum)
        for i in range(count + 1)
    ]

    result = []

    for i in range(count + 1):
        a = raw[max(0, i - 1)]
        b = raw[i]
        c = raw[min(count, i + 1)]

        result.append(0.22 * a + 0.56 * b + 0.22 * c)

    result[0] *= 0.4
    result[-1] *= 0.4

    return result


def membrane_fold(f, seed):
    return clamp(
        0.50 +
        0.31 * sin(11.7 * f + seed) +
        0.147 * sin(20.6 * f + 0.63 * seed)
    )


def root_blend(t, end=0.35):
    return 1.0 - smooth(0.035, end, t)


def edge_value(f, t):
    margin = 1.0 - smooth(0.0, 0.095, min(f, 1.0 - f))
    return max(margin * t, smooth(0.84, 1.0, t))


# ---------------------------------------------------------------------------
# Single soft dorsal fin
# ---------------------------------------------------------------------------

# Each entry gives the posterior position and distance beyond the dorsal
# contour of the free end of one sampled bundle of rays.
dorsal_outline = [
    (124.80, 15.72),
    (125.97, 16.51),
    (127.12, 16.68),
    (128.03, 16.21),
    (128.78, 15.23),
    (129.38, 13.97),
    (129.98, 12.54),
    (130.62, 11.05),
    (131.29,  9.58),
    (132.01,  8.18),
    (132.80,  6.88),
    (133.63,  5.72),
    (134.48,  4.67),
    (135.32,  3.70),
    (136.18,  2.78),
    (137.06,  1.93),
    (137.91,  1.12),
]

dorsal_count = len(dorsal_outline) - 1

dorsal_phase = ray_offsets(dorsal_count, 0.121)

dorsal_rag = [
    rng.uniform(-0.19, 0.19)
    for i in range(dorsal_count + 1)
]

dorsal_rag[0] = 0.0
dorsal_rag[1] = 0.0
dorsal_rag[-1] = 0.0


def dorsal_eval(i, t):
    f = i / dorsal_count

    base_y = 102.65 + 29.65 * f
    tip_y, tip_distance = dorsal_outline[i]

    tip_y += 0.46 * dorsal_rag[i]
    tip_distance += dorsal_rag[i] * (0.52 + 0.48 * f)

    y = lerp(base_y, tip_y, t)
    y -= 1.12 * (1.0 - f) * sin(pi * t)

    boundary, ventral, width, local_h = section(y)

    distance = lerp(-1.36, tip_distance, t)

    distance += (
        1.39 * (1.0 - f) ** 1.35 *
        sin(pi * t)
    )

    x = boundary - distance

    fold = membrane_fold(f, 0.37)

    target = 0.79 + 5.31 * f ** 1.82

    z = lerp(local_h, target, smooth(0.025, 1.025, t))

    z -= 0.78 * sin(pi * t) * (1.0 - f)
    z += (fold - 0.5) * 1.31 * sin(pi * t)
    z += 0.112 * sin(i * 1.69 + 0.22) * t ** 2

    thickness = (
        0.109 +
        0.30 * (1.0 - t) ** 1.15 +
        1.58 * exp(-((t / 0.198) ** 2))
    )

    thickness += 0.14 * (1.0 - f) ** 4 * (1.0 - t)
    thickness *= 1.0 - 0.13 * t * f

    phase = 14.17 * f + dorsal_phase[i] * (0.31 + 0.69 * t)

    phase += 0.072 * sin(pi * f) * sin(pi * t)

    field = (phase, t, f)

    integration = root_blend(t, 0.326)

    integration = max(
        integration,
        0.71 * (1.0 - smooth(-0.45, 1.32, distance))
    )

    attributes = (
        0.36 + 0.23 * f,
        clamp(integration),
        0.032 + 0.019 * f
    )

    detail = (0.0, fold, 2.57)
    contact = (0.0, 0.0, edge_value(f, t))

    return x, y, z, thickness, field, attributes, detail, contact


fin_shell(
    dorsal_count,
    (0.0, 0.073, 0.157, 0.297, 0.485, 0.676, 0.854, 1.0),
    dorsal_eval
)


# ---------------------------------------------------------------------------
# Low anal fin with a rounded leading shoulder and tapered posterior rays
# ---------------------------------------------------------------------------

anal_count = 18

anal_phase = ray_offsets(anal_count, 0.115)

anal_rag = [
    rng.uniform(-0.19, 0.19)
    for i in range(anal_count + 1)
]

anal_rag[0] = 0.0
anal_rag[-1] = 0.0


def anal_eval(i, t):
    f = i / anal_count

    base_y = 160.35 + 38.25 * f

    tip_y = (
        172.85 + 31.12 * f -
        16.30 * f * (1.0 - f) ** 5
    )

    tip_y += 0.61 * anal_rag[i]

    tip_distance = (
        0.71 +
        7.17 * (1.0 - f) ** 1.76 +
        0.51 * gaussian(f - 0.083, 0.076)
    )

    tip_distance += anal_rag[i] * (1.0 - 0.35 * f)

    y = lerp(base_y, tip_y, t)
    y -= 0.36 * sin(pi * t)

    dorsal, boundary, width, local_h = section(y)

    distance = lerp(-1.18, tip_distance, t)
    distance += 0.53 * (1.0 - f) * sin(pi * t)

    x = boundary + distance

    fold = membrane_fold(f, 1.84)

    target = 0.45 + 1.42 * f ** 1.43

    z = lerp(local_h, target, smooth(0.06, 1.038, t))
    z += 0.66 * (fold - 0.5) * sin(pi * t)
    z += 0.071 * t ** 2 * sin(i * 1.94)

    thickness = (
        0.102 +
        0.246 * (1.0 - t) ** 1.24 +
        1.17 * exp(-((t / 0.217) ** 2))
    )

    phase = 16.83 * f + anal_phase[i] * (0.23 + 0.77 * t)
    phase += 0.061 * sin(pi * f) * sin(pi * t)

    field = (phase, t, f)

    integration = root_blend(t, 0.39)

    integration = max(
        integration,
        0.81 * (1.0 - smooth(-0.35, 1.0, distance))
    )

    attributes = (
        0.78 + 0.13 * f,
        clamp(integration),
        0.974 - 0.012 * f
    )

    detail = (0.0, fold, 5.63)
    contact = (0.0, 0.0, edge_value(f, t))

    return x, y, z, thickness, field, attributes, detail, contact


fin_shell(
    anal_count,
    (0.0, 0.113, 0.285, 0.542, 0.784, 1.0),
    anal_eval
)


# ---------------------------------------------------------------------------
# Folded pectoral pair
# ---------------------------------------------------------------------------

def build_pectoral(side):
    count = 16 if side > 0.0 else 10

    phases = ray_offsets(count, 0.124)

    rag = [
        rng.uniform(-0.275, 0.251)
        for i in range(count + 1)
    ]

    rag[0] = 0.0
    rag[-1] = 0.0

    def evaluate(i, t):
        f = i / count

        base_x = 4.23 + 7.07 * f

        # The curved root follows the lower posterior opercular margin.
        base_y = (
            55.19 -
            5.14 * f +
            0.56 * sin(pi * f)
        )

        if side > 0.0:
            tip_x = (
                8.46 +
                6.22 * sin(0.5 * pi * f) +
                1.22 * sin(pi * f)
            )

            tip_y = (
                90.05 -
                34.36 * f ** 1.13 +
                0.36 * sin(pi * f)
            )

        else:
            tip_x = (
                9.11 +
                5.91 * sin(0.5 * pi * f) +
                0.93 * sin(pi * f)
            )

            tip_y = 87.63 - 31.72 * f ** 1.12

        tip_y += rag[i] * (0.54 + 0.46 * f)
        tip_x += rag[i] * 0.17

        x = lerp(base_x, tip_x, t)

        x -= (
            1.48 * sin(pi * t) *
            (1.0 - 0.82 * f)
        )

        y = lerp(base_y, tip_y, t)

        y += (
            0.33 * sin(pi * t) *
            sin(pi * f)
        )

        skin = surface_z(x, y, side)

        fold = membrane_fold(
            f, 0.94 if side > 0.0 else 1.43
        )

        thickness = (
            0.104 +
            0.255 * (1.0 - t) ** 1.34 +
            0.965 * exp(-((t / 0.167) ** 2))
        )

        thickness += (
            0.131 * (1.0 - f) ** 5 *
            (1.0 - 0.88 * t)
        )

        # The basal tissue rises from below the actual triangulated flank.
        pad = 0.389 * gaussian(t - 0.139, 0.146)
        emergence = smooth(0.0, 0.125, t)

        outside = lerp(-0.34, 0.178, emergence)
        outside += pad * emergence

        if side > 0.0:
            outside += (
                0.171 * sin(pi * t) +
                0.316 * (fold - 0.5) * sin(pi * t)
            )

            outside += (
                0.071 * sin(5.0 * pi * f + 0.3) *
                t * (1.0 - 0.67 * t)
            )

            outside += 0.027 * t ** 2 * sin(i * 1.43)

            z = skin + outside - 0.5 * thickness

        else:
            outside *= 0.70
            outside += 0.021 * sin(pi * t)

            z = max(
                0.5 * thickness,
                skin - outside + 0.5 * thickness
            )

        phase = 10.31 * f + phases[i] * (0.26 + 0.74 * t)

        phase += (
            0.092 * sin(pi * f) *
            sin(pi * t)
        )

        field = (phase, t, f)

        attributes = (
            0.56 + 0.19 * f,
            root_blend(t, 0.395),
            lateral_at(x, y)
        )

        detail = (
            0.0,
            fold,
            3.71 if side > 0.0 else 4.12
        )

        contact = (
            1.0,
            0.95 - 0.24 * smooth(0.64, 1.0, t),
            edge_value(f, t)
        )

        return x, y, z, thickness, field, attributes, detail, contact

    if side > 0.0:
        samples = (
            0.0, 0.063, 0.141, 0.255, 0.405,
            0.565, 0.725, 0.875, 1.0
        )
    else:
        samples = (
            0.0, 0.09, 0.205, 0.395,
            0.625, 0.82, 1.0
        )

    fin_shell(count, samples, evaluate, side > 0.0)


build_pectoral(1.0)
build_pectoral(-1.0)


# ---------------------------------------------------------------------------
# Pelvic pair
# The second pelvic fin is tucked beneath the belly.
# Its root and its inner portion remain inside the body envelope.
# ---------------------------------------------------------------------------

def build_pelvic(side):
    count = 12 if side > 0.0 else 8

    phases = ray_offsets(count, 0.103)

    rag = [
        rng.uniform(-0.19, 0.19)
        for i in range(count + 1)
    ]

    rag[0] = 0.0
    rag[-1] = 0.0

    def evaluate(i, t):
        f = i / count

        base_y = 110.49 + 2.95 * f

        if side > 0.0:
            base_x = 14.43 + 4.75 * f

            tip_x = (
                16.80 +
                3.94 * sin(0.5 * pi * f) +
                0.34 * sin(pi * f)
            )

            tip_y = (
                134.17 -
                15.93 * f ** 1.12
            )

        else:
            base_x = 14.38 + 3.58 * f

            tip_x = (
                16.34 +
                2.86 * sin(0.5 * pi * f) +
                0.19 * sin(pi * f)
            )

            tip_y = 131.46 - 13.94 * f ** 1.10

        tip_y += rag[i]
        tip_x += rag[i] * 0.13

        x = lerp(base_x, tip_x, t)

        x -= (
            0.52 * sin(pi * t) *
            (1.0 - 0.79 * f)
        )

        y = lerp(base_y, tip_y, t)
        y -= 0.21 * sin(pi * t)

        dorsal, ventral, width, local_h = section(y)

        safety = 0.92 if side > 0.0 else 2.31
        x = min(x, ventral - safety)

        skin = surface_z(x, y, side)

        thickness = (
            0.099 +
            0.224 * (1.0 - t) ** 1.33 +
            0.794 * exp(-((t / 0.185) ** 2))
        )

        thickness += (
            0.083 * (1.0 - f) ** 4 *
            (1.0 - t)
        )

        fold = membrane_fold(
            f, 2.14 if side > 0.0 else 2.77
        )

        emergence = smooth(0.0, 0.146, t)
        pad = 0.334 * gaussian(t - 0.165, 0.158)

        outside = lerp(-0.29, 0.162, emergence)
        outside += pad * emergence

        if side > 0.0:
            outside += 0.157 * sin(pi * t)

            outside += (
                0.253 * (fold - 0.5) *
                sin(pi * t)
            )

            outside += 0.019 * t * sin(i * 1.51)

            z = skin + outside - 0.5 * thickness

        else:
            outside *= 0.56
            outside += 0.017 * sin(pi * t)

            z = max(
                0.5 * thickness,
                skin - outside + 0.5 * thickness
            )

        phase = 7.27 * f + phases[i] * (0.27 + 0.73 * t)

        phase += (
            0.062 * sin(pi * t) *
            sin(pi * f)
        )

        field = (phase, t, f)

        attributes = (
            0.75 + 0.13 * f,
            root_blend(t, 0.36),
            lateral_at(x, y)
        )

        detail = (
            0.0,
            fold,
            6.43 if side > 0.0 else 7.15
        )

        contact = (
            1.0,
            0.89 - 0.20 * smooth(0.67, 1.0, t),
            edge_value(f, t)
        )

        return x, y, z, thickness, field, attributes, detail, contact

    if side > 0.0:
        samples = (
            0.0, 0.080, 0.171, 0.305,
            0.495, 0.685, 0.851, 1.0
        )
    else:
        samples = (
            0.0, 0.115, 0.265, 0.495, 0.745, 1.0
        )

    fin_shell(count, samples, evaluate, side > 0.0)


build_pelvic(1.0)
build_pelvic(-1.0)


# ---------------------------------------------------------------------------
# Validation and final joined mesh
# ---------------------------------------------------------------------------

if len(triangles) > 8000:
    raise RuntimeError(
        "Triangle budget exceeded: %d" % len(triangles)
    )

if not (
    len(triangles) ==
    len(surface_types) ==
    len(smooth_faces) ==
    len(bake_regions)
):
    raise RuntimeError("Face attribute count mismatch")

for a, b, c in triangles:
    ab = vertices[b] - vertices[a]
    ac = vertices[c] - vertices[a]

    if ab.cross(ac).length_squared < 1.0e-15:
        raise RuntimeError("Degenerate face in PackingHerring")

min_x = min(v.x for v in vertices)
max_x = max(v.x for v in vertices)

min_y = min(v.y for v in vertices)
max_y = max(v.y for v in vertices)

min_z = min(v.z for v in vertices)

if abs((max_y - min_y) - 260.0) > 0.001:
    raise RuntimeError("Unexpected snout-to-tail length")

center_x = 0.5 * (min_x + max_x)
center_y = 0.5 * (min_y + max_y)

world_vertices = [
    (
        (v.x - center_x) * 0.001,
        (v.y - center_y) * 0.001,
        (v.z - min_z) * 0.001
    )
    for v in vertices
]

mesh = bpy.data.meshes.new("PackingHerring")
mesh.from_pydata(world_vertices, [], triangles)
mesh.update()

mesh.materials.append(fish_material)

for polygon, smooth_face in zip(mesh.polygons, smooth_faces):
    polygon.material_index = 0
    polygon.use_smooth = smooth_face

# Seam flags guide the subsequent automatic unwrap without creating UVs
# or introducing actual geometric splits into the fish.
for edge in mesh.edges:
    a = edge.vertices[0]
    b = edge.vertices[1]

    if (min(a, b), max(a, b)) in seam_edges:
        edge.use_seam = True

attribute_data = (
    ("AnatomicalPosition", [tuple(v) for v in vertices]),
    ("SkinField", skin_fields),
    ("SkinRelief", skin_reliefs),
    ("SkinDetail", skin_details),
    ("EyeField", eye_fields),
    ("FinField", fin_fields),
    ("FinRoot", fin_roots),
    ("FinDetail", fin_details),
    ("FinContact", fin_contacts),
)

for name, values in attribute_data:
    if len(values) != len(vertices):
        raise RuntimeError("Point attribute count mismatch: " + name)

    attribute = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )

    attribute.data.foreach_set(
        "vector",
        [component for value in values for component in value]
    )

surface_attribute = mesh.attributes.new(
    name="SurfaceType",
    type='FLOAT',
    domain='FACE'
)

surface_attribute.data.foreach_set(
    "value",
    [float(value) for value in surface_types]
)

mesh.update()

# Relative bake-area shares for an atlas packer that accepts density fields.
# The visible head, flank and eye receive 73 percent of allocated texels.
region_shares = {
    0: 0.265,
    1: 0.415,
    2: 0.100,
    3: 0.130,
    4: 0.050,
    5: 0.040,
}

region_areas = {key: 0.0 for key in region_shares}

for polygon, region in zip(mesh.polygons, bake_regions):
    region_areas[region] += polygon.area

total_area = sum(region_areas.values())

area_weights = []

for region in bake_regions:
    area = max(region_areas[region], 1.0e-16)
    area_weights.append(region_shares[region] * total_area / area)

weight_attribute = mesh.attributes.new(
    name="BakeAreaWeight",
    type='FLOAT',
    domain='FACE'
)

weight_attribute.data.foreach_set("value", area_weights)

region_attribute = mesh.attributes.new(
    name="BakeRegion",
    type='INT',
    domain='FACE'
)

region_attribute.data.foreach_set("value", bake_regions)

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 8000:
    raise RuntimeError("Final triangulated mesh exceeds the budget")

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError("Open boundary in PackingHerring")

if any(not edge.is_contiguous for edge in bm.edges):
    bm.free()
    raise RuntimeError("Inconsistent winding in PackingHerring")

if any(face.calc_area() <= 1.0e-18 for face in bm.faces):
    bm.free()
    raise RuntimeError("Zero-area face in PackingHerring")

bm.free()

fish = bpy.data.objects.new("PackingHerring", mesh)
bpy.context.scene.collection.objects.link(fish)

fish.location = (0.0, 0.0, 0.0)
fish.rotation_euler = (0.0, 0.0, 0.0)
fish.scale = (1.0, 1.0, 1.0)

fish["LengthMetres"] = 0.260
fish["TriangleCount"] = len(mesh.loop_triangles)
fish["TextureSet"] = "PackingHerring"
fish["BakeAreaWeightAttribute"] = "BakeAreaWeight"
fish["BakeRegionAttribute"] = "BakeRegion"
fish["VisibleHeadFlankEyeAreaShare"] = 0.73

mesh.update()
