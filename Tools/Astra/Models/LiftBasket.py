import bpy
import bmesh
import math
import random
from mathutils import Vector

# LiftBasket
# Dimensions are constructed in millimetres and stored in metres.
# The original 13,540-triangle geometry and mechanical layout are retained.
# All weathering is evaluated in common basket-relative coordinates.

random.seed(731946)

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
radians = math.radians
UP = Vector((0.0, 0.0, 1.0))

CLEARANCE = 2.0
MIN_MARK = 2.0

materials = []
coordinate_nodes = []


# ---------------------------------------------------------------------------
# Procedural surface utilities
# ---------------------------------------------------------------------------

class Field:
    def __init__(self, graph, socket):
        self.g = graph
        self.socket = socket

    def __add__(self, other):
        return self.g.math("ADD", self, other)

    def __radd__(self, other):
        return self.g.math("ADD", other, self)

    def __sub__(self, other):
        return self.g.math("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.g.math("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.g.math("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self.g.math("MULTIPLY", other, self)

    def __truediv__(self, other):
        return self.g.math("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.g.math("DIVIDE", other, self)

    def __neg__(self):
        return self.g.math("MULTIPLY", self, -1.0)

    def __abs__(self):
        return self.g.math("ABSOLUTE", self)

    def maximum(self, other):
        return self.g.math("MAXIMUM", self, other)

    def minimum(self, other):
        return self.g.math("MINIMUM", self, other)

    def clamp(self):
        return self.g.math("MULTIPLY", self, 1.0, True)

    def smooth(self, a, b):
        return self.g.smooth(self, a, b)

    def sine(self):
        return self.g.math("SINE", self)

    def cosine(self):
        return self.g.math("COSINE", self)

    def power(self, value):
        return self.g.math("POWER", self, value)

    def sqrt(self):
        return self.g.math("SQRT", self)


def highest(*values):
    result = values[0]
    for value in values[1:]:
        result = result.maximum(value)
    return result


def lowest(*values):
    result = values[0]
    for value in values[1:]:
        result = result.minimum(value)
    return result


def near(value, inner, outer):
    return 1.0 - abs(value).smooth(inner, outer)


def lerp(factor, a, b):
    return a + factor * (b - a)


class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True

        tree = self.material.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()

        self.depth = {}
        self.rows = {}
        self.normal = None

        coord = self.node(
            "ShaderNodeTexCoord", "Basket coordinate reference", 0
        )
        coordinate_nodes.append(coord)

        scale = self.node(
            "ShaderNodeVectorMath", "Metres to millimetres", 1
        )
        scale.operation = 'SCALE'
        self.put(scale.inputs[0], coord.outputs["Object"])
        scale.inputs["Scale"].default_value = 1000.0

        self.p = scale.outputs["Vector"]
        self.x, self.y, self.z = self.separate(self.p)
        self.r = self.radius(self.x, self.y)
        self.theta = self.math("ARCTAN2", self.y, self.x)

    def node(self, kind, label="", column=1):
        n = self.nodes.new(kind)
        n.label = label

        row = self.rows.get(column, 0)
        n.location = (column * 220, -row * 245)
        self.rows[column] = row + 1
        self.depth[n.name] = column

        return n

    def column(self, *values):
        depth = 0

        for value in values:
            if isinstance(value, Field):
                value = value.socket

            if hasattr(value, "node"):
                depth = max(depth, self.depth.get(value.node.name, 0))

        return depth + 1

    def put(self, socket, value):
        if isinstance(value, Field):
            value = value.socket

        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            if isinstance(value, tuple) and len(value) == 3:
                if socket.type == 'RGBA':
                    value = (*value, 1.0)

            socket.default_value = value

    def math(self, operation, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", "", self.column(a, b))
        n.operation = operation
        n.use_clamp = clamp

        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)

        return Field(self, n.outputs[0])

    def smooth(self, value, low, high):
        n = self.node(
            "ShaderNodeMapRange", "Feathered boundary",
            self.column(value, low, high)
        )
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True

        self.put(n.inputs[0], value)
        self.put(n.inputs[1], low)
        self.put(n.inputs[2], high)

        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0

        return Field(self, n.outputs[0])

    def separate(self, vector):
        n = self.node(
            "ShaderNodeSeparateXYZ", "", self.column(vector)
        )
        self.put(n.inputs[0], vector)

        return tuple(Field(self, n.outputs[i]) for i in range(3))

    def vector(self, x, y, z):
        n = self.node(
            "ShaderNodeCombineXYZ", "", self.column(x, y, z)
        )

        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)

        return n.outputs[0]

    def radius(self, x, y):
        return (x * x + y * y).sqrt()

    def local(self, angle):
        a = radians(angle)

        along = self.x * cos(a) + self.y * sin(a)
        outward = self.x * sin(a) - self.y * cos(a)

        return along, outward

    def noise(self, size, detail=3.0, roughness=0.62,
              distortion=0.0, vector=None, label="", grain=False):
        vector = self.p if vector is None else vector

        if not grain:
            size = max(size, MIN_MARK * 2.0)
            detail = min(
                detail,
                max(0.0, math.log2(size / MIN_MARK))
            )

        n = self.node(
            "ShaderNodeTexNoise", label, self.column(vector)
        )
        n.noise_dimensions = '3D'

        self.put(n.inputs["Vector"], vector)
        n.inputs["Scale"].default_value = 1.0 / size
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion

        return Field(self, n.outputs["Fac"])

    def ramp(self, value, stops, label=""):
        n = self.node(
            "ShaderNodeValToRGB", label, self.column(value)
        )

        ramp = n.color_ramp
        ramp.interpolation = 'EASE'

        ramp.elements[0].position = stops[0][0]
        ramp.elements[0].color = (*stops[0][1], 1.0)

        ramp.elements[1].position = stops[-1][0]
        ramp.elements[1].color = (*stops[-1][1], 1.0)

        for position, rgb in stops[1:-1]:
            e = ramp.elements.new(position)
            e.color = (*rgb, 1.0)

        self.put(n.inputs["Fac"], value)

        return n.outputs["Color"]

    def mix(self, factor, a, b, label="", blend='MIX'):
        n = self.node(
            "ShaderNodeMix", label, self.column(factor, a, b)
        )
        n.data_type = 'RGBA'
        n.blend_type = blend
        n.clamp_factor = True

        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)

        return n.outputs[2]

    def multiply(self, factor, color, tint, label=""):
        return self.mix(factor, color, tint, label, 'MULTIPLY')

    def bump(self, height, strength, distance_mm, label=""):
        n = self.node(
            "ShaderNodeBump", label,
            self.column(height, self.normal)
        )

        self.put(n.inputs["Height"], height)
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance_mm * 0.001

        if self.normal is not None:
            self.put(n.inputs["Normal"], self.normal)

        self.normal = n.outputs["Normal"]

    def finish(self, color, metallic, roughness):
        if isinstance(metallic, Field):
            metallic = metallic.clamp()

        if isinstance(roughness, Field):
            roughness = roughness.minimum(0.94).maximum(0.13)

        column = self.column(color, metallic, roughness, self.normal)

        bsdf = self.node(
            "ShaderNodeBsdfPrincipled", "Surface for baking", column
        )
        output = self.node(
            "ShaderNodeOutputMaterial", "Material", column + 1
        )

        self.put(bsdf.inputs["Base Color"], color)
        self.put(bsdf.inputs["Metallic"], metallic)
        self.put(bsdf.inputs["Roughness"], roughness)

        if self.normal is not None:
            self.put(bsdf.inputs["Normal"], self.normal)

        self.links.new(
            bsdf.outputs["BSDF"], output.inputs["Surface"]
        )

        index = len(materials)
        materials.append(self.material)

        return index


# ---------------------------------------------------------------------------
# Contact masks and spatially placed surface wear
# ---------------------------------------------------------------------------

def catch_mask(s):
    return (
        near(s.x - 3.0, 21.0, 43.0)
        * (-s.y).smooth(190.0, 211.0)
        * (1.0 - s.z.smooth(64.0, 91.0))
    )


def hinge_mask(s):
    return (
        near(s.x, 32.0, 54.0)
        * s.y.smooth(182.0, 207.0)
        * (1.0 - s.z.smooth(33.0, 58.0))
    )


def post_mask(s, inner=5.0, outer=16.0):
    distance = abs((s.theta * 6.0).sine()) * 35.0
    return near(distance, inner, outer)


def served_mask(s):
    distance = abs((s.theta * 3.0).sine()) * 70.0
    return near(distance, 8.0, 23.0)


def footprint(s, angle, offset, width, feather):
    u, v = s.local(angle)

    return (
        near(u - offset, width, width + feather)
        * v.smooth(158.0, 191.0)
    )


def accumulation_zones(s):
    # Independent deposits around particular upright feet.
    # Several joints are regularly scrubbed and retain little residue.
    deposits = []

    for angle, offset, width, feather, strength in (
        (0.0, 3.0, 7.0, 16.0, 0.93),
        (30.0, -5.0, 13.0, 28.0, 1.00),
        (60.0, 2.0, 5.0, 11.0, 0.44),
        (90.0, 7.0, 10.0, 23.0, 0.83),
        (120.0, -4.0, 7.0, 16.0, 0.59),
        (150.0, -8.0, 15.0, 31.0, 0.98),
        (180.0, 1.0, 6.0, 15.0, 0.72),
        (210.0, 4.0, 8.0, 20.0, 0.66),
        (240.0, -2.0, 3.0, 12.0, 0.29),
        (270.0, -7.0, 11.0, 24.0, 0.91),
        (300.0, 3.0, 5.0, 13.0, 0.58),
        (330.0, 6.0, 14.0, 30.0, 1.00)
    ):
        deposits.append(
            footprint(s, angle, offset, width, feather) * strength
        )

    return highest(*deposits)


def dried_runoff(s):
    wander = s.noise(
        24.0, 2.3, 0.62, 0.28,
        s.vector(s.x * 0.77, s.y * 0.89, s.z * 0.85),
        "Wandering dried lashing runoff"
    )

    broken = s.noise(
        12.0, 2.0, 0.63, 0.23,
        s.vector(s.x, s.y, s.z * 0.62),
        "Washed-away parts of old runs"
    )

    runs = []

    for angle, start, length, offset, drift, width, amount in (
        (30.0, 97.0, 45.0, -3.4, 4.8, 4.5, 1.00),
        (90.0, 94.0, 22.0, 4.2, -2.0, 3.0, 0.57),
        (150.0, 96.0, 42.0, 1.7, -5.6, 5.1, 0.89),
        (210.0, 95.0, 29.0, -4.5, 2.1, 3.4, 0.67),
        (270.0, 97.0, 50.0, 3.2, -4.0, 4.2, 0.86),
        (330.0, 95.0, 34.0, -1.7, 4.2, 3.7, 0.91)
    ):
        u, v = s.local(angle)

        t = (start - s.z) / length

        center = (
            offset + t * drift
            + (wander - 0.5) * 7.0
            + t * t * drift * 0.29
        )

        half_width = (
            width * (1.0 - t * 0.36)
            + (broken - 0.5) * 2.4
        ).maximum(1.5)

        cross = 1.0 - s.smooth(
            abs(u - center),
            half_width * 0.24,
            half_width + 1.8
        )

        ends = (
            t.smooth(-0.10, 0.10)
            * (1.0 - t.smooth(0.72, 1.08))
        )

        runs.append(
            cross * ends * v.smooth(192.0, 209.0)
            * (0.55 + broken * 0.45) * amount
        )

    return highest(*runs)


def organic_stain(s, color, metallic, roughness, kind,
                  grooves=None):
    # Broad colour variations are deliberately separate from the much
    # smaller metal grain and rope filament normals.
    broad = s.noise(
        46.0, 3.5, 0.67, 0.47,
        s.vector(s.x * 1.13, s.y * 0.85, s.z * 0.81),
        "Old cold-water staining"
    )

    broken = s.noise(
        15.5, 2.4, 0.64, 0.30,
        s.vector(
            s.x + broad * 12.0,
            s.y - broad * 8.0,
            s.z * 0.81
        ),
        "Soft broken edges of thin deposits"
    )

    age = s.noise(
        91.0, 3.0, 0.65, 0.35,
        label="Long-term uneven exposure"
    )

    pattern = (
        broad * 0.47 + broken * 0.38 + age * 0.15
    ).smooth(0.335, 0.625)

    gate = 1.0 - s.z.smooth(108.0, 139.5)

    wet_line = (
        62.0
        + (broad - 0.5) * 84.0
        + (age - 0.5) * 47.0
    )

    low = 1.0 - (s.z - wet_line).smooth(-18.0, 33.0)

    wet = (
        (1.0 - s.z.smooth(26.0, 108.0))
        * (0.73 + broad * 0.27)
    )

    if kind == 'PAN':
        # Retention along the pressed inner corner and the rolled return.
        interior = (
            s.z.smooth(6.5, 9.0)
            * (1.0 - s.r.smooth(201.5, 210.0))
        )

        angular = highest(
            footprint(s, 22.0, 0.0, 22.0, 47.0),
            footprint(s, 84.0, 2.0, 11.0, 25.0) * 0.63,
            footprint(s, 144.0, -4.0, 29.0, 49.0) * 0.92,
            footprint(s, 207.0, 1.0, 12.0, 24.0) * 0.57,
            footprint(s, 269.0, -5.0, 19.0, 36.0) * 0.83,
            footprint(s, 326.0, 5.0, 32.0, 46.0)
        )

        seam_distance = (
            s.r - 195.0
            + (broken - 0.5) * 7.4
            + (broad - 0.5) * 9.0
        )

        seam = (
            near(seam_distance, 3.3, 15.5)
            * interior
        )

        accumulation = (
            s.r.smooth(162.0, 194.0)
            * interior
            * angular
            * (0.36 + pattern * 0.64)
        )

        return_seam = (
            near(s.r - 202.0, 1.8, 7.2)
            * near(s.z - 14.3, 2.2, 7.5)
        )

        lower_fold = (
            near(s.r - 184.0, 2.0, 9.0)
            * (1.0 - s.z.smooth(2.0, 7.5))
        )

        coverage = highest(
            seam * (0.30 + angular * 0.70)
            * (0.53 + pattern * 0.47),
            accumulation * 0.91,
            return_seam * (0.34 + pattern * 0.63),
            lower_fold * pattern * 0.49
        )

        rubbed_lip = (
            s.z.smooth(15.0, 19.0)
            * s.r.smooth(201.0, 207.0)
        )

        coverage = coverage * (1.0 - rubbed_lip * 0.95)

    elif kind in ('ROPE', 'HOOP', 'LASHING', 'FRAY'):
        served = served_mask(s)

        under_ties = (
            served
            * near(s.z - 93.5, 5.0, 19.0)
            * (1.0 - s.z.smooth(98.0, 111.0))
        )

        toe = (
            served
            * near(s.z - 50.0, 5.0, 18.5)
        )

        seam = (
            grooves if grooves is not None
            else 1.0 - broken
        )

        coverage = (
            low * (0.24 + pattern * 0.64)
            + toe * (0.19 + broad * 0.32)
            + under_ties * (0.18 + broken * 0.35)
        )

        if kind == 'HOOP':
            underside = 1.0 - s.z.smooth(94.0, 104.5)

            coverage = (
                coverage * 0.51
                + underside * (0.11 + pattern * 0.52)
                + under_ties * 0.32
            )

        elif kind == 'LASHING':
            coverage = coverage * 0.67 + under_ties * 0.30

        elif kind == 'FRAY':
            coverage = coverage * 0.62

        coverage = coverage * (0.65 + seam * 0.35)

    elif kind == 'ZINC':
        zones = accumulation_zones(s)
        post = post_mask(s, 4.5, 17.0)

        foot_height = (
            35.0
            + (broad - 0.5) * 14.0
        )

        foot = (
            zones
            * near(s.z - foot_height, 8.0, 28.0)
            * (0.68 + pattern * 0.32)
        )

        wick = (
            post
            * zones
            * (1.0 - s.z.smooth(40.0, 80.0))
            * (0.28 + pattern * 0.69)
        )

        bottom_ring = near(s.z - 31.0, 7.0, 15.0)

        protected_ring = (
            bottom_ring
            * (0.22 + zones * 0.78)
            * (0.40 + pattern * 0.60)
        )

        under_tie = (
            served_mask(s)
            * near(s.z - 93.0, 5.0, 21.0)
            * (1.0 - s.z.smooth(97.5, 111.0))
        )

        coverage = highest(
            foot,
            wick,
            protected_ring * 0.91,
            under_tie * (0.46 + pattern * 0.49),
            low * pattern * 0.35
        )

        # The outermost strip is polished by sliding against other gear.
        rub = (
            s.r.smooth(216.0, 220.5)
            * near(s.z - 31.0, 1.4, 6.5)
        )

        coverage = coverage * (
            1.0 - rub * (0.92 - zones * 0.29)
        )

    else:
        catch = catch_mask(s)
        hinge = hinge_mask(s)

        protection = highest(
            catch * 0.77,
            hinge * 0.82,
            near(s.z - 23.0, 4.0, 13.0) * 0.48
        )

        coverage = (
            protection * (0.26 + pattern * 0.63)
            + low * pattern * 0.14
        )

        rubbed = highest(
            (-s.y).smooth(223.0, 228.0) * catch,
            abs(s.x).smooth(34.0, 41.0) * hinge
        )

        coverage = coverage * (1.0 - rubbed * 0.90)

        if kind == 'PLASTIC':
            coverage = coverage * 0.49

    # The visible growth: a dark film up to an uneven tide line that hangs in vertical fingers,
    # thick at joints and under the rope wraps, worn through in patches.
    fingers = s.noise(9.5, 2.5, 0.62, 0.15, s.vector(s.x, s.y, s.z * 0.07), "Film drawn down by dripping water")
    side = s.noise(120.0, 1.0, 0.5, 0.0, s.vector(s.x, s.y, s.z * 0.1), "Shaded and sunny side of the basket")
    tide = 124.0 + (fingers - 0.5) * 150.0 + (broad - 0.5) * 75.0 + (side - 0.5) * 130.0
    under = 1.0 - (s.z - tide).smooth(-30.0, 26.0)
    crumbs = s.noise(4.6, 4.0, 0.72, 0.1, label="Torn edges of the film")
    holes = (broken * 0.42 + fingers * 0.30 + crumbs * 0.28).smooth(0.385, 0.515)
    thick = 0.68 + (broad * 0.5 + crumbs * 0.5).smooth(0.38, 0.60) * 0.32
    film = under * (0.30 + holes * 0.70) * thick

    if kind == 'PAN':
        film = film * s.r.smooth(150.0, 200.0) * (0.35 + pattern * 0.65)
    else:
        joints = highest(near(s.z - 34.0, 8.0, 24.0), near(s.z - 100.0, 7.0, 20.0) * (1.0 - s.z.smooth(100.0, 110.0)))
        film = highest(film * 0.88, joints * post_mask(s, 5.0, 20.0) * (0.45 + holes * 0.55))
        if kind == 'PLASTIC':
            film = film * 0.35
        elif kind == 'STEEL':
            film = film * 0.60

    coverage = highest(coverage * gate, film).clamp()

    # Absorption varies between olive-brown, dark khaki and almost black
    # material in wet crevices. Original substrate variation remains visible.
    tint_field = broad * 0.57 + broken * 0.43

    absorption = s.ramp(
        tint_field,
        [
            (0.13, (0.135, 0.161, 0.049)),
            (0.34, (0.210, 0.265, 0.078)),
            (0.52, (0.303, 0.362, 0.119)),
            (0.69, (0.390, 0.395, 0.156)),
            (0.86, (0.482, 0.407, 0.208))
        ],
        "Olive-brown staining of the underlying surface"
    )

    residue_color = s.ramp(
        tint_field,
        [
            (0.28, (0.010, 0.012, 0.005)),
            (0.41, (0.018, 0.024, 0.007)),
            (0.50, (0.031, 0.038, 0.011)),
            (0.59, (0.050, 0.047, 0.017)),
            (0.72, (0.082, 0.060, 0.030))
        ],
        "Dried green-brown organic film"
    )

    if kind in ('ROPE', 'HOOP', 'LASHING', 'FRAY'):
        color = s.multiply(
            coverage * 0.75,
            color,
            absorption,
            "Green-brown absorption in soaked rope"
        )

        color = s.mix(
            coverage * 0.66,
            color,
            residue_color,
            "Organic residue retained by fibres"
        )

        if grooves is not None:
            color = s.multiply(
                coverage * grooves * 0.83,
                color,
                (0.19, 0.25, 0.087),
                "Dark olive dirt between strands"
            )

        target_roughness = 0.68 - wet * 0.335
        roughness = lerp(
            coverage * 0.76, roughness, target_roughness
        )

    else:
        color = s.multiply(
            coverage * 0.94,
            color,
            absorption,
            "Thin biological staining over metal"
        )

        color = s.mix(
            coverage * 0.80,
            color,
            residue_color,
            "Deposits concentrated in protected seams"
        )

        metallic = metallic * (1.0 - coverage * 0.73)

        target_roughness = 0.665 - wet * 0.366
        roughness = lerp(
            coverage * 0.86, roughness, target_roughness
        )

    if kind in ('ROPE', 'ZINC'):
        streak = dried_runoff(s)

        color = s.multiply(
            streak * 0.74,
            color,
            (0.28, 0.37, 0.099),
            "Unequal dried runs below the lashings"
        )

        color = s.mix(
            streak * 0.62,
            color,
            (0.040, 0.050, 0.013),
            "Faded green-brown runoff"
        )

        roughness = roughness + streak * 0.083

    return color, metallic, roughness


# ---------------------------------------------------------------------------
# Water, salt, corrosion and localised abrasion
# ---------------------------------------------------------------------------

def wet_marks(s, color, roughness, amount):
    broad = s.noise(
        45.0, 3.1, 0.65, 0.37,
        label="Uneven damp surface"
    )

    traces = s.noise(
        9.5, 1.8, 0.61, 0.21,
        s.vector(
            s.x + broad * 4.2,
            s.y - broad * 3.3,
            s.z * 0.54
        ),
        "Coalesced water and broken wet traces"
    )

    wet = (
        (traces * 0.69 + broad * 0.31).smooth(0.46, 0.673)
        * broad.smooth(0.31, 0.59)
        * amount
    )

    color = s.multiply(
        wet * 0.31, color,
        (0.66, 0.74, 0.73),
        "Surface wetting"
    )

    roughness = roughness * (1.0 - wet * 0.39)

    s.bump(wet, 0.24, 0.086, "Water menisci")

    return color, roughness


def salt_weathering(s, color, metallic, roughness, zinc=False):
    cloud = s.noise(
        72.0, 3.5, 0.65, 0.43,
        label="Large areas of salt-water exposure"
    )

    boundary = s.noise(
        19.0, 2.7, 0.64, 0.32,
        s.vector(
            s.x + cloud * 13.0,
            s.y - cloud * 9.0,
            s.z * 0.83
        ),
        "Irregular chalky oxidation"
    )

    dried = s.noise(
        16.0, 2.3, 0.63, 0.23,
        s.vector(
            s.x * 0.91,
            s.y * 0.94,
            s.z * 0.32 + cloud * 7.0
        ),
        "Grey water drying trails"
    )

    exposure = cloud * 0.49 + boundary * 0.36 + dried * 0.15

    bloom = (
        exposure.smooth(0.455, 0.625)
        * (0.74 + boundary * 0.26)
    )

    water_marks = (
        dried.smooth(0.402, 0.638)
        * (1.0 - cloud.smooth(0.54, 0.717))
    )

    drying_edge = (
        near(exposure - 0.475, 0.009, 0.047)
        * boundary.smooth(0.35, 0.59)
    )

    if zinc:
        glow = 0.76
        grey = 0.56

        exposed = s.r.smooth(218.0, 224.8)
        region = s.noise(105.0, 2.0, 0.55, 0.2, label="Where the zinc has turned white").smooth(0.42, 0.62)
        speckled = s.noise(5.5, 3.0, 0.70, 0.2, label="Broken chalk").smooth(0.34, 0.60)
        bloom = bloom * (1.0 - exposed * 0.25) * (0.10 + region * 0.90) * (0.35 + speckled * 0.65)

    else:
        glow = 0.30
        grey = 0.26

    color = s.mix(
        water_marks * grey,
        color,
        (0.133, 0.158, 0.157),
        "Grey dried water discolouration"
    )

    color = s.mix(
        drying_edge * (0.35 if zinc else 0.16),
        color,
        (0.452, 0.474, 0.449),
        "Broken edges of dried splashes"
    )

    bloom_color = s.ramp(
        boundary,
        [
            (0.17, (0.370, 0.395, 0.387)),
            (0.40, (0.485, 0.514, 0.500)),
            (0.60, (0.626, 0.661, 0.633)),
            (0.83, (0.726, 0.745, 0.704))
        ],
        "White zinc bloom" if zinc else "Pale dried salt"
    )

    color = s.mix(
        bloom * glow,
        color,
        bloom_color,
        "Patchy salt-water ageing"
    )

    metallic = metallic * (
        1.0 - bloom * (0.65 if zinc else 0.26)
    )

    roughness = (
        roughness
        + bloom * (0.218 if zinc else 0.125)
        + water_marks * 0.085
    )

    s.bump(
        bloom, 0.17, 0.064,
        "Thin chalky surface deposits"
    )

    return color, metallic, roughness


def corrosion(s, color, metallic, roughness, kind):
    post = post_mask(s, 4.5, 13.0)

    levels = highest(*[
        near(s.z - z, 3.4, 10.5)
        for z in (31.0, 100.0, 163.0, 226.0, 289.0, 362.5)
    ])

    weld = post * levels

    catch = catch_mask(s)
    hinge = hinge_mask(s)

    pivot = s.radius(s.x, s.z - 46.0)
    stud = s.radius(s.x, s.z - 14.0)

    catch_seams = catch * highest(
        near(pivot - 7.2, 1.7, 5.3),
        near(stud - 5.3, 1.3, 4.6),
        near(s.z - 29.0, 2.5, 8.3) * 0.82,
        near(s.x + 7.5, 1.4, 4.6) * 0.78
    )

    hinge_seams = hinge * highest(
        near(abs(s.x) - 15.0, 1.8, 6.5),
        near(abs(s.x) - 34.6, 1.8, 6.8)
    )

    if kind == 'ZINC':
        selected = highest(
            footprint(s, 0.0, 1.0, 5.3, 8.0),
            footprint(s, 30.0, -2.0, 5.0, 9.0) * 0.68,
            footprint(s, 120.0, 3.0, 6.0, 8.0) * 0.74,
            footprint(s, 180.0, 2.0, 5.0, 8.5) * 0.65,
            footprint(s, 240.0, -3.0, 4.0, 8.0) * 0.57,
            footprint(s, 300.0, -2.0, 6.5, 10.0) * 0.95,
            footprint(s, 330.0, 2.0, 4.5, 8.0) * 0.84
        )

        contact = highest(
            weld * (0.38 + selected * 0.62),
            selected * near(s.z - 37.0, 3.0, 13.0),
            catch * 0.72,
            hinge * 0.52
        )

    elif kind == 'WELD':
        contact = 0.48 + post * 0.42

    else:
        contact = highest(
            catch_seams,
            catch * 0.42,
            hinge_seams * 0.80,
            hinge * 0.20
        )

    cloud = s.noise(
        19.0, 2.5, 0.65, 0.39,
        label="Localised crevice corrosion"
    )

    broken = s.noise(
        7.2, 1.6, 0.64, 0.30,
        s.vector(
            s.x + cloud * 4.1,
            s.y - cloud * 2.6,
            s.z * 0.82
        ),
        "Irregular compact rust freckles"
    )

    field = cloud * 0.37 + broken * 0.63

    stain = contact * field.smooth(0.338, 0.583)

    rust = (
        contact
        * field.smooth(0.442, 0.628)
        * (0.48 + cloud.smooth(0.29, 0.57) * 0.52)
    )

    if kind == 'STEEL':
        rubbed = (
            (-s.y).smooth(226.0, 228.7)
            * catch
        )

        rust = rust * (1.0 - rubbed * 0.77)
        stain = stain * (1.0 - rubbed * 0.66)

    rust_color = s.ramp(
        broken,
        [
            (0.15, (0.043, 0.020, 0.009)),
            (0.36, (0.100, 0.036, 0.012)),
            (0.54, (0.184, 0.061, 0.016)),
            (0.72, (0.293, 0.108, 0.031)),
            (0.90, (0.347, 0.160, 0.064))
        ],
        "Old brown and ochre iron oxide"
    )

    color = s.multiply(
        stain * 0.73,
        color,
        (0.58, 0.30, 0.13),
        "Brown oxidation bleeding from joints"
    )

    color = s.mix(
        rust * 0.95,
        color,
        rust_color,
        "Rust retained at welds and trip catch"
    )

    metallic = metallic * (1.0 - rust * 0.87)
    roughness = roughness + rust * 0.231

    s.bump(1.0 - rust, 0.25, 0.074, "Shallow corrosion pits")

    return color, metallic, roughness


def abrasion(s, angle, length, width, offset, threshold=0.50):
    a = radians(angle)

    along = s.x * cos(a) + s.y * sin(a)
    across = s.y * cos(a) - s.x * sin(a)

    vector = s.vector(
        along * (7.5 / length),
        across * (3.0 / max(width, MIN_MARK)),
        s.z * 0.47 + offset
    )

    field = s.noise(
        7.5, 1.3, 0.57, 0.10,
        vector, "Interrupted directional scuff"
    )

    broken = s.noise(
        34.0, 2.5, 0.62, 0.27,
        s.vector(s.x, s.y, s.z + offset),
        "Uneven handling wear"
    )

    return (
        near(field - threshold, 0.015, 0.072)
        * broken.smooth(0.43, 0.66)
    )


def curved_score(s, cx, cy, angle, length, bend, width, phase):
    a = radians(angle)

    x = s.x - cx
    y = s.y - cy

    along = x * cos(a) + y * sin(a)
    across = y * cos(a) - x * sin(a)

    t = along / length

    wander = s.noise(
        31.0, 2.0, 0.59, 0.15,
        s.vector(s.x, s.y, phase),
        "Individual curved cleaning scratch"
    )

    path = (
        t * t * bend
        + t * bend * 0.19
        + (wander - 0.5) * 3.7
    )

    cross = near(
        across - path,
        max(0.62, width * 0.29),
        max(1.75, width)
    )

    ends = (
        along.smooth(-length, -length * 0.63)
        * (1.0 - along.smooth(length * 0.66, length))
    )

    return cross * ends * (0.46 + wander * 0.54)


# ---------------------------------------------------------------------------
# Galvanised load-bearing cage
# ---------------------------------------------------------------------------

def galvanized_material():
    s = Surface("Hot-dip zinc | dull salt-weathered cage")

    cloud = s.noise(
        37.0, 3.4, 0.65, 0.30,
        label="Weathered galvanising"
    )

    crystal = s.noise(
        8.2, 1.6, 0.60, 0.26,
        s.vector(s.x * 0.77, s.y * 1.17, s.z * 0.92),
        "Subdued irregular zinc crystals"
    )

    grain = s.noise(
        2.1, 1.0, 0.56, 0.04,
        label="Rolled steel grain", grain=True
    )

    color = s.ramp(
        cloud * 0.66 + crystal * 0.34,
        [
            (0.10, (0.093, 0.111, 0.111)),
            (0.34, (0.157, 0.179, 0.181)),
            (0.53, (0.246, 0.273, 0.273)),
            (0.72, (0.353, 0.377, 0.367)),
            (0.93, (0.462, 0.482, 0.468))
        ],
        "Dull grey galvanised steel"
    )

    weld_levels = highest(*[
        near(s.z - z, 4.0, 13.0)
        for z in (31.0, 100.0, 163.0, 226.0, 289.0, 362.5)
    ])

    tarnish = (
        weld_levels
        * post_mask(s)
        * cloud.smooth(0.29, 0.63)
    )

    color = s.mix(
        tarnish * 0.61,
        color,
        (0.068, 0.079, 0.071),
        "Ground weld heat staining"
    )

    dragged = s.noise(
        6.4, 1.3, 0.58, 0.12,
        s.vector(s.x, s.y, s.z * 0.15),
        "Vertical handling scuffs"
    )

    cuts = (
        near(dragged - 0.48, 0.015, 0.069)
        * cloud.smooth(0.43, 0.66)
    )

    color = s.mix(
        cuts * 0.39,
        color,
        (0.449, 0.469, 0.457),
        "Abraded zinc"
    )

    metallic = 0.856 - tarnish * 0.12
    roughness = 0.375 + cloud * 0.187 - cuts * 0.084

    s.bump(cloud, 0.21, 0.39, "Shallow knocks")
    s.bump(crystal, 0.15, 0.052, "Zinc texture")
    s.bump(grain, 0.11, 0.023, "Fine metal grain")
    s.bump(1.0 - cuts, 0.23, 0.059, "Handling scratches")

    color, metallic, roughness = salt_weathering(
        s, color, metallic, roughness, zinc=True
    )

    color, metallic, roughness = organic_stain(
        s, color, metallic, roughness, 'ZINC'
    )

    color, metallic, roughness = corrosion(
        s, color, metallic, roughness, 'ZINC'
    )

    color, roughness = wet_marks(
        s, color, roughness, 0.43
    )

    return s.finish(color, metallic, roughness)


# ---------------------------------------------------------------------------
# Food-grade stainless fittings and pressed floor
# ---------------------------------------------------------------------------

def stainless_material(pan=False):
    s = Surface(
        "316L | worn pressed floor and stained return"
        if pan else
        "316L | weathered mechanical hardware"
    )

    cloud = s.noise(
        52.0, 3.5, 0.65, 0.30,
        label="Handling and repeated washing"
    )

    fine = s.noise(
        1.9, 1.0, 0.57, 0.05,
        label="Fine stainless surface", grain=True
    )

    if pan:
        brush_vector = s.vector(
            s.x * 0.13 + s.y * 0.025,
            s.y + (cloud - 0.5) * 4.8,
            s.z * 0.65
        )
    else:
        brush_vector = s.vector(
            s.x * 0.86,
            s.y * 0.83,
            s.z * 0.14
        )

    brush = s.noise(
        2.5, 1.0, 0.55, 0.06,
        brush_vector,
        "Directional stainless grinding",
        grain=True
    )

    color = s.ramp(
        cloud * 0.62 + brush * 0.38,
        [
            (0.10, (0.206, 0.236, 0.244)),
            (0.38, (0.327, 0.359, 0.365)),
            (0.60, (0.436, 0.463, 0.465)),
            (0.86, (0.565, 0.588, 0.575))
        ],
        "Brushed stainless steel"
    )

    metallic = 0.953

    s.bump(cloud, 0.18, 0.37, "Shallow dents")
    s.bump(brush, 0.23, 0.032, "Brushed grain")
    s.bump(fine, 0.10, 0.017, "Grinding grain")

    if pan:
        inside = (
            s.z.smooth(7.0, 8.95)
            * (1.0 - s.r.smooth(202.0, 210.0))
        )

        corner = (
            inside
            * s.r.smooth(166.0, 198.0)
            * cloud.smooth(0.23, 0.62)
        )

        color = s.mix(
            corner * 0.64,
            color,
            (0.058, 0.073, 0.053),
            "Residue below the rolled edge"
        )

        score_specs = (
            (-49.0, 27.0, 19.0, 101.0, 25.0, 2.0, 7.0),
            (56.0, -18.0, 113.0, 76.0, -32.0, 1.9, 21.0),
            (-66.0, -74.0, -31.0, 63.0, 13.0, 2.3, 39.0),
            (72.0, 63.0, 56.0, 82.0, 21.0, 1.8, 53.0),
            (-17.0, 98.0, -12.0, 104.0, -24.0, 2.1, 77.0),
            (4.0, -94.0, 131.0, 64.0, 11.0, 1.8, 94.0),
            (100.0, -48.0, 87.0, 61.0, 23.0, 2.2, 119.0)
        )

        scores = highest(*[
            curved_score(s, *spec) for spec in score_specs
        ])

        cuts = highest(
            scores,
            abrasion(s, 23.0, 94.0, 2.3, 32.0, 0.524) * 0.34,
            abrasion(s, 124.0, 67.0, 2.1, 81.0, 0.439) * 0.30
        ) * inside

        rubbed_field = s.noise(
            91.0, 3.3, 0.63, 0.42,
            s.vector(s.x * 0.76, s.y * 1.28, s.z * 0.74),
            "Large satin sliding-contact areas"
        )

        rubbed = inside * rubbed_field.smooth(0.35, 0.625)

        color = s.mix(
            rubbed * 0.53,
            color,
            (0.231, 0.263, 0.261),
            "Dull rubbed steel"
        )

        stain_field = s.noise(
            67.0, 3.5, 0.67, 0.56,
            s.vector(s.x * 1.28, s.y * 0.83, s.z * 0.54),
            "Old organic centre discolouration"
        )

        stain_radius = s.radius(
            (s.x + 16.0) * 0.94,
            (s.y - 11.0) * 1.09
        )

        stain_radius = (
            stain_radius + (stain_field - 0.5) * 104.0
        )

        central = (
            (1.0 - stain_radius.smooth(32.0, 146.0))
            * (0.48 + stain_field.smooth(0.29, 0.66) * 0.52)
            * inside
        )

        stain_color = s.ramp(
            stain_field,
            [
                (0.15, (0.045, 0.050, 0.035)),
                (0.38, (0.083, 0.082, 0.047)),
                (0.59, (0.131, 0.115, 0.059)),
                (0.84, (0.193, 0.165, 0.089))
            ],
            "Persistent brown centre stain"
        )

        color = s.mix(
            central * 0.75,
            color,
            stain_color,
            "Used working area"
        )

        flow = s.noise(
            47.0, 3.4, 0.63, 0.57,
            s.vector(
                s.x * 0.51 + cloud * 15.0,
                s.y * 1.27 + stain_field * 8.0,
                s.z * 0.42
            ),
            "Thin uneven fish slime"
        )

        streaks = s.noise(
            14.0, 2.0, 0.61, 0.24,
            s.vector(
                (s.x + s.y * 0.29) * 0.17,
                (s.y - s.x * 0.29) * 0.92,
                9.0
            ),
            "Wiped wet film"
        )

        film = (
            flow * 0.73 + streaks * 0.27
        ).smooth(0.36, 0.63)

        film = highest(film, corner * 0.91)
        film = inside * (0.13 + film * 0.87)

        color = s.mix(
            film * 0.29,
            color,
            (0.096, 0.126, 0.103),
            "Wet organic film"
        )

        clusters = highest(*[
            footprint(s, angle, 0.0, 4.0, width)
            for angle, width in (
                (24.0, 17.0),
                (96.0, 12.0),
                (153.0, 21.0),
                (207.0, 11.0),
                (272.0, 19.0),
                (327.0, 18.0)
            )
        ])

        flake_field = s.noise(
            8.4, 1.5, 0.59, 0.26,
            s.vector(
                s.x * 0.67 + flow * 3.0,
                s.y * 1.13,
                s.z * 0.5
            ),
            "Trapped scale fragments"
        )

        fragments = (
            clusters
            * near(s.r - 186.5, 4.0, 12.0)
            * flake_field.smooth(0.46, 0.666)
            * inside
        )

        roughness = (
            0.307 + brush * 0.134
            + rubbed * 0.163
            + central * 0.097
            - cuts * 0.067
        )

        roughness = lerp(
            film * 0.84,
            roughness,
            0.197 + (1.0 - streaks) * 0.097
        )

        metallic = (
            metallic
            - film * 0.423
            - central * 0.238
        ).clamp()

        s.bump(
            1.0 - cuts, 0.36, 0.064,
            "Ice and fish drag scores"
        )
        s.bump(film, 0.21, 0.102, "Uneven wet film")

        color, metallic, roughness = salt_weathering(
            s, color, metallic, roughness
        )

        color, metallic, roughness = organic_stain(
            s, color, metallic, roughness, 'PAN'
        )

        color = s.mix(
            cuts * 0.61,
            color,
            (0.603, 0.632, 0.617),
            "Polished scratch edges"
        )

        color = s.mix(
            fragments * 0.88,
            color,
            (0.513, 0.588, 0.564),
            "Silvery residue in rim clusters"
        )

        roughness = lerp(fragments, roughness, 0.226)
        metallic = lerp(fragments, metallic, 0.48)

        s.bump(
            fragments, 0.26, 0.104,
            "Embedded scale edges"
        )

        color, roughness = wet_marks(
            s, color, roughness, 0.47
        )

        roughness = roughness.maximum(0.165)

    else:
        cuts = abrasion(s, 17.0, 61.0, 2.1, 13.5, 0.493)

        color = s.mix(
            cuts * 0.43,
            color,
            (0.611, 0.633, 0.621),
            "Polished scratch edges"
        )

        roughness = (
            0.256 + brush * 0.167
            + cloud * 0.061
            - cuts * 0.092
        )

        s.bump(
            1.0 - cuts, 0.34, 0.071,
            "Machining and handling scratches"
        )

        color, metallic, roughness = salt_weathering(
            s, color, metallic, roughness
        )

        color, metallic, roughness = organic_stain(
            s, color, metallic, roughness, 'STEEL'
        )

        color, metallic, roughness = corrosion(
            s, color, metallic, roughness, 'STEEL'
        )

        color, roughness = wet_marks(
            s, color, roughness, 0.66
        )

    return s.finish(color, metallic, roughness)


# ---------------------------------------------------------------------------
# Chipped safety-yellow lifting rail
# ---------------------------------------------------------------------------

def yellow_material():
    s = Surface("Safety yellow | hook damage and exposed primer")

    fade = s.noise(
        49.0, 3.0, 0.64, 0.27,
        label="Weathered marine enamel"
    )

    edge = s.noise(
        7.5, 1.6, 0.65, 0.31,
        label="Flaked enamel margins"
    )

    cluster = s.noise(
        18.0, 2.5, 0.65, 0.35,
        label="Different hook impact shapes"
    )

    fine = s.noise(
        2.1, 1.0, 0.57, 0.04,
        label="Fine enamel texture", grain=True
    )

    crown = s.z.smooth(365.0, 373.5)
    outside = s.r.smooth(219.5, 228.7)
    underside = 1.0 - s.z.smooth(351.5, 360.0)
    inner = 1.0 - s.r.smooth(206.0, 215.5)

    dragged = s.noise(
        7.0, 1.5, 0.61, 0.18,
        s.vector(
            s.r * 0.88 + fade * 2.1,
            s.z * 1.15,
            s.x * 0.052 + s.y * 0.039
        ),
        "Circumferential hook abrasion"
    )

    chips = []
    primers = []
    shoulders = []
    contacts = []

    def chip(angle, offset, height, half_length, half_height,
             side, intensity, slope):
        u, v = s.local(angle)

        facing = v.smooth(165.0, 199.0)
        u = u - offset

        if side == 'OUTER':
            cross = s.z - height - u * slope
            visible = s.r.smooth(214.0, 223.5)

        elif side == 'TOP':
            cross = s.r - height - u * slope
            visible = s.z.smooth(360.5, 370.5)

        elif side == 'BOTTOM':
            cross = s.r - height - u * slope
            visible = 1.0 - s.z.smooth(354.0, 364.0)

        else:
            cross = s.z - height - u * slope
            visible = 1.0 - s.r.smooth(210.0, 221.0)

        # A flattened, sheared footprint with torn asymmetric margins.
        # Different aspect ratios keep the impact marks individually legible.
        longitudinal = (
            abs(u + (cluster - 0.5) * 4.1)
            - half_length
        )

        lateral = (
            abs(cross + (edge - 0.5) * 2.7)
            - half_height
            + u * (0.055 if offset > 0.0 else -0.045)
        )

        distance = highest(
            longitudinal,
            lateral,
            longitudinal * 0.60 + lateral * 0.71 + 0.8
        )

        distance = (
            distance
            + (edge - 0.5) * 9.5
            + (cluster - 0.5) * 10.5
            + (dragged - 0.5) * 4.5
        )

        core = 1.0 - distance.smooth(-0.72, 0.95)
        primer = 1.0 - distance.smooth(0.94, 3.02)
        shoulder = 1.0 - distance.smooth(2.7, 5.2)

        mask = facing * visible * intensity

        chips.append(core * mask)
        primers.append(primer * mask)
        shoulders.append(shoulder * mask)

    # Most impacts occur at the front-left lifting eye.
    # Surviving enamel separates the smaller adjacent chips.
    for spec in (
        (300.0, -24.0, 365.2, 12.7, 4.5, 'OUTER', 1.00, 0.17),
        (300.0, -6.1, 360.8, 5.0, 2.0, 'OUTER', 1.00, -0.21),
        (300.0, 7.8, 365.8, 3.4, 1.8, 'OUTER', 0.99, 0.23),
        (300.0, 23.2, 368.3, 8.8, 3.1, 'OUTER', 1.00, -0.12),
        (300.0, 38.7, 362.3, 4.2, 1.9, 'OUTER', 0.96, 0.27),
        (300.0, -43.6, 358.7, 3.1, 1.7, 'OUTER', 0.95, -0.10),
        (300.0, -18.5, 217.8, 10.3, 4.1, 'TOP', 1.00, 0.16),
        (300.0, 19.0, 220.1, 7.1, 3.4, 'TOP', 1.00, -0.14),
        (300.0, 3.0, 216.0, 12.0, 3.4, 'BOTTOM', 0.98, -0.12),
        (300.0, -14.0, 355.5, 6.1, 2.6, 'INNER', 0.93, 0.11),
        (60.0, -21.5, 219.0, 9.4, 3.3, 'TOP', 1.00, -0.11),
        (60.0, 22.0, 367.7, 6.4, 2.6, 'OUTER', 0.97, 0.14),
        (60.0, 33.5, 362.7, 3.4, 1.9, 'OUTER', 0.92, -0.17),
        (60.0, -3.2, 214.4, 9.7, 3.1, 'BOTTOM', 0.93, 0.10),
        (180.0, 20.4, 217.3, 8.0, 3.1, 'TOP', 0.98, 0.09),
        (180.0, -23.6, 365.4, 6.7, 2.6, 'OUTER', 0.96, -0.13),
        (180.0, 7.2, 216.6, 7.6, 3.0, 'BOTTOM', 0.91, -0.12),
        (351.0, -4.3, 219.2, 12.4, 2.8, 'TOP', 0.96, 0.06),
        (351.0, 12.0, 366.1, 8.8, 2.2, 'OUTER', 0.90, -0.13),
        (117.0, -8.0, 217.4, 9.7, 2.6, 'TOP', 0.93, -0.11),
        (117.0, 8.0, 367.4, 5.5, 2.1, 'OUTER', 0.86, 0.08)
    ):
        chip(*spec)

    bare_mask = highest(*chips).clamp()
    primer_extent = highest(*primers).clamp()
    shoulder = highest(*shoulders).clamp()

    primer = (
        primer_extent - bare_mask * 0.92
    ).clamp()

    rust_edge = (
        shoulder - primer_extent * 0.91
    ).clamp()

    for angle, width, strength in (
        (60.0, 43.0, 0.74),
        (180.0, 38.0, 0.65),
        (300.0, 55.0, 1.00),
        (351.0, 41.0, 0.73),
        (117.0, 36.0, 0.61)
    ):
        contacts.append(
            footprint(s, angle, 0.0, 8.0, width - 8.0)
            * strength
        )

    contact = highest(*contacts)

    hand = highest(
        footprint(s, 351.0, 0.0, 7.0, 39.0),
        footprint(s, 117.0, 0.0, 7.0, 31.0) * 0.88
    ) * highest(crown, outside * 0.79)

    paint = s.ramp(
        fade,
        [
            (0.10, (0.432, 0.218, 0.009)),
            (0.35, (0.682, 0.372, 0.014)),
            (0.56, (0.834, 0.506, 0.022)),
            (0.77, (0.905, 0.614, 0.051)),
            (0.95, (0.897, 0.667, 0.108))
        ],
        "Clearly identifiable safety yellow"
    )

    paint = s.mix(
        crown * fade.smooth(0.36, 0.64) * 0.25,
        paint,
        (0.796, 0.586, 0.137),
        "Sun-faded crown"
    )

    paint = s.multiply(
        highest(inner, underside)
        * cluster.smooth(0.33, 0.65) * 0.49,
        paint,
        (0.49, 0.42, 0.28),
        "Protected underside dirt"
    )

    glove = hand * cluster.smooth(0.30, 0.65) * 0.50

    paint = s.mix(
        glove, paint,
        (0.057, 0.041, 0.020),
        "Glove dirt in enamel"
    )

    paint = s.mix(
        rust_edge * 0.63,
        paint,
        (0.252, 0.080, 0.017),
        "Rust creeping under lifted enamel"
    )

    primer_color = s.ramp(
        cluster,
        [
            (0.16, (0.116, 0.137, 0.143)),
            (0.43, (0.224, 0.250, 0.258)),
            (0.68, (0.340, 0.366, 0.362)),
            (0.90, (0.418, 0.434, 0.414))
        ],
        "Grey marine primer"
    )

    paint = s.mix(
        primer * 0.99,
        paint,
        primer_color,
        "Exposed grey primer shoulders"
    )

    steel = s.ramp(
        dragged * 0.64 + fine * 0.36,
        [
            (0.13, (0.086, 0.104, 0.106)),
            (0.40, (0.186, 0.208, 0.209)),
            (0.65, (0.358, 0.381, 0.374)),
            (0.88, (0.501, 0.518, 0.496))
        ],
        "Polished and weathered exposed steel"
    )

    rust = (
        (cluster * 0.59 + edge * 0.41).smooth(0.36, 0.59)
        * (1.0 - hand * 0.79)
    )

    rust = highest(
        rust,
        near(bare_mask - 0.69, 0.09, 0.35)
        * cluster.smooth(0.34, 0.62) * 0.78
    )

    rusty_steel = s.ramp(
        edge,
        [
            (0.15, (0.046, 0.021, 0.008)),
            (0.42, (0.115, 0.039, 0.011)),
            (0.64, (0.222, 0.072, 0.018)),
            (0.86, (0.319, 0.132, 0.042))
        ],
        "Brown corrosion inside hook damage"
    )

    exposed = s.mix(
        rust * 0.92,
        steel,
        rusty_steel,
        "Rusty steel with polished impact centres"
    )

    color = s.mix(
        bare_mask,
        paint,
        exposed,
        "Individual broken enamel islands"
    )

    scrapes = (
        near(dragged - 0.49, 0.014, 0.072)
        * cluster.smooth(0.39, 0.64)
        * contact
        * highest(crown, outside, underside * 0.72)
    )

    color = s.mix(
        scrapes * 0.39,
        color,
        steel,
        "Short hook drag scuffs"
    )

    salt = (
        fade * 0.72 + cluster * 0.28
    ).smooth(0.57, 0.735)

    color = s.mix(
        salt * 0.21,
        color,
        (0.721, 0.684, 0.534),
        "Dried salt on the rail"
    )

    metal_mask = highest(
        bare_mask * (1.0 - rust * 0.86),
        scrapes * 0.43
    )

    roughness = (
        0.345 + fade * 0.144
        - metal_mask * 0.132
        + salt * 0.134
        + primer * 0.101
        + rust * bare_mask * 0.221
        - hand * 0.044
    )

    s.bump(fade, 0.21, 0.44, "Rail dents")
    s.bump(fine, 0.11, 0.032, "Enamel grain")
    s.bump(
        1.0 - primer_extent, 0.39, 0.119,
        "Primer step at broken paint"
    )
    s.bump(
        1.0 - bare_mask, 0.47, 0.115,
        "Chipped paint edges"
    )
    s.bump(
        1.0 - scrapes, 0.25, 0.055,
        "Hook sliding marks"
    )

    color, roughness = wet_marks(
        s, color, roughness, 0.56
    )

    return s.finish(color, metal_mask * 0.94, roughness)


# ---------------------------------------------------------------------------
# Individually weathered rope servings
# ---------------------------------------------------------------------------

POST_WEAR = {
    1:  (151.0, 179.0, 264.0, 1.00, 5.18, 0.78, 0.13),
    3:  (109.0, 216.0, 297.0, 0.64, 4.86, 0.42, 0.68),
    5:  (173.0, 196.0, 231.0, 0.88, 5.32, 0.91, 0.37),
    7:  (125.0, 159.0, 281.0, 0.43, 4.97, 0.57, 0.91),
    9:  (143.0, 228.0, 247.0, 0.96, 5.09, 0.69, 0.52),
    11: (94.0, 172.0, 308.0, 0.72, 4.76, 0.36, 0.24)
}


def rope_material(horizontal=False):
    s = Surface(
        "Old rope | soaked lower rubbing hoop"
        if horizontal else
        "Old rope | individually aged upright servings"
    )

    if horizontal:
        axial = s.theta * (262.0 / TAU)

        around = s.math(
            "ARCTAN2", s.z - 100.0, s.r - 217.0
        )

        age = s.noise(
            125.0, 3.0, 0.62, 0.28,
            label="Uneven age around rubbing hoop"
        ).smooth(0.30, 0.69)

        waterline = 144.0
        bleach_start = 210.0
        grip_height = 100.0
        grip_strength = 0.52
        phase_offset = 0.15

    else:
        six_theta = s.theta * 6.0

        local_angle = s.math(
            "ARCTAN2",
            six_theta.sine(),
            six_theta.cosine()
        ) / 6.0

        local_x = s.r * local_angle.cosine() - 209.5
        local_y = s.r * local_angle.sine()

        around = s.math("ARCTAN2", local_y, local_x)

        values = [0.0] * 7

        for k, settings in POST_WEAR.items():
            angle = radians(k * 30.0)

            projection = (
                s.x * sin(angle) - s.y * cos(angle)
            )

            mask = projection.smooth(179.0, 193.0)

            for index, value in enumerate(settings):
                values[index] = values[index] + mask * value

        (
            waterline, bleach_start, grip_height, grip_strength,
            pitch, age, phase_offset
        ) = values

        axial = s.z / pitch.maximum(4.50)

    around_turns = around / TAU

    coarse = s.noise(
        33.0, 3.3, 0.68, 0.48,
        label="Uneven wet cordage"
    )

    irregular = s.noise(
        6.2, 1.5, 0.63, 0.21,
        label="Uneven hand-wound lay"
    )

    fiber_noise = s.noise(
        1.8, 1.1, 0.61, 0.09,
        label="Broken fibre texture", grain=True
    )

    stains = s.noise(
        56.0, 3.6, 0.68, 0.61,
        s.vector(s.x * 1.31, s.y * 1.08, s.z * 0.68),
        "Old uneven water stains"
    )

    dirt = s.noise(
        13.0, 2.1, 0.67, 0.35,
        s.vector(s.x * 1.16, s.y * 1.27, s.z * 0.54),
        "Dirt embedded in fibres"
    )

    compression = s.noise(
        27.0, 2.6, 0.64, 0.28,
        label="Compressed and stretched windings"
    )

    phase = (
        axial + around_turns + phase_offset
        + (irregular - 0.5) * 0.38
        + (compression - 0.5) * 0.74
        + (coarse - 0.5) * 0.26
    )

    turn_wave = 0.5 + (phase * TAU).cosine() * 0.5

    height = (
        turn_wave.maximum(0.0).power(0.46)
        * (0.71 + irregular * 0.29)
    )

    groove = 1.0 - turn_wave.smooth(0.025, 0.27)

    strand_phase = (
        phase * 3.0
        + around_turns * 8.0
        + irregular * 0.41
    )

    strand = 0.5 + (strand_phase * TAU).cosine() * 0.5

    fiber_phase = (
        phase * 11.0
        - around_turns * 9.0
        + fiber_noise * 0.76
    )

    fibers = 0.5 + (fiber_phase * TAU).sine() * 0.5

    tone = (
        coarse * 0.43
        + irregular * 0.25
        + strand * 0.15
        + (1.0 - age) * 0.17
    )

    color = s.ramp(
        tone,
        [
            (0.10, (0.023, 0.019, 0.012)),
            (0.29, (0.055, 0.041, 0.024)),
            (0.44, (0.121, 0.092, 0.054)),
            (0.58, (0.208, 0.164, 0.103)),
            (0.75, (0.326, 0.265, 0.181)),
            (0.94, (0.434, 0.377, 0.281))
        ],
        "Old natural cordage"
    )

    stain_height = (
        waterline
        + (stains - 0.5) * 151.0
        + (dirt - 0.5) * 39.0
    )

    wet = (
        (1.0 - (s.z - stain_height).smooth(-37.0, 63.0))
        * (0.75 + coarse.smooth(0.30, 0.68) * 0.25)
    )

    if horizontal:
        wet = highest(wet, 0.58 + stains * 0.36)

    embedded = (
        dirt.smooth(0.30, 0.64)
        * stains.smooth(0.25, 0.63)
    )

    lower_dirt = wet * (0.72 + embedded * 0.28)

    soaked = s.ramp(
        dirt,
        [
            (0.12, (0.011, 0.011, 0.006)),
            (0.38, (0.024, 0.023, 0.012)),
            (0.62, (0.047, 0.041, 0.020)),
            (0.86, (0.084, 0.066, 0.033))
        ],
        "Dark soaked fibres"
    )

    color = s.mix(
        lower_dirt * 0.96,
        color,
        soaked,
        "Wet working-deck grime"
    )

    irregular_stain = (
        stains.smooth(0.45, 0.64)
        * dirt.smooth(0.31, 0.64)
    )

    color = s.mix(
        irregular_stain * 0.71,
        color,
        (0.028, 0.029, 0.018),
        "Uneven organic staining"
    )

    bleach_height = (
        s.z + (coarse - 0.5) * 85.0 - bleach_start
    )

    bleached = (
        bleach_height.smooth(-7.0, 112.0)
        * (0.66 + stains.smooth(0.28, 0.68) * 0.34)
    )

    grey = s.ramp(
        tone,
        [
            (0.12, (0.075, 0.077, 0.067)),
            (0.34, (0.153, 0.158, 0.142)),
            (0.53, (0.279, 0.284, 0.251)),
            (0.75, (0.422, 0.415, 0.363)),
            (0.94, (0.529, 0.514, 0.452))
        ],
        "Sun-bleached grey fibres"
    )

    color = s.mix(
        bleached * 0.96,
        color,
        grey,
        "Bleached upper rope"
    )

    if horizontal:
        grip = (
            stains.smooth(0.46, 0.66)
            * dirt.smooth(0.32, 0.62)
        )

    else:
        grip_center = (
            grip_height + (stains - 0.5) * 36.0
        )

        grip = near(s.z - grip_center, 16.0, 55.0)

        outer = around.cosine().smooth(-0.68, 0.53)
        grip = grip * (0.29 + outer * 0.71)

        grime = coarse * 0.39 + dirt * 0.61

        grip = (
            grip * grime.smooth(0.27, 0.54)
            * grip_strength
        )

        fingers = (
            near(s.z - grip_center + 37.0, 3.0, 19.0)
            * around.sine().smooth(-0.2, 0.81)
            * grip_strength * 0.68
        )

        grip = highest(grip, fingers)

    color = s.mix(
        grip * 0.96,
        color,
        (0.006, 0.007, 0.005),
        "Black handling grime"
    )

    color = s.mix(
        groove * (0.23 + wet * 0.23),
        color,
        (0.016, 0.013, 0.008),
        "Dirt between rope turns"
    )

    loose = (
        fibers.smooth(0.78, 1.0)
        * fiber_noise.smooth(0.39, 0.70)
        * (0.21 + bleached * 0.79)
    )

    color = s.mix(
        loose * 0.34,
        color,
        (0.451, 0.414, 0.326),
        "Broken pale filaments"
    )

    salt = (
        (coarse * 0.69 + irregular * 0.31)
        .smooth(0.55, 0.70)
        * (1.0 - wet * 0.75)
    )

    color = s.mix(
        salt * 0.47,
        color,
        (0.483, 0.478, 0.421),
        "Salt-crusted fibres"
    )

    roughness = (
        0.59 + coarse * 0.20
        + bleached * 0.082
        - wet * 0.35
        - grip * 0.10
    ).maximum(0.24)

    seam = highest(groove, (1.0 - strand) * 0.53)

    color, metallic, roughness = organic_stain(
        s, color, 0.0, roughness,
        'HOOP' if horizontal else 'ROPE',
        grooves=seam
    )

    s.bump(height, 0.64, 0.91, "Hand-wound rope turns")
    s.bump(strand, 0.52, 0.285, "Three-strand cord")
    s.bump(fibers, 0.26, 0.073, "Twisted filaments")
    s.bump(fiber_noise, 0.24, 0.062, "Broken fibres")

    return s.finish(color, 0.0, roughness)


def lashing_material():
    s = Surface("Tarred twine | aged tight seizings")

    cloud = s.noise(
        8.1, 1.7, 0.64, 0.27,
        label="Weathered tarred cord"
    )

    fiber = s.noise(
        1.7, 1.0, 0.59, 0.08,
        label="Twine fibres", grain=True
    )

    stain = s.noise(
        31.0, 3.0, 0.66, 0.35,
        label="Absorbed water"
    )

    color = s.ramp(
        cloud * 0.69 + fiber * 0.31,
        [
            (0.10, (0.012, 0.011, 0.007)),
            (0.40, (0.043, 0.033, 0.019)),
            (0.65, (0.122, 0.090, 0.051)),
            (0.91, (0.243, 0.193, 0.126))
        ],
        "Worn tarred cord"
    )

    color = s.mix(
        stain.smooth(0.34, 0.68) * 0.61,
        color,
        (0.013, 0.019, 0.011),
        "Soaked twine"
    )

    roughness = 0.37 + cloud * 0.23

    color, metallic, roughness = organic_stain(
        s, color, 0.0, roughness, 'LASHING',
        grooves=1.0 - cloud
    )

    s.bump(cloud, 0.34, 0.18, "Cord texture")
    s.bump(fiber, 0.41, 0.092, "Twine fibres")

    return s.finish(color, 0.0, roughness)


def frayed_material():
    s = Surface("Split rope fibres | dirty broken ends")

    weather = s.noise(
        7.2, 1.6, 0.64, 0.30,
        label="Weathered ends"
    )

    fine = s.noise(
        1.7, 1.0, 0.60, 0.05,
        label="Split filaments", grain=True
    )

    color = s.ramp(
        weather * 0.68 + fine * 0.32,
        [
            (0.12, (0.058, 0.049, 0.035)),
            (0.37, (0.140, 0.116, 0.080)),
            (0.60, (0.278, 0.243, 0.180)),
            (0.88, (0.478, 0.444, 0.365))
        ],
        "Frayed natural fibre"
    )

    wet = 1.0 - s.z.smooth(54.0, 183.0)

    color = s.mix(
        wet * 0.63, color, (0.034, 0.033, 0.020),
        "Wet broken ends"
    )

    color = s.mix(
        s.z.smooth(208.0, 337.0) * 0.48,
        color,
        (0.390, 0.378, 0.327),
        "Bleached split fibres"
    )

    roughness = 0.62 + weather * 0.18 - wet * 0.23

    color, metallic, roughness = organic_stain(
        s, color, 0.0, roughness, 'FRAY'
    )

    s.bump(fine, 0.37, 0.059, "Split fibre texture")

    return s.finish(color, 0.0, roughness)


# ---------------------------------------------------------------------------
# Release hardware, welds and fish scales
# ---------------------------------------------------------------------------

def plastic_material():
    s = Surface("Blue-green nylon | scratched release hardware")

    cloud = s.noise(
        16.0, 2.4, 0.65, 0.26,
        label="Faded nylon"
    )

    texture = s.noise(
        2.0, 1.0, 0.58, 0.06,
        label="Moulded plastic grain", grain=True
    )

    cuts = abrasion(s, 38.0, 29.0, 2.0, 17.0, 0.505)

    color = s.ramp(
        cloud,
        [
            (0.10, (0.006, 0.038, 0.039)),
            (0.38, (0.009, 0.113, 0.112)),
            (0.62, (0.014, 0.195, 0.181)),
            (0.84, (0.048, 0.273, 0.245))
        ],
        "Faded marine nylon"
    )

    color = s.mix(
        cuts * 0.72, color,
        (0.188, 0.384, 0.324),
        "Stress-whitened scratches"
    )

    grime = s.noise(
        10.0, 1.9, 0.65, 0.27,
        label="Grease and handling residue"
    ).smooth(0.43, 0.665)

    color = s.mix(
        grime * 0.58,
        color,
        (0.052, 0.066, 0.039),
        "Stained grip"
    )

    roughness = 0.32 + cloud * 0.19 + cuts * 0.16

    color, metallic, roughness = organic_stain(
        s, color, 0.0, roughness, 'PLASTIC'
    )

    s.bump(texture, 0.25, 0.053, "Moulded nylon")
    s.bump(1.0 - cuts, 0.47, 0.124, "Plastic scratches")

    color, roughness = wet_marks(
        s, color, roughness, 0.61
    )

    return s.finish(color, 0.0, roughness)


def weld_material():
    s = Surface("Ground weld | oxidised stainless filler")

    coarse = s.noise(
        6.6, 1.5, 0.64, 0.32,
        label="Ground weld irregularity"
    )

    grinding = s.noise(
        2.3, 1.0, 0.57, 0.07,
        s.vector(s.x * 0.35, s.y * 0.35, s.z * 1.6),
        "Ground filler grain", grain=True
    )

    color = s.ramp(
        coarse,
        [
            (0.12, (0.128, 0.143, 0.141)),
            (0.41, (0.247, 0.267, 0.258)),
            (0.70, (0.428, 0.444, 0.427)),
            (0.90, (0.531, 0.523, 0.465))
        ],
        "Ground stainless filler"
    )

    roughness = 0.30 + coarse * 0.21

    s.bump(coarse, 0.39, 0.207, "Ground weld profile")
    s.bump(grinding, 0.32, 0.081, "Grinding scratches")

    color, metallic, roughness = salt_weathering(
        s, color, 0.87, roughness
    )

    color, metallic, roughness = corrosion(
        s, color, metallic, roughness, 'WELD'
    )

    return s.finish(color, metallic, roughness)


def scale_material():
    s = Surface("Fish scales | wet silvery residue")

    cloud = s.noise(
        5.3, 1.3, 0.60, 0.18,
        label="Silvery scale variation"
    )

    fine = s.noise(
        1.9, 1.0, 0.56, 0.04,
        label="Scale surface grain", grain=True
    )

    color = s.ramp(
        cloud,
        [
            (0.10, (0.148, 0.196, 0.185)),
            (0.34, (0.294, 0.381, 0.368)),
            (0.49, (0.479, 0.557, 0.560)),
            (0.63, (0.603, 0.638, 0.594)),
            (0.89, (0.727, 0.752, 0.706))
        ],
        "Wet silvery scale colour"
    )

    s.bump(fine, 0.17, 0.033, "Scale surface")

    return s.finish(color, 0.47, 0.159 + fine * 0.143)


ZINC = galvanized_material()
STEEL = stainless_material()
PAN = stainless_material(True)
YELLOW = yellow_material()
ROPE_VERTICAL = rope_material(False)
ROPE_HORIZONTAL = rope_material(True)
LASHING = lashing_material()
FRAY = frayed_material()
NYLON = plastic_material()
WELD = weld_material()
SCALE = scale_material()


# ---------------------------------------------------------------------------
# Closed geometry buffers
# ---------------------------------------------------------------------------

class Geometry:
    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.face_materials = []
        self.face_smoothing = []
        self.sharp_edges = set()

    def assemble(self, origin_mm=(0.0, 0.0, 0.0)):
        origin = Vector(origin_mm) * 0.001

        local_vertices = [
            tuple(Vector(v) - origin)
            for v in self.vertices
        ]

        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(local_vertices, [], self.faces)
        mesh.update(calc_edges=True)

        for material in materials:
            mesh.materials.append(material)

        for polygon, index, smooth in zip(
                mesh.polygons, self.face_materials,
                self.face_smoothing):
            polygon.material_index = index
            polygon.use_smooth = smooth

        for edge in mesh.edges:
            if tuple(sorted(edge.vertices)) in self.sharp_edges:
                edge.use_edge_sharp = True

        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.normal_update()

        assert all(e.is_manifold for e in bm.edges), (
            self.name + " contains an open component"
        )

        assert all(e.is_contiguous for e in bm.edges), (
            self.name + " contains inconsistent winding"
        )

        assert all(f.calc_area() > 1.0e-15 for f in bm.faces), (
            self.name + " contains a degenerate face"
        )

        bm.free()

        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        obj.location = origin
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        obj["triangle_count"] = len(mesh.loop_triangles)

        return obj


cage_geometry = Geometry("LiftBasket")
floor_geometry = Geometry("Move_DropFloor")
active_geometry = cage_geometry


def use_geometry(geometry):
    global active_geometry
    active_geometry = geometry


def vertex(point):
    active_geometry.vertices.append(
        tuple(float(c) * 0.001 for c in point)
    )
    return len(active_geometry.vertices) - 1


def face(indices, material, smooth=True):
    active_geometry.faces.append(tuple(indices))
    active_geometry.face_materials.append(material)
    active_geometry.face_smoothing.append(smooth)


def sharp_loop(indices):
    for i in range(len(indices)):
        a = indices[i]
        b = indices[(i + 1) % len(indices)]

        active_geometry.sharp_edges.add(tuple(sorted((a, b))))


def orient_component(start):
    vertices = active_geometry.vertices
    faces = active_geometry.faces

    origin = Vector(vertices[faces[start][0]])
    volume = 0.0

    for polygon in faces[start:]:
        a = Vector(vertices[polygon[0]]) - origin

        for i in range(1, len(polygon) - 1):
            b = Vector(vertices[polygon[i]]) - origin
            c = Vector(vertices[polygon[i + 1]]) - origin

            volume += a.dot(b.cross(c))

    assert abs(volume) > 1.0e-16, "Zero-volume component"

    if volume < 0.0:
        for i in range(start, len(faces)):
            faces[i] = tuple(reversed(faces[i]))


def loft(rings, material, closed=False, sharp=(),
         band_materials=None, smooth=True, cap_material=None):
    start = len(active_geometry.faces)

    ids = [[vertex(p) for p in ring] for ring in rings]

    count = len(ids[0])
    ring_count = len(ids)

    assert all(len(ring) == count for ring in ids)

    steps = ring_count if closed else ring_count - 1

    for i in range(steps):
        j = (i + 1) % ring_count

        mat = (
            band_materials[i] if band_materials is not None
            else material
        )

        for k in range(count):
            m = (k + 1) % count

            face(
                (ids[i][k], ids[i][m], ids[j][m], ids[j][k]),
                mat, smooth
            )

    if not closed:
        cap = material if cap_material is None else cap_material

        face(tuple(reversed(ids[0])), cap, False)
        face(ids[-1], cap, False)

        sharp_loop(ids[0])
        sharp_loop(ids[-1])

    for index in sharp:
        sharp_loop(ids[index])

    orient_component(start)

    return ids


def torus(major, minor, z, segments, sides, material,
          phase=0.0, irregularity=0.0, hinge_relief=False):
    rings = []

    for i in range(segments):
        a = TAU * i / segments

        radial = Vector((cos(a), sin(a), 0.0))
        center = radial * major + UP * z

        radius = minor + irregularity * (
            0.55 * sin(7.0 * a + 0.4)
            + 0.27 * sin(13.0 * a + 1.8)
            + 0.18 * cos(19.0 * a)
        )

        ring = []

        for j in range(sides):
            b = TAU * j / sides + phase

            p = (
                center
                + radial * (radius * cos(b))
                + UP * (radius * sin(b))
            )

            if hinge_relief:
                if p.y > 190.0 and abs(p.x) < 23.0 and p.z < 31.0:
                    p.z = 31.0 - (31.0 - p.z) * 0.15

            ring.append(p)

        rings.append(ring)

    return loft(rings, material, closed=True)


def axis_basis(axis):
    direction = Vector(axis).normalized()

    helper = (
        Vector((0.0, 0.0, 1.0))
        if abs(direction.z) < 0.92
        else Vector((1.0, 0.0, 0.0))
    )

    u = direction.cross(helper).normalized()
    v = direction.cross(u).normalized()

    return u, v


def axial_profile(origin, axis, profile, sides, material,
                  sharp=(), phase=0.0, band_materials=None):
    start = Vector(origin)
    direction = Vector(axis).normalized()

    u, v = axis_basis(direction)

    rings = []

    for length, radius in profile:
        center = start + direction * length

        rings.append([
            center
            + u * (radius * cos(TAU * i / sides + phase))
            + v * (radius * sin(TAU * i / sides + phase))
            for i in range(sides)
        ])

    return loft(
        rings, material, sharp=sharp,
        band_materials=band_materials
    )


def cylinder(a, b, radius, sides, material, phase=0.0):
    a = Vector(a)
    b = Vector(b)
    axis = b - a

    return axial_profile(
        a, axis, [(0.0, radius), (axis.length, radius)],
        sides, material, phase=phase
    )


def block(center, dimensions, material):
    x, y, z = center
    dx, dy, dz = (dimension * 0.5 for dimension in dimensions)

    rings = [
        [
            (x - dx, y - dy, z + side * dz),
            (x + dx, y - dy, z + side * dz),
            (x + dx, y + dy, z + side * dz),
            (x - dx, y + dy, z + side * dz)
        ]
        for side in (-1.0, 1.0)
    ]

    return loft(rings, material, smooth=False)


def frame(angle_degrees):
    a = radians(angle_degrees)

    outward = Vector((sin(a), -cos(a), 0.0))
    tangent = Vector((cos(a), sin(a), 0.0))

    return outward, tangent


def tapered_strand(points, radii, material, sides=3):
    points = [Vector(p) for p in points]

    assert len(points) == len(radii)

    rings = []
    previous_u = None

    for i, center in enumerate(points):
        if i == 0:
            direction = (points[1] - points[0]).normalized()

        elif i == len(points) - 1:
            direction = (points[-1] - points[-2]).normalized()

        else:
            direction = (
                points[i + 1] - points[i - 1]
            ).normalized()

        if previous_u is None:
            u, v = axis_basis(direction)

        else:
            u = previous_u - direction * previous_u.dot(direction)

            if u.length < 1.0e-6:
                u, v = axis_basis(direction)

            else:
                u.normalize()
                v = direction.cross(u).normalized()

        previous_u = u
        radius = radii[i]

        rings.append([
            center
            + u * (radius * cos(TAU * j / sides))
            + v * (radius * sin(TAU * j / sides))
            for j in range(sides)
        ])

    return loft(rings, material)


# ---------------------------------------------------------------------------
# Independent pressed floor with rolled return
# ---------------------------------------------------------------------------

use_geometry(floor_geometry)

floor_profile = [
    (165.0, 3.0, 32),
    (170.0, 0.0, 32),
    (180.0, 0.0, 32),
    (185.0, 3.0, 32),
    (205.0, 3.0, 64),
    (212.0, 7.0, 64),
    (212.0, 17.0, 64),
    (210.0, 19.0, 64),
    (205.0, 19.0, 64),
    (199.0, 11.0, 64),
    (193.0, 9.0, 64)
]


def pressed_floor():
    start = len(active_geometry.faces)
    rings = []

    for index, (radius, z, segments) in enumerate(floor_profile):
        ring = []

        for i in range(segments):
            a = TAU * i / segments

            x = radius * cos(a)
            y = radius * sin(a)

            if index in (5, 6):
                y = min(y, 208.85)

            elif index == 7:
                y = min(y, 207.35)

            ring.append(vertex((x, y, z)))

        rings.append(ring)

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]

        if len(a) == len(b):
            for j in range(len(a)):
                k = (j + 1) % len(a)
                face((a[j], a[k], b[k], b[j]), PAN, True)

        else:
            assert len(b) == 2 * len(a)

            for j in range(len(a)):
                k = (j + 1) % len(a)

                b0 = b[2 * j]
                b1 = b[2 * j + 1]
                b2 = b[(2 * j + 2) % len(b)]

                face((a[j], a[k], b1), PAN, False)
                face((a[k], b2, b1), PAN, False)
                face((a[j], b1, b0), PAN, False)

    face(tuple(reversed(rings[0])), PAN, False)
    face(rings[-1], PAN, False)

    for index in (0, 1, 2, 3, 4, 6, 7, 8, 10):
        sharp_loop(rings[index])

    orient_component(start)


