import bpy
import bmesh
import math
import mathutils
import random

from mathutils import Vector

random.seed(731924)
rng = random.Random(731924)

PI = math.pi
TAU = 2.0 * PI

# FishTote
# Construction dimensions are in metres.
# The ground contact plane is Z = 0.

# ---------------------------------------------------------------------------
# Procedural material utilities
# ---------------------------------------------------------------------------

def srgb(value):
    if not isinstance(value, str):
        return value
    value = value.lstrip("#")
    rgb = [int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    rgb = [
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        for v in rgb
    ]
    return tuple(rgb) + (1.0,)


class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = srgb(preview)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.serial = 0

        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])

        coord = self.node("ShaderNodeTexCoord")
        self.p = coord.outputs["Object"]
        sep = self.node("ShaderNodeSeparateXYZ")
        self.connect(self.p, sep.inputs[0])
        self.x = sep.outputs[0]
        self.y = sep.outputs[1]
        self.z = sep.outputs[2]

    def node(self, kind):
        n = self.nodes.new(kind)
        self.serial += 1
        n.location = (
            -3200 + 225 * (self.serial % 14),
            1600 - 235 * (self.serial // 14)
        )
        return n

    def connect(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        elif isinstance(value, str):
            socket.default_value = srgb(value)
        else:
            socket.default_value = value

    def math(self, op, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = op
        self.connect(a, n.inputs[0])
        if b is not None:
            self.connect(b, n.inputs[1])
        if c is not None:
            self.connect(c, n.inputs[2])
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def invert(self, a):
        return self.sub(1.0, a)

    def smooth(self, value, low, high, a=0.0, b=1.0):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        for i, v in enumerate((value, low, high, a, b)):
            self.connect(v, n.inputs[i])
        return n.outputs[0]

    def vector(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.connect(a, n.inputs[0])
        self.connect(b, n.inputs[1])
        if operation == 'DOT_PRODUCT':
            return n.outputs["Value"]
        return n.outputs["Vector"]

    def vmul(self, a, b):
        return self.vector("MULTIPLY", a, b)

    def vadd(self, a, b):
        return self.vector("ADD", a, b)

    def dot(self, a, b):
        return self.vector("DOT_PRODUCT", a, b)

    def noise(self, scale, detail=3.0, rough=0.58, distortion=0.0, p=None):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.connect(self.p if p is None else p, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        if "Distortion" in n.inputs:
            n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def noise_color(self, scale, detail=2.0, p=None):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.connect(self.p if p is None else p, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.57
        return n.outputs["Color"]

    def mix(self, a, b, factor):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.clamp_factor = True
        self.connect(factor, n.inputs[0])
        self.connect(a, n.inputs[6])
        self.connect(b, n.inputs[7])
        return n.outputs[2]

    def patch(self, centre, radii, softness=0.5):
        q = self.vadd(self.p, tuple(-x for x in centre))
        q = self.vmul(q, tuple(1.0 / r for r in radii))
        d = self.dot(q, q)
        return self.smooth(d, 1.0 - softness, 1.0 + softness, 1.0, 0.0)

    def patches(self, entries):
        result = None
        for centre, radii, weight in entries:
            m = self.mul(self.patch(centre, radii, 0.70), weight)
            result = m if result is None else self.maximum(result, m)
        return result

    def warp(self, scale, amount, p=None):
        if p is None:
            p = self.p
        n = self.noise_color(scale, 2.3, p)
        n = self.vadd(n, (-0.5, -0.5, -0.5))
        return self.vadd(p, self.vmul(n, amount))

    def finish(self, colour, roughness, metallic=0.0,
               height=None, distance=0.0002, strength=0.32):
        self.connect(colour, self.bsdf.inputs["Base Color"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])
        self.connect(metallic, self.bsdf.inputs["Metallic"])

        if height is not None:
            n = self.node("ShaderNodeBump")
            n.inputs["Distance"].default_value = distance
            n.inputs["Strength"].default_value = strength
            self.connect(height, n.inputs["Height"])
            self.connect(n.outputs["Normal"], self.bsdf.inputs["Normal"])

        self.bsdf.location = (400, 80)
        self.output.location = (740, 80)
        return self.mat


def plastic_base(s):
    broad = s.noise(4.7, 3.6, 0.60, 0.30)
    middle = s.noise(23.0, 3.3, 0.61, 0.22)
    grain = s.noise(165.0, 2.1, 0.56, 0.12)

    value = s.add(s.mul(broad, 0.74), s.mul(middle, 0.26))
    colour = s.mix("#0B6061", "#117A79", s.smooth(value, 0.20, 0.52))
    colour = s.mix(colour, "#378F87", s.smooth(value, 0.49, 0.81))
    colour = s.mix(
        colour, "#7BAEA0",
        s.mul(s.smooth(grain, 0.30, 0.71), 0.058)
    )
    return colour, broad, middle, grain


def curved_stroke(s, p, centre, direction, transverse,
                  half_length, sag, radius, fade=0.64):
    q = s.vadd(p, tuple(-v for v in centre))
    u = s.dot(q, direction)
    v = s.dot(q, transverse)

    t = s.mul(u, 1.0 / half_length)
    bow = s.mul(s.mul(t, t), sag)
    d = s.absolute(s.sub(v, bow))

    profile = s.smooth(d, radius * 0.30, radius, 1.0, 0.0)
    ends = s.smooth(s.absolute(t), fade, 1.0, 1.0, 0.0)
    return s.mul(profile, ends)


def floor_stroke(s, p, x, y, angle, length, sag, width, fade=0.64):
    ca, sa = math.cos(angle), math.sin(angle)
    return curved_stroke(
        s, p, (x, y, 0.0),
        (ca, sa, 0.0), (-sa, ca, 0.0),
        length, sag, width, fade
    )


# ---------------------------------------------------------------------------
# Exterior HDPE, accumulated salt, deck abrasion and wet patches
# ---------------------------------------------------------------------------

def exterior_material(raised=False):
    name = (
        "FishTote | Polished moulded edges"
        if raised else
        "FishTote | Weathered Atlantic blue-green HDPE"
    )
    s = Surface(name, "#117A79")
    colour, broad, middle, grain = plastic_base(s)
    ax, ay = s.absolute(s.x), s.absolute(s.y)

    top = s.smooth(s.z, 0.118, 0.148)
    low = s.smooth(s.z, 0.036, 0.003)
    corner = s.mul(
        s.smooth(ax, 0.189, 0.289),
        s.smooth(ay, 0.133, 0.229)
    )

    vertical_p = s.vmul(s.p, (1.0, 1.0, 0.18))
    vertical = s.noise(42.0, 3.5, 0.62, 0.32, vertical_p)

    runoff = s.mul(
        s.smooth(vertical, 0.46, 0.72),
        s.smooth(broad, 0.32, 0.65)
    )
    runoff = s.mul(runoff, s.smooth(s.z, 0.144, 0.042))
    colour = s.mix(colour, "#3C6B5D", s.mul(runoff, 0.28))

    # A variable deposit of dried brine, fading into the surrounding plastic.
    salt_p = s.vmul(s.p, (0.86, 0.86, 0.19))
    drift = s.noise(6.7, 3.4, 0.60, 0.50, salt_p)
    salt_break = s.noise(12.5, 3.4, 0.65, 0.49, salt_p)
    salt_fine = s.noise(58.0, 2.6, 0.57, 0.32)

    salt_height = s.add(
        0.044,
        s.add(
            s.mul(s.sub(drift, 0.5), 0.076),
            s.mul(s.sub(middle, 0.5), 0.014)
        )
    )
    salt_dist = s.absolute(s.sub(s.z, salt_height))
    salt_core = s.smooth(salt_dist, 0.0008, 0.0048, 1.0, 0.0)
    salt_haze = s.smooth(salt_dist, 0.003, 0.018, 1.0, 0.0)

    salt_coverage = s.smooth(
        s.add(s.mul(salt_break, 0.73), s.mul(salt_fine, 0.27)),
        0.32, 0.63
    )
    salt = s.mul(
        s.add(s.mul(salt_core, 0.49), s.mul(salt_haze, 0.23)),
        salt_coverage
    )
    salt = s.mul(salt, 0.72 if raised else 1.0)
    colour = s.mix(colour, "#B3C5B0", salt)

    # Low, directional abrasion follows contact with the deck.
    drag_p = s.vmul(s.p, (0.28, 0.47, 3.70))
    drag = s.noise(31.0, 3.2, 0.62, 0.48, drag_p)
    drag_fine = s.noise(83.0, 2.1, 0.58, 0.27, drag_p)

    ground_edge = s.smooth(s.z, 0.016, 0.002)
    heavy_contact = s.maximum(
        s.mul(corner, low),
        s.mul(ground_edge, 0.72)
    )

    contact_patches = s.patches([
        ((-0.263, -0.237, 0.010), (0.066, 0.035, 0.019), 1.00),
        (( 0.278, -0.232, 0.007), (0.038, 0.042, 0.014), 0.81),
        (( 0.216,  0.239, 0.010), (0.088, 0.026, 0.023), 0.94),
        ((-0.298,  0.181, 0.008), (0.025, 0.066, 0.018), 0.73),
        (( 0.034, -0.241, 0.004), (0.087, 0.017, 0.011), 0.77),
        ((-0.133,  0.240, 0.007), (0.038, 0.018, 0.014), 0.63),
    ])
    heavy_contact = s.maximum(heavy_contact, contact_patches)

    dragged = s.add(
        s.mul(drag, 0.59),
        s.add(s.mul(drag_fine, 0.22), s.mul(broad, 0.19))
    )
    rub = s.mul(heavy_contact, s.smooth(dragged, 0.29, 0.62))
    pale = s.mul(heavy_contact, s.smooth(dragged, 0.48, 0.67))
    colour = s.mix(colour, "#83B0A1", s.mul(rub, 0.84))
    colour = s.mix(colour, "#C0CFBA", s.mul(pale, 0.79))

    # Larger isolated rubs occur at rope, hand and neighbouring tote contact.
    impacts = s.patches([
        ((-0.212, -0.251, 0.089), (0.056, 0.019, 0.027), 0.78),
        (( 0.128, -0.250, 0.034), (0.069, 0.023, 0.018), 0.63),
        (( 0.279,  0.239, 0.079), (0.045, 0.038, 0.045), 0.82),
        ((-0.305, -0.154, 0.064), (0.022, 0.049, 0.025), 0.76),
        ((-0.070,  0.254, 0.118), (0.087, 0.016, 0.020), 0.55),
    ])

    abrasion_n = s.noise(
        41.0, 3.0, 0.62, 0.45,
        s.vmul(s.p, (0.56, 0.71, 2.0))
    )
    impacts = s.mul(
        impacts,
        s.smooth(
            s.add(s.mul(abrasion_n, 0.74), s.mul(grain, 0.26)),
            0.34, 0.67
        )
    )
    colour = s.mix(colour, "#8BAFA0", s.mul(impacts, 0.64))

    if raised:
        hand_zone = s.mul(
            s.smooth(ax, 0.273, 0.318),
            s.smooth(ay, 0.180, 0.035)
        )
        rim_rubs = s.patches([
            ((-0.242, -0.252, 0.146), (0.083, 0.022, 0.014), 0.90),
            (( 0.054, -0.256, 0.145), (0.078, 0.019, 0.017), 0.61),
            (( 0.308,  0.175, 0.147), (0.032, 0.079, 0.012), 0.84),
            ((-0.312, -0.032, 0.144), (0.025, 0.105, 0.018), 0.73),
            (( 0.167,  0.255, 0.146), (0.090, 0.022, 0.015), 0.47),
        ])

        exposure = s.add(
            0.085,
            s.add(
                s.mul(top, 0.15),
                s.add(s.mul(corner, 0.21), s.mul(hand_zone, 0.19))
            )
        )
        exposure = s.maximum(exposure, rim_rubs)
        wear = s.mul(
            exposure,
            s.smooth(
                s.add(s.mul(abrasion_n, 0.70), s.mul(broad, 0.30)),
                0.29, 0.65
            )
        )
        colour = s.mix(colour, "#78A99A", s.mul(wear, 0.79))
        chalk = s.mul(wear, s.smooth(grain, 0.43, 0.69))
        colour = s.mix(colour, "#BCCAB6", s.mul(chalk, 0.43))
    else:
        wear = s.mul(impacts, 0.41)
        chalk = pale

    dirt = s.mul(
        s.smooth(middle, 0.52, 0.74),
        s.smooth(s.z, 0.110, 0.008)
    )
    colour = s.mix(colour, "#344F43", s.mul(dirt, 0.27))

    wet_p = s.warp(8.0, (0.034, 0.034, 0.012))
    wet_n = s.noise(8.8, 3.0, 0.60, 0.42, wet_p)
    wet = s.smooth(
        s.add(s.mul(wet_n, 0.69), s.mul(middle, 0.31)),
        0.33, 0.65
    )
    colour = s.mix(colour, "#0C5959", s.mul(wet, 0.12))

    rough = s.add(0.365, s.mul(grain, 0.106))
    rough = s.sub(rough, s.mul(wet, 0.205))
    rough = s.add(rough, s.mul(salt, 0.18))
    rough = s.add(rough, s.mul(rub, 0.17))
    rough = s.sub(rough, s.mul(wear, 0.050))

    height = s.add(
        s.mul(grain, 0.40),
        s.add(s.mul(salt, 0.23), s.mul(drag_fine, 0.085))
    )
    height = s.sub(height, s.mul(chalk, 0.23))
    height = s.sub(height, s.mul(impacts, 0.13))

    return s.finish(colour, rough, 0.0, height, 0.00028, 0.33)


# ---------------------------------------------------------------------------
# Wet interior walls
# ---------------------------------------------------------------------------

def interior_material():
    s = Surface("FishTote | Brine and residue on inside walls", "#117A79")
    colour, broad, middle, grain = plastic_base(s)

    ax, ay = s.absolute(s.x), s.absolute(s.y)
    low = s.smooth(s.z, 0.115, 0.035)
    foot = s.smooth(s.z, 0.059, 0.035)
    corner = s.mul(
        s.smooth(ax, 0.219, 0.289),
        s.smooth(ay, 0.147, 0.232)
    )

    smear_p = s.vmul(s.p, (1.0, 1.0, 0.19))
    smear = s.noise(32.0, 3.4, 0.61, 0.39, smear_p)
    residue = s.mul(
        low,
        s.smooth(
            s.add(s.mul(smear, 0.60), s.mul(broad, 0.40)),
            0.33, 0.66
        )
    )
    pooled = s.mul(
        s.maximum(foot, s.mul(corner, low)),
        s.smooth(middle, 0.34, 0.64)
    )

    colour = s.mix(colour, "#416B59", s.mul(residue, 0.44))
    colour = s.mix(colour, "#84957D", s.mul(pooled, 0.39))

    tide_height = s.add(0.050, s.mul(s.sub(broad, 0.5), 0.038))
    tide = s.smooth(
        s.absolute(s.sub(s.z, tide_height)),
        0.0015, 0.006, 1.0, 0.0
    )
    tide = s.mul(tide, s.smooth(smear, 0.40, 0.65))
    colour = s.mix(colour, "#9EAD91", s.mul(tide, 0.23))

    water = s.smooth(
        s.add(s.mul(middle, 0.47), s.mul(broad, 0.53)),
        0.29, 0.65
    )
    rough = s.add(0.306, s.mul(grain, 0.085))
    rough = s.sub(rough, s.mul(water, 0.135))
    rough = s.sub(rough, s.mul(residue, 0.065))
    rough = s.sub(rough, s.mul(pooled, 0.049))
    rough = s.maximum(0.085, rough)

    height = s.add(
        s.mul(grain, 0.29),
        s.add(s.mul(residue, 0.17), s.mul(pooled, 0.19))
    )
    return s.finish(colour, rough, 0.0, height, 0.00022, 0.30)


# ---------------------------------------------------------------------------
# Flat scored floor with irregular fish residue
# ---------------------------------------------------------------------------

def floor_material():
    s = Surface("FishTote | Worked wet floor and embedded scales", "#147974")
    colour, broad, middle, grain = plastic_base(s)

    ax, ay = s.absolute(s.x), s.absolute(s.y)
    edge = s.maximum(
        s.smooth(ax, 0.214, 0.294),
        s.smooth(ay, 0.160, 0.237)
    )
    corner = s.mul(
        s.smooth(ax, 0.177, 0.287),
        s.smooth(ay, 0.127, 0.234)
    )

    # Elongated, overlapping slime films with soft, irregular boundaries.
    slime_p = s.warp(6.8, (0.057, 0.046, 0.0))
    smear_p = s.vmul(slime_p, (0.64, 1.56, 1.0))
    smear = s.noise(11.0, 3.7, 0.62, 0.61, smear_p)
    cloud = s.noise(32.0, 3.0, 0.62, 0.32, smear_p)

    film_p = s.warp(11.0, (0.013, 0.017, 0.0))

    film_a = floor_stroke(
        s, film_p, -0.088, -0.064, 0.31,
        0.177, 0.024, 0.045, 0.38
    )
    film_b = floor_stroke(
        s, film_p, 0.109, 0.091, -0.65,
        0.111, -0.021, 0.031, 0.50
    )
    film_c = floor_stroke(
        s, film_p, 0.149, -0.148, 0.13,
        0.110, 0.014, 0.022, 0.42
    )
    film = s.maximum(
        s.mul(film_a, 0.89),
        s.maximum(s.mul(film_b, 0.73), s.mul(film_c, 0.66))
    )

    slime_field = s.add(
        s.add(s.mul(smear, 0.48), s.mul(cloud, 0.19)),
        s.add(
            s.mul(film, 0.23),
            s.add(s.mul(edge, 0.14), s.mul(corner, 0.18))
        )
    )
    slime = s.smooth(slime_field, 0.32, 0.62)
    thick = s.smooth(slime_field, 0.52, 0.77)

    colour = s.mix(colour, "#315F55", s.mul(slime, 0.40))
    colour = s.mix(colour, "#7E9278", s.mul(thick, 0.49))
    colour = s.mix(colour, "#6D9380", s.mul(film, 0.19))

    # Unequal abrasion fields around previous cutting and unloading areas.
    worked = s.patches([
        ((-0.104, -0.057, 0.034), (0.136, 0.063, 0.010), 0.92),
        (( 0.104,  0.084, 0.034), (0.081, 0.054, 0.010), 0.71),
        (( 0.167, -0.104, 0.034), (0.070, 0.043, 0.010), 0.58),
        ((-0.209,  0.123, 0.034), (0.041, 0.066, 0.010), 0.54),
    ])
    scuff_n = s.noise(
        48.0, 2.8, 0.59, 0.41,
        s.vmul(slime_p, (0.40, 1.0, 1.0))
    )
    scuff = s.mul(worked, s.smooth(scuff_n, 0.30, 0.68))
    colour = s.mix(colour, "#619B8A", s.mul(scuff, 0.37))

    # Each knife mark has an independent bearing, curvature, length,
    # tapered end and strength. The physical groove remains shallow.
    cut_p = s.warp(18.0, (0.0032, 0.0032, 0.0))

    cuts = [
        (-0.109, -0.052,  0.294, 0.088,  0.0060, 0.00240, 0.81, 0.57),
        (-0.127, -0.057,  0.551, 0.041, -0.0035, 0.00215, 0.46, 0.40),
        (-0.067, -0.072, -0.683, 0.053,  0.0046, 0.00238, 0.65, 0.61),
        (-0.028, -0.040,  1.128, 0.028, -0.0022, 0.00212, 0.49, 0.45),
        (-0.138, -0.093,  2.208, 0.021,  0.0018, 0.00225, 0.37, 0.52),
        (-0.043,  0.008, -0.936, 0.098, -0.0075, 0.00252, 0.62, 0.49),
        ( 0.084,  0.094,  2.832, 0.052, -0.0040, 0.00218, 0.51, 0.64),
        ( 0.113,  0.073,  1.770, 0.029,  0.0028, 0.00226, 0.43, 0.43),
        ( 0.122,  0.106,  0.409, 0.063, -0.0061, 0.00231, 0.66, 0.52),
        ( 0.097,  0.066, -0.327, 0.022,  0.0017, 0.00224, 0.40, 0.36),
        ( 0.151, -0.106, -0.718, 0.045,  0.0041, 0.00244, 0.72, 0.59),
        ( 0.177, -0.104,  0.958, 0.021, -0.0019, 0.00214, 0.43, 0.51),
        ( 0.139, -0.125,  2.882, 0.027, -0.0025, 0.00222, 0.46, 0.44),
        (-0.204,  0.121,  1.142, 0.041, -0.0030, 0.00218, 0.42, 0.63),
        (-0.187,  0.092,  2.442, 0.022,  0.0016, 0.00214, 0.33, 0.48),
        (-0.037,  0.151, -0.171, 0.062,  0.0051, 0.00223, 0.34, 0.45),
        ( 0.024, -0.158,  0.214, 0.031, -0.0021, 0.00219, 0.35, 0.42),
        ( 0.206,  0.026,  1.471, 0.036,  0.0030, 0.00226, 0.38, 0.57),
    ]

    cuts_light = None
    cuts_dark = None
    for i, (x, y, angle, length, bow, width, visibility, fade) in enumerate(cuts):
        mark = floor_stroke(
            s, cut_p, x, y, angle, length, bow, width, fade
        )
        mark = s.mul(mark, visibility)
        if i in (2, 4, 7, 10, 14, 17):
            cuts_dark = mark if cuts_dark is None else s.maximum(cuts_dark, mark)
        else:
            cuts_light = mark if cuts_light is None else s.maximum(cuts_light, mark)

    cuts_all = s.maximum(cuts_light, cuts_dark)
    softened = s.sub(1.0, s.mul(thick, 0.38))
    light = s.mul(cuts_light, softened)
    dark = s.mul(cuts_dark, softened)

    colour = s.mix(colour, "#78A699", s.mul(light, 0.47))
    colour = s.mix(colour, "#174F4C", s.mul(dark, 0.54))

    # Irregular accumulations of fine flattened scales in the wet corners.
    # These are surface detail and leave the measured floor perfectly flat.
    scale_zone = s.patches([
        ((-0.267, -0.213, 0.034), (0.035, 0.022, 0.010), 1.00),
        ((-0.279, -0.181, 0.034), (0.014, 0.027, 0.010), 0.76),
        ((-0.242, -0.226, 0.034), (0.022, 0.011, 0.010), 0.62),
        (( 0.270,  0.211, 0.034), (0.024, 0.024, 0.010), 0.99),
        (( 0.238,  0.224, 0.034), (0.032, 0.013, 0.010), 0.74),
        (( 0.277, -0.208, 0.034), (0.016, 0.023, 0.010), 0.75),
        ((-0.265,  0.221, 0.034), (0.024, 0.013, 0.010), 0.58),
    ])

    scale_p = s.warp(24.0, (0.0048, 0.0048, 0.0))
    scale_p = s.vmul(scale_p, (0.89, 1.16, 1.0))

    cells = s.node("ShaderNodeTexVoronoi")
    cells.voronoi_dimensions = '2D'
    cells.feature = 'F1'
    cells.distance = 'EUCLIDEAN'
    s.connect(scale_p, cells.inputs["Vector"])
    cells.inputs["Scale"].default_value = 104.0
    cells.inputs["Randomness"].default_value = 1.0

    luminance = s.node("ShaderNodeRGBToBW")
    s.connect(cells.outputs["Color"], luminance.inputs[0])
    cell_random = luminance.outputs[0]

    flake_radius = s.add(0.19, s.mul(cell_random, 0.16))
    flake = s.smooth(
        cells.outputs["Distance"],
        s.mul(flake_radius, 0.42), flake_radius,
        1.0, 0.0
    )
    flake = s.mul(flake, s.smooth(cell_random, 0.34, 0.58))
    flakes = s.mul(flake, scale_zone)

    flake_colour = s.mix("#77938A", "#C2CCB9", cell_random)
    colour = s.mix(colour, flake_colour, s.mul(flakes, 0.79))

    rough = s.add(0.336, s.mul(grain, 0.081))
    rough = s.sub(rough, s.mul(slime, 0.177))
    rough = s.sub(rough, s.mul(thick, 0.064))
    rough = s.sub(rough, s.mul(film, 0.065))
    rough = s.add(rough, s.mul(cuts_all, 0.084))
    rough = s.add(rough, s.mul(scuff, 0.044))
    rough = s.sub(rough, s.mul(flakes, 0.061))
    rough = s.maximum(0.075, rough)

    height = s.add(
        s.mul(grain, 0.19),
        s.add(s.mul(slime, 0.22), s.mul(cloud, 0.10))
    )
    height = s.add(height, s.mul(film, 0.14))
    height = s.sub(height, s.mul(cuts_all, 0.54))
    height = s.add(height, s.mul(flakes, 0.31))

    return s.finish(colour, rough, 0.0, height, 0.00034, 0.39)


# ---------------------------------------------------------------------------
# Handle materials
# ---------------------------------------------------------------------------

def bracket_material():
    s = Surface("FishTote | Chipped yellow cast brackets", "#D6A32C")
    broad = s.noise(13.0, 3.6, 0.62, 0.27)
    middle = s.noise(47.0, 3.1, 0.60, 0.35)
    grain = s.noise(162.0, 2.2, 0.59)

    colour = s.mix("#9D6719", "#DEAC31", s.smooth(broad, 0.23, 0.62))
    colour = s.mix(
        colour, "#E6C16A",
        s.mul(s.smooth(middle, 0.44, 0.73), 0.47)
    )

    outer = s.smooth(s.absolute(s.x), 0.322, 0.360)
    top = s.smooth(s.z, 0.080, 0.115)
    lower = s.smooth(s.z, 0.069, 0.039)
    edge_dist = s.absolute(s.sub(s.absolute(s.y), 0.098))
    edges = s.smooth(edge_dist, 0.008, 0.014)

    exposure = s.maximum(outer, s.maximum(top, lower))
    exposure = s.add(s.mul(exposure, 0.54), s.mul(edges, 0.46))

    damage = s.add(
        s.add(s.mul(middle, 0.53), s.mul(grain, 0.17)),
        s.add(s.mul(broad, 0.30), s.mul(exposure, 0.225))
    )
    chips = s.smooth(damage, 0.655, 0.758)
    undercoat = s.smooth(damage, 0.604, 0.720)
    colour = s.mix(colour, "#917033", s.mul(undercoat, 0.70))

    oxide = s.mix("#624329", "#8C6841", s.smooth(middle, 0.30, 0.61))
    metal = s.mix(oxide, "#92988F", s.smooth(grain, 0.38, 0.67))
    colour = s.mix(colour, metal, chips)

    dirt = s.mul(
        s.smooth(broad, 0.50, 0.71),
        s.smooth(s.absolute(s.x), 0.342, 0.306)
    )
    colour = s.mix(colour, "#554E35", s.mul(dirt, 0.59))

    rough = s.add(0.345, s.mul(grain, 0.15))
    rough = s.add(rough, s.mul(undercoat, 0.095))
    rough = s.sub(rough, s.mul(s.smooth(broad, 0.29, 0.58), 0.13))
    metallic = s.mul(chips, 0.65)
    height = s.sub(s.mul(grain, 0.36), s.mul(chips, 0.49))

    return s.finish(colour, rough, metallic, height, 0.00030, 0.38)


def grip_material():
    s = Surface("FishTote | Worn wet elastomer", "#252E2C")
    broad = s.noise(14.0, 3.4, 0.62, 0.31)
    grain = s.noise(202.0, 2.6, 0.59)
    rub_p = s.vmul(s.p, (1.0, 0.27, 1.0))
    rubbed = s.noise(66.0, 2.7, 0.58, 0.26, rub_p)

    colour = s.mix("#111919", "#303A37", s.smooth(broad, 0.23, 0.67))

    palms = s.smooth(s.absolute(s.y), 0.084, 0.022)
    polished = s.mul(palms, s.smooth(rubbed, 0.27, 0.68))
    colour = s.mix(colour, "#4C534D", s.mul(polished, 0.46))

    dirt = s.mul(
        s.smooth(s.absolute(s.y), 0.058, 0.084),
        s.smooth(grain, 0.34, 0.68)
    )
    colour = s.mix(colour, "#675F48", s.mul(dirt, 0.33))

    rough = s.add(0.385, s.mul(grain, 0.14))
    rough = s.sub(rough, s.mul(polished, 0.22))
    rough = s.sub(rough, s.mul(broad, 0.087))
    height = s.add(s.mul(grain, 0.62), s.mul(rubbed, 0.20))

    return s.finish(colour, rough, 0.0, height, 0.00031, 0.41)


def steel_material():
    s = Surface("FishTote | Brine-stained steel fasteners", "#7F8985")
    broad = s.noise(29.0, 3.4, 0.61, 0.26)
    grain = s.noise(191.0, 2.3, 0.58)
    colour = s.mix("#515B59", "#B0B9AF", s.smooth(broad, 0.26, 0.70))

    tarnish = s.smooth(s.add(broad, s.mul(grain, 0.38)), 0.765, 0.925)
    colour = s.mix(colour, "#755034", s.mul(tarnish, 0.74))
    rough = s.add(0.230, s.mul(grain, 0.20))
    rough = s.add(rough, s.mul(tarnish, 0.18))
    metallic = s.sub(0.91, s.mul(tarnish, 0.47))

    return s.finish(colour, rough, metallic, grain, 0.00012, 0.26)


def scale_material(name, dark, light):
    s = Surface(name, light)
    mottling = s.noise(126.0, 2.2, 0.57, 0.26)
    tiny = s.noise(239.0, 1.8, 0.54)
    colour = s.mix(dark, light, s.smooth(mottling, 0.26, 0.65))
    colour = s.mix(
        colour, "#E0E0CD",
        s.mul(s.smooth(tiny, 0.42, 0.70), 0.31)
    )
    rough = s.add(0.105, s.mul(tiny, 0.135))
    return s.finish(colour, rough, 0.29, tiny, 0.00006, 0.19)


materials = [
    exterior_material(False),
    exterior_material(True),
    interior_material(),
    floor_material(),
    bracket_material(),
    grip_material(),
    steel_material(),
    scale_material("FishTote | Silver cod scales", "#738F8A", "#C0CEC2"),
    scale_material("FishTote | Olive cod scales", "#61796A", "#A0B29A"),
    scale_material("FishTote | Pearl cod scales", "#91A9A1", "#D4D7C3"),
]

BODY = 0
CROWN = 1
INNER = 2
FLOOR = 3
YELLOW = 4
GRIP = 5
STEEL = 6
SILVER = 7
OLIVE = 8
PEARL = 9

# ---------------------------------------------------------------------------
# Mesh construction utilities
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_smoothing = []


def vertex(co):
    vertices.append(tuple(co))
    return len(vertices) - 1


def face(indices, material=BODY, smooth=True):
    indices = tuple(indices)
    if len(indices) >= 3 and len(set(indices)) == len(indices):
        faces.append(indices)
        face_materials.append(material)
        face_smoothing.append(smooth)


def bridge(a, b, material=BODY, smooth=True):
    assert len(a) == len(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), material, smooth)


def closed_loft(rings, material, cap_material=None, smooth=True):
    if cap_material is None:
        cap_material = material
    for a, b in zip(rings[:-1], rings[1:]):
        bridge(a, b, material, smooth)
    face(tuple(reversed(rings[0])), cap_material, False)
    face(rings[-1], cap_material, False)


def flat_fan(ring, centre, material):
    c = vertex(centre)
    for i in range(len(ring)):
        face((c, ring[i], ring[(i + 1) % len(ring)]), material, False)


# ---------------------------------------------------------------------------
# Continuous moulded shell
# ---------------------------------------------------------------------------

CORNER_STEPS = 7
DRAIN_CENTRES = (-0.214, 0.214)
DRAIN_HALF_PATCH = 0.016

# Half width, half depth, corner radius, elevation, incoming material.
# The cross section runs from the recessed underside around the outside,
# through the rolled return, then down into the flat interior floor.

profiles = [
    (0.2790, 0.2190, 0.0210, 0.0045, BODY),
    (0.2820, 0.2220, 0.0220, 0.0040, BODY),
    (0.2860, 0.2260, 0.0230, 0.0000, BODY),
    (0.3000, 0.2400, 0.0260, 0.0000, BODY),
    (0.3018, 0.2418, 0.0260, 0.0016, BODY),
    (0.3030, 0.2430, 0.0260, 0.0040, BODY),
    (0.3030, 0.2430, 0.0260, 0.0090, BODY),
    (0.3020, 0.2420, 0.0260, 0.0105, BODY),
    (0.3010, 0.2410, 0.0260, 0.0110, BODY),
]


def outside_width(z):
    return 0.301 + (z - 0.011) * (0.010 / 0.115)


def outside_depth(z):
    return outside_width(z) - 0.060


def inside_width(z):
    return 0.296 + (z - 0.036) * (0.005 / 0.105)


def inside_depth(z):
    return 0.2395 + (z - 0.036) * (0.0065 / 0.105)


outer_drain_low = len(profiles)

for z in (0.036, 0.053):
    profiles.append((outside_width(z), outside_depth(z), 0.0260, z, BODY))

for z, depth, mat in (
    (0.0960, 0.0000, BODY),
    (0.0975, 0.0018, BODY),
    (0.0990, 0.0034, CROWN),
    (0.1040, 0.0034, CROWN),
    (0.1055, 0.0023, CROWN),
    (0.1070, 0.0000, BODY),
):
    profiles.append((
        outside_width(z) + depth,
        outside_depth(z) + depth,
        0.0260 + depth,
        z, mat
    ))

profiles.extend([
    (0.3110, 0.2510, 0.0260, 0.1260, BODY),
    (0.3125, 0.2525, 0.0270, 0.1280, BODY),
    (0.3145, 0.2545, 0.0280, 0.1280, BODY),
    (0.3160, 0.2560, 0.0290, 0.1265, BODY),
    (0.3160, 0.2560, 0.0290, 0.1195, BODY),
    (0.3170, 0.2570, 0.0300, 0.1180, BODY),
    (0.3186, 0.2586, 0.0310, 0.1180, CROWN),
    (0.3200, 0.2600, 0.0320, 0.1195, CROWN),
    (0.3200, 0.2600, 0.0320, 0.1460, CROWN),
    (0.3189, 0.2589, 0.0318, 0.1488, CROWN),
    (0.3160, 0.2560, 0.0305, 0.1500, CROWN),
    (0.3055, 0.2500, 0.0240, 0.1500, CROWN),
    (0.3030, 0.2480, 0.0225, 0.1490, CROWN),
    (0.3016, 0.2466, 0.0215, 0.1465, CROWN),
    (0.3010, 0.2460, 0.0210, 0.1410, INNER),
])

inner_drain_high = len(profiles)

profiles.extend([
    (inside_width(0.053), inside_depth(0.053), 0.01765, 0.0530, INNER),
    (0.2960, 0.2395, 0.0170, 0.0360, INNER),
    (0.2956, 0.2391, 0.0165, 0.0346, INNER),
    (0.2945, 0.2380, 0.0155, 0.0340, INNER),
])


def rounded_ring(w, d, radius, z):
    points = []
    drain_edges = {}

    for quadrant in range(4):
        cx = (w - radius) * (1.0 if quadrant in (0, 3) else -1.0)
        cy = (d - radius) * (1.0 if quadrant in (0, 1) else -1.0)

        for j in range(CORNER_STEPS + 1):
            angle = (quadrant + j / CORNER_STEPS) * PI * 0.5
            points.append(vertex((
                cx + radius * math.cos(angle),
                cy + radius * math.sin(angle),
                z
            )))

        if quadrant == 0:
            for c in (0.214, -0.214):
                points.append(vertex((c + DRAIN_HALF_PATCH, d, z)))
                drain_edges[(1, c)] = len(points) - 1
                points.append(vertex((c - DRAIN_HALF_PATCH, d, z)))

        elif quadrant == 2:
            for c in (-0.214, 0.214):
                points.append(vertex((c - DRAIN_HALF_PATCH, -d, z)))
                drain_edges[(-1, c)] = len(points) - 1
                points.append(vertex((c + DRAIN_HALF_PATCH, -d, z)))

    return points, drain_edges


shell_rings = []
shell_drain_edges = []

for w, d, radius, z, mat in profiles:
    ring, holes = rounded_ring(w, d, radius, z)
    shell_rings.append(ring)
    shell_drain_edges.append(holes)

RING_COUNT = len(shell_rings[0])
assert all(len(r) == RING_COUNT for r in shell_rings)

for i in range(len(shell_rings) - 1):
    a = shell_rings[i]
    b = shell_rings[i + 1]
    mat = profiles[i + 1][4]
    skip = set()

    if i == outer_drain_low or i == inner_drain_high:
        skip = set(shell_drain_edges[i].values())

    flat = abs(profiles[i][3] - profiles[i + 1][3]) < 1.0e-9

    for j in range(RING_COUNT):
        if j in skip:
            continue
        k = (j + 1) % RING_COUNT
        face((a[j], a[k], b[k], b[j]), mat, not flat)

flat_fan(shell_rings[0], (0.0, 0.0, 0.0045), BODY)
flat_fan(shell_rings[-1], (0.0, 0.0, 0.0340), FLOOR)


# ---------------------------------------------------------------------------
# Open drainage passages with rounded moulded mouths
# ---------------------------------------------------------------------------

def drain_ring(side, cx, inside, inset, rx, rz):
    result = []

    for j in range(12):
        angle = math.radians(-135.0 + 30.0 * j)
        z = 0.0430 + rz * math.sin(angle)
        x = cx - side * rx * math.cos(angle)

        if inside:
            depth = inside_depth(z) + inset
        else:
            depth = outside_depth(z) - inset

        result.append(vertex((x, side * depth, z)))

    return result


def bridge_drain_patch(rect, hole, material):
    for q in range(4):
        a = rect[q]
        b = rect[(q + 1) % 4]
        i = q * 3

        r0 = hole[i % 12]
        r1 = hole[(i + 1) % 12]
        r2 = hole[(i + 2) % 12]
        r3 = hole[(i + 3) % 12]

        face((a, b, r2), material)
        face((b, r3, r2), material)
        face((a, r2, r1), material)
        face((a, r1, r0), material)


for side in (-1, 1):
    for cx in DRAIN_CENTRES:
        edge = shell_drain_edges[outer_drain_low][(side, cx)]
        edge2 = (edge + 1) % RING_COUNT

        outer_rect = (
            shell_rings[outer_drain_low][edge],
            shell_rings[outer_drain_low][edge2],
            shell_rings[outer_drain_low + 1][edge2],
            shell_rings[outer_drain_low + 1][edge],
        )

        inner_rect = (
            shell_rings[inner_drain_high + 1][edge],
            shell_rings[inner_drain_high + 1][edge2],
            shell_rings[inner_drain_high][edge2],
            shell_rings[inner_drain_high][edge],
        )

        mouth_o = drain_ring(side, cx, False, 0.0, 0.0094, 0.0056)
        throat_o = drain_ring(side, cx, False, 0.00085, 0.0085, 0.0047)
        throat_i = drain_ring(side, cx, True, 0.00085, 0.0085, 0.0047)
        mouth_i = drain_ring(side, cx, True, 0.0, 0.0094, 0.0056)

        bridge_drain_patch(outer_rect, mouth_o, BODY)
        bridge(mouth_o, throat_o, CROWN)
        bridge(throat_o, throat_i, INNER)
        bridge(throat_i, mouth_i, INNER)
        bridge_drain_patch(inner_rect, mouth_i, INNER)


# ---------------------------------------------------------------------------
# Integral external reinforcing ribs
# ---------------------------------------------------------------------------

def rib_section(half_width, depth):
    b = half_width
    bevel = min(0.0020, depth * 0.64, b * 0.48)

    return [
        (-b, -0.00135),
        (-b, depth - bevel),
        (-b + bevel * 0.31, depth - bevel * 0.31),
        (-b + bevel, depth),
        ( b - bevel, depth),
        ( b - bevel * 0.31, depth - bevel * 0.31),
        ( b, depth - bevel),
        ( b, -0.00135),
    ]


def make_rib(normal, lateral, half_width, short=False, corner=False):
    nx, ny = normal
    tx, ty = -ny, nx

    if short:
        stations = [
            (0.0098, 0.0014, 0.66),
            (0.0138, 0.0040, 0.84),
            (0.0200, 0.0067, 1.00),
            (0.0325, 0.0067, 1.00),
            (0.0385, 0.0040, 0.95),
            (0.0420, 0.0010, 0.80),
        ]
    else:
        stations = [
            (0.0098, 0.0014, 0.68),
            (0.0140, 0.0042, 0.86),
            (0.0225, 0.0077, 1.00),
            (0.1120, 0.0077, 1.00),
            (0.1205, 0.0060, 1.04),
            (0.1295, 0.0046, 1.13),
        ]

    rings = []
    for z, depth, wf in stations:
        w = outside_width(z)
        d = outside_depth(z)

        if corner:
            bx = math.copysign(w - 0.0260, nx) + nx * 0.0260
            by = math.copysign(d - 0.0260, ny) + ny * 0.0260
        elif abs(nx) > 0.5:
            bx, by = nx * w, lateral
        else:
            bx, by = lateral, ny * d

        ring = []
        for sideways, outward in rib_section(half_width * wf, depth):
            ring.append(vertex((
                bx + tx * sideways + nx * outward,
                by + ty * sideways + ny * outward,
                z
            )))
        rings.append(ring)

    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(8):
            j = (i + 1) % 8
            mat = CROWN if i in (1, 2, 3, 4, 5) else BODY
            face((a[i], a[j], b[j], b[i]), mat)

    face(tuple(reversed(rings[0])), BODY, False)
    face(rings[-1], BODY, False)


for sy in (-1, 1):
    for x, width in (
        (-0.260, 0.0070),
        (-0.171, 0.0066),
        (-0.112, 0.0060),
        (-0.043, 0.0064),
        ( 0.043, 0.0064),
        ( 0.112, 0.0060),
        ( 0.171, 0.0066),
        ( 0.260, 0.0070),
    ):
        make_rib((0.0, float(sy)), x, width)

for sx in (-1, 1):
    for y in (-0.202, -0.146, 0.146, 0.202):
        make_rib((float(sx), 0.0), y, 0.0065)

    for y in (-0.098, 0.098):
        make_rib((float(sx), 0.0), y, 0.0070, short=True)

for sx in (-1, 1):
    for sy in (-1, 1):
        q = 1.0 / math.sqrt(2.0)
        make_rib((sx * q, sy * q), 0.0, 0.0062, corner=True)


# ---------------------------------------------------------------------------
# Yellow cast handle brackets
# ---------------------------------------------------------------------------

def inset_polygon_2d(poly, inset):
    result = []
    count = len(poly)

    signed_area = sum(
        poly[i][0] * poly[(i + 1) % count][1]
        - poly[(i + 1) % count][0] * poly[i][1]
        for i in range(count)
    )
    orientation = 1.0 if signed_area > 0.0 else -1.0

    for i in range(count):
        prev = Vector(poly[(i - 1) % count])
        curr = Vector(poly[i])
        nxt = Vector(poly[(i + 1) % count])

        e1 = (curr - prev).normalized()
        e2 = (nxt - curr).normalized()
        n1 = Vector((-e1.y, e1.x)) * orientation
        n2 = Vector((-e2.y, e2.x)) * orientation

        denom = max(0.20, 1.0 + n1.dot(n2))
        p = curr + (n1 + n2) * (inset / denom)
        result.append((p.x, p.y))

    return result


def bracket(sx, centre_y):
    section = [
        (0.3020, 0.0390),
        (0.3120, 0.0390),
        (0.3160, 0.0420),
        (0.3200, 0.0550),
        (0.3290, 0.0640),
        (0.3540, 0.0650),
        (0.3610, 0.0720),
        (0.3610, 0.0990),
        (0.3550, 0.1060),
        (0.3290, 0.1080),
        (0.3220, 0.1170),
        (0.3070, 0.1170),
    ]

    rings = []
    for offset, inset in (
        (-0.0140, 0.00165),
        (-0.01225, 0.0000),
        ( 0.01225, 0.0000),
        ( 0.0140, 0.00165),
    ):
        poly = inset_polygon_2d(section, inset)
        rings.append([
            vertex((sx * x, centre_y + offset, z))
            for x, z in poly
        ])

    closed_loft(rings, YELLOW)


for sx in (-1, 1):
    for sy in (-1, 1):
        bracket(sx, sy * 0.098)


# ---------------------------------------------------------------------------
# Oval hand grips with moulded shoulders
# ---------------------------------------------------------------------------

def hand_grip(sx):
    stations = [
        (-0.0880, 0.0079, 0.0113),
        (-0.0835, 0.0090, 0.0132),
        (-0.0790, 0.0100, 0.0139),
        (-0.0720, 0.0099, 0.0136),
        (-0.0600, 0.0094, 0.0127),
        ( 0.0600, 0.0094, 0.0127),
        ( 0.0720, 0.0099, 0.0136),
        ( 0.0790, 0.0100, 0.0139),
        ( 0.0835, 0.0090, 0.0132),
        ( 0.0880, 0.0079, 0.0113),
    ]

    rings = []
    steps = 16

    for y, rx, rz in stations:
        ring = []
        for j in range(steps):
            angle = TAU * j / steps
            ca, sa = math.cos(angle), math.sin(angle)
            u = math.copysign(abs(ca) ** 0.83, ca)
            v = math.copysign(abs(sa) ** 0.83, sa)

            ring.append(vertex((
                sx * (0.3520 + rx * u),
                y,
                0.0850 + rz * v
            )))
        rings.append(ring)

    closed_loft(rings, GRIP)


hand_grip(-1)
hand_grip(1)


# ---------------------------------------------------------------------------
# Retaining washers and hexagonal fasteners
# ---------------------------------------------------------------------------

def axial_loft(origin, axis, stations, sides, material, phase=0.0):
    origin = Vector(origin)
    axis = Vector(axis).normalized()

    reference = Vector((0.0, 0.0, 1.0))
    if abs(axis.dot(reference)) > 0.95:
        reference = Vector((0.0, 1.0, 0.0))

    u = axis.cross(reference).normalized()
    v = axis.cross(u).normalized()

    rings = []
    for offset, radius in stations:
        centre = origin + axis * offset
        ring = []

        for i in range(sides):
            angle = phase + TAU * i / sides
            p = centre + radius * (
                u * math.cos(angle) + v * math.sin(angle)
            )
            ring.append(vertex(p))

        rings.append(ring)

    closed_loft(rings, material, smooth=(sides > 6))


for sx in (-1, 1):
    for sy in (-1, 1):
        pivot = (sx * 0.3490, sy * 0.1120, 0.0850)
        pivot_axis = (0.0, float(sy), 0.0)

        axial_loft(
            pivot, pivot_axis,
            [
                (-0.00075, 0.0071),
                ( 0.00000, 0.0081),
                ( 0.00130, 0.0081),
                ( 0.00180, 0.0075),
            ],
            12, STEEL, 0.11
        )

        axial_loft(
            pivot, pivot_axis,
            [
                (0.00120, 0.0054),
                (0.00410, 0.0054),
                (0.00475, 0.0047),
            ],
            6, STEEL, rng.uniform(0.0, PI / 3.0)
        )

        lower_axis = Vector((sx * 13.0, 0.0, -4.0)).normalized()
        lower = (sx * 0.3180, sy * 0.0980, 0.0485)

        axial_loft(
            lower, lower_axis,
            [
                (-0.0008, 0.0058),
                ( 0.0007, 0.0064),
                ( 0.0014, 0.0059),
            ],
            10, STEEL, 0.19
        )

        axial_loft(
            lower, lower_axis,
            [
                (0.0009, 0.0044),
                (0.0036, 0.0044),
                (0.00415, 0.0038),
            ],
            6, STEEL, rng.uniform(0.0, PI / 3.0)
        )


# ---------------------------------------------------------------------------
# Individual thin cod scales gathered in the corner margins
# ---------------------------------------------------------------------------

def scale_shape(radius_a, radius_b, angle):
    shape = []
    count = 7
    ca, sa = math.cos(angle), math.sin(angle)

    for j in range(count):
        theta = TAU * j / count
        a, b = math.cos(theta), math.sin(theta)
        irregularity = rng.uniform(0.93, 1.045)

        x = radius_a * a * irregularity
        y = radius_b * b * (1.0 + 0.17 * a) * irregularity
        shape.append((x * ca - y * sa, x * sa + y * ca))

    return shape


def choose_scale_material():
    v = rng.random()
    if v < 0.48:
        return SILVER
    if v < 0.80:
        return OLIVE
    return PEARL


def scale_chip(centre, tangent_a, tangent_b, normal, shape, material):
    centre = Vector(centre)
    tangent_a = Vector(tangent_a).normalized()
    tangent_b = Vector(tangent_b).normalized()
    normal = Vector(normal).normalized()

    bottom = []
    top = []
    count = len(shape)
    rise = rng.uniform(0.00016, 0.00029)
    phase = rng.uniform(0.0, TAU)

    for i, (a, b) in enumerate(shape):
        p = centre + tangent_a * a + tangent_b * b
        wave = 0.000043 * math.sin(phase + TAU * i / count)
        bottom.append(vertex(p - normal * 0.000090))
        top.append(vertex(p + normal * (rise + wave)))

    bridge(bottom, top, material)
    face(tuple(reversed(bottom)), material, False)

    crown = vertex(
        centre + normal * (rise + rng.uniform(0.00012, 0.00027))
    )
    for i in range(count):
        face((top[i], top[(i + 1) % count], crown), material, True)


floor_occupied = []

# The unequal cluster sizes reflect the way residue collects after tipping.
floor_clusters = [
    (-1, -1, 10, 7),
    ( 1, -1,  3, 2),
    (-1,  1,  2, 2),
    ( 1,  1,  7, 5),
]

for sx, sy, count_x, count_y in floor_clusters:
    for x_edge, wanted in ((True, count_x), (False, count_y)):
        made = 0
        attempts = 0

        while made < wanted and attempts < 280:
            attempts += 1

            if x_edge:
                x = sx * rng.uniform(0.29040, 0.29150)
                y = sy * (0.2190 - 0.0440 * rng.random() ** 1.8)
                ra = rng.uniform(0.00155, 0.00228)
                rb = rng.uniform(0.00245, 0.00425)
                angle = rng.uniform(-0.39, 0.39)
            else:
                x = sx * (0.2770 - 0.0470 * rng.random() ** 1.9)
                y = sy * rng.uniform(0.23495, 0.23560)
                ra = rng.uniform(0.00240, 0.00415)
                rb = rng.uniform(0.00140, 0.00194)
                angle = rng.uniform(-0.30, 0.30)

            shape = scale_shape(ra, rb, angle)
            good = True

            for dx, dy in shape:
                px, py = abs(x + dx), abs(y + dy)

                if x_edge and px <= 0.28758:
                    good = False
                    break
                if not x_edge and py <= 0.23258:
                    good = False
                    break

                qx = max(0.0, px - 0.2790)
                qy = max(0.0, py - 0.2225)
                if qx * qx + qy * qy > 0.01520 ** 2:
                    good = False
                    break

            if not good:
                continue

            if any(
                (x - xx) ** 2 + (y - yy) ** 2 < 0.00212 ** 2
                for xx, yy in floor_occupied
            ):
                continue

            floor_occupied.append((x, y))

            scale_chip(
                (x, y, 0.034015),
                (1.0, 0.0, 0.0),
                (0.0, 1.0, 0.0),
                (0.0, 0.0, 1.0),
                shape, choose_scale_material()
            )
            made += 1


# Damp scales adhered to both faces near each interior corner.
wall_clusters = [
    (-1, -1, 7, 4),
    ( 1, -1, 3, 1),
    (-1,  1, 2, 1),
    ( 1,  1, 5, 4),
]

slope_x = 0.005 / 0.105
slope_y = 0.0065 / 0.105

for sx, sy, x_count, y_count in wall_clusters:
    for x_wall, count in ((True, x_count), (False, y_count)):
        occupied = []
        made = 0
        attempts = 0

        while made < count and attempts < 150:
            attempts += 1
            z = 0.0408 + 0.0200 * rng.random() ** 1.75
            distance = 0.0330 * rng.random() ** 1.65

            if any(
                (distance - dd) ** 2 + (z - zz) ** 2 < 0.0033 ** 2
                for dd, zz in occupied
            ):
                continue

            occupied.append((distance, z))

            if x_wall:
                centre = (
                    sx * (inside_width(z) - 0.000015),
                    sy * (0.2155 - distance),
                    z
                )
                normal = Vector((-float(sx), 0.0, slope_x)).normalized()
                tangent_a = Vector((0.0, 1.0, 0.0))
                tangent_b = Vector((sx * slope_x, 0.0, 1.0)).normalized()
            else:
                centre = (
                    sx * (0.2720 - distance),
                    sy * (inside_depth(z) - 0.000015),
                    z
                )
                normal = Vector((0.0, -float(sy), slope_y)).normalized()
                tangent_a = Vector((1.0, 0.0, 0.0))
                tangent_b = Vector((0.0, sy * slope_y, 1.0)).normalized()

            shape = scale_shape(
                rng.uniform(0.00195, 0.00305),
                rng.uniform(0.00270, 0.00405),
                rng.uniform(-1.25, 1.25)
            )

            scale_chip(
                centre, tangent_a, tangent_b, normal,
                shape, choose_scale_material()
            )
            made += 1


# ---------------------------------------------------------------------------
# Assemble one mesh and establish outward normals
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("FishTote")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for polygon, mat, smooth in zip(mesh.polygons, face_materials, face_smoothing):
    polygon.material_index = mat
    polygon.use_smooth = smooth

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

assert all(e.is_manifold for e in bm.edges), \
    "An open or non-manifold construction edge was found."

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Check the signed volume of each closed component independently.
# A local origin preserves precision for the small, thin scale meshes.

unseen = set(bm.faces)

while unseen:
    seed = unseen.pop()
    component = [seed]
    pending = [seed]

    while pending:
        current = pending.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in unseen:
                    unseen.remove(neighbour)
                    component.append(neighbour)
                    pending.append(neighbour)

    origin = component[0].verts[0].co.copy()
    volume6 = 0.0

    for f in component:
        coords = [v.co - origin for v in f.verts]
        a = coords[0]
        for k in range(1, len(coords) - 1):
            volume6 += a.dot(coords[k].cross(coords[k + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

sharp_cosine = math.cos(math.radians(48.0))

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        edge.smooth = False
        continue

    f1, f2 = edge.link_faces
    edge.smooth = (
        f1.smooth and f2.smooth
        and f1.normal.dot(f2.normal) > sharp_cosine
    )

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)
assert triangle_count <= 10000, \
    "FishTote exceeds the 10,000 triangle limit."


# ---------------------------------------------------------------------------
# Verify the physical fitting dimensions
# ---------------------------------------------------------------------------

minimum = Vector((
    min(v.co.x for v in mesh.vertices),
    min(v.co.y for v in mesh.vertices),
    min(v.co.z for v in mesh.vertices),
))

maximum = Vector((
    max(v.co.x for v in mesh.vertices),
    max(v.co.y for v in mesh.vertices),
    max(v.co.z for v in mesh.vertices),
))

eps = 0.000002

assert abs(minimum.x + 0.3620) < eps
assert abs(maximum.x - 0.3620) < eps
assert abs(minimum.y + 0.2600) < eps
assert abs(maximum.y - 0.2600) < eps
assert abs(minimum.z) < eps
assert abs(maximum.z - 0.1500) < eps

ground = [v.co for v in mesh.vertices if abs(v.co.z) < eps]
assert abs(max(v.x for v in ground) - 0.3000) < eps
assert abs(min(v.x for v in ground) + 0.3000) < eps
assert abs(max(v.y for v in ground) - 0.2400) < eps
assert abs(min(v.y for v in ground) + 0.2400) < eps

# Account for the straight chords of the rounded interior corners.
for w, d, radius, z, mat in profiles[inner_drain_high - 1:]:
    qx = max(0.0, 0.2875 - (w - radius))
    qy = max(0.0, 0.2325 - (d - radius))
    safe_radius = radius * math.cos(PI / (4.0 * CORNER_STEPS))
    assert qx * qx + qy * qy < safe_radius ** 2

for poly in mesh.polygons:
    if poly.material_index in (YELLOW, GRIP, STEEL):
        assert all(mesh.vertices[i].co.z < 0.1250 for i in poly.vertices)

    if poly.material_index in (SILVER, OLIVE, PEARL):
        for i in poly.vertices:
            p = mesh.vertices[i].co
            assert abs(p.x) > 0.2875 or abs(p.y) > 0.2325

    if poly.material_index == FLOOR:
        assert all(
            abs(mesh.vertices[i].co.z - 0.0340) < eps
            for i in poly.vertices
        )

# All components share one mesh and a common object-coordinate system.
# No UV map or rendering dependencies are created.

tote = bpy.data.objects.new("FishTote", mesh)
bpy.context.scene.collection.objects.link(tote)

tote.location = (0.0, 0.0, 0.0)
tote.rotation_euler = (0.0, 0.0, 0.0)
tote.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = tote
tote.select_set(True)
