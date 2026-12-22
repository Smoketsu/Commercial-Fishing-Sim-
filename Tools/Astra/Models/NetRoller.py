import bpy
import math
import random
from mathutils import Vector

# NetRoller
# Overall envelope 520 x 190 x 190 mm.
# Axis along X, front toward -Y, lowest point at Z = 0.

random.seed(482731)

PI = math.pi
TAU = 2.0 * PI
CZ = 0.095
RIB_ANGLE = math.radians(132.0)
PHASE = RIB_ANGLE - PI

# ------------------------------------------------------------
# Procedural material construction
# ------------------------------------------------------------

class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)

        tree = self.mat.node_tree
        tree.nodes.clear()
        self.nodes = tree.nodes
        self.links = tree.links
        self.count = 0

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

        tex = self.node("ShaderNodeTexCoord")
        self.p = self.vec("SUBTRACT", tex.outputs["Object"], (0, 0, CZ))

        sep = self.node("ShaderNodeSeparateXYZ")
        self.set(sep.inputs[0], self.p)
        self.x = sep.outputs[0]
        self.y = sep.outputs[1]
        self.z = sep.outputs[2]
        self.ax = self.absolute(self.x)
        self.ay = self.absolute(self.y)
        self.az = self.absolute(self.z)
        self.r = self.length(self.vec("MULTIPLY", self.p, (0, 1, 1)))

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        i = self.count
        self.count += 1
        n.location = ((i // 15) * 245, -(i % 15) * 235)
        if label:
            n.label = label
        return n

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            if socket.type == 'RGBA':
                if isinstance(value, (float, int)):
                    value = (value, value, value, 1.0)
                elif len(value) == 3:
                    value = (*value, 1.0)
            socket.default_value = value

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def absolute(self, a):
        return self.op("ABSOLUTE", a)

    def inv(self, a):
        return self.sub(1.0, a)

    def centered(self, a):
        return self.sub(a, 0.5)

    def sum(self, *items):
        result = items[0]
        for item in items[1:]:
            result = self.add(result, item)
        return result

    def product(self, *items):
        result = items[0]
        for item in items[1:]:
            result = self.mul(result, item)
        return result

    def maxof(self, *items):
        result = items[0]
        for item in items[1:]:
            result = self.maximum(result, item)
        return result

    def vec(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        return n.outputs[0]

    def length(self, v):
        n = self.node("ShaderNodeVectorMath")
        n.operation = "LENGTH"
        self.set(n.inputs[0], v)
        return n.outputs["Value"]

    def distance2(self, a, b):
        return self.op("SQRT", self.add(self.mul(a, a), self.mul(b, b)))

    def smooth(self, value, low, high):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.set(n.inputs[0], value)
        self.set(n.inputs[1], low)
        self.set(n.inputs[2], high)
        self.set(n.inputs[3], 0.0)
        self.set(n.inputs[4], 1.0)
        return n.outputs[0]

    def fall(self, value, low, high):
        return self.inv(self.smooth(value, low, high))

    def band(self, value, a, b, c, d):
        return self.mul(self.smooth(value, a, b), self.fall(value, c, d))

    def noise(self, scale, detail=4.0, rough=0.63, distortion=0.0,
              stretch=None, label=""):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        if hasattr(n, "normalize"):
            n.normalize = True
        coord = self.p
        if stretch is not None:
            coord = self.vec("MULTIPLY", coord, stretch)
        self.set(n.inputs["Vector"], coord)
        self.set(n.inputs["Scale"], scale)
        self.set(n.inputs["Detail"], detail)
        self.set(n.inputs["Roughness"], rough)
        self.set(n.inputs["Distortion"], distortion)
        return n.outputs["Fac"]

    def mix(self, a, b, factor, blend='MIX'):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = blend
        n.use_clamp = False
        self.set(n.inputs[0], factor)
        self.set(n.inputs[1], a)
        self.set(n.inputs[2], b)
        return n.outputs[0]

    def scale_color(self, color, value):
        return self.mix(color, value, 1.0, "MULTIPLY")

    def finish(self, color, metal, rough, height, strength, distance):
        bump = self.node("ShaderNodeBump", "Fine surface relief")
        self.set(bump.inputs["Height"], height)
        self.set(bump.inputs["Strength"], strength)
        self.set(bump.inputs["Distance"], distance)

        self.set(self.bsdf.inputs["Base Color"], color)
        self.set(self.bsdf.inputs["Metallic"], metal)
        self.set(self.bsdf.inputs["Roughness"], rough)
        self.set(self.bsdf.inputs["Normal"], bump.outputs["Normal"])

        right = (self.count // 15 + 2) * 245
        self.bsdf.location = (right, 0)
        self.out.location = (right + 340, 0)
        return self.mat


# ------------------------------------------------------------
# Faded marine enamel, safety paint and welded steel
# ------------------------------------------------------------

def make_paint():
    s = Surface("NetRoller | Marine enamel and welds",
                (0.032, 0.096, 0.064))

    r = s.r
    x = s.ax
    y = s.y
    z = s.z
    ay = s.ay
    az = s.az

    weather = s.noise(16, 5, 0.68, 0.3, label="Uneven weathering")
    oxidation = s.noise(43, 5, 0.7, 0.42, label="Old corrosion")
    chips = s.noise(191, 4, 0.67, 0.23, label="Broken paint boundaries")
    grit = s.noise(870, 3, 0.66, 0.12, label="Pitted primer")
    grain = s.noise(2250, 2, 0.61, 0.0, label="Enamel grain")

    streak = s.noise(
        1.0, 4, 0.68, 0.6, (45, 425, 12),
        "Vertical salt tracks"
    )
    fine_streak = s.noise(
        1.0, 3, 0.6, 0.2, (120, 1550, 24),
        "Fine runoff"
    )

    # Distance to the actual six fastener centres on either flange.
    bolt_r = 0.062
    bolt_d0 = s.distance2(s.sub(ay, bolt_r), z)
    bolt_d1 = s.distance2(
        s.sub(ay, bolt_r * 0.5),
        s.sub(az, bolt_r * math.sqrt(3.0) * 0.5)
    )
    bolt_d = s.minimum(bolt_d0, bolt_d1)

    plate_face = s.smooth(x, 0.2050, 0.2069)
    bolt_zone = s.product(
        s.fall(bolt_d, 0.0101, 0.0175),
        plate_face,
        s.fall(x, 0.2075, 0.211)
    )

    nipple_d = s.distance2(y, s.sub(z, 0.0280))
    nipple_zone = s.mul(
        s.fall(nipple_d, 0.0053, 0.0095),
        s.smooth(x, 0.220, 0.2228)
    )

    # Abrasion follows the rim, turned shoulders, fasteners and weld toes.
    outer_edge = s.product(
        s.smooth(r, 0.0885, 0.0938),
        s.add(
            0.52,
            s.mul(0.48, s.maximum(
                s.fall(x, 0.1940, 0.1990),
                s.smooth(x, 0.2010, 0.2057)
            ))
        )
    )

    hub_edge = s.product(
        s.smooth(x, 0.2168, 0.2220),
        s.smooth(r, 0.0300, 0.0364)
    )
    hub_inner = s.product(
        s.smooth(x, 0.2205, 0.2228),
        s.fall(r, 0.021, 0.0255)
    )
    weld_zone = s.product(
        s.band(r, 0.0368, 0.0378, 0.0427, 0.0455),
        s.band(x, 0.2054, 0.2068, 0.2120, 0.2150)
    )
    weld_toe = s.product(
        s.band(r, 0.0400, 0.0416, 0.0433, 0.0450),
        plate_face
    )

    end_edge = s.product(
        s.smooth(x, 0.2580, 0.2598),
        s.smooth(r, 0.0128, 0.0166)
    )
    bore_edge = s.product(
        s.smooth(x, 0.2580, 0.2599),
        s.fall(r, 0.0050, 0.0072)
    )

    contact = s.maxof(
        outer_edge,
        hub_edge,
        s.mul(hub_inner, 0.89),
        s.mul(weld_zone, 0.56),
        s.mul(weld_toe, 0.76),
        s.mul(bolt_zone, 0.95),
        s.mul(nipple_zone, 0.85),
        end_edge,
        s.mul(bore_edge, 0.88)
    )

    # Yellow wraps around the exposed moving rim.
    boundary = s.sum(
        r,
        s.mul(s.centered(oxidation), 0.0021),
        s.mul(s.centered(chips), 0.00085)
    )
    yellow = s.smooth(boundary, 0.0797, 0.0802)

    fade = s.smooth(
        s.sum(
            weather,
            s.mul(s.centered(oxidation), 0.46),
            s.mul(s.centered(grit), 0.15),
            s.mul(z, 0.72)
        ),
        0.29, 0.73
    )

    green = s.mix(
        (0.008, 0.034, 0.021),
        (0.060, 0.146, 0.103),
        fade
    )
    ochre = s.mix(
        (0.39, 0.164, 0.009),
        (0.895, 0.547, 0.071),
        fade
    )
    paint = s.mix(green, ochre, yellow)

    # Variable-sized nested erosion exposes old paint, primer and steel.
    damage = s.sum(
        s.mul(contact, 0.795),
        s.mul(s.centered(weather), 0.46),
        s.mul(s.centered(oxidation), 0.92),
        s.mul(s.centered(chips), 0.78),
        s.mul(s.centered(grit), 0.50)
    )

    eligible = s.smooth(contact, 0.16, 0.39)
    old_layer = s.product(
        s.smooth(damage, 0.425, 0.505),
        eligible,
        yellow
    )
    primer = s.mul(s.smooth(damage, 0.545, 0.594), eligible)
    broken = s.mul(s.smooth(damage, 0.644, 0.690), eligible)
    rubbed = s.product(
        s.smooth(damage, 0.768, 0.849),
        s.smooth(contact, 0.58, 0.94),
        s.fall(oxidation, 0.49, 0.70)
    )

    paint = s.mix(paint, green, old_layer)

    primer_color = s.mix(
        (0.106, 0.121, 0.111),
        (0.260, 0.276, 0.248),
        chips
    )
    rust_color = s.mix(
        (0.040, 0.012, 0.004),
        (0.286, 0.083, 0.017),
        s.smooth(s.add(oxidation, s.mul(s.centered(grit), 0.65)),
                 0.29, 0.73)
    )
    metal_color = s.mix(
        (0.205, 0.221, 0.212),
        (0.568, 0.594, 0.567),
        grit
    )

    paint = s.mix(paint, primer_color, primer)
    paint = s.mix(paint, rust_color, broken)
    paint = s.mix(paint, metal_color, rubbed)

    # Runoff is sourced at the actual joints and washer positions.
    def drip(y_dist, source_z, width, reach):
        dz = s.sub(source_z, z)
        spread = s.add(
            width,
            s.mul(s.smooth(dz, 0.0, reach), 0.0035)
        )
        transverse = s.fall(y_dist, width * 0.22, spread)
        vertical = s.band(dz, -0.002, 0.003, reach * 0.47, reach)
        return s.mul(transverse, vertical)

    drop_side = drip(
        s.absolute(s.sub(ay, 0.062)), 0.0, 0.0105, 0.061
    )
    drop_upper = drip(
        s.absolute(s.sub(ay, 0.031)),
        0.0536936, 0.0100, 0.075
    )
    drop_lower = drip(
        s.absolute(s.sub(ay, 0.031)),
        -0.0536936, 0.0095, 0.043
    )
    drop_hub = s.product(
        s.fall(ay, 0.031, 0.043),
        s.fall(z, -0.043, -0.024),
        s.smooth(z, -0.092, -0.062)
    )
    drop_grease = s.mul(
        drip(ay, 0.028, 0.0048, 0.045),
        s.smooth(x, 0.221, 0.2229)
    )

    runoff = s.product(
        s.maxof(drop_side, drop_upper, drop_lower,
                drop_hub, drop_grease),
        plate_face,
        s.fall(x, 0.224, 0.227)
    )

    trails = s.smooth(
        s.sum(
            streak,
            s.mul(s.centered(fine_streak), 0.5),
            s.mul(s.centered(oxidation), 0.27)
        ),
        0.41, 0.69
    )
    tea = s.product(runoff, trails, 0.60)
    paint = s.mix(paint, (0.128, 0.050, 0.017), tea)

    salt_source = s.maxof(
        runoff,
        s.mul(bolt_zone, 0.86),
        s.mul(weld_zone, 0.58),
        s.mul(nipple_zone, 0.81)
    )
    salt = s.product(
        salt_source,
        s.smooth(
            s.sum(
                fine_streak,
                s.mul(s.centered(streak), 0.75),
                s.mul(s.centered(grit), 0.48)
            ), 0.54, 0.75
        ),
        0.68
    )
    paint = s.mix(paint, (0.455, 0.473, 0.402), salt)

    # Dark damp seams and accumulated lubricant.
    joint = s.maxof(
        s.product(
            s.fall(bolt_d, 0.0107, 0.0129),
            plate_face,
            s.fall(x, 0.2072, 0.2100)
        ),
        nipple_zone,
        s.mul(hub_inner, 0.80),
        s.mul(weld_toe, 0.52)
    )
    paint = s.scale_color(paint, s.sub(1.0, s.mul(joint, 0.49)))

    wet = s.smooth(
        s.add(s.mul(z, -8.2), s.mul(s.centered(weather), 0.71)),
        0.035, 0.70
    )
    paint = s.scale_color(paint, s.sub(1.0, s.mul(wet, 0.27)))

    rough = s.sum(
        0.515,
        s.mul(s.centered(weather), 0.26),
        s.mul(s.centered(grit), 0.13),
        s.mul(primer, 0.062),
        s.mul(broken, 0.105),
        s.mul(rubbed, -0.365),
        s.mul(salt, 0.19),
        s.mul(wet, -0.205),
        s.mul(joint, -0.08)
    )
    rough = s.maximum(0.145, s.minimum(rough, 0.87))
    metallic = s.mul(rubbed, 0.94)

    # Fine irregular weld ripples remain below the painted surface.
    bead_noise = s.noise(
        335, 3, 0.69, 0.45, label="Weld puddle texture"
    )
    relief = s.sum(
        s.mul(grain, 0.20),
        s.mul(grit, 0.15),
        s.mul(chips, 0.075),
        s.mul(primer, -0.21),
        s.mul(broken, -0.31),
        s.mul(salt, 0.095),
        s.product(weld_zone, bead_noise, 0.56),
        s.product(broken, grit, 0.20)
    )

    return s.finish(paint, metallic, rough, relief, 0.46, 0.00046)


# ------------------------------------------------------------
# Vulcanised rubber sleeve with polished net-contact tracks
# ------------------------------------------------------------

def make_rubber():
    s = Surface("NetRoller | Worn black vulcanised rubber",
                (0.023, 0.027, 0.025))

    bloom = s.noise(11.8, 5, 0.69, 0.48, label="Rubber bloom")
    scuff = s.noise(51, 5, 0.68, 0.65, label="Uneven abrasion")
    fleck = s.noise(284, 4, 0.7, 0.35, label="Embedded grit")
    pores = s.noise(1750, 3, 0.72, 0.13, label="Rubber pores")
    micro = s.noise(3800, 2, 0.62, 0.0, label="Fine grain")

    circum = s.noise(
        1.0, 3, 0.66, 0.18, (1250, 19, 19),
        "Circumferential rubbing"
    )
    axial = s.noise(
        1.0, 4, 0.65, 0.24, (15, 700, 700),
        "Longitudinal cuts"
    )
    bands = s.noise(
        1.0, 4, 0.64, 0.34, (68, 5.7, 5.7),
        "Changing net load"
    )
    runoff = s.noise(
        1.0, 4, 0.68, 0.52, (343, 137, 10),
        "Dried seawater"
    )

    shoulder = s.smooth(s.ax, 0.162, 0.1915)
    seam = s.smooth(s.ax, 0.1882, 0.1930)
    crown = s.smooth(s.r, 0.0860, 0.0930)

    # Different widths and positions of the major polished tracks.
    track_a = s.fall(s.absolute(s.add(s.x, 0.074)), 0.012, 0.053)
    track_b = s.fall(s.absolute(s.sub(s.x, 0.038)), 0.005, 0.032)
    track_c = s.fall(s.absolute(s.sub(s.x, 0.119)), 0.008, 0.027)

    load = s.sum(
        s.mul(track_a, 0.32),
        s.mul(track_b, 0.25),
        s.mul(track_c, 0.18),
        s.mul(crown, 0.43),
        s.mul(shoulder, 0.14),
        s.mul(s.centered(bands), 0.95),
        s.mul(s.centered(scuff), 0.64),
        s.mul(s.centered(bloom), 0.40)
    )
    polish = s.smooth(load, 0.045, 0.63)

    base = s.mix(
        (0.0068, 0.0083, 0.0077),
        (0.038, 0.043, 0.039),
        s.smooth(
            s.sum(
                bloom,
                s.mul(s.centered(scuff), 0.4),
                s.mul(s.centered(fleck), 0.24)
            ), 0.25, 0.78
        )
    )

    worn_rubber = s.mix(
        (0.011, 0.013, 0.012),
        (0.050, 0.053, 0.047),
        s.smooth(
            s.add(scuff, s.mul(s.centered(circum), 0.65)),
            0.28, 0.76
        )
    )
    base = s.mix(base, worn_rubber, polish)

    # Broken, directional hairline scores in the rubber.
    score = s.product(
        s.smooth(circum, 0.621, 0.72),
        s.smooth(scuff, 0.33, 0.59),
        s.add(0.22, s.mul(polish, 0.78))
    )
    cuts = s.product(
        s.smooth(axial, 0.65, 0.742),
        s.smooth(fleck, 0.40, 0.65),
        s.add(0.28, s.mul(crown, 0.72))
    )
    base = s.mix(base, (0.080, 0.082, 0.073), s.mul(score, 0.39))
    base = s.mix(base, (0.003, 0.004, 0.0035), s.mul(cuts, 0.75))

    salt_zone = s.maximum(
        s.mul(shoulder, 0.97),
        s.product(
            s.fall(s.z, -0.039, 0.045),
            s.smooth(bloom, 0.49, 0.71),
            0.43
        )
    )
    salt = s.product(
        salt_zone,
        s.smooth(
            s.sum(
                runoff,
                s.mul(s.centered(fleck), 0.6),
                s.mul(s.centered(pores), 0.36)
            ),
            0.56, 0.76
        ),
        s.sub(1.0, s.mul(polish, 0.72))
    )
    base = s.mix(base, (0.194, 0.206, 0.172), s.mul(salt, 0.54))

    # The lower portion stays damp between uses.
    wet = s.smooth(
        s.sum(
            s.mul(s.z, -8.0),
            s.mul(s.centered(bloom), 0.84),
            s.mul(s.centered(scuff), 0.23)
        ), -0.14, 0.61
    )
    base = s.scale_color(
        base,
        s.product(
            s.sub(1.0, s.mul(wet, 0.31)),
            s.sub(1.0, s.mul(seam, 0.65))
        )
    )

    rough = s.sum(
        0.598,
        s.mul(s.centered(scuff), 0.27),
        s.mul(s.centered(pores), 0.115),
        s.mul(polish, -0.225),
        s.mul(wet, -0.188),
        s.mul(salt, 0.17),
        s.mul(score, 0.045)
    )
    rough = s.maximum(0.165, s.minimum(rough, 0.81))

    relief = s.sum(
        s.mul(pores, 0.39),
        s.mul(micro, 0.18),
        s.mul(fleck, 0.16),
        s.mul(circum, 0.115),
        s.mul(score, -0.32),
        s.mul(cuts, -0.48),
        s.mul(salt, 0.13)
    )

    return s.finish(base, 0.0, rough, relief, 0.43, 0.00031)


# ------------------------------------------------------------
# Turned journals, zinc-plated fasteners and grease fittings
# ------------------------------------------------------------

def make_hardware():
    s = Surface("NetRoller | Machined and plated steel",
                (0.255, 0.266, 0.245))

    x = s.ax
    r = s.r

    tarnish = s.noise(90, 5, 0.71, 0.43, label="Tarnished plating")
    pits = s.noise(680, 4, 0.68, 0.27, label="Corrosion pits")
    fine = s.noise(2700, 2, 0.65, 0.08, label="Metal grain")
    oil = s.noise(36, 4, 0.65, 0.53, label="Lubricant")
    turning = s.noise(
        1.0, 3, 0.62, 0.04, (2850, 8, 8),
        "Turning marks"
    )

    shaft = s.product(
        s.fall(r, 0.0190, 0.0220),
        s.smooth(x, 0.2226, 0.2254)
    )
    bearing_track = s.mul(
        shaft, s.band(x, 0.225, 0.231, 0.245, 0.249)
    )
    groove = s.mul(
        shaft, s.band(x, 0.2488, 0.2495, 0.2513, 0.2520)
    )
    bore = s.product(
        shaft, s.fall(r, 0.0020, 0.0052),
        s.smooth(x, 0.2558, 0.2574)
    )
    washer = s.product(
        s.smooth(r, 0.047, 0.051),
        s.fall(x, 0.2088, 0.20935)
    )
    bolt = s.product(
        s.smooth(r, 0.047, 0.051),
        s.smooth(x, 0.2087, 0.2094)
    )
    nipple = s.product(
        s.band(r, 0.0207, 0.0221, 0.0344, 0.0360),
        s.smooth(x, 0.2220, 0.2230)
    )
    nipple_base = s.mul(nipple, s.fall(x, 0.2268, 0.2274))
    nipple_tip = s.mul(nipple, s.smooth(x, 0.2352, 0.2357))

    steel = s.mix(
        (0.147, 0.164, 0.153),
        (0.471, 0.497, 0.477),
        s.smooth(
            s.add(tarnish, s.mul(s.centered(pits), 0.28)),
            0.26, 0.74
        )
    )
    journal_color = s.mix(
        (0.268, 0.298, 0.292),
        (0.582, 0.612, 0.592),
        s.add(0.16, s.mul(turning, 0.73))
    )
    steel = s.mix(steel, journal_color, shaft)

    plated = s.mix(
        (0.152, 0.154, 0.119),
        (0.498, 0.473, 0.344),
        tarnish
    )
    steel = s.mix(steel, plated, s.mul(bolt, 0.64))
    steel = s.mix(steel, (0.102, 0.119, 0.104), s.mul(washer, 0.75))
    steel = s.mix(steel, (0.380, 0.264, 0.095), s.mul(nipple_base, 0.81))

    # Corrosion concentrates under washers and at non-running shoulders.
    vulnerable = s.maxof(
        washer,
        s.mul(bolt, 0.66),
        s.mul(nipple_base, 0.73),
        s.product(shaft, s.fall(x, 0.2257, 0.2304)),
        s.mul(groove, 0.62)
    )

    rust = s.product(
        vulnerable,
        s.smooth(
            s.sum(
                tarnish,
                s.mul(s.centered(pits), 0.81),
                s.mul(s.centered(fine), 0.24)
            ), 0.52, 0.72
        )
    )
    corrosion = s.mix(
        (0.048, 0.014, 0.004),
        (0.262, 0.074, 0.016),
        pits
    )
    steel = s.mix(steel, corrosion, rust)

    grease = s.maxof(
        groove,
        s.mul(bore, 0.91),
        s.product(shaft, s.fall(x, 0.2258, 0.2308), 0.86),
        s.product(nipple, s.band(x, 0.2268, 0.2281, 0.2305, 0.2320)),
        s.mul(nipple_tip, 0.64),
        s.mul(washer, 0.33)
    )
    grease = s.mul(grease, s.add(0.54, s.mul(oil, 0.44)))
    steel = s.mix(steel, (0.012, 0.014, 0.009), grease)

    wet = s.smooth(s.mul(s.z, -1.0), 0.009, 0.070)
    rough = s.sum(
        0.365,
        s.mul(s.centered(tarnish), 0.29),
        s.mul(s.centered(fine), 0.075),
        s.mul(rust, 0.35),
        s.mul(washer, 0.080),
        s.mul(bearing_track, -0.162),
        s.mul(grease, -0.12),
        s.mul(wet, -0.07)
    )
    rough = s.maximum(0.125, s.minimum(rough, 0.83))
    metallic = s.product(
        0.94,
        s.sub(1.0, s.mul(rust, 0.96)),
        s.sub(1.0, s.mul(grease, 0.85))
    )

    relief = s.sum(
        s.mul(fine, 0.21),
        s.mul(pits, 0.20),
        s.product(shaft, turning, 0.31),
        s.product(rust, pits, 0.53),
        s.mul(rust, -0.19)
    )

    return s.finish(steel, metallic, rough, relief, 0.35, 0.00019)


materials = [make_rubber(), make_paint(), make_hardware()]

RUBBER = 0
PAINT = 1
STEEL = 2


# ------------------------------------------------------------
# Mesh construction
# ------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_smooth = []
vertex_normals = []


def vertex(co, normal=None):
    index = len(vertices)
    vertices.append(tuple(co))
    if normal is None:
        vertex_normals.append(None)
    else:
        vertex_normals.append(tuple(Vector(normal).normalized()))
    return index


def face(indices, material, smooth=True, reverse=False):
    indices = list(indices)
    if reverse:
        indices.reverse()
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smooth.append(smooth)


class Ring:
    def __init__(self, indices, angles):
        self.ids = indices
        self.angles = angles
        self.n = len(indices)


def circular_ring(x, radius, count, side=1, cy=0.0, cz=0.0,
                  phase=PHASE, normal=None, offsets=None):
    ids = []
    angles = []
    for i in range(count):
        a = TAU * i / count
        theta = phase + a
        c = math.cos(theta)
        sn = math.sin(theta)
        dx, dr = offsets[i] if offsets is not None else (0.0, 0.0)
        rr = radius + dr
        co = (side * (x + dx), cy + rr * c, CZ + cz + rr * sn)

        vn = None
        if normal is not None:
            na, nr = normal
            vn = (side * na, nr * c, nr * sn)

        ids.append(vertex(co, vn))
        angles.append(a)
    return Ring(ids, angles)


def bridge(a, b, material, side=1, smooth=True):
    # Advance around both contours by angular midpoint.
    # This also joins rings with different segment counts.
    i = 0
    j = 0
    while i < a.n or j < b.n:
        ai = a.ids[i % a.n]
        bj = b.ids[j % b.n]

        if i < a.n:
            a0 = a.angles[i]
            a1 = a.angles[i + 1] if i + 1 < a.n else TAU
            amid = (a0 + a1) * 0.5
        else:
            amid = 1.0e10

        if j < b.n:
            b0 = b.angles[j]
            b1 = b.angles[j + 1] if j + 1 < b.n else TAU
            bmid = (b0 + b1) * 0.5
        else:
            bmid = 1.0e10

        if abs(amid - bmid) < 1.0e-9:
            an = a.ids[(i + 1) % a.n]
            bn = b.ids[(j + 1) % b.n]
            face((ai, an, bn, bj), material, smooth, side < 0)
            i += 1
            j += 1
        elif amid < bmid:
            an = a.ids[(i + 1) % a.n]
            face((ai, an, bj), material, smooth, side < 0)
            i += 1
        else:
            bn = b.ids[(j + 1) % b.n]
            face((ai, bn, bj), material, smooth, side < 0)
            j += 1


def cap(ring, material, outward=1):
    face(ring.ids, material, False, outward < 0)


# ------------------------------------------------------------
# Rubber sleeve
# The single longitudinal traction rib is part of the sleeve.
# ------------------------------------------------------------

# The rib has broad, rounded roots and a flattened working crown.
rib_samples = [
    (-0.180, 0.00000),
    (-0.145, 0.00035),
    (-0.116, 0.00240),
    (-0.094, 0.00630),
    (-0.062, 0.00828),
    ( 0.000, 0.00866),
    ( 0.062, 0.00824),
    ( 0.094, 0.00618),
    ( 0.116, 0.00232),
    ( 0.145, 0.00031),
    ( 0.180, 0.00000),
]

sleeve_samples = []
for i in range(48):
    if i not in (23, 24, 25):
        sleeve_samples.append((TAU * i / 48, 0.0))

for angle, height in rib_samples:
    sleeve_samples.append((PI + angle, height))

sleeve_samples.sort(key=lambda t: t[0])

# Rounded sleeve ends and a subtle crown along the working surface.
sleeve_profile = [
    (-0.1930, 0.08200, 0.09),
    (-0.1919, 0.08455, 0.52),
    (-0.1893, 0.08555, 0.87),
    (-0.1810, 0.08577, 0.99),
    ( 0.0000, 0.08592, 1.00),
    ( 0.1810, 0.08574, 0.985),
    ( 0.1893, 0.08553, 0.85),
    ( 0.1919, 0.08451, 0.48),
    ( 0.1930, 0.08198, 0.08),
]

sleeve_rings = []
sleeve_coordinates = []

for row, (x, radius, rib_scale) in enumerate(sleeve_profile):
    ids = []
    angles = []
    points = []

    for a, h in sleeve_samples:
        theta = PHASE + a

        # Small differences between the two rib shoulders.
        hand_wear = (
            0.00013 * math.sin(x * 39.0 + 0.72)
            + 0.00009 * math.sin(x * 81.0 - 0.38)
        )
        rib_weight = h / 0.00866
        rr = radius + h * rib_scale + hand_wear * rib_weight

        # Slight moulding irregularity, kept below one tenth of a mm.
        rr += (
            0.000048 * math.sin(theta * 3.0 + x * 11.0)
            + 0.000032 * math.sin(theta * 7.0 - x * 9.0)
        )

        co = Vector((x, rr * math.cos(theta), CZ + rr * math.sin(theta)))
        points.append(co)
        ids.append(vertex(co))
        angles.append(a)

    sleeve_rings.append(Ring(ids, angles))
    sleeve_coordinates.append(points)


# Derive sleeve normals from its actual cross-section and axial profile.
for row, ring in enumerate(sleeve_rings):
    for i, vi in enumerate(ring.ids):
        p = sleeve_coordinates[row][i]
        prev_p = sleeve_coordinates[row][(i - 1) % ring.n]
        next_p = sleeve_coordinates[row][(i + 1) % ring.n]

        circum_tangent = (
            (p - prev_p).normalized() +
            (next_p - p).normalized()
        ).normalized()

        if row == 0:
            axial_tangent = (sleeve_coordinates[1][i] - p).normalized()
        elif row == len(sleeve_rings) - 1:
            axial_tangent = (p - sleeve_coordinates[row - 1][i]).normalized()
        else:
            axial_tangent = (
                (p - sleeve_coordinates[row - 1][i]).normalized()
                + (sleeve_coordinates[row + 1][i] - p).normalized()
            ).normalized()

        vn = circum_tangent.cross(axial_tangent).normalized()
        vertex_normals[vi] = tuple(vn)

for a, b in zip(sleeve_rings[:-1], sleeve_rings[1:]):
    bridge(a, b, RUBBER)


# ------------------------------------------------------------
# End plates, welded bearing bosses and machined axle journals
# ------------------------------------------------------------

def build_end(side, sleeve_end):
    count = 48

    # Form the raised weld as a continuous shallow fillet.
    # The three contours share broad puddle variations but have
    # separate smaller irregularities at their toes.
    phase_a = random.uniform(0, TAU)
    phase_b = random.uniform(0, TAU)
    phase_c = random.uniform(0, TAU)

    weld_outer = []
    weld_middle = []
    weld_inner = []

    for i in range(count):
        a = TAU * i / count
        broad = (
            0.00020 * math.sin(5.0 * a + phase_a)
            + 0.00015 * math.sin(9.0 * a + phase_b)
            + 0.00011 * math.sin(15.0 * a + phase_c)
        )
        irregular = random.uniform(-0.00019, 0.00019)

        weld_outer.append((
            0.0,
            broad + random.uniform(-0.00014, 0.00014)
        ))
        weld_middle.append((
            broad * 0.68 + irregular,
            broad * 0.72 + irregular * 0.55
        ))
        weld_inner.append((
            broad * 0.52 + random.uniform(-0.00012, 0.00012),
            broad * 0.38 + irregular * 0.35
        ))

    def ring(x, r, n, normal, offsets=None):
        return circular_ring(
            x, r, n, side=side, normal=normal, offsets=offsets
        )

    back = ring(0.1930, 0.0925, 48, (-1.0, 0.0))
    rim_a = ring(0.1955, 0.0950, 48, (0.0, 1.0))
    rim_b = ring(0.2045, 0.0950, 48, (0.0, 1.0))
    front = ring(0.2070, 0.0925, 48, (1.0, 0.0))

    weld_a = ring(0.2070, 0.04275, 48, (1.0, 0.0), weld_outer)
    weld_b = ring(0.2093, 0.04165, 48, (0.78, 0.63), weld_middle)
    weld_c = ring(0.2114, 0.03945, 48, (0.47, 0.88), weld_inner)
    weld_d = ring(0.2121, 0.03750, 48, (0.0, 1.0))

    boss_a = ring(0.2205, 0.03750, 24, (0.0, 1.0))
    boss_b = ring(0.2230, 0.03500, 24, (1.0, 0.0))
    boss_c = ring(0.2230, 0.02100, 24, (1.0, 0.0))

    shoulder = ring(0.2240, 0.01950, 24, (0.69, 0.72))
    shaft_a = ring(0.2250, 0.01850, 24, (0.0, 1.0))
    shaft_b = ring(0.2490, 0.01850, 24, (0.0, 1.0))

    # Shallow retaining-ring groove.
    groove_a = ring(0.24945, 0.01745, 24, (0.0, 1.0))
    groove_b = ring(0.25125, 0.01745, 24, (0.0, 1.0))
    shaft_c = ring(0.25170, 0.01850, 24, (0.0, 1.0))

    tip_a = ring(0.25850, 0.01850, 24, (0.0, 1.0))
    tip_b = ring(0.26000, 0.01700, 24, (1.0, 0.0))

    # Centre-drilled outer end.
    bore_a = ring(0.26000, 0.00500, 12, (1.0, 0.0))
    bore_b = ring(0.25700, 0.00200, 12, (0.70, -0.714))

    bridge(sleeve_end, back, PAINT, side, False)
    bridge(back, rim_a, PAINT, side)
    bridge(rim_a, rim_b, PAINT, side)
    bridge(rim_b, front, PAINT, side)
    bridge(front, weld_a, PAINT, side, False)

    bridge(weld_a, weld_b, PAINT, side)
    bridge(weld_b, weld_c, PAINT, side)
    bridge(weld_c, weld_d, PAINT, side)
    bridge(weld_d, boss_a, PAINT, side)
    bridge(boss_a, boss_b, PAINT, side)
    bridge(boss_b, boss_c, PAINT, side, False)

    bridge(boss_c, shoulder, PAINT, side)
    bridge(shoulder, shaft_a, STEEL, side)
    bridge(shaft_a, shaft_b, STEEL, side)

    bridge(shaft_b, groove_a, STEEL, side, False)
    bridge(groove_a, groove_b, STEEL, side)
    bridge(groove_b, shaft_c, STEEL, side, False)
    bridge(shaft_c, tip_a, STEEL, side)
    bridge(tip_a, tip_b, STEEL, side)
    bridge(tip_b, bore_a, PAINT, side, False)
    bridge(bore_a, bore_b, STEEL, side, False)
    cap(bore_b, STEEL, side)


build_end(-1, sleeve_rings[0])
build_end(1, sleeve_rings[-1])


# ------------------------------------------------------------
# Six captive hex bolts and washers per flange
# ------------------------------------------------------------

def build_fastener(side, theta):
    cy = 0.062 * math.cos(theta)
    cz = 0.062 * math.sin(theta)
    clocking = random.uniform(0.0, PI / 3.0)

    def ring(x, radius, n, normal=None):
        return circular_ring(
            x, radius, n,
            side=side, cy=cy, cz=cz,
            phase=clocking, normal=normal
        )

    # Washer is seated slightly into the painted flange.
    washer_back = ring(0.20665, 0.01075, 12, (0.0, 1.0))
    washer_front = ring(0.20900, 0.01075, 12, (0.0, 1.0))

    # Approximately 15 mm across flats.
    head_base = ring(0.20900, 0.00866, 6)
    head_top = ring(0.21455, 0.00866, 6)
    head_chamfer = ring(0.21565, 0.00742, 6)

    cap(washer_back, STEEL, -side)
    bridge(washer_back, washer_front, STEEL, side)
    bridge(washer_front, head_base, STEEL, side, False)
    bridge(head_base, head_top, STEEL, side, False)
    bridge(head_top, head_chamfer, STEEL, side, False)
    cap(head_chamfer, STEEL, side)


for side in (-1, 1):
    for i in range(6):
        build_fastener(side, TAU * i / 6.0)


# ------------------------------------------------------------
# Radially offset straight grease nipples on the two bosses
# ------------------------------------------------------------

def build_grease_nipple(side):
    cy = 0.0
    cz = 0.028
    clocking = random.uniform(0.0, PI / 3.0)

    def ring(x, radius, n, normal=None):
        return circular_ring(
            x, radius, n, side=side,
            cy=cy, cz=cz, phase=clocking, normal=normal
        )

    hex_back = ring(0.22270, 0.00570, 6)
    hex_front = ring(0.22700, 0.00570, 6)

    neck_a = ring(0.22700, 0.00365, 8, (0.0, 1.0))
    neck_b = ring(0.23000, 0.00265, 8, (0.0, 1.0))
    head_a = ring(0.23180, 0.00350, 8, (-0.18, 0.984))
    head_b = ring(0.23300, 0.00350, 8, (0.20, 0.98))
    head_c = ring(0.23555, 0.00205, 8, (0.76, 0.65))
    seat = ring(0.23555, 0.00108, 8, (1.0, 0.0))
    ball = ring(0.23593, 0.00069, 8, (0.82, 0.57))

    cap(hex_back, STEEL, -side)
    bridge(hex_back, hex_front, STEEL, side, False)
    bridge(hex_front, neck_a, STEEL, side, False)
    bridge(neck_a, neck_b, STEEL, side)
    bridge(neck_b, head_a, STEEL, side)
    bridge(head_a, head_b, STEEL, side)
    bridge(head_b, head_c, STEEL, side)
    bridge(head_c, seat, STEEL, side, False)
    bridge(seat, ball, STEEL, side)
    cap(ball, STEEL, side)


build_grease_nipple(-1)
build_grease_nipple(1)


# ------------------------------------------------------------
# Assemble one mesh and assign split normals.
# ------------------------------------------------------------

# Align the real lowest rim vertices with the ground plane.
# The angular sampling is shared by both flange rims.
lowest = min(v[2] for v in vertices)
if abs(lowest) > 1.0e-12:
    vertices = [(x, y, z - lowest) for x, y, z in vertices]

mesh = bpy.data.meshes.new("NetRoller")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for poly, material_index, smooth in zip(
        mesh.polygons, face_materials, face_smooth):
    poly.material_index = material_index
    poly.use_smooth = smooth

mesh.update()

# Keep the turned surfaces continuous while retaining the planar
# flange faces, hex flats, washer seats and groove shoulders.
loop_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

for poly in mesh.polygons:
    flat_normal = tuple(poly.normal)
    for li in poly.loop_indices:
        vi = mesh.loops[li].vertex_index
        vn = vertex_normals[vi]

        if poly.use_smooth and vn is not None:
            loop_normals[li] = vn
        else:
            loop_normals[li] = flat_normal

mesh.normals_split_custom_set(loop_normals)
mesh.update()

obj = bpy.data.objects.new("NetRoller", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

mesh.calc_loop_triangles()
triangle_count = len(mesh.loop_triangles)
assert triangle_count <= 5000, (
    "NetRoller triangle budget exceeded: " + str(triangle_count)
)

# Every connected shell is closed, including the recessed axle ends.
edge_usage = {}
edge_direction = {}

for polygon in mesh.polygons:
    ids = list(polygon.vertices)
    for i, a in enumerate(ids):
        b = ids[(i + 1) % len(ids)]
        key = (min(a, b), max(a, b))
        edge_usage[key] = edge_usage.get(key, 0) + 1
        edge_direction[key] = edge_direction.get(key, 0) + (
            1 if a < b else -1
        )

assert all(n == 2 for n in edge_usage.values()), "Open mesh boundary"
assert all(n == 0 for n in edge_direction.values()), "Inconsistent winding"

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