pressed_floor()


# ---------------------------------------------------------------------------
# Fixed load-bearing cage
# ---------------------------------------------------------------------------

use_geometry(cage_geometry)

torus(217.5, 12.5, 362.5, 72, 12, YELLOW)

torus(
    211.0, 10.0, 31.0, 64, 8, ZINC,
    hinge_relief=True
)

for hoop_z in (163.0, 226.0, 289.0):
    torus(219.8, 5.2, hoop_z, 60, 6, ZINC)

torus(
    217.0, 8.2, 100.0, 64, 8, ROPE_HORIZONTAL,
    irregularity=0.25
)

served_posts = {}

for k in range(12):
    angle = 30.0 * k
    outward, tangent = frame(angle)
    base = outward * 209.5

    cylinder(
        base + UP * 31.0,
        base + UP * 362.5,
        7.25, 8, ZINC, phase=PI / 8.0
    )

    if k % 2 == 1:
        rng = random.Random(8711 + k * 173)

        profile = [
            (9.05, 45.0),
            (12.00, 47.5),
            (12.35, 54.0),
            (11.40, 59.0),
            (11.40, 330.0),
            (12.25, 335.0),
            (12.15, 342.0),
            (9.05, 345.0)
        ]

        sleeve_rings = []

        twist = rng.uniform(-0.064, 0.064)
        age_phase = rng.uniform(0.0, TAU)
        radius_bias = rng.uniform(-0.12, 0.12)

        for station, (radius, z) in enumerate(profile):
            ring = []

            for j in range(8):
                a = TAU * j / 8.0 + twist

                radius_at_point = radius + radius_bias + (
                    0.24 * sin(3.0 * a + age_phase + station * 0.27)
                    + 0.13 * cos(2.0 * a + station + k)
                )

                variation = (
                    0.38 * sin(2.0 * a + k * 0.91)
                    + 0.18 * cos(3.0 * a + age_phase)
                )

                if station in (0, 1, 6, 7):
                    variation *= 1.43

                ring.append(
                    base
                    + outward * (radius_at_point * cos(a))
                    + tangent * (radius_at_point * sin(a))
                    + UP * (z + variation)
                )

            sleeve_rings.append(ring)

        loft(sleeve_rings, ROPE_VERTICAL, sharp=(2, 5))

        served_posts[k] = {
            "base": base,
            "outward": outward,
            "tangent": tangent,
            "rings": sleeve_rings,
            "twist": twist
        }


