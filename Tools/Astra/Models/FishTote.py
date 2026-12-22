import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(731924)
rng = random.Random(731924)
scale_rng = random.Random(583019)

PI = math.pi
TAU = 2.0 * PI

# FishTote
# Dimensions are expressed in metres.
# Half-width of the minimum two-texel scratch core.
TEXEL = 0.00074


# ---------------------------------------------------------------------------
# Procedural surface construction
# ---------------------------------------------------------------------------

def srgb(value):
    if not isinstance(value, str):
        return value
    value = value.lstrip("#")
    rgb = [int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        for v in rgb
    ) + (1.0,)


class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = srgb(preview)
        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()
        self.serial = 0

        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])

        coord = self.node("ShaderNodeTexCoord")
        self.p = coord.outputs["Object"]
        self.x, self.y, self.z = self.split(self.p)

    def node(self, kind):
        n = self.nodes.new(kind)
        self.serial += 1
        n.location = (
            -7400 + 230 * (self.serial % 31),
            3400 - 250 * (self.serial // 31)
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

    def madd(self, a, b, c):
        return self.math("MULTIPLY_ADD", a, b, c)

    def div(self, a, b):
        return self.math("DIVIDE", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def invert(self, a):
        return self.sub(1.0, a)

    def square(self, a):
        return self.mul(a, a)

    def clamp(self, a, low=0.0, high=1.0):
        return self.minimum(high, self.maximum(low, a))

    def peak(self, *values):
        result = values[0]
        for v in values[1:]:
            result = self.maximum(result, v)
        return result

    def total(self, *values):
        result = values[0]
        for v in values[1:]:
            result = self.add(result, v)
        return result

    def smooth(self, value, low, high, a=0.0, b=1.0):
        if isinstance(low, (int, float)) and isinstance(high, (int, float)):
            if low > high:
                low, high, a, b = high, low, b, a

        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True

        for i, v in enumerate((value, low, high, a, b)):
            self.connect(v, n.inputs[i])

        return n.outputs[0]

    def vec(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        self.connect(x, n.inputs[0])
        self.connect(y, n.inputs[1])
        self.connect(z, n.inputs[2])
        return n.outputs[0]

    def split(self, p):
        n = self.node("ShaderNodeSeparateXYZ")
        self.connect(p, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def vector(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = op
        self.connect(a, n.inputs[0])
        if b is not None:
            self.connect(b, n.inputs[1])
        if op in {'DOT_PRODUCT', 'LENGTH', 'DISTANCE'}:
            return n.outputs["Value"]
        return n.outputs["Vector"]

    def vmul(self, a, b):
        return self.vector("MULTIPLY", a, b)

    def vadd(self, a, b):
        return self.vector("ADD", a, b)

    def vsub(self, a, b):
        return self.vector("SUBTRACT", a, b)

    def dot(self, a, b):
        return self.vector("DOT_PRODUCT", a, b)

    def rotate(self, p, angle):
        n = self.node("ShaderNodeVectorRotate")
        n.rotation_type = 'Z_AXIS'
        self.connect(p, n.inputs["Vector"])
        self.connect(angle, n.inputs["Angle"])
        return n.outputs["Vector"]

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
        n.inputs["Roughness"].default_value = 0.56
        return n.outputs["Color"]

    def white(self, p):
        n = self.node("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = '3D'
        self.connect(p, n.inputs["Vector"])
        return n.outputs["Color"]

    def mix(self, a, b, factor):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.clamp_factor = True
        self.connect(factor, n.inputs[0])
        self.connect(a, n.inputs[6])
        self.connect(b, n.inputs[7])
        return n.outputs[2]

    def patch(self, centre, radii, softness=0.68, p=None):
        if p is None:
            p = self.p
        q = self.vadd(p, tuple(-v for v in centre))
        q = self.vmul(q, tuple(1.0 / r for r in radii))
        return self.smooth(
            self.dot(q, q), 1.0 - softness, 1.0 + softness, 1.0, 0.0
        )

    def patches(self, entries, p=None):
        masks = []
        for centre, radii, weight in entries:
            mask = self.patch(centre, radii, 0.79, p)
            masks.append(self.mul(mask, weight))
        return self.peak(*masks)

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


# ---------------------------------------------------------------------------
# HDPE pigmentation and uneven UV exposure
# ---------------------------------------------------------------------------

def plastic_base(s):
    broad = s.noise(3.6, 2.5, 0.52, 0.20)
    middle = s.noise(18.5, 3.1, 0.57, 0.29)
    grain = s.noise(183.0, 2.1, 0.54, 0.12)

    exposure_p = s.warp(4.7, (0.067, 0.056, 0.025))
    faded = s.noise(5.1, 2.3, 0.54, 0.38, exposure_p)
    faded = s.add(s.mul(faded, 0.74), s.mul(broad, 0.26))

    colour = s.mix("#0B6060", "#117A79", s.smooth(broad, 0.22, 0.51))
    colour = s.mix(
        colour, "#448F84",
        s.mul(s.smooth(faded, 0.405, 0.695), 0.72)
    )
    colour = s.mix(
        colour, "#648F81",
        s.mul(s.smooth(middle, 0.43, 0.77), 0.075)
    )

    return colour, broad, middle, grain


# ---------------------------------------------------------------------------
# Continuous knife scoring and abrasion
#
# Two independent random vectors control the placement, bearing, curvature,
# length and pressure of every individual stroke. A slow change in pressure
# along each cut gives it unequal ends without breaking the line into dots.
# ---------------------------------------------------------------------------

def stroke_field(s, p, cell_x, cell_y, seed, bearing=0.0,
                 spread=PI, width=1.0, bend=0.16,
                 min_length=0.115, max_length=0.350):

    if bearing:
        p = s.rotate(p, bearing)

    grid = s.vmul(p, (1.0 / cell_x, 1.0 / cell_y, 0.0))
    grid = s.vadd(grid, (
        0.137 + seed * 0.61803398875,
        0.419 + seed * 0.75487766625,
        seed + 0.317
    ))

    cell = s.vector("FLOOR", grid)
    local = s.vsub(grid, cell)

    ra, rb, rc = s.split(s.white(cell))
    rd, re, rf = s.split(
        s.white(s.vadd(cell, (31.731, 77.043, 12.913)))
    )

    length_fraction = s.madd(rc, max_length - min_length, min_length)
    spare = s.sub(0.412, length_fraction)

    jx = s.mul(s.madd(ra, 1.78, -0.89), spare)

    if cell_y < cell_x * 0.88:
        jy = s.madd(rb, 0.145, -0.0725)
    else:
        jy = s.mul(s.madd(rb, 1.78, -0.89), spare)

    centre = s.vec(s.add(0.5, jx), s.add(0.5, jy), 0.0)
    q = s.vmul(s.vsub(local, centre), (cell_x, cell_y, 0.0))

    angle = s.madd(rd, 2.0 * spread, -spread)
    q = s.rotate(q, angle)
    u, v, unused = s.split(q)

    half_length = s.mul(length_fraction, cell_x)
    t = s.div(u, half_length)
    t2 = s.square(t)

    curvature = s.mul(
        s.madd(re, 2.0 * bend, -bend), half_length
    )
    asymmetry = s.madd(t, s.madd(rb, 0.45, -0.225), 1.0)
    bow = s.mul(s.mul(t2, curvature), asymmetry)

    d = s.absolute(s.sub(v, bow))

    radius = s.mul(s.madd(rf, width * 0.32, width), TEXEL)
    outer_radius = s.add(radius, TEXEL * 0.91)

    profile = s.smooth(d, radius, outer_radius, 1.0, 0.0)

    # The asymmetrical fade avoids the appearance of cut-off matchsticks.
    left = s.smooth(t, -1.0, s.madd(rb, 0.39, -0.72))
    right = s.smooth(t, s.madd(ra, 0.35, 0.22), 1.0, 1.0, 0.0)
    ends = s.mul(left, right)

    pressure = s.madd(s.square(rf), 0.82, 0.18)
    lengthwise = s.madd(
        t, s.madd(re, 0.36, -0.18), 0.88
    )

    mark = s.mul(profile, ends)
    depth = s.mul(mark, s.mul(pressure, lengthwise))

    return mark, depth


def stroke_collection(s, p, settings):
    marks = []
    depths = []

    for args in settings:
        m, d = stroke_field(s, p, *args)
        marks.append(m)
        depths.append(d)

    return s.peak(*marks), s.peak(*depths)


def individual_stroke(s, p, centre, direction, cross_direction,
                      half_length, sag, radius, fade=0.54):
    q = s.vadd(p, tuple(-v for v in centre))
    u = s.dot(q, direction)
    v = s.dot(q, cross_direction)
    t = s.mul(u, 1.0 / half_length)
    bow = s.mul(s.square(t), sag)
    d = s.absolute(s.sub(v, bow))

    radius = max(TEXEL, radius)
    profile = s.smooth(d, radius, radius + TEXEL * 0.92, 1.0, 0.0)
    a = s.smooth(t, -1.0, -fade)
    b = s.smooth(t, fade * 0.64, 1.0, 1.0, 0.0)

    return s.mul(profile, s.mul(a, b))


# ---------------------------------------------------------------------------
# Exterior shell, rib crowns, rolled lip and deck-contact surfaces
# ---------------------------------------------------------------------------

def exterior_material():
    s = Surface("FishTote | Abraded Atlantic HDPE", "#117A79")
    colour, broad, middle, grain = plastic_base(s)

    ax = s.absolute(s.x)
    ay = s.absolute(s.y)

    peripheral = s.maximum(
        s.smooth(ax, 0.260, 0.298),
        s.smooth(ay, 0.202, 0.238)
    )
    corner = s.mul(
        s.smooth(ax, 0.191, 0.285),
        s.smooth(ay, 0.142, 0.228)
    )

    azimuth = s.math("ARCTAN2", s.y, s.x)
    along = s.mul(azimuth, 0.296)
    seam = s.smooth(s.absolute(azimuth), 2.98, PI, 1.0, 0.0)

    edge_distance = s.minimum(
        s.sub(0.300, ax), s.sub(0.240, ay)
    )
    folded_z = s.sub(s.z, s.maximum(0.0, edge_distance))
    developed = s.vec(along, folded_z, 0.0)

    wall_x = s.madd(s.sub(s.z, 0.011), 0.010 / 0.115, 0.301)
    wall_y = s.sub(wall_x, 0.060)

    qx = s.maximum(0.0, s.sub(ax, s.sub(wall_x, 0.026)))
    qy = s.maximum(0.0, s.sub(ay, s.sub(wall_y, 0.026)))
    radial = s.math("SQRT", s.add(s.square(qx), s.square(qy)))
    proud = s.sub(radial, 0.026)

    body_band = s.mul(
        s.smooth(s.z, 0.010, 0.023),
        s.smooth(s.z, 0.130, 0.115)
    )
    rib_face = s.mul(body_band, s.smooth(proud, 0.0046, 0.0074))
    rib_edge = s.mul(body_band, s.smooth(proud, 0.0025, 0.0068))

    root_x = s.peak(*[
        s.smooth(s.absolute(s.sub(ax, x)), 0.027, 0.007)
        for x in (0.043, 0.112, 0.171, 0.260)
    ])
    root_y = s.peak(*[
        s.smooth(s.absolute(s.sub(ay, y)), 0.028, 0.007)
        for y in (0.146, 0.202)
    ])

    roots = s.maximum(
        s.mul(root_x, s.smooth(ay, 0.218, 0.240)),
        s.mul(root_y, s.smooth(ax, 0.276, 0.301))
    )
    roots = s.mul(roots, s.invert(s.mul(rib_face, 0.94)))

    # Scattered trapped salt, especially in the protected rib roots.
    salt_p = s.warp(8.7, (0.032, 0.028, 0.016))
    salt_p = s.warp(27.0, (0.006, 0.006, 0.004), salt_p)

    deposit = s.noise(13.2, 3.4, 0.59, 0.47, salt_p)
    crystal = s.noise(58.0, 2.7, 0.59, 0.25, salt_p)
    run_p = s.vmul(salt_p, (1.0, 1.0, 0.29))
    runoff = s.noise(37.0, 3.0, 0.57, 0.36, run_p)

    under_lip = s.mul(
        s.smooth(s.z, 0.072, 0.119),
        s.smooth(s.z, 0.134, 0.117)
    )

    sheltered = s.peak(
        s.mul(under_lip, 0.94),
        s.mul(s.mul(roots, body_band), 0.83),
        s.mul(s.mul(body_band, s.invert(rib_face)), 0.24)
    )

    salt_field = s.total(
        s.mul(deposit, 0.49),
        s.mul(runoff, 0.25),
        s.mul(crystal, 0.13),
        s.mul(broad, 0.13)
    )
    salt = s.mul(sheltered, s.smooth(salt_field, 0.427, 0.65))
    salt = s.mul(salt, s.madd(crystal, 0.43, 0.57))

    colour = s.mix(colour, "#AABBA7", s.mul(salt, 0.37))

    grime = s.mul(
        s.mul(roots, body_band),
        s.smooth(s.add(s.mul(runoff, 0.69), s.mul(broad, 0.31)), 0.47, 0.72)
    )
    colour = s.mix(colour, "#344D3D", s.mul(grime, 0.46))

    # Mechanical abrasion. Most of the damage is concentrated beneath
    # individual corners and the outer bottom bead.
    worn_p = s.warp(13.0, (0.018, 0.019, 0.007))
    worn_p = s.warp(36.0, (0.004, 0.004, 0.002), worn_p)

    contact = s.patches([
        ((-0.272, -0.226, 0.006), (0.078, 0.043, 0.024), 1.00),
        ((-0.300, -0.163, 0.008), (0.022, 0.074, 0.018), 0.85),
        (( 0.282, -0.229, 0.007), (0.044, 0.060, 0.020), 0.94),
        (( 0.202, -0.240, 0.005), (0.090, 0.025, 0.013), 0.73),
        (( 0.260,  0.223, 0.006), (0.086, 0.048, 0.022), 0.98),
        (( 0.298,  0.148, 0.008), (0.021, 0.073, 0.016), 0.70),
        ((-0.279,  0.229, 0.007), (0.056, 0.048, 0.025), 0.91),
        ((-0.205,  0.239, 0.004), (0.069, 0.023, 0.012), 0.57),
        ((-0.051, -0.240, 0.004), (0.112, 0.019, 0.013), 0.85),
        (( 0.108,  0.239, 0.006), (0.072, 0.021, 0.016), 0.75),
        ((-0.298,  0.037, 0.004), (0.021, 0.086, 0.011), 0.69),
        (( 0.296, -0.052, 0.008), (0.023, 0.044, 0.017), 0.72),
    ], worn_p)

    foot = s.mul(
        s.smooth(s.z, 0.016, 0.001),
        s.maximum(peripheral, s.mul(corner, 0.98))
    )
    corner_foot = s.mul(corner, s.smooth(s.z, 0.036, 0.003))
    contact = s.peak(contact, s.mul(foot, 0.55), corner_foot)

    drag_p = s.vmul(developed, (0.26, 2.20, 1.0))
    drag_n = s.noise(39.0, 3.1, 0.58, 0.45, drag_p)
    torn_n = s.noise(91.0, 2.5, 0.59, 0.34, drag_p)
    feather_n = s.noise(
        66.0, 2.6, 0.61, 0.34,
        s.vmul(worn_p, (0.38, 0.72, 2.10))
    )
    fray_field = s.total(
        s.mul(drag_n, 0.43),
        s.mul(torn_n, 0.20),
        s.mul(feather_n, 0.23),
        s.mul(middle, 0.14)
    )
    fray = s.mul(contact, s.smooth(fray_field, 0.30, 0.61))
    stressed = s.mul(contact, s.smooth(fray_field, 0.47, 0.67))

    colour = s.mix(colour, "#709E90", s.mul(contact, 0.58))
    colour = s.mix(colour, "#A2B9A8", s.mul(fray, 0.77))
    colour = s.mix(colour, "#CBD0B9", s.mul(stressed, 0.66))

    drag_uv = s.warp(22.0, (0.00085, 0.00075, 0.0), developed)

    drag_marks, drag_depth = stroke_collection(s, drag_uv, [
        (0.043, 0.020, 21.0,  0.030, 0.235, 1.00, 0.068),
        (0.060, 0.025, 22.0, -0.072, 0.195, 1.06, 0.070),
        (0.032, 0.018, 23.0,  0.122, 0.270, 1.00, 0.084),
        (0.050, 0.023, 24.0, -0.143, 0.218, 1.15, 0.080),
        (0.079, 0.030, 25.0,  0.063, 0.170, 1.00, 0.056),
        (0.038, 0.020, 26.0, -0.036, 0.272, 1.04, 0.079),
        (0.055, 0.026, 27.0,  0.181, 0.210, 1.00, 0.092),
    ])

    underside_p = s.vec(s.x, s.y, 0.0)
    bottom_marks, bottom_depth = stroke_collection(s, underside_p, [
        (0.052, 0.024, 31.0,  0.097, 0.227, 1.05, 0.072),
        (0.082, 0.031, 32.0, -0.164, 0.165, 1.13, 0.055),
        (0.039, 0.020, 33.0,  0.251, 0.250, 1.00, 0.069),
        (0.066, 0.027, 34.0,  0.013, 0.196, 1.00, 0.060),
        (0.096, 0.037, 35.0, -0.214, 0.167, 1.02, 0.079),
    ])

    underside = s.smooth(s.z, 0.0060, 0.0015)
    drag_mask = s.mul(contact, seam)

    drag_score = s.maximum(
        s.mul(drag_depth, drag_mask),
        s.mul(bottom_depth, s.mul(underside, s.maximum(contact, 0.22)))
    )
    drag_whitening = s.maximum(
        s.mul(drag_marks, drag_mask),
        s.mul(bottom_marks, s.mul(underside, contact))
    )

    colour = s.mix(colour, "#CBD2BC", s.mul(drag_whitening, 0.43))
    colour = s.mix(colour, "#6B887B", s.mul(drag_score, 0.29))

    # Individual rubbed areas on the exposed rib crowns. Substantial areas
    # of the rib faces retain their original colour between impacts.
    impact_p = s.warp(11.0, (0.021, 0.021, 0.014))
    impact_p = s.warp(33.0, (0.005, 0.005, 0.004), impact_p)

    impact = s.patches([
        ((-0.259, -0.251, 0.079), (0.030, 0.020, 0.039), 0.98),
        ((-0.171, -0.251, 0.051), (0.025, 0.018, 0.025), 0.71),
        ((-0.043, -0.254, 0.096), (0.032, 0.018, 0.022), 0.81),
        (( 0.110, -0.248, 0.059), (0.044, 0.022, 0.031), 0.95),
        (( 0.257, -0.252, 0.101), (0.039, 0.016, 0.025), 1.00),
        (( 0.171,  0.251, 0.064), (0.031, 0.024, 0.037), 0.92),
        ((-0.103,  0.252, 0.087), (0.054, 0.017, 0.027), 0.85),
        ((-0.262,  0.247, 0.048), (0.027, 0.019, 0.028), 0.94),
        ((-0.309, -0.191, 0.069), (0.025, 0.053, 0.042), 1.00),
        (( 0.311,  0.151, 0.093), (0.020, 0.035, 0.024), 0.86),
        (( 0.310, -0.205, 0.042), (0.024, 0.051, 0.023), 0.91),
    ], impact_p)

    exposure_n = s.noise(
        17.5, 3.0, 0.57, 0.35,
        s.vmul(impact_p, (1.0, 1.0, 0.74))
    )
    exposed = s.maximum(
        s.mul(s.smooth(exposure_n, 0.48, 0.72), 0.39), impact
    )
    rib_rub = s.mul(
        s.maximum(rib_face, s.mul(rib_edge, 0.43)), exposed
    )
    rub_break = s.noise(52.0, 2.5, 0.59, 0.32, impact_p)
    rib_rub = s.mul(
        rib_rub,
        s.madd(s.smooth(rub_break, 0.31, 0.67), 0.56, 0.44)
    )

    colour = s.mix(colour, "#83AA99", s.mul(rib_rub, 0.76))
    colour = s.mix(
        colour, "#B6C5AE",
        s.mul(s.mul(rib_rub, s.smooth(grain, 0.44, 0.69)), 0.39)
    )

    # Deep bites in individual rib faces.
    gouges = []

    for x, y, z, angle, length, bow, width in [
        (-0.260, -0.252, 0.073,  0.61, 0.014,  0.0015, 0.00118),
        (-0.171, -0.250, 0.048, -0.34, 0.010, -0.0008, 0.00103),
        (-0.043, -0.255, 0.097,  0.92, 0.016, -0.0014, 0.00125),
        ( 0.112, -0.252, 0.057, -0.80, 0.021,  0.0021, 0.00134),
        ( 0.260, -0.256, 0.103,  0.26, 0.012, -0.0011, 0.00109),
        (-0.112,  0.253, 0.084, -0.58, 0.017,  0.0018, 0.00111),
        ( 0.171,  0.251, 0.060,  0.45, 0.012, -0.0013, 0.00128),
        (-0.260,  0.250, 0.039,  1.01, 0.014,  0.0010, 0.00102),
    ]:
        ca, sa = math.cos(angle), math.sin(angle)
        mark = individual_stroke(
            s, s.p, (x, y, z),
            (ca, 0.0, sa), (-sa, 0.0, ca),
            length, bow, width
        )
        side_mask = s.smooth(
            s.absolute(s.sub(s.y, y)), 0.009, 0.024, 1.0, 0.0
        )
        gouges.append(s.mul(mark, side_mask))

    for x, y, z, angle, length, bow in [
        (-0.311, -0.202, 0.071,  0.65, 0.016,  0.0017),
        ( 0.313,  0.146, 0.087, -0.39, 0.013, -0.0011),
        ( 0.310, -0.202, 0.039,  0.97, 0.012,  0.0011),
    ]:
        ca, sa = math.cos(angle), math.sin(angle)
        mark = individual_stroke(
            s, s.p, (x, y, z),
            (0.0, ca, sa), (0.0, -sa, ca),
            length, bow, 0.00118
        )
        side_mask = s.smooth(
            s.absolute(s.sub(s.x, x)), 0.009, 0.024, 1.0, 0.0
        )
        gouges.append(s.mul(mark, side_mask))

    gouge = s.mul(s.peak(*gouges), s.maximum(rib_edge, 0.21))
    colour = s.mix(colour, "#425F52", s.mul(gouge, 0.72))

    # The rolled lip has large intact stretches. The rubbed areas are
    # broad, smeared pressure marks beside the brackets and stacking points.
    lip = s.smooth(s.z, 0.116, 0.132)
    lip_p = s.warp(7.5, (0.024, 0.020, 0.005))
    lip_p = s.warp(26.0, (0.005, 0.005, 0.002), lip_p)

    lip_colour_n = s.noise(3.1, 1.7, 0.48, 0.13, lip_p)
    intact = s.mix(
        "#0C6B6A", "#26847D", s.smooth(lip_colour_n, 0.27, 0.67)
    )
    intact = s.mix(
        intact, "#4B9387",
        s.mul(s.smooth(broad, 0.52, 0.72), 0.41)
    )
    colour = s.mix(colour, intact, s.mul(lip, 0.91))

    glove = s.patches([
        ((-0.314, -0.076, 0.145), (0.023, 0.070, 0.019), 1.00),
        ((-0.315,  0.089, 0.143), (0.024, 0.044, 0.017), 0.78),
        (( 0.315, -0.101, 0.146), (0.020, 0.051, 0.021), 0.91),
        (( 0.313,  0.045, 0.143), (0.024, 0.092, 0.017), 1.00),
    ], lip_p)

    tote_rub = s.patches([
        ((-0.245, -0.257, 0.146), (0.073, 0.020, 0.013), 0.95),
        ((-0.063, -0.257, 0.144), (0.038, 0.014, 0.014), 0.40),
        (( 0.163, -0.257, 0.147), (0.071, 0.018, 0.011), 0.73),
        (( 0.300,  0.205, 0.144), (0.032, 0.063, 0.018), 0.89),
        (( 0.069,  0.258, 0.146), (0.094, 0.018, 0.015), 0.66),
        ((-0.185,  0.255, 0.146), (0.048, 0.020, 0.013), 0.79),
        ((-0.313, -0.205, 0.141), (0.023, 0.042, 0.018), 0.83),
    ], lip_p)

    lip_contact = s.mul(lip, s.maximum(glove, tote_rub))
    polish = s.mul(lip_contact, s.madd(middle, 0.28, 0.75))

    rub_texture = s.noise(
        32.0, 2.7, 0.57, 0.32,
        s.vmul(lip_p, (0.86, 0.91, 2.8))
    )

    colour = s.mix(colour, "#508F83", s.mul(polish, 0.67))
    colour = s.mix(
        colour, "#89AB98",
        s.mul(
            s.mul(tote_rub, lip),
            s.mul(s.smooth(rub_texture, 0.32, 0.67), 0.39)
        )
    )

    # Small irregular nicks at specific contact points.
    # The remainder of the lip is free of isolated decorative dashes.
    nick_p = s.warp(54.0, (0.0017, 0.0017, 0.0013))
    nicks = s.patches([
        ((-0.257, -0.258, 0.147), (0.0073, 0.0042, 0.0037), 0.92),
        ((-0.241, -0.259, 0.143), (0.0032, 0.0037, 0.0026), 0.60),
        (( 0.182, -0.258, 0.148), (0.0055, 0.0038, 0.0030), 0.78),
        (( 0.302,  0.251, 0.146), (0.0050, 0.0047, 0.0032), 0.87),
        ((-0.318, -0.102, 0.145), (0.0036, 0.0082, 0.0035), 0.90),
        ((-0.318, -0.088, 0.148), (0.0030, 0.0040, 0.0025), 0.69),
        (( 0.319,  0.067, 0.143), (0.0035, 0.0062, 0.0038), 0.91),
        (( 0.318, -0.118, 0.147), (0.0034, 0.0045, 0.0029), 0.72),
        ((-0.202,  0.258, 0.146), (0.0060, 0.0043, 0.0034), 0.76),
    ], nick_p)

    nicks = s.mul(nicks, lip)
    colour = s.mix(colour, "#A1B7A2", s.mul(nicks, 0.55))
    colour = s.mix(
        colour, "#496A5B",
        s.mul(s.smooth(nicks, 0.64, 0.95), 0.53)
    )

    wet_p = s.warp(7.2, (0.038, 0.033, 0.015))
    wet_n = s.noise(8.6, 2.7, 0.57, 0.41, wet_p)
    wet = s.smooth(
        s.add(s.mul(wet_n, 0.76), s.mul(middle, 0.24)),
        0.34, 0.63
    )
    colour = s.mix(colour, "#0E5050", s.mul(wet, 0.095))

    rough = s.madd(grain, 0.085, 0.382)
    rough = s.sub(rough, s.mul(wet, 0.175))
    rough = s.add(rough, s.mul(salt, 0.155))
    rough = s.add(rough, s.mul(contact, 0.142))
    rough = s.add(rough, s.mul(fray, 0.12))
    rough = s.add(rough, s.mul(drag_score, 0.090))
    rough = s.sub(rough, s.mul(polish, 0.190))
    rough = s.sub(rough, s.mul(rib_rub, 0.066))
    rough = s.add(rough, s.mul(gouge, 0.13))
    rough = s.clamp(rough, 0.109, 0.79)

    height = s.total(
        s.mul(grain, 0.20),
        s.mul(salt, 0.20),
        s.mul(grime, 0.12),
        s.mul(fray, 0.24),
        s.mul(s.mul(torn_n, contact), 0.32)
    )
    height = s.sub(height, s.mul(drag_score, 0.59))
    height = s.sub(height, s.mul(gouge, 0.94))
    height = s.sub(height, s.mul(nicks, 0.75))
    height = s.sub(height, s.mul(rib_rub, 0.13))

    return s.finish(colour, rough, 0.0, height, 0.00052, 0.43)


# ---------------------------------------------------------------------------
# Interior deposits
# ---------------------------------------------------------------------------

def interior_residue(s, colour, broad, middle, grain):
    ax = s.absolute(s.x)
    ay = s.absolute(s.y)

    low = s.smooth(s.z, 0.105, 0.034)
    foot = s.smooth(s.z, 0.057, 0.034)

    edge = s.maximum(
        s.smooth(ax, 0.239, 0.295),
        s.smooth(ay, 0.178, 0.240)
    )
    corner = s.mul(
        s.smooth(ax, 0.206, 0.289),
        s.smooth(ay, 0.140, 0.232)
    )

    # Unequal overlapping films of partly dried fish mucus.
    film_p = s.warp(7.7, (0.052, 0.044, 0.017))
    film_p = s.warp(23.0, (0.0090, 0.0090, 0.0040), film_p)

    smear_p = s.vmul(film_p, (0.62, 1.31, 0.72))
    smear = s.noise(11.5, 3.4, 0.58, 0.52, smear_p)
    curd = s.noise(31.0, 3.1, 0.60, 0.39, film_p)
    dry_n = s.noise(16.3, 2.9, 0.58, 0.46, film_p)

    residue_patches = s.patches([
        ((-0.134, -0.088, 0.035), (0.124, 0.057, 0.020), 0.87),
        ((-0.050, -0.160, 0.035), (0.091, 0.043, 0.013), 0.57),
        (( 0.143,  0.119, 0.034), (0.105, 0.057, 0.017), 0.94),
        (( 0.184, -0.107, 0.036), (0.059, 0.081, 0.017), 0.78),
        ((-0.235,  0.152, 0.037), (0.067, 0.074, 0.023), 0.92),
        (( 0.033,  0.037, 0.035), (0.061, 0.037, 0.012), 0.54),
        ((-0.074,  0.193, 0.035), (0.105, 0.033, 0.016), 0.76),
    ], film_p)

    slime_field = s.total(
        s.mul(smear, 0.43),
        s.mul(curd, 0.20),
        s.mul(residue_patches, 0.24),
        s.mul(edge, 0.13),
        s.mul(corner, 0.17)
    )

    slime = s.mul(low, s.smooth(slime_field, 0.327, 0.586))
    thick = s.mul(low, s.smooth(slime_field, 0.478, 0.719))
    drying = s.smooth(
        s.add(s.mul(dry_n, 0.67), s.mul(broad, 0.33)),
        0.36, 0.64
    )
    dried = s.mul(slime, drying)

    cloudy = s.mul(
        s.mul(s.smooth(slime_field, 0.35, 0.57), low),
        s.mul(drying, s.smooth(curd, 0.30, 0.66))
    )
    liquid = s.mul(slime, s.invert(s.mul(drying, 0.81)))

    colour = s.mix(colour, "#365E50", s.mul(slime, 0.33))
    colour = s.mix(colour, "#78896E", s.mul(thick, 0.39))
    colour = s.mix(colour, "#A3A586", s.mul(cloudy, 0.37))
    colour = s.mix(colour, "#697D62", s.mul(dried, 0.18))

    # A hose disperses residue into broad, irregular branching washes.
    # The different drains retain very different amounts of oxidised blood.
    wash_p = s.warp(8.5, (0.036, 0.028, 0.003))
    wash_p = s.warp(24.0, (0.011, 0.009, 0.002), wash_p)
    wx, wy, wz = s.split(wash_p)

    wet_fields = []
    dark_fields = []
    mouths = []

    flow_specs = [
        (-1.0, -0.214, 0.118,  0.037, 0.037, 0.98,  1.7),
        (-1.0,  0.214, 0.067, -0.012, 0.030, 0.28,  7.3),
        ( 1.0, -0.214, 0.048,  0.009, 0.022, 0.19, 11.6),
        ( 1.0,  0.214, 0.157, -0.054, 0.049, 0.77, 15.9),
    ]

    for side, cx, reach, lateral, width, strength, phase in flow_specs:
        inland = s.maximum(0.0, s.sub(0.2395, s.mul(wy, side)))
        t = s.clamp(s.mul(inland, 1.0 / reach))

        track_n = s.noise(
            21.7, 2.7, 0.57, 0.38,
            s.vec(s.mul(wy, 0.81), phase, 0.0)
        )
        drift = s.mul(
            s.sub(track_n, 0.5),
            s.madd(t, 0.045, 0.007)
        )

        bent = s.mul(
            s.mul(t, s.madd(t, -0.68, 1.68)), lateral
        )
        track = s.total(cx, bent, drift)
        dx = s.absolute(s.sub(wx, track))

        spread_n = s.noise(
            25.0, 2.2, 0.55, 0.24,
            s.vec(wy, phase + 16.2, 0.0)
        )
        spread = s.mul(
            s.madd(t, width, 0.012),
            s.madd(spread_n, 0.92, 0.52)
        )

        fade = s.smooth(inland, reach * 0.30, reach, 1.0, 0.0)
        floor_flow = s.smooth(s.z, 0.050, 0.035)
        flow = s.mul(fade, floor_flow)

        wide = s.smooth(dx, s.mul(spread, 0.09), spread, 1.0, 0.0)
        narrow = s.smooth(
            dx, s.mul(spread, 0.06), s.mul(spread, 0.62), 1.0, 0.0
        )

        wet_fields.append(s.mul(s.mul(wide, flow), strength))
        dark_fields.append(s.mul(s.mul(narrow, flow), strength))

        mouth = s.patch(
            (cx, side * 0.2395, 0.040),
            (0.026, 0.027, 0.012), 0.89
        )
        mouths.append(s.mul(mouth, strength))

    pooled_wash = s.patches([
        ((-0.191, -0.191, 0.035), (0.037, 0.045, 0.013), 0.86),
        ((-0.162, -0.154, 0.035), (0.047, 0.027, 0.011), 0.51),
        ((-0.228, -0.212, 0.036), (0.027, 0.032, 0.014), 0.61),
        (( 0.186,  0.179, 0.035), (0.053, 0.041, 0.014), 0.75),
        (( 0.146,  0.121, 0.035), (0.035, 0.053, 0.013), 0.41),
        (( 0.233,  0.212, 0.035), (0.029, 0.030, 0.013), 0.49),
        ((-0.072, -0.136, 0.035), (0.058, 0.021, 0.012), 0.23),
    ], wash_p)

    mouth = s.peak(*mouths)
    wash = s.peak(s.peak(*wet_fields), pooled_wash, mouth)
    channel = s.peak(*dark_fields)

    blood_n = s.noise(
        26.0, 3.3, 0.60, 0.44,
        s.vmul(wash_p, (1.36, 0.73, 0.90))
    )
    blood_cloud = s.noise(13.5, 3.0, 0.57, 0.37, wash_p)
    wash_break = s.smooth(
        s.add(s.mul(blood_n, 0.62), s.mul(blood_cloud, 0.38)),
        0.29, 0.68
    )

    wash = s.mul(wash, s.madd(wash_break, 0.68, 0.32))
    blood = s.peak(
        s.mul(channel, 0.67),
        s.mul(pooled_wash, 0.57),
        s.mul(mouth, 0.95)
    )
    blood = s.mul(blood, s.madd(wash_break, 0.79, 0.21))

    colour = s.mix(colour, "#79654D", s.mul(wash, 0.53))
    colour = s.mix(colour, "#684936", s.mul(blood, 0.49))

    # Packed material in the internal fillets. The uneven distribution
    # follows the two corners in which the loose scales collect.
    packed_p = s.warp(15.0, (0.016, 0.015, 0.005))

    deposits = s.patches([
        ((-0.276, -0.218, 0.035), (0.045, 0.035, 0.020), 1.00),
        ((-0.292, -0.182, 0.036), (0.017, 0.058, 0.013), 0.85),
        ((-0.228, -0.235, 0.035), (0.074, 0.017, 0.010), 0.79),
        (( 0.275,  0.219, 0.036), (0.044, 0.037, 0.018), 0.97),
        (( 0.290,  0.174, 0.038), (0.014, 0.044, 0.017), 0.73),
        (( 0.225,  0.235, 0.035), (0.066, 0.017, 0.011), 0.80),
        (( 0.282, -0.220, 0.035), (0.030, 0.030, 0.015), 0.55),
        ((-0.272,  0.225, 0.035), (0.038, 0.026, 0.013), 0.49),
    ], packed_p)

    deep_edge = s.maximum(
        s.smooth(ax, 0.279, 0.295),
        s.smooth(ay, 0.222, 0.239)
    )
    dirt_zone = s.peak(
        deposits,
        s.mul(s.mul(corner, foot), 0.75),
        s.mul(s.mul(deep_edge, foot), 0.49)
    )

    dirt_n = s.noise(51.0, 3.1, 0.60, 0.39, packed_p)
    dirt = s.mul(
        dirt_zone,
        s.madd(
            s.smooth(
                s.add(s.mul(dirt_n, 0.65), s.mul(smear, 0.35)),
                0.27, 0.67
            ),
            0.66, 0.34
        )
    )

    colour = s.mix(colour, "#414A35", s.mul(dirt, 0.73))
    colour = s.mix(
        colour, "#323C2D",
        s.mul(s.mul(dirt, s.smooth(dirt_n, 0.46, 0.71)), 0.55)
    )

    return colour, slime, thick, dried, liquid, cloudy, wash, blood, dirt


# ---------------------------------------------------------------------------
# Pearlescent cod scales
#
# The thin edges blend with the stained substrate in Base Color.
# This preserves the translucent appearance in an opaque four-channel bake.
# ---------------------------------------------------------------------------

def scale_overlay(s, base, rough, height):
    attr = s.node("ShaderNodeAttribute")
    attr.attribute_type = 'GEOMETRY'
    attr.attribute_name = "scale_local"
    u, v, amount = s.split(attr.outputs["Vector"])

    tint_attr = s.node("ShaderNodeAttribute")
    tint_attr.attribute_type = 'GEOMETRY'
    tint_attr.attribute_name = "scale_tint"
    tint = tint_attr.outputs["Fac"]

    cover = s.smooth(amount, 0.008, 0.125)
    pearl = s.smooth(amount, 0.12, 0.93)
    leading = s.smooth(u, -0.67, 0.91)
    flank = s.smooth(v, -0.78, 0.86)

    glint = s.mul(
        s.smooth(
            s.madd(u, 0.65, s.mul(v, 0.55)),
            -0.42, 0.75
        ),
        cover
    )

    silver = s.mix("#77938B", "#BCCBC6", tint)
    silver = s.mix(silver, "#D2D9CF", s.mul(leading, 0.55))
    silver = s.mix(silver, "#8FA9A1", s.mul(flank, 0.26))
    silver = s.mix(silver, "#DCE1D6", s.mul(glint, 0.52))

    opacity = s.mul(
        cover,
        s.total(
            0.26,
            s.mul(pearl, 0.29),
            s.mul(leading, 0.19),
            s.mul(tint, 0.075)
        )
    )

    colour = s.mix(base, silver, opacity)

    scale_rough = s.total(
        0.118,
        s.mul(s.invert(leading), 0.085),
        s.mul(tint, 0.036)
    )
    final_rough = s.add(
        s.mul(rough, s.invert(cover)),
        s.mul(scale_rough, cover)
    )
    metallic = s.mul(cover, s.madd(glint, 0.19, 0.18))

    final_height = s.add(
        s.mul(height, s.invert(cover)),
        s.mul(cover, s.madd(pearl, 0.11, 0.41))
    )

    return colour, final_rough, metallic, final_height


# ---------------------------------------------------------------------------
# Wet interior walls
# ---------------------------------------------------------------------------

def interior_material():
    s = Surface("FishTote | Scrubbed interior walls", "#117A79")
    colour, broad, middle, grain = plastic_base(s)

    low = s.smooth(s.z, 0.126, 0.035)
    smear_p = s.vmul(s.p, (1.0, 1.0, 0.21))
    vertical = s.noise(34.0, 3.1, 0.58, 0.34, smear_p)
    rubbed = s.mul(low, s.smooth(vertical, 0.30, 0.67))

    colour = s.mix(colour, "#5A9486", s.mul(rubbed, 0.29))

    angle = s.math("ARCTAN2", s.y, s.x)
    wall_uv = s.vec(s.mul(angle, 0.282), s.z, 0.0)
    wall_uv = s.warp(19.0, (0.0014, 0.0012, 0.0), wall_uv)

    wall_marks, wall_depth = stroke_collection(s, wall_uv, [
        (0.065, 0.065, 61.0,  0.31, 2.90, 1.00, 0.14),
        (0.098, 0.098, 62.0, -0.62, 2.70, 1.06, 0.18),
        (0.046, 0.046, 63.0,  0.95, 2.95, 1.00, 0.15),
    ])

    wall_depth = s.mul(
        wall_depth,
        s.mul(
            s.smooth(s.absolute(angle), 3.00, PI, 1.0, 0.0),
            s.mul(low, s.madd(middle, 0.64, 0.26))
        )
    )
    colour = s.mix(colour, "#739C8B", s.mul(wall_depth, 0.34))

    colour, slime, thick, dried, liquid, cloudy, wash, blood, dirt = \
        interior_residue(s, colour, broad, middle, grain)

    wet = s.smooth(
        s.add(s.mul(broad, 0.55), s.mul(middle, 0.45)),
        0.29, 0.65
    )

    rough = s.madd(grain, 0.076, 0.337)
    rough = s.sub(rough, s.mul(wet, 0.137))
    rough = s.sub(rough, s.mul(liquid, 0.116))
    rough = s.add(rough, s.mul(dried, 0.145))
    rough = s.add(rough, s.mul(dirt, 0.16))
    rough = s.add(rough, s.mul(wall_depth, 0.094))
    rough = s.clamp(rough, 0.090, 0.70)

    height = s.total(
        s.mul(grain, 0.18),
        s.mul(slime, 0.12),
        s.mul(cloudy, 0.19),
        s.mul(dirt, 0.29)
    )
    height = s.sub(height, s.mul(wall_depth, 0.42))

    colour, rough, metallic, height = scale_overlay(
        s, colour, rough, height
    )

    return s.finish(colour, rough, metallic, height, 0.00033, 0.34)


# ---------------------------------------------------------------------------
# Working floor
# ---------------------------------------------------------------------------

def floor_material():
    s = Surface("FishTote | Worn cutting floor", "#367F77")
    colour, broad, middle, grain = plastic_base(s)

    ax = s.absolute(s.x)
    ay = s.absolute(s.y)

    centre = s.mul(
        s.smooth(ax, 0.267, 0.098),
        s.smooth(ay, 0.190, 0.035)
    )
    long_sides = s.mul(
        s.smooth(ay, 0.089, 0.186),
        s.smooth(ax, 0.284, 0.192)
    )
    corner = s.mul(
        s.smooth(ax, 0.176, 0.277),
        s.smooth(ay, 0.113, 0.226)
    )
    corner_falloff = s.sub(1.0, s.mul(corner, 0.97))

    work_p = s.warp(7.8, (0.040, 0.033, 0.0))
    work_noise = s.noise(9.8, 2.9, 0.56, 0.38, work_p)

    use_patches = s.patches([
        ((-0.124, -0.059, 0.034), (0.127, 0.085, 0.013), 1.00),
        ((-0.034,  0.025, 0.034), (0.090, 0.100, 0.013), 0.88),
        (( 0.124,  0.086, 0.034), (0.103, 0.071, 0.013), 0.97),
        (( 0.146, -0.123, 0.034), (0.108, 0.062, 0.013), 0.89),
        ((-0.147, -0.188, 0.034), (0.088, 0.037, 0.013), 0.93),
        (( 0.044, -0.197, 0.034), (0.128, 0.034, 0.013), 0.87),
        ((-0.123,  0.181, 0.034), (0.120, 0.049, 0.013), 0.91),
        (( 0.132,  0.189, 0.034), (0.095, 0.036, 0.013), 0.84),
    ], work_p)

    activity = s.peak(
        s.mul(centre, 0.86),
        s.mul(long_sides, 0.93),
        use_patches
    )
    activity = s.mul(
        s.madd(activity, 0.78, 0.22),
        s.mul(corner_falloff, s.madd(work_noise, 0.58, 0.69))
    )
    activity = s.clamp(activity)

    # A matted substrate integrates the fine cuts into the original HDPE.
    # Several broad scuff directions overlap without forming parallel lines.
    matting_p = s.warp(17.0, (0.009, 0.008, 0.0))

    abrasion_a = s.noise(
        38.0, 3.0, 0.59, 0.32,
        s.vmul(s.rotate(matting_p, 0.36), (0.42, 1.42, 1.0))
    )
    abrasion_b = s.noise(
        46.0, 2.8, 0.57, 0.39,
        s.vmul(s.rotate(matting_p, -0.93), (0.57, 1.56, 1.0))
    )
    abrasion_c = s.noise(
        31.0, 3.2, 0.59, 0.28,
        s.vmul(s.rotate(matting_p, 1.19), (0.31, 1.20, 1.0))
    )

    abrasion = s.total(
        s.mul(abrasion_a, 0.39),
        s.mul(abrasion_b, 0.34),
        s.mul(abrasion_c, 0.27)
    )

    matte = s.mul(
        activity,
        s.madd(s.smooth(abrasion, 0.29, 0.67), 0.49, 0.51)
    )

    colour = s.mix(colour, "#60988A", s.mul(matte, 0.68))
    colour = s.mix(
        colour, "#88A995",
        s.mul(s.mul(matte, s.smooth(grain, 0.37, 0.71)), 0.17)
    )

    # Different working sessions occupy different parts of the floor.
    # The subtle spatial warp gives the knife tracks an organic deviation.
    floor_uv = s.vec(s.x, s.y, 0.0)
    floor_uv = s.warp(13.0, (0.0023, 0.0022, 0.0), floor_uv)
    floor_uv = s.warp(32.0, (0.00062, 0.00062, 0.0), floor_uv)

    short_marks, short_depth = stroke_collection(s, floor_uv, [
        (0.036, 0.036, 101.0,  0.412, PI, 1.00, 0.171, 0.110, 0.316),
        (0.041, 0.041, 102.0, -0.739, PI, 1.00, 0.202, 0.113, 0.329),
        (0.047, 0.047, 103.0,  1.126, PI, 1.01, 0.154, 0.104, 0.342),
        (0.053, 0.053, 104.0, -1.341, PI, 1.00, 0.188, 0.115, 0.344),
        (0.059, 0.059, 105.0,  0.165, PI, 1.03, 0.162, 0.117, 0.347),
    ])

    mid_marks, mid_depth = stroke_collection(s, floor_uv, [
        (0.062, 0.062, 111.0,  0.793, PI, 1.00, 0.184, 0.142, 0.351),
        (0.069, 0.069, 112.0, -0.304, PI, 1.04, 0.169, 0.130, 0.343),
        (0.077, 0.077, 113.0,  1.390, PI, 1.02, 0.213, 0.137, 0.352),
        (0.086, 0.086, 114.0, -0.948, PI, 1.07, 0.163, 0.128, 0.345),
        (0.097, 0.097, 115.0,  0.547, PI, 1.00, 0.189, 0.141, 0.351),
        (0.109, 0.109, 116.0, -1.171, PI, 1.06, 0.142, 0.128, 0.347),
    ])

    long_marks, long_depth = stroke_collection(s, floor_uv, [
        (0.119, 0.119, 121.0,  0.344, PI, 1.04, 0.142, 0.168, 0.350),
        (0.139, 0.139, 122.0, -0.618, PI, 1.08, 0.159, 0.155, 0.354),
        (0.161, 0.161, 123.0,  1.238, PI, 1.02, 0.182, 0.163, 0.342),
        (0.191, 0.191, 124.0, -1.409, PI, 1.09, 0.133, 0.154, 0.348),
        (0.226, 0.226, 125.0,  0.943, PI, 1.00, 0.150, 0.161, 0.338),
        (0.267, 0.267, 126.0, -0.189, PI, 1.05, 0.126, 0.164, 0.341),
        (0.309, 0.309, 127.0,  0.620, PI, 1.06, 0.106, 0.173, 0.339),
    ])

    scrape_marks, scrape_depth = stroke_collection(s, floor_uv, [
        (0.084, 0.084, 131.0,  0.231, 2.84, 1.56, 0.173, 0.134, 0.315),
        (0.124, 0.124, 132.0, -1.074, 2.97, 1.92, 0.143, 0.128, 0.336),
        (0.161, 0.161, 133.0,  0.721, 2.75, 1.62, 0.188, 0.148, 0.324),
    ])

    short_zone = s.noise(8.2, 2.4, 0.54, 0.31, work_p)
    mid_zone = s.noise(6.3, 2.5, 0.56, 0.34, matting_p)

    short_use = s.mul(
        activity,
        s.madd(s.smooth(short_zone, 0.30, 0.67), 0.67, 0.33)
    )
    mid_use = s.mul(
        activity,
        s.madd(s.smooth(mid_zone, 0.28, 0.67), 0.53, 0.47)
    )
    long_use = s.mul(
        corner_falloff, s.madd(activity, 0.67, 0.33)
    )

    marks = s.peak(
        s.mul(short_marks, s.mul(short_use, 0.57)),
        s.mul(mid_marks, s.mul(mid_use, 0.72)),
        s.mul(long_marks, s.mul(long_use, 0.78))
    )

    depth = s.peak(
        s.mul(short_depth, s.mul(short_use, 0.72)),
        s.mul(mid_depth, mid_use),
        s.mul(long_depth, long_use)
    )

    scraping = s.mul(scrape_depth, activity)
    shallow = s.mul(marks, s.sub(1.0, s.mul(depth, 0.58)))

    # Pale stress whitening is deliberately quieter than the roughness
    # and normal response of the actual incisions.
    colour = s.mix(colour, "#82A591", s.mul(scraping, 0.28))
    colour = s.mix(colour, "#90AF9A", s.mul(shallow, 0.30))

    colour, slime, thick, dried, liquid, cloudy, wash, blood, dirt = \
        interior_residue(s, colour, broad, middle, grain)

    # Only the deepest incisions retain a substantial amount of dark dirt.
    trapped = s.smooth(depth, 0.54, 0.89)
    trapped = s.mul(
        trapped,
        s.madd(s.smooth(middle, 0.26, 0.72), 0.25, 0.75)
    )

    faint = s.mul(depth, s.invert(s.mul(thick, 0.26)))
    colour = s.mix(colour, "#456D60", s.mul(faint, 0.28))
    colour = s.mix(colour, "#304E42", s.mul(trapped, 0.64))
    colour = s.mix(
        colour, "#493F2D",
        s.mul(s.mul(trapped, s.maximum(wash, dirt)), 0.47)
    )

    wet = s.smooth(
        s.add(s.mul(broad, 0.62), s.mul(middle, 0.38)),
        0.33, 0.63
    )

    rough = s.madd(grain, 0.071, 0.378)
    rough = s.add(rough, s.mul(matte, 0.141))
    rough = s.add(rough, s.mul(shallow, 0.103))
    rough = s.add(rough, s.mul(scraping, 0.082))
    rough = s.sub(rough, s.mul(wet, 0.139))
    rough = s.sub(rough, s.mul(liquid, 0.216))
    rough = s.add(rough, s.mul(dried, 0.113))
    rough = s.add(rough, s.mul(dirt, 0.106))
    rough = s.sub(rough, s.mul(trapped, 0.080))
    rough = s.clamp(rough, 0.090, 0.73)

    height = s.total(
        s.mul(grain, 0.124),
        s.mul(abrasion, 0.119),
        s.mul(slime, 0.107),
        s.mul(cloudy, 0.154),
        s.mul(dirt, 0.245)
    )
    height = s.sub(height, s.mul(marks, 0.092))
    height = s.sub(height, s.mul(depth, 0.56))
    height = s.sub(height, s.mul(scraping, 0.22))
    height = s.sub(height, s.mul(trapped, 0.10))

    colour, rough, metallic, height = scale_overlay(
        s, colour, rough, height
    )

    return s.finish(colour, rough, metallic, height, 0.00041, 0.37)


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


materials = [
    exterior_material(),
    interior_material(),
    floor_material(),
    bracket_material(),
    grip_material(),
    steel_material(),
]

BODY = 0
CROWN = 0
INNER = 1
FLOOR = 2
YELLOW = 3
GRIP = 4
STEEL = 5


# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_smoothing = []
scale_coordinates = []
scale_tints = []
scale_vertices = set()


def vertex(co, local=(0.0, 0.0, 0.0), tint=0.0):
    vertices.append(tuple(co))
    scale_coordinates.append(tuple(local))
    scale_tints.append(tint)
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
# Dimensionally locked moulded shell
# ---------------------------------------------------------------------------

CORNER_STEPS = 7
DRAIN_CENTRES = (-0.214, 0.214)
DRAIN_HALF_PATCH = 0.016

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
# Open drain holes with moulded mouths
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
# Original moulded reinforcing ribs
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
# Original yellow cast brackets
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
# Original oval hand grips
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
# Original retaining washers and hexagonal fasteners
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
# Individual thin cod scales
# ---------------------------------------------------------------------------

def scale_shape(length, width, angle):
    outline = [
        (-0.96, -0.16),
        (-0.68, -0.60),
        (-0.13, -0.91),
        ( 0.45, -1.00),
        ( 0.89, -0.63),
        ( 1.00, -0.06),
        ( 0.85,  0.62),
        ( 0.36,  0.98),
        (-0.25,  0.87),
        (-0.81,  0.49),
    ]

    ca = math.cos(angle)
    sa = math.sin(angle)
    result = []

    for u, v in outline:
        u *= scale_rng.uniform(0.955, 1.025)
        v *= scale_rng.uniform(0.950, 1.025)

        a = u * length * 0.50
        b = v * width * 0.50

        result.append((
            a * ca - b * sa,
            a * sa + b * ca,
            u, v
        ))

    return result


def scale_chip(centre, tangent_a, tangent_b, normal,
               shape, material, overlap=0):
    centre = Vector(centre)
    tangent_a = Vector(tangent_a).normalized()
    tangent_b = Vector(tangent_b).normalized()
    normal = Vector(normal).normalized()

    tint = scale_rng.uniform(0.20, 0.97)
    thickness = scale_rng.uniform(0.000079, 0.000132)
    crown_rise = scale_rng.uniform(0.000090, 0.000175)
    curl = scale_rng.uniform(0.000044, 0.000150)
    tilt = scale_rng.uniform(-0.000039, 0.000039)
    lift = overlap * 0.000130

    bottom = []
    top = []

    for a, b, u, v in shape:
        p = centre + tangent_a * a + tangent_b * b
        free_edge = max(0.0, min(1.0, (u + 1.0) * 0.5))

        # The attached edge remains seated even when a free edge overlaps
        # another scale.
        elevation = (
            -0.000044
            + lift * free_edge
            + curl * free_edge * free_edge
            + tilt * v
        )

        local_opacity = 0.15 + 0.13 * free_edge

        vb = vertex(
            p + normal * elevation,
            (u, v, local_opacity * 0.84), tint
        )
        vt = vertex(
            p + normal * (elevation + thickness),
            (u, v, local_opacity), tint
        )

        bottom.append(vb)
        top.append(vt)
        scale_vertices.update((vb, vt))

    bridge(bottom, top, material, False)

    c_bottom = vertex(
        centre + normal * (-0.000056 + lift * 0.47),
        (-0.08, 0.0, 0.64), tint
    )
    c_top = vertex(
        centre + normal * (thickness + crown_rise + lift * 0.68),
        (-0.08, 0.0, 1.0), tint
    )

    scale_vertices.update((c_bottom, c_top))

    for i in range(len(top)):
        j = (i + 1) % len(top)
        face((c_bottom, bottom[j], bottom[i]), material, False)
        face((c_top, top[i], top[j]), material, True)


def valid_floor_scale(x, y, shape, x_edge):
    for dx, dy, u, v in shape:
        px = abs(x + dx)
        py = abs(y + dy)

        if x_edge and px <= 0.28762:
            return False

        if not x_edge and py <= 0.23262:
            return False

        qx = max(0.0, px - 0.2790)
        qy = max(0.0, py - 0.2225)

        if qx * qx + qy * qy > 0.01524 ** 2:
            return False

    return True


floor_clusters = [
    (-1, -1, True, [
        0.2177, 0.2143, 0.2118, 0.2072, 0.2051,
        0.2017, 0.1966, 0.1940, 0.1873, 0.1781,
    ]),
    (-1, -1, False, [
        0.2751, 0.2719, 0.2692, 0.2646,
        0.2618, 0.2568, 0.2498, 0.2413,
    ]),
    (1, 1, True, [
        0.2170, 0.2141, 0.2104, 0.2073,
        0.2019, 0.1989, 0.1907,
    ]),
    (1, 1, False, [
        0.2749, 0.2712, 0.2676, 0.2650,
        0.2616, 0.2540, 0.2471,
    ]),
]

for sx, sy, x_edge, positions in floor_clusters:
    previous = None
    previous_layer = 0

    for distance in positions:
        placed = False

        for attempt in range(120):
            if x_edge:
                x = sx * scale_rng.uniform(0.29065, 0.29140)
                y = sy * (distance + scale_rng.uniform(-0.00045, 0.00045))
                length = scale_rng.uniform(0.0050, 0.00775)
                width = scale_rng.uniform(0.00425, 0.00565)
                angle = PI * 0.5 + scale_rng.uniform(-0.38, 0.38)
            else:
                x = sx * (distance + scale_rng.uniform(-0.00040, 0.00040))
                y = sy * scale_rng.uniform(0.23511, 0.23552)
                length = scale_rng.uniform(0.0048, 0.00770)
                width = scale_rng.uniform(0.00425, 0.00478)
                angle = scale_rng.uniform(-0.245, 0.245)

            if scale_rng.random() < 0.43:
                angle += PI

            shape = scale_shape(length, width, angle)

            if not valid_floor_scale(x, y, shape, x_edge):
                continue

            overlap = 0

            if previous is not None:
                dx = previous[0] - x
                dy = previous[1] - y
                separation = math.sqrt(dx * dx + dy * dy)

                if separation < 0.0045:
                    overlap = 1 if previous_layer == 0 else 0

            scale_chip(
                (x, y, 0.034015),
                (1.0, 0.0, 0.0),
                (0.0, 1.0, 0.0),
                (0.0, 0.0, 1.0),
                shape, FLOOR, overlap
            )

            previous = (x, y)
            previous_layer = overlap
            placed = True
            break

        assert placed, "Unable to fit a scale inside its floor margin."


# A few individual scales adhered to the sloping interior walls.
slope_x = 0.005 / 0.105
slope_y = 0.0065 / 0.105

wall_scales = [
    (True,  -1, -0.2040, 0.0485,  0.42),
    (True,  -1, -0.1710, 0.0630, -0.87),
    (False, -1, -0.2560, 0.0550,  1.02),
    (False, -1,  0.1730, 0.0710, -0.49),
    (True,   1,  0.2080, 0.0450,  0.71),
    (False,  1,  0.2480, 0.0610, -1.21),
    (True,   1, -0.1150, 0.0790,  0.19),
]

for x_wall, side, lateral, z, angle in wall_scales:
    if x_wall:
        centre = (
            side * (inside_width(z) - 0.000012),
            lateral,
            z
        )
        normal = Vector((-float(side), 0.0, slope_x)).normalized()
        tangent_a = Vector((0.0, 1.0, 0.0))
        tangent_b = Vector((side * slope_x, 0.0, 1.0)).normalized()

    else:
        centre = (
            lateral,
            side * (inside_depth(z) - 0.000012),
            z
        )
        normal = Vector((0.0, -float(side), slope_y)).normalized()
        tangent_a = Vector((1.0, 0.0, 0.0))
        tangent_b = Vector((0.0, side * slope_y, 1.0)).normalized()

    shape = scale_shape(
        scale_rng.uniform(0.0052, 0.00770),
        scale_rng.uniform(0.00430, 0.00620),
        angle
    )

    scale_chip(
        centre, tangent_a, tangent_b, normal,
        shape, INNER, 0
    )


# ---------------------------------------------------------------------------
# Assemble a single mesh
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("FishTote")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for polygon, mat, smooth in zip(mesh.polygons, face_materials, face_smoothing):
    polygon.material_index = mat
    polygon.use_smooth = smooth

mesh.attributes.new(
    name="scale_local", type='FLOAT_VECTOR', domain='POINT'
)
mesh.attributes.new(
    name="scale_tint", type='FLOAT', domain='POINT'
)

local_attr = mesh.attributes["scale_local"]
tint_attr = mesh.attributes["scale_tint"]

for i in scale_vertices:
    local_attr.data[i].vector = scale_coordinates[i]
    tint_attr.data[i].value = scale_tints[i]


# ---------------------------------------------------------------------------
# Outward normals for every enclosed component
# ---------------------------------------------------------------------------

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

assert all(e.is_manifold for e in bm.edges), \
    "An open or non-manifold construction edge was found."

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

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

    assert abs(volume6) > 1.0e-15, \
        "A component has zero enclosed volume."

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

assert mesh.attributes.get("scale_local") is not None
assert mesh.attributes.get("scale_tint") is not None


# ---------------------------------------------------------------------------
# Verify the original physical envelope and usable interior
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

for w, d, radius, z, mat in profiles[inner_drain_high - 1:]:
    qx = max(0.0, 0.2875 - (w - radius))
    qy = max(0.0, 0.2325 - (d - radius))
    safe_radius = radius * math.cos(PI / (4.0 * CORNER_STEPS))
    assert qx * qx + qy * qy < safe_radius ** 2

local_attr = mesh.attributes["scale_local"]

is_scale = [
    local_attr.data[i].vector.z > 0.001
    for i in range(len(mesh.vertices))
]

for poly in mesh.polygons:
    if poly.material_index in (YELLOW, GRIP, STEEL):
        assert all(
            mesh.vertices[i].co.z < 0.1250
            for i in poly.vertices
        )

    if any(is_scale[i] for i in poly.vertices):
        coords = [mesh.vertices[i].co for i in poly.vertices]

        assert (
            all(p.x > 0.2875 for p in coords)
            or all(p.x < -0.2875 for p in coords)
            or all(p.y > 0.2325 for p in coords)
            or all(p.y < -0.2325 for p in coords)
        )

    elif poly.material_index == FLOOR:
        assert all(
            abs(mesh.vertices[i].co.z - 0.0340) < eps
            for i in poly.vertices
        )

assert len(mesh.uv_layers) == 0

tote = bpy.data.objects.new("FishTote", mesh)
bpy.context.scene.collection.objects.link(tote)

tote.location = (0.0, 0.0, 0.0)
tote.rotation_euler = (0.0, 0.0, 0.0)
tote.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = tote
tote.select_set(True)
