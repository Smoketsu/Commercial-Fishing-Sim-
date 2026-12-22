import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731946)

PI = math.pi
TAU = 2.0 * PI

# Construction and material coordinates are in millimetres.
# Finished vertex coordinates are in metres.
vertices = []
faces = []
face_materials = []
face_smoothing = []
materials = []


# ---------------------------------------------------------------------------
# Procedural material construction
# ---------------------------------------------------------------------------

def rgb(r, g, b):
    return (r, g, b, 1.0)


class Field:
    def __init__(self, surface, socket, depth=0):
        self.s = surface
        self.socket = socket
        self.depth = depth

    def __add__(self, other):
        return self.s.math("ADD", self, other)

    def __radd__(self, other):
        return self.s.math("ADD", other, self)

    def __sub__(self, other):
        return self.s.math("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.s.math("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.s.math("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self.s.math("MULTIPLY", other, self)

    def __truediv__(self, other):
        return self.s.math("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.s.math("DIVIDE", other, self)

    def __neg__(self):
        return self.s.math("MULTIPLY", self, -1.0)

    def __abs__(self):
        return self.s.math("ABSOLUTE", self)


class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.nodes = self.material.node_tree.nodes
        self.links = self.material.node_tree.links
        self.nodes.clear()
        self.rows = {}

        coordinate, depth = self.node("ShaderNodeTexCoord")
        self.p = self.scale(
            Field(self, coordinate.outputs["Object"], depth), 1000.0
        )

        self.x, self.y, self.z = self.separate(self.p)

        geometry, depth = self.node("ShaderNodeNewGeometry")
        normal = Field(self, geometry.outputs["True Normal"], depth)
        self.nx, self.ny, self.nz = self.separate(normal)

    def node(self, kind, *parents):
        depth = 1 + max(
            (p.depth for p in parents if isinstance(p, Field)),
            default=-1
        )
        n = self.nodes.new(kind)
        row = self.rows.get(depth, 0)
        n.location = (-15000 + 215 * depth, 1800 - 260 * row)
        self.rows[depth] = row + 1
        return n, depth

    def link(self, value, socket):
        if isinstance(value, Field):
            self.links.new(value.socket, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        n, d = self.node("ShaderNodeMath", a, b)
        n.operation = operation
        self.link(a, n.inputs[0])
        if b is not None:
            self.link(b, n.inputs[1])
        return Field(self, n.outputs[0], d)

    def maximum(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.math("MAXIMUM", result, value)
        return result

    def minimum(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.math("MINIMUM", result, value)
        return result

    def sat(self, value):
        return self.minimum(self.maximum(value, 0.0), 1.0)

    def sqrt(self, value):
        return self.math("SQRT", value)

    def hypot(self, x, y):
        return self.sqrt(x * x + y * y)

    def smooth(self, value, low, high):
        n, d = self.node("ShaderNodeMapRange", value)
        n.clamp = True
        n.interpolation_type = "SMOOTHSTEP"
        self.link(value, n.inputs["Value"])
        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return Field(self, n.outputs[0], d)

    def near(self, value, center, inner, outer):
        return 1.0 - self.smooth(abs(value - center), inner, outer)

    def window(self, value, start, end, feather):
        return (
            self.smooth(value, start - feather, start)
            * (1.0 - self.smooth(value, end, end + feather))
        )

    def ellipse(self, x, y, rx, ry, inner=0.0):
        return 1.0 - self.smooth(
            self.hypot(x / rx, y / ry), inner, 1.0
        )

    def scale(self, vector, amount):
        n, d = self.node("ShaderNodeVectorMath", vector, amount)
        n.operation = "SCALE"
        self.link(vector, n.inputs[0])
        self.link(amount, n.inputs["Scale"])
        return Field(self, n.outputs[0], d)

    def stretch(self, vector, amounts):
        n, d = self.node("ShaderNodeVectorMath", vector)
        n.operation = "MULTIPLY"
        self.link(vector, n.inputs[0])
        self.link(amounts, n.inputs[1])
        return Field(self, n.outputs[0], d)

    def offset(self, vector, amount):
        n, d = self.node("ShaderNodeVectorMath", vector)
        n.operation = "ADD"
        self.link(vector, n.inputs[0])
        self.link(amount, n.inputs[1])
        return Field(self, n.outputs[0], d)

    def combine(self, x, y, z):
        n, d = self.node("ShaderNodeCombineXYZ", x, y, z)
        self.link(x, n.inputs[0])
        self.link(y, n.inputs[1])
        self.link(z, n.inputs[2])
        return Field(self, n.outputs[0], d)

    def separate(self, vector):
        n, d = self.node("ShaderNodeSeparateXYZ", vector)
        self.link(vector, n.inputs[0])
        return tuple(Field(self, n.outputs[i], d) for i in range(3))

    def noise(self, vector, scale=1.0, detail=3.0,
              rough=0.55, distortion=0.0):
        n, d = self.node("ShaderNodeTexNoise", vector)
        n.noise_dimensions = "3D"
        self.link(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return Field(self, n.outputs["Fac"], d)

    def voronoi(self, vector, scale, dimensions="3D"):
        n, d = self.node("ShaderNodeTexVoronoi", vector)
        n.voronoi_dimensions = dimensions
        n.feature = "F1"
        n.distance = "EUCLIDEAN"
        self.link(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 1.0

        distance = Field(self, n.outputs["Distance"], d)
        color = Field(self, n.outputs["Color"], d)

        separate, sd = self.node("ShaderNodeSeparateColor", color)
        separate.mode = "RGB"
        self.link(color, separate.inputs[0])

        return (
            distance,
            Field(self, separate.outputs[0], sd),
            Field(self, separate.outputs[1], sd),
            Field(self, separate.outputs[2], sd)
        )

    def mix(self, factor, a, b):
        n, d = self.node("ShaderNodeMix", factor, a, b)
        n.data_type = "RGBA"
        n.clamp_factor = True
        self.link(factor, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return Field(self, n.outputs[2], d)

    def lerp(self, factor, a, b):
        return a + factor * (b - a)

    def layer(self, mask, color=None, metal=None,
              rough=None, relief=0.0):
        if color is not None:
            self.color = self.mix(mask, self.color, color)
        if metal is not None:
            self.metal = self.lerp(mask, self.metal, metal)
        if rough is not None:
            self.rough = self.lerp(mask, self.rough, rough)
        if relief != 0.0:
            self.height = self.height + mask * relief

    def finish(self, strength):
        rough = self.minimum(self.maximum(self.rough, 0.115), 0.88)
        metallic = self.sat(self.metal)

        bump, bd = self.node("ShaderNodeBump", self.height)
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = 0.001
        self.link(self.height, bump.inputs["Height"])
        normal = Field(self, bump.outputs["Normal"], bd)

        bsdf, sd = self.node(
            "ShaderNodeBsdfPrincipled",
            self.color, metallic, rough, normal
        )
        self.link(self.color, bsdf.inputs["Base Color"])
        self.link(metallic, bsdf.inputs["Metallic"])
        self.link(rough, bsdf.inputs["Roughness"])
        self.link(normal, bsdf.inputs["Normal"])

        output, od = self.node(
            "ShaderNodeOutputMaterial",
            Field(self, bsdf.outputs["BSDF"], sd)
        )
        self.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

        materials.append(self.material)
        return len(materials) - 1


# ---------------------------------------------------------------------------
# Shared weathering fields
# ---------------------------------------------------------------------------

def add_water_beads(s, q, kind):
    # Small, sparsely distributed convex droplets and residual wet margins.
    vector = s.stretch(q, (1.0, 1.0, 0.79))
    distance, red, green, blue = s.voronoi(vector, 0.113)

    threshold = 0.67 if kind in {"deck", "yellow", "red"} else 0.73
    selected = s.smooth(red, threshold, threshold + 0.08)

    radius = 0.058 + green * 0.119
    u = distance / radius

    footprint = selected * (1.0 - s.smooth(u, 0.72, 1.05))
    meniscus = selected * s.near(u, 0.91, 0.035, 0.19)
    dome = s.maximum(1.0 - u * u, 0.0)
    dome = dome * dome * selected

    s.height = (
        s.height
        + dome * (0.085 + blue * 0.123)
        + meniscus * 0.011
    )
    s.rough = s.lerp(footprint, s.rough, 0.128)
    s.metal = s.lerp(footprint * 0.57, s.metal, 0.015)
    s.color = s.mix(
        footprint * 0.115, s.color, rgb(0.036, 0.063, 0.064)
    )


def add_tea_stain(s, mask, medium, fine, strength=1.0):
    # Surface contamination and iron-rich runoff on stainless steel.
    mask = s.sat(mask * strength)
    stain = s.mix(
        medium,
        rgb(0.115, 0.047, 0.014),
        rgb(0.345, 0.188, 0.071)
    )

    s.layer(mask * 0.69, stain, 0.36, 0.515, 0.004)

    residue = mask * s.smooth(medium * 0.73 + fine * 0.27, 0.57, 0.72)
    s.layer(
        residue * 0.76,
        rgb(0.142, 0.051, 0.012),
        0.085, 0.66, 0.018
    )


def add_corrosion(s, mask, medium, fine, coarse, strength=1.0):
    # Broken oxide crust with a surrounding diffuse brown stain.
    broken = medium * 0.49 + coarse * 0.32 + fine * 0.19
    outer = s.sat(mask * strength * (0.50 + coarse * 0.76))
    inner = outer * s.smooth(broken, 0.408, 0.625)
    crust = inner * s.smooth(broken, 0.55, 0.69)

    stain_color = s.mix(
        coarse,
        rgb(0.089, 0.032, 0.009),
        rgb(0.310, 0.134, 0.036)
    )
    oxide_color = s.mix(
        fine,
        rgb(0.060, 0.016, 0.004),
        rgb(0.295, 0.077, 0.012)
    )

    s.layer(outer * 0.57, stain_color, 0.27, 0.565, 0.007)
    s.layer(inner * 0.92, oxide_color, 0.035, 0.736, 0.038)
    s.layer(
        crust * 0.68,
        rgb(0.358, 0.123, 0.026),
        0.012, 0.79, 0.039
    )


def add_salt(s, q, accumulation, intensity, medium, fine):
    # Chalky mineral haze with irregular crystalline edges.
    cloud = s.noise(q, 0.057, 3.4, 0.59, 0.29)
    crystal = s.noise(q, 1.02, 2.5, 0.63, 0.16)

    haze = s.smooth(cloud * 0.72 + medium * 0.28, 0.47, 0.692)
    haze = s.sat(haze * accumulation * intensity)
    crystals = s.smooth(
        crystal * 0.44 + medium * 0.34 + fine * 0.22,
        0.583, 0.704
    )
    crystals = s.sat(crystals * accumulation * intensity)

    s.layer(
        haze * 0.37,
        rgb(0.548, 0.568, 0.532),
        0.07, 0.625, 0.006
    )
    s.layer(
        crystals * 0.72,
        rgb(0.725, 0.721, 0.641),
        0.015, 0.755, 0.031
    )


def make_material(name, kind, dark, light, metallic,
                  roughness, grain_direction, seed):
    s = Surface(name)

    x, y, z = s.x, s.y, s.z
    ax, ay = abs(x), abs(y)

    q = s.offset(
        s.p, (seed * 17.317, seed * 11.741, seed * 29.873)
    )

    steel = kind in {
        "post", "deck", "fabrication",
        "machined", "weld", "conduit"
    }
    polymer = kind in {"red", "teal"}
    rubber = kind in {"rubber", "socket"}

    broad = s.noise(q, 0.014, 2.8, 0.54, 0.19)
    coarse = s.noise(q, 0.052, 3.1, 0.59, 0.22)
    medium = s.noise(q, 0.158, 3.1, 0.58, 0.18)
    fine = s.noise(q, 1.68, 2.2, 0.54, 0.045)

    grain = s.noise(
        s.stretch(q, grain_direction), 1.0, 2.4, 0.55, 0.06
    )

    if steel:
        if kind in {"post", "conduit"}:
            band_vector = s.stretch(q, (0.32, 0.32, 0.0045))
        else:
            band_vector = s.stretch(q, (0.007, 0.34, 0.31))

        bands = s.noise(band_vector, 1.0, 2.4, 0.53, 0.065)
        tone = s.smooth(
            bands * 0.43 + grain * 0.29
            + broad * 0.17 + coarse * 0.11,
            0.245, 0.755
        )
        s.color = s.mix(tone, dark, light)
        s.rough = (
            roughness + (grain - 0.5) * 0.155
            + (bands - 0.5) * 0.132
            + (coarse - 0.5) * 0.102
        )
        s.height = grain * 0.013 + fine * 0.004 + bands * 0.005

    else:
        tone = broad * 0.52 + medium * 0.28 + coarse * 0.20
        s.color = s.mix(tone, dark, light)
        s.rough = roughness + (medium - 0.5) * 0.12
        amplitude = 0.018 if kind == "yellow" else 0.008
        s.height = fine * amplitude + grain * 0.004

    s.metal = metallic

    # Scattered shallow indentations beneath the surface finish.
    if kind in {"post", "deck", "fabrication", "yellow", "teal"}:
        dent_vector = s.stretch(q, (0.059, 0.059, 0.043))
        dent_noise = s.noise(dent_vector, 1.0, 1.5, 0.44, 0.10)
        dents = s.smooth(dent_noise, 0.706, 0.847)
        depth = 0.37 if steel else 0.095
        s.height = s.height - dents * depth
        s.rough = s.rough + dents * 0.052

    # Fine scratches follow the manufacturing grain.
    if not rubber:
        if kind in {"post", "conduit"}:
            scratch_vector = s.stretch(q, (2.25, 2.25, 0.024))
        else:
            scratch_vector = s.stretch(q, (0.028, 2.04, 2.22))

        scratch_noise = s.noise(scratch_vector, 1.0, 1.8, 0.46, 0.09)
        scratches = (
            s.smooth(scratch_noise, 0.691, 0.769)
            * s.smooth(medium, 0.39, 0.615)
        )

        if steel:
            scratch_color = rgb(0.644, 0.669, 0.679)
            amount = 0.37
        elif kind == "red":
            scratch_color = rgb(0.772, 0.175, 0.118)
            amount = 0.55
        elif kind == "teal":
            scratch_color = rgb(0.181, 0.388, 0.343)
            amount = 0.73
        else:
            scratch_color = rgb(0.945, 0.662, 0.175)
            amount = 0.49

        s.layer(scratches * amount, scratch_color, rough=0.56)
        s.height = s.height - scratches * 0.026

    # Interrupted circular tracks from abrasive pads and grinding.
    if steel:
        radial, cell_r, cell_g, cell_b = s.voronoi(q, 0.021)
        phase = radial * 425.0 + medium * 1.85 + cell_r * 11.0
        arcs = s.math("SINE", phase)
        swirl = (
            s.smooth(arcs, 0.81, 0.985)
            * s.smooth(coarse, 0.425, 0.665)
            * s.smooth(cell_g, 0.22, 0.67)
        )
        amount = 0.34 if kind == "weld" else 0.18

        s.layer(
            swirl * amount,
            rgb(0.645, 0.663, 0.663),
            rough=0.515
        )
        s.height = s.height - swirl * 0.014

        # Overlapping wet and drying patches.
        wash = s.noise(
            s.stretch(q, (0.049, 0.049, 0.021)),
            1.0, 3.5, 0.58, 0.33
        )
        wet = s.smooth(wash, 0.48, 0.72)
        tide = s.near(wash, 0.475, 0.006, 0.044)
        tide = tide * s.smooth(medium, 0.365, 0.61)

        s.layer(
            wet * 0.32,
            rgb(0.209, 0.258, 0.265),
            rough=0.205
        )
        s.layer(
            tide * 0.35,
            rgb(0.558, 0.571, 0.526),
            0.49, 0.545, 0.006
        )

    # -----------------------------------------------------------------------
    # Upright and conduit
    # -----------------------------------------------------------------------

    if kind in {"post", "conduit"}:
        streak_vector = s.stretch(q, (0.154, 0.154, 0.0067))
        streak_noise = s.noise(streak_vector, 1.0, 3.0, 0.59, 0.23)

        runoff = s.smooth(streak_noise, 0.505, 0.752)
        runoff = runoff * (0.39 + broad * 0.61)

        lower = 1.0 - s.smooth(z, 28.0, 258.0)
        upper = s.smooth(z, 750.0, 920.0)
        ends = s.maximum(lower, upper)

        s.layer(
            runoff * 0.47,
            rgb(0.164, 0.210, 0.209),
            0.69, 0.475, 0.003
        )

        dried = (
            s.near(streak_noise, 0.623, 0.005, 0.033)
            * s.smooth(coarse, 0.34, 0.62)
        )
        s.layer(
            dried * 0.46,
            rgb(0.551, 0.568, 0.535),
            0.29, 0.59, 0.011
        )

        # Long irregular runoff below both conduit clamps.
        clamp_tea = 0.0
        for elevation, length, drift in (
            (294.0, 115.0, 1.0),
            (686.0, 154.0, -1.0)
        ):
            down = elevation - 12.0 - z
            falloff = (
                s.smooth(down, -5.0, 3.0)
                * (1.0 - s.smooth(down, 21.0, length))
            )

            if kind == "post":
                track = (
                    y + 10.5
                    + (coarse - 0.5) * 4.2
                    + down * (0.021 * drift)
                )
                width = s.near(track, 0.0, 1.4, 11.8)
                side = s.smooth(x, 23.5, 28.8)
                mask = width * side
            else:
                track = x - 49.8 + (coarse - 0.5) * 3.1
                mask = 0.38 + s.near(track, 0.0, 1.5, 8.1) * 0.62

            mask = mask * falloff * (0.39 + runoff * 0.61)
            clamp_tea = s.maximum(clamp_tea, mask)

        weld_tea = s.maximum(
            1.0 - s.smooth(z, 19.0, 56.0),
            s.smooth(z, 883.0, 915.0)
        )
        weld_tea = weld_tea * (0.41 + medium * 0.59)

        add_tea_stain(
            s, s.maximum(clamp_tea, weld_tea * 0.87),
            medium, fine, 1.12
        )

        # Repeated impacts and transverse rubbing at knee height.
        if kind == "post":
            front_face = s.smooth(-y, 15.5, 20.7)
            right_face = s.smooth(x, 24.0, 28.8)
            left_face = s.smooth(-x, 24.0, 28.8)

            damage = (
                (x + 11.8, z - 427.0, 14.8, 10.9, 0.21, 0.91, front_face),
                (x - 7.2, z - 472.0, 17.0, 8.1, -0.14, 0.74, front_face),
                (x + 3.1, z - 487.5, 6.9, 5.4, 0.19, 0.40, front_face),
                (x - 17.4, z - 553.0, 9.3, 12.1, -0.12, 0.58, front_face),
                (y - 8.0, z - 510.5, 15.8, 9.7, 0.24, 0.77, right_face),
                (y - 1.5, z - 396.0, 12.7, 6.4, -0.17, 0.49, left_face)
            )
        else:
            front_face = s.smooth(-y, 10.2, 17.3)
            damage = (
                (x - 49.8, z - 462.0, 7.8, 9.8, -0.19, 0.46, front_face),
                (x - 47.1, z - 539.0, 5.4, 6.8, 0.19, 0.31, front_face)
            )

        dent_sum = 0.0
        lip_sum = 0.0

        for u, v, rx, ry, tilt, depth, side in damage:
            dist = s.hypot(
                u / rx,
                (v + u * tilt + (medium - 0.5) * 1.1) / ry
            )
            depression = (1.0 - s.smooth(dist, 0.09, 1.0)) * side
            lip = s.near(dist, 0.88, 0.018, 0.23) * side

            dent_sum = s.maximum(dent_sum, depression * depth)
            lip_sum = s.maximum(lip_sum, lip * depth)

        s.height = s.height - dent_sum + lip_sum * 0.092

        s.layer(
            dent_sum * 0.38,
            rgb(0.196, 0.235, 0.236),
            rough=0.48
        )
        s.layer(
            lip_sum * 0.48,
            rgb(0.616, 0.643, 0.643),
            rough=0.245
        )

        knee = s.maximum(
            s.near(z, 430.0, 10.0, 65.0),
            s.near(z, 516.0, 15.0, 77.0)
        )

        rubbed_vector = s.combine(
            x * 0.034, y * 0.047,
            z * 1.18 + x * 0.106 + y * 0.053
        )
        rub_noise = s.noise(rubbed_vector, 1.0, 2.3, 0.51, 0.13)

        rub = (
            knee * s.smooth(coarse, 0.425, 0.642)
            * s.smooth(rub_noise, 0.475, 0.713)
        )

        s.layer(
            rub * 0.72,
            rgb(0.573, 0.596, 0.589),
            0.91, 0.245, -0.017
        )

        dark_transfer = (
            knee * s.smooth(medium, 0.571, 0.723)
            * (1.0 - s.smooth(rub_noise, 0.26, 0.54))
        )
        s.layer(
            dark_transfer * 0.61,
            rgb(0.069, 0.083, 0.077),
            0.21, 0.57, 0.008
        )

        salt_zone = (
            0.32 + ends * 0.48
            + runoff * 0.29 + clamp_tea * 0.25
        )
        add_salt(s, q, salt_zone, 0.85, medium, fine)

    # -----------------------------------------------------------------------
    # Yellow cast enclosure
    # -----------------------------------------------------------------------

    if kind == "yellow":
        local_z = z - 1014.5
        az = abs(local_z)
        depth = -y
        radius = s.hypot(x, local_z)

        # Ageing is strongest on upward-facing surfaces and the upper lid.
        upward = s.smooth(s.nz, 0.13, 0.94)
        upper = s.smooth(z, 1011.0, 1099.0)

        chalk_noise = s.noise(q, 0.079, 3.6, 0.62, 0.34)
        chalk = s.sat(
            (0.055 + upper * 0.25 + upward * 0.53)
            * (0.61 + chalk_noise * 0.71)
        )
        chalk_color = s.mix(
            broad,
            rgb(0.799, 0.493, 0.079),
            rgb(0.934, 0.681, 0.214)
        )
        s.layer(chalk, chalk_color, 0.006, 0.575, 0.007)

        chalk_speckle = (
            chalk * s.smooth(fine * 0.52 + medium * 0.48, 0.538, 0.705)
        )
        s.layer(
            chalk_speckle * 0.47,
            rgb(0.938, 0.754, 0.352),
            0.0, 0.672, 0.012
        )

        # Rounded-rectangle distance follows the casting's actual corners.
        corner_x = s.maximum(ax - 54.0, 0.0)
        corner_z = s.maximum(az - 70.5, 0.0)
        perimeter = 15.0 - s.hypot(corner_x, corner_z)

        long_corner = (
            s.smooth(ax, 53.0, 64.0)
            * s.smooth(az, 69.7, 81.8)
        )
        cover_edge = (
            s.smooth(depth, 37.1, 42.7)
            * (1.0 - s.smooth(perimeter, 3.0, 8.7))
        )
        back_edge = (
            s.smooth(y, 46.7, 54.6)
            * (1.0 - s.smooth(perimeter, 5.0, 11.6))
        )
        seam = s.near(depth, 28.5, 1.6, 5.5)
        seam_edge = (
            seam * (1.0 - s.smooth(perimeter, 1.9, 5.8))
        )
        boss_edge = (
            s.near(radius, 52.8, 0.55, 3.9)
            * s.smooth(depth, 42.7, 45.6)
        )

        screw_distance = s.hypot(ax - 53.0, az - 69.5)
        screw_zone = (
            s.near(screw_distance, 6.35, 0.85, 5.3)
            * s.smooth(depth, 41.0, 42.95)
        )

        edge = s.maximum(
            long_corner, cover_edge, back_edge,
            seam_edge * 0.82, boss_edge * 0.82,
            screw_zone * 0.98
        )

        # Large isolated impact sites break up the smaller edge chips.
        impact_a = (
            s.ellipse(x + 60.0, local_z - 77.8, 12.5, 9.8, 0.24)
            * s.smooth(depth, 33.0, 42.0)
        )
        impact_b = (
            s.ellipse(x - 63.9, local_z + 73.3, 9.3, 13.8, 0.18)
            * s.smooth(depth, 28.0, 42.0)
        )
        impact_c = (
            s.ellipse(y - 13.0, local_z - 81.0, 15.0, 8.2, 0.14)
            * s.smooth(-x, 53.0, 65.0)
        )
        impact_d = (
            s.ellipse(x + 29.0, local_z + 82.0, 13.6, 4.3, 0.19)
            * s.smooth(depth, 39.0, 42.8)
        )
        impact = s.maximum(impact_a, impact_b, impact_c, impact_d)

        chipped_coarse = s.noise(q, 0.119, 3.4, 0.62, 0.35)
        chipped_mid = s.noise(q, 0.46, 3.6, 0.65, 0.22)
        chipped_fine = s.noise(q, 1.55, 2.8, 0.61, 0.16)

        clusters = s.smooth(
            coarse * 0.68 + chipped_coarse * 0.32,
            0.355, 0.625
        )
        chip_field = (
            chipped_coarse * 0.36 + chipped_mid * 0.39
            + chipped_fine * 0.25
        )

        large_chips = (
            edge * clusters
            * s.smooth(chip_field, 0.472, 0.589)
        )
        small_chips = (
            edge * s.smooth(chipped_mid, 0.625, 0.749)
            * (0.35 + clusters * 0.65)
        )
        impact_chips = (
            impact * s.smooth(chip_field, 0.325, 0.518)
        )
        screw_chips = (
            screw_zone
            * s.smooth(chipped_mid * 0.62 + coarse * 0.38, 0.445, 0.61)
        )

        chips = s.maximum(
            large_chips, small_chips, impact_chips, screw_chips
        )

        # Three long tool scrapes on the right-hand side of the enclosure.
        # Their paths share an impact direction but vary in depth and length.
        side = s.smooth(x, 64.6, 68.1)
        scrape = 0.0
        scrape_shoulder = 0.0

        for start, end, elevation, slope, width, offset in (
            (-38.0, 29.0, 1012.6, 0.242, 1.42, 0.0),
            (-30.0, 23.5, 1007.8, 0.226, 0.67, 1.5),
            (-16.0, 38.0, 1021.7, 0.198, 0.43, 3.1)
        ):
            path = (
                elevation + slope * y
                + (medium - 0.5) * 1.35
                + (coarse - 0.5) * 2.6
                + offset
            )
            distance = abs(z - path)
            length = s.window(y, start, end, 5.2)
            breakup = 0.37 + s.smooth(
                chipped_mid, 0.335, 0.585
            ) * 0.63

            cut = (
                (1.0 - s.smooth(distance, width * 0.31, width))
                * length * side * breakup
            )
            scraped = (
                (1.0 - s.smooth(distance, width, width + 1.12))
                * length * side
            )
            scrape = s.maximum(scrape, cut)
            scrape_shoulder = s.maximum(scrape_shoulder, scraped)

        s.layer(
            scrape_shoulder * 0.63,
            rgb(0.922, 0.652, 0.175),
            0.008, 0.544, -0.021
        )

        chips = s.maximum(chips, scrape)
        primer = s.smooth(chips, 0.075, 0.325)
        exposed = s.smooth(chips, 0.285, 0.655)

        s.layer(
            primer * 0.91,
            rgb(0.237, 0.142, 0.038),
            0.055, 0.638, -0.044
        )

        bare_metal = s.mix(
            chipped_mid,
            rgb(0.174, 0.194, 0.193),
            rgb(0.438, 0.458, 0.446)
        )
        s.layer(exposed, bare_metal, 0.785, 0.472, -0.075)

        old_oxide = (
            exposed * s.smooth(chipped_coarse, 0.562, 0.713)
        )
        s.layer(
            old_oxide * 0.57,
            rgb(0.197, 0.112, 0.040),
            0.215, 0.655, 0.014
        )

        # Embedded grime at the lid joint, screw washers and actuator boss.
        retained = s.maximum(
            seam * 0.96,
            screw_zone * 0.74,
            s.near(radius, 30.7, 0.9, 5.1)
            * s.smooth(depth, 43.2, 45.8),
            s.near(radius, 53.8, 0.12, 2.15)
            * s.smooth(depth, 42.7, 43.9) * 0.58
        )
        grime = retained * (0.47 + medium * 0.51)
        s.layer(
            grime * 0.77,
            rgb(0.073, 0.040, 0.010),
            0.023, 0.659, 0.012
        )

        # Two distinct rust trails beginning underneath the upper washers.
        face = s.smooth(depth, 42.0, 42.95)
        for screw_x, length, drift, width, amount in (
            (-53.0, 57.5, -0.049, 2.65, 0.92),
            (53.0, 36.0, 0.068, 1.83, 0.79)
        ):
            down = 1084.0 - z
            travel = (
                s.smooth(down, 3.1, 6.2)
                * (1.0 - s.smooth(down, length * 0.43, length))
            )
            wander = (
                (coarse - 0.5) * 3.3
                + (medium - 0.5) * 0.92
                + down * drift
            )
            distance = abs(x - screw_x - wander)
            normalized = distance / (
                width * (0.53 + 0.65 * (1.0 - s.smooth(down, 6.0, length)))
            )
            bloom = (
                (1.0 - s.smooth(normalized, 0.32, 2.22))
                * travel * face
            )
            core = (
                (1.0 - s.smooth(normalized, 0.035, 0.64))
                * travel * face
            )
            washer = (
                s.near(s.hypot(x - screw_x, z - 1084.0), 6.0, 0.8, 3.7)
                * face
            )

            broken = 0.46 + medium * 0.54
            bloom = s.maximum(bloom, washer * 0.81)

            s.layer(
                bloom * amount * 0.73,
                rgb(0.369, 0.139, 0.022),
                0.022, 0.558, 0.003
            )
            s.layer(
                s.maximum(core, washer * 0.75) * broken * amount,
                rgb(0.124, 0.034, 0.006),
                0.014, 0.643, 0.011
            )

        salt_zone = (
            0.065 + seam * 0.76 + screw_zone * 0.42
            + upward * 0.32 + s.smooth(-local_z, 65.0, 85.0) * 0.42
        )
        add_salt(s, q, salt_zone, 0.67, medium, fine)

    # -----------------------------------------------------------------------
    # Red mushroom actuator
    # -----------------------------------------------------------------------

    if kind == "red":
        local_z = z - 1014.5
        radius = s.hypot(x, local_z)
        depth = -y

        front = s.smooth(depth, 96.0, 103.2)
        hand_distance = s.hypot(
            (x + 1.9) / 26.0, (local_z - 1.4) / 23.8
        )
        palm = (
            (1.0 - s.smooth(hand_distance + (coarse - 0.5) * 0.23,
                            0.18, 1.16))
            * front
        )
        palm = palm * (0.71 + broad * 0.29)

        # Repeated contact has abraded the glossy moulded surface.
        worn_red = s.mix(
            medium,
            rgb(0.565, 0.038, 0.021),
            rgb(0.755, 0.096, 0.054)
        )
        s.layer(palm * 0.92, worn_red, 0.0, 0.492, -0.009)

        rim = (
            s.smooth(radius, 29.0, 35.9)
            * s.smooth(depth, 77.5, 83.5)
        )
        rim_broken = rim * (
            0.38 + s.smooth(medium * 0.66 + coarse * 0.34,
                            0.38, 0.655) * 0.62
        )
        s.layer(
            rim_broken * 0.72,
            rgb(0.704, 0.071, 0.039),
            0.0, 0.465, -0.018
        )

        # Multiple directions of shallow friction scratches.
        scratches = 0.0
        for angle, offset in (
            (0.34, 11.0),
            (-0.69, 39.0),
            (1.17, 68.0)
        ):
            u = x * math.cos(angle) + local_z * math.sin(angle)
            v = -x * math.sin(angle) + local_z * math.cos(angle)
            scratch_coord = s.combine(
                u * 0.078 + offset, v * 2.18, depth * 0.53
            )
            field = s.noise(scratch_coord, 1.0, 1.7, 0.48, 0.08)
            scratches = s.maximum(
                scratches, s.smooth(field, 0.699, 0.773)
            )

        scratches = (
            scratches * s.smooth(coarse, 0.375, 0.635)
            * s.maximum(front, rim)
        )
        s.layer(
            scratches * 0.57,
            rgb(0.788, 0.181, 0.113),
            0.0, 0.586, -0.024
        )

        # Small individual abrasions across the striking surface.
        cuts = 0.0
        for u, v, slope, length, width in (
            (-5.0, 9.5, 0.36, 13.4, 0.19),
            (10.4, -4.8, -0.74, 7.9, 0.21),
            (-11.7, -13.1, 0.14, 8.8, 0.15),
            (4.6, 7.1, 0.39, 8.5, 0.12)
        ):
            path = (
                local_z - v - (x - u) * slope
                + (fine - 0.5) * 0.13
            )
            cut = (
                s.near(path, 0.0, width * 0.19, width)
                * s.near(x, u, length * 0.58, length)
                * front
            )
            cuts = s.maximum(cuts, cut)

        s.layer(
            cuts * 0.72,
            rgb(0.798, 0.162, 0.101),
            0.0, 0.565, -0.026
        )

        groove = 1.0 - s.smooth(depth, 75.1, 82.1)
        skirt_grime = (
            groove * (0.36 + medium * 0.64)
            * (0.58 + s.smooth(-local_z, -8.0, 25.0) * 0.42)
        )
        s.layer(
            skirt_grime * 0.82,
            rgb(0.070, 0.009, 0.004),
            0.0, 0.62, 0.008
        )

        add_salt(s, q, groove * 0.37 + 0.025, 0.5, medium, fine)

    # -----------------------------------------------------------------------
    # Blue-green compression fittings and split clamps
    # -----------------------------------------------------------------------

    if kind == "teal":
        aged = s.smooth(
            coarse * 0.61 + broad * 0.39, 0.39, 0.665
        )
        s.layer(
            aged * 0.58,
            rgb(0.069, 0.226, 0.193),
            0.0, 0.492, 0.004
        )

        clamp1 = s.near(z, 294.0, 11.8, 16.4)
        clamp2 = s.near(z, 686.0, 11.8, 16.4)
        clamp = s.maximum(clamp1, clamp2)

        local_clamp_z = s.minimum(abs(z - 294.0), abs(z - 686.0))
        side_edge = s.smooth(abs(x - 45.45), 10.7, 14.8)
        top_edge = s.smooth(local_clamp_z, 8.9, 11.8)
        front_edge = s.smooth(abs(y + 10.5), 11.2, 14.7)

        clamp_edge = clamp * s.maximum(
            side_edge * front_edge,
            top_edge * front_edge,
            side_edge * top_edge
        )

        gland_z = s.minimum(abs(z - 15.0), abs(z - 918.0))
        gland_edge = s.maximum(
            s.near(gland_z, 13.2, 0.44, 2.2),
            s.near(gland_z, 21.0, 0.41, 2.3),
            s.near(gland_z, 24.2, 0.36, 1.7)
        ) * (1.0 - clamp)

        abrasion = s.maximum(clamp_edge, gland_edge)
        abrasion = abrasion * (
            0.24 + s.smooth(medium, 0.408, 0.66) * 0.76
        )
        s.layer(
            abrasion * 0.83,
            rgb(0.151, 0.334, 0.293),
            0.0, 0.575, -0.035
        )

        scratch_coord = s.combine(
            x * 0.104,
            y * 0.146,
            z * 1.69 + x * 0.56 - y * 0.27
        )
        gouges = s.smooth(
            s.noise(scratch_coord, 1.0, 1.9, 0.51, 0.12),
            0.647, 0.756
        )
        gouges = gouges * s.smooth(coarse, 0.37, 0.61)

        s.layer(
            gouges * 0.81,
            rgb(0.231, 0.425, 0.361),
            0.0, 0.612, -0.047
        )

        split = s.near(y, -10.5, 0.34, 3.3) * clamp
        bolt = s.near(
            s.hypot(x - 36.45, local_clamp_z), 4.6, 0.7, 3.5
        ) * front_edge * clamp

        dirt = s.maximum(
            split, bolt, gland_edge * 0.73,
            s.smooth(coarse, 0.579, 0.728) * 0.67
        )
        dirt = dirt * (0.48 + medium * 0.52)

        s.layer(
            dirt * 0.91,
            rgb(0.014, 0.039, 0.027),
            0.0, 0.638, 0.013
        )

        brown = (
            s.smooth(medium, 0.553, 0.706)
            * s.maximum(split, gland_edge, top_edge * clamp * 0.63)
        )
        s.layer(
            brown * 0.58,
            rgb(0.116, 0.067, 0.019),
            0.0, 0.655, 0.009
        )

        add_salt(
            s, q, 0.23 + dirt * 0.76 + abrasion * 0.26,
            0.78, medium, fine
        )

    # -----------------------------------------------------------------------
    # Stainless foot plate and trapped deck debris
    # -----------------------------------------------------------------------

    if kind == "deck":
        post_y = abs(y - 8.0)

        post_cx = s.maximum(ax - 24.8, 0.0)
        post_cy = s.maximum(post_y - 24.8, 0.0)
        post_distance = s.hypot(post_cx, post_cy) - 10.2
        post_zone = s.near(post_distance, 0.0, 1.4, 12.6)

        bolt_distance = s.hypot(ax - 67.0, ay - 79.0)
        bolt_zone = s.near(bolt_distance, 14.1, 1.7, 11.8)

        web_zone = (
            s.near(ax, 6.8, 1.3, 7.7)
            * s.window(post_y, 26.8, 84.5, 5.1)
        )
        web_tip = s.ellipse(ax, post_y - 84.2, 12.8, 9.4, 0.23)
        weld_zone = s.maximum(post_zone, web_zone, web_tip)

        top = s.near(z, 15.0, 0.18, 0.83)

        outside_corner = (
            s.smooth(ax, 48.0, 88.0)
            * s.smooth(ay, 59.0, 102.0)
        )
        corner_zone = s.maximum(
            weld_zone,
            bolt_zone,
            outside_corner * 0.83
        ) * top

        # Dark deposits collect around the feet of the gussets and washers.
        trapped = (
            corner_zone * (0.38 + medium * 0.52 + coarse * 0.10)
        )
        s.layer(
            trapped * 0.86,
            rgb(0.066, 0.079, 0.064),
            0.24, 0.645, 0.012
        )

        specks = (
            s.smooth(fine * 0.47 + medium * 0.53, 0.582, 0.713)
            * corner_zone
        )
        s.layer(
            specks * 0.89,
            rgb(0.031, 0.035, 0.022),
            0.04, 0.712, 0.039
        )

        # Irregular corrosion rings extend beyond the hardware.
        broken_distance = (
            bolt_distance + (medium - 0.5) * 3.7
            + (coarse - 0.5) * 5.5
        )
        rusty_bolts = (
            s.near(broken_distance, 14.4, 1.5, 8.6)
            * top * (0.56 + coarse * 0.44)
        )
        rusty_welds = (
            s.maximum(
                s.near(post_distance + (medium - 0.5) * 2.6, 0.4, 1.1, 6.6),
                web_zone * 0.88,
                web_tip * 0.76
            ) * top
        )

        add_corrosion(
            s, s.maximum(rusty_bolts, rusty_welds * 0.92),
            medium, fine, coarse, 1.19
        )

        # Runoff displaced by deck wash and small pools at the anchors.
        runoff = 0.0
        for bx, by, dx, dy, rx, ry in (
            (-67.0, -79.0, 6.0, 13.0, 8.1, 18.6),
            (67.0, -79.0, -10.0, -5.0, 15.3, 7.8),
            (-67.0, 79.0, -5.0, -12.0, 8.7, 16.1),
            (67.0, 79.0, -7.0, -11.0, 10.1, 17.8)
        ):
            pool = s.ellipse(
                x - bx - dx + (coarse - 0.5) * 3.2,
                y - by - dy + (medium - 0.5) * 2.1,
                rx, ry, 0.05
            )
            runoff = s.maximum(runoff, pool)

        add_tea_stain(
            s, runoff * top * (0.28 + medium * 0.72),
            medium, fine, 0.83
        )

        add_salt(
            s, q, 0.19 + corner_zone * 0.91,
            0.92, medium, fine
        )

        # A handful of dry, flattened nacreous scales trapped in corners.
        # All scale outlines, concentric ridges and chips are material detail.
        flake = 0.0
        rim = 0.0
        ridges = 0.0
        flake_tint = 0.0

        scale_sites = (
            (-50.8, -87.5, 2.55, 3.65, 0.63, 0.21),
            (-47.9, -83.1, 1.69, 2.61, -0.48, 0.76),
            (78.7, -64.4, 2.24, 3.36, 1.12, 0.49),
            (47.7, 87.4, 2.17, 3.08, -0.75, 0.85),
            (50.1, 91.0, 1.57, 2.23, 0.19, 0.33),
            (-12.3, 48.6, 2.05, 3.19, -0.32, 0.61)
        )

        for cx, cy, rx, ry, angle, tint in scale_sites:
            dx = x - cx
            dy = y - cy
            u = (dx * math.cos(angle) + dy * math.sin(angle)) / rx
            v = (-dx * math.sin(angle) + dy * math.cos(angle)) / ry

            dist = s.hypot(u * (1.0 + v * 0.13), v)
            dist = dist + (fine - 0.5) * 0.083
            body = (
                (1.0 - s.smooth(dist, 0.86, 1.03))
                * s.smooth(v + (medium - 0.5) * 0.21, -0.94, -0.68)
                * top
            )
            shell = s.near(dist, 0.85, 0.022, 0.133) * body
            arc_distance = s.hypot(u, v + 0.39)
            arcs = s.smooth(
                s.math("SINE", arc_distance * 34.0),
                0.42, 0.94
            ) * body

            flake = s.maximum(flake, body)
            rim = s.maximum(rim, shell)
            ridges = s.maximum(ridges, arcs)
            flake_tint = s.maximum(flake_tint, body * tint)

        pearl = s.mix(
            flake_tint,
            rgb(0.326, 0.442, 0.421),
            rgb(0.626, 0.556, 0.414)
        )
        s.layer(flake * 0.94, pearl, 0.17, 0.414, 0.061)
        s.layer(
            ridges * 0.34,
            rgb(0.699, 0.684, 0.549),
            0.19, 0.375, 0.013
        )
        s.layer(
            rim * 0.72,
            rgb(0.751, 0.739, 0.641),
            0.12, 0.46, 0.019
        )

    # -----------------------------------------------------------------------
    # Welds, anchor hardware, seals and mounting brackets
    # -----------------------------------------------------------------------

    if kind == "weld":
        heat = s.smooth(broad * 0.6 + medium * 0.4, 0.39, 0.68)
        s.layer(
            heat * 0.51,
            rgb(0.304, 0.218, 0.123),
            0.68, 0.487, 0.013
        )

        grind = s.noise(
            s.stretch(q, (0.62, 0.78, 1.91)),
            1.0, 2.3, 0.58, 0.15
        )
        s.height = s.height + medium * 0.079 + grind * 0.028

        bottom = 1.0 - s.smooth(z, 17.0, 45.0)
        foot = 1.0 - s.smooth(z, 80.0, 105.0)

        broken = s.smooth(
            coarse * 0.62 + medium * 0.38, 0.385, 0.65
        )
        oxide = foot * (
            bottom * 0.53 + broken * 0.66
        )
        add_corrosion(s, oxide, medium, fine, coarse, 1.06)

        upper = s.smooth(z, 906.0, 917.0)
        add_tea_stain(
            s, upper * (0.37 + coarse * 0.63),
            medium, fine, 0.92
        )
        add_salt(
            s, q, 0.31 + bottom * 0.65 + upper * 0.41,
            0.83, medium, fine
        )

    if kind in {"fabrication", "machined"}:
        bolt_distance = s.hypot(ax - 67.0, ay - 79.0)
        anchor = (
            (1.0 - s.smooth(bolt_distance, 13.9, 16.1))
            * (1.0 - s.smooth(z, 31.6, 34.2))
        )
        base_contact = s.near(z, 15.3, 0.65, 3.25)
        nut_contact = s.near(z, 17.7, 0.39, 2.25)
        stud_contact = s.near(z, 27.8, 0.33, 1.65)
        anchor_zone = anchor * s.maximum(
            base_contact, nut_contact * 0.94, stud_contact * 0.68
        )

        add_corrosion(
            s, anchor_zone * (0.54 + medium * 0.46),
            medium, fine, coarse, 1.14
        )

        fabrication_contact = (
            (1.0 - s.smooth(z, 16.0, 31.0))
            * (1.0 - anchor)
        )

        add_tea_stain(
            s, fabrication_contact * (0.49 + coarse * 0.51),
            medium, fine, 0.73
        )

        if kind == "machined":
            local_z = z - 1014.5
            radius = s.hypot(x, local_z)

            upper_screws = (
                (1.0 - s.smooth(
                    s.hypot(ax - 53.0, z - 1084.0), 5.35, 6.2
                ))
                * s.smooth(-y, 42.5, 43.7)
            )

            screw_rim = s.smooth(
                s.hypot(ax - 53.0, z - 1084.0), 3.6, 5.1
            )

            add_corrosion(
                s,
                upper_screws * screw_rim
                * (0.34 + medium * 0.66),
                medium, fine, coarse, 0.84
            )

            collar = (
                s.window(-y, 48.7, 56.7, 0.45)
                * s.near(radius, 26.6, 2.8, 5.5)
            )
            collar_dirt = collar * s.maximum(
                s.near(-y, 49.0, 0.5, 2.1),
                s.near(-y, 56.3, 0.42, 1.9)
            )
            s.layer(
                collar_dirt * (0.41 + medium * 0.48),
                rgb(0.048, 0.048, 0.033),
                0.26, 0.591, 0.007
            )

            clamp_level = s.maximum(
                s.near(z, 294.0, 4.3, 8.5),
                s.near(z, 686.0, 4.3, 8.5)
            )
            add_tea_stain(
                s, clamp_level * s.smooth(medium, 0.405, 0.675),
                medium, fine, 0.63
            )

        add_salt(
            s, q, 0.18 + anchor_zone * 0.76
            + fabrication_contact * 0.48
            + s.near(z, 923.0, 2.6, 15.0) * 0.56,
            0.77, medium, fine
        )

    if kind == "rubber":
        depth = -y
        local_z = z - 1014.5
        radius = s.hypot(x, local_z)

        seal = s.near(depth, 28.5, 1.8, 3.5)
        bellows = (
            s.window(depth, 55.5, 76.6, 0.4)
            * (1.0 - s.smooth(radius, 22.6, 24.2))
        )

        fold = s.maximum(
            s.near(depth, 60.5, 0.39, 1.9),
            s.near(depth, 67.1, 0.46, 1.85),
            s.near(depth, 73.1, 0.34, 2.35)
        )

        collar = (
            s.near(radius, 30.2, 1.0, 3.2)
            * s.window(depth, 45.5, 49.5, 0.32)
        )

        grime = s.maximum(
            seal * 0.91,
            bellows * (0.36 + fold * 0.64),
            collar * 0.97
        )
        grime = grime * (0.42 + medium * 0.58)

        s.layer(
            grime * 0.88,
            rgb(0.040, 0.033, 0.018),
            0.0, 0.689, 0.012
        )

        dried_rubber = s.smooth(coarse, 0.515, 0.705)
        s.layer(
            dried_rubber * 0.31,
            rgb(0.078, 0.087, 0.079),
            0.0, 0.655, 0.004
        )

        add_salt(
            s, q, 0.08 + seal * 0.56 + fold * bellows * 0.46
            + (1.0 - s.smooth(z, 4.0, 29.0)) * 0.71,
            0.65, medium, fine
        )

    if kind == "socket":
        residue = s.smooth(
            medium * 0.57 + fine * 0.43, 0.445, 0.67
        )
        s.layer(
            residue * 0.61,
            rgb(0.043, 0.031, 0.017),
            0.19, 0.678, 0.015
        )

    if kind not in {"socket", "rubber"}:
        add_water_beads(s, q, kind)

    if kind in {"post", "conduit"}:
        strength = 0.76
    elif kind == "yellow":
        strength = 0.72
    elif kind == "deck":
        strength = 0.73
    elif steel:
        strength = 0.68
    else:
        strength = 0.63

    return s.finish(strength)


# ---------------------------------------------------------------------------
# Material assignments
# ---------------------------------------------------------------------------

POST = make_material(
    "StopPost | Aged brushed 316L upright",
    "post",
    rgb(0.302, 0.343, 0.354),
    rgb(0.516, 0.557, 0.565),
    0.947, 0.369,
    (1.85, 1.85, 0.018), 1
)

DECK = make_material(
    "StopPost | Salt-stained stainless foot",
    "deck",
    rgb(0.245, 0.276, 0.284),
    rgb(0.412, 0.448, 0.448),
    0.885, 0.485,
    (0.024, 1.85, 1.95), 2
)

STEEL = make_material(
    "StopPost | Weathered stainless fabrication",
    "fabrication",
    rgb(0.298, 0.333, 0.344),
    rgb(0.487, 0.523, 0.529),
    0.938, 0.393,
    (0.035, 1.75, 1.9), 3
)

TURNED = make_material(
    "StopPost | Used machined stainless hardware",
    "machined",
    rgb(0.345, 0.381, 0.391),
    rgb(0.571, 0.604, 0.608),
    0.957, 0.331,
    (1.35, 1.35, 0.185), 4
)

WELD = make_material(
    "StopPost | Aged ground stainless fillets",
    "weld",
    rgb(0.237, 0.261, 0.264),
    rgb(0.426, 0.449, 0.449),
    0.913, 0.455,
    (0.38, 1.4, 1.65), 5
)

CONDUIT = make_material(
    "StopPost | Stained drawn stainless conduit",
    "conduit",
    rgb(0.292, 0.339, 0.351),
    rgb(0.514, 0.555, 0.563),
    0.945, 0.348,
    (2.15, 2.15, 0.024), 6
)

YELLOW = make_material(
    "StopPost | Sun-faded chipped safety yellow",
    "yellow",
    rgb(0.716, 0.344, 0.009),
    rgb(0.923, 0.517, 0.027),
    0.012, 0.401,
    (1.42, 1.42, 1.42), 7
)

RED = make_material(
    "StopPost | Hand-worn red actuator",
    "red",
    rgb(0.410, 0.0065, 0.0035),
    rgb(0.666, 0.023, 0.010),
    0.0, 0.354,
    (1.4, 1.4, 1.4), 8
)

TEAL = make_material(
    "StopPost | Scuffed blue-green polyamide",
    "teal",
    rgb(0.007, 0.072, 0.073),
    rgb(0.026, 0.178, 0.159),
    0.0, 0.432,
    (1.4, 1.4, 1.4), 9
)

RUBBER = make_material(
    "StopPost | Weathered graphite EPDM seals",
    "rubber",
    rgb(0.006, 0.008, 0.009),
    rgb(0.027, 0.032, 0.031),
    0.0, 0.576,
    (1.8, 1.8, 1.8), 10
)

SOCKET = make_material(
    "StopPost | Dirty recessed hardware",
    "socket",
    rgb(0.010, 0.013, 0.014),
    rgb(0.044, 0.052, 0.053),
    0.67, 0.535,
    (1.55, 1.55, 1.55), 11
)


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def vertex(position):
    index = len(vertices)
    vertices.append(tuple(position))
    return index


def polygon(indices, material, smooth=False):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smoothing.append(smooth)


def circle(radius, count, phase=0.0):
    return [
        (
            radius * math.cos(phase + TAU * i / count),
            radius * math.sin(phase + TAU * i / count)
        )
        for i in range(count)
    ]


def rounded_rectangle(width, height, radius, segments):
    hx = width * 0.5
    hy = height * 0.5
    radius = min(radius, hx, hy)

    centers = (
        (hx - radius, hy - radius),
        (-hx + radius, hy - radius),
        (-hx + radius, -hy + radius),
        (hx - radius, -hy + radius)
    )

    result = []
    for corner, (cx, cy) in enumerate(centers):
        for i in range(segments + 1):
            a = (corner + i / segments) * PI * 0.5
            result.append((
                cx + radius * math.cos(a),
                cy + radius * math.sin(a)
            ))
    return result


def hex_outline(radius, phase, circular=False):
    result = []
    for i in range(12):
        a = phase + i * PI / 6.0
        r = radius
        if i % 2 and not circular:
            r *= math.cos(PI / 6.0)
        result.append((r * math.cos(a), r * math.sin(a)))
    return result


def vertical(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x + u, y + v, z + w)


def downward(x, y, z):
    return lambda u, v, w: (x + u, y - v, z - w)


def front(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x + u, y - w, z + v)


def rear(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x - u, y + w, z + v)


def right(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x + w, y + u, z + v)


def loft(frame, sections, material, smooth=True,
         band_materials=None, flat_bands=None,
         start_material=None, end_material=None):
    rings = []

    for w, outline in sections:
        ring = [vertex(frame(u, v, w)) for u, v in outline]
        rings.append(ring)

    polygon(
        reversed(rings[0]),
        material if start_material is None else start_material,
        False
    )

    for band in range(len(rings) - 1):
        a = rings[band]
        b = rings[band + 1]
        na = len(a)
        nb = len(b)

        mat = (
            band_materials.get(band, material)
            if band_materials else material
        )
        shading = smooth and (
            flat_bands is None or band not in flat_bands
        )

        if na == nb:
            for i in range(na):
                j = (i + 1) % na
                polygon((a[i], a[j], b[j], b[i]), mat, shading)

        elif na == nb * 2:
            for i in range(nb):
                j = (i + 1) % nb
                a0 = a[2 * i]
                a1 = a[2 * i + 1]
                a2 = a[(2 * i + 2) % na]

                polygon((a0, a1, b[i]), mat, shading)
                polygon((a1, b[j], b[i]), mat, shading)
                polygon((a1, a2, b[j]), mat, shading)
        else:
            raise ValueError("Incompatible profile rings")

    polygon(
        rings[-1],
        material if end_material is None else end_material,
        False
    )


def turned(frame, profile, count, material,
           phase=0.0, smooth=True,
           band_materials=None, flat_bands=None):
    loft(
        frame,
        [(w, circle(radius, count, phase)) for w, radius in profile],
        material,
        smooth=smooth,
        band_materials=band_materials,
        flat_bands=flat_bands
    )


def rounded_box(frame, profile, segments, material):
    loft(
        frame,
        [
            (w, rounded_rectangle(width, height, radius, segments))
            for w, width, height, radius in profile
        ],
        material,
        smooth=True
    )


def hex_fitting(frame, start, end, radius, material, phase):
    bevel = min(1.2, (end - start) * 0.23)

    loft(
        frame,
        [
            (start, hex_outline(radius * 0.85, phase, True)),
            (start + bevel, hex_outline(radius, phase)),
            (end - bevel, hex_outline(radius, phase)),
            (end, hex_outline(radius * 0.85, phase, True))
        ],
        material,
        smooth=False
    )


def socket_head(frame, start, radius, height, phase):
    top = start + height
    recess = radius * 0.47

    loft(
        frame,
        [
            (start, circle(radius * 0.985, 12, phase)),
            (top - 0.62, circle(radius, 12, phase)),
            (top, circle(radius * 0.855, 12, phase)),
            (top, circle(recess, 6, phase)),
            (top - height * 0.54, circle(recess, 6, phase))
        ],
        TURNED,
        smooth=True,
        flat_bands={2, 3},
        band_materials={3: SOCKET},
        end_material=SOCKET
    )


# ---------------------------------------------------------------------------
# Deck foot
# ---------------------------------------------------------------------------

rounded_box(
    vertical(),
    [
        (0.0, 175.0, 205.0, 10.0),
        (3.25, 175.0, 205.0, 10.0)
    ],
    2, RUBBER
)

rounded_box(
    vertical(),
    [
        (3.0, 177.2, 207.2, 11.6),
        (4.4, 180.0, 210.0, 13.0),
        (13.5, 180.0, 210.0, 13.0),
        (15.0, 177.0, 207.0, 11.5)
    ],
    4, DECK
)

# Rolled square stainless upright.
rounded_box(
    vertical(0.0, 8.0),
    [
        (14.6, 58.0, 58.0, 4.6),
        (918.45, 58.0, 58.0, 4.6)
    ],
    3, POST
)

# Continuous ground weld at both ends of the upright.
rounded_box(
    vertical(0.0, 8.0),
    [
        (14.75, 70.4, 70.4, 10.2),
        (15.85, 68.0, 68.0, 9.0),
        (18.65, 61.4, 61.4, 6.0),
        (21.4, 57.8, 57.8, 4.5)
    ],
    3, WELD
)

rounded_box(
    vertical(0.0, 8.0),
    [
        (911.6, 57.8, 57.8, 4.5),
        (914.5, 61.0, 61.0, 5.8),
        (917.1, 67.0, 67.0, 8.5),
        (918.3, 69.4, 69.4, 9.7)
    ],
    3, WELD
)

# Front and rear reinforcing webs.
for side in (-1.0, 1.0):
    wall_y = 8.0 + side * 29.0

    def gusset_frame(u, v, w, side=side, wall_y=wall_y):
        return (side * w, wall_y + side * u, 15.0 + v)

    full_profile = [
        (-0.35, -0.30),
        (55.5, -0.30),
        (55.5, 5.0),
        (6.3, 82.0),
        (-0.35, 82.0)
    ]

    bevel_profile = [
        (0.60, 0.65),
        (54.55, 0.65),
        (54.55, 4.72),
        (5.78, 81.05),
        (0.60, 81.05)
    ]

    loft(
        gusset_frame,
        [
            (-3.6, bevel_profile),
            (-2.65, full_profile),
            (2.65, full_profile),
            (3.6, bevel_profile)
        ],
        STEEL,
        smooth=False
    )

    rounded_box(
        vertical(0.0, wall_y + side * 27.0),
        [
            (14.8, 15.0, 59.0, 3.0),
            (16.0, 12.8, 57.4, 2.8),
            (19.0, 7.0, 54.8, 1.8)
        ],
        1, WELD
    )

    weld_frame = (
        front(0.0, wall_y, 55.4)
        if side < 0.0
        else rear(0.0, wall_y, 55.4)
    )

    rounded_box(
        weld_frame,
        [
            (-0.2, 14.5, 84.0, 3.0),
            (1.2, 12.4, 82.5, 2.8),
            (4.15, 7.0, 79.5, 1.6)
        ],
        1, WELD
    )

# Four deck anchors with stainless washers, nuts and stud ends.
for x in (-67.0, 67.0):
    for y in (-79.0, 79.0):
        fitting = vertical(x, y)
        phase = random.uniform(0.0, PI / 3.0)

        turned(
            fitting,
            [
                (14.82, 14.1),
                (17.15, 14.1),
                (17.65, 13.55)
            ],
            12, STEEL, PI / 12.0
        )

        hex_fitting(
            fitting, 17.48, 27.75, 11.15, TURNED, phase
        )

        turned(
            fitting,
            [
                (27.52, 5.95),
                (30.85, 5.95),
                (31.65, 5.15)
            ],
            10, TURNED, phase,
            band_materials={0: STEEL}
        )


# ---------------------------------------------------------------------------
# Enclosure support and sealed conduit
# ---------------------------------------------------------------------------

rounded_box(
    vertical(0.0, 11.0),
    [
        (918.0, 129.8, 75.8, 6.4),
        (919.1, 132.0, 78.0, 7.5),
        (924.9, 132.0, 78.0, 7.5),
        (926.0, 129.8, 75.8, 6.4)
    ],
    2, STEEL
)

rounded_box(
    vertical(0.0, 11.0),
    [
        (925.75, 116.0, 64.0, 6.0),
        (929.35, 116.0, 64.0, 6.0)
    ],
    2, RUBBER
)

conduit_x = 49.8
conduit_y = -10.5

turned(
    vertical(conduit_x, conduit_y),
    [
        (15.0, 8.5),
        (918.0, 8.5)
    ],
    14, CONDUIT, PI / 14.0
)

# Matched compression glands at the plate and head.
for fitting in (
    vertical(conduit_x, conduit_y, 15.0),
    downward(conduit_x, conduit_y, 918.0)
):
    turned(
        fitting,
        [
            (-0.18, 13.8),
            (1.65, 13.8),
            (2.3, 13.0)
        ],
        12, RUBBER
    )

    hex_fitting(
        fitting, 2.05, 12.3, 14.0,
        TURNED, random.uniform(0.0, PI / 3.0)
    )

    turned(
        fitting,
        [
            (12.05, 11.5),
            (13.15, 12.9),
            (21.2, 12.9),
            (24.25, 11.25),
            (25.1, 10.2)
        ],
        12, TEAL, PI / 12.0
    )

    turned(
        fitting,
        [
            (24.85, 9.65),
            (27.4, 9.0)
        ],
        12, RUBBER
    )

# Two mechanically supported split conduit saddles.
for elevation in (294.0, 686.0):
    rounded_box(
        right(0.0, -8.5, elevation),
        [
            (28.45, 26.0, 32.0, 3.5),
            (31.65, 26.0, 32.0, 3.5)
        ],
        1, STEEL
    )

    rounded_box(
        front(45.45, conduit_y, elevation),
        [
            (0.18, 30.0, 24.0, 4.0),
            (13.65, 30.0, 24.0, 4.0),
            (15.0, 27.3, 21.3, 2.85)
        ],
        1, TEAL
    )

    rounded_box(
        rear(45.45, conduit_y, elevation),
        [
            (0.18, 30.0, 24.0, 4.0),
            (13.65, 30.0, 24.0, 4.0),
            (15.0, 27.3, 21.3, 2.85)
        ],
        1, TEAL
    )

    socket_head(
        front(36.45, conduit_y, elevation),
        14.62, 4.55, 4.45,
        random.uniform(0.0, PI / 3.0)
    )

    turned(
        rear(36.45, conduit_y, elevation),
        [
            (14.7, 4.6),
            (17.15, 4.6),
            (17.85, 3.85)
        ],
        10, TURNED, PI / 10.0
    )


# ---------------------------------------------------------------------------
# Cast enclosure
# ---------------------------------------------------------------------------

head_z = 1014.5
head = front(0.0, 0.0, head_z)

rounded_box(
    head,
    [
        (-55.0, 125.0, 158.0, 10.0),
        (-53.0, 131.0, 164.0, 12.0),
        (-49.2, 135.0, 168.0, 13.5),
        (24.5, 138.0, 171.0, 15.0),
        (27.0, 136.0, 169.0, 14.0)
    ],
    4, YELLOW
)

# Continuous dark gasket visible in the cover joint.
rounded_box(
    head,
    [
        (26.78, 133.6, 166.6, 13.3),
        (30.28, 133.6, 166.6, 13.3)
    ],
    4, RUBBER
)

rounded_box(
    head,
    [
        (30.0, 135.8, 168.8, 13.9),
        (31.2, 138.0, 171.0, 15.0),
        (40.1, 138.0, 171.0, 15.0),
        (43.0, 132.2, 165.2, 12.1)
    ],
    4, YELLOW
)

# Captive stainless socket screws and sealing washers.
for x in (-53.0, 53.0):
    for z_offset in (-69.5, 69.5):
        screw = front(x, 0.0, head_z + z_offset)

        turned(
            screw,
            [
                (42.72, 6.3),
                (43.72, 6.3)
            ],
            12, RUBBER
        )

        socket_head(
            screw, 43.48, 5.35, 3.85,
            random.uniform(0.0, PI / 3.0)
        )


# ---------------------------------------------------------------------------
# Mushroom actuator
# ---------------------------------------------------------------------------

turned(
    head,
    [
        (42.75, 54.0),
        (43.85, 54.0),
        (45.35, 52.7),
        (46.0, 50.7)
    ],
    32, YELLOW, PI / 32.0
)

turned(
    head,
    [
        (45.78, 30.8),
        (47.8, 30.8),
        (49.05, 29.5)
    ],
    24, RUBBER
)

# Machined actuator collar.
turned(
    head,
    [
        (48.8, 28.7),
        (50.15, 29.1),
        (54.9, 27.7),
        (56.65, 24.6)
    ],
    32, TURNED, PI / 32.0
)

# Flexible shaft bellows.
turned(
    head,
    [
        (56.4, 22.45),
        (58.3, 22.45),
        (60.5, 19.25),
        (62.8, 21.35),
        (65.1, 21.15),
        (67.1, 18.0),
        (69.4, 19.55),
        (72.0, 18.55),
        (76.4, 16.85)
    ],
    24, RUBBER
)

# Broad mushroom skirt and subtly convex strike surface.
turned(
    head,
    [
        (74.0, 18.6),
        (75.15, 27.8),
        (76.65, 32.8),
        (79.0, 35.3),
        (82.4, 36.25),
        (93.1, 36.1),
        (97.0, 34.95),
        (100.3, 32.5),
        (102.45, 28.9),
        (103.75, 23.2),
        (104.65, 15.3),
        (105.0, 7.0)
    ],
    40, RED, PI / 40.0
)


# ---------------------------------------------------------------------------
# Assemble and validate the single finished mesh
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("StopPost")
mesh.from_pydata(vertices, [], faces)

for mat in materials:
    mesh.materials.append(mat)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = face_smoothing[i]

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

# Orient each closed component independently.
remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    component = [first]
    pending = [first]

    while pending:
        current = pending.pop()
        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.append(neighbor)
                    pending.append(neighbor)

    bmesh.ops.recalc_face_normals(bm, faces=component)
    bm.normal_update()

    reference = component[0].verts[0].co.copy()
    signed_volume = 0.0

    for face in component:
        coordinates = [v.co - reference for v in face.verts]
        a = coordinates[0]

        for j in range(1, len(coordinates) - 1):
            signed_volume += a.dot(
                coordinates[j].cross(coordinates[j + 1])
            )

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

    if abs(signed_volume) < 1.0e-6:
        raise RuntimeError("Degenerate closed component detected")

bm.normal_update()

# Maintain sharp machining transitions and smooth rolled silhouettes.
for edge in bm.edges:
    if not edge.is_manifold:
        raise RuntimeError("Open or non-manifold edge detected")

    a, b = edge.link_faces

    if not a.smooth or not b.smooth:
        edge.smooth = False
        continue

    if a.material_index != b.material_index:
        edge.smooth = False
        continue

    angle = edge.calc_face_angle(0.0)
    delta = edge.verts[1].co - edge.verts[0].co

    if delta.length > 1.0e-9:
        delta.normalize()

    aligned = max(abs(delta.x), abs(delta.y), abs(delta.z)) > 0.995
    threshold = math.radians(49.0 if aligned else 38.0)
    edge.smooth = angle < threshold

# Convert construction coordinates to true-world metric dimensions.
for v in bm.verts:
    v.co *= 0.001

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)

if triangle_count > 6000:
    raise RuntimeError(
        "StopPost exceeds the triangle budget: " + str(triangle_count)
    )

minimum = Vector((
    min(v.co.x for v in mesh.vertices),
    min(v.co.y for v in mesh.vertices),
    min(v.co.z for v in mesh.vertices)
))

maximum = Vector((
    max(v.co.x for v in mesh.vertices),
    max(v.co.y for v in mesh.vertices),
    max(v.co.z for v in mesh.vertices)
))

expected_minimum = Vector((-0.09, -0.105, 0.0))
expected_maximum = Vector((0.09, 0.105, 1.1))

if (
    (minimum - expected_minimum).length > 0.00001 or
    (maximum - expected_maximum).length > 0.00001
):
    raise RuntimeError("StopPost dimensional validation failed")

stop_post = bpy.data.objects.new("StopPost", mesh)
bpy.context.scene.collection.objects.link(stop_post)

stop_post.location = (0.0, 0.0, 0.0)
stop_post.rotation_euler = (0.0, 0.0, 0.0)
stop_post.scale = (1.0, 1.0, 1.0)