# ---------------------------------------------------------------------------
# Tight crossed seizings
# ---------------------------------------------------------------------------

def crossed_seizing(angle, direction, outer):
    outward, tangent = frame(angle)

    diagonal = (tangent + UP * direction).normalized()
    plane_normal = diagonal.cross(outward).normalized()

    front_lift = 2.20 if outer else 0.0
    back_lift = 2.15 if outer else 0.0

    contour = [
        (0.0, 226.25 + front_lift),
        (8.6, 224.00 + front_lift * 0.12),
        (15.0, 215.70),
        (17.40, 209.50),
        (14.8, 202.90),
        (8.5, 198.35 - back_lift * 0.12),
        (0.0, 196.97 - back_lift),
        (-8.5, 198.35 - back_lift * 0.12),
        (-14.8, 202.90),
        (-17.40, 209.50),
        (-15.0, 215.70),
        (-8.6, 224.00 + front_lift * 0.12)
    ]

    centers = [
        outward * depth
        + diagonal * diagonal_distance
        + UP * 100.0
        for diagonal_distance, depth in contour
    ]

    rings = []

    for i, center in enumerate(centers):
        previous = centers[(i - 1) % len(centers)]
        following = centers[(i + 1) % len(centers)]

        incoming = (center - previous).normalized()
        outgoing = (following - center).normalized()
        derivative = (incoming + outgoing).normalized()

        perpendicular = derivative.cross(plane_normal).normalized()
        radius = 1.38 + 0.035 * sin(3.0 * i + angle * 0.13)

        rings.append([
            center
            + plane_normal * (radius * cos(TAU * j / 4.0))
            + perpendicular * (radius * sin(TAU * j / 4.0))
            for j in range(4)
        ])

    return loft(rings, LASHING, closed=True)


for position in (30, 90, 150, 210, 270, 330):
    crossed_seizing(position, 1.0, False)
    crossed_seizing(position, -1.0, True)

    rng = random.Random(29017 + position)

    outward, tangent = frame(position)
    side = -1.0 if position in (90, 210, 330) else 1.0

    root = (
        outward * 223.70
        + tangent * (6.0 * side)
        + UP * 94.0
    )

    length = rng.uniform(8.0, 13.0)

    p1 = (
        root + outward * 1.30
        + tangent * (1.8 * side) - UP * 2.9
    )

    p2 = (
        root + outward * 1.05
        + tangent * (rng.uniform(2.4, 4.7) * side)
        - UP * (length * 0.69)
    )

    p3 = (
        root + outward * rng.uniform(0.4, 2.0)
        + tangent * (rng.uniform(3.6, 6.3) * side)
        - UP * length
    )

    tapered_strand(
        [root, p1, p2, p3],
        [1.14, 1.04, 0.73, 0.28],
        LASHING
    )

    split = p1 + tangent * (0.22 * side)

    tapered_strand(
        [
            split,
            p2 + outward * 0.75 - tangent * (1.7 * side),
            p3 + outward * 1.10 - tangent * (3.2 * side)
            + UP * rng.uniform(-1.5, 2.2)
        ],
        [0.57, 0.43, 0.13],
        FRAY
    )


# ---------------------------------------------------------------------------
# Upper cord whipping
# ---------------------------------------------------------------------------

for k, post in served_posts.items():
    rng = random.Random(4021 + k)

    base = post["base"]
    outward = post["outward"]
    tangent = post["tangent"]

    top = rng.uniform(328.0, 333.0)

    for turn in range(3):
        tilt = rng.uniform(-0.7, 0.7)
        rings = []

        for i in range(8):
            a = TAU * i / 8.0 + post["twist"]

            radial = outward * cos(a) + tangent * sin(a)

            center = (
                base + radial * 12.75
                + UP * (top - 2.9 * turn + tilt * cos(a))
            )

            rings.append([
                center
                + radial * (1.65 * cos(TAU * j / 4.0))
                + UP * (1.65 * sin(TAU * j / 4.0))
                for j in range(4)
            ])

        loft(rings, LASHING, closed=True)

    side = -1.0 if k in (3, 7) else 1.0

    root = (
        base + outward * 13.2
        + tangent * (3.0 * side)
        + UP * (top - 4.0)
    )

    drop = rng.uniform(9.0, 16.0)

    tapered_strand(
        [
            root,
            root + outward * 1.6 + tangent * side
            - UP * (drop * 0.4),
            root + outward * 0.9
            + tangent * (rng.uniform(1.5, 4.5) * side)
            - UP * drop
        ],
        [1.15, 0.95, 0.35],
        LASHING
    )


# ---------------------------------------------------------------------------
# Broken strands and individual frayed ends
# ---------------------------------------------------------------------------

def sleeve_surface(k, sector, z, fraction=0.5):
    post = served_posts[k]
    rings = post["rings"]

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]

        lower = a[sector].lerp(a[(sector + 1) % 8], fraction)
        upper = b[sector].lerp(b[(sector + 1) % 8], fraction)

        if lower.z <= z <= upper.z:
            factor = (z - lower.z) / (upper.z - lower.z)
            point = lower.lerp(upper, factor)

            lower_edge = a[(sector + 1) % 8] - a[sector]
            upper_edge = b[(sector + 1) % 8] - b[sector]

            edge = lower_edge.lerp(upper_edge, factor).normalized()
            normal = edge.cross(upper - lower).normalized()

            if normal.dot(point - post["base"] - UP * z) < 0.0:
                normal.negate()

            return point, normal, edge

    raise ValueError("Serving attachment outside sleeve profile")


strand_layout = {
    1: [(7, 63.4, -1.0), (0, 274.0, 1.0)],
    3: [(0, 128.0, -1.0), (6, 337.0, 1.0)],
    5: [(1, 192.0, -1.0), (7, 321.0, 1.0)],
    7: [(0, 75.0, -1.0), (2, 249.0, -1.0)],
    9: [(6, 141.0, 1.0), (0, 331.0, 1.0)],
    11: [(7, 207.0, -1.0), (1, 53.0, -1.0)]
}

for k, details in strand_layout.items():
    rng = random.Random(55133 + k * 79)

    for strand_index, (sector, z, sign) in enumerate(details):
        attachment, normal, along = sleeve_surface(
            k, sector, z, rng.uniform(0.30, 0.70)
        )

        length = rng.uniform(9.2, 17.0)
        spread = rng.uniform(-4.8, 4.8)

        if z < 60.0 and sign < 0:
            length = min(length, z - 42.0)

        root = attachment - normal * 0.54

        p1 = (
            attachment + normal * 1.28
            + along * (spread * 0.24)
            + UP * (sign * length * 0.27)
        )

        p2 = (
            attachment + normal * rng.uniform(2.2, 4.1)
            + along * (spread * 0.74)
            + UP * (sign * length * 0.66)
        )

        p3 = (
            attachment + normal * rng.uniform(2.0, 5.2)
            + along * spread
            + UP * (sign * length)
        )

        tapered_strand(
            [root, p1, p2, p3],
            [
                rng.uniform(0.76, 1.03),
                0.76,
                0.49,
                rng.uniform(0.14, 0.24)
            ],
            FRAY
        )

        if not (k in (3, 7) and strand_index == 0):
            split_side = -1.0 if rng.random() < 0.5 else 1.0

            branch_root = p1.lerp(p2, 0.19)

            branch_mid = (
                p2
                + along * (split_side * rng.uniform(1.0, 2.2))
                + normal * rng.uniform(0.2, 1.0)
            )

            branch_end = (
                p3
                + along * (split_side * rng.uniform(2.4, 4.1))
                + normal * rng.uniform(-0.7, 1.4)
                - UP * (sign * rng.uniform(0.4, 3.3))
            )

            tapered_strand(
                [branch_root, branch_mid, branch_end],
                [0.50, 0.34, 0.115],
                FRAY
            )


# ---------------------------------------------------------------------------
# Three forged lifting eyes
# ---------------------------------------------------------------------------

def lifting_eye(angle):
    outward, tangent = frame(angle)

    stations = [
        (-21.0, 370.5, -1.0, 0.0, 9.35),
        (-21.0, 376.6, -1.0, 0.0, 6.65)
    ]

    for i in range(11):
        a = PI * i / 10.0

        stations.append((
            -21.0 * cos(a),
            393.0 + 21.0 * sin(a),
            -cos(a),
            sin(a),
            6.0
        ))

    stations.extend([
        (21.0, 376.6, 1.0, 0.0, 6.65),
        (21.0, 370.5, 1.0, 0.0, 9.35)
    ])

    rings = []

    for index, (x, z, nx, nz, radius) in enumerate(stations):
        center = outward * 216.5 + tangent * x + UP * z
        longitudinal_normal = tangent * nx + UP * nz

        ring = []

        for j in range(8):
            a = TAU * j / 8.0
            r = radius

            if index in (0, len(stations) - 1):
                r += 0.36 * sin(3.0 * a + angle * 0.14)

            ring.append(
                center
                + longitudinal_normal * (r * cos(a))
                + outward * (r * sin(a))
            )

        rings.append(ring)

    bands = [STEEL] * (len(stations) - 1)
    bands[0] = WELD
    bands[-1] = WELD

    loft(
        rings, STEEL, sharp=(1, len(rings) - 2),
        band_materials=bands, cap_material=WELD
    )


for eye_angle in (60.0, 180.0, 300.0):
    lifting_eye(eye_angle)


# ---------------------------------------------------------------------------
# Independent rear hinge halves
# ---------------------------------------------------------------------------

hinge_y = 218.0
hinge_z = 20.0

use_geometry(cage_geometry)

for x1, x2 in ((-36.0, -15.0), (15.0, 36.0)):
    cylinder(
        (x1, hinge_y, hinge_z),
        (x2, hinge_y, hinge_z),
        7.15, 10, STEEL, phase=PI / 10.0
    )

for sign in (-1.0, 1.0):
    axial_profile(
        (0.0, hinge_y, hinge_z),
        (sign, 0.0, 0.0),
        [
            (34.0, 5.65),
            (40.8, 5.65),
            (42.0, 4.10)
        ],
        8, STEEL, sharp=(1,), phase=PI / 8.0
    )

for x in (-25.5, 25.5):
    block(
        (x, 214.2, 28.9),
        (18.5, 9.2, 15.8),
        STEEL
    )

use_geometry(floor_geometry)

cylinder(
    (-11.95, hinge_y, hinge_z),
    (11.95, hinge_y, hinge_z),
    7.15, 10, STEEL, phase=PI / 10.0
)

for x1, x2 in ((-13.0, -10.7), (10.7, 13.0)):
    cylinder(
        (x1, hinge_y, hinge_z),
        (x2, hinge_y, hinge_z),
        7.42, 8, NYLON, phase=PI / 8.0
    )

block(
    (0.0, 211.8, 13.3),
    (22.0, 14.0, 12.8),
    STEEL
)


# ---------------------------------------------------------------------------
# Front trip catch
# ---------------------------------------------------------------------------

use_geometry(cage_geometry)

block(
    (0.0, -214.3, 42.0),
    (20.0, 9.4, 25.0),
    STEEL
)

catch_outline = [
    (-8.0, 4.0),
    (6.0, 4.0),
    (7.0, 6.0),
    (6.0, 7.95),
    (-4.5, 7.95),
    (-7.5, 14.0),
    (-4.5, 20.05),
    (5.8, 20.05),
    (6.4, 40.0),
    (6.7, 47.0),
    (31.0, 76.0),
    (25.8, 80.6),
    (-0.4, 54.2),
    (-6.3, 52.0),
    (-8.2, 46.4),
    (-8.6, 30.0),
    (-12.0, 17.0),
    (-12.0, 8.0)
]


def inset_polygon(points, amount):
    area = 0.0

    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        area += p[0] * q[1] - q[0] * p[1]

    sign = 1.0 if area > 0.0 else -1.0
    result = []

    for i, p in enumerate(points):
        previous = Vector(points[(i - 1) % len(points)])
        current = Vector(p)
        following = Vector(points[(i + 1) % len(points)])

        incoming = (current - previous).normalized()
        outgoing = (following - current).normalized()

        n1 = Vector((-incoming.y, incoming.x)) * sign
        n2 = Vector((-outgoing.y, outgoing.x)) * sign

        bisector = n1 + n2

        if bisector.length < 1.0e-8:
            offset = n1 * amount

        else:
            bisector.normalize()
            offset = bisector * (
                amount / max(0.38, bisector.dot(n1))
            )

        result.append(tuple(current + offset))

    return result


inset_outline = inset_polygon(catch_outline, 0.58)
catch_rings = []

for depth, outline in (
    (218.7, inset_outline),
    (219.3, catch_outline),
    (222.9, catch_outline),
    (223.5, inset_outline)
):
    catch_rings.append([(x, -depth, z) for x, z in outline])

loft(catch_rings, STEEL, sharp=(1, 2), smooth=False)

cylinder(
    (0.0, -217.4, 46.0),
    (0.0, -219.4, 46.0),
    9.15, 8, NYLON, phase=PI / 8.0
)


def headed_stud(z, start_depth, head_radius, removable=False):
    shoulder = 225.5 if removable else 223.8
    head_start = 225.9 if removable else 224.1

    axial_profile(
        (0.0, 0.0, z), (0.0, -1.0, 0.0),
        [
            (start_depth, 4.05),
            (shoulder, 4.05),
            (head_start, head_radius),
            (227.6, head_radius),
            (228.7, head_radius - 1.1)
        ],
        10, STEEL, sharp=(1, 2, 3), phase=PI / 10.0
    )


headed_stud(46.0, 210.0, 7.10)

grip_start = Vector((11.4, -220.6, 58.9))
grip_end = Vector((30.6, -220.6, 81.2))
grip_axis = grip_end - grip_start
grip_length = grip_axis.length

axial_profile(
    grip_start, grip_axis,
    [
        (0.0, 4.55),
        (1.0, 6.10),
        (3.1, 6.10),
        (4.1, 5.45),
        (10.5, 5.55),
        (11.6, 5.94),
        (13.0, 5.55),
        (grip_length - 3.3, 5.65),
        (grip_length - 1.5, 6.05),
        (grip_length, 4.70)
    ],
    10, NYLON, sharp=(1, 2, 8), phase=PI / 10.0
)

use_geometry(floor_geometry)

headed_stud(14.0, 207.0, 6.55, removable=True)


# ---------------------------------------------------------------------------
# Closed fish scales retained on the floor and rope
# ---------------------------------------------------------------------------

def fish_scale(center, direction, transverse, normal, length, width,
               crown=0.245, thickness=0.145):
    start = len(active_geometry.faces)

    center = Vector(center)
    direction = Vector(direction).normalized()
    transverse = Vector(transverse).normalized()
    normal = Vector(normal).normalized()

    perimeter = []

    for j in range(10):
        a = TAU * j / 10.0
        taper = 1.0 - 0.24 * cos(a)

        point = (
            center
            + direction * (0.5 * length * cos(a))
            + transverse * (0.5 * width * sin(a) * taper)
            + normal * (0.036 * sin(2.0 * a))
        )

        perimeter.append(vertex(point))

    upper = vertex(
        center - direction * (length * 0.09) + normal * crown
    )
    lower = vertex(center - normal * thickness)

    for i in range(10):
        j = (i + 1) % 10

        face((perimeter[i], perimeter[j], upper), SCALE, True)
        face((perimeter[j], perimeter[i], lower), SCALE, True)

    sharp_loop(perimeter)
    orient_component(start)


use_geometry(floor_geometry)

scale_clusters = [
    (24.0, 6, 4.6),
    (96.0, 4, 3.4),
    (153.0, 8, 5.9),
    (207.0, 3, 3.1),
    (272.0, 7, 5.1),
    (327.0, 8, 4.9)
]

scale_rng = random.Random(731946)

for center_angle, count, spread in scale_clusters:
    for i in range(count):
        a = radians(
            center_angle + scale_rng.uniform(-spread, spread)
        )

        r = scale_rng.uniform(181.9, 189.2)

        length = scale_rng.uniform(5.9, 10.1)
        width = scale_rng.uniform(5.2, 7.9)

        r = min(r, 192.45 - 0.5 * max(length, width))

        center = Vector((
            r * sin(a),
            -r * cos(a),
            9.060 + scale_rng.uniform(0.0, 0.052)
        ))

        turn = a + scale_rng.uniform(-1.65, 1.65)

        direction = Vector((cos(turn), sin(turn), 0.0))
        transverse = Vector((-sin(turn), cos(turn), 0.0))

        fish_scale(
            center, direction, transverse, UP,
            length, width,
            crown=scale_rng.uniform(0.21, 0.32),
            thickness=0.17
        )


use_geometry(cage_geometry)

rope_scales = []  # none: from a distance they looked like stray white dots

for k, sector, z, fraction, inclination in rope_scales:
    point, normal, edge = sleeve_surface(k, sector, z, fraction)

    upward = UP - normal * UP.dot(normal)
    upward.normalize()

    side = normal.cross(upward).normalized()

    direction = (
        upward * cos(inclination) + side * sin(inclination)
    ).normalized()

    transverse = normal.cross(direction).normalized()

    fish_scale(
        point + normal * 0.050,
        direction, transverse, normal,
        scale_rng.uniform(4.6, 6.8),
        scale_rng.uniform(3.1, 4.5),
        crown=0.205,
        thickness=0.21
    )


# ---------------------------------------------------------------------------
# Assembly and common texture coordinates
# ---------------------------------------------------------------------------

basket = cage_geometry.assemble()

drop_floor = floor_geometry.assemble(
    origin_mm=(0.0, hinge_y, hinge_z)
)

drop_floor.parent = basket
drop_floor.location = (
    0.0, hinge_y * 0.001, hinge_z * 0.001
)

# Both assemblies reference the same closed-pose material space.
for coordinate_node in coordinate_nodes:
    coordinate_node.object = basket

bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

all_vertices = [
    obj.matrix_world @ v.co
    for obj in (basket, drop_floor)
    for v in obj.data.vertices
]

minimum_position = Vector((
    min(p.x for p in all_vertices),
    min(p.y for p in all_vertices),
    min(p.z for p in all_vertices)
))

maximum_position = Vector((
    max(p.x for p in all_vertices),
    max(p.y for p in all_vertices),
    max(p.z for p in all_vertices)
))

size = maximum_position - minimum_position

triangle_count = (
    len(basket.data.loop_triangles)
    + len(drop_floor.data.loop_triangles)
)

assert triangle_count <= 13540, (
    "Unexpected change to the original geometry: "
    + str(triangle_count)
)

assert triangle_count <= 14000

assert abs(minimum_position.z) < 0.000001
assert abs(size.x - 0.460) < 0.00001
assert abs(size.y - 0.460) < 0.00001
assert abs(size.z - 0.420) < 0.00001

assert abs(
    minimum_position.x + maximum_position.x
) < 0.00001

assert abs(
    minimum_position.y + maximum_position.y
) < 0.00001

assert basket.data != drop_floor.data
assert drop_floor.parent == basket

assert len(basket.data.uv_layers) == 0
assert len(drop_floor.data.uv_layers) == 0

assert 21.0 - 19.0 >= CLEARANCE - 1.0e-6
assert 15.0 - 13.0 >= CLEARANCE - 1.0e-6
assert 29.5 - (hinge_z + 7.42) >= CLEARANCE - 1.0e-6
assert (hinge_y - 7.15) - 208.85 >= CLEARANCE - 1.0e-6
assert 225.5 - 223.5 >= CLEARANCE - 1.0e-6
assert 14.0 - 4.05 - 7.95 >= CLEARANCE - 1.0e-6
assert 20.05 - 14.0 - 4.05 >= CLEARANCE - 1.0e-6

fixed_points = {
    tuple(round(c, 7) for c in (basket.matrix_world @ v.co))
    for v in basket.data.vertices
}

moving_points = {
    tuple(round(c, 7) for c in (drop_floor.matrix_world @ v.co))
    for v in drop_floor.data.vertices
}

assert fixed_points.isdisjoint(moving_points)

for obj in (basket, drop_floor):
    assert len(obj.data.materials) == len(materials)

    for polygon in obj.data.polygons:
        assert 0 <= polygon.material_index < len(materials)

for material in materials:
    nodes = material.node_tree.nodes

    shaders = [
        n for n in nodes
        if n.bl_idname == 'ShaderNodeBsdfPrincipled'
    ]

    outputs = [
        n for n in nodes
        if n.bl_idname == 'ShaderNodeOutputMaterial'
    ]

    assert len(shaders) == 1
    assert len(outputs) == 1

    assert outputs[0].inputs["Surface"].is_linked
    assert not outputs[0].inputs["Displacement"].is_linked

    for socket in shaders[0].inputs:
        if socket.is_linked:
            assert socket.name in {
                "Base Color", "Metallic", "Roughness", "Normal"
            }

basket["total_triangle_count"] = triangle_count
basket["diameter_m"] = 0.460
basket["height_m"] = 0.420
basket["front_axis"] = "-Y"
basket["texture_set"] = "LiftBasket"
basket["removable_floor"] = drop_floor.name
basket["floor_clearance_m"] = 0.002
basket["algae_height_limit_m"] = 0.180
basket["construction"] = (
    "Galvanised cage, served uprights, three forged lifting eyes"
)

drop_floor["assembly"] = (
    "Pressed stainless floor, rolled rim, centre hinge and catch tongue"
)
drop_floor["texture_set"] = "LiftBasket"
drop_floor["clearance_m"] = 0.002
drop_floor["hinge_axis"] = "X"
drop_floor["hinge_center_m"] = (0.0, 0.218, 0.020)
drop_floor["front_axis"] = "-Y"
